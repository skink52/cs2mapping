"""The pilots of the two flying models: plane_spad7_pilot (19 Squadron RFC) and plane_dr1_pilot (Jagdstaffel 11), Ypres, October 1917.

Each is a model of its own in the FINISHED aircraft's coordinates (origin, +x nose, +y left, +z up, 40 u = 1 m): attach it with no offset.
He sits on the seat of p_spad7 / p_dr1, right hand on the stick, left hand on the throttle, boots on the rudder bar, lap belt across him.
The first-person camera stands inside his head (EYE of the aircraft's file): head, helmet, goggles, scarf and the standing collar are single
shells and no face of them is turned towards that point, so back-face culling leaves the view free. What he sees below his own chin is made for
it: the lying part of the fur collar, the crossed ends of the scarf, the coat's lapels, then arms, gloves, thighs. The Fokker's eye is high above
its seat: he sits on a second cushion that belongs to this model.

How it is made: every garment is one lofted grid. The folds of the cloth are a height field on a fine version of that grid; the mesh takes the
coarse part of it, the normal map the rest, so both agree. Rows and columns are chosen per LOD by how much each one shapes the surface.
Pieces that lie on others (straps, buckles, the collar's rim) are placed on the mesh as emitted, per LOD, not on the fine grid; fingers close until
they touch what they hold. The far LODs have goggles and strap painted on face and helmet.

usage: python p_pilot.py <plane_spad7|plane_dr1> <out.jpg> [--tex 2048] [--clay] [--lod n] [--what all|zoom|fp|hands|alone|lods|fit|atlas]
No downloaded meshes or pictures, nobody's likeness. AI-generated for skink52, 23 Dec 2026.
"""
import math, os, sys, importlib
import numpy as np
from scipy import ndimage
from scipy.interpolate import PchipInterpolator, CubicSpline
from scipy.spatial import ConvexHull, cKDTree
import geo
import tw_gunkit as G
import tw_airkit as A
import tw_airmat as T
import tw_gunmat as M
from tw_gunmat import c_, mix, S, finish
from noise import fbm, ridged, cells, smoothstep

NAMES = ('plane_spad7_pilot', 'plane_dr1_pilot')
LOD_T = [0, 5, 12.5, 30]
AC = {'plane_spad7': 'p_spad7', 'plane_dr1': 'p_dr1'}
v3 = lambda *a: np.array(a, float)
unit = lambda v: np.asarray(v, float) / np.linalg.norm(v)
gs = lambda x: np.exp(-np.asarray(x, float) ** 2)

# ---------------------------------------------------------------- where he sits (finished aircraft's coordinates)
# torso: z, back x, front x, half width, exponent of the section
SPAD = dict(
    eye=v3(40.0, 0, 87.5), nat='gb', drape_l=(95, 90, 1.2, 3.2), drape_r=(62, 70, 0.0, 1.6), slim_r=0.84, yaw=9.0, pitch=-3.0, roll=-2.5, head=0.75,
    torso=[(58.2, 32.5, 40.4, 5.7, 2.6), (61, 32.2, 41.6, 5.9, 2.5), (64, 32.1, 41.2, 5.9, 2.4), (67, 32.2, 40.3, 6.0, 2.3), (70, 32.1, 40.7, 7.0, 2.4), (73, 32.1, 41.6, 7.7, 2.4), (75.6, 32.2, 42.0, 7.8, 2.35), (77.8, 32.5, 41.7, 7.4, 2.25), (79.3, 33.2, 41.1, 7.0, 2.15), (80.3, 33.5, 40.4, 6.2, 2.1), (81.1, 33.8, 39.8, 5.2, 2.05), (81.6, 34.0, 39.3, 4.3, 2.0), (81.9, 34.2, 38.9, 3.4, 2.0)],
    zs=78.6, waist=69.0, shrug=(0.5, -0.5), twist=2.0, fur=(2.3, 2.7, 3.2, 2.9, 2.9, 2.9), bowl=1.1, nape=3.15, nape_b=3.3,
    arm_r=[(37.4, -5.8, 79.4), (37.2, -11.2, 66.6), (45.5, -3.7, 67.9)], arm_l=[(37.6, 5.8, 79.4), (34.4, 10.6, 66.8), (43.5, 11.5, 71.0)],
    stick=(v3(47.25, 0.0, 67.7), v3(-0.18, 0, 1), 34.0, 0.95), lever=(v3(48.6, 13.9, 68.90), v3(0.84, 0.54, -0.04), 0.75, 16.0, (5.10, -0.05, -1.18)),
    leg_l=[(36.0, 3.7, 61.3), (49.4, 8.6, 66.4), (46.6, 6.5, 52.0)], leg_r=[(36.0, -3.6, 61.3), (49.3, -3.25, 65.7), (46.6, -5.9, 52.0)],
    foot_l=(v3(43.4, 6.2, 47.7), 17.0, 5.0), foot_r=(v3(43.4, -6.0, 47.7), 17.0, -5.0), belt=(v3(34.6, 0, 58.6), v3(41.0, 0, 67.0)), neck=(36.5, 0.0))
DR1 = dict(          # the eye is high above this seat: he sits on a second cushion 1.2 u thick (top at z 59.1)
    eye=v3(40.0, 0, 91.5), nat='de', slim_r=0.90, drape_l=(90, 85, 1.0, 2.4), drape_r=(90, 85, 1.0, 2.4), yaw=-8.0, pitch=2.0, roll=2.0, head=0.75, cushion=(36.6, 46.6, 5.6, 57.9, 59.2),
    torso=[(59.3, 36.1, 44.6, 5.6, 2.6), (62.6, 35.9, 45.8, 5.8, 2.5), (66.1, 35.8, 45.4, 5.8, 2.4), (69.5, 35.7, 44.5, 6.0, 2.3), (73.0, 34.7, 44.0, 7.0, 2.4), (76.5, 34.1, 43.9, 7.7, 2.3), (80.2, 34.1, 43.5, 7.45, 2.05), (82.3, 34.15, 42.6, 7.2, 2.0), (83.8, 34.1, 41.7, 6.9, 2.15), (84.8, 34.2, 40.8, 6.1, 2.1), (85.6, 34.2, 40.0, 5.1, 2.05), (86.1, 34.3, 39.4, 4.2, 2.0), (86.4, 34.4, 38.9, 3.4, 2.0)],
    zs=83.3, waist=71.4, shrug=(-0.5, 0.5), twist=-2.0, fur=(2.4, 2.8, 3.2, 2.9, 3.3, 3.4), bowl=1.2, nape=3.2, nape_b=3.1,
    arm_r=[(39.8, -5.4, 83.7), (40.7, -10.2, 69.4), (49.3, -5.6, 68.6)], arm_l=[(39.6, 5.7, 83.8), (42.4, 10.0, 69.0), (51.9, 10.5, 71.0)],
    stick=(v3(51.35, -2.5, 67.9), v3(-0.13, -0.05, 1), 38.0, 0.64), lever=(v3(57.2, 11.92, 69.23), v3(0.96, 0.27, -0.12), 0.70, 4.0, (5.15, 0.35, -1.27)),
    leg_l=[(39.6, 3.7, 62.5), (54.6, 8.2, 67.5), (58.6, 6.0, 51.5)], leg_r=[(39.6, -3.7, 62.5), (54.8, -5.7, 67.5), (58.8, -3.3, 51.7)],
    foot_l=(v3(56.0, 6.0, 48.35), 19.0, 0.0), foot_r=(v3(56.2, -3.5, 48.35), 19.0, -11.0), belt=(v3(38.2, 0, 59.8), v3(44.6, 0, 68.2)), neck=(38.4, 0.0))
WHO = {'plane_spad7_pilot': ('plane_spad7', SPAD), 'plane_dr1_pilot': ('plane_dr1', DR1)}


# ---------------------------------------------------------------- grids
def normals(P, closed):
    """unit normals of a grid (rows, columns, 3); closed: the last column repeats the first"""
    du = np.gradient(P, axis=1); dv = np.gradient(P, axis=0)
    if closed: q = P[:, 1] - P[:, -2]; du[:, 0] = du[:, -1] = q / 2
    n = np.cross(du, dv); L = np.linalg.norm(n, axis=2, keepdims=True); return n / np.maximum(L, 1e-9)


def pick(P, n, keep=(), among=None):
    """n row indices of the grid P that shape it best: the row whose loss moves the surface least goes first"""
    idx = list(range(len(P))) if among is None else list(among); keep = {k % len(P) for k in keep} | {0, len(P) - 1}
    def cost(a, b):
        d = P[b] - P[a]; L = np.maximum((d * d).sum(1), 1e-9); q = P[a + 1:b] - P[a]; t = np.clip((q * d).sum(2) / L, 0, 1); e = np.linalg.norm(q - d * t[..., None], axis=2); return np.sqrt((e ** 2).mean(1)).max() + 0.35 * e.max() + 0.004 * np.sqrt(L.mean())
    C = [0.0] + [cost(idx[j - 1], idx[j + 1]) for j in range(1, len(idx) - 1)] + [0.0]
    while len(idx) > max(n, len(keep)):
        j = min((q for q in range(1, len(idx) - 1) if idx[q] not in keep), key=lambda q: C[q], default=None)
        if j is None: break
        idx.pop(j); C.pop(j)
        for q in (j - 1, j):
            if 0 < q < len(idx) - 1: C[q] = cost(idx[q - 1], idx[q + 1])
    return idx


class Cloth:
    """a garment: fine grid P0 (rows, columns, 3) with height field D along the outward normal, and per-texel attributes"""
    def __init__(s, P0, D=None, closed=True, out=None, attrs=None, eye=None):
        s.P0 = np.asarray(P0, float); s.closed = closed; n = normals(s.P0, closed); c = s.P0.mean(1, keepdims=True) if out is None else np.asarray(out, float)
        s.sg = 1.0 if ((s.P0 - c) * n).sum() > 0 else -1.0; s.n = n * s.sg; s.D = np.zeros(s.P0.shape[:2]) if D is None else np.asarray(D, float)
        if closed: s.D[:, -1] = s.D[:, 0]; s.n[:, -1] = s.n[:, 0]
        if eye is not None: d = s.P0 - eye; s.n = d / np.linalg.norm(d, axis=2, keepdims=True); s.sg = 1.0 if (normals(s.P0, closed) * s.n).sum() > 0 else -1.0          # head pieces grow along the rays from the eye: such a shell can never face it
        s.P = s.P0 + s.n * s.D[..., None]; s.attrs = dict(attrs or {}); s.sel = {}

    def pts(s): return s.P.reshape(-1, 3)


def emit(k, g, mat, nr, nc, wm=1.0, upto=3, keep_r=(), keep_c=(), sa=75.0, fn=None, swell=1.0, cols=None, kq=2):
    """g into the kit: nr, nc = rows and columns per LOD"""
    l = k.lod; key = (tuple(nr), tuple(nc))
    if key not in g.sel:
        R = [None] * 4; C = [None] * 4; r = c = None
        for q in range(4): r = pick(g.P, nr[q], keep_r if q < kq else (), r); c = pick(g.P.transpose(1, 0, 2), nc[q] + 1, keep_c if q < kq else (), c); R[q], C[q] = r, c if cols is None else cols[q]
        # what the mesh of LOD0 cannot carry of the height field goes to the normal map
        nv, nu = g.D.shape; iv, iu = np.arange(nv), np.arange(nu); lo = PchipInterpolator(C[0], g.D[R[0]][:, C[0]], axis=1)(iu); lo = PchipInterpolator(R[0], lo, axis=0)(iv); g.sel[key] = (R, C, g.D - lo)
    R, C, res = g.sel[key]; P = swelled(g, l, C[l], swell)          # a coarse polygon lies inside the round it stands for: let it out
    s = A.Sheets(k); s.add(P, mat, rows=R[l], cols=C[l], flip=g.sg < 0, wm=wm, hm=wm, sa=sa)
    di = np.linalg.norm(np.diff(g.P, axis=0), axis=2).mean(1); dj = np.linalg.norm(np.diff(g.P, axis=1), axis=2).max(0); v = np.concatenate([[0], np.cumsum(di)]); u = np.concatenate([[0], np.cumsum(dj)])
    s.pc.charts[-1].update(pp=dict(v=v / v[-1], u=u / u[-1], res=res, D=g.D, attrs=g.attrs, fn=fn)); s.emit(upto)


# ---------------------------------------------------------------- folds
ridge = lambda x: gs(x) - 0.50 * gs((np.abs(x) - 1.55) / 0.62)          # a soft roll of cloth with a sharper valley on both sides
wrap = lambda d: (d + 0.5) % 1.0 - 0.5


def fold(u, s, u0, s0, w, L, a, tilt=0.0, bow=0.0, fan=0.0, sf=0.0):
    """one fold across a sleeve or leg: centre (u0 turns round, s0 along), half thickness w, half length L (turns), height a; tilt: slant;
    bow: sagging ends; fan: share by which the ends run together at sf"""
    d = wrap(u - u0); q = np.clip(np.abs(d) / L, 0, 1); c = s0 + tilt * d + bow * d * d; c = c + (sf - c) * fan * (1 - np.cos(q * np.pi / 2)); env = np.cos(q * np.pi / 2) ** 0.8; ww = w * (0.55 + 0.45 * env); return a * env * ridge((s - c) / ww)


def crumple(u, s, seed, fu=3.0, fs=0.35, amp=0.1, wr=0.6, per=True):
    """irregular secondary folds: ridged noise on a bent domain, periodic round the limb"""
    a = 2 * np.pi * np.asarray(u, float); x, y = (np.cos(a) * fu / 2.2, np.sin(a) * fu / 2.2) if per else (np.asarray(u) * fu, 0 * np.asarray(u)); z = np.asarray(s, float) * fs
    wx = fbm(x * 0.7, y * 0.7 + 9, z * 0.7, 2, seed=seed); return amp * (ridged(x + wr * wx, y - wr * wx, z + wr * wx, 3, seed=seed + 1) - 0.62) * 2.2


# ---------------------------------------------------------------- limbs
def limb(J, R0, n=97, spread=1.0):
    """smooth centre line through three joints with an arc of radius R0 at the middle one. Returns points, tangents, arc length, the hinge axis"""
    a, b, c = (np.asarray(q, float) for q in J); d0, d1 = unit(b - a), unit(c - b); be = math.acos(np.clip(d0 @ d1, -1, 1)); h = unit(np.cross(d0, d1)); t = R0 * math.tan(be / 2); t = min(t, 0.8 * np.linalg.norm(b - a), 0.8 * np.linalg.norm(c - b)); R0 = t / math.tan(be / 2)
    p0 = b - d0 * t; m = unit(np.cross(h, d0)); cen = p0 + m * R0; ang = np.linspace(0, be, 33); arc = cen + R0 * (np.outer(np.sin(ang), d0) - np.outer(np.cos(ang), m)); P = np.vstack([a[None], a + (p0 - a) * np.linspace(0, 1, 40)[1:, None], arc[1:-1], (b + d1 * t) + (c - b - d1 * t) * np.linspace(0, 1, 40)[:, None]])
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); q = np.linspace(0, s[-1], n); P = np.column_stack([np.interp(q, s, P[:, i]) for i in range(3)]); P = ndimage.gaussian_filter1d(P, 1.2, axis=0, mode='nearest'); P[0], P[-1] = a, c; Tn = np.gradient(P, axis=0); Tn /= np.linalg.norm(Tn, axis=1, keepdims=True)
    return P, Tn, q, h, (np.linalg.norm(p0 - a) + R0 * be / 2)


def sweep(P, Tn, h, ra, rb, n=65, exp=2.0, ph=0.0):
    """closed sections along P: half axis ra along the hinge axis h, rb (outer, inner) in the bending plane; column 0 lies on the outer side of the bend"""
    H = h - Tn * (Tn @ h)[:, None]; H /= np.linalg.norm(H, axis=1, keepdims=True); O = np.cross(Tn, H); t = np.linspace(0, 2 * np.pi, n) + ph; c, s = np.cos(t), np.sin(t); e = 2 / exp; c, s = np.sign(c) * np.abs(c) ** e, np.sign(s) * np.abs(s) ** e
    ro, ri = rb; r = np.where(c[None] > 0, ro[:, None], ri[:, None]); return P[:, None] + O[:, None] * (c[None] * r)[..., None] + H[:, None] * (s[None] * ra[:, None])[..., None], O, H


def along(xs, ys): f = PchipInterpolator(xs, ys, extrapolate=False); return lambda x: f(np.clip(x, xs[0], xs[-1]))


# ---------------------------------------------------------------- the coat
def torso(p, seed):
    Z = np.array(p['torso']); z = np.linspace(Z[0, 0], Z[-1, 0], 121); xb, xf, w, ex = (PchipInterpolator(Z[:, 0], Z[:, i])(z) for i in range(1, 5)); n = 129; th = np.linspace(-np.pi, np.pi, n); zw = p['waist']; zs = p['zs']; zn = Z[-1, 0]; H = zn - Z[0, 0]
    c, s = np.cos(th)[None], np.sin(th)[None]; e = (2 / ex)[:, None]; xc = (xf + xb)[:, None] / 2; hx = (xf - xb)[:, None] / 2; X = xc + hx * np.sign(c) * np.abs(c) ** e; Y = w[:, None] * np.sign(s) * np.abs(s) ** e; ZZ = np.repeat(z[:, None], n, 1)
    q = np.degrees(th)[None] + 0 * ZZ; u = q / 360; f = (ZZ - Z[0, 0]) / H
    # body under the coat: chest, shoulder blades, the hollow of the spine
    D = 0.35 * gs((np.abs(q) - 32) / 20) * gs((ZZ - zs + 3.2) / 2.6) + 0.35 * gs((np.abs(q) - 145) / 16) * gs((ZZ - zs + 2.4) / 3.0) - 0.30 * gs((np.abs(q) - 180) / 11) * smoothstep(zw, zw + 4, ZZ)
    sm = D.copy(); ty = 0
    # folds: gathers above and below the belt, rolls over the stomach, drag lines from the armpits, long verticals on the back
    rng = np.random.default_rng(seed)
    for i, a in enumerate(np.arange(-172, 180, 19.0)):
        a += rng.uniform(-6, 6)
        for sd, L in ((1, rng.uniform(2.2, 4.4)), (-1, rng.uniform(1.6, 3.0))):
            t = (ZZ - zw) * sd; hh = rng.uniform(0.12, 0.30) * (0.55 if abs(a) < 25 else 1); D += hh * ridge((q - a - rng.uniform(-3, 3) * t) / rng.uniform(5, 8.5)) * smoothstep(0.0, 0.9, t) * smoothstep(L, L * 0.35, t)
    D += 0.10 * smoothstep(1.4, 0.5, np.abs(ZZ - zw)) * -3.2 * np.exp(-((ZZ - zw) / 0.95) ** 4)          # the belt draws the coat in
    for z0, a0, L, a, tl in ((zw + 2.6, 28, 62, 0.34, 0.010), (zw + 4.6, -30, 58, 0.30, -0.014), (zw - 1.9, 8, 85, 0.40, 0.004), (zw - 3.6, -10, 80, 0.36, -0.004), (zw + 6.6, 40, 40, 0.22, 0.03)):
        D += a * np.cos(np.clip((q - a0) / L, -1, 1) * np.pi / 2) ** 0.8 * ridge((ZZ - z0 - tl * (q - a0) + 0.0004 * (q - a0) ** 2) / 0.72)
    for sd in (1, -1):
        for a0, dz, sl, a, L in ((64, -2.0, 0.075, 0.42, 34), (72, -4.0, 0.050, 0.36, 30), (116, -2.2, -0.075, 0.42, 34), (108, -4.4, -0.045, 0.36, 30), (124, -6.6, -0.03, 0.26, 26)):
            a0_ = a0 - np.sign(sl) * L * 0.55; D += a * np.cos(np.clip((sd * q - a0_) / L, -1, 1) * np.pi / 2) ** 0.9 * ridge((ZZ - (zs + dz) + sl * (sd * q - a0) * -1.0) / 0.60)
    D += crumple(u, ZZ, seed + 7, 3.4, 0.16, 0.17) * smoothstep(zn, zs - 1, ZZ) + crumple(u, ZZ, seed + 17, 6.0, 0.5, 0.06)
    D *= smoothstep(1.02, 0.86, f) * 0.92 + 0.08
    # front edge of the double-breasted coat (left over right) and the row of buttons
    fr = lambda z_: -17 + 5 * smoothstep(zw, zs, z_)
    D += 0.16 * smoothstep(fr(ZZ) - 1.6, fr(ZZ) + 0.4, q) * smoothstep(95, 40, q) * (q > -60)
    if p['nat'] == 'gb': a = (q - 45) * 0.12; b = ZZ - zw; bx = lambda v, l, h, e=0.10: smoothstep(l - e, l + e, v) * smoothstep(h + e, h - e, v); D *= 1 - 0.6 * bx(a, -2.35, 2.35) * bx(b, 1.9, 6.0); D += bx(a, -2.35, 2.35) * (0.09 * bx(b, 1.9, 6.0) + 0.10 * bx(b - 0.45 * a, 4.1, 5.9))          # map pocket on the left breast, its flap aslant
    P = np.stack([X, Y, ZZ], -1); P[..., 2] -= 0.28 * (X - p['neck'][0]) * smoothstep(zs - 4.5, zn, ZZ)          # the neck's root lies lower in front than behind
    # uneven shoulders and a slight turn of the chest
    g = smoothstep(zw, zs, ZZ); sl, sr = p['shrug']; P[..., 2] += g * np.where(Y > 0, sl, sr) * np.clip(np.abs(Y) / 7, 0, 1); a = np.radians(p['twist']) * g; dx, dy = P[..., 0] - p['neck'][0], P[..., 1].copy(); P[..., 0], P[..., 1] = p['neck'][0] + dx * np.cos(a) - dy * np.sin(a), dx * np.sin(a) + dy * np.cos(a)
    return Cloth(P, D, attrs=dict(q=q, z=ZZ - zw, fr=q - fr(ZZ), pk=0 * q + (p['nat'] == 'gb'), zs=0 * q + zs - zw))


def sleeve(p, side, seed):
    """from inside the shoulder down to the glove"""
    J = [np.asarray(q, float) for q in p['arm_r' if side < 0 else 'arm_l']]; J[0] = J[0] + v3(0, 0, p['shrug'][0 if side > 0 else 1]); sh = J[0]; el, wr = J[1], J[2]
    P, Tn, s, h, se = limb([sh, el, wr], 3.0, 113); L = s[-1]
    # the sleeve head: the first rings turn from the armhole (looking outwards) into the arm
    bl = smoothstep(3.6, 0.0, s)[:, None]; inn = v3(0.0, side, 0.10); T2 = Tn * (1 - bl) + unit(inn) * bl; T2 /= np.linalg.norm(T2, axis=1, keepdims=True); P = P + bl * v3(0, -side * 1.8, -1.15)          # it starts inside the shoulder: no open ring shows
    r = along([0, 1.0, 2.4, 4.4, 6.4, se - 1.5, se, se + 2, L - 3.2, L - 1.6, L], [1.55, 2.00, 2.26, 2.36, 2.28, 2.10, 2.08, 2.05, 1.62, 1.12, 0.85])(s); fl = along([0, 2, 5, L], [1.22, 1.14, 1.0, 1.0])(s)
    Q, O, H = sweep(P, T2, h, r * fl, (r * 1.02, r * 0.97)); nu = Q.shape[1]; u = np.repeat(np.linspace(0, 1, nu)[None], len(s), 0); sv = np.repeat(s[:, None], nu, 1); D = 0.30 * gs((sv - se) / 1.5) * gs(wrap(u) / 0.12) * 1.0          # u 0 = point of the elbow, 0.5 = its crook
    rng = np.random.default_rng(seed)
    for i, (ds, a, w) in enumerate(((-4.6, 0.20, 0.80), (-3.0, 0.32, 0.72), (-1.5, 0.44, 0.62), (0.1, 0.48, 0.58), (1.6, 0.42, 0.62), (3.0, 0.28, 0.66))):          # the crook: rolls that run together at both sides of the elbow
        D += fold(u, sv, 0.5 + rng.uniform(-0.04, 0.04), se + ds, w, rng.uniform(0.30, 0.42), a, rng.uniform(-1.2, 1.2), 0, 0.55, se + 0.2)
    for i in range(6): D += fold(u, sv, (i + rng.uniform(-0.3, 0.3)) / 6, rng.uniform(3.2, se - 2.2), rng.uniform(0.55, 0.90), rng.uniform(0.20, 0.36), rng.uniform(0.26, 0.44), rng.choice([-1, 1]) * rng.uniform(5, 13), rng.uniform(-6, 6))          # drag lines down the upper arm
    for i in range(4): D += fold(u, sv, rng.uniform(0, 1), rng.uniform(se + 2.6, L - 2.2), rng.uniform(0.42, 0.65), rng.uniform(0.2, 0.42), rng.uniform(0.14, 0.24), rng.uniform(-3, 3))
    D += 0.16 * np.cos(2 * np.pi * u * 7 + 1.3) * gs((sv - 1.3) / 1.0)          # eased-in fullness at the armhole
    D += crumple(u, sv, seed + 3, 2.6, 0.28, 0.13) + crumple(u, sv, seed + 5, 4.5, 0.7, 0.05); D *= smoothstep(-0.2, 1.2, sv)
    g = Cloth(Q, D, attrs=dict(u=u, s=sv, e=L - sv)); g.end = (P[-1], Tn[-1], O[-1], H[-1], r[-1]); g.J = J; return g


def leg(p, side, seed, boot):
    """thigh boot (British) or breeches and tall boot (German): from under the coat's skirt over the knee to the ankle"""
    J = [np.asarray(q, float) for q in p['leg_r' if side < 0 else 'leg_l']]; P, Tn, s, h, sk = limb(J, 2.7, 113); L = s[-1]
    if boot: r = along([0, sk - 5, sk - 1.5, sk, sk + 2.5, sk + 6, L - 3, L], [2.75, 2.60, 2.42, 2.36, 2.30, 2.35, 1.95, 1.85])(s)
    else: r = along([0, sk - 5, sk - 1.5, sk, sk + 1.8, sk + 5, L - 4, L], [2.70, 2.50, 2.30, 2.25, 2.10, 2.10, 1.62, 1.55])(s)
    r = r * p.get('slim_r' if side < 0 else 'slim_l', 1.0); Q, O, H = sweep(P, Tn, h, r * 0.96, (r, r * 0.95)); nu = Q.shape[1]; u = np.repeat(np.linspace(0, 1, nu)[None], len(s), 0); sv = np.repeat(s[:, None], nu, 1); D = 0.42 * gs((sv - sk - 0.3) / 1.7) * gs(wrap(u) / 0.15); rng = np.random.default_rng(seed)          # kneecap
    for ds, a, w in ((-4.2, 0.18, 0.8), (-2.6, 0.30, 0.7), (-1.0, 0.36, 0.6), (0.8, 0.38, 0.6), (2.4, 0.32, 0.7), (4.2, 0.22, 0.8)): D += fold(u, sv, 0.5 + rng.uniform(-0.05, 0.05), sk + ds, w, rng.uniform(0.3, 0.44), a, rng.uniform(-1, 1), 0, 0.5, sk)
    if boot:
        for i in range(6): D += fold(u, sv, rng.uniform(0, 1), rng.uniform(sk + 3, L - 1), rng.uniform(0.6, 0.9), rng.uniform(0.25, 0.45), rng.uniform(0.18, 0.34), rng.uniform(-3, 3))          # soft shaft sinking on the instep
        D += crumple(u, sv, seed + 3, 2.6, 0.30, 0.14); D *= 1 - 0.84 * smoothstep(sk + 0.8, sk + 2.5, sv)          # stout suede: broad, shallow folds
    else:
        top = sk + 3.0; D += 0.22 * smoothstep(top - 0.12, top + 0.12, sv); D += crumple(u, sv, seed + 3, 3.0, 0.35, 0.13) * smoothstep(top + 0.4, top - 0.4, sv)          # boot top over the breeches
        for i in range(4): D += fold(u, sv, rng.uniform(-0.2, 0.2), rng.uniform(L - 3.2, L - 0.4), 0.45, rng.uniform(0.25, 0.4), 0.16, rng.uniform(-1.5, 1.5))
    return Cloth(Q, D, attrs=dict(u=u, s=sv, k=sv - sk, e=L - sv)), sk


def skirt(p, side, seed):
    """the coat's skirt over one thigh: an open sheet from between the legs over the top and down the outer side, its hem over the knee"""
    J = [np.asarray(q, float) for q in p['leg_r' if side < 0 else 'leg_l']]; P, Tn, s, h, sk = limb(J, 2.7, 113); cut = sk + p.get('hem', 0.9); q = np.linspace(0, cut, 81); P = np.column_stack([np.interp(q, s, P[:, i]) for i in range(3)]); Tn = np.column_stack([np.interp(q, s, Tn[:, i]) for i in range(3)]); Tn /= np.linalg.norm(Tn, axis=1, keepdims=True); s = q; n = 81
    H = h - Tn * (Tn @ h)[:, None]; H /= np.linalg.norm(H, axis=1, keepdims=True); O = np.cross(Tn, H); H = H * np.sign(H[0, 1] * side); ai, ao, di, do = p['drape_r' if side < 0 else 'drape_l']; r = along([0, 3, sk - 3, sk, cut], [3.05, 3.05, 2.78, 2.66, 2.72])(s) * p.get('slim_r' if side < 0 else 'slim_l', 1.0)
    R_ = 2.9; Li, Lo = R_ * math.radians(ai) + di, R_ * math.radians(ao) + do; a = np.linspace(-Li, Lo, n); c = np.clip(a, -R_ * math.radians(ai), R_ * math.radians(ao)); dr = a - c; ph = c / R_; sv, av = np.meshgrid(s, a, indexing='ij'); dn = smoothstep(0, 5, s)[:, None] * (1 - 0.55 * smoothstep(sk - 3, cut, s))[:, None]          # what hangs down beside the thigh
    Q = P[:, None] + r[:, None, None] * (O[:, None] * np.cos(ph)[None, :, None] + H[:, None] * np.sin(ph)[None, :, None]); tg = -O[:, None] * np.abs(np.sin(ph))[None, :, None] + H[:, None] * (np.cos(ph) * np.sign(ph))[None, :, None]; tg = tg * 0.55 + v3(0, 0, -1) * 0.45 + v3(0, side * 0.10, 0) * np.sign(ph)[None, :, None]; tg /= np.linalg.norm(tg, axis=2, keepdims=True); Q = Q + tg * (np.abs(dr)[None] * dn)[..., None]
    rng = np.random.default_rng(seed); D = 0 * sv; u = av / 19.0; k_ = 0.45 * gs((sv - sk - 0.3) / 1.9) * gs(av / 2.4)
    for i in range(7): D += fold(u, sv, rng.uniform(-0.2, 0.25), rng.uniform(1.2, sk - 1.0), rng.uniform(0.6, 0.95), rng.uniform(0.14, 0.30), rng.uniform(0.22, 0.40), rng.uniform(-10, 10), rng.uniform(-8, 8))
    for x0, a_ in ((0.10, 0.36), (0.16, 0.42), (0.22, 0.36), (-0.13, 0.30), (-0.06, 0.18)): D += a_ * ridge((u - x0 - 0.006 * np.sin(sv * 0.7 + x0 * 40) - 0.004 * (sv - 6)) / 0.030) * smoothstep(0.5, 5, sv)          # long pipes along the thigh where it drops off the leg
    for ds, a_ in ((-2.6, 0.16), (-1.2, 0.22), (0.2, 0.18)): D += fold(u, sv, 0.17, sk + ds, 0.60, 0.13, a_, 4) + fold(u, sv, -0.14, sk + ds, 0.55, 0.10, a_ * 0.8, -4)
    D *= 1 - 0.45 * smoothstep(sk - 3.0, sk + 0.5, sv); D += k_ + crumple(u, sv, seed + 3, 3.4, 0.28, 0.12, per=False); g = Cloth(Q, D, closed=False, out=P[:, None] - O[:, None] * 3, attrs=dict(u=u, s=sv, e=np.minimum(cut - sv, np.minimum(Lo - av, av + Li))))
    e = g.P[-1]; c = P[-1] - O[-1] * 0.8; g.hem = np.stack([e, c + (e - c) * 0.965 + Tn[-1] * 0.10, c + (e - c) * 0.90 + Tn[-1] * 0.02, c + (e - c) * 0.74 - Tn[-1] * 0.5]); g.hemc = c - Tn[-1] * 3; return g


# ---------------------------------------------------------------- boots
def foot(p, side, boot):
    """boot from heel to toe cap, closed at both ends; local x along the sole, z up from it"""
    o, pit, toe = p['foot_r' if side < 0 else 'foot_l']; R = geo.rot('z', toe) @ geo.rot('y', -pit); L = 11.4 if boot else 11.0; w0 = 1.0 if boot else 0.94
    x = np.concatenate([[0.0, 0.10, 0.35], np.linspace(0.9, L - 1.6, 34), L - 1.6 * (1 - np.sin(np.linspace(0, np.pi / 2, 9)[1:]))]); hw = w0 * along([0, 0.35, 1.5, 3.2, 5.0, 7.6, 9.2, 10.4, L], [0.7, 1.20, 1.42, 1.36, 1.30, 1.72, 1.66, 1.35, 0.35])(x); top = along([0, 0.35, 1.2, 2.6, 4.2, 6.0, 7.8, 9.4, 10.5, L], [2.6, 3.7, 4.6, 5.0, 4.6, 3.35, 2.55, 2.20, 1.85, 0.8])(x) * (1.05 if boot else 1.0); n = 49; t = np.linspace(0, 2 * np.pi, n) - np.pi / 2
    c, s = np.cos(t), np.sin(t); Y = hw[:, None] * np.sign(c) * np.abs(c) ** 0.72; zz = np.where(s < 0, -np.abs(s) ** 0.35, np.abs(s) ** 0.95); mid = np.minimum(0.62 * top, 1.35)[:, None]; Z = np.where(zz < 0, mid + zz * mid, mid + zz * (top[:, None] - mid)); Y = Y * np.where(zz > 0, 1 - 0.18 * zz ** 2 * smoothstep(9, 4, x)[:, None], 1.0); Y = Y + (0.10 * side * smoothstep(3, 10, x) * -1)[:, None]
    X = np.repeat(x[:, None], n, 1); D = 0.10 * smoothstep(0.75, 0.55, Z) * (0.4 + 0.6 * (s < 0)); rng = np.random.default_rng(31 + side)
    for i, (x0, a) in enumerate(((4.4, 0.22), (5.4, 0.20), (6.7, 0.18), (7.5, 0.14))): D += a * ridge((X - x0 - rng.uniform(-0.3, 0.3) * Y - 0.18 * (top[:, None] - Z)) / 0.40) * smoothstep(1.2, 2.2, Z)
    D *= smoothstep(L, L - 0.8, X); Q = np.stack([X, Y, Z], -1)
    cz = lambda i: np.array([0, Q[i, :, 1].mean(), (Q[i, :, 2].min() + Q[i, :, 2].max()) / 2]); ca = lambda i, f, dx: (Q[i] - cz(i)) * [1, f, f] + cz(i) + [dx, 0, 0]          # round caps down to a pole
    Q = np.concatenate([np.stack([ca(0, f, d) for f, d in ((0.0, -0.32), (0.45, -0.27), (0.85, -0.12))]), Q, np.stack([ca(-1, f, d) for f, d in ((0.75, 0.10), (0.35, 0.17), (0.0, 0.20))])]); D = np.concatenate([np.repeat(D[:1], 3, 0) * 0, D, np.repeat(D[-1:], 3, 0) * 0]); D[3] = 0
    X, Y, Z0 = Q[..., 0], Q[..., 1], Q[..., 2]; hw = np.concatenate([hw[:1].repeat(3), hw, hw[-1:].repeat(3)])
    g = Cloth(Q @ R.T + o, D, out=(np.clip(Q, [0.6, 0, 0], [L - 0.6, 0, 0]) + [0, 0, 1.2]) @ R.T + o, attrs=dict(z=Z0, x=X, y=Y / np.maximum(hw[:, None], 0.1))); g.L = L; return g


# ---------------------------------------------------------------- the mesh as it really comes out
def coarse(g, l, swell=1.0):
    """the garment g on its fine grid, but flat between the rows and columns LOD l keeps"""
    R, C, _ = list(g.sel.values())[-1]; R, C = np.asarray(R[l]), np.asarray(C[l]); P = swelled(g, l, C, swell)[np.ix_(R, C)]; nv, nu = g.D.shape
    def w(K, n): i = np.arange(n); k = np.clip(np.searchsorted(K, i, 'right') - 1, 0, len(K) - 2); return k, (i - K[k]) / (K[k + 1] - K[k])
    k, t = w(R, nv); P = P[k] + (P[k + 1] - P[k]) * t[:, None, None]; k, t = w(C, nu); return P[:, k] + (P[:, k + 1] - P[:, k]) * t[None, :, None]


def swelled(g, l, C, swell=1.0):
    if l < 2 or not (g.closed or getattr(g, 'round', False)) or not swell: return g.P
    per = np.linalg.norm(np.diff(g.P, axis=1), axis=2).sum(1) / (2 * np.pi); return g.P + g.n * (per * (1 - math.cos(math.pi / max(3, len(C) - 1))) * 0.55 * swell * getattr(g, 'out', (1.0, 1.0))[l - 2])[:, None, None]


def girth(Q, c, an, z, da=0.12, dz=0.18):
    """outermost radius about the upright line through c = (x, y) of the points Q near direction an and height z (arrays of one shape)"""
    d = Q - v3(c[0], c[1], 0); r = np.hypot(d[:, 0], d[:, 1]); a = np.arctan2(d[:, 1], d[:, 0]); o = np.argsort(d[:, 2]); r, a, h = r[o], a[o], d[o, 2]; an, z = np.broadcast_arrays(an, z); out = np.full(an.size, np.nan)
    for i, (p_, q) in enumerate(zip(an.ravel(), z.ravel())):
        k0, k1 = np.searchsorted(h, (q - dz, q + dz)); m = np.abs((a[k0:k1] - p_ + np.pi) % (2 * np.pi) - np.pi) < da
        if m.any(): out[i] = r[k0:k1][m].max()
    return out.reshape(an.shape)


def outer(k, i0, O, d):
    """distance from the points O along the directions d to the outermost face of the pieces the kit holds from number i0 on: the mesh as it comes out, not the fine grid"""
    A_ = np.concatenate([k.V[i][k.F[i] - off] for i, off in zip(range(i0, len(k.V)), np.cumsum([0] + [len(v) for v in k.V])[i0:])]); e1, e2 = A_[:, 1] - A_[:, 0], A_[:, 2] - A_[:, 0]; out = np.full(len(O), np.nan)
    for i, (o, u) in enumerate(zip(O, d)):
        h = np.cross(u, e2); a = (e1 * h).sum(1); f = 1 / np.where(np.abs(a) < 1e-9, 1e9, a); s = o - A_[:, 0]; b = f * (s * h).sum(1); q = np.cross(s, e1); c = f * (q @ u); t = f * (e2 * q).sum(1); m = (b > -1e-6) & (c > -1e-6) & (b + c < 1 + 1e-6) & (t > 0)
        if m.any(): out[i] = t[m].max()
    j = np.arange(len(O)); ok = ~np.isnan(out); return np.interp(j, j[ok], out[ok])


def band(k, g, rows, mat, th=0.08, sink=0.10, wm=1.4, upto=1, sa=40.0):
    """a flat band lying on the mesh of a round garment, between two of its fine rows, with the garment's own columns: it can neither float nor sink in"""
    C = list(g.sel.values())[-1][1][k.lod]; P = coarse(g, k.lod); n = normals(P, g.closed) * g.sg; i, j = rows; Q = np.stack([P[i] - n[i] * sink, P[i] + n[i] * th, P[j] + n[j] * th, P[j] - n[j] * sink])
    s = A.Sheets(k); s.add(Q, mat, rows=range(4), cols=C, flip=g.sg < 0, wm=wm, hm=wm, sa=sa); v = np.repeat(np.array([0, 0, 1, 1.0])[:, None], Q.shape[1], 1); al = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(Q[1], axis=0), axis=1))]); u = al / al[-1]
    s.pc.charts[-1].update(pp=dict(v=np.array([0, 0.2, 0.8, 1.0]), u=u, res=0 * v, D=0 * v, attrs=dict(v=v, s=np.repeat(al[None], 4, 0)), fn=web_fn)); s.emit(upto); return P, n


# ---------------------------------------------------------------- gloves
def tube(pts, r, n=9, m=6, cap=True, flat=1.0, up=None, butt=False):
    """finger: rounded tube through pts with radii r, closed tip; butt: closed at its root too"""
    full = G.smooth_path(pts, m); a = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]); b = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(full, axis=0), axis=1))]); rr = np.interp(b / b[-1], a / a[-1], r); Tn = np.gradient(full, axis=0); Tn /= np.linalg.norm(Tn, axis=1, keepdims=True)
    if up is None: _, N, B = geo.path_frames(full); B = np.cross(Tn, N)
    else: N = np.cross(up, Tn); N /= np.linalg.norm(N, axis=1, keepdims=True); B = np.cross(Tn, N)
    t = np.linspace(0, 2 * np.pi, n); P = full[:, None] + (N[:, None] * np.cos(t)[None, :, None] + B[:, None] * flat * np.sin(t)[None, :, None]) * rr[:, None, None]; end = lambda e, d, q, S_: [(e + d * q * h)[None, None] + (S_ - e) * f for h, f in ((0.45, 0.86), (0.78, 0.55), (0.92, 0.0))]
    if cap: P = np.concatenate([P] + end(full[-1], Tn[-1], rr[-1], P[-1:]))
    if butt: P = np.concatenate(end(full[0], -Tn[0], rr[0], P[:1])[::-1] + [P])
    return P


def close_on(m, sp, ph, cr, rf, hold, gap=False):
    """joint angles of one finger that closes joint by joint until it lies on what the hand holds: hold = (a, b, radius) in the hand's frame. cr: angles to start from and the most each may bend; gap: also how far the pads are from it"""
    a, b, r = hold; d = b - a; pos = np.array(m, float); an = 0.0; out = []; near = 9.0
    def dist(q): t = np.clip(((q - a) @ d) / max(d @ d, 1e-9), 0, 1); return np.linalg.norm(q - a - np.outer(t, d), axis=1).min()
    for j in range(3):
        L = ph[j] * (1.0 if j < 2 else 0.72); u = lambda g: v3(np.cos(g) * np.cos(sp), np.sin(sp) * np.cos(g), -np.sin(g)); best = cr[j][1]
        for g in np.arange(cr[j][0], cr[j][1] + 1, 1.5):
            if dist(pos + np.outer(np.linspace(0.35, 1, 9) * L, u(an + np.radians(g)))) < rf + r: best = max(g - 1.5, cr[j][0]); break
        an += np.radians(best); near = min(near, dist(pos + np.outer(np.linspace(0.35, 1, 9) * L, u(an))) - rf - r) if j else near; pos = pos + u(an) * L; out.append(best)
    return (out, near) if gap else out


def glove(k, p, side, W, R, curls, thumb, spread=0.0, rr=1.0, hold=None, tr=(0.0, 0.0, 0.0, 0.0)):
    """gauntlet at wrist W in the frame R (x to the knuckles, y to the thumb, z back of the hand). curls: (knuckle, middle, end) joint angles per finger, each (start, most) where the finger closes on
    `hold`; thumb: middle, end joint and tip in the hand's frame; tr: how far each finger is moved along y"""
    MC = [(3.80, 1.36, 0.02), (4.05, 0.46, 0.12), (3.90, -0.45, 0.06), (3.50, -1.28, -0.10)]; PH = [(1.95, 1.20, 0.95), (2.15, 1.35, 1.0), (2.0, 1.25, 1.0), (1.6, 0.95, 0.9)]; rad = [0.58, 0.60, 0.58, 0.51]; last = None
    if hold is not None: hold = ((hold[0] - W) @ R, (hold[1] - W) @ R, hold[2])
    x = np.array([-0.9, 0.0, 0.9, 1.9, 2.8, 3.6, 4.2, 4.55, 4.62]); hw = np.array([1.12, 1.18, 1.42, 1.72, 1.90, 1.92, 1.80, 1.45, 0.0]); th = np.array([0.95, 0.92, 0.92, 0.88, 0.82, 0.76, 0.62, 0.40, 0.0]); f = lambda y: PchipInterpolator(x, y)
    xx = np.concatenate([np.linspace(-0.9, 4.2, 34), [4.32, 4.45, 4.55, 4.60, 4.62]]); nn = 65; t = np.linspace(0, 2 * np.pi, nn); c, s = np.cos(t), np.sin(t); X = np.repeat(xx[:, None], nn, 1); Y = f(hw)(xx)[:, None] * np.sign(c) * np.abs(c) ** 0.78; Z = f(th)(xx)[:, None] * np.sign(s) * np.abs(s) ** 0.80
    cup = np.mean([curls[1][0]]) / 90.0; Z = Z - 0.30 * smoothstep(0.5, 4.5, X) * (Y / 1.9) ** 2 * (0.6 + cup) - 0.10 * smoothstep(1, 4.5, X); D = np.zeros_like(X)          # the palm hollows round what it holds
    for y0, x0 in ((1.36, 3.62), (0.46, 3.85), (-0.45, 3.70), (-1.28, 3.35)): D += 0.30 * gs((Y - y0) / 0.33) * gs((X - x0) / 0.55) * smoothstep(-0.1, 0.25, Z)          # four knuckles
    for y0 in (0.91, 0.0, -0.87): D -= 0.15 * gs((Y - y0) / 0.17) * smoothstep(2.5, 3.5, X) * smoothstep(-0.1, 0.25, Z)          # and the valleys that run back between them
    D += 0.34 * gs((X - 1.7) / 1.0) * gs((Y - 1.1) / 0.7) * (Z < 0.1) + 0.24 * gs((X - 1.4) / 1.1) * gs((Y + 1.1) / 0.6) * (Z < 0)          # ball of the thumb, heel of the hand
    for x0, a, tl in ((0.55, 0.12, -0.10), (1.35, 0.07, 0.2)): D += a * ridge((X - x0 - tl * Y) / 0.26) * np.clip(Z + 0.3, 0, 1)
    D += crumple(t[None] / (2 * np.pi) + 0 * X, X, 71 + side, 2.2, 0.8, 0.04); D *= smoothstep(4.62, 4.3, X)
    w = lambda Q: Q @ R.T + W
    fist = np.clip((np.mean(curls[1][0]) - 32) / 28, 0, 1); be = fist * math.radians(58) * smoothstep(2.7, 4.3, xx); dx = np.diff(xx, prepend=xx[0]); px, pz = xx[0] + np.cumsum(np.cos(be) * dx), -np.cumsum(np.sin(be) * dx); cb, sb = np.cos(be)[:, None], np.sin(be)[:, None]          # in a fist the row of knuckles bends down with the fingers
    out = w(np.stack([np.minimum(px, 3.7)[:, None] + 0 * X, 0 * X, np.maximum(pz, -0.5)[:, None] + 0 * X], -1)); g = Cloth(w(np.stack([px[:, None] + Z * sb, Y, pz[:, None] + Z * cb], -1)), D, out=out, attrs=dict(x=X, y=Y, z=Z))
    with k.use(gl=1.0): emit(k, g, 'glove', (9, 7, 4, 3), (16, 11, 6, 4), wm=2.0, fn=palm_fn, upto=2, keep_c=(0, 32))
    for i, (m, ph, cr, q) in enumerate(zip(MC, PH, curls, rad)):
        q *= rr; a = 0.0; m = v3(m[0], m[1] + tr[i], m[2]); sp = np.radians((1.5 - i) * spread); pt = [v3(m[0] - 1.35, m[1] * 0.90, m[2] - 0.55), v3(m[0] - 0.62, m[1] * 0.97, m[2] - 0.24), v3(m[0] + 0.02, m[1], m[2])]; pos = pt[-1].copy(); d = []
        if hold is not None and np.ndim(cr[0]):          # every finger closes for itself; one that would lie flush with its neighbour starts from another knuckle angle, as long as its pads stay on the grip
            r_ = q * 0.95 - 0.04; c0, g0 = close_on(m, sp, ph, cr, r_, hold, True); T_ = [(c0, g0)] + [close_on(m, sp, ph, [(c0[0] + x, c0[0] + x)] + list(cr[1:]), r_, hold, True) for x in (-3, 3, -6, 6, -9, 9, -12, 12)]; ok_ = [c for c, g in T_ if (g <= max(g0, 0) + 0.10 and g >= min(g0, 0) - 0.10)]
            cr = next((c for c in ok_ if last is None or abs(c[1] - last) >= 5), max(ok_, key=lambda c: abs(c[1] - last)) if last is not None else c0); last = cr[1]
        for j in range(3): a += np.radians(cr[j]); dd = v3(np.cos(a) * np.cos(sp), np.sin(sp) * np.cos(a), -np.sin(a)); pos = pos + dd * ph[j] * (1.0 if j < 2 else 0.72); d.append(pos.copy())
        pt = np.array(pt + d); P = tube(pt, [q * 0.62, q * 0.92, q * 1.07, q * 1.0, q * 0.92, q * 0.80], 17, 6, up=v3(0, 1, 0)); n = len(P); s_ = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P.mean(1), axis=0), axis=1))]); sv = np.repeat(s_[:, None], 17, 1); u = np.repeat(np.linspace(0, 1, 17)[None], n, 0)
        jn = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pt, axis=0), axis=1))]); D = 0 * sv
        for e in (jn[3], jn[4]): D += 0.15 * gs((sv - e) / 0.30) + 0.05 * (ridge((sv - e - 0.38) / 0.14) + ridge((sv - e + 0.36) / 0.14))          # joints: thick leather gathers on both sides
        D *= smoothstep(s_[-1], s_[-1] - 0.5, sv)
        with k.use(gl=2.0): emit(k, Cloth(w(P), D, attrs=dict(x=sv, y=u, z=0 * u)), 'glove', (9, 6, 4, 3), (10, 5, 4, 3), wm=1.7, upto=2, fn=finger_fn)
    pt = np.array([(0.35, 0.35, -0.30), (1.15, 0.95, -0.42), (1.85, 1.50, -0.50)] + [tuple(q) for q in thumb], float); P = tube(pt, [0.70, 0.95, 0.90, 0.72, 0.68, 0.54][:len(pt)], 17, 6, butt=True); s_ = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P.mean(1), axis=0), axis=1))]); sv = np.repeat(s_[:, None], 17, 1); u = np.repeat(np.linspace(0, 1, 17)[None], len(P), 0); jn = np.cumsum(np.linalg.norm(np.diff(pt, axis=0), axis=1)) + 0.65; D = 0.13 * gs((sv - jn[3]) / 0.35) + 0.05 * ridge((sv - jn[3] + 0.45) / 0.16) + 0.05 * ridge((sv - jn[3] - 0.45) / 0.16); D *= smoothstep(s_[-1], s_[-1] - 0.5, sv)
    with k.use(gl=2.0): emit(k, Cloth(w(P), D, attrs=dict(x=sv, y=u, z=0 * u)), 'glove', (10, 7, 4, 3), (11, 6, 4, 3), wm=1.7, upto=2, fn=finger_fn)


def cuff(k, p, sl, W, R, seed, fur, L=6.6):
    """the gauntlet's stiff flare over the sleeve: from the wrist back along the forearm, with its wrist strap"""
    e, Tn, O, H, r = sl.end; ax = unit(sl.J[1] - W); hx = R[:, 0]; J = [W + hx * 0.55, W - hx * 0.35 + ax * 0.5, W + ax * L]; q = np.linspace(0, 1, 53); c = np.array([(1 - t) ** 2 * J[0] + 2 * t * (1 - t) * J[1] + t * t * J[2] for t in q]); Tn = np.gradient(c, axis=0); Tn /= np.linalg.norm(Tn, axis=1, keepdims=True); up = R[:, 2]
    N = np.cross(up, Tn); N /= np.linalg.norm(N, axis=1, keepdims=True); B = np.cross(Tn, N); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]); L = s[-1]; ra = along([0, 0.35, 0.9, 1.5, 3.2, L - 0.4, L], [1.12, 1.27, 1.26, 1.36, 2.05, 2.62, 2.66])(s); rb = along([0, 0.35, 0.9, 1.5, 3.2, L - 0.4, L], [0.86, 1.02, 1.06, 1.22, 1.95, 2.48, 2.52])(s); n = 49; t = np.linspace(0, 2 * np.pi, n); P = c[:, None] + N[:, None] * (np.cos(t)[None] * ra[:, None])[..., None] + B[:, None] * (np.sin(t)[None] * rb[:, None])[..., None]
    u = np.repeat(np.linspace(0, 1, n)[None], len(q), 0); sv = np.repeat(s[:, None], n, 1); rng = np.random.default_rng(seed); D = 0 * u
    for i in range(4): D += fold(u, sv, rng.uniform(0, 1), rng.uniform(1.9, 2.8), 0.34, rng.uniform(0.2, 0.4), 0.15, rng.uniform(-1, 1))
    for i in range(4): D += 0.16 * ridge(wrap(u - rng.uniform(0, 1) - 0.01 * sv) / 0.05) * smoothstep(1.6, 3.0, sv) * smoothstep(L + 1, 3.2, sv)
    D += crumple(u, sv, seed + 3, 2.4, 0.5, 0.07) * smoothstep(1.2, 2.2, sv); g = Cloth(P, D, attrs=dict(u=u, s=sv, e=L - sv)); i0, i1 = (int(np.argmin(np.abs(s - v))) for v in (0.70, 1.22))
    with k.use(gl=3.0): emit(k, g, 'glove', (7, 6, 4, 3), (15, 11, 7, 4), wm=1.5, fn=cuff_fn, upto=2, keep_r=(i0, i1))
    Q, nq = band(k, g, (i0, i1), 'gogpad', 0.07, upto=1); b = np.argmax((nq[(i0 + i1) // 2] * (R[:, 2] * 0.9 + v3(0, 0, 0.5))).sum(1)); m = (Q[i0, b] + Q[i1, b]) / 2 + nq[i0, b] * 0.06; buckle(k, m, nq[i0, b], np.gradient(Q[i0], axis=0)[b], 0.36, 0.40, 'brass', upto=0)          # drawn in at the wrist, the buckle on the back
    e = g.P[-1]; cc = c[-1]; lip = np.stack([e, cc + (e - cc) * 0.97 + Tn[-1] * 0.12, cc + (e - cc) * 0.90 + Tn[-1] * 0.04, cc + (e - cc) * 0.72 - Tn[-1] * 1.0]); G_ = Cloth(lip, out=np.repeat((cc - Tn[-1] * 2)[None, None], 4, 0)); emit(k, G_, 'lining' if fur else 'glove', (4, 3, 2, 2), (15, 11, 7, 4), wm=1.2, upto=1)
    if fur: tufts(k, g.P[-1], lambda q: unit(Tn[-1] * 0.8 + unit(q - cc) * 0.5), 6, 0.45, 0.17, seed + 9, 'lining')


def tufts(k, ring, dirf, n, L, w, seed, mat='fur', upto=1, grp=4, cen=None, jit=0.16):
    """fur that breaks the outline: n clumps along a line, each of three to five leaves that lean the same way. ring (m, 3) points, dirf(p) -> direction; L, w: length and half width of a leaf"""
    rng = np.random.default_rng(seed); ring = np.asarray(ring, float); step = 2 if k.lod else 1; al = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(ring, axis=0), axis=1))]); P_ = lambda a: np.array([np.interp(a, al, ring[:, b]) for b in range(3)])
    for h in range(grp):
        pc = G.Piece(); c = pc.chart(1.0, 1.4, mat, tuft=k.stack[-1][0] @ np.asarray(ring.mean(0) if cen is None else cen, float) + k.stack[-1][1]); V = []; Tt = []; F = []
        for i in range(h, n, grp):
            a0 = (i + 0.5 + rng.uniform(-0.40, 0.40)) / n * al[-1]; d0 = unit(np.asarray(dirf(P_(a0)), float) + rng.normal(0, jit, 3)); m_ = rng.integers(3, 6); big = rng.uniform(0.75, 1.25); lf = [(rng.uniform(-0.3, 0.3), rng.uniform(0.75, 1.15), rng.normal(0, 0.10, 3)) for _ in range(m_)]
            if k.lod and i % (2 * grp) >= grp: continue
            for j, (o, sc, jd) in enumerate(lf):
                f_ = (j - (m_ - 1) / 2); q = P_(np.clip(a0 + (f_ + o) * w * 1.7 * step, 0, al[-1])); d = unit(d0 + jd); tg = P_(min(a0 + 0.1, al[-1])) - P_(max(a0 - 0.1, 0)); a = tg - d * (tg @ d); a = unit(a); b = np.cross(d, a); ll = L * big * sc * (1 - 0.10 * abs(f_)); ww = w * (0.7 + 0.3 * sc) * (1.0 if k.lod == 0 else 1.5)
                m = len(V); q = q - d * ll * 0.40; V += [q + a * ww, q + b * ww * 0.62, q - a * ww, q + d * ll * 1.30]; Tt += [(0.02, 0), (0.5, 0), (0.98, 0), (0.5, 1)]; F += [(m, m + 1, m + 3), (m + 1, m + 2, m + 3), (m + 2, m, m + 3)]
        if V: pc.put(V, np.clip(Tt, 0, 1), F, c, 80.0)
        k.emit(pc, upto)


# ---------------------------------------------------------------- head
def smin(a, b, k): h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1); return b + (a - b) * h - k * h * (1 - h)
def ell(P, c, r): q = (P - c) / r; l = np.linalg.norm(q, axis=-1); return (l - 1) * l / np.maximum(np.linalg.norm(q / r, axis=-1), 1e-6)
def cap(P, a, b, r0, r1=None): a, b = v3(*a), v3(*b); d = b - a; t = np.clip(((P - a) @ d) / (d @ d), 0, 1); return np.linalg.norm(P - a - t[..., None] * d, axis=-1) - (r0 + ((r1 if r1 is not None else r0) - r0) * t)


def skull(P, neck=True):
    """distance to a man's head, origin between the eyes (front of the cornea), +x out of the face, u; bare face with nose, cheekbones, jaw, lips"""
    Q = P.copy(); Q[..., 1] = np.abs(Q[..., 1]); d = ell(Q, v3(-3.95, 0, 1.25), v3(3.95, 3.02, 3.40)); d = smin(d, ell(Q, v3(-2.0, 0, -1.0), v3(2.05, 2.45, 3.1)), 0.7); d = smin(d, cap(Q, (-3.2, 2.05, -2.5), (-0.75, 0.75, -4.0), 0.55, 0.50), 0.8)
    d = smin(d, ell(Q, v3(-0.45, 0, -4.05), v3(0.68, 0.82, 0.55)), 0.35); d = smin(d, ell(Q, v3(-0.98, 1.76, -1.05), v3(0.78, 0.68, 0.62)), 0.50); d = smin(d, cap(Q, (-1.3, 2.16, -0.85), (-3.0, 2.70, -0.55), 0.32), 0.5); d = smin(d, cap(Q, (0.02, 0.35, 0.78), (-0.55, 1.95, 0.72), 0.42, 0.36), 0.35)
    d = -smin(-d, ell(Q, v3(0.35, 1.28, -0.05), v3(0.85, 0.72, 0.50)), 0.3)          # eye sockets
    d = smin(d, cap(Q, (0.02, 0, 0.45), (0.98, 0, -1.42), 0.27, 0.36), 0.22); d = smin(d, ell(Q, v3(0.45, 0.42, -1.55), v3(0.42, 0.30, 0.30)), 0.15); d = smin(d, ell(Q, v3(-0.15, 0, -2.55), v3(0.62, 1.05, 0.95)), 0.4); d = smin(d, ell(Q, v3(0.38, 0, -2.45), v3(0.22, 0.75, 0.20)), 0.15); d = smin(d, ell(Q, v3(0.34, 0, -2.88), v3(0.22, 0.62, 0.20)), 0.12)
    if neck: d = smin(d, cap(Q, (-4.5, 0, -2.0), (-4.7, 0, -9.0), 2.15, 2.3), 0.8)
    return d


def cast(d, c, sdf, rmax=8.0, n=70):
    """distance along the rays c + r d to the outermost surface"""
    sh = d.shape[:-1]; d = d.reshape(-1, 3); c = np.broadcast_to(np.asarray(c, float), d.shape); r = np.linspace(rmax, 0.05, n); hi = np.full(len(d), rmax); lo = np.full(len(d), 0.05); open_ = np.ones(len(d), bool)
    for a, b in zip(r[:-1], r[1:]):
        i = np.flatnonzero(open_)
        if not len(i): break
        ins = sdf(c[i] + d[i] * b) < 0; hi[i[ins]], lo[i[ins]] = a, b; open_[i[ins]] = False
    for _ in range(14): m = (hi + lo) / 2; ins = sdf(c + d * m[:, None]) < 0; lo = np.where(ins, m, lo); hi = np.where(ins, hi, m)
    return ((hi + lo) / 2).reshape(sh)


HC = v3(-3.0, 0, -0.3)          # the head's rays start here
STRAP_Z = lambda a: 0.10 + 0.75 * smoothstep(np.radians(60), np.radians(180), np.where(a > np.pi, 2 * np.pi - a, a))          # height of the goggle strap at angle a (0 .. 2 pi) about (-3, 0): a little higher behind


def head_frame(p):
    e = p['eye'] + v3(p['head'], 0, 0); piv = v3(-p['head'], 0, 0); R = geo.rot('z', p['yaw']) @ geo.rot('y', -p['pitch']) @ geo.rot('x', p['roll']); return R, e + piv - R @ piv          # turned about the eye, so that both lenses keep their distance from it


def head(k, p, seed):
    """face, helmet, its rolled or furred edge, chin strap, goggles. Returns the points of the emitted head in the head's frame"""
    R, o = head_frame(p); w = lambda Q: Q @ R.T + o; loc = lambda Q: (Q.reshape(-1, 3) - o) @ R; gb = p['nat'] == 'gb'; f0 = unit(v3(1, 0, -0.10)); sdir = v3(0, 1, 0); up = np.cross(f0, sdir)
    # opening of the helmet: angle from the straight-ahead axis for every direction round it (0 = left, 90 = up)
    edge = lambda a: np.radians(along([-180, -90, -45, -10, 20, 50, 90, 130, 160, 190, 225, 270, 360], [58, 56, 57, 60, 62, 54, 43, 54, 62, 60, 57, 56, 58])(np.degrees(a)))
    i0 = len(k.V)          # face: what goggles and scarf leave free
    a = np.linspace(0, 2 * np.pi, 97); fr = np.linspace(0.0, 1.0, 65); E = R.T @ (p['eye'] - o); lim = np.radians(along([0, 45, 90, 135, 180, 225, 270, 315, 360], [132, 112, 80, 112, 132, 122, 90, 122, 132])(np.degrees(a))); be = fr[:, None] * lim[None]; dd = np.cos(be)[..., None] * v3(1, 0, 0) + np.sin(be)[..., None] * (np.cos(a)[None, :, None] * sdir + np.sin(a)[None, :, None] * v3(0, 0, 1)); r = cast(dd, E, skull)
    r = np.where(dd[..., 2] < -0.05, np.minimum(r, ndimage.gaussian_filter(np.concatenate([r[:, :-1]] * 3, 1), (1.2, 1.6), mode='nearest')[:, 96:193] + 0.10), r)          # no step under the nose: the shell never turns to the eye
    q = E + dd * r[..., None] - HC; q /= np.linalg.norm(q, axis=2, keepdims=True); al = np.arctan2(q @ up, q @ sdir); r = r - 0.03 - 0.26 * smoothstep(0.03, 0.14, np.arccos(np.clip(q @ f0, -1, 1)) - edge(al)); P = E + dd * r[..., None]          # it dips under the helmet
    face = Cloth(w(P), eye=p['eye'], attrs=dict(x=P[..., 0], y=P[..., 1], z=P[..., 2]))
    with k.use(head=1): emit(k, face, 'skin', (14, 11, 7, 4), (26, 20, 13, 8), wm=1.6, sa=80, keep_c=(64, 69, 72, 75, 80), kq=3)          # the nose keeps its width
    # helmet: one shell from the opening round to the back of the head, down into the collar
    n = 129; a = np.linspace(-np.pi / 2, 1.5 * np.pi, n); t = np.linspace(0, 1, 97); e0 = edge(np.where(a > np.pi, a - 2 * np.pi, a)); be = e0[None] + (np.pi - e0[None]) * (t[:, None] ** 1.05); be[0] = e0 - 0.055; dd = np.cos(be)[..., None] * f0 + np.sin(be)[..., None] * (np.cos(a)[None, :, None] * sdir + np.sin(a)[None, :, None] * up)
    r = np.minimum(cast(dd, HC, skull), along([-1, -0.72, -0.35, 1], [5.4, 5.2, 7.5, 8])(dd[..., 2])); P = HC + dd * r[..., None]; q = P - E; l_ = np.linalg.norm(q, axis=2); q = q / l_[..., None]; free = smoothstep(-0.72, -0.60, dd[..., 2]); P = E + q * (l_ + (np.maximum(cast(q, E, skull, 9.0), l_) - l_) * free)[..., None]; X, Y, Z = P[..., 0], P[..., 1], P[..., 2]; s = (be - e0[None]) * r
    D = 0.27 + 0 * r; ay = np.abs(Y); D += 0.34 * gs((X + 3.55) / 0.95) * gs((Z + 0.35) / 1.15) * smoothstep(2.0, 2.7, ay)          # ears under the leather
    D += 0.07 * smoothstep(0.62, 0.45, ay) * smoothstep(0.5, 1.5, Z)          # centre strip
    for (x0, z0, tx, tz, l, h_) in ((-1.6, 2.6, 0.5, 1, 1.5, 0.12), (-4.9, 0.4, -0.35, 1, 1.9, 0.15), (-5.8, -1.2, 0.2, 1, 1.6, 0.14), (-2.6, -2.2, 1, 0.35, 1.7, 0.16), (-3.9, -2.9, 1, 0.1, 1.9, 0.18), (-6.2, 1.6, 1, 0.5, 1.7, 0.09)):
        q = np.hypot(tx, tz); tx_, tz_ = tx / q, tz / q; al = (X - x0) * tx_ + (Z - z0) * tz_; ac = -(X - x0) * tz_ + (Z - z0) * tx_; D += h_ * ridge((ac + 0.06 * al ** 2 * np.sign(Y + 0.01)) / 0.34) * np.clip(1 - (al / l) ** 2, 0, 1) * smoothstep(0.8, 1.6, ay)
    D += crumple(np.arctan2(Y, X + 3.5) / (2 * np.pi), Z, seed, 3.0, 0.45, 0.10) + 0.13 * gs((s - 0.18) / 0.22); D *= along([0, 0.12, 0.45, 1.0, 9], [0.52, 0.72, 0.92, 1, 1])(np.clip(s, 0, 9)); D[-1] = D[-2].mean(); D[0] = -0.26; g = Cloth(w(P), D, eye=p['eye'], attrs=dict(x=X, y=Y, z=Z, s=s, band=Z - STRAP_Z(np.arctan2(Y, X + 3.0) % (2 * np.pi)))); g.out = (2.4, 1.5)
    with k.use(head=1): emit(k, g, 'helmet', (15, 11, 9, 8), (28, 18, 13, 10), wm=1.35, fn=helmet_fn, sa=80, keep_r=(1,))
    pts = [loc(coarse(face, k.lod)), loc(coarse(g, k.lod))]
    # the edge of the opening: rolled leather (British) or a band of fur (German), wide enough to hide where skin and leather meet
    wd, ht = (0.34, 0.20) if gb else (0.50, 0.32); cg = coarse(g, min(k.lod, 1)); s0 = np.array([np.interp(wd, s[:, h], np.arange(len(s))) for h in range(n)]); at_ = lambda S_: np.stack([[np.interp(S_[h], np.arange(len(s)), cg[:, h, b]) for b in range(3)] for h in range(n)]); e1 = at_(s0); b1 = at_(np.ones(n)); d0 = b1 + (b1 - e1) * (0.95 if gb else 0.80); d0 = (d0 - o) @ R - E; d0 /= np.linalg.norm(d0, axis=1, keepdims=True); e0_ = w(E + d0 * (cast(d0, E, skull) - 0.42)[:, None]); t_ = np.array([0, 0.12, 0.40, 0.75, 1.0])[:, None, None]
    q = e0_[None] + (e1 - e0_)[None] * t_; ry = q - p['eye']; ry /= np.linalg.norm(ry, axis=2, keepdims=True); hv = np.arange(n) / (n - 1.0) * 2 * np.pi; q = q + ry * (np.array([0, 0.42, 0.36, 0.12, -0.10])[:, None, None] + np.array([0, 0.85, 1.0, 0.80, 0])[:, None, None] * (ht + (0 * hv if gb else 0.07 * np.sin(hv * 21) * np.sin(hv * 8 + 1)))[None, :, None]); q[:, -1] = q[:, 0]; roll = Cloth(q, eye=p['eye'])
    with k.use(head=1):
        emit(k, roll, 'helmet' if gb else 'lining', (5, 5, 3, 2), (28, 18, 13, 10), wm=1.2, upto=2, cols=list(g.sel.values())[-1][1]); pts.append(loc(coarse(roll, k.lod)))
    pts = np.vstack(pts); i1 = len(k.V); hit = lambda O, d: outer(kk, i0, w(O), d @ R.T); kk = type('K', (), dict(V=k.V[:i1], F=k.F[:i1])); goggles(k, p, hit, R, o, w, gb); chin(k, p, hit, R, o, w, E); return g, pts, R, o


def chin(k, p, hit, R, o, w, E):
    """chin strap from below the ear pads into the scarf, a small buckle on the left"""
    for sd in (1, -1):
        t = np.linspace(0, 1, 13); C = np.column_stack([-3.05 + 1.55 * t ** 1.2, 0 * t, -1.20 - 2.0 * t]); y = hit(C, np.repeat(v3(0, sd, 0)[None], 13, 0)); C[:, 1] = y * sd; T0 = np.gradient(C, axis=0); a0 = np.cross(T0, v3(0, sd, 0)); a0 /= np.linalg.norm(a0, axis=1, keepdims=True); y = np.max([hit((C + a0 * f_) * [1, 0, 1], np.repeat(v3(0, sd, 0)[None], 13, 0)) for f_ in (-0.24, 0.0, 0.24)], 0); C[:, 1] = ndimage.gaussian_filter1d(ndimage.maximum_filter1d(y, 3, mode='nearest'), 1.0, mode='nearest') * sd
        ry = C - E; ry /= np.linalg.norm(ry, axis=1, keepdims=True); T_ = np.gradient(C, axis=0); nn = v3(-0.12, sd, -0.12) + 0 * ry; nn /= np.linalg.norm(nn, axis=1, keepdims=True); ax = np.cross(T_, nn); ax /= np.linalg.norm(ax, axis=1, keepdims=True); W_ = 0.23; rows = np.stack([C + ax * s_ * (W_ + e_) + nn * h_ - ry * r_ for s_, e_, h_, r_ in ((-1, 0.03, 0.05, 0.30), (-1, 0, 0.07, 0), (1, 0, 0.07, 0), (1, 0.03, 0.05, 0.30))]); v = np.repeat(np.array([0, 0, 1, 1.0])[:, None], 13, 1); s = np.repeat(np.linspace(0, 2.6, 13)[None], 4, 0)
        with k.use(head=1): emit(k, Cloth(w(rows), closed=False, out=w(C - ry * 3)[None].repeat(4, 0), attrs=dict(v=v, s=s)), 'gogpad', (4, 4, 2, 2), (6, 4, 2, 1), wm=1.7, sa=40, upto=1, fn=web_fn)
        if sd > 0:
            n_ = R @ nn[3]; k_ = w((C[3] + nn[3] * 0.0)[None])[0]
            with k.use(head=1): buckle(k, k_, n_, R @ T_[3], 0.26, 0.34, 'brass', upto=0)


def goggles(k, p, hit, R, o, w, gb):
    P = np.linspace(0, 2 * np.pi, 41); c, s = np.cos(P), np.sin(P); splay = 13.0 if gb else 16.0
    with k.use(head=1):
        for sd in (1, -1):
            Rg = geo.rot('z', sd * splay) @ geo.rot('y', 4.0); cen = v3(0.35, sd * 1.32, -0.02); a, b = (1.06, 0.92) if gb else (0.98, 0.98); ex = 0.80 if gb else 1.0; cx, sy = np.sign(c) * np.abs(c) ** ex, np.sign(s) * np.abs(s) ** ex
            def ring(x, f, dy=0.0): return cen + (np.column_stack([np.full(41, x), cx * a * f * (1 - 0.6 * max(f - 1.05, 0) * np.clip(-cx * sd * 1.6, 0, 1)), sy * b * f])) @ Rg.T
            pad = np.stack([ring(-1.5, 1.34), ring(-0.62, 1.32), ring(-0.38, 1.27), ring(-0.22, 1.17), ring(-0.16, 1.06)]); emit(k, Cloth(w(pad), out=w(cen + v3(-1.2, 0, 0))), 'gogpad', (4, 4, 3, 2), (18, 12, 8, 5), wm=2.0, upto=2)          # leather or fur mask on the face
            cup = np.stack([ring(-0.20, 1.09), ring(0.12, 1.03), ring(0.26, 1.03), ring(0.35, 0.98), ring(0.37, 0.90)]); emit(k, Cloth(w(cup), out=w(cen + v3(-0.8, 0, 0))), 'frame', (4, 4, 3, 2), (18, 12, 8, 5), wm=2.0, upto=2)
            t = np.array([0, 0.25, 0.48, 0.70, 0.92, 0.965]); len_ = np.stack([ring(0.385 + 0.10 * (1 - (q / 0.92) ** 2) if q < 0.93 else 0.31, q) for q in t[::-1]]); emit(k, Cloth(w(len_), out=w(cen + v3(-3, 0, 0)), attrs=dict(r=np.repeat(t[::-1, None], 41, 1), h=t[::-1, None] * s[None], a=t[::-1, None] * c[None])), 'lens', (3, 3, 2, 2), (18, 12, 8, 5), wm=2.0, upto=2)
        q = np.linspace(-1, 1, 9); br = np.stack([np.column_stack([0.42 + 0.10 * (1 - q * q) + dx, q * 0.42, 0.20 + dz + 0.10 * (1 - q * q)]) for dx, dz in ((-0.5, 0.30), (-0.05, 0.22), (0.0, 0.0), (-0.05, -0.22), (-0.5, -0.30))]); emit(k, Cloth(w(br), closed=False, out=w(v3(-1, 0, 0.2))), 'frame', (5, 3, 3, 2), (5, 3, 2, 1), upto=1)
        # elastic strap: a taut line round the emitted helmet, both edges sunk into it so that no sky shows behind; the far LODs have it painted on the helmet as well
        ang = np.radians(np.linspace(40, 320, 71)); e_ = (0.38, 0.30, -0.30, -0.38); st = []
        rr = np.stack([hit(np.column_stack([0 * ang - 3.0, 0 * ang, STRAP_Z(ang) + dz]), np.column_stack([np.cos(ang), np.sin(ang), 0 * ang])) for dz in (0.30, 0.15, 0.0, -0.15, -0.30)]); rr = np.stack([rr[:3].max(0), rr[2:].max(0)])
        for dz, b_, h_ in zip(e_, (0, 0, 1, 1), (-0.18, 0.03, 0.03, -0.18)): q = ndimage.gaussian_filter1d(ndimage.maximum_filter1d(rr[b_], 3, mode='nearest'), 0.8, mode='nearest') + h_ + (0.09 * gs((np.minimum(ang, 2 * np.pi - ang) - np.radians(62)) / 0.32) if h_ > 0 else 0); st.append(np.column_stack([-3.0 + q * np.cos(ang), q * np.sin(ang), STRAP_Z(ang) + dz]))
        st = np.stack(st); emit(k, Cloth(w(st), closed=False, out=w(v3(-3.0, 0, 0))), 'strap', (4, 4, 2, 2), (24, 15, 10, 5), wm=1.6, upto=1, sa=35)


# ---------------------------------------------------------------- fur collar and scarf
def yoke(p, to, seed):
    """the lying part of the fur collar: follows the coat over chest, shoulders and back, and closes the neck inside. This is what he sees below his own chin; it is not part of the head"""
    P0 = to.P0[::-1]; ZN = to.P0[-1]; c = ZN.mean(0); n = P0.shape[1]; th = np.linspace(-np.pi, np.pi, n); aq = np.degrees(np.abs(th)); S_ = np.concatenate([np.zeros((1, n)), np.cumsum(np.linalg.norm(np.diff(P0, axis=0), axis=2), 0)]); wd = along([0, 14, 45, 90, 135, 180], p['fur'])(aq); nn = to.n[::-1]
    t = np.linspace(1, 0, 37); Q = np.empty((37, n, 3)); N = np.empty_like(Q)
    for h in range(n):
        d = wd[h] * t
        for b in range(3): Q[:, h, b] = np.interp(d, S_[:, h], P0[:, h, b]); N[:, h, b] = np.interp(d, S_[:, h], ndimage.gaussian_filter1d(nn[:, h, b], 3.0, mode='nearest'))
    N /= np.linalg.norm(N, axis=2, keepdims=True); lift = along([0, 0.10, 0.28, 0.6, 1.0], [0.02, 0.55, 0.80, 0.72, 0.55])(1 - t)[:, None]; lift = lift * ((0.80 + 0.20 * smoothstep(5, 30, aq)) * (1 - (0.25 if p['nat'] == 'gb' else 0.15) * smoothstep(125, 160, aq)))[None]; Q = Q + N * lift[..., None]
    f = np.linspace(1, 0, 15)[1:]; top = Q[-1]; m = c + v3(0, 0, -p['bowl']); cap_ = m + (top - m) * f[:, None, None]; cap_[..., 2] = m[2] + (top[None, :, 2] - m[2]) * (f ** 1.6)[:, None]; Q = np.concatenate([Q, cap_]); v = np.concatenate([1 - t, 1 + (1 - f)]); u = np.repeat((th / (2 * np.pi))[None], len(v), 0); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=2).mean(1))]); s = np.repeat(s[:, None], n, 1)
    D = crumple(u, s, seed + 40, 7.0, 0.40, 0.30, 0.9) + crumple(u, s, seed + 42, 13.0, 0.5, 0.08, 0.9) + 0.08; D *= along([0, 0.10, 0.3, 1.0, 1.4, 2.0], [0.0, 0.6, 1, 1, 0.6, 0.0])(v)[:, None]; D[-1] = 0; D = D * (1 - 0.5 * smoothstep(125, 160, aq))[None]
    g = Cloth(Q, D, out=np.repeat((c - v3(0, 0, 4))[None, None], len(Q), 0), attrs=dict(u=u, s=s, own=np.repeat(smoothstep(0.15, 0.50, v)[:, None], n, 1))); g.c = c; g.v = v; up = g.n[..., 2] > 0.25; up[:5] = False; from scipy.interpolate import LinearNDInterpolator, NearestNDInterpolator; q = g.P[up]; A_, B_ = LinearNDInterpolator(q[:, :2], q[:, 2]), NearestNDInterpolator(q[:, :2], q[:, 2]); g.H = lambda x, y: (lambda z: np.where(np.isnan(z), B_(x, y), z))(A_(x, y)); return g


def leaf(p, to, seed):
    """the leather leaf the fur is sewn on: shows as a border under it"""
    P0 = to.P[::-1]; n = P0.shape[1]; aq = np.degrees(np.abs(np.linspace(-np.pi, np.pi, n))); wr = lambda A_, s_: ndimage.gaussian_filter(np.concatenate([A_[:, :-1]] * 3, 1), s_, mode='nearest')[:, n - 1:2 * n - 1]; S_ = np.concatenate([np.zeros((1, n)), np.cumsum(np.linalg.norm(np.diff(P0, axis=0), axis=2), 0)]); wd = along([0, 14, 45, 90, 135, 180], np.array(p['fur']) + [0.5, 1.5, 1.0, 0.7, 0.7, 0.8])(aq); d = np.array([0.0, 0.0, 0.14, 0.5, 1.6]); h_ = (-0.10, 0.20, 0.27, 0.30, 0.15); Q = np.empty((5, n, 3)); base = wr(to.P[::-1], (2, 2, 0)); nn = to.n[::-1]
    for h in range(n):
        for b in range(3): Q[:, h, b] = np.interp(wd[h] - d, S_[:, h], base[:, h, b]) + np.interp(wd[h] - d, S_[:, h], nn[:, h, b]) * h_
    return Cloth(Q, out=np.repeat(Q.mean((0, 1))[None, None] - v3(0, 0, 3), 5, 0), attrs=dict(e=np.repeat(d[:, None], n, 1), u=np.repeat(np.linspace(0, 1, n)[None], 5, 0)))


def ends(p, yk, seed):
    """the scarf's two ends crossed over the breast bone between the fur, their rims pressed into it"""
    out = []; x1 = yk.P[:12, yk.P.shape[1] // 2, 0].max()          # the fur's front edge
    for i, sd in ((0, -1), (1, 1)):
        t = np.linspace(0, 1, 49); b = np.linspace(-1, 1, 33); x = yk.c[0] + 2.0 + (x1 - 0.15 - yk.c[0] - 2.0) * t; yc = sd * (0.86 - 1.26 * smoothstep(0.0, 0.95, t)); hw = 0.5 + 0.62 * smoothstep(0.0, 0.2, t) - 0.22 * smoothstep(0.35, 0.8, t) - 0.50 * smoothstep(0.78, 1.0, t); X, B = np.meshgrid(x, b, indexing='ij'); Y = yc[:, None] + hw[:, None] * B; X = X - 0.25 * np.abs(B) ** 2 * smoothstep(0.7, 1, t)[:, None]; Z = ndimage.gaussian_filter(yk.H(X, Y), (4, 5), mode='nearest')
        rim = 1 - np.abs(B) ** 4; Z = Z + 0.20 + 0.30 * i + (0.34 + 0.06 * i) * rim - 0.42 * (1 - rim); T_ = np.repeat(t[:, None], 33, 1); Z = Z - 1.1 * smoothstep(0.80, 1.0, T_) ** 2 - 1.5 * smoothstep(0.20, 0.0, T_) ** 1.5; rng = np.random.default_rng(seed + i); D = 0 * Z
        for b0 in (-0.62, -0.22, 0.20, 0.60): D += rng.uniform(0.15, 0.21) * ridge((B - b0 - rng.uniform(-0.25, 0.25) * (T_ - 0.5) - 0.06 * np.sin(T_ * 7 + b0 * 9)) / rng.uniform(0.13, 0.17)) * smoothstep(1.0, 0.8, np.abs(B)) * smoothstep(rng.uniform(-0.1, 0.1), rng.uniform(0.15, 0.3), T_) * smoothstep(1.0, 0.8, T_)
        D += crumple(B * 0.4, T_ * 6, seed + 5 + i, 3.0, 0.6, 0.05, per=False) * smoothstep(1.0, 0.8, np.abs(B)); P = np.stack([X, Y, Z], -1); out.append(Cloth(P, D, closed=False, out=P - v3(0, 0, 5), attrs=dict(u=B, z=T_ * 6, own=smoothstep(1.0, 0.8, T_))))
    return out


def scarf(k, p, R, o, seed, yk):
    """wool scarf wound over the chin: from inside the collar up to the wings of the nose"""
    n = 113; a = np.linspace(-np.pi, np.pi, n); t = np.linspace(0, 1, 57); q = np.degrees(np.abs(a)); zt = along([0, 14, 28, 50, 80, 120, 180], [-1.78, -1.80, -1.96, -2.12, -2.5, -3.2, -3.6])(q); E = R.T @ (p['eye'] - o); ca, sa_ = np.cos(a), np.sin(a)
    d = np.stack([ca, sa_, 0 * a], -1); c0 = np.column_stack([np.full(n, -3.0), 0 * a, zt]); rt = lambda s_: ndimage.gaussian_filter1d(ndimage.maximum_filter1d(np.minimum(cast(d, c0, skull, 7.0), 3.62), 9, mode='wrap'), s_, mode='wrap'); top = c0 + d * (rt(2.0) + 0.02)[:, None]; zb = float((R.T @ (v3(41.2 if p['nat'] == 'gb' else yk.c[0] + 4.4, 0, float(yk.H(yk.c[0] + 4.2, 0.0))) - o))[2]) - 0.7; base = np.column_stack([-3.9 + ca * np.where(ca > 0, 4.35, 2.8 if p['nat'] == 'gb' else 1.6), 3.4 * sa_, np.full(n, zb)]); P = base[None] + (top - base)[None] * t[:, None, None]; dr = P - E; L0 = np.linalg.norm(dr, axis=2); dr /= L0[..., None]
    hid = smoothstep(-0.35, -0.65, ca)[None] * smoothstep(0.80, 0.55, t)[:, None]; r = L0 + np.maximum(cast(dr, E, skull, 9.0) + 0.02 - L0, 0) * (1 - hid) + along([0, 0.35, 0.70, 0.88, 1.0], [0.0, 0.05, 0.22, 0.22, 0.05])(t)[:, None] * (1 + 0.25 * ca + 1.3 * smoothstep(0.35, -0.2, ca) * smoothstep(-0.95, -0.55, ca))[None]; r[:-6] = (0.35 * r + 0.65 * np.maximum(r * 0.985, 0.12 + ndimage.gaussian_filter(np.concatenate([r[:, :-1]] * 3, 1), (5.0, 7.0), mode='nearest')[:, n - 1:2 * n - 1]))[:-6]; r = r - 0.9 * hid; P = E + dr * r[..., None]; d1 = P[-2] - E; d1 /= np.linalg.norm(d1, axis=1, keepdims=True); d1[:, 2] += 0.045; d1 /= np.linalg.norm(d1, axis=1, keepdims=True); P[-1] = E + d1 * (cast(d1, E, skull, 9.0) - 0.16)[:, None]; Z = P[..., 2]          # the upper edge runs in along the ray from the eye until it lies on nose and cheeks
    u = np.repeat((a / (2 * np.pi))[None], len(t), 0); D = 0.28 + 0 * Z; rng = np.random.default_rng(seed)
    if p['nat'] == 'gb':          # wound once and tucked in: three broad slanting folds under the edge of the last turn, which runs from the port cheek down to starboard
        Y = P[..., 1]
        for z0, w_, h_, an in ((-2.9, 0.50, 0.30, 17), (-4.4, 0.65, 0.38, -21), (-6.3, 0.80, 0.45, 18)): D += h_ * ridge((Z - z0 - math.tan(math.radians(an)) * Y - 0.12 * np.sin(1.3 * Y + z0)) / w_)
        D += 0.25 * smoothstep(-0.20, 0.10, Z + 4.05 - 0.62 * Y - 0.035 * Y * Y - 0.08 * np.sin(2.1 * Y)) * smoothstep(0.45, 0.80, ca)[None]
    for i, z0 in enumerate(() if p['nat'] == 'gb' else (-2.75, -3.45, -4.15, -4.9, -5.7, -6.5)): D += rng.uniform(0.20, 0.30) * ridge((Z - z0 - rng.uniform(-1.2, 1.2) * np.sin(2 * np.pi * u + rng.uniform(0, 6)) * 0.45 - 0.10 * np.sin(4 * np.pi * u + i)) / rng.uniform(0.30, 0.42))
    D += crumple(u, Z, seed + 5, 3.5, 0.9, 0.08) + 0.10 * gs((t[:, None] - 0.97) / 0.05); D *= along([0, 0.95, 0.985, 1.0], [1, 1, 0.80, 0.0])(t)[:, None]
    g = Cloth(P @ R.T + o, D, eye=p['eye'], attrs=dict(u=u, z=Z, x=P[..., 0], y=P[..., 1]))
    with k.use(head=1): emit(k, g, 'wool', (9, 7, 5, 3), (26, 18, 11, 8), wm=1.3, fn=scarf_fn, swell=0, keep_r=(-3, -2), keep_c=(51, 56, 61), kq=3)
    return g


def collar(k, p, seed, R, o, pts, sc, yk):
    """the standing part of the fur collar: a nearly upright wall from the lying part to the ears, its rim closed on helmet and scarf, open in a V under the chin"""
    gb = p['nat'] == 'gb'; ey = p['eye']; c = yk.c[:2]; n = 161; a0 = math.radians(4 if gb else 8); a = np.linspace(a0, 2 * np.pi - a0, n); q = np.degrees(np.where(a > np.pi, 2 * np.pi - a, a)); ca, sa_ = np.cos(a), np.sin(a); el = lambda f_, b_, w_: 1 / np.sqrt((ca / np.where(ca > 0, f_, b_)) ** 2 + (sa_ / w_) ** 2)
    rb, rt = el(4.9, p['nape_b'], 4.40), el(4.75, p['nape'], 3.95); z0 = yk.H(c[0] + rb * ca, c[1] + rb * sa_) - 0.40; zd = ey[2] + along([0, 9, 20, 36, 60, 90, 140, 180], [-7.0, -6.5, -5.8, -5.0, -4.2, -3.7, -3.4, -3.2] if gb else [-9.4, -8.0, -6.2, -5.0, -4.2, -3.7, -3.4, -3.2])(q); zt = np.maximum(zd, z0 + 0.03); hh = zt - z0
    Q = np.vstack([pts @ R.T + o, coarse(sc, k.lod, 0).reshape(-1, 3)]); zg = np.linspace(z0.min(), ey[2] - 1.8, 34); G_ = girth(Q, c, a[:, None], zg[None], 0.10, 0.20); G_ = np.where(np.isnan(G_), 0.5, G_); G_ = ndimage.gaussian_filter(ndimage.maximum_filter(G_, (3, 1), mode='nearest'), (1.5, 0.6), mode='nearest'); gi = np.arange(n)
    def G2(z): f = np.clip((z - zg[0]) / (zg[1] - zg[0]), 0, len(zg) - 1.001); i = f.astype(int); return G_[np.broadcast_to(gi, z.shape), i] * (1 - f + i) + G_[np.broadcast_to(gi, z.shape), i + 1] * (f - i)
    gt = G2(zt[None])[0]; rt = np.minimum(rt, ndimage.gaussian_filter1d(np.minimum(rt, gt + 0.55), 6.0, mode='nearest'))          # on the side he turns away from the wall follows the head, or its rim would be a tent
    t = np.concatenate([np.linspace(0, 1, 34), np.linspace(1, 1.25, 12)[1:]]); tb = np.minimum(t, 1)[:, None]; Z = z0[None] + hh[None] * tb; rd = rb[None] + (rt - rb)[None] * tb + 0.30 * np.sin(np.pi * tb) ** 0.7; ft = 1 - smoothstep(28, 58, q); gr = G2(Z); lean = smoothstep(0.62, 1.0, tb) * ft[None]; rd = np.maximum(rd, gr + 0.42) * (1 - ft) + ft * (gr + 0.14 - 0.24 * lean);          # beside the V it lies on the scarf, elsewhere it stands off the helmet and closes with its rim
    rd = ndimage.gaussian_filter1d(rd, 2.0, axis=1, mode='nearest'); P = np.stack([c[0] + rd * ca, c[1] + rd * sa_, Z], -1)
    # the rim: from the wall's top inwards along the ray to the eye, a little steeper, until it is inside helmet or scarf
    E1 = P[33]; f = np.linspace(1, 0.35, 60)[:, None, None]; W_ = ey + (E1 - ey)[None] * f; W_[..., 2] += (1 - f[..., 0]) * 0.9; rh = np.hypot(W_[..., 0] - c[0], W_[..., 1] - c[1]); ins = rh < G2(W_[..., 2]) - 0.26; ins[-1] = True; j = np.argmax(ins, 0); f1 = f[j, 0, 0]; f1 = np.minimum(f1, ndimage.gaussian_filter1d(f1, 2.0, mode='nearest')); s_ = np.maximum(t[34:] - 1, 0) / 0.25; fs = 1 + (f1 - 1)[None] * s_[:, None]; Rm = ey + (E1 - ey)[None] * fs[..., None]; Rm[..., 2] += (1 - fs) * 0.9; P[34:] = Rm
    # as seen from the eye: every column in one direction, every row above the one below it. So no face can turn to him, whatever rows and columns a LOD keeps
    V_ = P - ey; rh = np.hypot(V_[..., 0], V_[..., 1]); el_ = np.arctan2(rh, -V_[..., 2]); ra = np.linalg.norm(V_, axis=2); az = np.unwrap(np.arctan2(V_[..., 1], V_[..., 0]), axis=1); az -= 2 * np.pi * np.round((az[:, n // 2] - np.pi) / (2 * np.pi))[:, None]; A0 = np.linspace(az[33, 0], az[33, -1], n) * 0.35 + az[33] * 0.65; el_, ra = (np.stack([np.interp(A0, az[i], q_[i]) for i in range(len(P))]) for q_ in (el_, ra)); hh = np.interp(A0, az[33], hh); ft = np.interp(A0, az[33], ft); q = np.interp(A0, az[33], q)
    for i in range(len(P) - 2, -1, -1): el_[i] = np.minimum(el_[i], el_[i + 1] * 0.9975)
    P = ey + ra[..., None] * np.stack([np.sin(el_) * np.cos(A0), np.sin(el_) * np.sin(A0), -np.cos(el_)], -1)
    u = np.repeat((a / (2 * np.pi))[None], len(t), 0); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=2).mean(1))]); s = np.repeat(s[:, None], n, 1); D = crumple(u, s, seed, 7.0, 0.35, 0.32, 0.9) + crumple(u, s, seed + 2, 13.0, 0.5, 0.07, 0.9) + 0.10; D *= along([0, 0.12, 0.45, 0.95, 1.08, 1.25], [0.3, 0.6, 1, 1, 1.0, 0.0])(t)[:, None] * smoothstep(0.0, 1.4, hh)[None]; D *= 1 - ft[None] * (0.45 + 0.55 * smoothstep(0.55, 1.0, tb)); D += (1 - ft)[None] * 0.22 * np.sin(np.clip((t - 0.80) / 0.42, 0, 1) * np.pi)[:, None] * smoothstep(0.2, 1.6, hh)[None]
    b_ = 0 if gb else 1
    if b_: fo = P[0] - [c[0], c[1], 0]; P = np.concatenate([(fo * [0.62, 0.62, 1] + [c[0], c[1], -2.1])[None], P]); D, u, s, t = np.concatenate([D[:1] * 0, D]), np.concatenate([u[:1], u]), np.concatenate([s[:1] - 1.5, s]) + 1.5, np.concatenate([[0], t])          # this head leans far back: the wall overhangs the lying part behind, so its underside is closed
    g = Cloth(P, D, closed=False, eye=ey, attrs=dict(u=u, t=np.repeat(t[:, None], n, 1), s=s)); g.round = True; g.out = (3.2, 3.0)
    with k.use(head=1):
        emit(k, g, 'fur', (8 + b_, 6 + b_, 4 + b_, 3), (32, 22, 18, 9), wm=1.15, fn=None, sa=85, keep_r=(b_,) if b_ else ()); cen = v3(c[0], c[1], 0); cg = coarse(g, min(k.lod, 1)); m = q > (34 if gb else 16)
        def dr(up_, out_, back): return lambda q: unit(unit((q - cen) * [1, 1, 0]) * out_ + v3(-back, 0, up_))
        mid = n // 2; lf = np.flatnonzero(m & (np.arange(n) < mid)); rf = np.flatnonzero(m & (np.arange(n) > mid))
        for row, m_, L, up_, out_, w_ in ((33, 13, 0.50, 0.80, 0.50, 0.18),):
            for e_, idx in enumerate((lf, rf)): tufts(k, cg[row + b_, idx], dr(up_, out_, 0.25), m_, L, w_ * 0.85, seed + row + e_, cen=v3(c[0], c[1], cg[row + b_, :, 2].mean() - 2.0), grp=2)
    return g


# ---------------------------------------------------------------- belts, buttons
def hull_line(pts, o, n, x, m=61, lift=0.12, half=0.5, span=(0, 360)):
    """closed or open tight line round the points near the plane (o, n): (m, 3) points from angle span[0] to span[1] about o, x = angle 0; and outward normals"""
    n = unit(n); x = unit(np.asarray(x, float) - n * (np.asarray(x, float) @ n)); y = np.cross(n, x); d = pts - o; q = d[np.abs(d @ n) < half]; q = np.column_stack([q @ x, q @ y]); h = q[ConvexHull(q).vertices]; h = np.vstack([h, h[:1]]); an = np.radians(np.linspace(*span, m)); out = []
    for a in an:
        c, s = math.cos(a), math.sin(a); A_, B_ = h[:-1], h[1:]; den = (B_ - A_) @ [-s, c]; num = -(A_ @ [-s, c]); t = np.where(np.abs(den) > 1e-9, num / np.where(np.abs(den) > 1e-9, den, 1), -1); X = A_ + (B_ - A_) * t[:, None]; ok = (t >= -1e-6) & (t <= 1 + 1e-6); r = (X[ok] @ [c, s]).max() if ok.any() else 0.0; out.append(r)
    r = np.array(out); r = np.maximum(ndimage.gaussian_filter1d(r, 1.0, mode='nearest'), r * 0.995) + lift; P = o + np.outer(r * np.cos(an), x) + np.outer(r * np.sin(an), y); tg = np.gradient(P, axis=0); nn = np.cross(tg, n); nn /= np.linalg.norm(nn, axis=1, keepdims=True); nn *= np.sign((nn * (P - o)).sum(1))[:, None]; return P, nn


def strap(k, P, nn, ax, w, th, mat, nc, wm=1.4, upto=2, fn=None):
    ax = np.asarray(ax, float); ax = np.repeat(unit(ax)[None], len(P), 0) if ax.ndim == 1 else ax; rows = np.stack([P - ax * w - nn * 0.12, P - ax * w + nn * th, P + ax * w + nn * th, P + ax * w - nn * 0.12]); v = np.repeat(np.array([0, 0, 1, 1.0])[:, None], len(P), 1); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); emit(k, Cloth(rows, closed=False, out=P[None] - nn[None] * 3, attrs=dict(v=v, s=np.repeat(s[None], 4, 0))), mat, (4, 4, 2, 2), nc, wm=wm, sa=40, upto=upto, fn=fn)


def buckle(k, c, n, x, w, h, mat='brass', upto=1):
    n = unit(n); x = unit(np.asarray(x, float) - n * (np.asarray(x, float) @ n)); F = np.stack([x, np.cross(n, x), n], 1)
    with k.at(c, F), k.use(td=2.0, wear=0.8):
        b = min(0.24, w * 0.42)
        k.ext(G.pierced([(-w, -h), (w, -h), (w, h), (-w, h)], [[(-w + b, -h + b), (w - b, -h + b), (w - b, h - b), (-w + b, h - b)]]), 0.02, 0.20 if w > 0.6 else 0.12, mat, 'z', bev=0, upto=upto, share=('bk', w, h)); w > 0.6 and k.rod((-w * 0.2, 0, 0.20), (w * 0.98, 0, 0.24), 0.07, mat, n=5, upto=0, share=('bt', w))


def on(g, q, z, key=('q', 'z')):
    """point and outward normal of a Cloth where its two attributes take the given values"""
    A_, B_ = g.attrs[key[0]], g.attrs[key[1]]; i = np.unravel_index(np.argmin((A_ - q) ** 2 / 400 + (B_ - z) ** 2), A_.shape); n = normals(ndimage.gaussian_filter(g.P, (1.5, 1.5, 0), mode='nearest'), False)[i] * g.sg; res = next(iter(g.sel.values()))[2][i] if g.sel else 0.0; return g.P[i] - n * res, n          # on the coarse mesh, not on the fine folds


# ---------------------------------------------------------------- detail in the texture: seams, stitching, edges; called with a dict of texel attributes, returns (height, dark, worn, thread)
line = lambda d, w: smoothstep(w, w * 0.35, np.abs(d))


def stitch(d, along_, off=0.16, pitch=0.24): return smoothstep(0.045, 0.02, np.abs(np.abs(d) - off)) * (np.abs((along_ / pitch) % 1 - 0.5) < 0.32)


def seam_(d, al, h=0.05): l = line(d, 0.075); st = stitch(d, al); return -h * l + 0.012 * st, 0.75 * l, 0.25 * smoothstep(0.35, 0.12, np.abs(d)), st


def add_(*a): return tuple(np.clip(sum(q[i] for q in a), -9, 9) for i in range(4))


def coat_fn(t):
    q, z, f = t['q'], t['z'], t['fr']; r = 0.12          # degrees to units on the chest
    o = [seam_((np.abs(q) - 96) * r, z), seam_((np.abs(np.abs(q) - 180)) * r, z)]; e = f * r; o.append((0 * e, 0.8 * line(e + 0.12, 0.12), 0.55 * smoothstep(0.32, 0.0, np.abs(e - 0.16)), stitch(e - 0.30, z, 0.0)))
    y = np.abs(np.abs(q) - 180); yo = z - (8.2 - 0.0009 * y * y); o.append(tuple(v * (y < 84) for v in seam_(yo, q * r)))          # yoke across the back
    for s, z0 in ((1, -3.4), (-1, -3.4)):          # slanted hip pockets with flaps
        a = (s * q - 58) * r; b = z - z0 - 0.35 * a; m = np.abs(a) < 2.3; o.append(((0.05 * smoothstep(0.06, -0.06, b) * smoothstep(-1.5, -1.38, b)) * m, 0.7 * (line(b, 0.10) + line(b + 1.45, 0.10)) * m, 0.5 * smoothstep(0.3, 0.05, np.abs(b + 1.35)) * m, stitch(b + 1.25, a, 0.0) * m))
    if t['pk'].max() > 0:          # map pocket on the left breast with its slanted flap
        a = (q - 45) * r; w_ = 2.35; e = np.minimum(w_ - np.abs(a), np.minimum(z - 1.9, 6.0 - z)); g = z - 0.45 * a; fl = np.minimum(np.minimum(g - 4.1, 5.9 - g), w_ - np.abs(a)); o.append((0 * a, 0.75 * line(e, 0.09) + 0.70 * line(fl, 0.09), 0.5 * smoothstep(0.22, 0.05, fl) * (fl > 0), stitch(np.where(fl > 0, fl, e) - 0.20, a + z, 0.0) * (e > 0)))
    a = np.abs(q) * r - (0.35 + 0.42 * np.clip(z - t['zs'] + 4.6, 0, 9)); m = smoothstep(-5.0, -4.2, z - t['zs']); o.append((0.03 * smoothstep(0.1, -0.1, a) * m, 0.6 * line(a, 0.10) * m, 0.5 * smoothstep(0.3, 0.05, np.abs(a + 0.12)) * m, stitch(a + 0.24, z, 0.0) * m)); return add_(*o)          # lapels turned back above the top buttons


def sleeve_fn(t):
    a = (wrap(t['u'] - 0.62)) * 14.0; b = t['s']; o = [seam_(a, b), seam_(wrap(t['u'] - 0.14) * 14.0, b)]; d = b - 0.9; o.append((0 * d, 0.25 * smoothstep(0.7, 0.0, d), 0 * d, 0 * d)); return add_(*o)


def skirt_fn(t): e = t['e']; o = [(0.05 * smoothstep(0.55, 0.45, e), 0.45 * line(e - 0.62, 0.10), 0.8 * smoothstep(0.35, 0.0, e), stitch(e - 0.75, t['u'] * 19, 0.0)), seam_(wrap(t['u'] - 0.25) * 19, t['s'])]; return add_(*o)


def palm_fn(t):
    x, y, z = t['x'], t['y'], t['z']; o = [seam_(z + 0.05, x, 0.04)]          # side seam, three points down the back
    for y0 in (0.92, 0.0, -0.9): d = (y - y0 * (0.72 + 0.075 * x)); m = smoothstep(-0.05, 0.15, z) * smoothstep(0.95, 1.1, x) * smoothstep(3.1, 2.9, x); o.append((0.060 * gs(d / 0.075) * m, 0.42 * gs((np.abs(d) - 0.12) / 0.045) * m, 0.55 * gs(d / 0.06) * m, 0 * d))          # three sewn darts on the back
    return add_(*o)


def finger_fn(t): f = lambda d: (-0.030 * line(d, 0.055), 0.42 * line(d, 0.055), 0.2 * smoothstep(0.25, 0.10, np.abs(d)), 0.5 * stitch(d, t['x'], 0.12, 0.2)); return add_(f(wrap(t['y'] - 0.0) * 3.6), f(wrap(t['y'] - 0.5) * 3.6))


def cuff_fn(t): e = t['e']; return add_((0.04 * smoothstep(0.62, 0.52, e), 0.45 * line(e - 0.66, 0.09), 0.8 * smoothstep(0.3, 0.0, e), stitch(e - 0.8, t['u'] * 14, 0.0)), seam_(wrap(t['u'] - 0.02) * 13, t['s'], 0.04))


def helmet_fn(t):
    x, y, z, s = t['x'], np.abs(t['y']), t['z'], t['s']; o = [tuple(v * (z > 0.3) for v in seam_(y - 0.62, x + z * 0.6, 0.04))]; d = z - (0.55 + 0.05 * x); m = (y > 1.2) * (x < -0.9); o.append(tuple(v * m for v in seam_(d, x, 0.04)))          # crown strips, joint of crown and ear flap
    o.append((0.03 * smoothstep(0.52, 0.44, s), 0.40 * line(s - 0.56, 0.09), 0.7 * smoothstep(0.28, 0.0, np.abs(s - 0.12)), stitch(s - 0.70, t['y'] * 1.0 + z, 0.0)))
    e = np.hypot(x + 3.55, z + 0.35); m = y > 1.8; hole = np.min([np.hypot(x + 3.55 - 0.42 * math.cos(q), z + 0.35 - 0.42 * math.sin(q)) for q in np.arange(6) * math.pi / 3], 0); o.append(tuple(v * m for v in seam_(e - 1.12, np.arctan2(z + 0.35, x + 3.55) * 1.1, 0.04))); o.append((-0.05 * smoothstep(0.14, 0.09, hole) * m, 0.9 * smoothstep(0.14, 0.09, hole) * m, 0 * e, 0 * e)); return add_(*o)


def leaf_fn(t): e = t['e']; return add_((0 * e, 0.45 * line(e - 0.22, 0.05), 0.7 * smoothstep(0.16, 0.0, e), stitch(e - 0.30, t['u'] * 40, 0.0)))


def scarf_fn(t): return tuple(0 * t['z'] for _ in range(4))


def foot_fn(t):
    x, y, z = t['x'], t['y'], t['z']; w = smoothstep(0.62, 0.70, z); o = [seam_(z - 0.74, x, 0.05), seam_(x - 8.6 - 0.35 * y * y, y * 1.6, 0.04), seam_(x - 2.4 - 0.15 * z, z, 0.04)]; h = (z < 0.60) * smoothstep(3.0, 2.9, x); o.append((0.05 * (z < 0.60), 0.5 * line(z - 0.60, 0.10) + 0.4 * line(x - 3.0, 0.12) * (z < 0.6), 0.6 * smoothstep(0.2, 0.0, z) * (z < 0.6), 0 * x)); return add_(*o)


def boot_fn(t): return add_(seam_(wrap(t['u'] - 0.5) * 13, t['s']), seam_(wrap(t['u'] - 0.25) * 13, t['s'], 0.03))


def web_fn(t): e = np.minimum(t['v'], 1 - t['v']); return 0 * e, 0.5 * smoothstep(0.10, 0.02, e), 0.5 * smoothstep(0.12, 0.0, e), stitch(e - 0.13, t['s'], 0.0) * 1.0


# ---------------------------------------------------------------- materials
def texels(ctx):
    """height the mesh could not carry, fold height, and the garment's seams for every texel"""
    if hasattr(ctx, 'tx'): return ctx.tx
    n = ctx.n; o = {k: np.zeros(n, np.float32) for k in ('h', 'D', 'dh', 'dark', 'worn', 'th')}; at = {}; T_ = ctx.S / np.array([[c['w'], c['h']] for c in ctx.chart_info])[ctx.chart]
    for c in np.unique(ctx.chart):
        pp = ctx.chart_info[c].get('pp')
        if pp is None: continue
        i = np.flatnonzero(ctx.chart == c); nv, nu = pp['D'].shape; q = np.stack([np.interp(T_[i, 1], pp['v'], np.arange(nv)), np.interp(T_[i, 0], pp['u'], np.arange(nu))]); sm = lambda a: ndimage.map_coordinates(a, q, order=1, mode='nearest'); cu = lambda a: ndimage.map_coordinates(a, q, order=3, mode='nearest')
        o['h'][i] = cu(pp['res']); d = pp['D'] - ndimage.gaussian_filter(pp['D'], 6.0, mode='nearest'); o['D'][i] = sm(d); a = {k: sm(v) for k, v in pp['attrs'].items()}
        for k, v in a.items(): at.setdefault(k, np.zeros(n, np.float32))[i] = v
        if pp['fn'] is not None: r = pp['fn'](a); o['dh'][i], o['dark'][i], o['worn'][i], o['th'][i] = r
    ctx.tx = (o, at); return o, at


def leather(tr, base, worn, rough0=0.46, grain=1.0, thread=(0.40, 0.33, 0.22), scuff=1.0, cre=1.0, fold=1.0):
    """hide: pebbled grain, fine wrinkles where it bends, ridges rubbed pale and smooth, valleys dark with grease"""
    base, worn = c_(*base), c_(*worn)
    def sh(ctx):
        s = S(ctx, tr); o, at = texels(ctx); D = o['D']; f1, f2, cid = cells(s.x * 6.5, s.y * 6.5, s.z * 6.5, seed=3); peb = smoothstep(0.02, 0.35, f2 - f1); wrk = smoothstep(0.60, 0.92, ridged(s.x * 0.95 + 0.5 * s.mid, s.y * 0.95, s.z * 1.5 + 0.4 * s.mid, 4, seed=521)); bend = np.clip(np.abs(D) * 4.5 + 0.25 + 0.4 * s.lo, 0, 1); wx, wy, wz = s.x + 0.8 * s.mid, s.y - 0.7 * s.mid, s.z + 0.6 * s.lo; net = np.maximum(smoothstep(0.050, 0.008, np.abs(fbm(wx * 0.55, wy * 0.55, wz * 0.85, 2, seed=523))) * smoothstep(-0.15, 0.25, s.f(0.35, 2, 524)), 0.7 * smoothstep(0.075, 0.010, np.abs(fbm(wx * 1.5, wy * 1.5, wz * 1.9, 2, seed=525))) * smoothstep(-0.05, 0.30, s.f(0.5, 2, 526))) * np.clip(0.35 + bend, 0, 1) if cre else 0 * bend
        if cre < 1: net = net * cre * np.clip(bend * 1.6 - 0.45, 0, 1) * smoothstep(0.0, 0.16, s.f(1.3, 2, 527))          # short creases, only where it bends
        h = o['h'] + o['dh'] - 0.012 * grain * (1 - peb) - 0.018 * wrk * bend - 0.022 * net + 0.004 * s.hi; ri = fold * smoothstep(0.02, 0.24, D + 0.05 * s.mid); va = fold * smoothstep(-0.02, -0.20, D + 0.04 * s.mid)
        col = base * (1 + 0.16 * s.lo + 0.10 * s.mid + 0.05 * s.hi)[:, None]; col = mix(col, col * 0.72, np.clip((1 - peb) * 0.35 * grain + wrk * bend * 0.22 + net * 0.75, 0, 1)); col = mix(col, col * 0.66, va * 0.45)
        w = np.clip(scuff * (0.60 * ri * smoothstep(-0.35, 0.35, s.mid + 0.5 * s.lo) + 0.85 * o['worn'] * smoothstep(-0.25, 0.3, s.hi + s.mid) + 0.30 * smoothstep(0.32, 0.60, s.f(0.8, 4, 522) + 0.10 * s.hi) * (0.15 + ri)), 0, 1); col = mix(col, worn * (1 + 0.12 * s.hi)[:, None], w * 0.50)
        col = mix(col, col * 0.35, np.clip(o['dark'], 0, 1) * 0.85); col = mix(col, c_(*thread) * (0.8 + 0.3 * s.hi)[:, None], np.clip(o['th'], 0, 1) * 0.55); rough = rough0 + 0.08 * s.lo + 0.05 * s.mid - 0.06 * ri + 0.12 * va + 0.06 * w + 0.05 * (1 - peb)
        r = finish(s, col, np.clip(rough, 0.26, 0.95), np.zeros(s.n, np.float32), h, 0.16); return r
    return sh


def furry(tr, base, tip, dark):
    """long fur: strands along the lay, tufts dark at their roots and pale at the tips"""
    base, tip, dark = c_(*base), c_(*tip), c_(*dark)
    def sh(ctx):
        s = S(ctx, tr); o, at = texels(ctx); a, b = ctx.S.T.astype(np.float32); wv = 0.45 * s.mid + 0.10 * s.hi; st = fbm(a * 4.2 + 2.6 * wv, b * 0.85 + 0.6 * s.mid, 0 * a + 1, 3, seed=531); fi = fbm(a * 17.0 + 7 * wv, b * 2.2, 0 * a + 2, 2, seed=532); cl = fbm(a * 1.1 + wv, b * 0.8, 0 * a + 3, 3, seed=533); q = np.clip(0.50 + 0.45 * st + 0.40 * fi + 0.30 * cl + 0.35 * o['D'], 0, 1)
        tf = np.array([c.get('tuft') is not None for c in ctx.chart_info])[ctx.chart]; q = np.where(tf, 0.34 + 0.26 * b / 1.4 + 0.20 * fi + 0.35 * fbm(s.x * 1.6, s.y * 1.6, s.z * 1.6, 2, seed=537), q)
        if 'own' in at and (at['own'] > 0).any():          # inside the collar the chart runs together in a point: there the hair lies fore and aft
            a, b = s.y - 0.25 * s.x * np.sign(s.y) * smoothstep(0, 2, np.abs(s.y)), s.x; lk = (b * 1.2 + 1.1 * fbm(a * 2.2, b * 0.30, 0 * a + 5, 2, seed=538) + 0.42 * fbm(a * 6.0, b * 0.5, 0 * a + 6, 1, seed=539)) % 1.0; lk = lk * smoothstep(1.0, 0.86, lk); st2 = 0.55 * fbm(a * 5.0 + 0.8 * s.mid, b * 1.5, 0 * a + 1, 2, seed=534) + 1.25 * (lk - 0.50); fi2 = fbm(a * 7.0 + 1.6 * s.mid, b * 2.6, 0 * a + 2, 1, seed=535); cl2 = fbm(a * 1.3, b * 1.1, 0 * a + 3, 3, seed=536);          # overlapping locks, each dark at its root and pale at its tip; nothing finer than two texels, or it turns to moire where the chart is squeezed
            w_ = at['own']; st, fi, cl = (x_ + (y_ - x_) * w_ for x_, y_ in ((st, st2), (fi, fi2), (cl, cl2))); q = np.where(w_ > 0, np.clip(0.50 + 0.45 * st + 0.40 * fi + 0.30 * cl + 0.35 * o['D'], 0, 1), q)
        col = mix(np.tile(dark, (s.n, 1)), base, smoothstep(-0.05, 0.50, q)); col = mix(col, tip, smoothstep(0.50, 1.05, q) * 0.8) * (1 + 0.12 * s.lo)[:, None]
        return finish(s, col, 0.88 - 0.06 * q, np.zeros(s.n, np.float32), np.where(tf, 0, o['h'] + 0.09 * st + 0.028 * fi + 0.05 * cl), 0.1)
    return sh


def wool(tr, base, knit=False, stripe=None):
    """scarf: twill (British) or hand-knitted stockinette (German)"""
    base = c_(*base)
    def sh(ctx):
        s = S(ctx, tr); o, at = texels(ctx); a, b = ctx.S.T.astype(np.float32); a = a + 0.06 * s.mid; b = b + 0.06 * s.mid
        if knit: p, q = 0.29, 0.23; x = (a / p) % 1 - 0.5; y = (b / q + np.abs(x) * 1.5) % 1 - 0.5; hh = np.sqrt(np.clip(1 - (y / 0.5) ** 2, 0, 1)) * smoothstep(0.0, 0.12, np.abs(x)) * smoothstep(0.5, 0.38, np.abs(x)); amp = 0.050
        else: p = 0.13; hh = 0.5 + 0.5 * np.sin(2 * np.pi * (a + b * 0.8) / p) * (0.7 + 0.3 * np.sin(2 * np.pi * (a - b) / 0.10)); amp = 0.018
        fz = fbm(s.x * 7, s.y * 7, s.z * 7, 3, seed=541); col = base * (1 + 0.10 * s.lo + 0.08 * s.mid)[:, None]
        if stripe is not None: v = at.get('z', 0 * a); k = smoothstep(0.10, 0.05, np.abs(((v + 0.02 * s.mid) / 1.55) % 1 - 0.5)); col = mix(col, c_(*stripe), k * 0.9)
        col = col * (0.62 + 0.42 * hh)[:, None] * (1 + 0.16 * fz)[:, None]; col = mix(col, col * 0.66, smoothstep(0.0, -0.22, o['D']) * 0.22); return finish(s, col, 0.93 + 0 * a, np.zeros(s.n, np.float32), o['h'] + amp * hh + 0.012 * fz, 0.3)
    return sh


def skin(tr, pad=(0.20, 0.15, 0.11), rim=(0.34, 0.28, 0.18)):
    """weathered face: cold red on nose and cheeks, oil and soot off the engine, a day's beard"""
    def sh(ctx):
        s = S(ctx, tr); o, at = texels(ctx); x, y, z = at['x'], at['y'], at['z']; f1, f2, _ = cells(s.x * 9, s.y * 9, s.z * 9, seed=5); col = c_(0.580, 0.430, 0.350) * (1 + 0.05 * s.lo + 0.05 * s.mid + 0.03 * s.hi)[:, None]; red = np.clip(0.9 * gs((z + 1.35) / 0.7) * gs(y / 0.6) + 0.75 * gs((np.abs(y) - 1.8) / 0.8) * gs((z + 1.2) / 0.8), 0, 1); col = mix(col, c_(0.52, 0.315, 0.260), red * 0.55)
        be = np.maximum(smoothstep(-1.2, -1.9, z) * smoothstep(3.0, 2.3, np.abs(y)) * smoothstep(0.7, 1.1, np.abs(y)), 0.7 * smoothstep(0.1, 0.5, s.f(5.0, 2, 552)) * smoothstep(-0.9, -1.5, z) * (np.abs(y) > 0.8)); col = mix(col, c_(0.36, 0.295, 0.25), np.clip(be * 0.84 * (0.7 + 0.5 * s.hi), 0, 1)); lip = gs(y / 0.7) * gs((z + 2.66) / 0.28) * smoothstep(0.1, 0.35, x); col = mix(col, c_(0.52, 0.30, 0.27), lip * 0.6)
        no = gs((np.abs(y) - 0.26) / 0.11) * gs((z + 1.74) / 0.10) * smoothstep(0.2, 0.5, x); col = mix(col, c_(0.16, 0.09, 0.08), no * 0.9); so = smoothstep(0.05, 0.5, s.f(0.7, 4, 551) + 0.2 * s.lo); col = mix(col, col * c_(0.55, 0.51, 0.47), np.clip(so * 0.85 + 0.35 * smoothstep(0.3, -0.6, x) * smoothstep(-0.2, -1.6, z), 0, 1))
        yy = np.abs(y) - 1.32; g = np.hypot(yy / 1.08, (z + 0.02) / 1.02); f_ = smoothstep(-1.05, -0.65, x); col = mix(col, col * c_(0.60, 0.50, 0.46), smoothstep(1.55, 1.15, g) * 0.65 * f_)          # pressed shadow round the pads, and the goggles themselves for the far LOD
        for r_, c__ in ((1.0, pad), (0.80, rim), (0.66, (0.13, 0.15, 0.15))): col = mix(col, c_(*c__), smoothstep(r_ + 0.03, r_ - 0.03, g) * f_)
        return finish(s, col, 0.60 + 0.06 * s.mid - 0.05 * red, np.zeros(s.n, np.float32), -0.010 * smoothstep(0.35, 0.0, f1) + 0.01 * s.mid, 0.2)
    return sh


def glass(tr):
    """goggle glass: dark, a soft reflection of the sky in its upper third, dust along the rim"""
    def sh(ctx):
        s = S(ctx, tr); o, at = texels(ctx); r, h, a = at['r'], at['h'], at['a']; col = np.tile(c_(0.100, 0.110, 0.100), (ctx.n, 1)).astype(np.float32); k = smoothstep(0.12, 0.80, h + 0.18 * a - 0.10 * a * a) * smoothstep(1.0, 0.72, r); col = mix(col, c_(0.36, 0.41, 0.44), k * 0.75); col = mix(col, c_(0.20, 0.24, 0.24), 0.35 * smoothstep(-0.55, -0.85, h) * smoothstep(1.0, 0.8, r)); d = np.clip(smoothstep(0.78, 1.0, r + 0.05 * s.hi) * 0.55 + 0.05 * smoothstep(0.1, 0.5, s.hi), 0, 1); col = mix(col, c_(0.33, 0.29, 0.22), d)
        return dict(color=col, rough=(0.05 + 0.5 * d).astype(np.float32), metal=np.zeros(ctx.n, np.float32), height=np.zeros(ctx.n, np.float32))
    return sh


def painted(sh, col, mask, rough=0.88):
    """a material with something lying on it that the far LODs no longer have as a mesh: mask(texel attributes) -> 0..1"""
    def f(ctx): o = sh(ctx); at = texels(ctx)[1]; m = mask(at).astype(np.float32) if 'band' in at else np.zeros(ctx.n, np.float32); o['color'] = mix(o['color'], c_(*col), m); o['rough'] = o['rough'] + (rough - o['rough']) * m; return o
    return f


def cloth(tr, base, freq=9.0):
    base = c_(*base)
    def sh(ctx):
        s = S(ctx, tr); o, at = texels(ctx); a, b = ctx.S.T.astype(np.float32); wv = 0.5 * np.sin(a * 2 * np.pi * freq) * np.sin(b * 2 * np.pi * freq); col = base * (1 + 0.10 * s.lo + 0.10 * s.mid + 0.16 * wv)[:, None]; col = mix(col, col * 0.45, np.clip(o['dark'], 0, 1) * 0.7); col = mix(col, col * 1.35, np.clip(o['worn'] * 0.5 + 0.6 * o['th'], 0, 1) * 0.5); return finish(s, col, 0.88 + 0 * a, np.zeros(s.n, np.float32), o['h'] + o['dh'] + 0.012 * wv + 0.01 * s.mid, 0.4)
    return sh


class _Both:
    """pilot and aircraft for tw_airmat.Occlusion: depth maps framed on the pilot, both as occluders"""
    def __init__(s, m, ac, headless=False): f = m.F if not headless else m.F[~np.array([bool(q.get('head')) for q in m.parts])[m.FP]]; s.m = m; s.V = np.vstack([m.V, ac.V]); s.F = np.vstack([f, ac.F + len(m.V)])
    def bounds(s): return s.m.bounds()


_AC = {}


def aircraft(plane):
    """LOD0 of the aircraft he sits in, without baking it"""
    if plane not in _AC:
        mod = importlib.import_module(AC[plane]); a = mod.art_(); k = A.AirKit(0, mod.DROP); mod.airframe(k, a); m = k.mesh(); m.V = m.V * mod.SCALE; _AC[plane] = m
    return _AC[plane]


BAND = lambda at: smoothstep(0.47, 0.42, np.abs(at['band'])) * (at['x'] < -0.4)          # the goggle strap on the helmet, for the LODs without it


def shaders(m, plane, nat, empty=None):
    gb = nat == 'gb'; tr = (None, None); occ = []; own = []
    def lit(sh):
        def f(ctx):
            if not occ: occ.append(T.Occlusion(_Both(m, empty if empty is not None else aircraft(plane)), 160, 1024))
            oc = occ[0](ctx.P, ctx.N, 0.22, 0.30); at = texels(ctx)[1]
            if 'own' in at:          # what he sees below his own chin: lit as if his head were not there, for in that view it is not
                if not own: own.append(T.Occlusion(_Both(m, empty if empty is not None else aircraft(plane), True), 96, 768))
                i = np.flatnonzero(at['own'] > 0); oc[i] += (own[0](ctx.P[i], ctx.N[i], 0.22, 0.30) - oc[i]) * at['own'][i]
            ctx.ao = 0.31 + 0.69 * oc ** 0.85; tf = np.array([c.get('tuft') is not None for c in ctx.chart_info])[ctx.chart]; ao = np.where(tf, np.maximum(ctx.ao, 0.46), ctx.ao); ctx.ao = 0.55 + 0.45 * ao; o = sh(ctx); o['ao_map'] = ao; return o          # the colour takes only half of the shade: the occlusion map has it already
        return f
    if gb: d = dict(coat=leather(tr, (0.375, 0.262, 0.165), (0.560, 0.425, 0.290), 0.70, cre=0.6), glove=leather(tr, (0.440, 0.325, 0.205), (0.600, 0.480, 0.340), 0.78, 0.7, cre=0.25), helmet=painted(leather(tr, (0.330, 0.232, 0.150), (0.510, 0.385, 0.265), 0.56, 0.7, cre=0.25), (0.235, 0.215, 0.180), BAND), boot=leather(tr, (0.420, 0.330, 0.220), (0.540, 0.450, 0.330), 0.86, 0.5, cre=0.25, fold=0.25), foot=leather(tr, (0.270, 0.190, 0.125), (0.440, 0.335, 0.235), 0.56, 0.6, cre=0.5), fur=furry(tr, (0.345, 0.265, 0.185), (0.520, 0.425, 0.310), (0.170, 0.122, 0.082)), lining=furry(tr, (0.560, 0.500, 0.395), (0.690, 0.635, 0.520), (0.330, 0.280, 0.205)), wool=wool(tr, (0.560, 0.500, 0.385)), gogpad=leather(tr, (0.250, 0.180, 0.120), (0.400, 0.300, 0.210), 0.68), frame=M.alloy(tr, c_(0.40, 0.33, 0.215), c_(0.19, 0.155, 0.105), 0.40))
    else: d = dict(coat=leather(tr, (0.240, 0.215, 0.190), (0.430, 0.380, 0.320), 0.64, cre=0.6, fold=0.75), glove=leather(tr, (0.300, 0.218, 0.150), (0.470, 0.365, 0.260), 0.76, 0.7, cre=0.25), helmet=painted(leather(tr, (0.255, 0.190, 0.135), (0.430, 0.335, 0.240), 0.54, 0.7, cre=0.25), (0.200, 0.195, 0.180), BAND), boot=leather(tr, (0.165, 0.145, 0.128), (0.340, 0.290, 0.240), 0.46, 0.5), foot=leather(tr, (0.165, 0.145, 0.128), (0.340, 0.290, 0.240), 0.46, 0.5), fur=furry(tr, (0.270, 0.232, 0.195), (0.450, 0.405, 0.345), (0.120, 0.098, 0.080)), lining=furry(tr, (0.450, 0.380, 0.285), (0.590, 0.515, 0.405), (0.250, 0.200, 0.140)), wool=wool(tr, (0.640, 0.615, 0.540), knit=True), gogpad=leather(tr, (0.200, 0.155, 0.115), (0.340, 0.270, 0.200), 0.66), frame=M.alloy(tr, c_(0.46, 0.455, 0.44), c_(0.26, 0.255, 0.24), 0.42))
    d.update(cushion=leather(tr, (0.250, 0.165, 0.105), (0.400, 0.290, 0.190), 0.60), skin=skin(tr, (0.25, 0.18, 0.12) if gb else (0.20, 0.155, 0.115), (0.36, 0.30, 0.19) if gb else (0.40, 0.395, 0.38)), lens=glass(tr), strap=cloth(tr, (0.235, 0.215, 0.180) if gb else (0.200, 0.195, 0.180), 7.0), webbing=cloth(tr, (0.400, 0.355, 0.255), 6.0), cloth=cloth(tr, (0.300, 0.300, 0.255), 11.0), brass=M.alloy(tr, c_(0.46, 0.385, 0.245), c_(0.22, 0.18, 0.115)), horn=M.plain(tr, c_(0.150, 0.100, 0.065) if gb else c_(0.090, 0.082, 0.074), 0.34, 0.01, 3.0, 0.3))
    return {k: lit(v) for k, v in d.items()}


# ---------------------------------------------------------------- the whole man
def parts(p):
    """grids that do not depend on the LOD"""
    gb = p['nat'] == 'gb'; W = grip(p)[2]; p['arm_r'] = p['arm_r'][:2] + [tuple(W + unit(np.asarray(p['arm_r'][1], float) - W) * 0.5)]; W = throttle(p)[1]; p['arm_l'] = p['arm_l'][:2] + [tuple(W + unit(np.asarray(p['arm_l'][1], float) - W) * 0.5)]; q = dict(torso=torso(p, 11 if gb else 23))
    for n, sd in (('r', -1), ('l', 1)): q['sl_' + n] = sleeve(p, sd, (41 if gb else 57) + sd * 3); q['leg_' + n], q['kn_' + n] = leg(p, sd, (61 if gb else 77) + sd * 3, gb); q['sk_' + n] = skirt(p, sd, (83 if gb else 97) + sd * 3); q['ft_' + n] = foot(p, sd, gb)
    q['yoke'] = yoke(p, q['torso'], 211 if gb else 233); q['ends'] = ends(p, q['yoke'], 311 if gb else 331); q['leaf'] = leaf(p, q['torso'], 5); return q


def man(k, p, q):
    gb = p['nat'] == 'gb'; to = q['torso']
    emit(k, to, 'coat', (21, 15, 8, 5), (26, 18, 11, 7), wm=0.75, fn=coat_fn)
    for n, sd in (('r', -1), ('l', 1)):
        emit(k, q['sl_' + n], 'coat', (17, 12, 6, 4), (12, 10, 6, 4), fn=sleeve_fn); g = q['sk_' + n]; emit(k, g, 'coat', (9, 7, 4, 2), (11, 9, 6, 4), wm=1.2, fn=skirt_fn, upto=2); emit(k, Cloth(g.hem, closed=False, out=g.hemc), 'coat', (3, 3, 2, 2), (11, 9, 6, 4), wm=0.6, upto=1)
        lg, ft = q['leg_' + n], q['ft_' + n]; sv = lg.attrs['k'][:, 0]; row = lambda v, s_: int(np.argmin(np.abs(s_ - v))); b0, b1 = row(1.5, sv), row(2.7, sv); emit(k, lg, 'boot', (9, 7, 3, 3), (10, 8, 5, 4), wm=0.65, fn=boot_fn, upto=2, keep_r=(b0, b1) if gb else ())
        fx = ft.attrs['x'][:, 0]; f0, f1 = row(4.7, fx), row(5.6, fx); emit(k, ft, 'foot', (9, 8, 4, 3), (9, 8, 4, 4), fn=foot_fn, wm=0.7, upto=2, keep_r=(2, f0, f1, len(fx) - 3))
        if gb: band(k, lg, (b0, b1), 'lining', 0.26, upto=1, wm=1.0, sa=75)          # the top of the thigh boot turned down under the knee: fleece
        P, nf = band(k, ft, (f0, f1), 'gogpad', 0.07, upto=1); j = np.argmax((nf[f0] * v3(0.2, sd * 0.75, 0.65)).sum(1)); buckle(k, (P[f0, j] + P[f1, j]) / 2 + nf[f0, j] * 0.06, nf[f0, j], np.gradient(P[f0], axis=0)[j], 0.40, 0.55, 'brass', upto=0)          # instep strap
    hands(k, p, q)
    # head, scarf, fur
    h, pts, R, o = head(k, p, 131 if gb else 151); yk = q['yoke']; emit(k, yk, 'fur', (11, 8, 5, 4), (24, 17, 11, 8), wm=1.9, sa=85); emit(k, q['leaf'], 'coat', (5, 4, 3, 2), (20, 15, 10, 8), wm=0.9, fn=leaf_fn, upto=2)
    for g in q['ends']: emit(k, g, 'wool', (9, 6, 4, 2), (10, 7, 5, 2), wm=1.8, fn=scarf_fn, upto=2, sa=85)
    c = yk.c; cg = coarse(yk, min(k.lod, 1)); wide = yk.v; f_ = lambda up_, out_: (lambda q: unit(unit((q - c) * [1, 1, 0]) * out_ + v3(-0.10, 0, up_)))
    for v_, m, L, up_, out_ in ((0.14, 16, 0.42, -0.60, 0.6),): 
        r_ = cg[int(np.argmin(np.abs(wide - v_)))]; h = r_.shape[0] // 2; b_ = int(np.ceil(h * 100 / 180)); tufts(k, np.concatenate([r_[h + b_:], r_[1:h - b_ + 1]]), f_(up_, out_), m, L, 0.13, 77 + m, cen=c - v3(0, 0, 2.5), grp=2)          # behind only: over the chest he would see them from above as saw teeth
    sc = scarf(k, p, R, o, 171 if gb else 191, yk); collar(k, p, 211 if gb else 233, R, o, pts, sc, yk)
    # waist belt with its buckle, buttons, lap belt
    zw = p['waist']; c = v3((to.P[..., 0].min() + to.P[..., 0].max()) / 2, 0, zw); P, nn = hull_line(to.pts(), c, (0.03, 0, 1), (1, 0, 0), 73, 0.02, 0.6, (-180, 180)); strap(k, P, nn, (0, 0, 1), 0.72, 0.12, 'coat', (24, 16, 9, 6), fn=web_fn); i = 36 - 4; buckle(k, P[i] + nn[i] * 0.10, nn[i], np.gradient(P, axis=0)[i], 0.75, 0.95, 'brass' if gb else 'horn')
    but = [(a, z) for z in ((2.4, 4.9, 7.2) if gb else (2.6, 5.4, 8.1)) for a in (-9.0 + z * 0.35, 17.0 - z * 0.2)] + ([(46.5, 4.95)] if gb else [])          # the last one holds the pocket's flap
    for a, z in but:
        b, n_ = on(to, a, z); r_ = 1.0 if a < 40 else 0.7
        with k.at(b - n_ * 0.05, geo.look_frame(n_)), k.use(td=2.0): k.turn([(0, 0.52 * r_), (0.14, 0.53 * r_), (0.21, 0.42 * r_), (0.15, 0)], 'horn', 8, upto=1, share=('btn', r_))
    mid, fr = p['belt']; pts = np.vstack([to.pts(), q['sk_l'].pts(), q['sk_r'].pts()]); x = unit(fr - mid); n_ = unit(np.cross(x, v3(0, 1, 0))); n_ = n_ if n_[2] > 0 else -n_; o_ = mid + x * 0.5; P, nn = hull_line(pts, o_, n_, x, 61, 0.05, 0.55, (-96, 96)); strap(k, P, nn, n_, 0.95, 0.12, 'webbing', (20, 13, 8, 4), fn=web_fn); buckle(k, P[30] + nn[30] * 0.10, nn[30], np.gradient(P, axis=0)[30], 1.15, 1.15, 'brass')
    if 'cushion' in p:
        x0, x1, y1, z0, z1 = p['cushion']
        with k.use(td=0.7): k.ext(G.rounded([(x0, -y1), (x1, -y1), (x1, y1), (x0, y1)], [2.6, 1.4, 1.4, 2.6], 3), z0, z1, 'cushion', 'z', bev=0.5, upto=2)


def grip(p):
    """frame of the right hand round the stick's grip, the grip's middle, the wrist. The hand is turned inwards about the forearm, so that he sees his knuckles, and the grip lies slanting through the fist"""
    C, ax, psi = p['stick'][:3]; ax = unit(ax); a = math.radians(psi); X = v3(math.cos(a), math.sin(a), 0.0); X = unit(X - ax * (X @ ax)); X = unit(X + ax * 0.16); Y = unit(ax - X * (ax @ X)); Z = np.cross(X, Y); f = math.radians(22.0); Y, Z = Y * math.cos(f) - Z * math.sin(f), Z * math.cos(f) + Y * math.sin(f); return np.stack([X, Y, Z], 1), C, C - X * 3.25 + Z * 1.60


def throttle(p):
    """frame and wrist of the left hand: it comes from inboard, so that knuckles and wrist stay clear of the longeron and the finger tips meet the knob"""
    C, X, r, roll, at = p['lever']; X = unit(X); Y = unit(np.cross(X, v3(0, 0.10, 1))); Y = unit(Y - X * (X @ Y)); Z = np.cross(Y, X); Z = Z if Z[2] > 0 else -Z; f = math.radians(roll); Y, Z = Y * math.cos(f) + Z * math.sin(f), Z * math.cos(f) - Y * math.sin(f); return np.stack([X, Y, Z], 1), C - X * at[0] - Y * at[1] - Z * at[2]


def hands(k, p, q):
    gb = p['nat'] == 'gb'
    # right: round the stick, fingers in front of it, thumb over the top
    R, C, W = grip(p); ax = unit(p['stick'][1]); r = p['stick'][3]; g0 = [(40, 80), (40, 105), (20, 70)]
    glove(k, p, -1, W, R, [[(44, 66), (50, 92), (30, 62)], [(50, 74), (50, 96), (30, 66)], [(56, 80), (50, 96), (30, 66)], [(60, 86), (50, 92), (30, 62)]], [(2.75, 2.02, -1.00), (3.65, 1.98, -1.70), (4.25, 1.70, -2.30)], hold=(C - ax * 2.6, C + ax * 0.7, r), tr=(0.10, 0.06, 0.0, -0.05)); cuff(k, p, q['sl_r'], W, R, 301, gb)
    # left: lying over the throttle's knob, fingertips and thumb closed on it
    C, X, r, roll, at = p['lever']; X = unit(X); R, W = throttle(p); K = (C - W) @ R; tip = K + v3(-0.15, r + 0.44, -0.12)
    glove(k, p, 1, W, R, [[(18, 40), (30, 78), (20, 56)], [(20, 44), (30, 80), (20, 58)], [(24, 48), (34, 80), (20, 56)], [(28, 54), (38, 76), (20, 52)]], [(2.75, 2.10, -0.80), tuple((v3(2.75, 2.10, -0.80) + tip) / 2 + v3(0, 0.30, 0.10)), tuple(tip)], spread=-2.0, hold=(C - v3(0, 0.45, 0), C + v3(0, 0.45, 0), r - 0.05)); cuff(k, p, q['sl_l'], W, R, 307, gb)


def shell(m, eye, near=True, slack=1.5, clear=4.5):
    """head pieces: no face may look at the camera inside the head; one that looks at a camera up to `slack` beside it on each axis goes too, unless it can be
    seen from outside (goggles, nose, rims); no leaf of the collar's fur may come within `clear` of the eye. Returns the mesh without them, and how much that was"""
    hd = np.array([bool(q.get('head')) for q in m.parts])[m.FP]; P = m.V[m.F]; n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); ar = np.linalg.norm(n, axis=1) / 2; bad = np.zeros(len(P), bool)
    at = lambda d: hd & (((eye + v3(*d) - P[:, 0]) * n).sum(1) > 0)
    if near:
        bad = at((0, 0, 0)); q = np.flatnonzero(~bad & np.any([at((a, b, c)) for a in (-slack, slack) for b in (-slack, slack) for c in (-slack, slack)], 0)); c = P[q].mean(1); see = T.Occlusion(m, 200, 1024); un = n[q] / np.maximum(2 * ar[q], 1e-9)[:, None]
        bad[q[np.max([see(c + (x - c) * 0.8, un, 0.05, 0.10) for x in (c, P[q, 0], P[q, 1], P[q, 2])], 0) < 0.004]] = True
    if near: tf = np.array([c.get('tuft') is not None for c in m.charts])[m.FC]; i = np.flatnonzero(tf); _, g = np.unique(P[i, 2].round(4), axis=0, return_inverse=True); g = np.ravel(g); hit = np.zeros(g.max() + 1, bool); hit[g[(np.linalg.norm(P[i] - eye, axis=2) < clear).any(1)]] = True; bad[i] |= hit[g]          # a leaf goes as a whole: its three faces share the tip
    m.cut = (int(bad.sum()), float(ar[bad].sum()), float(ar[hd].sum())); mt = np.array([c['mat'] for c in m.charts])[m.FC]; m.by = {q: (int((mt == q).sum()), int((bad & (mt == q)).sum()), round(float(ar[bad & (mt == q)].sum()), 1)) for q in np.unique(mt)}; ok = ~bad
    m.F, m.FC, m.FP, m.ID, m.RW = m.F[ok], m.FC[ok], m.FP[ok], m.ID[ok], m.RW[ok]; u, inv = np.unique(m.F.ravel(), return_inverse=True); m.V, m.T, m.N, m.F = m.V[u], m.T[u], m.N[u], inv.reshape(-1, 3)
    vc = np.zeros(len(m.V), int); vc[m.F.ravel()] = np.repeat(m.FC, 3)
    for i, c in enumerate(m.charts):
        if c.get('tuft') is not None: q = vc == i; m.N[q] = (lambda d: d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9))(m.V[q] - c['tuft'])
    return m


def specs(only=None):
    out = {}
    for n in NAMES:
        if only is not None and n not in only: continue
        plane, p = WHO[n]; p = dict(p); q = parts(p); ms = [shell(m, p['eye'], i < 2) for i, m in enumerate(A.lods(lambda k: man(k, p, q), 4))]; e = p['eye']          # the far LODs are never seen from inside
        out[n] = dict(lods=ms, lod_thresholds=LOD_T, size=2048, ground=None, metal=True, shaders=shaders(ms[0], plane, p['nat']), stock={}, surface='default', hulls=[], res=0.5, views=[('from the front', tuple(e + v3(46, 26, 6)), tuple(e - v3(2, 0, 7)), 34, 'cloud'), ('from behind', tuple(e + v3(-40, 14, 22)), tuple(e - v3(2, 0, 6)), 34, 'cloud')], dynamic=True)
    return out


# ---------------------------------------------------------------- review pictures
def _load(n, tex, clay, lod=0):
    import pickle, hashlib, tempfile, bake, tw_gunview as V
    s = specs([n])[n]; m0 = s['lods'][0]; d = os.path.dirname(os.path.abspath(__file__)); src = b''.join(open(os.path.join(d, f + '.py'), 'rb').read() for f in ('p_pilot', 'tw_airmat', 'tw_gunmat')); c = os.path.join(tempfile.gettempdir(), 'tw_pilotcache'); os.makedirs(c, exist_ok=True); f = os.path.join(c, '%s_%d_%s.pkl' % (n, tex, hashlib.md5(src).hexdigest()[:10]))
    if clay: z = np.ones((8, 8)); b = dict(color=z[..., None] * [0.50, 0.485, 0.46], normal=z[..., None] * [0, 0, 1.0], rough=z * 0.62, ao=z, metal=z * 0)
    elif os.path.exists(f): b = pickle.load(open(f, 'rb'))
    else:
        [os.remove(os.path.join(c, q)) for q in os.listdir(c) if q.startswith('%s_%d' % (n, tex))]; b = bake.bake(m0, dict(s['shaders']), size=tex, res=s['res'], ground=None, fill=0.8); b = {q: b[q].astype(np.float16) for q in ('color', 'normal', 'rough', 'ao', 'metal')}; pickle.dump(b, open(f, 'wb'))
    rects = bake.pack(m0.charts, tex, 0.8)[1]; m = s['lods'][lod]; return s, (m, bake.atlas_uv(m, rects, tex), {q: v.astype(np.float32) for q, v in b.items()})


def fit(n):
    """where the pilot's surface goes through the aircraft's: edges of his LOD0 against the aircraft's triangles, by material and place"""
    plane, p = WHO[n]; ac = aircraft(plane); m = specs([n])[n]['lods'][0]; lo, hi = m.bounds(); t = ac.V[ac.F]; near = ((t.max(1) > lo) & (t.min(1) < hi)).all(1); t = t[near]; mt = np.array([ac.charts[c]['mat'] for c in ac.FC[near]]); E = np.unique(np.sort(np.vstack([m.F[:, :2], m.F[:, 1:], m.F[:, ::2]]), 1), axis=0); vm = np.empty(len(m.V), object); vm[m.F.ravel()] = np.repeat(np.array([m.charts[c]['mat'] for c in m.FC], object), 3); a, b = m.V[E[:, 0]], m.V[E[:, 1]]; res = {}
    for i in range(0, len(t), 400):
        q = t[i:i + 400]; e1, e2 = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]; nn = np.cross(e1, e2); d = b - a; den = d @ nn.T; s = -((a[:, None] - q[None, :, 0]) * nn[None]).sum(2) / np.where(np.abs(den) < 1e-9, 1e9, den); I, J = np.nonzero((s >= 0) & (s <= 1) & (np.abs(den) > 1e-7))
        if not len(I): continue
        X = a[I] + d[I] * s[I, J][:, None] - q[J, 0]; N2 = (nn[J] ** 2).sum(1); u = (np.cross(X, e2[J]) * nn[J]).sum(1) / N2; v = (np.cross(e1[J], X) * nn[J]).sum(1) / N2; ok = (u >= 0) & (v >= 0) & (u + v <= 1)
        for h, j, x in zip(I[ok], J[ok], X[ok] + q[J[ok], 0]): res.setdefault((vm[E[h, 0]], mt[i + j]), []).append(x)
    for key, x in sorted(res.items(), key=lambda r: -len(r[1])): x = np.array(x); print('%-8s through %-8s %4d crossings, x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f' % (*key, len(x), x[:, 0].min(), x[:, 0].max(), x[:, 1].min(), x[:, 1].max(), x[:, 2].min(), x[:, 2].max()))


def main():
    import tw_gunview as V, tw_airview as AV
    a = sys.argv[1:]; opt = lambda o, d: type(d)(a[a.index(o) + 1]) if o in a else d; plane, out = a[0].replace('_pilot', ''), a[1]; n = plane + '_pilot'; tex, lod, what, clay = opt('--tex', 2048), opt('--lod', 0), opt('--what', 'all'), '--clay' in a
    if what == 'fit': return fit(n)
    s, me = _load(n, tex, clay, lod); print('%s: triangles %s; faces dropped because they look at the eye: %s' % (n, [len(m.F) for m in s['lods']], ['%d (%.1f of %.0f u2)' % m.cut for m in s['lods']]), flush=True); print(s['lods'][0].by); e = WHO[n][1]['eye']; c = e - v3(1.5, 0, 6.5)
    if what == 'atlas': from PIL import Image; b = me[2]; Image.fromarray((np.clip(np.concatenate([b['color'], b['normal'] * 0.5 + 0.5], 1), 0, 1) * 255).astype(np.uint8)).resize((2048, 1024)).save(out, quality=88); return
    if what in ('alone', 'head', 'lods') and not '--ao' in a: me = (me[0], me[1], dict(me[2], ao=np.maximum(me[2]['ao'], 0.8)))
    ship = [] if what in ('alone', 'lods', 'head') else AV.plane(plane, 2048, 0); I = ship + [me]; sh = lambda t, eye, tgt, f, sky='cloud', W=800, H=600, it=None: V.label(V.render(I if it is None else it, np.asarray(eye, float), np.asarray(tgt, float), W, H, f, sky, sun=(-0.35, 0.55, 0.75), ground=False), t)
    ch = e + v3(-380, 0, 140); fp = lambda t, d, f=90: sh(t, e, e + v3(*d) * 40, f); r40 = math.radians(40)
    if what == 'lods':
        L = [(m, None, None) for m in s['lods']]; import bake; rc = bake.pack(s['lods'][0].charts, tex, 0.8)[1]; ims = []; F = []; ey = e + v3(-60, 50, 30); tg = c - v3(-4, 0, 6)
        for q, m in enumerate(s['lods']): ims.append(V.label(V.render([(m, bake.atlas_uv(m, rc, tex), me[2])], ey, tg, 640, 600, 34, 'cloud', ground=False), 'LOD%d %d triangles' % (q, len(m.F)))); F.append(V.draw(m.V[m.F], 1280, 1200, ey, tg, 34)[0] >= 0)
        for q in (1, 2, 3): print('LOD%d: outline differs from LOD0 in %.2f %%, from LOD%d in %.2f %%' % (q, 100 * (F[q] ^ F[0]).sum() / F[0].sum(), q - 1, 100 * (F[q] ^ F[q - 1]).sum() / F[0].sum()))
        V.grid(ims, 4, out); return
    if what == 'head': h = e - v3(2.5, 0, 1.5); V.grid([sh(t, h + unit(v3(*d)) * 34, h, 26, 'sun' if i % 2 else 'cloud') for i, (t, d) in enumerate((('front', (1, 0.1, 0.05)), ('front left', (0.8, 0.7, 0.2)), ('left', (0, 1, 0.1)), ('behind', (-0.9, 0.5, 0.4)), ('front right', (0.75, -0.8, 0.0)), ('above', (0.25, 0, 1))))], 3, out); return
    if what == 'alone': V.grid([sh(t, c + v3(*d), c - v3(-5, 0, 6), 40) for t, d in (('front left', (52, 34, 10)), ('left', (0, 66, 6)), ('back', (-62, 12, 24)), ('right', (0, -66, 6)), ('above', (6, -6, 62)), ('front right', (52, -30, 26)))], 3, out); return
    zoom = lambda: [sh('chase camera, zoomed 14 times', ch, e - v3(0, 0, 5), 7.5), sh('port, 60 u', c + v3(2, 60, 4), c, 34, 'sun'), sh('starboard, 60 u', c + v3(2, -60, 4), c, 34), sh('front quarter, 50 u', c + unit(v3(0.62, 0.72, 0.30)) * 50, c, 34, 'sun'), sh('above, 50 u', c + v3(-6, 0, 50), c, 40), sh('behind, 50 u', c + unit(v3(-0.8, 0.45, 0.45)) * 50, c, 34, 'sun')]
    fps = lambda: [fp('first person, ahead', (1, 0, 0)), fp('first person, 40 deg down', (math.cos(r40), 0, -math.sin(r40))), fp('first person, left and down', (0.35, 0.94, -0.55)), fp('first person, right and down', (0.35, -0.94, -0.55)), fp('first person, 65 deg down', (0.42, 0, -0.91)), fp('first person, left', (0.1, 1, 0))]
    wr = WHO[n][1]['stick'][0]; wl = WHO[n][1]['lever'][0]; hs = lambda: [sh('stick hand', wr + v3(2, 9, 16), wr - v3(1, 0, 0), 40), sh('stick hand, right', wr + v3(1, -9, 9), wr - v3(1, 1, 0), 45), sh('throttle hand', wl + v3(-6, -13, 13), wl - v3(2, 0.5, 0), 40), sh('laps and knees', e + v3(3, 0, 3), v3(e[0] + 6, 0, 64), 80), sh('feet', v3(e[0] - 2, 1, 74) + v3(4, 0, 4), v3(WHO[n][1]['foot_l'][0][0] + 5, 0, 50), 70), sh('face', c + v3(24, 7, 8), e - v3(1, 0, 2), 30, 'sun')]
    g = dict(all=lambda: [sh('chase camera, 90 deg', ch, v3(40, 0, 60), 90)] + zoom() + fps()[:5], zoom=zoom, fp=fps, hands=hs)[what](); V.grid(g, 3, out)


if __name__ == '__main__': main()
