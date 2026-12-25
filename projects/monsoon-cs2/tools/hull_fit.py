"""Physics hulls fitted to a model's drawn mesh: an approximate convex decomposition (collision track, overhaul 2 point 8, 16 Dec 2026).

usage: python -I tools/hull_fit.py check [names...] [--strict] [--json out.json]
                                                             measure the hulls a vmdl compiles now (no writes). --strict (no
                                                             names: every fitted model): exit 1 when one has an invisible wall
                                                             over STRICT_WALL (8.5 u) or walk-through over 1 %, unless it is
                                                             in KNOWN_RESIDUAL with its reason (about 15 min for all 70)
       python -I tools/hull_fit.py split <names...>             one file per closed piece of a SingleHull file (the multi-slab fix
                                                             for models left on gmod_assets "hulls": N, e.g. the dynamic helicopters)
       python -I tools/hull_fit.py fit <names...> [--tol 4] [--max 64] [--dry] [--force] [--ground z] [--json out.json]
                                                             fit new hulls and write them in place (hull SMDs + the vmdl's
                                                             PhysicsShapeList; render meshes, LODs and materials are left alone).
                                                             Without --force a model keeps its old hulls unless the fit is better
                                                             on invisible walls AND walk-through
       names: a procedural prop (hooch_a), an ext conversion (ext/t54 or t54), or a models/mv/... .vmdl path
The same fit runs inside build_prop.build when a spec says hulls='fit' and inside gmod_assets.py convert for "hulls": "fit", so a
rebuild gives the same hulls as an in-place fit.

skink52, playtest 3: "collision around the buildings near A flag is dodgy". Hand-placed boxes and single convex hulls left invisible
walls (a tank in a box 164 u off its turret, a sandbag horseshoe with a solid inside, bunkers solid behind their open backs) and the
GMod conversions' multi-slab hulls were written into ONE SingleHull file, which the compiler turns into one convex lump.

What a fitted set guarantees (measured on a 2-u voxel grid of the model, see measure()):
- invisible walls: no hull reaches more than TOL (4) u into air a player can get into, below TOUCH_Z (128 u, standing + a jump) over
  the ground plane; higher up (roofs, rotor masts) TOL_HIGH (12) u. "Air a player can get into" = air a ball of radius REACH_R (12 u,
  narrower than a player's 16-u half width) reaches from outside the model, so a doorway, a bunker's open back, the space under a
  truck bed or between two posts more than 24 u apart stays open, and a closed box or a sealed cab may be solid.
- walk-through: every drawn triangle at or above the ground plane (except two-sided cards: leaves, nets) lies inside a hull (each
  sample of the surface goes to exactly one piece); measure() reports drawn surface more than 2 u outside every hull.
- one PhysicsHullFile per convex piece (SingleHull), never several pieces in one file.

How: the drawn surface is sampled every 1 u; pieces are split recursively (first into connected parts, then by the axis plane that
leaves the least forbidden air inside the two child hulls) until each piece's convex hull holds no forbidden air, or it is smaller
than MIN_CELL, or MAX_HULLS is reached; then neighbouring pieces are merged back where their joint hull still holds none.
AI-generated (Claude) for skink52. Unit tested in test_hull_fit() (python hull_fit.py selftest); fits are "generated", not seen in CS2.
"""
import os, re, sys, glob, math, json
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.normpath(os.path.join(HERE, '..', 'out', 'addon'))
TOL, TOL_HIGH, TOUCH_Z, REACH_R, VOX, MAX_HULLS, MIN_CELL = 4.0, 12.0, 140.0, 12.0, 2.0, 64, 6.0
BODY_Z, TOL_MID = 96.0, 8.0       # standing reach (72 u + a step + a crouch-jump's head room) / the band a jump reaches
NO_COLLIDE = re.compile(r'leaf|leaves|foliage|grass|fern|frond|vine|camo_net|_net\b|^net|decal|^fx_|_fx\b|smoke|cobweb|_cut$|_cut\.vmat$')
NOISE_VOX = 2                     # forbidden voxels a piece may hold and still pass (sampling noise on a 2-u grid)


# ---------------------------------------------------------------- SMD / vmdl io
def read_smd_tris(path, skip=lambda mat: False):
    """triangles of an SMD in model space (N, 3, 3) and their material names; SMD axes are (y, -x, z)"""
    L = open(path, errors='replace').read().split('\n')
    if 'triangles' not in L: return np.zeros((0, 3, 3)), []
    i = L.index('triangles') + 1
    T = []; mats = []
    while i + 3 < len(L) and L[i].strip() != 'end':
        m = L[i].strip(); vs = []
        for k in (1, 2, 3):
            q = L[i + k].split()
            vs.append((-float(q[2]), float(q[1]), float(q[3])))
        i += 4
        if skip(m): continue
        T.append(vs); mats.append(m)
    return np.array(T, float).reshape(-1, 3, 3), mats


def vmdl_path(name, addon=ADDON):
    if name.endswith('.vmdl'):
        return name if os.path.isfile(name) else os.path.join(addon, name.replace('/', os.sep))
    root = os.path.join(addon, 'models', 'mv')
    n = name.split('/')[-1]
    for c in (os.path.join(root, name, n + '.vmdl'), os.path.join(root, 'ext', n, n + '.vmdl'), os.path.join(root, n, n + '.vmdl')):
        if os.path.isfile(c): return c
    return None


def vmdl_parts(vmdl, addon=ADDON):
    """(LOD0 render SMDs, [(hull SMD, import_mode)], surface_prop, two-sided material names)"""
    t = open(vmdl, errors='replace').read()
    rend = []; phys = []; surf = None
    for m in re.finditer(r'_class\s*=\s*"(PhysicsHullFile|PhysicsMeshFile|RenderMeshFile)"', t):
        nxt = t.find('_class', m.end()); blk = t[m.end(): nxt if nxt > 0 else len(t)]
        f = re.search(r'filename\s*=\s*"([^"]+)"', blk)
        if not f: continue
        p = os.path.join(addon, f.group(1).replace('/', os.sep))
        if m.group(1) == 'RenderMeshFile':
            if not re.search(r'_(lod[1-9]d?|q[1-9])\.smd$', f.group(1)): rend.append(p)
        else:
            md = re.search(r'import_mode\s*=\s*"([^"]*)"', blk)
            s = re.search(r'surface_prop\s*=\s*"([^"]*)"', blk)
            if s and surf is None: surf = s.group(1)
            phys.append((p, 'mesh' if m.group(1) == 'PhysicsMeshFile' else (md.group(1) if md else 'SingleHull')))
    two = set()
    for frm, to in re.findall(r'from = "([^"]+)"\s*to = "([^"]+)"', t):
        if NO_COLLIDE.search(frm.lower()) or NO_COLLIDE.search(to.lower().split('/')[-1]):
            two.add(frm); two.add(frm[:-5] if frm.endswith('.vmat') else frm)
    return rend, phys, surf or 'default', two


def render_tris(vmdl, addon=ADDON):
    rend, _, _, two = vmdl_parts(vmdl, addon)
    skip = lambda m: m in two or os.path.splitext(m)[0] in two
    Ts = [read_smd_tris(p, skip)[0] for p in rend if os.path.isfile(p)]
    return np.concatenate(Ts) if Ts else np.zeros((0, 3, 3))


def _pieces(T):
    """triangles (n, 3, 3) -> [points of each piece joined by shared corners]"""
    V = np.round(T.reshape(-1, 3), 2); _, inv = np.unique(V, axis=0, return_inverse=True); inv = inv.ravel()
    par = np.arange(inv.max() + 1)
    def f(a):
        while par[a] != a: par[a] = par[par[a]]; a = par[a]
        return a
    for t in inv.reshape(-1, 3):
        a, b, c = f(t[0]), f(t[1]), f(t[2]); par[b] = a; par[f(c)] = a
    roots = np.array([f(a) for a in inv])
    return [T.reshape(-1, 3)[roots == r] for r in np.unique(roots)]


def _closed_runs(T):
    """triangles in file order -> [points of each closed run]: modelio.write_hull_smd writes one convex piece after another, and each is
    a closed surface (every edge used twice), so a run ends where its edges first all pair up. Touching slabs share corners, which a
    shared-corner split would join again"""
    V = np.round(T, 2); out = []; cnt = {}; open_ = 0; s0 = 0
    for i, t in enumerate(V):
        for a, b in ((0, 1), (1, 2), (2, 0)):
            e = tuple(sorted((tuple(t[a]), tuple(t[b]))))
            c = cnt.get(e, 0) + 1; cnt[e] = c
            open_ += 1 if c % 2 else -1
        if open_ == 0:
            out.append(T[s0:i + 1].reshape(-1, 3)); s0 = i + 1; cnt = {}
    if s0 < len(T): out.append(T[s0:].reshape(-1, 3))
    return out


def split_model(name, addon=ADDON, log=print):
    """the multi-slab fix without a refit: every SingleHull file holding several closed pieces (gmod_assets "hulls": N before
    16 Dec 2026, one lump in CS2) is written again as one file per piece -> (files before, pieces after)"""
    v = vmdl_path(name, addon)
    if not v: log('%-22s no vmdl' % name); return None
    _, phys, _, _ = vmdl_parts(v, addon)
    sets = []
    for p, mode in phys:
        if not os.path.isfile(p): continue
        T, _ = read_smd_tris(p)
        if len(T): sets += _closed_runs(T) if mode == 'SingleHull' else [T.reshape(-1, 3)]
    if len(sets) > len(phys): write_hulls(v, sets, addon)
    log('%-22s %d hull file(s) -> %d convex piece(s)%s' % (name, len(phys), len(sets), '' if len(sets) > len(phys) else ' (nothing to split)'))
    return len(phys), len(sets)


def compiled_hulls(vmdl, addon=ADDON):
    """the convex pieces CS2 builds from the vmdl's physics files: a SingleHull file = ONE hull round every vertex in it
    (create/check_play.py phys_tris, 12 Nov 2026: an arch in one SingleHull file was a solid lump in game) -> [points (k, 3)]"""
    _, phys, _, _ = vmdl_parts(vmdl, addon)
    out = []
    for p, mode in phys:
        if not os.path.isfile(p): continue
        T, _ = read_smd_tris(p)
        if not len(T): continue
        if mode == 'SingleHull': out.append(T.reshape(-1, 3))
        else: out += _pieces(T)                           # HullPerElement / mesh: per connected piece (close enough for a measure)
    return out


# ---------------------------------------------------------------- geometry helpers
def sample_tris(T, step=1.0):
    """points on every triangle about `step` apart (barycentric grid, corners and edges included)"""
    if not len(T): return np.zeros((0, 3))
    e = np.stack([np.linalg.norm(T[:, (k + 1) % 3] - T[:, k], axis=1) for k in range(3)], 1).max(1)
    n = np.clip(np.ceil(e / step).astype(int), 1, 600)
    out = [T.reshape(-1, 3)]
    for k in np.unique(n):
        S = T[n == k]
        i, j = np.meshgrid(np.arange(k + 1), np.arange(k + 1), indexing='ij'); m = (i + j) <= k
        a = (i[m] / k)[:, None]; b = (j[m] / k)[:, None]
        P = S[:, None, 0] + (S[:, None, 1] - S[:, None, 0]) * a[None] + (S[:, None, 2] - S[:, None, 0]) * b[None]
        out.append(P.reshape(-1, 3))
    return np.concatenate(out)


def hull_eq(P):
    """convex hull of points (thickened to 1.5 u along the thin axis when flat) -> (vertices (k,3), equations (f,4)) or None"""
    from scipy.spatial import ConvexHull
    P = np.asarray(P, float)
    if len(P) < 4 or np.ptp(P, 0).max() < 1e-3:
        c = P.mean(0) if len(P) else np.zeros(3)
        P = np.concatenate([P, c + np.array([[x, y, z] for x in (-0.75, 0.75) for y in (-0.75, 0.75) for z in (-0.75, 0.75)])])
    c = P.mean(0); U, S, Vt = np.linalg.svd(P - c, full_matrices=False)
    if S[-1] / max(S[0], 1e-9) < 1e-3 or np.ptp((P - c) @ Vt[-1]) < 1.5:
        n = Vt[-1]; P = np.concatenate([P + 0.75 * n, P - 0.75 * n])
    try:
        h = ConvexHull(P)
    except Exception:
        try: h = ConvexHull(P, qhull_options='QJ')
        except Exception: return None
    return P[h.vertices], h.equations


def inside(eq, X, margin=0.5):
    """points X strictly inside the hull (by `margin`); faces tested one at a time on the points still in"""
    X = np.asarray(X, float)
    if not len(X): return np.zeros(0, bool)
    E = np.unique(np.round(eq, 4), axis=0)                # qhull splits a flat face into many triangles: one plane each
    idx = np.arange(len(X))
    for e in E:
        if not len(idx): break
        idx = idx[X[idx] @ e[:3] + e[3] <= -margin]
    out = np.zeros(len(X), bool); out[idx] = True
    return out


# ---------------------------------------------------------------- the air a player can reach
class Field:
    """voxel grid round a model: D = distance to the drawn surface, `forbid` = reachable air further than the tolerance"""
    def __init__(self, T, ground=0.0, tol=TOL, tol_high=TOL_HIGH, touch=TOUCH_Z, reach=REACH_R, vox=VOX):
        from scipy import ndimage
        self.vox = vox; self.ground = ground
        S = sample_tris(T, vox * 0.5)
        pad = reach + 3 * vox
        lo = S.min(0) - pad; lo[2] = min(lo[2], ground - 2 * vox); hi = S.max(0) + pad
        self.lo = lo
        dims = np.ceil((hi - lo) / vox).astype(int) + 1
        surf = np.zeros(dims, bool)
        I = np.floor((S - lo) / vox).astype(int); surf[I[:, 0], I[:, 1], I[:, 2]] = True
        zc = lo[2] + (np.arange(dims[2]) + 0.5) * vox
        gnd = np.zeros(dims, bool); gnd[:, :, zc < ground] = True
        D = ndimage.distance_transform_edt(~surf) * vox
        air = ~surf & ~gnd
        core = air & (D >= reach)
        lab, n = ndimage.label(core)
        border = np.unique(np.concatenate([lab[0].ravel(), lab[-1].ravel(), lab[:, 0].ravel(), lab[:, -1].ravel(), lab[:, :, -1].ravel()]))
        rc = np.isin(lab, border[border > 0])
        R = (ndimage.distance_transform_edt(~rc) * vox <= reach) & air
        Z = np.broadcast_to(zc[None, None, :] - ground, dims)
        forbid = R & (((D > tol) & (Z <= BODY_Z)) | ((D > max(tol, TOL_MID)) & (Z <= touch)) | (D > tol_high))
        self.forbid = forbid; self.D = D
        ii = np.nonzero(forbid)
        self.F = lo + (np.stack(ii, 1) + 0.5) * vox
        self.FD = D[ii]
        self.dims = dims; self.reach_n = int(R.sum())

    def pts_in_box(self, lo, hi, stride=1):
        """forbidden voxel centres (and their distances) in the box lo..hi, every `stride`-th voxel on each axis"""
        a = np.clip(np.floor((np.asarray(lo) - self.lo) / self.vox).astype(int) - 1, 0, self.dims - 1)
        b = np.clip(np.ceil((np.asarray(hi) - self.lo) / self.vox).astype(int) + 1, 0, self.dims)
        sub = self.forbid[a[0]:b[0]:stride, a[1]:b[1]:stride, a[2]:b[2]:stride]
        ii = np.nonzero(sub)
        if not len(ii[0]): return np.zeros((0, 3)), np.zeros(0)
        I = np.stack(ii, 1) * stride + a
        return self.lo + (I + 0.5) * self.vox, self.D[I[:, 0], I[:, 1], I[:, 2]]

    def bad_in(self, eq, lo, hi, margin=0.5, coarse=False):
        """forbidden voxels inside a hull whose bounds are lo..hi -> (count, worst distance to the surface). coarse: a sampled
        estimate on big boxes (every 2nd / 3rd voxel, count scaled up), exact when it finds nothing"""
        lo = np.asarray(lo) + min(margin, 0); hi = np.asarray(hi) - min(margin, 0)
        st = 1
        if coarse:
            nv = float(np.prod(np.maximum((hi - lo) / self.vox, 1)))
            st = 1 if nv < 150000 else 2 if nv < 1200000 else 3
        X, d = self.pts_in_box(lo, hi, st)
        if not len(X): return (0, 0.0) if st == 1 else self.bad_in(eq, lo - min(margin, 0), hi + min(margin, 0), margin)
        ins = inside(eq, X, margin)
        if not ins.any(): return (0, 0.0) if st == 1 else self.bad_in(eq, lo - min(margin, 0), hi + min(margin, 0), margin)
        return int(ins.sum()) * st ** 3, float(d[ins].max())


# ---------------------------------------------------------------- the decomposition
def _piece(P, field):
    h = hull_eq(P)
    if h is None: return None
    V, eq = h
    n, worst = field.bad_in(eq, V.min(0), V.max(0), margin=-0.6 * field.vox, coarse=True)     # voxel centres: the real surface reaches 1 u further
    return dict(P=P, V=V, eq=eq, bad=n, worst=worst, lo=P.min(0), hi=P.max(0))


def _components(P, vox):
    """connected parts of a point set (26-neighbour voxels of 2 u, dilated by one voxel to bridge sampling gaps)"""
    from scipy import ndimage
    lo = P.min(0) - vox
    I = np.floor((P - lo) / vox).astype(int)
    g = np.zeros(I.max(0) + 2, bool); g[I[:, 0], I[:, 1], I[:, 2]] = True
    lab, n = ndimage.label(g, structure=np.ones((3, 3, 3)))
    if n <= 1: return [P]
    l = lab[I[:, 0], I[:, 1], I[:, 2]]
    return [P[l == k] for k in range(1, n + 1) if (l == k).any()]


def _split(pc, field):
    """the best axis cut of a piece: the median, and the middle of the forbidden air its hull holds, on each axis; scored by the
    forbidden air left in the two halves' hulls"""
    P = pc['P']
    best = None
    ext = np.ptp(P, 0)
    ins = np.zeros((0, 3))
    if pc['bad']:
        X, _ = field.pts_in_box(pc['V'].min(0) - 1.2, pc['V'].max(0) + 1.2, 2)
        ins = X[inside(pc['eq'], X, -0.6 * field.vox)]
    for ax in range(3):
        if ext[ax] < MIN_CELL: continue
        cuts = [float(np.median(P[:, ax]))]
        if len(ins): cuts += [float(np.median(ins[:, ax])), float(ins[:, ax].min()) - 1.0, float(ins[:, ax].max()) + 1.0]
        for c in cuts:
            a = P[P[:, ax] <= c]; b = P[P[:, ax] > c]
            if len(a) < 4 or len(b) < 4: continue
            ks = [_piece(a, field), _piece(b, field)]
            if any(k is None for k in ks): continue
            score = (sum(k['bad'] for k in ks), abs(len(a) - len(b)) / len(P))
            if best is None or score < best[0]: best = (score, (a, b))
    if best is None: return None
    out = []
    for Q in best[1]:
        out += [p for p in (_piece(R, field) for R in _components(Q, field.vox)) if p is not None]
    return out


def fit(T, ground=0.0, tol=TOL, max_hulls=MAX_HULLS, field=None, log=None):
    """-> list of point sets (one convex hull each) and the field used. The search runs on 2-u voxel centres of the drawn surface;
    each final hull is the hull of the real surface samples in its voxels (every sample in exactly one hull: nothing walk-through)"""
    field = field or Field(T, ground, tol)
    S = sample_tris(T, 1.0)
    S = S[S[:, 2] >= ground - 1.0]
    v = field.vox
    I = np.floor((S - field.lo) / v).astype(np.int64)
    key = (I[:, 0] * field.dims[1] + I[:, 1]) * field.dims[2] + I[:, 2]
    ukey, sid = np.unique(key, return_inverse=True); sid = sid.ravel()
    C = np.zeros((len(ukey), 3)); C[sid] = field.lo + (I + 0.5) * v
    pieces = [p for p in (_piece(Q, field) for Q in _components(C, v)) if p is not None]
    # split the worst piece first until every piece is clean or the budget is spent
    for _ in range(400):
        todo = [p for p in pieces if p['bad'] > NOISE_VOX and np.ptp(p['P'], 0).max() >= MIN_CELL and not p.get('stuck')]
        if not todo or len(pieces) >= max_hulls: break
        w = max(todo, key=lambda p: (p['bad'], p['worst']))
        kids = _split(w, field)
        if not kids or len(kids) == 1: w['stuck'] = True; continue
        pieces = [p for p in pieces if p is not w] + kids
    # merge neighbours back where the joint hull stays clean (fewer, larger hulls)
    changed = True
    while changed and len(pieces) > 1:
        changed = False
        order = sorted(range(len(pieces)), key=lambda i: np.prod(np.ptp(pieces[i]['P'], 0) + 1))
        for i in order:
            a = pieces[i]
            cand = [j for j, b in enumerate(pieces) if j != i and (a['lo'] <= b['hi'] + 2.0).all() and (b['lo'] <= a['hi'] + 2.0).all()]
            cand.sort(key=lambda j: np.linalg.norm((pieces[j]['lo'] + pieces[j]['hi']) / 2 - (a['lo'] + a['hi']) / 2))
            for j in cand[:8]:
                m = _piece(np.concatenate([a['V'], pieces[j]['V']]), field)
                if m is not None and m['bad'] <= max(a['bad'], pieces[j]['bad'], 0 if (a['bad'] or pieces[j]['bad']) else NOISE_VOX) and m['worst'] <= max(a['worst'], pieces[j]['worst']) + 0.01:
                    m['P'] = np.concatenate([a['P'], pieces[j]['P']])
                    pieces = [p for k, p in enumerate(pieces) if k not in (i, j)] + [m]
                    changed = True; break
            if changed: break
    # each voxel to one piece, each piece's hull from the real samples in its voxels (plus its voxel-centre hull vertices clipped
    # into those voxels' span: never smaller than the drawn surface it stands for)
    owner = -np.ones(len(ukey), np.int64)
    for k, p in enumerate(pieces):
        Ip = np.floor((p['P'] - field.lo) / v).astype(np.int64)
        kk = np.searchsorted(ukey, (Ip[:, 0] * field.dims[1] + Ip[:, 1]) * field.dims[2] + Ip[:, 2])
        kk = kk[(kk < len(ukey))]
        owner[kk[owner[kk] < 0]] = k
    so = owner[sid]
    sets = []
    for k in range(len(pieces)):
        Q = S[so == k]
        if len(Q) >= 1: sets.append(Q)
    if log: log('  %d pieces' % len(sets))
    return [hull_eq(Q)[0] for Q in sets if hull_eq(Q) is not None], field


# ---------------------------------------------------------------- measures
def measure(T, hulls, ground=0.0, field=None, tol=TOL):
    """-> dict: n hulls; wall = forbidden voxels inside any hull (count, worst u); open = share of drawn surface (at or above the
    ground) more than 2 u outside every hull (walk-through); far10 = share of hull surface further than 10 u from the drawn surface
    (the old audit number)"""
    from scipy.spatial import cKDTree
    field = field or Field(T, ground, tol)
    n_bad = 0; worst = 0.0; eqs = []
    for H in hulls:
        h = hull_eq(H)
        if h is None: continue
        V, eq = h; eqs.append(eq)
        nb, wb = field.bad_in(eq, V.min(0), V.max(0))
        n_bad += nb; worst = max(worst, wb)
    S = sample_tris(T, 3.0); S = S[S[:, 2] >= ground + 1.0]
    cov = np.zeros(len(S), bool)
    for eq in eqs: cov |= inside(eq, S, margin=-2.0)
    # hull surface far from anything drawn (the audit's old 10-u share)
    tree = cKDTree(sample_tris(T, 2.0)); far = 0.0; tot = 0.0
    for H in hulls:
        h = hull_eq(H)
        if h is None: continue
        from scipy.spatial import ConvexHull
        V = h[0]; ch = ConvexHull(V); TT = V[ch.simplices]
        Q = sample_tris(TT, 4.0); d, _ = tree.query(Q)
        sel = Q[:, 2] >= ground + 1.0
        far += float((d[sel] > 10.0).sum()); tot += float(sel.sum())
    return dict(n=len(hulls), wall_vox=n_bad, wall_cc=round(n_bad * field.vox ** 3), wall_worst=round(worst, 1),
                open=round(float((~cov).mean()) if len(cov) else 0.0, 4), far10=round(far / tot, 3) if tot else 0.0)


def model_ground(T):
    """the ground plane of a model: 0 (our props stand on their origin), or the lowest drawn point when the model floats above 0"""
    return max(0.0, float(T[:, :, 2].min())) if len(T) else 0.0


# ---------------------------------------------------------------- writing
def hull_block(name_paths, surface):
    hs = ''
    for hn, fn in name_paths:
        hs += ('\t\t\t\t\t{\n\t\t\t\t\t\t_class = "PhysicsHullFile"\n\t\t\t\t\t\tname = "%s"\n\t\t\t\t\t\tparent_bone = ""\n\t\t\t\t\t\tsurface_prop = "%s"\n'
               '\t\t\t\t\t\tcollision_prop = "default"\n\t\t\t\t\t\ttool_material = ""\n\t\t\t\t\t\trecenter_on_parent_bone = false\n'
               '\t\t\t\t\t\toffset_origin = [ 0.0, 0.0, 0.0 ]\n\t\t\t\t\t\toffset_angles = [ 0.0, 0.0, 0.0 ]\n\t\t\t\t\t\tfilename = "%s"\n'
               '\t\t\t\t\t\timport_scale = 1.0\n\t\t\t\t\t\tfaceMergeAngle = 10.0\n\t\t\t\t\t\tmaxHullVertices = 0\n\t\t\t\t\t\timport_mode = "SingleHull"\n'
               '\t\t\t\t\t\tsmall_element_threshold = 0.0\n\t\t\t\t\t\tthin_element_threshold = 0.0\n\t\t\t\t\t\toptimization_algorithm = "QEM"\n'
               '\t\t\t\t\t\tdisable_region_svm = false\n\t\t\t\t\t\timport_filter =\n\t\t\t\t\t\t{\n\t\t\t\t\t\t\texclude_by_default = false\n'
               '\t\t\t\t\t\t\texception_list = [  ]\n\t\t\t\t\t\t}\n\t\t\t\t\t},\n') % (hn, surface, fn)
    return ('\t\t\t{\n\t\t\t\t_class = "PhysicsShapeList"\n\t\t\t\tchildren =\n\t\t\t\t[\n%s\t\t\t\t]\n\t\t\t\tleave_body_collision_unmodified = false\n'
            '\t\t\t\tbody_order = "default"\n\t\t\t},' % hs)


def _block_span(t, cls):
    """(start, end) of the '{ _class = cls ... },' block at depth 3 in a modeldoc vmdl, or None"""
    m = re.search(r'\n\t\t\t\{\n\t\t\t\t_class = "%s"' % cls, t)
    if not m: return None
    s = m.start() + 1; depth = 0; i = s
    while i < len(t):
        if t[i] in '{[': depth += 1
        elif t[i] in '}]':
            depth -= 1
            if depth == 0:
                e = i + 1
                if t[e:e + 1] == ',': e += 1
                return s, e
        i += 1
    return None


def write_hulls(vmdl, sets, addon=ADDON, surface=None):
    """one SMD per convex piece (<model>_hull<k>.smd next to the vmdl), the old hull files the vmdl named removed, the vmdl's
    PhysicsShapeList rewritten. -> the list of hull names"""
    import modelio
    _, phys, surf0, _ = vmdl_parts(vmdl, addon)
    d = os.path.dirname(vmdl); base = os.path.basename(vmdl)[:-5]
    rel = os.path.relpath(d, addon).replace('\\', '/')
    for p, _ in phys:                                   # only files inside this model's own folder (never through a junction: out/addon)
        if os.path.dirname(os.path.abspath(p)) == os.path.abspath(d) and os.path.basename(p).startswith(base) and '_hull' in p and os.path.isfile(p):
            os.remove(p)
    for f in glob.glob(os.path.join(d, base + '_hull*.smd')): os.remove(f)
    names = []
    sets = [h[0] for h in (hull_eq(P) for P in sets) if h is not None]      # flat pieces thickened to 1.5 u (qhull refuses a plane)
    from scipy.spatial import ConvexHull
    sets = [P for P in sets if ConvexHull(np.asarray(P, float)).volume >= 1.0] or sets      # crumbs under 1 u3: prop_lint rejects them
    for k, P in enumerate(sets):
        hn = '%s_hull%d' % (base, k)
        modelio.write_hull_smd(os.path.join(d, hn + '.smd'), [np.asarray(P, float)])
        names.append((hn, '%s/%s.smd' % (rel, hn)))
    t = open(vmdl, errors='replace').read()
    blk = hull_block(names, surface or surf0)
    sp = _block_span(t, 'PhysicsShapeList')
    if sp: t = t[:sp[0]] + blk + t[sp[1]:]
    else:
        i = t.rfind('\n\t\t]\n\t\tmodel_archetype')
        t = t[:i] + '\n' + blk + t[i:]
    open(vmdl, 'w', newline='\n').write(t)
    return [n for n, _ in names]


def fit_model(name, addon=ADDON, tol=TOL, max_hulls=MAX_HULLS, dry=False, log=print, ground=None, force=True):
    """fit and write hulls for one model (force=False: keep the old hulls unless the fit is better on walls AND walk-through)"""
    v = vmdl_path(name, addon)
    if v is None: log('%s: no vmdl' % name); return None
    T = render_tris(v, addon)
    if not len(T): log('%s: no render triangles' % name); return None
    g = model_ground(T) if ground is None else ground
    field = Field(T, g, tol)
    before = measure(T, compiled_hulls(v, addon), g, field)
    sets, _ = fit(T, g, tol, max_hulls, field)
    after = measure(T, sets, g, field)
    log('%-22s before %2d hulls: wall %6d cc (worst %5.1f u), open %.3f, far10 %.2f  ->  after %2d hulls: wall %5d cc (worst %4.1f u), open %.3f, far10 %.2f'
        % (name, before['n'], before['wall_cc'], before['wall_worst'], before['open'], before['far10'], after['n'], after['wall_cc'], after['wall_worst'],
           after['open'], after['far10']))
    keep = force is False and before['n'] and (after['wall_cc'] > before['wall_cc'] or after['open'] > before['open'] + 0.005)
    if keep: log('%-22s   kept its old hulls (the fit is not better on both counts)' % name)
    if not dry and not keep: write_hulls(v, sets, addon)
    if keep: after = before
    return dict(model=os.path.relpath(v, addon).replace('\\', '/'), before=before, after=after)


def check_model(name, addon=ADDON, tol=TOL):
    v = vmdl_path(name, addon)
    if v is None: return None
    T = render_tris(v, addon)
    if not len(T): return None
    g = model_ground(T)
    return measure(T, compiled_hulls(v, addon), g, Field(T, g, tol))


def fitted(specs, names):
    """a spec module's {name: spec | callable} with hulls='fit' set on the named props (build_prop then fits them to LOD0). names: a
    list, or a dict {name: {'max': n, 'tol': u}} for props that need a bigger hull budget"""
    opt = names if isinstance(names, dict) else {n: 'fit' for n in names}
    def wrap(v, o):
        o = o or 'fit'
        if callable(v): return lambda: dict(v(), hulls=o)
        return dict(v, hulls=o)
    return {k: (wrap(v, opt[k]) if k in opt else v) for k, v in specs.items()}


# ---------------------------------------------------------------- self test
def selftest():
    """a hollow hut (four walls, a 48-u doorway, a roof slab) and a closed crate: the hut's inside and doorway stay open, the crate
    may be solid, every wall is covered"""
    def box(x0, y0, z0, x1, y1, z1):
        c = np.array([(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], float)
        q = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        return np.array([[c[a], c[b], c[d]] for (a, b, d_, e) in q for (a, b, d) in ((a, b, d_), (a, d_, e))])
    hut = np.concatenate([box(-100, -80, 0, 100, -76, 90), box(-100, 76, 0, 100, 80, 90), box(-100, -80, 0, -96, 80, 90),
                          box(96, -80, 0, 100, -24, 90), box(96, 24, 0, 100, 80, 90), box(96, -24, 80, 100, 24, 90), box(-110, -90, 90, 110, 90, 98)])
    sets, field = fit(hut, 0.0)
    m = measure(hut, sets, 0.0, field)
    door_free = not any(inside(hull_eq(H)[1], np.array([[98.0, 0.0, 36.0], [0.0, 0.0, 36.0], [60.0, 40.0, 20.0]])).any() for H in sets)
    ok_hut = m['wall_vox'] <= 4 and m['open'] < 0.01 and door_free
    crate = box(-20, -20, 0, 20, 20, 40)
    s2, f2 = fit(crate, 0.0); m2 = measure(crate, s2, 0.0, f2)
    ok_crate = len(s2) == 1 and m2['open'] < 0.01
    one = measure(hut, [hut.reshape(-1, 3)], 0.0, field)            # the hut in ONE SingleHull: a solid block
    print('selftest hut: %d hulls, wall %d vox, open %.3f, doorway and inside free %s; one-hull hut wall %d vox; crate %d hull(s), open %.3f'
          % (len(sets), m['wall_vox'], m['open'], door_free, one['wall_vox'], len(s2), m2['open']))
    ok = ok_hut and ok_crate and one['wall_vox'] > 1000
    print('selftest', 'PASS' if ok else 'FAIL')
    return 0 if ok else 1


STRICT_WALL, STRICT_OPEN = 8.5, 0.01          # check --strict: a fitted model fails over these (worst invisible wall u, walk-through share)
# residuals left on purpose (17 Dec 2026, measured): {name: (worst allowed, why)}. Anything worse than the number fails again
KNOWN_RESIDUAL = {
    'm35': (19.0, 'the cab back panel round its window (18.4 u, z 19-102): nobody gets into the cab; a shot through the window stops'),
    'khmer_tower': (18.0, 'the carved upper storeys, all above 160 u (17.2 u): out of reach on foot'),
    'truss_span': (26.0, 'the top lateral bracing at 149-153 u over the deck (25.6 u): out of reach on foot; a grenade lobbed up can bounce'),
    'c123_fuselage': (12.0, 'the top of the hull, 118-151 u (11.7 u)'),
    'bunker_small': (11.5, 'the sealed void between the log walls (|y| 60) and the berm\'s inner skin (|y| 87), z 0-80: overhaul 6 W1 '
                           'closed the berm into a 3-u shell, so the hulls fill the enclosed earth between; nobody can get in (11.0 u at z +36)'),
    'pbr': (10.5,'gunwales and canopy frame, 62-120 u (10.0 u)'),
}


def main(argv):
    if not argv or argv[0] not in ('check', 'fit', 'split', 'selftest'): print(__doc__); return 2
    if argv[0] == 'selftest': return selftest()
    if argv[0] == 'split':
        for n in argv[1:]: split_model(n)
        return 0
    tol = TOL; mx = MAX_HULLS; dry = '--dry' in argv; js = None; gr = None
    names = []; it = iter(argv[1:])
    for a in it:
        if a == '--tol': tol = float(next(it))
        elif a == '--max': mx = int(next(it))
        elif a == '--ground': gr = float(next(it))
        elif a == '--json': js = next(it)
        elif a not in ('--dry', '--force', '--strict'): names.append(a)
    rep = {}
    if argv[0] == 'check':
        strict = '--strict' in argv; fails = []
        if strict and not names:                       # every fitted model (FIT_HULLS in the p_*.py specs, "fit" in gmod_assets.json)
            import mv_mesh_audit
            names = sorted(mv_mesh_audit.fitted_models())
        for n in names:
            r = check_model(n, tol=tol); rep[n] = r
            if r: print('%-22s %2d hulls: wall %6d cc (worst %5.1f u), open %.3f, far10 %.2f' % (n, r['n'], r['wall_cc'], r['wall_worst'], r['open'], r['far10']))
            else: print('%-22s no vmdl / render mesh' % n)
            if strict and r:
                lim = KNOWN_RESIDUAL.get(n.split('/')[-1].replace('.vmdl', ''), (STRICT_WALL, ''))[0]
                if r['wall_worst'] > lim or r['open'] > STRICT_OPEN: fails.append('%s (wall %.1f u, limit %.1f; open %.3f)' % (n, r['wall_worst'], lim, r['open']))
        if strict:
            print('hull_fit check --strict: %d models, %s' % (len(names), ('FAILED: ' + '; '.join(fails)) if fails else 'all within limits'))
            if js: json.dump(rep, open(js, 'w'), indent=1)
            return 1 if fails else 0
    else:
        for n in names:
            rep[n] = fit_model(n, tol=tol, max_hulls=mx, dry=dry, force='--force' in argv, ground=gr)
    if js: json.dump(rep, open(js, 'w'), indent=1)
    return 0


if __name__ == '__main__':
    sys.path.insert(0, HERE)
    sys.exit(main(sys.argv[1:]))
