"""Close-up trench kit, part 1: the props players already meet, rebuilt from real dimensions. Same names, origins, boxes and hulls as the first versions in p_misc
and p_trenchlife, except the two helmets: life size since 23 Dec 2026, lowest point at z 0 (toolkit.json lists this module last, so its specs replace those; TW_KIT_V1=1 brings the old ones back). Parts in tw_kit.py / tw_gunkit.py.
40 u = 1 m, z up. AI-generated (Claude) for skink52, 22 Dec 2026."""
import os, math
import numpy as np
import geo
import tw_gunkit as G, tw_gunmat as M
import tw_kit as T
from tw_kit import surf, disc, loft, strap, lump, bend, dent, superell, cube, nails

ATLAS = {'kit_trench': 2048, 'kit_shells': 2048, 'kit_gb': 2048, 'kit_de': 2048, 'kit_post': 2048, 'kit_room': 2048}
INK = (0.06, 0.055, 0.045); PALE = (0.50, 0.48, 0.42)
ell = lambda a, b, n: np.column_stack([a * np.cos(np.arange(n + 1) * 2 * np.pi / n), b * np.sin(np.arange(n + 1) * 2 * np.pi / n)])


# ---------------------------------------------------------------- helmets
MM = 0.04          # units per millimetre
# Mk I, measured: depth under the apex, half the crown's length, half its width (mm); from 98 on the brim, 35 mm in front and behind, 44.5 at the sides
BRO = np.array([(0, 0, 0), (0.7, 14, 11.5), (2.6, 29, 22.5), (5, 42.5, 31), (8, 52, 37.5), (13, 63.5, 46), (21, 77, 58), (29, 87, 67.5), (37, 94, 75), (45, 100, 81.5), (53, 105, 86.5), (61, 109, 90.5), (69, 112.5, 94.5), (77, 115, 97.5), (85, 117, 100), (92, 117.8, 101.6), (98, 119.2, 103.5), (103, 122.5, 107.5), (108, 128.5, 115), (112.5, 136.5, 125.5), (116, 145, 136.5), (118.3, 152.4, 145.9)], float)
BRS = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.column_stack([BRO[:, 0], BRO[:, 1:].mean(1)]), axis=0), axis=1))]; BRS /= BRS[-1]


def brodie_at(t, s, off=0.0):
    """the shell at angle t and s 0 (apex) .. 1 (rim); off: that much inside it"""
    from scipy.interpolate import PchipInterpolator as P
    d, x, y = (P(BRS, BRO[:, i])(s) * MM for i in range(3)); br = np.clip((s - 0.72) / 0.28, 0, 1); off = off * np.clip((1 - s) / 0.06, 0, 1); k = off * (1 - 0.8 * br)
    return np.stack([np.maximum(x - k, 0) * np.cos(t), np.maximum(y - k, 0) * np.sin(t), 120 * MM - d - off * (0.55 + 0.45 * br)], 1)


def rivet(k, p, n, r, h, mat):
    with k.at(p, geo.look_frame(np.asarray(n, float))): k.turn([(-0.05, r), (h * 0.35, r * 0.95), (h * 0.8, r * 0.62), (h, 0)], mat, 12, upto=0, share=('rv', round(r, 2)))


def shell_on(f, x, z, sd, t0=0.0, t1=np.pi):
    """point and outward normal where shell f passes x and z (None: x alone, on the flattest s given as z=('s', s)) on the side sd"""
    T_, S_ = np.meshgrid(np.linspace(t0, t1, 361), np.linspace(0.05, 0.995, 400), indexing='ij'); t, s = T_.ravel() * sd, S_.ravel(); P = f(t, s); i = int(np.argmin((P[:, 0] - x) ** 2 + (P[:, 2] - z) ** 2)) if not isinstance(z, tuple) else int(np.argmin((P[:, 0] - x) ** 2 + (np.abs(P[:, 1]) - z[1]) ** 2))
    p = P[i]; e = 1e-3; a = f(t[i:i + 1] + e, s[i:i + 1])[0] - p; b = f(t[i:i + 1], s[i:i + 1] + e)[0] - p; n = np.cross(b, a); n /= np.linalg.norm(n); return p, n if n @ np.array([p[0], p[1], 0.3]) > 0 else -n


def helmet_brodie(k):
    """Helmet, Steel, Mk I, life size: 306 x 293 x 120 mm, pressed manganese steel with a folded mild steel rim, sanded paint; one rivet in the crown and one split pin a side, on the brim"""
    with bend(k, lambda V: dent((2.2, -2.4, 3.6), 0.8, (-0.09, 0.09, -0.09))(dent((-5.6, 2.2, 0.2), 1.1, (0.02, 0, 0.07))(V))):
        with k.use(cast=0.5, smear=0.42, mud=0.55, rust=0.45, wear=0.8): disc(k, brodie_at, 48, 18 if k.lod < 3 else 26, 'brodie')
        with k.use(cast=0.3, dust=1.4, wear=0.3): disc(k, lambda t, s: brodie_at(t, s, 0.05), 48, 18, 'brodie', flip=True, upto=1)
        q = np.array([brodie_at(np.array([a]), np.array([1.0]))[0] for a in np.linspace(0, 2 * np.pi * 49 / 48, 50)])
        with k.use(wear=2.0, rust=0.9, mud=0.5): k.pipe(q, 0.07, 'brodie', n=6, steps=1, caps=False, upto=2)
    for sd in (-1, 1):
        p, n = shell_on(brodie_at, 0.0, ('y', 115.5 * MM), sd); rivet(k, p, n, 0.14, 0.06, 'brodie')
        with k.at((0, sd * 4.55, p[2] - 0.12), geo.rot('x', -sd * 24)): k.box(-0.30, -0.42, -0.05, 0.30, 0.42, 0.0, 'iron', bev=0.02, axis='z', corner=0.08, upto=0)          # strap lug under the brim, and its wire loop
        k.pipe([(-0.52, sd * 4.12, p[2] - 0.02), (-0.45, sd * 3.95, p[2] - 0.10), (0.45, sd * 3.95, p[2] - 0.10), (0.52, sd * 4.12, p[2] - 0.02)], 0.045, 'steel', n=5, steps=2, upto=0)
    rivet(k, (0, 0, 120 * MM - 0.045), (0, 0, 1), 0.15, 0.056, 'brodie')
    # liner: oilcloth band, the net's crown, the chinstrap tucked in
    with k.use(dust=1.3): loft(k, [(0.45, superell(3.95, 3.45, 2, 28)), (1.5, superell(3.85, 3.35, 2, 28)), (2.2, superell(3.45, 3.0, 2, 28))], 'oilcloth', caps=(0, 0), inside=True, upto=1)
    disc(k, lambda t, s: np.stack([3.5 * s * np.cos(t), 3.05 * s * np.sin(t), 3.2 - 1.0 * s ** 2], 1), 16, 4, 'oilcloth', flip=True, upto=1)
    strap(k, [(0, 3.95, 0.36), (-0.9, 3.4, 0.10), (-2.4, 1.7, 0.08), (-2.6, -0.9, 0.08), (-1.2, -3.2, 0.10), (0, -3.95, 0.36)], 0.62, 0.08, 'leather', up=(0, 0.05, 1), upto=1)


SX, SZ, SH = -10.5, 61.0, 115.0          # M1916, mm: middle of the crown behind the middle of the box, foot of the crown, height above it


def stahl_rim(t):
    """radius from the crown's middle and height of the rim (mm): visor edge 30 up, S-curve down to the skirts at 0, 6 at the back"""
    c, n = np.cos(t), np.sin(t); a = np.where(c > 0, 165.5, 144.5); R = 1 / np.sqrt((c / a) ** 2 + (n / 119.0) ** 2) * (1 - 0.055 * np.exp(-((np.abs(np.arctan2(n, c)) - 0.86) / 0.26) ** 2)); x = SX + R * c
    return R, (30.0 - 4.0 * np.clip(np.abs(R * n) / 82.0, 0, 1) ** 2) * M.smoothstep(28.0, 92.0, x) + 6.0 * M.smoothstep(-100.0, -155.0, x)


_W = np.linspace(0, np.pi, 721); _D = np.r_[0, np.cumsum(1 + 1.5 * np.exp(-((_W[1:] - 0.82) / 0.24) ** 2))]; _D *= np.pi / _D[-1]


def stahl_at(t, s, off=0.0):
    t = np.mod(np.asarray(t, float) + np.pi, 2 * np.pi) - np.pi; t = np.sign(t) * np.interp(np.abs(t), _D, _W)          # closer steps where the rim drops from the visor to the skirts
    c, n = np.cos(t), np.sin(t); Rr, zr = stahl_rim(t); s1 = 0.60; o = off / MM * np.clip((1 - s) / 0.06, 0, 1); a = np.clip(s / s1, 0, 1) * np.pi / 2; q = np.clip((s - s1) / (1 - s1), 0, 1); rb = (np.abs(c / (110.5 - o)) ** 2.35 + np.abs(n / (96.0 - o)) ** 2.35) ** (-1 / 2.35)
    u = np.clip(np.sin(a), 0, 1); r = rb * u ** (2 / 2.7); z = SZ + (SH - o) * np.clip(np.cos(a), 0, 1) ** (2 / 2.7); f = M.smoothstep(0.35, 0.85, c); e = 1.85 - 0.30 * f; w = 1.15 + 0.75 * f
    r = np.where(q > 0, rb + (Rr - o * 0.6 - rb) * q ** e, r); z = np.where(q > 0, SZ + (zr - SZ) * (1 - (1 - q) ** w), z); return np.stack([SX + r * c, r * n, z], 1) * MM


def helmet_stahl(k):
    """Stahlhelm M1916, size 64, life size: 310 x 238 x 176 mm. Deep pressed crown, visor and neck guard in one, turned-under rim, stepped ventilation lugs, three flat liner rivets, two chinstrap rivets"""
    with bend(k, dent((-2.4, 2.8, 5.2), 1.1, (0.07, -0.10, -0.10))):
        with k.use(cast=0.12, smear=0.42, mud=1.2, rust=0.4, wear=0.9): disc(k, stahl_at, 50, 20 if k.lod < 3 else 26, 'stahl')
        with k.use(cast=0.1, dust=1.4, wear=0.3): disc(k, lambda t, s: stahl_at(t, s, 0.05), 50, 20, 'stahl', flip=True, upto=1)
        q = np.array([stahl_at(np.array([a]), np.array([1.0]))[0] for a in np.linspace(0, 2 * np.pi * 51 / 50, 52)])
        with k.use(wear=2.0, rust=0.8, mud=0.9): k.pipe(q * [0.998, 0.998, 1] + [0, 0, 0.045], 0.06, 'stahl', n=6, steps=1, caps=False, upto=2)
    with k.use(wear=0.35, rust=0.25, smear=0.2):
        for sd in (-1, 1):
            p, n = shell_on(stahl_at, 0.52, 4.80, sd); n = np.array([n[0] * 0.3, sd * math.cos(math.radians(15)), math.sin(math.radians(15))]); n /= np.linalg.norm(n)
            with k.at(p - 0.06 * n, geo.look_frame(n)): k.turn([(0, 0.38), (0.15, 0.38), (0.19, 0.35), (0.20, 0.28), (0.56, 0.28), (0.60, 0.25), (0.60, 0.12), (0.2, 0.12), (0.2, 0)], 'stahl', 14, upto=2, share='lug')
            p, n = shell_on(stahl_at, 2.36, 3.68, sd); rivet(k, p, n, 0.23, 0.07, 'stahl'); p, n = shell_on(stahl_at, -1.12, 1.20, sd); rivet(k, p, n, 0.20, 0.12, 'stahl')
        t = np.full(400, np.pi); s = np.linspace(0.2, 0.98, 400); P = stahl_at(t, s); rivet(k, P[int(np.argmin(np.abs(P[:, 2] - 3.36)))], (-1, 0, 0.02), 0.23, 0.07, 'stahl')
    # liner: leather band with its three folded pads
    with k.at((SX * MM, 0, 0)):
        loft(k, [(2.1, superell(4.15, 3.55, 2.1, 28)), (3.5, superell(4.05, 3.45, 2.1, 28))], 'leather', caps=(0, 0), inside=True, upto=1)
        for i in range(3): a = 2.1 * i; surf(k, lambda u, v, a=a: np.stack([(3.9 - 2.7 * v) * np.cos(a + (u - 0.5) * (1.7 - 0.9 * v)), (3.3 - 2.3 * v) * np.sin(a + (u - 0.5) * (1.7 - 0.9 * v)), 2.3 + 2.7 * v - 0.9 * v * v], 1), 6, 4, 'leather', flip=True, upto=1)
    # chinstrap, fallen forward under the visor
    with k.use(smear=0.4):
        strap(k, [(-1.1, 3.45, 1.35), (-0.8, 3.50, 0.5), (0.5, 3.45, 0.06), (2.6, 3.0, 0.06), (4.5, 1.5, 0.06), (5.1, -0.3, 0.06), (4.2, -2.0, 0.06), (2.0, -3.3, 0.06), (0.4, -3.45, 0.06), (-0.8, -3.50, 0.5), (-1.1, -3.45, 1.35)], 0.58, 0.07, 'leather', steps=3, upto=2)
    with k.at((4.9, 0.8, 0.13), geo.rot('z', 108)): k.pipe([(-0.28, -0.40, 0), (0.28, -0.40, 0), (0.28, 0.40, 0), (-0.28, 0.40, 0), (-0.28, -0.40, 0)], 0.045, 'steel', n=5, steps=1, caps=False, upto=0)


# ---------------------------------------------------------------- brazier
def brazier(k):
    """trench brazier: a 5 gallon oil drum with its top cut out and rows of holes punched in with a pick, on three flat-iron legs, a wire bail, burning coke"""
    R = 7.35; z0, z1 = 5.0, 23.5; hot = dict(hz0=3.0, hz1=11.0, wear=1.2, rust=1.0)
    wob = lambda V: V * [1, 1, 1] + np.column_stack([0.16 * np.sin(V[:, 1] * 0.5 + V[:, 2] * 0.25), 0.18 * np.sin(V[:, 0] * 0.45 + 1.0 + V[:, 2] * 0.2), 0 * V[:, 0]])
    dn = dent((-6.4, 4.0, 17.5), 3.2, (0.34, -0.20, 0))
    with bend(k, lambda V: dn(wob(V))), k.use(**hot):
        up = np.array([[0, 0, 1], [0, 1, 0], [-1, 0, 0]], float).T          # x of the jacket runs up
        up = np.array([[0, 0, -1], [0, 1, 0], [1, 0, 0]], float)
        if k.lod > 1: k.q = 30 / 16.0          # as many sides as the rest of the drum
        rough = lambda V: V + 0.13 * np.stack([T.fbm(V[:, 0] * 2.2 + q_, V[:, 1] * 2.2, V[:, 2] * 2.2, 2, seed=31 + int(q_)) for q_ in (0, 7, 13)], 1) * (k.lod == 0)          # holes knocked through, not drilled
        with bend(k, rough), k.at((0, 0, 0), up): k.jacket(7.0, 20.4, R - 0.05, 0.42, 11, 4, 0.72, 'burnt', hs=16)
        k.q = 1.0; tol, k.tol = k.tol, min(k.tol, 0.2)
        k.turn([(z0, 0), (z0, R - 0.5), (z0 + 0.1, R + 0.02), (z0 + 0.45, R + 0.06), (z0 + 0.6, R - 0.08), (7.6 if k.lod > 1 else 7.0, R - 0.06)], 'burnt', 30, axis='z')
        k.turn([(6.9, R - 0.05), (7.05, R + 0.20), (7.35, R + 0.20), (7.5, R - 0.03)], 'burnt', 28, axis='z', upto=1)
        k.turn([(20.3, R - 0.05), (20.45, R + 0.20), (20.75, R + 0.20), (20.9, R - 0.05)], 'burnt', 28, axis='z', upto=1)
        rag = lambda V: V + np.column_stack([0 * V[:, 0], 0 * V[:, 0], np.where(V[:, 2] > 23, 0.30 * np.sin(np.arctan2(V[:, 1], V[:, 0]) * 7.0) + 0.22 * np.sin(np.arctan2(V[:, 1], V[:, 0]) * 17.0 + 1), 0)])
        with bend(k, rag): k.turn([(19.8 if k.lod > 1 else 20.6, R - 0.05), (z1 - 0.1, R - 0.02), (z1, R - 0.05), (z1 - 0.1, R - 0.18), (17.0, R - 0.30)], 'burnt', 36 if k.lod < 2 else 30, axis='z')
        k.tol = tol
    # coke heap
    with bend(k, lambda V: V + np.column_stack([0 * V[:, 0], 0 * V[:, 0], 0.55 * T.fbm(V[:, 0] * 0.6, V[:, 1] * 0.6, 0 * V[:, 0], 3, seed=5)])): disc(k, lambda t, s: np.stack([6.6 * s * np.cos(t), 6.6 * s * np.sin(t), 20.3 - 1.7 * s ** 2], 1), 20, 6, 'embers')
    g = np.random.RandomState(4)
    for i in range(20): a = i * 2.4; r = 5.5 * math.sqrt((i + 0.4) / 20); lump(k, (r * math.cos(a), r * math.sin(a), 20.5 - 0.036 * r * r + g.uniform(-0.1, 0.3)), g.uniform(0.9, 1.5), 'embers', 100 + i, n=6, rough=0.75, sq=(1, 0.8, 0.7), upto=1)
    # legs: flat iron bolted to the drum and bent out to a foot
    for i in range(3):
        with k.at((0, 0, 0), geo.rot('z', 120.0 * i)), k.inst('leg'), k.use(mud=2.2, rust=1.2):
            strap(k, [(R + 0.14, 0, 10.4), (R + 0.16, 0, 5.4), (8.1, 0, 2.2), (8.6, 0, 0.35), (9.0, 0, 0.1), (9.85, 0, 0.08)], 1.05, 0.22, 'iron', up=(1, 0, 0.35), steps=4)
            for z in (9.6, 6.3): k.bolt((R + 0.26, 0, z), (1, 0, 0), r=0.32, h=0.25, mat='iron')
    # wire bail, hanging down one side
    for sd in (-1, 1): k.turn([(-0.12, 0.42), (0.12, 0.42), (0.12, 0.2), (-0.12, 0.2), (-0.12, 0.42)], 'iron', 8, axis='y', c=(0, sd * (R + 0.18), 21.6), upto=0, share='ear')
    a = np.linspace(-90, 90, 13); k.pipe([(-(R + 0.35) * math.cos(math.radians(q)) * 0.99, (R + 0.28) * math.sin(math.radians(q)), 21.6 - 6.2 * math.cos(math.radians(q))) for q in a], 0.13, 'wire', n=6, steps=2)
    # two bars laid across the top for the mess tins
    for y, w in ((-2.1, 3), (2.4, -4)): 
        with k.at((0, y, 23.62), geo.rot('z', w)), k.use(rust=1.4): k.rod((-7.0, 0, 0), (7.0, 0, 0), 0.22, 'iron', n=6)


# ---------------------------------------------------------------- lantern
def lantern(k):
    """hurricane lantern of the pattern in use from the 1900s: tubular frame, fount, bulged globe in a wire guard, vented hood, wire bail"""
    p = dict(rust=0.9, wear=1.1); tol, k.tol = k.tol, min(k.tol, 0.22)
    with k.use(mud=0.5, **p): k.turn([(0.02, 0), (0.02, 1.95), (0.10, 2.12), (0.28, 2.16), (0.40, 2.06), (0.52, 2.10), (1.35, 2.10), (1.62, 1.98), (1.80, 1.62), (1.92, 1.20)], 'green', 24, axis='z')          # fount
    with k.use(**p):
        k.turn([(1.86, 1.18), (2.05, 1.20), (2.62, 1.14), (2.70, 1.24), (2.86, 1.26), (2.92, 1.12)], 'green', 20, axis='z')                                                # burner cone and globe plate
        for i in range(12): a = i * math.pi / 6; k.bolt((1.185 * math.cos(a), 1.185 * math.sin(a), 2.32), (math.cos(a), math.sin(a), 0), r=0.11, h=0.02, mat='void', kind='rivet')
    with k.use(z0=2.9, z1=5.9, dust=0.6): k.turn([(2.88, 1.08), (3.15, 1.22), (3.6, 1.52), (4.1, 1.68), (4.6, 1.64), (5.2, 1.40), (5.7, 1.14), (5.9, 1.08)], 'glass', 24, axis='z')
    with k.use(smear=0.25, **p):
        k.turn([(5.78, 1.02), (5.74, 2.22), (5.80, 2.32), (5.90, 2.30), (6.05, 1.75), (6.22, 1.12), (6.30, 1.04), (7.35, 1.04), (7.42, 1.12), (7.56, 1.12), (7.60, 1.02)], 'green', 24, axis='z')          # top plate and chimney
        k.turn([(7.55, 0.98), (7.60, 1.34), (7.95, 1.40), (8.02, 1.36), (8.10, 1.12), (8.32, 0.60), (8.40, 0)], 'green', 22, axis='z')                                       # hood
        for i in range(14): a = i * 2 * math.pi / 14; k.bolt((1.375 * math.cos(a), 1.375 * math.sin(a), 7.80), (math.cos(a), math.sin(a), 0), r=0.105, h=0.02, mat='void', kind='rivet')
        for sd in (-1, 1):          # the air tubes, each with its seam
            k.pipe([(sd * 1.75, 0, 0.95), (sd * 2.30, 0, 1.05), (sd * 2.72, 0, 1.75), (sd * 2.80, 0, 3.0), (sd * 2.80, 0, 5.2), (sd * 2.72, 0, 6.35), (sd * 2.25, 0, 6.98), (sd * 0.95, 0, 7.05)], 0.31, 'green', n=9, steps=4, caps=False)
            k.box(sd * 2.98, -0.24, 5.9, sd * 3.10, 0.24, 6.75, 'green', bev=0.03, upto=0)
            k.bolt((sd * 3.08, 0, 6.5), (sd, 0, 0), r=0.17, h=0.12, mat='iron', kind='rivet')
    k.rod((0, 1.05, 2.42), (0, 2.75, 2.30), 0.075, 'brass', n=6, upto=1); k.turn([(2.72, 0), (2.72, 0.30), (2.86, 0.33), (3.02, 0.30), (3.05, 0)], 'brass', 10, axis='y', c=(0, 0, 2.28), upto=1)                    # wick wheel
    with k.at((-1.15, -1.05, 1.72), geo.rot('y', -14) @ geo.rot('x', 14)): k.turn([(0, 0.42), (0.26, 0.42), (0.32, 0.36), (0.32, 0)], 'brass', 12, axis='z', upto=1)                 # filler cap
    k.tol = tol
    # wire guard round the globe, foot guard
    for i in range(8):
        a = math.radians(22.5 + 45 * i); c, s = math.cos(a), math.sin(a)
        with k.inst('gw'): k.pipe([(1.24 * c, 1.24 * s, 2.80), (1.72 * c, 1.72 * s, 3.3), (2.02 * c, 2.02 * s, 4.1), (2.06 * c, 2.06 * s, 5.0), (2.14 * c, 2.14 * s, 5.78)], 0.065, 'wire', n=5, steps=2, caps=False, upto=1)
    k.torus(2.06, 0.065, 'wire', axis='z', c=(0, 0, 4.45), n=24, m=5, upto=1)
    for i in range(6):
        a = math.radians(30 + 60 * i); c, s = math.cos(a), math.sin(a)
        with k.inst('fw'): k.pipe([(1.30 * c, 1.30 * s, 2.0), (2.25 * c, 2.25 * s, 1.75), (2.62 * c, 2.62 * s, 0.9), (2.72 * c, 2.72 * s, 0.08)], 0.08, 'wire', n=5, steps=2, caps=False, upto=1)
    k.torus(2.72, 0.085, 'wire', axis='z', c=(0, 0, 0.085), n=28, m=5, upto=2)
    a = np.radians(np.linspace(0, 180, 23)); k.pipe([(3.28, 0, 6.3), (3.26, 0, 7.4)] + [(3.26 * math.cos(q), 0.12 * math.sin(3 * q), 8.6 + 3.5 * math.sin(q)) for q in a] + [(-3.26, 0, 7.4), (-3.28, 0, 6.3)], 0.085, 'wire', n=6, steps=1)


# ---------------------------------------------------------------- periscope
def periscope(k):
    """Periscope No. 9 Mk II: khaki deal box hinged in the middle, mirrors 22.5 in apart, tin-bound ends, its iron spike lashed to a stake; leans 16 degrees on the parapet"""
    W, D, t = 2.05, 1.52, 0.22; z0, z1 = 15.6, 42.0; u0, u1 = 38.3, 41.7; e0, e1 = 16.1, 19.5; par = dict(wear=1.2)
    with k.at((0, 0, 0), geo.rot('y', -16)):
        with k.use(gx=0, gz=1, seed=3, **par):
            for i, sd in enumerate((-1, 1)): k.box(-D, sd * W, z0, D, sd * (W - t), z1, 'pwood', bev=0.06, axis='z')                                                    # sides
            front = lambda a, b, **q: k.box(-D - 0.02, -W + t * 0.5, a, -D + t, W - t * 0.5, b, 'pwood', bev=0.05, axis='z', **q); back = lambda a, b, **q: k.box(D + 0.02, -W + t * 0.5, a, D - t, W - t * 0.5, b, 'pwood', bev=0.05, axis='z', **q)
            front(z0, u0); front(u1, z1); back(e1, z1); back(z0, e0)
        with k.use(gx=1, seed=9): k.box(-D - 0.05, -W - 0.05, z1 - 0.02, D + 0.05, W + 0.05, z1 + 0.26, 'pwood', bev=0.06, axis='z', corner=0.1); k.box(-D, -W, z0 - 0.2, D, W, z0 + 0.02, 'pwood', bev=0.05, axis='z', upto=2)
        for s, zc in ((1, (u0 + u1) / 2), (-1, (e0 + e1) / 2)):          # black inside, and the mirror at 45 degrees
            for sd in (-1, 1): surf(k, lambda u, v, sd=sd, zc=zc: np.stack([(u - 0.5) * (2 * D - 0.4), 0 * u + sd * (W - t - 0.01), zc + (v - 0.5) * 4.6], 1), 1, 1, 'soot', flip=sd < 0, upto=1, lo=(1, 1))
            q = 1 if s > 0 else -1          # upper one looks towards -x, lower one towards +x, both reflect along the box
            surf(k, lambda u, v, q=q, zc=zc: np.stack([(u - 0.5) * 2 * (D - t), (v - 0.5) * 2 * (W - t), zc + q * (u - 0.5) * 2.9 + 0 * v], 1), 1, 1, 'mirror', flip=s > 0, lo=(1, 1))
            surf(k, lambda u, v, zc=zc, q=q: np.stack([(u - 0.5) * 2 * (D - t), (v - 0.5) * 2 * (W - t), 0 * u + zc - q * 2.1], 1), 1, 1, 'soot', flip=s < 0, upto=1, lo=(1, 1))
        with k.use(wear=1.8, rust=0.9):
            for z, h in ((z0 + 0.05, 0.55), (28.4, 0.45), (29.5, 0.45), (z1 - 0.6, 0.55)):                                                                             # tin bands
                loft(k, [(z, superell(D + 0.09, W + 0.09, 14, 24)), (z + h, superell(D + 0.09, W + 0.09, 14, 24))], 'khaki', caps=(0, 0), upto=1)
                for y in (-1.5, 0, 1.5): nails(k, [(D + 0.09, y, z + h / 2)], (1, 0, 0), r=0.10, mat='iron')
            for sd in (-1, 1): k.box(D + 0.02, sd * (W - 0.02), e0 - 0.4, D + 0.12, sd * (W - 0.42), e1 + 4.4, 'khaki', bev=0.03, axis='z', upto=1)                  # runners of the shutter
            k.box(D + 0.02, -W + 0.4, e1 - 0.35, D + 0.10, W - 0.4, e1 + 0.15, 'khaki', bev=0.02, upto=1)
            for y in (-1.0, 1.0): k.box(-D - 0.10, y - 0.35, 28.2, -D, y + 0.35, 30.1, 'iron', bev=0.03, upto=1); k.rod((-D - 0.10, y - 0.35, 29.15), (-D - 0.10, y + 0.35, 29.15), 0.11, 'iron', n=6, upto=0)          # hinges
            k.pipe([(0.5, W + 0.12, 28.0), (0.5, W + 0.22, 29.6), (0.5, W + 0.22, 30.4), (0.2, W + 0.12, 30.5)], 0.08, 'iron', n=5, steps=2, upto=0)                                                # hook
        k.ext(G.rect(-1.42, e1 + 0.5, 1.42, e1 + 3.6), D + 0.02, D + 0.05, 'paper', 'x', bev=0, fx=('img', 0), caps=(0, 1), upto=1)
        # hessian strip tied round the head as cover
        def wrap(u, v):
            a = u * 2 * np.pi; q = superell(1.0, 1.0, 5, 1)[0, 0]; n = 5.0; c, s = np.cos(a), np.sin(a); r = (np.abs(c) ** n + np.abs(s) ** n) ** (-1 / n); z = 31.6 + 4.6 * v + 0.35 * np.sin(a * 2 + v) * (0.4 + v); p = 0.16 + 0.10 * np.sin(z * 3.1 + 2.0 * np.sin(a)) + 0.10 * np.abs(np.sin(5 * a)) * (1 - np.abs(2 * v - 1))
            return np.stack([(D + p) * r * c, (W + p) * r * s, z], 1)
        with k.use(seed=4): surf(k, wrap, 26, 10, 'burlap', upto=2)
        for z in (32.6, 35.1): loft(k, [(z, superell(D + 0.36, W + 0.36, 5, 20)), (z + 0.16, superell(D + 0.40, W + 0.40, 5, 20)), (z + 0.3, superell(D + 0.34, W + 0.34, 5, 20))], 'cord', caps=(0, 0), upto=0)
        # spike and stake
        k.box(-0.16, -0.55, 8.2, 0.16, 0.55, z0 - 0.1, 'iron', bev=0.05, axis='z', upto=2); k.box(-0.7, -1.0, z0 - 0.42, 0.7, 1.0, z0 - 0.18, 'iron', bev=0.05, upto=1)
        with k.use(gx=0, gz=1, seed=12, mud=5.0), bend(k, lambda V: V + np.column_stack([0.12 * np.sin(V[:, 2] * 0.5), 0.10 * np.cos(V[:, 2] * 0.4), 0 * V[:, 0]])), k.fine(0.3): k.turn([(-0.1, 0), (-0.1, 0.98), (2, 1.05), (8, 0.98), (13.2, 0.92), (13.4, 0.80), (13.4, 0)], 'bark', 11, axis='z', c=(1.0, 0, 0))
        for i, z in enumerate((9.0, 9.32, 9.64, 12.0, 12.32, 12.64)):
            with k.at((0.75, 0, z), geo.rot('x', 3 - 2 * (i % 3)) @ geo.rot('y', 2 * (i % 2))): loft(k, [(-0.1, superell(1.30, 1.08, 2.4, 14)), (0, superell(1.42, 1.18, 2.4, 14)), (0.1, superell(1.30, 1.08, 2.4, 14))], 'wire', caps=(0, 0), upto=1, share='lash')


def serif_font(size):
    from PIL import ImageFont
    for p in ('C:/Windows/Fonts/timesbd.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf', '/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf'):
        if os.path.exists(p): return ImageFont.truetype(p, size)
    return M.font(size)


def label_img(lines, w=512, h=560, bg=(0.44, 0.405, 0.31), ink=(0.09, 0.08, 0.07), frame=True, sizes=None, serif=False):
    """printed label: lines of type; sizes = letter heights as shares of h"""
    from PIL import Image, ImageDraw
    im = Image.new('RGB', (w, h), tuple(int(c * 255) for c in bg)); d = ImageDraw.Draw(im); col = tuple(int(c * 255) for c in ink); sizes = sizes or [0.7 / len(lines)] * len(lines)
    if frame: d.rectangle((w * 0.03, h * 0.03, w * 0.97, h * 0.97), outline=col, width=max(2, h // 90))
    y = (h - sum(sizes) * h * 1.35) / 2
    for t, s in zip(lines, sizes):
        f = (serif_font if serif else M.font)(max(6, int(s * h * 1.25))); wd = d.textlength(t, font=f); q = Image.new('L', (max(1, int(wd)) + 4, int(s * h * 1.7)), 0); ImageDraw.Draw(q).text((0, 0), t, fill=255, font=f); mx = int(w * 0.86)
        if q.width > mx: q = q.resize((mx, q.height), Image.LANCZOS)
        im.paste(col, ((w - q.width) // 2, int(y)), q); y += s * h * 1.35
    return np.asarray(im, np.float32) / 255


# ---------------------------------------------------------------- gas gong
def gong(k):
    """gas alarm: a fired heavy brass case (150 mm class) hung mouth down from a bracket on a post, an old bolt on a cord to beat it with"""
    with k.use(gx=0, gz=1, mud=7, seed=2), bend(k, lambda V: V + np.column_stack([0.22 * np.sin(V[:, 2] * 0.09), 0.18 * np.sin(V[:, 2] * 0.07 + 1), 0 * V[:, 0]]) * np.clip(V[:, 2:3] / 20, 0, 1)):
        k.turn([(0, 0), (0, 1.62), (10, 1.60), (30, 1.52), (50, 1.45), (62.2, 1.38), (63.6, 1.10), (64, 0)], 'bark', 14, axis='z')
    with k.use(gx=1, seed=5):
        k.box(-1.6, -0.85, 58.6, 12.9, 0.85, 60.5, 'oak', bev=0.14); 
        with k.at((1.0, 0, 50.6), geo.rot('y', -49)): k.box(-0.3, -0.62, -0.65, 12.0, 0.62, 0.65, 'oak', bev=0.12)          # brace
    for x, z in ((-0.6, 59.0), (0.5, 60.0)): k.bolt((x, 0.85, z), (0, 1, 0), r=0.30, h=0.20, mat='iron', kind='rivet')
    c = 9.4
    for i in range(3): k.turn([(x_, r_) for x_, r_ in ((-0.10, 1.32), (0, 1.42), (0.10, 1.32))], 'wire', 10, axis='x', c=(c - 0.3 + 0.28 * i, 0, 59.45), upto=0, share='turns')
    k.pipe([(c, 0.35, 58.3), (c, 0.75, 56.6), (c, 1.6, 54.5), (c, 2.3, 53.1), (c, 2.3, 52.2)], 0.10, 'wire', n=6, steps=3); k.pipe([(c, -0.35, 58.3), (c, -0.75, 56.6), (c, -1.6, 54.5), (c, -2.3, 53.1), (c, -2.3, 52.2)], 0.10, 'wire', n=6, steps=3)
    # case: head up, struck primer, rim, slight taper, mouth down and dented where it is beaten
    H = 14.0
    with k.at((c, 0, 52.4 - H), geo.rot('y', 1.5) @ geo.rot('x', -1.0)), bend(k, dent((c - 2.8, 1.4, 42.5), 1.3, (0.40, -0.20, 0))), k.use(hand=0.0):
        k.turn([(0.35, 2.88), (0.02, 2.92), (0, 3.02), (0.25, 3.06), (6, 3.16), (13.2, 3.28), (13.45, 3.28), (13.5, 3.12), (13.62, 3.12), (13.66, 3.54), (13.96, 3.54), (14.0, 3.46), (14.0, 0.62), (13.93, 0.60), (13.93, 0)], 'brass', 30, axis='z')
        with k.use(soot=0.5): k.turn([(13.0, 0), (13.0, 2.9), (6, 2.95), (0.35, 2.88)], 'dark', 24, axis='z', upto=2)
    # striker
    k.pipe([(1.5, 0.6, 57.6), (2.3, 1.7, 52), (3.4, 2.5, 46.5), (4.6, 2.7, 42.6)], 0.10, 'cord', n=5, steps=3)
    with k.at((4.65, 2.7, 42.5), geo.rot('y', 6)): k.turn([(-7.6, 0), (-7.6, 0.44), (-7.45, 0.50), (0.0, 0.50), (0.15, 0.62), (0.15, 0.86), (0.8, 0.86), (0.95, 0.72), (0.95, 0)], 'iron', 10, axis='z')
    for z in (58.0, 57.2): k.turn([(z, 1.52), (z + 0.09, 1.60), (z + 0.18, 1.52)], 'cord', 12, axis='z', upto=0)


# ---------------------------------------------------------------- ammunition box with 3-inch Stokes bombs
def stokes(k, roll=0.0):
    """3-inch Stokes bomb along +x, base plug and perforated cartridge container at x 0: body 3 in across, 11 in long, head with its Pistol No. 146"""
    R = 1.52
    with k.at((0, 0, 0), geo.rot('x', roll)):
        with k.use(wear=0.8): k.turn([(2.55, 0), (2.55, R - 0.2), (2.72, R), (3.25, R), (3.28, R - 0.05), (12.9, R - 0.05), (12.95, R), (13.5, R), (13.7, R - 0.18), (13.75, 0)], 'buff', 16, share='sbody')
        k.turn([(0, 0), (0, 0.42), (0.12, 0.52), (2.6, 0.52)], 'steel', 10, share='scart', upto=2)
        for i in range(8):
            a = i * math.pi / 2 + (i // 4) * math.pi / 4
            k.bolt((0.8 + 0.9 * (i // 4), 0.52 * math.cos(a), 0.52 * math.sin(a)), (0, math.cos(a), math.sin(a)), r=0.13, h=0.02, mat='void', kind='rivet')
        for x, m in ((11.2, 'red'), (9.6, 'green')): k.turn([(x, R - 0.045), (x, R - 0.03), (x + 0.45, R - 0.03), (x + 0.45, R - 0.045)], m, 16, share='sb' + m, upto=1)
        k.turn([(13.7, 0.85), (14.2, 0.85), (14.25, 0.70), (15.0, 0.70), (15.1, 0.60), (15.1, 0)], 'bright', 12, share='sfuze', upto=2); k.box(13.8, -0.16, 0.72, 15.1, 0.16, 0.86, 'steel', bev=0.03, share='slev', upto=0)


def ammo_box(k):
    """open transit box: grooved boards, end battens, rope beckets, bombs bedded in notched racks; the lid stands against its side"""
    L, W, H, t = 17.0, 11.0, 14.0, 0.72; o = dict(smear=0.35, mud=2.6)
    for sd in (-1, 1):
        for lv in range(2):
            with k.use(gx=1, seed=10 + lv + sd, tone=0.3 * lv, **o): k.box(-L + t, sd * W, lv * 7.03, L - t, sd * (W - t), lv * 7.03 + 6.97, 'pwood', bev=0.10, axis='x')
            with k.use(gx=0, gy=1, seed=20 + lv + sd, tone=0.2, **o): k.box(sd * L, -W, lv * 7.03, sd * (L - t), W, lv * 7.03 + 6.97, 'pwood', bev=0.10, axis='y')
        with k.use(gx=0, gz=1, seed=30 + sd, **o):
            for y in (-8.6, 8.6): k.box(sd * L, y - 1.2, 0.3, sd * (L + 0.75), y + 1.2, H - 0.2, 'pwood', bev=0.14, axis='z')
        with k.use(gx=0, gy=1, seed=40 + sd, **o): k.box(sd * L, -7.3, 9.6, sd * (L + 0.75), 7.3, 11.6, 'pwood', bev=0.14, axis='y')
        k.pipe([(sd * (L + 0.5), -3.6, 9.9), (sd * (L + 1.3), -3.5, 9.2), (sd * (L + 2.2), -2.3, 7.3), (sd * (L + 2.35), 0, 6.5), (sd * (L + 2.2), 2.3, 7.3), (sd * (L + 1.3), 3.5, 9.2), (sd * (L + 0.5), 3.6, 9.9)], 0.42, 'rope', n=8, steps=4)
        nails(k, [(sd * (L + 0.75), y, z) for y in (-9.1, -8.1, 8.1, 9.1) for z in (1.6, 5.4, 8.6, 12.6)], (sd, 0, 0), r=0.17)
        nails(k, [(x, sd * W, z) for x in (-L + 0.35, L - 0.35) for z in (1.2, 5.6, 8.2, 12.8)], (0, sd, 0), r=0.17)
    for i in range(4):
        with k.use(gx=1, seed=50 + i): k.box(-L + 0.1, -W + 0.1 + 5.45 * i, 0.05, L - 0.1, -W + 5.45 * (i + 1), 0.8, 'pwood', bev=0.06, axis='x', upto=2)
    for x in (-9, 9):
        with k.use(gx=0, gy=1, seed=60, mud=3): k.box(x - 1.3, -W, -0.80, x + 1.3, W, 0.05, 'oak', bev=0.12, axis='y')
    # racks and bombs: a full layer below, three taken from the top
    y0, p = -W + t + 0.15, 4.02; N = 5
    for i, x in enumerate((-13.6, -4.6, 3.6, 12.6)):
        pts = [(y0, 7.4)] + [(y0 + p * (j + 0.5) + 1.56 * math.sin(math.radians(a)), 10.3 - 1.62 * math.cos(math.radians(a))) for j in range(N) for a in (-62, -30, 0, 30, 62)] + [(y0 + N * p, 7.4)]
        with k.use(gx=0, gy=1, seed=70 + i): k.ext(pts, x - 0.4, x + 0.4, 'pine', 'x', bev=0, upto=2)
    with k.use(gx=1, seed=80): k.box(-L + t, y0, 6.5, L - t, y0 + N * p, 7.4, 'pine', bev=0.05, axis='z', upto=2)
    for j in range(N):
        for q in (0, 1):
            if (j, q) in ((1, 0), (3, 1), (4, 1)): continue
            with k.at((-0.35 if q else 0.35, y0 + p * (j + 0.5), 10.3), geo.rot('z', 180 * (1 - q))): stokes(k, 40 * j + 25 * q + (0 if (j, q) != (2, 1) else -105))
    # lid
    with k.at((0, -15.3, 9.2), geo.euler(0, 0, 68)):
        for i in range(4):
            with k.use(gx=1, seed=90 + i, tone=0.3 * (i % 2), **o): k.box(-L, -10.75 + 5.4 * i, -0.36, L, -5.45 + 5.4 * i, 0.36, 'pwood', bev=0.10, axis='x')
        for x in (-12, 12):
            with k.use(gx=0, gy=1, seed=95): k.box(x - 1.3, -10.3, 0.36, x + 1.3, 10.3, 1.05, 'pwood', bev=0.12, axis='y')
            nails(k, [(x + dx, y, 1.05) for dx in (-0.6, 0.6) for y in (-8.2, -3, 2.5, 7.9)], (0, 0, 1), r=0.17)


# ---------------------------------------------------------------- bucket
def bucket(k):
    """galvanised iron bucket, 12 in across: lapped side seam, wired rim, swaged ring, foot hoop, two riveted ears, wire bail with a wooden grip, muddy water"""
    dn = lambda V: dent((4.6, 3.4, 6.0), 2.2, (-0.34, -0.26, 0))(dent((-5.6, -1.5, 9.8), 1.8, (0.22, 0.10, 0))(V))
    with bend(k, dn):
        with k.use(mud=2.8, rust=0.5): k.turn([(0.45, 0), (0.45, 4.2), (0.04, 4.35), (0, 4.52), (0.1, 4.62), (0.95, 4.72), (1.05, 4.66), (6.9, 5.60), (7.05, 5.74), (7.35, 5.79), (7.5, 5.70), (10.75, 6.05), (10.8, 6.22), (10.95, 6.28), (11.1, 6.20), (11.08, 6.02), (10.8, 5.94), (5.6, 5.30)], 'galv', 30, axis='z')
        k.ext([(4.55, 1.0), (4.78, 1.0), (6.10, 10.7), (5.90, 10.7)], -0.42, 0.42, 'galv', 'y', bev=0, upto=1)
    disc(k, lambda t, s: np.stack([5.42 * s * np.cos(t), 5.42 * s * np.sin(t), 6.4 + 0 * t], 1), 24, 2, 'water')
    with k.use(rust=0.8):
        for sd in (-1, 1):
            with k.at((sd * 6.08, 0, 10.35), geo.rot('y', sd * 6)):
                k.ext(G.rounded([(-0.95, -1.1), (0.95, -1.1), (0.6, 1.05), (-0.6, 1.05)], 0.35, 3), 0.0 if sd > 0 else -0.16, 0.16 if sd > 0 else 0.0, 'galv', 'x', bev=0.03, upto=1); nails(k, [(sd * 0.16, y, -0.6) for y in (-0.5, 0.5)], (sd, 0, 0), r=0.15, mat='galv')
                k.torus(0.32, 0.09, 'wire', axis='x', c=(sd * 0.26, 0, 0.62), n=10, m=5, upto=0)
        a = np.radians(np.linspace(0, 180, 21)); k.pipe([(6.55, 0, 10.6)] + [(6.55 * math.cos(q), 0.35 * math.sin(q), 11.2 + 5.05 * math.sin(q) ** 0.9) for q in a] + [(-6.55, 0, 10.6)], 0.13, 'wire', n=6, steps=1)
    with k.use(gx=1, hand=0.6): k.turn([(-1.9, 0.14), (-1.9, 0.34), (-1.4, 0.44), (0, 0.46), (1.4, 0.44), (1.9, 0.34), (1.9, 0.14)], 'ash', 10, axis='x', c=(0, 0.34, 16.24), upto=2)


# ---------------------------------------------------------------- tins
def round_tin(k, r, h, img, opened=False, turn=0.0, key=None):
    """soldered tin: rolled seams top and bottom, side seam, printed paper label"""
    b = 0.10
    top = [(h - 0.16, r + b), (h, r + b * 0.8), (h, r - 0.04), (h - 0.16, r - 0.08)] + ([(h - 0.22, r - 0.5), (h - 0.18, 0)] if not opened else [(0.3, r - 0.08), (0.3, 0)])
    with k.at((0, 0, 0), geo.rot('z', turn)):
        k.turn([(0.12, 0), (0.12, r - 0.08), (0, r - 0.04), (0, r + b * 0.8), (0.16, r + b), (0.24, r), (h - 0.24, r)] + top, 'tin', 20, axis='z')
        with k.use(torn=1.0): lb = r + (0.035 if k.lod == 0 else 0.13); k.turn([(0.42, lb), (h - 0.42, lb)], 'paper', 20, axis='z', fx=('img', img), upto=3)


def bully(k, img, opened=False):
    """12 oz tapered corned beef tin with its key"""
    a, b, h = 2.15, 1.42, 2.75; sec = lambda f, d=0.0: superell(a * f + d, b * f + d, 6, 24)
    loft(k, [(0, sec(1, 0.02)), (0.03, sec(1, 0.09)), (0.20, sec(1, 0.09)), (0.26, sec(0.985)), (h - 0.55, sec(0.89)), (h - 0.5, sec(0.888, 0.04)), (h - 0.40, sec(0.886, 0.04)), (h - 0.35, sec(0.88)), (h - 0.12, sec(0.87)), (h - 0.08, sec(0.87, 0.06)), (h, sec(0.87, 0.04))], 'tin', caps=(1, 0))
    if opened: loft(k, [(0.4, sec(0.94)), (h, sec(0.86))], 'tin', caps=(1, 0), inside=True, upto=2)
    else: loft(k, [(h - 0.12, sec(0.84)), (h, sec(0.87, 0.04))], 'tin', caps=(1, 0), inside=True, upto=2)
    with k.use(torn=0.9): loft(k, [(0.34, sec(0.985, 0.025 if k.lod < 2 else 0.12)), (h - 0.62, sec(0.895, 0.025 if k.lod < 2 else 0.12))], 'paper', caps=(0, 0), upto=3, fx=('img', img))
    k.rod((-0.9, 0.25, h + 0.02), (0.6, 0.05, h + 0.02), 0.06, 'iron', n=5, upto=0) if not opened else None; k.torus(0.26, 0.055, 'iron', axis='z', c=(0.85, 0.02, h + 0.02), n=10, m=4, upto=0) if not opened else None


def tins(k):
    """empty ration tins by a fire step: jam, meat and vegetable, corned beef"""
    H = 4.72
    with k.inst('jam0'): round_tin(k, 1.62, H, 0, turn=-70)
    with k.at((0.12, 0.08, H - 0.02), geo.rot('y', 1.2)), k.use(rust=0.3): round_tin(k, 1.62, 4.86, 1, turn=-120)
    with k.at((-4.35, 1.1, 0)), k.use(rust=0.8, mud=0.8):
        round_tin(k, 1.62, H, 0, opened=True, turn=-20); disc(k, lambda t, s: np.stack([1.5 * s * np.cos(t), 1.5 * s * np.sin(t), 0.9 + 0 * t], 1), 12, 2, 'water', upto=1)
        with k.at((-0.6, 1.42, H + 0.02), geo.rot('z', 113) @ geo.rot('y', -66)):          # the lid, cut round with a jack-knife
            k.box(-0.30, -0.28, -0.05, 0.35, 0.28, 0.05, 'tin', bev=0.02, axis='x', upto=1)          # the uncut tongue it hangs by
            zz = lambda t: 1.44 + 0.05 * np.sin(t * 11) + 0.04 * np.sin(t * 17)
            for f in (0, 1): disc(k, lambda t, s, f=f: np.stack([1.42 + zz(t) * s * np.cos(t), zz(t) * s * np.sin(t), 0.05 * f + 0.10 * np.sin(3 * s * np.cos(t))], 1), 26, 3, 'tin', flip=f == 0, upto=2)
    with k.at((5.55, -3.7, 1.66), geo.rot('z', 8) @ geo.rot('x', 90)), k.use(rust=1.0, mud=0.6):
        with bend(k, dent((4.3, -5.8, 2.4), 1.5, (0.75, 0, -0.45))): round_tin(k, 1.56, 4.9, 1, opened=True, turn=30)
    with k.at((4.35, 1.25, 0)): round_tin(k, 1.98, 2.75, 2, turn=-100)
    with k.at((0.9, 4.55, 0), geo.rot('z', 18)): bully(k, 3)
    with k.at((1.1, 4.45, 2.76), geo.rot('z', 31) @ geo.rot('y', 2)), k.use(rust=0.3): bully(k, 3)
    with k.at((-2.2, -4.4, 0), geo.rot('z', -35)), k.use(rust=0.9, mud=0.8): bully(k, 3, opened=True)
    # its torn-off strip wound on the key
    with k.at((0.9, -6.2, 0.36), geo.rot('z', 40)): k.turn([(-0.16, 0.36), (0.16, 0.36), (0.16, 0.12), (-0.16, 0.12)], 'tin', 10, axis='x', upto=1); k.rod((-0.9, 0, 0), (1.0, 0, 0), 0.055, 'iron', n=5, upto=0); k.torus(0.28, 0.055, 'iron', axis='z', c=(1.25, 0, 0), n=10, m=4, upto=0)


def tin_labels():
    """invented brands, printed once on each half of the wrapper"""
    out = []
    for ls, sz, bg, ink in ((['ASHBY & SON', 'PLUM & APPLE', 'JAM', 'NET WEIGHT 1 LB'], [0.10, 0.17, 0.15, 0.08], (0.40, 0.36, 0.26), (0.24, 0.055, 0.045)), (['HOLT BROS.', 'MARMALADE', '1 LB', 'ARMY SUPPLY'], [0.11, 0.17, 0.12, 0.08], (0.35, 0.255, 0.135), (0.07, 0.09, 0.05)),
                            (['MEAT &', 'VEGETABLE', 'RATION', 'WARM IN THE TIN'], [0.16, 0.16, 0.14, 0.08], (0.38, 0.36, 0.29), (0.07, 0.07, 0.10)), (['PRESSED BEEF', 'LA PLATA', '12 OZ'], [0.22, 0.18, 0.12], (0.30, 0.070, 0.050), (0.50, 0.42, 0.25))):
        a = label_img(ls, 440, 300, bg, ink, True, sz, True); g = np.ones((300, 60, 3), np.float32) * np.array(bg, np.float32); out.append(np.concatenate([a, g, a, g], 1))
    return out


# ---------------------------------------------------------------- shovel and pick
def shovel(k):
    """G.S. shovel: pressed steel blade with a tread, straps riveted up the ash shaft, T handle; blade in the plane x = 0, point at z 0"""
    def w(z): return np.where(z < 3.8, 4.55 * np.sqrt(np.clip(1 - (1 - z / 3.8) ** 2.1, 0, 1)), 4.55 + 0.02 * (z - 3.8))
    for f in (0, 1):
        with k.use(mud=9, rust=0.7, wear=1.4): surf(k, lambda u, v, f=f: np.stack([(-0.05 if f else 0.09) - 0.55 * (2 * u - 1) ** 2 * M.smoothstep(0.5, 6, 11.4 * v) - 0.35 * np.exp(-((2 * u - 1) / 0.16) ** 2) * M.smoothstep(6.5, 11, 11.4 * v), (2 * u - 1) * w(11.4 * v), 11.4 * v], 1), 14, 10, 'iron', flip=bool(f), lo=(4, 3))
    for sd in (-1, 1): k.pipe([(-0.42, sd * 4.68, 11.35), (-0.30, sd * 2.6, 11.5), (-0.1, sd * 0.9, 11.5)], 0.22, 'iron', n=6, steps=2, upto=1)          # tread rolled over at the shoulders
    with k.use(rust=0.7):
        k.turn([(8.6, 0.10), (9.6, 0.46), (11.2, 0.72), (13.6, 0.80), (17.6, 0.76), (17.6, 0.60)], 'iron', 12, axis='z', c=(-0.12, 0, 0))
        for sd in (-1, 1): strap(k, [(-0.12 + sd * 0.74, 0, 17.0), (-0.12 + sd * 0.72, 0, 21), (-0.12 + sd * 0.70, 0, 25.0)], 0.75, 0.10, 'iron', up=(1, 0, 0), steps=1, upto=2)
        for z in (15.5, 19, 24): k.bolt((0.6, 0, z), (1, 0, 0), r=0.15, h=0.09, mat='iron', kind='rivet')
    with k.use(gx=0, gz=1, hand=0.7, smear=0.3, seed=3): k.turn([(16, 0.66), (26, 0.68), (36, 0.70), (42.3, 0.66), (42.3, 0)], 'ash', 11, axis='z', c=(-0.12, 0, 0))
    with k.use(gx=0, gy=1, hand=0.8, seed=4): k.turn([(-2.5, 0), (-2.5, 0.40), (-2.2, 0.56), (0, 0.66), (2.2, 0.56), (2.5, 0.40), (2.5, 0)], 'ash', 11, axis='y', c=(-0.12, 0, 42.6))


def pick(k):
    """4 1/2 lb pick: forged head, one point and one chisel end, on a swelling oval ash helve; head along x at z 34"""
    with k.use(gx=0, gz=1, hand=0.6, smear=0.4, seed=8), bend(k, lambda V: np.column_stack([V[:, 0] * 1.18, V[:, 1] * 0.86, V[:, 2]])): k.turn([(0, 0), (0, 0.80), (0.5, 0.86), (8, 0.76), (20, 0.74), (28, 0.86), (32.2, 1.06), (35.2, 1.16), (35.4, 1.05), (35.4, 0)], 'ash', 12, axis='z')
    sec = lambda a, b: [(-a, -b), (a, -b), (a, b), (-a, b)]
    with k.use(rust=0.8, wear=1.3, smear=0.3):
        for sd in (-1, 1):
            pts = [(sd * 1.2, 0, 34.0), (sd * 4.0, 0, 34.1), (sd * 8.0, 0, 33.4), (sd * 12.1, 0, 32.0)]
            k.pipe(pts, 0.6, 'iron', sec=G.rounded(sec(0.62, 0.62), 0.16, 1), up=(0, 0, 1), steps=4, scale=[1.05, 0.92, 0.62, 0.16] if sd > 0 else [1.05, 0.92, 0.75, 0.52])
        k.ext(G.rounded([(-1.9, 32.9), (1.9, 32.9), (1.55, 35.0), (-1.55, 35.0)], 0.3, 2), -1.28, 1.28, 'iron', 'y', bev=0.28)


def tools(k):
    k.tol = min(k.tol, 0.3)
    with k.at((-5, 0, 0), geo.euler(0, 0, -14)): shovel(k)
    with k.at((6, -1, 0), geo.euler(80, 0, -12)): pick(k)


# ---------------------------------------------------------------- 18-pounder rounds
CP = [(0, 0), (0, 1.94), (0.06, 1.99), (0.26, 1.99), (0.34, 1.82)] + [(x, 1.82 - 0.0014 * x ** 1.8) for x in (2.0, 4.0, 6.0, 8.0, 9.6)] + [(11.2, 1.72)]          # 295 mm case, 101 mm rim


def round18(k, case=True, live=True, n=16):
    """18-pr along +x from the base: case with its primer, shrapnel shell with copper band, brass No. 80 fuze"""
    if case:
        with k.use(hand=0.1): k.turn((CP if not live else CP[:6] + CP[8:9] + CP[-2:]) + ([(11.2, 1.60)] if live else [(11.2, 1.62)] + [(x, 1.72 - 0.0014 * x ** 1.8) for x in (9.6, 8.0, 6.0, 4.0, 2.0)] + [(0.6, 1.68), (0.6, 0)]), 'brass', n, share=None if not live else 'c18', upto=3)
        k.turn([(-0.01, 0), (-0.01, 0.36), (0.06, 0.40)], 'copper', 8, upto=0, share='p18'); 
    if live:
        with k.use(wear=0.7): k.turn(([(10.9, 0), (10.9, 1.55)] if not case else [(11.1, 1.60)]) + [(11.3, 1.64), (11.95, 1.64), (11.97, 1.58)], 'mwgrey', n, share='b18' if case else 'b18n', upto=1); k.turn([(12.5, 1.66), (15.6, 1.66), (17.0, 1.56), (18.3, 1.32), (19.4, 1.00)], 'mwgrey', n, share='o18')
        k.turn([(11.95, 1.58), (11.98, 1.72), (12.46, 1.72), (12.5, 1.62)], 'copper', n, share='d18', upto=1)
        k.turn([(18.55, 1.262), (19.25, 1.060)], 'red', n, share='r18', upto=1)          # red tip: filled shrapnel
        k.turn([(19.4, 0.98), (19.48, 1.05), (20.45, 1.01), (20.55, 0.90), (21.1, 0.80), (21.6, 0.50), (22.25, 0.38), (22.25, 0)], 'bright', max(10, n - 4), share='f18')


def shell_pile(k):
    """eighteen-pounder rounds stacked on battens, one German wicker carrier with a round half drawn, a few loose ones"""
    g = np.random.RandomState(1)
    for i, xb in enumerate((-8.0, 4.0)):
        with k.use(gx=0, gy=1, seed=i, smear=0.5): k.box(xb - 3.6, -12.6, 0, xb - 1.4, 10.4, 1.0, 'oak', bev=0.12); [k.ext([(-10.9 if sd < 0 else 6.9 + 1.5, 1.0), (-10.9 + 1.5 if sd < 0 else 6.9, 1.0), (-10.9 if sd < 0 else 6.9 + 1.5, 2.3)], xb - 3.4, xb - 1.6, 'pine', 'x', bev=0.05, upto=1) for sd in (-1, 1)]
    for row in range(3):
        n = 5 - row
        for i in range(n):
            R = geo.euler(g.uniform(-3, 3), 0, g.uniform(0, 360)); x = g.uniform(-0.6, 0.6) - 11
            with k.at((x, -n * 1.99 + i * 3.98 - 0.4, 1.0 + 1.99 + row * 3.45), R), k.use(dust=0.7, smear=0.25): round18(k, n=12)
    with k.at(T.at_('sp', (-22.0, -25.0, 2.9)), geo.rot('z', 28)):
        r, L = 2.55, 24.0
        with k.use(mud=2.2):
            k.turn([(0, 0), (0, r), (0.3, r + 0.22), (0.9, r + 0.22), (1.1, r + 0.05), (L - 1.1, r + 0.05), (L - 0.9, r + 0.24), (L - 0.2, r + 0.24), (L, r + 0.05), (L - 0.2, r - 0.25), (6, r - 0.3)], 'wicker', 20)
        k.turn([(6, 0), (6, r - 0.3)], 'void', 12, upto=1)
        k.pipe([(L * 0.32, 0, r + 0.1), (L * 0.36, 0, r + 1.0), (L * 0.5, 0, r + 1.7), (L * 0.64, 0, r + 1.0), (L * 0.68, 0, r + 0.1)], 0.30, 'rope', n=7, steps=3, upto=2)
        for x in (4.5, L - 4.5): k.turn([(x - 0.12, r + 0.04), (x, r + 0.22), (x + 0.12, r + 0.04)], 'rope', 16, upto=1)
        with k.at((13.9, 0, -0.75)): round18(k, n=12)
    for i in range(3):
        p, y, d = (((-14.0, 20.0, 1.75), 3, 3.2), ((-3.0, 10.5, 1.25), 200, 2.0), ((-7.0, 14.5, 2.0), -4, 0))[i]; p = p if i else (*p[:2], 1.55)          # two of them nosed into the mud
        with k.at(T.at_('sp', p), geo.rot('z', y) @ geo.rot('y', d) @ geo.rot('x', 70 * i)), k.use(smear=0.3): round18(k, case=i != 1, n=12)


def casings(k):
    """fired 18-pounder cases thrown out of a pit: trodden mouths, soot, struck primers"""
    g = np.random.RandomState(2)
    for i in range(14):
        sq, dn, up = g.rand() < 0.45, g.rand() < 0.35, g.rand() < 0.07; amt, a0, z0 = g.uniform(0.30, 0.55), g.uniform(0, 6.28), g.uniform(3, 8)
        R, p = (geo.euler(g.uniform(0, 360), g.uniform(-4, 4), 0) @ geo.rot('y', -90), (T.at_('cas', (g.uniform(-24, 24), g.uniform(-24, 24), -0.3))) ) if up else (geo.euler(g.uniform(0, 360), g.uniform(-3, 3), g.uniform(0, 360)), T.at_('cas', (g.uniform(-30, 30), g.uniform(-30, 30), 1.7)))
        def f(V, sq=sq, dn=dn, R=R, p=np.array(p)):
            L = (V - p) @ R
            if sq: t = np.clip((L[:, 0] - 6.0) / 5.2, 0, 1) ** 1.5 * amt; L[:, 1] *= 1 + t * 0.5; L[:, 2] *= 1 - t
            if dn: q = np.exp(-((np.angle(np.exp(1j * (np.arctan2(L[:, 2], L[:, 1]) - a0))) / 0.5) ** 2) - ((L[:, 0] - z0) / 1.3) ** 2) * 0.24; L[:, 1:] *= (1 - q)[:, None]
            return L @ R.T + p
        with k.inst('cas%d' % (i % 5)), bend(k, f), k.at(p, R), k.use(mud=1.6, smear=0.35, rust=0.2): round18(k, live=False, n=16)


# ---------------------------------------------------------------- table
V1 = os.environ.get('TW_KIT_V1') == '1'
def _hull(lo, hi): return [cube(*lo, *hi)]


SPB = ((-25.19, -28.266, -1.92), (14.857, 20.589, 11.717)); CSB = ((-28.023, -30.801, -0.789), (20.299, 35.289, 11.258)); bk = ((-6.756, -6.325, 0.0), (6.756, 6.325, 16.702))


def table():
    bz = ((-7.6, -8.711, -0.126), (9.915, 8.711, 24.0)); pz = ((-13.157, -2.269, -0.358), (1.58, 2.48, 42.351)); am = ((-19.71, -18.91, -0.82), (19.71, 11.80, 19.11)); a = math.radians(16)
    face = lambda y, z: np.array([1.54 * math.cos(a) - z * math.sin(a), y, 1.54 * math.sin(a) + z * math.cos(a)]); up = np.array([-math.sin(a), 0, math.cos(a)])
    return {
        'helmet_brodie': lambda: T.spec(helmet_brodie, 'kit_trench', 1024, box=((-6.12, -5.86, 0.0), (6.12, 5.86, 4.80)), drop=(0, 0.4, 2.0, 4.0, 0.6), res=0.18, inf='Helmet, Steel, Mk I'),
        'helmet_stahl': lambda: T.spec(helmet_stahl, 'kit_trench', 1024, box=((-6.20, -4.76, 0.0), (6.20, 4.76, 7.04)), drop=(0, 0.4, 2.0, 4.0, 0.6), res=0.18, inf='Stahlhelm M1916'),
        'tl_brazier': lambda: T.spec(brazier, 'kit_trench', 1024, _hull(*bz), box=bz, res=0.25, inf='drum brazier'),
        'tl_lantern': lambda: T.spec(lantern, 'kit_trench', 1024, box=((-3.369, -2.807, 0.0), (3.369, 3.2, 12.179)), res=0.16, drop=(0, 0.4, 1.5, 2.4), inf='hurricane lantern'),
        'tl_periscope': lambda: T.spec(periscope, 'kit_post', 1024, _hull(*pz), box=pz, surface='wood', res=0.25, img=[label_img(['PERISCOPE No. 9', 'MARK II', '(22 1/2 inches between Mirrors)', '1917', 'When observing with a Binocular', 'rest it on the Glass Screen.', 'Keep the Mirrors clean.'], sizes=[0.10, 0.07, 0.05, 0.07, 0.05, 0.05, 0.05])],
                                       marks=[M.mark(face(-0.75, 25.6), (0, 1.5, 0), up * 1.9, ['^'], (1.4,), INK)], views=[('eyepiece', (28, -22, 40), (-6, 0, 21), 44, 'sun'), ('from the enemy side', (-52, 26, 44), (-9, 0, 32), 34, 'cloud'), ('from above', (-34, 34, 74), (-8, 0, 28), 44, 'sun'), ('at 60 u', (40, 40, 58), (-6, 0, 20), 48, 'cloud')], inf='Periscope No. 9 Mk II'),
        'tl_gong': lambda: T.spec(gong, 'kit_post', 1024, box=((-1.8, -3.545, 0.0), (13.1, 3.545, 64.0)), surface='wood', res=0.35, views=[('at arm\'s length', (22, 34, 60), (7, 0, 50), 44, 'sun'), ('from below', (30, -22, 40), (8, 0, 50), 46, 'cloud'), ('at 80 u', (38, 70, 62), (5, 0, 32), 52, 'sun'), ('mouth and striker', (-22, 30, 44), (7, 1, 44), 44, 'cloud')], inf='gas alarm gong'),
        'tl_bucket': lambda: T.spec(bucket, 'kit_post', 1024, _hull(*bk), box=bk, res=0.22, inf='galvanised bucket'),
        'tl_tins': lambda: T.spec(tins, 'kit_post', 1024, box=((-6.28, -8.861, 0.0), (7.562, 6.449, 9.652)), res=0.2, drop=(0, 0.45, 1.6, 3.0), img=tin_labels(), inf='ration tins'),
        'tl_tools': lambda: T.spec(tools, 'kit_post', 1024, box=((-7.3, -11.693, -1.016), (6.849, 12.106, 43.222)), surface='wood', res=0.3, inf='G.S. shovel and pick'),
        'shell_pile': lambda: T.settle(shell_pile, *SPB, 'sp') or T.spec(shell_pile, 'kit_shells', 1024, [cube(-12, -11, 0, 12, 6, 11)], box=SPB, res=0.4, drop=(0, 0.6, 2.0, 5.0), inf='18-pounder rounds'),
        'casings': lambda: T.settle(casings, *CSB, 'cas') or T.spec(casings, 'kit_shells', 1024, box=CSB, res=0.4, drop=(0, 0.6, 2.0, 5.0), inf='18-pounder cases'),
        'ammo_box_mortar': lambda: T.spec(ammo_box, 'kit_shells', 1024, [cube(-17, -11, 0, 17, 11, 14)], box=am, surface='wood', res=0.35, drop=(0, 0.6, 2.0, 5.0), inf='3-inch Stokes bombs in their box',
                                          marks=[M.mark((-13, -11.05, 2.2), (26, 0, 0), (0, 0, 10), ['BOMBS, M.L. 3 IN. STOKES', 'H.E.   10   FUZED'], (2.0, 2.0), INK, t=0.25), M.mark((13, 11.05, 2.2), (-26, 0, 0), (0, 0, 10), ['BOMBS, M.L. 3 IN. STOKES', 'H.E.   10   FUZED'], (2.0, 2.0), INK, t=0.25)]),
    }


_ONE = {}


def one(n):
    if n not in _ONE:
        t = table()
        if n not in t: import p_trenchkit_new as N; t = N.table()
        _ONE[n] = t[n]()
    return _ONE[n]


MEMBERS = {'kit_trench': ('helmet_brodie', 'helmet_stahl', 'tl_brazier', 'tl_lantern'), 'kit_post': ('tl_periscope', 'tl_gong', 'tl_bucket', 'tl_tins', 'tl_tools'), 'kit_shells': ('ammo_box_mortar', 'shell_pile', 'casings')}          # what bakes together; order is part of the layout


def members(atlas):
    if atlas in MEMBERS: return MEMBERS[atlas]
    import p_trenchkit_new as N; return N.MEMBERS[atlas]


def group(atlas):
    out = [(n, one(n)) for n in members(atlas)]; assert all(s['atlas'] == atlas for _, s in out), atlas; return out


def specs(): return {} if V1 else {n: (lambda n=n: one(n)) for n in table()}
