"""Materials for the aircraft (tw_airkit): doped linen with rib tapes, tacks and sag, painted sheet panels with seams, screws and
perforations, varnished struts with bindings, laminated propellers, honeycomb radiator, instrument faces, cables, tyres. Everything is
computed per texel from noise and from the model's own seam, fastener and marking lists (Art); no image files.
Colours are sRGB 0..1. Metals, wood, leather and brass come from tw_gunmat. AI-generated for skink52, 23 Dec 2026.

Part parameters (Kit.use): rp rib pitch, ra rib axis (0 none, 1 ribs repeat along |y|, 2 along z), r0 phase, s1 s2 spar positions in x, st stringers across a
sheet (std stx: depth of the sag between them, see linen()), tone, soot, bare; dial (1-based index in Art.dials); wear, oil, mud, hand as in tw_gunmat.
Ventilation holes in any sheet material: perf=1, px pz centre and prx prz half axes of the ellipse they fill (x, z), psx psz pitch (0.95, 0.85), pr radius (0.25).
ra=1 with a face looking down also lets daylight through the cloth (GLOW), where nothing lies on the wing above it.
Lists of the plane files (Art): seam(), rivets(kind='rivet' | 'screw' | 'turn'), lace(), lace_ring(), mark(), stain(), splash(), soot(), smudge, holes, dials;
dirt() fills in what both aircraft share (hinge lines, hands, boots, mud, exhaust). Lettering: text(), with letters drawn in this file. Material names: see shaders().
"""
import numpy as np
from PIL import Image, ImageDraw
from scipy.spatial import cKDTree
import tw_gunkit as G
import tw_gunmat as M
from tw_gunmat import c_, mix, S, finish
from noise import fbm, ridged, smoothstep, hash01
try: from numba import njit, prange
except Exception: njit = None          # everything works without it, the occlusion only takes longer


GLOW, GLOW_COAT = 1.9, 1.7          # daylight through a doped wing seen from below (times reflected light): clear dope, and with the camouflage brushed over it
FAST = {'rivet': 0.165, 'screw': 0.21, 'turn': 0.45}          # fastener kinds of Art.rivets: radius of the head or washer


class Art:
    """what the generator tells the shaders: seams (polylines), dots (fasteners), laces (lacing lines), marks (painted graphics), smudges (soot, oil)"""
    def __init__(s): s.seams = []; s.dots = []; s.screws = []; s.turns = []; s.laces = []; s.marks = []; s.smudge = []; s.dials = []; s.holes = []; s.grime = []; s.drops = []

    @staticmethod
    def _fine(pts, step):
        p = np.asarray(pts, float); d = np.linalg.norm(np.diff(p, axis=0), axis=1)
        return np.vstack([p[i] + (p[i + 1] - p[i]) * np.linspace(0, 1, max(2, int(d[i] / step)))[:, None] for i in range(len(d))])

    def seam(s, pts, both=True, step=0.1):
        q = s._fine(pts, step); s.seams.append(q)
        if both: s.seams.append(q * [1, -1, 1])
        return q

    def rivets(s, pts, pitch, both=True, start=0.5, kind='rivet'):
        """fasteners every `pitch` u along a line. kind: 'rivet' round head; 'screw' slotted head; 'turn' turn-button: washer r 0.45 with a bar lying across the line"""
        p = np.asarray(pts, float); a = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]); t = np.arange(start * pitch, a[-1], pitch)
        q = np.column_stack([np.interp(t, a, p[:, i]) for i in range(3)])
        if kind != 'rivet': g = np.column_stack([np.interp(t + 0.05, a, p[:, i]) - np.interp(t - 0.05, a, p[:, i]) for i in range(3)]); q = np.column_stack([q, g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)])          # with the line's direction
        L = {'rivet': s.dots, 'screw': s.screws, 'turn': s.turns}[kind]; L.append(q)
        if both: L.append(q * ([1, -1, 1] * (q.shape[1] // 3)))

    def lace(s, pts, both=True):
        """a line where two edges of cloth are laced together: eyelets, zigzag cord, puckers. Drawn on every fabric and sheet material it runs over"""
        q = s._fine(pts, 0.1); s.laces.append(q)
        if both: s.laces.append(q * [1, -1, 1])

    def lace_ring(s, c, r, axis='y', both=True, n=120):
        """the same as a closed circle round c, e.g. a wheel cover"""
        a = np.linspace(0, 2 * np.pi, n + 1); u, v = {'x': (1, 2), 'y': (0, 2), 'z': (0, 1)}[axis]; p = np.tile(np.asarray(c, float), (n + 1, 1)); p[:, u] += r * np.cos(a); p[:, v] += r * np.sin(a); s.lace(p, both)

    def stain(s, pts, width, c, k, rough=0.0, n=None, lay=False):
        """dirt where use puts it. pts: a polyline with a band `width` u wide on each side of it, or one point with an oval of half axes width = (x, y, z). c: colour
        factor, or with lay=True the colour of what lies there (mud). k: strength; rough: change of roughness; n: only faces turned that way"""
        s.grime.append((np.atleast_2d(np.asarray(pts, float)), width, np.asarray(c, float), k, rough, n, lay))

    def splash(s, x, y, z, n, seed=1, r=(0.10, 0.30)):
        """n drops of mud on what faces the ground in the box x, y, z (pairs), denser towards the front and in the middle line of the box: half of them
        round, the others drawn out 2 to 3 times their width rearwards, all of different strength"""
        g = np.random.default_rng(seed); w = r[0] * (r[1] / r[0]) ** g.random(n) ** 2.2; long = np.where(g.random(n) < 0.5, g.uniform(0, 1, n), g.uniform(2, 3.5, n)); s.drops.append(np.column_stack([x[1] - (x[1] - x[0]) * g.random(n) ** 1.5, np.clip(g.normal((y[0] + y[1]) / 2, abs(y[1] - y[0]) / 5, n), min(y), max(y)), np.full(n, z[0]), np.full(n, z[1]), w, w * long, g.normal(0, 0.35, n), g.uniform(0.25, 0.55, n)]))

    def soot(s, p, d, side=1, k=1.0, c=(0.105, 0.095, 0.085), veil=None):
        """exhaust plume from the pipe's end p (port side; side=-1 mirrors it): a dense core 45 u long and a thin veil 130 u long that reaches the tail. d, veil: their directions"""
        m = np.array([1, side, 1.0]); s.smudge += [(np.multiply(p, m), np.multiply(d, m), 45, 2.4, 5.0, np.asarray(c, float), 0.85 * k), (np.multiply(p, m), np.multiply(veil or d, m), 130, 3.0, 13.0, np.asarray(c, float) * 1.15, 0.35 * k, 0.45)]

    def tree(s, k): L = getattr(s, k); return cKDTree(np.vstack(L)) if L else None

    def lines(s, k): L = getattr(s, k); return Lines(L) if L else None

    def mark(s, fn, mats=('linen',)): s.marks.append((fn, mats))


class Lines:
    """exact distance to finely sampled polylines: to the segments on both sides of the nearest sample, so a curved seam has no teeth"""
    def __init__(s, L):
        L = [np.asarray(q, float) for q in L if len(q) > 1]; s.q = np.vstack(L); d = np.vstack([np.vstack([np.diff(q, axis=0), np.zeros((1, 3))]) for q in L]); n = np.linalg.norm(d, axis=1)
        s.d = np.where((n < 0.6)[:, None], d, 0.0); n = np.where(n < 0.6, n, 0.0); s.n = n; s.b = np.vstack([np.zeros((1, 3)), s.d[:-1]])          # step to the next sample and from the one before; none over a gap (a seam cut by a door)
        s.a = np.cumsum(np.concatenate([[0], n[:-1]])); g = s.d + s.b; s.t = g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9); s.tree = cKDTree(s.q)

    def __call__(s, P, reach=1.2, frame=False):
        """distance (reach and more: 9). frame: also the length along the line, the unit direction of it and the vector from it to P"""
        P = np.asarray(P, float); r, i = s.tree.query(P, distance_upper_bound=reach, workers=-1); k = np.flatnonzero(np.isfinite(r)); i = i[k]; v = P[k] - s.q[i]; out = np.full(len(P), 9.0, np.float32); best = r[k].copy(); vb = v.copy(); al = s.a[i].copy()
        for d, sg in ((s.d[i], 1), (s.b[i], -1)):
            e = v if sg > 0 else v + d; L2 = (d * d).sum(1); t = np.clip((e * d).sum(1) / np.maximum(L2, 1e-12), 0, 1); w = e - d * t[:, None]; q = np.linalg.norm(w, axis=1); m = (q < best) & (L2 > 0); best[m] = q[m]; vb[m] = w[m]; al[m] = (s.a[i] + (t - (sg < 0)) * np.sqrt(L2))[m]
        out[k] = best
        if not frame: return out
        A = np.zeros(len(P), np.float32); T = np.zeros((len(P), 3)); W = np.zeros((len(P), 3)); A[k] = al; T[k] = s.t[i]; W[k] = vb; return out, A, T, W


class SheetMap:
    """which sheet of a body a texel belongs to: the seams drawn on an unrolled map (x, angle round the thrust line), its closed fields numbered.
    Fields run together where a seam has an open end, so a tone never changes without a seam. Only within R of the axis (not on a wing)"""
    def __init__(s, seams, zc=62.0, R=30.0, dx=0.25, na=1024):
        from scipy import ndimage
        s.zc, s.R, s.dx, s.na = zc, R, dx, na; q = np.vstack(seams) if seams else np.zeros((0, 3)); q = q[np.hypot(q[:, 1], q[:, 2] - zc) < R]; s.x0 = (q[:, 0].min() if len(q) else 0) - 4; s.nx = int(((q[:, 0].max() if len(q) else 1) - s.x0 + 4) / dx) + 2; w = np.zeros((s.nx, na), bool); w[s.ix(q)] = True
        w = np.concatenate([w[:, -8:], w, w[:, :8]], 1); w = (ndimage.binary_closing(w, np.ones((5, 5))) | ndimage.binary_dilation(w))[:, 8:-8]
        g = ndimage.label(~w)[0]; P = {int(k): k for k in range(1, g.max() + 1)}; f = lambda k: k if P[k] == k else f(P[k])          # join the two ends of the map
        for a, b in zip(g[:, 0], g[:, -1]):
            if a and b: P[f(int(a))] = f(int(b))
        g = np.array([0] + [f(k) for k in range(1, g.max() + 1)])[g]; i = ndimage.distance_transform_edt(g == 0, return_distances=False, return_indices=True) if (g > 0).any() else None; s.g = g if i is None else g[tuple(i)]

    def ix(s, P): return np.clip(((P[:, 0] - s.x0) / s.dx).astype(int), 0, s.nx - 1), ((np.arctan2(P[:, 1], P[:, 2] - s.zc) / (2 * np.pi) + 0.5) * s.na).astype(int) % s.na

    def tone(s, P): return np.where(np.hypot(P[:, 1], P[:, 2] - s.zc) < s.R, hash01(s.g[s.ix(P)], 71) * 2 - 1, 0.0).astype(np.float32)          # -1..1


def dirt(a, piv, off=(0, 0, 0), hands=(), boots=(), mud=(), exhaust=None):
    """the common dirt of both aircraft, called at the end of art_(). piv: the plane file's hinge lines PIV (a longer span than the surface does no harm), off: its shift against the
    drawing. hands: (point, half axes) where the aircraft is held, both sides; boots: the same for the way up into the cockpit, on faces that look up, one side only;
    mud: arguments of Art.splash; exhaust: (end of the port pipe, direction of the core, direction of the veil), starboard gets 0.8 of it"""
    for q in piv.values(): a.stain(np.asarray(q, float) - np.asarray(off, float), 1.2, (0.80, 0.77, 0.71), 0.30, 0.10)
    for p, w in hands: [a.stain(np.multiply(p, [1, m, 1]), w, (0.75, 0.70, 0.62), 0.75, 0.10) for m in ((1, -1) if p[1] else (1,))]
    for p, w in boots: a.stain(p, w, (0.315, 0.250, 0.175), 0.85, 0.18, n=(0, 0, 1), lay=True)
    for q in mud:          # the drops lie in a thin film of dried mud: weaker under the belly, which only gets what the wheels throw inwards
        b = np.sort(np.array(q[:3], float), 1); a.stain(b.mean(1), np.maximum(0.6 * (b[:, 1] - b[:, 0]), (0, 0, 6)), MUDDY, 0.15 if abs(b[1].sum()) < 1 else 0.22, 0.12, n=(0, 0, -1), lay=True); a.splash(*q)
    if exhaust: [a.soot(exhaust[0], exhaust[1], m, k, veil=exhaust[2]) for m, k in ((1, 1.0), (-1, 0.8))]


def lin2(c): return np.asarray(c, float) ** 2.2


BLUE = c_(0.140, 0.185, 0.335); RED = c_(0.475, 0.125, 0.105); WHITE = c_(0.660, 0.635, 0.560); BLACK = c_(0.070, 0.068, 0.066); MUDDY = c_(0.290, 0.240, 0.178)


# -- graphics: each returns (alpha, colour) for points P with normals N
def roundel(c, n, r, cols=(BLUE, WHITE, RED), rr=(1.0, 0.6, 0.2), depth=6.0):
    """three rings painted on whatever faces n round c"""
    c, n = np.asarray(c, float), np.asarray(n, float)
    def f(P, N):
        d = P - c; h = d @ n; q = np.linalg.norm(d - np.outer(h, n), axis=1); k = (N @ n > 0.35) & (np.abs(h) < depth); aa = 0.08
        col = np.zeros((len(P), 3), np.float32) + cols[0]
        for c2, f2 in zip(cols[1:], rr[1:]): col = mix(col, c2, smoothstep(r * f2 + aa, r * f2 - aa, q).astype(np.float32))
        return k * smoothstep(r + aa, r - aa, q), col
    return f


def flat(inside, color, n=None, depth=None):
    """one colour where inside(P) (0..1) holds"""
    return lambda P, N: (inside(P) * (1.0 if n is None else (N @ np.asarray(n, float) > 0.3)), np.zeros((len(P), 3), np.float32) + np.asarray(color, np.float32))


# -- lettering: every letter is drawn here stroke by stroke, so that all PCs paint the same ones. Unit: the height of a capital
def _l(*q): return [tuple(q[i:i + 2]) for i in range(0, len(q), 2)]
def _a(cx, cy, rx, ry, a0, a1): n = max(3, int(abs(a1 - a0) / 9) + 1); return [(cx + rx * np.cos(a), cy + ry * np.sin(a)) for a in np.radians(np.linspace(a0, a1, n))]


# brush: a sign-painter's round brush, 0.17 thick. Centre lines in the unit square, the letter's width beside them
_nine = _a(.5, .69, .5, .31, 0, 360), _a(.02, .69, .98, .69, 0, -80)
BRUSH = {'B': (.60, [_l(0, 0, 0, 1, .50, 1) + _a(.50, .77, .42, .23, 90, -90) + _l(0, .54), _l(.5, .54) + _a(.50, .27, .50, .27, 90, -90) + _l(0, 0)]), 'K': (.60, [_l(0, 0, 0, 1), _l(.96, 1, 0, .36), _l(.36, .60, 1, 0)]), 'A': (.64, [_l(0, 0, .5, 1, 1, 0), _l(.19, .33, .81, .33)]),
         '0': (.60, [_a(.5, .5, .5, .5, 0, 360)]), '1': (.17, [_l(.5, 0, .5, 1)]), '2': (.58, [_a(.5, .71, .48, .29, 168, -28) + _l(0, 0, 1, 0)]), '3': (.58, [_a(.48, .765, .46, .235, 160, -90), _a(.48, .265, .52, .265, 90, -162)]), '4': (.62, [_l(.76, 0, .76, 1, 0, .28, 1, .28)]),
         '5': (.58, [_l(.92, 1, .16, 1, .07, .55) + _a(.47, .325, .53, .325, 128, -158)]), '6': (.58, [[(1 - x, 1 - y) for x, y in q] for q in _nine]), '7': (.56, [_l(0, 1, 1, 1, .34, 0)]), '8': (.60, [_a(.5, .765, .43, .235, 0, 360), _a(.5, .265, .5, .265, 0, 360)]), '9': (.58, list(_nine))}
# block: narrow German block letters, 0.14 thick, square ends
_n9 = _a(.5, .74, .5, .26, 0, 180) + _a(.5, .64, .5, .22, 180, 360) + _l(1, .74), _l(1, .7, 1, .24) + _a(.5, .24, .5, .24, 0, -165)
BLOCK = {'F': (.42, [_l(0, 0, 0, 1, 1, 1), _l(0, .53, .84, .53)]), 'o': (.42, [_a(.5, .45, .5, .22, 0, 180) + _a(.5, .22, .5, .22, 180, 360) + _l(1, .45)]), 'k': (.42, [_l(0, 0, 0, 1), _l(.92, .67, .06, .27), _l(.34, .42, 1, 0)]), '.': (.14, [_l(.5, -.07, .5, .07)]), 'D': (.45, [_l(0, 0, 0, 1, .35, 1) + _a(.35, .70, .65, .30, 90, 0) + _a(.35, .30, .65, .30, 0, -90) + _l(0, 0)]),
         'R': (.45, [_l(0, 0, 0, 1, .45, 1) + _a(.45, .765, .55, .235, 90, -90) + _l(0, .53), _l(.48, .53, 1, 0)]), 'I': (.14, [_l(.5, 0, .5, 1)]), '/': (.42, [_l(0, -.06, 1, 1.06)]), '0': (.42, [_a(.5, .75, .5, .25, 0, 180) + _a(.5, .25, .5, .25, 180, 360) + _l(1, .75)]), '1': (.27, [_l(0, .76, 1, 1, 1, 0)]), '2': (.42, [_a(.5, .75, .5, .25, 170, -20) + _l(0, 0, 1, 0)]),
         '3': (.42, [_a(.46, .765, .48, .235, 165, -90), _a(.46, .265, .54, .265, 90, -165)]), '4': (.44, [_l(.74, 0, .74, 1, 0, .28, 1, .28)]), '5': (.42, [_l(.94, 1, .10, 1, .04, .56) + _a(.48, .31, .52, .31, 125, -165)]), '6': (.42, [[(1 - x, 1 - y) for x, y in q] for q in _n9]), '7': (.42, [_l(0, 1, 1, 1, .34, 0)]), '8': (.42, [_a(.5, .765, .46, .235, 0, 360), _a(.5, .265, .5, .265, 0, 360)]), '9': (.42, list(_n9))}
# stencil: heavy roman capitals cut in sheet zinc, as on the rudders of French-built machines: thick uprights, hairlines, flat serifs and the bridges (last list: x0, y0, x1, y1)
# that hold the plate together. True coordinates; a stroke is (points, thickness), None = a broad pen: thick where it runs upright
_T, _H = .21, .065
def _s(x, y, w=.34): return _l(x - w / 2, y, x + w / 2, y), _H
def _st(x): return [(_l(x, 0, x, 1), _T), _s(x, .0325), _s(x, .9675)]
STENCIL = {'S': (.60, [(_a(.31, .74, .20, .225, 15, 165), None), (_a(.31, .745, .20, .20, 160, 235) + _a(.29, .265, .22, .22, 48, -20), .19), (_a(.29, .26, .21, .225, -15, -165), None), (_l(.525, .70, .525, .985), _H), (_l(.065, .015, .065, .31), _H)], [(.27, .86, .37, 1.1), (.24, -.1, .34, .14)]),
           'P': (.62, _st(.18) + [(_a(.34, .735, .22, .232, 90, -90), None), (_l(.2, .9675, .35, .9675), _H), (_l(.2, .503, .35, .503), _H)], [(.315, .42, .405, 1.1)]), 'R': (.72, _st(.18) + [(_a(.34, .745, .21, .222, 90, -90), None), (_l(.2, .9675, .35, .9675), _H), (_l(.2, .523, .35, .523), _H), (_l(.42, .50, .60, .04), .19), _s(.63, .0325, .2)], [(.315, -.1, .405, 1.1)]),
           'D': (.70, _st(.18) + [(_a(.34, .5, .29, .467, 90, -90), None), (_l(.2, .9675, .35, .9675), _H), (_l(.2, .0325, .35, .0325), _H)], [(.315, -.1, .405, 1.1)]), 'A': (.70, [(_l(.10, .03, .33, .97), .07), (_l(.36, 1, .58, 0), _T), (_l(.18, .31, .5, .31), _H), _s(.11, .0325, .21), _s(.57, .0325)], [(.33, .24, .42, .38)]), 'H': (.80, _st(.18) + _st(.62) + [(_l(.2, .5, .6, .5), .08)], [(.35, .4, .45, .6)]), 'I': (.36, _st(.18), []),
           'N': (.76, [(_l(.14, 0, .14, 1), .075), (_l(.64, 0, .64, 1), .075), (_l(.17, .97, .62, .03), _T), _s(.12, .9675, .22), _s(.14, .0325, .24), _s(.63, .9675, .24)], [(.0, .46, .30, .56)]), 'O': (.72, [(_a(.36, .5, .245, .467, 0, 360), None)], [(.31, .8, .41, 1.1), (.31, -.1, .41, .2)]), 'U': (.74, [(_l(.18, 1, .18, .32) + _a(.39, .32, .21, .285, 180, 270), _T), (_a(.39, .32, .22, .287, 270, 360) + _l(.61, 1), .075), _s(.18, .9675), _s(.60, .9675, .22)], [(.36, -.1, .45, .3)]),
           'Z': (.62, [(_l(.06, .9675, .54, .9675), _H), (_l(.45, .97, .17, .03), _T), (_l(.08, .0325, .56, .0325), _H), (_l(.085, .72, .085, 1), _H), (_l(.535, 0, .535, .28), _H)], [(.0, .45, .62, .54)]), 'C': (.68, [(_a(.36, .5, .245, .467, 42, 318), None), (_l(.585, .66, .585, .985), _H), (_l(.585, .015, .585, .30), _H)], [(.31, .8, .41, 1.1), (.31, -.1, .41, .2)]),
           'V': (.72, [(_l(.14, 1, .37, 0), _T), (_l(.39, .03, .60, .97), .07), _s(.15, .9675), _s(.61, .9675, .22)], []), 'L': (.60, _st(.18) + [(_l(.2, .0325, .54, .0325), _H), (_l(.525, 0, .525, .3), _H)], [(.315, -.1, .405, .2)]), 'E': (.62, _st(.18) + [(_l(.2, .9675, .54, .9675), _H), (_l(.2, .5, .42, .5), _H), (_l(.2, .0325, .56, .0325), _H), (_l(.525, .72, .525, 1), _H), (_l(.545, 0, .545, .28), _H), (_l(.42, .38, .42, .62), _H)], [(.315, -.1, .405, 1.1)]),
           '0': (.60, [(_a(.30, .5, .20, .467, 0, 360), None)], [(.26, .8, .35, 1.1), (.26, -.1, .35, .2)]), '1': (.38, [(_l(.21, 0, .21, 1), _T), (_l(.03, .80, .14, .96), .075), _s(.21, .0325, .32)], []), '2': (.58, [(_a(.29, .72, .185, .247, 170, 0), None), (_a(.27, .72, .205, .30, 0, -48) + _l(.09, .12), .10), (_l(.05, .075, .53, .075), .15), (_a(.13, .76, .035, .035, 0, 360), .09)], [(.30, .15, .38, .40)]),
           '5': (.58, [(_l(.10, .925, .50, .925), .15), (_l(.12, .93, .12, .50), .065), (_a(.27, .32, .215, .285, 120, -140), None), (_a(.115, .19, .035, .035, 0, 360), .09)], [(.24, .5, .32, .7), (.22, -.1, .31, .14)]), '8': (.60, [(_a(.30, .755, .155, .212, 0, 360), None), (_a(.30, .27, .195, .237, 0, 360), None)], [(.26, .86, .35, 1.1), (.26, -.1, .35, .14)]), '.': (.24, [(_a(.12, .10, .03, .03, 0, 360), .13)], [])}
STYLES = {'brush': (BRUSH, .17, .10, True), 'block': (BLOCK, .14, .11, False), 'stencil': (STENCIL, 0, .05, False)}          # letters, stroke, space between letters, round ends


def glyph(style, ch, X, Y):
    """signed distance (inside below 0) of points X, Y to one letter whose left lower corner is at 0, 0"""
    G_, sw, _, rnd = STYLES[style]; w, st, cut = (*G_[ch], ())[:3]; sd = np.full(X.shape, 9.0, np.float32)
    for q in st:
        q, wd = q if sw == 0 else (q, sw); q = np.asarray(q, float)
        if sw: q = q * [max(w - sw, 1e-6), 1 - sw if rnd or style == 'block' else 1] + sw / 2
        q = q[np.r_[True, np.abs(np.diff(q, axis=0)).sum(1) > 1e-4]]; d = np.diff(q, axis=0); L = np.maximum(np.linalg.norm(d, axis=1), 1e-9); r = np.full(len(d), wd / 2) if wd else 0.03 + 0.075 * np.abs(d[:, 1] / L) ** 1.6; n = len(d); loop = np.allclose(q[0], q[-1])
        for i in range(n):
            x, y = X - q[i, 0], Y - q[i, 1]; t = (x * d[i, 0] + y * d[i, 1]) / L[i]; v = np.abs(y * d[i, 0] - x * d[i, 1]) / L[i]; a, b = np.maximum(-t, 0), np.maximum(t - L[i], 0)
            open_ = 0 if rnd or loop else (a > 0) * (i == 0) + (b > 0) * (i == n - 1); e = np.maximum(a, b); sd = np.minimum(sd, np.where(open_ > 0, np.maximum(e - (r[i] if sw else 0), v - r[i]), np.hypot(e, v) - r[i]))          # square ends (half a stroke beyond the last point, as a brush leaves them): only the joints inside a stroke are round
    for x0, y0, x1, y1 in cut: sd = np.maximum(sd, -np.maximum(np.abs(X - (x0 + x1) / 2) - (x1 - x0) / 2, np.abs(Y - (y0 + y1) / 2) - (y1 - y0) / 2))
    return sd


def style_of(t): return 'block' if any(c.islower() for c in t) else 'brush' if len(t) == 1 or (not set(t) & set(' .') and any(c.isdigit() for c in t)) else 'stencil'


def text(o, u, v, t, color, px=60, stroke=0.0, pad=0, depth=5.0, bold=True, outline=None, style=None, narrow=0.85):
    """lettering centred in the box o, u (reading direction), v (up), in true proportions (at most squeezed to `narrow` of its width, then smaller).
    style: 'stencil' (roman, French rudders), 'brush' (sign-painter's serial), 'block' (narrow German); left out, it follows from the text. stroke widens every
    line (a border laid under the letters), pad leaves room for it: both in 1.37 letter heights, as before"""
    o, u, v = (np.asarray(q, float) for q in (o, u, v)); W, H = np.linalg.norm(u), np.linalg.norm(v); n = np.cross(u, v); n /= np.linalg.norm(n); lack = lambda k: sorted(set(t) - set(STYLES[k][0]) - {' '}); style = min([style or style_of(t)] + list(STYLES), key=lambda k: len(lack(k)) > 0)          # the wanted style, else the first that has every letter
    if lack(style): raise ValueError('tw_airmat has no letter %s for %r in any style: add it to STENCIL, BRUSH or BLOCK' % (' '.join(lack(style)), t))
    G_, _, gap, _ = STYLES[style]
    wd = [0.38 if c == ' ' else G_[c][0] for c in t]; at = np.concatenate([[0], np.cumsum(np.array(wd) + gap)]); full = at[-1] - gap; m = 1.37 * pad; h = min(H / (1 + 2 * m), W / ((full + 2 * m) * narrow)); sx = min(1.0, W / ((full + 2 * m) * h)); aa = 0.11          # soft edge as wide as a texel at 4096
    R = min(px, 320.0 / h); nx, ny = int(W * R) + 2, int(H * R) + 2; A = np.full((ny, nx), 9.0, np.float32); x, y = ((np.arange(nx) + 0.5) / nx * W - W / 2) / (h * sx) + full / 2, ((np.arange(ny) + 0.5) / ny * H - H / 2) / h + 0.5
    for i, c in enumerate(t):
        if c == ' ': continue
        j = np.flatnonzero((x > at[i] - 0.3) & (x < at[i] + wd[i] + 0.3))
        if len(j):          # every letter was painted or stencilled by hand: a hundredth taller or lower, half a degree aslant
            k = hash01(np.array([i * 7 + ord(c)]), 91)[0] - 0.5, hash01(np.array([i * 13 + ord(c)]), 92)[0] - 0.5; X, Y = np.meshgrid(x[j] - at[i] - wd[i] / 2, y); X, Y = X + 0.021 * k[0] * (Y - 0.5), Y - 0.021 * k[0] * X; A[:, j] = np.minimum(A[:, j], glyph(style, c, X + wd[i] / 2, Y / (1 + 0.02 * k[1])))
    A = np.clip(0.5 - (A - 1.37 * stroke) * h / aa, 0, 1)
    def g(P, N):
        d = P - o; a, b = d @ u / (u @ u), d @ v / (v @ v); k = np.flatnonzero((N @ n > 0.35) & (np.abs(d @ n) < depth) & (a > 0) & (a < 1) & (b > 0) & (b < 1)); out = np.zeros(len(P), np.float32)
        if len(k):
            p, q = np.clip(a[k] * nx - 0.5, 0, nx - 1.001), np.clip(b[k] * ny - 0.5, 0, ny - 1.001); i, j = p.astype(int), q.astype(int); p, q = p - i, q - j; Q = P[k]
            out[k] = (A[j, i] * (1 - p) * (1 - q) + A[j, i + 1] * p * (1 - q) + A[j + 1, i] * (1 - p) * q + A[j + 1, i + 1] * p * q) * np.clip(0.95 + 0.14 * fbm(Q[:, 0] * 1.4, Q[:, 1] * 1.4, Q[:, 2] * 1.4, 3, seed=471), 0.88, 1)          # paint not equally thick everywhere
        return out, np.zeros((len(P), 3), np.float32) + np.asarray(color, np.float32)
    return g


def apply_marks(art, mat, ctx, s, col, rough, fade=1.0, flake=0.30, gloss=0.40):
    for fn, mats in art.marks:
        if mat not in mats: continue
        a, c = fn(ctx.P, ctx.N)
        if not a.any(): continue
        a = a * np.clip(0.965 + 0.10 * s.mid - flake * smoothstep(0.28, 0.5, s.f(1.1, 3, 402) + 0.25 * s.lo), 0, 1) * fade; col = mix(col, c * (1 + 0.10 * s.lo + 0.08 * s.mid + 0.05 * s.hi)[:, None], a.astype(np.float32)); rough = rough + (gloss + 0.08 * s.mid + 0.05 * s.lo - rough) * a
    return col, rough


def seams_dots(tr, ctx, w=0.085):
    """tr: (Lines of the seams, {kind: tree and directions}). Returns groove 0..1, fastener dome 0..1 (height), dark ring round it, soft shade beside the
    seams, and bare 0..1: washer and bar of the turn-buttons, slotted screws"""
    ts, td = tr; g = np.zeros(ctx.n, np.float32); d = g.copy(); ring = g.copy(); soft = g; bare = g.copy(); P, N = ctx.P, ctx.N
    if ts is not None: q = ts(P); g = smoothstep(w * 2.4, w * 0.3, q); soft = smoothstep(1.1, 0.1, q)          # edge wider than a texel at 4096: no steps on slanted lines
    for kind, (t, D) in td.items():
        r = FAST[kind]; q, i = t.query(P, distance_upper_bound=r * 2.2, workers=-1); k = np.flatnonzero(np.isfinite(q)); q = q[k].astype(np.float32); i = i[k]
        if not len(k): continue
        ring[k] = np.maximum(ring[k], smoothstep(r + (0.18 if kind != 'turn' else 0.25), r, q) * (q > r * 0.93))
        if kind == 'rivet': d[k] = np.maximum(d[k], np.sqrt(np.clip(1 - (q / r) ** 2, 0, 1))); continue
        v = P[k] - t.data[i]; T = D[i]; B = np.cross(N[k], T); B /= np.maximum(np.linalg.norm(B, axis=1, keepdims=True), 1e-9); a = (hash01(i, 5) - 0.5) * (6.28 if kind == 'screw' else 0.5); u, v = (v * T).sum(1), (v * B).sum(1); u, v = u * np.cos(a) + v * np.sin(a), v * np.cos(a) - u * np.sin(a); disc = smoothstep(r + 0.03, r - 0.05, q)          # T along the line, B across it
        if kind == 'screw': sl = disc * smoothstep(0.07, 0.03, np.abs(u)); d[k] = np.maximum(d[k], disc * 0.55 - 0.5 * sl); bare[k] = np.maximum(bare[k], disc * 0.45); ring[k] = np.maximum(ring[k], sl); continue
        bar = smoothstep(0.15, 0.08, np.abs(u)) * smoothstep(0.62, 0.54, np.abs(v)); d[k] = np.maximum(d[k], 0.35 * disc + 0.95 * bar); sh = smoothstep(0.27, 0.13, np.abs(u)) * smoothstep(0.70, 0.58, np.abs(v)) * (1 - bar); ring[k] = np.maximum(ring[k] * (1 - bar), 0.8 * sh); bare[k] = np.maximum(bare[k], np.maximum(0.55 * disc, 0.8 * bar))
    return g, d, ring, soft, bare


def fasteners(art): return {k: (cKDTree(np.vstack(L)[:, :3]), np.vstack(L)[:, 3:]) for k, L in (('rivet', art.dots), ('screw', art.screws), ('turn', art.turns)) if L}


def laced(ln, ctx, col, rough, h, cord=c_(0.50, 0.44, 0.32), pitch=1.3):
    """two cloth edges drawn together along Art.laces: a row of eyelets on each side of the gap, 1.3 u apart, a zigzag cord through them, 0.5 u wide, and
    puckers pulled 1.5 u into the cloth"""
    if ln is None: return col, rough, h
    q, a, T, W = ln(ctx.P, 1.7, True); k = np.flatnonzero(q < 1.7)
    if not len(k): return col, rough, h
    b = (W[k] * np.cross(ctx.N[k], T[k])).sum(1); ab = np.abs(b); u = a[k] / pitch; z = (np.abs((u % 1) - 0.5) * 4 - 1) * 0.27; sl = 4 * 0.27 / pitch; co = smoothstep(0.12, 0.05, np.abs(b - z) / np.sqrt(1 + sl * sl)) * (ab < 0.36)          # the cord crosses the gap once per half pitch
    e = np.minimum(np.hypot((u - np.round(u)) * pitch, b - 0.27), np.hypot((u - np.floor(u) - 0.5) * pitch, b + 0.27)); ey = smoothstep(0.20, 0.13, e); ho = smoothstep(0.11, 0.05, e); gap = smoothstep(0.11, 0.04, ab); fold = smoothstep(0.62, 0.50, ab)
    pu = np.cos(2 * np.pi * (u + np.where(b < 0, 0.5, 0.0))) * smoothstep(1.5, 0.3, ab) * smoothstep(0.1, 0.3, ab); c = col[k]; c = c * (1 + 0.10 * pu - 0.16 * smoothstep(1.5, 0.5, ab))[:, None]; c = mix(c, c * 0.72, smoothstep(0.14, 0.03, np.abs(ab - 0.56)))
    c = mix(c, c_(0.05, 0.045, 0.04), gap * 0.9); c = mix(c, c_(0.40, 0.33, 0.21), ey * 0.75); c = mix(c, c_(0.04, 0.035, 0.03), ho); c = mix(c, cord * 0.40, smoothstep(0.20, 0.10, np.abs(b - z)) * (ab < 0.40) * (1 - co) * 0.6); c = mix(c, cord, co * 0.95)
    col = col.copy(); rough = np.array(rough, np.float32); h = np.array(h, np.float32); col[k] = c; rough[k] += (0.75 - rough[k]) * co; h[k] += 0.020 * pu + 0.015 * fold - 0.05 * gap - 0.03 * ho + 0.05 * co; return col, rough, h


def smudges(art, P, s):
    """exhaust soot and oil: list of (point, direction, length, width at both ends, colour, strength[, how it fades: 0.8, lower = later]) plumes laid along the slipstream,
    one over the other. Returns strength, colour and how glossy the dirt is: 1 oil (brown), 0 soot (grey)"""
    a0, c0, g0 = np.zeros(len(P), np.float32), np.zeros((len(P), 3), np.float32), np.zeros(len(P), np.float32); n = None
    for p, d, L, w0, w1, c, k, *f in art.smudge:
        q = P - np.asarray(p, float); d = np.asarray(d, float); d = d / np.linalg.norm(d); t = q @ d; i = np.flatnonzero((t > -0.02 * L) & (t < L)); q, t = q[i], t[i]; r = np.linalg.norm(q - np.outer(t, d), axis=1); u = np.clip(t / L, 0, 1); w = w0 + (w1 - w0) * u; m = r < 1.7 * w; i, r, u, w = i[m], r[m], u[m], w[m]
        if not len(i): continue
        if n is None: n = 1.1 * fbm(P[:, 0] * 0.02, P[:, 1] * 0.15, P[:, 2] * 0.15, 4, seed=411) + 0.12 * s.mid          # ragged, but long and soft: no bars
        a = np.clip(k * smoothstep(1.15, 0.1, r / w + n[i]) * smoothstep(-0.02, 0.05, u) * (1 - u) ** (f[0] if f else 0.8), 0, 1).astype(np.float32); b = a0[i]; o = a + b * (1 - a); v = (a / np.maximum(o, 1e-6)).astype(np.float32); c = np.asarray(c, np.float32)
        c0[i] = mix(c0[i], c, v); g0[i] += (float(c[0] - c[2] > 0.04) - g0[i]) * v; a0[i] = o
    return a0, c0, g0


def soil(art, ctx, s, col, rough, h):
    """the dirt of Art.grime (hinge lines, hands, boots) and Art.drops (mud thrown up by the wheels)"""
    P, N = ctx.P, ctx.N; n = sm = None
    for p, w, c, k, ro, nr, lay in art.grime:
        lo, hi = p.min(0) - np.max(w) * 1.6 - 3, p.max(0) + np.max(w) * 1.6 + 3; i = np.flatnonzero(((P > lo) & (P < hi)).all(1)); i = i[N[i] @ np.asarray(nr, float) > 0.3] if nr is not None else i
        if not len(i): continue
        if n is None: n = np.stack([fbm(s.x * 0.10, s.y * 0.9, s.z * 0.9, 3, seed=481), fbm(s.x * 0.45, s.y * 0.45, s.z * 0.45, 3, seed=482), s.hi], 1)          # smears along the airflow, blotches, grain
        q = P[i]
        if len(p) > 1:
            if sm is None: sm = fbm(s.x * 0.10, s.y * 0.3, s.z * 0.9, 3, seed=481)          # wide smears along a hinge line: narrow ones read as teeth
            # distance measured in the surface: a hinge line lies in the middle of the wing's thickness
            e, _, _, W = Lines([Art._fine(p, 0.25)])(q, w * 1.6 + 3, True); W = W - N[i] * (W * N[i]).sum(1)[:, None]; a = np.where(e < 9, smoothstep(1.1, 0.05, np.linalg.norm(W, axis=1) / w + 0.9 * sm[i] + 0.35 * n[i, 1]), 0)
        else: a = smoothstep(1.05, 0.25, np.sqrt((((q - p[0]) / np.asarray(w, float)) ** 2).sum(1)) + 1.1 * n[i, 1] + 0.3 * n[i, 0] + 0.25 * n[i, 2]) * (0.75 + 0.5 * smoothstep(-0.3, 0.3, n[i, 2]))
        if lay: a = smoothstep(1.15, 0.15, np.sqrt((((q - p[0]) / np.asarray(w, float)) ** 2).sum(1)) + 0.7 * n[i, 1] + 0.5 * n[i, 0]) * np.clip(0.60 + 0.9 * n[i, 1] + 0.9 * n[i, 0] + 0.35 * n[i, 2], 0.08, 1)          # trodden in: a thin film with scuffs along the way in
        a = np.clip(k * a, 0, 1).astype(np.float32); c = c.astype(np.float32); col[i] = mix(col[i], np.tile(c * 1.0, (len(i), 1)) * (1 + 0.25 * n[i, 1:2]) if lay else col[i] * c, a); rough[i] += ro * a
    for D in art.drops:
        i = np.flatnonzero((N[:, 2] < -0.25) & (P[:, 0] > D[:, 0].min() - 3) & (P[:, 0] < D[:, 0].max() + 1) & (P[:, 1] > D[:, 1].min() - 1) & (P[:, 1] < D[:, 1].max() + 1) & (P[:, 2] > D[0, 2]) & (P[:, 2] < D[0, 3]))
        if not len(i): continue
        t = np.linspace(0, 1, 9); X = np.concatenate([np.stack([D[:, 0] - u * D[:, 5], D[:, 1] + u * D[:, 5] * D[:, 6]], 1) for u in t]); r = np.concatenate([D[:, 4] * (0.9 - 0.35 * u) for u in t]); f = np.append(np.tile(D[:, 7], len(t)), 0); d, j = cKDTree(X).query(P[i, :2], k=4, distance_upper_bound=1.0, workers=-1); a = np.where(np.isfinite(d), smoothstep(0.20, -0.12, d - np.append(r, 0)[j]) * f[j], 0).max(1).astype(np.float32)
        col[i] = mix(col[i], MUDDY, a); rough[i] += (0.80 - rough[i]) * a; h[i] += 0.02 * a
    return col, rough, h


def streaks(dark, mid, light, below, slant=0.35, side=0.15, body=None):
    """Fokker's factory camouflage of autumn 1917: olive-brown brushed over clear-doped cloth with a wide brush, pale blue below. The strokes are laid one by one: lanes
    3.4 to 6 u wide (brushes of 85 to 150 mm), in each two overlapping runs of strokes 26 to 48 u long that start full and run dry. A thin wash, a dark coat, a lighter one
    and some dark again; where they miss, the cloth shows. Judged against the period photograph of a Dr.I from behind: broad, cloudy, slanted, never mirrored.
    slant: how far a stroke leans off the chord (wings, tail) or the body's length (deck), 0.35 = 19 degrees, the same way on both sides of the aircraft; side: lean of
    the upright strokes on the fuselage sides. body: function P -> (above, arc) for the fuselage (ra not 1): how far a point lies above the longeron, where the strokes
    along the deck meet the upright ones, and its distance from the middle line measured round the section. Left out, the normal decides. The colour function f(ctx, s) also sets s.coat = (height, roughness) for the material that wears it"""
    def layer(a, b, W, sd, cover, dens):
        """one coat: a across the strokes, b along them (u). Returns paint 0..1 and the tone of the topmost stroke"""
        a = a + 0.45 * fbm(b * 0.05, a * 0.04, sd, 2, seed=461) * 2; n = np.floor(a / W).astype(np.int64); A = np.zeros(len(a), np.float32); tn = A.copy(); br = fbm(a * 1.7, b * 0.05, sd, 2, seed=462)          # bristle lines, none finer than three texels
        for k, half in ((k, m) for m in (0.0, 0.5) for k in (-1, 0, 1)):          # two runs of strokes in every lane, half a stroke apart: one's end lies under the next, so no joint shows
            i = n + k + 1000; h = lambda q: hash01(i * 7919 + (sd * 104729).astype(np.int64), q); L = 26 + 22 * h(1); t = b + L * (9 * h(2) + half); j = np.floor(t / L).astype(np.int64); t = t - j * L; j = 2 * j + int(2 * half); h2 = lambda q: hash01(i * 7919 + j * 15485863 + (sd * 104729).astype(np.int64), q)
            c = (i - 1000 + 0.5 + 0.35 * (h2(3) - 0.5)) * W + np.tan(np.radians(8 * (h2(4) - 0.5))) * (t - L / 2); w = 0.5 * W * (0.75 + 0.55 * h2(5)); dry = t / L
            e = smoothstep(0.6, -0.6, np.abs(a - c) - w + 1.3 * br) * smoothstep(0, 7, t) * smoothstep(0, 0.45 * L, L - t + 8 * br * np.clip((L - t) / 6, 0, 1)); p = e * (h2(6) < cover) * dens * np.clip(1 - 0.20 * dry + (0.45 + 0.75 * dry) * br, 0, 1)
            tn = np.where(p > 0, tn + (0.08 * (2 * h2(7) - 1) + 0.12 * (dry - 0.5) - tn) * p, tn); A = A + p - A * p
        return A.astype(np.float32), tn.astype(np.float32)
    def coat3(s, a, b, sd):
        c = np.tile(light, (s.n, 1)) * (1 + 0.05 * s.lo)[:, None]; cl = 2.1 * fbm(a * 0.065, b * 0.016, sd, 3, seed=463)          # the painter's arm: denser and thinner patches
        ws = fbm(a * 0.9, b * 0.035, sd, 3, seed=464); acc = np.clip(0.28 + 0.75 * ws, 0, 0.7); c = mix(c, mid, acc)          # a thin first wash: hardly any cloth is quite bare
        for q, (col, W, cover, dens) in enumerate(((dark, 4.4, 0.52, 0.62), (mid, 6.0, 0.45, 0.50), (dark, 3.4, 0.22, 0.50))):
            p, tn = layer(a, b, W, sd + 31.0 * q, cover, dens); p = np.clip(p * (1 + (cl if q != 1 else -0.4 * cl)), 0, 1); c = mix(c, col * (1 + tn)[:, None], p) * (1 - 0.10 * p * acc)[:, None]; acc = acc + p - acc * p
        return c, acc
    def f(ctx, s):
        N = ctx.N; q = s.p('ra') == 1; ctl = np.array([{'ail_l': 1, 'ail_r': 2, 'elev': 3}.get(k.get('ctl'), 0) for k in ctx.parts])[ctx.part]; sd = np.where(q, np.where(s.x > 10, np.digitize(s.z, [30, 60, 95]) + 2, 1), 0) * 5.0 + 1 + ctl * 40.0          # body, tail, axle fairing, the wings and every rudder surface were painted one by one
        w = smoothstep(0.52, 0.64, np.abs(N[:, 1]) + 0.10 * s.mid); arc = s.y; c = np.zeros((s.n, 3), np.float32); acc = np.zeros(s.n, np.float32)
        if body is not None and not q.all(): i = np.flatnonzero(~q); u, v = body(ctx.P[i]); arc = s.y.copy(); arc[i] = v; w[i] = 1 - smoothstep(-0.12, 0.12, u)
        for k, a, b, q in ((w < 1, arc + slant * s.x, s.x, sd), (w > 0, s.x + side * s.z + 200 * (s.y < 0), s.z, np.full(s.n, 77.0))):
            k = np.flatnonzero(k)
            if len(k): r = Sub(s, k); u = (w if q is not sd else 1 - w)[k]; v, g = coat3(r, a[k], b[k], q[k].astype(np.float32)); c[k] += v * u[:, None]; acc[k] += g * u
        lo = smoothstep(-0.34, -0.37, N[:, 2] + 0.05 * s.lo + 0.03 * s.mid - 0.05 * (acc - 0.6)); s.coat = (0.006 * acc * (1 - lo), np.where(lo > 0.5, 0.45 + 0.14 * smoothstep(-0.25, 0.3, fbm(s.x * 0.06, s.y * 0.06, s.z * 0.06, 4, seed=406)), 0.66 - 0.20 * acc)); return mix(c, below * (1 + 0.05 * s.lo[:, None]), lo)
    return f


class Sub:
    """some texels of S: only the fields streaks() reads"""
    def __init__(s, o, k): s.n = len(k); s.lo = o.lo[k]


def cross(o, u, v, R, edge=1.9, ink=None, white=None, depth=5.0, waist=0.135, flare=0.33, power=2.1):
    """iron cross with curved arms (half length R along u and v, unit vectors) and its white border. Half width of an arm at p from the middle: (waist + flare * (p/R)**power) * R"""
    o, u, v = (np.asarray(q, float) for q in (o, u, v)); n = np.cross(u, v)
    def f(P, N):
        d = P - o; a, b = np.abs(d @ u), np.abs(d @ v); k = (N @ n > 0.35) & (np.abs(d @ n) < depth); m = lambda e: np.maximum(*[smoothstep(0.08, -0.08, np.maximum(p - R - e, q - (waist + flare * np.clip(p / R, 0, 1.2) ** power) * R - e)) for p, q in ((a, b), (b, a))]); i = m(0.0)
        return k * m(edge), mix(np.zeros((len(P), 3), np.float32) + (WHITE if white is None else white), BLACK if ink is None else ink, i.astype(np.float32))
    return f


def _occ(P, N, D, U, W, Z, size, sc, bias, out):
    """share of the sky in front of every texel: per direction the depth map is compared at the 2 x 2 texels round the point and the four answers are blended"""
    B = 2048
    for b in prange((len(P) + B - 1) // B):
        i0, i1 = b * B, min(len(P), (b + 1) * B); a = np.zeros(i1 - i0, np.float32); t = np.zeros(i1 - i0, np.float32)
        for k in range(len(D)):
            for i in range(i0, i1):
                w = N[i, 0] * D[k, 0] + N[i, 1] * D[k, 1] + N[i, 2] * D[k, 2]
                if w <= 0: continue
                x = (P[i, 0] * U[k, 0] + P[i, 1] * U[k, 1] + P[i, 2] * U[k, 2] + 0.5) * size - 0.5; y = (P[i, 0] * W[k, 0] + P[i, 1] * W[k, 1] + P[i, 2] * W[k, 2] + 0.5) * size - 0.5; z = (P[i, 0] * D[k, 0] + P[i, 1] * D[k, 1] + P[i, 2] * D[k, 2] + bias) * sc
                x = min(max(x, 0.0), size - 1.001); y = min(max(y, 0.0), size - 1.001); xi, yi = int(x), int(y); fx, fy = x - xi, y - yi; t[i - i0] += w
                a[i - i0] += w * ((1 - fy) * ((1 - fx) * (z >= Z[k, yi, xi]) + fx * (z >= Z[k, yi, xi + 1])) + fy * ((1 - fx) * (z >= Z[k, yi + 1, xi]) + fx * (z >= Z[k, yi + 1, xi + 1])))
        for i in range(i0, i1): out[i] = a[i - i0] / max(t[i - i0], 1e-3)


if njit: _occ = njit(parallel=True, cache=True, fastmath=True)(_occ)
SC = 64000.0          # depth maps are kept as 16-bit steps of the model's diagonal: 0.006 u


class Occlusion:
    """ambient occlusion from depth maps in many directions: exact for thin wings and open cockpits, where the voxel grid of bake.py gives stripes"""
    def __init__(s, m, n=200, size=1024):
        i = np.arange(n) + 0.5; z = 1 - 2 * i / n; a = np.pi * (1 + 5 ** 0.5) * i; r = np.sqrt(1 - z * z); s.D = np.column_stack([r * np.cos(a), r * np.sin(a), z]); lo, hi = m.bounds(); s.c = (lo + hi) / 2; s.e = np.linalg.norm(hi - lo) * 1.02; s.n = size
        s.B = [np.stack([u, np.cross(d, u)], 1) for d in s.D for u in [np.cross(d, [0, 0, 1.0] if abs(d[2]) < 0.9 else [1.0, 0, 0])] for u in [u / np.linalg.norm(u)]]; tri = m.V[m.F] - s.c
        try: from tw_gunview import raster
        except Exception: raster = None
        pack = lambda z: np.clip(z / s.e * SC, -32767, 32767).astype(np.int16)
        def one(k):
            q = np.concatenate([(tri @ s.B[k]) / s.e * size + size / 2, (tri @ s.D[k])[..., None] + 1e4], -1)
            if raster is not None: z = np.zeros((size, size)); raster(q, size, size, np.zeros((size, size), np.int64), z, np.zeros((size, size, 3))); return pack(z - 1e4)
            z = np.full(size * size, -1e4, np.float32); L = np.linalg.norm(q[:, 1, :2] - q[:, 0, :2], axis=1) + np.linalg.norm(q[:, 2, :2] - q[:, 0, :2], axis=1); g = np.clip(np.ceil(L / 1.4).astype(int), 1, 400)          # no numba: points thrown on every triangle
            for h in np.unique(g):
                w = np.arange(h + 1) / h; a_, b_ = np.meshgrid(w, w); o = a_ + b_ <= 1.0001; a_, b_ = a_[o], b_[o]; t = q[g == h]
                for t in np.array_split(t, max(1, len(t) * len(a_) // 4000000)): p = (t[:, None, 0] + (t[:, None, 1] - t[:, None, 0]) * a_[None, :, None] + (t[:, None, 2] - t[:, None, 0]) * b_[None, :, None]).reshape(-1, 3); np.maximum.at(z, np.clip(p[:, 1].astype(int), 0, size - 1) * size + np.clip(p[:, 0].astype(int), 0, size - 1), (p[:, 2] - 1e4).astype(np.float32))
            return pack(z.reshape(size, size))
        from multiprocessing.pool import ThreadPool
        with ThreadPool(4) as p: s.Z = np.stack(p.map(one, range(n), 1))

    def __call__(s, P, N, off=0.30, bias=0.40):
        Q = ((P + N * off - s.c) / s.e).astype(np.float32); N = np.asarray(N, np.float32); D, U, W = s.D.astype(np.float32), np.float32([b[:, 0] for b in s.B]), np.float32([b[:, 1] for b in s.B]); out = np.zeros(len(P), np.float32); f = s.n; b = np.float32(bias / s.e)
        if njit: _occ(Q, N, D, U, W, s.Z, f, SC, b, out); return np.clip(out, 0, 1)
        def part(ks, q, n):
            a, t = np.zeros(len(q), np.float32), np.zeros(len(q), np.float32)
            for k in ks:
                w = n @ D[k]; i = np.flatnonzero(w > 0); w = w[i]; p = q[i]; x, y = np.clip((p @ U[k] + 0.5) * f - 0.5, 0, f - 1.001), np.clip((p @ W[k] + 0.5) * f - 0.5, 0, f - 1.001); z = (p @ D[k] + b) * SC; xi, yi = x.astype(np.int32), y.astype(np.int32); fx, fy = x - xi, y - yi; Z = s.Z[k]; t[i] += w
                a[i] += w * ((1 - fy) * ((1 - fx) * (z >= Z[yi, xi]) + fx * (z >= Z[yi, xi + 1])) + fy * ((1 - fx) * (z >= Z[yi + 1, xi]) + fx * (z >= Z[yi + 1, xi + 1])))
            return a, t
        from multiprocessing.pool import ThreadPool
        for c in range(0, len(P), 500000):          # in blocks: a 4096 atlas has twelve million texels
            v = slice(c, c + 500000)
            with ThreadPool(4) as p: R = p.map(lambda h: part(range(h, len(D), 4), Q[v], N[v]), range(4), 1)
            out[v] = sum(r[0] for r in R) / np.maximum(sum(r[1] for r in R), 1e-3)
        return np.clip(out, 0, 1)


def linen(art, tr, base, tape=1.07, name='linen', coat=None, top=None):
    """doped linen on ribs and stringers: tight between them, taped and tacked over them, dirt held by the tape edges. top: another colour on the upper side of
    wings and tail (ra=1), round the leading edge and ending just under it. Part parameters std, stx: depth of the sag between stringers (0.34 u) and the x where
    it has died out, 12 u behind which it is full"""
    sd, lc = art.lines('seams'), art.lines('laces')
    def sh(ctx):
        s = S(ctx, tr); ax = s.p('ra').astype(int); rp = s.p('rp', 6.0); q = np.where(ax == 1, np.abs(s.y), np.where(ax == 2, s.z, s.x)); u = (q - s.p('r0')) / rp; f = np.abs(u - np.round(u)) * rp; on = (ax > 0).astype(np.float32)          # distance to the nearest rib
        st = s.p('st'); w = s.wh(); v = ctx.S[:, 0] / w[:, 0] * np.maximum(st, 1); fs = np.abs(v - np.round(v)) * w[:, 0] / np.maximum(st, 1); so = (st > 0).astype(np.float32)
        tk_ = 0.0 if name == 'linen2' else 1.0          # between stringers the cloth lies in flats with an edge over each
        # between ribs it hangs through by a share of their distance: 3 % on top of a wing, 1 % below, 1.8 % on the small tail surfaces; none along the leading edge, less over the spars
        wing = np.array([q.get('ra', 0) == 1 and ('s1' in q or str(q.get('ctl', '')).startswith('ail')) for q in ctx.parts])[ctx.part]; low = (ax == 1) * smoothstep(0.2, 0.45, -ctx.N[:, 2]); t = (np.sqrt(f * f + 0.12) - 0.346) / rp
        sp = np.maximum.reduce([(s.p(q, -999.0) > -900) * smoothstep(3.0, 0.5, np.abs(s.x - s.p(q, -999.0))) for q in ('s1', 's2')]); lead = smoothstep(0.1, 1.0, ctx.front) if hasattr(ctx, 'front') else 1.0
        fl = np.abs(v - np.floor(v)); h = -np.where(wing, 0.030, 0.018) * (1 - 0.667 * low) * rp * 4 * t * (1 - t) * on * lead * (1 - 0.35 * sp) - s.p('std', 0.34) * smoothstep(0, 12, s.p('stx', 999.0) - s.x) * so * 4 * fl * (1 - fl); tp = on * smoothstep(0.62, 0.52, f); te = on * smoothstep(0.09, 0.0, np.abs(f - 0.58)); h = h + 0.03 * on * smoothstep(0.70, 0.44, f)
        along = np.where(ax == 1, s.x, np.where(ax == 2, s.x, s.z)); pt = np.where((ax == 1) & (np.abs(s.y) > 40), 3.6, 2.4); tk = np.abs((along / pt + hash01(np.round(u).astype(int) + 500 * (s.y < 0), 7)) % 1 - 0.5) * pt; tack = on * tk_ * smoothstep(0.10, 0.03, tk) * smoothstep(0.29, 0.21, f); h = h + 0.010 * tack          # rib stitching under the tape: closer in the slipstream, every rib sewn from its own start
        h = h + 0.006 * s.mid          # no weave: at 8.7 texels per u it would be under two texels
        ton = s.p('tone'); col = base * (1 + ton)[:, None] * (1 + 0.07 * s.lo + 0.055 * s.mid + 0.03 * s.hi)[:, None]; big = s.f(0.045, 4, 401); up = 0.0 if top is None else (ax == 1) * smoothstep(-0.30, -0.15, ctx.N[:, 2]); col = col if top is None else col * (1 + up[:, None] * (top / base - 1)) * (1 - 0.14 * up * on * smoothstep(0.26, 0.09, f))[:, None]; lit_ = (ax == 1) * smoothstep(0.3, 0.8, -ctx.N[:, 2])          # how far a texel is the underside of a cloth-covered surface
        if coat is not None: col = coat(ctx, s) * (1 + ton)[:, None] * (1 + 0.05 * s.mid + 0.03 * s.hi)[:, None]          # brushed camouflage in place of clear dope
        col = mix(col, col * c_(0.86, 0.80, 0.70), smoothstep(-0.15, 0.55, big + 0.3 * s.lo) * 0.25 * (1 - lit_ * (coat is not None)))          # dope yellows unevenly
        col = mix(col, col * tape, tp * 0.8 * (1 - up)); rib = on * smoothstep(0.9, 0.2, f); pt = smoothstep(-0.25, 0.35, s.f(0.075, 3, 407)); col = mix(col, col * c_(0.90, 0.87, 0.82), np.clip((rib * 0.35 + te * 0.60) * (0.45 + 1.1 * pt), 0, 1)); col = col * (1 - 0.08 * tack)[:, None]
        col = mix(col, col * c_(0.92, 0.89, 0.84), so * smoothstep(0.55, 0.05, fs) * 0.8)
        for k_, wd in (('s1', 1.5), ('s2', 1.3)):          # spars show through as a darker band
            p0 = s.p(k_, -999.0); col = mix(col, col * c_(0.88, 0.84, 0.77), (p0 > -900) * smoothstep(wd + 0.7, wd - 0.5, np.abs(s.x - p0)) * 0.40)
        rough = 0.41 + 0.17 * smoothstep(-0.25, 0.3, s.f(0.06, 4, 406)) + 0.08 * s.mid - 0.06 * tp + 0.14 * (name == 'cover')          # dope shines, unevenly
        if coat is not None: h = h + s.coat[0]; rough = s.coat[1] + 0.10 * s.mid + 0.08 * s.lo
        col, rough = apply_marks(art, name, ctx, s, col, rough, 0.96, 0.07, 0.38 if coat is None else 0.42)
        # daylight through the wing: after the marks, or white borders would stay brown. Ribs and spars stop most of it; no light where something lies on top
        sp = np.maximum.reduce([(s.p(q, -999.0) > -900) * smoothstep(1.7, 0.9, np.abs(s.x - s.p(q, -999.0))) for q in ('s1', 's2')]); gain = 1 + ((GLOW if coat is None else GLOW_COAT) - 1) * (1 - 0.6 * on * smoothstep(0.75, 0.40, f)) * (1 - 0.8 * sp) * getattr(ctx, 'sky', 1.0); col = np.minimum(col * (1 + lit_ * (gain - 1))[:, None] ** (1 / 2.2), np.maximum(col, 0.80))
        if sd is not None: g = smoothstep(0.7, 0.05, sd(ctx.P)); col = mix(col, col * 0.80, g * 0.55); h = h + 0.012 * smoothstep(0.2, 0.6, g)
        # dirt sits inside the edges, 1 to 3 u wide, and is wiped rearwards; crazed dope in small groups near them, cracks of 2 to 5 u
        ed = np.minimum(tr[0].query(ctx.P, distance_upper_bound=9, workers=-1)[0], 9).astype(np.float32) if tr[0] else np.full(s.n, 9, np.float32); w_ = np.maximum(2.1 + 1.6 * s.lo + 1.1 * s.mid, 0.7); es = smoothstep(w_, 0.15 * w_, ed) * (0.45 + 0.55 * pt); wp = smoothstep(0.08, 0.50, fbm(s.x * 0.05, s.y * 0.9, s.z * 0.9, 3, seed=483) + 0.35 * s.lo) * (coat is None)
        col = mix(col, col * c_(0.70, 0.64, 0.55), es * 0.50 + wp * 0.16); rough = rough + 0.20 * es + 0.10 * wp
        gr = smoothstep(0.16, 0.34, s.f(0.085, 3, 404)) * smoothstep(8.5, 4.0, ed)
        if gr.any(): m = np.flatnonzero(gr > 0); q = lambda k, sd: fbm(s.x[m] * k, s.y[m] * k, s.z[m] * k, 2, seed=sd); cr = smoothstep(0.965, 0.992, ridged(s.x[m] * 0.16 + 0.5 * q(0.4, 408), s.y[m] * 0.62, s.z[m] * 0.62, 2, seed=403)) * smoothstep(0.06, 0.20, q(0.5, 409)) * gr[m]; col[m] = mix(col[m], col[m] * c_(0.52, 0.46, 0.38), cr * (0.75 if coat is None else 0.35)); rough[m] += 0.12 * cr
        col, rough, h = soil(art, ctx, s, col, rough, h)
        e = smoothstep(0.4, 0.05, s.ed + 0.2 * s.mid); col = mix(col, col * 0.74, e * 0.5)
        hd = s.p('hand') * smoothstep(-0.1, 0.4, s.lo + 0.5 * s.mid); col = mix(col, col * c_(0.62, 0.58, 0.52), hd * 0.75)
        if name == 'cover' and s.p('cz').any():          # dirt thrown outwards from the hub over the wheel's canvas
            q = np.arctan2(s.z - s.p('cz'), s.x - s.p('cx')); R_ = np.hypot(s.z - s.p('cz'), s.x - s.p('cx')); ry = fbm(np.cos(q) * 9, np.sin(q) * 9, R_ * 0.05, 4, seed=405); col = mix(col, col * c_(0.55, 0.49, 0.41), np.clip(smoothstep(-0.10, 0.5, ry) * smoothstep(12, 2.5, R_) * 0.75 + smoothstep(9.0, 11.6, R_) * 0.45, 0, 1))
        a, c, g = smudges(art, ctx.P, s); col = mix(col, c, np.clip(a, 0, 0.85)); rough = rough + (0.62 - 0.36 * g - rough) * a
        col, rough, h = laced(lc, ctx, col, rough, h)
        return finish(s, col, rough, np.zeros(s.n, np.float32), h, 0.28)
    return sh


def panel(art, tr, base, under=c_(0.50, 0.49, 0.47), name='panel', coat=None, rough0=0.36, brush=0.0, chips=1.0):
    """painted aluminium sheet: seams, screws, chips down to bright metal along edges and round fasteners, soot and oil in the slipstream.
    brush: strength of lengthwise brush marks (flat paint put on by hand); chips: how much of the wear shows bright metal"""
    ts = (art.lines('seams'), fasteners(art)); sm = SheetMap(art.seams) if art.seams else None; lc = art.lines('laces')
    def sh(ctx):
        s = S(ctx, tr); w = s.p('wear', 1.0) * chips; col = base * (1 + s.p('tone'))[:, None] * (1 + 0.06 * s.lo + 0.05 * s.mid + 0.025 * s.fine)[:, None]; g, d, ring, soft, bare = seams_dots(ts, ctx); rough = rough0 + (0.57 - rough0) * smoothstep(-0.15, 0.45, s.lo + 0.4 * s.mid + 0.2 * np.clip(ctx.N[:, 2], 0, 1)) + 0.03 * s.fine; h = 0.05 * s.f(0.12, 3, 412) + 0.010 * s.mid
        if sm is not None: col = col * (1 + 0.05 * sm.tone(ctx.P))[:, None]          # sheets come from different batches of paint
        if brush: b = fbm(s.x * 0.05, s.y * 1.3 + 0.1 * s.x, s.z * 1.3, 3, seed=416); col = col * (1 + brush * b)[:, None]; h = h + 0.01 * b
        if coat is not None: col = coat(ctx, s) * (1 + 0.05 * s.mid + 0.025 * s.fine)[:, None]; h = h + s.coat[0]; rough = s.coat[1] + 0.05 * s.lo + 0.03 * s.fine
        col, rough = apply_marks(art, name, ctx, s, col, rough, gloss=0.38)
        h = h - 0.05 * g + 0.05 * d; col = mix(col, col * 0.40, g * 0.85); col = mix(col, col * 0.78, np.clip(0.55 * soft * smoothstep(-0.3, 0.3, s.mid) + 0.7 * ring, 0, 1) * 0.6); col = mix(col, col * 0.35, ring * 0.5)
        # chips: on edges, fasteners and along seams; knocks in the open sheet are half as many
        chip = np.clip(w * smoothstep(0.16, 0.05, s.ed + 0.25 * s.mid + 0.12 * s.hi) * smoothstep(-0.05, 0.3, s.lo + 0.3 * s.mid) + w * d * smoothstep(0.0, 0.25, s.f(0.8, 2, 413)) * 0.55 + w * 0.5 * smoothstep(0.43, 0.48, s.f(0.9, 3, 414) + 0.12 * s.hi) * smoothstep(0.20, 0.44, s.f(0.10, 3, 415)) + w * 0.25 * smoothstep(0.45, 0.85, soft) * smoothstep(0.26, 0.40, s.hi + 0.4 * s.mid) * smoothstep(-0.05, 0.30, s.lo + 0.4 * s.mid), 0, 1); chip = np.maximum(chip, bare * (0.45 + 0.35 * smoothstep(-0.2, 0.3, s.hi)))
        rim = smoothstep(0.03, 0.22, chip) * (1 - smoothstep(0.30, 0.55, chip)); chip = smoothstep(0.22, 0.70, chip); col = mix(col, col * 0.45, rim * 0.7)          # a dark line of dirt and primer round each chip
        col = mix(col, under * (1 + 0.1 * s.hi[:, None]), chip * 0.85); rough = rough + (0.38 - rough) * chip; metal = 0.95 * chip; h = h - 0.012 * chip * (1 - bare)
        col, rough, h = soil(art, ctx, s, col, rough, h)
        a, c, g = smudges(art, ctx.P, s); col = mix(col, c, np.clip(a, 0, 0.9)); metal = metal * (1 - a); rough = rough + (0.60 - 0.38 * g - rough) * a          # soot is dull, oil wet
        pf = s.p('perf')
        if pf.any():          # ventilation holes in staggered rows, whole ones only: centre inside the ellipse px, pz, prx, prz, on the outward face. psx, psz: pitch, pr: radius
            m = np.flatnonzero((pf > 0) & (ctx.N[:, 1] * np.sign(s.y) > 0.35)); o = lambda q, v=0.0: s.p(q, v)[m]; sx, sz, r = o('psx', 0.95), o('psz', 0.85), o('pr', 0.25); x, z = s.x[m] - o('px'), s.z[m] - o('pz'); row = np.round(z / sz); st = 0.5 * (row % 2); cx, cz = (np.round(x / sx - st) + st) * sx, row * sz
            q = np.hypot(x - cx, z - cz); k = (np.hypot(cx / np.maximum(o('prx', 1), .1), cz / np.maximum(o('prz', 1), .1)) < 1) * 1.0; rim = k * smoothstep(0.17, 0.0, np.abs(q - r - 0.08)); k = k * smoothstep(r + 0.06, r - 0.06, q)
            col[m] = mix(mix(col[m], col[m] * 0.75, rim * 0.6), c_(0.03, 0.03, 0.03), k * 0.95); h[m] = h[m] - 0.08 * k + 0.02 * rim; rough[m] = rough[m] + 0.3 * k; metal[m] = metal[m] * (1 - k)
        for hx, hz, rx, rz in art.holes:          # cut-outs for the exhaust ports: dark inside, rolled edge
            e = np.hypot((s.x - hx) / rx, (s.z - hz) / rz); k = smoothstep(1.02, 0.96, e) * (np.abs(ctx.N[:, 1]) > 0.5); col = mix(col, c_(0.022, 0.021, 0.02), k); metal = metal * (1 - k); rough = rough + 0.3 * k; h = h - 0.25 * k + 0.09 * smoothstep(0.20, 0.0, np.abs(e - 1.12))
        bl = s.p('hole'); col = mix(col, c_(0.03, 0.03, 0.03), bl); col, rough, h = laced(lc, ctx, col, rough, h)
        return finish(s, col, rough, np.clip(metal, 0, 1), h, 0.35)
    return sh


def strutwood(tr, fresh=c_(0.56, 0.365, 0.195), dark=c_(0.31, 0.185, 0.095), band=c_(0.46, 0.375, 0.25), n=6):
    """varnished spruce strut with glued linen bindings: v runs along the strut"""
    base = M.wood(tr, fresh, dark, c_(0.34, 0.25, 0.17), weather=0.10, gloss=0.75)
    def sh(ctx):
        o = base(ctx); w = np.array([[c['w'], c['h']] for c in ctx.chart_info], np.float32)[ctx.chart]; nb = np.array([q.get('bands', n) for q in ctx.parts], np.float32)[ctx.part]; v = ctx.S[:, 1] / w[:, 1] * (nb + 1); L = w[:, 1] / (nb + 1); d = np.abs(v - np.round(v)) * L; ok = (np.round(v) > 0.5) & (np.round(v) < nb + 0.5); b = ok * smoothstep(0.62, 0.52, d); ln = ok * smoothstep(0.16, 0.05, np.abs(d - 0.6))
        x, y, z = ctx.P.T.astype(np.float32); nn = 1 + 0.10 * fbm(x * 0.6, y * 0.6, z * 0.6, 3, seed=421)[:, None]; o['color'] = mix(o['color'], band * nn, b * 0.92); o['color'] = mix(o['color'], o['color'] * 0.55, ln * 0.7); o['rough'] = np.where(b > 0.5, 0.52, np.clip(0.30 + 0.9 * (o['rough'] - 0.54), 0.18, 0.6)); o['height'] = o['height'] * 0.4 + 0.02 * b; return o
    return sh


def laminated(tr, a=c_(0.355, 0.235, 0.145), b=c_(0.265, 0.165, 0.098), lam=1.05):
    """propeller: walnut and mahogany laminations across x, French polished, leading edge worn and tips bruised"""
    base = M.wood(tr, c_(0.35, 0.205, 0.115), c_(0.17, 0.09, 0.05), c_(0.33, 0.21, 0.13), weather=0.0, gloss=0.9)
    def sh(ctx):
        o = base(ctx); s = S(ctx, tr); r = np.hypot(s.y, s.z); k = (np.floor(s.x / lam + 0.0009 * (r - 24) ** 2 + 0.08 * s.lo) % 2); r = np.hypot(s.y, s.z); o['color'] = mix(o['color'], np.where(k[:, None] > 0.5, a, b) * (1 + 0.14 * s.f(0.3, 3, 431) + 0.10 * s.hi)[:, None], 0.50)
        e = smoothstep(0.5, 0.05, s.ed + 0.4 * s.mid) * smoothstep(12, 34, r); o['color'] = mix(o['color'], c_(0.40, 0.27, 0.165), e * 0.65); sp = smoothstep(0.36, 0.46, s.f(1.3, 3, 432)) * smoothstep(15, 45, r); o['color'] = mix(o['color'], c_(0.30, 0.24, 0.17), sp * 0.5)
        o['rough'] = np.clip(0.30 + 0.12 * s.lo + 0.35 * e + 0.3 * sp, 0.16, 1); o['height'] = o['height'] * 0.25; return o
    return sh


def honey(tr):
    """honeycomb radiator: hexagonal air tubes, dark inside, thin copper-brown rims under black paint"""
    def sh(ctx):
        s = S(ctx, tr); p = 0.62; y, z = s.y / p, s.z / (p * 0.866); r = np.round(z); d1 = np.hypot((y + 0.5 * (r % 2) - np.round(y + 0.5 * (r % 2))) * p, (z - r) * p * 0.866); k = smoothstep(0.285, 0.20, d1); col = mix(c_(0.155, 0.145, 0.130) * (1 + 0.2 * s.mid + 0.2 * s.lo)[:, None], c_(0.018, 0.018, 0.018), k)
        col = mix(col, c_(0.24, 0.215, 0.17), smoothstep(0.15, 0.5, s.f(0.14, 4, 441)) * (1 - k) * 0.5); return dict(color=col, rough=0.62 + 0.2 * k, metal=0.35 * (1 - k), height=-0.10 * k)
    return sh


def cable(tr):
    return lambda ctx: dict(color=np.zeros((ctx.n, 3), np.float32) + c_(0.42, 0.35, 0.28) * (1 + 0.18 * np.sin((ctx.S[:, 0] * 6 + ctx.S[:, 1]) * 9)[:, None]).astype(np.float32), rough=np.full(ctx.n, 0.6, np.float32), metal=np.full(ctx.n, 0.05, np.float32), height=np.zeros(ctx.n, np.float32))


def rubber(tr, base=c_(0.235, 0.222, 0.205)):
    """grey war-time tyre: smooth crown with a shallow ribbed tread, sidewall scuffed, mud packed into it"""
    def sh(ctx):
        s = S(ctx, tr); w = s.wh(); v = ctx.S[:, 1] / w[:, 1]; cr = smoothstep(0.30, 0.22, np.abs(v - 0.5)); q = np.abs((v * 22) % 1 - 0.5) * 2; gr = cr * smoothstep(0.62, 0.82, q); a = np.arctan2(s.z - s.p('cz'), s.x - s.p('cx')); dz = cr * smoothstep(0.72, 0.9, np.abs(((a * 24 / np.pi) + 4 * np.abs(v - 0.5)) % 1 - 0.5) * 2)
        col = base * (1 + 0.12 * s.lo + 0.10 * s.mid + 0.06 * s.hi)[:, None]; col = mix(col, col * 0.55, np.clip(gr + 0.6 * dz, 0, 1) * 0.8); h = -0.05 * gr - 0.04 * dz + 0.004 * s.hi
        o = finish(s, col, 0.88 + 0.05 * s.mid, np.zeros(s.n, np.float32), h, 0.8); return o
    return sh


def dial_img(title, lo, hi, step, mid, a0=-140, a1=140, face=(24, 23, 21), ink=(205, 196, 168), val=0.1, n=256, sub=5, unit=''):
    """one instrument face (RGB): ticks, figures, needle at val (0..1)"""
    im = Image.new('RGB', (n * 2, n * 2), face); d = ImageDraw.Draw(im); c = n; R = n * 0.90; ang = lambda t: np.radians(a0 + (a1 - a0) * t - 90); k = int(round((hi - lo) / step))
    for i in range(k * sub + 1):
        q = ang(i / (k * sub)); r0 = R * (0.80 if i % sub == 0 else 0.89); d.line((c + r0 * np.cos(q), c + r0 * np.sin(q), c + R * np.cos(q), c + R * np.sin(q)), fill=ink, width=7 if i % sub == 0 else 3)
    for i in range(k + (a1 - a0 < 330)): q = ang(i / k); d.text((c + R * 0.62 * np.cos(q), c + R * 0.62 * np.sin(q)), '%g' % (lo + i * step), fill=ink, font=M.font(int(n * 0.17)), anchor='mm')
    d.text((c, c - n * 0.27), title, fill=ink, font=M.font(int(n * 0.105)), anchor='mm'); d.text((c, c + n * 0.22), unit, fill=ink, font=M.font(int(n * 0.085)), anchor='mm')
    q = ang(val); d.polygon([(c + R * 0.84 * np.cos(q), c + R * 0.84 * np.sin(q)), (c + 9 * np.sin(q), c - 9 * np.cos(q)), (c - R * 0.2 * np.cos(q), c - R * 0.2 * np.sin(q)), (c - 9 * np.sin(q), c + 9 * np.cos(q))], fill=(222, 214, 190)); d.ellipse((c - 16, c - 16, c + 16, c + 16), fill=(120, 100, 62)); return np.asarray(im.resize((n, n), Image.LANCZOS), np.float32) / 255


def compass_img(n=256):
    im = Image.new('RGB', (n * 2, n * 2), (30, 29, 26)); d = ImageDraw.Draw(im); c = n; ink = (205, 196, 168)
    for i in range(72): q = np.radians(i * 5); r0 = n * (0.66 if i % 6 == 0 else 0.76); d.line((c + r0 * np.cos(q), c + r0 * np.sin(q), c + n * 0.84 * np.cos(q), c + n * 0.84 * np.sin(q)), fill=ink, width=7 if i % 6 == 0 else 3)
    for i, t in enumerate('NESW'): q = np.radians(i * 90 - 62); d.text((c + n * 0.46 * np.cos(q), c + n * 0.46 * np.sin(q)), t, fill=ink, font=M.font(int(n * 0.2)), anchor='mm')
    return np.asarray(im.resize((n, n), Image.LANCZOS), np.float32) / 255


def dials(art, tr):
    """instrument faces under glass: the chart is the disc seen from behind the aircraft (pilot's side)"""
    def sh(ctx):
        s = S(ctx, tr); w = s.wh(); u, v = 1 - ctx.S[:, 0] / w[:, 0], 1 - ctx.S[:, 1] / w[:, 1]; i = s.p('dial').astype(int); col = np.full((s.n, 3), 0.1, np.float32)
        for q in np.unique(i):
            if q < 1: continue
            m = i == q; im = art.dials[q - 1]; H, W = im.shape[:2]; col[m] = im[np.clip((v[m] * H).astype(int), 0, H - 1), np.clip((u[m] * W).astype(int), 0, W - 1)]
        return dict(color=np.clip(col * (0.92 + 0.12 * s.mid[:, None]) + 0.012 * np.clip(s.lo, 0, 1)[:, None], 0.01, 1), rough=np.full(s.n, 0.16, np.float32) + 0.12 * np.clip(s.mid, 0, 1), metal=np.zeros(s.n, np.float32), height=np.zeros(s.n, np.float32))
    return sh


def pad(tr, base):
    """stuffed leather roll: puckered folds across it, a stitched seam and lacing along it; u round the roll, v along it"""
    def sh(ctx):
        s = S(ctx, tr); w = s.wh(); a, b = ctx.S.T; u = a / w[:, 0]; f = ridged(b * 0.20, u * 1.3, 0 * b, 3, seed=451); fo = fbm(b * 0.55, u * 2.2, 0 * b + 2, 3, seed=452); gr = s.f(5.5, 2, 453)
        q = np.abs(u - 0.36) * w[:, 0]; seam = smoothstep(0.14, 0.03, q); st = smoothstep(0.26, 0.18, np.abs(q - 0.24)) * (np.abs((b / 0.62) % 1 - 0.5) < 0.30) * (q > 0.12) * (q < 0.36)
        h = 0.10 * smoothstep(0.55, 0.95, f) * -1 + 0.05 * fo + 0.008 * gr - 0.07 * seam + 0.03 * st; col = base * (1 + 0.12 * s.lo + 0.10 * fo + 0.05 * gr)[:, None]; col = mix(col, col * 0.55, np.clip(smoothstep(0.6, 0.98, f) * 0.7 + seam, 0, 1)); col = mix(col, c_(0.45, 0.39, 0.28), st * 0.85)
        wr = smoothstep(0.0, 0.45, s.mid + 0.4 * s.lo) * s.p('wear', 1.0); col = mix(col, base * 1.45 + 0.03, wr * 0.42); hd = s.p('hand') * smoothstep(-0.1, 0.4, s.lo); col = mix(col, col * 0.7, hd * 0.6)
        return finish(s, col, 0.50 + 0.10 * s.mid - 0.06 * wr, np.zeros(s.n, np.float32), h, 0.3)
    return sh


def bright(sh, k=1.35):
    """tw_gunmat's bare steel, lighter where it is metal: a metal's colour is its mirror strength, and the guns' value goes nearly black beside cloth"""
    def f(ctx): o = sh(ctx); o['color'] = np.clip(mix(o['color'], o['color'] * k, smoothstep(0.4, 0.6, o['metal'])), 0, 0.95); return o
    return f


def gloss(sh, k):
    """the same material under varnish: k times as rough"""
    def f(ctx): o = sh(ctx); o['rough'] = o['rough'] * k; return o
    return f


def lens(tr): return lambda ctx: dict(color=np.zeros((ctx.n, 3), np.float32) + c_(0.045, 0.055, 0.060), rough=np.full(ctx.n, 0.08, np.float32), metal=np.zeros(ctx.n, np.float32), height=np.zeros(ctx.n, np.float32))


def fronts(m, off):
    """for every sheet of a wing or tail surface (ra=1, no control surface): its front edge x along y and how wide the cloth lies flat behind it. Returns f(P, chart) -> distance behind the edge over that width"""
    ok = np.array([q.get('ra', 0) == 1 and 'ctl' not in q for q in m.parts]); F = np.flatnonzero(ok[m.FP]); T = {}
    for c in np.unique(m.FC[F]):
        V = m.V[m.F[F[m.FC[F] == c]]] - off; u = np.linspace(0, 1, 2 + int(np.ceil(np.linalg.norm(V - np.roll(V, -1, 1), axis=2).max() / 0.4)))[:, None, None]; E = np.concatenate([(V[:, i] * (1 - u[:, :, 0:1]) + V[:, (i + 1) % 3] * u[:, :, 0:1]).reshape(-1, 3) for i in range(3)]); y0 = E[:, 1].min(); j = np.floor(E[:, 1] - y0).astype(int); a = np.full(j.max() + 1, -1e9); b = -a
        np.maximum.at(a, j, E[:, 0]); np.minimum.at(b, j, E[:, 0]); k = np.flatnonzero(a > -1e8); T[c] = (y0 + k + 0.5, a[k], np.clip(0.13 * (a - b)[k], 2, 5))          # every edge sampled each 0.4 u, or the coarse triangles would leave notches in the front line
    def f(P, chart):
        o = np.full(len(P), 9.0, np.float32)
        for c in np.unique(chart):
            if c in T: i = np.flatnonzero(chart == c); y, a, w = T[c]; o[i] = (np.interp(P[i, 1], y, a) - P[i, 0]) / np.interp(P[i, 1], y, w)
        return o
    return f


def shaders(m, art, pal, off=(0, 0, 0), coat=None):
    """material names for the plane files. pal (sRGB, all but linen and metal may be left out):
    cloth   linen, top (upper side of wings and tail in 'linen', where it differs), linen2 (second colour: rudder), cover (wheels), inner (bare inside of the covering), coverc (axle fairing, with coat)
    sheet   metal -> 'panel' (and 'panelc' with coat), side -> 'side' (fuselage side in a middle tone), deck -> 'deck' (flat hand-brushed olive), belly -> 'belly'
            (pale blue), red -> 'red' (all five with seams, fasteners, marks, smudges and laces of art), leg -> 'leg' (plain struts), red -> 'rstrut'
    other   leather, strut (three colours)
    coat: streaks(...), the brushed camouflage of linen, coverc and panelc. off: the model's shift against the drawing art is laid out in"""
    off = np.asarray(off, float); pts = [p - off for p in G.edge_points(m) if 1]; tr = [cKDTree(p) if len(p) else None for p in pts]; L = c_(*pal['linen'])          # off: art and materials are laid out in the drawing's coordinates
    occ = []; fr = []
    def lit(sh):
        def f(ctx):
            if not occ: occ.append(Occlusion(m))          # made on the first texel: a LOD count needs none
            real = 0.36 + 0.64 * occ[0](ctx.P, ctx.N) ** 0.8; ctx.ao = 0.80 + 0.20 * real          # the game shades with the exported map; finish() must not darken the colour with it a second time
            k = np.flatnonzero((np.array([q.get('ra', 0) == 1 for q in ctx.parts])[ctx.part]) & (ctx.N[:, 2] < -0.3)); ctx.sky = np.ones(ctx.n, np.float32)
            if len(k): ctx.sky[k] = np.clip(1.1 * np.sqrt(occ[0](ctx.P[k] + [0, 0, 6.0], np.tile([0, 0, 1.0], (len(k), 1)))), 0, 1)          # daylight falling on the wing above this point: none under the fuselage
            ctx.P = ctx.P - off
            if not fr: fr.append(fronts(m, off))
            ctx.front = fr[0](ctx.P, ctx.chart); o = sh(ctx); o['ao_map'] = real * np.clip(o.get('ao', ctx.ao) / ctx.ao, 0, 1); return o
        return f
    d = {'pad': pad(tr, c_(*pal.get('leather', (0.335, 0.215, 0.130)))), 'linen': linen(art, tr, L, coat=coat, top=c_(*pal['top']) if 'top' in pal else None), 'inner': linen(Art(), tr, c_(*pal.get('inner', pal['linen'])), name='inner'), 'linen2': linen(art, tr, c_(*pal.get('linen2', pal['linen'])), name='linen2'), 'cover': linen(art, tr, c_(*pal.get('cover', pal['linen'])), name='cover'), 'red': panel(art, tr, c_(*pal.get('red', pal['metal'])), name='red'), 'side': panel(art, tr, c_(*pal.get('side', pal['metal'])), name='side'), 'deck': panel(art, tr, c_(*pal.get('deck', (0.285, 0.268, 0.170))), name='deck', rough0=0.45, brush=0.10), 'belly': panel(art, tr, c_(*pal.get('belly', (0.530, 0.630, 0.635))), name='belly'), 'rstrut': gloss(M.paint(tr, c_(*pal.get('red', pal['metal'])), c_(0.30, 0.22, 0.15)), 0.68), 'tube': M.paint(tr, c_(0.235, 0.265, 0.235), c_(0.2, 0.19, 0.17)), 'cyl': M.park(tr, c_(0.235, 0.225, 0.21), 0.05, 0.7), 'panel': panel(art, tr, c_(*pal['metal'])), 'panelc': panel(art, tr, c_(*pal['metal']), name='panelc', coat=coat), 'coverc': linen(art, tr, L, name='coverc', coat=coat), 'leg': panel(Art(), tr, c_(*pal.get('leg', pal['metal'])), name='leg', chips=0.5),
            'strut': strutwood(tr, *(c_(*q) for q in pal.get('strut', ((0.56, 0.365, 0.195), (0.31, 0.185, 0.095))))), 'prop': laminated(tr), 'honey': honey(tr), 'cable': cable(tr), 'tyre': rubber(tr), 'dial': dials(art, tr), 'lens': lens(tr), 'void': M.void(tr),
            'black': M.paint(tr, c_(0.105, 0.103, 0.100), c_(0.17, 0.165, 0.155)), 'exhaust': M.park(tr, c_(0.150, 0.132, 0.120), 0.0, 0.35), 'gun': M.park(tr, c_(0.150, 0.150, 0.148), 0.10, 0.6), 'steel': bright(M.bare(tr)), 'brass': M.alloy(tr, c_(0.69, 0.595, 0.40), c_(0.45, 0.38, 0.26)), 'brassy': M.alloy(tr, c_(0.53, 0.455, 0.32), c_(0.35, 0.295, 0.21), 0.45), 'copper': M.alloy(tr, c_(0.74, 0.49, 0.37), c_(0.45, 0.28, 0.20)),
            'ply': M.wood(tr, c_(0.66, 0.49, 0.315), c_(0.42, 0.285, 0.17), c_(0.30, 0.22, 0.15), weather=0.12, gloss=0.35), 'ash': M.wood(tr, c_(0.44, 0.345, 0.225), c_(0.27, 0.195, 0.12), c_(0.34, 0.29, 0.22), weather=0.3, gloss=0.2), 'board': M.wood(tr, c_(0.54, 0.345, 0.195), c_(0.30, 0.175, 0.095), c_(0.30, 0.2, 0.13), weather=0.0, gloss=0.8),
            'leather': M.plain(tr, c_(*pal.get('leather', (0.335, 0.215, 0.130))), 0.52, 0.02, 3.0, 0.5, worn=c_(0.40, 0.255, 0.165)), 'alu': M.alloy(tr, c_(0.70, 0.695, 0.68), c_(0.49, 0.485, 0.47), 0.42), 'webbing': M.canvas(tr, c_(0.36, 0.325, 0.235)), 'case': M.alloy(tr, c_(0.50, 0.42, 0.27), c_(0.29, 0.235, 0.15)), 'bungee': M.laid(tr, c_(0.30, 0.285, 0.25), 0.6)}
    return {k: lit(v) for k, v in d.items()}
