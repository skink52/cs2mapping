"""Playtest 10 (24 Dec 2026): the two models of the new class abilities.

  recon_plane   the SNIPER's recon run (src/36_recon.js moves it, mv_entities.py parks mv_recon_1 / _2): a light high-wing two-seater of the kind both
                sides used for spotting (Bird Dog / An-2 in spirit, no make and no markings), olive over grey. True size at 40 u/m: 10.9 m span. It is seen
                from 1,300 u below and more, so the shape carries it: 1,340 triangles near, 335 far. Nose +x, origin at the wing's middle. No collision
  med_box       the MEDIC's health box (src/28_crate.js spawns it, mv_medbox_model holds it in the map): one of the aid post's chests (p_station._chest),
                shut, the red cross on its front, back and lid, so that it reads from every side. One box hull, 40 x 24 x 17 u

usage: build_all_props.py p_recon recon_plane med_box      (env MV_OUT = the addon content folder). AI-generated (Claude) for skink52."""
import numpy as np
import geo, mv_geo as MG, tv_kit as K, tv_shade as H, p_base_tv as B, p_station as PS
import shaders as S
from noise import fbm, smoothstep
from tv_kit import named, bevel_box

# ---------------------------------------------------------------- the aircraft
# fuselage stations: x, half width, z of the belly, z of the back, how square (1 = box, 0 = ellipse)
ST = [(92, 5, -5, 5, 0), (89, 13, -12, 11, .1), (80, 17, -16, 14, .3), (52, 19, -19, 17, .5), (40, 20, -21, 21, .6), (24, 21, -22, 30, .6), (-14, 21, -22, 31, .6), (-34, 19, -20, 27, .5),
      (-62, 14, -15, 17, .3), (-110, 8.5, -7, 11, .2), (-168, 3.2, 0, 7.5, .1), (-184, 1.0, 3, 6, 0)]
SPAN, CHORD, WING_X, WING_Z = 216.0, 58.0, 22.0, 32.0      # half span, chord, x of the leading edge at the root, z of the wing's underside


def _ring(st, n):
    x, w, lo, hi, sq = st; t = np.linspace(0, 2 * np.pi, n + 1) + np.pi / 2; e = 1.0 - 0.55 * sq
    c, s = np.cos(t), np.sin(t); y = np.sign(c) * np.abs(c) ** e * w; z = np.sign(s) * np.abs(s) ** e
    return np.stack([np.full(n + 1, float(x)), y, (hi + lo) / 2 + z * (hi - lo) / 2], 1)


def _foil(n, t):
    """airfoil outline, leading edge at 0, trailing edge at 1 (x back), closed: top from the tail forward, then the bottom; t = thickness"""
    u = 0.5 * (1 + np.cos(np.linspace(0, np.pi, n + 1))); f = lambda q, k: k * (0.2969 * np.sqrt(q) - 0.1260 * q - 0.3516 * q ** 2 + 0.2843 * q ** 3 - 0.1036 * q ** 4) * 5
    top = np.stack([u, f(u, t) * 1.25], 1); bot = np.stack([u[::-1], -f(u[::-1], t) * 0.55], 1); return np.concatenate([top, bot[1:]])


def _panel(sections, n, mat, part, vertical=False):
    """a wing: sections (span, x of the leading edge, z, chord, thickness), skinned outline to outline, tips closed"""
    P = np.stack([np.stack([x - o[:, 0] * c, np.full(len(o), float(s)), z + o[:, 1] * c], 1) for s, x, z, c, t in sections for o in (_foil(n, t),)], 1)
    if vertical: P = P[..., [0, 2, 1]]
    m = geo.surface(P, mat, part)
    cen = P.reshape(-1, 3).mean(0); fc = m.V[m.F].mean(1)
    if np.einsum('ij,ij->i', m.face_normals(), fc - cen).mean() < 0: m = geo.surface(P, mat, part, flip=True)
    return m


def _disc(r, x, part, flip):
    t = np.linspace(0, 2 * np.pi, 25); P = np.zeros((25, 2, 3)); P[..., 0] = x; P[:, 0, 1:] = 0.5; P[:, 1, 1] = np.cos(t) * r; P[:, 1, 2] = np.sin(t) * r
    m = geo.surface(P, 'disc', part, flip=flip)
    for c in m.charts: c['atlas'] = 'disc'
    return m


def recon_plane(lod=0):
    m = geo.Mesh(); n = (20, 12, 7)[lod]; fn = (9, 5, 3)[lod]; sides = (6, 4, 3)[lod]
    body = geo.frame(seed=3)
    st = ST if lod < 2 else [ST[i] for i in (0, 2, 5, 6, 8, 11)]
    P = np.stack([_ring(q, n) for q in st], 1); sk = geo.surface(P, 'skin', body)
    if np.einsum('ij,ij->i', sk.face_normals(), sk.V[sk.F].mean(1) * [0, 1, 1]).mean() < 0: sk = geo.surface(P, 'skin', body, flip=True)
    m.add(sk)
    wing = geo.frame(seed=4)
    y = [-SPAN, -SPAN + 5, -120, 0, 120, SPAN - 5, SPAN] if lod < 2 else [-SPAN, 0, SPAN]
    sec = lambda v: (v, WING_X - (6 if abs(v) > SPAN - 2 else 0) - 0.02 * abs(v), WING_Z + 0.035 * abs(v), CHORD * (0.72 if abs(v) > SPAN - 2 else 1 - 0.10 * abs(v) / SPAN), 0.03 if abs(v) > SPAN - 2 else 0.13)
    m.add(_panel([sec(v) for v in y], fn, 'skin', wing))
    tail = geo.frame(seed=5)
    m.add(_panel([(-68, -160, 6, 20, .05), (-60, -153, 6, 30, .08), (0, -148, 6, 36, .08), (60, -153, 6, 30, .08), (68, -160, 6, 20, .05)] if lod < 2 else [(-68, -156, 6, 24, .07), (0, -148, 6, 36, .08), (68, -156, 6, 24, .07)], max(3, fn - 2), 'skin', tail))
    m.add(_panel([(4, -142, 0, 46, .08), (34, -156, 0, 32, .08), (50, -166, 0, 18, .05)], max(3, fn - 2), 'skin', geo.frame(seed=6), vertical=True))
    part = geo.frame(seed=7)
    for s in (-1, 1):
        m.add(geo.tube([(8, s * 19, -16), (4, s * 118, WING_Z + 2.0)], [2.2, 2.0], sides=sides, mat='metal', part=part, caps=False))          # wing strut
        if lod < 2: m.add(geo.tube([(-12, s * 19, -16), (-16, s * 118, WING_Z + 2.0)], [1.7, 1.6], sides=sides, mat='metal', part=part, caps=False))
        m.add(geo.tube([(38, s * 17, -18), (36, s * 46, -44)], [2.0, 1.6], sides=sides, mat='metal', part=part, caps=False))                   # sprung leg and wheel
        w = geo.lathe([(3.5, -3.4), (8.6, -2.6), (9.6, 0), (8.6, 2.6), (3.5, 3.4)], (14, 9, 6)[lod], 'tyre', part); w.transform(geo.rot('x', 90), (36, s * 50, -45)); m.add(w)
    if lod < 2:
        m.add(geo.tube([(-160, 0, 0), (-172, 0, -9)], [1.4, 1.2], sides=sides, mat='metal', part=part)); t = geo.lathe([(1, -1.4), (3.4, 0), (1, 1.4)], 8, 'tyre', part); t.transform(geo.rot('x', 90), (-174, 0, -11)); m.add(t)
        for s in (-1, 1): m.add(geo.tube([(70, s * 14, -15), (58, s * 17, -22)], [2.0, 1.8], sides=sides, mat='metal', part=part))                 # exhaust stubs
        m.add(geo.tube([(-20, 0, 32), (-24, 0, 60)], [0.5, 0.35], sides=3, mat='metal', part=part))                                                 # whip aerial
    sp = geo.lathe([(6.5, 0), (5.6, 4.5), (2.6, 8.5), (0, 9.5)], (12, 8, 5)[lod], 'metal', part); sp.transform(geo.rot('y', 90), (91, 0, 0)); m.add(sp)
    m.add(_disc(45.0, 95.0, geo.frame(seed=8), False)); m.add(_disc(45.0, 94.6, geo.frame(seed=8), True))                                         # the turning propeller: a faint disc, from both sides
    return m


def _skin(ctx):
    """matt olive over light grey, the cabin's panes, panel lines, control surfaces, exhaust stains, a little wear"""
    P, N = ctx.P, ctx.N; x, y, z = P[:, 0], P[:, 1], P[:, 2]
    n = fbm(x * .02, y * .02, z * .02, 4, seed=21); f = fbm(x * .18, y * .18, z * .18, 3, seed=22)
    top = S._c(0.205, 0.215, 0.125); low = S._c(0.50, 0.52, 0.50)
    wing = (np.abs(y) > 24) & (z > 20); tail = (x < -138)
    under = np.where(wing | (tail & (np.abs(y) > 5)), smoothstep(-0.05, -0.35, N[:, 2]), smoothstep(-6.0, -11.0, z + 3 * n))
    col = top * (0.90 + 0.18 * n[:, None] + 0.07 * f[:, None]); col = col * (1 - under[:, None]) + low * (0.93 + 0.10 * n[:, None]) * under[:, None]
    ln = lambda v, s, w: smoothstep(w, w * 0.4, np.abs((v / s) - np.round(v / s)) * s)
    seam = np.where(wing, np.maximum(ln(y, 36.0, 0.5), 0.0), np.where(tail, 0.0, ln(x + 8, 24.0, 0.5)))
    # ailerons and flaps, elevator, rudder: the hinge line
    hinge = np.where(wing, smoothstep(0.8, 0.3, np.abs(x + 21 + 0.018 * np.abs(y))), np.where(tail & (np.abs(y) > 4), smoothstep(0.7, 0.3, np.abs(x + 170)), np.where(tail, smoothstep(0.7, 0.3, np.abs(x + 176)), 0)))
    # panes: the cabin's sides and the windscreen, frames between them
    cab = (np.abs(y) < 23) & (z > 3) & (z < 27) & (x < 37) & (x > -44) & ~wing
    frame_ = (ln(x - 12, 19.0, 1.7) > 0.4) | (np.abs(z - 3) < 1.6) | (np.abs(z - 27) < 1.8) | (np.abs(x - 37) < 1.6) | (np.abs(x + 44) < 1.8)
    glass = cab & ~frame_ & (np.abs(N[:, 2]) < 0.75)
    stain = (np.abs(y) < 24) * smoothstep(-13, -20, z) * smoothstep(62, 40, x) * smoothstep(-70, 20, x) * (0.6 + 0.5 * n)
    col = col * (1 - 0.35 * np.maximum(seam, hinge))[:, None] * (1 - 0.45 * np.clip(stain, 0, 1))[:, None]
    col = np.where(glass[:, None], np.array([0.055, 0.068, 0.072], np.float32) * (1 + 0.5 * f[:, None]), col)
    return dict(color=np.clip(col, 0, 1), rough=np.where(glass, 0.13, np.clip(0.60 + 0.12 * f, 0.4, 0.85)).astype(np.float32), height=-0.12 * np.maximum(seam, hinge), ao=np.ones(ctx.n, np.float32))


def _disc_sh(ctx):
    """the blades' blur: next to nothing at the hub, a darker band outside, a warning ring at the tips. Opacity in the metal channel (as p_veh_mat's glass)"""
    r = np.hypot(ctx.P[:, 1], ctx.P[:, 2]) / 45.0; a = 0.05 + 0.13 * smoothstep(0.1, 0.55, r) * smoothstep(1.0, 0.94, r); tip = smoothstep(0.86, 0.90, r) * smoothstep(1.0, 0.96, r)
    col = np.array([0.05, 0.05, 0.045], np.float32) * (1 - tip[:, None]) + S._c(0.55, 0.45, 0.10) * tip[:, None]
    return dict(color=col, rough=np.full(ctx.n, 0.6, np.float32), metal=np.clip(a + 0.10 * tip, 0, 1).astype(np.float32))


# ---------------------------------------------------------------- the health box
def _cross_top(ctx):
    """p_station's white field with the red cross, for a panel that lies flat"""
    im = H.STENCILS['red_cross']; h, w = im.shape[:2]; o = B.odp(ctx, chip=0.4, mud=3.0); z = np.abs(ctx.N[:, 2]) > 0.7; u, v = ctx.T[:, 0], ctx.T[:, 1]
    i = im[np.clip(((1 - v) * h).astype(int), 0, h - 1), np.clip((u * w).astype(int), 0, w - 1), :3]; n = H.n3(ctx, 0.7, 4, 412); k = z * np.clip(1.15 - 0.9 * B.ss(0.62, 0.80, n) - 0.5 * ctx.edge, 0, 1)
    o['color'] = H.mix(o['color'], i * (0.82 + 0.22 * n)[:, None] * (0.6 + 0.4 * ctx.ao)[:, None], k); return o


KIT = K.Kit('tv_medbox', 512, dict(B.SH, crosst=_cross_top), metal=True)
BW, BD, BH = 40.0, 23.0, 14.5


def med_box(lod=0):
    m = geo.Mesh(); r = 0.45 if lod == 0 else 0.0
    m.add(PS._chest(1.6, BW, BD, BH, 'mb.body', lod))
    m.add(named(bevel_box(-BD / 2 - 0.45, -BW / 2 - 0.45, 1.6 + BH + 0.12, BD / 2 + 0.45, BW / 2 + 0.45, 1.6 + BH + 1.9, r, 'chest'), 'mb.lid'))
    # the back's cross (the front's is _chest's own) and the lid's
    b = bevel_box(BD / 2 - 0.05, -6.0, 1.6 + BH / 2 - 5.6, BD / 2 + 0.55, 6.0, 1.6 + BH / 2 + 5.4, 0.12, 'cross', skip=('-x',)); b.transform(geo.rot('z', 180)); m.add(named(b, 'mb.back'))
    t = 1.6 + BH + 1.9; m.add(named(bevel_box(-6.0, -6.0, t - 0.05, 6.0, 6.0, t + 0.35, 0.1, 'crosst', skip=('-z',)), 'mb.top'))
    if lod < 2:
        for y in (-13.0, 13.0): m.add(named(bevel_box(-10.0, y - 1.6, 0.0, 10.0, y + 1.6, 1.62, 0.15 if lod == 0 else 0.0, 'chest', skip=('+z',)), 'mb.skid'))
        if lod == 0: m.add(named(B.ribbon([(BD / 2 + 0.05, 9.0, t - 4.0), (BD / 2 + 0.75, 9.0, t - 1.0), (BD / 2 - 1.0, 9.0, t + 0.12), (-BD / 2 + 1.0, 9.0, t + 0.12), (-BD / 2 - 0.75, 9.0, t - 1.0), (-BD / 2 - 0.05, 9.0, t - 5.0)][::-1], (0, 1, 0), 1.7, 0.28, 'web', 'mb.strap', back=True), 'mb.strap'))
    return m


KIT.add('med_box', med_box, 4)


def specs():
    flat = lambda c, r, k=0.0: (lambda ctx: dict(color=np.full((ctx.n, 3), 1.0, np.float32) * S._c(*c), rough=np.full(ctx.n, r, np.float32), ao=np.ones(ctx.n, np.float32)))
    return {'recon_plane': lambda: dict(lods=[recon_plane(k) for k in range(3)], atlases={'main': dict(size=1024), 'disc': dict(size=256, fixed=True, translucent=True, metal=False, fill=.8, alpha=lambda b: b['metal'])},
                                        atlas_max=1024, metal=False, surface='default', dynamic=True, hulls=[], stock={}, shaders={'skin': _skin, 'metal': flat((0.20, 0.21, 0.15), 0.6), 'tyre': flat((0.045, 0.045, 0.045), 0.9), 'disc': _disc_sh},
                                        lod_thresholds=[0.0, 12.0, 40.0], normal_strength=0.8),
            'med_box': lambda: dict(KIT.spec('med_box', lambda: dict(hulls=[MG.pts_box(-BD / 2, -BW / 2, 0, BD / 2, BW / 2, 1.6 + BH + 1.9)], surface='wood'), [0, 40, 90, 200]), dynamic=True)}      # (dynamic out here: the kit drops it inside, and the map compile deletes a prop_dynamic of a static model)
