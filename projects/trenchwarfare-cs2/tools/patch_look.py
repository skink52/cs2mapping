"""The map's look (22 Dec 2026), as TWO guarded stages, so that skink52 can move or delete what the first one adds and the next chain still runs.
usage: python tools/patch_look.py objects --in V --out V [--targets T] [--report R]     stage 8l_look, BEFORE 9_user: everything new
       python tools/patch_look.py keys    --in V --out V [--targets T] [--report R]     stage 9t_tint, the last one: keyvalues only
objects  mud banked against wall feet, fire steps, stumps, trees, crates and barrels (vis group tw_mud: opaque ground in the ground's own texture, uv and vertex paint, no physics,
         no shadow), the timbered briefing room (vis group tw_room: 136 props with skin "room", one frame mesh, all non-solid), the room's own boards and banner in fog-free materials,
         its two rear lamps under the low ceiling. The mud is planned on the props as they will stand AFTER skink52's edits (look_lib.user_rows).
keys     the living trees in October (bare_trees.SWAP / WINTER: model or skin), rendercolor per family (look_lib.FAM), the fade distances of small things off, near dogwoods fade at 5000-5600 and keep their LOD pin, the pin off models with one LOD.
Never touches what is skink52's (look_lib.Owner). Materials: tools/build_step28.py. Rules: docs/OVERHAUL_WARFARE.md section 4. AI-generated (Claude) for skink52."""
import collections, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import patch_seams as PS                      # noqa: E402  the chain's mesh writer; puts the repo's vmapedit / dmx first
import numpy as np                            # noqa: E402
import bare_grass as BG, bare_trees as BT, look_lib as L, look_mud as M, look_room as RM      # noqa: E402
V, dmx, safepath = PS.V, PS.dmx, PS.safepath
SMOKE = ('particles/burning_fx/barrel_burning_engine_smoke_cheap.vpcf', 'particles/barrel_burning_engine_smoke_cheap.vpcf')
def setn(m, e, k, t, v):
    for at in m.E[e]['attrs']:
        if at[0] == k: at[1] = t; at[2] = v; return
    m.E[e]['attrs'].append([k, t, v])


def write(m, md, P, F, UV, TI, WT, BL, mat, flat):
    """faces with their own uv, tint, wetness and blend per vertex, into a cloned mesh"""
    P, F, at = PS.split_pinches(np.asarray(P, float), F, dict(UV=np.asarray(UV, float), TI=np.asarray(TI, float), WT=np.asarray(WT, float), BL=np.asarray(BL, float))); q = PS.halfedges(F, len(P)); n = q['nhe']; nf = len(F); nv = q['nv']
    fn = np.array([PS.newell(P[f]) for f in F]); vn = np.zeros((len(P), 3))
    for f, k in zip(F, fn): vn[f] += k
    vn /= np.linalg.norm(vn, axis=1, keepdims=True) + 1e-9; h = q['E_face'] >= 0; dv = q['E_dest'][h]; ff = q['E_face'][h]; tex = np.zeros((n, 2)); nr = np.zeros((n, 3)); ta = np.zeros((n, 4)); ti = np.ones((n, 4)); bp = np.zeros((n, 4))
    tex[h] = at['UV'][dv]; nr[h] = fn[ff] if flat else vn[dv]; ta[h] = [1, 0, 0, -1]; ti[h, :3] = at['TI'][dv][:, None]; bp[h, 0] = at['BL'][dv]; bp[h, 2] = at['WT'][dv]; l = lambda a: [list(map(float, v)) for v in a]; S = lambda k, v: PS.set_arr(m, md, k, v)
    S(b'vertexEdgeIndices', q['v_edge'].tolist()); S(b'vertexDataIndices', list(range(nv))); S(b'edgeVertexIndices', q['E_dest'].tolist()); S(b'edgeOppositeIndices', q['E_opp'].tolist()); S(b'edgeNextIndices', q['E_next'].tolist()); S(b'edgeFaceIndices', q['E_face'].tolist())
    S(b'edgeDataIndices', (np.arange(n) >> 1).tolist()); S(b'edgeVertexDataIndices', list(range(n))); S(b'faceEdgeIndices', q['f_edge'].tolist()); S(b'faceDataIndices', list(range(nf))); S(b'materials', [mat.encode()])
    def fill(arr, k, val):
        dmx.set_(m.E[arr], b'size', dmx.T_INT, int(k))
        for nm, s in PS.streams(m, arr).items():
            dd = PS.sdata(m, s)
            if nm in val: dd[2] = val[nm]
            else: z = dd[2][0] if dd[2] else 0; dd[2] = [list(z) if isinstance(z, list) else z for _ in range(k)]
    fill(m.g(md, b'vertexData'), nv, {'position:0': l(P)}); fill(m.g(md, b'faceVertexData'), n, {'texcoord:0': l(tex), 'texcoord:1': [[0.0, 0.0]] * n, 'normal:0': l(nr), 'tangent:0': l(ta), 'VertexPaintTintColor:0': l(ti), 'VertexPaintBlendParams:0': l(bp)})
    fill(m.g(md, b'edgeData'), n // 2, {'flags:0': [0] * (n // 2)}); fill(m.g(md, b'faceData'), nf, {'materialindex:0': [0] * nf, 'flags:0': [0] * nf, 'lightmapScaleBias:0': [0] * nf})
    sd = m.g(md, b'subdivisionData')
    if sd is not None and sd >= 0: PS.set_arr(m, sd, b'subdivisionLevels', [0] * n)


def frame_quads(boxes):
    """the timber frame's boxes as quads, grain along each beam"""
    P, F, U = [], [], []
    for b in boxes:
        lo, hi = np.array(b[:3]), np.array(b[3:]); lng = int(np.argmax(hi - lo))
        for ax in range(3):
            for s in (0, 1):
                u, v = [i for i in range(3) if i != ax]; c = []
                for i, j in ((0, 0), (1, 0), (1, 1), (0, 1)): p = np.zeros(3); p[ax] = (lo, hi)[s][ax]; p[u] = (lo, hi)[i][u]; p[v] = (lo, hi)[j][v]; c.append(p)
                k = np.zeros(3); k[ax] = 1 if s else -1
                if np.dot(np.cross(c[1] - c[0], c[2] - c[0]), k) < 0: c = c[::-1]
                oth = [i for i in range(3) if i not in (lng, ax)]; o = len(P); P += [list(x) for x in c]; U += [(x[lng] / 256, x[oth[0]] / 256) if ax != lng else (x[u] / 256, x[v] / 256) for x in c]; F.append([o, o + 1, o + 2, o + 3])
    return P, F, U


def objects(K):
    m, T, C, own = K.m, K.T, collections.Counter(), L.Owner(); G = L.ground(m); props = L.user_rows(L.prop_rows(m)); M.prepare(props)
    src = next(e for e in range(len(m.E)) if m.E[e]['type'] == b'CMapMesh' and (m.g(e, b'customVisGroup') or b'') == b'tw_gen' and L.GMAT in [x.decode().lower() for x in m.g(m.g(e, b'meshData'), b'materials') or []])
    def node(P, F, UV, TI, WT, BL, mat, vg, why, flat=False):
        e, md = PS.clone_mesh_node(m, src, K.nid); write(m, md, P, F, UV, TI, WT, BL, mat, flat)
        for k, t, v in ((b'customVisGroup', dmx.T_STR, vg.encode()), (b'disableShadows', dmx.T_INT, 1), (b'physicsType', dmx.T_STR, b'none'), (b'bakelighting', dmx.T_BOOL, True), (b'smoothingAngle', dmx.T_FLOAT, 60.0), (b'renderToCubemaps', dmx.T_BOOL, False)): setn(m, e, k, t, v)
        T['add'].append(dict(type='CMapMesh', why=why)); K.assets.add(mat); return e
    # ---- mud
    pc, cnt = M.build(G, props, own.users); cells = {}
    for q in pc: cells.setdefault((int(q[0][0][0] // 2048), int(q[0][0][1] // 2048)), []).append(q)
    for k, it in sorted(cells.items()):
        P, F, U, A = [], [], [], []
        for vv, ff, _ in it: o = len(P); P += [v[:3] for v in vv]; U += [v[6:8] for v in vv]; A += [(v[3], v[5], v[4]) for v in vv]; F += [[i + o for i in f] for f in ff]
        A = np.array(A); node(P, F, U, A[:, 0], A[:, 1], A[:, 2], L.MUD, 'tw_mud', 'mud banks, %d pieces' % len(it)); C['mud meshes'] += 1; C['mud quads'] += len(F)
    # ---- the briefing room
    for mo, o, a in RM.props() + RM.props3(): K.prop(mo, o, a, 'tw_room', 'briefing room', rendercolor=L.tint(mo, [o[0], o[1], 0]) or '255 255 255', skin='room'); C['room props'] += 1
    P, F, U = frame_quads(RM.boxes() + RM.boxes3()); node(P, F, U, [1.0] * len(P), [0.0] * len(P), [0.0] * len(P), RM.DARK, 'tw_room', 'briefing room timber frame', flat=True)
    hit = collections.Counter()
    for n, _ in m.walk():
        if m.type(n) != b'CMapMesh' or (m.g(n, b'customVisGroup', b'') or b'') != b'tw_gen': continue
        md = m.g(n, b'meshData'); ms = [x.decode().lower() for x in m.g(md, b'materials') or []] if md is not None and md >= 0 else []
        if RM.BANNER[0] in ms:
            PS.set_arr(m, md, b'materials', [(RM.BANNER[1] if x == RM.BANNER[0] else x).encode() for x in ms]); K.mod(n, ['mesh'], 'fog-free banner'); K.assets.add(RM.BANNER[1]); hit['banner'] += 1; continue
        if RM.OLD_FLOOR not in ms or RM.OLD_WALL not in ms or m.bounds(n)[1][2] > -2400: continue
        hit['room'] += 1; PS.set_arr(m, md, b'materials', [RM.SWAP[x].encode() for x in ms]); K.mod(n, ['mesh'], 'briefing room timber')
        ev, nx, fe, dv, vd = (m.g(md, k) for k in (b'edgeVertexIndices', b'edgeNextIndices', b'faceEdgeIndices', b'edgeVertexDataIndices', b'vertexDataIndices'))
        pos = np.array(PS.sdata(m, PS.streams(m, m.g(md, b'vertexData'))['position:0'])[2], float) + np.array(m.g(n, b'origin', [0, 0, 0]), float); uv = PS.sdata(m, PS.streams(m, m.g(md, b'faceVertexData'))['texcoord:0'])[2]
        for h0 in fe:
            lp = [h0]; h = nx[h0]
            while h != h0: lp.append(h); h = nx[h]
            Q = pos[[vd[ev[h]] for h in lp]]; ax = int(np.argmax(np.abs(PS.newell(Q)))); fl = ax == 2 and Q[:, 2].mean() < -2800; C['room faces laid out'] += 1
            for h, p in zip(lp, Q): uv[dv[h]] = [float(v) for v in ((p[0] / 160, p[1] / 160) if fl else (p[1] / 256, p[0] / 256) if ax == 2 else ((p[1] if ax == 0 else p[0]) / 256, p[2] / 256))]
    for e in list(m.entities()):
        if m.cls(e) != 'light_omni2': continue
        o = [float(v) for v in m.origin(e)]; k = (round(o[0]), round(o[1]))
        if k in RM.LIGHTS and o[2] < -2400: K.place(e, o=[o[0], o[1], RM.LIGHTS[k]], why='briefing room lamp under the low ceiling'); hit['lamps'] += 1
    if dict(hit) != dict(room=1, banner=1, lamps=2): sys.exit('patch_look: TARGET MISMATCH, nothing written: %s (want 1 room mesh, 1 banner, 2 lamps)' % dict(hit))
    # ---- the colour grade: a post_processing_volume is a solid class, without a mesh the compiler drops it (cs2-gotchas), so no compiled map ever had the grade or the exposure limits
    pp = [e for e in m.entities() if m.cls(e) == 'post_processing_volume']
    if len(pp) != 1 or m.g(pp[0], b'children'): sys.exit('patch_look: TARGET MISMATCH, nothing written: want one post_processing_volume without a mesh')
    o = [float(v) for v in m.origin(pp[0])]; c = [[o[i] + s[i] * 64 for i in range(3)] for s in ((-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1))]
    e = node(c, [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]], [(0., 0.)] * 8, [1.0] * 8, [0.0] * 8, [0.0] * 8, 'materials/tools/toolsnodraw.vmat', 'tw_gen', 'box of the colour grade', flat=True)
    setn(m, e, b'physicsType', dmx.T_STR, b'default'); setn(m, e, b'bakelighting', dmx.T_BOOL, False); w = dmx.geta(m.E[m.world], b'children')[2]; w.remove(e); dmx.geta(m.E[pp[0]], b'children')[2].append(e); C['grade box'] += 1
    G.clear(); M._O.clear(); L._M.clear(); L._H.clear(); G = props = pc = None      # room for writing the map and reading it back (the whole job stays under 5 GB)
    K.rep.update(counts=C, mud=cnt); K.save('mud: %d strips, %d collars, %d quads in %d meshes; briefing room: %d props' % (cnt['wall strips'], cnt['collars'], C['mud quads'], C['mud meshes'], C['room props']))


def probe_roof(K, C, top=880):
    """the far light probes' boxes ended at z 900; the poplars behind the lines are up to 1209 high (22 % of the cards reach over 900). Above the box the light drops to 0.62 of it: a sharp
    line through the crowns in CS2 (measured in the pictures, 23 Dec 2026). The boxes now go up to z 380 + 880 = 1260"""
    for e in K.m.entities():
        if K.m.cls(e) != 'env_combined_light_probe_volume' or not K.m.P(e, 'targetname', '').startswith('far_probe_'): continue
        b = K.m.P(e, 'box_maxs', '').split()
        if len(b) == 3 and float(b[2]) in (520, top): C['far probe boxes over the tree tops'] += 1; K.key(e, 'box_maxs', '%s %s %d' % (b[0], b[1], top), 'light probes over the tree tops')
    if C['far probe boxes over the tree tops'] < 8: sys.exit('patch_look: TARGET MISMATCH, nothing written: %d far probe boxes with their roof at 520 (want 8 or more)' % C['far probe boxes over the tree tops'])


HAZE = '0.20'      # None = leave it at .45
def haze(K, C):
    """the sky haze (env_cubemap_fog, from 6,000 u outwards, on the main map's trees too). With the cards brown it is all that is left of the grey: at .45 the trees beyond 12,000 u stay at red / blue .66-.78,
    at .20 they reach .88-.99 (computed, look_out/far_pics.py, 23 Dec 2026). skink52: no grey at distance. The ground mist (env_gradient_fog) is not touched"""
    f = [e for e in K.m.entities() if K.m.cls(e) == 'env_cubemap_fog']
    if len(f) != 1 or float(K.m.P(f[0], 'cubemapfogmaxopacity', '-1')) not in (.45, float(HAZE)): sys.exit('patch_look: TARGET MISMATCH, nothing written: want one env_cubemap_fog with a maximum of .45')
    K.key(f[0], 'cubemapfogmaxopacity', HAZE, 'less sky haze on the far trees'); C['sky haze'] += 1


def keys(K):
    m, C, own = K.m, collections.Counter(), L.Owner(); theirs = []
    for p in L.prop_rows(m):
        e, b = p['e'], p['model']
        if p['cls'] != 'prop_static': continue
        if own.users(b, p['vg'], p['o']):
            if b in BT.SWAP and ('maple_tree' in b or 'small_beech' in b): theirs.append(b); K.key(e, 'model', BT.SWAP[b], 'October trees: skink52, 23 Dec 2026: "turn them brown"'); K.assets.add(BT.SWAP[b])     # place, angles and shape stay
            else: C['left: skink52\'s'] += 1
            continue
        o, mine = own.seed(b, p['o']); f = float(m.P(e, 'fademaxdist', '0') or 0); lod = int(m.P(e, 'lodlevel', '-1') or -1); ch = lambda k, v, why: 0 if k in mine else C.update([k]) if K.key(e, k, v, why) else 0
        if b in BT.SWAP: ch('model', BT.SWAP[b], 'October trees'); K.assets.add(BT.SWAP[b]); C['October models'] += 1
        elif b in BG.SWAP: ch('model', BG.SWAP[b], 'October grass'); K.assets.add(BG.SWAP[b]); C['October grass'] += 1
        elif b in BT.WINTER: ch('skin', 'Winter', 'October trees'); C['poplars, winter skin'] += 1
        t = L.tint(b, o) if o[2] >= -150 else None
        if t: ch('rendercolor', t, 'look: colour')
        if f > 0 and lod < 0: ch('fademindist', '0', 'no fade'); ch('fademaxdist', '0', 'no fade'); C['small things, fade off'] += 1
        elif f > 0 and lod >= 0 and 'dogwood' in b and abs(o[0]) < 3750 and abs(o[1]) < 2300: ch('fademindist', '5000', 'near dogwood'); ch('fademaxdist', '5600', 'near dogwood'); C['near dogwoods 5000-5600'] += 1      # the pin stays: it has 3 LODs
        if lod >= 0 and b in L.ONE_LOD:
            ch('lodlevel', '-1', 'one LOD: the pin does nothing'); C['one-LOD pins off'] += 1
            if f > 0: ch('fademindist', '0', 'no fade'); ch('fademaxdist', '0', 'no fade'); C['viburnum, fade off'] += 1
    if sorted('maple' in b for b in theirs) != [False, True]: sys.exit('patch_look: skink52 said yes for one maple and one beech, found %s: nothing written' % theirs)
    C['skink52\'s two trees'] = len(theirs)
    for e in m.entities():
        if m.cls(e) == 'info_particle_system' and m.P(e, 'effect_name', '') == SMOKE[0]: C['smoke path'] += bool(K.key(e, 'effect_name', SMOKE[1], 'the effect lies in particles/, not in burning_fx/'))
    probe_roof(K, C); HAZE and haze(K, C); K.assets.add(SMOKE[1]); K.rep['counts'] = C; K.save('look keys: %s' % dict(C))


if __name__ == '__main__':
    half = sys.argv.pop(1) if len(sys.argv) > 1 else ''
    if half not in ('objects', 'keys'): sys.exit(__doc__)
    a = L.args(__doc__); K = L.Patch(a, 'patch_look', V, dmx, safepath); K.rep['half'] = half; (objects if half == 'objects' else keys)(K)
