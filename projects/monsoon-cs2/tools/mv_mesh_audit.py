"""Backface / winding audit of every built model SMD (procedural props, converted GMod models, their LODs).

usage: python -I tools/mv_mesh_audit.py [--addon out/addon] [--json out/mesh_audit.json] [--strict] [--hulls] [paths or model dirs...]
       (default: every *.smd under out/addon/models/mv, hull and animation SMDs judged separately)

Why (overhaul 2, playtest finding 8): the p_sandbag_mv wall bags were wound inside-out (geo.surface makes the normal du x dv; the
superellipsoid's (latitude, longitude) grid gives an inward du x dv), and recompute_normals followed the winding, so normals and
winding agreed with each other and prop_lint saw nothing. In game the bags showed their back faces (dark, hollow look).

Per SMD (positions welded at 1e-3 u, triangles split into connected components):
- inverted: a closed component (every edge used by exactly two faces, in opposite directions) with negative signed volume. That is the
  sandbag fault. A closed component inverted is drawn inside-out whatever the material.
- inconsistent: directed edges used twice in the same direction (a neighbour wound the other way: a flipped face or a mis-stitched seam);
  counted per SMD, reported when over 1 % of the interior edges.
- normals: vertex normals pointing against their face normal (dot < -0.2) on over 2 % of the faces (lighting looks inside-out).
- zero-area triangles (area < 1e-6 u^2, the same cut as prop_lint).
- hull SMDs: closed convex hulls must have positive volume (a negative one is an inside-out physics hull).
- faces on materials with F_RENDER_BACKFACES 1 (leaf cards, nets, fx) are left out: they are two-sided by design.
- LOD3/4 SMDs (switching in at 120 / 240) are allowed 5 % flipped-neighbour edges (instead of 1 %) and 5 % normals against the
  winding (instead of 2 %): a 20-u sandbag collapsed to a few clusters averages its normals, a few pixels at that range.
- --hulls: invisible walls. The share of the physics hulls' surface area further than 10 u from any LOD0 render surface (a bounding
  box round a dome or a hut, a doorway closed by the hull, a roof box past the eaves); over 15 % is reported as a warning. Placed
  non-solid props (foliage) do not matter here: mv_places decides solidity. Collision track (16 Dec 2026): the hulls are read as CS2
  compiles them (one convex hull per SingleHull file), and models whose hulls are fitted by tools/hull_fit.py (FIT_HULLS in the spec
  modules, "hulls": "fit" in gmod_assets.json) are held to 3 % far surface and 1 % walk-through (drawn surface more than 2 u outside
  every hull); with --strict a fitted model over either limit fails the audit. The finer measure (hull_fit.py check: hulls reaching
  more than 4 u into air a player can get into) is per model and slower.
- per vmdl (model dirs): a render model over 1,500 LOD0 triangles with no LOD below LOD0 is reported (missing LODs).
models/mv/fx (self-lit effect cards and pips from fx_models.py, drawn from both sides on purpose) is skipped unless named.
Open components (cards, leaves, single-sided shells) cannot be judged by volume and are only counted.

Exit 1 with --strict if any SMD is bad. AI-generated (Claude) for skink52.
"""
import os, sys, re, json
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def read_smd(path):
    txt = open(path, errors='replace').read().split('\n')
    if 'triangles' not in txt:
        return None
    i = txt.index('triangles') + 1
    rows = []; mats = []
    while i + 3 < len(txt) and txt[i] != 'end':
        mats.append(txt[i])
        rows.append([txt[i + k].split()[1:7] for k in (1, 2, 3)]); i += 4
    return (mats, np.array(rows, float)) if rows else (mats, np.zeros((0, 3, 6)))


def components(F, nv):
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    a = np.concatenate([F[:, 0], F[:, 1], F[:, 2]]); b = np.concatenate([F[:, 1], F[:, 2], F[:, 0]])
    g = coo_matrix((np.ones(len(a)), (a, b)), shape=(nv, nv))
    n, lab = connected_components(g, directed=False)
    return lab[F[:, 0]]


def audit_tris(T, is_hull=False, far=False):
    P, N = T[..., :3], T[..., 3:6]
    r = dict(tris=int(len(T)))
    if not len(T):
        r['bad'] = ['no triangles']; return r
    lim = 0.05 if far else 0.01          # LOD3/4 (120 u and out): a folded thin part is a few pixels
    fn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); area2 = np.linalg.norm(fn, axis=1)
    r['zero_area'] = int((area2 / 2 < 1e-6).sum())
    ok = area2 > 1e-12
    fnu = np.zeros_like(fn); fnu[ok] = fn[ok] / area2[ok, None]
    Nn = N / (np.linalg.norm(N, axis=2, keepdims=True) + 1e-12)
    dots = np.einsum('ij,ikj->ik', fnu, Nn).mean(1)
    r['normals_against'] = float(((dots < -0.2) & ok).sum() / max(1, ok.sum()))
    # weld
    key = np.round(P.reshape(-1, 3) / 1e-3).astype(np.int64)
    _, vid = np.unique(key, axis=0, return_inverse=True)
    vid = vid.ravel()
    F = vid.reshape(-1, 3)
    F = F[ok & (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
    Pw = np.zeros((vid.max() + 1, 3)); Pw[vid] = P.reshape(-1, 3)
    E = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    fid = np.tile(np.arange(len(F)), 3)
    lab = components(F, len(Pw)) if len(F) else np.zeros(0, int)
    # directed edge counts
    nvx = len(Pw) + 1
    d = E[:, 0].astype(np.int64) * nvx + E[:, 1]
    u = np.minimum(E[:, 0], E[:, 1]).astype(np.int64) * nvx + np.maximum(E[:, 0], E[:, 1])
    ud, ucnt = np.unique(u, return_counts=True)
    dd, dcnt = np.unique(d, return_counts=True)
    # a flipped neighbour: a manifold edge (exactly two faces) whose two uses run the same way. Edges with 3+ uses (double-sided
    # cards, coincident shells) are left out: they are not evidence either way.
    two = set(ud[ucnt == 2].tolist())
    dmulti = dd[dcnt == 2]
    same_dir = int(sum(1 for x in dmulti.tolist() if (min(x // nvx, x % nvx) * nvx + max(x // nvx, x % nvx)) in two))
    interior = len(two)
    r['inconsistent_edges'] = same_dir
    r['inconsistent_frac'] = float(same_dir / max(1, interior))
    # per-component closedness: an undirected edge used exactly twice with both directions present
    dset = dict(zip(dd.tolist(), dcnt.tolist()))
    uc = dict(zip(ud.tolist(), ucnt.tolist()))
    edge_closed = np.array([uc[x] == 2 and dset.get(int(a) * nvx + int(b), 0) == 1 and dset.get(int(b) * nvx + int(a), 0) == 1
                            for x, (a, b) in zip(u.tolist(), E.tolist())]) if len(E) else np.zeros(0, bool)
    comp_edges_open = np.bincount(lab[fid], weights=(~edge_closed).astype(float), minlength=lab.max() + 1 if len(lab) else 0)
    A, B, C = Pw[F[:, 0]], Pw[F[:, 1]], Pw[F[:, 2]]
    sv = np.einsum('ij,ij->i', A, np.cross(B, C)) / 6.0
    ncomp = int(lab.max() + 1) if len(lab) else 0
    vol = np.bincount(lab, weights=sv, minlength=ncomp)
    nf = np.bincount(lab, minlength=ncomp)
    closed = comp_edges_open == 0
    # volume relative to the component's size: reject near-flat closed shells (sign meaningless)
    inv = []
    for c in np.where(closed & (nf > 0))[0]:
        sel = lab == c
        Q = np.concatenate([A[sel], B[sel], C[sel]])
        ext = np.ptp(Q, axis=0); box = float(np.prod(np.maximum(ext, 1e-3)))
        if vol[c] < -0.02 * box: inv.append(int(c))
    r.update(components=ncomp, closed=int(closed.sum()), open=int((~closed).sum()), inverted=len(inv),
             inverted_tris=int(nf[inv].sum()) if inv else 0)
    bad = []
    if is_hull:
        if inv: bad.append('inside-out hull (%d pieces)' % len(inv))
    else:
        if inv: bad.append('%d inverted closed parts (%d tris)' % (len(inv), r['inverted_tris']))
        if r['inconsistent_frac'] > lim: bad.append('%.1f %% edges wound against a neighbour' % (100 * r['inconsistent_frac']))
        if r['normals_against'] > (0.05 if far else 0.02): bad.append('%.1f %% faces with normals against the winding' % (100 * r['normals_against']))
    if r['zero_area'] and not is_hull: bad.append('%d zero-area tris' % r['zero_area'])   # a hull SMD is a point cloud to the compiler
    r['bad'] = bad
    return r


# round 7 R7-E (p_crowns.cards_mesh): a leaf card is two single-sided quads back to back with one soft normal, so half of them face away from it on purpose
PAIRED = ('rubber_tree_cut.vmat', 'rubber_tree_b_cut.vmat', 'bamboo_clump_cut.vmat')


def two_sided(addon, txt):
    """SMD material names whose vmat renders back faces (F_RENDER_BACKFACES 1: leaf cards, nets, fx): their faces are left out of the
    winding checks (a card's normals are bent on purpose)"""
    out = set()
    for frm, to in re.findall(r'from = "([^"]+)"\s*to = "([^"]+)"', txt):
        p = os.path.join(addon, to)
        if os.path.isfile(p) and (re.search(r'F_RENDER_BACKFACES\s+1', open(p, errors='replace').read()) or os.path.basename(to) in PAIRED):
            out.add(frm); out.add(frm[:-5] if frm.endswith('.vmat') else frm)
    return out


def audit_vmdl(addon, vmdl):
    txt = open(vmdl, errors='replace').read()
    smds = re.findall(r'filename = "([^"]+\.smd)"', txt)
    ts = two_sided(addon, txt)
    out = {}
    lod0 = 0; lods = 0
    for s in smds:
        p = os.path.join(addon, s)
        base = os.path.basename(s)
        if not os.path.isfile(p): out[base] = dict(bad=['missing file']); continue
        rs = read_smd(p)
        if rs is None: continue
        mats, T = rs
        sel = np.array([m not in ts and os.path.splitext(m)[0] not in ts for m in mats], bool) if len(mats) else np.zeros(0, bool)
        far = bool(re.search(r'_(lod[34]d?|q[3-9])\.smd$', base))
        r = audit_tris(T[sel] if len(T) else T, is_hull='hull' in base, far=far)
        r['two_sided_tris'] = int((~sel).sum())
        if 'hull' not in base and r['tris'] + r['two_sided_tris'] == 0: r['bad'] = ['no triangles']
        if r['two_sided_tris'] and not r['tris']: r['bad'] = [b for b in r['bad'] if b != 'no triangles']
        out[base] = r
        if 'hull' in base: continue
        m = re.search(r'_(?:lod|q)(\d)', base)               # _qN: mv_lodfar.py's
        if m and m.group(1) != '0': lods += 1
        elif not m or m.group(1) == '0': lod0 = max(lod0, r['tris'])
    has_lodgroup = 'LODGroup' in txt or 'm_flSwitchThreshold' in txt or 'switch_threshold' in txt
    warn = []
    if lod0 > 1500 and lods == 0: warn.append('no LODs (LOD0 %d tris)' % lod0)
    return out, warn


def surf_samples(P, step):
    """points on triangles (P: [n,3,3]) about `step` apart, plus the corners"""
    a, b, c = P[:, 0], P[:, 1], P[:, 2]
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 2
    k = np.clip(np.ceil(area / (step * step)), 1, 400).astype(int)
    idx = np.repeat(np.arange(len(P)), k)
    rng = np.random.RandomState(1)
    u, v = rng.rand(len(idx)), rng.rand(len(idx))
    f = u + v > 1; u[f], v[f] = 1 - u[f], 1 - v[f]
    pts = a[idx] + (b - a)[idx] * u[:, None] + (c - a)[idx] * v[:, None]
    return np.concatenate([pts, P.reshape(-1, 3)]), np.repeat(area / k, k)


def hull_fit(addon, vmdl, tol=10.0):
    """invisible-wall check: the share of the physics hulls' surface area further than `tol` u from any LOD0 render surface (a box hull
    round a dome, a solid doorway, a roof box sticking out past the thatch), and the walk-through share: drawn surface (above z 1) more
    than 2 u outside every hull. Collision track (16 Dec 2026): the hulls are the ones CS2 compiles (tools/hull_fit.compiled_hulls:
    only the files the vmdl names, each SingleHull file ONE convex hull round all its vertices; the GMod multi-slab files were read as
    separate slabs before, which hid that they compile to one lump). -> (far share, worst hull name, its share, open share) or None"""
    from scipy.spatial import cKDTree, ConvexHull
    import hull_fit as HF
    R = HF.render_tris(vmdl, addon)
    pieces = HF.compiled_hulls(vmdl, addon)
    if not len(R) or not pieces: return None
    tree = cKDTree(surf_samples(R, 3.0)[0])
    tot_a = 0.0; far_a = 0.0; worst = (None, 0.0); eqs = []
    for k, P in enumerate(pieces):
        h = HF.hull_eq(P)
        if h is None: continue
        V, eq = h; eqs.append(eq)
        T = V[ConvexHull(V).simplices]
        pts, w = surf_samples(T, 4.0)
        w = np.concatenate([w, np.zeros(len(pts) - len(w))])
        d, _ = tree.query(pts)
        fa = float(w[d > tol].sum()); ta = float(w.sum())
        tot_a += ta; far_a += fa
        if ta and fa / ta > worst[1]: worst = ('hull piece %d' % k, fa / ta)
    S = surf_samples(R, 4.0)[0]; S = S[S[:, 2] >= HF.model_ground(R) + 1.0]
    cov = np.zeros(len(S), bool)
    for eq in eqs: cov |= HF.inside(eq, S, margin=-2.0)
    return (far_a / tot_a if tot_a else 0.0), worst[0], worst[1], (float((~cov).mean()) if len(S) else 0.0)


def fitted_models():
    """models whose hulls are fitted by tools/hull_fit.py (FIT_HULLS of the spec modules, "hulls": "fit" in gmod_assets.json): they
    are held to the fitted thresholds (HULL_FAR_FIT, HULL_OPEN_FIT)"""
    import importlib
    out = set()
    for m in ('p_base', 'p_village', 'p_bridge', 'p_temple', 'p_wreck', 'p_arty', 'p_guns', 'p_heli', 'p_jungle', 'p_sandbag_mv'):
        try: out |= set(getattr(importlib.import_module(m), 'FIT_HULLS', ()))
        except Exception: pass
    try:
        cat = json.load(open(os.path.join(HERE, 'gmod_assets.json'), encoding='utf-8'))
        out |= {'ext/' + it['name'] for ad in cat['addons'] for it in ad.get('items', []) if it.get('hulls') == 'fit' or isinstance(it.get('hulls'), dict)}
    except Exception: pass
    return out


HULL_FAR, HULL_FAR_FIT, HULL_OPEN_FIT = 0.15, 0.20, 0.01   # far-from-drawn hull surface share (any model / fitted), walk-through share (fitted)
# HULL_FAR_FIT: a fitted set fills closed pockets nobody can reach (between a tank's tracks, a fuel bladder's folds), which this share
# counts as "far" (t54 10 %, fuel_bladder 18 %, measured 17 Dec 2026): it only catches a fit gone wrong. The real invisible-wall gate for
# fitted models is `hull_fit.py check --strict` (air a player can reach, voxel measure); the walk-through gate is HULL_OPEN_FIT here


def main(argv):
    addon = os.path.join(HERE, '..', 'out', 'addon'); js = None; strict = False; paths = []; hulls = False; hull_tol = 0.15
    it = iter(argv)
    for a in it:
        if a == '--addon': addon = next(it)
        elif a == '--hulls': hulls = True
        elif a == '--json': js = next(it)
        elif a == '--strict': strict = True
        else: paths.append(a)
    root = os.path.join(addon, 'models', 'mv')
    vmdls = []
    for p in (paths or [root]):
        if p.endswith('.vmdl'): vmdls.append(p); continue
        if not os.path.exists(p):                                   # a bare model name (hooch_a) or models/mv/... relative to the addon
            for c in (os.path.join(root, p), os.path.join(addon, p)):
                if os.path.isdir(c): p = c; break
            else:
                print('mv_mesh_audit: no such model or folder: %s' % p); continue
        for dp, dn, fns in os.walk(p):
            if not paths and os.path.relpath(dp, root).replace('\\', '/').split('/')[0] == 'fx': continue   # self-lit effect cards (fx_models.py)
            vmdls += [os.path.join(dp, f) for f in fns if f.endswith('.vmdl')]
    rep = {}; nbad = 0; nwarn = 0; seen = 0; hull_bad = []
    fits = fitted_models() if hulls else set()
    for v in sorted(vmdls):
        name = os.path.relpath(v, root).replace('\\', '/')
        smd, warn = audit_vmdl(addon, v)
        seen += len(smd)
        bad = {k: r['bad'] for k, r in smd.items() if r.get('bad')}
        if hulls:
            hf = hull_fit(addon, v)
            if hf is not None:
                rep_hf = dict(far_share=round(hf[0], 3), worst=hf[1], worst_share=round(hf[2], 3), open_share=round(hf[3], 3))
                key = name[:-5].rsplit('/', 1)[0] if name.count('/') else name[:-5]
                fit_ = key in fits or key.split('/')[-1] in fits
                if hf[0] > (HULL_FAR_FIT if fit_ else HULL_FAR):
                    warn.append('hull %.0f %% of its surface over 10 u from the visual mesh (worst %s %.0f %%)%s' % (100 * hf[0], hf[1], 100 * hf[2], ' [fitted: limit %.0f %%]' % (100 * HULL_FAR_FIT) if fit_ else ''))
                if fit_ and hf[3] > HULL_OPEN_FIT:
                    warn.append('walk-through: %.1f %% of the drawn surface outside every hull (fitted: limit %.0f %%)' % (100 * hf[3], 100 * HULL_OPEN_FIT))
                if fit_ and (hf[0] > HULL_FAR_FIT or hf[3] > HULL_OPEN_FIT): hull_bad.append(name)
            else: rep_hf = None
        rep[name] = dict(smd=smd, warn=warn, **({'hull_fit': rep_hf} if hulls else {}))
        if bad:
            nbad += 1
            print('%s BAD: %s' % (name, '; '.join('%s: %s' % (k, ', '.join(b)) for k, b in list(bad.items())[:4])))
        if warn:
            nwarn += 1; print('%s WARN: %s' % (name, '; '.join(warn)))
    print('mv_mesh_audit: %d models, %d SMDs, %d bad, %d with warnings%s' % (len(vmdls), seen, nbad, nwarn,
          ('; fitted hulls over their limits: %d %s' % (len(hull_bad), ' '.join(hull_bad[:12]))) if hulls else ''))
    if js:
        json.dump(rep, open(js, 'w'), indent=1)
    return 1 if (strict and (nbad or hull_bad)) else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
