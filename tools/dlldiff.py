"""CS:GO vs CS2 at engine level, read from the game DLLs: a string scan, never a disassembly. AI-generated (Claude, for skink52).

Every printable string run (ASCII and UTF-16LE) is pulled out of each DLL, names are picked out of them with patterns, and the
CS:GO set is compared with the CS2 set. String presence is evidence that a name is in the binary, not that an entity, input or convar
works (or is reachable from a map); string absence is evidence that the name is not stored as plain text, not that the feature is gone.

  python dlldiff.py diff [--csgo-bin DIR] [--cs2-root DIR] [--out DIR] [--no-fgd] [--crosscheck FILE.md ...] [--uses FILE.vmf ...] [--limit N]

  --crosscheck   every backticked entity name in a Markdown file (e.g. docs/reference/cs2-gotchas.md) with its status
  --uses         the classnames a CS:GO VMF uses ("classname" "x"), with counts and status (several allowed; only names are reported)
  python dlldiff.py scan <file.dll> [--json]                 the categories found in one DLL (counts, or everything as JSON)
  python dlldiff.py strings <file.dll> [--grep REGEX] [--min 4]   raw string runs (stdout only)
  python dlldiff.py info <file.dll>                          file version, PE timestamp, machine, size, sha256

diff compares CS:GO's <csgo-bin>/server.dll + client.dll (default C:\\cscontent\\bin, the legacy csgo folder; env CSGO_BIN) with CS2's
game/csgo/bin/win64/server.dll + client.dll (root from env CS2_ROOT or the default Steam path). "Extra" DLLs (CS2: game/bin/win64/engine2.dll,
game/csgo/bin/win64/host.dll and matchmaking.dll; CS:GO: matchmaking.dll, client_panorama.dll) are scanned too but only used to stop a
name being called removed / added when it simply lives in another DLL (the CS:GO engine.dll is not in the legacy folder, so a like-for-
like engine comparison is not possible). Writes <out>/dlldiff.json and <out>/dlldiff.md (default: the system temp folder); refuses an
--out inside either game folder. Reads the game folders only.

Categories (each a heuristic; see NOISE below):
  entities   lower-case names with an entity prefix (prop_, func_, trigger_, logic_, game_, point_, env_, info_ ...). "linked" when a C++
             class name whose letters the entity's words spell (prop_dynamic / CDynamicProp, link_score >= LINK_MIN) sits within
             LINK_WINDOW strings of it, as the entity factory tables store the pair. Unlinked names are listed apart (noisier).
  schema     C++ class names (CFoo strings and MSVC RTTI .?AVCFoo@@) and member names (m_xxx): CS2's schema system keeps these as text.
  inputs     CS:GO: InputXxx datamap function names (-> Xxx). CS2: Class_API::Xxx entries (-> Xxx, with the classes that have it).
             An input "absent" from CS2 has neither an API entry nor any plain string of its name anywhere in the CS2 DLLs.
  outputs    OnXxx strings and m_OnXxx members, both games.
  convars    lower-case names with a console prefix (sv_, mp_, r_, cl_, bot_, snd_, mat_ ...); concommands look the same and are counted too.
  keyvalues  CS:GO: the lower-case string stored just before an m_ member (DEFINE_KEYFIELD's external name). A CS:GO key is "kept" when
             any CS2 string equals it. With the FGDs, CS2's own FGD keys absent from every CS:GO string are listed as added (FGD-derived).

NOISE: entity prefixes also start game events (player_death), convars (prop_active_gib_limit), concommands (prop_dynamic_create) and
data block names (prop_data); "linked" filters most of these but not all. CS2 keeps some CS:GO class names it no longer spawns from a
map (prop_physics_respawnable is in CS2's server.dll but in no CS2 FGD). Names built at run time or hashed never show up.

The JSON report carries "level": "untested" and "manual_check_required": true (docs/reference/compatibility.md): a scan of binaries
proves nothing about the game's behaviour. Labels say "string scan of <dll> build <file version / date>".
"""
import datetime, hashlib, json, os, re, struct, sys, tempfile

CS2_DEFAULT = r'C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive'
CSGO_BIN_DEFAULT = r'C:\cscontent\bin'
LINK_WINDOW = 4                 # strings either side of an entity name searched for its C++ class
LINK_MIN = 0.6                  # link_score needed: the entity's words spell most of the class name
MIN_LEN = 4

ENTITY_PREFIXES = ('ambient', 'beam', 'cable', 'chicken', 'color', 'cycler', 'env', 'filter', 'func', 'game', 'hostage', 'info',
                   'item', 'keyframe', 'light', 'logic', 'math', 'momentary', 'move', 'path', 'phys', 'planted', 'player', 'point',
                   'postprocess', 'prop', 'shadow', 'sky', 'skybox', 'trigger', 'water', 'weapon')
CONVAR_PREFIXES = ('ai', 'ammo', 'bot', 'cam', 'cash', 'cc', 'cl', 'con', 'cs', 'debug', 'demo', 'dev', 'engine', 'ent', 'ff',
                   'fog', 'fps', 'host', 'hud', 'inferno', 'joy', 'log', 'mat', 'mm', 'molotov', 'mp', 'nav', 'net', 'r', 'ragdoll',
                   'rcon', 'rr', 'sk', 'snd', 'spec', 'sv', 'survival', 'think', 'tv', 'ui', 'vgui', 'voice', 'vprof')

_ENT = re.compile(r'^(?:%s)_[a-z0-9_]*[a-z0-9]$' % '|'.join(ENTITY_PREFIXES))
_CVAR = re.compile(r'^(?:%s)_[a-z0-9_]*[a-z0-9]$' % '|'.join(CONVAR_PREFIXES))
_CCLASS = re.compile(r'^C[A-Z][A-Za-z0-9_]{1,80}$')
_RTTI = re.compile(r'^\.\?A[VU](C[A-Z][A-Za-z0-9_]{1,80})@@$')
_MEMBER = re.compile(r'^m_[A-Za-z0-9_]{1,80}$')
_INPUT_CSGO = re.compile(r'^Input([A-Z][A-Za-z0-9]{1,60})$')
_INPUT_API = re.compile(r'^(C[A-Za-z0-9_]{1,80})_API::([A-Z][A-Za-z0-9]{1,60})$')
_OUTPUT = re.compile(r'^(?:m_)?(On[A-Z][A-Za-z0-9]{1,60})$')
_KEYNAME = re.compile(r'^[a-z][a-z0-9_]{1,40}$')
_INPUT_NOISE = re.compile(r'(?:System|Service|Version)\d*$|\d{3}$')
_ASCII = re.compile(rb'[\x20-\x7e]{%d,}' % MIN_LEN)
_UTF16 = re.compile(rb'(?:[\x20-\x7e]\x00){%d,}' % MIN_LEN)


# ---------------------------------------------------------------- strings

def scan_strings(data, min_len=MIN_LEN):
    """[(offset, text)] for ASCII runs (in file order) and the set of UTF-16LE runs"""
    ascii_re = _ASCII if min_len == MIN_LEN else re.compile(rb'[\x20-\x7e]{%d,}' % min_len)
    utf_re = _UTF16 if min_len == MIN_LEN else re.compile(rb'(?:[\x20-\x7e]\x00){%d,}' % min_len)
    runs = [(m.start(), m.group().decode('ascii')) for m in ascii_re.finditer(data)]
    wide = {m.group().decode('utf-16-le') for m in utf_re.finditer(data)}
    return runs, wide


def _vs_string(data, key):
    """a value from the PE version resource (UTF-16LE 'key\\0', padding, value\\0)"""
    k = (key + '\0').encode('utf-16-le')
    i = data.find(k)
    if i < 0: return ''
    j = i + len(k)
    while j < len(data) - 1 and data[j:j + 2] == b'\0\0': j += 2
    m = re.match(rb'((?:[\x20-\x7e]\x00){1,64})', data[j:j + 130])
    return m.group(1).decode('utf-16-le').strip() if m else ''


def pe_info(data):
    """{machine, pe_timestamp (UTC ISO), file_version, product_version}; empty values when it isn't a PE file"""
    out = {'machine': '', 'pe_timestamp': '', 'file_version': _vs_string(data, 'FileVersion'),
           'product_version': _vs_string(data, 'ProductVersion')}
    if data[:2] == b'MZ' and len(data) > 0x40:
        pe = struct.unpack_from('<I', data, 0x3c)[0]
        if data[pe:pe + 4] == b'PE\0\0' and len(data) >= pe + 12:
            mach, _n, ts = struct.unpack_from('<HHI', data, pe + 4)
            out['machine'] = {0x14c: 'x86', 0x8664: 'x64', 0xaa64: 'arm64'}.get(mach, hex(mach))
            if ts: out['pe_timestamp'] = datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime('%Y-%m-%d %H:%M:%SZ')
    return out


def file_info(path, data):
    st = os.stat(path)
    d = {'path': path, 'name': os.path.basename(path), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
         'mtime': datetime.datetime.fromtimestamp(st.st_mtime).strftime('%Y-%m-%d %H:%M')}
    d.update(pe_info(data))
    return d


def build_label(info):
    """'server.dll build 1.38.7.9 / 2026-12-17' style label (file version, else PE date, else file date)"""
    ver = info.get('file_version') or info.get('product_version') or ''
    date = (info.get('pe_timestamp') or '')[:10] or info.get('mtime', '')[:10]
    return '%s build %s' % (info['name'], ' / '.join(x for x in (ver, date) if x) or 'unknown')


# ---------------------------------------------------------------- extraction

def link_score(entity, cclass):
    """how much of a C++ class name the entity name's words spell: prop_dynamic / CDynamicProp = 1.0,
    env_sprite / CSpriteOriented = 0.43 (6 of 14 letters). Only words of 2+ letters count, each once."""
    body = cclass[1:].lower()
    if body.endswith('_api'): body = body[:-4]
    if not body: return 0.0
    got, used = 0, set()
    for w in sorted(set(entity.split('_')), key=len, reverse=True):
        if len(w) < 2: continue
        k = body.find(w)
        while k >= 0 and any(x in used for x in range(k, k + len(w))): k = body.find(w, k + 1)
        if k >= 0:
            used.update(range(k, k + len(w))); got += len(w)
    return got / len(body)


def extract(runs, wide):
    """the categories of one DLL: {entities: {name: cclass or ''}, cclasses, members, inputs: {name: [owners]}, outputs,
    convars, keyfields, all}"""
    texts = [t for _, t in runs]
    every = set(texts) | wide
    ents, inputs, keyfields = {}, {}, set()
    cclasses, members, outputs, convars = set(), set(), set(), set()
    for s in every:
        if _CCLASS.match(s): cclasses.add(s)
        elif _MEMBER.match(s): members.add(s)
        m = _RTTI.match(s)
        if m: cclasses.add(m.group(1))
        m = _OUTPUT.match(s)
        if m: outputs.add(m.group(1))
        m = _INPUT_CSGO.match(s)
        if m and not _INPUT_NOISE.search(s): inputs.setdefault(m.group(1), [])
        m = _INPUT_API.match(s)
        if m: inputs.setdefault(m.group(2), []).append(m.group(1))
        if _CVAR.match(s): convars.add(s)
        if _ENT.match(s) and len(s) <= 64: ents.setdefault(s, '')
    # linking and keyfields need file order (ASCII runs only: the tables are ASCII)
    for i, (off, t) in enumerate(runs):
        if t in ents and not ents[t]:
            near = [runs[j][1] for j in range(max(0, i - LINK_WINDOW), min(len(runs), i + LINK_WINDOW + 1)) if j != i]
            best = max(((link_score(t, n), n) for n in near if _CCLASS.match(n)), default=(0, ''))
            if best[0] >= LINK_MIN: ents[t] = best[1]
        if _MEMBER.match(t) and i and _KEYNAME.match(runs[i - 1][1]) and not _CVAR.match(runs[i - 1][1]) \
                and not _ENT.match(runs[i - 1][1]) and off - (runs[i - 1][0] + len(runs[i - 1][1])) <= 16:
            keyfields.add(runs[i - 1][1])
    for k in inputs: inputs[k] = sorted(set(inputs[k]))
    return {'entities': ents, 'cclasses': cclasses, 'members': members, 'inputs': inputs, 'outputs': outputs,
            'convars': convars, 'keyfields': keyfields, 'all': every}


def scan_file(path):
    with open(path, 'rb') as f: data = f.read()
    runs, wide = scan_strings(data)
    info = file_info(path, data)
    info['strings_ascii'], info['strings_utf16'] = len(runs), len(wide)
    info['label'] = 'string scan of ' + build_label(info)
    return info, extract(runs, wide)


def merge(scans):
    """one side's categories from several [(info, cats)]: names -> [dll names]"""
    side = {'entities': {}, 'cclasses': {}, 'members': {}, 'inputs': {}, 'outputs': {}, 'convars': {}, 'keyfields': {}, 'all': set(),
            'linked': {}, 'owners': {}}
    for info, c in scans:
        dll = info['name']
        for cat in ('entities', 'cclasses', 'members', 'inputs', 'outputs', 'convars', 'keyfields'):
            for n in c[cat]: side[cat].setdefault(n, []).append(dll)
        for n, cls in c['entities'].items():
            if cls: side['linked'].setdefault(n, cls)
        for n, own in c['inputs'].items():
            side['owners'].setdefault(n, set()).update(own)
        side['all'] |= c['all']
    return side


# ---------------------------------------------------------------- diff

def _three(a, b, b_extra_all, a_extra_all):
    """removed / added / kept between name sets; a name in the other side's extra DLLs is 'elsewhere', not removed / added"""
    removed = sorted(n for n in a if n not in b and n not in b_extra_all)
    added = sorted(n for n in b if n not in a and n not in a_extra_all)
    kept = sorted(n for n in a if n in b)
    moved = sorted(n for n in a if n not in b and n in b_extra_all)
    return {'removed': removed, 'added': added, 'kept': kept, 'only_in_other_cs2_dlls': moved,
            'counts': {'csgo': len(a), 'cs2': len(b), 'removed': len(removed), 'added': len(added), 'kept': len(kept)}}


def diff(csgo, cs2, csgo_extra, cs2_extra, fgd=None):
    """csgo / cs2: merged primary sides; *_extra: merged extra-DLL sides (may be empty). fgd: an fgdcat.Catalog or None."""
    cs2_all, csgo_all = cs2['all'] | cs2_extra['all'], csgo['all'] | csgo_extra['all']
    rep = {}
    # entities. Headline: names linked to a C++ class on one side (strong evidence they were / are entity classes);
    # removed = a CS:GO linked name with no CS2 string at all, added = a CS2 linked name with no CS:GO string at all,
    # kept = a CS:GO linked name that is a CS2 string (kept_linked: linked in CS2 too).
    a, b = set(csgo['linked']), set(cs2['linked'])
    removed = sorted(n for n in a if n not in cs2_all)
    added = sorted(n for n in b if n not in csgo_all)
    kept = sorted(n for n in a if n in cs2['all'])
    rep['entities'] = {'removed': removed, 'added': added, 'kept': kept, 'kept_linked': sorted(n for n in kept if n in b),
                       'only_in_other_cs2_dlls': sorted(n for n in a if n not in cs2['all'] and n in cs2_all),
                       'classes': {n: {'csgo': csgo['linked'].get(n, ''), 'cs2': cs2['linked'].get(n, '')} for n in kept},
                       'counts': {'csgo': len(a), 'cs2': len(b), 'removed': len(removed), 'added': len(added), 'kept': len(kept)}}
    # the rest: entity-like names linked on neither side (events, convars, data names mixed in)
    ua = {n for n in csgo['entities'] if n not in a and n not in b}
    ub = {n for n in cs2['entities'] if n not in a and n not in b}
    r = _three(ua, ub, cs2_all - ub, csgo_all - ub)
    r['removed'] = [n for n in ua if n not in cs2_all]; r['removed'].sort()
    r['added'] = sorted(n for n in ub if n not in csgo_all)
    r['counts'].update(removed=len(r['removed']), added=len(r['added']))
    r.pop('only_in_other_cs2_dlls')
    rep['entity_names_unlinked'] = r
    rep['schema_classes'] = _three(set(csgo['cclasses']), set(cs2['cclasses']), cs2_all, csgo_all)
    rep['schema_members'] = _three(set(csgo['members']), set(cs2['members']), cs2_all, csgo_all)
    # inputs: CS:GO InputX vs CS2 Class_API::X; "absent" = no plain string X in CS2 either
    a, b = set(csgo['inputs']), set(cs2['inputs'])
    r = _three(a, b, set(), set())
    r['absent'] = [n for n in r['removed'] if n not in cs2_all]
    r['no_api_but_string'] = [n for n in r['removed'] if n in cs2_all]
    r['added'] = [n for n in r['added'] if n not in csgo_all]
    r['counts'].update(absent=len(r['absent']), added=len(r['added']))
    r['cs2_owners'] = {n: sorted(cs2['owners'].get(n, ())) for n in r['kept'] + r['added']}
    rep['inputs'] = r
    rep['outputs'] = _three(set(csgo['outputs']), set(cs2['outputs']), cs2_all, csgo_all)
    rep['convars'] = _three(set(csgo['convars']), set(cs2['convars']), cs2_all, csgo_all)
    kf = set(csgo['keyfields'])
    rep['keyvalues'] = {'removed': sorted(k for k in kf if k not in cs2_all), 'kept': sorted(k for k in kf if k in cs2_all),
                        'added': [], 'method': 'CS:GO keyfield names (string before an m_ member); kept = any CS2 string equals it'}
    if fgd is not None:
        fkeys = set()
        for c in fgd.classes.values():
            fkeys.update(k for k in c.keys if _KEYNAME.match(k))
        rep['keyvalues']['added'] = sorted(k for k in fkeys if k not in csgo_all and k in cs2_all)
        rep['keyvalues']['method'] += '; added = CS2 FGD keys in a CS2 DLL string and in no CS:GO string'
        rep['fgd'] = fgd_check(rep, fgd, cs2, cs2_all)
    rep['keyvalues']['counts'] = {k: len(rep['keyvalues'][k]) for k in ('removed', 'kept', 'added')}
    return rep


def fgd_check(rep, fgd, cs2, cs2_all=None):
    """how far the string scan agrees with the installed CS2 FGDs (Hammer's entity list, inputs, outputs)"""
    cs2_all = cs2['all'] if cs2_all is None else cs2_all
    ent = rep['entities']
    removed_in_fgd = [n for n in ent['removed'] if fgd.is_entity(n)]
    kept_not_fgd = [n for n in ent['kept'] if not fgd.is_entity(n)]
    added_in_fgd = [n for n in ent['added'] if fgd.is_entity(n)]
    fgd_ents = sorted(c.name.lower() for c in fgd.classes.values() if fgd.is_entity(c.name))
    fgd_no_string = [n for n in fgd_ents if n not in cs2['all']]
    f_in, f_out = set(), set()
    for c in fgd.classes.values():
        f_in.update(v[0] for v in c.inputs.values()); f_out.update(v[0] for v in c.outputs.values())
    api = {n for n, own in cs2['owners'].items() if own}
    io = {'fgd_inputs': len(f_in), 'fgd_inputs_with_api_entry': len(f_in & api), 'fgd_inputs_found': len(f_in & (api | cs2_all)),
          'fgd_inputs_no_string': sorted(f_in - api - cs2_all), 'fgd_outputs': len(f_out),
          'fgd_outputs_as_string': len(f_out & cs2_all), 'fgd_outputs_no_string': sorted(f_out - cs2_all)}
    return {
        'io': io,
        'removed_agree': len(ent['removed']) - len(removed_in_fgd), 'removed_but_in_fgd': removed_in_fgd,
        'kept_agree': len(ent['kept']) - len(kept_not_fgd), 'kept_but_not_in_fgd': kept_not_fgd,
        'added_in_fgd': len(added_in_fgd), 'added_not_in_fgd': len(ent['added']) - len(added_in_fgd),
        'fgd_entities': len(fgd_ents), 'fgd_entities_without_cs2_string': fgd_no_string,
        'note': 'agree = a removed name is not a CS2 FGD entity / a kept name is one. The FGD is what Hammer offers, not proof of '
                'what spawns.'}


def crosscheck(text, csgo, cs2, cs2_extra, fgd=None):
    """every backticked entity-like name in a Markdown text: in CS:GO strings, in CS2 strings, in CS2 FGD"""
    names = sorted({m for m in re.findall(r'`([a-z][a-z0-9_]+)`', text) if _ENT.match(m)})
    cs2_all = cs2['all'] | cs2_extra['all']
    out = []
    for n in names:
        row = {'name': n, 'csgo': n in csgo['all'], 'cs2': n in cs2_all, 'csgo_linked': n in csgo['linked'],
               'cs2_linked': n in cs2['linked']}
        if fgd is not None: row['cs2_fgd'] = fgd.is_entity(n)
        out.append(row)
    return out


def classes_used(text):
    """{classname: count} from VMF / KV text ("classname" "x")"""
    out = {}
    for c in re.findall(r'"classname"\s+"([^"]+)"', text):
        c = c.lower(); out[c] = out.get(c, 0) + 1
    return out


def uses_table(used, csgo, cs2, cs2_extra, fgd=None):
    """each class the given maps use, most used first: in CS:GO strings, CS2 strings, CS2 FGD"""
    cs2_all = cs2['all'] | cs2_extra['all']
    rows = []
    for n, k in sorted(used.items(), key=lambda kv: (-kv[1], kv[0])):
        row = {'name': n, 'count': k, 'csgo': n in csgo['all'], 'cs2': n in cs2_all, 'csgo_linked': n in csgo['linked'],
               'cs2_linked': n in cs2['linked']}
        if fgd is not None: row['cs2_fgd'] = fgd.is_entity(n)
        rows.append(row)
    return rows


# ---------------------------------------------------------------- report

def _names(lst, limit):
    if not lst: return '(none)'
    more = '' if len(lst) <= limit else ' ... and %d more (full list in dlldiff.json)' % (len(lst) - limit)
    return ', '.join('`%s`' % n for n in lst[:limit]) + more


def markdown(report, limit=150):
    L = ['# CS:GO vs CS2 DLL string diff (dlldiff.py)', '',
         'Method: **string scan** (printable ASCII + UTF-16LE runs). A name present is in the binary; that does not mean the entity, '
         'input or convar works or can be used from a map. A name absent is not stored as plain text; it may still exist under '
         'another name, be built at run time, or be hashed. Level: Untested (no game was run).', '']
    for side in ('csgo', 'cs2'):
        b = report.get('builds', {}).get(side) or {}
        if b: L.append('%s game build (steam.inf): PatchVersion %s, ClientVersion %s, %s' %
                       (side.upper(), b.get('PatchVersion', '?'), b.get('ClientVersion', '?'), b.get('VersionDate', '?')))
        L.append('**%s**: ' % side.upper() + '; '.join(d['label'] for d in report['dlls'][side]))
        if report['dlls'].get(side + '_extra'):
            L.append('  extra (only to place names found elsewhere): ' + '; '.join(d['label'] for d in report['dlls'][side + '_extra']))
        L.append('')
    d = report['diff']
    titles = (('entities', 'Entity classes (linked to a C++ class name)'), ('entity_names_unlinked', 'Entity-like names, not linked (noisier)'),
              ('inputs', 'Inputs'), ('outputs', 'Outputs'), ('convars', 'Convars and concommands'), ('keyvalues', 'Keyvalue names'),
              ('schema_classes', 'C++ / schema class names'), ('schema_members', 'Member (m_) names'))
    L += ['| Category | CS:GO | CS2 | removed | added | kept |', '|---|---|---|---|---|---|']
    for k, t in titles:
        c = d[k]['counts']
        L.append('| %s | %s | %s | %s | %s | %s |' % (t, c.get('csgo', ''), c.get('cs2', ''), c['removed'] if k != 'inputs' else
                                                    '%d (%d absent)' % (c['removed'], c['absent']), c['added'], c['kept']))
    L.append('')
    for k, t in titles:
        if k.startswith('schema'): continue
        r = d[k]
        L += ['## ' + t, '']
        if k == 'inputs':
            L += ['Removed, no string of the name anywhere in CS2: ' + _names(r['absent'], limit), '',
                  'No CS2 `_API::` entry, but the name is a CS2 string (often a keyvalue or another input): ' +
                  _names(r['no_api_but_string'], limit), '']
        else:
            L += ['Removed in CS2: ' + _names(r['removed'], limit), '']
            if r.get('only_in_other_cs2_dlls'):
                L += ['Not in CS2 server/client but in another CS2 DLL: ' + _names(r['only_in_other_cs2_dlls'], limit), '']
        L += ['Added in CS2: ' + _names(r['added'], limit), '']
        if k in ('entities', 'outputs', 'keyvalues'):
            L += ['Kept: ' + _names(r['kept'], limit), '']
        if k == 'entities':
            L += ['Kept and linked in CS2 too: %d of %d. Removed = linked in CS:GO and no CS2 string at all; added = linked in CS2 '
                  'and no CS:GO string at all.' % (len(r['kept_linked']), len(r['kept'])), '']
        if r.get('method'): L += ['Method: ' + r['method'], '']
    for k, t in titles:
        if k.startswith('schema'):
            r = d[k]
            L += ['## ' + t, '', 'Counts only in this report (%d removed, %d added, %d kept); lists in dlldiff.json.' %
                  (r['counts']['removed'], r['counts']['added'], r['counts']['kept']), '']
    f = d.get('fgd')
    if f:
        L += ['## Cross-check with the installed CS2 FGDs', '',
              '- Removed entity classes not in any CS2 FGD: %d of %d agree; in an FGD anyway: %s' %
              (f['removed_agree'], len(d['entities']['removed']), _names(f['removed_but_in_fgd'], limit)),
              '- Kept entity classes that are CS2 FGD entities: %d of %d; not in an FGD: %s' %
              (f['kept_agree'], len(d['entities']['kept']), _names(f['kept_but_not_in_fgd'], limit)),
              '- Added entity classes in an FGD: %d; not in an FGD (internal or client-side): %d' % (f['added_in_fgd'], f['added_not_in_fgd']),
              '- FGD entities with no string in the CS2 DLLs scanned: %d of %d: %s' %
              (len(f['fgd_entities_without_cs2_string']), f['fgd_entities'], _names(f['fgd_entities_without_cs2_string'], limit)),
              '- FGD input names: %d; with a CS2 `_API::` entry: %d; an entry or a plain CS2 string: %d. Neither: %s' %
              (f['io']['fgd_inputs'], f['io']['fgd_inputs_with_api_entry'], f['io']['fgd_inputs_found'],
               _names(f['io']['fgd_inputs_no_string'], limit)),
              '- FGD output names: %d; a CS2 string: %d. None: %s' %
              (f['io']['fgd_outputs'], f['io']['fgd_outputs_as_string'], _names(f['io']['fgd_outputs_no_string'], limit)), '']
    if report.get('uses'):
        u = report['uses']
        L += ['## Classes the given maps use (%d maps)' % len(u['files']), '',
              '| Class | Entities | CS:GO string | CS2 string | CS2 linked | CS2 FGD |', '|---|---|---|---|---|---|']
        yn = lambda v: 'yes' if v else ('no' if v is not None else '?')
        for r in u['rows']:
            L.append('| `%s` | %d | %s | %s | %s | %s |' % (r['name'], r['count'], yn(r['csgo']), yn(r['cs2']), yn(r['cs2_linked']),
                                                          yn(r.get('cs2_fgd'))))
        L.append('')
    for doc, rows in report.get('crosscheck', {}).items():
        L += ['## Names in %s' % doc, '', '| Name | CS:GO string | CS2 string | CS2 linked | CS2 FGD |', '|---|---|---|---|---|']
        yn = lambda v: 'yes' if v else ('no' if v is not None else '?')
        for r in rows:
            L.append('| `%s` | %s | %s | %s | %s |' % (r['name'], yn(r['csgo']), yn(r['cs2']), yn(r['cs2_linked']), yn(r.get('cs2_fgd'))))
        L.append('')
    return '\n'.join(L) + '\n'


def _inside(path, root):
    try:
        p, r = os.path.normcase(os.path.realpath(path)), os.path.normcase(os.path.realpath(root))
        return os.path.commonpath([p, r]) == r
    except ValueError:
        return False


def steam_inf(path):
    """{PatchVersion, ClientVersion, VersionDate, ...} from a steam.inf, or {} (the game build the DLLs came with)"""
    out = {}
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            for line in f:
                if '=' in line:
                    k, v = line.split('=', 1); out[k.strip()] = v.strip()
    except OSError:
        pass
    return out


def default_paths(csgo_bin, cs2_root):
    w64 = os.path.join(cs2_root, 'game', 'csgo', 'bin', 'win64')
    eng = os.path.join(cs2_root, 'game', 'bin', 'win64')
    return {'csgo': [os.path.join(csgo_bin, n) for n in ('server.dll', 'client.dll')],
            'csgo_extra': [os.path.join(csgo_bin, n) for n in ('matchmaking.dll', 'client_panorama.dll')],
            'cs2': [os.path.join(w64, n) for n in ('server.dll', 'client.dll')],
            'cs2_extra': [os.path.join(eng, 'engine2.dll'), os.path.join(w64, 'host.dll'), os.path.join(w64, 'matchmaking.dll')]}


def run_diff(paths, out_dir, fgd=None, crosscheck_files=(), limit=150, forbidden=(), uses_files=(), builds=None):
    for root in forbidden:
        if root and _inside(out_dir, root):
            raise SystemExit('refusing to write into a game folder: %s' % out_dir)
    scans, infos = {}, {}
    for side, files in paths.items():
        got = [scan_file(p) for p in files if os.path.isfile(p)]
        missing = [p for p in files if not os.path.isfile(p)]
        if side in ('csgo', 'cs2') and not got:
            raise SystemExit('no %s DLLs found: %s' % (side, ', '.join(files)))
        scans[side] = merge(got)
        infos[side] = [i for i, _ in got]
        for p in missing: print('[dlldiff] not found, skipped: %s' % p, file=sys.stderr)
    d = diff(scans['csgo'], scans['cs2'], scans.get('csgo_extra') or merge([]), scans.get('cs2_extra') or merge([]), fgd)
    report = {'tool': 'tools/dlldiff.py', 'method': 'string scan', 'level': 'untested', 'manual_check_required': True,
              'generated': datetime.datetime.now().strftime('%Y-%m-%d %H:%M'), 'dlls': infos, 'diff': d,
              'fgd_files': list(fgd.files) if fgd is not None else [], 'builds': builds or {}}
    if crosscheck_files:
        report['crosscheck'] = {}
        for p in crosscheck_files:
            with open(p, encoding='utf-8', errors='replace') as f:
                report['crosscheck'][os.path.basename(p)] = crosscheck(f.read(), scans['csgo'], scans['cs2'],
                                                                       scans.get('cs2_extra') or merge([]), fgd)
    if uses_files:
        used = {}
        for p in uses_files:
            with open(p, encoding='utf-8', errors='replace') as f:
                for n, k in classes_used(f.read()).items(): used[n] = used.get(n, 0) + k
        report['uses'] = {'files': [os.path.basename(p) for p in uses_files],
                          'rows': uses_table(used, scans['csgo'], scans['cs2'], scans.get('cs2_extra') or merge([]), fgd)}
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, 'dlldiff.json'), 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=1, default=sorted)
    with open(os.path.join(out_dir, 'dlldiff.md'), 'w', encoding='utf-8') as f:
        f.write(markdown(report, limit))
    return report


def _arg(argv, flag, default=None):
    if flag in argv:
        i = argv.index(flag)
        if i + 1 < len(argv): return argv[i + 1]
    return default


def main(argv):
    if len(argv) < 2 or argv[1] not in ('diff', 'scan', 'strings', 'info'):
        print(__doc__); return 2
    cmd = argv[1]
    if cmd == 'diff':
        csgo_bin = _arg(argv, '--csgo-bin', os.environ.get('CSGO_BIN') or CSGO_BIN_DEFAULT)
        cs2_root = _arg(argv, '--cs2-root', os.environ.get('CS2_ROOT') or CS2_DEFAULT)
        out = _arg(argv, '--out', os.path.join(tempfile.gettempdir(), 'dlldiff_' + datetime.date.today().strftime('%Y%m%d')))
        limit = int(_arg(argv, '--limit', '150'))
        cross = [argv[i + 1] for i, a in enumerate(argv[:-1]) if a == '--crosscheck']
        uses = [argv[i + 1] for i, a in enumerate(argv[:-1]) if a == '--uses']
        fgd = None
        if '--no-fgd' not in argv:
            try:
                sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
                import fgdcat
                fgd = fgdcat.load(cs2_root)
            except (ImportError, FileNotFoundError) as e:
                print('[dlldiff] no FGD cross-check: %s' % e, file=sys.stderr)
        rep = run_diff(default_paths(csgo_bin, cs2_root), out, fgd, cross, limit, forbidden=(cs2_root, os.path.dirname(csgo_bin)), uses_files=uses,
                       builds={'csgo': steam_inf(os.path.join(os.path.dirname(csgo_bin), 'steam.inf')),
                               'cs2': steam_inf(os.path.join(cs2_root, 'game', 'csgo', 'steam.inf'))})
        c = {k: v['counts'] for k, v in rep['diff'].items() if isinstance(v, dict) and 'counts' in v}
        print(json.dumps({'out': out, 'counts': c}, indent=1))
        return 0
    path = argv[2] if len(argv) > 2 else ''
    if not os.path.isfile(path):
        print('no such file: %s' % path, file=sys.stderr); return 2
    if cmd == 'info':
        with open(path, 'rb') as f: data = f.read()
        info = file_info(path, data)
        info['label'] = 'string scan of ' + build_label(info)
        print(json.dumps(info, indent=1)); return 0
    if cmd == 'strings':
        with open(path, 'rb') as f: data = f.read()
        runs, wide = scan_strings(data, int(_arg(argv, '--min', str(MIN_LEN))))
        pat = re.compile(_arg(argv, '--grep', ''))
        for t in [t for _, t in runs] + sorted(wide):
            if pat.search(t): print(t)
        return 0
    info, cats = scan_file(path)
    if '--json' in argv:
        out = {'dll': info, 'categories': {k: (sorted(v) if not isinstance(v, dict) else v) for k, v in cats.items() if k != 'all'}}
        print(json.dumps(out, indent=1, default=sorted))
    else:
        print(info['label'])
        for k, v in cats.items():
            if k != 'all': print('  %-10s %d' % (k, len(v)))
        print('  linked entities %d' % sum(1 for v in cats['entities'].values() if v))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
