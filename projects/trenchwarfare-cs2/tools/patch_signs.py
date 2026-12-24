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

24 Dec 2026 (skink52's test of the same day): the signs are new (tools/p_signs.py, staged by build_step41.py) and there are two ways to the rear
trench instead of one. So this stage first gives every generated sign the board that is right for its place, then clears it:
  sign_mortars_* in the fire trench       becomes "to the rear" (sign_rear_*), sign_firetrench_* "to the front", each with the arrow to the side on
                                          which that way really lies for a man who reads it (the _l models point left)
  a side's second dressing station        its own board (sign_dressing_*_b)
  the hung boards tk_sign_*               the same words three times a side: the model, then its _b and _c, in order along the front (not moved)
A sign that carries the right name already is only cleared. What skink52 placed or moved keeps its board. The boxes are measured from the staged
models; prop_bounds.json keeps the first version's (the generators' places hang on them).

usage: python tools/patch_signs.py --in V --out V [--targets T] [--report R] [--no-guard]
Level: "simulated" (patch_guard --strict, the box test); in game TESTING X20. AI-generated (Claude) for skink52.
"""
import argparse, json, math, os, subprocess, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import look_lib as L, patch_seams as PS, layout as LY      # noqa: E402

IGNORE = ('duckboard',)
CLEAR = 0.6               # u between a sign's box and its neighbours' after the move
OUT_MAX, SLIDE_MAX, STEP = 16.0, 120.0, 0.25
rot = L.rot
TW = lambda n: 'models/tw/%s/%s.vmdl' % (n, n)
_B = {}


def bounds(md):
    if md not in _B:
        t = L.tris_of(md) if '/sign_' in md else None
        _B[md] = [t.reshape(-1, 3).min(0).tolist(), t.reshape(-1, 3).max(0).tolist()] if t is not None else L.BOUNDS.get(md) or L.BOUNDS.get(md.replace('_dyn.vmdl', '.vmdl'))
    return _B[md]


def box(md, o, a, s):
    b = bounds(md)
    if not b: return None
    lo, hi = np.array(b[0]) * s, np.array(b[1]) * s
    c = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    return c @ rot(a).T + o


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


def right_board(sg, signs):
    """the model that belongs at this sign's place (24 Dec 2026), or its own"""
    n = sg['md'].split('/')[-1][:-5]; x, y = sg['o'][0], sg['o'][1]; base = n[:-2] if n.endswith('_l') else n; s = 1 if x > 0 else -1; ax = abs(x)
    if base.startswith(('sign_mortars_', 'sign_rear_', 'sign_firetrench_')) and LY.XF - 60 < ax < LY.XS + 90 and abs(y) < LY.FRONT_Y + 60:
        side = base.rsplit('_', 1)[1]; rear = ax < (LY.COMM_X + LY.XS) / 2                       # in the fire trench: the way to the rear; in the support trench: the way to the front
        way = np.array([s, 0.0]) if rear else np.array([0.0, min((b for _, b in LY.comms()), key=lambda v: abs(v - y)) - y])
        r = rot(sg['a'])[:2, 0]                                                                    # the reader's right hand
        return ('sign_rear_' if rear else 'sign_firetrench_') + side + ('' if r @ way > 0 else '_l')
    if n.startswith('sign_dressing_'):
        mine = sorted((q for q in signs if q['md'].split('/')[-1].startswith('sign_dressing_') and q['o'][0] * x > 0), key=lambda q: q['o'][1]); base = n[:-2] if n.endswith('_b') else n
        return base + ('_b' if mine.index(sg) % 2 else '')
    return n


HUNG = ('tk_sign_gb_gas', 'tk_sign_gb_low', 'tk_sign_de_head')      # those with a _b and a _c


def hung(props):
    """[(prop, model)]: the hung boards that repeat, each with its own version, south to north"""
    out = []; stem = lambda n: n[:-2] if n[-2:] in ('_b', '_c') else n
    for h in HUNG:
        for i, p in enumerate(sorted((p for p in props if stem(p['md'].split('/')[-1][:-5]) == h), key=lambda p: (p['o'][1], p['o'][0]))): out.append((p, TW(h + ('', '_b', '_c')[i % 3])))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description='the right board at every place, and out of the props it stood in')
    ap.add_argument('--in', dest='inp', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--targets'); ap.add_argument('--report'); ap.add_argument('--no-guard', action='store_true')
    a = ap.parse_args(argv); K = L.Patch(a, 'patch_signs', PS.V, PS.dmx, PS.safepath); m = K.m; own = L.Owner()
    props = []
    for p in L.prop_rows(m):
        if any(k in p['model'] for k in IGNORE): continue
        o = np.array(p['o'], float); s = np.array(p['s'], float); B = box(p['model'], o, p['a'], s)
        if B is not None: props.append(dict(e=p['e'], md=p['model'], o=o, a=p['a'], s=s, B=B, vg=p['vg']))
    signs = [p for p in props if '/sign_' in p['md']]
    if not signs: sys.exit('patch_signs: TARGET MISMATCH: no signs in the map')
    moves, rep = [], dict(signs=len(signs), boards=[], moved=[], left=[])
    for sg in signs: sg['was'] = sg['md']
    for sg, new in [(q, TW(right_board(q, signs))) for q in signs] + hung(props):
        if new == sg['md']: continue
        if own.users(sg['md'], sg['vg'], sg['o']): rep['boards'].append(dict(at=sg['o'].round(1).tolist(), kept=sg['md'], why="skink52's")); continue
        if not L.find(new): sys.exit('patch_signs: %s is not staged (tools/build_step41.py): nothing written' % new)
        K.key(sg['e'], 'model', new, 'the board that belongs here'); K.assets.add(new); rep['boards'].append(dict(at=sg['o'].round(1).tolist(), old=sg['md'], new=new)); sg['new'] = new
    for q, new in hung(props):
        if q.get('new') == new: moves.append(dict(model=new, was=q['md'], old=[round(float(v), 3) for v in q['o']], new=[round(float(v), 3) for v in q['o']], out=0, along=0, was_in=[]))      # so that tools/user_edits.py finds it again
    for sg in signs:
        if 'new' in sg: sg['md'] = sg['new']; sg['B'] = box(sg['md'], sg['o'], sg['a'], sg['s'])
    for sg in signs:
        near = [q for q in props if q is not sg and np.linalg.norm(q['o'][:2] - sg['o'][:2]) < 260]
        worst = lambda o: max([overlap(box(sg['md'], o, sg['a'], sg['s']), q['B']) for q in near] or [-1])
        done = lambda o, out, along, hit: moves.append(dict(model=sg['md'], was=sg['was'], old=[round(float(v), 3) for v in sg['o']], new=[round(float(v), 3) for v in o], out=round(float(out), 2), along=round(float(along), 2), was_in=hit))
        if worst(sg['o']) <= -CLEAR:
            if sg['was'] != sg['md']: done(sg['o'], 0, 0, [])
            continue
        R = rot(sg['a']); fx, fy = R @ [1.0, 0, 0], R @ [0, 1.0, 0]
        fx[2] = 0; fy[2] = 0; fx /= np.linalg.norm(fx); fy /= np.linalg.norm(fy)
        # "out" = towards its reader for a standing board; for a hung one away from what it stands in: the side of its facing axis the hit boxes' middles are not on
        hit = [q for q in near if overlap(sg['B'], q['B']) > -CLEAR]
        side = -1.0 if '/sign_' in sg['md'] else -np.sign(np.mean([(q['B'].mean(0) - sg['o']) @ fy for q in hit]) or 1.0)      # a board's painted face looks to its -y: never back into the wall (24 Dec 2026: both wood signs were)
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
            if sg['was'] != sg['md']: done(sg['o'], 0, 0, [])
            continue
        d_out, d_sl, o = best
        K.place(sg['e'], [float(v) for v in o], None, 'sign out of the props it stood in'); done(o, d_out, d_sl, sorted({os.path.basename(q['md']) for q in hit})); rep['moved'].append(moves[-1])
        sg['o'] = o; sg['B'] = box(sg['md'], o, sg['a'], sg['s'])
    K.rep.update(rep); K.save('%d signs, %d other boards, %d moved, %d left' % (len(signs), len([b for b in rep['boards'] if 'new' in b]), len(rep['moved']), len(rep['left'])))
    json.dump(dict(tool='tools/patch_signs.py', moves=moves), open(os.path.splitext(K.outp)[0] + '.moves.json', 'w'), indent=1)
    for r in rep['boards']: print('  board at %s: %s' % (r['at'], '%s -> %s' % (os.path.basename(r['old']), os.path.basename(r['new'])) if 'new' in r else "%s kept, skink52's" % r['kept']))
    for r in rep['moved']: print('  %-22s %s -> out %.2f, along %.1f (was in %s)' % (os.path.basename(r['model']), r['old'][:2], r['out'], r['along'], ', '.join(r['was_in'])))
    for r in rep['left']: print('  LEFT %s at %s: %s' % (os.path.basename(r['model']), r['at'][:2], r['why']))
    if not a.no_guard:
        r = subprocess.run([sys.executable, os.path.join(HERE, 'patch_guard.py'), a.inp, K.outp, K.tp, '--strict', '--report',
                            os.path.splitext(K.outp)[0] + '.guard.json'], capture_output=True, text=True)
        print(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-400:])
        if r.returncode: sys.exit('patch_signs: GUARD FAILED')


if __name__ == '__main__':
    main()
