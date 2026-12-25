"""mg_monsoon briefing rooms (overhaul 6 W7, Playtest 7: "two separate boxes, one per team ... no line of fire between them").

Two sealed rooms under the map, one per side, side by side along y with a solid wall between them:

    y  +896 +----------------------------+   CT (US) room: banner on its north wall, 32 info_player_counterterrorist
         64 +----------------------------+
            |##### separator (solid) ####|   y -56..56, a closed wood block 8 u clear of both rooms' walls (no coplanar faces)
        -64 +----------------------------+
            |                            |   T (PAVN) room: banner on its north wall (the separator side), 32 info_player_terrorist
       -896 +----------------------------+
           x -768                    x +768     floor z = LOBBY_Z (-3400), ceiling 352 u over it

Each room is its own closed inward box mesh (floor, ceiling, four walls), so there is no opening of any kind between them; the
separator makes the gap a real solid too. Every spawn faces north (the banner); the 8 x 4 spawn grid keeps the room's edges and the
front free for dressing (make_map.lobby places it from DRESSING) and the briefing banner.

  python mv_lobby.py check <map.vmap> [--json out.json]
      reads the generated map and checks: (1) every info_player_terrorist stands in the T room and every info_player_counterterrorist
      in the CT room, 64 + 64 of them, none elsewhere; (2) NO T spawn sees a CT spawn: every T x CT pair, segments between feet + 8,
      chest (+36), eye (+64) and head (+72) heights, ray-tested against every solid lobby triangle (must be 0 clear segments);
      (3) each room is sealed: 2,048 rays from 8 points in it all end on a face of that room (front side) inside its box;
      (4) a 32 x 32 x 72 player hull at every spawn touches no lobby triangle and no dressing prop's bounds, with the floor 0-16 u
      under the origin, and no dressing prop sinks into the room's finish (trim()); (5) the rooms' interiors are at least GAP apart and a closed separator mesh fills the gap.
      Exit 1 when a check fails. --add-trim: ray-test trim() too (a map generated before the finish existed: a simulation).
AI-generated (Claude) for skink52, overhaul 6 W7, 20 Dec 2026.
"""
import os, sys, json, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import layout as L

LZ = float(L.LOBBY_Z)
LW = 1536.0                 # room width (x)
RD = 832.0                  # room depth (y)
LH = 352.0                  # room height
GAP = 128.0                 # between the two rooms' inner wall faces
SEP_INSET = 8.0             # the separator block stands this far off both rooms' walls
ROOMS = {'t': (-LW / 2, -GAP / 2 - RD, LZ, LW / 2, -GAP / 2, LZ + LH),
         'ct': (-LW / 2, GAP / 2, LZ, LW / 2, GAP / 2 + RD, LZ + LH)}
SEPARATOR = (-LW / 2 - 64.0, -GAP / 2 + SEP_INSET, LZ - 64.0, LW / 2 + 64.0, GAP / 2 - SEP_INSET, LZ + LH + 64.0)
SPAWN_CLS = {'t': 'info_player_terrorist', 'ct': 'info_player_counterterrorist'}
SPAWN_DZ = 8.0              # spawn origin over the floor (as before W7)
COLS, ROWS, DX, DY, ROW0 = 8, 4, 160.0, 88.0, 176.0     # spawn grid: 8 x 4, 160 x 88 apart, first row ROW0 in from the south wall
BANNER_W, BANNER_H, BANNER_Z = 1100.0, 260.0, 60.0

# round 7 job F (PLAN_R7 item 6): two identities, a bunker and a dug earth room. MV_LOBBY_R7=0: the rooms as they were. Surfaces:
# mv_lobby_art.py; models: p_lobby.py; here: what both and make_map need. Spawns, banner, rooms and script entities do not change.
R7 = os.environ.get('MV_LOBBY_R7', '1') != '0'
R7_WALL_POSTS = (208.0, 416.0, 624.0)                 # posts on the long side walls (y from the south wall)
R7_JOIST, R7_JOIST_Y = (12.0, 14.0), (52.0, 104.0, 156.0, 208.0, 260.0, 312.0, 364.0, 416.0, 468.0, 520.0, 572.0, 624.0, 676.0, 728.0, 780.0)   # CT roof joists: width, depth
R7_LAMP_DZ = 6.0                                       # the drawn bulb / flame stands this far over its light
# the same four lights a room, moved: one on the banner, three on working corners. (x, y from the south wall, z over the floor, lumens)
R7_LIGHTS = {'ct': [(0.0, 640.0, 306.0, 5600), (-640.0, 660.0, 206.0, 4300), (640.0, 690.0, 206.0, 4300), (-640.0, 300.0, 206.0, 4000)],
             't': [(0.0, 640.0, 304.0, 5200), (-640.0, 690.0, 206.0, 3900), (640.0, 660.0, 206.0, 4300), (640.0, 300.0, 206.0, 3700)]}
R7_FRAME = ('lobby_',)                                 # models built into the room (no hull, placed non-solid): check 4 tests their triangles, not their bounds


def room(team):
    return ROOMS[team]


def spawns(team):
    """[(x, y, z, yaw)] for the 32 spawns of a side, facing the banner (north)"""
    x0, y0, z0, x1, y1, z1 = ROOMS[team]
    out = []
    for i in range(COLS * ROWS):
        x = -DX * (COLS - 1) / 2 + (i % COLS) * DX
        y = y0 + ROW0 + (i // COLS) * DY
        out.append((x, y, z0 + SPAWN_DZ, 90.0))
    return out


# dressing per room: (prop name, x, y in room coords (x across, y north of the south wall), yaw, z over the floor). Kept to the side
# strips (|x| >= 600), the back strip (y < 140) and the front corners, clear of the spawn grid (|x| <= 576, y 160..456) and of the
# banner's middle. US: a firebase TOC (plot table, PRC-25, weapon rack, sandbagged back wall, crates, drums, cots); PAVN: a tunnel HQ
# store (plot table, weapon rack, rocket and ammo cases, water jars, rice).
DRESSING = {
    'ct': [('plot_table', -660.0, 640.0, 90.0, 0.0), ('radio_prc25', -706.0, 548.0, 200.0, 0.0), ('rucksack', -690.0, 520.0, 30.0, 0.0),
           ('arms_rack_ct', -716.0, 300.0, 0.0, 0.0), ('sandbag_w_h2', -250.0, 30.0, 0.0, 10.0), ('sandbag_w_h2', -150.0, 30.0, 180.0, 10.0),
           ('sandbag_w_h2', 150.0, 30.0, 0.0, 10.0), ('sandbag_w_h2', 250.0, 30.0, 180.0, 10.0),
           ('ammo_crate', 700.0, 240.0, 90.0, 0.0), ('ammo_crate', 700.0, 240.0, 90.0, 14.0), ('ammo_crate', 735.0, 240.0, 90.0, 0.0),
           ('drum_od', 725.0, 620.0, 0.0, 0.0), ('drum_od', 700.0, 660.0, 40.0, 0.0), ('jerry_can', 664.0, 700.0, 15.0, 0.0),
           ('cot', 724.0, 420.0, 90.0, 0.0), ('rucksack', 690.0, 360.0, 120.0, 0.0), ('ammo_can', 650.0, 470.0, 10.0, 0.0)],
    't': [('plot_table_t', -660.0, 640.0, 90.0, 0.0), ('rucksack', -700.0, 520.0, 60.0, 0.0), ('arms_rack_t', -716.0, 300.0, 0.0, 0.0),
          ('rocket_crate', -260.0, 40.0, 0.0, 0.0), ('rocket_crate', -260.0, 40.0, 0.0, 24.0), ('rocket_crate', -160.0, 40.0, 0.0, 0.0),
          ('ammo_case_nva', 160.0, 44.0, 0.0, 0.0), ('ammo_case_nva', 194.0, 44.0, 0.0, 0.0), ('ammo_case_nva', 177.0, 44.0, 6.0, 15.2),
          ('rice_basket', 260.0, 50.0, 0.0, 0.0), ('water_jar', 720.0, 640.0, 0.0, 0.0), ('water_jar', 690.0, 700.0, 0.0, 0.0),
          ('rice_basket', 725.0, 560.0, 0.0, 0.0), ('rocket_crate', 715.0, 260.0, 90.0, 0.0), ('ammo_case_nva', 724.0, 380.0, 0.0, 0.0),
          ('ammo_case_nva', 724.0, 460.0, 4.0, 0.0), ('ammo_can', 660.0, 470.0, 80.0, 0.0)],
}

# round 7 job F: the same 17 props a room, regrouped, and the room's own merged models (p_lobby: lobby_*, non-solid). Wall models: yaw 0
# south, -90 west, 90 east, 180 north, on the wall's plane; room models: (0, RD / 2). West wall CT: stores, rack, rifles and pegs, map;
# east wall CT: stores, cot, drums, commo. T is the mirror: map and rifles on the east wall, signals and hammock on the west.
DRESSING_R7 = {
    'ct': [('lobby_ct_bags', -768.0, 416.0, -90.0, 0.0), ('lobby_ct_bags', 768.0, 416.0, 90.0, 0.0), ('lobby_ct_bags_n', 0.0, 416.0, 0.0, 0.0), ('lobby_ct_overhead', 0.0, 416.0, 0.0, 0.0), ('lobby_ct_middle', 0.0, 416.0, 0.0, 0.0),
           ('lobby_ct_door', 192.0, 0.0, 0.0, 0.0), ('lobby_ct_board', -768.0, 724.0, -90.0, 0.0), ('lobby_ct_commo', 768.0, 712.0, 90.0, 0.0), ('lobby_ct_pegs', -768.0, 520.0, -90.0, 0.0), ('lobby_ct_pegs', 768.0, 312.0, 90.0, 0.0),
           ('lobby_ct_stack', -768.0, 112.0, -90.0, 0.0), ('lobby_ct_stack', 768.0, 104.0, 90.0, 0.0), ('lobby_ct_shelf', -768.0, 312.0, -90.0, 0.0),
           ('plot_table', -682.0, 706.0, 90.0, 0.0), ('radio_prc25', -716.0, 596.0, 200.0, 0.0), ('rucksack', -704.0, 572.0, 30.0, 0.0), ('arms_rack_ct', -712.0, 470.0, 0.0, 0.0),
           ('sandbag_w_h2', -250.0, 30.0, 0.0, 10.0), ('sandbag_w_h2', -150.0, 30.0, 180.0, 10.0), ('sandbag_w_h2', 296.0, 30.0, 0.0, 10.0), ('sandbag_w_h2', 472.0, 30.0, 180.0, 10.0),
           ('ammo_crate', 734.0, 470.0, 90.0, 0.0), ('ammo_crate', 734.0, 470.0, 90.0, 14.0), ('ammo_crate', 712.0, 474.0, 90.0, 0.0),
           ('drum_od', 738.0, 590.0, 0.0, 0.0), ('drum_od', 712.0, 592.0, 90.0, 0.0), ('jerry_can', 688.0, 588.0, 15.0, 0.0),
           ('cot', 730.0, 320.0, 90.0, 0.0), ('rucksack', 730.0, 390.0, 120.0, 0.0), ('ammo_can', 690.0, 490.0, 10.0, 0.0)],
    't': [('lobby_t_frame', 0.0, 416.0, 0.0, 0.0), ('lobby_t_overhead', 0.0, 416.0, 0.0, 0.0), ('lobby_t_middle', 0.0, 416.0, 0.0, 0.0), ('lobby_t_mouth', -192.0, 0.0, 0.0, 0.0), ('lobby_t_board', 768.0, 724.0, 90.0, 0.0),
          ('lobby_t_signals', -768.0, 706.0, -90.0, 0.0), ('lobby_t_hammock', -768.0, 312.0, -90.0, 0.0), ('lobby_t_pegs', 768.0, 520.0, 90.0, 0.0), ('lobby_t_pegs', -768.0, 520.0, -90.0, 0.0),
          ('lobby_t_stack', 768.0, 112.0, 90.0, 0.0), ('lobby_t_stack', -768.0, 104.0, -90.0, 0.0), ('lobby_t_shelf', 768.0, 312.0, 90.0, 0.0),
          ('plot_table_t', 680.0, 706.0, 90.0, 0.0), ('rucksack', 716.0, 610.0, 60.0, 0.0), ('arms_rack_t', 712.0, 470.0, 0.0, 0.0),
          ('rocket_crate', -326.0, 44.0, 0.0, 0.0), ('rocket_crate', -326.0, 44.0, 0.0, 24.0), ('rocket_crate', 104.0, 44.0, 0.0, 0.0),
          ('ammo_case_nva', 184.0, 48.0, 0.0, 0.0), ('ammo_case_nva', 218.0, 48.0, 0.0, 0.0), ('ammo_case_nva', 201.0, 48.0, 6.0, 15.2),
          ('rice_basket', 286.0, 56.0, 0.0, 0.0), ('water_jar', -726.0, 597.0, 0.0, 0.0), ('water_jar', -726.0, 547.0, 0.0, 0.0),
          ('rice_basket', -679.0, 572.0, 0.0, 0.0), ('rocket_crate', 470.0, 44.0, 0.0, 0.0), ('ammo_case_nva', -732.0, 456.0, 0.0, 0.0),
          ('ammo_case_nva', -700.0, 458.0, 4.0, 0.0), ('ammo_can', 664.0, 560.0, 80.0, 0.0)],
}


# ---------------------------------------------------------------- W7 review (W7-R3): the rooms' finish
# The rooms were one material on four walls and the ceiling. Now: plaster walls over a plank wainscot with a timber cap rail, a
# skirting, timber posts and ceiling beams (a dugout / bunker frame: one beam every 256 u across the short span, a post under each end
# where no banner is), and a timber frame round the banner. All closed boxes standing in the room, their backs WALL_EMBED u into the
# wall / ceiling plane (no coplanar faces: nothing to z-fight). Materials by name (make_map maps them to vmats).
WAINSCOT_H = 112.0          # plank panelling height
WAINSCOT_T = 6.0            # its thickness off the wall
RAIL = (10.0, 8.0)          # cap rail: height, depth off the panelling
SKIRT = (10.0, 3.0)         # skirting over the panelling: height, depth
POST = 14.0                 # post section (square)
BEAM = (24.0, 26.0)         # ceiling beam: width, depth under the ceiling
BEAM_X = (-640.0, -384.0, 0.0, 384.0, 640.0)      # beam lines across the room (span along y); not over the spawn columns' middles
WALL_EMBED = 2.0
BANNER_FRAME = (10.0, 5.0)  # frame bar width, depth off the wall


def trim(team):
    """[((x0, y0, z0, x1, y1, z1), material key)] the room's finish boxes in world coordinates; keys: 'plank', 'timber'"""
    x0, y0, z0, x1, y1, z1 = ROOMS[team]
    e = WALL_EMBED; out = []
    bw2 = BANNER_W / 2 + BANNER_FRAME[0] + 4.0           # the north wall's middle carries the banner: panelling stops short of it
    H = WAINSCOT_H; t = WAINSCOT_T
    # wainscot panels (south, west, east full; north in two pieces either side of the banner, a low skirting band under it)
    out += [((x0 - e, y0 - e, z0 - e, x1 + e, y0 + t, z0 + H), 'plank'),
            ((x0 - e, y0 + t, z0 - e, x0 + t, y1 + e, z0 + H), 'plank'),
            ((x1 - t, y0 + t, z0 - e, x1 + e, y1 + e, z0 + H), 'plank'),
            ((x0 + t, y1 - t, z0 - e, -bw2, y1 + e, z0 + H), 'plank'),
            ((bw2, y1 - t, z0 - e, x1 - t, y1 + e, z0 + H), 'plank'),
            ((-bw2, y1 - t, z0 - e, bw2, y1 + e, z0 + BANNER_Z - 14.0), 'plank')]
    # cap rail on the panelling (north: either side of the banner only), skirting along the floor
    r, rd = RAIL; t2 = t + rd
    out += [((x0 - e, y0 - e, z0 + H, x1 + e, y0 + t2, z0 + H + r), 'timber'),
            ((x0 - e, y0 + t2, z0 + H, x0 + t2, y1 + e, z0 + H + r), 'timber'),
            ((x1 - t2, y0 + t2, z0 + H, x1 + e, y1 + e, z0 + H + r), 'timber'),
            ((x0 + t2, y1 - t2, z0 + H, -bw2, y1 + e, z0 + H + r), 'timber'),
            ((bw2, y1 - t2, z0 + H, x1 - t2, y1 + e, z0 + H + r), 'timber'),
            ((-bw2, y1 - t - 3.0, z0 + BANNER_Z - 14.0, bw2, y1 + e, z0 + BANNER_Z - 8.0), 'timber')]
    sh, sd = SKIRT; t3 = t + sd
    out += [((x0 + t, y0 + t, z0 - e, x1 - t, y0 + t3, z0 + sh), 'timber'),
            ((x0 + t, y0 + t3, z0 - e, x0 + t3, y1 - t, z0 + sh), 'timber'),
            ((x1 - t3, y0 + t3, z0 - e, x1 - t, y1 - t, z0 + sh), 'timber'),
            ((x0 + t3, y1 - t3, z0 - e, -bw2, y1 - t, z0 + sh), 'timber'),
            ((bw2, y1 - t3, z0 - e, x1 - t3, y1 - t, z0 + sh), 'timber')]
    # beams across the short span, posts under their ends (none in front of the banner), a wall plate along both long walls
    bwid, bd = BEAM
    for bx in BEAM_X:
        out.append(((bx - bwid / 2, y0 - e, z1 - bd, bx + bwid / 2, y1 + e, z1 + e), 'timber'))
        for yw, sg in ((y0, 1), (y1, -1)):
            if sg < 0 and abs(bx) < bw2 + POST: continue
            ya, yb = sorted((yw - sg * e, yw + sg * (t2 + POST)))
            out.append(((bx - POST / 2, ya, z0 - e, bx + POST / 2, yb, z1 - bd + e), 'timber'))
    for yw, sg in ((y0, 1), (y1, -1)):
        ya, yb = sorted((yw - sg * e, yw + sg * 16.0))
        out.append(((x0 - e, ya, z1 - 18.0, x1 + e, yb, z1 + e), 'timber'))
    # the banner's frame (the banner face is at y1 - 2; the frame stands 1 u clear of its edges)
    fw, fd = BANNER_FRAME; bz0, bz1 = z0 + BANNER_Z - 1.0, z0 + BANNER_Z + BANNER_H + 1.0; bx0, bx1 = -BANNER_W / 2 - 1.0, BANNER_W / 2 + 1.0
    yf0, yf1 = y1 - 2.0 - fd, y1 + e
    out += [((bx0 - fw, yf0, bz0 - fw, bx1 + fw, yf1, bz0), 'timber'), ((bx0 - fw, yf0, bz1, bx1 + fw, yf1, bz1 + fw), 'timber'),
            ((bx0 - fw, yf0, bz0, bx0, yf1, bz1), 'timber'), ((bx1, yf0, bz0, bx1 + fw, yf1, bz1), 'timber')]
    if R7 and team == 't':       # the same solid boxes: matting for the panels, the frame's as player clip (lobby_t_frame draws its logs and poles)
        out = [(b, {'plank': 'mat', 'timber': 'clip'}[k]) for (b, k) in out]
    return out


BOX_FACES = [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [2, 3, 7, 6], [1, 2, 6, 5], [3, 0, 4, 7]]     # vmesh.box_mesh's loops (outward)


def box_tris(b):
    x0, y0, z0, x1, y1, z1 = b
    v = np.array([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], float)
    return np.array([(v[f[0]], v[f[k]], v[f[k + 1]]) for f in BOX_FACES for k in (1, 2)], float)


def model(name):
    """the model path of a dressing name: a converted model through mv_models.STATIC (e.g. ammo_case_nva = ext/nva_ammo_case),
    else our own procedural prop"""
    import mv_models as M, mv_stock as S
    return M.static(name) if name in M.STATIC else S.mv(name)


def dressing(team):
    """[(name, x, y, z, yaw)] in world coordinates"""
    x0, y0, z0, x1, y1, z1 = ROOMS[team]
    return [(n, x, y0 + y, z0 + dz, yaw) for (n, x, y, yaw, dz) in (DRESSING_R7 if R7 else DRESSING)[team]]


def solid(name):
    """prop_static solid key of a dressing name: the room's own merged models are non-solid"""
    return '0' if name.startswith(R7_FRAME) else '6'


# ================================================================ check
SOLID_SKIP = ('toolsnavattribute', 'toolslightmapres', 'toolstrigger', 'toolsskybox', 'toolsinvisibleladder', '_overlay')      # (round 7: overlays are decals)


def read_lobby(path):
    """(tris (n,3,3), mats [n], ents [dict]) of everything under LZ + 1500 in the vmap"""
    sys.path.insert(0, os.path.normpath(os.path.join(HERE, '..', '..', '..', 'tools')))
    import vmapedit as V
    import check_play as CP
    m = V.Map(path)
    tris, mats_t, meshes = [], [], []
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
        if any(a): P = P @ CP.rot_matrix(a).T
        P = P + np.array(o, float)
        if P[:, 2].max() > LZ + 1500: continue
        mid = len(meshes); meshes.append(dict(mats=mats, lo=P.min(0).tolist(), hi=P.max(0).tolist(), faces=len(fei)))
        for f, he in enumerate(fei):
            loop = []; h = he
            for _ in range(64):
                loop.append(vdi[evi[h]]); h = nxt[h]
                if h == he: break
            fm = mats[mi[fdi[f]]] if (mi is not None and mats) else (mats[0] if mats else '')
            for k in range(1, len(loop) - 1):
                tris.append((P[loop[0]], P[loop[k]], P[loop[k + 1]])); mats_t.append((fm, mid))
    ents = []
    for e in m.entities():
        o = m.origin(e)
        ents.append(dict(cls=m.cls(e), name=m.name(e), o=tuple(float(v) for v in o), a=tuple(float(v) for v in m.g(e, b'angles', [0, 0, 0])),
                         model=m.P(e, 'model', '') or '', s=tuple(float(v) for v in (m.g(e, b'scales', None) or (1, 1, 1)))))
    return np.array(tris, float).reshape(-1, 3, 3), mats_t, meshes, ents


def smd_tris(path):
    """(n, 3, 3) model-space triangles of an SMD of ours (written (-y, x, z), as mv_shots.smd_parts reads it)"""
    P = []
    for line in open(path, errors='ignore'):
        q = line.split()
        if len(q) >= 9:
            try: v = [float(x) for x in q[1:4]]
            except ValueError: continue
            P.append((-v[1], v[0], v[2]))
    return np.array(P, float).reshape(-1, 3, 3)


def seg_hits(T, A, B, eps=1e-9):
    """for segments A[i] -> B[i] (n, 3): bool (n,) any triangle of T (m, 3, 3) crossed strictly between the ends (Moller-Trumbore)"""
    out = np.zeros(len(A), bool)
    if not len(T): return out
    v0 = T[:, 0]; e1 = T[:, 1] - v0; e2 = T[:, 2] - v0
    for s in range(0, len(A), 256):
        a = A[s:s + 256, None, :]; d = (B[s:s + 256] - A[s:s + 256])[:, None, :]
        p = np.cross(d, e2[None]); det = (e1[None] * p).sum(-1)
        ok = np.abs(det) > eps; inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
        tv = a - v0[None]; u = (tv * p).sum(-1) * inv
        q = np.cross(tv, e1[None]); v = (d * q).sum(-1) * inv; t = (e2[None] * q).sum(-1) * inv
        hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-6) & (t < 1 - 1e-6)
        out[s:s + 256] = hit.any(1)
    return out


def ray_first(T, o, D):
    """first hit of rays o + t D (D unit, (n, 3)) on T: (t (n,), tri index (n,), -1 when none)"""
    v0 = T[:, 0]; e1 = T[:, 1] - v0; e2 = T[:, 2] - v0
    p = np.cross(D[:, None, :], e2[None]); det = (e1[None] * p).sum(-1)
    ok = np.abs(det) > 1e-9; inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
    tv = (o - v0)[None]; u = (tv * p).sum(-1) * inv
    q = np.cross(np.broadcast_to(tv, p.shape), e1[None]); v = (D[:, None, :] * q).sum(-1) * inv; t = (e2[None] * q).sum(-1) * inv
    hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-6)
    t = np.where(hit, t, np.inf)
    k = t.argmin(1); tt = t[np.arange(len(D)), k]
    return tt, np.where(np.isfinite(tt), k, -1)


def fib_dirs(n):
    i = np.arange(n) + 0.5
    phi = np.arccos(1 - 2 * i / n); th = math.pi * (1 + 5 ** 0.5) * i
    return np.c_[np.cos(th) * np.sin(phi), np.sin(th) * np.sin(phi), np.cos(phi)]


def tri_box_overlap(T, lo, hi):
    """bool per triangle: overlaps the axis-aligned box (separating axis test)"""
    c = (np.asarray(lo) + np.asarray(hi)) / 2; h = (np.asarray(hi) - np.asarray(lo)) / 2
    V = T - c
    res = np.ones(len(T), bool)
    for ax in range(3):
        res &= ~((V[:, :, ax].min(1) > h[ax]) | (V[:, :, ax].max(1) < -h[ax]))
    E = [V[:, 1] - V[:, 0], V[:, 2] - V[:, 1], V[:, 0] - V[:, 2]]
    N = np.cross(E[0], E[1])
    d = (N * V[:, 0]).sum(-1); r = np.abs(N) @ h
    res &= np.abs(d) <= r
    for e in E:
        for ax in range(3):
            a = np.zeros(3); a[ax] = 1.0
            axis = np.cross(a[None], e)
            pr = (V @ axis[:, :, None])[:, :, 0] if False else np.einsum('nkj,nj->nk', V, axis)
            r_ = np.abs(axis) @ h
            res &= ~((pr.min(1) > r_ + 1e-9) | (pr.max(1) < -r_ - 1e-9))
    return res


def check(path, out_json=None, verbose=True, add_trim=False):
    """add_trim: also ray-test trim() boxes the map does not have yet (W7 review: the finish was simulated on the W7 map before the
    generation that builds it)"""
    T, M_, meshes, ents = read_lobby(path)
    solid = np.array([not any(k in m for k in SOLID_SKIP) for (m, _) in M_], bool)
    TS = T[solid]
    if add_trim:
        TS = np.concatenate([TS] + [box_tris(b) for team in ROOMS for (b, _) in trim(team)])
    res = dict(vmap=os.path.basename(path), lobby_tris=int(len(T)), solid_tris=int(len(TS)), meshes=len(meshes))
    fails = []
    # ---- 1 spawns in their rooms
    sp = {k: [e for e in ents if e['cls'] == c] for k, c in SPAWN_CLS.items()}
    other = [e for e in ents if e['cls'].startswith('info_player') and e['cls'] not in SPAWN_CLS.values()]
    misplaced = []
    for team, lst in sp.items():
        x0, y0, z0, x1, y1, z1 = ROOMS[team]
        for e in lst:
            x, y, z = e['o']
            if not (x0 + 16 <= x <= x1 - 16 and y0 + 16 <= y <= y1 - 16 and z0 <= z <= z0 + 32): misplaced.append((team, e['o']))
    res['1_spawns'] = dict(t=len(sp['t']), ct=len(sp['ct']), other_classes=len(other), misplaced=misplaced[:10])
    if verbose: print('1 spawns: T %d, CT %d in their own rooms (%d misplaced), other info_player_* %d' % (len(sp['t']), len(sp['ct']), len(misplaced), len(other)))
    if len(sp['t']) != 32 or len(sp['ct']) != 32 or misplaced or other: fails.append('spawns')
    # ---- 2 no T spawn sees a CT spawn
    H = (8.0, 36.0, 64.0, 72.0)
    A, B = [], []
    for et in sp['t']:
        for ec in sp['ct']:
            ft = et['o'][2] - SPAWN_DZ; fc = ec['o'][2] - SPAWN_DZ
            for ha in H:
                for hb in H:
                    A.append((et['o'][0], et['o'][1], ft + ha)); B.append((ec['o'][0], ec['o'][1], fc + hb))
    A = np.array(A, float).reshape(-1, 3); B = np.array(B, float).reshape(-1, 3)
    blocked = seg_hits(TS, A, B)
    clear = int((~blocked).sum())
    res['2_sight'] = dict(pairs=len(sp['t']) * len(sp['ct']), segments=int(len(A)), clear_segments=clear)
    if verbose: print('2 sight: %d T x CT spawn pairs, %d segments (feet / chest / eye / head), %d clear (want 0)' % (len(sp['t']) * len(sp['ct']), len(A), clear))
    if clear or not len(A): fails.append('sight')
    # ---- 3 sealed rooms
    D = fib_dirs(256)
    seal = {}
    nrm = np.cross(TS[:, 1] - TS[:, 0], TS[:, 2] - TS[:, 0])
    for team, (x0, y0, z0, x1, y1, z1) in ROOMS.items():
        bad = 0; n = 0
        for fx in (0.2, 0.8):
            for fy in (0.25, 0.75):
                for fz in (0.12, 0.7):
                    o = np.array((x0 + fx * (x1 - x0), y0 + fy * (y1 - y0), z0 + fz * (z1 - z0)))
                    t, k = ray_first(TS, o, D)
                    hitp = o + D * np.where(np.isfinite(t), t, 0.0)[:, None]
                    inside = (hitp[:, 0] >= x0 - 2) & (hitp[:, 0] <= x1 + 2) & (hitp[:, 1] >= y0 - 2) & (hitp[:, 1] <= y1 + 2) & (hitp[:, 2] >= z0 - 2) & (hitp[:, 2] <= z1 + 2)
                    front = np.where(k >= 0, (nrm[np.maximum(k, 0)] * D).sum(-1) < 0, False)
                    good = (k >= 0) & inside & front
                    bad += int((~good).sum()); n += len(D)
        seal[team] = dict(rays=n, escaped=bad)
    res['3_sealed'] = seal
    if verbose: print('3 sealed: ' + ', '.join('%s room %d rays, %d escape or end on a back face / outside its box' % (k.upper(), v['rays'], v['escaped']) for k, v in seal.items()))
    if any(v['escaped'] for v in seal.values()): fails.append('sealed')
    # ---- 4 spawn hulls
    sys.path.insert(0, os.path.normpath(os.path.join(HERE, '..', '..', '..', 'tools')))
    import placer, mv_stock as S, check_play as CP
    OUTD = os.path.normpath(os.path.join(HERE, '..', 'out'))
    table, _ = S.bounds_table(os.path.join(OUTD, 'props.json'))
    Bd = placer.Bounds(props_json=os.path.join(OUTD, 'props.json'), out=os.path.join(OUTD, 'addon'), prefix='mv', table=table)
    props = []; built = []
    for e in ents:
        if e['cls'] not in ('prop_static', 'prop_dynamic') or not e['model'].endswith('.vmdl') or not (LZ - 16 <= e['o'][2] <= LZ + LH): continue   # (the parked effect props at PARK_Z are not dressing)
        lo, hi = Bd(e['model']); R = CP.rot_matrix(e['a']); s = np.array(e['s'])
        c8 = np.array([(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])], float) * s
        w = c8 @ R.T + np.array(e['o'])
        nm = e['model'].split('/')[-1]
        if nm.startswith(R7_FRAME):
            # (round 7 job F) a merged, non-solid model built into the room: it reaches into the finish and round other props by design,
            # so its triangles are tested (inside the room; clear of every spawn hull), not its bounds
            sp_ = os.path.join(OUTD, 'addon', e['model'][:-5] + '_lod0.smd')
            if not os.path.exists(sp_): built.append(dict(model=nm, T=None, o=e['o'])); continue
            built.append(dict(model=nm, T=(smd_tris(sp_).reshape(-1, 3) * s @ R.T + np.array(e['o'])).reshape(-1, 3, 3), o=e['o'])); continue
        props.append(dict(model=e['model'], lo=w.min(0), hi=w.max(0), o=e['o']))
    hull_bad = []
    floor = TS[(np.abs(nrm[:, 2]) > 0.9 * np.linalg.norm(nrm, axis=1))]
    for team, lst in sp.items():
        for e in lst:
            x, y, z = e['o']; feet = z - SPAWN_DZ
            lo = (x - 16, y - 16, feet + 1.0); hi = (x + 16, y + 16, feet + 72.0)
            if tri_box_overlap(TS, lo, hi).any(): hull_bad.append((team, e['o'], 'touches the room')); continue
            hp = [p['model'].split('/')[-1] for p in props if all(p['lo'][i] < hi[i] and p['hi'][i] > lo[i] for i in range(3))]
            if hp: hull_bad.append((team, e['o'], 'inside ' + hp[0])); continue
            hp = [b['model'] for b in built if b['T'] is not None and tri_box_overlap(b['T'], lo, hi).any()]
            if hp: hull_bad.append((team, e['o'], 'touches ' + hp[0])); continue
            t, k = ray_first(TS, np.array((x, y, z)), np.array([[0.0, 0.0, -1.0]]))
            if not (0.0 <= t[0] <= 16.0): hull_bad.append((team, e['o'], 'floor %.1f u under' % t[0]))
    # dressing: each prop inside its room, on the floor (or on the prop under it)
    prop_bad = []
    for p in props:
        rm = [k for k, (x0, y0, z0, x1, y1, z1) in ROOMS.items() if x0 - 1 <= p['lo'][0] and p['hi'][0] <= x1 + 1 and y0 - 1 <= p['lo'][1] and p['hi'][1] <= y1 + 1 and p['hi'][2] <= z1]
        if not rm: prop_bad.append((p['model'].split('/')[-1], [round(v) for v in p['o']], 'not inside one room'))
    for b in built:
        if b['T'] is None: prop_bad.append((b['model'], [round(v) for v in b['o']], 'model missing')); continue
        lo, hi = b['T'].min((0, 1)), b['T'].max((0, 1))
        if not any(all(lo[i] >= rm[i] - 6.0 and hi[i] <= rm[i + 3] + 6.0 for i in range(3)) for rm in ROOMS.values()): prop_bad.append((b['model'], [round(v) for v in b['o']], 'reaches out of its room'))
    # (W7 review) no dressing prop sinks more than 2 u into the room's finish (panelling, posts, rail, skirting)
    TB = [b for team in ROOMS for (b, _) in trim(team)]
    for p in props:
        for b in TB:
            pen = [min(p['hi'][k], b[k + 3]) - max(p['lo'][k], b[k]) for k in range(3)]
            if min(pen) > 2.0: prop_bad.append((p['model'].split('/')[-1], [round(v) for v in p['o']], 'into the room finish %.0f u' % min(pen))); break
    # (W7 fix) every dressing model is one we ship (a missing vmdl drew an error model: nva_ammo_case was asked for under models/mv/),
    # and no two dressing props sink more than 2 u into each other unless one stands on the other
    for p in props:
        if not os.path.exists(os.path.join(OUTD, 'addon', p['model'])): prop_bad.append((p['model'], [round(v) for v in p['o']], 'model missing'))
    for i in range(len(props)):
        for j in range(i + 1, len(props)):
            a_, b_ = props[i], props[j]
            pen = [min(a_['hi'][k], b_['hi'][k]) - max(a_['lo'][k], b_['lo'][k]) for k in range(3)]
            if min(pen) > 2.0: prop_bad.append((a_['model'].split('/')[-1] + ' + ' + b_['model'].split('/')[-1], [round(v) for v in a_['o']], 'overlap %.0f u' % min(pen)))
    res['4_hulls'] = dict(spawns=sum(len(v) for v in sp.values()), bad=hull_bad[:10], props=len(props), built_in=len(built), props_bad=prop_bad[:10])
    if verbose:
        print('4 hulls: %d spawn hulls, %d bad; %d dressing props, %d outside their room / missing / overlapping' % (sum(len(v) for v in sp.values()), len(hull_bad), len(props) + len(built), len(prop_bad)))
        for b in hull_bad[:8] + prop_bad[:8]: print('   ', b)
    if hull_bad or prop_bad: fails.append('hulls')
    # ---- 5 separation
    gap = ROOMS['ct'][1] - ROOMS['t'][4]
    sx0, sy0, sz0, sx1, sy1, sz1 = SEPARATOR
    sep = [mm for mm in meshes if abs(mm['lo'][1] - sy0) < 1 and abs(mm['hi'][1] - sy1) < 1 and mm['lo'][0] <= ROOMS['t'][0] and mm['hi'][0] >= ROOMS['t'][3]
           and mm['lo'][2] <= LZ and mm['hi'][2] >= LZ + LH and mm['faces'] == 6]
    res['5_separation'] = dict(gap=gap, separator_meshes=len(sep))
    if verbose: print('5 separation: rooms %.0f u apart, closed separator meshes %d (want 1)' % (gap, len(sep)))
    if gap < 64 or len(sep) != 1: fails.append('separation')
    res['fails'] = fails
    if out_json:
        json.dump(res, open(out_json, 'w'), indent=1, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o))
    if verbose: print('lobby check: %s' % ('CLEAN' if not fails else 'FAILED ' + ', '.join(fails)))
    return res


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) < 2 or a[0] != 'check':
        print(__doc__); sys.exit(2)
    oj = a[a.index('--json') + 1] if '--json' in a else os.path.normpath(os.path.join(HERE, '..', 'out', 'lobby_check.json'))
    r = check(a[1], oj, add_trim='--add-trim' in a)
    sys.exit(1 if r['fails'] else 0)
