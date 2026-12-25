"""Mi-8 Hip, transport and gunship, rebuilt from its real sections inside the old model's envelope (22 Dec 2026, third pass the same day).

Fixed by the map and the scripts (p_heli.py HIP_*, mv_models.py HELIS 'proc'): origin on the ground under the mast at x -30, hub (-30, 0, 173.84),
tail hub (-541.2, 16, 160.72), fuselage x -566..305, half width 47.6, belly z 34.4, cabin floor z 42.6, left door x 98.4..155.8,
pilot's feet (215, 22, 52) and eye (217, 22, 114), door gun muzzle (128, 62, 80), pods at y +-77 / 98.4, z 80.4, the hand-made hulls.
Real numbers used: cabin 2.34 x 1.80 m, 0.43 m portholes, main wheels 865 x 280, nose wheels 595 x 185, UB-32 pod 481 mm x 1.95 m,
tail boom about 1.0 -> 0.55 m, PK 1.17 m, instruments 80 mm, attitude indicator 110 mm.

Layout of the file: sections, glazed openings (port), airframe, door, tanks, cowl, tail, gear, small parts, cabin, gun, cockpit, pods,
then the materials. Four opaque atlases: main (what people stand beside: nose, cabin sides, sliding door), aft (roof, cowling, rear doors,
tail), int (cabin, small steel parts), ckp (cockpit, door gun, fuel tanks: the panels get twice the density, because the pilot looks at
them all the time). Charts marked lr have their own right side, so that the camouflage is no mirror image from above and from the front. The occlusion is the module's own (class Occ): it is taken from the whole
model, and texels shared by both sides get the lighter side's value, so nothing leaves its shadow on a wall it does not stand at."""
import numpy as np
import geo
import mv_geo as MG
import p_veh_mat as M
from p_veh_lib import Kit, curve, lerp, airfoil, sstep
from shaders import _c, mix, ao_tint
from noise import smoothstep, hash01

FLOOR, BULK, AFT = 42.6, 190.0, -123.0
HW, ZB, ZT, ZM = 47.6, 34.4, 135.0, 84.0
MASTX, HUBZ = -30.0, 173.84
WINS = (-104.0, -62.0, -20.0, 22.0, 64.0)       # portholes on both sides; one more on the right, opposite the door
WINZ, WINR = 97.0, 8.6
DOOR = (98.4, 155.8, FLOOR, 105.0)
HOOPS = (-83.0, -41.0, 1.0, 43.0, 84.0, 170.0)
PANES = [(4, 22, 7.654, 13), (24, 50.3, 7.654, 13), (52.3, 89, 7.654, 13), (24, 50.3, 5, 7), (52.3, 89, 5, 7)]      # nose glass: plan angles, section rows; the first is the sliding blister


# ---------------------------------------------------------------- sections: half loops from the keel (j 0) round the left side to the roof
def _unit():
    """the cabin section's points as parameters tau of its lower (negative) and upper superellipse"""
    lo = [('y', 0), ('y', 14), ('y', 27), ('y', 36), ('z', FLOOR), ('z', 52), ('z', 64), ('z', 75)]; hi = [('z', 86.5), ('z', 97), ('z', 105), ('z', 107.5), ('z', 115), ('z', 121), ('z', 127), ('y', 30), ('y', 20), ('y', 10), ('y', 0)]
    t = []
    for q, sgn, p, h in [(lo, -1, 4.2, ZM - ZB), (hi, 1, 2.8, ZT - ZM)]:
        for k, v in q:
            if k == 'y': yn = v / HW; zn = (1 - yn ** p) ** (1 / p)
            else: zn = abs(v - ZM) / h; yn = (1 - zn ** p) ** (1 / p)
            t.append(sgn * np.arctan2(zn ** (p / 2), yn ** (p / 2)))
    return np.array(t)


TAU = _unit(); NJ = len(TAU)
JZ = {52: 5, 64: 6, 75: 7, 86.5: 8, 97: 9, 105: 10, 107.5: 11, 115: 12, 121: 13, 127: 14, FLOOR: 4}


def sect(hw, zb, zt, zm, pl=4.2, pu=2.8, tau=TAU):
    """-> (n, 2) (y, z)"""
    s, c = np.abs(np.sin(tau)), np.abs(np.cos(tau)); p = np.where(tau < 0, pl, pu)
    return np.stack([hw * c ** (2 / p), np.where(tau < 0, zm - (zm - zb) * s ** (2 / p), zm + (zt - zm) * s ** (2 / p))], -1)


ZS = sect(HW, ZB, ZT, ZM)[:, 1]; VS = np.r_[0, np.cumsum(np.linalg.norm(np.diff(sect(HW, ZB, ZT, ZM), axis=0), axis=1))]      # height and girth of the cabin's rows


#        x     hw    zb     zt    zmid  p_low p_up      the keel turns up at the end into the end beam (fin)
TAIL = [(-123, 47.6, 34.4, 135.0, 84.0, 4.2, 2.8), (-140, 47.2, 35.6, 135.0, 84.5, 3.9, 2.8), (-160, 45.2, 40.5, 134.9, 87.0, 3.4, 2.7), (-180, 41.0, 49.5, 134.7, 92.0, 2.9, 2.6),
        (-200, 35.0, 62.0, 134.4, 99.0, 2.6, 2.5), (-220, 28.2, 76.5, 134.0, 106.0, 2.3, 2.3), (-240, 23.0, 88.5, 133.8, 111.5, 2.15, 2.15), (-262, 20.6, 94.0, 134.0, 114.0, 2.05, 2.05), (-300, 19.2, 97.0, 134.6, 116.0, 2, 2),
        (-420, 15.0, 107.5, 137.4, 122.5, 2, 2), (-464, 13.3, 111.4, 138.4, 125.2, 2, 2), (-478, 11.4, 113.2, 138.9, 126.2, 2, 2), (-490, 8.6, 115.4, 139.4, 127.4, 2, 2), (-506, 6.0, 119.0, 140.4, 129.6, 2, 2),
        (-522, 3.4, 124.5, 141.4, 133.0, 2, 2), (-534, .8, 132.0, 140.5, 136.4, 2, 2), (-536, .2, 135.0, 138.0, 136.5, 2, 2)]
#         keel or trailing edge   top or leading edge   half width, 0 = the boom's oval .. 1 = the fin's aerofoil: the skin between the last boom frame and the fin's tip
FIN = [((-462, 111.2), (-462, 138.4), 13.35, 0), ((-484, 113.6), (-466, 139.4), 13.2, .12), ((-505, 116.0), (-470.5, 140.7), 12.6, .3), ((-521, 119.2), (-475, 142.1), 11.8, .48), ((-532.5, 122.9), (-479, 143.5), 10.9, .63), ((-541.5, 128.2), (-483.5, 145.1), 10.0, .76), ((-547.8, 134.4), (-488, 147), 9.2, .85), ((-552, 141.2), (-493, 149.2), 8.4, .91),
       ((-555.4, 149), (-499.5, 152.8), 7.5, .96), ((-559, 157), (-507, 157.6), 6.6, 1), ((-562.8, 169), (-522, 169), 5.3, 1), ((-565.6, 183), (-538.5, 183), 4.0, 1), ((-565, 191), (-548, 191), 2.6, 1), ((-562, 193.5), (-554, 193.5), .05, 1)]
XN = [(34.4, 232), (37, 256), (42.6, 273), (52, 288.5), (64, 299.5), (75, 304.4), (80, 305.0), (86.5, 304.0), (97, 297.0), (105, 288.0), (107.5, 285.0), (115, 275), (121, 265.5), (127, 253), (131, 240), (133.5, 226), (135, 212)]


KEEL = np.array([(-300, 97.0), (-420, 107.5)] + [f[0] for f in FIN[:7]], float)


def cabin_pt(x, j):
    """cabin skin at x for a fractional section index j"""
    t = np.interp(j, np.arange(NJ), TAU); q = sect(HW, ZB, ZT, ZM, tau=t); return np.stack([np.broadcast_to(x, t.shape), q[..., 0], q[..., 1]], -1)


def tail_pt(x, j):
    t = np.interp(j, np.arange(NJ), TAU); k = curve(TAIL, np.ravel(x)).reshape(np.shape(x) + (6,)); q = sect(*[k[..., i] for i in range(6)], tau=t)
    return np.stack([np.broadcast_to(x, t.shape), q[..., 0], q[..., 1]], -1)


TH = np.array([0, 4, 13, 22, 24, 37, 50.3, 52.3, 64.5, 77, 89, 90.0])       # plan angles of the nose grid: the glass lies between 4-22, 24-50.3 and 52.3-89


def nose_th(th, j, pn=2.3):
    """nose skin: plan angle th in degrees (0 at the bulkhead, 90 on the centre line), j round the section"""
    r = np.radians(th); q = sect(HW, ZB, ZT, ZM, tau=np.interp(j, np.arange(NJ), TAU)); xn = curve(XN, q[..., 1].ravel()).reshape(q.shape[:-1])
    return np.stack([BULK + (xn - BULK) * np.sin(r) ** (2 / pn), q[..., 0] * np.cos(r).clip(0) ** (2 / pn), q[..., 1]], -1)


def nose_pt(k, j, pn=2.3): return nose_th(np.interp(k, np.arange(len(TH)), TH), j, pn)


def nose_z(th, z, off=0.0):
    """nose skin at height z, `off` units out along the normal"""
    th, z = np.broadcast_arrays(np.asarray(th, float), np.asarray(z, float)); jj = np.interp(z, sect(HW, ZB, ZT, ZM, tau=np.interp(np.linspace(0, NJ - 1, 800), np.arange(NJ), TAU))[:, 1], np.linspace(0, NJ - 1, 800))
    p = nose_th(th, jj); return p + normals(nose_th, th.clip(.5, 89.5), jj, .05, (230, 0, 84)) * off if off else p


def grid_of(f, a, js=None): return f(*np.meshgrid(np.asarray(a, float), np.arange(NJ, dtype=float) if js is None else np.asarray(js, float), indexing='ij'))


def normals(f, a, b, e=.02, c=None):
    """unit normals of a surface; turned away from the point c when given"""
    n = np.cross(f(a + e, b) - f(a - e, b), f(a, b + e) - f(a, b - e)); n = n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-9)
    return n if c is None else n * np.sign((n * (f(a, b) - np.asarray(c, float))).sum(-1, keepdims=True))


def side_y(z, off=0.0):
    """y of the cabin's skin at height z"""
    z = np.asarray(z, float); p = np.where(z < ZM, 4.2, 2.8); h = np.where(z < ZM, ZM - ZB, ZT - ZM); return HW * (1 - np.clip(np.abs(z - ZM) / h, 0, 1) ** p) ** (1 / p) + off


def roof_z(y): return ZM + (ZT - ZM) * (1 - (np.abs(y) / HW) ** 2.8) ** (1 / 2.8)


def side_top(y): return roof_z(y) - 1.0


# ---------------------------------------------------------------- glazed openings
def _sheet_of(P, part, mat, A, B, c, sg, atlas=None, K=None, dens=1.0, j0=0, **ck):
    """a skin that openings are cut into: positions, texture coordinates and the parameters of its rows and columns (the first is row j0 of the section)"""
    s = lambda l: np.r_[0, np.cumsum(l)]; u, v = s(np.linalg.norm(np.diff(P, axis=0), axis=2).mean(1)), s(np.linalg.norm(np.diff(P, axis=1), axis=2).mean(0)); w, h = u[-1], v[-1]
    return dict(P=P, T=np.stack(np.meshgrid(u / w, v / h, indexing='ij'), -1), A=np.asarray(A, float), B=np.asarray(B, float), part=part, mat=mat, c=c, sg=sg, j0=j0, chart=K.chart(w, h, mat, atlas, dens, **ck))


def _bil(G, F, a, b):
    from scipy.ndimage import map_coordinates
    ia, ib = np.interp(a, G['A'], np.arange(len(G['A']))), np.interp(b, G['B'], np.arange(len(G['B']))); return np.stack([map_coordinates(F[..., k], [ia, ib], order=1) for k in range(F.shape[-1])], -1)


def _part_grid(K, G, i, j, mask=None, flip_in=False, **kw):
    """columns i and rows j (index lists) of a sheet as one grid on the sheet's chart"""
    i, j = np.asarray(i), np.asarray(j) - G['j0']; it = K.grid(G['P'][i][:, j], None, G['part'], T=G['T'][i][:, j], chart=G['chart'], sg=G['sg'], out=G['c'], mask=mask, **kw); it['flip'] ^= flip_in; return it


def port(K, G, Gi, f, a, b, part, gpart, rad=2.2, inset=.5, k=3, n=0, lip=1.0, proud=.35, depth=.7, thick=1.7, lipi=1.4, proudi=.45, bulge=0.0, rings=1, share=None, mirror=True, lod=0, minlod=0, glass=True, outer=True, back=True, fine=1, slim=False):
    """a window in the block of a sheet G that its columns a and rows b (parameters of f, first and last = the block's edges) span.
    The ring round the hole starts on the sheet's own vertices, so no light shows at the joint. n: round, n sides, radius rad; else a
    rectangle `inset` inside the block with corners rad of k segments, `fine` points per cell on its lower and upper side. Gi: the lining behind it. Frame outside (lip wide, proud) and inside; slim: the inner one ends behind the lining, whose edge covers it."""
    a, b = np.asarray(a, float), np.asarray(b, float); am, bm = (a[0] + a[-1]) / 2, (b[0] + b[-1]) / 2; q = np.linspace(0, 1, 61); A = a[0] + (a[-1] - a[0]) * q; B = b[0] + (b[-1] - b[0]) * q
    la = np.r_[0, np.cumsum(np.linalg.norm(np.diff(f(A, np.full(61, bm)), axis=0), axis=1))]; lb = np.r_[0, np.cumsum(np.linalg.norm(np.diff(f(np.full(61, am), B), axis=0), axis=1))]; ha, hb = la[-1] / 2, lb[-1] / 2
    pa, pb = (lambda u: np.interp(u + ha, la, A)), (lambda v: np.interp(v + hb, lb, B)); ua, vb = np.interp(a, A, la) - ha, np.interp(b, B, lb) - hb
    if n: t = np.radians(-135) + np.arange(n) * 2 * np.pi / n; I = np.stack([rad * np.cos(t), rad * np.sin(t)], 1)
    else:
        X, Y = ha - inset, hb - inset; r = min(rad, X, Y); I = []; cut = lambda e: np.unique(np.concatenate([np.linspace(p, q, fine + 1) for p, q in zip(e[:-1], e[1:])]))[1:-1]; sa, sb = cut(ua), vb[1:-1]
        for cx, cy, t0, side in ((-1, -1, 180, sa), (1, -1, 270, sb), (1, 1, 0, sa[::-1]), (-1, 1, 90, sb[::-1])):
            t = np.radians(np.linspace(t0, t0 + 90, k + 1)); I += [(cx * (X - r) + r * np.cos(z), cy * (Y - r) + r * np.sin(z)) for z in t]
            I += [((s, cy * Y) if cx * cy > 0 else (cx * X, s)) for s in side if abs(s) < (X if cx * cy > 0 else Y) - r - .4]
        I = np.array(I)
    O = [(x, vb[0]) for x in ua[:-1]] + [(ua[-1], y) for y in vb[:-1]] + [(x, vb[-1]) for x in ua[:0:-1]] + [(ua[0], y) for y in vb[:0:-1]]; O = np.array(O)
    ang = lambda Q: (np.degrees(np.arctan2(Q[:, 1] / hb, Q[:, 0] / ha)) + 135 + 1e-4) % 360; o = np.argsort(ang(I), kind='stable'); I = I[o]; ai, ao = np.r_[ang(I), ang(I)[0] + 360], np.r_[ang(O), 360.]; ni, no = len(I), len(O); i = j = 0; F = []
    while i < no or j < ni:
        if j >= ni or (i < no and ao[i] + ao[i + 1] <= ai[j] + ai[j + 1]): F.append((i, (i + 1) % no, no + j % ni)); i += 1
        else: F.append((i % no, no + (j + 1) % ni, no + j)); j += 1
    F = np.array(F); Ia, Ib, Oa, Ob = pa(I[:, 0]), pb(I[:, 1]), pa(O[:, 0]), pb(O[:, 1]); H = f(Ia, Ib); c = np.asarray(G['c'][1], float)
    ref = lambda P: P - (c if G['c'][0] == 'c' else np.stack([P[..., 0], np.full(P.shape[:-1], c[1]), np.full(P.shape[:-1], c[2])], -1)); nr = lambda x, y, P: (lambda m: m * np.sign((m * ref(P)).sum(-1, keepdims=True)))(normals(f, x, y, 1e-2)); N = nr(Ia, Ib, H); n0 = N.mean(0)
    kw = dict(mirror=mirror, lod=lod, minlod=minlod); share = {} if share is None else share
    uvo = _bil(G, G['T'], np.r_[Oa, Ia], np.r_[Ob, Ib]); K.raw(np.vstack([_bil(G, G['P'], Oa, Ob), H]), F, uvo, None, G['part'], None, chart=G['chart'], sg=G['sg'], out=n0, **kw)
    if Gi is not None: K.raw(np.vstack([_bil(Gi, Gi['P'], Oa, Ob), H - N * thick]), F, _bil(Gi, Gi['T'], np.r_[Oa, Ia], np.r_[Ob, Ib]), None, Gi['part'], None, chart=Gi['chart'], sg=Gi['sg'], out=-n0, **kw)
    cl = lambda Q: np.concatenate([Q, Q[:1]]); H, N = cl(H), cl(N); t = np.gradient(np.concatenate([H[-2:-1], H, H[1:2]]), axis=0)[1:-1]; D = np.cross(t, N); D /= np.linalg.norm(D, axis=1, keepdims=True); D *= np.sign((D * (H - H[:-1].mean(0))).sum(1).mean())
    def ring(prof, mat, key, e, atlas=None):
        P = np.stack([H + D * x + N * y for x, y in prof], 1); q = np.cross(P[1, 0] - P[0, 0], P[0, 1] - P[0, 0]); it = K.grid(P, mat, part, chart=share.get(key), flip=q @ (D[0] * e[0] + N[0] * e[1]) < 0, crease=30, atlas=atlas, **kw); share.setdefault(key, it['chart'])
    if outer == 'cut': ring([(.02, .02), (-.2, -depth - .1)], 'frame', 'fo', (-1, .2))      # the flange itself is painted on the skin, a true circle
    elif outer: ring([(lip, -.06), (lip * .22, proud), (-.2, -depth - .1)] + ([(.3, -thick - .06)] if Gi is not None and not lipi else []), 'frame', 'fo', (.7, 1))
    if Gi is not None and lipi: ring([(-.22, -depth), (lipi, -thick + .3)] if slim else [(-.22, -depth), (lipi * .12, -thick - proudi), (lipi, -thick - .03)], 'framei', 'fi', (-1, -.2), G.get('ia', 'int'))
    if not glass: return H
    tt = np.linspace(1, 0, rings + 1); X, Y = np.r_[I[:, 0], I[:1, 0]][:, None] * tt, np.r_[I[:, 1], I[:1, 1]][:, None] * tt; g = f(pa(X), pb(Y)); gn = nr(pa(X), pb(Y), g); g = g + gn * (bulge * (1 - tt[None, :, None] ** 2) ** .75 - depth); g[:, -1] = g[:-1, -1].mean(0)
    T = np.stack([X / (2 * ha) + .5, Y / (2 * hb) + .5], -1)
    it = K.grid(g, 'glass', gpart, T=T, wh=(2 * ha, 2 * hb), chart=share.get('g'), out=n0, crease=80, atlas='glass', **kw); share.setdefault('g', it['chart'])
    if back: K.grid(g - gn * .12, None, gpart, T=T, chart=it['chart'], out=-n0, crease=80, **kw)      # seen from inside
    return H


# ---------------------------------------------------------------- the airframe
def _skin(K, n=18):
    xs = sorted({AFT, BULK, DOOR[0], DOOR[1], 116.5, 137.5} | {w + d for w in WINS for d in (-10.5, 10.5)}); ix = {round(x, 1): i for i, x in enumerate(xs)}; nx = len(xs); few = [0, ix[DOOR[0]], ix[DOOR[1]], nx - 1]
    fr = [x for x in np.arange(-123, 191, 20.9)]; mid = [(a + b) / 2 for a, b in zip(fr[:-1], fr[1:])]
    soot = SOOT
    wear = [(98, 46, 72, 9, .55), (156, 46, 72, 11, .6), (160, 46, 52, 12, .45), (127, 42, 43, 34, .72), (127, 40, 38, 26, .5), (182, 47, 84, 14, .35), (60, 30, 134, 40, .28), (150, 30, 134, 45, .3), (-30, 40, 128, 50, .25)]
    lines = [dict(ax='x', at=fr, al='v', st='lap', q=.07), dict(ax='x', at=mid, al='v', st='rivet', sp=2.8), dict(ax='v', at=[33, 58, 82, VS[JZ[107.5]], 134], al='x', st='lap'), dict(ax='v', at=[44, 70, 97, 123, 146], al='x', st='rivet', sp=2.8),
             dict(ax='x', at=[96.6, 157.4], al='z', st='rivet', sp=2.2, dome=1, rng=[('y', 0, 99), ('z', 40, 108)])]
    # the lap at 107.5 lies on the edge between the side's and the roof's chart: no joint in the open paint
    vw = VS[JZ[97]]; gv = lambda x, z, w, h, **k: dict(ax='xv', c=(x, np.interp(z, ZS, VS)), s=(w, h), **k)      # a hatch on the shoulder, laid out along the skin
    skp = K.part(seed=1, drip=[(-34, 128, 60, 6, .75), (-12, 124, 36, 4, .55), (12, 126, 44, 5, .5), (57, 129, 40, 5, .55), (72, 128, 26, 3, .4), (108, 122, 20, 4, .35), (-96, 126, 48, 6, .5), (-62, 88, 26, 4, .4), (40, 88, 22, 5, .35), (170, 116.5, 26, 6, .35), (182, 72, 26, 5, .35)], rings=[(w, vw, WINR) for w in WINS + (127.0,)], lines=lines, soot=soot, wear=wear, oil=[(-60, 30, 136, 90, 9, .7), (20, 30, 135, 60, 7, .4)],
                 hatches=[dict(ax='xz', c=(-41, 72), s=(8, 6), hinge='t', latch=1), dict(ax='xz', c=(174, 70), s=(7, 9), hinge='l', latch=2), gv(170, 121, 9, 5, hinge='t', latch=2), gv(-10, 122, 12, 5.6, hinge='t', latch=2, louv=4), gv(-83, 115.4, 7, 4, hinge='l', latch=1),
                          dict(ax='xa', c=(60, 18), s=(15, 9), rng=[('z', -99, 40)], latch=2), dict(ax='xa', c=(-60, 18), s=(20, 9), rng=[('z', -99, 40)], latch=2), dict(ax='xa', c=(150, 20), s=(12, 8), rng=[('z', -99, 40)], latch=2), dict(ax='xa', c=(10, 14), s=(3, 3), r=3, sp=0, rng=[('z', -99, 40)])])
    skd = K.part(**{q: v for q, v in K.parts[skp].items() if q not in ('R', 'o', 'rings')})      # the strip over the open door: the same skin without the ring of the porthole across the hold
    lip = K.part(seed=2, lines=[dict(ax='x', at=np.arange(-123, 191, 20.9), al='v', st='lap', sp=2.8, q=.22), dict(ax='v', at=[33, 58, 82, 112, 134], al='x', st='lap', sp=3.0, q=.18)], wear=[(127, 40, 46, 30, .5), (98, 45, 80, 16, .5), (156, 45, 80, 16, .5)])
    sg, sgi = K.sg(), K.sg(); ax_ = ('a', (0, 0, 84), (1, 0, 84)); P = grid_of(cabin_pt, xs); Q = P - normals(cabin_pt, *np.meshgrid(np.array(xs), np.arange(NJ, dtype=float), indexing='ij'), c=(33, 0, 84)) * 2.6; Q[:, [0, -1], 1] = 0
    # normals of a surface that runs along x have no x part, whatever the point they are turned from
    # the skin in three bands: belly and roof get fewer texels than the sides people stand at, the roof its own left and right
    jw = (JZ[86.5], JZ[107.5]); jd = (JZ[FLOOR], JZ[105]); d0, d1 = ix[DOOR[0]], ix[DOOR[1]]; v = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[0], axis=0), axis=1))]
    band = lambda j0, j1, dens, atlas=None, **k: _sheet_of(P[:, j0:j1 + 1], skp, 'skin', xs, np.arange(j0, j1 + 1), ax_, sg, atlas, K=K, dens=dens, j0=j0, v0=v[j0], **k)
    G = {1: dict(belly=band(0, jd[0], .6), side=band(jd[0], jw[1], 1.0), roof=band(jw[1], NJ - 1, .85, 'aft', lr=True))}; Gi = {1: _sheet_of(Q[:, 3:], lip, 'lining', xs, np.arange(3, NJ), ax_, sgi, 'int', K=K, dens=.8, j0=3, v0=v[3])}      # the lining starts just under the deck
    G[-1] = {k: dict(g, P=g['P'] * [1, -1, 1]) for k, g in G[1].items()}; Gi[-1] = dict(Gi[1], P=Gi[1]['P'] * [1, -1, 1])
    over = _sheet_of(P[d0:d1 + 1, jd[1]:jw[1] + 1], skd, 'skin', xs[d0:d1 + 1], np.arange(jd[1], jw[1] + 1), ax_, sg, K=K, j0=jd[1], v0=v[jd[1]]); K.keep.update(cabin=G, few=few, over=over, hem=Q[d0, jd[1]]); _part_grid(K, over, range(d1 - d0 + 1), range(jd[1], jw[1] + 1))
    for s in (1, -1):
        _part_grid(K, G[s]['belly'], [0, nx - 1], range(0, jd[0] + 1))
        for g, g1, fl in ((G[s]['side'], G[s]['roof'], False), (Gi[s], Gi[s], True)):
            kw = dict(flip_in=fl, lod=1 if fl else 3); j0 = g['j0']
            m = np.ones((3, jw[0] - j0), bool); m[1, jd[0] - j0:] = s < 0; _part_grid(K, g, few, range(j0, jw[0] + 1), None if s < 0 else m, mask_low=m, **kw)
            m = np.ones((nx - 1, jw[1] - jw[0]), bool); m[d0:d1, :jd[1] - jw[0] if fl else None] = s < 0; lo = m.copy()
            for w in WINS + (() if s > 0 else (127.0,)): m[ix[round(w - 10.5, 1)]] = False
            _part_grid(K, g, range(nx), range(jw[0], jw[1] + 1), m, mask_low=lo, hard_j=range(4), **kw)
            it = _part_grid(K, g1, few, range(jw[1], NJ), **kw)
            if not fl: K.keep.setdefault('flip', {})[s] = it['flip']
    fp, gp = K.part(seed=3), K.part(seed=4); sh = {}; b = np.arange(jw[0], jw[1] + 1); disc = K.keep['disc'] = K.chart(4, 4, 'darkglass'); far = K.keep['farnose'] = K.chart(12, 12, 'farglass'); K.keep['fardoor'] = K.chart(4, 4, 'fardoor')
    K.grid(np.array([[[BULK, y, z] for z in (60, 64)] for y in (20, 24)]), None, fp, chart=disc, out=(1, 0, 0), lod=0); K.grid(np.array([[[BULK, y, z] for z in (70, 82)] for y in (24, 36)]), None, fp, chart=far, out=(1, 0, 0), lod=0); K.grid(np.array([[[BULK, y, z] for z in (60, 64)] for y in (32, 36)]), None, fp, chart=K.keep['fardoor'], out=(1, 0, 0), lod=0)      # the tiles themselves lie inside the bulkhead: LOD2 and 3 draw their windows with them
    for s in (1, -1):
        f = lambda a_, b_, s=s: cabin_pt(a_, b_) * [1, s, 1]
        for w in WINS + (() if s > 0 else (127.0,)):
            hid = s > 0 and w == 64.0                         # behind the open sliding door: only its inside is seen
            port(K, G[s]['side'], Gi[s], f, (w - 10.5, w + 10.5), b, fp, gp, n=min(n, 18) if hid else n, rad=WINR, thick=2.6, share=sh, mirror=False, outer='cut' if not hid else False, back=s < 0 and w > 0); port(K, G[s]['side'], Gi[s], f, (w - 10.5, w + 10.5), b, fp, gp, n=12, rad=WINR, thick=2.6, lipi=0, share=sh, mirror=False, lod=1, minlod=1)
            if not hid: _dark(K, f, w, 9, s, fp, disc)
    _nose(K, fp, gp, disc, n < 20); _clam(K, lip, fp, gp, sh, disc, n - 6)
    return fp, gp, disc


def _dark(K, f, w, j, s, part, chart, r=WINR, mirror=False):
    """a flat dark disc in a porthole for the LODs without glass"""
    t = np.linspace(0, 2 * np.pi, 9); c = f(np.array(w, float), np.array(float(j))); q = np.stack([c[0] + r * np.cos(t), np.zeros(9), c[2] + r * np.sin(t)], 1); jj = np.interp(q[:, 2], f(np.full(181, float(w)), np.linspace(0, 18, 181))[:, 2], np.linspace(0, 18, 181)); q = f(q[:, 0], jj) + [0, .35 * s, 0]; q[-1] = q[0]
    K.grid(np.stack([q, np.tile(q[:-1].mean(0), (9, 1))], 1), None, part, T=np.full((9, 2, 2), .5), chart=chart, out=(0, s, 0), mirror=mirror, minlod=2)


def _unit_uv(P): a, b = P.shape[:2]; return np.stack(np.meshgrid(np.linspace(0, 1, a), np.linspace(0, 1, b), indexing='ij'), -1)


def _nose(K, fp, gp, disc, lean=False):
    """the glazed nose: nearly all glass, slim posts, a band between the upper and the lower panes"""
    js = [0, 1, 2, 3, 4, 5, 6, 7, 7.654, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18]; A, B = np.meshgrid(TH, np.array(js), indexing='ij'); P = nose_th(A, B); P[-1, :, 1] = 0; P[0] = [BULK - 1.2, 0, 84] + (P[0] - [BULK, 0, 84]) * .9972      # the rear edge runs in under the cabin's
    P[:, [0, -1], 1] = 0; n = len(TH); mk = np.ones((n - 1, len(js) - 1), bool)
    for a, b, c, d in PANES: mk[list(TH).index(a):list(TH).index(b), js.index(c):js.index(d)] = False
    lines = [dict(ax='v', at=[30, 134], al='u', st='lap', sp=2.6), dict(ax='x', at=[206, 226, 246], al='v', st='lap', sp=2.6), dict(ax='v', at=[79, 83], al='u', st='rivet', sp=2.6, both=False), dict(ax='v', at=[148], al='u', st='rivet', sp=2.6), dict(ax='x', at=[191.2], al='z', st='gap', w=.10, sp=2.6, both=False, off=(1.2,))]
    p = K.part(seed=5, lines=lines, wear=[(255, 20, 128, 25, .3), (300, 0, 80, 14, .25), (210, 30, 132, 22, .3)], hatches=[dict(ax='xa', c=(240, 13), s=(9, 7), rng=[('z', 0, 50)], latch=2), dict(ax='xz', c=(214, 63), s=(8, 8), hinge='l', latch=2, rng=[('y', -99, 99)]), dict(ax='xa', c=(222, 13), s=(8, 5), rng=[('z', 128, 140)], latch=2)])
    pi_ = K.part(seed=6, lines=[dict(ax='v', at=[24, 142, 160], al='u', st='lap', sp=2.6), dict(ax='x', at=[207, 224, 241], al='v', st='rivet', sp=2.6)], wear=[(215, 44, 80, 16, .5), (240, 40, 60, 16, .4)])
    c = ('c', (228, 0, 84)); G = _sheet_of(P, p, 'skin', TH, js, c, K.sg(), K=K, lr=True); Q = P - normals(nose_th, A.clip(.4, 89.6), B.clip(.03, NJ - 1.03), .05, (228, 0, 84)) * 1.7; Q[-1, :, 1] = 0; Q[:, [0, -1], 1] = 0
    Gi = _sheet_of(Q, pi_, 'cockpit', TH, js, c, K.sg(), 'ckp', K=K, dens=.72); G['ia'] = 'ckp'; I, J = range(n), range(len(js)); kw = dict(mirror=True, mask=mk, mask_low=mk)
    _part_grid(K, G, I, J, lod=1, hard_i=I, hard_j=J, **kw); _part_grid(K, Gi, I, J[4:], flip_in=True, lod=1, hard_i=I, hard_j=J, **dict(kw, mask=mk[:, 4:], mask_low=mk[:, 4:]))          # the liner starts well under the cockpit floor
    K.keep['nose'] = _part_grid(K, G, I, J, minlod=2, hard_i=I, hard_j=range(8, 14), **kw)      # its rows beside the glass stay, as the panes' do: no slit
    for a, b, c_, d in PANES: q = P[list(TH).index(a):list(TH).index(b) + 1, js.index(c_):js.index(d) + 1]; K.grid(q, None, fp, T=_unit_uv(q), chart=K.keep['farnose'], out=c, mirror=True, minlod=2, hard_i=range(9), hard_j=range(9))      # each pane carries its own dark frame
    for q, (a, b, c_, d) in enumerate(PANES):
        al, bl = [t for t in TH if a <= t <= b], [j for j in js if c_ <= j <= d]; sh = {}; bl_ = q == 0; f = nose_th
        port(K, G, Gi, f, al, bl, fp, gp, rad=4.6 if bl_ else 3.6, k=3 if lean or q > 2 else 4, fine=2 if q < 3 else 3, slim=True, inset=1.6 if bl_ else .5, lip=1.5 if bl_ else .8, lipi=1.4 if q < 3 else 0 if lean else .9, proud=.8 if bl_ else .3, bulge=4.6 if bl_ else 0, rings=2 if bl_ else 1, share=sh, depth=.2 if bl_ else .7)
        port(K, G, Gi, f, al, bl, fp, gp, rad=3.6, k=2, inset=1.6 if bl_ else .5, lip=1.2 if bl_ else .8, proud=.3, lipi=0, rings=1, bulge=2.5 if bl_ else 0, share=sh, lod=1, minlod=1)


def _clam(K, lip, fp, gp, sh, disc, np_=14):
    """clamshell doors and tail boom"""
    xt = [-123, -141, -149.5, -170.5, -183, -194, -205, -216, -228, -242, -262, -300, -420, -462]; P = grid_of(tail_pt, xt); P[:, [0, -1], 1] = 0; wi = xt.index(-149.5); mk = np.ones((len(xt) - 1, NJ - 1), bool); jw = (JZ[86.5], JZ[107.5]); mk[wi, jw[0]:jw[1]] = False
    bl = [-262, -300, -340, -380, -420, -460.8]; md = [(a + b) / 2 for a, b in zip(bl[:-1], bl[1:])]
    tp = K.part(seed=7, rep=.6, lines=[dict(ax='x', at=[-124.2], al='v', st='gap', sp=2.6), dict(ax='y', at=[0], al='x', st='gap', w=.22, sp=2.8, off=(1.3,), rng=[('x', -226, -124), ('z', 0, 100)], cell=False), dict(ax='x', at=[-226, -238], al='v', st='lap', cell=True), dict(ax='x', at=bl, al='v', st='lap', off=(.9, 2.0), q=.06), dict(ax='x', at=md, al='v', st='rivet', sp=2.8),
                              dict(ax='x', at=[-145, -166, -187, -207], al='v', st='rivet', sp=2.6), dict(ax='v', at=[45, 60, 75, 93], al='x', st='lap', sp=2.8, rng=[('x', -560, -238)]), dict(ax='v', at=[60, 88, 120], al='x', st='rivet', sp=2.8, rng=[('x', -226, -124)])],
                soot=SOOT, oil=[(-110, 20, 136, 120, 11, .55)], wear=[(-130, 47, 80, 12, .4), (-200, 8, 62, 16, .5), (-150, 12, 38, 20, .3)],
                hatches=[dict(ax='xz', c=(-320, 116), s=(9, 6), hinge='t', latch=2), dict(ax='xz', c=(-455, 125), s=(8, 5), hinge='t', latch=2), dict(ax='xz', c=(-181, 80), s=(13, 16), hinge='l', latch=1, r=4), dict(ax='xa', c=(-270, 0), s=(6, 6), r=6, rng=[('z', 0, 100)])],
                bars=[dict(ax='x', c=(-446,), s=(1.6,), col=(.60, .10, .07)), dict(ax='x', c=(-440,), s=(1.6,), col=(.60, .10, .07))])
    a_ = ('a', (-123, 0, 92), (-541, 0, 137)); b_ = xt.index(-242); tsg = K.sg(); G2 = _sheet_of(P[b_:], tp, 'skin', -np.array(xt[b_:], float), np.arange(NJ), a_, tsg, 'aft', K=K, dens=.85); G = _sheet_of(P[:b_ + 1], tp, 'skin', -np.array(xt[:b_ + 1], float), np.arange(NJ), a_, tsg, 'aft', K=K); K.keep['clam'] = _part_grid(K, G, range(b_ + 1), range(NJ), mk[:b_], mirror=True, hard_i=[wi, wi + 1], hard_j=range(jw[0], jw[1] + 1))
    # the round boom needs fewer rows than the doors: the first bay is stitched from one count to the other, from LOD2 on it just runs in under the doors
    c = BOOMJ; nb = len(xt) - b_; F = []
    for q, (j0, j1) in enumerate(zip(c[:-1], c[1:])): F += [(j, j + 1, NJ + q) for j in range(j0, j1)] + [(j1, NJ + q + 1, NJ + q)]
    K.raw(np.vstack([G2['P'][0], G2['P'][1][c]]), F, np.vstack([G2['T'][0], G2['T'][1][c]]), None, tp, None, chart=G2['chart'], sg=tsg, mirror=True, lod=1); f_ = K.items[-1]; v = f_['V']; F = np.array(F); n_ = np.cross(v[F[:, 1]] - v[F[:, 0]], v[F[:, 2]] - v[F[:, 0]]); o_ = v[F].mean(1) - [-250, 0, 112]; f_['F'] = np.where(((n_ * o_ * [0, 1, 1]).sum(1) < 0)[:, None], F[:, ::-1], F)
    it = _part_grid(K, G2, range(1, nb), c, mirror=True, lod=1); P2 = G2['P'][:2].copy(); P2[0] = (P2[0] - [0, 0, 111.5]) * [1, .985, .985] + [3, 0, 111.5]; _part_grid(K, dict(G2, P=np.concatenate([P2[:1], G2['P'][1:]])), range(nb), c, mirror=True, minlod=2)
    K.keep['boomsg'] = tsg; K.keep['boom'] = dict(G2, flip=it['flip'], mirror=True, P=np.concatenate([P2[:1], G2['P'][1:]])[:, c], T=G2['T'][:, c])
    # inside of the doors: the lining runs in under the cabin's, a frame hoop covers the joint
    n = xt.index(-228); xi = [-121.4] + xt[1:n + 1]; Q = grid_of(tail_pt, xi); Q[0] = cabin_pt(np.full(NJ, -121.4), np.arange(float(NJ)))
    Q = Q - normals(tail_pt, *np.meshgrid(np.array([-128.] + xt[1:n + 1]), np.arange(NJ, dtype=float), indexing='ij'), c=(-170, 0, 88)) * [0, 1, 1] * np.r_[1.5, np.full(n, 2.75)][:, None, None]; Q[:, [0, -1], 1] = 0
    lp = K.part(seed=8, lines=[dict(ax='x', at=[-150, -171, -192, -213], al='v', st='rivet', sp=2.6), dict(ax='v', at=[40, 60, 84, 108, 130], al='x', st='lap', sp=2.8, q=.2)], wear=[(-125, 40, 46, 20, .4)])
    Gi = _sheet_of(Q, lp, 'lining', -np.array(xi, float), np.arange(NJ), a_, K.sg(), 'int', K=K, dens=.75); ci = [0, 1, 2, 3, 5, 7, 8, 9, 10, 11, 13, 15, 16, 18]; _part_grid(K, Gi, range(n + 1), ci, mk[:n][:, ci[:-1]], flip_in=True, mirror=True, lod=1, hard_i=[wi, wi + 1], hard_j=range(6, 10))
    f = lambda a, b: tail_pt(-a, b); b = np.arange(jw[0], jw[1] + 1)
    port(K, G, Gi, f, (149.5, 170.5), b, fp, gp, n=np_, rad=7.6, thick=2.75, share=sh, back=False); port(K, G, Gi, f, (149.5, 170.5), b, fp, gp, n=8, rad=7.6, thick=2.75, lipi=0, share=sh, lod=1, minlod=1); _dark(K, tail_pt, -160, 9, 1, fp, disc, 7.6, True)
    # tail end of the hold: a flat frame with the escape hatch drawn on it
    e = K.part(seed=9, lines=[dict(ax='r', at=[99], al='y', st='rivet')], hatches=[dict(ax='yz', c=(0, 106), s=(12, 15), r=5, hinge='l', latch=2, w=.2)]); r = np.concatenate([Q[-1], (Q[-1] * [1, -1, 1])[::-1][1:]]); K.fan(r, r.mean(0), 'lining', e, (1, 0, 0), lod=1, atlas='int')
    # what tells that the rear opens: hinge fairings on the frame, latch and handle by the seam, a rubber seal
    h = K.part(seed=12)
    for z in (56, 84, 114): y = side_y(z); K.box((-3.4, -.9, -1.5), (3.4, .9, 1.5), 'skinplain', h, R=geo.rot('x', -np.degrees(np.arctan2(side_y(z + 1) - side_y(z - 1), 2))), t=(-124, y + .5, z), skip='-y', mirror=True, lod=0)
    k = curve(TAIL, np.array([-196.]))[0]; z0 = k[1]; K.tube([(-190, 3.4, z0 - 4.6), (-190, 3.4, z0 - 7), (-199, 3.4, z0 - 1.6), (-199, 3.4, z0 + 2.8)], .45, 'steel', h, sides=4, mirror=True, lod=0, caps=False, atlas='int'); K.box((-186, -1.6, z0 - 10), (-181, 1.6, z0 - 7.6), 'steel', h, lod=0, atlas='int', R=None)


# the section rows of the round boom and the exhaust stain that hump, roof and tail share
BOOMJ = [0, 1, 2, 3, 5, 8, 11, 13, 14, 15, 16, 18]
SOOT = [(6, 42, 146, 190, 10, .62), (2, 36, 139, 110, 13, .40)]


def _door(K, fp, gp, disc, n=18):
    """jambs, sill, rails, drip strip and the sliding door, run back along the left side; the boarding step"""
    x0, x1, z0, z1 = DOOR; jp = K.part(seed=13, wear=[(127, 41, 43, 34, 1.0), (156, 46, 75, 14, .9), (98.4, 46, 75, 14, .9)]); zz = np.array([z0, 52., 75., 90., z1]); one = np.ones(5); hem = K.keep['hem']      # the lining's own corner over the door: jambs and lintel end on it, no light between them
    for x, s in ((x0, 1), (x1, -1)):
        zj = np.array([z0, 52., 64., 75., 86.5, 97., z1]); q = np.stack([0 * zj + x, side_y(zj) - 2.8, zj], 1); q[-1, 1:] = hem[1:]; K.grid(np.stack([np.stack([0 * zj + x, side_y(zj, .02), zj], 1), q], 1), 'skinplain', jp, out=(s, 0, 0), lod=2, hard_i=range(7))      # the skin's own rows: no slit beside it
        K.strap(np.stack([one * (x - s * 1.25), side_y(zz, -.06), zz], 1), 2.2, .42, 'skinplain', jp, up=(0, 1, 0), lod=1, sides='tlr', ends=False); K.strap(np.stack([one * (x - s * .1), side_y(zz, -1.7), zz], 1), .9, .5 * s, 'black', jp, up=(1, 0, 0), sides='t', ends=False, lod=0)
    for z, s, e in ((z0, 1, (side_y(z0) - 2.25, z0)), (z1, -1, hem[1:])): y = side_y(z); K.grid(np.array([[[x, y, z], [x, *e]] for x in (x0 - .12, x1 + .12)]), 'skinplain', jp, out=(0, 0, s), lod=2)
    K.box((x0 + .2, side_y(z0) - 1.7, z0 - .3), (x1 - .2, side_y(z0) + .5, z0 + .42), 'treadmetal', jp, skip='-z-x+x', lod=0, atlas='int')
    rp = K.part(seed=14, wear=[(98, 49, 108, 30, .6), (60, 49, 108, 30, .6)]); yr = side_y(108.6)
    K.strap([(36.5, yr, 107.7), (159, yr, 107.7)], 1.9, 1.35, 'skinplain', rp, up=(0, 1, .12), lod=2); K.strap([(36.5, yr + 1.45, 107.0), (159, yr + 1.45, 107.0)], .5, .35, 'steel', rp, up=(0, 1, .12), lod=0, sides='tlr', atlas='int')
    K.strap([(36.5, side_y(40.6) - .3, 40.4), (159, side_y(40.6) - .3, 40.4)], 1.7, 1.7, 'skinplain', rp, up=(0, 1, -.3), lod=2); K.strap([(34, side_y(112.2) - .1, 112.2), (160, side_y(112.2) - .1, 112.2)], .5, .8, 'skinplain', rp, up=(0, 1, .3), lod=1, sides='tlr')
    # the door itself: x 37.5..95.5, one porthole that lines up with the cabin's
    xs = np.array([37.5, 53.5, 74.5, 95.5]); jj = np.arange(4., 12); O = 2.2; f = lambda a, b: cabin_pt(a, b) + [0, O, 0]
    dp = K.part(seed=10, lines=[dict(ax='x', at=[39.2, 93.8], al='z', st='rivet', sp=2.4), dict(ax='z', at=[45, 80, 105.6], al='x', st='rivet', sp=2.4), dict(ax='z', at=[80], al='x', st='lap', sp=0)], wear=[(90, 48, 76, 8, .9), (92, 48, 60, 12, .45), (66, 48, 44, 22, .5), (92, 48, 96, 10, .4)], hatches=[dict(ax='xz', c=(64, 61.5), s=(18, 11), r=3.5, sp=0, w=.14)])
    G = _sheet_of(grid_of(f, xs, jj), dp, 'skin', xs, jj, ('a', (0, 0, 84), (1, 0, 84)), K.sg(), K=K, dens=1.33);      # its chart is as tall as the space beside the nose in the atlas
    mk = np.ones((3, 7), bool); mk[1, 4:7] = False; _part_grid(K, G, range(4), range(8), mk, hard_j=(4, 5, 6)); sh = {}; b = np.array([8., 9, 10, 11])
    port(K, G, None, f, (53.5, 74.5), b, fp, gp, n=n, rad=WINR, depth=1.1, share=sh, mirror=False, back=False); port(K, G, None, f, (53.5, 74.5), b, fp, gp, n=10, rad=WINR, depth=1.1, share=sh, mirror=False, lod=1, minlod=1); _dark(K, f, 64., 9, 1, fp, disc)
    P = G['P']
    for e, o in ((np.s_[0, :], (-1, 0, 0)), (np.s_[-1, :], (1, 0, 0)), (np.s_[:, 0], (0, 0, -1)), (np.s_[:, -1], (0, 0, 1))): q = P[e]; K.grid(np.stack([q, q - [0, 1.5, 0]], 1), 'skinplain', dp, out=o, lod=2)
    K.grid(np.stack([P[-1] + [.6, -.35, 0], P[-1] + [.6, -1.2, 0]], 1), 'black', dp, out=(1, 0, 0), lod=0)                       # rubber edge
    y = side_y(76) + O; K.box((86.9, y - .1, 70.6), (91.1, y + .45, 81.4), 'steel', rp, bev=.18, skip='-y', lod=0, atlas='int'); K.tube([(89, y + .3, 71.8), (89, y + 1.9, 72.8), (89, y + 1.9, 79.2), (89, y + .3, 80.2)], .42, 'steel', rp, sides=6, lod=0, caps=False, atlas='int')
    for x in (45, 88): K.box((x - 2.6, yr + .9, 104.4), (x + 2.6, yr + 2.7, 109.4), 'skinplain', rp, lod=1); K.tube([(x, yr + 2.8, 107.4), (x, yr + 3.3, 107.4)], .8, 'steel', rp, sides=8, lod=0, atlas='int')
    # boarding step on two bolted feet with a stay; grab handle in front of the door
    for x in (118, 140): K.tube([(x, 36.8, 41), (x, 39.6, 29), (x, 40.4, 27.2)], .62, 'gear', rp, sides=6, lod=1, caps=False, atlas='int')
    K.tube([(118.6, 40, 28.4), (129, 29, 35.6)], .45, 'gear', rp, sides=5, lod=0, atlas='int', caps=False); K.tube([(139.4, 40, 28.4), (129, 29, 35.6)], .45, 'gear', rp, sides=5, lod=0, atlas='int', caps=False)
    K.box((116.6, 38.2, 25.7), (141.4, 43.4, 27.1), 'treadmetal', rp, lod=1, atlas='int')
    y = side_y(66), side_y(90); K.tube([(161, y[0] - .2, 66), (161, y[0] + 2.4, 67.6), (161, y[1] + 2.6, 88.4), (161, y[1] - .2, 90)], .5, 'steel', rp, sides=6, lod=1, caps=False, atlas='int')
    for z in (66, 90): K.lathe([(1.4, 0), (1.2, .4)], 'steel', rp, (161, side_y(z), z), (0, 1, 0), sides=8, out=('a', (161, 0, z), (161, 1, z)), lod=0, atlas='int')


def _tanks(K, lean=False):
    """external fuel tanks on cradles, tied by steel bands: their backs follow the hull. The left one stops short of the open door, the right
    one runs further forward (heater fairing ahead of it)"""
    e = np.array([.10, .22, .40, .66, 1.0]); k1 = np.sqrt(np.clip(1 - (1 - e) ** 2, 0, 1)); pw = 2 / 2.5; ch = {}; nt = 13 if lean else 15
    def ring(k, th, off=0.0):
        """section at end-cap scale k: (y, z), held off the hull"""
        c, s = np.cos(th), np.sin(th); z = 65 + (19.5 * k + off) * np.sign(s) * np.abs(s) ** pw; y = 49.0 + (9.4 * k + off) * np.sign(c) * np.abs(c) ** pw; return np.maximum(y, side_y(z) - 1.0), z
    th = np.linspace(-.70 * np.pi, .70 * np.pi, nt)
    for s, x0, x1 in ((-1, -118, 78), (1, -118, 31)):
        xs = np.concatenate([x0 + 13 * e, x1 - 13 * e[::-1]]); k = np.r_[k1, k1[::-1]]; P = np.zeros((10, nt, 3)); bx = [x0 + 27, x1 - 27] if x1 - x0 < 150 else [x0 + 27, (x0 + x1) / 2, x1 - 27]
        for i in range(10): y, z = ring(k[i], th); P[i] = np.stack([np.full(nt, xs[i]), y * s, z], 1)
        cx = (x0 + x1) / 2; pt = K.part(seed=20 + s, lines=[dict(ax='x', at=[x0 + 13, x1 - 13], al='v', st='lap', w=.12, sp=2.2, off=(.7,)), dict(ax='x', at=[x0 + 13 + (x1 - x0 - 26) * f for f in (.33, .67)], al='v', st='lap', sp=0), dict(ax='v', at=[25], al='x', st='lap', sp=0, rng=[('x', x0 + 13, x1 - 13)])], rep=.5,
                    hatches=[dict(ax='xz', c=(x0 + 42, 74), s=(3.6, 3.2), r=3.2, hinge='t', latch=1)], wear=[(cx, 54, 84, 50, .32), (x0 + 42, 58, 74, 9, .5)], drip=[(x0 + 42, 71, 24, 4, .95), (x1 - 40, 80, 26, 5, .4), (x0 + 74, 82, 30, 7, .35)])
        sg = K.sg(); K.keep.setdefault('tank', []).append(K.grid(P, 'skin', pt, out=('a', (0, s * 50, 65), (1, s * 50, 65)), sg=sg, crease=60, dens=.9, atlas='ckp'))
        for i, xe, o in ((0, x0, -1), (-1, x1, 1)):                # the poles of the domes are mapped flat: no lines run together there
            r = P[i]; c = np.array([xe, r[:, 1].mean(), r[:, 2].mean()]); q = np.stack([r, lerp(r, c, .5) + [o * .75 * abs(xe - r[0, 0]) - (lerp(r, c, .5) - r)[0, 0], 0, 0], np.tile(c, (nt, 1))], 1)[:, np.s_[:] if o > 0 else np.s_[::2]]; q = np.vstack([q, q[:1]]); lo, w_ = r.min(0)[1:], np.ptp(r, 0)[1:]
            K.grid(q, 'skin', pt, out=(o, 0, 0), T=(q[..., 1:] - lo) / w_, wh=tuple(w_), sg=sg, crease=60, dens=.9 if o > 0 else .6, atlas='ckp')
        t2 = np.linspace(-.70 * np.pi, .70 * np.pi, 13)
        for x in bx:
            y, z = ring(1, t2, .02); q = np.stack([np.full(13, x), y * s, z], 1); o = q - [x, s * 49, 65]; K.strap(q, 2.3, .22, 'band', pt, up=o, sides='t', ends=False, lod=1, share=ch, atlas='int')
            y, z = ring(1, np.array([.30]), .3); K.box((-.7, -.3, -2.1), (.7, .9, 2.1), 'steel', pt, skip='-y', R=np.diag([1., s, 1]) @ geo.rot('x', 17), t=(x, s * y[0], z[0]), lod=0, atlas='int')
            K.box((x - 1.6, s * 40, 42), (x + 1.6, s * 47.5, 48.6), 'gear', pt, lod=1, atlas='int', skip='+z-y' if s > 0 else '+z+y', taper=lambda q, s=s: q + np.stack([0 * q[..., 0], np.where(np.abs(q[..., 1]) < 44, s * (q[..., 2] - 42) * .58, 0), 0 * q[..., 0]], -1))      # the end in the wall leans with it: nothing comes out of the lining
        y = side_y(84.2); K.strap([(x0 + 14, s * (y - .1), 84.6), (x1 - 14, s * (y - .1), 84.6)], 1.2, 2.6, 'skinplain', pt, up=(0, s, -.25), sides='tlr', lod=0)          # closing strip along the top
        K.tube([(x0 + 13, s * 50, 84), (x0 + 13, s * 50, 87), (x0 + 13, s * 47, 89)], .55, 'steel', pt, sides=5, lod=0, atlas='int', caps=False)
    hp = K.part(seed=23, lines=[dict(ax='x', at=[86, 104], al='z', st='lap')], hatches=[dict(ax='xz', c=(95, 66), s=(5, 7), hinge='l', latch=2, louv=5)]); th = np.linspace(-np.pi / 2, np.pi / 2, 11); P = np.zeros((6, 11, 3))
    for i, (x, w, h) in enumerate([(78, 6.0, 16.5), (86, 7.0, 17.5), (104, 7.0, 17.5), (112, 5.6, 15.5), (117, 3, 10.5), (119, .3, 5)]): P[i, :, 0] = x; P[i, :, 2] = 65 + h * np.sin(th); P[i, :, 1] = -np.maximum(side_y(P[i, :, 2]) - .9, 46.4 + w * np.cos(th) ** .8)
    P[:, 0, 1] = -(side_y(P[:, 0, 2]) - .9); P[:, -1, 1] = -(side_y(P[:, -1, 2]) - .9); K.grid(P, 'skin', hp, out=(0, -1, 0)); o = np.array([115.5, -51.5, 65]); kw = dict(sides=12, lod=1); a_ = ('a', o, o + [1, 0, 0])
    K.lathe([(3.8, -2), (3.8, 6), (3.1, 6.5)], 'soot', hp, o, (1, 0, 0), out=a_, **kw); K.lathe([(3.1, 6.5), (3.0, 3.6)], 'soot', hp, o, (1, 0, 0), out=a_, **kw); K.items[-1]['flip'] ^= True; K.lathe([(3.05, 3.6), (0, 3.6)], 'soot', hp, o, (1, 0, 0), out=(1, 0, 0), **kw)      # its bottom sits ahead of the fairing's nose


#      x    hw    ztop  exponent      the hump of the engine and gearbox cowling
HUMP = [(-120, 6, 134.3, 2.2), (-116, 14, 141, 2.3), (-106, 21, 146, 2.5), (-90, 26, 151, 2.7), (-70, 28.6, 155.5, 2.8), (-48, 30, 158, 2.9), (-12, 30.4, 158.4, 2.9), (20, 30.4, 159.6, 2.8), (44, 30, 160.2, 2.7), (58, 28.6, 158, 2.6), (68, 25, 152, 2.5), (75, 18, 144, 2.4)]


def hump_y(x, z):
    k = curve(HUMP, np.ravel(x)).reshape(np.shape(x) + (3,)); return k[..., 0] * (1 - np.clip((z - 131) / (k[..., 1] - 131), 0, .999) ** k[..., 2]) ** (1 / k[..., 2])


def _snap(P, c, m=12):
    """-> f(points, height), n(points): the points moved along the normal onto the drawn facets of the grid P (not onto the ideal surface) and lifted;
    the smoothed normals there. c (y, z) is inside"""
    from scipy.spatial import cKDTree
    from scipy.ndimage import map_coordinates
    a, b = np.meshgrid(np.linspace(0, P.shape[0] - 1, (P.shape[0] - 1) * m + 1), np.linspace(0, P.shape[1] - 1, (P.shape[1] - 1) * m + 1), indexing='ij'); D = np.stack([map_coordinates(P[..., k], [a, b], order=1) for k in range(3)], -1); N = np.cross(np.gradient(D, axis=0), np.gradient(D, axis=1)); D, N = D.reshape(-1, 3), N.reshape(-1, 3)
    N = N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9); N = N * np.sign((N * (D - np.array([0, *c]) - D * [1, 0, 0])).sum(1, keepdims=True)); tr = cKDTree(D)
    def nr(p): n = N[tr.query(p, k=60)[1]].mean(1); return n / np.linalg.norm(n, axis=1, keepdims=True)
    def f(p, h):
        for _ in range(4): i = tr.query(p)[1]; p = p - N[i] * ((p - D[i]) * N[i]).sum(1, keepdims=True)
        return p + nr(p) * np.broadcast_to(h, (len(p),))[:, None]
    return f, nr


def _cowl(K):
    """engine and gearbox cowling: two long round nacelles with open intakes (first series, no dust covers), bedded on the roof, the common
    hump behind them, round jet pipes in a collar, the fan scoop, mast collar"""
    cp = K.part(seed=30, drip=[(-36, 152, 24, 7, .8), (-22, 156, 26, 5, .6), (-64, 148, 20, 6, .6), (40, 152, 20, 4, .5)], lines=[dict(ax='x', at=[-92, -60, -26, 30, 56], al='v', st='gap', w=.12), dict(ax='x', at=[-76, -45], al='v', st='rivet'), dict(ax='v', at=[14, 34], al='x', st='gap', w=.12, sp=2.6), dict(ax='v', at=[24, 46], al='x', st='rivet')],
                soot=SOOT, oil=[(-20, 14, 158, 60, 9, .8), (-50, 28, 142, 50, 9, .7)], wear=[(-60, 26, 146, 10, .5), (-30, 12, 158, 22, .35)],
                hatches=[dict(ax='xz', c=(-43, 144), s=(11, 6), hinge='t', latch=2, louv=6), dict(ax='xz', c=(-14, 146), s=(7, 6), hinge='t', latch=2), dict(ax='xz', c=(-75, 143), s=(9, 5.5), hinge='t', latch=2), dict(ax='xa', c=(-55, 0), s=(8, 7), rng=[('z', 150, 170)], latch=2)])
    th = np.linspace(np.pi / 2, 0, 9)[::-1]; P = np.zeros((len(HUMP), 10, 3))
    for i, (x, w, zt, p) in enumerate(HUMP): q = np.stack([w * np.cos(th) ** (2 / p), 131 + (zt - 131) * np.sin(th) ** (2 / p)], 1)[::-1]; q[0, 0] = 0; P[i, :9, 0] = x; P[i, :9, 1:] = q; P[i, 9] = [x, w * 1.02, 123.5]; P[i, 8:, 2] = np.maximum(P[i, 8:, 2], roof_z(P[i, 8:, 1]) - 1.6)      # its foot ends in the roof's skin: deeper it would hang through the cabin's ceiling
    K.keep['hump'] = K.grid(P, 'skin', cp, out=('a', (0, 0, 138), (1, 0, 138)), mirror=True, lr=True, dens=.8); on, nr = _snap(P[:, :9], (0, 138))
    # nacelles: skin, rolled bare lip, duct, engine face with vanes, bullet and struts
    np_ = K.part(seed=31, lines=[dict(ax='x', at=[82, 108, 131, 143], al='v', st='gap', w=.11, sp=2.4), dict(ax='x', at=[95, 120], al='v', st='rivet')], wear=[(146, 15, 147, 14, .45), (110, 28, 147, 7, .6)], oil=[(100, 22, 138, 30, 7, .5)], hatches=[dict(ax='xz', c=(120, 148), s=(8, 5), hinge='t', latch=2, rng=[('a', 15, 40)]), dict(ax='xz', c=(94, 150), s=(9, 5), hinge='t', latch=2, rng=[('a', 15, 40)])],
                 bars=[dict(ax='x', c=(144.8,), s=(.7,), col=(.62, .12, .08))])
    o = np.array([46, 15.2, 147.0]); ax = o + [100, 0, 0]; oa = ('a', o, ax); kw = dict(sides=24, mirror=True, out=oa, crease=50)      # aft of x 60 they taper into the hump
    K.keep['nac'] = K.lathe([(9.8, -7), (12.7, 9), (13.4, 26), (13.3, 78), (12.8, 92), (11.8, 99.6), (11.0, 102.2)], 'skin', np_, o, lr=True, dens=.76, **kw); K.lathe([(11.0, 102.2), (10.7, 103.5), (9.9, 104), (9.15, 102.6)], 'lipmetal', np_, o, lod=2, **kw)
    dp = K.part(seed=34); K.lathe([(9.15, 102.6), (8.95, 89)], 'duct', dp, o, lod=1, **kw); K.items[-1]['flip'] ^= True; K.lathe([(9.3, 90), (0, 90)], 'vanes', np_, o, sides=22, mirror=True, out=(1, 0, 0), wh=(18.6, 18.6), lod=1); it = K.items[-1]; it['T'] = np.stack([(it['P'][..., 1] - o[1]) / 18.6 + .5, (it['P'][..., 2] - o[2]) / 18.6 + .5], -1)
    K.lathe([(3.5, 90), (3.3, 95.5), (2.4, 99.2), (0, 101)], 'duct', np_, o, sides=11, mirror=True, out=oa, lod=0)
    for a in range(3): t = np.radians(90 + 120 * a); d = np.array([0, np.cos(t), np.sin(t)]); K.strap([o + [92, 0, 0] + d * 3, o + [92, 0, 0] + d * 9.1], 4.0, .7, 'duct', np_, up=np.cross([1, 0, 0], d), mirror=True, lod=0, ends=False, sides='tb')
    K.fan(o + [103.7, 0, 0] + 10.4 * np.stack([np.zeros(13), np.cos(np.linspace(0, 2 * np.pi, 13)), np.sin(np.linspace(0, 2 * np.pi, 13))], 1), o + [103.7, 0, 0], None, np_, (1, 0, 0), chart=_first(K, 'duct'), mirror=True, minlod=2); K.items[-1]['T'][:] = (.5, .97); K.keep['mouth'] = K.items[-1]
    # the bed: fillets from the roof up to the nacelles' sides, the deck between them and the chin in front
    bp = K.part(seed=33, lines=[dict(ax='x', at=[82, 108, 131], al='v', st='lap', sp=2.6), dict(ax='v', at=[14.5], al='x', st='rivet', sp=2.6)], oil=[(110, 24, 134, 40, 6, .5)])
    ph = np.radians([3, 3, 3, 20, 44, 68, 92, 122]); xt = np.array([58, 100, 128, 136, 139.5, 140.5, 140.5, 140]); hy = lambda x, z: float(hump_y(np.array(float(x)), z)); r = np.array([13.3, 13.3, 13.0, 12.4, 12.1, 12.0, 12.0, 12.0]); top = np.vstack([np.stack([xt, 15.2 + r * np.cos(ph), 147 - r * np.sin(ph)], 1), [(138.5, 2.8, 140), (138.5, 0, 140.6)]]); top = np.vstack([[(33, hy(33, 133) - .7, 133), (47, hy(47, 139) - .7, 139)], top])      # the last two rows die out on the hump's flank
    bot = np.array([(31, 31.0), (45, 33.2), (58, 34.8), (100, 34.8), (130, 34.8), (142, 33.4), (150, 28.6), (153.6, 21.5), (154.4, 14.5), (152.8, 8), (150.6, 3), (150, 0)]); bot = np.column_stack([bot, roof_z(bot[:, 1]) - .25]); P = np.stack([np.column_stack([lerp(top[:, :2], bot[:, :2], f ** 1.8), lerp(top[:, 2], bot[:, 2], f)]) for f in (0, .4, .72, 1)], 1)
    K.keep['bed'] = K.grid(P, 'skin', bp, out=('c', (100, 8, 125)), mirror=True, hard_i=(4, 8), lr=True); K.grid(np.array([[(x, y, z) for y in (-3.2, 3.2)] for x, z in ((66, 143.4), (128, 143.4), (139, 140.4))]), 'skin', bp, out=(0, 0, 1), lod=2)
    # fan scoop for the oil coolers over the gearbox: outer skin, rolled lip, inner skin and the grille set back in it
    sc = [(14, 3, 158.0), (24, 8, 163.5), (40, 9.4, 166.4), (55, 9.4, 166.8), (57.5, 9.0, 166.4), (57.2, 8.3, 165.7), (48, 8.2, 165.4)]; P = np.zeros((7, 10, 3)); t2 = np.linspace(0, np.pi, 10)
    for i, (x, w, z) in enumerate(sc): P[i, :, 0] = x; P[i, :, 1] = w * np.sign(np.cos(t2)) * np.abs(np.cos(t2)) ** .75; P[i, :, 2] = 154 + (z - 154) * np.sin(t2) ** .75
    K.grid(P[:5], 'skin', cp, out=('a', (0, 0, 156), (1, 0, 156)), lod=2, lr=True); K.grid(P[4:], 'duct', np_, out=('a', (0, 0, 157), (1, 0, 157)), lod=1); K.items[-1]['flip'] ^= True; Q = P[-1]; K.fan(np.vstack([Q, Q[:1]]), (48, 0, 158), 'grille', np_, (1, 0, 0), lod=2)
    # jet pipes: round, out of a collar in the cowl's side with a dark gap round them
    ex = K.part(seed=32, lines=[dict(ax='x', at=[99], al='z', st='rivet')]); C = np.array([(27, 20, 147), (17, 32, 147), (8.4, 40.6, 146.5), (1.4, 46, 146)], float); n = 22; t = np.linspace(0, 2 * np.pi, n + 1); e2 = np.array([0, 0, 1.]); R = []
    ds = np.array([(-.66, .75, 0), (-.68, .73, -.03), (-.75, .66, -.05), (-.79, .61, -.06)]); at = lambda c, d, r: c + r * (np.cos(t)[:, None] * np.cross(d / np.linalg.norm(d), e2) + np.sin(t)[:, None] * np.cross(np.cross(d, e2), d) / np.linalg.norm(np.cross(np.cross(d, e2), d)))
    for c, d, r in ((C[0], ds[0], 8.7), (C[2], ds[2], 8.7), (C[3] - ds[3] * .6, ds[3], 9.05), (C[3], ds[3], 9.2), (C[3], ds[3], 8.45)): q = at(c, d, r); q[-1] = q[0]; R.append(q)
    # the pipe leaves the cowl at a slant, over its shoulder: collar and bore start where the pipe's own rays meet the hump and lie on its facets
    ax_ = C[2] - C[0]; ax_ = ax_ / np.linalg.norm(ax_); shut = lambda q: np.vstack([q[:-1], q[:1]])
    def meet(r):
        q = at(C[0], ax_, r); s = np.zeros(n + 1)
        for _ in range(60): p = q + s[:, None] * ax_; s += .5 * (hump_y(p[:, 0], p[:, 2]) - p[:, 1]) / ax_[1]
        return shut(on(q + s[:, None] * ax_, 0))
    B = meet(9.2); T_ = np.cross(nr(B), np.gradient(np.vstack([B[-2:-1], B, B[1:2]]), axis=0)[1:-1]); T_ /= np.linalg.norm(T_, axis=1, keepdims=True); T_ *= np.sign((T_ * (B - B[:-1].mean(0))).sum(1).mean()); oval = lambda w, h: shut(on(B + T_ * w, h)); q = meet(7.9); R.append(shut(on(q, .7))); c0 = q[:-1].mean(0) + [-.4, 1.2, 0]
    P = np.stack(R, 1); K.keep['pipe'] = K.grid(P[:, :5], 'heat', ex, mirror=True, out=('a', C[1], C[3]), crease=50); K.grid(P[:, 4:], 'bore', ex, mirror=True, out=None, flip=_in(P[:, 4:], C[3]), crease=60, lod=1); K.fan(P[:, 5], c0, 'soot', ex, ds[3], mirror=True, lod=1); K.lathe([(4.2, .1), (3.9, 3), (2.4, 7), (0, 9)], 'bore', ex, c0, C[3] - c0, sides=10, mirror=True, out=('a', c0, C[3]), lod=0); K.keep['pipeend'] = K.fan(P[:, 4], C[3] - ds[3] * .3, None, ex, ds[3], chart=_first(K, 'soot'), mirror=True, minlod=2)
    cl = K.part(seed=35, lines=[dict(ax='v', at=[1.0], al='u', st='rivet', sp=2.6)], soot=SOOT); K.grid(np.stack([oval(3.9, .14), oval(2.2, .55), oval(.5, 1.0), oval(.25, -1.2)], 1), 'skin', cl, mirror=True, out=(.2, 1, 0), crease=50, lod=2, lr=True)
    # mast collar, steps, handrails, aerial and beacon
    K.lathe([(13.2, 156.5), (12.6, 158.8), (9.2, 160.2), (8.6, 162), (5.6, 162.8), (5.2, 165), (0, 165)], 'gear', ex, (MASTX, 0, 0), (0, 0, 1), sides=14, out=('a', (MASTX, 0, 0), (MASTX, 0, 1)), lod=2, atlas='int')
    for x in (118, 92): K.tube([(x - 5, 27.9, 150), (x - 4.4, 29.8, 150.2), (x + 4.4, 29.8, 150.2), (x + 5, 27.9, 150)], .48, 'steel', ex, sides=3, mirror=True, lod=0, caps=False, atlas='int')
    for x, z in ((-20, 139), (4, 135)): K.box((x - 3.2, hump_y(np.array(float(x)), z) - .4, z - 1.3), (x + 3.2, hump_y(np.array(float(x)), z) + .25, z + 1.3), 'black', ex, mirror=True, lod=0, skip='-y', atlas='int')
    _rod(K, [(-108, 0, 145), (-112, 0, 165)], [.55, .3], 'steel', ex, sides=5, lod=0, atlas='int'); K.lathe([(2.6, 0), (2.6, 1.2)], 'steel', ex, (-108, 0, 144.6), (-.2, 0, 1), sides=8, out=('a', (-108, 0, 144), (-108.2, 0, 145)), lod=0, atlas='int')
    K.lathe([(4.2, -.6), (4.1, .9), (3.2, 1.3)], 'gear', ex, (-84, 0, 152.2), (-.2, 0, 1), sides=12, out=('c', (-84, 0, 150)), lod=1, atlas='int'); K.lathe([(3.0, 1.2), (3.0, 3.2), (2.2, 5), (0, 5.8)], 'beacon', ex, (-84, 0, 152.2), (-.2, 0, 1), sides=12, out=('c', (-84, 0, 152)), lod=1, atlas='int')


def _in(P, c):
    """flip needed so that a tube grid faces its axis point c"""
    n = np.cross(P[1, 0] - P[0, 0], P[0, 1] - P[0, 0]); return n @ (P[0, 0] - c) > 0


def _first(K, mat):
    """a chart of that material that LOD0 fills: far parts borrow it"""
    return next(i for i, c in enumerate(K.charts) if c['mat'] == mat)


def _tail(K):
    fp = K.part(seed=40, rep=.5, lines=[dict(ax='z', at=[146, 164, 176, 186], al='x', st='lap'), dict(ax='z', at=[155, 170, 181], al='x', st='rivet'), dict(ax='v', at=[13.5, 32], al='z', st='lap', sp=2.6, rng=[('z', 146, 191)]), dict(ax='x', at=[-484, -506], al='v', st='lap', rng=[('z', 0, 146)]), dict(ax='x', at=[-473, -495, -518], al='v', st='rivet', rng=[('z', 0, 143)])], oil=[(-541, 6, 160, 24, 5, .9), (-536, 5, 170, 24, 5, .4)], wear=[(-520, 5, 150, 20, .3)],
                hatches=[dict(ax='xz', c=(-512, 141), s=(6.5, 4.5), hinge='t', latch=2, louv=6), dict(ax='xz', c=(-543, 176), s=(6, 5), hinge='l', latch=2)], bars=[dict(ax='z', c=(190.4,), s=(1.3,), col=(.60, .10, .07))])
    # the end beam and the fin are one skin that starts on the boom's last ring: sections from the keel or trailing edge up to the leading edge
    r0 = tail_pt(np.full(len(BOOMJ), -462.), np.array(BOOMJ, float)); s = (r0[:, 2] - r0[0, 2]) / (r0[-1, 2] - r0[0, 2]); ov = r0[:, 1] / r0[:, 1].max(); u = 1 - s; af = .2969 * np.sqrt(u) - .126 * u - .3516 * u ** 2 + .2843 * u ** 3 - .1036 * u ** 4; af = af / .1; ov[[0, -1]] = af[[0, -1]] = 0
    P = np.stack([np.column_stack([k[0] + (l[0] - k[0]) * s, w * lerp(ov, af, b), k[1] + (l[1] - k[1]) * s]) for k, l, w, b in FIN]); P[0] = r0; P[0, [0, -1], 1] = 0
    K.keep['fin'] = K.grid(P, 'skin', fp, out=('a', (-440, 0, 125), (-560, 0, 150)), mirror=True, sg=K.keep['boomsg'], crease=60, dens=.88); q = np.stack([(P[0] - [0, 0, 125]) * [1, .98, .98] + [4, 0, 125], P[0]]); K.grid(q, None, fp, T=np.zeros(q.shape[:2] + (2,)) + [0, .5], chart=K.items[-1]['chart'], out=('a', (-440, 0, 125), (-560, 0, 125)), mirror=True, minlod=1)      # from LOD1 on a lip under the boom's edge hides the joint
    sp = K.part(seed=41, lines=[dict(ax='a', at=[20, 34, 48, 61], al='x', st='lap'), dict(ax='x', at=[-452, -434], al='y', st='rivet', sp=2.8), dict(ax='x', at=[-453.5], al='y', st='gap', w=.16, sp=0)], wear=[(-428, 40, 126, 30, .3)]); A = airfoil(5, .5); P = np.zeros((len(A), 5, 3))
    for j, (y, le, te, w) in enumerate([(6, -424, -461, 5.6), (40, -425.4, -460.2, 4.6), (58, -426.6, -459.4, 4.0), (63.8, -429, -458.4, 2.8), (65.7, -434, -456, .5)]): P[:, j, 0] = le + (te - le) * A[:, 0]; P[:, j, 1] = y; P[:, j, 2] = 125.6 + A[:, 1] / np.abs(A[:, 1]).max() * w / 2
    K.keep['stab'] = K.grid(P, 'skin', sp, out=('a', (-440, 0, 125.6), (-440, 1, 125.6)), mirror=True, dens=.8)
    # tail gearbox: a bulge of the fin's skin, the cast drum with its bolted flange, the bare shaft (the tail rotor sits at y 16)
    g = K.part(seed=42, oil=[(-538, 8, 160, 14, 5, .9)]); h = np.array([-541.2, 0, 160.72]); t = np.linspace(0, 2 * np.pi, 17); Y = lambda r, y, k=1.0: np.stack([h[0] + 1.5 + r * k * np.cos(t), np.full(17, y), h[2] + r * np.sin(t)], 1)
    for s, d in ((1, (2.2, 5.6, 6.6)), (-1, (2.2, 5.2, 6.0))): P = np.stack([Y(12.5, s * d[0], 1.35), Y(9.6, s * d[1], 1.3), Y(7.2, s * d[2], 1.2), np.tile(h + [1.5, s * (d[2] + .1), 0], (17, 1))], 1); P[-1] = P[0]; K.grid(P, 'skin', fp, out=(0, s, 0), lod=2)
    ay = ('a', h, h + [0, 1, 0]); K.lathe([(6.4, 6.0), (6.4, 7.2), (5.5, 7.4), (5.2, 9.8), (2.7, 11.1), (2.7, 14.4), (0, 14.4)], 'gear', g, h, (0, 1, 0), sides=14, out=ay, lod=2, atlas='int')
    K.tube([h + [0, 8.6, 4.8], h + [0, 9.4, 7.0]], .9, 'steel', g, sides=6, lod=0, atlas='int')
    # bumper, doppler box, lamp, aerials
    K.tube([(-496, 0, 117), (-524, 0, 99), (-533, 0, 95.6)], [1.6, 1.3, 1.2], 'gear', g, sides=7, caps=False, lod=1, atlas='int'); K.tube([(-514, 0, 121), (-523.5, 0, 99.6)], .9, 'chrome', g, sides=6, lod=1, atlas='int'); K.lathe([(1.5, 0), (1.5, 6)], 'gear', g, (-516.5, 0, 114.6), (.42, 0, 1), sides=7, out=('a', (-516.5, 0, 114.6), (-516, 0, 115.8)), lod=0, atlas='int'); K.box((-538, -2.4, 93.6), (-526, 2.4, 95.2), 'steel', g, bev=.4, lod=1, atlas='int')
    pp = [np.array([(-496, 0, 117), (-533, 0, 95.2)], float), np.array([(-514, 0, 121), (-524, 0, 99.6)], float)]; V, F = [], []      # LOD2: the two struts as three-sided bars, one item, so that it stays
    for a, b in pp:
        n = np.cross(b - a, [0, 1., 0]); n /= np.linalg.norm(n); i = len(V); V += [e + 1.5 * (np.cos(t) * n + np.sin(t) * np.array([0, 1., 0])) for e in (a, b) for t in np.radians((0, 120, 240))]
        for j in range(3): l = (j + 1) % 3; f = np.array([(i + j, i + l, i + 3 + l), (i + j, i + 3 + l, i + 3 + j)]); q = np.array(V); F += (f if np.cross(q[f[0, 1]] - q[f[0, 0]], q[f[0, 2]] - q[f[0, 0]]) @ (q[f[0]].mean(0) - (a + b) / 2 - (b - a) * ((q[f[0]].mean(0) - (a + b) / 2) @ (b - a) / ((b - a) @ (b - a)))) > 0 else f[:, ::-1]).tolist()
    K.raw(V, F, np.full((len(V), 2), .5), None, g, None, chart=_first(K, 'gear'), minlod=2, lod=2, crease=80)
    d = K.part(seed=43, lines=[dict(ax='x', at=[-318, -286], al='y', st='rivet')], hatches=[dict(ax='xy', c=(-302, 0), s=(14, 6.5), latch=2, sp=2.4)]); K.box((-322, -9, 92.5), (-282, 9, 103), 'skinplain', d, bev=1.6, taper=lambda q: q + np.stack([0 * q[..., 0], 0 * q[..., 0], np.where(q[..., 2] < 98, (q[..., 0] + 322) * -.06 + 2, 0)], -1), lod=2, skip='+z')
    K.lathe([(1.5, 0), (1.5, 1.4), (.8, 2.6), (0, 3)], 'lampw', g, (-565.6 + 3, 0, 186), (-1, 0, 0), sides=8, out=('c', (-563, 0, 186)), lod=0, atlas='int')
    top = lambda x: float(curve(TAIL, np.array([float(x)]))[0][2])
    for x in (-268, -462): z = top(x); K.tube([(x, 0, z - .4), (x - 2, 0, z + 12.4)], [.75, .5], 'steel', g, sides=6, lod=1, atlas='int'); K.lathe([(2.0, -.3), (.9, 1.0)], 'steel', g, (x, 0, z), (0, 0, 1), sides=6, out=('a', (x, 0, z), (x, 0, z + 1)), lod=0, atlas='int'); K.lathe([(0, -1), (.6, 0), (0, 1)], 'lampw', g, (x - 2, 0, z + 12.4), (-1, 0, .02), sides=5, out=('c', (x - 2, 0, z + 12.4)), lod=0, atlas='int')
    a, b = (-270, 0, top(-268) + 12.4), (-464, 0, top(-462) + 12.4); K.tube([a, lerp(np.array(a), np.array(b), .5) + [0, 0, -1.6], b, (-535.4, 0, 180)], .16, 'wire', g, sides=4, caps=False, lod=0, atlas='int'); K.tube([(-532.6, 0, 178.8), (-535.8, 0, 180.2)], .5, 'lampw', g, sides=6, lod=0, atlas='int')


def wheel(K, c, r, w, part, sides, share, drum=True, lod=3, near=1):
    """a loaded tyre (flat where it stands) on a dished split rim; `near` = the side people see"""
    c = np.asarray(c, float); h = w / 2; ax = ('a', c, c + [0, 1, 0]); T = [(r * .60, -h * .78), (r * .77, -h), (r * .92, -h * .94), (r * .992, -h * .52), (r * .992, h * .52), (r * .92, h * .94), (r * .77, h), (r * .60, h * .78)]; m0 = K.mark()
    K.lathe(T, 'rubber', part, c, (0, 1, 0), sides=sides, out=ax, mirror=True, lod=lod, crease=60, atlas='int', dens=1.7, chart=share.get('t')); share.setdefault('t', K.items[-1]['chart'])
    def flat(q): k = sstep(3.4, .3, q[:, 2]) * (np.abs(q[:, 0] - c[0]) < r * .5); q[:, 1] = c[1] + (q[:, 1] - c[1]) * (1 + .10 * k); q[:, 2] = np.maximum(q[:, 2], .32); return q
    K.deform(flat, m0); K.keep.setdefault('wheels', []).append((c, r, w, 8 if drum else 6, share)); K.keep['gearpart'] = part
    face = [(.64, .775), (.565, .70), (.50, .38), (.31, .36), (.27, .68), (0, .72)]; back = [(.64, .775), (.54, .60), (.45, .74), (.43, 1.14), (0, 1.2)] if drum else [(.64, .775), (.5, .45), (0, .45)]
    for s, prof, mat, n, l in ((near, face, 'rim', sides - 6, 2), (-near, back, 'rimback', 8, 1)):
        q = np.array(prof) * [r, h]; K.lathe(q, mat, part, c, (0, s, 0), sides=n, out=(0, s, 0), wh=(1.26 * r, 1.26 * r), mirror=True, lod=l, atlas='int', crease=46, dens=1.5 if s == near else .7, chart=share.get(mat)); it = K.items[-1]; share.setdefault(mat, it['chart']); it['T'] = np.stack([(it['P'][..., 0] - c[0]) / (1.26 * r) + .5, (it['P'][..., 2] - c[2]) / (1.26 * r) + .5], -1)
        t = np.linspace(0, 2 * np.pi, 11); K.fan(np.stack([c[0] + r * .62 * np.cos(t), np.full(11, c[1] + s * h * .8), c[2] + r * .62 * np.sin(t)], 1), c + [0, s * h * .8, 0], None, part, (0, s, 0), chart=it['chart'], mirror=True, minlod=l + 1); K.items[-1]['T'] = K.items[-1]['T'] * .8 + .1


def _gear(K, lean=False):
    g = K.part(seed=50, wear=[(-49, 80, 22, 10, .5)]); A = dict(atlas='int', mirror=True); wheel(K, (-49, 91.8, 16.2), 17.0, 10.4, g, 24 if lean else 28, {}); ax = np.array([-49, 82.5, 16.2])
    K.tube([ax + [0, 4.2, 0], ax + [0, -4.6, 0]], 3.3, 'gear', g, sides=10, lod=2, **A); top = np.array([-41, 47.6, 105.0]); d = ax - top; q = lambda t, o=(0, 0, 0): top + d * t + np.array(o, float); dn = d / np.linalg.norm(d); n1 = np.cross(dn, [0, 1., 0]); n1 *= np.sign(n1[0]) / np.linalg.norm(n1); n2 = np.cross(dn, n1); n2 *= np.sign(n2[1])
    # shock strut: two chambers with collars, bright piston, charging valve, hose in clamps
    K.tube([q(.015), q(.30), q(.305), q(.335), q(.34), q(.605), q(.61), q(.655)], [2.8, 2.8, 3.3, 3.3, 2.8, 2.8, 3.5, 3.5], 'gear', g, sides=9, lod=3, crease=40, **A); K.tube([q(.65), q(.96)], 1.9, 'chrome', g, sides=10, lod=2, caps=False, **A)
    K.lathe([(4.6, 0), (4.4, .8), (3.3, 1.1), (0, 1.6)], 'gear', g, (-41, 46.2, 104), (0, 1, .05), sides=9, out=('c', (-41, 44, 104)), lod=1, **A); K.box((-46.4, 44.6, 99), (-35.6, 47.4, 107.4), 'gear', g, skip='-y', lod=1, **A)
    K.tube([q(.10, n1 * 3.0), q(.13, n1 * 3.7), q(.60, n1 * 3.7), q(.68, n1 * 4.6), q(.80, n1 * 4.4), q(.90, n1 * 2.6), ax + [2, -2.4, 3]], .42, 'wire', g, sides=4, caps=False, lod=0, **A)
    for t in (.2, .5): K.box((-.6, -.7, -.8), (1.1, .7, .8), 'steel', g, R=np.stack([n1, n2, dn], 1), t=q(t, n1 * 3.3), lod=0, **A)
    K.tube([q(.64, -n1 * 3.2), q(.63, -n1 * 5.0)], .55, 'steel', g, sides=6, lod=0, **A)
    K.keep['strut'] = _first(K, 'gear')
    # torque links: two forgings with pins
    a, b = q(.635, n1 * -3.0), q(.93, n1 * -1.8); m = (a + b) / 2 - n1 * 6.2; cc = {}
    for p0, p1 in ((a, m), (b, m)): K.strap([p0, lerp(p0, p1, .5), p1], [3.8, 2.5, 2.0], 1.2, 'gear', g, up=np.cross(p1 - p0, n2), lod=1, share=cc, **A)
    for p_, w in ((a, 2.6), (m, 1.6), (b, 2.4)): K.tube([p_ - n2 * w, p_ + n2 * w], .7, 'steel', g, sides=5, lod=0, **A)
    for x in (-16, -74):
        k = np.sign(x + 45); K.tube([(x, 33, 36.6), ax + [k * 2, -3, 0]], [2.0, 2.4], 'gear', g, sides=8, lod=3, caps=False, **A); K.box((x - 3.5, 29, 34), (x + 3.5, 36.5, 38), 'gear', g, skip='+z', lod=1, **A); K.tube([(x - 4.1, 33, 36.4), (x + 4.1, 33, 36.4)], 1.0, 'steel', g, sides=6, lod=0, **A)
    K.tube([(-17, 35, 35.6), ax + [3, -9, 6.5], ax + [2, -5, 2.5]], .35, 'wire', g, sides=4, caps=False, lod=0, **A)
    # twin nose wheels on a leg with a drag strut
    n = K.part(seed=51); A.pop('mirror'); wheel(K, (246, 6.9, 11.6), 12.0, 7.2, n, 18 if lean else 22, {}, drum=False)
    K.tube([(246, -4.0, 11.7), (246, 4.0, 11.7)], 1.9, 'gear', n, sides=10, lod=1, caps=False, **A); K.tube([(246, 0, 11.7), (243.4, 0, 24)], 2.2, 'chrome', n, sides=10, lod=2, caps=False, **A); K.tube([(243.9, 0, 21.4), (243.5, 0, 23.4), (243.4, 0, 23.6), (240.4, 0, 40)], [3.7, 3.7, 3.1, 3.1], 'gear', n, sides=12, lod=3, **A); K.lathe([(2.9, -2.4), (2.9, 2.4)], 'gear', n, (246, 0, 11.7), (0, 1, 0), sides=10, out=('a', (246, 0, 11.7), (246, 1, 11.7)), lod=1, **A)
    for p0, p1, w in (((248.3, 0, 13.6), (252.6, 0, 19.6), (2.6, 1.8)), ((252.6, 0, 19.6), (246.2, 0, 26.6), (1.8, 2.8))): K.strap([p0, p1], w, 1.0, 'gear', n, up=(1, 0, .2), lod=1, **A)
    K.tube([(252.9, -1.5, 19.8), (252.9, 1.5, 19.8)], .55, 'steel', n, sides=6, lod=0, **A); K.tube([(242, 0, 29), (222, 0, 37)], 1.6, 'gear', n, sides=8, lod=2, **A); K.box((232, -5, 34), (250, 5, 39), 'gear', n, bev=.8, lod=1, skip='+z', **A)
    for s in (1, -1): K.tube([(244.5, s * 2.6, 20), (243, s * 3.8, 28), (240.8, s * 3.7, 35)], .35, 'wire', n, sides=4, caps=False, lod=0, **A)


def _rod(K, pts, r, mat, part, **kw):
    """a tube that starts inside something else: no cap there"""
    it = K.tube(pts, r, mat, part, caps=False, **kw); K.fan(it['P'][:, -1], pts[-1], mat, part, np.subtract(pts[-1], pts[-2]), sg=it['sg'], **{k: v for k, v in kw.items() if k in ('lod', 'mirror', 'atlas')})


def _outside(K):
    """what sits on the skin: pitots, wipers, landing light, nav lamps, aerials, grab rails, tie-downs, cable duct under the belly"""
    p = K.part(seed=60); A = dict(atlas='int'); AM = dict(atlas='int', mirror=True)
    a = nose_z(47.0, 79.0); n_ = normals(nose_th, np.array(47.), np.array(7.2), .05, (230, 0, 84)); K.lathe([(1.7, -.2), (.95, .75), (0, .95)], 'steel', p, a, n_, sides=10, out=('c', a - [3, 3, 0]), lod=0, **AM); _rod(K, [a, a + n_ * 3.3, a + [5, 4.8, -.4], a + [8.6, 5, -.4], a + [8.8, 5, -.4], a + [21, 5, -.4]], [.7, .65, .55, .55, .36, .3], 'steel', p, sides=5, lod=1, **AM)
    # wipers: a spindle under each windscreen, one arm, one blade parked along the centre post on the glass
    m = lambda th, z, o: nose_z(np.array(float(th)), np.array(float(z)), o); s0 = m(79.5, 82.2, 0); nn = m(79.5, 82.2, 1) - s0; K.lathe([(1.35, -.2), (1.25, .45), (.75, .6), (.7, 1.25), (0, 1.35)], 'black', p, s0, nn, sides=12, out=('c', s0 - nn), lod=0, **AM)
    b = [m(t, z, -.7 + .55) for t, z in ((86.0, 88.5), (85.6, 96), (85.2, 103.5), (84.6, 111))]; K.strap(b, .30, .55, 'black', p, up=nn, lod=0, sides='tlrb', **AM); c = (b[1] + b[2]) / 2; K.strap([s0 + nn * .85, lerp(s0, c, .3) + nn * 1.35, c + nn * .7], [.95, .6, .34], .16, 'black', p, up=nn, lod=0, ends=False, sides='tlrb', **AM); _rod(K, [c + nn * .3, c + nn * .95], .32, 'steel', p, sides=5, lod=0, **AM)
    # landing light on a bracket under the nose
    o = np.array([258.5, 9, 32.6]); d = np.array([.62, 0, -.78]); K.lathe([(0, -3.2), (3.6, -2.5), (5.0, -.4), (5.2, 2.4), (4.7, 2.5)], 'gear', p, o, d, sides=18, out=('c', o), lod=1, **A); K.lathe([(4.7, 2.4), (0, 1.7)], 'lens', p, o, d, sides=18, out=d, wh=(9.4, 9.4), lod=1, **A); it = K.items[-1]; u = it['P'] - o; e = np.cross(d, [0, 1., 0]); it['T'] = np.stack([u @ np.array([0, 1., 0]) / 9.6 + .5, u @ e / 9.6 + .5], -1)
    for s in (1, -1): K.strap([o + [.3, s * 5.2, -.6], o + [-1.2, s * 5.5, 2.6], o + [-1.6, s * 4.6, 6.6]], [1.3, 1.6, 2.6], .45, 'gear', p, up=(0, s, 0), lod=0, ends=False, **A); _rod(K, [o + [.2, s * 5.0, -.2], o + [.2, s * 6.2, -.2]], .6, 'steel', p, sides=6, lod=0, **A)      # a yoke with trunnions: the lamp swings down clear of the skin
    # nav lamps on teardrop plates
    for s, mt in ((1, 'lampr'), (-1, 'lampg')):
        y = side_y(88.) * s; q = np.array([(176 + 3.4 * np.cos(t) - (1.6 if np.cos(t) < 0 else 0) * np.cos(t) ** 2, 1.7 * np.sin(t)) for t in np.linspace(0, 2 * np.pi, 13)]); K.fan(np.stack([q[:, 0], (side_y(88. + q[:, 1]) - .05) * s, 88 + q[:, 1]], 1), (175.6, y + .45 * s, 88), 'steel', p, (0, s, 0), lod=0, crease=70, **A)
        K.lathe([(1.35, .3), (1.3, 1.1), (.9, 2.0), (0, 2.4)], mt, p, (176.4, y, 88), (0, s, 0), sides=10, out=('c', (176.4, y, 88)), lod=1, crease=85, **A)
    _rod(K, [(180, 0, 134.6), (176, 0, 152)], [.6, .25], 'steel', p, sides=6, lod=1, **A); K.lathe([(2.2, 0), (2.1, .5), (.8, 1.5)], 'steel', p, (180, 0, 134.7), (0, 0, 1), sides=8, out=('a', (180, 0, 0), (180, 0, 1)), lod=0, **A)
    K.box((-252, -.4, 133), (-236, .4, 147), 'skinplain', p, taper=lambda v: v + np.stack([(v[..., 2] - 133) * -.6 * (v[..., 0] > -245), 0 * v[..., 0], 0 * v[..., 0]], -1), lod=2)
    for x in (-70, -13, 62): z = roof_z(35.); K.tube([(x - 9, 34.2, z - 2.6), (x - 8.2, 36, z + 1.6), (x + 8.2, 36, z + 1.6), (x + 9, 34.2, z - 2.6)], .45, 'steel', p, sides=3, lod=0, caps=False, **AM)
    for x in (-96, 170): K.tube([(x - 1.6, 26, 35.4), (x - 1.6, 26.6, 32.6), (x + 1.6, 26.6, 32.6), (x + 1.6, 26, 35.4)], .45, 'steel', p, sides=3, lod=0, caps=False, **AM)
    K.box((20, -6, 30), (52, 6, 34.9), 'skinplain', p, lod=2, skip='+z', taper=lambda v: np.stack([36 + (v[..., 0] - 36) * np.where(v[..., 2] < 32, .86, 1), v[..., 1] * np.where(v[..., 2] < 32, .7, 1), v[..., 2]], -1)); K.box((-112, 8, 32.6), (-14, 10.4, 35), 'skinplain', p, bev=.5, lod=0, skip='+z'); K.lathe([(3, 0), (2.8, 1), (0, 1.6)], 'gear', p, (84, -12, 34.8), (0, 0, -1), sides=12, out=('c', (84, -12, 36)), lod=0, **A)
    _rod(K, [(96, 10, 35), (92, 10, 23)], [.45, .3], 'steel', p, sides=5, lod=0, **A)


# ---------------------------------------------------------------- inside
def _hoop(K, x, part, w=2.6, th=1.8, f=cabin_pt, off=2.5, share=None, t=(3, 5.15, 7.2, 10, 11.8, 13.1, 14.1, 15, 15.9, 16.9, 18), ctr=84., sides='tlr', **kw):
    """a pressed frame round the lining from the floor over the roof"""
    t = np.array(t, float)
    if t[0] == 3: e = np.linspace(2.6, 5, 200); Y = np.full(200, float(x)); t[0] = np.interp(FLOOR - .2, (f(Y, e) - normals(f, Y, e, c=(x, 0, ctr)) * (off + th))[:, 2], e)      # its face ends just under the deck
    X = np.full(len(t), float(x)); q = f(X, t); n = -normals(f, X, t.clip(.1, NJ - 1.1), c=(x, 0, ctr)); n[:, 0] = 0; n /= np.linalg.norm(n, axis=1, keepdims=True); q[-1, 1] = 0; n[-1] = (0, 0, -1)
    if t[0] == 0: q[0, 1] = 0; n[0] = (0, 0, 1)
    K.strap(q + n * off, w, th, 'hoop', part, up=n, sides=sides, ends=False, mirror=True, atlas='int', share=share, **kw)


def _cabin(K, gun=False):
    """hold: riveted lining on hoops, deck, folding canvas seats, heating duct, rails, lamps, looms, bulkhead with its fittings"""
    A = dict(atlas='int'); AM = dict(atlas='int', mirror=True); w = side_y(FLOOR) - 2.3
    fp = K.part(seed=70, lines=[dict(ax='x', at=[-81, -39, 3, 45, 87, 129, 171], al='y', st='lap', w=.10, sp=4.2, off=(1.0,)), dict(ax='y', at=[-31, -10.5, 10.5, 31], al='x', st='lap', w=.10, sp=4.2, off=(1.0,))]); K.grid(np.array([[[x, y, FLOOR] for y in (-w, w)] for x in (-125, 191.2)]), 'deck', fp, out=(0, 0, 1), lod=1, dens=.9, **A)
    K.strap([(-125.4, -w + .6, FLOOR - .3), (-125.4, w - .6, FLOOR - .3)], 2.2, .75, 'liningtrim', fp, sides='tlr', ends=False, lod=1, **A)
    hp = K.part(seed=71); sh = {}
    for x in sorted(HOOPS, key=lambda x: -abs(x - 1)): _hoop(K, x, hp, share=sh, lod=1)      # they share their charts: the last one, in the middle of the hold, gives the light
    _hoop(K, -122.4, hp, 4.6, 2.2, off=2.3, share={}, lod=1, t=(3, 5.2, 7.6, 10.6, 12.6, 14, 15.2, 16.5, 18), sides='tr'); sh = {}
    for x in () if gun else (-203, -181): _hoop(K, x, hp, 1.8, 1.3, f=tail_pt, off=2.6, share=sh, lod=0, t=(0, 1.4, 2.6, 3.6, 5, 6.6, 8.2, 10, 11.6, 13.2, 14.8, 16.4, 18), ctr=95., sides='tr')
    if not gun: x = np.array([-127., -150, -170, -190, -206, -227]); z = tail_pt(x, np.zeros(6))[:, 2] + 2.8; K.strap(np.stack([x, 0 * x, z], 1), 1.5, .5, 'black', hp, sides='tlr', ends=False, lod=0, **A); K.box((-153, -2.6, z[1] + .3), (-146, 2.6, z[1] + 1.8), 'steel', hp, bev=.3, skip='-z', lod=0, **A)      # rubber seal and latch where the two doors meet
    # heating duct with clamp bands and outlets, hand rails on brackets, dome lamps, looms
    dp = K.part(seed=74, lines=[dict(ax='x', at=[x + o for x in HOOPS + (-104, -62, -20, 22, 64, 106, 128, 149) for o in (-.8, .8)], al='v', st='gap', w=.12, sp=0, cell=False)], hatches=[dict(ax='xa', c=(x, 2.7), s=(4, 1.1), r=.9, sp=0, louv=2) for x in (-94, -52, -10, 32, 74, 117, 160)])
    K.lathe([(4.4, -121.5), (4.4, 189)], 'ductcloth', dp, (0, 0, 127.6), (1, 0, 0), sides=12, dens=.8, out=('a', (0, 0, 127.6), (1, 0, 127.6)), lod=1, **A)
    for x in (-62, 22, 106): c = np.array([x, 9.5 if x != 22 else -9.5, 0]); c[2] = roof_z(9.5) - 2.4; K.lathe([(3.5, 0), (3.0, 1.2)], 'steel', hp, c, (0, 0, -1), sides=9, out=('c', c), lod=0, **A); K.lathe([(3.0, 1.1), (2.2, 2.0), (0, 2.3)], 'lampglass', hp, c, (0, 0, -1), sides=9, out=('c', c), lod=0, **A)
    K.tube([(-83, 17, 121.6), (170, 17, 121.6)], .5, 'steel', hp, sides=5, lod=0, caps=False, **AM)
    for x in HOOPS: K.tube([(x, 17, 121.2), (x, 18.2, 128.6)], .36, 'steel', hp, sides=3, lod=0, caps=False, **AM)
    for z in (112.6, 114.4): K.tube([(-118, side_y(z) - 3.1, z), (90 if z < 113 else 186, side_y(z) - 3.1, z)], .30, 'loom', hp, sides=4, lod=0, caps=False, mirror=False, **A); K.tube([(-118, -side_y(z) + 3.1, z), (186, -side_y(z) + 3.1, z)], .30, 'loom', hp, sides=4, lod=0, caps=False, **A)
    # troop seats: canvas on tubes, two to a 40-unit bench, laced backs, lap belts
    sp = K.part(seed=72); zs = FLOOR + 17.4; ms = []
    y_, z_ = np.array([41.6, 34.5, 25.6, 24.4, 25.3]), np.array([.2, -.9, .45, -.4, -1.3])
    for v in range(3):                                     # three benches with their own wear and belts, used in the order A B C A
        m0 = K.mark()
        for k in range(2):
            x = np.array([.4, 10, 19.6]) + 20 * k; s = np.array([.25, 1.15, .25]); P = np.stack([np.stack([np.full(5, a), y_, zs + np.where(np.arange(5) < 3, z_ * b, z_)], 1) for a, b in zip(x, s)]); K.grid(P, 'canvas', sp, out=(0, -.4, 1), lod=1, crease=70, **A)
            zb = zs + np.array([7.5, 26.5]); P = np.stack([np.stack([np.full(2, a), np.full(2, 41.5 + .5 * b), zb], 1) for a, b in zip(x, (0, 1, 0))]); K.grid(P, 'backcloth', sp, out=(0, -1, 0), lod=1, crease=70, **A)
            b0 = x[0] + 4 + 2 * ((v + k) % 2); L1 = [(b0, 41.4, zs + .5), (b0 + 1.3, 34, zs - .35), (b0 + 3.2, 25.2, zs + .8), (b0 + 3.2, 23.9, zs - 5.5)]; L2 = [(b0 + 9.4, 41.4, zs + .5), (b0 + 7.2, 34, zs - .3), (b0 + 4.4, 30, zs + .05)]
            for j, q in enumerate(((L1, L2) if (v + k) % 3 else (L1[:2] + [(b0 + 4.2, 27, zs + .7)], L2))[:1 if gun else 2]): K.strap(q, 1.5, .12, 'strapw', sp, up=(0, -.3, 1), sides='t', ends=False, lod=0, **A); e = np.array(q[-1]); K.grid(np.array([[e + [a_, b_, .22] for b_ in (-.6, .6)] for a_ in (-.95, .95)]) if q is not L1 else np.array([[e + [a_, -.18, b_] for b_ in (-.7, .7)] for a_ in (-.95, .95)]), 'buckle', sp, out=(0, 0, 1) if q is not L1 else (0, -1, 0), lod=0, **A)
        K.grid(np.array([[[x, y, zs - 1.5] for y in (25.2, 41.8)] for x in (.4, 39.6)]), 'canvas', sp, out=(0, 0, -1), lod=0, **A)
        K.tube([(0, 25.2, zs - .9), (40, 25.2, zs - .9)], .62, 'seattube', sp, sides=4, lod=1, caps=False, **A); K.tube([(0, 41.95, zs + 26.7), (40, 41.95, zs + 26.7)], .7, 'seattube', sp, sides=3, lod=0, caps=False, **A)
        K.tube([(1.2, 25.4, zs - .6), (1.2, 26.4, FLOOR)], .62, 'seattube', sp, sides=4, lod=1, caps=False, **A); K.tube([(1.2, 26.2, FLOOR + 1.4), (1.2, 41.5, zs - .8)], .5, 'seattube', sp, sides=3, lod=0, caps=False, **A)
        ms.append(K.items[m0:]); del K.items[m0:]
    if gun:                                                # the gunship flies without the rear benches: rocket crates are lashed there
        for x, y, z in ((-98, 28, 0), (-98, -28, 0)): K.box((x - 15, y - 9, FLOOR + z), (x + 15, y + 9, FLOOR + z + 12.4), 'crate', sp, skip='-z', lod=1, **A)
    for s, a, b in ((1, -72 if gun else -112, 88), (-1, -72 if gun else -112, 88 if gun else 168)):
        for i in range(int((b - a) / 40)): m0 = K.mark(); K.items += [dict(t) for t in ms[(i + (s < 0) * 2) % 3]]; K.inst(m0, [(None if s > 0 else np.diag([1., -1, 1]), (a + 40 * i, 0, 0))])
    # fittings on the bulkhead: extinguisher in two straps, first-aid tin, junction box with conduit
    ep = K.part(seed=75); K.lathe([(2.8, 0), (3.1, .5), (3.1, 13.6), (2.2, 15.8), (1.1, 17.8)], 'redpaint', ep, (185.7, 33, 57), (0, 0, 1), sides=9, out=('a', (185.7, 33, 0), (185.7, 33, 1)), lod=0, crease=40, **A); K.box((184.2, 32.3, 74.6), (187.2, 33.7, 76), 'steel', ep, lod=0, **A); K.strap([(187, 33, 76.4), (184, 31, 77.4), (181.6, 29.4, 76.8)], .8, .22, 'steel', ep, lod=0, sides='tb', **A); K.tube([(184.4, 33.6, 75.2), (182.4, 35.8, 73), (182.6, 36.4, 66)], .45, 'black', ep, sides=5, lod=0, caps=False, **A); K.tube([(182.6, 36.4, 67), (182.8, 36.5, 61.4)], [.5, 1.15], 'black', ep, sides=7, lod=0, **A)
    for z in (60.4, 68.6): t = np.radians(np.linspace(-100, 100, 6)); K.strap(np.stack([185.7 - 3.12 * np.cos(t), 33 + 3.12 * np.sin(t), np.full(6, z)], 1), 1.1, .18, 'steel', ep, up=np.stack([-np.cos(t), np.sin(t), 0 * t], 1), sides='t', ends=False, lod=0, **A); K.box((185.8, 29.4, z - .8), (189, 36.6, z + .8), 'steel', ep, skip='+x', lod=0, **A)
    K.box((184.6, -38.5, 59), (189, -28.5, 68), 'aidbox', ep, bev=.4, skip='+x', lod=0, **A); K.box((186.4, 19, 96), (189, 31, 108), 'odbox', ep, bev=.35, skip='+x', lod=0, **A); K.tube([(187.8, 22, 108), (187.8, 22, 117), (187.8, 24, 124)], .5, 'steel', ep, sides=5, lod=0, caps=False, **A); K.tube([(187.8, 27, 108), (187.8, 27, 121)], .5, 'steel', ep, sides=5, lod=0, caps=False, **A)
    # bulkhead with the way to the cockpit, framed
    bp = K.part(seed=73, lines=[dict(ax='z', at=[62, 88, 112], al='y', st='lap', sp=2.8), dict(ax='a', at=[30], al='z', st='rivet', sp=2.8)], wear=[(190, 14, 80, 12, .5), (190, 14, 60, 12, .4)]); t = np.r_[4, 5, 6.5, 8.5, 10, 11, 12, 13, 14, 15, 16, 16.4]; q = cabin_pt(np.full(12, BULK), t)[:, 1:]; q[:, 0] -= .8; q = np.vstack([q, [(13, side_top(13) + .6)]]); pp = np.vstack([[(13, FLOOR)], q]); pp = pp if geo.poly_area(pp) > 0 else pp[::-1]; F = np.array(geo.ear_clip(pp)); lo = pp.min(0); e = np.ptp(pp, 0)
    for x, o, m, at in ((BULK - 1, -1, 'lining', 'int'), (BULK + 1, 1, 'cockpit', 'ckp')):
        K.raw(np.column_stack([np.full(len(pp), x), pp]), F, (pp - lo) / e, m, bp, tuple(e), out=(o, 0, 0), mirror=True, atlas=at, lod=2); K.grid(np.array([[[x, y, z] for z in (112, 121, side_top(13) + .5)] for y in (-13, 0, 13)]), m, bp, out=(o, 0, 0), atlas=at, lod=2)
    K.strap([(BULK, 13, FLOOR), (BULK, 13, 112)], 3.8, 1.3, 'liningtrim', bp, up=(0, 1, 0), sides='blr', ends=False, lod=1, **AM); K.strap([(BULK, 14.3, 112), (BULK, -14.3, 112)], 3.8, 1.3, 'liningtrim', bp, up=(0, 0, 1), sides='blr', ends=False, lod=1, **A)


def _gun(K, x=128.0, lean=False):
    """PK on a pintle in the left door, muzzle where the script fires from (128, 62, 80); the gunner's eye is 15-30 units behind it"""
    p = K.part(seed=80); w = K.part(seed=81); y = lambda a, u=0, z=0: (x + u, a, 80 + z); A = dict(atlas='ckp'); ay = ('a', (x, 0, 80), (x, 1, 80)); g = 'gunsteel'
    # barrel with flutes, sleeve and band, flash hider with a dark mouth, gas tube and regulator, sights
    K.tube([y(38), y(40.4), y(40.41), y(57.6)], [.95, .95, .66, .52], 'flute', p, sides=10, lod=1, caps=False, **A); K.lathe([(.55, 57.4), (.72, 57.9), (.72, 58.5), (.62, 58.7), (.98, 61.6), (.98, 62), (.62, 62)], 'flash', p, (x, 0, 80), (0, 1, 0), sides=10, out=ay, lod=1, crease=52, **A); K.lathe([(.62, 62), (.5, 59.6), (0, 59.6)], 'soot', p, (x, 0, 80), (0, 1, 0), sides=8, out=(0, 1, 0), lod=0)
    K.tube([y(37.8, 0, -1.6), y(50.6, 0, -1.45), y(50.61, 0, -1.45), y(53, 0, -1.45)], [.5, .5, .62, .62], g, p, sides=7, lod=0, **A); K.box((x - .55, 50.8, 78.2), (x + .55, 52.4, 80.7), g, p, lod=0, **A); K.box((x - .28, 55.2, 80.3), (x + .28, 56.6, 82.0), g, p, lod=0, skip='-z', **A)
    for s in (-1, 1): K.box((x + s * .42 - .1, 55.5, 82), (x + s * .42 + .1, 56.3, 83.4), g, p, lod=0, skip='-z', **A); K.tube([y(54.4, s * .7, -1.6), y(47, s * .95, -2.5), y(38.4, s * .9, -2.5)], .26, g, p, sides=5, lod=0, **A)
    K.tube([y(55.9, 0, 1.9), y(55.9, 0, 3.1)], .1, g, p, sides=4, lod=0, caps=False, **A); K.tube([y(54.4, -.9, -1.6), y(54.4, .9, -1.6)], .34, g, p, sides=5, lod=0, **A)
    # receiver, feed cover on its hinge, tray, latch, charging handle, leaf sight
    K.box((x - 1.35, 23.4, 77.5), (x + 1.35, 38.2, 80.7), 'receiver', p, bev=.16, lod=1, **A); K.box((x - 1.5, 27.2, 80.7), (x + 1.5, 36.6, 82.1), 'receiver', p, bev=.30, lod=1, skip='-z', taper=lambda q: q - np.stack([0 * q[..., 0], 0 * q[..., 0], np.where(q[..., 2] > 81.5, (36.6 - q[..., 1]) * .055, 0)], -1), **A); K.tube([y(37, -1.55, 1.35), y(37, 1.55, 1.35)], .42, g, p, sides=7, lod=0, **A); K.box((x - .6, 26.3, 80.7), (x + .6, 27.6, 81.7), g, p, bev=.15, lod=0, skip='-z', **A)
    K.box((x + 1.3, 30.5, 80.0), (x + 2.6, 35.4, 80.9), g, p, lod=0, skip='-x', **A); K.box((x - 1.75, 31, 78.2), (x - 1.35, 35, 80.2), 'black', p, lod=0, skip='+x', **A); K.tube([y(29.2, -1.3, -.9), y(29.2, -2.9, -.9)], .32, g, p, sides=6, lod=0, **A)
    K.box((x - .5, 32.6, 82.0), (x + .5, 35.8, 82.5), g, p, lod=0, skip='-z', **A); K.box((x - .6, 32.2, 82.4), (x - .14, 32.7, 83.1), g, p, lod=0, **A); K.box((x + .14, 32.2, 82.4), (x + .6, 32.7, 83.1), g, p, lod=0, **A)
    # carrying handle clamped to the barrel sleeve
    K.tube([y(39.3, -.5, .7), y(39.3, -1.3, 2.4), y(39.8, -1.5, 3.7), y(41.2, -1.5, 4.2)], .3, g, p, sides=5, lod=0, caps=False, **A); K.tube([y(41, -1.5, 4.2), y(43.6, -1.5, 4.35), y(46.2, -1.5, 4.2)], [.5, .66, .5], 'woodp', w, sides=7, lod=0, **A)
    # skeleton stock of laminate, grip, guard
    P = [(15.6, 80.1), (15.4, 73.6), (17.0, 73.2), (20.2, 75.1), (23.4, 76.9), (23.4, 80.5), (19, 80.6)]; H = [(17.2, 78.7), (17.2, 75.6), (20.8, 77.3), (21.6, 78.9)]; V = np.array(P + H, float); F = [(0, 1, 7 + 1), (0, 8, 7), (1, 2, 8), (2, 3, 8), (3, 9, 8), (3, 4, 9), (4, 10, 9), (4, 5, 10), (5, 6, 10), (6, 7, 10), (6, 0, 7)]; lo = V.min(0); e = np.ptp(V, 0)
    for s in (-1, 1): K.raw(np.column_stack([np.full(11, x + s * .85), V]), F, (V - lo) / e, 'woodp', w, tuple(e), out=(s, 0, 0), lod=1, **A)
    for q, sg in ((P, 1), (H, -1)): q = np.array(q + q[:1]); K.grid(np.stack([np.column_stack([np.full(len(q), x + s * .85), q]) for s in (-1, 1)], 1), 'woodp', w, out=None, flip=sg < 0, lod=1, crease=40, **A)
    K.box((x - .92, 15.1, 73.5), (x + .92, 15.65, 80.2), g, p, lod=0, skip='+y', **A); K.box((-.65, -1.1, -4.8), (.65, 1.0, 0), 'black', w, bev=.35, lod=0, R=geo.rot('x', -14), t=(x, 25.6, 77.7), **A); K.strap([y(26.8, 0, -2.6), y(27.0, 0, -4.4), y(29.4, 0, -4.4), y(30.0, 0, -2.5)], .6, .16, g, p, up=(0, .2, 1), sides='tb', ends=False, lod=0, **A); K.strap([y(28.2, 0, -2.5), y(27.9, 0, -3.8)], .4, .2, g, p, up=(0, 1, 0), ends=False, lod=0, sides='tb', **A)
    # ammunition box with an open lid and the belt running up into the tray
    K.box((x + 2.4, 27.6, 70.4), (x + 7.0, 36.8, 78.4), 'ammobox', w, bev=.35, lod=1, **A); K.grid(np.array([[[a, b, 78.52] for b in (28.6, 35.8)] for a in (x + 3.3, x + 6.5)]), 'soot', w, out=(0, 0, 1), lod=0, **A);      # its open mouth
    K.strap([(x + 7.0, 32.2, 78.5), (x + 9.6, 32.2, 80.0)], 8.8, .25, 'ammobox', w, up=(-.5, 0, 1), lod=0, sides='tblr', **A)
    from scipy.interpolate import CubicSpline
    q = np.array([(5.7, 77.6), (5.5, 79.2), (4.7, 80.7), (3.4, 81.35), (1.6, 81.0)]); a = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]; f = CubicSpline(a, q); e = np.linspace(0, a[-1], 8 if lean else 9); m0 = K.mark(); K.tube([(0, -1.64, 0), (0, -1.6, 0), (0, .3, 0), (0, 1.35, 0)], [.05, .28, .28, .07], 'brass', w, sides=5, lod=0, caps=False, crease=45, **A); K.inst(m0, [(None, (x + u, 32.8, v)) for u, v in f(e)])
    for y_ in (31.75, 32.7): K.strap([(x + u, y_, v) for u, v in f(np.linspace(0, a[-1], 8))], .42, .33, 'black', w, up=[(-d[1], 0, d[0]) if d[0] > 0 else (d[1], 0, -d[0]) for d in f(np.linspace(0, a[-1], 8), 1)], sides='tb', ends=False, lod=0, **A)      # links
    # pintle in a yoke with its pin, swing arm under the box, post clamped to the door frame, brass bag
    K.lathe([(1.6, 74.9), (1.6, 74.2), (1.15, 73.9), (1.15, 69.7), (2.0, 69.3), (2.0, 65.8), (1.5, 65.4)], 'gear', p, (x, 33, 0), (0, 0, 1), sides=12, out=('a', (x, 33, 0), (x, 33, 1)), lod=1, crease=52, **A)
    q = np.array([(-1.42, 78.0), (-1.42, 75.9), (-.85, 75.2), (.85, 75.2), (1.42, 75.9), (1.42, 78.0)]); u = np.array([(-1, 0), (-1, -.4), (-.5, -1), (.5, -1), (1, -.4), (1, 0)]); K.strap(np.column_stack([x + q[:, 0], np.full(6, 33.), q[:, 1]]), 2.6, .5, 'gear', p, up=np.column_stack([u[:, 0], 0 * u[:, 0], u[:, 1]]), lod=0, **A); K.tube([(x - 2.6, 33, 76.6), (x + 2.4, 33, 76.6)], .34, 'steel', p, sides=6, lod=0, **A)
    K.tube([(x, 33, 67.6), (x + 13, 37.6, 67.6), (154, 41.2, 67.6)], 1.25, 'gear', p, sides=8, lod=1, **A); K.tube([(x + 6, 35.2, 67.2), (153.4, 41.2, 49)], .85, 'gear', p, sides=6, lod=1, **A); K.box((151.9, 39.6, FLOOR), (155.4, 43.0, 76), 'gear', p, bev=.35, lod=1, skip='-z', **A); K.box((150.4, 38.4, FLOOR + .02), (156.6, 43.6, FLOOR + .7), 'gear', p, skip='-z', lod=0, **A)
    for z in (51, 72.6): K.box((151.4, 39.2, z - 1.3), (156.2, 44.2, z + 1.3), 'gear', p, lod=0, **A); K.tube([(150.6, 40.4, z), (151.5, 40.4, z)], .55, 'steel', p, sides=6, lod=0, **A)
    K.box((112, 22, FLOOR), (124, 31, FLOOR + 9), 'ammobox', w, bev=.45, lod=1, skip='-z', atlas='int')


# ---------------------------------------------------------------- cockpit
class Face:
    """an instrument or switch panel drawn in units (x right, y down, origin top left): colour, height and gloss, sampled by the shader
    'panel'. Digits and plain bars only, no maker's or unit's text. `at` collects what gets real geometry: levers, bezels, knobs, caps"""
    P = 34

    def __init__(self, w, h, bg=(.150, .158, .150)):
        from PIL import Image, ImageDraw
        self.w, self.h, s = w, h, self.P; z = (int(w * s), int(h * s)); g = lambda c: tuple(int(255 * v) for v in c); self.im = [Image.new('RGB', z, g(bg)), Image.new('L', z, 100), Image.new('L', z, 150)]; self.d = [ImageDraw.Draw(i) for i in self.im]; self.at = dict(lever=[], bezel=[], knob=[], cap=[], guard=[])

    def _do(self, fn, xy, col=None, h=None, r=None, w=None):
        for d, v in zip(self.d, (col, h, r)):
            if v is None: continue
            v = tuple(int(255 * min(max(q, 0), 1)) for q in v) if isinstance(v, tuple) else int(v); getattr(d, fn)([tuple(q * self.P for q in p) for p in xy], **({'fill': v} if w is None else {'fill': v, 'width': max(1, int(round(w * self.P)))}))

    def disc(self, x, y, r, col=None, h=None, rough=None): self._do('ellipse', [(x - r, y - r), (x + r, y + r)], col, h, rough)
    def rect(self, x0, y0, x1, y1, col=None, h=None, rough=None): self._do('rectangle', [(x0, y0), (x1, y1)], col, h, rough)
    def poly(self, P, col=None, h=None, rough=None): self._do('polygon', P, col, h, rough)
    def line(self, p, q, w, col=None, h=None): self._do('line', [p, q], col, h, None, w)
    def pol(self, x, y, r, a): a = np.radians(a); return x + r * np.sin(a), y - r * np.cos(a)      # clock angle: 0 up, clockwise

    def text(self, x, y, t, size, col=(.80, .80, .74)): f = MG.font(MG.SANS, max(6, int(size * self.P))); self.d[0].text((x * self.P, y * self.P), t, fill=tuple(int(255 * v) for v in col), font=f, anchor='mm')

    def screw(self, x, y, r=.17): self.disc(x, y, r * 1.35, (.05, .05, .05)); self.disc(x, y, r, (.42, .42, .40), 112); self.line((x - r * .7, y - r * .4), (x + r * .7, y + r * .4), .05, (.10, .10, .10), 96)

    def box(self, x0, y0, x1, y1, col=None, screws=True):
        """a screwed unit: seam, face, corner screws"""
        self.rect(x0, y0, x1, y1, (.045, .045, .045), 84); self.rect(x0 + .09, y0 + .09, x1 - .09, y1 - .09, col or (.17, .178, .168), 104)
        if screws: [self.screw(x, y) for x in (x0 + .42, x1 - .42) for y in (y0 + .42, y1 - .42)]

    def cap_line(self, x, y, w=1.0): self.rect(x - w / 2, y - .055, x + w / 2, y + .055, (.62, .62, .57))

    def scale(self, x, y, r, a0, a1, n, m, arcs=(), nums=(), sz=.30):
        """scale of n long and m short divisions between two clock angles, coloured arcs [(from, to, colour)], numbers"""
        for f0, f1, c in arcs:
            b = np.linspace(lerp(a0, a1, f0), lerp(a0, a1, f1), 14)
            for p, q in zip(b[:-1], b[1:]): self.line(self.pol(x, y, r * .93, p), self.pol(x, y, r * .93, q + 1), .09 * r ** .5, c)
        for i in range(n * m + 1): a = lerp(a0, a1, i / (n * m)); mj = i % m == 0; self.line(self.pol(x, y, r * .97, a), self.pol(x, y, r * (.76 if mj else .87), a), (.085 if mj else .045) * r ** .5, (.82, .82, .76))
        for i, t in enumerate(nums): self.text(*self.pol(x, y, r * .58, lerp(a0, a1, i / max(len(nums) - 1, 1))), t, sz * r ** .5)

    def hand(self, x, y, r, a, w=.10, col=(.86, .85, .76), tail=.18, hub=.13):
        t = self.pol(x, y, r, a); b = self.pol(x, y, -r * tail, a); n = np.array([np.cos(np.radians(a)), np.sin(np.radians(a))]) * w * .75; self.poly([(b[0] - n[0], b[1] - n[1]), (b[0] + n[0], b[1] + n[1]), (t[0] + n[0] * .35, t[1] + n[1] * .35), (t[0] - n[0] * .35, t[1] - n[1] * .35)], col, 86); self.disc(x, y, hub * r ** .5, (.12, .12, .12), 90)

    def dial(self, kind, x, y, r, ring=True):
        G, Y, R_ = (.16, .50, .20), (.78, .62, .12), (.72, .12, .08)
        if ring: self.at['bezel'].append((x, y, r)); [self.screw(x + s * r * .98, y + t * r * .98, .16) for s in (-1, 1) for t in (-1, 1)]
        self.disc(x, y, r * 1.10, (.075, .077, .075), 118); self.disc(x, y, r * .97, (.022, .023, .024), 76, 34)
        if kind == 'ai':                                          # attitude indicator: two-tone ball, fixed aircraft, roll scale
            n = 40; t = np.radians(np.linspace(0, 180, n)); q = r * .78; self.poly([(x + q * np.cos(b), y - q * np.sin(b)) for b in t], (.36, .50, .58), 84, 40); self.poly([(x + q * np.cos(b), y + q * np.sin(b)) for b in t], (.30, .215, .13), 84, 40); self.line((x - q, y), (x + q, y), .07, (.88, .88, .82))
            for i in (-2, -1, 1, 2): k = .30 if i % 2 else .52; self.line((x - k * r * .7, y + i * r * .20), (x + k * r * .7, y + i * r * .20), .05, (.86, .86, .80))
            self.line((x - r * .56, y), (x - r * .20, y), .15, (.86, .52, .10), 96); self.line((x + r * .20, y), (x + r * .56, y), .15, (.86, .52, .10), 96); self.line((x - r * .20, y), (x, y + r * .16), .12, (.86, .52, .10), 96); self.line((x, y + r * .16), (x + r * .20, y), .12, (.86, .52, .10), 96); [self.line(self.pol(x, y, r * .95, a), self.pol(x, y, r * .82, a), .06, (.84, .84, .78)) for a in (-60, -45, -30, -20, -10, 0, 10, 20, 30, 45, 60)]; self.poly([self.pol(x, y, r * .80, 0), self.pol(x, y, r * .66, -6), self.pol(x, y, r * .66, 6)], (.86, .85, .76))
        elif kind == 'hsi':                                       # compass card with a radio bearing needle
            self.disc(x, y, r * .80, (.05, .052, .055), 82, 40); [self.line(self.pol(x, y, r * .78, a + 17), self.pol(x, y, r * (.62 if a % 30 == 0 else .69), a + 17), .07 if a % 30 == 0 else .04, (.84, .84, .78)) for a in range(0, 360, 10)]; [self.text(*self.pol(x, y, r * .49, a + 17), str(a // 10 or 36), .30 * r ** .5) for a in range(0, 360, 30)]; self.hand(x, y, r * .60, 52, .13, Y); self.poly([self.pol(x, y, r * .96, 0), self.pol(x, y, r * .82, -5), self.pol(x, y, r * .82, 5)], (.86, .52, .10))
        elif kind == 'asi': self.scale(x, y, r, 20, 330, 7, 5, [(.05, .55, G), (.86, .89, R_)], ('0', '5', '10', '15', '20', '25', '30', '35')); self.hand(x, y, r * .74, 24)
        elif kind == 'alt': self.scale(x, y, r, 0, 360, 10, 5, (), tuple('0123456789') + ('',)); self.rect(x - r * .30, y + r * .16, x + r * .30, y + r * .38, (.10, .10, .10), 70); self.text(x, y + r * .27, '760', .26 * r ** .5); self.hand(x, y, r * .74, 38); self.hand(x, y, r * .46, 5, .16)
        elif kind == 'vsi': self.scale(x, y, r, 270 - 165, 270 + 165, 6, 5, (), ('30', '20', '10', '0', '10', '20', '30')); self.hand(x, y, r * .74, 270)
        elif kind == 'rpm': self.scale(x, y, r, -150, 150, 11, 5, [(.78, .92, G), (.93, .96, Y), (.965, .99, R_)], ('0', '2', '4', '6', '8', '10')); self.hand(x, y, r * .74, -148); self.hand(x, y, r * .60, -146, .10, Y)
        elif kind == 'turn': self.scale(x, y, r, -40, 40, 2, 3); self.hand(x, y, r * .72, 0); self.rect(x - r * .55, y + r * .36, x + r * .55, y + r * .64, (.55, .56, .50), 88); self.disc(x + r * .04, y + r * .50, r * .13, (.03, .03, .03), 104); [self.line((x + s * r * .19, y + r * .36), (x + s * r * .19, y + r * .64), .05, (.05, .05, .05)) for s in (-1, 1)]
        elif kind == 'clk': self.scale(x, y, r, 0, 360, 12, 5, (), ('12', '1', '2', '3', '4', '5', '6', '7', '8', '9', '10', '11', ''), .26); self.disc(x, y + r * .42, r * .20, (.05, .05, .05), 72); self.hand(x, y, r * .46, 312, .13); self.hand(x, y, r * .70, 128, .09); self.hand(x, y + r * .42, r * .16, 220, .05)
        elif kind == 'tri':                                       # three small gauges in one case
            for a, b in ((-r * .40, -r * .30), (r * .40, -r * .30), (0, r * .42)): q = r * .37; [self.line(self.pol(x + a, y + b, q, t), self.pol(x + a, y + b, q * .72, t), .04, (.82, .82, .76)) for t in range(-120, 121, 30)]; self.line(self.pol(x + a, y + b, q * .94, 30), self.pol(x + a, y + b, q * .94, 80), .08, G); self.hand(x + a, y + b, q * .74, -112, .07, hub=.10)
        elif kind == 'pit': self.scale(x, y, r, -120, 120, 14, 1, [(.0, .08, Y), (.93, 1, R_)], ('1', '4', '8', '11', '15')); self.hand(x, y, r * .74, -117)
        else: self.scale(x, y, r, -120, 120, 6, 4, [(.30, .78, G), (.92, .97, R_)], ('0', '3', '6', '9')); self.hand(x, y, r * .74, -112 if kind == 'lo' else 35)

    def lamp(self, x, y, col, r=.36, cap=False): self.disc(x, y, r * 1.45, (.05, .05, .05), 108); self.disc(x, y, r * 1.2, (.30, .30, .285), 122); self.disc(x, y, r, col, 130, 40); self.disc(x - r * .3, y - r * .3, r * .25, tuple(min(1, v * 1.5 + .12) for v in col)); (self.at['cap'].append((x, y, r)) if cap else None)

    def toggle(self, x, y, up=True, geo_=True, cap=True):
        self.disc(x, y, .44, (.05, .05, .05), 100); self.disc(x, y, .33, (.40, .40, .38), 122); self.disc(x, y, .16, (.10, .10, .10), 118)
        if geo_: self.at['lever'].append((x, y, 1 if up else -1))
        else: self.line((x, y), (x, y - .55 * (1 if up else -1)), .16, (.66, .66, .62), 150); self.disc(x, y - .55 * (1 if up else -1), .13, (.74, .74, .70), 160)
        if cap: self.cap_line(x, y - .98, .8)

    def breakers(self, x0, y0, nx, ny, dx=1.05, dy=1.45, seed=1):
        rn = np.random.RandomState(seed)
        for j in range(ny):
            for i in range(nx):
                x, y = x0 + i * dx, y0 + j * dy
                if rn.rand() < .06: continue
                self.disc(x, y, .36, (.05, .05, .05), 98); self.disc(x, y, .27, (.25, .25, .24), 126); self.disc(x, y, .15, (.62, .62, .57) if rn.rand() > .1 else (.60, .15, .09), 150); self.cap_line(x, y + .58, .62)

    def knob(self, x, y, r=.7, a=30): self.disc(x, y, r * 1.35, (.09, .09, .09), 98); [self.line(self.pol(x, y, r * 1.55, t), self.pol(x, y, r * 1.3, t), .05, (.66, .66, .60)) for t in range(-120, 121, 40)]; self.at['knob'].append((x, y, r, a))
    def guard(self, x, y): self.rect(x - .55, y - .95, x + .55, y + .95, (.05, .05, .05), 96); self.at['guard'].append((x, y))
    def scuff(self, seed):
        """last call: a few scratches; the drawing handles go (they cannot be pickled with the mesh)"""
        r = np.random.RandomState(seed)
        for _ in range(int(self.w * self.h * .10)): x, y = r.uniform(0, self.w), r.uniform(0, self.h); q = r.uniform(.03, .09); self.line((x, y), (x + r.normal(0, .3), y + r.normal(0, .3)), q * .6, (.27, .275, .26))
        self.d = None


def _fit(K, F, m, e, part, bz, gp):
    """real parts on a face: m(u, v) -> point, e = (right, down, out) of the face"""
    r_, d_, o_ = [np.asarray(v, float) for v in e]; A = dict(atlas='ckp', lod=0)
    for x, y, r in F.at['bezel']: K.lathe([(r * 1.13, -.05), (r * 1.0, .42), (r * .88, .02)], 'bezel', part, m(x, y), o_, sides=10, out=o_, chart=bz.get('b'), crease=20, **A); bz.setdefault('b', K.items[-1]['chart'])
    for x, y, s in F.at['lever']: p = m(x, y); q = o_ * .92 - d_ * .42 * s; P = np.array([[p + (r_ * np.cos(t) + d_ * np.sin(t)) * .10, p + q + (r_ * np.cos(t) + d_ * np.sin(t)) * .17] for t in np.linspace(0, 2 * np.pi, 4)]); K.grid(P, 'lever', part, chart=bz.get('l'), out=('a', p, p + q), crease=100, **A); bz.setdefault('l', K.items[-1]['chart']); K.raw(P[:3, 1], [(0, 1, 2)], np.full((3, 2), .9), 'lever', part, None, chart=bz['l'], out=q, sg=K.items[-1]['sg'], crease=100, **A)
    for x, y, r, a in F.at['knob']: K.lathe([(r, -.02), (r * .86, .85), (0, .9)], 'black', part, m(x, y), o_, sides=6, out=('c', m(x, y) - o_), chart=bz.get('k'), **A); bz.setdefault('k', K.items[-1]['chart']); t = np.radians(a); w = -d_ * np.cos(t) + r_ * np.sin(t); K.strap([m(x, y) + o_ * .84, m(x, y) + o_ * .84 + w * r * .8], .14, .12, 'lever', part, up=o_, sides='t', ends=False, share=bz.setdefault('s', {}), **A)
    for x, y, r in F.at['cap']: K.lathe([(r, .0), (r * .9, .34), (0, .46)], 'capred' if (int(x * 3) % 3) == 0 else 'capamb' if int(x * 3) % 3 == 1 else 'capgrn', part, m(x, y), o_, sides=6, out=('c', m(x, y) - o_), **A)
    for x, y in F.at['guard']: R = np.stack([r_, d_, o_], 1); K.box((-.42, -.8, 0), (.42, .8, .62), 'redpaint', part, R=R, t=m(x, y), skip='-z', taper=lambda q: q - np.stack([0 * q[..., 0], 0 * q[..., 0], np.where((q[..., 2] > .3) & (q[..., 1] > 0), .3, 0)], -1), **A)


def _face_main(left):
    F = Face(27, 19); B = (.60, .12, .08), (.70, .45, .09), (.14, .40, .17)
    F.box(.3, .3, 26.7, 18.7, (.150, .158, .150)); F.rect(.7, 3.05, 26.3, 3.12, (.06, .06, .06), 84); [F.screw(x, y) for x in (9, 18) for y in (.72, 18.28)]
    if left:
        for i, x in enumerate((2.6, 4.4, 6.2, 9.0, 10.8, 12.6, 15.8, 17.6, 19.4)): F.lamp(x, 1.8, B[(i * 5 + 1) % 3 if i % 4 else 0], cap=i % 3 == 0); F.cap_line(x, 2.6, 1.0)
        F.toggle(22, 1.95); F.toggle(23.6, 1.95, False); F.toggle(25.2, 1.95)
        for k, x, y, r in (('asi', 3.2, 5.6, 1.62), ('ai', 8.8, 6.0, 2.25), ('alt', 14.4, 5.6, 1.62), ('vsi', 18.9, 5.6, 1.62), ('clk', 23.5, 5.6, 1.62), ('rpm', 3.2, 10.6, 1.62), ('hsi', 8.8, 11.6, 2.05), ('turn', 14.4, 10.6, 1.5)): F.dial(k, x, y, r)
        for k, x, y, r in (('pit', 18.9, 10.5, 1.35), ('x', 23.5, 10.5, 1.35), ('lo', 2.6, 15.6, 1.15), ('x', 5.7, 15.6, 1.15), ('lo', 12.3, 15.4, 1.15), ('tri', 16.0, 15.2, 1.5), ('tri', 20.0, 15.2, 1.5), ('tri', 24.0, 15.2, 1.5)): F.dial(k, x, y, r, False)
        F.box(7.4, 14.4, 10.6, 17.4, (.20, .21, .20)); [F.toggle(8.2 + 1.6 * i, 16.4, i < 1) for i in range(2)]
    else:
        for i, x in enumerate((8.0, 9.8, 11.6, 15.4, 17.2, 21.2, 23.0, 24.8)): F.lamp(x, 1.8, B[(i * 7 + 2) % 3], cap=i % 3 == 0); F.cap_line(x, 2.6, 1.0)
        F.toggle(2.2, 1.95, False); F.toggle(3.8, 1.95); F.toggle(5.4, 1.95)
        for k, x, y, r in (('asi', 3.2, 5.6, 1.62), ('alt', 7.6, 5.6, 1.62), ('ai', 13.2, 6.0, 2.25), ('hsi', 18.8, 5.8, 1.8), ('vsi', 23.6, 5.6, 1.62), ('clk', 3.2, 10.6, 1.62), ('x', 23.6, 10.6, 1.62)): F.dial(k, x, y, r)
        F.box(5.8, 9.0, 11.0, 13.2, (.19, .20, .19)); [(F.rect(6.5, 9.7 + 1.25 * j, 9.3, 10.6 + 1.25 * j, (.02, .02, .02), 70, 40), [F.text(6.9 + .5 * i, 10.15 + 1.25 * j, '%d' % ((i * 7 + j * 3) % 10), .62) for i in range(5)]) for j in range(2)]; F.knob(10.1, 10.4, .45); F.lamp(10.1, 12.2, B[2], .3)
        F.box(12.0, 9.0, 21.0, 13.4, (.17, .178, .168)); F.knob(14.0, 11.2, .8, -40); F.knob(17.0, 11.2, .6, 60); [F.toggle(18.8 + 1.3 * i, 11.4, i == 0) for i in range(2)]; F.box(2, 14.6, 11.4, 17.8, (.16, .168, .158)); [F.toggle(3.2 + 1.4 * i, 16.6, i % 3 != 1) for i in range(6)]
        for k, x, y, r in (('x', 14.0, 15.8, 1.15), ('lo', 17.2, 15.8, 1.15), ('x', 20.4, 15.8, 1.15), ('lo', 23.8, 15.8, 1.15)): F.dial(k, x, y, r, False)
    F.scuff(3 + left); return F


def _face_ped():
    F = Face(15, 20.4); F.box(.3, .3, 14.7, 5.4); [F.dial(k, x, 2.9, 1.45, False) for k, x in (('x', 2.7), ('lo', 7.5), ('x', 12.3))]
    F.box(.3, 5.6, 14.7, 12.0, (.20, .21, .195))                      # autopilot: green engage buttons over centring knobs
    for i, x in enumerate((2.3, 5.8, 9.3, 12.8)): F.rect(x - .85, 6.6, x + .85, 8.3, (.05, .05, .05), 92); F.rect(x - .70, 6.75, x + .70, 8.15, (.12, .34, .16), 150, 60); F.cap_line(x, 8.75, 1.2); (F.knob(x, 10.3, .62, (-30, 15, 50, -70)[i]))
    F.box(.3, 12.2, 7.4, 16.2); [F.toggle(1.8 + 1.4 * i, 14.7, i % 2 == 0) for i in range(4)]; F.box(7.6, 12.2, 14.7, 16.2); F.knob(9.4, 14.3, .7, 80); F.rect(10.8, 13.3, 13.9, 14.3, (.02, .02, .02), 72, 40); [F.text(11.2 + .55 * i, 13.8, '418025'[i], .66) for i in range(5)]; F.lamp(12.4, 15.2, (.60, .12, .08), .3)
    F.box(.3, 16.4, 14.7, 20.1, (.17, .178, .168)); [F.toggle(1.9 + 1.6 * i, 18.6, i % 3 > 0) for i in range(4)]; F.guard(9.2, 18.4); F.guard(11.0, 18.4); F.lamp(12.9, 17.8, (.70, .45, .09), .3); F.lamp(12.9, 19.0, (.14, .40, .17), .3); F.scuff(8); return F


def _face_over(k):
    """overhead units, seen from below; k 0 centre, 1 left, 2 right. y runs aft from the front edge"""
    F = Face(20 if k == 0 else 15.5, 36.5 if k == 0 else 30, (.31, .345, .325))
    if k == 0:
        F.box(.3, .4, 19.7, 6.2, (.345, .38, .36)); [F.dial(q, x, 3.3, 1.4, False) for q, x in (('x', 2.8), ('lo', 6.4))]; [F.lamp(9.6 + 1.7 * i, 2.2, (.60, .12, .08) if i < 3 else (.70, .45, .09), .42) for i in range(6)]; [F.guard(9.8 + 2.2 * i, 4.6) for i in range(4)]
        F.box(.3, 6.4, 9.9, 12.8, (.36, .39, .37)); [F.toggle(1.9 + 1.55 * i, 8.8, i % 3 != 0) for i in range(5)]; [F.lamp(1.9 + 1.55 * i, 11.3, (.14, .40, .17), .3) for i in range(5)]; F.box(10.1, 6.4, 19.7, 12.8, (.345, .38, .36)); F.knob(12.4, 9.8, .8, 25); [F.toggle(14.8 + 1.5 * i, 9.6, i != 1) for i in range(3)]
        F.box(.3, 13.0, 19.7, 19.4, (.345, .38, .36)); [F.toggle(1.9 + 1.62 * i, 15.0, (i * 5) % 7 < 4) for i in range(11)]; [F.toggle(1.9 + 1.62 * i, 18.0, i % 4 > 0, geo_=False) for i in range(11)]; F.box(.3, 19.6, 19.7, 27.6, (.285, .31, .295)); F.breakers(1.6, 20.9, 16, 4, dx=1.12, dy=1.72, seed=5); F.box(.3, 27.8, 19.7, 36.0, (.285, .31, .295)); F.breakers(1.6, 29.1, 16, 4, dx=1.12, dy=1.72, seed=9)
    else:
        F.box(.3, .4, 15.2, 7.0, (.36, .39, .37) if k == 1 else (.345, .38, .36)); [F.dial(q, x, 3.6, 1.35, False) for q, x in (('x', 2.6), ('lo', 5.9))]; [F.toggle(8.6 + 1.5 * i, 4.4, (i + k) % 2 == 0, geo_=False) for i in range(4)]; [F.lamp(8.6 + 1.5 * i, 2.0, (.14, .40, .17) if i % 2 else (.70, .45, .09), .32) for i in range(4)]
        F.box(.3, 7.2, 15.2, 13.4, (.345, .38, .36)); [F.toggle(1.9 + 1.55 * i, 9.4, (i * 3 + k) % 4 > 0, geo_=k == 1) for i in range(6)]; F.knob(13.2, 10.2, .7, -50 * k); [F.toggle(1.9 + 1.55 * i, 12.2, i % 2 == 0, geo_=False) for i in range(6)]; F.box(.3, 13.6, 15.2, 21.4, (.285, .31, .295)); F.breakers(1.5, 14.9, 12, 4, dx=1.12, dy=1.7, seed=20 + k); F.box(.3, 21.6, 15.2, 29.6, (.285, .31, .295)); F.breakers(1.5, 22.9, 12, 4, dx=1.12, dy=1.7, seed=30 + k)
    F.scuff(11 + k); return F


def _face_side():
    F = Face(27, 6.4); F.box(.3, .3, 8.0, 6.1, (.20, .21, .195)); F.dial('lo', 2.6, 3.2, 1.5, False); [F.toggle(5.2 + 1.5 * i, 3.8, i == 0) for i in range(2)]; F.box(8.2, .3, 17.6, 6.1); [F.toggle(9.6 + 1.6 * i, 2.4, i % 2 == 0) for i in range(5)]; [F.lamp(9.6 + 1.6 * i, 4.7, (.14, .40, .17) if i % 3 else (.60, .12, .08), .3) for i in range(5)]; F.box(17.8, .3, 26.7, 6.1, (.19, .20, .188)); F.knob(20, 3.2, .9, 30); F.knob(23.2, 3.2, .7, -70); F.lamp(25.4, 1.6, (.70, .45, .09), .3); F.scuff(15); return F


def _face_cb(): F = Face(19, 20, (.27, .36, .345)); F.box(.3, .3, 18.7, 9.8, (.17, .178, .168)); F.breakers(1.5, 1.7, 15, 5, dx=1.14, dy=1.66, seed=41); F.box(.3, 10.1, 18.7, 19.7, (.155, .163, .155)); F.breakers(1.5, 11.5, 15, 5, dx=1.14, dy=1.66, seed=42); F.scuff(21); return F


def _roof_in():
    """height of the cockpit's liner over (x, y)"""
    from scipy.interpolate import LinearNDInterpolator
    a, b = np.meshgrid(np.linspace(0, 90, 60), np.linspace(11, NJ - 1, 60), indexing='ij'); p = nose_th(a, b); p = np.concatenate([p.reshape(-1, 3), p.reshape(-1, 3) * [1, -1, 1]]); f = LinearNDInterpolator(p[:, :2] + np.random.RandomState(0).normal(0, 1e-4, (len(p), 2)), p[:, 2]); return lambda x, y: np.where(np.asarray(x) < 191, roof_z(y), f(x, y)) - 1.9


def _cockpit(K, gun=False):
    fl = 55.5; A = dict(atlas='ckp'); AM = dict(atlas='ckp', mirror=True); c = K.part(seed=90, lines=[dict(ax='x', at=[210, 232, 254], al='y', st='lap', sp=4.2, off=(1.,))]); bz = {}; roof = _roof_in()
    q = nose_z(np.linspace(0, 47, 9), fl, -1.65); q = q[q[:, 0] < 264]; q[0, 0] = BULK + .6; e_ = nose_z(np.linspace(0, 60, 400), fl, -1.65); y1 = float(np.interp(266, e_[:, 0], e_[:, 1])); q = np.vstack([q, [266, y1, fl]]); K.grid(np.stack([q * [1, -1, 1], q * [1, 0, 1], q], 1), 'deck', c, out=(0, 0, 1), lod=1, dens=.7, **A)
    t = nose_z(np.linspace(float(np.interp(266, e_[:, 0], np.linspace(0, 60, 400))), 90, 7), 50.9, -1.45); t[-1, 1] = 0; K.grid(np.stack([np.stack([np.full(7, 266.), np.r_[y1, np.minimum(t[1:, 1], y1)], np.full(7, fl)], 1), t], 1), 'deck', c, out=(0, 0, 1), lod=1, **AM)
    b = nose_z(np.interp(q[:, 0], e_[:, 0], np.linspace(0, 60, 400)), 50.9, -1.45); b[0] = [BULK + .6, side_y(51.2) - 1.6, 51.2]; K.grid(np.stack([q, b], 1), 'cockpit', c, out=('c', (228, 0, 54)), lod=1, **AM)      # the floor's side down to the sill of the lower windows: nobody looks under it into the hull
    K.grid(np.array([[[BULK + .7, y, z_] for z_ in (FLOOR, fl)] for y in (-40, 40)]), 'liningtrim', c, out=(-1, 0, 0), lod=1, atlas='int'); K.strap([(BULK + 1.2, -13, fl - .1), (BULK + 1.2, 13, fl - .1)], 2.2, .3, 'treadmetal', c, lod=0, sides='tlr', ends=False, atlas='int')
    # seats: pressed buckets on rails, leather cushions, hinged armrests, a four-point harness laid over the cushion
    s = K.part(seed=91, wear=[(214, 22, 76, 12, .4)]); m0 = K.mark(); sx, z0 = 204.0, 76.0; R = geo.rot('y', -9); T = (sx, 0, z0 - 2); at = lambda x, y, z: R @ np.array([x, y, z]) + T
    o = np.array([(-9.5, 0), (9.5, 0), (9.5, 31), (8.2, 34.6), (5, 36), (-5, 36), (-8.2, 34.6), (-9.5, 31)], float); K.prism(o, -2.0, 0, 'seatpan', s, axes=(1, 2, 0), R=R, t=T, lod=1, crease=40, **A)
    for y in (-9.5, 9.5): K.prism([(0, 3), (4.2, 3), (4.4, 10), (1.6, 22), (0, 27)], y - .35, y + .35, 'seatpan', s, axes=(0, 2, 1), R=R, t=T, lod=0, **A)
    b = np.array([[at(1.2 + 1.7 * (1 - abs(u) ** 3) * (1 - abs(v) ** 4) - .9 * (1 - u * u) * (abs(v) < .5), 8.2 * u, 17 + 14 * v) for v in (-1, -.45, .1, .62, 1)] for u in (-1, -.62, 0, .62, 1)]); K.grid(b, 'leather', s, out=(1, 0, 0), lod=1, crease=75, **A)
    K.box((sx - .5, -9.5, z0 - 3), (sx + 18.5, 9.5, z0 - .4), 'seatpan', s, bev=.7, lod=1, **A); p = np.array([[(sx + 9.4 + 8.8 * u, 8.5 * v, z0 - .3 + 2.6 * (1 - abs(u) ** 4) * (1 - abs(v) ** 4) + (.5 if abs(v) > .4 else 0) * (1 - abs(u) ** 6)) for v in (-1, -.6, 0, .6, 1)] for u in (-1, -.6, 0, .6, 1)]); K.grid(p, 'leather', s, out=(0, 0, 1), lod=1, crease=75, **A)
    for y in (-10.9, 10.9): K.box((sx - 1.6, y - .9, z0 + 6.4), (sx + 11.5, y + .9, z0 + 8.0), 'leather', s, lod=0, **A); K.box((sx - 3.0, y - .6 - .5 * np.sign(y), z0 + 5.4), (sx + .4, y + .6 - .5 * np.sign(y), z0 + 8.4), 'steel', s, lod=0, **A)
    y = 4.2; ch = {}
    for g in (-1, 1): K.strap([at(-2.2, g * y, 31), at(-2.15, g * y, 36.3), at(.2, g * y, 36.35), at(1.9, g * y, 33), at(3.25, g * y, 28), at(3.35, g * y * .98, 20), at(3.3, g * y * .93, 10), (sx + 5.6, g * y * .8, z0 + 5.4), (sx + 8.4, g * 1.6, z0 + 3.6)], 1.8, .12, 'strapw', s, up=[(-1, 0, 0), (-.7, 0, .7), (.45, 0, .9)] + [(1, 0, .25)] * 6, sides='t', ends=False, lod=0, share=ch, **A); K.strap([(sx + 1.6, g * 9, z0 + 1.6), (sx + 5, g * 6.4, z0 + 3.5), (sx + 8.4, g * 1.4, z0 + 3.4)], 1.8, .12, 'strapw', s, up=(-.2, 0, 1), sides='t', ends=False, lod=0, **A)
    K.lathe([(1.5, 0), (1.4, .6), (0, .8)], 'steel', s, (sx + 8.8, 0, z0 + 3.5), (-.1, 0, 1), sides=8, out=('c', (sx + 8.8, 0, z0 + 3)), lod=0, **A)
    for g in (-7.6, 7.6): K.box((sx - 3, g - .8, fl), (sx + 20, g + .8, fl + 1.2), 'steel', s, skip='-z', lod=0, **A); K.strap([(sx + 2, g, fl + 1), (sx + .5, g, z0 - 3)], 1.6, .7, 'seatpan', s, up=(1, 0, 0), ends=False, lod=1, **A); K.strap([(sx + 13.5, g, fl + 1), (sx + 15.5, g, z0 - 3)], 1.6, .7, 'seatpan', s, up=(1, 0, 0), ends=False, lod=1, **A)
    K.tube([(sx + 6, -9.7, z0 - 2), (sx + 14, -11, z0 - .5)], .35, 'steel', s, sides=5, lod=0, **A); K.inst(m0, [(None, (0, 22, 0)), (None, (0, -22, 0))])
    # instrument panels in their housings under the glare shields; commander left, navigator right, laid out differently
    x0, zt, w = 259.0, 100.5, 27.0; Rp = geo.rot('y', 12); gp = K.part(seed=93, hatches=[dict(ax='az', c=(21.5, 92), s=(10.5, 6.8), latch=2, hinge='t')], lines=[dict(ax='z', at=[83.4], al='y', st='rivet', sp=2.4)]); e = (np.array([0, -1., 0]), Rp @ np.array([0, 0, -1.]), Rp @ np.array([-1., 0, 0])); gs = {}
    for yc, left in ((21.5, True), (-21.5, False)):
        F = _face_main(left); pp = K.part(seed=92, face=F); m = lambda u, v, yc=yc: np.array([x0, yc, zt]) + Rp @ np.array([0, w / 2 - u, -v]); K.grid(np.array([[m(u, v) for v in (0, 19)] for u in (0, w)]), 'panel', pp, out=(-1, 0, 0), wh=(w, 19), dens=2.3, lod=1, **A); _fit(K, F, m, e, pp, bz, gp)
        K.box((.06, -w / 2 - .05, -19.05), (6, w / 2 + .05, -.2), 'cockpit', gp, R=Rp, t=(x0, yc, zt), skip='-x', lod=1, **A)
        for p0, p1, up in ((m(.36, -.1), m(.36, 19.2), -e[0]), (m(w - .36, 19.2), m(w - .36, -.1), e[0]), (m(-.2, 18.64), m(w + .2, 18.64), e[1])): K.strap([p0 + e[2] * (.10 if up is e[1] else .02), p1 + e[2] * (.10 if up is e[1] else .02)], 1.0, .56, 'black', gp, up=up, sides='tb' + ('r' if np.cross(p1 - p0, up) @ e[2] > 0 else 'l'), lod=0, **A)      # it overlaps the face and reaches back round the housing
        P = np.array([[(x0 + a * (1 - .05 * q ** 4), yc + q * (w / 2 + 1.5) * (1 if a < 5 else .92), zt + .6 + dz - 3.0 * abs(q) ** 7 - .7 * q * q) for a, dz in ((-5.2, -.75), (-6.0, -.35), (-5.7, .30), (1.5, 1.5), (13.5, .2))] for q in (-1, -.93, -.8, -.45, 0, .45, .8, .93, 1)]); K.grid(P, 'glare', gp, out=(0, 0, 1), lod=1, crease=70, chart=gs.get('t'), **A); gs.setdefault('t', K.items[-1]['chart']); K.grid(P[:, [0, 4]] - [0, 0, .05], 'glare', gp, out=(0, 0, -1), lod=1, chart=gs['t'], T=K.items[-1]['T'][:, [0, 4]], **A)
        for y in (-9.5, 9.5): K.tube([(x0 + 4, yc + y, zt - 17), (x0 + 3, yc + y, fl)], .8, 'cockpit', gp, sides=6, lod=0, caps=False, **A)
        for y in (-1,): K.tube([(x0 + 6, yc + y, zt - 9), (x0 + 9, yc + y * 1.1, zt - 16), (x0 + 5.6, yc + y * .5, fl)], [.5, .55, .5], 'wire', gp, sides=5, lod=0, caps=False, **A)
    # centre pedestal
    F = _face_ped(); cd = K.part(seed=94, face=F); a, b = np.array([258, 0, 91.1]), np.array([239.8, 0, 82.0]); d = (b - a) / np.linalg.norm(b - a); n = np.array([d[2], 0, -d[0]]); m = lambda u, v: a + [0, 7.5 - u, 0] + d * v; K.grid(np.array([[m(u, v) for v in (0, 20.4)] for u in (0, 15)]), 'panel', cd, out=n, wh=(15, 20.4), dens=2.2, lod=1, **A); _fit(K, F, m, (np.array([0, -1., 0]), d, n), cd, bz, gp)
    pg = K.part(seed=99, hatches=[dict(ax='yz', c=(0, 68), s=(5.6, 8.5), latch=2, louv=6), dict(ax='xz', c=(251, 70), s=(7, 10), latch=2)], lines=[dict(ax='z', at=[58], al='x', st='lap', sp=2.4)]); K.prism([(239.8, fl), (263, fl), (263, 90), (258, 91), (239.8, 81.9)], -7.6, 7.6, 'cockpit', pg, lod=1, **A)
    # overhead units: three in a shallow arch, their undersides full of switches and breakers
    for k in (0, 1, 2):
        F = _face_over(k); oh = K.part(seed=95 + k * 3, face=F); yc = (0, 19.2, -19.2)[k]; tilt = (0, .16, -.16)[k]; xf, xb, zf, zb = ((242.5, 206.2, 122.4, 126.6) if k == 0 else (234.5, 204.6, 121.9, 124.6)); d = np.array([xb - xf, 0, zb - zf]); d /= np.linalg.norm(d); m = lambda u, v: np.array([xf, yc + (F.w / 2 - u), zf - tilt * (F.w / 2 - u)]) + d * v
        rt = m(1, 0) - m(0, 0); rt /= np.linalg.norm(rt); n = np.cross(d, rt); n *= -np.sign(n[2]); f = [m(u, v) for u, v in ((0, 0), (F.w, 0), (F.w, F.h), (0, F.h))]; K.grid(np.array([[m(u, v) for v in (0, F.h)] for u in (0, F.w)]), 'panel', oh, out=n, wh=(F.w, F.h), dens=1.7, lod=1, **A); _fit(K, F, m, (rt, d, n), oh, bz, gp)
        hi = [np.array([q[0], q[1], max(min(q[2] + 6, float(roof(q[0], q[1])) + .4), q[2] + .8)]) for q in f]; o_ = np.mean(f, 0) + [0, 0, 2]
        for i in range(4): j = (i + 1) % 4; K.grid(np.array([[f[i], hi[i]], [f[j], hi[j]]]), 'cockpit', gp, out=np.mean([f[i], f[j]], 0) + [0, 0, 2] - o_, lod=1, **A)
    # side consoles with a knee-high locker under them
    F = _face_side(); sc = K.part(seed=96, face=F); m = lambda u, v: np.array([230. - u, 42.4 - v, 80]); K.grid(np.array([[m(u, v) for v in (0, 6.4)] for u in (0, 27)]), 'panel', sc, out=(0, 0, 1), wh=(27, 6.4), dens=1.8, mirror=True, lod=1, **A); k_ = K.mark(); _fit(K, F, m, (np.array([-1., 0, 0]), np.array([0, -1., 0]), np.array([0, 0, 1.])), sc, bz, gp); [it.update(mirror=True) for it in K.items[k_:]]
    lk = K.part(seed=98, hatches=[dict(ax='xz', c=(210.5, 68), s=(6, 9), latch=2, hinge='l'), dict(ax='xz', c=(223, 68), s=(5.4, 9), latch=2, louv=5)]); K.box((203, 35.9, fl), (230, 42.5, 79.98), 'cockpit', lk, skip='-z+z+y', lod=1, **AM)
    # cyclic, collective, pedals, twice
    q = K.part(seed=97); m0 = K.mark(); K.lathe([(3.6, 0), (3.4, .9), (2.6, 1.5), (2.8, 2.4), (1.9, 3.1), (2.1, 4.0), (1.1, 5.2)], 'black', q, (240, 0, fl), (0, 0, 1), sides=7, out=('a', (240, 0, 0), (240, 0, 1)), lod=0, crease=52, **A); K.tube([(240, 0, fl + 4), (241, 0, 70), (236.4, 0, 82), (236.6, 0, 87)], [.72, .7, .62, .62], 'steel', q, sides=6, lod=1, caps=False, **A)
    K.tube([(236.6, 0, 86.4), (236.6, 0, 89), (237.0, 0, 91.6), (237.7, 0, 94), (238.6, 0, 95.6)], [1.0, .97, 1.12, 1.25, .8], 'black', q, sides=7, lod=1, **A); K.box((237.7, -.45, 90.6), (238.8, .45, 92.4), 'redpaint', q, lod=0, **A); K.tube([(236.9, .7, 94.6), (236.7, .75, 95.4)], .35, 'redpaint', q, sides=5, lod=0, **A); K.tube([(236.0, .8, 87), (235.2, 1.0, 82), (239.6, .9, 72), (239.4, 1.2, fl + 4)], .2, 'wire', q, sides=4, lod=0, caps=False, **A)
    K.box((196.6, 11.2, fl), (203.4, 14.0, fl + 6.5), 'cockpit', q, skip='-z', lod=0, **A); K.tube([(200, 12.6, 60.5), (206, 12.6, 63.6), (214, 12.6, 68.6), (221, 12.6, 74.6)], [.95, .85, .8, .8], 'steel', q, sides=6, lod=1, caps=False, **A); K.tube([(220.4, 12.6, 74.1), (221.4, 12.6, 75.0), (225.4, 12.6, 78.3), (226.4, 12.6, 79.2)], [1.05, 1.25, 1.25, 1.0], 'grip', q, sides=8, lod=1, **A); K.box((-1.5, -1.5, -1.3), (1.7, 1.5, 1.3), 'black', q, R=geo.rot('y', -40), t=(227.4, 12.6, 80.2), lod=0, **A)
    for k in (-.7, .5): K.tube([(227.2 + k, 12.6 + k, 81.4), (226.9 + k, 12.6 + k, 82.4)], .2, 'lever', q, sides=4, lod=0, **A)
    for y in (-5.6, 5.6): K.box((-.3, -2.6, -4), (.3, 2.6, 4), 'pedal', q, R=geo.rot('y', 14), t=(254.6, y, fl + 9.6), lod=0, **A); K.box((253.0, y - 2.6, fl + 5.0), (255.4, y + 2.6, fl + 5.6), 'steel', q, lod=0, **A); K.strap([(254.4, y - 2.6, fl + 12), (252.4, y, fl + 12.8), (254.4, y + 2.6, fl + 12)], 1.0, .14, 'strapw', q, up=(-.3, 0, 1), sides='tb', ends=False, lod=0, **A); K.strap([(259.6, y, fl + .4), (255.2, y, fl + 9)], 1.4, .6, 'steel', q, up=(-1, 0, 0), lod=0, sides='tlr', ends=False, **A)
    K.box((256.6, -7.4, fl), (262, 7.4, fl + 1.8), 'cockpit', q, skip='-z', lod=0, **A); K.inst(m0, [(None, (0, 22, 0))] + ([] if gun else [(None, (0, -22, 0))]))      # in the gunship the man on the right works the nose gun and has no controls
    # compass on the centre post, fans, sun visors, looms, map lights, ribs of the liner
    a = nose_z(90., 120.5, -1.8); f = a + [-7.4, 0, -3.0]; K.strap([a + [1, 0, .6], a + [-3.6, 0, -1.2]], 2.2, .5, 'cockpit', q, up=(0, 0, 1), lod=0, **A); K.lathe([(0, 4.4), (1.8, 4.0), (2.15, 2.8), (2.2, .2), (2.3, -.25), (1.8, -.05)], 'black', q, f, (1, 0, 0), sides=16, out=('c', f + [2, 0, 0]), lod=0, crease=40, **A); K.fan(f + 1.82 * np.stack([np.zeros(19), np.cos(np.linspace(0, 2 * np.pi, 19)), np.sin(np.linspace(0, 2 * np.pi, 19))], 1), f, 'card', q, (-1, 0, 0), lod=0, dens=2.0, **A)
    for s_ in (1, -1):
        f_ = np.array([1, s_, 1]); b = nose_z(50.8, 119.0, -2.0) * f_; h = b + np.array([-6.2, -1.6 * s_, -.9]); ax = np.array([217., 22. * s_, 112.]) - h; ax /= np.linalg.norm(ax); Rf = geo.look_frame(ax); t = np.linspace(0, 2 * np.pi, 17); cir = lambda r, z, t=t: h + ax * z + r * (np.cos(t)[:, None] * Rf[:, 1] + np.sin(t)[:, None] * Rf[:, 2])
        K.tube([b + [1.2, .4 * s_, 0], b + [-2.6, 0, -.8], h - ax * 1.6], .4, 'steel', q, sides=5, lod=0, caps=False, **A); K.lathe([(0, -2.2), (1.3, -1.9), (1.65, -1.1), (1.65, .8), (.7, 1.3), (0, 2.1)], 'cockpit', q, h, ax, sides=9 if gun else 11, crease=70, out=('c', h), lod=0, **A)
        for k in range(3): u = np.radians(120 * k + 20); d1, d2 = Rf[:, 1] * np.cos(u) + Rf[:, 2] * np.sin(u), -Rf[:, 1] * np.sin(u) + Rf[:, 2] * np.cos(u); G = np.array([[h + ax * (1.5 + .5 * v) + d1 * r + d2 * v * w_ for v in (-1, 1)] for r, w_ in ((.6, .45), (1.5, 1.15), (2.5, 1.35), (3.05, 1.0), (3.3, .3))]); it = K.grid(G, 'fanblade', q, lod=0, chart=bz.get('f'), **A); bz.setdefault('f', it['chart']); K.grid(G - ax * .08, None, q, T=it['T'], chart=it['chart'], flip=True, lod=0, **A)
        c_ = cir(3.6, 1.9); c_[-1] = c_[0]; K.tube(c_, .15, 'steel', q, sides=3, lod=0, caps=False, crease=130, **A)
        if not gun: c_ = cir(1.7, 2.6, np.linspace(0, 2 * np.pi, 11)); c_[-1] = c_[0]; K.tube(c_, .10, 'steel', q, sides=3, lod=0, caps=False, crease=130, **A)
        for k in range(4): u = np.array([np.pi / 4 + k * np.pi / 2]); K.tube([cir(3.6, 1.9, u)[0], cir(.2, 2.7, u)[0]], .09, 'steel', q, sides=3, lod=0, caps=False, **A)
        v = np.array([[nose_z(t_, 123.5, -3.4) * f_ + [-1.5 * j - 1.6, 0, 2.6 - 3.4 * j] for j in (0, 1)] for t_ in (56, 68, 80)]); it = K.sheet(v, 'visor', q, th=.18, lod=0, **A); K.tube([v[0, 0], nose_z(54., 125., -1.6) * f_], .22, 'steel', q, sides=4, lod=0, caps=False, **A); K.tube([v[-1, 0], nose_z(82., 126., -1.6) * f_], .22, 'steel', q, sides=4, lod=0, caps=False, **A)
        for o_ in (.4,): K.tube([nose_z(23. + o_, z_, -2.3) * f_ for z_ in (84, 98, 110, 121)] + [nose_z(23. + o_, 128., -2.4) * f_], .5, 'wire', q, sides=3, lod=0, caps=False, **A)
        for z_ in (92, 106): p = nose_z(23.4, z_, -2.3) * f_; K.box(p - [1.1, .5, .3], p + [1.1, .5, .3], 'steel', q, lod=0, **A)
        rb = K.part(seed=89)
        for th_, w_ in ((2.0, 2.2), (23.0, 1.8), (51.3, 1.8)): zz = np.array([122.4, 126.5, 130.3, 133.]); K.strap(np.array([nose_z(th_, z_, -1.5) for z_ in zz]) * f_, w_, .9, 'cockpit', rb, up=-np.array([(nose_z(th_, z_, 1) - nose_z(th_, z_, 0)) for z_ in zz]) * f_, sides='tlr', ends=False, lod=0, **A)
    # behind the pilots: breaker panels, radio racks, map case, the folded engineer's seat
    F = _face_cb(); cb = K.part(seed=88, face=F); K.box((190.9, 15, 101), (193.0, 34, 121), 'cockpit', cb, skip='-x+x', lod=0, **AM); K.grid(np.array([[(193.02, 34 - u, 121 - v) for v in (0, 20)] for u in (0, 19)]), 'panel', cb, out=(1, 0, 0), wh=(19, 20), dens=1.4, lod=0, **AM)
    rk = K.part(seed=87, hatches=[dict(ax='yz', c=(y_, z_), s=(4.0, 4.2), latch=2, louv=5) for y_, z_ in ((21.5, 92), (31.5, 82))] + [dict(ax='yz', c=(y_, z_), s=(3.6, 3.8), latch=2, hinge='b') for y_, z_ in ((21.5, 81.5), (31.5, 92.5))])
    for y_, z_, h_, dx in ((16.4, 76.5, 10, 5.0), (26.4, 76.5, 10.6, 4.2), (16.4, 87.0, 10, 3.8), (26.4, 87.6, 10, 5.4)): K.box((190.9, y_, z_), (191 + dx, y_ + 9.6, z_ + h_), 'rackbox', rk, skip='-x', lod=0, **AM)
    K.tube([(194, 25.9, 96), (193.4, 25.9, 101)], .9, 'wire', q, sides=5, lod=0, caps=False, **AM); K.box((191, -28.5, 58), (193.4, -15.5, 73), 'leather', q, bev=.6, skip='-x', lod=0, **A); K.strap([(193.6, -28.6, 65), (193.6, -15.4, 65)], 1.5, .12, 'strapw', q, up=(1, 0, 0), sides='t', ends=False, lod=0, **A); K.box((190.9, 17, 58), (193.8, 28, 70), 'odbox', q, bev=.3, skip='-x', lod=0, **A)
    if gun:
        # ball mount: a bolted plate laid flat on the nose skin (it covers the ends of the window frames), a ball with a slot in a rolled ring
        g = K.part(seed=86); a = np.radians(14); d = np.array([np.cos(a), 0, -np.sin(a)]); th, ph = np.meshgrid(np.linspace(0, 2 * np.pi, 30), [.5, 1]); q = nose_z(90 - np.degrees(np.arcsin(np.clip(8.6 * ph * np.cos(th) / HW, 0, 1))), 74.0 + 8.6 * ph * np.sin(th)); o = np.array([0, 0, 74.0]); o[0] = ((q @ d).max() + .12 - d[2] * 74.0) / d[0]; AI = dict(atlas='int')
        K.lathe([(8.6, -3.6), (8.6, .3)], 'gear', g, o, d, sides=22, out=('a', o, o + d), lod=2, **AI); K.lathe([(8.6, .3), (8.3, .6), (5.9, .6), (5.8, 1.3), (5.3, 1.5), (4.9, .2)], 'mount', g, o, d, sides=22, out=None, flip=False, lod=2, crease=40, wh=(17.4, 17.4), dens=1.4, **AI); it = K.items[-1]; e2 = np.cross(d, [0, 1., 0]); it['T'] = np.stack([(it['P'] - o) @ [0, 1., 0] / 17.4 + .5, (it['P'] - o) @ e2 / 17.4 + .5], -1); n_ = np.cross(it['P'][1, 2] - it['P'][0, 2], it['P'][0, 3] - it['P'][0, 2]); it['flip'] = bool(n_ @ d < 0)
        K.lathe([(5.0, 0), (4.75, 1.5), (3.9, 3.05), (2.2, 4.4), (0, 4.6)], 'ball', g, o, d, sides=16, out=('c', o - d), lod=1, crease=60, **AI); K.fan(o - d * 2.1 + 8.4 * (np.cos(np.linspace(0, 2 * np.pi, 15))[:, None] * [0, 1., 0] + np.sin(np.linspace(0, 2 * np.pi, 15))[:, None] * e2), o - d * 2.1, 'cockpit', g, -d, lod=0, **A)
        b = np.array([o[0], 0, 73.7]); K.lathe([(2.5, 3.0), (2.7, 4.3), (2.2, 5.0), (2.3, 5.6), (1.5, 6.4)], 'black', g, b, (1, 0, 0), sides=9, out=('a', b, b + [1, 0, 0]), lod=0, crease=60, **AI)
        K.tube([(304.5, 0, 73.7), (314, 0, 73.6)], 1.45, 'gunsteel', g, sides=11, lod=2, caps=False, **AI); K.fan((314, 0, 73.6) + 1.45 * np.stack([0 * t, np.cos(t), np.sin(t)], 1)[::2], (314, 0, 73.6), 'gunsteel', g, (1, 0, 0), lod=0, **AI); K.tube([(313, 0, 73.6), (324.6, 0, 73.4)], [.95, .8], 'gunsteel', g, sides=8, caps=False, lod=3, **AI); K.lathe([(.8, 0), (1.6, 3.4), (1.6, 4.0), (1.0, 4.0), (0, 2.4)], 'gunsteel', g, (324.2, 0, 73.4), (1, 0, 0), sides=10, out=('a', (0, 0, 73.4), (1, 0, 73.4)), lod=2, **AI)
        K.box((274, -2.2, 71.4), (300, 2.2, 77), 'receiver', g, lod=0, **A); K.box((276, 2.2, 66), (286, 8.6, 75.4), 'ammobox', g, lod=0, **A); K.strap([(281, 5, 75.4), (281, 4.4, 77.4), (281, 1.6, 77.6)], 3, .4, 'brass', g, up=(0, .3, 1), lod=0, sides='tlr', **A); K.box((270, -3, 72.8), (274, 3, 75.2), 'black', g, lod=0, **A); K.tube([(290, 0, 71.6), (290, 0, 62), (286, 0, fl - 1)], 1.3, 'gear', g, sides=7, lod=0, caps=False, **A)


def _pods(K):
    """gunship: an open tube truss each side with beam racks and two 32-tube 57-mm pods (muzzle plane x 73.8, axes y 77 / 98.4, z 80.4). The
    two truss stations stand between the portholes and clear of the open door; every strut ends on a bolted pad"""
    p = K.part(seed=100, lines=[dict(ax='x', at=[3, 15, 53, 65], al='v', st='lap', sp=2.6), dict(ax='x', at=[27.6, 29.4, 38.6, 40.4], al='v', st='gap', w=.12, sp=0, cell=False)], soot=[(75, 98.4, 84, 30, 19, 1.25)], drip=[(28, 88, 14, 5, .6), (40, 88, 16, 4, .5), (12, 86, 12, 5, .4)], wear=[(34, 98.4, 90, 11, .5), (74, 98.4, 80, 12, .62), (22, 100, 70, 16, .35), (56, 92, 74, 12, .4)], bars=[dict(ax='x', c=(9,), s=(.8,), col=(.55, .45, .14))])
    A = dict(atlas='int'); AM = dict(atlas='int', mirror=True); m0 = K.mark(); c = np.array([0, 98.4, 80.4]); ax = ('a', c, c + [1, 0, 0]); r = 8.9
    K.keep['pod'] = K.lathe([(3.8, -8.5), (8.1, -4.6), (9.5, 7), (9.5, 72.9), (9.25, 73.7), (8.75, 73.75), (8.6, 72.6)], 'podpaint', p, c, (1, 0, 0), sides=22, out=ax, crease=60, dens=1.54)['chart']; K.keep['tubes'] = K.lathe([(8.62, 72.7), (0, 72.7)], 'tubes', p, c, (1, 0, 0), sides=22, out=(1, 0, 0), wh=(2 * r, 2 * r), dens=2.2)['chart'];      # the muzzle plate sits back behind a rolled rim
    it = K.items[-1]; Q = it['P'] - c; it['T'] = np.stack([Q[..., 1] / (2 * r) + .5, Q[..., 2] / (2 * r) + .5], -1)
    K.lathe([(3.8, -8.5), (0, -6.2)], 'soot', p, c, (1, 0, 0), sides=11, out=(-1, 0, 0), lod=0)
    # beam rack over the pod: rounded beam, lugs, four sway braces with pads, plug lead
    K.prism([(17, 91.6), (19, 90.4), (49, 90.4), (51, 91.6), (51, 93.6), (17, 93.6)], 96.5, 100.3, 'rackpaint', p, lod=2, **A)
    for x in (28.5, 39.5): K.box((x - .9, 97.7, 89.2), (x + .9, 99.1, 90.6), 'steel', p, skip='-z+z', lod=0, **A)
    for x in (22, 46):
        for s in (-1, 1):                                          # a tapered arm, a screw through its end and the round pad lying on the pod
            t = np.radians(90 - 42 * s); d = np.array([0, np.cos(t), np.sin(t)]); f = c + [x, 0, 0] + d * 9.45; K.strap([(x, 98.4 + s * 1.7, 92.7), f + d * 1.7 + [0, s * .7, 0]], [2.1, 1.3], .7, 'rackpaint', p, up=(0, s, 1.2), lod=0, sides='tlr', **A)
            K.lathe([(1.2, 0), (1.0, .5), (.3, .55)], 'steel', p, f, d, sides=6, out=('c', f - d), lod=0, crease=30, **A); K.tube([f + d * .4, f + d * 2.6], .42, 'steel', p, sides=3, lod=0, caps=False, **A)
    K.tube([(33, 98.4, 90.5), (31, 99.6, 90.4), (25, 100, 89.6)], .32, 'wire', p, sides=4, lod=0, caps=False, **A)
    K.inst(m0, [(None, (0, 0, 0)), (None, (0, -21.4, 0)), (np.diag([1., -1, 1]), (0, 0, 0)), (np.diag([1., -1, 1]), (0, 21.4, 0))])
    r = K.part(seed=101, wear=[(18, 80, 95, 30, .5)]); XS = (3.5, 32.5)
    def pad(x, z, dz=0):
        """a doubler that follows the skin (its bolts are painted), a lug for the strut"""
        y = side_y(z); zz = z + np.array([-3.1, 0, 3.1]); n = np.stack([0 * zz, 2 + 0 * zz, side_y(zz - 1) - side_y(zz + 1)], 1); n /= np.linalg.norm(n, axis=1, keepdims=True); q = np.stack([np.full(3, float(x)), side_y(zz), zz], 1)
        K.strap(q - n * .25, 6.6, .75, 'padplate', r, up=n, lod=1, sides='tlr', ends=True, **AM); lug = [q[1] + n[1] * .3, q[1] + n[1] * 2.4]; K.strap(lug, 2.0, 1.5, 'rackpaint', r, up=(0, -n[1][2], n[1][1]), lod=0, sides='tlr', ends=False, **AM); it = K.items[-3:]; [t.update(P=t['P'] - np.array([0, -n[1][2], n[1][1]]) * .75) for t in it]; e = it[0]['P'][-1]; K.grid(np.stack([e, e - np.array([0, -n[1][2], n[1][1]]) * 1.5]), 'rackpaint', r, out=n[1], lod=0, **AM)
        return y + 1.8
    for x in XS:
        y0 = pad(x, 95.6); K.tube([(x, y0, 95.6), (x, 108.9, 95.6)], 1.8, 'rackpaint', r, sides=7, caps=False, lod=3, **AM); y1 = pad(x, 118); K.tube([(x, y1, 118), (x, 87.5, 96.8)], 1.25, 'rackpaint', r, sides=7, lod=2, caps=False, **AM)
        for y in (87.5,): K.box((x - 1.3, y - 1.8, 94), (x + 1.3, y + 1.8, 98.4), 'rackpaint', r, lod=0, **AM)
    y1 = pad(XS[1], 72); K.tube([(XS[1], y1, 72), (XS[1], 68, 94.6)], 1.1, 'rackpaint', r, sides=6, lod=1, caps=False, **AM); K.tube([(XS[0], 49, 95.6), (XS[1], 86, 95.6)], .95, 'rackpaint', r, sides=6, lod=1, caps=False, **AM)
    for y in (77, 98.4): K.box((1.2, y - 1.5, 93.6), (52, y + 1.5, 95.5), 'rackpaint', r, bev=.35, lod=2, **AM)      # longerons that carry the racks forward to the pods' lugs
    K.tube([(1, 108.3, 95.6), (47.5, 108.3, 95.6), (50.2, 107.6, 95.5), (51.7, 106, 95.3), (52.2, 103.8, 95.1), (52.2, 98.6, 94.6)], 1.5, 'rackpaint', r, sides=8, lod=2, **AM); K.box((30.7, 106.4, 93.9), (34.3, 109.9, 97.3), 'rackpaint', r, lod=0, **AM); K.box((1.7, 106.4, 93.9), (5.3, 109.9, 97.3), 'rackpaint', r, lod=0, **AM)
    K.tube([(3.5, 46.9, 99.7), (3.5, 49.6, 98.5), (3.5, 52, 97.65), (3.5, 72.4, 97.65), (4.7, 74.2, 97.1), (5.9, 75.0, 95.6), (7.2, 75.15, 94.1), (31, 75.15, 94.1), (33.2, 74.7, 93.6), (34, 75.3, 92.2)], .32, 'wire', r, sides=3, lod=0, caps=False, **AM)      # the pods' lead lies on the strut, then along the longeron to the rack's plug
    for y in (54, 71.6): K.strap([(3.05, y, 96.9), (3.05, y, 98.05), (3.95, y, 98.05), (3.95, y, 96.9)], 1.0, .1, 'steel', r, up=[(-1, 0, 0), (-1, 0, 1), (1, 0, 1), (1, 0, 0)], sides='t', ends=False, lod=0, **AM)


def _marks(K):
    """decals: a plain red star on the boom, a two-digit number on the nose (invented, no unit)"""
    def patch(img, f, a0, a1, z0, z1, s, n=4):
        """image on the skin between x a0..a1 and heights z0..z1, reading left to right from outside"""
        P = np.array([[f(x, z) for z in np.linspace(z0, z1, n)] for x in (a0, a1)]) * [1, s, 1]; o = P[-1, 0] if s > 0 else P[0, 0]; o = np.array([a1 if s > 0 else a0, o[1], z0])
        part = K.part(seed=111, decal_o=o, decal_u=np.array([-1. if s > 0 else 1., 0, 0]), decal_v=np.array([0, 0, 1.]), decal_s=np.array([a1 - a0, z1 - z0], float)); K.grid(P, 'decal', part, out=(0, s, 0), atlas='decal', decal=img, lod=2, wh=(a1 - a0, z1 - z0))
    def nose(x, z): xn = float(curve(XN, np.array([float(z)]))[0, 0]); return nose_z(np.degrees(np.arcsin(((x - BULK) / (xn - BULK)) ** 1.15)), float(z), .2)
    cab = lambda o: (lambda x, z: (x, side_y(z, .2 + o), z)); tank = lambda x, z: (x, 49.25 + 9.4 * (1 - (abs(z - 65) / 19.5) ** 2.5) ** .4, z)
    # worn service stencils: canopy release, lamp, step, jacking points, fuel filler, hot exhaust, tail rotor
    for img, f, x, z, w, h, ss in (('st0', nose, 207, 73.6, 6.4, 4.2, (1, -1)), ('st4', cab(0), 171, 92.0, 7, 3.2, (1, -1)), ('st2', cab(0), 159.5, 43.8, 5.2, 4, (1,)), ('st3', cab(0), 171, 45.4, 4, 4, (1, -1)), ('st3', cab(0), 88, 45.4, 4, 4, (-1,)), ('st1', tank, -70.5, 73.5, 5.6, 4.2, (1, -1)), ('st5', cab(2.2), 58, 82.4, 9, 3.0, (1,)), ('st1', cab(0), 22, 114.6, 5.6, 4.2, (1, -1))):
        for s in ss: patch(img, f, x, x + w, z, z + h, s, 3); K.items[-1]['lod'] = 1
    def boom(x, z): k = curve(TAIL, np.array([x]))[0]; h = (z - k[3]) / ((k[2] - k[3]) if z > k[3] else (k[3] - k[1])); return (x, k[0] * np.sqrt(max(1 - h * h, 0)) + .30, z)
    for s in (1, -1): patch('st4', boom, -430, -422.5, 121, 124.6, s, 3); K.items[-1]['lod'] = 1
    for s in (1, -1):
        patch('star', boom, -391, -373, 112, 130, s, 9); K.items[-1]['lod'] = 1; it = dict(K.items[-1], P=K.items[-1]['P'] + [0, .9 * s, 0], minlod=2, lod=3); K.items.append(it);      # farther off the coarser booms
        patch('num', lambda x, z: (x, side_y(z, .25), z), 160, 184, 50, 66, s)


def _far(K):
    """LOD3 (beyond 110 m, under 1000 triangles) is picked by hand from LOD0's own rows and columns: a closed hull with a dark glass band and
    door, solid wheels, round-looking intakes. K.keep holds the grids it is made of"""
    for it in K.items: it['lod'] = min(it['lod'], 2)
    disc = K.keep['disc']; far = dict(minlod=3, join=True)
    def sub(it, I, J, mask=None, dark=False):
        P, T = it['P'], it['T']; I, J = list(I), list(J); g = K.grid(P[I][:, J], None, it['part'], T=np.full((len(I), len(J), 2), .5) if dark else T[I][:, J], chart=disc if dark else it['chart'], mask=mask, mask_low=mask, sg=it['sg'], crease=80, mirror=it.get('mirror', False), hard_i=range(len(I)), hard_j=range(len(J)), minlod=3); g['flip'] = it['flip']; return g
    cap = lambda r, it: K.raw(r[:-1], [(0, i, i + 1) for i in range(1, len(r) - 2)], np.full((len(r) - 1, 2), it['T'].reshape(-1, 2).mean(0)), None, it['part'], None, chart=it['chart'], out=(1, 0, 0) if it is K.keep['mouth'] else (-.8, .6, 0), mirror=True, minlod=3)
    k = K.keep; J = [0, 2, 4, 5, 7, 8, 11, 13, 15, 18]; cell = lambda n, m, *b: np.array([[any(a <= i < c and d <= j < e for a, c, d, e in b) for j in range(m)] for i in range(n)])
    for s in (1, -1):
        G = {q: dict(g, flip=k['flip'][s]) for q, g in k['cabin'][s].items()}; e = [0, k['few'][-1]]; I = k['few'] if s > 0 else e; m = ~cell(3, 5, (1, 2, 0, 5)) if s > 0 else None; sub(G['belly'], e, [0, 2, 4]); sub(G['roof'], e, [0, 2, 4, 7]); sub(G['side'], I, [0, 1, 3, 4, 6, 7] if s > 0 else [0, 1, 3, 4, 7], m)
        if s > 0: sub(dict(k['over'], flip=k['flip'][s]), [0, -1], [0, 1]); g = sub(G['side'], I[1:3], [0, 1, 3, 4, 6], None, True); g['chart'] = k['fardoor']; g['T'] = np.stack([np.tile([[0.], [1.]], (1, 5)), np.tile((g['P'][:1, :, 2] - FLOOR) / (DOOR[3] - FLOOR), (2, 1))], -1)      # the open door shows the lit hold, not a black hole
    z = np.array([DOOR[2], 52, 64, 75, 86.5, 97, DOOR[3]]); q = side_y(z); K.grid(np.stack([np.stack([np.full(7, x), q - 2.2, z], 1) for x in DOOR[:2]]), None, k['gearpart'], T=np.stack([np.tile([[0.], [1.]], (1, 7)), np.tile((z - FLOOR) / (DOOR[3] - FLOOR), (2, 1))], -1), chart=k['fardoor'], out=(0, 1, 0), hard_j=range(7), lod=2, minlod=2)      # LOD2 closes the doorway behind its jambs with the same picture
    G = k['nose']; m = cell(5, 9, (1, 5, 5, 7), (2, 5, 3, 4)); I = [0, 1, 4, 6, 8, 11]; sub(G, I, J, ~m)
    for i, j in (([1, 4], [8, 11, 13]), ([4, 6], [8, 11, 13]), ([6, 8, 11], [8, 11, 13]), ([4, 6], [5, 7]), ([6, 8, 11], [5, 7])): g = sub(G, i, j, None, True); g['chart'] = k['farnose']; g['T'] = _unit_uv(g['P'])
    n = len(k['clam']['P']) - 1; sub(k['clam'], [0, 4, 6, n], J); J2 = [0, 3, 5, 7, 11]; g = sub(k['boom'], [0, 2, 4], J2); g['P'][0, :, 0] += 14      # it runs on inside the doors: no gap where their outlines differ
   
    sub(k['hump'], [0, 3, 6, 9, 11], [0, 4, 6, 8, 9]); n = len(k['nac']['P']) - 1; R = lambda n, s: np.round(np.linspace(0, n, s + 1)).astype(int); sub(k['nac'], R(n, 6), [1, 3, 6]); sub(k['bed'], [0, 2, 5, 8, 11], [0, 3]); r = k['nac']['P'][R(n, 6), 6]; cap(r, k['mouth'])
    n = len(k['pipe']['P']) - 1; sub(k['pipe'], R(n, 6), [0, 4]); cap(k['pipe']['P'][R(n, 6), 4], k['pipeend']); sub(k['fin'], [0, 6, 11, 13], J2); n = len(k['stab']['P']) - 1; sub(k['stab'], [0, n // 2, n], [0, 3])
    for t in k['tank']: sub(t, [0, 3, 6, 9], [0, t['P'].shape[1] // 3, t['P'].shape[1] - 1 - t['P'].shape[1] // 3, t['P'].shape[1] - 1])
    for c, r, w, n, ch in k['wheels']:
        t = np.linspace(0, 2 * np.pi, n + 1); q = lambda y, f=1.0: np.stack([c[0] + r * f * np.cos(t), np.full(n + 1, c[1] + y), np.maximum(c[2] + r * f * np.sin(t), .32)], 1); K.grid(np.stack([q(-w / 2), q(w / 2)], 1), None, k['gearpart'], chart=ch['t'], T=np.stack([np.repeat(t[:, None] / 2 / np.pi, 2, 1), np.tile([.15, .85], (n + 1, 1))], -1), out=('a', c, np.array(c) + [0, 1, 0]), mirror=True, crease=80, hard_i=range(n + 1), **far)
        for s in (1, -1): p = q(s * w / 2)[:-1]; F = [(0, i, i + 1) for i in range(1, n - 1)]; K.raw(p, F, np.tile([.5, .10], (n, 1)), None, k['gearpart'], None, chart=ch['t'], out=(0, s, 0), mirror=True, minlod=3); e = np.array([(1, 0), (0, 1), (-1, 0), (0, -1)]); (s > 0 or c[0] < 0) and K.raw(np.column_stack([c[0] + .64 * r * e[:, 0], np.full(4, c[1] + s * (w / 2 + .3)), c[2] + .64 * r * e[:, 1]]), [(0, 1, 2), (0, 2, 3)], e * .5 + .5, None, k['gearpart'], None, chart=ch['rim'], out=(0, s, 0), mirror=True, minlod=3)
    for p0, p1, r, mi in (((-41, 47, 105), (-49, 84, 17), 2.6, True), ((-16, 33, 36.6), (-49, 82, 16), 2.0, True), ((-74, 33, 36.6), (-49, 82, 16), 2.0, True), ((240.4, 0, 40), (246, 0, 11.7), 2.8, False)): K.tube([p0, p1], r, None, k['gearpart'], sides=4, caps=False, chart=k['strut'], mirror=mi, minlod=3)
    for x, z, r, ss in [(w, WINZ, WINR, (1, -1) if w != 64 else (-1,)) for w in WINS] + [(127.0, WINZ, WINR, (-1,)), (64.0, WINZ, WINR, (1,)), (-160.0, WINZ, 7.6, (1, -1))]:
        for s in ss: y = side_y(z) + (.5 if x > -150 else -1.6); K.raw([(x + r * a, s * (y - abs(b) * .5), z + r * b) for a, b in ((-1, 0), (-.5, -.87), (.5, -.87), (1, 0), (.5, .87), (-.5, .87))], [(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 5)], np.full((6, 2), .5), None, k['gearpart'], None, chart=disc, out=(0, s, 0), minlod=3)
    K.tube([(MASTX, 0, 156), (MASTX, 0, 166)], 7, None, k['gearpart'], sides=5, caps=False, chart=k['strut'], minlod=3); c = _first(K, 'skinplain'); K.strap([(-321, 0, 94), (-283, 0, 94)], 17, 9, None, k['gearpart'], sides='blr', ends=False, share=dict(b=c, l=c, r=c), minlod=3)      # mast stub under the rotor, doppler box
    if 'pod' in k:
        for y in (77, 98.4):
            t = np.linspace(0, 2 * np.pi, 6); c = np.array([0, y, 80.4]); q = lambda x, r: np.stack([np.full(6, x), c[1] + r * np.cos(t), c[2] + r * np.sin(t)], 1); K.grid(np.stack([q(-8, 4), q(4, 9.4), q(73.8, 9.4)], 1), None, k['gearpart'], chart=k['pod'], T=np.stack([np.repeat(t[:, None] / 2 / np.pi, 3, 1), np.tile([0, .15, 1], (6, 1))], -1), out=('a', c, c + [1, 0, 0]), mirror=True, crease=80, hard_i=range(6), hard_j=range(3), **far)
            K.raw(q(73.8, 9.4)[:-1], [(0, i, i + 1) for i in range(1, 4)], np.stack([np.cos(t[:-1]) * .5 + .5, np.sin(t[:-1]) * .5 + .5], 1), None, k['gearpart'], None, chart=k['tubes'], out=(1, 0, 0), mirror=True, minlod=3)
        for x in (18,): K.strap([(x, 46, 95), (x, 109, 95)], 5, 3.4, None, k['gearpart'], sides='tb', ends=False, share=dict(t=k['strut'], b=k['strut']), mirror=True, minlod=3)
        K.tube([(302, 0, 73.8), (328, 0, 73.4)], 1.5, None, k['gearpart'], sides=3, caps=False, chart=k['strut'], minlod=3)


def _split_lr(K):
    """charts marked lr get a second copy for the right side, so that the camouflage is no mirror image where both sides show at once"""
    for c, ch in list(enumerate(K.charts)):
        if not ch.get('lr'): continue
        c2 = None
        for it in [i for i in K.items if i['chart'] == c]:
            q = 'P' if 'P' in it else 'V'
            if not it['mirror'] and it[q][..., 1].mean() > -1: continue
            if c2 is None: K.charts.append(dict(ch)); c2 = len(K.charts) - 1
            if it['mirror']: it['mirror'] = False; it = dict(it, **{q: it[q] * [1, -1, 1]}, **(dict(flip=not it['flip']) if q == 'P' else dict(F=it['F'][:, ::-1]))); K.items.append(it)
            it['chart'] = c2


def body(gun=False):
    K = Kit(); K.keep = {}; n = 16 if gun else 24; g = _skin(K, n); K.parts[g[0]]['bench'] = not gun; _door(K, *g, n); _tanks(K, gun); a = len(K.charts); _cowl(K); _tail(K); [c.setdefault('atlas', 'aft') for c in K.charts[a:]]; _gear(K, gun); _outside(K); _cabin(K, gun); _gun(K, lean=gun); _cockpit(K, gun); _marks(K)
    if gun: _pods(K)
    for it in K.items: it['crease'] = 78 if it['crease'] == 50 else it['crease']      # thin tubes of 5 to 8 sides shade round; their ends stay sharp
    _far(K); _split_lr(K); return K


# ---------------------------------------------------------------- occlusion
class Occ:
    """voxel occlusion of the whole model (glass left out). bake.py's own samples big triangles too coarsely (rings on tanks and pods) and
    half a cell off (one side darker than the other), and knows only the parts of one atlas"""
    SC = (2.5, 5, 10, 20)

    def __init__(self, m, boxes):
        mats = np.array([c['mat'] for c in m.charts], object)[m.FC]; F = m.F[(mats != 'glass') & (mats != 'decal')]; self.v = [self._vol(m.V[F], np.asarray(lo, float), np.asarray(hi, float), r) for lo, hi, r in boxes]

    def _vol(self, T, lo, hi, r):
        from scipy.ndimage import gaussian_filter
        T = T[((T.max(1) > lo) & (T.min(1) < hi)).all(1)]; dim = np.ceil((hi - lo) / r).astype(int); occ = np.zeros(dim, np.float32); e = np.linalg.norm(T - np.roll(T, 1, 1), axis=2).max(1); n = np.clip(np.ceil(e / (.7 * r)).astype(int), 1, 500)
        for k in np.unique(n):
            g = np.arange(k + 1) / k; u, v = np.meshgrid(g, g); s = u + v <= 1.0001; u, v = u[s], v[s]
            for t in np.array_split(T[n == k], max(1, int((n == k).sum() * len(u) / 4e6))):
                i = np.floor((t[:, None, 0] + (t[:, 1] - t[:, 0])[:, None] * u[None, :, None] + (t[:, 2] - t[:, 0])[:, None] * v[None, :, None] - lo).reshape(-1, 3) / r).astype(int); i = i[((i >= 0) & (i < dim)).all(1)]; occ[i[:, 0], i[:, 1], i[:, 2]] = 1
        return lo, hi, r, [gaussian_filter(occ, max(s / 2, .9 * r) / r, mode='nearest').astype(np.float32) for s in self.SC]

    def _at(self, P, N, vol):
        from scipy.ndimage import map_coordinates
        lo, _, r, B = vol; o = w = 0
        for k, (s, b) in enumerate(zip(self.SC, B)): q = 1 / (1 + .3 * k); o = o + q * np.clip(map_coordinates(b, ((P + N * (s + .5) - lo) / r - .5).T, order=1, mode='nearest') * 2.0, 0, 1); w += q
        return 1 - o / w

    def __call__(self, P, N):
        out = np.full(len(P), -1.); f = np.array([1, -1, 1.])
        for vol in self.v[::-1]:                                   # the fine box wins where it reaches
            s = ((P > vol[0] + 4) & (P < vol[1] - 4)).all(1) & (out < 0) if vol is not self.v[0] else out < 0
            if s.any(): out[s] = np.maximum(self._at(P[s], N[s], vol), self._at(P[s] * f, N[s] * f, vol))
        return out.astype(np.float32)


# ---------------------------------------------------------------- materials
GREEN, GREEN2, TAN, BELLY = _c(.262, .300, .195), _c(.205, .240, .155), _c(.385, .345, .225), _c(.47, .545, .56)
nz = M.nz


class Marks:
    """what the parts' lists draw on the skin: seams, flush rivets, hatches with hinges, latches and louvres, painted bars"""
    def __init__(self, c):
        n = c.n; z = lambda: np.zeros(n, np.float32); self.h, self.groove, self.rivet, self.lite, self.lat = z(), z(), z(), z(), z(); self.bar, self.ring = z(), z(); self.barc = np.zeros((n, 3), np.float32); pid = np.zeros(n, np.int64); u, v, _, _ = M.uv(c); v = v + np.array([q.get('v0', 0.) for q in c.chart_info])[c.chart]
        aa_ = .72 / (c.d * np.array([q.get('k', 1.) for q in c.chart_info])[c.chart])      # half the soft edge of a line: under .7 texel slanted seams break into a zip
        for p in np.unique(c.part):
            pt = c.parts[p]; Ls, H, bars = pt.get('lines', ()), pt.get('hatches', ()), pt.get('bars', ())
            if not (Ls or H or bars): continue
            s = np.nonzero(c.part == p)[0]; q = c.P[s]; C = dict(x=q[:, 0], y=q[:, 1], z=q[:, 2], a=np.abs(q[:, 1]), u=u[s], v=v[s], r=np.hypot(q[:, 1], q[:, 2])); aa = aa_[s]
            def rng(d):
                m = np.ones(len(s), bool)
                for ax, lo, hi in d.get('rng', ()): m &= (C[ax] > lo) & (C[ax] < hi)
                return m
            for ln in Ls:
                x = C[ln['ax']]; at = np.sort(np.asarray(ln['at'], float)); m = rng(ln); st = ln.get('st', 'lap'); i = np.abs(x[:, None] - at).argmin(1) if len(at) < 12 else np.clip(np.searchsorted((at[1:] + at[:-1]) / 2, x), 0, len(at) - 1); d = x - at[i]
                if st != 'rivet':
                    w = ln.get('w', .07 if st == 'lap' else .14); g = np.clip((w + aa - np.abs(d)) / (2 * aa), 0, 1) * m; self.groove[s] = np.maximum(self.groove[s], g * (.62 if st == 'lap' else 1)); self.h[s] -= g * (.03 if st == 'lap' else .10); self.lite[s] = np.maximum(self.lite[s], np.clip((w + aa - np.abs(d - w - 1.6 * aa)) / (2 * aa), 0, 1) * m * .5)
                if ln.get('cell', st != 'rivet'): pid[s] = np.where(m, pid[s] * 131 + np.searchsorted(at, x) + 7, pid[s])
                sp = ln.get('sp', 2.4)
                if sp and 'al' in ln:
                    dome = ln.get('dome', 0); al = C[ln['al']]; ra = (al / sp + .5) % 1 * sp - sp / 2; r = ln.get('r', .36 if dome else .24)
                    for off in ln.get('off', (1.1,) if st != 'rivet' else (0.,)):
                        for o in ({off, -off} if ln.get('both', True) else {off}): b = np.clip((r + aa - np.hypot(d - o, ra)) / (2 * aa), 0, 1) * m; self.rivet[s] = np.maximum(self.rivet[s], b * (1 if dome else .62)); self.h[s] += b * (.07 if dome else .018)
                if ln.get('q'): k = np.clip(np.searchsorted(at, x), 1, len(at) - 1); t = np.clip((x - at[k - 1]) / np.maximum(at[k] - at[k - 1], 1e-3), 0, 1); self.h[s] += ln['q'] * np.sin(np.pi * t) * m
            for t in H:
                a, b = C[t['ax'][0]] - t['c'][0], C[t['ax'][1]] - t['c'][1]; m = rng(t); hw, hh = t['s']; r = min(t.get('r', 1.2), hw, hh); dx, dy = np.abs(a) - hw + r, np.abs(b) - hh + r; sd = np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)) + np.minimum(np.maximum(dx, dy), 0) - r
                w = t.get('w', .10); g = np.clip((w + aa - np.abs(sd)) / (2 * aa), 0, 1) * m; self.groove[s] = np.maximum(self.groove[s], g * .9); self.h[s] -= g * .08; self.lite[s] = np.maximum(self.lite[s], np.clip((w + aa - np.abs(sd - w - 1.6 * aa)) / (2 * aa), 0, 1) * m * (b < 0) * .7)
                pid[s] = np.where((sd < 0) & m, 991 + int(abs(t['c'][0] * 7 + t['c'][1] * 13)), pid[s]); sp = t.get('sp', 3.0)
                if sp: e = np.where(dx > dy, b, a); ra = (e / sp + .5) % 1 * sp - sp / 2; k = np.clip((.26 + aa - np.hypot(sd + .9, ra)) / (2 * aa), 0, 1) * m; self.rivet[s] = np.maximum(self.rivet[s], k * .7); self.h[s] += .015 * k
                rect = lambda x0, y0, w_, h_: np.clip((np.minimum(w_ - np.abs(a - x0), h_ - np.abs(b - y0)) + aa) / (2 * aa), 0, 1) * m
                sx, sy = dict(l=(-1, 0), r=(1, 0), t=(0, 1), b=(0, -1)).get(t.get('hinge', 'l'))
                if 'hinge' in t:
                    for k in (-.55, .55): x0, y0 = (sx * hw, k * hh) if sx else (k * hw, sy * hh); f = rect(x0, y0, *((.55, 1.3) if sx else (1.3, .55))); self.lat[s] = np.maximum(self.lat[s], f * .55); self.h[s] += .12 * f; self.groove[s] = np.maximum(self.groove[s], np.maximum(rect(x0, y0, *((.8, 1.55) if sx else (1.55, .8))) - f, 0) * .5)
                for k in np.linspace(-.5, .5, t.get('latch', 0)) if t.get('latch', 0) > 1 else [0.] * t.get('latch', 0): x0, y0 = (-sx * (hw - 1.5), k * hh) if sx else (k * hw, -sy * (hh - 1.5)); f = rect(x0, y0, *((.42, .85) if sx else (.85, .42))); self.lat[s] = np.maximum(self.lat[s], f); self.h[s] += .06 * f; self.groove[s] = np.maximum(self.groove[s], np.maximum(rect(x0, y0, *((.62, 1.05) if sx else (1.05, .62))) - f, 0) * .8)
                if t.get('louv'): k = t['louv']; hh_ = hh * .62; y = (b + hh_) / (2 * hh_) * k; f = np.clip((hw * .66 - np.abs(a)) / .3, 0, 1) * (np.abs(b) < hh_) * m; fr = y % 1; self.h[s] += .30 * f * np.where(fr < .72, fr / .72, 0); self.groove[s] = np.maximum(self.groove[s], f * smoothstep(.70, .80, fr))
            for x0, v0, r0 in pt.get('rings', ()):
                a, b = C['x'] - x0, C['v'] - v0; rr = np.hypot(a, b) - r0; i = np.nonzero(rr < 2.4)[0]
                if not len(i): continue
                rr, th, A_ = rr[i], np.arctan2(b[i], a[i]), aa[i]; f = np.clip((1.35 + A_ - rr) / (2 * A_), 0, 1); e = np.clip((.10 + A_ - np.abs(rr - 1.42)) / (2 * A_), 0, 1); k = np.clip((.20 + A_ - np.hypot(rr - .72, ((th * 9 / np.pi + .5) % 1 - .5) * np.pi / 9 * (r0 + .7))) / (2 * A_), 0, 1); g_ = s[i]
                self.ring[g_] = np.maximum(self.ring[g_], f); self.h[g_] = self.h[g_] * (1 - f) + .22 * f * smoothstep(1.4, .9, rr) + .05 * k; self.groove[g_] = np.maximum(self.groove[g_] * (1 - f), e * .9); self.rivet[g_] = np.maximum(self.rivet[g_] * (1 - f), k)
            for t in bars:
                m = rng(t); d = np.max([np.abs(C[ax] - o) - w for ax, o, w in zip(t['ax'], t['c'], t['s'])], 0); f = np.clip((aa - d) / (2 * aa), 0, 1) * m
                if 'dash' in t: f = f * ((C[t['ax'][0]] / t['dash']) % 1 > .32) * (hash01(np.floor(C[t['ax'][0]] / t['dash']).astype(int), 5) > .18)
                self.bar[s] = np.maximum(self.bar[s], f); self.barc[s] = np.where(f[:, None] > 0, np.array(t['col'], np.float32), self.barc[s])
        self.pid = pid; self.tone = hash01(pid, 5).astype(np.float32)


def _drips(c):
    """oil and rain that ran down the side from (x, height): length, width, amount; each breaks into a few thin trickles"""
    out = np.zeros(c.n, np.float32); P = np.stack([c.P[:, 0], np.abs(c.P[:, 1]), c.P[:, 2]], 1)
    for p in np.unique(c.part):
        for x, z, l, w, k in c.parts[p].get('drip', ()):
            s = np.nonzero((c.part == p) & (np.abs(P[:, 0] - x) < w * 1.4) & (P[:, 2] < z + 1) & (P[:, 2] > z - l))[0]
            if not len(s): continue
            q = P[s]; t = (z - q[:, 2]) / l; e = np.abs(q[:, 0] - x + .06 * w * np.sin(q[:, 2] * .21)) / w; n = nz(q, (.75, .01, .03), 3, 24) * .7 + .5 * nz(q, (.28, .01, .02), 2, 25); out[s] = np.maximum(out[s], k * smoothstep(1.0, .3, e) * smoothstep(-.02, .03, t) * (1 - smoothstep(.2, 1, t + .25 * n)) * smoothstep(-.55, .55, n))
    return out


def coat(c, base, rough=.58, wear=1.0, dirt=1.0, mud=0.0, mudz=0.0, fade=.35, streak=1.0, chip=_c(.55, .56, .55), metalwear=.7, tone=.09, tint=.22, scuff=0.0, sheen=0.0, field=0.0):
    """service paint: flush rivets as dirt dots, thin seams, rain streaks, sun fade, chips where hands and boots go, a thin soot film.
    field: a year outdoors (the hull only): chalked areas, a few repainted panels, dust from the pad up to the windows, trickles of oil"""
    P, N = np.stack([c.P[:, 0], np.abs(c.P[:, 1]), c.P[:, 2]], 1), c.N; F = Marks(c); n1, n2, n3 = nz(P, .02, 4, 11), nz(P, .16, 4, 12), nz(P, .9, 3, 13); up = np.clip(N[:, 2], 0, 1); side = 1 - np.abs(N[:, 2]); g, rv = F.groove, F.rivet
    col = np.broadcast_to(np.asarray(base, np.float32), (c.n, 3)) * (1 - tone / 2 + tone * F.tone[:, None]); col = mix(col, col * 1.12 + .03, fade * (.3 + .7 * up) * np.clip(.55 + n1, 0, 1)); col = col * (1 + .035 * n2 + .03 * n3)[:, None]; r = rough + .05 * n1 + .04 * n2 + .06 * up; met = np.zeros(c.n, np.float32)
    if field:
        L1, L2 = nz(P, (.008, .012, .012), 3, 40), nz(P, .035, 4, 41); grey = col.mean(1, keepdims=True); sun = np.clip(.45 + 1.15 * L1 + .75 * L2, 0, 1) * (.60 + .40 * up); col = col * (1 + (hash01(F.pid, 17)[:, None] - .5) * np.array([.09, .0, -.08], np.float32)); col = mix(col, (col * .62 + grey * .38 * _c(1.03, 1.0, .92)) * 1.20 + .028, .80 * sun * field); r = r + .07 * sun - .03
        gr = nz(P, 2.3, 2, 43); sc = smoothstep(.40, .55, nz(P, (.55, 2.8, 1.1), 3, 44) + .15 * L2); col = col * (1 + .055 * gr * field)[:, None]; col = mix(col, col * 1.16 + .02, sc * .30 * field); r = r + .05 * gr + .05 * sc; h9 = hash01(F.pid, 9); rp = np.array([q.get('rep', 1.) for q in c.parts], np.float32)[c.part]; col = mix(col, col * _c(.83, .88, .90), (h9 > .91) * .75 * field * rp); col = mix(col, col * 1.10 + .012, (h9 < .08) * .7 * field * rp); r = r - .06 * (h9 > .91)
        dz = P[:, 2] + 9 * L2 + 5 * n2; du = (np.clip(smoothstep(80, 36, dz), 0, 1) * (.26 + .30 * smoothstep(-.15, .45, n2 + .6 * L2)) + .20 * up ** 2 * smoothstep(-.1, .5, L2)) * field; col = mix(col, _c(.375, .325, .235), du); r = r + .12 * du
        dr = _drips(c) * field; col = mix(col, col * _c(.30, .25, .20), np.clip(dr * 1.15, 0, .85)); r = r - .2 * dr
    if streak:
        rain = smoothstep(.10, .8, nz(P, (.26, .26, .014), 4, 22) + .25 * nz(P, (1.1, 1.1, .05), 2, 23)) * side ** 1.5; air = smoothstep(.2, .75, nz(P, (.010, .22, .22), 3, 21)); film = np.clip(.26 * rain + .18 * air, 0, .5) * dirt * streak; col = mix(col, col * _c(.62, .57, .48), film); r = r + .10 * film
    col = mix(col, col * _c(.30, .28, .25), np.clip(g * .78, 0, .85)); col = mix(col, col * 1.28 + .02, F.lite * .38); col = mix(col, col * .60, rv * .55); col = mix(col, _c(.36, .37, .34), F.lat * .55); met = met + .35 * F.lat
    if F.ring.any(): col = mix(col, _c(.165, .185, .13) * (1 + .1 * n2[:, None]), F.ring * .8 * (1 - .8 * g) * (1 - .4 * rv))
    if scuff: s = smoothstep(.30, .62, nz(P, (.10, .5, .5), 3, 33) * .6 + .5 * n3) * scuff; col = mix(col, col * 1.22 + .035, s * .5); r = r - .08 * s
    w = M._near(c, 'wear'); k = n3 * .5 + .5 * n2; bare = smoothstep(.52, .60, k + .52 * w) * (w > 0) * wear; ring = smoothstep(.44, .58, k + .52 * w) * (w > 0) * wear; spot = smoothstep(.66, .72, k * .9 + .45 * n1 + .22 * np.clip(g + rv, 0, 1)) * wear * .6
    col = mix(col, mix(M.PRIMER, col, .45), np.clip(ring - bare, 0, 1) * .5); b = np.maximum(bare, spot); col = mix(col, np.asarray(chip) * (.84 + .2 * n2[:, None]), b * .85); met = np.maximum(met, b * metalwear); r = r - .16 * b; col = mix(col, col * 1.10 + .012, smoothstep(.0, .8, w) * .5 * (1 - b))
    P_ = M._plume(c); so = np.clip(P_ * (.72 + .75 * nz(P, (.012, .34, .34), 4, 31) + .15 * n3), 0, 1) * (1 - .35 * g); so = np.where(P_ > .62, np.minimum(so, .82), np.minimum(so, .5)); col = mix(col, _c(.105, .098, .088), so); r = r * (1 - so) + .86 * so; met = met * (1 - so)
    oil = np.clip(M._plume(c, 'oil') * (.5 + 1.2 * nz(P, (.012, .5, .5), 3, 32)), 0, 1); col = mix(col, col * _c(.42, .34, .25), oil * .75); r = r * (1 - oil * .5) + .26 * oil * .5
    if mud:
        z = P[:, 2] - mudz; m = np.clip(smoothstep(mud, mud * .1, z + n2 * mud * .5) * .55 + smoothstep(.34, .60, n3 * .7 + .35 * n2) * smoothstep(mud * 1.7, mud * .4, z) * .7, 0, 1); col = mix(col, mix(_c(.31, .265, .195), _c(.20, .165, .12), n1 + .5), m * .85); r = r * (1 - m) + .88 * m; met = met * (1 - m); F.h += m * (.02 + .03 * n3)
    col = mix(col, F.barc, F.bar * (.80 - .5 * smoothstep(.2, .6, n3))); return dict(color=np.clip(ao_tint(col, c, tint), 0, 1), rough=np.clip(r - sheen, .12, 1), metal=np.clip(met, 0, 1), height=F.h + .006 * n3 - .02 * b)


def _scheme(c):
    """three-tone field camouflage: big sprayed patches with a short overspray edge, pale blue below. Charts with their own right side (lr) leave
    the mirror image above z 108 and in front of the cabin; everything else has |y|"""
    P, N = c.P, c.N; x, z = P[:, 0], P[:, 2]; Q = np.stack([x, np.abs(P[:, 1]), z], 1); lr = np.array([bool(q.get('lr')) for q in c.chart_info])[c.chart]; k = lr * np.maximum(sstep(108, 124, z), sstep(191, 214, x)) * sstep(-121, -95, x)
    S_ = np.stack([x, P[:, 1] * 1.6, z], 1); jit = .030 * nz(Q, .13, 3, 304) + .018 * nz(Q, .9, 2, 305); f = lambda s: nz(Q, (.0105, .0105, .0165), 2, s) + 1.25 * k * nz(S_, (.012, .012, .010), 2, s + 20) + jit
    b = mix(GREEN, GREEN2, smoothstep(.045, .085, f(301))); b = mix(b, TAN, smoothstep(.200, .235, f(302)))
    zk = np.interp(-x, -KEEL[:, 0], KEEL[:, 1]); t = sstep(-400, -440, x); e = smoothstep(-.42, -.60, N[:, 2] + .05 * nz(P, .05, 3, 303)) * (z < 130); e2 = smoothstep(.30, .20, (z - zk) / 27 + .04 * nz(P, .05, 3, 303)) * sstep(-536, -505, x); return mix(b, BELLY, e * (1 - t) + e2 * t)      # on the tail the blue goes by height over the keel, so that it runs on into the fin


def webbing(c, base=_c(.36, .345, .265)):
    """belt: fine ribs along it, two woven edge lines, box stitching near the ends, grease where hands go"""
    u, v, w, h = M.uv(c); lng = w > h; a, b, W_, L_ = np.where(lng, u, v), np.where(lng, v, u), np.minimum(w, h), np.maximum(w, h); rib = np.cos(b * 2 * np.pi / .26); n, f = nz(c.P, .3, 3, 71), nz(c.P, 2.2, 2, 72); e = smoothstep(.10, .05, np.abs(np.minimum(b, W_ - b) - .26)); z = np.minimum(a, L_ - a)
    st = smoothstep(.07, .03, np.minimum(np.abs(z - 2.0), np.abs(np.minimum(b, W_ - b) - .42))) * (z < 2.05) * (np.cos(a * 22) > -.3) * (L_ > 6); col = np.broadcast_to(base, (c.n, 3)) * (1 + .05 * rib + .10 * n + .06 * f)[:, None]; col = mix(col, col * .62, e * .6); col = mix(col, col * .5, smoothstep(.15, .6, n + .3 * f) * .45); col = mix(col, _c(.62, .60, .50), st * .7)
    return dict(color=np.clip(ao_tint(col, c, .4), 0, 1), rough=.9 + 0 * n, metal=0 * n, height=.012 * rib - .02 * e)


def strip(c, base, sp=3.0, rub=0.0, seat=.5):
    """a window frame: u along it, v across; a screw every sp units, a rubber lip on the glass side (first `rub` of the width)"""
    o = coat(c, base, rough=.55, streak=0, tone=0, wear=.7, fade=.2); u, v, w, h = M.uv(c); aa = .5 / c.d; d = np.hypot((u / sp + .5) % 1 * sp - sp / 2, v - h * seat); k = np.clip((.20 + aa - d) / (2 * aa), 0, 1); o['color'] = mix(o['color'], o['color'] * .55, np.clip((.29 + aa - d) / (2 * aa), 0, 1) - k); o['color'] = mix(o['color'], _c(.42, .42, .40), k * .6); o['metal'] = o['metal'] + .4 * k; o['height'] = o['height'] + .05 * k
    if rub: r = v < h * rub; o['color'][r] = _c(.055, .055, .052); o['rough'][r] = .8; o['metal'][r] = 0
    return o


def glass(c):
    """acrylic, clean where it is looked through: fine scratches, a film of dust along the edge and in the lower corners. Opacity is in the metal channel"""
    P = c.P; u, v, w, h = M.uv(c); e = np.maximum(np.abs(u / w - .5), np.abs(v / h - .5)) * 2; e = np.where(np.abs(w - h) < 1.5, np.hypot(u / w - .5, v / h - .5) * 2.35, e); n, f = nz(P, .25, 4, 41), nz(P, 2.4, 2, 42); d = np.clip(smoothstep(.80, 1.02, e + .10 * n + .06 * (v < h * .3)) * .75 + smoothstep(.42, .7, f) * .06, 0, 1)
    return dict(color=mix(_c(.19, .245, .25), _c(.42, .40, .33), d), rough=.05 + .4 * d + .02 * np.abs(f), metal=np.clip(.13 + .30 * d, 0, 1), height=.0015 * n)


def shaders(occ=None):
    C = _c; H = dict(mud=26.0, mudz=10.0); ones = lambda c, k: np.full(c.n, k)
    def tubes(c):
        """launch tubes seen from the front: 32 in four rings, dark inside with a lit far wall and a bright worn rim"""
        u, v, w, h = M.uv(c); x, y = (u / w - .5) * 17.8, (v / h - .5) * 17.8; o = coat(c, C(.27, .29, .22), streak=0, rough=.5); d = ones(c, 9.); dx = ones(c, 0.); dy = dx.copy(); aa = .5 / (c.d * c.chart_info[c.chart[0]].get('k', 1.))
        for n, r, a0 in ((15, 7.15, 0), (11, 4.75, .1), (5, 2.35, .2), (1, 0, 0)):
            t = (np.round(((np.arctan2(y, x) - a0) / (2 * np.pi)) * n) / n) * 2 * np.pi + a0; X, Y = x - r * np.cos(t), y - r * np.sin(t); e = np.hypot(X, Y); s = e < d; d, dx, dy = np.where(s, e, d), np.where(s, X, dx), np.where(s, Y, dy)
        k = np.clip((1.06 + aa - d) / (2 * aa), 0, 1); lit = smoothstep(.55, 1.05, d) * smoothstep(.0, .9, -dy); o['color'] = mix(o['color'], C(.018, .018, .017) + C(.11, .11, .10) * lit[:, None], k); rim = np.clip((.10 + aa - np.abs(d - 1.16)) / (2 * aa), 0, 1); o['color'] = mix(o['color'], C(.40, .39, .36), rim * .7)
        o['height'] = o['height'] - .5 * k + .06 * rim; o['rough'] = o['rough'] * (1 - k) + .8 * k; o['metal'] = o['metal'] * (1 - k) + .5 * rim; return o
    def heat(c):
        """jet pipe: heat-tinted steel, bands along the pipe (chart v), blackened towards the mouth"""
        u, v, w, h = M.uv(c); t = v / h + .05 * nz(c.P, .15, 3, 5); n, f = nz(c.P, .35, 4, 6), nz(c.P, 1.6, 3, 7); col = np.broadcast_to(C(.27, .24, .205), (c.n, 3)); col = mix(col, C(.31, .255, .175), smoothstep(.10, .30, t) * (1 - smoothstep(.38, .5, t))); col = mix(col, C(.215, .175, .155), smoothstep(.40, .55, t)); col = mix(col, C(.195, .198, .215), smoothstep(.55, .70, t) * .7)
        col = mix(col, C(.33, .19, .11), smoothstep(.34, .62, n * .7 + f * .4) * .5); col = col * (1 + .10 * n + .06 * f)[:, None]; k = smoothstep(.72, 1.0, t) * .85; col = mix(col, C(.05, .047, .043), k); seam = np.clip(1 - np.abs(v - h * .33) / .22, 0, 1); return dict(color=np.clip(ao_tint(col, c, .3), 0, 1), rough=.46 + .3 * k + .06 * f, metal=.72 * (1 - k), height=.012 * f + .08 * seam)
    lamp = lambda col, g=.12: (lambda c: dict(color=np.clip(np.broadcast_to(col, (c.n, 3)) * (.9 + .1 * nz(c.P, .8, 2, 6)[:, None]), 0, 1), rough=ones(c, g), metal=ones(c, 0.), height=ones(c, 0.)))
    def lining(c): return coat(c, C(.47, .50, .435), rough=.72, wear=.6, streak=.35, fade=.2, scuff=.35, chip=C(.40, .41, .38), metalwear=.3, tone=.06, tint=.18)
    def hoop(c):
        """pressed frame: a hat section with rivets along both flanges on its face, oval lightening holes in its webs"""
        o = coat(c, C(.42, .45, .385), rough=.6, streak=0, scuff=.4, tone=0); u, v, w, h = M.uv(c); top = h > 1.5; aa = .6 / c.d; k = np.clip((.17 + aa - np.hypot((u / 2.7 + .5) % 1 * 2.7 - 1.35, np.minimum(v, h - v) - .42)) / (2 * aa), 0, 1) * (h > 2.2); g = np.clip((.09 + aa - np.abs(np.minimum(v, h - v) - .82)) / (2 * aa), 0, 1) * (h > 2.2)
        o['color'] = mix(o['color'], o['color'] * .62, np.maximum(k, g * .7)); o['height'] = o['height'] + .03 * k + .16 * smoothstep(.80, 1.0, np.minimum(v, h - v)) * (h > 2.2); return o
    def soot(c): n = nz(c.P, .3, 3, 9); return dict(color=C(.052, .050, .046) * (1 + .4 * n[:, None]), rough=ones(c, .9), metal=ones(c, 0.), height=.01 * n)
    def bore(c):
        """inside of the jet pipe: burnt steel, sooted; a dull ring of light near the mouth"""
        n, f = nz(c.P, .35, 4, 6), nz(c.P, 1.8, 3, 9); y = np.abs(c.P[:, 1]); k = smoothstep(33, 46, y); col = mix(C(.040, .036, .033), C(.135, .112, .092), k * np.clip(.75 + .5 * n + .2 * f, 0, 1)); return dict(color=col, rough=.72 + .1 * f, metal=.45 * k, height=.012 * f)
    def duct(c):
        """intake: grey-green paint at the lip, darkening inwards"""
        o = coat(c, C(.25, .275, .215), streak=0, rough=.5); u, v, w, h = M.uv(c); k = smoothstep(.15, .85, v / h); o['color'] = mix(o['color'], C(.045, .045, .042), k * .9); return o
    def lip(c):
        """bare intake lip: polished round the ring, stained and dusty below, a few chips"""
        u, v, w, h = M.uv(c); g = nz(np.stack([u * .02, v * 3.2, 0 * u], 1), 1., 3, 77); n = nz(c.P, .09, 3, 78); f = nz(c.P, 2.4, 2, 79); lo = np.clip((147 - c.P[:, 2]) / 11, 0, 1); col = C(.44, .44, .425) * (1 + .09 * g + .05 * n)[:, None]; m = np.clip(.30 + .35 * lo + .3 * n, 0, .75); col = mix(col, C(.25, .235, .195), m * .6); col = mix(col, C(.16, .15, .14), smoothstep(.52, .62, f) * .5)
        return dict(color=np.clip(ao_tint(col, c, .3), 0, 1), rough=np.clip(.30 + .05 * g + .22 * m, .15, 1), metal=.75 * (1 - .6 * m), height=.006 * g)
    def vanes(c):
        """compressor face: thin guide vanes round the hub"""
        u, v, w, h = M.uv(c); x, y = u - w / 2, v - h / 2; r = np.hypot(x, y); t = (np.arctan2(y, x) / (2 * np.pi) * 22 + .05 * r) % 1; k = smoothstep(.10, .30, t) * smoothstep(1.0, .55, t); return dict(color=mix(C(.02, .02, .02), C(.21, .21, .205), k * smoothstep(3.0, 4.2, r)), rough=ones(c, .5), metal=.4 * k, height=.4 * k)
    def deck(c):
        """non-slip aluminium floor: small pressed studs, screwed seams, tie-down cups with rings; dull mud by the door and down the aisle"""
        P = c.P; F = Marks(c); n, f, g_ = nz(P, .05, 4, 81), nz(P, .5, 3, 82), nz(P, .16, 4, 83); x, y = P[:, 0], P[:, 1]; a, b = x / 1.5 % 1 - .5, (y / 1.5 + (np.floor(x / 1.5) % 2) * .5) % 1 - .5; bar = smoothstep(.34, .22, np.hypot(a, b)) if c.d > 2 else 0 * a; hold = x < 191
        door = np.clip(1 - np.hypot((x - 127) / 46, (y - 38) / 34), 0, 1); aisle = smoothstep(17, 6, np.abs(y)) * (.55 + .45 * smoothstep(-120, 120, x)) * hold; m = np.clip(smoothstep(.10, .75, .55 * f + .5 * g_ + .3 * n + 1.1 * door + .5 * aisle - .30 * bar), 0, 1) * np.where(hold, 1, .35); wr = np.clip(smoothstep(.1, .8, .5 * f + .5 + .6 * aisle + .5 * door - .3) * bar, 0, 1)
        col = C(.345, .342, .312) * (.93 + .14 * F.tone[:, None] + .07 * n[:, None]); col = mix(col, C(.50, .50, .48), wr * .6); col = mix(col, C(.225, .195, .15) * (1 + .25 * f[:, None]), m * .72); col = mix(col, col * .4, np.clip(F.groove * .8 + F.rivet * .5, 0, 1)); h = .07 * bar * (1 - .6 * m) + F.h
        for sy in (-20.8, 20.8):                                    # tie-down cups every 42 units
            u = (x + 60 + 21) % 42 - 21; v = y - sy; d = np.hypot(u, v); aa = .6 / c.d; s = np.clip((2.0 + aa - d) / (2 * aa), 0, 1) * hold * (np.abs(y) < 30); r = np.clip((.22 + aa - np.abs(np.hypot(u, v - .3) - 1.3)) / (2 * aa), 0, 1) * s; e = np.clip((.16 + aa - np.abs(d - 2.1)) / (2 * aa), 0, 1) * hold; col = mix(col, C(.13, .125, .11), s * .85); col = mix(col, C(.44, .44, .42), r * .85); col = mix(col, C(.42, .42, .40), e * .6); h = h - .35 * s + .3 * r
        return dict(color=np.clip(ao_tint(col, c, .35), 0, 1), rough=np.clip(.60 - .22 * wr + .28 * m, .2, 1), metal=np.clip(.45 * wr * (1 - m), 0, 1), height=h)
    def backcloth(c):
        """seat back: canvas with a hem and lacing eyelets along both long edges"""
        o = M.fabric(c, C(.33, .345, .25)); u, v, w, h = M.uv(c); d = np.minimum(v, h - v); aa = .6 / c.d; e = np.hypot((u / 2.4) % 1 * 2.4 - 1.2, d - .8); k = np.clip((.30 + aa - e) / (2 * aa), 0, 1); r = np.clip((.5 + aa - e) / (2 * aa), 0, 1) - k; o['color'] = mix(mix(o['color'], C(.36, .35, .30), r * .8), C(.04, .04, .035), k); return o
    def aid(c):
        """first-aid tin: pale paint, a red cross on the front"""
        o = flat(c, C(.50, .52, .46), .5); u, v, w, h = M.uv(c); big = np.minimum(w, h) > 7; x, y = np.abs(u - w / 2), np.abs(v - h / 2); s = big & (((x < .75) & (y < 2.4)) | ((y < .75) & (x < 2.4))); o['color'][s] = C(.52, .07, .05); return o
    def panel(c):
        """an instrument or switch face, drawn once by Face and sampled at the chart's own density"""
        from PIL import Image
        from scipy.ndimage import map_coordinates
        u, v, w, h = M.uv(c); out = dict(color=np.zeros((c.n, 3), np.float32), rough=ones(c, .6), metal=ones(c, 0.), height=ones(c, 0.)); dens = np.array([q.get('k', 1.) for q in c.chart_info])[c.chart] * c.d; n = nz(c.P, .5, 3, 91)
        for p in np.unique(c.part):
            s = c.part == p; F = c.parts[p]['face']; d = float(dens[s][0]); z = (max(8, int(F.w * d)), max(8, int(F.h * d))); L_ = [np.asarray(i.resize(z, Image.LANCZOS), np.float32) / 255 for i in F.im]; q = np.stack([v[s] * z[1] / F.h - .5, u[s] * z[0] / F.w - .5]); at = lambda a: map_coordinates(a, q, order=1, mode='nearest')
            out['color'][s] = np.stack([at(L_[0][..., k]) for k in range(3)], 1); out['height'][s] = (at(L_[1]) - .39) * 1.1; out['rough'][s] = at(L_[2])
        out['color'] = np.clip(ao_tint(out['color'] * (1 + .10 * n[:, None]), c, .15), 0, 1); return out
    def leather(c):
        """brown seat cover: three stitched pleats, piping, creases and shine where one sits"""
        u, v, w, h = M.uv(c); n, f = nz(c.P, .22, 4, 71), nz(c.P, 1.8, 3, 72); big = np.minimum(w, h) > 9; t = np.abs((np.where(w < h, u / w, v / h) * 4) % 1); d = np.minimum(t, 1 - t) * np.minimum(w, h) / 4; st = np.clip(1 - d / .30, 0, 1) * big; col = C(.185, .125, .085) * (1 + .20 * n[:, None] + .08 * f[:, None]); col = mix(col, C(.29, .22, .16), smoothstep(.15, .6, n + .3 * f) * .5); col = mix(col, col * .45, st * .8); return dict(color=np.clip(ao_tint(col, c, .4), 0, 1), rough=np.clip(.52 + .12 * f - .12 * smoothstep(0, .5, n), .2, 1), metal=ones(c, 0.), height=.05 * f - .22 * st + .10 * smoothstep(.0, 1.4, d) * big)
    def grip(c): u, v, w, h = M.uv(c); o = M.steel(c, C(.075, .075, .072), .7, .2, 0); o['metal'] = ones(c, 0.); o['height'] = o['height'] + .10 * (np.cos(v * 9) > 0); return o
    def pedal(c): o = tread(c); u, v, w, h = M.uv(c); k = smoothstep(.3, .0, np.abs((v / 1.3) % 1 - .5) - .15) * (np.minimum(w, h) > 3); o['height'] = .25 * k; o['color'] = mix(C(.16, .16, .15), C(.47, .47, .45), k * .7); o['metal'] = .6 * k; return o
    def card(c):
        """compass card behind glass: white ticks on black"""
        u, v, w, h = M.uv(c); y, x = u - w / 2, v - h / 2; t = (np.abs((y / .30) % 1 - .5) > .36) & (np.abs(x) < .34); col = np.broadcast_to(C(.02, .02, .022), (c.n, 3)).copy(); col[np.abs(x) < .75] = C(.045, .045, .05); col[t] = C(.80, .80, .74); col[np.abs(y) < .04] = C(.75, .45, .08); return dict(color=col, rough=ones(c, .1), metal=ones(c, 0.), height=ones(c, 0.))
    def buckle(c): o = M.steel(c, C(.36, .36, .34), .4, 1.); u, v, w, h = M.uv(c); s = (np.abs(u - w * .5) < w * .30) & (np.abs(v - h * .5) < h * .16); o['color'][s] = C(.05, .05, .045); return o
    def crate(c):
        """painted plank crate: battens at the ends, rope handles' shadow, bare wood on the edges"""
        o = flat(c, C(.235, .245, .15), .8, wear=0); u, v, w, h = M.uv(c); a, b = np.where(w > h, u, v), np.where(w > h, v, u); L_, S_ = np.maximum(w, h), np.minimum(w, h); g = nz(c.P, (.3, 2.6, 2.6), 3, 95); k = np.clip(1 - np.minimum((b / S_ * 3) % 1, 1 - (b / S_ * 3) % 1) * S_ / 3 / .16, 0, 1); bt = (np.minimum(a, L_ - a) > 2.2) & (np.minimum(a, L_ - a) < 5.2) & (L_ > 14); e = M.edge_wear(c, .5) * smoothstep(-.2, .4, nz(c.P, .6, 3, 96)); o['color'] = o['color'] * (1 + .14 * g[:, None]); o['color'] = mix(o['color'], o['color'] * .4, k * ~bt); o['color'] = mix(o['color'], C(.42, .33, .21), e * .7); o['height'] = o['height'] - .14 * k * ~bt + .3 * bt; o['metal'] = ones(c, 0.); return o
    def ammobox(c):
        """pressed steel box: two ribs, a lid line, latch, worn edges"""
        o = flat(c, C(.235, .255, .16), .5, wear=1.2); u, v, w, h = M.uv(c); big = np.minimum(w, h) > 4; e = M.edge_wear(c, .3); o['color'] = mix(o['color'], C(.36, .36, .33), e * .55 * smoothstep(-.3, .3, nz(c.P, .8, 3, 7))); t = np.minimum(np.abs(v / h - .35), np.abs(v / h - .65)) * h; o['height'] = o['height'] + .14 * smoothstep(.55, .25, t) * (np.minimum(u, w - u) > .9) * big; return o
    def receiver(c):
        """stamped receiver: ribs along it, rivets, worn blueing"""
        o = M.steel(c, C(.135, .14, .145), .42, 1.0); o['height'] = o['height'] * .15; o['rough'] = .40 + .3 * (o['rough'] - .40); u, v, w, h = M.uv(c); lng, s = np.maximum(w, h), np.minimum(w, h); a, b = np.where(w > h, u, v), np.where(w > h, v, u); big = (lng > 6) & (s > 1.2); rib = smoothstep(.34, .18, np.abs(b - s * .5)) * (a > lng * .16) * (a < lng * .84) * big; aa = .5 / c.d; rv = np.clip((.2 + aa - np.hypot((a / (lng / 5)) % 1 * lng / 5 - lng / 10, np.minimum(b, s - b) - .42)) / (2 * aa), 0, 1) * big; o['height'] = o['height'] + .12 * rib + .08 * rv; o['color'] = mix(o['color'], C(.34, .34, .33), .35 * rv + .16 * rib); return o
    def laminate(c):
        """birch laminate, reddish lacquer, grain along the gun (y)"""
        P = c.P; g_ = nz(P, (2.6, .22, 2.6), 4, 91); f = nz(P, .5, 3, 92); ply = np.cos(P[:, 0] * 9) * .5 + .5; col = mix(C(.175, .088, .045), C(.315, .175, .092), np.clip(.5 + .8 * g_, 0, 1)); col = col * (.90 + .14 * ply)[:, None]; k = smoothstep(.35, .7, f + .45 * M.edge_wear(c, .5)); col = mix(col, C(.44, .31, .19), k * .55); return dict(color=np.clip(ao_tint(col, c, .35), 0, 1), rough=.34 + .3 * k + .05 * g_, metal=ones(c, 0.), height=.012 * g_)
    def flute(c): o = M.steel(c, C(.135, .14, .145), .38, .6); u, v, w, h = M.uv(c); k = smoothstep(.0, .5, np.cos(u / w * 2 * np.pi * 8)) * (v > h * .16) * (v < h * .88); o['height'] = o['height'] - .10 * k; o['color'] = mix(o['color'], o['color'] * .5, k * .7); return o
    def flash(c): o = M.steel(c, C(.115, .115, .115), .5, .5); u, v, w, h = M.uv(c); k = (np.abs((u / w * 5) % 1 - .5) < .2) & (v > h * .42) & (v < h * .82); o['color'][k] = C(.015, .015, .015); o['metal'][k] = 0; return o
    def tread(c):
        """steel tread plate: pressed bars, bright on the bars and edges, mud between"""
        u, v, w, h = M.uv(c); a = (u / 1.6 + v / 1.6) % 1; bar = smoothstep(.34, .24, np.abs(a - .5)); n = nz(c.P, .4, 3, 8); e = M.edge_wear(c, .5); k = np.clip(bar * .6 + e, 0, 1) * smoothstep(-.4, .3, n); col = mix(C(.20, .185, .155), C(.50, .49, .46), k * .8); return dict(color=np.clip(ao_tint(col, c, .3), 0, 1), rough=.75 - .3 * k, metal=.7 * k, height=.10 * bar)
    def rubber(c):
        """tyre: u round the wheel, v across: three grooves in the crown, moulded blocks on the shoulder, a ring on the wall, dried mud in patches"""
        u, v, w, h = M.uv(c); n, f = nz(c.P, .5, 3, 51), nz(c.P, .12, 4, 52); t = np.abs(v / h - .5); aa = .6 / (c.d * 1.7); gv = np.max([np.clip((.17 + aa - np.abs(t - q) * h) / (2 * aa), 0, 1) for q in (0, .052, .104)], 0); sh = (t > .110) & (t < .212); nt_ = sh * np.clip((.30 + aa - np.abs((u / 2.3 + .3 * (v > h / 2)) % 1 - .5) * 2.3) / (2 * aa), 0, 1); si = (t < .104) * np.clip((.05 + aa - np.abs((u / 1.15 + 2.2 * t) % 1 - .5) * 1.15) / (2 * aa), 0, 1) * .5; gv = np.maximum(gv, nt_); bl = 0 * u; ring = np.clip(1 - np.abs(t - .335) * h / .2, 0, 1) + np.clip(1 - np.abs(t - .245) * h / .16, 0, 1) * .7
        col = C(.080, .078, .074) * (1 + .18 * n[:, None]); col = mix(col, C(.185, .172, .148), smoothstep(-.3, .4, n) * (t < .21) * .75); col = mix(col, C(.16, .15, .13), .45 * (t > .21) * smoothstep(-.4, .5, f + .3 * n)); m = np.clip(smoothstep(.10, .5, f + .25 * n) * .75, 0, .85); col = mix(col, C(.30, .26, .19), m * .75); col = mix(col, C(.028, .026, .024), np.maximum(gv, si) * .85 * (1 - .6 * m)); return dict(color=np.clip(ao_tint(col, c, .4), 0, 1), rough=.84 + .08 * n, metal=ones(c, 0.), height=.02 * n - .26 * gv - .05 * si + .09 * ring + .03 * m)
    def mount(c):
        """gun mount plate seen from the front: ten bolts on the flange, a sealing bead at the skin"""
        o = coat(c, C(.215, .245, .175), rough=.5, wear=.7, streak=0, tone=0); u, v, w, h = M.uv(c); x, y = u - w / 2, v - h / 2; r = np.hypot(x, y); aa = .6 / (c.d * c.chart_info[c.chart[0]].get('k', 1.)); t = np.round(np.arctan2(y, x) / (2 * np.pi) * 10) / 10 * 2 * np.pi; d = np.hypot(x - 7.1 * np.cos(t), y - 7.1 * np.sin(t)); k = np.clip((.52 + aa - d) / (2 * aa), 0, 1); e = np.clip((.75 + aa - d) / (2 * aa), 0, 1)
        o['color'] = mix(o['color'], o['color'] * .45, e - k); o['color'] = mix(o['color'], C(.36, .36, .34), k * .7); o['height'] = o['height'] + .2 * k; o['metal'] = o['metal'] + .4 * k; return o
    def padplate(c):
        """strut foot: a bolt in every corner of its face"""
        o = coat(c, C(.235, .26, .19), rough=.5, wear=1.0, streak=.3); u, v, w, h = M.uv(c); aa = .6 / c.d; d = np.hypot(np.minimum(u, w - u) - .95, np.minimum(v, h - v) - .95); big = np.minimum(w, h) > 3; k = np.clip((.42 + aa - d) / (2 * aa), 0, 1) * big; e = np.clip((.68 + aa - d) / (2 * aa), 0, 1) * big; o['color'] = mix(mix(o['color'], o['color'] * .45, e - k), C(.38, .38, .36), k * .7); o['height'] = o['height'] + .2 * k; o['metal'] = o['metal'] + .4 * k; return o
    def ball(c):
        """the ball: worn steel under paint, the slot the barrel swings in"""
        o = coat(c, C(.20, .225, .17), rough=.42, wear=1.5, streak=0, tone=0); s = (np.abs(c.P[:, 1]) < 1.75) & (c.N[:, 0] > .35); e = np.clip(1 - np.abs(np.abs(c.P[:, 1]) - 1.9) / .25, 0, 1) * (c.N[:, 0] > .33); o['color'] = mix(o['color'], C(.42, .42, .40), e * .7); o['color'][s] = C(.03, .03, .028); o['rough'][s] = .85; o['metal'][s] = 0; o['height'] = o['height'] - .3 * s; return o
    def rim(c):
        """wheel disc, mapped flat: hub cap, split-rim bolts in two rings, hand holes"""
        o = coat(c, C(.225, .27, .195), mud=20.0, mudz=3.0, streak=0, rough=.5, wear=1.2); u, v, w, h = M.uv(c); x, y = u - w / 2, v - h / 2; r = np.hypot(x, y); aa = .6 / c.d; R = w / 1.26; k = ones(c, 0.); e = k.copy()
        for n, q, s in ((10, .425, .62), (6, .205, .42)): t = np.round(np.arctan2(y, x) / (2 * np.pi) * n) / n * 2 * np.pi; d = np.hypot(x - q * R * np.cos(t), y - q * R * np.sin(t)) / np.maximum(R / 17, .75); k = np.maximum(k, np.clip((s + aa - d) / (2 * aa), 0, 1)); e = np.maximum(e, np.clip((s + .25 + aa - d) / (2 * aa), 0, 1))
        o['color'] = mix(o['color'], o['color'] * .4, e - k); o['color'] = mix(o['color'], C(.40, .40, .38), k * .55); o['height'] = o['height'] + .22 * k; o['metal'] = o['metal'] + .4 * k; return o
    def lens(c): u, v, w, h = M.uv(c); r = np.hypot(u - w / 2, v - h / 2) / (w / 2); rib = np.cos(u * 7); return dict(color=mix(C(.60, .62, .62), C(.92, .92, .88), smoothstep(.5, .1, r)) * (.86 + .1 * rib)[:, None], rough=ones(c, .08), metal=ones(c, .35), height=.03 * rib)
    def farglass(c):
        """a nose pane from afar: what one sees through the real one, cockpit paint and shade, in its rubber frame with round corners"""
        u, v, w, h = M.uv(c); a, b = np.abs(2 * u / w - 1), np.abs(2 * v / h - 1); e = (a ** 9 + b ** 9) ** (1 / 9); k = smoothstep(.89, .92, e); o = smoothstep(1.0, 1.03, e); col = mix(np.broadcast_to(C(.28, .36, .335), (c.n, 3)) * (.86 + .28 * (v / h))[:, None], C(.05, .052, .048), k); return dict(color=mix(col, GREEN, o), rough=.5 + .3 * k, metal=ones(c, 0.), height=ones(c, 0.))
    def fardoor(c):
        """the open door from afar: the hold's far wall with a porthole, the bench's back and seat, in the shade of the jambs"""
        u, v, w, h = M.uv(c); a, b = np.abs(2 * u / w - 1), v / h; bench = float(c.parts[c.part[0]].get('bench', 1)); col = mix(np.broadcast_to(C(.30, .33, .285), (c.n, 3)), C(.175, .195, .14), smoothstep(.46, .50, b) * smoothstep(.80, .76, b) * bench); col = mix(col, C(.105, .115, .092), smoothstep(.04, .02, np.abs(b - .27)) * bench); col = mix(col, C(.46, .49, .43), smoothstep(9.4, 7.6, np.hypot((u / w - .5) * (DOOR[1] - DOOR[0]), (b - 1) * (DOOR[3] - FLOOR) + DOOR[3] - WINZ)) * .8); k = np.maximum(smoothstep(.90, 1, a), smoothstep(.95, 1, b)); return dict(color=mix(col, col * .5, k), rough=ones(c, .9), metal=ones(c, 0.), height=ones(c, 0.))
    flat = lambda c, col, r=.6, m=0., **k: coat(c, col, rough=r, streak=0, tone=0, fade=.1, **k)
    D = {'skin': lambda c: coat(c, _scheme(c), field=1., tone=.13, **H), 'skinplain': lambda c: coat(c, _scheme(c), field=.7, **H), 'podpaint': lambda c: coat(c, C(.275, .295, .205), wear=1.1, streak=.6, field=.6), 'band': lambda c: coat(c, C(.215, .245, .165), rough=.5, wear=1.3, streak=.4, tone=0), 'rackpaint': lambda c: coat(c, C(.245, .27, .205), rough=.5, wear=1.1, streak=.3), 'frame': lambda c: strip(c, C(.150, .172, .118)), 'framei': lambda c: strip(c, C(.36, .385, .33), rub=.24, seat=.68),
         'darkglass': lambda c: dict(color=np.broadcast_to(C(.31, .335, .295), (c.n, 3)), rough=ones(c, .3), metal=ones(c, 0.), height=ones(c, 0.)),
         'fardoor': fardoor, 'farglass': farglass,
         'gear': lambda c: coat(c, C(.265, .295, .24), rough=.5, wear=1.0, mud=20.0, mudz=5.0, streak=.4), 'chrome': lambda c: M.steel(c, C(.55, .55, .54), .2, 0, .5), 'steel': M.steel, 'treadmetal': tread, 'gunsteel': lambda c: M.steel(c, C(.155, .16, .165), .40, .9), 'wire': lambda c: M.steel(c, C(.09, .09, .09), .7, 0),
         'loom': lambda c: M.steel(c, C(.17, .165, .15), .8, 0, .2) | dict(metal=ones(c, 0.)), 'rubber': rubber, 'lens': lens, 'rim': rim, 'rimback': rim, 'mount': mount, 'ball': ball, 'padplate': padplate, 'soot': soot, 'bore': bore, 'duct': duct, 'vanes': vanes, 'lipmetal': lip, 'heat': heat, 'beacon': lamp(C(.58, .07, .05)), 'lampw': lamp(C(.74, .74, .68)), 'lampr': lamp(C(.60, .06, .045)), 'lampg': lamp(C(.05, .44, .20)), 'black': lambda c: M.steel(c, C(.085, .085, .082), .6, .5, .1) | dict(metal=ones(c, 0.)),
         'grille': lambda c: (lambda o: dict(o, color=o['color'] * (.3 + .7 * (np.cos(c.P[:, 1] * 4.5) > .1))[:, None], height=.3 * (np.cos(c.P[:, 1] * 4.5) > .1)))(M.steel(c)),
         'tubes': tubes, 'glass': glass, 'lining': lining, 'hoop': hoop, 'liningtrim': lambda c: coat(c, C(.42, .45, .385), rough=.6, streak=0, scuff=.4, tone=0), 'cockpit': lambda c: coat(c, C(.32, .455, .435), rough=.66, streak=.2, scuff=.4, tone=.05, tint=.12), 'deck': deck, 'seattube': lambda c: flat(c, C(.30, .33, .27), .5), 'aidbox': aid, 'crate': crate, 'ammobox': ammobox, 'receiver': receiver, 'flute': flute, 'flash': flash, 'buckle': buckle, 'ductcloth': lambda c: coat(c, C(.40, .41, .355), rough=.85, streak=0, wear=0, scuff=.3), 'lampglass': lamp(C(.78, .77, .70), .25), 'backcloth': backcloth, 'canvas': lambda c: M.fabric(c, C(.33, .345, .25)), 'cushion': lambda c: M.fabric(c, C(.235, .20, .155)),
         'seatpan': lambda c: flat(c, C(.31, .37, .35)), 'strapw': webbing, 'panel': panel, 'bezel': lambda c: flat(c, C(.105, .107, .104), .45), 'lever': lambda c: M.steel(c, C(.56, .56, .54), .3, .5, 0), 'leather': leather, 'rackbox': lambda c: coat(c, C(.20, .215, .20), rough=.55, streak=0, scuff=.5), 'grip': grip, 'pedal': pedal, 'card': card, 'visor': lamp(C(.085, .12, .09), .15), 'capred': lamp(C(.52, .06, .045), .2), 'capamb': lamp(C(.62, .36, .05), .2), 'capgrn': lamp(C(.07, .34, .13), .2), 'glare': lambda c: M.fabric(c, C(.11, .112, .108), .4), 'fanblade': lambda c: M.steel(c, C(.16, .15, .14), .7, 0, .3) | dict(metal=ones(c, 0.)), 'redpaint': lambda c: flat(c, C(.46, .075, .05), .45), 'odbox': lambda c: flat(c, C(.255, .275, .17), wear=1.2),
         'woodp': laminate, 'brass': lambda c: M.steel(c, C(.60, .44, .20), .35, .5)}
    LIGHT = dict(panel=.45, cockpit=.35, lining=.2, hoop=.42, liningtrim=.3, padplate=.5, rackpaint=.4, gear=.25, farglass=.85, fardoor=.8, darkglass=.7)            # closed rooms: the engine darkens them itself, so their occlusion keeps a floor
    def own(f, lo=.12):
        def g(c):
            if occ is not None: c.ao = occ(c.P, c.N)
            return dict(f(c), ao=np.clip(lo + (1 - lo) * c.ao, 0, 1))
        return g
    return {k: own(f, LIGHT.get(k, .12)) for k, f in D.items()}


def _stencil(k, W=192, H=128):
    """a small warning stencil, long worn: frame, sign and lines of broken letter-like strokes that spell nothing"""
    from PIL import Image, ImageDraw
    r = np.random.RandomState(60 + k); im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im); red, cream = (158, 34, 24, 255), (206, 200, 176, 255)
    def lines(x0, y0, x1, n, h, col, gap=1.55):
        for j in range(n):
            x, y = x0, y0 + j * h * gap; end = x1 - r.uniform(0, .25) * (x1 - x0)
            while x < end:
                for _ in range(r.randint(3, 8)):
                    w, q = h * .52, max(2, int(h * .17)); m = y + h / 2
                    if x + w > end: break
                    for on, b in ((r.rand() < .8, (x, y, x + q, m - 1)), (r.rand() < .8, (x, m + 1, x + q, y + h)), (r.rand() < .55, (x + w - q, y, x + w, m - 1)), (r.rand() < .6, (x + w - q, m + 1, x + w, y + h)), (r.rand() < .6, (x + q + 2, y, x + w, y + q)), (r.rand() < .45, (x + q + 2, m - q / 2, x + w, m + q / 2)), (r.rand() < .5, (x + q + 2, y + h - q, x + w, y + h))):
                        if on: d.rectangle(b, fill=col)
                    x += w + h * .22
                x += h * .45
    if k == 0: d.rectangle((4, 4, W - 5, H - 5), outline=red, width=5); lines(18, 20, W - 16, 2, 19, red); lines(18, 86, W - 40, 1, 17, cream)
    elif k == 1: d.polygon([(8, H - 34), (62, H - 34), (35, 12)], outline=red, width=7); d.rectangle((32, 42, 38, 66), fill=red); d.rectangle((32, 72, 38, 78), fill=red); lines(74, 22, W - 6, 3, 17, cream); lines(8, H - 22, W - 60, 1, 15, red)
    elif k == 2: d.rectangle((86, 6, 104, 48), fill=cream); d.polygon([(66, 48), (124, 48), (95, 78)], fill=cream); lines(24, 92, W - 16, 1, 22, cream)
    elif k == 3: d.ellipse((38, 6, 154, 122), outline=cream, width=8); d.rectangle((90, 30, 102, 98), fill=red); d.rectangle((62, 58, 130, 70), fill=red)
    elif k == 4: d.rectangle((2, 22, W - 3, 40), fill=red); lines(14, 56, W - 12, 2, 20, cream)
    else: lines(4, 18, W - 4, 3, 24, cream)
    a = np.asarray(im, np.float32) / 255; y, x = np.mgrid[0:H, 0:W] / 26.; z = 0 * x + k * 7.3; n = M.fbm(x.ravel(), y.ravel(), z.ravel(), 4, seed=70 + k).reshape(H, W); a = a.copy(); a[..., 3] *= np.clip((n + .34) / .22, 0, 1) * .92; return a


def imgs(num='21'): return dict({'st%d' % k: _stencil(k) for k in range(6)}, star=MG.red_star_img(256), num=MG.text_img([num], 192, 128, color=(0.88, 0.86, 0.78), fonts=MG.SANS))


def spec(gun=False, hulls=None, targets=(12000, 3800, 950)):
    K = body(gun); full = K.mesh(0, .012); lods = [full] + (K.lods(targets if not gun else (13000, 4200, 980))[1:] if targets else [])      # LOD0 loses only rows that lie on a straight line
    occ = Occ(full, [((-575, -115, -4), (335, 115, 200), 1.4), ((184, -52, 40), (310, 52, 138), .7)])
    return dict(lods=lods, lod_thresholds=[0.0, 3.0, 8.0, 19.0], size=2048, decal_size=512, ground=0.0, res=4.0, surface='metal', metal=True, shaders=shaders(occ), decal_imgs=imgs('21' if not gun else '34'), hulls=hulls or [], stock={}, normal_strength=.9,
                atlases={'main': dict(size=2048, fill=.86), 'aft': dict(size=2048, fill=.86), 'int': dict(size=2048, fill=.86), 'ckp': dict(size=2048, fill=.86), 'glass': dict(M.GLASS_ATLAS, size=512)})
