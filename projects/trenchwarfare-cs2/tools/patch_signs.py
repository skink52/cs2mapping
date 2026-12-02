"""Signs out of the props they stood in (2 Dec 2026, skink52: "some of the signs are intersecting with other props, bring them out of the
other props but keep them next to walls so they don't take up walkway space"), as one guarded delta patch: chain stage 9s_signs, after the
user's edits (9_user), so a sign skink52 moved in Hammer is cleared from where skink52 left it.

Found 2 Dec: every trench sign (make_map wall_sign: 3.8 u off the wall line) stood 4-8 u inside the revetment behind it (the revetments'
posts and planks stand up to 6.3 u proud of the wall line, the sign's own post 3-7 u behind its board), and the two aerodrome signs stood in
a parked aircraft's box.
Each sign (models/tw/sign_*) is tested against every prop within 200 u (their model bounds as oriented boxes, prop_bounds.json; duckboards
underfoot left out). An overlapping sign moves the least that clears all of them: first straight out along its own facing axis (away from
the wall, so it stays against it), at most OUT_MAX; then, if that is not enough, along its board (along the wall) as well, up to SLIDE_MAX.
Height is kept. Nothing else changes. Each move is written to <out>.moves.json (old -> new), which tools/user_edits.py reads to match a
sign skink52 later moves in Hammer (its recorded position is then the cleared one) back to where the chain has it before this stage.

usage: python tools/patch_signs.py --in V --out V [--targets T] [--report R] [--no-guard]
Level: "simulated" (patch_guard --strict, the box test); in game TESTING X20. AI-generated (Claude) for skink52.
"""
import argparse, json, math, os, subprocess, sys, time, zlib
import numpy as np
from scipy.spatial.transform import Rotation as Rot

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
OUT = os.path.join(PROJ, 'out')
sys.path[:] = [os.path.join(PROJ, '..', '..', 'tools')] + [p for p in sys.path if os.path.normcase(os.path.abspath(p or '.')) != os.path.normcase(HERE)]
import vmapedit as V      # noqa: E402
import dmx                # noqa: E402
import safepath           # noqa: E402

BOUNDS = json.load(open(os.path.join(HERE, 'prop_bounds.json')))
IGNORE = ('duckboard',)
CLEAR = 0.6               # u between a sign's box and its neighbours' after the move
OUT_MAX, SLIDE_MAX, STEP = 12.0, 120.0, 0.25


def rot(a): return Rot.from_euler('ZYX', [a[1], a[0], a[2]], degrees=True)


def box(md, o, a, s):
    b = BOUNDS.get(md) or BOUNDS.get(md.replace('_dyn.vmdl', '.vmdl'))
    if not b: return None
    lo, hi = np.array(b[0]) * s, np.array(b[1]) * s
    c = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    return rot(a).apply(c) + o


def overlap(A, B):
    """separating-axis overlap of two oriented boxes (8 corners each); <= 0: apart"""
    ax = []
    for C in (A, B):
        for k in (4, 2, 1):
            v = C[k] - C[0]; n = np.linalg.norm(v)
            if n > 1e-9: ax.append(v / n)
    pen = 1e9
    for a in ax:
        pa, pb = A @ a, B @ a
        pen = min(pen, min(pa.max(), pb.max()) - max(pa.min(), pb.min()))
        if pen <= 0: return pen
    return pen


def main(argv=None):
    ap = argparse.ArgumentParser(description='signs out of the props they stand in')
    ap.add_argument('--in', dest='inp', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--targets'); ap.add_argument('--report'); ap.add_argument('--no-guard', action='store_true')
    a = ap.parse_args(argv)
    outp = os.path.abspath(a.out)
    if not safepath.inside(OUT, outp) or os.path.normcase(outp) == os.path.normcase(os.path.abspath(a.inp)):
        sys.exit('patch_signs: --out must be under %s and not the input' % OUT)
    tp = a.targets or os.path.splitext(outp)[0] + '.targets.json'; rp = a.report or os.path.splitext(outp)[0] + '.report.json'
    mp = os.path.splitext(outp)[0] + '.moves.json'
    t0 = time.time()
    raw = open(a.inp, 'rb').read()
    m = V.Map(a.inp, data=raw); m.path = a.inp
    T = dict(input=os.path.abspath(a.inp), input_bytes=len(raw), input_crc32='%08x' % (zlib.crc32(raw) & 0xffffffff), modify={}, remove={}, add=[],
             prefix=[], root=False)
    props = []
    for e in m.entities():
        if m.cls(e) not in ('prop_static', 'prop_dynamic'): continue
        md = m.P(e, 'model', '') or ''
        if any(k in md for k in IGNORE): continue
        o = np.array(m.origin(e), float); an = [float(v) for v in m.g(e, b'angles')]; s = np.array(m.g(e, b'scales') or [1, 1, 1], float)
        B = box(md, o, an, s)
        if B is not None: props.append(dict(e=e, md=md, o=o, a=an, s=s, B=B))
    signs = [p for p in props if '/sign_' in p['md']]
    moves, rep = [], dict(tool='tools/patch_signs.py', signs=len(signs), moved=[], left=[])
    for sg in signs:
        near = [q for q in props if q is not sg and np.linalg.norm(q['o'][:2] - sg['o'][:2]) < 260]
        worst = lambda o: max([overlap(box(sg['md'], o, sg['a'], sg['s']), q['B']) for q in near] or [-1])
        if worst(sg['o']) <= -CLEAR: continue
        R = rot(sg['a']); fx, fy = R.apply([1.0, 0, 0]), R.apply([0, 1.0, 0])
        fx[2] = 0; fy[2] = 0; fx /= np.linalg.norm(fx); fy /= np.linalg.norm(fy)
        # "out" = away from what it stands in: the side of the sign's facing axis the hit boxes' middles are not on
        hit = [q for q in near if overlap(sg['B'], q['B']) > -CLEAR]
        side = -np.sign(np.mean([(q['B'].mean(0) - sg['o']) @ fy for q in hit]) or 1.0)
        best = None
        for d_out in np.arange(0, OUT_MAX + 1e-6, STEP):                   # straight out first: the sign keeps its place on the wall
            o = sg['o'] + fy * side * d_out
            if worst(o) <= -CLEAR: best = (d_out, 0.0, o); break
        if best is None:                                                   # then along the wall too, the shortest slide that clears
            for d_sl in sorted(np.arange(-SLIDE_MAX, SLIDE_MAX + 1e-6, 1.0), key=abs):
                for d_out in np.arange(0, OUT_MAX + 1e-6, 1.0):
                    o = sg['o'] + fy * side * d_out + fx * d_sl
                    if worst(o) <= -CLEAR: best = (d_out, d_sl, o); break
                if best: break
        if best is None:
            rep['left'].append(dict(model=sg['md'], at=sg['o'].round(2).tolist(), why='no clear spot within %g u out and %g u along' % (OUT_MAX, SLIDE_MAX)))
            continue
        d_out, d_sl, o = best
        dmx.set_(m.E[sg['e']], b'origin', dmx.T_V3, [float(v) for v in o])
        T['modify'][str(m.g(sg['e'], b'nodeID'))] = dict(i=sg['e'], fields=['origin'], why='sign out of the props it stood in')
        rec = dict(model=sg['md'], old=[round(float(v), 3) for v in sg['o']], new=[round(float(v), 3) for v in o], out=round(float(d_out), 2), along=round(float(d_sl), 2),
                   was_in=sorted({os.path.basename(q['md']) for q in hit}))
        moves.append(rec); rep['moved'].append(rec)
        sg['o'] = o; sg['B'] = box(sg['md'], o, sg['a'], sg['s'])
    os.makedirs(os.path.dirname(outp), exist_ok=True)
    n = m.save(outp)
    T['output'] = outp
    json.dump(T, open(tp, 'w'), indent=1); json.dump(rep, open(rp, 'w'), indent=1); json.dump(dict(tool='tools/patch_signs.py', moves=moves), open(mp, 'w'), indent=1)
    for r in moves: print('  %-22s %s -> out %.2f, along %.1f (was in %s)' % (os.path.basename(r['model']), r['old'][:2], r['out'], r['along'], ', '.join(r['was_in'])))
    for r in rep['left']: print('  LEFT %s at %s: %s' % (os.path.basename(r['model']), r['at'][:2], r['why']))
    print('patched map: %s (%d bytes); %d signs, %d moved, %d left; %.1f s' % (outp, n, len(signs), len(moves), len(rep['left']), time.time() - t0))
    if not a.no_guard:
        r = subprocess.run([sys.executable, os.path.join(HERE, 'patch_guard.py'), a.inp, outp, tp, '--strict', '--report',
                            os.path.splitext(outp)[0] + '.guard.json'], capture_output=True, text=True)
        print(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-400:])
        if r.returncode: sys.exit('patch_signs: GUARD FAILED')


if __name__ == '__main__':
    main()
