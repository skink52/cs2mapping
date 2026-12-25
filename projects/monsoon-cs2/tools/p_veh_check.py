"""Numbers check of the rebuilt vehicles against the old models: box, hulls, triangles per LOD, winding, faces lying on each other
(z-fighting), stray parts, texture density. usage: p_veh_check.py [prop ...]   (exit 1 when a hard rule fails)
--walls: instead, where the unchanged hulls stand in open air a player can reach (invisible walls, hull_fit.Field) and where drawn
surface lies outside every hull (shots pass), new model against old"""
import os, sys
import numpy as np
from concurrent.futures import ProcessPoolExecutor
LIM = dict(heli_hip=30000, heli_hip_gun=30600, c123_fuselage=27000)
ALL = ['heli_hip', 'heli_hip_gun', 'rotor_hip', 'rotor_huey', 'tailrotor_hip', 'tailrotor_huey', 'c123_fuselage', 'c123_wing', 'm113_hulk', 'truck_wreck', 'pbr_wreck', 'wreck_huey', 'wreck_hip', 'c123_engine']


def zfight(m, step=2.2, gap=.06):
    """area of same-facing coplanar faces of different charts drawn on top of each other, and where"""
    from scipy.spatial import cKDTree
    import hull_fit
    T = m.V[m.F]; n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); A = np.linalg.norm(n, axis=1); n = n / np.maximum(A, 1e-12)[:, None]; k = np.clip(np.ceil(A / 2 / step ** 2 * 1.5).astype(int), 1, 400); rng = np.random.RandomState(0); fi = np.repeat(np.arange(len(T)), k); u, v = rng.rand(2, len(fi)); s = u + v > 1; u[s], v[s] = 1 - u[s], 1 - v[s]
    P = T[fi, 0] + (T[fi, 1] - T[fi, 0]) * u[:, None] + (T[fi, 2] - T[fi, 0]) * v[:, None]; w = A[fi] / 2 / k[fi]; tr = cKDTree(P); d, j = tr.query(P, k=10, distance_upper_bound=step * 2.5); bad = np.zeros(len(P), bool)
    for c in range(1, 10):
        ok = np.isfinite(d[:, c]); a = np.nonzero(ok)[0]; f, g = fi[a], fi[j[a, c]]; q = (m.FC[f] != m.FC[g]) & (np.einsum('ij,ij->i', n[f], n[g]) > .999); a, g = a[q], g[q]; r = P[a] - T[g, 0]; h = np.abs(np.einsum('ij,ij->i', r, n[g])) < gap; a, g, r = a[h], g[h], r[h]
        e1, e2 = T[g, 1] - T[g, 0], T[g, 2] - T[g, 0]; d11, d12, d22 = (np.einsum('ij,ij->i', x, y) for x, y in ((e1, e1), (e1, e2), (e2, e2))); r1, r2 = np.einsum('ij,ij->i', r, e1), np.einsum('ij,ij->i', r, e2); D = np.maximum(d11 * d22 - d12 ** 2, 1e-12); b1, b2 = (d22 * r1 - d12 * r2) / D, (d11 * r2 - d12 * r1) / D; bad[a[(b1 > .02) & (b2 > .02) & (b1 + b2 < .98)]] = True
    pairs = {}
    for i in np.nonzero(bad)[0]: key = (m.charts[m.FC[fi[i]]]['mat'], tuple(int(x) for x in np.round(P[i] / 20) * 20)); pairs[key] = pairs.get(key, 0) + w[i]
    return float(w[bad].sum()), sorted(pairs.items(), key=lambda t: -t[1])[:6]


def floating(m):
    """connected parts (within 0.9 u of each other) that touch nothing else: triangles, centre"""
    from scipy.spatial import cKDTree
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    import hull_fit
    T = m.V[m.F]; k = np.clip(np.ceil(np.sqrt(np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1)) / 1.0).astype(int), 2, 60); P, I = [], []
    for q in np.unique(k):
        s = np.nonzero(k == q)[0]; g = np.linspace(0, 1, q + 1); a, b = np.meshgrid(g, g); o = a + b <= 1.0001; a, b = a[o], b[o]; t = T[s]; P.append((t[:, None, 0] + (t[:, 1] - t[:, 0])[:, None] * a[None, :, None] + (t[:, 2] - t[:, 0])[:, None] * b[None, :, None]).reshape(-1, 3)); I.append(np.repeat(s, len(a)))
    P, I = np.concatenate(P), np.concatenate(I); pr = cKDTree(P).query_pairs(1.1, output_type='ndarray'); g = coo_matrix((np.ones(len(pr)), (I[pr[:, 0]], I[pr[:, 1]])), shape=(len(T),) * 2); n, lab = connected_components(g, False); c = np.bincount(lab); big = c.argmax(); return [(int(c[i]), T[lab == i].reshape(-1, 3).mean(0).round(0).tolist()) for i in range(n) if i != big]


def walls(n, cell=40):
    import p_veh_view as V, p_veh_lib, hull_fit as H
    out = []; hul = None
    for old in (False, True):
        s = V.get_spec(n, old); m = s['lods'][0]; hul = hul if hul is not None else [np.asarray(h, float) for h in s['hulls']]; T = m.V[m.F][~np.isin(m.FC, [i for i, c in enumerate(m.charts) if c['mat'] in ('leaf', 'stem')])]
        F = H.Field(T, 0.0); Q = H.sample_tris(T, 3.0); Q = Q[Q[:, 2] >= 1]; cov = np.zeros(len(Q), bool); P, D, I = [np.zeros((0, 3))], [np.zeros(0)], [np.zeros(0, int)]
        for i, h in enumerate(hul):
            e = H.hull_eq(h)
            if e is None: continue
            p, d = F.pts_in_box(e[0].min(0), e[0].max(0)); k = H.inside(e[1], p, margin=.5) if len(p) else np.zeros(0, bool); P.append(p[k]); D.append(d[k]); I.append(np.full(k.sum(), i)); cov |= H.inside(e[1], Q, margin=-2.)
        P, D, I = np.concatenate(P), np.concatenate(D), np.concatenate(I); out.append('  %s: air inside hulls %d u3, up to %.1f u from anything drawn; drawn surface outside every hull %.1f %%' % ('old' if old else 'new', len(P) * F.vox ** 3, D.max() if len(D) else 0, 100 * (~cov).mean()))
        if old: break
        g = {}
        for k, d, i in zip(map(tuple, (np.round(P / cell) * cell).astype(int).tolist()), D, I): a = g.setdefault(k, [0, 0., set()]); a[0] += 1; a[1] = max(a[1], d); a[2].add(int(i))
        for k, a in sorted(g.items(), key=lambda t: -t[1][0] * t[1][1])[:14]: out.append('    air near %s: %d u3, %.1f u, hulls %s' % (k, a[0] * F.vox ** 3, a[1], ['%d %s..%s' % (i, hul[i].min(0).round().astype(int).tolist(), hul[i].max(0).round().astype(int).tolist()) for i in sorted(a[2])[:4]]))
        u, c = np.unique((np.round(Q[~cov] / 50) * 50).astype(int), axis=0, return_counts=True); o = np.argsort(-c)[:10]; out.append('    outside near ' + ', '.join('%s: %d u2' % (u[i].tolist(), c[i] * 9) for i in o))
    return n, out, []


def run(n):
    import p_veh_view as V, p_veh_lib, mv_mesh_audit
    out, bad = [], []
    try: s = V.get_spec(n)
    except ModuleNotFoundError as e: return n, ['  not there yet: %s' % e], []
    ms = s['lods']; t = [len(m.F) for m in ms]; lo, hi = ms[0].bounds(); hul = s['hulls']; p_veh_lib.OLD = True; o = V.get_spec(n, True); m0 = o['lods'][0]; a, b = m0.bounds(); d = np.r_[lo - a, hi - b].round(1)
    out.append('  tris %s  box %s .. %s  off the old box by %s' % (t, lo.round(1).tolist(), hi.round(1).tolist(), d.tolist()))
    if np.abs(d).max() > 1.6: bad.append('box off by %.1f' % np.abs(d).max())
    if t[0] > LIM.get(n, 25000): bad.append('LOD0 over budget')
    if len(t) != 4 or t[-1] >= 1000 or any(y > .75 * x for x, y in zip(t, t[1:])): bad.append('LOD ladder %s' % t)
    for i, m in enumerate(ms):
        T = np.concatenate([m.V[m.F], m.N[m.F]], -1); r = mv_mesh_audit.audit_tris(T, far=i > 1)
        if r['bad']: bad.append('LOD%d: %s' % (i, '; '.join(r['bad'])))
    if isinstance(o['hulls'], list) and not (len(hul) == len(o['hulls']) and all(np.shape(x) == np.shape(y) and np.allclose(x, y, atol=.11) for x, y in zip(hul, o['hulls']))): bad.append('hulls differ')
    z, w = zfight(ms[0]); out.append('  faces on each other: %.0f u2 %s' % (z, ['%s near %s: %.0f' % (k[0], k[1], v) for k, v in w if v > 3]))
    f = floating(ms[0]); out.append('  parts touching nothing: %d %s' % (len(f), sorted(f, reverse=True)[:10]))
    ch = {}
    for c in ms[0].charts: ch[c.get('atlas', 'main')] = ch.get(c.get('atlas', 'main'), 0) + c['w'] * c['h']
    out.append('  charts %d; units2 per atlas %s' % (len(ms[0].charts), {k: int(v) for k, v in ch.items()})); return n, out, bad


if __name__ == '__main__':
    f = walls if '--walls' in sys.argv else run; names = [a for a in sys.argv[1:] if a[0] != '-'] or ALL; rc = 0
    with ProcessPoolExecutor(3) as ex:
        for n, out, bad in ex.map(f, names): print('%s %s' % ('BAD' if bad else 'ok ', n)); print('\n'.join(out)); [print('  !! ' + b) for b in bad]; rc |= bool(bad)
    sys.exit(rc)
