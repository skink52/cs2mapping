"""Shared parts of the trench kit (p_trenchkit, p_trenchkit_new): small shapes on top of tw_gunkit (domes, lofts, cloth, straps, dents), exact bounds for rebuilt
props, extra materials on top of tw_gunmat, and shared atlases: several props bake into one texture set (spec key 'atlas'), so a side's small kit costs one material.
build_prop.build hands every spec with an 'atlas' to build_shared() here. AI-generated (Claude) for skink52, 22 Dec 2026."""
import os, time, hashlib, pickle, tempfile
import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree
import geo, bake, tw_gunkit as G, tw_gunmat as M
from noise import fbm, ridged, cells, smoothstep

LOD_T = [0.0, 2.2, 5.5, 12.0]
c_ = M.c_


def mix(a, b, t):
    """blend colours (n, 3) or single channels (n,)"""
    if np.ndim(a) == 1 and np.shape(a) == np.shape(t): return a + (b - a) * t
    return M.mix(a, b, t)


# ---------------------------------------------------------------- shapes
class bend:
    """everything emitted in the block has its (world) vertices moved by f(V) -> V: dents, sag, a bent lid"""
    def __init__(s, k, f): s.k, s.f = k, f
    def __enter__(s): s.n = len(s.k.V); return s.k
    def __exit__(s, *a):
        for i in range(s.n, len(s.k.V)): s.k.V[i] = s.f(s.k.V[i])


def dent(c, r, d):
    """push along vector d, falling off over r round c"""
    c, d = np.asarray(c, float), np.asarray(d, float)
    return lambda V: V + d * np.exp(-((V - c) ** 2).sum(1) / r ** 2)[:, None]


def cnt(k, n, lo=3): return max(lo, int(round(n * (1.0, 0.6, 0.34, 0.2)[k.lod])))


def surf(k, f, nu, nv, mat, flip=False, closed=False, sa=60.0, upto=None, share=None, lo=(3, 1)):
    """f(u, v) -> points on a grid over 0..1 x 0..1; a rectangular chart. closed: u wraps round"""
    a, b = cnt(k, nu, lo[0]), cnt(k, nv, lo[1]) if nv > 1 else 1
    uv = lambda n, m: [q.ravel() for q in np.meshgrid(np.linspace(0, 1, n + 1), np.linspace(0, 1, m + 1), indexing='ij')]
    U, V = uv(24, 12); P = np.asarray(f(U, V), float).reshape(25, 13, 3)
    pc = G.Piece(); c = pc.chart(np.linalg.norm(np.diff(P, axis=0), axis=2).sum(0).max(), np.linalg.norm(np.diff(P, axis=1), axis=2).sum(1).max(), mat)
    U, V = uv(a, b); P = np.asarray(f(U, V), float); i = (np.arange(a)[:, None] * (b + 1) + np.arange(b)).ravel()
    F = np.vstack([np.column_stack([i, i + b + 1, i + b + 2]), np.column_stack([i, i + b + 2, i + 1])]); F = F[:, ::-1] if flip else F
    pc.put(P, np.column_stack([U, V]), F, c, sa, row=1); k.emit(pc, upto, share)


def disc(k, f, nt, nr, mat, flip=False, sa=60.0, upto=None, share=None, R=None):
    """f(theta, s) -> points, s 0 at the middle .. 1 at the rim; one round chart (domes, shells, heaps)"""
    a, b = max(6, cnt(k, nt)), cnt(k, nr, 2); t = np.linspace(0, 2 * np.pi, 25); s = np.linspace(0, 1, 9); T, Q = [q.ravel() for q in np.meshgrid(t, s, indexing='ij')]
    P = np.asarray(f(T, Q), float).reshape(25, 9, 3); L = np.linalg.norm(np.diff(P, axis=1), axis=2).sum(1).mean() if R is None else R
    pc = G.Piece(); c = pc.chart(2 * L, 2 * L, mat); t = np.linspace(0, 2 * np.pi, a + 1); s = np.linspace(0, 1, b + 1); T, Q = [q.ravel() for q in np.meshgrid(t, s, indexing='ij')]
    P = np.asarray(f(T, Q), float); i = (np.arange(a)[:, None] * (b + 1) + np.arange(b)).ravel(); F = np.vstack([np.column_stack([i, i + 1, i + b + 2]), np.column_stack([i, i + b + 2, i + b + 1])]); F = F[:, ::-1] if flip else F
    pc.put(P, np.column_stack([0.5 + 0.5 * Q * np.cos(T), 0.5 + 0.5 * Q * np.sin(T)]), F, c, sa, row=1); k.emit(pc, upto, share)


def superell(a, b, n, N, ph=0.0):
    """N points of a superellipse with half axes a, b (n = 2 ellipse, 5 a box with soft corners)"""
    t = np.arange(N) * 2 * np.pi / N + ph; c, s = np.cos(t), np.sin(t); r = (np.abs(c) ** n + np.abs(s) ** n) ** (-1.0 / n); return np.column_stack([a * r * c, b * r * s])


def loft(k, secs, mat, caps=(1, 1), sa=50.0, upto=None, share=None, inside=False, cap_mat=None, keep=None, fx=None):
    """secs: [(z, (N, 2) outline)] from the bottom up, joined into one skin; caps close the ends"""
    N = len(secs[0][1]); st = 1 if k.lod == 0 else max(1, N // max(4, int(round(N * G.SIDE[k.lod])))); ii = np.arange(0, N, st)
    if N % st: ii = np.unique(np.round(np.linspace(0, N, N // st, endpoint=False)).astype(int))
    z = np.array([q[0] for q in secs], float); A = np.array([q[1] for q in secs], float); mid = np.column_stack([z, A[:, 0, 0], np.abs(A).max((1, 2))])
    ki = G._simplify(mid, k.tol, False, 2) if keep is None or k.lod == 0 else keep if k.lod < 3 else [keep[0], keep[-1]]
    per = np.linalg.norm(np.roll(A, -1, 1) - A, axis=2).sum(1).max(); d = np.r_[0, np.cumsum(np.maximum(np.abs(np.diff(z)), np.linalg.norm(np.diff(A, axis=0), axis=2).max(1)))]
    pc = G.Piece(); c = pc.chart(per, d[-1], mat, **({'fx': fx} if fx else {})); n = len(ii); V = []; T = []
    for q in ki:
        a = A[q][np.append(ii, ii[0])]; V.append(np.column_stack([a, np.full(n + 1, z[q])])); T.append(np.column_stack([np.append(ii, N) / N, np.full(n + 1, d[q] / d[-1])]))
    i = (np.arange(len(ki) - 1)[:, None] * (n + 1) + np.arange(n)).ravel(); F = np.vstack([np.column_stack([i, i + 1, i + n + 2]), np.column_stack([i, i + n + 2, i + n + 1])]); F = F[:, ::-1] if inside else F
    pc.put(np.vstack(V), np.vstack(T), F, c, sa)
    for e, w in ((0, caps[0]), (len(secs) - 1, caps[1])):
        if not w: continue
        a = A[e]; lo = a.min(0); ex = np.maximum(np.ptp(a, axis=0), 1e-3); cc = pc.chart(ex[0], ex[1], cap_mat or mat); a = A[e][ii]; tr = np.array(geo.ear_clip(a), np.int64).reshape(-1, 3); up = (e > 0) != inside
        pc.put(np.column_stack([a, np.full(n, z[e])]), (a - lo) / ex, tr if up else tr[:, ::-1], cc, sa)
    k.emit(pc, upto, share)


def strap(k, pts, w, t, mat, up=(0, 0, 1), steps=5, **kw):
    """flat strap w wide, t thick along a path; up = its face normal"""
    k.pipe(pts, w, mat, sec=[(-w / 2, -t / 2), (w / 2, -t / 2), (w / 2, t / 2), (-w / 2, t / 2)], up=up, steps=steps, **kw)


def lump(k, c, r, mat, seed=0, sq=(1, 1, 1), n=7, rough=0.25, flat=0.0, **kw):
    """an irregular lump (coal, clinker, clod)"""
    g = np.random.RandomState(seed); q = g.uniform(0, 9, 3); R = geo.euler(*g.uniform(0, 360, 3))
    def f(u, v):
        a, b = u * 2 * np.pi, (v - 0.5) * np.pi; d = np.stack([np.cos(b) * np.cos(a), np.cos(b) * np.sin(a), np.sin(b)], 1); m = 1 + rough * fbm(d[:, 0] * 1.3 + q[0], d[:, 1] * 1.3 + q[1], d[:, 2] * 1.3 + q[2], 2, seed=seed)
        return (d * m[:, None] * r * np.asarray(sq)) @ R.T + c
    surf(k, f, n, max(4, n - 2), mat, sa=38.0 if rough > 0.2 else 60.0, **kw)


def nails(k, pts, d, r=0.16, mat='iron', **kw): k.bolts(pts, d, r=r, h=0.09, mat=mat, kind='rivet', **kw)


# ---------------------------------------------------------------- bounds
def fit(ms, lo, hi):
    """stretch the LODs so that LOD0's box is exactly lo..hi (the rebuilt props keep the old boxes)"""
    a, b = ms[0].V.min(0), ms[0].V.max(0); s = (np.asarray(hi, float) - lo) / (b - a)
    if os.environ.get('TW_KIT_FIT'): print('  fit', a.round(3), b.round(3), s.round(4))
    if np.abs(s - 1).max() > 0.06: print('  fit: stretched by', s.round(3))
    for i, m in enumerate(ms): m.V = np.clip((m.V - a) * s + lo, lo, hi); m.N = m.N / s; m.N /= np.linalg.norm(m.N, axis=1, keepdims=True)
    ms[0].fit = (a, s, np.asarray(lo, float)); return ms


# ---------------------------------------------------------------- materials
def cb(col, rough, metal=0.0, h=0.0, n=1):
    return dict(color=np.clip(col, 0.01, 1).astype(np.float32), rough=np.broadcast_to(np.asarray(rough, np.float32), (n,)).copy(), metal=np.broadcast_to(np.asarray(metal, np.float32), (n,)).copy(), height=np.broadcast_to(np.asarray(h, np.float32), (n,)).copy())


def glass(tr):
    """opaque stand-in for sooted lamp glass: pale grey-green low down, smoked black towards the top (part parameters z0, z1), a warm wick behind it"""
    def sh(ctx):
        s = M.S(ctx, tr); t = np.clip((s.z - s.p('z0')) / np.maximum(s.p('z1', 1) - s.p('z0'), 0.1), 0, 1); so = np.clip(smoothstep(0.50, 1.05, t + 0.3 * s.lo + 0.15 * s.mid), 0, 1)
        col = mix(np.tile(c_(0.30, 0.295, 0.245), (s.n, 1)) * (1 + 0.1 * s.mid[:, None]), c_(0.055, 0.050, 0.044), so); w = np.exp(-((t - 0.30) / 0.16) ** 2) * (1 - so); col = mix(col, c_(0.36, 0.29, 0.17), 0.5 * w)
        return dict(M.finish(s, col, 0.10 + 0.25 * so + 0.1 * np.clip(s.mid, 0, 1), np.zeros(s.n, np.float32), 0 * s.x, 0.25))
    return sh


def burnt(tr):
    """drum steel that has held a fire: scaled grey and rust where it was hot (part parameters hz0 cold .. hz1 hot, 0 = off), old paint left where it stayed cool"""
    old = M.paint(tr, c_(0.150, 0.155, 0.130), c_(0.20, 0.13, 0.09))
    def sh(ctx):
        s = M.S(ctx, tr); o = old(ctx); a, b = s.p('hz0'), s.p('hz1'); h = smoothstep(0.12, 0.42, np.clip((s.z - a) / np.where(np.abs(b - a) < 0.1, 1, b - a), 0, 1) + 0.28 * s.lo + 0.22 * s.mid)
        f = s.f(1.4, 4, 351); col = mix(M.RUST_D * (1 + 0.25 * s.hi[:, None]), c_(0.265, 0.180, 0.128), smoothstep(-0.2, 0.45, f)); col = mix(col, c_(0.125, 0.112, 0.105), smoothstep(-0.05, 0.4, s.f(0.5, 4, 352) - 0.2 * f) * 0.85); col = mix(col, c_(0.29, 0.27, 0.25), smoothstep(0.10, 0.45, s.f(0.5, 4, 353)) * 0.6)
        q = M.finish(s, col, 0.88 - 0.1 * s.mid, np.full(s.n, 0.12, np.float32), 0.028 * f + 0.012 * s.hi, 0.25)
        return {key: (mix(o[key], q[key], h) if key != 'ao' else o[key]) for key in ('color', 'rough', 'metal', 'height', 'ao')}
    return sh


def embers(tr):
    """burning coke: black and ash-grey on top, orange in the cracks between"""
    def sh(ctx):
        s = M.S(ctx, tr); f = s.f(0.9, 4, 361); a = smoothstep(-0.1, 0.45, f + 0.25 * np.clip(ctx.N[:, 2], 0, 1)); col = mix(np.tile(c_(0.060, 0.055, 0.052), (s.n, 1)), c_(0.33, 0.31, 0.29), a * 0.75)
        g = smoothstep(0.80, 0.45, ctx.ao + 0.35 * s.mid) * smoothstep(0.0, 0.4, s.lo + 0.25) * s.p('glow', 1.0); col = mix(col, mix(np.tile(c_(0.50, 0.10, 0.02), (s.n, 1)), c_(0.98, 0.46, 0.10), smoothstep(0.3, 0.9, g + 0.3 * s.hi)), g)
        return cb(col, 0.9, 0.0, 0.04 * f, s.n)
    return sh


def tinplate(tr, base=c_(0.335, 0.325, 0.30), rust=0.5):
    """tinned or galvanised sheet: dull grey, spangled, rust from seams and edges"""
    def sh(ctx):
        s = M.S(ctx, tr); ru = s.p('rust', rust); sp = s.f(1.7, 2, 371); col = base * (1 + 0.10 * s.lo + 0.10 * smoothstep(-0.1, 0.1, sp) + 0.05 * s.hi)[:, None]; rough = 0.46 + 0.10 * s.mid + 0.05 * s.hi; metal = np.full(s.n, 0.75, np.float32)
        w = smoothstep(-0.2, 0.5, s.lo + 0.5 * s.mid) * 0.5; col = mix(col, base * 0.58, w); rough = rough + 0.2 * w; e = smoothstep(0.13, 0.02, s.ed + 0.12 * s.hi) * 0.5; col = mix(col, c_(0.50, 0.49, 0.47), e)
        q = np.clip(ru * 1.5 * (smoothstep(0.10, 0.50, s.f(0.45, 4, 372) + 0.35 * s.hi) + smoothstep(0.35, 0.0, s.cv + 0.3 * s.mid) * 0.8 + smoothstep(0.22, 0.0, s.ed + 0.2 * s.mid) * 0.5 * smoothstep(-0.1, 0.3, s.lo)), 0, 0.92)
        col = mix(col, mix(M.RUST_D, c_(0.36, 0.215, 0.125), np.clip(0.5 + 0.9 * s.hi, 0, 1)), q); return M.finish(s, col, rough + (0.92 - rough) * q, metal * (1 - q), 0.012 * q * s.hi, 0.55)
    return sh


def paper(tr, img=None):
    """printed label wrapped on its chart: image (H, W, 3) over the chart, stained, scuffed and torn to the tin"""
    def sh(ctx):
        s = M.S(ctx, tr); w = s.wh(); u, v = np.clip(ctx.S[:, 0] / w[:, 0], 0, 1), np.clip(ctx.S[:, 1] / w[:, 1], 0, 1); ims = np.array([int(c.get('fx', (0, 0))[1]) if (c.get('fx') or (0,))[0] == 'img' else 0 for c in ctx.chart_info])[ctx.chart]; col = np.zeros((s.n, 3), np.float32)
        for q in np.unique(ims):
            a = np.asarray(img[q], np.float32); k = ims == q; H, W = a.shape[:2]; col[k] = a[((1 - v[k]) * (H - 1)).astype(int), (u[k] * (W - 1)).astype(int)]
        g = smoothstep(-0.15, 0.5, s.f(0.35, 4, 381)); col = col * (1 + 0.08 * s.hi[:, None]); col = mix(col, c_(0.17, 0.135, 0.095), g * 0.55); t = smoothstep(0.10, 0.16, s.f(0.55, 3, 382) + 0.2 * smoothstep(0.35, 0.05, np.minimum(np.minimum(v, 1 - v) * w[:, 1], 9)) - 0.14 - 0.1 * (1 - s.p('torn', 1.0)))
        o = tinplate(tr)(ctx); p = M.finish(s, col, 0.86 + 0 * s.x, 0 * s.x, 0.03 + 0.004 * s.fine, 0.6); return {key: (mix(p[key], o[key], t) if key != 'ao' else o[key]) for key in ('color', 'rough', 'metal', 'height', 'ao')}
    return sh


def imaged(tr, img, fall, rough=0.85, dirt=0.4, grain=False):
    """a picture laid over a chart marked fx=('img', i): maps, painted boards; img[i] is (H, W, 4), alpha shows the material `fall`"""
    def sh(ctx):
        o = fall(ctx); s = M.S(ctx, tr); w = s.wh(); f = [(c.get('fx') or (0, 0)) for c in ctx.chart_info]; ids = np.array([int(q[1]) if q[0] == 'img' else -1 for q in f])[ctx.chart]; u, v = np.clip(ctx.S[:, 0] / w[:, 0], 0, 1), np.clip(ctx.S[:, 1] / w[:, 1], 0, 1)
        for q in np.unique(ids[ids >= 0]):
            a = np.asarray(img[q], np.float32); k = ids == q; H, W = a.shape[:2]; p = a[((1 - v[k]) * (H - 1)).astype(int), (u[k] * (W - 1)).astype(int)]; al = p[:, 3] * np.clip(0.95 + 0.6 * s.mid[k] + 0.3 * s.hi[k], 0, 1)
            lum = o['color'][k].mean(1); p = p * np.column_stack([np.repeat((0.72 + 0.28 * lum / max(float(lum.mean()), 1e-3))[:, None], 3, 1), np.ones(len(lum))]) if grain else p          # the wood's grain shows in the paint
            o['color'][k] = mix(o['color'][k], p[:, :3] * (1 - dirt * smoothstep(-0.1, 0.6, s.lo[k] + 0.4 * s.mid[k]))[:, None], al); o['rough'][k] = o['rough'][k] + (rough - o['rough'][k]) * al
        return o
    return sh


def web(tr, base, pitch=0.16):
    """woven webbing or drill cloth: fine diagonal weave, faded folds, mud soaked in"""
    def sh(ctx):
        s = M.S(ctx, tr); u, v = ctx.S.T; wv = np.sin((u + v) * 2 * np.pi / pitch / 1.4) * np.sin((u - v) * 2 * np.pi / pitch / 1.4); fd = smoothstep(0.35, 0.0, s.ed + 0.25 * s.mid); col = base * (1 + 0.14 * s.lo + 0.09 * s.mid + 0.05 * wv)[:, None]; col = mix(col, base * 1.30 + 0.015, fd * 0.45); st = smoothstep(0.05, 0.5, s.f(0.22, 4, 391)); col = mix(col, base * 0.55, st * 0.55)
        return M.finish(s, col, 0.93 - 0.12 * st, np.zeros(s.n, np.float32), 0.010 * wv + 0.05 * s.mid, 0.6)
    return sh


def ceramic(tr, lo=c_(0.40, 0.345, 0.255), hi=c_(0.245, 0.150, 0.085)):
    """salt-glazed stoneware: buff body, brown dipped top above part parameter zt"""
    def sh(ctx):
        s = M.S(ctx, tr); t = smoothstep(-0.12, 0.12, s.z - s.p('zt') + 0.25 * s.mid); col = mix(np.tile(lo, (s.n, 1)), hi, t) * (1 + 0.10 * s.lo + 0.07 * s.mid + 0.05 * s.fine)[:, None]; return M.finish(s, col, 0.22 + 0.08 * s.mid, np.zeros(s.n, np.float32), 0.006 * s.f(3, 3, 401), 0.4)
    return sh


def weave(tr):
    """willow wicker on its chart: withies over and under round stakes"""
    def sh(ctx):
        s = M.S(ctx, tr); w = s.wh(); u, v = ctx.S.T; n = np.maximum(np.round(w[:, 0] / 1.05 / 2) * 2, 2); a = u / w[:, 0] * n; r = v / 0.30; row = np.floor(r); q = np.cos(np.pi * (a + row)); th = np.sqrt(np.clip(1 - (2 * (r - row) - 1) ** 2, 0, 1)); h = th * (0.62 + 0.38 * q); tone = np.sin(row * 12.9898) * 0.5
        base = c_(0.315, 0.235, 0.150) * (1 + 0.14 * tone + 0.14 * s.lo + 0.14 * s.hi)[:, None]; col = base * (0.30 + 0.80 * np.clip(h, 0, 1) ** 0.8)[:, None]; return M.finish(s, col, 0.84 - 0.12 * th, np.zeros(s.n, np.float32), 0.16 * h, 0.5)
    return sh


def water(tr):
    return lambda ctx: cb(np.tile(c_(0.115, 0.095, 0.070), (ctx.n, 1)) * (1 + 0.12 * fbm(ctx.P[:, 0] * 0.3, ctx.P[:, 1] * 0.3, 0 * ctx.P[:, 0], 3, seed=411))[:, None], 0.07, 0.0, 0.0, ctx.n)


def mirror(tr):
    """silvered glass seen edge-lit in a box: sky-grey, tarnished to black at the edges"""
    def sh(ctx):
        s = M.S(ctx, tr); t = smoothstep(0.45, 0.0, s.ed + 0.3 * s.mid); return cb(mix(np.tile(c_(0.36, 0.37, 0.365), (s.n, 1)), c_(0.10, 0.09, 0.08), t * 0.8), 0.14 + 0.5 * t, 0.55 * (1 - t), 0.0, s.n)
    return sh


def mats(m, marks=(), img=(), pics=()):
    """materials by name for mesh m; built only when asked for"""
    pts = G.edge_points(m); tr = [cKDTree(p) if len(p) else None for p in pts]; st = list(marks); P, W = M.paint, M.wood
    D = {'brodie': lambda: P(tr, c_(0.262, 0.248, 0.165), c_(0.20, 0.14, 0.095), st=st), 'stahl': lambda: P(tr, c_(0.268, 0.266, 0.215), c_(0.20, 0.145, 0.105), st=st), 'khaki': lambda: P(tr, M.KHAKI, st=st), 'feld': lambda: P(tr, M.FELD, st=st), 'green': lambda: P(tr, c_(0.190, 0.194, 0.138), st=st), 'black': lambda: P(tr, c_(0.085, 0.085, 0.082), st=st), 'white': lambda: P(tr, c_(0.47, 0.455, 0.405), st=st),
         'mwgrey': lambda: P(tr, c_(0.245, 0.245, 0.215), st=st), 'buff': lambda: P(tr, c_(0.355, 0.300, 0.165), c_(0.20, 0.16, 0.12), st=st), 'drab': lambda: P(tr, c_(0.300, 0.275, 0.205), st=st), 'bluegrey': lambda: P(tr, c_(0.225, 0.245, 0.250), st=st), 'enamel': lambda: P(tr, c_(0.40, 0.395, 0.365), c_(0.07, 0.075, 0.09), st=st), 'cream': lambda: P(tr, c_(0.46, 0.42, 0.29), st=st), 'red': lambda: P(tr, c_(0.300, 0.085, 0.060), st=st),
         'iron': lambda: M.park(tr, c_(0.155, 0.150, 0.142), 0.0, 0.45), 'dark': lambda: M.marked(M.park(tr, c_(0.19, 0.19, 0.18), 0.05, 0.6), st), 'steel': lambda: M.park(tr, c_(0.250, 0.245, 0.235), 0.08, 0.75), 'brass': lambda: M.marked(M.alloy(tr, c_(0.42, 0.345, 0.205), c_(0.21, 0.165, 0.100), 0.38), st), 'bright': lambda: M.alloy(tr, c_(0.43, 0.355, 0.215), c_(0.24, 0.19, 0.115), 0.36), 'copper': lambda: M.alloy(tr, c_(0.45, 0.30, 0.21), c_(0.24, 0.165, 0.12)), 'alu': lambda: M.alloy(tr, c_(0.42, 0.42, 0.41), c_(0.25, 0.25, 0.24), 0.42),
         'burnt': lambda: burnt(tr), 'embers': lambda: embers(tr), 'tin': lambda: tinplate(tr), 'galv': lambda: tinplate(tr, c_(0.315, 0.325, 0.325), 0.3), 'glass': lambda: glass(tr), 'bfelt': lambda: M.plain(tr, c_(0.225, 0.190, 0.150), 0.96, 0.006, 9.0, 0.7), 'navy': lambda: P(tr, c_(0.085, 0.105, 0.155), c_(0.07, 0.07, 0.075)), 'navy2': lambda: P(tr, c_(0.090, 0.115, 0.170), c_(0.07, 0.07, 0.075)), 'cork': lambda: M.plain(tr, c_(0.265, 0.20, 0.135), 0.85, 0.03, 4.0), 'stew': lambda: M.plain(tr, c_(0.19, 0.115, 0.062), 0.35, 0.10, 1.4, 0.0), 'cook': lambda: P(tr, c_(0.105, 0.108, 0.105), c_(0.15, 0.13, 0.115)), 'grip': lambda: W(tr, c_(0.29, 0.185, 0.115), c_(0.15, 0.095, 0.06), c_(0.22, 0.165, 0.12), weather=0.15, gloss=0.55), 'gcard': lambda: M.plain(tr, c_(0.255, 0.270, 0.245), 0.7, 0.005), 'laid2': lambda: M.laid(tr, c_(0.13, 0.115, 0.095), 0.35), 'cable': lambda: M.plain(tr, c_(0.070, 0.064, 0.056), 0.55, 0.01),
         'flame': lambda: (lambda c: cb(np.tile(c_(0.95, 0.66, 0.26), (c.n, 1)), 0.9, 0, 0, c.n)), 'plate': lambda: imaged(tr, pics, P(tr, c_(0.115, 0.113, 0.103), c_(0.125, 0.105, 0.09)), rough=0.5, dirt=0.3), 'rule': lambda: imaged(tr, pics, M.plain(tr, c_(0.30, 0.24, 0.14), 0.55, 0.004), dirt=0.3), 'card': lambda: M.plain(tr, c_(0.20, 0.185, 0.145), 0.8, 0.01), 'linen': lambda: M.canvas(tr, c_(0.44, 0.41, 0.33)), 'tea': lambda: (lambda c: cb(np.tile(c_(0.115, 0.060, 0.030), (c.n, 1)), 0.08, 0, 0, c.n)), 'lens': lambda: M.plain(tr, c_(0.115, 0.120, 0.095), 0.12, 0.0, 2.0, 0.3), 'gleather': lambda: M.plain(tr, c_(0.255, 0.225, 0.175), 0.72, 0.03, 2.0, 0.6), 'mirror': lambda: mirror(tr), 'water': lambda: water(tr), 'void': lambda: M.void(tr), 'soot': lambda: M.plain(tr, c_(0.060, 0.055, 0.050), 0.92, 0.02),
         'oak': lambda: W(tr, c_(0.31, 0.24, 0.165), c_(0.155, 0.115, 0.08), c_(0.27, 0.25, 0.215), weather=0.5, st=st), 'pine': lambda: W(tr, c_(0.365, 0.285, 0.190), c_(0.19, 0.14, 0.095), c_(0.30, 0.275, 0.235), weather=0.5, st=st), 'log': lambda: W(tr, c_(0.28, 0.21, 0.14), c_(0.13, 0.095, 0.065), c_(0.245, 0.225, 0.19), weather=0.55), 'ash': lambda: W(tr, c_(0.40, 0.30, 0.19), c_(0.24, 0.17, 0.105), c_(0.30, 0.265, 0.215), weather=0.3, gloss=0.35),
         'pwood': lambda: W(tr, c_(0.34, 0.265, 0.18), c_(0.18, 0.135, 0.09), c_(0.28, 0.26, 0.22), weather=0.4, coat=c_(0.255, 0.245, 0.185), st=st), 'gwood': lambda: W(tr, c_(0.34, 0.265, 0.18), c_(0.18, 0.135, 0.09), c_(0.28, 0.26, 0.22), weather=0.4, coat=c_(0.250, 0.262, 0.225), st=st), 'mahog': lambda: W(tr, c_(0.30, 0.165, 0.095), c_(0.15, 0.080, 0.050), c_(0.25, 0.19, 0.145), weather=0.15, gloss=0.6, st=st), 'dwood': lambda: W(tr, c_(0.2, 0.15, 0.1), c_(0.1, 0.075, 0.05), c_(0.15, 0.13, 0.1), weather=0.3),
         'bark': lambda: bark(tr), 'rope': lambda: M.laid(tr, c_(0.36, 0.30, 0.205), 0.5), 'cord': lambda: M.plain(tr, c_(0.19, 0.16, 0.115), 0.95, 0.02, 5.0, 0.8), 'wire': lambda: M.park(tr, c_(0.17, 0.155, 0.14), 0.0, 0.5), 'leather': lambda: M.marked(M.plain(tr, c_(0.175, 0.110, 0.066), 0.66, 0.02, 3.0, 0.6), st), 'oilcloth': lambda: M.plain(tr, c_(0.085, 0.082, 0.075), 0.50, 0.012, 3.0, 0.5), 'rubber': lambda: M.plain(tr, c_(0.080, 0.078, 0.076), 0.72, 0.008, 4.0, 0.7), 'ebonite': lambda: M.plain(tr, c_(0.052, 0.049, 0.047), 0.34, 0.004, 4.0, 0.5, worn=c_(0.13, 0.115, 0.10)), 'wax': lambda: M.plain(tr, c_(0.47, 0.435, 0.34), 0.42, 0.02, 2.0, 0.4), 'mudk': lambda: M.plain(tr, c_(0.205, 0.170, 0.130), 0.62, 0.10, 0.9, 0.0),
         'mills': lambda: mills(tr), 'khcloth': lambda: M.marked(web(tr, c_(0.300, 0.265, 0.175)), st), 'webk': lambda: web(tr, c_(0.295, 0.265, 0.185), 0.13), 'webg': lambda: web(tr, c_(0.225, 0.195, 0.160), 0.13), 'rcard': lambda: M.plain(tr, c_(0.270, 0.105, 0.080), 0.82, 0.008, 5.0, 0.9), 'gcloth': lambda: web(tr, c_(0.245, 0.250, 0.215)), 'felt': lambda: M.plain(tr, c_(0.255, 0.235, 0.175), 0.96, 0.006, 9.0, 0.7), 'burlap': lambda: web(tr, c_(0.300, 0.240, 0.155), 0.34), 'wicker': lambda: weave(tr), 'stone': lambda: M.marked(ceramic(tr), st), 'paper': lambda: paper(tr, img), 'sheet': lambda: imaged(tr, pics, M.canvas(tr, c_(0.44, 0.41, 0.33)), dirt=0.45), 'board': lambda: imaged(tr, pics, W(tr, c_(0.335, 0.26, 0.175), c_(0.17, 0.125, 0.085), c_(0.28, 0.255, 0.22), weather=0.5), grain=True),
         'thread': lambda: M.thread(tr), 'cordw': lambda: M.laid(tr, c_(0.12, 0.115, 0.105), 0.4), 'braid': lambda: M.laid(tr, c_(0.16, 0.13, 0.085), 0.25), 'wick': lambda: M.plain(tr, c_(0.10, 0.085, 0.07), 0.95)}
    return {n: D[n]() for n in sorted({c['mat'] for c in m.charts})}


def mills(tr):
    """shellacked cast iron of a Mills bomb: 8 by 5 segments cut by deep grooves on a turned chart (u round it, v up it)"""
    b = M.park(tr, c_(0.088, 0.076, 0.064), 0.16, 0.35)
    def sh(ctx):
        o = b(ctx); w = np.array([[c['w'], c['h']] for c in ctx.chart_info], np.float32)[ctx.chart]; u, v = ctx.S[:, 0] / w[:, 0] * 8, ctx.S[:, 1] / w[:, 1] * 5; body = w[:, 1] > 2.0
        d = np.minimum(np.abs(u - np.round(u)) * w[:, 0] / 8, np.abs(v - np.round(v)) * w[:, 1] / 5); g = smoothstep(0.17, 0.05, d) * body; o['height'] = o['height'] - 0.13 * g; o['color'] = mix(o['color'], c_(0.045, 0.036, 0.028), g * 0.8); o['rough'] = o['rough'] + 0.25 * g; o['metal'] = o['metal'] * (1 - g); return o
    return sh


def bark(tr):
    """a pole with most of its bark left on: long furrows along z"""
    def sh(ctx):
        s = M.S(ctx, tr); r = ridged(s.x * 1.1, s.y * 1.1, s.z * 0.14, 4, seed=421); f = smoothstep(0.35, 0.95, r); col = mix(np.tile(c_(0.215, 0.175, 0.135), (s.n, 1)) * (1 + 0.2 * s.mid[:, None]), c_(0.085, 0.066, 0.050), f); b = smoothstep(0.18, 0.30, s.f(0.10, 3, 422) + 0.1 * s.mid); col = mix(col, c_(0.29, 0.225, 0.15) * (1 + 0.12 * s.f(2.0, 2, 423)[:, None]), b); g = smoothstep(0.1, 0.5, s.f(0.2, 3, 424)); col = mix(col, c_(0.15, 0.165, 0.10), g * 0.35)
        return M.finish(s, col, 0.9 + 0 * s.x, np.zeros(s.n, np.float32), (-0.22 * f) * (1 - b) - 0.05 * b, 0.4)
    return sh


def stitch(o, u, v=None, col=(0.40, 0.35, 0.24), w=0.09, pitch=0.22, n=(0, 1, 0)):
    """a row of stitches from o along u on a face looking along n: an entry for marks"""
    o, u, n = (np.asarray(a, float) for a in (o, u, n)); L = np.linalg.norm(u); v = np.cross(n, u / L) * w; W = max(8, int(L * 60)); q = (np.arange(W) / W * L / pitch) % 1; im = np.zeros((9, W), np.float32); im[2:7] = (q < 0.6); return dict(o=o, u=u, v=v, img=im, color=col, t=0.3)


def comb(o, u, v, n=8, t=0.12):
    """finger joint at a box corner: u across the corner's width, v up the edge"""
    im = np.zeros((n * 24, 32), np.float32)
    for i in range(n): im[i * 24:i * 24 + 2] = 1; im[i * 24:i * 24 + 24] = np.maximum(im[i * 24:i * 24 + 24], 0.38 * (i % 2))
    return dict(o=np.asarray(o, float), u=np.asarray(u, float), v=np.asarray(v, float), img=im, color=(0.095, 0.07, 0.05), t=t)


# ---------------------------------------------------------------- specs and shared atlases
def cube(x0, y0, z0, x1, y1, z1): return [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]


def spec(build, atlas, size, hulls=(), views=(), box=None, marks=(), img=(), pics=(), surface='metal', drop=(0.0, 0.45, 1.6, 4.0), res=0.3, ground=0.0, q=1.0, inf=''):
    old = G.Kit.q; G.Kit.q = q
    try: ms = G.lods(build, 4, drop)
    finally: G.Kit.q = old
    for i, m in enumerate(ms): assert np.isfinite(m.V).all() and np.isfinite(m.N).all(), 'LOD %d of %s has NaN' % (i, build.__name__)
    if box is not None:
        fit(ms, *box); a, s, lo = ms[0].fit; marks = [dict(m, o=(np.asarray(m['o']) - a) * s + lo, u=np.asarray(m['u']) * s, v=np.asarray(m['v']) * s) for m in marks]
    return dict(lods=ms, lod_thresholds=LOD_T, atlas=atlas, size=size, ground=ground, metal=True, shaders=mats(ms[0], marks, img, pics), stock={}, surface=surface, hulls=[np.array(h, float) for h in hulls], res=res, views=list(views), info=inf)


def key_of(specs):
    h = hashlib.md5()
    for n, s in specs:
        m = s['lods'][0]
        for a in (m.V, m.T, m.F, m.FC, m.FP): h.update(np.ascontiguousarray(np.round(a, 4)).tobytes())
        h.update(repr([n, s['size']] + [sorted((k, str(v)) for k, v in c.items()) for c in m.charts + m.parts]).encode())
    for f in ('tw_gunmat.py', 'tw_kit.py', 'p_trenchkit.py', 'p_trenchkit_new.py'):
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), f)
        if os.path.exists(p) and (f[:2] == 'tw' or any(s.get('art') for _, s in specs)): h.update(open(p, 'rb').read())
    return h.hexdigest()[:12]


def shade(mk, ra, f):
    """bake.masks for one prop: parts that are repeated share their texels, so they are shaded by themselves alone (no pile, no ground), everything else by the whole prop.
    f scales the reach of the shade to the prop's size; ra is bake.rasterise, wrapped to know which texel belongs to which chart"""
    got = {}
    def rast(*a): got['r'] = ra(*a); return got['r']
    def only(m, k): q = geo.Mesh(); q.V, q.N, q.T, q.F, q.FC, q.FP, q.charts, q.parts = m.V, m.N, m.T, m.F[k], m.FC[k], m.FP[k], m.charts, m.parts; u = np.unique(q.F); r = np.zeros(len(m.V), np.int64); r[u] = np.arange(len(u)); q.V, q.N, q.T, q.F = m.V[u], m.N[u], m.T[u], r[q.F]; return q
    def masks(m, P, N, res=1.0, ground=None, scales=None):
        w = dict(res=res, scales=tuple(f * v for v in (1.5, 3, 6, 12, 20))); lo, hi = np.full(len(m.charts), 1 << 40), np.full(len(m.charts), -1); np.minimum.at(lo, m.FC, m.ID); np.maximum.at(hi, m.FC, m.ID); rep = hi > lo; fc = got['r'][0]; t = rep[m.FC[fc[fc >= 0]]]
        out = mk(m, P, N, ground=ground, **w)
        if t.any(): o2 = mk(only(m, rep[m.FC] & (m.ID == hi[m.FC])), P[t], N[t], ground=None, **w); [a.__setitem__(t, b) for a, b in zip(out, o2)]
        return out
    return rast, masks


def settle(build, lo, hi, key, q=1.0, n=9):
    """move the loose pieces of a scatter (build places them through at_(key, p)) until the whole fills the box lo..hi in x and y: nothing gets stretched"""
    s, o = np.ones(2), np.zeros(2); lo, hi = np.asarray(lo[:2], float), np.asarray(hi[:2], float); G.Kit.q = q
    for _ in range(n):
        SPREAD[key] = (s, o); k = G.Kit(1); build(k); V = np.vstack(k.V)[:, :2]; a, b = V.min(0), V.max(0); s = np.clip(s * (1 + 0.8 * ((hi - lo) - (b - a)) / (hi - lo)), 0.4, 2.0); o = o + 0.8 * ((lo + hi) - (a + b)) / 2
    G.Kit.q = 1.0; SPREAD[key] = (s, o)


SPREAD = {}


def at_(key, p): s, o = SPREAD.get(key, (1, 0)); return np.r_[np.asarray(p[:2], float) * s + o, p[2]]


def bake_shared(specs, size, fill=0.80, verbose=True):
    """specs: [(name, spec)] -> (baked dict of one atlas, {name: rects}). Each prop is shaded by itself (own shade, own dirt), then laid into its part of the atlas"""
    charts = []; at = {}
    for n, s in specs: at[n] = (len(charts), len(charts) + len(s['lods'][0].charts)); charts += s['lods'][0].charts
    d, rects = bake.pack(charts, size, fill); out = None; keep = bake.pack; mk = bake.masks; ra = bake.rasterise
    try:
        for n, s in specs:
            a, b = at[n]; bake.pack = lambda ch, sz, fl: (d, rects[a:b]); lo, hi = s['lods'][0].bounds(); f = float(np.clip(np.linalg.norm(hi - lo) / 45, 0.3, 1))
            bake.rasterise, bake.masks = shade(mk, ra, f)
            r = bake.bake(s['lods'][0], dict(s['shaders']), size=size, res=s['res'], ground=s['ground'], verbose=False)
            if out is None: out = {k: np.zeros_like(r[k]) for k in ('color', 'normal', 'rough', 'metal', 'ao')}; mask = np.zeros((size, size), bool)
            k0 = r['mask']; mask |= k0
            for k in out: out[k][k0] = r[k][k0]
            c = (r['color'][k0] ** 2.2).mean(0) ** (1 / 2.2); s['mean'] = c
            if verbose: print('  %-16s mean colour sRGB %d %d %d, %.0f px/u' % ((n,) + tuple((c * 255).round().astype(int)) + (d,)))
    finally: bake.pack = keep; bake.masks = mk; bake.rasterise = ra
    v = list(out); q = bake.dilate(mask, *[out[k] for k in v]); return dict(zip(v, q)), {n: rects[a:b] for n, (a, b) in at.items()}


CACHE = os.path.join(os.environ.get('TW_KITCACHE', tempfile.gettempdir()), 'tw_kitcache'); _S = {}


def shared(atlas, specs, size):
    """bake_shared with a cache on disk, keyed by the meshes and the material code"""
    k = (atlas, size, key_of(specs))
    if k not in _S:
        os.makedirs(CACHE, exist_ok=True); p = os.path.join(CACHE, '%s_%d_%s.pkl' % k)
        if os.path.exists(p): b, r, mn = pickle.load(open(p, 'rb'))
        else:
            t = time.time(); b, r = bake_shared(specs, size); b = {q: a.astype(np.float16) for q, a in b.items()}; mn = {n: s['mean'] for n, s in specs}; pickle.dump((b, r, mn), open(p, 'wb')); print('  atlas %s %d: %.0f s' % (atlas, size, time.time() - t))
        for n, s in specs: s['mean'] = mn[n]
        _S[k] = ({q: a.astype(np.float32) for q, a in b.items()}, r)
    return _S[k]


def build_shared(name, s, out, root, tag=''):
    """build_prop.build for a prop of a shared atlas: textures and material once per atlas, meshes and vmdl per prop"""
    import modelio, build_prop, p_trenchkit as K
    t = time.time(); at = s['atlas']; sp = K.group(at); size = K.ATLAS[at]; b, rects = shared(at, sp, size); s = dict(sp)[name]
    rel = 'models/%s/%s' % (root, name); mr = 'materials/models/%s/kit' % root; os.makedirs(os.path.join(out, rel), exist_ok=True); vm = '%s/%s.vmat' % (mr, at)
    if ('w', at, out) not in _S: _S[('w', at, out)] = 1; modelio.write_vmat(out, vm, modelio.write_textures(out, mr, at, b, metal=True), comment='%s%s (procedural, AI-generated)' % (tag + ' ' if tag else '', at))
    ms = []; hn = []
    for i, m in enumerate(s['lods']): ms.append('%s_lod%d' % (name, i)); build_prop.write_multi_smd(os.path.join(out, rel, ms[-1] + '.smd'), m, bake.atlas_uv(m, rects[name], size), [(at, np.ones(len(m.F), bool))])
    for i, p in enumerate(s['hulls']): hn.append('%s_hull%d' % (name, i)); modelio.write_hull_smd(os.path.join(out, rel, hn[-1] + '.smd'), [p])
    open(os.path.join(out, rel, name + '.vmdl'), 'w', newline='\n').write(modelio.vmdl_text(name, rel, ms, [(at + '.vmat', vm)], hn, surface=s['surface'], lod_thresholds=s['lod_thresholds']))
    lo, hi = s['lods'][0].bounds(); info = dict(model='%s/%s.vmdl' % (rel, name), tris=[len(m.F) for m in s['lods']], mins=lo.round(1).tolist(), maxs=hi.round(1).tolist()); print('%s: tris %s bounds %s..%s atlas %s %.1fs' % (name, info['tris'], info['mins'], info['maxs'], at, time.time() - t)); return info
