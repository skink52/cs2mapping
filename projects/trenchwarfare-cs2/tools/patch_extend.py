"""Chain stage 5x_extend (22 Dec 2026, docs/OVERHAUL_WARFARE.md section 3): the trench line carried on south of the last bays, as one guarded delta patch.
usage: python patch_extend.py --in V --out V [--targets T] [--report R] [--nonav]      then tools/patch_guard.py <in> <out> <targets> --strict
--nonav: finished map only (the fallback): three NONAV boxes over the new trenches and the lane. In the chain leave it off, 7_nav plans its own boxes later.
Round 3: the sheets' own vertices are in the strip's edge at y -992, an 8 u lip runs under the sheets, the void behind the end planks is closed, and the trench
water runs on under the block and ends inside a low mud bank.
Runs on any map whose terrain tiles, parapet sheets and caps are the chain's: after 5s_smooth, or on a copy of the live map (the fallback).
Writes only what it declares: tiles / sheets (mesh), removed tw_gen props, prop z of kept tw_gen props whose ground moved, new nodes in vis group tw_gen.
AI-generated (Claude) for skink52."""
import argparse, collections, json, math, os, sys, time, zlib
from ext2 import *
import patch_seams as PS, patch_smooth as SM, patch_terrain as PT          # noqa: E402  the chain's own writers and rules
V, dmx, ndimage = PT.V, PT.dmx, PT.ndimage
BB, BF = PT.BLEND_BATTLE, PT.BLEND_FOREST
VEG = '/foliage/'
TW = lambda n: 'models/tw/%s/%s.vmdl' % (n, n)


def node_vg(m, n):
    g = m.g(n, b'customVisGroup') or b''
    return g.decode() if isinstance(g, bytes) else g


def write_mesh2(m, md, P, faces, blend, tint, mat, nrm_of, k_uv=1 / 256.0, wall=None):
    """patch_seams.write_mesh with: one material set by name, a normal per vertex (nrm_of(face, vertex ids, points) -> n x 3), wall faces mapped along their own run"""
    B = np.stack([blend, 0 * blend, 0 * blend + .35, 0 * blend], 1); T = np.stack([tint, tint, tint, 0 * tint + 1], 1); P = np.asarray(P, float); n0 = len(P)
    P, faces, at = PS.split_pinches(P, faces, dict(B=B, T=T, I=np.arange(n0)[:, None].astype(float))); B, T, I = at['B'], at['T'], at['I'][:, 0].astype(int)
    G = PS.halfedges(faces, len(P)); nhe, nf = G['nhe'], len(faces); wall = np.zeros(nf, bool) if wall is None else np.asarray(wall, bool); fn = np.array([PS.newell(P[f]) for f in faces])
    fh = G['E_face'] >= 0; dv = G['E_dest'][fh]; ff = G['E_face'][fh]
    tex = np.zeros((nhe, 2)); nrm = np.zeros((nhe, 3)); tan = np.zeros((nhe, 4)); tco = np.zeros((nhe, 4)); bpa = np.zeros((nhe, 4))
    wf = wall[ff]; alongy = np.abs(fn[ff, 0]) > .5; p = P[dv]
    tex[fh, 0] = np.where(wf & alongy, p[:, 1], p[:, 0]) * k_uv; tex[fh, 1] = np.where(wf, -p[:, 2], -p[:, 1]) * k_uv
    N = nrm_of(ff, I[dv], p); N[wf] = fn[ff[wf]]
    U = np.where((wf & alongy)[:, None], [0, 1., 0], [1., 0, 0]); U = U - N * (U * N).sum(1, keepdims=True); U /= np.maximum(np.linalg.norm(U, axis=1, keepdims=True), 1e-9)
    Vv = np.where(wf[:, None], [0, 0, -1.], [0, -1., 0]); w = np.where((np.cross(N, U) * Vv).sum(1) < 0, -1.0, 1.0)
    nrm[fh] = N; tan[fh, :3] = U; tan[fh, 3] = w; tco[fh] = T[dv]; bpa[fh] = B[dv]
    L = lambda a: [list(map(float, v)) for v in np.round(a, 5)]; S = PS.set_arr
    for k, v in ((b'vertexEdgeIndices', G['v_edge']), (b'vertexDataIndices', range(len(P))), (b'edgeVertexIndices', G['E_dest']), (b'edgeOppositeIndices', G['E_opp']), (b'edgeNextIndices', G['E_next']),
                 (b'edgeFaceIndices', G['E_face']), (b'edgeDataIndices', np.arange(nhe) >> 1), (b'edgeVertexDataIndices', range(nhe)), (b'faceEdgeIndices', G['f_edge']), (b'faceDataIndices', range(nf))):
        S(m, md, k, [int(x) for x in v])
    S(m, md, b'materials', [mat.encode()])

    def fill(arr, n_, vals):
        dmx.set_(m.E[arr], b'size', dmx.T_INT, int(n_))
        for nm, s in PS.streams(m, arr).items():
            dd = PS.sdata(m, s); f0 = dd[2][0] if dd[2] else 0
            dd[2] = vals[nm] if nm in vals else [list(f0) if isinstance(f0, list) else f0 for _ in range(n_)]
    fill(m.g(md, b'vertexData'), len(P), {'position:0': L(P)})
    fill(m.g(md, b'faceVertexData'), nhe, {'texcoord:0': L(tex), 'texcoord:1': [[0., 0.] for _ in range(nhe)], 'normal:0': L(nrm), 'tangent:0': L(tan), 'VertexPaintTintColor:0': L(tco), 'VertexPaintBlendParams:0': L(bpa)})
    fill(m.g(md, b'edgeData'), nhe // 2, {'flags:0': [0] * (nhe // 2)}); wy = np.abs(fn[:, 0]) > .5
    fill(m.g(md, b'faceData'), nf, {'materialindex:0': [0] * nf, 'flags:0': [0] * nf, 'lightmapScaleBias:0': [0] * nf, 'textureScale:0': [[1 / (1024 * k_uv)] * 2 for _ in range(nf)],
                                    'textureAxisU:0': [[0., 1., 0., 0.] if a and b else [1., 0., 0., 0.] for a, b in zip(wall, wy)], 'textureAxisV:0': [[0., 0., -1., 0.] if a else [0., -1., 0., 0.] for a in wall]})
    sd = m.g(md, b'subdivisionData')
    if sd is not None and sd >= 0: S(m, sd, b'subdivisionLevels', [0] * nhe)
    return dict(faces=nf, tris=sum(len(f) - 2 for f in faces), verts=len(P))


def loops(mi):
    # halfedges() makes a face's first edge the one that ENDS at the loop's second vertex, so a loop read here and written back turns by one vertex and a bent quad
    # folds along its other diagonal: cut() turns it back first (r3), so the faces it keeps stay as they were
    out = []
    for he in mi['fei']:
        l, h = [], he
        while True:
            l.append(mi['vdi'][mi['evi'][h]]); h = mi['nxt'][h]
            if h == he: break
        out.append(l)
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--in', dest='inp', required=True); ap.add_argument('--out', required=True); ap.add_argument('--targets'); ap.add_argument('--report'); ap.add_argument('--nonav', action='store_true'); a = ap.parse_args()
    if not PT.safepath.inside(PT.OUT, os.path.abspath(a.out)) or os.path.abspath(a.out) == os.path.abspath(a.inp): sys.exit('patch_extend: --out must be under out/ and not the input')
    t0 = time.time(); raw = open(a.inp, 'rb').read(); m = V.Map(a.inp, data=raw); V.random.seed('patch_extend:%08x' % zlib.crc32(raw)); nid = [m.next_node_id()]; rep = collections.OrderedDict()
    T_ = dict(input=os.path.abspath(a.inp), input_bytes=len(raw), input_crc32='%08x' % zlib.crc32(raw), modify={}, remove={}, add=[], prefix=[], root=False); del raw
    def bump(): nid[0] += 1; return nid[0] - 1
    m.next_node_id = bump
    def mod(n, f, why): r = T_['modify'].setdefault(str(m.g(n, b'nodeID')), dict(i=n, fields=[], why=why)); r['fields'] = sorted(set(r['fields'] + f))
    tiles, sk = PT.find_tiles(m)
    if sk or len(tiles) != 672: sys.exit('patch_extend: TARGET MISMATCH, nothing written: %d tiles, skipped %s' % (len(tiles), sk[:5]))
    tile_ids = {t['i'] for t in tiles}; by = {(t['tx'], t['ty']): t for t in tiles}
    H = PT.surface_lattice(m, [SM._Plan(t) for t in tiles]); H = np.where(np.isnan(H), -260.0, H)      # NaN = the sap cut: never inside the area
    LX, LYg = PT.lat_xy()
    bil = lambda A, x, y: ndimage.map_coordinates(A, [(np.asarray(x, float) - PT.X0) / 16, (np.asarray(y, float) - PT.Y0) / 16], order=1, mode='nearest')
    RS, STEPS = {}, {}
    for s in (1, -1): RS[s], STEPS[s] = trench_rects(s, EDGE - 700)
    def dn(x, y):
        x = np.asarray(x, float); y = np.asarray(y, float); d = np.full(len(x), 1e9); f = np.zeros(len(x))
        for s in (1, -1):
            k = x * s > 0
            if k.any(): d[k], f[k] = dist(RS[s], np.abs(x[k]), y[k])
        return d, f
    # ---- what is there: sheets over the end bank, pools, props
    sheets, pools = [], []
    for n in m.children(m.world):
        if m.type(n) != b'CMapMesh': continue
        md = m.g(n, b'meshData'); mats = [x.decode() for x in m.g(md, b'materials') or []] if md is not None and md >= 0 else []
        if mats == [BB] and n not in tile_ids and node_vg(m, n) == 'tw_gen': sheets.append((n, PS.mesh_info(m, n)))
        if len(mats) == 2 and any('water' in x for x in mats) and any('nodraw' in x for x in mats):
            q = np.array(m.mesh_points(n)); lo, hi = q.min(0), q.max(0)
            if lo[1] < CUT - 60 and hi[0] - lo[0] < 400: pools.append(dict(n=n, nid=m.g(n, b'nodeID'), c=[float((lo[0] + hi[0]) / 2), float((lo[1] + hi[1]) / 2)], r=float(max(hi[0] - lo[0], hi[1] - lo[1]) / 2), z=float(hi[2]), top=q[np.abs(q[:, 2] - hi[2]) < .1]))
    props = []
    for e in m.entities():
        if m.cls(e) not in ('prop_static', 'prop_dynamic'): continue
        o = m.origin(e)
        if o[1] < CUT + 6 and o[2] > -150: props.append(dict(e=e, o=o, model=m.P(e, 'model', ''), gen=node_vg(m, e) in ('tw_gen', 'tw_screens'), vg=node_vg(m, e), cls=m.cls(e)))
    # ---- out: the forest in the lane, the end wall, generated props inside the new trenches
    O = np.array([p['o'] for p in props]); y_ = O[:, 1]; edge = 260 * fbm(O[:, 0] / 900., y_ / 900., 3.3, 2, seed=78); veg = np.array([VEG in p['model'] for p in props])
    lane = (y_ < -1580) & (np.abs(O[:, 0]) < 2700 + .06 * np.maximum(-y_ - 1600, 0) + edge) & veg; dp, _ = dn(O[:, 0], y_)
    endw = np.array([abs(abs(p['o'][0]) - 1628) < 30 and abs(p['o'][1] + 992) < 4 and any(k in p['model'] for k in ('revet_', 'sandbag')) for p in props])
    hit = (dp < 60) & (y_ < CUT - 2) & ~lane & ~endw; gone = lane | endw | hit; mine = [p for p, g in zip(props, gone) if g and not p['gen']]
    if mine: sys.exit('patch_extend: %d objects of skink52 stand in the way, nothing written: %s' % (len(mine), [(p['model'], p['o']) for p in mine[:5]]))
    if endw.sum() != 4: sys.exit('patch_extend: TARGET MISMATCH: %d end wall props (4 expected)' % endw.sum())
    kept = [p for p, g in zip(props, gone) if not g]
    KP = np.array([p['o'][:2] for p in kept if any(k in p['model'] for k in ('tree_', 'stump', 'log_', 'wreck', 'tank', 'sandbag', 'crate', 'wire', 'cheval'))])
    C, rej = pick_craters([(p['c'][0], p['c'][1], p['r'] * 1.15) for p in pools], KP, RS); rep['craters'] = dict(new=len(C), rejected=rej, existing_pools=len(pools))
    # ---- the surface
    SC = [me for n, me in sheets]
    # the end wall's bank lifted the front sheet's last corner (|x| 1556..1572) by 9 u; with the wall gone it would stand through the front sandbags: it takes the height the sheet has at y -960
    ref = {1: [], -1: []}
    for mi in SC:
        for p in mi['P']:
            if abs(p[1] + 960) < .1 and 1530 < abs(p[0]) < 1573: ref[1 if p[0] > 0 else -1].append((abs(p[0]), p[2]))
    rep['corner_lowered'] = 0
    for mi in SC:
        for p in mi['P']:
            if 1550 < abs(p[0]) < 1573 and -1010 < p[1] < -970:
                r = sorted(ref[1 if p[0] > 0 else -1]); z_ = float(np.interp(abs(p[0]), [v[0] for v in r], [v[1] for v in r])); rep['corner_lowered'] += int(p[2] > z_ + .05); p[2] = min(p[2], z_)
    def sheet_z(x, y):                                     # exact: the sheets over the tile at one point (only used along y -992)
        best = -1e9
        for mi in SC:
            if mi['P'][:, 0].min() - 1 > x or mi['P'][:, 0].max() + 1 < x or mi['P'][:, 1].min() - 1 > y: continue
            if 'L' not in mi: mi['L'] = loops(mi)
            for l in mi['L']:
                q = mi['P'][l]
                if q[:, 0].min() - 1e-6 > x or q[:, 0].max() + 1e-6 < x or q[:, 1].min() - 1e-6 > y or q[:, 1].max() + 1e-6 < y or abs(PS.newell(q)[2]) < .3: continue
                for k in range(1, len(l) - 1):
                    A, B, C_ = q[0], q[k], q[k + 1]; den = (B[1] - C_[1]) * (A[0] - C_[0]) + (C_[0] - B[0]) * (A[1] - C_[1])
                    if abs(den) < 1e-9: continue
                    u = ((B[1] - C_[1]) * (x - C_[0]) + (C_[0] - B[0]) * (y - C_[1])) / den; v = ((C_[1] - A[1]) * (x - C_[0]) + (A[0] - C_[0]) * (y - C_[1])) / den
                    if min(u, v, 1 - u - v) > -1e-6: best = max(best, u * A[2] + v * B[2] + (1 - u - v) * C_[2])
        return best
    def open_z(x, y, d):
        near = np.clip(1 - (d - 116) / 150, 0, 1); g0 = LY.ground_low(x, y); live = bil(H, x, y); e = np.minimum(np.clip((3584 - np.abs(x)) / 160, 0, 1), np.clip((-1536 - y) / 90, 0, 1))
        for p in pools: near = near * np.clip((np.hypot(x - p['c'][0], y - p['c'][1]) - 1.2 * p['r']) / 60, 0, 1)
        near = np.where(d < 116, 1.0, near)
        return live * (1 - near) + g0 * near + crater_h(C, x, y) * (1 - near) * e, g0
    def top_raw(x, y):
        d, f = dn(x, y); z, g0 = open_z(x, y, d)
        b = g0 + LY.bank(np.maximum(d, 0), f) * (1 - .8 * ruin(x, y)) + 1.5 * fbm(x / 60., y / 60., 4.5, 1, seed=15) * np.clip((d - 24) / 24, 0, 1)
        z = np.where(d < 114, np.maximum(b, z), z)
        w = np.clip((2300 - np.abs(x)) / 64, 0, 1) * np.clip((y + 1720) / 64, 0, 1) * (d > 0); return z + w * np.maximum(bil(H, x, y) - z, 0), d      # over the playable galleries (y -1616..-1280) nothing is dug deeper than today, except the trench itself
    cx = {}
    def corr(x):                                            # what has to be added at y -992 so the new ground meets the live sheets there
        for v in np.unique(np.round(x, 3)):
            if v not in cx: h = max(sheet_z(v, CUT), float(bil(H, [v], [CUT])[0])); cx[v] = h - float(top_raw(np.array([v]), np.array([CUT]))[0][0])
        return np.array([cx[v] for v in np.round(x, 3)])
    def top_z(x, y):
        x = np.asarray(x, float); y = np.asarray(y, float); z, d = top_raw(x, y); ax = np.abs(x); live = bil(H, x, y)
        k = (ax >= STRIP[0]) & (ax <= STRIP[1]) & (y > CUT - 48)
        if k.any(): z[k] += corr(x[k]) * np.clip(1 - (CUT - y[k]) / 48, 0, 1)
        k = (y > -1024) & ((ax <= STRIP[0] + 32) | (ax >= STRIP[1] - 32)); w = np.clip(np.minimum(np.abs(ax - STRIP[0]), np.abs(ax - STRIP[1])) / 32, 0, 1); z[k] = (live * (1 - w) + z * w)[k]
        fix = np.abs(ax - 3584) < .01; fix |= (np.abs(y + 1536) < .01) & ((ax <= 1024) | (ax >= 2560)); fix |= (y > -1536) & (y <= -1024) & ((np.abs(ax - 1024) < .01) | (np.abs(ax - 2560) < .01))
        fix |= (np.abs(y + 1024) < .01) & ((ax <= STRIP[0]) | (ax >= STRIP[1])); z[fix] = live[fix]; return z, d
    one = lambda f, x, y: float(f(np.array([float(x)]), np.array([float(y)]))[0][0])
    # ---- triangulate: the area is the changed tiles + the two strips
    area = [(x, y, x + 512., y + 512.) for y in np.arange(EDGE, -1536, 512.) for x in np.arange(-3584., 3584, 512.)] + [(x, -1536., x + 512, -1024.) for x in (-2560., -2048., -1536., 1024., 1536., 2048.)]
    strips = [(STRIP[0], STRIP[2], STRIP[1], STRIP[3]), (-STRIP[1], STRIP[2], -STRIP[0], STRIP[3])]; pts, border, segs = [], [], []
    for (x0, y0, x1, y1) in area + strips:
        r = 16. if y0 >= -1536 else 32. if y0 >= MID else 64.
        X, Y = np.meshgrid(np.arange(x0, x1 + 1, r), np.arange(y0, y1 + 1, r), indexing='ij'); q = np.stack([X.ravel(), Y.ravel()], 1)
        if r == 64:
            X, Y = np.meshgrid(np.arange(x0, x1 + 1, 32.), np.arange(y0, y1 + 1, 32.), indexing='ij'); f = np.stack([X.ravel(), Y.ravel()], 1); on2 = (f[:, 0] % 64 == 0) & (f[:, 1] % 64 == 0); d, _ = dn(f[:, 0], f[:, 1]); q = np.concatenate([q, f[(d < 150) & ~on2]])
        on = (q[:, 0] == x0) | (q[:, 0] == x1) | (q[:, 1] == y0) | (q[:, 1] == y1); d, _ = dn(q[:, 0], q[:, 1]); pts.append(q[(d > 4) | on])
        c = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]; border += list(zip(c, c[1:] + c[:1]))
    for s in (1, -1):
        for w in RINGS:
            for p, q in union_edges(RS[s], w, EDGE, CUT):
                p, q = (s * p[0], p[1]), (s * q[0], q[1]); segs.append((p, q, 32. if max(p[1], q[1]) > -1700 else 64.))
            for a_, b_, c_, d_ in RS[s]:                    # where the outline leaves the area (seam, map edge)
                for yy in (EDGE, CUT):
                    if b_ - w <= yy < d_ + w: pts.append(np.array([[s * (a_ - w), yy], [s * (c_ + w), yy]]))
    for n, mi in sheets:                                    # the live sheets' own vertices on the cut: the strip shares them, so there is no hairline between two different polylines
        q = mi['P'][np.abs(mi['P'][:, 1] - CUT) < .01]; k = (np.abs(q[:, 0]) >= STRIP[0]) & (np.abs(q[:, 0]) <= STRIP[1]) & (np.abs(np.abs(q[:, 0]) - 1628) > 60.01); pts.append(np.column_stack([q[k, 0], np.full(k.sum(), CUT)]))
    L = np.unique(np.round(np.concatenate(pts), 3), axis=0); P2, TR, SG, rounds = triangulate(L, segs, border); rep['triangulation'] = dict(points=len(P2), rounds=rounds)
    cen = P2[TR].mean(1); tkey = np.full(len(TR), -1); keys = area + strips
    for k, (x0, y0, x1, y1) in enumerate(keys): tkey[(cen[:, 0] > x0) & (cen[:, 0] < x1) & (cen[:, 1] > y0) & (cen[:, 1] < y1)] = k
    # a triangle that straddles a tile border would tear the split: none may exist
    k = tkey >= 0; TR, cen, tkey = TR[k], cen[k], tkey[k]; K = np.array(keys)[tkey]; tp = P2[TR]
    stray = (tp[:, :, 0].min(1) < K[:, 0] - .01) | (tp[:, :, 0].max(1) > K[:, 2] + .01) | (tp[:, :, 1].min(1) < K[:, 1] - .01) | (tp[:, :, 1].max(1) > K[:, 3] + .01)
    if stray.any(): sys.exit('patch_extend: %d triangles cross a tile border, first at %s' % (stray.sum(), cen[stray][:3]))
    fl = np.zeros(len(TR), bool)
    for s in (1, -1): k = cen[:, 0] * s > 0; fl[k] = inside(RS[s], RINGS[0], np.abs(cen[k, 0]), cen[k, 1])
    zt, dv = top_z(P2[:, 0], P2[:, 1]); nP = len(P2); P3 = np.concatenate([np.column_stack([P2, zt]), np.column_stack([P2, LY.ground_low(P2[:, 0], P2[:, 1]) - LY.DEPTH + silt(P2[:, 0], P2[:, 1])])])
    ed, walls = {}, []                                      # wall faces between the top and the foot copies, along every edge with floor on one side and ground on the other
    for t, tri in enumerate(TR.tolist()):
        for k in range(3): ed[(tri[k], tri[(k + 1) % 3])] = t
    for (i, j), t in ed.items():
        u = ed.get((j, i))
        if u is not None and fl[t] and not fl[u]: walls.append(((j + nP, i + nP, i, j), tkey[u]))
    rep['walls'] = len(walls)
    # ---- normals and paint
    Hv, _ = SM.visible_ground(tiles); ax = np.abs(LX); k = (LYg <= -1024) & (ax <= 3584) & ((LYg <= -1536) | ((ax >= 1024) & (ax <= 2560))); k |= (LYg <= CUT) & (ax >= STRIP[0]) & (ax <= STRIP[1])
    z, d = top_z(LX[k], LYg[k]); Hv[k] = z; hole = np.zeros(Hv.shape, bool); hole[k] = d < 2; Hv = SM.fill(Hv, hole)
    N16 = SM.lattice_normals(Hv, SM.SIGMA); N64 = SM.lattice_normals(Hv, 2.4); Nf = SM.lattice_normals(LY.ground_low(LX, LYg), 1.0); Ng = np.where((LYg < MID)[..., None], N64, N16)
    def nrm_of(floor):
        def f(ff, vi, p):
            g = SM.sample(Ng, p[:, 0], p[:, 1]); q = floor[ff]
            if q.any(): g[q] = SM.sample(Nf, p[q, 0], p[q, 1])
            return g / np.linalg.norm(g, axis=1, keepdims=True)
        return f
    LB = np.full(Hv.shape, np.nan); LT = np.full(Hv.shape, np.nan)       # the live battle paint on the lattice, for the run-in
    for t in tiles:
        if t['ty'] < MID or t['ty'] > -1024 or abs(t['tx'] + 256) > 4096 or t['mat'] != BB: continue
        mi = PS.mesh_info(m, t['i']); Bv, Tv = PS.vertex_paint(m, mi)[:2]; n = 512 // t['res']; gb = np.zeros((n + 1, n + 1)); gt = gb.copy(); gb[t['gi'], t['gj']] = Bv[:, 0]; gt[t['gi'], t['gj']] = Tv[:, 0]
        QX, QY = np.meshgrid(np.arange(33) * 16., np.arange(33) * 16., indexing='ij'); i0, j0 = PT.li(t['tx']), PT.lj(t['ty']); LB[i0:i0 + 33, j0:j0 + 33] = PT.tri_interp(gb, t['res'], QX, QY); LT[i0:i0 + 33, j0:j0 + 33] = PT.tri_interp(gt, t['res'], QX, QY)
    LB0, LT0 = np.nan_to_num(LB, nan=1.), np.nan_to_num(LT, nan=.86)
    def paint(x, y, d):
        g, t = paint_new(x, y, d); w = nml_new(x, y); t = t * (1 - w * (NML_MUD * (1 - g) + NML_GRASS * g)); lb, lt = bil(LB0, x, y), bil(LT0, x, y); wl = nml_live(x, y); sh = NML_MUD * (1 - lb) + NML_GRASS * lb
        lt = lt / (1 - wl * sh) * (1 - w * sh)
        k = np.clip((-1100 - y) / 330, 0, 1) * np.where(y > MID, np.clip((3584 - np.abs(x)) / 300, 0, 1), 1); k = np.where((d < 114) & (y < -1008), np.maximum(k, np.clip((-1000 - y) / 40, 0, 1)), k)
        return lb * (1 - k) + g * k, lt * (1 - k) + t * k
    b3, t3 = paint(P3[:, 0], P3[:, 1], np.concatenate([dv, np.full(nP, 1e9)])); b3[nP:] = 0; t3[nP:] = np.clip(t3[nP:], 0, .78) * .82      # trench floor: wet mud, darker
    src = next(t['i'] for t in tiles if t['mat'] == BB and t['res'] == 16); stat = collections.defaultdict(lambda: [0, 0, 0]); old_tris = sum(2 * by[(int(x0), int(y0))]['nfaces'] for (x0, y0, x1, y1) in area)
    def emit(md, tri_ids, wl, mat):
        """one mesh: ground triangles (welded to quads), floor, walls (the foot vertices carry the dark, so nothing is unwelded)"""
        f_ = fl[tri_ids]; F = weld_quads(P2, TR[tri_ids][~f_]); ng = len(F); Ff = weld_quads(P2, TR[tri_ids][f_]) if f_.any() else []; F = F + [[v + nP for v in f] for f in Ff] + [list(w) for w in wl]
        ids, inv = np.unique(np.concatenate([np.array(f) for f in F]), return_inverse=True); out = []; c = 0
        for f in F: out.append(inv[c:c + len(f)].tolist()); c += len(f)
        wall = np.zeros(len(F), bool); wall[ng + len(Ff):] = True; floor = np.zeros(len(F), bool); floor[ng:ng + len(Ff)] = True
        return write_mesh2(m, md, P3[ids], out, b3[ids], t3[ids], mat, nrm_of(floor), wall=wall)
    for k, key in enumerate(keys):
        ids = np.nonzero(tkey == k)[0]; wl = [w for w, q in walls if q == k]
        if k < len(area):
            t = by[(int(key[0]), int(key[1]))]; r = emit(t['md'], ids, wl, BB); mod(t['i'], ['mesh'], 'south tile rebuilt: trench, banks, shell holes, mud paint (%d faces)' % r['faces']); z_ = 'A' if key[1] >= -1536 else 'B' if key[1] >= MID else 'C'
        else:
            e, md = PS.clone_mesh_node(m, src, nid); r = emit(md, ids, wl, BB); T_['add'].append(dict(type='CMapMesh', why='strip y -1024..-992 behind the opened end wall (%d faces)' % r['faces'])); z_ = 'strip'
        stat[z_][0] += 1; stat[z_][1] += r['faces']; stat[z_][2] += r['tris']
    rep['ground'] = dict(tris_before=old_tris, tris_after=sum(v[2] for v in stat.values()), zones={k: dict(meshes=v[0], faces=v[1], tris=v[2]) for k, v in stat.items()})
    # ---- cut: the live tile row and the live sheets behind the end wall
    cutrep = []
    def cut(n, mi, test, what):
        Ls = loops(mi); keep = [l for l in Ls if not test(mi['P'][l].mean(0))]
        if len(keep) == len(Ls): return
        used = np.unique(np.concatenate([np.array(l) for l in keep])); re_ = {v: i for i, v in enumerate(used)}; Bv, Tv = PS.vertex_paint(m, mi)[:2]; cc = np.array([mi['P'][l].mean(0) for l in keep]); nz = np.array([PS.newell(mi['P'][l])[2] for l in keep])
        d_, _ = LY.trench_dist(cc[:, 0], cc[:, 1]); fl_ = (d_ < 48) & (what == 'tile')
        write_mesh2(m, mi['md'], mi['P'][used], [[re_[v] for v in l[-1:] + l[:-1]] for l in keep], Bv[used, 0], Tv[used, 0], BB, nrm_of(fl_), wall=nz < SM.NZ_MIN); mod(n, ['mesh'], '%s: %d of %d faces behind the end wall cut' % (what, len(Ls) - len(keep), len(Ls)))
        cutrep.append(dict(node=m.g(n, b'nodeID'), what=what, side='ct' if mi['P'][used, 0].mean() > 0 else 't', faces_cut=len(Ls) - len(keep), faces_before=len(Ls)))
    for n, mi in sheets: cut(n, mi, lambda c: c[1] < CUT and abs(c[0]) < STRIP[1] + 80, 'parapet sheet' if len(mi['fei']) > 100 else 'seam cap')
    for tx in (1024, 1536, -1536, -2048): t = by[(tx, -1024)]; cut(t['i'], PS.mesh_info(m, t['i']), lambda c: c[1] < CUT and STRIP[0] < abs(c[0]) < STRIP[1], 'tile')
    rep['cut'] = cutrep
    # ---- paint only: no man's land tiles y -1536..-1024 lose the darkening's old southern fade; the forest tiles beside the lane lose their dirt at the border
    for t in tiles:
        a1 = t['ty'] == -1536 and abs(t['tx'] + 256) < 1024; a2 = t['ty'] < MID and t['mat'] == BF and t['tx'] in (3584, -4096)
        if not (a1 or a2): continue
        mi = PS.mesh_info(m, t['i']); bp = PS.sdata(m, mi['fst']['VertexPaintBlendParams:0']); tc = PS.sdata(m, mi['fst']['VertexPaintTintColor:0']); h = np.nonzero(np.array(mi['efi']) >= 0)[0]
        v = np.array(mi['vdi'])[np.array(mi['evi'])[h]]; e = np.array(mi['evd'])[h]; Q = mi['P'][v]; Bb, Cc = np.array(bp[2], float), np.array(tc[2], float)
        if a1: g = np.clip(Bb[e, 0], 0, 1); s_ = NML_MUD * (1 - g) + NML_GRASS * g; Cc[e, :3] *= ((1 - nml_new(Q[:, 0], Q[:, 1]) * s_) / (1 - nml_live(Q[:, 0], Q[:, 1]) * s_))[:, None]; tc[2] = Cc.tolist()
        else:
            b0 = Bb[e, 0].copy(); Bb[e, 0] *= np.clip((np.abs(Q[:, 0]) - 3584) / 300, 0, 1)
            if np.abs(b0 - Bb[e, 0]).max() < 1e-4: continue
            bp[2] = Bb.tolist()
        mod(t['i'], ['mesh'], 'paint only: ' + ("no man's land darkening carried south" if a1 else 'grass at the lane border')); rep['paint_only_tiles'] = rep.get('paint_only_tiles', 0) + 1
    # ---- y -992: a lip under the sheets, the void behind the end planks closed, the trench water carried on under the block
    rep['close'] = []; bl = lambda x, y=CUT: float(bil(H, [x], [y])[0])
    wsrc = {}
    for n in m.children(m.world):
        if m.type(n) != b'CMapMesh' or node_vg(m, n) != 'tw_gen': continue
        mt = [x.decode() for x in m.g(m.g(n, b'meshData'), b'materials') or []]
        if len(mt) != 1 or 'water' not in mt[0]: continue
        q = np.array(m.mesh_points(n)); q = q[np.abs(q[:, 1] - CUT) < .01]
        if len(q) >= 2 and np.ptp(q[:, 2]) < .01 and abs(np.abs(q[:, 0]).min() - 1572) < .1 and abs(np.abs(q[:, 0]).max() - 1684) < .1: wsrc[1 if q[0, 0] > 0 else -1] = (n, mt[0], q[np.argsort(q[:, 0])])
    if len(wsrc) != 2: sys.exit('patch_extend: TARGET MISMATCH: trench water at the end wall found on %d sides (2 expected)' % len(wsrc))
    for s in (1, -1):
        at_ = np.nonzero((np.abs(P2[:, 1] - CUT) < .001) & (P2[:, 0] * s >= STRIP[0]) & (P2[:, 0] * s <= STRIP[1]))[0]; at_ = at_[np.argsort(P2[at_, 0])]; PV, FA = [], []
        def face(*p):                                       # own vertices per face; normal set by the caller's order
            FA.append(list(range(len(PV), len(PV) + len(p)))); PV.extend(p)
        ncap = nlip = 0; gapmax = 0.
        for rng_ in ((STRIP[0], 1568.), (1688., STRIP[1])):
            v = at_[(np.abs(P2[at_, 0]) >= rng_[0] - .01) & (np.abs(P2[at_, 0]) <= rng_[1] + .01)]; X, Z_ = P2[v, 0], zt[v]
            for x0, x1, z0, z1 in zip(X[:-1], X[1:], Z_[:-1], Z_[1:]):          # the lip: 8 u north under whatever lies on top, at least 2.5 u lower
                h0, h1 = (min(max(sheet_z(x, CUT + 8), bl(x, CUT + 8)), z) - 2.5 for x, z in ((x0, z0), (x1, z1))); face((x0, CUT, z0), (x1, CUT, z1), (x1, CUT + 8, h1), (x0, CUT + 8, h0)); nlip += 1
            xi = (1568.8 if rng_[1] == 1568. else 1687.2) * s; X2 = np.append(X, xi) if abs(X[-1]) == 1568 else np.insert(X, 0, xi) if abs(X[0]) == 1688 else np.append(X, xi) if abs(X[-1]) == 1688 else np.insert(X, 0, xi)
            zi = sheet_z(xi, CUT); top_ = lambda x: zi if abs(x - xi) < .01 else float(np.interp(x, X, Z_))
            N_ = np.unique(np.round(np.concatenate([X2, np.arange(math.ceil(X2.min() / 16) * 16, X2.max(), 16.)]), 3))
            for x0, x1 in zip(N_[:-1], N_[1:]):             # the void between the carved tile and the ground over it: closed on the line, seen from both sides
                b0, b1, t0_, t1_ = bl(x0), bl(x1), top_(x0), top_(x1); gapmax = max(gapmax, t0_ - b0, t1_ - b1)
                if max(t0_ - b0, t1_ - b1) < .3: continue
                t0_, t1_ = max(t0_, b0), max(t1_, b1); q = [(x0, b0), (x1, b1), (x1, t1_), (x0, t0_)]; q = [p for i, p in enumerate(q) if p != q[i - 1]]
                face(*[(x, CUT, z) for x, z in q]); face(*[(x, CUT + .5, z) for x, z in q[::-1]]); ncap += 1
        nn = np.array([PS.newell(np.array([PV[i] for i in f])) for f in FA]); wl = np.abs(nn[:, 2]) < .5; e, md = PS.clone_mesh_node(m, src, nid)
        write_mesh2(m, md, np.array(PV), FA, np.zeros(len(PV)), np.full(len(PV), .64), BB, nrm_of(np.zeros(len(FA), bool)), wall=wl); T_['add'].append(dict(type='CMapMesh', why='closing piece at y -992: lip under the sheets, void behind the end planks'))
        n, wm, q = wsrc[s]; xs_ = q[:, 0]; ys_ = [CUT, CUT - 16, CUT - 32, SILT[2]]; W_ = np.array([(x, y, float(q[0, 2])) for y in ys_ for x in xs_]); nx = len(xs_)
        F_ = [[j * nx + i, (j + 1) * nx + i, (j + 1) * nx + i + 1, j * nx + i + 1] for j in range(len(ys_) - 1) for i in range(nx - 1)]; e, md = PS.clone_mesh_node(m, n, nid)
        write_mesh2(m, md, W_, F_, np.zeros(len(W_)), np.ones(len(W_)), wm, lambda ff, vi, p: np.tile([0, 0, 1.], (len(ff), 1))); T_['add'].append(dict(type='CMapMesh', why='trench water carried on under the block'))
        rep['close'].append(dict(side='ct' if s > 0 else 't', lip_quads=nlip, cap_quads=ncap, void_height_max=round(gapmax, 1), water=dict(source=m.g(n, b'nodeID'), material=wm, z=float(q[0, 2]), y=[CUT, SILT[2]], x=[float(xs_.min()), float(xs_.max())])))
    # ---- pools: the ground under and just round each, before / after
    pl = []
    for p in pools:
        q = p['top']; c = np.array(p['c']); ring = c + (q[:, :2] - c) * 1.15; xs = np.concatenate([q[:, 0], [c[0]], ring[:, 0]]); ys = np.concatenate([q[:, 1], [c[1]], ring[:, 1]]); d_, _ = dn(c[:1], c[1:]); e = in_area(xs, ys)
        chg = np.where(e, np.abs(top_z(xs, ys)[0] - bil(H, xs, ys)), 0)
        pl.append(dict(node=p['nid'], at=[round(v) for v in p['c']], r=round(p['r']), water_z=round(p['z'], 1), trench_dist=round(float(d_[0])), max_ground_change=round(float(chg.max()), 2)))
    rep['pools'] = pl
    # ---- props out, props re-seated
    for p, g in zip(props, gone):
        if g: T_['remove'][str(m.g(p['e'], b'nodeID'))] = dict(i=p['e'], why='forest in the lane' if VEG in p['model'] else 'end wall' if abs(p['o'][1] + 992) < 4 else 'inside a new trench')
    dead = {p['e'] for p, g in zip(props, gone) if g}; ch = dmx.geta(m.E[m.world], b'children'); par = m.parent_of()
    if not all(par[e] == m.world for e in dead): sys.exit('patch_extend: a prop to remove is inside a group, nothing written')
    ch[2] = [c for c in ch[2] if c not in dead]; m.prune_refs()
    kind = lambda p: (('vista card' if 'vista' in p['model'] else 'full tree' if ('/trees/' in p['model'] or 'beech' in p['model']) else 'bush / grass') if VEG in p['model'] else ('end wall: ' if abs(p['o'][1] + 992) < 4 else 'in a trench: ') + p['model'].split('/')[-1][:-5])
    rep['removed'] = dict(collections.Counter(kind(p) for p, g in zip(props, gone) if g))
    ko = np.array([p['o'] for p in kept]); zn, _ = top_z(ko[:, 0], ko[:, 1]); zo = bil(H, ko[:, 0], ko[:, 1]); mv = []
    for p, a_, b_, i in zip(kept, zn, zo, in_area(ko[:, 0], ko[:, 1])):
        if not i or abs(a_ - b_) <= .5: continue
        if p['gen']: q = dmx.geta(m.E[p['e']], b'origin'); q[2] = [q[2][0], q[2][1], float(q[2][2] + a_ - b_)]; mod(p['e'], ['origin'], 'follows its ground')
        mv.append(dict(node=m.g(p['e'], b'nodeID'), model=p['model'].split('/')[-1][:-5], at=[round(v) for v in p['o']], dz=round(float(a_ - b_), 1), moved=p['gen']))
    rep['kept_props_ground_moved'] = sorted(mv, key=lambda r: -abs(r['dz']))
    # ---- scorch overlays (tw_craters): in the chain 8d_dress lays them later on the final ground; on a finished map they are draped again
    for n in m.children(m.world):
        if m.type(n) != b'CMapMesh' or node_vg(m, n) != 'tw_craters': continue
        mi = PS.mesh_info(m, n); P = mi['P'].copy()
        if P[:, 1].min() > CUT or P[:, 2].mean() < -190: continue
        k = in_area(P[:, 0], P[:, 1])
        if not k.any(): continue
        dz = top_z(P[k, 0], P[k, 1])[0] - bil(H, P[k, 0], P[k, 1])
        if np.abs(dz).max() < .3: continue
        P[k, 2] += dz; PS.sdata(m, mi['vst']['position:0'])[2] = [[float(v) for v in p] for p in P]; mod(n, ['mesh'], 'scorch overlay follows its ground'); rep['overlays_redraped'] = rep.get('overlays_redraped', 0) + 1
    # ---- new props and clips
    import ext_props
    pr = ext_props.place(RS, STEPS, lambda x, y: one(top_z, x, y), lambda x, y: one(dn, x, y), pools, C, kept); rep['new_props'] = {}
    for q in pr:
        e = m.new_entity('prop_static', [float(v) for v in q['o']], dict(model=TW(q['m']), rendercolor='255 255 255', skin='default', solid=q['solid'], bakelighting=q['bake'], disableshadows=q['noshadow'], lodlevel='-1', baketoworld='0', rendertocubemaps='1'), angles=[float(v) for v in q['a']])
        dmx.set_(m.E[e], b'customVisGroup', dmx.T_STR, b'tw_gen'); dmx.geta(m.E[e], b'scales')[2] = [float(v) for v in q['s']]; T_['add'].append(dict(type='CMapEntity', **{'class': 'prop_static'}, why='%s zone %s' % (q['m'], q['zone'])))
        z_ = rep['new_props'].setdefault(q['zone'], {}); z_[q['m']] = z_.get(q['m'], 0) + 1
    rep['clips'] = []
    for n in list(m.children(m.world)):
        if m.type(n) != b'CMapMesh' or node_vg(m, n) != 'tw_gen': continue
        q = m.mesh_points(n)
        if len(q) != 8: continue
        q = np.array(q); lo, hi = q.min(0), q.max(0)
        if abs(hi[1] + 992) > .1 or abs(lo[1] + 996) > .1: continue
        e, md = PS.clone_mesh_node(m, n, nid); mi = PS.mesh_info(m, e); s = 1 if lo[0] > 0 else -1; fz = float(LY.ground_low(np.array([s * 1628.]), np.array([-994.]))[0]) - 72; NP = mi['P'].copy(); up = NP[:, 2] > (lo[2] + hi[2]) / 2; NP[up, 2] = lo[2]; NP[~up, 2] = fz - 2
        PS.sdata(m, mi['vst']['position:0'])[2] = [[float(v) for v in p] for p in NP]; T_['add'].append(dict(type='CMapMesh', why='player clip under the existing end slab'))
        rep['clips'].append(dict(side='ct' if s > 0 else 't', existing=[lo.round(1).tolist(), hi.round(1).tolist()], new=[NP.min(0).round(1).tolist(), NP.max(0).round(1).tolist()]))
    if a.nonav:
        import patch_nav as PN
        tm = PN.template(m)
        for nm, b in (('ct', (1400., -1536., -110., 2000., -998., 60.)), ('t', (-2000., -1536., -110., -1400., -998., 60.)), ('lane', (-3584., EDGE, -125., 3584., -1536., 160.))):      # clear of the sap ramps (|x| 2140.., z -147..-126) and over the galleries
            name = 'tw_nonav_ext_' + nm; PN.add_box(m, tm, b, name, nid); T_['add'].append(dict(type='CMapEntity', **{'class': 'func_nav_markup'}, name=name, why='NONAV over the south extension')); T_['add'].append(dict(type='CMapMesh', why='its box'))
        rep['nonav'] = 3
    if len(rep['clips']) != 2: sys.exit('patch_extend: TARGET MISMATCH: %d end clips (2 expected)' % len(rep['clips']))
    nb = m.save(os.path.abspath(a.out)); T_['output'] = os.path.abspath(a.out); base = os.path.splitext(os.path.abspath(a.out))[0]
    json.dump(T_, open(a.targets or base + '.targets.json', 'w'), indent=1); json.dump(rep, open(a.report or base + '.report.json', 'w'), indent=1); json.dump(dict(craters=C.tolist(), props=pr), open(base + '.placed.json', 'w'))
    np.savez_compressed(base + '.surf.npz', Hv=Hv, H=H)
    print('patched map: %s (%s bytes); ground %s; %d nodes changed, %d removed, %d added; %.0f s' % (a.out, nb, rep['ground'], len(T_['modify']), len(T_['remove']), len(T_['add']), time.time() - t0))


SILT = (6.0, -1010.0, -1032.0)                              # mud bank behind the block: height, where it starts, where the water sheet ends inside it
def silt(x, y):
    y = np.asarray(y, float); return SILT[0] * np.clip((SILT[1] - y) / 14, 0, 1) * np.clip((y + 1080) / 36, 0, 1) * (np.abs(np.abs(np.asarray(x, float)) - 1628) < 62)


def in_area(x, y):
    ax = np.abs(x); return (ax < 3584) & ((y < -1536) | ((ax > 1024) & (ax < 2560) & (y < -1024)) | ((ax > STRIP[0]) & (ax < STRIP[1]) & (y < CUT)))


if __name__ == '__main__': main()
