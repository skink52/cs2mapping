"""Hammer CMapMesh writer supporting open meshes (boundary half-edges with face -1, as Valve's own maps use)."""
import math
import numpy as np
from dmx import Element, T_ELEMENT, T_INT, T_FLOAT, T_BOOL, T_STRING, T_COLOR, T_VEC2, T_VEC3, T_VEC4, T_UINT64, ARRAY
import vmaplib
from vmaplib import stream, data_array, node_head, node_tail

TEX_SIZE = {}   # material -> (w, h) pixels; explicit entries win, otherwise tex_size() asks create/texsize.py (fallback 1024)
FIT_FALLBACKS = [0]   # faces fit_face_params could not solve (colinear corners or a collapsed uv layout) and gave planar axes


def tex_size(mat):
    """(w, h) pixels for a material: TEX_SIZE first, then texsize.size (the addon's source image, the compiled vtex_c header, the
    tool-material table), else 1024 x 1024 as before. texsize is optional, so project copies of this file without it still work."""
    if mat in TEX_SIZE: return TEX_SIZE[mat]
    try:
        import texsize
    except ImportError:
        return (1024, 1024)
    return texsize.size(mat, vmaplib.OUT or None, fallback=(1024, 1024))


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
    he_from, he_to, he_face = [], [], []
    key = {}
    face_first = []
    for f, loop in enumerate(faces):
        face_first.append(len(he_to))
        n = len(loop)
        for k in range(n):
            a, b = loop[k], loop[(k + 1) % n]
            if (a, b) in key: raise ValueError('non-manifold edge %s' % ((a, b),))
            key[(a, b)] = len(he_to)
            he_from.append(a); he_to.append(b); he_face.append(f)
    nfh = len(he_to)
    # next within faces
    nxt = [0] * nfh
    for f, loop in enumerate(faces):
        s = face_first[f]; n = len(loop)
        for k in range(n): nxt[s + k] = s + (k + 1) % n
    # boundary half-edges
    for (a, b), i in list(key.items()):
        if (b, a) not in key:
            key[(b, a)] = len(he_to)
            he_from.append(b); he_to.append(a); he_face.append(-1); nxt.append(-1)
    nhe = len(he_to)
    # boundary next: the boundary half-edge leaving the vertex this one points to
    out_b = {}
    for i in range(nfh, nhe): out_b[he_from[i]] = i
    for i in range(nfh, nhe):
        nxt[i] = out_b.get(he_to[i], i)
    # pair up: order so opposite = i ^ 1
    order = []; done = set()
    for i in range(nhe):
        if i in done: continue
        j = key[(he_to[i], he_from[i])]
        order += [i, j]; done |= {i, j}
    remap = np.empty(nhe, np.int64); remap[np.array(order)] = np.arange(nhe)
    E_dest = np.empty(nhe, np.int64); E_face = np.empty(nhe, np.int64); E_next = np.empty(nhe, np.int64)
    old = np.array(order)
    E_dest[:] = np.array(he_to)[old]; E_face[:] = np.array(he_face)[old]; E_next[:] = remap[np.array(nxt)[old]]
    E_opp = np.arange(nhe) ^ 1
    v_edge = np.zeros(len(verts), np.int64)
    # prefer the outgoing boundary half-edge for boundary vertices
    src = E_dest[E_opp]
    for i in range(nhe):
        v_edge[src[i]] = i
    for i in range(nhe):
        if E_face[i] < 0: v_edge[src[i]] = i
    f_edge = [int(remap[face_first[f]]) for f in range(len(faces))]
    # per-face normals (Newell) and world-aligned axes
    fn, fu, fv, fa = [], [], [], []
    for loop in faces:
        nrm = _newell(verts[loop])
        l = np.linalg.norm(nrm); nrm = nrm / l if l > 0 else np.array([0, 0, 1.0])
        u, v = planar_axes(nrm)
        fn.append(tuple(nrm)); fu.append(u); fv.append(v); fa.append(l)
    custom = [False] * nf                                   # faces whose axes come from uvs or tex_axes (tangent follows U)
    if tex_axes is not None:
        for f, ta in enumerate(tex_axes):
            if ta is None: continue
            fu[f] = tuple(float(x) for x in ta[0][:3]); fv[f] = tuple(float(x) for x in ta[1][:3]); custom[f] = True
            if len(ta) > 2 and ta[2] is not None: f_shift[f] = _pair(ta[2])
            if len(ta) > 3 and ta[3] is not None: f_scale[f] = _pair(ta[3])
    if uvs is not None:
        bad0 = FIT_FALLBACKS[0]
        for f, loop in enumerate(faces):
            U, V, sc, sh = fit_face_params(verts[loop], uvs[f], sizes[face_mats[f]], normal=fn[f], default_scale=f_scale[f][0], wrap=True)
            fu[f], fv[f], f_scale[f], f_shift[f] = U, V, sc, sh; custom[f] = True
        if FIT_FALLBACKS[0] > bad0:
            import sys
            print('vmesh: %d face(s) with colinear corners or collapsed uvs kept planar axes' % (FIT_FALLBACKS[0] - bad0), file=sys.stderr)
    ftan = [None] * nf                                      # the U axis in the face plane, per custom face
    for f in range(nf):
        if not custom[f]: continue
        tv = np.array(fu[f]) - np.dot(fu[f], fn[f]) * np.array(fn[f]); l = np.linalg.norm(tv)
        ftan[f] = tuple(tv / l) if l > 1e-9 else fu[f]
    tex = np.zeros((nhe, 2)); nrm_ = np.zeros((nhe, 3)); tan = np.zeros((nhe, 4))
    vsm = None
    if vnormal is not None:                                 # the surface's own normal at every vertex
        VN = np.asarray(vnormal(verts), float)
        def vsm(v, f): return VN[v]
    elif smooth is not None:                                  # per vertex: the faces round it (smooth normals, see the docstring)
        cs_ = math.cos(math.radians(smooth)); FN = np.array(fn); FA = np.array(fa)
        round_ = [[] for _ in range(len(verts))]
        for f, loop in enumerate(faces):
            for v in loop: round_[v].append(f)
        def vsm(v, f):
            g = [h for h in round_[v] if np.dot(FN[h], FN[f]) >= cs_]
            n_ = (FN[g] * FA[g][:, None]).sum(0); l_ = np.linalg.norm(n_)
            return n_ / l_ if l_ > 1e-12 else FN[f]
    if uvs is not None:
        he_uv = np.zeros((nfh, 2))
        for f, loop in enumerate(faces):
            n = len(loop)
            for k in range(n): he_uv[face_first[f] + k] = uvs[f][(k + 1) % n]       # half-edge k ends at corner k + 1
    for i in range(nhe):
        f = E_face[i]
        if f < 0: continue
        p = verts[E_dest[i]]
        tw, th = sizes[face_mats[f]]
        nrm_[i] = fn[f] if vsm is None else vsm(E_dest[i], f)
        if custom[f]:
            if uvs is not None: tex[i] = he_uv[order[i]]
            else: tex[i] = face_texcoords([p], fu[f], fv[f], f_scale[f], f_shift[f], (tw, th))[0]
            w = -1.0 if np.dot(np.cross(fn[f], ftan[f]), fv[f]) < 0 else 1.0
            tan[i] = tuple(ftan[f]) + (w,)
            continue
        (su, sv), (ou, ov) = f_scale[f], f_shift[f]
        tex[i] = (np.dot(p, fu[f]) / (tw * su), np.dot(p, fv[f]) / (th * sv))
        if ou or ov: tex[i] += (ou / tw, ov / th)
        w = -1.0 if np.dot(np.cross(fn[f], fu[f]), fv[f]) < 0 else 1.0
        if vsm is None: tan[i] = fu[f] + (w,)
        else:                                               # the tangent square to the smoothed normal
            tu = np.array(fu[f]) - nrm_[i] * np.dot(fu[f], nrm_[i]); l_ = np.linalg.norm(tu)
            tan[i] = tuple(tu / l_ if l_ > 1e-9 else fu[f]) + (w,)
    m = Element('CDmePolygonMesh', 'meshData')
    m.attrs = [
        ['vertexEdgeIndices', T_INT + ARRAY, v_edge.tolist()],
        ['vertexDataIndices', T_INT + ARRAY, list(range(len(verts)))],
        ['edgeVertexIndices', T_INT + ARRAY, E_dest.tolist()],
        ['edgeOppositeIndices', T_INT + ARRAY, E_opp.tolist()],
        ['edgeNextIndices', T_INT + ARRAY, E_next.tolist()],
        ['edgeFaceIndices', T_INT + ARRAY, E_face.tolist()],
        ['edgeDataIndices', T_INT + ARRAY, (np.arange(nhe) >> 1).tolist()],
        ['edgeVertexDataIndices', T_INT + ARRAY, list(range(nhe))],
        ['faceEdgeIndices', T_INT + ARRAY, f_edge],
        ['faceDataIndices', T_INT + ARRAY, list(range(nf))],
        ['materials', T_STRING + ARRAY, mats],
        ['vertexData', T_ELEMENT, data_array(len(verts), [stream('position', T_VEC3, [tuple(map(float, v)) for v in verts], 3)])],
        ['faceVertexData', T_ELEMENT, data_array(nhe, [stream('texcoord', T_VEC2, [tuple(t) for t in tex], 1),
                                                      stream('normal', T_VEC3, [tuple(t) for t in nrm_], 1),
                                                      stream('tangent', T_VEC4, [tuple(t) for t in tan], 1)] + paint_streams(E_dest, E_face, nhe, paint, tint))],
        ['edgeData', T_ELEMENT, data_array(nhe // 2, [stream('flags', T_INT, [0] * (nhe // 2), 3)])],
        ['faceData', T_ELEMENT, data_array(nf, [
            stream('textureScale', T_VEC2, f_scale, 0),
            stream('textureAxisU', T_VEC4, [tuple(fu[f]) + (f_shift[f][0] or 0.0,) for f in range(nf)], 0),
            stream('textureAxisV', T_VEC4, [tuple(fv[f]) + (f_shift[f][1] or 0.0,) for f in range(nf)], 0),
            stream('materialindex', T_INT, [mats.index(face_mats[f]) for f in range(nf)], 8),
            stream('flags', T_INT, [0] * nf, 3),
            stream('lightmapScaleBias', T_INT, [0] * nf, 1)])],
    ]
    sd = Element('CDmePolygonMeshSubdivisionData', '')
    sd.attrs = [['subdivisionLevels', T_INT + ARRAY, [0] * nhe], ['streams', T_ELEMENT + ARRAY, []]]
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
    tex = tex or tex_size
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
    out.append(paint_stream('VertexPaintTintColor', [tuple(map(float, v)) for v in t]))
    if paint is not None:
        p = np.zeros((nhe, 4)); p[face] = np.asarray(paint)[dest[face]]
        out.append(paint_stream('VertexPaintBlendParams', [tuple(map(float, v)) for v in p]))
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
