"""Our own LOD chain for the stock hr_aztec banyans (overhaul 2 point 11, perf track, 16 Dec 2026).

usage: python lod_banyan.py [--addon out/addon] [--src out/banyan_src] [--props out/props.json] [--report out/banyan_lods.json] [names...]
       python lod_banyan.py --check-compiled [game addon]   (after the asset compile, before the map compile: exit 1 on a missing .vmdl_c)
       python lod_banyan.py --stock [--addon ..] [--src ..] [--props ..] [--report out/stock_lods.json] [names...]
                            (overhaul 5, OVERHAUL_5_STOCK.md K5: LOD wrappers for the 11 heavy hr_aztec stone pieces, STOCK_HEAVY, under
                            models/mv/stock_lod/<name>/, the stock skins (MaterialGroupList) copied over; a model with more than one
                            render mesh is skipped)
       python lod_banyan.py --far [threshold] [names...]   (overhaul 6 W2: append a far LOD, default threshold FAR_T, to each copy's
                            chain; the meshes already there are not touched; report out/banyan_far_lods.json)
       python lod_banyan.py --pixel [--dry] [--addon ..] [names...]   (perf round, 22 Dec 2026: pixel-gated LODs from PIX_STEPS, today
                            medium_03's 32 / 100 chain; GPU A/B gate PIX_GATE; report out/banyan_pixel_lods.json; MV_BANYAN_PIXEL=0 = dry;
                            the plain run re-applies PIX_STEPS after build(), byte-identical, so BUILD.md 1d keeps the chain)
       (default: the six banyans mg_monsoon places, mv_stock.BANYAN_L / _M / _S)

Why: the stock banyans have ONE LOD (docs/SKYBOX_PERF.md): 4.6-25 k triangles drawn at any distance, 6.5 M of the 11 M triangles a
player draws from the flags (check_world 10, LOD-aware). Fading or thinning them opens sightlines or thins the jungle where people
fight; LODs do neither.

What it makes, per banyan, under models/mv/foliage_banyan/<name>/ (the path holds 'foliage', so mv_places light-probes it like the
stock model, and 'banyan', so every tree rule still applies):
- LOD0 = the stock model itself, decompiled by Source 2 Viewer (C:/source2/apps/s2v_cli_*/Source2Viewer-CLI.exe -d): the same
  vertex data (position, normal, tangent, vertex colour, both UV sets), the same faces, the same stock materials, the same physics
  mesh (`*_phys.dmx`, surface prop Wood). Nothing is re-authored, so up close the tree is the stock tree.
- LOD1 (and LOD2 when it saves 20 % more): the leaf cards are kept whole (the stock leaf set is only 1.1-2.5 k triangles and a
  decimated card breaks up: the blocker named in SKYBOX_PERF.md); only the trunk and branches (85-90 % of the triangles) are
  decimated, by quadric edge collapse (fast_simplification), to the fewest triangles whose p95 surface deviation stays within
  BUDGET_PX (half a pixel) at the switch (one pixel there is threshold / 50 u at any resolution, OVERHAUL_5_LODS.md). Every attribute of a new corner is interpolated through the nearest original face
  that faces the same way (normal, tangent, colour and UV1 clamped to it, UV0 extrapolated as lod_decimate does so tiled bark keeps
  its scale), then shared per output vertex and LOD0 chart, so each surface stays one piece. (Vertex clustering, lod_decimate's
  method, was tried first: 51 % of the trunk at 2,500 u against 31 % for edge collapse at 800 u.)
- switch_threshold 80 / 160 (overhaul 5, 18 Dec 2026; were 32 / 100): CS2 switches by screen size, d = threshold x K x instance scale
  to the bounds centre, K = 14.4 u at 1920x1080 (1,152 / 2,304 u), 19.2 at 2560x1440 (1,536 / 3,072 u). Not yet calibrated in game.
- out/props.json gets each model's bounds (the stock model's), so placer / check_world / check_play size it like the stock one.

mv_places.World.prop() writes the LOD'd copy in place of the stock banyan when its .vmdl is in the addon (SWAP below); placement,
footprints, the rotor and roof rules and every random draw still use the stock model, so nothing moves. Without this tool's output
the map keeps the stock banyans.

Levels: generated (the LOD meshes, their triangle counts and p95 deviation in out/banyan_lods.json). Needs the model compile
(resourcecompiler), then the in-game check: no pop at 1,000 / 2,500 / 5,000 u, wind sway unchanged, bark not smeared.
AI-generated (Claude) for skink52.
"""
import os, sys, json, glob, re, shutil, subprocess
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dmx
import mv_stock as S

OUT = os.path.normpath(os.path.join(HERE, '..', 'out'))
CLI = sorted(glob.glob('C:/source2/apps/s2v_cli_*/Source2Viewer-CLI.exe'))
PAK = 'C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive/game/csgo/pak01_dir.vpk'
PREFIX = 'models/mv/foliage_banyan/'
LEAF_KEY = 'leaves'                       # the leaf-card face set's material (hr_ancient_banyan_leaves_01): kept whole
THRESH = (32.0, 100.0)                    # ov5 fix pass (review 5): back to 32 / 100. Overhaul 5 moved them to 80 / 160 without decimating again,
                                          # so LOD0 drew 2.5 x further for no gain (+0.22 M in the 3D skybox). 80 / 160 needs a rebuild at BUDGET_PX
AGG = (5.0, 7.0)
LOD_UNIT = 14.4                           # K: world units per threshold unit at 1920x1080 (check_world.LOD_UNIT; 19.2 at 1440p)
PIXEL = 2.0 * np.tan(np.radians(36.87)) / 1080.0    # world units per pixel per unit of distance at 1080p (CS2 fov 90 at 4:3 -> 73.7 deg vertical)
# LOD_UNIT x PIXEL = 1 / 50: one pixel at the switch is threshold / 50 u at any resolution (the screen-size metric)
BUDGET_PX = 0.5                           # decimation budget in pixels at the switch: 0.8 / 1.6 u at 80 / 160 (was 0.83 / 2.6 u at 32 / 100)
TARGET = (0.25, 0.12)               # aim for this share of the trunk's triangles
MIN_GAIN = 0.8
COINCIDE = 0.01                     # a LOD1 vertex this close to a LOD0 vertex of its chart keeps that vertex's attributes (fix pass)
MAX_PX = 4.0                        # (fix pass) no LOD0 trunk vertex more than 4 px off the LOD1 surface at the switch distance
COL_LIM, NRM_LIM = 0.02, 5.0        # (fix pass) colour / normal drift limits (p95) on LOD1 vertices that coincide with LOD0 ones


def stock_models():
    return S.BANYAN_L + S.BANYAN_M + S.BANYAN_S


def our_model(stock):
    n = stock.split('/')[-1][:-5]
    return PREFIX + '%s/%s.vmdl' % (n, n)


def swap_table(addon=None):
    """stock banyan -> our LOD'd copy, for the copies whose vmdl is in the addon (mv_places writes these)"""
    addon = addon or os.environ.get('MV_OUT') or os.path.join(OUT, 'addon')
    if os.environ.get('MV_BANYAN_LODS', '1') == '0': return {}
    return {m: our_model(m) for m in stock_models() if os.path.exists(os.path.join(addon, our_model(m)))}


# ---------------------------------------------------------------- decompile
def decompile(stock, src):
    n = stock.split('/')[-1][:-5]
    d = os.path.join(src, n)
    if os.path.exists(os.path.join(d, n + '.vmdl')): return d
    if not CLI: raise SystemExit('Source2Viewer-CLI.exe not found under C:/source2/apps/s2v_cli_*')
    os.makedirs(d, exist_ok=True)
    r = subprocess.run([CLI[-1], '-i', PAK, '-f', stock + '_c', '-d', '-o', d + '/'], capture_output=True, text=True)
    hits = glob.glob(os.path.join(d, '**', n + '.vmdl'), recursive=True)
    if not hits: raise SystemExit('decompile failed for %s: %s' % (stock, (r.stdout + r.stderr)[-400:]))
    for f in glob.glob(os.path.join(os.path.dirname(hits[0]), '*')):         # flatten models/props/... into <src>/<name>/
        if os.path.dirname(f) != d: shutil.move(f, os.path.join(d, os.path.basename(f)))
    return d


# ---------------------------------------------------------------- mesh io
ATTRS = ('position$0', 'normal$0', 'texcoord$0', 'tangent$0', 'color$0', 'texcoord$1')


def read_mesh(path):
    D = dmx.DMX.load(path)
    vd = [e for e in D.elements if e.type == 'DmeVertexData' and e.name == 'bind'][0]
    V = {}
    for a in ATTRS:
        val = vd.get(a)
        if val is None: continue
        idx = vd.get(a + 'Indices')
        arr = np.array(val, float)
        V[a] = arr[np.array(idx)] if idx is not None else arr
    sets = []
    for fs in [e for e in D.elements if e.type == 'DmeFaceSet']:
        f = np.array(fs.get('faces'))
        polys, cur = [], []
        for v in f:
            if v < 0:
                for k in range(1, len(cur) - 1): polys.append((cur[0], cur[k], cur[k + 1]))
                cur = []
            else: cur.append(v)
        mat = fs.get('material'); mat = mat.get('mtlName') if hasattr(mat, 'get') else str(mat)
        sets.append(dict(el=fs, mat=mat, F=np.array(polys, np.int64).reshape(-1, 3)))
    return D, vd, V, sets


def write_mesh(D, vd, V, sets, path):
    n = len(V['position$0'])
    for a in ATTRS:
        if a not in V: continue
        at = vd.attr(a)
        at[2] = [tuple(float(x) for x in row) for row in V[a]]
        vd.set(a + 'Indices', dmx.T_INT + dmx.ARRAY, list(range(n)))
    for s in sets:
        fl = []
        for t in s['F']: fl += [int(t[0]), int(t[1]), int(t[2]), -1]
        s['el'].set('faces', dmx.T_INT + dmx.ARRAY, fl)
    D.save(path)


# ---------------------------------------------------------------- decimation
def weld(P):
    _, first, inv = np.unique(np.round(P, 3), axis=0, return_index=True, return_inverse=True)
    return P[first], inv.ravel()


def charts(F, n):
    g = coo_matrix((np.ones(F.size), (np.repeat(np.arange(len(F)), 3), F.ravel())), shape=(len(F), n)).tocsr()
    return connected_components(g @ g.T, directed=False)[1]


def transfer(V, F, NP, NF):
    """attributes for a decimated mesh (NP, NF) from the original (V, F): each new face takes the original face nearest to its centre
    (and facing the same way) as its source; corners are interpolated through that face (normal / tangent / colour / UV1 clamped to
    it, UV0 extrapolated so tiled bark keeps its scale), then shared per (new vertex, LOD0 chart)"""
    from scipy.spatial import cKDTree
    P = V['position$0']
    cen = P[F].mean(1); fn0 = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
    fn0 /= np.maximum(np.linalg.norm(fn0, axis=1, keepdims=True), 1e-12)
    ncen = NP[NF].mean(1); fn = np.cross(NP[NF[:, 1]] - NP[NF[:, 0]], NP[NF[:, 2]] - NP[NF[:, 0]])
    area = np.linalg.norm(fn, axis=1); fnn = fn / np.maximum(area, 1e-12)[:, None]
    tree = cKDTree(cen); _, cand = tree.query(ncen, k=min(8, len(F)))
    cand = np.atleast_2d(cand)
    dots = np.einsum('mkd,md->mk', fn0[cand], fnn)
    dist = np.linalg.norm(cen[cand] - ncen[:, None], axis=2)
    score = dist + 50.0 * (dots < 0.3)                             # nearest face that faces the same way
    idx = cand[np.arange(len(NF)), score.argmin(1)]
    p0, p1, p2 = P[F[idx, 0]], P[F[idx, 1]], P[F[idx, 2]]
    e1, e2 = p1 - p0, p2 - p0
    d11 = (e1 * e1).sum(1); d12 = (e1 * e2).sum(1); d22 = (e2 * e2).sum(1); den = d11 * d22 - d12 * d12
    den = np.where(np.abs(den) < 1e-12, 1e-12, den)
    out_P = NP[NF]
    W = np.zeros((len(NF), 3, 3)); Wc = np.zeros((len(NF), 3, 3))
    for k in range(3):
        r = out_P[:, k] - p0; r1 = (r * e1).sum(1); r2 = (r * e2).sum(1)
        w1 = (d22 * r1 - d12 * r2) / den; w2 = (d11 * r2 - d12 * r1) / den
        W[:, k] = np.stack([1 - w1 - w2, w1, w2], 1)
        wc = np.clip(W[:, k], 0, None); Wc[:, k] = wc / np.maximum(wc.sum(1, keepdims=True), 1e-9)
    CH = charts(F, len(P))[idx]
    _, key = np.unique(np.stack([NF.ravel(), np.repeat(CH, 3)], 1), axis=0, return_inverse=True); key = key.ravel(); nk = key.max() + 1
    wa = np.repeat(np.maximum(area, 1e-9), 3)
    first = np.zeros(nk, np.int64); first[key[::-1]] = np.arange(len(key))[::-1]
    NV = {'position$0': out_P.reshape(-1, 3)[first]}
    for a_, arr in V.items():
        if a_ == 'position$0': continue
        val = np.einsum('mkj,mjd->mkd', W if a_ == 'texcoord$0' else Wc, arr[F[idx]]).reshape(len(key), -1)
        s_ = np.zeros((nk, val.shape[1])); sw = np.zeros(nk)
        np.add.at(s_, key, val * wa[:, None]); np.add.at(sw, key, wa); s_ /= np.maximum(sw, 1e-12)[:, None]
        if a_ == 'normal$0': s_ /= np.maximum(np.linalg.norm(s_, axis=1, keepdims=True), 1e-12)
        if a_ == 'tangent$0':
            s_[:, :3] /= np.maximum(np.linalg.norm(s_[:, :3], axis=1, keepdims=True), 1e-12)
            s_[:, 3] = np.where(s_[:, 3] < 0, -1.0, 1.0)
        NV[a_] = s_
    # (overhaul 3 fix pass) an output vertex that sits where a LOD0 vertex of the same chart sits (edge collapse left it in place) takes
    # that vertex's attributes unchanged: the area-weighted average above moved colour (the stock wind / AO masks) by p95 0.27 and normals
    # by p95 29 deg on such vertices of medium_01, so the trunk's tint, lighting and sway changed at the swap
    vch = np.full(len(P), -1, np.int64); fch = charts(F, len(P)); vch[F.ravel()] = np.repeat(fch, 3)
    kch = np.zeros(nk, np.int64); kch[key] = np.repeat(CH, 3)
    tree0 = cKDTree(P); near = tree0.query_ball_point(NV['position$0'], r=COINCIDE)
    exact = np.full(nk, -1, np.int64)
    nn_ = NV.get('normal$0'); n0_ = V.get('normal$0')
    for j, c_ in enumerate(near):
        if not c_: continue
        same = [i0 for i0 in c_ if vch[i0] == kch[j]]
        pool = same or c_                                        # (no copy in this chart: the coincident one that faces the same way)
        if len(pool) > 1 and nn_ is not None and n0_ is not None: exact[j] = pool[int(np.argmax(n0_[pool] @ nn_[j]))]
        else: exact[j] = pool[0]
    hit = exact >= 0
    for a_, arr in V.items():
        if a_ == 'position$0': continue
        NV[a_][hit] = arr[exact[hit]]
    NFo = key.reshape(-1, 3)
    dropped = 0
    if 'normal$0' in NV:                                          # drop faces wound against their own normals (counted and reported)
        ok = (fnn * NV['normal$0'][NFo].sum(1)).sum(1) > 0
        dropped = int((~ok).sum())
        if WOUND == 'flip': NFo = NFo.copy(); NFo[~ok] = NFo[~ok][:, [0, 2, 1]]
        else: NFo = NFo[ok]
    transfer.last = dict(dropped=dropped, faces=int(len(key) // 3), exact=int(hit.sum()), verts=int(nk))
    return NV, NFo


def surface_dev(P0, NP, NF, full=False):
    """p95 distance from the original vertices to the decimated surface (sampled about every 0.5 u); full: (p95, max, distances)"""
    from scipy.spatial import cKDTree
    A, B, C = NP[NF[:, 0]], NP[NF[:, 1]], NP[NF[:, 2]]
    e = np.maximum(np.linalg.norm(B - A, axis=1), np.maximum(np.linalg.norm(C - B, axis=1), np.linalg.norm(A - C, axis=1)))
    pts = [A, B, C]
    for n in np.unique(np.clip(np.ceil(e / 0.5).astype(int), 1, 40)):
        k = np.nonzero(np.clip(np.ceil(e / 0.5).astype(int), 1, 40) == n)[0]
        u, v = np.meshgrid(np.arange(n + 1), np.arange(n + 1), indexing='ij'); ok = (u + v) <= n
        u = u[ok] / n; v = v[ok] / n
        pts.append((A[k, None] + (B[k] - A[k])[:, None] * u[None, :, None] + (C[k] - A[k])[:, None] * v[None, :, None]).reshape(-1, 3))
    d, _ = cKDTree(np.concatenate(pts)).query(P0)
    if full: return float(np.percentile(d, 95)), float(d.max()), d
    return float(np.percentile(d, 95))


def open_edges(P, F):
    """edges used by one face only, on the position-welded mesh (UV seams do not count)"""
    _, wid = weld(P); Fw = wid[F]
    E = np.sort(np.concatenate([Fw[:, [0, 1]], Fw[:, [1, 2]], Fw[:, [2, 0]]]), axis=1)
    E = E[E[:, 0] != E[:, 1]]
    _, c = np.unique(E, axis=0, return_counts=True)
    return int((c == 1).sum())


def coincident_drift(V0, V1):
    """colour (max channel) and normal (deg) change on LOD1 vertices within COINCIDE of a LOD0 vertex (the nearest one with the closest
    normal: seam copies share a position)"""
    from scipy.spatial import cKDTree
    P0, P1 = V0['position$0'], V1['position$0']
    near = cKDTree(P0).query_ball_point(P1, r=COINCIDE)
    dc, dn = [], []
    for j, c_ in enumerate(near):
        if not c_: continue
        c_ = np.array(c_)
        if 'normal$0' in V0:
            dots = (V0['normal$0'][c_] * V1['normal$0'][j]).sum(1); i0 = c_[dots.argmax()]
            dn.append(float(np.degrees(np.arccos(np.clip(dots.max(), -1, 1)))))
        else: i0 = c_[0]
        if 'color$0' in V0: dc.append(float(np.abs(V0['color$0'][i0] - V1['color$0'][j]).max()))
    q = lambda a, f: float(f(a)) if a else 0.0
    return dict(n=len(dn) or len(dc), col_p95=round(q(dc, lambda a: np.percentile(a, 95)), 4), col_max=round(q(dc, max), 4),
                nrm_p95=round(q(dn, lambda a: np.percentile(a, 95)), 2), nrm_max=round(q(dn, max), 2))


def qem(V, F, budget, floor):
    """smallest quadric edge-collapse result (fast_simplification) whose p95 surface deviation stays within budget (u), not below
    floor x the input's triangles. -> (NV, NF, p95) or None when even a 20 % cut breaks the budget"""
    import fast_simplification as fsimp
    Pw, wid = weld(V['position$0']); Fw = wid[F]
    Fw = Fw[(Fw[:, 0] != Fw[:, 1]) & (Fw[:, 1] != Fw[:, 2]) & (Fw[:, 2] != Fw[:, 0])]
    best = None
    for agg in AGG:                                                 # 5 stalls near a third on these trunks; 7 goes further but breaks roots sooner
        lo, hi = floor, 0.8                                         # share of triangles kept
        for _ in range(9):
            mid = (lo + hi) / 2.0
            NP, NFw = fsimp.simplify(Pw.astype(np.float64), Fw.astype(np.int32), target_reduction=1.0 - mid, agg=agg)
            dev, dmax, _d = surface_dev(Pw, NP, NFw, full=True)
            # (overhaul 3 fix pass) the max as well as the p95: a spur that vanishes at the swap is a pop (medium_03 lost 19 u of root)
            if dev <= budget and dmax <= MAX_PX * budget:
                if best is None or len(NFw) < len(best[1]): best = (NP, NFw, dev)
                hi = mid
            else: lo = mid
            if hi - lo < 0.02: break
    if best is None: return None
    NV, NF = transfer(V, F, best[0], best[1])
    return NV, NF, best[2], dict(transfer.last)


def lods_for(V, sets, thresh=None, target=None):
    """-> [(threshold, V', sets', report)] for LOD1.. (the leaf set kept whole, the rest decimated)"""
    thresh = thresh or THRESH; target = target or TARGET
    leaf = [s for s in sets if LEAF_KEY in s['mat']]; rest = [s for s in sets if LEAF_KEY not in s['mat']]
    # every set's own vertices (the stock mesh shares one vertex list across sets)
    def sub(s):
        used = np.unique(s['F']); remap = -np.ones(len(V['position$0']), np.int64); remap[used] = np.arange(len(used))
        return {k: v[used] for k, v in V.items()}, remap[s['F']]
    out = []; prev = sum(len(s['F']) for s in rest)
    n0 = prev
    for t, tg in zip(thresh, target):
        budget = BUDGET_PX * t * LOD_UNIT * PIXEL                  # half a pixel at the distance this LOD switches in
        pieces = []
        for s in rest:
            Vs, Fs = sub(s)
            r = qem(Vs, Fs, budget, tg)
            if r is None: r = ({k: v for k, v in Vs.items()}, Fs, 0.0, dict(dropped=0, faces=len(Fs), exact=len(Vs['position$0']), verts=len(Vs['position$0'])))
            pieces.append((s, r, Vs, budget))
        n = sum(len(r[1]) for _, r, _, _ in pieces)
        if n > prev * MIN_GAIN:
            out.append((t, None, None, 'skipped (%d)' % n, None)); continue
        prev = n
        # one vertex list: leaf sets' own vertices as they are, then each decimated set
        NV = {k: [] for k in V}; nsets = []; base = 0
        for s in leaf:
            Vs, Fs = sub(s)
            for k in V: NV[k].append(Vs[k])
            nsets.append(dict(s, F=Fs + base)); base += len(Vs['position$0'])
        devs = []; aud = dict(dropped=0, open0=0, open1=0, dev_p95=0.0, dev_max=0.0, over4px=0.0, col_p95=0.0, col_max=0.0, nrm_p95=0.0, nrm_max=0.0, coincident=0)
        allP0, allNP, allNF = [], [], []; b0 = b1 = 0
        for s, (Vn, Fn, _dev, tl), Vs, cell in pieces:
            for k in V: NV[k].append(Vn[k])
            nsets.append(dict(s, F=Fn + base)); base += len(Vn['position$0'])
            devs.append(_dev); aud['dropped'] += tl['dropped']
            Vs0, Fs0 = sub(s)
            aud['open0'] += open_edges(Vs0['position$0'], Fs0); aud['open1'] += open_edges(Vn['position$0'], Fn)
            allP0.append(Vs0['position$0']); allNP.append(Vn['position$0']); allNF.append(Fn + b1); b1 += len(Vn['position$0'])
            cd = coincident_drift(Vs0, Vn)
            for k_ in ('col', 'nrm'):
                aud[k_ + '_p95'] = max(aud[k_ + '_p95'], cd[k_ + '_p95']); aud[k_ + '_max'] = max(aud[k_ + '_max'], cd[k_ + '_max'])
            aud['coincident'] += cd['n']
        p95_, max_, d_ = surface_dev(np.concatenate(allP0), np.concatenate(allNP), np.concatenate(allNF), full=True)
        px = t * LOD_UNIT * PIXEL
        aud.update(dev_p95=round(p95_, 2), dev_max=round(max_, 2), dev_max_px=round(max_ / px, 2), over4px=round(100.0 * float((d_ > 4 * px).mean()), 3))
        aud['fail'] = [w for w, bad in (('max deviation over %g px' % MAX_PX, max_ > MAX_PX * px + 1e-6), ('open edges grew', aud['open1'] > aud['open0']),
                                        ('colour drift on kept vertices p95 > %g' % COL_LIM, aud['col_p95'] > COL_LIM), ('normal drift on kept vertices p95 > %g deg' % NRM_LIM, aud['nrm_p95'] > NRM_LIM)) if bad]
        NV = {k: np.concatenate(v) for k, v in NV.items()}
        out.append((t, NV, nsets, 'trunk %d -> %d (%.0f %%), budget %.2f u, p95 surface deviation %.2f u, max %.2f u (%.1f px), faces dropped for winding %d, open edges %d -> %d%s'
                    % (n0, n, 100.0 * n / max(n0, 1), max(p[3] for p in pieces), max(devs), max_, max_ / px, aud['dropped'], aud['open0'], aud['open1'], (', FAIL: ' + '; '.join(aud['fail'])) if aud['fail'] else ''), aud))
    return out


# ---------------------------------------------------------------- vmdl
def vmdl_text(name, rel, meshes, phys, extra=''):
    rmf = ''.join('\t\t\t\t\t{\n\t\t\t\t\t\t_class = "RenderMeshFile"\n\t\t\t\t\t\tname = "%s"\n\t\t\t\t\t\tfilename = "%s/%s.dmx"\n'
                  '\t\t\t\t\t\timport_scale = 1.0\n\t\t\t\t\t},\n' % (m, rel, m) for m, _ in meshes)
    grp = ''.join('\t\t\t\t\t{\n\t\t\t\t\t\t_class = "LODGroup"\n\t\t\t\t\t\tmesh_references =\n\t\t\t\t\t\t[\n\t\t\t\t\t\t\t{\n'
                  '\t\t\t\t\t\t\t\tmesh_name = "%s"\n\t\t\t\t\t\t\t\tcopy_and_simplify = false\n\t\t\t\t\t\t\t},\n\t\t\t\t\t\t]\n'
                  '\t\t\t\t\t\tswitch_threshold = %.1f\n\t\t\t\t\t},\n' % (m, t) for m, t in meshes)
    ph = ''
    if phys:
        ph = ('\t\t\t{\n\t\t\t\t_class = "PhysicsShapeList"\n\t\t\t\tchildren =\n\t\t\t\t[\n\t\t\t\t\t{\n\t\t\t\t\t\t_class = "PhysicsMeshFile"\n'
              '\t\t\t\t\t\tfilename = "%s/%s"\n\t\t\t\t\t\tparent_bone = ""\n\t\t\t\t\t\tsurface_prop = "%s"\n\t\t\t\t\t\tcollision_tags = ""\n'
              '\t\t\t\t\t\tname = ""\n\t\t\t\t\t},\n\t\t\t\t]\n\t\t\t},\n') % (rel, phys[0], phys[1])
    return ('<!-- kv3 encoding:text:version{e21c7f3c-8a33-41c5-9977-a76d3a32aa0d} format:modeldoc29:version{3cec427c-1b0e-4d48-a90a-0436f33a6041} -->\n'
            '{\n\trootNode =\n\t{\n\t\t_class = "RootNode"\n\t\tchildren =\n\t\t[\n'
            '\t\t\t{\n\t\t\t\t_class = "RenderMeshList"\n\t\t\t\tchildren =\n\t\t\t\t[\n%s\t\t\t\t]\n\t\t\t},\n'
            '\t\t\t{\n\t\t\t\t_class = "LODGroupList"\n\t\t\t\tchildren =\n\t\t\t\t[\n%s\t\t\t\t]\n\t\t\t},\n'
            '%s%s\t\t]\n\t\tmodel_archetype = "static_prop_model"\n\t\tprimary_associated_entity = "prop_static"\n'
            '\t\tanim_graph_name = ""\n\t\tbase_model_name = ""\n\t}\n}\n') % (rmf, grp, extra, ph)


# overhaul 5 (OVERHAUL_5_STOCK.md section 6, K5): the heavy stock stone pieces (LOD0 >= 7 k, one LOD) the temple places more than twice
STOCK_HEAVY = ['models/props/de_aztec/hr_aztec/%s.vmdl' % m for m in (
    'aztec_trims/aztec_decotrim_facade_a_doorframe_01', 'aztec_trims/aztec_decotrim_facade_a_comb_01', 'aztec_trims/aztec_decotrim_facade_a_comb_02',
    'aztec_sculpture/aztec_sculpture_corner_face_01', 'aztec_sculpture/aztec_sculpture_corner_face_02', 'aztec_sculpture/aztec_stelle_01_quarter',
    'aztec_walls/aztec_wall_stone_01_64x256_erroded', 'aztec_walls/aztec_wall_stone01_bridge_foundation_01',
    'aztec_walls/aztec_wall_stone01_bridge_foundation_02', 'aztec_walls/aztec_wall_03_rubble_corner_01', 'aztec_walls/aztec_wall_03_rubble_corner_05')]
# render budget (22 Dec 2026, design/monsoon_perf/REPORT.md): python lod_banyan.py --stock2 [names...]. The single-LOD stone pieces that draw most in the
# worst views, with a third step for the air: past 5,500 u one pixel is 7 u and they still draw every triangle. Placed only once built and
# audited, like the others; MV_STOCK_LODS2=0 keeps the stock models
STOCK_2 = ['models/props/de_aztec/hr_aztec/%s.vmdl' % m for m in (
    'aztec_walls/aztec_wall_03_rubble_corner_02', 'aztec_walls/aztec_wall_stone_04_corner_180_02', 'aztec_walls/aztec_wall_stone_04_corner_180_03',
    'aztec_trims/aztec_wall_04_trims_style_a_256', 'aztec_trims/aztec_wall_04_trims_style_a_128', 'aztec_trims/aztec_wall_04_trims_cap_256',
    'aztec_trims/aztec_decotrim_facade_a_crown_02', 'aztec_trims/aztec_decotrim_set3_frame_angle_02', 'aztec_walls/aztec_wall_stone_01_rubble_128_edge_01',
    'aztec_walls/aztec_wall_stone_01_rubble_128_edge_02', 'aztec_walls/aztec_wall_stone_01_rubble_loose_128', 'aztec_walls/aztec_wall_03_collapsed_edge_01')]
STOCK_THRESH2, STOCK_TARGET2 = (40.0, 100.0, 250.0), (0.35, 0.15, 0.05)      # 576 / 1,440 / 3,600 u at 1080p, half a pixel each: 0.4 / 1.0 / 2.5 u
STOCK_PREFIX = 'models/mv/stock_lod/'
STOCK_THRESH = (40.0, 100.0)              # 576 / 1,440 u at 1080p (hard surface; half a pixel of budget: 0.4 / 1.0 u)
STOCK_TARGET = (0.35, 0.15)
# (overhaul 6 W2 fix pass, review W2-R1) faces the edge collapse left wound against their own interpolated normals: the banyans drop them
# (their trunks are open shells anyway), the stock hard-surface pieces flip them instead. Dropping opened the closed comb / rubble corner
# meshes (open edges 0 -> 30-80, 'FAIL: open edges grew'), which is why comb_01 / _02 and rubble_corner_01 / _05 had no wrapper; flipped,
# all four stay closed (0 -> 0) and their max deviation falls (comb_01 at t 40: 2.30 -> 0.51 u). Only these four flip (FLIP_WOUND): the
# five overhaul 5 wrappers stay as they were built and compiled
WOUND = 'drop'
FLIP_WOUND = ('aztec_decotrim_facade_a_comb_01', 'aztec_decotrim_facade_a_comb_02', 'aztec_wall_03_rubble_corner_01', 'aztec_wall_03_rubble_corner_05')


def stock_lod_model(stock):
    n = stock.split('/')[-1][:-5]
    return STOCK_PREFIX + '%s/%s.vmdl' % (n, n)


def stock_swap_table(addon=None, report=None):
    """(overhaul 5 integration) stock heavy piece -> our LOD wrapper, for the wrappers whose vmdl is in the addon AND whose every LOD
    passed its audit in out/stock_lods.json (`--stock`); MV_STOCK_LODS=0 keeps the stock models. mv_places swaps them like the banyans"""
    addon = addon or os.environ.get('MV_OUT') or os.path.join(OUT, 'addon')
    if os.environ.get('MV_STOCK_LODS', '1') == '0': return {}
    report = report or os.path.join(os.path.dirname(os.path.abspath(addon)), 'stock_lods.json')
    if not os.path.exists(report): return {}
    rep = json.load(open(report))
    out = {}
    for m in STOCK_HEAVY + (STOCK_2 if os.environ.get('MV_STOCK_LODS2', '1') != '0' else []):
        n = m.split('/')[-1][:-5]; r = rep.get(n)
        if not r or not any(l.get('tris') for l in r.get('lods', [])): continue
        if any((l.get('audit') or {}).get('fail') for l in r.get('lods', [])): continue
        if os.path.exists(os.path.join(addon, stock_lod_model(m))): out[m] = stock_lod_model(m)
    return out


def material_groups(vm):
    """the decompiled vmdl's MaterialGroupList block (the stock skins: remaps by material name, so they apply to every LOD) or ''"""
    m = re.search(r'\n(\t\t\t\{\n\t\t\t\t_class = "MaterialGroupList"\n.*?\n\t\t\t\},\n)', vm, re.S)
    return m.group(1) if m else ''


def build(stock, addon, src, report, prefix=PREFIX, thresh=None, target=None, skins=False):
    name = stock.split('/')[-1][:-5]
    d = decompile(stock, src)
    vm = open(os.path.join(d, name + '.vmdl'), encoding='utf-8', errors='replace').read()
    lod0 = [f for f in glob.glob(os.path.join(d, '*.dmx')) if not f.endswith('_phys.dmx')]
    if skins and len(lod0) != 1:
        print('%-28s skipped: %d render meshes (body groups), the stock model stays' % (name, len(lod0))); return None
    assert len(lod0) == 1, 'expected one render mesh for %s: %s' % (name, lod0)
    phys = [f for f in glob.glob(os.path.join(d, '*_phys.dmx'))]
    sp = re.findall(r'surface_prop = "([^"]*)"', vm)
    rel = (prefix + name).rstrip('/')
    dst = os.path.join(addon, rel.replace('/', os.sep)); os.makedirs(dst, exist_ok=True)
    m0 = name + '_lod0'
    shutil.copyfile(lod0[0], os.path.join(dst, m0 + '.dmx'))
    meshes = [(m0, 0.0)]
    D, vd, V, sets = read_mesh(lod0[0])
    n0 = sum(len(s['F']) for s in sets)
    P0 = V['position$0'][:, :3]
    rec = dict(stock=stock, model='%s/%s.vmdl' % (rel, name), lod0=n0, leaf=sum(len(s['F']) for s in sets if LEAF_KEY in s['mat']), lods=[],
               bounds=[P0.min(0).round(2).tolist(), P0.max(0).round(2).tolist()], mats=sorted({s['mat'] for s in sets}))
    grp = material_groups(vm) if skins else ''
    if skins: rec['skins'] = ['default'] + re.findall(r'_class = "MaterialGroup"\s*name = "([^"]+)"', grp)
    for k, (t, NV, nsets, rep, aud) in enumerate(lods_for(V, sets, thresh, target)):
        if NV is None: rec['lods'].append(dict(threshold=t, note=rep)); continue
        mname = '%s_lod%d' % (name, len(meshes))
        D2, vd2, _, sets2 = read_mesh(lod0[0])
        bym = {s['el'].name: s for s in nsets}
        for s2 in sets2: s2['F'] = bym[s2['el'].name]['F']
        write_mesh(D2, vd2, NV, sets2, os.path.join(dst, mname + '.dmx'))
        tris = sum(len(s['F']) for s in sets2)
        meshes.append((mname, t))
        rec['lods'].append(dict(threshold=t, tris=int(tris), note=rep, audit=aud))
    ph = None
    if phys:
        shutil.copyfile(phys[0], os.path.join(dst, name + '_phys.dmx')); ph = (name + '_phys.dmx', sp[0] if sp else 'Wood')
    open(os.path.join(dst, name + '.vmdl'), 'w', newline='\n').write(vmdl_text(name, rel, meshes, ph, grp))
    # fix pass: a LOD mesh an earlier run wrote and this one did not (medium_03 kept a stale _lod1.dmx) is removed, so nothing unreferenced ships
    keep = {m + '.dmx' for m, _ in meshes}
    for f in glob.glob(os.path.join(dst, name + '_lod*.dmx')):
        if os.path.basename(f) not in keep: os.remove(f); print('  removed stale %s' % os.path.basename(f))
    report[name] = rec
    print('%-28s lod0 %d (leaves %d); %s' % (name, n0, rec['leaf'], '; '.join('t %g: %s' % (l['threshold'], l.get('note')) for l in rec['lods'])))
    return rec


def register_bounds(props, recs):
    """out/props.json: each copy gets the stock model's bounds (placer.Bounds reads models/mv/* from here)"""
    pj = json.load(open(props)) if os.path.exists(props) else {}
    for n, r in recs.items():
        lo, hi = S.STOCK[r['stock']] if r['stock'] in S.STOCK else r['bounds']
        pj[r['model'].split('/')[-1][:-5]] = dict(model=r['model'], tris=[r['lod0']] + [l['tris'] for l in r['lods'] if 'tris' in l],
                                                   mins=list(lo), maxs=list(hi))
    tmp = props + '.tmp'; json.dump(pj, open(tmp, 'w'), indent=1); os.replace(tmp, props)


GAME_ADDON = 'C:/source1/links/game_addons/mg_monsoon'


def check_compiled(game=GAME_ADDON):
    """(overhaul 3 fix pass) the copies are decompiled Valve DMX in our own modeldoc29 vmdl and have never been through resourcecompiler
    before their first compile. Run after the asset compile (BUILD.md step 10), before the map compile: exit 1 when a copy the map
    places has no .vmdl_c, so the map is regenerated with MV_BANYAN_LODS=0 instead of compiling against a model that failed."""
    miss = [our_model(m) for m in stock_models() if not os.path.exists(os.path.join(game, our_model(m) + '_c'))]
    for m in stock_models(): print('%-60s %s' % (our_model(m), 'MISSING .vmdl_c' if our_model(m) in miss else 'compiled'))
    if miss: print('%d of %d banyan copies are not compiled: fix the compile, or regenerate the map with MV_BANYAN_LODS=0' % (len(miss), len(stock_models())))
    # overhaul 5 integration: the stock LOD wrappers the map places (stock_swap_table) are decompiled Valve DMX too
    sw = list(stock_swap_table().values()); smiss = [w for w in sw if not os.path.exists(os.path.join(game, w + '_c'))]
    for w in sw: print('%-60s %s' % (w, 'MISSING .vmdl_c' if w in smiss else 'compiled'))
    if smiss: print('%d of %d stock LOD wrappers are not compiled: fix the compile, or regenerate the map with MV_STOCK_LODS=0' % (len(smiss), len(sw)))
    return 1 if (miss or smiss) else 0


# ---------------------------------------------------------------- overhaul 6 W2: a far LOD appended to the existing chain
FAR_T = 250.0                       # switch threshold: 3,600 u at 1080p (K 14.4), 4,800 u at 1440p
FAR_TARGET = 0.10                   # floor: share of the trunk's triangles qem may go down to (the half-pixel budget decides: 2.5 u at 250)


def far_lod(stock, addon, src, report, t=FAR_T, target=FAR_TARGET):
    """W2 (OVERHAUL_6 W2.1: 70 % of the triangles a grid eye draws are banyans past 2,500 u, at LOD1 / LOD2 with 60-90 % of LOD0's
    trunk): one more LOD, decimated from LOD0 by the same rules (leaf cards whole, trunk by quadric edge collapse to half a pixel at
    the switch, the same audit), appended to the copy's chain. The LOD0 / LOD1 / LOD2 meshes already there are not touched, so the
    deployed copies only gain a mesh. A second run replaces the far LOD it wrote (same threshold)."""
    name = stock.split('/')[-1][:-5]
    rel = (PREFIX + name).rstrip('/'); dst = os.path.join(addon, rel.replace('/', os.sep)); vp = os.path.join(dst, name + '.vmdl')
    if not os.path.exists(vp): print('%-28s no copy in the addon: skipped' % name); return None
    vm = open(vp, encoding='utf-8').read()
    names = re.findall(r'mesh_name = "([^"]+)"', vm); ths = [float(v) for v in re.findall(r'switch_threshold = ([0-9.]+)', vm)]
    meshes = [(n, t_) for n, t_ in zip(names, ths) if t_ < t - 1e-3]
    if meshes[-1][1] >= t: print('%-28s its chain already reaches %g' % (name, meshes[-1][1])); return None
    ph = re.search(r'PhysicsMeshFile"\s*filename = "[^"]*/([^"/]+)"\s*parent_bone = ""\s*surface_prop = "([^"]*)"', vm)
    lod0 = os.path.join(dst, name + '_lod0.dmx')
    D, vd, V, sets = read_mesh(lod0)
    n0 = sum(len(s['F']) for s in sets)
    last = os.path.join(dst, meshes[-1][0] + '.dmx'); nlast = sum(len(s['F']) for s in read_mesh(last)[3])
    r = lods_for(V, sets, (t,), (target,))
    tt, NV, nsets, rep, aud = r[0]
    rec = dict(model='%s/%s.vmdl' % (rel, name), lod0=n0, prev_last=dict(mesh=meshes[-1][0], threshold=meshes[-1][1], tris=nlast), threshold=t, note=rep, audit=aud)
    if NV is None or aud['fail']:
        rec['result'] = 'not written (%s)' % ('no gain' if NV is None else '; '.join(aud['fail']))
        report[name] = rec; print('%-28s far LOD %s' % (name, rec['result'])); return rec
    mname = '%s_lod%d' % (name, len(meshes))
    D2, vd2, _, sets2 = read_mesh(lod0)
    bym = {s_['el'].name: s_ for s_ in nsets}
    for s2 in sets2: s2['F'] = bym[s2['el'].name]['F']
    tris = sum(len(s2['F']) for s2 in sets2)
    if tris > nlast * MIN_GAIN:
        rec['result'] = 'not written (%d tris against %d at the last LOD)' % (tris, nlast); report[name] = rec; print('%-28s far LOD %s' % (name, rec['result'])); return rec
    write_mesh(D2, vd2, NV, sets2, os.path.join(dst, mname + '.dmx'))
    meshes.append((mname, t))
    extra = material_groups(vm) if 'MaterialGroupList' in vm else ''
    open(vp, 'w', newline='\n').write(vmdl_text(name, rel, meshes, (ph.group(1), ph.group(2)) if ph else None, extra))
    keep = {m + '.dmx' for m, _ in meshes}
    for f in glob.glob(os.path.join(dst, name + '_lod*.dmx')):
        if os.path.basename(f) not in keep: os.remove(f); print('  removed stale %s' % os.path.basename(f))
    rec.update(result='written', mesh=mname, tris=int(tris))
    report[name] = rec
    print('%-28s lod0 %d, last LOD %d (t %g) -> far LOD %d at t %g; %s' % (name, n0, nlast, meshes[-2][1], tris, t, rep))
    return rec


# ---------------------------------------------------------------- perf round (22 Dec 2026, PERF_REPORT A5): pixel-gated LODs
# The half-pixel surface budget above cannot cut these trunks further: one more quadric pass eats whole branches (medium_01 trunk p95
# 0.7 -> 26 u between two passes), and its MAX_PX spur rule left medium_03 (43 in play, 10,613 tris) with no LOD at all. --pixel builds
# LODs by a quadric pass (agg 5; leaf cards whole) and keeps one only when the GPU render (moderngl, the stock textures from
# out/sky_cache/tex, alpha-tested leaves) of the model changes by at most PIX_GATE % of its pixels (> 24 / 255 after a 1-px blur, worst of
# 8 eye-height + 2 helicopter views) against LOD0 AND against the LOD before it, at the switch distance for K 14.4 (1080p) AND K 7.2 (the
# uncalibrated half-height case, TESTING_MONSOON C1). For scale: the deployed banyan LODs measure 0.5-2.2 % at their own switches, and a
# 1-u strafe changes 5-29 % (foliage aliasing). A step that fails the gate is not written. MV_BANYAN_PIXEL=0 makes --pixel a dry run.
# Measured 22 Dec (scratch perf/r1/lod): a far LOD of about 800 tris (the PERF_REPORT A5 target) cannot pass: at 96 % trunk reduction the
# branches vanish at 2,000-2,900 u (20-27 %), and collapsing the 4-face leaf fans to quads warps the leaf texture (7-21 %).
PIX_STEPS = {'hr_aztec_banyan_medium_03': ((32.0, 0.30, 'lod0'), (100.0, 0.50, 'lod0'))}   # 7,913 / 5,997 tris, worst 0.63 / 1.45 %
PIX_GATE = 1.5
PIX_K = (LOD_UNIT, LOD_UNIT / 2.0)
TEX_DIR = os.path.join(OUT, 'sky_cache', 'tex')
_GL = {}


def _gl():
    if _GL: return _GL
    import moderngl
    ctx = __import__("gl_ctx").context()
    vs = ('#version 330\nin vec3 pos; in vec3 nrm; in vec2 uv; uniform mat4 M; out vec3 vn; out vec2 vu;\n'
          'void main(){ gl_Position = M * vec4(pos, 1.); vn = nrm; vu = uv; }')
    fs = ('#version 330\nin vec3 vn; in vec2 vu; uniform sampler2D tex; uniform vec3 L; uniform int alpha; out vec4 o;\n'
          'void main(){ vec4 c = texture(tex, vu); if (alpha == 1 && c.a < .5) discard;\n'
          '  float s = .35 + .65 * clamp(abs(dot(normalize(vn), L)), 0., 1.); o = vec4(c.rgb * s, 1.); }')
    _GL.update(ctx=ctx, prog=ctx.program(vertex_shader=vs, fragment_shader=fs), tex={},
               fbo=ctx.framebuffer(ctx.renderbuffer((1920, 1080)), ctx.depth_renderbuffer((1920, 1080))))
    return _GL


def _tex(mat):
    g = _gl(); n = mat.split('/')[-1][:-5]
    if n not in g['tex']:
        from PIL import Image
        f = os.path.join(TEX_DIR, n + '_color.png')
        if not os.path.exists(f): raise SystemExit('no texture %s (sky_review / mv_shots texture cache): the pixel gate cannot run' % f)
        im = Image.open(f).convert('RGBA'); t = g['ctx'].texture(im.size, 4, im.tobytes()); t.build_mipmaps()
        import moderngl
        t.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR); t.repeat_x = t.repeat_y = True; g['tex'][n] = t
    return g['tex'][n]


def _gpu_render(V, sets, M):
    g = _gl(); ctx, prog = g['ctx'], g['prog']
    import moderngl
    P = V['position$0'][:, :3]; N = V['normal$0'][:, :3]; U = V['texcoord$0'][:, :2]
    vb = ctx.buffer(np.hstack([P, N, U]).astype('f4').tobytes())
    g['fbo'].use(); ctx.clear(0.55, 0.62, 0.70, 1.0, depth=1.0); ctx.enable(moderngl.DEPTH_TEST); ctx.disable(moderngl.CULL_FACE)
    prog['M'].write(M.T.astype('f4').tobytes()); L = np.array([0.4, 0.3, 0.85]); prog['L'].value = tuple(L / np.linalg.norm(L))
    for s in sets:
        if not len(s['F']): continue
        ib = ctx.buffer(np.asarray(s['F'], 'i4').tobytes()); va = ctx.vertex_array(prog, [(vb, '3f 3f 2f', 'pos', 'nrm', 'uv')], ib)
        _tex(s['mat']).use(0); prog['tex'].value = 0; prog['alpha'].value = 1 if LEAF_KEY in s['mat'] else 0
        va.render(moderngl.TRIANGLES); va.release(); ib.release()
    vb.release()
    return np.frombuffer(g['fbo'].read(components=3), np.uint8).reshape(1080, 1920, 3)[::-1].astype(float)


def _cam(eye, tgt):
    f = tgt - eye; f = f / np.linalg.norm(f); r = np.cross(f, [0, 0, 1.0]); r /= np.linalg.norm(r); u = np.cross(r, f)
    V = np.eye(4); V[0, :3], V[1, :3], V[2, :3] = r, u, -f; V[:3, 3] = -V[:3, :3] @ eye
    n, fa = 4.0, 60000.0; cot = 4.0 / 3.0                      # CS2 fov 90 across 4:3 -> cot(vfov / 2) = 4 / 3
    P = np.zeros((4, 4)); P[0, 0] = cot * 1080 / 1920; P[1, 1] = cot; P[2, 2] = -(fa + n) / (fa - n); P[2, 3] = -2 * fa * n / (fa - n); P[3, 2] = -1
    return P @ V


def pixel_diff(VA, SA, VB, SB, dist):
    """worst and mean (over 8 eye-height + 2 helicopter views at `dist` from the bounds centre) % of the model's pixels that change by
    more than 24 / 255 after a 1-px Gaussian blur, B against A"""
    from scipy.ndimage import gaussian_filter
    P = VA['position$0'][:, :3]; lo, hi = P.min(0), P.max(0); c = (lo + hi) / 2; bg = np.array([140.25, 158.1, 178.5])
    eyes = [np.array([c[0] + dist * np.cos(a), c[1] + dist * np.sin(a), lo[2] + 64.0]) for a in np.radians(np.arange(8) * 45 + 10)]
    eyes += [np.array([c[0] + dist * np.cos(a), c[1] + dist * np.sin(a), lo[2] + 1500.0]) for a in np.radians((30, 210))]
    out = []
    for e in eyes:
        M = _cam(e, c); A = _gpu_render(VA, SA, M); B = _gpu_render(VB, SB, M)
        m = (np.abs(A - bg).sum(2) > 6) | (np.abs(B - bg).sum(2) > 6)
        if not m.any(): out.append(0.0); continue
        Ab = np.stack([gaussian_filter(A[..., i], 1.0) for i in range(3)], 2); Bb = np.stack([gaussian_filter(B[..., i], 1.0) for i in range(3)], 2)
        out.append(100.0 * float((np.abs(Ab - Bb).max(2)[m] > 24).mean()))
    return round(max(out), 2), round(float(np.mean(out)), 2)


def qem_pass(V, sets, red, agg=5):
    """one quadric edge-collapse pass (fast_simplification) over each non-leaf set, leaf sets whole; attributes through transfer()"""
    import fast_simplification as fsimp
    NV = {k: [] for k in V}; nsets = []; base = 0
    for s in sets:
        used = np.unique(s['F']); remap = -np.ones(len(V['position$0']), np.int64); remap[used] = np.arange(len(used))
        Vs = {k: v[used] for k, v in V.items()}; Fs = remap[s['F']]
        if LEAF_KEY not in s['mat']:
            Pw, wid = weld(Vs['position$0']); Fw = wid[Fs]
            Fw = Fw[(Fw[:, 0] != Fw[:, 1]) & (Fw[:, 1] != Fw[:, 2]) & (Fw[:, 2] != Fw[:, 0])]
            NP, NFw = fsimp.simplify(Pw.astype(np.float64), Fw.astype(np.int32), target_reduction=red, agg=agg)
            Vs, Fs = transfer(Vs, Fs, NP, NFw)
        for k in V: NV[k].append(Vs[k])
        nsets.append(dict(s, F=Fs + base)); base += len(Vs['position$0'])
    return {k: np.concatenate(v) for k, v in NV.items()}, nsets


def pixel_chain(name, addon, report, steps=None, write=True):
    """(perf round) LOD chain for one copy from PIX_STEPS: [(threshold, reduction, 'lod0' | 'last')]; the copy's LOD0 mesh and physics
    stay; earlier LOD meshes of the copy below the first step's threshold stay; each step is gated by pixel_diff"""
    steps = steps or PIX_STEPS[name]
    rel = (PREFIX + name).rstrip('/'); dst = os.path.join(addon, rel.replace('/', os.sep)); vp = os.path.join(dst, name + '.vmdl')
    vm = open(vp, encoding='utf-8').read()
    names = re.findall(r'mesh_name = "([^"]+)"', vm); ths = [float(v) for v in re.findall(r'switch_threshold = ([0-9.]+)', vm)]
    meshes = [(n_, t_) for n_, t_ in zip(names, ths) if t_ < steps[0][0] - 1e-3]
    ph = re.search(r'PhysicsMeshFile"\s*filename = "[^"]*/([^"/]+)"\s*parent_bone = ""\s*surface_prop = "([^"]*)"', vm)
    lod0 = os.path.join(dst, name + '_lod0.dmx')
    D, vd, V0, S0 = read_mesh(lod0)
    n0 = sum(len(s['F']) for s in S0)
    prevV, prevS = read_mesh(os.path.join(dst, meshes[-1][0] + '.dmx'))[2:]
    rec = dict(model='%s/%s.vmdl' % (rel, name), lod0=n0, kept=[list(m) for m in meshes], gate=PIX_GATE, steps=[])
    new = []
    for t, red, base in steps:
        bV, bS = (V0, S0) if base == 'lod0' else (prevV, prevS)
        NV, nsets = qem_pass(bV, bS, red)
        tris = sum(len(s['F']) for s in nsets); ntp = sum(len(s['F']) for s in prevS)
        row = dict(threshold=t, reduction=red, base=base, tris=int(tris))
        for K in PIX_K:
            d = t * K
            row['vs_lod0_K%g' % K] = pixel_diff(V0, S0, NV, nsets, d)
            row['vs_prev_K%g' % K] = pixel_diff(prevV, prevS, NV, nsets, d)
        worst = max(v[0] for k, v in row.items() if k.startswith('vs_'))
        row['worst'] = worst
        if tris > ntp * MIN_GAIN: row['result'] = 'not written (%d tris against %d before it)' % (tris, ntp)
        elif worst > PIX_GATE: row['result'] = 'not written (%.2f %% of the pixels change, gate %g %%)' % (worst, PIX_GATE)
        else:
            row['result'] = 'written'; new.append((t, NV, nsets)); prevV, prevS = NV, nsets
        rec['steps'].append(row); print('%-28s t %g: %s' % (name, t, row), flush=True)
    report[name] = rec
    if not (write and new) or os.environ.get('MV_BANYAN_PIXEL', '1') == '0': return rec
    for t, NV, nsets in new:
        mname = '%s_lod%d' % (name, len(meshes))
        D2, vd2, _, sets2 = read_mesh(lod0)
        bym = {s_['el'].name: s_ for s_ in nsets}
        for s2 in sets2: s2['F'] = bym[s2['el'].name]['F']
        write_mesh(D2, vd2, NV, sets2, os.path.join(dst, mname + '.dmx'))
        meshes.append((mname, t))
    extra = material_groups(vm) if 'MaterialGroupList' in vm else ''
    open(vp, 'w', newline='\n').write(vmdl_text(name, rel, meshes, (ph.group(1), ph.group(2)) if ph else None, extra))
    keep = {m + '.dmx' for m, _ in meshes}
    for f in glob.glob(os.path.join(dst, name + '_lod*.dmx')):
        if os.path.basename(f) not in keep: os.remove(f); print('  removed stale %s' % os.path.basename(f))
    rec['written'] = [list(m) for m in meshes]
    return rec


if __name__ == '__main__':
    a = sys.argv[1:]
    if a and a[0] == '--check-compiled': sys.exit(check_compiled(a[1] if len(a) > 1 else GAME_ADDON))
    if a and a[0] == '--pixel':             # perf round: python lod_banyan.py --pixel [--dry] [--addon ..] [names...] (default: PIX_STEPS)
        a = a[1:]; dry = '--dry' in a
        if dry: a.remove('--dry')
        addon_ = os.environ.get('MV_OUT') or os.path.join(OUT, 'addon')
        if '--addon' in a: i = a.index('--addon'); addon_ = a[i + 1]; del a[i:i + 2]
        rep_ = {}
        for n_ in (a or list(PIX_STEPS)): pixel_chain(n_, addon_, rep_, write=not dry)
        rp = os.path.join(os.path.dirname(os.path.abspath(addon_)), 'banyan_pixel_lods.json')
        old = json.load(open(rp)) if os.path.exists(rp) else {}
        old.update(rep_); json.dump(old, open(rp, 'w'), indent=1); print('->', rp)
        sys.exit(0)
    def opt(k, d):
        if k in a: i = a.index(k); v = a[i + 1]; del a[i:i + 2]; return v
        return d
    addon = opt('--addon', os.environ.get('MV_OUT') or os.path.join(OUT, 'addon'))
    src = opt('--src', os.path.join(OUT, 'banyan_src'))
    props = opt('--props', os.path.join(os.path.dirname(os.path.abspath(addon)), 'props.json'))
    rep_path = opt('--report', os.path.join(os.path.dirname(os.path.abspath(addon)), 'banyan_lods.json'))
    if '--far' in a:                       # overhaul 6 W2: python lod_banyan.py --far [threshold] [names...]
        i = a.index('--far'); del a[i]
        t_ = float(a.pop(i)) if i < len(a) and a[i].replace('.', '').isdigit() else FAR_T
        report = {}
        for m in [m for m in stock_models() if not a or m.split('/')[-1][:-5] in a]: far_lod(m, addon, src, report, t_)
        json.dump(report, open(rep_path.replace('banyan_lods.json', 'banyan_far_lods.json'), 'w'), indent=1)
        sys.exit(0)
    second = '--stock2' in a               # render budget: STOCK_2 with its own steps; written and reported like --stock
    if second: a[a.index('--stock2')] = '--stock'
    stock_mode = '--stock' in a
    if stock_mode: a.remove('--stock'); rep_path = rep_path.replace('banyan_lods.json', 'stock_lods.json')
    todo = [m for m in ((STOCK_2 if second else STOCK_HEAVY) if stock_mode else stock_models()) if not a or m.split('/')[-1][:-5] in a]
    report = {}
    for m in todo:
        WOUND = 'flip' if second or stock_mode and m.split('/')[-1][:-5] in FLIP_WOUND else 'drop'
        if stock_mode: build(m, addon, src, report, STOCK_PREFIX, STOCK_THRESH2 if second else STOCK_THRESH, STOCK_TARGET2 if second else STOCK_TARGET, skins=True)
        else: build(m, addon, src, report)
    register_bounds(props, report)
    # (W2 fix pass) a run on some names updates the report instead of replacing it: stock_swap_table swaps only what the report lists,
    # so a run of BUILD.md 1d's five names used to drop every other wrapper from the map
    if stock_mode and os.path.exists(rep_path): old_ = json.load(open(rep_path)); old_.update(report); report = old_
    json.dump(report, open(rep_path, 'w'), indent=1)
    print('-> %s, %s' % (rep_path, props))
    # (perf review, 22 Dec 2026) build() rewrites each copy's vmdl from its own chain and deletes LOD meshes it did not write, so a plain
    # BUILD.md 1d run used to put medium_03 back to one LOD and remove the --pixel chain. Re-apply PIX_STEPS here (same deterministic
    # quadric pass, same GPU gate); MV_BANYAN_PIXEL=0 keeps the old single-LOD copy.
    if not stock_mode and os.environ.get('MV_BANYAN_PIXEL', '1') != '0':
        prep = {}
        for m in todo:
            n_ = m.split('/')[-1][:-5]
            if n_ in PIX_STEPS: pixel_chain(n_, addon, prep)
        if prep:
            rp = os.path.join(os.path.dirname(os.path.abspath(addon)), 'banyan_pixel_lods.json')
            old = json.load(open(rp)) if os.path.exists(rp) else {}
            old.update(prep); json.dump(old, open(rp, 'w'), indent=1); print('->', rp)
    bad = ['%s t %g: %s' % (n, l['threshold'], '; '.join(l['audit']['fail'])) for n, r in report.items() for l in r['lods'] if l.get('audit') and l['audit']['fail']]
    for b in bad: print('FAIL', b)
    if bad: sys.exit(1)
