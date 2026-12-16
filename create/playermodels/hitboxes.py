"""How well a converted model's visible body fills the CS2 hit boxes it inherits from the template.

The converted models keep the template's (stock agent) hit box set, capsules on CS2's bones, so every model is hit exactly like a stock
agent. What can go wrong is the other way round: body you can see but can't hit (shots pass through), or empty hit box you can hit.
Per hit box group (head, chest, arms, legs ...) this reports the share of the mesh's surface points that lie outside every capsule (miss
area) and, for the head, how far the head's centre is from the head capsule's. The stock template body gives the baseline.
body_samples / inside / world_caps: the interior volume of the head, chest and stomach (core body only) and how much of it the capsules
hold, for gmod2cs2.torso_cover (the 80% torso / head cover).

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
COVER_GROUPS = {'head': ('head_0',), 'chest': ('neck_0', 'spine_2', 'spine_3'), 'stomach': ('pelvis', 'spine_0', 'spine_1')}
GM_PREFIXES = ('gmL_', 'gm_')


def plain(bone):
    """a capsule's bone without the shadow prefix (gm_spine_2 -> spine_2), so its bind transform can be looked up on the template"""
    for p in GM_PREFIXES:
        if bone.startswith(p): return bone[len(p):]
    return bone


def cover_group(bone):
    b = plain(bone).lower()
    return next((g for g, keys in COVER_GROUPS.items() if b in keys), None)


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


def surface_samples(V, tris, per_u2=6.0, seed=1):
    """points spread over the triangles (per_u2 per square unit, at least one per triangle), deterministic"""
    A, B, C = V[tris[:, 0]], V[tris[:, 1]], V[tris[:, 2]]
    area = 0.5 * np.linalg.norm(np.cross(B - A, C - A), axis=1)
    n = np.maximum(1, np.ceil(area * per_u2).astype(int))
    idx = np.repeat(np.arange(len(tris)), n)
    rng = np.random.default_rng(seed)
    u, v = rng.random(len(idx)), rng.random(len(idx))
    f = u + v > 1; u[f], v[f] = 1 - u[f], 1 - v[f]
    return A[idx] + u[:, None] * (B[idx] - A[idx]) + v[:, None] * (C[idx] - A[idx])


def slice_volume(S, step=0.75):
    """interior points of a body part from its surface points S: cut into horizontal slices `step` thick, each slice's outline taken as
    the 2D convex hull of its surface points and filled with a `step` grid. Robust to the open meshes game models are (a neck hole, an
    arm hole, a seam): no watertight surface needed. Over-reads concave spots (the small of the back) a little."""
    from scipy.spatial import ConvexHull
    if len(S) < 8: return np.zeros((0, 3))
    z0 = S[:, 2].min(); k = np.floor((S[:, 2] - z0) / step).astype(int)
    out = []
    order = np.argsort(k); ks = k[order]; cuts = np.flatnonzero(np.diff(ks)) + 1
    for sl in np.split(order, cuts):
        P = S[sl, :2]
        if len(P) < 3 or np.ptp(P[:, 0]) < 1e-3 or np.ptp(P[:, 1]) < 1e-3: continue
        try: h = ConvexHull(P)
        except Exception: continue
        lo, hi = P.min(0), P.max(0)
        gx, gy = np.meshgrid(np.arange(lo[0] + step / 2, hi[0], step), np.arange(lo[1] + step / 2, hi[1], step))
        G = np.column_stack([gx.ravel(), gy.ravel()])
        if not len(G): continue
        ok = (G @ h.equations[:, :2].T + h.equations[:, 2] <= 1e-9).all(1)
        zc = z0 + (k[sl[0]] + 0.5) * step
        out.append(np.column_stack([G[ok], np.full(ok.sum(), zc)]))
    return np.vstack(out) if out else np.zeros((0, 3))


def body_samples(V, tris, vgroup, step=0.75):
    """{group: interior points} for head / chest / stomach: each group's triangles (all three corners in it) sampled, sliced and filled
    (slice_volume). vgroup: per vertex 'head' / 'chest' / 'stomach' or None (not core body: limbs, hair, capes, tails ...)."""
    V = np.asarray(V, float); tris = np.asarray(tris, int); vg = np.asarray(vgroup, object)
    out = {}
    for g in COVER_GROUPS:
        sel = (vg[tris] == g).all(1)
        if sel.sum() < 8: continue
        out[g] = slice_volume(surface_samples(V, tris[sel]), step)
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
