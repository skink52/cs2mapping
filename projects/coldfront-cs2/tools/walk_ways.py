"""walk_ways.py: are the high ways of mg_coldfront logical and solid? A man's hull walks every one of them on the generated map, both ways, without a jump.

  python tools/walk_ways.py map.vmap [--layout l.json] [--only id,id]
Ways: every stair of an open house (street door -> upper floor), every stair outside a house (street -> landing -> room behind the door), every covered way (house floor -> bridge -> gate room), the gate room's outer stair, the gun hill paths (foot -> gun).
For each: reached without jumping there and back; on a covered way also the narrowest free width (a hole in the floor makes it narrower).
8 u cells, 18 u steps, create/check_play.py's man. Simulated, not seen in CS2. Exit 1 when a way fails. AI-generated (Claude) for skink52."""
import argparse, json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, HERE + '/gen']
import numpy as np
import play_measure as M, check_play as CP

CELL, NEED = 8.0, 56.0


def ways(L):
    out = []; f = lambda b: next((q for q in L['buildings'] if q['id'] == b), None)
    for b in L['buildings']:
        s = (b.get('inside') or {}).get('stair')
        if not (b.get('enter') and s): continue
        d = min(b['doors'], key=lambda d: math.dist(d[:2], s['at']))
        out.append((b['id'] + ' stair', b['id'], (d[0], d[1], 'floor'), None, 'upper'))
    for o in L.get('outer_stairs', []):                                 # by this stair alone: only its own ground counts, 90 u round it and 70 u behind the door
        p = M.poly(f(o['house'])); d = np.array(o['door'][:2], float); k = min(range(len(p)), key=lambda k: abs(math.dist(p[k - 1], d) + math.dist(p[k], d) - math.dist(p[k - 1], p[k])))
        if np.sum(p[:, 0] * np.roll(p[:, 1], -1) - p[:, 1] * np.roll(p[:, 0], -1)) < 0: u, n = (p[k - 1] - p[k]), 1
        else: u, n = (p[k] - p[k - 1]), 1
        u = u / np.linalg.norm(u); v = np.array((u[1], -u[0])); u = u * (1 if o['dir'] > 0 else -1); w = o.get('w', 64) / 2; foot = d + u * 262 + v * w; end = d - v * 46
        out.append((o['id'] + ' outside', o['house'], (foot[0], foot[1], 'floor'), (end[0], end[1], 'up'), ('only', d, u, v)))
    for o in L.get('breaches', []):                                     # through the wall alone: only the ground 90 u on both sides of the hole counts
        a, b = [np.array(q, float) for q in o['at']]; v = np.array((0.0, 1.0)) if abs(a[1] - b[1]) > abs(a[0] - b[0]) else np.array((1.0, 0.0)); v = v if np.dot(a - b, v) > 0 else -v; g = a + v * 42; e = b - v * 42; out.append((o['id'], o['houses'][1], (*g, 'up'), (*e, 'up'), ('only', b, np.array((v[1], -v[0])), v)))
    for w in L.get('sky_ways', []):
        a, b = np.array(w['from'][:2], float), np.array(w['to'][:2], float); u = (b - a) / math.dist(a, b); z = w['floor']
        out.append((w['id'], w['id'], (*(a - u * 40), z), (*(b + u * 50), z), (a, b)))
        h = f(w['house']); d = h['doors'][0]; out.append(('%s: street -> %s -> gate room' % (w['id'], w['house']), w['id'], (d[0], d[1], 'floor'), (*(b + u * 50), z), None))
    for r in L['rooms']:
        x0, y0, x1, y1 = r['box']; c = ((x0 + x1) / 2, (y0 + y1) / 2, r['floor']); g = 'gate_w' if r['id'].endswith('_w') else 'gate_e'; d = f(g)['doors']
        for q in d: out.append(('%s: street door %d,%d -> room' % (g, q[0], q[1]), r['id'], (q[0], q[1], 'floor'), c, None))
        out.append(('%s: outer stair -> room' % r['id'], r['id'], 'outer', c, None))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('map'); ap.add_argument('--layout', default=M.ROOT + '/data/layout_blockout.json'); ap.add_argument('--only', default=''); a = ap.parse_args()
    L = json.load(open(a.layout, encoding='utf8')); sc, _ = M.scene(a.map); T = sc['tris']; lo, hi = T.min(1), T.max(1); only = [q for q in a.only.split(',') if q]; bad = 0; cache = {}; print('map read', flush=True)
    B = {b['id']: b for b in L['buildings']}
    for name, key, s, e, extra in ways(L):
        if only and not any(o in name for o in only): continue
        if s == 'outer': s = None
        p = [q[:2] for q in (s, e) if q]; b = B.get(key)
        if b: q = M.poly(b); box = (*(q.min(0) - 140), *(q.max(0) + 140)) if not extra or extra == 'upper' else (*(np.vstack([q, p]).min(0) - 150), *(np.vstack([q, p]).max(0) + 150))
        else:
            r = next((q for q in L['rooms'] if q['id'] == key), None) or next(q for q in L['rooms'] if q['id'] == next(w for w in L['sky_ways'] if w['id'] == key)['room'])
            w = next((w for w in L.get('sky_ways', []) if w['room'] == r['id']), None); pts = [r['box'][:2], r['box'][2:]] + [x for x in p] + ([x for x in M.poly(B[w['house']])] if w else []); pts = np.array(pts, float); box = (*(pts.min(0) - 330), *(pts.max(0) + 330))
        k = tuple(np.round(box))
        if k not in cache:
            cache.clear(); q = (hi[:, 0] > box[0]) & (lo[:, 0] < box[2]) & (hi[:, 1] > box[1]) & (lo[:, 1] < box[3]) & (lo[:, 2] < 460); sub = dict(sc, tris=T[q], kinds=sc['kinds'][q], srcs=sc['srcs'][q]); CP.setup_grid(box, CELL, margin=16); G = CP.Grid(sub, False); cache[k] = G
        G = cache[k]; W = G.walk; z = G.Z.ravel(); c = np.arange(G.K * CP.NC) % CP.NC; X = CP.X0 + (c // CP.NY + .5) * CELL; Y = CP.Y0 + (c % CP.NY + .5) * CELL; free = ~G.blocked.ravel() & np.isfinite(z)
        if s is None:                                                     # the outer stair: from any street ground beside the room, not through the tower: the man starts at the low end
            sg = -1 if key.endswith('_w') else 1; g = np.nonzero(free & (abs(X - e[0]) < 330) & (Y * sg > abs(e[1]) + 90) & (z < 40))[0]
        else: g = np.array(G.nodes_near(s[0], s[1], 10 if s[2] == 'floor' else 144 + B[key].get('z', 0) if s[2] == 'up' else s[2], 30 if s[2] == 'up' else 60, 44))
        if not len(g): print('FAIL %-52s nobody can stand at the start' % name); bad += 1; continue
        if isinstance(extra, tuple) and isinstance(extra[0], str):
            q, u, v = extra[1:]; a_, b_ = (X - q[0]) * u[0] + (Y - q[1]) * u[1], (X - q[0]) * v[0] + (Y - q[1]) * v[1]; keep = free & (a_ > -100) & (a_ < 330) & (b_ > -70) & (b_ < 160); from scipy.sparse import diags; D_ = diags(keep.astype(float)); W2 = (D_ @ W.astype(float) @ D_).tocsr(); W2.eliminate_zeros()
            r, back = CP.reach(W2, list(g)), CP.reach(W2, list(g), True); fl = float(np.nanmedian(z[free & M.inside(X, Y, M.poly(b)) & (z > 120 + B[key].get('z', 0)) & (z < 210 + B[key].get('z', 0))])); t = np.array(G.nodes_near(e[0], e[1], fl, 40, 30)); m = keep & r & back
            ok = len(t) and bool(m[t].any()); wd = [CELL * len(np.unique(np.round(b_[m & (abs(a_ - k) < 5) & (b_ > 0) & (b_ < 70)] / CELL))) + 24 for k in range(-20, 215, 8)]; print('%-4s %-52s %s, free width %d u or more' % ('ok' if ok else 'FAIL', name, 'up and down on foot, floor %d' % fl if ok else 'NOT passable', min(wd))); bad += not ok; continue
        r, back = CP.reach(W, list(g)), CP.reach(W, list(g), True)
        if extra == 'upper':
            m = M.inside(X, Y, M.poly(b)) & (z > 120) & (z < 200) & free; n = int((m & r & back).sum()); ok = n > 60; print('%-4s %-52s upper floor: %d of %d cells reached on foot and back' % ('ok' if ok else 'FAIL', name, n, int(m.sum()))); bad += not ok; continue
        t = np.array(G.nodes_near(*e, 40, 30)); ok = len(t) and bool((r & back)[t].any()); more = ''
        if isinstance(extra, tuple):                                      # the bridge itself: width free for hulls at every 8 u, and holes
            q0, q1 = extra; Ln = math.dist(q0, q1); u = (q1 - q0) / Ln; v = np.array((-u[1], u[0])); S = (X - q0[0]) * u[0] + (Y - q0[1]) * u[1]; D = (X - q0[0]) * v[0] + (Y - q0[1]) * v[1]
            on = (S > 0) & (S < Ln) & (abs(D) < 70) & (abs(z - e[2]) < 20) & free & r; wd = [CELL * len(np.unique(np.round(D[on & (abs(S - k) < 5)] / CELL))) + 32 for k in np.arange(8, Ln - 4, 8)]
            ok = ok and min(wd) >= NEED; more = 'free width %d to %d u over %d u' % (min(wd), max(wd), Ln)
        print('%-4s %-52s %s %s' % ('ok' if ok else 'FAIL', name, 'reached both ways' if ok else 'NOT reached (there %s, back %s)' % (bool(len(t)) and bool(r[t].any()), bool(len(t)) and bool(back[t].any())), more.strip(', '))); bad += not ok
    print('%d ways fail' % bad); return bool(bad)


if __name__ == '__main__': sys.exit(main())
