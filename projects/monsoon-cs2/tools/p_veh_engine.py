"""c123_engine: a Pratt & Whitney R-2800 Double Wasp with its Hamilton Standard propeller, torn from the C-123's nacelle and thrown nose
down on a broken jungle tree. Two rows of nine finned cylinders, push rods in front of the front row and behind the rear one, twin
distributors on the reduction gear case, ignition harness, intake pipes from the blower, exhaust collector, mount ring with bent bearers,
accessory section, and about 220 degrees of the cowling with nose ring, orange-peel panels, formers and cowl flaps.

Pose, box and the places of all big parts are the old prop's (p_wreck.c123_engine), so its fitted hulls (data/veh_hulls.json) stay true.
Everything is modelled in engine axes: x forward along the crankshaft, angle a in the y-z plane from +y over +z; the old prop drew the
engine 1.6 times too fat for its real 52.8 in, and with it the pitch of fins, bolts and pipes here. loc() and
wor() go between the two frames. The thick broken trunk below carries it: pushed over backwards, crushed where the nose ring and the
lower cylinders have sunk into it, right under the centre of mass. It stands where the hulls leave less than crouching height, so it
needs no collision of its own."""
import numpy as np
import geo
import p_veh_mat as M
import p_veh_c123 as C
import p_veh_land as D
from p_veh_huey import ladder
from p_veh_land import lath
from p_veh_lib import lerp, sstep, airfoil
from shaders import _c, mix, ao_tint
from noise import fbm, smoothstep, hash01

R0 = geo.euler(25, 38, 12); DZ = 101.343                              # the old resting pose
XF, XR = 27.0, 8.0                                                    # crank stations of the front and the rear row
A0, A1 = np.radians(25.0), np.radians(245.0)                          # what is left of the cowling
FRONT = [20 + 40 * k for k in range(9)]; REAR = [40 * k for k in range(9)]
def stump(z): z = np.asarray(z, float); return 26.5 - .37 * z.clip(0), -7.5 + .03 * z.clip(0)      # the trunk's leaning middle line: under the lower lip and the centre of mass, where no player fits


class Kit(D.Kit):
    """pipes with few sides still shade round"""
    def tube(self, *a, **k): k.setdefault('crease', 85); return super().tube(*a, **k)


def loc(P): return (np.asarray(P, float) - [0, 0, DZ]) @ R0          # world -> engine axes
def wor(P): return np.asarray(P, float) @ R0.T + [0, 0, DZ]
def pol(x, r, a): return np.stack(np.broadcast_arrays(np.asarray(x, float), r * np.cos(a), r * np.sin(a)), -1)


def arc(x, r, a0, a1, n): return pol(x, r, np.radians(np.linspace(a0, a1, n + 1)))


def spline(pts, n):
    from scipy.interpolate import CubicSpline
    p = np.asarray(pts, float); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; return CubicSpline(s, p, axis=0)(np.linspace(0, s[-1], n + 1))


# ---------------------------------------------------------------- cylinders
def _loop(m, a, b, e):
    """superellipse loop: half widths a along x, b along y"""
    t = np.linspace(0, 2 * np.pi, m + 1); c, s = np.cos(t), np.sin(t); q = np.stack([np.sign(c) * np.abs(c) ** (2 / e) * a, np.sign(s) * np.abs(s) ** (2 / e) * b], 1); q[-1] = q[0]; return q


def _stack(K, prof, m, e, mat, p, x0=0.0, z=None, ch=None, **kw):
    """fin stack: [(z, a, b)] rings of superellipses round the cylinder's axis; v of the chart runs with the height"""
    P = np.zeros((m + 1, len(prof), 3)); z0, z1 = z or (prof[0][0], prof[-1][0])
    for j, (h, a, b) in enumerate(prof): q = _loop(m, a, b, e); P[:, j, 0], P[:, j, 1], P[:, j, 2] = x0 + q[:, 0], q[:, 1], h
    T = np.stack(np.meshgrid(np.linspace(0, 1, m + 1), [np.clip((h - z0) / (z1 - z0), 0, 1) for h, _, _ in prof], indexing='ij'), -1)
    return K.grid(P, mat, p, T=T, chart=ch, wh=(2.8 * (prof[-1][1] + prof[-1][2]), (z1 - z0) * 1.25), out=('a', (x0, 0, 0), (x0, 0, 1)), crease=62, **kw)['chart']


def _saw(z0, z1, n, a, b, d, t=.30):
    """sawtooth of n fins, d deep: [(z, a, b)]"""
    o = []; h = (z1 - z0) / n
    for k in range(n): z = z0 + k * h; o += [(z, a - d, b - d), (z + h * t, a, b)]
    return o + [(z1, a - d, b - d)]


def cylinder(K, p, hero, var=0, barrel=True):
    """one cylinder of the front row: axis +z, crankshaft at z 0, front +x. hero: fins as geometry"""
    lo = dict(lod=3 if hero else 2); fine = hero or var == 2
    bar = _saw(17.9, 28.2, 4, 6.7, 6.7, 1.4) if hero and barrel else [(17.6, 6.3, 6.3), (28.4, 6.3, 6.3)]
    _stack(K, bar, 8 if hero and barrel else 7, 2.0, 'fins', p, dens=1.9, lod=2)
    A, B = 7.3, 8.3
    if hero: head = _saw(28.2, 37.6, 5, A, B, 1.6) + [(39.4, 3.4, 6.2)]
    else: head = [(28.4, 5.6, 5.8), (29.2, A - .4, B - .4), (36.6, A - .4, B - .4), (39.4, 3.4, 6.2)]
    _stack(K, head, 12 if hero else 8, 2.9, 'finh', p, dens=1.9, **lo)
    K.fan(np.array([[a, b, 39.4] for a, b in _loop(12 if hero else 8, 3.4, 6.2, 2.9)]), (0, 0, 39.4), 'fins', p, out=(0, 0, 1), lod=2)
    # rocker boxes: splayed left and right, the arm runs fore and aft; ribbed cover with its nuts painted
    ch = None
    for s in (-1, 1):
        R = geo.rot('x', -s * 26.0); t = np.array([.6, s * 5.3, 37.8])
        def tp(Q): t_ = sstep(2.4, 4.6, Q[..., 2]); return np.stack([.8 + (Q[..., 0] - .8) * (1 - .10 * t_), Q[..., 1] * (1 - .20 * t_), Q[..., 2]], -1)
        K.box((-4.2, -2.3, -2.2), (5.8, 2.3, 4.5), 'rocker', p, R=R, t=t, bev=.85 if fine else 0, skip='-z', lod=2, taper=tp)
        if fine: K.box((-4.7, -2.75, 1.3), (6.3, 2.75, 1.9), 'rockf', p, R=R, t=t, lod=0)
        # push rod tube with a gland at either end
        a = np.array([5.3, s * 5.6, 36.6]); b = np.array([7.6, s * 2.7, 17.0]); q = np.array([0, .07, .94, 1.0]) if hero else np.array([0, 1.])
        K.tube(a + (b - a) * q[:, None], [1.35, .8, .8, 1.3] if hero else .8, 'push', p, sides=4 if hero else 3, caps=False, lod=2)
    # front spark plug: boss, hexagon, elbow
    if var < 3: K.lathe([(1.25, 0), (1.0, 2.0), (0, 2.1)], 'plug', p, (6.2, 0, 33.7), (1, 0, .12), sides=5, lod=1, crease=60, out=('a', (6.2, 0, 33.7), (7.2, 0, 33.82)))
    # exhaust and intake ports at the back
    if hero: K.tube([(-6.4, -4.4, 34.6), (-9.0, -4.4, 35.2)], 2.6, 'exh', p, sides=7, caps=False, lod=1)
    # pressure baffle: bent sheet round the back of the head
    n = 7 if hero else 5; th = np.linspace(-1.75, 1.75, n); q = np.stack([-(A + .35) * np.sign(np.cos(th)) * np.abs(np.cos(th)) ** .69, (B + .35) * np.sign(np.sin(th)) * np.abs(np.sin(th)) ** .69], 1)
    zz = np.array([28.8, 37.0]); P = np.zeros((n, 2, 3)); P[:, :, 0] = q[:, :1]; P[:, :, 1] = q[:, 1:]; P[:, :, 2] = zz
    if hero: C.thin(K, P, 'baffle', p, th=.12, out=(-1, 0, 0), lod=1)


HERO_F, HERO_R = (340, 300, 260), (320, 280)                   # the open side and what hangs at eye height
HIDDEN = (80, 120, 160, 200)                                           # rear row, behind the front row and under the cowling


def _cylinders(K):
    """all 18: three variants of each kind share their texels"""
    p = [K.part(seed=20 + k) for k in range(4)]; far = K.mark()
    for row, x, hero in ((FRONT, XF, HERO_F), (REAR, XR, HERO_R)):
        flip = np.diag([1., 1, 1]) if row is FRONT else np.diag([-1., 1, 1])
        for h in (True, False):
            S = [a for a in row if (a in hero) == h]
            for v in (0, 1, 2, 3):                                          # hero: two variants; plain: by the torn edge, under the cowling, hidden
                sel = (S[v::2] if v < 2 else []) if h else [a for a in S if (2 if a in (0, 20) else 3 if row is REAR and a in HIDDEN else 0) == v]
                if not sel: continue
                m = K.mark(); cylinder(K, p[v % 2 if h else 2 + v // 3], h, v, row is FRONT); K.inst(m, [(geo.rot('x', a - 90) @ flip, (x, 0, 0)) for a in sel])
    # the last level: one ribbed drum in the place of the rows and a cone up to the hub, on a cylinder head's texels
    ch = next(i['chart'] for i in K.items[far:] if K.charts[i['chart']]['mat'] == 'finh'); K.lathe([(17, .5), (35.5, 2), (35.5, 33), (15.5, 34.5), (8.5, 53), (5.5, 63)], 'finh', p[0], sides=9, minlod=3, chart=ch, hard_i=range(10), out=('a', (0, 0, 0), (1, 0, 0)))


# ---------------------------------------------------------------- crankcase, nose, propeller
def _core(K):
    p = K.part(seed=30, rings=[(1.2, 18, .55)]); O = dict(out=('a', (0, 0, 0), (1, 0, 0)))
    K.lathe([(17.2, -2), (17.2, 17.0), (17.2, 34.6)], 'crank', p, sides=18, lod=2, **O)
    # front main case, then the reduction gear case with ribs, thrust bearing cover, propeller shaft
    n = K.part(seed=31); K.lathe([(17.4, 34.0), (19.0, 34.6), (19.0, 36.2), (17.2, 36.6), (16.6, 39.4), (14.6, 42.8)], 'case', n, sides=18, lod=3, crease=34, **O)
    g = K.part(seed=32); K.lathe([(14.6, 42.6), (15.6, 42.8), (15.6, 44.0), (14.0, 44.3), (12.6, 47.6), (10.6, 51.4), (9.6, 53.2)], 'case', g, sides=18, lod=3, crease=34, **O)
    K.lathe([(9.6, 53.0), (10.4, 53.1), (10.4, 54.4), (8.4, 54.6), (7.2, 56.2), (5.0, 56.4)], 'case', K.part(seed=33), sides=16, lod=2, crease=34, **O)
    m = K.mark(); K.box((-.5, -.35, -1.2), (6.6, .35, 1.1), 'caser', g, R=geo.rot('y', 24.0), t=(44.2, 0, 13.2), skip='-z-x', lod=0); K.inst(m, [(geo.rot('x', a), (0, 0, 0)) for a in range(20, 380, 40)])
    # twin distributors on the shoulders of the case, magneto drive cover between them, governor, scavenge pump and sump below
    d = K.part(seed=34)
    for a in (52, 128):
        c = pol(37.0, 18.6, np.radians(a)); lath(K, [(3.0, -1.5), (4.9, .2), (4.9, 6.4), (5.4, 6.5), (5.4, 7.4), (4.3, 7.8), (3.4, 9.3), (0, 9.6)], 'dist', d, c, (1, 0, 0), 11, lod=2, crease=36)
        K.tube([pol(38.5, 14.0, np.radians(a)), pol(38.5, 18.0, np.radians(a))], 3.2, 'case', d, sides=8, caps=False, lod=1)
        s = 1 if a < 90 else -1; e = np.radians(a + s * -14)
        K.tube(spline([pol(40.5, 22.6, np.radians(a - s * 8)), pol(39.5, 24.0, e), pol(37.6, 21.8, np.radians(a - s * 26)), pol(37.2, 19.8, np.radians(a - s * 33))], 4), 1.35, 'braid', d, sides=5, caps=False, lod=1)
    K.box((-3.4, -3.3, -1), (4.4, 3.3, 4.6), 'case', d, t=(41, 0, 15.6), bev=.9, lod=2, skip='-z'); K.box((-1.6, -2.4, 4.4), (3.2, 2.4, 6.2), 'rockf', d, t=(41, 0, 15.6), bev=.5, lod=1, skip='-z')
    lath(K, [(2.6, -1), (2.6, 3.4), (3.2, 3.5), (3.2, 5), (1.8, 5.2), (1.5, 7.4), (0, 7.6)], 'steel', d, pol(47.0, 12.0, np.radians(90)), (.55, 0, .83), 8, lod=1)
    K.box((-4.0, -4.6, -3.4), (4.6, 4.6, 5.4), 'case', d, R=geo.rot('x', 180), t=(39.6, 0, -15.2), bev=1.1, lod=2, skip='-z'); lath(K, [(1.5, 0), (1.5, 1.4), (0, 1.5)], 'nut', d, (39.6, 0, -20.4), (0, 0, -1), 6, lod=0)
    K.tube(spline([(41, -4.4, -17.5), (42.5, -9, -17.6), (40, -14.5, -15), (36, -19, -13.4), (33, -22, -13)], 5), .85, 'pipe', d, sides=5, lod=1)
    # ignition harness: ring of braided conduit, a lead to every front plug, more between the cylinders to the rear ones
    h = K.part(seed=35); K.tube(arc(37.4, 20.6, 0, 360, 18), 1.05, 'braid', h, sides=4, caps=False, lod=2); kn = K.mark(); K.box((-1.4, -1.5, -1.0), (1.4, 1.5, 1.4), 'braidn', h, t=(37.4, 0, 20.9), skip='-z', lod=0); K.inst(kn, [(geo.rot('x', a - 90), (0, 0, 0)) for a in FRONT])
    m = K.mark(); K.tube([(37.4, .9, 21.2), (38.7, .6, 26.5), (37.6, 0, 32.4), (34.8, 0, 34.0)], .52, 'braid', h, sides=4, caps=False, lod=1); K.inst(m, [(geo.rot('x', a - 90), (0, 0, 0)) for a in FRONT if a not in (300,)])
    m = K.mark(); K.tube([(37.0, 7.0, 19.8), (34.0, 9.9, 23.5), (24.0, 10.4, 28.2), (13.5, 11.0, 31.0)], .5, 'braid', h, sides=3, caps=False, lod=0); K.inst(m, [(geo.rot('x', a - 90), (0, 0, 0)) for a in (20, 340, 300, 260)])
    f = pol(37.4, 21.2, np.radians(300)); K.tube(spline([f, f + [2, 2.0, -3], wor0(f, 9), wor0(f, 15, 2)], 6), .52, 'braid', h, sides=5, lod=0)


def wor0(p, down, side=0.0):
    """a point `down` units below engine point p in the world (for things that hang)"""
    return loc(wor(p) + [side, 0, -down])


# spans of the blades: distance from the shaft, chord, thickness share, share of round shank, pitch
SPAN = np.array([[7.0, 7.4, 1.0, 1, 38], [12, 7.4, 1.0, 1, 38], [17, 7.8, .92, .9, 37], [23, 9.6, .55, .45, 35], [30, 12.0, .30, .1, 32], [40, 13.6, .19, 0, 27.5], [60, 14.0, .115, 0, 20], [70, 13.2, .095, 0, 16.5], [80, 11.7, .085, 0, 13.2], [88, 10.2, .08, 0, 11.4], [93, 8.6, .08, 0, 10], [97.2, 6.2, .08, 0, 9], [100, 3.0, .08, 0, 8]])


def _blade(K, k, a, bend, seed):
    """blade at angle a (engine axes): bend(t) -> (forward, sideways, twist in degrees) for t = (z - 8) / 92"""
    p = K.part(seed=seed, blade=1.0); af = airfoil(5, 1.0); n = len(af); th = np.linspace(0, 2 * np.pi, n); P = np.zeros((n, len(SPAN), 3))
    for j, (z, ch, tk, rd, pt) in enumerate(SPAN):
        q = np.stack([(af[:, 0] - .38) * ch, af[:, 1] * ch * tk + .35 * tk * ch * (af[:, 0] * (1 - af[:, 0])) * .8], 1); c = np.stack([np.cos(th), np.sin(th)], 1) * 3.5; q = lerp(q, c, rd)
        t = np.clip((z - 8) / 92, 0, 1); fx, sy, tw = bend(t); e = np.radians(pt + tw)
        P[:, j, 0] = fx + q[:, 1] * np.cos(e) - q[:, 0] * np.sin(e); P[:, j, 1] = sy + q[:, 0] * np.cos(e) + q[:, 1] * np.sin(e); P[:, j, 2] = z      # nose of the profile at -y: right-hand propeller, leading edge ahead
    P[-1] = P[0]; R = geo.rot('x', a - 90); it = K.grid(P @ R.T + [70, 0, 0], 'blade', p, out=('a', (70, 0, 0), pol(70, 1.0, np.radians(a))), crease=60, wh=(29, 95), hard_i=(5,)); C._face(it, _outN(it['P']))
    tip = it['P'][:, -1]; K.fan(tip, tip.mean(0), 'blade', p, out=it['P'][:, -1].mean(0) - it['P'][:, -2].mean(0), chart=None, lod=3)
    return it


def _outN(P): c = P[:-1].mean(0); return P - c[None]


def _prop(K):
    S = lambda t, a, b: np.clip((t - a) / (b - a), 0, 1)
    # 0: bent back in an S by the ground, tip curled forward again; 1: dug into the earth; 2: bent forward past two thirds
    _blade(K, 0, 105, lambda t: (-41.3 * S(t, .35, 1) ** 2 + 5.5 * np.sin(np.pi * S(t, .12, .62)) - 1.2 * np.sin(np.pi * S(t, .66, 1.0)) + 3.0 * S(t, .72, .9), 1.2 * np.sin(np.pi * t), -9 * S(t, .5, 1)), 41)
    _blade(K, 1, 225, lambda t: (-3.5 * np.sin(np.pi * S(t, .35, 1)) , 0.0, 14 * S(t, .6, 1) ** 2), 42)
    _blade(K, 2, 345, lambda t: (16 * S(t, .6, 1) ** 2 - 2.6 * np.sin(np.pi * S(t, .3, .85)), 0.0, 10 * S(t, .7, 1)), 43)
    h = K.part(seed=44); O = dict(out=('a', (0, 0, 0), (1, 0, 0)))
    K.lathe([(6.2, 56.0), (6.2, 58.6), (9.0, 59.0), (9.0, 60.2), (7.4, 60.4), (7.4, 63.0)], 'steel', h, sides=12, lod=2, crease=34, **O)
    # the barrel: two halves with flanges and bolts between the blade sockets, a collar round every shank
    K.lathe([(6.0, 62.4), (8.6, 63.4), (9.6, 65.5), (9.6, 69.6), (10.5, 69.7), (10.5, 70.3), (9.6, 70.4), (9.6, 74.5), (8.6, 76.4), (6.0, 77.0)], 'hub', h, sides=20, hard_i=range(0, 21, 4), lod=3, crease=34, **O)
    m = K.mark(); K.lathe([(6.4, 5.5), (6.4, 10.2), (5.6, 10.6), (5.6, 13.2), (3.4, 14.2)], 'hub', h, (0, 0, 0), (0, 0, 1), sides=14, lod=3, crease=36, out=('a', (0, 0, 0), (0, 0, 1)))
    [K.box((-1.7, -1.7, 8.8), (1.7, 1.7, 11.9), 'hub', h, R=geo.rot('x', q), lod=1, skip='-z') for q in (-40, 40)]            # barrel lugs
    K.inst(m, [(geo.rot('x', a - 90), (70, 0, 0)) for a in (105, 225, 345)])
    m = K.mark(); [K.lathe([(1.0, 1.6), (1.0, 2.6), (0, 2.9)], 'nut', h, (0, 0, 10.4), (1, 0, 0), sides=6, lod=1, out=('a', (0, 0, 10.4), (1, 0, 10.4)), crease=35) for _ in (0,)]; K.inst(m, [(geo.rot('x', a + b), (70, 0, 0)) for a in (15, 135, 255) for b in (-40, 40)])
    # Hydromatic dome with its nut ring and the cap in front; brush block of the de-icing slip ring behind the barrel
    d = K.part(seed=45); K.lathe([(6.4, 76.6), (8.9, 76.9), (8.9, 78.8), (8.1, 79.0), (8.1, 85.2), (7.6, 87.2), (6.4, 88.8), (4.6, 89.8), (2.3, 90.3), (2.1, 91.1), (0, 91.1)], 'dome', d, sides=24, hard_i=range(0, 25, 3), lod=3, crease=30, **O)
    K.box((56.6, -2.2, 8.6), (60.8, 2.2, 11.6), 'dist', h, R=geo.rot('x', 40), bev=.4, lod=0)
    K.tube(spline([geo.rot('x', 40) @ (57, 0, 10.6), pol(54, 13.0, np.radians(125)), pol(48, 15.5, np.radians(118)), pol(44, 16.6, np.radians(112))], 5), .45, 'wire', h, sides=5, lod=0)


# ---------------------------------------------------------------- back end: blower, intake, exhaust, mount, accessories
def _rear(K):
    p = K.part(seed=50); O = dict(out=('a', (0, 0, 0), (1, 0, 0)))
    K.lathe([(18.4, -1.4), (23.0, -3.8), (23.0, -7.6), (20.4, -9.0), (20.4, -10.6), (15.6, -14.6), (15.6, -16.6), (13.6, -17.0), (12.8, -26.0), (10.4, -30.6), (0, -31.6)][::-1], 'case', p, sides=18, lod=3, crease=34, **O)
    # intake pipes: 18 from the blower's rim, straight into the rear row and between it to the front row
    i = K.part(seed=51)
    m = K.mark(); K.tube(spline([(-5.6, 0, 22.4), (-6.2, .5, 26.0), (-3.2, 1.6, 29.0), (2.0, 2.8, 30.2), (10.5, 4.0, 30.6), (20.4, 4.0, 31.2)], 4), 1.95, 'intake', i, sides=5, caps=False, lod=2); K.inst(m, [(geo.rot('x', a - 90), (0, 0, 0)) for a in FRONT])
    m = K.mark(); K.tube(spline([(-5.6, 0, 22.4), (-6.6, 1.0, 26.2), (-5.4, 2.6, 29.6), (-1.0, 4.0, 31.2), (1.4, 4.0, 31.4)], 3), 1.95, 'intake', i, sides=5, caps=False, lod=2); K.tube([(-5.6, 0, 21.6), (-5.9, .2, 24.0)], 2.75, 'gland', i, sides=7, caps=False, lod=1); K.inst(m, [(geo.rot('x', a - 90), (0, 0, 0)) for a in REAR])
    # exhaust collector: segments with slip joints; a stub from every cylinder; torn open low on the right, the outlet stub gone
    e = K.part(seed=52); segs = [(-52, -14), (-14, 26), (26, 66), (66, 106), (106, 146), (146, 186), (186, 226), (226, 268)]
    for k, (a, b) in enumerate(segs):
        n = 3; q = arc(-4.0, 33.4, a, b, n); r = np.full(n + 1, 3.1)
        if k == len(segs) - 1: q[-1] += [-3, 0, -2]; q[-2] += [-1, 0, 0]; r[-1] = 3.5
        if k == 0: q[0] += [-5, 1, -1.5]; q[1] += [-1.5, 0, 0]
        K.tube(q, r, 'exh', e, sides=7, caps=False, lod=3)
        if k: K.tube(arc(-4.0, 33.4, a - 2.6, a + 2.6, 1), 3.65, 'exhj', e, sides=7, caps=False, lod=1, crease=70)
    for x, a, s in ((-9.0, segs[0][0], -1), (-7.0, segs[-1][1], 1)):    # the open ends show their dark inside
        c = pol(x, 33.4, np.radians(a)); d = np.array([0, -np.sin(np.radians(a)), np.cos(np.radians(a))]) * s; end = [i['P'] for i in K.items if i['part'] == e and 'P' in i and np.linalg.norm(i['P'][:, 0 if s < 0 else -1].mean(0) - c) < 6][0][:, 0 if s < 0 else -1]; o = end[:-1].mean(0); K.fan(o + (end - o) * .96 - d * .5, o - d * 2.5, 'dark', e, out=d, lod=1)
    m = K.mark(); K.tube(spline([(20.8, -4.4, 35.0), (12, -4.0, 35.6), (4, -2.0, 35.6), (-1.6, 0, 34.2)], 3), 2.05, 'exh', e, sides=5, caps=False, lod=2); K.inst(m, [(geo.rot('x', a - 90), (0, 0, 0)) for a in FRONT])
    m = K.mark(); K.tube([(-.6, -4.4, 35.2), (-3.0, -3.4, 35.0)], 2.2, 'exh', e, sides=6, caps=False, lod=1); K.inst(m, [(geo.rot('x', a - 90), (0, 0, 0)) for a in REAR if a != 280])
    # mount ring with seven rubber-bushed brackets on the blower case, and what is left of the bearers
    r = K.part(seed=53); K.tube(arc(-12.5, 26.2, 0, 360, 18), 1.5, 'mount', r, sides=6, caps=False, lod=3)
    m = K.mark(); K.box((-2.4, -1.5, 19.6), (.6, 1.5, 25.2), 'mount', r, t=(-10.6, 0, 0), lod=1, skip='-z'); K.tube([(-12.5, -2.9, 26.2), (-12.5, 2.9, 26.2)], 2.1, 'steel', r, sides=6, lod=1, crease=50); K.inst(m, [(geo.rot('x', a), (0, 0, 0)) for a in np.arange(7) * 360 / 7 + 12])
    for k in range(6):
        a = k * np.pi / 3 + .3; b = pol(-13.0, 26.2, a); f = pol(-40 - 6 * (k % 2), 10.0, a + .6); g = [.30, .12, -.22, .34, .18, -.10][k]; L_ = [1, .74, 1, .975, .62, .955][k]
        mid = lerp(b, f, .55) + pol(0, 22 * g, a + .3); end = lerp(b, f, L_); q = spline([b, lerp(b, mid, .55), mid if L_ > .9 else lerp(b, end, .6) + pol(0, 14 * g, a), end], 5); rr = np.full(6, 1.55); rr[-2:] = [1.35, 1.9]
        K.tube(q, rr, 'mount', r, sides=6, caps=False, lod=3)
        d = q[-1] - q[-2]; d /= np.linalg.norm(d); J = _loop(6, 1.9, 1.9, 2.0); u = np.cross(d, [0, 0, 1.]); u /= np.linalg.norm(u); w = np.cross(d, u); jag = np.array([.4, 2.6, .9, 1.9, .2, 2.9, .4])
        ring = q[-1] + J[:, :1] * u + J[:, 1:] * w; o2 = ring + d * jag[:, None] + (ring - q[-1]) * .22; it = K.grid(np.stack([ring, o2], 1), 'torn', r, out=('a', q[-1], q[-1] + d), lod=1); K.grid(np.stack([q[-1] + (ring - q[-1]) * .85 - d * 1.5, o2 - (ring - q[-1]) * .04], 1), 'dark', r, out=('a', q[-1], q[-1] + d), lod=1)['flip'] ^= True
        K.fan(q[-1] + (ring - q[-1]) * .86 - d * 1.4, q[-1] - d * 1.4, 'dark', r, out=d, lod=1)
        K.tube([q[0] - (q[1] - q[0]) * .05, q[0] + (q[1] - q[0]) * .32], 2.1, 'mount', r, sides=6, caps=False, lod=1, crease=50)
    # accessories on the rear case
    s = K.part(seed=54)
    lath(K, [(4.6, -1), (4.6, 5.0), (5.2, 5.1), (5.2, 6.0), (4.4, 6.2), (4.2, 12.5), (3.2, 13.8), (0, 14)], 'acc', s, (-25.5, 0, -6.2), (-1, 0, 0), 10, lod=2, crease=34)                     # starter
    lath(K, [(3.0, -2), (3.0, 2.0), (4.9, 2.4), (4.9, 11.5), (3.6, 12.3), (3.6, 13.4), (0, 13.6)], 'acc', s, (-24.0, 8.6, 4.4), (-1, 0, 0), 10, lod=2, crease=34)                            # generator
    lath(K, [(2.6, -2), (2.6, 3.4), (3.4, 3.6), (3.4, 5.0), (2.2, 5.2), (2.2, 8.0), (0, 8.2)], 'acc', s, (-26.0, -8.0, 3.6), (-1, 0, 0), 8, lod=1, crease=34)                            # hydraulic pump
    K.box((-5, -4.6, 0), (5, 4.6, 6.0), 'acc', s, t=(-22.4, 0, -19.4), bev=.8, lod=1); lath(K, [(2.2, 0), (2.2, 5.4), (1.2, 5.9), (0, 6)], 'steel', s, (-24, -7.2, -13.5), (-.5, -.6, -.62), 8, lod=1)          # oil strainer, sump
    # carburettor on its elbow above the blower: throttle body, flange, fuel regulator at the side
    K.box((-6.0, -6.4, 0), (4.6, 6.4, 3.4), 'case', s, t=(-19.6, 0, 11.5), lod=1, bev=.7, skip='-z'); K.box((-5.4, -6.8, 3.4), (4.0, 6.8, 9.6), 'alu', s, t=(-19.6, 0, 11.5), bev=.6, lod=2); K.box((-6.2, -7.6, 9.6), (4.8, 7.6, 10.6), 'alu', s, t=(-19.6, 0, 11.5), lod=1)
    K.box((-4.6, -6.0, 10.62), (3.2, 6.0, 10.7), 'dark', s, t=(-19.6, 0, 11.5), lod=0, skip='-z-x+x-y+y'); lath(K, [(3.0, 0), (3.6, .2), (3.6, 2.4), (2.2, 2.8), (0, 2.9)], 'acc', s, (-20.4, -6.6, 17.8), (0, -1, 0), 10, lod=1)
    # torn hoses and lines, cables
    H = [([(-27, -9.5, 0), (-33, -13, -2)], .95, 'hose', 9), ([(-20, -13.0, -8), (-26, -18.5, -11)], 1.25, 'hose', 13), ([(-23, 13.2, -4), (-30, 18, -5)], 1.1, 'hose', 10), ([(-29, 4, 9.5), (-36, 6, 15)], .7, 'pipe', 5)]
    for q, rad, mt, dn in H: b = np.array(q[-1], float); K.tube(spline([*q, wor0(b + [-2, 0, 0], dn * .5, -1.5), wor0(b + [-2, 0, 0], dn, 1.0)], 5), rad, mt, s, sides=5, lod=1); a = np.array(q[0], float); d = np.array(q[1]) - a; K.tube([a - d * .15, a + d * .28], rad * 1.45, 'gland', s, sides=6, caps=False, lod=0)
    for k, (q, dn) in enumerate((((-36.5, 8.6, 4.4), 16), ((-34, 6.5, 3.0), 11), ((-38.5, -1, -8), 19), ((-14, -24, 8), 14))): b = np.array(q, float); K.tube(spline([b, b + [-2.5, .5 * k - 1, 1.0], wor0(b + [-3, 0, 0], dn * .55, -2.0), wor0(b + [-2, 0, 0], dn, 1.5 - k)], 5), .34, 'wire' if k % 2 else 'wirer', s, sides=3, caps=False, lod=0)
    # diaphragm between engine and accessory bay: a torn sheet on the mount ring's upper half
    f = K.part(seed=55); a = np.radians(np.linspace(8, 196, 15)); rj = np.random.RandomState(5); ro = 32.2 + rj.uniform(-3.2, 1.2, 15); ro[[0, -1]] = 29.0; bx = -13.8 - 3.5 * rj.uniform(0, 1, 15) ** 2; P = np.stack([pol(-13.4, 24.6, a), pol(-13.6, 28.6, a), pol(bx, ro, a)], 1)
    C.thin(K, P, 'steelsh', f, th=.2, out=(-1, 0, 0), lod=2)


# ---------------------------------------------------------------- cowling
_px = np.array([-12, -2, 14, 34, 46, 52, 57, 61, 64.2, 66.0]); _pr = np.array([45.4, 46.0, 46.5, 46.3, 45.2, 44.0, 42.4, 40.5, 38.4, 36.6])


def crad(x): return np.interp(x, _px, _pr) if np.ndim(x) == 0 else np.interp(x, _px, _pr)
def cs(a, x, off=0.0): return pol(np.asarray(x, float), crad(np.asarray(x, float)) + off, np.asarray(a, float))


def dent(V):
    """the blow that crushed the lower corner against the stump and rippled the panels"""
    V = np.asarray(V, float).copy(); a = np.arctan2(V[:, 2], V[:, 1]) % (2 * np.pi); r = np.hypot(V[:, 1], V[:, 2]); x = V[:, 0]; k = sstep(34, 40, r); w = sstep(np.radians(198), np.radians(243), a) * (a < 5) * sstep(18, 62, x)
    d = -2.4 * w - 1.1 * np.sin(x * .33 + 5 * a) * sstep(np.radians(170), np.radians(235), a) * (a < 5) - .9 * fbm(x * .035, a * 1.6, 1.0, 2, seed=133) - 1.8 * np.exp(-((x - 33) / 9) ** 2 - ((a - 1.35) / .16) ** 2) - 1.5 * np.exp(-((x - 17) / 7) ** 2 - ((a - 2.5) / .13) ** 2)
    V[:, 1:] *= (1 + k * d / np.maximum(r, 1))[:, None]; V[:, 0] += k * 1.6 * fbm(V[:, 1] * .06, V[:, 2] * .06, .5, 2, seed=133) * sstep(6, 30, x); return V


def _cowl(K):
    LX = [12.4, 20.0, 27.0, 34.0, 41.0, 48.0]; mk = K.mark(); W0, W1 = 3.0, 52.0; TH0, TH1 = A0 + .17, A1 - .20; X0 = np.array([W0, 9, 17, 27, 37, 45, W1]); a = np.linspace(TH0, TH1, 19); L_ = 46.0
    seams = [np.radians(q) * L_ - A0 * L_ + 4 for q in (68, 135, 202)]
    ln = [dict(ax='v', at=seams, al='u', st='gap', w=.28, sp=2.4, off=(1.3, -1.3), both=False), dict(ax='u', at=[1.4, 24.0, 47.4], al='v', st='rivet', sp=2.2), dict(ax='v', at=[s + 23 for s in seams[:2]] + [seams[0] - 16], al='u', st='rivet', sp=2.6, cell=False)]
    o = K.part(seed=60, lines=ln, cowl=1.0); i = K.part(seed=61); wh = (W1 - W0, (A1 - A0) * L_ + 8); uvf = lambda l, x: np.stack([(np.asarray(x) - W0) / (W1 - W0), (np.asarray(l) - A0 * L_ + 4) / wh[1]], -1)
    g = lambda off: np.stack([cs(np.full(len(a), 0) + a, np.full(len(a), x), off) for x in X0], 0); X, A = np.meshgrid(X0, a, indexing='ij'); T = uvf(A * L_, X); so, si = K.sg(), K.sg()
    om = K.grid(g(0.), 'camo', o, T=T, wh=wh, out=('a', (0, 0, 0), (1, 0, 0)), sg=so); im = K.grid(g(-.55), 'zinc', i, T=T, wh=wh, out=('a', (0, 0, 0), (1, 0, 0)), sg=si); im['flip'] ^= True
    ch = (om['chart'], im['chart'])
    def surf(l, x, off): return cs(np.asarray(l) / L_, x, off)
    # both torn ends: sheets split along the rivet rows, bent out (above) and in (below)
    C.torn(K, surf, [(W0, 13, TH0 * L_, A0 * L_ - 1.0, 28), (13, 27, TH0 * L_, A0 * L_ + 2.4, -22), (27, 41, TH0 * L_, A0 * L_ - 2.0, 46), (41, W1, TH0 * L_, A0 * L_ + 1.0, 14)], (0, np.sin(A0), -np.cos(A0)), (None, None), (o, i), (so, si), ch, uvf, 7, th=.45, pitch=5.4, curl=5.0, lod=3)
    C.torn(K, surf, [(W0, 15, TH1 * L_, A1 * L_ - 2.5, 60), (15, 29, TH1 * L_, A1 * L_ + 2.0, 24), (29, 40, TH1 * L_, A1 * L_ - 3.5, -30), (40, W1, TH1 * L_, A1 * L_ + .8, -18)], (0, -np.sin(A1), np.cos(A1)), (None, None), (o, i), (so, si), ch, uvf, 8, th=.45, pitch=5.4, curl=6.0, lod=3)
    for it in K.items[mk + 2:]:                                          # torn() turns by the wrong tangent on this side of the circle: set the faces by the axis
        pass
    # nose ring: outer skin, rolled lip, inner wall back to the front former
    r = K.part(seed=62, lines=[dict(ax='u', at=[1.3], al='v', st='rivet', sp=2.0), dict(ax='v', at=[seams[0] - 4, seams[2] - 6], al='u', st='lap', sp=1.8)], cowl=1.0); n = 20; b = np.linspace(A0 + .03, A1 - .015, n + 1); pf = np.array([[51.6, 44.35], [56, 43.0], [60, 41.2], [63.4, 39.0], [65.5, 37.0], [66.2, 35.6], [65.7, 34.5], [64, 34.0]])
    P = np.stack([pol(x, q, b) for x, q in pf], 0); jag = np.random.RandomState(3).uniform(-.035, .03, len(pf)); P[:, 0] = np.stack([pol(x, q, b[0] + d) for (x, q), d in zip(pf, jag)]); P[:, -1] = np.stack([pol(x, q, b[-1] + d) for (x, q), d in zip(pf, jag[::-1])]); w = K.grid(P, 'camo', r, crease=60); C._face(w, np.stack([pol(z, q, b) for z, q in np.c_[np.gradient(pf[:, 1]) * -1, np.gradient(pf[:, 0])]], 0))
    ri = K.part(seed=63); q = np.array([[64, 34.0], [61, 35.6], [57, 38.0], [52.6, 40.6], [51.4, 43.6]]); P = np.stack([pol(x, y, b) for x, y in q], 0); w = K.grid(P, 'zinc', ri, crease=60); C._face(w, np.stack([pol(z, -abs(y), b) for z, y in [(-.6, .8)] * 5], 0))
    for e, bb, s in ((0, b[0], -1), (1, b[-1], 1)):                    # section of the ring where it broke
        pa = np.array([[51.6, 44.3], [57, 42.6], [62, 40.0], [65.5, 37.0]]); pb = np.array([[52.6, 40.6], [57, 38.0], [61, 35.6], [64, 34.2]]); K.grid(np.stack([pol(pa[:, 0], pa[:, 1], bb - s * .05), pol(pb[:, 0], pb[:, 1], bb - s * .05)], 1), 'dark', ri, out=pol(0, 1, bb + s * np.pi / 2), lod=1)
    # inside: three formers and stringers
    f = K.part(seed=64)
    for x, dp in ((4.6, 2.6), (27, 2.2), (50.4, 3.0)):
        q = np.linspace(A0 + .10, A1 - .12, 13); pt = cs(q, np.full(13, x), -.5); K.strap(pt, .5, dp, 'zframe' if dp > 2.5 else 'zflange', f, up=pol(0, -1.0, q), sides='lr', lod=2, ends=False); K.strap(cs(q, np.full(13, x + .9), -.5 - dp), 2.3, .35, 'zflange', f, up=pol(0, -1.0, q), lod=1, ends=False)
    sh = {}
    for q in np.radians([42, 57, 82, 104, 152, 184, 218]): xs = np.array([5, 16, 27, 38, 50.]); K.strap(cs(np.full(5, q), xs, -.5), 1.3, 1.0, 'zflange', f, up=pol(0, -1.0, q), lod=1, ends=False, sides='tlr', share=sh)
    # joints of the orange-peel panels: hinge line and toggle latches outside
    m = K.mark(); K.box((-1.6, -1.1, -.05), (1.6, 1.1, .42), 'latch', o, lod=0, skip='-z'); K.inst(m, [(geo.rot('x', d - 90), cs(np.radians(d), x)) for d in (68.0, 135.0, 202.0) for x in (13, 31, 44)])
    # cowl flaps, hinged on the rear former: some gone, some bent
    fl = K.part(seed=65, lines=[dict(ax='u', at=[.9], al='v', st='rivet', sp=1.9)], cowl=1.0); chs = [None, None]; rn = np.random.RandomState(11)
    for k, d in enumerate(np.arange(38, 236, 22.4)):
        if k in (3, 7): continue
        op = [16, 24, 40, 0, 18, 3, -9, 0, 12][k]; tw = [0, 3, -12, 0, 2, -3, 6, 0, 6][k]; q = np.radians(np.linspace(-10.4, 10.4, 5)); l = np.array([0, 7.2, 14.4]); P = np.zeros((3, 5, 3)); e = np.radians(op) + np.radians(tw) * np.linspace(-1, 1, 5)
        for j in range(3): be = e * (1 + (.35 * (j == 2) if op > 30 else 0)); P[j] = pol(3.6 - l[j] * np.cos(be), 45.25 + l[j] * np.sin(be), q + np.radians(d))
        a_ = K.grid(P, 'camo', fl, out=pol(0, 1, np.radians(d)), chart=chs[0]); b_ = K.grid(P - pol(0, .5, q + np.radians(d))[None], 'zinc', i, T=a_['T'], chart=chs[1], wh=(13.5, 17), out=pol(0, -1, np.radians(d))); chs = [a_['chart'], b_['chart']] if k % 2 == 0 else [None, None]
        E_ = lambda G: np.concatenate([G[:, 0], G[-1, 1:-1], G[::-1, -1]]); K.grid(np.stack([E_(P), E_(P - pol(0, .5, q + np.radians(d))[None])], 1), 'torn', fl, out=('c', P.reshape(-1, 3).mean(0)), lod=1, crease=30)
        c = np.radians(d); K.tube([pol(5.0, 42.0, c), pol(2.6 - 6 * np.cos(np.radians(op)), 44.9 + 6 * np.sin(np.radians(op)), c)], .6, 'steel', fl, sides=5, caps=False, lod=0)
    K.deform(dent, mk)


def _belly(K, g=1.5):
    """how low the engine hangs over each point of the ground: a function of x, y"""
    from scipy.ndimage import minimum_filter
    m = K.mesh(0, TOL0, 0.); A = m.V[m.F]; ar = np.linalg.norm(np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]), axis=1) / 2; k = np.ceil(ar * 3).astype(int); f = np.repeat(np.arange(len(k)), k); r = np.random.RandomState(0); u, v = r.rand(2, len(f)); w = u + v > 1; u[w], v[w] = 1 - u[w], 1 - v[w]
    P = A[f, 0] + (A[f, 1] - A[f, 0]) * u[:, None] + (A[f, 2] - A[f, 0]) * v[:, None]; Z = np.full((80, 80), 200.); i, j = ((P[:, 0] + 40) / g).astype(int), ((P[:, 1] + 60) / g).astype(int); s = (i >= 0) & (i < 80) & (j >= 0) & (j < 80); s &= ~np.isin(f, np.nonzero(np.isin(m.FC, [q for q, c in enumerate(m.charts) if c['mat'] in ('blade', 'hose', 'wire', 'wirer')]))[0]); np.minimum.at(Z, (i[s], j[s]), P[s, 2]); Z = minimum_filter(Z, 3)
    return lambda x, y: Z[((np.asarray(x) + 40) / g).astype(int).clip(0, 79), ((np.asarray(y) + 60) / g).astype(int).clip(0, 79)]


# ---------------------------------------------------------------- ground: stump, torn-up earth, litter, creeper (world axes)
def _ground(K):
    s = K.part(seed=70); r = np.random.RandomState(9); n = 26; t = np.linspace(0, 2 * np.pi, n + 1); ct, st = np.cos(t), np.sin(t); H = _belly(K); s_ = np.array([0, .10, .22, .42, .66, .87, 1.0])
    fl = .55 * np.maximum(np.sin(2.5 * t + .5), 0) ** 2 + .30 * np.maximum(np.cos(3.5 * t + 1.2), 0) ** 3; fl[-1] = fl[0]                  # buttress roots
    def ring(z, k=1.): cx, cy = stump(z); f = 1 + fl * np.exp(-np.maximum(z, 0) / 8.) + .05 * np.sin(5 * t) + .03 * np.sin(9 * t + z * .1); return np.stack([cx + 13.6 * k * f * ct, cy + 13.0 * k * f * st, z + 0 * t], 1)
    nat = 47.5 + r.uniform(-3, 3, n + 1) - 11 * (r.rand(n + 1) < .16); nat[-1] = nat[0]; top = nat.copy()                                  # as it broke, and pressed down under what lies on it
    for _ in range(5): q = ring(top); top = np.minimum(nat, .5 * top + .5 * np.minimum(nat, H(q[:, 0], q[:, 1]) + 2.2)).clip(26)
    top[-1] = top[0]; hit = sstep(2, 9, 49 - top); P = np.stack([ring(-3 + (top + 3) * v, 1 + .10 * hit * sstep(.6, 1, v)) for v in s_], 1); P[-1] = P[0]; bk = K.grid(P, 'bark', s, crease=60); C._face(bk, np.stack([ct, st, 0 * t], 1)[:, None] * np.ones((1, len(s_), 1)))
    I = [P[:, -1]]
    for k, dz in ((.86, -1.2), (.55, -2.5), (.26, -1.0)): q = ring(top, k * (1 + .1 * hit)); z = np.minimum(top.mean() * .5 + top * .5 + dz + r.uniform(-2.2, 2.2, n + 1), H(q[:, 0], q[:, 1]) + 2.4); q[:, 2] = z; q[-1] = q[0]; I.append(q)
    I = np.stack(I, 1); w = K.grid(I, 'split', s, crease=24); C._face(w, np.stack([0 * ct, 0 * ct, 1 + 0 * t], 1)[:, None] * np.ones((1, 4, 1))); c = I[:-1, -1].mean(0); K.fan(I[:, -1], c, 'split', s, out=(0, 0, 1), lod=2)
    for k in range(22):                                                # the fibres round the break: upright where it snapped, splayed outward where the engine crushed it
        i = int(r.randint(0, n)); o = P[i, -1] * [1, 1, 1] - [.9 * ct[i], .9 * st[i], 2.5]; h = r.uniform(6, 13) * (1 - .5 * hit[i]); e = np.array([ct[i], st[i], 0]); d = e * lerp(.22, .62, hit[i]) + [0, 0, lerp(1., .55, hit[i])] + r.normal(0, .12, 3); d /= np.linalg.norm(d); w = np.array([-st[i], ct[i], 0]) * r.uniform(.9, 2.1); u = np.cross(w, d); u *= r.uniform(.5, .9) / np.linalg.norm(u)
        V = np.array([o - w - u, o + w - u, o + w * .4 + u, o + d * h + w * r.uniform(-.8, .8)]); K.raw(V, [(0, 1, 3), (1, 2, 3), (2, 0, 3)], [(0, 0), (1, 0), (.5, .2), (.5, 1)], 'split', s, (3, 10), lod=1, crease=20); F = K.items[-1]; c = V.mean(0); T = F['V'][F['F']]; nn = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); F['F'] = np.where((np.einsum('ij,ij->i', nn, T.mean(1) - c) < 0)[:, None], F['F'][:, ::-1], F['F'])
    # its second stem forks off low down and props the lower cylinders; roots torn up on the side it leans away from
    a = np.array([18.5, -3, 11.]); b = np.array([-1.0, 8.5, 50.]); w = np.linspace(0, 1, 6)[:, None]; q = lerp(a, b, w) + np.sin(np.pi * w) * [1.5, 1.8, 0]; b_ = K.tube(q, [8.6, 8.0, 7.2, 6.8, 6.6, 7.2], 'bark', s, sides=11, caps=False, crease=60); e = b_['P'][:, -1]; e[:, 2] = np.minimum(e[:, 2] + r.uniform(-3, 2, 12), H(e[:, 0], e[:, 1]) + 2); e[-1] = e[0]; K.fan(e, e[:-1].mean(0) - [0, 0, 1.5], 'split', s, out=(-.3, .1, 1), lod=2)
    s2 = K.part(seed=73, limb=1.)
    q = lerp(np.array([60.5, 32., 3.5]), np.array([32.5, 3.0, 28.5]), np.linspace(-.02, 1, 7)[:, None]) + np.sin(np.linspace(0, np.pi, 7))[:, None] * [0, 1.2, -1.5]; b_ = K.tube(q, np.array([6.9, 7.4, 7.3, 7.0, 6.9, 6.7, 6.5]), 'bark', s2, sides=12, caps=False, crease=60); d = q[1] - q[0]; d /= np.linalg.norm(d)      # its broken-off top, wedged between the ground and the nose
    for j, o in ((0, -1), (-1, 1)): e = b_['P'][:, j]; e += np.outer(r.uniform(-2.2, 1.4, 13), d); e[-1] = e[0]; K.fan(e, e[:-1].mean(0) - d * o * 1.0, 'split', s, out=d * o, lod=2 if j else 3, rings=2 if j == 0 else 1)
    for a0, l, h, r0 in ((-.95, 30, 9, 3.4), (-.35, 31, 13, 4.0), (.12, 30, 16, 4.2), (1.45, 24, 6, 3.4), (2.45, 28, 2.5, 4.2), (3.05, 32, 2.0, 4.0), (3.75, 28, 2.5, 4.0), (4.5, 27, 5, 3.6)):
        d = np.array([np.cos(a0), np.sin(a0), 0]); u = np.array([-d[1], d[0], 0]) * r.uniform(-4, 4); o = np.array([*stump(3.), 4.0]); q = np.array([o + d * 8, o + d * (8 + .4 * (l - 8)) + [0, 0, h * .35 - 1] + u * .5, o + d * (8 + .75 * (l - 8)) + [0, 0, h * .85 - 2] + u, o + d * l + [0, 0, h * .9 - 4] + u * .4]); q[:, 1] = np.minimum(q[:, 1], 30)
        K.tube(spline(q, 5), r0 * np.array([1.25, 1, .82, .66, .5, .26]), 'bark', s2, sides=6, caps=False, lod=2)
    # earth thrown up round the blade and the stump
    g = K.part(seed=71); hs = []
    def hz(xy):
        """height of the heaps' surface"""
        from scipy.interpolate import LinearNDInterpolator as I; return max(float(np.nan_to_num(I(q[:, :2], q[:, 2])(xy)[0], nan=-9)) for q in hs)
    def heap(c, ax, ra, rb, h, seed, nx=12, nr=5, gap=None):
        t = np.linspace(0, 2 * np.pi, nx + 1); s_ = np.linspace(0, 1, nr + 1); q = np.zeros((nx + 1, nr + 1, 3)); e = np.array([np.cos(ax), np.sin(ax)]); f = np.array([-e[1], e[0]])
        k = 1 + .22 * fbm(np.cos(t) * 1.2, np.sin(t) * 1.2, seed * 1.0, 2, seed=seed)
        for j, v in enumerate(s_): xy = np.outer(np.cos(t) * ra * v * k, e) + np.outer(np.sin(t) * rb * v * k, f); z = h * (1 - v * v) ** 1.6 * (1 + .9 * fbm(xy[:, 0] * .16, xy[:, 1] * .16, 2.0, 3, seed=seed + 1)) + .5 - 2.6 * v ** 4; q[:, j, :2] = np.asarray(c) + xy; q[:, j, 2] = z
        q[-1] = q[0]; q[:, 0] = q[:, 0].mean(0); q[:, :, 1] = np.maximum(q[:, :, 1], -49.6); K.grid(q, 'silt', g, out=(0, 0, 1), lod=2, crease=60, wh=(2.6 * ra, 2.2 * rb)); hs.append(np.unique(q.reshape(-1, 3).round(4), axis=0))
    heap((29, -37), .62, 19, 9.5, 8.5, 5, 16, 4); heap((28, -17), 1.35, 33, 27, 8.0, 8, 20, 5); heap((45, 1), .9, 18, 14, 9.5, 11, 16, 5)          # round the blade; joining it to the trunk; what the roots lifted as it went over
    ch = K.chart(5, 4, 'litter')
    for k in range(26):                                                # leaf litter caught on the heaps
        a = r.uniform(0, 6.3); d = r.uniform(.2, 1.0); f = k % 5 < 3; cc, ra, rb, hh = ((27, -39), 17, 8.5, 7.0) if f else ((32, -12), 22, 26, 4.6); xy = np.array(cc) + [ra * d * np.cos(a) * .9, rb * d * np.sin(a)]; xy[1] = max(xy[1], -45.5); z = None
        z = hz(xy) + .35
        if z < 0: continue
        b = r.uniform(0, 6.3); l = r.uniform(2.4, 4.6); e, w = np.array([np.cos(b), np.sin(b), r.uniform(-.2, .2)]) * l, np.array([-np.sin(b), np.cos(b), 0]) * l * .36; o = np.array([*xy, z]) - e / 2; V = np.array([o, o + e * .5 + w, o + e, o + e * .5 - w]); V[:, 2] += r.uniform(-.2, .5, 4)
        for sgn in (-1, 1): K.raw(V - [0, 0, .05 * (sgn < 0)], [(0, 1, 2), (0, 2, 3)], [(0, .5), (.5, 1), (1, .5), (.5, 0)], 'litter', g, None, chart=ch, lod=0, out=(0, 0, sgn), crease=20)
    # creepers: up the stump on to the nose ring, along the cowling, over the mount ring
    def bark_(z, a): i = int(round(a / (2 * np.pi) * n)); return lerp(P[i, 0], P[i, -1], (z + 3) / (top[i] + 3)) * [0, 0, 1] + (ring(z)[i] + [1.0 * ct[i], 1.0 * st[i], 0]) * [1, 1, 0]
    v = K.part(seed=72); on = lambda a, x, off=.8: wor(dent(cs(np.radians(a), float(x), off)[None])[0])
    C.leafy(K, [(38, 13, .5), bark_(7, .9), bark_(16, .8), bark_(26, .7), on(228, 60, 2.0), on(215, 50), on(203, 40), on(188, 33), on(170, 22), on(158, 14)], .75, v, seed=80, n=7, size=6.2, sides=3, seg=13., atlas=None, lod=1)
    C.leafy(K, [on(209, 45), on(203, 49), on(194, 54), on(181, 58), on(170, 61)], .5, v, seed=81, n=4, size=5.6, sides=3, seg=12., atlas=None, lod=1)
    C.leafy(K, [on(180, 27.5), on(172, 29), on(162, 34), on(152, 41), on(145, 49)], .5, v, seed=82, n=4, size=5.8, sides=3, seg=12., atlas=None, lod=1)
    C.leafy(K, [(22, -34, 5), (25.5, -31, 11), (30, -29, 17), (34, -27, 21)], .5, v, seed=83, n=4, size=5.0, sides=3, seg=9., atlas=None, lod=0)


TOL0 = .18                                                             # points of a grid that lie this close to the chord of their neighbours go


def engine():
    K = Kit(); _core(K); _cylinders(K); _prop(K); _rear(K); _cowl(K); K.xform(0, R0, (0, 0, DZ)); _ground(K)
    m = K.mesh(0, TOL0, 0.); K.amb = C.Ambient(m, 0.0); C.share_small(K, lambda x: False, K.amb, 60.); return K


# ---------------------------------------------------------------- materials
def shaders():
    base = C.shaders(-1e6, 1.0, -1); nz = M.nz
    def Q(c): q = loc(c.P); return q, q[:, 0], np.hypot(q[:, 1], q[:, 2]), np.arctan2(q[:, 2], q[:, 1])
    def heat(c):
        """the fire sat in the accessory bay and licked up the back"""
        q, x, r, a = Q(c); n = nz(c.P, .05, 4, 801); return np.clip(smoothstep(20, -20, x + 13 * n - .10 * (c.P[:, 2] - 95)) , 0, 1)
    def fin(c, o, soot=1.0, oil=1.0, mossy=.25, dust=1.0, rusty=0.0, bloom=1.0):
        """soot from the fire, oil running down, mud low, damp green on ledges: laid on everything metal"""
        P, N = c.P, c.N; n = nz(P, .12, 4, 811); f = nz(P, .7, 3, 812); h = heat(c) * soot; col, r, me = o['color'], o['rough'], o['metal']; steep = 1 - np.abs(N[:, 2]); up = np.clip(N[:, 2], 0, 1)
        ol = smoothstep(.12, .55, nz(P, (.22, .22, .018), 4, 813) + .22 * n) * steep * oil; col = mix(col, col * _c(.36, .29, .21), ol * .75); r = r * (1 - ol * .55) + .24 * ol * .55
        col = mix(col, C.SOOT * (1.1 + .5 * n[:, None]), smoothstep(.25, .85, h + .25 * n) * .82); k = smoothstep(.30, .8, h + .25 * n); r = r * (1 - k) + .88 * k; me = me * (1 - .8 * k)
        ox = smoothstep(.50, .90, h + .22 * n + .16 * f) * np.clip(.35 + .9 * up + .8 * f + .5 * nz(P, (.3, .3, .03), 4, 814), 0, 1); q = np.clip(.12 + .5 * rusty + 1.0 * f + .8 * nz(P, .3, 3, 815), 0, 1)
        if rusty: col = mix(col, mix(_c(.40, .39, .365), _c(.30, .185, .115), q), ox * .62)
        else:                                                         # light alloy does not rust: dull grey oxide, soot left in it, chalky white blooms
            col = mix(col, mix(_c(.37, .37, .36), _c(.165, .163, .158), q), ox * .72); bl = smoothstep(.16, .48, nz(P, .30, 4, 816) + .28 * f + .18 * up - .12) * np.clip(h * 1.5 + .1, 0, 1) * bloom; col = mix(col, _c(.55, .555, .54) * (1 + .15 * f[:, None]), bl * .5); r = r * (1 - bl) + .93 * bl; me = me * (1 - bl)
        d = smoothstep(.45, .95, up) * smoothstep(-.35, .35, n + .25 * f) * dust; col = mix(col, mix(_c(.33, .285, .21), _c(.24, .20, .14), f + .5), d * .55); r = r * (1 - d) + .92 * d; me = me * (1 - .8 * d)
        z = P[:, 2]; mu = np.clip(smoothstep(26, 3, z + 9 * n) + .7 * smoothstep(.38, .5, f * .6 + .3 * n) * smoothstep(48, 12, z), 0, 1); col = mix(col, mix(_c(.36, .28, .19), _c(.23, .165, .105), n + .5), mu * .9); r = r * (1 - mu) + .9 * mu; me = me * (1 - mu)
        o = dict(color=np.clip(col, 0, 1), rough=np.clip(r, .14, 1), metal=np.clip(me, 0, 1), height=o['height'] + .05 * mu * (1 + f)); return M.moss(c, o, mossy, zref=0, h=60)
    def wrap(f, **kw): return lambda c: (lambda o: fin(c, dict(o, color=np.clip(ao_tint(o['color'], c, .45), 0, 1)), **kw))(f(c))
    def metal(col, rough=.5, met=.6, n1=.25, chip=None, ck=0.0, ew=.4):
        """enamel or bare metal with chips through to `chip`"""
        def g(c):
            n = nz(c.P, .22, 4, 821); f = nz(c.P, 1.3, 3, 822); b = np.broadcast_to(np.asarray(col, np.float32), (c.n, 3)) * (1 + n1 * n[:, None] + .10 * f[:, None]); m = np.full(c.n, met, np.float32); r = rough + .12 * f; h = .02 * f
            if chip is not None: k = smoothstep(.52, .60, nz(c.P, 2.4, 3, 823) * .8 + .5 * n + ew * M.edge_wear(c, .5) + ck); b = mix(b, np.asarray(chip) * (1 + .2 * n[:, None]), k * .85); m = m * (1 - k) + .75 * k; r = r * (1 - k) + .42 * k; h = h - .03 * k
            return dict(color=b, rough=r, metal=m, height=h)
        return g
    def lines(o, k, dark=.25, h=.2):
        """grooves: k 1 in the gap"""
        o['color'] = o['color'] * (1 - k * (1 - dark))[:, None]; o['height'] = o['height'] - h * k; o['metal'] = o['metal'] * (1 - .7 * k); o['rough'] = o['rough'] * (1 - .3 * k) + .3 * k; return o
    def finsh(pitch, col):
        g = metal(col, .52, .55, .22)
        def f(c):
            u, v, w, h = M.uv(c); o = g(c); s = np.abs((v / pitch) % 1 - .5) * 2; aa = min(.35, .55 / (c.d * pitch)); k = smoothstep(.52 + aa, .52 - aa, 1 - s); o = lines(o, k, .30, .28); br = smoothstep(.1, .5, nz(c.P, .18, 4, 831)); o['color'] = mix(o['color'], o['color'] * _c(.62, .47, .32), br * .6)                    # baked oil
            return o
        return f
    def case(c):
        """grey enamel on magnesium; two rows of nuts painted where the lathe has its flanges"""
        o = metal(_c(.34, .355, .35), .50, .12, .16, _c(.52, .52, .50), -.10)(c); q, x, r, a = Q(c)
        for x0, r0, m, sz in ((36.2, 18.1, 18, .62), (44.0, 14.9, 18, .55), (54.4, 9.5, 12, .5), (-10.6, 19.3, 18, .6), (-16.6, 14.7, 14, .5)): t = ((a / (2 * np.pi) * m) % 1 - .5) * 2 * np.pi / m * r0; d = np.maximum(np.abs(t) * .87 + np.abs(r - r0) * .5, np.abs(r - r0)); k = (np.abs(x - x0) < .35) * smoothstep(sz + .5 / c.d, sz - .5 / c.d, d); ri = (np.abs(x - x0) < .35) * smoothstep(sz + .5, sz + .1, d) * (1 - k); o['color'] = mix(o['color'] * (1 - .55 * ri)[:, None], _c(.46, .45, .42), k * .8); o['height'] += .45 * k; o['metal'] = np.maximum(o['metal'], .6 * k); s = smoothstep(.03, .0, np.abs(nz(c.P, .30, 2, 841))) * .3; o['color'] = o['color'] * (1 - s * .4)[:, None]; return o
    def crank(c): return metal(_c(.30, .315, .31), .6, .15, .2)(c)
    def rocker(c):
        o = metal(_c(.215, .22, .215), .52, .15, .2, _c(.52, .52, .50), .02)(c); u, v, w, h = M.uv(c); L, S_ = np.maximum(w, h), np.minimum(w, h); al, ac = np.where(w > h, u, v), np.where(w > h, v, u)
        q = np.min([np.hypot(al - x, ac - y) for x in (.14 * L, .5 * L, .86 * L) for y in (.20 * S_, .80 * S_)], 0) if S_.max() > 3 else 9 + 0 * u; q = np.where((L > 9) & (S_ < 5.5) & (S_ > 4), q, 9); k = smoothstep(.44, .34, q); o['color'] = mix(o['color'], _c(.42, .42, .40), k * .7); o['height'] += .16 * k - .08 * smoothstep(.8, .55, q) * (1 - k); return o
    def braid(c): u, v, w, h = M.uv(c); al = np.where(w > h, u, v); ac = np.where(w > h, v, u); o = metal(_c(.30, .295, .27), .55, .45, .25)(c); k = np.abs(np.sin(al * 4.2 + ac * 2.4)) * np.abs(np.sin(al * 4.2 - ac * 2.4)); o['color'] = o['color'] * (.62 + .55 * k)[:, None]; o['height'] += .08 * k; return o
    def exh(c):
        """stainless pipe: blue and straw tints, rust bloom, welds"""
        P = c.P; n = nz(P, .09, 4, 851); f = nz(P, .8, 4, 852); m = nz(P, .3, 3, 853); col = mix(_c(.36, .29, .235), _c(.44, .30, .185), smoothstep(-.3, .3, n)); col = mix(col, _c(.25, .25, .275), smoothstep(.15, .45, m) * .6); rs = smoothstep(-.05, .45, f * .7 + n); col = mix(col, mix(_c(.33, .165, .085), _c(.20, .115, .075), m + .5), rs * .85); return dict(color=col, rough=np.clip(.48 + .38 * rs + .08 * f, 0, 1), metal=.65 * (1 - rs), height=.05 * f * rs)
    def mount(c): o = metal(_c(.20, .215, .15), .6, .05, .2, _c(.30, .16, .09), .10)(c); return o
    def rust(c): n = nz(c.P, .4, 4, 861); return dict(color=mix(_c(.36, .20, .115), _c(.21, .125, .085), n + .5), rough=.85 + .1 * n, metal=.15 + 0 * n, height=.06 * n)
    def torn(c): o = base['torn'](c); return o
    def dome(c):
        """bare alloy: turning marks, stains run down from the seams, scraped where it ploughed the ground"""
        o = metal(_c(.46, .465, .455), .36, .72, .08)(c); q, x, r, a = Q(c); n = nz(c.P, .16, 4, 871); s = nz(np.stack([x * 4, a * .8, 0 * a], 1), 1., 3, 872); o['color'] = o['color'] * (1 + .10 * s)[:, None]; st = smoothstep(.0, .5, nz(c.P, (.30, .30, .05), 4, 873)); o['color'] = mix(o['color'], _c(.25, .225, .18), st * .65); o['rough'] = o['rough'] + .28 * st + .1 * n; o['metal'] = o['metal'] * (1 - .5 * st)
        k = smoothstep(.22, .4, nz(np.stack([x * .25, r * np.sin(a) * 2.2, r * np.cos(a) * 2.2], 1), 1., 3, 874)) * smoothstep(-.1, .3, n) * (c.P[:, 2] < 60); o['color'] = mix(o['color'], _c(.60, .60, .585), k * .6); o['height'] = o['height'] - .05 * k; o['height'] += .02 * s; return o
    def hub(c): o = metal(_c(.33, .33, .315), .45, .6, .2, _c(.52, .52, .5), .0, 0.)(c); st = smoothstep(.0, .5, nz(c.P, .25, 4, 881)); o['color'] = mix(o['color'], _c(.20, .155, .11), st * .55); o['rough'] = o['rough'] + .2 * st; return o
    def blade(c):
        """matt black, yellow tip, rubber de-icing boot along the leading edge; scraped bright where it met the ground"""
        u, v, w, h = M.uv(c); P = c.P; q, x, r, a = Q(c); pt = h < 60                                                      # pt: the tip's end cap
        t = np.where(pt, 1., v / h); n = nz(P, .10, 4, 891); f = nz(P, .9, 3, 892); aa = .5 / c.d
        col = np.broadcast_to(_c(.075, .076, .076), (c.n, 3)) * (1 + .30 * n[:, None] + .1 * f[:, None]); fade = smoothstep(.0, .5, n) * .5; col = mix(col, _c(.17, .17, .16), fade * .6); ro = .62 + .1 * f; me = 0 * n; ht = .015 * f
        tip = smoothstep(.935 - aa / 95, .935 + aa / 95, t); col = mix(col, mix(_c(.66, .47, .075), _c(.46, .35, .11), np.clip(n + .4, 0, 1)), tip * smoothstep(.62, .40, f * .7 + .5 * n)); le = np.abs(u / w - .5) * w
        boot = smoothstep(4.0 + aa, 4.0 - aa, le) * smoothstep(.13, .135, t) * smoothstep(.60, .595, t) * (~pt); col = mix(col, _c(.055, .054, .052) * (1 + .2 * f[:, None]), boot); ro = ro * (1 - boot) + (.80 + .05 * f) * boot; ht = ht + .10 * boot + .05 * boot * smoothstep(.5, .3, np.abs((le / .8) % 1 - .5)); ed = smoothstep(.35, .1, np.abs(le - 4.0)) * smoothstep(.13, .135, t) * smoothstep(.60, .595, t); col = mix(col, _c(.21, .20, .17), ed * .6)
        sc = smoothstep(.18, .55, nz(P, .05, 3, 893) * .9 + .9 * smoothstep(.45, 1.0, t) - .30) ; strk = nz(np.stack([v * .06, u * 2.4, u * 0], 1), 1., 3, 894); bare = np.clip(smoothstep(.18, .34, strk * .8 + .62 * sc - .24) * sc + smoothstep(.45, .55, nz(P, 2.6, 3, 895) * .8 + .4 * n + .25 * smoothstep(1.2, .2, le) * (1 - boot)) * (1 - boot * .8) * .8, 0, 1)
        col = mix(col, _c(.52, .52, .50) * (1 + .2 * strk[:, None]), bare * .85); me = me + bare * .75; ro = ro * (1 - bare) + .40 * bare; ht = ht - .03 * bare; nick = smoothstep(.80, 1.0, t) * smoothstep(.5, .1, le) * 0; return dict(color=col, rough=ro, metal=me, height=ht)
    def tear(q, x, r, a, o):
        """paint gone and metal scraped along the two torn ends of the cowling"""
        e = np.minimum(np.abs(a % (2 * np.pi) - A0), np.abs(a % (2 * np.pi) - A1)) * 46; f = nz(q, .5, 4, 903); k = smoothstep(7.4, 4.8, e + 4.5 * f) * (x > 2.5) * (r > 38) * (x < 53); o['color'] = mix(o['color'], _c(.37, .365, .345) * (1 + .35 * f[:, None]), k * .85); o['metal'] = np.maximum(o['metal'], .55 * k); o['rough'] = o['rough'] * (1 - k) + .5 * k; o['height'] = o['height'] - .03 * k
    def camo(c):
        o = base['camo'](c); q, x, r, a = Q(c); n = nz(c.P, .07, 4, 901); h = smoothstep(16, -16, x + 11 * n) * .74; up = smoothstep(.0, 1., np.sin(a)); h = np.maximum(h * (.55 + .45 * up), .30 * smoothstep(np.radians(62), np.radians(28), a % (2 * np.pi)) * smoothstep(-.2, .3, n)); F = M.Fields(c, c.d)
        ol = smoothstep(.10, .6, nz(q, (.02, .30, .30), 4, 902)) * smoothstep(48, 8, x); o['color'] = mix(o['color'], o['color'] * _c(.42, .34, .25), ol * .6); o['rough'] = o['rough'] * (1 - .35 * ol); o = C._mixout(o, C._scorch(c, o['color'], h, F), smoothstep(.02, .16, h))
        tear(q, x, r, a, o); z = c.P[:, 2]; mu = smoothstep(46, 30, z + 7 * n) * .75; o['color'] = mix(o['color'], mix(_c(.35, .275, .185), _c(.24, .17, .11), n + .5), mu); o['metal'] = o['metal'] * (1 - mu); return o
    def zinc(c):
        o = base['zinc'](c); q, x, r, a = Q(c); n = nz(c.P, .07, 4, 911); h = np.clip(smoothstep(22, -14, x + 12 * n) * .85, 0, 1); o['color'] = o['color'] * _c(.86, .84, .80); tear(q, x, r, a, o); return fin(c, o, soot=.9, oil=.8, mossy=.3)
    def bark(c):
        P = c.P; u, v, w, h = M.uv(c); cx, cy = stump(P[:, 2]); a = np.arctan2(P[:, 1] - cy, P[:, 0] - cx) * 13; lb = C.S_part(c, 'limb') > 0; al, ac, L_, W_ = C._strip(c); th = ac / W_ * 2 * np.pi; Q = np.where(lb[:, None], np.stack([np.cos(th) * W_ * .1, np.sin(th) * W_ * .1, al], 1), np.stack([a * .55, 0 * a, P[:, 2]], 1)); n = nz(P, .15, 4, 921); g = np.abs(fbm(Q[:, 0], Q[:, 2] * .09, 1.0 + Q[:, 1], 4, seed=922)); k = smoothstep(.16, .02, g); col = mix(_c(.31, .265, .21), _c(.20, .165, .125), n + .5); col = mix(col, _c(.085, .07, .055), k * .8); li = smoothstep(.28, .4, nz(P, .3, 3, 923)); col = mix(col, _c(.42, .43, .36), li * .5)
        fib = nz(P, (1.5, 1.5, .06), 4, 924) * ~lb; wood = mix(_c(.43, .365, .275), _c(.215, .175, .13), fib * .9 + .5); s_ = ~lb * smoothstep(.0, .05, P[:, 2] - 41 + 13 * nz(P, (.13, .13, .04), 3, 925) + 4 * fib); col = mix(col, wood, s_); k = k * (1 - s_)         # the bark is stripped off round the break
        o = dict(color=np.clip(ao_tint(col, c, .4), 0, 1), rough=.92 + 0 * n, metal=0 * n, height=-.45 * k + .1 * n); o = M.moss(c, o, np.where(lb, .4, 1.0), zref=0, h=26); return o
    def soil(c):
        """fresh laterite, damp at the foot where the grass comes back through it"""
        P = c.P; o = base['silt'](c); n = nz(P, .14, 4, 941); f = nz(P, .9, 4, 942); g = nz(P, 2.6, 2, 943); col = mix(_c(.325, .25, .17), _c(.205, .155, .105), np.clip(.5 + n + .4 * f, 0, 1)) * (1 + .22 * g[:, None]); k = smoothstep(3.4, .6, P[:, 2] + 2.4 * f + 1.6 * n); col = mix(col, mix(_c(.23, .225, .13), _c(.31, .30, .18), g + .5), k * .75); o.update(color=np.clip(ao_tint(col, c, .4), 0, 1), height=.22 * f + .12 * g, rough=.94 + 0 * n); return o
    def split(c): P = c.P; n = nz(P, (1.6, 1.6, .06), 4, 931); m = nz(P, .15, 3, 932); col = mix(_c(.47, .38, .265), _c(.27, .20, .135), n * .9 + .5); col = mix(col, _c(.25, .235, .20), smoothstep(-.1, .4, m) * .5); return dict(color=np.clip(ao_tint(col, c, .4), 0, 1), rough=.88 + 0 * n, metal=0 * n, height=.18 * n)
    fl = lambda col, r=.8, m=0.: metal(_c(*col), r, m)
    G = dict(oil=.5)
    return {'camo': camo, 'zinc': zinc, 'zframe': lambda c: fin(c, base['zframe'](c), oil=.7), 'zflange': lambda c: fin(c, base['zflange'](c), oil=.7), 'fins': wrap(finsh(.50, _c(.42, .42, .40)), soot=.75), 'finh': wrap(finsh(.55, _c(.47, .47, .45)), soot=.75), 'flange': wrap(metal(_c(.27, .27, .26), .5, .5)), 'crank': wrap(crank), 'case': wrap(case), 'caser': wrap(case),
            'rocker': wrap(rocker), 'rockf': wrap(metal(_c(.21, .215, .21), .5, .2, .2, _c(.5, .5, .48))), 'push': wrap(metal(_c(.36, .36, .345), .40, .5, .2), mossy=.1, rusty=.3), 'gland': wrap(metal(_c(.36, .355, .335), .48, .6)), 'plug': wrap(metal(_c(.42, .40, .36), .4, .7)), 'dist': wrap(metal(_c(.17, .175, .17), .45, .15, .2, _c(.5, .5, .48), .0, 0.)), 'braid': wrap(braid, mossy=.1), 'braidn': wrap(metal(_c(.34, .33, .30), .5, .5)),
            'nut': wrap(metal(_c(.40, .39, .365), .45, .7), mossy=.1, rusty=.5), 'steel': wrap(metal(_c(.30, .30, .29), .42, .7, .2), rusty=.4), 'alu': wrap(metal(_c(.45, .455, .445), .46, .6)), 'acc': wrap(metal(_c(.30, .305, .30), .55, .2, .2, _c(.44, .44, .42), .02, 0.), dust=.45), 'intake': wrap(metal(_c(.30, .31, .30), .5, .25, .2, _c(.48, .48, .46), .0)), 'exh': wrap(exh, oil=.2, rusty=1.), 'exhj': wrap(exh, oil=.2, rusty=1.), 'mount': wrap(mount, rusty=.8), 'baffle': wrap(metal(_c(.40, .405, .39), .5, .5, .25)), 'steelsh': wrap(exh, oil=.4, rusty=1.),
            'pipe': wrap(metal(_c(.40, .405, .385), .4, .6)), 'hose': wrap(fl((.085, .082, .075), .75), mossy=.2, bloom=0.), 'wire': fl((.24, .235, .215), .6), 'wirer': fl((.33, .13, .08), .6), 'torn': torn, 'dark': fl((.022, .021, .02), .95), 'dome': wrap(dome, oil=.6, bloom=0.), 'hub': wrap(hub, mossy=.15, bloom=0.), 'blade': wrap(blade, oil=.0, mossy=.2, dust=.8, bloom=0.), 'latch': wrap(metal(_c(.36, .365, .35), .5, .5), bloom=0.),
            'bark': bark, 'split': split, 'silt': soil, 'litter': base['litter'], 'leaf': base['leaf'], 'stem': base['stem']}


def spec(hulls, targets=None):
    K = engine(); tg = (6800, 2700, 940) if targets is None else targets; m0 = K.mesh(0, TOL0, 0.)
    return dict(lods=[m0] if not tg else [m0] + ladder(K, tg), lod_thresholds=[0.0, 3.0, 8.0, 19.0], size=2048, ground=0.0, res=1.4, surface='metal', metal=True, shaders=C._lit(shaders(), K.amb), decal_imgs={}, hulls=hulls, stock={}, normal_strength=.95, atlases={'main': dict(size=2048, fill=.90)})
