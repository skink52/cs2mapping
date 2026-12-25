"""Wall creeper curtains (round 7 D, plan item 4): creeper_curtain_a (about 250 x 380 u) and creeper_curtain_b (150 x 270 u), a dense mat of
creeping-fig leaves with ragged strands hanging from its lower edge. tools/mv_wallevents.py hangs them from the crest of the ring / court walls.

Frame: origin = the top edge on the wall's face, x along the wall, +y OUT of the face, the leaves hang to -z. The first 20 u reach back over
the coping (y < 0 is over the wall top) so the curtain starts on the stone, not at its edge.
Cards: every card lies within ~35 degrees of the face (never edge on), 3 layers at most over the middle; five painted strips share one 1024
atlas (0.2 u a texel). LODs: 1 = 60 % of the cards, one quad each, wider; 2 = 30 %. No hulls: it is dressing on a wall.
The leaves are painted here (no Valve texture is copied). AI-generated (Claude) for skink52; built and rendered offline, not seen in game."""
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
import p_grass as PG

SS = 3
_IMG = {}
# deep shade, body, lit, young tip, old yellow, dead
DEEP, BODY, LIT, YOUNG, OLD, DEAD = (0.090, 0.120, 0.058), (0.190, 0.240, 0.110), (0.300, 0.360, 0.170), (0.410, 0.455, 0.215), (0.370, 0.335, 0.160), (0.260, 0.200, 0.125)


class Leaves:
    """a strip of w x h u at q px per u; leaves drawn back to front, each with a soft dark rim under it (the depth of the mat)"""
    def __init__(self, w, h, q=5.0):
        self.w, self.h, self.q = w, h, q; self.W, self.H = int(round(w * q)), int(round(h * q)); self.k = q * SS
        self.rgb = Image.new('RGB', (self.W * SS, self.H * SS)); self.a = Image.new('L', (self.W * SS, self.H * SS), 0)
        self.d, self.da = ImageDraw.Draw(self.rgb), ImageDraw.Draw(self.a)

    def poly(self, P, col):
        q = [((p[0] + self.w / 2) * self.k, (self.h - p[1]) * self.k) for p in P]; self.d.polygon(q, fill=tuple(int(np.clip(v, 0, 1) * 255) for v in col)); self.da.polygon(q, fill=255)

    def leaf(self, x, z, ang, L, col, sh=0.55):
        """a pointed heart: base at (x, z), tip along ang (radians from straight down, + to the right)"""
        t = np.linspace(0, 1, 9); hw = L * 0.40 * np.sin(np.pi * np.clip(t * 0.93 + 0.07, 0, 1)) ** 0.75 * (1.12 - 0.62 * t)
        c, s = np.cos(ang), np.sin(ang); f = lambda a, b: (x + b * c + a * s, z - a * c + b * s)
        mid = [f(L * q, 0.0) for q in t]; lf = [f(L * q, -h) for q, h in zip(t, hw)]; rt = [f(L * q, h) for q, h in zip(t, hw)]; g = L * 0.10
        rim = [f(L * q * 1.08 - g * 0.4, -h - g * 0.8) for q, h in zip(t, hw)] + [f(L * q * 1.08 - g * 0.4, h + g * 0.8) for q, h in zip(t, hw)][::-1]
        self.poly(rim, np.asarray(col) * sh)
        k = 0.86 if s > 0 else 1.10                                           # one half of the leaf is turned to the light
        self.poly(lf + mid[::-1], np.asarray(col) * (1.96 - k)); self.poly(rt + mid[::-1], np.asarray(col) * k)
        self.poly([f(0, -0.05 * L), f(L * 0.9, 0), f(0, 0.05 * L)], np.asarray(col) * 1.28)

    def stem(self, P, r, col):
        P = np.asarray(P, float); t = np.gradient(P, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9; n = np.stack([-t[:, 1], t[:, 0]], 1) * r
        self.poly(np.vstack([P + n, (P - n)[::-1]]), col)

    def done(self):
        rgb = np.asarray(self.rgb.resize((self.W, self.H), Image.BOX), np.float32) / 255.0; a = np.asarray(self.a.resize((self.W, self.H), Image.BOX), np.float32) / 255.0
        rgb = rgb / np.maximum(a, 1e-3)[..., None]; _, (iy, ix) = ndimage.distance_transform_edt(a < 0.35, return_indices=True)
        out = np.zeros((self.H, self.W, 4), np.float32); out[..., :3] = np.clip(rgb[iy, ix], 0, 1); out[..., 3] = np.clip(a * 1.25, 0, 1); return out


def _mix(a, b, t): return np.asarray(a, float) * (1 - t) + np.asarray(b, float) * t


def _col(rng, d, young=0.06, old=0.05):
    r = rng.rand()
    if r < old: return _mix(OLD, DEAD, rng.rand() * 0.8) * (0.55 + 0.45 * d)
    if r < old + young: return _mix(LIT, YOUNG, rng.rand())
    return _mix(_mix(DEEP, BODY, min(1.0, d * 1.6)), LIT, max(0.0, d - 0.45) * rng.uniform(0.5, 1.7))


def mat(seed, w=84.0, h=92.0, n=1050):
    """a patch of the mat: leaves of 3-7 u all over an irregular blob, tips down and outward; the lower edge is loose"""
    if ('mat', seed) in _IMG: return _IMG['mat', seed]
    rng = np.random.RandomState(seed); s = Leaves(w, h); ph = rng.uniform(0, 6.28, 4)
    for i in range(n):
        d = (i + 0.5) / n; th = rng.uniform(0, 6.28); lob = 0.72 + 0.16 * np.sin(2 * th + ph[0]) + 0.08 * np.sin(3 * th + ph[1]) + 0.07 * np.sin(5 * th + ph[2])
        r = np.sqrt(rng.rand()) * lob * (1.0 if rng.rand() < 0.72 else rng.uniform(1.0, 1.22)); x = np.clip(r * np.cos(th) * (w / 2 - 9), 7 - w / 2, w / 2 - 7); z = np.clip(h / 2 + 4 + r * np.sin(th) * (h / 2 - 12), 9, h - 4)
        L = rng.uniform(3.4, 7.0) * (1.0 - 0.25 * r)
        s.leaf(x, z, np.clip(np.cos(th) * 0.7 * r + rng.normal(0, 0.55), -1.7, 1.7), L, _col(rng, d))
    _IMG['mat', seed] = s.done(); return _IMG['mat', seed]


def strand(seed, w=34.0, h=150.0, n=4):
    """hanging strands: thin stems with leaves alternating down them, denser at the top, thinning to a bare tip"""
    if ('str', seed) in _IMG: return _IMG['str', seed]
    rng = np.random.RandomState(seed); s = Leaves(w, h); todo = []
    for k in range(n):
        x0 = rng.uniform(-w * 0.26, w * 0.26); L = h * (0.97 if k == 0 else rng.uniform(0.45, 0.9)); t = np.linspace(0, 1, 26); a, b, c = rng.uniform(-1, 1, 3)
        P = np.stack([np.clip(x0 + 3.0 * np.sin(t * 5 + a * 3) * t + b * 4 * t, -w / 2 + 6, w / 2 - 6), h - 1 - L * t], 1); s.stem(P, 0.42, _mix(DEAD, BODY, 0.35))
        zz = 0.0
        while zz < L - 4:
            f = zz / L; i = f * 25; j = int(i); q = P[j] * (1 - i + j) + P[min(j + 1, 25)] * (i - j); sg = 1 if rng.rand() < 0.5 else -1; dep = rng.rand()
            todo.append((dep, q[0], q[1], sg * rng.uniform(0.25, 1.15), rng.uniform(3.6, 7.0) * (1.0 - 0.40 * f)))
            zz += rng.uniform(0.8, 2.0) * (1 + 1.6 * f)
    for dep, x, z, a, L in sorted(todo): s.leaf(x, z, a, L, _col(rng, dep, young=0.12))
    _IMG['str', seed] = s.done(); return _IMG['str', seed]


def curtain_cards(seed, W, H, n_mat, n_str, n_top):
    """the curtain's outline: full at the crest, its lower edge in 3-4 tongues of different length, its sides ragged"""
    rng = np.random.RandomState(seed); ph = rng.uniform(0, 6.28, 3); out = []
    low = lambda x: H * np.clip(0.56 + 0.24 * np.sin(2 * np.pi * x / W * 1.35 + ph[0]) + 0.12 * np.sin(2 * np.pi * x / W * 2.6 + ph[1]) - 0.40 * abs(2 * x / W) ** 3, 0.16, 0.97)
    side = np.array([1.0, 0, 0])
    for k in range(n_top):                                                  # over the crest: lying back on the coping, turning down
        x = -W / 2 + W * (k + 0.5) / n_top + rng.uniform(-8, 8); w = rng.uniform(72, 94)
        out.append(dict(kind='mat', img=k % 2, p=np.array([x, rng.uniform(5, 9), -46.0 + rng.uniform(-6, 6)]), u=side * w * (1 if rng.rand() < 0.5 else -1),
                        v=np.array([rng.uniform(-6, 6), -rng.uniform(16, 26), rng.uniform(60, 72)]), bend=np.array([0, 7.0, 5.0]), nv=3, up=0.45))
    pts = []; tries = 0
    while len(pts) < n_mat and tries < 6000:                                # the mat: evenly spread (best of 8 candidates), under the outline
        tries += 1; best = None
        for _ in range(8):
            x = rng.uniform(-W / 2 + 10, W / 2 - 10); z = -rng.uniform(20, H)
            if -z > low(x): continue
            d = min([np.hypot(x - a, (z - b) * 0.8) for a, b in pts] or [1e3])
            if best is None or d > best[0]: best = (d, x, z)
        if best: pts.append(best[1:])
    for k, (x, z) in enumerate(pts):
        f = -z / H; h = rng.uniform(70, 104) * (1.0 - 0.22 * f); w = h * rng.uniform(0.80, 1.05); tilt = rng.uniform(-0.30, 0.10); roll = rng.normal(0, 0.28); yw = rng.normal(0, 0.30)
        u = np.array([np.cos(yw) * np.cos(roll), np.sin(yw), np.sin(roll)]) * w * (1 if rng.rand() < 0.5 else -1)
        v = np.array([-np.sin(roll), -np.sin(tilt) * -1.0, np.cos(roll)]) * h
        out.append(dict(kind='mat', img=k % 2, p=np.array([x, 7.0 + rng.uniform(-3, 7) + 6 * f, z - h * 0.5]) , u=u, v=v * np.array([1, -1, 1]), bend=np.array([0, rng.uniform(3, 9), 0]), nv=2, up=0.40))
    for k in range(n_str):                                                  # strands off the lower edge and a few over the mat
        x = -W / 2 + W * (k + rng.uniform(0.2, 0.8)) / n_str; l = rng.uniform(80, 175); zt = min(-low(x) * (rng.uniform(0.84, 1.02) if k % 4 else rng.uniform(0.3, 0.8)) + 12.0, -8.0)
        out.append(dict(kind='str', img=2 + k % 3, p=np.array([x, rng.uniform(13, 27), zt - l]), u=np.array([np.cos(0.4 * rng.normal()), 0.35 * rng.normal(), 0]) * rng.uniform(30, 42) * (1 if rng.rand() < 0.5 else -1),
                        v=np.array([rng.uniform(-8, 8), -rng.uniform(2, 9), l]), bend=np.array([0, rng.uniform(1, 6), 0]), nv=2, up=0.35))
    return out


def lods(cards):
    big = lambda c, k: dict(c, nv=1, u=np.asarray(c['u']) * k)
    m = [c for c in cards if c['kind'] == 'mat']; s = [c for c in cards if c['kind'] == 'str']
    return [cards, [big(c, 1.18) for i, c in enumerate(m) if i % 3 != 2] + [big(c, 1.25) for i, c in enumerate(s) if i % 5 < 3 or i < 3], [big(c, 1.45) for i, c in enumerate(m) if i % 3 == 0 or i < 2] + [big(c, 1.7) for i, c in enumerate(s) if i % 4 == 0]]


LOD_T = (110.0, 210.0)


def curtain_spec(v):
    st = [(mat(71), 0.10), (mat(72), 0.10), (strand(81), 0.0), (strand(82), 0.0), (strand(83, n=3), 0.0)]
    c = dict(a=lambda: curtain_cards(171, 250.0, 380.0, 34, 26, 5), b=lambda: curtain_cards(177, 150.0, 270.0, 15, 16, 3))[v]()
    sp = PG.spec(lods(c), st, LOD_T, cut=1024, surface='foliage')
    for m in sp['lods']:                                                    # every card faces out of the wall and shades with it (a card mirrored in u came out facing in)
        a, b, q = (m.V[m.F[:, i]] for i in range(3)); inn = np.cross(b - a, q - a)[:, 1] < 0; m.F[inn] = m.F[inn][:, ::-1]
        n = np.where(m.N[:, 1:2] < 0, m.N * [-1, -1, 1], m.N) * 0.55 + np.array([0, 0.45, 0.28]); m.N = n / np.linalg.norm(n, axis=1, keepdims=True)
    return sp


def specs(): return {'creeper_curtain_a': lambda: curtain_spec('a'), 'creeper_curtain_b': lambda: curtain_spec('b')}
