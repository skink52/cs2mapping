"""How well a converted model's visible body fills the CS2 hit boxes it inherits from the template.

The converted models keep the template's (stock agent) hit box set, capsules on CS2's bones, so every model is hit exactly like a stock
agent. What can go wrong is the other way round: body you can see but can't hit (shots pass through), or empty hit box you can hit.
Per hit box group (head, chest, arms, legs ...) this reports the share of the mesh's surface points that lie outside every capsule (miss
area) and, for the head, how far the head's centre is from the head capsule's. The stock template body gives the baseline.
body_samples / solid_cells / inside / world_caps: the interior volume of the head, chest and stomach (core body only) and how much of it
the capsules hold; hit_areas: what a shot from the front or side hits first in CS2's poses. Both for gmod2cs2.torso_cover (the 80% torso /
head cover).

usage: python3 -I hitboxes.py <template dir> <model.mdl> [...]     (gmod2cs2 runs it for every model and adds warnings)
"""
import os, re, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def capsules(vmdl_text):
    """[(name, bone, p0, p1, radius)] of the template's HitboxCapsule entries (points in bone space)"""
    out = []
    for blk in re.findall(r'_class = "HitboxCapsule"(.*?)\}', vmdl_text, re.S):
        g = lambda k: re.search(k + r'\s*=\s*([^\n]+)', blk).group(1).strip()
        vec = lambda k: np.array([float(x) for x in re.findall(r'-?[\d.]+(?:e-?\d+)?', g(k))])
        out.append((g('name').strip('"'), g('parent_bone').strip('"'), vec('point0'), vec('point1'), float(g('radius'))))
    return out


GROUPS = {'head': ('head_0',), 'neck': ('neck_0',), 'chest': ('spine_2', 'spine_3'), 'stomach': ('pelvis', 'spine_0', 'spine_1'),
          'arms': ('arm_upper', 'arm_lower', 'hand'), 'legs': ('leg_upper', 'leg_lower', 'ankle')}


def group_of(joint):
    j = joint.lower()
    for g, keys in GROUPS.items():
        if any(j.startswith(k.lower()) for k in keys): return g
    if j.startswith(('finger', 'clavicle', 'scap')): return 'arms'
    if j.startswith('ball'): return 'legs'
    if j.startswith('eye'): return 'head'
    return None


def seg_dist(P, a, b):
    ab = b - a; t = np.clip(((P - a) @ ab) / max(ab @ ab, 1e-9), 0, 1)
    return np.linalg.norm(P - (a + t[:, None] * ab), axis=1)


def fit(tpl, V, W, caps=None):
    """V (n,3) bind-pose vertices on the CS2 skeleton, W per vertex [(joint, w)]. Returns per group: share of vertices outside every
    capsule (with 0.5 u grace), and head_offset (u) between head-vertex centre and the head capsule's centre."""
    caps = caps or capsules(open(tpl.vmdl, encoding='utf-8').read())
    J = {n.lower(): v for n, v in tpl.W.items()}
    world = []
    for name, bone, p0, p1, r in caps:
        R, t = J[bone.lower()]
        world.append((name, R @ p0 + t, R @ p1 + t, r))
    inside = np.zeros(len(V), bool)
    for name, a, b, r in world: inside |= seg_dist(V, a, b) <= r + 0.5
    grp = np.array([group_of(max(w, key=lambda x: x[1])[0]) if w else None for w in W], object)
    res = {}
    for g in GROUPS:
        sel = grp == g
        if sel.sum() > 20: res[g] = round(float((~inside[sel]).mean()), 3)
    head = next(((a + b) / 2 for n, a, b, r in world if n.lower() == 'head_0'), None)
    hs = grp == 'head'
    if head is not None and hs.sum():
        c = (V[hs].min(0) + V[hs].max(0)) / 2
        res['head_offset'] = round(float(np.linalg.norm(c - head)), 2)
        res['head_offset_xyz'] = [round(float(x), 2) for x in c - head]
    return res


# ---------------------------------------------------------------- body volume inside the hit boxes (head and torso: gmod2cs2.torso_cover)
# The cover groups follow CS2's hit groups (the template vmdl's group_id): head_0 is head (1), spine_1..3 chest (2), pelvis and spine_0
# stomach (3). neck_0 is its own group (8, neck) and is never grown: a fat neck capsule would turn collar shots into neck hits.
COVER_GROUPS = {'head': ('head_0',), 'chest': ('spine_1', 'spine_2', 'spine_3'), 'stomach': ('pelvis', 'spine_0')}
TORSO = ('pelvis', 'spine_0', 'spine_1', 'spine_2', 'spine_3')
# which capsules may hold a group's body: a hit there is scored in a fitting group (a head sample inside the neck capsule is a neck hit,
# a chest sample inside a stomach capsule is still a torso hit; a chest sample inside the head capsule or a thigh capsule is not)
COVERED_BY = {'head': ('head_0', 'neck_0'), 'chest': TORSO, 'stomach': TORSO}
GM_PREFIXES = ('gmL_', 'gm_')
GROUP_ID = {1: 'head', 2: 'chest', 3: 'stomach', 4: 'arms', 5: 'arms', 6: 'legs', 7: 'legs', 8: 'neck'}


def plain(bone):
    """a capsule's bone without the shadow prefix (gm_spine_2 -> spine_2), so its bind transform can be looked up on the template"""
    for p in GM_PREFIXES:
        if bone.startswith(p): return bone[len(p):]
    return bone


def cover_group(bone):
    b = plain(bone).lower()
    return next((g for g, keys in COVER_GROUPS.items() if b in keys), None)


def group_ids(vmdl_text):
    """{capsule name: hit group name} from the vmdl's group_id (GROUP_ID), as the game scores a hit"""
    out = {}
    for blk in re.findall(r'_class = "HitboxCapsule"(.*?)\}', vmdl_text, re.S):
        n = re.search(r'name\s*=\s*"([^"]+)"', blk); gi = re.search(r'group_id\s*=\s*(\d+)', blk)
        if n and gi: out[n.group(1)] = GROUP_ID.get(int(gi.group(1)))
    return out


def world_caps(caps, W):
    """[(name, bone, a, b, r)] in bind world space; W = {joint: (R, t)} (gm_ / gmL_ names resolved to the plain joint)"""
    J = {n.lower(): v for n, v in W.items()}
    out = []
    for name, bone, p0, p1, r in caps:
        k = plain(bone).lower()
        if k not in J: continue
        R, t = J[k]
        out.append((name, bone, R @ p0 + t, R @ p1 + t, r))
    return out


def inside(P, wc):
    m = np.zeros(len(P), bool)
    for _, _, a, b, r in wc:
        if len(P): m |= seg_dist(P, a, b) <= r
    return m


def covering(wc, g):
    """the capsules (of the world list wc) that may hold group g's body (COVERED_BY)"""
    keys = COVERED_BY[g]
    return [c for c in wc if plain(c[1]).lower() in keys]


def _axis_winding(V, tris, sgn, lo, n, step, ax, C):
    """per cell centre C (on the grid lo + step * (i + 1/2)): the winding number read along +ax and along -ax from the signed crossings
    of the mesh in the cell's column (crossing sign = the outward normal's ax component: leaving the body counts +1), and the number of
    crossings either way (any sign)"""
    o = [a for a in range(3) if a != ax]
    A, B, Cc = V[tris[:, 0]], V[tris[:, 1]], V[tris[:, 2]]
    s = np.sign(np.cross(B - A, Cc - A)[:, ax]) * sgn
    k = s != 0; A, B, Cc, s = A[k], B[k], Cc[k], s[k]
    to2 = lambda X: (X[:, o] - lo[o]) / step - 0.5             # grid index space: column centres at integers
    a2, b2, c2 = to2(A), to2(B), to2(Cc)
    mn = np.maximum(np.ceil(np.minimum(np.minimum(a2, b2), c2)).astype(int), 0)
    mx = np.minimum(np.floor(np.maximum(np.maximum(a2, b2), c2)).astype(int), np.array(n)[o] - 1)
    sz = np.maximum(mx - mn + 1, 0); cnt = sz[:, 0] * sz[:, 1]
    tot = int(cnt.sum())
    if tot == 0: return (np.zeros(len(C)),) * 4
    ti = np.repeat(np.arange(len(cnt)), cnt)
    loc = np.arange(tot) - np.repeat(np.cumsum(cnt) - cnt, cnt)
    gi = mn[ti, 0] + loc // np.maximum(sz[ti, 1], 1); gj = mn[ti, 1] + loc % np.maximum(sz[ti, 1], 1)
    p = np.column_stack([gi, gj]).astype(float)
    pa, pb, pc = a2[ti], b2[ti], c2[ti]
    cr = lambda u, v, w: (v[:, 0] - u[:, 0]) * (w[:, 1] - u[:, 1]) - (v[:, 1] - u[:, 1]) * (w[:, 0] - u[:, 0])
    d = cr(pa, pb, pc); ok = np.abs(d) > 1e-12
    w0, w1, w2 = cr(pb, pc, p), cr(pc, pa, p), cr(pa, pb, p)
    with np.errstate(divide='ignore', invalid='ignore'):
        l0, l1, l2 = w0 / d, w1 / d, w2 / d
    ok &= (l0 >= 0) & (l1 >= 0) & (l2 >= 0)
    ti, gi, gj, l0, l1, l2 = ti[ok], gi[ok], gj[ok], l0[ok], l1[ok], l2[ok]
    h = l0 * A[ti, ax] + l1 * B[ti, ax] + l2 * Cc[ti, ax]
    col = gi * n[o[1]] + gj
    span = n[ax] * step + 2.0
    key = col + np.clip((h - lo[ax] + 1.0) / span, 0, 0.999999)
    order = np.argsort(key, kind='stable'); key = key[order]; sv = s[ti][order]
    cs = np.concatenate([[0.0], np.cumsum(sv)]); cn = np.arange(len(sv) + 1, dtype=float)
    ci = np.floor((C[:, o] - lo[o]) / step).astype(int); ccol = ci[:, 0] * n[o[1]] + ci[:, 1]
    ckey = ccol + np.clip((C[:, ax] - lo[ax] + 1.0) / span, 0, 0.999999)
    st, en, at = (np.searchsorted(key, ccol, 'left'), np.searchsorted(key, ccol + 0.9999995, 'right'),
                  np.searchsorted(key, ckey, 'left'))
    before = cs[at] - cs[st]; total = cs[en] - cs[st]
    return total - before, -before, cn[en] - cn[at], cn[at] - cn[st]


def solid_cells(V, tris, lo, hi, step=0.75):
    """centres of the `step` grid cells in the box lo..hi that lie inside the mesh: the winding number read along six rays (+-x, +-y,
    +-z, signed crossings) at least 1 on four of them, or (meshes drawn two-sided with doubled, reversed triangles, or mixed winding,
    where the signed crossings cancel: Peter Griffin) all six rays meet the mesh. Game meshes are open (neck and arm holes, seams,
    cut-off parts): a hole spoils the rays that leave through it, not the vote. Orientation from the mesh's signed volume."""
    V = np.asarray(V, float); tris = np.asarray(tris, int)
    lo = np.asarray(lo, float) + 1e-3 * np.array([np.pi, np.e, np.sqrt(2)])     # off the vertices: no ray through an edge
    n = [max(1, int(np.ceil((hi[a] - lo[a]) / step))) for a in range(3)]
    A, B, Cc = V[tris[:, 0]], V[tris[:, 1]], V[tris[:, 2]]
    sgn = 1.0 if np.einsum('ij,ij->i', A, np.cross(B, Cc)).sum() >= 0 else -1.0
    I = np.stack(np.meshgrid(*[np.arange(k) for k in n], indexing='ij'), -1).reshape(-1, 3)
    C = lo + (I + 0.5) * step
    votes = np.zeros(len(C), int); hits = np.zeros(len(C), int)
    for ax in range(3):
        wp, wm, np_, nm_ = _axis_winding(V, tris, sgn, lo, n, step, ax, C)
        votes += (wp >= 0.5).astype(int) + (wm >= 0.5).astype(int); hits += (np_ > 0).astype(int) + (nm_ > 0).astype(int)
    return C[(votes >= 4) | (hits == 6)]


class BodyField:
    """the whole mesh as a solid on a `step` grid over lo..hi (solid_cells), with each cell's distance outside the body (0 inside): how far
    a grown hit box sticks out into the air (overshoot). Points off the grid count as far outside."""
    def __init__(self, V, tris, lo, hi, step=0.75):
        from scipy.ndimage import distance_transform_edt
        V = np.asarray(V, float)
        self.lo = np.asarray(lo, float) + 1e-3 * np.array([np.pi, np.e, np.sqrt(2)]); self.step = step
        self.n = np.array([max(1, int(np.ceil((hi[a] - lo[a]) / step))) for a in range(3)])
        C = solid_cells(V, tris, lo, hi, step)
        solid = np.zeros(self.n, bool)
        if len(C):
            I = np.clip(np.floor((C - self.lo) / step).astype(int), 0, self.n - 1); solid[I[:, 0], I[:, 1], I[:, 2]] = True
        self.solid = solid
        self.out = distance_transform_edt(~solid) * step if solid.any() else np.full(self.n, 1e9)

    def outside(self, P):
        I = np.floor((np.asarray(P, float) - self.lo) / self.step).astype(int)
        ok = np.all((I >= 0) & (I < self.n), axis=1)
        d = np.full(len(P), 1e9); d[ok] = self.out[I[ok, 0], I[ok, 1], I[ok, 2]]
        return d

    def overshoot(self, wc, q=99.0):
        """how far (u) the capsules wc reach out of the body: the q-th percentile of the outside distance over grid points inside them
        (a percentile: a seam or a hole in the mesh leaves a stray outside cell)"""
        best = 0.0
        for _, _, a, b, r in wc:
            lo = np.minimum(a, b) - r; hi = np.maximum(a, b) + r
            ax = [np.arange(lo[k], hi[k] + 1e-6, self.step) for k in range(3)]
            P = np.stack(np.meshgrid(*ax, indexing='ij'), -1).reshape(-1, 3)
            P = P[seg_dist(P, a, b) <= r]
            if len(P): best = max(best, float(np.percentile(self.outside(P), q)))
        return best


def body_samples(V, tris, vgroup, step=0.75, keep=None):
    """{group: interior points} for head / chest / stomach: the cells inside the whole mesh (solid_cells, over the core body's box)
    labelled by their nearest vertex: a cell belongs to a group when the skin nearest to it is that group's core body (vgroup: per vertex
    'head' / 'chest' / 'stomach' or None: limbs, hair, capes, tails ...). keep(group, points) -> bool mask: a further bound (gmod2cs2:
    torso body no further out than the hit boxes could reach, nothing below the crotch)."""
    from scipy.spatial import cKDTree
    V = np.asarray(V, float); vg = np.asarray(vgroup, object)
    core = np.flatnonzero(vg != None)
    if len(core) < 8: return {}
    lo, hi = V[core].min(0) - 1.0, V[core].max(0) + 1.0
    C = solid_cells(V, tris, lo, hi, step)
    if not len(C): return {}
    _, nn = cKDTree(V).query(C)
    lab = vg[nn]
    out = {}
    for g in COVER_GROUPS:
        P = C[lab == g]
        if keep is not None and len(P): P = P[keep(g, P)]
        if len(P) >= 8: out[g] = P
    return out


# ---------------------------------------------------------------- what a shot hits first (orthographic rays at posed capsules)
def ray_capsule(O, d, a, b, r):
    """entry distance along the unit direction d of rays from the origins O into the capsule a-b (radius r); inf where they miss"""
    def sphere(c):
        oc = O - c; bb = oc @ d; cc = np.einsum('ij,ij->i', oc, oc) - r * r; h = bb * bb - cc
        t = -bb - np.sqrt(np.maximum(h, 0)); return np.where(h >= 0, t, np.inf)
    best = np.minimum(sphere(a), sphere(b))
    ba = b - a; baba = ba @ ba
    if baba > 1e-9:
        oa = O - a; bard = ba @ d; baoa = oa @ ba; rdoa = oa @ d; oaoa = np.einsum('ij,ij->i', oa, oa)
        A = baba - bard * bard
        if A > 1e-9:
            Bq = baba * rdoa - baoa * bard; Cq = baba * oaoa - baoa * baoa - r * r * baba; h = Bq * Bq - A * Cq
            t = (-Bq - np.sqrt(np.maximum(h, 0))) / A; y = baoa + t * bard
            best = np.minimum(best, np.where((h >= 0) & (y > 0) & (y < baba), t, np.inf))
    return best


def first_hit_area(wc, gid, d, step=1.0):
    """{hit group: area (u^2)} of the capsules (posed world list wc) first met by parallel rays along d (a shot from far away), on a
    `step` grid over the capsules' outline; gid: {capsule name: hit group}"""
    d = np.asarray(d, float); d = d / np.linalg.norm(d)
    up = np.array([0.0, 0.0, 1.0]); u = np.cross(d, up); u /= np.linalg.norm(u); v = np.cross(u, d)
    pts = np.array([p for c in wc for p in (c[2], c[3])]); R = max(c[4] for c in wc)
    pu, pv = pts @ u, pts @ v
    U, Vv = np.meshgrid(np.arange(pu.min() - R, pu.max() + R, step), np.arange(pv.min() - R, pv.max() + R, step))
    back = (pts @ d).min() - R - 10.0
    O = U.ravel()[:, None] * u + Vv.ravel()[:, None] * v + back * d
    first = np.full(len(O), np.inf); grp = np.array([None] * len(O), object)
    for name, bone, a, b, r in wc:
        t = ray_capsule(O, d, a, b, r); m = t < first
        first[m] = t[m]; grp[m] = gid.get(name)
    out = {}
    for g in set(grp[np.isfinite(first)]):
        if g is not None: out[g] = float((grp == g).sum()) * step * step
    return out


def pose_world(W, parent, order, pose):
    """{joint: (A, b)}: bind world -> posed world for a shadow model (gmod2cs2 shadow constraints): each joint takes CS2's clip turn,
    its position rides its parent at the model's own offset (bone lengths kept); joints the clip lacks ride their parent rigidly"""
    S, Rw, Pw = {}, {}, {}
    for j in order:
        Rb, tb = W[j]; p = parent.get(j)
        if j in pose: Rw[j] = pose[j][0]
        elif p in Rw: Rw[j] = Rw[p] @ W[p][0].T @ Rb
        else: Rw[j] = Rb
        if p in Pw: Pw[j] = Pw[p] + Rw[p] @ W[p][0].T @ (tb - W[p][1])
        else: Pw[j] = pose[j][1] if j in pose else tb
        M = Rw[j] @ Rb.T; S[j] = (M, Pw[j] - M @ tb)
    return S


def posed_caps(wc, S):
    out = []
    for name, bone, a, b, r in wc:
        k = next((j for j in (bone, plain(bone)) if j in S), None) or next((j for j in S if j.lower() == plain(bone).lower()), None)
        if k is None: out.append((name, bone, a, b, r)); continue
        A, t = S[k]; out.append((name, bone, A @ a + t, A @ b + t, r))
    return out


def _cached_poses():
    """CS2's rifle idle and crouch walk (cs2view.load_poses), or [] when the game's clips can't be read"""
    global _POSES
    try: return _POSES
    except NameError: pass
    try:
        import cs2view
        _POSES = [p for p in cs2view.load_poses() if p[0] in ('rifle idle', 'crouch walk')]
    except BaseException as ex:          # no game install / pak: the guard falls back to the bind pose
        print('   (hit areas: CS2 poses unavailable, bind pose only: %r)' % ex, flush=True); _POSES = []
    return _POSES


def all_poses():
    """every CS2 pose cs2view reads (rifle idle, crouch walk, in air, look up / down and the run loop's frames), for fitting attachments;
    [] when the game's clips can't be read"""
    global _ALL_POSES
    try: return _ALL_POSES
    except NameError: pass
    try:
        import cs2view
        still, run = cs2view.load_poses(run=True); _ALL_POSES = still + [('run %d' % k, p) for k, p in enumerate(run)]
    except BaseException as ex:
        print('   (CS2 poses unavailable: %r)' % ex, flush=True); _ALL_POSES = []
    return _ALL_POSES


SHOT_YAWS = {'front': 200.0, 'side': 110.0, 'back': 20.0}     # camera yaws of cs2view.VIEWS (clip space): the shot travels from the camera


def hit_areas(wc, gid, W, parent, order):
    """{'<pose> <view>': {group: area}} for the bind pose (if no clips) or CS2's rifle idle and crouch walk, shot from the front, side and
    back as cs2view / hitview draw them"""
    out = {}
    poses = _cached_poses() or [('bind', None)]
    for pname, pose in poses:
        pc = wc if pose is None else posed_caps(wc, pose_world(W, parent, order, pose))
        for v, yaw in SHOT_YAWS.items():
            a = np.radians(yaw)
            out['%s %s' % (pname, v)] = first_hit_area(pc, gid, (-np.cos(a), -np.sin(a), 0.0))
    return out


def stock(tpl):
    if not hasattr(tpl, '_hitfit'):
        V, W = tpl.mesh()
        tpl._hitfit = fit(tpl, V, W)
    return tpl._hitfit


if __name__ == '__main__':
    import gmod2cs2 as g
    from srcmdl import SrcModel
    t = g.Template(sys.argv[1])
    print('stock agent body', stock(t))
    for path in sys.argv[2:]:
        m = SrcModel(path); cv = g.Converter(m, t, log=lambda s: None); cv.transforms()
        used, remap, V, N, W = cv.convert_mesh(m.default_meshes())
        print(os.path.basename(path), fit(t, V, W))
