"""cf_tank_e: the East's tank of mg_coldfront (T-55AM2B class): hull, running gear, turret with its brow armour, gun, roof gun, wreck. Every part
function works in its own frame: hull and gear in the hull's (origin on the ground, middle of the 300 x 146 box), turret at the ring centre, barrel at
the trunnion, roof_mg at its pivot. First the shapes only this tank needs (candidates for the shared kit), then the parts, then its own paint.
Real sizes and how they were fitted: DIMENSIONS.md. Kit: tankkit.py, KIT.md. +x forward, +y left. AI-generated (Claude) for skink52.
"""
import sys
import numpy as np
from scipy import ndimage
import geo
import tankkit as K
import tankmat as M
from hardkit import Piece, _simplify
from noise import smoothstep
from tankkit import rect, ring, superloop, rounded, R, S

NAME, SIDE = 'cf_tank_e', 'e'
LOD_BLOCKS = True                                              # build.py: every LOD has charts of its own, baked among the parts it really has. LOD0 and 1: hull() ..., LOD2 and 3: hull_far() ...
PRUNE = True                                                   # no texels for what no state of a LOD draws
TIGHT = True                                                   # tankmat.pack_tight
DMG_AO = DMG_EDGE = True                                       # the damaged skins are baked with the damaged tank's own parts: occlusion map *_dmg_ao, wear measured to its own edges
SHARE_AO = True                                                # copies that share texels take the most open copy's occlusion: a vision block sunk in the sight must not blacken the other seven
SPIN = ('wheels', 'idler', 'sprocket')                         # blurred round their hubs in the tracks' blur skins 8 and 17
SPIN_SOFT = 0.6                                               # and their rings toned down, see tankmat.spun
FLAT = ('wheel',)                                             # the arms of the wheels are carried by the normal map, so that the blur skins can iron them out
FLAT_GAIN = 1.9                                               # the pockets of the living tank's wheels are half as deep as they look: deep ones throw a standing star of shadows when the wheel is blurred
TRIM_WRECK = True                                               # build.py: no triangle of the wreck that nobody can ever see: they pay for its round wheels, lids and sleeves
TRIM_LOW = 15                                                   # of what is higher the undersides are kept: a player looks up at them
TRIM_WHOLE = ('collar',)                                         # its inner faces close the slot under the turret for an eye at deck height
LOOK_DOWN = True                                                # check.py looks at the LOD switches from above as well (engine deck)
WRECK_JUMP = True                                               # check.py --only jump looks at the wreck's switches too
MATCH_WRECK = True                                              # and build.py tones each of its levels to the one before
CLOSED = True                                                 # check.py fails when back faces show at any level, damaged or burnt too
LIMITS = dict(mg_yaw=[-110, 110], mg_pitch=[-12, 60], gun_pitch=[-8, 18])          # roof gun: yaw from straight ahead of the turret; its post stands in front of the gunner, further round the gun would pass through him
BLOCK = (576, 288, 160) if '--quick' not in sys.argv else (864, 432, 240); BLOCK_W = tuple(q // 4 * 3 for q in BLOCK[:2])          # squares of LOD1.. in a 2048 sheet; a 1024 trial sheet needs larger ones
MG = (11.0, -18.0, 121.0)                                      # roof gun's pivot in the hull's frame; loader's hatch, right (T-55: commander left, loader right)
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
    sag=[0.3, 1.6, 0.8, 0.8, 0.8, 0.5, 0] + [0] * 5, step=9.0)
def _lean(b, tol=0.10):
    """path without the points a straight run does not need; those next to an axle stay"""
    keep = set(np.asarray(_simplify(b.P, tol, True, 6)).tolist()) | {int(np.argmin(np.hypot(b.P[:, 0] - x, b.P[:, 1] - z))) for x, z in [(x, WZ) for x in WX] + [IDLER[:2], SPROCKET[:2]]} | {int(np.argmin(b.P[:, 1]))}
    i = np.array(sorted(keep)); b.P, b.N, b.S = b.P[i], b.N[i], b.S[i]; return b


BELT = _lean(BELT); BELT_KW = dict(base=2.0)                                       # plate 0.6 under the grousers: a lower step than the kit's, so the cut-out layer never floats
# st, the state a part is drawn in: 0 clean, 1 damaged (body group "damage"; same chart list, so both use one set of texels), 2 burnt out (the wreck)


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


def wreck_lid(k, c, r, open_, yaw=0.0, h=1.8):
    """a blown hatch lid standing open against the sky, on the frame of the kit's hatch(): round enough for 60 u, its seal burnt out of the groove"""
    q = r + 0.5
    with sided(k, {1: 28, 2: 16, 3: 9}[k.lod]), k.at(c, R('z', yaw)), k.at((-q, 0, 0.9), R('y', -open_)), k.at((q, 0, -0.9)), k.use(scuff=0):
        k.turn([(0.7, 0), (0.7, r * 0.82), (0.0, r), (h, r), (h + 0.8, r * 0.74), (h + 0.8, 0)] if k.lod == 1 else [(0.1, 0), (0.1, r), (h, r), (h + 0.3, 0)] if k.lod == 2 else [(0, 0), (0, r), (h, r), (h, 0)], 'paint', 8, axis='z', upto=3)
        if k.lod == 1: box(k, -r - 1.4, -r * 0.42, 0.1, -r * 0.9, r * 0.42, 1.5, 'paint', 0, 0, axis='y', upto=1)


class hide:
    """with hide(k, cond): what is drawn inside keeps its texels but is not there (a part another state of the tank has)"""
    def __init__(s, k, yes): s.k, s.yes = k, yes

    def __enter__(s):
        s.old = s.k.__dict__.get('emit'); f = s.k.emit
        if s.yes: s.k.emit = lambda pc, upto=None, share=None: f(pc, -1, share)
        return s.k

    def __exit__(s, *a):
        if s.yes: s.k.__dict__.pop('emit'); s.k.__dict__.update({'emit': s.old} if s.old else {})


class sided:
    """with sided(k, n): round parts get n sides at the least"""
    def __init__(s, k, n): s.k, s.n = k, n
    def __enter__(s): s.old = s.k.__dict__.get('min_sides'); s.k.min_sides = s.n; return s.k

    def __exit__(s, *a): s.k.__dict__.pop('min_sides'); s.k.__dict__.update({'min_sides': s.old} if s.old else {})


class nth:
    """with nth(k, i): the i-th shape drawn inside is left out"""
    def __init__(s, k, i): s.k, s.i = k, i
    def __enter__(s):
        s.old = s.k.__dict__.get('emit'); f = s.k.emit; n = [0]
        def emit(pc, upto=None, share=None): f(pc, -1 if n[0] == s.i else upto, share); n[0] += 1
        s.k.emit = emit; return s.k

    def __exit__(s, *a): s.k.__dict__.pop('emit'); s.k.__dict__.update({'emit': s.old} if s.old else {})


def local(k, fn):
    """a warp written in the current frame"""
    Q, t = k.stack[-1]; return lambda V: fn((V - t) @ Q) @ Q.T + t


def sheet(k, G, mat='paint', th=0.5, keep=None, td=(1.0, 0.4), sa=50.0, upto=None, edge=True, under=True):
    """torn or buckled sheet metal: grid of points (m, n, 3), seen from the side cross(along m, along n) points to; keep (m - 1, n - 1) cells that are left. Both faces (under: the
    second one too) and the torn edges are drawn"""
    G = np.asarray(G, float); m, n = G.shape[:2]; keep = np.ones((m - 1, n - 1), bool) if keep is None else np.asarray(keep, bool); nr = np.cross(np.gradient(G, axis=0), np.gradient(G, axis=1))
    B = G - nr / np.maximum(np.linalg.norm(nr, axis=2, keepdims=True), 1e-9) * th; w = np.linalg.norm(np.diff(G, axis=0), axis=2).sum(0).mean(); h = np.linalg.norm(np.diff(G, axis=1), axis=2).sum(1).mean()
    T = np.stack(np.meshgrid(np.linspace(0, 1, m), np.linspace(0, 1, n), indexing='ij'), 2).reshape(-1, 2); pc = Piece(); c0 = pc.chart(w * td[0], h * td[0], mat); c1 = pc.chart(w * td[1], h * td[1], mat)
    i, j = np.nonzero(keep); a = i * n + j; F = np.vstack([np.column_stack([a, a + n, a + n + 1]), np.column_stack([a, a + n + 1, a + 1])]); pc.put(G.reshape(-1, 3), T, F, c0, sa); under and pc.put(B.reshape(-1, 3), T, F[:, ::-1], c1, sa)
    if not edge: return k.emit(pc, upto)
    ed = {}
    for x in a: [ed.__setitem__((p, q), 1) for p, q in ((x, x + n), (x + n, x + n + 1), (x + n + 1, x + 1), (x + 1, x))]
    E = np.array([q for q in ed if q[::-1] not in ed]); N = m * n; cen = T[E].mean(1, keepdims=True); tt = np.clip(np.concatenate([T[E], T[E][:, ::-1] * 0.97 + 0.015], 1), 0, 1)
    V = np.stack([G.reshape(-1, 3)[E[:, 0]], G.reshape(-1, 3)[E[:, 1]], B.reshape(-1, 3)[E[:, 1]], B.reshape(-1, 3)[E[:, 0]]], 1); q = np.arange(len(E))[:, None] * 4
    pc.put(V.reshape(-1, 3), tt.reshape(-1, 2), np.vstack([q + [1, 0, 3], q + [1, 3, 2]]), c0, 30.0); k.emit(pc, upto)


def crater(k, c, n, r=4.0, upto=1, seed=1, fine=False):
    """a hit on armour that stopped the shot: a low, uneven lip of torn steel round a hollow. The outer edge runs out flat into the plate, where damaged_e carries the scorched ring on; depth comes from
    the normal map (gouge)"""
    g = np.random.RandomState(seed); m = 12 if k.lod == 0 or fine and k.lod == 1 else 7; j = np.arange(m); jn = (j + 1) % m; a = (j + 0.28 * g.uniform(-1, 1, 12)[:m]) * 2 * np.pi / m; q = g.uniform(-1, 1, (3, 12))[:, :m]; pc = Piece()
    P = [np.column_stack([h, r * f * np.cos(a), r * f * np.sin(a)]) for h, f in ((np.full(m, -0.12), 0.90 + 0.14 * q[0]), (0.40 + 0.16 * q[1], 0.60 + 0.07 * q[2]), (np.full(m, 0.10), 0.46 + 0.05 * q[2]))]
    T = [0.5 + 0.40 * p[:, 1:] / r for p in P]; ch = pc.chart(2.4 * r, 2.4 * r, 'gouge'); F = np.vstack([f + o for o in (0, m) for f in (np.column_stack([j, jn, jn + m]), np.column_stack([j, jn + m, j + m]))])
    with k.at(c, geo.look_frame(n)), k.use(mud=0, dust=0.25, rust=0.2):
        pc.put(np.vstack(P), np.vstack(T), F, ch, 60.0); pc.put(np.vstack([P[2], [[0.08, 0, 0]]]), np.vstack([T[2], [[0.5, 0.5]]]), np.column_stack([j, jn, np.full(m, m)]), ch, 60.0); k.emit(pc, upto)


def seam(k, *a, **kw):
    with k.use(wear=0.4, rust=0.1): k.seam(*a, **kw)


def tow(k, pts, eyes=(1, 1), clamps=(), r=0.8):
    """tow cable with eyes and clamps, five-sided; LOD1: four-sided, without the eyes"""
    if k.lod: k.pipe(pts, r, 'cable', 4, steps=1, caps=False, upto=1); return
    k.cable(pts, r, eyes=(0, 0), clamps=clamps, steps=2)
    for a, b in ((pts[0], pts[1]), (pts[-1], pts[-2])):
        d = np.subtract(a, b); d = d / np.linalg.norm(d)
        with k.at(np.asarray(a) + d * r * 2.6, geo.look_frame(d, (0, 0, 1))), k.inst('thimble'): k.torus(r * 2.7, r * 0.95, 'dark', 'z', n=10, m=3, upto=0); k.turn([(-r * 6.5, r * 1.05), (-r * 3.2, r * 1.5), (-r * 2.4, r * 0.9)], 'dark', 6, upto=0)


def grille(k, x0, y0, x1, y1, z, n, h=2.2, frame=1.3):
    """deck grille: real slats at LOD0; from LOD1 on one plate at their height whose texels show slats and gaps in the same rhythm, so that its mean colour stays"""
    if k.lod == 0: k.grille(x0, y0, x1, y1, z, n, 'y', frame, h, 0.44, 0.7, upto=0); return
    with k.use(gr=(0, frame, (x1 - x0 - 2 * frame) / n, x1 - x0, y1 - y0)): k.ext(rect(x0, y0, x1, y1), z, z + h * 0.92, 'grate', 'z', 0, 0, caps=(0, 1), upto=3)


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
    """lifting eye: a ring half sunk in what it stands on, only the part above it drawn (as round as a ring of 12); its hole looks along d"""
    z, y = np.asarray(up, float), np.asarray(d, float); a = np.radians(np.linspace(-32, 212, 9)); old = k.__dict__.get('min_sides'); k.min_sides = 3
    with k.at(c, np.stack([np.cross(y, z), y, z], 1)), k.inst('eye%.1f' % r): k.pipe(np.column_stack([r * np.cos(a), 0 * a, r * 0.75 + r * np.sin(a)]), t, 'paint', 3, steps=1, caps=False, upto=0, sa=100)
    del k.min_sides
    if old: k.min_sides = old


def bead(k, a, b, w, z, h=0.55, upto=0):
    """pressed stiffening bead on a sheet at height z, from a to b (x, y), w wide"""
    a, b = np.array(a, float), np.array(b, float); d = b - a; L = np.linalg.norm(d)
    with k.at((*(a + b) / 2, z), R('z', np.degrees(np.arctan2(d[1], d[0])))), k.use(wear=0.55, rust=0.2): k.ext(rounded(rect(-L / 2, -w / 2, L / 2, w / 2), w * 0.45, 1), -0.1, h, 'paint', 'z', 0.35, 0, caps=(0, 1), upto=upto)


def bin_(k, x0, y0, z0, x1, y1, z1, side=1, r=1.6, lid=2.0, latches=2, press='x', upto=2):
    """stowage bin of folded sheet: round corners, lid with a flange, pressed beads on lid and front, latches with their straps"""
    k.ext(rounded(rect(x0, y0, x1, y1), r, 2), z0, z1 - lid, 'paint', 'z', 0.3, 0, caps=(2, 0), upto=upto, lo=rect(x0, y0, x1, y1)); w, d = x1 - x0, y1 - y0
    k.ext(rounded(rect(x0 - 0.4, y0 - 0.4, x1 + 0.4, y1 + 0.4), r + 0.3, 2), z1 - lid, z1, 'paint', 'z', 0.5, 0, caps=(int(k.lod < 2), 1), upto=upto, lo=rect(x0, y0, x1, y1))
    if press == 'x': [bead(k, (x0 + 3, y0 + d * t), (x1 - 3, y0 + d * t), 2.0, z1) for t in (0.28, 0.72)]
    if press == 'cross': bead(k, (x0 + 4, y0 + 3), (x1 - 4, y1 - 3), 1.9, z1, 0.6); bead(k, (x0 + 4, y1 - 3), (x1 - 4, y0 + 3), 1.9, z1, 0.4)
    yf = y1 if side > 0 else y0; zc = (z0 + z1 - lid) / 2
    if z1 - z0 > 7: box(k, x0 + 3, yf - 0.6 * side, zc - 1.0, x1 - 3, yf + 0.45 * side, zc + 0.8, 'paint', 0.25, 0, axis='x', upto=0)
    for i in range(latches):
        with k.at((x0 + w * (i + 0.5) / latches, yf, z1 - lid), R('z', 0 if side > 0 else 180)), k.inst('strap'):
            box(k, -1.2, 0.2, -2.9, 1.2, 1.3, 1.2, 'dark', 0, axis='z', upto=1, caps=(0, 0)) if k.lod else box(k, -0.9, 0.3, -3.0, 0.9, 0.95, 1.2, 'dark', 0, axis='z', upto=0); box(k, -1.4, 0.7, -2.6, 1.4, 1.5, -1.8, 'dark', 0, axis='x', upto=0)


def fuel_cell(k, x0, x1, y0, y1, z0, z1):
    """flat fender fuel tank: pressed shell with a welded seam round its waist, two beads along the top, filler cap, two straps"""
    zc = z0 + (z1 - z0) * 0.55; c, d = (y0 + y1) / 2, (y1 - y0) / 2; k.ext(rounded(rect(y0, z0, y1, z1), [0.8, 0.8, 2.6, 2.6], 2), x0, x1, 'paint', 'x', 1.4, 0, upto=2, lo=rect(y0, z0, y1, z1))
    k.ext(rounded(rect(x0 - 0.35, y0 - 0.35, x1 + 0.35, y1 + 0.35), 1.2, 1), zc - 0.35, zc + 0.35, 'paint', 'z', 0, 0, upto=0)
    for t in (-0.42, 0.42): bead(k, (x0 + 5, c + t * d), (x1 - 5, c + t * d), 2.6, z1)
    with k.at((x1 - 8.5, c, z1)), k.inst('cap'):
        k.turn([(0, 3.4), (0.7, 3.3), (0.8, 2.6), (1.9, 2.3), (1.9, 0)], 'paint', 12, axis='z', upto=0); box(k, -2.4, -0.4, 1.8, 2.4, 0.4, 2.5, 'dark', 0, axis='x', upto=0)
    for t in (0.2, 0.62):
        with k.at((x0 + (x1 - x0) * t, 0, 0)), k.inst('strap'):
            if k.lod: box(k, -0.9, y0 - 0.5, z0, 0.9, y0 + 0.5, z1 - 1.0, 'dark', 0, axis='z', upto=1, caps=(0, 0)); box(k, -0.9, y0 + 0.4, z1 - 0.5, 0.9, y1 - 0.4, z1 + 0.6, 'dark', 0, axis='y', upto=1, caps=(0, 0))
            else: k.pipe([(0, y0 - 0.3, z0), (0, y0 - 0.3, z1 - 1.6), (0, y0 + 2.0, z1 + 0.5), (0, y1 - 2.0, z1 + 0.5), (0, y1 + 0.3, z1 - 1.6), (0, y1 + 0.3, z0)], 0, 'dark', steps=1,
                sec=rect(-0.35, -0.8, 0.35, 0.8), up=(1, 0, 0), upto=0)


def lamp(k, c, r, kind='head', burnt=False):
    """the kit's lamp up close; LOD1: a bowl, a rim and the lens"""
    if k.lod == 0: return k.lamp(c, r, kind=kind, guard=False)
    if burnt:          # reflector and glass gone: an empty bowl
        with sided(k, 14 if k.lod == 1 else 9), k.at(c, R('z', -14) @ R('y', 11)): k.turn([(-2.9, 0), (-2.6, r * 0.55), (-0.4, r), (1.2, r), (0.9, r * 0.84), (-1.4, r * 0.5), (-1.4, 0)] if k.lod == 1 else [(-2.7, 0), (-0.4, r), (1.2, r), (-1.2, 0)], 'paint', 8, upto=2); box(k, -1.5, -0.6, -r - 1.6, -0.3, 0.6, -r * 0.8, 'paint', 0, axis='z', upto=1, caps=(0, 0))
        return
    with k.at(c), k.inst('lamp%s%.1f' % (kind, r)):
        k.turn([(-2.9, 0), (-2.6, r * 0.55), (-0.4, r), (1.2, r), (0.9, r * 0.84)], 'paint', 12, upto=2); k.turn([(0.9, r * 0.84), (0.9, 0)], 'lens' if kind != 'cover' else 'dark', 12, upto=2); box(k, -1.5, -0.6, -r - 1.6, -0.3, 0.6, -r * 0.8, 'paint', 0, axis='z', upto=1, caps=(0, 0))


def drum(k, y0, y1, r):
    """200 litre drum lying across the tank (round y, centred on the frame): rolled hoops, crimped rims, sunk outer end, bung. The end at y0 stands against the other drum: a plain disc"""
    w = y1 - y0; k.turn([(y0, 0), (y0, r + 0.25), (y0 + 0.7, r), (y1 - 0.7, r), (y1, r + 0.25), (y1, r - 0.6), (y1 - 0.9, r - 0.7), (y1 - 0.9, 0)], 'paint', 18, axis='y')
    for t in (0.36, 0.64): c = y0 + w * t; k.turn([(c - 0.8, r - 0.05), (c, r + 0.6), (c + 0.8, r - 0.05)], 'paint', 18, axis='y', upto=0)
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
    for f_ in ribs if isinstance(ribs, tuple) else [(i + 1) / (ribs + 1) for i in range(ribs)]: y = y0 + (y1 - y0) * f_; k.ext(band(0.85, 1.5, slice(1, -1)), y - 0.9, y + 0.9, 'paint', 'y', 0, 0, upto=0)
    k.ext(np.vstack([q, [(x1 - f * 2.0, z1 - 1.5), (x0, z0 - 5.0)]]), y1 - 0.9, y1, 'paint', 'y', 0.15, 0, upto=0); e = q[-1] + n[-1] * 0.4; k.rod((e[0], y0 + 0.2, e[1]), (e[0], y1 - 0.2, e[1]), 0.65, 'paint', n=6, upto=0)


SX = [118.6, 87, 52, 16, -20, -56, -96]                        # joints of the skirt's six panels, front to rear
TORN = {1: ((1, 4), (2,)), -1: ((2,), (4,))}                    # damaged tank, left and right: panels gone, panels torn


def panel(i, y=71.6, z1=48.0, nx=4):
    """skirt panel i: its x stations, lower edge and the outward lean of a point at height z: rubber sheets hang and bulge, no two alike"""
    g = np.random.RandomState(40 + i); x1, x0 = SX[i], SX[i + 1]; n = len(SX) - 1; lo = 29.0 + 0.7 * g.uniform(-1, 1); a = 0.4 + 1.1 * g.uniform(); f = g.uniform(-1, 1, 5) * 0.55; yy = y - 0.35 * (i % 2); X = np.linspace(x0 + 0.12, x1 - 0.12, nx)
    Z = lo + 0 * X + (np.clip((X - x1 + 13) / 13, 0, 1) ** 1.2 * 9.0 if i == 0 else 0.0) + (np.clip((x0 + 10 - X) / 10, 0, 1) * 5.0 if i == n - 1 else 0.0)
    return X, Z, lambda x, z: yy + np.tan(np.radians(a)) * (z1 - z) + np.interp(x, np.linspace(x0, x1, 5), f) * np.clip((z1 - z) / (z1 - lo), 0, 1) ** 1.5


def skirts(k, s, st=0, z1=48.0, y=71.6):
    """rubber-fabric side skirts of the T-55AM: sheets that overlap, bulge a little and hang from a bolted strip; the first is cut away over the front wheel. Damaged: some are gone,
    some are torn to their fabric; side s only picks which"""
    n = len(SX) - 1; 
    with k.use(td=0.3): box(k, min(SX), y - 2.2, z1 - 3.0, max(SX), y - 1.4, z1 - 0.95, 'paint', 0, 0, axis='x', upto=1)
    gone, torn = TORN[s] if st else ((), ())
    for i in range(n):
        X, Z, f = panel(i, y, z1); x1, x0 = SX[i], SX[i + 1]; P = []
        for j, x in enumerate(X):
            zz = np.array([z1 - 0.4, z1 - 7, (z1 + Z[j]) / 2 - 2, Z[j]]); q = np.column_stack([np.full(4, x), f(x, zz), zz]); P.append(np.vstack([q, q[[3, 0]] - [0, 0.9, 0]]))
        with hide(k, i in gone + torn): skin(k, P, 'skirt', cut=(0, 4), td=(1.3, 0.2), sa=48, upto=3)
        yy = f((x0 + x1) / 2, z1)
        with k.printed([(x, yy + 0.55, z1 - 1.7) for x in np.arange(x0 + 2.5, x1 - 1, 5.6)], 0.62), hide(k, i in gone): box(k, x0 + 0.5, yy - 0.1, z1 - 2.8, x1 - 0.7, yy + 0.55, z1 - 0.7, 'paint', 0, 0, axis='x', upto=0)
    for i in (2, 4):          # the same sheets with a hole and a ragged end
        with hide(k, i not in torn): ragged(k, i, st)
    for i in (1, 4, 2):          # what is left under the strip of a lost one
        X, Z, f = panel(i, y, z1, 6); g = np.random.RandomState(60 + i); lo = z1 - g.uniform(1.5, 6.5, 6) - (g.uniform(size=6) > 0.8) * 8
        with hide(k, i not in gone), k.inst('rag%d' % i): sheet(k, [[(x, f(x, z), z) for z in (l, z1 - 0.5)] for x, l in zip(X[::-1], lo)], 'skirt', 0.8, upto=0)


def ragged(k, i, st=1, upto=3, y=71.6, z1=48.0):
    """a torn skirt panel: cells gone along its lower edge and round a hole, the rest pushed about"""
    L = k.lod; nx, nz = (11, 7) if L == 0 else (6, 4) if L == 1 else (4, 3); X, Z, f = panel(i, y, z1, nx); g = np.random.RandomState(70 + i); G = np.zeros((nx, nz, 3)); u = np.linspace(0, 1, nx)[:, None]; v = np.linspace(0, 1, nz)[None]
    for a in range(nx):
        for b in range(nz): z = Z[a] + (z1 - 0.5 - Z[a]) * b / (nz - 1); G[a, b] = X[a], f(X[a], z), z
    J = g.uniform(-1, 1, (11, 7, 2))[:nx, :nz]; J[:, -1] = 0; J[[0, -1], :, 0] = 0; G[:, :, 0] += J[..., 0] * (X[1] - X[0]) * 0.33; G[:, :, 2] += J[..., 1] * 18 / (nz - 1) * 0.3; w = (1 - v) ** 1.4
    G[:, :, 1] += w * (2.2 * np.sin(u * 7 + i) + 1.6 * np.sin(u * 15)) + 3.2 * w * np.clip(u * 2 - 1, 0, 1); G[:, :, 2] += w * 2.0 * np.sin(u * 4.4 + 1); c = (u[:-1] + u[1:]) / 2, (v[:, :-1] + v[:, 1:]) / 2
    keep = (np.hypot((c[0] - 0.42) * 2.3, (c[1] - 0.52) * 1.35) > 0.27) & (c[1] > 0.10 + 0.30 * np.sin(c[0] * 9 + i) ** 2 * (c[0] > 0.3))
    with k.use(thin=1.2): sheet(k, G[::-1], 'skirt', 0.9, keep[::-1], upto=upto, edge=L < 2)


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
        k.loft(LP, 'canvas', caps=(0, 0), split=2); k.turn([(0.03, 0), (0.03, r * 0.64)], 'canvas', 12, upto=1); k.turn([(L - 0.03, r * 0.60), (L - 0.03, 0)], 'canvas', 12, upto=1)
        for t in (0.22, 0.78): k.turn([(t * L - 1.0, r * 0.86), (t * L, r * 1.13), (t * L + 1.0, r * 0.86)], 'strap', 12, upto=1); box(k, t * L - 1.2, -1.0, r * 0.9, t * L + 1.2, 1.0, r * 1.1 + 0.6, 'steel', 0, axis='x', upto=0)


# ---------------------------------------------------------------- running gear
def band_(k, prof, th, mat, r, upto=3, sa=62.0):
    """profile [(y, r)] revolved round y through the given angles (from +x to +z), one chart: no seam where a wheel's sides and its number of arms do not divide"""
    p = np.asarray(prof, float); th = np.append(th, th[0] + 2 * np.pi); n = len(th) - 1; v = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; pc = Piece()
    V = np.array([(q * np.cos(a), y, q * np.sin(a)) for y, q in p for a in th]); T = np.array([((a - th[0]) / 2 / np.pi, x / v[-1]) for x in v for a in th]); j = np.arange(n); F = []
    for i in range(len(p) - 1): a = i * (n + 1) + j; F += [np.column_stack([a, a + n + 1, a + n + 2]), np.column_stack([a, a + n + 2, a + 1])]
    pc.put(V, T, np.vstack(F), pc.chart(2 * np.pi * r * 0.9, v[-1], mat), sa, row=1); k.emit(pc, upto)


def wheel(k, r, w, gap, arms=5, bare=False):
    """dual road wheel of the late T-55 ('starfish') round y: a pressed disc in one skin, five raised arms running out from the hub, sunk pockets between them (their openings are painted by
    the material 'wheel'), rubber tyres that lap over its rim. The disc's outer rings stand on the same angles as the tyre. The inner wheel is closed too. bare: the rubber has burnt off"""
    L = k.lod; rim = r - 2.4; h = w / 2; o = (gap + w) / 2 + h; q = -(gap + w) / 2; per = 5 if L == 0 else 4 if bare else 3
    sec = {5: [-9, 0, 9, 20, 52.0], 4: [-10, 10, 21, 51.0], 3: [-13, 13, 36.0]}[per]; up = {5: [1, 1, 1, 0, 0], 4: [1, 1, 0, 0], 3: [1, 1, 0]}[per]; even = 72 / per * (np.arange(per) - (1 if per == 5 else 0.5))
    if bare: even = 72 / (6 if r > 15 else 5) * (np.arange(6 if r > 15 else 5) - 0.5)          # a bare steel rim shows every corner: 30 sides, the pressing inside it as before
    turn = lambda s_: np.radians(np.concatenate([np.asarray(s_, float) * 5 / arms + 360 / arms * i for i in range(arms)])); hub, ins, out = turn([-18, 18.0]), turn(sec), turn(even); up = np.tile(up, arms)
    prof = [(0.16 * r, hub, 1.35, 1.35), (0.30 * r, hub, 0.6, 0.6), (0.385 * r, ins, -0.3, -2.6 if bare else -1.3), (0.71 * r, ins, -0.8, -2.9 if bare else -1.8), (rim - 1.1, out, -1.4, -1.4), (rim + 0.5, out, -0.8, -0.8)]
    if L: prof = prof[1:4] + prof[5:]
    with k.use(wr=r, wh=rim + 0.6, mud=0, dust=0.55, wear=0.8, td=1.5):          # wr, wh: the material works in rings round the hub, wh = half of what the chart shows
        V = [(0, o + 1.5, 0)]; F = []; at = []
        for f, th, a, b in prof:
            u = up if len(th) == len(up) else np.ones(len(th)); at.append((len(V), len(th), th)); V += [(f * np.cos(t), o + (a if x else b), f * np.sin(t)) for t, x in zip(th, u)]
        s0, m, _ = at[0]; F += [(0, s0 + (j + 1) % m, s0 + j) for j in range(m)]
        for (a, m, ta), (b, n, tb) in zip(at[:-1], at[1:]):          # stitch two rings, however many points each has: always on with the nearer one
            i = j = 0
            while i < m or j < n:
                A, B_ = a + i % m, b + j % n; ga, gb = (ta[(i + 1) % m] + 2 * np.pi * ((i + 1) // m) if i < m else 1e9), (tb[(j + 1) % n] + 2 * np.pi * ((j + 1) // n) if j < n else 1e9)
                if gb <= ga: F.append((A, b + (j + 1) % n, B_)); j += 1
                else: F.append((A, a + (i + 1) % m, B_)); i += 1
        V = np.array(V); pc = Piece(); pc.put(V, 0.5 + 0.5 * V[:, [0, 2]] / (rim + 0.6), np.array(F), pc.chart(2 * rim + 1.2, 2 * rim + 1.2, 'wheel'), 70.0); k.emit(pc, 3)
        if bare: 
            with k.use(wh=0): band_(k, [(o - w, 4.6), (o - w, rim + 0.4), (o - 0.8, rim + 0.5)], out, 'wheel', rim)
        else:
            with k.use(td=1.0): band_(k, [(o - w, r - 0.2), (o - 0.8, r - 0.1), (o, r - 0.9), (o - 1.5, rim - 0.5)] if L == 0 else [(o - w, r - 0.2), (o - 0.2, r - 0.2), (o - 1.5, rim - 0.5)], out, 'rubber', r)
        old = getattr(k, 'min_sides', None); k.min_sides = 8 if not bare else 28 if bare == 2 else 18 if r > 15 else 15; n = 14 if L == 0 else 12 if bare else 16
        with k.use(td=0.2, wh=rim if not bare else 0): bare or k.turn([(q - h + 0.5, 0), (q - h + 0.5, rim)], 'wheel', n, axis='y', upto=2); k.turn([(q - h + 0.5, rim - 0.2), (q - h, r - 0.3), (q + h, r - 0.3), (q + h, r * 0.55)] if not bare else [(q - h, 0), (q - h, rim + 0.5), (q + h, rim + 0.5), (q + h - 1, 4.0)], 'wheel' if bare else 'rubber', n, axis='y', upto=2)
    k.min_sides = 6
    del k.min_sides
    if old: k.min_sides = old


def gear(k):
    """everything of the left track but the belt: goes into track_l; track_r is its mirror"""
    if k.lod > 1:
        with k.use(shade=SHADE['gear'][k.lod]): return gear_far(k)
    with k.use(mud=15, dust=1.0, wear=1.3):
        with k.tag('wheels'):
            for i, x in enumerate(WX):
                with k.at((x, TY, WZ), R('y', 23 * i)), k.inst('wheel'): wheel(k, WR, 6.6, 5.0)
        with k.tag('idler'), k.at((IDLER[0], TY, IDLER[1])): wheel(k, IR, 5.0, 5.6)
        with k.tag('sprocket'), k.at((SPROCKET[0], TY, SPROCKET[1])), k.use(td=0.8): k.sprocket(TEETH, PR, 3.6, 17.0, n=16 if k.lod == 0 else 14)
        with k.tag('arms'):          # swing arms from the hull to the axles, trailing; the first and last with a shock absorber
            for i, x in enumerate(WX):
                f = -1 if i else 1
                with k.at((x, 0, WZ)), k.use(td=0.4), k.inst('arm%d' % (i > 0)): k.armour([(2.6, 45, -2.6), (-2.6, 45, -2.6), (-2.6 - 17 * f, 45, 5.5), (2.4 - 17 * f, 45, 7.5), (2.2, 49, -2.2), (-2.2, 49, -2.2), (-2.2 - 17 * f, 47, 5.8), (2.2 - 17 * f, 47, 7.2)],
                    [(0, 1, 2, 3), (7, 6, 5, 4), (4, 5, 1, 0), (5, 6, 2, 1), (6, 7, 3, 2), (7, 4, 0, 3)], 'dark', 0, upto=0)


SHADE = dict(hull=(1, 0.965, 0.95, 0.90), turret=(1, 0.98, 0.98, 0.93), barrel=(1, 0.95, 0.93, 0.89), roof_mg=(1, 0.86, 0.95, 0.75), gear=(1, 1, 1.07, 1.10))          # measured with check.py --only jump


def gear_far(k):
    """LOD2 and 3: each wheel one closed drum, arms and tyre painted on its face"""
    L = k.lod
    def drum_(r, w, gap, n, arms=5):
        o = gap / 2 + w; e = r - 2.4
        with k.use(wr=r, wh=r, wf=1, wp=18.0, mud=0, dust=0.9, wear=0.8):
            k.min_sides = n; k.turn([(o, r), (o - 2.0, r * 0.62), (o + 0.6, 0)] if L == 2 else [(o, r), (o, 0)], 'wheel', n, axis='y', upto=3); k.turn([(-o, r), (o, r)], 'rubber', n, axis='y', upto=3); k.turn([(-o, 0), (-o, r)], 'wheel', n, axis='y', upto=3); del k.min_sides
    with k.tag('wheels'):
        for i, x in enumerate(WX):
            with k.at((x, TY, WZ), R('y', 23 * i)), k.inst('w'): drum_(WR, 6.6, 5.0, (12, 8)[L - 2])
    with k.tag('idler'), k.at((IDLER[0], TY, IDLER[1])): drum_(IR, 5.0, 5.6, (10, 6)[L - 2])
    with k.tag('sprocket'), k.at((SPROCKET[0], TY, SPROCKET[1])), k.use(mud=0, wear=1.2):
        k.min_sides = n = (14, 7)[L - 2]; k.turn([(9.8, PR + 1.0), (8.6, PR - 1.6)] if L == 2 else [(9.8, PR + 1.0), (9.4, PR - 2)], 'track', n, axis='y', upto=3); 
        if L == 2: k.turn([(8.6, PR - 1.6), (8.9, PR * 0.70)], 'paint', n, axis='y', upto=2); k.turn([(8.9, PR * 0.70), (9.4, PR * 0.40)], 'track', n, axis='y', upto=2); k.turn([(9.4, PR * 0.40), (10.6, 0)], 'paint', n, axis='y', upto=2)          # the greasy ring round the hub
        else:
            with k.use(shade=0.85): k.turn([(9.4, PR - 2), (9.8, 0)], 'paint', n, axis='y', upto=3)
        k.turn([(-9.8, PR + 1.0), (9.8, PR + 1.0)], 'track', n, axis='y', upto=3); k.turn([(-9.8, 0), (-9.8, PR + 1.0)], 'track', n, axis='y', upto=3); del k.min_sides


# ---------------------------------------------------------------- hull
REAR = -127.0                                                  # rear plate; the drums and the log behind it fill the box


def gz(x):
    """height of the glacis block's face at x"""
    return 61.2 - (x - 109) * (61.2 - 44.0) / 32.5


GN = np.array([0.468, 0, 0.884])                               # its normal


def hull(k, st=0):
    with k.use(shade=SHADE['hull'][k.lod]): return hull_(k, st)


def hull_(k, st):
    if k.lod > 1: return hull_far(k, st)
    both = lambda name: [((k.mirror() if s < 0 else k.at()), k.inst(name)) for s in S]; W = st == 2
    with k.tag('armour'), k.use(mud=18, wear=0.9):
        # one slab-sided box between the tracks: 60 degree glacis, deck at 58, engine deck falling a little to the rear
        P = [(137, 37), (101.5, 58), (-60, 58), (-123, 56), (REAR, 51), (-124, 29), (-116, 20), (110, 20)]; n = len(P)
        dk = [(x, y, 58 - max(0, -60 - x) * 0.03175) for x in np.arange(-119, -36, 8.2) for y in (-41.0, 41.0)] + [(-37.0, y, 58) for y in np.arange(-36, 37, 9.0)]
        with k.printed(dk, 0.7): k.armour([(x, -42.6, z) for x, z in P] + [(x, 42.6, z) for x, z in P], [list(range(n)), [n + i for i in range(n)][::-1]] + [[(i + 1) % n, i, n + i,
            n + (i + 1) % n] for i in range(n)], 'paint', 0.8, td={0: 0.3, 1: 0.3, 2: 0.15, 3: 0.7, 4: 0.8, 5: 0.7, 6: 0.5, 7: 0.6, 8: 0.12})          # with the rows of screws that hold the engine deck
        # BDD block on the glacis: a flat box of plates, 6 u thick, chamfered all round
        with k.use(td=1.15): k.prism([(142.5, -38), (142.5, 38), (139, 40), (107.5, 40), (107.5, -40), (139, -40)], [(141.5, -36.6), (141.5, 36.6), (138, 38.6), (109, 38.6), (109, -38.6),
            (138, -38.6)], [36.4, 36.4, 38.4, 55.8, 55.8, 38.4], [44.0, 44.0, gz(138), 61.2, 61.2, gz(138)], 'paint', 1.0, td={7: 0.02})
        for s in S: fender(k, s, st)
    with k.tag('glacis'):
        for a, b in [((k.mirror() if s < 0 else k.at()), k.inst('gl%d' % s)) for s in S]:          # own texels a side: the hits scorch each half differently
            with a, b:
                seam(k, (137, 42.75, 37.6), (102, 42.75, 58.2), (0, 1, 0), 0.7); seam(k, (138.5, 40.2, 39.0), (108, 40.2, 56.0), (0, 0.8, 0.6), 0.55)
                for x in (133, 113.5): eye(k, (x, 33.5, gz(x) - 0.3), (0, 1, 0), 2.2, 0.75, GN)
                for x, y in ((130, 13), (119, 22)):          # plugged filler holes
                    with k.at((x, y, gz(x)), geo.look_frame(GN)), k.printed([(0.8, 0, 0)], 1.2): k.turn([(-0.2, 3.0), (0.6, 2.8), (0.8, 0)], 'paint', 9, upto=0)
                # splash board: two sheets meeting in a point, on brackets
                k.armour([(117.6, 0, 55.6), (110.6, 37.5, 59.4), (111.8, 37.5, 58.8), (119.0, 0, 55.0), (115.6, 0, 63.8), (108.6, 37.5, 66.0), (109.6, 37.5, 66.0),
                    (116.8, 0, 63.8)], [(0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (4, 5, 6, 7)], 'paint', 0.25, upto=2)
                k.armour([(105.6, 20, 58.6), (105.6, 21, 58.6), (114.0, 21, 57.6), (114.0, 20, 57.6), (111.4, 20, 64.2), (111.4, 21, 64.2), (112.4, 21, 64.2), (112.4, 20, 64.2)],
                    [(0, 1, 5, 4), (1, 2, 6, 5), (3, 0, 4, 7), (4, 5, 6, 7)], 'paint', 0, upto=0)
        seam(k, (141.2, 0, gz(141.2) + 0.05), (109.3, 0, gz(109.3) + 0.05), GN, 0.6)
    with k.tag('nose'), k.use(mud=30):
        for a, b in both('nose'):
            with a, b: hook(k, (129.6, 29, 31.0))
        with k.at((124.4, 0, 29.4), R('y', 57.8)):          # spare links under a bar on the lower plate
            for i in range(3):
                with k.at((0, (i - 1) * 7.0, 1.2), R('z', 90)), k.inst('spare'): spare_link(k)
            box(k, -1.3, -12.5, 3.9, 1.3, 12.5, 4.8, 'paint', 0.3, axis='y', upto=0)
    with k.tag('ring'), (k.warp(yields) if W else k.at()): k.turn([(57.0, 46.8), (61.6, 45.6)] + ([(61.6, 40), (57.4, 40), (57.4, 0)] if W else []), 'inner' if W else 'paint', 36, axis='z', c=(*K.RING[:2], 0), upto=2)          # the turret's skirt hangs outside it, 1.2 u lower
    with k.tag('front'):
        for a, b in both('guard'):
            with a, b, hide(k, st and k.stack[-1][0][1, 1] > 0): guard(k, 119, 47.4, 141, 147.2, 38.5, 44.4, 72.6); k.mudflap(147.0, 46, 71.6, 32.5, 39.5, 1, 4)
        with hide(k, not st): bent_guard(k, st)
        # head lamps in their cages: white and black-out right, infra-red left
        for y, kd in ((-23.5, 'head'), (-32.5, 'cover'), (29.0, 'head')):
            with hide(k, st and y < 0): lamp(k, (122.5, y, gz(122.5) + 5.8), 3.7, kd, W)
        zz = gz(127)
        for i, (y0, y1) in enumerate(((-38, -18), (23.5, 34.5))):
            with hide(k, st and i == 0):
                k.pipe([(119.5, y0, gz(119.5)), (127.5, y0, zz + 3.5), (127.5, y0, zz + 11), (118, y0, zz + 14.6), (118, y1, zz + 14.6), (127.5, y1, zz + 11), (127.5, y1, zz + 3.5),
                    (119.5, y1, gz(119.5))], 0.5, 'paint', 5, steps=1, upto=0)
                for z in (3.5, 7.2): k.rod((127.5, y0, zz + z), (127.5, y1, zz + z), 0.45, 'paint', n=6, upto=0)
                for j in range(1, 3 - i): y = y0 + (y1 - y0) * j / (3 - i); k.pipe([(127.5, y, zz + 3.4), (127.5, y, zz + 11), (118, y, zz + 14.6)], 0.42, 'paint', 5, steps=1, upto=0)
        with hide(k, not st):          # the right cage torn off: two bent stubs and the foot of a lamp
            k.pipe([(119.5, -38, gz(119.5)), (126, -39, zz + 3.0), (129.5, -42, zz + 6), (129, -46, zz + 8.5)], 0.5, 'paint', 5 - k.lod, steps=2 - k.lod, upto=1); k.pipe([(119.5, -18, gz(119.5)), (125.5, -17, zz + 2.4), (126.5, -13, zz + 2.2)], 0.5, 'paint', 5 - k.lod, steps=2 - k.lod, upto=1)
            k.turn([(0, 1.5), (2.4, 1.2), (2.9, 0)], 'dark', 8, axis='z', c=(121.6, -27, gz(121.6) - 0.3), upto=0)
        # driver's hatch with a raised rim, two vision blocks, battery cover
        k.turn([(57.8, 14.0), (59.0, 13.6), (59.2, 11.8)], 'paint', 20, axis='z', c=(87, 22, 0), upto=0)
        if not W:
            with k.use(scuff=0.55): k.hatch((87, 22, 58.4), 12.4, 1.8, yaw=90, dome=1.4)
        else: wreck_lid(k, (87, 22, 58.4), 12.4, 118, 90)
        if W: k.turn([(59.0, 12.0), (58.15, 11.5), (58.15, 0)], 'pit', 16, axis='z', c=(87, 22, 0), upto=1)
        for y in (15.5, 28.5): k.periscope((101.0, y, 58.0), 0, 6.0, 3.4, 3.2)
        with k.printed([(x, y, 58.6) for x in (77, 83.5, 90) for y in (-28, -8)], 0.8): k.ext(rounded(rect(75, -30, 92, -6), 2, 1), 57.8, 58.6, 'paint', 'z', 0.3, 0, caps=(0, 1), upto=0)
    with k.tag('deck'), k.use(oil=0.7, wear=0.9), k.at((-60.0, 0, 58), R('y', -1.818)): (burst_deck if W else deck)(k, both, st)
    with k.tag('fenders'):
        for i, x in enumerate((64, 24, -16)):          # flat fuel tanks on the right, joined by a pipe
            with k.at((x, 0, 0)), k.inst('cell'), hide(k, st and i == 1 or W): fuel_cell(k, 0, 37, -68.8, -46.8, 48.2, 57.4)
        with hide(k, not st): crushed(k, 24, 61, -68.8, -46.8, 48.2, 57.4, 5, st)
        with k.at((-26, 0, 0), R('z', 180)), k.inst('cell'), hide(k, W): fuel_cell(k, -37, 0, -68.8, -46.8, 48.2, 57.4)          # and one on the left
        if W: crushed(k, 64, 101, -68.8, -46.8, 48.2, 57.4, 11, st); crushed(k, -16, 21, -68.8, -46.8, 48.2, 57.4, 12, st); crushed(k, -26, 11, 46.8, 68.8, 48.2, 57.4, 13, st)
        else: k.pipe([(-17, -50, 50.5), (30, -45.6, 50.5), (62.5, -45.6, 50.5), (100, -45.0, 50.5)], 0.6, 'dark', 6, steps=1, upto=0)
        with k.use(wear=0.8), hide(k, W): bin_(k, -58, -69.5, 48.2, -20, -47, 57.2, side=-1, press='cross')
        with k.use(wear=0.8): bin_(k, 60, 47, 48.2, 102, 69.0, 57.4, press='cross', latches=3); bin_(k, 14, 47, 48.2, 57, 69.0, 56.6)
        # exhaust on the left rear: louvred outlet in a cast box, heat shield over it
        with k.use(heat=0.9, rust=0.7): box(k, -104, 47.5, 48.1, -72, 69.0, 55.0, 'paint', 1.2, axis='x', upto=2)
        if k.lod == 0: k.louvre((-88, 69.0, 51.8), 27, 6.4, 4, R('z', 90), 1.8, 'exhaust')
        else:
            with k.use(gr=(1, 0.9, 1.1, 27, 6.4), heat=1): box(k, -101.5, 68.6, 48.6, -74.5, 70.6, 55.0, 'grate', 0, axis='y', upto=1)
        with hide(k, W): k.ext([(47.5, 55.6), (69.8, 55.6), (71.6, 54.4), (71.6, 55.0), (70.2, 56.4), (47.5, 56.4)], -103, -73, 'paint', 'x', 0.15, 0, upto=1)
        # tools on the right rear, jack block
        if not W:
            box(k, -104, -68, 48.2, -96, -48, 54.0, 'wood', 0.5, axis='y', upto=1); [box(k, -104.4, y - 0.8, 48, -95.6, y + 0.8, 54.5, 'dark', 0.2 * (k.lod == 0), axis='x', upto=1) for y in (-63, -53)]
            k.shovel((-94.5, -64.5, 48.4), (1, 0, 0), (0, 0, 1), 33); k.axe((-92, -51, 49.0), (1, 0, 0), (0, 0, 1), 30); k.crowbar((-93, -57.6, 48.4), (1, 0, 0), (0, 0, 1), 34)
        if not W: left_load(k)
        for x in (110, 62.5, 22.5, -18, -64, -110):          # stiffening beads across the sheet
            for s in S: box(k, x - 0.6, s * 43, 47.9, x + 0.6, s * 72.0, 48.75, 'paint', 0, 0, axis='y', upto=0, caps=(0, 0))
        for s in S:
            with hide(k, st and s > 0 or W): tow(k, [(110, s * 64.5, 49.4), (104, s * 70.8, 50.0), (78, s * 71.7, 51.6), (30, s * 71.5, 50.6), (-15, s * 71.5, 51.4), (-55, s * 71.2, 50.6), (-66.5, s * 66.0, 49.6)], eyes=(1, 1), clamps=(0.2, 0.62))
        with hide(k, st != 1): tow(k, [(-66.5, 66.0, 49.6), (-55, 71.2, 50.6), (-15, 71.5, 51.4), (18, 71.8, 50.9), (34, 74.2, 45), (42, 76.0, 33), (47, 77.5, 20)], eyes=(1, 1), clamps=(0.2,))          # torn from its clamps, hanging down the side
    with k.tag('rear'), k.use(mud=26):
        for a, b in both('rear'):
            with a, b:
                guard(k, -121.6, 47.4, -132, -136.5, 43.5, 44.4, 72.6, (0.22, 0.70)); hook(k, (-124.2, 30, 27.5), 180); k.marker((-134, 64, 50.0), size=(1.6, 3.6, 2.4))
                k.rod((-134.5, 64, 45), (-134.5, 64, 49.5), 0.7, 'dark', n=6, upto=0)
        for s in S:          # fuel drums on brackets; the right one mirrored, so that outer end meets outer end
            with (k.mirror() if s < 0 else k.at()), k.at((-138.9, 21.5, 49.7)), k.inst('drum'):
                with k.use(mud=0, wear=1.0), hide(k, W): drum(k, -19.5, 19.5, 9.9)
                for e in (-11.0, 11.0):
                    with hide(k, W): k.turn([(e - 1.1, 10.75), (e + 1.1, 10.75)], 'dark', 18, axis='y', upto=1)
                    k.ext([(9.0, -8.5), (14.5, -14), (14.5, 5), (10.6, 3), (9.4, -3), (6.5, -8.0)], e - 0.8, e + 0.8, 'paint', 'y', 0.2, 0, upto=1)
        if W: burst_drum(k, (-138.9, 21.5, 49.7))
        # unditching log under the drums
        rng = np.random.RandomState(8); lg = 12 if not W else 9; th = -np.arange(lg) * 2 * np.pi / lg; C = np.array([-139.2, 0, 33.6]); y1 = 58 if not W else 9
        k.loft([np.column_stack([w * np.cos(th) * (1 + 0.05 * np.cos(3 * th + p)), np.full(lg, y), w * np.sin(th) * (1 + 0.05 * np.cos(3 * th + p))]) + C + [0.4 * o, 0, 0] for y, w, p, o in
            zip(np.linspace(-58, y1, 8), 4.25 * rng.uniform(0.90, 1.06, 8) * (1 if not W else np.r_[[0.85] * 3, 0.8, 0.75, 0.66, 0.5, 0.2]), rng.uniform(0, 1.5, 8), rng.uniform(-1, 1, 8))], 'bark', caps=(0, 0), split=2)
        if not W: k.turn([(57.5, 4.0), (58.1, 3.9), (58.1, 0)], 'wood', 12, axis='y', c=C, upto=2)
        k.turn([(-58.1, 0), (-58.1, 3.9), (-57.5, 4.0)], 'bark' if W else 'wood', 12, axis='y', c=C, upto=2)
        for y in (-38, 38): k.turn([(y - 1.0, 5.1), (y + 1.0, 5.1)], 'dark', 12, axis='y', c=C, upto=1); box(k, -136, y - 1, 31.5, -123.5, y + 1, 33.5, 'dark', 0.3, axis='x', upto=0)
    with k.tag('skirts'), k.use(mud=30):
        for s in S:
            with (k.mirror() if s < 0 else k.at()), k.inst('skirt'): burnt_skirts(k, s) if W else skirts(k, s, st)
    with k.tag('hits'), hide(k, not st):
        for i, (c, n, r) in enumerate(HOLES['hull']): crater(k, c, n, r, seed=i, fine=W)


def left_load(k):
    """what the crew has strapped to the free sheet on the left, before the exhaust: a tube of the wading snorkel on two clamps, its folded cover beside it. On the right, behind the wooden block, the pail"""
    with k.at((-65.5, 60.3, 51.5)), k.use(shade=0.86, wear=1.2, dust=1.3):
        k.turn([(0, 1.8), (0, 3.2), (1.7, 3.2), (1.7, 2.5), (37, 2.5), (37, 0)], 'paint', 11, upto=1); k.turn([(0.8, 0), (0.8, 1.9)], 'pit', 11, upto=0)
        for x in (8.5, 29): box(k, x - 0.9, -3.0, -3.4, x + 0.9, 3.0, 2.9, 'dark', 0, axis='x', upto=0)
    k.ext(rounded(rect(-63, 48.2, -30, 56.8), 3.2, 2), 48.2, 53.4, 'canvas', 'z', 1.7, 0, caps=(0, 1), upto=1)
    for x in (-55.5, -38): box(k, x - 0.8, 47.9, 48.2, x + 0.8, 57.1, 53.7, 'strap', 0, axis='y', upto=0)
    dn = [K.dent((-118.0, -55.5, 53.4), 4.0, 1.5, (1, -0.25, 0)), K.dent((-116.0, -60.5, 57.6), 3.0, 1.2, (0.7, 0.4, -0.6))]          # the pail, upside down under a strap: rolled rim, two dents, its wire bail let down behind it
    with k.at((-113.0, -57.5, 48.2), R('z', 14)), k.use(mud=0), k.warp(lambda V: dn[1](dn[0](V))): k.turn([(0, 5.5), (0, 6.3), (0.8, 6.3), (1.0, 5.5), (5.3, 4.85), (9.8, 4.1), (9.8, 0)] if k.lod == 0 else [(0, 5.9), (9.8, 4.1), (9.8, 0)], 'zinc', 11 if k.lod == 0 else 8, axis='z', upto=1)
    with k.at((-113.0, -57.5, 48.2), R('z', 14)): k.pipe([(0.4, -6.3, 0.9), (-5.2, -5.2, 0.5), (-8.2, 0, 0.5), (-5.2, 5.2, 0.5), (0.4, 6.3, 0.9)], 0.32, 'dark', 4, steps=1, upto=0); k.pipe([(0.6, -7.4, 0.1), (0.6, -4.3, 9.7), (0.6, 0, 10.2), (0.6, 4.3, 9.7), (0.6, 7.4, 0.1)], 0, 'strap', steps=1, sec=rect(-0.75, -0.18, 0.75, 0.18), up=(1, 0, 0), caps=False, upto=0)


def fender(k, s, st=0):
    """fender sheet over a track, one smooth plate; burnt out it has sagged and buckled between its brackets"""
    if st < 2: k.armour([(x, s * y, z) for z in (47.2, 48.2) for x, y in ((-121.4, 42), (118.8, 42), (118.8, 72.6), (-121.4, 72.6))], [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)][::1],
        'paint', 0, td={0: 0.12, 1: 0.8, 2: 0.2, 4: 0.6}); return
    m = (12, 7, 7)[k.lod - 1]; X = np.linspace(-121.4, 118.8, m); g = np.random.RandomState(20 + s); w = np.interp(X, np.linspace(-121.4, 118.8, 15), g.uniform(-1, 1, 15)); Y = np.array([42.6, 53, 63, 72.6]); q = lambda y: ((y - 42.6) / 30) ** 1.6
    G = np.array([[(x, s * (y + 0.8 * w[i] * q(y)), 48.0 - 0.45 * q(y) * (2.2 + 2.4 * w[i] + 1.6 * np.sin(x * 0.11 + s))) for y in Y] for i, x in enumerate(X)]); sheet(k, G if s > 0 else G[:, ::-1], 'paint', 0.9, upto=3, edge=k.lod < 3)


def bent_guard(k, st):
    """the left front mudguard after a hit: folded up and in, its outer corner torn off, the flap gone"""
    nx, ny = (9, 7) if k.lod == 0 else (6, 5) if k.lod == 1 else (4, 4); u = np.linspace(0, 1, nx); v = np.linspace(0, 1, ny); G = np.zeros((nx, ny, 3)); f = 1.0 if st < 2 else 1.5
    for i, a in enumerate(u):
        for j, b in enumerate(v): G[i, j] = 118.8 + 25 * a - 5 * f * a * a * b, 44.4 + 28.2 * b - 3 * a * b, 47.6 - 7.0 * a * a * (1 - b) + f * (7.5 * a * a * b * b + 1.6 * a * np.sin(b * 7 + 1) + 0.8 * np.sin(a * 9) * b)
    keep = ~((u[:-1, None] > 0.55) & (v[None, :-1] > 0.62)) if k.lod < 2 else None
    with k.use(thin=1.0, torn=0.55, mud=0, dust=0.5): sheet(k, G, 'paint', 0.7, keep, upto=3)


def crushed(k, x0, x1, y0, y1, z0, z1, seed, st=1):
    """a flat fuel tank that burst: its shell blown open along the top and pressed in, one can see into it"""
    g = np.random.RandomState(seed); L = k.lod; m = (10, 5, 4)[min(L, 2)] if st < 2 else 5 if L < 3 else 4; X = np.linspace(x0, x1, m); pr = np.array([(y1, z0), (y1, z0 + 0.62 * (z1 - z0)), (y1 - 1.2, z1 - 1), (y1 - 0.3 * (y1 - y0), z1), (y0 + 0.36 * (y1 - y0), z1), (y0 + 1.2, z1 - 1), (y0, z0 + 0.62 * (z1 - z0)), (y0, z0)])[::-1]
    if L > 2: pr = pr[[0, 2, 3, 4, 5, 7]]
    n = len(pr); G = np.zeros((m, n, 3)); f = 1.0 if st == 1 else 1.7
    if st == 2:          # burnt out: the same dents at every level
        class one:
            T = np.random.RandomState(seed).uniform(0, 1, (400,)); c = 0
            def uniform(s, a, b, *z): s.c += 1; return a + (b - a) * s.T[s.c] if not z else a + (b - a) * np.random.RandomState(seed + 90).uniform(0, 1, (5, 8, 2))[:m, [0, 2, 3, 4, 5, 7] if L > 2 else slice(None)]
        g = one()
    for i, x in enumerate(X):
        t = np.sin(np.pi * np.clip((x - x0) / (x1 - x0), 0.06, 0.94))
        for j, (y, z) in enumerate(pr):
            if st == 2: g.c = 24 * round(i * 4 / (m - 1)) + 3 * ((0, 2, 3, 4, 5, 7)[j] if L > 2 else j)
            h = (z - z0) / (z1 - z0); G[i, j] = x + g.uniform(-1, 1) * h * 0.8, y + f * h * g.uniform(-1.1, 1.1) * t, z - f * h * t * (g.uniform(0.6, 2.8) + (1.8 if 2 <= j <= 5 else 0))
    keep = np.ones((m - 1, n - 1), bool); c = (m - 1) // 2
    if L < 2 or L == 2 and st == 2: keep[c - 1:c + 1, 3] = False; keep[c, 2] = False; G[c, 3, 2] += 3.4; G[c, 4, 2] += 2.4; G[max(c - 1, 0), 4, 2] += 1.8; e = g.uniform(-1, 1, (m, n, 2)) * [2.2, 2.0] * (np.abs(np.arange(m) - c - 0.2) < 1.9)[:, None, None]; G[1:-1, 2:5, :2] += e[1:-1, 2:5]          # the tear, its lips standing up, no two edges parallel
    with k.use(thin=0.8, aof=0.30, torn=1.0, mud=0, dust=0.3, **({'ashy': 1.0} if st == 2 else {})): sheet(k, G, 'paint', 0.5, keep, upto=3, edge=L < 3)
    k.ext(rect(x0 + 1, y0 + 1, x1 - 1, y1 - 1), z0, z0 + 0.4, 'pit', 'z', 0, 0, caps=(0, 1), upto=1 if st < 2 else 2)          # soot on the floor of it
    for i, sg in ((0, -1), (m - 1, 1)):          # ends
        q = G[i]; pc = Piece(); p = q[:, 1:]; lo = p.min(0); ex = np.ptp(p, axis=0); p2 = p[::-1]; tr = np.array(geo.ear_clip(p2)).reshape(-1, 3) if geo.poly_area(p2) > 0 else np.array(geo.ear_clip(p)).reshape(-1, 3); v = q[::-1] if geo.poly_area(p2) > 0 else q
        pc.put(v, (v[:, 1:] - lo) / ex, tr if sg > 0 else tr[:, ::-1], pc.chart(*ex, 'paint')); k.emit(pc, 3)


def deck(k, both, st=0):
    """engine deck in its own falling frame: access plate with its two lids, radiator louvres, fan outlet, filler caps. Damaged: a slat grille stove in, one lid torn open"""
    pts = [(x, y, 1.1) for x in (-27.5, -4.5) for y in np.arange(-30, 31, 10)] + [(-16, y, 1.1) for y in (-32.5, 32.5)]
    with k.printed(pts, 0.75), k.use(scuff=0.4): k.ext(rounded(rect(-29.5, -34, -2.5, 34), 3, 2), -0.4, 1.1, 'paint', 'z', 0.4, 0, caps=(0, 1), upto=2)
    for a, b in both('eng'):
        with a, b:
            lo = st and k.stack[-1][0][1, 1] > 0
            with hide(k, lo): lid(k)
            for y in (12, 25): k.rod((-2.6, y - 2, 0.9), (-2.6, y + 2, 0.9), 0.8, 'paint', n=7, upto=0)
            with hide(k, lo): grille(k, -44.5, 1.2, -31.5, 35, 0, 5)          # radiator louvres
            k.turn([(-0.2, 3.2), (1.2, 3.1), (1.9, 2.4), (1.9, 0)], 'paint', 14, axis='z', c=(-53, 31, 0), upto=0); eye(k, (-59, 38.5, 0), (1, 0, 0))
    box(k, -45.0, -0.9, -0.2, -31.0, 0.9, 2.6, 'paint', 0.3, axis='x', upto=0); grille(k, -59.5, -24, -47, 24, 0, 5)          # fan outlet
    k.turn([(-0.2, 4.4), (0.9, 4.3), (1.5, 3.4), (1.5, 0)], 'paint', 16, axis='z', c=(-16, 0, 1.0), upto=0)
    with hide(k, not st):          # left half: the frame of the louvres round a black hole, bent slats, the lid torn off its bolts
        blown(k, -44.5, 1.2, -31.5, 35, 31 + st)
        with k.at((-15, 21, 1.6), R('z', 14) @ R('x', 9) @ R('y', -5)), k.inst('lid2'): lid(k, 1)


def lid(k, upto=0):
    k.ext(rounded(rect(-25, 8, -7, 28), 2.4, 1) - np.array([0, 0]), 1.0, 1.75, 'paint', 'z', 0.5, 0, caps=(0, 1), upto=upto) if not upto else k.ext(rounded(rect(-9, -10, 9, 10), 2.4, 1), 0, 0.8, 'paint', 'z', 0.2, 0, caps=(1, 1), upto=1)
    if not upto: k.rail([(-20, 18, 1.4), (-20, 18, 3.4), (-12, 18, 3.4), (-12, 18, 1.4)], 0.45, upto=0)


def blown(k, x0, y0, x1, y1, seed, n=4):
    """a deck opening whose grille is gone: frame, darkness, what is left of the slats bent out of it"""
    k.ext(rect(x0 + 0.6, y0 + 0.6, x1 - 0.6, y1 - 0.6), 0.02, 0.35, 'pit', 'z', 0, 0, caps=(0, 1), upto=3)
    for a in ((x0, y0, x1, y0 + 1.3), (x0, y1 - 1.3, x1, y1), (x0, y0 + 1.3, x0 + 1.3, y1 - 1.3), (x1 - 1.3, y0 + 1.3, x1, y1 - 1.3)): k.ext(rect(*a), 0, 2.0, 'paint', 'z', 0.2, 0, caps=(0, 1), upto=1)
    g = np.random.RandomState(seed)
    for i in range(n):
        x = x0 + 2.6 + (x1 - x0 - 5.2) * i / (n - 1); a, b = (y0 + 1, y0 + g.uniform(9, 20)) if i % 2 else (y1 - 1, y1 - g.uniform(6, 18)); t = np.linspace(0, 1, 5); k.pipe([(x + g.uniform(-0.6, 1) * q * 1.5, a + (b - a) * q, 1.0 + g.uniform(2.5, 6.5) * q ** 2 * (1 if i else -0.05)) for q in t], 0, 'paint', steps=1,
            sec=rect(-0.75, -0.2, 0.75, 0.2), upto=1)


def blown_far(k, x0, y0, x1, y1, seed, n=4):
    """blown() for the wreck's LOD1: the same frame in one strip, the same bent slats as flat bands, few and closed"""
    k.ext(rect(x0 + 1.2, y0 + 1.2, x1 - 1.2, y1 - 1.2), 0.02, 0.35, 'pit', 'z', 0, 0, caps=(0, 1), upto=2)
    c = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]; m = np.array([(x0 + x1) / 2, (y0 + y1) / 2]); G = [[(*(np.array(p) - np.sign(p - m) * w), z) for w, z in ((0, 0), (0, 2.0), (1.4, 2.0), (1.4, 0.2))] for p in c]; sheet(k, G, 'paint', td=(1, 0), sa=30, upto=2, edge=False, under=False)
    g = np.random.RandomState(seed)
    for i in range(n):
        x = x0 + 2.6 + (x1 - x0 - 5.2) * i / (n - 1); a, b = (y0 + 1, y0 + g.uniform(9, 20)) if i % 2 else (y1 - 1, y1 - g.uniform(6, 18)); P = np.array([(x + g.uniform(-0.6, 1) * q * 1.5, a + (b - a) * q, 1.0 + g.uniform(2.5, 6.5) * q ** 2 * (1 if i else -0.05)) for q in np.linspace(0, 1, 5)])[[0, 2, 4]]          # blown()'s own numbers
        sheet(k, [[p + [e, 0, 0.2] for e in ((-0.85, 0.85) if b > a else (0.85, -0.85))] for p in P][::-1], 'paint', 0.35, td=(1, 0.5), upto=2, edge=False)


def burst_deck(k, both, st):
    """engine deck of the wreck: the big plate thrown up and across, both radiator openings and the fan outlet black holes, a warped grille over one"""
    with k.warp(lambda V: caught(V)), k.at(*W_PLATE), k.use(ashy=1.0):
        x = np.linspace(-14, 14, 5); y = np.linspace(-33, 33, 9); g = np.random.RandomState(3); sheet(k, [[(a, b, 1.6 * np.sin(b * 0.07 + 0.5) + 1.0 * np.sin(a * 0.2) + 0.4 * g.uniform(-1, 1)) for b in y] for a in x], 'paint', 1.0, upto=3)
    k.ext(rounded(rect(-28, -32, -4, 32), 3, 1), 0.02, 0.4, 'pit', 'z', 0, 0, caps=(0, 1), upto=3)
    blown(k, -44.5, 1.2, -31.5, 35, 41); blown(k, -44.5, -35, -31.5, -1.2, 42, 3); blown(k, -59.5, -24, -47, 24, 43, 3)
    for a, b in both('eng'):
        with a, b: k.turn([(-0.2, 3.2), (1.2, 3.1), (1.9, 2.4), (1.9, 0)], 'paint', 10, axis='z', c=(-53, 31, 0), upto=1)
    with k.at((-52, 9, 3.6), R('z', -24) @ R('x', 9)), k.use(gr=(0, 1.3, 2.0, 12.5, 40), ashy=1.0): k.box(-6, -19, 0, 6, 19, 1.3, 'grate', 0.2, axis='y', upto=1)


def burst_drum(k, c, y0=-19.5, y1=19.5, r=9.9):
    """one of the fuel drums, split along its top by the fire"""
    m, n = (7, 14) if k.lod < 2 else (4, 9) if k.lod == 2 else (3, 9); g = np.random.RandomState(9).uniform(-1, 1, (7, 16)); at = lambda i: np.interp(np.linspace(0, 1, n), np.linspace(0, 1, 16), g[int(round(6 * i / (m - 1)))]); G = np.zeros((m, n, 3)); t = np.radians(np.linspace(128, 452, n))
    for i, y in enumerate(np.linspace(y0, y1, m)):
        b = np.sin(np.pi * i / (m - 1)); q = r * (1 + 0.07 * at(i)); e = np.abs(np.linspace(-1, 1, n)) ** 5 * b * 5.5; G[i] = np.column_stack([(q + e) * np.cos(t), np.full(n, y), (q + e * 0.7) * np.sin(t) * (1 - 0.10 * b)])
    with k.at(c, R('x', -3)): sheet(k, G, 'paint', 0.45, upto=3); k.turn([(y0 + 0.9, 0), (y0 + 0.9, r - 0.3), (y0 + 1.3, r - 0.3), (y0 + 1.3, 0)], 'paint', 12, axis='y', upto=2)


def burnt_skirts(k, s, y=71.6, z1=48.0):
    """what a fire leaves of rubber skirts: the steel strip, warped, and on the right two charred rags"""
    m = 13 if k.lod < 2 else 5; g = np.random.RandomState(30 + s); X = np.linspace(-95, 117 if s < 0 else 44, m); w = np.interp(np.linspace(0, 1, m), np.linspace(0, 1, 13), g.uniform(-1, 1, 13)); sheet(k, [[(x, y - 1.2 + 1.3 * a, z - 1.8 + 1.4 * a - 1.2 * np.sin(x * 0.06)) for z in (z1 - 3.6, z1 - 0.8)] for x, a in zip(X[::-1], w)], 'paint', 0.6, upto=3, edge=k.lod < 3)
    if s < 0: [ragged(k, i, 2) for i in (2, 4)]




def hull_far(k, st=0):
    """LOD2 and LOD3: shapes of their own, few and closed, each with its own clean texels; nothing small that would leave a stain where it was"""
    L = k.lod; f = L == 2; W = st == 2; bx = lambda *a, **kw: k.box(*a, bev=0, corner=0, upto=3, **kw)
    with k.tag('armour'), k.use(mud=18, wear=0.8):
        P = [(137, 37), (101.5, 58), (-60, 58), (-123, 56), (REAR, 51), (-124, 29), (-116, 20), (110, 20)]; n = len(P)
        k.armour([(x, -42.6, z) for x, z in P] + [(x, 42.6, z) for x, z in P], [list(range(n)), [n + i for i in range(n)][::-1]] + [[(i + 1) % n, i, n + i, n + (i + 1) % n] for i in range(n)], 'paint', 0, td={0: 0.5, 1: 0.5, 8: 0.25}, upto=3)
        c = 2.0 if f else 0; lo = [(142.5, -38), (142.5, 38), (139, 40), (107.5, 40), (107.5, -40), (139, -40)] if f else [(142.5, -39), (142.5, 39), (107.5, 40), (107.5, -40)]
        k.prism(lo, [(x - 1.2 * (x > 120) + 1.2 * (x < 120), y * 0.966) for x, y in lo], [36.4, 36.4, 38.4, 55.8, 55.8, 38.4] if f else [36.4, 36.4, 55.8, 55.8], [44.0, 44.0, gz(138), 61.2, 61.2, gz(138)] if f else [44, 44, 61.2, 61.2], 'paint', 0, open_=('bottom',) if not f else (), upto=3)
        for s in S:          # fender and both mudguards, one bent sheet
            q = [(146.9, 38.6), (140.5, 44.4), (131, 47.2), (118, 48.2), (-121, 48.2), (-131, 46.6), (-136.2, 43.4)] if f else [(147, 38.6), (134, 46.8), (118, 48.2), (-121, 48.2), (-136.4, 43.6)]; bent = st >= 1 and s > 0
            for flap in (0, 1):          # 1: the bent front of the damaged tank
                with hide(k, flap != bent) if s > 0 else hide(k, flap == 1):
                    g = [(x, z) for x, z in q if x <= 118] if flap else q; Y = (44.4, 72.6) if s > 0 else (-72.6, -44.4); sheet(k, [[(x, y, z) for y in Y] for x, z in g][::-1], 'paint', 0.9 if f else 0.05, td=(1, 0.3), upto=3, edge=f)
            if s > 0:
                with hide(k, not bent): sheet(k, [[(118, 44.4, 48.2), (118, 72.6, 48.2)], [(131, 44.4, 46.4), (128, 71, 51.5)], [(140.5, 45, 41.5), (131, 66, 55.0)]], 'paint', 0.8, upto=3)
            if f:
                with hide(k, bent or W): k.box(146.6, s * 46, 32.5, 147.4, s * 71.6, 39.2, 'skirt', 0, 0, axis='y', upto=2)
        SB = [(117.6, 0, 55.6), (110.6, 37.5, 59.4), (111.8, 37.5, 58.8), (119.0, 0, 55.0), (115.6, 0, 63.8), (108.6, 37.5, 66.0), *([(109.6, 37.5, 66.0), (116.8, 0, 63.8)] if f else [(108.7, 37.5, 66.0), (115.7, 0, 63.8)])]          # LOD3: a wedge, its two plates meet on top
        k.armour(SB, [(0, 1, 5, 4), (2, 3, 7, 6), (4, 5, 6, 7)] if f else [(0, 1, 5, 4), (2, 3, 7, 6)], 'paint', 0, upto=3)
        with k.mirror(): k.armour(SB, [(0, 1, 5, 4), (2, 3, 7, 6), (4, 5, 6, 7)] if f else [(0, 1, 5, 4), (2, 3, 7, 6)], 'paint', 0, upto=3)
    with k.tag('ring'):
        k.min_sides = n = (18, 8)[L - 2]
        with k.warp(yields) if W else k.at(): k.turn([(57.0, 46.5), (61.8, 45.5)] + ([(61.6, 40), (57.6, 40), (57.6, 0)] if W else []), 'inner' if W else 'paint', n, axis='z', c=(*K.RING[:2], 0), upto=3)
        del k.min_sides
    with k.tag('front'):
        for y in (-32.5, -23.5, 29.0):
            with hide(k, st and y < 0):
                if f and W: lamp(k, (122.5, y, gz(122.5) + 5.8), 3.7, 'head', True)
                elif f: k.lamp((122.5, y, gz(122.5) + 5.8), 3.7, kind='head' if y != -32.5 else 'cover', guard=False)
        if not f:
            with hide(k, st): bx(119.5, -36, gz(122.5) + 2, 123.4, -20, gz(122.5) + 9.4, 'paint', axis='y')
            bx(119.5, 25.4, gz(122.5) + 2, 123.4, 32.6, gz(122.5) + 9.4, 'paint', axis='y')
        if f: k.min_sides = 10; k.turn([(57.8, 13.6), (60.0, 12.6), (60.8, 0)] if not W else [(57.8, 13.6), (59.0, 12.6), (58.3, 12), (58.3, 0)], 'paint' if not W else 'inner', 10, axis='z', c=(87, 22, 0), upto=2); del k.min_sides; bx(99.6, 12.6, 57.8, 102.2, 31.4, 61.0, 'paint', axis='y')
        if W and f:
            wreck_lid(k, (87, 22, 58.4), 12.4, 118, 90)          # the driver's lid where LOD 1 has it
    with k.tag('deck'), k.use(oil=0.7, wear=0.8), k.at((-60.0, 0, 58), R('y', -1.818)):
        if W:
            with k.warp(lambda V: caught(V)), k.at(*W_PLATE), k.use(ashy=1.0): sheet(k, [[(a, b, 1.6 * np.sin(b * 0.07 + 0.5)) for b in (-33, -10, 12, 33)] for a in ((-14, 4, 14) if f else (-14, 14))], 'paint', 1.0, upto=3)
            k.ext(rect(-28, -32, -4, 32), 0.02, 0.5, 'pit', 'z', 0, 0, caps=(0, 1), upto=3)
            if f:
                blown_far(k, -44.5, 1.2, -31.5, 35, 41); blown_far(k, -44.5, -35, -31.5, -1.2, 42, 3); blown_far(k, -59.5, -24, -47, 24, 43, 3)
                with k.at((-52, 9, 3.6), R('z', -24) @ R('x', 9)), k.use(gr=(0, 1.3, 2.0, 12.5, 40), ashy=1.0): k.box(-6, -19, 0, 6, 19, 1.3, 'grate', 0, 0, axis='y', upto=2)
            else: k.ext(rect(-44, -34.5, -32, 34.5), 0.02, 0.6, 'pit', 'z', 0, 0, caps=(0, 1), upto=3); k.ext(rect(-59, -23.5, -47.5, 23.5), 0.02, 0.6, 'pit', 'z', 0, 0, caps=(0, 1), upto=3)
        else:
            k.ext(rect(-29.5, -34, -2.5, 34), 0, 1.3, 'paint', 'z', 0, 0, caps=(0, 1), upto=3)
            if f: [k.ext(rounded(rect(-25, y, -7, y + 20), 2.4, 1), 1.2, 1.9, 'paint', 'z', 0, 0, caps=(0, 1), upto=2) for y in (-28, 8)]
            for s in S:
                with hide(k, st and s > 0): grille(k, -44.5, min(1.2 * s, 35 * s), -31.5, max(1.2 * s, 35 * s), 0, 5)
            grille(k, -59.5, -24, -47, 24, 0, 5)
            with hide(k, not st): k.ext(rect(-44.5, 1.2, -31.5, 35), 0.02, 0.9, 'pit', 'z', 0, 0, caps=(0, 1), upto=3)
    with k.tag('fenders'):
        if W: [crushed(k, x, x + 37, y, y + 22, 48.2, 57.4, i, 2) for i, (x, y) in enumerate(((64, -68.8), (24, -68.8), (-16, -68.8), (-26, 46.8)))]
        elif f:
            for i, x in enumerate((64, 24, -16)):
                with hide(k, st and i == 1): k.ext([(-68.8, 48.2), (-46.8, 48.2), (-46.8, 56), (-48.6, 57.4), (-67, 57.4), (-68.8, 56)], x, x + 37, 'paint', 'x', 0, 0, upto=2)
            with hide(k, not st): crushed(k, 24, 61, -68.8, -46.8, 48.2, 57.4, 5, st)
            k.ext([(46.8, 48.2), (68.8, 48.2), (68.8, 56), (67, 57.4), (48.6, 57.4), (46.8, 56)], -26, 11, 'paint', 'x', 0, 0, upto=2); bx(-58, -69.5, 48.2, -20, -47, 57.2, 'paint', axis='x')
        else: bx(-58, -69, 48.2, 101, -47, 57.0, 'paint', axis='x'); bx(-26, 47, 48.2, 11, 69, 57.0, 'paint', axis='x')
        if f: bx(60, 47, 48.2, 102, 69.4, 57.4, 'paint', axis='x'); bx(14, 47, 48.2, 57, 69.4, 56.6, 'paint', axis='x')
        else: bx(14, 47, 48.2, 102, 69.4, 57, 'paint', axis='x')
        with k.use(heat=0.9, rust=0.7): bx(-104, 47.5, 48.1, -72, 69.0, 56.2, 'paint', axis='x')
        if f and not W:
            with k.use(gr=(1, 0.9, 1.1, 27, 6.4), heat=1): k.box(-101.5, 68.6, 48.6, -74.5, 70.6, 55.0, 'grate', 0, 0, axis='y', upto=2)
            bx(-104, -68, 48.2, -96, -48, 54.0, 'wood', axis='y')
            for s in S:
                with hide(k, st and s > 0): k.pipe([(108, s * 66.5, 49.6), (78, s * 71.7, 51.6), (-15, s * 71.5, 51.2), (-66, s * 68.0, 49.8)], 0.9, 'cable', 3, steps=1, caps=False, upto=2)
    with k.tag('rear'), k.use(mud=26):
        if W: burst_drum(k, (-138.9, 21.5, 49.7))
        elif f:
            for s in S:
                k.min_sides = 10; k.turn([(s * 21.5 - 19.5, 0), (s * 21.5 - 19.5, 10), (s * 21.5 + 19.5, 10), (s * 21.5 + 19.5, 0)], 'paint', 10, axis='y', c=(-138.9, 0, 49.7), upto=2)
                for e in (-11, 11): k.turn([(s * 21.5 + e - 1.4, 10.4), (s * 21.5 + e + 1.4, 10.4)], 'dark', 10, axis='y', c=(-138.9, 0, 49.7), upto=2)
                del k.min_sides; bx(-133, s * 10, 40, -126, s * 33, 52, 'paint', axis='y')
        else: k.min_sides = 6; k.turn([(-41, 0), (-41, 10.4), (41, 10.4), (41, 0)], 'paint', 6, axis='y', c=(-138.6, 0, 49.7), upto=3); del k.min_sides; bx(-131, -30, 38, -125, 30, 52, 'paint', axis='y')
        k.min_sides = 7 if f else 5; k.turn([(-58, 0), (-58, 4.2), (58, 4.2), (58, 0)] if not W else [(-58, 0), (-58, 3.7), (-16, 3.4), (9, 0.8)] if f else [(-58, 0), (-58, 3.8), (9, 1.2)], 'bark', 7 if f else 5, axis='y', c=(-139.2, 0, 33.6), upto=3); del k.min_sides
    with k.tag('skirts'), k.use(mud=30):
        for s in S:
            with (k.mirror() if s < 0 else k.at()):
                if W: burnt_skirts(k, s); continue
                gone, torn = TORN[s]; bx(min(SX), 68.6, 45.2, max(SX), 70.2, 47.4, 'paint', axis='x')
                for i in range(len(SX) - 1):
                    X, Z, fn = panel(i, nx=3 if f else 2); zm = 38.0; G = [[(x, fn(x, z), z) for z in ((z0, zm, 47.6) if f else (z0, 47.6))] for x, z0 in zip(X, Z)][::-1]
                    with hide(k, st and i in gone + torn), k.use(td=1.0): sheet(k, G, 'skirt', 0.9, td=(1, 0.25), upto=3, edge=False)
                    if i in torn:
                        with hide(k, not st): ragged(k, i, st)


# ---------------------------------------------------------------- turret
DZ = np.array([0, 3, 8, 15, 22, 29, 34.5, 38, ROOF])
BA = np.array([14.5, 22, 31, 40, 49, 58, 67, 76, 85, 92])      # angles of the brow's sections


def dome(z):
    """half length and half width of the cast dome at height z"""
    return np.interp(z, DZ, [47, 51.5, 53, 52, 49, 44, 39, 34, 26.5]), np.interp(z, DZ, [46, 49.5, 51, 50, 47.5, 42.5, 38, 33, 25.5])


def dz(x, y):
    """height of the dome over a point of the turret's plan"""
    z = np.linspace(ROOF, 8, 200); a, b = dome(z); return float(z[np.argmax(((x + 3) / a) ** 2 + (y / b) ** 2 <= 1)])


def top_z(a): return np.interp(abs(a), [14, 70, 92], [31.0, 30.0, 27.0])          # height of the brow's upper edge


def brow_at(a, z):
    """a point on the brow armour's outer face: angle a from straight ahead (degrees), height z above the ring"""
    t = np.radians(a); f = np.interp(z, [4.6, 9.8, top_z(a) - 3.6], [1.0, 1.03, 0.875]); return np.array([66.5 * np.cos(t) * f - 3, 59.0 * np.sin(t) * f, z])


def skirt_ring(k, n=32, W=False):
    """drip ring under the turret's floor: hangs outside the hull's ring, so there is no daylight between the two at any distance. W: the thrown turret is seen from below: its floor is
    closed right across, at LOD0 with the opening of the fighting compartment sunk into it"""
    if W:
        F = {1: [(6.5, 0), (5.5, 37.0), (-0.4, 38.5), (-0.2, 46.6), (-1.7, 47.4)], 2: [(-0.9, 0), (-0.9, 46.4), (-1.7, 47.4)], 3: ()}[k.lod]
        with sided(k, (0, 21, 18, 10)[k.lod]):
            if k.lod < 3:
                with k.use(td=0.45): k.turn(F, 'inner', 12, axis='z', upto=3)
            k.turn([(-1.7, 47.4), (-1.7, 48.6), (-0.5, 49.4), (3.3, 48.4)] if k.lod == 1 else [(-1.7, 47.4), (-1.7, 48.6), (3.5, 49.2)] if k.lod == 2 else [(-1.4, 0), (-1.4, 48.6), (3.5, 49.4)], 'paint', 12, axis='z', upto=3)
        return
    k.turn([(0.6, 47.6), (-1.7, 47.6), (-1.7, 48.6), (-0.5, 49.4), (3.3, 48.4)] if k.lod < 2 else [(-1.7, 46.4), (-1.7, 48.4), (1, 49.4)][k.lod - 2:], 'paint', n, axis='z', upto=3)


def turret(k, st=0):
    with k.use(shade=SHADE['turret'][k.lod]): return turret_(k, st)


def turret_(k, st):
    if k.lod > 1: return turret_far(k, st)
    both = lambda name: [((k.mirror() if s < 0 else k.at()), k.inst(name)) for s in S]; W = st == 2
    with k.tag('shell'), k.use(cast=1.0, wear=0.8):
        with bored(k, *HATCH, 15.6, 20): k.loft([superloop(*dome(z), 48, 2.12, (-3, 0), max(z, 0.4)) for z in (DZ[[0, 2, 3, 4, 5, 6, 7, 8]] if k.lod == 0 else DZ[[0, 2, 4, 6, 7, 8]])], 'paint', caps=(0, 1), split=4)
        with k.use(wear=0.3, rust=0.1): k.weld([(np.cos(t) * 33 - 3, np.sin(t) * 32, dz(np.cos(t) * 33 - 3, np.sin(t) * 32) + 0.1) for t in np.linspace(0.35, 3.3, 9)], 0.55)          # seam of the roof plate
        with k.use(cast=0, td=0.5): skirt_ring(k, W=W)
        with hide(k, W), k.use(cast=0, td=0.05): k.turn([(0.5, 0), (0.5, 47.7)], 'paint', 16, axis='z', upto=1)          # floor under the crew's feet: only its colour is needed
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
            with (k.mirror() if s < 0 else k.at()), k.inst('joint%d' % s):
                for a in (37.5, 80.0): t = np.radians(a); seam(k, brow_at(a, 10.8), brow_at(a, top_z(a) - 3.8), (np.cos(t), np.sin(t), 0.4), 0.6)          # joints of the segments, own texels a side: one of them runs through a hit
    with k.tag('hatches'):
        # commander's cupola, left: blocks and the day/night sight in front
        if W: k.cupola((-12, 19, ROOF - 7.5), 15.2, 9.0, 8, skip=(0, 3, 4, 5))
        else:          # the kit's cupola without the throat, which the closed lid covers
            k.turn([(0.0, 16.0), (0.5, 16.0), (0.9, 15.4), (6.75, 14.29), (9.0, 13.07), (9.0, 11.0)], 'paint', 24, axis='z', c=(-12, 19, ROOF - 7.5))
            for a in (45, 90, 270, 315): q = np.radians(a); k.periscope((-12 + 13.98 * np.cos(q), 19 + 13.98 * np.sin(q), ROOF - 4.35), a, 4.4, 5.58, 2.2)
        if not W:
            with k.use(scuff=0.6): k.hatch((-12, 19, ROOF + 1.3), 12.2, 1.8, yaw=180, dome=1.2)
        else: wreck_lid(k, (-12, 19, ROOF + 1.3), 12.2, 104, 152)
        if W:
            with k.use(burn=2.0): k.turn([(ROOF + 1.4, 10.8), (ROOF + 0.15, 10.8), (ROOF + 0.15, 0)], 'pit', 16, axis='z', c=(-12, 19, 0), upto=1)          # the dome's roof goes on under the cupola: the opening is drawn flat on it, as LOD 1 has it
        with k.use(cast=0.5): box(k, 1.5, 13.8, ROOF - 5, 7.2, 24.2, ROOF + 4.8, 'paint', 1.2, axis='z', upto=2)
        box(k, 7.1, 15.2, ROOF - 1.2, 7.5, 22.8, ROOF + 3.4, 'glass', 0, 0, axis='x', upto=1); box(k, 6.8, 14.2, ROOF + 3.7, 9.0, 23.8, ROOF + 4.5, 'paint', 0.2, axis='y', upto=0)
        with hide(k, st): lamp(k, (5.0, 30.5, ROOF + 2.0), 2.6)
        # loader's hatch, right: open, one can look in; the ring of the heavy machine gun round it. Its lid lies back on the roof behind it: the gun must pass over it all round
        k.turn([(ROOF - 6, 18.4), (ROOF + 0.4, 17.8), (ROOF + 1.0, 18.6), (ROOF + 2.4, 18.6), (ROOF + 2.9, 18.0), (ROOF + 2.9, 14.6), (ROOF + 1.6, 14.6)] if not W else [(ROOF - 6, 18.4), (ROOF + 1.0, 18.4), (ROOF + 2.9, 18.2), (ROOF + 2.9, 14.6), (ROOF - 12, 14.6)], 'paint', 24 if k.lod == 0 else 18 if not W else 26, axis='z', c=(*HATCH, 0))
        if W:
            with k.use(td=0.3): k.turn([(ROOF - 11.9, 14.7), (ROOF - 26, 14.7), (ROOF - 26, 0)], 'pit', 14, axis='z', c=(*HATCH, 0), upto=2)
        else: loader_place(k)
        if not W:
            with k.use(scuff=0.4): k.hatch((*HATCH, ROOF + 2.4), 14.8, 1.8, open_=LID, dome=0, handle=False, shape=ring(14.8, 26) if k.lod == 0 else None)          # on its back: dome and outer handle would lie unseen under it
        else: wreck_lid(k, (*HATCH, ROOF + 2.4), 14.8, 64, -24)
        # gun arm: a cast bracket from the ring to the pivot, clamp screw
        if not W:
            k.ext(rounded([(1.5, ROOF + 0.4), (8.6, ROOF + 0.4), (9.2, ROOF + 4), (8.4, 56.0), (3.8, 56.0), (2.6, ROOF + 5)], [0, 0.8, 1.5, 0.6, 0.6, 1.5], 2), HATCH[1] - 2.0, HATCH[1] + 2.0, 'dark', 'y', 0.4, 0, upto=3)
            k.rod((6.0, HATCH[1] - 3.2, 49.5), (6.0, HATCH[1] + 3.8, 49.5), 1.0, 'dark', n=8, upto=0)
        box(k, 1.7, HATCH[1] - 6.5, ROOF + 0.6, 6.0, HATCH[1] + 6.5, ROOF + 3.6, 'dark', 0.5, axis='y', upto=1)
        k.periscope((9, -35, dz(9, -35) + 0.2), 0, 4.8, 3.8)          # loader's periscope
    with k.tag('sights'):
        # the gunner's sight under an armoured hood
        k.ext(rounded([(17, 32), (31, 30), (31, 41.6), (28.5, 43.2), (19, 42.4), (17, 40)], [0, 0, 0.8, 1.2, 1.5, 1.0], 1), 13.5, 25.5, 'paint', 'y', 0.9, 0, upto=2); box(k, 30.9, 15.2, 35.6, 31.4, 23.8, 41.0, 'glass' if not W else 'pit', 0, 0,
            axis='x', upto=1); box(k, 30.4, 14.2, 41.3, 33.4, 24.8, 42.2, 'paint', 0.2, axis='y', upto=0); [k.bolt((x, y, 42.8), (0, 0, 1), 0.6, 0.5, 'paint') for x in (21, 27) for y in (15.5, 23.5)]
        # infra-red searchlight right of the gun, with its cable
        with hide(k, st): lamp(k, (37.5, -19.5, 40.0), 5.6)
        with hide(k, not st), k.at((37.0, -19.5, 40.6), R('y', 24) @ R('x', 20)): k.turn([(-2.6, 0), (-2.2, 2.4), (-0.5, 4.6), (1.2, 5.6), (0.6, 5.0), (-1.0, 3.4), (-1.6, 0)], 'dark', 11, upto=1)          # shot out: a bent bowl
        k.ext(rounded([(27, 29), (38, 27), (37.5, 33), (33.5, 36.5), (30, 36.5)], 1.0, 1), -21.3, -17.7, 'paint', 'y', 0.4, 0, upto=1)
        k.pipe([(33.5, -19.5, 37.6), (30, -20, 37.4), (25, -22, dz(25, -22) + 0.5), (17, -25, dz(17, -25) + 0.3)], 0.55, 'dark', 6, steps=3, upto=0)
    with k.tag('smoke'):          # eight tubes on the left behind the brow (NVA layout), on two rails and two arms
        T = [(-3.0 - 7.4 * (i % 4), 55.0 + 3.6 * (i // 4) - 1.25 * (i % 4), 26.0 - 5.6 * (i // 4), 26 + 7 * (i % 4), 24) for i in range(8)]; g = np.random.RandomState(6).uniform(-1, 1, (8, 2))
        def smoke(q):          # both collars start inside the tube: no slit between them
            n = 12
            if k.lod: k.turn([(0, 0), (0, 1.85), (10.9, 1.85)], 'paint', n, upto=2); k.turn([(10.9, 1.85), (10.9, 0)], 'dark', n, upto=2)
            else: k.turn([(2.2, 1.85), (9.7, 1.85)], 'paint', 12, upto=2); k.turn([(-0.2, 0), (-0.2, 2.2), (2.6, 1.78)], 'paint', 12, upto=0)
            with k.use(wear=0.3): k.turn([(9.3, 1.78), (11.2, 2.12), (11.2, 0)], 'dark', 12, upto=0)
        for i, (x, y, z, yw, pt) in enumerate(T):
            with hide(k, st and i in (2, 3, 6, 7)), k.at((x, y, z), R('z', yw) @ R('y', -pt)), k.inst('tube'): smoke(i)
        for i in (2, 6):          # after a hit: two of the rear four hang crooked, two are gone
            x, y, z, yw, pt = T[i]
            with hide(k, not st), k.at((x, y, z - 1), R('z', yw + 34) @ R('y', 28 + 16 * g[i, 1])), k.inst('tube'): smoke(i)
        for j in (0, 4): a = np.array([t[:3] for t in T[j:j + 4]]) + [1.0, -1.4, -2.3]; k.pipe([a[0] + [4, 1.0, 0], *a, a[-1] - [3, 1.0, 0]], 0, 'dark', steps=1, sec=rect(-1.1, -0.4, 1.1, 0.4), upto=1)
        for x, y in ((-7.0, 53.5), (-22.0, 51.0)):
            k.armour([(x - 0.6, y - 9, 20), (x + 0.6, y - 9, 20), (x + 0.6, y + 1.5, 16.6), (x - 0.6, y + 1.5, 16.6), (x - 0.6, y - 10, 26), (x + 0.6, y - 10, 26), (x + 0.6, y + 0.5, 25), (x - 0.6, y + 0.5, 25)],
                [(0, 3, 2, 1), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)], 'paint', 0.2, upto=1)
    with k.tag('stowage'):
        for s, a, w in RBINS:          # bins round the rear
            with k.at(*rbin_at(s, a)), k.inst('rbin%d' % s), hide(k, st and a == -152 or W and s == 0): bin_(k, -w / 2, 0, 9.0, w / 2, 8.5, 22.5, press='', r=1.4)
        with hide(k, not st), k.at(*rbin_at(1, -152)), k.use(): burst_bin(k, 26, 8.5, 9.0, 22.5)
        for i in (0, 1):          # ammunition boxes of the roof gun on a shelf, right
            with k.at((-16 - 14.5 * i, -51.6 + 2.8 * i, 10.0), R('z', -8 - 8 * i)), k.inst('ammo'), hide(k, W and i == 0):
                box(k, -6.3, -7.6, 0, 6.3, 0, 9.4, 'paint', 0.5, axis='z', upto=1); box(k, -6.7, -8.0, 9.0, 6.7, 0.2, 11.6, 'paint', 0.4, axis='z', upto=0); box(k, -1.0, -8.5, 6.2, 1.0, -7.4, 10.2, 'dark', 0.2, axis='z', upto=0)
                k.pipe([(-3, -4, 11.4), (-3, -4, 13.0), (3, -4, 13.0), (3, -4, 11.4)], 0.4, 'dark', 5, steps=1, upto=0)
        box(k, -38, -54, 9.2, -8, -40, 10.2, 'paint', 0.2, axis='x', upto=1)
        with hide(k, st): roll(k, (-55.5, -27, 27.5), (-55.5, 25, 27.5), 4.4)
    with k.tag('fittings'):
        x, y = AERIAL; z = dz(x, y) - 0.4
        with hide(k, st): k.aerial((x, y, z), 86, r=0.42)
        with hide(k, st != 1): k.turn([(z, 2.0), (z + 1, 1.3), (z + 3.7, 1.5), (z + 4.6, 1.5), (z + 7.8, 0.6), (z + 7.8, 0)], 'dark', 8, axis='z', c=(x, y, 0), upto=1); k.pipe([(x, y, z + 7.6), (x - 2, y + 1, z + 17), (x - 12, y + 5, z + 23), (x - 27, y + 8, z + 14)], 0.42, 'dark', 4, steps=5 if k.lod == 0 else 2, upto=1)          # the whip snapped over
        # cross-wind sensor of the fire control: a stub mast on the roof's rear edge, low enough for the roof gun to pass over
        x, y = -34, 2; z = dz(x, y)
        with hide(k, W): k.turn([(z - 0.6, 3.2), (z + 1.4, 3.0), (z + 1.8, 1.9), (z + 4, 1.7), (z + 4.4, 1.0), (z + 6.0, 0.9), (z + 6.4, 2.1), (z + 9.6, 2.1), (z + 10.2, 1.3), (z + 10.2, 0)], 'dark', 10, axis='z', c=(x, y, 0), upto=2)
        for q, a in (((-29, -35), -125), ((22, 36), 40)):          # laser warning heads
            with k.at((*q, dz(*q)), R('z', a)), k.inst('lwr'): box(k, -2, -1.6, -1, 0, 1.6, 4.5, 'dark', 0.3, axis='z', upto=1); k.turn([(-1.8, 1.5), (0.6, 1.8), (0.9, 1.4), (0.9, 0)], 'dark', 10, c=(0, 0, 3.4), upto=0)
        k.rail([(dome(20)[0] * np.cos(np.radians(a)) * f - 3, dome(20)[1] * np.sin(np.radians(a)) * f, 20.5) for a, f in ((116, 0.97), (117, 1.08), (126, 1.085), (135, 1.08), (136, 0.97))], 0.6)
        for y in (27, -24): eye(k, (-38, y, dz(-38, y) - 0.4), (0.7, 0.7 * np.sign(y), 0), 2.4, 0.8)
    with k.tag('hits'), hide(k, not st):
        for i, (c, n, r) in enumerate(HOLES['turret']): crater(k, c, n, r, seed=20 + i, fine=W)


def loader_place(k):
    """inside of the open hatch: padded rim, cream paint, the loader's box of the intercom, lamp and grip on the front wall, his seat with its back rest, floor. The driver's camera sees the front wall 12 u down"""
    f = k.lod == 0; c = (*HATCH, 0)
    k.turn([(ROOF + 1.7, 14.7), (ROOF + 1.1, 13.5), (ROOF - 0.7, 13.3), (ROOF - 1.6, 14.7)] if f else [(ROOF + 1.7, 14.7), (ROOF + 0.4, 13.4), (ROOF - 1.6, 14.7)], 'pad', 24 if f else 18, axis='z', c=c, upto=1)
    with k.use(aof=0.62, dust=0.35, wear=0.7, scuff=0.3): k.turn([(ROOF - 1.5, 14.6), (ROOF - 20, 14.6)], 'inner', 24 if f else 18, axis='z', c=c, upto=1)
    with k.use(aof=0.80, dust=0.8, mud=0): k.turn([(ROOF - 20, 14.6), (ROOF - 20, 0)], 'canvas', 24 if f else 18, axis='z', c=c, upto=1)          # the mat of the basket floor
    with k.at((HATCH[0], HATCH[1], ROOF)), k.use(aof=0.6, dust=0.3):
        with k.use(wear=0.6): box(k, 9.6, -1.2, -8.6, 13.9, 6.2, -3.2, 'dark', 0.4, axis='y', upto=1)          # intercom box with its two knobs and the plug's cable
        for y in (0.6, 4.4): k.turn([(9.7, 0.9), (8.9, 0.8), (8.9, 0)][::-1], 'steel', 7, c=(0, y, -4.9), upto=0)
        k.pipe([(10.6, 2.5, -8.4), (10.2, 2.0, -11), (11.6, -2.5, -13.5), (13.4, -6, -12)], 0.42, 'dark', 5, steps=1, upto=0)
        k.turn([(12.9, 1.9), (11.2, 1.7), (10.6, 0)][::-1], 'lens', 9, c=(0, -4.6, -5.0), upto=0)          # dome lamp
        k.pipe([(7.0, 12.6, -3.4), (5.6, 11.2, -4.2), (5.6, 11.2, -9.8), (7.0, 12.6, -10.6)], 0.5, 'steel', 5, steps=1, upto=0)          # grip
        k.turn([(-14.6, 0), (-14.6, 6.4), (-12.4, 6.8), (-11.6, 6.0), (-11.6, 0)][1:], 'pad', 12, axis='z', c=(-1.5, 0, 0), upto=0)          # seat; it folds up when he stands
        k.ext(rounded(rect(-6.0, -11.4, 6.0, -5.2), 1.6, 1), -13.9, -11.9, 'pad', 'x', 0.7, 0, upto=0)          # back rest on the rear wall


RBINS = ((1, 152, 26), (1, -152, 26), (0, 180, 24))
AERIAL = (-36, 34)                                             # further from the roof gun than its muzzle reaches
LID = 186.0                                                    # loader's lid: right over on its back


def rbin_at(s, a): t = np.radians(a); r = 51.5 if s else 52.5; return (r * np.cos(t) - 3, r * 0.95 * np.sin(t), 0), R('z', a - 90)


def burst_bin(k, w, d, z0, z1):
    """a stowage bin torn open by splinters: front bent out, the lid gone"""
    n = 6 if k.lod == 0 else 4; X = np.linspace(-w / 2, w / 2, n); g = np.random.RandomState(12); o = g.uniform(-1, 1, (n, 3)); zz = (z0, (z0 + z1) / 2, z1 - 2)
    keep = np.ones((n - 1, 2), bool); keep[n // 2, 1] = False; k.par = dict(k.par, thin=0.8, aof=0.55, torn=0.9, dust=0.4)          # till the end of this part's block
    sheet(k, [[(x, d + (h ** 1.5) * (1.6 + 2.6 * o[i, j]), z + h * o[i, 2] * 1.4) for j, (h, z) in enumerate(zip((0, 0.5, 1), zz))] for i, x in enumerate(X)][::-1], 'paint', 0.5, keep, upto=3, edge=k.lod < 3); k.box(-w / 2, 0, z0, w / 2, d, z0 + 0.7, 'paint', 0, 0, axis='x', upto=3)
    for e in (-1, 1): sheet(k, [[(e * w / 2, y, z) for z in (z0, z1 - 2.5 - 2 * (y > 4))] for y in ((d, d * 0.5, 0) if e < 0 else (0, d * 0.5, d))], 'paint', 0.5, upto=3, edge=k.lod < 3)


def turret_far(k, st=0):
    """LOD2 and LOD3 of the turret: closed simple shapes with clean texels of their own"""
    L = k.lod; f = L == 2; W = st == 2; bx = lambda *a, **kw: k.box(*a, bev=0, corner=0, upto=3, **kw); m = (18, 11)[L - 2]
    with k.tag('shell'), k.use(cast=1.0, wear=0.7):
        lp = [superloop(*dome(z), m, 2.12, (-3, 0), max(z, 0.4)) for z in ((0, 8, 22, 31, 36.5, ROOF) if f else (0, 8, 27, ROOF - 1))]; pc = Piece(); per = np.linalg.norm(np.diff(np.vstack([lp[1], lp[1][:1]]), axis=0), axis=1).sum(); hh = np.r_[0, np.cumsum([np.linalg.norm(b - a, axis=1).mean() for a, b in zip(lp[:-1], lp[1:])])]
        for h in (0, 1):          # two charts, front of the seam and behind it
            ix = np.linspace(0, m, 3).astype(int)[h:h + 2]; cc = np.arange(ix[0], ix[1] + 1); q = len(cc); V = np.array([[l[c % m] for c in cc] for l in lp]).reshape(-1, 3); T = np.array([[(c - ix[0]) / (ix[1] - ix[0]), y / hh[-1]] for y in hh for c in cc])
            i = (np.arange(len(lp) - 1)[:, None] * q + np.arange(q - 1)).ravel(); pc.put(V, T, np.vstack([np.column_stack([i, i + 1, i + q + 1]), np.column_stack([i, i + q + 1, i + q])]), pc.chart(per / 2, hh[-1], 'paint'), 75.0)
        for e, l in ((0, lp[0]), (1, lp[-1])) if not W else ((1, lp[-1]),):          # the wreck's floor is skirt_ring's
            lo = l[:, :2].min(0); ex = np.ptp(l[:, :2], axis=0); t = np.array([(0, i, i + 1) for i in range(1, m - 1)]); pc.put(l, (l[:, :2] - lo) / ex, t if e else t[:, ::-1], pc.chart(*(ex * (1 if e else 0.4)), 'paint'), 75.0)
        k.emit(pc, 3)
        k.min_sides = (18, 9)[L - 2]; skirt_ring(k, (18, 9)[L - 2], W); del k.min_sides
    with k.tag('brow'):
        P = []; A = BA[[0, 2, 4, 6, 8, 9]] if f else np.array([14.5, 42, 68, 92.0])
        for a in A:
            t = np.radians(a); cs, sn = np.cos(t), np.sin(t); z = top_z(a); e = lambda g, h: (66.5 * g * cs - 3, 59.0 * g * sn, h); q, w = dome(z), dome(5)
            P.append([(w[0] * 0.93 * cs - 3, w[1] * 0.93 * sn, 3.6), e(0.98, 3.6), e(1.03, 9.8), e(0.865, z - 2.8), (q[0] * cs * 0.96 - 3, q[1] * sn * 0.96, z + 0.6)])
        P = np.array(P); n = P.shape[1]
        for s in S:
            Q = P * [1, s, 1]; pc = Piece(); r_ = lambda F: np.asarray(F) if s > 0 else np.asarray(F)[:, ::-1]
            for a0, a1 in ((0, 1), (1, 3), (3, 4)):
                B = Q[:, a0:a1 + 1]; j = a1 - a0 + 1; ln = np.linalg.norm(np.diff(B.mean(1), axis=0), axis=1); u = np.r_[0, np.cumsum(ln)]; v = np.r_[0, np.cumsum(np.linalg.norm(np.diff(B.mean(0), axis=0), axis=1))]
                i = (np.arange(len(B) - 1)[:, None] * j + np.arange(j - 1)).ravel(); pc.put(B.reshape(-1, 3), [(x / u[-1], y / v[-1]) for x in u for y in v], r_(np.vstack([np.column_stack([i, i + j, i + j + 1]), np.column_stack([i, i + j + 1, i + 1])])), pc.chart(u[-1] * (1 if a0 else 0.5), v[-1] * (1 if a0 else 0.5), 'paint'), 40.0)
            for e in (0, -1):
                B = Q[e]; ab = np.column_stack([np.linalg.norm(B[:, :2] - B[:1, :2], axis=1), B[:, 2]]); ab -= ab.min(0); t = np.array([(0, i, i + 1) for i in range(1, n - 1)]); pc.put(B, ab / ab.max(0), r_(t[:, ::-1] if e else t), pc.chart(*ab.max(0), 'paint'), 40.0)
            k.emit(pc, 3)
    with k.tag('hatches'):
        k.min_sides = n = (12, 7)[L - 2]
        k.turn([(ROOF - 7.5, 15.6), (ROOF + 1.2, 13.4), (ROOF + 3.2, 12.0), (ROOF + 3.4, 0)] if f else [(ROOF - 7, 15.4), (ROOF + 3, 13), (ROOF + 3, 0)], 'paint', n, axis='z', c=(-12, 19, 0), upto=3) if not W else (k.turn([(ROOF - 7.5, 15.6), (ROOF + 1.4, 13.4), (ROOF + 1.4, 10.6)], 'paint', n, axis='z', c=(-12, 19, 0), upto=3), k.par.update(burn=2.0), k.turn([(ROOF + 1.4, 10.6), (ROOF + 0.9, 10.6), (ROOF + 0.9, 0)], 'pit', n, axis='z', c=(-12, 19, 0), upto=3), k.par.update(burn=1.0))
        bx(1.5, 13.8, ROOF - 5, 7.6, 24.2, ROOF + 4.6, 'paint', axis='z')
        if f: k.box(7.5, 15.2, ROOF - 1.2, 7.9, 22.8, ROOF + 3.4, 'glass', 0, 0, axis='x', upto=2)
        k.turn([(ROOF - 6, 18.4), (ROOF + 2.9, 18.2), (ROOF + 2.9, 14.6)], 'paint', n, axis='z', c=(*HATCH, 0), upto=3)
        with k.use(burn=2.0 if W else 0, shade=0.62, aof=0.5): k.turn([(ROOF + 2.9, 14.6), (ROOF + 1.1, 14.6), (ROOF + 1.1, 0)] if f else [(ROOF + 2.9, 14.6), (ROOF + 1.4, 0)], 'pit' if W else 'inner', n, axis='z', c=(*HATCH, 0), upto=3)          # not a black disc: cream paint in the shade
        k.par = dict(k.par, burn=1.0 if W else 0)
        lids = [((*HATCH, ROOF + 2.4), 14.8, LID if not W else 64, 0 if not W else -24)] + ([((-12, 19, ROOF + 1.3), 12.2, 104, 152)] if W else [])
        for c, r_, op, yw in lids:
            if W: wreck_lid(k, c, r_, op, yw); continue
            with k.at(c, R('z', yw)), k.at((-r_ - 0.5, 0, 0.9), R('y', -op)), k.at((r_ + 0.5, 0, -0.9)): k.turn([(0, 0), (0, r_), (1.9, r_), (1.9, 0)], 'paint', n, axis='z', upto=3)
        del k.min_sides
        if not W: bx(2.6, HATCH[1] - 2.0, ROOF + 0.4, 8.6, HATCH[1] + 2.0, 57.0, 'dark', axis='z')
    with k.tag('sights'):
        k.ext([(17, 32), (31, 30), (31, 42.2), (19, 42.4), (17, 40)] if f else [(17, 32), (31, 30), (31, 42.4), (17, 42.4)], 13.5, 25.5, 'paint', 'y', 0, 0, upto=3)
        if f: k.box(30.9, 15.2, 35.6, 31.4, 23.8, 41.0, 'glass', 0, 0, axis='x', upto=2); k.ext([(27, 29), (38, 27), (37.5, 33), (33.5, 36.5), (30, 36.5)], -21.3, -17.7, 'paint', 'y', 0, 0, upto=2)
        with hide(k, st):
            if f: k.lamp((37.5, -19.5, 40.0), 5.6, guard=False)
            else: bx(34, -24, 35, 38.5, -15, 45, 'paint', axis='z')
    with k.tag('smoke'):
        T = [(-3.0 - 7.4 * (i % 4), 55.0 + 3.6 * (i // 4) - 1.25 * (i % 4), 26.0 - 5.6 * (i // 4), 26 + 7 * (i % 4), 24) for i in range(8)]
        for i, (x, y, z, yw, pt) in enumerate(T):
            if f:
                with hide(k, st and i % 4 > 1), k.at((x, y, z), R('z', yw) @ R('y', -pt)): k.min_sides = 6; k.turn([(0, 0), (0, 1.9), (11, 2.0)], 'paint', 6, upto=2); k.turn([(11, 2.0), (11, 0)], 'dark', 6, upto=2); del k.min_sides
            elif i % 2 == 0:
                with hide(k, st and i % 4 > 1), k.at((x - 3, y, z), R('z', yw + 3) @ R('y', -pt)): k.box(-13, -3.6, -1.8, 11, 3.6, 1.8, 'paint', 0, 0, axis='x', upto=3)          # back into the dome: nothing hangs in the air
        if f: k.armour([(-24, 43, 18), (-5, 45, 18), (-5, 55, 17), (-24, 52, 17), (-24, 43, 25), (-5, 45, 25), (-5, 54, 24), (-24, 51, 24)], [(0, 3, 2, 1), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)], 'dark', 0, upto=2)
    with k.tag('stowage'):
        for s, a, w in RBINS:
            with k.at(*rbin_at(s, a)), hide(k, st and a == -152 or W and s == 0): bx(-w / 2, 0, 9.0, w / 2, 8.7, 22.5, 'paint', axis='x')
        with hide(k, not st), k.at(*rbin_at(1, -152)), k.use(): burst_bin(k, 26, 8.5, 9.0, 22.5)
        with k.at((-23.3, -50.2, 9.2), R('z', -12)): bx(-14, -7.8, 0, 14, 0, 12.4, 'paint', axis='x')
        with hide(k, st): k.min_sides = n = (8, 5)[L - 2]; k.turn([(-27, 0), (-27, 4.3), (25, 4.3), (25, 0)], 'canvas', n, axis='y', c=(-55.5, 0, 27.0), upto=3); del k.min_sides
    with k.tag('fittings'):
        x, y = AERIAL; z = dz(x, y) - 0.4
        with hide(k, st):
            if f: k.pipe([(x, y, z), (x - 3, y, z + 40), (x - 7, y, z + 90)], 0.42, 'dark', 3, steps=1, caps=False, upto=2)
        x, y = -34, 2; z = dz(x, y)
        if f and not W: k.turn([(z - 0.6, 3.0), (z + 2, 2.0), (z + 6, 1.4), (z + 10, 2.1), (z + 10.2, 0)], 'dark', 7, axis='z', c=(x, y, 0), upto=2)
    with k.tag('hits'), hide(k, not st or not f):
        for i, (c, n, r) in enumerate(HOLES['turret']): crater(k, c, n, r, 2, seed=20 + i)


# ---------------------------------------------------------------- gun
def barrel(k, st=0):
    with k.use(shade=SHADE['barrel'][k.lod]): return barrel_(k, st)


def barrel_(k, st):
    if k.lod > 1: return barrel_far(k, st)
    W = st == 2
    with k.tag('mantlet'):
        k.ext(ring(11.3, 16), -11.6, 11.6, 'paint', 'y', 0, upto=1); box(k, -3, -12.9, -12.5, 0.4, 12.9, 12.5, 'paint', 0.8, axis='x', upto=1)          # rotor in the dome's front, frame the cover is clamped to
        if W: k.turn([(-0.3, 4.0), (0, 11.0), (9, 9.6), (12, 7.4), (30, 5.6), (31, 3.3)], 'paint', 16, upto=1)          # the canvas is ash: the cast cradle shows
        else: boot(k, [(0.8, 12.6, 12.2, 5.0, 0.0), (4.5, 12.2, 11.6, 4.0, 0.03), (9, 10.8, 10.2, 3.2, 0.05), (14, 10.4, 9.6, 2.8, 0.045), (18.5, 8.2, 7.8, 2.4, 0.06), (23, 7.6, 7.4, 2.1, 0.045), (27, 5.6, 5.6, 2.0, 0.02),
            (29.0, 4.9, 4.9, 2.0, 0.0), (30.4, 4.4, 4.4, 2.0, 0.0), (30.8, 3.3, 3.3, 2.0, 0.0)]); k.turn([(26.2, 4.9), (26.4, 6.2), (28.2, 6.0), (28.4, 4.8)][slice(None) if k.lod == 0 else slice(1, 3)], 'dark', 16, upto=1)
    with k.tag('laser'):          # rangefinder over the gun: bracket, armoured box, two windows under a hood, cable
        with k.at((0, 0, 1.7)):
            box(k, 5, -4.2, 4, 27, 4.2, 9.5, 'dark', 0.4, axis='x', upto=1)
            k.ext(rounded([(3.5, 9.0), (31, 9.0), (31, 18.6), (8, 19.2), (3.5, 16.5)], [0.5, 0.5, 1.0, 1.4, 1.4], 2), -8.2, 8.2, 'paint', 'y', 1.0, 0, upto=3)
            box(k, 30.6, -8.8, 18.3, 34.2, 8.8, 19.3, 'paint', 0.25, axis='y', upto=1); [box(k, 30.6, y - 0.4, 9.4, 33.4, y + 0.4, 18.6, 'paint', 0.2, axis='x', upto=0) for y in (-8.4, 8.4)]
            with k.printed([(31.3, y, z) for y in (-7, 7) for z in (10.4, 17.2)], 0.5): box(k, 30.8, -7.6, 9.8, 31.3, 7.6, 17.8, 'paint', 0.15, axis='x', upto=0)
            for y, r in ((-3.6, 2.9), (3.9, 2.3)): k.turn([(31.5, r), (32.0, r), (32.0, r + 0.5), (31.2, r + 0.6)][::-1], 'dark', 14, c=(0, y, 13.8), upto=0); k.turn([(31.6, r), (31.6, 0)], 'glass', 14, c=(0, y, 13.8), upto=0)
            box(k, 10, -6, 18.8, 24, 6, 19.7, 'paint', 0.3, axis='x', upto=0); k.pipe([(4.5, 5, 12), (0.5, 6, 12), (-3, 7, 9.5)], 0.7, 'dark', 6, steps=2, upto=0)
    with k.tag('tube'):
        old = k.__dict__.get('min_sides')
        if W: k.min_sides = 16
        k.turn([(30, 3.4), (201, 3.4)], 'paint', 14)
        if k.lod and not W:
            k.turn([(31, 3.6), (31.3, 4.5), (89.2, 4.4), (147.2, 4.2), (197.7, 4.1), (198, 3.2)], 'sleeve', 14)
            for x, w in ((33, 1.0), (59.5, 0.9), (89.2, 3.0), (118.2, 0.9), (147.2, 3.0), (173.2, 0.9), (196, 1.0)): q = 4.62 - 0.0026 * (x - 31); k.turn([(x - w, q + 0.22), (x + w, q + 0.22)], 'dark', 14, upto=1)
        for x0, x1, r in ((31, 88, 4.5), (90.5, 146, 4.3), (148.5, 198, 4.1)) if k.lod == 0 or W else ():
            if W and x0 == 90.5: torn_sleeve(k, x0, x1, r); continue          # split and peeled by the heat
            if W:
                with sided(k, 20): k.turn([(x0, 3.4), (x0, r - 0.4), (x0 + 0.4, r), (x1 - 0.4, r), (x1, r - 0.4), (x1, 3.4)], 'sleeve', 16)
                continue
            k.turn([(x0, r - 0.9), (x0 + 0.3, r), (x1 - 0.3, r), (x1, r - 0.9)], 'sleeve', 16); box(k, x0 + 1.5, -0.8, r - 0.6, x1 - 1.5, 0.8, r + 0.2, 'sleeve', 0.12, axis='x', upto=0)
            for x in (x0 + 2.0, (x0 + x1) / 2, x1 - 2.0):
                k.turn([(x - 0.9, r + 0.1), (x, r + 0.55), (x + 0.9, r + 0.1)], 'dark', 12, upto=0); box(k, x - 0.7, -1.3, r - 1.3, x + 0.7, 1.3, r + 1.2, 'dark', 0, axis='y', upto=0)
        k.turn([(199, 3.6), (200, 5.0), (201.6, 5.9), (203, 6.1), (223.5, 6.1), (225.2, 5.8), (226.6, 4.9), (227.2, 3.7)], 'paint', 20)          # fume extractor
        k.turn([(204, 6.05), (204.3, 6.45), (205.5, 6.45), (205.8, 6.05)], 'paint', 16, upto=0)
        if k.lod and not W: k.turn([(226, 4.0), (232, 4.0), (232, 2.4)], 'paint', 14); k.turn([(231.9, 2.5), (231.9, 0)], 'dark', 14, upto=1)
        else: k.turn([(223, 0), (223, 2.18), (231.7, 2.18), (232, 2.5), (232, 3.7), (231.6, 4.0), (226, 4.0)][::-1], 'paint', 20)
        if W: k.min_sides = old


def torn_sleeve(k, x0, x1, r):
    """the middle sleeve split along its top and peeled by the heat; every level takes its points from one shape"""
    m, n = {1: (6, 17), 2: (4, 10), 3: (4, 8)}[k.lod]; g = np.random.RandomState(14).uniform(0.6, 1.2, (7, 9)); G = []; u = np.linspace(-1, 1, n); t = np.radians(255 + 145 * u)
    for a in np.linspace(0, 1, m):
        q = g[int(a * 6)] * (1 - a * 6 % 1) + g[min(int(a * 6) + 1, 6)] * (a * 6 % 1); e = np.abs(u) ** 3 * (0.25 + np.sin(np.pi * min(a, 0.9))) * 3.6 * np.interp(u, np.linspace(-1, 1, 9), q); G.append(np.column_stack([np.full(n, x0 + (x1 - x0) * a), (r + e) * np.cos(t), (r + e) * np.sin(t)]))
    sheet(k, G, 'sleeve', 0.35, upto=3)


def barrel_far(k, st=0):
    L = k.lod; f = L == 2; k.min_sides = n = (12, 7)[L - 2]
    with k.tag('mantlet'):
        q = [(0.8, 12.4, 12.0, 5.0), (9, 10.8, 10.2, 3.2), (16, 9.6, 9.0, 2.6), (24, 7.4, 7.2, 2.1), (30.5, 4.4, 4.4, 2.0)] if f else [(0.8, 12.2, 11.8, 5.0), (12, 10.6, 9.8, 3.0), (30.5, 4.4, 4.4, 2.0)]
        lp = [np.column_stack([np.full(n, x), l[:, 0], l[:, 1]]) for x, w, h, p in q for l in (superloop(w, h, n, p),)]; far_loft(k, lp, 'canvas' if st < 2 else 'paint')
        if st == 2: k.turn([(0.8, 0), (0.8, 11.9)], 'paint', n, upto=3)
    with k.tag('laser'), k.at((0, 0, 1.7)):
        k.ext([(3.5, 9.0), (31, 9.0), (31, 18.8), (8, 19.2), (3.5, 16.5)] if f else [(4, 7), (31, 7), (31, 19), (5, 19)], -8.2, 8.2, 'paint', 'y', 0, 0, upto=3)
        if f: k.box(5, -4.2, 4, 27, 4.2, 9.2, 'dark', 0, 0, axis='x', upto=2); k.box(30.6, -8.8, 18.3, 34.2, 8.8, 19.3, 'paint', 0, 0, axis='y', upto=2); [k.box(30.8, y - 2.4, 11.4, 31.5, y + 2.4, 16.2, 'glass', 0, 0, axis='x', upto=2) for y in (-3.6, 3.9)]
    with k.tag('tube'):
        if st == 2 and f: k.turn([(28, 4.6), (89, 4.5)], 'sleeve', n, upto=2); k.turn([(88, 3.5), (149, 3.5)], 'paint', n, upto=2); k.turn([(147, 4.3), (199, 4.1)], 'sleeve', n, upto=2); torn_sleeve(k, 90.5, 146, 4.3)
        else: k.turn([(28, 4.6), (89, 4.5), (147, 4.3), (199, 4.1)] if f else [(28, 4.6), (199, 4.2)], 'sleeve', n, upto=3)
        if f: [k.turn([(x - 1.6, 4.9), (x + 1.6, 4.9)], 'dark', n, upto=2) for x in (33, 89.2, 147.2, 196)]
        k.turn([(199, 4.1), (201.6, 5.9), (224, 6.1), (227.2, 4.0), (232, 4.0)], 'paint', n, upto=3); k.turn([(232, 4.0), (232, 0)], 'dark' if st < 2 else 'pit', n, upto=3)
    del k.min_sides


def far_loft(k, lp, mat):
    """one smooth skin along x through equal loops (n, 3)"""
    m = len(lp[0]); q = [np.vstack([l, l[:1]]) for l in lp]; hh = np.array([l[0, 0] for l in lp]); hh = (hh - hh[0]) / (hh[-1] - hh[0]); per = np.linalg.norm(np.diff(q[0], axis=0), axis=1); u = np.r_[0, np.cumsum(per)] / per.sum(); pc = Piece()
    i = (np.arange(len(q) - 1)[:, None] * (m + 1) + np.arange(m)).ravel(); F = np.vstack([np.column_stack([i, i + 1, i + m + 2]), np.column_stack([i, i + m + 2, i + m + 1])]); pc.put(np.vstack(q), [(a, h) for h in hh for a in u], F, pc.chart(per.sum(), lp[-1][0, 0] - lp[0][0, 0], mat), 80.0); k.emit(pc, 3)


# ---------------------------------------------------------------- roof gun
def roof_mg(k):
    with k.use(shade=SHADE['roof_mg'][k.lod]): return roof_mg_(k)


def roof_mg_(k):
    """12.7 mm DShKM on its ring mount: pivot under the receiver, bore 4 above it"""
    if k.lod > 1: return mg_far(k)
    with k.tag('gun'), k.use(wear=1.5), k.at((3, 0, 0)):          # 3 u ahead of the pivot: the grips swing clear of the roof at full elevation
        k.ext(rounded([(-17, 1.4), (13.5, 1.4), (15.5, 2.4), (15.5, 5.8), (12, 6.6), (9, 7.6), (-6, 7.6), (-9, 6.6), (-17, 6.2)], [0.6, 0, 0.6, 0.6, 0.6, 1, 1, 0.6, 0.6], 1), -2.0, 2.0, 'dark', 'y', 0.35, 0, upto=3)
        box(k, -4.5, -2.5, 6.4, 7.5, 2.5, 8.3, 'dark', 0.4, axis='x', upto=1); box(k, -3.6, -2.3, 2.2, 5.0, -1.9, 5.2, 'dark', 0.1, axis='x', upto=0); k.rod((-9, -1.9, 3.6), (-9, -4.0, 3.6), 0.6, 'dark', n=7, upto=0)
        k.turn([(15, 2.2), (17, 2.2), (17.4, 1.55), (52, 1.35), (57.5, 1.35)], 'dark', 12, c=(0, 0, 4.0), upto=3); ax = np.array([30, 0, 11.6])
        k.turn([q for x in np.arange(18.2, 39.0, 2.1) for q in ((x, 1.6), (x + 0.9, 2.65))] + [(39.2, 1.6)], 'dark', 10, c=(0, 0, 4.0), upto=0)          # cooling rings
        k.turn([(56.5, 1.4), (57.2, 2.3), (60.5, 3.0), (63.0, 3.1), (63.2, 2.6), (58, 0.9), (58, 0)], 'dark', 14, c=(0, 0, 4.0), upto=2)
        k.rod((14, 0, 1.4), (41, 0, 1.4), 0.75, 'dark', n=8, upto=1); box(k, 39.5, -1.3, 0.4, 43, 1.3, 5.4, 'dark', 0.35, axis='z', upto=1); box(k, 53.4, -0.35, 5.2, 55.4, 0.35, 9.0, 'dark', 0.12, axis='z', upto=0)
        # sights: ladder behind, ring in front for aircraft
        box(k, -8.2, -1.0, 6.4, -7.4, 1.0, 10.0, 'dark', 0.12, axis='z', upto=0); k.torus(3.4, 0.22, 'dark', 'x', ax, 16, 4, upto=0); k.torus(1.5, 0.18, 'dark', 'x', ax, 10, 3, upto=0); k.rod((30, 0, 5.2), (30, 0, 10.1), 0.3, 'dark', n=6, upto=0)
        for a in (0, 2.09, 4.19): d = np.array([0, np.cos(a), np.sin(a)]); k.rod(ax + d * 1.4, ax + d * 3.4, 0.16, 'dark', n=4, caps=False, upto=0)
    with k.tag('mount'), k.use(wear=1.3):
        box(k, -2.4, -2.4, -2.8, 2.4, 2.4, 1.6, 'dark', 0.4, axis='z', upto=1); k.stack.append((k.stack[-1][0], k.stack[-1][1] + k.stack[-1][0] @ [3.0, 0, 0])); k.rod((-20.8, -3, 1.4), (-20.8, 3, 1.4), 0.5, 'dark', n=6, upto=0); box(k, -19.6, -1.2, 0.2, -16.8, 1.2, 1.8, 'dark', 0.2, axis='y', upto=0)
        for y in (-2.9, 2.9):
            k.ext(rounded([(-5.5, -0.8), (6.5, -0.8), (9.5, 1.4), (9.5, 3.6), (-3.0, 3.6), (-5.5, 1.6)], 0.8, 1), y - 0.45, y + 0.45, 'dark', 'y', 0.15, 0, upto=0)
            k.rod((-7, y * 1.25, 2.0), (17, y * 1.25, 2.0), 0.85, 'dark', n=8, upto=0); k.rod((16, y * 1.25, 2.0), (16, y * 0.4, 2.6), 0.6, 'dark', n=6, upto=0)
            k.pipe([(-16.5, y * 0.6, 2.0), (-20.5, y, 1.6), (-21.6, y, 0.2), (-21.0, y, -4.6), (-18.6, y, -5.0)], 0.75, 'dark', 7, steps=2, upto=0)          # spade grips
        k.rod((-18.8, -2.9, -5.0), (-18.8, 2.9, -5.0), 0.6, 'dark', n=6, caps=False, upto=0); box(k, -20.4, -1.7, -2.2, -19.7, 1.7, 0.4, 'dark', 0.15, axis='y', upto=0)          # bar that closes them, trigger plate between the thumbs
        k.stack.pop()
    with k.tag('ammo'), k.at((3, 0, 0)), k.use():          # box of 50 on the left, belt running up into the tray
        k.par = dict(k.par, wear=k.par.get('wear', 1) * 0.5); box(k, -6, 4.4, -3.4, 8.5, 11.6, 6.0, 'paint', 0.5, axis='x', upto=2); box(k, -1, 11.5, 1.6, 1, 12.3, 5.6, 'dark', 0.15, axis='z', upto=0); box(k, -7.4, 5.4, 0.6, -5.8, 10.6, 1.4, 'dark', 0.15, axis='y', upto=0)
        with k.use(td=2.0, wear=0.7): box(k, -6.4, 6.2, 5.0, 8.9, 11.9, 6.7, 'paint', 0.35, axis='x', upto=0)
        P = [(5.7, 6.2), (5.35, 7.4), (4.45, 8.35), (3.25, 8.55), (2.3, 7.85)]          # the belt: up out of the slot, over and down into the feed; rounds in one bent strip of links
        with k.use(rust=0.1, dust=0.3): k.pipe([(-2.3, y, z - 0.05) for y, z in P], 0, 'dark', steps=1, sec=rect(-1.1, -0.62, 1.1, -0.30), up=(1, 0, 0), upto=0)
        with k.use(rust=0.1, dust=0.25, wear=0.5):
            for i, (y, z) in enumerate(P[1:]):
                with k.inst('round'): k.turn([(-4.6, 0), (-4.6, 0.58), (-4.2, 0.50), (-1.0, 0.46), (-0.2, 0.30)], 'brass', 8, c=(0, y, z), upto=0); k.turn([(-0.2, 0.30), (1.9, 0.05)], 'dark', 8, c=(0, y, z), upto=0)


def mg_far(k):
    f = k.lod == 2; bx = lambda *a, **kw: k.box(*a, bev=0, corner=0, upto=3, **kw); k.min_sides = 6 if f else 3
    with k.tag('gun'), k.at((3, 0, 0)):
        k.ext([(-17, 1.4), (15.5, 1.4), (15.5, 5.8), (9, 7.6), (-6, 7.6), (-17, 6.2)] if f else [(-17, 0.6), (15.5, 0.6), (15.5, 6.6), (-17, 6.8)], -2.1, 2.1, 'dark', 'y', 0, 0, upto=3)
        k.turn([(15, 2.3), (39, 2.0), (39.2, 1.5), (56, 1.4), (60, 3.0), (63.2, 2.8), (63.2, 0)] if f else [(15, 2.0), (63, 1.7), (63, 0)], 'dark', 6 if f else 3, c=(0, 0, 4.0), upto=3)
        if f: k.box(14, -0.8, 0.6, 42, 0.8, 2.2, 'dark', 0, 0, axis='x', upto=2)
    with k.tag('mount'):
        bx(-2.4, -2.4, -3.0, 2.4, 2.4, 1.6, 'dark', axis='z')
        if f: k.box(-19, -3.4, -4.6, -17.4, 3.4, 2.2, 'dark', 0, 0, axis='y', upto=2); k.box(-18, -0.8, 1.8, -13, 0.8, 3.4, 'dark', 0, 0, axis='x', upto=2)
    with k.tag('ammo'), k.at((3, 0, 0)): bx(-6.2, 4.4, -3.4, 8.7, 11.7, 6.6, 'paint', axis='x')
    del k.min_sides


# ---------------------------------------------------------------- wreck
WR_B, WZ_B = WR - 1.7, 2.6 + 1.5 + WR - 1.7                    # bare rims: the tyres have burnt off and the wheels stand lower
W_HULL = (np.array([0, 0, -6.0]), R('x', -2.2) @ R('y', -1.3))  # springs gone soft: belly down, the left side and the engine lowest
def resting(tilt, to, z, yaw=25.8, at=(-18.5, -21.5)):
    """pose of the thrown turret on the burnt hull, told in the hull's frame: its floor's middle over `at` at height z, leaning by tilt degrees towards the direction `to`"""
    a = np.radians(to); q = R('z', to) @ R('y', tilt) @ R('z', yaw - to); return W_HULL[1] @ (np.array([*at, z]) + q @ np.array([0, 0, 1.7])) + W_HULL[0], W_HULL[1] @ q


W_TUR = resting(1.0, 48, 60.8)          # thrown up, turned and dropped back 31 u from its seat: its floor lies on the rim of the hull's ring and presses it in, the nose a little low (measured with contact.py)
W_GUN = R('y', 5.7)                                             # until the sleeve lies on the left corner of the splash board
W_PLATE = ((-13.5, 1, 3.4), R('z', 9) @ R('y', -7) @ R('x', 3))          # the engine deck's big plate, in the deck's frame: caught under the turret's tail, its front edge bent up against the belly
on_hull = lambda *p: W_HULL[1] @ np.asarray(p, float) + W_HULL[0]
W_WHEEL = ((56, 85, 11.2), R('x', 82.5) @ R('y', 20))           # the road wheel that came off: lies on its back, one edge up on the track


def belly(V, th=0.0):
    """height of the thrown turret's underside over points of the wreck's frame (its floor, outside that the lower lip of the brow), 999 where it has none; th: that much under it"""
    V = np.asarray(V, float); t, Q = W_TUR; d = V[..., :2] - t[:2]; n = Q[:, 2]; z = lambda h: t[2] + (h - n[0] * d[..., 0] - n[1] * d[..., 1]) / n[2]
    def loc(h): p = np.dstack([np.atleast_2d(d[..., 0]), np.atleast_2d(d[..., 1]), np.atleast_2d(z(h) - t[2])]) @ Q; return p[..., 0].reshape(d.shape[:-1]), p[..., 1].reshape(d.shape[:-1])
    x, y = loc(-1.7); o = np.where(np.hypot(x, y) < 49.2, z(-1.7), 999.0); x, y = loc(3.6); a = np.abs(np.degrees(np.arctan2(y, x + 3))); q = np.hypot((x + 3) / 66.5, y / 59.0) < 0.985
    return np.minimum(o, np.where(q & (a > 14) & (a < 92), z(3.6), 999.0)) - th


def yields(V):
    """warp: the rim of the hull's ring gives way under the turret's weight"""
    o = V.copy(); m = V[:, 2] > W_HULL[0][2] + 60.0; o[m, 2] = np.minimum(V[m, 2], belly(V[m], 0.15)); return o


def caught(V):
    """warp: the engine deck's plate, bent down where the turret's tail lies on it"""
    o = V.copy(); o[:, 2] = np.minimum(V[:, 2], belly(V, 0.1)); return o


def wreck_path():
    """right track: whole, slack on bare rims between idler and sprocket that sank with the hull"""
    a, b = on_hull(IDLER[0], -TY, IDLER[1]), on_hull(SPROCKET[0], -TY, SPROCKET[1]); n = lambda c: int(round(K.BeltPath(c, 90, sag=[1, 3.5, 1.5, 1.5, 1.5, 1, 0] + [0] * 5).L / BELT.pitch))
    c = [(a[0], a[2], IR - 0.2)] + [(x, WZ_B, WR_B + 1.5) for x in WX] + [(b[0], b[2], PR)] + [(x, WZ_B, WR_B + 1.5) for x in WX[::-1]]; return K.BeltPath(c, n(c), sag=[1, 3.5, 1.5, 1.5, 1.5, 1, 0] + [0] * 5)


def thrown_path():
    """left track: broken in front. From its end on the last wheel round the sprocket, along the ground under the wheels, to its end curled up before the nose"""
    b = on_hull(SPROCKET[0], TY, SPROCKET[1]); t = np.radians(np.linspace(78, 262, 12)); q = PR + 0.6; A = [(WX[-1] - 5, WZ_B + WR_B + 1.4), (WX[-1] - 12, WZ_B + WR_B - 1.2)]; C = [(b[0] + q * np.cos(x), max(b[2] + q * np.sin(x), 3.2)) for x in t]; D = [(-96, 2.7), (-60, 2.6), (0, 2.6), (60, 2.6), (100, 2.6), (118, 3.0), (132, 5.6), (143, 11.5), (149, 20)]
    from hardkit import smooth_path
    P = smooth_path(np.array(A + C + D, float), 3); d = np.gradient(P, axis=0); d /= np.linalg.norm(d, axis=1, keepdims=True); o = K.BeltPath.__new__(K.BeltPath); o.P = P; o.N = np.column_stack([d[:, 1], -d[:, 0]]); o.S = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; o.L = float(o.S[-1]); o.pitch = BELT.pitch; o.n = int(o.L / o.pitch); return o


def wreck_belt(l):
    """both tracks of the wreck in one mesh (its own, burnt belt texture)"""
    a = K.belt_mesh(wreck_path(), TW, -TY, l, **BELT_KW); p = thrown_path(); n = len(_simplify(p.P, (0, 0.30, 0.9, 3.0)[l], True, 6)); b = K.belt_mesh(p, TW, TY, l, **BELT_KW); b.F = b.F[np.arange(len(b.F)) % n != n - 1]          # an open strip: without the piece that would close it
    x = b.V[:, 0]; b.V[:, 1] += 7.0 * np.clip((x - 95) / 45, 0, 1) ** 2 * 1.4 
    m = a.copy(); q = len(a.V); m.V = np.vstack([a.V, b.V]); m.N = np.vstack([a.N, b.N]); m.UV = np.vstack([a.UV, b.UV]); m.T = m.UV % 1.0; m.F = np.vstack([a.F, b.F + q]); m.FC = np.zeros(len(m.F), int); m.FP = np.zeros(len(m.F), int); m.ID = np.zeros(len(m.F), int); m.charts = []; m.pair = True; return m


def ash(k):
    """ash, slag and burnt oil under the belly and behind the engine"""
    g = np.random.RandomState(17).uniform(size=(10, 7, 2)); I, J = {1: (range(10), range(7)), 2: ((0, 1, 3, 6, 8, 9), (0, 1, 3, 5, 6))}.get(k.lod, ((0, 1, 5, 8, 9), (0, 1, 5, 6))); G = np.zeros((len(I), len(J), 3))          # every level takes its points from one shape
    for a, i in enumerate(I):
        for b, j in enumerate(J): x, y = -150 + 254 * i / 9, -43 + 86 * j / 6; G[a, b] = x, y * (1 + 0.2 * (g[i, j, 0] - 0.5)), -0.8 if i in (0, 9) or j in (0, 6) else 0.9 + 2.6 * g[i, j, 1] * (1.4 if x < -60 else 0.7)
    sheet(k, G, 'ash', 0.3, td=(0.6, 0.02), sa=70, upto=3, edge=False, under=False)          # it lies on the ground: no underside


def collar(k):
    """the ring's collar and the deck's edge, torn loose and squashed between the turret's floor and the hull, one buckled sheet from the engine deck round to the ring: over the deck its upper edge is
    folded up over the turret's drip ring and its foot spread out, along the hull's right edge it hangs over the edge"""
    n = (6, 4, 3)[k.lod - 1]; m = (27, 10, 6)[k.lod - 1]; w = np.random.RandomState(29).uniform(-1, 1, (15, 6, 3)); t, Q = W_TUR; h0, H = W_HULL; G = np.zeros((m, n, 3)); J = np.linspace(0, 5, n).round().astype(int) if k.lod < 3 else [0, 3, 5]
    for i, a in enumerate(np.linspace(100, 292, m)):
        u = np.interp(a, (100, 292), (0, 13.99)); j0 = int(u); q = w[j0] * (1 - u % 1) + w[j0 + 1] * (u % 1); r = np.radians(a); tip = min(1, (a - 100) / 12, (292 - a) / 12)          # both ends run out flat
        p = lambda rad, z: H.T @ (Q @ np.array([rad * np.cos(r), rad * np.sin(r), z]) + t - h0); o = p(1, 0) - p(0, 0); o = np.array([*o[:2], 0]) / np.hypot(*o[:2]); edge = p(49.6, 0)[1] < -41.4
        if edge:          # over the hull's edge: from the belly down and over it
            x, y = p(49.6, 0)[:2]; c = p(0, 0)[:2]; f = (-41.4 - c[1]) / (y - c[1]); x = c[0] + (x - c[0]) * f; b = p(0, -1.6); up = H.T @ Q[:, 2]; z = b[2] - (up[0] * (x - b[0]) + up[1] * (-41.4 - b[1])) / up[2]; o = np.array([0.25 * o[0], -1, 0])
            K_ = [(-1.5, z + 0.7), (1.6, z + 0.3), (0.3, z - 1.3), (2.4, z - 2.4), (1.9, 57.4), (1.9 + 1.4 * tip, 57.4 - 4.6 * tip)]; at = np.array([x, -41.4, 0.])
        else:
            z = p(49.6, -1.7)[2]; g = 58 - max(0, -60 - p(54, 0)[0]) * 0.0318; K_ = [(0.6, z + 3.0), (2.2, z + 1.0), (-0.4, z - 0.7), (3.2, z - 1.5), (1.4, g + 0.9), (3.4 + 3.4 * tip, g + 0.75)]; at = np.array([*p(49.6, 0)[:2], 0.])
        for j, l in enumerate(J):
            d, z_ = K_[l]; am = ((0.5, 1.4, 0.8, 1.9, 0.9, 2.6) if not edge else (0.5, 1.0, 1.1, 1.4, 0.9, 1.6))[l]; G[i, j] = h0 + H @ (at + o * (d + am * q[l, 0]) + [0, 0, z_ + ((1.1 if not edge else 0.2), (0.8 if not edge else 0.3), 0.5, 0.8, 0.4, 0.7 if not edge else 1.6)[l] * (q[l, 1] if l < 5 or edge else abs(q[l, 1]))] + np.cross([0, 0, 1], o) * 0.8 * q[l, 2])
    with k.use(thin=0.8, torn=0.6, ashy=0.6): sheet(k, G[::-1], 'paint', 0.6, upto=3, edge=k.lod < 3)


def wreck(k):
    """burnt out: the turret thrown off its ring and dropped askew, hatches blown open, wheels on bare rims, belly down, the left track off and one wheel lying beside it, skirts and
    canvas burnt away, fuel tanks burst, engine deck open. Static, one model; runs on the kit's LOD 1..3"""
    with k.use(burn=1.0): wreck_(k)          # burn: painted by burnt_e alone


def wreck_(k):
    far = k.lod > 1; g = np.random.RandomState(2)
    with k.tag('hull'), k.at(*W_HULL): hull(k, 2)
    with k.tag('gear'):
        for s in S:
            for i, x in enumerate(WX):
                if s > 0 and i == 1: continue
                with k.at((x, s * TY, WZ_B)), k.at((0, 0, 0), np.diag([1, s, 1.0]) @ R('x', 3.5 * g.uniform(-1, 1)) @ R('y', 23 * i + 9 * s)), k.inst('wheel'): bare_wheel(k, WR, 6.6, 5.0)
            with k.at(on_hull(IDLER[0], s * TY, IDLER[1]), np.diag([1, s, 1.0])), k.inst('idler'): bare_wheel(k, IR, 5.0, 5.6)
            with k.at(on_hull(SPROCKET[0], s * TY, SPROCKET[1]), np.diag([1, s, 1.0])), k.inst('sprocket'):
                if far: k.min_sides = n = (16, 9)[k.lod - 2]; k.turn([(-9.8, 0), (-9.8, PR + 1.0), (9.8, PR + 1.0), (9.8, 0)], 'track', n, axis='y', upto=3); del k.min_sides
                else:
                    bare_sprocket(k)
        with k.at(*W_WHEEL), k.inst('wheel'), k.warp(K.dent(np.array(W_WHEEL[1] @ np.array([12.0, 6.0, -10.0])) + W_WHEEL[0], 7.0, 1.6, d=-(W_WHEEL[1] @ np.array([0.7, 0.4, -0.6])))): bare_wheel(k, WR, 6.6, 5.0, loose=True)          # its rim bent where it fell
    with k.tag('ash'): ash(k)
    with k.tag('collar'): collar(k)
    with k.at(*W_TUR):
        with k.tag('turret'): turret(k, 2)
        with k.tag('barrel'), k.at(K.TRUNNION, W_GUN): barrel(k, 2)


def bare_wheel(k, r, w, gap, loose=False):
    """a dual wheel without its tyres. LOD1 and 2 are the same two discs with fewer sides: the dished face with the pressing as paint, two rims and the slot between them"""
    if k.lod == 1: wheel(k, r, w, gap, bare=2 if loose else 1); return          # 2: the one on the ground shows its inner disc as well
    o = gap / 2 + w; q = r - 1.9; f = k.lod == 2; n = ((15, 9) if r > 15 else (12, 7))[k.lod - 2]; t = np.radians(np.arange(n) * 360 / n + 6); pc = Piece(); P = [(0.0, o + 1.2), (0.30 * r, o + 0.4), (0.62 * r, o - 1.6), (q, o - 0.8)] if f else [(0.0, o + 0.4), (0.5 * r, o - 1.0), (q, o - 0.6)]
    V = np.vstack([(0, P[0][1], 0)] + [np.column_stack([a * np.cos(t), np.full(n, y), a * np.sin(t)]) for a, y in P[1:]]); i = np.arange(n); j = (i + 1) % n; F = [np.column_stack([i * 0, 1 + j, 1 + i])]
    for a in range(len(P) - 2): u = 1 + a * n; F.append(np.vstack([np.column_stack([u + i, u + j, u + n + j]), np.column_stack([u + i, u + n + j, u + n + i])]))
    with k.use(wr=r, wh=q, wf=2, wp=0.0, mud=0, dust=0.55, wear=0.8): pc.put(V, 0.5 + 0.5 * V[:, [0, 2]] / q, np.vstack(F), pc.chart(2 * q, 2 * q, 'wheel'), 70.0); k.emit(pc, 3)
    k.min_sides = n
    with k.use(wr=r, wh=0, wf=2, mud=0):
        if f: k.turn([(o - w, r * 0.45), (o - w, q), (o - 0.8, q)], 'wheel', n, axis='y', ph=6, upto=3); k.turn([(-o, 0), (-o, q), (w - o, q), (w - o, r * 0.45)], 'wheel', n, axis='y', ph=6, upto=3)
        else: k.turn([(-o, 0), (-o, q), (o - 0.6, q)], 'wheel', n, axis='y', ph=6, upto=3)
    del k.min_sides


def bare_sprocket(k):
    """the drive sprocket for eyes 60 u away: two rings of teeth with round roots and flanks, a turned drum between them, the bolted dish outside"""
    a = 2 * np.pi / TEETH; pr = [(-0.37, PR - 1.75), (-0.22, PR - 0.5), (-0.11, PR + 1.6), (0.11, PR + 1.6), (0.22, PR - 0.5), (0.37, PR - 1.75)]; Q = [(b * np.cos((i + f) * a), b * np.sin((i + f) * a)) for i in range(TEETH) for f, b in pr]
    with k.use(wear=2.4, polish=1.0): k.ext(Q, 8.5 - 0.8, 8.5 + 0.8, 'track', 'y', 0, 0, caps=(1, 1), upto=1, lo=Q)
    with sided(k, 24):
        with k.printed([((PR - 3.6) * np.cos((i + 0.5) * a), 10.0, (PR - 3.6) * np.sin((i + 0.5) * a)) for i in range(TEETH)], 0.7): k.turn([(9.2, PR - 2.2), (10.6, PR - 2.6), (10.0, PR * 0.60), (7.6, PR * 0.40), (10.8, PR * 0.2), (11.0, 0)], 'paint', 28, axis='y', upto=1)
    with sided(k, 20), k.use(td=0.4): k.turn([(-9.3, 0), (-9.3, PR + 0.6), (-7.7, PR + 0.6), (-7.7, PR - 3.4), (7.8, PR - 3.4)], 'track', 20, axis='y', upto=1)


# ---------------------------------------------------------------- materials this tank adds or paints in its own way (the shared ones stay as they are for the other tank)
from tankmat import mix, c_, raw
import tankpaint as TP
M.MATS.setdefault('brass', lambda s: M.raw(np.tile(M.c_(0.60, 0.47, 0.24), (s.n, 1)) * (1 + 0.15 * s.mid[:, None]), 0.34, 0.9, None, 0))
M.MATS.setdefault('copper', lambda s: M.raw(np.tile(M.c_(0.50, 0.30, 0.20), (s.n, 1)), 0.38, 0.9, None, 0))


M.GREEN['e'] = c_(0.302, 0.320, 0.238)          # eight summers old: greyer than the paint in the tin


def piece_tones(s):
    """what was painted, bleached or replaced at another time has another green: (tone, saturation) of every texel by the place it sits on the tank, so all LODs agree. Hull's frame, turret at rest"""
    x, y, z = s.x, s.y, s.z; ay = np.abs(y); t = np.ones(s.n, np.float32); q = np.ones(s.n, np.float32)
    def on(m, a, b): t[m] = a; q[m] = b
    hull = z < 61.7; up = z > 61.7; fen = hull & (z > 48.35)
    on(hull & (x > 107) & (ay < 40.5) & (z > 43), 1.05, 0.88); on(hull & (x < -57) & (x > -127) & (ay < 43) & (z > 49), 0.92, 0.80); on(hull & (x < -119) & (ay > 44), 0.95, 0.82)          # glacis block, engine deck, rear mudguards
    on(fen & (x > 59) & (x < 103) & (y > 46), 1.08, 0.80); on(fen & (x > 13) & (x < 58) & (y > 46), 0.93, 1.02); on(fen & (x > -59) & (x < -19) & (y < -46), 0.88, 1.10)          # bins: a faded one, two younger ones
    on(fen & (x > -26.5) & (x < 101.5) & (y < -46), 1.03, 0.76); on(fen & (x > -26.5) & (x < 11.5) & (y > 46), 1.03, 0.76); on(fen & (x > -105) & (x < -71) & (y > 46), 0.90, 0.62)          # fuel cells; exhaust box, browned by its heat
    on(hull & (x < -127.6) & (ay < 41.6) & (z > 38), 0.89, 0.66)          # drums: from the depot, not from the works
    k = np.clip(np.searchsorted(-np.array(SX), -x) - 1, 0, 5); m = hull & (ay > 70.4) & (z < 48.1); t[m] = np.array([0.98, 1.06, 0.84, 1.03, 0.93, 1.00])[k][m]; q[m] = np.array([0.90, 0.78, 1.22, 0.84, 0.90, 0.80])[k][m]          # skirts: the third sheet is new
    a = np.hypot((x - 2) / 66.5, y / 59.0); r = np.hypot(x - 2, y / 0.95); on(up & (x > 0) & (z < 96) & (a > 0.88), 1.04, 0.86); on(up & (x < 0) & (z > 70) & (z < 85.5) & (r > 51.2) & (y > -46) & (y < 46), 1.06, 0.78); on(up & (x < -56) & (np.abs(y) < 12.8) & (z > 70) & (z < 85.5), 0.93, 0.98)          # brow armour, bins at the rear
    on(up & (x > -40) & (x < 0) & (y < -46) & (z < 85), 0.84, 0.72); on(up & (x < 5) & (y > 50), 0.90, 0.90); on(up & (x > 55) & (z > 88) & (ay < 9.5), 1.06, 1.06)          # ammunition boxes, smoke tubes, rangefinder
    return t, q


def aged(s, col):
    """tone of the piece, sun and dust on what looks up, dirt that stays in the corners"""
    t, q = piece_tones(s); k_ = 1.0 if getattr(s, 'scheme', 'plain') in ('plain', None) else 0.45; t, q = 1 + (t - 1) * k_, 1 + (q - 1) * k_          # the pattern was sprayed over all of them in one go
    g = (col @ c_(0.30, 0.59, 0.11))[:, None]; col = (g + (col - g) * q[:, None]) * t[:, None]; n = s.f(0.045, 3, 630)
    col = mix(col, c_(0.415, 0.395, 0.310) * (1 + 0.08 * s.hi)[:, None], (0.13 + 0.30 * smoothstep(-0.25, 0.45, n + 0.45 * s.mid)) * smoothstep(0.35, 0.95, s.up))
    return mix(col, c_(0.150, 0.130, 0.095), np.clip(0.42 * smoothstep(2.6, 0.2, s.cv + 1.3 * s.mid + 0.5 * s.hi) + 0.16 * smoothstep(0.15, 0.55, -n + 0.5 * s.mid) * (1 - s.up), 0, 0.5))


def paint_e(s, base=None, ripple=False, gloss=0.0):
    """Soviet protective green, brushed on and sun-bleached. Chips are small and hard-edged: they sit on edges and where boots and hands go, not in clouds over closed lids"""
    base = TP.tone(s, M.GREEN['e']) if base is None else base; w = np.clip(s.p('wear', 1.0), 0, 3); ru = s.p('rust', 0.5); cast = s.p('cast'); sf = s.p('scuff')
    col = base * (1 + 0.030 * s.tone() + 0.09 * s.lo + 0.06 * s.mid + 0.03 * s.hi + 0.02 * s.fine)[:, None]; fade = np.clip(0.55 * s.up + 0.8 * smoothstep(-0.15, 0.45, s.lo), 0, 1); col = mix(col, col * 1.06 + c_(0.024, 0.022, 0.020), fade * 0.5)
    if base is not None and base is not CREAM: col = aged(s, col)
    rough = 0.42 - gloss + 0.09 * s.lo + 0.06 * s.mid + 0.03 * s.fine; h = 0.010 * s.f(1.6, 2, 410) + 0.10 * cast * (s.f(1.05, 3, 411) + 0.5 * s.f(0.30, 2, 412))
    if ripple:
        v = s.S[:, 1] / 0.62; u = np.abs(s.S[:, 0] / s.wh()[:, 0] - 0.5) * 2; q = np.abs(np.sin(np.pi * (v + 0.35 * u * u + 0.25 * s.mid))); h = h + 0.10 * q * (1 - 0.6 * u); col = col * (0.88 + 0.13 * q)[:, None]
    n1, n2 = s.f(0.95, 2, 600), s.f(2.3, 2, 601); pat = smoothstep(-0.12, 0.40, s.f(0.10, 3, 602) + 0.15 * s.mid + 0.10 * (w - 1))
    edge = w * np.exp(-(s.ed / 0.42) ** 2) * pat * 0.95; rub = sf * smoothstep(-0.15, 0.35, s.f(0.16, 3, 603)) * 0.62; stray = w * smoothstep(0.30, 0.55, s.f(0.06, 3, 604)) * 0.34
    c = np.maximum(np.maximum(edge, rub), stray) + 0.55 * n1 + 0.30 * n2; chip = smoothstep(0.66, 0.74, c) * smoothstep(0.25, 0.5, s.ao); halo = smoothstep(0.44, 0.66, c) * (1 - chip)
    col = mix(col, col * 1.22 + 0.035, halo * 0.55); old = smoothstep(-0.25, 0.25, s.mid + 0.5 * n1) * np.clip(1.15 * ru, 0, 1); pol = np.clip(s.p('polish'), 0, 1)
    bare = mix(np.tile(c_(0.30, 0.285, 0.265), (s.n, 1)) * (1 + 0.2 * n2)[:, None], c_(0.235, 0.155, 0.110), old * (1 - pol)); col = mix(col, bare, chip); rough += (0.46 + 0.32 * old - rough) * chip; metal = chip * (0.75 - 0.65 * old); h -= 0.035 * chip
    scr = smoothstep(0.955, 0.98, M.ridged(s.x * 0.10 + s.z * 0.06, s.y * 0.22, s.z * 0.25 - s.x * 0.04, 2, seed=417)) * smoothstep(0.05, 0.3, s.lo) * np.clip(w, 0, 2) * 0.4; col = mix(col, col * 1.22 + 0.04, scr)
    # rust weeps from joints, runs down upright plates; rain leaves pale streaks
    we = ru * (smoothstep(0.7, 0.05, s.cv + 0.3 * s.mid) * smoothstep(0.05, 0.5, s.f(0.09, 3, 418) + 0.3 * s.hi) * 0.40 + smoothstep(0.28, 0.6, s.run) * smoothstep(6.0, 0.6, s.ed) * (1 - s.up) * 0.22); col = mix(col, M.RUST_L * 0.60, np.clip(we, 0, 0.5) * (1 - chip))
    col = mix(col, col * 1.12 + 0.02, smoothstep(0.1, 0.45, -s.run) * (1 - s.up) * 0.35 * (1 - chip)); return raw(col, rough, metal, h, 1 - chip)


def skirt_e(s):
    """rubber sheet with fabric in it, painted once: the coat has gone along folds and the lower edge, grey scuffs, frayed threads; no rust, no bare metal"""
    z = s.z; low = smoothstep(37, 29.5, z + 2.5 * s.mid + 1.2 * s.hi); f = s.f(0.10, 3, 432); n1 = s.f(1.1, 2, 605); col = aged(s, TP.tone(s, M.GREEN['e']) * c_(0.93, 0.93, 0.92) * (1 + 0.10 * s.lo + 0.08 * s.mid + 0.03 * s.fine)[:, None]); rb = c_(0.135, 0.132, 0.124) * (1 + 0.22 * s.mid + 0.1 * s.fine)[:, None]
    ver = M.fbm(s.x * 0.9, s.y, s.z * 0.05, 3, seed=606); c = 0.62 * low + 0.75 * f + 0.35 * ver + 0.28 * n1 + 0.25 * smoothstep(1.6, 0.2, s.ed); off = smoothstep(0.40, 0.52, c); thin = smoothstep(0.12, 0.40, c)
    col = mix(mix(col, mix(col, rb, 0.5), thin * 0.6), rb, off); sc = smoothstep(0.30, 0.55, M.fbm(s.x * 0.05 + s.z * 0.02, s.y, s.z * 1.1, 3, seed=607)) * smoothstep(-0.2, 0.3, s.lo); col = mix(col, col * 0.7 + 0.13, sc * 0.45)
    weave = 0.5 + 0.5 * np.sin(s.S[:, 0] * 7) * np.sin(s.S[:, 1] * 7); return raw(col, 0.78 + 0.10 * off, 0, 0.16 * s.f(0.13, 2, 433) + 0.02 * weave * off + 0.015 * s.fine, 1 - off)


def rubber_e(s):
    """tyre: dark grey, dusty, chunks out of the shoulder; stays darker than the steel it runs on"""
    o = OLD['rubber'](s); o['color'] = mix(c_(0.092, 0.091, 0.088) * (1 + 0.18 * s.mid + 0.12 * s.hi)[:, None], c_(0.30, 0.275, 0.235), 0.10 + 0.22 * smoothstep(-0.1, 0.5, s.mid + 0.4 * s.hi)); s.z = np.full(s.n, 62.0, np.float32); return o


def wheel_e(s):
    """road wheel and idler, drawn in rings round the hub: painted pressing, oval openings in the pockets with a turned lip, bolts of the hub, grease, dust in the pockets, mud film towards the rim.
    The wheels turn and share texels, so nothing here knows up from down. wf: a far LOD, whose flat face shows arms, pockets (and tyre) as paint; 2: burnt, no tyre"""
    wr, wh, wf = s.p('wr', 1.0), s.p('wh'), s.p('wf'); W = s.wh(); u = (2 * s.S / W - 1) * wh[:, None]; rho = np.where(wh > 0, np.hypot(u[:, 0], u[:, 1]), 0.86 * wr); a = np.degrees(np.arctan2(u[:, 1], u[:, 0])) + s.p('wp'); aa = np.abs((a + 36) % 72 - 36); q = rho / wr; outer = (s.N[:, 1] * np.sign(s.y) > 0.05) & (wh > 0)
    s.z = np.full(s.n, 48.0, np.float32); o = paint_e(s); o['color'] = o['color'] * c_(0.90, 0.88, 0.90); arm = smoothstep(19, 11, aa) * smoothstep(0.80, 0.74, q) + smoothstep(0.36, 0.33, q); arm = np.clip(arm + smoothstep(0.76, 0.80, q), 0, 1); d = (np.abs((q - 0.556) / 0.150) ** 3 + np.abs((36 - aa) / (17.0 - 6 * np.clip((0.50 - q) / 0.1, 0, 1))) ** 3) ** (1 / 3)          # openings: triangles with round corners that fill the pockets
    hole = smoothstep(1.06, 0.94, d) * outer; lip = np.exp(-((d - 1.2) / 0.13) ** 2) * outer * (wf < 1); far = np.clip(wf, 0, 1)
    o['color'] = o['color'] * (0.80 - (0.36 * far + 0.12) * (1 - arm) * outer)[:, None]; o['color'] = mix(o['color'], o['color'] * 1.18 + 0.03, lip * 0.7)
    if getattr(s, 'scheme', None) == 'parade': r_ = np.where((wf > 0.5) & (wf < 1.5), wr - 2.4, wh - 0.6); o['color'] = mix(o['color'], TP.COL['e']['white'], 0.95 * smoothstep(-0.12, 0.12, np.minimum(rho - r_ + 1.7, r_ - rho)) * outer)          # white rims for the march past
    gn = s.f(2.0, 2, 621); dirt = np.clip(smoothstep(0.60, 0.95, q + 0.10 * s.mid + 0.05 * gn) * (0.14 + 0.34 * smoothstep(-0.1, 0.4, s.mid + 0.4 * s.hi + 0.5 * gn)) + (1 - arm) * 0.24 * smoothstep(-0.2, 0.3, s.mid + 0.4 * gn), 0, 0.6) * (0.3 + 0.7 * getattr(s, 'clean', 1.0)); o['color'] = mix(o['color'], M.MUD * (0.68 + 0.15 * s.hi)[:, None], dirt); o['rough'] += (0.93 - o['rough']) * dirt; o['metal'] *= 1 - dirt
    b = np.radians((a + 18) % 36 - 18) * rho; e = np.hypot(rho - 0.252 * wr, b) / 0.62; bolt = smoothstep(1.05, 0.8, e) * outer * (wf < 1); rg = smoothstep(1.8, 1.1, e) * (1 - bolt) * outer * (wf < 1); o['height'] += 0.38 * bolt + 0.22 * lip - 0.5 * hole; o['color'] = mix(o['color'] * (1 - 0.45 * rg)[:, None], c_(0.36, 0.35, 0.33), bolt * 0.45)
    gr = smoothstep(0.34, 0.18, q + 0.06 * s.mid) * smoothstep(-0.2, 0.3, M.fbm(np.cos(np.radians(a)) * 2, np.sin(np.radians(a)) * 2, q * 1.5, 2, seed=608)) * outer * (rho > 0.18 * wr); o['color'] = mix(o['color'], c_(0.07, 0.062, 0.052), gr * 0.55); o['rough'] += (0.35 - o['rough']) * gr * 0.5
    o['color'] = mix(o['color'], c_(0.016, 0.015, 0.014), hole); o['metal'] *= 1 - hole; o['paint'] *= 0.6 * (1 - hole); o['hole'] = hole; o['rim'] = np.where(wh > 0, wr - rho, 4.6)          # for the fire: openings stay black, ash of the tyre lies towards the rim (u inside the tyre's tread; the bare rim ends at 1.9)
    ty = (wf > 0.5) & (wf < 1.5) & (rho > wr - 2.4) & (wh > 0); o['color'][ty] = c_(0.115, 0.112, 0.105) * (1 + 0.15 * s.mid[ty])[:, None]; o['metal'][ty] = 0; o['rough'][ty] = 0.9; o['paint'][ty] = 0; return o


def grate(s):
    """a grille seen whole: slats and the dark between them. gr = (axis across the slats, frame, pitch, width, height)"""
    o = paint_e(s); W = s.wh(); gr = np.array([p.get('gr', (0, 1, 2, 10, 10)) for p in s.c.parts], np.float32)[s.c.part]; ax = gr[:, 0].astype(int); t = s.S / W; dim = gr[:, 3:5]; q = t * dim; c = np.where(ax == 0, q[:, 0], q[:, 1]); face = np.abs(W[:, 0] / W[:, 1] - dim[:, 0] / dim[:, 1]) < 0.05 * dim[:, 0] / dim[:, 1]
    fr = (np.minimum(q, dim - q).min(1) < gr[:, 1]); ph = ((c - gr[:, 1]) / gr[:, 2]) % 1; k = np.where(ph < 0.13, 0.05, np.where(ph < 0.42, 0.42, 0.92)); k = np.where(face & ~fr, k, 1.0).astype(np.float32); o['color'] = o['color'] * k[:, None]; o['metal'] = o['metal'] * (k > 0.8); o['height'] = -0.5 * (k < 0.3).astype(np.float32)
    if (s.p('heat') > 0.95).any(): o['color'] = mix(o['color'], M.SOOT * 1.5, np.where(face, 0.62, 0.3) * (s.p('heat') > 0.95))
    return o


def gouge(s):
    """a hit: the plate scorched as damaged_e does it round about, a thin bright lip where the steel broke, bare dull steel down into a hollow full of soot"""
    v = (s.S / s.wh() - 0.5) / 0.40; q = np.hypot(*v.T); a = np.arctan2(v[:, 1], v[:, 0]); ray = M.fbm(np.cos(a) * 3, np.sin(a) * 3, 0 * q, 3, seed=609); g2 = s.f(1.6, 2, 622); e = q + 0.16 * ray + 0.05 * s.hi
    lip = np.exp(-((e - 0.61) / 0.045) ** 2); inn = smoothstep(0.62, 0.54, e); core = smoothstep(0.50, 0.22, e + 0.06 * g2)
    col = mix(c_(0.120, 0.092, 0.072) * (1 + 0.25 * s.mid + 0.2 * g2)[:, None], c_(0.255, 0.245, 0.235) * (1 + 0.25 * ray + 0.2 * g2)[:, None], inn); col = mix(col, M.STEEL * 1.05, lip * (0.65 + 0.6 * np.clip(ray + 0.3, 0, 1))); col = mix(col, c_(0.020, 0.018, 0.017), core)
    return raw(col, 0.82 - 0.40 * np.maximum(lip, 0.6 * inn * (1 - core)), np.clip(0.9 * lip + 0.65 * inn * (1 - core), 0, 1), 0.30 * lip - 0.95 * smoothstep(0.62, 0.15, e) + 0.12 * ray * inn - 0.10 * np.exp(-((q - 0.95) / 0.12) ** 2), 0, keep=1, gouge=1)


def ash_m(s): v = smoothstep(-0.25, 0.30, s.f(0.10, 4, 610) + 0.3 * s.hi); return raw(mix(np.tile(c_(0.085, 0.080, 0.075), (s.n, 1)), c_(0.42, 0.405, 0.385), v * 0.8) * (1 + 0.15 * s.fine)[:, None], 0.95, 0, 0.25 * s.f(0.8, 3, 611), 0, keep=1)


OLD = {n: M.MATS[n] for n in ('paint', 'weld', 'skirt', 'rubber', 'sleeve', 'inner')}
def own(name, f): old = OLD[name]; M.MATS[name] = lambda s: f(s) if s.side == 'e' else old(s)
def sleeve_e(s): o = paint_e(s, TP.tone(s, M.GREEN['e']) * c_(0.90, 0.92, 0.93)); o['height'] += 0.10 * s.f(0.16, 2, 460); return o
def pad_e(s): return M.canvas(s, c_(0.235, 0.185, 0.145))          # leathercloth round the hatch and on the seat
def zinc_e(s):
    """galvanised sheet that has carried oil, sand and mortar: dull grey, white bloom, brown runs, rust at rim and dents"""
    n, m = s.f(0.45, 3, 640), s.f(0.9, 3, 641); col = c_(0.42, 0.425, 0.405) * (1 + 0.16 * n + 0.05 * s.fine)[:, None]; col = mix(col, c_(0.46, 0.46, 0.44), smoothstep(0.18, 0.5, m) * 0.45); col = mix(col, c_(0.215, 0.180, 0.135), 0.55 * smoothstep(0.0, 0.45, s.run + 0.35 * m) * (1 - s.up) + 0.45 * s.up * smoothstep(-0.2, 0.4, n))
    e = smoothstep(0.9, 0.1, s.ed + 0.8 * m) * 0.55; return raw(mix(col, c_(0.235, 0.130, 0.080), e), 0.58 + 0.25 * e, 0.30 * (1 - e), 0.03 * s.fine + 0.05 * n, 0)
CREAM = c_(0.60, 0.60, 0.54)
def inner_e(s): o = paint_e(s, CREAM); o['paint'][:] = 0; o['color'] *= (0.35 + 0.65 * s.ao)[:, None]; return o
for n_, f_ in (('paint', paint_e), ('weld', lambda s: paint_e(s, ripple=True)), ('skirt', skirt_e), ('rubber', rubber_e), ('sleeve', sleeve_e), ('inner', inner_e)): own(n_, f_)
M.MATS.update(pad=pad_e, zinc=zinc_e, wheel=wheel_e, grate=grate, gouge=gouge, ash=ash_m)


def shaded(f):
    """k.use(shade=...): a LOD carries the average of the dark or bright fittings it no longer has (SHADE, by LOD)"""
    def g(s):
        o = f(s)
        if s.side == 'e': o['color'] = o['color'] * s.p('shade', 1.0)[:, None]
        return o
    return g


for n_ in list(M.MATS): M.MATS[n_] = shaded(M.MATS[n_])


def damaged_e(o, s, hits):
    """after a fight: each hit a crater in the normal map with a sharp bare lip, splinter scratches out from it, soot that climbs from it; smoke and burnt oil from the engine deck"""
    if 'gouge' in o or (s.p('burn') > 0).any(): return o
    so = 0.10 * smoothstep(0.0, 0.5, s.lo + 0.3 * s.mid)
    for p, r in hits:
        d = s.P - np.asarray(p, np.float32); near = (np.abs(d).max(1) < r * 6)
        if not near.any(): continue
        d = d[near]; q = np.linalg.norm(d, axis=1) / r; a = np.arctan2(d[:, 2], d[:, 0] + 0.7 * d[:, 1]); mi, hi = s.mid[near], s.hi[near]; ray = M.fbm(np.cos(a) * 4.5, np.sin(a) * 4.5, 0 * q, 3, seed=480); C, Mt, Ro, H_, Pn = [o[x][near] for x in ('color', 'metal', 'rough', 'height', 'paint')]
        flat = smoothstep(1.35, 1.05, q + 0.35 * ray + 0.12 * hi); g = smoothstep(0.80, 0.72, q + 0.22 * ray + 0.10 * hi); sp = smoothstep(0.30, 0.42, ray + 0.12 * hi) * smoothstep(3.4, 1.0, q)
        C = mix(C, c_(0.165, 0.115, 0.085), flat * 0.85); C = mix(C, M.STEEL * 0.85, np.maximum(g, sp * 0.75)); m_ = np.maximum(g, sp * 0.75); Mt = Mt * (1 - flat) + 0.9 * m_ * (1 - Mt * (1 - flat)); Ro += (0.36 - Ro) * m_; H_ = H_ - 0.55 * np.exp(-(q / 0.42) ** 2) + 0.38 * np.exp(-((q - 0.78) / 0.16) ** 2) * (1 + 0.5 * ray); Pn = Pn * (1 - np.maximum(flat, sp))
        up = smoothstep(-0.4, 1.0, d[:, 2] / r); so[near] = np.maximum(so[near], (0.88 * smoothstep(3.6, 0.9, np.hypot(q * (1 - 0.45 * up), 0 * q) + 0.8 * ray + 0.35 * mi)) * (1 - 0.75 * np.maximum(g, sp)))
        for x, v in (('color', C), ('metal', Mt), ('rough', Ro), ('height', H_), ('paint', Pn)): o[x][near] = v
    fire = smoothstep(58, 14, np.hypot(s.x + 98, (s.y - 16) * 0.9) + 16 * s.lo + 9 * s.mid) * smoothstep(38, 52, s.z) * (s.x < -40) * (s.z < 63); tr = smoothstep(26, 8, np.hypot(np.hypot(s.x + 44, s.y + 27), (s.z - 80) * 0.8) + 9 * s.lo + 6 * s.mid) * (s.z > 66); so = np.maximum(so, np.maximum(0.93 * fire, 0.52 * tr))
    chips = smoothstep(0.50, 0.56, s.f(0.7, 2, 612) + 0.25 * s.lo) * o['paint'] * 0.9; o['color'] = mix(o['color'], M.STEEL * 0.62, chips); o['metal'] = np.maximum(o['metal'], 0.6 * chips)
    tn = s.p('torn')
    if (tn > 0).any():          # sheet that burst: grey steel where the paint flew off, what paint is left is singed, darkest along the tear
        g = s.f(0.9, 3, 623); b = smoothstep(0.42, 0.50, 0.62 * tn + 0.75 * s.f(0.13, 3, 624) + 0.35 * g - 0.38 * smoothstep(1.6, 0.4, s.ed + 0.5 * g)); on = tn > 0; q = o['color'] * c_(0.46, 0.43, 0.40) * (1 + 0.2 * g)[:, None]; q = mix(q, c_(0.215, 0.208, 0.200) * (1 + 0.16 * g + 0.12 * s.mid)[:, None], b)
        q = mix(q, c_(0.13, 0.085, 0.06), 0.55 * smoothstep(0.05, 0.4, s.mid + 0.3 * g)); o['color'] = np.where(on[:, None], q, o['color']); o['metal'] = np.where(on, 0.7 * b, o['metal']); o['rough'] = np.where(on, 0.62 - 0.14 * b + 0.1 * g, o['rough']); o['paint'] = np.where(on, 0, o['paint']); lp = on * np.exp(-((s.ed + 0.12 * g) / 0.34) ** 2) * smoothstep(-0.35, 0.1, s.mid); o['color'] = mix(o['color'], M.STEEL * 0.95, 0.8 * lp); o['rough'] -= 0.2 * lp; so = np.where(on, np.minimum(so, 0.40), so); so = np.maximum(so, on * 0.45 * smoothstep(0.0, 0.5, s.lo + 0.4 * s.mid)) * (1 - 0.8 * lp)
    if 'keep' not in o: o['color'] = mix(o['color'], M.SOOT * 1.3, np.clip(so, 0, 0.94)); o['rough'] += (0.90 - o['rough']) * so; o['metal'] *= 1 - 0.85 * so
    return o


def w_fires():
    """where the wreck burnt, in its own frame: [(point, radius that is white-hot, reach, squash of z)]"""
    t = lambda *p: W_TUR[1] @ np.asarray(p, float) + W_TUR[0]; h = on_hull
    return [(h(-52, 0, 58), 16, 30, 1.3), (h(-86, 6, 58), 14, 30, 1.3), (h(5, 0, 55), 45, 15, 2.6), (h(87, 22, 58), 11, 13, 1.3), (h(82, -58, 54), 8, 15, 1.2), (h(40, -58, 54), 9, 16, 1.2), (h(2, -58, 54), 9, 15, 1.2), (h(-8, 58, 54), 9, 15, 1.2),
            (t(-12, 19, ROOF), 12, 16, 1.2), (t(*HATCH, ROOF), 15, 18, 1.2), (t(48, 0, 18), 10, 16, 1.0)]


_GHOST = {}


def burnt_e(o, s):
    """burnt out. The look follows the fire: pale ash and scaled bare steel where it was hottest (engine deck, turret ring, open hatches, burst fuel cells), oxide red round that, a black fringe where soot
    settled, and only far from it, low at the bow and at the muzzle, the old paint, sooty and blistered. Whole plates change tone, exposed upper edges rust first, hollows stay black"""
    a, m, b, c = s.f(0.016, 3, 490), s.f(0.055, 3, 492), s.f(0.17, 3, 491), s.f(0.75, 2, 495); q_ = lambda *v: np.tile(c_(*v), (s.n, 1))
    if 'keep' in o and 'gouge' not in o: o['color'] = o['color'] * 0.80; o['rough'] = np.maximum(o['rough'], 0.8); return o
    gg = {k: v.copy() for k, v in o.items() if k in ('color', 'height')} if 'gouge' in o else None
    if gg: v = (s.S / s.wh() - 0.5) / 0.40; gq = np.hypot(*v.T); o['color'] = np.tile(M.GREEN['e'], (s.n, 1)); o['paint'] = np.ones(s.n, np.float32); o['height'] = 0 * gq
    H = np.zeros(s.n, np.float32); near = np.full(s.n, 999.0, np.float32); wob = 7 * m + 4 * b
    for p, r0, r1, z in w_fires(): d = np.sqrt((s.x - p[0]) ** 2 + (s.y - p[1]) ** 2 + (z * (s.z - p[2])) ** 2) + wob; H = np.maximum(H, np.exp(-(np.maximum(d - r0, 0) / r1) ** 2)); near = np.minimum(near, d - r0)
    up = s.up; h = H + 0.20 * a + 0.07 * s.tone() + 0.08 * m + 0.04 * c
    rust = mix(mix(q_(0.150, 0.092, 0.068), q_(0.290, 0.165, 0.105), np.clip(0.45 + 0.9 * b + 0.4 * c, 0, 1)), q_(0.375, 0.225, 0.135), np.clip(0.9 * b + 0.8 * c - 0.05, 0, 1) * 0.6)
    scale = mix(q_(0.205, 0.180, 0.165), q_(0.275, 0.240, 0.215), np.clip(0.5 + 0.9 * b + 0.3 * c, 0, 1)); black = q_(0.066, 0.060, 0.056) * (1 + 0.35 * b + 0.2 * c)[:, None]
    ox = smoothstep(0.06, 0.34, h + 0.10 * b); col = mix(mix(black, scale, smoothstep(-0.30, 0.25, a + 0.5 * b) * 0.55), rust, ox * 0.92); col = mix(col, scale, smoothstep(0.45, 0.72, h) * (0.55 + 0.3 * (1 - up)))
    pale = smoothstep(0.52, 0.86, h + 0.10 * c) * (0.25 + 0.75 * up) * smoothstep(-0.55, 0.05, m + 0.6 * b + 0.3 * c); ay = s.p('ashy'); fine = s.f(1.3, 3, 650) if (ay > 0).any() else 0 * h
    col = mix(col, mix(mix(q_(0.150, 0.132, 0.120), q_(0.225, 0.196, 0.172), np.clip(0.5 + 0.8 * b + 0.5 * c, 0, 1)), rust, smoothstep(0.10, 0.55, b + 0.5 * m) * 0.38), ay * smoothstep(0.30, 0.60, h))          # ashy: thin torn sheet in the heat: bare grey-brown steel, only a dusting of ash where it can lie
    pale *= 1 - ay * (1 - smoothstep(0.50, 0.92, up) * smoothstep(-0.10, 0.42, 0.45 * m + 0.6 * c + 0.7 * fine + 0.7 * smoothstep(0.85, 0.50, s.ao)))
    col = mix(col, (q_(0.455, 0.434, 0.400) * (1 - ay[:, None]) + q_(0.350, 0.332, 0.304) * ay[:, None]) * (1 + 0.14 * c + 0.10 * b + 0.25 * ay * fine)[:, None], pale * 0.86)
    col = mix(col, q_(0.315, 0.165, 0.095) * (1 + 0.25 * c)[:, None], ay * 0.62 * np.exp(-(s.ed / 1.9) ** 2) * smoothstep(-0.30, 0.25, b + 0.6 * c + 0.3 * fine))
    low = np.clip(smoothstep(50, 108, s.x) * smoothstep(54, 36, s.z) + smoothstep(120, 190, near), 0, 1); left = low * smoothstep(0.30, 0.10, h) * smoothstep(-0.35, 0.0, a + 0.6 * m + 0.45 * b + 0.25 * c) * (o['paint'] > 0.02)
    col = mix(col, o['color'] * c_(0.56, 0.50, 0.44) * (1 + 0.15 * b)[:, None], left * 0.88)
    e = np.exp(-(s.ed / 0.75) ** 2) * smoothstep(-0.25, 0.15, s.N[:, 2]) * smoothstep(0.45, 0.8, s.ao) * smoothstep(-0.25, 0.15, m + 0.5 * c); col = mix(col, q_(0.420, 0.235, 0.130) * (1 + 0.2 * c)[:, None], e * (0.72 if 'hole' not in o else 0.38))
    run = smoothstep(0.10, 0.45, s.run) * (1 - up) * smoothstep(0.05, 0.4, h); col = mix(col, q_(0.330, 0.180, 0.105), run * 0.38)
    col = mix(col, q_(0.022, 0.020, 0.019), (s.p('burn') > 1.5) * 1.0)          # an opening drawn flat
    fr = np.exp(-((h - 0.10) / 0.13) ** 2) * (0.35 + 0.45 * (1 - up)); so = np.clip(smoothstep(0.62, 0.22, s.ao) * 0.80 + fr * smoothstep(-0.35, 0.15, m + 0.5 * b), 0, 0.92) * (1 - 0.75 * pale) * (1 - 0.6 * left); col = mix(col, M.SOOT * 1.15, so)
    hit = np.zeros(s.n, np.float32)
    for p, r in W_HITS:          # scorched and bared round each hit, no ring
        q = np.linalg.norm(s.P - np.asarray(p, np.float32), axis=1) / r
        if q.min() < 5: ang = np.arctan2(s.z - p[2], s.x - p[0] + 0.7 * (s.y - p[1])); k = smoothstep(2.6, 0.9, q + 0.5 * M.fbm(np.cos(ang) * 4, np.sin(ang) * 4, 0 * q, 3, seed=480)); hit = np.maximum(hit, k); st_ = M.fbm(np.cos(ang) * 5, np.sin(ang) * 5, 0 * q, 3, seed=482); col = mix(col, q_(0.270, 0.200, 0.155), 0.6 * smoothstep(0.16, 0.34, st_) * smoothstep(4.2, 1.2, q) * smoothstep(0.8, 1.0, q))          # splinters bared the steel in rays
    col = mix(col, q_(0.075, 0.064, 0.058), hit * 0.55); fl = smoothstep(0.28, 0.36, c + 0.4 * b) * ox * (1 - so); o['color'] = col * (1 - 0.22 * fl)[:, None]
    o['height'] = 0.6 * o['height'] + 0.10 * b + 0.06 * c - 0.05 * fl; o['rough'] = 0.88 + 0.05 * b; o['metal'] = np.clip(0.10 * ox * (1 - so) * (1 - left) * (1 - pale), 0, 1); o['paint'] = left; o['burnt'] = 1
    if gg:          # a hit from before the fire: its outer slope is the plate itself, a rusted lip, the hollow black
        w = smoothstep(0.80, 0.60, gq + 0.12 * b + 0.06 * c); lp = np.exp(-((gq + 0.10 * b - 0.60) / 0.07) ** 2); o['color'] = mix(o['color'], gg['color'] * c_(0.55, 0.48, 0.42), w); ang = np.arctan2(v[:, 1], v[:, 0]); ry = M.fbm(np.cos(ang) * 1.6, np.sin(ang) * 1.6, 0 * gq, 3, seed=481 + int(s.x.mean()) % 7); o['color'] = mix(o['color'], q_(0.300, 0.200, 0.140) * (1 + 0.3 * c)[:, None], 0.75 * lp * smoothstep(-0.02, 0.28, ry + 0.25 * b)); o['height'] = o['height'] + gg['height'] * smoothstep(0.98, 0.75, gq)
    if 'hole' not in o and (s.z > 60).any():          # the white lead of the number on the right brow outlived the green round it: a pale ghost, half eaten by the fire
        if 'g' not in _GHOST: g = M.number('537', **number_box(-60, 27, 13, 18.5)); f = lambda d: W_TUR[1] @ np.asarray(d, float); _GHOST['g'] = (f(g['o'] - np.array(K.RING)) + W_TUR[0], f(g['u']), f(g['v']), g['img'])
        o_, u_, v_, im = _GHOST['g']; d = s.P - o_; n_ = np.cross(u_, v_); n_ /= np.linalg.norm(n_); x_, y_ = d @ u_ / (u_ @ u_), d @ v_ / (v_ @ v_); k = np.flatnonzero((np.abs(d @ n_) < 4) & (s.N @ n_ > 0.4) & (x_ > 0) & (x_ < 1) & (y_ > 0) & (y_ < 1))
        if len(k): t = ndimage.map_coordinates(im.astype(np.float32), [(1 - y_[k]) * im.shape[0] - 0.5, x_[k] * im.shape[1] - 0.5], order=1) * smoothstep(-0.42, 0.10, 0.9 * b[k] + 0.5 * c[k] + 0.7 * m[k] + 0.55 * (y_[k] - 0.42)); o['color'][k] = mix(o['color'][k], c_(0.400, 0.370, 0.330), t * 0.50)
    if 'hole' in o:          # what is left of the tyre: a breath of ash, thickest near the rim and nowhere sharp, over it the rim itself, scaled steel worn round
        q = o['rim'] + 1.1 * s.f(0.07, 2, 640) + 0.5 * s.mid; ds = smoothstep(7.5, 2.4, q) * np.clip(0.44 + 0.34 * s.f(0.05, 3, 641) + 0.10 * s.hi + 0.06 * s.fine, 0.10, 0.66)
        o['color'] = mix(o['color'], c_(0.430, 0.418, 0.400), ds); e = smoothstep(3.0, 2.3, o['rim'] + 0.15 * s.hi); o['color'] = mix(o['color'], q_(0.215, 0.185, 0.165) * (1 + 0.25 * b + 0.12 * c)[:, None], 0.75 * e); o['rough'] = o['rough'] - 0.14 * e; o['metal'] = np.maximum(o['metal'], 0.25 * e)
        o['color'] = mix(o['color'], c_(0.014, 0.013, 0.012), o['hole']); o['metal'] *= 1 - o['hole']
    return o


def weather_e(o, s, lo_z=0.0):
    """the shared weather with its soft borders broken up by grains of dirt as fine as the texels allow"""
    a, b = s.mid, s.hi; n = s.f(1.7, 3, 620); s.mid, s.hi = a + 0.55 * n, b + 0.75 * n
    try: return M.weather(o, s, lo_z)
    finally: s.mid, s.hi = a, b


M.HOOKS[('damaged', 'e')] = damaged_e; M.HOOKS[('burnt', 'e')] = burnt_e; M.HOOKS[('weather', 'e')] = weather_e


_GRAIN = {}


def DETAIL(m):
    """tiling grain about three times as fine as the sheets' own texels (build.py puts it into the vmat): brushed paint, dust in its pores, pinholes and small nicks; mod2x, 0.5 = no change"""
    if not _GRAIN:
        n = 512; g = np.random.RandomState(37); fx, fy = np.meshgrid(np.fft.fftfreq(n) * n, np.fft.fftfreq(n) * n)
        def band(a, b, st=1.0): f = np.hypot(fx * st, fy / st); q = np.fft.ifft2(np.fft.fft2(g.randn(n, n)) * np.exp(-(f / b) ** 2) * (1 - np.exp(-(f / a) ** 2))).real; return q / q.std()
        q = 0.016 * band(14, 60) + 0.016 * band(50, 160) + 0.014 * band(30, 120, 1.7); q -= 0.11 * (band(24, 80) > 2.7); q += 0.09 * (band(24, 90) > 2.8); _GRAIN['d'] = M.B_(np.clip(0.5 + q - q.mean(), 0, 1))
    return dict(detail=_GRAIN['d'], dmask=M.B_(smoothstep(0.22, 0.34, m['rough'].astype(np.float32) / 255)), dscale=11.0, dname='cf_tank_e_grain')


def burnt_belt(m):
    """the belt after the fire: scale, rust, ash"""
    c = m['color'].astype(np.float32) / 255; h, w = c.shape[:2]; y, x = np.mgrid[0:h, 0:w].astype(np.float32); t = 2 * np.pi * y / h; q = M.fbm(x * 0.03, np.cos(t) * 1.2, np.sin(t) * 1.2, 4, seed=613)[..., None]; g = c.mean(2, keepdims=True)
    c = g * np.where(q > 0, 1.15, 0.9) * c_(1.06, 0.88, 0.76) + smoothstep(0.1, 0.5, q) * 0.07; o = dict(m); o['color'] = M.B_(c); o['metal'] = (m['metal'] * 0.25).astype(np.uint8); o['rough'] = np.maximum(m['rough'], 215).astype(np.uint8); return o


# ---------------------------------------------------------------- data
def number_box(a, w, h, z):
    """where a number of size w x h sits on the brow armour round angle a: lower left corner, along, up (assembled frame)"""
    c = brow_at(a, z) + K.RING; t = np.radians(a); u = np.array([-np.sin(t) * 66.5, np.cos(t) * 59.0, 0]); u /= np.linalg.norm(u); v = brow_at(a, z + 5) - brow_at(a, z - 5); v /= np.linalg.norm(v)
    return dict(o=c - u * w / 2 - v * h / 2, u=u * w, v=v * h)


DROPS = {'hull': (0, 6.0, 9.0, 41.0, 1.6), 'turret': (0, 6.0, 9.0, 50.0, 2.4)}          # coarser from LOD1 on than the kit's DROP
PARTS = dict(hull=hull, turret=turret, barrel=barrel, roof_mg=roof_mg)
DAMAGED = dict(hull=lambda k: hull(k, 1), turret=lambda k: turret(k, 1))          # body group "damage"
ALONE = {'gear': ('wheels', 'idler')}                          # bake.occlusion of the wheels: only themselves
BUDGET = dict(hull=(12215, 3595, 1150, 350), turret=(8120, 2920, 1000, 400), barrel=(2690, 715, 400, 105), roof_mg=(2314, 245, 125, 45), track=(4330, 2390, 780, 300))          # the split of this tank; hull LOD1 is the damaged one, whose turret is lighter: clean and damaged tank both stay inside TOTAL_MAX


def brow_hit(a, z, r):
    """a crater on the brow armour at angle a and height z: point, normal, radius"""
    c = brow_at(a, z); s_ = np.sign(a); u = brow_at(a + 1, z) - brow_at(a - 1, z); v = brow_at(a, z + 2) - brow_at(a, z - 2); n = np.cross(u, v); n /= np.linalg.norm(n); return c, n if n @ c > 0 else -n, r


HOLES = dict(hull=[((124, 15, gz(124)), GN, 4.6), ((131, -24, gz(131)), GN, 3.4)], turret=[brow_hit(32, 17.5, 4.8), brow_hit(-30, 21, 3.6), brow_hit(-84.5, 15, 3.8)])
STENCILS = {'a': [], 'b': [dict(text='537', t=4, winter=(0.27, 0.030, 0.026), **number_box(a, 27, 13, 18.5)) for a in (60, -60)]}          # invented number, assembled frame
HITS = [(tuple(c), r * 1.15) for c, n, r in HOLES['hull']] + [(tuple(np.add(c, K.RING)), r * 1.15) for c, n, r in HOLES['turret']] + [((84, 70, 54), 4.0), ((-88, 70, 53), 3.6), ((6, -69, 53), 4.4)]


def turret_hull():
    """convex shell of the turret: the brow in front, the dome behind"""
    out = []
    for z, f in ((3.6, 0.965), (9.8, 1.03), (27.5, 0.90), (ROOF, 0)):
        for a in np.linspace(0, 360, 14, endpoint=False):
            b = (a + 180) % 360 - 180; t = np.radians(b); d = dome(z)
            if f and abs(b) < 93: out.append((66.5 * f * np.cos(t) - 3, 59.0 * f * np.sin(t), z))
            else: out.append((d[0] * np.cos(t) - 3, d[1] * np.sin(t), z))
    return out


def moved_hull(h, t, Q): return [tuple(np.asarray(Q) @ np.asarray(p, float) + np.asarray(t, float)) for p in h]
def cbox(x0, x1, y0, y1, z0, z1): return [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]


HULLS = dict(hull=[[(x, y, z) for y in (-42.6, 42.6) for x, z in ((142, 40), (107, 61), (-60, 58), (-123, 57), (-127, 50), (-116, 20), (110, 20))], cbox(-136, 118, -71.5, 71.5, 45, 57)]
             + [[(x, s * y, z) for y in (43, 72) for x, z in ((118, 44), (118, 48.6), (131, 47.6), (140, 44.8), (147, 39), (147, 34))] for s in S] + [cbox(-149, -127, -42, 42, 30, 59)],
             track_l=[[(x, y, z) for y in (45, 70.5) for x, z in ((137, 28), (134, 40), (-128, 40), (-132, 28), (-84, 0.5), (96, 0.5), (110, 44), (-110, 44))]],
             turret=[turret_hull(), cbox(-62, -45, -36, 36, 9, 22.5)], barrel=[cbox(0, 232, -5, 5, -5, 5), cbox(1, 31, -8.4, 8.4, -8, 20.8)],
             roof_mg=[[(x, y, z) for x in (-17, 63) for y in (-3, 3) for z in (-1, 7)]])
HULLS['track_r'] = [[(x, -y, z) for x, y, z in h] for h in HULLS['track_l']]
_t = (lambda h: moved_hull(h, *W_TUR)); _g = (lambda h: _t(moved_hull(h, K.TRUNNION, W_GUN)))
W_HITS = [(tuple(on_hull(*c)), r) for c, n, r in HOLES['hull']] + [(tuple(W_TUR[1] @ np.asarray(c) + W_TUR[0]), r) for c, n, r in HOLES['turret']]          # where the hits are on the burnt tank
def _under():
    """from inside the turret's own collision (which begins at the lip of the brow) down to the deck: no bullet goes through between turret and hull"""
    a = np.radians(np.arange(0, 360, 30)); top = np.column_stack([49 * np.cos(a), 49 * np.sin(a), 0 * a + 4.2]) @ W_TUR[1].T + W_TUR[0]; low = np.column_stack([48 * np.cos(a), 48 * np.sin(a), 0 * a - 1.6]) @ W_TUR[1].T + W_TUR[0]; q = (low - W_HULL[0]) @ W_HULL[1]; q[:, 1] = np.clip(q[:, 1], -42.6, 42.6); q[:, 2] = 57.5
    return [tuple(p) for p in np.vstack([top, low])] + [on_hull(*p) for p in q]


def _loose():
    """the wheel that lies beside the left track: eight sides round its two rims, tilted as it is"""
    a = np.radians(np.arange(8) * 45 + 22.5); r = (WR - 1.9) * 1.04; return [tuple(np.maximum(W_WHEEL[1] @ np.array([r * np.cos(q), y, r * np.sin(q)]) + W_WHEEL[0], [-999, -999, 0.0])) for y in (-9.1, 9.1) for q in a]


HULLS['wreck'] = [moved_hull(h, *W_HULL) for h in HULLS['hull'][:2] + HULLS['hull'][-1:]] + [cbox(-124, 126, s * 45, s * 70, 0.5, 38) for s in S] + [_t(h) for h in HULLS['turret']] + [_g(h) for h in HULLS['barrel']] + [_under(), _loose()]          # the burnt hull, turret and gun where they lie now
# all in the hull's frame. mg_seat: 5 u behind the middle of the hatch (x -9) on purpose: from there the roof gun stays clear of the gunner inside LIMITS['mg_yaw']; moved to the middle it would touch him
POINTS = dict(mg_seat=(-14.0, -18.0, 63.0), mg_hatch=(K.RING[0] + HATCH[0], K.RING[1] + HATCH[1], 102.0), driver_hatch=(87, 22, 58), exhaust=[(-88, 74, 52)], lamps=[(126, -23.5, 60)], coax=(5 + 48 + 14, 12, 80),
    engine=(-95, 0, 58), exits=[(20, 92, 0), (20, -92, 0), (-170, 0, 0)], fire=[(-98, 18, 60)], wreck_fire=[tuple(on_hull(-98, 8, 60)), tuple(W_TUR[1] @ np.array([*HATCH, ROOF + 3.0]) + W_TUR[0])])
