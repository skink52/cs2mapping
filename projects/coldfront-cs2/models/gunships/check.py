"""python check.py : tests cache/ (written by build.py) against the contract. Exit code 1 on any failure."""
import sys, os, json, pickle, collections
from concurrent.futures import ProcessPoolExecutor
import gs_air, numpy as np, geo, guns
from scipy.spatial import cKDTree
from build import CACHE, HERE, AIR, GUNNAME, PORT_ORDER, WR, GROUPS, EYE, hulls
BUDGET = dict(flying=(14000, 6000, 2500), wreck=(14000, 6000, 2000))


def load(s, w): return pickle.load(open(os.path.join(CACHE, '%s_%s.pkl' % (s, w)), 'rb'))
def tri(m): return m.V[m.F]
def nrm(T): n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); a = np.linalg.norm(n, axis=1); return n / np.maximum(a, 1e-12)[:, None], a / 2
def only(m, keep): q = geo.Mesh(); q.V, q.N, q.T, q.F, q.FC, q.G, q.I = m.V, m.N, m.T, m.F[keep], m.FC[keep], m.G[keep], m.I[keep]; q.charts = m.charts; return q


def backfaces(m, n=26, W=220):
    """share of the outside silhouette where the nearest face shows its back: holes, open edges and flipped faces all end up here"""
    T = tri(m); lo, hi = m.V.min(0), m.V.max(0); c = (lo + hi) / 2; R = np.linalg.norm(hi - lo) / 2; N, _ = nrm(T); g = (1 + 5 ** .5) / 2; bad = tot = 0; worst = (0, None); who = collections.Counter()
    for i in range(n):
        z = 1 - 2 * (i + .5) / n; a = 2 * np.pi * i / g; d = np.array([np.cos(a) * np.sqrt(1 - z * z), np.sin(a) * np.sqrt(1 - z * z), z]); F = geo.look_frame(d); P = (T - c) @ F; X, Y, Z = P[..., 1], P[..., 2], P[..., 0]; s = W / 2 / R; X = X * s + W / 2; Y = Y * s + W / 2; zb = np.full((W, W), -1e9); fb = np.full((W, W), -1); fc = N @ d
        x0, x1, y0, y1 = [f(q, 1) for f, q in ((np.min, X), (np.max, X), (np.min, Y), (np.max, Y))]; ar = (X[:, 1] - X[:, 0]) * (Y[:, 2] - Y[:, 0]) - (X[:, 2] - X[:, 0]) * (Y[:, 1] - Y[:, 0])
        for f in np.flatnonzero(np.abs(ar) > 1e-9):
            a_, b_, c_, e_ = int(np.ceil(x0[f] - .5)), int(np.floor(x1[f] - .5)), int(np.ceil(y0[f] - .5)), int(np.floor(y1[f] - .5))
            if b_ < a_ or e_ < c_: continue
            gx, gy = np.arange(a_, b_ + 1) + .5, (np.arange(c_, e_ + 1) + .5)[:, None]; l1 = ((gx - X[f, 0]) * (Y[f, 2] - Y[f, 0]) - (X[f, 2] - X[f, 0]) * (gy - Y[f, 0])) / ar[f]; l2 = ((X[f, 1] - X[f, 0]) * (gy - Y[f, 0]) - (gx - X[f, 0]) * (Y[f, 1] - Y[f, 0])) / ar[f]; ins = (l1 >= 0) & (l2 >= 0) & (l1 + l2 <= 1)
            if not ins.any(): continue
            zz = Z[f, 0] + l1 * (Z[f, 1] - Z[f, 0]) + l2 * (Z[f, 2] - Z[f, 0]); v = (slice(c_, e_ + 1), slice(a_, b_ + 1)); w = ins & (zz > zb[v] + 1e-6); zb[v] = np.where(w, zz, zb[v]); fb[v] = np.where(w, f if fc[f] < -.02 else -1, fb[v])
        h = zb > -1e8; bf = fb[(fb >= 0) & h]; b = len(bf)
        for q in np.unique(bf): who[(m.charts[m.FC[q]]['mat'], *T[q].mean(0).round(-1).astype(int).tolist())] += int((bf == q).sum())
        bad += b; tot += int(h.sum()); worst = max(worst, (b / max(h.sum(), 1), d.round(2).tolist()), key=lambda q: q[0])
    return bad / max(tot, 1), worst + (who.most_common(3),)


def coplanar(m, lim=.5, step=3.0):
    """area where two faces of different surfaces look the same way less than `lim` apart and both can be seen: they would flicker"""
    T = tri(m); N, A = nrm(T); r = np.random.RandomState(0); k = np.maximum(1, np.ceil(A / step ** 2)).astype(int); f = np.repeat(np.arange(len(T)), k); u = r.rand(len(f), 2); s = u.sum(1) > 1; u[s] = 1 - u[s]; P = T[f, 0] + u[:, :1] * (T[f, 1] - T[f, 0]) + u[:, 1:] * (T[f, 2] - T[f, 0]); C = T.mean(1); rad = np.linalg.norm(T - C[:, None], axis=2).max(1); out = 0.0; ex = []
    big = np.argsort(-A); tree = cKDTree(P)
    for g in np.flatnonzero(A > .5):
        q = np.array(tree.query_ball_point(C[g], rad[g] + lim)); q = q[(m.I[f[q]] != m.I[g])]
        if not len(q): continue
        q = q[(N[f[q]] @ N[g]) > .985]; h = (P[q] - C[g]) @ N[g]; q = q[(h < -1e-4) & (h > -lim)]                    # behind g, facing the same way: hidden unless g's plane is not above it
        if not len(q): continue
        a, b, c = T[g]; v0, v1, v2 = b - a, c - a, P[q] - a; d00, d01, d11, d20, d21 = v0 @ v0, v0 @ v1, v1 @ v1, v2 @ v0, v2 @ v1; de = d00 * d11 - d01 * d01; l1, l2 = (d11 * d20 - d01 * d21) / de, (d00 * d21 - d01 * d20) / de; ins = (l1 > .02) & (l2 > .02) & (l1 + l2 < .98); a_ = (A[f[q]] / k[f[q]])[ins].sum()
        if a_ > 0: out += a_; ex.append((round(float(a_), 1), m.charts[m.FC[g]]['mat'], C[g].round(0).tolist()))
    return out, sorted(ex, key=lambda e: -e[0])[:3]


def cuts(TA, TB):
    """number of edges of A that pass through triangles of B and the other way round"""
    def one(A, B):
        n = 0; lo, hi = B.min((0, 1)), B.max((0, 1)); A = A[((A.max(1) >= lo) & (A.min(1) <= hi)).all(1)]; v0 = B[:, 0]; e1, e2 = B[:, 1] - v0, B[:, 2] - v0
        for i in range(3):
            o, d = A[:, i], A[:, (i + 1) % 3] - A[:, i]
            for s in range(0, len(o), 400):
                O, D = o[s:s + 400, None], d[s:s + 400, None]; p = np.cross(D, e2[None]); det = (e1[None] * p).sum(-1); det = np.where(np.abs(det) < 1e-9, np.inf, det); t = O - v0[None]; u = (t * p).sum(-1) / det; q = np.cross(t, e1[None]); v = (D * q).sum(-1) / det; w = (e2[None] * q).sum(-1) / det; n += int(((u >= 0) & (v >= 0) & (u + v <= 1) & (w > 0) & (w < 1)).sum())
        return n
    return one(TA, TB) + one(TB, TA) if len(TA) and len(TB) else 0


def basic(m, uvs, tag):
    e = []; T = tri(m); N, A = nrm(T); vn = m.N[m.F].mean(1); fl = float(((N * vn).sum(1) < 0).mean())
    if (A < 1e-5).any(): e.append('%s: %d degenerate faces' % (tag, (A < 1e-5).sum()))
    q = np.sort(np.unique(np.round(m.V * 200), axis=0, return_inverse=True)[1].ravel()[m.F], 1); w = np.column_stack([q, N.round(2) @ [1, 7, 49]]); d = len(w) - len(np.unique(w.round(1), axis=0))
    if d: e.append('%s: %d duplicate faces' % (tag, d))
    if fl > 0: e.append('%s: %.2f %% of the faces against their vertex normals' % (tag, 100 * fl))
    if not np.isfinite(m.V).all() or not np.allclose(np.linalg.norm(m.N, axis=1), 1, atol=1e-3): e.append(tag + ': bad normals')
    if uvs.min() < 0 or uvs.max() > 1: e.append(tag + ': uv outside 0..1')
    return e


def overlap(r):
    """charts must not share texels: rectangles from the vertices' uv, per chart"""
    B = []; 
    for n, (l, _) in r['models'].items():
        m = l[0]; uv = r['uv'][n][0]
        for c in np.unique(m.FC):
            if m.charts[c].get('atlas'): continue
            q = uv[m.F[m.FC == c].ravel()] * r['size']; B.append((*q.min(0), *q.max(0)))
    B = np.array(B); n = 0
    for i in range(len(B)): o = (np.minimum(B[i, 2:], B[i + 1:, 2:]) - np.maximum(B[i, :2], B[i + 1:, :2])).min(1) if i + 1 < len(B) else np.zeros(1); n += int((o > .01).sum())
    return n


def flicker_and_holes(a):
    s, w, n = a; r = load(s, w); m = r['models'][n][0][0]; out = []
    for state, drop in ([('intact', ['stub_l', 'disc']), ('lost', ['wing_l', 'disc'])] if n == 'body' else [('blades', ['disc'])] if n == 'prop' else [('', [])]):
        q = only(m, ~np.isin(m.G, drop)); b, wv = backfaces(q); c, ex = coplanar(q); out.append((s, n, state, b, wv, c, ex))
    return out


def side(s):
    """bounds, pivots, budgets, movement"""
    A = AIR[s]; J = json.load(open(os.path.join(HERE, 'parts.json')))['cf_gunship_' + s]; e = []; R = {w: load(s, w) for w in ('body', 'parts', 'station', 'wreck')}
    for w, r in R.items():
        o = overlap(r)
        if o: e.append('%s %s: %d overlapping charts' % (s, w, o))
        for n, (l, _) in r['models'].items():
            for i, m in enumerate(l): e += basic(m, r['uv'][n][i], '%s %s LOD%d' % (s, n, i))
            h = [np.linalg.norm(m.V.max(0) - l[0].V.max(0)) + np.linalg.norm(m.V.min(0) - l[0].V.min(0)) for m in l]
            if w != 'station' and                                                    max(h) > dict(body=.05, parts=.12, wreck=.14)[w] * np.linalg.norm(np.ptp(l[0].V, axis=0)): e.append('%s %s: a LOD changes the outline by %.1f u' % (s, n, max(h)))
    b = R['body']['models']['body'][0][0]; keep = only(b, b.G != 'stub_l'); V = keep.V[np.unique(keep.F)]; sp = V[:, 1].max() - V[:, 1].min()
    if abs(sp - 955) > .5: e.append('%s: span %.1f instead of 955' % (s, sp))
    if abs(V[:, 1].max() + V[:, 1].min()) > .5: e.append(s + ': wings not centred')
    for g, k in (('flying', 'flying_triangles_lod'), ('wreck', 'wreck_triangles_lod')):
        for i, (q, lim) in enumerate(zip(J[k], BUDGET[g])):
            if q > lim: e.append('%s: %s LOD%d has %d triangles, budget %d' % (s, g, i, q, lim))
    TB = tri(only(b, b.G != 'stub_l')); C = TB.mean(1); p = R['parts']['models']['prop'][0][0]; pv = p.V[np.unique(p.F)]; rad = np.hypot(pv[:, 1], pv[:, 2]).max(); x0, x1 = pv[:, 0].min(), pv[:, 0].max(); PR = A.INFO['props']
    if abs(rad - A.PROP_R) > .8: e.append('%s: propeller radius %.2f' % (s, rad))
    bl = only(p, p.G == 'blades'); bv = bl.V[np.unique(bl.F)]
    for i, c in enumerate(PR):                                                      # the whole swept drum of the blades against the airframe
        q = TB.reshape(-1, 3) - c; hit = (q[:, 0] > bv[:, 0].min() - .5) & (q[:, 0] < bv[:, 0].max() + .5) & (np.hypot(q[:, 1], q[:, 2]) < rad + 1) & (np.hypot(q[:, 1], q[:, 2]) > np.hypot(bv[:, 1], bv[:, 2]).min() + 9)
        if hit.any(): e.append('%s: propeller %d touches the airframe' % (s, i))
        for c2 in PR[i + 1:]:
            if np.hypot(c[1] - c2[1], c[2] - c2[2]) < 2 * rad + 2: e.append(s + ': propeller circles overlap')
    n = 0
    for k in PORT_ORDER:                                                            # guns through their whole sweep against the hull and the propellers
        g = R['parts']['models'][GUNNAME[k]][0][0]; T = tri(g); piv = np.array(A.INFO['pivots'][k]); near = TB[np.linalg.norm(C - piv, axis=1) < 110]; mz = guns.gun(s, k)[1]
        if np.abs(g.V[:, 0].max() - mz[0]) > .2: e.append('%s %s: muzzle point off' % (s, k))
        for y in (-guns.SWEEP['yaw'], 0, guns.SWEEP['yaw']):
            for pt in (-guns.SWEEP['up'], 0, guns.SWEEP['down']):
                Rm = geo.rot('z', 90 + y) @ geo.rot('y', pt); c = cuts(T @ Rm.T + piv, near); n += 1; tip = Rm @ np.array(mz) + piv
                if c: e.append('%s %s: cuts the airframe %d times at yaw %d, pitch %d' % (s, k, c, y, pt))
                for q in PR:
                    if q[1] > 0 and abs(tip[0] - q[0]) < 12 and np.hypot(tip[1] - q[1], tip[2] - q[2]) < rad + 4: e.append('%s %s: muzzle reaches into a propeller' % (s, k))
    st = R['station']['models']['gunner_station'][0][0]; inw = ((nrm(tri(st))[0] * -tri(st).mean(1)).sum(1) > 0); mt = np.array([c['mat'] for c in st.charts])[st.FC]; big = np.isin(mt, ('quilt', 'deck'))
    if not inw[big].all(): e.append('%s station: %d large faces turned away from the eye' % (s, (~inw[big]).sum()))
    d = np.linalg.norm(tri(st).mean(1), axis=1).min()
    if d < 8: e.append('%s station: geometry %.1f u from the eye' % (s, d))
    fr = only(st, st.G != 'struts'); T = tri(fr); block = []                                   # the field of fire: nothing but posts and guns in the way
    for yw in range(-50, 51, 10):
        for pt in range(6, 77, 10):
            a, b_ = np.radians(pt), np.radians(yw); D = np.array([np.sin(b_) * np.cos(a), np.cos(b_) * np.cos(a), -np.sin(a)]); e1, e2 = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]; pp = np.cross(D, e2); de = (e1 * pp).sum(1); de = np.where(np.abs(de) < 1e-9, np.inf, de); u = (-T[:, 0] * pp).sum(1) / de; q = np.cross(-T[:, 0], e1); v = (q @ D) / de; w = (e2 * q).sum(1) / de
            if ((u >= 0) & (v >= 0) & (u + v <= 1) & (w > 0)).any(): block.append((yw, pt))
    mid = [b_ for b_ in block if abs(b_[0]) <= 30]
    if mid: e.append('%s station: view blocked at %s' % (s, mid))
    for w, ns in (('body', ['body']), ('wreck', WR)):
        for nm in ns:
            h = hulls(nm, R[w]); 
            if not h: e.append('%s %s: no hull' % (s, nm))
            m = R[w]['models'][nm][0][0]; U = np.array([m.V[np.unique(m.F)].min(0), m.V[np.unique(m.F)].max(0)]); H = np.vstack(h); lim = 12
            if np.abs(H.min(0) - U[0]).max() > 60 or np.abs(H.max(0) - U[1]).max() > 60: e.append('%s %s: hulls do not cover the model' % (s, nm))
    return s, e, n, block


def main():
    jobs = [(s, 'body', 'body') for s in 'we'] + [(s, 'parts', n) for s in 'we' for n in ('prop',) + tuple(GUNNAME.values())]; bad = []
    with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as ex:
        a = [ex.submit(flicker_and_holes, j) for j in jobs]; b = [ex.submit(side, s) for s in 'we']
        for q in b: s, e, n, block = q.result(); bad += e; print('%s: contract, budgets, normals, uv, %d gun positions: %d problems; guns in the field of view at (right, down) %s' % (s, n, len(e), block))
        for q in a:
            for s, n, st, bf, wv, c, exs in q.result():
                lim = .0006; print('%s %-7s %-7s back faces seen %.3f %% (worst view %.2f %% from %s; %s), coplanar %.1f u2 %s' % (s, n, st, 100 * bf, 100 * wv[0], wv[1], wv[2], c, exs if c > 0 else ''))
                if bf > lim: bad.append('%s %s %s: %.3f %% back faces seen from outside' % (s, n, st, 100 * bf))
                if c > (90 if n == 'body' else 6): bad.append('%s %s %s: %.1f u2 of near-coplanar faces' % (s, n, st, c))
    print('\n'.join(['FAIL ' + x for x in bad] or ['all checks passed'])); return 1 if bad else 0


if __name__ == '__main__': sys.exit(main())
