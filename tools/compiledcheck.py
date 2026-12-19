"""Checks a compiled map (.vpk) against its source .vmap: entities, I/O, external references, cubemaps and sound events, read back
from the compiled files with Source 2 Viewer CLI. Every other map check (fgdcheck, mapcheck, mapdigest, visualcheck, perfcheck) reads
the source vmap; this one reads what resourcecompiler wrote. Read-only: it writes only to a temp folder (and its sound-event cache).

  python tools/compiledcheck.py <map.vpk> <map.vmap> [--s2v PATH] [--json OUT] [--sections entities,io,refs,cubemaps,sounds] [--lumps]

  --s2v PATH     Source2Viewer-CLI.exe (default: tools/cs2paths.py key s2v_cli, C:/source2/apps/s2v_cli_21.2/Source2Viewer-CLI.exe)
  --json OUT     write the JSON report there ('-' = stdout); a short text summary is printed either way
  --sections     which checks to run (default all five)
  --lumps        also put every compiled entity (lump, class, name, hammerUniqueId, connections) in the JSON
  --cs2 PATH     the CS2 install (default: cs2paths cs2_root); used for the stock pak01 listings and stock sound events
  --keep         keep the temp folder (prints where); it holds decompiled map content, so never copy it into the repo

Sections:
  io        every connection in the compiled entity lumps against tools/mapdigest.py's edges for the vmap, as a multiset of
            (class, name, output, target, input, param, delay, times): io_lost (in the vmap, not compiled), io_added (compiled, not in
            the vmap), and compiled targets / parentnames that no compiled entity is named (dangling_targets, dangling_parents).
  entities  entities_lost / entities_added by class + name. Expected and not reported as lost: prop_static (merged into the world
            nodes), visibility_hint; expected added: worldspawn, cable_dynamic. A func_tanktrain with no mesh that is not compiled is
            listed as 'lost (probably no geometry; reason unverified)'.
  refs      `-b RERL` lists each compiled file's external references; each name + '_c' must be in CS2's csgo or core pak01, the map
            VPK, the sibling <map>_3dskybox / <map>3dskybox VPK or the addon's game folder. _bakeresourcecache/* and *.vvis are
            allowed; the map's own baked cubemaps are reported under cubemaps, not as unresolved.
  cubemaps  cubemaps_not_baked when the vmap has env_cubemap / env_cubemap_box / env_combined_light_probe_volume and the VPK has
            no maps/<map>/cubemaps/env_cubemap_array.vtex_c. resourcecompiler does not bake cubemaps; buildcubemaps in game does
            (reported by cs2-map-mcp, which checks the VPK for the cubemap array after its in-game bake).
  sounds    soundName values (and ambient_generic message) in the compiled lumps against the top-level event names of the addon's
            compiled soundevents/*.vsndevts_c and the stock ones in pak01 (cached per pak01 size + mtime under the work folder:
            env COMPILEDCHECK_CACHE, else <cs2paths workspace>/cache/compiledcheck, else ~/.cache/cs2mapping; never in git).

Exit codes: 0 = nothing lost, 1 = io_lost or unresolved references are not empty, 2 = the check could not run (no CLI, the CLI
failed, a file missing). Source2Viewer-CLI 21.x exits 1 when nothing matched its filters (or bad arguments) and 2 when a file failed
to process; both are reported with what was asked for, never passed on as a traceback.

JSON: {map, vpk, vmap, s2v_version, level: 'Compiled (output checked)', manual_check_required: true, sections: {...}}.
Level: this reads the compiled files back; it says nothing about rendering or behaviour in game (docs/reference/compatibility.md).

The entity lump text is Source 2 Viewer's ToEntityDumpString (ValveResourceFormat, MIT, EntityLump.cs): each entity starts with a
'====N====' line, then one 'key<padded to 30> value' line per key, then one connection per line,
'@Output [Delay=x ][OnlyOnce |OnlyNTimes ]Input Target[ param]'. The parser here is our own code written from that description.
Point_template children are in lumps named '<id>#entitylumpname.vents'; names made prefab-relative carry a '[PR#]' prefix (stripped from
override params too, though keimusho had none there). A templated entity can also appear in default_ents, so entities are deduplicated by hammerUniqueId (the child
lump's copy kept). A target is the longest name of a compiled entity the rest of the line starts with (names can hold spaces),
else the first word. Not handled: a connection's named-argument map (VRF writes it as ' {name=value, ...}' after the param,
from m_paramMap); it would be read as part of the param and show as io_lost + io_added. None seen on keimusho.

Run offline on one compiled port, 19 Dec 2026 (ba_jail_keimusho, Source2Viewer-CLI 21.2.7894, about 26 s): 24 lumps (23 child),
1,569 compiled entities after 544 duplicates dropped; I/O 914 edges in the vmap, 914 compiled, 0 lost, 0 added (dangling targets the
same three names mapdigest lists for the vmap); entities: 1 lost (func_tanktrain skippingtrain, no mesh), expected 3,777 prop_static
and 10 visibility_hint lost, worldspawn and 1 cable_dynamic added; 2,322 references in 1,113 files, 0 unresolved (14
_bakeresourcecache, 1 .vvis allowed); cubemaps_not_baked (14 env_combined_light_probe_volume); 5 sound events used, 0 unknown
(20 addon events, 22,089 stock). Exit 0.
Unit tested (synthetic lump / RERL / KV3 fixtures in tools/tests/data/compiled_lump_sample, 19 Dec 2026). AI-generated code.
"""
import argparse, collections, fnmatch, json, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

LEVEL = 'Compiled (output checked)'
SECTIONS = ('entities', 'io', 'refs', 'cubemaps', 'sounds')
PR = '[PR#]'
EXPECTED_LOST = ('prop_static', 'visibility_hint')
EXPECTED_ADDED = ('worldspawn', 'cable_dynamic')
CUBEMAP_CLASSES = ('env_cubemap', 'env_cubemap_box', 'env_combined_light_probe_volume')
SPECIAL_TARGETS = ('!activator', '!self', '!caller', '!player', '!pvsplayer', '!picker')
CUBEMAP_WORDING = ('resourcecompiler does not bake cubemaps; buildcubemaps in game does '
                   '(reported by cs2-map-mcp with its method: it checks the VPK for the cubemap array after the in-game bake)')


class CheckError(Exception):
    """the check could not run (exit 2)"""


# ---------------------------------------------------------------- entity lump text

def strip_pr(s):
    return s.replace(PR, '') if s else s


def _value(v):
    v = v.rstrip('\r\n')
    if len(v) >= 2 and v[0] == '"' and v[-1] == '"':
        return v[1:-1]
    return v


def parse_connection(line):
    """'@Output [Delay=x] [OnlyOnce|OnlyNTimes] Input rest' -> dict(output, delay, times, input, rest). rest is the target and the
    param still together (split with split_target). times: -1 = every time, else the count."""
    body = line.rstrip('\r\n')[1:]
    output, _, rest = body.partition(' ')
    delay, times = 0.0, -1
    while True:
        word, sep, after = rest.partition(' ')
        if word.startswith('Delay='):
            try: delay = float(word[6:])
            except ValueError: break
            rest = after; continue
        if word == 'OnlyOnce':
            times = 1; rest = after; continue
        mt = re.fullmatch(r'Only(\d+)Times', word)
        if mt:
            times = int(mt.group(1)); rest = after; continue
        break
    inp, _, rest = rest.partition(' ')
    return {'output': output, 'delay': round(delay, 3), 'times': times, 'input': inp, 'rest': rest}


def split_target(rest, known=()):
    """(target, param) from the part after the input. The target is the longest known name (compared without [PR#], any case) that
    the text starts with and is followed by a space or the end; otherwise the first word. [PR#] is taken out of both."""
    plain = strip_pr(rest)
    low = plain.lower()
    best = None
    for n in known:
        nl = n.lower()
        if ' ' in nl and (low == nl or low.startswith(nl + ' ')) and (best is None or len(nl) > len(best)):
            best = nl
    if best is not None:
        return plain[:len(best)], plain[len(best) + 1:]
    t, _, p = plain.partition(' ')
    return t, p


def parse_lump(text, lump='default_ents'):
    """entity dump text -> [{lump, index, keys: {key: value}, conns: [parse_connection dicts]}]. Pure: no files."""
    ents, cur = [], None
    for raw in text.splitlines():
        line = raw.rstrip('\r\n')
        m = re.fullmatch(r'====(\d+)====\s*', line)
        if m:
            cur = {'lump': lump, 'index': int(m.group(1)), 'keys': {}, 'conns': []}
            ents.append(cur); continue
        if cur is None or not line.strip():
            continue
        if line.startswith('@'):
            cur['conns'].append(parse_connection(line)); continue
        km = re.match(r'(\S+)\s(.*)$', line)
        if km:
            cur['keys'][km.group(1)] = _value(km.group(2).lstrip(' '))
    return ents


def lump_name(filename):
    """'8042#entitylumpname.vents' -> '8042#entitylumpname'; 'default_ents.vents' -> 'default_ents'"""
    return os.path.basename(filename)[:-len('.vents')] if filename.lower().endswith('.vents') else os.path.basename(filename)


def dedupe(ents):
    """one record per hammerUniqueId (child lump's copy over default_ents'); entities without one are kept as they are.
    -> (kept, number dropped)"""
    order = sorted(ents, key=lambda e: e['lump'] == 'default_ents')   # child lumps first
    seen, kept, dropped = set(), [], 0
    for e in order:
        hid = e['keys'].get('hammerUniqueId')
        if hid:
            if hid in seen:
                dropped += 1; continue
            seen.add(hid)
        kept.append(e)
    kept.sort(key=lambda e: (e['lump'] != 'default_ents', e['lump'], e['index']))
    return kept, dropped


def compiled_entities(lumps):
    """{lump name: text} -> flat entity list (deduplicated) with 'class', 'name' (no [PR#]) and resolved connections
    [(output, target, input, param, delay, times)], plus the number of duplicates dropped."""
    ents = []
    for name, text in lumps.items():
        ents += parse_lump(text, name)
    ents, dropped = dedupe(ents)
    names = {strip_pr(e['keys'].get('targetname', '')) for e in ents} - {''}
    for e in ents:
        e['class'] = e['keys'].get('classname', '')
        e['name'] = strip_pr(e['keys'].get('targetname', ''))
        e['edges'] = []
        for c in e['conns']:
            t, p = split_target(c['rest'], names)
            e['edges'].append((c['output'], t, c['input'], p, c['delay'], c['times']))
    return ents, dropped


# ---------------------------------------------------------------- io and entities

def _times(t):
    try: t = int(t)
    except (TypeError, ValueError): return -1
    return -1 if t <= 0 else t


def edge_key(cls, name, output, target, inp, param, delay, times):
    if param in (None, '(null)'): param = ''
    return (cls.lower(), (name or '').lower(), output.lower(), strip_pr(target or '').lower(), inp.lower(), strip_pr(param),
            round(float(delay or 0), 3), _times(times))


def vmap_edges(digest):
    """mapdigest.digest(...) -> Counter of edge keys"""
    c = collections.Counter()
    for e in digest['entities']:
        for o, t, i, p, d, n in e.get('out', []):
            c[edge_key(e['class'], e.get('name', ''), o, t, i, p, d, n)] += 1
    return c


def compiled_edges(ents):
    c = collections.Counter()
    for e in ents:
        for o, t, i, p, d, n in e['edges']:
            c[edge_key(e['class'], e['name'], o, t, i, p, d, n)] += 1
    return c


def _edge_rows(counter):
    rows = []
    for k, n in sorted(counter.items()):
        r = dict(zip(('class', 'name', 'output', 'target', 'input', 'param', 'delay', 'times'), k))
        if n > 1: r['count'] = n
        rows.append(r)
    return rows


def _named(names, target):
    tl = target.lower()
    return tl in names or ('*' in tl and any(fnmatch.fnmatchcase(n, tl) for n in names))


def io_section(vmap_digest, ents):
    v, c = vmap_edges(vmap_digest), compiled_edges(ents)
    names = {e['name'].lower() for e in ents if e['name']}
    classes = {e['class'].lower() for e in ents}
    dangling, parents = collections.Counter(), collections.Counter()
    for e in ents:
        for _, t, *_ in e['edges']:
            tl = t.lower()
            if not t or tl in SPECIAL_TARGETS or t.startswith('!') or tl in classes: continue
            if not _named(names, t): dangling[t] += 1
        p = strip_pr(e['keys'].get('parentname', ''))
        if p and not p.startswith('!') and not _named(names, p): parents[p] += 1
    return {'vmap_edges': sum(v.values()), 'compiled_edges': sum(c.values()),
            'io_lost': _edge_rows(v - c), 'io_added': _edge_rows(c - v),
            'dangling_targets': dict(dangling.most_common()), 'dangling_parents': dict(parents.most_common())}


def vmap_entity_info(vmap_path):
    """[(class, name, has_mesh)] for every entity in the vmap"""
    import vmapedit as V
    m = V.Map(vmap_path)
    out = []
    for e in m.entities():
        has_mesh = any(m.type(n) == b'CMapMesh' for n, _ in m.walk(e))
        out.append((m.cls(e), m.name(e), has_mesh))
    return out


def entities_section(vmap_ents, ents):
    """vmap_ents: [(class, name, has_mesh)]; ents: compiled entities"""
    key = lambda c, n: (c.lower(), strip_pr(n or '').lower())
    v = collections.Counter(key(c, n) for c, n, _ in vmap_ents)
    c = collections.Counter(key(e['class'], e['name']) for e in ents)
    meshless = {key(cl, n) for cl, n, m in vmap_ents if cl.lower() == 'func_tanktrain' and not m}
    lost, expected_lost, added, expected_added, notes = [], collections.Counter(), [], collections.Counter(), []
    for (cl, n), k in sorted((v - c).items()):
        if cl in EXPECTED_LOST:
            expected_lost[cl] += k; continue
        row = {'class': cl, 'name': n}
        if k > 1: row['count'] = k
        if (cl, n) in meshless:
            row['note'] = 'lost (probably no geometry; reason unverified)'
        lost.append(row)
    for (cl, n), k in sorted((c - v).items()):
        if cl in EXPECTED_ADDED:
            expected_added[cl] += k; continue
        row = {'class': cl, 'name': n}
        if k > 1: row['count'] = k
        added.append(row)
    return {'vmap_entities': sum(v.values()), 'compiled_entities': sum(c.values()),
            'entities_lost': lost, 'entities_added': added,
            'expected_lost': dict(expected_lost), 'expected_added': dict(expected_added)}


# ---------------------------------------------------------------- references

def parse_rerl(lines):
    """Source2Viewer-CLI '-b RERL' text (an iterable of lines) -> {compiled file: [referenced resource names]}"""
    refs, cur = collections.OrderedDict(), None
    for line in lines:
        m = re.match(r'\[\d+/\d+\] (.+?)\s*$', line)
        if m:
            cur = m.group(1).replace('\\', '/'); refs.setdefault(cur, []); continue
        m = re.search(r'CResourceString m_pResourceName = "(.*)"', line)
        if m and cur is not None:
            refs[cur].append(m.group(1))
    return refs


def _norm(p):
    return p.replace('\\', '/').lower().lstrip('/')


def resolve_refs(refs, available, mapname):
    """refs: {file: [names]}; available: set of lower-case paths (compiled names, with _c). -> section dict"""
    unresolved, cubemap_refs, allowed = collections.OrderedDict(), set(), collections.Counter()
    total = 0
    cube_prefix = 'maps/%s/cubemaps/' % mapname.lower()
    for f, names in refs.items():
        for n in names:
            total += 1
            nl = _norm(n)
            if nl.startswith('_bakeresourcecache/') or nl.endswith('.vvis') or nl.endswith('.vvis_c'):
                allowed[nl.split('/')[0] if nl.startswith('_bakeresourcecache/') else '*.vvis'] += 1; continue
            c = nl if nl.endswith('_c') else nl + '_c'
            if c in available: continue
            if nl.startswith(cube_prefix):
                cubemap_refs.add(n); continue
            unresolved.setdefault(f, [])
            if n not in unresolved[f]: unresolved[f].append(n)
    return {'files': len(refs), 'references': total, 'allowed': dict(allowed),
            'unresolved': dict(unresolved), 'unresolved_count': sum(len(v) for v in unresolved.values()),
            'cubemap_refs_unresolved': sorted(cubemap_refs)}


def vpk_listing(path):
    import vpk
    files, _ = vpk.read_dir(path)
    return {_norm(k) for k in files}


def folder_listing(root):
    out = set()
    for dp, dns, fs in os.walk(root):
        dns[:] = [d for d in dns if not os.path.islink(os.path.join(dp, d))]
        for f in fs:
            out.add(_norm(os.path.relpath(os.path.join(dp, f), root)))
    return out


def sibling_skybox(vpk_path):
    d, b = os.path.split(vpk_path)
    stem = os.path.splitext(b)[0]
    for cand in (stem + '_3dskybox.vpk', stem + '3dskybox.vpk'):
        p = os.path.join(d, cand)
        if os.path.isfile(p): return p
    return None


def addon_game_folder(vpk_path):
    d = os.path.dirname(os.path.abspath(vpk_path))
    return os.path.dirname(d) if os.path.basename(d).lower() == 'maps' else None


# ---------------------------------------------------------------- cubemaps

def cubemap_section(vmap_classes, vpk_files, mapname):
    """vmap_classes: Counter of class names; vpk_files: set of lower-case paths in the map VPK"""
    want = {c: vmap_classes[c] for c in CUBEMAP_CLASSES if vmap_classes.get(c)}
    array = 'maps/%s/cubemaps/env_cubemap_array.vtex_c' % mapname.lower()
    baked = array in vpk_files
    out = {'vmap_cubemap_entities': want, 'cubemap_array': array, 'baked': baked, 'findings': []}
    if want and not baked:
        out['findings'].append({'code': 'cubemaps_not_baked', 'message': 'the vmap has %s but the VPK has no %s; %s'
                                % (', '.join('%d %s' % (n, c) for c, n in want.items()), array, CUBEMAP_WORDING)})
    return out


# ---------------------------------------------------------------- sounds

def soundevent_names(text):
    """top-level event names of a KV3 text .vsndevts (anything before the '<!-- kv3' header, such as CLI log lines, is skipped)"""
    i = text.find('<!-- kv3')
    if i > 0: text = text[i:]
    try:
        import kv3text
        root = kv3text.loads(text).root
        if isinstance(root, dict):
            return set(root.keys())
    except Exception:
        pass
    names, depth = set(), 0      # fallback: keys at depth 1
    for line in text.splitlines():
        s = line.strip()
        if depth == 1:
            m = re.match(r'"?([^"\s=]+)"?\s*=', s)
            if m: names.add(m.group(1))
        depth += s.count('{') + s.count('[') - s.count('}') - s.count(']')
    return names


def compiled_sounds(ents):
    out = collections.Counter()
    for e in ents:
        v = e['keys'].get('soundName')
        if v: out[v] += 1
        if e['class'] == 'ambient_generic' and e['keys'].get('message'):
            out[e['keys']['message']] += 1
    return out


def sounds_section(used, known_stock, known_addon):
    stock = {n.lower() for n in known_stock}; addon = {n.lower() for n in known_addon}
    unknown = {n: k for n, k in sorted(used.items()) if n.lower() not in stock and n.lower() not in addon
               and not n.lower().endswith('.vsnd')}
    return {'used': len(used), 'addon_events': len(addon), 'stock_events': len(stock), 'unknown_events': unknown}


def cache_dir():
    d = os.environ.get('COMPILEDCHECK_CACHE')
    if d: return d
    try:
        import cs2paths
        ws = cs2paths.get('workspace')
        if ws and os.path.isdir(ws): return os.path.join(ws, 'cache', 'compiledcheck')
    except Exception:
        pass
    return os.path.join(os.path.expanduser('~'), '.cache', 'cs2mapping', 'compiledcheck')


# ---------------------------------------------------------------- Source 2 Viewer CLI

def run_s2v(s2v, args, cwd, what, stdout=None, timeout=900):
    """run the CLI in cwd (it writes exceptions.txt into its working folder); CheckError with a plain message on any failure"""
    if not s2v or not os.path.isfile(s2v):
        raise CheckError('Source2Viewer-CLI not found at %r (set --s2v, S2V_CLI or s2v_cli in cs2mapping.toml)' % s2v)
    try:
        p = subprocess.run([s2v] + args, cwd=cwd, stdout=stdout if stdout is not None else subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise CheckError('Source2Viewer-CLI did not finish %s in %d s' % (what, timeout))
    except OSError as ex:
        raise CheckError('Source2Viewer-CLI could not start (%s): %s' % (what, ex))
    err = (p.stderr or b'').decode('utf-8', 'replace').strip()
    if p.returncode == 1:
        raise CheckError('Source2Viewer-CLI found nothing to process %s (exit 1: nothing matched the filters, or bad arguments)%s'
                         % (what, ': ' + err[-400:] if err else ''))
    if p.returncode == 2:
        raise CheckError('Source2Viewer-CLI failed on a file %s (exit 2; see %s)%s'
                         % (what, os.path.join(cwd, 'exceptions.txt'), ': ' + err[-400:] if err else ''))
    if p.returncode != 0:
        raise CheckError('Source2Viewer-CLI exited %d %s%s' % (p.returncode, what, ': ' + err[-400:] if err else ''))
    return p


def s2v_version(s2v, cwd):
    p = run_s2v(s2v, ['--version'], cwd, 'for --version', timeout=60)
    for line in (p.stdout or b'').decode('utf-8', 'replace').splitlines():
        if line.lower().startswith('version:'): return line.split(':', 1)[1].strip()
    return (p.stdout or b'').decode('utf-8', 'replace').strip()[:200]


def read_lumps(s2v, vpk_path, tmp):
    out = os.path.join(tmp, 'ents')
    run_s2v(s2v, ['-i', vpk_path, '-e', 'vents_c', '-d', '-o', out, '-q'], tmp, 'decompiling the entity lumps (vents_c)')
    lumps = {}
    for dp, _, fs in os.walk(out):
        for f in fs:
            if f.lower().endswith('.vents'):
                with open(os.path.join(dp, f), encoding='utf-8', errors='replace') as h:
                    lumps[lump_name(f)] = h.read()
    if not lumps:
        raise CheckError('no entity lumps were written for %s' % vpk_path)
    return lumps


def read_rerl(s2v, vpk_path, tmp):
    path = os.path.join(tmp, 'rerl.txt')
    with open(path, 'wb') as h:
        run_s2v(s2v, ['-i', vpk_path, '-b', 'RERL'], tmp, 'listing references (-b RERL)', stdout=h)
    with open(path, encoding='utf-8', errors='replace') as h:
        return parse_rerl(h)


def decompile_names(s2v, files_or_vpk, tmp, sub, vpk_filter=None):
    """event names from compiled .vsndevts_c: one loose file, or a VPK with a path filter"""
    out = os.path.join(tmp, sub)
    args = ['-i', files_or_vpk, '-d', '-o', out, '-q']
    if vpk_filter: args += ['-f', vpk_filter, '-e', 'vsndevts_c']
    run_s2v(s2v, args, tmp, 'decompiling sound events from %s' % os.path.basename(files_or_vpk))
    names = set()
    for dp, _, fs in os.walk(out):
        for f in fs:
            if f.lower().endswith('.vsndevts'):
                with open(os.path.join(dp, f), encoding='utf-8', errors='replace') as h:
                    names |= soundevent_names(h.read())
    return names


def stock_sound_names(s2v, paks, tmp):
    """names from soundevents/ in each pak01, cached per pak01 size + mtime"""
    stamp = '_'.join('%d-%d' % (os.path.getsize(p), int(os.path.getmtime(p))) for p in paks)
    cdir = cache_dir()
    cfile = os.path.join(cdir, 'stock_soundevents.json')
    try:
        with open(cfile, encoding='utf-8') as h:
            c = json.load(h)
        if c.get('stamp') == stamp: return set(c['names']), 'cache ' + cfile
    except (OSError, ValueError, KeyError):
        pass
    names = set()
    for k, p in enumerate(paks):
        names |= decompile_names(s2v, p, tmp, 'stocksnd%d' % k, vpk_filter='soundevents/')
    try:
        os.makedirs(cdir, exist_ok=True)
        with open(cfile, 'w', encoding='utf-8') as h:
            json.dump({'stamp': stamp, 'paks': paks, 'names': sorted(names)}, h)
    except OSError:
        pass
    return names, 'decompiled'


# ---------------------------------------------------------------- the run

def check(vpk_path, vmap_path, s2v, sections=SECTIONS, cs2_root=None, lumps_out=False, keep=False):
    for p in (vpk_path, vmap_path):
        if not os.path.isfile(p): raise CheckError('no such file: %s' % p)
    mapname = os.path.splitext(os.path.basename(vpk_path))[0]
    tmp = tempfile.mkdtemp(prefix='compiledcheck_')
    rep = {'map': mapname, 'vpk': os.path.abspath(vpk_path), 'vmap': os.path.abspath(vmap_path), 's2v': s2v,
           'level': LEVEL, 'manual_check_required': True, 'sections': {}}
    try:
        rep['s2v_version'] = s2v_version(s2v, tmp)
        need_lumps = bool({'entities', 'io', 'sounds'} & set(sections))
        ents = dropped = None
        if need_lumps:
            lumps = read_lumps(s2v, vpk_path, tmp)
            ents, dropped = compiled_entities(lumps)
            rep['lumps'] = {'files': len(lumps), 'child_lumps': len(lumps) - (1 if 'default_ents' in lumps else 0),
                            'entities': len(ents), 'duplicates_dropped': dropped}
        digest = None
        if 'io' in sections or 'cubemaps' in sections:
            import mapdigest
            digest = mapdigest.digest(vmap_path)
        if 'io' in sections:
            rep['sections']['io'] = io_section(digest, ents)
        if 'entities' in sections:
            rep['sections']['entities'] = entities_section(vmap_entity_info(vmap_path), ents)
        vpk_files = vpk_listing(vpk_path) if ('refs' in sections or 'cubemaps' in sections) else set()
        if 'cubemaps' in sections:
            rep['sections']['cubemaps'] = cubemap_section(collections.Counter(digest['summary']['by_class']), vpk_files, mapname)
        if cs2_root is None:
            import cs2paths
            cs2_root = cs2paths.get('cs2_root')
        paks = [p for p in (os.path.join(cs2_root, 'game', 'csgo', 'pak01_dir.vpk'), os.path.join(cs2_root, 'game', 'core', 'pak01_dir.vpk'))
                if os.path.isfile(p)]
        game = addon_game_folder(vpk_path)
        if 'refs' in sections:
            avail, sources = set(vpk_files), [vpk_path]
            for p in paks:
                avail |= vpk_listing(p); sources.append(p)
            sky = sibling_skybox(vpk_path)
            if sky:
                avail |= vpk_listing(sky); sources.append(sky)
            if game and os.path.isdir(game):
                avail |= folder_listing(game); sources.append(game)
            r = resolve_refs(read_rerl(s2v, vpk_path, tmp), avail, mapname)
            r['searched'] = sources
            if len(paks) < 2: r['note'] = 'CS2 pak01 not found under %s: stock references cannot resolve' % cs2_root
            rep['sections']['refs'] = r
        if 'sounds' in sections:
            addon_names = set()
            sdir = os.path.join(game, 'soundevents') if game else None
            if sdir and os.path.isdir(sdir):
                for k, f in enumerate(sorted(os.listdir(sdir))):
                    if f.lower().endswith('.vsndevts_c'):
                        addon_names |= decompile_names(s2v, os.path.join(sdir, f), tmp, 'addonsnd%d' % k)
            stock, src = (stock_sound_names(s2v, paks, tmp) if paks else (set(), 'no pak01'))
            s = sounds_section(compiled_sounds(ents), stock, addon_names)
            s['stock_source'] = src
            rep['sections']['sounds'] = s
        if lumps_out and ents is not None:
            rep['compiled_entities'] = [{'lump': e['lump'], 'class': e['class'], 'name': e['name'],
                                         'hammerUniqueId': e['keys'].get('hammerUniqueId'), 'out': [list(x) for x in e['edges']]}
                                        for e in ents]
    finally:
        if keep: rep['temp_folder'] = tmp
        else: shutil.rmtree(tmp, ignore_errors=True)
    return rep


def failed(rep):
    s = rep['sections']
    return bool(s.get('io', {}).get('io_lost') or s.get('refs', {}).get('unresolved'))


def summary_lines(rep):
    s = rep['sections']
    yield '%s: %s (Source2Viewer-CLI %s)' % (rep['map'], rep['level'], rep.get('s2v_version', '?'))
    if 'lumps' in rep:
        l = rep['lumps']
        yield '  lumps: %d (%d child), %d entities, %d duplicates dropped' % (l['files'], l['child_lumps'], l['entities'], l['duplicates_dropped'])
    if 'io' in s:
        i = s['io']
        yield '  io: vmap %d, compiled %d edges; lost %d, added %d; dangling targets %d, parents %d' % (
            i['vmap_edges'], i['compiled_edges'], len(i['io_lost']), len(i['io_added']), len(i['dangling_targets']), len(i['dangling_parents']))
    if 'entities' in s:
        e = s['entities']
        yield '  entities: vmap %d, compiled %d; lost %d, added %d (expected lost %s, added %s)' % (
            e['vmap_entities'], e['compiled_entities'], len(e['entities_lost']), len(e['entities_added']), e['expected_lost'], e['expected_added'])
    if 'refs' in s:
        r = s['refs']
        yield '  refs: %d in %d files; unresolved %d in %d files; allowed %s' % (
            r['references'], r['files'], r['unresolved_count'], len(r['unresolved']), r['allowed'])
    if 'cubemaps' in s:
        c = s['cubemaps']
        yield '  cubemaps: %s' % ('; '.join(f['code'] for f in c['findings']) or ('baked' if c['baked'] else 'none in the vmap'))
    if 'sounds' in s:
        so = s['sounds']
        yield '  sounds: %d used, %d unknown' % (so['used'], len(so['unknown_events']))
    yield '  %s' % ('FAIL: I/O lost or unresolved references' if failed(rep) else 'nothing lost')


def main(argv=None):
    ap = argparse.ArgumentParser(description='Check a compiled map VPK against its source vmap (read-only).')
    ap.add_argument('vpk'); ap.add_argument('vmap')
    ap.add_argument('--s2v'); ap.add_argument('--cs2'); ap.add_argument('--json')
    ap.add_argument('--sections', default=','.join(SECTIONS))
    ap.add_argument('--lumps', action='store_true'); ap.add_argument('--keep', action='store_true')
    a = ap.parse_args(argv)
    secs = [x.strip() for x in a.sections.split(',') if x.strip()]
    bad = [x for x in secs if x not in SECTIONS]
    if bad:
        print('unknown section(s): %s (choose from %s)' % (', '.join(bad), ', '.join(SECTIONS)), file=sys.stderr); return 2
    s2v = a.s2v
    if not s2v:
        import cs2paths
        s2v = cs2paths.get('s2v_cli')
    try:
        rep = check(a.vpk, a.vmap, s2v, secs, cs2_root=a.cs2, lumps_out=a.lumps, keep=a.keep)
    except CheckError as ex:
        print('compiledcheck: %s' % ex, file=sys.stderr); return 2
    if a.json == '-':
        print(json.dumps(rep, indent=1))
    else:
        if a.json:
            if a.json.lower().endswith(('.vmap', '.vpk')):
                print('refusing to write the report over %s' % a.json, file=sys.stderr); return 2
            with open(a.json, 'w', encoding='utf-8') as h: json.dump(rep, h, indent=1)
        for line in summary_lines(rep): print(line)
    return 1 if failed(rep) else 0


if __name__ == '__main__':
    sys.exit(main())
