"""Is this LOD step visible at its switch distance? A picture test for LODs, on the CPU (numpy, no GPU, no game).

For whom: anyone who gives a CS2 prop or plant LODs and wants a yes or no before compiling, instead of a guessed switch_threshold.
foliage_lod.py lets every step in through this gate; LODs from any other tool (lod_decimate.py, Blender, ModelDoc) can be judged too.

usage: python create/lod_gate.py <before.smd> <after.smd> --threshold 120 [options]
           before = the step drawn until the switch, after = the step it switches to. Exit 0: passes, 1: visible or not judged, 2: usage or file error
       python create/lod_gate.py <before.smd> <after.smd> --search      the first of a list of thresholds at which the step passes
       python create/lod_gate.py --selftest
options: --first lod0.smd      also hold it against LOD0 (small steps add up)
         --kind foliage|hard   which limits (default: foliage when a material is alpha-tested, else hard)
         --vmdl model.vmdl     materials from the model: its remaps, vmats and textures; --addon <root> when it isn't found from the vmdl
         --tex name=colour.png[,alpha.png]   a material's textures given by hand (repeat it); alpha.png = alpha tested at 0.5
         --unit 14.4           world units per threshold unit (below); --sheet out.png  a picture: before | after | difference x 3
         A material without a texture is drawn with a wave pattern along its UVs, so that a texture that slides still shows.

What it does: draws both meshes as 1920 x 1080 at CS2's fov 90 shows them from the switch distance, 8 directions at eye height and 4 from
30 deg above, 4 x 4 to 8 x 8 samples a pixel (2 x 2 where it fills over 300 pixels), real textures with mips, alpha test per sample, one sun. Per view it measures
  changed  % of the model's pixels that differ by more than 24 / 255 in a channel after a 3-pixel blur (worst view, and the mean)
  sky      the same with bright sky behind (level views): the hardest case for leaves
  cover    change of the covered area in % (a view where that is 3 pixels or less counts as 5 % at most)
  colour   change of the mean colour, of 255;  bright: % of pixels brighter than anything before
and divides each by its limit (FOLIAGE, FOLIAGE_FIRST, HARD). The worst quotient is the score: 1 or less passes. `hard` also wants the
two surfaces within a pixel (p95) and three (p99.5) of each other.

Distance: CS2 switches at threshold x K x instance scale from the bounds' centre, K = screen height x (4/3) / 100: 14.4 u at 1080p, 19.2 at
1440p. One pixel at the switch is threshold / 50 u at ANY resolution, so a step that passes at 1080p passes at 1440p. K comes from reading
ValveResourceFormat, it hasn't been calibrated in game: if you measure another distance (half: 7.2), pass --unit.
It is not CS2's renderer: no fog, wind, translucency or shadow, and mips are made here (coverage-keeping), not the compiled ones
(with plainly halved mips whole grass clumps vanished far off).
Faces of a material that is not two-sided are culled as in game, so a face a LOD tool turned over fails.
Nothing is judged from nearer than twice the model's half diagonal (it would fill the screen; a --sheet of such a step is
drawn from there): a tree needs a later threshold.

How far checked: Unit tested (--selftest: known identical, shifted, shrunk, slid and turned-over meshes). The measures and limits come from
one map, where they ran on a GPU over 40 real plants and, the `hard` ones, its props (rendered); nobody has yet confirmed in CS2 that a step
that passes is not noticed. The limits are judgement, not perception research; that map allowed more on sky for vines (29 %)
and banyans (23 %). A bent or smeared bare trunk can pass: look at --sheet.
Needs numpy, scipy, Pillow; finds lod_decimate.py in its own folder.
AI-generated code for skink52's cs2mapping. Licence: PolyForm Noncommercial 1.0.0 (see LICENSE)."""
import argparse, math, os, re, sys
import numpy as np
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path: sys.path.insert(0, _HERE)                 # lod_decimate from this folder, also under python -I
import lod_decimate as LD

UNIT = 14.4                                 # world units per threshold unit at 1080p
PX = 720.0                                  # one pixel at distance d is d / PX u: 1080 / (2 x tan(73.74 deg / 2))
LEVEL = tuple((yaw, 3) for yaw in range(20, 380, 45)); ABOVE = tuple((yaw, 30) for yaw in (65, 155, 245, 335)); VIEWS = LEVEL + ABOVE
SKY, WOOD, GROUND = np.array([168., 180, 190]), np.array([90., 100, 80]), np.array([74., 82, 62])      # behind the model
SUN = np.array([-.36, .55, .75]); SUN = SUN / np.linalg.norm(SUN)
# limits against the step before, and for plants against LOD0 as well
FOLIAGE = dict(changed=5., changed_mean=1.5, sky=18., sky_mean=12., cover=5., cover_mean=2., colour=6., bright=.5)
FOLIAGE_FIRST = dict(cover=8., cover_mean=2., colour=7., sky=24.)
HARD = dict(changed=5., changed_mean=1.5)
SURFACE_PX = (1., 3.)                       # hard: p95 and p99.5 distance between the surfaces, in pixels at the switch
GRID = (40, 50, 60, 75, 90, 110, 135, 165, 200, 240, 290, 350, 420, 500)
NEAR = 2.                                   # not judged nearer than this many times the model's half diagonal
MAX_FRAGMENTS = 3_000_000                   # rasterised at once: memory, about 300 MB


# ---------------------------------------------------------------- materials
class Material:
    """mips: RGBA arrays 0..255, largest first (None: the wave pattern, `wave` radians per UV unit); ref: alpha test reference 0..1 or None"""
    def __init__(self, mips=None, ref=None, two_sided=False, wave=None):
        self.ref, self.two_sided, self.wave, self.mips = ref, two_sided, wave, mips
        if mips is not None:
            self.h = np.array([m.shape[0] for m in mips]); self.w = np.array([m.shape[1] for m in mips])
            self.at = np.cumsum([0] + [m.shape[0] * m.shape[1] for m in mips[:-1]])
            flat = np.concatenate([m.reshape(-1, 4) for m in mips]).astype('f4'); self.tex = dict(rgb=flat[:, :3].copy(), a=flat[:, 3:].copy())

    def sample(self, uv, level, channels):
        """trilinear; uv as in an SMD (v up); channels: 'rgb' or 'a'"""
        l0 = np.clip(np.floor(level).astype(int), 0, len(self.w) - 1); l1 = np.minimum(l0 + 1, len(self.w) - 1)
        f = np.clip(level - l0, 0, 1)[:, None]
        a = self._bilinear(uv, l0, channels); m = (f[:, 0] > 0) & (l1 > l0)
        if m.any(): a[m] += f[m] * (self._bilinear(uv[m], l1[m], channels) - a[m])
        return a

    def _bilinear(self, uv, l, ch):
        t, base = self.tex[ch], self.at[l]; w, h = self.w[l], self.h[l]; x, y = uv[:, 0] * w - .5, (1 - uv[:, 1]) * h - .5
        x0, y0 = np.floor(x), np.floor(y); fx, fy = (x - x0)[:, None], (y - y0)[:, None]
        x0, y0 = x0.astype(int), y0.astype(int); at = lambda i, j: np.take(t, base + (j % h) * w + i % w, 0)
        return ((at(x0, y0) * (1 - fx) + at(x0 + 1, y0) * fx) * (1 - fy) + (at(x0, y0 + 1) * (1 - fx) + at(x0 + 1, y0 + 1) * fx) * fy).astype('f4')

    def seen(self, uv):
        """is the texture drawn (alpha test passed) at these UVs? largest mip, nearest texel"""
        if self.ref is None or self.mips is None: return np.ones(len(uv), bool)
        a = self.mips[0][..., 3]; h, w = a.shape
        return a[np.floor((1 - uv[:, 1]) * h).astype(int) % h, np.floor(uv[:, 0] * w).astype(int) % w] >= self.ref * 255


def textured(rgba, ref=None, two_sided=None):
    """Material from one RGBA picture; its mips keep the share of texels that pass the alpha test, as CS2's compiler does for alpha-tested
    textures (plain halving makes far leaves vanish)"""
    from PIL import Image
    im = Image.fromarray(np.asarray(rgba, 'u1')); mips = [np.asarray(im, 'f4')]; share = (mips[0][..., 3] >= ref * 255).mean() if ref else 1.
    while min(im.size) >> len(mips) >= 4:
        x = np.asarray(im.resize((im.size[0] >> len(mips), im.size[1] >> len(mips)), Image.BOX), 'f4').copy()
        if ref and 0 < share < 1: x[..., 3] = np.clip(x[..., 3] * ref * 255 / max(np.quantile(x[..., 3], 1 - share), 1.), 0, 255)
        mips.append(x)
    return Material(mips, ref, bool(ref) if two_sided is None else two_sided)


def from_files(colour, alpha=None, ref=None, two_sided=None):
    from PIL import Image
    im = Image.open(colour); own = 'A' in im.getbands(); im = im.convert('RGBA')
    if alpha: im.putalpha(Image.open(alpha).convert('L').resize(im.size, Image.LANCZOS))
    elif not (own and ref): im.putalpha(255); ref = None
    return textured(np.asarray(im), ref, two_sided)


def from_vmat(path, root):
    """Material from a .vmat source file: colour and translucency texture, alpha test, back faces. None when its colour texture isn't there"""
    t = open(path, encoding='utf-8', errors='replace').read()
    def tex(key):
        m = re.search(r'"?Texture%s\d*"?\s+"([^"\[]+)"' % key, t); p = os.path.join(root, m.group(1)) if m else None
        return p if p and os.path.isfile(p) else None
    test = re.search(r'"?F_ALPHA_TEST"?\s+"?1', t); r = re.search(r'AlphaTestReference"?\s+"?([\d.]+)', t)
    two = bool(re.search(r'"?F_RENDER_BACKFACES"?\s+"?1', t) or re.search(r'shader"?\s+"[^"]*foliage', t))
    return from_files(tex('Color'), tex('Translucency') if test else None, (float(r.group(1)) if r else .5) if test else None, two) if tex('Color') else None


def addon_root(vmdl):
    """the folder that holds models/ and materials/, from where the vmdl lies"""
    d = os.path.dirname(os.path.abspath(vmdl))
    while os.path.basename(d) and os.path.basename(d) != 'models': d = os.path.dirname(d)
    return os.path.dirname(d) if os.path.basename(d) == 'models' else os.path.dirname(os.path.abspath(vmdl))


def vmdl_materials(text, names, root):
    """{SMD material name: Material} for the names whose vmat is found; the vmdl's own remaps come first, those of its default
    material group only: the skins are other clothes for the same mesh"""
    base = lambda s: s[:-5] if s.endswith('.vmat') else s; g = '_class = "%sMaterialGroup"(.*?)(?:_class = |\\Z)'
    g = re.search(g % 'Default', text, re.S) or re.search(g % '', text, re.S)
    remap = {base(a): b for a, b in re.findall(r'from = "([^"]+)"\s*to = "([^"]+)"', g.group(1) if g else text)}
    out = {}
    for n in names:
        p = os.path.join(root, remap.get(base(n), base(n) + '.vmat'))
        m = from_vmat(p, root) if os.path.isfile(p) else None
        if m: out[n] = m
    return out


# ---------------------------------------------------------------- the picture
def cross(P): return np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])


def uv_area2(X): a, b = X[:, 1, 6:] - X[:, 0, 6:], X[:, 2, 6:] - X[:, 0, 6:]; return a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]          # twice, signed


def samples(T, step=.6, cap=200000):
    """points spread evenly over triangles (n, 3, 3) and the area each stands for"""
    a = np.linalg.norm(cross(T), axis=1) / 2; st = max(step, math.sqrt(a.sum() / cap)); n = np.maximum(np.ceil(a / (st * st)), 1).astype(int)
    k = np.repeat(np.arange(len(T)), n)
    i = np.arange(len(k)) - np.repeat(np.cumsum(n) - n, n); s = np.sqrt((i + .5) / n[k]); v = (i * .6180339887) % 1
    return np.einsum('ij,ijk->ik', np.stack([1 - s, s * (1 - v), s * v], 1), T[k]), a[k] / n[k]


def surface(A, B, step=.6):
    """(p95, p99.5) of the distance between two surfaces (n, 3, 3), both ways, by area"""
    from scipy.spatial import cKDTree
    (a, wa), (b, wb) = samples(A, step), samples(B, step); r = []
    for p, w, q in ((a, wa, b), (b, wb, a)):
        d = cKDTree(q).query(p)[0]; o = np.argsort(d); c = np.cumsum(w[o]) / max(w.sum(), 1e-12)
        r.append([d[o][min(np.searchsorted(c, x), len(d) - 1)] for x in (.95, .995)])
    return tuple(float(x) for x in np.max(r, axis=0))


class Gate:
    """mats: the Material of each material index of the meshes. A mesh is (X, fm): corner rows (n, 3, 8) = position, normal, UV as
    lod_decimate.read_smd gives them, and the material index of each face. first: LOD0; it sets the frame and is what FOLIAGE_FIRST compares with"""
    def __init__(self, mats, first, unit=UNIT):
        self.mats, self.first, self.unit = list(mats), first, unit; P = first[0][:, :, :3].reshape(-1, 3)
        if not len(P): raise ValueError('LOD0 has no triangles')
        lo, hi = P.min(0), P.max(0); self.C, self.R = (lo + hi) / 2, max(float(np.linalg.norm(hi - lo) / 2), 1e-3); self.mem = {}; self.keep = [first]
        for i, m in enumerate(self.mats):                          # one wave of the pattern is about 24 u
            if m.mips is None and m.wave is None:
                X = first[0][first[1] == i]; uv = np.abs(uv_area2(X)).sum()
                m.wave = 2 * math.pi / 24 * math.sqrt(np.linalg.norm(cross(X[:, :, :3]), axis=1).sum() / uv) if uv > 1e-12 else 0.

    def distance(self, threshold): return threshold * self.unit

    def shot(self, mesh, d, yaw, pitch, only_cover=False):
        """-> (premultiplied colour (Z, Z, 3), cover (Z, Z) 0..1); pictures of meshes in self.keep are remembered"""
        key = next(((i, d, yaw, pitch, only_cover) for i, m in enumerate(self.keep) if m is mesh), None)
        if key not in self.mem or key is None:
            r = self._draw(*mesh, d, yaw, pitch, only_cover)
            if key is None: return r
            self.mem[key] = r
        return self.mem[key]

    def _draw(self, X, fm, d, yaw, pitch, only_cover):
        # (judge() refuses anything nearer: it wouldn't fit the picture, and further off it would look better than it is)
        d = max(d, self.R * NEAR); Z = int(math.ceil(2 * self.R / math.sqrt(d * d - self.R ** 2) * PX / 16)) * 16 + 16
        SS = 8 if Z <= 48 else 6 if Z <= 96 else 4 if Z <= 320 else 2; S = Z * SS
        y, p = math.radians(yaw), math.radians(pitch); fw = np.array([math.cos(y) * math.cos(p), math.sin(y) * math.cos(p), -math.sin(p)])
        r = np.array([fw[1], -fw[0], 0]) / math.hypot(fw[0], fw[1]); u = np.cross(r, fw); eye = self.C - fw * d
        two = np.array([m.two_sided for m in self.mats])[fm]; keep = (np.einsum('ij,ij->i', cross(X[:, :, :3]), eye - X[:, 0, :3]) > 0) | two
        X, fm = X[keep], fm[keep]
        q = X[:, :, :3] - eye; w = q @ fw; near = (w > 1).all(1); X, fm, q, w = X[near], fm[near], q[near], w[near]; k = PX * SS
        sx, sy = S / 2 + q @ r / w * k, S / 2 - q @ u / w * k
        x0, x1 = np.clip(np.ceil(sx.min(1) - .5), 0, S).astype(int), np.clip(np.floor(sx.max(1) - .5) + 1, 0, S).astype(int)
        y0, y1 = np.clip(np.ceil(sy.min(1) - .5), 0, S).astype(int), np.clip(np.floor(sy.max(1) - .5) + 1, 0, S).astype(int)
        nx = np.maximum(x1 - x0, 0); n = nx * np.maximum(y1 - y0, 0)
        det = (sx[:, 1] - sx[:, 0]) * (sy[:, 2] - sy[:, 0]) - (sx[:, 2] - sx[:, 0]) * (sy[:, 1] - sy[:, 0]); flat = np.abs(det) < 1e-9; n[flat] = 0
        det = np.where(flat, 1, det)
        # the two weights of a triangle change evenly over the picture: value at its box's first sample, and slopes
        g1x, g1y = (sy[:, 2] - sy[:, 0]) / det, (sx[:, 0] - sx[:, 2]) / det; g2x, g2y = (sy[:, 0] - sy[:, 1]) / det, (sx[:, 1] - sx[:, 0]) / det
        dx, dy = x0 + .5 - sx[:, 0], y0 + .5 - sy[:, 0]; s1, s2 = dx * g1x + dy * g1y, dx * g2x + dy * g2y
        level = self._levels(X, fm, sx / SS, sy / SS, det / SS ** 2); zb = np.zeros(S * S); tri = np.full(S * S, -1); bar = np.zeros((S * S, 3), 'f4')
        cum = np.cumsum(n); a = 0
        while a < len(n):
            b = max(int(np.searchsorted(cum, (cum[a - 1] if a else 0) + MAX_FRAGMENTS, 'right')), a + 1); r_ = slice(a, b); m = n[r_]; a = b
            each = lambda v: np.repeat(v[r_], m); i = np.arange(m.sum()) - np.repeat(np.cumsum(m) - m, m)
            if not len(i): continue
            iy, ix = np.divmod(i, each(nx)); b1 = each(s1) + ix * each(g1x) + iy * each(g1y); b2 = each(s2) + ix * each(g2x) + iy * each(g2y)
            ok = np.nonzero((b1 >= 0) & (b2 >= 0) & (b1 + b2 <= 1))[0]
            t = np.repeat(np.arange(r_.start, b), m)[ok]; at = (y0[t] + iy[ok]) * S + x0[t] + ix[ok]; b1, b2 = b1[ok], b2[ok]
            # perspective-correct weights
            B = np.stack([1 - b1 - b2, b1, b2], 1) / w[t]; iz = B.sum(1); B = B / iz[:, None]
            ok = np.ones(len(t), bool)
            for j, m in enumerate(self.mats):
                if m.ref is not None and m.mips is not None:
                    s = fm[t] == j
                    if s.any(): ok[s] = m.sample(np.einsum('ij,ijk->ik', B[s], X[t[s], :, 6:]), level[t[s]], 'a')[:, 0] >= m.ref * 255
            if only_cover: tri[at[ok]] = 0; continue
            # the nearest is written last
            ok &= iz > zb[at]; t, at, B, iz = t[ok], at[ok], B[ok], iz[ok]; o = np.argsort(iz, kind='stable'); zb[at[o]] = iz[o]; tri[at[o]] = t[o]
            bar[at[o]] = B[o]
        hit = np.nonzero(tri >= 0)[0]; box = lambda v: v.reshape(Z, SS, Z, SS, -1).mean((1, 3)); c = np.zeros(S * S, 'f4'); c[hit] = 1
        if only_cover: return None, box(c)[..., 0]
        col = np.zeros((S * S, 3), 'f4'); t = tri[hit]; A = np.einsum('ij,ijk->ik', bar[hit], X[t])
        N = A[:, 3:6] / np.maximum(np.linalg.norm(A[:, 3:6], axis=1, keepdims=True), 1e-9)
        N = np.where((N @ fw > 0)[:, None], -N, N); lit = np.maximum(N @ SUN, 0); C = np.zeros((len(hit), 3), 'f4')
        for j, m in enumerate(self.mats):
            s = fm[t] == j
            if not s.any(): continue
            if m.mips is None:
                C[s] = (255 * (.25 + .2 * N[s, 2] + .55 * lit[s]) * (.85 + .15 * np.sin(A[s, 6] * m.wave) * np.sin(A[s, 7] * m.wave)))[:, None]
            else: C[s] = m.sample(A[s, 6:], level[t[s]], 'rgb') * (.38 + .17 * N[s, 2] + .5 * lit[s])[:, None]
        col[hit] = np.clip(C, 0, 255); return box(col), box(c)[..., 0]

    def _levels(self, X, fm, sx, sy, det):
        """mip level of each triangle at one sample a pixel, anisotropy up to 4"""
        out = np.zeros(len(X)); det = np.where(np.abs(det) < 1e-12, 1e-12, det)
        for j, m in enumerate(self.mats):
            s = fm == j
            if m.mips is None or not s.any(): continue
            e1, e2 = (X[s, 1, 6:] - X[s, 0, 6:]) * (m.w[0], m.h[0]), (X[s, 2, 6:] - X[s, 0, 6:]) * (m.w[0], m.h[0])
            a, b = sx[s, 1] - sx[s, 0], sy[s, 1] - sy[s, 0]; c, d = sx[s, 2] - sx[s, 0], sy[s, 2] - sy[s, 0]
            # texels per pixel along x and y
            gx, gy = (e1 * d[:, None] - e2 * b[:, None]) / det[s, None], (e2 * a[:, None] - e1 * c[:, None]) / det[s, None]
            q = (gx * gx).sum(1) + (gy * gy).sum(1); r = np.abs(gx[:, 0] * gy[:, 1] - gx[:, 1] * gy[:, 0])
            big = np.sqrt((q + np.sqrt(np.maximum(q * q - 4 * r * r, 0))) / 2); small = r / np.maximum(big, 1e-9)
            out[s] = np.log2(np.maximum(big / np.clip(big / np.maximum(small, 1e-9), 1, 4), 1))
        return out

    # ------------------------------------------------------------ the measures
    def compare(self, before, after, d):
        """after against before at distance d -> {measure: worst value over the views, *_mean: average}"""
        from scipy.ndimage import uniform_filter
        blur = lambda x: np.abs(uniform_filter(x, (3, 3, 1))).max(2); V = []
        for q in VIEWS:
            (ra, ca), (rb, cb) = self.shot(before, d, *q), self.shot(after, d, *q); back = WOOD if q[1] < 15 else GROUND
            dr, dc = ra - rb, (cb - ca)[..., None]; n = max(int(((ca > .02) | (cb > .02)).sum()), 1); sa, sb = float(ca.sum()), float(cb.sum())
            ref = max(sa, 1e-6)
            la, lb = ra.sum(2) / np.maximum(ca, .02) / 3, rb.sum(2) / np.maximum(cb, .02) / 3
            top = np.percentile(la[ca > .3], 99.5) if (ca > .3).any() else 255; cov = 100 * (sb / ref - 1)
            share = lambda b: min(100. * (blur(dr + dc * b) > 24).sum() / n, 100.)
            V.append(dict(changed=share(back), sky=share(SKY) if q[1] < 15 else None, cover=cov, cover_=cov if abs(sb - sa) > 3 else float(np.clip(cov, -5, 5)),
                          colour=float(np.abs(ra.sum((0, 1)) / ref - rb.sum((0, 1)) / max(sb, 1e-6)).max()), bright=100. * max(int(((lb > top + 12) & (cb > .3)).sum()) - 2, 0) / n))
        g = lambda k: [v[k] for v in V if v[k] is not None]; mean = lambda k: float(np.mean(g(k)))
        return dict(changed=max(g('changed')), changed_mean=mean('changed'), sky=max(g('sky')), sky_mean=mean('sky'), cover=max(g('cover_'), key=abs), cover_mean=mean('cover'), colour=max(g('colour')), bright=max(g('bright')))

    def cover_mean(self, after, d):
        """mean change of covered area against LOD0 in %, from half the views (quicker than compare())"""
        return float(np.mean([100 * (self.shot(after, d, *q, True)[1].sum() / max(self.shot(self.first, d, *q, True)[1].sum(), 1e-6) - 1) for q in LEVEL[::2] + ABOVE[::2]]))

    def judge(self, before, after, threshold, kind='foliage'):
        """-> dict(ok, score, why, measures, first, surface): is the switch from `before` to `after` at this threshold small enough?"""
        if not len(after[0]) or not np.isfinite(after[0]).all():
            return dict(ok=False, score=float('inf'), why='empty mesh' if not len(after[0]) else 'not finite', measures={}, first={}, surface=None)
        d = self.distance(threshold)
        if d < NEAR * self.R:
            return dict(ok=False, score=float('inf'), why='too near: a model of this size is judged from %.0f u on' % (NEAR * self.R), measures={}, first={}, surface=None)
        w = self.compare(before, after, d); lim = FOLIAGE if kind == 'foliage' else HARD
        hits = [(abs(w[k]) / v, k) for k, v in lim.items()]; w0, s = {}, None
        if kind == 'foliage':
            w0 = w if before is self.first else self.compare(self.first, after, d)
            hits += [(abs(w0[k]) / v, k + ' against LOD0') for k, v in FOLIAGE_FIRST.items()]
        else:
            s = surface(before[0][:, :, :3], after[0][:, :, :3])
            hits += [(x / (m * d / PX), 'surface ' + n) for x, m, n in zip(s, SURFACE_PX, ('p95', 'p99.5'))]
        score, why = max(hits); return dict(ok=score <= 1, score=float(score), why=why, measures=w, first=w0, surface=s)

    def sheet(self, path, before, after, threshold):
        """before | after | difference x 3 for 4 level views and 2 from above"""
        from PIL import Image
        d = self.distance(threshold); rows = []
        for q in LEVEL[::2] + ABOVE[::2]:
            a, b = [r + (1 - c[..., None]) * WOOD for r, c in (self.shot(m, d, *q) for m in (before, after))]
            rows.append(np.concatenate([a, b, np.clip(np.abs(a - b) * 3, 0, 255)], 1))
        im = np.concatenate([np.concatenate(rows[:3]), np.concatenate(rows[3:])], 1).clip(0, 255).astype('u1'); k = max(1, 1400 // im.shape[1])
        Image.fromarray(im).resize((im.shape[1] * k, im.shape[0] * k), Image.NEAREST).save(path)


def tell(v):
    m = v['measures']; s = '%s: score %.2f (%s)' % ('passes' if v['ok'] else 'NOT JUDGED' if v['why'].startswith('too near') else 'VISIBLE', v['score'], v['why'])
    if m:
        s += '; changed %.1f / %.1f %%, on sky %.1f %%, cover %+.1f %%, colour %.1f' % (m['changed'], m['changed_mean'], m['sky'], m['cover'], m['colour'])
    return s + ('; surface p95 %.2f u' % v['surface'][0] if v['surface'] else '')


# ---------------------------------------------------------------- command line
def tex_args(items):
    """['name=colour.png,alpha.png'] -> {name: Material}"""
    out = {}
    for s in items or ():
        n, eq, f = s.partition('='); f = f.split(',')
        if not eq or not f[0]: raise ValueError('--tex wants name=colour.png or name=colour.png,alpha.png, not ' + s)
        out[n] = from_files(f[0], f[1] if len(f) > 1 else None, .5 if len(f) > 1 else None)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0], epilog='See the docstring at the top of the file.')
    ap.add_argument('before', nargs='?'); ap.add_argument('after', nargs='?'); ap.add_argument('--threshold', type=float)
    ap.add_argument('--search', action='store_true'); ap.add_argument('--first'); ap.add_argument('--kind', choices=('foliage', 'hard'))
    ap.add_argument('--vmdl'); ap.add_argument('--addon'); ap.add_argument('--tex', action='append')
    ap.add_argument('--unit', type=float, default=UNIT); ap.add_argument('--sheet'); ap.add_argument('--selftest', action='store_true')
    a = ap.parse_args(argv)
    if a.selftest: return selftest()
    if not a.after or (a.threshold is None) == (not a.search) or not a.unit > 0 or not (a.search or 0 < a.threshold < 1e6):
        ap.print_usage(); print('two SMDs and one of --threshold T (above 0) / --search are needed'); return 2
    try:
        R = [LD.read_smd(p) for p in (a.before, a.after, a.first or a.before)]; names = sorted({m for r in R for m in r[1]})
        at = {m: i for i, m in enumerate(names)}
        B, A, F = [(r[2], np.array([at[m] for m in r[1]], int)) for r in R]; F = F if a.first else B
        mats = vmdl_materials(open(a.vmdl, encoding='utf-8').read(), names, a.addon or addon_root(a.vmdl)) if a.vmdl else {}
        mats.update(tex_args(a.tex))
        G = Gate([mats.get(n) or Material() for n in names], F, a.unit)
        if a.sheet: os.makedirs(os.path.dirname(os.path.abspath(a.sheet)), exist_ok=True)
    except (OSError, ValueError) as e: print('lod_gate: %s' % e); return 2
    except IndexError: print('lod_gate: an SMD is cut off or has no triangles'); return 2
    kind = a.kind or ('foliage' if any(m.ref is not None for m in G.mats) else 'hard'); G.keep.append(B); v = None
    for n in names:
        if n not in mats: print('no texture for %s: drawn with the wave pattern' % n)
    for t in GRID if a.search else (a.threshold,):
        v = G.judge(B, A, t, kind)
        print('%s limits, threshold %g = %.0f u: %d -> %d triangles, %s' % (kind, t, G.distance(t), len(B[0]), len(A[0]), tell(v)))
        if v['ok']: break
    if a.sheet: G.sheet(a.sheet, B, A, t); print('->', a.sheet)
    return 0 if v['ok'] else 1


# ---------------------------------------------------------------- self test
def _ball(n=24, r=30., c=(0, 0, 0)):
    """a sphere with a long-lat UV: (X, fm)"""
    t, p = np.meshgrid(np.linspace(0, 2 * np.pi, 2 * n + 1), np.linspace(-np.pi / 2, np.pi / 2, n + 1))
    N = np.stack([np.cos(p) * np.cos(t), np.cos(p) * np.sin(t), np.sin(p)], 2)
    V = np.concatenate([N * r + c, N, np.stack([t / (2 * np.pi), p / np.pi + .5], 2)], 2)
    a, b, d, e = V[:-1, :-1], V[:-1, 1:], V[1:, 1:], V[1:, :-1]
    X = np.concatenate([np.stack([a, b, d], 2).reshape(-1, 3, 8), np.stack([a, d, e], 2).reshape(-1, 3, 8)])
    X = X[np.linalg.norm(cross(X[:, :, :3]), axis=1) > 1e-6]; return X, np.zeros(len(X), int)


def selftest():
    bad = []
    def check(name, ok, info=''):
        print('%-4s %s%s' % ('ok' if ok else 'FAIL', name, ' (%s)' % info if info else ''))
        if not ok: bad.append(name)
    A = _ball(); G = Gate([Material()], A)
    at = lambda f, col=slice(0, 3): (np.concatenate([A[0][:, :, :col.start], f(A[0][:, :, col]), A[0][:, :, col.stop:]], 2), A[1])
    J = lambda B, t=60, kind='hard': G.judge(A, B, t, kind)
    v = J((A[0].copy(), A[1])); check('an identical mesh scores 0', v['ok'] and v['score'] < 1e-6, tell(v))
    c = G.shot(A, 864., 20, 3)[1].sum(); want = np.pi * (30 * PX / 864) ** 2
    check('a 30 u ball at 864 u covers the pixels it should', abs(c / want - 1) < .01, '%.0f, expected %.0f' % (c, want))
    ds = (300., 3000.); r = [G.shot(A, d, 20, 3)[1].sum() * (d / PX) ** 2 / (np.pi * 900) for d in ds]
    check('its size falls with the distance', all(abs(x - 1) < .03 for x in r), '%.3f %.3f' % tuple(r))
    v = J(at(lambda p: p + (0, 0, 6.))); check('6 u up is visible at 864 u', not v['ok'], tell(v))
    v = J(at(lambda p: p * .8)); check('20 % smaller is visible', not v['ok'], tell(v)); s = v['surface'][0]
    check('the surface distance is the 6 u it is', abs(s - 6) < .3, '%.2f' % s)
    w = J(at(lambda p: p * .8), 60, 'foliage')
    check('and its cover is -36 %', abs(w['measures']['cover'] + 36) < 1.5, '%.1f' % w['measures']['cover'])
    r = [surface(*x)[1] for x in ((A[0][:, :, :3], A[0][:200, :, :3]), (A[0][:200, :, :3], A[0][:, :, :3]))]
    check('a part that only one of the two has counts either way', min(r) > 10, '%.1f %.1f' % tuple(r))
    B = at(lambda p: p * .8); v = G.judge(B, B, 60, 'foliage')
    check('a step like the one before it, but not like LOD0, fails', not v['ok'] and 'LOD0' in v['why'], tell(v))
    v = J(at(lambda u: u + (.06, 0), slice(6, 8))); check('a texture that slides is visible', not v['ok'], tell(v))
    v = J((A[0][:, ::-1], A[1])); check('turned-over faces are visible on a one-sided material', not v['ok'], tell(v))
    v = Gate([Material(two_sided=True)], A).judge(A, (A[0][:, ::-1], A[1]), 60, 'hard'); check('and not on a two-sided one', v['ok'], tell(v))
    v = J((A[0][:0], A[1][:0])); check('an empty mesh fails', not v['ok'], v['why']); B = A[0].copy(); B[0, 0, 0] = np.nan
    check('a mesh with a NaN fails', not J((B, A[1]))['ok'])
    C = _ball(12); near, far = J(C, 20), J(C, 240)
    check('a coarser ball: visible near, not far', not near['ok'] and far['ok'], '%.2f, %.2f' % (near['score'], far['score']))
    v = J((A[0].copy(), A[1]), 6); check('nearer than twice its size nothing is judged', not v['ok'] and 'NOT JUDGED' in tell(v), tell(v))
    import contextlib, io, tempfile
    with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
        p = os.path.join(d, 'ball.smd'); LD.write_smd(p, ['version 1', 'triangles'], ['m'], A[0][:, :, :3], A[0][:, :, 3:6], A[0][:, :, 6:], A[1]); s = open(p).read()
        open(os.path.join(d, 'cut.smd'), 'w').write(s[:len(s) // 2]); r = [main([p, x, '--threshold', t] + m) for x, t, m in
            ((p, '60', []), (p, '0', []), (p, 'nan', []), (os.path.join(d, 'cut.smd'), '60', []), (p, '60', ['--tex', 'm']), (os.path.join(d, 'none.smd'), '60', []))]
    check('exit codes: 0 for a pass, 2 for usage and broken files', r == [0, 2, 2, 2, 2, 2], str(r))
    # textures: a card half of whose texels pass, in every mip; the nearer of two cards wins
    a = np.zeros((64, 64, 4), 'u1'); a[..., 0] = 200; a[..., 3] = 255 * np.kron(np.random.default_rng(1).random((32, 32)) < .2, np.ones((2, 2)))
    m = textured(a, .5)
    q = lambda y, z=20.: np.array([[[-z, y, -z, 0, -1, 0, 0, 0], [z, y, -z, 0, -1, 0, 1, 0], [z, y, z, 0, -1, 0, 1, 1]], [[-z, y, -z, 0, -1, 0, 0, 0], [z, y, z, 0, -1, 0, 1, 1], [-z, y, z, 0, -1, 0, 0, 1]]], float)
    K = (q(0.), np.zeros(2, int)); H = Gate([m, textured(np.full((8, 8, 4), 255, 'u1'))], K)
    r = [H.shot(K, d, 90, 0)[1].sum() * (d / PX) ** 2 / 1600 for d in (200., 2500.)]
    check('an alpha-tested card with 20 % drawn keeps that near and far', all(.13 < x < .27 for x in r), '%.2f %.2f' % tuple(r))
    top = np.zeros((16, 16, 4), 'u1'); top[:4] = 255; c = Gate([textured(top, .5)] * 2, K).shot(K, 300., 90, 0)[1]; n = len(c) // 2
    check('the top of a texture is drawn at the top', c[:n].sum() > 100 and c[n:].sum() < .02 * c[:n].sum(), '%.0f above, %.0f below' % (c[:n].sum(), c[n:].sum()))
    flat = Gate([m, textured(np.dstack([np.full((8, 8), x, 'u1') for x in (0, 250, 0, 255)]))], K)
    W = (np.concatenate([q(4.), q(-4.)]), np.array([0, 0, 1, 1])); col = flat.shot(W, 300., 90, 0)[0].sum((0, 1))
    check('the nearer card hides the one behind', col[0] < .02 * col[1], '%.0f %.0f' % (col[0], col[1]))
    one = np.zeros((16, 16, 4), 'u1'); one[:4] = 255; u = np.array([[.5, .9], [.5, .1], [2.5, -.1]])
    check('v runs up, as in an SMD', textured(one, .5).seen(u).tolist() == [True, False, True])
    print('lod_gate selftest: %s' % ('%d FAILED' % len(bad) if bad else 'all passed')); return 1 if bad else 0


if __name__ == '__main__': sys.exit(main())
