"""cf_tank_e: the East's tank of mg_coldfront (T-55AM2B class): hull, running gear, turret with its brow armour, gun, roof gun, wreck. Every part
function works in its own frame: hull and gear in the hull's (origin on the ground, middle of the 300 x 146 box), turret at the ring centre, barrel at
the trunnion, roof_mg at its pivot. First the shapes only this tank needs (candidates for the shared kit), then the parts, then its own paint.
Real sizes and how they were fitted: DIMENSIONS.md. Kit: tankkit.py, KIT.md. +x forward, +y left. AI-generated (Claude) for skink52.
"""
import numpy as np
import geo
import tankkit as K
import tankmat as M
from hardkit import Piece, _simplify
from noise import smoothstep
from tankkit import rect, ring, superloop, rounded, R, S

NAME, SIDE = 'cf_tank_e', 'e'
MG = (11.0, -18.0, 117.0)                                      # roof gun's pivot in the hull's frame; loader's hatch, right (T-55: commander left, loader right)
HATCH = (-14.0, -18.0)                                         # centre of the open hatch in the turret's frame
ROOF = 40.0                                                    # turret roof above the ring (102 above the ground)

# running gear, left side: 5 big wheels with the gap between 1 and 2, no return rollers (the belt lies on the wheels), idler in front, 14-tooth
# sprocket behind; 90 links of 580 mm
TW, TY = 25.2, 57.4
WR, WZ = 18.4, 22.5
WX = [92.0, 40.5, 0.0, -40.5, -81.0]
IDLER, IR = (122.8, 29.0), 12.4
SPROCKET, TEETH = (-116.5, 28.2), 14
PR = 13.95                                                     # pitch circle: 14 x 6.26 / 2 pi
BELT = K.BeltPath([(*IDLER, IR + 1.5)] + [(x, WZ, WR + 1.5) for x in WX] + [(*SPROCKET, PR)] + [(x, WZ, WR + 1.5) for x in WX[::-1]], 90,
    sag=[0.3, 1.6, 0.8, 0.8, 0.8, 0.5, 0] + [0] * 5)


# ---------------------------------------------------------------- shapes of this tank
def skin(k, P, mat='paint', cut=(0,), td=None, caps=(1, 1), sa=50.0, upto=None, tol=(0.0, 0.3, 0.7, 2.0)):
    """bent armour or pressed sheet: a skin over cross sections P (stations, profile points, 3), closed round the profile, capped at both ends. cut:
    profile points where a new chart starts, td: texel share of each chart. LODs drop stations and nearly straight profile points"""
    P = np.asarray(P, float); n, m = P.shape[:2]; L = k.lod; pc = Piece(); cut = sorted(cut); td = td or [1.0] * len(cut); mid = P[n // 2]
    t = (P[min(n // 2 + 1, n - 1)] - P[max(n // 2 - 1, 0)]).mean(0); t /= np.linalg.norm(t); a = np.cross([0, 0, 1.0], t); a = a / np.linalg.norm(a); b = np.cross(t, a)
    flat = lambda Q: np.column_stack([(Q - Q.mean(0)) @ a, (Q - Q.mean(0)) @ b]); out = geo.poly_area(flat(mid)) > 0; seg = np.linalg.norm(np.roll(P, -1, 1) - P, axis=2).mean(0)
    st = sorted(set(range(0, n, (1, 2, 3, 6)[L])) | {n - 1}); ki = sorted(set(_simplify(flat(mid), tol[L], True, 3)) | (set(cut) if L < 2 else set()))
    al = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=2).mean(1))]; al /= al[-1]; ln = np.linalg.norm(np.diff(P, axis=0), axis=2).sum(0).max()
    for g, c0 in enumerate(cut):
        c1 = cut[g + 1] if g + 1 < len(cut) else cut[0] + m; u = np.r_[0, np.cumsum(seg[[i % m for i in range(c0, c1)]])]
        ch = pc.chart(ln * td[g], u[-1] * td[g], mat); pts = [i for i in range(c0, c1 + 1) if i % m in ki or i in (c0, c1)]; q = len(pts)
        G = np.array([[P[s][i % m] for i in pts] for s in st]); T = np.array([[al[s], u[i - c0] / u[-1]] for s in st for i in pts])
        i = (np.arange(len(st) - 1)[:, None] * q + np.arange(q - 1)).ravel(); F = np.vstack([np.column_stack([i, i + 1, i + q + 1]), np.column_stack([i, i + q + 1, i + q])])
        pc.put(G.reshape(-1, 3), T, F if out else F[:, ::-1], ch, sa)
    for e, s in enumerate((0, n - 1)):
        Q = P[s]; p = flat(Q); lo = p.min(0); ex = np.maximum(np.ptp(p, axis=0), 1e-3); ch = pc.chart(*(ex * (1 if caps[e] else 0.02)), mat)
        if not caps[e]: continue
        Q, p = Q[ki], p[ki]; j = np.arange(len(p)) if geo.poly_area(p) > 0 else np.arange(len(p))[::-1]; tr = j[np.array(geo.ear_clip(p[j])).reshape(-1, 3)]
        pc.put(Q, (p - lo) / ex, tr if e else tr[:, ::-1], ch, sa)
    k.emit(pc, upto)


class bored:
    """with bored(k, x, y, r, z): k.loft(...) cuts a round opening through what is drawn above height z; triangles are clipped, so the edge is clean"""
    def __init__(s, k, x, y, r, z=0.0): s.k, s.c, s.r, s.z = k, np.array([x, y], float), r, z
    def __exit__(s, *a): del s.k.emit

    def __enter__(s):
        old = s.k.emit
        def emit(pc, upto=None, share=None):
            V, T, F, C, A, B = [np.concatenate(q) for q in (pc.V, pc.T, pc.F, pc.C, pc.A, pc.B)]; n = (28, 20, 12, 8)[s.k.lod]; h = s.c + np.array(ring(s.r, n))
            e = np.roll(h, -1, 0) - h; nr = np.column_stack([e[:, 1], -e[:, 0]]); keep = []; add = [[], [], [], [], [], []]; m = len(V)
            for i, f in enumerate(F):
                d = V[f][:, :2] @ nr.T - (h * nr).sum(1)
                if V[f][:, 2].mean() < s.z or (d > -1e-6).all(0).any(): keep.append(i); continue
                poly = np.hstack([V[f], T[f]])
                for j in range(n):          # peel off what lies outside edge j, go on with the rest
                    e = (poly[:, :2] - h[j]) @ nr[j]; o, r = [], []
                    for a in range(len(poly)):
                        b = (a + 1) % len(poly); (o if e[a] > 0 else r).append(poly[a])
                        if e[a] * e[b] < 0: x = poly[a] + (poly[b] - poly[a]) * e[a] / (e[a] - e[b]); o.append(x); r.append(x)
                    if len(o) > 2:
                        o = np.array(o); q = len(o) - 2; new = (o[:, :3], o[:, 3:], np.array([(m, m + a, m + a + 1) for a in range(1, q + 1)]), np.full(q, C[i]), np.full(q, A[i]), np.full(q, B[i]))
                        [x.append(y) for x, y in zip(add, new)]; m += len(o)
                    if len(r) < 3: break
                    poly = np.array(r)
            pc.V, pc.T = [V] + add[0], [T] + add[1]; pc.F, pc.C, pc.A, pc.B = [[x[keep]] + y for x, y in zip((F, C, A, B), add[2:])]; old(pc, upto, share)
        s.k.emit = emit; return s.k


def box(k, x0, y0, z0, x1, y1, z1, mat, bev=0.2, corner=0.0, axis=None, **kw):
    """a box with chamfered ends only: 28 triangles, 12 with bev 0"""
    k.box(x0, y0, z0, x1, y1, z1, mat, bev, corner, axis, **kw)


def eye(k, c, d=(0, 1, 0), r=2.0, t=0.7, up=(0, 0, 1)):
    """lifting eye: a ring half sunk in what it stands on; its hole looks along d"""
    z, y = np.asarray(up, float), np.asarray(d, float)
    with k.at(c, np.stack([np.cross(y, z), y, z], 1)), k.inst('eye%.1f' % r): k.torus(r, t, 'paint', 'y', (0, 0, r * 0.75), n=8, m=3, upto=0)


def bead(k, a, b, w, z, h=0.55, upto=0):
    """pressed stiffening bead on a sheet at height z, from a to b (x, y), w wide"""
    a, b = np.array(a, float), np.array(b, float); d = b - a; L = np.linalg.norm(d)
    with k.at((*(a + b) / 2, z), R('z', np.degrees(np.arctan2(d[1], d[0])))): k.ext(rounded(rect(-L / 2, -w / 2, L / 2, w / 2), w * 0.45, 1), -0.1, h, 'paint', 'z', 0.35, 0, caps=(0, 1), upto=upto)


def bin_(k, x0, y0, z0, x1, y1, z1, side=1, r=1.6, lid=2.0, latches=2, press='x', upto=2):
    """stowage bin of folded sheet: round corners, lid with a flange, pressed beads on lid and front, latches with their straps"""
    k.ext(rounded(rect(x0, y0, x1, y1), r, 2), z0, z1 - lid, 'paint', 'z', 0.3, 0, caps=(2, 0), upto=upto, lo=rect(x0, y0, x1, y1)); w, d = x1 - x0, y1 - y0
    k.ext(rounded(rect(x0 - 0.4, y0 - 0.4, x1 + 0.4, y1 + 0.4), r + 0.3, 2), z1 - lid, z1, 'paint', 'z', 0.5, 0, caps=(0, 1), upto=upto, lo=rect(x0, y0, x1, y1))
    if press == 'x': [bead(k, (x0 + 3, y0 + d * t), (x1 - 3, y0 + d * t), 2.0, z1) for t in (0.28, 0.72)]
    if press == 'cross': bead(k, (x0 + 4, y0 + 3), (x1 - 4, y1 - 3), 1.9, z1, 0.6); bead(k, (x0 + 4, y1 - 3), (x1 - 4, y0 + 3), 1.9, z1, 0.4)
    yf = y1 if side > 0 else y0; zc = (z0 + z1 - lid) / 2
    if z1 - z0 > 7: box(k, x0 + 3, yf - 0.6 * side, zc - 1.0, x1 - 3, yf + 0.45 * side, zc + 0.8, 'paint', 0.25, 0, axis='x', upto=0)
    for i in range(latches):
        with k.at((x0 + w * (i + 0.5) / latches, yf, z1 - lid), R('z', 0 if side > 0 else 180)), k.inst('strap'):
            box(k, -0.9, 0.3, -3.0, 0.9, 0.95, 1.2, 'dark', 0, axis='z', upto=0); box(k, -1.4, 0.7, -2.6, 1.4, 1.5, -1.8, 'dark', 0, axis='x', upto=0)


def fuel_cell(k, x0, x1, y0, y1, z0, z1):
    """flat fender fuel tank: pressed shell with a welded seam round its waist, two beads along the top, filler cap, two straps"""
    zc = z0 + (z1 - z0) * 0.55; c, d = (y0 + y1) / 2, (y1 - y0) / 2; k.ext(rounded(rect(y0, z0, y1, z1), [0.8, 0.8, 2.6, 2.6], 2), x0, x1, 'paint', 'x', 1.4, 0, upto=2, lo=rect(y0, z0, y1, z1))
    k.ext(rounded(rect(x0 - 0.5, y0 - 0.5, x1 + 0.5, y1 + 0.5), 1.2, 1), zc - 0.35, zc + 0.35, 'paint', 'z', 0.15, 0, upto=0)
    for t in (-0.42, 0.42): bead(k, (x0 + 5, c + t * d), (x1 - 5, c + t * d), 2.6, z1)
    with k.at((x1 - 8.5, c, z1)), k.inst('cap'):
        k.turn([(0, 3.4), (0.7, 3.3), (0.8, 2.6), (1.9, 2.3), (1.9, 0)], 'paint', 12, axis='z', upto=0); box(k, -2.4, -0.4, 1.8, 2.4, 0.4, 2.5, 'dark', 0, axis='x', upto=0)
    for t in (0.2, 0.62):
        with k.at((x0 + (x1 - x0) * t, 0, 0)), k.inst('strap'):
            k.pipe([(0, y0 - 0.3, z0), (0, y0 - 0.3, z1 - 1.6), (0, y0 + 2.0, z1 + 0.5), (0, y1 - 2.0, z1 + 0.5), (0, y1 + 0.3, z1 - 1.6), (0, y1 + 0.3, z0)], 0, 'dark', steps=1,
                sec=rect(-0.35, -0.8, 0.35, 0.8), up=(1, 0, 0), upto=0)


def drum(k, y0, y1, r):
    """200 litre drum lying across the tank (round y, centred on the frame): rolled hoops, crimped rims, sunk ends, bung"""
    w = y1 - y0; k.turn([(y0 + 0.9, 0), (y0 + 0.9, r - 0.7), (y0, r - 0.6), (y0, r + 0.25), (y0 + 0.7, r), (y1 - 0.7, r), (y1, r + 0.25), (y1, r - 0.6), (y1 - 0.9, r - 0.7), (y1 - 0.9, 0)],
        'paint', 18, axis='y')
    for t in (0.34, 0.66): c = y0 + w * t; k.turn([(c - 0.8, r - 0.05), (c, r + 0.65), (c + 0.8, r - 0.05)], 'paint', 18, axis='y', upto=0)
    k.turn([(y1 - 1.0, 1.7), (y1 - 0.2, 1.6), (y1 - 0.1, 0)], 'dark', 8, axis='y', c=(0, 0, r * 0.62), upto=0)


def hook(k, c, yaw=0.0):
    """forged tow hook with its spring latch on a bolted base"""
    with k.at(c, R('z', yaw)), k.inst('forged'):
        with k.printed([(0.8, y, z) for y in (-2.1, 2.1) for z in (-3.4, 3.4)], 0.7): box(k, -1.2, -3.0, -4.6, 0.8, 3.0, 4.6, 'paint', 0.4, axis='x', upto=0)
        k.ext([(0.5, -3.2), (4.2, -3.8), (6.6, -2.9), (8.2, -0.6), (8.3, 2.0), (7.0, 3.4), (5.9, 2.6), (6.1, 0.8), (4.6, -0.6), (3.2, 0.6), (3.0, 3.2), (0.5, 3.6)], -1.3, 1.3, 'paint', 'y', 0.5, 0, upto=1,
            lo=[(0.5, -3), (7, -2), (7, 3), (0.5, 3)])
        k.rod((2.4, 0, 3.2), (6.6, 0, 2.6), 0.5, 'dark', n=5, upto=0)


def spare_link(k):
    """one spare link: plate, two grousers across, guide horn"""
    box(k, -3.0, -9.2, -1.5, 3.0, 9.2, 0.7, 'track', 0.3, axis='y', upto=1); [box(k, x - 0.55, -10.6, 0.5, x + 0.55, 10.6, 2.6, 'track', 0, axis='y', upto=0) for x in (-2.1, 1.6)]
    k.armour([(-1.7, -1.2, 0.5), (1.7, -1.2, 0.5), (1.7, 1.2, 0.5), (-1.7, 1.2, 0.5), (-0.7, -0.8, 5.2), (0.7, -0.8, 5.2), (0.7, 0.8, 5.2), (-0.7, 0.8, 5.2)],
        [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)], 'track', 0, upto=0)


def guard(k, x0, z0, xm, x1, z1, y0, y1, ribs=3):
    """rounded mudguard over the end of a track: sheet bent from the fender (x0, z0) by way of (xm, z0) down to (x1, z1), pressed ribs, rolled edge, side cheek"""
    t = np.linspace(0, 1, 6)[:, None]; q = (1 - t) ** 2 * [x0, z0] + 2 * t * (1 - t) * np.array([xm, z0]) + t ** 2 * [x1, z1]; d = np.gradient(q, axis=0); d /= np.linalg.norm(d, axis=1)[:, None]
    n = np.column_stack([-d[:, 1], d[:, 0]]); n = n * np.where(n[:, 1:] < 0, -1, 1); band = lambda a, b, c=slice(None): np.vstack([(q + n * a)[c], (q + n * b)[c][::-1]]); f = np.sign(x1 - x0)
    k.ext(band(0, 0.9), y0, y1, 'paint', 'y', 0.2, 0, upto=2)
    for i in range(ribs): y = y0 + (y1 - y0) * (i + 1) / (ribs + 1); k.ext(band(0.85, 1.5, slice(1, -1)), y - 0.9, y + 0.9, 'paint', 'y', 0, 0, upto=0)
    k.ext(np.vstack([q, [(x1 - f * 2.0, z1 - 1.5), (x0, z0 - 5.0)]]), y1 - 0.9, y1, 'paint', 'y', 0.15, 0, upto=0); e = q[-1] + n[-1] * 0.4; k.rod((e[0], y0 + 0.2, e[1]), (e[0], y1 - 0.2, e[1]), 0.65, 'paint', n=6, upto=0)


def skirts(k, xs, z1, y, lost=()):
    """rubber-fabric side skirts of the T-55AM: sheets that overlap, bulge a little and hang from a bolted strip; the first is cut away over the front wheel"""
    n = len(xs) - 1; box(k, min(xs), y - 2.2, z1 - 3.0, max(xs), y - 1.4, z1 - 0.95, 'paint', 0.2, axis='x', upto=1); rng = np.random.RandomState(4)
    for i in range(n):
        x1, x0 = xs[i], xs[i + 1]; lo = 29.0 + 0.7 * rng.uniform(-1, 1); a = 0.4 + 1.1 * rng.uniform(); f = rng.uniform(-1, 1, 5) * 0.55; yy = y - 0.35 * (i % 2)
        if i in lost: box(k, x0 + 1, y - 0.9, z1 - 2.9, x1 - 1, y - 0.3, z1 - 1.4, 'paint', 0.1, axis='x', upto=0); continue
        X = np.linspace(x0 + 0.12, x1 - 0.12, 5); u = np.linspace(0, 1, 5); P = []
        Z = lo + 0 * X + (np.clip((X - x1 + 13) / 13, 0, 1) ** 1.2 * 9.0 if i == 0 else 0.0) + (np.clip((x0 + 10 - X) / 10, 0, 1) * 5.0 if i == n - 1 else 0.0)
        for j, x in enumerate(X):
            zz = np.array([z1 - 0.4, z1 - 7, (z1 + Z[j]) / 2 - 2, Z[j]]); h = (z1 - zz) / (z1 - lo); o = yy + np.tan(np.radians(a)) * (z1 - zz) + f[j] * h ** 1.5
            q = np.column_stack([np.full(4, x), o, zz]); P.append(np.vstack([q, q[[3, 0]] - [0, 0.9, 0]]))
        skin(k, P, 'skirt', cut=(0, 4), td=(1.0, 0.25), sa=48, upto=3)
        with k.printed([(x, yy + 0.55, z1 - 1.7) for x in np.arange(x0 + 2.5, x1 - 1, 5.6)], 0.62): box(k, x0 + 0.5, yy - 0.1, z1 - 2.8, x1 - 0.7, yy + 0.55, z1 - 0.7, 'paint', 0.15, 0, axis='x', upto=0)


def boot(k, X, n=24, seed=3):
    """canvas dust cover of the gun mount: loops [(x, half width, half height, squareness, pleat depth)], folds that run round and along"""
    ph = np.random.RandomState(seed).uniform(0, 6.28, 4); LP = []
    for i, (x, w, h, p, f) in enumerate(X):
        L = superloop(w, h, n, p); a = np.arctan2(L[:, 1], L[:, 0]); g = 1 + f * (0.6 * np.sin(5 * a + ph[0] + 0.35 * i) + 0.5 * np.sin(8 * a + ph[1] - 0.5 * i) + 0.3 * np.sin(3 * a + ph[2]))
        LP.append(np.column_stack([x + 3 * f * np.sin(4 * a + ph[3]), L[:, 0] * g, L[:, 1] * g]))
    k.loft(LP, 'canvas', caps=(0, 0), split=2, sa=80)


def roll(k, p0, p1, r, seed=1):
    """rolled tarpaulin between two points: uneven, pinched by two straps, tucked ends"""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float); L = np.linalg.norm(p1 - p0); g = np.random.RandomState(seed); th = np.arange(12) * np.pi / 6; LP = []
    for t, f in ((0, 0.55), (0.015, 0.9), (0.10, 1.03), (0.22, 0.92), (0.36, 1.05), (0.5, 0.99), (0.64, 1.06), (0.78, 0.92), (0.9, 1.04), (0.985, 0.92), (1, 0.5)):
        w = r * f * (1 + 0.06 * np.sin(2 * th + g.uniform(-1, 1) * 2) + 0.045 * np.sin(5 * th + 9 * t)); LP.append(np.column_stack([np.full(12, t * L), w * np.cos(th), w * np.sin(th) - 0.5 * np.sin(np.pi * t)]))
    with k.at(p0, geo.look_frame(p1 - p0)):
        k.loft(LP, 'canvas', caps=(0, 0), split=2); k.turn([(0.01, 0), (0.01, r * 0.55)], 'canvas', 12, upto=1); k.turn([(L - 0.01, r * 0.5), (L - 0.01, 0)], 'canvas', 12, upto=1)
        for t in (0.22, 0.78): k.turn([(t * L - 0.9, r * 1.1), (t * L + 0.9, r * 1.1)], 'strap', 12, upto=0); box(k, t * L - 1.2, -1.0, r * 0.9, t * L + 1.2, 1.0, r * 1.1 + 0.6, 'steel', 0, axis='x', upto=0)


# ---------------------------------------------------------------- running gear
def wheel(k, r, w, gap, n=20, arms=5):
    """dual road wheel of the late T-55 ('starfish'): rubber tyres, a dished disc with raised arms and dark openings between them, hub cap with printed bolts"""
    rim = r - 2.4; y = (gap + w) / 2; o = y + w / 2; h = w / 2; ro = r * 0.24
    k.turn([(y - h, r - 0.2), (y + h - 0.8, r - 0.1), (y + h, r - 0.9), (y + h, rim)], 'rubber', n, axis='y', upto=3); k.turn([(-y - h, rim - 1.0), (-y - h, r - 0.2), (-y + h, r - 0.2)], 'rubber', 12, axis='y', upto=0)
    with k.printed([(ro * np.cos(a), o - 0.2, ro * np.sin(a)) for a in np.arange(8) * np.pi / 4], 0.7):
        k.turn([(o - 0.5, rim + 0.05), (o - 3.5, r * 0.57), (o - 0.5, r * 0.29), (o + 1.4, r * 0.15), (o + 1.7, 0)], 'paint', n, axis='y', upto=3)
    a0, a1, c = r * 0.27, rim - 0.6, r * 0.61
    for i in range(arms):
        with k.at((0, 0, 0), R('y', 360 / arms * i)), k.inst('arm'):
            k.armour([(a0, o - 4, -2.9), (a1, o - 4, -2.6), (a1, o - 4, 2.6), (a0, o - 4, 2.9), (a0, o - 0.3, -1.9), (a1, o - 0.9, -1.4), (a1, o - 0.9, 1.4), (a0, o - 0.3, 1.9)], [(0, 1, 5, 4), (2, 3, 7, 6), (7, 4, 5, 6)], 'paint', 0, upto=1)
        with k.at((0, 0, 0), R('y', 360 / arms * (i + 0.5))), k.inst('gap'):
            t = np.arange(8) * np.pi / 4; q = np.column_stack([np.cos(t), np.sin(t)]); pc = Piece()
            pc.put(np.column_stack([c + 0.18 * r * q[:, 0], np.full(8, o - 2.9), 0.13 * r * q[:, 1]]), 0.5 + 0.5 * q, [(0, j + 1, j) for j in range(1, 7)], pc.chart(0.36 * r, 0.26 * r, 'pit')); k.emit(pc, 1)
    with k.use(td=0.3): k.turn([(-y - h + 0.6, 0), (-y - h + 0.6, rim)], 'paint', 10, axis='y', upto=0); k.turn([(-y + h, r * 0.4), (y - h, r * 0.4)], 'dark', 7, axis='y', upto=0)


def gear(k):
    """everything of the left track but the belt: goes into track_l; track_r is its mirror"""
    with k.use(mud=15, dust=1.0, wear=1.3):
        with k.tag('wheels'):
            for i, x in enumerate(WX):
                with k.at((x, TY, WZ), R('y', 23 * i)), k.inst('wheel'): wheel(k, WR, 6.6, 5.0)
        with k.tag('idler'), k.at((IDLER[0], TY, IDLER[1])): wheel(k, IR, 5.0, 5.6, 16)
        with k.tag('sprocket'), k.at((SPROCKET[0], TY, SPROCKET[1])): k.sprocket(TEETH, PR, 3.6, 17.0)


# ---------------------------------------------------------------- hull
REAR = -127.0                                                  # rear plate; the drums and the log behind it fill the box


def gz(x):
    """height of the glacis block's face at x"""
    return 61.2 - (x - 109) * (61.2 - 44.0) / 32.5


GN = np.array([0.468, 0, 0.884])                               # its normal


def hull(k, wreck=False):
    lost = (0, 1, 3) if wreck else (); both = lambda name: [((k.mirror() if s < 0 else k.at()), k.inst(name)) for s in S]
    with k.tag('armour'), k.use(mud=18, wear=1.0):
        # one slab-sided box between the tracks: 60 degree glacis, deck at 58, engine deck falling a little to the rear
        P = [(137, 37), (101.5, 58), (-60, 58), (-123, 56), (REAR, 51), (-124, 29), (-116, 20), (110, 20)]; n = len(P)
        k.armour([(x, -42.6, z) for x, z in P] + [(x, 42.6, z) for x, z in P], [list(range(n)), [n + i for i in range(n)][::-1]] + [[(i + 1) % n, i, n + i,
            n + (i + 1) % n] for i in range(n)], 'paint', 0.8, td={0: 0.4, 1: 0.4, 8: 0.25})
        # BDD block on the glacis: a flat box of plates, 6 u thick, chamfered all round
        k.prism([(142.5, -38), (142.5, 38), (139, 40), (107.5, 40), (107.5, -40), (139, -40)], [(141.5, -36.6), (141.5, 36.6), (138, 38.6), (109, 38.6), (109, -38.6),
            (138, -38.6)], [36.4, 36.4, 38.4, 55.8, 55.8, 38.4], [44.0, 44.0, gz(138), 61.2, 61.2, gz(138)], 'paint', 1.0, td={7: 0.02})
        for s in S: box(k, -121.4, s * 42, 47.2, 118.8, s * 72.6, 48.2, 'paint', 0.3, axis='x', upto=2, caps=(0, 0))            # fenders
    with k.tag('glacis'):
        for a, b in both('gl'):
            with a, b:
                k.seam((137, 42.75, 37.6), (102, 42.75, 58.2), (0, 1, 0), 0.7); k.seam((138.5, 40.2, 39.0), (108, 40.2, 56.0), (0, 0.8, 0.6), 0.55)
                for x in (133, 113.5): eye(k, (x, 33.5, gz(x) - 0.3), (0, 1, 0), 2.2, 0.75, GN)
                for x, y in ((130, 13), (119, 22)):          # plugged filler holes
                    with k.at((x, y, gz(x)), geo.look_frame(GN)), k.printed([(0.8, 0, 0)], 1.2): k.turn([(-0.2, 3.0), (0.6, 2.8), (0.8, 0)], 'paint', 12, upto=0)
                # splash board: two sheets meeting in a point, on brackets
                k.armour([(117.6, 0, 55.6), (110.6, 37.5, 59.4), (111.8, 37.5, 58.8), (119.0, 0, 55.0), (115.6, 0, 63.8), (108.6, 37.5, 66.0), (109.6, 37.5, 66.0),
                    (116.8, 0, 63.8)], [(0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (4, 5, 6, 7)], 'paint', 0.25, upto=2)
                k.armour([(105.6, 20, 58.6), (105.6, 21, 58.6), (114.0, 21, 57.6), (114.0, 20, 57.6), (111.4, 20, 64.2), (111.4, 21, 64.2), (112.4, 21, 64.2), (112.4, 20, 64.2)],
                    [(0, 1, 5, 4), (1, 2, 6, 5), (3, 0, 4, 7), (4, 5, 6, 7)], 'paint', 0, upto=0)
        k.seam((141.2, 0, gz(141.2) + 0.05), (109.3, 0, gz(109.3) + 0.05), GN, 0.6)
    with k.tag('nose'), k.use(mud=30):
        for a, b in both('nose'):
            with a, b: hook(k, (129.6, 29, 31.0))
        with k.at((124.4, 0, 29.4), R('y', 57.8)):          # spare links under a bar on the lower plate
            for i in range(3):
                with k.at((0, (i - 1) * 7.0, 1.2), R('z', 90)), k.inst('spare'): spare_link(k)
            box(k, -1.3, -12.5, 3.9, 1.3, 12.5, 4.8, 'paint', 0.3, axis='y', upto=0)
    with k.tag('ring'): k.turn([(57.0, 46.5), (61.6, 45.5), (61.6, 40)], 'paint', 40, axis='z', c=(*K.RING[:2], 0), upto=2)
    with k.tag('front'):
        for a, b in both('guard'):
            with a, b: guard(k, 119, 47.4, 141, 147.2, 38.5, 44.4, 72.6); k.mudflap(147.0, 46, 71.6, 32.5, 39.5, 1, 4)
        # head lamps in their cages: white and black-out right, infra-red left
        for y, kd in ((-23.5, 'head'), (-32.5, 'cover'), (29.0, 'head')): k.lamp((122.5, y, gz(122.5) + 5.8), 3.7, kind=kd, guard=False)
        zz = gz(127)
        for i, (y0, y1) in enumerate(((-38, -18), (23.5, 34.5))):
            k.pipe([(119.5, y0, gz(119.5)), (127.5, y0, zz + 3.5), (127.5, y0, zz + 11), (118, y0, zz + 14.6), (118, y1, zz + 14.6), (127.5, y1, zz + 11), (127.5, y1, zz + 3.5),
                (119.5, y1, gz(119.5))], 0.5, 'paint', 6, steps=1, upto=0)
            for z in (3.5, 7.2): k.rod((127.5, y0, zz + z), (127.5, y1, zz + z), 0.45, 'paint', n=6, upto=0)
            for j in range(1, 3 - i): y = y0 + (y1 - y0) * j / (3 - i); k.pipe([(127.5, y, zz + 3.4), (127.5, y, zz + 11), (118, y, zz + 14.6)], 0.42, 'paint', 5, steps=1, upto=0)
        # driver's hatch with a raised rim, two vision blocks, battery cover
        k.turn([(57.8, 14.0), (58.9, 13.8), (59.2, 13.2), (59.2, 11.8)], 'paint', 24, axis='z', c=(87, 22, 0), upto=0); k.hatch((87, 22, 58.4), 12.4, 1.8, yaw=90, dome=1.4)
        for y in (15.5, 28.5): k.periscope((101.0, y, 58.0), 0, 6.0, 3.4, 3.2)
        with k.printed([(x, y, 58.6) for x in (77, 83.5, 90) for y in (-28, -8)], 0.8): k.ext(rounded(rect(75, -30, 92, -6), 2, 1), 57.8, 58.6, 'paint', 'z', 0.3, 0, caps=(0, 1), upto=0)
    with k.tag('deck'), k.use(oil=0.75, wear=1.2), k.at((-60.0, 0, 58), R('y', -1.818)):          # lies along the falling engine deck
        pts = [(x, y, 1.1) for x in (-27.5, -4.5) for y in np.arange(-30, 31, 10)] + [(-16, y, 1.1) for y in (-32.5, 32.5)]
        with k.printed(pts, 0.75), k.use(scuff=0.5): k.ext(rounded(rect(-29.5, -34, -2.5, 34), 3, 2), -0.4, 1.1, 'paint', 'z', 0.4, 0, caps=(0, 1), upto=2)
        for a, b in both('eng'):
            with a, b:
                k.ext(rounded(rect(-25, 8, -7, 28), 2.4, 1), 1.0, 1.75, 'paint', 'z', 0.5, 0, caps=(0, 1), upto=0); k.rail([(-20, 18, 1.4), (-20, 18, 3.4), (-12, 18, 3.4), (-12, 18, 1.4)], 0.45, upto=0)
                for y in (12, 25): k.rod((-2.6, y - 2, 0.9), (-2.6, y + 2, 0.9), 0.8, 'paint', n=7, upto=0)
                k.grille(-44.5, 1.2, -31.5, 35, 0, 5, 'y', 1.3, 2.2, 0.44, 0.7, upto=0)          # radiator louvres
                k.turn([(-0.2, 3.2), (1.2, 3.1), (1.9, 2.4), (1.9, 0)], 'paint', 14, axis='z', c=(-53, 31, 0), upto=0); eye(k, (-59, 38.5, 0), (1, 0, 0))
        box(k, -45.0, -0.9, -0.2, -31.0, 0.9, 2.6, 'paint', 0.3, axis='x', upto=0); k.grille(-59.5, -24, -47, 24, 0, 5, 'y', 1.3, 2.2, 0.44, 0.7, upto=0)          # fan outlet
        k.turn([(-0.2, 4.4), (0.9, 4.3), (1.5, 3.4), (1.5, 0)], 'paint', 16, axis='z', c=(-16, 0, 1.0), upto=0)
    with k.tag('fenders'):
        for x in (64, 24, -16):          # flat fuel tanks on the right, joined by a pipe
            with k.at((x, 0, 0)), k.inst('cell'): fuel_cell(k, 0, 37, -68.8, -46.8, 48.2, 57.4)
        with k.at((-26, 0, 0), R('z', 180)), k.inst('cell'): fuel_cell(k, -37, 0, -68.8, -46.8, 48.2, 57.4)          # and one on the left
        k.pipe([(-17, -50, 50.5), (30, -45.6, 50.5), (62.5, -45.6, 50.5), (100, -45.0, 50.5)], 0.6, 'dark', 6, steps=1, upto=0)
        bin_(k, -58, -69.5, 48.2, -20, -47, 57.2, side=-1, press='cross'); bin_(k, 60, 47, 48.2, 102, 69.5, 57.4, press='cross', latches=3); bin_(k, 14, 47, 48.2, 57, 69.5, 56.6)
        # exhaust on the left rear: louvred outlet in a cast box, heat shield over it
        with k.use(heat=0.9, rust=0.9): box(k, -104, 47.5, 48.1, -72, 69.0, 55.0, 'paint', 1.2, axis='x', upto=2); k.louvre((-88, 69.0, 51.8), 27, 6.4, 4, R('z', 90), 1.8, 'exhaust')
        k.ext([(47.5, 55.6), (69.8, 55.6), (71.6, 54.4), (71.6, 55.0), (70.2, 56.4), (47.5, 56.4)], -103, -73, 'paint', 'x', 0.15, 0, upto=0)
        # tools on the right rear, jack block
        box(k, -104, -68, 48.2, -96, -48, 54.0, 'wood', 0.5, axis='y', upto=1); [box(k, -104.4, y - 0.8, 48, -95.6, y + 0.8, 54.5, 'dark', 0.2, axis='x', upto=0) for y in (-63, -53)]
        k.shovel((-94.5, -64.5, 48.4), (1, 0, 0), (0, 0, 1), 33); k.axe((-92, -51, 48.7), (1, 0, 0), (0, 0, 1), 30); k.crowbar((-93, -57.6, 48.4), (1, 0, 0), (0, 0, 1), 34)
        for x in (110, 62.5, 22.5, -18, -64, -110):          # stiffening beads across the sheet
            for s in S: box(k, x - 0.6, s * 43, 47.9, x + 0.6, s * 72.0, 48.75, 'paint', 0, 0, axis='y', upto=0, caps=(0, 0))
        for s in S: k.cable([(110, s * 65.5, 49.4), (103, s * 70.2, 50.0), (78, s * 71.2, 51.6), (30, s * 71.2, 50.6), (-15, s * 71.2, 51.4), (-62, s * 71.2, 50.6)], 0.85, eyes=(1, 0), clamps=(0.16, 0.44, 0.72), steps=3)
    with k.tag('rear'), k.use(mud=26):
        for a, b in both('rear'):
            with a, b:
                guard(k, -121.6, 47.4, -132, -136.5, 43.5, 44.4, 72.6, 2); hook(k, (-124.2, 30, 27.5), 180); k.marker((-134, 64, 50.0), size=(1.6, 3.6, 2.4))
                k.rod((-134.5, 64, 45), (-134.5, 64, 49.5), 0.7, 'dark', n=6, upto=0)
        for y in (-21.5, 21.5):          # fuel drums on brackets
            with k.at((-138.9, y, 49.7)), k.inst('drum'):
                with k.use(mud=0, wear=1.6): drum(k, -19.5, 19.5, 9.9)
                for e in (-11.5, 11.5):
                    k.turn([(e - 1.1, 10.3), (e + 1.1, 10.3)], 'dark', 20, axis='y', upto=0)
                    k.ext([(9.0, -8.5), (14.5, -14), (14.5, 5), (10.6, 3), (9.4, -3), (6.5, -8.0)], e - 0.8, e + 0.8, 'paint', 'y', 0.2, 0, upto=1)
        # unditching log under the drums
        rng = np.random.RandomState(8); th = -np.arange(12) * np.pi / 6; C = np.array([-139.2, 0, 33.6])
        k.loft([np.column_stack([w * np.cos(th) * (1 + 0.05 * np.cos(3 * th + p)), np.full(12, y), w * np.sin(th) * (1 + 0.05 * np.cos(3 * th + p))]) + C + [0.4 * o, 0, 0] for y, w, p, o in
            zip(np.linspace(-58, 58, 8), 4.25 * rng.uniform(0.90, 1.06, 8), rng.uniform(0, 1.5, 8), rng.uniform(-1, 1, 8))], 'bark', caps=(0, 0), split=2)
        k.turn([(57.5, 4.0), (58.1, 3.9), (58.1, 0)], 'wood', 12, axis='y', c=C, upto=2); k.turn([(-58.1, 0), (-58.1, 3.9), (-57.5, 4.0)], 'wood', 12, axis='y', c=C, upto=2)
        for y in (-38, 38): k.turn([(y - 1.0, 5.1), (y + 1.0, 5.1)], 'dark', 12, axis='y', c=C, upto=0); box(k, -136, y - 1, 31.5, -123.5, y + 1, 33.5, 'dark', 0.3, axis='x', upto=0)
    with k.tag('skirts'), k.use(mud=30):
        for s in S:
            with (k.mirror() if s < 0 else k.at()), k.inst('skirt%d' % (s if wreck else 0)): skirts(k, [118.6, 87, 52, 16, -20, -56, -96], 48.0, 71.6, lost if s > 0 else ())


# ---------------------------------------------------------------- turret
DZ = [0, 3, 8, 15, 22, 29, 34.5, 38, ROOF]
BA = np.array([14.5, 22, 31, 40, 49, 58, 67, 76, 85, 92])      # angles of the brow's sections


def dome(z):
    """half length and half width of the cast dome at height z"""
    return np.interp(z, DZ, [47, 51.5, 53, 51.5, 47, 39.5, 31.5, 23, 13]), np.interp(z, DZ, [46, 49.5, 51, 49.5, 45, 38, 30, 22, 12])


def dz(x, y):
    """height of the dome over a point of the turret's plan"""
    z = np.linspace(ROOF, 8, 200); a, b = dome(z); return float(z[np.argmax(((x + 3) / a) ** 2 + (y / b) ** 2 <= 1)])


def top_z(a): return np.interp(abs(a), [14, 70, 92], [31.0, 30.0, 27.0])          # height of the brow's upper edge


def brow_at(a, z):
    """a point on the brow armour's outer face: angle a from straight ahead (degrees), height z above the ring"""
    t = np.radians(a); f = np.interp(z, [4.6, 9.8, top_z(a) - 3.6], [1.0, 1.03, 0.875]); return np.array([66.5 * np.cos(t) * f - 3, 59.0 * np.sin(t) * f, z])


def turret(k):
    both = lambda name: [((k.mirror() if s < 0 else k.at()), k.inst(name)) for s in S]
    with k.tag('shell'), k.use(cast=1.0, wear=0.9):
        with bored(k, *HATCH, 15.6, 20): k.loft([superloop(*dome(z), 60, 2.12, (-3, 0), max(z, 0.4)) for z in DZ], 'paint', caps=(1, 1), split=5)
        k.weld([(np.cos(t) * 27 - 3, np.sin(t) * 26, dz(np.cos(t) * 27 - 3, np.sin(t) * 26) + 0.1) for t in np.linspace(0.35, 3.3, 12)], 0.55)          # seam of the roof plate
    with k.tag('brow'):
        # BDD brow: two horseshoes with the gun between them; section from the lower lip over the widest line to the roof
        P = []
        for a in BA:
            t = np.radians(a); cs, sn = np.cos(t), np.sin(t); z = top_z(a); e = lambda f, h: (66.5 * f * cs - 3, 59.0 * f * sn, h); q, w = dome(z), dome(5)
            P.append([(w[0] * 0.93 * cs - 3, w[1] * 0.93 * sn, 3.6), e(0.965, 3.6), e(1.0, 4.6), e(1.03, 9.0), e(1.02, 10.6), e(0.875, z - 3.6), e(0.845, z - 1.9), (q[0] * cs * 0.96 - 3, q[1] * sn * 0.96, z + 0.6)])
        for s, (a, b) in zip(S, both('fit')):
            pts = [(53.2 * np.cos(np.radians(a)) - 3, 47.2 * np.sin(np.radians(a)), top_z(a) - 0.6) for a in (17, 33, 43, 62, 72, 88)]
            with (k.mirror() if s < 0 else k.at()), k.inst('bdd%d' % s), k.printed(pts, 1.3): skin(k, P, cut=(1, 5, 7), td=(1.0, 0.8, 0.05), sa=40)          # own texels a side: the number
            with a, b:
                for a in (24, 52, 82): t = np.radians(a); eye(k, (53.2 * np.cos(t) - 3, 47.2 * np.sin(t), top_z(a) - 1.2), (-np.sin(t), np.cos(t), 0))          # eyes and filler plugs on the roof of each half
                for a in (37.5, 80.0): t = np.radians(a); k.seam(brow_at(a, 10.8), brow_at(a, top_z(a) - 3.8), (np.cos(t), np.sin(t), 0.4), 0.6)          # joints of the segments
    with k.tag('hatches'):
        # commander's cupola, left: blocks and the day/night sight in front
        k.cupola((-12, 19, ROOF - 7.5), 15.2, 9.0, 8, skip=(0, 3, 4, 5)); k.hatch((-12, 19, ROOF + 1.3), 12.2, 1.8, yaw=180, dome=1.2)
        with k.use(cast=0.5): box(k, 1.5, 13.8, ROOF - 5, 7.2, 24.2, ROOF + 4.8, 'paint', 1.2, axis='z', upto=2)
        box(k, 7.1, 15.2, ROOF - 1.2, 7.5, 22.8, ROOF + 3.4, 'glass', 0, 0, axis='x', upto=1); box(k, 6.8, 14.2, ROOF + 3.7, 9.0, 23.8, ROOF + 4.5, 'paint', 0.2, axis='y', upto=0)
        k.lamp((5.0, 29.5, ROOF + 3.6), 2.6, guard=False)
        # loader's hatch, right: open, one can look in; the ring of the heavy machine gun round it
        k.turn([(ROOF - 11, 18.2), (ROOF + 0.6, 17.8), (ROOF + 1.1, 18.6), (ROOF + 2.4, 18.6), (ROOF + 2.9, 18.0), (ROOF + 2.9, 14.6), (ROOF - 12, 14.6)], 'paint', 32, axis='z', c=(*HATCH, 0))
        with k.use(td=0.3): k.turn([(ROOF - 11.9, 14.7), (ROOF - 26, 14.7), (ROOF - 26, 0)], 'inner', 14, axis='z', c=(*HATCH, 0), upto=2)
        box(k, HATCH[0] - 11, HATCH[1] - 5, ROOF - 25, HATCH[0] - 3, HATCH[1] + 5, ROOF - 17, 'canvas', 1.0, axis='z', upto=0); k.hatch((*HATCH, ROOF + 2.4), 14.8, 1.8, open_=108, yaw=0, dome=1.3)
        # gun arm: a cast bracket from the ring to the pivot, clamp screw
        k.ext(rounded([(1.5, ROOF + 0.4), (8.6, ROOF + 0.4), (9.2, ROOF + 4), (8.6, 52.0), (3.6, 52.0), (2.6, ROOF + 5)], [0, 0.8, 1.5, 0.6, 0.6, 1.5], 2), HATCH[1] - 2.0, HATCH[1] + 2.0, 'dark', 'y', 0.4, 0, upto=3)
        box(k, 1.7, HATCH[1] - 6.5, ROOF + 0.6, 6.0, HATCH[1] + 6.5, ROOF + 3.6, 'dark', 0.5, axis='y', upto=1); k.rod((6.0, HATCH[1] - 3.2, 46.5), (6.0, HATCH[1] + 3.8, 46.5), 1.0, 'dark', n=8, upto=0)
        k.periscope((5, -37, dz(5, -37) + 0.2), 0, 4.8, 3.8)          # loader's periscope
    with k.tag('sights'):
        # the gunner's sight under an armoured hood
        k.ext(rounded([(17, 30), (31, 30), (31, 41.6), (28.5, 43.2), (19, 42.4), (17, 40)], [0, 0, 0.8, 1.2, 1.5, 1.0], 1), 13.5, 25.5, 'paint', 'y', 0.9, 0, upto=2); box(k, 30.9, 15.2, 35.6, 31.4, 23.8, 41.0, 'glass', 0, 0,
            axis='x', upto=1); box(k, 30.4, 14.2, 41.3, 33.4, 24.8, 42.2, 'paint', 0.2, axis='y', upto=0); [k.bolt((x, y, 42.8), (0, 0, 1), 0.6, 0.5, 'paint') for x in (21, 27) for y in (15.5, 23.5)]
        # infra-red searchlight right of the gun, with its cable
        k.lamp((37.5, -19.5, 40.0), 5.6, guard=False); k.ext(rounded([(27, 27), (38, 27), (37.5, 33), (33.5, 36.5), (30, 36.5)], 1.0, 1), -21.3, -17.7, 'paint', 'y', 0.4, 0, upto=1)
        k.pipe([(33.5, -19.5, 37.6), (30, -20, 35), (24, -22, dz(24, -22) + 0.5), (16, -25, dz(16, -25) + 0.3)], 0.55, 'dark', 6, steps=3, upto=0)
    with k.tag('smoke'):          # eight tubes on the left behind the brow (NVA layout), on two rails and two arms
        T = [(-3.0 - 7.4 * (i % 4), 55.0 + 3.6 * (i // 4) - 1.25 * (i % 4), 26.0 - 5.6 * (i // 4), 26 + 7 * (i % 4), 24) for i in range(8)]
        for x, y, z, yw, pt in T:
            with k.at((x, y, z), R('z', yw) @ R('y', -pt)), k.inst('tube'): k.turn([(0, 0), (0, 1.85), (10.9, 1.85), (10.9, 0)], 'paint', 10, upto=2); k.turn([(-0.2, 2.2), (2.2, 2.2), (2.3, 1.8)], 'paint', 10, upto=0); k.turn([(9.5, 1.8), (9.7, 2.15), (11.2, 2.05), (11.2, 0)], 'dark', 10, upto=0)
        for j in (0, 4): a = np.array([t[:3] for t in T[j:j + 4]]) + [1.0, -1.4, -2.3]; k.pipe([a[0] + [4, 1.0, 0], *a, a[-1] - [3, 1.0, 0]], 0, 'dark', steps=1, sec=rect(-1.1, -0.4, 1.1, 0.4), upto=1)
        for x, y in ((-7.0, 53.5), (-22.0, 51.0)):
            k.armour([(x - 0.6, y - 9, 20), (x + 0.6, y - 9, 20), (x + 0.6, y + 1.5, 16.6), (x - 0.6, y + 1.5, 16.6), (x - 0.6, y - 10, 26), (x + 0.6, y - 10, 26), (x + 0.6, y + 0.5, 25), (x - 0.6, y + 0.5, 25)],
                [(0, 3, 2, 1), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)], 'paint', 0.2, upto=1)
    with k.tag('stowage'):
        for s, a, w in ((1, 152, 26), (1, -152, 26), (0, 180, 24)):          # bins round the rear
            t = np.radians(a); r = 50.0 if s else 51.5
            with k.at((r * np.cos(t) - 3, r * 0.95 * np.sin(t), 0), R('z', a - 90)), k.inst('rbin%d' % s): bin_(k, -w / 2, 0, 9.0, w / 2, 8.5, 22.5, press='', r=1.4)
        for i in (0, 1):          # ammunition boxes of the roof gun on a shelf, right
            with k.at((-16 - 14.5 * i, -51.0 + 2.8 * i, 10.0), R('z', -8 - 8 * i)), k.inst('ammo'):
                box(k, -6.3, -7.6, 0, 6.3, 0, 9.4, 'paint', 0.5, axis='z', upto=1); box(k, -6.7, -8.0, 9.0, 6.7, 0.2, 11.6, 'paint', 0.4, axis='z', upto=0); box(k, -1.0, -8.5, 6.2, 1.0, -7.4, 10.2, 'dark', 0.2, axis='z', upto=0)
                k.pipe([(-3, -4, 11.4), (-3, -4, 13.0), (3, -4, 13.0), (3, -4, 11.4)], 0.4, 'dark', 5, steps=1, upto=0)
        box(k, -38, -54, 9.2, -8, -40, 10.2, 'paint', 0.2, axis='x', upto=1); roll(k, (-53.5, -27, 27.0), (-53.5, 25, 27.0), 4.4)
    with k.tag('fittings'):
        k.aerial((-30, 30, dz(-30, 30) - 0.4), 86, r=0.42); x, y = -34, 2; z = dz(x, y)
        # cross-wind sensor of the fire control: a mast on the roof's rear edge
        k.turn([(z - 0.6, 3.2), (z + 1.4, 3.0), (z + 1.8, 1.9), (z + 6, 1.7), (z + 6.4, 1.0), (z + 19, 0.8), (z + 19.2, 1.8), (z + 20.2, 2.0), (z + 23.4, 2.0), (z + 24.0, 1.3), (z + 24.0, 0)], 'dark', 10, axis='z', c=(x, y, 0), upto=2)
        for q, a in (((-27, -33), -125), ((22, 34), 40)):          # laser warning heads
            with k.at((*q, dz(*q)), R('z', a)), k.inst('lwr'): box(k, -2, -1.6, -1, 0, 1.6, 4.5, 'dark', 0.3, axis='z', upto=1); k.turn([(-1.8, 1.5), (0.6, 1.8), (0.9, 1.4), (0.9, 0)], 'dark', 10, c=(0, 0, 3.4), upto=0)
        k.rail([(dome(20)[0] * np.cos(np.radians(a)) * f - 3, dome(20)[1] * np.sin(np.radians(a)) * f, 20.5) for a, f in ((116, 0.97), (117, 1.08), (126, 1.085), (135, 1.08), (136, 0.97))], 0.6)
        for y in (27, -24): eye(k, (-34, y, dz(-34, y) - 0.4), (0.7, 0.7 * np.sign(y), 0), 2.4, 0.8)


# ---------------------------------------------------------------- gun
def barrel(k):
    with k.tag('mantlet'):
        k.ext(ring(11.3, 16), -11.6, 11.6, 'paint', 'y', 0, upto=1); box(k, -3, -12.9, -12.5, 0.4, 12.9, 12.5, 'paint', 0.8, axis='x', upto=1)          # rotor in the dome's front, frame the cover is clamped to
        boot(k, [(0.8, 12.6, 12.2, 5.0, 0.0), (4.5, 12.2, 11.6, 4.0, 0.03), (9, 10.8, 10.2, 3.2, 0.05), (14, 10.4, 9.6, 2.8, 0.045), (18.5, 8.2, 7.8, 2.4, 0.06), (23, 7.6, 7.4, 2.1, 0.045), (27, 5.6, 5.6, 2.0, 0.02),
            (29.0, 4.9, 4.9, 2.0, 0.0)]); k.turn([(26.4, 5.6), (26.6, 6.3), (28.2, 6.0), (28.4, 5.0)], 'dark', 16, upto=0)
    with k.tag('laser'):          # rangefinder over the gun: bracket, armoured box, two windows under a hood, cable
        with k.at((0, 0, 1.7)):
            box(k, 5, -4.2, 4, 27, 4.2, 9.5, 'dark', 0.4, axis='x', upto=1)
            k.ext(rounded([(3.5, 9.0), (31, 9.0), (31, 18.6), (8, 19.2), (3.5, 16.5)], [0.5, 0.5, 1.0, 1.4, 1.4], 2), -8.2, 8.2, 'paint', 'y', 1.0, 0, upto=3)
            box(k, 30.6, -8.8, 18.3, 34.2, 8.8, 19.3, 'paint', 0.25, axis='y', upto=1); [box(k, 30.6, y - 0.4, 9.4, 33.4, y + 0.4, 18.6, 'paint', 0.2, axis='x', upto=0) for y in (-8.4, 8.4)]
            with k.printed([(31.3, y, z) for y in (-7, 7) for z in (10.4, 17.2)], 0.5): box(k, 30.8, -7.6, 9.8, 31.3, 7.6, 17.8, 'paint', 0.15, axis='x', upto=0)
            for y, r in ((-3.6, 2.9), (3.9, 2.3)): k.turn([(31.5, r), (32.0, r), (32.0, r + 0.5), (31.2, r + 0.6)][::-1], 'dark', 14, c=(0, y, 13.8), upto=0); k.turn([(31.6, r), (31.6, 0)], 'glass', 14, c=(0, y, 13.8), upto=0)
            box(k, 10, -6, 18.8, 24, 6, 19.7, 'paint', 0.3, axis='x', upto=0); k.pipe([(4.5, 5, 12), (0.5, 6, 12), (-3, 7, 9.5)], 0.7, 'dark', 6, steps=2, upto=0)
    with k.tag('tube'):
        k.turn([(28, 3.4), (201, 3.4)], 'paint', 14)
        for x0, x1, r in ((31, 88, 4.5), (90.5, 146, 4.3), (148.5, 198, 4.1)):
            k.turn([(x0, r - 0.9), (x0 + 0.3, r), (x1 - 0.3, r), (x1, r - 0.9)], 'sleeve', 18); box(k, x0 + 1.5, -0.8, r - 0.6, x1 - 1.5, 0.8, r + 0.2, 'sleeve', 0.12, axis='x', upto=0)
            for x in (x0 + 2.0, (x0 + x1) / 2, x1 - 2.0):
                k.turn([(x - 0.9, r - 0.1), (x - 0.6, r + 0.55), (x + 0.6, r + 0.55), (x + 0.9, r - 0.1)], 'dark', 14, upto=0); box(k, x - 0.7, -0.9, r - 1.3, x + 0.7, 0.9, r + 1.2, 'dark', 0, axis='y', upto=0)
        k.turn([(199, 3.6), (200, 5.0), (201.6, 5.9), (203, 6.1), (223.5, 6.1), (225.2, 5.8), (226.6, 4.9), (227.2, 3.7)], 'paint', 20)          # fume extractor
        k.turn([(204, 6.05), (204.3, 6.45), (205.5, 6.45), (205.8, 6.05)], 'paint', 20, upto=0)
        k.turn([(223, 0), (223, 2.18), (231.7, 2.18), (232, 2.5), (232, 3.7), (231.6, 4.0), (226, 4.0)][::-1], 'paint', 20)


# ---------------------------------------------------------------- roof gun
def roof_mg(k):
    """12.7 mm DShKM on its ring mount: pivot under the receiver, bore 4 above it"""
    with k.tag('gun'), k.use(wear=1.5):
        k.ext(rounded([(-17, 1.4), (13.5, 1.4), (15.5, 2.4), (15.5, 5.8), (12, 6.6), (9, 7.6), (-6, 7.6), (-9, 6.6), (-17, 6.2)], [0.6, 0, 0.6, 0.6, 0.6, 1, 1, 0.6, 0.6], 1), -2.0, 2.0, 'dark', 'y', 0.35, 0, upto=3)
        box(k, -4.5, -2.5, 6.4, 7.5, 2.5, 8.3, 'dark', 0.4, axis='x', upto=1); box(k, -3.6, -2.3, 2.2, 5.0, -1.9, 5.2, 'dark', 0.1, axis='x', upto=0); k.rod((-9, -1.9, 3.6), (-9, -4.0, 3.6), 0.6, 'dark', n=7, upto=0)
        k.turn([(15, 2.2), (17, 2.2), (17.4, 1.55), (52, 1.35), (57.5, 1.35)], 'dark', 12, c=(0, 0, 4.0), upto=3); ax = np.array([30, 0, 11.6])
        k.turn([q for x in np.arange(18.2, 39.0, 1.75) for q in ((x, 1.6), (x + 0.9, 2.65))] + [(39.2, 1.6)], 'dark', 10, c=(0, 0, 4.0), upto=0)          # cooling rings
        k.turn([(56.5, 1.4), (57.2, 2.3), (60.5, 3.0), (63.0, 3.1), (63.2, 2.6), (58, 0.9), (58, 0)], 'dark', 14, c=(0, 0, 4.0), upto=2)
        k.rod((14, 0, 1.4), (41, 0, 1.4), 0.75, 'dark', n=8, upto=1); box(k, 39.5, -1.3, 0.4, 43, 1.3, 5.4, 'dark', 0.35, axis='z', upto=1); box(k, 53.4, -0.35, 5.2, 55.4, 0.35, 9.0, 'dark', 0.12, axis='z', upto=0)
        # sights: ladder behind, ring in front for aircraft
        box(k, -8.2, -1.0, 6.4, -7.4, 1.0, 10.0, 'dark', 0.12, axis='z', upto=0); k.torus(3.4, 0.22, 'dark', 'x', ax, 16, 4, upto=0); k.torus(1.5, 0.18, 'dark', 'x', ax, 10, 3, upto=0); k.rod((30, 0, 5.2), (30, 0, 10.1), 0.3, 'dark', n=6, upto=0)
        for a in (0, 2.09, 4.19): d = np.array([0, np.cos(a), np.sin(a)]); k.rod(ax + d * 1.4, ax + d * 3.4, 0.16, 'dark', n=4, caps=False, upto=0)
    with k.tag('mount'), k.use(wear=1.3):
        box(k, -2.4, -2.4, -2.8, 2.4, 2.4, 1.6, 'dark', 0.4, axis='z', upto=1); k.rod((-20.8, -3, 1.4), (-20.8, 3, 1.4), 0.5, 'dark', n=6, upto=0); box(k, -19.6, -1.2, 0.2, -16.8, 1.2, 1.8, 'dark', 0.2, axis='y', upto=0)
        for y in (-2.9, 2.9):
            k.ext(rounded([(-5.5, -0.8), (6.5, -0.8), (9.5, 1.4), (9.5, 3.6), (-3.0, 3.6), (-5.5, 1.6)], 0.8, 1), y - 0.45, y + 0.45, 'dark', 'y', 0.15, 0, upto=0)
            k.rod((-7, y * 1.25, 2.0), (17, y * 1.25, 2.0), 0.85, 'dark', n=8, upto=0); k.rod((16, y * 1.25, 2.0), (16, y * 0.4, 2.6), 0.6, 'dark', n=6, upto=0)
            k.pipe([(-16.5, y * 0.6, 2.0), (-20.5, y, 1.6), (-21.6, y, 0.2), (-21.0, y, -4.6), (-18.6, y, -5.0)], 0.75, 'dark', 7, steps=2, upto=0)          # spade grips
    with k.tag('ammo'):          # box of 50 on the left, belt running up into the tray
        box(k, -6, 4.4, -3.4, 8.5, 11.6, 6.0, 'paint', 0.5, axis='x', upto=2); box(k, -1, 11.5, 1.6, 1, 12.3, 5.6, 'dark', 0.15, axis='z', upto=0); box(k, -7.4, 5.4, 0.6, -5.8, 10.6, 1.4, 'dark', 0.15, axis='y', upto=0)
        box(k, -6.4, 6.2, 5.0, 8.9, 11.9, 6.7, 'paint', 0.35, axis='x', upto=0)
        with k.use(rust=0.1, dust=0.4): [k.turn([(-4.6, 0), (-4.6, 0.5), (-1.2, 0.46), (0.1, 0.3), (1.8, 0.05)], 'brass', 6, c=(0, y, z), upto=0) for y, z in ((5.4, 6.9), (4.9, 8.0), (3.8, 8.4), (2.8, 7.9))]


# ---------------------------------------------------------------- wreck
def wreck(k):
    """burnt out: turret jumped off its ring and turned, gun down, skirts lost. Static, one model; runs on the kit's LOD 1..3"""
    with k.tag('hull'): hull(k, wreck=True)
    for s in S:
        with k.tag('gear'), (k.mirror() if s < 0 else k.at()), k.inst('gear'): gear(k)
    with k.at((K.RING[0] - 7, -8, 63.5), R('z', 31) @ R('x', -5) @ R('y', 2)):
        with k.tag('turret'): turret(k)
        with k.tag('barrel'), k.at(K.TRUNNION, R('y', 10)): barrel(k)


# ---------------------------------------------------------------- materials this tank adds
M.MATS.setdefault('brass', lambda s: M.raw(np.tile(M.c_(0.60, 0.47, 0.24), (s.n, 1)) * (1 + 0.15 * s.mid[:, None]), 0.34, 0.9, None, 0))
M.MATS.setdefault('copper', lambda s: M.raw(np.tile(M.c_(0.50, 0.30, 0.20), (s.n, 1)), 0.38, 0.9, None, 0))


# ---------------------------------------------------------------- data
def number_box(a, w, h, z):
    """where a number of size w x h sits on the brow armour round angle a: lower left corner, along, up (assembled frame)"""
    c = brow_at(a, z) + K.RING; t = np.radians(a); u = np.array([-np.sin(t) * 66.5, np.cos(t) * 59.0, 0]); u /= np.linalg.norm(u); v = brow_at(a, z + 5) - brow_at(a, z - 5); v /= np.linalg.norm(v)
    return dict(o=c - u * w / 2 - v * h / 2, u=u * w, v=v * h)


DROPS = {'hull': (0, 6.0, 9.0, 41.0, 1.6), 'turret': (0, 6.0, 9.0, 50.0, 2.4)}          # coarser from LOD1 on than the kit's DROP
PARTS = dict(hull=hull, turret=turret, barrel=barrel, roof_mg=roof_mg)
STENCILS = {'a': [], 'b': [dict(text='537', t=4, **number_box(a, 27, 13, 18.5)) for a in (60, -60)]}          # invented number, assembled frame
HITS = [((58, 72, 40), 7.5), ((-35, 72, 36), 6.0), ((52, 44, 78), 7.0), ((55, -45, 78), 8.0), ((122, 18, 52), 7.0), ((-60, -60, 57), 6.5), ((-60, -72, 38), 7.5)]
HULLS = dict(hull=[[(x, y, z) for y in (-42.6, 42.6) for x, z in ((142, 40), (107, 61), (-123, 57), (-127, 50), (-116, 20), (110, 20))],
                   [(x, y, z) for x in (-136, 142) for y in (-71, 71) for z in (45, 57)], [(x, y, z) for x in (-149, -127) for y in (-42, 42) for z in (30, 59)]],
             track_l=[[(x, y, z) for x in (-133, 137) for y in (45, 71) for z in (1, 46)]], track_r=[[(x, -y, z) for x in (-133, 137) for y in (45, 71) for z in (1, 46)]],
             turret=[[(x, y, z) for z, p in ((1, superloop(*dome(4), 12, 2.15, (-3, 0))), (24, superloop(58, 54, 12, 2.15, (-3, 0))),
             (ROOF, superloop(*dome(36), 12, 2.15, (-3, 0)))) for x, y, _ in p]], barrel=[[(x, y, z) for x in (0, 232) for y in (-5, 5) for z in (-5, 5)]],
             roof_mg=[[(x, y, z) for x in (-20, 60) for y in (-3, 3) for z in (-1, 7)]])
POINTS = dict(mg_seat=(HATCH[0] + 5, HATCH[1], 60.0), driver_hatch=(87, 22, 58), exhaust=[(-88, 74, 52)], lamps=[(126, -23.5, 60)], coax=(5 + 48 + 14, 12, 80),
    engine=(-95, 0, 58), exits=[(20, 92, 0), (20, -92, 0), (-170, 0, 0)])
