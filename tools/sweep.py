"""Run one read-only map checker over every built map on this PC and print one table: the sweep in
docs/reference/nav-sweep-2026-12-20.md, repeatable.

  python tools/sweep.py navcheck [--addons A B ...] [--lobby MAP ...] [--json] [--jobs N] [-- extra checker args]
  python tools/sweep.py mapsanity [--addons ...] [--json] [-- --mode course]
  python tools/sweep.py compiledcheck [--addons ...] [--json] [-- --sections io,refs]

Maps: every <game root>/<addon>/maps/*.vpk (top level only), the source being <content root>/<addon>/maps/<map>.vmap when it exists.
  navcheck       <vpk> --vmap <vmap> (the vmap only when there is one; --lobby for the maps named with --lobby) --json
  mapsanity      <vmap> --json                           (maps with no source vmap are listed as skipped)
  compiledcheck  <vpk> <vmap> --json -                   (the same; it runs Source 2 Viewer CLI, so it is slow)
Left out: 3D skybox VPKs (a name with 3d_sk / 3dsk), test addons (a name starting with test or zz_, holding _test / test_, ending in
test, cs_script_demo, addon_template; --include-tests keeps them), and any addon or map that matches a pattern in the local skip list:
%LOCALAPPDATA%\\cs2mapping\\sweep_skip.txt (env CS2MAP_SWEEP_SKIP names another file; one fnmatch pattern per line, # comments), kept
outside the repo for addons that must never be swept, plus --skip PATTERN.

  --game-root / --content-root   default <cs2paths cs2_root>/game/csgo_addons and .../content/csgo_addons
  --addons A B ...               only these addons (the skip rules still apply)
  --json                         one JSON object: {checker, game_root, content_root, level: "untested", manual_check_required: true,
                                 maps: [{addon, map, vpk, vmap, exit, seconds, report | error}], skipped: [{addon, map, why}], totals}
  --jobs N                       checkers run at once (default 4); --timeout S per map (default 600)

Read-only: it starts the checker scripts, which only read the maps; nothing is written into an addon (a progress line per map goes
to stderr). compiledcheck keeps its own cache (S2V extracts in a temp folder, the stock sound-event list under the workspace cache). The level is
that of the checkers: Untested (a read of the compiled or source files; nothing here is In-game verified).
Exit 0 = every map's checker exited 0; 1 = at least one exited non-zero (findings, an empty nav, a VPK with no nav ...); 2 = usage
error or no game root.
"""
import argparse, concurrent.futures, fnmatch, json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

CHECKERS = ('navcheck', 'mapsanity', 'compiledcheck')
NEEDS_VMAP = {'mapsanity', 'compiledcheck'}
SKYBOX = re.compile(r'3d_?sk', re.I)
TEST = re.compile(r'^(test|zz_)|_test|test_|test$|^cs_script_demo$|^addon_template$', re.I)


def default_roots():
    import cs2paths
    cs2 = cs2paths.get('cs2_root')
    return os.path.join(cs2, 'game', 'csgo_addons'), os.path.join(cs2, 'content', 'csgo_addons')


def skip_file():
    return os.environ.get('CS2MAP_SWEEP_SKIP') or os.path.join(os.environ.get('LOCALAPPDATA') or os.path.expanduser('~'),
                                                               'cs2mapping', 'sweep_skip.txt')


def read_skips(path):
    """fnmatch patterns from the local skip list (none when it is missing)"""
    try:
        with open(path, encoding='utf-8') as f:
            return [l.split('#', 1)[0].strip() for l in f if l.split('#', 1)[0].strip()]
    except OSError:
        return []


def maps(game_root, content_root, addons=None, skips=(), include_tests=False):
    """([{addon, map, vpk, vmap or None}], [{addon, map, why}]) in addon then map order"""
    found, skipped = [], []
    hit = lambda name: any(fnmatch.fnmatch(name.lower(), p.lower()) for p in skips)
    want = {a.lower() for a in addons} if addons else None
    for addon in sorted(os.listdir(game_root), key=str.lower):
        md = os.path.join(game_root, addon, 'maps')
        if want is not None and addon.lower() not in want: continue
        if not os.path.isdir(md): continue
        vpks = sorted(f for f in os.listdir(md) if f.lower().endswith('.vpk') and os.path.isfile(os.path.join(md, f)))
        if not vpks: continue
        if hit(addon):
            skipped.append(dict(addon=addon, map=None, why='skip list')); continue
        if not include_tests and TEST.search(addon):
            skipped.append(dict(addon=addon, map=None, why='test addon')); continue
        for f in vpks:
            name = f[:-4]
            if SKYBOX.search(name): skipped.append(dict(addon=addon, map=name, why='3D skybox')); continue
            if hit(name): skipped.append(dict(addon=addon, map=name, why='skip list')); continue
            if not include_tests and TEST.search(name): skipped.append(dict(addon=addon, map=name, why='test map')); continue
            vm = os.path.join(content_root, addon, 'maps', name + '.vmap')
            found.append(dict(addon=addon, map=name, vpk=os.path.join(md, f), vmap=vm if os.path.isfile(vm) else None))
    return found, skipped


def command(checker, m, lobby=(), extra=()):
    py = [sys.executable, os.path.join(HERE, checker + '.py')]
    if checker == 'navcheck':
        return py + [m['vpk']] + (['--vmap', m['vmap']] if m['vmap'] else []) + (['--lobby'] if m['map'].lower() in lobby else []) + ['--json'] + list(extra)
    if checker == 'mapsanity':
        return py + [m['vmap'], '--json'] + list(extra)
    return py + [m['vpk'], m['vmap'], '--json', '-'] + list(extra)


def run_one(checker, m, lobby=(), extra=(), timeout=600):
    t = time.time(); out = dict(m)
    try:
        r = subprocess.run(command(checker, m, lobby, extra), capture_output=True, text=True, encoding='utf-8', errors='replace',
                           timeout=timeout, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        out['exit'] = r.returncode
        try: out['report'] = json.loads(r.stdout)
        except ValueError:
            msg = (r.stderr.strip() or r.stdout.strip() or 'no output').splitlines()[-1]
            for p in (m['vpk'], m['vmap']):
                if p: msg = msg.replace(p, os.path.basename(p))
            out['error'] = msg[:300]
    except subprocess.TimeoutExpired:
        out['exit'] = 124; out['error'] = 'timed out after %d s' % timeout
    out['seconds'] = round(time.time() - t, 1)
    return out


def sweep(checker, todo, lobby=(), extra=(), jobs=4, timeout=600, progress=None):
    res = [None] * len(todo); done = 0
    with concurrent.futures.ThreadPoolExecutor(max(1, jobs)) as ex:
        futs = {ex.submit(run_one, checker, m, lobby, extra, timeout): i for i, m in enumerate(todo)}
        for f in concurrent.futures.as_completed(futs):
            i = futs[f]; res[i] = f.result(); done += 1
            if progress: progress('[%d/%d] %s: exit %s (%.1f s)' % (done, len(todo), res[i]['map'], res[i]['exit'], res[i]['seconds']))
    return res


# ---------------------------------------------------------------- tables

def nav_row(r):
    """one row of the 'Maps with a nav' table, or None when the nav has no areas"""
    s = r['report'].get('summary', {})
    if not s.get('areas'): return None
    isl = s.get('islands') or []
    placed = s.get('placed')
    off = '-' if not r.get('vmap') and placed is None else str(sum(1 for p in placed or () if not p.get('ok')))
    return [r['map'], s['areas'], '%d (main %d)' % (len(isl), isl[0]['areas'] if isl else 0), s.get('drops', 0), s.get('jumps', 0),
            s.get('traps', 0), '%d (%d with a missing end)' % (s.get('ladders', 0), s.get('ladders_unlinked', 0)), off]


def table(head, rows):
    return ['| ' + ' | '.join(head) + ' |', '|' + '---|' * len(head)] + ['| ' + ' | '.join(str(c) for c in row) + ' |' for row in rows]


def totals(checker, res, skipped):
    t = dict(maps=len(res), exit0=sum(r['exit'] == 0 for r in res), exit1=sum(r['exit'] == 1 for r in res),
             failed=sum(r['exit'] not in (0, 1) for r in res), skipped=len(skipped))
    if checker == 'navcheck':
        ok = [r for r in res if 'report' in r]
        t['empty_nav'] = sum(1 for r in ok if not r['report'].get('summary', {}).get('areas'))
        t['with_nav'] = len(ok) - t['empty_nav']
        t['no_nav_or_unreadable'] = len(res) - len(ok)
    else:
        ok = [r for r in res if 'report' in r]
        t['errors'] = sum(r['report'].get('errors', 0) for r in ok if isinstance(r['report'].get('errors'), int))
        t['warnings'] = sum(r['report'].get('warnings', 0) for r in ok if isinstance(r['report'].get('warnings'), int))
    return t


def text(checker, res, skipped, tot):
    out = ['# %s sweep: %d maps (%d exit 0, %d exit 1, %d could not run); %d skipped (%s)' % (
        checker, tot['maps'], tot['exit0'], tot['exit1'], tot['failed'], tot['skipped'],
        ', '.join('%d %s' % (sum(1 for s in skipped if s['why'] == w), w) for w in sorted({s['why'] for s in skipped})) or 'none')]
    bad = [r for r in res if 'report' not in r]
    if checker == 'navcheck':
        empty = [r['map'] for r in res if 'report' in r and not r['report'].get('summary', {}).get('areas')]
        out.append('')
        out.append('Empty nav (0 areas), %d: %s' % (len(empty), ', '.join(empty) or 'none'))
        rows = [x for x in (nav_row(r) for r in res if 'report' in r) if x]
        out += ['', 'Maps with a nav, %d:' % len(rows), '']
        out += table(['Map', 'Areas', 'Islands', 'One-way drops', 'Jumps', 'Traps', 'Ladders', 'Off-island spawns / volumes (before `--lobby`)'], rows)
    elif checker == 'mapsanity':
        rows = [[r['map'], r['exit'], r['report'].get('errors', 0), r['report'].get('warnings', 0),
                 ', '.join('%s %d' % kv for kv in sorted(r['report'].get('counts', {}).items(), key=lambda kv: -kv[1])[:4]) or 'clean']
                for r in res if 'report' in r]
        out += [''] + table(['Map', 'Exit', 'Errors', 'Warnings', 'Most common'], rows)
    else:
        def cc(r):
            s = r['report'].get('sections', {})
            return [r['map'], r['exit'], len(s.get('io', {}).get('io_lost', [])) if 'io' in s else '-',
                    len(s.get('entities', {}).get('entities_lost', [])) if 'entities' in s else '-',
                    s.get('refs', {}).get('unresolved_count', '-') if 'refs' in s else '-',
                    '; '.join(f['code'] for f in s.get('cubemaps', {}).get('findings', [])) or 'ok' if 'cubemaps' in s else '-']
        out += [''] + table(['Map', 'Exit', 'I/O lost', 'Entities lost', 'Unresolved refs', 'Cubemaps'], [cc(r) for r in res if 'report' in r])
    if bad:
        out += ['', 'Could not run or no report, %d:' % len(bad)] + ['  %s (%s): exit %s: %s' % (r['map'], r['addon'], r['exit'], r.get('error', '')) for r in bad]
    out += ['', 'Level: Untested (the checkers read the files; nothing here is In-game verified)']
    return out


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    extra = []
    if '--' in argv:
        i = argv.index('--'); argv, extra = argv[:i], argv[i + 1:]
    ap = argparse.ArgumentParser(prog='sweep.py', description=__doc__.split('\n\n')[0],
                                 epilog='exit 0 every map clean, 1 a checker exited non-zero on some map, 2 usage error / no game root')
    ap.add_argument('checker', choices=CHECKERS)
    ap.add_argument('--addons', nargs='+', help='only these addons')
    ap.add_argument('--game-root'); ap.add_argument('--content-root')
    ap.add_argument('--lobby', action='append', default=[], help='navcheck --lobby for these maps (repeatable, or comma-separated)')
    ap.add_argument('--skip', action='append', default=[], help='fnmatch pattern of addon or map names to leave out (repeatable)')
    ap.add_argument('--include-tests', action='store_true', help='keep test addons and maps')
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--jobs', type=int, default=4); ap.add_argument('--timeout', type=int, default=600)
    a = ap.parse_args(argv)
    if not (a.game_root and a.content_root):
        g, c = default_roots()
        a.game_root, a.content_root = a.game_root or g, a.content_root or c
    if not os.path.isdir(a.game_root):
        print('sweep: no game addon folder at %s (set CS2_ROOT / cs2mapping.toml, or --game-root)' % a.game_root, file=sys.stderr); return 2
    lobby = {x.strip().lower() for v in a.lobby for x in v.split(',') if x.strip()}
    found, skipped = maps(a.game_root, a.content_root, a.addons, read_skips(skip_file()) + a.skip, a.include_tests)
    if a.checker in NEEDS_VMAP:
        skipped += [dict(addon=m['addon'], map=m['map'], why='no source vmap') for m in found if not m['vmap']]
        found = [m for m in found if m['vmap']]
    if not found:
        print('sweep: no maps to check under %s' % a.game_root, file=sys.stderr); return 2
    prog = lambda line: (sys.stderr.write(line + '\n'), sys.stderr.flush())
    res = sweep(a.checker, found, lobby, extra, a.jobs, a.timeout, prog)
    tot = totals(a.checker, res, skipped)
    if a.json:
        print(json.dumps(dict(checker=a.checker, game_root=a.game_root, content_root=a.content_root, level='untested',
                              manual_check_required=True, maps=res, skipped=skipped, totals=tot), indent=1, default=str))
    else:
        print('\n'.join(text(a.checker, res, skipped, tot)))
    return 0 if all(r['exit'] == 0 for r in res) else 1


if __name__ == '__main__':
    sys.exit(main())
