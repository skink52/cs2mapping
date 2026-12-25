"""Hammer CMapMesh writer supporting open meshes (boundary half-edges with face -1, as Valve's own maps use)."""
import math
import numpy as np
from dmx import Element, T_ELEMENT, T_INT, T_FLOAT, T_BOOL, T_STRING, T_COLOR, T_VEC2, T_VEC3, T_VEC4, T_UINT64, ARRAY
try: from dmx import Packed
except ImportError:                          # an older dmx (the repo's tools/ or create/ copy) was imported first: take the class from this folder's
    import importlib.util as _iu, os as _o
    _s = _iu.spec_from_file_location('dmx_mv', _o.path.join(_o.path.dirname(_o.path.abspath(__file__)), 'dmx.py')); _m = _iu.module_from_spec(_s)
    _s.loader.exec_module(_m); Packed = _m.Packed
import vmaplib
from vmaplib import stream, data_array, node_head, node_tail

TEX_SIZE = {}   # material -> (w, h) pixels; explicit entries win, otherwise tex_size() asks create/texsize.py (fallback 1024)
FIT_FALLBACKS = [0]   # faces fit_face_params could not solve (colinear corners or a collapsed uv layout) and gave planar axes


def tex_size(mat):
    """(w, h) pixels for a material: TEX_SIZE first, then texsize.size (the addon's source image, the compiled vtex_c header, the
    tool-material table), else 1024 x 1024 as before. texsize is optional, so project copies of this file without it still work."""
    if ANCIENT_TILE and ancient_tile(mat): return ANCIENT_WH
    if mat in TEX_SIZE: return TEX_SIZE[mat]
    try:
        import texsize
    except ImportError:
        return (1024, 1024)
    return texsize.size(mat, vmaplib.OUT or None, fallback=(1024, 1024))


# overhaul 7 round 2 (de_ancient study): Valve tiles de_ancient's wall stone, roof stone and pavers every 128 u (16 texels/u: Hammer
# scale 0.0625 on the real 2048 textures); our 1024-forced entries at scale 0.25 repeated every 256 u, so every block read twice
# Valve's size (toy-like). These materials now count as 512 x 512 whatever TEX_SIZE says (an import order of the modules that set
# TEX_SIZE can't undo it): 128 u a repeat at scale 0.25, and TRUE_TEXSCALE writes Hammer's 0.0625. Ground dirt / mud / rock blends
# (mv_terrain, mv_ground: 256 u with a macro overlay) are not matched. MV_ANCIENT_TILE=0 = as before (TEX_SIZE's value).
import os as _os
# (review: mv_khmer's own switch for the same change is MV_VALVE_TEXSCALE; either one at 0 turns it off here, so that one flag reverts
# every module: with MV_VALVE_TEXSCALE=0 mv_khmer / mv_temple write 1024 and this no longer overrides them)
ANCIENT_TILE = _os.environ.get('MV_ANCIENT_TILE', '1') != '0' and _os.environ.get('MV_VALVE_TEXSCALE', '1') != '0'
ANCIENT_WH = (512, 512)
_ANC_KEYS = ('wall_stone_0', 'roof_stone_', 'roofstone', 'ground_paver_')


def ancient_tile(mat):
    """a de_ancient wall / roof stone or paver material (any variant or blend of them, our dry paver copy included)"""
    m = mat.lower()
    return ('hr_ancient_' in m or '/mv_ground_paver' in m) and any(k in m for k in _ANC_KEYS)


# overhaul 7 world pass (audit item 9): TEX_SIZE entries that force a size the texture does not have (the de_ancient vmats are
# 2048 x 2048 forced to 1024 so a repeat is 256 u at scale 0.25) keep the stored texcoords as they are (the game draws those) but
# make the written face parameters lie: Hammer derives the texcoords from textureScale and the REAL size, so touching such a face in
# Hammer doubled its texture. With TRUE_TEXSCALE the written textureScale / shift are converted to the real size (scale 0.125 for
# a 1024-forced 2048 texture), so Hammer's face parameters describe the same texcoords. MV_TRUE_TEXSCALE=0 = as before.
import os as _os
TRUE_TEXSCALE = _os.environ.get('MV_TRUE_TEXSCALE', '1') != '0'
_TRUE = {}


def true_size(mat):
    """(w, h) the material's colour texture really has (texsize's lookup, ignoring TEX_SIZE); tex_size() when it can't be found"""
    if mat not in _TRUE:
        r = None
        try:
            import texsize
            q = texsize.lookup(mat, vmaplib.OUT or None)
            if q: r = (int(q[0]), int(q[1]))
        except Exception:
            r = None
        _TRUE[mat] = r or tex_size(mat)
    return _TRUE[mat]


def _written(mat, scale, shift, forced):
    """face scale / shift as written for Hammer: converted from the forced size the texcoords use to the real size"""
    if not TRUE_TEXSCALE or (mat not in TEX_SIZE and not (ANCIENT_TILE and ancient_tile(mat))): return scale, shift
    tw, th = true_size(mat)
    if (tw, th) == tuple(forced): return scale, shift
    rx, ry = forced[0] / tw, forced[1] / th
    return (scale[0] * rx, scale[1] * ry), ((shift[0] or 0.0) / rx, (shift[1] or 0.0) / ry)


def planar_axes(nrm):
    """Hammer's world-aligned texture axes for a face normal (by its dominant axis)"""
    ax = int(np.argmax(np.abs(nrm)))
    if ax == 2: return (1.0, 0.0, 0.0), (0.0, -1.0, 0.0)
    if ax == 0: return (0.0, 1.0, 0.0), (0.0, 0.0, -1.0)
    return (1.0, 0.0, 0.0), (0.0, 0.0, -1.0)


def _newell(p):
    p = np.asarray(p, float); q = np.roll(p, -1, axis=0)
    return np.array([np.sum((p[:, 1] - q[:, 1]) * (p[:, 2] + q[:, 2])), np.sum((p[:, 2] - q[:, 2]) * (p[:, 0] + q[:, 0])),
                     np.sum((p[:, 0] - q[:, 0]) * (p[:, 1] + q[:, 1]))])


def face_normals(V, faces):
    """(nf, 3) Newell normals (not unit) and their lengths, (nf, 3) corner means: the bits of _newell(V[f]), np.linalg.norm and
    V[f].mean(0) face by face"""
    V = np.asarray(V, float); nf = len(faces); N = np.zeros((nf, 3)); C = np.zeros((nf, 3))
    ln = np.array([len(f) for f in faces], np.int64); by = {}
    for n in np.unique(ln).tolist(): by[n] = np.nonzero(ln == n)[0]
    for n, k in by.items():
        p = V[np.array([faces[i] for i in k.tolist()], np.int64)]; q = np.roll(p, -1, axis=1)
        N[k] = np.stack([((p[:, :, (j + 1) % 3] - q[:, :, (j + 1) % 3]) * (p[:, :, (j + 2) % 3] + q[:, :, (j + 2) % 3])).sum(1) for j in range(3)], 1)
        C[k] = p.mean(1)
    return N, np.sqrt(np.vecdot(N, N)), C


def _dot3(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _best_three(P):
    """indices of three corners spanning the largest triangle (every triple up to 16 corners; past that each corner with its two
    neighbours, the larger the better)"""
    n = len(P); best, pick = -1.0, (0, 1, 2)
    if n <= 16:
        for i in range(n - 2):
            for j in range(i + 1, n - 1):
                e1 = P[j] - P[i]
                for k in range(j + 1, n):
                    a = float(np.linalg.norm(np.cross(e1, P[k] - P[i])))
                    if a > best: best, pick = a, (i, j, k)
    else:
        for k in range(n):
            i, j = (k - 1) % n, (k + 1) % n
            a = float(np.linalg.norm(np.cross(P[i] - P[k], P[j] - P[k])))
            if a > best: best, pick = a, (k, i, j)
    return pick


def face_texcoords(points, U, V, scale, shift, tex_wh):
    """texcoords (in texture repeats) Hammer derives from a face's parameters:
    u = (dot(U, p) / scale_u + shift_u) / tex_w, likewise v (scale in world units per texel, shift in texels)"""
    tw, th = tex_wh; su, sv = scale; ou, ov = shift
    return [((_dot3(p, U) / su + ou) / tw, (_dot3(p, V) / sv + ov) / th) for p in points]


def fit_face_params(points, uvs, tex_wh, axes=None, normal=None, default_scale=0.25, wrap=False):
    """Hammer face texture parameters for a face's own texcoords: -> (U, V, (scale_u, scale_v), (shift_u, shift_v)), so that
    face_texcoords(points, U, V, scale, shift, tex_wh) gives back uvs (texture repeats) wherever the layout is affine on the face.
    U, V are unit 3-vectors, scale is world units per texel per axis, shift is in texels (Hammer keeps it in textureAxisU/V.w).

    The relation is the one ValveResourceFormat's PolygonMesh uses (a port of Facepunch's s&box PolygonMesh, both MIT): solve the
    world-to-texel gradient of u and of v from three corners; its length is 1 / scale and its direction the axis. Written here in
    our own words; credit VRF and s&box. Differences: the three corners are the ones spanning the largest triangle, the gradient is
    solved in the face plane (so U, V lie in the face), and the shift is only wrapped into [0, tex) when wrap=True.

    axes=(U, V): keep these axes and fit only scale and shift along each, from the corners with the smallest and largest projection
    (meshedit's fit=(repeats_u, repeats_v) path). A face whose corners are colinear, or whose uvs collapse, gets planar_axes of
    `normal` (or its own Newell normal), default_scale and the shift that puts its first corner at its uv; FIT_FALLBACKS counts them."""
    P = [tuple(map(float, p)) for p in points]; T = [(float(a) * tex_wh[0], float(b) * tex_wh[1]) for a, b in uvs]
    if len(P) != len(T): raise ValueError('%d corners but %d uvs' % (len(P), len(T)))

    def wrapped(o, size): return o % size if wrap else o

    if axes is not None:
        out = []
        for c, A in enumerate(axes[:2]):
            A = tuple(map(float, A[:3])); d = [_dot3(p, A) for p in P]
            lo = min(range(len(d)), key=d.__getitem__); hi = max(range(len(d)), key=d.__getitem__)
            dt = T[hi][c] - T[lo][c]
            s = (d[hi] - d[lo]) / dt if abs(d[hi] - d[lo]) > 1e-12 and dt != 0 else default_scale
            out.append((A, s, wrapped(T[lo][c] - d[lo] / s, tex_wh[c])))
        (U, su, ou), (V, sv, ov) = out
        return U, V, (su, sv), (ou, ov)

    A = np.array(P)
    ok = len(P) >= 3
    if ok:
        i, j, k = _best_three(A)
        E1, E2 = A[j] - A[i], A[k] - A[i]
        g11, g12, g22 = float(E1 @ E1), float(E1 @ E2), float(E2 @ E2)
        det = g11 * g22 - g12 * g12                         # |E1 x E2|^2
        ok = det > 1e-12 * max(g11 * g22, 1e-30)
    if ok:
        ext = math.sqrt(max(g11, g22))
        grads = []
        for c in (0, 1):
            d1, d2 = T[j][c] - T[i][c], T[k][c] - T[i][c]
            a = (g22 * d1 - g12 * d2) / det; b = (g11 * d2 - g12 * d1) / det
            g = a * E1 + b * E2
            if float(np.linalg.norm(g)) * ext < 1e-6: ok = False        # the uv barely changes across the face
            grads.append(g)
    if not ok:
        FIT_FALLBACKS[0] += 1
        nrm = np.asarray(normal, float) if normal is not None else _newell(A) if len(P) >= 3 else np.array([0.0, 0.0, 1.0])
        U, V = planar_axes(nrm if np.linalg.norm(nrm) > 0 else np.array([0.0, 0.0, 1.0]))
        s = default_scale
        return U, V, (s, s), (wrapped(T[0][0] - _dot3(P[0], U) / s, tex_wh[0]), wrapped(T[0][1] - _dot3(P[0], V) / s, tex_wh[1]))
    res = []
    for c in (0, 1):
        g = grads[c]; l = float(np.linalg.norm(g))
        res.append((tuple(float(x) for x in g / l), 1.0 / l, wrapped(T[i][c] - float(g @ A[i]), tex_wh[c])))
    (U, su, ou), (V, sv, ov) = res
    return U, V, (su, sv), (ou, ov)


_TRI4 = np.array([(0, 1, 2), (0, 1, 3), (0, 2, 3), (1, 2, 3)])       # _best_three's order


def _fit_many(P, uvs, tex_wh, ids):
    """fit_face_params(P[k], uvs[k], tex_wh[k], wrap=True) for faces of one corner count (3 or 4), all at once, the same bits
    -> {ids[k]: (U, V, scale, shift)}; faces it cannot solve are left out"""
    m = np.arange(len(P)); WH = np.array(tex_wh, float); T = np.array([[tuple(q) for q in u] for u in uvs], float) * WH[:, None]
    dot = np.vecdot
    if P.shape[1] == 3: i, j, k = m * 0, m * 0 + 1, m * 0 + 2
    else:
        A = P[:, _TRI4]; c = np.cross(A[:, :, 1] - A[:, :, 0], A[:, :, 2] - A[:, :, 0])
        i, j, k = _TRI4[np.argmax(np.sqrt(dot(c, c)), 1)].T
    E1, E2 = P[m, j] - P[m, i], P[m, k] - P[m, i]
    g11, g12, g22 = dot(E1, E1), dot(E1, E2), dot(E2, E2); det = g11 * g22 - g12 * g12
    ok = det > 1e-12 * np.maximum(g11 * g22, 1e-30); q = np.where(ok, det, 1.0); ext = np.sqrt(np.maximum(g11, g22)); out = []
    for c in (0, 1):
        d1, d2 = T[m, j, c] - T[m, i, c], T[m, k, c] - T[m, i, c]
        g = ((g22 * d1 - g12 * d2) / q)[:, None] * E1 + ((g11 * d2 - g12 * d1) / q)[:, None] * E2
        l = np.sqrt(dot(g, g)); ok &= ~(l * ext < 1e-6); l = np.where(l > 0, l, 1.0)
        out.append(((g / l[:, None]).tolist(), (1.0 / l).tolist(), ((T[m, i, c] - dot(g, P[m, i])) % WH[:, c]).tolist()))
    (U, su, ou), (V, sv, ov) = out
    return {ids[n]: (tuple(U[n]), tuple(V[n]), (su[n], sv[n]), (ou[n], ov[n])) for n in np.nonzero(ok)[0].tolist()}


def _per_face(val, nf, name):
    """a value for every face: a list with one per face, or one value (a number, or a tuple pair) for all faces"""
    if isinstance(val, list):
        if len(val) != nf: raise ValueError('%s: %d values for %d faces' % (name, len(val), nf))
        return val
    return [val] * nf


def _pair(x): return (x[0], x[1]) if isinstance(x, (list, tuple)) else (x, x)


def split_pinches(verts, faces, paint=None, tint=None):
    """Give each face fan around a vertex its own vertex. A vertex where two fans only touch (two open cells meeting at a corner,
    two holes sharing a corner) cannot be written as a half-edge mesh: two boundary half-edges would get the same 'next', and
    resourcecompiler's map load then spins forever on the mesh (mg_monsoon tunnel, 12 Nov 2026). The copies sit at the same
    position, so nothing changes visually. Returns (verts, faces, paint, tint, number of vertices added)."""
    verts = np.asarray(verts, float)
    n_ = np.array([len(l) for l in faces], np.int64); tot = int(n_.sum())
    if tot > 160:                                            # a big mesh: count the fans per vertex in C first; most have one each
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        v_ = np.fromiter((v for l in faces for v in l), np.int64, tot); st = np.cumsum(n_) - n_; i = np.arange(tot)
        nx = i + 1; nx[st + n_ - 1] = st; pv = i - 1; pv[st] = st + n_ - 1
        key = np.concatenate([v_ * len(verts) + v_[nx], v_ * len(verts) + v_[pv]]); c_ = np.concatenate([i, i])
        by = np.argsort(key, kind='stable'); same = key[by][1:] == key[by][:-1]; a_, b_ = c_[by][:-1][same], c_[by][1:][same]
        lab = connected_components(coo_matrix((np.ones(len(a_), np.int8), (a_, b_)), shape=(tot, tot)), directed=False)[1]
        if len(np.unique(v_ * tot + lab)) == len(np.unique(v_)): return verts, faces, paint, tint, 0
    parent = {}
    def find(c):
        while parent[c] != c:
            parent[c] = parent[parent[c]]; c = parent[c]
        return c
    by_edge = {}
    for f, loop in enumerate(faces):
        n = len(loop)
        for k in range(n):
            c = (f, k); parent[c] = c
            v = loop[k]
            for x in (loop[k - 1], loop[(k + 1) % n]):
                by_edge.setdefault((v, min(v, x), max(v, x)), []).append(c)
    for cs in by_edge.values():
        for c in cs[1:]:
            a, b = find(cs[0]), find(c)
            if a != b: parent[b] = a
    fans = {}
    for f, loop in enumerate(faces):
        for k, v in enumerate(loop):
            fans.setdefault(v, {}).setdefault(find((f, k)), []).append((f, k))
    new = [list(l) for l in faces]; extra = []
    for v, groups in fans.items():
        for g in list(groups.values())[1:]:
            nv = len(verts) + len(extra); extra.append(v)
            for f, k in g: new[f][k] = nv
    if not extra: return verts, faces, paint, tint, 0
    verts = np.vstack([verts, verts[extra]])
    if paint is not None: paint = np.vstack([np.asarray(paint), np.asarray(paint)[extra]])
    if tint is not None: tint = np.vstack([np.asarray(tint), np.asarray(tint)[extra]])
    return verts, new, paint, tint, len(extra)


def polymesh_open(verts, faces, face_mats, scale=0.25, tex_axes=None, paint=None, tint=None, uvs=None, smooth=None, vnormal=None,
                  shift=None):
    """verts (n,3); faces: list of index loops CCW seen from the visible side; open boundaries allowed (manifold edges; vertices
    where face fans only touch are split by split_pinches). uvs: optional per face a list of (u, v) per corner, in texture repeats
    (the default is a world-aligned planar projection per face, which seams wherever the dominant axis changes: on an organic mesh
    such as a cave wall give your own); the tangent then follows the uv's u direction. Each face's textureAxisU/V (shift in w) and
    textureScale are fitted to its uvs (fit_face_params), so Hammer's face parameters describe the stored texcoords.
    scale: world units per texel, one number for all faces or a list per face (a number or a (u, v) pair each).
    shift: texels added along U / V (textureAxisU/V.w): None, one (u, v) pair for all faces, or a list per face.
    tex_axes: a list per face of (U, V[, shift, scale]) (or None for a face that keeps the planar default): those values are written
    and the texcoords derived from them; shift and scale there override the arguments above. Not with uvs.
    smooth: an angle in degrees: each corner's normal is the area-weighted mean of the faces round its vertex that lie within that angle
    of its own face (a mesh stores its normals and Hammer keeps them, so without this every face shades flat). None: flat (as before).
    vnormal: a function (n, 3) positions -> (n, 3) unit normals, for a surface whose true normal is known (a height field): every
    corner takes its vertex's normal, so pieces of one surface built as separate meshes shade without a seam where they meet."""
    if uvs is not None and tex_axes is not None: raise ValueError('give uvs or tex_axes, not both')
    verts, faces, paint, tint, _ = split_pinches(verts, faces, paint, tint)
    verts = np.asarray(verts, float)
    nf = len(faces)
    f_scale = [_pair(x) for x in _per_face(scale, nf, 'scale')]
    f_shift = [(0.0, 0.0) if x is None else _pair(x) for x in _per_face(shift, nf, 'shift')]
    if tex_axes is not None and len(tex_axes) != nf: raise ValueError('tex_axes: %d entries for %d faces' % (len(tex_axes), nf))
    sizes = {m: tex_size(m) for m in set(face_mats)}
    mats = sorted(set(face_mats))
    for m in mats:
        if m not in vmaplib.materials_used: vmaplib.materials_used.append(m)
    # (22 Dec 2026) whole arrays at a time instead of one python step per half-edge: the same bits. np.vecdot is np.dot's own kernel row
    # by row (a plain sum of products rounds differently), np.bincount adds in list order
    loop_n = np.array([len(l) for l in faces], np.int64); nfh = int(loop_n.sum()); nv = len(verts)
    face_first = np.concatenate([[0], np.cumsum(loop_n)[:-1]]).astype(np.int64) if nf else np.zeros(0, np.int64)
    he_from = np.fromiter((v for l in faces for v in l), np.int64, nfh); he_face = np.repeat(np.arange(nf), loop_n)
    nxt = np.arange(1, nfh + 1); nxt[face_first + loop_n - 1] = face_first            # next within faces
    he_to = he_from[nxt]
    code = he_from * nv + he_to; by = np.argsort(code, kind='stable'); srt = code[by]
    if (srt[1:] == srt[:-1]).any() or (he_from == he_to).any():
        seen = set()
        for a, b in zip(he_from.tolist(), he_to.tolist()):
            if (a, b) in seen or a == b: raise ValueError('non-manifold edge %s' % ((a, b),))
            seen.add((a, b))
    rev = he_to * nv + he_from; at = np.minimum(np.searchsorted(srt, rev), max(nfh - 1, 0)); has = srt[at] == rev
    opp = np.where(has, by[at], -1)
    # boundary half-edges
    bnd = np.nonzero(~has)[0]; nhe = nfh + len(bnd); bi = np.arange(nfh, nhe)
    opp[bnd] = bi; opp = np.concatenate([opp, bnd])
    he_from, he_to = np.concatenate([he_from, he_to[bnd]]), np.concatenate([he_to, he_from[bnd]])
    he_face = np.concatenate([he_face, np.full(len(bnd), -1)])
    # boundary next: the boundary half-edge leaving the vertex this one points to
    out_b = np.full(nv, -1, np.int64); out_b[he_from[bi]] = bi; q = out_b[he_to[bi]]
    nxt = np.concatenate([nxt, np.where(q >= 0, q, bi)])
    # pair up: order so opposite = i ^ 1
    lead = np.nonzero(np.arange(nhe) < opp)[0]; old = np.stack([lead, opp[lead]], 1).ravel(); order = old
    remap = np.empty(nhe, np.int64); remap[old] = np.arange(nhe)
    E_dest = he_to[old]; E_face = he_face[old]; E_next = remap[nxt[old]]
    E_opp = np.arange(nhe) ^ 1
    v_edge = np.zeros(nv, np.int64)
    # prefer the outgoing boundary half-edge for boundary vertices
    src = E_dest[E_opp]; v_edge[src] = np.arange(nhe); k = np.nonzero(E_face < 0)[0]; v_edge[src[k]] = k
    f_edge = remap[face_first]
    # per-face normals (Newell) and world-aligned axes
    FN = np.zeros((nf, 3)); FA = np.zeros(nf)
    for n in np.unique(loop_n).tolist():
        k = np.nonzero(loop_n == n)[0]; p = verts[he_from[face_first[k][:, None] + np.arange(n)]]; q = np.roll(p, -1, axis=1)
        c = np.stack([((p[:, :, (j + 1) % 3] - q[:, :, (j + 1) % 3]) * (p[:, :, (j + 2) % 3] + q[:, :, (j + 2) % 3])).sum(1) for j in range(3)], 1)
        l = np.sqrt(np.vecdot(c, c)); ok = l > 0; FA[k] = l
        c[ok] = c[ok] / l[ok][:, None]; c[~ok] = (0.0, 0.0, 1.0); FN[k] = c
    ax_ = np.argmax(np.abs(FN), axis=1) if nf else np.zeros(0, np.int64)
    fn = list(map(tuple, FN.tolist())); fu = [((0.0, 1.0, 0.0) if a == 0 else (1.0, 0.0, 0.0)) for a in ax_.tolist()]
    fv = [((0.0, -1.0, 0.0) if a == 2 else (0.0, 0.0, -1.0)) for a in ax_.tolist()]
    custom = [False] * nf                                   # faces whose axes come from uvs or tex_axes (tangent follows U)
    if tex_axes is not None:
        for f, ta in enumerate(tex_axes):
            if ta is None: continue
            fu[f] = tuple(float(x) for x in ta[0][:3]); fv[f] = tuple(float(x) for x in ta[1][:3]); custom[f] = True
            if len(ta) > 2 and ta[2] is not None: f_shift[f] = _pair(ta[2])
            if len(ta) > 3 and ta[3] is not None: f_scale[f] = _pair(ta[3])
    if uvs is not None:
        bad0 = FIT_FALLBACKS[0]
        done = {}
        for n in (3, 4):
            k = np.nonzero(loop_n == n)[0]
            if len(k) > 3: done.update(_fit_many(verts[he_from[face_first[k][:, None] + np.arange(n)]], [uvs[f] for f in k.tolist()], [sizes[face_mats[f]] for f in k.tolist()], k.tolist()))
        for f, loop in enumerate(faces):
            if f in done: fu[f], fv[f], f_scale[f], f_shift[f] = done[f]; custom[f] = True; continue
            U, V, sc, sh = fit_face_params(verts[loop], uvs[f], sizes[face_mats[f]], normal=fn[f], default_scale=f_scale[f][0], wrap=True)
            fu[f], fv[f], f_scale[f], f_shift[f] = U, V, sc, sh; custom[f] = True
        if FIT_FALLBACKS[0] > bad0:
            import sys
            print('vmesh: %d face(s) with colinear corners or collapsed uvs kept planar axes' % (FIT_FALLBACKS[0] - bad0), file=sys.stderr)
    FU, FV = np.array(fu, float).reshape(-1, 3), np.array(fv, float).reshape(-1, 3)
    FT = FU - np.vecdot(FU, FN)[:, None] * FN; l = np.sqrt(np.vecdot(FT, FT)); ok = l > 1e-9     # the U axis in the face plane (custom faces)
    FT[ok] = FT[ok] / l[ok][:, None]; FT[~ok] = FU[~ok]
    cus = np.array(custom, bool); SC = np.array(f_scale, float).reshape(-1, 2); SH = np.array([(a or 0.0, b or 0.0) for a, b in f_shift], float).reshape(-1, 2)
    WH = np.array([sizes[m] for m in face_mats], float).reshape(-1, 2)
    tex = np.zeros((nhe, 2)); nrm_ = np.zeros((nhe, 3)); tan = np.zeros((nhe, 4))
    I = np.nonzero(E_face >= 0)[0]; F_ = E_face[I]; V_ = E_dest[I]; P_ = verts[V_]
    smoothed = vnormal is not None or smooth is not None
    if vnormal is not None: N_ = np.asarray(vnormal(verts), float)[V_]         # the surface's own normal at every vertex
    elif smooth is not None:                                  # per vertex: the faces round it (smooth normals, see the docstring)
        by = np.argsort(he_from[:nfh], kind='stable'); rf = he_face[:nfh][by]; cnt = np.bincount(he_from[:nfh], minlength=nv); st = np.cumsum(cnt) - cnt
        cs_ = math.cos(math.radians(smooth)); N_ = np.zeros((len(I), 3)); W_ = FN * FA[:, None]
        for i0 in range(0, len(I), 1 << 17):
            v = V_[i0:i0 + (1 << 17)]; f = F_[i0:i0 + (1 << 17)]; c = cnt[v]; who = np.repeat(np.arange(len(v)), c)
            h = rf[np.repeat(st[v] - (np.cumsum(c) - c), c) + np.arange(len(who))]
            k = np.vecdot(FN[h], FN[f[who]]) >= cs_; who, h = who[k], h[k]
            n_ = np.stack([np.bincount(who, W_[h, j], len(v)) for j in range(3)], 1); l = np.sqrt(np.vecdot(n_, n_)); ok = l > 1e-12
            n_[ok] = n_[ok] / l[ok][:, None]; n_[~ok] = FN[f[~ok]]; N_[i0:i0 + (1 << 17)] = n_
    else: N_ = FN[F_]
    nrm_[I] = N_
    c = cus[F_]
    if uvs is not None and nfh:                               # half-edge k ends at corner k + 1
        he_uv = np.array([tuple(q) for u in uvs for q in u], float).reshape(-1, 2)[nxt[:nfh]]
        tex[I[c]] = he_uv[order[I[c]]]
    elif c.any():
        k, f = I[c], F_[c]; p = P_[c]
        for j, A in ((0, FU), (1, FV)): tex[k, j] = ((p[:, 0] * A[f, 0] + p[:, 1] * A[f, 1] + p[:, 2] * A[f, 2]) / SC[f, j] + SH[f, j]) / WH[f, j]
    k, f = I[~c], F_[~c]; p = P_[~c]
    for j, A in ((0, FU), (1, FV)):
        t = np.vecdot(p, A[f]) / (WH[f, j] * SC[f, j]); o = (SH[f] != 0).any(1); t[o] = t[o] + SH[f[o], j] / WH[f[o], j]; tex[k, j] = t
    T_ = np.where(cus[:, None], FT, FU)
    tan[I, :3] = T_[F_]; tan[I, 3] = np.where(np.vecdot(np.cross(FN, T_), FV) < 0, -1.0, 1.0)[F_]
    if smoothed and (~c).any():                               # the tangent square to the smoothed normal
        n_ = N_[~c]; u = FU[f]; t = u - n_ * np.vecdot(u, n_)[:, None]; l = np.sqrt(np.vecdot(t, t)); ok = l > 1e-9
        t[ok] = t[ok] / l[ok][:, None]; t[~ok] = u[~ok]; tan[k, :3] = t
    w_ = [_written(face_mats[f], tuple(f_scale[f]), (f_shift[f][0] or 0.0, f_shift[f][1] or 0.0), sizes[face_mats[f]]) for f in range(nf)]
    m = Element('CDmePolygonMesh', 'meshData')
    m.attrs = [
        ['vertexEdgeIndices', T_INT + ARRAY, Packed(v_edge.astype(np.int32))],
        ['vertexDataIndices', T_INT + ARRAY, Packed(np.arange(nv, dtype=np.int32))],
        ['edgeVertexIndices', T_INT + ARRAY, Packed(E_dest.astype(np.int32))],
        ['edgeOppositeIndices', T_INT + ARRAY, Packed(E_opp.astype(np.int32))],
        ['edgeNextIndices', T_INT + ARRAY, Packed(E_next.astype(np.int32))],
        ['edgeFaceIndices', T_INT + ARRAY, Packed(E_face.astype(np.int32))],
        ['edgeDataIndices', T_INT + ARRAY, Packed(np.arange(nhe, dtype=np.int32) >> 1)],
        ['edgeVertexDataIndices', T_INT + ARRAY, Packed(np.arange(nhe, dtype=np.int32))],
        ['faceEdgeIndices', T_INT + ARRAY, Packed(f_edge.astype(np.int32))],
        ['faceDataIndices', T_INT + ARRAY, list(range(nf))],
        ['materials', T_STRING + ARRAY, mats],
        ['vertexData', T_ELEMENT, data_array(len(verts), [stream('position', T_VEC3, Packed(verts.copy()), 3)])],
        ['faceVertexData', T_ELEMENT, data_array(nhe, [stream('texcoord', T_VEC2, Packed(tex.astype(np.float32)), 1),
                                                      stream('normal', T_VEC3, Packed(nrm_), 1),
                                                      stream('tangent', T_VEC4, Packed(tan.astype(np.float32)), 1)] + paint_streams(E_dest, E_face, nhe, paint, tint))],
        ['edgeData', T_ELEMENT, data_array(nhe // 2, [stream('flags', T_INT, Packed(np.zeros(nhe // 2, np.int8)), 3)])],
        ['faceData', T_ELEMENT, data_array(nf, [
            stream('textureScale', T_VEC2, [tuple(w_[f][0]) for f in range(nf)], 0),
            stream('textureAxisU', T_VEC4, [tuple(fu[f]) + (w_[f][1][0],) for f in range(nf)], 0),
            stream('textureAxisV', T_VEC4, [tuple(fv[f]) + (w_[f][1][1],) for f in range(nf)], 0),
            stream('materialindex', T_INT, [mats.index(face_mats[f]) for f in range(nf)], 8),
            stream('flags', T_INT, [0] * nf, 3),
            stream('lightmapScaleBias', T_INT, [0] * nf, 1)])],
    ]
    sd = Element('CDmePolygonMeshSubdivisionData', '')
    sd.attrs = [['subdivisionLevels', T_INT + ARRAY, Packed(np.zeros(nhe, np.int8))], ['streams', T_ELEMENT + ARRAY, []]]
    m.attrs.append(['subdivisionData', T_ELEMENT, sd])
    return m


def _streams(mesh, part):
    arr = mesh.get(part)
    return {st.name.split(':')[0]: st.get('data') for st in (arr.get('streams') if arr is not None else [])}


def uv_mismatch(mesh, tol=1e-3, tex=None, origin=(0.0, 0.0, 0.0)):
    """faces of a CDmePolygonMesh whose stored texcoords differ from the ones Hammer would derive from the face's textureAxisU/V,
    textureScale and texture size (fractional parts compared, so whole-repeat offsets don't count) by more than tol.
    tex: optional material -> (w, h) function (default tex_size). -> sorted list of (face, largest difference).
    origin: the CMapMesh node's origin. Hammer's face parameters are in world space (vertex position + node origin): on Valve's
    Hammer-saved addon_template vmap, dev_measuregeneric01 at 128 matches on 104 of 104 faces with the origin added and on none
    without (measured offline, 19 Dec 2026). Node angles and scales are not applied (Untested for rotated or scaled nodes); our
    generators write origin 0, angles 0, scales 1. A zero or NaN scale is read as 0.25."""
    tex = tex or (true_size if TRUE_TEXSCALE else tex_size)      # the face parameters are written against the real size
    ox, oy, oz = (float(x) for x in origin)
    pos = _streams(mesh, 'vertexData')['position']
    fv_, fd = _streams(mesh, 'faceVertexData'), _streams(mesh, 'faceData')
    tc, au, av, sc = fv_['texcoord'], fd['textureAxisU'], fd['textureAxisV'], fd['textureScale']
    mi = fd.get('materialindex'); mats = mesh.get('materials') or []
    vdi = mesh.get('vertexDataIndices'); dest = mesh.get('edgeVertexIndices'); efaces = mesh.get('edgeFaceIndices')
    evd = mesh.get('edgeVertexDataIndices'); fdi = mesh.get('faceDataIndices')
    sizes = {}; worst = {}
    for h, f in enumerate(efaces):
        if f < 0: continue
        d = fdi[f] if fdi else f
        mat = mats[mi[d]] if mi is not None and mats else ''
        if mat not in sizes: sizes[mat] = tex(mat)
        q = pos[vdi[dest[h]] if vdi else dest[h]]; p = (q[0] + ox, q[1] + oy, q[2] + oz)
        U, V = au[d], av[d]
        s2 = tuple(x if abs(x) > 1e-6 and x == x else 0.25 for x in sc[d])
        c = face_texcoords([p], U[:3], V[:3], s2, (U[3], V[3]), sizes[mat])[0]
        t = tc[evd[h] if evd else h]
        err = 0.0
        for k in (0, 1):
            e = c[k] - t[k]; err = max(err, abs(e - round(e)))
        if err > worst.get(f, -1.0): worst[f] = err
    return sorted((f, e) for f, e in worst.items() if e > tol)


def paint_stream(name, data):
    st = Element('CDmePolygonMeshDataStream', name + ':0')
    st.attrs = [['standardAttributeName', T_STRING, ''], ['semanticName', T_STRING, name], ['semanticIndex', T_INT, 0],
                ['vertexBufferLocation', T_INT, 1], ['dataStateFlags', T_INT, 1], ['subdivisionBinding', T_ELEMENT, None],
                ['data', T_VEC4 + ARRAY, data]]
    return st


def paint_streams(E_dest, E_face, nhe, paint, tint):
    """Hammer's vertex paint (as Valve's own maps store it): per face-vertex VertexPaintTintColor + VertexPaintBlendParams"""
    out = []
    if paint is None and tint is None: return out
    face = np.asarray(E_face) >= 0
    dest = np.asarray(E_dest)
    if tint is None: tint = np.ones((int(dest.max()) + 1, 4))
    t = np.zeros((nhe, 4)); t[face] = np.asarray(tint)[dest[face]]
    out.append(paint_stream('VertexPaintTintColor', Packed(t.astype(np.float32))))
    if paint is not None:
        p = np.zeros((nhe, 4)); p[face] = np.asarray(paint)[dest[face]]
        out.append(paint_stream('VertexPaintBlendParams', Packed(p.astype(np.float32))))
    return out


def mesh_node(mesh, group='', attach=True, bake=True, shadows=True, visexclude=False, smoothing=40.0, physics='default', key=None):
    e = node_head('CMapMesh', key, group)
    e.attrs.append(['meshData', T_ELEMENT, mesh])
    node_tail(e, (0, 0, 0))
    e.attr('customVisGroup')[2] = group
    e.attrs += [['disableShadows', T_INT, 0 if shadows else 1], ['bakelighting', T_BOOL, 1 if bake else 0], ['cubeMapName', T_STRING, ''],
                ['emissiveLightingEnabled', T_BOOL, 0], ['emissiveLightingBoost', T_FLOAT, 1.0], ['lightingDummy', T_BOOL, 0],
                ['visexclude', T_BOOL, 1 if visexclude else 0], ['disablemerging', T_BOOL, 0], ['renderwithdynamic', T_BOOL, 0],
                ['renderToCubemaps', T_BOOL, 1], ['keep_vertices', T_BOOL, 0], ['fademindist', T_FLOAT, -1.0], ['fademaxdist', T_FLOAT, 0.0],
                ['disableHeightDisplacement', T_BOOL, 0], ['smoothingAngle', T_FLOAT, smoothing],
                ['tintColor', T_COLOR, (255, 255, 255, 255)], ['renderAmt', T_INT, 255], ['physicsType', T_STRING, physics],
                ['physicsCollisionProperty', T_STRING, ''], ['physicsGroup', T_STRING, ''], ['physicsInteractsAs', T_STRING, ''],
                ['physicsInteractsWith', T_STRING, ''], ['physicsInteractsExclude', T_STRING, ''],
                ['physicsSimplificationOverride', T_BOOL, 0], ['physicsSimplificationError', T_FLOAT, 0.0]]
    if attach: vmaplib.new_children.append(e)
    return e


def box_mesh(x0, y0, z0, x1, y1, z1, mats, inward=False):
    """closed box; mats: single material or dict(top, bottom, side)"""
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    faces = [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [2, 3, 7, 6], [1, 2, 6, 5], [3, 0, 4, 7]]
    if inward: faces = [f[::-1] for f in faces]
    if isinstance(mats, str): fm = [mats] * 6
    else: fm = [mats.get('bottom', mats['side']), mats.get('top', mats['side'])] + [mats['side']] * 4
    return polymesh_open(v, faces, fm, scale=0.25)


def oriented_box_mesh(center, half, R, mats):
    c = np.asarray(center, float); h = np.asarray(half, float); R = np.asarray(R, float)
    v = []
    for z in (-1, 1):
        for (x, y) in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            v.append(c + R @ (np.array([x, y, z]) * h))
    faces = [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [2, 3, 7, 6], [1, 2, 6, 5], [3, 0, 4, 7]]
    fm = [mats] * 6 if isinstance(mats, str) else mats
    return polymesh_open(v, faces, fm, scale=0.25)


def grid_sheet(X, Y, Z, face_mat, valid=None, vert_attr=None):
    """heightfield sheet over a regular grid (nx+1, ny+1); valid: (nx, ny) bool cell mask; face_mat(i,j)->material"""
    nx, ny = X.shape[0] - 1, X.shape[1] - 1
    if valid is None: valid = np.ones((nx, ny), bool)
    used = np.zeros((nx + 1, ny + 1), bool)
    ci, cj = np.nonzero(valid)
    for di in (0, 1):
        for dj in (0, 1): used[ci + di, cj + dj] = True
    idx = -np.ones((nx + 1, ny + 1), np.int64)
    idx[used] = np.arange(used.sum())
    verts = np.stack([X[used], Y[used], Z[used]], 1)
    extra = None
    if vert_attr is not None: extra = [a[used] for a in vert_attr]
    faces = []; mats = []
    for i, j in zip(ci, cj):
        a, b, c, d = idx[i, j], idx[i + 1, j], idx[i + 1, j + 1], idx[i, j + 1]
        faces.append([a, b, c, d]); mats.append(face_mat(i, j))
    if vert_attr is not None: return verts, faces, mats, extra
    return verts, faces, mats
