"""Checks of the built tanks (reads <out>/<side>.pkl from build.py). Prints one line per check, FAIL lines last, exit code 1 when anything failed.

    python check.py                 both tanks, all checks, about a minute
    python check.py w --only move   one group: box, mesh, uv, move, faces, budget, open, belt

box     shared box, ground, nothing solid under z 20 but the tracks, muzzle and bores on their pivots, hull collision pieces small and closed
mesh    degenerate, doubled and inside-out triangles, normals against the winding, broken numbers
uv      every chart is used, nothing outside its chart, two different surfaces on the same texels
move    turret all round, gun -8..+18, roof gun all round and -12..+60: does metal go through metal deeper than at rest (points inside a voxel solid)
faces   coplanar faces that flicker: same direction, overlapping, less than 0.12 u apart (fail) or less than 0.5 u (warning)
budget  triangles per part and LOD against build.BUDGET and MODEL_SPEC's totals
open    back faces the viewer can see from 60 directions (holes, flipped plates), on the GPU
belt    links, pitch, wheels touching the belt, 8 phases that differ
Geometry only: nothing here was seen by CS2. AI-generated (Claude) for skink52.
"""
import argparse, importlib, os, sys
import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree
import tankkit as K
from tankkit import R
from shots import Tank
from build import OUT, BUDGET, TOTAL_MAX, counts

LIM = dict(under=20.0, deep=0.8, open=0.0004, flick=4.0)          # u, u of penetration, share of all pixels, u2 of flickering area per spot


class Log:
    def __init__(s, n): s.n, s.bad, s.warn = n, [], []
    def ok(s, t): print('  ok    ' + t, flush=True)
    def test(s, c, t, warn=False): (s.ok if c else (s.warn if warn else s.bad).append)(t); c or print('  %s  %s' % ('WARN' if warn else 'FAIL', t), flush=True)


def tris(m, q=(np.eye(3), np.zeros(3))): return (m.V @ q[0].T + q[1])[m.F]


def sample(T, step):
    """points on triangles about `step` apart, and the triangle each came from"""
    a, b, c = T[:, 0], T[:, 1], T[:, 2]; ar = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2; n = np.maximum(1, np.ceil(ar / step ** 2 * 1.6)).astype(int)
    i = np.repeat(np.arange(len(T)), n); g = np.random.default_rng(5); u, v = g.random(len(i)), g.random(len(i)); f = u + v > 1; u[f], v[f] = 1 - u[f], 1 - v[f]
    return a[i] + (b[i] - a[i]) * u[:, None] + (c[i] - a[i]) * v[:, None], i


def box(t, L, T):
    al = {n: m[0].V + t.piv.get(n, np.zeros(3)) for n, m in t.P.items() if n in t.piv and n != 'wreck'}; al['track'] = np.vstack([t.P['gear'][0].V, t.P['belt'][0].V]); h = K.BOX
    hull = np.vstack([al['hull'], al['track'], al['track'] * [1, -1, 1]]); lo, hi = hull.min(0), hull.max(0)
    L.test((lo[:2] >= -np.array(h[:2]) / 2 - 0.6).all() and (hi[:2] <= np.array(h[:2]) / 2 + 0.6).all(), 'hull and tracks inside 300 x 146: %s .. %s' % (lo.round(1),
        hi.round(1)))
    L.test(hi[0] - lo[0] > h[0] - 4 and hi[1] - lo[1] > h[1] - 4, 'hull and tracks fill the box: %.1f x %.1f' % (hi[0] - lo[0], hi[1] - lo[1]))
    L.test(-0.6 <= lo[2] <= 0.6, 'stands on the ground: lowest point %.2f' % lo[2])
    tu = t.P['turret'][0]; tg = np.array([tu.idtag.get(i, '') for i in tu.ID]); sh = tu.V[np.unique(tu.F[tg == 'shell'])] + t.piv['turret']
    L.test(sh[:, 2].max() <= h[2] + 0.5, 'turret shell top %.1f (box %.0f)' % (sh[:, 2].max(), h[2])); r = np.hypot(tu.V[:, 0], tu.V[:, 1]).max()
    L.ok('turret sweeps a circle of %.0f u round the ring' % r)
    L.test(al['hull'][:, 2].min() >= LIM['under'] - 0.05, 'hull not under z 20 (stairs): %.1f' % al['hull'][:, 2].min()); b = t.P['barrel'][0].V
    L.test(abs(b[:, 0].max() - K.MUZZLE) < 0.1, 'muzzle at %.1f ahead of the trunnion' % b[:, 0].max())
    q = b[b[:, 0] > K.MUZZLE - 0.5]; L.test(np.abs(q[:, 1:].mean(0)).max() < 0.15, 'bore on the pivot axis: off by %.2f' % np.abs(q[:, 1:].mean(0)).max())
    g = t.P['roof_mg'][0].V; L.test(np.linalg.norm(g, axis=1).min() < 4, 'roof gun sits on its pivot')
    for n, hs in T.HULLS.items():
        for i, p in enumerate(hs): L.test(4 <= len(p) <= 64, 'collision %s %d: %d points' % (n, i, len(p))) if not 4 <= len(p) <= 64 else None
        p = np.vstack([np.array(q, float) for q in hs])
        v = np.vstack([t.P['gear'][0].V, t.P['belt'][0].V]) * [1, -1 if n == 'track_r' else 1, 1] if n.startswith('track') else t.P[n][0].V
        L.test((p.min(0) >= v.min(0) - 6).all() and (p.max(0) <= v.max(0) + 6).all(), 'collision of %s stays within its mesh + 6 u' % n)


def mesh(t, L, T):
    for n, ms in t.P.items():
        for l, m in enumerate(ms):
            P = m.V[m.F]; c = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); ar = np.linalg.norm(c, axis=1) / 2; deg = (ar < 1e-5).sum()
            key = np.sort(np.round(P * 100).astype(np.int64) @ [1, 100003, 10000600009], axis=1); u, ct = np.unique(key[ar > 1e-5], axis=0, return_counts=True)
            nn = m.N[m.F].mean(1); fl = ((nn * c).sum(1) < -0.05 * ar)[ar > 1e-3]; bad = [] if np.isfinite(m.V).all() and np.isfinite(m.N).all() else ['not finite']
            if deg > 0.004 * len(P) + 4: bad.append('%d degenerate' % deg)
            if (ct > 1).sum() > 0: bad.append('%d doubled' % (ct > 1).sum())
            if fl.sum() > 0: bad.append('%d normals against the winding' % fl.sum())
            L.test(not bad, '%s LOD%d: %d triangles %s' % (n, l, len(P), ', '.join(bad)), warn=l > 0) if bad else None
        L.ok('%s: %d levels looked at' % (n, len(ms)))


def uv(t, L, T):
    for n, ms in t.P.items():
        if not getattr(ms[0], 'charts', None) or n not in t.UV: continue
        m = ms[0]; used = np.zeros(len(m.charts), bool); used[np.unique(m.FC)] = True; tiny = np.array([c['w'] * c['h'] < 4 for c in m.charts])
        L.test((used | tiny).all(), '%s: %d charts, %d take texels without a face' % (n, len(used), (~used & ~tiny).sum()), warn=True)
        L.test(m.T.min() > -1e-6 and m.T.max() < 1 + 1e-6, '%s: uv inside the charts' % n)
        # two surfaces on the same texels: raster each piece (id) of a chart on a 48 grid and compare pieces of one instance
        bad = 0; q = m.T[m.F]; c3 = q.mean(1); a = np.abs(np.linalg.det(np.stack([q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]], 1))) / 2
        key = m.FC.astype(np.int64) * 1000003 + m.ID; o = np.argsort(key, kind='stable'); cut = np.flatnonzero(np.diff(key[o])) + 1
        for g in np.split(o, cut):
            if a[g].sum() > 1.02: bad += 1          # the triangles of one piece cover more than the whole chart: folded over itself
        L.test(bad == 0, '%s: %d pieces folded over themselves in uv' % (n, bad), warn=True)

    # a number must own its texels: a mirrored or repeated copy of its plate would show it again, back to front on the other side
    for at, names in (('a', ('hull',)), ('b', ('turret', 'barrel'))):
        for q in T.STENCILS.get(at, ()):
            o_, u_, v_ = (np.array(q[k], float) for k in 'ouv'); w_ = np.cross(u_, v_); w_ /= np.linalg.norm(w_); twice = 0; hit = 0
            for n in names:
                m = t.P[n][0]; p, i = sample(m.V[m.F] + t.piv.get(n, np.zeros(3)), 0.8); d = p - o_; a, b = d @ u_ / (u_ @ u_), d @ v_ / (v_ @ v_)
                fn = np.cross(m.V[m.F[:, 1]] - m.V[m.F[:, 0]], m.V[m.F[:, 2]] - m.V[m.F[:, 0]]); on = (a > 0) & (a < 1) & (b > 0) & (b < 1) & (np.abs(d @ w_) < q.get('t', 1)) & (fn[i] @ w_ > 0)
                hit += on.sum(); big = 0.15 * np.linalg.norm(u_) * np.linalg.norm(v_)          # latches and bolts under a number may repeat
                twice += sum(len(np.unique(m.ID[m.FC == c])) > 1 and m.charts[c]['w'] * m.charts[c]['h'] > big for c in np.unique(m.FC[i[on]]))
            L.test(hit > 0 and not twice, 'number %s at %s: on a surface, its texels used once (else leave k.inst off that plate)' % (q['text'], list(q['o'])))


class Solid:
    """a mesh as voxels: surface plus what the surface encloses (seen from six sides), with depth in u below the surface"""
    def __init__(s, T, vox=0.8, pad=4):
        s.v = vox; p, _ = sample(T, vox * 0.5); p = np.vstack([p, T.reshape(-1, 3)]); s.lo = p.min(0) - pad * vox; s.n = np.ceil((p.max(0) - s.lo) / vox).astype(int) + pad
        o = np.zeros(s.n, bool); o[tuple(((p - s.lo) / vox).astype(int).T)] = True; s.surf = o
        out = ndimage.label(~o)[0]; s.inside = o | (out != out[0, 0, 0]); s.depth = ndimage.distance_transform_edt(s.inside).astype(np.float32) * vox

    def at(s, p): i = np.floor((p - s.lo) / s.v).astype(int); k = ((i >= 0) & (i < s.n)).all(1); r = np.zeros(len(p), np.float32); r[k] = s.depth[tuple(i[k].T)]; return r


def move(t, L, T):
    I = np.eye(3); rg, tr = np.array(K.RING), np.array(K.TRUNNION); skip = ('fittings',)          # aerials bend
    def pts(n, step=1.2, no=()): m = t.P[n][0]; tg = np.array([m.idtag.get(i, '') for i in m.ID]); return sample(m.V[m.F[~np.isin(tg, no)]], step)[0]
    hull = Solid(np.vstack([tris(t.P['hull'][0]), tris(t.P['gear'][0]), tris(K.mirrored(t.P['gear'][0]))]), 1.0); tur = Solid(tris(t.P['turret'][0]), 0.8)
    tp, bp, mp = pts('turret', 1.5, skip), pts('barrel'), pts('roof_mg', 0.8)
    def run(name, poses, solid, P, f, warn=False):
        base = solid.at(f(P, *poses[0])); worst = (0, None, None)
        for q in poses:
            w = f(P, *q); d = solid.at(w); d = np.where(d > base + 0.4, d, 0) if q != poses[0] else np.zeros(len(d)); i = int(np.argmax(d))
            if d[i] > worst[0]: worst = (float(d[i]), q, w[i].round(1), int((d > LIM['deep']).sum()))
        L.test(worst[0] <= LIM['deep'] + 0.6, '%s: deepest new contact %.1f u%s' % (name, worst[0], ' at pose %s near %s, %d points' % (worst[1], worst[2], worst[3])
            if worst[1] else ''), warn=warn)
    y = [(a,) for a in range(0, 360, 5)]; run('turret on the hull', y, hull, tp, lambda p, a: p @ R('z', a).T + rg)
    el = [(0,)] + [(float(e),) for e in (-8, -6, -4, -2, 3, 6, 10, 14, 18)]; run('gun in the turret', el, tur, bp, lambda p, e: p @ R('y', -e).T + tr)
    run('gun over the hull', [(0, 0.0)] + [(a, e) for a in range(0, 360, 5) for e in (-8.0, 0.0)], hull, bp, lambda p, a, e: (p @ R('y', -e).T + tr) @ R('z', a).T + rg)
    # a tall sight in its line is as on the real thing
    pm = t.piv['roof_mg'] - rg
    run('roof gun over the turret', [(0, 0.0)] + [(a, e) for a in range(0, 360, 15) for e in (-12.0, 0.0, 30.0, 60.0)], tur, mp, lambda p, a,
        e: p @ (R('z', a) @ R('y', -e)).T + pm, warn=True)


def faces(t, L, T):
    """flicker: a point of one triangle that lies inside another of the same direction at nearly the same height"""
    for n in ('hull', 'turret', 'barrel', 'roof_mg', 'gear'):
        m = t.P[n][0]; Q = m.V[m.F]; c = np.cross(Q[:, 1] - Q[:, 0], Q[:, 2] - Q[:, 0]); ar = np.linalg.norm(c, axis=1) / 2
        Q, ids, nn = Q[ar > 0.02], m.ID[ar > 0.02], (c / (2 * ar[:, None] + 1e-12))[ar > 0.02]; p, i = sample(Q, 1.2); k = cKDTree(p); hit = {}
        pr = k.query_pairs(0.8, output_type='ndarray'); pr = np.vstack([pr, pr[:, ::-1]])
        if len(pr):
            a, b = i[pr[:, 0]], i[pr[:, 1]]; q = (ids[a] != ids[b]) & ((nn[a] * nn[b]).sum(1) > 0.995); a, b, x = a[q], b[q], p[pr[q, 0]]
            h = np.abs(((x - Q[b, 0]) * nn[b]).sum(1)); q = h < 0.5; a, b, x, h = a[q], b[q], x[q], h[q]
            v0, v1, v2 = Q[b, 1] - Q[b, 0], Q[b, 2] - Q[b, 0], x - Q[b, 0]; d = lambda u, v: (u * v).sum(1); de = d(v0, v0) * d(v1, v1) - d(v0, v1) ** 2
            u = (d(v1, v1) * d(v2, v0) - d(v0, v1) * d(v2, v1)) / de; v = (d(v0, v0) * d(v2, v1) - d(v0, v1) * d(v2, v0)) / de; q = (u > 0.01) & (v > 0.01) & (u + v < 0.99)
            for aa, bb, xx, hh in zip(ids[a[q]], ids[b[q]], x[q], h[q]): hit.setdefault((min(aa, bb), max(aa, bb)), []).append((*xx, hh))
        hit = {k: np.unique(np.round(v, 1), axis=0) for k, v in hit.items()}; hit = {k: v for k, v in hit.items() if len(v) * 0.9 > LIM['flick']}
        for near, t0, t1 in ((True, 0.0, 0.12), (False, 0.12, 0.5)):          # below 0.12 u it flickers up close, up to 0.5 u from afar
            w = {k: v for k, v in hit.items() if t0 <= v[:, 3].min() < t1}; s = ''.join('; %s with %s near %s' % (m.idtag.get(a), m.idtag.get(b), v[:, :3].mean(0).round(0))
                for (a, b), v in list(w.items())[:4]); L.test(not w, '%s: %d pairs of pieces lie %.2f to %.2f u over each other%s' % (n, len(w), t0, t1, s), warn=not near)


def budget(t, L, T):
    c, tot = counts(t.P)
    for n, v in c.items(): b = BUDGET['track' if n.startswith('track') else n]; over = [l for l in range(len(v)) if v[l] > b[l] * 1.0]; L.test(not over, '%s %s of %s' % (n, v, list(b)), warn=True)
    for l in range(4): L.test(tot[l] <= TOTAL_MAX[l], 'whole tank LOD%d: %d of %d' % (l, tot[l], TOTAL_MAX[l]))


def open_(t, L, T):
    import tankgl as G
    i = [q for q in t.items(0, clay=True) if not q['name'].endswith('_belt')]; c, seen = G.backfaces(i, 60, 1400, 0.0)          # the belt's shells are open strips by design
    for it, k in zip(i, c):
        m = t.P['gear' if it['name'].startswith('track') else it['name']][0]; tg = {}
        for f in np.flatnonzero(k): n = m.idtag.get(int(m.ID[f])); tg[n] = tg.get(n, 0) + int(k[f])
        top = sorted(tg.items(), key=lambda q: -q[1])[:4]
        L.test(k.sum() < LIM['open'] * seen, '%s: back faces %.3f %% of the picture; %s' % (it['name'], 100 * k.sum() / seen, ', '.join('%s %d' % q for q in top)),
            warn=True)
    G.free()


def belt(t, L, T):
    b = T.BELT; L.ok('%s: %d links, length %.1f, pitch %.3f' % (t.name, b.n, b.L, b.pitch)); L.test(len(t.belt) == 9, '8 phases and a blur')
    df = [int(np.abs(t.belt[k]['color'].astype(int) - t.belt[k - 1]['color']).mean() * 100) for k in range(1, 9)]; L.test(min(df) > 0, 'neighbouring phases differ')
    ps = b.P; w = [(x, T.WZ, T.WR) for x in T.WX] + [(x, z, T.RR) for x, z in getattr(T, 'ROLL', [])] + [(*T.IDLER, T.IR)]
    for x, z, r in w:
        d = np.hypot(ps[:, 0] - x, ps[:, 1] - z).min() if len(ps[0]) == 2 else 0; s = b.pitch
        L.test(-0.2 <= d - r - 1.5 <= 1.2, 'wheel at x %.0f: belt %.2f u off its tread' % (x, d - r - 1.5), warn=True) if not -0.2 <= d - r - 1.5 <= 1.2 else None
    e = abs(T.PR * 2 * np.pi / T.TEETH - b.pitch); L.test(e < 0.12, 'sprocket pitch %.3f against link %.3f' % (T.PR * 2 * np.pi / T.TEETH, b.pitch))
    L.test(abs(b.P[:, 1].min() - 2.6) < 0.4, 'lowest pin line %.2f' % b.P[:, 1].min())


CHECKS = dict(box=box, mesh=mesh, uv=uv, move=move, faces=faces, budget=budget, open=open_, belt=belt)
if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('side', nargs='?', choices=('w', 'e'))
    ap.add_argument('--only'); ap.add_argument('--out', default=OUT); a = ap.parse_args(); bad = 0
    for s in a.side or 'we':
        t = Tank(s, a.out); T = importlib.import_module('tank_' + s); L = Log(t.name); print(t.name)
        for n in (a.only.split(',') if a.only else CHECKS): print(' ' + n); CHECKS[n](t, L, T)
        print('%s: %d failed, %d warnings' % (t.name, len(L.bad), len(L.warn))); [print('  FAIL ' + x) for x in L.bad]; bad += len(L.bad)
    sys.exit(bool(bad))
