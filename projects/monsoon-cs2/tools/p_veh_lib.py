"""Geometry kit for the rebuilt aircraft, wrecks and vehicles (p_veh_hip / _rotor / _c123 / _land / _boat / _huey.py).

ONE SWITCH: MV_OLD_VEHICLES=1 in the environment (or OLD = True below) and p_heli.py / p_wreck.py build the models of before
22 Dec 2026 again, with nothing else to change.

Everything is a Kit of parametric grids. A grid is made once at LOD0 detail; the lower LODs drop its rows and columns by measured
deviation, so every LOD keeps LOD0's UVs, charts and textures, and no decimator is needed. Mirrored halves and repeated parts share
their texels (a 2048 atlas then carries a 20-m airframe). Lines, rivets and hatches are fields in part space for p_veh_mat.py.
Only numpy / scipy / PIL. Units: Hammer units, +x nose, +y left, +z up.
"""
import os
import numpy as np
import geo

OLD = False or os.environ.get('MV_OLD_VEHICLES', '') not in ('', '0')


def v3(*a): return np.array(a, float)
def lerp(a, b, t): return a + (b - a) * t


def sstep(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def curve(keys, x):
    """smooth monotone (PCHIP) interpolation of [(x, a, b, ...)] at x -> (len(x), k)"""
    from scipy.interpolate import PchipInterpolator
    K = np.array(sorted(keys), float)
    return PchipInterpolator(K[:, 0], K[:, 1:], axis=0)(np.clip(x, K[0, 0], K[-1, 0]))


def airfoil(m=8, t=.12):
    """closed loop (2m+1, 2): x 0 (leading edge) .. 1, thickness +-; starts and ends at the trailing edge"""
    u = (1 - np.cos(np.linspace(0, np.pi, m + 1))) / 2; y = 5 * t * (.2969 * np.sqrt(u) - .126 * u - .3516 * u ** 2 + .2843 * u ** 3 - .1036 * u ** 4); return np.concatenate([np.stack([u, y], 1)[::-1], np.stack([u, -y], 1)[1:]])


def _dp(P, tol, hard=(), closed=False):
    """Douglas-Peucker on a bundle of polylines P (n, m, 3): kept indices along axis 0"""
    n = len(P); keep = {0, n - 1} | {int(h) for h in hard if 0 <= h < n}
    if closed and n > 3: keep |= {(n - 1) // 3, 2 * (n - 1) // 3}
    st = sorted(keep); stack = list(zip(st[:-1], st[1:]))
    while stack:
        a, b = stack.pop()
        if b - a < 2: continue
        A, B = P[a], P[b]; AB = B - A
        t = np.clip(np.einsum('kij,ij->ki', P[a + 1:b] - A, AB) / np.maximum(np.einsum('ij,ij->i', AB, AB), 1e-12), 0, 1)
        d = np.linalg.norm(P[a + 1:b] - (A + t[..., None] * AB), axis=2).max(1)
        k = int(d.argmax())
        if d[k] > tol: keep.add(a + 1 + k); stack += [(a, a + 1 + k), (a + 1 + k, b)]
    return np.array(sorted(keep))


class Kit:
    def __init__(self): self.items = []; self.charts = []; self.parts = []; self._sg = 0

    # ---- registry
    def part(self, **kw): self.parts.append(geo.frame(**kw)); return len(self.parts) - 1
    def sg(self): self._sg += 1; return self._sg

    def chart(self, w, h, mat, atlas=None, dens=1.0, **kw):
        c = dict(w=max(float(w), .05) * dens, h=max(float(h), .05) * dens, mat=mat, k=dens, rot=h > w, **kw)
        if c['rot']: c['w'], c['h'] = c['h'], c['w']
        if atlas: c['atlas'] = atlas
        self.charts.append(c); return len(self.charts) - 1

    # ---- the grid
    def grid(self, P, mat, part, T=None, chart=None, mask=None, mask_low=None, fill_lod=2, sg=None, crease=38, lod=3, minlod=0, mirror=False,
             out=None, flip=False, atlas=None, dens=1.0, hard_i=(), hard_j=(), wh=None, join=True, **ck):
        """P (nu+1, nv+1, 3). out: a direction, ('c', point) or ('a', p0, p1): faces turn away from it; else du x dv (flip reverses).
        mask (nu, nv): False = no face; from fill_lod on mask_low is used (default: no holes). lod: last LOD that draws it."""
        P = np.asarray(P, float); nu, nv = P.shape[0] - 1, P.shape[1] - 1
        def arc(l): s = np.concatenate([[0.], np.cumsum(l)]); return (s / s[-1] if s[-1] > 1e-9 else np.linspace(0, 1, len(s))), s[-1]
        su, w = arc(np.linalg.norm(np.diff(P, axis=0), axis=2).mean(1)); sv, h = arc(np.linalg.norm(np.diff(P, axis=1), axis=2).mean(0))
        if T is None: T = np.stack(np.meshgrid(su, sv, indexing='ij'), -1)
        if chart is None: chart = self.chart(*(wh or (w, h)), mat, atlas, dens, **ck)
        if out is not None:
            N = np.cross(P[1:, :-1] - P[:-1, :-1], P[:-1, 1:] - P[:-1, :-1]) + np.cross(P[:-1, 1:] - P[1:, 1:], P[1:, :-1] - P[1:, 1:])
            C = (P[1:, 1:] + P[:-1, :-1] + P[1:, :-1] + P[:-1, 1:]) / 4
            if isinstance(out, tuple) and isinstance(out[0], str) and out[0] == 'c': D = C - np.asarray(out[1], float)
            elif isinstance(out, tuple) and isinstance(out[0], str):
                a, b = np.asarray(out[1], float), np.asarray(out[2], float); ax = (b - a) / np.linalg.norm(b - a)
                D = C - a; D = D - (D @ ax)[..., None] * ax
            else: D = np.broadcast_to(np.asarray(out, float), C.shape)
            flip = (N * D).sum() < 0
        it = dict(P=P, T=T, chart=chart, part=part, flip=bool(flip), mask=None if mask is None else np.asarray(mask, bool), mask_low=mask_low, fill=fill_lod,
                  sg=sg or self.sg(), crease=crease, lod=lod, minlod=minlod, mirror=mirror, hard_i=hard_i, hard_j=hard_j, join=join)
        self.items.append(it); return it

    def raw(self, V, F, uv, mat, part, wh, lod=3, minlod=0, mirror=False, atlas=None, dens=1.0, sg=None, crease=38, out=None, chart=None):
        """loose triangles with uv in 0..1 over a chart of wh units"""
        V = np.asarray(V, float); F = np.asarray(F, np.int64)
        if out is not None and (np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]) @ np.asarray(out, float)).sum() < 0: F = F[:, ::-1]
        if chart is None: chart = self.chart(*wh, mat, atlas, dens)
        self.items.append(dict(V=V, F=F, T=np.asarray(uv, float), chart=chart, part=part, sg=sg or self.sg(), crease=crease, lod=lod, minlod=minlod, mirror=mirror, join=False))

    def mark(self): return len(self.items)

    def inst(self, mark, xforms, keep=False):
        """repeat items[mark:] under [(R, t)] sharing charts; the originals go unless keep"""
        src = self.items[mark:]
        if not keep: del self.items[mark:]
        for R, t in xforms:
            R = np.eye(3) if R is None else np.asarray(R, float); t = np.asarray(t, float); neg = np.linalg.det(R) < 0; mp = {}
            for it in src:
                n = dict(it); key = 'P' if 'P' in it else 'V'; n[key] = it[key] @ R.T + t
                n['sg'] = mp.setdefault(it['sg'], self.sg())
                if neg:
                    if key == 'P': n['flip'] = not it['flip']
                    else: n['F'] = it['F'][:, ::-1]
                self.items.append(n)

    def xform(self, mark, R=None, t=(0, 0, 0)): self.inst(mark, [(R, t)])

    def deform(self, fn, mark=0, sel=None):
        for it in self.items[mark:]:
            if sel and not sel(it): continue
            k = 'P' if 'P' in it else 'V'; s = it[k].shape; it[k] = np.asarray(fn(it[k].reshape(-1, 3).copy())).reshape(s)

    # ---- primitives
    def tube(self, pts, r, mat, part, sides=10, caps=True, **kw):
        pts = np.asarray(pts, float); r = np.broadcast_to(np.asarray(r, float), (len(pts),))
        if len(pts) == 2: _, Nn, Bn = geo.path_frames(np.stack([pts[0], pts.mean(0), pts[1]])); Nn, Bn = Nn[[0, 2]], Bn[[0, 2]]
        else: _, Nn, Bn = geo.path_frames(pts)
        th = np.linspace(0, 2 * np.pi, sides + 1)
        P = pts[None] + (np.cos(th)[:, None, None] * Nn[None] + np.sin(th)[:, None, None] * Bn[None]) * r[None, :, None]
        P[-1] = P[0]; sg = kw.pop('sg', None) or self.sg(); kw.setdefault('crease', 50)
        ctr = pts.copy()
        D = P - ctr[None]; N = np.cross(P[1, 1] - P[0, 0], P[0, 1] - P[0, 0])
        a = P[1, 0] - P[0, 0] if r[0] > r[-1] * .5 else P[1, -1] - P[0, -1]; j = 0 if r[0] > r[-1] * .5 else len(pts) - 1
        axd = (pts[1] - pts[0]) if j == 0 else (pts[-1] - pts[-2])
        it = self.grid(P, mat, part, flip=np.dot(np.cross(a, axd), D[0, j]) < 0, sg=sg, **kw)
        if caps:
            for j, s in ((0, -1), (len(pts) - 1, 1)):
                if r[j] > .02: self.fan(P[:, j], pts[j], mat, part, out=(pts[1] - pts[0]) * -1 if j == 0 else pts[-1] - pts[-2], sg=sg, **{k: v for k, v in kw.items() if k in ('lod', 'mirror', 'atlas', 'dens', 'crease', 'minlod')})
        return it

    def fan(self, ring, c, mat, part, out, rings=1, bulge=0.0, wh=None, **kw):
        """disc: closed ring (n+1, 3) to its centre; UVs planar"""
        ring = np.asarray(ring, float); c = np.asarray(c, float); o = np.asarray(out, float); o = o / np.linalg.norm(o)
        a = ring[0] - c; a -= o * (a @ o); a /= np.linalg.norm(a) + 1e-9; b = np.cross(o, a)
        ts = np.linspace(1, 0, rings + 1); P = c + (ring - c)[:, None] * ts[None, :, None] + o * bulge * (1 - ts[None, :, None] ** 2)
        L = P - c; x, y = L @ a, L @ b; x0, x1, y0, y1 = x.min(), x.max(), y.min(), y.max()
        T = np.stack([(x - x0) / max(x1 - x0, 1e-6), (y - y0) / max(y1 - y0, 1e-6)], -1)
        return self.grid(P, mat, part, T=T, wh=(x1 - x0, y1 - y0), out=o, **kw)

    def lathe(self, prof, mat, part, p0=(0, 0, 0), axis=(1, 0, 0), sides=20, arc=(0, 360), **kw):
        """revolve [(r, s)] round axis through p0; the outside is to the profile's right when s grows"""
        prof = np.asarray(prof, float); ax = np.asarray(axis, float); ax /= np.linalg.norm(ax); R = geo.look_frame(ax)
        th = np.radians(np.linspace(arc[0], arc[1], sides + 1))
        d = np.cos(th)[:, None] * R[:, 1] + np.sin(th)[:, None] * R[:, 2]
        P = np.asarray(p0, float) + prof[None, :, 1:2] * ax + d[:, None] * prof[None, :, 0:1]
        if arc[1] - arc[0] == 360: P[-1] = P[0]
        kw.setdefault('wh', (np.radians(arc[1] - arc[0]) * prof[:, 0].max(), np.linalg.norm(np.diff(prof, axis=0), axis=1).sum()))
        return self.grid(P, mat, part, **kw)

    def box(self, lo, hi, mat, part, R=None, t=(0, 0, 0), bev=0.0, skip='', taper=None, **kw):
        """box (bevelled when bev > 0); skip: faces left out, e.g. '-z+x'. Charts per face"""
        lo, hi = np.minimum(lo, hi).astype(float), np.maximum(lo, hi).astype(float)
        R = np.eye(3) if R is None else np.asarray(R, float); t = np.asarray(t, float); sg = self.sg(); b = min(bev, *((hi - lo) * .45))
        c = (lo + hi) / 2; h = (hi - lo) / 2; kw.setdefault('crease', 60 if b else 30); tp = (lambda Q: taper(Q + c) - c) if taper is not None else (lambda Q: Q); ch = {}
        put = lambda Q: (tp(np.asarray(Q, float)) + c) @ R.T + t
        for ax in range(3):
            for s in (-1, 1):
                if ('%s%s' % ('+' if s > 0 else '-', 'xyz'[ax])) in skip: continue
                u, v = [(1, 2), (0, 2), (0, 1)][ax]; wh = (2 * h[u], 2 * h[v]); fu, fv = b / max(wh[0], 1e-6), b / max(wh[1], 1e-6)
                Q = np.zeros((2, 2, 3)); Q[..., ax] = s * h[ax]; Q[..., u] = np.array([-1, 1])[:, None] * (h[u] - b); Q[..., v] = np.array([-1, 1])[None] * (h[v] - b); n = np.zeros(3); n[ax] = s
                T = np.stack(np.meshgrid([fu, 1 - fu], [fv, 1 - fv], indexing='ij'), -1)
                ch[ax, s] = self.grid(put(Q), mat, part, T=T, wh=wh, out=R @ n, sg=sg, **kw)['chart']
        if b:                                                   # 12 chamfers and 8 corners, on the charts of the faces beside them
            ck = {k: v for k, v in kw.items() if k in ('lod', 'mirror', 'atlas', 'dens', 'crease', 'minlod')}
            for ax in range(3):
                u, v = [(1, 2), (0, 2), (0, 1)][ax]
                for su in (-1, 1):
                    for sv in (-1, 1):
                        a_, b_ = ((u, su), (v, sv)) if (u, su) in ch else ((v, sv), (u, su))
                        if a_ not in ch or b_ not in ch: continue
                        Q = np.zeros((2, 2, 3)); Q[..., ax] = np.array([-1, 1])[:, None] * (h[ax] - b); f, o_ = a_[0], b_[0]
                        Q[:, 0, f], Q[:, 0, o_] = a_[1] * h[f], b_[1] * (h[o_] - b); Q[:, 1, f], Q[:, 1, o_] = a_[1] * (h[f] - b), b_[1] * h[o_]
                        p, q = [(1, 2), (0, 2), (0, 1)][f]; T = np.zeros((2, 2, 2)); e = Q.copy(); e[:, 1, o_] = b_[1] * h[o_]
                        T[..., 0] = e[..., p] / (2 * h[p]) + .5; T[..., 1] = e[..., q] / (2 * h[q]) + .5; n = np.zeros(3); n[f] = a_[1]; n[o_] = b_[1]
                        self.grid(put(Q), mat, part, T=T, chart=ch[a_], out=R @ n, sg=sg, **ck)
            for s3 in [(i, j, k) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]:
                if not all((ax, s3[ax]) in ch for ax in range(3)): continue
                Q = np.array([[s3[i] * (h[i] if i == ax else h[i] - b) for i in range(3)] for ax in range(3)]); T = np.stack([Q[:, 1] / (2 * h[1]) + .5, Q[:, 2] / (2 * h[2]) + .5], 1)
                self.raw(put(Q), [(0, 1, 2)], T, mat, part, None, chart=ch[0, s3[0]], out=R @ np.array(s3, float), sg=sg, **ck)

    def prism(self, poly, y0, y1, mat, part, axes=(0, 2, 1), caps=True, R=None, t=(0, 0, 0), rim=True, rim_mat=None, **kw):
        """polygon in the (axes[0], axes[1]) plane extruded y0..y1 along axes[2]"""
        poly = np.asarray(poly, float); poly = poly if geo.poly_area(poly) > 0 else poly[::-1]; n = len(poly); a, b, c = axes; sg = self.sg()
        R = np.eye(3) if R is None else np.asarray(R, float); t = np.asarray(t, float)
        def at(q, y): V = np.zeros((len(q), 3)); V[:, a] = q[:, 0]; V[:, b] = q[:, 1]; V[:, c] = y; return V @ R.T + t
        lo = poly.min(0); e = np.maximum(np.ptp(poly, 0), 1e-3)
        if caps:
            F = np.array(geo.ear_clip(poly)); od = np.zeros(3)
            for y, s in ((y0, -1), (y1, 1)):
                o = od.copy(); o[c] = s * np.sign(y1 - y0); self.raw(at(poly, y), F, (poly - lo) / e, mat, part, tuple(e), out=R @ o, sg=sg, **{k: v for k, v in kw.items() if k in ('lod', 'mirror', 'atlas', 'dens', 'crease', 'minlod')})
        if rim:
            q = np.vstack([poly, poly[:1]]); P = np.stack([at(q, y0), at(q, y1)], 1); m = poly.mean(0)
            e1 = np.zeros(3); d = poly[1] - poly[0]; e1[a], e1[b] = d[1], -d[0]; N = np.cross(P[1, 0] - P[0, 0], P[0, 1] - P[0, 0])
            self.grid(P, rim_mat or mat, part, flip=N @ (R @ e1) < 0, sg=sg, **kw)

    def strap(self, pts, w, th, mat, part, up=None, close=False, ends=True, sides='tblr', share=None, **kw):
        """flat bar along pts: width w across, thickness th along `up` (per point or one direction): frames, stringers, straps, tapes"""
        pts = np.asarray(pts, float); T = np.gradient(pts, axis=0) if len(pts) > 2 else np.tile(pts[1] - pts[0], (2, 1)); T /= np.linalg.norm(T, axis=1, keepdims=True)
        if close: T[0] = T[-1] = (pts[1] - pts[-2]) / np.linalg.norm(pts[1] - pts[-2])
        up = np.broadcast_to(np.asarray((0, 0, 1.) if up is None else up, float), pts.shape); up = up - T * np.einsum('ij,ij->i', up, T)[:, None]; up = up / np.linalg.norm(up, axis=1, keepdims=True)
        side = np.cross(T, up); w = np.broadcast_to(np.asarray(w, float), (len(pts),))[:, None]; sg = self.sg(); o = up * th
        a, b, c, d = pts - side * w / 2, pts + side * w / 2, pts + side * w / 2 + o, pts - side * w / 2 + o
        for k, (p, q, n) in dict(t=(d, c, up), b=(a, b, -up), r=(b, c, side), l=(a, d, -side)).items():
            if k in sides: P = np.stack([p, q], 1); N = np.cross(P[1, 0] - P[0, 0], P[0, 1] - P[0, 0]); cid = self.grid(P, mat, part, flip=N @ n[0] < 0, sg=sg, chart=None if share is None else share.get(k), **kw)['chart']; (share is not None and share.setdefault(k, cid))
        if ends and not close:
            for i, s in ((0, -1), (-1, 1)): self.grid(np.array([[a[i], b[i]], [d[i], c[i]]]), mat, part, out=T[i] * s, sg=sg, **kw)

    def sheet(self, P, mat, part, th=0.0, edge=True, **kw):
        """thin plate through a grid: front, back th behind (away from du x dv) and its rim"""
        P = np.asarray(P, float); du = np.gradient(P, axis=0); dv = np.gradient(P, axis=1); N = np.cross(du, dv); N /= np.linalg.norm(N, axis=2, keepdims=True) + 1e-9
        sg = self.sg(); a = self.grid(P, mat, part, sg=sg, out=kw.pop('out', None), flip=kw.pop('flip', False), **kw); N = -N if a['flip'] else N; Q = P - N * max(th, .05)
        self.grid(Q, mat, part, T=a['T'], chart=a['chart'], flip=not a['flip'], sg=sg, **kw)
        if edge and th > .2:
            for e, i in ((np.s_[0, :], 0), (np.s_[-1, :], 1), (np.s_[:, 0], 2), (np.s_[:, -1], 3)):
                R = np.stack([P[e], Q[e]], 1); c = P[1, :] if i == 0 else P[-2, :] if i == 1 else P[:, 1] if i == 2 else P[:, -2]
                TT = np.stack([a['T'][e], a['T'][e] + 1e-3], 1); self.grid(R, mat, part, T=TT, chart=a['chart'], out=(P[e] - c).mean(0), sg=sg, **kw)
        return a

    # ---- output
    def _item_mesh(self, it, tol, lod):
        if 'V' in it: return it['V'], it['F'], it['T']
        P, T = it['P'], it['T']; nu, nv = P.shape[0] - 1, P.shape[1] - 1; mask = it['mask']
        if mask is not None and lod >= it['fill']: mask = it['mask_low']
        if tol > 0:
            hi, hj = list(it['hard_i']), list(it['hard_j'])
            if mask is not None:
                hi += (np.nonzero((mask[1:] != mask[:-1]).any(1))[0] + 1).tolist(); hj += (np.nonzero((mask[:, 1:] != mask[:, :-1]).any(0))[0] + 1).tolist()
            cu = np.linalg.norm(P[0] - P[-1], axis=1).max() < 1e-6; cv = np.linalg.norm(P[:, 0] - P[:, -1], axis=1).max() < 1e-6
            I = _dp(P, tol, hi, cu); J = _dp(P[I].transpose(1, 0, 2), tol, hj, cv)
            if len(I) > 2: I = I[_dp(P[I][:, J], tol, [int(np.searchsorted(I, h)) for h in hi], cu)]
        else: I, J = np.arange(nu + 1), np.arange(nv + 1)
        ni, nj = len(I), len(J); id_ = np.arange(ni * nj).reshape(ni, nj)
        a, b, c, d = id_[:-1, :-1], id_[1:, :-1], id_[1:, 1:], id_[:-1, 1:]
        if mask is not None:
            cs = np.pad(np.cumsum(np.cumsum(mask.astype(float), 0), 1), ((1, 0), (1, 0)))
            s = cs[I[1:]][:, J[1:]] - cs[I[:-1]][:, J[1:]] - cs[I[1:]][:, J[:-1]] + cs[I[:-1]][:, J[:-1]]
            k = s / (np.diff(I)[:, None] * np.diff(J)[None]) > .5
        else: k = np.ones(a.shape, bool)
        V = P[I][:, J].reshape(-1, 3); F = np.concatenate([np.stack([a[k], b[k], c[k]], 1), np.stack([a[k], c[k], d[k]], 1)])
        F = F[np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1) > 2e-4] if len(F) else F.reshape(0, 3)
        return V, (F[:, ::-1] if it['flip'] else F), T[I][:, J].reshape(-1, 2)

    def mesh(self, lod=0, tol=0.0, drop=1.0):
        """-> geo.Mesh. drop: at tol > 0 parts whose middle extent is under drop x tol go"""
        VV, FF, TT, FC, FP, SG, CR = [], [], [], [], [], [], []; nv = 0
        for it in self.items:
            if lod > it['lod'] or lod < it['minlod']: continue
            Q = (it['P'] if 'P' in it else it['V']).reshape(-1, 3)
            if tol > 0:
                q = Q - Q.mean(0); ev = np.sqrt(np.maximum(np.linalg.eigvalsh(q.T @ q / len(q)), 0)) * 3.0     # about the full extents along the principal axes
                if ev[1] < drop * tol: continue
            V, F, T = self._item_mesh(it, tol, lod)
            if not len(F): continue
            ch = self.charts[it['chart']]; T = np.clip(T, 0, 1); T = T[:, ::-1] if ch['rot'] else T
            for m in ((1, 0) if it['mirror'] else (0,)):         # the original last: its texels win in the bake
                VV.append(V * [1, -1, 1] if m else V); FF.append((F[:, ::-1] if m else F) + nv); TT.append(T); nv += len(V); k = len(F)
                FC.append(np.full(k, it['chart'])); FP.append(np.full(k, it['part'])); SG.append(np.full(k, it['sg'] * 2 + (m if not it['join'] else 0))); CR.append(np.full(k, it['crease'], float))
        V, F, T = np.vstack(VV), np.vstack(FF), np.vstack(TT); FC, FP, SG, CR = map(np.concatenate, (FC, FP, SG, CR))
        N, V, T, F = _crease(V, F, T, SG, CR)
        m = geo.Mesh(); m.V, m.N, m.T, m.F, m.FC, m.FP = V, N, T, F, FC, FP
        m.charts = [dict(c) for c in self.charts]; m.parts = [dict(p, R=p['R'].copy(), o=p['o'].copy()) for p in self.parts]
        return m

    def lods(self, targets, drop=1.0):
        """LOD0 plus one mesh per target triangle count: the tolerance is searched so that each comes in just under its target"""
        out = [self.mesh(0)]; tols = [0.0]
        for k, tg in enumerate(targets):
            lo, hi = 0.02, 40.0
            for _ in range(9):
                t = np.sqrt(lo * hi); n = len(self.mesh_count(k + 1, t, drop))
                lo, hi = (t, hi) if n > tg else (lo, t)
            out.append(self.mesh(k + 1, hi, drop)); tols.append(hi)
        self.tols = tols; return out

    def mesh_count(self, lod, tol, drop):
        n = 0
        for it in self.items:
            if lod > it['lod'] or lod < it['minlod']: continue
            Q = (it['P'] if 'P' in it else it['V']).reshape(-1, 3); q = Q - Q.mean(0)
            if np.sqrt(max(np.linalg.eigvalsh(q.T @ q / len(q))[1], 0)) * 3.0 < drop * tol: continue
            n += len(self._item_mesh(it, tol, lod)[1]) * (2 if it['mirror'] else 1)
        return range(n)


def _crease(V, F, T, SG, CR):
    """per-corner normals: area-weighted over the faces of the same smoothing group at that point within the crease angle"""
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]; fn = np.cross(b - a, c - a); fu = fn / np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    nf = len(F); q = np.round(V * 128).astype(np.int64)[F.T.ravel()]; fi = np.tile(np.arange(nf), 3)      # corner k of face f at k * nf + f
    key = np.column_stack([q, SG[fi]]); _, g = np.unique(key, axis=0, return_inverse=True); g = g.ravel()
    o = np.argsort(g, kind='stable'); gs = g[o]; st = np.flatnonzero(np.r_[True, np.diff(gs) > 0]); cnt = np.diff(np.r_[st, len(gs)])
    N = np.zeros((3 * nf, 3)); cos = np.cos(np.radians(CR))
    for n in np.unique(cnt):
        G = o[st[cnt == n][:, None] + np.arange(n)]                 # (groups, n) corners
        for s in range(0, len(G), 20000 // max(n // 8, 1)):
            H = G[s:s + 20000 // max(n // 8, 1)]; fu_, fn_ = fu[fi[H]], fn[fi[H]]
            ok = np.einsum('gik,gjk->gij', fu_, fu_) > cos[fi[H]][:, :, None] - 1e-9
            # a face counts once per point
            f = fi[H]; first = np.array([[(row[:i] != row[i]).all() for i in range(n)] for row in f]) if n > 40 else ~np.tril(f[:, :, None] == f[:, None, :], -1).any(2)
            N[H.ravel()] = np.einsum('gij,gjk->gik', ok.astype(float) * first[:, None, :], fn_).reshape(-1, 3)
    l = np.linalg.norm(N, axis=1, keepdims=True); bad = l[:, 0] < 1e-12; N[bad] = fu[fi[bad]]; N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    vi = F.T.ravel(); k = np.column_stack([vi, np.round(N * 500).astype(np.int64)]); _, first, inv = np.unique(k, axis=0, return_index=True, return_inverse=True); inv = inv.ravel()
    return N[first], V[vi[first]], T[vi[first]], inv.reshape(3, nf).T


# ---------------------------------------------------------------- panes and round windows cut into a skin grid
def rrect_uv(m, r):
    """closed loop of 4m+1 points on the unit square's rounded inset: (outer on the square, inner superellipse-ish of corner share r)"""
    t = np.linspace(-np.pi / 4, 7 * np.pi / 4, 4 * m + 1); c, s = np.cos(t), np.sin(t); k = np.maximum(np.abs(c), np.abs(s)); sq = np.stack([c / k, s / k], 1)
    if r >= 1: return sq, np.stack([c, s], 1)
    core = np.clip(sq, -(1 - r), 1 - r); d = sq - core; l = np.linalg.norm(d, axis=1, keepdims=True)
    return sq, core + np.where(l > 1e-9, d / np.maximum(l, 1e-9), 0) * np.minimum(l, r)


def pane(kit, skin, S, i0, i1, j0, j1, part, mat='frame', glass='glass', inset=(0.12, 0.12), r=0.3, m=5, depth=1.2, lip=0.9, proud=0.25, bulge=0.0, inner=None,
         inner_off=1.6, sg=None, glass_part=None, mirror=True, lod=1, rings=1, glass_mat_in=None, chart_in=None, frame=True, open_=False, jag=None, curl=0.0):
    """a glazed opening in the block of cells i0..i1, j0..j1 of a skin. S(a, b) -> point for fractional grid coordinates a, b (arrays).
    skin: the Kit item (its mask must be False there): the ring round the opening uses the skin's chart, so the paint runs on.
    lip: width of the frame moulding (proud of the skin), depth: how far in the glass sits; inner: the liner item to close against."""
    sq, inn = rrect_uv(m, r); ca, cb, ha, hb = (i0 + i1) / 2, (j0 + j1) / 2, (i1 - i0) / 2, (j1 - j0) / 2
    from scipy.ndimage import map_coordinates
    q = np.linspace(-1, 1, 41); wa = np.r_[0, np.cumsum(np.linalg.norm(np.diff(S(ca + q * ha, np.full(41, cb)), axis=0), axis=1))]; wb = np.r_[0, np.cumsum(np.linalg.norm(np.diff(S(np.full(41, ca), cb + q * hb), axis=0), axis=1))]
    ia = lambda u: ca + (np.interp((u + 1) / 2 * wa[-1], wa, q) + u - np.clip(u, -1, 1)) * ha; ib = lambda v: cb + (np.interp((v + 1) / 2 * wb[-1], wb, q) + v - np.clip(v, -1, 1)) * hb      # equal steps in units, not in cells
    def at(uv, item): return S(ia(uv[..., 0]), ib(uv[..., 1]))
    def lin(G, uv): a, b = np.clip(ia(uv[..., 0]), 0, G.shape[0] - 1), np.clip(ib(uv[..., 1]), 0, G.shape[1] - 1); return np.stack([map_coordinates(G[..., k], [a.ravel(), b.ravel()], order=1).reshape(a.shape) for k in range(G.shape[-1])], -1)
    def tex(uv, item): return lin(item['T'], uv)
    if jag is not None: inn = inn * np.resize(jag[:-1], 4 * m + 1)[:, None]; inn[-1] = inn[0]
    hole = inn * [1 - inset[0], 1 - inset[1]]; e = 1e-2
    def nrm(uv):
        a, b = ia(uv[..., 0]), ib(uv[..., 1]); n = np.cross(S(a + e, b) - S(a - e, b), S(a, b + e) - S(a, b - e)); n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-12
        return -n if skin['flip'] else n
    N = nrm(hole); O = at(hole, skin) + N * (curl * np.random.RandomState(int(i0 * 31 + j0)).uniform(-1, 1, 4 * m + 1)[:, None] if curl else 0); O[-1] = O[0]; c0 = at(np.zeros((1, 2)), skin)[0]; n0 = nrm(np.zeros((1, 2)))[0]
    kw = dict(mirror=mirror, lod=lod)
    R0 = np.stack([lin(skin['P'], sq * 1.05) - N * .06, O], 1); uo = np.stack([sq * 1.05, hole], 1)      # tucked under its neighbours: no T-junction shows light
    kit.grid(R0, None, skin['part'], T=tex(uo, skin), chart=skin['chart'], sg=skin['sg'], crease=skin['crease'], out=n0, **kw)
    if inner is not None: kit.grid(np.stack([lin(inner['P'], sq * 1.05) + N * .06, O - N * inner_off], 1), None, inner['part'], T=tex(uo, inner), chart=inner['chart'], sg=inner['sg'], crease=inner['crease'], out=-n0, **kw)
    if frame:                                                        # moulding: out of the skin, over, and down to the glass
        w = np.linalg.norm(O - c0, axis=1, keepdims=True); d = (O - c0) / w; back = -(inner_off if inner is not None else depth)
        prof = [(lip, -.05), (lip * .85, proud), (.0, proud), (-.35, -.1), (-.35, back - .3), (lip * .8, back - .3)]
        P = np.stack([O + d * a + N * b for a, b in prof], 1)
        kit.grid(P, mat, part, sg=kit.sg(), crease=50, out=None, flip=not _rim_ok(P, c0, n0), **kw)
    if open_: return None
    G = O - N * depth * .5; gp = glass_part if glass_part is not None else part; gc = G.mean(0)
    t = np.linspace(1, 0, rings + 1); uu = hole[:, None] * t[None, :, None]
    Pg = at(uu, skin) - nrm(uu) * depth * .5 + nrm(uu) * bulge * (1 - t[None, :, None] ** 2) ** .8
    a = kit.grid(Pg, glass, gp, T=np.stack([(uu[..., 0] + 1) / 2, (uu[..., 1] + 1) / 2], -1), wh=(2 * np.linalg.norm(at(np.array([[1., 0]]), skin)[0] - c0), 2 * np.linalg.norm(at(np.array([[0., 1]]), skin)[0] - c0)), out=n0, crease=80, atlas='glass', **kw)
    kit.grid(Pg - nrm(uu) * .15, glass, gp, T=a['T'], chart=a['chart'], out=-n0, crease=80, **kw)       # seen from inside
    return a


def _rim_ok(P, c, n):
    """does du x dv of the moulding's outer top face point along n"""
    q = np.cross(P[1, 1] - P[0, 1], P[0, 2] - P[0, 1]); return q @ n > 0


# ---------------------------------------------------------------- wreck pieces: vines, beams, ragged holes, silt
def vine(K, pts, r, mat, leaf, part, seed=0, leaves=14, size=6.0, sides=5, lod=1, atlas=None, sag=0.0):
    """a creeper along pts with small folded opaque leaves (no alpha cards): r stem radius"""
    from scipy.interpolate import CubicSpline
    rng = np.random.RandomState(seed); pts = np.asarray(pts, float); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]; f = CubicSpline(s, pts, axis=0); n = max(4, int(s[-1] / 9)); q = f(np.linspace(0, s[-1], n + 1)); q[1:-1] += rng.normal(0, .35, (n - 1, 3))
    K.tube(q, r * (1 - .6 * np.linspace(0, 1, n + 1)), mat, part, sides=sides, caps=False, lod=lod, atlas=atlas); m = K.chart(size, size * .7, leaf, atlas)
    for _ in range(leaves):
        c = f(rng.uniform(.03, 1) * s[-1]); a = rng.uniform(0, 2 * np.pi); L = size * rng.uniform(.55, 1.15); d = np.array([np.cos(a), np.sin(a), rng.uniform(-.75, .05)]); d /= np.linalg.norm(d); w = np.cross(d, [0, 0, 1.]); w /= np.linalg.norm(w); u = np.cross(w, d); b = c + d * L * .15
        V = np.array([b, b + d * L * .42 + w * L * .36 + u * L * .07, b + d * L + u * -L * .16, b + d * L * .42 - w * L * .36 + u * L * .07, b + d * L * .5 - u * L * .05]); T = np.array([[0, .5], [.42, 1], [1, .5], [.42, 0], [.5, .5]]); F = np.array([[0, 4, 1], [1, 4, 2], [2, 4, 3], [3, 4, 0]])
        if u[2] < 0: F = F[:, ::-1]
        sg = K.sg(); K.raw(V, F, T, leaf, part, None, chart=m, lod=lod, sg=sg, crease=60, out=(0, 0, 1)); K.raw(V - u * .06, F[:, ::-1], T, leaf, part, None, chart=m, lod=lod, sg=sg, crease=60, out=(0, 0, -1))


def ibeam(K, p0, p1, h, w, mat, part, up=(0, 0, 1), t=.5, share=None, **kw):
    """I-section between two points: web of height h and two flanges of width w"""
    p0, p1, up = np.asarray(p0, float), np.asarray(p1, float), np.asarray(up, float); K.strap([p0 - up * h / 2, p1 - up * h / 2], t, h, mat, part, up=up, sides='lr', share=share and share[0], **kw)
    for z in (-h / 2, h / 2 - t): K.strap([p0 + up * z, p1 + up * z], w, t, mat, part, up=up, share=share and share[1], **kw)


def ragged(n, seed, lo=.55, hi=1.0, spikes=.35):
    """radius factors of a torn opening: n + 1 values, closed"""
    r = np.random.RandomState(seed); k = r.uniform(lo, hi, n); k = .6 * k + .4 * np.roll(k, 1); s = r.rand(n) < spikes; k[s] *= r.uniform(.62, .85, s.sum()); return np.r_[k, k[:1]]
