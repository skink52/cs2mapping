"""resourcecompiler wrapper: one map with a named preset, single assets, and a build-log reader that says what went wrong.

  python rcompile.py asset <content file|glob> [...] [--list FILE] [--force] [--log FILE] [--json] [--dry-run]
                                                                                     compile assets (.vmat .vmdl .vtex .vpcf .vsndevts ...);
                                                                                     two or more go to the compiler as one -filelist run
  python rcompile.py map <map.vmap> [--preset fast|nav|full|final|entities|lighting] [--novis] [--threads N] [--log FILE] [--dry-run] [--json]
                     [--navcheck]                                                    --navcheck: run tools/navcheck.py on the fresh .vpk
                                                                                     (with the vmap's spawns and sites) after a good build
  python rcompile.py analyze <build log> [--json]                                    read a log someone else wrote (build_maps.ps1, Hammer)
  python rcompile.py presets                                                         the flags of every preset

A map build can take an hour: run it under the hang watchdog, e.g.
  python C:\\source1\\cs2port\\autoport\\watchdog.py --label "build mg_x" --expect 900 --heartbeat 60 --stall 900 --max 2700 --log logs\\mg_x_rc.log
         -- python rcompile.py map <vmap> --preset full --log logs\\mg_x_rc.log
and keep CS2 open from before the build to after it, or closed throughout (docs/porting/pipeline.md; build_maps.ps1 header).
The compiler runs without a console window (no focus stealing). It writes the .vpk to game\\csgo_addons\\<addon>\\maps\\ directly
(build_maps.ps1 instead goes through Hammer's outroot and copies; use that for the porting queue).

Result (JSON with --json): ok, exit_code, seconds, output (.vpk when fresh), summary {compiled, failed, skipped}, errors, warnings,
missing_assets, stage (last stage seen), nav_areas, nav_small (true under 200 areas), shadow_slots {assigned, failed, max_slot, lights}
(lights that got no baked shadow slot, most overlaps first; the worst light bake when the log holds several), warnings_pre (the map source read before the
build: --novis on a map with env_soundscape), navcheck (with --navcheck), hints (known causes and what to do).
--dry-run --json prints {dry_run, argv, warnings_pre} and compiles nothing.
ok = exit 0, no "N failed", no crash, and for maps a .vpk newer than the start.

Presets and log reading follow compiler.py in cs2-map-mcp by Rmgs123 (github.com/Rmgs123/cs2-map-mcp, MIT), merged with the full / final
argument lists skink52's build_maps.ps1 uses (steam audio, -rebake_surfacegraph) and the problems autoport.py looks for. Fresh code.
"""
import argparse, html, json, os, re, subprocess, sys, time

CS2_DEFAULT = r'C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive'
BASE = ['-fshallow', '-maxtextureres', '256', '-quiet', '-unbufferedio', '-noassert']
TAIL = ['-breakpad', '-nop4']
_SA = ['-sareverb', '-sareverb_threads', '{t}', '-sapaths', '-sacustomdata', '-sacustomdata_threads', '{t}']
PRESETS = {
    'fast': ['-world', '-phys', '-nolightmaps'],                                       # geometry, collision, entities; no baked light
    'nav': ['-world', '-phys', '-nav', '-gridnav', '-nolightmaps'],                     # + bot nav, still no bake
    'full': ['-world', '-rebake_surfacegraph', '-bakelighting', '-lightmapMaxResolution', '1024', '-lightmapVRadQuality', '1',
             '-phys', '-vis', '-nav'] + _SA,                                           # build_maps.ps1 "full"
    'final': ['-world', '-rebake_surfacegraph', '-bakelighting', '-lightmapMaxResolution', '2048', '-lightmapVRadQuality', '2',
              '-phys', '-vis', '-nav'] + _SA,                                          # build_maps.ps1 "final" (release light)
    'entities': ['-entities', '-rebake_surfacegraph', '-bakelighting', '-lightmapMaxResolution', '2048', '-lightmapVRadQuality', '2'],
    'lighting': ['-world', '-rebake_surfacegraph', '-bakelighting', '-lightmapMaxResolution', '2048', '-lightmapVRadQuality', '2'],
}
PARTIAL = {'entities', 'lighting'}   # these update an existing .vpk (Hammer's partial builds); they need an earlier full build

_SUMMARY = re.compile(r'(\d+)\s+compiled,\s+(\d+)\s+failed(?:,\s+(\d+)\s+skipped)?', re.I)
_ERROR = re.compile(r'\berror\b|\bfailed\b|\bfatal\b|access violation|0xc0000005|unable to|could not|cannot |too many charts|assertion', re.I)
_WARN = re.compile(r'\bwarning\b', re.I)
_NOISE = re.compile(r'\b0 failed|error\(s\): 0|errors: 0|no errors|failed: 0|_failed\b|errormodel|error\.vmdl|detail_prop_types\.vdata|'
                    r'fossilize|getfbxmaterialpath failed|-noassert|empty resource weak-reference', re.I)
_ASSET = r'([\w/\\.\- ]+?\.(?:vmat|vtex|vmdl|vpcf|vsnd|vsndevts|png|tga|psd|jpg|fbx|obj|dmx|smd|vmap|vsmart|vdata|vjs|vts|vxml|vcss|vpost)(?:_c)?)'
_MISSING = [re.compile(r'Failed loading resource "' + _ASSET + '"', re.I),
            re.compile(r'(?:missing|not found|can\'t find|cannot find|couldn\'t find|failed to (?:load|open))[^\n"]*?"?' + _ASSET, re.I),
            re.compile(r'ERROR_FILEOPEN[^\n]*?' + _ASSET, re.I)]
_COMPILE_ERR = re.compile(r'RESOURCE COMPILE ERROR: ([^\r\n]+)')
_NAV = re.compile(r'Nav mesh \([^)]*\) loaded with (\d+) nav areas', re.I)
# real lines (120 of skink52's build logs, Nov-Dec 2026): "Unable to assign light (<unnamed>) <4577> [light_omni2 @ 4358.9 -2305.2 784.0] a baked
# shadow index: has 4 overlaps (0 without slots), no available shadow slots", then "Assigned 5 Light Shadow Slots, 1 failed (max slot 3)."
_SLOTS = re.compile(r'Assigned (\d+) Light Shadow Slots, (\d+) failed(?: \(max slot (-?\d+)\))?', re.I)
_NOSLOT = re.compile(r'Unable to assign light \((.*?)\) <(\d+)> \[(\w+) @ (-?[\d.]+) (-?[\d.]+) (-?[\d.]+)\] a baked shadow index(?:: has (\d+) overlaps)?', re.I)
STAGES = [(re.compile(p, re.I), label) for p, label in [
    (r'VRAD3 - Distributed Lighting Tool', 'baking light (VRAD3, GPU)'),
    (r'VIS3: Build partitioned PVS|Building map visibility', 'visibility (slow on open maps)'),
    (r'Generated clusters for \d+ regions', 'visibility: merging clusters'),
    (r'Visibility complete', 'visibility done'),
    (r'>>NAVGEN', 'nav mesh'),
    (r'CSGO Compute AI Data', 'bot data (one core, no progress lines)'),
    (r'steam ?audio|sareverb|sapaths', 'steam audio'),
    (r'Nav mesh \([^)]*\) loaded with', 'writing the map')]]
HINTS = [
    ('.vpk Failed', 'the compiled map is locked, usually because CS2 or Hammer has it loaded: load another map (or close the tools) and build again'),
    ('No lightmap resolution volumes', 'add a mesh with materials/tools/toolslightmapres.vmat over the play area for a proper lightmap resolution'),
    ('Too many charts', 'more lightmap charts than a 2048 atlas holds: merge or drop small render-only pieces, or split the map'),
    ('no walkable seeds present', 'the nav mesh is EMPTY: add point_nav_walkable / func_nav_markup WALKABLESEED on the floor near spawns'),
    ('Unable to remove', 'another light bake of this addon was running (one _vrad3 folder per addon): build again when it is done'),
    ('unrecognized parent', 'a parented entity was dropped by the compiler: check parentname values (fgdcheck.py reports key_target)'),
    ('Failed to create physics hulls', 'some meshes got no physics hull: look for missing collision in game'),
    ('RESOURCE COMPILE ERROR', 'an asset failed to compile: see errors; recompile it alone with "rcompile.py asset <file>" to read its own log'),
    ('referencing missing material', 'a mesh uses a material with no compiled .vmat_c: map builds run with -fshallow and do not compile the '
     "addon's new materials. Compile them first (\"rcompile.py asset <content>/materials/<dir>/*.vmat\"), then build the map again so the "
     'light bake sees them'),
]
SLOT_HINT = ('%d light(s) got no baked shadow slot (CS2 has 4 where lights overlap; the worst is listed first in shadow_slots): turn shadows off or '
             'lower the range on some of the overlapping stationary lights, or make lights the map never switches static (directlight 1)')
SLOT_LIGHTS = 40
NAV_SMALL = 200
NAV_SMALL_HINT = ('the nav mesh is small (under %d areas; stock maps have 1,300-3,900): bots will only use part of the map. Fine if '
                  'bots are not used; otherwise add point_nav_walkable seeds on every floor and check it with tools/navcheck.py' % NAV_SMALL)
NOVIS_SOUNDSCAPE = ('soundscapes may be silent without -vis (reported by Source2Wiki docs/EngineTools/HammerEditor/visibility.md; '
                    'untested here)')
GPU_KEYS = ('gpu hang', 'device_lost', 'ray tracing', 'raytracing', 'vk_error', 'no suitable gpu')
GPU_HINT = 'baked light needs a GPU with hardware ray tracing and a current driver; without one use preset fast or nav'


def cs2_root():
    return os.environ.get('CS2_ROOT') or CS2_DEFAULT


def compiler_path(cs2=None):
    return os.path.join(cs2 or cs2_root(), 'game', 'bin', 'win64', 'resourcecompiler.exe')


def threads_default():
    return max(1, (os.cpu_count() or 4) - 2)       # leave room for the game, as build_maps.ps1 does


def preset_flags(preset, threads=None, novis=False):
    if preset not in PRESETS: raise ValueError('preset must be one of %s' % ', '.join(PRESETS))
    t = str(threads or threads_default())
    flags = [x.replace('{t}', t) for x in PRESETS[preset]]
    return [f for f in flags if f != '-vis'] if novis else flags


def map_argv(vmap, preset='fast', threads=None, novis=False, cs2=None, outroot=None):
    t = str(threads or threads_default())
    argv = [compiler_path(cs2), '-threads', t] + BASE + ['-i', _real(vmap)] + preset_flags(preset, t, novis) + TAIL
    if outroot: argv += ['-outroot', outroot]
    return argv


def _real(p):
    """the compiler finds the addon from the path, so junctions (C:\\source1\\links\\...) are resolved first"""
    return os.path.realpath(p).replace('\\', '/')


def asset_argv(paths, force=False, cs2=None, threads=None, filelist=None):
    """one -i per path, or -filelist <file> (one path per line, UTF-8, no BOM) when filelist is given: a long batch stays one
    compiler run without hitting Windows' 32k command-line limit (the -filelist route follows Hammer5Tools' CompilerService, MIT)"""
    argv = [compiler_path(cs2), '-threads', str(threads or threads_default()), '-nop4', '-quiet']
    if filelist: argv += ['-filelist', filelist]
    else:
        for p in paths: argv += ['-i', _real(p)]
    return argv + (['-f'] if force else [])


def expand_inputs(paths, listfile=None):
    """the inputs: paths as given (globs with * ? [ ] expanded, ** crosses folders), plus the lines of listfile (# comments);
    sorted and without duplicates, so a batch is the same whichever way it was asked for"""
    import glob as _glob
    items = list(paths or [])
    if listfile:
        with open(listfile, encoding='utf-8-sig') as f:
            items += [ln.strip() for ln in f if ln.strip() and not ln.lstrip().startswith('#')]
    out = []
    for p in items:
        out += sorted(_glob.glob(p, recursive=True)) if any(c in p for c in '*?[') else [p]
    seen, res = set(), []
    for p in out:
        k = os.path.normcase(os.path.realpath(p))
        if k not in seen: seen.add(k); res.append(p)
    return res


def read_log(path):
    """a log as text: build_maps.ps1's Tee-Object writes UTF-16 with a BOM on Windows PowerShell 5.1"""
    with open(path, 'rb') as f: raw = f.read()
    if raw[:2] in (b'\xff\xfe', b'\xfe\xff'): return raw.decode('utf-16', 'replace')
    if raw[:3] == b'\xef\xbb\xbf': raw = raw[3:]
    return raw.decode('utf-8', 'replace')


def addon_and_map(vmap):
    """(addon, map name) from <CS2>/content/csgo_addons/<addon>/maps/<map>.vmap (or <addon>/maps/<map>.vmap through a junction)"""
    parts = os.path.normpath(os.path.abspath(vmap)).split(os.sep)
    low = [p.lower() for p in parts]
    name = os.path.splitext(parts[-1])[0]
    if 'csgo_addons' in low:
        i = len(low) - 1 - low[::-1].index('csgo_addons')
        return parts[i + 1], name
    return (parts[-3] if len(parts) > 2 and low[-2] == 'maps' else None), name


def compiled_map(vmap, cs2=None):
    """the .vpk the compiler writes for this map (subfolders under maps/ kept)"""
    addon, name = addon_and_map(vmap)
    if not addon: return None
    parts = os.path.normpath(os.path.abspath(vmap)).split(os.sep)
    low = [p.lower() for p in parts]
    i = len(low) - 1 - low[::-1].index('maps') if 'maps' in low[:-1] else len(parts) - 1
    sub = parts[i + 1:-1]
    return os.path.join(cs2 or cs2_root(), 'game', 'csgo_addons', addon, 'maps', *sub, name + '.vpk')


def plain(text):
    """build logs as plain lines: Hammer's builds log with -html (escaped text, <br/> line breaks, <font> colours)"""
    if '<br' in text or '<font' in text:
        text = re.sub(r'<[^>\n]{1,80}>', '', re.sub(r'<br\s*/?>', '\n', text))
    return html.unescape(text)


def _dedupe(items, limit):
    seen, out = set(), []
    for x in items:
        if x not in seen:
            seen.add(x); out.append(x)
    return out[:limit], len(seen)


def shadow_slots(text):
    """{assigned, failed, max_slot, lights: [{name, id, cls, at, overlaps}]} from the light bake's lines, None when the log has none. A log can hold
    several bakes (a map and its skybox, a repeated pass): the one with the most failures counts, so a clean skybox can't hide the map's"""
    best, start = None, 0
    for m in _SLOTS.finditer(text):
        failed = int(m.group(2))
        if best is None or failed > best['failed']:
            lights = {}
            for u in _NOSLOT.finditer(text, start, m.start()):
                lights[u.group(2)] = {'name': '' if u.group(1) == '<unnamed>' else u.group(1), 'id': int(u.group(2)), 'cls': u.group(3),
                                      'at': [float(u.group(i)) for i in (4, 5, 6)], 'overlaps': int(u.group(7) or 0)}
            best = {'assigned': int(m.group(1)), 'failed': failed, 'max_slot': int(m.group(3)) if m.group(3) else None,
                    'lights': sorted(lights.values(), key=lambda x: (-x['overlaps'], x['id']))[:SLOT_LIGHTS]}
        start = m.end()
    return best


def analyze(text):
    """what a build or compile log says: summary, errors, warnings, missing assets, stage, nav areas, shadow slots, hints"""
    text = plain(text)
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    summary = None
    for m in _SUMMARY.finditer(text):
        summary = {'compiled': int(m.group(1)), 'failed': int(m.group(2)), 'skipped': int(m.group(3) or 0)}
    errors, n_err = _dedupe([ln for ln in lines if _ERROR.search(ln) and not _NOISE.search(ln) and 'Failed loading resource' not in ln
                             and not _SLOTS.search(ln) and not _NOSLOT.search(ln)], 40)             # those two: under shadow_slots
    warnings, n_warn = _dedupe([ln for ln in lines if _WARN.search(ln) and not _NOISE.search(ln)], 40)
    missing = set()
    for rx in _MISSING:
        for m in rx.finditer(text):
            p = m.group(1).strip().replace('\\', '/')
            missing.add(p[:-2] if p.endswith('_c') else p)
    missing -= {'scripts/detail_prop_types.vdata'}
    stage, best = None, -1
    for rx, label in STAGES:
        for m in rx.finditer(text):
            if m.start() > best: best, stage = m.start(), label
    low = text.lower()
    hints = [h for key, h in HINTS if key.lower() in low]
    crashed = any('.mdmp' in e.lower() or 'access violation' in e.lower() or '0xc0000005' in e.lower() for e in errors)
    if any(k in e.lower() for e in errors for k in GPU_KEYS): hints.append(GPU_HINT)
    out = {'summary': summary, 'errors': errors, 'error_count': n_err, 'warnings': warnings, 'warning_count': n_warn,
           'compile_errors': sorted(set(_COMPILE_ERR.findall(text)))[:40], 'missing_assets': sorted(missing)[:60],
           'stage': stage, 'crashed': crashed, 'hints': hints}
    nav = _NAV.findall(text)
    if nav:
        out['nav_areas'] = int(nav[-1]); out['nav_small'] = out['nav_areas'] < NAV_SMALL
        if out['nav_small']: out['hints'].append(NAV_SMALL_HINT)
    slots = shadow_slots(text)
    if slots:
        out['shadow_slots'] = slots
        if slots['failed']: out['hints'].append(SLOT_HINT % slots['failed'])
    return out


def source_warnings(vmap, novis=False):
    """warnings from the map source before a build: --novis on a map with an env_soundscape (the class name is plain text in both
    the text and the binary .vmap)"""
    out = []
    if novis:
        try:
            with open(vmap, 'rb') as f: data = f.read()
        except OSError: data = b''
        if b'env_soundscape' in data: out.append(NOVIS_SOUNDSCAPE)
    return out


def navcheck_report(vpk, vmap=None):
    """tools/navcheck.py on a compiled map: {errors, warnings, findings (no info lines), checked}; {error: why} when it can't read"""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import navcheck
    try: r = navcheck.run(vpk, vmap if vmap and os.path.exists(vmap) else None)
    except Exception as ex: return {'error': '%s: %s' % (type(ex).__name__, ex)}
    return {'errors': r['errors'], 'warnings': r['warnings'], 'checked': r['checked'],
            'findings': [f for f in r['findings'] if f['severity'] != 'info']}


def _run(argv, log, timeout, cwd=None):
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)          # no console window: never take focus from a fullscreen game
    t0 = time.time()
    with open(log, 'w', encoding='utf-8', errors='replace') if log else open(os.devnull, 'w') as f:
        p = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, cwd=cwd, creationflags=flags,
                             text=True, encoding='utf-8', errors='replace')
        chunks = []
        try:
            for line in p.stdout:
                chunks.append(line); f.write(line); f.flush()
                if timeout and time.time() - t0 > timeout:
                    p.kill(); k = '[rcompile] killed after %d s (time limit: --timeout)\n' % timeout; chunks.append(k); f.write(k); break
        finally:
            code = p.wait()
    return code, ''.join(chunks), round(time.time() - t0, 1)


def _level(res):
    """how far this result goes, in the words of docs/reference/compatibility.md: a clean compile is "compiled" and nothing more.
    Nobody has looked at the result, so a person still has to (Hammer, then in game)."""
    res['level'] = 'compiled' if res.get('ok') else 'untested'
    res['manual_check_required'] = True
    return res


def build_map(vmap, preset='fast', threads=None, novis=False, log=None, timeout=None, cs2=None, navcheck=False):
    rc = compiler_path(cs2)
    if not os.path.exists(rc): raise FileNotFoundError('resourcecompiler.exe not found at %s' % rc)
    if not os.path.exists(vmap): raise FileNotFoundError(vmap)
    vpk = compiled_map(vmap, cs2)
    if preset in PARTIAL and not (vpk and os.path.exists(vpk)):
        raise RuntimeError('preset %s updates an existing build, and %s does not exist: build full first' % (preset, vpk))
    t0 = time.time()
    code, text, secs = _run(map_argv(vmap, preset, threads, novis, cs2), log, timeout, os.path.dirname(rc))
    res = analyze(text)
    fresh = bool(vpk and os.path.exists(vpk) and os.path.getmtime(vpk) >= t0 - 2)
    res.update({'exit_code': code, 'seconds': secs, 'output': vpk if fresh else None, 'preset': preset,
                'ok': code == 0 and fresh and not (res['summary'] or {}).get('failed') and not res['crashed']})
    pre = source_warnings(vmap, novis)
    if pre: res['warnings_pre'] = pre
    if navcheck and res['ok']: res['navcheck'] = navcheck_report(vpk, vmap)
    _level(res)
    if code == 0 and not fresh: res['note'] = 'the compiler exited 0 but wrote no new .vpk (%s)' % vpk
    return res


def compile_assets(paths, force=False, log=None, timeout=None, cs2=None):
    """timeout: seconds, 0 = none. Left out: 10 minutes, or one minute per input when that is more (27 Dec 2026: 86 guns and materials beside
    a nav build took over 10 minutes and were killed twice at the old fixed 600 s, with nothing in the output that said so)."""
    if timeout is None: timeout = max(600, 60 * len(paths))
    rc = compiler_path(cs2)
    if not os.path.exists(rc): raise FileNotFoundError('resourcecompiler.exe not found at %s' % rc)
    if not paths: raise FileNotFoundError('no input files')
    missing = [p for p in paths if not os.path.exists(p)]
    if missing: raise FileNotFoundError(', '.join(missing))
    listfile = None
    if len(paths) > 1:
        import tempfile
        fd, listfile = tempfile.mkstemp(prefix='rcompile_', suffix='.inputs')
        with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as f:
            f.write('\n'.join(_real(p) for p in paths) + '\n')
    try:
        code, text, secs = _run(asset_argv(paths, force, cs2, filelist=listfile), log, timeout, os.path.dirname(rc))
    finally:
        if listfile:
            try: os.remove(listfile)
            except OSError: pass
    res = analyze(text)
    res.update({'exit_code': code, 'seconds': secs, 'inputs': len(paths),
                'ok': code == 0 and not (res['summary'] or {}).get('failed') and not res['crashed']})
    if len(paths) > 1:
        # one run's summary line covers the whole batch: it does not say which input failed (Hammer5Tools compile-verify notes)
        res['note'] = 'batch of %d: the summary covers the whole run; recompile a failed one alone to read its own errors' % len(paths)
    if '[rcompile] killed after' in text: res['note'] = 'KILLED at the time limit of %d s, not a fault of the files: give --timeout a larger number' % timeout
    return _level(res)


def _print(res, as_json):
    if as_json: print(json.dumps(res, indent=1)); return
    s = res.get('summary') or {}
    print('ok: %s  exit: %s  %s compiled, %s failed  stage: %s' % (res.get('ok', '-'), res.get('exit_code', '-'), s.get('compiled', '?'),
                                                               s.get('failed', '?'), res.get('stage') or '-'))
    for k in ('warnings_pre', 'compile_errors', 'errors', 'missing_assets', 'hints'):
        for x in res.get(k) or []: print('%s\t%s' % (k, x))
    if 'nav_areas' in res: print('nav_areas\t%d%s' % (res['nav_areas'], ' (small)' if res.get('nav_small') else ''))
    ss = res.get('shadow_slots')
    if ss:
        print('shadow_slots\t%d assigned, %d failed' % (ss['assigned'], ss['failed']))
        for x in ss['lights']: print('no_shadow_slot\t%s%s at %g %g %g: %d overlaps' % ((x['cls'], ' ' + x['name'] if x['name'] else '') + tuple(x['at']) + (x['overlaps'],)))
    nc = res.get('navcheck')
    if nc:
        if 'error' in nc: print('navcheck\tnot run: %s' % nc['error'])
        else:
            print('navcheck\t%d errors, %d warnings (%s)' % (nc['errors'], nc['warnings'], nc['checked']))
            for f in nc['findings']: print('navcheck\t%s\t%s\t%s' % (f['severity'], f['code'], f['text']))
    if res.get('output'): print('output\t%s' % res['output'])
    if res.get('note'): print('note\t%s' % res['note'])


def main(argv=None):
    ap = argparse.ArgumentParser(description='resourcecompiler wrapper and log reader')
    sub = ap.add_subparsers(dest='cmd', required=True)
    a1 = sub.add_parser('asset'); a1.add_argument('paths', nargs='*'); a1.add_argument('--force', action='store_true')
    a1.add_argument('--list', help='text file with one input per line (# comments), added to the paths')
    a1.add_argument('--dry-run', action='store_true', help='print the inputs and the command, compile nothing')
    a1.add_argument('--timeout', type=float, help='seconds, 0 = no limit (default: 600, or 60 per input when that is more)')
    a2 = sub.add_parser('map'); a2.add_argument('vmap'); a2.add_argument('--preset', default='fast', choices=list(PRESETS))
    a2.add_argument('--novis', action='store_true'); a2.add_argument('--threads', type=int); a2.add_argument('--dry-run', action='store_true')
    a2.add_argument('--timeout', type=float)
    a2.add_argument('--navcheck', action='store_true', help='after a good build, check the compiled nav (tools/navcheck.py)')
    a3 = sub.add_parser('analyze'); a3.add_argument('log')
    sub.add_parser('presets')
    for p in (a1, a2, a3): p.add_argument('--json', action='store_true')
    for p in (a1, a2): p.add_argument('--log')
    a = ap.parse_args(argv)
    if a.cmd == 'presets':
        for k in PRESETS: print('%-9s %s' % (k, ' '.join(preset_flags(k))))
        return 0
    if a.cmd == 'analyze':
        res = analyze(read_log(a.log)); _print(res, a.json)
        return 1 if (res['summary'] or {}).get('failed') or res['crashed'] else 0
    if a.cmd == 'map' and a.dry_run:
        argv_, pre = map_argv(a.vmap, a.preset, a.threads, a.novis), source_warnings(a.vmap, a.novis)
        if a.json: print(json.dumps({'dry_run': True, 'argv': argv_, 'warnings_pre': pre}, indent=1)); return 0
        for w in pre: print('warning\t%s' % w)
        print(subprocess.list2cmdline(argv_)); return 0
    if a.cmd == 'asset':
        a.paths = expand_inputs(a.paths, a.list)
        if a.dry_run:
            for p in a.paths: print('input\t%s' % p)
            print(subprocess.list2cmdline(asset_argv(a.paths, a.force, filelist='<list file>' if len(a.paths) > 1 else None)))
            return 0
    try:
        res = (build_map(a.vmap, a.preset, a.threads, a.novis, a.log, a.timeout, navcheck=a.navcheck) if a.cmd == 'map'
               else compile_assets(a.paths, a.force, a.log, a.timeout))
    except (FileNotFoundError, RuntimeError, ValueError) as ex:
        print('rcompile: %s' % ex, file=sys.stderr); return 2
    _print(res, a.json)
    return 0 if res['ok'] and not (res.get('navcheck') or {}).get('errors') else 1


if __name__ == '__main__':
    sys.exit(main())
