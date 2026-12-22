"""Checks on every model: exits 1 on a failure. usage: python check.py [models ...]. The visibility test uses review.py's rasteriser (numba).
  budget     triangles per LOD and texture edge against BUDGET
  bounds     bounds, pivots, sight and muzzle points against parts.json and the contract
  mesh       degenerate and duplicate faces, vertex normals against their face, unit normals
  uv         charts inside the atlas, not overlapping; no texel claimed twice inside one piece
  holes      from 26 directions no back face is the nearest surface, over LIMIT of the pixels (an open edge that shows, or a flipped face)
  sweep      guns -5..85 against mount and base; mount and guns through 360 degrees against the base
  fight      faces of two pieces that look the same way within 0.03 u of one plane (z-fighting)
AI-generated (Claude) for skink52."""
import sys, os, json, time
import numpy as np
from scipy.spatial import cKDTree
import core, geo, bake, build
from models import MODELS

HERE = os.path.dirname(os.path.abspath(__file__)); BAD = []
BUDGET = {'aa': (16000, 7000, 2500, 1500), 'tube': (6000, 2400, 1200), 'round': (800, 300), 'wreck': (14000, 6000, 2000), 'rack': (3000, 1200, 400)}
CONTRACT = {'cf_aa_w': dict(trunnion=60), 'cf_aa_e': dict(trunnion=60)}
HOLES = 0.0015; B = 999


def say(ok, name, what, txt):
    print('%-4s %-22s %-7s %s' % ('ok' if ok else 'FAIL', name, what, txt), flush=True)
    if not ok: BAD.append((name, what, txt))


def budget(n):
    D = MODELS[n]; T = core.tris(D)
    if 'guns' in T: S = [sum(T[p][l] for p in ('base', 'mount', 'guns', 'belt')) for l in range(4)]; say(all(a <= b for a, b in zip(S, BUDGET['aa'])), n, 'budget', 'all parts %s of %s' % (S, BUDGET['aa']))
    for p, t in T.items():
        if p in ('base', 'mount', 'guns', 'belt'): continue
        b = BUDGET['wreck' if p == 'wreck' else 'rack' if p == 'rack' else 'round' if p in ('rocket', 'missile') else 'tube']; say(all(x <= y for x, y in zip(t, b)), n + ' ' + p, 'budget', '%s of %s' % (t, b))
    say(max(D['tex'].values()) <= 2048 and len(D['tex']) <= 3, n, 'budget', 'atlases %s' % D['tex'])


def bounds(n, J):
    D = MODELS[n]; Q = J['models'][n]; now = json.loads(json.dumps(build.describe([n])))['models'][n]; say({k: {a: b for a, b in v.items() if a in ('bounds', 'pivot', 'triangles', 'hulls')} for k, v in now['parts'].items()} == {k: {a: b for a, b in v.items() if a in ('bounds', 'pivot', 'triangles', 'hulls')} for k, v in Q['parts'].items()} and now['points'] == Q['points'], n, 'bounds', 'parts.json is current')
    for p, v in now['parts'].items():
        lo, hi = np.array(v['bounds']); out = max([max((lo - np.array(h['bounds'][0])).max(), (np.array(h['bounds'][1]) - hi).max()) for h in v['hulls']] + [0]); say(out < 0.02 and all(4 <= h['points'] <= 26 for h in v['hulls']), n + ' ' + p, 'bounds', '%d hulls inside the drawn bounds' % len(v['hulls']))
    pt = Q['points']
    if 'trunnion' in pt:
        g = np.array(now['parts']['guns']['bounds']); f = np.array(now['parts']['base']['bounds']); m = np.array(now['parts']['mount']['bounds'])
        say(now['parts']['guns']['pivot'] == [0, 0, CONTRACT[n]['trunnion']] and pt['trunnion'][2] >= 56, n, 'bounds', 'trunnions on the traverse axis at z %g (at least 56)' % pt['trunnion'][2])
        say(abs(g[1][0] - pt['muzzle'][0]) < 0.05, n, 'bounds', 'the muzzle point is the front of the barrels (%.2f)' % g[1][0]); say(-0.1 < f[0][2] < 0.1 and m[0][2] > 14, n, 'bounds', 'base stands on z 0, nothing of the mount below z %.1f' % m[0][2])
        rear = -min(m[0][0], g[0][0]); say(-pt['seat'][0] - 16 >= rear, n, 'bounds', 'the gunner (16 u wide) stands %.1f u clear behind the mount' % (-pt['seat'][0] - 16 - rear))
        P = np.vstack([core.lods(D['parts']['guns'])[0].V]); d = np.linalg.norm(P - np.array(pt['sight_eye']), axis=1).min(); say(d > 8, n, 'bounds', 'nothing of the guns within %.1f u of the eye' % d)
        for q in (0, 45, 85):          # the mount must not come near the camera, which rides in the guns' frame
            e = geo.rot('y', -q) @ np.array(pt['sight_eye'], float) + pt['trunnion']; d = np.linalg.norm(core.lods(D['parts']['mount'])[0].V - e, axis=1).min(); say(d > 6, n, 'bounds', 'mount %.1f u from the eye at %d degrees' % (d, q))


def mesh(n, p, l, m):
    P = m.V[m.F]; c = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); a = np.linalg.norm(c, axis=1); fn = c / np.maximum(a, 1e-12)[:, None]; bad = int((a < 2e-6).sum())
    q = np.sort(np.unique(np.round(P.reshape(-1, 3) * 500).astype(np.int64), axis=0, return_inverse=True)[1].reshape(-1, 3), 1); dup = len(q) - len(np.unique(q, axis=0)); N = m.N[m.F]; flip = int(((N * fn[:, None]).sum(2) < 0.05).any(1).sum()); unit = float(np.abs(np.linalg.norm(m.N, axis=1) - 1).max())
    return bad, dup, flip, unit


def uv_piece(m):
    """area claimed twice inside one piece's charts, as a share of its charts"""
    T = m.T[m.F]; G = 64; g = (np.arange(G) + 0.5) / G; worst = 0; key = m.ID * 100003 + m.FC
    for k in np.unique(key):
        t = T[key == k]; cnt = np.zeros((G, G), int)
        for a, b, c in t:
            den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
            if abs(den) < 1e-9: continue
            x0, x1, y0, y1 = [int(v) for v in (max(0, np.floor(min(a[0], b[0], c[0]) * G - 0.5)), min(G, np.ceil(max(a[0], b[0], c[0]) * G + 0.5)), max(0, np.floor(min(a[1], b[1], c[1]) * G - 0.5)), min(G, np.ceil(max(a[1], b[1], c[1]) * G + 0.5)))]
            X, Y = np.meshgrid(g[x0:x1], g[y0:y1]); l0 = ((b[1] - c[1]) * (X - c[0]) + (c[0] - b[0]) * (Y - c[1])) / den; l1 = ((c[1] - a[1]) * (X - c[0]) + (a[0] - c[0]) * (Y - c[1])) / den; cnt[y0:y1, x0:x1] += (l0 > 1e-6) & (l1 > 1e-6) & (l0 + l1 < 1 - 1e-6)
        worst = max(worst, (cnt > 1).sum() / max(1, (cnt > 0).sum()))
    return worst


def holes(ms):
    """back-face pixels in the worst of 26 directions, as a share of the model's largest view"""
    import review
    P = np.concatenate([m.V[m.F] for m in ms]); fn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); lo, hi = P.min((0, 1)), P.max((0, 1)); c = (lo + hi) / 2; r = np.linalg.norm(hi - lo) * 1.02; R = []
    for x in (-1, 0, 1):
        for y in (-1, 0, 1):
            for z in (-1, 0, 1):
                if x == y == z == 0: continue
                d = np.array([x, y + 0.03, z + 0.02], float); d /= np.linalg.norm(d); fid, _, _ = review.draw(P, 700, 700, c + d * r * 2, c, ortho=r); h = fid >= 0; back = (fn[fid[h]] @ d) < -1e-9 * np.linalg.norm(fn[fid[h]], axis=1); R.append((int(back.sum()), int(h.sum()), (x, y, z)))
    b = max(R); return b[0] / max(q[1] for q in R), b[2]


def samples(ms, step):
    out = []
    for m in ms:
        A, U, V = m.V[m.F[:, 0]], m.V[m.F[:, 1]] - m.V[m.F[:, 0]], m.V[m.F[:, 2]] - m.V[m.F[:, 0]]; n = np.clip(np.ceil(np.maximum.reduce([np.linalg.norm(U, axis=1), np.linalg.norm(V, axis=1), np.linalg.norm(U - V, axis=1)]) / step).astype(int), 1, 400)
        for k in np.unique(n):
            s = n == k; i, j = np.meshgrid(np.arange(k + 1), np.arange(k + 1)); f = i + j <= k; a, b = i[f] / k, j[f] / k; out.append((A[s][:, None] + U[s][:, None] * a[None, :, None] + V[s][:, None] * b[None, :, None]).reshape(-1, 3))
    P = np.vstack(out); return P[np.unique(np.round(P / (step * 0.6)).astype(np.int64), axis=0, return_index=True)[1]]


def sweep(n):
    D = MODELS[n]['parts']; L = {p: core.lods(D[p])[0] for p in ('base', 'mount', 'guns', 'belt')}; st = 0.45; tz = D['guns']['pivot'][2]
    G = samples([L['guns'], L['belt']], st); hub = np.hypot(G[:, 0], G[:, 2]) < 6.6; hub &= np.abs(G[:, 1]) < 21; pin = (np.abs(G[:, 1]) < 1.1) & (np.hypot(G[:, 0], G[:, 2]) > 12) & (G[:, 2] < -2); G2 = G[~hub & ~pin]          # left out: the trunnion bearings, and the toothed arc, which meets its pinion
    S = samples([L['mount'], L['base']], st); T = cKDTree(S); worst = (9, None)
    for a in range(-5, 86, 5):
        W = G2 @ geo.rot('y', -a).T + [0, 0, tz]; d, i = T.query(W, distance_upper_bound=3.0); j = int(d.argmin())
        if d[j] < worst[0]: worst = (float(d[j]), 'at %d degrees near %s' % (a, np.round(W[j], 1)))
    say(worst[0] > 0.55, n, 'sweep', 'elevation -5..85: nearest approach %.2f u %s' % (worst[0], worst[1] or ''))
    M = samples([L['mount']], st); ring = (np.hypot(M[:, 0], M[:, 1]) < 22.2) & (M[:, 2] < 22.2); M = M[~ring & (M[:, 2] < 30)]; W = [M] + [G @ geo.rot('y', -a).T + [0, 0, tz] for a in (-5, 85)]; W = np.vstack(W); W = W[W[:, 2] < 30]; T = cKDTree(samples([L['base']], st)); worst = (9, None)
    for y in range(0, 360, 2):
        d, _ = T.query(W @ geo.rot('z', y).T, distance_upper_bound=3.0); j = int(d.argmin())
        if d[j] < worst[0]: worst = (float(d[j]), 'at yaw %d near %s' % (y, np.round((W @ geo.rot('z', y).T)[j], 1)))
    say(worst[0] > 0.55, n, 'sweep', 'traverse 360: nearest approach %.2f u %s' % (min(worst[0], 9), worst[1] or '(over 3 u everywhere)'))


def fight(m):
    """visible area (u2) of faces that lie in the plane of another piece's face, same way out, closer than 0.03 u"""
    P = m.V[m.F]; c = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); a = np.linalg.norm(c, axis=1); fn = c / np.maximum(a, 1e-12)[:, None]; big = np.flatnonzero(a > 0.05); st = 0.3; pts = []; own = []
    for f in big:
        k = min(60, max(1, int(np.ceil(np.sqrt(a[f]) / st)))); i, j = np.meshgrid(np.arange(k), np.arange(k)); g = i + j < k; u, v = (i[g] + 1 / 3) / k, (j[g] + 1 / 3) / k; pts.append(P[f, 0] + (P[f, 1] - P[f, 0]) * u[:, None] + (P[f, 2] - P[f, 0]) * v[:, None]); own.append(np.full(g.sum(), f))
    X, f = np.vstack(pts), np.concatenate(own); T = cKDTree(X); pr = T.query_pairs(st * 0.8, output_type='ndarray'); a_, b_ = f[pr[:, 0]], f[pr[:, 1]]; k = (m.ID[a_] != m.ID[b_]) & ((fn[a_] * fn[b_]).sum(1) > 0.9995) & (np.abs(((X[pr[:, 0]] - X[pr[:, 1]]) * fn[a_]).sum(1)) < 0.03)
    A0, B0, C0 = [P[b_[k], i] for i in range(3)]; q = X[pr[k][:, 0]]; ar = lambda u, v: (np.cross(u - q, v - q) * fn[b_[k]]).sum(1) / a[b_[k]]; ins = (ar(A0, B0) > 0.01) & (ar(B0, C0) > 0.01) & (ar(C0, A0) > 0.01); hit = np.unique(pr[k][ins][:, 0]); return len(hit) * st * st, (np.round(X[hit[0]], 1).tolist() if len(hit) else None)


def one(n):
    global BAD
    BAD = []; J = json.load(open(os.path.join(HERE, 'parts.json'))); D = MODELS[n]; budget(n); bounds(n, J)
    for p, q in D['parts'].items():
        L = core.lods(q); R = [mesh(n, p, l, m) for l, m in enumerate(L)]; say(all(r[0] == 0 and r[1] == 0 and r[2] == 0 and r[3] < 1e-6 for r in R), n + ' ' + p, 'mesh', 'degenerate / duplicate / normal against face, per LOD: %s' % [r[:3] for r in R])
        if p not in ('empty', 'racked'): w = uv_piece(L[0]); say(w < 0.02, n + ' ' + p, 'uv', 'texels claimed twice inside a piece: %.1f %%' % (w * 100))
        if q['pivot'] == (0, 0, 0) or p in ('guns', 'belt'):
            for l, m in enumerate(L[:3]): w = holes([m]); lim = HOLES * (1, 4, 16)[l]; say(w[0] < lim, n + ' ' + p, 'holes', 'LOD%d back faces seen: %.3f %% from %s' % (l, w[0] * 100, w[1]))
        a, w = fight(L[0]); say(a < (4 if p == 'wreck' else 0.6), n + ' ' + p, 'fight', '%.2f u2 of coplanar faces %s' % (a, 'near %s' % w if w else ''))
    for t, s in D['tex'].items():
        ps = [q for q in D['parts'].values() if q['tex'] == t and 'like' not in q]; m, _ = core.merged(ps); d, r = bake.pack(m.charts, s, 0.86); g = np.zeros((s, s), np.uint8); ok = True
        for x, y, w, h, _ in r: ok &= x >= 0 and y >= 0 and x + w <= s and y + h <= s and not g[y:y + h, x:x + w].any(); g[y:y + h, x:x + w] = 1
        say(bool(ok), n, 'uv', 'atlas %s: %d charts apart and inside, %.1f px/u, %.0f %% used' % (t, len(r), d, g.mean() * 100))
    if 'guns' in D['parts']: sweep(n)
    return BAD


def _run(n):
    import io, contextlib
    f = io.StringIO()
    with contextlib.redirect_stdout(f): b = one(n)
    return n, f.getvalue(), b


if __name__ == '__main__':
    import multiprocessing as mp
    t0 = time.time(); ns = [n for n in sys.argv[1:] if n in MODELS] or list(MODELS); bad = []
    with mp.get_context('spawn').Pool(min(4, os.cpu_count() or 1)) as p:
        for n, out, b in p.imap(_run, ns, chunksize=1): print(out, end='', flush=True); bad += b
    print('%s: %d failures, %.0f s' % ('FAILED' if bad else 'PASSED', len(bad), time.time() - t0)); sys.exit(bool(bad))
