"""Set pieces for mv_vignette's story clusters (round 7 job C, PLAN_R7 item 3): the small things that say what men were doing at a spot,
merged into one model per story (one prop, no fade, LODs), so a scene costs one draw instead of twenty.

Frame of every vg_* set: the origin is on the ground at the foot of what it stands against, +x points away from that wall, y runs along
it; nothing is behind x = 0 unless its docstring says so. The bulky bodies (crates, drums, cots) are NOT in the sets: they are the
map's own kit, moved there by mv_vignette with the offsets of its table, and things here lie on their tops (ammo_crate 14 u, two 28 u,
drum 34 u, cot 18 u). The sets have no collision. vg_ruck, vg_ruck_t and vg_can are single props that stand in for the old rucksack /
ammo_can where a vignette moves one (same size, one hull box).
LODs: build() below makes them from LOD0 with tools/lod_decimate.py.        python p_vignette.py [name ...] [--preview]
AI-generated (Claude) for skink52. Not seen in game."""
import os, sys, math
import numpy as np
import geo
import mv_geo as MG
import mv_shaders as M
import shaders as S
import sculpt as SC
import p_sandbag
from noise import fbm, smoothstep

c3 = S._c
R = geo.rot


# ---------------------------------------------------------------- shaders of our own
def _camo(ctx):
    """leaf camouflage cloth (helmet covers, a poncho liner)"""
    out = _cl((0.33, 0.36, 0.22), 1.5, 0.4)(ctx); P = ctx.P; col = out['color']
    for k, (f, lim, c) in enumerate(((0.33, 0.10, c3(0.20, 0.15, 0.10)), (0.40, 0.16, c3(0.17, 0.22, 0.11)), (0.62, 0.30, c3(0.06, 0.07, 0.05)))):
        n = fbm(P[:, 0] * f + k * 7.1, P[:, 1] * f, P[:, 2] * f, 3, seed=610 + k)
        col = S.mix(col, c * (0.75 + 0.5 * out['color'].mean(1)[:, None] / 0.30), smoothstep(lim, lim + 0.04, n))
    out['color'] = np.clip(col, 0, 1); return out


def _cl(c, mud=2.0, st=0.6):
    """plain cloth: creases, damp stains, mud at the foot. No thread weave: at the sets' 6-12 px a unit S.canvas's 0.3-u weave aliases into speckle"""
    def f(ctx):
        P = ctx.P; n = fbm(P[:, 0] * 0.05, P[:, 1] * 0.05, P[:, 2] * 0.05, 4, seed=601); w = fbm(P[:, 0] * 0.22, P[:, 1] * 0.22, P[:, 2] * 0.22, 3, seed=602); cr = np.abs(fbm(P[:, 0] * 0.13 + 5.0, P[:, 1] * 0.13, P[:, 2] * 0.13, 3, seed=603)); b = c3(*c)
        col = b * (0.93 + 0.20 * w[:, None]); col = S.mix(col, b * 0.62, smoothstep(0.05, 0.6, n) * st); k = 1.0 - smoothstep(0.015, 0.07, cr); col = S.mix(col, b * 0.70, 0.35 * k)
        col, rough, h, _ = S.mud_layer(ctx, col, np.full(ctx.n, 0.9, np.float32), 0.10 * w - 0.12 * k, top=mud, amount=0.7, splash=0.4)
        return dict(color=np.clip(S.ao_tint(col, ctx, 0.55), 0, 1), rough=rough, height=h)
    return f


def _straw(ctx):
    """bound rice straw: stalks along the sheaf"""
    u, v = ctx.S[:, 0], ctx.S[:, 1]; n = fbm(u * 2.4, v * 0.07, 0.0 * u, 3, seed=691); m = fbm(ctx.P[:, 0] * 0.1, ctx.P[:, 1] * 0.1, ctx.P[:, 2] * 0.1, 3, seed=692)
    col = S.mix(c3(0.36, 0.28, 0.14), c3(0.66, 0.56, 0.34), np.clip(0.5 + 0.9 * n, 0, 1)) * (0.92 + 0.2 * m[:, None])
    return dict(color=np.clip(S.ao_tint(col, ctx, 0.5), 0, 1), rough=np.full(ctx.n, 0.92, np.float32), height=0.10 * n)


def _paper(ctx):
    n = fbm(ctx.P[:, 0] * 0.9, ctx.P[:, 1] * 0.9, ctx.P[:, 2] * 0.9, 3, seed=621)
    col = c3(0.66, 0.63, 0.54) * (0.86 + 0.16 * n[:, None])
    return dict(color=np.clip(S.ao_tint(col, ctx, 0.4), 0, 1), rough=np.full(ctx.n, 0.85, np.float32), height=0.02 * n)


def _map(ctx):
    """a 1:50,000 sheet under acetate: contour lines, a river, grid, a grease-pencil line"""
    s_, t_ = ctx.S[:, 0], ctx.S[:, 1]; h = fbm(s_ * 0.07 + 3.0, t_ * 0.07, 0.0 * s_, 4, seed=631)
    col = np.tile(c3(0.62, 0.65, 0.48), (ctx.n, 1)); col = S.mix(col, c3(0.42, 0.55, 0.33), smoothstep(-0.1, 0.35, h))
    ln = np.abs(((h * 11.0) % 1.0) - 0.5); col = S.mix(col, c3(0.42, 0.28, 0.16), 0.75 * smoothstep(0.40, 0.48, ln))
    rv = np.abs(fbm(s_ * 0.05 + 11.0, t_ * 0.05, 0.0 * s_, 3, seed=632)); col = S.mix(col, c3(0.20, 0.38, 0.56), 1.0 - smoothstep(0.03, 0.05, rv))
    gr = np.minimum(np.abs((s_ % 4.0) - 2.0), np.abs((t_ % 4.0) - 2.0)); col = S.mix(col, c3(0.12, 0.12, 0.14), 0.6 * (1.0 - smoothstep(0.05, 0.10, gr)))
    rd = np.abs(t_ - (0.30 * t_.max() + 0.45 * s_ + 2.5 * np.sin(s_ * 0.35))); col = S.mix(col, c3(0.60, 0.10, 0.08), 1.0 - smoothstep(0.16, 0.28, rd))
    return dict(color=np.clip(col, 0, 1), rough=np.full(ctx.n, 0.35, np.float32), height=np.zeros(ctx.n, np.float32))


def _cross(ctx):
    """canvas bag with a white disc and a red cross in the middle of each big face"""
    out = _cl((0.34, 0.35, 0.22), 1.0, 0.5)(ctx); u, v = ctx.S[:, 0], ctx.S[:, 1]; col = out['color']
    for c in np.unique(ctx.chart):
        s_ = ctx.chart == c
        if u[s_].max() - u[s_].min() < 8 or v[s_].max() - v[s_].min() < 5: continue
        uu = u[s_] - (u[s_].min() + u[s_].max()) / 2; vv = v[s_] - (v[s_].min() + v[s_].max()) / 2; k = col[s_]
        k = S.mix(k, c3(0.70, 0.68, 0.62), 1.0 - smoothstep(2.7, 2.9, np.hypot(uu, vv)))
        cr = (np.minimum(np.abs(uu), np.abs(vv)) < 0.62) & (np.maximum(np.abs(uu), np.abs(vv)) < 1.9); k[cr] = c3(0.55, 0.08, 0.07); col[s_] = k
    out['color'] = col; return out


def _soil(ctx):
    """fresh-dug valley soil: damp red-brown clods"""
    P = ctx.P; n = fbm(P[:, 0] * 0.22, P[:, 1] * 0.22, P[:, 2] * 0.22, 4, seed=641); m = fbm(P[:, 0] * 0.9, P[:, 1] * 0.9, P[:, 2] * 0.9, 3, seed=642)
    col = S.mix(c3(0.215, 0.175, 0.135), c3(0.35, 0.285, 0.22), smoothstep(-0.35, 0.5, n + 0.5 * m)); col = S.mix(col, c3(0.155, 0.125, 0.095), smoothstep(0.25, 0.6, -m))
    return dict(color=np.clip(S.ao_tint(col, ctx, 0.6), 0, 1), rough=np.full(ctx.n, 0.93, np.float32), height=0.25 * n + 0.18 * m)


def _alu(ctx):
    n = fbm(ctx.P[:, 0] * 0.6, ctx.P[:, 1] * 0.6, ctx.P[:, 2] * 0.6, 3, seed=651); col = c3(0.42, 0.42, 0.40) * (0.86 + 0.24 * n[:, None])
    col, rough, h, _ = S.mud_layer(ctx, col, np.full(ctx.n, 0.52, np.float32), 0.03 * n, top=1.5, amount=0.5, splash=0.3)
    return dict(color=np.clip(S.ao_tint(col, ctx, 0.5), 0, 1), rough=rough, height=h)


def _flat(c, rough=0.8, k=0.18):
    def f(ctx):
        n = fbm(ctx.P[:, 0] * 0.8, ctx.P[:, 1] * 0.8, ctx.P[:, 2] * 0.8, 3, seed=661)
        return dict(color=np.clip(S.ao_tint(c3(*c) * (1.0 - k / 2 + k * n[:, None]), ctx, 0.45), 0, 1), rough=np.full(ctx.n, rough, np.float32), height=0.03 * n)
    return f


def _brass(ctx):
    """fired and stored cartridge brass: duller and browner than S.brass, which reads as gold in a heap"""
    out = S.brass(ctx); n = fbm(ctx.P[:, 0] * 0.35, ctx.P[:, 1] * 0.35, ctx.P[:, 2] * 0.35, 3, seed=655); k = c3(0.74, 0.70, 0.66) * (0.88 + 0.3 * n[:, None])
    out['color'] = np.clip(np.asarray(out['color']) * k + 0.02, 0, 1); return out


def _shot(ctx): return S.painted_steel(ctx, c3(0.24, 0.26, 0.16), chip=0.2, mud_top=1.0)


def _mat(ctx):
    """woven reed mat: strands along v, a darker selvedge"""
    u, v = ctx.S[:, 0], ctx.S[:, 1]; n = fbm(u * 0.25, v * 0.05, 0.0 * u, 3, seed=671); st = 0.5 + 0.5 * np.cos(u * 2 * np.pi / 0.55); wv = 0.5 + 0.5 * np.cos(v * 2 * np.pi / 3.1)
    col = S.mix(c3(0.43, 0.35, 0.20), c3(0.58, 0.49, 0.31), np.clip(0.5 + 0.7 * n, 0, 1)) * (0.80 + 0.22 * st[:, None]) * (0.93 + 0.09 * wv[:, None])
    e = np.minimum(np.minimum(u - u.min(), u.max() - u), np.minimum(v - v.min(), v.max() - v)); col = S.mix(col, c3(0.33, 0.20, 0.13), (1.0 - smoothstep(1.2, 1.5, e)) * 0.8)
    return dict(color=np.clip(col, 0, 1), rough=np.full(ctx.n, 0.86, np.float32), height=0.04 * st)


def _rice(ctx):
    """unhusked paddy spread out to dry: gold grains, thin spots"""
    P = ctx.P; n = fbm(P[:, 0] * 0.12, P[:, 1] * 0.12, 0.0 * P[:, 0], 3, seed=681); g = fbm(P[:, 0] * 2.7, P[:, 1] * 2.7, P[:, 2] * 2.7, 2, seed=682)
    col = S.mix(c3(0.48, 0.36, 0.16), c3(0.68, 0.54, 0.28), np.clip(0.5 + 0.8 * g, 0, 1)) * (0.92 + 0.15 * n[:, None])
    return dict(color=np.clip(S.ao_tint(col, ctx, 0.3), 0, 1), rough=np.full(ctx.n, 0.9, np.float32), height=0.12 * g)


def _shaders():
    import p_base, p_village
    d = dict(p_village._sh()); d.update(p_base._sh())
    d.update(brass=_brass, camo=_camo, paper=_paper, map=_map, cross=_cross, soil=_soil, alu=_alu, shot=_shot, mat=_mat, card=M.cardboard, grain=_rice, bam=M.bamboo, straw_b=_straw, seat=_cl((0.31, 0.34, 0.24), 1.0, 0.5), tent=_cl((0.27, 0.29, 0.21), 0.5, 0.5),
             od_cloth=_cl((0.27, 0.29, 0.18)), od_dark=_cl((0.20, 0.22, 0.14)), nva_cloth=_cl((0.36, 0.36, 0.22)), web=_cl((0.40, 0.38, 0.26), 1.0), towel=_cl((0.36, 0.41, 0.28), 0.5, 0.3),
             blanket=_cl((0.26, 0.25, 0.20), 1.0, 0.3), white=_cl((0.60, 0.58, 0.52), 0.6, 0.35), sack=_cl((0.52, 0.45, 0.33), 1.5, 0.5), net=_cl((0.30, 0.33, 0.27), 0.5, 0.4),
             black=_flat((0.055, 0.055, 0.055), 0.6), plastic=_flat((0.075, 0.08, 0.075), 0.5), leather=_flat((0.15, 0.115, 0.085), 0.6), yellow=_flat((0.55, 0.45, 0.12), 0.6),
             red=_flat((0.42, 0.09, 0.07), 0.45), enamel=_flat((0.55, 0.57, 0.53), 0.35, 0.1), glassb=_flat((0.44, 0.42, 0.33), 0.2), tin=_flat((0.36, 0.35, 0.31), 0.45), dark=_flat((0.03, 0.03, 0.03), 0.9),
             straw_s=_flat((0.56, 0.47, 0.28), 0.9, 0.35), potato=_flat((0.40, 0.30, 0.19), 0.9), fibre=_flat((0.13, 0.12, 0.10), 0.75))
    return d


# ---------------------------------------------------------------- parts (each at its own origin, on z = 0)
_N = [0]
def fr(**k): _N[0] += 1; return geo.frame(seed=900 + _N[0] * 13, **k)
def at(m, x=0, y=0, z=0, yaw=0, pitch=0, roll=0, s=1.0): return m.transform(geo.euler(yaw, pitch, roll), (x, y, z), s)
def cyl(a, b, r, mat, sides=8, p=None, r1=None, caps=True): return MG.cyl(a, b, r, mat, p or fr(), sides=sides, r1=r1, caps=caps)
def bx(x0, y0, z0, x1, y1, z1, mat, p=None, r=0.3): return MG.box(x0, y0, z0, x1, y1, z1, mat, p or fr(), r=r)
def lathe(prof, mat, sides=12, p=None): return geo.lathe(prof, sides=sides, mat=mat, part=p or fr())


def grp(*ms):
    o = geo.Mesh()
    for m in ms: o.add(m)
    return o


def lay(m, z=0.0):
    """drop a turned part onto z"""
    m.V[:, 2] += z - m.V[:, 2].min(); return m


def _up(m):
    if m.face_normals()[:, 2].sum() < 0: m.F = m.F[:, ::-1]
    m.recompute_normals(angle=80); return m


def ground_cloth(w, d, mat, seed, amp=0.7, n=10, z=0.35):
    """a sheet lying on the ground, x 0..d, y +-w/2, rumpled, corners not square"""
    rng = np.random.RandomState(seed); U, V = np.meshgrid(np.linspace(0, 1, n + 1), np.linspace(-0.5, 0.5, n + 1), indexing='ij')
    X = U * d + rng.uniform(-3, 3) * V + 1.6 * fbm(U * 3, V * 3, 0 * U + seed, 2, seed=seed % 97); Y = V * w + rng.uniform(-3, 3) * (U - 0.5) + 1.6 * fbm(U * 3 + 9, V * 3, 0 * U + seed, 2, seed=seed % 89)
    e = np.minimum(np.minimum(U, 1 - U), 0.5 - np.abs(V)); Z = z + amp * np.clip(fbm(X * 0.09, Y * 0.09, 0 * X + seed * 1.3, 3, seed=seed % 83) + 0.25, 0, 1.2) * np.clip(e * 9, 0.15, 1)
    return _up(MG.sheet(np.stack([X, Y, Z], -1), mat, fr(), double=False))


def _inward(m):
    """wind an inner skin so it shows from inside / below"""
    c = m.V[m.F].mean(1); o = np.array([0, 0, c[:, 2].min() - 1.0])
    if np.einsum('ij,ij->i', m.face_normals(), c - o).sum() > 0: m.F = m.F[:, ::-1]
    return m


def helmet(cover='camo', up=False):
    """M1 helmet with its cover (dome up), or upturned (the liner shows)"""
    m = lathe([(5.9, 0.35), (5.45, 1.0), (5.25, 2.4), (4.9, 4.4), (4.0, 6.0), (2.4, 6.9), (0, 7.1)], cover, 14)
    m.add(_inward(lathe([(5.8, 0.33), (5.0, 1.2), (4.5, 3.8), (3.0, 5.8), (0, 6.5)], 'dark' if not up else 'od_dark', 12))); m.add(lathe([(5.46, 1.5), (5.5, 2.3), (5.2, 2.4)], 'od_dark', 14))
    m.V[:, 0] *= 1.13; m.V[:, 1] *= 0.94
    if up: m.transform(R('x', 180), (0, 0, 7.2))
    m.recompute_normals(angle=60); return lay(m)


def pith():
    m = lathe([(7.6, 0.2), (6.4, 1.1), (4.7, 1.9), (4.6, 3.4), (4.0, 5.3), (2.4, 6.5), (0, 6.9)], 'nva_cloth', 14); m.add(_inward(lathe([(7.55, 0.18), (6.3, 0.9), (4.5, 1.6)], 'dark', 12))); m.V[:, 0] *= 1.12; m.recompute_normals(angle=50); return m


def non_la(): m = lathe([(9.6, 0.1), (6.3, 3.0), (3.0, 5.9), (0.3, 8.0), (0, 8.1)], 'straw_s', 16); m.add(lathe([(9.65, 0.0), (9.75, 0.35), (9.4, 0.5)], 'bam', 16)); return m


def rifle(kind='m16'):
    """lying on its left side along x, muzzle +x, about 39 u long; z 0 is the side it lies on"""
    m = geo.Mesh(); p = fr(); g = 'gunsteel'; f = 'plastic' if kind == 'm16' else 'wood'; pr = lambda q, w, a: m.add(geo.prism(q, -w, w, a, p))
    if kind == 'm16':
        pr([(-19.5, -5.2), (-19.5, 0.3), (-9.2, 0.6), (-9.2, -1.6), (-13, -2.4)], 0.75, f); pr([(-9.4, -1.9), (-9.4, 1.0), (0.6, 1.0), (0.6, -1.5), (-1.6, -2.2), (-6.0, -2.2)], 0.8, g)
        pr([(-8.6, -1.8), (-6.4, -1.8), (-8.0, -5.8), (-10.2, -5.2)], 0.6, f); pr([(-4.2, -2.0), (-1.4, -2.0), (-0.9, -7.0), (-3.8, -7.3)], 0.55, g)
        pr([(-7.6, 0.9), (-7.2, 2.6), (-0.6, 2.4), (-0.6, 1.6), (-6.2, 1.8), (-6.4, 0.9)], 0.35, g); m.add(MG.lathe_x([(0.0, 0), (1.15, 0), (1.0, 10.5), (0, 10.5)], f, 8, p, x0=0.6))
        m.add(cyl((11, 0, 0), (20.5, 0, 0), 0.42, g, 6, p)); m.add(cyl((18.6, 0, 0), (20.9, 0, 0), 0.6, g, 6, p)); pr([(12.3, 0.2), (13.0, 2.9), (13.6, 2.9), (15.6, 0.2)], 0.3, g)
    else:
        pr([(-17.8, -5.0), (-17.8, -1.0), (-7.2, 0.6), (-7.2, -1.5), (-10.5, -2.2)], 0.75, f); pr([(-7.4, -1.8), (-7.4, 1.0), (3.2, 1.0), (3.2, -1.6)], 0.85, g)
        pr([(-6.4, -1.7), (-4.4, -1.7), (-6.2, -5.4), (-8.0, -4.8)], 0.6, f); pr([(-1.6, -1.7), (1.4, -1.7), (3.0, -4.6), (5.6, -7.4), (3.6, -8.9), (0.4, -5.6)], 0.6, g)
        m.add(MG.box(3.2, -1.0, -1.5, 10.6, 1.0, 1.5, f, p, r=0.5)); m.add(cyl((10.6, 0, 0), (17.6, 0, 0), 0.42, g, 6, p)); m.add(cyl((10.6, 0, 1.4), (14.0, 0, 1.4), 0.4, g, 5, p)); pr([(15.4, 0.1), (15.7, 2.7), (16.3, 2.7), (16.7, 0.1)], 0.25, g)
    m.recompute_normals(angle=45); return lay(m.transform(R('x', 90)))


def lean_rifle(kind, y, foot=8.0, deg=74.0):
    """a rifle standing on its butt `foot` u out, its muzzle against the wall at x = 0"""
    m = rifle(kind); m.transform(R('x', -90)); m.V[:, 0] -= m.V[:, 0].min(); m.transform(R('z', 180) @ R('y', -deg)); lay(m)
    top = m.V[m.V[:, 2] > m.V[:, 2].max() - 3.0][:, 0].min(); m.V[:, 0] += 0.5 - top; m.V[:, 1] += y - m.V[:, 1].mean(); return m


def boot():
    m = geo.prism([(-5.2, 0), (5.6, 0), (6.0, 1.6), (4.6, 3.0), (1.0, 4.2), (-0.4, 5.2), (-0.8, 9.6), (-5.0, 9.8), (-5.2, 4.0)], -1.8, 1.8, 'leather', fr()); m.add(geo.prism([(-5.4, -0.1), (5.8, -0.1), (6.1, 0.9), (-5.4, 0.9)], -2.0, 2.0, 'black', fr())); return m.transform(None, (0, 0, 0), 0.88)


def sandals():
    o = geo.Mesh(); P = MG.ngon(1.0, 10) * [5.2, 2.0]
    for dy, yw in ((0, 6), (5.4, -9)): a = MG.vloft([(0.0, P), (0.9, P)], 'black', fr()); a.add(geo.tube([(1.5, -1.9, 0.6), (0.6, 0, 2.2), (1.5, 1.9, 0.6)], 0.3, 4, 'black', fr())); o.add(at(a, 0, dy, 0, yw))
    return o


def tin(r=1.5, h=3.4, mat='tin', open_=False):
    b = h - 0.5 if not open_ else 0.4; m = lathe([(0, 0), (r, 0), (r, h), (r * 0.9, h - 0.05), (r * 0.86, b), (0, b)], mat, 9)
    if open_: m.add(at(lathe([(0, 0), (r * 0.9, 0), (r * 0.9, 0.12), (0, 0.12)], mat, 8), r, 0, h + r * 0.7, 0, 80))
    return m


def cup(mat='alu', r=1.7, h=3.0): return grp(lathe([(0, 0), (r * 0.86, 0), (r, h), (r * 0.9, h), (r * 0.78, 0.5), (0, 0.5)], mat, 9), geo.tube([(r, 0, h * 0.8), (r + 1.3, 0, h * 0.7), (r + 1.2, 0, h * 0.25), (r * 0.9, 0, h * 0.2)], 0.2, 4, mat, fr()))
def disc(r, z, mat, n=14, sy=1.0): return geo.disk((0, 0, z), [(r * math.cos(a), r * sy * math.sin(a), z) for a in np.linspace(0, 2 * np.pi, n, endpoint=False)], (0, 0, 1), mat, fr())


def basin(r=6.0, h=3.2, mat='alu', fill=None):
    m = lathe([(0, 0), (r * 0.72, 0), (r * 0.98, h), (r * 1.06, h), (r * 0.92, h - 0.2), (r * 0.68, 0.5), (0, 0.5)], mat, 14)
    if fill: m.add(disc(r * 0.86, h * 0.72, fill))
    return m


def pot(r=7.0, h=11.0, mat='alu', lid=True):
    m = lathe([(0, 0), (r * 0.96, 0), (r, 0.8), (r, h), (r * 1.05, h + 0.2), (r * 0.95, h + 0.3)] + ([(r * 0.7, h + 1.2), (1.2, h + 1.6), (1.2, h + 2.4), (0, h + 2.5)] if lid else [(r * 0.9, h * 0.55), (0, h * 0.55)]), mat, 14)
    for s in (-1, 1): m.add(geo.tube([(-1.8, s * r, h * 0.8), (-1.6, s * (r + 1.4), h * 0.8), (1.6, s * (r + 1.4), h * 0.8), (1.8, s * r, h * 0.8)], 0.3, 4, mat, fr()))
    return m


def shovel(kind='d', L=40.0):
    """along x, blade at +x, lying flat"""
    k_ = L / 40.0; m = geo.tube([(-L / 2, 0, 0), (0, 0, 0.3), (L * 0.24, 0, 0)], 0.75, 6, 'wood', fr(grain=0)); m.add(cyl((L * 0.18, 0, 0), (L * 0.30, 0, 0), 0.95, 'rust', 6))
    U, V = np.meshgrid(np.linspace(0, 1, 5), np.linspace(-1, 1, 5), indexing='ij'); w = 4.4 * max(k_, 0.75) * np.where(U < 0.6, 1.0, np.sqrt(np.clip(1 - ((U - 0.6) / 0.42) ** 2, 0.02, 1)))
    m.add(MG.solidify(_up(MG.sheet(np.stack([L * 0.29 + U * 11.5 * max(k_, 0.7), V * w, 0.9 * V ** 2 + 0.6 * U], -1), 'rust', fr(), double=False)), 0.3))
    if kind == 'd': m.add(geo.tube([(-L / 2, 0, 0), (-L / 2 - 1.5, 2.0, 0), (-L / 2 - 4.4, 2.0, 0), (-L / 2 - 4.4, -2.0, 0), (-L / 2 - 1.5, -2.0, 0), (-L / 2 - 0.1, -0.1, 0)], 0.5, 5, 'wood', fr()))
    return m


def belt(pts, step=1.0, r=0.34, L=4.6, sides=4):
    """a linked belt laid along pts (x, y, z): rounds square to the path"""
    P = np.asarray(pts, float); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); o = geo.Mesh(); q = fr(); I_ = lambda t: np.array([np.interp(t, s, P[:, k]) for k in range(3)])
    for t in np.arange(0, s[-1], step):
        c = I_(t); e = I_(min(t + 0.5, s[-1])) - I_(max(t - 0.5, 0)); n = np.cross(e, [0, 0, 1.0]); n = n / np.linalg.norm(n) if np.linalg.norm(n) > 0.05 * np.linalg.norm(e) else np.array([0, 1.0, 0])
        o.add(geo.tube([c - n * L / 2, c + n * L * 0.16, c + n * L / 2], [r, r, 0.05], sides, 'brass', q, caps=False))
    return o


def can(open_=False, lid=True):
    """.50 cal can M2A1: 15 x 7 x 11 (as ammo_can): ribbed sides, a latch, a wire handle"""
    p = fr(); m = geo.Mesh(); h = 9.6
    if open_:
        for a in ((-7.4, -3.4, 0, 7.4, 3.4, 0.5), (-7.4, -3.4, 0, -6.9, 3.4, h), (6.9, -3.4, 0, 7.4, 3.4, h), (-7.4, -3.4, 0, 7.4, -2.9, h), (-7.4, 2.9, 0, 7.4, 3.4, h)): m.add(MG.box(*a, 'od', p, r=0.15))
    else: m.add(MG.box(-7.4, -3.4, 0, 7.4, 3.4, h, 'od', p, r=0.35))
    for s in (-1, 1): m.add(MG.box(-5.6, s * 3.3, 2.0, 5.6, s * 3.62, 7.4, 'od', p, r=0.12))
    if lid:
        l = grp(MG.box(-7.6, -3.65, 0, 7.6, 3.65, 1.0, 'od', p, r=0.25), geo.tube([(-3.4, 0, 1.0), (-3.0, 0, 1.6), (3.0, 0, 1.6), (3.4, 0, 1.0)], 0.25, 4, 'gunsteel', p)); m.add(at(l, 0, 0, h - 0.1) if not open_ else at(l, 13.3, 0, 4.9, 0, 39))
    m.add(MG.box(7.4, -1.3, 5.6, 8.0, 1.3, 10.4, 'gunsteel', p, r=0.15)); return m


def crate_open(L=36.0, W=16.0, H=11.0, lid='lean', seed=3):
    """an ammunition crate with its lid off (boards 0.9 u), long side along y, its back at x 0"""
    o = geo.Mesh(); rng = np.random.RandomState(seed); t = 0.9
    pk = lambda l, w, th, **k: geo.plank(l, w, th, mat='wood', r=0.2, seg=1, div=(1, 1, 1), seed=seed + rng.randint(9999), **k)
    o.add(pk(L, W, t, R=R('z', 90), t=(W / 2, 0, t / 2 + 0.3)))
    for x in (t / 2, W - t / 2):
        for k in range(2): o.add(pk(L, H / 2 - 0.25, t, R=R('z', 90) @ R('x', 90), t=(x, 0, H * (0.25 + 0.5 * k) + 0.5)))
    for s in (-1, 1):
        o.add(pk(W - 2 * t, H, t, R=R('x', 90), t=(W / 2, s * (L / 2 - t / 2), H / 2 + 0.4))); o.add(geo.tube([(W / 2 - 3, s * (L / 2 + 0.2), H * 0.72), (W / 2, s * (L / 2 + 1.2), H * 0.5), (W / 2 + 3, s * (L / 2 + 0.2), H * 0.72)], 0.45, 5, 'rope', fr()))
    l = geo.Mesh()
    for k in (-1, 1): l.add(pk(L, W / 2 - 0.2, t, t=(0, k * W / 4, 0)))
    for s in (-1, 1): l.add(pk(W, 2.4, t, R=R('z', 90), t=(s * L * 0.34, 0, t)))
    l.transform(R('z', 90)); o.add(l.transform(None, (W + 10.0, rng.uniform(-3, 3), 0.6)) if lid == 'flat' else lay(l.transform(R('y', 62))).transform(None, (W + 4.6, 2.0, 0.0))); return o


def round105(fuzed=True):
    """a 105 mm semi-fixed round along x, 31 long, z 0 at its lowest"""
    p = fr(); X = lambda q, mt, n=10: MG.lathe_x(q, mt, n, p); m = X([(0, 0), (2.75, 0), (2.75, 0.6), (2.4, 0.9), (2.42, 14.8), (0, 14.8)], 'brass'); m.add(X([(2.3, 14.8), (2.36, 23.0), (2.1, 26.0), (1.5, 28.4), (0.9, 29.4)], 'shot')); m.add(X([(2.42, 15.6), (2.46, 15.9), (2.46, 16.7), (2.42, 17.0)], 'brass')); m.add(X([(2.38, 23.0), (2.39, 23.6), (2.32, 24.4)], 'yellow'))
    m.add(X([(0.95, 29.4), (0.7, 30.6), (0.25, 31.3), (0, 31.4)] if fuzed else [(0.95, 29.3), (0.95, 30.0), (0, 30.1)], 'brass' if fuzed else 'rust', 8)); m.V[:, 2] += 2.75; return m


def case105():
    """a fired 105 case along x: 15 long, the open mouth at +x, sooty inside"""
    p = fr(); m = MG.lathe_x([(0, 0), (2.75, 0), (2.75, 0.6), (2.4, 0.9), (2.42, 14.8), (2.2, 14.8)], 'brass', 10, p); i = MG.lathe_x([(2.2, 14.8), (2.15, 4.0), (0, 4.0)], 'dark', 10, p); c = i.V[i.F].mean(1); c[:, 0] = 0
    if np.einsum('ij,ij->i', i.face_normals(), c).sum() > 0: i.F = i.F[:, ::-1]; i.N = -i.N
    m.add(i); return m


def fibre_tube(L=34.0): p = fr(); m = MG.lathe_x([(0, 0), (2.9, 0), (2.9, 2.2), (2.7, 2.3), (2.7, L - 2.3), (2.9, L - 2.2), (2.9, L), (0, L)], 'fibre', 9, p); m.add(MG.lathe_x([(2.76, L * 0.46), (2.8, L * 0.47), (2.8, L * 0.52), (2.76, L * 0.53)], 'yellow', 9, p)); m.V[:, 2] += 2.9; return m


def sack(L=30, W=17, H=8, mat='sack', seed=1):
    b = p_sandbag.bag(L, W, H, seed=seed, squash=0.3)
    for c in b.charts: c['mat'] = mat
    return b


def roll(L=18, r=3.0, mat='blanket', straps=True):
    """a rolled blanket / poncho along y"""
    q = fr(); m = geo.tube([(0, -L / 2, r), (0, -L * 0.2, r), (0, L * 0.2, r), (0, L / 2, r)], [r * 0.92, r, r, r * 0.92], 9, mat, q)
    for y in ((-L * 0.28, L * 0.28) if straps else ()): m.add(geo.tube([(0, y - 0.5, r), (0, y + 0.5, r)], r * 1.05, 9, 'web', q, caps=False))
    return m


def canteen(): c = MG.ngon(1.0, 10); return MG.vloft([(0.0, c * [2.7, 1.6]), (0.6, c * [3.1, 1.9]), (5.6, c * [3.1, 1.9]), (6.6, c * [1.3, 1.0]), (7.6, c * [1.0, 0.9])], 'od_cloth', fr())


def ruck_mesh(kind='us', seed=5):
    """a packed rucksack standing against something behind it (x 0): sculpted body, lid, pockets, straps, a roll; 15 x 18 x 22"""
    us = kind == 'us'
    def f(P):
        d = SC.smin(SC.rbox(P, (5.8, 0, 8.6), (4.6, 7.4 if us else 6.8, 8.0), r=3.2), SC.rbox(P, (6.4, 0, 15.4), (5.0, 7.2 if us else 6.6, 1.7), r=1.6), 0.5)
        for y, w in (((-4.9, 2.1), (0.0, 2.2), (4.9, 2.1)) if us else ((-3.4, 2.7), (3.4, 2.7))): d = SC.smin(d, SC.rbox(P, (11.2, y, 6.2), (1.9, w, 3.7 if us else 4.2), r=1.5), 0.35)
        if us: d = SC.smin(d, SC.rbox(P, (10.6, 0, 12.2), (1.5, 6.3, 1.7), r=1.2), 0.4)
        n = SC.noise3(P, 0.24, 3, seed); return d - 0.30 * n + 0.10 * np.abs(np.sin(P[:, 2] * 0.9 + 2.0 * n))
    m = SC.mesh_sdf(f, (-1, -10, -1), (15, 10, 19), 1.75, smooth=2, mat='od_cloth' if us else 'nva_cloth', part=fr()); m.V[:, 2] = np.maximum(m.V[:, 2], 0.0)
    for y in ((-4.9, 0.0, 4.9) if us else (-3.4, 3.4)): m.add(geo.tube([(10.8, y, 16.6), (12.4, y, 14.2), (13.4, y, 9.4), (13.3, y, 5.6)], 0.42, 4, 'web', fr()))
    for y in (-4.0, 4.0): m.add(geo.tube([(1.6, y, 15.0), (0.4, y * 1.35, 11.0), (0.5, y * 1.25, 5.0), (1.6, y * 1.1, 1.5)], 0.7, 4, 'web', fr()))
    m.add(at(roll(19 if us else 17, 2.5, 'camo' if us else 'blanket'), 6.0, 0, 16.6))
    if us: m.add(at(canteen(), 8.0, 8.6, 4.0, 90))
    else: m.add(at(basin(4.4, 2.2, 'alu'), 12.6, 0, 11.6, 0, 82))
    return m


def _apex(m):
    """the middle of a round sheet: its first ring is one point, and corners without an area got normals that shone as a white star"""
    q = np.linalg.norm(m.V - m.V[0], axis=1) < 0.02; m.N[q] = (0.0, 0.0, 1.0); return m


def poncho_heap(r=11, h=4.5, mat='od_dark', seed=4):
    U, T = np.meshgrid(np.linspace(0, 1, 7), np.linspace(0, 2 * np.pi, 15), indexing='ij'); rr = r * U * (1 + 0.28 * np.sin(3 * T + seed) + 0.14 * np.sin(5 * T + 2.2 * seed)); X = rr * np.cos(T); Y = rr * np.sin(T)
    Z = 0.2 + h * (1 - U ** 1.7) * (0.75 + 0.55 * fbm(X * 0.22, Y * 0.22, 0 * X + seed, 3, seed=seed + 20)) + 0.1 * h * np.abs(np.sin(5 * T + 8 * U)) * (U < 0.99); Z[:, -1] = Z[:, 0]; return _apex(_up(geo.surface(np.stack([X, Y, Z], -1), mat, fr())))


def heap(rx, ry, h, mat, seed=2, n=12, rough=0.25, k=1.5):
    """a mound of loose stuff"""
    U, T = np.meshgrid(np.linspace(0, 1, 7), np.linspace(0, 2 * np.pi, n + 1), indexing='ij'); w = 1 + 0.16 * np.sin(2 * T + seed) + 0.10 * np.sin(5 * T + 1.7 * seed) + (0.0 if k else 0.045 * np.sin(9 * T + 3.0) + 0.035 * np.sin(13 * T + 1.0)); X = rx * U * w * np.cos(T); Y = ry * U * w * np.sin(T)
    Z = h * (1 - U ** k if k else 0.5 + 0.5 * np.cos(np.pi * U ** 1.15)) * (1 + rough * (1.0 if k else 0.8 * np.clip(1.7 * U, 0, 1)) * fbm(X * (0.16 if k else 0.10), Y * (0.16 if k else 0.10), 0 * X + seed, 3, seed=seed + 40)) - 0.4 * (U > 0.99);          # (k 0: a bell, its foot runs out thin, its crest round)
    Z[:, -1] = Z[:, 0]; return _apex(_up(geo.surface(np.stack([X, Y, Z], -1), mat, fr())))


def phone():
    """TA-312 field telephone in its canvas case with the handset across the top"""
    m = bx(-5, -2.2, 0, 5, 2.2, 7.4, 'od_cloth', r=0.8); m.add(bx(-4.6, -1.8, 7.2, 4.6, 1.8, 8.0, 'plastic')); m.add(geo.tube([(-3.6, 0, 9.4), (0, 0, 9.9), (3.6, 0, 9.4)], 0.7, 6, 'plastic', fr()))
    for s in (-1, 1): m.add(cyl((s * 3.7, 0, 8.0), (s * 3.7, 0, 9.8), 1.3, 'plastic', 8))
    m.add(cyl((5.0, 0, 5.4), (6.4, 0, 5.4), 0.35, 'gunsteel', 5)); return m


def prc25(whip=0.0, bent=False):
    m = bx(-5, -2.2, 0, 5, 2.2, 16, 'od', r=0.5); m.add(bx(-4.7, -2.5, 3.0, 4.7, -2.1, 13.5, 'od')); m.add(bx(-4.6, -1.8, 15.9, 4.6, 1.8, 16.8, 'gunsteel'))
    for x in (-3, -1, 1.2): m.add(cyl((x, 0.2, 16.6), (x, 0.2, 17.6), 0.55, 'plastic', 7))
    m.add(geo.tube([(3.6, 0.4, 16.8), (5.6, 2.4, 15.0), (6.4, 2.8, 9.0), (5.6, 2.6, 5.0)], 0.28, 4, 'black', fr())); m.add(geo.tube([(5.0, 2.8, 5.6), (5.6, 3.0, 1.0)], 0.75, 6, 'plastic', fr()))
    if whip: m.add(geo.tube([(-4, 0.4, 16.6), (-4, 0.4, 16.8 + whip * 0.6), (-4 + (8 if bent else 1), 0.4, 16.8 + whip * (0.7 if bent else 1.0))], [0.3, 0.22, 0.1], 4, 'gunsteel', fr()))
    return m


def reel(r=7.0, w=8.0, full=0.8):
    """a cable reel, axle along y, standing on its rims"""
    q = fr(); m = geo.Mesh()
    for s in (-1, 1): m.add(cyl((0, s * w / 2, r), (0, s * (w / 2 + 0.5), r), r, 'od', 14, q))
    m.add(cyl((0, -w / 2, r), (0, w / 2, r), r * full, 'black', 12, q, caps=False)); m.add(cyl((0, -w / 2 - 2.4, r), (0, w / 2 + 2.4, r), 0.6, 'gunsteel', 6, q)); m.add(geo.tube([(0, w / 2 + 2.0, r), (3.4, w / 2 + 2.2, r), (3.4, w / 2 + 5.0, r)], 0.4, 5, 'wood', q)); return m


def wire(pts, r=0.28, mat='black', n=4):
    """a cord through pts, smoothed"""
    P = np.asarray(pts, float); s = np.arange(len(P)); t = np.linspace(0, len(P) - 1, (len(P) - 1) * n + 1); Q = np.stack([np.interp(t, s, P[:, k]) for k in range(3)], 1)
    for _ in range(2 * n): Q[1:-1] = 0.25 * Q[:-2] + 0.5 * Q[1:-1] + 0.25 * Q[2:]
    return geo.tube(Q[::2] if len(Q) % 2 else Q, r, 4, mat, fr(), caps=False)


def litter(blanket=True):
    """a folding stretcher along y, 90 x 23, on its little feet"""
    m = geo.Mesh(); q = fr()
    for s in (-1, 1): m.add(cyl((s * 10.6, -45, 4.6), (s * 10.6, 45, 4.6), 0.85, 'wood', 7, q))
    U, V = np.meshgrid(np.linspace(-1, 1, 6), np.linspace(-37, 37, 7), indexing='ij'); Z = 4.7 - 1.5 * (1 - U ** 2) * (1 + 0.15 * np.sin(V * 0.13)); m.add(MG.sheet(np.stack([U * 10.6, V, Z], -1), 'seat', q))
    for y in (-33, 33):
        for s in (-1, 1): m.add(geo.tube([(s * 9.6, y - 2.5, 4.2), (s * 9.6, y, 0.3), (s * 9.6, y + 2.5, 4.2)], 0.4, 4, 'gunsteel', q))
    if blanket: m.add(at(sack(30, 19, 3.4, 'blanket', 9), 0, 18, 3.3, 92)); m.add(at(roll(15, 2.4, 'blanket', False), 0, -28, 3.6, 90))
    return m


def bag_med(): m = geo.rbox(11, 5, 8.4, r=1.0, seg=1, mat='cross', part=fr(), center=(0, 0, 4.2)); m.add(geo.tube([(-5, 0, 7.8), (-3.4, 0, 12.0), (3.4, 0.6, 11.6), (5, 0, 7.8)], 0.45, 4, 'web', fr())); return m
def mag(): return bx(-3.2, -1.2, 0, 3.2, 1.2, 0.9, 'gunsteel', r=0.2)
def wrench(): return lay(geo.tube([(-8, 0, 0), (5, 0, 0), (7.4, 2.0, 0), (9.2, 0.2, 0)], 0.6, 5, 'gunsteel', fr()))


# ---------------------------------------------------------------- the sets (US)
def fuze():
    """gun crew: live 105 rounds on dunnage, an opened crate, fuzes and charge bags laid out. 54 deep, 116 wide"""
    o = geo.Mesh(); rng = np.random.RandomState(11)
    for x in (10, 32): o.add(geo.plank(54, 3.4, 3.0, R=R('z', 90), t=(x, -28, 1.5), seed=x, div=(1, 1, 1), seg=1))
    for k in range(6): o.add(at(round105(k != 2), 5.5 + rng.uniform(-0.8, 0.8), -50 + 8.6 * k, 3.0, rng.uniform(-2, 2)))
    for k in range(3): o.add(at(round105(), 6.2 + rng.uniform(-1, 1), -45.7 + 8.6 * k, 6.9, rng.uniform(-2.5, 2.5)))
    o.add(at(crate_open(lid='lean', seed=5), 2, 26, 0, 2))
    for k in range(2): o.add(at(round105(False), 7.4 + 5.6 * k, 10.4, 1.4, 90))
    tr = grp(bx(-7, -9, 0, 7, 9, 0.7, 'wood'), *[bx(*a, 'wood', r=0.15) for a in ((-7, -9, 0, -6.4, 9, 2.4), (6.4, -9, 0, 7, 9, 2.4), (-7, -9, 0, 7, -8.4, 2.4), (-7, 8.4, 0, 7, 9, 2.4))])
    for i in range(3):
        for j in range(4): tr.add(at(lathe([(0, 0), (1.3, 0), (1.3, 1.6), (0.9, 2.4), (0.3, 4.4), (0, 4.5)], 'brass' if (i + j) % 3 else 'alu', 7), -4.2 + 4.2 * i, -6.3 + 4.2 * j, 0.7))
    o.add(at(tr, 40, 28, 0, 84))
    for k in range(7): o.add(at(sack(9, 5.4, 2.6, 'white', 30 + k), 36 + rng.uniform(-6, 6), 50 + rng.uniform(-6, 6), 2.2 * (k // 4), rng.uniform(0, 180)))
    o.add(at(wrench(), 45, 6, 0, 35)); o.add(at(fibre_tube(), 45, -44, 0, 78)); o.add(at(fibre_tube(), 51, -38, 0, 97)); return o


def brass():
    """where the crew throws its fired cases: a heap of 105 brass, fibre tubes stacked against stakes. 60 deep, 118 wide"""
    o = geo.Mesh(); rng = np.random.RandomState(21)
    for k in range(12): r = 17 * math.sqrt(rng.rand()); o.add(at(case105(), 26 + r * math.cos(k * 2.4) - 5, 24 + 1.25 * r * math.sin(k * 2.4), 2.75, rng.uniform(0, 360)))
    for k in range(6): r = 9 * math.sqrt(rng.rand()); o.add(at(case105(), 24 + r * math.cos(k * 2.4) - 4, 24 + r * math.sin(k * 2.4), 7.2, rng.uniform(0, 360), rng.uniform(-14, 14)))
    for k in range(2): o.add(at(case105(), 20 + 3 * k, 20 + 5 * k, 11.0, rng.uniform(0, 360), rng.uniform(-20, 20)))
    o.add(at(case105(), 52, 2, 2.75, 200)); o.add(at(case105(), 47, 51, 2.75, 40))
    for i, (n, z) in enumerate(((5, 0), (4, 5.0), (3, 10.0))):
        for k in range(n): o.add(at(fibre_tube(), 4.0 + 5.9 * k + 2.95 * i, -17 + rng.uniform(-1.4, 1.4), z, -90))
    for y in (-26, -44): o.add(cyl((32.4, y, 0), (32.8, y, 13), 0.9, 'wood', 6))
    for k in range(9): o.add(at(lathe([(0, 0), (2.3, 0), (2.3, 0.5), (0, 0.5)], 'card', 9), rng.uniform(38, 56), rng.uniform(-22, 12), 0.1, 0, rng.uniform(-5, 5)))
    return o


def radio():
    """signals: a field phone, a manpack set, a map board and cable reels round two pairs of stacked crates (28 u tops at (11, -25) and
    (11, 25)). 62 deep, 112 wide"""
    o = geo.Mesh(); o.add(at(phone(), 11, -16, 28, 80)); o.add(at(prc25(26), 9, -33, 28, 172)); o.add(at(bx(-4, -5.6, 0, 4, 5.6, 0.5, 'paper'), 12, 17, 28.1, 12)); o.add(cyl((8, 13, 28.9), (14, 16, 28.9), 0.22, 'yellow', 5)); o.add(at(cup('alu'), 7, 33, 28.1, 40)); o.add(at(tin(1.7, 4.0, 'od'), 15, 34, 28.1))
    b = grp(bx(-0.5, -15, 0, 0.5, 15, 24, 'wood'), bx(0.4, -13.6, 1.4, 1.15, 13.6, 22.6, 'map', r=0.05)); o.add(at(lay(b.transform(R('y', -14))), 7.5, 0, 0.2))
    o.add(at(reel(), 34, -42, 0, 25)); o.add(at(reel(5.6, 7.0, 0.55), 40, -22, 0, 80)); o.add(at(lay(reel(7.0, 8.0, 0.35).transform(R('x', 90))), 38, 41, 0, 10))
    o.add(wire([(33, -42, 1), (44, -30, 0.35), (52, -12, 0.35), (46, 6, 0.35), (30, 8, 0.35), (22, -6, 0.4), (21, -14, 12), (15, -16, 30)])); o.add(wire([(40, -22, 1), (50, -26, 0.35), (58, -40, 0.35), (60, -56, 0.35)])); o.add(wire([(38, 41, 6), (47, 34, 0.35), (56, 40, 0.35), (51, 51, 0.35), (40, 54, 0.35), (32, 48, 0.35), (30, 40, 0.35)]))
    hs = geo.tube([(-3.2, 0, 0.8), (-2.6, 0, 3.6), (0, 0, 4.7), (2.6, 0, 3.6), (3.2, 0, 0.8)], 0.35, 4, 'gunsteel', fr())
    for s in (-1, 1): hs.add(cyl((s * 3.6, 0, 1.2), (s * 2.7, 0, 1.2), 1.5, 'plastic', 8))
    o.add(at(lay(hs.transform(R('x', 80))), 11, 25, 28.1, 60)); o.add(at(helmet(), 30, 14, 0, 40)); return o


def squadbay():
    """a tent fly from the GP tent's roof (behind x = 0: to -72, 87 u up) out to two poles at x 92 (82 u): men walk under it; bedding on
    four cots at x 42, y +-34 / +-66, boots and kit under them. 100 deep, 176 wide"""
    o = geo.Mesh(); U, V = np.meshgrid(np.linspace(0, 1, 13), np.linspace(-1, 1, 13), indexing='ij'); X = -72 + U * 164; Y = V * (86 + 1.5 * np.sin(U * 6)); a = np.abs(V)
    Z = 87 - 5.0 * U - 5.0 * np.sin(np.pi * U) * (1 - 0.35 * a) - 2.4 * a ** 6 * np.sin(np.pi * U) + 0.9 * fbm(X * 0.03, Y * 0.03, 0 * X + 3.0, 3, seed=77) - 2.2 * np.exp(-((U - 1) / 0.10) ** 2) * (1 - V ** 4); o.add(MG.sheet(np.stack([X, Y, Z], -1), 'od_cloth', fr()))
    for s in (-1, 1): o.add(cyl((92, s * 85, 0), (91.6, s * 85, 84), 1.3, 'wood', 7)); o.add(cyl((91.6, s * 85, 82), (101, s * 96, 0), 0.25, 'rope', 4)); o.add(cyl((101, s * 96, -1), (102, s * 97, 5), 0.6, 'wood', 5))
    z = 18.0
    for k, y in enumerate((-66, -34, 34, 66)):
        o.add(at(sack(17, 21, 4.2, 'towel' if k % 2 else 'white', 50 + k), 14, y, z + 0.2, 4 * (k - 1)))
        if k == 1: o.add(at(poncho_heap(11, 4.6, 'camo', 6), 48, y, z))
        elif k == 2: o.add(at(roll(20, 3.6, 'blanket'), 64, y, z, 3))
        else:
            A, B = np.meshgrid(np.linspace(26, 79, 8), np.array([-1.04, -1.0, -0.6, -0.1, 0.4, 1.0, 1.04]), indexing='ij'); drop = (np.abs(B) > 1.01) * 6.0; Zb = z + 1.0 + 1.3 * (fbm(A * 0.13, B * 1.7, 0 * A + k, 3, seed=78 + k) + 0.4) - drop
            o.add(_up(MG.sheet(np.stack([A, y + B * 14.6, Zb], -1), 'blanket' if k else 'od_dark', fr(), double=False)))
        for j in (0, 1): o.add(at(boot(), 85 + (k % 2), y - 4 + 5 * j, 0, -178 + 9 * j - 6 * k))
        if k in (0, 2): o.add(at(rifle('m16'), 40, y + (-19 if y < 0 else 0), 1.0, 4))
        else: o.add(at(canteen(), 30, y - (15.6 if y > 0 else -16), 0, 30))
    o.add(at(helmet(), 66, 66, 19.8, 20)); o.add(at(helmet(), 10, -12, 0, 200)); o.add(at(roll(30, 5.2, 'od_dark', False), 9, 5, 0, 88)); o.add(at(bx(-4, -5.6, 0, 4, 5.6, 0.6, 'paper'), 36, 70, 20.0, 25))
    o.add(at(grp(cyl((0, 0, 0), (0, 0, 1.4), 2.3, 'od', 9), cyl((0, 0, 1.4), (0, 0, 6.2), 1.7, 'glassb', 9), cyl((0, 0, 6.2), (0, 0, 8.4), 2.1, 'od', 9, r1=1.0), geo.tube([(-1.6, 0, 7.4), (0, 0, 12.4), (1.6, 0, 7.4)], 0.18, 4, 'gunsteel', fr())), 89.4, -82, 58)); return o


def kitchen():
    """field kitchen: a gasoline range with a stock pot, insulated food cans, trays and tins on two pairs of stacked crates (28 u tops at
    (11, -20) and (11, 20)). 58 deep, 150 wide"""
    o = geo.Mesh(); rng = np.random.RandomState(31); st = grp(bx(0, -12, 3, 22, 12, 24, 'od', r=0.6), bx(22, -9.5, 5, 22.6, 9.5, 14, 'gunsteel'), bx(22, -9.5, 15.5, 22.6, 9.5, 22, 'gunsteel'), cyl((23.4, -7, 13.0), (23.4, 7, 13.0), 0.5, 'alu', 5))
    for x in (2, 20):
        for y in (-10, 10): st.add(cyl((x, y, 0), (x, y, 3.2), 0.9, 'gunsteel', 5))
    st.add(at(pot(8.4, 11), 11, 0, 24)); o.add(at(st, 1, 54, 0))
    for x, y, w in ((8, -52, 3), (8, -69, -4), (25, -62, 12)):
        m = geo.rbox(17, 14, 15, r=1.4, seg=1, mat='od', part=fr(), center=(0, 0, 7.5)); m.add(bx(-8.9, -7.4, 11.2, 8.9, 7.4, 12.2, 'alu'))
        for s in (-1, 1): m.add(geo.tube([(s * 8.6, -3, 9), (s * 10, -3, 8), (s * 10, 3, 8), (s * 8.6, 3, 9)], 0.4, 4, 'gunsteel', fr()))
        o.add(at(m, x, y, 0, 90 + w))
    for k in range(8): o.add(at(bx(-5.6, -7.4, 0, 5.6, 7.4, 0.5, 'alu', r=0.2), 10 + rng.uniform(-0.6, 0.6), -29 + rng.uniform(-0.6, 0.6), 28.1 + 0.62 * k, rng.uniform(-5, 5)))
    o.add(at(basin(6.4, 3.4, 'alu', 'potato'), 11, -11, 28.1)); o.add(at(bx(-6, -8.5, 0, 6, 8.5, 0.9, 'wood'), 12, 11, 28.05, 4)); po = lambda: lathe([(0, 0), (1.5, 0.5), (1.9, 1.7), (1.2, 3.0), (0, 3.3)], 'potato', 7)
    for k in range(5): o.add(at(po(), 9 + rng.uniform(-3, 3), 6 + 2.4 * k, 28.9))
    for x, y, z in ((7, 27, 0), (7, 34, 0), (14, 30.5, 0), (9.5, 30.5, 7.0)): o.add(at(tin(3.1, 7.0, 'tin'), x, y, 28.1 + z))
    g = lathe([(0, 0), (8.0, 0), (9.2, 21), (9.7, 21.6), (9.0, 21.6), (8.6, 17), (0, 17)], 'galv', 14); g.add(heap(8.2, 8.2, 3, 'potato', 4).transform(None, (0, 0, 17))); o.add(at(g, 12, 80, 0))
    for x, y, z, w in ((38, -20, 0, 8), (39, -19, 9.1, -9), (40, -40, 0, 30)): o.add(at(bx(-6, -9, 0, 6, 9, 9, 'card'), x, y, z, w))
    o.add(at(sack(24, 15, 7, 'sack', 61), 36, 12, 0, 70)); o.add(at(cup('alu'), 34, 28, 0, 80)); o.add(at(cup('alu'), 40, 50, 0, 200)); return o


def cards():
    """off-duty men: a card game on a 28-u crate table at (30, 0), rifles and helmets by the wall. 60 deep, 104 wide"""
    o = geo.Mesh(); rng = np.random.RandomState(41); card = lambda x, y, z, w: at(bx(-1.25, -1.75, 0, 1.25, 1.75, 0.07, 'enamel', r=0.02), x, y, z, w)
    for k in range(3):          # three rifles stacked muzzle to muzzle
        r = rifle('m16'); r.transform(R('x', -90)); r.V[:, 0] -= r.V[:, 0].max(); r.transform(R('y', -74)); r.V[:, 0] -= 0.6; r.transform(R('z', 20 + 120 * k)); lay(r); o.add(at(r, 15, -38))          # (butts on the ground, muzzles together)
    o.add(at(helmet(), 10, 46, 0, 10)); o.add(at(helmet('od_cloth'), 10, -24, 0, 160)); o.add(at(helmet(up=True), 11, 20, 0, 70))
    for k in range(9): o.add(card(30 + rng.uniform(-5, 5), rng.uniform(-9, 9), 28.1 + 0.06 * k, rng.uniform(0, 180)))
    for k in range(5): o.add(card(24.5, -13 + 1.1 * k, 28.1 + 0.07 * k, -20 + 9 * k)); o.add(card(35.5, 12 + 1.1 * k, 28.1 + 0.07 * k, 150 + 9 * k))
    o.add(at(tin(1.9, 1.2, 'tin'), 30, 1, 28.6)); o.add(at(cup('alu'), 25, 12, 28.1, 130)); o.add(at(tin(1.3, 4.6, 'enamel'), 35, -13, 28.1)); o.add(at(tin(1.3, 4.6, 'red'), 26, -6, 28.4))
    for x, y, w in ((52, -30, 0), (55, -26, 0), (46, 36, 1), (56, 24, 1), (16, -9, 0)): o.add(lay(at(tin(1.3, 4.6, 'enamel' if w else 'red'), x, y, 0, 40 * y, 90 if w else 0)))
    rr = bx(-1.6, -5, 0, 1.6, 5, 6.4, 'black', r=0.5); rr.add(bx(1.6, -4.4, 0.8, 1.8, 0.8, 5.6, 'alu', r=0.1)); rr.add(cyl((0, 4.4, 6.4), (0, 10, 16), 0.14, 'alu', 4)); o.add(at(rr, 6, 2, 0, 10)); o.add(at(bx(-4.2, -5.6, 0, 4.2, 5.6, 0.35, 'paper'), 52, 2, 0.1, 28)); o.add(at(bx(-4.2, -5.6, 0, 4.2, 5.6, 0.35, 'yellow'), 54, 5, 0.5, 60)); return o


def belts():
    """machine-gun supply on a ground sheet: opened .50 cans with belts pulled out, a spare barrel on two sandbags. 48 deep, 96 wide"""
    o = ground_cloth(92, 44, 'od_dark', 5); o.V[:, 0] += 3; z = 1.9
    for x, y, w in ((12, -30, 86), (14, -13, 95), (12, 4, 88)): o.add(at(can(True), x, y, 1.0, w))
    o.add(belt([(12, -31, 8), (12, -31, 10.2), (17, -31, 11.0), (20, -30, 7), (22, -29, z), (29, -26, z), (33, -34, z), (39, -28, z), (34, -19, z)])); o.add(belt([(14, -14, 8), (14, -14, 10.2), (19, -14, 11.0), (22, -12, 6), (24, -10, z), (31, -8, z), (37, -12, z), (40, -4, z), (33, 1, z)])); o.add(belt([(12, 0, 8.4), (12, 8, 8.6)]))
    for y in (18, 40): o.add(at(p_sandbag.bag(20, 10, 5.4, seed=70 + y, squash=0.2), 16, y, 0.6, 8))
    b = MG.lathe_x([(0, -23), (0.9, -23), (1.0, -8), (1.7, -7), (1.8, 10), (1.2, 11), (1.1, 20), (1.5, 20.5), (1.5, 23), (0, 23)], 'gunsteel', 9, fr()); o.add(at(b, 16, 29, 7.0, 91)); o.add(at(tin(1.4, 4.4, 'od'), 34, 14, 1)); o.add(at(poncho_heap(5, 1.6, 'white', 3), 36, 26, 0.9)); o.add(cyl((30, 34, 1.6), (40, 12, 1.6), 0.25, 'alu', 4)); return o


def pump():
    """fuel issue on a row of drums (tops 34 u; the pump stands on the drum at (13, 0)): hand pump, hose to a can, drip pan, funnel, sand
    buckets. 52 deep, 90 wide"""
    o = geo.Mesh(); p = grp(cyl((0, 0, 0), (0, 0, 3), 1.8, 'gunsteel', 8), cyl((0, 0, 3), (0, 0, 15), 2.3, 'red', 10), cyl((0, 0, 15), (0, 0, 17), 1.3, 'gunsteel', 8), cyl((2.2, 0, 9), (6.0, 0, 9), 0.5, 'gunsteel', 5), cyl((6, 0, 3), (6, 0, 9.4), 0.5, 'gunsteel', 5), cyl((6, 0, 1), (6, 0, 3.6), 0.8, 'wood', 6), cyl((0, -2, 12), (0, -4.4, 12), 1.0, 'gunsteel', 7)); o.add(at(p, 11, 0, 34, 20))
    o.add(wire([(12.4, -4.6, 46), (17, -9, 45), (26, -14, 40), (30, -15, 18), (33, -10, 1.2), (41, 2, 1.0), (39, 13, 1.0), (31, 15, 2.0), (31, 18, 14), (32, 21, 20), (32, 22.4, 17.2)], 0.85))
    o.add(at(lathe([(0, 0), (9.5, 0), (10.3, 2.2), (9.9, 2.2), (9.2, 0.5), (0, 0.5)], 'rust', 14), 33, 22, 0)); o.add(at(lay(lathe([(0.6, 0), (0.7, 3.4), (4.2, 8.0), (4.4, 8.4), (3.8, 8.2), (0.6, 4)], 'galv', 10).transform(R('x', 180))), 36, -30, 0))
    for x, y in ((8, -46), (19, -48)): k = lathe([(0, 0), (3.9, 0), (5.0, 9.4), (5.2, 9.6), (4.7, 9.6), (4.5, 8.0), (0, 8.4)], 'red', 11); k.add(geo.tube([(0, -4.9, 9.2), (0.8, -3.4, 12.6), (0.8, 3.4, 12.6), (0, 4.9, 9.2)], 0.25, 4, 'gunsteel', fr())); o.add(at(k, x, y, 0, 30 * x))
    o.add(at(poncho_heap(5.5, 1.8, 'white', 8), 44, -16, 0)); o.add(at(wrench(), 47, -2, 0, 70)); return o


def aid():
    """casualty point: a litter on two crates (14 u tops at (26, -34) and (26, 34)), one on the ground, a drip hung from a planted rifle,
    the medic's bag. 88 deep, 112 wide"""
    o = geo.Mesh(); o.add(at(litter(True), 26, 0, 14.0, 1)); o.add(at(litter(False), 62, 6, 0, 9)); r = rifle('m16'); r.transform(R('x', -90)); r.V[:, 0] -= r.V[:, 0].max(); r.transform(R('y', 87)); lay(r, -1.5); zt = r.V[:, 2].max(); o.add(at(r, 8, -14, 0, 40))
    o.add(at(grp(cyl((0, 0, 0), (0, 0, 5.4), 1.4, 'glassb', 8), cyl((0, 0, -1), (0, 0, 0), 0.7, 'enamel', 6)), 11, -11, zt - 6)); o.add(wire([(11, -11, zt - 7), (14, -11, 30), (20, -13, 22), (25, -16, 19.5)], 0.16, 'enamel'))
    o.add(at(bag_med(), 7, 10, 0, 100)); o.add(at(bag_med(), 45, 40, 0, 65)); o.add(at(bx(-5, -8, 0, 5, 8, 6.5, 'od'), 7, 27, 0, 4)); o.add(at(bx(-3.6, -3.6, 0, 3.6, 3.6, 0.4, 'white'), 7, 24, 6.6, 20)); o.add(at(roll(5, 1.3, 'white', False), 8, 31, 6.5, 30))
    for k in range(3): o.add(at(bx(-8, -6, 0, 8, 6, 2.2, 'blanket', r=0.8), 7, -50, 2.3 * k, 90 + 3 * k))
    for x, y, m_ in ((44, -40, 'white'), (42, -8, 'white'), (52, 52, 'paper'), (46, 24, 'paper'), (77, -30, 'white')): o.add(at(poncho_heap(2.8, 1.1, m_, int(x)), x, y, 0))
    o.add(at(helmet(up=True), 80, -40, 0, 20)); o.add(at(boot(), 82, 38, 0, 30)); o.add(lay(at(boot(), 86, 30, 0, 100, 0, 90))); o.add(at(bx(-5, -7, 0, 5, 7, 2.4, 'seat', r=0.8), 80, -14, 0, 40)); return o


def rations():
    """a C-ration break behind a bunker: an opened case, meal cartons, tins heated on a stove made of one. 46 deep, 80 wide, 12 high"""
    o = geo.Mesh(); rng = np.random.RandomState(51); c = geo.Mesh()
    for a in ((-7, -10, 0, 7, 10, 0.5), (-7, -10, 0, -6.6, 10, 9), (6.6, -10, 0, 7, 10, 9), (-7, -10, 0, 7, -9.6, 9), (-7, 9.6, 0, 7, 10, 9)): c.add(bx(*a, 'card', r=0.1))
    for s in (-1, 1): c.add(at(bx(-0.2, -9.6, 0, 0.2, 9.6, 6.4, 'card', r=0.1), s * 6.9, 0, 8.8, 0, s * 116))
    for k in range(5): c.add(at(bx(-3, -1.7, 0, 3, 1.7, 6.4, 'paper', r=0.15), -2.8 + 6 * (k % 2), -7 + 3.6 * k, 0.6))
    o.add(at(c, 13, -20, 0, 6)); o.add(at(bx(-7, -10, 0, 7, 10, 9, 'card'), 9, 4, 0, -4)); o.add(at(bx(-7, -10, 0, 7, 10, 9, 'card'), 10, 27, 0, 9))
    for k in range(8): o.add(at(bx(-3, -3.6, 0, 3, 3.6, 1.7, 'paper' if k % 3 else 'card', r=0.1), 28 + rng.uniform(-4, 12), -30 + 8.6 * k + rng.uniform(-3, 3), 0, rng.uniform(0, 180)))
    for k in range(9): o.add(at(tin(1.5, 2.6 if k % 2 else 3.6, 'od' if k % 4 else 'tin', k % 3 == 0), 33 + rng.uniform(-9, 10), rng.uniform(-28, 30), 0, rng.uniform(0, 360)))
    o.add(at(tin(1.5, 2.6, 'rust'), 31, 5, 0)); o.add(at(cup('alu', 2.2, 3.4), 31, 5, 2.7, 30)); o.add(at(helmet(up=True), 28, 17, 0, 70)); o.add(at(canteen(), 22, -5, 0, 50)); return o


def wash():
    """wash point: a plank across two crates (14 u tops at (15, -30) and (15, 30)), helmets as basins, towels, a mirror, duckboards. 56
    deep, 96 wide"""
    o = geo.Mesh(); o.add(geo.plank(92, 13, 1.6, R=R('z', 90), t=(15, 0, 14.9), seed=3)); z = 15.8
    for y in (-26, 2): h = helmet('od_cloth', up=True); h.add(disc(5.2, 5.4, 'glassb', 12, 0.83)); o.add(at(h, 15, y, z, 20 * y))
    o.add(at(basin(6.2, 3.2, 'enamel', 'glassb'), 15, 28, z)); o.add(at(bx(-1.6, -1, 0, 1.6, 1, 0.9, 'enamel', r=0.4), 13, 14, z, 25)); o.add(at(cup('alu'), 17, 40, z, 80)); o.add(at(bx(-0.3, -4, 0, 0.3, 4, 10, 'alu', r=0.1), 11.5, -11, z, 0, -10))
    for y, m_ in ((-39, 'towel'), (-13, 'white')):
        T_, W_ = np.meshgrid(np.linspace(0, 1, 9), np.linspace(-5.2, 5.2, 6), indexing='ij'); q = -9 + 26 * T_; xs = np.interp(q, [-9, 0, 13, 17], [7.6, 8.0, 22.0, 22.6]); zs = np.interp(q, [-9, 0, 13, 17], [6.5, 15.9, 15.9, 9.5]) + 0.3 + 0.25 * np.sin(W_ * 1.1); o.add(MG.sheet(np.stack([xs, y + W_ + 0.6 * np.sin(q * 0.3), zs], -1), m_, fr()))
    for k in range(8): o.add(geo.plank(24, 6.2, 1.2, t=(42, -42 + 12 * k, 2.6), seed=80 + k, div=(1, 1, 1), seg=1))
    for x in (33, 51): o.add(geo.plank(92, 2.6, 2.0, R=R('z', 90), t=(x, 0, 1.0), seed=90 + x, div=(1, 1, 1), seg=1))
    o.add(at(boot(), 41, 26, 3.2, 170)); o.add(at(boot(), 42, 32, 3.2, 178)); return o


def sandfill():
    """filling sandbags: a spoil heap, shovels, empty bags, the filled ones stacked by the wall. 80 deep, 130 wide"""
    o = geo.Mesh(); rng = np.random.RandomState(61); o.add(at(heap(28, 35, 14.5, 'soil', 7, 28, 0.5, 0), 52, 28)); s = shovel(); s.transform(R('y', 74)); lay(s); o.add(at(s, 47, 22, 6.0, 20)); o.add(at(lay(shovel()), 42, -26, 0.2, 64))
    for k in range(9): o.add(at(p_sandbag.bag(20, 10.5, 5.6, seed=100 + k, squash=0.2), 11 + rng.uniform(-0.7, 0.7), (-52 + 10.8 * k) if k < 5 else (-47 + 10.8 * (k - 5)), 0 if k < 5 else 4.9, rng.uniform(-5, 5) + 180 * (k % 2)))
    for k in range(7): o.add(at(bx(-10, -6.4, 0, 10, 6.4, 0.55, 'burlap', geo.frame(seed=130 + k, tone=0.2 + 0.1 * k), r=0.2), 15 + rng.uniform(-1.4, 1.4), 24 + rng.uniform(-1.4, 1.4), 0.55 * k, 90 + rng.uniform(-14, 14)))
    b = p_sandbag.bag(21, 10.5, 8.0, seed=140); b.transform(R('y', -90)); lay(b); o.add(at(b, 33, 6, -0.4, 10)); o.add(at(p_sandbag.bag(20, 10.5, 5.6, seed=141, squash=0.1), 36, -46, 0, 62)); o.add(at(helmet(), 14, 42, 0, 0)); o.add(at(canteen(), 22, 46, 0, 20)); return o


def abandon():
    """a position left in a hurry: a poncho, an upturned helmet, spent brass, a cut belt, a tipped can. 50 deep, 90 wide, 8 high"""
    o = geo.Mesh(); rng = np.random.RandomState(71); o.add(at(poncho_heap(15, 5.0, 'od_dark', 3), 19, -24)); o.add(at(helmet(up=True), 34, -8, 0, 40)); o.add(lay(at(can(True, False), 12, 8, 0, 70, 0, 90))); o.add(belt([(17, 9, 1.0), (23, 12, 0.5), (27, 21, 0.5), (35, 22, 0.5), (39, 14, 0.5)], r=0.3, L=3.4)); q = fr()
    for k in range(46): a = rng.uniform(0, 2 * np.pi); r = 21 * rng.rand() ** 0.6; c = np.array([26 + 0.8 * r * math.cos(a), 24 + r * math.sin(a), 0.32]); w = rng.uniform(0, 2 * np.pi); d = np.array([math.cos(w), math.sin(w), 0]) * 0.95; o.add(geo.tube([c - d, c + d], 0.32, 4, 'brass', q))
    for x, y, w in ((32, 2, 20), (40, -17, 95), (15, 34, 140)): o.add(at(mag(), x, y, 0, w))
    o.add(at(lay(shovel('e', 24)), 42, -32, 0, 75)); o.add(at(roll(16, 2.7, 'blanket'), 8, 26, 0, 15)); o.add(lay(at(canteen(), 28, 40, 0, 60, 90))); o.add(at(bx(-3, -3.6, 0, 3, 3.6, 1.7, 'paper'), 42, 33, 0, 60)); o.add(at(poncho_heap(3, 1.2, 'white', 9), 38, 30)); return o


# ---------------------------------------------------------------- the sets (PAVN, village)
def rocket():
    """rocket crew: two 122 mm motors on bamboo trestles, warheads and fuzes unpacked in straw. 60 deep, 118 wide"""
    o = geo.Mesh()
    for y in (-46, -6):
        for x in (6, 30): o.add(cyl((x - 3, y, 0), (x + 4, y, 10), 1.1, 'bam', 7)); o.add(cyl((x + 3, y, 0), (x - 4, y, 10), 1.1, 'bam', 7))
        o.add(cyl((1, y, 7.0), (36, y, 7.0), 1.3, 'bam', 7))
    for x in (12, 24): m = MG.lathe_x([(0, 0), (2.1, 0), (2.4, 0.5), (2.4, 58), (1.9, 58.5), (0, 58.5)], 'soviet', 12, fr()); m.add(MG.lathe_x([(2.5, 5), (2.55, 5.2), (2.55, 7.0), (2.5, 7.2)], 'gunsteel', 12, fr())); m.add(disc(1.5, 0, 'dark', 9).transform(R('y', -90), (-0.1, 0, 0))); o.add(at(m, x, -56, 10.7, 90))
    for k, (x, y) in enumerate(((9, 18), (17, 17))): m = MG.lathe_x([(0, 0), (1.9, 0), (2.4, 0.6), (2.4, 13), (2.1, 18), (1.3, 22), (0.8, 23), (0, 23.1)], 'soviet', 12, fr()); m.V[:, 2] += 2.4; o.add(at(m, x, y, 1.2, 86 + 5 * k))
    o.add(at(heap(17, 21, 3.0, 'straw_s', 9, 14, 0.9), 18, 29, 0)); o.add(at(crate_open(30, 14, 8, 'flat', 9), 34, 36, 0, 12))
    for i in range(6): o.add(at(tin(1.5, 4.2, 'soviet'), 38 + 3.6 * (i % 3), 31 + 3.8 * (i // 3), 1.2))
    o.add(at(wrench(), 44, 4, 0, 60)); o.add(at(poncho_heap(4.5, 1.5, 'white', 5), 46, 12)); o.add(at(pith(), 48, -28, 0, 30)); o.add(lay(at(tin(1.5, 4.2, 'soviet'), 50, 18, 0, 30, 90))); return o


def tea():
    """a tea break on a mat: pot, cups, a flask, sandals off at the edge, a rifle on the wall. 56 deep, 84 wide"""
    o = ground_cloth(66, 42, 'mat', 6, amp=0.3, n=6, z=0.3); o.V[:, 0] += 8; o.add(at(lathe([(0, 0), (7.4, 0), (8.0, 0.9), (7.7, 0.9), (7.2, 0.3), (0, 0.3)], 'enamel', 16), 27, -2, 0.7))
    tp = lathe([(0, 0), (2.2, 0), (3.2, 1.6), (3.0, 3.6), (1.8, 4.6), (1.0, 4.8), (0.6, 5.6), (0, 5.8)], 'glaze', 12); tp.add(geo.tube([(2.8, 0, 2.0), (4.4, 0, 3.4), (5.0, 0, 4.8)], [0.7, 0.45, 0.35], 5, 'glaze', fr())); tp.add(geo.tube([(-2.7, 0, 3.8), (-4.6, 0, 3.6), (-4.4, 0, 1.6), (-3.0, 0, 1.4)], 0.32, 4, 'glaze', fr())); o.add(at(tp, 27, -1, 1.0, 130))
    for x, y in ((22.6, -5), (31, -4), (29, 4), (42, -20), (17, 18)): o.add(at(lathe([(0, 0), (0.8, 0), (1.5, 1.7), (1.3, 1.7), (0.7, 0.4), (0, 0.4)], 'enamel', 9), x, y, 0.95))
    fl = lathe([(0, 0), (2.6, 0), (2.7, 0.8), (2.7, 10.5), (1.6, 12.0), (1.5, 13.6), (0, 13.6)], 'red', 11); fl.add(lathe([(2.74, 3.0), (2.78, 3.1), (2.78, 8.6), (2.74, 8.7)], 'yellow', 11)); o.add(at(fl, 15, 6, 0.6)); k = pot(4.6, 5.4, 'soot_iron'); k.add(geo.tube([(4.2, 0, 3.4), (6.6, 0, 5.0), (7.2, 0, 6.2)], [0.8, 0.5, 0.4], 5, 'soot_iron', fr())); o.add(at(k, 14, -20, 0.6, 60))
    o.add(at(cyl((-7, 0, 1.1), (8, 0, 1.6), 1.05, 'bam', 8), 38, 16, 0.6, 70)); o.add(at(sandals(), 55, -13, 0, 8)); o.add(at(sandals(), 56, 9, 0, -14)); o.add(at(pith(), 20, 26, 0.5, 20)); o.add(at(non_la(), 42, 35, 0, 0, 6)); o.add(lean_rifle('ak', -36, 8, 74)); o.add(at(sack(16, 11, 6, 'nva_cloth', 72), 9, -46, 0, 80)); return o


def captured():
    """captured American arms laid out on a tarpaulin for the tally. 66 deep, 116 wide"""
    import p_guns
    o = ground_cloth(108, 58, 'tent', 7); o.V[:, 0] += 5; z = 1.1
    for k, x in enumerate((16, 23, 30, 37)): o.add(at(rifle('m16'), x, -30 + (k % 2) * 1.5, z, 88 + 3 * k))
    o.add(lay(at(p_guns.m60_gun(0), 50, -28, 0, 92, 0, 14, 0.6), z)); o.add(at(helmet(), 13, 6, z, 0)); o.add(at(helmet(), 14, 19, z, 50)); o.add(at(helmet('od_cloth'), 26, 12, z, 110)); o.add(at(helmet(up=True), 27, 25, z, 20))
    o.add(lay(at(prc25(24, True), 12, 36, 0, 80, -4), z)); o.add(at(ruck_mesh('us', 8), 8, 50, z, 5)); o.add(belt([(42, 2, z + 0.4), (46, 10, z + 0.4), (41, 18, z + 0.4), (47, 26, z + 0.4), (42, 34, z + 0.4)], r=0.3, L=3.2))
    for k in range(6): o.add(at(mag(), 36, 6 + 3.4 * k, z, 4 * (k % 3)))
    for x, y, w in ((56, 14, 10), (57, 20, -8), (54, 44, 30)): o.add(at(boot(), x, y, z, 180 + w))
    o.add(at(_up(MG.drape(-9, 9, -9, 9, [(-6, -7, 6, 7, 2.4)], 'od_cloth', n=8, seed=5, wrinkle=1.0, double=False)), 38, 46, z)); o.add(at(grp(cyl((0, 0, 0), (0, 0, 26), 0.8, 'bam', 6), bx(0.6, -9, 16, 1.5, 9, 25, 'wood')), 3.2, -8, 0, 4)); return o


def bicycle():
    """a porter's bicycle of the trail leaning on the wall (x 0): a steering pole on the bar, rice bags slung each side. 40 deep, 84 long,
    46 high"""
    o = geo.Mesh(); q = fr(); g = 'gunsteel'; wr = 13.0; yb, yf = -21.0, 23.0; T = lambda a, b, r=0.55, m_='soviet', n=6: o.add(cyl(a, b, r, m_, n, q))
    for y in (yb, yf):
        o.add(geo.tube([(0, y + wr * math.cos(t), wr + wr * math.sin(t)) for t in np.linspace(0, 2 * np.pi, 19)], 0.75, 5, 'black', q, caps=False)); T((-1.6, y, wr), (1.6, y, wr), 0.9, g, 7)
        for k in range(8): t = k * math.pi / 4 + 0.2; o.add(geo.tube([(0.5 * (-1) ** k, y, wr), (0, y + wr * math.cos(t), wr + wr * math.sin(t))], 0.09, 3, 'alu', q, caps=False))
    bb = (0, -2, 11.5); st = (0, -7, 30); hd = (0, 16, 30); hl = (0, 17, 25.5)
    for a, b, r in ((bb, st, 0.55), (st, hd, 0.55), (bb, hl, 0.55), ((0, 15.6, 33), hl, 0.7), (hl, (0, yf, wr), 0.5), ((1.2, yb, wr), bb, 0.35), ((-1.2, yb, wr), bb, 0.35), ((1.2, yb, wr), (0, -7, 28), 0.35), ((-1.2, yb, wr), (0, -7, 28), 0.35)): T(a, b, r)
    T((-9, 14, 37), (11, 12, 37.4), 0.55, 'alu'); T((0, 15.6, 33), (0, 14.6, 37), 0.5, g); T((6, 12, 38), (29, 7, 41), 1.0, 'bam'); T((0, -7, 28), (0, -8, 45), 1.0, 'bam'); T((0, yb - 12, 28), (0, -4, 28), 0.5, g); T((0, yb - 11, 28), (0, yb, wr), 0.35, g); T((-6, bb[1], bb[2]), (6, bb[1], bb[2]), 0.5, g); T((0.8, bb[1], bb[2]), (1.3, bb[1], bb[2]), 3.6, g, 12)
    for s in (-1, 1):
        for k, (y, z, L_, w_) in enumerate(((-1, 13.0, 34, 14), (2, 22.5, 32, 13), (-26, 19.0, 22, 12))): b = sack(L_, w_, 7.4, 'sack' if (k + s) % 3 else 'nva_cloth', 200 + 7 * k + s); b.V -= b.V.mean(0); b.transform(R('z', 90) @ R('x', 86 * s)); b.V += [s * 5.8, y, z]; o.add(b)
        for y in (-10, 9): o.add(wire([(s * 10.2, y, 9), (s * 10.4, y, 22), (s * 6, y, 29.5), (-s * 1, y, 31)], 0.35, 'rope'))
    o.add(at(sack(24, 15, 9, 'sack', 230), 0, -26, 28.5, 90)); o.add(at(sack(17, 12, 6, 'nva_cloth', 231), 0, -26, 35.5, 84)); o.add(wire([(-7.6, -24, 29), (-6.4, -24, 38), (0, -24, 42), (6.4, -24, 38), (7.6, -24, 29)], 0.35, 'rope')); o.add(at(non_la(), 1.5, -8, 40.5, 0, 12))
    o.transform(R('y', -8)); o.V[:, 2] -= o.V[:, 2].min(); o.V[:, 0] += 0.8 - o.V[o.V[:, 2] > 15][:, 0].min(); return o


def thresh():
    """rice threshing: paddy spread on a mat, a slatted beating frame, sheaves waiting, winnowing trays, a rake. 104 deep, 128 wide"""
    import p_village
    o = ground_cloth(100, 74, 'mat', 8, amp=0.3, n=8, z=0.3); o.V[:, 0] += 22; rng = np.random.RandomState(91); o.add(at(heap(23, 23, 2.4, 'grain', 5, 18, 0.7, 2.2), 58, -7, 0.45)); o.add(at(heap(10, 9, 5.0, 'grain', 8, 12, 0.4), 40, 24, 0.4)); f = geo.Mesh()
    for s in (-1, 1): f.add(cyl((-13, s * 17, 0), (11, s * 17, 13.4), 1.4, 'bam', 7)); f.add(cyl((13, s * 17, 0), (9, s * 17, 12.6), 1.3, 'bam', 7))
    for k in range(8): f.add(cyl((-11 + 2.9 * k, -19, 1.9 + 1.55 * k), (-11 + 2.9 * k, 19, 1.9 + 1.55 * k), 0.75, 'bam', 6))
    o.add(at(f, 84, -8, 0.3, 180))
    def sheaf(k):
        q = p_village.sheaf((0, 0, 0), 30, 4.6, 0, 300 + k, 0)
        for c in q.charts: c['mat'] = 'straw_b' if c['mat'] == 'straw_body' else c['mat']
        return q
    for k in range(7): o.add(lay(at(sheaf(k), 17 + rng.uniform(-1.5, 1.5), (-46 + 10 * k) if k < 5 else (-41 + 10 * (k - 5)), 0, rng.uniform(-9, 9)), 0 if k < 5 else 7.4))
    for x, y, p_ in ((62, 40, 0), (36, 46, 4)):
        t = lathe([(0, 0), (10.4, 0.2), (11.4, 1.8), (11.0, 2.0), (10.0, 0.7), (0, 0.6)], 'mat', 18)
        if p_ == 0: t.add(at(heap(6.5, 7.5, 1.4, 'grain', 3, 10), 1, 0, 0.6))
        o.add(at(t, x, y, 0.4, 0, p_))
    r = cyl((-30, 0, 1.2), (28, 0, 1.6), 0.9, 'bam', 7); r.add(bx(27, -9, 0.4, 29, 9, 2.4, 'wood'))
    for k in range(6): r.add(cyl((28, -7.5 + 3 * k, 1.2), (31.5, -7.5 + 3 * k, 0.4), 0.4, 'wood', 4))
    o.add(at(r, 93, 34, 0.2, 97)); o.add(at(non_la(), 20, 54, 0.2, 0, 8)); o.add(at(sandals(), 99, 50, 0, 30)); return o


def fishing():
    """mending traps: a net in a heap with its floats, split bamboo, a trap half woven, a low stool. 60 deep, 100 wide, 16 high"""
    o = geo.Mesh(); rng = np.random.RandomState(95); o.add(at(poncho_heap(18, 7.5, 'net', 7), 26, 26)); o.add(at(poncho_heap(12, 4.5, 'net', 11), 42, 8))
    for k in range(9): t = k * 0.7; o.add(at(lathe([(0, -1.6), (1.2, -1.2), (1.6, 0), (1.2, 1.2), (0, 1.6)], 'wood', 7), 26 + (17 + 2 * math.sin(3 * t)) * math.cos(t), 26 + (19 + 2 * math.cos(2 * t)) * math.sin(t), 1.9 + (k % 3), 40 * k, 90))
    for k in range(12): o.add(at(bx(-28, -0.5, 0, 28, 0.5, 0.3, 'bam', r=0.05), 8 + rng.uniform(0, 7), -27 + rng.uniform(-3, 3), 0.1 + 0.3 * k, 90 + rng.uniform(-6, 6)))
    t = geo.Mesh(); n = 14
    for k in range(n): a = 2 * np.pi * k / n; L_ = 24 if k < 8 else 24 + rng.uniform(4, 14); r_ = 8.0 + 0.10 * (L_ - 20); t.add(geo.tube([(0, 7.5 * math.cos(a), 7.5 * math.sin(a)), (12, 8.0 * math.cos(a), 8.0 * math.sin(a)), (L_, r_ * math.cos(a), r_ * math.sin(a))], 0.32, 4, 'bam', fr()))
    for x in (1, 7, 13, 19): t.add(geo.tube([(x, 8.1 * math.cos(b), 8.1 * math.sin(b)) for b in np.linspace(0, 2 * np.pi, 15)], 0.35, 4, 'bam', fr(), caps=False))
    o.add(at(lay(t), 31, -24, 0, 28)); st = bx(-6, -9, 6.2, 6, 9, 7.6, 'wood')
    for s in (-1, 1): st.add(bx(-4.6, s * 6.6, 0, 4.6, s * 7.8, 6.4, 'wood'))
    o.add(at(st, 48, -14, 0, 30)); kn = bx(-7, -0.9, 0, 0, 0.9, 0.3, 'gunsteel', r=0.1); kn.add(cyl((0, 0, 0.6), (5, 0, 0.6), 0.6, 'wood', 6)); o.add(at(kn, 44, -32, 0.1, 80))
    for k in range(10): o.add(at(bx(-3, -0.3, 0, 3, 0.3, 0.2, 'straw_s', r=0.05), rng.uniform(30, 56), rng.uniform(-40, 0), 0.05, rng.uniform(0, 180)))
    o.add(at(non_la(), 54, 34, 0, 0, 7)); return o


SETS = dict(fuze=fuze, brass=brass, radio=radio, squadbay=squadbay, kitchen=kitchen, cards=cards, belts=belts, pump=pump, aid=aid, rations=rations, wash=wash, sandfill=sandfill, abandon=abandon,
            rocket=rocket, tea=tea, captured=captured, bicycle=bicycle, thresh=thresh, fishing=fishing, ruck=lambda: ruck_mesh('us'), ruck_t=lambda: ruck_mesh('nva', 6), can=lambda: can())
SOLID = {'ruck': (-6.5, -8.0, 0.0, 7.5, 8.0, 19.8), 'ruck_t': (-6.5, -7.5, 0.0, 7.5, 7.5, 19.8), 'can': (-7.5, -3.6, 0.0, 7.5, 3.6, 10.6)}      # about the old props' boxes
SMALL_ATLAS = ('ruck', 'ruck_t', 'can')


def _spec(n):
    _N[0] = sum(ord(ch) for ch in n); m = SETS[n]()
    if n in ('ruck', 'ruck_t'): m.V[:, 0] -= 7.0; lay(m)      # turned about its middle, as the old one
    return dict(lods=[m], size=1024, atlas_max=512 if n in SMALL_ATLAS else 1024, ground=0.0, surface='default', metal=True, shaders=_shaders(), decal_imgs={},
                stock={'burlap': ['hessian', 'hessian_b', 'hessian_c']}, hulls=[MG.pts_box(*SOLID[n])] if n in SOLID else [])


def specs(): return {'vg_' + n: (lambda n=n: _spec(n)) for n in SETS}


def tidy_lods(d, n):
    """the decimator averages the normals of small round things until some vanish or point into the face: those corners take the face's"""
    for f in sorted(os.listdir(d)):
        if not (f.startswith(n + '_lod') and f.endswith('d.smd')): continue
        L_ = open(os.path.join(d, f)).read().split('\n'); i = L_.index('triangles') + 1; bad = 0
        while i + 3 < len(L_) and L_[i] != 'end':
            q = np.array([[float(v) for v in L_[i + k].split()[1:9]] for k in (1, 2, 3)]); fn = np.cross(q[1, :3] - q[0, :3], q[2, :3] - q[0, :3]); w_ = np.linalg.norm(fn); fn = fn / w_ if w_ > 1e-7 else np.array([0.0, 0.0, 1.0])
            for k in range(3):
                if not q[k, 3:6] @ fn >= 0.05 or np.linalg.norm(q[k, 3:6]) < 0.6: w = L_[i + k + 1].split(); w[4:7] = ['%.4f' % v for v in fn]; L_[i + k + 1] = ' '.join(w); bad += 1
            i += 4
        if bad: open(os.path.join(d, f), 'w', newline='\n').write('\n'.join(L_))


def build(names=(), preview=False):
    """build the models and their LODs into the addon folder; a stale higher LOD of an earlier build is left unreferenced"""
    import json, build_prop as BP, lod_decimate as LD
    pj = os.path.join(os.path.dirname(os.path.abspath(BP.OUT)), 'props.json'); info = json.load(open(pj)) if os.path.exists(pj) else {}; sp = specs()
    for n in names or sorted(sp):
        i = BP.build(n, sp[n](), preview=preview); LD.process(BP.OUT, BP.OUT, 'mv/' + n, set(), screen='hard'); d = os.path.join(BP.OUT, 'models', 'mv', n); tidy_lods(d, n)
        i['tris'] = [i['tris'][0]] + [(open(os.path.join(d, '%s_lod%dd.smd' % (n, k))).read().count('\n') - 10) // 4 for k in (1, 2, 3, 4) if '%s_lod%dd.smd' % (n, k) in open(os.path.join(d, n + '.vmdl')).read()]
        info[n] = i; os.makedirs(os.path.dirname(pj), exist_ok=True); json.dump(info, open(pj, 'w'), indent=1)
    return info


if __name__ == '__main__': build([a if a.startswith('vg_') else 'vg_' + a for a in sys.argv[1:] if not a.startswith('--')], preview='--preview' in sys.argv)
