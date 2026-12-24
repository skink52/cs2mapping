"""Collision hulls for a prop: fits convex hulls to its drawn mesh, and checks the hulls a model already has against that mesh.
For makers of static props whose players stop in open air, walk through walls or shoot through solid-looking parts.

usage: python hull_fit.py check <model.vmdl> [...] [--strict] [--json out.json]
       python hull_fit.py check <mesh.smd> --hulls <hull.smd> [...]
       python hull_fit.py fit <model.vmdl> [...] [--tol 4] [--max 64] [--write] [--force]
       python hull_fit.py fit <mesh.smd> [--write --out <folder> --rel models/props/crate] [--surface wood]
       python hull_fit.py --selftest                                               (no CS2, no game files; under a minute)
Both: --ground z (default: the lowest drawn point; nothing under it is fitted or checked), --skip REGEX (materials without collision;
default SKIP: leaves, grass, nets, decals; what was left out is printed), --addon <content root> (default: found from the vmdl).
A fault: over 4.5 u beyond the tolerance, 1 % not covered, 2 % shots passing, 10 % stopped in air, any floating hull, crumb or lump.
check --strict exits 1 on a fault; a usage or read error exits 2; else 0.

check prints both directions, with places in model units:
  hull in air      reachable air further than the tolerance from anything drawn, inside a hull: a player stops in open air
  not covered      share of the drawn surface more than 2 u outside every hull, and the box round its largest part
  shots            seeded rays from outside: share that goes over 8 u into the model with no hull in the way (pass), share of those
                   aimed at the hulls that a hull stops in air (stop in air: also counts windows too narrow for a player)
  floating hull    nothing drawn within the tolerance of it                  buried hull: the same, but inside closed geometry (harmless)
  crumb            a flat hull, or one under 1 u3                            lump: several closed pieces in one SingleHull file; CS2
                   builds ONE hull round them all, and that is what is measured here
"Reachable" = where a ball of radius 12 u (a player is 16 u half wide) gets to from outside: doorways, the inside of a hut and the space
between table legs stay open; a sealed box may be solid. The tolerance is --tol up to 96 u over the ground, at least 8 u up to 140 u
and 12 u above. The grid is 2 u, so printed depths are +-2 u, and a fitted hull can really stand up to about 4 u further out than the
tolerance (measured: 3.2 u, inside a hut); models over about 700 x 700 x 200 u get a coarser one (printed).

fit writes nothing without --write. With it: one SMD per piece (<model>_fit<k>.smd), the vmdl's PhysicsShapeList replaced, the text from
before the first write kept as <model>.vmdl.bak if it had hulls (old hull files stay), then read back. Hulls without a fault, or no worse than the
fit, are kept unless --force. Refused, and given no verdict by check: hulls on bones, box / sphere / capsule shapes and shapes made from the
drawn mesh, PhysicsMeshFile, hull files with an offset, mesh files moved or turned on import. A named hull file that is missing is an error.
A fit takes seconds to about a minute (a hut turned 30 degrees: 25 s of one core).
build_prop.py calls fit_model() for a spec with hulls='fit'; that call writes. From a script:
  import hull_fit as H;  T = H.as_tris(mesh)      a geo.Mesh, a primitives shape, (V, F) or an (n, 3, 3) array
  sets, field = H.fit(T);  report = H.measure(T, sets)      sets = [points of one hull]; modelio.write_hull_smd writes them
Does not apply a scale modifier of the whole model (sizes are the files'), nor read .fbx / .dmx / .obj
meshes. Stairs and rails a player should glide over: autoclip.py. Placed props in a map: check_play.py.

Checked: Unit tested (the self test: known shapes, write and read back) and run on props built with build_prop.py's generators (a sandbag
wall, a shelter, a wrecked gun). No output of this file has been compiled or seen in CS2; whether many hulls on one prop cost frames, and
whether CS2 limits the vertices of one hull (the most is printed), was not measured.
AI-generated code for skink52's cs2mapping. Licence: PolyForm Noncommercial 1.0.0 (see LICENSE).
"""
import os, re, sys, json, argparse
from collections import Counter
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

TOL, MAX_HULLS = 4.0, 64
TOL_MID, TOL_HIGH = 8.0, 12.0             # tolerance where only a jump reaches / out of reach on foot
BODY_Z, TOUCH_Z = 96.0, 140.0             # heights over the ground where those two start
REACH_R, VOX, MAX_VOXELS = 12.0, 2.0, 12e6
MIN_CELL, MIN_VOLUME = 6.0, 1.0           # smallest piece that is split again (u); smallest hull kept (u3)
NOISE_VOX = 2                             # forbidden voxels a piece may hold and still pass (sampling noise)
COVER_U, PASS_U = 2.0, 8.0
AIR_LIMIT, OPEN_LIMIT, PASS_LIMIT, STOP_LIMIT = 4.5, 0.01, 0.02, 0.10      # faults: u over the tolerance, then shares
SKIP = r'(?<![a-z])(leaf|leaves|foliage|grass|fern|fronds?|vines?|net|netting|decals?|smoke|cobwebs?)(?![a-z])'
OTHER_SHAPES = re.compile(r'_class\s*=\s*"(Physics(?!ShapeList"|HullFile"|MeshFile")\w+)"')      # inside the PhysicsShapeList


class HullError(Exception): pass


# ---------------------------------------------------------------- reading
def as_tris(mesh):
    """(n, 3, 3) triangles of a geo.Mesh, a primitives shape (verts, faces, mats), (V, F) or an array of triangles"""
    if hasattr(mesh, 'V'): return np.asarray(mesh.V, float)[np.asarray(mesh.F, int)].reshape(-1, 3, 3)
    if isinstance(mesh, np.ndarray): return mesh.astype(float).reshape(-1, 3, 3)
    import geo, primitives
    V = np.asarray(mesh[0], float); out = []
    for f in mesh[1]:
        f = [int(i) for i in f]
        if len(f) == 3: out.append(V[f]); continue
        n = np.asarray(primitives.newell(V, f)); ax = int(np.abs(n).argmax())           # flat view along the main axis, wound ccw
        uv = [i for i in range(3) if i != ax]
        if (n[ax] < 0) != (ax == 1): f = f[::-1]
        out += [V[[f[a], f[b], f[c]]] for a, b, c in geo.ear_clip([tuple(p) for p in V[f][:, uv]])]
    return np.array(out, float).reshape(-1, 3, 3)


def read_smd(path, skip=None, scale=1.0):
    """-> (triangles (n, 3, 3) in model space, Counter of skipped material names). The SMD holds (y, -x, z), see modelio.write_smd"""
    try: L = open(path, encoding='utf-8', errors='replace').read().splitlines()
    except OSError as e: raise HullError('%s: %s' % (path, e.strerror))
    L = [l.strip() for l in L]
    if 'triangles' not in L: raise HullError('%s: no triangles block (not a mesh SMD)' % path)
    i = L.index('triangles') + 1; T = []; left = Counter()
    while i < len(L) and L[i] != 'end':
        if skip and skip(L[i]): left[L[i]] += 1; i += 4; continue
        try: T.append([(-float(q[2]), float(q[1]), float(q[3])) for q in (L[i + k].split() for k in (1, 2, 3))])
        except (IndexError, ValueError): raise HullError('%s line %d: broken triangle' % (path, i + 1))
        i += 4
    return np.array(T, float).reshape(-1, 3, 3) * scale, left


def content_root(vmdl, rel_files):
    """the folder the vmdl's file names are relative to: the first parent that holds one of them"""
    d = os.path.dirname(os.path.abspath(vmdl))
    while True:
        if any(os.path.isfile(os.path.join(d, f)) for f in rel_files): return d
        up = os.path.dirname(d)
        if up == d: raise HullError('%s: none of its mesh files found in a parent folder; give --addon' % vmdl)
        d = up


def _plain(t):
    """vmdl text with its comments blanked out, every other character where it was"""
    return re.sub(r'"(?:[^"\\]|\\.)*"|//[^\n]*|/\*.*?\*/', lambda m: m.group() if m.group()[0] == '"' else re.sub(r'[^\r\n]', ' ', m.group()), t, flags=re.S)


def _nodes(t, classes):
    """[(class, text up to the next _class)]"""
    out = []
    for m in re.finditer(r'_class\s*=\s*"(%s)"' % '|'.join(classes), t):
        n = t.find('_class', m.end()); out.append((m.group(1), t[m.end(): n if n > 0 else len(t)]))
    return out


def _val(blk, key, default=''):
    m = re.search(r'\b%s\s*=\s*("([^"]*)"|\[([^\]]*)\]|[^\s,]+)' % key, blk)
    return default if not m else next(g for g in (m.group(2), m.group(3), m.group(1)) if g is not None)


def _nonzero(blk, key):
    return any(abs(float(v)) > 1e-6 for v in re.findall(r'-?\d+\.?\d*(?:[eE][-+]?\d+)?', _val(blk, key)))


class Model:
    """a .vmdl's nearest-LOD render triangles (T) and its physics as CS2 builds it: hulls = [(name, points)]"""
    def __init__(self, vmdl, addon=None, skip=SKIP):
        self.vmdl = vmdl
        try: self.text = open(vmdl, encoding='utf-8', newline='').read()
        except OSError as e: raise HullError('%s: %s' % (vmdl, e.strerror))
        except UnicodeDecodeError: raise HullError('%s: not UTF-8 text' % vmdl)
        t = _plain(self.text); drawn = _nodes(t, ['RenderMeshFile'])
        rend = [(_val(b, 'name'), _val(b, 'filename'), float(_val(b, 'import_scale', '1'))) for _, b in drawn]
        phys = _nodes(t, ['PhysicsHullFile', 'PhysicsMeshFile'])
        if not rend: raise HullError('%s: no RenderMeshFile' % vmdl)
        self.addon = addon or content_root(vmdl, [f for _, f, _ in rend])
        low = {n for n, _, _ in rend if re.search(r'_lod[1-9]\d*$', n)}
        lods = [(float(_val(b, 'switch_threshold', '0')), set(re.findall(r'"([^"]+)"', b.split('switch_threshold')[0]))) for _, b in _nodes(t, ['LODGroup'])]
        if len(lods) > 1:                                               # the groups say which meshes are drawn up close
            near = min(lods, key=lambda g: g[0])[1]; low = set().union(*(g[1] for g in lods)) - near
        rx = re.compile(skip, re.I) if skip else None
        two = {os.path.splitext(a)[0] for a, b in re.findall(r'from\s*=\s*"([^"]+)"\s*to\s*=\s*"([^"]+)"', t) if rx and rx.search(os.path.basename(b))}
        drop = (lambda m: bool(rx.search(m)) or os.path.splitext(m)[0] in two) if rx else None
        self.skipped = Counter(); Ts = []
        for n, f, s in rend:
            if n in low: continue
            T, left = self._smd(f, s, drop); Ts.append(T); self.skipped += left
        self.T = np.concatenate(Ts) if Ts else np.zeros((0, 3, 3))
        if not len(self.T): raise HullError('%s: no drawn triangles left to check (skipped: %s)' % (vmdl, dict(self.skipped) or 'none'))
        self.hulls = []; self.notes = []; self.keep = []; self.has_physics = bool(phys)
        surf = [_val(b, 'surface_prop') for _, b in phys]
        self.surface = surf[0] if surf and surf[0] else 'default'
        if len(set(surf)) > 1: self.notes.append('several surface_props (%s): a fit gives every hull "%s"' % (', '.join(sorted(set(surf))), self.surface))
        sp = _block(t, 'PhysicsShapeList'); others = sorted(set(OTHER_SHAPES.findall(t[slice(*sp)] if sp else '')))
        if others: self.keep.append('has %s, not read here' % ', '.join(others))
        if any(_nonzero(b, k) for _, b in drawn + phys for k in ('import_translation', 'import_rotation')):
            self.keep.append('a mesh file moved or turned on import, not applied here')
        for cls, b in phys:
            if _val(b, 'parent_bone'): self.keep.append('a hull on bone "%s"' % _val(b, 'parent_bone'))
            if _nonzero(b, 'offset_origin') or _nonzero(b, 'offset_angles'): self.keep.append('a hull file with an offset, not applied here')
            f = _val(b, 'filename'); T, _ = self._smd(f, float(_val(b, 'import_scale', '1')))
            nm = _val(b, 'name') or os.path.basename(f)
            if cls == 'PhysicsMeshFile': self.keep.append('PhysicsMeshFile %s (follows its triangles), not measured' % nm)
            elif not len(T): self.notes.append('%s: empty hull file' % nm)
            elif _val(b, 'import_mode', 'SingleHull') == 'SingleHull':
                k = len(closed_runs(T))
                if k > 1: self.notes.append('lump: %s holds %d closed pieces in one SingleHull file' % (nm, k))
                self.hulls.append((nm, T.reshape(-1, 3)))
            else: self.hulls += [('%s#%d' % (nm, k), P) for k, P in enumerate(connected(T))]
        self.keep = sorted(set(self.keep))

    def _smd(self, rel, scale, skip=None):
        if not rel.lower().endswith('.smd'): raise HullError('%s: %s is not an SMD' % (self.vmdl, rel or 'a mesh without a filename'))
        return read_smd(os.path.join(self.addon, rel), skip, scale)


def connected(T):
    """[points of each piece joined by shared corners] (import_mode HullPerElement)"""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    _, inv = np.unique(np.round(T.reshape(-1, 3), 2), axis=0, return_inverse=True); f = inv.reshape(-1, 3); n = f.max() + 1
    i = np.concatenate([f[:, 0], f[:, 1]]); j = np.concatenate([f[:, 1], f[:, 2]])
    _, lab = connected_components(coo_matrix((np.ones(len(i)), (i, j)), (n, n)), directed=False)
    return [T[lab[f[:, 0]] == k].reshape(-1, 3) for k in np.unique(lab[f[:, 0]])]


def closed_runs(T):
    """triangles in file order -> [closed surfaces]: a run ends where every edge has its partner. Hull writers put one closed piece after
    another; touching pieces share corners, so connected() would join them"""
    out = []; odd = set(); s = 0
    for i, t in enumerate(np.round(T, 2)):
        c = [tuple(p) for p in t]
        for a, b in ((0, 1), (1, 2), (2, 0)): odd ^= {frozenset((c[a], c[b]))}
        if not odd: out.append(T[s:i + 1]); s = i + 1
    if s < len(T): out.append(T[s:])
    return out


# ---------------------------------------------------------------- geometry
def sample_tris(T, step=1.0, areas=False):
    """points on every triangle, neighbours at most `step` apart along its longest edge and across it, edges and corners included;
    areas=True: (points, the surface each stands for)"""
    if not len(T): return (np.zeros((0, 3)), np.zeros(0)) if areas else np.zeros((0, 3))
    E = np.stack([np.linalg.norm(T[:, (k + 1) % 3] - T[:, k], axis=1) for k in range(3)], 1); k0 = E.argmax(1); r = np.arange(len(T))
    A, B, C = T[r, k0], T[r, (k0 + 1) % 3], T[r, (k0 + 2) % 3]; L = E[r, k0]
    h = np.linalg.norm(np.cross(B - A, C - A), axis=1) / np.maximum(L, 1e-9)
    sizes = np.unique(np.round(1.25 ** np.arange(60)).astype(int))                        # few distinct counts: one array job each
    up = lambda x: sizes[np.minimum(np.searchsorted(sizes, np.ceil(x / step - 1e-9)), len(sizes) - 1)]
    nu, nv = up(L), up(h); out = []; W = []
    for u, v in np.unique(np.stack([nu, nv], 1), axis=0):
        m = (nu == u) & (nv == v); s = np.linspace(0, 1, u + 1)[None, None, :, None]; w = np.linspace(0, 1, v + 1)[None, :, None, None]
        a, b, c = (X[m][:, None, None] for X in (A, B, C)); p = a + (c - a) * w; q = b + (c - b) * w
        out.append((p + (q - p) * s).reshape(-1, 3)); f = np.broadcast_to(1 - w[0, :, :, 0], (v + 1, u + 1)).ravel() + 1e-9      # rows shrink to the apex
        W.append(((L * h / 2)[m][:, None] * f / f.sum()).ravel())
    return (np.concatenate(out), np.concatenate(W)) if areas else np.concatenate(out)


def hull_eq(P):
    """(vertices, unique planes (k, 4)) of the convex hull; flat input is thickened to 1.5 u (a plane is no solid). None if impossible"""
    from scipy.spatial import ConvexHull, QhullError
    P = np.asarray(P, float).reshape(-1, 3)
    if len(P) < 3: return None
    n = np.linalg.svd(P - P.mean(0), full_matrices=False)[2][-1]
    if np.ptp(P @ n) < 1.5: d = 0.75 - np.ptp(P @ n) / 2; P = np.concatenate([P + d * n, P - d * n])
    try: h = ConvexHull(P)
    except QhullError:
        try: h = ConvexHull(P, qhull_options='QJ')
        except QhullError: return None
    return P[h.vertices], np.unique(np.round(h.equations, 5), axis=0)


def hull_volume(P):
    from scipy.spatial import ConvexHull, QhullError
    try: return float(ConvexHull(np.asarray(P, float)).volume)
    except (QhullError, ValueError): return 0.0


def inside(eq, X, margin=0.0):
    """which points lie inside the hull by at least `margin` (negative: up to that far outside)"""
    idx = np.arange(len(X))
    for e in eq:
        if not len(idx): break
        idx = idx[X[idx] @ e[:3] + e[3] <= -margin]
    out = np.zeros(len(X), bool); out[idx] = True
    return out


def tolerance(z, tol):
    """how far a hull may reach into the air, by height over the ground"""
    return np.where(z <= BODY_Z, tol, np.where(z <= TOUCH_Z, max(tol, TOL_MID), max(tol, TOL_HIGH)))


class Field:
    """voxel grid round a model: D = distance to the drawn surface, forbid = air a player reaches that is further off than the tolerance"""
    def __init__(self, T, ground, tol=TOL, cover=None, vox=VOX):
        from scipy import ndimage
        c = T.reshape(-1, 3) if cover is None else np.concatenate([T.reshape(-1, 3), cover]); lo, hi = c.min(0), c.max(0)
        lo[2] = min(lo[2], ground)
        while np.prod((hi - lo + 2 * REACH_R) / vox + 7) > MAX_VOXELS: vox *= 1.25
        self.vox, self.ground, self.tol = vox, ground, max(tol, 2 * vox if vox > VOX else tol)
        self.lo = lo - REACH_R - 3 * vox; self.dims = np.ceil((hi + REACH_R + 3 * vox - self.lo) / vox).astype(int) + 1
        surf = np.zeros(self.dims, bool); surf[tuple(self.index(sample_tris(T, vox / 2)).T)] = True
        z = self.lo[2] + (np.arange(self.dims[2]) + 0.5) * vox
        self.D = D = ndimage.distance_transform_edt(~surf) * vox
        air = ~surf; air[:, :, z < ground] = False
        lab, _ = ndimage.label(air & (D >= REACH_R))
        edge = np.unique(np.concatenate([a.ravel() for a in (lab[0], lab[-1], lab[:, 0], lab[:, -1], lab[:, :, -1])]))
        self.reach = air & (ndimage.distance_transform_edt(~np.isin(lab, edge[edge > 0])) * vox <= REACH_R)
        self.forbid = self.reach & (D > tolerance(z - ground, self.tol))

    def index(self, X): return np.floor((X - self.lo) / self.vox).astype(int)

    def bad(self, eq, lo, hi, margin, limit=None):
        """forbidden voxel centres inside a hull with bounds lo..hi -> (points, their distance to the drawn surface); None as soon as
        one in 16 of them shows more than `limit`"""
        m = max(0.0, -margin); a = np.clip(self.index(np.asarray(lo) - m), 0, self.dims); b = np.clip(self.index(np.asarray(hi) + m) + 1, 0, self.dims)
        I = np.argwhere(self.forbid[a[0]:b[0], a[1]:b[1], a[2]:b[2]]) + a
        X = self.lo + (I + 0.5) * self.vox
        if limit is not None and inside(eq, X[::16], margin).sum() > limit: return None
        m = inside(eq, X, margin); I = I[m]
        return X[m], self.D[I[:, 0], I[:, 1], I[:, 2]]


# ---------------------------------------------------------------- fitting
def _piece(P, field, limit=None):
    h = hull_eq(P)
    if h is None: return None
    b = field.bad(h[1], h[0].min(0), h[0].max(0), -0.6 * field.vox, limit)        # P are voxel centres: the surface reaches half a voxel further
    if b is None: return None
    X, d = b
    return dict(P=P, V=h[0], air=X, bad=len(X), worst=float(d.max()) if len(d) else 0.0, lo=P.min(0), hi=P.max(0))


def clusters(P, vox):
    """connected parts of a point set, on a grid of `vox`"""
    from scipy import ndimage
    I = np.floor((P - P.min(0)) / vox).astype(int); g = np.zeros(I.max(0) + 1, bool); g[tuple(I.T)] = True
    lab, n = ndimage.label(g, structure=np.ones((3, 3, 3))); l = lab[tuple(I.T)]
    return [P[l == k] for k in range(1, n + 1)]


def _split(pc, field):
    """the axis cut that leaves the least forbidden air in the two halves; tried at the median and round the air the hull holds"""
    P = pc['P']; best = None; X = pc['air']
    for ax in range(3):
        if np.ptp(P[:, ax]) < MIN_CELL: continue
        for c in {float(np.median(P[:, ax])), float(np.median(X[:, ax])), float(X[:, ax].min()) - field.vox / 2, float(X[:, ax].max()) + field.vox / 2}:
            m = P[:, ax] <= c
            if m.sum() < 3 or (~m).sum() < 3: continue
            ks = [_piece(P[m], field), _piece(P[~m], field)]
            if None in ks: continue
            score = (sum(k['bad'] for k in ks), abs(int(m.sum()) * 2 - len(P)))
            if best is None or score < best[0]: best = (score, m)
    if best is None: return None
    return [_piece(R, field) for Q in (P[best[1]], P[~best[1]]) for R in clusters(Q, field.vox)]


def _join(a, b, field, limit=None):
    m = _piece(np.concatenate([a['V'], b['V']]), field, limit)
    if m is not None: m['P'] = np.concatenate([a['P'], b['P']]); m['lo'] = m['P'].min(0); m['hi'] = m['P'].max(0)
    return m


def _merge(pieces, field):
    """neighbours whose joint hull holds no more forbidden air than they did become one"""
    i = 0; seen = {}; pieces = sorted(pieces, key=lambda p: np.prod(np.ptp(p['P'], 0) + 1))
    while i < len(pieces):
        a = pieces[i]; mid = (a['lo'] + a['hi']) / 2
        near = [b for b in pieces if b is not a and (a['lo'] <= b['hi'] + field.vox).all() and (b['lo'] <= a['hi'] + field.vox).all()]
        for b in sorted(near, key=lambda b: np.linalg.norm((b['lo'] + b['hi']) / 2 - mid))[:8]:
            if (id(a), id(b)) in seen: continue
            seen[id(a), id(b)] = seen[id(b), id(a)] = (a, b)               # holds both, so their ids stay theirs
            most = max(a['bad'], b['bad'], NOISE_VOX); m = _join(a, b, field, most)
            if m is not None and m['bad'] <= most and m['worst'] <= max(a['worst'], b['worst'], field.tol + field.vox):
                pieces = [p for p in pieces if p is not a and p is not b] + [m]; break
        else: i += 1; continue
        pieces.sort(key=lambda p: np.prod(np.ptp(p['P'], 0) + 1)); i = 0
    return pieces


def fit(T, ground=None, tol=TOL, max_hulls=MAX_HULLS, field=None):
    """-> ([points of one hull], field). Splits the drawn surface (as voxels) until no piece's hull holds forbidden air, merges what can be
    merged, and gives each piece the hull of the real surface samples in its voxels plus those one step away, so neighbours overlap"""
    from scipy.spatial import cKDTree
    if max_hulls < 1: raise HullError('--max must be at least 1')
    field = field or Field(T, model_ground(T) if ground is None else ground, tol)
    S = sample_tris(T, field.vox / 2); S = S[S[:, 2] >= field.ground - 0.01]
    if not len(S): raise HullError('nothing drawn above the ground plane %.1f' % field.ground)
    number = lambda X: np.ravel_multi_index(field.index(X).T, field.dims)
    keys, sid = np.unique(number(S), return_inverse=True)
    C = field.lo + (np.stack(np.unravel_index(keys, field.dims), 1) + 0.5) * field.vox
    pieces = [p for p in (_piece(Q, field) for Q in clusters(C, field.vox)) if p]
    split_to = max(max_hulls, MAX_HULLS)                                  # a small --max is reached by joining: splitting only that far leaves worse hulls
    for _ in range(3):                                                    # merging frees budget for another round of splits
        while len(pieces) < split_to:
            todo = [p for p in pieces if p['bad'] > NOISE_VOX and np.ptp(p['P'], 0).max() >= MIN_CELL and not p.get('stuck')]
            if not todo: break
            w = max(todo, key=lambda p: (p['bad'], p['worst'])); kids = _split(w, field)
            if not kids or None in kids: w['stuck'] = True; continue
            pieces = [p for p in pieces if p is not w] + kids
        n = len(pieces); pieces = _merge(pieces, field)
        if len(pieces) == n: break
    while len(pieces) > max_hulls:                                        # more separate parts than hulls: the least harmful joints
        a = min(pieces, key=lambda p: np.prod(np.ptp(p['P'], 0) + 1)); mid = (a['lo'] + a['hi']) / 2
        near = sorted((b for b in pieces if b is not a), key=lambda b: np.linalg.norm((b['lo'] + b['hi']) / 2 - mid))[:8]
        m, b = min(((_join(a, b, field), b) for b in near), key=lambda mb: mb[0]['bad'])
        pieces = [p for p in pieces if p is not a and p is not b] + [m]
    owner = np.full(len(C), -1)
    for k, p in enumerate(pieces): owner[np.searchsorted(keys, number(p['P']))] = k
    so = owner[sid]; sets = []; step = field.vox / 2 * 1.5
    for k in range(len(pieces)):
        Q = S[so == k]
        if not len(Q): continue
        R = S[(so != k) & (S >= Q.min(0) - step).all(1) & (S <= Q.max(0) + step).all(1)]
        if len(R): Q = np.concatenate([Q, R[cKDTree(Q).query(R, distance_upper_bound=step)[0] < np.inf]])
        h = hull_eq(Q)
        if h: sets.append(h[0])
    return [P for P in sets if hull_volume(P) >= MIN_VOLUME] or sets[:1], field


# ---------------------------------------------------------------- measuring
def _first_hit(O, d, T):
    """distance along each ray to the first drawn triangle, inf for none (both sides count)"""
    e1, e2 = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]; out = np.full(len(O), np.inf); n = max(1, int(2e6 // max(len(T), 1)))
    for s in range(0, len(O), n):
        o, v = O[s:s + n, None], d[s:s + n, None]; p = np.cross(v, e2[None]); det = (p * e1).sum(-1); q = o - T[None, :, 0]
        with np.errstate(divide='ignore', invalid='ignore'):
            u = (q * p).sum(-1) / det; r = np.cross(q, e1[None]); w = (r * v).sum(-1) / det; t = (r * e2).sum(-1) / det
            ok = (np.abs(det) > 1e-12) & (u >= -1e-6) & (w >= -1e-6) & (u + w <= 1 + 1e-6) & (t > 0)
        out[s:s + n] = np.where(ok, t, np.inf).min(1)
    return out


def _first_hull(O, d, eqs, grow=0.1):
    """distance along each ray to the first hull (grown by `grow` against rounding), inf for none"""
    out = np.full(len(O), np.inf)
    for eq in eqs:
        a = np.zeros(len(O)); b = np.full(len(O), np.inf)
        for e in eq:
            v = d @ e[:3]; s = -(O @ e[:3] + e[3] - grow)
            with np.errstate(divide='ignore', invalid='ignore'): t = s / v
            a = np.where(v < -1e-9, np.maximum(a, t), a); b = np.where(v > 1e-9, np.minimum(b, t), b); b[(np.abs(v) <= 1e-9) & (s < 0)] = -1
        out = np.where(a <= b, np.minimum(out, a), out)
    return out


def shots(T, hs, ground, tol, tree, slack=1.0, seed=1):
    """-> (rays each way, share that passes through drawn surface, share of those aimed at hulls that stop in air)"""
    from scipy.spatial import ConvexHull
    eqs = [e for _, e in hs]; rng = np.random.RandomState(seed); n = int(np.clip(6e7 / len(T), 300, 1500)); R = np.linalg.norm(np.ptp(T.reshape(-1, 3), axis=0)) + 1000.0
    def rays(A):
        A = A[A[:, :, 2].max(1) > ground + 1]
        if not len(A): return None
        w = np.linalg.norm(np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]), axis=1)
        if w.sum() <= 0: return None
        t = A[rng.choice(len(A), n, p=w / w.sum())]; u, v = rng.rand(2, n, 1); f = u + v > 1; u = np.where(f, 1 - u, u); v = np.where(f, 1 - v, v)
        X = t[:, 0] + (t[:, 1] - t[:, 0]) * u + (t[:, 2] - t[:, 0]) * v
        az = rng.uniform(0, 2 * np.pi, n); el = np.radians(rng.uniform(0, 45, n))          # level to 45 degrees down
        d = -np.stack([np.cos(az) * np.cos(el), np.sin(az) * np.cos(el), np.sin(el)], 1)
        return X - d * R, d
    r = rays(T); passed = 0.0
    if r: passed = float((_first_hull(*r, eqs) > _first_hit(*r, T) + PASS_U).mean())
    r = rays(np.concatenate([V[ConvexHull(V).simplices] for V, _ in hs])) if hs else None; stop = 0.0
    if r:
        th = _first_hull(*r, eqs); k = np.isfinite(th); X = r[0][k] + r[1][k] * th[k, None]
        far = (tree.query(X)[0] > tolerance(X[:, 2] - ground, tol) + slack) & (X[:, 2] > ground)
        stop = float((far & (th[k] < _first_hit(r[0][k], r[1][k], T))).mean()) if k.any() else 0.0
    return n, passed, stop


def model_ground(T): return float(T[:, :, 2].min())


def measure(T, hulls, ground=None, tol=TOL, names=None, field=None):
    """both directions, for a list of hull point sets -> a report dict; 'faults' is the list of what is wrong, empty when nothing is"""
    from scipy.spatial import ConvexHull, cKDTree
    ground = model_ground(T) if ground is None else ground; names = names or ['hull %d' % i for i in range(len(hulls))]
    # a huge model gets fewer samples (memory)
    area = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1).sum() / 2; ds = max(1.5, (area / 1e6) ** 0.5); near = max(tol, ds)
    dense = sample_tris(T, ds); dense = dense[np.unique(np.round(dense * 2).astype(int), axis=0, return_index=True)[1]]      # one per half unit
    tree = cKDTree(dense, balanced_tree=False); rows = []; hs = []
    lo, hi = T.reshape(-1, 3).min(0), T.reshape(-1, 3).max(0)
    for n, P in zip(names, hulls):
        h = hull_eq(P); vol = hull_volume(P)
        row = dict(name=n, volume=round(vol, 1), verts=len(h[0]) if h else 0, crumb=vol < MIN_VOLUME, gap=0.0,
                   air_u3=0, air_worst=0.0, over=0.0, at=None, floats=False, buried=False)
        rows.append(row); hs.append(h)
        if h is None: continue
        if tree.query(h[0])[0].min() <= near or inside(h[1], dense).any(): continue            # it touches the drawn surface
        Q = sample_tris(h[0][ConvexHull(h[0]).simplices], 2.0); d = tree.query(Q)[0]
        if d.min() <= near: continue
        row['gap'] = float(d.min()); row['far'] = float(d.max()); row['far_at'] = Q[d.argmax()]
        row['out'] = bool((h[0].min(0) < lo - tol).any() or (h[0].max(0) > hi + tol).any())
    keep = [h[0] for h, r in zip(hs, rows) if h and not r['gap']]                     # a stray hull far off must not blow up the grid
    if field is None: field = Field(T, ground, tol, cover=np.concatenate(keep) if keep else None)
    for h, r in zip(hs, rows):
        if h is None: continue
        X, d = field.bad(h[1], h[0].min(0), h[0].max(0), 0.5); far, at, out = (r.pop(k, None) for k in ('far', 'far_at', 'out'))
        if len(X):
            over = d - tolerance(X[:, 2] - ground, field.tol); k = over.argmax()
            r.update(air_u3=int(len(X) * field.vox ** 3), air_worst=float(d.max()), over=float(over[k]), at=X[k].round(1).tolist())
        if r['gap']:
            r['floats'] = bool(out or len(X) > NOISE_VOX); r['buried'] = not r['floats']
            if out: r.update(air_u3=int(r['volume']), air_worst=far, over=far - tol, at=at.round(1).tolist())
    S, w = sample_tris(T, 3.0, areas=True); k = S[:, 2] >= ground + 1
    if k.any(): S, w = S[k], w[k]
    cov = np.zeros(len(S), bool)
    for h in hs:
        if h: cov[~cov] = inside(h[1], S[~cov], -COVER_U)
    hole = max(clusters(S[~cov], 6.0), key=len) if (~cov).any() else None
    n, passed, stop = shots(T, [h for h in hs if h], ground, tol, tree, max(1.0, ds - 0.5))
    worst = max(rows, key=lambda r: r['over'], default=None)
    m = dict(n=len(hulls), ground=round(ground, 1), grid=field.vox, air_u3=sum(r['air_u3'] for r in rows), air_worst=round(max([r['air_worst'] for r in rows], default=0.0), 1),
             over=round(worst['over'], 1) if worst else 0.0,
             open=round(float(w[~cov].sum() / max(w.sum(), 1e-9)), 4), hole=[hole.min(0).round(1).tolist(), hole.max(0).round(1).tolist()] if hole is not None else None,
             shots=n, shots_pass=round(passed, 4), shots_stop=round(stop, 4), floating=[r['name'] for r in rows if r['floats']], buried=[r['name'] for r in rows if r['buried']],
             crumbs=[r['name'] for r in rows if r['crumb']], max_verts=max([r['verts'] for r in rows], default=0), hulls=rows)
    f = m['faults'] = []
    if not hulls: f.append('no hulls')
    if m['over'] > AIR_LIMIT: f.append('hull in open air: %s, %.1f u from anything drawn at %s' % (worst['name'], worst['air_worst'], worst['at']))
    if m['open'] > OPEN_LIMIT: f.append('drawn surface not covered: %.1f %%, most of it in %s .. %s' % (100 * m['open'], *m['hole']))
    if m['shots_pass'] > PASS_LIMIT: f.append('%.0f %% of shots pass through' % (100 * passed))
    if m['shots_stop'] > STOP_LIMIT: f.append('%.0f %% of shots at the hulls stop in air' % (100 * stop))
    if m['floating']: f.append('floating: ' + ', '.join(m['floating']))
    if m['crumbs']: f.append('crumbs: ' + ', '.join(m['crumbs']))
    return m


def line(m):
    return ('%d hulls: in air %d u3, worst %.1f u; not covered %.1f %%; shots pass %.1f %%, stop in air %.1f %%; floating %d, buried %d, crumbs %d; most vertices %d'
            % (m['n'], m['air_u3'], m['air_worst'], 100 * m['open'], 100 * m['shots_pass'], 100 * m['shots_stop'], len(m['floating']), len(m['buried']), len(m['crumbs']), m['max_verts']))


def badness(m):
    """one number to compare two hull sets: each measure over its limit"""
    return (max(m['over'], 0) / AIR_LIMIT + m['open'] / OPEN_LIMIT + m['shots_pass'] / PASS_LIMIT + m['shots_stop'] / STOP_LIMIT
            + len(m['floating']) + len(m['crumbs']) + (1e9 if not m['n'] else 0))


# ---------------------------------------------------------------- writing
def _block(t, cls):
    """(start, end) of the { _class = "cls" ... } node with its comma, or None"""
    t = _plain(t)
    m = re.search(r'\{\s*_class\s*=\s*"%s"' % cls, t)
    if not m: return None
    depth = 0
    for q in re.finditer(r'"[^"]*"|[{}\[\]]', t[m.start():]):
        depth += {'{': 1, '[': 1, '}': -1, ']': -1}.get(q.group(), 0)
        if depth == 0: e = m.start() + q.end(); return m.start(), e + (t[e:e + 1] == ',')
    raise HullError('unbalanced brackets after %s' % cls)


def shape_list(names, rel, surface):
    """the PhysicsShapeList node as modelio.vmdl_text writes it"""
    import modelio
    t = modelio.vmdl_text('x', rel, [], [], names, surface=surface); a, b = _block(t, 'PhysicsShapeList')
    return t[a:b]


def with_hulls(text, block):
    """vmdl text with its PhysicsShapeList replaced, or put first among the root's children"""
    sp = _block(text, 'PhysicsShapeList'); eol = '\r\n' if '\r\n' in text else '\n'; block = block.replace('\n', eol)
    if sp: return text[:sp[0]] + block + text[sp[1]:]
    m = re.search(r'_class\s*=\s*"RootNode"\s*children\s*=\s*\[', _plain(text))
    if not m: raise HullError('no RootNode children list to put the hulls in')
    return text[:m.end()] + eol + '\t\t\t' + block + text[m.end():]


def write_smds(folder, base, sets):
    """one SMD per piece; the pieces of an earlier, longer fit removed -> mesh names"""
    import modelio
    os.makedirs(folder, exist_ok=True); names = ['%s_fit%d' % (base, k) for k in range(len(sets))]
    for f in os.listdir(folder):
        m = re.fullmatch(re.escape(base) + r'_fit(\d+)\.smd', f)
        if m and int(m.group(1)) >= len(sets): os.remove(os.path.join(folder, f))
    for n, P in zip(names, sets): modelio.write_hull_smd(os.path.join(folder, n + '.smd'), [P])
    return names


def write_model(M, sets):
    if M.keep: raise HullError('%s: not written, it has %s' % (M.vmdl, '; '.join(M.keep)))
    d = os.path.dirname(os.path.abspath(M.vmdl)); base = os.path.splitext(os.path.basename(M.vmdl))[0]
    rel = os.path.relpath(d, M.addon).replace(os.sep, '/')
    if rel.startswith('..'): raise HullError('%s is not under the content root %s' % (M.vmdl, M.addon))
    text = with_hulls(M.text, shape_list(['%s_fit%d' % (base, k) for k in range(len(sets))], rel, M.surface))
    write_smds(d, base, sets)
    if M.has_physics and not os.path.exists(M.vmdl + '.bak'): open(M.vmdl + '.bak', 'w', encoding='utf-8', newline='').write(M.text)
    def put(t): tmp = M.vmdl + '.tmp'; open(tmp, 'w', encoding='utf-8', newline='').write(t); os.replace(tmp, M.vmdl)
    put(text)
    try: B = Model(M.vmdl, M.addon, skip='')
    except HullError: put(M.text); raise
    a, b = [sum(hull_volume(P) for P in Q) for Q in (sets, [P for _, P in B.hulls])]
    if len(B.hulls) != len(sets) or abs(a - b) > 0.01 * a + 1:
        put(M.text); raise HullError('%s: old text put back; read back %d hulls, %.0f u3; wrote %d, %.0f u3' % (M.vmdl, len(B.hulls), b, len(sets), a))
    return B


def fit_model(vmdl, addon=None, tol=TOL, max_hulls=MAX_HULLS, ground=None, dry=False, force=True, skip=SKIP, log=print):
    """fit one .vmdl and write it (unless dry) -> dict(before, after, written). build_prop.py calls this"""
    M = Model(vmdl, addon, skip); g = model_ground(M.T) if ground is None else ground; name = os.path.basename(vmdl)
    before = measure(M.T, [P for _, P in M.hulls], g, tol, [n for n, _ in M.hulls])
    sets, field = fit(M.T, g, tol, max_hulls); after = measure(M.T, sets, g, tol, field=field)
    tell(M, log); log('%s\n  before  %s\n  fitted  %s' % (name, line(before), line(after)))
    for f in after['faults']: log('  left over: ' + f)
    if len(sets) >= max_hulls: log('  the hull budget (%d) is spent' % max_hulls)
    keep = not force and M.has_physics and not any(n.startswith('lump') for n in M.notes) and (not before['faults'] or badness(before) <= badness(after))
    if keep: log('  old hulls kept: %s (--force replaces them)' % ('no fault' if not before['faults'] else 'the fit is no better'))
    elif dry: log('  dry run: nothing written' + ('; --write would refuse: ' + '; '.join(M.keep) if M.keep else ''))
    else: write_model(M, sets); log('  written: %d hull SMDs, read back' % len(sets))
    return dict(before=before, after=after, written=not (keep or dry))


# ---------------------------------------------------------------- command line
def tell(M, log=print, more=()):
    if M.skipped: log('  left out as no collision: ' + ', '.join('%s (%d triangles)' % kv for kv in sorted(M.skipped.items())))
    for n in M.notes + M.keep + list(more): log('  note: ' + n)


def show(name, m):
    print('%s  (ground %.1f, grid %.3g u)\n  %s' % (name, m['ground'], m['grid'], line(m)))
    for f in m['faults']: print('  FAULT ' + f)
    bad = sorted((r for r in m['hulls'] if r['over'] > AIR_LIMIT), key=lambda r: -r['air_u3'])
    for r in bad[:8]: print('    %-24s %8d u3 in air, %5.1f u at %s' % (r['name'], r['air_u3'], r['air_worst'], r['at']))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('mode', nargs='?', choices=['check', 'fit']); ap.add_argument('models', nargs='*')
    ap.add_argument('--hulls', nargs='+', default=[]); ap.add_argument('--tol', type=float, default=TOL); ap.add_argument('--max', type=int, default=MAX_HULLS)
    ap.add_argument('--ground', type=float); ap.add_argument('--skip', default=SKIP); ap.add_argument('--addon'); ap.add_argument('--json')
    ap.add_argument('--out'); ap.add_argument('--rel', default=''); ap.add_argument('--surface', default='default')
    for f in ('--write', '--force', '--strict', '--selftest'): ap.add_argument(f, action='store_true')
    a = ap.parse_args(argv)
    if a.selftest: return selftest()
    if not a.mode or not a.models: ap.error('give check or fit and at least one .vmdl or .smd')
    if a.tol <= 0 or a.max < 1: ap.error('--tol must be over 0 and --max at least 1')
    try: rx = re.compile(a.skip, re.I) if a.skip else None
    except re.error as e: ap.error('--skip: %s' % e)
    rep = {}; rc = 0
    for p in a.models:
        try:
            if p.lower().endswith('.vmdl'):
                if a.mode == 'fit':
                    rep[p] = fit_model(p, a.addon, a.tol, a.max, a.ground, not a.write, a.force, a.skip); continue
                M = Model(p, a.addon, a.skip); m = measure(M.T, [P for _, P in M.hulls], a.ground, a.tol, [n for n, _ in M.hulls]); m['notes'] = M.notes + M.keep
                m['faults'] += [n for n in M.notes if n.startswith('lump')]
                if M.keep: m['faults'] = []; m['notes'].append('no verdict: part of its physics is not read, so the numbers leave it out')
                show(p, m); tell(M, more=m['notes'][-1:] if M.keep else ())
            else:
                T, left = read_smd(p, rx.search if rx else None)
                if left: print('  left out as no collision: ' + ', '.join('%s (%d triangles)' % kv for kv in left.items()))
                if not len(T): raise HullError('%s: no drawn triangles left' % p)
                if a.mode == 'check':
                    m = measure(T, [read_smd(h)[0].reshape(-1, 3) for h in a.hulls], a.ground, a.tol, [os.path.basename(h) for h in a.hulls]); show(p, m)
                else:
                    if a.write and not a.out: ap.error('fit <mesh.smd> --write needs --out <folder>')
                    sets, field = fit(T, a.ground, a.tol, a.max); m = measure(T, sets, a.ground, a.tol, field=field); show(p, m)
                    if a.write:
                        base = os.path.splitext(os.path.basename(p))[0]; names = write_smds(a.out, base, sets); f = os.path.join(a.out, base + '_hulls.txt')
                        open(f, 'w', newline='\n').write(shape_list(names, a.rel.strip('/') or os.path.basename(os.path.abspath(a.out)), a.surface) + '\n')
                        print('  written: %d hull SMDs and %s (paste it into the root children of the vmdl)' % (len(names), f))
                    else: print('  dry run: nothing written')
            rep[p] = m
            if a.strict and a.mode == 'check' and m['faults']: rc = max(rc, 1)
        except HullError as e: print('error: %s' % e, file=sys.stderr); rc = 2
    if a.json: json.dump(rep, open(a.json, 'w'), indent=1, default=lambda o: o.item())
    return rc



# ---------------------------------------------------------------- self test
def selftest():
    import tempfile, contextlib, io, primitives as P, geo, modelio
    bad = []; box = P.box
    def ok(what, cond, info=''):
        if not cond: bad.append(what); print('FAIL %s %s' % (what, info))
    def fitted(name, shape, most, free=(), **kw):
        T = as_tris(shape); sets, f = fit(T, **kw); m = measure(T, sets, kw.get('ground'), field=f)
        print('  %-9s %s' % (name, line(m)))
        ok(name + ': the fit has no fault', not m['faults'], m['faults']); ok(name + ': at most %d hulls' % most, len(sets) <= most, len(sets))
        ok(name + ': nothing drawn left out', m['open'] == 0 and m['shots_pass'] == 0, (m['open'], m['shots_pass']))
        X = sample_tris(T, 0.4); c = np.zeros(len(X), bool)
        for q in sets: c[~c] = inside(hull_eq(q)[1], X[~c], -0.3)
        ok(name + ': no slit between the hulls', c.all(), X[~c][:1])
        for x in free: ok('%s: %s stays open' % (name, x), not any(inside(hull_eq(H_)[1], np.array([x], float)).any() for H_ in sets))
        return T, sets, m
    has = lambda m, w: any(w in f for f in m['faults'])

    # reading shapes: areas say whether faces (concave ones too) became the right triangles
    area = lambda T: np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1).sum() / 2
    prof = [(0, 0), (100, 0), (100, 20), (20, 20), (20, 100), (0, 100)]; lshape = P.extrude(prof, 80, 'xy')
    for q in ('xy', 'xz', 'yz'): ok('concave face, ' + q, abs(area(as_tris(P.extrude(prof, 80, q))) - 2 * 3600 - 400 * 80) < 1)
    one = sample_tris(np.array([[[0, 0, 0], [900, 0, 0], [0, 7, 0]]], float), 1.0); from scipy.spatial import cKDTree
    ok('samples of a long triangle are dense', cKDTree(one).query([[450.3, 1.2, 0], [899, 0, 0], [300, 4, 0]])[0].max() < 1.0)

    # fitting: what must stay open stays open, what is drawn is solid
    fitted('L', lshape, 3, [(60, 60, 40), (30, 30, 10)])
    legs = [box((x - 2, y - 2, 0), (x + 2, y + 2, 36)) for x in (-37, 37) for y in (-37, 37)]
    table = P.merge(box((-40, -40, 36), (40, 40, 40)), *legs); fitted('table', table, 7, [(0, 0, 18), (37, 0, 18), (0, 0, 30)])
    arch = P.rotate_z(P.arch((0, 0, 0), 64, 96, 24), 30); A, asets, _ = fitted('archway', arch, 12, [(0, 0, 36), (0, 0, 88), (20, 11, 40)])
    hut = P.merge(box((-70, -60, 0), (70, -56, 90)), box((-70, 56, 0), (70, 60, 90)), box((-70, -56, 0), (-66, 56, 90)), box((66, -56, 0), (70, -24, 90)),
                  box((66, 24, 0), (70, 56, 90)), box((66, -24, 80), (70, 24, 90)), box((-76, -66, 90), (76, 66, 96)))
    fitted('hut', hut, 12, [(68, 0, 40), (0, 0, 40), (55, 45, 80)])
    fitted('crate', box((-20, -20, 0), (20, 20, 40)), 1)
    ball = P.translate(P.revolve([(0.0, -30.0), (21.2, -21.2), (30.0, 0.0), (21.2, 21.2), (0.0, 30.0)]), (0, 0, 30)); fitted('ball', ball, 1)
    posts = as_tris(P.merge(*[box((60 * i, 0, 0), (60 * i + 8, 8, 60)) for i in range(6)])); sets, f = fit(posts, max_hulls=3); m = measure(posts, sets, field=f)
    ok('--max is kept', len(sets) == 3, len(sets)); ok('a budget too small is reported', has(m, 'open air') and m['open'] == 0, line(m))
    s2, f = fit(as_tris(hut), max_hulls=9); m = measure(as_tris(hut), s2, field=f); ok('a small --max gives what the full budget gives', len(s2) <= 9 and not m['faults'], line(m))
    s2, _ = fit(posts, ground=30.0); ok('nothing is fitted under --ground', min(q[:, 2].min() for q in s2) >= 27, s2[0][:, 2].min())
    crumb = P.merge(box((0, 0, 0), (40, 40, 40)), box((59.8, 19.8, 19.8), (60.2, 20.2, 20.2))); s2, _ = fit(as_tris(crumb)); ok('fit leaves crumbs out', len(s2) == 1 and hull_volume(s2[0]) > 6e4, len(s2))
    s2, _ = fit(np.array([[[0, 0, 0], [80, 0, 0], [80, 0, 80]], [[0, 0, 0], [80, 0, 80], [0, 0, 80]]], float)); ok('a flat sheet gets a solid hull', len(s2) == 1 and hull_volume(s2[0]) > 9000)

    # checking: every kind of wrong hull, and the size of the error
    wall = as_tris(box((-60, -4, 0), (60, 4, 90))); b = lambda *a: np.array([p for p in box(*a)[0]], float)
    good = b((-60, -4, 0), (60, 4, 90)); m = measure(wall, [good]); ok('a right hull has no fault', not m['faults'] and m['air_u3'] == 0, m['faults'])
    m = measure(wall, [good + [0, 20, 0]])
    ok('displaced hull: in air', has(m, 'open air') and 17 <= m['air_worst'] <= 22 and m['hulls'][0]['at'][1] > 18, (m['air_worst'], m['hulls'][0]['at']))
    ok('displaced hull: volume in air', 0.7 < m['air_u3'] / (120 * 8 * 90) < 1.1, m['air_u3'])
    ok('displaced hull: not covered', has(m, 'not covered') and m['open'] > 0.95, m['open']); ok('displaced hull: shots', m['shots_stop'] > 0.55 and m['shots_pass'] > 0.2, line(m))
    ok('displaced hull: floats', m['floating'] == ['hull 0'])
    m = measure(wall, [b((-60, -4, 84), (60, 4, 90))]); z = m['hole']
    ok('solid only at the top', 0.82 < m['open'] < 0.9 and z[0][2] < 5 and 78 < z[1][2] < 84 and 0.75 < m['shots_pass'] and m['air_u3'] == 0, line(m))
    m = measure(wall, [b((-60, -4, 0), (-3, 4, 90)), b((3, -4, 0), (60, 4, 90))]); ok('a slit between hulls lets shots through', 0.003 < m['shots_pass'] < 0.08, m['shots_pass'])
    two = P.merge(box((-60, -4, 0), (60, 4, 90)), box((-60, 16, 0), (60, 24, 90))); m = measure(as_tris(two), [good])
    ok('a wall without a hull before one with it lets shots in', 0.3 < m['shots_pass'] < 0.9 and 0.4 < m['open'] < 0.6, line(m))
    m = measure(wall, [good, b((-60, 150, 0), (-20, 190, 30)), b((5000, 0, 0), (5040, 40, 40))], names=['wall', 'near', 'far'])
    ok('hulls in the air float', m['floating'] == ['near', 'far'] and m['grid'] == VOX, (m['floating'], m['grid']))
    m = measure(as_tris(box((-60, -60, 0), (60, 60, 120))), [b((-60, -60, 0), (60, 60, 120)), b((-9, -9, 50), (9, 9, 70))])
    ok('a hull inside a closed box is buried, not floating', m['buried'] == ['hull 1'] and not m['faults'], m['faults'])
    m = measure(wall, [good, b((0, 0, 0), (0.5, 0.5, 0.5)), b((-9, -4, 0), (9, 4, 0))]); ok('crumbs and flat hulls', m['crumbs'] == ['hull 1', 'hull 2'], m['crumbs'])
    m = measure(A, [A.reshape(-1, 3)]); ok('an archway in one hull is a solid lump', has(m, 'open air') and m['air_worst'] > 25 and m['shots_stop'] > 0.15, line(m))
    m = measure(wall, []); ok('no hulls', has(m, 'no hulls') and m['open'] == 1 and m['shots_pass'] == 1, m['faults'])
    tall = as_tris(box((-20, -20, 0), (20, 20, 300))); d = [measure(tall, [b((-20, -20, 0), (20, 20, 300)), b((20, -20, z), (34, 20, z + 20))])['over'] for z in (20, 200)]
    ok('the tolerance grows with height', d[0] > AIR_LIMIT > d[1], d)

    huge = as_tris(box((-1500, -1500, 0), (1500, 1500, 400))); f = Field(huge, 0.0, vox=25.0); import tracemalloc; tracemalloc.start()
    m = measure(huge, [huge.reshape(-1, 3)], field=f); top = tracemalloc.get_traced_memory()[1] / 1e9; tracemalloc.stop()
    ok('a 3000 u model is measured in under 1.5 GB', top < 1.5 and not m['faults'], (top, m['faults']))
    h = hull_eq(A.reshape(-1, 3)); f = Field(A, 0.0); n = len(f.bad(h[1], h[0].min(0), h[0].max(0), 0)[0])
    ok('counting stops early only over the limit', f.bad(h[1], h[0].min(0), h[0].max(0), 0, 2) is None and len(f.bad(h[1], h[0].min(0), h[0].max(0), 0, n)[0]) == n)

    # files: write, read back, keep, refuse
    quiet = lambda *a: None
    with tempfile.TemporaryDirectory() as top:
        rel = 'models/props/arch'; d = os.path.join(top, rel); os.makedirs(d); v = os.path.join(d, 'arch.vmdl')
        def smd(name, T, mat='stone'):
            g = geo.Mesh(); g.V = T.reshape(-1, 3); g.N = np.tile([0, 0, 1.0], (len(g.V), 1)); g.F = np.arange(len(g.V)).reshape(-1, 3)
            modelio.write_smd(os.path.join(d, name + '.smd'), g, np.zeros((len(g.V), 2)), mat)
        smd('arch_lod0', A); smd('arch_lod1', as_tris(box((-400, -400, 0), (400, 400, 400))))
        smd('arch_leaves', as_tris(box((-300, 0, 0), (300, 1, 300))), 'tree_leaves01')
        modelio.write_hull_smd(os.path.join(d, 'arch_hull.smd'), asets)                                       # the right pieces, wrongly in one file
        text = modelio.vmdl_text('arch', rel, ['arch_lod0', 'arch_lod1'], [('stone.vmat', 'materials/stone.vmat')], ['arch_hull'], surface='brick')
        at = text.index('[', text.index('"RenderMeshList"')) + 1
        text = text[:at] + '\n\t\t\t\t\t{\n\t\t\t\t\t\t_class = "RenderMeshFile"\n\t\t\t\t\t\tname = "leaves"\n\t\t\t\t\t\tfilename = "%s/arch_leaves.smd"\n\t\t\t\t\t},' % rel + text[at:]
        put = lambda t: open(v, 'w', newline='').write(t); put(text); files = sorted(os.listdir(d))
        M = Model(v); ok('SMD axes and nearest LOD', M.T.shape == A.shape and np.abs(M.T - A).max() < 1e-3, M.T.shape)
        ok('leaves are left out, and said so', dict(M.skipped) == {'tree_leaves01': 12}, M.skipped)
        ok('several pieces in one file are a lump', len(M.hulls) == 1 and any('lump' in n and ' %d closed' % len(asets) in n for n in M.notes), M.notes)
        def run(*a):
            with contextlib.redirect_stdout(io.StringIO()) as o, contextlib.redirect_stderr(o): rc = main(list(a))
            return rc, o.getvalue()
        ok('check --strict fails the lump', run('check', v, '--strict')[0] == 1); ok('check without --strict reports only', run('check', v)[0] == 0)
        rc, o = run('fit', v); ok('fit is a dry run', rc == 0 and 'dry run' in o and sorted(os.listdir(d)) == files and open(v, newline='').read() == text, o)
        rc, o = run('fit', v, '--write'); B = Model(v); ok('fit --write', rc == 0 and 'written' in o, o)
        ok('read back: same hulls and surface', len(B.hulls) == len(asets) and B.surface == 'brick' and
           abs(sum(hull_volume(q) for _, q in B.hulls) - sum(map(hull_volume, asets))) < 60, len(B.hulls))
        ok('read back: check finds no fault', run('check', v, '--strict')[0] == 0, run('check', v)[1])
        new = open(v).read(); sa, sb = _block(text, 'PhysicsShapeList'), _block(new, 'PhysicsShapeList')
        ok('only the hull list changed', new.count('PhysicsShapeList') == 1 and text[:sa[0]] + text[sa[1]:] == new[:sb[0]] + new[sb[1]:])
        ok('the old text and hull file are kept', open(v + '.bak').read() == text and os.path.exists(os.path.join(d, 'arch_hull.smd')))
        rc, o = run('fit', v, '--write'); ok('good hulls are kept without --force', 'old hulls kept' in o and open(v).read() == new, o)
        put(text.replace('parent_bone = ""', 'parent_bone = "arm"')); t0 = open(v).read(); rc, o = run('fit', v, '--write', '--force')
        ok('hulls on bones are refused', rc == 2 and open(v).read() == t0, o)
        rc, o = run('check', v, '--strict'); ok('no verdict on physics it does not read', rc == 0 and 'no verdict' in o and 'FAULT' not in o, o)
        bare = text[:sa[0]].rstrip() + text[sa[1]:]; put(bare); fit_model(v, top, log=quiet)
        ok('a model without hulls gets them', len(Model(v).hulls) == len(asets) and _block(open(v).read(), 'RenderMeshList') is not None)
        crlf = text.replace('\n', '\r\n'); put(crlf); fit_model(v, top, log=quiet); new = open(v, newline='').read(); sb = _block(new, 'PhysicsShapeList')
        ok('a CRLF vmdl stays CRLF', '\n' not in new.replace('\r\n', '') and (new[:sb[0]] + new[sb[1]:]).replace('\r\n', '\n') == text[:sa[0]] + text[sa[1]:])
        note = '/* old: { _class = "PhysicsShapeList" children = [ { _class = "PhysicsHullFile" ] */ // it\'s "half } a quote\n'
        put(text[:sa[0]] + note + text[sa[0]:]); fit_model(v, top, log=quiet); new = open(v).read()
        ok('comments are not read as nodes', new.startswith(text[:sa[0]] + note) and new.endswith(text[sa[1]:]) and len(Model(v).hulls) == len(asets))
        put(text); w = modelio.write_hull_smd
        try:
            modelio.write_hull_smd = lambda path, sets: w(path, [np.asarray(q) * 2 for q in sets]); fit_model(v, top, log=quiet); e = ''
        except HullError as x: e = str(x)
        finally: modelio.write_hull_smd = w
        ok('a failed read back restores the vmdl', 'read back' in e and open(v).read() == text, e)
        for what, t0 in (('a shape made from the drawn mesh', text.replace('"PhysicsHullFile"', '"PhysicsHullFromRender"')),
                         ('a mesh moved on import', text.replace('import_scale = 1.0', 'import_translation = [ 0.0, 0.0, 50.0 ]\nimport_scale = 1.0', 1))):
            put(t0); rc, o = run('fit', v, '--write', '--force'); ok(what + ' is refused', rc == 2 and open(v).read() == t0 and run('check', v, '--strict')[0] == 0, o)
        open(v, 'wb').write(b'\xe9' + text.encode()); ok('text that is not UTF-8 is an error', run('check', v)[0] == 2)
        try: rc = run('check', v, '--skip', '(')[0]
        except SystemExit as x: rc = x.code
        ok('a bad --skip is a usage error', rc == 2)
        k = text.index('import_scale', text.index('arch_hull.smd')); put(text[:k] + text[k:].replace('import_scale = 1.0', 'import_scale = 2.0', 1))
        ok('import_scale is applied', abs(np.ptp(Model(v).hulls[0][1][:, 2]) - 2 * np.ptp(A[:, :, 2])) < 0.1)
        put(text.replace('"SingleHull"', '"HullPerElement"'))
        apart = as_tris(P.merge(box((0, 0, 0), (9, 9, 9)), box((20, 0, 0), (29, 9, 9)))); smd('arch_hull', apart)
        ok('HullPerElement: one hull per piece', len(Model(v).hulls) == 2)
        rc, o = run('fit', os.path.join(d, 'arch_lod0.smd'), '--write', '--out', os.path.join(top, 'x'), '--rel', 'models/x'); w = os.listdir(os.path.join(top, 'x'))
        ok('fit of a bare SMD', rc == 0 and len(w) == len(asets) + 1 and 'models/x/arch_lod0_fit0.smd' in open(os.path.join(top, 'x', 'arch_lod0_hulls.txt')).read(), (o, w))
        open(os.path.join(d, 'arch_lod0.smd'), 'w').write('no mesh'); ok('a broken SMD is an error', run('check', v)[0] == 2)
        ok('a missing file is an error', run('check', v + 'x.vmdl')[0] == 2)
    print('self test: %s' % ('PASS' if not bad else '%d FAILED' % len(bad))); return 1 if bad else 0


if __name__ == '__main__': sys.exit(main())
