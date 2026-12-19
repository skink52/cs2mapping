"""Stage C step `soundscapes` (runs before `soundscripts`): CS:GO soundscapes -> CS2 soundevents with Valve's csgo_mega parent/child layout.

Why: Valve's importer gives every env_soundscape `enablesoundevent 1` and `soundevent "<soundscape name>"` (seen in five of our vmaps,
20 Dec 2026), and env_soundscape then plays the soundevent of that name (CS2 FGD, core/base.fgd: "Override soundscape with sound
event"). Before this step, tools/soundscripts.py found that name in `scripts/soundscapes_*.txt` (its `scripts/*sound*.txt` glob) and
parsed the soundscape as a soundscript: kohztec.outside became ONE amb.base event holding 12 files (3 loops + 9 one-shots) with no
retrigger, so CS2 most likely plays one random file once (inference, Untested in game). soundscripts now skips soundscape files.

What it builds, for each soundscape name an env_soundscape / snd_soundscape / *_triggerable uses (the layout is the one a researcher
read from Valve's own conversion of scripts/soundscapes_assault.vsc, soundevents/ambience/game_sounds_assault.vsndevts_c, 20 Dec 2026;
no Valve file content is copied here):
  parent  "<name>"        type csgo_mega, mixgroup, enable_child_events true, set_child_position false, soundevent_01 = [children]
                          (+ dsp_preset / override_dsp_preset true when the soundscape's dsp maps to a known reverb_<N>_* preset)
  loop    "<name>.loopN"  one per playlooping: the wave, volume, pitch, enable_retrigger false
  random  "<name>.randN"  one per playrandom: enable_retrigger true, retrigger_interval_min/max = time, pitch_random_min/max =
                          (pitch - 100) / 100, volume = midpoint with volume_random_min/max relative to it, the whole rndwave list;
                          'position random' adds randomize_position_min/max_radius 300 and position_relative_to_player true
playsoundscape is followed recursively (volume multiplied, positionoverride / ambientpositionoverride applied, cycles cut and
listed). `position N` rules are kept (played at the player) and listed TO CHECK with the entity's positionN target. A dsp with no
known preset (or one shared by two presets) is dropped and listed; soundmixer has no CS2 equivalent and is listed. Level: Unit tested (tools/tests/test_soundscape.py);
Untested in game: the child base names, the mixgroup value ("Ambient", chosen here, not read from Valve's file) and the dsp index ->
reverb_<N>_* mapping (the researcher's reading of 28 preset names) are this tool's choices.

Resolver, for each env_soundscape `soundevent` (set to the soundscape name only when it is empty; the importer's values are kept):
  1. an event of that name already in the addon's soundevents_addon.vsndevts (one the old soundscripts step flattened from a
     scripts/soundscapes_* file is replaced, so `run_pass.py <addon> <root> soundscapes` fixes an existing port)
  2. a stock CS2 event of that name (tools/data/cs2_soundevent_names.txt; researcher count: 188 of 380 CS:GO stock soundscape names
     have one) - left alone
  3. the map's own soundscape script (embedded scripts/soundscapes_*.txt / .vsc)
  4. CS:GO's scripts/soundscapes_*.vsc / .txt (VPK, only if it is present locally)
  5. otherwise TO CHECK
Waves are resolved by soundscripts.wave_files (addon, then CS:GO extracted + re-encoded, then stock CS2).

  python tools/soundscape.py show <soundscapes_x.txt> [name ...]   print the events this step would write (waves not checked)
  python tools/soundscape.py --refresh [--cs2 DIR] [--s2v EXE]      regenerate tools/data/cs2_soundevent_names.txt + cs2_dsp_presets.txt
                                                                     from the install (Source2Viewer-CLI into a temp folder, read-only)
Prior art read: Ninja-Chris/cs2-slop-porting CONVERT_SOUNDSCAPES (MIT; one looping event per soundscape, as reported by the
researcher), kristiker/source1import SoundscapeImporter (MIT; rewrites the soundscape text as .txt, or one s&box .sndscape per
soundscape; re-read 20 Dec 2026). Neither builds a csgo_mega parent/child tree; this file is written fresh, no code copied.
"""
import os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, 'data')
NAMES_FILE = os.path.join(DATA, 'cs2_soundevent_names.txt')
DSP_FILE = os.path.join(DATA, 'cs2_dsp_presets.txt')
CLASSES = ('env_soundscape', 'snd_soundscape', 'env_soundscape_triggerable', 'snd_soundscape_triggerable')
KNOWN_DSP = {21: 'reverb_21_outsideStreet'}      # seen in Valve's inferno conversions (researcher, 20 Dec 2026); more from --refresh
RANDOM_RADIUS = 300.0
MIXGROUP = 'Ambient'
LOOP_BASE = 'amb.looping.stereo.base'
RANDOM_BASE = 'amb.base'


# ------------------------------------------------------------------ KV1 soundscape text
def _tokens(text):
    text = re.sub(r'//[^\n]*', '', text)
    t = re.findall(r'"[^"]*"|[{}]|\[[^\]\n]*\]|[^\s{}"]+', text)
    return [x for x in t if not (x.startswith('[') and x.endswith(']'))]     # [$X360]-style conditionals: dropped


def _tree(t, i=0):
    out = []
    while i < len(t):
        x = t[i]
        if x == '}': return out, i + 1
        if x == '{':
            sub, i = _tree(t, i + 1); out.append(('', sub)); continue
        if i + 1 >= len(t): break
        y = t[i + 1]
        if y == '{':
            sub, i = _tree(t, i + 2); out.append((x.strip('"'), sub))
        elif y == '}':
            out.append((x.strip('"'), '')); i += 1
        else:
            out.append((x.strip('"'), y.strip('"'))); i += 2
    return out, i


def _const(v, default):
    s = v.strip().upper()
    if s.startswith('VOL_NORM'): return 1.0
    if s.startswith('PITCH_NORM'): return 100.0
    if s.startswith('PITCH_LOW'): return 95.0
    if s.startswith('PITCH_HIGH'): return 120.0
    return default


def rng(v, default):
    """'0.4,0.6' / '0.4, 0.6' / '10' / 'VOL_NORM' -> (lo, hi)"""
    if v is None or str(v).strip() == '': return (default, default)
    nums = [float(x) for x in re.findall(r'-?\d+(?:\.\d+)?', str(v))]
    if not nums:
        c = _const(str(v), default); return (c, c)
    return (min(nums[0], nums[-1]), max(nums[0], nums[-1]))


def _kv(items):
    return {k.lower(): v for k, v in items if isinstance(v, str)}


def _position(v):
    if v is None: return None
    s = v.strip().lower()
    if s == 'random': return 'random'
    return s if re.fullmatch(r'\d+', s) else None


def parse(text):
    """soundscape file -> {lower name: {'name', 'loops', 'randoms', 'subs', 'dsp', 'soundmixer', 'other'}}"""
    tree, _ = _tree(_tokens(text))
    out = {}
    for name, body in tree:
        if not isinstance(body, list) or not name or name.startswith('#'): continue
        d = {'name': name, 'loops': [], 'randoms': [], 'subs': [], 'dsp': None, 'soundmixer': None, 'other': []}
        for k, v in body:
            kl = k.lower()
            if kl == 'dsp' and isinstance(v, str):
                n = re.findall(r'-?\d+', v); d['dsp'] = int(n[0]) if n else None
            elif kl == 'soundmixer' and isinstance(v, str): d['soundmixer'] = v
            elif kl == 'playlooping' and isinstance(v, list):
                kv = _kv(v)
                if not kv.get('wave'): continue
                d['loops'].append({'wave': kv['wave'], 'volume': rng(kv.get('volume'), 1.0)[1], 'pitch': rng(kv.get('pitch'), 100.0)[1],
                                   'soundlevel': kv.get('soundlevel') or kv.get('attenuation'), 'position': _position(kv.get('position'))})
            elif kl == 'playrandom' and isinstance(v, list):
                kv = _kv(v); waves = []
                for k2, v2 in v:
                    if k2.lower() == 'rndwave' and isinstance(v2, list): waves += [w for k3, w in v2 if k3.lower() == 'wave' and isinstance(w, str)]
                    elif k2.lower() == 'wave' and isinstance(v2, str): waves.append(v2)
                if not waves: continue
                d['randoms'].append({'waves': waves, 'time': rng(kv.get('time'), 10.0), 'volume': rng(kv.get('volume'), 1.0),
                                     'pitch': rng(kv.get('pitch'), 100.0), 'soundlevel': kv.get('soundlevel') or kv.get('attenuation'),
                                     'position': _position(kv.get('position'))})
            elif kl == 'playsoundscape' and isinstance(v, list):
                kv = _kv(v)
                if not kv.get('name'): continue
                d['subs'].append({'name': kv['name'], 'volume': rng(kv.get('volume'), 1.0)[1],
                                  'positionoverride': _position(kv.get('positionoverride')),
                                  'ambientpositionoverride': _position(kv.get('ambientpositionoverride'))})
            else:
                d['other'].append(k)
        out.setdefault(name.lower(), d)
    return out


def flatten(defs, name, mult=1.0, stack=(), out=None, pos=None, amb_pos=None):
    """the loops and randoms a soundscape plays, playsoundscape followed (volume multiplied); cycles and unknown names listed"""
    d = defs.get(name.lower())
    if out is None:
        out = {'loops': [], 'randoms': [], 'dsp': d and d['dsp'], 'soundmixer': d and d['soundmixer'], 'cycles': [], 'missing': []}
    if d is None:
        out['missing'].append(name); return out
    stack = stack + (d['name'],)
    def place(p): return pos or (p if p is not None else amb_pos)
    for l in d['loops']:
        out['loops'].append(dict(l, volume=l['volume'] * mult, position=place(l['position']), via=stack))
    for r in d['randoms']:
        out['randoms'].append(dict(r, volume=(r['volume'][0] * mult, r['volume'][1] * mult), position=place(r['position']), via=stack))
    for s in d['subs']:
        if s['name'].lower() in [x.lower() for x in stack]:
            out['cycles'].append(' -> '.join(stack + (s['name'],))); continue
        flatten(defs, s['name'], mult * s['volume'], stack, out, s['positionoverride'] or pos, s['ambientpositionoverride'] or amb_pos)
    return out


# ------------------------------------------------------------------ CS2 soundevent text
def _f(x): return ('%.3f' % x).rstrip('0').rstrip('.') if '.' in '%.3f' % x else '%.3f' % x


def _files(files):
    return ('"%s"' % files[0]) if len(files) == 1 else '[ %s ]' % ', '.join('"%s"' % f for f in files)


def _clamp(v): return max(0.0, min(1.0, v))


def dsp_preset(n, presets):
    """soundscape dsp number -> (CS2 preset name 'reverb_<n>_*' or None, why not). dsp 0 (no effect) -> (None, None).
    A number two presets share (10: reverb_10_massiveHanger and reverb_10_warehouse in the 20 Dec 2026 install) is not guessed."""
    if not n: return None, None
    hits = sorted(set(p for p in list(presets) + list(KNOWN_DSP.values()) if re.match(r'reverb_%d_' % n, p, re.I)))
    if len(hits) == 1: return hits[0], None
    return None, ('%d matches %s' % (n, ' and '.join(hits))) if hits else ('%d has no known CS2 preset' % n)


def build(name, flat, wave_fn, presets=(), comment=''):
    """-> (event text, notes dict). wave_fn(list of Source 1 waves) -> (['sounds/x.vsnd', ...], [lost])"""
    notes = {'positions': [], 'lost': [], 'dsp_dropped': None, 'soundmixer': flat.get('soundmixer'), 'cycles': flat['cycles'],
             'missing': flat['missing'], 'children': []}
    kids = []
    for n, l in enumerate(flat['loops'], 1):
        files, lost = wave_fn([l['wave']]); notes['lost'] += lost
        if not files: continue
        cn = '%s.loop%d' % (name, n)
        pitch = l['pitch'] / 100.0
        kids.append('\t"%s" =\n\t{\n\t\tbase = "%s"\n\t\tvolume = %s\n%s\t\tenable_retrigger = false\n\t\tvsnd_files_track_01 = %s\n\t}\n' % (
            cn, LOOP_BASE, _f(_clamp(l['volume'])), ('\t\tpitch = %s\n' % _f(pitch)) if abs(pitch - 1) > 0.005 else '', _files(files)))
        notes['children'].append(cn)
        if l['position'] not in (None, 'random'): notes['positions'].append((cn, l['position']))
    for n, r in enumerate(flat['randoms'], 1):
        files, lost = wave_fn(r['waves']); notes['lost'] += lost
        if not files: continue
        cn = '%s.rand%d' % (name, n)
        lo, hi = r['volume']; mid = (lo + hi) / 2.0
        body = ['base = "%s"' % RANDOM_BASE, 'volume = %s' % _f(_clamp(mid))]
        if hi - lo > 0.0005: body += ['volume_random_min = %s' % _f(lo - mid), 'volume_random_max = %s' % _f(hi - mid)]
        plo, phi = r['pitch']
        if abs(plo - 100) > 0.05 or abs(phi - 100) > 0.05:
            body += ['pitch_random_min = %s' % _f((plo - 100) / 100.0), 'pitch_random_max = %s' % _f((phi - 100) / 100.0)]
        body += ['enable_retrigger = true', 'retrigger_interval_min = %s' % _f(r['time'][0]), 'retrigger_interval_max = %s' % _f(r['time'][1])]
        body += ['position_relative_to_player = true']
        if r['position'] == 'random':
            body += ['randomize_position_min_radius = %s' % _f(RANDOM_RADIUS), 'randomize_position_max_radius = %s' % _f(RANDOM_RADIUS)]
        elif r['position'] is not None:
            notes['positions'].append((cn, r['position']))
        body += ['vsnd_files_track_01 = %s' % _files(files)]
        kids.append('\t"%s" =\n\t{\n%s\t}\n' % (cn, ''.join('\t\t%s\n' % b for b in body)))
        notes['children'].append(cn)
    if not kids: return '', notes
    parent = ['type = "csgo_mega"', 'mixgroup = "%s"' % MIXGROUP, 'enable_child_events = true', 'set_child_position = false',
              'soundevent_01 = [ %s ]' % ', '.join('"%s"' % k for k in notes['children'])]
    preset, why = dsp_preset(flat.get('dsp'), presets)
    if preset: parent += ['dsp_preset = "%s"' % preset, 'override_dsp_preset = true']
    notes['dsp_dropped'] = why
    head = ('\t// %s\n' % comment) if comment else ''
    return head + '\t"%s" =\n\t{\n%s\t}\n' % (name, ''.join('\t\t%s\n' % p for p in parent)) + ''.join(kids), notes


# ------------------------------------------------------------------ name lists
def _read_list(path):
    if not os.path.exists(path): return None
    with open(path, encoding='utf-8') as h:
        return [l.strip() for l in h if l.strip() and not l.startswith('#')]


def stock_names(path=NAMES_FILE):
    """lower-case stock CS2 soundevent names, or None when the cache was never generated"""
    l = _read_list(path)
    return None if l is None else set(x.lower() for x in l)


def dsp_presets(path=DSP_FILE):
    return _read_list(path) or []


def event_names(ev):
    return set(x.lower() for x in re.findall(r'^\s*"([^"]+)"\s*=', re.sub(r'//[^\n]*', '', ev), re.M))


def resolve(name, have, stock, local_defs, csgo_defs):
    """where an env_soundscape's soundevent comes from: 'addon' | 'stock' | 'map' | 'csgo' | None (TO CHECK). Resolver order as above."""
    k = name.lower()
    if k in have: return 'addon'
    if stock and k in stock: return 'stock'
    if k in local_defs: return 'map'
    if k in csgo_defs: return 'csgo'
    return None


def _block_span(ev, name):
    """(start, end) of a top-level event "<name>" = { ... } plus the comment line right above it, or None"""
    m = re.search(r'(^[ \t]*//[^\n]*\n)?^[ \t]*"%s"\s*=\s*\{' % re.escape(name), ev, re.M | re.I)
    if not m: return None
    depth, j = 0, m.end() - 1
    while j < len(ev):
        if ev[j] == '{': depth += 1
        elif ev[j] == '}':
            depth -= 1
            if depth == 0: break
        j += 1
    end = j + 1
    if end < len(ev) and ev[end] == '\n': end += 1
    return m.start(), end, m.group(1) or ''


def flattened_by_soundscripts(ev, name):
    """True when the addon's event <name> is one the old soundscripts step made from a scripts/soundscapes_* file"""
    sp = _block_span(ev, name)
    return bool(sp and re.search(r'//\s*soundscript\s+%s\s+\(scripts/soundscapes' % re.escape(name), sp[2], re.I))


def drop_event(ev, name):
    sp = _block_span(ev, name)
    return ev if not sp else ev[:sp[0]] + ev[sp[1]:]


# ------------------------------------------------------------------ the step
def _script_paths(paths):
    return sorted(p for p in paths if p.startswith('scripts/') and os.path.basename(p).startswith('soundscapes')
                  and p.endswith(('.txt', '.vsc')) and 'manifest' not in p)


def _load_defs(src, paths, read):
    defs = {}
    for p in paths:
        data = read(p)
        if data is None: continue
        for k, v in parse(data.decode('utf-8', 'replace')).items():
            defs.setdefault(k, dict(v, file=p))
    return defs


def _read_local(src):
    def read(p):
        with open(src.local[p], 'rb') as h: return h.read()
    return read


def csgo_defs(src):
    """CS:GO's own soundscapes from its VPK (scripts/soundscapes_*.vsc / .txt), only what is present locally"""
    vpk = getattr(src, 'vpk', None)
    if vpk is None: return {}
    files = getattr(vpk, 'files', {}); arcs = getattr(src, 'arcs', None)
    def staged(p):    # skip scripts in a VPK chunk that is not staged: src.read would add it to c.need for every map
        a = files[p]
        return arcs is None or a[0] == 0x7fff or a[0] in arcs or a[2] == 0
    paths = [p for p in _script_paths(files.keys()) if p in getattr(src, 'local', {}) or staged(p)]
    return _load_defs(src, paths, lambda p: src.read(p))


def run(m, c, vmfpath=None):
    ents = [e for e in m.entities() if m.cls(e) in CLASSES]
    if not ents: return
    import soundscripts
    want, positions, filled = {}, {}, 0
    for e in ents:
        sc, se = m.P(e, 'soundscape', ''), m.P(e, 'soundevent', '')
        if not se:
            if not sc or sc.lower() == 'nothing': continue
            m.setp(e, 'soundevent', sc); se = sc; filled += 1
            if m.P(e, 'enablesoundevent', '') == '': m.setp(e, 'enablesoundevent', '1')
        desc = '%s %s' % (m.cls(e), m.name(e) or '(unnamed)')
        want.setdefault(se, []).append(desc)
        for i in range(8):
            t = m.P(e, 'position%d' % i, '')
            if t: positions.setdefault(se.lower(), {}).setdefault(str(i), set()).add('%s position%d = %s' % (desc, i, t))
    if filled: c.log.append('%d env_soundscape entities had no soundevent: set to their soundscape name (enablesoundevent 1 where unset)' % filled)
    if not want: return
    evp = os.path.join(c.content, 'soundevents', 'soundevents_addon.vsndevts')
    ev = c.files.get('soundevents/soundevents_addon.vsndevts')
    ev = ev.decode('utf-8') if ev else (open(evp, encoding='utf-8').read() if os.path.exists(evp) else '{\n}\n')
    stock = stock_names(NAMES_FILE)
    presets = dsp_presets(DSP_FILE)
    src = c.src
    local = _load_defs(src, _script_paths(src.local), _read_local(src)) if src is not None else {}
    cs = csgo_defs(src) if src is not None else {}
    defs = dict(cs); defs.update(local)                     # the map's own definitions win, also for playsoundscape children
    have = event_names(ev)
    replaced = [n for n in want if n.lower() in have and flattened_by_soundscripts(ev, n) and n.lower() in defs]
    for n in replaced: ev = drop_event(ev, n)
    have = event_names(ev)
    extracted, converted = set(), []
    def wave_fn(waves):
        if src is None: return [], list(waves)
        return soundscripts.wave_files(c, waves, extracted, converted)
    built, kept, stocked, missing, notes_all = [], [], [], [], []
    for name in sorted(want, key=str.lower):
        where = resolve(name, have, stock, local, cs)
        if where == 'addon': kept.append(name); continue
        if where == 'stock': stocked.append(name); continue
        if where is None: missing.append('%s (%s)' % (name, ', '.join(sorted(want[name]))[:150])); continue
        flat = flatten(defs, name)
        text, notes = build(name, flat, wave_fn, presets, comment='soundscape %s (%s), csgo_mega parent + %d children, used by %s' % (
            name, defs[name.lower()]['file'], len(flat['loops']) + len(flat['randoms']), ', '.join(sorted(want[name]))[:150]))
        if not text:
            missing.append('%s (no playable wave: %s)' % (name, ', '.join(notes['lost'])[:200] or 'no rules')); continue
        ev = ev[:ev.rstrip().rfind('}')] + text + '\n' + ev[ev.rstrip().rfind('}'):]
        have |= event_names(text); built.append(name); notes_all.append((name, notes))
        c.soundscript_events[name.lower()] = name
    if built or replaced:
        c.write('soundevents/soundevents_addon.vsndevts', ev)
    if built: c.log.append('%d soundscapes built as csgo_mega parent + child soundevents: %s' % (len(built), ', '.join(built)))
    if replaced: c.log.append('replaced the old one-event soundscript copies of: %s' % ', '.join(replaced))
    if kept: c.log.append('soundscape events already in the addon, kept: %s' % ', '.join(kept))
    if stocked: c.log.append('soundscape names left to the stock CS2 event of that name: %s' % ', '.join(stocked))
    if stock is None: c.todo.append('no stock CS2 soundevent name list (tools/data/cs2_soundevent_names.txt): soundscapes CS2 already has were '
                                    'built from CS:GO instead; run python tools/soundscape.py --refresh')
    if extracted: c.log.append('soundscape waves copied into the addon: %s' % ', '.join(sorted(extracted))[:600])
    if converted: c.log.append('soundscape wavs re-encoded to 16-bit PCM: %s' % ', '.join(converted)[:600])
    if missing: c.todo.append('soundscapes with no definition in the addon, CS2, the map or CS:GO (still silent): %s' % '; '.join(missing)[:600])
    for name, n in notes_all:
        for cn, p in n['positions']:
            tg = ', '.join(sorted(positions.get(name.lower(), {}).get(p, ()))) or 'no positionN set on the entity'
            c.todo.append('soundscape %s: %s used "position %s" (%s); it plays at the player now - place a point_soundevent there if it matters' % (name, cn, p, tg))
        if n['dsp_dropped']: c.todo.append('soundscape %s: dsp %s, dropped' % (name, n['dsp_dropped']))
        if n['soundmixer']: c.todo.append('soundscape %s: soundmixer "%s" has no CS2 equivalent, dropped' % (name, n['soundmixer']))
        if n['cycles']: c.todo.append('soundscape %s: playsoundscape cycle cut: %s' % (name, '; '.join(n['cycles'])))
        if n['missing']: c.todo.append('soundscape %s: playsoundscape names not found: %s' % (name, ', '.join(n['missing'])))
        if n['lost']: c.todo.append('soundscape %s: waves not found: %s' % (name, ', '.join(dict.fromkeys(n['lost'])))[:600])


# ------------------------------------------------------------------ CLI
def refresh(cs2_root=None, s2v=None, names_out=NAMES_FILE, dsp_out=DSP_FILE):
    """regenerate the stock name and dsp preset lists from the install: Source2Viewer-CLI decompiles soundevents/ of game/csgo and
    game/core pak01 into a temp folder (read-only for the install); only names are kept"""
    import tempfile, shutil, compiledcheck, cs2paths
    cs2_root = cs2_root or cs2paths.get('cs2_root'); s2v = s2v or cs2paths.get('s2v_cli')
    paks = [p for p in (os.path.join(cs2_root, 'game', 'csgo', 'pak01_dir.vpk'), os.path.join(cs2_root, 'game', 'core', 'pak01_dir.vpk')) if os.path.isfile(p)]
    if not paks: raise SystemExit('no pak01_dir.vpk under %s' % cs2_root)
    tmp = tempfile.mkdtemp(prefix='soundscape_refresh_')
    names, presets, nfiles = set(), set(), 0
    try:
        for k, p in enumerate(paks):
            out = os.path.join(tmp, 'p%d' % k)
            print('decompiling soundevents/ from %s ...' % p, flush=True)
            compiledcheck.run_s2v(s2v, ['-i', p, '-d', '-o', out, '-q', '-f', 'soundevents/', '-e', 'vsndevts_c'], tmp, 'decompiling stock sound events')
            for dp, _, fs in os.walk(out):
                for f in fs:
                    if not f.lower().endswith('.vsndevts'): continue
                    with open(os.path.join(dp, f), encoding='utf-8', errors='replace') as h: text = h.read()
                    names |= compiledcheck.soundevent_names(text); nfiles += 1
                    presets |= set(re.findall(r'\b(reverb_\d+_\w+)\b', text))
            print('  %d files, %d names so far' % (nfiles, len(names)), flush=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(os.path.dirname(names_out), exist_ok=True)
    head = '# generated by python tools/soundscape.py --refresh from %d stock .vsndevts_c (names only, no event content)\n' % nfiles
    with open(names_out, 'w', encoding='utf-8', newline='\n') as h: h.write(head + ''.join(n + '\n' for n in sorted(names, key=str.lower)))
    with open(dsp_out, 'w', encoding='utf-8', newline='\n') as h: h.write(head + ''.join(n + '\n' for n in sorted(presets, key=lambda s: (int(s.split('_')[1]), s))))
    print('%d names -> %s; %d dsp presets -> %s' % (len(names), names_out, len(presets), dsp_out))
    return names, presets


def main(argv):
    if argv and argv[0] == '--refresh':
        a = dict(zip(argv[1::2], argv[2::2])); refresh(a.get('--cs2'), a.get('--s2v')); return 0
    if len(argv) >= 2 and argv[0] == 'show':
        defs = parse(open(argv[1], 'rb').read().decode('utf-8', 'replace'))
        presets = dsp_presets()
        def wave_fn(waves):
            return list(dict.fromkeys('sounds/' + os.path.splitext(w.lstrip('*^)(}$!?&~`+%<>#@').replace('\\', '/').lower())[0] + '.vsnd' for w in waves)), []
        for k in (argv[2:] or [d['name'] for d in defs.values()]):
            if k.lower() not in defs: print('// %s: not in %s' % (k, argv[1])); continue
            text, notes = build(defs[k.lower()]['name'], flatten(defs, k), wave_fn, presets, comment='soundscape ' + k)
            print(text)
            for key in ('positions', 'cycles', 'missing', 'dsp_dropped', 'soundmixer'):
                if notes[key]: print('\t// %s: %s' % (key, notes[key]))
        return 0
    print(__doc__); return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
