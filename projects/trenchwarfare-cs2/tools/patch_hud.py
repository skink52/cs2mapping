"""HUD layout copies (10 Dec 2026), as one guarded delta patch (chain stage 8h_hud, after 8w_screens).
CS2 packs each custom_hud_layout entity into one ~16 KB buffer holding its panel-id and class-name tables and every player's switched-on
classes and dialog texts; the live JB box crashed in PackEntity past it on Space Racer and IRONFRAME (docs/reference/cs2-gotchas.md).
The trench mock put the single tw_hud at ~21 KB with 22 humans. This adds tw_hud2..tw_hudN beside tw_hud with the same keys; the script
(40_hud.js, CONFIG.HUD_COPIES) puts each human on the copy with the fewest humans. A copy draws nothing for a player it does not serve
(every panel is hidden until its "show" class is on). Same method as create/hud_copies.py (Hellmatch fdm_hud, IRONFRAME ifr_hud);
Hellmatch's copies past the first were seen drawing in CS2 (1 Dec 2026).

usage: python tools/patch_hud.py [--in V] [--out V] [--copies N] [--targets T] [--report R] [--no-guard]
Entities only: an entity build is enough. Level: "simulated". AI-generated (Claude) for skink52.
"""
import argparse, json, os, re, subprocess, sys, time, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
REPO = os.path.normpath(os.path.join(PROJ, '..', '..'))
OUT = os.path.join(PROJ, 'out')
sys.path[:] = [os.path.join(REPO, 'tools')] + [p for p in sys.path if os.path.normcase(os.path.abspath(p or '.')) != os.path.normcase(HERE)]
import vmapedit as V      # noqa: E402
import dmx                # noqa: E402
import safepath           # noqa: E402

NAME = 'tw_hud'


def config_copies():
    """CONFIG.HUD_COPIES from src/modules/00_config.js, so the map and the script agree"""
    m = re.search(r'\bHUD_COPIES:\s*(\d+)', open(os.path.join(PROJ, 'src', 'modules', '00_config.js'), encoding='utf-8').read())
    return int(m.group(1)) if m else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description='custom_hud_layout copies tw_hud2..N')
    ap.add_argument('--in', dest='inp', default=os.path.join(OUT, 'step9', 'chain', '8w_screens.vmap'))
    ap.add_argument('--out', default=os.path.join(OUT, 'hud', 'mg_trenchwarfare_hud.vmap'))
    ap.add_argument('--copies', type=int, default=0, help='layouts in all, tw_hud included (default: CONFIG.HUD_COPIES)')
    ap.add_argument('--targets'); ap.add_argument('--report'); ap.add_argument('--no-guard', action='store_true')
    a = ap.parse_args(argv)
    n = a.copies or config_copies()
    outp = os.path.abspath(a.out)
    if not safepath.inside(OUT, outp) or os.path.normcase(outp) == os.path.normcase(os.path.abspath(a.inp)):
        sys.exit('patch_hud: --out must be under %s and not the input' % OUT)
    tp = a.targets or os.path.splitext(outp)[0] + '.targets.json'
    rp = a.report or os.path.splitext(outp)[0] + '.report.json'
    t0 = time.time()
    raw = open(a.inp, 'rb').read()
    m = V.Map(a.inp, data=raw); m.path = a.inp
    T = dict(input=os.path.abspath(a.inp), input_bytes=len(raw), input_crc32='%08x' % (zlib.crc32(raw) & 0xffffffff), modify={}, remove={}, add=[],
             prefix=[], root=False)
    huds = {m.name(e): e for e in m.by_class('custom_hud_layout')}
    base = huds.get(NAME)
    if base is None: sys.exit('patch_hud: no custom_hud_layout named %s in %s' % (NAME, a.inp))
    props = {k.decode(): v.decode('utf-8', 'replace') for k, t, v in m.E[m.g(base, b'entity_properties')]['attrs']
             if t == dmx.T_STR and k not in (b'classname', b'targetname')}
    # 26 Dec 2026: observable 1 shows a watched player's panels to whoever watches, and CS2 never takes them off that screen again (seen in Monsoon on a server)
    for e in huds.values():
        if m.P(e, 'observable', '') != '0': m.setp(e, 'observable', '0'); T['modify'][str(m.g(e, b'nodeID'))] = dict(i=e, fields=['kv:observable'], why='a watched player\'s panels stayed on the watcher\'s screen')
    props['observable'] = '0'
    x, y, z = m.origin(base)
    added, there = [], []
    group = m.g(base, b'customVisGroup')
    for k in range(2, n + 1):
        nm = '%s%d' % (NAME, k)
        if nm in huds: there.append(nm); continue
        e = m.new_entity('custom_hud_layout', (x, y - 8 * (k - 1), z), dict(props, targetname=nm))
        if group: dmx.set_(m.E[e], b'customVisGroup', dmx.T_STR, group)
        T['add'].append(dict(type='CMapEntity', **{'class': 'custom_hud_layout'}, why='HUD layout copy %s (CS2 packs each layout into ~16 KB)' % nm))
        added.append(nm)
    counts = {}
    for e in m.entities(): counts[m.cls(e)] = counts.get(m.cls(e), 0) + 1
    for attrs in m.doc.prefix:
        pre = {x_[0]: x_ for x_ in attrs}
        if b'map_subasset_reference_names' in pre:
            names = sorted(counts)
            pre[b'map_subasset_reference_types'][2] = [b'entity'] * len(names)
            pre[b'map_subasset_reference_names'][2] = [nm.encode() for nm in names]
            pre[b'map_subasset_reference_counts'][2] = [counts[nm] for nm in names]
            T['prefix'] += ['map_subasset_reference_counts', 'map_subasset_reference_names', 'map_subasset_reference_types']
    os.makedirs(os.path.dirname(outp), exist_ok=True)
    nb = m.save(outp)
    T['output'] = outp
    json.dump(T, open(tp, 'w'), indent=1)
    json.dump(dict(tool='tools/patch_hud.py', copies=n, keys=props, added=added, already=there), open(rp, 'w'), indent=1)
    print('patched map: %s (%d bytes); layout keys %s; %d copies in all, added %s%s; %.1f s' % (outp, nb, props, n, ', '.join(added) or 'none',
          (' (already there: %s)' % ', '.join(there)) if there else '', time.time() - t0))
    if not a.no_guard:
        r = subprocess.run([sys.executable, os.path.join(HERE, 'patch_guard.py'), a.inp, outp, tp, '--strict', '--report',
                            os.path.splitext(outp)[0] + '.guard.json'], capture_output=True, text=True)
        print(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-400:])
        if r.returncode: sys.exit('patch_hud: GUARD FAILED')


if __name__ == '__main__':
    main()
