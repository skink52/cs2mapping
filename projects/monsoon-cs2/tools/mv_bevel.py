"""mg_monsoon overhaul 7 (texture / mesh pass): bevelled stone blocks, so ruins, cover, copings and pillars stop reading as Source 1
boxes (skink52: "a risk of it feeling like a source1 or goldsrc map if edges are sharp"; the audit: 102,486 hard convex stone edges,
none bevelled).

Valve's own kit (hr_aztec / de_ancient) gets its soft edges from MODELLED chamfers plus normal maps (their blend shaders' bevel
parameters are all 0), 2-6 u on blocks, uneven per stone. bbox() builds that directly instead of plane-clipping a box (meshedit.bevel):

  bbox(F, t0, t1, s0, s1, z0, z1, mat, r=4, rt=4, seg=1, cseg=1, free=..., taper=, tilt=, rng=)
      a closed block in a mv_khmer.Frame (t along u, s along n, z up). The four vertical arrises are rounded / chamfered with radius
      r (per corner when r is a 4-tuple; corner k = (t0,s0), (t1,s0), (t1,s1), (t0,s1)), the top arrises rolled over rt in `seg`
      steps (a quarter-round profile; seg 1 = one 45 deg chamfer). The BOTTOM edges are never bevelled (buried; check_world 16:
      a bevel face there would inherit nodraw or show the underside). free: which sides are exposed (t0, t1, s0, s1): a side
      butting another box keeps its square top edge (no notch, no coplanar sliver: check_world 15) and the corners on it stay sharp.
      taper (dt, ds): the old fbox `top=` frustum inset, reached at z1 - rt. tilt (gt, gs): z slope of everything above the
      footing ring (a settled block), only without taper so every face stays planar.
      rng: weathered stone: each corner radius, the top roll and each side's share of it drawn +-35 %.
      Every face is planar (rings are rounded rectangles whose matching edges are parallel), convex, and the shape is a closed
      manifold with outward winding (P.check clean; tested by selftest()).
  wbox(lo, hi, mat, **kw)        the same, world axes (mv_temple's box()).
  smooth_kw(W)                   {'smoothing': ...} or {'smooth': SMOOTH} for World.shape: the stored normals only roll over the bevel
                                 when World.shape passes smooth= to vmesh.polymesh_open (hook, see below); until then {}.
  moss(base, amp, seed, top=, zb=)   a vertex-paint function (moss 0..1) with low-frequency fBm, ground moss and top-ledge moss:
                                 the blend materials then show moss on stone, not a green box.

Triangles: a box is 12; bbox(seg 1, cseg 1) 44, (seg 2, cseg 1) 60.
MV_BEVEL=0: bbox returns the plain box / frustum it replaces (fbox's own vertex order), so the map is as before.
Hook needed in mv_places.World.shape (not owned here): a `smooth=None` argument passed on as vmesh.polymesh_open(..., smooth=smooth).
AI-generated (Claude) for skink52, 21 Dec 2026. Unit tested offline (python mv_bevel.py); not compiled, not seen in game.
"""
import math, os, sys, inspect
import numpy as np

_CREATE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'create'))
if _CREATE not in sys.path: sys.path.append(_CREATE)
import primitives as P

ON = os.environ.get('MV_BEVEL', '1') != '0'
SMOOTH = 50.0          # deg: chamfer faces (45 deg, or 22.5 / 45 with seg 2) smooth into their faces; 90 deg box edges stay crisp
NODRAW = 'materials/tools/toolsnodraw.vmat'
STATS = dict(blocks=0, plain=0)


class _AxisFrame:
    """world axes as a Frame (t = x, s = y)"""
    a = np.zeros(2); u = np.array([1.0, 0.0]); n = np.array([0.0, 1.0])
    def w(self, t, s): return np.array([t, s], float)


def _ring(t0, t1, s0, s1, ins, rad, cseg):
    """a rounded rectangle (t, s) points, CCW in (t, s): ins = insets of sides (t0, t1, s0, s1), rad = per corner radius (0 = sharp)"""
    a0, a1, b0, b1 = t0 + ins[0], t1 - ins[1], s0 + ins[2], s1 - ins[3]
    corners = ((a0, b0, -1, -1), (a1, b0, 1, -1), (a1, b1, 1, 1), (a0, b1, -1, 1))
    pts = []
    for k, (ct, cs, dt, ds) in enumerate(corners):
        c = rad[k]
        if c <= 0.0: pts.append((ct, cs)); continue
        ox, oy = ct - dt * c, cs - ds * c
        st = 180.0 + 90.0 * k
        for j in range(cseg + 1):
            an = math.radians(st + 90.0 * j / cseg)
            pts.append((ox + c * math.cos(an), oy + c * math.sin(an)))
    return pts


def bbox(F, t0, t1, s0, s1, z0, z1, mat, r=4.0, rt=4.0, seg=1, cseg=1, free=(True, True, True, True), taper=None, tilt=None,
         rng=None, bottom=None, min_r=0.75):
    """see the module docstring -> (verts, faces, mats) like P.box / mv_khmer.fbox (all faces `mat` except the bottom)"""
    if t1 < t0: t0, t1 = t1, t0
    if s1 < s0: s0, s1 = s1, s0
    dz = z1 - z0; lt, ls = t1 - t0, s1 - s0
    it, is_ = taper or (0.0, 0.0)
    if not ON or min(lt, ls) < 6.0 or dz < 6.0:
        STATS['plain'] += 1
        return _plain(F, t0, t1, s0, s1, z0, z1, mat, it, is_, bottom)
    free = tuple(bool(x) for x in free)
    rr = list(r) if isinstance(r, (tuple, list)) else [float(r)] * 4
    kt = [1.0] * 4
    if rng is not None:
        rr = [x * float(rng.uniform(0.65, 1.35)) for x in rr]
        rt = rt * float(rng.uniform(0.7, 1.3))
        kt = [float(rng.uniform(0.65, 1.0)) for _ in range(4)]
    # clamp to the block: the roll takes at most 40 % of the height and a third of the narrower plan side (after the taper)
    room = min(lt - 2 * it, ls - 2 * is_)
    rt = max(0.0, min(rt, 0.4 * dz, room / 3.0))
    side_ins = [kt[i] * rt if free[i] else 0.0 for i in range(4)]
    cfree = (free[0] and free[2], free[1] and free[2], free[1] and free[3], free[0] and free[3])
    rmax = max(0.0, room / 2.0 - rt - 0.5)
    rad = [min(rr[k], rmax) if cfree[k] else 0.0 for k in range(4)]
    rad = [x if x >= min_r else 0.0 for x in rad]
    if rt < 0.75: seg = 0
    if tilt is not None and (it or is_): tilt = None
    gt, gs = tilt or (0.0, 0.0)
    tc, sc = (t0 + t1) / 2.0, (s0 + s1) / 2.0
    # rings bottom -> top: (z, insets per side)
    rings = [(z0, (0.0, 0.0, 0.0, 0.0), False)]
    zr = z1 - rt if seg else z1
    rings.append((zr, (it, it, is_, is_), True))
    for j in range(1, seg + 1):
        th = math.radians(90.0 * j / seg)
        rings.append((zr + rt * math.sin(th), tuple(b + si * (1.0 - math.cos(th)) for b, si in zip((it, it, is_, is_), side_ins)), True))
    V = []; loops = []
    for (z, ins, tl) in rings:
        pts = _ring(t0, t1, s0, s1, ins, rad, cseg)
        base = len(V)
        for (t, s) in pts:
            zz = z + ((t - tc) * gt + (s - sc) * gs if tl else 0.0)
            V.append(tuple(F.w(t, s).tolist()) + (float(zz),))
        loops.append(list(range(base, base + len(pts))))
    n = len(loops[0])
    faces = [loops[0][::-1], loops[-1][:]]
    mats = [bottom or mat, mat]
    for a, b in zip(loops[:-1], loops[1:]):
        for k in range(n):
            faces.append([a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]]); mats.append(mat)
    # drop faces that came out zero-area (a sharp corner between two equal rings cannot, but a zero-inset ring pair can)
    keep_f, keep_m = [], []
    for f, m in zip(faces, mats):
        q = np.array([V[i] for i in f])
        if np.linalg.norm(np.cross(q[1] - q[0], q[2] - q[0])) + np.linalg.norm(np.cross(q[2] - q[0], q[-1] - q[0])) > 1e-6:
            keep_f.append(f); keep_m.append(m)
    if MERGE_SIDES: keep_f, keep_m = _merge_coplanar(V, keep_f, keep_m)
    STATS['blocks'] += 1
    return P._finish(V, keep_f, keep_m)


# overhaul 7 round 3 (check_world 15b crack court_w [-1400, 1256, 303] and the 15 overlap in mesh 1714): on a side that is not free
# (side inset 0, its corners sharp) the faces between successive rings all lie in one plane: the block's end came out as a stack of 2-3
# coplanar quads instead of the one end face the old fbox had. mv_places.World.unfight then saw the stack's lower quad covered whole by
# the footing's / the next bay's end face (cov > 0.97) and moved it 0.75 u BACK while the rest stayed, so the plinth course ends drew
# 1.5-u slits between bays and the wall's core / pier faces behind them showed through (and z-fought). Those coplanar side faces are now
# merged into one convex face (the end profile), as before the bevel pass. MV_BEVEL_MERGE=0: the old stacks
MERGE_SIDES = os.environ.get('MV_BEVEL_MERGE', '1') != '0'
STATS['merged'] = 0


def _merge_coplanar(V, faces, mats, tol=1e-4):
    """merge edge-adjacent faces of one material lying in one plane into one face (their outer boundary loop); only groups whose
    boundary is a single loop are merged, the rest are left as they are. -> (faces, mats)"""
    Va = np.asarray(V, float)
    def plane(f):
        q = Va[f]; r_ = np.roll(q, -1, 0)
        nn = np.array([np.sum((q[:, 1] - r_[:, 1]) * (q[:, 2] + r_[:, 2])), np.sum((q[:, 2] - r_[:, 2]) * (q[:, 0] + r_[:, 0])),
                       np.sum((q[:, 0] - r_[:, 0]) * (q[:, 1] + r_[:, 1]))])
        ln = float(np.linalg.norm(nn))
        return (nn / ln, float((nn / ln) @ q[0])) if ln > 1e-9 else (None, 0.0)
    pl = [plane(f) for f in faces]
    edge_face = {}
    for k, f in enumerate(faces):
        for j in range(len(f)): edge_face[(f[j], f[(j + 1) % len(f)])] = k
    parent = list(range(len(faces)))
    def find(a):
        while parent[a] != a: parent[a] = parent[parent[a]]; a = parent[a]
        return a
    for (a, b), k in edge_face.items():
        o = edge_face.get((b, a))
        if o is None or o == k or mats[o] != mats[k] or pl[k][0] is None or pl[o][0] is None: continue
        if float(pl[k][0] @ pl[o][0]) > 1.0 - tol and abs(pl[k][1] - pl[o][1]) < 1e-3: parent[find(k)] = find(o)
    groups = {}
    for k in range(len(faces)): groups.setdefault(find(k), []).append(k)
    out_f, out_m, done = [], [], set()
    for k in range(len(faces)):
        g = groups[find(k)]
        if len(g) == 1: out_f.append(faces[k]); out_m.append(mats[k]); continue
        if find(k) in done: continue
        done.add(find(k))
        es = [(f_[j], f_[(j + 1) % len(f_)]) for q in g for f_ in (faces[q],) for j in range(len(f_))]
        es_set = set(es)
        bnd = [e for e in es if (e[1], e[0]) not in es_set]
        nxt = {}
        ok = True
        for a, b in bnd:
            if a in nxt: ok = False; break
            nxt[a] = b
        loop = []
        if ok and bnd:
            st = bnd[0][0]; c = st
            for _ in range(len(bnd) + 1):
                loop.append(c); c = nxt.get(c)
                if c is None or c == st: break
            ok = c == st and len(loop) == len(bnd)
        if ok:
            # convex only (the end profile of a block always is): a concave union is left as its faces
            n0 = pl[g[0]][0]; P_ = Va[loop]
            cr = [float(np.cross(P_[j] - P_[j - 1], P_[(j + 1) % len(P_)] - P_[j]) @ n0) for j in range(len(P_))]
            ok = min(cr) > -1e-6
        if ok:
            out_f.append(loop); out_m.append(mats[k]); STATS['merged'] += len(g) - 1
        else:
            for q in g: out_f.append(faces[q]); out_m.append(mats[q])
    return out_f, out_m


def _plain(F, t0, t1, s0, s1, z0, z1, mat, it, is_, bottom):
    loc = [(t0, s0, z0), (t1, s0, z0), (t1, s1, z0), (t0, s1, z0),
           (t0 + it, s0 + is_, z1), (t1 - it, s0 + is_, z1), (t1 - it, s1 - is_, z1), (t0 + it, s1 - is_, z1)]
    v = [tuple(F.w(t, s).tolist()) + (float(z),) for (t, s, z) in loc]
    f = [[3, 2, 1, 0], [4, 5, 6, 7], [0, 1, 5, 4], [2, 3, 7, 6], [1, 2, 6, 5], [3, 0, 4, 7]]
    return P._finish(v, f, [mat] * 6)


def wbox(lo, hi, mat, **kw):
    """bbox in world axes: lo, hi = (x, y, z) corners"""
    return bbox(_AxisFrame(), lo[0], hi[0], lo[1], hi[1], lo[2], hi[2], mat, **kw)


def has_smooth(W):
    """the name of World.shape's normal-smoothing keyword ('smoothing' in mv_places since the overhaul 7 world pass; 'smooth' was the
    hook first proposed), or None"""
    try: ps = inspect.signature(W.shape).parameters
    except (TypeError, ValueError): return None
    for k in ('smoothing', 'smooth'):
        if k in ps: return k
    return None


def smooth_kw(W):
    """keyword for World.shape so the bevels shade round (review fix: mv_places names it smoothing=, so the first version, which looked
    for smooth=, always returned {} and every bevel shaded flat)"""
    k = has_smooth(W) if ON and os.environ.get('MV_BEVEL_SMOOTH', '1') != '0' else None
    return {k: SMOOTH} if k else {}


# ---------------------------------------------------------------- a box whose outer face is diced (so vertex paint can vary on it)
DICE = ON and os.environ.get('MV_DICE', '1') != '0'


# round 3 (check_world 15: temple D's stone_04 wall 2765 + the blocks 2745 / 2753 / 2757 against it, 1,912 + 1,303 + 560 u2 at y 1936):
# a diced face is a grid of quads sharing corners, so World.unfight (which moves ONE face 0.75 u when every face round it stays flat)
# could never nudge it off a block laid flush on it, as it did the plain face in overhaul 6. DICE_LATE: diced_box returns the plain box
# and files a request; mv_moss.prepare (called by World.shape AFTER unfight) runs apply_dice, which dices that face where unfight left
# it. MV_DICE_LATE=0: diced in place as before
DICE_LATE = os.environ.get('MV_DICE_LATE', '1') != '0'
_DICE_REQ = []
STATS['diced_late'] = 0


def apply_dice(v, f, m):
    """dice the faces diced_box asked for (DICE_LATE) in this mesh: a quad facing the request's axis direction, within 2.5 u of its
    plane and 2.5 u of its extent (World.unfight moves a face up to 3 x 0.75 u), becomes an na x nb grid (bilinear over its own corners: it stays planar), and its four neighbours
    take the grid's edge points as extra collinear corners (closed, manifold). A face whose neighbours do not share its edges whole is
    left as it is. -> (v, f, m)"""
    if not _DICE_REQ: return v, f, m
    V = [tuple(map(float, p)) for p in v]; f = [list(fc) for fc in f]; m = list(m)
    Va = np.asarray(V, float)
    lo_m, hi_m = Va.min(0) - 3.0, Va.max(0) + 3.0
    reqs = [r for r in _DICE_REQ if all(lo_m[c] <= r['lo'][c] and r['hi'][c] <= hi_m[c] for c in range(3))]
    if not reqs: return v, f, m
    edge_face = {}
    for i, fc in enumerate(f):
        for j in range(len(fc)): edge_face[(fc[j], fc[(j + 1) % len(fc)])] = i
    done = False
    for r in reqs:
        k, A, B = r['k'], r['A'], r['B']
        hit = None
        for i, fc in enumerate(f):
            if len(fc) != 4: continue
            Q = Va[fc] if len(Va) == len(V) else np.asarray([V[j] for j in fc], float)
            nn = np.cross(Q[1] - Q[0], Q[2] - Q[0]); ln = float(np.linalg.norm(nn))
            if ln < 1e-9 or nn[k] * r['sg'] / ln < 0.999: continue
            if np.abs(Q[:, k] - r['fk']).max() > 2.5: continue           # unfight moves a face up to 3 x 0.75 u
            if abs(Q[:, A].min() - r['lo'][A]) > 2.5 or abs(Q[:, A].max() - r['hi'][A]) > 2.5: continue
            if abs(Q[:, B].min() - r['lo'][B]) > 2.5 or abs(Q[:, B].max() - r['hi'][B]) > 2.5: continue
            hit = i; break
        if hit is None: continue
        fc = f[hit]; Q = np.asarray([V[j] for j in fc], float)
        nbr = [edge_face.get((fc[(j + 1) % 4], fc[j])) for j in range(4)]
        if any(x is None for x in nbr) or len(set(nbr)) < 4: continue
        # divisions along p0 -> p1 and p0 -> p3
        e1 = Q[1] - Q[0]; n1 = r['na'] if abs(e1[A]) >= abs(e1[B]) else r['nb']
        e3 = Q[3] - Q[0]; n2 = r['na'] if abs(e3[A]) > abs(e3[B]) else r['nb']
        if n1 * n2 <= 1: _DICE_REQ.remove(r); continue
        G = {}
        corner = {(0, 0): fc[0], (n1, 0): fc[1], (n1, n2): fc[2], (0, n2): fc[3]}
        for a_ in range(n1 + 1):
            for b_ in range(n2 + 1):
                if (a_, b_) in corner: G[(a_, b_)] = corner[(a_, b_)]; continue
                s_, t_ = a_ / n1, b_ / n2
                p = (1 - s_) * (1 - t_) * Q[0] + s_ * (1 - t_) * Q[1] + s_ * t_ * Q[2] + (1 - s_) * t_ * Q[3]
                G[(a_, b_)] = len(V); V.append(tuple(float(x) for x in p))
        sides = [[G[(a_, 0)] for a_ in range(n1 + 1)], [G[(n1, b_)] for b_ in range(n2 + 1)],
                 [G[(a_, n2)] for a_ in range(n1, -1, -1)], [G[(0, b_)] for b_ in range(n2, -1, -1)]]
        for j in range(4):                      # neighbour j has the edge fc[j+1] -> fc[j]: insert the side's inner points reversed
            g = f[nbr[j]]; pts = sides[j][1:-1][::-1]
            if not pts: continue
            at = next(q for q in range(len(g)) if g[q] == fc[(j + 1) % 4] and g[(q + 1) % len(g)] == fc[j])
            f[nbr[j]] = g[:at + 1] + pts + g[at + 1:]
        mat = m[hit]; cells = [[G[(a_, b_)], G[(a_ + 1, b_)], G[(a_ + 1, b_ + 1)], G[(a_, b_ + 1)]] for a_ in range(n1) for b_ in range(n2)]
        f[hit] = cells[0]; f += cells[1:]; m += [mat] * (len(cells) - 1)
        edge_face = {}
        for i, fc2 in enumerate(f):
            for j in range(len(fc2)): edge_face[(fc2[j], fc2[(j + 1) % len(fc2)])] = i
        Va = np.asarray(V, float)
        _DICE_REQ.remove(r); STATS['diced_late'] += 1; done = True
    return (V, f, m) if done else (v, [list(x) for x in f], m)


def diced_box(lo, hi, mat, nrm, cell=96.0, min_len=300.0):
    """an axis-aligned closed box (like P.box) whose face toward nrm (an axis direction in plan, e.g. (0, -1)) is a grid of quads about
    `cell` u (the audit: 56-75 % of the visible blend area sat on faces over 256 u, where 4 corners of paint cannot vary). Only that
    face is diced; its four neighbours carry the grid's edge points as extra (collinear) corners, so the mesh stays closed and manifold
    and those faces keep their own square neighbours (mv_places.World.unfight still nudges them). None when the face is shorter than
    min_len both ways or nrm is not along x / y (the caller then builds the plain box)."""
    if not DICE or nrm is None: return None
    nx, ny = float(nrm[0]), float(nrm[1])
    if abs(nx) > 0.9: k, sg = 0, (1 if nx > 0 else -1)
    elif abs(ny) > 0.9: k, sg = 1, (1 if ny > 0 else -1)
    else: return None
    A, B = [i for i in range(3) if i != k]
    la, lb = hi[A] - lo[A], hi[B] - lo[B]
    if max(la, lb) < min_len: return None
    na, nb = max(1, int(round(la / cell))), max(1, int(round(lb / cell)))
    if DICE_LATE:
        # round 3: the plain box now; the face is diced after World.unfight (apply_dice, from mv_moss.prepare), see DICE_LATE
        _DICE_REQ.append(dict(k=k, sg=sg, fk=float(hi[k] if sg > 0 else lo[k]), A=A, B=B, lo=[float(x) for x in lo], hi=[float(x) for x in hi], na=na, nb=nb))
        del _DICE_REQ[:-4096]
        return P.box(lo, hi, mat=mat)
    fk = hi[k] if sg > 0 else lo[k]; bk = lo[k] if sg > 0 else hi[k]
    V = []; idx = {}
    def pt(i, j, front=True):
        key = (i, j, front)
        if key not in idx:
            q = [0.0, 0.0, 0.0]; q[k] = fk if front else bk
            q[A] = lo[A] + la * i / na; q[B] = lo[B] + lb * j / nb
            idx[key] = len(V); V.append(tuple(q))
        return idx[key]
    faces, want = [], []
    out_n = [0.0, 0.0, 0.0]; out_n[k] = float(sg)
    for i in range(na):
        for j in range(nb):
            faces.append([pt(i, j), pt(i + 1, j), pt(i + 1, j + 1), pt(i, j + 1)]); want.append(tuple(out_n))
    bn = [0.0, 0.0, 0.0]; bn[k] = -float(sg)
    faces.append([pt(0, 0, False), pt(na, 0, False), pt(na, nb, False), pt(0, nb, False)]); want.append(tuple(bn))
    for (fixed, val, rng_, ax, dirn) in ((0, 0, nb, A, -1.0), (0, na, nb, A, 1.0), (1, 0, na, B, -1.0), (1, nb, na, B, 1.0)):
        if fixed == 0: chain = [pt(val, j) for j in range(rng_ + 1)] + [pt(val, nb, False), pt(val, 0, False)]
        else: chain = [pt(i, val) for i in range(rng_ + 1)] + [pt(na, val, False), pt(0, val, False)]
        w = [0.0, 0.0, 0.0]; w[ax] = dirn
        faces.append(chain); want.append(tuple(w))
    Va = np.asarray(V, float); out = []
    for f, w in zip(faces, want):
        q = Va[f]; r_ = np.roll(q, -1, 0)
        nn = np.array([np.sum((q[:, 1] - r_[:, 1]) * (q[:, 2] + r_[:, 2])), np.sum((q[:, 2] - r_[:, 2]) * (q[:, 0] + r_[:, 0])),
                       np.sum((q[:, 0] - r_[:, 0]) * (q[:, 1] + r_[:, 1]))])
        out.append(f if np.dot(nn, w) > 0 else f[::-1])
    return P._finish(V, out, [mat] * len(out))


# ---------------------------------------------------------------- moss paint
def moss(base=0.35, amp=0.3, seed=0, zb=None, rise=48.0, top=None, top_band=14.0, top_amt=0.35, freq=1.0 / 150.0):
    """vertex paint (moss share, blend layer B): base +- amp of 3-octave value noise in world space (stone shows through: never one
    flat value per wall), + ground moss rising `rise` u over zb, + top-ledge moss in the last top_band u under `top` (a z or a
    function (p) -> z). Clipped 0..1."""
    def f(p):
        x, y, z = float(p[0]), float(p[1]), float(p[2])
        v = base + amp * _fbm(x * freq, y * freq, z * freq * 1.6, seed)
        if zb is not None: v = max(v, 1.0 - (z - zb) / rise)
        if top is not None:
            tz = top(p) if callable(top) else top
            if z > tz - top_band: v += top_amt * min(1.0, (z - (tz - top_band)) / top_band)
        return max(0.0, min(1.0, v))
    return f


def _hash(ix, iy, iz, seed):
    h = (ix * 374761393 + iy * 668265263 + iz * 2147483647 + seed * 144269504) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 32767.5 - 1.0


def _vnoise(x, y, z, seed):
    ix, iy, iz = math.floor(x), math.floor(y), math.floor(z); fx, fy, fz = x - ix, y - iy, z - iz
    sx, sy, sz = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy), fz * fz * (3 - 2 * fz)
    def L(a, b, t): return a + (b - a) * t
    c = [[[_hash(ix + i, iy + j, iz + k, seed) for k in (0, 1)] for j in (0, 1)] for i in (0, 1)]
    return L(L(L(c[0][0][0], c[0][0][1], sz), L(c[0][1][0], c[0][1][1], sz), sy),
             L(L(c[1][0][0], c[1][0][1], sz), L(c[1][1][0], c[1][1][1], sz), sy), sx)


def _fbm(x, y, z, seed, oct=3):
    v, a, s = 0.0, 1.0, 0.0
    for o in range(oct):
        v += a * _vnoise(x, y, z, seed + 31 * o); s += a; a *= 0.5; x *= 2.03; y *= 2.03; z *= 2.03
    return v / s


# ---------------------------------------------------------------- tests
def _manifold(shape):
    v, f, m = shape
    probs = P.check(shape)
    E = {}
    for fi, lp in enumerate(f):
        for k in range(len(lp)): E[(lp[k], lp[(k + 1) % len(lp)])] = fi
    open_ = [e for e in E if (e[1], e[0]) not in E]
    # planarity of every face
    worst = 0.0
    V = np.asarray(v, float)
    for lp in f:
        q = V[lp]; nrm = np.cross(q[1] - q[0], q[2] - q[0])
        for i in range(2, len(lp)):
            c = np.cross(q[i - 1] - q[0], q[i] - q[0])
            if np.linalg.norm(c) > 1e-6: nrm = c; break
        nrm = nrm / max(1e-12, np.linalg.norm(nrm))
        worst = max(worst, float(np.abs((q - q[0]) @ nrm).max()))
    return probs, open_, worst


def selftest(verbose=True):
    import mv_khmer as K
    rng = np.random.RandomState(5)
    cases = []
    F = K.Frame((100.0, 50.0), (math.cos(0.4), math.sin(0.4)), (-math.sin(0.4), math.cos(0.4)))
    Fl = K.Frame((0.0, 0.0), (0.0, 1.0), (1.0, 0.0))        # left-handed frame (n = +x, u = +y): winding must still come out outward
    cases.append(('plain r4 rt4', bbox(F, 0, 80, -20, 20, 0, 40, 'm')))
    cases.append(('seg2 cseg2', bbox(F, 0, 80, -20, 20, 0, 40, 'm', seg=2, cseg=2)))
    cases.append(('left frame', bbox(Fl, 0, 80, -20, 20, 0, 40, 'm', seg=2)))
    cases.append(('taper', bbox(F, 0, 80, -20, 20, 0, 40, 'm', taper=(5.0, 3.0))))
    cases.append(('tilt', bbox(F, 0, 80, -20, 20, 0, 40, 'm', tilt=(0.03, -0.05))))
    cases.append(('free t1 s1 only', bbox(F, 0, 80, -20, 20, 0, 40, 'm', free=(False, True, False, True))))
    cases.append(('no free side', bbox(F, 0, 80, -20, 20, 0, 40, 'm', free=(False,) * 4)))
    cases.append(('thin', bbox(F, 0, 8, -4, 4, 0, 7, 'm')))
    cases.append(('tiny (plain)', bbox(F, 0, 5, -2, 2, 0, 4, 'm')))
    cases.append(('wbox', wbox((10, 20, 0), (38, 48, 152), 'm', r=5, rt=5, seg=2)))
    for i in range(300):
        lt, ls, dz = rng.uniform(6, 300), rng.uniform(6, 120), rng.uniform(6, 200)
        kw = dict(r=rng.uniform(0, 8), rt=rng.uniform(0, 8), seg=int(rng.randint(0, 3)), cseg=int(rng.randint(1, 3)),
                  free=tuple(bool(x) for x in rng.randint(0, 2, 4)), rng=np.random.RandomState(i))
        if rng.uniform() < 0.3: kw['taper'] = (rng.uniform(0, 8), rng.uniform(0, 8))
        elif rng.uniform() < 0.3: kw['tilt'] = (rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05))
        cases.append(('random %d' % i, bbox(F, 0, lt, -ls / 2, ls / 2, 0, dz, 'm', **kw)))
    for nrm in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        cases.append(('diced %s' % (nrm,), diced_box((0, 0, -64), (1064, 40, 281), 'm', nrm) if abs(nrm[1]) else diced_box((0, 0, -64), (40, 700, 281), 'm', nrm)))
    bad = 0; worst_all = 0.0; tris = {}
    for name, sh in cases:
        probs, open_, worst = _manifold(sh)
        worst_all = max(worst_all, worst)
        if probs or open_ or worst > 1e-4:
            bad += 1
            if verbose: print('FAIL %s: %s open %d planarity %.2g' % (name, probs[:2], len(open_), worst))
        if not name.startswith('random'):
            tris[name] = sum(len(f) - 2 for f in sh[1])
            # never below z0 or above the top + tilt, never outside the box in plan
    # the bevel never grows the block: every vertex inside the plain box (plus tilt)
    sh = bbox(F, 0, 80, -20, 20, 0, 40, 'm', seg=2, rng=np.random.RandomState(1))
    loc = [(np.dot(np.array(p[:2]) - F.a, F.u), np.dot(np.array(p[:2]) - F.a, F.n), p[2]) for p in sh[0]]
    inside = all(-1e-6 <= t <= 80 + 1e-6 and -20 - 1e-6 <= s <= 20 + 1e-6 and -1e-6 <= z <= 40 + 1e-6 for t, s, z in loc)
    # the bottom face is the only one with nodraw, and it is flat at z0
    sh = bbox(F, 0, 80, -20, 20, 0, 40, 'm', seg=2, rng=np.random.RandomState(1), bottom=NODRAW)
    bot = [f for f, m in zip(sh[1], sh[2]) if m == NODRAW]
    bot_ok = len(bot) == 1 and all(abs(sh[0][i][2]) < 1e-9 for i in bot[0])
    # volume close to the box
    vol = P.volume(sh) / (80 * 40 * 40)
    ok = bad == 0 and inside and bot_ok and 0.9 < vol <= 1.0
    if verbose:
        print('mv_bevel selftest: %d shapes, %d failed; worst face planarity %.2g u; inside box %s; one flat nodraw bottom %s; volume %.3f of the box'
              % (len(cases), bad, worst_all, inside, bot_ok, vol))
        print('  triangles: ' + ', '.join('%s %d' % kv for kv in tris.items()))
        print('MV_BEVEL selftest %s' % ('PASS' if ok else 'FAIL'))
    return ok


if __name__ == '__main__':
    sys.exit(0 if selftest() else 1)
