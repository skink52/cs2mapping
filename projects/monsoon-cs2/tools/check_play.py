"""mg_monsoon gameplay checks on the generated vmap (offline; "simulated" in the words of docs/reference/compatibility.md).

usage: check_play.py <map.vmap> [--json out.json] [--only 1,2,...,14] [--verbose] [--nav-plan]

The scene is rebuilt from the vmap itself, not from layout.py: terrain tiles, world meshes (terraces, stairs, ramps, berms, boulders,
karst, the tunnel), player clips, water sheets, and every solid prop's physics hulls (the *_hull*.smd files the .vmdl compiles;
stock trees = a trunk cylinder, other stock models = their measured bounds). Everything is rasterised on a 16-u grid into
  surfaces  up-facing faces: where feet can be (several layers per cell: ground, deck, tunnel floor, roof)
  blockers  walls and undersides, widened by 12 u (a player is 32 wide): z intervals a body cannot overlap
and a directed walk graph is built over it (step up 18 u per cell, drops allowed, body 18..68 u above the feet must be free).

 1 walkability   both base spawn rings in one strongly connected component; every flag, kit station, rack, board seat, mount seat,
                 pad, tunnel portal, flag spawn reachable on foot and back; stuck pockets (places a player can get into from the
                 walkable world and never out of, > 200 u2) with and without a jump (54 u)
1c from above    (24 Dec 2026) where a man under a parachute, off a rope or out of a helicopter can stand (open to the sky, floor under 45 degrees)
                 and from where not even a crouch jump (66 u) leads back to the walkable world, inside the FOOT line: FAILS on a patch of
                 3 cells or more. The band behind the line (up to RING.FOOT_M 200, where the script does not call him out) is listed
1b routes        walking distance (on the walk graph) from each base's spawn ring to each flag; mirror balance A-D, C-E, B-B
 2 sightlines    no line of sight between enemy base spawns; flag-to-flag exposure table; per flag the share of the ground within
                 2500 u that sees it (hard = solid only, soft = with tree crowns and tall grass) and the worst overlook
 3 cover         head-height (>= 62 u) cover pieces within 600 u of each flag, minimum 14 (crouch-height listed)
 4 helicopters   pad cylinder (rotor radius + 60, up to 600 u) free of anything taller than 24 u; approach lanes (30-degree glide to
                 1800 u, at least 3 of 8); karst landing crowns flat (< 10 deg), wide enough and free of nest props
 5 spawn safety  no base / flag spawn in line of sight of an enemy (or neutral) mounted gun or gun pit within 900 u
 6 clipping      props buried (> 35 % of their bounds under the ground / inside world geometry), floating (> 6 u over any support),
                 tree crowns through buildings, non-solid dressing inside solid props, props under water that are not water props
 7 water         sheet edges above the ground (visible edge), sheets overlapping at the same height (z-fight), deep spots
 8 terrain       road / trail slope < 20 deg and cross fall, gullies across roads, bridge ramps meet the banks within 4 u, no ground
                 through walk-in floors, terrain holes covered underneath
 9 nav           seeds on walkable ground; NONAV boxes over no road, flag, spawn or station (walk-on surfaces outside the nav plan,
                 the waterfall shelf, excepted); nav estimate: the walk graph flooded from the seeds and base spawns with the nodes in
                 NONAV boxes taken out (16-u cells, m2, and nav areas projected linearly from a compile: NAV_CAL); every flag,
                 spawn, flag spawn, kit, rack, board seat, mount seat and tunnel portal on that nav; bots route from both spawn rings to
                 every flag and back on it (fails otherwise); warns over NAV_TARGET areas or a nav route NAV_DETOUR x the walking one
                 (24 Dec 2026) and the nav as CS2's generator makes it: it walks THROUGH player clip (1,601 of 20,934 areas of a compile stand
                 inside one), crouches, jumps 54 u and makes no link over an open slot in a floor. FAILS on a slot (4 u or wider, deeper than a
                 step) across a floor bots use: the walk graph above strides over it, so all four gates of the temple gallery were
                 shut for bots unnoticed. Listed: patches bots can enter and not leave (the model errs on the paddy bunds: compare a
                 compile), and the ways on that nav which only a player clip shuts (bots run against it: World sites 'nav_shut')
    --nav-plan   check 9 with the NONAV boxes mv_entities.nonav_boxes() would write now instead of the vmap's (before a regenerate)
10 spawn hull    every teleport destination (base and flag spawns, tunnel portals, board, mount and gun sight seats): a 32 x 32 x 72 player hull
                 from 0.5 u over its origin touches no terrain, world mesh, player clip, solid prop hull or trunk (playtest 1)
11 tunnel hull  (overhaul 1, 16 Dec 2026; overhaul 2: per system of layout.TUNNEL_SYSTEMS, the T network with its village gallery
                 and the CT sap) along every tunnel gallery's centre line (with the 56-u lead-in cuts,
                 every 8 u, the chamber left out): a standing 32 x 32 x 72 hull (axis-aligned, as CS2's) on the highest floor under its
                 3 x 3 footprint must keep >= TUN_CLEAR (76) u to the lowest roof face (earth, timber, clip) over that footprint, and the
                 earth floor under the centre must be under TUN_SLOPE (42) deg. A standing player on a slope rests on the uphill edge of
                 his box: a cell-centre test (check 1) misses the lip where the roof starts. Fails on either; steepest footprint face
                 over 45.6 deg (sv_standable_normal 0.7) is a warning.
12 buildings    (overhaul 2, skink52: "collision around the buildings near flag A is dodgy") every hut, building, vehicle and farm
                 prop with a hull (COLL_MODELS): at feet, hip and chest height (+12 / +36 / +60 over its ground) its collision is sliced
                 and compared with its LOD0 render slice and the ground; collision more than COLL_GAP (10) u from anything drawn is an
                 invisible wall, split into the model's own hulls (listed: a request for the model) and the prop's own footprint player
                 clip (World.clip_footprint: FAILS, except the pig pens' deliberate lid). Doors (DOORS): a 30-u player box walked from 40 u
                 outside to 40 u inside at the floor (side-stepping a drum outside the doorstep): blocked = sham door (listed). Snags: a
                 32-u box ring 20-60 u round the footprint where the box is blocked but a 12-u probe passes for 32+ u (listed).
                 Collision track (16 Dec 2026): hulls are read as CS2 compiles them (only the vmdl's physics files, one convex hull per
                 SingleHull file); the door walk goes on into the room (DOORS: depth per model; the bunkers' open backs included); FAILS
                 on any sham door and on a model with hulls fitted by tools/hull_fit.py more than COLL_FAIL (10) u off what is drawn
                 (hull_fit.KNOWN_RESIDUAL raises that for the residuals kept on purpose). A model hull's gap is the 3D distance to the
                 drawn surface (a slice alone read a hull top 4 u over a flat cart bed as 43 u off), counted only where it faces air
                 reachable from outside the slice (not the seams between fitted pieces or the filled inside of a shut room). The door box
                 stays square to the world axes, as a CS2 player's does (a 44-u door turned 40 degrees blocked it).
                 --focus x,y,r: only the buildings within r of (x, y), every one listed (e.g. the farm by flag A: --focus a,900)
13 cover        (overhaul 6 W2) per zone (flags: 900 u round each flag; paddies; river banks: 150-700 u from the centre line; fields: the
                 rest inside the ring, base plateaus left out): the walkable land cells' distance to the nearest cover (a solid: world mesh,
                 prop hull or trunk, COVER_H 48 u over the lowest walkable ground in the 5 x 5 cells round it). Reports the largest
                 cover-free radius, p98 and the share over COVER_R (256); FAILS when a zone's p98 is over COVER_P98 (256; fields 320).
                 Writes out/cover_dist.npy (the distance per 16-u cell) for the cover pass (out/ov6/w2/sight/cover_pick.py)
14 sniper lanes (overhaul 6 W2) per spawn group (both base spawn rings, the five flag spawn groups): the 5-degree bins in which any
                 walkable ground 2,500-6,000 u away (a standing player, 64 u over his feet, inside the ring) is in line of sight of any
                 spawn point at eye height, solid only (and with foliage). FAILS over LANE_TARGET (base 10, flag 8 of 72 bins)
Exit code 1 when a check fails. Numbers go to out/check_play.json (before / after tables in docs/REVIEW_WORLD_*.md).
"""
import os, sys, json, math, glob, re, time, pickle
from collections import Counter, defaultdict
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); import dmx; dmx.COMPACT = True      # big maps as packed arrays: a tenth of the memory (dmx.COMPACT)
sys.path.insert(0, os.path.normpath(os.path.join(HERE, '..', '..', '..', 'tools')))
import layout as L
import mv_stock as S
import mv_models as M
import placer

OUT = os.path.normpath(os.path.join(HERE, '..', 'out'))
ADDON = os.path.join(OUT, 'addon')
CELL = 16.0
PADW = 12.0                    # blockers are widened by this (player half width 16, a little slack for doorways)
STEP, JUMP, BODY0, BODY1 = 18.0, 54.0, 18.5, 72.0        # overhaul 1: BODY1 68 -> 72 (CS2's standing hull)
TUN_CLEAR, TUN_SLOPE, TUN_STEP = 76.0, 42.0, 8.0         # check 11
STANDABLE = 45.6                                         # check 11 (fix pass 16 Dec): CS2's steepest standable floor, degrees
SWIM = 40.0                     # water deeper than this over a node: the player swims (check 1's walk graph lets him climb out at the surface)
LANE_GLIDE = 30.0               # approach lanes: nothing within 40 u of a line rising this steeply from 60 u over the pad
MOUNT_CONE = 30.0               # CONFIG.MOUNT.CONE in src/00_config.js: a mounted gun traverses this far either side of its rest yaw
MARG = 320.0
X0, Y0 = -(L.MAP_X + MARG), -(L.MAP_Y + MARG)
NX, NY = int(2 * (L.MAP_X + MARG) / CELL), int(2 * (L.MAP_Y + MARG) / CELL)
NC = NX * NY
K_TERRAIN, K_WORLD, K_CLIP, K_HULL, K_WATER, K_TRUNK = 0, 1, 2, 3, 4, 5
# the terrain tiles' material: Valve's de_ancient mud / grass blend, or (overhaul 2) our drier copy from mv_ground.py when mv_terrain uses it
def _terrain_mats():
    ks = ['groundmud03-groundgrass']
    try:
        import mv_terrain as _T
        ks.append(os.path.basename(_T.BLEND_VALLEY).rsplit('.', 1)[0].lower())
    except Exception:
        pass
    ks.append('mv_blend_mud_grass')
    return tuple(dict.fromkeys(ks))
TERRAIN_MATS = _terrain_mats()
WATER_OK = ('reeds', 'rice_clump', 'rice_row', 'sampan', 'pbr', 'mangrove', 'nypa', 'fish_trap', 'water_wall', 'dead_tree', 'bridge_pier', 'truss_span')
FOLIAGE = ('foliage', 'palm', 'weeds', 'grass', 'rice_clump', 'rice_row', 'reeds', 'bamboo', 'rubber_tree', 'dead_tree', 'vine', 'root', 'ext/rs_', 'banyan', 'fern',
           'taro', 'yucca', 'tropical', 'ground_', 'hosta', 'generic_leaf')
TREES = ('banyan', 'palm_tree_0', 'palm_tree_hr', 'palm_tree_small', 'rubber_tree', 'dead_tree', 'rs_jungle_tree', 'rs_jungle_palm', 'rs_coconut_palm', 'generic_tree', 'rs_mangrove',
         'rs_bamboo_bundle', 'bamboo_clump', 'rs_nypa')         # pass 3: the nypa palm is a tree here as in the placer (crown from the trunk)
BUILDINGS = ('hooch', 'camp_hut', 'school', 'gp_tent', 'fdc_bunker', 'bunker_', 'guard_tower', 'checkpoint', 'french_bunker', 'khmer_tower', 'khmer_gate',
             'c123_fuselage', 'conex', 'market_stall', 'latrine', 'shrine')
# walk-in props: local floor rectangles (x0, y0, x1, y1, z) the ground must stay under
FLOORS = {'camp_hut': (-126, -82, 136, 82, 10), 'school': (-144, -94, 144, 94, 0), 'khmer_tower': (-70, -70, 70, 70, 20), 'french_bunker': (-82, -67, 82, 67, 1),
          'c123_fuselage': (-66, -340, 66, 340, 12), 'checkpoint': (-35, 87, 35, 149, 3), 'fdc_bunker': (44, -50, 176, 50, 0)}


def short(m):
    return m.split('/')[-1][:-5] if m.endswith('.vmdl') else m


# ================================================================ geometry sources
_SMD = {}


def smd_tris(path):
    """triangles of an SMD in Hammer model space: (N, 3, 3) positions and (N, 3) mean vertex normals"""
    if path in _SMD: return _SMD[path]
    V = []; Nn = []
    for l in open(path):
        q = l.split()
        if len(q) >= 9 and q[0].lstrip('-').isdigit():
            try:
                V.append((-float(q[2]), float(q[1]), float(q[3]))); Nn.append((-float(q[5]), float(q[4]), float(q[6])))
            except ValueError: pass
    n = len(V) // 3
    T = np.array(V[:n * 3], float).reshape(n, 3, 3); N = np.array(Nn[:n * 3], float).reshape(n, 3, 3).mean(1)
    fn = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    flip = (fn * N).sum(1) < 0                     # make the winding agree with the stored normals (outward)
    T[flip] = T[flip][:, ::-1]
    _SMD[path] = T
    return T


def box_tris(lo, hi):
    x0, y0, z0 = lo; x1, y1, z1 = hi
    c = np.array([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], float)
    q = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return np.array([[c[a], c[b], c[d]] for (a, b, d_, e) in q for (a, b, d) in ((a, b, d_), (a, d_, e))])


_HULL = {}


def convex_tris(P):
    """outward-wound triangles of the convex hull of points (N, 3) (model space)"""
    from scipy.spatial import ConvexHull
    P = np.asarray(P, float)
    try: h = ConvexHull(P)
    except Exception:
        try: h = ConvexHull(P, qhull_options='QJ')
        except Exception: return np.zeros((0, 3, 3))
    T = P[h.simplices]
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    flip = (n * h.equations[:, :3]).sum(1) < 0
    T[flip] = T[flip][:, ::-1]
    return T


def vmdl_hull_tris(model):
    """collision triangles of one of our vmdls as the compiler builds them (collision track, 16 Dec 2026): only the physics files the
    vmdl names (stale *_hull*.smd files next to it are not compiled), each SingleHull file the convex hull of ALL its vertices (the
    GMod conversions' 2-5 slabs in one file were one convex lump in game, not the slabs this check used to read). None: no vmdl"""
    import hull_fit
    p = os.path.join(ADDON, model.replace('/', os.sep))
    if not os.path.isfile(p): return None
    pieces = hull_fit.compiled_hulls(p, ADDON)
    if not pieces: return None
    T = [convex_tris(P) for P in pieces]
    T = [t for t in T if len(t)]
    return np.concatenate(T) if T else None


# (25 Dec) the bounds of the convex hulls in Valve's own .vmdl_c (PHYS block) of the rice sacks, which are solid now
SACK_HULLS = {
    'dust_flour_sack': (((-16.5, -12.7, 0.0), (17.9, 11.8, 8.5)),),
    'dust_flour_sack_stack_01': (((-11.9, -50.1, 0.0), (11.2, -15.5, 33.6)), ((-11.9, -22.6, 0.0), (11.2, 2.0, 40.6)), ((-11.9, -2.0, 0.0), (11.2, 17.8, 31.6)), ((-12.3, 16.8, 0.0), (12.7, 51.8, 14.9)), ((-11.9, -1.5, 30.1), (11.2, 13.7, 40.5))),
    'dust_flour_sack_stack_02': (((-12.3, -11.4, 0.0), (11.6, 44.1, 16.6)), ((-12.2, -45.0, 0.0), (11.6, -7.6, 19.6))),
    'dust_detruis_sack_01': (((-14.0, -11.7, 0.6), (13.4, 14.5, 34.1)),),
    'dust_detruis_sack_02': (((-16.0, -16.0, 0.0), (15.9, 15.9, 46.4)),)}


def model_hull(model, B):
    """-> ('tris', (N,3,3) model space) | ('trunk', radius, height) | None (no collision)"""
    if model in _HULL: return _HULL[model]
    name = short(model); r = None
    if model.startswith('models/mv/ext/'):
        if model in M.TRUNK: r = ('trunk', M.TRUNK[model], B(model)[1][2])
        elif not any(k in model for k in ('ext/rs_',)):
            t = vmdl_hull_tris(model)
            if t is not None: r = ('tris', t)
    elif model.startswith('models/mv/'):
        t = vmdl_hull_tris(model)
        if t is not None: r = ('tris', t)
    elif model in S.TRUNK: r = ('trunk', S.TRUNK[model], B(model)[1][2])
    elif model == S.APACHE['model']: r = ('tris', box_tris((-250, -50, 0), (230, 50, 150)))
    elif name in SACK_HULLS: r = ('tris', np.concatenate([box_tris(a, b) for a, b in SACK_HULLS[name]]))
    elif any(k in model for k in ('aztec_wall', 'rock')):
        lo, hi = B(model); cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
        r = ('tris', box_tris((cx + (lo[0] - cx) * 0.8, cy + (lo[1] - cy) * 0.8, lo[2]), (cx + (hi[0] - cx) * 0.8, cy + (hi[1] - cy) * 0.8, lo[2] + (hi[2] - lo[2]) * 0.85)))
    _HULL[model] = r
    return r


def rot_matrix(ang):
    p, y, r = (math.radians(a) for a in ang)
    cp, sp, cy, sy, cr, sr = math.cos(p), math.sin(p), math.cos(y), math.sin(y), math.cos(r), math.sin(r)
    return np.array([[cp * cy, sp * sr * cy - cr * sy, sp * cr * cy + sr * sy], [cp * sy, sp * sr * sy + cr * cy, sp * cr * sy - sr * cy], [-sp, cp * sr, cp * cr]])


def hull_sig():
    """a short signature of every vmdl and hull SMD under models/mv (count, newest time, total size): the scene cache key"""
    n = 0; t = 0; z = 0
    for dp, dn, fns in os.walk(os.path.join(ADDON, 'models', 'mv')):
        for f in fns:
            if f.endswith('.vmdl') or ('_hull' in f and f.endswith('.smd')):
                st_ = os.stat(os.path.join(dp, f)); n += 1; t = max(t, int(st_.st_mtime)); z += st_.st_size
    return 'c2h%d_%d_%d' % (n, t % 100000000, z % 1000000007)


def load_scene(path, verbose=False):
    """entities + triangle soup of the vmap, cached in out/cache by the vmap's size and time and by the state of our models'
    collision (collision track: a hull refit changes the scene without touching the vmap)"""
    st = os.stat(path); key = '%d_%d_%s_%s' % (st.st_size, int(st.st_mtime), '-'.join(TERRAIN_MATS)[-40:].replace('/', '_'), hull_sig()) + '_bc1_fx2_sk1'   # (+ how terrain is told apart; _bc1: banyan copies read as stock)
    cp = os.path.join(OUT, 'cache', 'play_scene_%s.pkl' % key)
    if os.path.exists(cp) and os.path.getsize(cp) > 0:
        try: return pickle.load(open(cp, 'rb'))
        except Exception: pass                      # partial / old file: rebuild (PLAN_SPAWN S4 review)
    import vmapedit as V
    t0 = time.time()
    m = V.Map(path)
    table, built = S.bounds_table(os.path.join(OUT, 'props.json'))
    B = placer.Bounds(props_json=os.path.join(OUT, 'props.json'), out=ADDON, prefix='mv', table=table)
    ents = []
    # overhaul 3 integration: lod_banyan's LOD'd copies stand where the stock banyans were placed (mv_places swaps the model name
    # only); read them as the stock tree (trunk, crown, bounds), or every check loses the 858 banyans as cover and occluders
    import lod_banyan
    canon = {lod_banyan.our_model(sm): sm for sm in lod_banyan.stock_models()}
    canon.update(__import__('mv_foliage_lod').canon())      # round 8: the wrappers of the ground foliage, palms and vines, judged as the stock plant
    for e in m.entities():
        o = m.origin(e)
        ents.append(dict(cls=m.cls(e), name=m.name(e), model=canon.get(m.P(e, 'model', '') or '', m.P(e, 'model', '') or ''), o=tuple(float(v) for v in o), a=tuple(float(v) for v in m.g(e, b'angles', [0, 0, 0])),
                         s=tuple(float(v) for v in (m.g(e, b'scales', None) or (1, 1, 1))), solid=str(m.P(e, 'solid', '') or ''), msg=m.P(e, 'message', '') or '',
                         nav=m.P(e, 'navProperty_NavGen', '') or ''))
    # ---- world meshes
    tris = []; kinds = []; srcs = []; meshes = []; ladders = []; navboxes = []; fxmeshes = []
    par = m.parent_of()
    for n, _ in m.walk():
        if m.type(n) != b'CMapMesh': continue
        md = m.g(n, b'meshData')
        if md is None or md < 0: continue
        mats = [x.decode().lower() for x in m.g(md, b'materials') or []]
        pos = None
        for st_ in m.g(m.g(md, b'vertexData'), b'streams') or []:
            if m.E[st_]['name'].startswith(b'position'): pos = m.g(st_, b'data')
        fd = m.g(md, b'faceData'); mi = None
        for st_ in m.g(fd, b'streams') or []:
            if m.E[st_]['name'].startswith(b'materialindex'): mi = m.g(st_, b'data')
        fei, evi, nxt, vdi, fdi = (m.g(md, k) for k in (b'faceEdgeIndices', b'edgeVertexIndices', b'edgeNextIndices', b'vertexDataIndices', b'faceDataIndices'))
        if pos is None or fei is None: continue
        o = m.g(n, b'origin', [0, 0, 0]); a = m.g(n, b'angles', [0, 0, 0]); sc = m.g(n, b'scales', [1, 1, 1])
        P = np.array(pos, float) * np.array(sc, float)
        if any(a): P = P @ rot_matrix(a).T
        P = P + np.array(o, float)
        if P[:, 2].max() < L.LOBBY_Z + 1500: continue                       # the lobby
        mat0 = mats[0] if mats else ''
        if 'toolsnavattribute' in mat0:
            p_ = par.get(n); prop = m.P(p_, 'navProperty_NavGen', '') if p_ is not None else ''
            navboxes.append((prop, m.name(p_) if p_ is not None else '', P.min(0).tolist() + P.max(0).tolist())); continue
        if (m.g(n, b'physicsType') or b'') == b'none' and 'water' not in mat0: fxmeshes.append(dict(mat=mat0, mats=mats, lo=P.min(0).tolist(), hi=P.max(0).tolist(), faces=len(fei))); continue      # (playtest 10) drawn, never touched
        if 'toolsinvisibleladder' in mat0: ladders.append(P.min(0).tolist() + P.max(0).tolist()); continue
        if any(k in mat0 for k in ('toolstrigger', 'toolslightmapres', 'toolsskybox', 'toolsnodraw', 'briefing')): continue
        if 'materials/mv/water/mv_fall_' in mat0 or 'banyan_trunk-moss02' in mat0 or any(k_ in mat0 for k_ in ('overlay_ground', 'decals/inferno_trim_decal_leakage', 'decals/moss/moss_decal', 'lightshaft', 'crane_wires', 'cable_kit_01', 'antenna_kit_01', 'dust_grain_basket_color', 'mv/parachute_silk')):   # (mv_village_life: the mat and the kite) (ov7b) overlays / shafts: physicsType none
            # (gen 8, round 5B R8: mv_dress_mil's cable and mast meshes, crane_wires / cable_kit_01 / antenna_kit_01, are physicsType none)
            # (overhaul 7 V5: the liana ropes, tools/mv_vines.py, are physicsType none: nothing touches them; listed like the falls)
            # overhaul 6 W5: the waterfall's sheets and foam ring (tools/mv_waterfall.py) are non-solid visuals (mapbuilder.nonsolid),
            # not water surfaces: read as water, the vertical sheets raised the cells' water level to the lip (80 u) and the foam's
            # edges in mid-pool would read as hanging water edges (check 7). Listed, not used
            fxmeshes.append(dict(mat=mat0, mats=mats, lo=P.min(0).tolist(), hi=P.max(0).tolist(), faces=len(fei))); continue
        kind = K_CLIP if 'toolsplayerclip' in mat0 else K_WATER if 'water' in mat0 else K_TERRAIN if any(k in mat0 for k in TERRAIN_MATS) else K_WORLD
        mid = len(meshes); meshes.append(dict(kind=kind, mat=mat0, lo=P.min(0).tolist(), hi=P.max(0).tolist(), mats=mats))
        for f, he in enumerate(fei):
            loop = []; h = he
            for _ in range(64):
                loop.append(vdi[evi[h]]); h = nxt[h]
                if h == he: break
            for k in range(1, len(loop) - 1):
                tris.append((P[loop[0]], P[loop[k]], P[loop[k + 1]])); kinds.append(kind); srcs.append(-1 - mid)
    if verbose: print('  meshes: %d (%d tris) %.1fs' % (len(meshes), len(tris), time.time() - t0))
    # ---- props: hull triangles, trunks, visual bounds
    props = []; trunks = []
    for i, r in enumerate(ents):
        if r['cls'] not in ('prop_static', 'prop_dynamic') or not r['model'].endswith('.vmdl') or r['o'][2] < L.LOBBY_Z + 1500: continue
        lo, hi = B(r['model']); R = rot_matrix(r['a']); sc = np.array(r['s'])
        c8 = np.array([(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])], float) * sc
        w8 = c8 @ R.T + np.array(r['o'])
        solid = not (r['cls'] == 'prop_static' and r['solid'] == '0') and not (r['cls'] == 'prop_dynamic' and r['solid'] in ('0', ''))
        p = dict(i=i, model=r['model'], name=r['name'], o=r['o'], yaw=r['a'][1], a=list(r['a']), s=r['s'], lo=w8.min(0).tolist(), hi=w8.max(0).tolist(), solid=solid, cls=r['cls'],
                 mlo=list(lo), mhi=list(hi), poly=[(w8[k][0], w8[k][1]) for k in (0, 4, 6, 2)], hull=None)
        if solid:
            h = model_hull(r['model'], B)
            if h is not None and h[0] == 'tris':
                T = (h[1] * sc) @ R.T + np.array(r['o'])
                p['hull'] = 'tris'
                for t in T: tris.append((t[0], t[1], t[2])); kinds.append(K_HULL); srcs.append(len(props))
            elif h is not None:
                p['hull'] = 'trunk'; trunks.append((r['o'][0], r['o'][1], r['o'][2] - 10.0, r['o'][2] + h[2] * r['s'][2], h[1] * r['s'][0], len(props)))
        props.append(p)
    sc_ = dict(ents=ents, tris=np.array(tris, float), kinds=np.array(kinds, np.int8), srcs=np.array(srcs, np.int64), meshes=meshes, props=props, trunks=trunks,
               ladders=ladders, navboxes=navboxes, key=key, fxmeshes=fxmeshes)
    os.makedirs(os.path.dirname(cp), exist_ok=True)
    # (gen 9 check, gen 11) other generations' scenes stay by default: a plain run deleted gen 9's while another check was reading them.
    # MV_CP_KEEP_CACHES=0 removes them (each is one vmap's scene; delete out/cache/play_scene_*.pkl by hand when no check is running)
    if os.environ.get('MV_CP_KEEP_CACHES', '1') == '0':
        for old in glob.glob(os.path.join(OUT, 'cache', 'play_scene_*.pkl')):
            if os.path.normcase(old) == os.path.normcase(cp): continue
            try: os.remove(old)
            except OSError: pass
    tmp_ = '%s.%d.tmp' % (cp, os.getpid())                  # (gen 9 check) per-process: two checks building one key no longer share a .tmp
    with open(tmp_, 'wb') as f: pickle.dump(sc_, f, protocol=4)            # (S4 review) atomic: no 0-byte / partial cache for a reader
    try: os.replace(tmp_, cp)
    except PermissionError:                  # (gen 9 check) Windows (WinError 32): another check holds the same key's file open: it is the same scene
        if not (os.path.exists(cp) and os.path.getsize(cp) > 0): raise
        try: os.remove(tmp_)
        except OSError: pass
    if verbose: print('  scene: %d tris, %d props, %.1fs' % (len(tris), len(props), time.time() - t0))
    return sc_


# ================================================================ rasteriser
def raster(T, expand=0.0, chunk=3000000):
    """triangles (N, 3, 3) -> per covered cell centre: (tri index, flat cell, z of the plane there, zlo, zhi over the widened cell)"""
    N = len(T)
    if N == 0: return [np.zeros(0, np.int64)] * 2 + [np.zeros(0)] * 3
    x = T[:, :, 0]; y = T[:, :, 1]; z = T[:, :, 2]
    ix0 = np.ceil((x.min(1) - expand - X0) / CELL - 0.5).astype(np.int64); ix1 = np.floor((x.max(1) + expand - X0) / CELL - 0.5).astype(np.int64)
    iy0 = np.ceil((y.min(1) - expand - Y0) / CELL - 0.5).astype(np.int64); iy1 = np.floor((y.max(1) + expand - Y0) / CELL - 0.5).astype(np.int64)
    w = ix1 - ix0 + 1; h = iy1 - iy0 + 1
    nrm = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
    area2 = nrm[:, 2]
    elen = np.stack([np.hypot(x[:, (k + 1) % 3] - x[:, k], y[:, (k + 1) % 3] - y[:, k]) for k in range(3)], 1)
    degen = np.abs(area2) < 1e-3 * np.maximum(elen.max(1), 1e-6) ** 2 + 1e-9
    zmin = z.min(1); zmax = z.max(1)
    out = [[], [], [], [], []]
    size = np.maximum(w, h)
    ok = (w > 0) & (h > 0)
    for k in (1, 2, 4, 8, 16, 32, 64, 128, 256, 1024):
        sel = np.nonzero(ok & (size <= k) & (size > k // 2 if k > 1 else True))[0]
        if not len(sel): continue
        per = max(1, chunk // (k * k))
        for c0 in range(0, len(sel), per):
            s = sel[c0:c0 + per]
            dx = np.arange(k)[None, :, None]; dy = np.arange(k)[None, None, :]
            gx = ix0[s, None, None] + dx; gy = iy0[s, None, None] + dy
            valid = (dx < w[s, None, None]) & (dy < h[s, None, None]) & (gx >= 0) & (gx < NX) & (gy >= 0) & (gy < NY)
            px = X0 + (gx + 0.5) * CELL; py = Y0 + (gy + 0.5) * CELL
            sg = np.where(area2[s] >= 0, 1.0, -1.0)[:, None, None]
            ins = valid & ~degen[s, None, None]
            for e in range(3):
                ax = x[s, e][:, None, None]; ay = y[s, e][:, None, None]; bx = x[s, (e + 1) % 3][:, None, None]; by = y[s, (e + 1) % 3][:, None, None]
                ln = np.maximum(elen[s, e][:, None, None], 1e-9)
                d = ((bx - ax) * (py - ay) - (by - ay) * (px - ax)) / ln * sg
                ins &= d >= -expand - 1e-4
            if expand > 0:
                dg = np.nonzero(degen[s])[0]
                if len(dg):                              # vertical faces: distance to the longest edge
                    e = elen[s[dg]].argmax(1)
                    ax = x[s[dg], e][:, None, None]; ay = y[s[dg], e][:, None, None]; bx = x[s[dg], (e + 1) % 3][:, None, None]; by = y[s[dg], (e + 1) % 3][:, None, None]
                    l2 = np.maximum((bx - ax) ** 2 + (by - ay) ** 2, 1e-9)
                    t = np.clip(((px[dg] - ax) * (bx - ax) + (py[dg] - ay) * (by - ay)) / l2, 0, 1)
                    dd = np.hypot(px[dg] - (ax + t * (bx - ax)), py[dg] - (ay + t * (by - ay)))
                    ins[dg] = valid[dg] & (dd <= expand)
            nz = np.where(np.abs(nrm[s, 2]) < 1e-9, 1e-9, nrm[s, 2])
            gxz = (-nrm[s, 0] / nz)[:, None, None]; gyz = (-nrm[s, 1] / nz)[:, None, None]
            zc = z[s, 0][:, None, None] + gxz * (px - x[s, 0][:, None, None]) + gyz * (py - y[s, 0][:, None, None])
            zc = np.clip(zc, zmin[s, None, None], zmax[s, None, None])
            gr = np.minimum(np.hypot(gxz, gyz) * (expand + CELL * 0.5), (zmax - zmin)[s, None, None])
            gr = np.where(degen[s, None, None], (zmax - zmin)[s, None, None], gr)
            zl = np.maximum(zc - gr, zmin[s, None, None]); zh = np.minimum(zc + gr, zmax[s, None, None])
            zl = np.where(degen[s, None, None], zmin[s, None, None], zl); zh = np.where(degen[s, None, None], zmax[s, None, None], zh)
            ii = np.nonzero(ins)
            zl_i, zh_i = zl[ins], zh[ins]
            if expand > 0:
                # (overhaul 3 fix pass) a steep or vertical face got its whole z extent (or the plane's spread over the widened cell, clamped
                # to it) in every cell it touched: a sloped lintel / gable piece of a fitted hut hull read as a band 70 u over the doorstep
                # (real lintel 86 u). The exact z range of the triangle inside the widened cell's square, where that is narrower
                wide = (zh_i - zl_i) > 8.0
                if wide.any():
                    w_ = np.nonzero(wide)[0]
                    ti_ = s[ii[0][w_]]
                    cx_ = (X0 + (gx[ii[0], ii[1], 0] + 0.5) * CELL)[w_]; cy_ = (Y0 + (gy[ii[0], 0, ii[2]] + 0.5) * CELL)[w_]
                    a_, b_ = _tri_zrange_in_box(T[ti_], cx_, cy_, CELL * 0.5 + expand)
                    ok_ = np.isfinite(a_)
                    zl_i[w_[ok_]] = np.maximum(zl_i[w_[ok_]], a_[ok_]); zh_i[w_[ok_]] = np.minimum(zh_i[w_[ok_]], b_[ok_])
                    bad_ = zl_i > zh_i; zh_i[bad_] = zl_i[bad_]
            out[0].append(s[ii[0]]); out[1].append((gx[ii[0], ii[1], 0] * NY + gy[ii[0], 0, ii[2]]).astype(np.int64))
            out[2].append(zc[ins]); out[3].append(zl_i); out[4].append(zh_i)
    return [np.concatenate(o) if o else np.zeros(0, np.int64 if i < 2 else float) for i, o in enumerate(out)]


def _tri_zrange_in_box(T, cx, cy, h):
    """z range of each triangle T (P, 3, 3) clipped to the vertical square prism |x - cx| <= h, |y - cy| <= h (P each): the extremes lie at
    a vertex inside it, where an edge crosses a side plane, or where a corner line of the prism crosses the triangle. inf / -inf: no part
    inside (the caller keeps its own range)"""
    P = len(T); lo = np.full(P, np.inf); hi = np.full(P, -np.inf)
    x0, x1, y0, y1 = cx - h, cx + h, cy - h, cy + h
    def take(z, ok):
        nonlocal lo, hi
        lo = np.where(ok, np.minimum(lo, z), lo); hi = np.where(ok, np.maximum(hi, z), hi)
    eps = 1e-6
    for k in range(3):
        v = T[:, k]
        take(v[:, 2], (v[:, 0] >= x0 - eps) & (v[:, 0] <= x1 + eps) & (v[:, 1] >= y0 - eps) & (v[:, 1] <= y1 + eps))
        a = T[:, k]; b = T[:, (k + 1) % 3]; d = b - a
        for ax, oth, vals, olo, ohi in ((0, 1, (x0, x1), y0, y1), (1, 0, (y0, y1), x0, x1)):
            den = np.where(np.abs(d[:, ax]) < 1e-9, np.nan, d[:, ax])
            for v_ in vals:
                t = (v_ - a[:, ax]) / den
                q = a[:, oth] + t * d[:, oth]
                ok = np.isfinite(t) & (t >= -eps) & (t <= 1 + eps) & (q >= olo - eps) & (q <= ohi + eps)
                take(np.where(ok, a[:, 2] + t * d[:, 2], 0.0), ok)
    e1 = T[:, 1] - T[:, 0]; e2 = T[:, 2] - T[:, 0]
    den = e1[:, 0] * e2[:, 1] - e2[:, 0] * e1[:, 1]
    okd = np.abs(den) > 1e-9; den = np.where(okd, den, 1.0)
    for (px, py) in ((x0, y0), (x0, y1), (x1, y0), (x1, y1)):
        rx = px - T[:, 0, 0]; ry = py - T[:, 0, 1]
        u = (rx * e2[:, 1] - e2[:, 0] * ry) / den; v = (e1[:, 0] * ry - rx * e1[:, 1]) / den
        ok = okd & (u >= -eps) & (v >= -eps) & (u + v <= 1 + eps)
        take(T[:, 0, 2] + u * e1[:, 2] + v * e2[:, 2], ok)
    return lo, hi


# check 6, corners over a drop (overhaul 5 Q1): footprint corners sampled at HANG_AT of the way out, failing over HANG_LIM u (a stacked
# crate on the open crate under it: HANG_LIM_STACK). Left out: foliage and trees (soft edges, a trunk), water / bridge props, and the
# models in HANG_SKIP (hanging or draped by design)
HANG_AT, HANG_LIM, HANG_LIM_STACK = 0.97, 12.0, 16.0
HANG_SKIP = ('vine', 'parachute', 'camo_net', 'wire_', 'flag_pole')
# round 6B (F3, the 5B R8 markers; MV_CP_R8_EXC=0: as gen 8): props mv_dress_mil places off the ground on purpose, by their world_sites
# exception tag: 'hang' (the B pole's lantern, hung 34 u under the pole's arm) and 'offset' (the C snag rooted inside a banyan trunk, the
# E c123 wing with its root in the engine, origin 300 u up) are neither floating nor a corner over a drop nor buried. A pole (POLE_SET:
# the B telephone_pole001, set 3 u into a sandbag_w_h4 core) stands on its post: its bounds corners are the cross-arm 435 u up, not a
# foot, and its origin inside the bag wall it is set in is by design (tag 'pole' if the build gives one, or the model in a sandbag host)
R8_EXC = os.environ.get('MV_CP_R8_EXC', '1') != '0'
R8_TAGS = ('hang', 'offset') if R8_EXC else ()
# (review) mv_places.World.prop also tags 'offset' on its own, for ANY prop placed with dz > 6: that one is not an R8 marker, so its
# support is still tested. 'offset' is honoured only on the R8 markers' models (the C snag, the E wing)
R8_OFFSET_MODELS = ('dead_tree', 'c123_wing')
def r8_tag(t, nm):
    """the prop's world_sites tag when it is an R8 exception ('hang', or 'offset' on an R8 marker model), else None"""
    if t == 'hang' and 'hang' in R8_TAGS: return t
    if t == 'offset' and 'offset' in R8_TAGS and any(k in nm for k in R8_OFFSET_MODELS): return t
    return None
POLE_SET = ('telephone_pole',) if R8_EXC else ()
# vehicles: the bounds corners are the hull's overhang (glacis, tail, bumpers) over the track / wheel contact, not a foot: 20 u
HANG_VEHICLE, HANG_LIM_VEH = ('m113', 'apc', 'truck', 'jeep', 't54', 'bm21', 'zpu', 'gaz', 'btr', 'm35', 'm151', 'm48'), 20.0


_TRI_BOX = {}


def _exact_support(sc, x, y, zmax, own):
    """check 6 corners (overhaul 5 Q1): the highest scene triangle (terrain, world mesh, prop hull; not clips or water) right under the
    point (x, y) at or below zmax, not of prop `own`; None if there is none"""
    if 'b' not in _TRI_BOX:
        T = sc['tris']; _TRI_BOX['b'] = (T[:, :, 0].min(1), T[:, :, 0].max(1), T[:, :, 1].min(1), T[:, :, 1].max(1))
    x0, x1, y0, y1 = _TRI_BOX['b']
    k = np.nonzero((x0 <= x) & (x <= x1) & (y0 <= y) & (y <= y1) & (sc['srcs'] != own) & (sc['kinds'] != K_CLIP) & (sc['kinds'] != K_WATER))[0]
    if not len(k): return None
    T = sc['tris'][k]; a, b, c = T[:, 0], T[:, 1], T[:, 2]
    det = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
    ok = np.abs(det) > 1e-9; det = np.where(ok, det, 1.0)
    l1 = ((b[:, 1] - c[:, 1]) * (x - c[:, 0]) + (c[:, 0] - b[:, 0]) * (y - c[:, 1])) / det
    l2 = ((c[:, 1] - a[:, 1]) * (x - c[:, 0]) + (a[:, 0] - c[:, 0]) * (y - c[:, 1])) / det
    l3 = 1.0 - l1 - l2
    ins = ok & (l1 >= -1e-6) & (l2 >= -1e-6) & (l3 >= -1e-6)
    z = l1 * a[:, 2] + l2 * b[:, 2] + l3 * c[:, 2]
    z = z[ins & (z <= zmax)]
    return float(z.max()) if len(z) else None


def cell_of(x, y):
    """grid cell index, -1 outside the grid (12 Nov review: a point past the y edge wrapped into the next column, so trees beyond
    the map edge were measured against ground 1/2 a map away and read as floating 170 u)"""
    i = int((x - X0) // CELL); j = int((y - Y0) // CELL)
    return i * NY + j if 0 <= i < NX and 0 <= j < NY else -1


def cell_xy(c):
    return X0 + (c // NY + 0.5) * CELL, Y0 + (c % NY + 0.5) * CELL


class Grid:
    """surfaces, blockers and the walk graph"""
    def __init__(self, sc, verbose=False, padw=None):
        t0 = time.time()
        PADW_ = PADW if padw is None else padw; self.padw = PADW_
        T = sc['tris']; kinds = sc['kinds']; srcs = sc['srcs']
        nrm = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); nl = np.linalg.norm(nrm, axis=1); nzu = nrm[:, 2] / np.maximum(nl, 1e-12)
        self.sc = sc
        solidk = (kinds != K_WATER)
        up = (nzu > 0.05) & solidk & (nl > 1e-9)
        ti, cl, zc, _, _ = raster(T[up], 0.0)
        idx = np.nonzero(up)[0][ti]
        self.s_cell, self.s_z, self.s_kind, self.s_src, self.s_nz = cl, zc, kinds[idx], srcs[idx], nzu[idx]
        blk = (nzu <= 0.05) & solidk & (kinds != K_TERRAIN) & (nl > 1e-9)
        ti, cl, zc, zl, zh = raster(T[blk], PADW_)
        idx = np.nonzero(blk)[0][ti]
        b_cell, b_lo, b_hi, b_src, b_kind = [cl], [zl], [zh], [srcs[idx]], [kinds[idx]]
        for (x, y, z0, z1, r, pi) in sc['trunks']:
            rr = r + PADW_; i0 = int((x - rr - X0) // CELL); i1 = int((x + rr - X0) // CELL); j0 = int((y - rr - Y0) // CELL); j1 = int((y + rr - Y0) // CELL)
            ii, jj = np.meshgrid(np.arange(i0, i1 + 1), np.arange(j0, j1 + 1), indexing='ij')
            ok = (np.hypot(X0 + (ii + 0.5) * CELL - x, Y0 + (jj + 0.5) * CELL - y) <= rr) & (ii >= 0) & (ii < NX) & (jj >= 0) & (jj < NY)
            c = (ii[ok] * NY + jj[ok]).astype(np.int64)
            if not len(c): c = np.array([cell_of(x, y)], np.int64)
            b_cell.append(c); b_lo.append(np.full(len(c), z0)); b_hi.append(np.full(len(c), z1)); b_src.append(np.full(len(c), pi)); b_kind.append(np.full(len(c), K_TRUNK, np.int8))
        self.b_cell = np.concatenate(b_cell); self.b_lo = np.concatenate(b_lo); self.b_hi = np.concatenate(b_hi); self.b_src = np.concatenate(b_src); self.b_kind = np.concatenate(b_kind)
        # water level per cell
        wt = kinds == K_WATER
        ti, cl, zc, _, _ = raster(T[wt], 0.0)
        self.water = np.full(NC, -1e9); np.maximum.at(self.water, cl, zc)
        self.w_cell, self.w_z, self.w_src = cl, zc, srcs[np.nonzero(wt)[0][ti]]
        self.w_tri = np.nonzero(wt)[0][ti]                              # (overhaul 5 integration: check 7's z-fight test)
        self.w_up = nzu[np.nonzero(wt)[0][ti]] > 0.9                    # the tops of the water volumes (the rest is nodraw)
        self.w_dn = nzu[np.nonzero(wt)[0][ti]] < -0.9                   # their bottoms
        # terrain top per cell (the mesh, not layout.height)
        self.terr = np.full(NC, -1e9); tm = self.s_kind == K_TERRAIN
        np.maximum.at(self.terr, self.s_cell[tm], self.s_z[tm])
        # ---- nodes: cluster the surfaces of each cell by height (12 u), highest first
        o = np.lexsort((-self.s_z, self.s_cell)); c = self.s_cell[o]; z = self.s_z[o]; kd = self.s_kind[o]; sr = self.s_src[o]; nzz = self.s_nz[o]
        keep = np.ones(len(o), bool); layer = np.zeros(len(o), np.int64)
        last_c = -1; last_z = 0.0; lay = 0
        cl_ = c.tolist(); zl_ = z.tolist()
        for i in range(len(cl_)):
            if cl_[i] != last_c: last_c = cl_[i]; last_z = zl_[i]; lay = 0
            elif last_z - zl_[i] > 12.0: last_z = zl_[i]; lay += 1
            else: keep[i] = False
            layer[i] = lay
        self.K = K = int(min(layer[keep].max() + 1, 8))
        k_ = keep & (layer < K)
        self.Z = np.full((K, NC), -np.inf); self.Z[layer[k_], c[k_]] = z[k_]
        self.kind = np.full((K, NC), -1, np.int8); self.kind[layer[k_], c[k_]] = kd[k_]
        self.src = np.full((K, NC), 0, np.int64); self.src[layer[k_], c[k_]] = sr[k_]
        self.nz = np.zeros((K, NC)); self.nz[layer[k_], c[k_]] = nzz[k_]
        self.exists = np.isfinite(self.Z)
        # ---- blocked nodes
        bl = np.zeros((K, NC), bool); self.blk_src = np.full((K, NC), -10 ** 9, np.int64)
        for k in range(K):
            zk = self.Z[k, self.b_cell]
            hit = (self.b_lo < zk + BODY1) & (self.b_hi > zk + BODY0)
            bl[k, self.b_cell[hit]] = True; self.blk_src[k, self.b_cell[hit]] = self.b_src[hit]
            for j in range(k):
                d = self.Z[j] - self.Z[k]
                cz = self.exists[k] & (d > BODY0) & (d < BODY1)
                bl[k] |= cz; self.blk_src[k][cz & (self.blk_src[k] == -10 ** 9)] = self.src[j][cz & (self.blk_src[k] == -10 ** 9)]
        self.blocked = bl
        # the water surface over each node that is IN water: of the water faces above it in its cell, the nearest is a volume's top
        # (not a bottom: the shelf behind the waterfall is under the lip's thin water, not in it)
        self.wsurf = np.full((K, NC), -np.inf)
        wct, wzt = self.w_cell[self.w_up], self.w_z[self.w_up]; wcb, wzb = self.w_cell[self.w_dn], self.w_z[self.w_dn]
        for k in range(K):
            tt = np.full(NC, np.inf); tb = np.full(NC, np.inf)
            zn = self.Z[k, wct]; ok_ = np.isfinite(zn) & (wzt >= zn - 1.0); np.minimum.at(tt, wct[ok_], wzt[ok_])
            zn = self.Z[k, wcb]; ok_ = np.isfinite(zn) & (wzb >= zn - 1.0); np.minimum.at(tb, wcb[ok_], wzb[ok_])
            self.wsurf[k] = np.where(np.isfinite(tt) & (tt < tb), tt, -np.inf)
        self.walk = self.graph(STEP); self.jump = None
        blj = np.zeros((K, NC), bool)                    # for the jump graph: only what a 54-u jump cannot clear blocks
        for k in range(K):
            zk = self.Z[k, self.b_cell]
            hit = (self.b_lo < zk + BODY1) & (self.b_hi > zk + JUMP + 0.5)
            blj[k, self.b_cell[hit]] = True
            for j in range(k):
                d = self.Z[j] - self.Z[k]
                blj[k] |= self.exists[k] & (d > JUMP + 0.5) & (d < BODY1)
        self.blocked_jump = blj
        if verbose: print('  grid: %d surface samples, %d blocker samples, %d layers, %d nodes, %.1fs' % (len(self.s_z), len(self.b_cell), K, int(self.exists.sum()), time.time() - t0))

    def target(self, k1, di, dj, up):
        """for every node of layer k1: (valid, target layer) of the move to the neighbour cell (di, dj)"""
        K = self.K
        Zs = self.Z[k1].reshape(NX, NY)
        tgt = np.full((NX, NY), -1, np.int64); zt = np.full((NX, NY), -np.inf)
        sl_s = (slice(max(0, -di), NX - max(0, di)), slice(max(0, -dj), NY - max(0, dj)))
        sl_t = (slice(max(0, di), NX - max(0, -di)), slice(max(0, dj), NY - max(0, -dj)))
        zs = Zs[sl_s]
        # playtest 1 (a deep river): a player in water deeper than SWIM swims up to the surface and climbs out onto anything within the
        # step of the water line (CS2's water jump), so from such a node the reach is the surface + up, not the bed + up
        wd = (self.wsurf[k1].reshape(NX, NY)[sl_s] - zs)
        upz = np.where(np.isfinite(zs) & (wd > SWIM), wd + up, up)
        t = np.full(zs.shape, -1, np.int64); ztt = np.full(zs.shape, -np.inf)
        for k2 in range(K):
            z2 = self.Z[k2].reshape(NX, NY)[sl_t]
            m = (t < 0) & (z2 <= zs + upz) & np.isfinite(z2)
            t[m] = k2; ztt[m] = z2[m]
        bl = np.zeros(zs.shape, bool)
        for k2 in range(K): bl |= (t == k2) & self.blocked[k2].reshape(NX, NY)[sl_t]
        for k2 in range(K):                              # a surface in the way at body height (a step too high to take) stops the move: no falling through it
            z2 = self.Z[k2].reshape(NX, NY)[sl_t]
            bl |= (z2 > zs + upz) & (z2 < zs + np.maximum(BODY1, upz + 1.0))
        ok = (t >= 0) & ~bl & np.isfinite(zs) & ~self.blocked[k1].reshape(NX, NY)[sl_s] & (zs - ztt < 2500.0)
        valid = np.zeros((NX, NY), bool); valid[sl_s] = ok; tgt[sl_s] = t
        return valid, tgt

    def graph(self, up):
        from scipy import sparse
        rows = []; cols = []
        base = np.arange(NC).reshape(NX, NY)
        for k1 in range(self.K):
            if not self.exists[k1].any(): continue
            card = {}
            for (di, dj) in ((1, 0), (-1, 0), (0, 1), (0, -1)): card[(di, dj)] = self.target(k1, di, dj, up)
            for (di, dj) in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                v, t = card[(di, dj)] if (di, dj) in card else self.target(k1, di, dj, up)
                if di and dj: v = v & card[(di, 0)][0] & card[(0, dj)][0]
                ii, jj = np.nonzero(v)
                rows.append(k1 * NC + base[ii, jj]); cols.append(t[ii, jj] * NC + base[ii + di, jj + dj])
        # stepping off a ledge past the 12-u strip beside its own wall (a crate top, a tank deck, a roof): two cells out and down, when
        # nothing in the cell between reaches body height
        bmax = np.full(NC, -np.inf); np.maximum.at(bmax, self.b_cell, self.b_hi)
        top = self.Z[0].reshape(NX, NY); bm = bmax.reshape(NX, NY)
        for k1 in range(self.K):
            if not self.exists[k1].any(): continue
            Zs = self.Z[k1].reshape(NX, NY)
            for (di, dj) in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                for nn in (2, 3):
                    v2, t2 = self.target(k1, nn * di, nn * dj, 0.0)
                    lo_i, hi_i = max(0, -nn * di), NX - max(0, nn * di); lo_j, hi_j = max(0, -nn * dj), NY - max(0, nn * dj)
                    zs = Zs[lo_i:hi_i, lo_j:hi_j]
                    clear = np.ones(zs.shape, bool)
                    for q in range(1, nn):
                        sl_m = (slice(lo_i + q * di, hi_i + q * di), slice(lo_j + q * dj, hi_j + q * dj))
                        clear &= (top[sl_m] <= zs + STEP) & (bm[sl_m] <= zs + BODY0)
                    ok = np.zeros((NX, NY), bool); ok[lo_i:hi_i, lo_j:hi_j] = clear
                    zt = np.full((NX, NY), np.inf)
                    for k2 in range(self.K):
                        m = v2 & (t2 == k2)
                        ii, jj = np.nonzero(m)
                        zt[ii, jj] = self.Z[k2].reshape(NX, NY)[ii + nn * di, jj + nn * dj]
                    v = v2 & ok & (Zs - zt > STEP)
                    ii, jj = np.nonzero(v)
                    rows.append(k1 * NC + base[ii, jj]); cols.append(t2[ii, jj] * NC + base[ii + nn * di, jj + nn * dj])
        # ladders: every node beside a ladder volume is joined to every other one
        for (x0, y0, z0, x1, y1, z1) in self.sc['ladders']:
            ids = []
            for i in range(int((x0 - 28 - X0) // CELL), int((x1 + 28 - X0) // CELL) + 1):
                for j in range(int((y0 - 28 - Y0) // CELL), int((y1 + 28 - Y0) // CELL) + 1):
                    for k in range(self.K):
                        zz = self.Z[k, i * NY + j]
                        if np.isfinite(zz) and z0 - 24 <= zz <= z1 + 24 and not self.blocked[k, i * NY + j]: ids.append(k * NC + i * NY + j)
            for a in ids:
                for b in ids:
                    if a != b: rows.append(np.array([a])); cols.append(np.array([b]))
        r = np.concatenate(rows); c = np.concatenate(cols)
        n = self.K * NC
        return sparse.csr_matrix((np.ones(len(r), np.int8), (r, c)), shape=(n, n))

    def nodes_near(self, x, y, z, rxy=40.0, rz=40.0):
        out = []
        n = int(math.ceil(rxy / CELL))
        ci = int((x - X0) // CELL); cj = int((y - Y0) // CELL)
        for i in range(ci - n, ci + n + 1):
            for j in range(cj - n, cj + n + 1):
                if not (0 <= i < NX and 0 <= j < NY): continue
                if math.hypot(X0 + (i + 0.5) * CELL - x, Y0 + (j + 0.5) * CELL - y) > rxy: continue
                for k in range(self.K):
                    zz = self.Z[k, i * NY + j]
                    if np.isfinite(zz) and abs(zz - z) <= rz and not self.blocked[k, i * NY + j]: out.append(k * NC + i * NY + j)
        return out

    def top(self, x, y):
        """highest surface at a point"""
        c = cell_of(x, y)
        return float(self.Z[0, c]) if 0 <= c < NC else -np.inf

    def ground(self, x, y, zref):
        """highest surface at or below zref + 12 at a point (the support under something)"""
        c = cell_of(x, y)
        if not 0 <= c < NC: return -np.inf
        zs = self.Z[:, c]; zs = zs[np.isfinite(zs) & (zs <= zref + 12.0)]
        return float(zs.max()) if len(zs) else -np.inf


# ================================================================ precise local flood (overhaul 3 fix pass)
# Check 1's graph widens blockers by PADW 12 on a 16-u grid, so a 24-32 u gap a 32-u player cannot pass can read as open; widened by 16
# it errs the other way. Where the two disagree (and round every pocket either finds) this decides: a 4-u grid flood of a real
# 32 x 32 player box (from STEP + 0.5 over the floor to 54 u crouched, triangle by triangle against every solid triangle and trunk), floors from
# the standable faces (45.6 degrees), step 18 or jump 54, crouched (54 u: the sap galleries are crouch height), out to the edge of a
# window round the spot.
PRECISE_R, PRECISE_STEP, PRECISE_MAX = 288.0, 4.0, 60000
DUCK = 54.0                    # CS2's crouched hull height


class _Precise:
    def __init__(self, sc, x, y, z, R=PRECISE_R):
        T = sc['tris']; K_ = sc['kinds']
        self.x, self.y, self.z, self.R = x, y, z, R
        lo = T.min(1); hi = T.max(1)
        m = (K_ != K_WATER) & (hi[:, 0] >= x - R - 40) & (lo[:, 0] <= x + R + 40) & (hi[:, 1] >= y - R - 40) & (lo[:, 1] <= y + R + 40) & \
            (hi[:, 2] >= z - 600) & (lo[:, 2] <= z + 400)
        self.T = T[m]; self.lo = lo[m]; self.hi = hi[m]
        n = np.cross(self.T[:, 1] - self.T[:, 0], self.T[:, 2] - self.T[:, 0]); nl = np.linalg.norm(n, axis=1)
        self.flo = (n[:, 2] / np.maximum(nl, 1e-12)) >= math.cos(math.radians(STANDABLE))
        self.B = 32.0; self.bx0, self.by0 = x - R - 40, y - R - 40
        nb = int((2 * R + 80) / self.B) + 1; self.nb = nb
        self.bk = {}
        i0 = np.clip(((self.lo[:, 0] - self.bx0) // self.B).astype(int), 0, nb - 1); i1 = np.clip(((self.hi[:, 0] - self.bx0) // self.B).astype(int), 0, nb - 1)
        j0 = np.clip(((self.lo[:, 1] - self.by0) // self.B).astype(int), 0, nb - 1); j1 = np.clip(((self.hi[:, 1] - self.by0) // self.B).astype(int), 0, nb - 1)
        for t in range(len(self.T)):
            for i in range(i0[t], i1[t] + 1):
                for j in range(j0[t], j1[t] + 1): self.bk.setdefault((i, j), []).append(t)
        self.trunks = [t_ for t_ in sc['trunks'] if abs(t_[0] - x) < R + 80 and abs(t_[1] - y) < R + 80]
        self._fl = {}; self._free = {}

    def _tris(self, x0, y0, x1, y1):
        out = set()
        for i in range(int((x0 - self.bx0) // self.B), int((x1 - self.bx0) // self.B) + 1):
            for j in range(int((y0 - self.by0) // self.B), int((y1 - self.by0) // self.B) + 1): out.update(self.bk.get((i, j), ()))
        return np.fromiter(out, np.int64) if out else np.zeros(0, np.int64)

    def floors(self, px, py):
        k = (round(px, 1), round(py, 1))
        if k in self._fl: return self._fl[k]
        ids = self._tris(px, py, px, py); ids = ids[self.flo[ids]] if len(ids) else ids
        zs = []
        if len(ids):
            Tt = self.T[ids]; e1 = Tt[:, 1] - Tt[:, 0]; e2 = Tt[:, 2] - Tt[:, 0]
            den = e1[:, 0] * e2[:, 1] - e2[:, 0] * e1[:, 1]; ok = np.abs(den) > 1e-9; den = np.where(ok, den, 1.0)
            rx = px - Tt[:, 0, 0]; ry = py - Tt[:, 0, 1]
            u = (rx * e2[:, 1] - e2[:, 0] * ry) / den; v = (e1[:, 0] * ry - rx * e1[:, 1]) / den
            ok &= (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
            zs = sorted((Tt[ok, 0, 2] + u[ok] * e1[ok, 2] + v[ok] * e2[ok, 2]).tolist(), reverse=True)
        out = []
        for z_ in zs:
            if not out or out[-1] - z_ > 12.0: out.append(z_)
        self._fl[k] = out
        return out

    def free(self, px, py, zf, ztop=None):
        k = (round(px, 1), round(py, 1), round(zf, 1), None if ztop is None else round(ztop, 1))
        if k in self._free: return self._free[k]
        r = 16.0; z0 = zf + STEP + 0.5; z1 = (zf if ztop is None else ztop) + DUCK     # (crouched: a player crouch-walks out of a low gap)
        ok = True
        for (tx, ty, tz0, tz1, tr, _) in self.trunks:
            if tz1 > z0 and tz0 < z1 and max(abs(tx - px) - r, 0) ** 2 + max(abs(ty - py) - r, 0) ** 2 < tr * tr: ok = False; break
        if ok:
            ids = self._tris(px - r, py - r, px + r, py + r)
            if len(ids):
                lo_, hi_ = self.lo[ids], self.hi[ids]
                m = (hi_[:, 0] >= px - r) & (lo_[:, 0] <= px + r) & (hi_[:, 1] >= py - r) & (lo_[:, 1] <= py + r) & (hi_[:, 2] >= z0) & (lo_[:, 2] <= z1)
                if m.any() and tri_box(self.T[ids[m]], (px - r, py - r, z0), (px + r, py + r, z1)).any(): ok = False
        self._free[k] = ok
        return ok

    def starts(self, cells=None):
        """the 4-u grid spots a player box stands on: round the spot, or (a pocket) anywhere in its 16-u cells"""
        st = PRECISE_STEP; x, y, z = self.x, self.y, self.z
        pts = [(x + a, y + b) for (a, b) in sorted(((a, b) for a in np.arange(-12, 13, 4.0) for b in np.arange(-12, 13, 4.0)), key=lambda q: q[0] ** 2 + q[1] ** 2)]
        if cells: pts += [(cx + a, cy + b) for (cx, cy) in cells for a in (0.0, 4.0, 8.0, 12.0, 16.0) for b in (0.0, 4.0, 8.0, 12.0, 16.0)]
        out = []
        for (px, py) in pts:
            i, j = int(round((px - x) / st)), int(round((py - y) / st)); px, py = x + i * st, y + j * st
            fl = [f for f in self.floors(px, py) if f <= z + 24.0]
            if fl and self.free(px, py, fl[0]): out.append((i, j, fl[0]))
        return out

    def flood(self, up, cells=None, reach=None):
        """-> (escaped, nodes visited): from the spot, does a player box get out to the window edge (or, with reach, onto the main walkable
        world of the 16-u graph, outside the pocket's own cells) with this step-up; nodes -1: no player box fits anywhere in the pocket"""
        st = PRECISE_STEP; x, y, z = self.x, self.y, self.z
        st0 = self.starts(cells)
        if not st0: return False, -1
        own = {(int(cx // 16), int(cy // 16)) for (cx, cy) in (cells or [])}
        seen = {(a, b, round(c)) for (a, b, c) in st0}; q = list(st0); edge = (self.R - 24.0) / st
        while q:
            i, j, zf = q.pop()
            if max(abs(i), abs(j)) >= edge: return True, len(seen)
            if reach is not None and (i * i + j * j) * st * st > 48.0 ** 2:
                px_, py_ = x + i * st, y + j * st
                if (int(px_ // 16), int(py_ // 16)) not in own and reach(px_, py_, zf): return True, len(seen)
            if len(seen) > PRECISE_MAX: return True, len(seen)          # (a flood this big is open ground)
            for (di, dj) in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                px, py = x + (i + di) * st, y + (j + dj) * st
                fl = [f for f in self.floors(px, py) if f <= zf + up + 0.5 and f > zf - 2000.0]
                if not fl: continue
                f2 = fl[0]
                # a surface between the two heights at the target blocks (no walking through a table top)
                if any(zf + up + 0.5 < g < max(zf, f2) + BODY1 for g in self.floors(px, py) if g > f2): continue
                if f2 > zf + 0.5:
                    if not self.free(x + i * st, y + j * st, zf, f2): continue      # head room for the step / jump up at the source
                    if not self.free(px, py, f2): continue
                else:
                    if not self.free(px, py, zf): continue                          # walk over at the source height, then drop
                    if not self.free(px, py, f2): continue
                kk = (i + di, j + dj, round(f2))
                if kk in seen: continue
                seen.add(kk); q.append((i + di, j + dj, f2))
            # walking off an edge: the box keeps going at the source height over cells it cannot stand in, and lands up to 24 u ahead
            # (off a crate stack into a gap only wide enough once the box is clear of the stack)
            for (di, dj) in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                for k in range(1, 7):
                    px, py = x + (i + k * di) * st, y + (j + k * dj) * st
                    if not self.free(px, py, zf): break                                 # the way over at the source height is shut
                    fl = [f for f in self.floors(px, py) if zf - 2000.0 < f < zf - 0.5]
                    if not fl or not self.free(px, py, fl[0], zf): continue
                    kk = (i + k * di, j + k * dj, round(fl[0]))
                    if kk not in seen: seen.add(kk); q.append((i + k * di, j + k * dj, fl[0]))
                    break
            # a jump onto something taller than a step: up first at the source, then across over its top, landing up to 24 u ahead
            # (one 4-u move cannot do it: the box meets the side of the crate before its centre is over the top)
            if up > STEP:
                for (di, dj) in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    for k in range(2, 7):
                        px, py = x + (i + k * di) * st, y + (j + k * dj) * st
                        fl = [f for f in self.floors(px, py) if zf + STEP < f <= zf + up + 0.5]
                        if not fl: continue
                        f2 = fl[0]
                        if any(zf + up + 0.5 < g < f2 + BODY1 for g in self.floors(px, py) if g > f2): continue
                        if not self.free(x + i * st, y + j * st, zf, f2): continue
                        if not all(self.free(x + (i + m * di) * st, y + (j + m * dj) * st, f2 - STEP) for m in range(1, k)): continue
                        if not self.free(px, py, f2): continue
                        kk = (i + k * di, j + k * dj, round(f2))
                        if kk not in seen: seen.add(kk); q.append((i + k * di, j + k * dj, f2))
                        break
        return False, len(seen)


def precise(sc, x, y, z, cells=None, reach=None):
    """-> dict(walk=escapes walking, jump=escapes with jumps, nodes, room=a player box fits). cells: the pocket's 16-u cells (any of them
    may start the flood); reach(x, y, z): the spot is on the main walkable world of the 16-u graph (an escape too)"""
    P_ = _Precise(sc, x, y, z)
    w, n1 = P_.flood(STEP, cells, reach)
    if n1 < 0: return dict(walk=False, jump=False, nodes=0, room=False)
    if w: return dict(walk=True, jump=True, nodes=n1, room=True)
    j, n2 = P_.flood(JUMP, cells, reach)
    return dict(walk=False, jump=j, nodes=n1 + n2, room=True)


def interior_spots(sc):
    """(overhaul 3 fix pass) the standing spot at the end of each DOORS model's door walk, in the world: check 1 and check 9 targets"""
    out = []
    for p in sc['props']:
        nm = short(p['model'])
        if nm not in DOORS or abs(p['o'][0]) > L.MAP_X or abs(p['o'][1]) > L.MAP_Y: continue
        dx_, dy_, dw, dfz, sg, deep = DOORS[nm]
        R = rot_matrix(tuple(p.get('a', (0.0, p['yaw'], 0.0))))
        lx = dx_ - sg * deep
        w = R @ np.array([lx * p['s'][0], dy_, dfz]) + np.array(p['o'])
        out.append(('interior %s (%d, %d)' % (nm, round(p['o'][0]), round(p['o'][1])), float(w[0]), float(w[1]), float(w[2])))
    return out


def _pocket_scan(G, R, inplay):
    """stuck pockets of a walk graph: cells reachable from the walkable world R with no way back; -> (pockets over 200 u2, those with no
    jump out either)"""
    fwd = reach(G.walk, np.nonzero(R)[0]); back = reach(G.walk, np.nonzero(R)[0], reverse=True)
    stuck = fwd & ~back
    walk_blocked = G.blocked; G.blocked = G.blocked_jump
    G.jump = G.graph(JUMP); G.blocked = walk_blocked
    backj = reach(G.jump, np.nonzero(R)[0], reverse=True)
    from scipy import ndimage
    pockets = []
    st2 = stuck.reshape(G.K, NX, NY).any(0)
    labp, npk = ndimage.label(st2, structure=np.ones((3, 3)))
    hardstuck = (stuck & ~backj).reshape(G.K, NX, NY).any(0)
    if npk:
        sizes = ndimage.sum(st2, labp, np.arange(1, npk + 1)); com = ndimage.center_of_mass(st2, labp, np.arange(1, npk + 1))
        hs = ndimage.sum(hardstuck, labp, np.arange(1, npk + 1))
        for k in range(npk):
            x = X0 + (com[k][0] + 0.5) * CELL; y = Y0 + (com[k][1] + 0.5) * CELL
            if not inplay(x, y): continue
            c = cell_of(x, y)
            ci_, cj_ = np.nonzero(labp == k + 1)                 # the pocket's own 16-u cells (x0, y0): mv_places.POCKET_FILL is derived from these
            pockets.append(dict(x=round(x), y=round(y), z=round(float(G.Z[0, c])) if np.isfinite(G.Z[0, c]) else None, area=int(sizes[k] * CELL * CELL), no_jump_out=int(hs[k] * CELL * CELL),
                                cells=[[int(X0 + i_ * CELL), int(Y0 + j_ * CELL)] for i_, j_ in zip(ci_, cj_)]))
    pockets.sort(key=lambda p: -p['area'])
    big = [p for p in pockets if p['area'] > 200]
    return big, [p for p in big if p['no_jump_out'] > 200]


def reach(g, start, reverse=False):
    from scipy.sparse import csgraph
    n = g.shape[0]
    gg = g.T.tocsr() if reverse else g
    seen = np.zeros(n, bool)
    from scipy import sparse
    # one virtual source joined to every start node
    aug = sparse.vstack([sparse.hstack([gg, sparse.csr_matrix((n, 1), dtype=np.int8)]),
                         sparse.csr_matrix((np.ones(len(start), np.int8), (np.zeros(len(start), np.int64), np.array(start))), shape=(1, n + 1))]).tocsr()
    order = csgraph.breadth_first_order(aug, n, directed=True, return_predecessors=False)
    seen[order[order < n]] = True
    return seen


# ================================================================ nav estimate (check 9)
# Calibration: two compiles of 12 Nov 2026. Stage 2 (vmap kept as out/review/p3/mg_monsoon_s2.vmap): 378,891 flooded cells,
# "Nav mesh (v36/1) loaded with 33661 nav areas" (0.089 areas per cell). Pass 3 (the NONAV plan of mv_entities.nonav_boxes):
# 115,469 cells, 15,033 areas (0.130 per cell): what bots keep (bases, village, props, roads) is cut into smaller areas than the
# open valley that was taken out, so the pass 3 point is used. Linear in the flooded cells, good to about 1.5x for a very
# different markup; the cell count is the solid number. Pass 4 (flag discs 600, road margins 64, base discs to the wire): 90,815
# cells, estimated ~11,823 on the pass 3 point, compiled 12,597 areas (0.139 per cell: the open rims taken out were cut into larger
# areas than the average kept cell). Playtest 1 build (13 Nov 2026, BUILD_LOG_1 "Stage 5": tunnels as a surface-nets field, water
# volumes with fords and a 120-u channel): 91,163 cells, estimated ~12,645 on the pass 4 point, compiled 13,739 areas (0.151 per
# cell: the organic tunnel floors and the bank / ford slopes cut into small areas). That point is used now.
NAV_CAL = dict(areas=13739, cells=91163)
NAV_TARGET = 15000             # areas: warn above this (the first compile's approach-area pass took 26 min at 33,661)
NAV_DETOUR = 1.35              # warn when a bot's nav route to a flag is this much longer than the walking route (1b)


def nonav_nodes(G, boxes):
    """bool (K, NC): nodes whose feet are inside a NONAV box (nav generation makes no area there and cannot cross it)"""
    out = np.zeros((G.K, NX, NY), bool); Z = G.Z.reshape(G.K, NX, NY)
    for (x0, y0, z0, x1, y1, z1) in boxes:
        i0 = max(0, int(math.floor((x0 - X0) / CELL - 0.5)) + 1); i1 = min(NX, int(math.ceil((x1 - X0) / CELL - 0.5)))
        j0 = max(0, int(math.floor((y0 - Y0) / CELL - 0.5)) + 1); j1 = min(NY, int(math.ceil((y1 - Y0) / CELL - 0.5)))
        if i1 <= i0 or j1 <= j0: continue
        zz = Z[:, i0:i1, j0:j1]
        out[:, i0:i1, j0:j1] |= (zz >= z0) & (zz <= z1)
    return out.reshape(G.K, NC)


def nav_estimate(G, sc, ents, boxes=None, seeds=None):
    """flood the walk graph from the WALKABLESEED boxes and the base spawns with the nodes inside NONAV boxes taken out: the nodes
    the nav mesh would cover (island removal drops the rest). -> dict(cells, area_m2, areas, nav (bool per node), Wn (nav graph))"""
    from scipy import sparse
    if boxes is None: boxes = [b for p, n, b in sc['navboxes'] if p == 'NONAV']
    if seeds is None: seeds = [b for p, n, b in sc['navboxes'] if p == 'WALKABLESEED' and b[2] > L.LOBBY_Z + 1500]
    walkable = (G.exists & ~G.blocked).ravel()
    ok = walkable & ~nonav_nodes(G, boxes).ravel()
    start = []
    for b in seeds: start += G.nodes_near((b[0] + b[3]) / 2, (b[1] + b[4]) / 2, b[2] - 2.0, 40.0, 16.0)
    for e in ents:
        if re.fullmatch(r'mv_spawn_(ct|t)_\d+', e['name']): start += G.nodes_near(e['o'][0], e['o'][1], e['o'][2] - 8.0, 40.0, 40.0)
    start = sorted(set(i for i in start if ok[i]))
    D = sparse.diags(ok.astype(np.int8)); Wn = (D @ G.walk @ D).tocsr(); Wn.eliminate_zeros()
    nav = reach((Wn + Wn.T).tocsr(), start) if start else np.zeros(len(ok), bool)
    Dw = sparse.diags(walkable.astype(np.int8)); Wa = (Dw @ G.walk @ Dw).tocsr()
    allw = reach((Wa + Wa.T).tocsr(), start) if start else np.zeros(len(ok), bool)
    cells = int(nav.sum())
    areas = int(round(cells * NAV_CAL['areas'] / NAV_CAL['cells'])) if NAV_CAL['cells'] else None
    return dict(cells=cells, area_m2=round(cells * (CELL * 0.0254) ** 2), areas=areas, unmarked_cells=int(allw.sum()), boxes=len(boxes), seeds=len(seeds),
                nav=nav, Wn=Wn, start=start)


def nav_slots(G, sc, ok, smin=4.0, st=2.0):
    """pairs of neighbouring walk nodes (one of them on world mesh) with an open slot between them: smin u or more of the 16 u way from
    centre to centre (looked at every st u) without a floor within a step of theirs -> (a, b) node ids"""
    w = G.walk.tocoo(); m = w.row < w.col; a = w.row[m]; b = w.col[m]; kd = G.kind.ravel(); Z = G.Z.ravel(); ca, cb = a % NC, b % NC
    q = ((np.abs(ca // NY - cb // NY) + np.abs(ca % NY - cb % NY)) == 1) & ok[a] & ok[b] & ((kd[a] == K_WORLD) | (kd[b] == K_WORLD)) & (np.abs(Z[a] - Z[b]) <= STEP)
    a, b, ca, cb = a[q], b[q], ca[q], cb[q]
    if not len(a): return a, b
    T = sc['tris']; n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); T = T[(n[:, 2] > 0.05 * np.linalg.norm(n, axis=1)) & (sc['kinds'] != K_WATER)]
    lo = T.min(1); hi = T.max(1); B = 64.0
    ax, ay = X0 + (ca // NY + 0.5) * CELL, Y0 + (ca % NY + 0.5) * CELL; bx, by = X0 + (cb // NY + 0.5) * CELL, Y0 + (cb % NY + 0.5) * CELL
    want = set(zip((ax // B).astype(int).tolist(), (ay // B).astype(int).tolist())) | set(zip((bx // B).astype(int).tolist(), (by // B).astype(int).tolist()))
    i0, i1, j0, j1 = [(v // B).astype(int).tolist() for v in (lo[:, 0], hi[:, 0], lo[:, 1], hi[:, 1])]; bk = defaultdict(list)
    for t in range(len(T)):
        for i in range(i0[t], i1[t] + 1):
            for j in range(j0[t], j1[t] + 1):
                if (i, j) in want: bk[(i, j)].append(t)
    ts = np.arange(st / 2, CELL, st); bad = np.zeros(len(a), bool)
    for e in range(len(a)):
        px = ax[e] + (bx[e] - ax[e]) * ts / CELL; py = ay[e] + (by[e] - ay[e]) * ts / CELL; zl = min(Z[a[e]], Z[b[e]]) - STEP; zh = max(Z[a[e]], Z[b[e]]) + STEP
        t = np.array(sorted({v for k in {(int(u // B), int(v // B)) for u, v in zip(px, py)} for v in bk.get(k, ())}), np.int64)
        if len(t): t = t[(lo[t, 0] <= px.max()) & (hi[t, 0] >= px.min()) & (lo[t, 1] <= py.max()) & (hi[t, 1] >= py.min()) & (hi[t, 2] >= zl) & (lo[t, 2] <= zh)]
        has = np.zeros(len(ts), bool)
        if len(t):
            A = T[t]; e1 = A[:, 1] - A[:, 0]; e2 = A[:, 2] - A[:, 0]; den = e1[:, 0] * e2[:, 1] - e2[:, 0] * e1[:, 1]; den = np.where(np.abs(den) < 1e-9, np.nan, den)
            rx = px[:, None] - A[None, :, 0, 0]; ry = py[:, None] - A[None, :, 0, 1]
            u = (rx * e2[:, 1] - e2[:, 0] * ry) / den; v = (e1[:, 0] * ry - rx * e1[:, 1]) / den; z = A[:, 0, 2] + u * e1[:, 2] + v * e2[:, 2]
            has = ((u >= -1e-4) & (v >= -1e-4) & (u + v <= 1.0001) & (z >= zl) & (z <= zh)).any(1)
        run = best = 0
        for h in has: run = 0 if h else run + 1; best = max(best, run)
        bad[e] = best * st >= smin
    return a[bad], b[bad]


def nav_like(sc, boxes):
    """the nav as CS2's generator makes it (measured on the test compile of 24 Dec 2026, which has the same two paddy traps and the same
    shut gates): no player clips, crouched where it is low, jumps of 54 u, no nav in the NONAV boxes, no link over an open slot.
    -> dict(G, W (links), main (one connected part with the base spawns), trap (entered and never left), slots (a, b))"""
    global BODY1
    from scipy import sparse
    from scipy.sparse import csgraph
    k = sc['kinds'] != K_CLIP; s = dict(sc, tris=sc['tris'][k], kinds=sc['kinds'][k], srcs=sc['srcs'][k])
    b1 = BODY1; BODY1 = DUCK
    try:
        G = Grid(s); bl = G.blocked; G.blocked = G.blocked_jump; J = G.graph(JUMP); G.blocked = bl
    finally: BODY1 = b1
    ok = (G.exists & ~G.blocked_jump & (G.nz >= 0.7)).ravel() & ~nonav_nodes(G, boxes).ravel()
    D = sparse.diags(ok.astype(np.int8)); W = (D @ (G.walk + J) @ D).tocsr(); W.eliminate_zeros()
    st = sorted({i for e in sc['ents'] if re.fullmatch(r'mv_spawn_(ct|t)_\d+', e['name']) for i in G.nodes_near(e['o'][0], e['o'][1], e['o'][2] - 8.0, 40.0, 40.0) if ok[i]})
    seen = reach(W, st); a, b = nav_slots(G, s, seen)                         # (only floors somebody gets to: not the tops inside solid piers)
    if len(a):
        Z = G.Z.ravel(); S_ = defaultdict(list)
        for p, q in zip(a.tolist(), b.tolist()): S_[(p % NC, q % NC)].append(Z[p]); S_[(q % NC, p % NC)].append(Z[p])
        c = W.tocoo(); r, cc = c.row, c.col; keep = np.ones(len(r), bool); at = np.array(sorted({k_[0] for k_ in S_}))
        for i in np.nonzero(np.isin(r % NC, at) | np.isin(cc % NC, at))[0]:   # straight, slantwise or two cells on
            u, v = int(r[i]) % NC, int(cc[i]) % NC; sx = int(np.sign(v // NY - u // NY)); sy = int(np.sign(v % NY - u % NY))
            if any(abs(z - Z[r[i]]) <= STEP for k_ in ((u, v), (u, u + sx * NY), (u, u + sy), (v, v - sx * NY), (v, v - sy)) for z in S_.get(k_, ())): keep[i] = False
        W = sparse.csr_matrix((np.ones(int(keep.sum()), np.int8), (r[keep], cc[keep])), shape=W.shape)
    lab = csgraph.connected_components(W, directed=True, connection='strong')[1]
    main_ = lab == Counter(lab[st].tolist()).most_common(1)[0][0] if st else np.zeros(len(ok), bool)
    f = reach(W, np.nonzero(main_)[0]); bk_ = reach(W, np.nonzero(main_)[0], reverse=True)
    return dict(G=G, W=W, main=main_, trap=f & ~bk_, slots=(a, b))


def node_patches(G, m, least=1):
    """bool per node -> [(cells, [x0, x1, y0, y1, z0, z1] of the cell centres)] of the connected patches, the largest first"""
    from scipy import ndimage
    mm = m.reshape(G.K, NX, NY); lab, n = ndimage.label(mm.any(0), structure=np.ones((3, 3))); out = []
    if not n: return out
    ii, jj = np.nonzero(lab); ll = lab[ii, jj]; z = G.Z.reshape(G.K, NX, NY)[mm[:, ii, jj].argmax(0), ii, jj]; x = X0 + (ii + 0.5) * CELL; y = Y0 + (jj + 0.5) * CELL
    for q in range(1, n + 1):
        k = ll == q
        if k.sum() >= least: out.append((int(k.sum()), [int(round(float(v))) for v in (x[k].min(), x[k].max(), y[k].min(), y[k].max(), z[k].min(), z[k].max())]))
    return sorted(out, key=lambda o: -o[0])


def clip_ways(N, G0):
    """the ways on that nav which only a player clip shuts: patches of its nodes where a player cannot stand (G0: the grid with the clips)
    whose two sides do not hang together within 96 u round them. -> [(cells round it, box)], the largest first"""
    from scipy import sparse
    from scipy.sparse import csgraph
    G, W, main_ = N['G'], N['W'], N['main'] | N['trap']
    free = np.zeros((G.K, NC), bool); z0 = np.where(G0.exists & ~G0.blocked_jump, G0.Z, np.inf)
    for k in range(G.K):
        for j in range(G0.K): free[k] |= np.isfinite(G.Z[k]) & (np.abs(z0[j] - G.Z[k]) < 2.0)
    shut = main_ & ~free.ravel(); c = W.tocoo(); e = shut[c.row] & shut[c.col]
    lab = csgraph.connected_components(sparse.csr_matrix((np.ones(int(e.sum()), np.int8), (c.row[e], c.col[e])), shape=W.shape), directed=False)[1]
    i_ = ~shut[c.row] & shut[c.col] & main_[c.row]; o_ = shut[c.row] & ~shut[c.col] & main_[c.col]; I = defaultdict(set); O = defaultdict(set)
    for a, b in zip(c.row[i_].tolist(), lab[c.col[i_]].tolist()): I[b].add(a)
    for a, b in zip(lab[c.row[o_]].tolist(), c.col[o_].tolist()): O[a].add(b)
    go = main_ & ~shut; out = []
    for l in set(I) & set(O):
        B = np.array(sorted(I[l] | O[l])); cx = (B % NC) // NY; cy = (B % NC) % NY
        ii, jj = np.meshgrid(np.arange(max(cx.min() - 6, 0), min(cx.max() + 7, NX)), np.arange(max(cy.min() - 6, 0), min(cy.max() + 7, NY)), indexing='ij')
        S_ = np.concatenate([k * NC + (ii * NY + jj).ravel() for k in range(G.K)]); S_ = S_[go[S_]]; pos = {int(v): q for q, v in enumerate(S_)}
        lb = csgraph.connected_components(W[S_][:, S_], directed=False)[1]
        gi = {lb[pos[v]] for v in I[l] if v in pos}; go_ = {lb[pos[v]] for v in O[l] if v in pos}
        if any(p != q for p in gi for q in go_):
            z = G.Z.ravel()[B]; out.append((len(B), [int(round(float(v))) for v in (X0 + (cx.min() + 0.5) * CELL, X0 + (cx.max() + 0.5) * CELL, Y0 + (cy.min() + 0.5) * CELL, Y0 + (cy.max() + 0.5) * CELL, z.min(), z.max())]))
    return sorted(out, key=lambda o: -o[0])


def from_above(G, R, up=66.0):
    """check 1c: (nodes inside the FOOT line, nodes in the band 0 .. 200 u behind it) that are open to the sky and flat enough to stand on, with
    no way back to the walkable world R even with a crouch jump"""
    bl = G.blocked; G.blocked = G.blocked_jump; J = G.graph(up); G.blocked = bl
    back = reach(J, np.nonzero(R)[0], reverse=True).reshape(G.K, NX, NY)
    X, Y = np.meshgrid(X0 + (np.arange(NX) + 0.5) * CELL, Y0 + (np.arange(NY) + 0.5) * CELL, indexing='ij')
    fd = L.foot_dist(X, Y); rd = L.ring_dist(X, Y)
    m = np.zeros((G.K, NX, NY), bool); m[0] = (G.exists & ~G.blocked & (G.nz >= 0.7))[0].reshape(NX, NY) & ~back[0] & (rd < 120.0)      # (rd 120: CONFIG.RING.OUT_M)
    return (m & (fd < 0.0)).ravel(), (m & (fd >= 0.0) & (fd < 200.0)).ravel(), fd


def planned_navboxes(sc):
    """--nav-plan: the vmap's own WALKABLESEED boxes with the NONAV boxes mv_entities.nonav_boxes() would write now (layout + the
    vmap's seeds + out/world_sites.json waypoints): the effect of a nav markup change measured before the map is regenerated"""
    import mv_entities as ME
    ws = json.load(open(os.path.join(OUT, 'world_sites.json'))) if os.path.exists(os.path.join(OUT, 'world_sites.json')) else {}
    seeds = [b for b in sc['navboxes'] if b[0] == 'WALKABLESEED']
    sites = dict(ws, waypoints=ws.get('waypoints', []), seeds=[((b[0] + b[3]) / 2, (b[1] + b[4]) / 2) for p, n, b in seeds])    # (gen 9 check) every world_sites key (interiors, vis_blockers)
    return seeds + [('NONAV', 'plan_%d' % (k + 1), list(b)) for k, b in enumerate(ME.nonav_boxes(None, sites=sites))]


# ================================================================ line of sight (2.5D)
class Sight:
    def __init__(self, G, sc):
        self.G = G
        hs = np.where(G.terr > -1e8, G.terr, G.Z[0])
        hs = np.where(np.isfinite(hs), hs, -500.0)
        solid = hs.copy()
        m = (G.s_kind == K_WORLD) | (G.s_kind == K_HULL)
        np.maximum.at(solid, G.s_cell[m], G.s_z[m])
        m = (G.b_kind == K_WORLD) | (G.b_kind == K_HULL) | (G.b_kind == K_TRUNK)
        np.maximum.at(solid, G.b_cell[m], G.b_hi[m])
        # tunnels and other things under the ground never lower it; tall thin things (masts, poles) are ignored below
        self.hard = solid.reshape(NX, NY)
        soft = solid.copy(); vis = solid.copy()
        for p in sc['props']:
            nm = short(p['model'])
            fol = any(k in p['model'] for k in FOLIAGE)
            ex = max(p['hi'][0] - p['lo'][0], p['hi'][1] - p['lo'][1]); hgt = p['hi'][2] - p['lo'][2]
            # everything visible counts for the helicopter grid; foliage taller than 60 u for the soft sight grid
            r = ex * (0.30 if any(k in p['model'] for k in TREES) else 0.42)
            cx, cy = (p['lo'][0] + p['hi'][0]) / 2, (p['lo'][1] + p['hi'][1]) / 2
            i0 = int((cx - r - X0) // CELL); i1 = int((cx + r - X0) // CELL); j0 = int((cy - r - Y0) // CELL); j1 = int((cy + r - Y0) // CELL)
            if i1 < 0 or j1 < 0 or i0 >= NX or j0 >= NY: continue
            ii, jj = np.meshgrid(np.arange(max(i0, 0), min(i1, NX - 1) + 1), np.arange(max(j0, 0), min(j1, NY - 1) + 1), indexing='ij')
            ok = np.hypot(X0 + (ii + 0.5) * CELL - cx, Y0 + (jj + 0.5) * CELL - cy) <= max(r, CELL * 0.6)
            c = (ii[ok] * NY + jj[ok]).astype(np.int64)
            if not len(c): continue
            np.maximum.at(vis, c, p['hi'][2])
            if fol and hgt >= 60.0: np.maximum.at(soft, c, p['hi'][2] - (0.12 * hgt if hgt > 200 else 0.0))
        self.soft = soft.reshape(NX, NY); self.vis = vis.reshape(NX, NY)

    def los(self, A, B, soft=False, skip=48.0):
        """A, B: (N, 3) eye / target points -> bool (N): nothing between them rises above the line (the first / last `skip` u are free)"""
        H = self.soft if soft else self.hard
        A = np.asarray(A, float); B = np.asarray(B, float)
        d = np.hypot(B[:, 0] - A[:, 0], B[:, 1] - A[:, 1]); n = int(max(2, d.max() / CELL))
        vis = np.ones(len(A), bool)
        for s in range(1, n):
            t = s / n
            dd = d * t
            x = A[:, 0] + (B[:, 0] - A[:, 0]) * t; y = A[:, 1] + (B[:, 1] - A[:, 1]) * t; z = A[:, 2] + (B[:, 2] - A[:, 2]) * t
            i = np.clip(((x - X0) // CELL).astype(np.int64), 0, NX - 1); j = np.clip(((y - Y0) // CELL).astype(np.int64), 0, NY - 1)
            vis &= (H[i, j] <= z) | (dd < skip) | (d - dd < skip)
        return vis


# ================================================================ the checks
def main(path, only=None, out_json=None, verbose=False, nav_plan=False):
    t0 = time.time()
    sc = load_scene(path, verbose)
    if nav_plan: sc = dict(sc, navboxes=planned_navboxes(sc))
    G = Grid(sc, verbose)
    ents = sc['ents']; props = sc['props']
    by = {e['name']: e for e in ents if e['name']}
    res = {}; fails = []; warn = []
    def want(k): return only is None or k in only
    def node_ids(e, rxy=40.0, rz=40.0, dz=-8.0): return G.nodes_near(e['o'][0], e['o'][1], e['o'][2] + dz, rxy, rz)
    inplay = lambda x, y: abs(x) <= L.MAP_X + 200 and abs(y) <= L.MAP_Y + 200

    # ---------------------------------------------------------------- 1 walkability
    from scipy.sparse import csgraph
    ct_sp = [e for e in ents if re.fullmatch(r'mv_spawn_ct_\d+', e['name'])]; t_sp = [e for e in ents if re.fullmatch(r'mv_spawn_t_\d+', e['name'])]
    start = sorted(set(sum((node_ids(e) for e in ct_sp), [])))
    ncomp, lab = csgraph.connected_components(G.walk, directed=True, connection='strong')
    home = Counter(lab[start].tolist()).most_common(1)[0][0] if start else -1
    R = lab == home                                     # the walkable world: mutually reachable with the CT spawn ring
    G.R = R
    if want(1):
        t_ok = sum(1 for e in t_sp if any(R[i] for i in node_ids(e))); c_ok = sum(1 for e in ct_sp if any(R[i] for i in node_ids(e)))
        targets = []
        for e in ents:
            n = e['name']
            if re.fullmatch(r'mv_(flag|kit|rack|board|boardseat|mountseat|pad|tunnel|flagspawn|spawn|aid)_.+', n) and e['cls'] in ('info_target', 'info_teleport_destination'):
                targets.append(e)
        unreach = []
        for e in targets:
            kit = re.match(r'mv_(kit|rack|board|flag|pad)_', e['name']) and not e['name'].startswith('mv_flagspawn')
            pad = e['name'].startswith('mv_pad_')            # the parked helicopter stands on it: anywhere a door can be reached from
            ids = G.nodes_near(e['o'][0], e['o'][1], e['o'][2] - (30.0 if kit else 8.0), 220.0 if pad else 72.0 if kit else 40.0, 60.0 if kit else 40.0)
            if not any(R[i] for i in ids): unreach.append(e['name'])
        ws = json.load(open(os.path.join(OUT, 'world_sites.json'))) if os.path.exists(os.path.join(OUT, 'world_sites.json')) else {}
        for (nm, x, y, z) in ws.get('waypoints', []):
            if not any(R[i] for i in G.nodes_near(x, y, z, 60.0, 30.0)): unreach.append('waypoint: ' + nm)
        targets += ws.get('waypoints', [])
        big, hard = _pocket_scan(G, R, inplay)
        # (overhaul 3 fix pass) the room at the end of every walk-in building's door walk is a target too
        ints = interior_spots(sc)
        for (nm, x, y, z) in ints:
            if not any(R[i] for i in G.nodes_near(x, y, z, 40.0, 30.0)): unreach.append(nm)
        targets += ints
        # (overhaul 3 fix pass) PADW 12 errs open, 16 errs closed: build the graph at 16 too; every pocket either finds, and every target
        # only the 16 graph loses, goes to the precise 4-u player-box flood, which decides
        t16 = time.time()
        G16 = Grid(sc, verbose, padw=16.0)
        lab16 = csgraph.connected_components(G16.walk, directed=True, connection='strong')[1]
        st16 = sorted(set(sum((G16.nodes_near(e['o'][0], e['o'][1], e['o'][2] - 8.0, 40.0, 40.0) for e in ct_sp), [])))
        R16 = lab16 == Counter(lab16[st16].tolist()).most_common(1)[0][0] if st16 else np.zeros(len(lab16), bool)
        big16, hard16 = _pocket_scan(G16, R16, inplay)
        cand = [('pocket', p_['x'], p_['y'], p_['z'], p_.get('cells')) for p_ in big] + \
               [('pocket at PADW 16', p_['x'], p_['y'], p_['z'], p_.get('cells')) for p_ in big16 if not any(math.hypot(p_['x'] - q_['x'], p_['y'] - q_['y']) < 64 for q_ in big)]
        for e in targets:
            nm, x, y, z = (e['name'], e['o'][0], e['o'][1], e['o'][2] - 8.0) if isinstance(e, dict) else e
            if nm in unreach: continue
            pad = nm.startswith('mv_pad_')               # (as above: the parked helicopter stands on it; its doors are reached from round it)
            if not any(R16[i] for i in G16.nodes_near(x, y, z, 220.0 if pad else 72.0, 60.0 if pad else 40.0)): cand.append(('target ' + nm, x, y, z, None))
        # an escape is also reaching the main walkable world of the PADW 12 graph outside the pocket's own cells (not only the window
        # edge: inside the firebase wall or a tunnel gallery the edge can be 288 u of closed space away)
        rc = {}
        def on_world(px, py, pz):
            k = (int(px // 16), int(py // 16), int(pz // 16))
            if k not in rc: rc[k] = any(R[i] for i in G.nodes_near(px, py, pz, 12.0, 20.0))
            return rc[k]
        prec = []
        for (why, x, y, z, cells) in cand:
            if z is None: continue
            r_ = precise(sc, float(x), float(y), float(z) + 8.0, [tuple(c_) for c_ in cells] if cells else None, on_world)
            verdict = ('walks out' if r_['walk'] else 'a jump gets out' if r_['jump'] else 'STUCK') if r_['room'] else 'no room for a player box'
            prec.append(dict(what=why, at=[round(x), round(y), round(z)], verdict=verdict, nodes=r_['nodes']))
        # a room the 16-u graph cannot enter (a 56-u door turned 40 degrees is a diagonal strip one cell wide on the axis grid): the
        # precise flood decides; a room it walks out of is reachable (listed, not failed). check 9 takes the same verdict for the nav
        G.precise_rooms = set()
        for (nm, x, y, z) in ints:
            if nm not in unreach: continue
            r_ = precise(sc, float(x), float(y), float(z) + 8.0, None, on_world)
            prec.append(dict(what='room ' + nm, at=[round(x), round(y), round(z)], verdict='walks out' if r_['walk'] else 'a jump gets out' if r_['jump'] else 'STUCK' if r_['room'] else 'no room for a player box', nodes=r_['nodes']))
            if r_['walk']: unreach.remove(nm); G.precise_rooms.add(nm)
        stuck_prec = [q_ for q_ in prec if q_['verdict'] == 'STUCK']
        print('1 precise (PADW 16 graph %d pockets / %d without a jump out, %.0f s; 4-u player-box flood on %d spots): %d confirmed stuck'
              % (len(big16), len(hard16), time.time() - t16, len(prec), len(stuck_prec)))
        for q_ in prec[:20]: print('    %s at %s: %s (%d nodes)' % (q_['what'], q_['at'], q_['verdict'], q_['nodes']))
        res['1'] = dict(ct_spawns_ok=c_ok, t_spawns_ok=t_ok, targets=len(targets), unreachable=unreach, walkable_cells=int(R.sum()), pockets=len(big), pockets_no_jump=len(hard),
                        pocket_area=int(sum(p['area'] for p in big)), pocket_list=big[:60], interiors=len(ints), padw16_pockets=len(big16), padw16_hard=len(hard16),
                        precise=prec, precise_stuck=len(stuck_prec))
        print('1 walkability: CT spawns %d/%d, T spawns %d/%d in one walkable world (%d cells); %d targets, %d unreachable; stuck pockets %d (%d u2), %d of them not escapable by a jump'
              % (c_ok, len(ct_sp), t_ok, len(t_sp), int(R.sum()), len(targets), len(unreach), len(big), res['1']['pocket_area'], len(hard)))
        for n in unreach[:30]: print('    unreachable:', n, [round(v) for v in by[n]['o']] if n in by else '')
        for p in big[:25 if verbose else 12]: print('    pocket at (%d, %d, %s): %d u2%s' % (p['x'], p['y'], p['z'], p['area'], '' if p['no_jump_out'] > 200 else ' (a jump gets out)'))
        # (overhaul 3 fix pass) every pocket of the 16-u graph went to the precise flood above, which decides: a coarse 'no jump out' the
        # player box walks or jumps out of (or does not fit in) is listed, not failed
        if c_ok < len(ct_sp) or t_ok < len(t_sp) or unreach or stuck_prec: fails.append('walkability')

    # ---------------------------------------------------------------- 1c from above
    if want(1):
        in_, band, fd_ = from_above(G, R); ip = node_patches(G, in_); bb = [int((band.reshape(G.K, NX, NY).any(0) & (fd_ >= a_) & (fd_ < b_)).sum()) for a_, b_ in ((0, 50), (50, 100), (100, 140), (140, 200))]
        big_ = [q_ for q_ in ip if q_[0] >= 3]
        res['1c'] = dict(inside=ip[:40], band=bb)
        print('1c from above (parachute, rope, helicopter): %d patches inside the FOOT line a man cannot leave (%d of 3 cells or more); behind the line 0-50 / 50-100 / 100-140 / 140-200 u: %s cells'
              % (len(ip), len(big_), ' / '.join(map(str, bb))))
        for q_ in big_[:12]: print('    no way out:', *q_)
        if big_: fails.append('places from above')

    # ---------------------------------------------------------------- 1b walking routes base -> flag (along the walk graph)
    if want(1) or want(10):
        from scipy.sparse import csgraph as _cg
        W_ = G.walk.tocoo(); ca = W_.row % NC; cb = W_.col % NC
        wgt = CELL * np.hypot(ca // NY - cb // NY, ca % NY - cb % NY) + 0.01
        from scipy import sparse as _sp
        Gw = _sp.csr_matrix((wgt, (W_.row, W_.col)), shape=W_.shape)
        t_start = sorted(set(sum((node_ids(e) for e in t_sp), [])))
        dct = _cg.dijkstra(Gw, indices=start, min_only=True); dt_ = _cg.dijkstra(Gw, indices=t_start, min_only=True)
        routes = {}
        for l in 'abcde':
            e = by.get('mv_flag_' + l)
            if e is None: continue
            ids = [i for i in G.nodes_near(e['o'][0], e['o'][1], e['o'][2] - 8.0, 120.0, 80.0)]
            a_ = min((dct[i] for i in ids), default=np.inf); b_ = min((dt_[i] for i in ids), default=np.inf)
            routes[l] = dict(ct=round(float(a_)) if np.isfinite(a_) else None, t=round(float(b_)) if np.isfinite(b_) else None, ratio=round(float(a_ / b_), 3) if np.isfinite(a_) and np.isfinite(b_) and b_ > 0 else None)
        # the layout is point-symmetric for distances: A mirrors D, C mirrors E, B mirrors itself. A flag's CT/T ratio should be the
        # inverse of its mirror's (B: 1) within about 15 %
        bal = {}
        for (p_, q_) in (('a', 'd'), ('c', 'e'), ('b', 'b')):
            rp, rq = routes.get(p_, {}).get('ratio'), routes.get(q_, {}).get('ratio')
            if rp and rq: bal[p_ + q_] = round(rp if p_ == q_ else rp * rq, 3)     # 1.0 = balanced pair (B: its own ratio)
        res['1b'] = dict(routes=routes, mirror_products=bal)
        print('1b routes (walking distance base spawns -> flag, CT / T, ratio): ' + ', '.join('%s %s / %s %.2f' % (l.upper(), v['ct'], v['t'], v['ratio'] or 0) for l, v in routes.items()))
        print('    mirror balance (ratio x mirror ratio, 1.00 = even; A-D, C-E, B-B): ' + ', '.join('%s %.2f' % (k.upper(), v) for k, v in bal.items()))
        if any(abs(v - 1.0) > 0.15 for v in bal.values()): warn.append('route balance off by more than 15 %%: %s' % ', '.join('%s %.2f' % kv for kv in bal.items() if abs(kv[1] - 1.0) > 0.15))

    # ---------------------------------------------------------------- 2 sightlines
    SG = Sight(G, sc)
    eye = lambda e, h=64.0: (e['o'][0], e['o'][1], e['o'][2] - 8.0 + h)
    flags = {l: by['mv_flag_' + l] for l in 'abcde'}
    fsp = {l: [by['mv_flagspawn_%s_%d' % (l, i)] for i in range(1, 9)] for l in 'abcde'}
    if want(2):
        A = np.array([eye(a) for a in ct_sp for b in t_sp]); Bq = np.array([eye(b, 40.0) for a in ct_sp for b in t_sp])
        base_los = int(SG.los(A, Bq).sum())
        tab = {}
        for a in 'abcde':
            for b in 'abcde':
                if a >= b: continue
                P = np.array([eye(p) for p in fsp[a] for q in fsp[b]]); Q = np.array([eye(q, 40.0) for p in fsp[a] for q in fsp[b]])
                d = math.hypot(flags[a]['o'][0] - flags[b]['o'][0], flags[a]['o'][1] - flags[b]['o'][1])
                tab[a + b] = dict(dist=round(d), hard=round(float(SG.los(P, Q).mean()), 3), soft=round(float(SG.los(P, Q, soft=True, skip=96.0).mean()), 3))
        # viewshed of each flag: walkable ground within 2500 u
        expo = {}
        Rtop = R.reshape(G.K, NX, NY)
        for l in 'abcde':
            fx, fy, fz = flags[l]['o']
            i0 = int((fx - 2500 - X0) // CELL); j0 = int((fy - 2500 - Y0) // CELL)
            pts = []
            for i in range(max(i0, 0), min(i0 + int(5000 // CELL), NX), 6):
                for j in range(max(j0, 0), min(j0 + int(5000 // CELL), NY), 6):
                    d = math.hypot(X0 + (i + 0.5) * CELL - fx, Y0 + (j + 0.5) * CELL - fy)
                    if d > 2500 or d < 350: continue
                    for k in range(G.K):
                        if Rtop[k, i, j]: pts.append((X0 + (i + 0.5) * CELL, Y0 + (j + 0.5) * CELL, float(G.Z[k, i * NY + j]) + 64.0)); break
            pts = np.array(pts); tg = np.array([eye(p, 40.0) for p in fsp[l]] + [(fx, fy, fz + 40.0)])
            seen_h = np.zeros(len(pts)); seen_s = np.zeros(len(pts))
            for q in tg:
                Q = np.repeat(q[None], len(pts), 0)
                seen_h += SG.los(pts, Q); seen_s += SG.los(pts, Q, soft=True, skip=96.0)
            seen_h /= len(tg); seen_s /= len(tg)
            far = np.hypot(pts[:, 0] - fx, pts[:, 1] - fy) > 700
            # the worst overlook: the 300-u block of ground beyond 700 u that sees most of the flag's spawn points (soft)
            blk = defaultdict(list)
            for p, s_, h_ in zip(pts[far], seen_s[far], seen_h[far]): blk[(int(p[0] // 300), int(p[1] // 300))].append((s_, h_, p[2]))
            worst = max(((np.mean([v[0] for v in vs]), np.mean([v[1] for v in vs]), k, np.mean([v[2] for v in vs])) for k, vs in blk.items() if len(vs) >= 4), default=None)
            expo[l] = dict(ground_pts=len(pts), hard=round(float(seen_h.mean()), 3), soft=round(float(seen_s.mean()), 3), far_hard=round(float(seen_h[far].mean()), 3),
                           far_soft=round(float(seen_s[far].mean()), 3),
                           overlook=None if worst is None else dict(x=worst[2][0] * 300 + 150, y=worst[2][1] * 300 + 150, soft=round(float(worst[0]), 2), hard=round(float(worst[1]), 2),
                                                                    dz=round(float(worst[3] - 64.0 - fz))))
        res['2'] = dict(base_spawn_los_pairs=base_los, flag_pairs=tab, exposure=expo)
        print('2 sightlines: %d of %d base spawn pairs see each other' % (base_los, len(A)))
        print('    flag pair exposure (share of spawn-point pairs with a clear line, hard / soft): ' + ', '.join('%s %d u %.2f/%.2f' % (k.upper(), v['dist'], v['hard'], v['soft']) for k, v in tab.items() if v['hard'] > 0 or v['soft'] > 0) or 'none')
        for l in 'abcde':
            e = expo[l]; o = e['overlook']
            print('    %s: seen from %.0f %% (soft %.0f %%) of the ground within 2500 u; beyond 700 u %.0f %% (soft %.0f %%)%s' % (
                l.upper(), 100 * e['hard'], 100 * e['soft'], 100 * e['far_hard'], 100 * e['far_soft'],
                '' if o is None else '; worst overlook (%d, %d) %+d u sees %.0f %% soft' % (o['x'], o['y'], o['dz'], 100 * o['soft'])))
        if base_los: fails.append('base sightline')
        for l in 'abcde':
            if expo[l]['far_soft'] > 0.30: warn.append('flag %s is a shooting gallery (%.0f %% of the far ground sees it)' % (l.upper(), 100 * expo[l]['far_soft']))

    # ---------------------------------------------------------------- 3 cover density
    if want(3):
        cover = {}
        so3 = np.argsort(G.s_cell, kind='stable'); c3 = G.s_cell[so3]; z3 = G.s_z[so3]; r3 = G.s_src[so3]
        for n_, p in enumerate(props): p['_n'] = n_
        def support(p, x, y, zref):
            # the highest surface under a point at or below zref that is not the prop's own hull
            c = cell_of(x, y)
            if not 0 <= c < NC: return -np.inf
            i0, i1 = np.searchsorted(c3, c, 'left'), np.searchsorted(c3, c, 'right')
            zz = z3[i0:i1][(r3[i0:i1] != p['_n']) & (z3[i0:i1] <= zref)]
            return float(zz.max()) if len(zz) else -np.inf
        for l in 'abcde':
            fx, fy, fz = flags[l]['o']; head = set(); crouch = set(); bags = {}
            for pi, p in enumerate(props):
                if not p['solid'] or p['hull'] is None: continue
                cx, cy = (p['lo'][0] + p['hi'][0]) / 2, (p['lo'][1] + p['hi'][1]) / 2
                if math.hypot(cx - fx, cy - fy) > 600: continue
                base = support(p, cx, cy, p['lo'][2] + 20.0)
                if not np.isfinite(base): base = p['lo'][2]
                h = p['hi'][2] - max(base, p['lo'][2]) if p['hull'] == 'tris' else p['hi'][2] - base
                wdt = max(p['mhi'][0] - p['mlo'][0], p['mhi'][1] - p['mlo'][1]) * p['s'][0]
                if p['hull'] == 'trunk':
                    wdt = 2 * (S.TRUNK.get(p['model'], S.TRUNK_MV.get(short(p['model']), M.TRUNK.get(p['model'], 10.0)))) * p['s'][0]
                if wdt < 28.0 or abs(base - fz) > 160: continue
                if short(p['model']).startswith('flag_pole'): continue
                # stacked sandbag courses count as one wall piece per 96 u of length (the staggered courses fall in one column)
                if 'sandbag' in p['model']:        # a stacked wall: measure the whole column (each course stands on the one below)
                    key = ('bag', round(cx / 96), round(cy / 96)); b0, b1 = bags.get(key, (1e9, -1e9))
                    bags[key] = (min(b0, support(p, cx, cy, p['lo'][2] + footing(p) + 6.0)), max(b1, p['hi'][2])); continue
                key = pi
                top = p['hi'][2] - base
                if top >= 62.0: head.add(key)
                elif top >= 36.0: crouch.add(key)
            for key, (b0, b1) in bags.items():
                if not np.isfinite(b0) or abs(b0 - fz) > 160: continue
                if b1 - b0 >= 62.0: head.add(key)
                elif b1 - b0 >= 36.0: crouch.add(key)
            # world geometry (terrace edges, berms, boulders, abutments): one piece per mesh within range that stands 62 u over the ground beside it
            for mi, ms in enumerate(sc['meshes']):
                if ms['kind'] != K_WORLD or 'groundrock' in ms['mat'] and ms['hi'][2] - ms['lo'][2] > 600: continue
                cx, cy = (ms['lo'][0] + ms['hi'][0]) / 2, (ms['lo'][1] + ms['hi'][1]) / 2
                if math.hypot(max(ms['lo'][0] - fx, 0, fx - ms['hi'][0]), max(ms['lo'][1] - fy, 0, fy - ms['hi'][1])) > 600: continue
                g = min(G.terr[cell_of(x, y)] for x in (ms['lo'][0] - 24, ms['hi'][0] + 24) for y in (ms['lo'][1] - 24, ms['hi'][1] + 24) if 0 <= cell_of(x, y) < NC)
                if g < -1e8: continue
                if ms['hi'][2] - g >= 62.0: head.add(('mesh', mi))
                elif ms['hi'][2] - g >= 36.0: crouch.add(('mesh', mi))
            cover[l] = dict(head=len(head), crouch=len(crouch))
        res['3'] = cover
        print('3 cover within 600 u (head-height / crouch-height pieces): ' + ', '.join('%s %d / %d' % (l.upper(), v['head'], v['crouch']) for l, v in cover.items()))
        if min(v['head'] for v in cover.values()) < 14: fails.append('cover')

    # ---------------------------------------------------------------- 13 cover-free radius, 14 sniper lanes (overhaul 6 W2)
    if want(13):
        r13 = cover_radius(G, SG, R)
        res['13'] = r13
        print('13 cover (solid >= %d u over the ground beside it; walkable land in the ring): largest cover-free radius / p98 / share over %d u per zone:' % (COVER_H, COVER_R))
        for z_, v in r13['zones'].items():
            print('    %-14s %5d cells: max %4d u at (%d, %d), p98 %4d u, %4.1f %% over %d u%s' % (
                z_, v['cells'], v['max'], v['at'][0], v['at'][1], v['p98'], 100 * v['over'], COVER_R, '  FAIL' if v['fail'] else ''))
        bad = [z_ for z_, v in r13['zones'].items() if v['fail']]
        if bad: fails.append('cover radius (%s)' % ', '.join(bad))
        for z_, v in r13['zones'].items():
            if v['max'] > COVER_R and not v['fail']: warn.append('cover: %s has ground %d u from any cover at (%d, %d) (%.2f %% of its cells over %d u)' % (
                z_, v['max'], v['at'][0], v['at'][1], 100 * v['over'], COVER_R))
    if want(14):
        r14 = sniper_lanes(G, SG, R, ents)
        res['14'] = r14
        print('14 sniper lanes (%d-deg bins with walkable ground over %d u seen from the group at eye height; solid only / with foliage), target per group:' % (LANE_BIN, LANE_LEN))
        for g_, v in r14['groups'].items():
            print('    %-10s %2d eyes: %2d / %2d lanes (target <= %d)%s; longest %d u' % (g_, v['eyes'], v['hard'], v['soft'], v['target'], '  FAIL' if v['fail'] else '', v['longest']))
        bad = [g_ for g_, v in r14['groups'].items() if v['fail']]
        if bad: fails.append('sniper lanes (%s)' % ', '.join(bad))

    # ---------------------------------------------------------------- 4 helicopters
    if want(4):
        lay = json.load(open(os.path.join(OUT, 'layout.json'))) if os.path.exists(os.path.join(OUT, 'layout.json')) else {}
        pads = []; bad_pad = []
        heli_parts = re.compile(r'mv_(heli|rotor|tail|pad|flagpole|dgun)_')
        for tg in ('ct', 't'):
            for i in (1, 2, 3):
                e = by.get('mv_pad_%s_%d' % (tg, i)); hb = by.get('mv_heli_%s_%d' % (tg, i))
                if e is None: continue
                kind = M.HELI_ON_PAD[tg][i - 1]; h = M.apache(OUT) if kind == 'apache' else M.pick(kind)
                rr = float(h['rotor_r']) + 60.0; yaw = math.radians(e['a'][1])
                hx = e['o'][0] + math.cos(yaw) * h['hub'][0] - math.sin(yaw) * h['hub'][1]; hy = e['o'][1] + math.sin(yaw) * h['hub'][0] + math.cos(yaw) * h['hub'][1]
                pz = e['o'][2]; hits = []
                for p in props:
                    if heli_parts.match(p['name'] or '') or 'psp_pad' in p['model']: continue
                    if p['hi'][2] <= pz + 24.0 or p['lo'][2] >= pz + 600.0: continue
                    # distance from the hub to the prop's footprint rectangle
                    px = np.array(p['poly']); d = min(_seg_d(hx, hy, px[k], px[(k + 1) % 4]) for k in range(4))
                    if _inside(hx, hy, px): d = 0.0
                    if any(k in p['model'] for k in TREES):      # crown radius from the model's own bounds (the world box of a turned tree is up to 1.4x wider)
                        d = max(0.0, math.hypot(p['o'][0] - hx, p['o'][1] - hy) - 0.3 * max(p['mhi'][0] - p['mlo'][0], p['mhi'][1] - p['mlo'][1]) * p['s'][0])
                    if d < rr: hits.append((round(d), short(p['model']), round(p['hi'][2] - pz)))
                # the pad's own windsock post, if any, counts
                for p in props:
                    if 'psp_pad' in p['model'] and math.hypot(p['o'][0] - e['o'][0], p['o'][1] - e['o'][1]) < 50 and p['hi'][2] > pz + 24:
                        c_, s_ = math.cos(math.radians(p['yaw'])), math.sin(math.radians(p['yaw'])); k_ = p['s'][0]
                        wx, wy = p['o'][0] + (280 * c_ - 280 * s_) * k_, p['o'][1] + (280 * s_ + 280 * c_) * k_
                        d = math.hypot(wx - hx, wy - hy)
                        if d < rr: hits.append((round(d), 'psp_pad windsock post', round(p['hi'][2] - pz)))
                # ground and world geometry inside the cylinder
                n = int(rr // CELL); ci = int((hx - X0) // CELL); cj = int((hy - Y0) // CELL); gmax = -1e9
                for a in range(-n, n + 1):
                    for b in range(-n, n + 1):
                        if math.hypot(a, b) * CELL > rr: continue
                        zz = SG.hard[ci + a, cj + b] if False else G.terr[(ci + a) * NY + cj + b]
                        gmax = max(gmax, zz)
                if gmax > pz + 24.0: hits.append((0, 'ground', round(gmax - pz)))
                wm = (G.s_kind == K_WORLD) & (G.s_z > pz + 24.0) & (G.s_z < pz + 600.0)
                wx = X0 + (G.s_cell[wm] // NY + 0.5) * CELL; wy = Y0 + (G.s_cell[wm] % NY + 0.5) * CELL
                wd = np.hypot(wx - hx, wy - hy)
                if (wd < rr).any(): hits.append((round(float(wd.min())), 'world geometry (berm / wall)', round(float(G.s_z[wm][wd < rr].max() - pz))))
                # approach lanes: 8 directions, a LANE_GLIDE line from 60 u over the pad out to 1800 u, 40 u clear of everything visible
                lanes = 0; lane_dirs = []; lane_block = []
                for a8 in range(8):
                    an = a8 * math.pi / 4; okl = True
                    for d in np.arange(rr, 1800.0, CELL):
                        x = hx + math.cos(an) * d; y = hy + math.sin(an) * d
                        i_ = int((x - X0) // CELL); j_ = int((y - Y0) // CELL)
                        if not (0 <= i_ < NX and 0 <= j_ < NY): break
                        if SG.vis[i_, j_] + 40.0 > pz + 60.0 + math.tan(math.radians(LANE_GLIDE)) * d:
                            okl = False; lane_block.append((a8 * 45, round(x), round(y), round(float(SG.vis[i_, j_] - pz)))); break
                    lanes += okl; lane_dirs.append(int(okl))
                pads.append(dict(pad='%s_%d' % (tg, i), heli=kind, clear_r=round(rr), obstacles=hits[:12], lanes=lanes, lane_dirs=lane_dirs, lane_block=lane_block))
                if hits or lanes < 3: bad_pad.append('%s_%d' % (tg, i))
        # karst crowns
        kr = []; bad_k = []
        need = 150.0                                   # landing disc radius: the Mi-8's wheels are 170 x 180 apart (circumradius 110); the Apache's tail wheel may overhang
        for (kx, ky, r, hh, ks) in L.KARST:
            if ks not in L.KARST_LANDABLE: continue
            top = G.top(kx, ky)
            best = None
            ws_ = json.load(open(os.path.join(OUT, 'world_sites.json'))).get('landing', []) if os.path.exists(os.path.join(OUT, 'world_sites.json')) else []
            spots = [(l_[0] - kx, l_[1] - ky) for l_ in ws_ if l_[3] == ks] or [(ox, oy) for ox in range(-160, 161, 40) for oy in range(-160, 161, 40)]
            for (ox, oy) in spots:
                for _one in (0,):
                    cx, cy = kx + ox, ky + oy; zs = []
                    for a in range(0, 360, 20):
                        for rr_ in (need * 0.5, need):
                            zs.append(G.top(cx + rr_ * math.cos(math.radians(a)), cy + rr_ * math.sin(math.radians(a))))
                    zs.append(G.top(cx, cy)); zs = np.array(zs)
                    if (zs < top - 300).any(): continue
                    slope = math.degrees(math.atan((zs.max() - zs.min()) / (2 * need)))
                    # props on the disc
                    obst = [short(p['model']) for p in props if p['hi'][2] > zs.min() + 10 and p['lo'][2] < top + 300 and math.hypot((p['lo'][0] + p['hi'][0]) / 2 - cx, (p['lo'][1] + p['hi'][1]) / 2 - cy) < need
                            and 'flag' not in p['model']]
                    score = (len(obst), slope)
                    if best is None or score < best[0]: best = (score, cx, cy, slope, obst, float(zs.max() - zs.min()))
            if best is None: kr.append(dict(karst=ks, ok=False, why='no disc of radius %d on the crown' % need)); bad_k.append(ks); continue
            okk = not best[4] and best[3] < 10.0
            kr.append(dict(karst=ks, x=best[1], y=best[2], top=round(top), slope=round(best[3], 1), relief=round(best[5], 1), obstacles=dict(Counter(best[4])), ok=okk))
            if not okk: bad_k.append(ks)
        res['4'] = dict(pads=pads, karst=kr)
        print('4 helicopters: %d pads, %d with something in the rotor cylinder or fewer than 3 approach lanes; %d karst crowns, %d without a clear flat landing disc' % (len(pads), len(bad_pad), len(kr), len(bad_k)))
        for p in pads:
            if p['obstacles'] or p['lanes'] < 3 or verbose: print('    pad %s (%s, clear radius %d): lanes %d/8 %s, obstacles %s' % (p['pad'], p['heli'], p['clear_r'], p['lanes'], p['lane_dirs'], p['obstacles'][:6]))
            if p['lanes'] < 3: print('        first blocker per closed lane (dir, x, y, height over the pad):', p['lane_block'])
        for k in kr:
            if not k['ok'] or verbose: print('    karst %s: %s' % (k['karst'], {a: b for a, b in k.items() if a != 'karst'}))
        if bad_pad or bad_k: fails.append('helicopter clearance')

    # ---------------------------------------------------------------- 5 spawn safety
    if want(5):
        mounts = []
        for e in ents:
            if re.fullmatch(r'mv_mountinfo_\d+', e['name']):
                kind, team = e['msg'].split(':'); mounts.append((e['name'], team, tuple(e['o']) + (e['a'][1],)))
        # (overhaul 4, track A: 2 CT / 3 T guns now; whichever the map has)
        pits = [('mv_gun_%s_%d' % (tg, i), tg, tuple(by['mv_gun_%s_%d' % (tg, i)]['o']) + (0.0,)) for tg in ('ct', 't') for i in range(1, 9) if 'mv_gun_%s_%d' % (tg, i) in by]
        bad = []
        def test(sp, team_of_spawn, label):
            for (mn, team, mo) in mounts + pits:
                if team_of_spawn is not None and team == team_of_spawn: continue
                if team_of_spawn is not None and team == 'any': continue
                d = math.hypot(sp['o'][0] - mo[0], sp['o'][1] - mo[1])
                if d > 900: continue
                if mn.startswith('mv_mountinfo') and abs((math.degrees(math.atan2(sp['o'][1] - mo[1], sp['o'][0] - mo[0])) - mo[3] + 180) % 360 - 180) > MOUNT_CONE + 10.0: continue
                if mn.startswith('mv_mountinfo') and math.degrees(math.atan2(mo[2] - 20.0 - sp['o'][2] - 40.0, max(d, 1.0))) > 23.0: continue      # no mount points lower than MOUNT.DOWN = 20 deg: a spawn under a terrace is out of its reach
                a = np.array([[mo[0], mo[1], mo[2] + 20.0]]); b = np.array([eye(sp, 40.0)])
                if SG.los(a, b, skip=40.0)[0]: bad.append((sp['name'], mn, round(d), label))
        for e in ct_sp: test(e, 'ct', 'base')
        for e in t_sp: test(e, 't', 'base')
        for l in 'abcde':
            for e in fsp[l]: test(e, None, 'flag')
        base_bad = [b for b in bad if b[3] == 'base']; flag_bad = [b for b in bad if b[3] == 'flag']
        res['5'] = dict(base=base_bad, flag=flag_bad)
        print('5 spawn safety: %d base spawns and %d flag spawns in the line of fire of a mounted gun / pit within 900 u' % (len(base_bad), len(flag_bad)))
        for b in (base_bad + flag_bad)[:16]: print('    %s seen by %s at %d u' % b[:3])
        if base_bad or flag_bad: fails.append('spawn safety')

    # ---------------------------------------------------------------- 6 prop clipping
    if want(6):
        sj_ = os.environ.get('MV_WORLD_SITES') or os.path.join(OUT, 'world_sites.json')     # (a scratch generate writes its own)
        sites = json.load(open(sj_)) if os.path.exists(sj_) else {}
        tag = {}
        for e in sites.get('exceptions', []): tag[(e[0], round(e[1]), round(e[2]))] = e[4]
        buried = []; floating = []; inwater = []; crown = []; inside = []; hanging = []
        # support heights: surfaces of terrain / world meshes / hulls
        bld = [p for p in props if any(k in p['model'] for k in BUILDINGS) and p['solid']]
        solids = [p for p in props if p['solid'] and p['hull'] == 'tris' and not short(p['model']).startswith(('psp_pad', 'flag_pole'))]
        sgrid = defaultdict(list)
        for n_, p in enumerate(props): p['_n'] = n_
        o_ = np.argsort(sc['srcs'], kind='stable'); ss = sc['srcs'][o_]
        hull_idx = (o_, ss)
        for p in solids:
            for i in range(int(p['lo'][0] // 256), int(p['hi'][0] // 256) + 1):
                for j in range(int(p['lo'][1] // 256), int(p['hi'][1] // 256) + 1): sgrid[(i, j)].append(p)
        pgrid = defaultdict(list)          # overhaul 5 Q1: every prop but foliage (solid or not: a clutter crate is drawn), for the corner test's stack support
        for p in props:
            if p['cls'] != 'prop_static' or any(k in p['model'] for k in FOLIAGE): continue
            for i in range(int(p['lo'][0] // 256), int(p['hi'][0] // 256) + 1):
                for j in range(int(p['lo'][1] // 256), int(p['hi'][1] // 256) + 1): pgrid[(i, j)].append(p)
        def _tag_of(q_):                   # the world_sites exception tag of a prop (x.5 rounds either way)
            return next((tag[k_] for k_ in ((q_['model'], round(q_['o'][0]) + i_, round(q_['o'][1]) + j_) for i_ in (0, -1, 1) for j_ in (0, -1, 1)) if k_ in tag), None)
        stack_ids = {q_['_n'] for q_ in props if q_['cls'] == 'prop_static' and _tag_of(q_) == 'stack'}
        # every raw surface per cell (the walk layers merge surfaces within 12 u: a bag sunk 10 u into a crown hid the crown)
        so_ = np.argsort(G.s_cell, kind='stable'); s_c = G.s_cell[so_]; s_zz = G.s_z[so_]; s_sr = G.s_src[so_]
        for p in props:
            if p['cls'] != 'prop_static': continue
            nm = short(p['model']); zlo, zhi = p['lo'][2] + footing(p), p['hi'][2]; h = max(zhi - zlo, 1.0)
            cx, cy = (p['lo'][0] + p['hi'][0]) / 2, (p['lo'][1] + p['hi'][1]) / 2
            px = np.array(p['poly']); c0 = px.mean(0)
            samp = [tuple(c0)] + [tuple(c0 + (q - c0) * 0.6) for q in px]
            if any(k in p['model'] for k in TREES): samp = [(p['o'][0], p['o'][1])]       # a tree stands on its trunk, not on its crown's shadow
            t = _tag_of(p)
            fr = []; gaps = []
            for (x, y) in samp:
                c = cell_of(x, y)
                if not 0 <= c < NC: continue
                zs = G.Z[:, c]; kd = G.kind[:, c]
                tw = zs[np.isfinite(zs) & ((kd == K_TERRAIN) | (kd == K_WORLD))]
                tw = tw[tw < zhi + 60.0]                       # ground far overhead (a tunnel roof) does not bury it
                fr.append(float(np.clip((tw.max() - zlo) / h, 0, 1)) if len(tw) else 0.0)
                i0_, i1_ = np.searchsorted(s_c, c, 'left'), np.searchsorted(s_c, c, 'right')
                zr_ = s_zz[i0_:i1_][s_sr[i0_:i1_] != p['_n']]
                # PT9 (round 3d temple: +35 false floating): a stacked item (tag 'stack') stands on the item under it, which is often
                # non-solid dressing with no hull in the surfaces. As in the corner test below, the top of a prop whose footprint holds
                # the sample counts as support, here only between stacks: under a 'stack' prop any prop's top (its base, solid or not),
                # under any prop the top of a 'stack' prop (a third layer)
                if t == 'stack' or stack_ids:
                    zq_ = [q_['hi'][2] for q_ in pgrid.get((int(x // 256), int(y // 256)), ()) if q_ is not p and (t == 'stack' or q_['_n'] in stack_ids)
                           and abs(q_['hi'][2] - zlo) <= 12.0 and _inside(x, y, q_['poly'])]
                    if zq_: zr_ = np.concatenate([zr_, np.array(zq_, float)])
                sup = zr_[zr_ <= zlo + 12.0]
                gaps.append(zlo - float(sup.max()) if len(sup) else -1e9)       # nothing under it within reach: it is sunk in, not floating
            if not fr: continue
            fol = any(k in p['model'] for k in FOLIAGE)
            rock = p['model'] in S.ROCKS or p['model'] in getattr(S, 'RUBBLE', ())      # boulders are set into the ground on purpose
            # (overhaul 5 integration: tag 'wall' = ornament hung on a world-mesh wall face (mv_khmer.put / mv_temple.put: trims, quoins,
            # crowns, root cards): its origin is off the terrain on purpose, so it is neither buried nor floating against the ground)
            if np.mean(fr) > 0.35 and t not in ('rock', 'water', 'wall') and not r8_tag(t, nm) and not rock and not fol and 'bridge_pier' not in nm and 'water_wall' not in nm:
                buried.append((round(float(np.mean(fr)), 2), nm, round(p['o'][0]), round(p['o'][1]), round(p['o'][2]), t or ''))
            lim = 6.0
            # (map join) tag 'heap': a plant on a mound's 55-deg flank; the 16-u cells read the heap up to 13 u under a root that the triangles have 2-7 u in it
            # overhaul 3: a stacked rocket_crate rests on the 2-u walls of the open crate under it (mv_places.STACK_H); the five samples
            # fall into the open top (rocket tops about 9 u lower) once the lower crate's hulls follow the drawn crate
            if nm == 'rocket_crate' and t == 'stack': lim = 12.0
            if min(gaps) > lim and t not in ('water', 'bridge', 'wall', 'liana', 'heap') and not r8_tag(t, nm) and 'vine' not in nm and 'water_wall' not in nm and 'parachute' not in nm:
                floating.append((round(min(gaps), 1), nm, round(p['o'][0]), round(p['o'][1]), round(p['o'][2]), t or ''))
            # overhaul 5 Q1: a corner over a drop. The samples above sit at 60 % of the footprint and the floating test takes their
            # MINIMUM, so a stone or balustrade with one corner 30-70 u out over a slope or a terrace edge passed. Each footprint corner
            # is sampled at HANG_AT (97 %): its gap to the highest support at most 12 u over the base; the worst corner over HANG_LIM
            # fails. A corner with a surface 12-60 u over the base (under a tunnel roof or a deck, or against a step it stands into) is
            # left out, and so is a corner with no support at all within reach (sunk into something higher)
            # (bamboo_fence is a built rail, not the bamboo plant FOLIAGE means)
            # (tag 'wall': overhaul 5 track W's trims and panels hung on the ring / court wall faces stand on the wall, not the ground)
            if (not fol or 'bamboo_fence' in nm) and not any(k in p['model'] for k in TREES) and t not in ('water', 'bridge', 'wall', 'liana') and not r8_tag(t, nm) and not any(k in nm for k in HANG_SKIP + POLE_SET) \
                    and not (R8_EXC and t == 'pole'):
                worst = None
                for q in px:
                    hx_, hy_ = c0 + (q - c0) * HANG_AT
                    c = cell_of(hx_, hy_)
                    if not 0 <= c < NC: continue
                    i0_, i1_ = np.searchsorted(s_c, c, 'left'), np.searchsorted(s_c, c, 'right')
                    zr_ = s_zz[i0_:i1_][s_sr[i0_:i1_] != p['_n']]
                    if ((zr_ > zlo + 12.0) & (zr_ < zlo + 60.0)).any(): continue
                    # the surfaces are sampled at the 16-u cell centres: a corner 1-15 u inside a crate under it can fall in a cell whose
                    # centre misses that crate (an ammo crate is 16 u deep). So the top of any prop whose footprint holds the corner
                    # point, pulled 8 u in toward the prop's centre (half a cell: a crate turned 3 degrees on the one under it), counts as
                    # support too (stacks); terrain and world edges stay at the cell's resolution
                    dq_ = np.asarray(q, float) - c0; dq_ = dq_ / max(float(np.hypot(*dq_)), 1e-6)
                    ix_, iy_ = hx_ - 8.0 * dq_[0], hy_ - 8.0 * dq_[1]
                    zq_ = [q_['hi'][2] for q_ in pgrid.get((int(ix_ // 256), int(iy_ // 256)), ()) if q_ is not p and abs(q_['hi'][2] - zlo) <= 12.0
                           and _inside(ix_, iy_, q_['poly'])]
                    if zq_: zr_ = np.concatenate([zr_, np.array(zq_, float)])
                    sup = zr_[zr_ <= zlo + 12.0]
                    if not len(sup): continue
                    g_ = zlo - float(sup.max())
                    if g_ > HANG_LIM:            # the raster says so: ask the triangles themselves (a deck edge 4 u from the corner)
                        ze_ = _exact_support(sc, hx_, hy_, zlo + 12.0, p['_n'])
                        if ze_ is not None: g_ = min(g_, zlo - ze_)
                    worst = g_ if worst is None else max(worst, g_)
                lim_h = HANG_LIM_STACK if t == 'stack' else HANG_LIM_VEH if any(k in nm for k in HANG_VEHICLE) else HANG_LIM
                if worst is not None and worst > lim_h:
                    hanging.append((round(worst, 1), nm, round(p['o'][0]), round(p['o'][1]), round(p['o'][2]), t or ''))
            # under water (integration: by the drawn bottom too: a stock trim whose origin sits 306 u under its geometry, the water gates' crown band, is not under water)
            c = cell_of(p['o'][0], p['o'][1])
            if 0 <= c < NC and G.water[c] > -1e8 and G.terr[c] > -1e8 and G.water[c] - max(G.terr[c], p['o'][2], p['lo'][2]) > 8.0 and not any(k in p['model'] for k in WATER_OK) and t != 'water':
                inwater.append((round(float(G.water[c] - G.terr[c]), 1), nm, round(p['o'][0]), round(p['o'][1])))
            # tree crowns through buildings: the crown core (60 % of the bounds, from 40 % of the height up) against a building's box
            if any(k in p['model'] for k in TREES) and '_roots' not in p['model']:      # roots are meant to grip the ruins
                ex = 0.3 * max(p['mhi'][0] - p['mlo'][0], p['mhi'][1] - p['mlo'][1]) * p['s'][0]; cz0 = zlo + 0.4 * h
                for b in bld:
                    if b['hi'][2] < cz0 + 10: continue
                    bx = np.array(b['poly'])
                    d = 0.0 if _inside(p['o'][0], p['o'][1], bx) else min(_seg_d(p['o'][0], p['o'][1], bx[k], bx[(k + 1) % 4]) for k in range(4))
                    if d < ex * 0.8: crown.append((short(p['model']), short(b['model']), round(p['o'][0]), round(p['o'][1]), round(d)))
            # non-solid dressing whose origin is inside a solid prop's hull box (not just touching)
            if not p['solid'] and h > 12 and 'vine_drape' not in nm:          # playtest 1: vine_drape lies on a wall top by design
                for b in sgrid.get((int(p['o'][0] // 256), int(p['o'][1] // 256)), ()):
                    if b is p or b['hi'][2] < p['o'][2] + 6 or b['lo'][2] > p['o'][2] + 0.5 * h: continue
                    if any(k in b['model'] for k in ('truss_span', 'camo_net', 'c123_fuselage', 'checkpoint', 'school', 'camp_hut', 'french_bunker', 'khmer', 'guard_tower')): continue
                    if 'ivy' in nm and 'trims_style' in b['model']: continue        # playtest 10: ivy through a carved frieze's openings; the temple's trims are solid now
                    if '_roots' in nm and 'root_wall' in b['model']: continue      # overhaul 3: roots grip the ruin wall by design (its fitted hulls now reach them)
                    # round 6B (R8): a pole set in the bag wall it stands in, a tagged 'pole' / 'offset' marker rooted in its host
                    if (any(k in nm for k in POLE_SET) and 'sandbag' in b['model']) or (R8_EXC and t == 'pole') or r8_tag(t, nm) == 'offset': continue
                    if not (b['lo'][0] < p['o'][0] < b['hi'][0] and b['lo'][1] < p['o'][1] < b['hi'][1]): continue
                    if _in_hull(sc, hull_idx, b['_n'], p['o'][0], p['o'][1], p['o'][2] + min(10.0, 0.4 * h)):
                        inside.append((nm, short(b['model']), round(p['o'][0]), round(p['o'][1]))); break
        buried.sort(reverse=True); floating.sort(reverse=True); hanging.sort(reverse=True)
        res['6'] = dict(buried=len(buried), floating=len(floating), in_water=len(inwater), crown_in_building=len(crown), dressing_inside_solid=len(inside),
                        hanging=len(hanging), buried_list=buried[:80], floating_list=floating[:80], in_water_list=inwater[:40], crown_list=crown[:40],
                        inside_list=inside[:60], hanging_list=hanging[:80])
        print('6 clipping: %d buried > 35 %%, %d floating > 6 u, %d with a corner over a drop (> %g u at %d %% corners), %d under water, %d tree crowns through '
              'buildings, %d dressing props inside solids' % (len(buried), len(floating), len(hanging), HANG_LIM, round(HANG_AT * 100), len(inwater), len(crown), len(inside)))
        for label, lst in (('buried', buried), ('floating', floating), ('corner over a drop', hanging), ('under water', inwater), ('crown', crown), ('inside', inside)):
            cnt = Counter(b[1] if label in ('buried', 'floating', 'under water', 'corner over a drop') else b[0] + ' in ' + b[1] for b in lst)
            if cnt: print('    %s: %s' % (label, ', '.join('%s x%d' % kv for kv in cnt.most_common(10))))
            for b in lst[:6 if not verbose else 30]: print('       ', b)
        if buried or floating or inwater or crown or inside or hanging: fails.append('clipping')

    # ---------------------------------------------------------------- 7 water
    if want(7):
        T = sc['tris']; wt = np.nonzero(sc['kinds'] == K_WATER)[0]
        # playtest 1: water is a closed volume now (the top in the water material, nodraw sides and bottom): only the top faces' edges
        # can show (where a top edge stands above the ground, the invisible side face under it leaves the sheet hanging)
        nw_ = np.cross(T[wt, 1] - T[wt, 0], T[wt, 2] - T[wt, 0]); wt = wt[nw_[:, 2] > 0.9 * np.maximum(np.linalg.norm(nw_, axis=1), 1e-12)]
        _wq = [np.array(q_, float) for q_ in (json.load(open(os.environ.get('MV_WORLD_SITES') or os.path.join(OUT, 'world_sites.json'))).get('weirs', [])
                                               if os.path.exists(os.environ.get('MV_WORLD_SITES') or os.path.join(OUT, 'world_sites.json')) else [])]
        def _in_weir(x_, y_, m_=24.0):
            for q_ in _wq:
                c_ = q_.mean(0); qq = c_ + (q_ - c_) * (1.0 + m_ / max(1.0, float(np.linalg.norm(q_ - c_, axis=1).min())))
                ins = True
                for i_ in range(4):
                    a_, b_ = qq[i_], qq[(i_ + 1) % 4]
                    if (b_[0] - a_[0]) * (y_ - a_[1]) - (b_[1] - a_[1]) * (x_ - a_[0]) < 0: ins = False; break
                if ins: return True
            return False
        edges = defaultdict(int); eg = {}
        for ti in wt:
            t = T[ti]
            for k in range(3):
                a = tuple(np.round(t[k], 1)); b = tuple(np.round(t[(k + 1) % 3], 1)); key = (min(a, b), max(a, b)); edges[key] += 1; eg[key] = sc['srcs'][ti]
        exposed = []; npts = 0
        for (a, b), n in edges.items():
            if n != 1: continue
            ln = math.hypot(b[0] - a[0], b[1] - a[1]); m = max(1, int(ln // 16))
            for s in range(m + 1):
                x = a[0] + (b[0] - a[0]) * s / m; y = a[1] + (b[1] - a[1]) * s / m; z = a[2]
                if not inplay(x, y) or abs(x) > L.MAP_X or abs(y) > L.MAP_Y: continue
                c = cell_of(x, y); npts += 1
                # the ground at the edge: the terrain mesh nearby (worst of the cell and its neighbours' lowest)
                if abs(x - L.FALL_X) < 40.0: continue           # the lip of the fall: the water wall hangs from it
                g = mesh_z(x, y) if G.terr[c] > -1e8 else -1e9
                # (overhaul 5 integration) the moat's stone weirs close a reach's end: the edge stands inside the weir block (its top is
                # 10 u over the higher level, up to 100 u over a low reach); a solid surface in the cell from the edge's height to 30 u
                # over it (in the moat, outside the ring: 160 u) hides it
                if g < z - 0.05 and 0 <= c < NC:
                    # (ov5 fix pass, review 5) the 160-u window only inside a weir's footprint (world_sites.json 'weirs', 24 u of margin):
                    # anywhere else, a steep cut bank within 160 u over the water would have hidden a real hanging sheet edge
                    up_ = 160.0 if _in_weir(x, y) else 30.0
                    if ((G.Z[:, c] >= z - 0.05) & (G.Z[:, c] <= z + up_)).any(): g = z
                if g < z - 0.05:
                    # another sheet at the same height continues past this edge (the river into the marsh): not an edge
                    cont = False
                    for d in (1, -1, NY, -NY, NY + 1, NY - 1, -NY + 1, -NY - 1):
                        cc = c + d
                        if 0 <= cc < NC:
                            mm = G.w_cell == cc
                            if mm.any() and (np.abs(G.w_z[mm] - z) < 2).any() and (G.w_src[mm] != eg[(a, b)]).any(): cont = True; break
                    if not cont: exposed.append((round(x), round(y), round(z, 1), round(float(z - g), 1)))
        # z-fight: cells covered by two different sheets (water tops) within 1.5 u of each other
        top_ = G.w_up
        o = np.lexsort((G.w_z[top_], G.w_cell[top_])); c = G.w_cell[top_][o]; z = G.w_z[top_][o]; s = G.w_src[top_][o]
        zf = (c[1:] == c[:-1]) & (np.abs(z[1:] - z[:-1]) < 1.5) & (s[1:] != s[:-1])
        # (overhaul 5 integration) two sheets that only share an edge are not a z-fight: the moat's per-face prisms meet on straight
        # lines that run through the 16-u cell centres, and the raster gave such a cell to both. A pair counts only if a point 3 u off the
        # centre (both ways) is inside both tops.
        tri_ = G.w_tri[top_][o]
        def _in(ti_, x_, y_):
            a_, b_, c_ = T[ti_][:, :2]
            d1 = (b_[0] - a_[0]) * (y_ - a_[1]) - (b_[1] - a_[1]) * (x_ - a_[0]); d2 = (c_[0] - b_[0]) * (y_ - b_[1]) - (c_[1] - b_[1]) * (x_ - b_[0])
            d3 = (a_[0] - c_[0]) * (y_ - c_[1]) - (a_[1] - c_[1]) * (x_ - c_[0])
            return (d1 >= 0 and d2 >= 0 and d3 >= 0) or (d1 <= 0 and d2 <= 0 and d3 <= 0)
        for k_ in np.nonzero(zf)[0]:
            cx_, cy_ = cell_xy(int(c[k_ + 1]))
            if not any(_in(tri_[k_], cx_ + ox_, cy_ + oy_) and _in(tri_[k_ + 1], cx_ + ox_, cy_ + oy_) for ox_, oy_ in ((3.1, 2.3), (-2.3, -3.1))): zf[k_] = False
        zcells = np.unique(c[1:][zf]); zcells = [cc for cc in zcells if G.terr[cc] < G.water[cc] - 0.5]
        deep = int(((G.water - G.terr > 60.0) & (G.terr > -1e8) & R.reshape(G.K, NC).any(0)).sum())
        # cluster the exposed points
        ex_cl = _cluster([(e[0], e[1]) for e in exposed], 200.0)
        res['7'] = dict(edge_points=npts, exposed_points=len(exposed), exposed_places=len(ex_cl), zfight_cells=len(zcells), deep_walkable_cells=deep,
                        exposed_list=[dict(x=round(cx), y=round(cy), n=n) for cx, cy, n in ex_cl[:40]], exposed_points_list=exposed[:60], zfight_list=[[round(v) for v in cell_xy(cc)] for cc in zcells[:20]])
        print('7 water: %d sheet edge points, %d above the ground in %d places; %d cells where two sheets overlap at one height above the ground; %d walkable cells deeper than 60 u'
              % (npts, len(exposed), len(ex_cl), len(zcells), deep))
        for cx, cy, n in ex_cl[:10]: print('    exposed edge near (%d, %d): %d points' % (cx, cy, n))
        for cc in zcells[:6]: print('    z-fight at', [round(v) for v in cell_xy(cc)])
        if exposed or zcells: fails.append('water')

    # ---------------------------------------------------------------- 8 terrain
    if want(8):
        tz = lambda x, y: float(G.terr[cell_of(x, y)]) if 0 <= cell_of(x, y) < NC else -1e9
        road = []; worst_s = 0.0; worst_x = 0.0; steep = []; cross = []; gul = []
        # (gen 10 check) mv_perimeter's T screen crib cores and T wall berms are on TER.BLEND_VALLEY (gen 10 Z1), so they read as terrain
        # here, and the T screen is closed across both gate cones on purpose (layout_perim.gate_cones: roads 1 and 6 run into it). Road
        # samples on a T screen piece or at a palisade gate's jambs are listed (perim_road), not failed
        _pj = os.path.join(OUT, 'perimeter.json'); _perim = []
        if os.path.exists(_pj):
            _PB = json.load(open(_pj))
            _perim = [(q['a'], q['b'], q.get('t', 30.0) / 2.0 + 16.0) for q in _PB.get('pieces', []) if q.get('kind') == 'T screen']
            _perim += [(g_['p'], g_['p'], g_.get('w', 160.0) / 2.0 + 40.0) for g_ in _PB.get('gates', [])]
        _on_perim = lambda *ps: any(_seg_d(q_[0], q_[1], a_, b_) < r_ for q_ in ps for a_, b_, r_ in _perim)
        perim_road = []
        for k, (hw, pts) in enumerate(L.ROADS):
            Pp = np.array(pts, float); seg = np.linalg.norm(np.diff(Pp, axis=0), axis=1)
            for a, b, d in zip(Pp[:-1], Pp[1:], seg):
                u = (b - a) / d; nr = np.array([-u[1], u[0]])
                for s in np.arange(0.0, d - 48.0, 32.0):
                    p = a + u * s; q = p + u * 64.0
                    for off in (0.0, hw * 0.5, -hw * 0.5):
                        z0 = tz(*(p + nr * off)); z1 = tz(*(q + nr * off))
                        if z0 < -1e8 or z1 < -1e8: continue
                        sl = math.degrees(math.atan(abs(z1 - z0) / 64.0))
                        if sl > worst_s: worst_s = sl
                        if sl >= 20.0:
                            if _on_perim(p + nr * off, q + nr * off): perim_road.append(('slope', k, round(p[0]), round(p[1]), round(sl, 1)))
                            else: steep.append((k, round(p[0]), round(p[1]), round(sl, 1)))
                    zl = tz(*(p + nr * hw * 0.8)); zr = tz(*(p - nr * hw * 0.8)); zc = tz(*p)
                    if min(zl, zr, zc) > -1e8:
                        cf = max(abs(zl - zc), abs(zr - zc))
                        worst_x = max(worst_x, cf)
                        if cf > 14.0:
                            if _on_perim(p, p + nr * hw * 0.8, p - nr * hw * 0.8): perim_road.append(('cross', k, round(p[0]), round(p[1]), round(cf, 1)))
                            else: cross.append((k, round(p[0]), round(p[1]), round(cf, 1)))
                        dt = float(abs(L.detail(np.array([p[0]]), np.array([p[1]]))[0]))
                        if dt > 1.0: gul.append((k, round(p[0]), round(p[1]), round(dt, 1)))
        # bridge: the foot of each ramp against the ground, the head against the deck
        bx, by_ = L.BRIDGE_X, L.BRIDGE_Y; half = L.BRIDGE_LEN / 2; bridge = {}
        for s, nm in ((-1, 'south'), (1, 'north')):
            yo = by_ + s * (half + L.BRIDGE_RAMP)
            dz = []
            for x in np.arange(bx - 72, bx + 73, 16.0):
                wedge = G.top(x, yo - s * 10.0); gr = tz(x, yo + s * 14.0)
                dz.append(wedge - gr)
            # deck joint: deck surface each side of the span end
            jd = [abs(G.top(x, by_ + s * (half - 10.0)) - G.top(x, by_ + s * (half + 10.0))) for x in (bx - 40, bx, bx + 40)]
            bridge[nm] = dict(foot_step_max=round(float(np.max(np.abs(dz))), 1), foot_step=[round(float(v), 1) for v in dz], deck_joint=round(float(max(jd)), 1))
        # ground through walk-in floors
        poke = []
        for p in props:
            f = FLOORS.get(short(p['model']))
            if f is None: continue
            c_, s_ = math.cos(math.radians(p['yaw'])), math.sin(math.radians(p['yaw']))
            worst = -1e9
            for lx in np.linspace(f[0] + 6, f[2] - 6, 9):
                for ly in np.linspace(f[1] + 6, f[3] - 6, 9):
                    x = p['o'][0] + c_ * lx - s_ * ly; y = p['o'][1] + s_ * lx + c_ * ly
                    cc = cell_of(x, y); zs = G.Z[:, cc]; kd = G.kind[:, cc]
                    tw = zs[np.isfinite(zs) & ((kd == K_TERRAIN) | (kd == K_WORLD))]
                    tw = tw[tw < p['o'][2] + f[4] + 200.0]
                    if len(tw): worst = max(worst, float(tw.max()) - (p['o'][2] + f[4]))
            if worst > 0.5: poke.append((round(worst, 1), short(p['model']), round(p['o'][0]), round(p['o'][1])))
        # terrain holes: cells inside the terrain's extent with no terrain surface; each needs a floor (world or hull) under it
        tm = (G.terr > -1e8).reshape(NX, NY)
        from scipy import ndimage
        hole = ~tm & ndimage.binary_fill_holes(tm)
        hole_cells = np.nonzero(hole.ravel())[0]
        open_gap = []
        kcut = np.zeros(NC, bool)
        for (kx, ky, r, hh, ks) in L.KARST:
            for cc in hole_cells:
                x, y = cell_xy(cc)
                if math.hypot(x - kx, y - ky) < r: kcut[cc] = True
        for cc in hole_cells:
            if kcut[cc]: continue
            zs = G.Z[:, cc]; kd = G.kind[:, cc]
            if not (np.isfinite(zs) & ((kd == K_WORLD) | (kd == K_HULL))).any(): open_gap.append(cc)
        # overhaul 1: the centre of a cell can fall on a near-vertical face (an 8-u step where the tunnel field's ground-collapsed column
        # meets a field column at a mouth's lip): no up-facing surface there, but the ray goes into the earth, not the void. A cell is
        # an uncovered hole only when its four quarter points (+-4 u) have no up-facing world / hull face either.
        if open_gap:
            Tq = sc['tris']; kq = np.asarray(sc['kinds']); cq = Tq.mean(1)
            nq = np.cross(Tq[:, 1] - Tq[:, 0], Tq[:, 2] - Tq[:, 0])
            def _up_at(px, py, near_):
                for i in near_:
                    a_, b_, c_ = Tq[i][:, :2]; v0 = b_ - a_; v1 = c_ - a_; v2 = np.array([px, py]) - a_
                    d_ = v0[0] * v1[1] - v0[1] * v1[0]
                    if abs(d_) < 1e-9: continue
                    u_ = (v2[0] * v1[1] - v2[1] * v1[0]) / d_; w_ = (v0[0] * v2[1] - v0[1] * v2[0]) / d_
                    if u_ >= -1e-6 and w_ >= -1e-6 and u_ + w_ <= 1 + 1e-6: return True
                return False
            keep_ = []
            for cc in open_gap:
                x, y = cell_xy(cc)
                near_ = np.nonzero((np.abs(cq[:, 0] - x) < 64) & (np.abs(cq[:, 1] - y) < 64) & ((kq == K_WORLD) | (kq == K_HULL)) &
                                   (nq[:, 2] > 0.05 * np.linalg.norm(nq, axis=1)))[0]
                if not any(_up_at(x + dx, y + dy, near_) for dx in (-4.0, 4.0) for dy in (-4.0, 4.0)): keep_.append(cc)
            open_gap = keep_
        gap_cl = _cluster([cell_xy(cc) for cc in open_gap], 100.0)
        res['8'] = dict(road_max_slope=round(worst_s, 1), road_steep=len(steep), road_cross_fall_max=round(worst_x, 1), road_cross=len(cross), road_detail=len(gul), bridge=bridge,
                        floor_poke=poke, hole_cells=int(len(hole_cells) - kcut.sum()), hole_uncovered=len(open_gap),
                        steep_list=steep[:40], cross_list=cross[:40], perim_road=perim_road[:40], hole_gap_list=[dict(x=round(a), y=round(b), n=n) for a, b, n in gap_cl[:20]])
        print('8 terrain: roads max slope %.1f deg (%d samples >= 20), max cross fall %.1f u (%d > 14), %d road samples with erosion detail; bridge foot step S %.1f N %.1f, deck joint S %.1f N %.1f; '
              'ground through %d walk-in floors; %d hole cells, %d with nothing under them'
              % (worst_s, len(steep), worst_x, len(cross), len(gul), bridge['south']['foot_step_max'], bridge['north']['foot_step_max'], bridge['south']['deck_joint'], bridge['north']['deck_joint'],
                 len(poke), res['8']['hole_cells'], len(open_gap)))
        for s_ in _cluster([(s[1], s[2]) for s in steep], 250.0)[:8]: print('    steep road near (%d, %d): %d samples' % s_)
        if perim_road: print('    road samples on a T screen piece / at a gate (listed, not failed): %d, worst %s' % (len(perim_road), max(perim_road, key=lambda t: t[-1])))
        for s_ in _cluster([(s[1], s[2]) for s in cross], 250.0)[:8]: print('    road cross fall near (%d, %d): %d samples' % s_)
        for p in poke[:10]: print('    ground %.1f u through the floor of %s at (%d, %d)' % p)
        for a, b, n in gap_cl[:8]: print('    uncovered hole near (%d, %d): %d cells' % (a, b, n))
        if steep or gul or poke or open_gap or max(bridge['south']['foot_step_max'], bridge['north']['foot_step_max']) > 4.0 or max(bridge['south']['deck_joint'], bridge['north']['deck_joint']) > 4.0:
            fails.append('terrain')
        if cross: warn.append('%d road samples with a cross fall over 14 u' % len(cross))

    # ---------------------------------------------------------------- 9 nav markup
    if want(9):
        seeds = [b for b in sc['navboxes'] if b[0] == 'WALKABLESEED']; nonav = [b for b in sc['navboxes'] if b[0] == 'NONAV']
        bad_seed = []
        for prop, name, b in seeds:
            if b[2] < L.LOBBY_Z + 1500: continue
            ids = G.nodes_near((b[0] + b[3]) / 2, (b[1] + b[4]) / 2, b[2] - 2.0, 30.0, 16.0)
            if not any(R[i] for i in ids): bad_seed.append((name, [round(v) for v in b[:3]]))
        pts = []
        for k, (hw, rp) in enumerate(L.ROADS):
            Pp = np.array(rp, float)
            for a, b in zip(Pp[:-1], Pp[1:]):
                n = max(1, int(np.linalg.norm(b - a) // 32))
                for s in range(n + 1):
                    p = a + (b - a) * s / n; pts.append(('road %d' % k, p[0], p[1], G.top(p[0], p[1]) if abs(p[0]) < 1 and False else float(G.terr[cell_of(p[0], p[1])])))
        for e in ents:
            if re.fullmatch(r'mv_(flag|kit|rack|board|boardseat|mountseat|pad|tunnel|flagspawn|spawn|aid)_.+', e['name']) and e['cls'] in ('info_target', 'info_teleport_destination'):
                pts.append((e['name'], e['o'][0], e['o'][1], e['o'][2] - 8.0))
        for y in np.arange(L.BRIDGE_Y - L.BRIDGE_LEN / 2 - L.BRIDGE_RAMP + 16, L.BRIDGE_Y + L.BRIDGE_LEN / 2 + L.BRIDGE_RAMP, 32.0):
            pts.append(('bridge', L.BRIDGE_X, float(y), G.top(L.BRIDGE_X, float(y))))
        import mv_entities as ME
        for (x0_, y0_, x1_, y1_, zt) in json.load(open(os.path.join(OUT, 'world_sites.json'))).get('surfaces', []):
            # pass 3: a walk-on surface outside the places bots use (the shelf behind the waterfall) is NONAV by design
            if not ME.nav_play_mask(np.array([(x0_ + x1_) / 2]), np.array([(y0_ + y1_) / 2]))[0]: continue
            for x in np.arange(x0_ + 24, x1_, 96.0):
                for y in np.arange(y0_ + 24, y1_, 96.0): pts.append(('surface', float(x), float(y), zt))
        covered = []
        for (nm, x, y, z) in pts:
            for prop, name, b in nonav:
                if b[0] < x < b[3] and b[1] < y < b[4] and b[2] < z + 36.0 and b[5] > z: covered.append((nm, round(x), round(y), name)); break
        cc = Counter(c[0] for c in covered)
        res['9'] = dict(seeds=len(seeds), bad_seeds=bad_seed, nonav=len(nonav), covered=len(covered), covered_by=dict(cc.most_common(20)))
        print('9 nav: %d seeds, %d not on walkable ground; %d NONAV boxes cover %d road / station points%s' % (len(seeds), len(bad_seed), len(nonav), len(covered),
              ' (boxes from the nav plan, not the vmap)' if nav_plan else ''))
        for b in bad_seed[:8]: print('    seed', b)
        for c in covered[:10]: print('    NONAV over', c)
        if bad_seed or covered: fails.append('nav')
        # pass 3: the nav the compile would make (estimate), every station on it, every flag reachable by bots from both bases
        ne = nav_estimate(G, sc, ents, boxes=[b for p, n, b in nonav], seeds=[b for p, n, b in seeds if b[2] > L.LOBBY_Z + 1500])
        nav = ne['nav']
        print('    nav estimate: %d walk cells of 16 u (%d m2) flooded from %d seeds + the base spawns, %d without the NONAV boxes; ~%s nav areas '
              '(linear in cells, calibrated on the pass 4 compile: %d cells = %d areas)' % (ne['cells'], ne['area_m2'], ne['seeds'], ne['unmarked_cells'],
              ne['areas'], NAV_CAL['cells'], NAV_CAL['areas']))
        need = []
        for e in ents:
            n_ = e['name']
            if not (re.fullmatch(r'mv_(flag|kit|rack|boardseat|mountseat|tunnel|flagspawn|spawn|aid)_.+', n_) and e['cls'] in ('info_target', 'info_teleport_destination')): continue
            kit = re.match(r'mv_(kit|rack|flag)_', n_) and not n_.startswith('mv_flagspawn')
            ids = G.nodes_near(e['o'][0], e['o'][1], e['o'][2] - (30.0 if kit else 8.0), 72.0 if kit else 48.0, 60.0 if kit else 40.0)
            if not any(nav[i] for i in ids): need.append(n_)
        for (n_, x, y, z) in interior_spots(sc):                # (overhaul 3 fix pass) every walk-in room on the nav
            if any(nav[i] for i in G.nodes_near(x, y, z, 40.0, 30.0)): continue
            # a room only the precise flood enters (check 1: the 16-u grid is too coarse for a diagonal door) is on the nav when no NONAV
            # box covers it (CS2's generator walks a real hull, not this grid)
            # (round 6B review; MV_CP_NAV_PRECISE=0: as gen 8) run without check 1 (--only 9) there is no verdict yet: take check 1's own
            # (a room the main walk graph misses but the precise flood walks out of), so --only 9 lists what the full run lists
            if not hasattr(G, 'precise_rooms') and os.environ.get('MV_CP_NAV_PRECISE', '1') != '0' and not any(G.R[i] for i in G.nodes_near(x, y, z, 40.0, 30.0)):
                if precise(sc, float(x), float(y), float(z) + 8.0, None, lambda px, py, pz: any(G.R[i] for i in G.nodes_near(px, py, pz, 12.0, 20.0)))['walk']:
                    G.precise_rooms_9 = getattr(G, 'precise_rooms_9', set()) | {n_}
            if n_ in getattr(G, 'precise_rooms', getattr(G, 'precise_rooms_9', set())) and not any(b[0] < x < b[3] and b[1] < y < b[4] and b[2] < z + 36.0 and b[5] > z for _, _, b in nonav): continue
            need.append(n_)
        wp_off = [w[0] for w in json.load(open(os.path.join(OUT, 'world_sites.json'))).get('waypoints', []) if not any(nav[i] for i in G.nodes_near(w[1], w[2], w[3], 60.0, 30.0))]
        # bot routes: the nav graph (directed walk graph inside the nav) from each base's spawn ring to each flag and back
        from scipy.sparse import csgraph as _cg
        from scipy import sparse as _sp
        Wn = ne['Wn'].tocoo(); ca = Wn.row % NC; cb = Wn.col % NC
        Gn = _sp.csr_matrix((CELL * np.hypot(ca // NY - cb // NY, ca % NY - cb % NY) + 0.01, (Wn.row, Wn.col)), shape=Wn.shape)
        sp_ = {tg: sorted(set(i for e in ents if re.fullmatch(r'mv_spawn_%s_\d+' % tg, e['name']) for i in node_ids(e) if nav[i])) for tg in ('ct', 't')}
        broute = {}; lost = []; detour = []
        for tg in ('ct', 't'):
            if not sp_[tg]: lost.append('%s spawns have no nav' % tg); continue
            dd = _cg.dijkstra(Gn, indices=sp_[tg], min_only=True); back = reach(ne['Wn'], sp_[tg], reverse=True)
            for l in 'abcde':
                e = by.get('mv_flag_' + l)
                if e is None: continue
                ids = [i for i in G.nodes_near(e['o'][0], e['o'][1], e['o'][2] - 8.0, 120.0, 80.0) if nav[i]]
                d_ = min((dd[i] for i in ids), default=np.inf)
                broute.setdefault(l, {})[tg] = round(float(d_)) if np.isfinite(d_) else None
                if not np.isfinite(d_): lost.append('%s -> %s' % (tg, l.upper()))
                elif not any(back[i] for i in ids): lost.append('%s -> %s (no way back)' % (tg, l.upper()))
                walk_ = res.get('1b', {}).get('routes', {}).get(l, {}).get(tg)
                if walk_ and np.isfinite(d_) and d_ > NAV_DETOUR * walk_: detour.append('%s -> %s nav %d vs walk %d' % (tg, l.upper(), d_, walk_))
        res['9'].update(nav_cells=ne['cells'], nav_m2=ne['area_m2'], nav_areas_est=ne['areas'], unmarked_cells=ne['unmarked_cells'], stations_off_nav=need,
                        waypoints_off_nav=wp_off, bot_routes=broute, bot_routes_lost=lost, bot_detours=detour, nav_plan=bool(nav_plan))
        print('    bot routes on the nav (base spawns -> flag, CT / T): ' + ', '.join('%s %s / %s' % (l.upper(), v.get('ct'), v.get('t')) for l, v in broute.items()))
        print('    stations off the nav: %d%s; waypoints off the nav: %s' % (len(need), (' ' + ', '.join(need[:12])) if need else '', ', '.join(wp_off) or 'none'))
        for x_ in lost: print('    bots cannot route', x_)
        if need or lost: fails.append('nav')
        if detour: warn.append('bot nav detours over %.2f x the walking route: %s' % (NAV_DETOUR, '; '.join(detour)))
        N_ = nav_like(sc, [b for p, n, b in nonav]); sm_ = np.zeros(len(N_['main']), bool)
        for v_ in N_['slots']: sm_[v_] = True
        slots_ = node_patches(N_['G'], sm_); traps_ = node_patches(N_['G'], N_['trap'], 12); ways_ = clip_ways(N_, G)
        res['9'].update(slots=slots_, nav_traps=traps_, clip_ways=ways_)
        print('    as the generator makes it (through player clip, no link over a slot): %d slots across a floor, %d patches of 12+ cells entered and not left, %d ways shut by a player clip alone' % (len(slots_), len(traps_), len(ways_)))
        for q_ in slots_[:12]: print('    slot in the floor:', *q_)
        for q_ in traps_[:12]: print('    bots get in, not out:', *q_)
        if any(q_[0] >= 4 for q_ in slots_): fails.append('nav')
        if traps_: warn.append('nav: %d patches bots can enter and not leave (model)' % len(traps_))
        if ne['areas'] and ne['areas'] > NAV_TARGET: warn.append('nav estimate ~%d areas (target under %d)' % (ne['areas'], NAV_TARGET))

    # ---------------------------------------------------------------- 10 spawn hull clearance
    if want(10):
        # playtest 1 (12 Nov 2026): a T spawn stood in a rocket pit's berm clip; check 1 joins a spawn to any walk node within 40 u, so
        # a point whose own hull is inside a wall still passed. Every teleport destination the script uses (base and flag spawns, the
        # tunnel portals, board and mount seats) gets a standing player hull: 32 x 32 from 0.5 u over the teleport origin (the feet,
        # 8 u over the surface) to 72 u, tested triangle by triangle against the terrain mesh, world meshes, player clips, solid props'
        # physics hulls and tree trunks
        T_ = sc['tris']; K_ = sc['kinds']; S_ = sc['srcs']; tmin = T_.min(1); tmax = T_.max(1)
        kname = {K_TERRAIN: 'terrain', K_WORLD: 'world', K_CLIP: 'clip', K_HULL: 'hull', K_TRUNK: 'trunk'}
        stuck = []; n_pts = 0
        for e in ents:
            # (overhaul 4 integration: the gun sight seats, mv_gunseat_<t|ct>_<k>, too: a soldier is put there at the sight)
            if not (re.fullmatch(r'mv_(spawn|flagspawn|tunnel|boardseat|mountseat|gunseat)_.+', e['name']) and e['cls'] == 'info_teleport_destination'): continue
            n_pts += 1
            x, y, z = e['o']
            lo = np.array([x - 16.0, y - 16.0, z + 0.5]); hi = np.array([x + 16.0, y + 16.0, z + 72.0])
            cand = np.nonzero((tmax >= lo).all(1) & (tmin <= hi).all(1) & (K_ != K_WATER))[0]
            hit = cand[tri_box(T_[cand], lo, hi)] if len(cand) else cand
            what = set()
            for i in hit:
                s_ = int(S_[i])
                what.add(short(props[s_]['model']) if s_ >= 0 else '%s %s' % (kname.get(int(K_[i]), '?'), sc['meshes'][-1 - s_]['mat'].split('/')[-1][:-5]))
            for (tx, ty, z0, z1, r, pi) in sc['trunks']:
                if z0 < hi[2] and z1 > lo[2] and math.hypot(max(abs(tx - x) - 16.0, 0.0), max(abs(ty - y) - 16.0, 0.0)) < r: what.add('trunk ' + short(props[pi]['model']))
            if what: stuck.append((e['name'], [round(v) for v in e['o']], sorted(what)))
        res['10'] = dict(points=n_pts, stuck=stuck)
        print('10 spawn hull: %d teleport destinations, %d with a 32 x 32 x 72 player hull touching something solid' % (n_pts, len(stuck)))
        for s_ in stuck[:20]: print('    %s at %s: %s' % (s_[0], s_[1], ', '.join(s_[2])))
        if stuck: fails.append('spawn hull')

    # ---------------------------------------------------------------- 12 building collision (overhaul 2)
    if want(12):
        t12 = time.time()
        r12 = building_collision(sc, FOCUS)
        pmods = r12['per_model']
        hulls = sorted(((v['hull_gap'], k, v) for k, v in pmods.items() if v['hull_gap'] > COLL_GAP), key=lambda q: -q[0])
        clips = sorted(((v['clip_gap'], k, v) for k, v in pmods.items() if v['clip_gap'] > COLL_GAP), key=lambda q: -q[0])
        print('12 building collision: %d props (%d models); invisible walls (collision > %.0f u from anything drawn at z +12/+36/+60): model hulls on %d '
              'models, world clips on %d; sham doors %d; snags %d  (%.0f s)' % (r12['props'], len(pmods), COLL_GAP, len(hulls), len(clips), len(r12['doors']),
                                                                         len(r12['snags']), time.time() - t12))
        for g_, k, v in hulls[:14]: print('   hull %-16s n %3d  worst %5.1f u at %s, %5.0f u of wall' % (k, v['n'], g_, v['at'], v['hull_len']))
        for g_, k, v in clips[:10]: print('   CLIP %-16s n %3d  worst %5.1f u at %s, %5.0f u of wall' % (k, v['n'], g_, v['at'], v['clip_len']))
        dm = Counter(d_['model'] for d_ in r12['doors'])
        if dm: print('   sham doors (a player box cannot walk in): ' + ', '.join('%s %d' % kv for kv in sorted(dm.items())))
        sm = Counter(s_['model'] for s_ in r12['snags'])
        if sm: print('   snags (a gap under 32 u beside it, 32+ u long): ' + ', '.join('%s %d' % kv for kv in sorted(sm.items(), key=lambda kv: -kv[1])[:12]))
        for s_ in r12['snags'][:8]: print('     snag beside %s at %s, %d u' % (s_['model'], s_['at'], s_['len']))
        if FOCUS is not None:
            print('   buildings within %.0f u of (%.0f, %.0f):' % (FOCUS[2], FOCUS[0], FOCUS[1]))
            for pp in sorted(r12.get('per_prop', []), key=lambda q: (q['model'], q['at'])):
                print('     %-16s at %-20s yaw %4d  hull off drawn %5.1f u  clip %5.1f u  door %-7s  snags %d' % (pp['model'], pp['at'], pp['yaw'], pp['hull_gap'], pp['clip_gap'], pp['door'] or '-', pp['snags']))
        r12['phantom_hull'] = dict(r12['phantom_hull']); r12['phantom_clip'] = dict(r12['phantom_clip'])
        res['12'] = r12
        # fails on what the map generator owns: a player clip standing more than COLL_GAP + 2 u off a drawn surface at body height. Model hull
        # problems, sham doors and snags are listed (requests for the model track / the next placement pass)
        if any(w['kind'] == 'clip' for w in r12['worst']): fails.append('12 building collision (world clips)')
        # collision track (16 Dec 2026): a walk-in building whose doorway or room a player box cannot walk through, and a model with
        # FITTED hulls (tools/hull_fit.py) standing more than COLL_FAIL u off anything drawn at a body height, fail: they cannot come
        # back silently
        for d_ in r12['doors']: print('   SHAM DOOR %s at %s: %d of %d steps blocked, first %s' % (d_['model'], d_['prop'], d_['blocked'], d_['of'], d_.get('first_blocked')))
        if r12['doors']: fails.append('12 sham doors')
        # (fix pass) head-height obstacles and player-clip ceilings inside the walk-in rooms; drawn open-door plates on a solid prop
        for h_ in r12.get('head', []): print('   HEAD-HEIGHT OBSTACLE in %s at %s: %d standing spots blocked over %d u only, first %s' % (h_['model'], h_['prop'], h_['spots'], HEAD_BAND, h_['at']))
        for h_ in r12.get('ceiling', []): print('   CLIP CEILING in %s at %s: %d spots under a jump height (%d u), first %s' % (h_['model'], h_['prop'], h_['spots'], JUMP_HEAD, h_['at']))
        for h_ in r12.get('plates', []): print('   SHAM DOOR PLATE on %s (%d u2 of drawn open doorway at walk height)' % (h_['model'], h_['area']))
        ints_ = [q for q in r12.get('per_prop', []) if 'head_obstacles' in q]
        print('   rooms swept: %d (head-height obstacles over %d spots: %d rooms; clip ceilings: %d); drawn open-door plates: %d models'
              % (len(ints_), HEAD_TOL, len(r12.get('head', [])), len(r12.get('ceiling', [])), len(r12.get('plates', []))))
        if r12.get('head') or r12.get('ceiling') or r12.get('plates'): fails.append('12 rooms (head height / clip ceiling / door plates)')
        try:
            import mv_mesh_audit
            fits = {k.split('/')[-1] for k in mv_mesh_audit.fitted_models()}
        except Exception: fits = set()
        try:
            import hull_fit
            known = {k: v[0] for k, v in hull_fit.KNOWN_RESIDUAL.items()}     # residuals kept on purpose, each with its reason there
        except Exception: known = {}
        fb = [(k, v['hull_gap'], v['at']) for k, v in pmods.items() if k in fits and v['hull_gap'] > max(COLL_FAIL, known.get(k, 0.0))]
        for k, g_, at in fb: print('   FITTED HULL OFF %s: %.1f u from anything drawn at %s' % (k, g_, at))
        r12['fitted_over'] = fb
        if fb: fails.append('12 fitted hulls off the drawn mesh')
    # ---------------------------------------------------------------- 11 tunnel hull sweep
    if want(11):
        r11 = tunnel_sweep(sc)
        res['11'] = r11
        print('11 tunnel hull: %d samples on %d galleries (%d under a roof); worst clearance %.1f u (want >= %.0f), steepest centre floor %.1f deg '
              '(want <= %.0f), steepest footprint face %.1f deg' % (r11['samples'], r11['galleries'], r11['roofed'], r11['min_clear'], TUN_CLEAR,
                                                                    r11['max_slope'], TUN_SLOPE, r11['max_slope_fp']))
        for g in r11['per_gallery']:
            print('    gallery %d (%d u): clearance min %.1f at s %d (%s), centre slope max %.1f at s %d (%s)' % (
                g['g'], g['len'], g['min_clear'], g['s_clear'], g['at_clear'], g['max_slope'], g['s_slope'], g['at_slope']))
        for b in r11['bad'][:24]: print('    FAIL gallery %d s %d at (%d, %d, %d): %s' % (b['g'], b['s'], b['x'], b['y'], b['z'], b['why']))
        if len(r11['bad']) > 24: print('    ... %d more' % (len(r11['bad']) - 24))
        if r11['bad']: fails.append('tunnel hull')
        print('    %d samples with a face over %.1f deg under the hull, %d of them a ramp rising over the %.0f-u step' % (
            r11['steep_fp'], STANDABLE, len(r11['steep_ramps']), STEP))
        if r11['max_slope_fp'] > STANDABLE: warn.append('tunnel: a floor face under a standing hull is %.1f deg (over the 45.6-deg standable limit) at %s' % (
            r11['max_slope_fp'], r11['at_slope_fp']))

    res['fails'] = fails; res['warnings'] = warn
    for w in warn: print('WARNING ' + w)
    json.dump(res, open(out_json or os.path.join(OUT, 'check_play.json'), 'w'), indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o))
    print('RESULT: %s  (%.0f s)' % ('clean (%d checks)' % (14 if only is None else len(only)) if not fails else 'FAILED: ' + ', '.join(fails), time.time() - t0))
    return 1 if fails else 0


# ================================================================ checks 13 / 14 (overhaul 6 W2)
COVER_H = 48.0          # cover: a solid (world mesh, prop hull, trunk) this far over the walkable ground beside it
COVER_R = 256.0         # the rule (OVERHAUL_6 W2.4): from any point of an open section, cover within this
COVER_P98 = {'flags': 256.0, 'paddies': 256.0, 'banks': 256.0, 'fields': 256.0}     # fail over these (p98 of the zone's walkable cells)
# (W2 fix pass, review W2-R6) the rule is "from any point": p98 alone let the worst 2 % break it (fields max 400 u, 2.76 % of cells over
# 256). Now also a fail when more than COVER_OVER of a zone's cells are over COVER_R, and a warning naming the worst spot whenever any is
# The plan's open sections (flags, paddies, banks) may have 1 % of their cells over COVER_R; 'fields' (the rest of the ring, slopes and
# jungle edges included, not in the plan's rule) 2 %
COVER_OVER = {'flags': 0.01, 'paddies': 0.01, 'banks': 0.01, 'fields': 0.02}
LANE_LEN, LANE_BIN, LANE_MAX = 2500.0, 5, 6000.0
LANE_TARGET = {'ct_base': 10, 't_base': 10, 'flag': 8}   # open bins (of 72) per group; 'flag' for each of the five flag spawn groups


def _foot(G, R):
    """per cell: the highest reachable walking surface (-inf where none)"""
    Rk = R.reshape(G.K, NC)
    z = np.where(Rk, G.Z, -np.inf)
    return z.max(0)


def _zones(X, Y):
    fl = np.zeros(X.shape, bool)
    for _, _, (fx, fy) in L.FLAGS: fl |= np.hypot(X - fx, Y - fy) < 900.0
    pd = L.in_paddies(X, Y) & ~fl
    wd = L.water_dist(X, Y)
    bk = (wd > L.RIVER_HW) & (wd < 700.0) & ~fl & ~pd
    base = (np.hypot(X - L.CT_BASE[0], Y - L.CT_BASE[1]) < L.CT_PLATEAU_R) | (np.hypot(X - L.T_BASE[0], Y - L.T_BASE[1]) < L.T_PLATEAU_R)
    fd = ~fl & ~pd & ~bk & ~base
    return dict(flags=fl, paddies=pd, banks=bk, fields=fd)


def cover_radius(G, SG, R):
    """13: per zone, how far a walkable land cell is from the nearest cover (EDT on the 16-u grid). Water a player swims in, roads
    and the base plateaus are counted only where they fall in a zone (roads are part of the open ground they cross)."""
    from scipy import ndimage
    foot = _foot(G, R)
    hard = SG.hard.ravel()
    # the ground beside: the lowest walkable surface in the 5 x 5 cells round each cell (terrain where none)
    fg = np.where(np.isfinite(foot), foot, np.where(G.terr > -1e8, G.terr, np.inf)).reshape(NX, NY)
    low = ndimage.minimum_filter(fg, size=5, mode='nearest').ravel()
    cover = (hard - low >= COVER_H) & np.isfinite(low) & (hard > np.where(G.terr > -1e8, G.terr, -1e9) + 8.0)
    dist = ndimage.distance_transform_edt(~cover.reshape(NX, NY)) * CELL
    cx = X0 + (np.arange(NX) + 0.5) * CELL; cy = Y0 + (np.arange(NY) + 0.5) * CELL
    XX, YY = np.meshgrid(cx, cy, indexing='ij')
    land = np.isfinite(foot).reshape(NX, NY) & (np.maximum(G.water, -1e9).reshape(NX, NY) < foot.reshape(NX, NY) + SWIM)
    land &= L.in_ring(XX, YY, 160.0)
    out = {}
    for z_, m in _zones(XX, YY).items():
        m = m & land
        if not m.any(): continue
        d = dist[m]; i = int(np.argmax(d))
        p98 = float(np.percentile(d, 98))
        out[z_] = dict(cells=int(m.sum()), max=int(d.max()), at=(int(XX[m][i]), int(YY[m][i])), p98=int(p98), over=round(float((d > COVER_R).mean()), 4),
                       fail=bool(p98 > COVER_P98[z_] or float((d > COVER_R).mean()) > COVER_OVER[z_]))
    np.save(os.path.join(OUT, 'cover_dist.npy'), np.where(land, dist, -1).astype(np.float32))
    return dict(cover_h=COVER_H, rule=COVER_R, zones=out)


def sniper_lanes(G, SG, R, ents):
    """14: for each spawn group (the two base spawn rings, the five flag spawn groups), the 5-degree bins in which some walkable ground
    LANE_LEN..LANE_MAX u away (a standing player, 64 u over his feet) is in line of sight of some spawn point at eye height"""
    foot = _foot(G, R)
    groups = {'ct_base': [e for e in ents if re.fullmatch(r'mv_spawn_ct_\d+', e['name'])], 't_base': [e for e in ents if re.fullmatch(r'mv_spawn_t_\d+', e['name'])]}
    for l in 'abcde': groups['flag_' + l] = [e for e in ents if re.fullmatch(r'mv_flagspawn_%s_\d+' % l, e['name'])]
    az = np.radians(np.arange(0, 360, LANE_BIN) + LANE_BIN / 2.0); ds = np.arange(LANE_LEN, LANE_MAX + 1, 64.0)
    out = {}
    for g_, es in groups.items():
        if not es: continue
        E = np.array([(e['o'][0], e['o'][1], e['o'][2] - 8.0 + 64.0) for e in es])
        hard = np.zeros(len(az), bool); soft = np.zeros(len(az), bool); longest = 0.0
        for e in E:
            tx = e[0] + np.cos(az)[:, None] * ds[None]; ty = e[1] + np.sin(az)[:, None] * ds[None]
            i = ((tx - X0) // CELL).astype(np.int64); j = ((ty - Y0) // CELL).astype(np.int64)
            ok = (i >= 0) & (i < NX) & (j >= 0) & (j < NY)
            c = np.where(ok, i * NY + j, 0); fz = np.where(ok, foot[c], -np.inf)
            ok &= np.isfinite(fz) & L.in_ring(tx, ty, 160.0)
            ai, di = np.nonzero(ok)
            if not len(ai): continue
            T_ = np.c_[tx[ai, di], ty[ai, di], fz[ai, di] + 64.0]; A_ = np.repeat(e[None], len(T_), 0)
            vh = SG.los(A_, T_); vs = SG.los(A_, T_, soft=True, skip=96.0)
            np.logical_or.at(hard, ai[vh], True); np.logical_or.at(soft, ai[vs], True)
            if vh.any(): longest = max(longest, float(ds[di[vh]].max()))
        tgt = LANE_TARGET['flag' if g_.startswith('flag') else g_]
        out[g_] = dict(eyes=len(E), hard=int(hard.sum()), soft=int(soft.sum()), target=tgt, fail=bool(hard.sum() > tgt), longest=int(longest),
                       bins=[int(v) for v in np.nonzero(hard)[0] * LANE_BIN])
    return dict(len=LANE_LEN, bin=LANE_BIN, groups=out)


def tunnel_galleries():
    """the gallery centre lines as mv_places.tunnel_plan() lays them out: layout.TUNNEL_SYSTEMS, each portal end extended 56 u (the
    lead-in cut), -> [(polyline (n, 2), is_stub, system index)] (overhaul 2: two systems, the T network and the CT sap)"""
    out = []
    for si, sy in enumerate(L.TUNNEL_SYSTEMS):
        ports = [tuple(map(float, p)) for p in sy['portals']]
        for gi, g in enumerate(sy['galleries']):
            g = [tuple(map(float, q)) for q in g]
            for end in (0, -1):
                if g[end] in ports:
                    a = np.array(g[end]); b = np.array(g[1] if end == 0 else g[-2]); d = (a - b) / np.linalg.norm(a - b)
                    q = tuple(a + d * 56.0)
                    if end == 0: g.insert(0, q)
                    else: g.append(q)
            out.append((np.array(g, float), sy['chamber'] is not None and gi == len(sy['galleries']) - 1, si))
    return out


def tunnel_sweep(sc):
    """check 11: a standing hull along every gallery centre line (see the module doc). The scene's triangles near the tunnels only; up
    faces are floors, down faces roofs; the timber treads count as floor (steps) but not for the slope."""
    G_all = tunnel_galleries()
    res = dict(samples=0, galleries=len(G_all), roofed=0, min_clear=1e9, max_slope=0.0, max_slope_fp=0.0, at_slope_fp=None, per_gallery=[], bad=[],
               steep_fp=0, steep_ramps=[])
    for si in sorted(set(g[2] for g in G_all)):          # overhaul 2: per system (one bucket grid over the whole map would be huge)
        _tunnel_sweep_sys(sc, [(g, st) for g, st, s_ in G_all if s_ == si], L.TUNNEL_SYSTEMS[si], res, gi0=[g[2] for g in G_all].index(si))
    return res


def _tunnel_sweep_sys(sc, G_, sy, res, gi0=0):
    T_ = sc['tris']; K_ = sc['kinds']; S_ = sc['srcs']
    allp = np.concatenate([g for g, _ in G_])
    lo = allp.min(0) - 120.0; hi = allp.max(0) + 120.0
    tmin = T_[:, :, :2].min(1); tmax = T_[:, :, :2].max(1)
    sel = np.nonzero((tmax[:, 0] >= lo[0]) & (tmin[:, 0] <= hi[0]) & (tmax[:, 1] >= lo[1]) & (tmin[:, 1] <= hi[1]) & (K_ != K_WATER))[0]
    T = T_[sel]; src = S_[sel]
    timber = np.array([s_ < 0 and 'timber' in sc['meshes'][-1 - int(s_)]['mat'] for s_ in src], bool)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); nz = n[:, 2] / np.maximum(np.linalg.norm(n, axis=1), 1e-9)
    # a 16-u bucket grid of the triangles' xy boxes
    C = 16.0; bx0, by0 = lo[0], lo[1]
    t0 = np.floor((T[:, :, :2].min(1) - (bx0, by0)) / C).astype(int); t1 = np.floor((T[:, :, :2].max(1) - (bx0, by0)) / C).astype(int)
    buck = defaultdict(list)
    for k in range(len(T)):
        for i in range(t0[k, 0], t1[k, 0] + 1):
            for j in range(t0[k, 1], t1[k, 1] + 1): buck[(i, j)].append(k)
    buck = {k: np.array(v) for k, v in buck.items()}

    def column(x, y):
        """[(z, nz, timber)] of every triangle over / under the point"""
        c = buck.get((int(math.floor((x - bx0) / C)), int(math.floor((y - by0) / C))))
        if c is None: return np.zeros(0), np.zeros(0), np.zeros(0, bool), np.zeros(0, int)
        A = T[c, 0]; B = T[c, 1]; Cc = T[c, 2]
        v0 = B - A; v1 = Cc - A; px = x - A[:, 0]; py = y - A[:, 1]
        den = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]
        ok = np.abs(den) > 1e-9; den = np.where(ok, den, 1.0)
        u = (px * v1[:, 1] - v1[:, 0] * py) / den; w = (v0[:, 0] * py - px * v0[:, 1]) / den
        ok &= (u >= -1e-6) & (w >= -1e-6) & (u + w <= 1 + 1e-6)
        z = A[:, 2] + u * v0[:, 2] + w * v1[:, 2]
        return z[ok], nz[c][ok], timber[c][ok], c[ok]
    ch = np.array(sy['chamber'] if sy['chamber'] is not None else (1e7, 1e7), float); chr_ = float(sy['chamber_r'])
    FP = [(a, b) for a in (-16.0, 0.0, 16.0) for b in (-16.0, 0.0, 16.0)]
    for gi_, (poly, stub) in enumerate(G_):
        gi = gi0 + gi_
        seg = np.linalg.norm(np.diff(poly, axis=0), axis=1); cum = np.concatenate([[0.0], np.cumsum(seg)])
        pg = dict(g=gi, len=int(cum[-1]), min_clear=1e9, s_clear=-1, at_clear='', max_slope=0.0, s_slope=-1, at_slope='')
        for s in np.arange(4.0, cum[-1] - 3.9, TUN_STEP):
            k = min(int(np.searchsorted(cum, s, 'right') - 1), len(poly) - 2)
            p = poly[k] + (poly[k + 1] - poly[k]) * (s - cum[k]) / seg[k]
            if math.hypot(p[0] - ch[0], p[1] - ch[1]) < chr_ - 8.0: continue
            z0, q0, tb0, _ = column(p[0], p[1])
            up = (q0 > 0.3) & ~tb0
            if not up.any(): continue
            zc = float(z0[up].min())                                  # the earth floor: the lowest up face under the centre
            res['samples'] += 1
            fl = -1e9; rf = 1e9; steep_fp = 0.0; slope_c = 0.0; fmin = 1e9; steep_n = 0; steep_rise = 0.0
            for (a, b) in FP:
                zz, qq, tb, ti = column(p[0] + a, p[1] + b)
                f_ = (qq > 0.3) & (zz > zc - 30.0) & (zz < zc + 30.0)
                if not f_.any(): continue
                fz = float(zz[f_].max()); fl = max(fl, fz); fmin = min(fmin, fz)
                e_ = f_ & ~tb
                if e_.any():
                    ie = np.nonzero(e_)[0][np.argmax(zz[e_])]
                    ang = math.degrees(math.acos(min(1.0, float(qq[ie]))))
                    steep_fp = max(steep_fp, ang)
                    if ang > STANDABLE:
                        steep_n += 1; tz = T[ti[ie], :, 2]; steep_rise = max(steep_rise, float(tz.max() - tz.min()))
                    if a == 0.0 and b == 0.0: slope_c = ang
                r_ = (qq < -0.05) & (zz > fz + 1.0)
                if r_.any(): rf = min(rf, float(zz[r_].min()))
            at = '(%d, %d, %d)' % (p[0], p[1], zc)
            if slope_c > pg['max_slope']: pg.update(max_slope=round(slope_c, 1), s_slope=int(s), at_slope=at)
            if steep_fp > res['max_slope_fp']: res.update(max_slope_fp=round(steep_fp, 1), at_slope_fp=at)
            why = []
            if rf < 1e8:
                res['roofed'] += 1
                cl = rf - fl
                if cl < pg['min_clear']: pg.update(min_clear=round(cl, 1), s_clear=int(s), at_clear=at)
                if cl < TUN_CLEAR: why.append('clearance %.1f u (roof %.1f over the hull floor %.1f)' % (cl, rf, fl))
            if slope_c > TUN_SLOPE: why.append('centre floor %.1f deg' % slope_c)
            # fix pass (16 Dec): a face over the standable limit under the hull is a step when it rises at most STEP top to bottom (the
            # player steps up it) and an unclimbable ramp when it rises more (he slides back down it): count them, fail the ramps
            if steep_n:
                res['steep_fp'] += 1
                if steep_rise > STEP:
                    res['steep_ramps'].append(at)
                    why.append('a %.1f-deg floor face rising %.1f u under the hull (over the %.0f-u step)' % (steep_fp, steep_rise, STEP))
            if why: res['bad'].append(dict(g=gi, s=int(s), x=round(float(p[0])), y=round(float(p[1])), z=round(zc), why='; '.join(why)))
        pg['system'] = sy['name']
        res['per_gallery'].append(pg)
        res['min_clear'] = min(res['min_clear'], pg['min_clear']); res['max_slope'] = max(res['max_slope'], pg['max_slope'])


# ================================================================ check 12: building collision (overhaul 2)
# skink52, playtest 3: "collision around the buildings near flag A is dodgy". Two causes found: the farm huts' player clip was their
# whole bounds (roof overhang + 2 u) from the ground up, so a player stopped 24 u short of every wall and the door; and the models'
# own hulls were boxes (a hut a solid block behind an open door, a round haystack in a square box, a box under the ox cart).
COLL_MODELS = BUILDINGS + ('haystack', 'pig_pen', 'ox_cart', 'well', 'drying_rack', 'market_stall', 'supply_crate', 'aid_post', 'supply_stack', 'cot', 'water_jar', 'rice_basket',
                           'bamboo_fence', 'cook_fire', 'm35', 'm113', 'm151', 'gaz69', 'ural', 't54', 'bm21', 'zpu4', 'c123_engine', 'sampan', 'propaganda_board',
                           # (overhaul 3 fix pass) the firebase sandbag walls, the T rocket tripods in their pits, the quad .50, the culvert bunker
                           'sandbag_w_', 'sandbag_a118', 'sandbag_a232', 'rocket_tripod', 'quad50', 'zpu4_', 'culvert_bunker')
HEAD_BAND = 46.0                     # (fix pass) interior sweep: free from STEP + 0.5 to this, blocked above it up to 72 = a head-height obstacle
JUMP_HEAD = BODY1 + JUMP             # (fix pass) a jump's head height over the floor: no player clip inside a room below it
HEAD_TOL = 2                         # interior spots a head-height obstacle may block before it fails (sampling noise of fitted pieces)
COLL_Z = (12.0, 36.0, 60.0)          # body heights over the local ground (feet, hip, chest) at which collision is compared with what is drawn
COLL_GAP = 10.0                      # collision farther than this from any drawn surface (at a body height) is an invisible wall
COLL_CELL = 4.0
CLIP_KEEPOUT = ('pig_pen',     # a deliberate lid (mv_places World.prop: the pen was a stuck pocket): listed, not failed
                # (overhaul 3 fix pass) the sandbag walls and the quad .50's mount came into check 12 with the fix pass: their wall-top caps
                # (nobody stands on the walls; pass 2) and the POCKET_FILL columns beside them are deliberate. Listed, not failed
                'sandbag_w_h1', 'sandbag_w_h2', 'sandbag_w_h3', 'sandbag_w_h4', 'sandbag_a118_h1', 'sandbag_a118_h2', 'sandbag_a232_h1',
                'sandbag_a232_h2', 'quad50_mount', 'zpu4_mount')
SNAG_SKIP = ('rice_basket', 'water_jar', 'supply_crate', 'aid_post', 'supply_stack', 'cot', 'cook_fire')   # clutter: a gap between two baskets is no snag
# doors: model -> (local x of the door plane, local y of its centre, width, floor z over the origin, outward sign (+1: the door faces
# local +x), how deep the walk goes inside). Collision track (16 Dec 2026): the walk goes on into the room (to a standing spot clear of
# the furniture), and the bunkers' open backs are doors too (they face local -x; their floor is the ground since the track)
DOORS = {'hooch_a': (110.0, 0.0, 56.0, 10.0, 1, 60.0), 'hooch_b': (90.0, 0.0, 56.0, 10.0, 1, 50.0), 'hooch_c': (130.0, 0.0, 56.0, 10.0, 1, 60.0),
         'bunker_large': (-100.0, 0.0, 64.0, 2.0, -1, 90.0), 'bunker_small': (-75.0, 0.0, 64.0, 2.0, -1, 70.0),
         # PT9 #10: the French blockhouse's door (local -x wall at x -91, 58 wide, 87 tall since PT9) behind its blast wall; the walk
         # starts in the 55-u passage (local x -131), goes through the door and on to the far bench (p_bridge.french_bunker)
         'french_bunker': (-91.0, 0.0, 56.0, 1.0, -1, 150.0)}
# the school's door is shut by design since the collision track (p_village.school: closed leaves, a bar and a padlock), so it is not walked.
# The box walked is square to the WORLD axes like a CS2 player's: a door turned 45 degrees needs 45.3 u (the hooch doors were 44)
FOCUS = None                         # check 12 --focus (x, y, r)
COLL_FAIL = 10.0                     # a FITTED model (tools/hull_fit.py) whose hull stands more than this off anything drawn fails check 12


def render_tris(model):
    """LOD0 render triangles of one of our models in model space (None when the SMD is not in the addon)"""
    name = short(model); d = os.path.dirname(os.path.join(ADDON, model.replace('/', os.sep)))
    for f in (os.path.join(d, name + '_lod0.smd'), os.path.join(d, name + '.smd')):
        if os.path.exists(f): return smd_tris(f)
    return None


_PLATES = {}


def interior_plates(model):
    """(overhaul 3 fix pass) a drawn 'interior' plate (the dark face that paints an open doorway) standing at walk height on a solid prop:
    the visual sham door the school, the GP tent and the FDC CONEX had. -> square units of such faces between 0 and 72 u"""
    if model in _PLATES: return _PLATES[model]
    name = short(model); d = os.path.dirname(os.path.join(ADDON, model.replace('/', os.sep))); a = 0.0
    for f in (os.path.join(d, name + '_lod0.smd'), os.path.join(d, name + '.smd')):
        if not os.path.exists(f): continue
        import hull_fit as HF
        T, mats = HF.read_smd_tris(f)
        if len(T):
            n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); ar = np.linalg.norm(n, axis=1) / 2; nz = np.abs(n[:, 2]) / np.maximum(2 * ar, 1e-9)
            m = np.array(['interior' in str(x).lower() for x in mats]) & (nz < 0.3) & (T[:, :, 2].min(1) < BODY1) & (T[:, :, 2].max(1) > 4.0)
            a = float(ar[m].sum()) / 2.0          # both faces of a plate
        break
    _PLATES[model] = a
    return a


def _slice(T, z):
    """segments (M, 2, 2) where the triangles cross the plane z"""
    zs = T[:, :, 2]; sel = (zs.min(1) < z) & (zs.max(1) > z)
    T = T[sel]; out = []
    for (i, j) in ((0, 1), (1, 2), (2, 0)):
        a = T[:, i]; b = T[:, j]; t = (z - a[:, 2]) / np.where(np.abs(b[:, 2] - a[:, 2]) < 1e-9, 1e-9, b[:, 2] - a[:, 2])
        ok = (t >= 0) & (t <= 1) & (np.abs(b[:, 2] - a[:, 2]) > 1e-9)
        out.append(np.where(ok[:, None], a[:, :2] + (b[:, :2] - a[:, :2]) * t[:, None], np.nan))
    P = np.stack(out, 1)                       # (N, 3, 2) up to two valid points per triangle
    segs = []
    for k in range(len(P)):
        q = P[k][~np.isnan(P[k, :, 0])]
        if len(q) >= 2: segs.append(q[:2])
    return np.array(segs, float).reshape(-1, 2, 2)


def _raster_segs(segs, x0, y0, nx, ny, cell=COLL_CELL):
    m = np.zeros((nx, ny), bool)
    for a, b in segs:
        n = max(2, int(math.hypot(*(b - a)) / (cell * 0.5)) + 2)
        t = np.linspace(0, 1, n)[:, None]; q = a + (b - a) * t
        i = ((q[:, 0] - x0) / cell).astype(int); j = ((q[:, 1] - y0) / cell).astype(int)
        ok = (i >= 0) & (i < nx) & (j >= 0) & (j < ny); m[i[ok], j[ok]] = True
    return m


def building_collision(sc, focus=None):
    """check 12 (overhaul 2): for every solid building / hut / vehicle / farm prop, at three body heights: where its collision (its own
    hulls and any player clip standing on its footprint) runs more than COLL_GAP u from anything drawn (its render mesh, the ground) =
    an invisible wall, split into model hull (a request for the model) and world clip (this map's generator: fails). Doors in DOORS: a
    32-u player box walked from 40 u outside to 40 u inside the door at the floor: blocked = a sham door. Around every such prop: a
    32 x 32 player box on a ring 20-60 u outside its footprint every 8 u; where it is blocked but a 12-u probe passes (a gap narrower than
    a player between the prop and something else) is a snag."""
    from scipy import ndimage
    T_ = sc['tris']; K_ = sc['kinds']; S_ = sc['srcs']
    clip_ids = [i for i, m in enumerate(sc['meshes']) if m['kind'] == K_CLIP]
    clip_tri = {}
    for i in clip_ids: clip_tri[i] = None
    tmin = T_.min(1); tmax = T_.max(1)
    sel_clip = np.nonzero(K_ == K_CLIP)[0]
    cl_src = S_[sel_clip]
    cl_mlo = np.array([sc['meshes'][-1 - int(s_)]['lo'] for s_ in cl_src]) if len(sel_clip) else np.zeros((0, 3))
    cl_mhi = np.array([sc['meshes'][-1 - int(s_)]['hi'] for s_ in cl_src]) if len(sel_clip) else np.zeros((0, 3))
    solid_k = np.nonzero((K_ == K_HULL) | (K_ == K_CLIP) | (K_ == K_WORLD))[0]
    S_lo = tmin[solid_k]; S_hi = tmax[solid_k]
    res = dict(props=0, phantom_hull=Counter(), phantom_clip=Counter(), worst=[], doors=[], snags=[], per_model={})
    targets = [p for p in sc['props'] if p['solid'] and p['hull'] == 'tris' and any(k in short(p['model']) for k in COLL_MODELS)
               and abs(p['o'][0]) < L.MAP_X and abs(p['o'][1]) < L.MAP_Y]
    if focus is not None: targets = [p for p in targets if math.hypot(p['o'][0] - focus[0], p['o'][1] - focus[1]) < focus[2]]
    rcache = {}
    for pi, p in enumerate(targets):
        res['props'] += 1
        nm = short(p['model']); idx = sc['props'].index(p)
        R = rot_matrix(tuple(p.get('a', (0.0, p['yaw'], 0.0)))); sc_ = np.array(p['s']); o = np.array(p['o'])   # full angles: the hull
        # triangles were placed with them (a tilted ox cart read 43 u off with the yaw alone)
        # one ground sample grid per prop (L.height is the analytic terrain, ~30 ms a call: never per point)
        hx0, hy0 = p['lo'][0] - 140.0, p['lo'][1] - 140.0
        hgx = np.arange(hx0, p['hi'][0] + 148.0, 8.0); hgy = np.arange(hy0, p['hi'][1] + 148.0, 8.0)
        HG = np.asarray(L.height(*np.meshgrid(hgx, hgy, indexing='ij')), float)
        def hz(X, Y):
            i = np.clip(np.round((np.asarray(X, float) - hx0) / 8.0).astype(int), 0, len(hgx) - 1)
            j = np.clip(np.round((np.asarray(Y, float) - hy0) / 8.0).astype(int), 0, len(hgy) - 1)
            return HG[i, j]
        if p['model'] not in rcache: rcache[p['model']] = render_tris(p['model'])
        rt = rcache[p['model']]
        hull = T_[(K_ == K_HULL) & (S_ == idx)]
        lo = np.array(p['lo']) - 40.0; hi = np.array(p['hi']) + 40.0
        # player clips standing on this footprint (their own box centre inside the prop's footprint box)
        cm = (cl_mlo[:, 0] + cl_mhi[:, 0]) / 2; cn = (cl_mlo[:, 1] + cl_mhi[:, 1]) / 2
        # the building's OWN footprint clip (mv_places World.clip_footprint: centred on the prop, about its size). The firebase's pocket
        # fills (16-u cells), wall caps and the quad .50's top clip stand on other things' footprints by design and are not judged here
        pcx, pcy = (p['lo'][0] + p['hi'][0]) / 2, (p['lo'][1] + p['hi'][1]) / 2; pex = max(p['hi'][0] - p['lo'][0], p['hi'][1] - p['lo'][1])
        cex = np.maximum(cl_mhi[:, 0] - cl_mlo[:, 0], cl_mhi[:, 1] - cl_mlo[:, 1])
        own = (np.hypot(cm - pcx, cn - pcy) < 16.0) & (cex > pex * 0.6) & (cex < pex + 40.0) & (cl_mhi[:, 2] > p['o'][2]) & (cl_mlo[:, 2] < p['hi'][2] + 400)
        clips = T_[sel_clip[own]]
        pm = res['per_model'].setdefault(nm, dict(n=0, hull_gap=0.0, clip_gap=0.0, hull_len=0.0, clip_len=0.0, at=None, sham_door=0, snags=0))
        pm['n'] += 1
        pp = dict(model=nm, at=(round(o[0]), round(o[1]), round(o[2])), yaw=round(p['yaw']), hull_gap=0.0, clip_gap=0.0, door=None, snags=0)
        res.setdefault('per_prop', []).append(pp)
        if rt is not None:
            RW = (rt * sc_) @ R.T + o
            from scipy.spatial import cKDTree
            import hull_fit as HF
            dtree = cKDTree(HF.sample_tris(RW, 2.0))            # the drawn surface in 3D: a slice misses a hull top 4 u over a flat bed
            x0, y0 = lo[0], lo[1]; nx = int((hi[0] - lo[0]) / COLL_CELL) + 1; ny = int((hi[1] - lo[1]) / COLL_CELL) + 1
            gx = x0 + (np.arange(nx) + 0.5) * COLL_CELL; gy = y0 + (np.arange(ny) + 0.5) * COLL_CELL
            GX, GY = np.meshgrid(gx, gy, indexing='ij'); GZ = hz(GX, GY)
            base = float(hz(p['o'][0], p['o'][1]))
            base = max(base, p['o'][2] - 4.0)
            for zz in COLL_Z:
                z = base + zz
                vis = _raster_segs(_slice(RW, z), x0, y0, nx, ny) | (GZ > z - 2.0)
                dist = ndimage.distance_transform_edt(~vis) * COLL_CELL
                for kind, TT in (('hull', hull), ('clip', clips)):
                    if not len(TT): continue
                    cm_ = _raster_segs(_slice(TT, z), x0, y0, nx, ny)
                    cm_ &= GZ < z - 2.0                      # under the ground: not a wall anyone meets
                    if kind == 'hull' and zz < STEP:         # at the feet a wall rises: collision that ends under 6 u higher (under STEP over
                        up = _raster_segs(_slice(TT, z + 6.0), x0, y0, nx, ny)           # the ground: the seams between fitted floor pieces,
                        cm_ &= ndimage.binary_dilation(up, iterations=2)                    # a hull top 2 u over the boards) is stepped onto
                    if kind == 'hull':                       # only collision that faces air a player can reach at this height: the seams
                        fill = ndimage.binary_fill_holes(ndimage.binary_closing(cm_ | vis, iterations=1))   # between fitted pieces and the
                        free = ~fill                         # filled inside of a closed room face no such air (hull_fit fills them on purpose)
                        lab, _ = ndimage.label(free)
                        edge = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
                        reach = np.isin(lab, edge[edge > 0])
                        cm_ &= ndimage.binary_dilation(reach, iterations=2)
                    if not cm_.any(): continue
                    d_ = dist[cm_]
                    if kind == 'hull':                       # 3D distance from the collision to the drawn surface or the ground below it
                        ii, jj = np.nonzero(cm_)
                        d3, _ = dtree.query(np.stack([gx[ii], gy[jj], np.full(len(ii), z)], 1), distance_upper_bound=200.0)
                        d_ = np.minimum(np.minimum(d_, d3), np.maximum(z - GZ[ii, jj], 0.0))
                    bad = d_ > COLL_GAP
                    pp[kind + '_gap'] = round(max(pp[kind + '_gap'], float(d_.max())), 1)
                    if bad.any():
                        g_ = float(d_.max()); ln = float(bad.sum()) * COLL_CELL
                        key = kind + '_gap'
                        if g_ > pm[key]:
                            ii, jj = np.nonzero(cm_); k_ = int(np.argmax(d_))
                            pm[key] = round(g_, 1); pm['at'] = (round(float(gx[ii[k_]])), round(float(gy[jj[k_]])), round(z))
                        pm[kind + '_len'] = round(pm[kind + '_len'] + ln, 0)
                        res['phantom_' + kind][nm] += 1
                        if kind == 'clip' and g_ > COLL_GAP + 2.0 and nm not in CLIP_KEEPOUT:
                            ii, jj = np.nonzero(cm_); k_ = int(np.argmax(d_))
                            res['worst'].append(dict(model=nm, kind=kind, gap=round(g_, 1), z=round(zz), at=(round(float(gx[ii[k_]])), round(float(gy[jj[k_]])), round(z)), prop=(round(o[0]), round(o[1]))))
        # ---- solids near this prop for the box tests
        near = np.nonzero((S_hi[:, 0] >= lo[0] - 60) & (S_lo[:, 0] <= hi[0] + 60) & (S_hi[:, 1] >= lo[1] - 60) & (S_lo[:, 1] <= hi[1] + 60) &
                          (S_hi[:, 2] >= p['o'][2] - 40) & (S_lo[:, 2] <= p['o'][2] + 200))[0]
        NT = T_[solid_k[near]]; NK = K_[solid_k[near]]; NS = S_[solid_k[near]]
        trunks = [t_ for t_ in sc['trunks'] if lo[0] - 80 < t_[0] < hi[0] + 80 and lo[1] - 80 < t_[1] < hi[1] + 80]
        def band_hit(x, y, z0, z1, r=16.0, kinds=None, not_own=False):
            """(fix pass) does a player-width box from z0 to z1 touch a solid (only these kinds; not this prop's own hull)"""
            if kinds is None:
                for (tx, ty, tz0, tz1, tr, _) in trunks:
                    if tz1 > z0 and tz0 < z1 and max(abs(tx - x) - r, 0) ** 2 + max(abs(ty - y) - r, 0) ** 2 < tr * tr: return True
            if not len(NT): return False
            m_ = (NT[:, :, 0].max(1) >= x - r) & (NT[:, :, 0].min(1) <= x + r) & (NT[:, :, 1].max(1) >= y - r) & (NT[:, :, 1].min(1) <= y + r) & (NT[:, :, 2].max(1) >= z0) & (NT[:, :, 2].min(1) <= z1)
            if kinds is not None: m_ &= np.isin(NK, kinds)
            if not_own: m_ &= ~((NK == K_HULL) & (NS == idx))
            return bool(m_.any() and tri_box(NT[m_], (x - r, y - r, z0), (x + r, y + r, z1)).any())
        def box_free(x, y, zf, r=16.0):
            gz_ = float(hz(np.array([x - r, x + r, x - r, x + r, x]), np.array([y - r, y - r, y + r, y + r, y])).max())
            z0 = max(gz_, zf) + STEP + 0.5; z1 = max(gz_, zf) + BODY1
            for (tx, ty, tz0, tz1, tr, _) in trunks:
                if tz1 > z0 and tz0 < z1 and max(abs(tx - x) - r, 0) ** 2 + max(abs(ty - y) - r, 0) ** 2 < tr * tr: return False
            if not len(NT): return True
            m_ = (NT[:, :, 0].max(1) >= x - r) & (NT[:, :, 0].min(1) <= x + r) & (NT[:, :, 1].max(1) >= y - r) & (NT[:, :, 1].min(1) <= y + r) & (NT[:, :, 2].max(1) >= z0) & (NT[:, :, 2].min(1) <= z1)
            return not (m_.any() and tri_box(NT[m_], (x - r, y - r, z0), (x + r, y + r, z1)).any())
        if interior_plates(p['model']) > 600.0 and nm not in [q['model'] for q in res.setdefault('plates', [])]:
            res['plates'].append(dict(model=nm, prop=(round(o[0]), round(o[1])), area=round(interior_plates(p['model']))))
        # ---- door
        if nm in DOORS:
            dx_, dy_, dw, dfz, sg, deep = DOORS[nm]
            path = []
            c_, s_ = R[0, 0], R[1, 0]
            # from 40 u outside the door plane to `deep` u inside, 8-u steps. Outside the doorstep a player can side-step a drum or a
            # pack: any of five lanes; in the doorway and inside, the centre lane
            for t in np.arange(40.0, -deep - 1.0, -8.0):
                lx = dx_ + sg * t
                lanes = (0.0, -24.0, 24.0, -48.0, 48.0) if t > 20.0 else (0.0,)
                ok_ = False
                for ly in lanes:
                    wx = o[0] + c_ * lx * sc_[0] - s_ * (dy_ + ly); wy = o[1] + s_ * lx * sc_[0] + c_ * (dy_ + ly)
                    if box_free(wx, wy, o[2] + dfz if t < 0 else -1e9, 16.0): ok_ = True; break     # (fix pass: 16, CS2's half width; was 15)
                path.append(ok_)
            pp['door'] = 'open' if all(path) else 'BLOCKED'
            # (fix pass) the room: on an 8-u grid inside it, a head-height obstacle (nothing from STEP to HEAD_BAND, something from there
            # to 72: the bunker lamp hung at face height) and an invisible ceiling (a player clip under a jump's head height)
            fz = o[2] + dfz; xa = p['mlo'][0] + 24.0; xb = p['mhi'][0] - 24.0
            if sg > 0: xb = min(xb, dx_ - 16.0)
            else: xa = max(xa, dx_ + 16.0)
            heads = 0; ceil = 0; at_h = at_c = None
            for lx in np.arange(xa, xb + 0.1, 8.0):
                for ly in np.arange(p['mlo'][1] + 24.0, p['mhi'][1] - 23.9, 8.0):
                    wx = o[0] + c_ * lx * sc_[0] - s_ * ly; wy = o[1] + s_ * lx * sc_[0] + c_ * ly
                    if band_hit(wx, wy, fz + STEP + 0.5, fz + HEAD_BAND): continue          # furniture, a wall: not a standing spot
                    # a head-height obstacle hanging in the room (the lamp): blocked at the head with the floor clear 16 u round the spot
                    # every way. A wall plate or a slit ledge a few u inside a wall is drawn where the player sees it and only stops him
                    # that much short of the wall: it is not counted
                    if band_hit(wx, wy, fz + HEAD_BAND, fz + BODY1):
                        if not any(band_hit(wx + ex, wy + ey, fz + STEP + 0.5, fz + HEAD_BAND) for (ex, ey) in
                                   ((16, 0), (-16, 0), (0, 16), (0, -16), (11, 11), (11, -11), (-11, 11), (-11, -11))):
                            heads += 1; at_h = at_h or (round(wx), round(wy), round(fz))
                    elif band_hit(wx, wy, fz + BODY1, fz + JUMP_HEAD, kinds=[K_CLIP]):
                        # the clip is the ceiling only if the jump meets it first: the lowest clip over the spot (4-u steps), and nothing
                        # drawn (hull, world, terrain) under it (a roof clip above the thatch's own hull is never reached)
                        zc = fz + BODY1
                        while zc < fz + JUMP_HEAD and not band_hit(wx, wy, fz + BODY1, zc + 4.0, kinds=[K_CLIP]): zc += 4.0
                        if not band_hit(wx, wy, fz + BODY1, zc + 4.0, kinds=[K_HULL, K_WORLD, K_TERRAIN]):
                            ceil += 1; at_c = at_c or (round(wx), round(wy), round(fz))
            pp['head_obstacles'] = heads; pp['clip_ceiling'] = ceil
            if heads > HEAD_TOL: res.setdefault('head', []).append(dict(model=nm, prop=(round(o[0]), round(o[1])), spots=heads, at=at_h))
            if ceil: res.setdefault('ceiling', []).append(dict(model=nm, prop=(round(o[0]), round(o[1])), spots=ceil, at=at_c))
            if not all(path):
                pm['sham_door'] += 1
                first = 40.0 - 8.0 * path.index(False)
                res['doors'].append(dict(model=nm, prop=(round(o[0]), round(o[1])), blocked=int(len(path) - sum(path)), of=len(path),
                                         first_blocked=('%.0f u outside' % first) if first > 0 else ('%.0f u inside' % -first)))
        # ---- snags on a ring round the footprint (8-u steps at 20, 40 and 60 u out)
        # (fix pass) the ring is laid in the prop's own frame round its hull at body height (it was a world box 20-60 u out of the
        # world bounds: a turned hut's walls were far from most of it), at 17, 28 and 44 u from the hull, and the prop's own hull does
        # not count: a snag is a gap under 32 u between this prop and something else
        hl = (hull - o) @ R if len(hull) else np.zeros((0, 3, 3))
        hl = hl.reshape(-1, 3) / np.where(np.abs(sc_) > 1e-6, sc_, 1.0) if len(hull) else np.zeros((0, 3))
        base_z = float(hz(o[0], o[1])) - o[2]
        hb = hl[(hl[:, 2] < base_z + BODY1) & (hl[:, 2] > base_z - 8.0)] if len(hl) else hl
        if len(hb) < 3: lmin, lmax = np.array(p['mlo'][:2]), np.array(p['mhi'][:2])
        else: lmin, lmax = hb[:, :2].min(0), hb[:, :2].max(0)
        lcx, lcy = (lmin + lmax) / 2; lhx, lhy = (lmax - lmin) / 2
        run = []; nsn = 0
        for off in ((17.0, 28.0, 44.0) if nm not in SNAG_SKIP else ()):
            ax, ay = lhx + off, lhy + off; per = 4 * (ax + ay); n_ = int(per / 8.0)
            for k in range(n_ + 1):
                t = k * 8.0
                if t < 2 * ax: lx_, ly_ = lcx - ax + t, lcy - ay
                elif t < 2 * ax + 2 * ay: lx_, ly_ = lcx + ax, lcy - ay + (t - 2 * ax)
                elif t < 4 * ax + 2 * ay: lx_, ly_ = lcx + ax - (t - 2 * ax - 2 * ay), lcy + ay
                else: lx_, ly_ = lcx - ax, lcy + ay - (t - 4 * ax - 2 * ay)
                x = o[0] + R[0, 0] * lx_ * sc_[0] + R[0, 1] * ly_ * sc_[1]; y = o[1] + R[1, 0] * lx_ * sc_[0] + R[1, 1] * ly_ * sc_[1]
                if float(hz(x, y)) < L.WATER_Z - 20.0: run = []; continue
                gz_ = float(hz(np.array([x - 16, x + 16, x - 16, x + 16, x]), np.array([y - 16, y - 16, y + 16, y + 16, y])).max())
                snag = band_hit(x, y, gz_ + STEP + 0.5, gz_ + BODY1, 16.0, not_own=True) and not band_hit(x, y, gz_ + STEP + 0.5, gz_ + BODY1, 6.0, not_own=True)
                if snag: run.append((x, y))
                else:
                    if len(run) >= 4:
                        nsn += 1; res['snags'].append(dict(model=nm, prop=(round(o[0]), round(o[1])), at=(round(run[len(run) // 2][0]), round(run[len(run) // 2][1])), len=8 * len(run)))
                    run = []
        pm['snags'] += nsn; pp['snags'] = nsn
    res['worst'].sort(key=lambda w: -w['gap'])
    return res


def footing(p):
    """playtest 1: a sandbag wall segment (tools/p_sandbag_mv.py) has two footing courses 10 u under its base, buried by design (on
    uneven ground nothing floats): the clipping and cover tests measure from its base"""
    return 10.0 if short(p['model']).startswith(('sandbag_w_', 'sandbag_a')) else 0.0


def tri_box(T, lo, hi):
    """per triangle of T (N, 3, 3): does it intersect the box lo..hi (separating axis test: 3 box axes, the face normal, 9 edge
    crosses). The same test as mv_places.tri_box (the generator's stand-spot test)."""
    lo = np.asarray(lo, float); hi = np.asarray(hi, float)
    c = (lo + hi) / 2; h = (hi - lo) / 2
    V = np.asarray(T, float) - c
    out = np.ones(len(V), bool)
    for a in range(3): out &= ~((V[:, :, a].min(1) > h[a]) | (V[:, :, a].max(1) < -h[a]))
    E = (V[:, 1] - V[:, 0], V[:, 2] - V[:, 1], V[:, 0] - V[:, 2])
    n = np.cross(E[0], E[1])
    out &= np.abs((n * V[:, 0]).sum(1)) <= (np.abs(n) * h).sum(1)
    for e in E:
        for a in range(3):
            ax = np.zeros(3); ax[a] = 1.0
            Lx = np.cross(ax, e)
            p = (V * Lx[:, None, :]).sum(2); rr = (np.abs(Lx) * h).sum(1)
            out &= ~((p.min(1) > rr) | (p.max(1) < -rr))
    return out


_TT = None


def mesh_z(x, y):
    """height of the terrain MESH at a point (bilinear in its tile cell: the tiles are 32 / 64 / 128-u grids of layout.height)"""
    global _TT
    if _TT is None:
        import vmapgen, mv_terrain
        _TT = vmapgen.Terrain(L.height, -L.TERRAIN_X, -L.TERRAIN_Y, L.TERRAIN_X, L.TERRAIN_Y, tile=512, res=mv_terrain.tile_res)
    T = _TT.tile; tx = int(math.floor(x / T) * T); ty = int(math.floor(y / T) * T)
    r = _TT.tiles.get((tx, ty))
    if r is None: return -1e9
    cx0 = tx + math.floor((x - tx) / r) * r; cy0 = ty + math.floor((y - ty) / r) * r
    z00, z10, z01, z11 = np.asarray(L.height(np.array([cx0, cx0 + r, cx0, cx0 + r], float), np.array([cy0, cy0, cy0 + r, cy0 + r], float)), float)
    u, v = (x - cx0) / r, (y - cy0) / r
    return float(z00 * (1 - u) * (1 - v) + z10 * u * (1 - v) + z01 * (1 - u) * v + z11 * u * v)


def _seg_d(x, y, a, b):
    ax, ay = a; bx, by = b
    l2 = max((bx - ax) ** 2 + (by - ay) ** 2, 1e-9); t = min(1.0, max(0.0, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / l2))
    return math.hypot(x - (ax + t * (bx - ax)), y - (ay + t * (by - ay)))


def _inside(x, y, poly):
    s = None
    for k in range(len(poly)):
        a = poly[k]; b = poly[(k + 1) % len(poly)]
        c = (b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])
        if abs(c) < 1e-9: continue
        if s is None: s = c > 0
        elif (c > 0) != s: return False
    return True


def _in_hull(sc, hull_idx, n, x, y, z):
    """is the point inside prop n's physics hulls: parity of the hull faces a ray straight up crosses"""
    o_, ss = hull_idx
    a = np.searchsorted(ss, n, 'left'); b = np.searchsorted(ss, n, 'right')
    T = sc['tris'][o_[a:b]]
    if not len(T): return False
    d = (T[:, 1, 0] - T[:, 0, 0]) * (T[:, 2, 1] - T[:, 0, 1]) - (T[:, 2, 0] - T[:, 0, 0]) * (T[:, 1, 1] - T[:, 0, 1])
    ok = np.abs(d) > 1e-9; d = np.where(ok, d, 1.0)
    u = ((x - T[:, 0, 0]) * (T[:, 2, 1] - T[:, 0, 1]) - (T[:, 2, 0] - T[:, 0, 0]) * (y - T[:, 0, 1])) / d
    v = ((T[:, 1, 0] - T[:, 0, 0]) * (y - T[:, 0, 1]) - (x - T[:, 0, 0]) * (T[:, 1, 1] - T[:, 0, 1])) / d
    hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1)
    zz = T[:, 0, 2] + u * (T[:, 1, 2] - T[:, 0, 2]) + v * (T[:, 2, 2] - T[:, 0, 2])
    return int((hit & (zz > z)).sum()) % 2 == 1


def _to_local(x, y, p):
    c, s = math.cos(math.radians(p['yaw'])), math.sin(math.radians(p['yaw']))
    dx, dy = x - p['o'][0], y - p['o'][1]
    return dx * c + dy * s, -dx * s + dy * c


def _cluster(pts, r):
    """greedy clusters of points: [(cx, cy, n)] largest first"""
    out = []
    for (x, y) in pts:
        for c in out:
            if math.hypot(c[0] / c[2] - x, c[1] / c[2] - y) < r: c[0] += x; c[1] += y; c[2] += 1; break
        else: out.append([x, y, 1])
    return sorted(((c[0] / c[2], c[1] / c[2], c[2]) for c in out), key=lambda c: -c[2])


if __name__ == '__main__':
    if len(sys.argv) < 2: print(__doc__); sys.exit(2)
    only = None; oj = None
    if '--only' in sys.argv: only = set(int(v) for v in sys.argv[sys.argv.index('--only') + 1].split(','))
    if '--json' in sys.argv: oj = sys.argv[sys.argv.index('--json') + 1]
    if '--focus' in sys.argv:
        q = sys.argv[sys.argv.index('--focus') + 1].split(',')
        if len(q) == 2:                                   # a flag letter and a radius
            f_ = [c for l, _, c in L.FLAGS if l == q[0].lower()][0]; FOCUS = (f_[0], f_[1], float(q[1]))
        else: FOCUS = (float(q[0]), float(q[1]), float(q[2]))
    sys.exit(main(sys.argv[1], only, oj, '--verbose' in sys.argv, '--nav-plan' in sys.argv))
