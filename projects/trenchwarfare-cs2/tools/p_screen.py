"""Hessian road screens (10 Dec 2026): hessian strips hung from a wire between pickets, as WW1 armies screened a road or track in view
of the enemy. Placed along the outer side of the trench -> woods runs (make_map.py, the woods skirmish) to break the long sightlines
across the open strip between the two runs without closing them (skink52: "not heaps, we still want some LOS gaps").

screen_hessian_a / _b: 128 u long (x, centred), on the ground at z 0, about 122 u high, two-sided. The strips are torn and some are
missing, so it reads as shot-through; the physics hull is one thin box (it stops movement; nobody reaches it anyway, it stands outside
the run's clip walls).
"""
import numpy as np
import geo
from noise import fbm
import shaders as S

L, TOP = 128.0, 118.0              # 128 u sections: the shell-hole ground is too broken for longer ones (patch_screens fits each)


def _strip(x0, x1, z_top, drop, seed, lod, rng, tear, slip=0.0):
    """one hanging strip from z_top down `drop` u, between x0 and x1: a gentle wave across, a sway along, a ragged hem; slip > 0: its
    right-hand corner has come off the wire and hangs that much lower"""
    nu = 4 if lod == 0 else 1
    nv = max(3, int(drop / 10)) if lod == 0 else 2
    u = np.linspace(0, 1, nu + 1); v = np.linspace(0, 1, nv + 1)
    U, V = np.meshgrid(u, v, indexing='ij')
    X = x0 + (x1 - x0) * U
    # the hem: ragged, shorter where torn
    hem = 1.0 - tear * (0.5 + 0.5 * np.sin(U * np.pi * rng.uniform(1.5, 3.5) + rng.uniform(0, 6)))
    Z = z_top - drop * V * hem - slip * U ** 1.5 * (1 - 0.6 * V)
    Y = (1.4 * np.sin(U * np.pi * 2 + seed) * (0.3 + V) + rng.uniform(-1.5, 1.5) * V ** 1.6
         + 0.8 * fbm(X * 0.05, Z * 0.05, seed, 2, seed=11))
    P = np.stack([X, Y, Z], -1)
    part = geo.frame(seed=seed)
    f = geo.surface(P, 'hessian', part)
    if f.face_normals()[:, 1].mean() > 0: f.F = f.F[:, ::-1]
    f.recompute_normals()
    b = geo.surface(P + [0, 0.25, 0], 'hessian', part); b.F = f.F[:, ::-1].copy(); b.recompute_normals()
    return f, b


def screen(seed=0, lod=0):
    rng = np.random.RandomState(seed)
    m = geo.Mesh()
    # pickets: rough poles, leaning a little, driven in
    poles = []
    for k, x in enumerate((-L / 2 + 4, rng.uniform(-6, 6), L / 2 - 4)):
        lean = rng.uniform(-3, 3); h = TOP + rng.uniform(4, 10)
        pts = np.array([[x, 3.5, -8.0], [x + lean * 0.5, 3.5 + rng.uniform(-1, 1), h * 0.55], [x + lean, 3.5 + rng.uniform(-1.5, 1.5), h]])
        m.add(geo.tube(pts, [2.6, 2.3, 1.9], sides=7 if lod == 0 else 5, mat='bark', part=geo.frame(seed=seed * 10 + k)))
        poles.append((x + lean, h))
    # wires: top (the strips hang from it) and a mid tie wire, sagging between the pickets
    for zw, sag in ((TOP + 1.5, 2.5), (64.0, 1.5)):
        for (xa, _), (xb, _) in zip(poles[:-1], poles[1:]):
            t = np.linspace(0, 1, 9 if lod == 0 else 3)
            pts = np.stack([xa + (xb - xa) * t, np.full_like(t, 2.4), zw - sag * np.sin(t * np.pi)], 1)
            m.add(geo.tube(pts, 0.35, sides=4, mat='wire', part=geo.frame(seed=seed + int(zw)), caps=False))
    # the hessian: lengths 22-46 u wide; a few gone, some torn short, some off the wire at one corner, small gaps between
    x = -L / 2 + 6
    while x < L / 2 - 8:
        w = rng.uniform(22, 46); x1 = min(x + w, L / 2 - 6)
        r = rng.rand()
        if r < 0.10:                                            # strip gone
            x = x1 + rng.uniform(0, 3); continue
        tear = rng.uniform(0.25, 0.55) if r < 0.30 else rng.uniform(0.0, 0.12)
        drop = TOP - rng.uniform(8, 18)                         # hem 8-18 u off the ground
        slip = rng.uniform(18, 34) if rng.rand() < 0.18 else 0.0
        f, b = _strip(x, x1, TOP + 1.0 - 2.5 * np.sin((x - poles[0][0]) / (L / 2) * np.pi) ** 2, drop, seed * 100 + int(x), lod, rng, tear, slip)
        m.add(f); m.add(b)
        x = x1 + rng.uniform(0.2, 2.5)
    return m


def specs():
    sh = {'wire': S.wire, 'bark': S.bark, 'hessian': S.burlap}
    hull = [np.array([[x, y, z] for x in (-L / 2, L / 2) for y in (-3.0, 5.0) for z in (0.0, TOP)])]
    out = {}
    for name, seed, hs in (('screen_hessian_a', 3, 'hessian_b'), ('screen_hessian_b', 8, 'hessian_c')):
        out[name] = dict(lods=[screen(seed, 0), screen(seed, 1)], lod_thresholds=[0.0, 30.0], size=512, ground=0.0, shaders=sh,
                         stock={'hessian': hs, 'bark': 'bark'}, surface='cloth', hulls=hull, res=1.0)
    return out
