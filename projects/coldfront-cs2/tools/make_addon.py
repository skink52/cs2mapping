"""make_addon.py: puts a generated map, the script and the HUD together and copies them into the CS2 addon mg_coldfront.

  python tools/make_addon.py --gen D:/work/warfare3/gen/v5/out             stage it and show what a deploy would copy (writes nothing into CS2)
  python tools/make_addon.py --gen ... --apply                             the same, then copy (create/deploy_addon.py: held while CS2 tools or a compile has the addon)
  ... --script-only                                                        only the script
  ... --vmap-base f71ec578 --vmap-base 604701bf                            the map and sky in the addon are ours (here: v7, put there from another stage folder): they may be replaced
  ... --no-own                                                             leave our own models out of the copy (they are in the addon already)

The stock look needs nothing of ours. A map made with --look full --own names our own models AND materials (houses, ground): run.json lists them, and
all of them must be in <stage>/own_addon, else this stops: run tools/own_addon.py again. The radar's overview file goes into the GAME folder (CS2 does not read the content copy).
The map's layout hash (run.json) must be that of --layout, and the script is built from the same file. Which machines the map shows with our models is read from its
entities: the script gets skins, body groups and model paths for those only, and <stage>/own_addon (tools/own_addon.py) is put into the copy when the map names a file of it. Compile afterwards (docs/BUILD.md).
AI-generated (Claude) for skink52."""
import argparse, glob, hashlib, json, os, re, shutil, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).replace('\\', '/'); REPO = os.environ.get('CS2MAPPING', 'C:/source1/cs2mapping'); ADDON = 'mg_coldfront'
sha = lambda p, f=hashlib.sha256: f(open(p, 'rb').read()).hexdigest()


def own_machines(gen):
    """(machines the map shows with our models, every file its entities name, what does not fit together)"""
    p = '%s/%s_entities.json' % (gen, ADDON); E = json.load(open(p, encoding='utf8')) if os.path.exists(p) else []; M = {}; names = set()
    for e in E:
        for v in [e] + [x for x in e.values() if isinstance(x, dict)]: names |= {x for x in v.values() if isinstance(x, str) and re.search(r'\.(vmdl|vmat)$', x)}
        m = e.get('model') or next((x['model'] for x in e.values() if isinstance(x, dict) and x.get('model')), '')
        if e.get('name'): M[e['name']] = (m, e.get('origin') or [0, 0, 0])
    see = {'gunships': (r'cf_gunship_[we]_(body|prop\d|guns|gun_\d+|station)$', 'models/cf/gunship/'), 'aa': (r'cf_aa_\d+_(base|mount|guns|belt)$', 'models/cf/cf_aa_'),
           'launchers': (r'cf_(rack_.+|(rocket|missile|pickup)_\d+)$', 'models/cf/'), 'tanks': (r'cf_tank_[we]\d_(hull|turret|barrel|roof_mg|track_[lr]|wreck)$', 'models/coldfront/cf_tank_')}; own, bad = [], []
    for k, (q, pre) in see.items():
        n = [m.startswith(pre) for a, (m, _) in M.items() if re.match(q, a)]
        if n and all(n): own.append(k)
        elif any(n): bad.append('%s: %d of %d parts are ours, the rest stand-ins' % (k, sum(n), len(n)))
    for a, (m, at) in M.items():
        if re.match(r'cf_aa_\d+_base$', a) and 'aa' in own and ('cf_aa_w' in m) != (at[0] < 0): bad.append('%s: %s stands on the wrong side' % (a, m))
    return own, names, bad


def run(*c):
    r = subprocess.run([str(v) for v in c], cwd=ROOT, capture_output=True, text=True, encoding='utf8', errors='replace')
    if r.returncode: print(r.stdout[-1500:], r.stderr[-1500:]); sys.exit('stopped: %s gave exit %d' % (' '.join(map(str, c[:3])), r.returncode))
    return r.stdout.strip()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('--gen', required=True); ap.add_argument('--layout', default=ROOT + '/data/layout_blockout.json')
    ap.add_argument('--stage', default='D:/work/warfare3/stage'); ap.add_argument('--apply', action='store_true'); ap.add_argument('--script-only', action='store_true'); ap.add_argument('--force-vmap', action='store_true'); ap.add_argument('--vmap-base', action='append', default=[], help='CRC32 of the map in the addon, when it is one of ours that another stage put there'); ap.add_argument('--no-own', action='store_true'); ap.add_argument('--debug', action='store_true', help='adds lab/debug/99_debug.js: a test build'); a = ap.parse_args()
    st = a.stage.rstrip('/') + '/addon'; js = st + '/maps/scripts/%s.js' % ADDON; lay = a.stage.rstrip('/') + '/layout'
    j = json.load(open(a.gen + '/run.json', encoding='utf8')); h = sha(a.layout, hashlib.sha1)      # ctx.sha
    if not h.startswith(j['layout']): sys.exit('stopped: the map was made from layout %s, not from %s (%s)' % (j['layout'], a.layout, h[:16]))
    if os.path.isdir(st): shutil.rmtree(st)                                                       # our own staging folder, made again every time
    os.makedirs(st + '/maps/scripts')
    own, names, bad = own_machines(a.gen); print('our own models in the map: ' + (', '.join(own) or 'none, stock stand-ins'))
    if bad: sys.exit('stopped: ' + '; '.join(bad))
    far = a.gen + '/crash_ground.json'
    if 'gunships' in own and not os.path.exists(far): print('note: this map has no crash_ground.json (older generator): the wreck pieces lie on the design ground')
    print(run(sys.executable, 'tools/export_layout.py', '--in', a.layout, '--dir', lay, *(['--own', ','.join(own)] if own else []), *(['--far', far] if os.path.exists(far) else [])).splitlines()[-1]); run(sys.executable, 'tools/cf_hud.py')
    look = {v for t in (json.load(open(lay + '/layout.json', encoding='utf8'))['models'].get('tubes') or {}).values() for v in t.values() if isinstance(v, str)} - names      # CS2 puts on only what the map has loaded
    if look: sys.exit('stopped: the script puts on models no entity of the map loads: ' + ', '.join(sorted(look)))
    print(run('node', 'tools/build_script.mjs', '--no-stubs', '--layout', lay + '/layout.json', '--grids', lay + '/grids.json', '--out', js))
    if a.debug: open(js, 'a', encoding='utf8', newline='\n').write('\n' + open(ROOT + '/lab/debug/99_debug.js', encoding='utf8').read()); print('TEST BUILD with 99_debug.js')
    api = run(sys.executable, REPO + '/create/test/api.py', '--strict', '--check', js); print('api check:', api.splitlines()[-1])
    if not a.script_only:
        for n, s in j['sha256'].items():
            if sha(a.gen + '/' + n) != s: sys.exit('stopped: %s is not the file run.json names' % n)
            shutil.copyfile(a.gen + '/' + n, st + '/maps/' + n)
        shutil.copytree(ROOT + '/out/addon/panorama', st + '/panorama')
        for d in glob.glob(a.gen + '/addon/*'): shutil.copytree(d, st + '/' + os.path.basename(d), dirs_exist_ok=True)
        mine = a.stage.rstrip('/') + '/own_addon'; want = names | set(j.get('own', [])); there = {os.path.relpath(os.path.join(d, f), mine).replace('\\', '/').lower() for d, _, F in os.walk(mine) for f in F}; use = [n for n in sorted(want) if n.lower() in there]
        lost = [n for n in j.get('own', []) if n.lower() not in there and not os.path.exists(st + '/' + n)]
        if lost and not a.no_own: sys.exit('stopped: the map names %d of our files that are not in %s, first %s: run tools/own_addon.py' % (len(lost), mine, lost[0]))
        if use and not a.no_own:
            r = json.load(open(a.stage.rstrip('/') + '/own_addon.json', encoding='utf8'))
            if r['errors']: sys.exit('stopped: tools/own_addon.py found %d problems, first: %s' % (len(r['errors']), r['errors'][0]))
            shutil.copytree(mine, st, dirs_exist_ok=True); print('own_addon: %d files, %d of them named by the map' % (r['files'], len(use)))
        print(run(sys.executable, 'tools/cf_sounds.py', '--need', a.gen + '/sound_events.json', '--out', st + '/soundevents/soundevents_addon.vsndevts'))
    rec = a.stage.rstrip('/') + '/deploy'; os.makedirs(rec, exist_ok=True)
    c = [sys.executable, '-B', '-I', REPO + '/create/deploy_addon.py', '--addon', ADDON, '--tree', st, '--record-dir', rec, '--show', '--strict-vmap'] + [x for b in a.vmap_base for x in ('--vmap-base', b)] + ['--apply'] * a.apply + ['--force-vmap'] * a.force_vmap
    ov = os.environ.get('COLDFRONT_WORK', 'D:/work/warfare3') + '/own/ui/game/resource/overviews/%s.txt' % ADDON; gt = a.stage.rstrip('/') + '/game'      # tools/make_radar.py
    if os.path.isdir(gt): shutil.rmtree(gt)
    if not a.script_only and os.path.exists(ov): os.makedirs(gt + '/resource/overviews'); shutil.copyfile(ov, gt + '/resource/overviews/%s.txt' % ADDON); c += ['--game-tree', gt]
    elif not a.script_only: print('note: no radar yet (tools/make_radar.py)')
    rc = subprocess.run(c).returncode
    if rc == 0 and a.apply and not a.script_only:      # the download size (30 Dec 2026): pictures of data/textures_1024.txt go to 1024 in the addon, the stage keeps the full ones
        if subprocess.run([sys.executable, '-I', REPO + '/create/texture_shrink.py', os.environ.get('CS2_ROOT', 'C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive') + '/content/csgo_addons/' + ADDON, '--list', ROOT + '/data/textures_1024.txt', '--apply']).returncode: print('WARNING: create/texture_shrink.py reported a problem: run it by hand before the compile')
    print({0: 'copied' if a.apply else 'dry run: nothing written into CS2', 3: 'HELD: CS2 tools or a compile has the addon', 5: 'STOPPED, nothing copied: the addon holds a map this stage did not put there (see KEPT above). Saved in Hammer: keep it. One of ours: --vmap-base <its CRC32>'}.get(rc, 'stopped with exit %d' % rc)); return rc


if __name__ == '__main__': sys.exit(main())
