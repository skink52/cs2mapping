"""Faithful LODs for static props: LOD1..LOD4 decimated from LOD0 itself (vertex clustering with a quadric per cell; corners keep their
face's normal and get UVs re-projected through the face's own UV mapping, so tiled stock textures and hard edges hold; corners are then
shared per cluster and LOD0 chart). A swap moves
the surface by about a cell at most; each level's cell is the largest that stays within its error budget (MAX_CELL, about a pixel at the
distance it switches in) while aiming for TARGET of LOD0's triangles. Thresholds 20/60/120/240 (ModelDoc's default scale; 20 was where
the old unfaithful LOD1 pops were seen at ~300 u).
Why: tw22-24 pushed every switch 16x out (LOD_SCALE) because the old generated LOD1s weren't copies of LOD0, so the map drew ~18M
triangles of LOD0 props whenever you looked across no man's land.
Props whose geometry is thinner than a cell (barbed wire) keep their generated LOD1 (`--keep-lod1`), switched at 30.
Lightmap cost (tw34): the baker charts every LOD of every lightmapped instance, so LOD vertices are shared (share_corners) and
lightmapped props (`--lightmapped-from <vmap>`: prop_static bakelighting 1) keep the two LODs that draw the fewest triangles (best_pair); light-probed props keep all.
UV clamp (18 Dec 2026, mg_monsoon overhaul 5): each material is clamped to its OWN LOD0 UV bounds, not 0..1. The 0..1 clamp of 13 Nov
flattened every tiled or offset UV (GMod MDL leaf cards run v -1..0): rs_bamboo_bundle's LOD1-4 kept 1 % of their leaf area.
Switch thresholds are a screen-size number (CS2 / ValveResourceFormat ComputeLodMetric: metric = 100 x distance to the bounds centre
/ (H x cot(vfov/2) x instance scale)): K = 14.4 u per unit at 1920x1080, 19.2 at 2560x1440, and one pixel at the switch is t / 50 u
whatever the model's size or the resolution. `--screen auto|foliage|hard` (or screen_thresholds()) sets each LOD's threshold from its
measured p95 surface error (budget 1 px foliage, 1.5 px hard surface) with class floors (foliage 120 / 240 / 480: about 1,730 /
3,460 / 6,910 u at 1080p) and never earlier than THRESH; a LOD that would switch past the 9,000 u fog at 1080p is left out.
Without --screen the fixed THRESH stay (mg_trenchwarfare's builds).
usage: python3 tools/lod_decimate.py <addon root> <out root> <model dir under models/> [...] [--keep-lod1 name,name] [--lightmapped-from vmap]
                                     [--screen auto|foliage|hard]
       writes <out>/models/.../<name>_lod1d.smd, _lod2d.smd and the rewritten <name>.vmdl"""
import os, re, sys
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

THRESH = (20.0, 60.0, 120.0, 240.0)
MAX_CELL = (0.5, 1.6, 3.2, 6.5)
TARGET = (0.35, 0.12, 0.04, 0.015)
KEEP_THRESH = 30.0
FAR = 400.0             # best_pair: far edge of the last band
MIN_GAIN = 0.8          # a LOD must have at most this share of the previous LOD's triangles, else it's left out
# screen-size thresholds (OVERHAUL_5_LODS.md): d = t x K x instance scale, K = H x cot(vfov/2) / 100 (CS2 fov 90 across 4:3: cot = 4/3)
K_1080, K_1440 = 14.4, 19.2
FOG = 9000.0            # mg_monsoon's fog end: a LOD switching beyond it at 1080p is never seen
FOLIAGE = re.compile(r'(^|/)(rs_(?!bamboo_wall)|foliage|banyan|bamboo_clump|elephant_grass|reeds|rice_clump|rice_row|dead_tree|root_|rubber_tree)')
FLOOR = {'foliage': (120.0, 240.0, 480.0, 960.0), 'hard': (0.0, 0.0, 0.0, 0.0)}
BUDGET_PX = {'foliage': 1.0, 'hard': 1.5}     # p95 surface error allowed at the switch, in pixels (1 px = t / 50 u)


def lod_class(name):
    return 'foliage' if FOLIAGE.search(name.replace('\\', '/')) else 'hard'


def screen_thresholds(errs, cls, base=THRESH):
    """errs: p95 surface error (u) of LOD1.. against LOD0 -> [threshold or None (left out), ...]. t_k = max(class floor, 50 x p95 /
    budget px, 1.5 x the previous kept threshold, base[k]) rounded up to 5; None when t_k x K_1080 passes the fog"""
    out, prev = [], 0.0
    for k, e in enumerate(errs):
        t = max(FLOOR[cls][min(k, 3)], 50.0 * float(e) / BUDGET_PX[cls], prev * 1.5, base[min(k, len(base) - 1)])
        t = float(np.ceil(t / 5.0 - 1e-9) * 5.0)
        if t * K_1080 > FOG: out.append(None); continue
        out.append(t); prev = t
    return out


def surface_p95(A0, P1, n=40000, seed=1):
    """p95 symmetric surface distance between LOD0 (per-corner rows [nf,3,8]) and a LOD's triangles P1 [m,3,3]: area-weighted samples
    plus corners on each side, nearest sample on the other (the measure OVERHAUL_5_LODS.md's lod_dev.py used)"""
    from scipy.spatial import cKDTree
    rng = np.random.default_rng(seed)
    def smp(P):
        a, b, c = P[:, 0], P[:, 1], P[:, 2]
        ar = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
        if not len(P) or ar.sum() <= 0: return P.reshape(-1, 3)
        k = rng.choice(len(P), size=n, p=ar / ar.sum())
        u, v = rng.random(n), rng.random(n); m = u + v > 1; u[m], v[m] = 1 - u[m], 1 - v[m]
        return np.vstack([a[k] + u[:, None] * (b[k] - a[k]) + v[:, None] * (c[k] - a[k]), P.reshape(-1, 3)])
    S0, S1 = smp(A0[:, :, :3]), smp(np.asarray(P1))
    if not len(S1): return float('inf')
    d = np.concatenate([cKDTree(S0).query(S1)[0], cKDTree(S1).query(S0)[0]])
    return float(np.percentile(d, 95))


MIN_AREA = 0.7          # a LOD whose any material (over 2 % of LOD0's area) keeps less of its surface area is left out: thin parts
                        # (bamboo culms, a truck's canvas, mangrove bark) collapse under clustering and vanish at the switch


def area_kept(A, fm, OP, OM):
    """-> (worst kept share of surface area over LOD0's materials that hold over 2 % of its area, that material's index)"""
    def ar(P): return 0.5 * np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1)
    a0, a1 = ar(A[:, :, :3]), ar(np.asarray(OP)) if len(OP) else np.zeros(0)
    n = int(max(fm.max(), np.max(OM) if len(OM) else 0)) + 1
    s0 = np.bincount(fm, a0, n); s1 = np.bincount(np.asarray(OM, np.int64), a1, n) if len(OM) else np.zeros(n)
    big = s0 > 0.02 * s0.sum()
    r = np.where(big, s1 / np.maximum(s0, 1e-12), np.inf)
    return float(r.min()), int(r.argmin())


def uv_bounds(A, fm, nmat):
    """per material: (lo[2], hi[2]) of its LOD0 UVs; write_smd clamps each LOD's UVs to these"""
    lo = np.zeros((nmat, 2)); hi = np.ones((nmat, 2))
    for m in range(nmat):
        sel = A[fm == m][:, :, 6:8].reshape(-1, 2)
        if len(sel): lo[m], hi[m] = sel.min(0), sel.max(0)
    return lo, hi


def read_smd(path):
    head, mats, rows = [], [], []
    with open(path) as f:
        lines = f.read().split('\n')
    i = lines.index('triangles'); head = lines[:i + 1]; i += 1
    while i < len(lines) and lines[i].strip() != 'end':
        mat = lines[i].strip()
        for k in range(3):
            v = lines[i + 1 + k].split()
            rows.append([float(x) for x in v[1:9]]); mats.append(mat)
        i += 4
    A = np.array(rows).reshape(-1, 3, 8)
    return head, np.array(mats).reshape(-1, 3)[:, 0], A


def charts(A):
    """LOD0 chart per face: faces sharing a corner with the same position, normal and UV"""
    C = A.reshape(-1, 8); nf = len(A)
    _, inv = np.unique(np.round(C, 4), axis=0, return_inverse=True); inv = inv.ravel()
    g = coo_matrix((np.ones(3 * nf), (np.repeat(np.arange(nf), 3), inv)), shape=(nf, inv.max() + 1)).tocsr()
    return connected_components(g @ g.T, directed=False)[1]


def mesh_charts(P, N, UV):
    if not len(P): return 0
    return charts(np.concatenate([P, N, UV], 2)).max() + 1


def weld_pos(A, fm, cl=None):
    """per-corner rows -> shared positions per material (UV and normal seams ignored: corners keep their own normal, UVs are
    re-projected). Materials never merge, so decal quads keep their offset from the surface under them (no z-fighting)."""
    C = A.reshape(-1, 8); M = np.repeat(fm, 3)
    if cl is not None: M = M * 1000 + np.asarray(cl).reshape(-1)       # corner labels (e.g. skin bone): never welded or clustered across labels
    _, first, inv = np.unique(np.concatenate([np.round(C[:, :3], 3), M[:, None]], 1), axis=0, return_index=True, return_inverse=True)
    return C[first, :3], inv.ravel().reshape(-1, 3), M[first]


def cluster(P, F, A, fm, cell, VM, CH, ret_labels=False):
    """P: welded positions, F: faces into P, A: original per-corner rows [nf,3,8], fm: face material, VM: vertex material,
    CH: LOD0 chart per corner [nf,3] (faces welded by position + normal + UV)"""
    q = np.floor((P - P.min(0)) / cell).astype(np.int64)
    _, cid = np.unique(np.concatenate([q, VM[:, None]], 1), axis=0, return_inverse=True); cid = cid.ravel(); nc = cid.max() + 1
    a, b, c = P[F[:, 0]], P[F[:, 1]], P[F[:, 2]]
    nrm = np.cross(b - a, c - a); area = np.linalg.norm(nrm, axis=1)
    nrm = nrm / np.maximum(area, 1e-12)[:, None]; dd = -(nrm * a).sum(1)
    Q = np.zeros((nc, 3, 3)); bq = np.zeros((nc, 3))
    for k in range(3):
        cc = cid[F[:, k]]
        np.add.at(Q, cc, area[:, None, None] * nrm[:, :, None] * nrm[:, None, :])
        np.add.at(bq, cc, -(area * dd)[:, None] * nrm)
    cnt = np.bincount(cid, minlength=nc).astype(float)
    mean = np.zeros((nc, 3)); np.add.at(mean, cid, P); mean /= cnt[:, None]
    reg = (np.trace(Q, axis1=1, axis2=2) * 0.05 + 1e-9)[:, None, None] * np.eye(3)
    NP = np.linalg.solve(Q + reg, (bq + reg[:, 0, 0][:, None] * mean)[..., None])[..., 0]
    NP = mean + np.clip(NP - mean, -cell * 0.75, cell * 0.75)
    NF = cid[F]
    keep = (NF[:, 0] != NF[:, 1]) & (NF[:, 1] != NF[:, 2]) & (NF[:, 2] != NF[:, 0])
    idx = np.nonzero(keep)[0]
    # one face per cluster triangle AND winding: the key is the cyclic rotation starting at the lowest index, not the sorted triple, so
    # the two sides of a double-sided sheet stay two faces (sorting merged them: one side see-through from LOD1 on, the Mi-8's
    # 610c8fb0 panels, 18 Dec 2026)
    T_ = NF[idx]; r_ = np.argmin(T_, 1)
    T_ = np.stack([T_[np.arange(len(T_)), (r_ + j) % 3] for j in range(3)], 1)
    _, u = np.unique(T_, axis=0, return_index=True); idx = idx[np.sort(u)]
    # new triangle per surviving original face: positions from the clusters, each corner keeps the face's own normal,
    # UVs re-projected through the face's own (planar) UV mapping, so tiled stock textures stay at their scale
    out_P = NP[NF[idx]]                                          # [m,3,3]
    o = A[idx]; p0, p1, p2 = o[:, 0, :3], o[:, 1, :3], o[:, 2, :3]
    e1, e2 = p1 - p0, p2 - p0
    d11 = (e1 * e1).sum(1); d12 = (e1 * e2).sum(1); d22 = (e2 * e2).sum(1); den = d11 * d22 - d12 * d12
    den = np.where(np.abs(den) < 1e-12, 1e-12, den)
    UVo = o[:, :, 6:8]; out_UV = np.zeros((len(idx), 3, 2))
    for k in range(3):
        r = out_P[:, k] - p0; r1 = (r * e1).sum(1); r2 = (r * e2).sum(1)
        w1 = (d22 * r1 - d12 * r2) / den; w2 = (d11 * r2 - d12 * r1) / den; w0 = 1 - w1 - w2
        out_UV[:, k] = w0[:, None] * UVo[:, 0] + w1[:, None] * UVo[:, 1] + w2[:, None] * UVo[:, 2]
    out_N = o[:, :, 3:6]
    fn = np.cross(out_P[:, 1] - out_P[:, 0], out_P[:, 2] - out_P[:, 0])
    ok = (fn * out_N.sum(1)).sum(1) > 1e-9                       # drop faces that flipped or collapsed
    idx, out_P, out_N, out_UV = idx[ok], out_P[ok], out_N[ok], out_UV[ok]
    out_N, out_UV = share_corners(NF[idx], CH[idx], out_N, out_UV, np.linalg.norm(fn[ok], axis=1))
    if ret_labels:
        vm_c = np.zeros(nc, np.int64); vm_c[cid] = VM
        return out_P, out_N, out_UV, fm[idx], NP, (vm_c[NF[idx]] % 1000)
    return out_P, out_N, out_UV, fm[idx], NP


def share_corners(NF, CH, N, UV, area):
    """one normal + UV per output vertex (cluster x LOD0 chart), so each surface stays one connected piece: the lightmap baker charts
    every LOD of every lightmapped instance, and per-face corners made each triangle its own chart (tw31: 5.6M charts, bake out of
    memory). LOD0's UV/normal seams are kept; the UV is the area-weighted mean of the faces' re-projections."""
    nf = len(NF)
    if not nf: return N, UV
    _, key = np.unique(np.stack([NF.ravel(), np.repeat(CH, 3)], 1), axis=0, return_inverse=True); key = key.ravel(); nk = key.max() + 1
    n = N.reshape(-1, 3); uv = UV.reshape(-1, 2); w = np.repeat(area, 3)
    sn = np.zeros((nk, 3)); np.add.at(sn, key, n * w[:, None]); sn /= np.maximum(np.linalg.norm(sn, axis=1), 1e-12)[:, None]
    su = np.zeros((nk, 2)); sw = np.zeros(nk); np.add.at(su, key, uv * w[:, None]); np.add.at(sw, key, w); su /= np.maximum(sw, 1e-12)[:, None]
    return sn[key].reshape(nf, 3, 3), su[key].reshape(nf, 3, 2)


def write_smd(path, head, mats, P, N, UV, fmat, uv_lim=None):
    out = list(head)
    # atlas materials (not build_prop's tiling 'stock_*' ones): a cluster corner re-projected through its face's mapping can land a
    # little outside the chart and would sample the far side of the atlas; clamp it (13 Nov 2026, up to 0.02 at LOD4).
    # uv_lim = uv_bounds(LOD0): each material to its own LOD0 UV range (18 Dec 2026). A 0..1 clamp wiped every tiled / offset UV
    # (GMod leaf cards at v -1..0 all sampled one transparent row: the bamboo canopy vanished from LOD1 on). None: 0..1 (old callers).
    UV = np.array(UV, float)
    atlas = np.array([not str(mats[m]).startswith('stock_') for m in fmat], bool) if len(fmat) else np.zeros(0, bool)
    if atlas.any():
        fm_ = np.asarray(fmat)
        lo, hi = (np.zeros((len(mats), 2)), np.ones((len(mats), 2))) if uv_lim is None else uv_lim
        UV[atlas] = np.clip(UV[atlas], lo[fm_[atlas]][:, None, :], hi[fm_[atlas]][:, None, :])
    N = np.array(N, float)
    if len(N):                                                  # normals that cancelled out in a cluster (under 0.5 long): the face's own (23 Dec 2026, supply_crate)
        l_ = np.linalg.norm(N, axis=2); q_ = np.asarray(P, float); g_ = np.cross(q_[:, 1] - q_[:, 0], q_[:, 2] - q_[:, 0]); g_ /= np.maximum(np.linalg.norm(g_, axis=1), 1e-9)[:, None]
        N[l_ < 0.5] = np.repeat(g_[:, None], 3, 1)[l_ < 0.5]
    for f in range(len(P)):
        out.append(mats[fmat[f]])
        for k in range(3):
            out.append('0 %.4f %.4f %.4f %.4f %.4f %.4f %.5f %.5f' % (P[f, k, 0], P[f, k, 1], P[f, k, 2], N[f, k, 0], N[f, k, 1], N[f, k, 2], UV[f, k, 0], UV[f, k, 1]))
    out.append('end'); out.append('')
    open(path, 'w', newline='\n').write('\n'.join(out))


def deviation(P0, F0, P1):
    """p95 distance from original vertices to the nearest decimated vertex (cheap proxy for surface error)"""
    from scipy.spatial import cKDTree
    d, _ = cKDTree(P1).query(P0)
    return float(np.percentile(d, 95))


def vmdl_rewrite(text, name, rel_dir, meshes, thresholds):
    rmf = ''
    for m in meshes:
        rmf += ('\t\t\t\t\t{\n\t\t\t\t\t\t_class = "RenderMeshFile"\n\t\t\t\t\t\tname = "%s"\n\t\t\t\t\t\tfilename = "%s/%s.smd"\n\t\t\t\t\t\timport_scale = 1.0\n'
                '\t\t\t\t\t\timport_filter =\n\t\t\t\t\t\t{\n\t\t\t\t\t\t\texclude_by_default = false\n\t\t\t\t\t\t\texception_list = [  ]\n\t\t\t\t\t\t}\n\t\t\t\t\t},\n') % (m, rel_dir, m)
    groups = ''
    for m, t in zip(meshes, thresholds):
        groups += ('\t\t\t\t\t{\n\t\t\t\t\t\t_class = "LODGroup"\n\t\t\t\t\t\tmesh_references =\n\t\t\t\t\t\t[\n\t\t\t\t\t\t\t{\n'
                   '\t\t\t\t\t\t\t\tmesh_name = "%s"\n\t\t\t\t\t\t\t\tcopy_and_simplify = false\n\t\t\t\t\t\t\t},\n\t\t\t\t\t\t]\n'
                   '\t\t\t\t\t\tswitch_threshold = %.1f\n\t\t\t\t\t},\n') % (m, t)
    rml = '\t\t\t{\n\t\t\t\t_class = "RenderMeshList"\n\t\t\t\tchildren =\n\t\t\t\t[\n%s\t\t\t\t]\n\t\t\t},\n' % rmf
    lgl = '\t\t\t{\n\t\t\t\t_class = "LODGroupList"\n\t\t\t\tchildren =\n\t\t\t\t[\n%s\t\t\t\t]\n\t\t\t},\n' % groups
    if len(meshes) < 2: lgl = ''   # one group draws the same and only earns "Only a single LOD group specified" (BUILD_LOG_1)
    blk = lambda cls: re.compile(r'\t\t\t\{\n\t\t\t\t_class = "%s"\n.*?\n\t\t\t\},\n' % cls, re.S)
    assert blk('RenderMeshList').search(text), 'no RenderMeshList in ' + name
    text = blk('LODGroupList').sub('', text)
    return blk('RenderMeshList').sub(lambda m: rml + lgl, text, count=1)


def best_pair(made, n0):
    """two LODs with the fewest triangles drawn, props assumed spread evenly over the ground (band weight ~ threshold^2)"""
    def cost(pair):
        edges = [0.0] + [t for _, t, _ in pair] + [FAR]; tris = [n0] + [len(r[0]) for _, _, r in pair]
        return sum(n * (b * b - a * a) for n, a, b in zip(tris, edges[:-1], edges[1:]))
    pairs = [(a, b) for i, a in enumerate(made) for b in made[i + 1:]]
    return list(min(pairs, key=cost))


def lightmapped(vmap):
    """model names placed as prop_static with bakelighting 1 (most of their instances)"""
    import dmx
    n = {}
    def walk(e):
        for c in e.get('children') or []:
            if c.type == 'CMapEntity':
                ep = c.get('entity_properties')
                if ep.get('classname') == 'prop_static' and ep.get('model'):
                    k = os.path.basename(ep.get('model'))[:-5]; v = n.setdefault(k, [0, 0]); v[ep.get('bakelighting') == '1'] += 1
            walk(c)
    walk(dmx.DMX.load(vmap).root.get('world'))
    return {k for k, (a, b) in n.items() if b > a}


def process(addon, out, mdir, keep, lm=(), screen=None):
    """screen: None keeps THRESH; 'auto' / 'foliage' / 'hard' sets the thresholds from each LOD's error (screen_thresholds)"""
    name = os.path.basename(mdir.rstrip('/'))
    src = os.path.join(addon, 'models', mdir); dst = os.path.join(out, 'models', mdir); os.makedirs(dst, exist_ok=True)
    rel = 'models/' + mdir.strip('/')
    vm = open(os.path.join(src, name + '.vmdl')).read()
    l0 = name + '_lod0' if os.path.exists(os.path.join(src, name + '_lod0.smd')) else name
    head, fm_names, A = read_smd(os.path.join(src, l0 + '.smd'))
    mats = sorted(set(fm_names)); mi = {m: i for i, m in enumerate(mats)}; fm = np.array([mi[m] for m in fm_names])
    meshes, th, report = [l0], [0.0], ['lod0 %d (%d charts)' % (len(A), charts(A).max() + 1)]
    if name in keep:
        meshes.append(name + '_lod1'); th.append(KEEP_THRESH); report.append('lod1 kept')
    else:
        P, F, VM = weld_pos(A, fm); CH = charts(A)
        prev = len(F); lo = 0.05
        made = []
        for k, (mc, t, tg) in enumerate(zip(MAX_CELL, THRESH, TARGET)):
            res = cluster(P, F, A, fm, mc, VM, CH); cell = mc
            if len(res[0]) < tg * len(A):                        # budget allows more than needed: smallest cell that reaches the target
                a_, b_ = lo, mc
                for _ in range(10):
                    mid = (a_ * b_) ** 0.5; r = cluster(P, F, A, fm, mid, VM, CH)
                    if len(r[0]) <= tg * len(A): b_, res, cell = mid, r, mid
                    else: a_ = mid
            OP, ON, OU, OM, NP = res; lo = cell
            if len(OP) > prev * MIN_GAIN: report.append('lod%d skipped (%d)' % (k + 1, len(OP))); continue
            ak, am = area_kept(A, fm, OP, OM)
            if ak < MIN_AREA: report.append('lod%d left out (%s keeps %.0f%% of its area)' % (k + 1, mats[am], 100 * ak)); break
            made.append((k, t, res)); prev = len(OP)
            report.append('lod%d %d (%.0f%%, cell %.2f, p95 %.2f u, %d charts)' % (k + 1, len(OP), 100.0 * len(OP) / len(A), cell, deviation(P, F, OP.reshape(-1, 3)), mesh_charts(OP, ON, OU)))
        if screen:
            cls = lod_class(rel) if screen == 'auto' else screen
            ts = screen_thresholds([surface_p95(A, r[0]) for _, _, r in made], cls, [THRESH[k] for k, _, _ in made])
            made = [(k, t2, r) for (k, _, r), t2 in zip(made, ts) if t2 is not None]
            report.append('%s thresholds %s' % (cls, '/'.join('%g' % t for _, t, _ in made)))
        if name in lm and len(made) > 2:
            made = best_pair(made, len(A)); report.append('lightmapped: lod%d + lod%d' % (made[0][0] + 1, made[1][0] + 1))
        lim = uv_bounds(A, fm, len(mats))
        for k, t, (OP, ON, OU, OM, NP) in made:
            mname = '%s_lod%dd' % (name, k + 1)
            write_smd(os.path.join(dst, mname + '.smd'), head, mats, OP, ON, OU, OM, lim)
            meshes.append(mname); th.append(t)
    open(os.path.join(dst, name + '.vmdl'), 'w', newline='\n').write(vmdl_rewrite(vm, name, rel, meshes, th))
    print('%-28s %s' % (name, ', '.join(report)))


if __name__ == '__main__':
    args = sys.argv[1:]; keep = set()
    if '--keep-lod1' in args:
        i = args.index('--keep-lod1'); keep = set(args[i + 1].split(',')); del args[i:i + 2]
    lm = set()
    if '--lightmapped-from' in args:
        i = args.index('--lightmapped-from'); lm = lightmapped(args[i + 1]); del args[i:i + 2]
    screen = None
    if '--screen' in args:
        i = args.index('--screen'); screen = args[i + 1]; del args[i:i + 2]
        assert screen in ('auto', 'foliage', 'hard'), '--screen auto|foliage|hard'
    addon, out = args[0], args[1]
    for d in args[2:]: process(addon, out, d, keep, lm, screen)
