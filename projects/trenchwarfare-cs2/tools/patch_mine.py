"""Chain stage 9w_mine, the last one (after 9v_planes; 24 Dec 2026): the new mines instead of the old galleries, as one guarded delta patch. Plan: mine_plan.py, geometry: mine_mesh.py, furniture: mine_dress.py.
usage: python tools/patch_mine.py --in V --out V [--targets T] [--report R]          then tools/patch_guard.py <in> <out> <targets> --strict
  needs the models and materials of build_mine.py and build_mine_kit.py (out/step45/addon) and the room kit rk_* (tools/build_room.py)
 out    the old gallery mesh with its water, the lintel pieces over the two old mouths, every generated prop, lamp, light map box and nav mark down there, the dressing of the old start scene (tw_start in the chamber)
 in     floors, clay walls, board roofs, water; two open cuts a side and the air shaft cut out of the ground's own faces; props in vis group tw_mine; lamps, light probes, vis hints, light map boxes, nav seeds, player clips along
        the walls and round the cuts; blockers at the new mouth B with the old name undergroundopen
 skink52's things: their two plank blockers stay where they are; the 23 benches that bridged the crouched mouth go (the mouth is open now); their crates, barrels and wheelbarrows move from the landings into the haulage way,
        beside the line, their two lanterns to the new portals. Everything else of theirs is untouched: anything unforeseen in the way stops the stage.
The south communication trench of 24 Dec (layout.COMMS) must be in the map: mouth B leaves it. Stops and writes nothing when a target is not as expected.
27 Dec 2026: one old mine with a line through it (docs/MINE_ONE.md), and the entities of the charge (tw_mine_*, docs/SCRIPT.md "The charge"): names on the lamps that go out or flicker, prop_dynamics it takes away or leaves, its lights, smoke, shakes and sounds.
        Second round: skink52's pile from the old landing goes to the north wall of the outer haulage way (its place of 24 Dec is in the middle of the new rails; mine_plan.PILE_NORTH, PILE: measured with the real shapes of CS2's models); a low clip carries a man over the straw beds. AI-generated (Claude) for skink52."""
import collections, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import mine_paths as MP                             # noqa: E402
import patch_seams as PS, look_lib as L             # noqa: E402
import mine_plan as P, mine_mesh as MM, mine_dress as MD, mine_view as MV      # noqa: E402
V, dmx = PS.V, PS.dmx
if os.environ.get('TW_STAGE_OUT'): L.OUT = os.path.abspath(os.environ['TW_STAGE_OUT'])       # trial runs outside the project
L.ROOTS[:] = [MP.NEW, MP.ROOM] + [r for r in L.ROOTS if r not in (MP.NEW, MP.ROOM)]
VG = 'tw_mine'; TRE = L.GMAT; OLD = 'hr_ancient_blend_groundmud03-grounddirt01-wet.vmat'
TOOL = {'clip': 'materials/tools/toolsplayerclip.vmat', 'lm': 'materials/tools/toolslightmapres.vmat'}
UNDER = lambda o: abs(o[0]) < 2320 and -2050 < o[1] < -880 and -620 < o[2] < -95


def vg(m, e): return (m.g(e, b'customVisGroup', b'') or b'').decode()
def mats(m, n): md = m.g(n, b'meshData'); return [x.decode().lower() for x in m.g(md, b'materials') or []] if md is not None and md >= 0 else []
def setn(m, e, k, t, v):
    for at in m.E[e]['attrs']:
        if at[0] == k: at[1] = t; at[2] = v; return
    m.E[e]['attrs'].append([k, t, v])


def write(m, md, q):
    """a piece of mine_mesh.py into a cloned mesh: own normal, uv and paint per corner"""
    q = MM.tidy(q); F0 = [list(map(int, f)) for f in q['F']]; Pt, F, at = PS.split_pinches(np.asarray(q['P'], float), F0, dict(TI=np.asarray(q['TI'], float), BL=np.asarray(q['BL'], float)[:, None], WT=np.asarray(q['WT'], float)[:, None])); h = PS.halfedges(F, len(Pt)); n, nf, nv = h['nhe'], len(F), h['nv']; tex = np.zeros((n, 2)); nr = np.zeros((n, 3)); ta = np.zeros((n, 4)); ti = np.ones((n, 4)); bp = np.zeros((n, 4)); cor = [{v: k for k, v in enumerate(f)} for f in F]
    for i in range(n):
        f = h['E_face'][i]
        if f < 0: continue
        v = h['E_dest'][i]; k = cor[f][v]; tex[i] = q['UV'][f][k]; nr[i] = q['N'][f][k]; ti[i, :3] = at['TI'][v]; bp[i, 0] = at['BL'][v, 0]; bp[i, 2] = at['WT'][v, 0]
    # tangent along +u of each face
    for f, l in enumerate(F):
        p = Pt[l]; u = np.asarray(q['UV'][f]); e1, e2 = p[1] - p[0], p[2] - p[0]; d1, d2 = u[1] - u[0], u[2] - u[0]; det = d1[0] * d2[1] - d2[0] * d1[1]; t = (e1 * d2[1] - e2 * d1[1]) / det if abs(det) > 1e-12 else np.array([1., 0, 0]); b = (e2 * d1[0] - e1 * d2[0]) / det if abs(det) > 1e-12 else np.array([0, 1., 0]); cor[f]['t'] = (t / max(np.linalg.norm(t), 1e-9), b)
    for i in range(n):
        f = h['E_face'][i]
        if f >= 0: t, b = cor[f]['t']; N = nr[i]; t = t - N * (t @ N); t /= max(np.linalg.norm(t), 1e-9); ta[i] = [*t, 1.0 if np.cross(N, t) @ b > 0 else -1.0]
    l = lambda a: [list(map(float, v)) for v in np.round(a, 5)]; S = lambda k, v: PS.set_arr(m, md, k, v)
    for k, v in ((b'vertexEdgeIndices', h['v_edge']), (b'vertexDataIndices', range(nv)), (b'edgeVertexIndices', h['E_dest']), (b'edgeOppositeIndices', h['E_opp']), (b'edgeNextIndices', h['E_next']), (b'edgeFaceIndices', h['E_face']), (b'edgeDataIndices', np.arange(n) >> 1), (b'edgeVertexDataIndices', range(n)), (b'faceEdgeIndices', h['f_edge']), (b'faceDataIndices', range(nf))): S(k, [int(x) for x in v])
    S(b'materials', [q['mat'].encode()])
    def fill(arr, k, val):
        dmx.set_(m.E[arr], b'size', dmx.T_INT, int(k))
        for nm, s in PS.streams(m, arr).items():
            dd = PS.sdata(m, s)
            if nm in val: dd[2] = val[nm]
            else: z = dd[2][0] if dd[2] else 0; dd[2] = [list(z) if isinstance(z, list) else z for _ in range(k)]
    fill(m.g(md, b'vertexData'), nv, {'position:0': l(Pt)}); fill(m.g(md, b'faceVertexData'), n, {'texcoord:0': l(tex), 'texcoord:1': [[0.0, 0.0] for _ in range(n)], 'normal:0': l(nr), 'tangent:0': l(ta), 'VertexPaintTintColor:0': l(ti), 'VertexPaintBlendParams:0': l(bp)})
    fill(m.g(md, b'edgeData'), n // 2, {'flags:0': [0] * (n // 2)}); fill(m.g(md, b'faceData'), nf, {'materialindex:0': [0] * nf, 'flags:0': [0] * nf, 'lightmapScaleBias:0': [0] * nf}); sd = m.g(md, b'subdivisionData')
    if sd is not None and sd >= 0: PS.set_arr(m, sd, b'subdivisionLevels', [0] * n)


# ---------------------------------------------------------------- cutting rectangles out of the ground
def read_faces(m, n):
    """a world mesh as polygons with their corner attributes: [(P (k,3), A (k,13): normal, uv, tint 4, paint 4)]"""
    i = PS.mesh_info(m, n); g = lambda k: np.array(PS.sdata(m, i['fst'][k])[2], float) if k in i['fst'] else None; tx, nr, tc, bp, tg = g('texcoord:0'), g('normal:0'), g('VertexPaintTintColor:0'), g('VertexPaintBlendParams:0'), g('tangent:0'); k = len(tx); tc = np.ones((k, 4)) if tc is None else tc; bp = np.zeros((k, 4)) if bp is None else bp; out = []; o = np.array(m.g(n, b'origin', [0, 0, 0]), float)
    for he in i['fei']:
        l, h = [], he
        while True:
            l.append(h); h = i['nxt'][h]
            if h == he: break
        d = [i['evd'][x] for x in l]; out.append((i['P'][[i['vdi'][i['evi'][x]] for x in l]] + o, np.concatenate([nr[d], tx[d], tc[d], bp[d]], 1)))
    return out


def half(P_, A, ax, c, sg):
    """the part of a polygon on the side sg * (p[ax] - c) >= 0"""
    d = sg * (P_[:, ax] - c); q, a = [], []; n = len(P_)
    for i in range(n):
        j = (i + 1) % n
        if d[i] >= -1e-7: q.append(P_[i]); a.append(A[i])
        if (d[i] > 1e-7 and d[j] < -1e-7) or (d[i] < -1e-7 and d[j] > 1e-7): t = d[i] / (d[i] - d[j]); q.append(P_[i] + t * (P_[j] - P_[i])); a.append(A[i] + t * (A[j] - A[i]))
    return (np.array(q), np.array(a)) if len(q) > 2 else None


def outside(Pf, Af, r):
    """polygon pieces left when the rectangle r = (x0, y0, x1, y1) is taken out (cut at x0, x1, then y0, y1); None = untouched"""
    x0, y0, x1, y1 = r
    if Pf[:, 0].max() <= x0 + 1e-6 or Pf[:, 0].min() >= x1 - 1e-6 or Pf[:, 1].max() <= y0 + 1e-6 or Pf[:, 1].min() >= y1 - 1e-6: return None
    tri = [(Pf[[0, i, i + 1]], Af[[0, i, i + 1]]) for i in range(1, len(Pf) - 1)]; out = []
    for p, a in tri:
        for ax, c, sg in ((0, x0, -1), (0, x1, 1), (1, y0, -1), (1, y1, 1)):
            q = half(p, a, ax, c, sg)
            if q and np.linalg.norm(np.cross(q[0][1] - q[0][0], q[0][2] - q[0][0])) + np.linalg.norm(np.cross(q[0][-1] - q[0][0], q[0][-2] - q[0][0])) > 1e-4: out.append(q)
            q = half(p, a, ax, c, -sg)
            if q is None: p = None; break
            p, a = q
    return out


def piece_of(faces, mat):
    """polygons back into a mesh piece, vertices welded by position"""
    ix, V_, F, N, U, TI, BL, WT = {}, [], [], [], [], [], [], []
    for p, a in faces:
        f = []
        for q, c in zip(p, a):
            k = tuple(np.round(q, 2))
            if k not in ix: ix[k] = len(V_); V_.append(q); TI.append(c[5:8]); BL.append(c[9]); WT.append(c[11])
            f.append(ix[k])
        keep = [i for i in range(len(f)) if f[i] != f[i - 1]]
        if len(set(f[i] for i in keep)) != len(keep) or len(keep) < 3: continue
        F.append(np.array([f[i] for i in keep])); n = a[keep][:, :3]; N.append(n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)); U.append(a[keep][:, 3:5])
    return dict(mat=mat, P=np.array(V_), F=F, N=N, UV=U, TI=np.array(TI), BL=np.array(BL), WT=np.array(WT))


def main():
    a = L.args(__doc__); K = L.Patch(a, 'patch_mine', V, dmx, PS.safepath); m, C, own = K.m, collections.Counter(), L.Owner(); stop = lambda t: sys.exit('patch_mine: %s: nothing written' % t)
    kids = dmx.geta(m.E[m.world], b'children')
    if any(vg(m, e) == VG for e in m.children(m.world)): stop('the new mines are in this map already')
    world = [n for n in m.children(m.world) if m.type(n) == b'CMapMesh']; old = [n for n in world if any(OLD in x for x in mats(m, n)) and vg(m, n) == 'tw_gen']
    if len(old) != 1: stop('TARGET MISMATCH: %d old gallery meshes (want 1)' % len(old))
    def drop(e, why):
        K.T['remove'][str(m.g(e, b'nodeID'))] = dict(i=e, why=why)
        for c in m.children(e): K.T['remove'][str(m.g(c, b'nodeID'))] = dict(i=c, why='its mesh')
        m.remove_node(e)
    # ---- the ground: which meshes, and how high it is
    box = {}; ground = []
    for n in world:
        ms = mats(m, n)
        if not ms or not (any(TRE == x for x in ms) or 'tw_mud_bank' in ms[0] or 'tw_crater_a' in ms[0] or 'tw_crater_b' in ms[0]): continue
        b = m.bounds(n)
        if b is None: continue
        box[n] = b
        if b[0][0] < 2300 and b[1][0] > -2300 and b[0][1] < -700 and b[1][1] > -1900 and b[1][2] > -200: ground.append(n)
    faces = {n: read_faces(m, n) for n in ground}; tri = [np.array([p[0], p[i], p[i + 1]]) for n in ground if TRE in mats(m, n) for p, _ in faces[n] for i in range(1, len(p) - 1) if p[:, 1].min() < -700 and p[:, 1].max() > -1900]; Z = L.Zs(np.array(tri))
    def top(x, y):
        z, _ = Z.at(x, y); return float(z.max()) if len(z) else float('nan')
    def low(x, y): z, _ = Z.at(x, y); return float(z.min()) if len(z) else float('nan')
    zt = {}
    for s in (1, -1):
        zt[s] = {}
        for hn, (x0, x1, yt, yp, t0, t1) in P.HEADS.items():
            z = [low(s * x, yt + 6.0) for x in np.linspace(t0 + 8, t1 - 8, 7)]; z = [v for v in z if np.isfinite(v)]
            if (len(z) < 5 or max(z) > -45) and os.environ.get('TW_MINE_OLD_TRENCH'): z = [-72.0] * 5          # trial only: a map without the south trench, to see what the stage does with everything else
            if len(z) < 5 or max(z) > -45: stop('TARGET MISMATCH: no trench floor before mouth %s on side %d (%s)%s' % (hn, s, np.round(z, 1), '; is the south communication trench of 24 Dec in this map?' if hn == 'E2' else ''))
            zt[s][hn] = round(float(np.median(z)), 2)
    rects = {}
    for s in (1, -1):
        for hn, (x0, x1, yt, yp, t0, t1) in P.HEADS.items(): rects[(hn, s)] = (min(s * x0, s * x1), yp, max(s * x0, s * x1), yt)
    rects[('shaft', 0)] = P.SHAFT; K.rep['trench_floor'] = {str(k): v for k, v in zt.items()}
    # ---- what stands in the way
    rows = L.prop_rows(m); mine = []; near = lambda o, r, g: r[0] - g < o[0] < r[2] + g and r[1] - g < o[1] < r[3] + g; benches = []; moved = 0
    for p in rows:
        o, b = p['o'], p['model'].split('/')[-1]; u = own.users(p['model'], p['vg'], o) or p['vg'] in ('', 'tw_user'); mouth = 2080 < abs(o[0]) < 2210 and -960 < o[1] < -880 and o[2] < 12
        if u:
            if b == 'tl_bench.vmdl' and mouth: benches.append(p); drop(p['e'], "skink52's bench that bridged the crouched mouth: the mouth is open now"); C["skink52's benches out"] += 1; continue
            if b == 'tl_lantern.vmdl' and mouth: s = 1 if o[0] > 0 else -1; hn = P.HEADS['E1']; K.place(p['e'], [s * (hn[0] + 14), hn[3] + 5, P.floor_at(P.ROOMS['E1'], 0, hn[3] + 5, zt[s]['E1']) + 104 - 12 - 13.5], None, "skink52's lantern: under the new portal"); C["skink52's props moved"] += 1; continue
            if b in ('wheelbarrow01a.vmdl', 'barrel_02_a.vmdl', 'barrel_03_a.vmdl', 'crate_wooden_01_c.vmdl') and UNDER(o) and 1990 < abs(o[0]) < 2090: s = 1 if o[0] > 0 else -1; K.place(p['e'], *(([s * P.PILE[s][0] - o[0], P.PILE[s][1] - o[1], o[2] - 132 - (P.PILE['sunk'] if b.startswith('barrel_03') or b.startswith('crate') and o[2] > -211 else 0)], [p['a'][0], p['a'][1] + 180, p['a'][2]]) if P.PILE_NORTH else ([o[0] - s * 820, o[1] - 314, o[2] - 132], None)), "skink52's stack from the old landing, now in the haulage way"); C["skink52's props moved"] += 1; continue
            if b == 'revet_planks_broken_dyn.vmdl' and mouth or (m.P(p['e'], 'targetname', '') or '') == 'undergroundopen': C["skink52's planks left at mouth A"] += 1; continue
            if b == 'tunnel_set.vmdl' and UNDER(o) or (b == 'tunnel_set.vmdl' and mouth): drop(p['e'], "timber set of the old galleries (moved by skink52)"); C["skink52's timber sets out, with the old galleries"] += 1; continue
            if UNDER(o) or any(near(o, r, 6) for r in rects.values()): mine.append((b, [round(v) for v in o]))
            continue
        if UNDER(o) and p['vg'] != 'tw_mine': drop(p['e'], 'stood in the old galleries'); C['old props out'] += 1; continue
        if b == 'tunnel_set.vmdl' and mouth: drop(p['e'], 'old portal'); C['old props out'] += 1; continue
        for (k, s), r in rects.items():
            if k == 'shaft':
                if near(o, r, 26) and o[2] > -120: drop(p['e'], 'stood where the air shaft comes up'); C['props out of the shaft'] += 1; break
                continue
            yt = r[3]; bd = L.bounds(p['model'])
            if 'revet' in b or 'firestep' in b: hit = r[0] - 40 < o[0] < r[2] + 40 and abs(o[1] - yt) < 9 and abs(math.sin(math.radians(p['a'][1]))) < .5
            else: g = 4 + (min(20, max(abs(v) for v in (*bd[0][:2], *bd[1][:2])) * .55) if bd else 4); hit = near(o, r, g) and o[1] < yt - 1 and o[2] > -135
            if hit: drop(p['e'], 'stood in mouth %s' % k); C['props out of the mouths'] += 1; rep = K.rep.setdefault('out_of_mouths', []); rep.append([b, [round(v, 1) for v in o], round(p['a'][1])]); break
    if mine: stop("%d objects of skink52's are in the way: %s" % (len(mine), mine[:8]))
    # ---- lamps, start scene, notes
    probe = hintE = scape = None; seeds, dead = [], []
    for e in list(m.entities()):
        c = m.cls(e); o = m.origin(e); g = vg(m, e)
        if c.startswith('prop_'): continue
        if c == 'light_omni2' and UNDER(o) and g in ('tw_gen', 'tw_kit', 'tw_start'): drop(e, 'lamp of the old galleries'); C['old lamps out'] += 1
        elif c == 'light_omni2' and mine_like(o) and g in ('tw_gen', 'tw_kit'): drop(e, 'lamp of the old sap'); C['old lamps out'] += 1
        elif c == 'env_combined_light_probe_volume' and m.name(e) == 'tunnel_probe': probe = e
        elif c == 'env_soundscape' and m.P(e, 'soundevent') == 'tw.amb.gallery': K.place(e, [0.0, -1050.0, -330.0], None, 'soundscape in the break-in of the new mines'); K.key(e, 'radius', '330', 'one soundscape a place now, not one for all'); C['soundscape'] += 1; scape = e
        elif c == 'visibility_hint' and UNDER(o) and abs(o[0]) < 1: hintE = e
        elif c == 'func_nav_markup':
            b = m.bounds(m.children(e)[0]) if m.children(e) else None
            if not b: continue
            ctr = [(b[0][i] + b[1][i]) / 2 for i in range(3)]; gen = m.P(e, 'navProperty_NavGen', '')
            if gen == 'WALKABLESEED' and UNDER((*ctr[:2], b[0][2] + 8)): seeds.append(e)
            elif gen == 'NONAV' and b[0][2] < -300 and b[1][2] <= -90 and b[0][1] > -1800 and b[1][1] < -1300: drop(e, 'the old south gallery is gone, the new one keeps its nav'); C['old no-nav boxes out'] += 1
    miss = [k for k, v in (('tunnel_probe', probe), ('vis hint', hintE), ('nav seeds', seeds or None)) if v is None]
    if miss or C['soundscape'] != 1: stop('TARGET MISMATCH: %s not found' % (miss or 'soundscape'))
    # ---- old world meshes out: gallery, its water, light map boxes, the pieces over the old mouths
    drop(old[0], 'the old galleries'); lmbox = clipbox = None; wat = None
    for n in world:
        ms = mats(m, n)
        if n == old[0] or not ms: continue
        b = m.bounds(n)
        if b is None: continue
        lo, hi = b
        if TOOL['lm'] in ms and hi[2] < 0 and lo[2] > -620 and hi[1] < -880 and lo[1] > -1700: lmbox = lmbox if lmbox is not None else n; C['old light map boxes'] += 1; dead.append(n)
        elif 'water' in ms[0] and hi[2] < -190 and lo[2] > -620 and hi[1] < -1000: wat = n; dead.append(n); C['old water'] += 1
        elif TOOL['clip'] in ms and vg(m, n) == 'tw_gen' and clipbox is None and len(m.mesh_points(n)) == 8: clipbox = n
    if lmbox is None or wat is None or clipbox is None: stop('TARGET MISMATCH: no light map box, gallery water or clip box to copy')
    src = next(n for n in ground if TRE in mats(m, n) and vg(m, n) == 'tw_gen')
    # ---- cut the ground
    capmesh = [n for n in ground if TRE in mats(m, n) and 2055 < min(abs(box[n][0][0]), abs(box[n][1][0])) and max(abs(box[n][0][0]), abs(box[n][1][0])) < 2215 and -970 < box[n][0][1] and box[n][1][1] < -885]
    edge = []
    for n in ground:
        out, ch = [], 0
        for p, at in faces[n]:
            if n in capmesh:
                nz = PS.newell(p)[2]
                if abs(nz) < .35 or p[:, 2].min() < -30: ch += 1; continue          # the old lintel and riser
            todo = [(p, at)]
            for r in rects.values():
                nx = []
                for q, c in todo:
                    k = outside(q, c, r)
                    if k is None: nx.append((q, c))
                    else: nx += k; ch += 1
                todo = nx
            out += todo; edge += [v[:2] for q, _ in todo for v in q if any(min(abs(v[0] - r[0]), abs(v[0] - r[2])) < 2e-3 and r[1] - .01 <= v[1] <= r[3] + .01 or min(abs(v[1] - r[1]), abs(v[1] - r[3])) < 2e-3 and r[0] - 9 <= v[0] <= r[2] + 9 for r in rects.values())]
        if not ch: continue
        q = piece_of(out, [x for x in mats(m, n)][0])
        if any(m.g(n, b'origin', [0, 0, 0])): dmx.set_(m.E[n], b'origin', dmx.T_V3, [0.0, 0.0, 0.0]); K.mod(n, ['origin'], 'cut out of the ground')
        write(m, m.g(n, b'meshData'), q); K.mod(n, ['mesh'], 'mouths and air shaft cut out of the ground'); C['ground meshes cut'] += 1; C['ground faces touched'] += ch
    if C['ground meshes cut'] < 5: stop('TARGET MISMATCH: only %d ground meshes at the mouths' % C['ground meshes cut'])
    edge = np.array(edge)
    # ---- the new world geometry
    lamps = P.lamps(); pc, g = MM.build(zt, lamps); tz = lambda x, y: (lambda z: z if np.isfinite(z) else 0.0)(top(x, y))
    def rim(ax, c, lo, hi): q = edge[np.abs(edge[:, ax] - c) < 2e-3] if len(edge) else edge; q = q[(q[:, 1 - ax] > lo + .05) & (q[:, 1 - ax] < hi - .05)]; return sorted({round(float(v), 3) for v in q[:, 1 - ax]})
    for s in (1, -1):
        for n in P.HEADS: pc += MM.heads(g, tz, s, n, rim)
    pc += MM.shaft(tz, rim)
    def node(q, copy, solid=True, group=VG):
        e, md = PS.clone_mesh_node(m, copy, K.nid); write(m, md, q); dmx.set_(m.E[e], b'origin', dmx.T_V3, [0.0, 0.0, 0.0])
        for k, t, v in ((b'customVisGroup', dmx.T_STR, group.encode()), (b'bakelighting', dmx.T_BOOL, True), (b'smoothingAngle', dmx.T_FLOAT, 50.0)): setn(m, e, k, t, v)
        if 'water' in q['mat']: setn(m, e, b'physicsType', dmx.T_STR, b'none'); setn(m, e, b'disableShadows', dmx.T_INT, 1); setn(m, e, b'bakelighting', dmx.T_BOOL, False)
        K.T['add'].append(dict(type='CMapMesh', why=q['name'])); K.assets.add(q['mat']); C['meshes'] += 1; C['triangles'] += sum(len(f) - 2 for f in q['F']); return e
    for q in pc: node(q, src)
    for n in dead: drop(n, 'old galleries: water / light map box')
    # ---- boxes: player clips, light map space
    def boxnode(copy, fn, why, group):
        e, md = PS.clone_mesh_node(m, copy, K.nid); mi = PS.mesh_info(m, e); q = mi['P']; lo, hi = q.min(0), q.max(0); mid = (lo + hi) / 2; PS.sdata(m, mi['vst']['position:0'])[2] = [[float(v) for v in fn(*(p > mid))] for p in q]; dmx.set_(m.E[e], b'origin', dmx.T_V3, [0.0, 0.0, 0.0]); setn(m, e, b'customVisGroup', dmx.T_STR, group.encode()); K.T['add'].append(dict(type='CMapMesh', why=why)); return e
    boxes = clips(zt)
    # the copies are taken from boxes that stay: the light map box is one of the dropped ones, still whole in memory
    for c in boxes: boxnode(clipbox, c['fn'], 'player clip: ' + c['why'], VG); C['clips'] += 1
    for nm, r in P.rooms().items():
        s = 1 if r[0] >= 0 else -1; z = [P.floor_at(r, x, y, zt[s].get(nm.rstrip("'"), -80)) for x in (r[0], r[2]) for y in (r[1], r[3])]; h = r[5] or 112; bb = (r[0] + 2, r[1] + 2, min(z) + 2, r[2] - 2, r[3] - 2, max(z) + h - 2); boxnode(lmbox, lambda i, j, k, bb=bb: (bb[3] if i else bb[0], bb[4] if j else bb[1], bb[5] if k else bb[2]), 'light map space: ' + nm, 'tw_gen'); C['light map boxes'] += 1
    # the clip that closed the south side of the trench where mouth B opens now
    for n in list(m.children(m.world)):
        if m.type(n) != b'CMapMesh' or TOOL['clip'] not in mats(m, n) or vg(m, n) != 'tw_gen': continue
        b = m.bounds(n)
        for s in (1, -1):
            for hn, (x0, x1, yt, yp, t0, t1) in P.HEADS.items():
                lo, hi = b; ax0, ax1 = sorted((s * t0, s * t1))
                if len(m.mesh_points(n)) != 8 or not (abs((lo[1] + hi[1]) / 2 - yt) < 8 and hi[1] - lo[1] < 12 and hi[0] > ax0 + 2 and lo[0] < ax1 - 2): continue
                parts = [(u, w) for u, w in ((lo[0], ax0), (ax1, hi[0])) if w - u > 3]; q = PS.mesh_info(m, n); Pq = q['P']; o = np.array(m.g(n, b'origin', [0, 0, 0]), float); mid = (Pq[:, 0].min() + Pq[:, 0].max()) / 2
                for i, (u, w) in enumerate(parts[1:]): boxnode(n, lambda i_, j_, k_, u=u, w=w, lo=lo, hi=hi: (w if i_ else u, hi[1] if j_ else lo[1], hi[2] if k_ else lo[2]), 'rest of the clip beside mouth %s' % hn, 'tw_gen')
                if parts: u, w = parts[0]; PS.sdata(m, q['vst']['position:0'])[2] = [[float((w if p[0] > mid else u) - o[0]), float(p[1]), float(p[2])] for p in Pq]; K.mod(n, ['mesh'], 'clip opened for mouth %s' % hn)
                else: drop(n, 'clip across mouth %s' % hn)
                C['clips opened'] += 1; break
    # ---- lamps, probes, hints, seeds
    light = dict(brightness_units='1', brightness='1', directlight='3', colormode='0', enabled='1', bouncescale='1.0', shape='0'); over = np.array([[x, y, top(x, y)] for x in np.arange(-2300, 2301, 32.) for y in np.arange(-2050, -700, 32.)]); over = over[np.isfinite(over[:, 2])]
    def ent(cls, o, kv, why, ang=(0, 0, 0), group='tw_mine'):
        e = m.new_entity(cls, [float(v) for v in o], kv, angles=[float(v) for v in ang]); dmx.set_(m.E[e], b'customVisGroup', dmx.T_STR, group.encode()); t = {'type': 'CMapEntity', 'class': cls, 'why': why}
        if kv.get('targetname'): t['name'] = kv['targetname']
        K.T['add'].append(t); return e
    cutc = [((r[0] + r[2]) / 2, (r[1] + r[3]) / 2) for r in rects.values()]
    named = {}; CH = P.CHARGE_FX; tag = lambda s: 'ct' if s > 0 else 't'
    for q in MD.lights(zt):
        o = np.array(q['o']); d = np.linalg.norm(over - o, axis=1); up = over[:, 2] > o[2] + 40; r = q['range']; dg = d[up].min() if up.any() else 1e9; hole = min(math.hypot(o[0] - x, o[1] - y) for x, y in cutc) < 200
        lm = q['lumens']
        if not hole and not q['shadow'] and dg - 18 < min(r, q['h'] + 70):          # so near under the grass its range would end above its own floor (seen in CS2 on 25 Dec: a black floor in the high drive): the light comes from lower down, the lamp stays where it hangs
            for dn in range(4, int(q['h']) - 35, 4):
                o2 = o - [0, 0, dn]; d2 = np.linalg.norm(over - o2, axis=1); up2 = over[:, 2] > o2[2] + 40; g2 = d2[up2].min() if up2.any() else 1e9
                if g2 - 18 >= min(r, q['h'] - dn + 70) or dn >= int(q['h']) - 39: o, dg = o2, g2; C['lights hung lower than their lamps'] += 1; break
        if not hole and not q['shadow'] and dg - 18 < r: k = r / max(80.0, dg - 18); r /= k; lm *= min(1.7, k ** 1.5); C['lamp ranges cut under the grass'] += 1          # a lamp without shadow shines through the earth: shorter, but brighter. One with shadow cannot
        kv = dict(light, color=q['color'], brightness_lumens=str(int(lm)), range='%.0f' % r, castshadows='1' if q['shadow'] else '0'); at = (abs(q['o'][0]), q['o'][1]); s = 1 if q['o'][0] > 0 else -1
        if at == CH['lamp']: kv.update(targetname='tw_mine_lamp_' + tag(s), bouncescale='0', clientSideEntity='0')          # it goes out for good: no baked bounce may stay behind
        elif at in CH['near']: kv.update(targetname='tw_mine_near_%s_%d' % (tag(s), CH['near'].index(at) + 1), clientSideEntity='0')
        if 'targetname' in kv: named[kv['targetname']] = named.get(kv['targetname'], 0) + 1
        ent('light_omni2', o, kv, 'lamp: ' + q['room'], (90, 0, 0)); C['lamps'] += 1
    if len(named) != 2 * (1 + len(CH['near'])) or set(named.values()) != {1}: stop('lamps of the charge: %s' % named)
    # ---- the charge: what the script switches (81_mine.js)
    import patch_gas as PG
    for s in (1, -1):
        g_ = tag(s); nm = lambda k: 'tw_mine_' + (k.replace('*', g_) if '*' in k else k + '_' + g_); at = lambda o: (s * o[0], o[1], o[2])
        for k, (fx, o) in CH['fx'].items(): ent('info_particle_system', at(o), dict(targetname=nm(k), effect_name=fx, start_active='0'), 'the charge: ' + k)
        for k, (co, lm, rg, o) in CH['light'].items(): ent('light_omni2', at(o), dict(targetname=nm(k), brightness_units='1', brightness='1', directlight='2', castshadows='1' if k == 'flash' else '0', colormode='0', enabled='0', bouncelight='0', shape='0', clientSideEntity='0', color=co, brightness_lumens=str(lm), range=str(rg)), 'the charge: ' + k, (90, 0, 0))
        for k, (am, rd, du, fr, o) in CH['shake'].items(): ent('env_shake', at(o), dict(targetname=nm(k), amplitude=str(am), radius=str(rd), duration=str(du), frequency=str(fr), spawnflags='4'), 'the charge: ' + k)
        for k, (ev, o) in CH['snd'].items(): ent('point_soundevent', at(o), dict([('targetname', nm(k)), ('soundName', ev)] + PG.SND_KEYS), 'the charge: ' + k)
        C['charge entities'] += sum(len(CH[k]) for k in ('fx', 'light', 'shake', 'snd'))
    kv = {k.decode(): v.decode() if isinstance(v, bytes) else v for k, t, v in m.E[m.g(probe, b'entity_properties')]['attrs'] if k not in (b'classname',)}
    for nm, x0, x1 in (('tunnel_probe', -760, 760), ('tunnel_probe_ct', 744, 2232), ('tunnel_probe_t', -2232, -744)):
        o = [(x0 + x1) / 2, -1416.0, -200.0]; bx = dict(box_mins='%g -536 -208' % ((x0 - x1) / 2), box_maxs='%g 536 216' % ((x1 - x0) / 2))
        if nm == 'tunnel_probe':
            K.place(probe, o, None, 'light probes of the new mines, middle part')
            for k, v in bx.items(): K.key(probe, k, v, 'light probes of the new mines')
        else: ent('env_combined_light_probe_volume', o, dict(kv, targetname=nm, **bx), 'light probes of the new mines', group='tw_gen')
    hk = {k.decode(): v.decode() if isinstance(v, bytes) else v for k, t, v in m.E[m.g(hintE, b'entity_properties')]['attrs'] if k not in (b'classname',)}; K.place(hintE, [0.0, -1472.0, -272.0], None, 'vis hint over the middle of the new mines'); K.key(hintE, 'box_mins', '-1552 -480 -132', 'vis hint'); K.key(hintE, 'box_maxs', '1552 480 132', 'vis hint')
    for s in (1, -1): ent('visibility_hint', [s * 1884.0, -1404.0, -256.0], dict(hk, box_mins='-332 -452 -148', box_maxs='332 452 152'), 'vis hint over dugout and ways down', group='tw_gen')
    want = P.NAV_SEEDS; tm = (seeds[0], m.children(seeds[0])[0])
    if len(m.mesh_points(tm[1])) != 8: stop('TARGET MISMATCH: the nav seed is not a box')
    def seedbox(mesh, c):
        q = PS.mesh_info(m, mesh); Pq = q['P']; mid = (Pq.min(0) + Pq.max(0)) / 2; b0 = m.bounds(mesh); f = [(b0[0][i] + b0[1][i]) / 2 - mid[i] for i in range(3)]; PS.sdata(m, q['vst']['position:0'])[2] = [[float(c[0] - f[0] + (16 if p[0] > mid[0] else -16)), float(c[1] - f[1] + (16 if p[1] > mid[1] else -16)), float(c[2] - f[2] + (38 if p[2] > mid[2] else 4))] for p in Pq]          # f: the box may sit in a moved node
    for i, c in enumerate(want):
        if i < len(seeds): seedbox(m.children(seeds[i])[0], c); K.mod(m.children(seeds[i])[0], ['mesh'], 'nav seed in the new mines')
        else:
            memo = {}; e = m.import_subtree(m, tm[0], memo, K.nid); me = memo[tm[1]]
            for x in (e, me): dmx.set_(m.E[x], b'referenceID', dmx.T_U64, V.random.getrandbits(63))
            seedbox(me, c); kids[2].append(e); K.T['add'].append({'type': 'CMapEntity', 'class': 'func_nav_markup', 'why': 'nav seed in the new mines'}); K.T['add'].append(dict(type='CMapMesh', why='its box'))
        C['nav seeds'] += 1
    sk = {k.decode(): v.decode() if isinstance(v, bytes) else v for k, t, v in m.E[m.g(scape, b'entity_properties')]['attrs'] if k not in (b'classname',)}; ent('env_soundscape', [0, -1480, -280], dict(sk, radius='560', soundevent='tw.amb.mine_hall'), 'soundscape of the hall: pump and drips (not under the shaft: up there it must not be seen)', group='tw_gen')
    # CS2 takes the nearest soundscape in range that the player sees, and keeps it until he sees another. The mines turn too many corners for one: here one a side where each way comes in, one where it leaves the hall, and the
    # front's own again in the trench before both mouths (or a man who comes up keeps the pump in his ears)
    for s in (1, -1):
        for x, y, z, r, ev, wy in ((1928, -1352, -160, 300, 'tw.amb.gallery', 'turn of sap B'), (2040, -1640, -190, 360, 'tw.amb.gallery', 'dugout'), (640, -1408, -320, 260, 'tw.amb.gallery', 'haulage way'), (500, -1872, -172, 180, 'tw.amb.gallery', 'high drive'), (256, -1176, -330, 140, 'tw.amb.gallery', 'behind the north door'),
                                   (2148, -860, -10, 220, 'tw.amb.front', 'trench before mouth A'), (1932, -796, -10, 220, 'tw.amb.front', 'trench before mouth B')):
            ent('env_soundscape', [s * x, y, z], dict(sk, radius='%d' % r, soundevent=ev), 'soundscape: ' + wy, group='tw_gen'); C['soundscapes'] += 1
    # ---- the aid post of each dugout heals like the dressing stations (the script finds heal_<side>_N by name)
    names = {m.name(e) for e in m.entities()}
    for s, tg in ((1, 'ct'), (-1, 't')):
        old_h = next((e for e in m.entities() if m.name(e) == 'heal_%s_1' % tg), None)
        if old_h is None: stop('TARGET MISMATCH: no heal_%s_1' % tg)
        n = next(i for i in range(1, 17) if 'heal_%s_%d' % (tg, i) not in names); ent('info_target', [s * P.AID[0], P.AID[1], P.AID[2] + 8], dict(targetname='heal_%s_%d' % (tg, n)), 'aid post in the dugout', group='tw_gen'); C['aid posts'] += 1
    # ---- props
    for p in MD.props(zt, g):
        mo = MD.path(p); mach = p['m'].startswith('mine_') and p['why'].startswith(('cover', 'middle', 'room'))
        kv = dict(solid=p['solid'], rendercolor=(L.tint(MD.TW(p['m']), [*p['o'][:2], 0]) or MV.mine_tint(p) or '255 255 255'), skin='default', disableshadows='0' if mach else '1', rendertocubemaps='1' if mach else '0', bakelighting='0')
        if p['why'] in ('wall lining', 'clay at the foot of the wall', 'cable and pipes') or p['why'].startswith('dressing'): kv.update(fademindist='1500', fademaxdist='1900')
        if p.get('dyn'): kv.update(cls='prop_dynamic', targetname='tw_mine_%s_%s' % (p['dyn'], tag(p['o'][0])), StartDisabled='1' if p['dyn'] == 'wreck' else '0'); [kv.pop(k, None) for k in ('fademindist', 'fademaxdist')]; C['props of the charge'] += 1
        K.prop(mo, p['o'], p['a'], VG, p['why'], scale=p['s'], **kv); C['props'] += 1
    for s in (1, -1):
        x0, x1, yt, yp, t0, t1 = P.HEADS['E2']; mo = 'models/tw/mine_blocker/mine_blocker_dyn.vmdl'; K.prop(mo, [s * (t0 + t1) / 2, yt - 3, zt[s]['E2']], [0, 90, 0], VG, 'blocker of mouth B', cls='prop_dynamic', targetname='undergroundopen', solid='6', disableshadows='0', bakelighting='0'); C['blockers'] += 1
        # mouth A is open to the sky now: over skink52's planks (their top is 65 over the British trench floor) a crouch jump gets in before the time. A second one before them, its top 92 over the floor, as wide as the trench; 62 out, so that it stands clear of the mine notice that 9w_block hangs at y -863
        h = P.HEADS['E1']; K.prop(mo, [s * (h[4] + h[5]) / 2, h[2] + 62, zt[s]['E1']], [0, 90, 0], VG, "second blocker of mouth A, before skink52's planks", scale=(1, .72, 1), cls='prop_dynamic', targetname='undergroundopen', solid='6', disableshadows='0', bakelighting='0'); C['blockers'] += 1
        ln = K.rep.get('out_of_mouths', []); wall = [q for q in ln if 'revet' in q[0] and q[1][0] * s > 0]          # a panel that was wider than the mouth leaves bare earth beside it
        for q in wall:
            hn = min(P.HEADS, key=lambda k: abs(P.HEADS[k][2] - q[1][1])); t0_, t1_ = P.HEADS[hn][4:6]; w = 66 if '_128' in q[0] else 34
            for u, v in ((abs(q[1][0]) - w, t0_), (t1_, abs(q[1][0]) + w)):
                if v - u > 14: K.prop(MD.TW('revet_planks_a'), [s * (u + v) / 2, q[1][1], q[1][2]], [0, q[2], 0], VG, 'revetment beside the mouth', scale=((v - u) / 69.0, 1, 1), solid='6', disableshadows='1', bakelighting='0', rendercolor=L.tint(MD.TW('revet_planks_a'), [q[1][0], q[1][1], 0]) or '255 255 255'); C['revetment pieces beside the mouths'] += 1
    missing = sorted({x for x in K.assets if x.endswith('.vmdl') and not L.find(x)})
    if missing: stop('%d models are not staged: %s' % (len(missing), missing[:10]))
    K.rep.update(counts=dict(C)); K.save('new mines: ' + ', '.join('%d %s' % (v, k) for k, v in C.items()))


def mine_like(o): return 2060 < abs(o[0]) < 2230 and -1000 < o[1] < -890 and o[2] < 0


# ---------------------------------------------------------------- clips
def clips(zt):
    """player clips: a smooth face 9 u before every wall (the pit props stand behind it, nobody hangs on one), slabs round the open cuts, the rim of the shaft. fn(i, j, k) -> corner"""
    o = []; T = 9.0
    def add(p00, p10, p11, p01, zf, h, why):
        """a prism on four floor points (x low / high, y low / high order is found here); zf(x, y) = floor"""
        q = sorted([p00, p10, p11, p01]); a, b = sorted(q[:2], key=lambda p: p[1]), sorted(q[2:], key=lambda p: p[1]); c = {(0, 0): a[0], (0, 1): a[1], (1, 0): b[0], (1, 1): b[1]}
        o.append(dict(why=why, fn=lambda i, j, k, c=c, zf=zf, h=h: (*c[(int(i), int(j))], zf(*c[(int(i), int(j))]) + (h if k else -2)), pts=[c[k] for k in ((0, 0), (1, 0), (1, 1), (0, 1))], zf=zf, h=h))
    for n, side, w, a, b in MD.walls():
        r = P.ROOMS.get(n) or P.MID[n]; b0 = n; h = (r[5] or 120) - 1; d = 1 if side[1] == '-' else -1; e = min(T, (b - a) / 3)
        for s in ((1, -1) if n in P.ROOMS else (0,)):
            z = zt[s or 1].get(n, -80); zf = (lambda x, y, r=r, z=z: P.floor_at(r, abs(x) if r in P.ROOMS.values() else x, y, z)); f = s or 1
            pts = [(w, a), (w, b), (w + d * T, b - e), (w + d * T, a + e)] if side[0] == 'x' else [(a, w), (b, w), (b - e, w + d * T), (a + e, w + d * T)]; add(*[(f * x, y) for x, y in pts], zf, h, 'wall of %s' % n)
    for f in MD.F:          # the straw beds on the floor: 9 high, one steps on to them (the models have no hull)
        if not f['m'].startswith('rk_bed') or f.get('skip'): continue
        t = L.tris_of(MD.TW(f['m'])).reshape(-1, 3); (bx0, by0, _), (bx1, by1, _) = t.min(0), t.max(0); c, s_ = math.cos(math.radians(f['yaw'])), math.sin(math.radians(f['yaw'])); z = P.floor_at(P.ROOMS[f['rm']], f['x'], f['y'])
        for s in (1, -1): add(*[(s * (f['x'] + c * u - s_ * v), f['y'] + s_ * u + c * v) for u, v in ((bx0 + 3, by0 + 3), (bx1 - 3, by0 + 3), (bx1 - 3, by1 - 3), (bx0 + 3, by1 - 3))], lambda x, y, z=z: z, 9.0, 'straw bed')
    for hn, (x0, x1, yt, yp, t0, t1) in P.HEADS.items():
        for s in (1, -1):
            r = P.ROOMS[hn]; z = zt[s][hn]; zf = lambda x, y, r=r, z=z: P.floor_at(r, 0, y, z)
            for xw, d in ((x0, -1), (x1, 1)): add((s * xw, yt), (s * xw, yp), (s * (xw - d * 8), yp), (s * (xw - d * 8), yt), zf, 104, 'side of the open cut'); add((s * (xw + d * 4), yt), (s * (xw + d * 4), yp - 4), (s * xw, yp - 4), (s * xw, yt), lambda x, y: -34.0, 144, 'over the side of the open cut')
            add((s * x0, yp), (s * x1, yp), (s * x1, yp - 4), (s * x0, yp - 4), lambda x, y: -12.0, 122, 'over the portal')
            for u, v in ((x0, t0), (t1, x1)): add((s * u, yt), (s * v, yt), (s * v, yt + 4), (s * u, yt + 4), lambda x, y, z=z: z, 180, 'beside the mouth')
    X0, Y0, X1, Y1 = P.SHAFT; add((X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1), lambda x, y: P.HALL_ROOF + 4, 280, 'the air shaft, up to 130 over the grass: who stepped over its lip stood 130 u down on the old clip and never got out'); return o


if __name__ == '__main__': main()
