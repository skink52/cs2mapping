"""make_green.py: winter plants of mg_coldfront (hedges, box balls, yews, small spruces, shrubs, brambles, reeds, cattails, ivy, espaliers, fruit trees, roses, vegetable beds, dry stalks).

  python tools/make_green.py all                  picture sheet, material, models -> <out>/addon (addon form), <out>/green.json (sizes, triangles), a check
  python tools/make_green.py sheet|models|check|draw [names] [q=1]      one step; draw -> <out>/look/green_<name>.jpg on the graphics card
The picture sheet comes from green_sprigs.py; thick snow is the map's own (models/coldfront/out/cf_out_snow.vmat of make_props.py).
Models: x = along, y = across (against a wall: the wall is y = 0, the plant grows to +y), z up from the ground, roots reach below it. Three distance steps. Units: 1 u = 2.5 cm.
AI-generated (Claude) for skink52. Checked offline, not compiled here."""
import json, math, os, sys
for _k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS'): os.environ.setdefault(_k, '2')
import numpy as np
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/'); sys.path[:0] = [HERE]
import make_props as MP, green_sprigs as GS
from make_props import rgb, unit, smooth, thin
from green_sprigs import CH, N, gl, rng

OUT = os.environ.get('COLDFRONT_GREEN', 'F:/CS2Offload/coldfront_extras_20261229/green'); ADD = OUT + '/addon'; REL = 'models/coldfront/green'; SNOW = 'models/coldfront/out/cf_out_snow.vmat'


def sheet(names=()):
    d = ADD + '/' + REL + '/tex'; os.makedirs(d, exist_ok=True); z = OUT + '/dev/sheet.npz'; os.makedirs(OUT + '/dev', exist_ok=True)
    if names and os.path.exists(z): q = np.load(z); c, n, a = (q[k].copy() for k in 'cna')
    else: c, n, a = np.zeros((N, N, 3), 'f4') + rgb('3a3a2a'), np.zeros((N, N, 3), 'f4') + np.array((.5, .5, 1.0), 'f4'), np.zeros((N, N), 'f4'); names = list(GS.SPRIGS)
    for k in names: x, y, w, h, _ = CH[k]; s = np.s_[y:y + h, x:x + w]; c[s], n[s], a[s] = GS.SPRIGS[k](); print('sprig', k, '%.0f %% covered' % (100 * (a[s] > .5).mean()), flush=True)
    np.savez(z, c=c, n=n, a=a); v = n * 2 - 1; v[..., :2] *= .8; g = c @ np.array((.3, .59, .11)); im = lambda q, f, s=N: Image.fromarray((np.clip(q, 0, 1) * 255 + .5).astype('u1')).resize((s, s), Image.BOX).save('%s/cf_green_%s.png' % (d, f))
    im(c, 'color'); im(unit(v) * .5 + .5, 'normal'); im(a, 'mask'); im(.88 - .10 * np.clip((g - .5) * 3, 0, 1), 'rough', 1024); im(np.ones((8, 8)), 'ao', 8)


# ================================================================ models
class Mesh:
    """triangles with normals and places in the sheet; slots green (the sheet, cut-out, both sides) and snow (256 u a picture)"""
    def __init__(self, q, seed): self.q = q; self.r = rng(seed); self.P, self.N, self.U, self.S = [], [], [], []; self.hulls = []

    def add(self, P, U, slot='green', Nm=None, ang=50.0):
        P = np.asarray(P, float).reshape(-1, 3, 3); self.P.append(P); self.U.append(np.asarray(U, float).reshape(-1, 3, 2)); self.N.append(smooth(P, ang) if Nm is None else np.asarray(Nm, float).reshape(-1, 3, 3)); self.S += [slot] * len(P)

    def uv(self, ch, u, v): x, y, w, h, _ = CH[ch]; e = 1.5; return np.stack([(x + e + np.asarray(u) * (w - 2 * e)) / N, (y + e + np.asarray(v) * (h - 2 * e)) / N], -1)

    def quads(self, G, U, ch, flip=False, Nm=None, ang=60):
        a, b = G.shape[:2]; i = np.arange(a * b).reshape(a, b); q = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4); t = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]); t = t[:, ::-1] if flip else t; P = G.reshape(-1, 3)[t]
        ok = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) > 1e-4; UV = (U if ch == 'snow' else self.uv(ch, U[..., 0], U[..., 1])).reshape(-1, 2)[t]; self.add(P[ok], UV[ok], 'snow' if ch == 'snow' else 'green', None if Nm is None else Nm.reshape(-1, 3)[t][ok], ang)

    def card(self, ch, foot, d, s, h, mid=None, w=None, bend=0.0, seg=1, crop=(0.0, 1.0), up=.45):
        """sprig standing on foot, growing along d, s = to its right; h = height in units (the width follows). mid = heart of the plant: normals point away from it. bend = the tip sinks. crop = part of the picture's height, from below"""
        d = unit(np.array(d, float)); s = np.array(s, float); s = unit(s - d * (s @ d)); foot = np.array(foot, float); k = crop[1] - crop[0]; w = h * CH[ch][2] / CH[ch][3] / k if w is None else w; flip = self.r.random() < .5; seg = max(1, seg if self.q == 0 else 1); t = np.linspace(0, 1, seg + 1)
        G = np.stack([np.stack([foot + d * h * a + s * w * b - np.array((0, 0, bend * h)) * a * a for b in (-.5, .5)]) for a in t]); U = np.stack([np.stack([np.array((1.0 - b if flip else b, 1 - (crop[0] + k * a))) for b in (0, 1)]) for a in t])
        f = np.cross(s, d); out = f if mid is None else unit(G.mean((0, 1)) - np.asarray(mid, float)); f = f if f @ out >= 0 else -f; Nm = np.broadcast_to(unit(f + (0, 0, up)), G.shape) if mid is None else unit(unit(G - np.asarray(mid, float)) + f * .35 + np.array((0, 0, up)))
        self.quads(G, U, ch, Nm=Nm, flip=(np.cross(G[1, 0] - G[0, 0], G[0, 1] - G[0, 0]) @ out) < 0)

    def tube(self, P, R, ch='bark', n=7, caps=True):
        P = np.asarray(P, float); n = max(3, int(n * (1, .7, .5)[self.q])); R = np.broadcast_to(R, len(P)).astype(float); d = unit(np.gradient(P, axis=0)); a = unit(np.cross(d, (.31, .95, .05))); b = np.cross(d, a); t = np.linspace(0, 2 * math.pi, n + 1); M = np.cos(t)[None, :, None] * a[:, None] + np.sin(t)[None, :, None] * b[:, None]; G = P[:, None] + M * R[:, None, None]
        l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); v = l / (CH[ch][3] * CH[ch][4] / CH[ch][2]); v = np.abs((v + 1) % 2 - 1) if v[-1] > 1 else v + self.r.random() * (1 - v[-1]); o = self.r.random() * .4
        self.quads(G, np.stack(np.broadcast_arrays(np.abs(np.linspace(-1, 1, n + 1))[None] * min(.6, math.pi * R.max() / CH[ch][4]) + o, v[:, None]), -1), ch, Nm=M, flip=True)
        if caps: T = np.stack([np.repeat(P[-1:], n, 0), G[-1, :-1], G[-1, 1:]], 1); q = (T - P[-1]) @ np.stack([a[-1], b[-1]], 1) / CH[ch][4]; self.add(T, self.uv(ch, .5 + q[..., 0], .5 + q[..., 1] * CH[ch][2] / CH[ch][3]), Nm=np.broadcast_to(d[-1], T.shape))

    def box(self, c, size, ch='wood'):
        h = np.array(size, float) / 2; W, H = CH[ch][4], CH[ch][3] * CH[ch][4] / CH[ch][2]
        for ax in range(3):
            i, j = [(1, 2), (0, 2), (0, 1)][ax]; i, j = (i, j) if h[i] >= h[j] else (j, i); du, dv = min(.9, 2 * h[j] / W), min(.95, 2 * h[i] / H); u0, v0 = self.r.random() * (1 - du), self.r.random() * (1 - dv)
            for sg in (-1, 1):
                q, uv = np.zeros((4, 3)), []; n = np.zeros(3); n[ax] = sg
                for k, (x, y) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))): q[k, ax], q[k, i], q[k, j] = sg * h[ax], x * h[i], y * h[j]; uv.append((u0 + du * (y + 1) / 2, v0 + dv * (x + 1) / 2))
                o = [0, 1, 2, 3] if np.cross(q[1] - q[0], q[2] - q[0]) @ n > 0 else [3, 2, 1, 0]; T = np.array(o)[[[0, 1, 2], [0, 2, 3]]]; self.add(q[T] + c, self.uv(ch, *np.array(uv).T)[T], Nm=np.broadcast_to(n, (2, 3, 3)))

    def pillow(self, X, Y, Z, thick, keep):
        """snow lying on a height field Z[i, j] over X, Y: thick where keep = 1, its rim rolls down to nothing"""
        k = np.clip(np.broadcast_to(keep, X.shape), 0, 1); G = np.stack([X, Y, Z + thick * k ** .55 - .8 * (1 - np.minimum(1, k * 6))], -1); a, b = k.shape; i = np.arange(a * b).reshape(a, b); q = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4); q = q[(k.reshape(-1)[q] > 0).any(1)]
        if len(q): t = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]); self.add(G.reshape(-1, 3)[t], (np.stack([X, Y], -1) / 256 + self.r.random(2)).reshape(-1, 2)[t], 'snow', ang=80)

    def bar(self, x0, x1, y, w, z, thick, n, gaps=-2.0, s=0.0):
        """snow along a narrow rail"""
        X, Y = np.meshgrid(np.linspace(x0, x1, n), np.linspace(-w, w, 4), indexing='ij'); self.pillow(X, Y + y, z + 0 * X, thick, np.clip((w * 1.01 - np.abs(Y)) * 3 / w, 0, 1) * np.clip(np.minimum(X - x0, x1 - X) / 3, 0, 1) * (np.sin(X * .37 + s) > gaps))

    def hbox(self, x0, x1, y0, y1, z0, z1): self.hulls.append(np.array([(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], float))
    def done(self): return np.concatenate(self.P), np.concatenate(self.N), np.concatenate(self.U), np.array(self.S)


def many(M, *n): return n[M.q]
def ring(a): return np.array((math.cos(a), math.sin(a), 0.0))
def lump(x, y, z, s, a): return a * (np.sin(x * .21 + s) * np.sin(z * .27 + s * 2) + .6 * np.sin(x * .47 + y * .39 + s * 3) + .4 * np.sin(y * .83 + z * .71 + s))
def there(x): return np.abs((x + 1) % 2 - 1)


def clipped(M, L, W, H, seed):
    """clipped box hedge: a leafy body with rounded shoulders, sprigs that break its line, snow on the back with leaves coming through"""
    r = M.r; nx = many(M, 18, 9, 3); nk = many(M, 14, 9, 0); w, rd = W / 2, 4.5; a = .9 if M.q < 2 else 0; q = [(w * .88, -8), (w * .95, 3), (w, H * .32), (w * .99, H * .68), (w * .97, H - rd * 1.1), (w * .80, H - rd * .25), (w * .42, H), (0, H + .4)]; q = np.array(q + [(-x, z) for x, z in q[-2::-1]], float)
    l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]); k = np.linspace(0, l[-1], nk + 1) if nk else l[[0, 4, 7, 10, 14]]; X, K = np.meshgrid(np.linspace(-L / 2, L / 2, nx + 1), np.arange(len(k)), indexing='ij'); Y, Z = np.interp(k, l, q[:, 0])[K], np.interp(k, l, q[:, 1])[K]
    Y, Z = Y + np.sign(Y) * lump(X, Y, Z, seed, a), Z + (Z > 2) * lump(X, Y, Z, seed + 1, a * .8); G = np.stack([X, Y, Z], -1); M.quads(G, np.stack([there(X / 46 + 10.3 + seed), there(k[K] / 30)], -1), 'box', flip=True)
    for s in (-1, 1):
        P = G[0 if s < 0 else -1]; P = np.concatenate([P, P[:1]]); T = np.stack([np.broadcast_to((s * (L / 2 + 1.6), 0, H * .5), P[:-1].shape), P[:-1], P[1:]], 1); T = T if s < 0 else T[:, ::-1]; M.add(T, M.uv('box', np.clip(.5 + T[..., 1] / 46, 0, 1), np.clip(1 - (T[..., 2] + 8) / 50, 0, 1)), ang=80)
    for i in range(int(many(M, 5.2, 1.7, 0) * (L + W) * .5)):
        x = r.uniform(-L / 2, L / 2); o = 1 if i % 2 else -1
        if i % 11 == 0: p = np.array((o * (L / 2 + .8), r.uniform(-w, w), r.uniform(3, H))); out = np.array((o, 0, .2))
        elif i % 5 < 2: p = np.array((x, o * w * r.uniform(.72, 1.0), H - r.uniform(.2, 3.4))); out = np.array((0, o * .8, .8))            # the shoulder, where the outline is seen
        else: p = np.array((x, o * (w - .3), 2 + (H - 5) * r.random())); out = np.array((0, o, .15))
        d = unit(out * .75 + (0, 0, .75) + r.normal(0, .38, 3)); h = r.uniform(5.0, 8.0) * (1, 1.5, 1)[M.q]; M.card('boxA' if r.random() < .5 else 'boxB', p - d * h * .5, d, np.cross(d, out) + r.normal(0, .2, 3), h, (p[0] * .9, 0, H * .4), up=.25)
    X, Y = np.meshgrid(np.linspace(-L / 2 - .6, L / 2 + .6, many(M, 23, 12, 4)), np.linspace(-w * .98, w * .98, many(M, 10, 6, 4)), indexing='ij'); base = np.interp(np.abs(Y), [0, w * .42, w * .8, w * .97], [H + .4, H, H - rd * .25, H - rd * 1.1])
    e = np.minimum((1 - np.abs(Y) / (w * (.95 + .10 * np.sin(X * .33 + seed) * np.sin(X * .13 + seed * 2)))) * 3.2, (L / 2 + .6 - np.abs(X)) / 4); M.pillow(X, Y, base + lump(X, Y, base, seed + 1, .7 if M.q < 2 else 0), 3.4, np.clip(e, 0, 1) * (1 + .22 * np.sin(X * .19 + seed) * np.cos(Y * .4))); M.hbox(-L / 2, L / 2, -w, w, -6, H + 2)


def hedge(M): clipped(M, 64, 21, 34, 1.3)
def hedge_long(M): clipped(M, 104, 22, 36, 2.1)


def globe(M, R, seed, sq=.92):
    """box clipped to a ball"""
    r = M.r; n, m = many(M, (20, 13), (12, 8), (7, 5)); t, f = np.meshgrid(np.linspace(0, 2 * math.pi, n + 1), np.linspace(-math.pi * .42, math.pi / 2, m + 1), indexing='ij'); q = R * (1 + (.045 * np.sin(3 * t + seed) * np.cos(2 * f) + .035 * np.sin(5 * t + f * 4 + seed) if M.q < 2 else 0)); c = np.array((0, 0, R * sq * .92 + 2.0))
    M.quads(np.stack([q * np.cos(f) * np.cos(t), q * np.cos(f) * np.sin(t), q * np.sin(f) * sq], -1) + c, np.stack([np.abs(np.linspace(-1, 1, n + 1))[:, None] + 0 * f, 1 - (f - f.min()) / np.ptp(f) * .95], -1), 'box', ang=80)
    for i in range(many(M, 150, 46, 0)): z = r.uniform(-.7, 1); o = ring(r.uniform(0, 6.28)) * math.sqrt(1 - z * z) + (0, 0, z); d = unit(o * .7 + (0, 0, .55) + r.normal(0, .35, 3)); h = r.uniform(4.6, 7.2) * (1, 1.6, 1)[M.q]; M.card('boxA' if i % 2 else 'boxB', c + o * R * (1, 1, sq) * .97 - d * h * .5, d, np.cross(d, o) + r.normal(0, .2, 3), h, c, up=.2)
    n, m = many(M, (20, 6), (12, 3), (7, 2)); t, k = np.meshgrid(np.linspace(0, 2 * math.pi, n + 1), np.linspace(1, 0, m + 1), indexing='ij'); f = k * (.86 + .15 * np.sin(3 * t + seed) + .11 * np.sin(5 * t + 1) + .06 * np.sin(9 * t)); keep = np.clip((1 - k) * 1.6, 0, 1); q = R + 2.6 * keep ** .6 - .6 * (keep == 0)
    G = np.stack([q * np.sin(f) * np.cos(t), q * np.sin(f) * np.sin(t), q * np.cos(f) * sq], -1) + c; M.quads(G, G[..., :2] / 256, 'snow', ang=80); M.hulls.append(np.array([c + ring(a) * R * math.cos(b) + (0, 0, R * math.sin(b) * sq) for a in np.arange(8) * .785 for b in (-1.1, -.4, .4, 1.2)]))


def ball_a(M): globe(M, 13.5, .7)
def ball_b(M): globe(M, 9.5, 2.3)


def yew(M):
    """planted yew kept in shape: a tight egg of dark sprays, 100 high"""
    r = M.r; H = 100.0; w = lambda t: 23.0 * np.clip(np.sin(math.pi * np.clip(.16 + .84 * t, 0, 1) ** .86), 0, 1) ** .72; n, m = many(M, (14, 12), (10, 7), (8, 7)); t, a = np.meshgrid(np.linspace(0, 1, m + 1), np.linspace(0, 2 * math.pi, n + 1), indexing='ij'); q = w(t) * (.80 if M.q < 2 else .96) * (1 + .07 * np.sin(3 * a + t * 9))
    M.quads(np.stack([q * np.cos(a), q * np.sin(a), 3 + (H - 8) * t], -1), np.stack([np.abs(np.linspace(-1, 1, n + 1))[None] + 0 * t, there(t * 3)], -1), 'box', flip=True); M.tube([(0, 0, -12), (0, 0, 8)], (4.6, 3.8), n=8); k = many(M, 330, 120, 26)
    for i in range(k): z = ((i + r.random()) / k) ** .9; o = ring(i * 2.39996); p = o * w(z) * .74 + (0, 0, 5 + (H - 14) * z); d = unit(o * r.uniform(.45, .85) + (0, 0, r.uniform(.65, 1.1)) + r.normal(0, .14, 3)); M.card('yew', p, d, np.cross(d, o) + r.normal(0, .3, 3), r.uniform(13, 18) * (1, 1.45, 2.2)[M.q], (0, 0, p[2] - 8), up=.25, bend=.12, seg=2 if i % 2 else 1)
    M.hulls.append(np.array([ring(a) * 15 * k + (0, 0, z) for a in np.arange(8) * .785 for k, z in ((.8, -6), (1.2, 34), (.4, 90))]))


def conifer(M, H, R, tiers):
    r = M.r; M.tube([(0, 0, -10), (0, 0, H * .5), (.6, 0, H * .97)], (R * .08, R * .034, .2), n=7)
    for i in range(tiers):
        t = i / (tiers - 1); z = H * (.07 + .84 * t ** .92); l = R * (1 - t) ** .85 * 1.06 + 4.5; n = (int(10 - 4 * t), max(4, int(7 - 3 * t)), 3 if i % 2 == 0 else 0)[M.q]
        for k in range(n):
            o = ring(2 * math.pi * (k + .5 * (i % 2)) / n + r.normal(0, .13)); rise = -.16 + .75 * t + r.normal(0, .05); q = l * r.uniform(.86, 1.1) * (1, 1.05, 1.15)[M.q]; s = np.cross(o, (0, 0, 1.0)); p = np.array((0, 0, z)) + o * .4; M.card('fir', p, o + (0, 0, rise), s, q, (0, 0, z - q * .9), w=q * (.92, 1.1, 1.7)[M.q], bend=.20 * (1 - t), seg=3, up=.5)
            if M.q == 0 or M.q == 1 and k % 2: M.card('fir', p + (0, 0, -.5), o + (0, 0, rise - .12), s * .35 + (0, 0, 1.0), q * .84, (0, 0, z - q * .6), w=q * .44, bend=.20 * (1 - t), seg=2, up=.3)
    for a in (0, 1.05, 2.1)[:many(M, 3, 2, 2)]: M.card('fir', (0, 0, H * .84), (0, 0, 1), ring(a), H * .17, w=H * .08, up=.3); M.card('fir', (0, 0, H * .62), (0, 0, 1), ring(a + .5), H * .26, w=H * .11, up=.3)
    M.hulls.append(np.array([ring(a) * R * .1 + (0, 0, z) for a in np.arange(8) * .785 for z in (-6, H * .7)]))


def spruce_a(M): conifer(M, 96, 31, 13)
def spruce_b(M): conifer(M, 58, 21, 9)


def bush(M, ch, H, spread, n, stems=7, cx=1.0):
    r = M.r; n = many(M, n, max(5, int(n * .6)), 3)
    for i in range(n): a = math.pi * i / n + r.normal(0, .14); o = ring(a + math.pi / 2) * (1 if i % 2 else -1); d = unit(o * (r.uniform(.05, .42) if i > 1 else .04) + (0, 0, 1.0)); h = H * r.uniform(.84, 1.03); M.card(ch, o * spread * r.uniform(.02, .20) + (0, 0, -1.4), d, ring(a), h / d[2], (0, 0, H * .2), w=h * r.uniform(.95, 1.25) * (1, 1.05, 1.15)[M.q] * cx, up=.6)
    for i in range(many(M, stems, 3, 0)): o = ring(i * 2.4 + r.uniform(0, 1)); l = H * r.uniform(.45, .7); M.tube([o * .8 + (0, 0, -5), o * (1.4 + spread * .10) + (0, 0, l * .5), o * (2 + spread * .30) + (0, 0, l)], (.75, .55, .25), n=5, caps=False)
    M.hbox(-spread * .4, spread * .4, -spread * .4, spread * .4, -4, H * .8)


def shrub_a(M): bush(M, 'twigA', 44, 20, 11)
def shrub_b(M): bush(M, 'twigB', 42, 19, 12)
def shrub_low(M): bush(M, 'twigA', 27, 15, 8, 4, 1.25)


def thicket(M, L, W, H, n):
    r = M.r; n = many(M, n, int(n * .55), max(4, int(n * .22))); t = np.linspace(0, 1, 7)
    for i in range(n):
        x = -L * .42 + L * .84 * (i + .5) / n + r.normal(0, 2); y = r.uniform(-1, 1) * W * .26; h = H * (1 - .38 * abs(x / (L / 2)) ** 2) * r.uniform(.86, 1.08); a = r.uniform(-.75, .75) + (math.pi / 2 if i % 4 == 3 else 0); M.card('bramble', (x, y, -1.5 - (i % 2) * H * .30), (r.normal(0, .12), np.sign(y) * r.uniform(.05, .38), 1.0), ring(a), h * (1 + (i % 2) * .22), (x * .7, 0, -4), w=h * r.uniform(1.1, 1.5) * (1, 1.2, 1.5)[M.q], up=.55)
    for i in range(many(M, 4, 2, 0)): o = unit(np.array((r.uniform(.4, 1) * (1 if i % 2 else -1), r.uniform(-1, 1), 0))); l = r.uniform(.30, .46) * L; M.tube(np.stack([r.uniform(-.35, .35) * L + o[0] * l * t, o[1] * l * t * W / L * 1.7, -2 + H * r.uniform(.6, .9) * 4 * t * (1 - t) - 1.5 * t], -1), np.linspace(.28, .16, 7), n=3, caps=False)      # long canes that root where they touch the ground
    M.hbox(-L * .4, L * .4, -W * .3, W * .3, -4, H * .7)


def bramble_a(M): thicket(M, 92, 46, 35, 20)
def bramble_b(M): thicket(M, 54, 38, 28, 12)


def thorn(M):
    """the hedge on a field bank: hawthorn and sloe with brambles through it, 150 long, 30 high"""
    r = M.r; L = 146.0; n = many(M, 34, 18, 9)
    for i in range(n): c = ('twigA', 'bramble', 'twigB', 'bramble')[i % 4]; x = -L / 2 + L * (i + .5) / n + r.normal(0, 2.5); h = 31 * r.uniform(.78, 1.06) * (1 - .35 * abs(2 * x / L) ** 4); s = i % 2 * .24; M.card(c, (x, r.uniform(-8, 8), -2 - s * h), (r.normal(0, .16), r.normal(0, .26), 1.0), ring(r.uniform(-.8, .8) + (math.pi / 2 if i % 5 == 4 else 0)), h * (1 + s), (x * .95, 0, -8), w=h * r.uniform(1.2, 1.6) * (1, 1.2, 1.6)[M.q], up=.6)
    for i in range(many(M, 9, 5, 0)): x = r.uniform(-.45, .45) * L; M.tube([(x, 0, -4), (x + r.normal(0, 2), r.normal(0, 2), 9), (x + r.normal(0, 5), r.normal(0, 5), 21)], (.9, .7, .3), n=5, caps=False)
    M.hbox(-L * .45, L * .45, -9, 9, -4, 20)


def stand(M, chs, L, W, H, n, low, tufts=0, lean=.16):
    """reeds and stalks: upright cards every way round, thicker in the middle, some bent over"""
    r = M.r; n = many(M, n, int(n * .55), max(3, int(n * .28)))
    for i in range(n): c = chs[i % len(chs)]; x = r.uniform(-.5, .5) * L if i > 1 else (i - .5) * L * .3; e = 1 - (2 * x / L) ** 2; y = r.uniform(-.5, .5) * W * math.sqrt(max(.1, e)); h = (H + low) * (.7 + .3 * e) * r.uniform(.80, 1.0); M.card(c, (x, y, -low), (r.normal(0, lean), r.normal(0, lean), 1.0), ring(i * 1.1 + r.normal(0, .25)), h, (0, 0, -20), w=h * CH[c][2] / CH[c][3] * (1, 1.35, 1.9)[M.q], up=.75)
    for i in range(many(M, tufts, tufts // 2, 0)): M.card('grass', (r.uniform(-.5, .5) * L, r.uniform(-.5, .5) * W, -low * .3 - .5), (r.normal(0, .2), r.normal(0, .2), 1.0), ring(r.uniform(0, 3.1)), r.uniform(.30, .46) * H + low * .3, (0, 0, -20), up=.75)
    M.hbox(-L * .4, L * .4, -W * .4, W * .4, -low, H * .6)


def reed_a(M): stand(M, ('reedA', 'reedB'), 74, 30, 47, 24, 12, 8)
def reed_b(M): stand(M, ('reedB', 'reedA'), 40, 24, 41, 13, 12, 5)
def cattail(M): stand(M, ('cattail', 'reedA', 'cattail'), 46, 24, 45, 14, 12, 5)
def reed_belt(M): stand(M, ('reedA', 'reedB', 'reedA', 'cattail'), 156, 38, 47, 50, 13, 14)
def weeds(M): stand(M, ('grass', 'thistle', 'grass', 'grass', 'flower'), 138, 24, 29, 38, 2, 14, .18)
def grass_a(M): stand(M, ('grass',), 44, 20, 26, 14, 2, 0, .22)
def thistle(M): stand(M, ('thistle', 'thistle', 'flower'), 30, 20, 40, 9, 1.5, 5, .12)
def border(M): stand(M, ('flower', 'flower', 'thistle'), 62, 17, 33, 21, 1.5, 9, .12)


def leafcard(M, x, y0, z, s, n, a, up, flat=False):
    """patch of ivy, middle at x, z, lying along its face n, turned by a; never behind the wall"""
    n = unit(np.array(n, float)); u = np.array((math.sin(a), 0, math.cos(a))) if not flat else np.array((math.sin(a), math.cos(a), 0)); u = unit(u - n * (u @ n)); v = np.cross(u, n); y = y0 if flat else max(y0, .4 + (abs(u[1]) + abs(v[1])) * s * .5); M.card('ivyA', np.array((x, y, z)) - u * s / 2, u, v, s, None, up=up)


def ivy_wall(M, L, H):
    """ivy on a wall (y = 0): stems from one root, a thick shoulder of leaves, fingers feeling their way up"""
    r = M.r; f = r.uniform(0, 6.28, 5); top = lambda x: float(H * (.58 + .22 * math.sin(x * 10.4 / L + f[0]) + .20 * math.sin(x * 22 / L + f[1])) * np.clip(1.2 - (2 * x / L) ** 2 * 1.05, .12, 1)); c = (15.0, 19.0, 24.0)[M.q]; nx, nz = max(2, round(L / c)), max(2, round(H / c))
    for i in range(many(M, 5, 3, 0)): x = (i - 2) * L * .13 + r.normal(0, 2); M.card('ivystem', (x, .5, -3), (r.normal(0, .12) + x / L * .7, 0, 1), (-1, 0, 0), r.uniform(.40, .55) * H, None, up=.15)
    for lay, i, j in ((a, b, d) for a in range(2 if M.q == 0 else 1) for b in range(nx) for d in range(nz)):
        x = -L / 2 + L * (i + .5) / nx + r.normal(0, c * .18); z = H * (j + .5) / nz + r.normal(0, c * .18); t = top(x)
        if z > t or z < 5 and M.q < 2 and r.random() < .5: continue
        leafcard(M, x, .9 + lay * 1.5 + np.clip((t - z) / (H * .4), .1, 1) * (.5 + .5 * math.sin(x * .09 + f[3]) ** 2) * r.uniform(1.5, 4.2), z, c * r.uniform(1.35, 1.75), (r.normal(0, .20), 1.0, r.normal(.12, .16)), r.uniform(-.8, .8), .35)
    for i in range(many(M, int(L / 4), int(L / 8), int(L / 16))): x = r.uniform(-.47, .47) * L; h = r.uniform(13, 27); M.card('ivyB', (x, .7 + r.random(), max(2, top(x) - h * r.uniform(.62, .95))), (r.normal(0, .5), .03, 1), (-1, 0, 0), h, None, up=.2)
    M.hbox(-L / 2, L / 2, 0, 3, 0, H * .7)


def ivy_a(M): ivy_wall(M, 104, 118)
def ivy_b(M): ivy_wall(M, 62, 84)
def ivy_c(M): ivy_wall(M, 156, 104)
def ivy_d(M): ivy_wall(M, 88, 122)
def ivy_e(M): ivy_wall(M, 72, 78)


def ivy_over(M, L, D):
    """ivy that comes over a wall under its coping (z = 0, the wall's face y = 0) and hangs down: L long, about D deep"""
    r = M.r; f = r.uniform(0, 6.28, 3); deep = lambda x: D * (.54 + .30 * math.sin(x * .11 + f[0]) + .16 * math.sin(x * .23 + f[1])) * math.sqrt(max(.05, 1 - (2 * x / L) ** 2)); c = (13.0, 18.0, 24.0)[M.q]; nx = round(L / c)
    for i in range(nx):
        x = -L / 2 + L * (i + .5) / nx + r.normal(0, 2)
        leafcard(M, x, 3.5 + r.uniform(0, 2), r.uniform(-1, 2), c * 1.5, (r.normal(0, .2), 1.0, .75), r.uniform(-1.5, 1.5), .4)          # the shoulder that swells out from under the coping and its snow
        for j in range(many(M, 5, 4, 3)):
            z = 2 - j * c * .85 + r.normal(0, 1.5)
            if -z <= deep(x): leafcard(M, x, 2.4 + r.uniform(0, 2.6), z, c * r.uniform(1.4, 1.8), (r.normal(0, .2), 1.0, .3 + r.normal(0, .12)), r.uniform(-.7, .7), .3)
    for i in range(many(M, 20, 9, 0)): x = r.uniform(-.47, .47) * L; h = r.uniform(14, 28); M.card('ivyB', (x, 2.2 + r.random() * 1.5, -deep(x) + h * .55), (r.normal(0, .3), .02, -1), (1, 0, 0), h, None, up=.2)
    M.hbox(-L / 2, L / 2, 0, 5, -30, 5)


def ivy_top(M): ivy_over(M, 92.0, 56)
def ivy_top_b(M): ivy_over(M, 148.0, 44)
def ivy_top_c(M): ivy_over(M, 64.0, 70)


def espalier(M):
    """pear trained on wires against a wall: three pairs of level arms, spurs with buds, jute ties. 112 wide, 82 high"""
    r = M.r; y = 5.2; [M.box((s * 54.0, 2.4, 39), (2.4, 2.4, 92)) for s in ((-1, 0, 1) if M.q < 2 else (-1, 1))]; M.tube([(0, y, -10), (.5, y, 12), (-.4, y, 40), (.3, y, 70)], (3.0, 2.4, 1.9, 1.3), n=8); t = np.linspace(0, 1, many(M, 7, 5, 3))
    for i, z in enumerate((26, 48, 70)):
        if M.q < 2: M.tube([(-55, 4.0, z), (55, 4.0, z)], .22, 'bark', 3, False)
        for s in (-1, 1):
            l = 50 - i * 2.0; M.tube(np.stack([s * l * t, y + 0 * t, z - 3.5 * (1 - np.minimum(1, t * 5)) + .5 * np.sin(t * 9 + i)], -1), np.linspace(1.5, .7, len(t)), n=6); n = many(M, 9, 5, 3)
            for k in range(n): x = s * (6 + (l - 8) * (k + .5) / n); h = r.uniform(6, 11) * (1, 1.15, 1.5)[M.q]; M.card('twigA', (x, y, z), (r.normal(0, .25), r.uniform(-.05, .28), 1.0), ring(r.uniform(-.5, .5)), h, (x, -20, z - 6), w=h * .55, crop=(0.0, .55), up=.4)
            if M.q == 0: [M.tube([(s * l * q - .7, y - .2, z + .2), (s * l * q + .7, y - .2, z + .2)], 1.75 - .7 * q, 'jute', 6, False) for q in (.34, .68, .97)]
            if M.q < 2: M.bar(*sorted((s * l * .12, s * l * .8)), y, 1.1, z + .9, 1.5, 9, -.55, i)
    M.hbox(-55, 55, 0, 7, -4, 78)


def fruit(M):
    """young fruit tree in a garden: trunk wrapped in sacking, a stake, a crown that was pruned. 126 high"""
    r = M.r; M.tube([(0, 0, -12), (0, 0, 0), (.6, .3, 24), (1.2, -.4, 48), (.6, 0, 66)], (4.6, 3.5, 2.9, 2.6, 2.2), n=9); M.tube([(.1, 0, 4), (.6, .3, 24), (1.0, -.3, 41)], (3.75, 3.4, 3.1), 'jute', 9, False); M.tube([(-6.5, 1, -14), (-6.0, 1, 62)], (1.5, 1.5), 'wood', 6); n = many(M, 5, 3, 2)
    if M.q < 2: M.tube([(-7.6, .6, 47), (3.8, -.2, 47.5)], (1.0, 1.0), 'jute', 5, False)
    for i in range(6):
        o = ring(i * 1.047 + .3); l = r.uniform(34, 44); P = np.cumsum([np.array((.8, 0, 50 + i * 2.6)), o * l * .36 + (0, 0, l * .30), o * l * .28 + (0, 0, l * .46), o * l * .14 + (0, 0, l * .52)], 0); M.tube(P, (1.7, 1.25, .8, .35), n=6)
        for k in range(n): t = (.30 + .7 * k / n) * 3; j = min(int(t), 2); h = r.uniform(24, 36) * (1, 1.12, 1.35)[M.q]; M.card('twigA', P[j] + (P[j + 1] - P[j]) * (t - j), o * r.uniform(.1, .7) + (0, 0, 1) + r.normal(0, .3, 3), ring(r.uniform(0, 3.14)), h, (0, 0, 60), w=h * .62, up=.4)
    for s in ((1, 0, 0), (0, 1, 0)): M.card('twigA', (.6, 0, 64), (0, 0, 1), s, 60, (0, 0, 60), w=34, up=.4)
    M.hulls.append(np.array([ring(a) * 4.5 + (0, 0, z) for a in np.arange(6) * 1.047 for z in (-6, 84)]))


def rose(M):
    """rose made ready for the frost: canes tied up with jute, earth drawn up round the foot, spruce twigs laid on it"""
    r = M.r; n, m = many(M, (14, 4), (9, 3), (6, 2)); t, k = np.meshgrid(np.linspace(0, 2 * math.pi, n + 1), np.linspace(1, 0, m + 1), indexing='ij'); q = 11 * k * (1 + .12 * np.sin(3 * t)); M.quads(np.stack([q * np.cos(t), q * np.sin(t), -1.5 + 7.0 * (1 - k ** 2)], -1), np.stack([.5 + .45 * k * np.cos(t), .5 + .22 * k * np.sin(t)], -1), 'earth'); n = many(M, 6, 4, 2)
    for i in range(n): a = math.pi * i / n; M.card('rose', ring(a + 1.57) * r.uniform(-1, 1) + (0, 0, 2), (r.normal(0, .05), r.normal(0, .05), 1), ring(a), 41 * r.uniform(.9, 1.02), (0, 0, 10), up=.5)
    M.tube([(3, 1, -4), (2.6, .8, 41)], (.95, .9), 'wood', 5)
    if M.q < 2: [M.tube([(0, 0, z), (.2, 0, z + 2.2)], (2.7 + e, 2.6 + e), 'jute', 8, False) for z, e in ((15, 0), (27, .9))]
    for i in range(many(M, 8, 4, 0)): o = ring(i * .785 + r.normal(0, .2)); M.card('fir', o * 1.5 + (0, 0, 7.4), o + (0, 0, -.42), np.cross(o, (0, 0, 1)), r.uniform(12, 16), (0, 0, -6), w=9, bend=.12, seg=2, up=.8)
    M.hbox(-5, 5, -5, 5, -4, 34)


def frame(M, L, W, h=7.0):
    """bed edged with boards on pegs, earth with snow in its hollows"""
    for s in (-1, 1):
        M.box((0, s * W / 2, h / 2 - 2.5), (L, 1.5, h + 5)); M.box((s * (L / 2 - .75), 0, h / 2 - 2.5), (1.5, W - 1.5, h + 5)); M.bar(-L * .49, L * .49, s * W / 2, .9, h, 1.9, many(M, 12, 7, 3))
        if M.q == 0: [M.box((x, s * (W / 2 + 1.5), h / 2 - 2), (2.2, 1.6, h + 9)) for x in (-L * .36, 0, L * .36)]
    X, Y = np.meshgrid(np.linspace(-L / 2 + .7, L / 2 - .7, many(M, 17, 9, 4)), np.linspace(-W / 2 + .7, W / 2 - .7, many(M, 7, 5, 3)), indexing='ij'); Z = h - 1.8 + (.8 if M.q < 2 else 0) * np.sin(X * .31) * np.sin(Y * .45); M.quads(np.stack([X, Y, Z], -1), np.stack([there(X / 17 + 8), there(Y / 34 + 8)], -1), 'earth')
    M.pillow(X, Y, Z, 1.7, np.clip(np.sin(X * .13 + 1) * np.sin(Y * .21 + X * .05) * 1.6 - .1, 0, 1) * np.clip((W / 2 - .7 - np.abs(Y)) / 3, 0, 1)); M.hbox(-L / 2, L / 2, -W / 2, W / 2, -5, h)


def head(M, p, h, R, n, ch, seg=3):
    """kale: a trunk with a rosette of arching leaves; older ones lower and flatter"""
    r = M.r; p = np.array(p, float); n = many(M, n, int(n * .6), max(3, n // 4))
    if M.q < 2: M.tube([p + (0, 0, -3), p + (0, 0, h)], (.8, .7), 'bark', 5, False)
    for i in range(n): o = ring(i * 2.39996 + r.uniform(0, .3)); t = i / n; l = R * r.uniform(.9, 1.12) * (1 - .30 * t) * (1, 1.1, 1.3)[M.q]; M.card(ch, p + o * .7 + (0, 0, h * (.72 + .28 * t)), o * (1.0 - .72 * t) + (0, 0, .35 + t), np.cross(o, (0, 0, 1)), l, p + (0, 0, h - 8), w=l * .60, bend=.40 * (1 - t), seg=seg, up=.6)


def bed_kale(M):
    frame(M, 92, 36); r = M.r
    for i, s in ((i, s) for i in range(6) for s in (-1, 1)):
        x = -38 + i * 15.2
        if (i, s) in ((1, 1), (4, -1)): M.tube([(x, s * 8.6, 3), (x + .6, s * 8.6, 8.5)], (.9, .8), 'bark', 6)                                        # cut for the kitchen
        else: head(M, (x + r.normal(0, .8), s * 8.6 + r.normal(0, .8), 5.5), r.uniform(3, 6), r.uniform(9.5, 12.5), 17, 'kaleA')


def bed_sprouts(M):
    frame(M, 92, 36); r = M.r
    for i, s in ((i, s) for i in range(5) for s in (-1, 1)):
        if (i, s) == (2, 1): continue
        p = np.array((-36 + i * 18 + r.normal(0, .8), s * 9 + r.normal(0, .8), 5.0)); q = p + (r.normal(0, 1.2), r.normal(0, 1.2), r.uniform(20, 27)); M.tube([p - (0, 0, 3), q], (1.0, .9), 'bark', 5, False); T = np.linspace(.12, .93, many(M, 13, 5, 3)); M.tube([p + (q - p) * t for t in T], [(2.45 - .8 * t) * (1 + (.05 * (-1) ** k if M.q == 0 else 0)) for k, t in enumerate(T)], 'sprouts', 9, False); head(M, q - (0, 0, 4), 4.0, 8.5, 9, 'kaleB', 2)


def beans(M):
    """bean poles left standing, tied at the top, last year's dry vines on them: 88 long, 74 high"""
    frame(M, 88, 26, 5.0); r = M.r
    for i in range(6):
        x = -36 + i * 14.4; t = np.array((x + r.normal(0, .8), 0, 66 + r.uniform(-1.5, 1.5)))
        for s in (-1, 1):
            p = np.array((x + r.normal(0, 1.2), s * 9.5, -6)); e = t + (t - p) * .10; M.tube([p, e], (.95, .7), 'wood', 5)
            for q in many(M, (.18, .42, .62), (.3, .58), ()):
                if r.random() < .8: M.card('twigB' if r.random() < .6 else 'twigA', p + (e - p) * q, (e - p) + r.normal(0, 5, 3), ring(r.uniform(0, 3.1)), r.uniform(15, 24), (x, 0, 20), w=5.5, up=.4)
        if M.q == 0: M.tube([t + (-1.2, 0, .1), t + (1.2, 0, .1)], (2.1, 2.1), 'jute', 6, False)
    M.tube([(-44, 0, 66.6), (44, 0, 66.2)], (.9, .8), 'wood', 5); M.bar(-41, 41, 0, .8, 67.0, 1.3, many(M, 18, 9, 3), -.7)


def sprigs(M):
    """spruce and box twigs stuck into a window box for the winter: 38 long, wall at y = 0, z = 0 on the box's rim; they lean out, the window sill hangs 4 u over the box"""
    r = M.r; n = many(M, 17, 9, 4)
    for i in range(n): f = i % 3; h = r.uniform(9, 13); x = -17 + 34 * (i + .5) / n + r.normal(0, .8); M.card('fir', (x, 4.6 - f * .4, -1.0), (r.normal(0, .35), 1.0, (-.12, .22, .48)[f]), (1, 0, 0), h, (x, 1, -6), w=h * .72, bend=.05 if f else .22, seg=2, up=.5)
    for i in range(many(M, 5, 2, 0)): x = -13 + i * 6.5; M.card('boxA' if i % 2 else 'boxB', (x, 4.8, -1), (r.normal(0, .2), 1, .42), (1, 0, 0), 6.5, (x, 2, -4), up=.4)
    M.hbox(-18, 18, 0, 7, -1, 7)


def litter(M):
    """leaves the wind has left at a hedge's foot: thin, for level places"""
    for i in range(many(M, 3, 2, 1)): M.card('litter', (M.r.normal(0, 4), -15 + M.r.normal(0, 3), .5 + i * .35), (0, 1, 0), ring(M.r.uniform(-.2, .2)), 30, None, up=1.0)
    M.hbox(-14, 14, -10, 10, -1, .6)


# name: (surface, far = 1: keeps its near mesh longer)
KIND = {'hedge': ('foliage', 1), 'hedge_long': ('foliage', 1), 'ball_a': ('foliage', 0), 'ball_b': ('foliage', 0), 'yew': ('foliage', 1), 'spruce_a': ('foliage', 1), 'spruce_b': ('foliage', 0), 'shrub_a': ('foliage', 0), 'shrub_b': ('foliage', 0), 'shrub_low': ('foliage', 0), 'bramble_a': ('foliage', 1), 'bramble_b': ('foliage', 0),
    'reed_a': ('foliage', 1), 'reed_b': ('foliage', 0), 'cattail': ('foliage', 0), 'thorn': ('foliage', 1), 'reed_belt': ('foliage', 1), 'weeds': ('foliage', 1), 'grass_a': ('foliage', 0), 'thistle': ('foliage', 0), 'border': ('foliage', 0), 'ivy_a': ('foliage', 1), 'ivy_c': ('foliage', 1), 'ivy_d': ('foliage', 1), 'ivy_e': ('foliage', 1), 'ivy_b': ('foliage', 1), 'ivy_top': ('foliage', 1), 'ivy_top_b': ('foliage', 1), 'ivy_top_c': ('foliage', 1), 'espalier': ('wood', 1), 'fruit': ('wood', 1), 'rose': ('foliage', 0), 'bed_kale': ('dirt', 0),
    'bed_sprouts': ('dirt', 0), 'beans': ('wood', 0), 'sprigs': ('foliage', 0), 'litter': ('foliage', 0)}
MODELS = {k: (globals()[k], *v) for k, v in KIND.items()}


def mesh(name, q): M = Mesh(q, sum(map(ord, name)) * 7 + 1); MODELS[name][0](M); return M


def smd(path, P, NN, U, S):
    L = ['version 1', 'nodes', '0 "root" -1', 'end', 'skeleton', 'time 0', '0 0 0 0 0 0 0', 'end', 'triangles']
    for m in ('green', 'snow'):
        for p, n, u in zip(P[S == m], NN[S == m], U[S == m]): L.append('cf_g_' + m); L += ['0 %.3f %.3f %.3f %.4f %.4f %.4f %.5f %.5f' % (p[j][1], -p[j][0], p[j][2], n[j][1], -n[j][0], n[j][2], u[j][0], 1 - u[j][1]) for j in (0, 1, 2)]
    open(path, 'w', newline='\n').write('\n'.join(L + ['end']) + '\n')


def material():
    import modelio; t = REL + '/tex/cf_green_%s.png'; modelio.write_vmat(ADD, REL + '/cf_green.vmat', {k: t % k for k in ('color', 'normal', 'rough', 'ao')}, 'mg_coldfront: winter plants (tools/make_green.py, AI-generated)', alpha=t % 'mask', backfaces=True, extra=['SystemAttributes', '{', '\tPhysicsSurfaceProperties "foliage"', '}'])


def models(names=()):
    import modelio; d = ADD + '/' + REL; os.makedirs(d, exist_ok=True); j = OUT + '/green.json'; J = json.load(open(j)) if os.path.exists(j) and names else {}
    for m in names or MODELS:
        tri, ms, used, hs = [], [], set(), []; _, surf, far = MODELS[m]
        for q in (0, 1, 2):
            M = mesh(m, q); P, NN, U, S = M.done(); ok = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) > 2e-3; P, NN, U, S = P[ok], NN[ok], U[ok], S[ok]; assert np.isfinite(P).all() and np.isfinite(NN).all() and np.isfinite(U).all(), m
            tri.append(len(P)); used |= set(S); n = 'cf_g_%s_lod%d' % (m, q); ms.append(n); smd('%s/%s.smd' % (d, n), P, NN, U, S)
            if not q: H = [thin(h) for h in M.hulls]; lo, hi = P.min((0, 1)), P.max((0, 1))
        for k, h in enumerate(H): n = 'cf_g_%s_hull%d' % (m, k); modelio.write_hull_smd('%s/%s.smd' % (d, n), [h]); hs.append(n)
        t = (0, 32, 85) if far else (0, 22, 60); open('%s/cf_g_%s.vmdl' % (d, m), 'w', newline='\n').write(modelio.vmdl_text('cf_g_' + m, REL, ms, [('cf_g_green.vmat', REL + '/cf_green.vmat')] + [('cf_g_snow.vmat', SNOW)] * ('snow' in used), hs, surface=surf, lod_thresholds=[v / modelio.LOD_SCALE for v in t]))
        A = np.concatenate(H); J[m] = dict(tris=tri, min=lo.round(1).tolist(), max=hi.round(1).tolist(), solid=[A.min(0).round(1).tolist(), A.max(0).round(1).tolist()], hulls=len(H), slots=sorted(used)); print('%-12s %5d %5d %4d  x %4d..%-4d y %4d..%-4d z %4d..%-4d' % (m, *tri, lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]), flush=True)
    json.dump(J, open(j, 'w'), indent=1)


def check():
    J = json.load(open(OUT + '/green.json')); d = ADD + '/' + REL; bad = [] if set(J) == set(MODELS) else ['models: %d written, %d wanted' % (len(J), len(MODELS))]
    for m, v in J.items():
        a, b, c = v['tris']; bad += ['%s: near mesh %d' % (m, a)] * (a >= 5000) + ['%s: far mesh %d' % (m, c)] * (c > 600) + ['%s: distance meshes not lighter %s' % (m, v['tris'])] * (not a > b > c) + [m + ': no hull'] * (not v['hulls']) + ['%s lod%d missing' % (m, q) for q in range(3) if not os.path.exists('%s/cf_g_%s_lod%d.smd' % (d, m, q))]
    t = d + '/tex/'; bad += [f for f in os.listdir(t) if any(s & (s - 1) for s in Image.open(t + f).size)]; n = [v['tris'] for v in J.values()]
    print('make_green check: %d models, near meshes %d..%d triangles, far ones %d..%d, 1 new material, pictures %s' % (len(J), min(v[0] for v in n), max(v[0] for v in n), min(v[2] for v in n), max(v[2] for v in n), ', '.join('%s %d' % (f[9:-4], Image.open(t + f).size[0]) for f in sorted(os.listdir(t))))); [print('  ' + b) for b in bad]; print('ok' if not bad else 'NOT ok'); return bool(bad)


# ================================================================ drawing
VS = '''#version 330
in vec3 p, n; in vec2 t; in float s; uniform mat4 m, sm; out vec3 N, W, Q; out vec2 T; out float K; void main(){ N = n; W = p; T = t; K = s; vec4 q = sm * vec4(p + n, 1.); Q = q.xyz * .5 + .5; gl_Position = m * vec4(p, 1.); }'''
FS = '''#version 330
in vec3 N, W, Q; in vec2 T; in float K; out vec4 o; uniform sampler2D c, a, nm, sn; uniform sampler2DShadow sh; uniform vec3 sun; void main(){ vec3 n = normalize(N), k;
 if(K < .5){ if(texture(a, T).r < .5) discard; k = pow(texture(c, T).rgb, vec3(2.2)); vec3 q = texture(nm, T).rgb * 2. - 1.; vec3 u = normalize(cross(vec3(0, 0, 1), n) + vec3(1e-4, 0, 0)), v = cross(n, u); n = normalize(n * q.z + u * q.x + v * q.y); }
 else { k = pow(texture(sn, T).rgb, vec3(2.2)); if(K > 1.5) k *= .8; if(K < 1.5 && !gl_FrontFacing) k = vec3(1, 0, 1); }
 float s = 0.; for(int i = -1; i < 2; i++) for(int j = -1; j < 2; j++) s += texture(sh, Q + vec3(vec2(i, j) / 1500., -.002)); s /= 9.;
 vec3 l = vec3(1., .94, .85) * .85 * max(dot(n, sun), 0.) * s + mix(vec3(.22, .21, .20), vec3(.52, .57, .62), n.z * .5 + .5) * .85; vec3 e = k * l; e = e * 1.25 / (1. + .25 * e); o = vec4(pow(e, vec3(1. / 2.2)), 1.); }'''


def draw(names, q=0, size=(620, 520)):
    """the sheet with its cut-out and normals, sun with shadow, sky, on snow ground; snow seen from behind is drawn magenta (a wrong winding would show)"""
    import moderngl; g = gl(); d = ADD + '/' + REL + '/tex/cf_green_'; W, H = size[0] * 2, size[1] * 2; tx = []; out = []
    for f in (d + 'color.png', d + 'mask.png', d + 'normal.png', MP.SNOWPIC + 'cf_w_snow_color.png'): im = Image.open(f).convert('RGB'); t = g.texture(im.size, 3, im.tobytes()); t.build_mipmaps(); t.anisotropy = 8; tx.append(t)
    pr = g.program(vertex_shader=VS, fragment_shader=FS); sp = g.program(vertex_shader='''#version 330
in vec3 p; in vec2 t; in float s; uniform mat4 m; out vec2 T; out float K; void main(){ T = t; K = s; gl_Position = m * vec4(p, 1.); }''', fragment_shader='''#version 330
in vec2 T; in float K; uniform sampler2D a; void main(){ if(K < .5 && texture(a, T).r < .5) discard; }''')

    def look(e, f, fov): d = unit(f - e); s = unit(np.cross(d, (0, 0, 1.0))); V = np.eye(4); V[0, :3], V[1, :3], V[2, :3] = s, np.cross(s, d), -d; V[:3, 3] = -V[:3, :3] @ e; a = 1 / math.tan(math.radians(fov) / 2); P = np.zeros((4, 4)); P[0, 0], P[1, 1], P[2, 2], P[2, 3], P[3, 2] = a * H / W, a, -9001 / 8999, -18000 / 8999, -1; return P @ V
    for m in names or list(MODELS):
        P, NN, U, S = mesh(m, q).done(); lo, hi = P.min((0, 1)), P.max((0, 1)); lo[2] = lo[2] if (m.startswith('ivy_top') or m == 'sprigs') else 0; c = (lo + hi) / 2; r = np.linalg.norm(hi - lo) / 2; wall = m in ('ivy_a', 'ivy_b', 'ivy_top', 'espalier', 'sprigs'); G = 900; z0 = -90 if (m.startswith('ivy_top') or m == 'sprigs') else 0
        A = [np.concatenate([P.reshape(-1, 3), NN.reshape(-1, 3), U.reshape(-1, 2), np.repeat((S == 'snow').astype(float), 3)[:, None]], 1)]; f = lambda p, n: A.append(np.array([(*p[i], *n, *((0, 0), (4, 0), (4, 4), (0, 4))[i], 2) for i in (0, 1, 2, 0, 2, 3)], float)); f(((-G, -G, z0), (G, -G, z0), (G, G, z0), (-G, G, z0)), (0, 0, 1))
        if wall: h = 0 if m.startswith('ivy_top') else 260; f(((G, 0, z0), (-G, 0, z0), (-G, 0, h), (G, 0, h)), (0, 1, 0)); f(((-G, -14, h), (G, -14, h), (G, 0, h), (-G, 0, h)), (0, 0, 1))
        A = np.concatenate(A).astype('f4'); b = g.buffer(A.tobytes()); az = math.radians(62 if wall else -62); y, p = math.radians(70 if wall else 222), math.radians(38); sun = np.array((math.cos(y) * math.cos(p), math.sin(y) * math.cos(p), math.sin(p))); e = c + np.array((math.cos(az), math.sin(az), .34)) * r * 3.3
        ls = unit(np.cross(-sun, (0, 0, 1.0))); V = np.eye(4); V[0, :3], V[1, :3], V[2, :3] = ls, np.cross(ls, -sun), sun; V[:3, 3] = -V[:3, :3] @ c; sm = np.diag([1 / (r * 1.6), 1 / (r * 1.6), -1 / 600.0, 1]) @ V; dt = g.depth_texture((2048, 2048)); dt.compare_func = '<='; df = g.framebuffer(depth_attachment=dt); df.use(); df.clear(depth=1.0)
        g.enable(moderngl.DEPTH_TEST); g.disable(moderngl.CULL_FACE); sp['m'].write(sm.T.astype('f4').tobytes()); tx[1].use(1); sp['a'] = 1; g.vertex_array(sp, [(b, '3f 12x 2f 1f', 'p', 't', 's')]).render(); fb = g.framebuffer([g.renderbuffer((W, H), samples=4)], g.depth_renderbuffer((W, H), samples=4)); fin = g.framebuffer([g.renderbuffer((W, H))]); fb.use(); fb.clear(.66, .70, .73, 1.0, 1.0)
        pr['m'].write(look(e, c, 36).T.astype('f4').tobytes()); pr['sm'].write(sm.T.astype('f4').tobytes()); pr['sun'] = tuple(sun); [t.use(i) for i, t in enumerate(tx)]; dt.use(4); [pr.__setitem__(k, i) for i, k in enumerate(('c', 'a', 'nm', 'sn', 'sh'))]; g.vertex_array(pr, [(b, '3f 3f 2f 1f', 'p', 'n', 't', 's')]).render(); g.copy_framebuffer(fin, fb)
        im = Image.frombytes('RGB', (W, H), fin.read(components=3)).transpose(Image.FLIP_TOP_BOTTOM).resize(size, Image.LANCZOS); ImageDraw.Draw(im).text((6, 4), '%s  %dx%dx%d  %d triangles' % (m, *(hi - lo), len(P)), fill=(10, 10, 10)); out.append(im)
    n = min(3, len(out)); o = Image.new('RGB', (size[0] * n, size[1] * math.ceil(len(out) / n))); [o.paste(im, (k % n * size[0], k // n * size[1])) for k, im in enumerate(out)]; os.makedirs(OUT + '/look', exist_ok=True); f = OUT + '/look/green_%s_q%d.jpg' % ('_'.join(names)[:50] or 'all', q); o.save(f, quality=88); print(f)


def main():
    a = sys.argv[1:] or ['all']; n = [x for x in a[1:] if x in MODELS]
    if a[0] in ('all', 'sheet'): sheet([x for x in a[1:] if x in CH])
    if a[0] in ('all', 'sheet', 'models'): material()
    if a[0] in ('all', 'models'): models(n)
    if a[0] == 'draw': draw(n, int(next((x[2:] for x in a if x.startswith('q=')), 0)))
    if a[0] in ('all', 'models', 'check'): return check()


if __name__ == '__main__': sys.exit(main())
