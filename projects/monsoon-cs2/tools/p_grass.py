"""Elephant grass clumps a / b / c (round 7 K1; same model names, taken from here by p_jungle.specs) and the card kit p_rice.py shares.

Why new: the old clumps (p_jungle.clump) were full-width cards whose strip had blades across its whole foot, so every card met the
ground in a 58-u straight dense line and a clump read as a square block with a hard edge on the ground (gen 8 / 9 camera r_corner).
Here
  - a strip is painted as plants: 3-4 culms on a narrow foot, leaves leaving them at different heights and arching over, so only a
    few stems touch the ground and the card's own width never shows there;
  - the clump's outline is an irregular lobed radius: tall cards inside, thinner toward the rim;
  - the rim is short cards laid outward 22-50 degrees (arching leaves), some of them dead: straw-coloured, bent leaves;
  - every card of one strip shares one atlas chart (the atlas holds 5-6 strips, not one copy per card), so a texel is about 0.12 u.
Cover (review): cards in front of a standing player at the clump's middle hide 74 / 78 / 54 % of him (old 69 / 62 / 56 %).
LODs: 1 at 120 (1,728 u at 1080p) keeps every card with fewer segments, 2 at 240 (3,456 u) is flat cards with half the rim, widened.
Thresholds in a spec are divided by modelio.LOD_SCALE because vmdl_text multiplies them by it (docs/OVERHAUL_5_LODS.md).
AI-generated (Claude) for skink52."""
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
import geo
import modelio
import mv_geo as MG
import shaders as S
from noise import fbm, smoothstep

SS = 3                      # supersampling of the painted strips
_IMG = {}


# ---------------------------------------------------------------- painting, in world units (x across from the middle, z up)
class Strip:
    """one painted card: size (w, h) u at q px per u; blades are drawn in the order given (back first)"""
    def __init__(self, w, h, q=7.0):
        self.w, self.h, self.q = float(w), float(h), float(q)
        self.W, self.H = int(round(w * q)), int(round(h * q)); self.k = q * SS
        self.rgb = Image.new('RGB', (self.W * SS, self.H * SS)); self.a = Image.new('L', (self.W * SS, self.H * SS), 0)
        self.d, self.da = ImageDraw.Draw(self.rgb), ImageDraw.Draw(self.a)

    def px(self, p): return ((p[0] + self.w / 2) * self.k, (self.h - p[1]) * self.k)

    def poly(self, pts, col):
        q = [self.px(p) for p in pts]; c = tuple(int(np.clip(v, 0, 1) * 255) for v in col)
        self.d.polygon(q, fill=c); self.da.polygon(q, fill=255)

    def ribbon(self, P, hw, c0, c1, fold=0.16):
        """a leaf along the points P with half widths hw; one side of the midrib is lighter than the other (a folded leaf)"""
        P = np.asarray(P, float); t = np.gradient(P, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9
        n = np.stack([-t[:, 1], t[:, 0]], 1) * np.asarray(hw)[:, None]; L, R = P + n, P - n; m = len(P) - 1
        for i in range(m):
            f = i / max(m - 1, 1); c = np.asarray(c0) * (1 - f) + np.asarray(c1) * f
            self.poly([L[i], P[i], P[i + 1], L[i + 1]], c * (1 + fold)); self.poly([P[i], R[i], R[i + 1], P[i + 1]], c * (1 - fold))

    def leaf(self, x, z, ang, length, wid, c0, c1, droop=1.0, kink=None, n=12, dry=False):
        """a leaf from (x, z) at ang (radians from vertical, + to the right) that arches over by droop radians toward its tip;
        kink (t, radians): a leaf broken over at t. Kept inside the strip (drawn shorter, never cut off)"""
        ts = np.linspace(0, 1, n + 1); sg = 1.0 if ang >= 0 else -1.0
        a = ang + sg * droop * ts ** 1.7
        if kink: a = a + sg * kink[1] * smoothstep(kink[0] - 0.05, kink[0] + 0.05, ts)
        a = np.clip(a, -2.9, 2.9); st = length / n
        P = np.zeros((n + 1, 2)); P[0] = (x, z)
        for i in range(n): P[i + 1] = P[i] + st * np.array([np.sin(a[i]), np.cos(a[i])])
        lim = self.w / 2 - wid * 0.6; ex = np.abs(P[:, 0]).max()                  # a leaf that would leave the side is drawn shorter
        if ex > lim: P = P[0] + (P - P[0]) * max((lim - abs(x)) / max(ex - abs(x), 1e-6), 0.05)
        top = self.h - 0.9 - wid * 0.3                                            # ... or the top
        if P[:, 1].max() > top: P = P[0] + (P - P[0]) * max((top - z) / max(P[:, 1].max() - z, 1e-6), 0.05)
        hw = wid / 2 * np.minimum(1.0, 0.45 + 2.2 * ts) * (1 - ts) ** 0.55 + 0.06
        if not dry: self.ribbon(P, hw, c0, c1)
        return P

    def done(self):
        rgb = np.asarray(self.rgb.resize((self.W, self.H), Image.BOX), np.float32) / 255.0
        a = np.asarray(self.a.resize((self.W, self.H), Image.BOX), np.float32) / 255.0
        rgb = rgb / np.maximum(a, 1e-3)[..., None]                           # unpremultiply (the unpainted ground of the strip is black)
        _, (iy, ix) = ndimage.distance_transform_edt(a < 0.35, return_indices=True)      # leaf colour bled out under the cut-out
        out = np.zeros((self.H, self.W, 4), np.float32); out[..., :3] = np.clip(rgb[iy, ix], 0, 1); out[..., 3] = np.clip(a * 1.25, 0, 1)
        return out


def mix(a, b, t): return np.asarray(a, float) * (1 - t) + np.asarray(b, float) * t


# the elephant-grass colours of p_jungle.grass_img (the map's rendercolor tint is tuned on them): deep, lit, dry; and a dead straw
DEEP, LIT, DRY, STRAW = (0.20, 0.27, 0.09), (0.50, 0.56, 0.22), (0.66, 0.60, 0.34), (0.62, 0.52, 0.31)


def _leafcol(rng, depth, dead=0.0):
    if rng.rand() < dead: c = mix(STRAW, (0.46, 0.36, 0.20), rng.rand() * 0.7); return c * 0.72, c
    t = 0.2 + 0.8 * depth * rng.uniform(0.6, 1.0); c = mix(DEEP, DRY if rng.rand() < 0.13 else LIT, t)
    return mix(DEEP, c, 0.45), c


def _plume(s, rng, P):
    """a feathery seed head round the end of a stem"""
    ax = P[-1] - P[-3]; a0 = np.arctan2(ax[0], ax[1])
    for i in range(110):
        f = rng.rand(); p = P[-1] * f + P[-3] * (1 - f)
        a = a0 + rng.choice((-1, 1)) * rng.uniform(0.15, 0.75); l = rng.uniform(1.8, 3.4) * (1.1 - f * 0.55)
        c = mix((0.52, 0.45, 0.28), (0.78, 0.72, 0.53), rng.rand())
        q = p + l * np.array([np.sin(a), np.cos(a)]); n = np.array([np.cos(a), -np.sin(a)]) * 0.2
        s.poly([p - n, p + n, q], c)


def tall(seed, w=58.0, h=92.0, culms=4, spread=0.20, plumes=1, dead=0.10, q=7.0):
    """upright plants: `culms` stems on a foot `spread` of the width either side of the middle, 6-8 arching leaves on each"""
    key = ('tall', seed, w, h, culms, spread, plumes, dead, q)
    if key in _IMG: return _IMG[key]
    rng = np.random.RandomState(seed); s = Strip(w, h, q); todo = []
    xs = np.linspace(-1, 1, culms) * spread * w + rng.normal(0, 0.035, culms) * w
    order = rng.permutation(culms)
    for k, j in enumerate(order):
        x = xs[j]; dep = (k + 0.5) / culms; H = h * (rng.uniform(0.76, 0.99) if k < culms - 1 else 0.97)
        lean = x / w * 0.35 + rng.normal(0, 0.05); c0, c1 = _leafcol(rng, dep)
        todo.append((dep, 'stem', (x, -1.0, lean, H - 2.0, 1.15, c0 * 0.95, mix(c0, c1, 0.6)), k >= culms - plumes))
        st = s.leaf(x, -1.0, lean, H - 2.0, 1.15, c0, c0, droop=0.10, dry=True)      # where the stem runs: its leaves start on it
        for i in range(8):                       # leaves up the stem, alternate sides
            f = 0.04 + 0.80 * (i + rng.uniform(0, 0.9)) / 8.0; sg = 1 if (i + k) % 2 else -1
            c0, c1 = _leafcol(rng, min(1.0, dep * 0.6 + 0.4 * f + rng.uniform(0, 0.2)), dead * (1.6 - 1.4 * f))
            todo.append((dep + rng.uniform(-0.25, 0.25), 'leaf', (np.interp(f, np.linspace(0, 1, len(st)), st[:, 0]), np.interp(f, np.linspace(0, 1, len(st)), st[:, 1]), sg * rng.uniform(0.10, 0.42) + lean, h * rng.uniform(0.30, 0.52),
                         rng.uniform(1.5, 2.5), c0, c1), dict(droop=rng.uniform(0.35, 1.5), kink=(rng.uniform(0.4, 0.7), rng.uniform(0.9, 1.6)) if rng.rand() < 0.16 else None)))
        for i in range(4):                       # leaves from the foot
            c0, c1 = _leafcol(rng, dep * 0.6 + rng.uniform(0, 0.25), dead * 2.0)
            todo.append((dep - 0.3, 'leaf', (x + rng.normal(0, 1.2), -1.0, rng.normal(0, 0.30), h * rng.uniform(0.32, 0.70), rng.uniform(1.6, 2.6), c0, c1),
                         dict(droop=rng.uniform(0.2, 1.1), kink=(rng.uniform(0.35, 0.65), rng.uniform(0.9, 1.7)) if rng.rand() < 0.18 else None)))
    for _, kind, a, x in sorted(todo, key=lambda t: t[0]):
        if kind == 'leaf': s.leaf(*a, **x)
        else:
            P = s.leaf(*a, droop=0.10)
            if x: _plume(s, rng, P)
    _IMG[key] = s.done(); return _IMG[key]


def splay(seed, w=46.0, h=42.0, n=17, dead=0.22, foot=5.0, q=7.0, short=0.45):
    """a rim fan: leaves from one narrow foot, long ones in the middle, short to the sides, drooping; dead: the share of straw leaves"""
    key = ('splay', seed, w, h, n, dead, foot, q, short)
    if key in _IMG: return _IMG[key]
    rng = np.random.RandomState(seed); s = Strip(w, h, q)
    for i in range(n):
        dep = (i + 0.5) / n; ang = rng.uniform(-0.95, 0.95); c0, c1 = _leafcol(rng, 0.25 + 0.75 * dep, dead)
        s.leaf(rng.normal(0, foot * 0.5), -1.0, ang, h * rng.uniform(short, 1.04) * (1.0 - 0.22 * abs(ang)), rng.uniform(1.4, 2.3), c0, c1,
               droop=rng.uniform(0.1, 1.0), kink=(rng.uniform(0.4, 0.75), rng.uniform(0.8, 1.7)) if rng.rand() < (0.45 if dead > 0.5 else 0.14) else None)
    _IMG[key] = s.done(); return _IMG[key]


# ---------------------------------------------------------------- cards
def strip_shader(strips):
    """chart k is strip k: [(image, foot darkening), ...]; the strips are sampled bilinearly"""
    def sh(ctx):
        cw = np.array([[c['w'], c['h']] for c in ctx.chart_info])[ctx.chart]
        u = np.clip(ctx.S[:, 0] / cw[:, 0], 0, 1); v = np.clip(ctx.S[:, 1] / cw[:, 1], 0, 1); ids = S.part_param(ctx, 'img', 0).astype(int)
        col = np.zeros((ctx.n, 3), np.float32); al = np.zeros(ctx.n, np.float32)
        for i in np.unique(ids):
            sel = ids == i; img, foot = strips[i]; H, W = img.shape[:2]
            c = np.stack([(1 - v[sel]) * H - 0.5, u[sel] * W - 0.5]); s = [ndimage.map_coordinates(img[..., k], c, order=1, mode='nearest') for k in range(4)]
            col[sel] = np.stack(s[:3], 1) * (1 - foot * (1 - smoothstep(0.0, 0.5, v[sel])))[:, None]; al[sel] = s[3]
        n = fbm(u * 3.0, v * 4.0, ids * 7.3, 2, seed=77)
        return dict(color=np.clip(col * (0.95 + 0.12 * n[:, None]), 0, 1), rough=np.full(ctx.n, 0.78, np.float32), metal=al, height=np.zeros(ctx.n, np.float32),
                    ao=0.62 + 0.38 * smoothstep(0.0, 0.55, v))      # darker at the foot (needs bake.py's 'ao' hook; without it: voxel AO)
    return sh


def cards_mesh(cards, strips):
    """cards: dicts img, p (foot middle), u (width vector), v (height vector), bend, nv, up -> one mesh; card k's chart is its strip's,
    shared by all the cards that use it. Chart ids are the same in every LOD."""
    m = geo.Mesh()
    m.charts = [dict(w=im.shape[1] / 10.0, h=im.shape[0] / 10.0, mat='card', atlas='cut') for im, _ in strips]
    m.parts = [geo.frame(img=i) for i in range(len(strips))]
    V, N, T, F, C = [], [], [], [], []; nv = 0
    for c in cards:
        u = np.asarray(c['u'], float)
        q = MG.card(np.asarray(c['p'], float) - u / 2, u, c['v'], 'card', nv=c['nv'], bend=c.get('bend', (0, 0, 0)), up=c.get('up', 0.5))
        V.append(q.V); N.append(q.N); T.append(q.T); F.append(q.F + nv); C.append(np.full(len(q.F), c['img'])); nv += len(q.V)
    m.V, m.N, m.T, m.F, m.FC = np.vstack(V), np.vstack(N), np.vstack(T), np.vstack(F), np.concatenate(C); m.FP = m.FC.copy()
    return m


def spec(lod_cards, strips, thresholds, cut=1024, surface='grass'):
    """build_prop spec of a card model: lod_cards = [cards of LOD0, LOD1, ...], thresholds = the vmdl's switch thresholds from LOD1 on"""
    used = {c['img'] for c in lod_cards[0]}; assert used == set(range(len(strips))), 'strips not used in LOD0: %s' % (set(range(len(strips))) - used)
    return dict(lods=[cards_mesh(c, strips) for c in lod_cards], lod_thresholds=[0.0] + [t / modelio.LOD_SCALE for t in thresholds], size=cut, decal_size=256, ground=0.0,
                surface=surface, metal=False, shaders={'card': strip_shader(strips)}, decal_imgs={}, stock={}, hulls=[], normal_strength=1.0,
                atlases={'cut': dict(size=cut, alpha=lambda b: b['metal'], metal=False, fill=0.92, backfaces=True)})


# ---------------------------------------------------------------- the clumps
def outline(rng, R):
    """irregular outline: radius over the angle, 2, 3 and 5 lobes"""
    a, b, c = rng.uniform(0, 2 * np.pi, 3)
    return lambda th: R * (0.78 + 0.13 * np.cos(2 * th + a) + 0.13 * np.cos(3 * th + b) + 0.07 * np.cos(5 * th + c))


def clump_cards(seed, n_tall, n_rim, R, elong=1.0, width=58.0, height=92.0, strips=(3, 3), lean=0.14, rim=1.0):
    """strips = (tall strips, rim strips): image ids 0.. and then the rim's. Tall cards fill the outline, the rim's stand on it"""
    rng = np.random.RandomState(seed); rad = outline(rng, R); out = []; ga = np.pi * (3 - 5 ** 0.5); t0 = rng.uniform(0, 6.28)
    for k in range(n_tall):
        th = t0 + k * ga; f = np.sqrt((k + 0.35) / n_tall); r = 0.80 * f * rad(th) + rng.normal(0, 0.04) * R
        c = np.array([r * np.cos(th) * elong, r * np.sin(th), -2.0]); ang = th + np.pi / 2 + rng.uniform(-0.9, 0.9) if k % 3 else rng.uniform(0, np.pi)
        ud = np.array([np.cos(ang), np.sin(ang), 0.0]); nd = np.array([-ud[1], ud[0], 0.0]); nd = nd if np.dot(nd, c) >= 0 else -nd
        h = height * (rng.uniform(0.93, 1.06) if k < 2 else rng.uniform(0.98, 1.05) - 0.26 * f); w = width * rng.uniform(0.86, 1.10)
        out.append(dict(kind='tall', img=k % strips[0], p=c, u=ud * w * (1 if rng.rand() < 0.5 else -1), v=np.array([0, 0, h]) + nd * h * rng.uniform(0.0, lean),
                        bend=nd * h * rng.uniform(0.05, lean) , nv=3))
    for k in range(n_rim):
        th = t0 + (k + rng.uniform(-0.3, 0.3)) * 2 * np.pi / n_rim; r = rad(th) * rng.uniform(0.70, 1.05)
        c = np.array([r * np.cos(th) * elong, r * np.sin(th), -1.5]); d = np.array([np.cos(th), np.sin(th), 0.0]); ta = th + np.pi / 2 + rng.uniform(-0.5, 0.5)
        ud = np.array([np.cos(ta), np.sin(ta), 0.0]); tilt = np.radians(rng.uniform(22, 50)); l = rng.uniform(32, 46) * rim; w = rng.uniform(38, 50) * rim
        out.append(dict(kind='rim', img=strips[0] + k % strips[1], p=c, u=ud * w * (1 if rng.rand() < 0.5 else -1), v=d * np.sin(tilt) * l + np.array([0, 0, np.cos(tilt) * l]),
                        bend=d * l * 0.14 + np.array([0, 0, -l * rng.uniform(0.08, 0.22)]), nv=2, up=0.6))
    return out


def lods(cards):
    l1 = [dict(c, nv=2 if c['kind'] == 'tall' else 1) for c in cards]
    l2 = [dict(c, nv=1) for c in cards if c['kind'] == 'tall'] + [dict(c, nv=1, u=np.asarray(c['u']) * 1.3) for c in cards if c['kind'] == 'rim'][::2]
    return [cards, l1, l2]


LOD_T = (120.0, 240.0)


def _strips(v):
    """three tall strips (one with plumes and a looser one) and three rim fans, the last one dead"""
    if v == 'c': return [(tall(41, 50, 84, 3, 0.15, 1), 0.42), (tall(42, 50, 84, 3, 0.19, 0), 0.42)], [(splay(51), 0.25), (splay(53, dead=0.8, n=13), 0.18)]
    o = 0 if v == 'a' else 200
    return ([(tall(43 + o, culms=4, spread=0.19, plumes=2), 0.42), (tall(44 + o, culms=4, spread=0.22, plumes=0), 0.42), (tall(45 + o, culms=3, spread=0.24, plumes=1, dead=0.22), 0.36)],
            [(splay(52 + o), 0.25), (splay(54 + o, n=15, dead=0.12), 0.25), (splay(56 + o, dead=0.8, n=13), 0.18)])


def grass_spec(v):
    ta, ri = _strips(v); n = (len(ta), len(ri))
    c = dict(a=lambda: clump_cards(131, 7, 6, 28.0, height=98.0, strips=n), b=lambda: clump_cards(132, 11, 9, 39.0, 1.45, 60.0, 102.0, strips=n),
             c=lambda: clump_cards(133, 4, 4, 14.0, width=50.0, height=90.0, strips=n, rim=0.85))[v]()
    return spec(lods(c), ta + ri, LOD_T, cut=512 if v == 'c' else 1024)


def specs():
    return {'elephant_grass_' + v: (lambda v=v: grass_spec(v)) for v in 'abc'}
