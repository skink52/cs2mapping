"""mg_monsoon overhaul 7 V2: moss where stone meets the ground (skink52 on the overhaul 6 renders: "the green blend material is good but
there are many instances where unblended stone is laid directly on top of the moss / grass blend, which is unnatural").

The audit (out/ov7/contact_audit.py on the overhaul 6 map) found ~6,800 side faces standing in the ground in bare stone: temple D's
hr_ancient_wall_stone_04_grey_wet, the ring / copings' hr_ancient_wall_stone_01_grey_wet, and 525 blend faces painted 0 at the ground.
mv_places.World.shape calls apply() on every world mesh:
  - the bare grey stone swaps to Valve's own moss blend of the same stone (layer A is the same picture; vertex paint 1 = moss, layer B):
    stone_04_grey_wet -> blend_wall_stone_04_grey-moss-wet-b, stone_01_grey_wet -> blend_wall_stone_01_grey-moss-wet-b;
  - the mesh is sliced by horizontal planes over the ground under it (every 22 u from the ground to 90 u over it, at most 9), every
    face that crosses a plane split there, the new points shared along each edge, so the mesh stays closed and the moss does not smear
    up a tall face (paint is per vertex: a 300-u face with moss at its foot would turn green half way up);
  - vertex paint = max(the mesh's own paint, ground moss): 1 at the ground, gone 40-75 u over it (fBm per place), so the stone grows
    out of the moss instead of standing on it.
MV_GROUND_MOSS=0 turns it off. AI-generated (Claude) for skink52, 21 Dec 2026. Generated and checked offline; not compiled.
Round 5 R1 (22 Dec 2026): stone_tint() (macro tint + painted occlusion in VertexPaintTintColor) and dice_stone() (coarse cuts so the
vertices can carry it), see that section. Unit tested and simulated offline (gen 7a meshes); not compiled, not seen in game.
"""
import os, math
import numpy as np
import layout as L
from noise import fbm

AN = 'materials/de_ancient/'
# overhaul 7 round 2: Valve's 3-layer topmoss blends (csgo_environment_blend; layer 2 moss = vertex paint .x as in the -b blends, layer 3
# = moss on up-facing stone times vertex paint .y). World.shape paints .y for these (topmoss_y); with .y 0 they draw as the -b blend.
# MV_TOPMOSS=0: stone_04 swaps to the plain -b blend again and no .y is painted
T4 = AN + 'hr_ancient_blend_wall_stone_04_grey-moss-topmoss-wet-b.vmat'
TROOF = AN + 'hr_ancient_blend_roofstone01-moss-topmoss-wet-b.vmat'
TSTAIR = 'materials/models/props/de_ancient/ancient_stairs/hr_ancient_blend_stair02edgegrey-moss-topmoss-wet-b.vmat'
TOPMOSS = {T4, TROOF, TSTAIR}
TOPMOSS_ON = os.environ.get('MV_TOPMOSS', '1') != '0'
SWAP = {AN + 'hr_ancient_wall_stone_04_grey_wet.vmat': T4 if TOPMOSS_ON else AN + 'hr_ancient_blend_wall_stone_04_grey-moss-wet-b.vmat',
        AN + 'hr_ancient_wall_stone_01_grey_wet.vmat': AN + 'hr_ancient_blend_wall_stone_01_grey-moss-wet-b.vmat'}
# overhaul 7 world pass (skink52: "a risk of it feeling like a source1 or goldsrc map"; the audit's offender 2): the single-layer
# full-moss materials painted on whole 1,000-u quads read as flat green slabs. They swap to the same stone's moss blend everywhere,
# the mesh is diced (FULL_DICE u grid over the moss faces' extent), and full_moss() paints a high, noisy moss floor (0.45-1, more on
# top faces, less on the undersides) so stone shows through in the height blend. MV_FULL_MOSS=0 turns it off.
FULL = {AN + 'hr_ancient_wall_stone_01_moss_wet.vmat': AN + 'hr_ancient_blend_wall_stone_01_grey-moss-wet-b.vmat',
        AN + 'hr_ancient_wall_stone_04_moss_wet.vmat': T4 if TOPMOSS_ON else AN + 'hr_ancient_blend_wall_stone_04_grey-moss-wet-b.vmat'}
FULL_DICE, FULL_NMAX = 96.0, 14
BLENDS = set(SWAP.values()) | {AN + 'hr_ancient_blend_wall_stone_04_grey-moss-wet-b.vmat'} | TOPMOSS
import vmesh
import mv_bevel as BV
# round 2: 128 u a repeat (Valve's de_ancient density; vmesh.ancient_tile enforces it for these whatever is set here; the stair edge
# topmoss is a model material, not matched there: it keeps its own size). MV_ANCIENT_TILE=0: 256 u as before
for _m in list(SWAP) + list(BLENDS) + list(FULL):
    if _m != TSTAIR: vmesh.TEX_SIZE[_m] = vmesh.ANCIENT_WH if vmesh.ANCIENT_TILE else (1024, 1024)
STEP, TOP, NMAX, NEAR = 22.0, 90.0, 9, 80.0
BURIED = 24.0          # deeper under the terrain than this = indoors / underground: left alone
STATS = dict(meshes=0, faces_swapped=0, faces_split=0, levels=0, full_meshes=0, full_faces=0, topmoss_meshes=0, topmoss_walk_v=0)


def ground_moss(V):
    """(N, 3) -> (N,) moss 0..1: 1 at the ground, gone 40-75 u over it"""
    V = np.asarray(V, float)
    g = L.height(V[:, 0], V[:, 1])
    n = fbm(V[:, 0] * 0.011, V[:, 1] * 0.011, V[:, 2] * 0.02, 3, seed=707) * 0.5 + 0.5
    rise = 40.0 + 35.0 * np.clip(n, 0, 1)
    m = np.clip(1.0 - (V[:, 2] - g - 4.0) / rise, 0.0, 1.0) ** 1.3
    # under the terrain surface = cut in (temple D's gallery, tunnels): an indoor floor, not the ground. No moss there (gen-2 review:
    # the gallery pillars went green to the roof because the hill over them counted as their ground)
    return m * np.clip((V[:, 2] - (g - BURIED)) / 16.0, 0.0, 1.0)


def _slice(v, f, zs, ax=2):
    """split every face crossing each plane (coordinate ax = z; ax 0 / 1 for x / y planes); new points keyed by (edge, ax, z) so
    neighbours share them. -> (v, f, face_src). A plane that would cut a face into more than two pieces (non-convex) is skipped for
    the whole mesh"""
    V = [tuple(p) for p in v]; key = {}
    def ept(a, b, z):
        lo, hi = (a, b) if a < b else (b, a); k = (lo, hi, ax, round(z, 4))
        if k not in key:
            pa, pb = V[lo], V[hi]; t = (z - pa[ax]) / (pb[ax] - pa[ax])
            q = [pa[c] + (pb[c] - pa[c]) * t for c in range(3)]; q[ax] = z
            key[k] = len(V); V.append(tuple(q))
        return key[k]
    def span(fc): c = [V[i][ax] for i in fc]; return min(c), max(c)
    faces = [(list(fc), i, *span(fc)) for i, fc in enumerate(f)]         # (corners, source face, lowest, highest coordinate)
    for z in zs:
        # pre-check this plane
        bad = False
        for fc, _, c0, c1 in faces:
            if c0 - z > -1e-6 or c1 - z < 1e-6: continue                 # does not cross it
            s = [V[i][ax] - z for i in fc]
            cr = sum(1 for k in range(len(fc)) if (s[k] < -1e-6 and s[(k + 1) % len(fc)] > 1e-6) or (s[k] > 1e-6 and s[(k + 1) % len(fc)] < -1e-6))
            if cr > 2: bad = True; break
        if bad: continue
        out = []
        for q in faces:
            fc, src, c0, c1 = q
            if c0 - z > -1e-6 or c1 - z < 1e-6: out.append(q); continue
            s = [V[i][ax] - z for i in fc]
            below, above = [], []
            n = len(fc)
            for k in range(n):
                i, j = fc[k], fc[(k + 1) % n]; si, sj = s[k], s[(k + 1) % n]
                if si <= 1e-6: below.append(i)
                if si >= -1e-6: above.append(i)
                if (si < -1e-6 and sj > 1e-6) or (si > 1e-6 and sj < -1e-6):
                    p = ept(i, j, z); below.append(p); above.append(p)
            for piece in (below, above):
                if len(piece) >= 3: out += [(pc, src, *span(pc)) for pc in _fan_safe(V, piece)]
            STATS['faces_split'] += 1
        faces = out
        STATS['levels'] += 1
    return V, [q[0] for q in faces], [q[1] for q in faces]


FAN_FIX = os.environ.get('MV_SLICE_FAN', '1') != '0'
# round 4 (gen 7a check_world 15 still had 80,982 u2 in stair 3415 and 8 more): _fan_safe's rotation was undone by the file format.
# vmesh.polymesh_open points a face at its first half-edge loop[0] -> loop[1], and a half-edge stores the vertex it points TO, so the
# map (and anything reading faceEdgeIndices / edgeVertexIndices: mv_placecheck, CS2) walks the face from loop[1]: the fan start
# _fan_safe chose (loop[0]) is the LAST corner read, and from loop[1] the fan folds again. A start vertex is the reader's choice, so
# no rotation is safe; a convex face triangulates the same from any corner. MV_CONVEX_FACES=1 (default): every non-convex face of a
# world mesh (prepare(): the stairs' stepped sides, the sliced bands of them) is cut along inner diagonals into convex pieces
# (convex_pieces: no new points, the edge points neighbours share stay on the outline). MV_CONVEX_FACES=0: round 3's rotation.
CONVEX_FIX = os.environ.get('MV_CONVEX_FACES', '1') != '0'


def _newell(P_):
    Q_ = np.roll(P_, -1, 0)
    return np.array([((P_[:, 1] - Q_[:, 1]) * (P_[:, 2] + Q_[:, 2])).sum(), ((P_[:, 2] - Q_[:, 2]) * (P_[:, 0] + Q_[:, 0])).sum(),
                     ((P_[:, 0] - Q_[:, 0]) * (P_[:, 1] + Q_[:, 1])).sum()])


def _convex(V, loop, eps):
    """convex_pieces' own test in plain numbers for the common case: True = surely convex (no reflex corner, both normal axes and the
    area clear of any doubt); False = let the full version decide"""
    P_ = [V[i] for i in loop]; n = len(P_); a0 = a1 = a2 = 0.0; top = 1.0
    for j in range(n):
        p, q = P_[j - 1], P_[j]
        a0 += (p[1] - q[1]) * (p[2] + q[2]); a1 += (p[2] - q[2]) * (p[0] + q[0]); a2 += (p[0] - q[0]) * (p[1] + q[1])
        top = max(top, abs(q[0]), abs(q[1]), abs(q[2]))
    w = (a0, a1, a2); s = sorted((abs(a0), abs(a1), abs(a2)))
    if s[2] < 1e-3 or s[2] - s[1] < 1e-6 * s[2]: return False
    k = 0 if abs(a0) == s[2] else 1 if abs(a1) == s[2] else 2
    x, y = (k + 1) % 3, (k + 2) % 3
    if w[k] < 0: x, y = y, x
    lim = -eps * top; area = 0.0
    for j in range(n):
        o, a, b = P_[j - 2], P_[j - 1], P_[j]
        if (a[x] - o[x]) * (b[y] - o[y]) - (a[y] - o[y]) * (b[x] - o[x]) < lim: return False
        area += a[x] * b[y] - b[x] * a[y]
    return area > 1e-3


def convex_pieces(V, loop, eps=1e-6):
    """a face loop (indices into V, CCW from the visible side) -> [loops], each convex (straight corners allowed), together tiling the
    face. Cut along diagonals from a reflex corner, the one nearest the bisector of its reflex wedge first (a staircase profile: one
    cut per step). A convex face (or a degenerate one) comes back unchanged"""
    loop = list(loop)
    if len(loop) <= 3: return [loop]
    if len(loop) <= 7 and _convex(V, loop, eps): return [loop]
    P3 = np.array([V[i] for i in loop], float)
    nw = _newell(P3); ln = float(np.linalg.norm(nw))
    if ln < 1e-9: return [loop]
    nw = nw / ln
    k = int(np.argmax(np.abs(nw))); ax = [(k + 1) % 3, (k + 2) % 3]
    if nw[k] < 0: ax = ax[::-1]                     # projected CCW (x, y | y, z | z, x keep a +z / +x / +y normal CCW)
    P2 = {i: (float(V[i][ax[0]]), float(V[i][ax[1]])) for i in loop}
    tol = eps * max(1.0, float(np.abs(P3).max()))

    def cr(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    def reflex(lp):
        n = len(lp)
        return [j for j in range(n) if cr(P2[lp[j - 1]], P2[lp[j]], P2[lp[(j + 1) % n]]) < -tol]

    def proper(a, b, c, d):
        d1, d2, d3, d4 = cr(c, d, a), cr(c, d, b), cr(a, b, c), cr(a, b, d)
        return ((d1 > tol and d2 < -tol) or (d1 < -tol and d2 > tol)) and ((d3 > tol and d4 < -tol) or (d3 < -tol and d4 > tol))

    def on_seg(p, a, b):
        if abs(cr(a, b, p)) > tol * max(1.0, math.hypot(b[0] - a[0], b[1] - a[1])): return False
        return min(a[0], b[0]) - tol <= p[0] <= max(a[0], b[0]) + tol and min(a[1], b[1]) - tol <= p[1] <= max(a[1], b[1]) + tol

    def in_cone(lp, j, q):
        n = len(lp); a, o, b = P2[lp[j - 1]], P2[lp[j]], P2[lp[(j + 1) % n]]
        if cr(a, o, b) >= -tol: return cr(o, b, q) > tol and cr(o, q, a) > tol          # convex corner: strictly inside its angle
        return not (cr(o, b, q) <= tol and cr(o, q, a) <= tol)                         # reflex: anywhere but the outside wedge

    def diagonal(lp, j, m):
        n = len(lp)
        if (m - j) % n in (0, 1, n - 1): return False
        a, b = P2[lp[j]], P2[lp[m]]
        if not in_cone(lp, j, b) or not in_cone(lp, m, a): return False
        for t in range(n):
            if t in (j, m): continue
            if on_seg(P2[lp[t]], a, b): return False
            u, w = lp[t], lp[(t + 1) % n]
            if t in (j, m) or (t + 1) % n in (j, m): continue
            if proper(a, b, P2[u], P2[w]): return False
        return True

    out, todo, guard = [], [loop], 0
    while todo and guard < 4 * len(loop):
        guard += 1
        lp = todo.pop()
        rf = reflex(lp)
        if not rf: out.append(lp); continue
        n = len(lp); j = rf[0]
        a, o, b = np.array(P2[lp[j - 1]]), np.array(P2[lp[j]]), np.array(P2[lp[(j + 1) % n]])
        e1 = (o - a) / max(np.linalg.norm(o - a), 1e-12); e2 = (o - b) / max(np.linalg.norm(o - b), 1e-12)
        bis = e1 + e2; bis = bis / max(np.linalg.norm(bis), 1e-12)          # into the reflex wedge (the extensions of both edges)
        best = None
        for m in range(n):
            if not diagonal(lp, j, m): continue
            d = np.array(P2[lp[m]]) - o; dl = max(float(np.linalg.norm(d)), 1e-12)
            # resolves the reflex corner (inside the wedge) first, then the most along the bisector, then the shortest
            wedge = cr(tuple(o), tuple(o + e1), P2[lp[m]]) <= tol and cr(tuple(o), P2[lp[m]], tuple(o + e2)) <= tol
            sc = (0 if wedge else 1, -float(d @ bis) / dl, dl)
            if best is None or sc < best[0]: best = (sc, m)
        if best is None: return [loop]                 # no inner diagonal (self-touching outline): left as it was
        m = best[1]
        if m > j: p1, p2 = lp[j:m + 1], lp[m:] + lp[:j + 1]
        else: p1, p2 = lp[m:j + 1], lp[j:] + lp[:m + 1]
        todo += [p1, p2]
    if todo: return [loop]
    # proof before use: every piece convex, the pieces' areas add up to the face's (no fold, no gap)
    def area2(lp): return sum(P2[lp[j]][0] * P2[lp[(j + 1) % len(lp)]][1] - P2[lp[(j + 1) % len(lp)]][0] * P2[lp[j]][1] for j in range(len(lp)))
    a0 = area2(loop)
    if any(reflex(lp) or area2(lp) <= 0 for lp in out) or abs(sum(area2(lp) for lp in out) - a0) > 1e-6 * max(1.0, abs(a0)):
        STATS['convex_fail'] = STATS.get('convex_fail', 0) + 1; return [loop]
    if len(out) > 1: STATS['convex_cut'] = STATS.get('convex_cut', 0) + 1; STATS['convex_pieces'] = STATS.get('convex_pieces', 0) + len(out)
    return out


def convexify(v, f, m):
    """every non-convex face of the mesh -> convex pieces (same points, same material) -> (v, f, m)"""
    if not CONVEX_FIX: return v, f, m
    V = [tuple(p) for p in v]; f2, m2 = [], []
    for fc, mm in zip(f, m):
        pcs = convex_pieces(V, fc) if len(fc) > 3 else [list(fc)]
        f2 += pcs; m2 += [mm] * len(pcs)
    return v, f2, m2


def _fan_safe(V, loop):
    """round 3 (check_world 15: 41,572 u2 'self overlap' in stair mesh 3415 and 8 more): a slice of a NON-convex face (a stair's
    stepped side) kept the old first vertex, and from there a fan of triangles (the way the map's faces are triangulated) folds over
    itself: overlapping, back-facing triangles. -> [loop] started at a vertex whose fan has no fold (any convex face: unchanged), or,
    when no vertex can see the whole face, the face cut into ear triangles"""
    if not FAN_FIX or len(loop) <= 3: return [loop]
    if CONVEX_FIX: return convex_pieces(V, loop)
    P_ = np.array([V[i] for i in loop], float); n = len(P_)
    Q_ = np.roll(P_, -1, 0)
    nw = np.array([((P_[:, 1] - Q_[:, 1]) * (P_[:, 2] + Q_[:, 2])).sum(), ((P_[:, 2] - Q_[:, 2]) * (P_[:, 0] + Q_[:, 0])).sum(),
                   ((P_[:, 0] - Q_[:, 0]) * (P_[:, 1] + Q_[:, 1])).sum()])
    ln = float(np.linalg.norm(nw))
    if ln < 1e-9: return [loop]
    nw = nw / ln
    def ok_from(k):
        a = P_[k]
        for j in range(1, n - 1):
            b, c = P_[(k + j) % n], P_[(k + j + 1) % n]
            if float(np.cross(b - a, c - a) @ nw) < -1e-6: return False
        return True
    if ok_from(0): return [loop]
    for k in range(1, n):
        if ok_from(k): return [list(loop[k:]) + list(loop[:k])]
    # ear clipping (no vertex sees the whole face)
    idx = list(range(n)); tris = []
    def inside(p, a, b, c):
        return all(float(np.cross(y - x, p - x) @ nw) > 1e-9 for x, y in ((a, b), (b, c), (c, a)))
    guard = 0
    while len(idx) > 3 and guard < 4 * n:
        guard += 1; cut = False
        for j in range(len(idx)):
            ia, ib, ic = idx[j - 1], idx[j], idx[(j + 1) % len(idx)]
            a, b, c = P_[ia], P_[ib], P_[ic]
            if float(np.cross(b - a, c - b) @ nw) <= 1e-9: continue
            if any(inside(P_[q], a, b, c) for q in idx if q not in (ia, ib, ic)): continue
            tris.append([loop[ia], loop[ib], loop[ic]]); idx.pop(j); cut = True; break
        if not cut: return [loop]
    tris.append([loop[q] for q in idx])
    STATS['fan_split'] = STATS.get('fan_split', 0) + 1
    return tris


def prepare(v, f, m):
    """-> (v, f, m, active): the swapped and sliced mesh; active False = untouched (no stone near the ground)"""
    v, f, m = BV.apply_dice(v, f, m)          # round 3: faces mv_bevel.diced_box asked for, diced after World.unfight (mv_bevel.DICE_LATE)
    v, f, m = convexify(v, f, m)               # round 4: no non-convex face reaches the map (any reader's fan start is then safe)
    if os.environ.get('MV_GROUND_MOSS', '1') == '0': return dice_stone(v, f, tint_swap(m)) + (False,)
    if not any(mm in SWAP or mm in BLENDS for mm in m): return dice_stone(v, f, tint_swap(m)) + (False,)
    Va = np.asarray(v, float)
    g = L.height(Va[:, 0], Va[:, 1])
    near = (Va[:, 2] < g + NEAR) & (Va[:, 2] > g - BURIED)
    if not near.any(): return dice_stone(v, f, tint_swap(m)) + (False,)
    STATS['meshes'] += 1
    m = list(m)
    for k, mm in enumerate(m):
        if mm in SWAP and any(-BURIED < Va[i, 2] - g[i] < NEAR for i in f[k]): m[k] = SWAP[mm]; STATS['faces_swapped'] += 1
    gn = g[near]
    z0 = float(gn.min()) + 6.0; z1 = float(gn.max()) + TOP
    zs = list(np.arange(z0, z1, STEP))
    if len(zs) > NMAX: zs = list(np.linspace(z0, z1, NMAX))
    zs = [z for z in zs if Va[:, 2].min() + 0.5 < z < Va[:, 2].max() - 0.5]
    if zs:
        v, f2, src = _slice(v, f, zs)
        f = f2; m = [m[i] for i in src]
    v, f, m = dice_stone(v, f, tint_swap(m))   # round 5 R1: after the ground slices (its planes keep clear of their points)
    return v, f, m, True


def full_moss(v, f, m):
    """-> (v, f, m, floor): the full-moss faces swapped to the moss blend, the mesh diced over their extent so paint can vary, and
    floor (n,) the moss paint those faces' vertices get (None = no full-moss face, mesh untouched)"""
    if os.environ.get('MV_FULL_MOSS', '1') == '0' or not any(mm in FULL for mm in m): return v, f, m, None
    STATS['full_meshes'] += 1
    # (review) marked from the ORIGINAL materials: FULL's targets are the same blends prepare() swaps grey stone to (and that temple /
    # khmer paint themselves), so testing the swapped list counted every blend face in the mesh as full moss (moss floor 0.42-1 on them)
    src_full = [mm in FULL for mm in m]
    m = [FULL.get(mm, mm) for mm in m]
    Va = np.asarray(v, float)
    idx = sorted({i for k, fc in enumerate(f) if src_full[k] for i in fc})
    lo, hi = Va[idx].min(0), Va[idx].max(0)
    for ax in (0, 1, 2):
        n = int((hi[ax] - lo[ax]) // FULL_DICE)
        if n < 1: continue
        zs = list(np.linspace(lo[ax], hi[ax], min(n, FULL_NMAX) + 2)[1:-1])
        zs = [z + 3.7 * math.sin(z * 0.37) for z in zs]       # off the round numbers the boxes' own edges sit on (no sliver faces)
        v, f2, src = _slice(v, f, zs, ax)
        f = f2; m = [m[i] for i in src]; src_full = [src_full[i] for i in src]
    Va = np.asarray(v, float)
    nb = fbm(Va[:, 0] * 0.006, Va[:, 1] * 0.006, Va[:, 2] * 0.009, 3, seed=919) * 0.5 + 0.5        # big patches of bare stone
    nf_ = fbm(Va[:, 0] * 0.03, Va[:, 1] * 0.03, Va[:, 2] * 0.04, 2, seed=920) * 0.5 + 0.5          # small breakup
    floor = np.clip(0.42 + 0.5 * np.clip(nb, 0, 1) + 0.18 * (np.clip(nf_, 0, 1) - 0.5), 0.3, 1.0)
    up = np.zeros(len(Va)); dn = np.zeros(len(Va)); touched = np.zeros(len(Va), bool)
    for k, fc in enumerate(f):
        if not src_full[k]: continue
        STATS['full_faces'] += 1
        P_ = Va[fc]; Q_ = np.roll(P_, -1, 0)                    # Newell normal
        nw = np.array([((P_[:, 1] - Q_[:, 1]) * (P_[:, 2] + Q_[:, 2])).sum(), ((P_[:, 2] - Q_[:, 2]) * (P_[:, 0] + Q_[:, 0])).sum(),
                       ((P_[:, 0] - Q_[:, 0]) * (P_[:, 1] + Q_[:, 1])).sum()])
        nzn = nw[2] / max(float(np.linalg.norm(nw)), 1e-9)
        for i in fc:
            touched[i] = True
            if nzn > 0.35: up[i] = 1.0                          # a top: moss grows there first (Valve's topmoss blends do it by facing)
            if nzn < -0.35: dn[i] = 1.0
    floor = np.clip(floor + 0.25 * up - 0.3 * dn * (1 - up), 0.0, 1.0)
    floor[~touched] = 0.0
    return v, f, m, floor


# ---------------------------------------------------------------- topmoss (overhaul 7 round 2)
# Valve paints .y 0.5-1 (noise) on de_ancient's walls. The material's facing mask turns that into full moss on tops and ~0.36 x .y on
# vertical faces (their upper stone edges), so: ~0.5-1 where a vertex is on a top / coping / ledge, 0.4-0.6 down tall plain walls
# (0.6-0.9 on short faces: blocks, copings' sides), 0 on floors players walk (a stone top wide both ways and low over the ground, a
# registered walk surface, a road or trail) so paths and decks stay clean stone.
TOP_WIDE, WALK_H = 112.0, 260.0       # an up face at least this wide both ways, under WALK_H over the ground: a floor
TALL0, TALL1 = 96.0, 224.0            # vertical face height: short (0.6-0.9) .. tall (0.4-0.6)


def _road_walk(V):
    """(N, 3) -> (N,) bool: on a road / trail of layout.ROADS (within its half width + 16 u) and within 48 u of the ground"""
    out = np.zeros(len(V), bool)
    if not len(V): return out
    g = L.height(V[:, 0], V[:, 1]); low = V[:, 2] < g + 48.0
    for hw, pts in getattr(L, 'ROADS', []):
        d, _ = L.seg_dist(V[:, 0], V[:, 1], pts)
        out |= (d < hw + 16.0) & low
    return out


def topmoss_y(v, f, m, surfaces=()):
    """-> (n,) vertex paint .y for the faces in TOPMOSS (0 elsewhere), or None when the mesh has no TOPMOSS face. surfaces: walkable
    tops [x0, y0, x1, y1, z] (World.sites['surfaces']) known so far"""
    if not TOPMOSS_ON or not any(mm in TOPMOSS for mm in m): return None
    STATS['topmoss_meshes'] += 1
    Va = np.asarray(v, float); n = len(Va)
    g = L.height(Va[:, 0], Va[:, 1])
    nb = fbm(Va[:, 0] * 0.008, Va[:, 1] * 0.008, Va[:, 2] * 0.012, 3, seed=931) * 0.5 + 0.5      # patches
    nf_ = fbm(Va[:, 0] * 0.035, Va[:, 1] * 0.035, Va[:, 2] * 0.05, 2, seed=932) * 0.5 + 0.5      # breakup
    nz = np.clip(0.5 + 2.2 * (0.7 * nb + 0.3 * nf_ - 0.5), 0.0, 1.0)          # fBm sits in ~0.3-0.7: stretched to 0-1
    up = np.zeros(n, bool); walk = np.zeros(n, bool); vh = np.zeros(n); touched = np.zeros(n, bool)
    planes = {}                       # vertical faces by plane: prepare() slices a wall every 22 u, the run's height is the plane's
    NW, LN, _ = vmesh.face_normals(Va, f); NZ = (NW[:, 2] / np.maximum(LN, 1e-9)).tolist()
    for k, fc in enumerate(f):
        tm = m[k] in TOPMOSS
        nzn = NZ[k]; fc = list(fc)
        if nzn > 0.5 or (nzn > -0.35 and tm): P_ = Va[fc]; nw = NW[k]
        if tm: touched[fc] = True
        if nzn > 0.5:                     # any material's top: the topmoss side faces under it get their upper edge mossy (Valve's look)
            ext = P_.max(0) - P_.min(0)
            if min(ext[0], ext[1]) >= TOP_WIDE and float(P_[:, 2].mean() - g[fc].mean()) < WALK_H: walk[fc] = True
            else: up[fc] = True
        elif nzn > -0.35 and tm:
            nh = nw / max(float(LN[k]), 1e-9)
            kq = (round(nh[0], 2), round(nh[1], 2), round(nh[2], 2), round(float(nh @ P_[0]) / 2.0))
            q = planes.setdefault(kq, [1e9, -1e9, []]); q[0] = min(q[0], float(P_[:, 2].min())); q[1] = max(q[1], float(P_[:, 2].max())); q[2] += fc
    for lo_, hi_, idx in planes.values():
        vh[idx] = np.maximum(vh[idx], hi_ - lo_)
    cand = np.nonzero(up & ~walk)[0]
    if len(cand):
        w2 = _road_walk(Va[cand])
        for (x0, y0, x1, y1, zt) in surfaces:
            P_ = Va[cand]
            w2 |= (P_[:, 0] > x0 - 8) & (P_[:, 0] < x1 + 8) & (P_[:, 1] > y0 - 8) & (P_[:, 1] < y1 + 8) & (np.abs(P_[:, 2] - zt) < 4.0)
        walk[cand[w2]] = True
    tall = np.clip((vh - TALL0) / (TALL1 - TALL0), 0.0, 1.0)
    y_vert = (0.6 + 0.3 * nz) * (1 - tall) + (0.4 + 0.2 * nz) * tall
    y = np.where(up, 0.5 + 0.5 * nz, np.where(vh > 0, y_vert, 0.0))
    y[walk] = 0.0; y[~touched] = 0.0
    STATS['topmoss_walk_v'] += int(walk.sum())
    return y


# ---------------------------------------------------------------- round 5 R1: macro tint + painted occlusion on world-mesh stone
# World.shape wrote VertexPaintTintColor = 1 on every world mesh. DICE's colour-map layer (one unique low-frequency colour map plus
# occlusion painted into it, under the tiled detail) done in the vertex tint the blend materials already multiply:
#   (a) macro: fBm on value (900 u + 250 u octaves, 0.88-1.0: a tint cannot go over 1) and a slight warm / green hue drift per place
#       (1,600 u);
#   (b) contact: -12 % where a wall (a run of stone faces 32 u tall or more) meets the ground or a registered walk surface, gone 48 u over it;
#   (c) inside corners: -12.5 % on the concave edges of the mesh itself (floor-wall joints, steps, piers on walls), gone 48 u from them;
#       soffits: -12 % on vertices of down-facing stone faces (gallery ceilings, lintel and coping undersides);
#   (d) drip: -8 % on wall vertices at the top of their wall run (a plane, 96-u bins along it), gone 64 u under it.
#   (b) and (c) take the larger, (d) multiplies; every channel is then clamped to TINT_FLOOR (0.82: no stone darker than -18 %, Riot's
#   "close in value, no dark interiors").
# The stone mask (World.stone) is NOT used for corners: it is 2.5D (lowest / highest stone per 8-u cell), so a gallery's floor and
# roof fill its whole column and every interior wall would read as occluded; and it only holds the meshes built so far.
# dice_stone(): vertices carry the tint, so faces of DICE_MIN u or more get coarse cuts every DICE_CELL u (the same _slice, planes
# along x / y / z through each edge-connected part that has such a face: no T-junction, every cut face stays convex), on a world grid
# offset off the round numbers and moved clear of the part's own points (no slivers). Only materials that read the tint (reads_tint:
# the de_ancient blends) are diced. Called at the end of prepare(), so after unfight and convexify.
# Hook (mv_places.World.shape, not owned here): ti = MOSS.stone_tint(v, f, m, ti, surfaces) before polymesh_open.
# MV_STONE_TINT=0: no tint (ti as passed); MV_STONE_DICE=0: no coarse dicing. AI-generated (Claude) for skink52, 22 Dec 2026.
TINT_ON = os.environ.get('MV_STONE_TINT', '1') != '0'
DICE_ON = os.environ.get('MV_STONE_DICE', '1') != '0'
DICE_MIN, DICE_CELL, DICE_NMAX, DICE_OFS, DICE_CLEAR = 256.0, 128.0, 24, 61.3, 6.0
TINT_FLOOR = 0.82
# round 7 D (plan item 4): the weathering of the stone (weather(), below) and the wall events (mv_wallevents.py). MV_WALL_R7=0: as before
R7 = os.environ.get('MV_WALL_R7', '1') != '0'
# MV_STONE_TINT_K: one scale on every darkening term (macro and occlusion), for the in-game look check; 1 = the values above
TINT_K = float(os.environ.get('MV_STONE_TINT_K', '1') or 1)
WALL_MIN_H = 32.0
STATS_T = dict(dice_meshes=0, dice_planes=0, dice_faces_split=0, dice_tris_before=0, dice_tris_after=0, tint_meshes=0, tint_verts=0,
               tint_min=1.0, tint_sum=0.0, concave_edges=0, soffit_v=0, drip_v=0, contact_v=0)
_STONE_MEMO = {}


def is_stone_mat(mm):
    """a stone material of a world mesh (mv_placecheck.is_stone, the moss / topmoss blends, de_ancient stone, roof stone, stairs)"""
    s = (mm or '').lower()
    r = _STONE_MEMO.get(s)
    if r is None:
        r = False
        if not s.startswith('materials/tools/'):
            if s in SWAP or s in BLENDS or s in TOPMOSS or s in FULL: r = True
            else:
                try:
                    import mv_placecheck as _PCK
                    r = bool(_PCK.is_stone(s))
                except Exception:
                    r = False
                if not r: r = 'de_ancient' in s and any(k in s for k in ('stone', 'paver', 'stair', 'ceiling'))
        _STONE_MEMO[s] = r
    return r


def reads_tint(mm):
    """does the material multiply VertexPaintTintColor in? Valve's csgo_environment_blend stone does; the plain csgo_environment
    stone (stone_01 / 04 grey_wet, stone_01_moss_wet, our paver) has no F_PAINT_VERTEX_COLORS: tint there draws nothing (mv_shots
    draws it the same way), so only these faces are diced"""
    s = (mm or '').lower()
    return is_stone_mat(s) and '/hr_ancient_blend_' in s


# MV_STONE_TINT_SWAP=1 (default 0, the coordinator's call): the bare grey stone away from the ground (copings, ring faces, the
# upper walls prepare() leaves alone) swaps to the same stone's -b moss blend too (layer A is the same picture; paint .x 0 there =
# no moss), so the tint shows on it. Not the topmoss blend: no moss on tops this way
TINT_SWAP = os.environ.get('MV_STONE_TINT_SWAP', '0') == '1'
SWAP_FAR = {AN + 'hr_ancient_wall_stone_04_grey_wet.vmat': AN + 'hr_ancient_blend_wall_stone_04_grey-moss-wet-b.vmat',
            AN + 'hr_ancient_wall_stone_01_grey_wet.vmat': AN + 'hr_ancient_blend_wall_stone_01_grey-moss-wet-b.vmat'}
STATS_T_SWAP = dict(faces=0)


def tint_swap(m):
    if not TINT_SWAP: return m
    out = []
    for mm in m:
        t = SWAP_FAR.get(mm)
        if t: STATS_T_SWAP['faces'] += 1
        out.append(t or mm)
    return out


def _ntris(f): return sum(len(fc) - 2 for fc in f)


def _components(f, nv):
    """face index lists of the mesh's edge-connected parts (a shape is often many separate blocks)"""
    par = list(range(nv))
    def find(x):
        while par[x] != x: par[x] = par[par[x]]; x = par[x]
        return x
    for fc in f:
        r0 = find(fc[0])
        for i in fc[1:]:
            r = find(i)
            if r != r0: par[r] = r0
    out = {}
    for k, fc in enumerate(f): out.setdefault(find(fc[0]), []).append(k)
    return list(out.values())


def _dice_planes(Va, spans, ax):
    """grid planes along ax over the spans, moved clear of the points' coordinates (no sliver faces)"""
    coord = np.unique(np.round(Va[:, ax], 3))
    ks = set()
    for lo_, hi_ in spans:
        k0 = int(math.ceil((lo_ + DICE_CELL / 2 - DICE_OFS) / DICE_CELL)); k1 = int(math.floor((hi_ - DICE_CELL / 2 - DICE_OFS) / DICE_CELL))
        ks.update(range(k0, k1 + 1))
    ks = sorted(ks)
    if len(ks) > DICE_NMAX: ks = ks[::int(math.ceil(len(ks) / DICE_NMAX))]
    zs = []
    for k in ks:
        c0 = k * DICE_CELL + DICE_OFS
        for dc in (0.0, 9.0, -9.0, 18.0, -18.0, 27.0, -27.0):
            c = c0 + dc; j = int(np.searchsorted(coord, c))
            near = min(abs(coord[j] - c) if j < len(coord) else 1e9, abs(coord[j - 1] - c) if j > 0 else 1e9)
            if near >= DICE_CLEAR: zs.append(c); break
    return [c for c in zs if coord[0] + DICE_CLEAR < c < coord[-1] - DICE_CLEAR]


def dice_stone(v, f, m, src_out=None):
    """coarse DICE_CELL cuts across stone faces (reads_tint) DICE_MIN u or more long (along an axis in the face's plane) -> (v, f, m). Each
    edge-connected part of the mesh is cut on its own, and only a part that has such a face (separate blocks share no edge: no
    T-junction, and the small blocks of a big shape stay as they were).
    src_out: a list, filled with each output face's input face index (offline harnesses)"""
    if src_out is not None: src_out[:] = list(range(len(f)))
    if not DICE_ON or not len(f): return v, f, m
    st = [reads_tint(mm) for mm in m]
    if not any(st): return v, f, m
    Va = np.asarray(v, float)
    t0 = _ntris(f); split0, lev0 = STATS['faces_split'], STATS['levels']; npl = 0
    out_f, out_m, out_s = [], [], []; NW, LN, _ = vmesh.face_normals(Va, f)
    for comp in _components(f, len(Va)):
        cf = [list(f[k]) for k in comp]; cm = [m[k] for k in comp]; cs = list(comp)
        spans = {0: [], 1: [], 2: []}
        planes = {}                # by plane: prepare() has already sliced walls into 22-u bands near the ground, so a face's own
        for k in comp:             # extent is not the wall's
            if not st[k]: continue
            P_ = Va[list(f[k])]; nw = NW[k]; ln = float(LN[k])
            if ln < 1e-9: continue
            nn = nw / ln; lo, hi = P_.min(0), P_.max(0)
            kq = (round(nn[0], 2), round(nn[1], 2), round(nn[2], 2), round(float(nn @ P_[0]) / 2.0))
            q = planes.get(kq)
            if q is None: planes[kq] = [nn, lo, hi]
            else: q[1] = np.minimum(q[1], lo); q[2] = np.maximum(q[2], hi)
        for nn, lo, hi in planes.values():
            for ax in (0, 1, 2):
                if abs(nn[ax]) > 0.7: continue                 # that axis must run in the face's plane
                if hi[ax] - lo[ax] >= DICE_MIN: spans[ax].append((float(lo[ax]), float(hi[ax])))
        for ax in (0, 1, 2):
            if not spans[ax]: continue
            zs = _dice_planes(np.asarray([v[i] for fc in cf for i in fc], float), spans[ax], ax)
            if not zs: continue
            v, cf2, sl = _slice(v, cf, zs, ax)
            cf = cf2; cm = [cm[i] for i in sl]; cs = [cs[i] for i in sl]; npl += len(zs)
        out_f += cf; out_m += cm; out_s += cs
    STATS_T['dice_faces_split'] += STATS['faces_split'] - split0
    STATS['faces_split'], STATS['levels'] = split0, lev0          # prepare()'s ground-slice counters stay its own
    if not npl: return v, f, m                                     # nothing cut: the mesh exactly as it came (face order too)
    if src_out is not None: src_out[:] = out_s
    STATS_T['dice_meshes'] += 1; STATS_T['dice_planes'] += npl
    STATS_T['dice_tris_before'] += t0; STATS_T['dice_tris_after'] += _ntris(out_f)
    return v, out_f, out_m


def _seg_dist(P_, A, B):
    """(n, 3) points, (s, 3) segments -> (n,) distance to the nearest segment"""
    out = np.full(len(P_), 1e9)
    if not len(A) or not len(P_): return out
    D = B - A; dd = np.maximum((D * D).sum(1), 1e-12)
    step = max(1, int(4e6 // max(len(A), 1)))
    for i in range(0, len(P_), step):
        Q = P_[i:i + step]
        t = np.clip((((Q[:, None, :] - A[None]) * D[None]).sum(2)) / dd[None], 0.0, 1.0)
        X = A[None] + t[..., None] * D[None]
        out[i:i + step] = np.sqrt(((Q[:, None, :] - X) ** 2).sum(2)).min(1)
    return out


# round 7 D: stone_tint's macro field moves the value by 6 % and its floor is 0.82, so 640 u of wall is one even pale field, often brighter than
# what stands in front of it (measured on gen 10: std 0.046 over 305 M u2 of ring and court wall). weather() is a stronger field in
# place of its value, for near-vertical stone only (tops and floors stay clean: they are walked on and read against):
#   foot      damp rising from the ground: -15 % at the foot, gone 260 u over it, its upper edge wandering by +-90 u
#   stains    700-u fields, -23 % in the dark ones; with them a hue: dark = cool grey-green (algae), light = the bare warm stone
#   runs      vertical water runs about 150 u wide and 600 u long, -10 %, only where the stain field is dark
# The product keeps to a floor of 0.70; within 300 u of a road or a flag (blended out to 600 u) 0.78, and 0.84 in the lowest 100 u (blended out to
# 200 u over the ground), where a player's outline is read against it.
WX_FLOOR, WX_LANE, WX_BAND, WX_NEAR, WX_FAR = 0.70, 0.78, 0.84, 300.0, 600.0


def lane_dist(x, y):
    """distance to the nearest road edge or flag"""
    d = np.full(len(x), 1e9)
    for hw, pts in getattr(L, 'ROADS', []): d = np.minimum(d, L.seg_dist(x, y, pts)[0] - hw)
    for fl in getattr(L, 'FLAGS', []): d = np.minimum(d, np.hypot(x - fl[2][0], y - fl[2][1]))
    return d


def weather(V, wall):
    """(n, 3) points, (n,) bool on a near-vertical stone face -> ((n, 3) factor on the tint, (n,) floor of the finished tint)"""
    V = np.asarray(V, float); x, y, z = V[:, 0], V[:, 1], V[:, 2]; n = len(V)
    h0 = z - L.height(x, y); near = 1.0 - np.clip((lane_dist(x, y) - WX_NEAR) / (WX_FAR - WX_NEAR), 0.0, 1.0)
    fl = WX_FLOOR + (WX_LANE - WX_FLOOR + (WX_BAND - WX_LANE) * np.clip(1.0 - (h0 - 100.0) / 100.0, 0.0, 1.0)) * near
    s = np.clip(0.20 + 5.5 * (0.72 * fbm(x / 700.0, y / 700.0, z / 520.0, 2, seed=1592) + 0.28 * fbm(x / 230.0, y / 230.0, z / 230.0, 2, seed=1512)), -1.0, 1.0)      # -1 bare .. 1 stained
    dark = 0.5 + 0.5 * s
    h = h0 + 90.0 * fbm(x / 210.0, y / 210.0, np.zeros(n), 2, seed=1513)
    foot = np.clip(1.0 - np.maximum(h, 0.0) / 260.0, 0.0, 1.0) ** 1.2
    run = np.clip(2.4 * fbm(x / 150.0, y / 150.0, z / 1500.0, 2, seed=1514), 0.0, 1.0) * np.clip(dark * 1.6 - 0.3, 0.0, 1.0)
    k = (1.0 - 0.23 * TINT_K * dark) * (1.0 - 0.15 * TINT_K * foot) * (1.0 - 0.10 * TINT_K * run)
    cool = np.clip(dark + 0.4 * foot + 0.3 * run, 0.0, 1.0)[:, None]
    out = k[:, None] * (1.0 - TINT_K * (cool * np.array([0.050, 0.0, 0.045]) + (1.0 - cool) * np.array([0.0, 0.012, 0.045])))
    return np.where(np.asarray(wall, bool)[:, None], out, 1.0), fl


def stone_tint(v, f, m, ti=None, surfaces=()):
    """-> (n, 4) VertexPaintTintColor for the mesh: ti (or ones) with the stone vertices' rgb multiplied by the macro tint and the
    painted occlusion (see the section comment); ti unchanged when the mesh has no stone face or MV_STONE_TINT=0. surfaces: walk tops
    [x0, y0, x1, y1, z] (World.sites['surfaces']) for the contact term"""
    if not TINT_ON or not len(f): return ti
    st = [is_stone_mat(mm) for mm in m]
    if not any(st): return ti
    Va = np.asarray(v, float); n = len(Va)
    out = np.ones((n, 4)) if ti is None else np.array(ti, float, copy=True)
    nf = len(f); N = np.zeros((nf, 3)); NW, LN, C = vmesh.face_normals(Va, f); k = LN >= 1e-9; N[k] = NW[k] / LN[k][:, None]
    on = np.zeros(n, bool); up = np.zeros(n, bool); dn = np.zeros(n, bool); wall = np.zeros(n, bool)
    walls = []
    for k, fc in enumerate(f):
        if LN[k] < 1e-9 or not st[k]: continue
        fc = list(fc)
        on[fc] = True; nz = N[k, 2]
        if nz > 0.8: up[fc] = True
        elif nz < -0.5: dn[fc] = True
        elif abs(nz) < 0.5: walls.append(k)
    x, y, z = Va[:, 0], Va[:, 1], Va[:, 2]
    # vertical stone faces by wall run (a plane, 96-u bins along it): prepare() slices walls every 22 u near the ground, so a face's
    # own height says nothing; a run WALL_MIN_H u tall or more is a wall (a paver's 8-u edge is not)
    runs, info = {}, []
    for k in walls:
        fc = list(f[k]); P_ = Va[fc]; nn = N[k]
        hn = np.array([nn[0], nn[1]]); hl = float(np.linalg.norm(hn))
        if hl < 1e-6: continue
        hn = hn / hl; tg = np.array([-hn[1], hn[0]])
        key = (round(float(hn[0]), 2), round(float(hn[1]), 2), round(float(hn @ P_[0, :2]) / 2.0))
        tt = P_[:, :2] @ tg; b0, b1 = int(math.floor(tt.min() / 96.0)), int(math.floor(tt.max() / 96.0))
        for bn in range(b0, b1 + 1):
            q = runs.setdefault((key, bn), [-1e9, 1e9]); q[0] = max(q[0], float(P_[:, 2].max())); q[1] = min(q[1], float(P_[:, 2].min()))
        info.append((fc, key, tt, b0, b1))
    for fc, key, tt, b0, b1 in info:
        if max(runs[(key, bn)][0] - runs[(key, bn)][1] for bn in range(b0, b1 + 1)) >= WALL_MIN_H: wall[fc] = True
    # (a) macro value + hue
    a1 = fbm(x / 900.0, y / 900.0, z / 1800.0, 1, seed=1501); a2 = fbm(x / 250.0, y / 250.0, z / 500.0, 1, seed=1502)
    s_ = np.clip(2.4 * (0.65 * a1 + 0.35 * a2), -1.0, 1.0)
    val = 1.0 - 0.06 * (1.0 - s_)
    hz = np.clip(2.5 * fbm(x / 1600.0, y / 1600.0, np.zeros(n), 1, seed=1503), -1.0, 1.0)
    warm, green = np.clip(hz, 0, 1), np.clip(-hz, 0, 1)
    rgb = val[:, None] * np.stack([1.0 - 0.035 * green, 1.0 - 0.02 * warm, 1.0 - 0.05 * warm - 0.035 * green], 1)
    # (b) contact with the ground / a walk surface
    g = L.height(x, y)
    sup = np.where(z > g - BURIED, g, -1e9)
    lo_, hi_ = Va.min(0), Va.max(0)
    # (review) a wall vertex stands on a walk surface only if the point 12 u out along its face's horizontal normal is over the surface:
    # a court wall whose OUTER face lies on the terrace rect's edge (mv_temple.c2, the walls straddle it) otherwise took the terrace
    # top as its support and got a dark contact band half way up its outside face (and a plinth's side its top lip)
    vh = np.zeros((n, 2))
    for k in walls:
        hn_ = N[k, :2]; hl_ = float(np.linalg.norm(hn_))
        if hl_ > 1e-6: vh[list(f[k])] += hn_ / hl_
    vl = np.linalg.norm(vh, axis=1); vh = np.where(vl[:, None] > 0.3, vh / np.maximum(vl, 1e-9)[:, None], 0.0)
    px, py = x + 12.0 * vh[:, 0], y + 12.0 * vh[:, 1]
    for (x0, y0, x1, y1, zt) in surfaces or ():
        if x1 < lo_[0] - 8 or x0 > hi_[0] + 8 or y1 < lo_[1] - 8 or y0 > hi_[1] + 8 or zt > hi_[2] + 2: continue
        inr = (px > x0) & (px < x1) & (py > y0) & (py < y1) & (zt <= z + 2.0) & (zt > sup)
        sup = np.where(inr, zt, sup)
    h = z - sup
    b = np.where(wall & (sup > -1e8), 0.12 * np.clip(1.0 - np.maximum(h, 0.0) / 48.0, 0.0, 1.0), 0.0)
    # (c) concave edges of the mesh + soffits
    ef = {}
    for k, fc in enumerate(f):
        for j in range(len(fc)): ef[(fc[j], fc[(j + 1) % len(fc)])] = k
    SA, SB = [], []
    for (a, b_), k in ef.items():
        if a > b_: continue
        o = ef.get((b_, a))
        if o is None or o == k or not (st[k] or st[o]): continue
        n1, n2 = N[k], N[o]
        if float(n1 @ n2) > 0.97: continue
        mid = (Va[a] + Va[b_]) * 0.5
        if float((C[o] - mid) @ n1) > 0.25 and float((C[k] - mid) @ n2) > 0.25: SA.append(Va[a]); SB.append(Va[b_])
    c = np.zeros(n)
    if SA:
        SA, SB = np.array(SA), np.array(SB)
        sel = np.nonzero(on & np.all(Va >= np.minimum(SA, SB).min(0) - 48.0, 1) & np.all(Va <= np.maximum(SA, SB).max(0) + 48.0, 1))[0]
        d = _seg_dist(Va[sel], SA, SB)
        c[sel] = 0.125 * np.clip(1.0 - d / 48.0, 0.0, 1.0)
        STATS_T['concave_edges'] += len(SA)
    c = np.maximum(c, np.where(dn, 0.12, 0.0))
    # (d) drip under the top of each wall run
    drip = np.zeros(n)
    if info:
        for fc, key, tt, _, _ in info:
            for i, t_ in zip(fc, tt):
                if up[i]: continue
                q = runs[(key, int(math.floor(t_ / 96.0)))]
                if q[0] - q[1] < 64.0: continue
                dz = q[0] - z[i]
                if dz >= -0.5: drip[i] = max(drip[i], 0.08 * float(np.clip(1.0 - dz / 64.0, 0.0, 1.0)))
    occ = (1.0 - TINT_K * np.maximum(b, c)) * (1.0 - TINT_K * drip)
    rgb = 1.0 - TINT_K * (1.0 - rgb)
    raw = rgb * occ[:, None]; rgb = np.clip(raw, TINT_FLOOR, 1.0)
    if R7:                                            # round 7 D: the near-vertical stone takes weather() instead of (a)'s value (its hue and the occlusion stay)
        w7 = wall & ~up; wx, fl_ = weather(Va, w7); rgb = np.where(w7[:, None], np.clip(raw / (1.0 - TINT_K * (1.0 - val))[:, None] * wx, fl_[:, None], 1.0), rgb)
    out[on, :3] = out[on, :3] * rgb[on]
    STATS_T['tint_meshes'] += 1; STATS_T['tint_verts'] += int(on.sum())
    if on.any():
        STATS_T['tint_min'] = min(STATS_T['tint_min'], float(out[on, :3].min())); STATS_T['tint_sum'] += float(out[on, :3].mean(1).sum())
    STATS_T['soffit_v'] += int((dn & on).sum()); STATS_T['drip_v'] += int((drip > 0).sum()); STATS_T['contact_v'] += int((b > 0).sum())
    return out


# ---------------------------------------------------------------- props (overhaul 7 V2, the path review shot: pale 'default' stones on grass)
_INV = {}
INV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'out', 'scratch_ov5', 'stock', 'ancient', 'inv_all.json')
GROUND_SKINS = ('moss_wet', 'blend_grey_moss_wet', 'blend_grey_moss_topmoss_wet')      # moss_wet first: OVERHAUL_5_STOCK's rule for ruins and rubble
STATS_P = dict(props=0)


def skins_of(model):
    if not _INV:
        import json
        try:
            d = json.load(open(INV_PATH))
            for k, v in (d if isinstance(d, list) else d.items()): _INV[k] = v.get('skins', [])
        except Exception:
            _INV['_'] = []
    return _INV.get(model, [])


def ground_skin(model, skin):
    """a stone kit piece on the ground: its moss skin when it has one and it was going to be the bare 'default' / 'grey_wet' -> skin"""
    if os.environ.get('MV_GROUND_MOSS', '1') == '0' or skin not in (None, 'default', 'grey_wet'): return skin
    sk = skins_of(model)
    for s in GROUND_SKINS:
        if s in sk: STATS_P['props'] += 1; return s
    return skin
