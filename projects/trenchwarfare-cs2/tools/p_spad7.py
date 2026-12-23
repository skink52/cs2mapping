"""SPAD S.VII C.1 of No. 19 Squadron, Royal Flying Corps, October 1917 (candidates for plane_spad7, plane_spad7_dyn, plane_spad7_prop).

Origin: the middle of the length on the centre line, at the bottom of the wheels in flying attitude (as the old model). 40 u = 1 m, +x nose.
With that origin the pilot's eye is at (40, 0, 84..88): the script's CONFIG.AIR.COCKPIT { back: -40, up: 84 } (87.5 is better).
Shape measured from published drawings and dimensions (design/trench_aircraft/README.md). AI-generated for skink52, 22 Dec 2026.
"""
import contextlib, math
import numpy as np
import geo
import tw_gunkit as G
import tw_airkit as A
import tw_airmat as T

SCALE = 1.0                      # 1.0 = 40 u per metre. The old model's span (338.6 u) is 1.083 times the real one: set 1.083 to keep its size
SERIAL, LETTER = 'B3565', 'K'    # see README: a French-built machine of the RFC batch received July 1917
HUB = np.array([116.6, 0.0, 60.0])            # propeller origin; spins round +x
PIV = {'ail_l': ((49.0, 78, 94.6), (49.0, 154, 94.6)), 'ail_r': ((49.0, -78, 94.6), (49.0, -154, 94.6)), 'elev': ((-91.2, -52, 78.4), (-91.2, 52, 78.4)), 'rudder': ((-97.0, 0, 62.4), (-97.0, 0, 103.0))}          # hinge lines
EYE = (40.0, 0.0, 87.5)                       # CONFIG.AIR.COCKPIT { back: -40, up: 87.5 }; the script has up: 84 now
GY = -3.0                                    # the Vickers sits to starboard of the centre line, the Aldis to port
PARKED = lambda S=1.0: (lambda d: dict(d, lift=round(d['lift'] * S, 2)))(A.parked((85.2, 13.1, 13.1), (-82.4, 49.2)))
CREAM = (0.560, 0.500, 0.375)
# four tones, as on the museum machine S.254: pinkish grey-beige metal, wings and tailplane painted nearly the same from above (top) and clear-doped below, a browner painted side sheet, yellower cloth; red-brown leather, orange varnish on the struts
PAL = dict(linen=(0.610, 0.525, 0.370), top=(0.535, 0.482, 0.395), metal=(0.515, 0.462, 0.392), side=(0.565, 0.490, 0.375), leg=(0.515, 0.462, 0.392), cover=(0.580, 0.499, 0.352), leather=(0.400, 0.228, 0.142),
           strut=((0.600, 0.345, 0.175), (0.340, 0.170, 0.080), (0.640, 0.455, 0.275)))
UZ, LZ, ULE, LLE, CU, CL = 92.6, 44.6, 85.2, 82.2, 56.0, 50.4          # upper / lower wing: leading edge height and x, chords
RIB = 6.12
XF, XR = 73.7, 55.8              # strut planes (front and rear spar)
YI, YO = 62.0, 118.0             # inner and outer interplane struts
NAMES = ('plane_spad7', 'plane_spad7_prop')

# fuselage stations: x, half width, keel z, side bottom, side top, ridge z, exponents
B = np.array([[110.6, 15.2, 46.8, 61.2, 62.2, 77.2, 2.0, 2.0], [108.5, 16.0, 45.3, 60.0, 63.5, 78.6, 2.0, 2.0], [104, 16.9, 43.6, 57.0, 66.0, 80.2, 2.1, 2.0], [98, 17.2, 42.0, 53.0, 68.5, 81.1, 2.2, 2.05],
    [88, 17.2, 40.4, 48.0, 70.5, 81.3, 2.5, 2.1], [74, 17.1, 39.3, 45.0, 71.5, 81.0, 2.7, 2.15], [60, 16.9, 39.4, 44.0, 72.0, 80.5, 2.7, 2.2], [46, 16.5, 40.0, 44.2, 72.5, 80.1, 2.8, 2.2], [32, 15.9, 41.0, 44.8, 73.0, 80.0, 2.9, 2.2],
    [20, 15.0, 42.2, 45.6, 73.2, 80.0, 3.0, 2.2], [4, 13.6, 44.6, 47.4, 73.6, 80.1, 3.0, 2.15], [-10, 12.2, 47.0, 49.4, 74.0, 80.2, 3.0, 2.1], [-30, 10.2, 50.7, 52.6, 74.6, 80.0, 3.0, 2.0], [-50, 8.0, 54.3, 55.8, 75.3, 79.6, 3.0, 2.0],
    [-75, 5.2, 58.5, 59.6, 76.0, 78.9, 3.0, 2.0], [-96.2, 2.3, 61.9, 62.5, 76.6, 78.3, 3.0, 2.0]])
BF = [A.curve(B[:, 0], B[:, i]) for i in range(8)]
CK0, CK1, CKW = 53.0, 30.5, 11.6          # cockpit opening: front, rear, half width


def ck_half(x):
    """half width of the cockpit opening at x"""
    u = (CK0 - np.asarray(x, float)) / (CK0 - CK1); return np.where((u > 0) & (u < 1), CKW * np.clip(1 - np.abs(2 * np.clip(u, 0, 1) ** 0.92 - 1) ** 2.6, 0, 1) ** 0.5, 0.0)


def sec(x, hw=0.0, grow=0.0): q = [float(f(x)) for f in BF]; return A.body_section(q[1] + grow, q[2] - grow, q[3], q[4], q[5] + grow, q[6], q[7], hw)
def side(x, z):
    """half width of the fuselage skin at (x, z)"""
    s = sec(x); return float(np.interp(z, s[:, 1], s[:, 0]))
def nose_row(x, th, r=None):
    """half ring of the round nose at the angles th from the keel: radius r about the thrust line, or (None) the fuselage section there"""
    if r is None: q = [float(f(x)) for f in BF[1:]]; q = A.body_section(*q, n1=60, n2=12, n3=60) - [0, 61.7]; r = np.interp(th, np.arctan2(q[:, 0], -q[:, 1]), np.hypot(*q.T))
    y = r * np.sin(th); y[[0, -1]] = 0; return np.column_stack([np.full(len(th), x), y, 61.7 - r * np.cos(th)])
def top(x, y): s = sec(x)[11:]; return float(np.interp(-abs(y), -s[:, 0], s[:, 1]))
def top_y(x, z): s = sec(x)[11:]; return float(np.interp(z, s[:, 1], s[:, 0]))


# wing outlines (x of the edges at y, one side)
def u_te(y):
    y = np.asarray(y, float); q = np.clip((y - 11.5) / 26.0, 0, 1); return 52.0 - (52.0 - (ULE - CU)) * (q * q * (3 - 2 * q)) ** 0.70
def l_te(y): q = np.clip((np.asarray(y, float) - 15) / 23.0, 0, 1); return 49.5 - (49.5 - (LLE - CL)) * np.sqrt(np.clip(1 - (1 - q) ** 2, 0, 1))
def tip(y0, y1, r0=8.0, c0=0.16, r1=9.0, c1=0.80):
    """tip outline: longer at the trailing edge, both corners rounded"""
    def f(c): c = np.asarray(c, float); a = np.clip(1 - c / c0, 0, 1); b = np.clip((c - c1) / (1 - c1), 0, 1); return y0 + (y1 - y0) * c - r0 * (1 - np.sqrt(1 - a * a * 0.999)) - r1 * (1 - np.sqrt(1 - b * b * 0.92))
    return f
LE = lambda y: ULE + 0 * np.asarray(y, float)
LEL = lambda y: LLE + 0 * np.asarray(y, float)


def span(a, b, pitch=RIB, extra=(), half=True): n = np.arange(math.ceil(a / pitch * 2 + 1e-6), math.floor(b / pitch * 2 - 1e-6) + 1) * pitch / 2; n = n if half else n[::2]; return np.unique(np.round(np.concatenate([[a, b], [q for q in n if q - a > 0.8 and b - q > 0.8], list(extra)]), 4))


def wings(k):
    ut = tip(152.6, 156.4); kw = dict(ra=1, rp=RIB, r0=0.0, s1=XF, s2=XR); far = dict(tip=(146, ut)) if k.lod > 1 else dict(caps=(0, 1))          # far LODs: the inner panels keep the outer one's chord stations, or slits open between them
    for m in (0, 1):
        with (k.mirror() if m else k.at()):
            fu, fl_ = (ULE, ULE - CU), (LLE, LLE - CL)
            te = lambda y: float(u_te(y)) + (0.85 * abs(math.sin(math.pi * y / RIB)) if y > 37.5 else 0); tl = lambda y: float(l_te(y)) + (0.85 * abs(math.sin(math.pi * y / RIB)) if y > 38 else 0); ta = lambda y: ULE - CU + 0.85 * abs(math.sin(math.pi * y / RIB))
            hy = ULE - A.CH[10] * CU
            with k.use(tone=0.0, **dict(kw, ra=0)): A.wing(k, [0, 12.6], lambda y: 52.0, UZ, 'panel', fu, inc=1.5, c1=9, share='uc', edge='leather', **far)
            with k.use(**kw):
                A.wing(k, span(12.6, 78, extra=(14.2, 16, 18.5, 21, 24, 27, 30, 33), half=False), te, UZ, 'linen', fu, inc=1.5, **far, share=('u1', m), mids=True, close=(12.6, 14.2))
                A.wing(k, np.concatenate([span(78, 146, half=False), [149, 151.5, 153.4, 155.0, 156.4]]), lambda y: hy, UZ, 'linen', fu, c1=10, tip=(146, ut), inc=1.5, caps=(1, 0), share=('u2', m))
                with k.use(ctl='ail_l' if not m else 'ail_r'):
                    A.wing(k, np.concatenate([span(78.10, 144, half=False), [147, 150, 152.5, 154.6, 156.2]]), ta, UZ, 'linen', fu, c0=11, tip=(144, ut), inc=1.5, caps=(1, 0), share=('ua', m), mids=True, close=(0, 1))
                lt = tip(150.2, 154.0)
                A.wing(k, np.concatenate([span(16.2, 144, extra=(16.8, 17.8, 19.4, 21.6, 24.5, 28, 32), half=False), [147, 149.5, 151.4, 152.8, 154.0]]), tl, LZ, 'linen', fl_, tip=(144, lt), inc=1.0, share=('l1', m), mids=True, close=(0, 1))


def zu(x, lower=True): c = (ULE - x) / CU; u, l = A.foil(c); return UZ + (l if lower else u) * CU - (ULE - x) * math.tan(math.radians(1.5))
def zl(x, upper=True): c = (LLE - x) / CL; u, l = A.foil(c); return LZ + (u if upper else l) * CL - (LLE - x) * math.tan(math.radians(1.0))


def rigging(k):
    for m in (0, 1):
        with (k.mirror() if m else k.at()):
            lo = {}; hi = {}
            for y in (YI, YO):
                for x in (XF, XR):
                    a, b = np.array([x, y, zl(x)]), np.array([x, y, zu(x)]); lo[x, y], hi[x, y] = a, b
                    with k.use(gx=0, gz=1.0, bands=5 if y == YO else 7, seed=x + y * 0.3, wear=0.7): A.strut(k, a + [0, 0, (0.7, 0.7, -0.1, -1.4)[k.lod]], b - [0, 0, (0.6, 0.6, -0.1, -0.8)[k.lod]], 2.7 if y == YI else 3.1, 1.25, 'strut', st=7, n=10, sock=0.9, share=('ip', y), taper=0.70, ct=0.74 if y == YI else 0.68)
                    plate(k, a, (0, 0, 1), (1, 0, 0), 2.9, 1.9, 0.4); A.fitting(k, b, (0, 0, -1), (1, 0, 0), 2.9, 1.9, 0.4, bolts=0)
                e = 1.2          # incidence cross wires in the pair's own plane
                if y == YO: A.wire(k, lo[XF, y] + [-e, 0, 1.4], hi[XR, y] + [e, 0, -1.4]); A.wire(k, lo[XR, y] + [e, 0, 1.4], hi[XF, y] + [-e, 0, -1.4])
            zm = {x: (lo[x, YI][2] + hi[x, YI][2]) / 2 + 0.6 for x in (XF, XR)}
            with k.use(gx=1.0, gz=0, bands=0, wear=0.7): k.pipe([(XF - 0.6, YI, zm[XF]), (XR + 0.6, YI, zm[XR])], 0.8, 'strut', n=10, steps=8, scale=[0.56, 0.72, 0.86, 0.96, 1.0, 0.96, 0.86, 0.72, 0.56], share='midrod')          # wooden spreader
            for x in (XF, XR):
                c = np.array([x, YI, zm[x]]); k.box(x - 1.75, YI - 0.8, zm[x] - 0.8, x + 1.75, YI + 0.8, zm[x] + 0.8, 'black', bev=0.25, corner=0.4, axis='x', share='mid'); [k.bolt((x + d, YI + s_ * 0.9, zm[x]), (0, s_, 0), r=0.3, h=0.3, mat='black') for d in (-1.1, 1.1) for s_ in (1,)]
                o = XF if x == XR else XR
                A.wire(k, lo[x, YI] + [(o - x) * 0.05, 0, 1.4], np.array([o, YI, zm[o]]) + [(x - o) * 0.07, 0, -1.2]); A.wire(k, np.array([x, YI, zm[x]]) + [(o - x) * 0.07, 0, 1.2], hi[o, YI] + [(x - o) * 0.05, 0, -1.4])
                # flying wires (double) from the fuselage foot through the mid joint to the outer strut's head; landing wires from the cabane head
                foot = np.array([x + (2.5 if x == XF else -2.0), side(x, 46.5) + 0.3, 47.0]); cab = np.array([x, 13.2, zu(x) - 0.3])
                for d in (-0.8, 0.8): A.wire(k, foot + [d, 0, 0], c + [d, -0.8, -0.3], r=0.095); A.wire(k, c + [d, 0.8, 0.3], hi[x, YO] + [d, -1.2, -0.6], r=0.095, turn=0)
                A.wire(k, lo[x, YO] + [0, -1.2, 0.8], c + [0, 0.8, -0.3]); A.wire(k, c + [0, -0.8, 0.3], cab, turn=0)
                plate(k, foot + [0, -0.2, 0], (0, 1, 0.1), (1, 0, 0), 2.4, 1.6, 0.35)
            # cabane struts and their cross bracing
            for x in (XF, XR):
                yb = 14.6; b = np.array([x, yb, top(x, yb) - 1.0]); t_ = np.array([x, 13.4, zu(x)])
                with k.use(gx=0, gz=1.0, seed=x, bands=0, wear=1.0): cabane(k, b, t_ - [0, 0, 0.3])
                A.fitting(k, t_, (0, 0, -1), (1, 0, 0), 2.8, 1.9, 0.4, bolts=0)
            hole = lambda x, y: (np.array([x, y, top(x, y)]), np.array([0, top(x, y - 0.5) - top(x, y + 0.5), 1.0]))          # the wires run through the deck
            for x, o in ((XF - 3.6, XR), (XR + 3.6, XF)): p, n = hole(x, 14.2); A.wire(k, (o + (0.6 if o == XR else -0.6), 14.1, zu(o) - 0.7), p + (p - [o, 14.1, zu(o)]) * 0.10); spot(k, p, n, 0.45)
            k.rod((XR + 1.0, 11.8, zu(XR) - 0.4), (63.5, 8.6, top(63.5, 8.6) - 0.2), 0.32, 'black', n=6, share='cr')
            # aileron drive, read off two photographs: a post on the lower wing 9 u inboard of the outer rear strut, a crank between it and the strut, a rod up
            # behind the strut, and a curved blade under the aileron
            y, xr, yp = YO - 0.6, XR - 2.9, YO - 9.5; zw = zl(55.0); J = (xr, y, zw + 8.6); hd = (55.0, yp, zw + 5.6)
            k.rod((xr, y, zw + 1.8), (xr, y, 91.9), 0.36, 'black', n=7, share='pr'); k.rod((xr - 0.6, y, zw + 2.0), (XR - 0.5, y, zw + 2.0), 0.26, 'black', n=6, share='pin', upto=1)
            k.ext([(yp - 0.7, zw - 0.3), (yp + 0.7, zw - 0.3), (yp + 1.2, zw + 5.9), (yp - 1.2, zw + 5.9)], 53.9, 56.1, 'black', 'x', bev=0.15, share='bc'); k.rod((52.9, yp, zw + 5.9), (57.1, yp, zw + 5.9), 0.42, 'black', n=8, bev=0.15, share='bcp', upto=1)
            [stud(k, (56.1, yp + a, zw + b), (1, 0, 0), 0.18, 0.15, 'black') for a, b in ((-0.4, 0.7), (0.4, 0.7), (-0.8, 4.7), (0.8, 4.7))]
            for a, b in ((J, hd), (J, (54.6, YO - 7.2, zw - 0.1)), ((XR - 0.8, YO - 0.6, zw + 0.5), hd)): k.rod(a, b, 0.2, 'black', n=5, caps=False, share='tie', upto=2)
            t = np.linspace(0, 1, 8); hx = 53.3 - 8.6 * t; hb = np.array([1.0, 1.35, 1.85, 2.4, 2.9, 3.2, 2.9, 1.5]); hz = np.where(hx > 49.2, np.interp(hx, [49.2, 53.3], [zu(49.2) + 0.1, 92.3]), [zu(q) + 0.15 for q in hx])
            with k.use(ctl='ail_l' if not m else 'ail_r'), k.fine(0.03 if k.lod == 0 else 1.0): k.ext(np.vstack([np.column_stack([hx, hz]), np.column_stack([hx, hz - hb])[::-1]]), y - 0.125, y + 0.125, 'black', 'y', bev=0.05, share='horn')
    # bracing across the cabane, the front pair only (behind it the pilot looks out), and the standpipe from the engine to the header tank in the centre section
    for x in (XF,):
        for s_ in (1, -1): A.wire(k, (x, -s_ * 12.6, zu(x) - 0.8), (x, s_ * 12.8, top(x, 11.8) - 0.75)); spot(k, (x, s_ * 11.8, top(x, 11.8)), (0, s_ * (top(x, 11.3) - top(x, 12.3)), 1), 0.45)
    with k.use(gx=0, gz=1): A.strut(k, (84.0, 6.2, top(84, 6.2) - 0.8), (81.5, 6.2, zu(81.5) + 0.4), 2.6, 1.5, 'panel', st=3, taper=0.95)
    with k.at((84.2, 6.2, top(84.2, 6.2)), geo.rot('x', -8)), k.use(wear=0.3): k.turn([(-0.3, 2.0), (0.14, 2.0), (0.22, 1.85), (0.22, 1.2)], 'panel', 18, axis='z', upto=1)          # flange at its foot
    with k.use(wear=0.6): k.pipe([(86.9, 6.2, top(87, 6.2) - 0.5), (86.3, 6.2, top(86, 6.2) + 4), (83.7, 6.2, zu(83.7) + 0.4)], 0.42, 'panel', n=9, steps=2)
    # on top of the centre section: filler cap, vent of the header tank, lifting eye, and the plates that join the wings to it
    zt = lambda x: zu(x, False); a = 72.5
    lean = lambda x: geo.rot('y', -math.degrees(math.atan(zt(x + 0.5) - zt(x - 0.5))))          # they stand square on the sloping skin
    with k.at((a, 3.5, zt(a)), lean(a)): k.turn([(-0.4, 2.1), (0.25, 2.1), (0.3, 1.7), (0.85, 1.7), (0.9, 1.5), (0.8, 0)], 'brass', 18, axis='z', upto=1); k.rod((0, 0, 0.7), (0, 0, 1.3), 0.12, 'black', n=5, upto=0)
    a = 77.5
    with k.at((a, 2.5, zt(a)), lean(a)): k.turn([(-0.5, 1.5), (0.2, 1.5), (0.25, 0.3)], 'copper', 14, axis='z', upto=1)
    k.turn([(-0.3, 0.55), (3.3, 0.55), (3.5, 0.35), (3.5, 0)], 'copper', 12, axis='z', c=(a, 2.5, zt(a)), upto=1)
    a = 72.5
    with k.at((a, -4.0, zt(a))): [k.ext([(-1.2, -0.3), (1.2, -0.3), (1.1, 0.15), (0.5, 0.35), (0.42, 0.85), (0, 1.05), (-0.42, 0.85), (-0.5, 0.35), (-1.1, 0.15)], d - 0.12, d + 0.12, 'panel', 'x', bev=0.04, upto=1, share='eye3') for d in (-0.45, 0.45)]
    for x, t in ((XF, zt(XF + 0.5) - zt(XF - 0.5)), (XR, zt(XR + 0.5) - zt(XR - 0.5))):
        for y in (19.0, -19.0):
            with k.at((x, y, zt(x)), np.stack([[0, 1, 0], np.array([-1, 0, -t]) / math.hypot(1, t), np.array([-t, 0, 1]) / math.hypot(1, t)], 1)): k.ext([(-1.5, -0.55), (-0.9, -0.55), (-0.6, -0.28), (0.6, -0.28), (0.9, -0.55), (1.5, -0.55), (1.5, 0.55), (0.9, 0.55), (0.6, 0.28), (-0.6, 0.28), (-0.9, 0.55), (-1.5, 0.55)], -0.1, 0.3, 'black', 'z', bev=0.06, upto=1, share='jp'); [stud(k, (a_, b_, 0.3), (0, 0, 1), 0.17, 0.16) for a_ in (-1.2, 1.2) for b_ in (-0.3, 0.3)]


def cabane(k, b, t):
    """one metal-cased cabane strut from b on the deck to t under the wing: its foot spreads in a hollow curve down to the deck's own shape and ends in a flange"""
    q = np.linspace(0, 2 * np.pi, 13); X = np.cos(q) * 0.5 + 0.06 * np.sin(q) ** 2; Y = 0.5 * np.sin(q) * (1 - 0.18 * np.cos(q)); on = lambda P: np.array([top(*p) for p in P]); P = []
    for h in (None, 0.0, 0.35, 0.9, 1.8, 3.0, 4.5, 9.0, 14.0, t[2] - b[2] - 0.5):
        f = max(1 - (h or 0) / 4.5, 0) ** 2.4; g = 0.30 if h is None else 0.0; u = max(h or 0, 0) / (t[2] - b[2] - 0.5); w = 1 - 0.2 * abs(2 * u - 1) ** 2 * (u > 0.5)
        xy = b[:2] + (t - b)[:2] * u + np.column_stack([X * 2 * ((1.5 + 0.4 * f) * w + g), Y * 2 * ((0.65 + 0.95 * f) * w + g)]); xy[:, 1] = np.minimum(xy[:, 1], 14.6 + 1.25 + 0.5 * g + 0.3 * (xy[:, 1] - 15.85)); z0 = b[2] + 0.5
        P.append(np.column_stack([xy, on(xy) - 0.08 if h is None else z0 + h + (on(xy) + 0.16 - z0) * f]))
    A.skin(k, np.stack(P), 'panel', sa=60, share='cab')


def zipped(s, a, b, mat):
    """strip between two rows of a sheet with different numbers of points: the 64-sided radiator ring and the body behind it"""
    n, m = len(a), len(b); t = [np.arctan2(q[:, 1], 61.7 - q[:, 2]) for q in (a, b)]; i = j = 0; F = []
    while i < n - 1 or j < m - 1:
        if j == m - 1 or (i < n - 1 and t[0][i + 1] <= t[1][j + 1]): F.append((i, i + 1, n + j)); i += 1
        else: F.append((i, n + j + 1, n + j)); j += 1
    L = [np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]) for q in (a, b)]; c = s.pc.chart(L[1][-1], np.linalg.norm(a[n // 2] - b[m // 2]), mat); P = np.vstack([a, b]); p = P[F]; w = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])[:, 1:]; F = np.array(F); F = F if (w * (p.mean(1)[:, 1:] - [0, 61.7])).sum() > 0 else F[:, ::-1]
    s.pc.put(P, np.vstack([np.column_stack([q / q[-1], np.full(len(q), float(v))]) for v, q in enumerate(L)]), F, c, 50.0, row=1)


def body(k, art):
    LD = k.lod
    # stations behind the ring seam (x 104); cockpit rows denser
    xs = np.unique(np.round(np.concatenate([[104, 101, 98, 93, 88, 81, 74, 67, 58.5], CK0 - (CK0 - CK1) * (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, 17))), [46.0, 26, 20, 17, 12, 4, -3, -10, -20, -30, -40, -50, -62, -75, -86, -96.2]]), 3))[::-1]
    P = np.stack([np.column_stack([np.full(21, x), sec(x, float(ck_half(x)))]) for x in xs]); X = P[:, 0, 0]; t = A.STOL[LD]; at = lambda x: int(np.argmin(np.abs(X - x))); i58, i46, i30, i17 = at(58.5), at(46.0), at(CK1), at(17.0)
    th = np.linspace(0, np.pi, (33, 25, 13, 9)[LD]); R = np.stack([nose_row(x, th, r) for x, r in ((109.6, 13.2), (110.6, 13.2), (111.1, 13.35), (111.3, 13.7), (111.0, 14.3), (110.6, None), (109.7, None), (108.5, None), (106.4, None))])          # a thin rolled edge round the nearly flush radiator
    J = A.thin(P.transpose(1, 0, 2), t * 0.7, keep=(0, 8, 11)); I = A.thin(P, t * 0.7, keep=(i58, i46, i30, i17)); a, b = 7, 11          # column where the side meets the bottom / the deck: the upper longeron
    J = sorted(set(J) | {a, b}); cut = lambda idx, lo, hi: [q - lo for q in idx if lo <= q <= hi]
    for m in (0, 1):
        with (k.mirror() if m else k.at()):
            s = A.Sheets(k); n = len(X) - 1; ad = lambda i0, i1, j0, j1, mat, **kw: s.add(P[i0:i1 + 1, j0:j1 + 1], mat, rows=cut(I, i0, i1), cols=cut(J, j0, j1), sa=46, flip=True, **kw)
            s.add(R, 'panel', cols=list(range(len(th))), tol=0.7, sa=46, flip=True); zipped(s, R[-1], P[0][J], 'panel')
            ad(0, i46, 0, a, 'panel'); ad(0, i58, a, b, 'panel'); ad(0, i46, b, 20, 'panel', wm=1.6, hm=1.6)
            ad(i46, i17, 0, a, 'panel', wm=0.7, hm=0.7); ad(i58, i17, a, b, 'side'); ad(i17, n, 0, a, 'linen', wm=0.7, hm=0.7); ad(i17, n, a, b, 'linen'); ad(i46, i17, b, 20, 'panel', wm=1.6, hm=1.6)
            s.emit()
            with k.use(st=4): s = A.Sheets(k); ad(i17, n, b, 20, 'linen'); s.emit()
    # stern post, radiator, shaft
    e = P[-1]; k.ext([(-96.2, 62.0), (-97.0, 62.0), (-97.0, 78.4), (-96.2, 78.4)], -2.3, 2.3, 'ash', 'y', bev=0.0)
    k.turn([(109.9, 13.25), (109.9, 0)], 'honey', 76, c=(0, 0, 61.7), sa=30)
    with k.use(tone=0.05): k.turn([(109.7, 5.2), (110.5, 5.1), (110.7, 4.7), (110.7, 3.2), (110.3, 3.0), (110.3, 1.5)], 'panel', 34, c=(0, 0, 60.0))
    k.turn([(113.2, 0), (113.2, 1.5), (106.5, 1.6)], 'steel', 16, c=(0, 0, 60.0), upto=2)
    for a_ in range(8): q = math.radians(a_ * 45 + 20); k.bolt((110.7, 4.0 * math.cos(q), 60 + 4.0 * math.sin(q)), (1, 0, 0), r=0.26, h=0.25)
    # cylinder-head blisters, pressed out of the cowl sheet: they begin behind the ring seam and run out on the deck. Holes in the outer face
    for m in (0, 1):
        with (k.mirror() if m else k.at()), k.use(perf=1.0, px=94.6, pz=78.4, prx=7.2, prz=3.1, td=1.5): A.skin(k, np.stack([blister(x) for x in (103.5, 103.4, 103.1, 102.5, 101.6, 100.4, 99, 96, 93, 90, 87, 82, 77, 72, 68)]), 'panel', flip=True, sa=60, tol=0.8)
    # headrest fairing: a teardrop from the back of the cockpit
    st = [(30.6, 7.4, 6.4), (29.5, 7.6, 6.6), (26, 7.5, 6.4), (20, 7.0, 5.4), (12, 6.1, 4.0), (4, 5.0, 2.5), (-4, 3.8, 1.1), (-11, 2.6, 0.1)]; th = np.linspace(0, np.pi, 23)
    def ring_(x, w, h): z0 = top(x, w) - 0.4; zt = max(80.0 + h * 0.74, z0 + 0.2); return np.column_stack([np.full(23, x), w * np.cos(th), z0 + (zt - z0) * np.sin(th) ** 0.9])
    Q = np.stack([ring_(*q) for q in st])
    with k.use(st=7, tone=-0.02): A.skin(k, Q, 'linen', flip=True, sa=60)
    bt = np.column_stack([np.full(4, st[0][0]), np.linspace(-st[0][1], st[0][1], 6)[1:-1], np.full(4, Q[0][0, 2])]); lo = np.vstack([Q[0], bt, Q[0][:1]]); cen = np.array([0, 0, lo[:, 2].mean()])
    def lp(x, f): q = lo.copy(); q[:, 1:] = cen[1:] + (lo[:, 1:] - cen[1:]) * f; q[:, 0] = x; return q
    with k.use(hand=0.5, td=1.4): A.skin(k, np.stack([lp(32.5, 0.0), lp(32.45, 0.45), lp(32.1, 0.8), lp(31.4, 0.97), lp(30.6, 1.0)]), 'leather', flip=True, sa=75)
    # fuel sump under the belly, drain cock, petrol filler, radiator cap
    th = np.linspace(np.pi, 2 * np.pi, 11); st = [(76, 0.5, 0.2), (74, 5, 1.6), (68, 7.5, 2.7), (60, 7.5, 2.7), (54, 5.5, 1.7), (50, 0.5, 0.2)]
    A.skin(k, np.stack([np.column_stack([np.full(11, x), w * np.cos(th), float(BF[2](x)) + 0.7 + (h + 0.7) * np.sin(th)]) for x, w, h in st]), 'panel', flip=True, sa=70)
    k.turn([(38.2, 0), (38.2, 0.4), (36.3, 0.4), (35.9, 0.7), (35.2, 0.7), (35.2, 0)][::-1], 'brassy', 10, axis='z', c=(66, 0, 0), upto=1)
    k.turn([(78.6, 2.4), (81.7, 2.4), (81.8, 1.9), (82.3, 1.8), (82.6, 1.2), (82.6, 0)][::-1], 'black', 18, axis='z', c=(103.5, 0, 0.2), upto=2)
    for q in (0, 90): 
        with k.at((103.5, 0, 82.6), geo.rot('z', q)): k.box(-2.1, -0.28, -0.1, 2.1, 0.28, 0.45, 'black', bev=0.1, upto=0)
    louvres(k); exhausts(k); details(k)


def blister(x, n=17):
    """section of a cylinder-head blister at x, from its outer foot (on the skin, rising towards the tail) over the crest to its inner foot on the deck. Both
    feet lie 0.3 u under the skin; the flank is tangent to the side, the inner end runs out on the deck in a hollow"""
    f = math.sqrt(max(1 - ((x - 99) / 4.5) ** 2, 0)) if x > 99 else min(1.0, (x - 68) / 22.0); zo = float(np.interp(x, [68, 90, 98, 104], [78.0, 74.6, 73.3, 73.0])); yi = float(np.interp(x, [68, 84, 104], [9.0, 7.5, 7.0]))
    s = A.body_section(*[float(q(x)) for q in BF[1:]], n1=3, n2=3, n3=90)[5:]; z, y = s[:, 1], s[:, 0]; s = np.vstack([[np.interp(zo, z, y), zo], s[(z > zo) & (y > yi)], [yi, np.interp(-yi, -y, z)]]); s = (s - [0, 62]) * (1 - 0.3 / np.hypot(s[:, 0], s[:, 1] - 62))[:, None] + [0, 62]
    a = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(s, axis=0), axis=1))]); u = np.linspace(0, 1, n); flat = np.column_stack([np.interp(u * a[-1], a, s[:, i]) for i in (0, 1)]); O, I = flat[0], flat[-1]; C = np.array([O[0] - 3.3, 81.6]); w = C[0] - I[0]
    def her(p, q, dp, dq, t): t = t[:, None]; return p * (1 + 2 * t) * (1 - t) ** 2 + dp * t * (1 - t) ** 2 + q * t * t * (3 - 2 * t) + dq * t * t * (t - 1)
    v = np.minimum(u * 2, 1); t1 = np.array([-6.2, 0.0]); full = np.where(u[:, None] < 0.5, her(O, C, np.array([1.2, 1.7 * (C[1] - O[1])]), t1, v), her(C, I, t1, (I - flat[-2]) / np.linalg.norm(I - flat[-2]) * w * 1.1, np.maximum(u * 2 - 1, 0)))
    return np.column_stack([np.full(n, x), flat + (full - flat) * f])


DOOR = [(93.0 + 8.4 * math.cos(q), 57.2 + 8.5 * math.sin(q)) for q in np.linspace(-np.pi / 2, np.pi / 2, 19)] + [(77.6, 65.7), (76.2, 65.2), (75.6, 63.8), (75.6, 50.6), (76.2, 49.2), (77.6, 48.7), (93.0, 48.7)]          # outline (x, z)


def stud(k, p, n, r=0.17, h=0.15, mat='steel', upto=0):
    """a small round head for places where a full bolt would be wasted: five sides"""
    with k.at(p, geo.look_frame(n)): k.turn([(-0.03, r), (h * 0.7, r * 0.75), (h, 0)], mat, 5, upto=upto, share=('stud', mat, r))


def plate(k, p, n, x, w=2.6, h=1.5, t=0.35, **kw):
    """a strut plate with two studs"""
    A.fitting(k, p, n, x, w, h, t, bolts=0, **kw); n = np.asarray(n, float) / np.linalg.norm(n); x = np.asarray(x, float); x = x - n * (x @ n); x /= np.linalg.norm(x); [stud(k, np.asarray(p, float) + n * t + (x * (w / 2 - 0.45) + np.cross(n, x) * (h / 2 - 0.4)) * a, n, 0.22, 0.2) for a in (-1, 1)]


def spot(k, p, n, rx, ry=None, u=(1, 0, 0), m=8, upto=0, key='spot'):
    """a small dark hole: a flat oval card on the skin at p, normal n, half axes rx along u and ry across"""
    n = np.asarray(n, float) / np.linalg.norm(n); u = np.asarray(u, float); u = u - n * (u @ n); u /= np.linalg.norm(u); t = np.arange(m) * 2 * np.pi / m; q = np.column_stack([np.cos(t), np.sin(t)])
    pc = G.Piece(); c = pc.chart(0.5, 0.5, 'void'); pc.put(np.asarray(p, float) + n * 0.03 + np.outer(q[:, 0] * rx, u) + np.outer(q[:, 1] * (ry or rx), np.cross(n, u)), q * 0.5 + 0.5, [(0, i, i + 1) for i in range(1, m - 1)], c, 20.0); k.emit(pc, upto, key)


def louvres(k):
    """pressed cooling louvres: half a lens of sheet over a slit. On the doors the slits face forward and catch the slipstream, under the belly they face aft"""
    def lv(p, n, u, L, w=0.85, h=0.27, slit=0.13):
        n = np.asarray(n, float) / np.linalg.norm(n); u = np.asarray(u, float); u = u - n * (u @ n); u /= np.linalg.norm(u); s = np.cross(n, u); t = np.array((-1, -0.82, 0, 0.82, 1) if k.lod == 0 and w < 1 else (-1, -0.72, 0.72, 1)); m = len(t)          # u: long axis, s: towards the closed edge
        a = t * L / 2; e = np.sqrt(np.clip(1 - np.abs(t) ** 3.2, 0, 1)); g = lambda f, c, z: np.column_stack([a * f, c, z])
        with k.at(p, np.stack([u, s, n], 1)):
            r = [g(1, -w / 2 + slit * e, h * e), g(0.98, -w / 2 + slit + (w - slit) * 0.45 * e, h * 0.92 * e), g(0.96, -w / 2 + slit + 0.05 + (w - slit - 0.05) * e, -0.02 * e)]; i = np.arange(m - 1); q = np.vstack([np.vstack([np.column_stack([i + o, i + 1 + o + m, i + 1 + o]), np.column_stack([i + o, i + o + m, i + o + 1 + m])]) for o in (0, m)])[:, ::-1]
            pc = G.Piece(); c = pc.chart(L, w + h, 'panel'); pc.put(np.vstack(r), np.column_stack([np.tile((t + 1) / 2, 3), np.repeat([1, 0.45, 0], m)]), q, c, 75.0, row=1); k.emit(pc, 1, ('lv', round(L, 1)))
            pc = G.Piece(); c = pc.chart(0.5, 0.5, 'void'); q = np.vstack([np.column_stack([i, i + 1, i + 1 + m]), np.column_stack([i, i + 1 + m, i + m])]); pc.put(np.vstack([g(1, 0 * e - w / 2 - 0.03, 0.02 * e), r[0]]), np.column_stack([np.tile((t + 1) / 2, 2), np.repeat([0, 1], m)]), q, c, 20.0); k.emit(pc, 1, 'lvv')
    for m in (0, 1):
        with (k.mirror() if m else k.at()):
            for r in range(3):
                for c in range(6): x, z = 88.2 - c * 2.0, 61.6 - r * 4.1; lv((x, side(x, z), z), (0, 1, 0), (0, 0, -1), 3.8)
            # a raised lip runs round the door
            o = np.array(DOOR); o = np.vstack([np.linspace(p, q, 2 + int(np.linalg.norm(q - p) / 6), endpoint=False) for p, q in zip(o[:-1:(1, 2)[k.lod > 0]], np.roll(o, -1, 0)[(0, 1)[k.lod > 0]:-1:(1, 2)[k.lod > 0]])]) if k.lod < 2 else o[::6]; n = len(o); c0 = np.array([88.6, 57.2]); L = [np.array([(x, side(x, z) + h, z) for x, z in c0 + (o - c0) * f]) for f, h in ((1.0, -0.03), (0.992, 0.13), (0.955, -0.03))]
            i = np.arange(n); L = [np.vstack([q, q[:1]]) for q in L]; F = np.vstack([np.vstack([np.column_stack([i + o_, i + o_ + n + 1, i + o_ + n + 2]), np.column_stack([i + o_, i + o_ + n + 2, i + o_ + 1])]) for o_ in (0, n + 1)]); pc = G.Piece(); c = pc.chart(80, 1.0, 'panel'); pc.put(np.vstack(L), np.column_stack([np.tile(np.linspace(0, 1, n + 1), 3), np.repeat([0, 0.35, 1], n + 1)]), F, c, 50.0)
            with k.use(wear=0.3): k.emit(pc, 1, 'lip2')
            for r in range(8):
                for c, y in enumerate((2.6, 7.2, 11.4)):
                    x = 100.5 - r * 1.9; s = sec(x); z = lambda q: float(np.interp(q, s[:8, 0], s[:8, 1])); d = z(y + 0.4) - z(y)
                    if m or c or r != 4: lv((x, y, z(y)), (0.10, d, -0.4), (0, 0.4, d), 3.7, 1.0, 0.42, 0.12)
    s = sec(92.9); spot(k, (92.9, 2.9, np.interp(2.9, s[:8, 0], s[:8, 1])), (0.1, 0.05, -1), 0.65, 1.15, m=12, upto=1, key='oval')
    # pressed cover under the chin, over the ring seam, with a clip at each end
    y = np.concatenate([[-6.5, -6.3, -5.8], np.linspace(-5, 5, 7), [5.8, 6.3, 6.5]]); up = lambda t: np.sqrt(np.clip(1 - (1 - np.clip(t / 0.8, 0, 1)) ** 2, 0, 1)); P = []
    skin = lambda x, y: (lambda q: np.interp(np.abs(y), q[:24, 1], q[:24, 2]))(nose_row(x, np.linspace(0, np.pi, 81)))
    for x in (101.5, 101.65, 102.1, 103.5, 104.9, 105.35, 105.5): z = skin(x, y); n = np.column_stack([y, z - 61.7]); n /= np.linalg.norm(n, axis=1)[:, None]; h = 0.95 * np.minimum(up(min(x - 101.5, 105.5 - x)), up(6.5 - np.abs(y))) - 0.05; P.append(np.column_stack([np.full(len(y), x), np.column_stack([y, z]) + n * h[:, None]]))
    A.skin(k, np.stack(P), 'panel', sa=60, flip=False, upto=2)
    for s_ in (1, -1):
        y = 7.1 * s_; z = float(skin(103.6, y)); n = np.array([0, y, z - 61.7])
        A.fitting(k, (103.6, y, z), n, (0, 1, 0), 1.7, 1.1, 0.16, 'panel', bolts=0); [stud(k, np.array([103.6 + d, y, z]) + n / np.linalg.norm(n) * 0.16, n) for d in (-0.35, 0.35)]


PORTS = (99.0, 90.8, 87.4, 78.8)          # exhaust ports: the elbow's, one, a pair (the pictures show no more)
PIPE_Z = lambda x: np.interp(x, [20, 50, 90], [66.8, 67.1, 67.5])


def exhausts(k):
    """one collector on each side, fed by an elbow and three stubs out of pointed openings; it ends in a flat horizontal duck-bill with slots"""
    ir = 1.75; y = lambda x: side(x, 67.0) + 1.0 + ir; rad = lambda x: np.interp(x, [87, 95], [ir, 1.25])
    arch = [(-1.3, 69.5), (1.3, 69.5), (1.3, 70.7), (0.85, 71.9), (0, 72.9), (-0.85, 71.9), (-1.3, 70.7)]
    for m in (0, 1):
        with (k.mirror() if m else k.at()):
            for i, x in enumerate(PORTS):
                q = np.array([(x + d, side(x + d, z) + 0.12, z) for d, z in arch]); pc = G.Piece(); c = pc.chart(2.6, 3.4, 'void'); pc.put(np.vstack([q, [(x, side(x, 71.2) + 0.12, 71.2)]]), [((d + 1.3) / 2.6, (z - 69.5) / 3.4) for d, z in arch + [(0, 71.2)]], [(7, (j + 1) % 7, j) for j in range(7)], c, 30.0); k.emit(pc, 1, 'port')
                pc = G.Piece(); c = pc.chart(12, 0.7, 'panel'); o = np.array([(d * 1.24, 71 + (z - 71) * 1.17) for d, z in arch]); w = np.array([(x + d, side(x + d, z), z) for d, z in o]); g = np.arange(8) / 7.0; j = np.arange(7)          # rolled lip: a ridge of two faces round the opening
                V = np.vstack([np.vstack([p, p[:1]]) for p in (q, (q + w) / 2 + [0, 0.19, 0], w - [0, 0.05, 0])]); pc.put(V, np.column_stack([np.tile(g, 3), np.repeat([0, 0.5, 1.0], 8)]), np.vstack([np.column_stack([j + h, j + h + 9, j + h + 1])[:, ::-1] for h in (0, 8)] + [np.column_stack([j + h, j + h + 8, j + h + 9])[:, ::-1] for h in (0, 8)]), c, 70.0, row=1); k.emit(pc, 0, 'lip')
            with k.use(wear=0.5, rust=0.55, oil=0.1, heat=0.4):
                x = PORTS[0]; pts = [(x, side(x, 71) - 1.2, 71.15), (x, side(x, 71) + 0.5, 70.95), (x - 0.2, y(x) - 1.0, 69.8), (x - 1.6, y(x) - 0.3, 68.2), (x - 4.2, y(x) - 0.1, 67.6), (90, y(90), 67.5), (75, y(75), 67.35), (60, y(60), 67.2), (47, y(47), PIPE_Z(47)), (37.4, y(37.4), PIPE_Z(37.4))]
                f = G.smooth_path(pts, 4); a = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(f, axis=0), axis=1))]); k.pipe(pts, ir, 'exhaust', n=17, steps=3, caps=False, share='ex', scale=list(rad(np.interp(np.linspace(0, a[-1], 40), a, f[:, 0])) / ir))
                for x in PORTS[1:]: k.pipe([(x, side(x, 71) - 1.0, 70.75), (x, side(x, 71) + 0.6, 70.35), (x - 0.5, y(x) - 1.3, 69.5), (x - 1.0, y(x) - 0.6, 68.2)], 1.15, 'exhaust', n=12, steps=2, caps=False, share='stub', upto=2)
                # duck-bill: the lower edge runs on straight, the top slopes down to it
                B_ = [(38.4, 1.86, 1.86), (36, 1.84, 1.84), (30, 2.0, 1.6), (24, 2.5, 1.1), (19, 2.9, 0.6), (16.7, 3.0, 0.35)]; yc = lambda x, w: y(max(x, 24)) + (w - 1.86) * 0.7; zb = PIPE_Z(36) - 1.86; th = np.linspace(0, 2 * np.pi, 21)
                bill = lambda x, w, h, t, g=0.0: np.column_stack([np.full(np.shape(t), x), yc(x, w) + (w + g) * np.cos(t), zb + h + (h + g) * np.sin(t)])
                with k.use(hand=0.35, oil=0.0, heat=0.0): A.skin(k, np.stack([bill(*q, th) for q in B_] + [bill(16.7, 3.0, 0.35, th) * [1, 1, 0] + [0, 0, zb + 0.35]]), 'exhaust', sa=60, flip=True, share='bill', cols=[q for q in range(21) if q in (0, 1, 5, 9, 10, 11, 15, 19, 20) or k.lod == 0 or (k.lod == 1 and q % 2)])          # a narrow facet stays on the sharp edges; the burnt end is paler than its slots
                c = (0, y(37.8), PIPE_Z(37.8)); k.turn([(37.2, 1.80), (37.2, 2.08), (38.5, 2.08), (38.5, 1.70)], 'black', 18, c=c, upto=1, share='exb')          # clamp with its two-legged stay
                for d in (-2.4, 2.0): k.rod((37.8, c[1] - 1.5, c[2] + 1.2), (37.8 + d, side(37.8 + d, c[2] + 3.0) - 0.1, c[2] + 3.0), 0.16, 'black', n=5, caps=False, upto=0, share='exs')
            W = np.array(B_); g = lambda x, t, e=0.05: bill(x, *(float(np.interp(x, W[::-1, 0], W[::-1, i])) for i in (1, 2)), np.array([t]), e)[0]
            pc = G.Piece(); c = pc.chart(0.5, 0.5, 'void')          # two combs of slots along the outer edge, dashes in the end lip
            for sg in (1, -1):
                for i in range(18): x = 33.0 - 0.88 * i; h = float(np.interp(x, W[::-1, 0], W[::-1, 1])); t0, t1 = sg * math.acos(1 - 0.45 / h), sg * math.acos(max(1 - 1.45 / h, 0)); V = np.array([g(x + d, t) for t in (t0, (t0 + t1) / 2, t1) for d in (-0.13, 0.13)]); q = [(0, 2, 3), (0, 3, 1), (2, 4, 5), (2, 5, 3)]; pc.put(V, [(a if sg > 0 else 1 - a, b) for b in (0, 0.5, 1) for a in (0, 1)], q if sg > 0 else np.array(q)[:, ::-1], c, 20.0)
            for i in range(8): w = yc(16.7, 3.0) + (i - 3.5) * 0.66; e = 0.21 * math.sqrt(1 - ((i - 3.5) / 5) ** 2); V = [(16.67, w + a * 0.24, zb + 0.35 + b * e) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]; pc.put(V, [(0, 0), (1, 0), (1, 1), (0, 1)], [(0, 2, 1), (0, 3, 2)], c, 20.0)
            k.emit(pc, 0, 'slots')


def details(k):
    for m in (0, 1):
        with (k.mirror() if m else k.at()):
            k.pipe([(16.5, side(17, 47.5) - 0.2, 48.6), (16.5, side(17, 47.5) + 1.3, 48.2), (16.6, side(17, 46) + 1.7, 45.4), (19.6, side(17, 46) + 1.7, 44.9), (22.8, side(17, 46) + 1.7, 45.2), (22.9, side(23, 47.5) + 1.3, 48.0), (22.9, side(23, 47.5) - 0.2, 48.4)], 0.3, 'black', n=6, steps=2, upto=1, share='step')          # lifting handle
            k.ext(G.rounded([(86, 47.5), (90, 47.0), (87.6, 42.2), (85.6, 42.4)], 0.6, 2), side(88, 46) - 0.1, side(88, 46) + 0.35, 'black', 'y', bev=0.1, upto=1, share='tri')
            [k.bolt((x, side(88, 46) + 0.35, z), (0, 1, 0), r=0.24, h=0.22) for x, z in ((86.9, 46.6), (88.7, 46.3), (87.0, 43.2))]; spot(k, (87.4, side(88, 46) + 0.36, 44.9), (0, 1, 0), 0.5)
    # tail skid: ash leg with an iron shoe on a pivot, bungee in the fuselage
    with k.use(gx=0.4, gz=0.9, mud=6.0, mz=48.0): A.strut(k, (-75.0, 0, 60.5), (-81.6, 0, 50.0), 2.6, 1.8, 'ash', taper=0.8, st=4)
    with k.use(mud=8, mz=48.0): k.pipe([(-78.6, 0, 52.6), (-80.4, 0, 50.0), (-82.4, 0, 49.6), (-84.0, 0, 50.6)], 0.8, 'black', steps=3, sec=[(-1.0, -0.3), (1.0, -0.3), (1.0, 0.3), (-1.0, 0.3)], up=(0, 0, 1), upto=2)


def notch(edge, ys, d):
    """a trailing edge edge(y) pulled in between the ribs ys: by up to d in a full bay, less in a short one"""
    ys = np.asarray(ys, float); full = np.median(np.diff(ys))
    def f(y): i = int(np.clip(np.searchsorted(ys, y) - 1, 0, len(ys) - 2)); w = ys[i + 1] - ys[i]; return float(edge(y)) + d * min(w / full, 1) * math.sin(math.pi * float(np.clip((y - ys[i]) / w, 0, 1)))
    return f


# tail outlines read off the photographs of the museum machine S.254. ELE: elevator trailing edge (y, x), RUD: rudder (z, x), the ribs at the corners
ELE = [(1.6, -101.0), (4.0, -104.5), (10.0, -109.0), (48.0, -108.8), (55.0, -104.5), (56.5, -91.6)]; HX, ZT = -91.0, 78.4
RUD = [(62.0, -98.4), (64.9, -117.0), (69.2, -121.5), (79.0, -122.6), (88.8, -123.6), (98.6, -124.0), (108.4, -120.2), (109.0, -115.6)]
FIN = A.curve([78.2, 84, 92, 99, 102.2, 103.2], [-49.5, -61.0, -76.4, -88.8, -94.3, -96.2])


@contextlib.contextmanager
def planar(k, x0, x1, z0, z1):
    """fin and rudder: their pictures are laid on straight from the side. Spread row by row, stripes and figures ran crooked on LODs with fewer rows"""
    emit = k.emit
    def put(pc, *a):
        for i, c in enumerate(pc.C):
            q = pc.charts[c[0]]
            if q.get('lift'): V = pc.V[i]; pc.T[i] = np.column_stack([(V[:, 0] - x0) / (x1 - x0), (V[:, 2] - z0) / (z1 - z0)]); q.update(w=abs(x1 - x0), h=z1 - z0)
        emit(pc, *a)
    k.emit = put
    try: yield
    finally: del k.emit


def tail(k):
    # fixed tailplane and elevators: thin symmetrical surfaces with cut tips; ribs 9.5 u apart
    le = lambda y: np.interp(y, [0, 8, 48, 52, 54.5, 55.9, 56.5], [-63.5, -64.0, -82.0, -84.2, -86.8, -89.0, -90.9]); pl = lambda t: (lambda q: np.interp(q, *np.array(t).T))
    rise = lambda c: 0.10 + 0.62 * np.sqrt(np.clip(c, 0, 1)) - 0.10 * c; fall = lambda c: 0.73 * (1 - c) ** 0.8; e = lambda u: math.sqrt(max(1 - u ** 6, 0)) * 0.9 + 0.1
    rb = [4.0, 10.0, 19.5, 29.0, 38.5, 48.0, 55.0]; ee = pl(ELE); en = notch(ee, rb, 1.15); eb = lambda y: en(y) if 4 < y < 55 else float(ee(y))
    for m in (0, 1):
        with (k.mirror() if m else k.at()):
            A.slab(k, np.concatenate([np.arange(0, 50, 8.0), [50, 52, 53.5, 54.7, 55.6, 56.2, 56.5]]), le, lambda y: HX, ZT, rise, e, 'linen', share=('tp', m), r0=0.5, rp=9.5)
            A.slab(k, np.array([1.6] + rb + [55.6, 56.2, 56.5]), lambda y: HX - 0.10, eb, ZT, fall, e, 'linen', share=('el', m), mids=True, r0=0.5, rp=9.5, ctl='elev')
            for y in (8, 26, 46):          # hinge straps
                k.box(HX - 1.6, y - 0.45, ZT - 0.85, HX + 1.4, y + 0.45, ZT + 0.85, 'black', bev=0.12, corner=0, axis='x', upto=1, share='hs')
            A.wire(k, (-78.5, 0.4, 92.6), (-79.0, 11.0, ZT + 0.6)); A.fitting(k, (-79.0, 11.0, ZT + 0.55), (0, 0, 1), (1, 0, 0), 2.0, 1.3, 0.25, bolts=0)
            with k.use(gx=0, gy=1): A.strut(k, (-86.5, side(-86.5, 61.6) - 0.1, 61.8), (-86.0, 31, ZT - 0.5), 1.9, 0.8, 'leg', st=3, n=8, share='ts')
            # rudder lever lying back along the cloth; its two cables run into a slot in the foot plate
            with k.use(ctl='rudder'): A.skin(k, np.stack([np.column_stack([np.full(5, x), [0.2, o, o, 0.2, 0.2], 83.3 + h * np.array([-1, -1, 1, 1, -1])]) for x, o, h in ((-97.4, 0.3, 0.45), (-97.4, 2.2, 0.55), (-98.6, 2.3, 0.55), (-102.5, 1.45, 0.32), (-106.0, 0.62, 0.10))]), 'black', sa=30, upto=1, share='rh', flip=True)
            for d in (-0.25, 0.25): A.wire(k, (-97.6, 2.15, 83.3 + d), (-90.0, 0.8, 82.5 + d * 0.5), r=0.06, turn=0, lod0=d > 0)
            pc = G.Piece(); c = pc.chart(1.6, 0.5, 'void'); pc.put([(x, 0.80, z) for x, z in ((-90.9, 82.2), (-89.3, 82.2), (-89.3, 82.7), (-90.9, 82.7))], [(0, 0), (1, 0), (1, 1), (0, 1)], [(0, 2, 1), (0, 3, 2)], c, 20.0); k.emit(pc, 0, 'slot')
    # fin: cloth up to the bare wooden post that carries the rudder, a painted plate at its foot. Rows run up in z
    zf = float(np.interp(93.6, -FIN(np.linspace(78, 103, 500)), np.linspace(78, 103, 500)))
    with planar(k, float(FIN(78.0)) + 0.2, -93.8, 77.8, zf + 0.2): A.slab(k, np.array([78.0, 79.2, 84, 88, 92, 96, 99, zf - 0.6, zf]), FIN, lambda z: -93.6, 0, rise, lambda u: 1.0, 'linen', axis=2, r0=69.2, rp=9.8)
    with k.use(gx=0, gz=1, bands=0): k.ext([(-93.6, 77.6), (-93.6, zf + 0.15), (-96.6, 103.2), (-96.6, 77.6)], -0.85, 0.85, 'strut', 'y', bev=0.15, share='post')
    k.ext([(-93.6, 78.0), (-93.6, 84.8), (-70.0, 79.7), (-70.0, 78.0)], -0.76, 0.76, 'panel', 'y', bev=0, share='foot', upto=2)
    rl = lambda z: np.interp(z, [61.6, 103.3, 105.6, 107.4, 108.4, 109.0], [-97.45, -97.45, -101.5, -106.0, -109.5, -113.6]); zr = [q[0] for q in RUD]; rt = pl(RUD); rn = notch(rt, zr[2:7], 1.1)
    with planar(k, -97.2, -124.2, 61.8, 109.2): A.slab(k, np.array(zr[:6] + [103.3, 105.4, 107.1, 108.4, 109.0]), rl, lambda z: rn(z) if zr[2] < z < zr[6] else float(rt(z)), 0, fall, e, 'linen2', axis=2, r0=69.2, rp=9.8, mids=True, ctl='rudder')
    for z in (66, 79, 92, 101.0): k.box(-98.6, -1.0, z - 0.45, -95.6, 1.0, z + 0.45, 'black', bev=0.12, corner=0, axis='x', upto=1, share='hs2')


def gear(k):
    wx, wz, R = 85.2, 13.1, 13.1
    for m in (0, 1):
        with (k.mirror() if m else k.at()):
            ap = np.array([85.4, 25.6, 12.6]); f = np.array([87.6, 14.6, 45.0]); r = np.array([56.8, 14.4, 43.6])
            e2 = f - np.array([ap[0], 25.6, wz]); e2[0] = 0; e2 /= np.linalg.norm(e2); fr_ = np.stack([[1.0, 0, 0], np.cross(e2, [1.0, 0, 0]), e2], 1)          # x along the aircraft, z up the leaning V
            hw = 2.05; o = np.array([85.2, 0.3]); tf, tr = np.array([88.4, 38.0]), np.array([54.6, 36.6]); d1, d2 = tf - o, tr - o; d1 /= np.linalg.norm(d1); d2 /= np.linalg.norm(d2); p1, p2 = np.array([d1[1], -d1[0]]), np.array([-d2[1], d2[0]])          # outward sides
            a0, a1 = math.atan2(p1[1], p1[0]), math.atan2(p2[1], p2[0]) - 2 * math.pi * (math.atan2(p2[1], p2[0]) > 0); arc = [o + 4.0 * np.array([math.cos(q), math.sin(q)]) for q in np.linspace(a0, a1, 11)]
            den = d1[0] * d2[1] - d1[1] * d2[0]; w_ = (o - p2 * hw) - (o - p1 * hw); t_ = (w_[0] * d2[1] - w_[1] * d2[0]) / den; cr = o - p1 * hw + d1 * t_          # where the legs' inner sides meet
            pl = [tf + p1 * hw, o + p1 * hw + d1 * 12] + arc + [o + p2 * hw + d2 * 12, tr + p2 * hw, tr - p2 * hw, cr, tf - p1 * hw]; rd = [0, 8.0] + [0] * 11 + [8.0, 0, 0, 3.6, 0]
            with k.at((0, 25.55, wz), fr_), k.use(mud=8.0, gx=0, gz=1, wear=0.8): k.ext(G.rounded(pl, rd, 4), -0.9, 0.9, 'leg', 'y', bev=0.52, sa=80)
            with k.use(mud=9.0):
                for x in (83.6, 87.0): plate(k, (x, 24.62, 16.6), (0, -1, 0.07), (1, 0, 0), 2.4, 1.4, 0.25)          # wire plates on the legs' inner faces
                k.turn([(26.4, 1.35), (28.2, 1.35)], 'black', 14, axis='y', c=(wx, 0, wz), upto=2, share='axb')
                for i, dz in enumerate((-1.3, 0, 1.3)): k.torus(2.3, 0.42, 'bungee', axis='y', c=(wx + 0.2, 26.95 + 0.18 * (i % 2), wz + dz * 0.32), n=9, m=4, upto=1, share='bg')
            with k.use(mud=5.0, cx=wx, cz=wz): A.wheel(k, 29.85, R, 3.0, wx, wz, n=57)
            with k.at((wx - 5.2, 31.6, wz + 5.6)): k.turn([(-0.5, 0), (-0.5, 0.95), (0.05, 0.95), (0.05, 0.75), (-0.3, 0.7), (-0.3, 0)], 'black', 14, axis='y', upto=1, share='valve')
            A.wire(k, (87.0, 24.2, 16.9), (87.2, -13.6, 43.6), r=0.1); A.wire(k, (83.6, 24.2, 16.9), (85.6, -13.6, 43.4), r=0.1)
    with k.use(mud=9.0): k.rod((wx, -32.8, wz), (wx, 32.8, wz), 0.95, 'steel', n=12)
    # fabric-laced fairing over axle and spreaders
    c = np.linspace(0, 2 * np.pi, 15); X = np.cos(c); Yy = np.sin(c) * (1 - 0.35 * -X * -1) * 1.0
    with k.use(mud=9.0, tone=-0.12): A.skin(k, np.stack([np.column_stack([wx + 4.6 * X - 0.5, np.full(15, y), wz + 0.4 + 1.15 * np.sin(c) * (0.75 + 0.25 * X) + 0.12 * math.sin(y * 0.9)]) for y in np.linspace(-24.9, 24.9, 13)]), 'cover', flip=True, sa=75, tol=0.8)


# ---------------------------------------------------------------- gun, sights, cockpit
def vickers(k):
    """Vickers Mk I aircraft gun with louvred casing, on the centre line; bore at z 83.0"""
    with k.at((0, GY, 83.0)), k.use(td=2.2, wear=1.1, oil=0.5, rust=0.12):
        k.turn([(99.8, 0.35), (99.8, 0.95), (98.8, 1.25), (97.6, 1.25), (97.6, 1.0), (96.9, 1.0), (96.9, 1.75), (96.3, 1.92), (78.6, 1.92), (78.0, 1.75)], 'gun', 20)
        k.turn([(99.9, 0.40), (97.0, 0.38)], 'void', 10, upto=1)
        for a in (0, 1, 2, 3, 4, 8, 9):          # the casing's long louvres (none where nobody can see them)
            with k.at((0, 0, 0), geo.rot('x', a * 36 + 18)):
                for x in (81.2, 86.4, 91.6): k.box(x, -0.22, 1.80, x + 4.2, 0.22, 2.10, 'gun', bev=0, corner=0, axis='x', upto=0, share='lou'); k.box(x + 0.2, 0.24, 1.78, x + 4.0, 0.42, 1.945, 'void', bev=0, corner=0, axis='x', upto=0, share='lov')
        k.box(60.4, -1.45, -3.3, 78.6, 1.45, 1.35, 'gun', bev=0.16, corner=0.2, axis='x')          # receiver
        k.box(61.0, -1.30, 1.3, 70.4, 1.30, 1.85, 'gun', bev=0.18, corner=0.35, axis='x'); k.box(70.7, -1.40, 1.3, 77.6, 1.40, 1.95, 'gun', bev=0.18, corner=0.35, axis='x')          # top covers
        k.rod((70.55, -1.55, 1.45), (70.55, 1.55, 1.45), 0.26, 'steel', n=8, upto=1)
        for x in (62, 77): [k.bolt((x, s * 1.45, z), (0, s, 0), r=0.24, h=0.14, mat='gun', kind='rivet') for s in (1, -1) for z in (-2.7, 0.8)]
        k.box(73.0, -3.4, -1.7, 76.6, 3.6, 0.2, 'gun', bev=0.16, axis='y'); k.box(73.4, -3.42, -1.35, 76.2, -3.3, -0.15, 'void', bev=0, corner=0, axis='y', upto=0)          # feed block
        with k.at((64.0, -1.45, -0.2)): k.rod((0, 0.1, 0), (0, -0.6, 0), 0.7, 'steel', n=12, bev=0.1, upto=1); k.ext(G.rounded([(-0.45, -0.5), (0.5, -0.5), (3.6, 1.1), (3.5, 2.0), (2.6, 2.0), (-0.45, 0.6)], 0.35, 2), -1.05, -0.65, 'steel', 'y', bev=0.08, upto=2); k.rod((3.1, -0.9, 1.55), (3.1, -2.4, 1.55), 0.42, 'board', n=9, bev=0.12, upto=1)          # crank handle
        k.box(59.7, -1.25, -3.0, 60.5, 1.25, 1.1, 'steel', bev=0.14, axis='x')          # back plate, trigger motor
        k.box(58.9, -1.9, -2.0, 59.8, 1.9, -0.6, 'gun', bev=0.2, corner=0.3, axis='y', upto=1); [k.bolt((58.9, a, -1.3), (-1, 0, 0), r=0.32, h=0.25, mat='steel') for a in (-1.35, 1.35)]; k.box(58.1, -0.4, -1.75, 58.9, 0.4, 0.5, 'steel', bev=0.12, axis='z', upto=1)          # rear cross-piece and trigger bar
        k.ext(G.rounded([(61.5, -2.3), (71.0, -2.0), (71.0, 0.0), (61.5, 0.3)], [0.9, 0.4, 0.4, 0.9], 3), 1.45, 2.45, 'gun', 'y', bev=0.2, upto=2)          # box of the fusee spring, on the port side
        k.pipe([(58.2, 0, -1.2), (57.2, 0.1, -1.7), (56.8, 0.4, top(56.8, 2.6) - 83.1)], 0.13, 'black', n=6, upto=1); k.turn([(0.12, 0), (0.12, 0.3), (-0.1, 0.42)], 'black', 8, axis='z', c=(56.8, 0.4, top(56.8, 2.6) - 83.0), upto=0)          # trigger cable through a grommet to the stick
        # rear sight leaf folded, front ring sight on its bracket, rear bead
        k.box(61.4, -0.55, 1.8, 64.4, 0.55, 2.15, 'gun', bev=0.08, axis='x', upto=1)
        with k.use(wear=0.8):
            k.box(92.6, -0.35, 1.8, 93.6, 0.35, 2.7, 'black', bev=0.1, axis='z', upto=1)
            for r, w in ((2.0, 0.13), (0.62, 0.10)): k.torus(r, w, 'black', axis='x', c=(93.1, 0, 4.45), n=28 if r > 1 else 16, m=5, upto=1)
            for a in (45, 135, 225, 315): q = math.radians(a); k.rod((93.1, 0.62 * math.cos(q), 4.45 + 0.62 * math.sin(q)), (93.1, 1.95 * math.cos(q), 4.45 + 1.95 * math.sin(q)), 0.07, 'black', n=4, upto=0, caps=False)
            k.rod((63.6, 0, 1.9), (63.6, 0, 4.3), 0.16, 'black', n=6, upto=1); k.turn([(63.3, 0), (63.36, 0.26), (63.6, 0.34), (63.84, 0.26), (63.9, 0)][::-1], 'brass', 8, c=(0, 0, 4.45), upto=1)
    # mounts, belt chute from the magazine and the empty-belt chute
    with k.at((0, GY, 0)), k.use(td=1.5):
        for x in (62.2, 79.6): k.ext(G.rounded([(-2.3, 78.6), (2.3, 78.6), (1.75, 81.6), (-1.75, 81.6)], 0.25, 2), x - 0.6, x + 0.6, 'black', 'x', bev=0.1, upto=2)
        for g, st in ((1, ((3.3, 4.4, 81.4), (3.4, 4.6, 80.4), (3.6, 4.8, 79.0))), (-1, ((3.3, 4.9, 83.2), (3.6, 6.1, 81.8), (4.0, 6.8, 78.6)))):          # empties to port, the belt comes in from starboard
            P = np.stack([np.column_stack([[73.0, 76.6, 76.6, 73.0, 73.0], g * np.array([y0, y0, y1, y1, y0]), [z] * 5]) for y0, y1, z in st]); A.skin(k, np.concatenate([np.tile(P[:1].mean(1, keepdims=True), (1, 5, 1)), P]), 'gun', sa=30, flip=g > 0, upto=2)
        k.belt([(-3.0, 82.95), (-4.1, 82.8), (-5.4, 81.9)], 73.6, (2.25, 0.235, 0.17, 1.7, 1.9, 0.155, 3.1), 0.62, link='webbing', mats=('case', 'copper'), upto=0, lite=True, n=5)


def aldis(k):
    """Aldis tube sight to starboard of the gun, on two rings"""
    y, z = 3.7, 87.5
    with k.use(td=1.8, wear=0.9, oil=0.1, rust=0.05):
        k.turn([(86.5, 0.90), (86.8, 0.92), (86.8, 1.08), (85.6, 1.08), (85.4, 0.98), (57.8, 0.98), (57.6, 1.08), (56.6, 1.08), (56.6, 0.86), (57.0, 0.82)], 'black', 27, c=(0, y, z)); k.turn([(86.6, 0.95), (86.6, 0)], 'lens', 30, c=(0, y, z), upto=2); k.turn([(56.95, 0), (56.95, 0.9)], 'lens', 30, c=(0, y, z), upto=2); k.turn([(56.92, 0), (56.92, 0.35)], 'alu', 16, c=(0, y, z), upto=0)          # the bright spot is the picture seen through it
        for x in (81.0, 65.5):
            k.turn([(x - 0.5, 0.96), (x - 0.5, 1.3), (x + 0.5, 1.3), (x + 0.5, 0.96)], 'steel', 16, c=(0, y, z), upto=1); zt = top(x, y)
            k.rod((x, y, z - 1.2), (x, y - 1.2, zt - 0.3), 0.3, 'black', n=7, upto=2); k.rod((x, y, z - 1.2), (x, y + 1.6, zt - 0.3), 0.3, 'black', n=7, upto=2)


def cockpit(k, art):
    # padded coaming along the opening; it dips where the gun's back plate comes through
    u = np.linspace(0, 1, 121); xs = CK0 - (CK0 - CK1 - 0.6) * (0.5 - 0.5 * np.cos(np.pi * u)); q = np.array([(x + 0.1, float(ck_half(x)), top(x, float(ck_half(x))) + 0.2) for x in xs]); q[0, 1] = 0.0; q = np.vstack([q[::-1] * [1, -1, 1], q[1:]]); a = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]); q = np.column_stack([np.interp(np.linspace(0, a[-1], 59), a, c) for c in q.T])          # even steps of a unit
    q[:, 2] -= 0.55 * np.exp(-((q[:, 1] - GY) / 1.9) ** 2) * (q[:, 0] > 48); d = np.gradient(q, axis=0)[:, :2]; o = np.column_stack([d[:, 1], -d[:, 0]]); o *= np.sign((o * (q[:, :2] - [42, 0])).sum(1))[:, None]; o /= np.linalg.norm(o, axis=1)[:, None]; n = len(q); i = np.arange(n)
    rr = np.interp(q[:, 0], [44, 53], [0.80, 0.62]) * (1.03 + 0.08 * np.sin(i * 1.9) * np.sin(i * 0.47 + 1) + 0.04 * np.sin(i * 2.7)); a = np.radians(np.linspace(-36, 216, 10)); P = np.stack([np.column_stack([q[:, :2] + o * (rr * math.cos(t))[:, None], q[:, 2] + rr * math.sin(t)]) for t in a], 1)          # the roll's underside is never seen
    with k.use(td=1.6, hand=0.6, wear=1.0): A.skin(k, P, 'pad', sa=80, flip=True, tol=1.2)
    # its leather skirt on the deck, studded and laced
    m = np.flatnonzero((q[:, 0] < 50.2) & (q[:, 0] > 31.6)); on = lambda p, h: np.column_stack([p, [top(*c) + h for c in p]])
    for m in (m[q[m, 1] > 0], m[q[m, 1] < 0]):
        c = q[m, :2]; g = o[m]; port = q[m[0], 1] > 0
        with k.use(td=1.2, hand=0.5): A.skin(k, np.stack([on(c + g * w, h) for w, h in ((0.2, 0.10), (1.4, 0.12), (2.25, 0.11), (2.35, -0.03))], 1), 'leather', sa=60, flip=False, upto=1, share='skirt')
        L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]); e = np.linspace(0.8, L[-1] - 0.8, 9); at = lambda e, w: np.array([[np.interp(v, L, (c + g * w)[:, z]) for z in (0, 1)] for v in e])
        for p in on(at(e, 1.85), 0.10): stud(k, p, (0, 0, 1), 0.2, 0.18, 'brass')
        e2 = np.sort(np.concatenate([e, (e[1:] + e[:-1]) / 2])); w = np.where(np.arange(len(e2)) % 2, 2.5, 1.75); k.pipe(np.array([on(at([v], b), 0.22)[0] for v, b in zip(e2, w)]), 0.07, 'webbing', n=4, steps=1, caps=False, upto=0, share='cord')
    # wing cut-out: leather pad along the centre section's trailing edge
    a_, b_ = zu(52.0), zu(52.0, False); t = np.linspace(0, 2 * np.pi, 15)[:-1]; ov = [(1.45 * math.cos(q), ((b_ - a_) / 2 + 0.42) * math.sin(q)) for q in t]
    ys = np.array([-13.3, -13.1, -12.4, -11.4, -9, -6, -3, 0, 3, 6, 9, 11.4, 12.4, 13.1, 13.3]); w = np.array([0.15, 0.55, 0.86, 1.0, 1.04, 0.98, 1.03, 1.0, 1.05, 0.98, 1.03, 1.0, 0.86, 0.55, 0.15]); P = np.stack([np.column_stack([float(u_te(abs(y))) + 0.1 - np.array(ov)[[*range(14), 0], 0] * f, np.full(15, y), (a_ + b_) / 2 + 0.05 * math.sin(y * 1.7) + np.array(ov)[[*range(14), 0], 1] * f]) for y, f in zip(ys, w)])
    with k.use(td=1.6, hand=0.35): A.skin(k, P, 'pad', sa=80, flip=False)
    # windscreen: sheet frame with open panes (glass is a separate translucent material on the PC)
    with k.use(td=1.8, wear=0.8, tone=-0.03):
        z0 = top(55.4, 0); H = 90.3 - z0; tl_ = geo.rot('y', -math.degrees(math.atan2(2.2, H))); dk = lambda y: top(55.4, y) - z0          # flat centre frame leaning back, two panes
        out = [(-5.8, dk(5.8)), (5.8, dk(5.8)), (5.65, H), (-5.65, H)]; out = [out[0]] + [(y, dk(y) - 0.05) for y in (-3, 0, 3)] + out[1:]; pane = G.rounded([(-5.3, 1.9), (5.3, 1.9), (5.2, H - 0.5), (-5.2, H - 0.5)], 0.45, 2)          # one clear pane in a thin black frame
        with k.at((55.4, 0, z0), tl_): k.ext(G.pierced(out, [pane]), -0.08, 0.08, 'black', 'x', bev=0, upto=1); [k.bolt((-0.08, y, 1.0), (-1, 0, 0), r=0.13, h=0.10, mat='steel', kind='rivet') for y in (-4.4, -2.2, 0, 2.2, 4.4)]
    # inside skin (varnished ply and longerons), floor, bulkheads
    x0, x1 = 58.0, 29.5; XS = np.concatenate([[58.0, 55], CK0 - (CK0 - CK1) * (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, 11))), [29.5]])
    P = np.stack([np.column_stack([np.full(21, x), sec(x, float(ck_half(x - 0.7)) + 0.35 * (CK1 < x < CK0 + 0.1), -0.45)]) for x in XS])
    with k.use(gx=1.0, seed=3.0, td=0.5, tone=0.2):
        for m in (0, 1):
            with (k.mirror() if m else k.at()): A.skin(k, P, 'ply', flip=False, sa=60, upto=2, tol=3.0)
    with k.use(td=0.8, gy=1.0, gx=0.0, seed=5.0):
        k.box(x1, -15.0, 46.6, x0, 15.0, 47.4, 'ply', bev=0.05, axis='x', upto=2)
        s = sec(30.2, 0, -0.6); k.ext(np.vstack([s, s[::-1][1:-1] * [-1, 1]]), 29.6, 30.1, 'ply', 'x', bev=0, caps=(0, 1), upto=2); s = sec(57.5, 0, -0.6); k.ext(np.vstack([s, s[::-1][1:-1] * [-1, 1]]), 57.5, 58.0, 'ply', 'x', bev=0, caps=(1, 0), upto=2)
    with k.use(td=0.9, wear=1.0):          # ammunition box and petrol tank ahead of the board
        k.box(52.6, -8.5, 60.5, 57.3, 8.5, 68.6, 'gun', bev=0.25, corner=0.5, axis='y', upto=1); k.box(52.4, -8.7, 66.3, 52.7, 8.7, 66.9, 'black', bev=0.05, axis='y', upto=0); k.box(54.6, -12.5, 48.0, 57.4, 12.5, 59.0, 'brassy', bev=0.6, corner=1.2, axis='y', upto=1)
    for m in (0, 1):
        with (k.mirror() if m else k.at()), k.use(gx=1.0, seed=7.0 + m, td=0.8):
            y = lambda x, z: side(x, z) - 1.55
            for z in (71.5, 50.0): k.pipe([(57.5, y(57, z), z), (44, y(44, z), z), (30, y(30, z), z)], 0.8, 'ash', sec=[(-0.8, -0.8), (0.8, -0.8), (0.8, 0.8), (-0.8, 0.8)], up=(0, 0, 1), steps=2, upto=1)
            for x in (54.5, 35.0): k.box(x - 0.75, y(x, 60) - 0.8, 48, x + 0.75, y(x, 60) + 0.8, 72, 'ash', bev=0.12, axis='z', upto=1)
            A.wire(k, (53.6, y(53, 60), 51), (36, y(36, 60), 70.5), r=0.07, turn=1, upto=1); A.wire(k, (53.6, y(53, 60), 70.5), (36, y(36, 60), 51), r=0.07, turn=0, upto=1)
    # instrument board: varnished, scalloped lower edge, faces the pilot
    zt = lambda y: top(51.2, y) - 1.0 - 0.8 * math.exp(-((y - GY) / 1.9) ** 2); ys = np.linspace(-13.2, 13.2, 27); pl = [(y, zt(y)) for y in ys] + [(13.2, 70.0), (10.5, 68.6), (6.0, 70.6), (0, 71.6), (-6.0, 70.6), (-10.5, 68.6), (-13.2, 70.0)]
    with k.use(td=2.0, gx=0.0, gy=1.0, seed=2.0): k.ext(pl, 51.0, 51.6, 'board', 'x', bev=0.1, upto=2)
    with k.use(td=1.5, gx=0, gy=1, seed=2.5, tone=0.1): k.pipe([(50.95, y, z) for y, z in pl[27:]], 0.27, 'board', n=8, steps=3, upto=1)          # half-round moulding on the lower edge
    q = np.arange(32) * 2 * np.pi / 32; w = np.where(np.arange(32) % 8 == 4, 3.0, np.where(np.isin(np.arange(32) % 8, (3, 5)), 2.85, 1.98)); arm = np.column_stack([w * np.cos(q), w * np.sin(q)])[[i for i in range(32) if i % 8 in (0, 2, 3, 4, 5, 6)]]
    for y, z in ((-6.3, 75.6), (6.6, 75.2)):          # aluminium spiders that carry the two large dials
        with k.at((0, y, z)), k.use(td=1.5): k.ext(arm, 50.82, 51.0, 'alu', 'x', bev=0, upto=1, share='spider'); [stud(k, (50.82, 2.62 * a, 2.62 * b), (-1, 0, 0), 0.2, 0.14, 'black') for a in (-0.707, 0.707) for b in (-0.707, 0.707)]
    def dial(y, z, r, i, x=51.0, bz='brass', deep=0.7):
        with k.at((x, y, z)), k.use(td=5.0, dial=i): k.turn([(-deep + 0.18, 0), (-deep + 0.18, r * 0.90)], 'dial', 26, upto=2)
        with k.at((x, y, z)), k.use(td=2.0): k.turn([(-deep + 0.2, r * 0.88), (-deep, r * 0.93), (-deep + 0.1, r * 1.10), (0.1, r * 1.10)], bz, 26 if r > 1.4 else 20, upto=1); [stud(k, (-0.02, r * 1.22 * math.cos(a), r * 1.22 * math.sin(a)), (-1, 0, 0), 0.17, 0.12, 'brass') for a in (0.8, 3.95)]
    art.dials[:] = [T.dial_img('AIR SPEED', 40, 160, 20, 0, val=0.50, unit='M.P.H.'), T.dial_img('ALTITUDE', 0, 20, 2, 0, a0=0, a1=342, val=0.05, unit='THOUSAND FT'), T.dial_img('TOURS', 4, 22, 2, 0, val=0.83, unit='x 100'), T.compass_img(), T.dial_img('PETROL', 0, 6, 1, 0, a0=-110, a1=110, val=0.45, unit='LBS'), T.dial_img('WATER', 30, 110, 10, 0, a0=-120, a1=120, val=0.56, unit='DEG C'), T.dial_img('', 1, 12, 1, 0, a0=30, a1=360, val=0.74, sub=5)]
    dial(-6.3, 75.6, 1.75, 1); dial(6.6, 75.2, 1.75, 3); dial(-10.6, 73.2, 1.35, 5); dial(10.8, 73.0, 1.25, 6); dial(-2.6, 74.0, 1.55, 2); dial(2.6, 73.7, 1.0, 7)
    # compass on its bracket at the floor, magneto switch, throttle quadrant, hand pump, stick, rudder bar, seat
    with k.at((47.0, -8.0, 66.0), geo.rot('y', 28)), k.use(td=2.0): k.turn([(-1.6, 0), (-1.6, 1.9), (1.4, 2.0), (1.6, 1.8), (1.6, 0)], 'brass', 20, upto=2)
    with k.at((47.0, -8.0, 66.0), geo.rot('y', 28)), k.use(td=5.0, dial=4): k.turn([(-1.62, 0), (-1.62, 1.72)], 'dial', 22, upto=1)
    with k.use(td=1.2): k.box(47, -13, 63.4, 51, -7, 64.0, 'black', bev=0.1, axis='y', upto=1)
    with k.use(td=2.0):
        k.rod((51.0, 9.0, 70.9), (50.4, 9.0, 70.9), 0.95, 'black', n=14, bev=0.12, upto=1); k.box(49.9, 8.75, 70.0, 50.5, 9.25, 71.8, 'brass', bev=0.1, axis='z', upto=1)
        y = side(46, 66) - 2.0; k.ext(G.rounded([(43.2, 63.6), (49.2, 63.6), (48.6, 67.4), (43.8, 67.4)], [0.4, 0.4, 2.0, 2.0], 3), y - 0.35, y + 0.35, 'alu', 'y', bev=0.08, upto=1)
        for a, c_, yy, L in ((62, 'board', -0.6, 5.1), (100, 'brass', -1.0, 5.4)): q = math.radians(a); e = np.array([46.2 + L * math.cos(q), y + yy, 64.4 + L * math.sin(q)]); k.rod((46.2, y + yy, 64.4), e, 0.26, 'steel', n=7, upto=1); k.turn([(-0.75, 0), (-0.62, 0.55), (0, 0.75), (0.62, 0.55), (0.75, 0)][::-1], c_, 10, axis='y', c=e, upto=1)
        y = -(side(42, 60) - 2.6); k.rod((44.5, y, 53.5), (43.0, y, 64.0), 0.85, 'brass', n=10, bev=0.15, upto=1); k.rod((43.0, y, 64.0), (42.6, y, 67.0), 0.25, 'steel', n=7, upto=1); k.rod((42.6, y - 1.0, 67.0), (42.6, y + 1.0, 67.0), 0.48, 'board', n=9, bev=0.15, upto=1); k.pipe([(44.5, y, 53.6), (46.5, y + 0.6, 51.5), (52, y + 0.2, 52.5), (58.1, y + 0.4, 56.6)], 0.22, 'copper', n=6, upto=1)
        for y0, z0 in ((-9.0, 70.0), (-7.0, 70.4)): k.pipe([(50.9, y0, z0), (50.0, y0 - 0.2, z0 - 1.8), (52.0, y0 - 1.6, 63), (58.1, y0 - 2.6, 56)], 0.16, 'copper', n=5, upto=0)
        # stick: steel tube with the French ring-less grip and two gun levers
        with k.use(wear=1.2, hand=0.8): k.pipe([(50.0, 0, 48.6), (50.4, 0, 54), (49.2, 0, 60), (47.8, 0, 64.8)], 0.5, 'steel', n=10, steps=3, upto=2); k.pipe([(47.9, 0, 64.4), (47.4, 0, 66.6), (47.1, 0, 68.8)], 0.95, 'leather', n=18, steps=2, upto=2); k.box(47.6, -0.95, 67.6, 48.8, -0.35, 68.2, 'brass', bev=0.1, axis='x', upto=1); k.box(47.6, 0.35, 67.6, 48.8, 0.95, 68.2, 'brass', bev=0.1, axis='x', upto=1); k.pipe([(51.8, -2.4, 71.5), (50.6, -1.8, 69.6), (48.7, -0.7, 67.9)], 0.13, 'black', n=5, steps=2, upto=0)
        k.turn([(47.2, 1.8), (48.6, 1.6), (49.6, 0.9), (49.8, 0.5)][::-1], 'black', 14, axis='z', c=(50.0, 0, 0), upto=1)
        with k.use(gx=0, gy=1, wear=1.3): k.box(53.6, -9.5, 49.4, 55.0, 9.5, 50.4, 'ash', bev=0.2, axis='y', upto=2)
    seat(k)
    # LOD3 has no cockpit inside: a dark lid closes the opening. Only LOD0 is painted, so the lid borrows the picture of the cable slot
    x = np.linspace(CK0, CK1, 9); w = np.array([float(ck_half(a)) for a in x]); pc = G.Piece(); c = pc.chart(1, 1, 'void'); V = np.vstack([np.column_stack([x, a * w, np.full(9, 78.0) + 0.9 * (w < 6)]) for a in (1, -1)]); i = np.arange(8); pc.put(V, np.full((18, 2), 0.5), np.vstack([np.column_stack([i, i + 1, i + 10]), np.column_stack([i, i + 10, i + 9])]) if k.lod == 3 else np.zeros((0, 3), int), c, 60.0); k.emit(pc, 3, 'slot')


def seat(k):
    z = 57.4
    with k.use(td=1.0, hand=0.9): k.ext(G.rounded([(32.0, -6.6), (43.0, -6.4), (43.8, -4.0), (43.8, 4.0), (43.0, 6.4), (32.0, 6.6)], [1.5, 1.5, 1.0, 1.0, 1.5, 1.5], 2), z - 1.2, z + 0.9, 'leather', 'z', bev=0.7, upto=2)
    # bucket back: a bent sheet with a rolled rim
    th = np.linspace(-1.75, 1.75, 13)
    def rim(h, g=0.0): return np.column_stack([33.8 - (3.6 + g) * np.cos(th) + 1.2, (7.0 + g) * np.sin(th / 1.75 * 1.35), np.full(13, h) - 4.2 * (np.abs(th) / 1.75) ** 3 * (h > z + 2)])
    with k.use(td=0.9, wear=1.2):
        A.skin(k, np.stack([rim(z - 0.6), rim(z + 5), rim(z + 10.0)]), 'leather', sa=70, upto=2); A.skin(k, np.stack([rim(z - 0.6, 0.35), rim(z + 5, 0.35), rim(z + 10.0, 0.35)]), 'alu', flip=True, sa=70, upto=1); k.pipe(rim(z + 10.0, 0.17), 0.33, 'alu', n=5, steps=1, upto=1)
    with k.use(gy=1, gx=0): [k.box(x - 0.7, -13.8, z - 2.6, x + 0.7, 13.8, z - 1.2, 'ash', bev=0, axis='y', upto=1) for x in (34.0, 41.5)]
    with k.use(td=1.2, hand=0.5):          # lap belt lying over the seat
        for s in (1, -1): k.pipe([(35.0, s * 7.4, z - 0.4), (36.2, s * 6.2, z + 1.5), (37.6, s * 3.2, z + 1.35), (38.6, s * 0.9, z + 1.4)], 1.0, 'webbing', sec=[(-1.0, -0.12), (1.0, -0.12), (1.0, 0.12), (-1.0, 0.12)], up=(0, 0, 1), steps=3, upto=1)
        k.box(38.0, -1.2, z + 1.35, 40.2, 1.2, z + 1.75, 'brass', bev=0.1, corner=0.3, axis='z', upto=1)
        for s in (1, -1): k.pipe([(25.0, s * 1.7, 83.6), (26.2, s * 1.75, 84.65), (30.4, s * 2.0, 84.75), (32.3, s * 2.2, 84.2), (33.2, s * 2.5, 81.0), (33.0, s * 3.0, 75.0), (32.6, s * 3.4, 69.0)], 0.9, 'webbing', sec=[(-0.07, -0.9), (0.07, -0.9), (0.07, 0.9), (-0.07, 0.9)], up=(0, 1, 0), steps=2, upto=1, share='sst')          # shoulder straps over the headrest


def airframe(k, art): body(k, art); wings(k); tail(k); rigging(k); gear(k); vickers(k); aldis(k); cockpit(k, art)


def propeller(k):
    """two-blade laminated airscrew, 2.45 m, turning clockwise seen from the cockpit; origin on the hub, axis +x"""
    R = 49.0; rs = np.array([0, 2.5, 5.0, 7.0, 9.5, 13, 18, 24, 30, 36, 41, 45, 47.3, 48.5, 49.0]); ch = A.curve(rs, [8.2, 8.0, 7.2, 6.4, 6.3, 7.2, 8.6, 9.5, 9.5, 8.7, 7.4, 5.8, 4.2, 2.6, 0.9]); tk = A.curve(rs, [6.4, 6.3, 5.6, 4.7, 3.7, 2.9, 2.2, 1.7, 1.35, 1.05, 0.8, 0.62, 0.5, 0.4, 0.22]); sw = A.curve(rs, [0, 0, 0, 0, -0.1, -0.2, -0.3, -0.35, -0.2, 0.1, 0.5, 1.0, 1.5, 1.9, 2.2])
    t = np.linspace(0, 2 * np.pi, 15); X, Y = np.cos(t), np.sin(t)
    for i in (0, 1):
        with k.at((0, 0, 0), geo.rot('x', 180.0 * i)), k.use(gx=0, gz=1.0, seed=4.0, wear=1.3):
            P = []
            for r in rs:
                w = np.clip((r - 6) / 9, 0, 1); w = w * w * (3 - 2 * w); be = math.atan2(76.0, 2 * math.pi * max(r, 9.0)) * w + (1 - w) * 0.55 * w; c, h = float(ch(r)), float(tk(r))
                # flat face behind, cambered back in front; box section near the hub
                yb = Y * 0.5 * h; ya = np.where(Y > 0, Y * 0.92, Y * 0.22) * h * 0.72; q = c * 0.5 * np.sign(X) * np.abs(X) ** (1 - 0.35 * (1 - w)); e = np.sign(yb) * np.abs(Y) ** (1 - 0.45 * (1 - w)) * 0.5 * h * (1 - w) + ya * w
                y = q * math.cos(be) - e * math.sin(be) * 1.0; x = q * math.sin(be) + e * math.cos(be); P.append(np.column_stack([x, -(y + float(sw(r))), np.full(15, r)]))
            A.skin(k, np.stack(P), 'prop', flip=False, sa=62, tol=0.8)
    with k.use(td=1.6, wear=1.0, oil=0.3):
        k.turn([(4.0, 0), (4.0, 3.6), (3.75, 3.85), (3.1, 3.85), (3.0, 3.6)], 'gun', 26); k.turn([(-3.2, 0), (-3.2, 3.5), (-3.3, 3.9), (-3.9, 3.9), (-4.0, 3.6), (-4.0, 1.4), (-6.0, 1.4)], 'gun', 26, upto=2)
        for a in range(8): q = math.radians(a * 45 + 22.5); k.bolt((3.98, 2.95 * math.cos(q), 2.95 * math.sin(q)), (1, 0, 0), r=0.42, h=0.5, mat='steel')
        k.turn([(6.3, 0), (6.3, 0.75), (6.2, 0.95)] + [(6.05 - 0.22 * i, (1.08, 0.94)[i % 2]) for i in range(5)] + [(5.1, 1.5), (4.75, 1.62), (4.7, 1.75), (4.0, 1.75)], 'steel', 16, upto=1)          # threaded end of the shaft, locking ring
        for i in range(24): q = math.radians(i * 15 + 7.5); k.turn([(4.02, 0.17), (4.02, 0)], 'copper', 6, c=(0, (2.25 - 0.32 * (i % 2)) * math.cos(q), (2.25 - 0.32 * (i % 2)) * math.sin(q)), upto=0, share='rvt')
        with k.at((4.0, 0, 0)): k.ext(G.ring(1.55, 6), 0.7, 1.7, 'steel', 'x', bev=0.2, upto=2)


# ---------------------------------------------------------------- markings and dirt
def art_():
    a = T.Art(); nose = lambda x: [(x, *q) for q in sec(x)]
    inD = lambda p: (p[:, 0] > 75.0) & (p[:, 0] < 101.6) & (np.abs(p[:, 2] - 57.2) < 8.7) & (np.abs(p[:, 1]) > 10)
    for x in (104.0, 74.0, 58.5, 17.0): a.seam(nose(x))
    for x in (46.0, 32.0): a.seam(nose(x)[11:])          # the deck sheets only: the painted side is one piece
    lg = [sec(x)[11] for x in np.linspace(58.5, 17, 30)]; a.seam([(x, *q) for x, q in zip(np.linspace(58.5, 17, 30), lg)])          # lower edge of the deck sheet, on the upper longeron
    a.seam([(x, side(x, 47.5), 47.5) for x in np.linspace(104, 58.5, 40)]); a.seam([(x, *sec(x)[7]) for x in np.linspace(58.5, 17, 24)])
    for x, p, i in ((74.7, 1.63, 0), (59.2, 1.63, 0), (46.7, 1.63, 11), (17.7, 2.2, 11)): a.rivets(nose(x)[i:], p)
    a.rivets(nose(104.4), 0.8); a.rivets(nose(103.4), 0.8, start=1.0)          # two staggered rows behind the radiator ring
    for x in (33.5, 28.0): a.rivets([(x, *q) for q in sec(x)[10:]], 1.9)
    a.rivets([(x, side(x, z), z) for x in np.linspace(57, 18.5, 30) for z in [sec(x)[11][1] + 0.7]], 2.2); a.rivets([(x, side(x, 46.8), 46.8) for x in np.linspace(103, 59.5, 40)], 3.1)
    # the big inspection door on each side with its turn-buttons
    ov = np.array(DOOR); ov = np.vstack([np.column_stack([np.linspace(p[0], q[0], 8), np.linspace(p[1], q[1], 8)]) for p, q in zip(ov[:-1], ov[1:])])
    a.seams = [q[~inD(q)] for q in a.seams]; ln = lambda f: [(88.6 + (x - 88.6) * f, side(88.6 + (x - 88.6) * f, 57.2 + (z - 57.2) * f), 57.2 + (z - 57.2) * f) for x, z in ov]; a.seam(ln(0.985)); a.rivets(ln(0.905), 5.4, kind='turn')
    a.seam([(97, y, top(97, y)) for y in np.linspace(-3.2, 3.2, 9)], False); [a.seam([(x, y, top(x, y)) for x in np.linspace(97, 57, 24)]) for y in (3.2,)]
    # wing centre section: tank cover plates
    for x in (80.5, 58.0): a.seam([(x, y, zu(x, False)) for y in np.linspace(-12, 12, 9)], False); a.rivets([(x, y, zu(x, False)) for y in np.linspace(-12, 12, 9)], 1.6, False); a.rivets([(x, y, zu(x)) for y in np.linspace(-12, 12, 9)], 1.6, False)
    a.seam([(x, 9.6, zu(x, False)) for x in np.linspace(80.5, 58, 12)]); a.rivets([(x, 12.0, zu(x, False)) for x in np.linspace(83, 58, 14)], 1.7); a.rivets([(x, 12.0, zu(x)) for x in np.linspace(83, 58, 14)], 1.7)
    for x in (-28.0, -62.0): a.seam(nose(x))
    # hinge lines: ailerons, elevators, rudder
    hy = ULE - A.CH[10] * CU - 0.05
    for f in (False, True): a.seam([(hy, y, zu(hy, f)) for y in np.linspace(78, 154, 40)]); a.seam([(x, 78.05, zu(x, f)) for x in np.linspace(hy, ULE - CU + 1, 12)])
    for z in (-0.66, 0.66): a.seam([(HX - 0.05, y, ZT + z) for y in np.linspace(1.6, 55, 20)])
    lin = ('linen',)
    corner = lambda P: T.smoothstep(2.95, 3.05, np.hypot(P[:, 0] - 20.0, P[:, 2] - 76.3)) * ((P[:, 0] < 20.0) & (P[:, 2] < 76.3) & (P[:, 2] > 73.27)); a.mark(T.flat(corner, T.c_(*PAL['linen'])), ('panel',)); q = np.linspace(np.pi, 1.5 * np.pi, 12); a.seam([(20 + 3 * np.cos(t), top_y(20 + 3 * np.cos(t), 76.3 + 3 * np.sin(t)), 76.3 + 3 * np.sin(t)) for t in q])          # rounded corner of the deck sheet
    for s in (1, -1):
        a.mark(T.roundel((57.2, s * 124.0, 95), (0, 0, 1), 25.0, depth=5), lin); a.mark(T.roundel((57.0, s * 122.0, 43), (0, 0, -1), 22.5, depth=5), lin)
        a.mark(T.roundel((-1.5, s * 13.0, 61.6), (0, s, 0), 9.6, depth=5), lin)
        db = lambda P: np.maximum(np.maximum(T.smoothstep(4.65, 4.55, np.hypot(P[:, 0] + 27.0, P[:, 2] - 64.6)), T.smoothstep(4.65, 4.55, np.hypot(P[:, 0] + 45.5, P[:, 2] - 66.3))), T.smoothstep(1.55, 1.45, np.abs(P[:, 2] - 64.6 - (P[:, 0] + 27.0) * -0.092)) * ((P[:, 0] < -27) & (P[:, 0] > -45.5)))
        a.mark(T.flat(db, T.BLACK, (0, s, 0)), lin)
        if LETTER: L_ = 7.4; a.mark(T.text((40.0 if s > 0 else 32.6, s * 15.6, 51.0), (-L_ if s > 0 else L_, 0, 0), (0, 0, 10.6), LETTER, T.BLACK, depth=4), ('side',))
        # rudder: blue at the hinge, white, red; the serial in black across blue and white with the French number under it
        [a.mark(T.text((-99.2 if s > 0 else -121.2, s * 0.6, 88.6), (-22.0 if s > 0 else 22.0, 0, 0), (0, 0, 10.1), SERIAL, c, depth=3, stroke=w, pad=0.045, narrow=0.70, style='brush'), ('linen2',)) for c, w in ((T.WHITE, 0.045), (T.BLACK, 0.0))]
        put = lambda x, L, z, h, t: a.mark(T.text((x if s > 0 else x - L, s * 0.6, z), (-L if s > 0 else L, 0, 0), (0, 0, h), t, T.BLACK, depth=3), ('linen2',)); put(-98.6, 21.0, 70.0, 1.7, 'SPAD HISPANO SUIZA 150'); put(-103.6, 6.6, 67.5, 1.7, 'P.U. 125'); put(-103.9, 6.0, 65.1, 1.7, 'P.C. 80'); put(-100.0, 2.4, 100.6, 1.5, 'VII')
        a.mark(T.text((-87.0 if s > 0 else -89.4, s * 0.6, 93.6), (-2.4 if s > 0 else 2.4, 0, 0), (0, 0, 1.5), 'VII', T.BLACK, depth=2), lin)
        a.mark(T.text((-66.0 if s > 0 else -78.0, s * 4.5, 63.6), (-12.0 if s > 0 else 12.0, 0, 0), (0, 0, 2.0), 'LEVER ICI', T.BLACK, depth=4), lin)
    st = lambda P: T.mix(T.mix(np.zeros((len(P), 3)) + T.RED, T.WHITE, T.smoothstep(-115.34, -115.06, P[:, 0])), T.BLUE, T.smoothstep(-106.44, -106.16, P[:, 0])); a.marks.insert(0, (lambda P, N: (np.ones(len(P), np.float32), st(P).astype(np.float32)), ('linen2',)))
    # slipstream dirt: exhaust soot along the sides and over the lower wing roots, oil from the breathers, gun smoke on the deck
    so, oi = T.c_(0.105, 0.095, 0.085), T.c_(0.150, 0.112, 0.072)
    for s in (1, -1):
        a.smudge += [((99.8, s * 17.2, 71.4), (-1, 0, -0.03), 16, 1.6, 2.6, so, 0.55), ((91.6, s * 17.3, 71.4), (-1, 0, -0.03), 13, 1.4, 2.4, so, 0.5), ((79.6, s * 17.1, 71.6), (-1, 0, -0.02), 20, 1.2, 2.6, so, 0.5),
                     ((92, s * 9.0, 42.0), (-1, 0, 0.0), 80, 2.6, 6.0, oi, 0.70), ((103, s * 15.0, 50.0), (-1, 0.0, 0.02), 60, 1.6, 4.0, oi, 0.45), ((76, s * 14, 82.0), (-1, 0, 0.0), 34, 1.0, 3.0, oi, 0.35)]
    a.smudge += [((99, 0, 83.4), (-1, 0, -0.03), 22, 1.2, 3.4, so, 0.55), ((66, 0, 39.0), (-1, 0, 0.13), 90, 2.5, 5.0, oi, 0.6)]
    T.dirt(a, PIV, hands=[((79.5, 143, 44.6), (3, 4.5, 4)), ((19.7, 14.5, 46.5), (4, 4, 4)), ((-72, 5, 63), (4, 3, 3)), ((44, 12.5, 79), (5.5, 4, 3.5))], boots=[((48, 22, 47), (13, 6, 4))],
           mud=[((38, 80), (22, 42), (38, 46), 40, 1), ((38, 80), (-42, -22), (38, 46), 40, 2), ((-70, 70), (-13, 13), (35, 62), 50, 3)], exhaust=((16.7, 17.7, 66.2), (-1, -0.20, 0.03), (-1, -0.145, 0.045)))
    return a


def cube(x0, y0, z0, x1, y1, z1): return [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]


def shaders(m, a):
    """the shared materials, with this aircraft's brighter orange board and an exhaust a little paler than its own slots"""
    d = T.shaders(m, a, PAL); tint = lambda sh, c: lambda ctx: (lambda o: dict(o, color=np.clip(o['color'] * np.float32(c), 0, 1)))(sh(ctx)); d['board'] = tint(d['board'], (1.22, 1.08, 0.88)); d['exhaust'] = tint(d['exhaust'], (1.22, 1.20, 1.18)); return d


LOD_T = [0, 5, 12.5, 30]
DROP = (0.0, 0.9, 3.0, 9.0)
VIEWS = [('nose, port', (150, 62, 66), (98, 6, 62), 46, 'cloud'), ('cockpit from behind', (2, 30, 116), (50, -2, 78), 46, 'cloud'), ('gun and cabane', (112, 38, 104), (76, 0, 84), 42, 'sun'), ('struts and rigging', (120, 128, 72), (58, 78, 68), 52, 'cloud'),
         ('undercarriage', (128, 66, 40), (84, 14, 22), 46, 'cloud'), ('tail', (-150, 62, 104), (-92, 6, 78), 46, 'cloud'), ('fuselage marking', (-14, 104, 78), (-14, 10, 64), 48, 'cloud'), ('instruments', (37, 1.5, 86), (51, 0, 73), 74, 'cloud')]


def specs(only=None):
    out = {}
    if only is None or 'plane_spad7' in only:
        a = art_(); ms = A.lods(lambda k: airframe(k, a), 4, DROP); box = lambda *q: np.array(cube(*q), float)
        # a player can stand between the wheels and lean into the cockpit cut-out: no hull there
        both = lambda *q: [box(q[0], v * q[1], q[2], q[3], v * q[4], q[5]) for v in (1, -1)]
        hulls = [box(46, -17, 40, 111.5, 17, 82), np.array(cube(-20, -11, 48, 46, 11, 84) + cube(46, -16, 40, 46, 16, 80), float), np.array(cube(-97, -2, 60, -96, 2, 80) + cube(-20, -11, 48, -20, 11, 81), float),
                 box(52, -38, 91, 85.5, 38, 97.5), *both(29, 38, 90.5, 85.5, 156, 97.5), box(32, -154, 42.5, 82.5, 154, 48), np.array([(x, v * y, z) for x, y in ((-64, 8), (-82, 48), (-110, 56), (-110, 2)) for v in (1, -1) for z in (77, 80)], float), box(-122, -1, 62, -50, 1, 108),
                 *both(72, 28, 0, 98.5, 33, 26), box(72, -25, 11, 98, 25, 18), *both(71.7, 117, 46, 75.7, 119, 93), *both(53.8, 117, 46, 57.8, 119, 93)]
        out['plane_spad7'] = dict(lods=ms, lod_thresholds=LOD_T, size=4096, ground=None, metal=True, shaders=shaders(ms[0], a), stock={}, surface='metal', hulls=[h * SCALE for h in hulls], res=1.0, views=VIEWS, dynamic=True)
    if only is None or 'plane_spad7_prop' in only:
        a = T.Art(); ms = A.lods(propeller, 4, DROP); h = np.array(cube(-4, -5, -49, 5, 5, 49), float)
        out['plane_spad7_prop'] = dict(lods=ms, lod_thresholds=LOD_T, size=1024, ground=None, metal=True, shaders=T.shaders(ms[0], a, PAL), stock={}, surface='wood', hulls=[h * SCALE], res=0.6, views=[('hub', (40, 18, 14), (0, 0, 2), 50, 'cloud'), ('blade', (34, -20, 34), (0, 0, 30), 50, 'cloud')], dynamic=True)
    for s in out.values():
        if SCALE != 1.0:
            for m in s['lods']: m.V = m.V * SCALE
    return out
