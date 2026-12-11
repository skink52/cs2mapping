"""Trench dressing from the old ideas list (11 Dec 2026, skink52: "telephone wire on posts, periscopes, wattle and hurdle revetments,
crater decals, distant gun flashes on the horizon at night"), as one guarded delta patch (chain stage 8d_dress, after 8p_float).
Periscopes were already in (make_map.py, 40 % of the fire bays). Reads the input map (never writes it); writes the patched copy, the
guard's target list, a report and the rig list for the script mock.

usage: python tools/patch_dress.py [--in V] [--out V] [--targets T] [--report R] [--stage out/addon] [--no-guard]

1. Wattle and hurdle revetments: about a third of the generated plank revetments (vis group tw_gen, revet_planks_a / _b, 64 and 128 u)
   become woven ones (tools/p_trench.py revet_wattle*, revet_hurdle*: the same footprint and trench face). Chosen per 384-u stretch of
   trench and side, so a run of trench is lined one way, not a patchwork. Model swap only (kv:model); broken planks and iron stay.
2. Telegraph line: field telegraph poles (tools/p_trenchlife.py tl_telepole, tl_telepole_end) behind each support trench, every ~256 u,
   wires sagging pole to pole. A pole that would stand in a trench, a crater, a shelter or on a prop moves along the line (up to 48 u);
   each pole is stretched along its wires (scale x) and pitched to meet the next pole's insulators.
3. Crater scorch: csgo_static_overlay meshes (tools/p_craters.py materials) lying 0.75 u over the final ground in the larger shell holes
   (layout.CRATERS that are real holes in the built ground, dry ones only), in vis group tw_craters: no physics, no shadows, lightmapped.
   Grouped into one mesh per 2048-u cell.
4. Distant gun flashes: rigs far behind each side's lines (tw_gunflash_<ct|t>_N, info_particle_system tools/p_gunflash.py, start_active
   0) and one far rumble emitter per side (tw_gunflash_snd_<ct|t>, point_soundevent tw.gunflash_boom). src/modules/74_weather.js
   ripples them in the dark only.
skink52's own objects (vis group tw_user or none) are never touched.
Level: "simulated" (patch_guard --strict, check_float on the output); not seen in CS2 (docs/TESTING.md Y17). AI-generated (Claude) for skink52.
"""
import argparse, importlib.util, json, math, os, subprocess, sys, time, zlib
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
REPO = os.path.normpath(os.path.join(PROJ, '..', '..'))
OUT = os.path.join(PROJ, 'out')
sys.path.insert(0, HERE)
import layout as LY        # noqa: E402
sys.path.remove(HERE)


def _load(name, fn):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, fn))
    mod = importlib.util.module_from_spec(spec); sys.modules[name] = mod; spec.loader.exec_module(mod)
    return mod


CF = _load('tw_check_float', 'check_float.py')
PS = _load('tw_patch_seams', 'patch_seams.py')
sys.path[:] = [os.path.join(REPO, 'tools')] + [p for p in sys.path if os.path.normcase(os.path.abspath(p or '.')) != os.path.normcase(HERE)]
import vmapedit as V      # noqa: E402
import dmx                # noqa: E402
import safepath           # noqa: E402

MDL = lambda n: 'models/tw/%s/%s.vmdl' % (n, n)
KEYS = dict(rendercolor='255 255 255', skin='default', solid='6', bakelighting='1', disableshadows='0', lodlevel='-1', baketoworld='0',
            rendertocubemaps='1')
SND_KEYS = [('startOnSpawn', '0'), ('toLocalPlayer', '0'), ('stopOnNew', '0'), ('saveAndRestore', '0'), ('vscripts', ''), ('parentname', ''),
            ('sourceEntityName', ''), ('sourceEntityAttachment', ''), ('volume', '1'), ('pitch', '1')]
SWAP_FROM = {'revet_planks_a': 64, 'revet_planks_b': 64, 'revet_planks_a_128': 128, 'revet_planks_b_128': 128}
P_WATTLE, P_HURDLE = 0.20, 0.15
POLE_SPAN = 256.0
POLE_OFF = 150.0                     # behind the support trench's rear wall
CRATER_R = 62.0                      # smaller holes get no scorch
CRATER_MAX = 90
CRATER_MATS = ['materials/tw/craters/tw_crater_%s.vmat' % k for k in 'abc']
FLASH_X = 7400.0                     # far behind each side (the hangars stand at 6150); inside the map's bounds
FLASH_Y = (-3600.0, -2200.0, -800.0, 800.0, 2200.0, 3600.0)
FLASH_Z = 380.0
SND_Z = 300.0
GROUP_POLE, GROUP_CRATER, GROUP_FLASH = 'tw_dress', 'tw_craters', 'tw_gunflash'


def hsh(*v):
    return (zlib.crc32(('%s' % (v,)).encode()) & 0xffffffff) / 4294967296.0


def ground(ctx, x, y, zmax=600.0):
    """highest world surface (sheets, terrain) under x, y below zmax, or None"""
    G = ctx['G']; T, S = ctx['T'], ctx['S']
    ids = np.array(ctx['cell'].get((int(x // G), int(y // G)), ()), int)
    if not len(ids): return None
    ids = ids[S[ids] < 0]
    if not len(ids): return None
    zs = CF.tops(T[ids], x, y)
    zs = zs[np.isfinite(zs) & (zs < zmax)]
    return float(zs.max()) if len(zs) else None


def prop_near(ctx, x, y, r):
    for p in ctx['sc']['props']:
        o = p['o']
        if abs(o[0] - x) < r and abs(o[1] - y) < r and math.hypot(o[0] - x, o[1] - y) < r: return p
    return None


def plan_revet(m):
    out = []
    for e in m.entities():
        if m.cls(e) != 'prop_static' or (m.g(e, b'customVisGroup') or b'') != b'tw_gen': continue
        mdl = m.P(e, 'model', '') or ''
        n = mdl.rsplit('/', 1)[-1][:-5] if mdl.endswith('.vmdl') else ''
        if n not in SWAP_FROM: continue
        o = m.origin(e)
        h = hsh('revet', int(math.floor(o[1] / 384.0)), int(math.copysign(1, o[0])), int(abs(o[0]) > 1800))
        kind = 'wattle' if h < P_WATTLE else 'hurdle' if h < P_WATTLE + P_HURDLE else None
        if kind is None: continue
        to = 'revet_%s%s' % (kind, '_128' if SWAP_FROM[n] == 128 else '')
        out.append(dict(e=e, frm=n, to=to, at=[round(float(v), 1) for v in o]))
    return out


def plan_poles(ctx, water):
    plans, skipped = [], []
    for side in (1, -1):
        y0, y1 = -LY.FRONT_Y + 64.0, LY.FRONT_Y - 64.0
        line = []
        y = y0
        while y <= y1 + 1:
            got = None
            for dy in (0.0, 16.0, -16.0, 32.0, -32.0, 48.0, -48.0):
                yy = y + dy
                x = side * (LY.support_x_at(yy) + LY.HW + POLE_OFF)
                d, _ = LY.trench_dist(np.array([abs(x)]), np.array([yy]))
                if float(d[0]) < 60.0: continue
                if any(math.hypot(x - c[0], yy - c[1]) < c[2] * 1.2 for c in LY.CRATERS): continue
                if any(math.hypot(abs(x) - LY.station_x(sy), yy - sy) < 220 for sy in LY.SHELTER_Y): continue
                if prop_near(ctx, x, yy, 56.0) is not None: continue
                z = ground(ctx, x, yy)
                if z is None or z < -40: continue
                got = (x, yy, z); break
            if got: line.append(got)
            else: skipped.append(dict(side=side, y=round(y), why='no clear ground within 48 u'))
            y += POLE_SPAN
        for k, (x, y, z) in enumerate(line):
            nxt = line[k + 1] if k + 1 < len(line) and abs(line[k + 1][1] - y) < POLE_SPAN * 1.5 else None
            if nxt:
                dx, dy, dz = nxt[0] - x, nxt[1] - y, nxt[2] - z
                L = math.hypot(dx, dy)
                yaw = math.degrees(math.atan2(dy, dx)); pitch = -math.degrees(math.atan2(dz, L))
                plans.append(dict(model=MDL('tl_telepole'), origin=[x, y, z], angles=[pitch, yaw, 0.0], scale=[round(math.hypot(L, dz) / POLE_SPAN, 4), 1.0, 1.0],
                                  why='telegraph pole and wires to the next (%.0f u)' % L))
            else:
                plans.append(dict(model=MDL('tl_telepole_end'), origin=[x, y, z], angles=[0.0, 90.0, 0.0], scale=[1.0, 1.0, 1.0], why='telegraph pole, end of the line'))
    return plans, skipped


def plan_craters(ctx, water):
    picks, skipped = [], []
    cand = sorted([c for c in LY.CRATERS if c[2] >= CRATER_R], key=lambda c: -c[2])
    for (cx, cy, r, dep) in cand:
        if len(picks) >= CRATER_MAX: break
        if any(math.hypot(cx - p[0], cy - p[1]) < (r + p[2]) * 0.9 for p in picks): continue
        zc = ground(ctx, cx, cy);
        rim = [ground(ctx, cx + r * math.cos(a), cy + r * math.sin(a)) for a in np.linspace(0, 2 * np.pi, 8, endpoint=False)]
        rim = [z for z in rim if z is not None]
        if zc is None or len(rim) < 6: skipped.append(dict(at=[round(cx), round(cy)], why='no ground')); continue
        if np.median(rim) - zc < 0.12 * r: skipped.append(dict(at=[round(cx), round(cy)], why='not a hole in the built ground')); continue
        if any(abs(w[0] - cx) < r * 1.6 and abs(w[1] - cy) < r * 1.6 and w[2] > zc - 2 for w in water):
            skipped.append(dict(at=[round(cx), round(cy)], why='water in it')); continue
        d, _ = LY.trench_dist(np.array([abs(cx)]), np.array([cy]))
        if float(d[0]) < r * 1.7 + 24: skipped.append(dict(at=[round(cx), round(cy)], why='too near a trench')); continue
        picks.append((float(cx), float(cy), float(r)))
    return picks, skipped


def crater_patch(ctx, cx, cy, r, k):
    """vertices, quads and per-vertex uv of one crater's overlay: the texture's rim ring (0.6 of its half size) on the hole's rim"""
    half = r / 0.6
    n = max(8, min(36, int(round(2 * half / 18.0))))
    step = 2 * half / n
    rot = hsh('crater', k) * 2 * math.pi
    ca, sa = math.cos(rot), math.sin(rot)
    idx = {}; P = []; UV = []
    for i in range(n + 1):
        for j in range(n + 1):
            u, v = i / n, j / n
            lx, ly = (u - 0.5) * 2 * half, (v - 0.5) * 2 * half
            x, y = cx + ca * lx - sa * ly, cy + sa * lx + ca * ly
            z = ground(ctx, x, y)
            if z is None: continue
            idx[i, j] = len(P); P.append((x, y, z + 0.75)); UV.append((u, v))
    faces = []
    for i in range(n):
        for j in range(n):
            q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            if not all(c in idx for c in q): continue
            cu, cv = (i + 0.5) / n - 0.5, (j + 0.5) / n - 0.5
            if math.hypot(cu, cv) > 0.5: continue                   # the texture is clear outside its circle
            faces.append([idx[c] for c in q])
    used = sorted({v for f in faces for v in f}); remap = {v: t for t, v in enumerate(used)}
    return np.array([P[v] for v in used]), [[remap[v] for v in f] for f in faces], np.array([UV[v] for v in used])


def write_overlay(m, md, P, faces, UV, mat):
    """PS.write_mesh with a per-vertex uv instead of the planar fit, one material, no paint"""
    P = np.asarray(P, float)
    P, faces, at = PS.split_pinches(P, faces, dict(UV=np.asarray(UV, float)))
    UV = at['UV']
    G = PS.halfedges(faces, len(P))
    nhe, nf, nvx = G['nhe'], len(faces), G['nv']
    fn = np.array([PS.newell(P[f]) for f in faces])
    fh = G['E_face'] >= 0
    dv = G['E_dest'][fh]; ff = G['E_face'][fh]
    tex = np.zeros((nhe, 2)); nrm = np.zeros((nhe, 3)); tan = np.zeros((nhe, 4))
    tex[fh] = np.stack([UV[dv, 0], 1.0 - UV[dv, 1]], 1)
    nrm[fh] = fn[ff]; tan[fh] = [1.0, 0.0, 0.0, -1.0]
    L = lambda a: [list(map(float, v)) for v in a]
    S = PS.set_arr
    S(m, md, b'vertexEdgeIndices', G['v_edge'].tolist()); S(m, md, b'vertexDataIndices', list(range(nvx)))
    S(m, md, b'edgeVertexIndices', G['E_dest'].tolist()); S(m, md, b'edgeOppositeIndices', G['E_opp'].tolist())
    S(m, md, b'edgeNextIndices', G['E_next'].tolist()); S(m, md, b'edgeFaceIndices', G['E_face'].tolist())
    S(m, md, b'edgeDataIndices', (np.arange(nhe) >> 1).tolist()); S(m, md, b'edgeVertexDataIndices', list(range(nhe)))
    S(m, md, b'faceEdgeIndices', G['f_edge'].tolist()); S(m, md, b'faceDataIndices', list(range(nf)))
    S(m, md, b'materials', [mat.encode()])

    def fill(arr, n_, values):
        dmx.set_(m.E[arr], b'size', dmx.T_INT, int(n_))
        for nm, s in PS.streams(m, arr).items():
            dd = PS.sdata(m, s)
            if nm in values: dd[2] = values[nm]
            else:
                first = dd[2][0] if dd[2] else 0
                dd[2] = [list(first) if isinstance(first, list) else first for _ in range(n_)]
    fill(m.g(md, b'vertexData'), nvx, {'position:0': L(P)})
    fill(m.g(md, b'faceVertexData'), nhe, {'texcoord:0': L(tex), 'texcoord:1': [[0.0, 0.0]] * nhe, 'normal:0': L(nrm), 'tangent:0': L(tan),
                                         'VertexPaintTintColor:0': [[1.0, 1.0, 1.0, 1.0]] * nhe, 'VertexPaintBlendParams:0': [[0.0, 0.0, 0.0, 0.0]] * nhe})
    fill(m.g(md, b'edgeData'), nhe // 2, {'flags:0': [0] * (nhe // 2)})
    fill(m.g(md, b'faceData'), nf, {'materialindex:0': [0] * nf, 'flags:0': [0] * nf, 'lightmapScaleBias:0': [0] * nf})
    sd = m.g(md, b'subdivisionData')
    if sd is not None and sd >= 0: PS.set_arr(m, sd, b'subdivisionLevels', [0] * nhe)
    return nf


def setn(m, e, k, t, v):
    for at in m.E[e]['attrs']:
        if at[0] == k: at[1] = t; at[2] = v; return
    m.E[e]['attrs'].append([k, t, v])


def main(argv=None):
    ap = argparse.ArgumentParser(description='trench dressing: woven revetments, telegraph line, crater scorch, distant gun flashes')
    ap.add_argument('--in', dest='inp', default=os.path.join(OUT, 'step9', 'chain', '8p_float.vmap'))
    ap.add_argument('--out', default=os.path.join(OUT, 'dress', 'mg_trenchwarfare_dress.vmap'))
    ap.add_argument('--targets'); ap.add_argument('--report'); ap.add_argument('--no-guard', action='store_true')
    ap.add_argument('--stage', default=os.path.join(OUT, 'addon'))
    a = ap.parse_args(argv)
    outp = os.path.abspath(a.out)
    if not safepath.inside(OUT, outp) or os.path.normcase(outp) == os.path.normcase(os.path.abspath(a.inp)):
        sys.exit('patch_dress: --out must be under %s and not the input' % OUT)
    tp = a.targets or os.path.splitext(outp)[0] + '.targets.json'
    rp = a.report or os.path.splitext(outp)[0] + '.report.json'
    t0 = time.time()
    raw = open(a.inp, 'rb').read()
    m = V.Map(a.inp, data=raw); m.path = a.inp
    V.random.seed('patch_dress:%08x:%d' % (zlib.crc32(raw) & 0xffffffff, len(raw)))
    T = dict(input=os.path.abspath(a.inp), input_bytes=len(raw), input_crc32='%08x' % (zlib.crc32(raw) & 0xffffffff), modify={}, remove={}, add=[],
             prefix=['map_asset_references'], root=False)
    for g in (GROUP_POLE, GROUP_CRATER, GROUP_FLASH):
        if any((m.g(e, b'customVisGroup') or b'') == g.encode() for e in range(len(m.E)) if m.E[e]['type'] in (b'CMapEntity', b'CMapMesh')):
            sys.exit('patch_dress: the input already has %s objects (run it on a chain stage); nothing written' % g)
    ctx = CF.load(a.inp, a.stage)
    sc = ctx['sc']
    WT = sc['tris'][sc['kinds'] == CF.CP.K_WATER]
    water = [(float(t[:, 0].mean()), float(t[:, 1].mean()), float(t[:, 2].max())) for t in WT]
    rep = dict(tool='tools/patch_dress.py')
    # 1. revetments
    rv = plan_revet(m)
    for x in rv:
        m.setp(x['e'], 'model', MDL(x['to']))
        T['modify'][str(m.g(x['e'], b'nodeID'))] = dict(i=x['e'], fields=['kv:model'], why='%s -> %s (woven revetment run)' % (x['frm'], x['to']))
    rep['revetments'] = [dict(frm=x['frm'], to=x['to'], at=x['at']) for x in rv]
    # 2. telegraph line
    poles, pskip = plan_poles(ctx, water)
    for p in poles:
        e = m.new_entity('prop_static', p['origin'], dict(KEYS, model=p['model']), angles=p['angles'])
        setn(m, e, b'scales', dmx.T_V3, [float(v) for v in p['scale']])
        dmx.set_(m.E[e], b'customVisGroup', dmx.T_STR, GROUP_POLE.encode())
        T['add'].append(dict(type='CMapEntity', **{'class': 'prop_static'}, why=p['why']))
    rep['poles'] = poles; rep['poles_skipped'] = pskip
    # 3. crater scorch
    picks, cskip = plan_craters(ctx, water)
    src = next(e for e in range(len(m.E)) if m.E[e]['type'] == b'CMapMesh' and (m.g(e, b'customVisGroup') or b'') == b'tw_gen')
    cells = {}
    for k, (cx, cy, r) in enumerate(picks):
        P, F, UV = crater_patch(ctx, cx, cy, r, k)
        if not F: cskip.append(dict(at=[round(cx), round(cy)], why='no faces')); continue
        mat = CRATER_MATS[int(hsh('cmat', k) * 3) % 3]
        cells.setdefault((int(cx // 2048), int(cy // 2048), mat), []).append((P, F, UV, (cx, cy, r)))
    node_id = [max(m.g(e, b'nodeID') or 0 for e in range(len(m.E)) if m.g(e, b'nodeID') is not None) + 1]
    rep['craters'] = []
    for (gx, gy, mat), items in sorted(cells.items()):
        P, F, UV, off = [], [], [], 0
        for p_, f_, uv_, c in items:
            P.append(p_); UV.append(uv_); F += [[v + off for v in f] for f in f_]; off += len(p_)
            rep['craters'].append(dict(at=[round(c[0]), round(c[1])], r=round(c[2]), mat=mat.rsplit('/', 1)[-1]))
        e, md = PS.clone_mesh_node(m, src, node_id)
        nf = write_overlay(m, md, np.concatenate(P), F, np.concatenate(UV), mat)
        for k_, t_, v_ in ((b'customVisGroup', dmx.T_STR, GROUP_CRATER.encode()), (b'disableShadows', dmx.T_INT, 1), (b'physicsType', dmx.T_STR, b'none'),
                           (b'bakelighting', dmx.T_BOOL, True), (b'smoothingAngle', dmx.T_FLOAT, 60.0), (b'renderToCubemaps', dmx.T_BOOL, False)):
            setn(m, e, k_, t_, v_)
        T['add'].append(dict(type='CMapMesh', why='crater scorch overlays, %d holes in cell %d,%d (%d faces)' % (len(items), gx, gy, nf)))
    rep['craters_skipped'] = cskip
    # 4. distant gun flash rigs
    ents = []
    for tg, s in (('ct', 1), ('t', -1)):
        for k, y in enumerate(FLASH_Y, 1):
            o = (s * FLASH_X, y, FLASH_Z)
            e = m.new_entity('info_particle_system', o, dict(targetname='tw_gunflash_%s_%d' % (tg, k), effect_name='particles/tw/tw_gunflash.vpcf', start_active='0'))
            dmx.set_(m.E[e], b'customVisGroup', dmx.T_STR, GROUP_FLASH.encode())
            T['add'].append(dict(type='CMapEntity', **{'class': 'info_particle_system'}, name='tw_gunflash_%s_%d' % (tg, k), why='distant gun flash'))
            ents.append(dict(name='tw_gunflash_%s_%d' % (tg, k), cls='info_particle_system', origin=list(o), angles=[0, 0, 0]))
        o = (s * (FLASH_X - 600.0), 0.0, SND_Z)
        nm = 'tw_gunflash_snd_%s' % tg
        e = m.new_entity('point_soundevent', o, dict([('targetname', nm), ('soundName', 'tw.gunflash_boom')] + SND_KEYS))
        dmx.set_(m.E[e], b'customVisGroup', dmx.T_STR, GROUP_FLASH.encode())
        T['add'].append(dict(type='CMapEntity', **{'class': 'point_soundevent'}, name=nm, why='distant gun rumble'))
        ents.append(dict(name=nm, cls='point_soundevent', origin=list(o), angles=[0, 0, 0], soundName='tw.gunflash_boom'))
    # prefix: subasset counts and the new assets
    counts = {}
    for x in m.entities(): counts[m.cls(x)] = counts.get(m.cls(x), 0) + 1
    used = {m.P(e, 'model', '') for e in m.entities()} - {''}
    for attrs in m.doc.prefix:
        pre = {x[0]: x for x in attrs}
        if b'map_asset_references' in pre:
            have = [v.decode() if isinstance(v, bytes) else v for v in pre[b'map_asset_references'][2]]
            new = [x for x in sorted(used) + CRATER_MATS if x not in have and ('/tw/' in x)]
            pre[b'map_asset_references'][2] = list(pre[b'map_asset_references'][2]) + [x.encode() for x in new]
        if b'map_subasset_reference_names' in pre:
            names = sorted(counts)
            pre[b'map_subasset_reference_types'][2] = [b'entity'] * len(names)
            pre[b'map_subasset_reference_names'][2] = [nm.encode() for nm in names]
            pre[b'map_subasset_reference_counts'][2] = [counts[nm] for nm in names]
            T['prefix'] += ['map_subasset_reference_counts', 'map_subasset_reference_names', 'map_subasset_reference_types']
    os.makedirs(os.path.dirname(outp), exist_ok=True)
    n = m.save(outp)
    T['output'] = outp
    json.dump(T, open(tp, 'w'), indent=1)
    rep['gunflash'] = ents
    json.dump(rep, open(rp, 'w'), indent=1)
    ej = os.path.join(OUT, 'step25', 'patch_dress.entities.json'); os.makedirs(os.path.dirname(ej), exist_ok=True)
    json.dump(dict(tool='tools/patch_dress.py', entities=ents), open(ej, 'w'), indent=1)
    nw = sum(1 for x in rv if 'wattle' in x['to'])
    print('  revetments: %d woven (%d wattle, %d hurdle)' % (len(rv), nw, len(rv) - nw))
    print('  telegraph poles: %d (%d spots skipped)' % (len(poles), len(pskip)))
    print('  crater scorch: %d holes in %d meshes (%d skipped: %s)' % (len(rep['craters']), len(cells), len(cskip),
          ', '.join('%s %d' % (w, sum(1 for s in cskip if s['why'] == w)) for w in sorted({s['why'] for s in cskip}))))
    print('  gun flash rigs: %d' % len(ents))
    print('patched map: %s (%d bytes); %.1f s' % (outp, n, time.time() - t0))
    if not a.no_guard:
        r = subprocess.run([sys.executable, os.path.join(HERE, 'patch_guard.py'), a.inp, outp, tp, '--strict', '--report',
                            os.path.splitext(outp)[0] + '.guard.json'], capture_output=True, text=True)
        print(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-400:])
        if r.returncode: sys.exit('patch_dress: GUARD FAILED')


if __name__ == '__main__':
    main()
