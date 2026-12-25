"""Playtest 9b (lane camps_guns; skink52: "boxes at the medic stations could use some improvement, some z fighting on the little radio at the top of
their stack - that might have been the class change station"). It was both: one model, `supply_crate`, stood for the flags' kit stations AND
their aid posts. Two models now, told apart at a glance, on one atlas of their own (tv_station) from p_base_tv.py's parts:

  supply_crate   the kit (class change) station: an armourer's bench of planks on two ammunition crates, a rifle being cleaned on a cloth, three
                 more in a notched rack behind it, open cans, a crate, the board KIT / VU KHI. The radio stands at the end of the bench, its battery box
                 flat on the planks and its whip clear of everything (the old one was pushed 0.4 u into a crate lid under a tarpaulin: that was the flicker)
  aid_post       the medic's post: two olive chests with the red cross, the upper one open with dressings and bottles in its tray, folded
                 blankets, a wash bucket, plasma hanging from a pole, a white board with a cross. The medi-shots lie on the lower lid
  supply_stack   plain stores (crates, cans, a jerry can, no board, no rifles) for the crash site and the rock nests, which used the station model too

Frame: origin on the ground, +x = the side a man stands at. Every part that lies on another is TOUCH u clear of it or sunk past it: no two
faces share a plane (tested by coplanar()). Both keep the old model's footprint. Not compiled, not seen in game. AI-generated (Claude) for skink52."""
import numpy as np
import geo, mv_geo as MG, tv_kit as K, tv_shade as H, p_base_tv as B
from tv_kit import named, bevel_box, pole, frame, rot
from p_base_tv import c3, timber, batten, slab, rifle, signboard, ammo_can, ammo_crate, zinc_tin, radio_prc25, jerry_can, post, CREAM

TOUCH = 0.12
AID_TOP = 21.1                # z of the lower chest's lid, whose front strip (x 4 .. 13) is free: the medi-shots lie there (mv_places.AID_TOP)
CROSS = (0.43, 0.055, 0.045); WHITE = (0.66, 0.645, 0.58)


def _cross_art(cx, cy, r, w):
    def f(put):
        for a, b in (((cx - r, cy), (cx + r, cy)), ((cx, cy - r), (cx, cy + r))):
            for o in np.linspace(-w / 2 + 0.35, w / 2 - 0.35, max(2, int(w / 0.5))): put([[(a[0] + (o if a[0] == b[0] else 0), a[1] + (o if a[1] == b[1] else 0)), (b[0] + (o if a[0] == b[0] else 0), b[1] + (o if a[1] == b[1] else 0))]], CROSS, 0.7, 0)
    return f


def _panel(w, h, r, cw):
    """a white field with the red cross in its middle: an opaque picture"""
    im = B.brush([], w, h, 3, 0, _cross_art(w / 2.0, h / 2.0, r, cw), ss_=3); bg = np.zeros_like(im); bg[..., :3] = WHITE; bg[..., 3] = 1.0; a = im[..., 3:]; bg[..., :3] = bg[..., :3] * (1 - a) + im[..., :3] * a; return bg


H.STENCILS.update(s_kit=B.brush([('KIT', CREAM, 20, 8.4, 5.6, 1.0), ('VU KHI', B.INK, 20, 2.0, 4.4, 0.8)], 40, 16, 17, 2, ss_=3, fit=3.0),
                  s_aid=B.brush([('AID', (0.10, 0.10, 0.09), 24.5, 5.6, 6.0, 1.15)], 36, 17, 19, 1, _cross_art(8.2, 8.5, 5.0, 3.2), ss_=3), red_cross=_panel(12, 12, 4.2, 2.7),
                  med=H.stencil_img(['MEDICAL', 'DRESSINGS'], 384, 160, color=B.INK))
# white enamel, glass, bandage gauze
def _white(ctx):
    n = H.n3(ctx, 0.5, 4, 401); d = H.n3(ctx, 0.16, 4, 402); col = c3(0.70, 0.69, 0.63) * (0.90 + 0.14 * n)[:, None]; col = H.mix(col, c3(0.40, 0.36, 0.27), 0.45 * B.ss(0.55, 0.85, d) + 0.35 * np.clip(ctx.cav, 0, 1))
    return dict(color=np.clip(col * (0.55 + 0.45 * ctx.ao)[:, None], 0, 1), rough=0.86 - 0.1 * n, metal=np.zeros(ctx.n), height=0.05 * n)


B.SH.update(gauze=_white, bottle=H.flat((0.40, 0.33, 0.17), 0.16, var=0.10), glassw=H.flat((0.52, 0.56, 0.54), 0.12, var=0.08), chest=lambda ctx: B.odp(ctx, base=c3(0.228, 0.236, 0.150), light=c3(0.335, 0.335, 0.225), chip=0.5, mud=4.0))
KIT = K.Kit('tv_station', 2048, B.SH, metal=True)


def _A(m): return lambda x, n=None, **k: m.add(named(x, n, **k) if n else x)


def roll(p, q, r, n, mat, name):
    """a rolled bandage or blanket from p to q"""
    return named(pole([p, q], r, n, mat), name)


def supply_crate(lod=0):
    m = geo.Mesh(); A = _A(m); l1 = min(lod, 2); T = lambda *a, **k: m.add(timber(*a, lod=lod, dens=0.8, **k))
    # two crates as trestles, long side along x, and the bench: three planks over them (top z 16.3)
    for y, a in ((-19.0, 88.0), (19.0, 93.0)): m.add(ammo_crate(l1).transform(rot('z', a), (6.0, y, 0)))
    for k in range(3): T((-1.6 + 7.4 * k, -31.0 + (k == 1) * 1.4, 15.0), (-1.6 + 7.4 * k, 31.0 - (k == 2) * 1.8, 15.0), 7.1, 'st.bench', seed=61 + k, t=2.0)
    z = 16.0 + TOUCH
    # the cleaning cloth and the rifle on it, oil can and rod
    if lod < 3: A(bevel_box(2.9, -21.0, z, 13.2, 17.0, z + 0.55, 0.2, 'canvas'), 'st.cloth', dens=0.9)
    g, _ = rifle('A', lod); g.transform(rot('x', 90)); g.transform(rot('z', 87), (6.4, -18.0, 0)); g.V[:, 2] += z + 0.55 + TOUCH - g.V[:, 2].min(); m.add(g)
    if lod == 0:
        A(geo.lathe([(1.15, 0), (1.15, 3.2), (0.35, 4.0), (0.25, 5.2), (0, 5.25)], 9, 'tin').transform(None, (14.6, 20.5, z)), 'st.oil'); A(pole([(13.6, -14.0, z + 0.35), (13.9, 9.5, z + 0.35)], 0.22, 5, 'steel'), 'st.rod')
        for k in range(3): A(roll((14.9, -20.0 + 2.6 * k, z + 0.9), (16.7, -20.2 + 2.6 * k, z + 0.9), 0.85, 7, 'gauze', 'st.patch%d' % k))
    # the rack behind the bench: two posts, a butt shelf, a notched rail, three rifles
    for y in (-27.0, 27.0): T((-15.0, y, 0.0), (-15.0, y, 40.0), 3.6, 'st.post', seed=66)
    T((-15.0, -31.0, 3.2), (-15.0, 31.0, 3.2), 9.0, 'st.shelf', seed=67, t=1.8)
    if lod < 3: T((-18.4, -30.0, 30.0), (-18.4, 30.0, 30.0), 3.0, 'st.rail', seed=68, t=2.0)
    for k, (y, kd, a) in enumerate(((-15.0, 'B', 6.0), (-4.0, 'A', -5.0), (8.0, 'B', 9.0))):
        if lod == 3 and k == 1: continue
        g, _ = rifle(kd, lod); g.transform(rot('z', a) @ rot('y', -90)); g.transform(rot('y', -5.0 + 0.8 * k), (0, 0, 0)); g.V[:, 0] += -14.2 - (g.V[:, 0].min() + g.V[:, 0].max()) / 2.0; g.V[:, 1] += y; g.V[:, 2] += 4.1 + TOUCH - g.V[:, 2].min(); m.add(g)
    # on the bench's near end the cans, one open; a tin of rounds
    m.add(ammo_can(l1).transform(rot('z', 82), (-1.2, -25.0, z)))
    if lod < 3: m.add(ammo_can(l1).transform(rot('z', 14), (25.8, -15.2, 0.0))); m.add(ammo_can(l1).transform(rot('z', -9), (26.4, -5.2, 0.0)))
    if lod < 3: m.add(zinc_tin(l1).transform(rot('z', 12), (25.0, 9.0, 0.0))); m.add(zinc_tin(l1).transform(rot('z', -4), (25.4, 9.3, 5.1 + TOUCH)))
    # the radio at the bench's far end, its battery box flat on the planks
    r = radio_prc25(min(lod, 2)).transform(rot('z', 82), (5.6, 25.4, 0)); r.V[:, 2] += z - r.V[:, 2].min(); m.add(r)
    # the board on the rack's posts, words toward +x
    b = signboard('s_kit', 40, 0, 16, 2, 1.3, (0.235, 0.245, 0.155), 'skit', min(lod, 1), seed=69, back=(1.8, -1.8), dens=1.1, fdens=0.8, keep=1.0); b.transform(rot('z', 90), (-12.4, -2.0, 42.4)); m.add(b)
    for y in (-18.0, 14.0): T((-14.2, y, 28.6), (-14.2, y, 57.0), 2.2, 'st.batt', seed=70, t=1.6)
    return m


def _chest(z, w, d, h, nm, lod, cross=True, lid=True):
    """an olive medical chest: rebated lid line, corner irons, hasps, web handle at each end, the red cross on a white field in front"""
    m = geo.Mesh(); A = _A(m); r = 0.5 if lod == 0 else (0.25 if lod == 1 else 0.0)
    A(bevel_box(-d / 2, -w / 2, z, d / 2, w / 2, z + h, r, 'chest', skip=() if lid else ('+z',)), nm + '.body')
    if cross: A(bevel_box(d / 2 - 0.05, -6.0, z + h / 2 - 5.6, d / 2 + 0.55, 6.0, z + h / 2 + 5.4, 0.12, 'cross', skip=('-x',)), 'st.cross')
    if lod < 2:
        for s in (-1, 1):
            for x in (-d / 2 + 1.1, d / 2 - 1.1): A(bevel_box(x - 1.25, s * w / 2 - 0.10 * s, z + 0.4, x + 1.25, s * (w / 2 + 0.24), z + h - 0.4, 0.08, 'steel'), 'st.iron')
            A(bevel_box(d / 2 - 0.1, s * (w / 2 - 6.0) - 1.1, z + h - 4.4, d / 2 + 0.6, s * (w / 2 - 6.0) + 1.1, z + h - 0.7, 0.15, 'steel'), 'st.hasp')
            if lod == 0: m.add(B.ribbon([(-4.6, s * (w / 2 + 0.05), z + h * 0.62), (-3.0, s * (w / 2 + 1.0), z + h * 0.56), (0, s * (w / 2 + 1.35), z + h * 0.52), (3.0, s * (w / 2 + 1.0), z + h * 0.56), (4.6, s * (w / 2 + 0.05), z + h * 0.62)], (0, 0, 1), 1.6, 0.3, 'web', 'st.grip', back=True))
    return m


def aid_post(lod=0):
    m = geo.Mesh(); A = _A(m); l1 = min(lod, 2); T = lambda *a, **k: m.add(timber(*a, lod=lod, dens=0.8, **k))
    for y in (-14.0, 14.0): T((-13.0, y, 1.1), (15.0, y, 1.1), 3.6, 'sa.dun', seed=81, t=2.2)                       # dunnage
    z0 = 2.2 + TOUCH; m.add(_chest(z0, 46.0, 25.0, 17.0, 'sa.low', lod).transform(rot('z', 2.0), (1.0, 0, 0)))
    if lod < 3: A(bevel_box(-11.9, -23.4, z0 + 17.0 + TOUCH, 13.9, 23.4, z0 + 18.6 + TOUCH, 0.35 if lod == 0 else 0.0, 'chest').transform(rot('z', 2.0)), 'sa.lid')
    z1 = z0 + 18.6 + 2 * TOUCH                                                                                       # 21.0
    # the upper chest: a tray, open, its lid leaning back on two stays
    w, d, h = 34.0, 15.0, 10.0; o = np.array([-4.2, -3.0, 0.0]); q = geo.Mesh(); Q = _A(q)
    for a in ((-d / 2, -w / 2, d / 2, -w / 2 + 0.9), (-d / 2, w / 2 - 0.9, d / 2, w / 2), (-d / 2, -w / 2 + 0.9 - 0.02, -d / 2 + 0.9, w / 2 - 0.9 + 0.02), (d / 2 - 0.9, -w / 2 + 0.9 - 0.02, d / 2, w / 2 - 0.9 + 0.02)):
        Q(bevel_box(a[0], a[1], z1, a[2], a[3], z1 + h, 0.2 if lod == 0 else 0.0, 'chest'), 'sa.wall%d' % (abs(a[3] - a[1]) > 5))
    Q(bevel_box(-d / 2 + 0.5, -w / 2 + 0.5, z1 + 3.2, d / 2 - 0.5, w / 2 - 0.5, z1 + 4.6, 0.0, 'gauze', skip=('-x', '+x', '-y', '+y', '-z')), 'sa.tray')
    Q(bevel_box(d / 2 - 0.05, -5.2, z1 + 0.2, d / 2 + 0.55, 5.2, z1 + h - 0.3, 0.12, 'cross', skip=('-x',)), 'st.crossb')
    lid = bevel_box(-0.6, -w / 2, 0, 0.6, w / 2, 13.5, 0.2 if lod == 0 else 0.0, 'chest'); lid.transform(rot('y', -14.0), (-d / 2 - 0.9, 0, z1 + h - 0.6)); Q(lid, 'sa.flap')
    if lod == 0:
        for s in (-1, 1): Q(pole([(-1.0, s * (w / 2 - 1.2), z1 + h - 1.0), (-d / 2 - 3.0, s * (w / 2 - 1.2), z1 + h + 9.0)], 0.18, 4, 'steel'), 'sa.stay')
    zt = z1 + 4.6 + TOUCH
    if lod < 3:                                                                                                       # what lies in the tray: rolls of gauze, brown bottles, tins
        rg = np.random.RandomState(83)
        for i in range(3):
            for j in range(5 if lod == 0 else 3): x, y = -4.3 + 4.1 * i, -13.6 + 3.5 * j; Q(roll((x - 1.6, y, zt + 1.4), (x + 1.6, y + rg.uniform(-0.4, 0.4), zt + 1.4), 1.4, 9 if lod == 0 else 5, 'gauze', 'sa.roll'))
        for i in range(2):
            for j in range(3): x, y = -3.4 + 5.6 * i, 5.0 + 3.9 * j; Q(geo.lathe([(1.35, 0), (1.35, 4.2), (0.55, 5.3), (0.55, 6.6), (0, 6.65)] if lod == 0 else [(1.3, 0), (1.3, 4.4), (0.4, 6.6)], 9 if lod == 0 else 5, 'bottle' if (i + j) % 3 else 'glassw').transform(None, (x, y, zt)), 'sa.bot%d' % ((i + j) % 3 > 0))
    q.transform(rot('z', -3.0), o); m.add(q)
    # folded blankets on the lower lid's free end, dressing packets in front (the medi-shots lie beside them)
    for k in range(3 if lod < 3 else 1): A(bevel_box(-11.0, 15.4 + 0.2 * k, z1 + 2.5 * k + TOUCH * k, 4.0, 22.6 - 0.2 * k, z1 + 2.5 * k + (2.4 if lod < 3 else 7.4), 0.9 if lod == 0 else 0.3, 'liner').transform(rot('z', 3.0 - 3.0 * k)), 'sa.blk%d' % k)
    # bucket with a cloth over its rim, a stool-height box of splints, the plasma pole
    n = (16, 9, 6, 5)[lod]; A(geo.lathe([(4.6, 0), (4.8, 0.3), (6.1, 10.6), (6.35, 10.9), (6.0, 11.0), (4.9, 1.4), (0, 1.35)] if lod < 2 else [(4.7, 0), (6.2, 10.9), (0, 8.0)], n, 'tin').transform(None, (17.5, 30.0, 0)), 'sa.bucket')
    if lod == 0: m.add(B.ribbon([(17.5, 34.6, 6.2), (17.5, 36.5, 11.6), (17.5, 35.4, 11.7), (17.5, 33.5, 5.0)][::-1], (1, 0, 0), 5.0, 0.35, 'gauze', 'sa.towel', back=True))
    T((-15.0, -29.0, 0.0), (-15.0, -29.0, 66.0), 2.6, 'sa.pole', seed=85); T((-15.8, -29.0, 63.0), (-1.0, -29.0, 63.0), 1.8, 'sa.arm', seed=86, t=1.8)
    if lod < 3:
        A(geo.lathe([(0, 0), (0.7, 0.1), (0.8, 1.4), (1.9, 2.6), (1.9, 8.6), (1.2, 9.4), (0, 9.5)] if lod == 0 else [(0.7, 0), (1.9, 2.4), (1.9, 9.0), (0, 9.4)], 10 if lod == 0 else 5, 'glassw').transform(None, (-2.8, -29.0, 50.2)), 'sa.plasma')
        if lod == 0: A(pole([(-2.8, -29.0, 59.6), (-2.8, -29.0, 62.2)], 0.12, 4, 'steel'), 'sa.hook'); A(pole([(-2.8, -29.0, 50.2), (-3.4, -28.2, 41.0), (-1.5, -25.0, 33.0), (0.5, -20.0, 24.0), (2.0, -17.0, z1 + 0.6)], 0.17, 5, 'rubber'), 'sa.tube')
    # the board: white, the cross and one word, on the plasma pole's far side and a post of its own
    T((-15.0, 27.0, 0.0), (-15.0, 27.0, 58.0), 2.6, 'sa.pole', seed=87)
    b = signboard('s_aid', 58, 0, 17, 2, 1.3, WHITE, 'said', min(lod, 1), seed=88, back=(1.6, -1.6), dens=1.0, fdens=0.8, keep=1.0); b.transform(rot('z', 90), (-12.9, -1.0, 41.0)); m.add(b)
    return m


def supply_stack(lod=0):
    m = geo.Mesh(); l1 = min(lod, 2)
    m.add(ammo_crate(l1).transform(rot('z', 4), (0, -9.4, 0))); m.add(ammo_crate(l1).transform(rot('z', -5), (2.0, 9.6, 0)))
    c = ammo_crate(l1).transform(rot('z', 16), (-1.0, -3.0, 0)); c.V[:, 2] += m.V[:, 2].max() + TOUCH - c.V[:, 2].min(); m.add(c)
    if lod < 3:
        for x, y, a in ((27.5, -14.5, 78), (28.2, 2.4, 95)): m.add(ammo_can(l1).transform(rot('z', a), (x, y, 0)))
        m.add(ammo_can(l1).transform(rot('z', 40), (2.0, -4.0, float(c.V[:, 2].max()) + TOUCH)))
        m.add(jerry_can(l1).transform(rot('z', 80), (-28.0, 4.0, 0)))
    return m


def _cross_mat(ctx):
    """the white field with the red cross: painted on the chest, chipped with it"""
    im = H.STENCILS['red_cross']; h, w = im.shape[:2]; o = B.odp(ctx, chip=0.4, mud=3.0); z = np.abs(ctx.N[:, 0]) > 0.7; u, v = ctx.T[:, 0], ctx.T[:, 1]; i = im[np.clip(((1 - v) * h).astype(int), 0, h - 1), np.clip((u * w).astype(int), 0, w - 1), :3]
    n = H.n3(ctx, 0.7, 4, 411); k = z * np.clip(1.15 - 0.9 * B.ss(0.62, 0.80, n) - 0.5 * ctx.edge, 0, 1); o['color'] = H.mix(o['color'], i * (0.82 + 0.22 * n)[:, None] * (0.6 + 0.4 * ctx.ao)[:, None], k); return o
B.SH['cross'] = _cross_mat
KIT.add('supply_crate', supply_crate, 4); KIT.add('aid_post', aid_post, 4); KIT.add('supply_stack', supply_stack, 4)


def coplanar(m, eps=0.05, amin=0.6):
    """pairs of overlapping faces of one mesh in one plane, facing the same way: what flickers. -> [(centre, area)]"""
    V = m.V[m.F]; n = np.cross(V[:, 1] - V[:, 0], V[:, 2] - V[:, 0]); a = np.linalg.norm(n, axis=1) / 2; ok = a > amin; V, n, a = V[ok], n[ok] / (2 * a[ok, None]), a[ok]; out = []
    from shapely.geometry import Polygon
    from scipy.spatial import cKDTree
    c = V.mean(1); r = np.linalg.norm(V - c[:, None], axis=2).max(1); T = cKDTree(c)
    for i in range(len(V)):
        for j in T.query_ball_point(c[i], r[i] + r.max()):
            if j <= i or n[i] @ n[j] < 0.9995 or abs(n[i] @ (c[j] - c[i])) > eps: continue
            u = V[i, 1] - V[i, 0]; u = u / np.linalg.norm(u); w = np.cross(n[i], u); p, q = (Polygon(np.stack([(t - c[i]) @ u, (t - c[i]) @ w], 1)) for t in (V[i], V[j]))
            s = p.intersection(q).area
            if s > 0.05: out.append(((c[i] + c[j]) / 2, s))
    return out


HULLS = {   # simple boxes: a man bumps into the bench, the rack, the chests and the posts
    'supply_crate': [MG.pts_box(-3, -32, 0, 16, 32, 17), MG.pts_box(-20, -31, 0, -10, 31, 34), MG.pts_box(-15, -24, 34, -10, 20, 59), MG.pts_box(0, 20, 16, 11, 31, 27), MG.pts_box(17.5, -20, 0, 34, 14, 10.5)],
    'aid_post': [MG.pts_box(-12.5, -24, 0, 14.5, 24, 21), MG.pts_box(-13, -21, 21, 4, 15, 31), MG.pts_box(-17, -31, 0, -13, -27, 66), MG.pts_box(-17, 25, 0, -13, 29, 58), MG.pts_box(-15, -29, 41, -11.5, 28, 58), MG.pts_box(11.5, 24, 0, 23.5, 36, 11)],
    'supply_stack': [MG.pts_box(-19, -18, 0, 21, 19, 14.4), MG.pts_box(-19, -14, 14, 17, 8, 28.6), MG.pts_box(23, -23, 0, 33, 10, 10.5), MG.pts_box(-34, -4, 0, -22, 12, 19)]}


def specs(): return {n: (lambda n=n: KIT.spec(n, lambda: dict(hulls=HULLS[n], surface='wood'), [0, 60, 130, 280])) for n in KIT.fn}


if __name__ == '__main__':
    for n in KIT.fn:
        for l, m in enumerate(KIT.lods(n)):
            lo, hi = m.bounds(); cp = coplanar(m) if l < 2 else []; print(n, 'lod', l, 'tris', len(m.F), 'bounds', lo.round(1), hi.round(1), 'coplanar pairs', len(cp), [(c.round(1).tolist(), round(s, 1)) for c, s in sorted(cp, key=lambda q: -q[1])[:6]])
