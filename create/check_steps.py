"""Steps a player has to jump: every edge in a map where a floor rises 18 to 56 u at once. For mappers and generators: a stair whose first riser
is too high, a deck that begins above the ground, a threshold that looks like a step and isn't one.

usage: python check_steps.py <map.vmap> x0,y0,x1,y1 [--model-root DIR ...] [--lo 18] [--hi 56] [--zmax Z] [--min-len 20] [--all] [--json out.json]
       python check_steps.py --scene play_scene_x.pkl x0,y0,x1,y1       a scene check_play.py has already cached (nothing is read twice)
       python check_steps.py --selftest                                 synthetic, a few seconds

It only lists; it can't know which edge stands across a route. The side of a stair, a plinth or a crate is listed too, so read the list with the map
open, or give the box of one stair. On a 4-u grid: both floors standable (normal z 0.7) with 64 u of headroom, outside every closed solid, each
part of 2,900 u2 or more of floor, the rise within 12 u, the edge --min-len u or longer. --zmax leaves out floors above that height (roofs).
Printed: length, middle of the edge, lower -> upper floor, rise, direction of the rise, what the upper floor belongs to, and how much of the edge has
24 u of flat floor above (up) and below (dn); edges with less than half of either are left out without --all.
Python loops over the box: a building takes seconds, a whole map minutes. --model-root: folders with the .vmdl files (for the props' hulls).

From a script: scan(sc, box, ...) with a scene of check_play.load_scene -> [dict], the longest first.
How far checked: Unit tested, and run on one generated 64-player map. Never compared with a jump in CS2: 18 is the step height, 56 a standing jump (movement.py).
AI-generated code for skink52's cs2mapping. Licence: PolyForm Noncommercial 1.0.0 (see LICENSE)."""
import argparse, json, os, sys
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import check_play as CP

C = 4.0                        # grid
HEAD, FLAT = 64.0, 24.0        # headroom; flat floor wanted on both sides
PART = int(2900 / (C * C))     # a floor of fewer cells than this is a ledge, a crate top, a beam


def layers(sc, box):
    """{(i, j): [(z, normal z, kind, source)]} of every surface over the cell centres of the box"""
    x0, y0, x1, y1 = box; T = sc['tris']; kinds = sc['kinds']; srcs = sc['srcs']; mn = T.min(1); mx = T.max(1)
    ok = np.isin(kinds, (CP.K_TERRAIN, CP.K_WORLD, CP.K_CLIP, CP.K_HULL)) & (mx[:, 0] >= x0) & (mn[:, 0] <= x1) & (mx[:, 1] >= y0) & (mn[:, 1] <= y1)
    nx, ny = int((x1 - x0) / C), int((y1 - y0) / C); up = defaultdict(list)
    for i in np.nonzero(ok)[0]:
        a, b, c = T[i]; n = np.cross(b - a, c - a); l = np.linalg.norm(n)
        if l < 1e-6 or abs(n[2] / l) < 0.02: continue
        i0 = max(0, int(np.ceil((mn[i, 0] - x0) / C - 0.5))); i1 = min(nx - 1, int(np.floor((mx[i, 0] - x0) / C - 0.5)))
        j0 = max(0, int(np.ceil((mn[i, 1] - y0) / C - 0.5))); j1 = min(ny - 1, int(np.floor((mx[i, 1] - y0) / C - 0.5)))
        if i1 < i0 or j1 < j0: continue
        X, Y = np.meshgrid(x0 + (np.arange(i0, i1 + 1) + .5) * C, y0 + (np.arange(j0, j1 + 1) + .5) * C, indexing='ij')
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        u = ((b[1] - c[1]) * (X - c[0]) + (c[0] - b[0]) * (Y - c[1])) / d; v = ((c[1] - a[1]) * (X - c[0]) + (a[0] - c[0]) * (Y - c[1])) / d; w = 1 - u - v
        m = (u >= -1e-6) & (v >= -1e-6) & (w >= -1e-6)
        if not m.any(): continue
        Z = u * a[2] + v * b[2] + w * c[2]; kd = int(kinds[i]); s = int(srcs[i]); nz = float(n[2] / l)
        for p, q in zip(*np.nonzero(m)): up[(int(p) + i0, int(q) + j0)].append((float(Z[p, q]), nz, kd, s))
    return up


def floors(up):
    """{cell: [(z, kind, source)]}: where somebody can stand"""
    out = {}
    for c, L in up.items():
        L = sorted(L); f = []; g = []
        for z, nz, kd, s in L:
            if nz < CP.MV.STANDABLE_NZ: continue
            if f and z - f[-1][0] < 1.0: f[-1] = (z, kd, s)
            else: f.append((z, kd, s))
        for z, kd, s in f:
            a = next((q for q in L if q[0] > z + 2), None)
            if a and a[0] < z + HEAD: continue                                                                    # no headroom
            if sum(1 if q[1] > 0 else -1 for q in L if q[0] > z + 1.5 and q[2] != CP.K_TERRAIN) > 0: continue     # more tops than undersides over it: inside a closed solid
            g.append((z, kd, s))
        out[c] = g
    return out


def source(sc, s):
    if s < 0: m = sc['meshes'][-1 - s]; return (m.get('mats') or [m.get('mat', 'world')])[0].split('/')[-1]
    return CP.short(sc['props'][s]['model'])


def scan(sc, box, lo=18.0, hi=56.0, zmax=np.inf, min_len=20.0, all_=False):
    fl = floors(layers(sc, box)); comp = {}; size = []
    for c, L in fl.items():                                                            # parts of floor that hang together without a step
        for k in range(len(L)):
            if (c, k) in comp: continue
            n = len(size); st = [(c, k)]; comp[(c, k)] = n; m = 0
            while st:
                (a, b), q = st.pop(); m += 1; z = fl[(a, b)][q][0]
                for d in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    o = (a + d[0], b + d[1])
                    for r, t in enumerate(fl.get(o, ())):
                        if abs(t[0] - z) <= 8 and (o, r) not in comp: comp[(o, r)] = n; st.append((o, r))
            size.append(m)
    big = lambda c, z: any(abs(t[0] - z) < 0.01 and size[comp[(c, k)]] >= PART for k, t in enumerate(fl.get(c, ())))
    E = []
    for (i, j), L in fl.items():
        for di, dj in ((3, 0), (-3, 0), (0, 3), (0, -3)):
            M = fl.get((i + di, j + dj))
            if not M: continue
            mid = [fl.get((i + di * t // 3, j + dj * t // 3), []) for t in (1, 2)]
            for z, kd, s in L:
                h = next((m for m in M if lo < m[0] - z <= hi), None)
                if h is None or h[0] > zmax or any(abs(m[0] - z) <= lo for m in M): continue
                zz = [z] + [min((abs(q[0] - z), q[0]) for q in L2)[1] for L2 in mid if L2] + [h[0]]      # one jump in the 12 u, not a slope
                if max(b - a for a, b in zip(zz, zz[1:])) > lo and big((i, j), z) and big((i + di, j + dj), h[0]):
                    E.append((box[0] + (i + .5 + di / 2) * C, box[1] + (j + .5 + dj / 2) * C, z, h[0], h[2], (di > 0) - (di < 0), (dj > 0) - (dj < 0), i, j))
    near = defaultdict(list); seen = set(); out = []
    for n, e in enumerate(E): near[(int(e[0] // 8), int(e[1] // 8), e[5], e[6])].append(n)
    for n in range(len(E)):
        if n in seen: continue
        st = [n]; seen.add(n); g = []
        while st:
            a = st.pop(); g.append(a); e = E[a]; k0, k1 = int(e[0] // 8), int(e[1] // 8)
            for p in (-1, 0, 1):
                for q in (-1, 0, 1):
                    for b in near.get((k0 + p, k1 + q, e[5], e[6]), ()):
                        if b not in seen and abs(E[b][2] - e[2]) < 8 and abs(E[b][3] - e[3]) < 8: seen.add(b); st.append(b)
        G = np.array([E[a][:4] for a in g]); ln = float(max(np.ptp(G[:, 0]), np.ptp(G[:, 1]))); d = E[g[0]][5:7]
        if ln < min_len: continue
        flat = lambda i, j, z, sg, ts: all(any(abs(q[0] - z) < lo for q in fl.get((i + sg * d[0] * t, j + sg * d[1] * t), [])) for t in ts)
        up_ = sum(flat(E[a][7], E[a][8], E[a][3], 1, (4, 6, 8)) for a in g) / len(g); dn_ = sum(flat(E[a][7], E[a][8], E[a][2], -1, (1, 3, 5)) for a in g) / len(g)
        if not all_ and (up_ <= 0.5 or dn_ <= 0.5): continue
        c = G.mean(0); r = G[:, 3] - G[:, 2]
        out.append(dict(length=round(ln), x=round(float(c[0]), 1), y=round(float(c[1]), 1), z0=round(float(c[2]), 1), z1=round(float(c[3]), 1), rise=[round(float(r.min()), 1), round(float(r.max()), 1)],
                        dir=[int(d[0]), int(d[1])], of=source(sc, E[g[0]][4]), up=round(up_, 2), dn=round(dn_, 2)))
    return sorted(out, key=lambda q: -q['length'])


class _Map(CP.Adapter):
    name = 'steps'


def selftest():
    """a deck 40 u up (listed), one 16 u up (a step), a ramp to 40 (a slope), a crate top (too small), the same deck under a low roof (no headroom)"""
    B = [((-600, -600, -16), (600, 600, 0)), ((0, 0, 0), (200, 200, 40)), ((-300, 0, 0), (-100, 200, 16)), ((300, 0, 0), (332, 32, 40)), ((0, -400, 0), (200, -200, 40)), ((-20, -420, 80), (220, -180, 96))]
    T = [CP.box_tris(np.array(a, float), np.array(b, float)) for a, b in B]
    ramp = np.array([[(-300, -300, 0), (-100, -300, 40), (-100, -100, 40)], [(-300, -300, 0), (-100, -100, 40), (-300, -100, 0)]], float)
    sc = dict(tris=np.concatenate(T + [ramp]), kinds=np.concatenate([np.full(len(t), CP.K_WORLD, np.int8) for t in T] + [np.full(2, CP.K_TERRAIN, np.int8)]),
              srcs=np.concatenate([np.full(len(t), -1 - i) for i, t in enumerate(T)] + [np.full(2, -7)]), meshes=[dict(mats=['m/box%d.vmat' % i]) for i in range(7)], props=[])
    r = scan(sc, (-600, -600, 600, 600)); bad = 0
    def check(name, ok):
        nonlocal bad
        print('%-4s %s' % ('ok' if ok else 'FAIL', name)); bad += not ok
    deck = [q for q in r if q['of'] == 'box1.vmat']; print('    ' + '; '.join('%s %d u %s %s' % (q['of'], q['length'], q['rise'], q['dir']) for q in r))
    check('the four sides of the 40-u deck', len(deck) == 4 and all(q['rise'] == [40.0, 40.0] and 180 <= q['length'] <= 204 for q in deck) and sorted(q['dir'] for q in deck) == [[-1, 0], [0, -1], [0, 1], [1, 0]])
    check('of the ramp only its open sides and its end, never the way up; no step, crate top or deck without headroom', {q['of'] for q in r} == {'box1.vmat', 'box6.vmat'} and not any(q['of'] == 'box6.vmat' and q['dir'] == [1, 0] for q in r))
    check('--lo 12 lists the 16-u deck too', any(q['of'] == 'box2.vmat' for q in scan(sc, (-600, -600, 600, 600), lo=12.0)))
    check('--zmax 30 leaves out what is higher', not any(q['z1'] > 30 for q in scan(sc, (-600, -600, 600, 600), zmax=30.0)))
    print('%d failed' % bad); return 1 if bad else 0


def main(argv=None):
    if '--selftest' in (sys.argv[1:] if argv is None else argv): return selftest()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('vmap', nargs='?'); ap.add_argument('box', nargs='?')
    ap.add_argument('--scene'); ap.add_argument('--model-root', action='append', default=[]); ap.add_argument('--lo', type=float, default=18.0); ap.add_argument('--hi', type=float, default=56.0)
    ap.add_argument('--zmax', type=float, default=np.inf); ap.add_argument('--min-len', type=float, default=20.0); ap.add_argument('--all', action='store_true'); ap.add_argument('--json')
    raw = sys.argv[1:] if argv is None else list(argv)
    raw = [' ' + v if v.startswith('-') and v[1:2].isdigit() else v for v in raw]                      # a box that starts with a minus is no option
    a = ap.parse_args(raw)
    if a.scene and a.vmap and a.box is None: a.box, a.vmap = a.vmap, None
    if not a.box or not (a.vmap or a.scene): ap.print_usage(); return 2
    try:
        box = tuple(float(v) for v in a.box.split(','))
        if len(box) != 4: raise ValueError('the box needs four numbers: x0,y0,x1,y1')
        if a.scene:
            import pickle
            with open(a.scene, 'rb') as f: sc = pickle.load(f)
        else: A = _Map(); A.model_roots = a.model_root; sc = CP.load_scene(a.vmap, A)
    except (OSError, ValueError) as e: print('cannot read: %s' % e, file=sys.stderr); return 2
    r = scan(sc, box, a.lo, a.hi, a.zmax, a.min_len, a.all)
    for q in r: print('len %4d at (%6.0f, %6.0f) %6.1f -> %6.1f  rise %.1f..%.1f dir %s  %s  up %.2f dn %.2f' % (q['length'], q['x'], q['y'], q['z0'], q['z1'], *q['rise'], tuple(q['dir']), q['of'], q['up'], q['dn']))
    print('%d edges that need a jump (listed, not judged)' % len(r))
    if a.json:
        with open(a.json, 'w') as f: json.dump(r, f, indent=1)
    return 0


if __name__ == '__main__': sys.exit(main())
