"""Tests of the built bikes: python check.py [w|e ...]. FAIL = wrong, WARN = look at it. AI-generated (Claude) for skink52."""
import glob, importlib, json, os, pickle, re, sys
sys.dont_write_bytecode = True
import numpy as np
from PIL import Image
from scipy.spatial import cKDTree, ConvexHull
import build as BB          # first: the tanks have a build.py too
import bikekit as B, tankgl as G
A = BB.OUT; bad = 0
def say(ok, t, warn=False):
    global bad
    bad += not ok and not warn; print('  %-5s %s' % ('ok' if ok else 'WARN' if warn else 'FAIL', t), flush=True)


def loose(P, T):
    """pieces of LOD0 that touch nothing: every piece must come within 0.3 u of another one (points 0.35 u apart, so a real gap of 0.1 u can pass), and all must hang together"""
    out = []
    for n in ('body', 'fork', 'wheel', 'stand'):
        m = P[n][0]; ids = np.unique(m.ID); pt = []; own = []
        for i in ids:
            Q = m.V[m.F[m.ID == i]]; e = np.linalg.norm(Q[:, 1] - Q[:, 0], axis=1) + np.linalg.norm(Q[:, 2] - Q[:, 0], axis=1); k = np.minimum(np.maximum(2, (e / 0.35)).astype(int), 40)
            for q, c in zip(Q, k): u, v = np.meshgrid(np.linspace(0, 1, c), np.linspace(0, 1, c)); s = u + v <= 1; pt.append(q[0] + u[s][:, None] * (q[1] - q[0]) + v[s][:, None] * (q[2] - q[0])); own.append(np.full(s.sum(), i))
        pt = np.vstack(pt); own = np.concatenate(own); pr = cKDTree(pt).query_pairs(0.30, output_type='ndarray'); a, b = own[pr[:, 0]], own[pr[:, 1]]; par = {i: i for i in ids}
        def f(x):
            while par[x] != x: x = par[x]
            return x
        for x, y in np.unique(np.column_stack([a, b])[a != b], axis=0): par[f(x)] = f(y)
        g = {}
        for i in ids: g.setdefault(f(i), []).append(i)
        for L in sorted(g.values(), key=len)[:-1]: q = m.V[m.F[np.isin(m.ID, L)]].reshape(-1, 3); out.append('%s: %s at %s' % (n, m.idtag.get(L[0]), q.mean(0).round(1)))
    return out


for s in sys.argv[1:] or ['w', 'e']:
    q = pickle.load(open(os.path.dirname(A) + '/pk/%s.pkl' % s, 'rb')); P = q['P']; T = importlib.import_module('bike_' + s); g = T.g; n0 = T.NAME; print(n0); J = json.load(open(B.HERE + '/parts.json', encoding='utf8'))['models'][n0]
    tot = [BB.total(P, l) for l in range(3)]; say(all(t <= 1.25 * b for t, b in zip(tot, BB.BUDGET)), 'triangles %s, asked for %s' % (tot, BB.BUDGET), warn=tot[0] < 17500)
    for l in range(3):
        W = P['wheel'][l]; it = [dict(V=P['body'][l].V, F=P['body'][l].F), dict(V=P['fork'][l].V, F=P['fork'][l].F), dict(V=W.V, F=W.F, t=g.front), dict(V=W.V, F=W.F, t=g.rear)]; c, seen = G.backfaces(it, 60, 1000, None); f = sum(x.sum() for x in c) / seen; w = {}
        for m, x in zip((P['body'][l], P['fork'][l], W, W), c):
            for i in np.flatnonzero(x > 40): t = m.idtag.get(m.ID[i]); w[t] = w.get(t, 0) + int(x[i])
        say(f < 0.0035, 'LOD%d back faces %.2f %% of the picture %s' % (l, 100 * f, dict(sorted(w.items(), key=lambda z: -z[1])[:5]) if f > 0.001 else ''))
    say(all(len(np.unique(m.F)) == len(m.V) and np.isfinite(m.V).all() for L in P.values() for m in L), 'every vertex belongs to a face, all numbers finite'); a = [np.linalg.norm(np.cross(m.V[m.F[:, 1]] - m.V[m.F[:, 0]], m.V[m.F[:, 2]] - m.V[m.F[:, 0]]), axis=1).min() for L in P.values() for m in L]; say(min(a) > 1e-6, 'no triangle without area')
    L = loose(P, T); say(not L, '%d groups of pieces hang in the air %s' % (len(L), L[:12]))
    V = np.vstack([P['body'][0].V, P['fork'][0].V]); lo = V[:, 2].min(); say(lo > 5.0, 'ground clearance %.1f u' % lo); say(abs(np.linalg.norm(P['wheel'][0].V[:, [0, 2]], axis=1).max() - g.r) < 0.15, 'wheel radius %.2f' % g.r)
    lim = 40.0; F = P['fork'][0]; BT = cKDTree(P['body'][0].V); worst = {}
    for st in (-lim, -20, 20, lim):          # steering: fork against the body
        a = np.radians(st); d = g.dir; C = np.array([[0, -d[2], d[1]], [d[2], 0, -d[0]], [-d[1], d[0], 0]]); R_ = np.eye(3) + np.sin(a) * C + (1 - np.cos(a)) * C @ C; X = np.vstack([F.V, P['wheel'][0].V + g.front]); y = (X - g.pivot) @ R_.T + g.pivot; near = np.linalg.norm(np.cross(y - g.pivot, d), axis=1) > 2.6; h, i = BT.query(y); k = near & (h < 0.25)
        worst[st] = int(k.sum())
    say(max(worst.values()) < 25, 'steering to %d degrees: corners of the fork within 0.25 u of the body %s' % (lim, worst), warn=True)
    for n in ('body', 'fork'): H_ = np.array(T.HULLS[n], float); h = ConvexHull(H_); m = P[n][0].V; out = (m @ h.equations[:, :3].T + h.equations[:, 3]).max(1); say(np.percentile(out, 90) < 1.5, '%s hull: %d corners, 90 %% of the part inside or within %.1f u' % (n, len(h.vertices), np.percentile(out, 90)))
    for n, p in (('grip_l', g.grip), ('foot_driver_l', g.peg1), ('foot_passenger_l', g.peg2)): m = P['fork' if n == 'grip_l' else 'body'][0]; h = np.linalg.norm(m.V[m.F].mean(1) - p, axis=1).min(); say(h < 3.5, '%s: metal %.1f u from the pose point' % (n, h))
    for n, p in (('seat_driver', g.seat1), ('seat_passenger', g.seat2)): m = P['body'][0]; k = np.array([m.idtag.get(i) == 'seat' for i in m.ID]); Q = m.V[m.F[k]].reshape(-1, 3); z = Q[(np.abs(Q[:, 0] - p[0]) < 2.6) & (np.abs(Q[:, 1]) < 3.4), 2].max(); say(abs(z - p[2]) < 0.6, '%s: saddle top %.1f, pose %.1f' % (n, z, p[2]))
    fs = glob.glob(A + '/**/%s*' % n0, recursive=True); names = [os.path.relpath(f, A).replace('\\', '/') for f in fs]; say(all(f == f.lower() for f in names), '%d files, small letters' % len(names))
    for f in fs:
        if f.endswith(('.vmdl', '.vmat')):
            t = open(f, encoding='utf8').read(); miss = [x for x in re.findall(r'"((?:models|materials)/[^"]+)"', t) if not os.path.exists(A + '/' + x)]; ok = t.count('{') == t.count('}') and t.count('[') == t.count(']'); (miss or not ok) and say(False, '%s: missing %s, brackets %s' % (os.path.basename(f), miss, ok))
            if f.endswith('.vmdl'): say(t.count('"MaterialGroup"') == 1 and '"burnt"' in t and t.count('"LODGroup"') == 3 and ('PhysicsHullFile' in t) == (os.path.basename(f)[10:-5] in T.HULLS), os.path.basename(f) + ': 3 LODs, burnt skin, hull as planned')
        if f.endswith('.png'): im = Image.open(f); im.size[0] == im.size[1] and im.size[0] in (512, 1024, 2048) or say(False, '%s is %s' % (f, im.size))
    say(J['texture_mb'] <= 13.5, 'textures %.1f MB compiled (estimate)' % J['texture_mb']); say(json.loads(json.dumps(J)).get('planned') is None, 'parts.json holds the built numbers')
print('%d failures' % bad); sys.exit(bad > 0)
