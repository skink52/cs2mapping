"""green_sprigs.py: the picture sheet of the winter plants (used by make_green.py).

Every sprig is built leaf by leaf as small geometry and photographed straight from the front on the graphics card (colour, normal, cut-out), so the cards carry real leaf shapes, real overlaps
and real normals. One 2048 sheet (cf_green) serves all plant models. Units: 1 u = 2.5 cm; x to the right, y up, z towards the camera.
AI-generated (Claude) for skink52."""
import math
import numpy as np
from scipy import ndimage as nd
from make_props import noise, rgb, step, mix, unit
N = 2048
# chart: x, y, w, h in the sheet, units it covers across
CH = {'box': (0, 0, 768, 512, 48), 'boxA': (768, 0, 256, 256, 15), 'boxB': (768, 256, 256, 256, 15), 'yew': (1024, 0, 512, 512, 28), 'ivyA': (1536, 0, 512, 512, 31),
      'fir': (0, 512, 512, 512, 34), 'twigA': (512, 512, 512, 512, 42), 'twigB': (1024, 512, 512, 512, 42), 'bramble': (1536, 512, 512, 512, 42),
      'reedA': (0, 1024, 256, 640, 20), 'reedB': (256, 1024, 256, 640, 20), 'cattail': (512, 1024, 256, 640, 20), 'rose': (768, 1024, 256, 640, 18), 'ivyB': (1024, 1024, 256, 640, 15),
      'thistle': (1280, 1024, 192, 640, 14), 'flower': (1472, 1024, 256, 640, 18), 'ivystem': (1728, 1024, 320, 640, 20), 'grass': (0, 1664, 384, 384, 27), 'kaleA': (384, 1664, 192, 384, 9),
      'kaleB': (576, 1664, 192, 384, 9), 'sprouts': (768, 1664, 128, 384, 7), 'bark': (896, 1664, 128, 384, 10), 'wood': (1024, 1664, 128, 384, 10), 'jute': (1152, 1664, 128, 384, 8),
      'earth': (1280, 1664, 192, 384, 18), 'litter': (1472, 1664, 576, 384, 36)}
rng = np.random.default_rng


# ---------------------------------------------------------------- leaves
def frames(D, Nn):
    """rows d (along the leaf), n (its face) -> matrices whose columns are side, d, n"""
    D = unit(np.asarray(D, float)); S = unit(np.cross(D, Nn))
    return np.stack([S, D, np.cross(S, D)], -1)


def blade(prof, seg=5, fold=.25, curl=.25, rib=1.22, edge=.86):
    """leaf of length 1 and width 1: prof(t) = half width 0..1. -> points, triangles, brightness"""
    t = np.linspace(0, 1, seg + 1); w = np.array([prof(v) for v in t]) / 2; z = -curl * t * t; k = seg + 1; T = []
    V = np.concatenate([np.stack([-w, t, z + fold * w], -1), np.stack([t * 0, t, z], -1), np.stack([w, t, z + fold * w], -1)])
    for i in range(seg):
        for a, b in ((0, k), (k, 2 * k)): T += [(a + i, b + i, b + i + 1), (a + i, b + i + 1, a + i + 1)]
    return V, np.array(T), np.concatenate([np.full(k, edge), np.full(k, rib), np.full(k, edge)])


def lobed(tips, fold=.12, vein=1.5, hollow=.55):
    """ivy: tips = (angle from the leaf's axis in degrees, length); between two tips the edge falls back"""
    at = lambda a, l, z: (math.sin(math.radians(a)) * l, math.cos(math.radians(a)) * l, z); tips = sorted(tips); P = [(0, 0, 0), at(tips[0][0] - 34, .22, 0)]; B = [vein, .8]
    for i, (a, l) in enumerate(tips):
        P.append(at(a, l, fold * l)); B.append(vein * .86)
        if i + 1 < len(tips): b, m = tips[i + 1]; P.append(at((a + b) / 2, hollow * (l + m) / 2, -.05)); B.append(.72)
    P.append(at(tips[-1][0] + 34, .22, 0)); B.append(.8); V = np.array(P, float); V[:, 1] += .1
    return V, np.array([(0, i + 1, i) for i in range(1, len(P) - 1)]), np.array(B)


def ball(n=6, m=4, flat=.7):
    s = lambda i, j: (2 * math.pi * i / n, math.pi * j / m); T = []
    V = [(math.cos(a) * math.sin(b), math.cos(b) * flat, math.sin(a) * math.sin(b)) for j in range(m + 1) for a, b in (s(i, j) for i in range(n))]
    for j in range(m):
        for i in range(n): a, b, c, d = j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i; T += [(a, b, c), (a, c, d)]
    return np.array(V, float), np.array(T), np.ones(len(V))


OVAL = blade(lambda t: math.sin(math.pi * t) ** .7 if 0 < t < 1 else 0.0, 5, .3, .15)
NEEDLE = blade(lambda t: (1.0, 1.0, .85, 0.0)[int(t * 3 + .01)], 3, .2, .1, 1.15, .9)
LANCE = blade(lambda t: math.sin(math.pi * t ** .7) ** .9 if 0 < t < 1 else 0.0, 6, .10, .55)
STRAP = blade(lambda t: (.75 + .5 * math.sin(math.pi * t)) * (1 - t ** 5) if t < 1 else 0.0, 9, .03, .75, 1.15, .86)
IVY = [lobed([(-105, .55), (-50, .82), (0, 1.0), (52, .80), (108, .52)]), lobed([(-88, .6), (-42, .85), (0, 1.12), (44, .82), (92, .62)], hollow=.6), lobed([(-60, .7), (0, 1.1), (58, .72)], hollow=.7)]
LEAF3 = blade(lambda t: math.sin(math.pi * t ** .8) ** .75 * (1.0 if int(t * 9) % 2 else .86) if 0 < t < 1 else 0.0, 9, .35, .2, 1.3, .85)
BALL, GRAIN = ball(), ball(9, 5, .8)
_G = []


def gl():
    if not _G: import moderngl; _G.append(moderngl.create_standalone_context(require=330))
    return _G[0]


def tone(r, cols, k, v=.14):
    """k colours: a random mix of the given ones, a little lighter or darker each"""
    c = np.array([rgb(x) for x in cols]); a = c[r.integers(0, len(c), k)]; b = c[r.integers(0, len(c), k)]; t = r.random((k, 1)) * .6
    q = (a * (1 - t) + b * t) * r.uniform(1 - v, 1 + v, (k, 1)); g = q @ np.array((.3, .59, .11)); return q * .86 + g[:, None] * .14          # winter light: a little greyer


class Sprig:
    def __init__(self, name, seed):
        self.name = name; _, _, self.pw, self.ph, self.w = CH[name]; self.ppu = self.pw / self.w; self.h = self.ph / self.ppu; self.r = rng(seed); self.V, self.M, self.C, self.K = [], [], [], []

    def add(self, P, Nm, C, kind=0):
        """triangles: points, normals, colours; kind 1 = stem, 0 = leaf, 2 = snow"""
        for L, A in ((self.V, P), (self.M, Nm), (self.C, C)): L.append(np.asarray(A, 'f4').reshape(-1, 3, 3))
        self.K.append(np.full(len(self.V[-1]), kind))

    def stamp(self, T, P, R, S, C, kind=0):
        """many copies of a leaf: feet P [k, 3], frames R [k, 3, 3] or None, sizes S [k] or [k, 3] (width, length, height), colours C [k, 3]"""
        V, F, B = T; P = np.asarray(P, float).reshape(-1, 3); k = len(P)
        if not k: return
        S = np.asarray(S, float); S = np.repeat(S[:, None], 3, 1) if S.ndim == 1 else S; R = np.repeat(np.eye(3)[None], k, 0) if R is None else R
        q = (np.einsum('kij,kmj->kmi', R, V[None] * S[:, None]) + P[:, None])[:, F].reshape(-1, 3, 3); n = unit(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]))
        self.add(q, np.repeat(n[:, None], 3, 1), (np.asarray(C, float)[:, None] * B[None, :, None])[:, F], kind)

    def stem(self, P, r0, r1, col):
        """round twig through the points P, never thinner than a pixel and a half"""
        P = np.asarray(P, float); k = len(P); w = np.maximum(.75 / self.ppu, np.linspace(r0, r1, k))[:, None]; d = np.gradient(P, axis=0); s = unit(np.stack([-d[:, 1], d[:, 0], 0 * d[:, 0]], -1)); f = np.array((0, 0, 1.0))
        rows = [(-1, 0.0, .72), (0, 1.0, 1.08), (1, 0.0, .80)]; G = np.stack([P + s * a * w + f * z * w for a, z, _ in rows], 1); M = np.stack([unit(s * a + f * (.35 + z)) for a, z, _ in rows], 1)
        K = np.array([q[2] for q in rows])[None, :, None] * np.linspace(.9, 1.05, k)[:, None, None] * np.asarray(col, float)
        for j in (0, 1): q = lambda A: np.stack([A[:-1, j], A[:-1, j + 1], A[1:, j + 1], A[:-1, j], A[1:, j + 1], A[1:, j]], 1); self.add(q(G), q(M), q(K), 1)

    def grid(self, G, C, kind=0):
        M = unit(np.cross(np.gradient(G, axis=0), np.gradient(G, axis=1))); q = lambda A: np.stack([A[:-1, :-1], A[1:, :-1], A[1:, 1:], A[:-1, :-1], A[1:, 1:], A[:-1, 1:]], 2); self.add(q(G), q(M), q(C), kind)

    def feet(self, stems=True): return np.concatenate([v[:, 0] for v, k in zip(self.V, self.K) if k[0] == 1])

    def snowed(self, amount=.8, up=1, cell=.9, size=(.7, 1.5), seed=5, least=0.0):
        """snow on what lies open to the sky (axis up): the top of each small column of the sprig is white; on upright sprigs small heaps of rounded grains lie there too"""
        V, C, M = np.concatenate(self.V), np.concatenate(self.C), np.concatenate(self.M); c = V.mean(1); h = c[:, up]; r = rng(seed)
        if up == 2:                                                                    # seen from above: drifts with soft, torn outlines
            n = noise(128, 128, 26, seed, 4, .6); n = np.argsort(np.argsort(n.ravel())).reshape(n.shape) / n.size; q = (np.clip(c[:, :2] / (self.w, self.h), 0, 1) * 127).astype(int); t = np.clip((n[q[:, 1], q[:, 0]] - (1 - amount)) * 5 + r.normal(0, .16, len(c)), 0, 1) * np.clip((h - np.percentile(h, 25)) / max(.01, np.ptp(np.percentile(h, (25, 60)))), 0, 1)
            C = mix(C.reshape(-1, 3), np.broadcast_to(rgb('dfe5ec'), (len(C) * 3, 3)), np.repeat(t, 3)[:, None] * .92).reshape(C.shape); self.V, self.C, self.M, self.K = [V], [C], [M], [np.concatenate(self.K)]; return
        k = np.floor(np.delete(c, up, 1) / cell).astype(int); k -= k.min(0); u, inv = np.unique(k[:, 0] * 10000 + k[:, 1], return_inverse=True); top = np.full(len(u), -1e9); np.maximum.at(top, inv, h); keep = r.random(len(u)) < amount; on = (h > top[inv] - cell * .55) & keep[inv] & (h > least)
        C[on] = mix(C[on], np.broadcast_to(rgb('dfe5ec'), C[on].shape), r.uniform(.55, .95, (on.sum(), 1, 1))); self.V, self.C, self.M, self.K = [V], [C], [M], [np.concatenate(self.K)]
        b = np.nonzero(on)[0]; b = b[r.random(len(b)) < min(1.0, 1.3 * keep.sum() / max(1, len(b)))]; b = np.repeat(b, 7); n = len(b); s = r.uniform(*size, n) * r.uniform(.28, .62, n); e = np.repeat(r.uniform(*size, n // 7), 7); P = c[b] + np.c_[r.normal(0, .55, n) * e, r.uniform(-.05, .22, n) * e, r.normal(0, .3, n) * e]
        self.stamp(GRAIN, P, None, np.stack([s * r.uniform(1, 1.3, n), s * .8, s], -1), np.clip(rgb('dfe5ec')[None] * r.uniform(.90, 1.04, (n, 1)), 0, 1), 2)

    def shoot(self, back=None, deep=.42, ss=4, gain=1.35):
        """photograph -> colour, normal, alpha at the chart's size; what lies deep inside is darker"""
        import moderngl
        V, M, C = np.concatenate(self.V), np.concatenate(self.M), np.concatenate(self.C); z = V[..., 2]; lo, hi = np.percentile(z, 2), np.percentile(z, 98)
        C = C * (deep + (1 - deep) * np.clip((z - lo) / max(1e-3, hi - lo), 0, 1) ** .8)[..., None]; A = np.concatenate([V, M, C], -1).reshape(-1, 9).astype('f4'); g = gl(); W, H = self.pw * ss, self.ph * ss
        p = g.program(vertex_shader='''#version 330
in vec3 p, n, c; uniform vec4 b; out vec3 N, K; void main(){ N = n; K = c; gl_Position = vec4(p.x / b.x * 2. - 1., p.y / b.y * 2. - 1., -p.z / b.w, 1.); }''', fragment_shader='''#version 330
in vec3 N, K; layout(location = 0) out vec4 o; layout(location = 1) out vec4 q; void main(){ vec3 n = normalize(N); if(n.z < 0.) n = -n; o = vec4(K, 1.); q = vec4(n * .5 + .5, 1.); }''')
        p['b'] = (self.w, self.h, 0.0, float(np.abs(z).max() + 1)); t = [g.texture((W, H), 4, dtype='f2') for _ in range(2)]; f = g.framebuffer(t, g.depth_renderbuffer((W, H))); f.use(); f.clear(0, 0, 0, 0, 1.0)
        g.enable(moderngl.DEPTH_TEST); g.disable(moderngl.CULL_FACE); b = g.buffer(A.tobytes()); g.vertex_array(p, [(b, '3f 3f 3f', 'p', 'n', 'c')]).render()
        q = [np.frombuffer(x.read(), 'f2').reshape(H, W, 4)[::-1].astype('f4').reshape(self.ph, ss, self.pw, ss, 4).mean((1, 3)) for x in t]; [x.release() for x in (*t, f, b, p)]
        a = q[0][..., 3]; w = np.maximum(a, 1e-4)[..., None]; c, n = q[0][..., :3] / w, q[1][..., :3] / w
        if back is not None: s = a[..., None]; return np.clip(c * s + back * (1 - s), 0, 1), n * s + np.array((.5, .5, 1)) * (1 - s), np.ones_like(a)
        i = nd.distance_transform_edt(a <= .2, return_distances=False, return_indices=True); al = np.clip(a * gain, 0, 1); al[:2], al[-2:], al[:, :2], al[:, -2:] = 0, 0, 0, 0
        return np.clip(c[tuple(i)], 0, 1), n[tuple(i)], al


def branchy(S, p, d, l, r0, col, depth, r, spread=.75, sub=5, bend=.10, up=.03, ends=None, zr=.35, rate=.55):
    """twig with side twigs, in a flat-ish fan; ends collects (point, direction, depth)"""
    n = max(4, int(l / 1.6)); P = [np.array(p, float)]; d = unit(np.array(d, float)); D = [d]
    for _ in range(n): P.append(P[-1] + d * l / n); d = unit(d + np.array((r.normal(0, bend), r.normal(0, bend) + up, r.normal(0, bend * .7)))); D.append(d)
    S.stem(P, r0, r0 * .45, col * r.uniform(.88, 1.12)); side = 1 if r.random() < .5 else -1
    if ends is not None: ends.append((P[-1], D[-1], depth))
    for i in range(sub if depth > 0 else 0):
        t = .16 + .78 * (i + r.uniform(.1, .9)) / sub; j = min(int(t * n), n - 1); e = D[j]; side = -side; a = side * spread * r.uniform(.65, 1.2); c, s = math.cos(a), math.sin(a)
        branchy(S, P[j], (e[0] * c - e[1] * s, e[0] * s + e[1] * c, e[2] + r.normal(0, zr)), l * rate * (1.1 - .55 * t) * r.uniform(.75, 1.25), max(r0 * .5, .02), col, depth - 1, r, spread, max(2, sub - 1), bend * 1.2, up, ends, zr, rate)


def needles(S, r, l, w, cols, flat, dens):
    """needles on every stem that is there: yew two-ranked, spruce all round"""
    E = [np.stack([v[:len(v), 0], v[:len(v), 2]], 1) for v, k in zip(S.V, S.K) if k[0] == 1 and len(v)]; E = np.concatenate(E); L = np.linalg.norm(E[:, 1] - E[:, 0], axis=1); m = np.maximum(1, (L * dens / 4).astype(int)); i = np.repeat(np.arange(len(E)), m); k = len(i)
    t = r.random(k)[:, None]; P = E[i, 0] * (1 - t) + E[i, 1] * t; d = unit(E[i, 1] - E[i, 0]); s = unit(np.cross(d, (0, 0, 1.0)))
    if flat: D = unit(s * r.choice((-1.0, 1.0), k)[:, None] + d * .45 + np.c_[np.zeros((k, 2)), r.normal(.15, .22, k)]); Nm = unit(np.array((0, 0, 1.0)) + r.normal(0, .25, (k, 3)))
    else: a = r.uniform(0, 2 * math.pi, k)[:, None]; D = unit((np.cos(a) * s + np.sin(a) * np.cross(d, s)) * .85 + d * .75); Nm = unit(np.cross(D, d) + r.normal(0, .3, (k, 3)) + (0, 0, .5))
    q = l * r.uniform(.7, 1.15, k); S.stamp(NEEDLE, P, frames(D, Nm), np.stack([np.full(k, w), q, q], -1), tone(r, cols, k))


# ---------------------------------------------------------------- the sprigs
def box(name, seed, clump):
    S = Sprig(name, seed); r = S.r; k = 7600 if not clump else 620; cols = ('2f4322', '3d5128', '4a5c2e', '35482a', '55632f', '5c5b30'); up = np.array((0, .35, 0))
    if clump:
        q = r.normal(0, 1, (k, 2)); q = q / np.maximum(1, np.linalg.norm(q, axis=1) / 1.55)[:, None] * S.w * .235; a = np.arctan2(q[:, 1], q[:, 0]); q *= (.74 + .22 * np.sin(3 * a + seed) + .20 * np.sin(5 * a + seed * 2) + .12 * np.sin(9 * a))[:, None]; P = np.c_[q + (S.w / 2, S.h / 2), r.uniform(-3, 0, k)]; out = np.c_[q, np.full(k, 1.2)]
        for t in np.arange(9) * .7: S.stem([(S.w / 2 + math.cos(t) * q, S.h / 2 + math.sin(t) * q, z) for q, z in ((0, -3), (2.4, -1.6), (4.8, -.8))], .14, .06, rgb('4d4430'))
    else: P = np.c_[r.uniform(-1, S.w + 1, k), r.uniform(-1, S.h + 1, k), -3.4 * r.random(k) ** .8]; out = np.c_[r.normal(0, 1, (k, 2)), np.full(k, 1.0)]
    l = r.uniform(.95, 1.55, k); C = tone(r, cols, k); C[r.random(k) < .025] = rgb('7a6a3a'); S.stamp(OVAL, P, frames(unit(out + r.normal(0, .55, (k, 3)) + up), unit(np.c_[r.normal(0, .5, (k, 2)), np.full(k, 1.0)] + up)), np.stack([l * .62, l, l], -1), C)
    if clump: S.snowed(.30, cell=1.1, size=(.45, .9), seed=seed)
    return S.shoot(None if clump else rgb('12180d'), .30)


def yew():
    S = Sprig('yew', 31); r = S.r
    for i in range(-4, 5): a = math.radians(90 + i * 17 + r.uniform(-5, 5)); branchy(S, (14 + i * .3, .5, r.uniform(-3.5, -.5)), (math.cos(a), math.sin(a), 0), 23 * (1 - .06 * abs(i)) * r.uniform(.85, 1.05), .20, rgb('4a3a26'), 1, r, .6, 7, .05, .0, None, .2, .42)
    needles(S, r, 1.45, .20, ('25371f', '2f4526', '3b522b', '1f301c'), True, 9); S.snowed(.10, cell=1.2, size=(.5, 1.1)); return S.shoot(None, .38)


def fir():
    S = Sprig('fir', 41); r = S.r; S.stem([(17 + .5 * math.sin(y * .2), y, -.03 * y) for y in np.linspace(.3, 32, 24)], .34, .12, rgb('5a4430'))
    for i in range(19):
        y = 2.2 + i * 1.55; l = (13.4 if y < 15 else 13.4 * (1 - (y - 15) / 17.6)) * min(1, .45 + y / 10) * r.uniform(.85, 1.08)
        for s in (-1, 1): a = math.radians(90 - s * r.uniform(47, 60)); branchy(S, (17, y, -.05 * y), (math.cos(a), math.sin(a), r.normal(-.05, .1)), l, .15, rgb('5b4632'), 1 if l > 5 else 0, r, .62, max(2, int(l / 2.3)), .03, .006, None, .08, .46)
    needles(S, r, 1.25, .17, ('24382b', '2d4532', '38533a', '1d3026', '456042'), False, 14); S.snowed(.46, 2); return S.shoot(None, .45)


def twig(name, seed, cols, dead, snow, stems=8, spread=62, dcol=('6b4a2c', '7b5834', '584028')):
    S = Sprig(name, seed); r = S.r; ends = []
    for i in range(stems): u = i / (stems - 1) - .5; a = math.radians(90 + u * 1.44 * spread + r.uniform(-6, 6)); branchy(S, (21 + r.uniform(-1.6, 1.6), .3, r.uniform(-3, 3)), (math.cos(a), math.sin(a), r.normal(0, .15)), r.uniform(26, 34) * (1 - .2 * abs(u)), .30, rgb(cols[i % len(cols)]), 3, r, .62, 6, .065, .018, ends, .25, .50)
    E = [e for e in ends if e[2] < 2]; E = [E[i] for i in r.permutation(len(E))[:dead]]; k = len(E); D = unit(np.array([e[1] for e in E]) * .4 + r.normal(0, .5, (k, 3)) + (0, -.75, .1)); l = r.uniform(1.2, 2.2, k)
    S.stamp(LEAF3, np.array([e[0] for e in E]), frames(D, unit(r.normal(0, .6, (k, 3)) + (0, .2, 1))), np.stack([l * .62, l, l * 1.6], -1), tone(r, dcol, k, .2)); S.snowed(snow, cell=1.3, size=(.35, .8), least=4); return S.shoot(None, .62, gain=1.9)


def bramble():
    S = Sprig('bramble', 61); r = S.r; T = []; face = lambda k: np.repeat([[0, 0, 1.0]], k, 0)
    for i in range(15):                                                               # canes rise, arch and come down
        s = 1 if i % 2 else -1; h = r.uniform(20, 38); t = np.linspace(0, r.uniform(.78, 1.08), 26); X = r.uniform(15, 27) + s * r.uniform(9, 21) * t ** 1.25; Y = .3 + h * 4 * (t * .62) * (1 - t * .62); P = np.stack([X, Y, r.uniform(-4, 3) + 2 * np.sin(t * 3 + i)], -1); P = P[(X > .8) & (X < 41.2) & (Y > .2) & (Y < 41)]; c = rgb(('5a3a36', '4e4a30', '66443a', '574a38')[i % 4]); S.stem(P, .27, .11, c)
        d = np.gradient(P, axis=0); k = len(P) * 2; j = r.integers(0, len(P), k); D = unit(unit(np.cross(d[j], (0, 0, 1.0))) * r.choice((-1.0, 1.0), k)[:, None] + unit(d[j]) * .2); S.stamp(NEEDLE, P[j], frames(D, face(k)), np.repeat([[.22, .6, .5]], k, 0), np.repeat((c * 1.2)[None], k, 0)); T += [(P[a], unit(d[a])) for a in range(3, len(P) - 1, 2)]
    for p, d in T:                                                                     # leaves in threes, bronze and dull green: brambles keep some all winter
        if r.random() < .42: continue
        a = unit(d * .4 + (r.choice((-1, 1)) * .8, -.15, r.uniform(.2, .8))); e = p + a * r.uniform(1.0, 1.9); S.stem([p, (p + e) / 2 + (0, .15, 0), e], .07, .05, rgb('5c4a34')); s = np.cross(a, (0, 0, 1)); D = unit(np.stack([a, a + s * 1.1, a - s * 1.1]) + (0, -.35, 0) + r.normal(0, .12, (3, 3)))
        l = r.uniform(2.1, 3.3) * np.array((1.1, .85, .85)); c = tone(r, ('3b4a2a', '4a5230', '57452c', '5e3c2e', '45402a', '6d5a34'), 1, .12); S.stamp(LEAF3, np.repeat(e[None], 3, 0), frames(D, unit(r.normal(0, .3, (3, 3)) + (0, .45, .9))), np.stack([l * .72, l, l], -1), np.repeat(c, 3, 0))
    S.snowed(.40, cell=1.6, size=(.5, 1.2), least=6); return S.shoot(None, .5, gain=1.6)


def reed(name, seed, cat):
    S = Sprig(name, seed); r = S.r; H = S.h; cols = ('a8946c', '95815c', 'b5a37f', '826d4c', 'a39677')
    for i in range(14 if cat else 21):
        x = 10 + r.normal(0, 3.0); lean = r.normal(0, .07) + (x - 10) * .012; h = H * (r.uniform(.62, .95) if i else .95); t = np.linspace(0, 1, 14); P = np.stack([np.clip(x + lean * h * t + r.normal(0, .10) * h * t ** 3, .7, 19.3), h * t * .985, r.uniform(-3, 3) + 0 * t], -1); c = tone(r, cols, 1)[0]
        if r.random() < .13 and i: up = P[7:, 1] - P[7, 1]; P[7:, 1] = P[7, 1] - .35 * up; P[7:, 0] = np.clip(P[7, 0] + r.choice((-.5, .5)) * up, .7, 19.3)          # snapped by the snow
        S.stem(P, .17, .08, c); d = unit(np.gradient(P, axis=0))
        for j in range(2, 12, 3 if cat else 2):                                             # long blades, half of them broken down
            if r.random() < .3: continue
            s = r.choice((-1, 1)) if abs(P[j, 0] - 10) < 3 else -math.copysign(1, P[j, 0] - 10); D = unit(d[j] + np.array((s * r.uniform(.35, .8), r.uniform(-.3, .2), r.normal(0, .3)))); l = r.uniform(7, 13) * (1.25 if cat else 1); S.stamp(STRAP, P[j], frames(D[None], unit(np.array([[-s * .3, .7, .5]]))), np.array([[r.uniform(.13, .24) * (1.35 if cat else 1), l, l * r.uniform(.5, .95)]]), tone(r, cols, 1))
        if cat and i % 5 != 4 and i < 8:
            e, D = P[-3], unit(P[-1] - P[-3]); l = r.uniform(4.6, 6.2); q = np.linspace(0, 1, 12); S.grid(np.array([e + D * (l * q)[:, None] + np.array((math.cos(a), 0, math.sin(a))) * (.62 * (1 - np.abs(q * 2 - 1) ** 6 * .6))[:, None] for a in np.linspace(0, math.pi, 7)]), rgb('4b3020') * r.uniform(.85, 1.15, (7, 12, 1)))
            if i % 3 == 0: k = 26; S.stamp(BALL, e + D * (l * r.uniform(.7, 1.1, k))[:, None] + r.normal(0, .35, (k, 3)), None, r.uniform(.15, .4, k), tone(r, ('c9b797', 'b7a27c'), k))
        elif not cat: k = 95; q = r.random(k); D = unit(d[-1] * .75 + np.c_[r.normal(.25, .55, k), r.normal(-.1, .3, k), r.normal(0, .5, k)]); l = np.minimum(r.uniform(1.4, 3.4, k) * (.45 + q), 3.6); S.stamp(NEEDLE, P[-1] - d[-1] * (q * 7.5)[:, None], frames(D, np.repeat([[.1, .1, 1.0]], k, 0)), np.stack([np.full(k, .24), l, l], -1), tone(r, ('8d7760', '7c6754', 'a08c74', '6d5a4a'), k))          # plume
    S.snowed(.10, cell=1.2, size=(.4, .8), least=H * .3); return S.shoot(None, .60, gain=1.7)


def rose():
    S = Sprig('rose', 81); r = S.r; ends = []
    for i in range(8): u = i - 3.5; a = math.radians(90 - u * 2.6 + r.uniform(-2, 2)); branchy(S, (9 + u * .75, .3, r.uniform(-1.6, 1.6)), (math.cos(a), math.sin(a), 0), r.uniform(33, 42), .33, rgb(('5b6038', '6a5a3a', '4e5a34', '71492f')[i % 4]), 1, r, .42, 5, .035, .02, ends, .2, .26)
    A = S.feet(); k = 230; D = unit(np.c_[r.choice((-1.0, 1.0), k), r.uniform(-.5, .1, k), r.normal(0, .3, k)]); S.stamp(NEEDLE, A[r.integers(0, len(A), k)], frames(D, np.repeat([[0, 0, 1.0]], k, 0)), np.repeat([[.17, .42, .3]], k, 0), tone(r, ('7a3f2e', '66442e'), k))
    P = np.array([e[0] for e in ends if e[0][1] > 20]); hip = r.random(len(P)) < .45; n = hip.sum(); S.stamp(BALL, P[hip], None, np.repeat([[.42, .6, .42]], n, 0), tone(r, ('a33420', '8c2a1c', 'b0472a'), n)); n = len(P) - n; l = r.uniform(1.4, 2.4, n)
    S.stamp(LEAF3, P[~hip], frames(unit(r.normal(0, .5, (n, 3)) + (0, -.8, .2)), unit(r.normal(0, .5, (n, 3)) + (0, 0, 1))), np.stack([l * .6, l, l * 1.4], -1), tone(r, ('54452a', '5a3a28', '46482a'), n)); S.snowed(.22, cell=1.2, size=(.4, .8), least=10); return S.shoot(None, .55, gain=1.6)


def ivy(name, seed):
    """ivyA = a patch of leaves, ivyB = a runner feeling its way up, ivystem = the old wood near the root"""
    S = Sprig(name, seed); r = S.r
    if name == 'ivyA':
        n = noise(96, 96, 24, 5, 3); q = r.uniform(0, 1, (2700, 2)); i = (q * 95).astype(int); q = q[np.minimum(np.minimum(q, 1 - q).min(1) * 3.4, 1) + (n[i[:, 1], i[:, 0]] - .5) * 2.2 > .50]; P = np.c_[1.6 + q[:, 0] * (S.w - 3.2), 2.6 + q[:, 1] * (S.h - 4), r.uniform(-3.2, 0, len(q))]
        for i in range(12): t = np.linspace(0, 1, 12); S.stem(np.stack([np.clip(r.uniform(6, 25) + r.normal(0, 4) * t + np.sin(t * 6 + i), 2, 29), 2 + 26 * t, 0 * t - 3], -1), .2, .1, rgb('5a4a36'))
    elif name == 'ivyB':
        P = []; t = np.linspace(0, 1, 22)
        for i, (x, h) in enumerate(((7.5, .94), (5.2, .70), (10.2, .78), (3.6, .42), (12, .5))):
            X = np.clip(x + 1.1 * np.sin(t * 5 + i * 2) + (x - 7.5) * .12 * t, 2, 13); Y = .3 + S.h * h * t; S.stem(np.stack([X, Y, 0 * t - 1.5], -1), .19, .08, rgb('5d4c38')); k = int(170 * h); u = r.random(k) ** .8; P.append(np.c_[np.interp(u, t, X) + r.normal(0, 1.35, k) * (1.15 - u), np.interp(u, t, Y) + r.normal(.3, .5, k), r.uniform(-2, 0, k)])
        P = np.concatenate(P)
    else:
        ends = []
        for i in range(6): u = i - 2.5; a = math.radians(90 + u * 7); branchy(S, (10 + u * 1.1, .2, r.uniform(-1.5, 0)), (math.cos(a), math.sin(a), 0), r.uniform(27, 37), .42, rgb('6a5842') * r.uniform(.85, 1.1), 2, r, .40, 5, .07, .02, ends, .05, .42)
        E = np.array([e[0] for e in ends if e[0][1] > 12]); P = np.repeat(E, 2, 0) + r.normal(0, .8, (len(E) * 2, 3))
    P = P[(P[:, 0] > 1.8) & (P[:, 0] < S.w - 1.8) & (P[:, 1] > 1.5) & (P[:, 1] < S.h - 2)]; k = len(P); D = unit(np.c_[r.normal(0, .55, k), r.normal(-.75, .3, k), r.normal(.12, .18, k)]); Nm = unit(np.c_[r.normal(0, .32, k), r.normal(.38, .25, k), np.full(k, 1.0)]); l = r.uniform(1.7, 3.1, k)
    C = tone(r, ('22341d', '2a3e24', '344728', '273627', '3c4829', '423c2c'), k, .16); y = r.random(k) < .12; C[y] = tone(r, ('4e5d35', '5a4232'), y.sum()); kd = r.integers(0, 3, k); R = frames(D, Nm)
    for i in range(3): m = kd == i; S.stamp(IVY[i], P[m], R[m], l[m], C[m])
    S.snowed(.055, cell=2.2, size=(.5, 1.0)); return S.shoot(None, .34 if name == 'ivyA' else .85)


def grass():
    S = Sprig('grass', 93); r = S.r; W, H = S.w, S.h; t = np.linspace(0, 1, 12)
    for i in range(120):
        x = W / 2 + r.normal(0, 3.0); a = r.normal(0, .26) + (x - W / 2) * .03; l = r.uniform(12, 25.5); b = a * r.uniform(.6, 2.2); c = tone(r, ('b9a271', 'a48c5b', 'c9b588', '8f774b'), 1)[0]
        P = np.stack([np.clip(x + l * (a * t + b * t ** 2.4 * .5), .6, W - .6), np.clip(.2 + l * t * (1 - .30 * abs(b) * t ** 2), .1, H - .6), np.full(12, r.uniform(-3, 3))], -1); S.stem(P, .16, .05, c)
        if i % 4 == 0: k = 26; d = unit(P[-1] - P[-3]); D = unit(d * .9 + r.normal(0, .35, (k, 3))); S.stamp(NEEDLE, P[-1] - d * (r.random(k) * 5)[:, None], frames(D, np.repeat([[0, .1, 1.0]], k, 0)), np.stack([np.full(k, .25), r.uniform(.8, 1.5, k), np.full(k, .8)], -1), tone(r, ('a08a62', '8b7450', 'b39e76'), k))
    S.snowed(.07, cell=1.3, size=(.4, .8), least=5); return S.shoot(None, .6, gain=1.6)


def dry(name, seed):
    """thistle | dead heads of the flower border: plates of yarrow, cones of coneflowers, a few seed pods"""
    S = Sprig(name, seed); r = S.r; H, W = S.h, S.w; cols = ('7a6242', '8c7350', '6b5338', '9a8560'); heads = []; th = name == 'thistle'; face = lambda k: np.repeat([[0, 0, 1.0]], k, 0); white = np.array([rgb('e2e8ee')])
    for i in range(7 if th else 13):
        ends = []; x = W / 2 + r.normal(0, W * .11); a = math.radians(90 + r.normal(0, 6) - (x - W / 2) * 2); branchy(S, (x, .2, r.uniform(-2, 2)), (math.cos(a), math.sin(a), 0), H * r.uniform(.55, .90), .20, rgb(cols[i % 4]), 1, r, .5, 4 if th else 3, .035, .02, ends, .2, .26); heads += [(e, d, i % 3) for e, d, _ in ends if 1.2 < e[0] < W - 1.2 and e[1] < H - 2]
    A = S.feet(); A = A[A[:, 1] < H * .55]
    for e, d, i in heads:
        if th:                                                                             # egg of spines, the bracts under it
            S.stamp(BALL, e + d * .8, frames(d[None], face(1)), np.array([[.72, 1.5, .72]]), tone(r, ('6e563c', '7d6446'), 1)); k = 70; v = unit(r.normal(0, 1, (k, 3))); S.stamp(NEEDLE, e + d * .8 + v * (.6, .95, .6), frames(v + d * .5, unit(r.normal(0, 1, (k, 3)) + (0, 0, 1))), np.stack([np.full(k, .16), r.uniform(.5, .95, k), np.full(k, .5)], -1), tone(r, ('8f7752', 'a38c66', '6c5439'), k))
            S.stamp(NEEDLE, np.repeat(e[None], 4, 0), frames(np.array([(-.9, .9, .2), (.9, .9, .2), (-1, .2, .3), (1, .2, .3)]), face(4)), np.repeat([[.2, 2.2, 1.6]], 4, 0), tone(r, cols, 4))
        elif i == 0:                                                                       # yarrow: a flat plate of small heads
            k = 44; q = r.normal(0, 1, (k, 2)) * (1.05, .5); P = e + np.c_[q[:, 0], .55 - .10 * q[:, 0] ** 2, q[:, 1]]; [S.stem([e - d * .6, e * .4 + p * .6, p], .06, .05, rgb('6b5338')) for p in P[::4]]; S.stamp(BALL, P, None, np.repeat([[.33, .3, .33]], k, 0), tone(r, ('5e4128', '70502f', '4c3423'), k)); S.stamp(BALL, e + (0, .95, 0), None, np.array([[1.5, .5, .9]]), white, 2)
        elif i == 1:                                                                       # coneflower: a dark cone, rags of petals
            S.stamp(BALL, e + d * .5, frames(d[None], face(1)), np.array([[.85, 1.05, .85]]), tone(r, ('3b2a1e', '49331f'), 1)); k = 9; a = np.arange(k) * .7; S.stamp(LANCE, np.repeat(e[None], k, 0), frames(np.c_[np.cos(a), np.full(k, -.85), np.sin(a)], np.repeat([[0, 1.0, .6]], k, 0)), np.repeat([[.38, 1.7, 1.2]], k, 0), tone(r, ('7c6144', '6a4f35', '8d7354'), k)); S.stamp(BALL, e + d * 1.5, None, np.array([[.75, .45, .75]]), white, 2)
        else: k = 5; S.stamp(LANCE, np.repeat(e[None], k, 0), frames(np.c_[r.normal(0, .6, k), r.uniform(.1, .9, k), r.normal(0, .4, k)], face(k)), np.repeat([[.5, 1.6, .8]], k, 0), tone(r, ('8c7146', '9c855c'), k))
    k = 42; D = unit(np.c_[r.choice((-1.0, 1.0), k), r.uniform(-1.0, .3, k), r.normal(0, .4, k)]); l = r.uniform(2.0, 4.4, k); S.stamp(LANCE, A[r.integers(0, len(A), k)], frames(D, unit(np.c_[r.normal(0, .3, (k, 2)), np.full(k, 1.0)])), np.stack([l * .26, l, l * .9], -1), tone(r, ('6a5136', '7d6444', '5a4530'), k)); S.snowed(.12, cell=1.2, size=(.35, .7), least=6); return S.shoot(None, .6, gain=1.6)


def kale(name, seed):
    """one leaf from its stalk to its curled rim; A = kale, blue-green and frilled, B = the smooth leaf of Brussels sprouts"""
    S = Sprig(name, seed); a = name == 'kaleA'; nu, nv = 41, 61; u = np.linspace(-1, 1, nu)[None]; t = np.linspace(0, 1, nv)[:, None]; full = lambda h: np.broadcast_to(rgb(h), (nv, nu, 3)); w = 3.7 * np.where(t < .24, .10, .10 + .90 * np.sin(np.clip((t - .24) / .76, 0, 1) * math.pi) ** .55 * (1 - .22 * t))
    f = np.abs(u) ** 2.2 * (np.sin(t * 74 + 2 * np.sin(u * 3)) * .75 + .5 * np.sin(t * 131 + u * 9)) * (1.0 if a else .22); G = np.stack(np.broadcast_arrays(4.5 + u * w * (1 + .10 * f), .5 + 17 * t + .45 * f * np.abs(u), 1.1 * f - 1.6 * u * u + .5 * np.sin(t * 3)), -1); c = mix(full('41563f' if a else '4d6246'), full('6b7f66'), np.clip(.5 + .5 * f, 0, 1) * .7)
    vein = np.exp(-(u / .07) ** 2) + .6 * np.exp(-(((np.abs(u) * 1.1 - t * 6.0 + 60) % 1 - .5) / .07) ** 2) * (np.abs(u) < .85) * (t > .25); c = mix(c, full('a9b397'), np.clip(vein, 0, 1) * .75) * (.8 + .3 * noise(nv, nu, 14, seed))[..., None]
    c = mix(c, full('d5dde2'), np.clip((np.abs(u) - .72) * 4, 0, 1) * np.clip((t - .3) * 5, 0, 1) * (noise(nv, nu, 7, seed + 1) > .4) * .7); S.grid(G, np.where((t < .24)[..., None], rgb('9aa583'), c)); return S.shoot(None, .7)


def sprouts():
    S = Sprig('sprouts', 95); r = S.r; P = np.array([((i + .5 * (j % 2)) * 1.4 + r.normal(0, .08), j * 1.12 + r.normal(0, .08), r.uniform(-.2, .1)) for j in range(19) for i in range(-1, 6)]); k = len(P); C = tone(r, ('5f7247', '6d7f52', '53663f'), k); S.stamp(ball(10, 6, 1.0), P, None, r.uniform(.60, .80, k), C)
    for q in range(4): a = r.uniform(0, 6.28, k); S.stamp(OVAL, P + (0, -.62, .42), frames(np.c_[np.cos(a) * .6, np.full(k, 1.0), np.sin(a) * .2 + .2], np.repeat([[0, -.1, 1.0]], k, 0)), np.repeat([[.95, 1.25, .5]], k, 0), C * r.uniform(1.0, 1.28, (k, 1)))
    return S.shoot(rgb('4a5238'), .45)


def litter():
    S = Sprig('litter', 97); r = S.r; k = 330; q = (np.clip(r.normal(0, .21, (k, 2)), -.46, .46) + .5) * (S.w, S.h); q = np.clip(q, 4, (S.w - 4, S.h - 4)); a = r.uniform(0, 6.28, k); l = r.uniform(1.8, 3.6, k)
    S.stamp(LEAF3, np.c_[q, r.uniform(-1, 0, k)], frames(np.c_[np.cos(a), np.sin(a), r.normal(0, .1, k)], unit(np.c_[r.normal(0, .35, (k, 2)), np.full(k, 1.0)])), np.stack([l * .7, l, l * .5], -1), tone(r, ('5a3f28', '6d4c2d', '483322', '7d5c36', '62503a'), k, .2)); S.snowed(.24, 2); return S.shoot(None, .5)


def flat(name, seed):
    """painted straight: bark, weathered wood, jute, garden earth; colour and height, then the normal"""
    _, _, w, h, _ = CH[name]; f = noise(h, w, 9, seed, 4, .6); b = noise(h, w, 60, seed + 1, 3); full = lambda x: np.broadcast_to(rgb(x), (h, w, 3))
    if name == 'bark': c = noise(w, h, 14, seed + 2, 3, .6, 4.0).T; H = c * 6 + f * 2; q = mix(full('5d5246'), full('8a8072'), np.clip(c * .8 + b * .4 - .1, 0, 1)) * (.6 + .5 * c)[..., None]; q = mix(q, full('6c7355'), step(.62, .9, b) * .5)
    if name == 'wood': c = noise(w, h, 7, seed + 2, 3, .6, 14.0).T; H = c * 4; q = mix(full('6f675b'), full('9a9183'), c) * (.75 + .35 * b)[..., None]
    if name == 'jute': Y, X = np.mgrid[0:h, 0:w]; p = np.abs(((Y + X * .35) / 13) % 1 - .5) * 2; t = .5 + .5 * np.sin(X * .9 + Y * .5); H = (1 - p) * 5 + t; q = full('9c8259') * ((.45 + .6 * (1 - p)) * (.8 + .25 * t) * (.8 + .3 * b))[..., None]
    if name == 'earth': H = f * 7 + b * 4; q = full('4a3b2d') * (.5 + .8 * f)[..., None]; q = mix(q, full('d6dde4'), step(.52, .66, b * .7 + f * .35))
    gy, gx = np.gradient(nd.gaussian_filter(H, .7)); return np.clip(q, 0, 1), unit(np.stack([-gx, gy, np.ones_like(gx) * 1.4], -1)) * .5 + .5, np.ones((h, w))


SPRIGS = {'box': lambda: box('box', 11, False), 'boxA': lambda: box('boxA', 12, True), 'boxB': lambda: box('boxB', 14, True), 'yew': yew, 'fir': fir, 'bramble': bramble, 'rose': rose, 'grass': grass, 'sprouts': sprouts, 'litter': litter,
    'ivyA': lambda: ivy('ivyA', 21), 'ivyB': lambda: ivy('ivyB', 22), 'ivystem': lambda: ivy('ivystem', 23), 'twigA': lambda: twig('twigA', 51, ('5e4b3e', '55483c', '68523f'), 26, .12),
    'twigB': lambda: twig('twigB', 52, ('6d6456', '5d564a', '776b58'), 210, .16, 9, 54, ('6d4d33', '7a5a3e', '5c4230', '86694c')), 'reedA': lambda: reed('reedA', 71, False), 'reedB': lambda: reed('reedB', 72, False), 'cattail': lambda: reed('cattail', 73, True),
    'thistle': lambda: dry('thistle', 91), 'flower': lambda: dry('flower', 92), 'kaleA': lambda: kale('kaleA', 101), 'kaleB': lambda: kale('kaleB', 102), 'bark': lambda: flat('bark', 110), 'wood': lambda: flat('wood', 111), 'jute': lambda: flat('jute', 112), 'earth': lambda: flat('earth', 113)}
