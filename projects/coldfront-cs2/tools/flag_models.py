"""flag_models.py: the five flags of mg_coldfront: a bare mast, a thicker one for roofs, and the loose cloth that src/60_conquest.js moves up and down them.

  python tools/flag_models.py [<out>]                        writes everything (about 1 min) and checks what it wrote; <out> is an addon folder, default F:/CS2Offload/coldfront_partb_20261228/flags/addon
  python tools/flag_models.py [<out>] --preview <jpg>        draws the written files with the processor: three flags at the top, half way, low; a roof; 1,500 u away; close up
  python tools/flag_models.py [<out>] --skins                the pictures alone, without meshes and wind

  models/coldfront/cf_flag/cf_flag_mast.vmdl    painted steel on a stone base, 525 u; three hulls (step, block, mast)
  models/coldfront/cf_flag/cf_flag_roof.vmdl    the same mast, thicker, in a lead shoe instead of the stone: it stands on roofs at scale 0.55
  models/coldfront/cf_flag/cf_flag_cloth.vmdl   190 x 118 u of cloth on 15 x 5 bones, one endless sequence "fly", no hull. Origin: the axis of the mast at the middle of the cloth
                                                skins 0 free (white, grey border), 1 East (sand, dark lozenge), 2 West (olive, light chevrons): team 2 = T = EAST, 3 = CT = WEST (src/00_cfg_core.js)
  materials/coldfront/flag/                     cf_flag_mast, cf_flag_rope, cf_flag_cloth_n / _e / _w (own colours, shared weave)

TOP and TRAVEL below are CONFIG.FLAGS.CLOTH in src/02_cfg_game.js (test() compares them). The cloth flies along +x, away from the west wind, at yaw 0.
Form of the files: mg_monsoon's flag_pole (tools/mv_flag_anim.py: bones, sequence, skins; seen in CS2 as one model, its split into mast and cloth not yet) and create/modelio.py.
The wind is mg_monsoon's mv_cloth.py with eddies that fit the loop. Nothing here has been compiled or seen in CS2. AI-generated (Claude) for skink52."""
import math, os, re, sys, time
os.environ.setdefault('OMP_NUM_THREADS', '3'); os.environ.setdefault('OPENBLAS_NUM_THREADS', '3')
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.environ.get('CS2MAPPING', os.path.dirname(os.path.dirname(os.path.dirname(HERE)))); sys.path.insert(0, REPO + '/create')
import modelio

OUT = 'F:/CS2Offload/coldfront_partb_20261228/flags/addon'
REL, MAT = 'models/coldfront/cf_flag', 'materials/coldfront/flag'
H = 525.0                                 # the mast with its finial: POLE in tools/gen/play.py
W, HC, X0 = 190.0, 118.0, 8.0             # the cloth: along the fly, up the hoist; hoist to the axis of the mast
TOP, TRAVEL = 433.0, 190.0                # middle of the cloth over the foot when hoisted; how far it comes down: its lower edge still clears a cart shed or a locomotive (130 u) at scale 0.876
BASE_R, BASE_H, FOOT_R = 22.0, 12.0, 13.5 # the stone: outer step, its height, the block on it (the clips of tools/gen/play.py)
BU, BV, FPS, T = 15, 5, 30, 5.0           # bones along the fly and up; the loop in s
FIT = 7.0                                 # u a skinned point may lie off the simulated cloth
A = np.array([[0.0, 1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])      # model space -> the axes of an SMD, which ModelDoc turns by 90 degrees (docs/creation/models.md)
BONES = [(i, j) for i in range(BU) for j in range(BV)]


# ---------------------------------------------------------------- the wind, once
def simulate(nu=43, nv=25, base=330.0, gust=46.0, seed=11, warm=6.0, sub=8, it=16, drag=0.05, damp=0.35, fade=0.8):
    """(frames, nu, nv, 3): a sheet of mass points hung on its left edge, x away from the mast, y across, z up from the lower edge. Every force repeats after T, so the end meets the start"""
    U, V = np.meshgrid(np.linspace(0, W, nu), np.linspace(0, HC, nv), indexing='ij'); X = np.stack([U, 1.5 * np.sin(U * .05), V - .1 * U], -1); O = X.copy(); du, dv = W / (nu - 1), HC / (nv - 1)
    pin = np.zeros((nu, nv), bool); pin[0, 0] = pin[0, -1] = True; pin[0, ::3] = True; hold = np.stack([0 * V[pin], 0 * V[pin], V[pin]], -1)
    im = np.where(pin, 0.0, 1.0)[..., None]; dt = 1.0 / (FPS * sub); keep = []; a, b, al, a2, b2 = slice(0, -1), slice(1, None), slice(None), slice(0, -2), slice(2, None); dd = math.hypot(du, dv)
    L = [((a, al), (b, al), du, 1.0), ((al, a), (al, b), dv, 1.0), ((a, a), (b, b), dd, .35), ((b, a), (a, b), dd, .35), ((a2, al), (b2, al), 2 * du, .3), ((al, a2), (al, b2), 2 * dv, .3)]
    r = np.random.RandomState(seed); pw = r.uniform(0, 6.283, (4, 3)); pe = r.uniform(0, 6.283, (4, 2)); turn = 2 * math.pi / T
    eddy = [(amp, k, q, round(k * base * .92 / turn) * turn) for amp, k, q in ((95., .036, .010), (80., .062, .015), (14., .105, .026), (3., .2, .045))]
    for f in range(int((warm + T + fade) * FPS)):
        for s in range(sub):
            t = (f + s / sub) / FPS; w = np.array([base, 0., 0.]); v = (X - O) / dt
            for i, (k, g) in enumerate(((1, 1.), (2, .7), (3, .5), (5, .35))): w = w + g * gust * np.array([math.sin(k * turn * t + pw[i, 0]), .55 * math.sin(k * turn * t + pw[i, 1]), .25 * math.sin(k * turn * t + pw[i, 2])])
            air = np.broadcast_to(w, X.shape).copy(); air[..., 1] += sum(amp * np.sin(k * U - o * t + pe[i, 0]) * np.cos(q * V + pe[i, 1]) for i, (amp, k, q, o) in enumerate(eddy))
            n = np.cross(np.gradient(X, axis=0), np.gradient(X, axis=1)); n /= np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6); rel = air - v; c = (rel * n).sum(-1, keepdims=True)
            acc = n * c * np.abs(c) * drag + rel * 2.6; acc[..., 2] -= 386.0; X, O = X + (X - O) * (1 - damp * dt) + acc * dt * dt * im, X
            for _ in range(it):
                D = np.zeros_like(X); C = np.zeros(X.shape[:2] + (1,))
                for p, q, l0, k in L:
                    d = X[q] - X[p]; l = np.maximum(np.linalg.norm(d, axis=-1, keepdims=True), 1e-6); wa, wb = im[p], im[q]; g = d * (k * (l - l0) / l / np.maximum(wa + wb, 1e-6))
                    if l0 > 1.5 * dv: g = np.where(l < l0, g, 0.0)      # bending only pushes
                    h = 1.0 if l0 < 1.5 * dv else .3; D[p] += g * wa; D[q] -= g * wb; C[p] += h; C[q] += h
                X = X + 1.7 * D / np.maximum(C, 1.0); X[pin] = hold
        if f >= warm * FPS: keep.append(X.copy())
    P = np.array(keep); m = int(T * FPS); k = len(P) - m; out = P[:m].copy()
    for i in range(k): q = (i + .5) / k; q = q * q * (3 - 2 * q); out[i] = P[m + i] * (1 - q) + P[i] * q
    out = ndimage.gaussian_filter1d(out, 1.6, axis=0, mode='wrap')      # takes the crack of the whip out of the loose corner
    t = np.arange(m)[:, None, None] / m * 2 * math.pi; s = U / W; y = 8.5 * s ** .8 * np.sin(2 * math.pi * U / 104 + .013 * V - 8 * t) + 3.0 * s * np.sin(2 * math.pi * U / 61 - .02 * V - 11 * t + 1)      # the wind keeps the sheet nearly flat: folds that run along it
    n = axes(out)[..., 1]; g = np.gradient(y, du, axis=1); out = out + n * y[..., None]; out[..., 0] -= np.cumsum(g * g, axis=1) * du / 2; return out      # what a fold takes comes off the length


def axes(P):
    """rotation matrices of every node, columns x (along the fly), y (across), z: of the slightly smoothed sheet, so that a curled corner does not throw a bone over"""
    P = ndimage.gaussian_filter(P, (0, 1.2, 1.2, 0), mode='nearest'); x = np.gradient(P, axis=1); x /= np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-6); z = np.gradient(P, axis=2); y = np.cross(z, x); y /= np.maximum(np.linalg.norm(y, axis=-1, keepdims=True), 1e-6)
    return np.stack([x, y, np.cross(x, y)], -1)


def euler(R):
    """rotation matrices -> the angles of an SMD, R = Rz Ry Rx"""
    return np.stack([np.arctan2(R[..., 2, 1], R[..., 2, 2]), -np.arcsin(np.clip(R[..., 2, 0], -1, 1)), np.arctan2(R[..., 1, 0], R[..., 0, 0])], -1)


def rest(u, v): return np.array([X0 + W * u, 0.0, HC * (v - .5)])


def weights(u, v):
    """up to four (bone, weight) of a point of the sheet"""
    a, b = min(u * (BU - 1), BU - 1 - 1e-6), min(v * (BV - 1), BV - 1 - 1e-6); i, j = int(a), int(b); fa, fb = a - i, b - j
    return [(BONES.index((i + p, j + q)) + 2, w) for p, q, w in ((0, 0, (1 - fa) * (1 - fb)), (1, 0, fa * (1 - fb)), (0, 1, (1 - fa) * fb), (1, 1, fa * fb)) if w > 1e-4]


# ---------------------------------------------------------------- shapes: lists of triangles by material, a corner = (position, normal, uv, [(bone, weight)])
class Mesh:
    def __init__(self): self.tris = []

    def tri(self, mat, a, b, c):
        if np.linalg.norm(np.cross(np.subtract(b[0], a[0]), np.subtract(c[0], a[0]))) > 1e-5: self.tris.append((mat, [a, b, c]))

    def quad(self, mat, a, b, c, d): self.tri(mat, a, b, c); self.tri(mat, a, c, d)


def region(b):
    """(u, v in 0..1) -> a place in a part of the picture, a few texels in from its edge"""
    e = 5 / 1024; return lambda u, v, p=None: (b[0] + e + (b[2] - b[0] - 2 * e) * min(max(u, 0), 1), b[1] + e + (b[3] - b[1] - 2 * e) * min(max(v, 0), 1))


LOW, UP, STONE, IRON, BRASS, LEAD = (0, 0, .25, 1), (.25, 0, .5, 1), (.5, 0, 1, .5), (.5, .5, .75, .75), (.75, .5, 1, .75), (.5, .75, 1, 1)      # the parts of cf_flag_mast's picture
stone, iron, brass, lead = [region(b) for b in (STONE, IRON, BRASS, LEAD)]
fold = lambda x: 1 - abs(x % 2 - 1)
turned = lambda u, v, p: iron(fold(2 * u), .1 + .3 * v)      # iron round a tube, not stretched


def lathe(m, mat, prof, seg, uv, sharp=35.0, flat=False, turn=0.0, at=(0, 0, 0), lean=None):
    """a profile [(radius, height)] from below upwards, turned round the z axis. uv(share of the turn, share of the length, position). Corners sharper than `sharp` stay sharp; flat = facets"""
    P = [np.array(p, float) for p in prof]; n = [np.array([b[1] - a[1], a[0] - b[0]]) for a, b in zip(P, P[1:])]; n = [q / max(np.linalg.norm(q), 1e-9) for q in n]; at = np.array(at, float)
    ln = np.cumsum([0] + [np.linalg.norm(b - a) for a, b in zip(P, P[1:])]); ln = ln / ln[-1]; c = math.cos(math.radians(sharp)); R = np.eye(3) if lean is None else np.array(lean, float)
    def nn(k, end):                                                # the normal of piece k at its lower (0) or upper (1) end
        o = k - 1 if end == 0 else k + 1; q = n[k] + n[o] if 0 <= o < len(n) and n[k] @ n[o] > c else n[k]; return q / np.linalg.norm(q)
    for k in range(len(n)):
        for i in range(seg):
            q = []
            for ii, end in ((i, 0), (i + 1, 0), (i + 1, 1), (i, 1)):
                a = turn + 2 * math.pi * ii / seg; an = turn + 2 * math.pi * (i + .5) / seg if flat else a; r, z = P[k + end]; s = nn(k, end); p = np.array([r * math.cos(a), r * math.sin(a), z])
                q.append((at + R @ p, R @ np.array([s[0] * math.cos(an), s[0] * math.sin(an), s[1]]), uv(ii / seg, ln[k + end], p), [(0, 1.0)]))
            m.quad(mat, *q)


def tube(m, mat, path, r, sides=8, tile=6.0, bone=0, closed=False, taper=None, uv=None):
    """a rope or a rod along points; the picture repeats every `tile` u along it"""
    P = np.array(path, float); t = np.roll(P, -1, 0) - np.roll(P, 1, 0) if closed else np.gradient(P, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True); up = np.array([0, 0, 1.0]) if abs(t[0][2]) < .9 else np.array([1.0, 0, 0]); F = []
    x = np.cross(up, t[0]); x /= np.linalg.norm(x)
    for k in range(len(P)): x = x - t[k] * (x @ t[k]); x /= np.linalg.norm(x); F.append((x, np.cross(t[k], x)))
    if closed: P = np.vstack([P, P[:1]]); F.append(F[0])
    N = len(P) - 1; s = np.cumsum([0] + [np.linalg.norm(b - a) for a, b in zip(P, P[1:])]) / tile
    def c(k, i):
        a = 2 * math.pi * i / sides; n = F[k][0] * math.cos(a) + F[k][1] * math.sin(a); return (P[k] + n * r * (taper(k / N) if taper else 1), n, uv(i / sides, k / N) if uv else (i / sides, s[k]), [(bone, 1.0)])
    for k in range(N):
        for i in range(sides): m.quad(mat, c(k, i), c(k, i + 1), c(k + 1, i + 1), c(k + 1, i))
    if not closed:
        for k, sg in ((0, -1), (N, 1)):
            for i in range(1, sides - 1): q = [(c(k, j)[0], t[k] * sg, c(k, j)[2], [(bone, 1.0)]) for j in (0, i, i + 1)]; m.tri(mat, *(q if sg > 0 else q[::-1]))


def box(m, mat, lo, hi, uv):
    lo, hi = np.array(lo, float), np.array(hi, float)
    for ax in range(3):
        b, c = (ax + 1) % 3, (ax + 2) % 3
        for s in (0, 1):
            q = []
            for p, r in ((0, 0), (1, 0), (1, 1), (0, 1)): x = np.zeros(3); x[ax] = (lo, hi)[s][ax]; x[b] = (lo, hi)[p][b]; x[c] = (lo, hi)[r][c]; n = np.zeros(3); n[ax] = 2 * s - 1; q.append((x, n, uv(p, r, x), [(0, 1.0)]))
            m.quad(mat, *(q if s else q[::-1]))


# ---------------------------------------------------------------- the masts
MA, RO, CL = 'cf_flag_mast', 'cf_flag_rope', 'cf_flag_cloth'
PIPES = {'mast': [(6.6, 5.9, 22, 186), (5.2, 4.7, 186, 350), (4.1, 3.6, 350, 498)], 'roof': [(8.4, 7.4, 6, 186), (6.4, 6.0, 186, 350), (5.4, 4.9, 350, 498)]}      # drawn tubes: radius below, above, from, to


def strip(k, part):
    """the picture of tube k: the first has the strip with the dirty foot, the third stands on its head so that it does not repeat the second"""
    b = LOW if k == 0 else UP; return lambda u, v, p: (b[0] + .25 * u, .003 + .994 * (v * part if k == 2 else 1 - v * part))


def mast(kind):
    m = Mesh(); seg = 20; pipes = PIPES[kind]; a8 = math.pi / 8
    if kind == 'mast':
        top = lambda u, v, p: stone(p[0] / 52 + .5, p[1] / 52 + .5); side = lambda u, v, p: stone(fold(u * 8 / 3), .97 - (p[2] + 26) / 54); block = lambda u, v, p: stone(.08 + .84 * fold(u * 4 + .0001), .5 - (p[2] - BASE_H) / 54)
        lathe(m, MA, [(BASE_R, -26), (BASE_R, BASE_H - 1.6)], 8, side, flat=True, turn=a8); lathe(m, MA, [(BASE_R, BASE_H - 1.6), (BASE_R - 1.6, BASE_H), (FOOT_R, BASE_H)], 8, top, flat=True, turn=a8, sharp=10)
        lathe(m, MA, [(FOOT_R, BASE_H), (FOOT_R, 20.8)], 8, block, flat=True, turn=a8); lathe(m, MA, [(FOOT_R, 20.8), (FOOT_R - 1.3, 22), (4, 22)], 8, top, flat=True, turn=a8, sharp=10)
        lathe(m, MA, [(11.2, 22), (11.2, 23.2), (8.6, 23.4), (7.9, 34), (6.5, 34.5)], seg, turned); z0, rb = 23.2, 9.9
    else:
        lathe(m, MA, [(17.5, -34), (17.0, -3), (15.2, 1), (10.4, 7), (9.6, 17), (8.2, 17.6)], seg, lambda u, v, p: lead(u, 1 - v)); lathe(m, MA, [(9.7, 11.5), (10.5, 12), (10.5, 14.6), (9.7, 15.1)], seg, turned); z0, rb = 2.4, 13.2
    for i in range(6):                                              # bolts, and ribs between them
        a = math.pi / 3 * i + .3; lathe(m, MA, [(1.25, z0 - 1.4), (1.25, z0 + 1.0), (.7, z0 + 1.2), (.7, z0 + 1.9), (.02, z0 + 1.95)], 6, iron, flat=True, at=(rb * math.cos(a), rb * math.sin(a), 0))
        if kind == 'roof': continue
        a += math.pi / 6; d = np.array([math.cos(a), math.sin(a), 0]); s = np.array([-d[1], d[0], 0]); q = [d * r + np.array([0, 0, z]) for r, z in ((7.2, 32), (7.2, 23), (10.8, 23), (10.8, 24.6), (8.4, 32))]
        for sg in (1, -1):
            c = [(p + s * .45 * sg, s * sg, iron(.1 + .2 * k, .5), [(0, 1.0)]) for k, p in enumerate(q)]
            for k in range(1, 4): m.tri(MA, *((c[0], c[k], c[k + 1]) if sg < 0 else (c[0], c[k + 1], c[k])))
        for p, r in ((q[2], q[3]), (q[3], q[4])):
            n = np.cross(s, r - p); n /= np.linalg.norm(n); k = [(p - s * .45, iron(.1, .4)), (p + s * .45, iron(.2, .4)), (r + s * .45, iron(.2, .6)), (r - s * .45, iron(.1, .6))]; m.quad(MA, *[(x, n, w, [(0, 1.0)]) for x, w in k])
    for k, (r0, r1, a, b) in enumerate(pipes):
        lathe(m, MA, [(r0 + (r1 - r0) * t, a + (b - a) * t) for t in np.linspace(0, 1, 5)], seg, strip(k, (b - a) / 182), turn=.4 * k)
        if k: r2 = pipes[k - 1][1]; lathe(m, MA, [(r2 - .1, a - 1.0), (r2 + 1.0, a - .4), (r2 + 1.0, a + 2.6), (r0 + .5, a + 5.4), (r0 - .1, a + 5.6)], seg, turned)      # the collar where the next tube goes in
    rt = pipes[-1][1]; lathe(m, MA, [(rt - .1, 494), (rt + 1.6, 496.2), (rt + 1.8, 499), (rt + 1.3, 500.6), (1.2, 502)], seg, turned)      # truck, sheave between two cheeks
    for y in (-1.7, 1.1): box(m, MA, (rt, y, 496.6), (X0 + 2.2, y + .6, 501), iron)
    lathe(m, MA, [(.1, -1.0), (2.5, -1.0), (2.0, 0), (2.5, 1.0), (.1, 1.0)], 14, brass, at=(X0 - .4, 0, 498.6), lean=[[1, 0, 0], [0, 0, -1], [0, 1, 0]])
    f = 1.0 if kind == 'mast' else 1.25; lathe(m, MA, [(1.3 * f, 501.4), (1.2 * f, 503.2), (2.7 * f, 504), (2.7 * f, 505), (1.5 * f, 505.8), (1.9 * f, 507), (3.9 * f, 509.6), (4.7 * f, 512.6), (4.2 * f, 515.6), (2.4 * f, 518.4), (1.1 * f, 520.6), (.55 * f, 523), (.03, H)], 18, lambda u, v, p: brass(u, 1 - v), sharp=50)
    # cleat, the two parts of the halyard, the turns on the cleat, the spare rope hung over it
    zc = 58.0; p = pipes[0]; rc = p[0] + (p[1] - p[0]) * (zc - p[2]) / (p[3] - p[2]); xc = rc + 3.0
    box(m, MA, (rc - 1.2, -1.2, zc - 3.6), (xc, 1.2, zc + 3.6), iron); tube(m, MA, [(xc + .9 * (t * 2 - 1) ** 2, 0, zc + 9.5 * (t * 2 - 1)) for t in np.linspace(0, 1, 9)], 1.15, 8, taper=lambda t: 1.15 - .55 * abs(2 * t - 1), uv=iron)
    for y, x1 in ((.55, X0 + 1.7), (-.75, X0 - 2.9)):
        tube(m, RO, [(xc + .3 + (x1 - xc - .3) * t + 1.3 * math.sin(math.pi * t), y * (1 + .8 * math.sin(math.pi * t)), zc + 3 + (495.6 - zc) * t) for t in np.linspace(0, 1, 13)], .62, 6)
    for k in range(4):                                              # figures of eight
        tube(m, RO, [(xc + (1.6 + .28 * k) * math.cos(2 * a) ** 2 - .4 + .5 * math.sin(a), (1.7 + .25 * k) * math.sin(2 * a), zc + (5.2 + .35 * k) * math.cos(a)) for a in np.linspace(0, 2 * math.pi, 22, endpoint=False)], .62, 6, closed=True)
    for k in range(5):                                              # hanks
        w, d, y = 3.1 + .5 * math.sin(k * 2.1), 25 + 3.2 * math.sin(k * 1.7), -1.1 + .55 * k
        tube(m, RO, [(xc + .9 + .5 * math.sin(a * 3 + k) + .45 * (1 - math.cos(a)), y + w * math.sin(a), zc + 3 - d / 2 + d / 2 * math.cos(a)) for a in np.linspace(0, 2 * math.pi, 26, endpoint=False)], .62, 6, closed=True)
    return m


def hulls(kind):
    """convex pieces as point clouds"""
    ring = lambda r, z, n=8: [(r * math.cos(math.pi / 8 + 2 * math.pi * i / n), r * math.sin(math.pi / 8 + 2 * math.pi * i / n), z) for i in range(n)]
    p = PIPES[kind]; pole = ring(p[0][0], p[0][2]) + ring(p[1][0] + .4, p[1][2]) + ring(p[2][1], 502); return [ring(BASE_R, -20) + ring(BASE_R, BASE_H), ring(FOOT_R, BASE_H - 1) + ring(FOOT_R, 22), pole] if kind == 'mast' else [ring(17, -30) + ring(15.2, 1) + ring(10, 16), pole]


# ---------------------------------------------------------------- the cloth
def cloth(nu=42, nv=16):
    m = Mesh(); r = np.random.RandomState(4); us, vs = np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1); fray = np.interp(vs, np.linspace(0, 1, 9), r.uniform(-1.6, .5, 9)) / W
    def c(i, j, s): u, v = us[i] + (fray[j] if i == nu else 0), vs[j]; return (rest(u, v) + np.array([0, .12 * s, 0]), np.array([0, float(s), 0]), (us[i], 1 - v), weights(min(u, 1.0), v))
    for i in range(nu):
        for j in range(nv):
            for s in (1, -1):                                        # two sides, each drawn from its own: both are lit rightly
                q = [c(i, j, s), c(i + 1, j, s), c(i + 1, j + 1, s), c(i, j + 1, s)]; q = q if s < 0 else q[::-1]; m.quad(CL, *(q[1:] + q[:1] if (i + j) % 2 else q))
    h = HC / 2; tube(m, RO, [(X0 - .5, 0, z) for z in np.linspace(-h - 2.4, h + 2.4, 7)], .8, 6, bone=1)      # bolt rope and its three snap hooks
    for z in (-h - 1.6, 0, h + 1.6): tube(m, MA, [(X0 - .1 + 2.0 * math.cos(a), .9 * math.sin(a), z + 1.6 * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 12, endpoint=False)], .42, 5, bone=1, closed=True, uv=brass)
    return m


# ---------------------------------------------------------------- pictures
def grain(w, h, cx, cy, seed, oct=4, gain=.5):
    """noise 0..1 that repeats at the edges, cx by cy cells at first"""
    r = np.random.RandomState(seed); out = np.zeros((h, w)); g, tot = 1.0, 0.0
    for _ in range(oct):
        a = r.rand(cy, cx); y = (np.arange(h) + .5) / h * cy - .5; x = (np.arange(w) + .5) / w * cx - .5; out += g * ndimage.map_coordinates(a, np.meshgrid(y, x, indexing='ij'), order=3, mode='grid-wrap'); tot += g; g *= gain; cx *= 2; cy *= 2
        if max(cx / w, cy / h) > .6: break
    return np.clip((out / tot - .5) * 1.5 + .5, 0, 1)


def rgb(h): return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255.0


def lin(h): return rgb(h) ** 2.2


def mix(a, b, t): return a + (b - a) * np.asarray(t)[..., None]


def ramp(x, a, b): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def normal(hgt, k=1.0, wrap=True):
    """height in texels -> an OpenGL normal picture (green up), the way create/matkit.py makes them"""
    m = 'wrap' if wrap else 'nearest'; gx = ndimage.sobel(hgt, 1, mode=m) / 8 * k; gy = ndimage.sobel(hgt, 0, mode=m) / 8 * k; n = np.stack([-gx, gy, np.ones_like(gx)], -1); return n / np.linalg.norm(n, axis=-1, keepdims=True) * .5 + .5


def paint_mast(N=1024):
    """colour, normal, roughness, metal of the mast: two strips of painted steel, stone, black iron, brass, lead"""
    C = np.zeros((N, N, 3)); Z = np.zeros((N, N)); R = np.full((N, N), .8); M = np.zeros((N, N))
    def put(b, c, z, r, m=0.0): s = (slice(int(b[1] * N), int(b[3] * N)), slice(int(b[0] * N), int(b[2] * N))); C[s] = c; Z[s] = z; R[s] = r; M[s] = m
    w, h = N // 4, N
    for k, b in enumerate((LOW, UP)):                                # up the picture = up the mast
        up = 1 - (np.arange(h) + .5)[:, None] / h * np.ones((1, w)); big, mid, fine, run = grain(w, h, 2, 8, 20 + k), grain(w, h, 6, 26, 30 + k), grain(w, h, 40, 160, 40 + k, 2), grain(w, h, 26, 3, 50 + k, 3)
        c = mix(rgb('#595F55'), rgb('#6B7064'), big); c = mix(c, rgb('#7E8679'), ramp(mid, .55, .8) * .35); c = c * (.94 + .12 * fine[..., None]); c = mix(c, rgb('#3D443E'), ramp(run, .55, .85) * .35)
        foot = ramp(up, .30, .0) if k == 0 else ramp(up, .06, .0) * .8; q = mid * .55 + fine * .30 + big * .15 + .16 * foot; chip = ramp(q, .665, .69); rim = ramp(q, .64, .665) - chip
        rust = mix(rgb('#4F3324'), rgb('#74503A'), fine); streak = ramp(ndimage.uniform_filter1d(chip, int(h * .09), axis=0, origin=int(h * .04), mode='wrap'), .02, .5) * (.4 + .6 * run)
        c = mix(c, rgb('#6E5844'), np.clip(streak, 0, 1) * .55); c = mix(c, rgb('#9AA094'), np.clip(rim, 0, 1) * .5); c = mix(c, rust, chip); c = mix(c, rgb('#5E5341'), foot ** 2 * .45 * (k == 0)); put(b, c, 1.2 * fine - 2.2 * chip + .8 * big, np.clip(.52 + .12 * fine + .32 * chip + .1 * foot, 0, 1))
    w = h = N // 2; big, mid, fine = grain(w, h, 4, 4, 60), grain(w, h, 14, 14, 61), grain(w, h, 90, 90, 62, 2); c = mix(rgb('#77736A'), rgb('#969183'), mid); c = mix(c, rgb('#5D5C52'), ramp(big, .5, .85) * .5); c = c * (.86 + .28 * fine[..., None])
    moss = ramp(big * .6 + mid * .4, .58, .72); c = mix(c, rgb('#565B3B'), moss * .55); c = mix(c, rgb('#A9A78F'), ramp(grain(w, h, 20, 20, 63), .74, .8) * .55); put(STONE, c, 5 * mid + 3.5 * fine + 2 * moss, .9 + .06 * fine)
    w = h = N // 4; big, fine = grain(w, h, 4, 4, 70), grain(w, h, 50, 50, 71, 2); ru = ramp(big * .6 + fine * .4, .56, .66); put(IRON, mix(mix(rgb('#2A2C2B'), rgb('#3B3D3A'), fine), rgb('#5E4230'), ru * .7), .8 * fine + .5 * ru, .58 + .3 * ru)
    big, fine = grain(w, h, 5, 5, 80), grain(w, h, 40, 40, 81, 2); ta = ramp(big, .4, .75); put(BRASS, mix(mix(rgb('#A98645'), rgb('#C2A05C'), fine), rgb('#5F6A48'), ta * .6), 1.0 * fine, .36 + .3 * ta, 1 - .55 * ta)
    w, h = N // 2, N // 4; big, fine = grain(w, h, 8, 4, 90), grain(w, h, 60, 30, 91, 2); put(LEAD, mix(rgb('#5B6166'), rgb('#7C8286'), big) * (.92 + .16 * fine[..., None]), 2.5 * big + fine, .62 + .2 * big); return C, normal(Z, .8, False), R, M


def paint_rope(N=128):
    """a laid rope of three strands: x round it, y along it, repeats both ways"""
    y, x = np.mgrid[0:N, 0:N] / N; d = np.sin(np.pi * ((x + y) * 3 % 1)) ** .6; f = grain(N, N, 40, 12, 7, 2); return mix(rgb('#5B4C36'), rgb('#A8956F'), d) * (.85 + .3 * f[..., None]), normal(9 * d + 2 * f), np.full((N, N), .93)


FW, FH = 1024, 512
SAND, UMBER, OLIVE, BONE, LINEN, SLATE = '#BE9E63', '#3B2A20', '#5A5C38', '#E4DDC4', '#D3D2CA', '#62686B'


def designs(ss=2):
    """the three cloths as flat colour, hoist on the left. Shapes of 40 u and more carry 1,500 u; the small badges (a gate tower, a bridge with two arches) are for the man beside the mast"""
    k, w, r = FH * ss, FW * ss, W / HC; X, Y = (lambda x: x * w / r), (lambda y: y * k); P = lambda L: [(X(x), Y(y)) for x, y in L]; D = {}
    im = Image.new('RGB', (w, k), SLATE); d = ImageDraw.Draw(im); b = .105; d.rectangle((X(b), Y(b), X(r - b), Y(1 - b)), fill=LINEN); D['n'] = im
    im = Image.new('RGB', (w, k), SAND); d = ImageDraw.Draw(im); c = r / 2; d.polygon(P([(c - .66, .5), (c, .055), (c + .66, .5), (c, .945)]), fill=UMBER); t = lambda x0, y0, x1, y1, f=SAND: d.rectangle((X(c + x0), Y(y0), X(c + x1), Y(y1)), fill=f)
    t(-.135, .36, .135, .70); t(-.175, .30, .175, .375); [t(x - .03, .245, x + .03, .31) for x in (-.145, -.048, .048, .145)]; t(-.20, .70, .20, .745)
    d.pieslice((X(c - .062), Y(.52), X(c + .062), Y(.644)), 180, 360, fill=UMBER); t(-.062, .58, .062, .70, UMBER); t(-.09, .43, -.05, .49, UMBER); t(.05, .43, .09, .49, UMBER); D['e'] = im
    im = Image.new('RGB', (w, k), OLIVE); d = ImageDraw.Draw(im); q = lambda x0, y0, x1, y1, f=BONE: d.rectangle((X(x0), Y(y0), X(x1), Y(y1)), fill=f)
    for x in (.33, .80): d.polygon(P([(x, 0), (x + .24, 0), (x + .74, .5), (x + .24, 1), (x, 1), (x + .50, .5)]), fill=BONE)
    q(.10, .405, .50, .60)
    for x in (.205, .395): d.pieslice((X(x - .068), Y(.47), X(x + .068), Y(.606)), 180, 360, fill=OLIVE); q(x - .068, .538, x + .068, .605, OLIVE)
    q(.065, .385, .535, .43); q(.085, .635, .515, .652); q(.12, .672, .48, .689); D['w'] = im; return {n: np.asarray(i.resize((FW, FH), Image.LANCZOS), float) / 255 for n, i in D.items()}


def weave():
    """height (texels), wear, dirt, stitches, hems of the cloth: all three share them"""
    y, x = np.mgrid[0:FH, 0:FW].astype(float); u, v = (x + .5) / FW * W, (y + .5) / FH * HC; Z = .22 * grain(FW, FH, 512, 256, 3, 1) + 1.1 * grain(FW, FH, 24, 14, 5, 3); st = np.zeros((FH, FW)); e = np.minimum(np.minimum(v, HC - v), W - u)
    hem = (e < 2.6) | (u < 5.2); Z += ndimage.gaussian_filter(hem.astype(float), .8)
    for s in (HC / 3, 2 * HC / 3): Z += .9 * np.exp(-((v - s) / .55) ** 2); st += (np.abs(np.abs(v - s) - .9) < .13) * ((u % 1.3) < .85)                     # sewn of three breadths
    st += (np.abs(e - 2.2) < .13) * (((u + v) % 1.3) < .85) * (u > 5.2) + (np.abs(u - 4.7) < .13) * ((v % 1.3) < .85)
    for a in (.27, .52, .76): Z -= .8 * np.exp(-((u - W * a) / .8) ** 2)                                                                                   # the folds it was stored in
    Z -= .8 * np.exp(-((v - HC * .5) / .8) ** 2) + .7 * np.clip(st, 0, 1); edge = np.exp(-(W - u) / 26) * .75 + np.exp(-(HC - v) / 10) * .3 + np.exp(-v / 9) * .15; wear = np.clip(edge * (.45 + grain(FW, FH, 10, 6, 8, 4)) + ramp(grain(FW, FH, 10, 6, 9, 4), .62, .9) * .3, 0, 1)
    dirt = ramp(grain(FW, FH, 7, 4, 13, 5), .56, .85) * .5 + np.exp(-(W - u) / 14) * ramp(grain(FW, FH, 30, 40, 14, 3), .4, .8) * .8; return Z, wear, np.clip(dirt, 0, 1), np.clip(st, 0, 1), hem


def paint_cloth():
    Z, wear, dirt, st, hem = weave(); f = grain(FW, FH, 380, 190, 21, 1); big = grain(FW, FH, 12, 7, 22, 4); out = {}
    for n, c in designs().items():
        g = c @ np.array([.3, .59, .11]); c = c * (.93 + .08 * f[..., None] + .10 * (big[..., None] - .5)); c = mix(c, (g * .55 + .30)[..., None] * np.array([1.02, 1.0, .93]), wear * .34); c = mix(c, rgb('#4F4636'), dirt * .22)
        c = c * (1 - .10 * hem[..., None]); out[n] = np.clip(mix(c, c * .55 + .18, st * .6), 0, 1)
    p = (slice(int(FH * .70), int(FH * .86)), slice(int(FW * .845), int(FW * .925))); out['w'][p] = np.clip(out['w'][p] * np.array([1.12, 1.08, 1.18]) + .03, 0, 1)      # a patch, not quite the right green
    return out, normal(Z, 1.0, False), .86 + .09 * f


# ---------------------------------------------------------------- files
NODES = ['nodes', '0 "root" -1', '1 "flag" 0'] + ['%d "cloth_%d_%d" 1' % (k + 2, i, j) for k, (i, j) in enumerate(BONES)] + ['end']


def smd(path, m, nodes, bones=()):
    f = lambda p: ' '.join('%.4f' % x for x in A @ np.asarray(p, float)); L = ['version 1'] + nodes + ['skeleton', 'time 0'] + ['%d %s 0 0 0' % (k, f(p)) for k, p in [(0, (0, 0, 0)), *bones]] + ['end', 'triangles']
    for mat, t in m.tris:
        L.append(mat)
        for p, n, uv, w in t: L.append('0 %s %s %.5f %.5f %d %s' % (f(p), f(n), uv[0], 1 - uv[1], len(w), ' '.join('%d %.5f' % q for q in w)))
    with open(path, 'w', newline='\n') as o: o.write('\n'.join(L) + '\nend\n')


def fly_smd(path, X, E):
    L = ['version 1'] + NODES + ['skeleton']
    for f in range(len(X)):
        L += ['time %d' % f, '0 0 0 0 0 0 0', '1 0 0 0 0 0 0'] + ['%d %.3f %.3f %.3f %.5f %.5f %.5f' % (k + 2, *(A @ X[f, k]), *E[f, k]) for k in range(len(BONES))]
    with open(path, 'w', newline='\n') as o: o.write('\n'.join(L) + '\nend\n')


def anim_list(name, file):
    """as anim_block of projects/monsoon-cs2/tools/mv_flag_anim.py writes it"""
    keys = [('name', '"%s"' % name), ('is_default_idle_anim', 'false'), ('activity_name', '""'), ('activity_weight', '1'), ('weight_list_name', '""'), ('fade_in_time', '0.30'), ('fade_out_time', '0.30'), ('looping', 'true')]
    keys += [(k, 'false') for k in ('delta', 'worldSpace', 'hidden', 'anim_markup_ordered', 'disable_compression', 'animgraph_additive', 'delete_from_compiled_model')]
    keys += [('source_filename', '"%s"' % file), ('import_bone_scales', 'false'), ('start_frame', '-1'), ('end_frame', '-1'), ('framerate', '-1.0'), ('reverse', 'false'), ('additional_anim_files', '[  ]')]
    return '\t\t\t{\n\t\t\t\t_class = "AnimationList"\n\t\t\t\tchildren =\n\t\t\t\t[\n\t\t\t\t\t{\n\t\t\t\t\t\t_class = "AnimFile"\n%s\t\t\t\t\t},\n\t\t\t\t]\n\t\t\t\tdefault_root_bone_name = ""\n\t\t\t},\n' % ''.join('\t\t\t\t\t\t%s = %s\n' % q for q in keys)


def skin_group(name, a, b): return '\t\t\t\t\t{\n\t\t\t\t\t\t_class = "MaterialGroup"\n\t\t\t\t\t\tname = "%s"\n\t\t\t\t\t\tremaps =\n\t\t\t\t\t\t[\n\t\t\t\t\t\t\t{\n\t\t\t\t\t\t\t\tfrom = "%s"\n\t\t\t\t\t\t\t\tto = "%s"\n\t\t\t\t\t\t\t},\n\t\t\t\t\t\t]\n\t\t\t\t\t},\n' % (name, a, b)


def write_pictures(out):
    d = '%s/%s' % (out, MAT); os.makedirs(d, exist_ok=True); note = 'mg_coldfront flags (tools/flag_models.py, AI-generated for skink52)'
    def save(a, n): Image.fromarray(modelio.to8(a)).save('%s/%s.png' % (d, n), optimize=True); return '%s/%s.png' % (MAT, n)
    def vmat(n, surf, **t): modelio.write_vmat(out, '%s/%s.vmat' % (MAT, n), dict(t, ao=white), note, extra=['SystemAttributes', '{', '\tPhysicsSurfaceProperties "%s"' % surf, '}'])
    white = save(np.ones((4, 4)), 'cf_flag_white_ao'); C, N, R, M = paint_mast(); vmat('cf_flag_mast', 'metal', color=save(C, 'cf_flag_mast_color'), normal=save(N, 'cf_flag_mast_normal'), rough=save(R, 'cf_flag_mast_rough'), metal=save(M, 'cf_flag_mast_metal'))
    C, N, R = paint_rope(); vmat('cf_flag_rope', 'cloth', color=save(C, 'cf_flag_rope_color'), normal=save(N, 'cf_flag_rope_normal'), rough=save(R, 'cf_flag_rope_rough')); K, N, R = paint_cloth(); nrm, rgh = save(N, 'cf_flag_cloth_normal'), save(R, 'cf_flag_cloth_rough')
    for n, c in K.items(): vmat('cf_flag_cloth_' + n, 'cloth', color=save(c, 'cf_flag_cloth_%s_color' % n), normal=nrm, rough=rgh)


def write_models(out):
    d = '%s/%s' % (out, REL); os.makedirs(d + '/anims', exist_ok=True); info = {}; path = lambda n: '%s/%s.vmat' % (MAT, n)
    for kind in ('mast', 'roof'):
        n = 'cf_flag_' + kind; m = mast(kind); smd('%s/%s_lod0.smd' % (d, n), m, ['nodes', '0 "root" -1', 'end']); hl = hulls(kind)
        for k, h in enumerate(hl): modelio.write_hull_smd('%s/%s_hull%d.smd' % (d, n, k), [h])
        t = modelio.vmdl_text(n, REL, [n + '_lod0'], [(q + '.vmat', path(q)) for q in (MA, RO)], ['%s_hull%d' % (n, k) for k in range(len(hl))], surface='metal', archetype='', entity='prop_dynamic')
        if kind == 'mast': t = t.replace('surface_prop = "metal"', 'surface_prop = "concrete"', 2)
        with open('%s/%s.vmdl' % (d, n), 'w', newline='\n') as o: o.write(t)
        info[n] = len(m.tris)
    t0 = time.time(); P = simulate(); iu, iv = [np.round(np.linspace(0, s - 1, b)).astype(int) for s, b in ((P.shape[1], BU), (P.shape[2], BV))]; R = axes(P)[:, iu][:, :, iv].reshape(len(P), -1, 3, 3); X = (P[:, iu][:, :, iv] + np.array([X0, 0, -HC / 2])).reshape(len(P), -1, 3)
    E = np.unwrap(euler(A @ R @ A.T), axis=0); np.save(os.path.dirname(out) + '/wind.npy', P.astype(np.float32)); step = np.linalg.norm(np.diff(P, axis=0), axis=-1); seam = np.linalg.norm(P[0] - P[-1], axis=-1)
    print('wind: %d frames in %.0f s; a point moves %.1f u a frame at most, %.1f over the seam of the loop; fly end sinks %.0f..%.0f, sways %.0f..%.0f u' % (len(P), time.time() - t0, step.max(), seam.max(), (P[:, -1, -1, 2] - HC).min(), (P[:, -1, -1, 2] - HC).max(), P[..., 1].min(), P[..., 1].max()))
    m = cloth(); smd(d + '/cf_flag_cloth_lod0.smd', m, NODES, [(1, (0, 0, 0))] + [(k + 2, rest(i / (BU - 1), j / (BV - 1))) for k, (i, j) in enumerate(BONES)]); fly_smd(d + '/anims/fly.smd', X, E)
    base = path('cf_flag_cloth_n'); t = modelio.vmdl_text('cf_flag_cloth', REL, ['cf_flag_cloth_lod0'], [(CL + '.vmat', base), (RO + '.vmat', path(RO)), (MA + '.vmat', path(MA))], [], archetype='animated_model', entity='prop_dynamic')
    q = 'global_default_material = ""\n\t\t\t\t\t},\n'; i = t.index(q) + len(q); t = t[:i] + skin_group('east', base, path('cf_flag_cloth_e')) + skin_group('west', base, path('cf_flag_cloth_w')) + t[i:]; i = t.index('\t\t]\n\t\tmodel_archetype'); t = t[:i] + anim_list('fly', REL + '/anims/fly.smd') + t[i:]
    with open(d + '/cf_flag_cloth.vmdl', 'w', newline='\n') as o: o.write(t)
    info['cf_flag_cloth'] = len(m.tris); print('triangles:', info)


# ---------------------------------------------------------------- reading it back
def read_smd(path):
    """-> frames (n, bones, 6), triangles in model space: mats, P, N, UV (v down), B and W (four bones and weights)"""
    L = open(path).read().split('\n'); i = L.index('skeleton') + 1; fr = []
    while L[i] != 'end':
        if L[i].startswith('time'): fr.append([])
        else: fr[-1].append([float(x) for x in L[i].split()[1:]])
        i += 1
    F = np.array(fr); F[..., :3] = F[..., :3] @ A; out = dict(frames=F)
    if 'triangles' in L:
        i = L.index('triangles') + 1; mats, C, B, Q = [], [], [], []
        while L[i] != 'end':
            mats.append(L[i])
            for l in L[i + 1:i + 4]: c = l.split(); n = int(c[9]); C.append([float(x) for x in c[1:9]]); B.append([int(x) for x in c[10:10 + 2 * n:2]] + [0] * (4 - n)); Q.append([float(x) for x in c[11:11 + 2 * n:2]] + [0.0] * (4 - n))
            i += 4
        C = np.array(C); out.update(mats=np.array(mats), P=(C[:, :3] @ A).reshape(-1, 3, 3), N=(C[:, 3:6] @ A).reshape(-1, 3, 3), UV=np.stack([C[:, 6], 1 - C[:, 7]], -1).reshape(-1, 3, 2), B=np.array(B).reshape(-1, 3, 4), W=np.array(Q).reshape(-1, 3, 4))
    return out


def rot(e):
    x, y, z = np.moveaxis(np.asarray(e), -1, 0); c, s = np.cos, np.sin; o, l = np.zeros_like(x), np.ones_like(x); M = lambda *q: np.stack([np.stack(q[k:k + 3], -1) for k in (0, 3, 6)], -2)
    return M(c(z), -s(z), o, s(z), c(z), o, o, o, l) @ M(c(y), o, s(y), o, l, o, -s(y), o, c(y)) @ M(l, o, o, o, c(x), -s(x), o, s(x), c(x))


def posed(mesh, anim, f):
    """the cloth's corners and normals in one frame of the written sequence"""
    F = anim['frames'][f]; R = A.T @ rot(F[:, 3:]) @ A; bind = mesh['frames'][0][:, :3]; b, w = mesh['B'], mesh['W'][..., None]
    P = sum(w[:, :, k] * (np.einsum('tcij,tcj->tci', R[b[:, :, k]], mesh['P'] - bind[b[:, :, k]]) + F[b[:, :, k], :3]) for k in range(4)); N = sum(w[:, :, k] * np.einsum('tcij,tcj->tci', R[b[:, :, k]], mesh['N']) for k in range(4)); return P, N / np.linalg.norm(N, axis=-1, keepdims=True)


def test(out):
    """what can be known without CS2: files there, names meet, the skinned cloth lies on the simulated one, faces look outwards, the script's numbers are ours"""
    d = '%s/%s' % (out, REL); bad = []
    def ok(c, t): print('  %-4s %s' % ('ok' if c else 'FAIL', t)); c or bad.append(t)
    for n in ('cf_flag_mast', 'cf_flag_roof', 'cf_flag_cloth'):
        t = open('%s/%s.vmdl' % (d, n)).read(); q = re.findall(r'"((?:models|materials)/[^"]+)"', t); miss = [x for x in q if not os.path.exists(out + '/' + x)]; ok(not miss and t.count('{') == t.count('}') and t.count('[') == t.count(']'), '%s.vmdl: %d names, missing %s' % (n, len(q), miss))
        m = read_smd('%s/%s_lod0.smd' % (d, n)); g = np.cross(m['P'][:, 1] - m['P'][:, 0], m['P'][:, 2] - m['P'][:, 0]); s = (g * m['N'].mean(1)).sum(-1); want = {x[:-5] for x in re.findall(r'from = "([a-z_]+\.vmat)"', t)}
        ok((s > 0).all(), '%s: %d triangles, %d look the wrong way; bounds %s .. %s' % (n, len(g), (s <= 0).sum(), m['P'].min((0, 1)).round(1), m['P'].max((0, 1)).round(1))); ok(set(m['mats']) == want, '%s: materials %s' % (n, sorted(want)))
        a = m['UV'][m['mats'] != RO]; ok(a.min() >= 0 and a.max() <= 1, '%s: uv in the picture, %.3f .. %.3f' % (n, a.min(), a.max())); ok(np.allclose(m['W'].sum(-1), 1, atol=1e-3), '%s: weights add up' % n)
    for q in sorted(os.listdir('%s/%s' % (out, MAT))):
        if q.endswith('.png'): w, h = Image.open('%s/%s/%s' % (out, MAT, q)).size; w & (w - 1) or h & (h - 1) and ok(False, q + ' no power of two')
        else: miss = [x for x in re.findall(r'"(materials/[^"]+)"', open('%s/%s/%s' % (out, MAT, q)).read()) if not os.path.exists(out + '/' + x)]; ok(not miss, '%s: missing %s' % (q, miss))
    m, a = read_smd(d + '/cf_flag_cloth_lod0.smd'), read_smd(d + '/anims/fly.smd'); P = np.load(os.path.dirname(out) + '/wind.npy') + np.array([X0, 0, -HC / 2]); far = []; sel = m['mats'] == CL; lo, sway = 1e9, 0
    U = np.clip((m['P'][sel][..., 0] - X0) / W, 0, 1) * (P.shape[1] - 1); V = (m['P'][sel][..., 2] / HC + .5) * (P.shape[2] - 1)
    for f in range(0, len(P), 5):
        q = posed(m, a, f)[0][sel]; lo = min(lo, q[..., 2].min()); sway = max(sway, np.abs(q[..., 1]).max()); far.append(np.linalg.norm(q - np.stack([ndimage.map_coordinates(P[f, ..., k], [U, V], order=1, mode='nearest') for k in range(3)], -1), axis=-1))
    far = np.array(far); ok(far.max() < FIT, 'the skinned cloth lies on the simulated one: mean %.2f u, 99 %% %.1f, worst %.1f' % (far.mean(), np.percentile(far, 99), far.max())); Q = rot(a['frames'][..., 3:]); g = np.arccos(np.clip((np.einsum('fbij,fbij->fb', Q, np.roll(Q, -1, 0)) - 1) / 2, -1, 1))
    ok(g.max() < 1.3, 'no bone turns over: %.2f rad a frame at most, %.2f over the seam' % (g[:-1].max(), g[-1].max()))
    ok((TOP - TRAVEL + lo) * .876 > 128, 'at its lowest the cloth hangs %.0f u over the ground, %.0f at scale 0.876; sways %.0f u' % (TOP - TRAVEL + lo, (TOP - TRAVEL + lo) * .876, sway)); ok(TOP + HC / 2 + 4 < 497, 'hoisted it stays under the truck')
    g = re.search(r'CLOTH: \{ TOP: (\d+), TRAVEL: (\d+)', open(HERE + '/../src/02_cfg_game.js', encoding='utf8').read()); ok(bool(g) and (float(g[1]), float(g[2])) == (TOP, TRAVEL), 'CONFIG.FLAGS.CLOTH says the same'); print('FAILED: %d' % len(bad) if bad else 'all good'); return not bad


# ---------------------------------------------------------------- pictures of it, processor only
SUN = np.array([math.cos(math.radians(38)) * math.cos(math.radians(130)), math.cos(math.radians(38)) * math.sin(math.radians(130)), math.sin(math.radians(38))])      # data/layout_blockout.json light.sun
GROUND = grain(256, 256, 24, 24, 5, 4)


def raster(S, z, w, h, cull):
    """S (n, 3, 2) in pixels, z (n, 3), larger = nearer -> depth, triangle number, its three shares per pixel"""
    zb = np.zeros((h, w)); ids = np.full((h, w), -1); B = np.zeros((h, w, 3)); lo = np.floor(S.min(1)).astype(int); hi = np.ceil(S.max(1)).astype(int); a, b, c = S[:, 0], S[:, 1], S[:, 2]; ar = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (c[:, 0] - a[:, 0]) * (b[:, 1] - a[:, 1])
    see = (hi[:, 0] >= 0) & (hi[:, 1] >= 0) & (lo[:, 0] < w) & (lo[:, 1] < h) & (z.min(1) > 0) & ((ar < -1e-9) if cull else (np.abs(ar) > 1e-9))
    for t in np.nonzero(see)[0]:
        x0, y0, x1, y1 = max(lo[t, 0], 0), max(lo[t, 1], 0), min(hi[t, 0] + 1, w), min(hi[t, 1] + 1, h)
        if x1 <= x0 or y1 <= y0: continue
        X, Y = np.arange(x0, x1)[None] + .5 - a[t, 0], np.arange(y0, y1)[:, None] + .5 - a[t, 1]; bx, by = b[t] - a[t]; cx, cy = c[t] - a[t]; w1 = (X * cy - cx * Y) / ar[t]; w2 = (bx * Y - X * by) / ar[t]; w0 = 1 - w1 - w2
        q = w0 * z[t, 0] + w1 * z[t, 1] + w2 * z[t, 2]; s = zb[y0:y1, x0:x1]; m = (w0 >= 0) & (w1 >= 0) & (w2 >= 0) & (q > s)
        if m.any(): s[m] = q[m]; ids[y0:y1, x0:x1][m] = t; B[y0:y1, x0:x1][m] = np.stack([w0, w1, w2], -1)[m]
    return zb, ids, B


class View:
    """triangles with pictures on them -> an image: sun with a shadow map, light of the sky and the ground, a grey day"""
    def __init__(self, out, floor=True): self.out, self.floor, self.T, self.tex = out, floor, [], {}

    def add(self, m, at=(0, 0, 0), k=1.0, skin='n', P=None, N=None): self.T.append(((m['P'] if P is None else P) * k + np.array(at, float), m['N'] if N is None else N, m['UV'], np.array(['cf_flag_cloth_' + skin if q == CL else q for q in m['mats']])))

    def pic(self, mat, kind):
        if (mat, kind) not in self.tex:
            g = re.search(r'Texture%s "([^"]+)"' % kind, open('%s/%s/%s.vmat' % (self.out, MAT, mat)).read()); a = np.asarray(Image.open(self.out + '/' + g[1]), float) / 255 if g else np.zeros((1, 1)); L = [a if a.ndim == 3 else a[..., None]]
            while min(L[-1].shape[:2]) > 4: q = L[-1]; L.append((q[::2, ::2] + q[1::2, ::2] + q[::2, 1::2] + q[1::2, 1::2]) / 4)
            self.tex[mat, kind] = L
        return self.tex[mat, kind]

    def shoot(self, eye, at, size=(960, 540), fov=50.0, ss=2, sky=('#9FA8AC', '#B9C0C2'), fog=.0):
        P, N, UV, M = [np.concatenate([t[k] for t in self.T]) for k in range(4)]; w, h = size[0] * ss, size[1] * ss; eye, at = np.array(eye, float), np.array(at, float); f = at - eye; f /= np.linalg.norm(f); r = np.cross(f, (0, 0, 1.0)); r /= np.linalg.norm(r); u = np.cross(r, f); fl = w / 2 / math.tan(math.radians(fov) / 2)
        V = np.stack([(P - eye) @ r, (P - eye) @ u, (P - eye) @ f], -1); z = 1 / np.where(V[..., 2] > 4, V[..., 2], -1.0); S = np.stack([w / 2 + V[..., 0] * fl * z, h / 2 - V[..., 1] * fl * z], -1); _, ids, B = raster(S, z, w, h, True)
        sx = np.cross(SUN, (0, 0, 1.0)); sx /= np.linalg.norm(sx); sy = np.cross(sx, SUN); Q = np.stack([P @ sx, P @ sy, P @ SUN], -1); lo, hi = Q.min((0, 1)), Q.max((0, 1)); n = 1400; kk = n / max(hi[0] - lo[0], hi[1] - lo[1]); zs, _, _ = raster((Q[..., :2] - lo[:2]) * kk, Q[..., 2] - lo[2] + 1, n, n, False)
        def lit(p):
            i, j, zz = (p @ sx - lo[0]) * kk, (p @ sy - lo[1]) * kk, p @ SUN - lo[2] + 1; s = 0
            for a in (-1.2, 0, 1.2):
                for b in (-1.2, 0, 1.2): x, y = np.floor(i + a).astype(int), np.floor(j + b).astype(int); s = s + np.where((x >= 0) & (y >= 0) & (x < n) & (y < n), zs[np.clip(y, 0, n - 1), np.clip(x, 0, n - 1)] < zz + 2.2, 1.0)
            return s / 9
        yy = ((np.arange(h) + .5) / h)[:, None, None]; img = np.repeat(lin(sky[0]) * (1 - yy) + lin(sky[1]) * yy, w, 1)
        if self.floor:
            X, Y = np.meshgrid(np.arange(w) + .5, np.arange(h) + .5); D = f + ((X - w / 2) / fl)[..., None] * r - ((Y - h / 2) / fl)[..., None] * u; g = D[..., 2] < -1e-3; tg = -eye[2] / D[g][:, 2]; G = eye + D[g] * tg[:, None]
            c = lin('#4B4A3C') * (.75 + .5 * ndimage.map_coordinates(GROUND, [G[:, 1] / 3 % 256, G[:, 0] / 3 % 256], order=1, mode='grid-wrap'))[:, None]; far = (1 - np.exp(-tg / 3800))[:, None]; img[g] = c * (.55 + .75 * lit(G)[:, None]) * (1 - far) + lin(sky[1]) * .75 * far
        hit = ids >= 0; t = ids[hit]; b = B[hit] * z[t]; b /= b.sum(1, keepdims=True); p, nn, uv = [np.einsum('nk,nkj->nj', b, q[t]) for q in (P, N, UV)]; nn /= np.linalg.norm(nn, axis=1, keepdims=True); dist = np.linalg.norm(p - eye, axis=1); val = {k: np.zeros((len(t), c)) for k, c in (('Color', 3), ('Normal', 3), ('Roughness', 1), ('Metalness', 1))}
        e1, e2 = P[t, 1] - P[t, 0], P[t, 2] - P[t, 0]; d1, d2 = UV[t, 1] - UV[t, 0], UV[t, 2] - UV[t, 0]; det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]; det = np.where(np.abs(det) < 1e-12, 1e-12, det)[:, None]; tu = (e1 * d2[:, 1:] - e2 * d1[:, 1:]) / det; tv = -(e2 * d1[:, :1] - e1 * d2[:, :1]) / det; per = np.maximum(np.linalg.norm(tu, axis=1), 1e-6)
        for m in np.unique(M[t]):
            s = np.nonzero(M[t] == m)[0]
            for kind, o in val.items():
                L = self.pic(m, kind); lv = np.clip(np.round(np.log2(np.maximum(dist[s] / fl / per[s] * L[0].shape[1], 1))).astype(int), 0, len(L) - 1); c = np.mod(uv[s], 1) if m == RO else uv[s]
                for l in np.unique(lv):
                    a, k = L[l], lv == l
                    for q in range(o.shape[1]): o[s[k], q] = ndimage.map_coordinates(a[..., min(q, a.shape[2] - 1)], [c[k, 1] * a.shape[0] - .5, c[k, 0] * a.shape[1] - .5], order=1, mode='nearest')
        for q in (tu, tv): q -= nn * (q * nn).sum(1, keepdims=True); q /= np.linalg.norm(q, axis=1, keepdims=True) + 1e-9
        nm = val['Normal'] * 2 - 1; n2 = tu * nm[:, :1] + tv * nm[:, 1:2] + nn * nm[:, 2:]; n2 /= np.linalg.norm(n2, axis=1, keepdims=True); v = (eye - p) / dist[:, None]; hv = SUN + v; hv /= np.linalg.norm(hv, axis=1, keepdims=True); nl = (np.clip(n2 @ SUN, 0, 1) * lit(p + nn * 1.5))[:, None]
        al = np.clip(val['Roughness'], .08, 1) ** 2; nh = np.clip((n2 * hv).sum(1), 0, 1)[:, None]; gl = np.minimum(al ** 2 / (math.pi * (nh ** 2 * (al ** 2 - 1) + 1) ** 2) * .25, 4); me = val['Metalness']; base = np.clip(val['Color'], 0, 1) ** 2.2; up = n2[:, 2:]; dome = lin('#B9C3C8')
        c = base * (1 - me) * (nl * rgb('#FFF1DC') * 1.05 + (dome * (.62 + .38 * up) + lin('#5A5444') * (.3 - .3 * up)) * 1.15) + (.04 + (base - .04) * me) * nl * gl + base * me * .9 * (.6 + .4 * up) * dome; img[hit] = c * (1 - fog) + lin('#A9B3B7') * fog
        return Image.fromarray((np.clip(img * 1.12, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)).resize(size, Image.LANCZOS)


def preview(out, jpg):
    d = '%s/%s' % (out, REL); m = {k: read_smd('%s/cf_flag_%s_lod0.smd' % (d, k)) for k in ('mast', 'roof', 'cloth')}; an = read_smd(d + '/anims/fly.smd'); nf = len(an['frames'])
    def flag(V, at, skin, k, f, kind='mast', size=1.0): V.add(m[kind], at, size); P, N = posed(m['cloth'], an, f % nf); V.add(m['cloth'], (at[0], at[1], at[2] + (TOP - TRAVEL + k * TRAVEL) * size), size, skin, P, N); return V
    man = Mesh(); [box(man, MA, a, b, iron) for a, b in (((-5, -9, 0), (5, 9, 54)), ((-4, -4, 56), (4, 4, 72)))]; g = lambda k: np.array([[c[k] for c in t] for _, t in man.tris], float); man = dict(P=g(0), N=g(1), UV=g(2), mats=np.array([MA] * len(man.tris)))
    S = Image.new('RGB', (1920, 2060), '#22262A'); dr = ImageDraw.Draw(S)
    try: ft = ImageFont.truetype('arial.ttf', 20)
    except OSError: ft = ImageFont.load_default()
    def put(im, x, y, t): S.paste(im, (x, y)); dr.rectangle((x, y, x + 12 + dr.textlength(t, font=ft), y + 28), fill='#22262A'); dr.text((x + 5, y + 3), t, fill='#E8E6DC', font=ft)
    V = View(out); [flag(V, (i * 330, 0, 0), s, k, f) for i, (s, k, f) in enumerate((('w', 1, 20), ('e', .5, 75), ('n', 0, 120)))]; V.add(man, (-70, -40, 0)); put(V.shoot((420, -900, 210), (420, 0, 268), (1920, 900), 62), 0, 0, 'West at the top, East half way, free and low (scale 1; the block at the left is a man, 72 u)')
    for i, (s, f) in enumerate((('w', 90), ('e', 5), ('n', 60))): put(flag(View(out), (0, 0, 0), s, 0, f).shoot((50, 250, 190), (98, 0, 236), (640, 420), 56), 640 * i, 900, ('West', 'East', 'free')[i] + ', close')
    for i, (s, f, bg) in enumerate((('w', 40, '#5E6A64'), ('e', 110, '#A9B2B6'), ('n', 10, '#5E6A64'))):      # as large as a 1080p screen shows it (106 degrees across), then enlarged
        q = flag(View(out, False), (0, 0, 0), s, 1, f).shoot((500, -1414, 64), (70, 0, 420), (213, 140), 2 * math.degrees(math.atan(106.5 / 960 * math.tan(math.radians(53)))), sky=(bg, bg), fog=.22); put(q.resize((640, 420), Image.NEAREST), 640 * i, 1320, '1,500 u away, 3 times enlarged (right: true size)'); S.paste(q, (640 * i + 427, 1600))
    put(flag(View(out, False), (0, 0, 0), 'e', 1, 30, 'roof', .55).shoot((120, -330, 40), (45, 0, 150), (480, 320), 54), 0, 1740, 'roof mast, scale 0.55'); V = flag(View(out), (0, 0, 0), 'n', 1, 0); put(V.shoot((52, -58, 66), (2, 0, 36), (480, 320), 56), 480, 1740, 'foot, cleat, rope'); put(V.shoot((70, -80, 470), (6, 0, 494), (480, 320), 46), 960, 1740, 'finial, truck, hoist')
    put(flag(View(out), (0, 0, 0), 'w', 1, 64).shoot((-60, -260, 300), (95, 0, 430), (480, 320), 50), 1440, 1740, 'the other side'); os.makedirs(os.path.dirname(os.path.abspath(jpg)), exist_ok=True); S.save(jpg, quality=92); print('->', jpg)


if __name__ == '__main__':
    a = sys.argv[1:]; jpg = a.pop(a.index('--preview') + 1) if '--preview' in a else None; skins = '--skins' in a; a = [q for q in a if not q.startswith('--')]; out = os.path.abspath(a[0] if a else OUT).replace('\\', '/')
    if jpg and not skins: preview(out, jpg); sys.exit(0)
    write_pictures(out)
    if not skins: write_models(out)
    good = test(out)
    if jpg: preview(out, jpg)
    sys.exit(0 if good else 1)
