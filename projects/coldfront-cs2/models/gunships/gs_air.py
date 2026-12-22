"""Airframe building blocks shared by both gunships: lofted bodies, wings and fins, ports, nacelles, propellers.
Frame: +x nose, +y left, +z up, origin in the middle of the fuselage (the script's hit boxes sit there)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'kit'))
import numpy as np
import geo
from gs_lib import Kit, curve, ragged, v3

CUT = 292.0          # the outer wing panel starts here (|y|)


def sect(row, ph):
    """point of a section row (hw, zc, ht, hb, n) at angle ph (degrees, 90 = top, 0 = left side, -90 = belly) -> y, z"""
    hw, zc, ht, hb, n = row; c, s = np.cos(np.radians(ph)), np.sin(np.radians(ph)); e = 2.0 / n
    return hw * np.abs(c) ** e * np.sign(c), zc + np.where(s > 0, ht, hb) * np.abs(s) ** e * np.sign(s)


def ph_at(row, z):
    """angle whose section height is z"""
    hw, zc, ht, hb, n = row; q = (z - zc) / (ht if z > zc else hb); return np.degrees(np.arcsin(np.sign(q) * min(abs(q), 1) ** (n / 2.0)))


class Loft:
    """keys [(x, hw, zc, ht, hb, n)] interpolated smoothly"""
    def __init__(s, keys, y=0.0): s.k = keys; s.y = y
    def row(s, x): return curve(s.k, np.atleast_1d(float(x)))[0]
    def at(s, x, ph, side=1): y, z = sect(s.row(x), ph); return v3(x, s.y + side * float(y), float(z))
    def grid(s, xs, phs, side=1, grow=0.0):
        R = curve(s.k, np.asarray(xs, float)); P = np.zeros((len(xs), len(phs), 3))
        for i, r in enumerate(R):
            r = r.copy(); r[[0, 2, 3]] += grow
            y, z = sect(r, np.asarray(phs, float)); P[i, :, 0] = xs[i]; P[i, :, 1] = s.y + side * y; P[i, :, 2] = z
        return P


def fuselage(k, L, xs, ports, part, phs=None, dens=(1.0, .55), mat='skin', inside='inside'):
    """two halves with their own charts (the left one is seen most). ports: [(x0, x1, z0, z1, depth)] gun openings on the left side, cut
    through the skin with a dark bay behind each"""
    sg = k.sg(); phs = list(np.linspace(90, -90, 15) if phs is None else phs)
    for s, d in ((1, dens[0]), (-1, dens[1])):
        X, H = set(np.round(xs, 3)), set(np.round(phs, 3))
        if s > 0:
            for x0, x1, z0, z1, _ in ports:
                r = L.row((x0 + x1) / 2); a, b = ph_at(r, z1), ph_at(r, z0)
                X = {x for x in X if min(abs(x - x0), abs(x - x1)) > 3} | {x0, x1}; H = {h for h in H if min(abs(h - a), abs(h - b)) > 4.5} | {round(a, 3), round(b, 3)}
        X = np.array(sorted(X)); H = np.array(sorted(H, reverse=True)); P = L.grid(X, H, s); mask = None
        if s > 0 and ports:
            mask = np.ones((len(X) - 1, len(H) - 1), bool)
            for x0, x1, z0, z1, dp in ports:
                r = L.row((x0 + x1) / 2); a, b = ph_at(r, z1), ph_at(r, z0)
                i0, i1 = np.searchsorted(X, x0), np.searchsorted(X, x1); j0 = int(np.argmin(np.abs(H - a))); j1 = int(np.argmin(np.abs(H - b))); mask[i0:i1, j0:j1] = False
                rim = P[i0:i1 + 1, j0:j1 + 1]; port(k, rim, dp, part, inside)
        if s < 0:                                                # the right half runs on past the ridge and the keel, just under the left one: no crack between their simplified rows
            H = np.r_[H[0] + 2, H, H[-1] - 2]; E_ = L.grid(X, H, s, grow=-2.5); P = np.concatenate([E_[:, :1], P, E_[:, -1:]], 1)
        c = int(np.argmin(np.abs(X + 20)))                       # two charts: one of the whole length would fix the size of the entire atlas
        for a0, a1 in ((0, c), (c, len(X) - 1)): k.grid(P[a0:a1 + 1], mat, part, mask=None if mask is None else mask[a0:a1], fill_lod=3, out=('a', (0, 0, 0), (1, 0, 0)), dens=d, crease=50, sg=sg, hard_i=(0, a1 - a0) + ((a1 - a0 - 1, a1 - a0 - 2) if a1 == len(X) - 1 else ()), hard_j=range(len(H)))


def port(k, rim, dp, part, inside):
    """bay behind an opening: rim grid of the removed skin; reveal, side walls and a back wall, all facing the opening, and a raised frame"""
    lp = np.concatenate([rim[:, 0], rim[-1, 1:], rim[::-1, -1][1:], rim[0, ::-1][1:]]); c = lp[:-1].mean(0); back = lp.copy(); back[:, 1] = c[1] - dp
    k.grid(np.stack([lp, back], 1), inside, part, out=None, flip=_inward(lp, back, c), lod=2, dens=.6, hard_i=range(99))
    b = rim.copy(); b[..., 1] = c[1] - dp; k.grid(b, inside, part, out=(0, 1, 0), lod=2, dens=.6)
    o = c + (lp - c) * [1.10, 1, 1.13]; o[:, 1] = lp[:, 1]; w = 1.7                      # frame moulding, proud of the skin
    P = np.stack([o + [0, -.6, 0], o + [0, w, 0] - (o - lp) * .25, lp + [0, w, 0], lp + [0, -1.2, 0]], 1); k.grid(P, 'trim', part, flip=_rimflip(P), crease=40, lod=0, dens=.8, hard_i=range(99))


def _inward(lp, back, c):
    n = np.cross(lp[1] - lp[0], back[0] - lp[0]); return n @ (c - lp[0]) < 0


def _rimflip(P):
    n = np.cross(P[1, 1] - P[0, 1], P[0, 2] - P[0, 1]); return n[1] < 0


def foil(m, t, camber=.02):
    """upper and lower half of a section, each trailing edge -> leading edge: (m+1, 2) of (x/c from the leading edge, z/c)"""
    u = (1 - np.cos(np.linspace(0, np.pi, m + 1))) / 2; y = 5 * t * (.2969 * np.sqrt(u) - .126 * u - .3516 * u ** 2 + .2843 * u ** 3 - .1036 * u ** 4); y[-1] = 0; cl = camber * 4 * u * (1 - u)
    return np.stack([u, cl + y], 1)[::-1], np.stack([u, cl - y], 1)[::-1]


def surf(k, sec, part, n=(0, 0, 1), m=8, camber=.02, dens=(.5, 1.0), mats=('skin', 'skin'), sg=None, crease=50, share=None, **kw):
    """a wing-like surface from sections [(leading edge point, chord, t/c)]; upper side towards n. dens: texel share of the upper / lower side"""
    n = np.asarray(n, float); sg = sg or k.sg(); out = []
    for h, (d, mt) in enumerate(zip(dens, mats)):
        P = np.array([[np.asarray(le, float) + v3(-c, 0, 0) * q[0] + n * c * q[1] for q in foil(m, t, camber)[h]] for le, c, t in sec])
        out.append(k.grid(P, mt, part, sg=sg, dens=d, out=n if h == 0 else -n, crease=crease, chart=share[h] if share else None, **kw)['chart'])
    return out


def lerp_sec(sec, y, ax=1):
    """section at station y between the given ones"""
    for a, b in zip(sec[:-1], sec[1:]):
        if abs(a[0][ax]) <= y <= abs(b[0][ax]):
            t = (y - abs(a[0][ax])) / (abs(b[0][ax]) - abs(a[0][ax])); return tuple(np.asarray(p, float) * (1 - t) + np.asarray(q, float) * t if i == 0 else p * (1 - t) + q * t for i, (p, q) in enumerate(zip(a, b)))
    raise ValueError(y)


def rib(k, s, part, side, mat='inside', m=8, camber=.02, n=(0, 0, 1)):
    """flat closing rib at a section; side = +-1 along the span (n x -x)"""
    le, c, t = s; a, b = foil(m, t, camber); q = np.concatenate([a, b[::-1][1:]])[:-1]; le, n = np.asarray(le, float), np.asarray(n, float); sp = np.cross(n, (1.0, 0, 0)); sp = sp if sp[np.abs(sp).argmax()] > 0 else -sp
    if geo.poly_area(q) < 0: q = q[::-1]
    V = np.array([le + v3(-c * x, 0, 0) + n * c * z for x, z in q]); lo = q.min(0); e = np.maximum(np.ptp(q, 0), 1e-3); k.raw(V, np.array(geo.ear_clip(q)), (q - lo) / e, mat, part, tuple(e * c), out=sp * side, dens=.7)


def wing(k, sec, part, side, dens, sg=None):
    """inboard part, the outer panel (tag wing_l / wing_r) and the closing ribs that show when the panel is gone"""
    S = [((le[0], side * le[1], le[2]), c, t) for le, c, t in sec]; cut = lerp_sec(S, CUT); inn = [q for q in S if abs(q[0][1]) < CUT - 1] + [cut]; outb = [cut] + [q for q in S if abs(q[0][1]) > CUT + 1]; sg = k.sg()
    surf(k, inn, part, dens=dens, sg=sg)
    if side > 0:
        rib(k, cut, part, 1); k.tag = 'wing_l'
        surf(k, outb, part, dens=dens, sg=sg); le, c, t = outb[-1]; rib(k, outb[0], part, -1); k.tag = 'stub_l'; stub(k, cut, part); k.tag = ''
    else: surf(k, outb, part, dens=dens, sg=sg)
    tipcap(k, outb[-1], part, side, 'wing_l' if side > 0 else '')


def tipcap(k, s, part, side, tag='', m=8, camber=.02, n=(0, 0, 1)):
    k.tag = tag; rib(k, s, part, side, 'skin', m, camber, n); k.tag = ''


def stub(k, cut, part, seed=3):
    """torn skins, spars and stringers sticking out where the outer panel tore off"""
    r = np.random.RandomState(seed); le, c, t = cut; a, b = foil(8, t); le = np.asarray(le, float)
    for h, (q, n) in enumerate(((a, 1), (b, -1))):
        P = np.array([le + v3(-c * x, 0, c * z) for x, z in q]); L = r.uniform(6, 30, len(P)); L[r.rand(len(P)) < .35] *= .3; Q = P + np.stack([r.uniform(-4, 4, len(P)), L, -n * L * r.uniform(-.1, .5, len(P))], 1); M = (P + Q) / 2 + [0, 0, n * 1.2]
        k.sheet(np.stack([P, M, Q], 1), 'torn', part, th=.5, out=(0, 0, n))
    for x, h_ in ((.18, .8), (.62, .7)):
        p = le + v3(-c * x, 0, c * .02); k.box(p + [-1.2, 0, -c * t * h_ / 2], p + [1.2, r.uniform(16, 26), c * t * h_ / 2 - 1], 'torn', part)


def ring_disc(k, L, x, part, mat, side=1, m=20, inset=(), out=(1, 0, 0), dens=1.0, lod=3):
    """closes a loft at x; inset: [(scale, dx)] rings stepping inwards (a recess when dx runs against `out`)"""
    ph = np.linspace(90, -270, m + 1); r = L.row(x); y, z = sect(r, ph); R = np.stack([np.full(m + 1, x), L.y + y, z], 1); R[-1] = R[0]; c = v3(x, L.y, r[1] + (r[2] - r[3]) / 2); G = [R]
    for sc, dx in inset: G.append(c + (R - c) * sc + [dx, 0, 0])
    G.append(np.repeat((c + [inset[-1][1] if inset else 0, 0, 0])[None], m + 1, 0)); P = np.stack(G, 1); n = np.cross(P[1, -1] - P[0, 0], P[1, 0] - P[0, 0])
    T = np.stack([(P[..., 1] - R[:, 1].min()) / np.ptp(R[:, 1]), (P[..., 2] - R[:, 2].min()) / np.ptp(R[:, 2])], -1)
    N = np.cross(P[1, 0] - P[0, 0], P[0, -1] - P[0, 0]); k.grid(P, mat, part, T=T, wh=(np.ptp(R[:, 1]), np.ptp(R[:, 2])), flip=N @ np.asarray(out, float) < 0, crease=35, dens=dens, lod=lod)


def tubeloft(k, L, xs, part, mat='skin', m=20, dens=1.0, lod=3, crease=50, **kw):
    """a whole closed loft (nacelle, tank, pod, fairing)"""
    P = L.grid(xs, np.linspace(90, -270, m + 1)); P[:, -1] = P[:, 0]; return k.grid(P, mat, part, out=('a', (0, L.y, L.row(np.mean(xs))[1]), (1, L.y, L.row(np.mean(xs))[1])), dens=dens, lod=lod, crease=crease, **kw)


def body_of_rev(k, prof, c, part, mat='skin', sides=14, **kw):
    """[(x, r)] about the x axis through c, closed at both ends when r = 0"""
    return k.lathe([(r, x) for x, r in prof], mat, part, p0=c, axis=(1, 0, 0), sides=sides, out=('a', v3(*c), v3(*c) + [1, 0, 0]), **kw)


def blade_ant(k, p, h, c, part, up=(0, 0, 1), sweep=.35, lod=1):
    """small swept blade aerial: a tapered plate"""
    up = np.asarray(up, float); y = np.cross(up, (1.0, 0, 0)); y /= np.linalg.norm(y); R = np.stack([np.cross(y, up), y, up], 1)
    def tp(q): t = np.clip((q[..., 2:3] + 1.5) / (h + 1.5), 0, 1); return np.concatenate([q[..., :1] * (1 - .4 * t) - c * sweep * t, q[..., 1:2] * (1 - .35 * t), q[..., 2:3]], -1)
    k.box((-c / 2, -c * .055, -1.5), (c / 2, c * .055, h), 'trim', part, R=R, t=np.asarray(p, float) - R[:, 0] * c / 2, taper=tp, skip='-z', lod=lod)


def on_skin(L, x, ph, side=1):
    """point on the hull and its outward direction in the cross plane"""
    a, b, c = L.at(x, ph - 1, side), L.at(x, ph + 1, side), L.at(x, ph, side); n = np.cross((1, 0, 0), b - a); n /= np.linalg.norm(n); return c, n if n @ (c - v3(x, 0, L.row(x)[1])) > 0 else -n


# ---------------------------------------------------------------- propellers
def prop(R, hub, blade, n=4, pitch75=28.0):
    """propeller about +x with its origin on the hub centre. hub [(x, r)] spinner profile, blade [(r/R, chord, t/c)]"""
    k = Kit(); pt = k.part(); body_of_rev(k, hub + [(hub[-1][0], 0)], (0, 0, 0), pt, 'spin', sides=16, crease=48)
    k.tag = 'blades'; mk = k.mark(); H = np.pi * 2 * .75 * R * np.tan(np.radians(pitch75)); P = []
    for f, c, t in blade:
        r = f * R; a = np.arctan2(H, 2 * np.pi * max(r, .28 * R)); u, l = foil(4, t, .03); q = np.concatenate([u, l[::-1][1:]]); q = (q - [.4, 0]) * c
        # chord line lies along (cos a) of travel and (sin a) of the axis; leading edge towards +y (turns clockwise seen from behind) and forward
        P.append([v3(-q_[0] * np.sin(a) + q_[1] * np.cos(a), -q_[0] * np.cos(a) - q_[1] * np.sin(a), r) for q_ in q])
    P = np.array(P); P[:, -1] = P[:, 0]; a = np.arctan2(H, 2 * np.pi * .7 * R); mid = v3(np.cos(a), -np.sin(a), 0); G = np.cross(P[4, 1:4] - P[3, 1:4], P[3, 2:5] - P[3, 1:4]).sum(0); k.grid(P, 'blade', pt, flip=G @ mid < 0, crease=60)
    V = P[-1][:-1]; F = np.array([(0, i, i + 1) for i in range(1, len(V) - 1)]); k.raw(V, F, np.random.RandomState(1).rand(len(V), 2) * .2, 'blade', pt, (2, 2), out=(0, 0, 1))
    k.inst(mk, [(geo.rot('x', 360.0 / n * i), (0, 0, 0)) for i in range(n)])
    k.tag = 'disc'; th = np.linspace(0, 2 * np.pi, 33); rr = np.array([.16, .60, 1.0]) * R
    D = np.stack([np.full((33, 3), 0.0), np.cos(th)[:, None] * rr, np.sin(th)[:, None] * rr], -1); D[-1] = D[0]; T = np.stack([.5 + .5 * D[..., 1] / R, .5 + .5 * D[..., 2] / R], -1)
    for s in (1, -1): k.grid(D + [s * .3, 0, 0], 'disc', pt, T=T, wh=(2 * R, 2 * R), out=(s, 0, 0), atlas='disc')
    return k
