"""Fokker Dr.I of Jagdstaffel 11, October 1917 (candidates for plane_dr1, plane_dr1_dyn, plane_dr1_prop).

Coordinates in this file are the drawing's: origin at the middle of the length, bottom of the wheels, 40 u = 1 m, +x nose. The finished model is
moved DX forward, so that the pilot's eye is 40 u ahead of the origin as in the SPAD: one CONFIG.AIR.COCKPIT.back serves both aircraft.
Measures: Fokker's type-test sheet of November 1917 and the British drawing of a captured machine (design/trench_aircraft/README.md).
The rotary's cylinders belong to the propeller model: they turned with it. AI-generated for skink52, 23 Dec 2026.
"""
import math
import numpy as np
import geo
import tw_gunkit as G
import tw_airkit as A
import tw_airmat as T

SCALE = 1.0                      # 40 u per metre. The old model's span (318.8 u) is 1.108 times the real one
DX = 12.0                        # model moved forward by this much from the middle of its length
OIL = [(1, 33.0, 0.10, 0.50, 0.80, 0.0, 26), (1, 30.8, 0.30, 0.22, 0.60, 1.5, 15), (1, 28.0, 0.22, 0.38, 0.75, 0.5, 34), (1, 26.2, 0.35, 0.18, 0.50, 3.0, 12), (1, 23.4, 0.15, 0.30, 0.65, 1.0, 21), (1, 20.5, 0.28, 0.16, 0.45, 2.0, 30), (1, 18.2, 0.12, 0.24, 0.50, 0.5, 13), (1, 27.0, 0.18, 3.40, 0.26, 1.0, 38), (-1, 32.0, 0.12, 0.40, 0.50, 0.0, 22), (-1, 28.4, 0.25, 0.20, 0.40, 1.5, 13), (-1, 24.0, 0.18, 0.28, 0.40, 1.0, 17), (-1, 29.0, 0.15, 2.60, 0.18, 1.0, 30)]          # oil runs: side, degrees below the horizontal, climb in degrees per u, width, strength, start and length behind the lip
SERIAL = [('Fok. DR.I 119', 0, 0, 4.2), ('/17', None, 1.9, 2.2)]          # lettering(): text, x, z, height
WEIGHTS = [[(a, 0, 0, 1.2), (b, 9.2, 0, 1.2)] for a, b in (('Leergewicht', '406 kg'), ('Nutzlast', '180 kg'), ('Gesamtgewicht', '586 kg'))]
TZ = 63.0                        # thrust line
HUB = np.array([108.6 + DX, 0.0, TZ])
EYE = (40.0, 0.0, 91.5)          # CONFIG.AIR.COCKPIT for this aircraft: back -40, up 91.5
PARKED = lambda S=1.0: (lambda d: dict(d, lift=round(d['lift'] * S, 2)))(A.parked((78.1 + DX, 14.2, 14.2), (-92.0 + DX, 49.6)))
XH, XE, XR = 85.6 - 34.0, -83.0, -88.2          # hinge lines: ailerons, elevators, rudder
tz = lambda x: 75.9 + (np.asarray(x, float) + 34) * 0.088          # tailplane, lying on the sloping upper longerons
UZ, MZ, LZ = 111.4, 78.2, 42.0          # leading edges of the three wings: height of the chord line
UX, MX, LX = 85.6, 76.4, 67.4; CH_ = 39.6; INC = 2.5; RIB = 12.4
GY = 6.2                         # the guns stand this far off the centre line
hz = 110.66                      # the aileron's own middle plane at its hinge, az(XH) in wings()
PIV = {'ail_l': ((XH + DX, 44, hz), (XH + DX, 134, hz)), 'ail_r': ((XH + DX, -44, hz), (XH + DX, -134, hz)), 'elev': ((XE + DX, -40, float(tz(XE))), (XE + DX, 40, float(tz(XE)))), 'rudder': ((XR + DX, 0, 60), (XR + DX, 0, 77))}
PAL = dict(linen=(0.36, 0.335, 0.225), linen2=(0.610, 0.590, 0.525), metal=(0.470, 0.120, 0.085), red=(0.470, 0.120, 0.085), cover=(0.470, 0.120, 0.085), leg=(0.470, 0.120, 0.085), inner=(0.615, 0.545, 0.395), leather=(0.300, 0.200, 0.125), deck=(0.285, 0.268, 0.170), belly=(0.530, 0.630, 0.635))
PERSONAL = None                  # 'tail': red upper faces of tailplane and elevators. No source gives serial 119/17 a pilot's marking, so it is off
NAMES = ('plane_dr1', 'plane_dr1_prop')
_c = [0, .006, .02, .05, .1, .2, .283, .4, .6, .8, 1.0]          # Fokker's rib, millimetres per metre of chord
FU, FL = A.curve(_c, [.045, .066, .080, .100, .118, .133, .137, .124, .098, .051, .002]), A.curve(_c, [.045, .026, .014, .005, .002, .006, .008, .008, .011, .006, .0])
prof = lambda c: (FU(c), FL(c))
thick = lambda y: 1.0 - 0.30 * np.clip((y - 30) / 95.0, 0, 1)

B = np.array([[91.4, 20.9, 45.6, 61.5, 64.5, 83.9, 2.0, 2.0], [86, 20.1, 45.2, 59, 66, 83.5, 2.15, 2.0], [80, 19.2, 45.0, 56, 68, 83.2, 2.4, 2.05], [72, 17.9, 44.8, 52.8, 70.2, 83.0, 2.7, 2.1], [60, 16.4, 44.6, 49.6, 72.0, 82.9, 3.0, 2.1], [48, 15.1, 44.5, 47.8, 73.0, 82.8, 3.5, 2.1], [36, 14.3, 44.5, 46.8, 73.4, 82.7, 4.2, 2.05],
    [22, 13.5, 44.7, 46.4, 73.5, 82.6, 5.0, 2.0], [4, 12.4, 47.4, 48.8, 72.7, 80.4, 5.0, 1.9], [-16, 11.1, 50.4, 51.6, 71.6, 78.2, 5.0, 1.85], [-34, 9.7, 52.9, 53.9, 70.4, 75.6, 5.0, 1.8], [-60, 6.6, 56.4, 57.2, 68.9, 72.4, 5.0, 1.8], [-80, 3.0, 59.0, 59.5, 68.0, 70.4, 4.0, 1.8], [-87.4, 1.1, 60.0, 60.3, 67.8, 69.6, 3.0, 1.8]])
BF = [A.curve(B[:, 0], B[:, i]) for i in range(8)]; CK0, CK1, CKW = 49.5, 20.5, 11.9


blue = lambda x: (lambda h: BF[3](x) - h * np.sin(np.arctan(0.37 * h / BF[1](x))) + 0.5)(BF[3](x) - BF[2](x))          # height of the pale underside's edge on the fuselage: where the skin faces 20 degrees down
RIM = [(-34.2, 0), (-34.6, 9.5), (-70, 40.15), (-71, 40.2), (-80.2, 48.4), (-84.2, 50.6), (-88.4, 52), (-92.2, 52.6), (-95, 52), (-97.6, 50.7), (-99.3, 48.6), (-100.2, 45.5), (-100.2, 22), (-97.6, 18), (-92.5, 12), (-85, 3.6)]          # outline of tailplane and elevator (x, y)


def ck_half(x): u = (CK0 - np.asarray(x, float)) / (CK0 - CK1); return np.where((u > 0) & (u < 1), CKW * np.clip(1 - np.abs(2 * np.clip(u, 0, 1) ** 0.95 - 1) ** 2.5, 0, 1) ** 0.5, 0.0)
def sec(x, hw=0.0, grow=0.0): q = [float(f(x)) for f in BF]; return A.body_section(q[1] + grow, q[2] - grow, q[3], q[4], q[5] + grow, q[6], q[7], hw)
def side(x, z): s = sec(x); return float(np.interp(z, s[:, 1], s[:, 0]))
def top(x, y=0.0): s = sec(x)[11:]; return float(np.interp(-abs(y), -s[:, 0], s[:, 1]))
def _arcs(n=60, m=48):
    """table for body_uv: distance round the skin from the ridge, over n stations x and m + 1 angles 0..90 degrees above the upper longeron"""
    X, W = np.linspace(-87.4, 91.4, n), np.linspace(0, np.pi / 2, m + 1); T_ = []
    for x in X: q = [float(f(x)) for f in BF]; s = A.body_section(*q[1:], n3=40)[11:][::-1]; a = np.r_[0, np.cumsum(np.linalg.norm(np.diff(s, axis=0), axis=1))]; w = np.arctan2(s[:, 1] - q[4], s[:, 0]); T_.append(np.interp(W, w[::-1], a[::-1]))
    return X, W, np.array(T_)


_ARC = _arcs()
def body_uv(P):
    """for the brushed camouflage: height over the upper longeron, and the way round the skin from the ridge with the sign of y (so that a stroke keeps its width over the rounding)"""
    X, W, t = _ARC; P = np.asarray(P, float); h = P[:, 2] - BF[4](P[:, 0]); w = np.clip(np.arctan2(h, np.maximum(np.abs(P[:, 1]), 1e-6)), 0, np.pi / 2)
    u, v = np.clip((P[:, 0] - X[0]) / (X[1] - X[0]), 0, len(X) - 1.001), np.clip(w / W[1], 0, len(W) - 1.001); i, j = u.astype(int), v.astype(int); u, v = u - i, v - j
    return h, np.where(P[:, 1] < 0, -1, 1) * ((1 - u) * ((1 - v) * t[i, j] + v * t[i, j + 1]) + u * ((1 - v) * t[i + 1, j] + v * t[i + 1, j + 1]))


COAT = T.streaks(T.c_(0.232, 0.222, 0.142), T.c_(0.325, 0.300, 0.192), T.c_(0.455, 0.415, 0.285), T.c_(0.530, 0.630, 0.635), body=body_uv)          # on the fuselage the strokes change direction at the upper longeron
def wz(x, x0, z0, low, y=0.0):
    """height of a wing's lower / upper face at x"""
    c = (x0 - x) / CH_; u, l = prof(c); l = u - (u - l) * float(thick(y)); return z0 + float(l if low else u) * CH_ - (x0 - x) * math.tan(math.radians(INC))


def tip(y0, y1, r0=7.0, c0=0.22, r1=4.0, c1=0.90):
    def f(c): c = np.asarray(c, float); a = np.clip(1 - c / c0, 0, 1); b = np.clip((c - c1) / (1 - c1), 0, 1); return y0 + (y1 - y0) * c - r0 * (1 - np.sqrt(1 - a * a * 0.999)) - r1 * (1 - np.sqrt(1 - b * b * 0.92))
    return f


def stations(a, b, extra=()): n = np.arange(math.ceil((a + 1) / RIB), math.floor((b - 1) / RIB) + 1) * RIB; return np.unique(np.round(np.concatenate([[a, b], n, list(extra)]), 4))


def wings(k):
    sc = lambda y, on=True: 1.15 * abs(math.sin(math.pi * y / RIB)) * on; kw = dict(ra=1, rp=RIB, r0=0.0, prof=prof)
    P = dict(ra=1, rp=RIB, r0=0.0); W = dict(prof=prof, thick=thick, inc=INC)
    for m in (0, 1):
        with (k.mirror() if m else k.at()):
            # upper: whole chord inboard, cut at the hinge outboard
            t = CH_
            with k.use(s1=UX - 11.5, s2=UX - 20.5, **P):
                A.wing(k, stations(0, 44.0, (18, 30)), lambda y: UX - t + sc(y), UZ, 'linen', (UX, UX - t), tip=(122, tip(131.5, 134.4)), share=('u1', m), mids=True, close=(-2, -1), **W)          # tip: only so that the far LODs keep the same chord stations as the outer panel; it also closes the end at y 44
                A.wing(k, np.concatenate([stations(44.0, 122), [125.5, 128.5, 131, 132.8, 134.0]]), lambda y: XH + 0.35, UZ, 'linen', (UX, UX - t), c1=14, tip=(122, tip(131.5, 134.4)), caps=(1, 0), share=('u2', m), **W)
            with k.use(ctl='ail_l' if not m else 'ail_r'):
                az = lambda x: UZ + float(sum(prof(34.0 / CH_))) / 2 * CH_ * 0.92 - (UX - np.asarray(x, float)) * math.tan(math.radians(INC)); th = lambda c: 0.92 * (1 - c) ** 0.85; at = lambda y: float(np.interp(y, [44, 55, 140, 142.2, 143.3], [UX - 39.8, UX - 46.2, UX - 46.2, UX - 44.6, UX - 41.5])) + sc(y, 56 < y < 136)
                A.slab(k, np.concatenate([[44.4, 49.6, 55], stations(56, 134.2)[1:]]), lambda y: XH - 0.1, at, az, th, lambda u: 1.0, 'linen', rp=RIB, mids=True, share=('al', m))
                A.slab(k, np.array([134.2, 137, 139.5, 141.4, 142.7, 143.4]), lambda y: UX - 25.2 - 5.0 * (1 - math.sqrt(max(0, 1 - max(0, (y - 138.4) / 5.0) ** 2))), at, az, lambda c: 0.20 * (1 - c) + 1.0 * np.sqrt(np.clip(c * 3, 0, 1)) * (1 - c) ** 0.75, lambda u: math.sqrt(max(1 - u ** 5, 0)) * 0.9 + 0.1, 'linen', rp=RIB, share=('ah', m))
            # middle: cut away behind the spar beside the cockpit; lower: straight
            mt = lambda y: MX - CH_ + 17.0 * math.sqrt(max(0.0, 1 - min(1, max(0.0, (y - 13) / 20.0)) ** 2)) if y < 33 else MX - CH_ + sc(y) * float(T.smoothstep(33, 37, y)); my = 13 + 20 * np.sin(np.radians(np.arange(0, 90.1, 7.5 if k.lod == 0 else 15)))          # a quarter round with even steps, then the scallops begin
            with k.use(s1=MX - 11.5, s2=MX - 20.5, **P): A.wing(k, np.concatenate([my[:-1], stations(33.0, 113), [116.5, 119.5, 122, 123.7, 124.8]]), mt, MZ, 'linen', (MX, MX - CH_), tip=(113, tip(121.8, 125.2)), caps=(1, 0), share=('m1', m), mids=True, close=(-2, -1), **W)
            with k.use(s1=LX - 11.5, s2=LX - 20.5, **P): A.wing(k, np.concatenate([stations(0, 103), [106.5, 109.5, 112, 113.6, 114.7]]), lambda y: LX - CH_ + sc(y), LZ, 'linen', (LX, LX - CH_), tip=(103, tip(111.6, 115.0)), share=('l1', m), mids=True, close=(-2, -1), **W)


def brentq_(f, a=0.0, b=1.0):          # root of f by halving
    for _ in range(40): m = (a + b) / 2; a, b = (m, b) if f(a) * f(m) > 0 else (a, m)
    return (a + b) / 2


def struts(k):
    YS = 100.4; xu, xm, xl = UX - 15.0, MX - 14.6, LX - 13.6
    for m in (0, 1):
        with (k.mirror() if m else k.at()):
            with k.use(wear=1.0):
                A.strut(k, (xm - 0.4, YS, wz(xm, MX, MZ, False, YS) - 0.3), (xu, YS, wz(xu, UX, UZ, True, YS) + 0.3), 5.4, 1.15, 'red', st=5, n=12, taper=0.97, share='i1', sock=2.6, end_mat='tube'); A.strut(k, (xl, YS, wz(xl, LX, LZ, False, YS) - 0.3), (xm + 0.4, YS, wz(xm, MX, MZ, True, YS) + 0.3), 5.4, 1.15, 'red', st=5, n=12, taper=0.97, share='i2', sock=2.6, end_mat='tube')
                for x, x0, z0, lo in ((xu, UX, UZ, 1), (xm, MX, MZ, 0), (xm, MX, MZ, 1), (xl, LX, LZ, 0)): A.fitting(k, (x, YS, wz(x, x0, z0, lo, YS)), (0, 0, -1 if lo else 1), (1, 0, 0), 5.6, 2.2, 0.35, 'tube')
                hd = np.array([UX - 12.0, 32.0, wz(UX - 12, UX, UZ, True, 32) + 0.2]); fr, rr = np.array([88.0, 14.4, top(88, 14.4) - 0.6]), np.array([60.5, 12.6, top(60.5, 12.6) - 0.6])          # cabane: an inverted V a side
                A.strut(k, fr, hd + [0.7, 0, 0], 2.2, 0.95, 'red', st=3, n=10, taper=1.0, share='c1'); A.strut(k, rr, hd + [-0.7, 0, 0], 2.2, 0.95, 'red', st=3, n=10, taper=1.0, share='c2'); A.fitting(k, hd, (0, 0, -1), (1, 0, 0), 6.0, 2.4, 0.4, 'tube')
                q = brentq_(lambda u: (rr + (hd - rr) * u)[2] - wz((rr + (hd - rr) * u)[0], MX, MZ, False, (rr + (hd - rr) * u)[1])); p = rr + (hd - rr) * q; w = lambda x: wz(x, MX, MZ, False, p[1])          # where the rear leg goes through the middle wing's upper face
                A.fitting(k, (p[0], max(p[1], 14.1), w(p[0]) + 0.02), ((w(p[0] - 1.6) - w(p[0] + 1.6)) / 3.2, 0, 1), (1, 0, 0), 3.4, 2.0, 0.3, 'tube', bolts=2)
                # both legs end in one plate that lies in their plane, with a half-round cut between them (period close-up)
                e1 = fr - rr; e1 = e1 / np.linalg.norm(e1); e2 = 2 * hd - fr - rr; e2 = e2 - e1 * (e1 @ e2); e2 = e2 / np.linalg.norm(e2); q = np.linspace(0, np.pi, 9 if k.lod == 0 else 5)
                with k.at(hd, np.stack([e1, e2, np.cross(e1, e2)], 1)): k.ext([(3.0, -0.1), (3.75, -3.4)] + [(1.15 * math.cos(b), -3.4 + 1.15 * math.sin(b)) for b in q] + [(-3.55, -3.4), (-3.0, -0.1)], -0.62, 0.62, 'tube', 'z', bev=0.12, upto=1, share='apex')
                for p in (fr, rr): A.fitting(k, p + [0, 0.1, 0.55], (0, 0.75, 0.66), (1, 0, 0), 3.0, 1.8, 0.3, 'tube')
            A.wire(k, hd + [0.8, -0.8, -0.5], (90.0, -14.0, top(90, 14.0) + 0.2))          # crossed wires between the front pair only (replica seen from the seat)
            # aileron cables: from the cockpit up along the cabane, out inside the wing to the king posts
            A.wire(k, (52, 11.6, top(52, 11.6)), hd + [-3.0, 0.4, -0.4], turn=0, r=0.07)
            y = 104.5 - 6
            with k.use(ctl='ail_l' if not m else 'ail_r'):
                for s_ in (1, -1): k.ext(G.rounded([(XH - 0.6, UZ - 1.0 + s_ * 0.8), (XH - 3.4, UZ - 1.0 + s_ * 0.8), (XH - 2.2, UZ - 1.2 + s_ * 6.0), (XH - 1.4, UZ - 1.2 + s_ * 6.0)], 0.3, 2), y - 0.18, y + 0.18, 'tube', 'y', bev=0.05, share=('kp', s_), upto=2)
            A.wire(k, (XH - 1.8, y, UZ + 4.6), (UX - 20, y, wz(UX - 20, UX, UZ, False, y)), turn=0, r=0.07); A.wire(k, (XH - 1.8, y, UZ - 7.0), (UX - 21, y, wz(UX - 21, UX, UZ, True, y)), turn=0, r=0.07)
            # ash skid under each lower wing tip
            zz = lambda x: wz(x, LX, LZ, True, 106)
            with k.use(gx=1.0, mud=4, mz=34): k.pipe([(LX - 14, 106, zz(LX - 14) - 0.2), (LX - 22, 106, zz(LX - 22) - 1.4), (LX - 32, 106, zz(LX - 32) - 1.9), (LX - 42, 106, zz(LX - 38) - 2.0), (LX - 46, 106, zz(LX - 38) - 1.2)], 0.5, 'ash', sec=[(-0.75, -0.4), (0.75, -0.4), (0.75, 0.4), (-0.75, 0.4)], up=(0, 0, 1), steps=3, upto=2)
            k.rod((LX - 30, 106, zz(LX - 30) - 1.8), (LX - 27, 106, zz(LX - 27) + 0.4), 0.28, 'tube', n=6, upto=1)


def body(k):
    xs = np.unique(np.round(np.concatenate([[91.4, 89, 86, 80, 72, 64, 56, 52], CK0 - (CK0 - CK1) * (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, 19))), [36, 14, 4, -6, -16, -25, -34, -47, -60, -70, -80, -87.4]]), 3))[::-1]
    P = np.stack([np.column_stack([np.full(21, x), sec(x, float(ck_half(x)))]) for x in xs]); X = P[:, 0, 0]; at = lambda x: int(np.argmin(np.abs(X - x))); i52, i20 = at(52), at(CK1); t = A.STOL[k.lod] * 0.7; n = len(X) - 1
    a, b = 7, 11; J = sorted(set(A.thin(P.transpose(1, 0, 2), t, keep=(0, 5, 8, 11))) | {a, b}); i45, ib = at(45), at(56); I = A.thin(P, t, keep=(i52, i20, i45, ib)); cut = lambda idx, lo, hi: [q - lo for q in idx if lo <= q <= hi]          # column 11 is the upper longeron: cloth below it, above it the metal deck back to x 45, then ply under cloth; column 5: edge of the riveted belly sheet
    for m in (0, 1):
        with (k.mirror() if m else k.at()):
            s = A.Sheets(k); ad = lambda i0, i1, j0, j1, mat, **kw: s.add(P[i0:i1 + 1, j0:j1 + 1], mat, rows=cut(I, i0, i1), cols=cut(J, j0, j1), sa=46, flip=True, **kw)
            ad(0, ib, 0, 5, 'belly', wm=0.8, hm=0.8); ad(0, ib, 5, a, 'linen'); ad(ib, n, 0, a, 'linen', wm=0.7, hm=0.7); ad(0, i52, a, b, 'linen'); ad(i52, n, a, b, 'linen'); ad(0, i45, b, 20, 'deck', wm=1.5, hm=1.5); ad(i45, i20, b, 20, 'linen', wm=1.3, hm=1.3); s.emit()
            with k.use(st=2, std=0.18, stx=CK1): s = A.Sheets(k); ad(i20, n, b, 20, 'linen'); s.emit()
            # the deck's lower edge is folded and stands off the cloth beside the cockpit; carburettor air intake below it, a rolled ring round a dark hole
            e = []
            for x, f in ((60.0, 0.0), (57.0, 0.55), (53.0, 1.0), (49.0, 1.0), (X[i45] - 0.2, 1.0), (X[i45] - 0.3, -0.45)): z = float(BF[4](x)); w = side(x, z - 0.3); e.append([(x, side(x, z + 2.2) + 0.02, z + 2.2), (x, w + 0.06 + 0.4 * f, z - 0.1), (x, w + 0.06 + 0.4 * f, z - 0.5), (x, w - 0.1, z - 0.5)])
            with k.use(td=1.2): A.skin(k, np.array(e), 'deck', flip=False, sa=35, upto=1)
            z = 65.0; y = side(71.7, z); k.torus(1.5, 0.28, 'deck', axis='y', c=(71.7, y + 0.04, z), n=20, m=6, upto=1); k.turn([(y + 0.10, 0), (y + 0.10, 1.42)][::-1], 'void', 16, axis='y', c=(71.7, 0, z), upto=1, share='intake')
    k.box(-88.0, -1.1, 59.9, -87.2, 1.1, 77.0, 'tube', bev=0.1, axis='z')
    # firewall: the first section closed by a plate, and a ring from there to the cowling, so that no sky shows through the slit
    q = P[0][J][:, 1:]; s = A.Sheets(k); flat(s, np.vstack([q, q[::-1][1:-1] * [-1, 1]]), (), 91.4, 'cowlin', (-21, 45, 21, 85))
    with k.use(td=0.8): s.emit()
    k.turn([(91.36, 21.25), (91.36, 19.6), (91.42, 19.6), (91.42, 21.25), (91.36, 21.25)], 'cowlin', 40, c=(0, 0, TZ), a0=-33.0, a1=213.0, upto=2)          # closed: seen from in front and from behind
    # drain pipe with its flange under the nose, to starboard on the period front view
    k.rod((89.6, -7.6, 46.4), (89.6, -10.4, 41.6), 0.75, 'tube', n=9, upto=1); k.rod((89.6, -10.2, 41.95), (89.6, -10.6, 41.3), 1.35, 'tube', n=10, upto=1)
    # tank fillers, stirrup, handles, inspection covers
    for y, r in ((5.6, 1.7), (-6.2, 1.3)): z = top(76, y); k.turn([(z - 0.4, r), (z + 0.7, r), (z + 0.9, r * 0.8), (z + 1.0, 0)], 'brass', 16, axis='z', c=(76, y, 0), upto=1)
    y = side(17, 50); k.pipe([(20.4, y - 1.6, 46.0), (20.4, y + 1.2, 43.8), (20.2, y + 1.6, 41.6), (15.8, y + 1.6, 41.6), (15.6, y + 1.2, 43.8), (15.6, y - 1.6, 46.0)], 0.35, 'tube', n=7, steps=2, upto=1)
    for m in (0, 1):
        with (k.mirror() if m else k.at()): z = 54.6; k.pipe([(-38.5, side(-38.5, 56) - 0.3, 54.6), (-40, side(-40, 56) + 1.0, 52.6), (-43, side(-43, 56) + 1.3, 51.6), (-46, side(-46, 56) + 1.0, 52.6), (-47.5, side(-47.5, 57) - 0.3, 55.0)], 0.32, 'tube', n=7, steps=2, upto=1)


def flat(s, out, holes, x, mat, box, back=False):
    """a flat sheet across x in the Sheets piece s: outline (convex, if there are no openings) and openings in (y, z), box = (y0, z0, y1, z1) of its chart; it faces +x, or -x with back"""
    p = np.array(G.pierced(out, holes, 0.006) if len(holes) else out, float); b = np.array(box, float); i = np.arange(1, len(p) - 1); F = np.array(geo.ear_clip(p), int).reshape(-1, 3) if len(holes) else np.column_stack([0 * i, i, i + 1]); c = s.pc.chart(*(b[2:] - b[:2]), mat)
    s.pc.put(np.column_stack([np.full(len(p), x), p]), (p - b[:2]) / (b[2:] - b[:2]), F[:, ::-1] if back else F, c, 60.0)


def cowl(k):
    """horse-shoe cowling: a flat front with two cooling holes rolled over into the drum with one radius, cut away underneath. The mouth is open down to
    the drum's own cut: a straight edge below the shaft, and from its corners only a narrow lip on both sides (Fokker's front view, photograph of 1918)"""
    R, q, X0, XR, H = 21.35, 7.0, 105.0, 91.3, 5.8; RP = R - q; a0 = math.radians(57)          # a0: half angle of the open bottom; q: radius of the nose; RP: where the flat front ends; H: mouth's edge under the shaft
    pt = lambda ph, ps, o=0.0: np.array([X0 - q + (q - o) * math.cos(ps), (RP + (q - o) * math.sin(ps)) * math.sin(ph), TZ - (RP + (q - o) * math.sin(ps)) * math.cos(ph)]); rear = lambda ph, o=0.0: np.array([XR, (R - o) * math.sin(ph), TZ - (R - o) * math.cos(ph)])          # ph: angle from straight down; ps: 0 front .. 90 degrees drum
    o = G.rounded([(0, H), (17.5, H), (19.4 * math.sin(a0), 19.4 * math.cos(a0))], [0, 2.0, 0], 7)[1:]; m = int(np.argmax(o[:, 0] / o[:, 1])); y0 = math.sqrt(RP ** 2 - H ** 2)          # (y, depth) along the mouth: rounded corner, then the lip down to the cut
    pol = lambda p: [(math.atan2(y, h), math.asin(np.clip((math.hypot(y, h) - RP) / q, 0, 1))) for y, h in p]; up, dn = pol([(y0, H), (y0 * 0.5 + o[0, 0] * 0.5, H), *o[:m + 1]]), pol(o[m:]); pk, sk = dn[0]; n = 48; up, dn = [w for w in up if pk - w[0] > 0.02] + dn[:1], dn[:1] + [w for w in dn if pk - w[0] > 0.02]          # round the corner two points may lie on nearly the same radius: they would make faces without width
    ph = np.linspace(pk, 2 * math.pi - pk, n + 1); lo, hi = np.linspace(0, 1, 4), np.linspace(0, 1, 6); L = k.lod; HN = (32, 18, 8, 6)[L]          # HN: sides of the two cooling holes and of their rims, corner on corner
    I = ([0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [0, 2, 3, 5, 6, 8, 9], [0, 3, 5, 6, 8, 9], [0, 3, 6, 8, 9])[L]; J = list(range(0, n + 1, (1, 2, 4, 6)[L])); JU, JD = ([sorted({*range(0, len(w), (1, 3, 99, 99)[L]), len(w) - 1}) for w in (up, dn)])
    def sheets(o, mat, **kw):          # three fields that share their edges: above the corners, the wedge between flat front and mouth, the lip
        s = A.Sheets(k); b = o > 0
        s.add(np.stack([[pt(a, sk * f, o) for a in ph] for f in lo] + [[pt(a, sk + (math.pi / 2 - sk) * f, o) for a in ph] for f in hi[1:]] + [[rear(a, o) for a in ph]]), mat, rows=I, cols=J, flip=not b, sa=60, **kw)
        U = np.stack([[pt(a, p * f, o) for a, p in up] for f in lo]); D = np.stack([[pt(a, p + (math.pi / 2 - p) * f, o) for a, p in dn] for f in hi] + [[rear(a, o) for a, _ in dn]])
        for g in ([1, 1, 1], [1, -1, 1]): w = b != (g[1] < 0); s.add(U * g, mat, rows=[i for i in I if i < 4], cols=JU, flip=not w, sa=60, **kw); s.add(D * g, mat, rows=[i - 3 for i in I if i > 2], cols=JD, flip=w, sa=60, **kw)
        e = np.array([pt(a, 0, o)[1:] - [0, TZ] for a in ph[J]] + [U[0, i, 1:] * [-1, 1] - [0, TZ] for i in JU[::-1][1:]] + [U[0, i, 1:] - [0, TZ] for i in JU[:-1]])
        flat(s, e + [0, TZ], [G.ring(3.0, HN, c=(y, TZ + 6.4)) for y in (7.6, -7.6)] + [G.ring(4.2, (18, 12, 8, 6)[L], c=(0, TZ))], X0 - o, mat, (-RP, TZ - RP, RP, TZ + RP), back=b); s.emit(); return U, D
    sheets(0.0, 'panel')
    with k.use(td=0.45, oil=0.8): sheets(0.14, 'cowlin')
    # rolled rim all round the mouth and along both cuts, another round the drum's rear edge
    o = 0.10; w = [rear(a0, o), *[pt(a0, p, o) for p in np.linspace(math.pi / 2, dn[-1][1], 5)], *[pt(a, p, o) for a, p in dn[::-1][1:]], *[pt(a, p, o) for a, p in up[::-1][1:]]]
    k.pipe(np.array(w + [p * [1, -1, 1] for p in w[::-1]]), 0.3, 'panel', n=8, steps=1, upto=2); k.pipe([rear(a, 0.02) + [0.3, 0, 0] for a in np.linspace(a0, 2 * math.pi - a0, 41)], 0.3, 'panel', n=6, steps=1, upto=2)
    for y in (7.6, -7.6): k.torus(3.0, 0.2, 'panel', axis='x', c=(X0, y, TZ + 6.4), n=HN / (G.SIDE[L] * k.q), m=6, upto=1)
    k.torus(4.2, 0.16, 'panel', axis='x', c=(X0 - 0.07, 0, TZ), n=26, m=5, upto=1)


def tail(k):
    rise = lambda c: 0.12 + 0.62 * np.sqrt(np.clip(c, 0, 1)) - 0.10 * c; fall = lambda c: 0.70 * (1 - c) ** 0.8; e = lambda u: math.sqrt(max(1 - u ** 6, 0)) * 0.9 + 0.1
    TE = -100.2; le = lambda y: float(np.interp(y, [0, 9.5, 40.2], [-34.2, -34.6, -70.0]))
    ie = lambda y: float(np.interp(y, [3.6, 12, 18, 22, 60], [XE - 2.0, XE - 9.5, TE + 2.6, TE, TE]))
    for m in (0, 1):
        with (k.mirror() if m else k.at()):
            A.slab(k, np.array([0, 5, 9.5, 17, 24.5, 32, 40.0]), le, lambda y: XE, tz, rise, lambda u: 1.0, 'linen', rp=7.6, r0=1.7, share=('tp', m))
            with k.use(ctl='elev'):
                A.slab(k, np.array([3.8, 7.5, 12, 15, 18, 22, 28, 34, 40.10]), lambda y: XE - 0.10, ie, tz, fall, lambda u: 1.0, 'linen', rp=7.6, r0=1.7, share=('el', m))
                fr = lambda y: float(np.interp(y, [40.10, 48.4, 50.6, 52.0, 52.6], [-71.0, -80.2, -84.2, -88.4, -92.0])); bk = lambda y: float(np.interp(y, [40, 45.5, 48.6, 50.7, 52.0, 52.6], [TE, TE, TE + 0.9, TE + 2.6, TE + 5.2, TE + 7.8]))
                A.slab(k, np.array([40.10, 43.5, 46, 48.4, 50.2, 51.5, 52.6]), fr, bk, tz, lambda c: 0.15 + 0.75 * np.sin(np.pi * np.clip(c, 0, 1)) ** 0.7, e, 'linen', rp=7.6, r0=1.7, share=('eh', m))
                for s_ in (1, -1): k.ext(G.rounded([(XE - 0.8, tz(XE) + s_ * 0.5), (XE - 3.4, tz(XE) + s_ * 0.5), (XE - 2.0, tz(XE) + s_ * 5.6), (XE - 1.3, tz(XE) + s_ * 5.6)], 0.25, 2), 11.8, 12.1, 'tube', 'y', bev=0.04, upto=1, share=('hn', s_))
            for y in (9, 24, 38): k.box(XE - 1.2, y - 0.4, float(tz(XE)) - 0.8, XE + 1.0, y + 0.4, float(tz(XE)) + 0.8, 'tube', bev=0.12, axis='x', upto=1, share='hg')
            A.wire(k, (XE - 1.6, 12, float(tz(XE)) + 5.2), (-46, 7.0, top(-46, 7.0) + 0.1), turn=0, r=0.07); A.wire(k, (XE - 1.6, 12, float(tz(XE)) - 5.2), (-40, side(-40, 60), 60.5), turn=0, r=0.07)
            A.wire(k, (XR - 0.8, 4.4, 67.0), (-30, side(-30, 62), 63.0), turn=0, r=0.07)
            with k.use(gy=1, gx=0): A.strut(k, (-79.0, side(-79, 60.4) - 0.3, 60.2), (-78.0, 30.0, float(tz(-78)) - 0.5), 1.9, 0.8, 'rstrut', st=3, n=8, share='ts')
            with k.use(ctl='rudder'): k.ext(G.rounded([(XR - 0.6, 66.8), (XR - 2.6, 66.8), (XR - 2.6, 67.1), (XR - 0.6, 67.1)], 0.1, 1), 0.4, 4.6, 'tube', 'y', bev=0.04, upto=1, share='rh')
    # rudder: Fokker's comma, balanced ahead of its post
    zs = np.array([58.2, 58.7, 60.2, 62.8, 66.6, 71, 75.5, 77.6, 80, 84, 88, 90.6, 92.2, 93.0]); xb = A.curve(zs, [-91.5, -95.8, -100.6, -105.4, -109.8, -113.2, -115.5, -116.1, -116.4, -115.7, -112.4, -108.2, -103.4, -98.8]); xf = A.curve(zs, [XR - 0.5, XR - 0.5, XR - 0.5, XR - 0.5, XR - 0.5, XR - 0.5, XR - 0.4, -85.0, -82.4, -82.0, -84.4, -87.6, -91.2, -95.0])
    zs = np.unique(np.concatenate([[58.2, 58.5, 59.2], np.linspace(60.2, 76, 10), np.linspace(76.5, 88, 13), [89.4, 90.6, 91.5, 92.2, 92.7, 93.0]]))
    A.slab(k, zs, lambda z: float(xf(z)), lambda z: float(xb(z)), 0, lambda c: 0.12 + 0.68 * np.sin(np.pi * np.clip(c, 0, 1) ** 0.7) ** 0.6, e, 'linen2', axis=2, rp=9.0, r0=77.0, ctl='rudder', td=1.0, share='rd')
    for z in (62, 69.5, 76): k.box(XR - 1.6, -0.9, z - 0.4, XR + 1.4, 0.9, z + 0.4, 'tube', bev=0.12, axis='x', upto=1, share='rg')
    # tail skid: ash, steel shoe
    with k.use(gx=0.8, gz=0.6, mud=5, mz=48): k.pipe([(-73.5, 0, 63.5), (-80, 0, 58.6), (-87, 0, 53.2), (-90.5, 0, 50.7)], 0.9, 'ash', sec=[(-1.0, -0.75), (1.0, -0.75), (1.0, 0.75), (-1.0, 0.75)], up=(0, 0, 1), steps=2)
    with k.use(mud=8, mz=48): k.pipe([(-86.8, 0, 52.4), (-89.6, 0, 50.2), (-92.4, 0, 49.9), (-94.4, 0, 51.0)], 0.4, 'steel', sec=[(-1.15, -0.25), (1.15, -0.25), (1.15, 0.25), (-1.15, 0.25)], up=(0, 0, 1), steps=2, upto=2)


def gear(k):
    wx, wz_, R = 78.1, 14.2, 14.2
    # the little wing round the axle: 0.8 m chord, its own thick section, reaching to the wheels
    c_ = np.array([0, .01, .04, .1, .2, .29, .45, .65, .85, 1.0]); up_ = np.array([.05, .085, .118, .150, .180, .190, .172, .118, .055, .002]); lo_ = np.array([.05, .02, .006, .001, .007, .009, .010, .010, .006, .0]); C = 32.0; x0 = wx + 0.30 * C; z0 = wz_ - 2.2; ztop = lambda x: z0 + float(np.interp((x0 - x) / C, c_, up_)) * C
    for m in (0, 1):
        with (k.mirror() if m else k.at()):
            # the legs stand on the axle wing's upper face near its ends; the rear one ends under the lower wing's front spar, not through it
            f, r = np.array([89.2, 13.6, 48.4]), np.array([62.6, 15.4, wz(62.6, LX, LZ, True, 15.4) + 0.2]); g1, g2 = (np.array([wx + d, 25.0, ztop(wx + d) - 0.5]) for d in (1.9, -1.7))
            with k.use(mud=9.0, wear=1.0): A.strut(k, g1, f, 2.2, 0.95, 'red', st=3, n=10, taper=1.0, share='g1'); A.strut(k, g2, r, 2.2, 0.95, 'red', st=3, n=10, taper=1.0, share='g2')
            A.fitting(k, f + [0, 0.3, 0], (0, 1, -0.3), (1, 0, 0), 2.8, 2.0, 0.3, 'tube'); A.fitting(k, r - [0, 0, 0.2], (0, 0, -1), (1, 0, 0), 3.4, 2.2, 0.35, 'tube')
            with k.use(mud=9.0): A.fitting(k, (wx + 0.1, 24.9, ztop(wx) - 0.02), (0, 0, 1), (1, 0, 0), 6.4, 2.4, 0.3, 'tube')
            with k.use(mud=5.0, cx=wx, cz=wz_): A.wheel(k, 32.4, R, 3.4, wx, wz_, cone=(2.2, 2.9), share='whl', n=86)
            with k.at((wx - 5.0, 34.5, wz_ + 5.6)): k.turn([(-0.5, 0), (-0.5, 0.9), (0.05, 0.9), (0.05, 0.7), (-0.3, 0.65), (-0.3, 0)], 'tube', 14, axis='y', upto=1, share='valve')
            A.wire(k, (wx + 3.0, 23.6, ztop(wx + 3.0) + 0.3), (88.6, -13.0, 47.8), r=0.1)
    with k.use(mud=9.0): k.rod((wx, -36.0, wz_), (wx, 36.0, wz_), 0.85, 'steel', n=12)
    row = lambda y: np.column_stack([x0 - np.concatenate([c_, c_[::-1][1:]]) * C, np.full(19, y), z0 + np.concatenate([up_, lo_[::-1][1:]]) * C]); rim = lambda y, f: A.middle(row(y)) + (row(y) - A.middle(row(y))) * f          # the ends close on the middle line
    with k.use(mud=3.0, ra=1, rp=9.6, r0=0): A.skin(k, np.stack([rim(y, f) for y, f in ((-29.2, 0.0), (-29.16, 0.86), (-28.90, 0.95), (-28.4, 1.0), (0, 1.0), (28.4, 1.0), (28.90, 0.95), (29.16, 0.86), (29.2, 0.0))]), 'coverc', flip=True, sa=62, even=True, keep_i=(1, -2))


NA, NX, SW, SL = 10, 8, 0.29, 1.08          # slots of the gun's jacket: rows round it, slots a row, half width, half length (u)


def slotted(k, x0, x1, r, th=0.28):
    """air jacket with long staggered slots: real openings over a black lining on the upper six rows at LOD0, painted on the rest (material 'jacket')"""
    pc = G.Piece(); w = 2 * math.pi * r; c = pc.chart(w, x1 - x0, 'jacket'); L = x1 - x0; p = L / NX; pt = lambda a, x, q: np.column_stack([x0 + np.asarray(x), q * np.sin(np.asarray(a) / r), q * np.cos(np.asarray(a) / r)]); d = w / NA          # a: arc from the top line, 0 .. w; a row's middle at (i + 0.5) d
    def put(a, x, F, q=r, a2=None, x2=None, **kw): a2, x2 = a if a2 is None else a2, x if x2 is None else x2; pc.put(pt(a, x, q), np.column_stack([np.clip(np.asarray(a2) / w, 0, 1), np.asarray(x2) / L]), F, c, 50.0, **kw)
    if k.lod:
        n = k.sides(r, 16); u = np.linspace(0, w, n + 1); i = np.arange(n); put(np.tile(u, 2), np.repeat([0, L], n + 1), np.vstack([np.column_stack([i, i + n + 2, i + 1]), np.column_stack([i, i + n + 1, i + n + 2])]))
    else:
        for i in range(NA):
            m = (i + 0.5) * d; o = 0.5 * (i % 2); cut = np.arange(0, NX + 0.01, 0.5) * p
            if not (i < 3 or i >= NA - 3): put(np.repeat([i * d, m, (i + 1) * d], len(cut)), np.tile(cut, 3), np.vstack([[(q * len(cut) + j, (q + 1) * len(cut) + j + 1, (q + 1) * len(cut) + j), (q * len(cut) + j, q * len(cut) + j + 1, (q + 1) * len(cut) + j + 1)] for q in (0, 1) for j in range(len(cut) - 1)])); continue
            for j in range(NX - (i % 2)):
                e = (j + 0.5 + o) * p; A_ = np.array([-1, -1, -1, 1, 1, 1]) * d / 2 + m; X_ = np.array([-1, 0, 1, 1, 0, -1]) * p / 2 + e; ah = np.array([-1, -1, 0, 1, 1, 0]) * SW + m; xh = np.array([-(SL - 0.25), SL - 0.25, SL, SL - 0.25, -(SL - 0.25), -SL]) + e
                F = [(0, 7, 6), (0, 1, 7), (1, 2, 7), (2, 8, 7), (2, 3, 8), (3, 9, 8), (3, 4, 9), (4, 10, 9), (4, 5, 10), (5, 11, 10), (5, 0, 11), (0, 6, 11)]; put(np.r_[A_, ah], np.r_[X_, xh], F)
                g = np.arange(6); h = (g + 1) % 6; s_ = 0.7; V = np.vstack([pt(ah, xh, r), pt(ah, xh, r - th)]); T = np.vstack([np.column_stack([ah / w, xh / L]), np.column_stack([(m + (ah - m) * s_) / w, (e + (xh - e) * s_) / L])]); pc.put(V, T, np.vstack([np.column_stack([g, h, h + 6]), np.column_stack([g, h + 6, g + 6])]), c, 40.0)
            for x in ((0.0, L - p / 2) if i % 2 else ()): put([i * d, i * d, (i + 1) * d, (i + 1) * d], [x, x + p / 2, x + p / 2, x], [(0, 1, 2), (0, 2, 3)])          # the shifted rows start and end with plain sheet
    k.emit(pc, None, 'jk'); k.turn([(x0, r - th - 0.03), (x1, r - th - 0.03)], 'void', 12, upto=0, share='jl')


def chute(k, y, sd, path, window):
    """belt chute on one side (sd) of the gun at y: a flat box 4.6 u wide bent over in an arch down to the deck, with folded edges; path: (distance from the gun, z).
    window: the opening through which the last rounds are seen"""
    q = [(62.7, y + sd * a, z) for a, z in path]; q.append((62.7, q[-1][1], top(62.7, q[-1][1]) - 0.5)); sg = sd; h = 0.42
    sec = [(sg * a, b) for a, b in ((-h, -2.3), (h + 0.16, -2.3), (h + 0.16, -2.05), (h, -1.95), (h, 1.75), (h + 0.16, 1.85), (h + 0.10, 2.15), (h - 0.2, 2.3), (-h, 2.3))]
    k.pipe(q, 1.0, 'deck', sec=sec, up=(1, 0, 0), steps=3, upto=2, sa=40, share=('chute', sd, window))
    if window:          # dark opening with five rounds and a frame, laid on the box
        c = G.smooth_path(q[:4], 12); d = np.linalg.norm(np.diff(c, axis=0), axis=1); a = np.r_[0, np.cumsum(d)]; on = lambda t, o: (lambda i: (np.interp(t, a, c[:, 1]) + o * i[1], np.interp(t, a, c[:, 2]) + o * i[2]))((lambda v: np.cross([sd, 0, 0], v / np.linalg.norm(v)))(np.array([0, np.interp(t + .1, a, c[:, 1]) - np.interp(t - .1, a, c[:, 1]), np.interp(t + .1, a, c[:, 2]) - np.interp(t - .1, a, c[:, 2])])))
        t0, t1 = 0.95, 3.95; w = np.linspace(t0, t1, 7); e = [on(t, h + 0.02) for t in w]; P = np.array([[(61.75, *g), (63.75, *g)] for g in e]); A.skin(k, P, 'void', flip=sd < 0, upto=0, share=('win', sd))
        for t in np.arange(t0 + 0.3, t1, 0.6): g = on(t, h + 0.02); [k.turn([(u, r) for u, r in pr], mt, 6, c=(61.75, *g), upto=0, share=(mt, 'bel')) for mt, pr in (('case', ((0.03, 0.0), (0.03, 0.235), (0.95, 0.225), (1.15, 0.165))), ('copper', ((1.15, 0.155), (1.6, 0.12), (1.95, 0.02))))]
        k.pipe([(61.7, *on(t0, h + 0.1)), *[(61.7, *on(t, h + 0.1)) for t in w[1:-1]], (61.7, *on(t1, h + 0.1)), (63.8, *on(t1, h + 0.1)), *[(63.8, *on(t, h + 0.1)) for t in w[1:-1][::-1]], (63.8, *on(t0, h + 0.1)), (61.7, *on(t0, h + 0.1))], 0.11, 'deck', n=6, steps=1, upto=0, share=('wfr', sd))


def gun(k, y):
    """7.92 mm LMG 08/15 with its slotted air jacket; bore on z 86.3. Both guns are of the same hand: crank and full belt to starboard, spring box and empty belt to port"""
    with k.at((0, y, 86.3)), k.use(td=2.0, wear=1.1, oil=0.5, rust=0.12):
        k.turn([(97.4, 0), (97.4, 1.15), (96.6, 1.35), (94.8, 1.35), (94.8, 0.9), (93.0, 0.9), (93.0, 1.6), (92.4, 1.85), (91.6, 1.98), (91.0, 1.98), (91.0, 1.90)], 'gun', 18, share='mz'); k.turn([(97.5, 0.42), (97.5, 0)], 'void', 10, upto=1, share='bo')
        slotted(k, 68.0, 91.6, 1.92); k.turn([(66.6, 1.5), (66.6, 2.05), (68.4, 2.05), (68.5, 1.92)], 'gun', 18, share='jr')
        k.ext([(47.2, -5.0), (52.6, -5.0), (53.4, -3.9), (60.0, -3.9), (60.6, -3.0), (66.8, -3.0), (66.8, 1.35), (47.2, 1.35)], -1.25, 1.25, 'recv', 'y', bev=0.12, share='rc'); k.box(47.8, -1.1, 1.3, 58.4, 1.1, 1.85, 'recv', bev=0.18, corner=0.3, axis='x', share='tc'); k.box(58.8, -1.3, 1.3, 65.6, 1.3, 2.0, 'recv', bev=0.18, corner=0.3, axis='x', share='fc')
        k.box(60.6, -1.9, -1.7, 64.8, 1.9, 0.9, 'gun', bev=0.15, axis='y', share='fb')          # feed block
        k.box(49.0, 1.2, -2.2, 60.0, 2.1, 0.2, 'recv', bev=0.22, corner=0.35, axis='x', upto=2, share='sb')          # box of the recoil spring, port side
        k.rod((51.0, -1.2, -0.4), (51.0, -2.0, -0.4), 0.75, 'steel', n=12, bev=0.1, upto=1, share='ck'); k.ext(G.rounded([(47.2, -0.95), (51.4, -0.8), (51.4, 0.0), (47.2, 0.15)], 0.3, 2), -2.35, -1.95, 'gun', 'y', bev=0.08, upto=1, share='cl'); k.turn([(-5.0, 0), (-5.0, 0.42), (-4.7, 0.58), (-4.2, 0.55), (-3.6, 0.38), (-2.6, 0.42), (-2.3, 0.30)], 'board', 10, axis='y', c=(47.8, 0, -0.4), upto=1, share='ch')          # crank and its wooden handle
        k.box(46.5, -1.15, -4.7, 47.3, 1.15, 0.9, 'gun', bev=0.12, axis='x', share='bp'); k.box(47.5, -0.45, 1.8, 48.4, 0.45, 2.3, 'gun', bev=0.12, axis='x', upto=1, share='lk')          # back plate, catch of the lock cover
        # sight block with its notched leaf, ring sight on the muzzle end
        k.box(56.6, -0.75, 1.8, 58.2, 0.75, 2.35, 'gun', bev=0.1, axis='x', upto=1, share='rs'); k.ext([(-0.62, 2.3), (0.62, 2.3), (0.62, 3.3), (0.16, 3.3), (0, 3.05), (-0.16, 3.3), (-0.62, 3.3)], 56.75, 57.0, 'gun', 'x', bev=0.03, upto=1, share='rl')
        k.box(88.8, -0.3, 1.8, 89.6, 0.3, 2.35, 'black', bev=0.08, axis='z', upto=1, share='fp'); k.torus(1.25, 0.09, 'black', axis='x', c=(89.2, 0, 3.5), n=24, m=5, upto=1, share='fr')
        for a in (0, 90, 180, 270): q = math.radians(a); k.rod((89.2, 0.30 * math.cos(q), 3.5 + 0.30 * math.sin(q)), (89.2, 1.2 * math.cos(q), 3.5 + 1.2 * math.sin(q)), 0.05, 'black', n=4, upto=0, caps=False)
        k.torus(0.30, 0.05, 'black', axis='x', c=(89.2, 0, 3.5), n=10, m=4, upto=0, share='fi')
    with k.at((0, y, 86.3)), k.use(td=1.8, wear=1.2, hand=0.5):          # leather pad over the butt, tied on with cord
        k.ext(G.rounded([(-1.6, -3.7), (1.6, -3.7), (1.6, 0.8), (-1.6, 0.8)], 0.7, 3), 44.7, 46.7, 'hide', 'x', bev=0.55, upto=2, share='bpad')
        for z in (-2.6, -0.3): k.pipe([(46.75, -1.3, z), (45.9, -1.67, z), (45.2, -1.62, z), (44.72, -1.1, z), (44.66, 0, z), (44.72, 1.1, z), (45.2, 1.62, z), (45.9, 1.67, z), (46.75, 1.3, z)], 0.10, 'webbing', n=5, steps=1, upto=0, share='bcrd')
    with k.use(td=1.4, wear=1.0):
        for x in (55.0, 82.0): k.box(x - 0.6, y - 1.7, 80.0, x + 0.6, y + 1.7, 84.6 if x > 70 else 82.6, 'tube', bev=0.12, axis='z', upto=2)
    # belts: full ones come up to starboard, with a window; empty ones go down under a plain fairing to port. Between the guns both are narrower
    wide, slim = ((1.5, 87.3), (2.7, 87.5), (4.1, 86.7), (4.9, 85.1), (5.2, 82.8)), ((1.5, 87.1), (2.2, 87.2), (2.9, 86.7), (3.3, 85.6), (3.45, 84.2))
    with k.use(td=1.3): chute(k, y, 1, wide if y > 0 else slim, False); chute(k, y, -1, slim if y > 0 else wide, y < 0)


def guns(k):
    for y in (GY, -GY): gun(k, y)
    # Bowden cables from the stick's triggers up to the guns
    for s_ in (1, -1): k.pipe([(46.9, s_ * GY * 0.86, 82.0), (45.8, s_ * GY * 0.8, 80.2), (44.0, s_ * GY * 0.45, 74.5), (41.9, s_ * 0.95, 68.4), (41.2, s_ * 0.8, 66.2)], 0.12, 'black', n=6, steps=3, upto=1, share='tr')


def cockpit(k, art):
    # coaming: a leather roll laced round the back and the sides of the opening; it ends beside the guns' butts, and in front of them the deck has a plain rolled edge
    u = np.linspace(0, 1, 31); xs = CK0 - (CK0 - CK1) * (0.5 - 0.5 * np.cos(np.pi * u)); h = np.array([(x, float(ck_half(x)), top(x, float(ck_half(x))) + 0.15) for x in xs]); h[0, 1] = h[-1, 1] = 0.0; i = int(np.argmin(np.abs(xs - 44.6))); pts = np.vstack([h[i:], h[i:-1][::-1] * [1, -1, 1]])
    w = np.arange(len(pts)); sc = 1.0 + 0.05 * np.sin(w * 1.7) * np.sin(w * 0.41 + 1) + 0.025 * np.sin(w * 2.9); sc[[0, -1]] = 0.62; sc[[1, -2]] = 0.93
    with k.use(td=2.2, hand=0.6, wear=1.0): k.pipe(pts, 0.92, 'pad', n=12, steps=1, caps=True, sa=80, scale=list(sc))
    q = np.vstack([h[1:i + 1][::-1], h[:1], h[1:i + 1] * [1, -1, 1]]); k.pipe(q - [0, 0, 0.26], 0.32, 'deck', n=7, steps=1, upto=1)
    XS = np.concatenate([[56.0, 53], CK0 - (CK0 - CK1) * (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, 13))), [17.0]]); P = np.stack([np.column_stack([np.full(21, x), sec(x, float(ck_half(x)), -0.35)]) for x in XS])
    for m in (0, 1):
        with (k.mirror() if m else k.at()), k.use(td=1.05, ra=2, rp=14.0, r0=46.4): A.skin(k, P, 'inner', flip=False, sa=60, upto=2)
    with k.use(td=0.7, gy=1.0, gx=0.0, seed=5.0):
        k.box(17.0, -12.6, 46.8, 56.0, 12.6, 47.5, 'ply', bev=0.05, axis='x', upto=2); s = sec(17.4, 0, -0.4); k.ext(np.vstack([s, s[::-1][1:-1] * [-1, 1]]), 17.0, 17.4, 'inner', 'x', bev=0, upto=2); [k.rod((18.2, s_ * 12.4, 47.5), (18.2, s_ * 12.4, 72.0), 0.45, 'tube', n=7, upto=1, share='scp') for s_ in (1, -1)]; [k.rod((17.6, s_ * 11.6, z), (18.0, s_ * 12.1, z + 0.7), 0.10, 'webbing', n=4, upto=0, share='scr') for s_ in (1, -1) for z in np.arange(50.0, 71.0, 1.9)]; s = sec(55.8, 0, -0.4); k.ext(np.vstack([s, s[::-1][1:-1] * [-1, 1]]), 55.8, 56.2, 'ply', 'x', bev=0, upto=2)
    # welded steel frame with its wires
    for m in (0, 1):
        with (k.mirror() if m else k.at()), k.use(td=0.9, wear=0.9):
            y = lambda x, z: side(x, z) - 1.25
            for z in (71.8, 48.6): k.pipe([(55.8, y(55, z), z), (40, y(40, z), z), (17.4, y(18, z), z)], 0.55, 'tube', n=8, steps=2, upto=1)
            for x in (50.5, 23.5): k.rod((x, y(x, 60), 48.4), (x, y(x, 60), 72.0), 0.5, 'tube', n=8, upto=1)
            A.wire(k, (50, y(50, 60) - 0.3, 49.5), (24, y(24, 60) - 0.3, 71), r=0.07, turn=1, upto=1); A.wire(k, (50, y(50, 60) - 0.3, 71), (24, y(24, 60) - 0.3, 49.5), r=0.07, turn=0, upto=1)
    k.rod((50.5, -13.0, 72.6), (50.5, 13.0, 72.6), 0.5, 'tube', n=8, upto=1)
    with k.use(td=0.9, wear=1.0):          # ammunition box and fuel tank ahead of the pilot
        k.box(51.4, -7.6, 60.0, 55.6, 7.6, 77.6, 'cowlin', bev=0.3, corner=0.6, axis='y', upto=2); [k.box(51.15, y - 0.45, 60.0, 51.45, y + 0.45, 77.4, 'tube', bev=0.05, axis='z', upto=0) for y in (-5.2, 5.2)]
    def dial(p, r, i, tilt=0.0, bz='brass', deep=0.8):
        with k.at(p, geo.rot('y', tilt)):
            with k.use(td=4.5, dial=i): k.turn([(-deep + 0.18, 0), (-deep + 0.18, r * 0.90)], 'dial', 30, upto=2)
            with k.use(td=1.8): k.turn([(-deep + 0.2, r * 0.88), (-deep, r * 0.93), (-deep + 0.1, r * 1.10), (0.5, r * 1.10), (0.6, 0)], bz, 32, upto=1)
    art.dials[:] = [T.dial_img('UMDR.', 0, 1600, 200, 0, val=0.75, unit='MIN'), T.compass_img(), T.dial_img('BENZIN', 0, 72, 12, 0, a0=-110, a1=110, val=0.70, unit='LITER'), T.dial_img('HOHE', 0, 8, 1, 0, a0=0, a1=342, val=0.06, unit='KM')]
    # no instrument board in a Dr.I: each instrument hangs where there was room, the fuel gauge on its tank between the guns, the altimeter on springs
    dial((49.6, 0.0, 76.6), 2.1, 1, bz='black'); dial((54.6, 0.0, 84.9), 1.5, 3, -8); dial((48.4, -8.8, 73.2), 1.7, 4, -10, 'cowlin'); k.rod((55.0, 0, 81.5), (55.0, 0, 83.4), 0.5, 'brass', n=9, upto=1); [k.pipe([(48.6, -8.8 + a * 1.75, 73.2 + b * 1.2), (49.6, -8.8 + a * 3.4, 73.2 + b * 2.9)], 0.24, 'spring', n=7, steps=1, upto=1, share='altsp') for a in (1, -1) for b in (1, -1)]
    with k.use(td=1.2): k.box(49.6, -1.2, 72.6, 50.4, 1.2, 75.2, 'tube', bev=0.1, axis='z', upto=1); k.box(49.4, -12.6, 75.6, 50.0, -5.0, 76.1, 'tube', bev=0.1, axis='y', upto=1); k.box(49.4, -12.4, 70.2, 50.0, -5.0, 70.7, 'tube', bev=0.1, axis='y', upto=1)
    with k.at((44.0, -8.6, 60.0), geo.rot('y', 40)):
        with k.use(td=1.8): k.turn([(-1.8, 0), (-1.8, 2.1), (1.4, 2.3), (1.8, 1.9), (1.8, 0)], 'brass', 22, upto=2)
        with k.use(td=4.0, dial=2): k.turn([(-1.82, 0), (-1.82, 1.9)], 'dial', 26, upto=1)
    with k.use(td=1.8):
        k.rod((49.8, -4.4, 73.6), (49.0, -4.4, 73.6), 1.0, 'black', n=14, bev=0.12, upto=1); k.box(48.5, -4.65, 72.7, 49.1, -4.15, 74.6, 'brass', bev=0.08, axis='z', upto=1)          # magneto switch
        # stick with its two hand grips and gun triggers
        with k.use(wear=1.2, hand=0.8): k.pipe([(42.5, 0, 48.6), (42.3, 0, 56), (40.6, 0, 64.4)], 0.55, 'tube', n=10, steps=3, upto=2)
        k.box(39.1, -0.9, 64.6, 41.1, 0.9, 67.0, 'tube', bev=0.25, corner=0.5, axis='z', upto=2); k.rod((39.7, -2.8, 66.0), (39.7, 2.8, 66.0), 0.36, 'tube', n=8, upto=1)
        for s_ in (1, -1):
            with k.at((39.62, s_ * 2.36, 66.0), geo.look_frame((-0.13, s_ * 0.05, 1.0))): k.turn([(-0.25, 0), (-0.2, 0.50), (0.3, 0.56), (1.4, 0.64), (2.6, 0.56), (3.2, 0.60), (3.5, 0.42), (3.6, 0)], 'board', 12, upto=2, share='grip')
            k.pipe([(40.9, s_ * 0.6, 66.6), (41.5, s_ * 0.9, 67.6), (41.3, s_ * 1.5, 68.9)], 0.16, 'tube', n=6, steps=2, upto=1, share='trg')
        # throttle and mixture levers to port, hand pump to starboard, rudder bar
        yy = side(42, 66) - 2.2; k.ext(G.rounded([(39.6, 63.6), (46.4, 63.6), (45.6, 67.0), (40.4, 67.0)], [0.4, 0.4, 1.8, 1.8], 3), yy - 0.3, yy + 0.3, 'brass', 'y', bev=0.08, upto=1)
        for a, d in ((66, -0.55), (104, -1.0)): q = math.radians(a); e = np.array([43 + 5.4 * math.cos(q), yy + d, 64.3 + 5.4 * math.sin(q)]); k.rod((43, yy + d, 64.3), e, 0.24, 'steel', n=7, upto=1); k.turn([(-0.7, 0), (-0.6, 0.5), (0, 0.7), (0.6, 0.5), (0.7, 0)], 'board', 10, axis='y', c=e, upto=1)
        yy = -(side(36, 60) - 2.4); k.rod((37.5, yy, 53), (36.4, yy, 63), 0.8, 'brass', n=12, bev=0.15, upto=1); k.rod((36.4, yy, 63), (36.0, yy, 66), 0.24, 'steel', n=7, upto=1); k.rod((36.0, yy - 0.9, 66), (36.0, yy + 0.9, 66), 0.45, 'board', n=9, bev=0.14, upto=1); k.pipe([(37.5, yy, 53.2), (40, yy + 0.5, 51.4), (47, yy + 0.4, 52.4), (52.5, yy + 0.45, 55.6), (54.6, yy + 0.5, 58.0), (55.8, yy + 0.5, 58.0)], 0.2, 'oldpipe', n=6, upto=1); k.turn([(55.66, 0), (55.66, 0.8), (55.8, 0.8)], 'brass', 12, c=(0, yy + 0.5, 58.0), upto=1); k.ext(G.ring(0.5, 6, c=(yy + 0.5, 58.0)), 55.18, 55.68, 'brass', 'x', bev=0.06, upto=1)
        with k.use(gx=0, gy=1, wear=1.3): k.box(51.0, -8.6, 49.6, 52.6, 8.6, 50.6, 'ash', bev=0.2, axis='y', upto=2); [k.pipe([(51.8, s_ * 8.2, 50.5), (52.0, s_ * 8.0, 53.0), (52.2, s_ * 5.8, 53.8), (52.0, s_ * 3.6, 53.0), (51.8, s_ * 3.4, 50.5)], 0.22, 'webbing', n=6, steps=2, upto=0) for s_ in (1, -1)]
    # seat: aluminium bucket with a cushion, belts
    z = 57.0
    with k.use(td=0.9, hand=0.9): k.ext(G.rounded([(23.0, -6.4), (34.2, -6.2), (35.0, -3.8), (35.0, 3.8), (34.2, 6.2), (23.0, 6.4)], [1.5, 1.5, 1.0, 1.0, 1.5, 1.5], 3), z - 1.2, z + 0.9, 'leather', 'z', bev=0.7, upto=2)
    th = np.linspace(-1.75, 1.75, 13); rim = lambda hh, g=0.0: np.column_stack([25.4 - (3.4 + g) * np.cos(th) + 1.0, (6.8 + g) * np.sin(th / 1.75 * 1.35), np.full(13, hh) - 4.4 * (np.abs(th) / 1.75) ** 3 * (hh > z + 2)])
    with k.use(td=0.8, wear=1.2): A.skin(k, np.stack([rim(z - 0.6), rim(z + 5), rim(z + 10.5)]), 'alu', sa=70, upto=2); A.skin(k, np.stack([rim(z - 0.6, 0.35), rim(z + 5, 0.35), rim(z + 10.5, 0.35)]), 'alu', flip=True, sa=70, upto=1); k.pipe(rim(z + 10.5, 0.17), 0.33, 'alu', n=7, steps=1, upto=1)
    [k.rod((x, -12.0, z - 1.8), (x, 12.0, z - 1.8), 0.5, 'tube', n=8, upto=1) for x in (25.0, 33.0)]
    with k.use(td=1.2, hand=0.5):
        for s_ in (1, -1):
            k.pipe([(26.0, s_ * 7.2, z - 0.4), (27.2, s_ * 6.0, z + 1.5), (28.8, s_ * 3.1, z + 1.35), (29.8, s_ * 0.9, z + 1.4)], 1.0, 'webbing', sec=[(-1.0, -0.12), (1.0, -0.12), (1.0, 0.12), (-1.0, 0.12)], up=(0, 0, 1), steps=3, upto=1); k.pipe([(22.0, s_ * 2.6, z + 11.2), (23.6, s_ * 2.7, z + 10.8), (24.0, s_ * 2.9, z + 6), (25.2, s_ * 3.0, z + 1.6)], 0.9, 'webbing', sec=[(-0.9, -0.1), (0.9, -0.1), (0.9, 0.1), (-0.9, 0.1)], up=(1, 0, 0.2), steps=3, upto=1)
        k.box(29.2, -1.2, z + 1.35, 31.4, 1.2, z + 1.75, 'brass', bev=0.1, corner=0.3, axis='z', upto=1)
    # LOD3 has no cockpit inside: a dark lid under the deck closes the opening. Only LOD0 is painted, so the lid borrows the picture of the air intake
    x = np.linspace(CK0, CK1, 9); w = ck_half(x) + 1.2; x = np.linspace(CK0 + 3, CK1 - 2, 9); z = np.array([top(a, b) - 0.3 for a, b in zip(x, w)]); pc = G.Piece(); c = pc.chart(1, 1, 'void'); i = np.arange(8); pc.put(np.vstack([np.column_stack([x, v * w, z]) for v in (1, -1)]), np.full((18, 2), 0.5), np.vstack([np.column_stack([i, i + 1, i + 10]), np.column_stack([i, i + 10, i + 9])]) if k.lod == 3 else np.zeros((0, 3), int), c, 60.0); k.emit(pc, 3, 'intake')


def airframe(k, art):
    with k.at((DX, 0, 0)): body(k); cowl(k); wings(k); struts(k); tail(k); gear(k); guns(k); cockpit(k, art)


def propeller(k):
    """Axial airscrew, 2.62 m across, 2.30 m pitch, 23 cm blades, and the nine cylinders of the Oberursel Ur.II that turn with it"""
    rs = [0, 2.5, 5.0, 7.0, 9.5, 13, 18, 24, 31, 38, 44, 48.5, 51, 52, 52.4]
    A.airscrew(k, rs, [7.8, 7.6, 7.0, 6.4, 6.5, 7.4, 8.6, 9.2, 9.2, 8.5, 7.2, 5.4, 3.6, 2.2, 0.9], [6.6, 6.5, 5.7, 4.8, 3.8, 3.0, 2.3, 1.75, 1.35, 1.05, 0.8, 0.62, 0.5, 0.4, 0.22], [0, 0, 0, 0, -0.1, -0.2, -0.3, -0.3, -0.1, 0.3, 0.8, 1.4, 1.9, 2.2, 2.4], 92.0)
    with k.use(td=1.6, wear=1.0, oil=0.3):
        k.turn([(3.1, 2.0), (3.1, 3.5), (3.2, 3.9), (3.9, 3.9), (4.1, 3.6), (4.1, 0)], 'steel', 28); k.turn([(-7.0, 1.6), (-4.0, 1.6), (-4.0, 3.7), (-3.4, 3.8), (-3.2, 3.5), (-3.2, 0)], 'gun', 24, upto=2)
        for a in range(8): q = math.radians(a * 45 + 22.5); k.bolt((4.05, 2.85 * math.cos(q), 2.85 * math.sin(q)), (1, 0, 0), r=0.42, h=0.5, mat='steel')
        k.turn([(4.0, 1.5), (5.4, 1.5), (5.8, 1.1), (5.8, 0)], 'steel', 14, upto=1)
    # the Oberursel's nine cylinders, after photographs of the type: the intake pipe leaves the crankcase behind each cylinder, runs up between it and its neighbour and
    # turns into the side of the head; plug on the other side, rocker and valve springs on top. The fins are painted: 24 real ones on nine barrels would cost 20,000 triangles
    x = -11.2          # cylinder plane, behind the cowling's front plate
    with k.use(oil=0.9, td=1.0, wear=0.6):
        k.turn([(-16.0, 3.0), (-15.8, 6.6), (-15.2, 7.4), (-7.6, 7.4), (-6.9, 7.1), (-6.7, 6.6), (-6.7, 5.2)], 'crank', 21, upto=2); k.turn([(-6.7, 5.35), (-6.45, 5.2), (-6.3, 4.6), (-6.2, 1.6)], 'crank', 21, upto=2)
        for a in range(15): q = math.radians(a * 24 + 6); k.turn([(-6.75, 0.30), (-6.42, 0.27), (-6.42, 0)], 'steel', 7, c=(0, 5.95 * math.cos(q), 5.95 * math.sin(q)), upto=0, share='cb')
    for a in range(9):
        with k.at((x, 0, 0), geo.rot('x', a * 40.0)), k.use(oil=0.7, rust=0.15):
            with k.use(td=1.2): k.turn([(6.9, 2.35), (9.1, 2.35), (9.25, 2.9), (9.35, 2.85)], 'cyl', 19, axis='z', upto=2, share='cylb')
            with k.use(td=2.2): k.turn([(9.2, 2.85), (16.8, 2.85)], 'fins', 19, axis='z', share='cylf')
            with k.use(td=1.2): k.turn([(16.75, 2.8), (16.8, 3.0), (17.7, 2.95), (18.0, 2.5), (18.05, 0)], 'head', 19, axis='z', upto=3, share='cylh')
            with k.use(td=1.5):
                k.pipe([(-4.0, 2.2, 6.6), (-3.0, 3.6, 9.0), (-1.5, 4.25, 12.0), (-0.6, 4.35, 15.2), (-0.1, 4.2, 16.7), (0.1, 3.4, 17.7), (0.2, 2.2, 17.9)], 0.80, 'pipe', n=7, steps=2, upto=2, share='ind')
                with k.at((-0.9, 4.33, 14.2), geo.look_frame((0.28, 0.02, 1.0))): k.turn([(-0.28, 0.8), (-0.16, 1.02), (0.16, 1.02), (0.28, 0.8)], 'pipe', 7, upto=0, share='indf')
            k.box(-0.9, 0.3, 17.9, 1.3, 2.7, 18.7, 'head', bev=0, axis='x', upto=1, share='vbox')
            k.ext([(-1.8, 19.3), (1.8, 19.3), (1.8, 19.65), (0.5, 19.85), (-0.5, 19.85), (-1.8, 19.65)], 0.3, 1.4, 'rocker', 'x', bev=0.08, upto=1, share='rock'); k.turn([(0.25, 0), (0.25, 0.5), (1.45, 0.5), (1.45, 0)], 'rocker', 10, c=(0, 0, 19.5), upto=1, share='rockb'); k.box(0.55, -0.35, 17.95, 1.15, 0.35, 19.35, 'rocker', bev=0, axis='z', upto=1, share='rockp')          # rocker: a plain bar on the two valve springs, its pin in a boss on a post
            for y in (-1.55, 1.55): k.turn([(18.0, 0.46), (19.3, 0.46), (19.3, 0)], 'spring', 7, axis='z', c=(0.85, y, 0), upto=0, share='spr')
            with k.at((0.5, 0, 15.9)): k.turn([(-3.9, 0), (-3.9, 0.5), (-2.7, 0.5)], 'steel', 7, axis='y', upto=1, share='plugs'); k.turn([(-5.1, 0), (-5.1, 0.16), (-3.9, 0.33)], 'plug', 7, axis='y', upto=0, share='plug')
            k.pipe([(0.5, -5.0, 15.9), (-0.8, -4.6, 14.2), (-3.2, -2.6, 7.2)], 0.07, 'cable', n=3, steps=1, caps=False, upto=0, share='lead')


def oiled(sh, f, round_=False):
    """material sh with its colour redone by f(out, colour, u, v, noise); u, v run 0..1 over the chart, so that nine cylinders on the same texels agree.
    round_: a turned part, u goes once round it: the noise closes at the joint"""
    def g(ctx):
        o = sh(ctx); w = np.array([[q['w'], q['h']] for q in ctx.chart_info], np.float32)[ctx.chart]; u, v = ctx.S[:, 0] / w[:, 0], ctx.S[:, 1] / w[:, 1]; q = (1.43 * np.cos(2 * np.pi * u), 1.43 * np.sin(2 * np.pi * u), v * 3) if round_ else (u * 9, v * 3, 0 * u)
        o['color'] = np.clip(f(o, np.array(o['color'], np.float32), u, v, T.fbm(*q, 4, seed=481)), 0.01, 0.95).astype(np.float32); return o
    return g


def browned(o, c, u, v, n): return T.mix(c * T.c_(0.70, 0.66, 0.68), T.c_(0.25, 0.155, 0.12), np.clip(0.45 + 1.4 * n, 0.1, 0.9))          # copper browned by heat and burnt oil


def greasy(o, c, u, v, n): o['metal'] = np.asarray(o['metal']) * 0.7; return c * T.c_(0.66, 0.62, 0.52) * (1 - 0.45 * T.smoothstep(-0.05, 0.4, n))[:, None]          # bare aluminium under a film of castor oil


def engine_mats(m, a):
    """the propeller model's materials: those of the airframe and the engine's own, all worn over by castor oil"""
    d = T.shaders(m, a, PAL); s_ = T.smoothstep
    def fins(o, c, u, v, n):          # 24 turned fins: bright worn edge, dark gap, heat colours towards the head
        q = np.abs((v * 24) % 1 - 0.5) * 2; tip = s_(0.45, 0.75, q); o['height'] = 0.09 * s_(0.2, 0.8, q); o['ao_map'] = np.asarray(o['ao_map']) * (0.45 + 0.55 * tip); o['rough'] = 0.40 + 0.15 * n + 0.2 * (1 - tip); o['metal'] = 0.45 + 0.35 * tip
        return T.mix(T.mix(T.c_(0.53, 0.495, 0.43), T.c_(0.47, 0.36, 0.25), s_(0.2, 1.0, v + 0.7 * n)), T.c_(0.17, 0.14, 0.11), s_(0.0, 0.45, n + 0.08) * 0.6) * (0.30 + 0.75 * tip)[:, None]
    def rock(o, c, u, v, n): o['rough'] = 0.45 + 0.1 * n; return c * 0.35
    def spring(o, c, u, v, n): q = s_(0.3, 0.7, np.abs((v * 5 + u) % 1 - 0.5) * 2); o['height'] = 0.05 * q; return c * (0.2 + 0.8 * q)[:, None]
    d.update(fins=oiled(d['cyl'], fins, True), pipe=oiled(d['copper'], browned, True), crank=oiled(d['alu'], greasy, True), head=oiled(d['alu'], lambda *q: greasy(*q) * 0.8, True), rocker=oiled(d['steel'], rock), spring=oiled(d['steel'], spring), plug=d['linen2'], steel=oiled(d['steel'], lambda o, c, u, v, n: c * 0.78)); return d


# strokes of the stencilled letters: width, then polylines (x, y); capitals 10 high, small letters 6.5
GLYPH = {k: (float(w), [[tuple(float(c) for c in q.split(',')) for q in l.split()] for l in t.split('|')]) for k, w, t in (r.split(':') for r in '''F:4.6:0,0 0,10 4.6,10|0,5.4 3.8,5.4
D:4.8:0,0 0,10 2.8,10 4.8,8 4.8,2 2.8,0 0,0
R:4.8:0,0 0,10 3.2,10 4.8,8.6 4.8,6.6 3.2,5.2 0,5.2|2.4,5.2 4.8,0
I:0:0,0 0,10
N:4.8:0,0 0,10 4.8,0 4.8,10
L:4:0,10 0,0 4,0
G:4.8:4.8,8 3.4,10 1.6,10 0,8 0,2 1.6,0 3.4,0 4.8,1.6 4.8,4.6 3,4.6
o:4:1.4,6.5 2.6,6.5 4,5 4,1.5 2.6,0 1.4,0 0,1.5 0,5 1.4,6.5
k:4:0,0 0,10|3.9,6.5 0,2.6|1.4,3.9 4,0
e:4:0,3.4 4,3.4 4,5 2.6,6.5 1.4,6.5 0,5 0,1.5 1.4,0 3.2,0 4,1
r:2.6:0,0 0,6.5|0,4.8 1.3,6.3 2.6,6.4
g:4:4,6.5 4,-1.6 2.6,-3 0.6,-2.6|4,5 2.6,6.5 1.4,6.5 0,5 0,1.5 1.4,0 2.6,0 4,1.5
w:5.6:0,6.5 1.4,0 2.8,6 4.2,0 5.6,6.5
i:0:0,0 0,6.5|0,8.6 0,9
c:3.8:3.8,5.4 2.6,6.5 1.4,6.5 0,5 0,1.5 1.4,0 2.6,0 3.8,1.1
h:4:0,0 0,10|0,4.8 1.6,6.5 2.7,6.5 4,5.2 4,0
t:3:1.2,9 1.2,1.2 2.2,0 3,0|0,6.5 2.8,6.5
u:4:0,6.5 0,1.5 1.3,0 2.6,0 4,1.6|4,6.5 4,0
z:3.8:0,6.5 3.8,6.5 0,0 3.8,0
l:0:0,10 0,0
a:4:0.4,5.6 1.6,6.5 2.7,6.5 4,5.4 4,0|4,3.6 1.4,3.6 0,2.6 0,1 1.2,0 2.6,0 4,1.4
s:3.8:3.7,5.6 2.6,6.5 1.2,6.5 0,5.4 0.6,3.9 3.2,2.8 3.8,1.5 2.7,0 1.2,0 0,1
m:6.2:0,0 0,6.5|0,5 1.4,6.5 2.3,6.5 3.1,5.4 3.1,0|3.1,5 4.5,6.5 5.4,6.5 6.2,5.4 6.2,0
.:0:0,0 0,0.4
/:3.4:0,-1 3.4,11
0:4.4:1.5,10 2.9,10 4.4,8 4.4,2 2.9,0 1.5,0 0,2 0,8 1.5,10
1:1.6:0,8 1.6,10 1.6,0
4:4.6:3.2,0 3.2,10 0,3 4.6,3
5:4.4:4.2,10 0.4,10 0,5.6 2.6,6 4.4,4.4 4.4,1.8 2.9,0 1,0 0,1.2
6:4.4:4,9 2.9,10 1.5,10 0,8 0,1.6 1.4,0 3,0 4.4,1.5 4.4,4 3,5.4 1.2,5.2 0,3.8
7:4.4:0,10 4.4,10 1.6,0
8:4.4:1.5,5.4 0,7 0,8.6 1.5,10 2.9,10 4.4,8.6 4.4,7 2.9,5.4 1.5,5.4 0,3.8 0,1.5 1.5,0 2.9,0 4.4,1.5 4.4,3.8 2.9,5.4
9:4.4:4.4,6 3.1,4.8 1.4,4.8 0,6.4 0,8.4 1.4,10 3,10 4.4,8.4 4.4,3 2.9,0 1,0'''.split('\n'))}


def lettering(o, u, parts, pen, color, depth=4.0):
    """painted lettering that starts at o and reads along u (unit vector), up +z. parts: a list of (text, x, z, height), x None: straight after the one before; pen: width of the stroke"""
    o, u = np.asarray(o, float), np.asarray(u, float); n = np.cross(u, [0, 0, 1.0]); seg = []
    for t, x0, z, f in parts:
        f = f / 10.0; x = x if x0 is None else float(x0)
        for c in t:
            if c == ' ': x += 3.4 * f; continue
            w, L = GLYPH[c]; seg += [(x + a[0] * f * 0.86, z + a[1] * f, x + b[0] * f * 0.86, z + b[1] * f) for l in L for a, b in zip(l[:-1], l[1:])]; x += (w * 0.86 + 1.9) * f
    S_ = np.array(seg); A_, D = S_[:, :2], S_[:, 2:] - S_[:, :2]; L2 = np.maximum((D * D).sum(1), 1e-9); lo, hi = np.minimum(A_, S_[:, 2:]).min(0) - pen, np.maximum(A_, S_[:, 2:]).max(0) + pen
    def f(P, N):
        d = P - o; a, b = d @ u, d[:, 2]; k = np.flatnonzero((N @ n > 0.35) & (np.abs(d @ n) < depth) & (a > lo[0]) & (a < hi[0]) & (b > lo[1]) & (b < hi[1])); out = np.zeros(len(P), np.float32); Q = np.column_stack([a[k], b[k]]); q = np.full(len(k), 9.0)
        for p, e, l in zip(A_, D, L2): t = np.clip((Q - p) @ e / l, 0, 1); q = np.minimum(q, np.hypot(*(Q - p - t[:, None] * e).T))
        out[k] = T.smoothstep(pen / 2 + 0.05, pen / 2 - 0.05, q); return out, np.zeros((len(P), 3), np.float32) + np.asarray(color, np.float32)
    return f


# ---------------------------------------------------------------- markings, seams, dirt
def art_():
    BROAD = dict(waist=0.18, flare=0.21, power=2.0)          # arms of the crosses on upper wing and rudder: stouter than those on the older white fields
    a = T.Art(); lin = ('linen',); arc = lambda x, r: [(x, r * math.cos(q), TZ + r * math.sin(q)) for q in np.linspace(-0.55, math.pi + 0.55, 60)]
    a.rivets(arc(98.6, 21.35), 2.4, False); a.rivets(arc(92.6, 21.35), 2.4, False); a.seam([(x, 0.0, TZ + 21.35) for x in np.linspace(91.4, 98, 12)], False)
    # deck: four sheets with slotted screws every 3 u and a soldered joint on the ridge; belly: riveted sheet back to x 56, the cloth laced to it
    up = lambda x: [(x, *q) for q in sec(x, float(ck_half(x)))[11:]]; bel = lambda x: [(x, *q) for q in sec(x)[:6]]; ln = lambda x: (x, side(x, float(BF[4](x)) + 0.9), float(BF[4](x)) + 0.9)
    for x in (71.0, 52.6): a.seam(up(x))
    for x in (90.0, 71.9, 70.1, 53.5, 51.7, 45.9): a.rivets([p for p in up(x) if p[1] > ck_half(x) + 1.6 * (x < CK0)], 3.0, kind='screw')          # none under the end of the coaming roll
    a.rivets([ln(x) for x in np.linspace(89, 46, 40)], 3.0, kind='screw'); a.rivets([ln(x) for x in np.linspace(43, 22, 20)], 3.0, kind='rivet')
    a.rivets([(x, *sec(x)[5]) for x in np.linspace(90, 58, 30)], 2.2); [a.rivets(bel(x), 2.2) for x in (89.6, 73.0, 58.0)]; a.seam(bel(73.8)); a.seam([(x, *sec(x)[5]) for x in np.linspace(91, 56, 60)]); a.lace(bel(56.0))
    # plywood stiffening under the side cloth, a long wedge whose edges just show; edge of the fuselage's cloth under the tail
    for q in ([(89, 66), (54, 64), (19, 62)], [(19, 62), (19, 57)], [(19, 57), (54, 52), (89, 48.5)]): a.seam([(x, side(x, z), z) for x, z in np.column_stack([np.interp(np.linspace(0, 1, 80), np.linspace(0, 1, len(q)), c) for c in np.array(q, float).T])])
    a.seam([(-26.0, *q) for q in sec(-26.0)[:12]])
    a.lace([(x, 0.0, float(BF[2](x))) for x in np.linspace(55, -80, 60)], False)          # the covering is laced together along the keel
    # upper wing: crosses inboard on white fields over the whole chord, black without a border, brushed on thinly (the period photograph of a streaked Dr.I from behind)
    edge = lambda y: T.smoothstep(42.95, 43.05, np.abs(y)) * T.smoothstep(93.05, 92.95, np.abs(y)); a.mark((lambda P, N: (0.88 * edge(P[:, 1]) * (P[:, 2] > 100) * T.smoothstep(-0.34, -0.30, N[:, 2]), np.zeros((len(P), 3), np.float32) + T.WHITE)), lin)
    for s in (1, -1):
        a.mark(T.cross((UX - 21.0, s * 68.0, 112), (1, 0, 0), (0, 1, 0), 20.3, 0.0, **BROAD), lin); a.mark(T.cross((LX - 19.8, s * 82.0, 42), (1, 0, 0), (0, -1, 0), 16.4, 2.0, white=T.c_(0.68, 0.67, 0.63)), lin)
        a.mark(T.cross((-23.5, s * 10.6, 62.2), (-s, 0, 0), (0, 0, 1), 7.7, 1.45), lin); a.mark(T.cross((-100.35, 0, 76.4), (-s, 0, 0), (0, 0, 1), 11.6, 0.0, depth=3, **BROAD), ('linen2',))
        # serial and table of weights, stencilled by hand (own alphabet, so that no font of the PC matters)
        u = np.array([-s, 0, 0.0]); a.mark(lettering((36.5 if s > 0 else 11.5, s * 13.6, 49.6), u, SERIAL, 0.36, T.c_(0.64, 0.62, 0.54)), lin)
        for i, t in enumerate(WEIGHTS): a.mark(lettering((68.5 if s > 0 else 55.5, s * 17.0, 69.7 - 1.9 * i), u, t, 0.12, T.c_(0.62, 0.60, 0.52), depth=3), lin)
    # the pale cloth of the underside is turned up a little over the edge: along the fuselage and round the tail
    low = lambda P, N: 0.80 * (np.abs(P[:, 1]) < 22) * (P[:, 0] > -87.5) * (P[:, 0] < 91.5) * (np.abs(N[:, 1]) > 0.25) * (N[:, 2] < 0.05) * T.smoothstep(0.04, -0.04, P[:, 2] - blue(P[:, 0])) * (P[:, 2] > 44) * (P[:, 2] < 70); a.mark(lambda P, N: (low(P, N), np.zeros((len(P), 3), np.float32) + T.c_(*PAL['belly'])), lin)
    rim = [np.array([(x, m * y, float(tz(x))) for x, y in RIM]) for m in (1, -1)]; rim = T.Lines([np.vstack([q[i] + (q[i + 1] - q[i]) * np.linspace(0, 1, 100)[:, None] for i in range(len(q) - 1)]) for q in rim])
    worn = lambda P: T.smoothstep(-0.05, 0.12, T.fbm(P[:, 0] * 0.12, P[:, 1] * 0.12, 0 * P[:, 0], 2, seed=486)) * ((P[:, 0] > -95) | (np.abs(P[:, 1]) > 47))          # only traces of it, none along the elevators' trailing edge
    a.mark(lambda P, N: (0.35 * worn(P) * T.smoothstep(0.32, 0.18, np.where(P[:, 0] < -34, rim(P - [0, 0, 1] * (P[:, 2:] - tz(P[:, :1])) * (np.abs(P[:, 2:] - tz(P[:, :1])) < 1.3), 1.2), 9.0)), np.zeros((len(P), 3), np.float32) + T.c_(0.45, 0.53, 0.52)), lin)
    if PERSONAL == 'tail': a.mark(lambda P, N: (0.92 * (P[:, 0] < -34) * (np.abs(N[:, 2]) > 0.6) * (N[:, 2] > 0) * (np.abs(P[:, 2] - tz(P[:, 0])) < 1.2), np.zeros((len(P), 3), np.float32) + T.c_(*PAL['red'])), lin)
    gap = lambda P, N: 0.85 * (T.smoothstep(0.30, 0.12, np.abs(P[:, 0] - XE + 0.05)) * (np.abs(P[:, 1]) < 40.1) * (np.abs(P[:, 2] - tz(XE)) < 1.2) + T.smoothstep(0.30, 0.12, np.abs(P[:, 0] - XH - 0.1)) * (np.abs(P[:, 1]) > 44) * (P[:, 2] > 106)) * (np.abs(N[:, 2]) > 0.3)
    a.mark(lambda P, N: (gap(P, N), np.zeros((len(P), 3), np.float32) + T.c_(0.045, 0.042, 0.036)), lin)          # shade in the hinge lines of elevator and ailerons
    oi, so = T.c_(0.115, 0.090, 0.055), T.c_(0.085, 0.078, 0.066)          # castor oil: down the belly, along the flanks and over the lower wing roots
    for s in (1, -1):
        a.smudge += [((92, s * 15.0, 48.5), (-1, s * -0.06, 0.02), 100, 3.4, 8.0, oi, 0.75), ((92, s * 19.6, 56.0), (-1, s * -0.12, 0.05), 62, 2.2, 5.0, oi, 0.45), ((70, s * 18, 46.8), (-1, 0, -0.05), 40, 2.0, 4.5, oi, 0.5), ((90, s * GY, 84.2), (-1, 0, 0), 26, 1.2, 2.4, so, 0.6)]
    a.smudge += [((92, 0, 45.6), (-1, 0, 0.075), 150, 5.0, 8.0, oi, 0.80)]
    for s in (1, -1): a.stain((75, s * 20, 12.5), (15, 11, 5), (0.29, 0.24, 0.178), 0.35, 0.15, n=(0, 0, -1), lay=True)          # mud under the axle's little wing, behind the wheels
    for s in (1, -1): a.stain((44.9, s * 9.9, 80.6), (1.8, 1.7, 1.7), (0.42, 0.40, 0.36), 0.95, 0.15)          # grease where the coaming roll ends beside the gun: bare metal there shone out as a pale speck
    T.dirt(a, PIV, off=(DX, 0, 0), hands=[((64.5, 106, 42), (3, 4.5, 4)), ((42, 13, 79.5), (5.5, 4, 3.5)), ((-43, 8.5, 56), (5, 4, 3.5))], mud=[((30, 64), (24, 44), (36, 43), 25, 1), ((30, 64), (-44, -24), (36, 43), 25, 2), ((-70, 60), (-11, 11), (40, 60), 35, 3)])
    # oil thrown out of the mouth runs back over the nose and the drum in thin crooked lines and on over the fuselage, most of it to port, where the cylinders come up
    def runs(P, N):
        k = np.flatnonzero((np.hypot(P[:, 1], P[:, 2] - TZ) < 23.5) & (P[:, 0] > 58) & (P[:, 2] < TZ) & (N[:, 0] < 0.97)); Q = P[k]; r = np.hypot(Q[:, 1], Q[:, 2] - TZ); th = np.degrees(np.arctan2(TZ - Q[:, 2], np.abs(Q[:, 1]))); t = 104.6 - Q[:, 0]; n = T.fbm(Q[:, 0] * 0.22, Q[:, 1] * 0.5, Q[:, 2] * 0.5, 3, seed=483); a = np.zeros(len(k), np.float32)
        for sd, q, dr, w, st, x0, L in OIL: e = np.abs((th - q + dr * t + 2.2 * math.sin(q) * np.sin(t * 0.13 + q)) * np.radians(r)); g = w * (0.8 + 1.1 * np.clip(t / L, 0, 1) + 1.2 * n); a = np.maximum(a, (Q[:, 1] * sd > 0) * st * T.smoothstep(g, 0.25 * g, e) * T.smoothstep(x0, x0 + 2.5, t) * np.clip(1 - (t - x0) / L, 0, 1) ** 0.8)
        out = np.zeros(len(P), np.float32); out[k] = np.clip(a * (1 + 0.9 * n), 0, 0.85); return out, np.zeros((len(P), 3), np.float32) + T.c_(0.085, 0.060, 0.040)
    a.mark(runs, ('panel', 'linen', 'belly'))
    return a


def cube(x0, y0, z0, x1, y1, z1): return [(x + DX, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]


LOD_T = [0, 5, 12.5, 30]; DROP = (0.0, 0.9, 3.0, 9.0)
V_ = lambda e, q: ((e[0] + DX, *e[1:]), (q[0] + DX, *q[1:]))
VIEWS = [('nose, port', *V_((150, 60, 70), (98, 4, 63)), 48, 'cloud'), ('cockpit from behind', *V_((-10, 30, 120), (44, -2, 80)), 46, 'cloud'), ('guns and cabane', *V_((116, 44, 108), (74, 0, 86)), 46, 'sun'), ('struts and wings', *V_((132, 150, 82), (58, 84, 76)), 58, 'cloud'),
         ('undercarriage', *V_((126, 66, 44), (78, 14, 24)), 48, 'cloud'), ('tail', *V_((-156, 58, 104), (-88, 6, 74)), 46, 'cloud'), ('fuselage marking', *V_((-6, 104, 76), (-6, 10, 63)), 50, 'cloud'), ('cockpit, down', *V_((24, 0, 93), (46, 0, 66)), 78, 'cloud')]


def specs(only=None):
    out = {}; box = lambda *q: np.array(cube(*q), float)
    if only is None or 'plane_dr1' in only:
        a = art_(); ms = A.lods(lambda k: airframe(k, a), 4, DROP)
        # boxes for bullets and players. The wheels, the axle wing and the struts stand alone, so that the space between them stays open
        hull = lambda q: np.array([(x + DX, m * y, z) for x, y, z in q for m in ((1, -1) if y else (1,))], float); one = lambda q, m: np.array([(x + DX, m * y, z) for x, y, z in q], float); wg = lambda q, z0, z1: [(x, y, z) for x, y in q for z in (z0, z1)]
        hulls = [np.array(cube(91, -20, 45, 104.8, 20, 83) + cube(50, -15, 44.5, 50, 15, 83), float), np.array(cube(20, -13, 45, 50, 13, 83) + cube(-34, -10, 53, -34, 10, 76), float), np.array(cube(-34, -9, 53, -34, 9, 76) + cube(-88, -1, 60, -87, 1, 70), float),
                 box(UX - CH_, -44, 109, UX, 44, 116.5), hull([(x, y, z) for x, y in ((-34, 10), (-70, 40), (-100, 52)) for z in (float(tz(x)) - 1, float(tz(x)) + 1)]), box(-116.4, -1, 58.2, -82, 1, 93), box(62.5, -29, 12, 94, 29, 18.5), box(47, -8.2, 80, 97, 8.2, 90)]
        for m in (1, -1): hulls += [one(wg([(UX, 44), (39.4, 44), (39.4, 143), (UX, 134)], 108.8, 116.5), m), one(wg([(MX, 13), (54, 13), (36.8, 33), (36.8, 125), (MX, 125)], 76, 83.5), m), one(wg([(LX, 0), (27.8, 0), (27.8, 115), (LX, 115)], 40, 47.5), m), one([(x, y, z) for x in (64, 92.5) for y in (30.5, 34.5) for z in (0, 28.5)], m), one([(x + d, y, z) for x, z in ((LX - 13.6, 46), (UX - 15, 111)) for d in (-2, 2) for y in (99.4, 101.4)], m)]
        out['plane_dr1'] = dict(lods=ms, lod_thresholds=LOD_T, size=4096, ground=None, metal=True, shaders=shade(ms[0], a), stock={}, surface='metal', hulls=[h * SCALE for h in hulls], res=1.0, views=VIEWS, dynamic=True)
    if only is None or 'plane_dr1_prop' in only:
        a = T.Art(); ms = A.lods(propeller, 4, DROP); h = np.array([(x, y, z) for x in (-4, 5) for y in (-5, 5) for z in (-52, 52)], float)
        out['plane_dr1_prop'] = dict(lods=ms, lod_thresholds=LOD_T, size=1024, ground=None, metal=True, shaders=engine_mats(ms[0], a), stock={}, surface='wood', hulls=[h * SCALE], res=0.6, views=[], dynamic=True)
    for s in out.values():
        if SCALE != 1.0:
            for m in s['lods']: m.V = m.V * SCALE
    return out


def hide(o, c, u, v, n):          # pale leather of the butt pads: creased, matt, dark with grease where it is handled
    f = T.ridged(u * 2, v * 2.2, 0 * u, 2, seed=485); k = T.smoothstep(0.55, 0.95, f); o['height'] = -0.03 * k + 0.02 * n; o['rough'] = 0.72 + 0.1 * n; return T.mix(c.mean(1)[:, None] * T.c_(1.95, 1.50, 1.05), T.c_(0.20, 0.140, 0.090), np.clip(0.25 * k + 0.45 * T.smoothstep(0.10, 0.7, n), 0, 0.7))


def coaming(sh, pitch=1.5):
    """black leather roll: the stuffed pad of tw_airmat dyed nearly black, laced on underneath with a cord every `pitch` u"""
    def g(ctx):
        o = sh(ctx); w = np.array([[q['w'], q['h']] for q in ctx.chart_info], np.float32)[ctx.chart]; td = np.array([q.get('ptd', 2.2) for q in ctx.parts], np.float32)[ctx.part]; u, b = ctx.S[:, 0] / w[:, 0], ctx.S[:, 1] / td; s_ = T.smoothstep
        c = np.asarray(o['color'], np.float32); c = T.mix(c.mean(1)[:, None] * T.c_(0.52, 0.49, 0.47), c * 0.40, 0.3); t = s_(LACE[0], LACE[0] + 0.03, u) * s_(LACE[1], LACE[1] - 0.03, u); q = np.abs((b / pitch + 1.6 * u) % 1 - 0.5) * pitch; k = t * s_(0.15, 0.07, q); c = T.mix(c * (1 - 0.4 * t * s_(0.42, 0.12, q))[:, None], T.c_(0.33, 0.29, 0.21), 0.9 * k)
        o['color'] = c.astype(np.float32); o['height'] = np.asarray(o['height']) * 0.6 + 0.05 * k; o['rough'] = np.asarray(o['rough']) - 0.08; return o
    return g


def gun_mats(d, pts):
    """jacket with its slots painted dark, receiver with rivets and plate joints"""
    s_ = T.smoothstep
    def jacket(o, c, u, v, n):
        a = u * NA; i = np.floor(a); w = 2 * math.pi * 1.92 / NA; p = 23.6 / NX; t = v * NX - 0.5 * (i % 2); x = np.abs((t % 1) - 0.5) * p; y = np.abs(a - i - 0.5) * w; e = np.maximum(x - (SL - SW), 0); q = np.hypot(e, y) - SW; q = np.where((t < 0) | (t > NX - (i % 2)), 1.0, q); k = s_(0.03, -0.05, q)
        o['height'] = np.asarray(o['height']) - 0.10 * k; o['metal'] = np.asarray(o['metal']) * (1 - k); o['ao_map'] = np.asarray(o['ao_map']) * (1 - 0.6 * k); return T.mix(c * (1.15 + 0.65 * s_(0.12, 0.02, q) * (1 - k))[:, None], T.c_(0.018, 0.018, 0.018), k)
    def recv(sh):
        def g(ctx):
            o = sh(ctx); P = ctx.P - [0, GY, 86.3]; c = np.asarray(o['color'], np.float32); q = np.min([np.hypot(P[:, 0] - x, P[:, 2] - z) for x, z in pts], 0); k = np.abs(ctx.N[:, 1]) > 0.8; r = k * s_(0.24, 0.16, q); j = k * s_(0.09, 0.03, np.minimum(np.abs(P[:, 0] - 53.6), np.abs(P[:, 2] + 2.55) + 9 * (P[:, 0] > 60.4)))
            o['color'] = c * (1.2 + 0.45 * r - 0.45 * k * s_(0.34, 0.24, q) * (1 - r) - 0.5 * j)[:, None]; o['height'] = np.asarray(o['height']) + 0.05 * k * np.sqrt(np.clip(1 - (q / 0.24) ** 2, 0, 1)) - 0.03 * j; return o
        return g
    d.update(jacket=oiled(d['gun'], jacket), recv=recv(d['gun'])); return d


RIV = [(x, z) for x in (48.0, 50.2, 52.6) for z in (-4.5, 0.9)] + [(x, z) for x in (55.0, 57.5, 60.0, 62.5, 65.0) for z in (-3.1, 0.9)] + [(48.0, -1.8), (66.2, -0.6)]; LACE = (0.60, 0.85)          # rivets of the receiver's side plates (x, z from the bore); where round the roll the coaming's lacing lies


def shade(m, a):
    d = T.shaders(m, a, PAL, off=(DX, 0, 0), coat=COAT); d['cowlin'] = oiled(d['alu'], lambda *q: greasy(*q) * 0.85); d['oldpipe'] = oiled(d['copper'], browned); d['hide'] = oiled(d['leather'], hide); d['pad'] = coaming(d['pad'])
    d['spring'] = oiled(d['steel'], lambda o, c, u, v, n: c * (0.35 + 0.65 * T.smoothstep(0.2, 0.6, np.abs((v * 9 + u) % 1 - 0.5) * 2))[:, None]); return gun_mats(d, RIV)
