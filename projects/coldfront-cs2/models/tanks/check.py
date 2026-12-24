"""Checks of the built tanks (reads <out>/<side>.pkl from build.py). Prints one line per check, FAIL lines last, exit code 1 when anything failed.

    python check.py                 both tanks, all checks, about a minute
    python check.py w --only move   one group: box, mesh, uv, move, faces, budget, open, jump, ghost, belt, shade, seat, marks, paint

box     shared box, ground, nothing solid under z 20 but the tracks, muzzle and bores on their pivots, hull collision pieces small and closed
mesh    degenerate, doubled and inside-out triangles, normals against the winding, broken numbers
uv      every chart is used, nothing outside its chart, two different surfaces on the same texels
move    turret all round, gun -8..+18, roof gun all round and -12..+60: does metal go through metal deeper than at rest (points inside a voxel solid)
faces   coplanar faces that flicker: same direction, overlapping, less than 0.12 u apart (fail) or less than 0.5 u (warning)
budget  triangles per part and LOD against build.BUDGET and MODEL_SPEC's totals
open    back faces the viewer can see from 60 directions (holes, flipped plates), on the GPU; tanks with CLOSED: at every LOD, damaged and burnt out too (fail)
jump    tanks with LOD_BLOCKS and textures: colour of the whole tank and of 24 px patches just before and after each LOD switch, on the GPU (WRECK_JUMP: the wreck too, and parts that hang in the air)
ghost   tanks with DMG_EDGE: nothing of the damaged state may show in the clean tank's colours (baked twice, on the GPU)
belt    links, pitch, wheels touching the belt, 8 phases that differ
shade   tanks with DMG_AO: no face of the damaged state that stands open to the outside may be black in its occlusion map
seat    tanks with LIMITS: how near the roof gun comes to the gunner's body (a column round points.mg_seat) within limits.mg_yaw; his hands on the grips do not count
marks   painted marks (decalkit.py): paint without metal under it, stretch, floating or sunk, one on another, numbers mirrored in the far LODs, triangles
paint   skins in the order parts.json tells the script, a further paint shares all maps but the colour, lightness of the paints on the hull (two sides alike at a distance would be a mistake)
Geometry only: nothing here was seen by CS2. AI-generated (Claude) for skink52.
"""
import argparse, importlib, os, sys
import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree
import tankkit as K
from tankkit import R
from shots import Tank
from build import OUT, BUDGET, TOTAL_MAX, counts, budget as share

LIM = dict(under=20.0, deep=0.8, open=0.0004, shut=0.0035, flick=4.0)          # u, u of penetration, share of all pixels, u2 of flickering area per spot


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
        m = ms[0]; used = np.zeros(len(m.charts), bool); used[np.unique(m.FC)] = True; used[np.unique(t.P[n + '_dmg'][0].FC) if n + '_dmg' in t.P else []] = True; tiny = np.array([c['w'] * c['h'] < 4 for c in m.charts])
        if getattr(T, 'PRUNE', False): tiny |= ~used          # build.py packs only drawn charts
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
    crossing(t, L, T)
    if hasattr(T, 'ROOF'):          # the voxels miss what sinks into a thin roof: the gun against the roof's plane (T.ROOF above the ring), all round
        h = min((p.min(), a, e) for a in range(0, 360, 15) for e in range(-12, 61, 6) for p in [(mp @ (R('z', a) @ R('y', -e)).T)[:, 2] + pm[2] - T.ROOF]); foot = (mp[:, 2] + pm[2] - T.ROOF).min()
        L.test(h[0] >= min(0.3, foot), 'roof gun above the roof, all round and -12 .. +60: lowest point %+.1f u at yaw %d, %+d' % h)


def crossing(t, L, T):
    """the bore of the roof gun must stay out of lids, masts and sights for every yaw and pitch it can have"""
    pm = t.piv['roof_mg'] - np.array(K.RING); m = t.P['turret'][0]; tg = np.array([m.idtag.get(i, '') for i in m.ID]); f = m.V[m.F]; A, e1, e2 = f[:, 0], f[:, 1] - f[:, 0], f[:, 2] - f[:, 0]; g = t.P['roof_mg'][0].V; mu = g[g[:, 0] > g[:, 0].max() - 0.5].mean(0); bad = []
    for y in range(0, 360, 5):
        for e in (-12, -6, 0, 10, 25, 40, 60):
            Q = R('z', y) @ R('y', -e); o = Q @ np.array([14.0, mu[1], mu[2]]) + pm; d = Q @ mu + pm - o; p = np.cross(d, e2); de = (e1 * p).sum(1); de = np.where(np.abs(de) < 1e-9, 1e-9, de); w = o - A; u = (w * p).sum(1) / de; q = np.cross(w, e1); v = (q @ d) / de; k = (q * e2).sum(1) / de
            h = (u >= 0) & (v >= 0) & (u + v <= 1) & (k >= 0) & (k <= 1)
            if h.any(): bad.append((y, e, tg[np.argmax(h)]))
    L.test(not bad, 'roof gun barrel clear of the turret at every yaw and pitch%s' % ('; %d poses cross it, first %s' % (len(bad), bad[:3]) if bad else ''), warn=not getattr(T, 'LOD_BLOCKS', False))


def jump(t, L, T):
    """does the tank change colour or lose big pieces when a LOD switches: same view, LOD n - 1 and n, blurred to 24 px patches of a 1080p screen"""
    if not t.maps or not getattr(T, 'LOD_BLOCKS', False): return L.ok('no jump test for this tank')
    import tankgl as G
    from shots import LOD_AT
    more = getattr(T, 'WRECK_JUMP', False)          # tank_x.WRECK_JUMP: the wreck's switches too, and per view what hangs in the air or leaves the outline in one piece
    for who, get, l in [('', t.items, l) for l in (1, 2, 3)] + [('wreck ', t.wreck, l) for l in (1, 2) if more and 'wreck' in t.P]:
        def low(x): m = {'track_l': 'gear', 'track_r': 'gear', 'track_l_belt': 'belt', 'track_r_belt': 'belt'}.get(x['name'], x['name']); q = [q_ for n_ in (m, 'wreck_' + m) if n_ in t.P for q_ in t.P[n_] if len(q_.F) == len(x['F']) and len(q_.V) == len(x['V'])][0]; z_ = np.full(int(q.ID.max()) + 1, 1e9); np.minimum.at(z_, q.ID, ((x['V'] @ x['R'].T + x['t'])[:, 2])[x['F']].min(1)); return z_[q.ID] < 4          # faces of the pieces that stand on the ground
        w = []; big = []; gone = []; loose = (0, 0, 0); spot = (0, 0, 0)          # colour is compared where both LODs have pixels, lost outline is counted apart
        for a, up in [(a, u) for u in ((0.12, 0.84) if getattr(T, 'LOOK_DOWN', False) else (0.12,)) for a in (35, 120, 215, 300)]:          # LOOK_DOWN: also from 40 degrees above, where the decks show
            q = np.radians(a); d = LOD_AT[l]; h_ = d if up < 0.5 else d * 0.77; e = (np.cos(q) * h_, np.sin(q) * h_, 64 + h_ * up); fov = 2 * np.degrees(np.arctan(np.tan(np.radians(37.5)) * 432 / 1920 * (1 if l < 2 else 0.5))); z = 432 * (1 if l < 2 else 1); v = lambda i: G.render(i, e, (10, 0, 52), z, z * 9 // 16, fov, ground=True).astype(float) / 255
            i = get(l - 1); j = get(l); c_ = lambda q: np.abs(v([dict(x, tex=None, tint=(1, 0, 1)) for x in q if not x.get('blend')]) - v([dict(x, tex=None, tint=(0, 1, 0)) for x in q if not x.get('blend')])).sum(2) > 0.2; m, m2 = c_(i), c_(j); gone.append((m ^ m2).sum() / max(m.sum(), 1)); pu = z / 2 / np.tan(np.radians(fov / 2)) / np.linalg.norm(np.array(e) - (10, 0, 52))
            if more:          # u2 of the outline: pieces cut off from the tank that were not before (within 1 u of it still counts as joined; what lies on the ground is no loose part), and the biggest patch that comes or goes, thin edges left out
                def cut(q, it): n = ndimage.label(ndimage.binary_dilation(q), np.ones((3, 3)))[0]; s = np.bincount(n.ravel()); s[0] = 0; s[s.argmax()] = 0; g = c_([dict(x, F=x['F'][low(x)]) for x in it if not x.get('blend') and low(x).any()]); s[np.unique(n[g])] = 0; return s.sum() / pu ** 2
                loose = max(loose, (cut(m2, j) - cut(m, i), a, up)); b_ = ndimage.binary_opening(m ^ m2, np.ones((3, 3))); spot = max(spot, (np.bincount(ndimage.label(b_)[0].ravel())[1:].max() / pu ** 2 if b_.any() else 0, a, up))
            m &= m2; A, B = v(i), v(j); w.append(abs(A[m].mean() / B[m].mean() - 1))
            s_ = 12.0 if l < 2 else 24.0; f = lambda x: ndimage.gaussian_filter(np.where(m, x.mean(2), 0.0), s_) / np.maximum(ndimage.gaussian_filter(m.astype(float), s_), 0.2); big.append(np.percentile((np.abs(f(A) - f(B)) / np.maximum(f(A), 0.08))[m], (90, 98)))
        L.test(max(w) < 0.06, who + 'LOD%d to LOD%d at %d u: the whole tank changes by %.1f %% at most' % (l - 1, l, LOD_AT[l], 100 * max(w))); big = np.max(big, 0); L.test(big[0] < 0.12, who + 'LOD%d to LOD%d: patches of 24 px change by %.0f %% (90 of 100)' % (l - 1, l, 100 * big[0])); L.test(big[1] < 0.20, who + 'LOD%d to LOD%d: the worst patches change by %.0f %% (98 of 100)' % (l - 1, l, 100 * big[1]), warn=True)
        L.test(max(gone) < 0.04, who + 'LOD%d to LOD%d: %.1f %% of the outline appears or goes' % (l - 1, l, 100 * max(gone)))
        if more: L.test(loose[0] < 8 * l, who + 'LOD%d to LOD%d: %.0f u2 of the outline newly hang in the air (from %d degrees, height %.2f)' % (l - 1, l, max(loose[0], 0), *loose[1:]), warn=not who); L.test(spot[0] < 60 * l, who + 'LOD%d to LOD%d: biggest single patch of outline that comes or goes %.0f u2 (from %d degrees, height %.2f)' % (l - 1, l, *spot), warn=True)
    G.free()


def ghost(t, L, T):
    """tanks with DMG_EDGE: the clean tank's colours baked twice at 1024, with the damaged state's pieces in the mesh and without them. They must be the same"""
    if not getattr(T, 'DMG_EDGE', False) or not t.maps: return L.ok('no ghost test for this tank')
    import build as BD, tankmat as M, bake as BK
    P = {n: v[:1] for n, v in t.P.items()}; piv = {**t.piv, 'gear': np.zeros(3)}; real = M.bake_atlas; res = []
    def twice(m, side, size, skins, occ, states=None, alone=(), rects=None, **kw):
        a = real(m, side, size, skins, occ, states=states, alone=alone, rects=rects, **kw); on = ~states[0]; q = m.copy(); q.F, q.FC, q.FP, q.ID, q.RW = m.F[on], m.FC[on], m.FP[on], m.ID[on], m.RW[on]
        b = real(q, side, size, skins, occ, alone=[(fm[on], tr, g) for fm, tr, g in alone if fm[on].any()], rects=rects, **kw); mk = BK.rasterise(q, M.atlas_uv(q, rects[1], size), size)[0] >= 0
        for s in skins: res.append(np.abs(a[s]['color'].astype(int) - b[s]['color']).max(2)[mk])
        return a
    ao = M.GL.ao; M.GL.ao = lambda P, *q: np.full(len(P), 0.8, np.float32)          # its rays are turned by the texel's number: noise between the two bakes
    M.bake_atlas = twice
    try:
        for n, names, occ in (('a', ('hull', 'gear'), lambda l, Q=P: BD.tri3(Q['hull'][0])), ('b', ('turret', 'barrel', 'roof_mg'), lambda l, Q=P: BD.tri3(Q['turret'][0], piv['turret']))): BD.bake_own(T, t.side, P, piv, names, 1024, ('camo', 'winter'), occ, (), T.BLOCK)
    finally: M.bake_atlas = real; M.GL.ao = ao
    for r, n in zip(res, ('a camo', 'a winter', 'b camo', 'b winter')): L.test((r > 3).mean() < 2e-4, 'atlas %s: %.3f %% of the clean texels change when the damaged pieces are left out, by %d of 255 at most' % (n, 100 * (r > 3).mean(), r.max()))


def faces(t, L, T):
    """flicker: a point of one triangle that lies inside another of the same direction at nearly the same height"""
    for n in ('hull', 'turret', 'barrel', 'roof_mg', 'gear', 'hull_dmg', 'turret_dmg', 'wreck'):
        if n not in t.P: continue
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
                for (a, b), v in list(w.items())[:4]); L.test(not w, '%s: %d pairs of pieces lie %.2f to %.2f u over each other%s' % (n, len(w), t0, t1, s), warn=not near or n.endswith('_dmg') or n == 'wreck')


def budget(t, L, T):
    c, tot = counts(t.P)
    for n, v in c.items(): b = share(T, n); over = [l for l in range(len(v)) if v[l] > b[l] * 1.0]; L.test(not over, '%s %s of %s' % (n, v, list(b)), warn=True)
    for l in range(4): L.test(tot[l] <= TOTAL_MAX[l], 'whole tank LOD%d: %d of %d' % (l, tot[l], TOTAL_MAX[l]))
    dm = [n for n in c if n.endswith('_dmg')]          # the damaged body group in place of the clean one
    if dm: w = [tot[l] + sum(c[n][l] - c[n[:-4]][l] for n in dm) for l in range(4)]; L.test(all(a <= b for a, b in zip(w, TOTAL_MAX)), 'damaged tank %s of %s' % (w, list(TOTAL_MAX)))


def open_(t, L, T):
    import tankgl as G
    i = [q for q in t.items(0, clay=True) if not q['name'].endswith('_belt')]; c, seen = G.backfaces(i, 60, 1400, 0.0)          # the belt's shells are open strips by design
    for it, k in zip(i, c):
        m = t.P['gear' if it['name'].startswith('track') else it['name']][0]; tg = {}
        for f in np.flatnonzero(k): n = m.idtag.get(int(m.ID[f])); tg[n] = tg.get(n, 0) + int(k[f])
        top = sorted(tg.items(), key=lambda q: -q[1])[:4]
        L.test(k.sum() < LIM['open'] * seen, '%s: back faces %.3f %% of the picture; %s' % (it['name'], 100 * k.sum() / seen, ', '.join('%s %d' % q for q in top)),
            warn=True)
    for nm, get, n in (('clean', lambda l: t.items(l, clay=True), 4), ('damaged', lambda l: t.items(l, clay=True, dmg=True), 4), ('wreck', lambda l: t.wreck(l, clay=True), 3)) if getattr(T, 'CLOSED', False) else ():
        if nm == 'damaged' and 'hull_dmg' not in t.P or nm == 'wreck' and 'wreck' not in t.P: continue
        q = [G.backfaces([x for x in get(l) if not x['name'].endswith('belt')], 60, 1400, 0.0) for l in range(n)]; w = [sum(int(k.sum()) for k in c) / seen for c, seen in q]
        L.test(max(w) < LIM['shut'], '%s: back faces LOD by LOD %s %% of the picture' % (nm, ' / '.join('%.2f' % (100 * x) for x in w)))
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


def shade(t, L, T):
    """baked occlusion of the damaged tank on every face that at least half of the views from outside show unhidden (a belly glimpsed between two wheels and undersides may be black)"""
    if not getattr(T, 'DMG_AO', False) or not t.maps: return L.ok('no shade test for this tank')
    import tankgl as G
    for n in ('hull', 'turret'):
        for l in range(len(t.P[n + '_dmg'])):
            it = [dict(q, F=q['F'][:, ::-1]) for q in t.items(l, clay=True, dmg=True)]; seen = dict(zip([q['name'] for q in it], G.backfaces(it, 60, 1400, 0.0)[0]))[n]          # turned round, so that the faces counted are those one sees
            m = t.P[n + '_dmg'][l]; at = 'a' if n == 'hull' else 'b'
            if 'camo_dmg' not in t.maps[at]: return L.ok('damaged skins were not baked')
            tx = t.maps[at]['camo_dmg']['ao']; z = tx.shape[0]; V = m.V[m.F]; b = np.array([(1, 1, 1), (4, 1, 1), (1, 4, 1), (1, 1, 4)], float); b /= b.sum(1, keepdims=True); ar = np.linalg.norm(np.cross(V[:, 1] - V[:, 0], V[:, 2] - V[:, 0]), axis=1) / 2
            u = np.clip((np.einsum('kj,fjc->fkc', b, t.UV[n + '_dmg'][l][m.F]) * z).astype(int), 0, z - 1); a = tx[u[..., 1], u[..., 0]].mean(1) / 255; n_ = np.cross(V[:, 1] - V[:, 0], V[:, 2] - V[:, 0]) / 2; i = np.arange(60) + 0.5; z_ = 1 - i / 30; h_ = np.sqrt(1 - z_ * z_); w_ = np.pi * (1 + 5 ** 0.5) * i; D = np.stack([h_ * np.cos(w_), h_ * np.sin(w_), z_], 1)[z_ > -0.05]
            free = np.maximum(n_ @ D.T, 0).sum(1); r_ = seen / np.maximum(free, 1e-6); big = ar > 1.0; r_ /= np.percentile(r_[big], 98); bad = (a < 0.10) & (r_ > 0.5) & (n_[:, 2] > -0.55 * ar); tg = [m.idtag.get(i, '') for i in m.ID[bad]]          # r_: how much of what a lone face would show is really in sight
            L.test(not bad.any(), '%s_dmg LOD%d: %d open faces are black in the occlusion map (%.1f u2)%s' % (n, l, bad.sum(), ar[bad].sum(), '; ' + ', '.join('%s %d' % (q, tg.count(q)) for q in sorted(set(tg))) if tg else ''))
    G.free()


def seat(t, L, T):
    if not hasattr(T, 'LIMITS') or 'mg_yaw' not in T.LIMITS: return L.ok('no limits for this tank')
    m = t.P['roof_mg'][0]; p = sample(m.V[m.F], 0.8)[0]; pm = t.piv['roof_mg']; s = np.array(T.POINTS['mg_seat'], float)[:2] - pm[:2]; a0, a1 = T.LIMITS['mg_yaw']; e0, e1 = T.LIMITS['mg_pitch']; w = (99.0, 0, 0)
    for y in range(int(a0), int(a1) + 1, 5):
        if abs(y) < 35: continue          # in front of him he holds it
        for e in np.linspace(e0, e1, 5): d = float(np.hypot(*((p @ (R('z', y) @ R('y', -e)).T)[:, :2] - s).T).min()); w = min(w, (d, y, float(e)))
    L.test(w[0] >= 7.0, "roof gun and gunner: %.1f u from the middle of his body at the nearest (yaw %d, %+d), limits %s" % (*w, T.LIMITS['mg_yaw']), warn=True)


def marks(t, L, T):
    if not getattr(t, 'marks', None): return L.ok('no marks on this tank')
    import build as BD, decalkit as DK
    bad = 0
    for k, x in DK.report(BD.load(t.side).MARKS, t.marks, t.P, t.piv):
        if k != 'ok': L.test(False, x, warn=k == 'warn'); bad += 1
        elif x.startswith(('overlays', 'worst')): L.ok(x)
    L.ok('%d marks looked at, %d remarks' % (len(BD.load(t.side).MARKS), bad))


def paint(t, L, T):
    import json, tankpaint as TP
    if not t.maps: return L.ok('no textures')
    sk = list(t.maps['a']); want = TP.skins(t.side)
    if set(sk) != set(want): return L.ok('trial build with %s only' % ', '.join(sk))
    f = os.path.join(t.out, 'parts.json'); f = f if os.path.exists(f) else os.path.join(K.HERE, 'parts.json'); q = json.load(open(f))[t.name]; ls = q['paints']; L.test(ls == TP.listing(t.side, want), 'parts.json lists %s' % ', '.join('%s %d/%d' % (p['id'], p['skins']['clean'], p['skins']['dmg']) for p in ls))
    for n in ('hull', 'turret', 'barrel', 'roof_mg'): L.test(tuple(q['parts'][n]['skins']) == want, '%s: %d skins in the paints\' order' % (n, len(q['parts'][n]['skins'])))
    top = max(p['tracks']['blur'] for p in ls); L.test(len(q['parts']['track_l']['skins']) == top + 1, 'tracks: %d skins, last blur %d' % (len(q['parts']['track_l']['skins']), top))
    import re
    for n in ('hull', 'turret'):          # the order the game sees: skin 0 is the bare model, the groups follow
        f = os.path.join(t.out, t.name, q['parts'][n]['model']); x = open(f).read(); g = re.findall(r'_class = "(?:Default)?MaterialGroup"\s*(?:name = "(\w+)")?', x); L.test(tuple(g[-len(want) + 1:]) == want[1:], '%s: material groups %s' % (n, ', '.join(q or '(default)' for q in g)))
    for a in [q for q in t.maps if want[0] in t.maps[q]]:
        for s in want:
            b = TP.base_of(t.side, s, want)
            if b: L.test(all(np.array_equal(t.maps[a][s][k], t.maps[a][b][k]) for k in ('normal', 'rough', 'metal', 'ao')), 'atlas %s: %s shares normal, roughness, metal, occlusion of %s' % (a, s, b))


CHECKS = dict(paint=paint, marks=marks, box=box, mesh=mesh, uv=uv, move=move, faces=faces, budget=budget, open=open_, jump=jump, ghost=ghost, belt=belt, shade=shade, seat=seat)
if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('side', nargs='?', choices=('w', 'e'))
    ap.add_argument('--only'); ap.add_argument('--out', default=OUT); a = ap.parse_args(); bad = 0
    for s in a.side or 'we':
        t = Tank(s, a.out); t.out = a.out; T = importlib.import_module('tank_' + s); L = Log(t.name); print(t.name)
        for n in (a.only.split(',') if a.only else CHECKS): print(' ' + n); CHECKS[n](t, L, T)
        print('%s: %d failed, %d warnings' % (t.name, len(L.bad), len(L.warn))); [print('  FAIL ' + x) for x in L.bad]; bad += len(L.bad)
    sys.exit(bool(bad))
