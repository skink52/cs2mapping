"""Seat generated props that float or are buried (11 Dec 2026, skink52: "remaining model sweeps"), as one guarded delta patch (chain
stage 8p_float, after 8w_screens).

tools/check_float.py's measure (the prop's underside in 5-u columns against the ground, sheets, world meshes and other props' hulls)
on every prop of ours in vis group tw_gen or tw_screens. Each one it calls floating is lowered and each buried one raised, in 1-u steps
(floating: down to its median gap + 6, at most 64 u; buried: up to 80 % of its height) to the first height at which it is neither; one
that has no such height (wire draped over a shell-hole rim, a thin plank on a slope) is removed: it is loose debris. skink52's own
objects (tw_user, no vis group) are never touched. Entities only: an entity build is enough, but the deploy runs a full compile anyway.

usage: python tools/patch_float.py [--in V] [--out V] [--targets T] [--report R] [--stage out/addon] [--no-guard] [--eps 2.0]
Level: "simulated" (patch_guard --strict, check_float on the output); not seen in CS2 (docs/TESTING.md Y17). AI-generated (Claude) for skink52.
"""
import argparse, importlib.util, json, os, subprocess, sys, time, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
REPO = os.path.normpath(os.path.join(PROJ, '..', '..'))
OUT = os.path.join(PROJ, 'out')
_spec = importlib.util.spec_from_file_location('tw_check_float', os.path.join(HERE, 'check_float.py'))
CF = importlib.util.module_from_spec(_spec); sys.modules['tw_check_float'] = CF; _spec.loader.exec_module(CF)
sys.path[:] = [os.path.join(REPO, 'tools')] + [p for p in sys.path if os.path.normcase(os.path.abspath(p or '.')) != os.path.normcase(HERE)]
import vmapedit as V      # noqa: E402
import safepath           # noqa: E402


def seat(ctx, pi, p, eps):
    """(dz, measure) of the first height at which the prop neither floats nor is buried, or (None, first measure)"""
    r0 = CF.measure(ctx, pi, p, p['o'], eps)
    if r0 is None or not r0['state']: return 0.0, r0
    o = p['o']
    if r0['state'] == 'floating':
        steps = [-float(k) for k in range(1, int(min(64.0, max(r0['median'], r0['least'], 0.0) + 6.0)) + 1)]
    else:
        steps = [float(k) for k in range(1, int(max(2.0, 0.8 * r0['height'])) + 1)]
    for dz in steps:
        r = CF.measure(ctx, pi, p, (o[0], o[1], o[2] + dz), eps)
        if r is not None and not r['state']: return dz, r
    return None, r0


def main(argv=None):
    ap = argparse.ArgumentParser(description='seat floating / buried generated props')
    ap.add_argument('--in', dest='inp', default=os.path.join(OUT, 'step9', 'chain', '8w_screens.vmap'))
    ap.add_argument('--out', default=os.path.join(OUT, 'float', 'mg_trenchwarfare_float.vmap'))
    ap.add_argument('--targets'); ap.add_argument('--report'); ap.add_argument('--no-guard', action='store_true')
    ap.add_argument('--stage', default=os.path.join(OUT, 'addon')); ap.add_argument('--eps', type=float, default=2.0)
    a = ap.parse_args(argv)
    outp = os.path.abspath(a.out)
    if not safepath.inside(OUT, outp) or os.path.normcase(outp) == os.path.normcase(os.path.abspath(a.inp)):
        sys.exit('patch_float: --out must be under %s and not the input' % OUT)
    tp = a.targets or os.path.splitext(outp)[0] + '.targets.json'
    rp = a.report or os.path.splitext(outp)[0] + '.report.json'
    t0 = time.time()
    raw = open(a.inp, 'rb').read()
    m = V.Map(a.inp, data=raw); m.path = a.inp
    T = dict(input=os.path.abspath(a.inp), input_bytes=len(raw), input_crc32='%08x' % (zlib.crc32(raw) & 0xffffffff), modify={}, remove={}, add=[],
             prefix=[], root=False)
    ctx = CF.load(a.inp, a.stage)
    moved, removed, user = [], [], []
    ids = set(m.entities())
    for pi, p in CF.candidates(ctx):
        if (p.get('vg') or '') not in CF.GENERATED:
            r = CF.measure(ctx, pi, p, p['o'], a.eps)
            if r and r['state']: user.append(dict(model=p['model'], at=[round(v, 1) for v in p['o']], state=r['state'], vg=p.get('vg') or ''))
            continue
        dz, r = seat(ctx, pi, p, a.eps)
        if dz == 0.0: continue
        e = ctx['sc']['ents'][p['i']]['i']                     # p['i'] indexes the scene's entity list; its 'i' is the map's entity
        if e not in ids: sys.exit('patch_float: TARGET MISMATCH, nothing written: entity %s of the scene is not in the map' % e)
        if (m.P(e, 'model', '') or '') != p['model']: sys.exit('patch_float: TARGET MISMATCH, nothing written: entity %s is not %s' % (e, p['model']))
        nid = str(m.g(e, b'nodeID'))
        rec = dict(model=p['model'].rsplit('/', 1)[-1][:-5], at=[round(v, 1) for v in p['o']], vg=p['vg'], where=CF.where_of(p['o']))
        if dz is None:
            m.remove_node(e)
            T['remove'][nid] = dict(i=e, why='%s %s: no height seats it (least gap %s, buried %s): loose debris removed' % (r['state'], rec['model'], r['least'], r['buried']))
            removed.append(dict(rec, state=r['state'], least=r['least'], median=r['median'], buried=r['buried']))
        else:
            o = list(m.origin(e))
            o[2] = float(o[2]) + dz
            for at in m.E[e]['attrs']:
                if at[0] == b'origin': at[2] = [float(o[0]), float(o[1]), o[2]]
            T['modify'][nid] = dict(i=e, fields=['origin'], why='seated: %+.0f u (%s)' % (dz, 'was floating' if dz < 0 else 'was buried'))
            moved.append(dict(rec, dz=dz))
    os.makedirs(os.path.dirname(outp), exist_ok=True)
    if removed:
        counts = {}
        for x in m.entities(): counts[m.cls(x)] = counts.get(m.cls(x), 0) + 1
        for attrs in m.doc.prefix:
            pre = {x[0]: x for x in attrs}
            if b'map_subasset_reference_names' in pre:
                names = sorted(counts)
                pre[b'map_subasset_reference_types'][2] = [b'entity'] * len(names)
                pre[b'map_subasset_reference_names'][2] = [nm.encode() for nm in names]
                pre[b'map_subasset_reference_counts'][2] = [counts[nm] for nm in names]
                T['prefix'] += ['map_subasset_reference_counts', 'map_subasset_reference_names', 'map_subasset_reference_types']
    n = m.save(outp)
    T['output'] = outp
    json.dump(T, open(tp, 'w'), indent=1)
    json.dump(dict(tool='tools/patch_float.py', moved=moved, removed=removed, users_own_listed_only=user), open(rp, 'w'), indent=1)
    print('  moved: %s' % ', '.join('%s %+.0f' % (x['model'], x['dz']) for x in moved))
    print('  removed: %s' % ', '.join('%s %s' % (x['model'], x['at']) for x in removed))
    if user: print("  skink52's own, not touched: %d (%s)" % (len(user), ', '.join(sorted({x['model'].rsplit('/', 1)[-1][:-5] for x in user}))))
    print('patched map: %s (%d bytes); %d seated, %d removed; %.1f s' % (outp, n, len(moved), len(removed), time.time() - t0))
    if not a.no_guard:
        r = subprocess.run([sys.executable, os.path.join(HERE, 'patch_guard.py'), a.inp, outp, tp, '--strict', '--report',
                            os.path.splitext(outp)[0] + '.guard.json'], capture_output=True, text=True)
        print(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-400:])
        if r.returncode: sys.exit('patch_float: GUARD FAILED')


if __name__ == '__main__':
    main()
