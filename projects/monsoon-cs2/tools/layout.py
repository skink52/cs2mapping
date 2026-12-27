"""mg_monsoon layout: the one source of truth for the valley. Shared by make_map.py (terrain, water, props, entities), make_radar.py,
render_board.py (the artillery board picture), make_skybox.py (MAP_X/MAP_Y/ground_low) and the script config (export_json()).

Units: Source units, Z up. CT (US) firebase south-east, T (PAVN) camp north-west. The river runs west -> east.
All height functions take numpy arrays (or floats) and are vectorised.
"""
import json, math, os
import numpy as np
import noise
from noise import fbm, smoothstep

# ---------------------------------------------------------------- extents
MAP_X, MAP_Y = 6400, 5120            # play space half extents
TERRAIN_X, TERRAIN_Y = 7168, 6144    # terrain mesh half extents (multiples of 512)
SKY_X, SKY_Y = 7424, 6400            # sky shell half extents
SKY_Z0, SKY_Z1 = -900, 6400            # overhaul 5 (OVERHAUL_5 4.5): z1 5600 -> 6400 (the sky shell is toolsskybox: height costs nothing)
# overhaul 5 (OVERHAUL_5 4.5, D5): the soft box ends at the moat's outer edge (was 7000 x 5700 x 4200); the ceiling rises to give back
# some of the 17 % of area lost. AIR_HARD: the hard wall beyond the soft box (the script's CONFIG.HELI.BOUNDS.HARD, 600 before)
AIR_X, AIR_Y, AIR_Z = 6400, 5200, 5000
AIR_HARD = 600                       # ov5 fix pass: 300 -> 600 (script HELI.BOUNDS.HARD; 300 with a 2.5-s lookahead turned airframes back over the T base)
LOBBY_Z = -3400                      # briefing room below the map
PARK_Z = -4200                       # parked effect props (tracers, rockets, markers)
# playtest 9 (issues 5, 6, 7): two helicopter pads a side (skink52: "we only need 2 heli pads/side"); the T camp's old west pad becomes
# the command post / munitions reserve (camp()['cmd']), and CT's north pad (81.5 deg) goes. Staged: MV_PT9_PADS=1 selects the PT9
# plan, unset or 0 keeps the three pads a side the round 4 / 5A runs were started with. Flip the default to '1' (here and
# tools/mv_models.py PT9_PADS) when the map is regenerated with mv_places' cmd_post() and helipad_t (PT9 job J5)
PT9_PADS = os.environ.get('MV_PT9_PADS', '1') == '1'          # gen 8 (J5): on by default; MV_PT9_PADS=0 gives the old 3+3 pad layout

# ---------------------------------------------------------------- water
WATER_Z = -30.0          # river and marsh water level
RIVER_HW = 150.0         # water half width
BANK_W = 260.0           # distance from the centre line where the bank meets the floodplain
BED_Z = -62.0            # (before playtest 1: the whole bed, 32 u under the water at the centre)
# playtest 1: a real river. A shallow margin (12 u at the water's edge) drops to a channel CHANNEL_D under the water line (deep enough
# to swim: a standing player is 72 u); three fords stay knee deep (FORD_D) where the routes cross; through the marsh the channel shoals
CHANNEL_D = 120.0
FORD_D = 18.0
FORDS = [(360.0, 260.0), (-2650.0, 260.0), (2250.0, 250.0)]    # (x centre, half length): east of the bridge, the west ford, the temple
FALL_X = -5600.0         # the waterfall: the river upstream (x < FALL_X) is 110 higher
FALL_H = 110.0
UPPER_WATER_Z = WATER_Z + FALL_H
MARSH_X0 = 5000.0        # east of this the floodplain dips into marsh pools

# ---------------------------------------------------------------- places (x, y) / (x, y, z)
CT_BASE = (3900.0, -2900.0)       # firebase hill centre
CT_PLATEAU_R, CT_FOOT_R, CT_Z = 1200.0, 2250.0, 620.0   # 11 Nov: was 760/1750, too small for 3 pads + 3 gun pits + the bunker ring
T_BASE = (-3900.0, 2900.0)        # camp saddle centre
T_PLATEAU_R, T_FOOT_R, T_Z = 1250.0, 2050.0, 300.0      # 12 Nov: was 1000/1800; the converted Mi-8's rotor disc is 836 across: three stands need 870 between masts and room left for the camp
# overhaul 5 (OVERHAUL_5 5, D9): the temple knoll moves 100 u north and widens (was (2600, 900), r 420, foot 820) for the C3 / C2 enclosures
TEMPLE = (2600.0, 1000.0); TEMPLE_R, TEMPLE_FOOT, TEMPLE_H = 560.0, 1000.0, 160.0
# overhaul 5 track D (OVERHAUL_5 5, D9): flag D's pole and capture centre stand in the C2 gallery's south-west court (tools/mv_temple.py),
# not on the knoll centre (the central terrace C1 and its prasat stand there now)
TEMPLE_FLAG = (TEMPLE[0] - 290.0, TEMPLE[1] - 250.0)
# ov5 fix pass (review 5): flag D's capture area is its r-350 circle cut to the C2 enclosure inside its outer wall (the open gallery walk and
# the inner court: mv_temple C2 hx 540 / hy 480, wall 32): x0, y0, x1, y1. The circle alone reached 19 % of its walkable nodes outside
# the gallery (the west court, the river bank), behind a 200-u wall from the pole. The script tests it next to r (60_conquest tickFlags)
TEMPLE_FLAG_BOX = (TEMPLE[0] - 508.0, TEMPLE[1] - 448.0, TEMPLE[0] + 508.0, TEMPLE[1] + 448.0)
TEMPLE_COURT_DZ = 28.0     # overhaul 5 track D: the C2 court floor stands this far over the knoll top (tools/mv_temple.py, flag_z)
# flag D's spawn spots (offsets from TEMPLE): the C2 inner court's south, east and north strips, between the colonnade (|dx| < 382,
# |dy| < 322) and the central terrace (|d| < 200; its stairs +-76 about the axes), out of the flag cloth's strip (+x of the pole). The
# west strip holds the pole, its kit crate and the aid post (tools/mv_temple.py). None at (+250, -280): the floor relief there pushed it
# onto the C1 ledge, in the DShK's arc (check_play 5, scratch generate 3); (+66, -292) is west of that arc (-90 .. -10 degrees
# from the gun at (+112, -110) with yaw -50: MOUNT_CONE + 10) and east of the C1 south flight (+-48)
TEMPLE_SPAWNS = ((-180.0, -280.0), (-100.0, -280.0), (66.0, -292.0), (200.0, 290.0), (300.0, -120.0), (300.0, 130.0), (-150.0, 290.0), (100.0, 290.0))


def temple_court_z():
    return float(gz(*TEMPLE)) + TEMPLE_COURT_DZ
VILLAGE = (-300.0, 2400.0); VILLAGE_R, VILLAGE_FOOT, VILLAGE_Z = 650.0, 1000.0, 120.0
CRASH = (300.0, -2400.0); CRASH_R, CRASH_FOOT, CRASH_Z = 600.0, 950.0, 110.0
# karst towers: (x, y, base radius, height above the ground, seed). Separate meshes; the terrain gets a talus skirt.
KARST = [(-5000.0, 3700.0, 420.0, 1500.0, 1), (-4300.0, 4500.0, 360.0, 1250.0, 2), (-3000.0, 4350.0, 300.0, 1000.0, 3),
         (1400.0, 3900.0, 380.0, 1300.0, 4), (4900.0, 3200.0, 320.0, 1100.0, 5), (-1500.0, -4100.0, 340.0, 1200.0, 6),
         (-5300.0, -2200.0, 300.0, 900.0, 7), (5700.0, -1300.0, 250.0, 800.0, 8)]
# overhaul 5 (integration): K5, K7 and K8 stand outside the ring and are built in the 3D skybox (make_sky, track K). KARST_ALL keeps all
# eight for the skybox tools (make_sky, sky_review); KARST is what the main map builds (meshes, karst_cut, probes, nav, the script's
# AI karst list, the radar), so a tower that left the map leaves every main-map consumer at once
KARST_SKY = (5, 7, 8)
KARST_ALL = KARST
KARST = [k for k in KARST_ALL if k[4] not in KARST_SKY]
# karst tops you can land on (the three biggest get a flat crown; others are jagged)
# (playtest 14) MV_KARST_FLAT=0: none, they end in a steep summit like the others (mv_karst.summit): no landing disc, no sniper nest up there
CROWN_UP = (220.0, 35.0) if os.environ.get('MV_KARST_SUMMIT', '1') != '0' else (0.0, 0.0)      # (playtest 14) how far the broken crowns (mv_crown) of the towers nobody lands on / the outcrops pass the tops the AI pilots are told
KARST_LANDABLE = (1, 4, 6) if os.environ.get('MV_KARST_FLAT', '1') != '0' else ()

# paddies: terraced cells on the south bank west of the bridge, in river-relative coordinates (x, yr = y - river_y(x))
PADDY_X0, PADDY_X1 = -3500.0, -1800.0
PADDY_YR0, PADDY_YR1 = -1470.0, -560.0       # yr range (negative = south of the river)
PADDY_CELL_X, PADDY_CELL_Y = 425.0, 303.3    # 4 x 3 cells
PADDY_DIKE_HW = 18.0                         # dike half width
PADDY_DIKE_H = 22.0                          # dike top above the cell floor
PADDY_WATER_D = 5.0                          # water depth in a cell
# a second, smaller group on the north bank near the village (looks only; no flag). Overhaul 5 (track W): 200 u east (was -1500..-650):
# the B court's west wall (x -1400) ran through its west column
PADDY2_X0, PADDY2_X1 = -1300.0, -450.0
PADDY2_YR0, PADDY2_YR1 = 420.0, 1026.0
PADDY2_CELL_X, PADDY2_CELL_Y = 425.0, 303.0


def river_y(x):
    """centre line of the river (y for a given x)"""
    x = np.asarray(x, float)
    return 380.0 * np.sin(x / 2000.0 + 0.3) + 140.0 * np.sin(x / 700.0 + 1.7)


def river_dir(x):
    """unit tangent of the centre line"""
    x = np.asarray(x, float)
    dy = 380.0 / 2000.0 * np.cos(x / 2000.0 + 0.3) + 140.0 / 700.0 * np.cos(x / 700.0 + 1.7)
    l = np.sqrt(1 + dy * dy)
    return 1.0 / l, dy / l


BRIDGE_X = 0.0
RIVER_B = float(river_y(BRIDGE_X))       # where the river's centre line crosses the bridge's line (y 251): the roads still end from here
# overhaul 6 integration (critic C5): flag B's pole (BRIDGE_X + FLAG_B_DX, BRIDGE_Y, on the span joint over the pier: the only spot on
# the deck clear of the trusses' top bracing) stood at (50, 251), 4,975 u from the CT base and 4,756 u from the T base (the layout point
# (0, 251): 5,014 / 4,715, 299 u nearer T), and the script evened it out with a hidden per-side capture time. The bridge now moves
# 184 u south along its own line so the joint, and the pole on it, lies on the perpendicular bisector of the two bases: 4,861 u from
# each. Its south span runs over the low south floodplain (the bank line is at y -9), the north one over the channel; the roads keep
# their ends (RIVER_B), so the valley floor, the B court and the trails do not move.
FLAG_B_DX = 50.0
def _bisector_y(x, a=(3900.0, -2900.0), b=(-3900.0, 2900.0)):
    """y on the line of points equidistant from a and b, at x (a, b = CT_BASE, T_BASE, defined below; asserted there)"""
    return (a[0] ** 2 + a[1] ** 2 - b[0] ** 2 - b[1] ** 2 - 2.0 * x * (a[0] - b[0])) / (2.0 * (a[1] - b[1]))
BRIDGE_Y = float(_bisector_y(BRIDGE_X + FLAG_B_DX))
assert _bisector_y(0.0, CT_BASE, T_BASE) is not None and abs(math.hypot(BRIDGE_X + FLAG_B_DX - CT_BASE[0], BRIDGE_Y - CT_BASE[1]) - math.hypot(BRIDGE_X + FLAG_B_DX - T_BASE[0], BRIDGE_Y - T_BASE[1])) < 0.01


# flags (conquest points): letter, name, (x, y). A and B sit where the river geometry puts them.
def _flags():
    # A stands on a paddy dike junction (column line 2, row line 1), not in the water of a cell
    xa = PADDY_X0 + 2 * PADDY_CELL_X
    ya = float(river_y(xa)) + PADDY_YR0 + PADDY_CELL_Y
    yb = BRIDGE_Y           # overhaul 6 integration: the bridge's joint on the bases' bisector (see BRIDGE_Y)
    return [('a', 'Paddies', (xa, ya)), ('b', 'Bridge', (0.0, yb)), ('c', 'Village', VILLAGE),
            ('d', 'Temple', TEMPLE_FLAG), ('e', 'Crash Site', CRASH)]


FLAGS = _flags()
FLAG_R = 350.0           # capture radius
BRIDGE_LEN = 1200.0               # two 600-u truss spans along y, centred on the river
BRIDGE_DECK_Z = 56.0              # top of the deck (flag B stands on it); ramps run down to the road at both ends
BRIDGE_RAMP = 200.0               # length of each approach ramp beyond the span ends
FARM = (FLAGS[0][2][0] + 40.0, FLAGS[0][2][1] - 760.0)      # the farm cluster south of the paddies (dry terrace); 12 Nov review: 120 further south, its flat reached into the bottom paddy row
# small terraces flattened to their centre height: (x, y, flat radius, foot radius)
C123 = (CRASH[0] + 480.0, CRASH[1] + 480.0, 18.0)          # 12 Nov review: 90 further north; the tail stood in road 0's blend (ground 37 u through the floor)          # the fuselage (x, y, yaw): mv_places.crash_site and the flat under its floor
FLATS = [(FARM[0], FARM[1], 330.0, 440.0),
         (BRIDGE_X - 300.0, BRIDGE_Y - BRIDGE_LEN / 2 - 150.0, 170.0, 260.0),          # under the French bunker floor
         (BRIDGE_X, BRIDGE_Y + BRIDGE_LEN / 2 + BRIDGE_RAMP + 150.0, 190.0, 300.0),    # the checkpoint hut
         (C123[0], C123[1], 380.0, 520.0)]                                             # the C-123 cargo floor
# the threshing floor at flag A: the dike junction widened into a dry island (cover at the flag; the paddies around stay open)
ISLAND = (FLAGS[0][2][0], FLAGS[0][2][1], 150.0, 205.0)
# the firebase road comes down a spur of the hill (a ridge filled out along the road, crest falling evenly): the hill itself is 40-45 deg
# at mid height, which no road climbs. (crest start, crest end, crest half width, side slope as rise / run)
SPUR = ((2700.0, -2650.0), (1300.0, -2420.0), 95.0, 0.62)
ROAD_MAX_GRADE = math.tan(math.radians(13.0))             # road and trail profiles are cut / filled to this

# roads: (half width, [(x, y), ...]); trails are narrower
ROADS = [
    (60.0, [(3240.0, -2400.0), (2700.0, -2650.0), (1300.0, -2420.0), (300.0, -2400.0),
            (-100.0, -1600.0), (0.0, RIVER_B - 420.0)]),          # 12 Nov review: down the spur (the old switchback was up to 38 deg)
    (60.0, [(0.0, RIVER_B + 420.0), (-150.0, 1200.0), (-300.0, 2400.0), (-1500.0, 2700.0), (-2700.0, 2750.0), (-3900.0, 2900.0)]),
    # overhaul 5 (track W): out of the B court's east gopura (1400, 900), along the naga causeway (CAUSEWAY) to temple D's west gopura
    # (1750, 900) and into its west court (was (1500, 950) -> (2150, 870), the old temple foot)
    (45.0, [(-200.0, 1400.0), (600.0, 1150.0), (1250.0, 920.0), (1400.0, 900.0), (1750.0, 900.0), (1990.0, 980.0)]),
    # 12 Nov review: both trails used to start inside the paddies and cut their cells; they start at the paddy edge now (dikes lead in)
    (35.0, [(FLAGS[0][2][0], float(river_y(FLAGS[0][2][0])) + PADDY_YR0 - 80.0), (-1200.0, -1950.0), (300.0, -2400.0)]),   # trail A - E, from the south edge under the flag dike
    (35.0, [(PADDY_X1 + 150.0, float(river_y(PADDY_X1 + 150.0)) + PADDY_YR0 + PADDY_CELL_Y), (-1300.0, -800.0), (-200.0, RIVER_B - 420.0)]),   # trail A - bridge, from the east end of the flag dike (150 out: at 80 its blend ate the dike's outer flank)
    # trail village - temple. Overhaul 5 (track W): in through temple D's north gopura (2600, 1900) to the C2 north gate (was
    # (1200, 1900) -> (2250, 1150): it crossed the C3 west wall at (1750, 1507), where there is no gate)
    (35.0, [(-300.0, 2400.0), (1200.0, 1950.0), (2200.0, 2080.0), (2600.0, 2000.0), (2600.0, 1560.0)]),
    (35.0, [(-3900.0, 2900.0), (-3300.0, 1900.0), (-2800.0, 700.0), (-2600.0, float(river_y(-2600.0)) + 420.0)]),   # camp - river north bank
]

# bomb craters on the approaches: (x, y, radius, depth)
_cr = np.random.RandomState(1968)
CRATERS = []
for (cx, cy, n, spread) in ((1400.0, -2000.0, 7, 900.0), (900.0, 1500.0, 6, 800.0), (3100.0, -1800.0, 6, 700.0), (-1200.0, 1500.0, 5, 700.0),
                            (-2200.0, 2400.0, 5, 600.0), (2200.0, -300.0, 4, 600.0), (-3800.0, -2600.0, 4, 700.0)):
    for _ in range(n):
        CRATERS.append((cx + _cr.uniform(-spread, spread), cy + _cr.uniform(-spread * 0.7, spread * 0.7), _cr.uniform(80, 150), _cr.uniform(18, 30)))


CRATERS = [c for c in CRATERS if math.hypot(c[0] - CT_BASE[0], c[1] - CT_BASE[1]) > CT_PLATEAU_R + 380.0
           and math.hypot(c[0] - T_BASE[0], c[1] - T_BASE[1]) > T_PLATEAU_R + 300.0]


# tributary gullies (dry-season creek beds, monsoon mud): (half width, depth, [(x, y)...]) carved into the ground, mud paint
GULLIES = [(42.0, 22.0, [(3080.0, -1700.0), (2900.0, -1500.0), (2500.0, -900.0), (2100.0, float(river_y(2100.0)) - 300.0)]),
           (38.0, 20.0, [(-3950.0, 1800.0), (-3700.0, 1500.0), (-3300.0, 900.0), (-3100.0, float(river_y(-3100.0)) + 300.0)]),
           (30.0, 16.0, [(1900.0, 3300.0), (1500.0, 2500.0), (1100.0, 1700.0), (900.0, float(river_y(900.0)) + 300.0)]),
           (30.0, 16.0, [(-1200.0, -3600.0), (-900.0, -2900.0), (-1500.0, -2300.0), (-1700.0, float(river_y(-1700.0)) - 300.0)])]
# an oxbow lake (old meander) on the south floodplain between A and E: crescent of points, water at WATER_Z
# overhaul 5 (track W): the crescent moved into the B court's south-east quarter, 0.85 of its old size (was (-1700, -1250) .. (-650, -1200)):
# it lay across the court's south-west corner, both walls through the lake. It keeps 76 u clear of road 0's blend and 50 u of the walls
OXBOW = [(241.0, -965.0), (453.0, -1110.0), (709.0, -1160.0), (964.0, -1092.0), (1134.0, -922.0)]
OXBOW_HW, OXBOW_DEPTH = 110.0, 60.0


# ---------------------------------------------------------------- helpers
def _dist(x, y, p):
    return np.hypot(np.asarray(x, float) - p[0], np.asarray(y, float) - p[1])


def _blocks(fn, x, y, n=16384):
    """fn(x, y) -> array or tuple of arrays, for big requests in blocks that fit the processor's cache (point by point the same)"""
    x = np.asarray(x, float); y = np.asarray(y, float)
    if x.size <= n and y.size <= n: return fn(x, y)
    x, y = np.broadcast_arrays(x, y); shp = x.shape; x = x.ravel(); y = y.ravel()
    q = [fn(x[i:i + n], y[i:i + n]) for i in range(0, len(x), n)]
    if isinstance(q[0], tuple): return tuple(np.concatenate(c).reshape(shp) for c in zip(*q))
    return np.concatenate(q).reshape(shp)


_SEG = {}


def seg_dist(x, y, pts):
    """distance from points to a polyline and the parameter (0..1 along the whole line) of the nearest point"""
    return _blocks(lambda x_, y_: _seg_dist(x_, y_, pts), x, y)


def _seg_dist(x, y, pts):
    c = _SEG.get(id(pts)) if type(pts) is list else None      # the line's own numbers, kept while the list is the same
    if c is None or c[0] != pts:
        P = np.asarray(pts, float)
        seg = np.linalg.norm(np.diff(P, axis=0), axis=1); cum = np.concatenate([[0], np.cumsum(seg)])
        c = (list(pts) if type(pts) is list else None, P, seg, cum, [max(float(d @ d), 1e-9) for d in P[1:] - P[:-1]])
        if type(pts) is list:
            if len(_SEG) > 200: _SEG.clear()
            _SEG[id(pts)] = c
    _, P, seg, cum, L2 = c; L = cum[-1]
    # every segment at once; the first of equally near ones wins, as a loop with < would have it
    if len(P) < 2: return np.full(x.shape, 1e9), np.zeros(x.shape)
    sh = (len(P) - 1,) + (1,) * max(x.ndim, y.ndim); ax, ay = P[:-1, 0].reshape(sh), P[:-1, 1].reshape(sh); D = P[1:] - P[:-1]; dx, dy = D[:, 0].reshape(sh), D[:, 1].reshape(sh)
    t = np.clip(((x - ax) * dx + (y - ay) * dy) / np.reshape(L2, sh), 0, 1)
    dist = np.hypot(x - (ax + t * dx), y - (ay + t * dy)); i = np.argmin(dist, 0)
    best = np.take_along_axis(dist, i[None], 0)[0]; t = np.take_along_axis(t, i[None], 0)[0]
    return best, (cum[i] + t * seg[i]) / max(L, 1e-9)


def plateau(x, y, centre, r_flat, r_foot, z, base, warp=0.12, seed=0):
    """lerp the terrain to a flat plateau of height z inside r_flat, falling to the base by r_foot; the rim is warped by noise"""
    d = _dist(x, y, centre)
    ang = np.arctan2(np.asarray(y, float) - centre[1], np.asarray(x, float) - centre[0])
    w = 1.0 + warp * fbm(np.cos(ang) * 2.1, np.sin(ang) * 2.1, seed * 0.37, 3, seed=seed + 40)
    s = 1.0 - smoothstep(r_flat * w, r_foot * w, d)
    s = s * s * (3 - 2 * s)   # ease, so the foot and the rim blend smoothly
    return base + (z - base) * s


# ---------------------------------------------------------------- the ground
def base_terrain(x, y):
    """valley profile + hills + noise, before the river carve and the features"""
    x = np.asarray(x, float); y = np.asarray(y, float)
    yr = y - river_y(x); a = np.abs(yr)
    h = 10.0 + 40.0 * smoothstep(500.0, 1300.0, a) + 200.0 * smoothstep(1300.0, 2800.0, a) + 190.0 * smoothstep(2800.0, 4300.0, a)
    h += 320.0 * smoothstep(4600.0, 6800.0, a)                       # beyond the play space the valley sides keep rising
    # the west end narrows into the gorge, the east end opens into the marsh
    gorge = smoothstep(-4900.0, -6100.0, x)
    h += gorge * 260.0 * smoothstep(180.0, 520.0, a)
    marsh = smoothstep(MARSH_X0, MARSH_X0 + 700.0, x) * (1.0 - smoothstep(700.0, 1000.0, a))
    n_big = fbm(x / 900.0, y / 900.0, 0.3, 4, seed=1)
    n_mid = fbm(x / 260.0, y / 260.0, 0.7, 3, seed=2)
    rough = 0.35 + 0.65 * smoothstep(400.0, 1600.0, a)                 # the floodplain is calmer than the slopes
    h += (18.0 * n_big + 7.0 * n_mid) * rough
    h = h * (1.0 - marsh) + marsh * (-22.0 + 28.0 * fbm(x / 170.0, y / 170.0, 1.1, 3, seed=3))
    return h


def paddy_height(x, yr, x0, x1, yr0, yr1, cx, cy, rows_up, z0):
    """terraced cells: floors stepping up away from the river, dikes between them. Returns (height, inside mask, cell floor z)"""
    x = np.asarray(x, float); yr = np.asarray(yr, float)
    inside = (x >= x0) & (x <= x1) & (yr >= yr0) & (yr <= yr1)
    u = (x - x0) / cx; v = (yr - yr0) / cy
    col = np.floor(u); row = np.floor(v)
    nrow = int(round((yr1 - yr0) / cy))
    ridx = (nrow - 1 - row) if rows_up < 0 else row       # rows_up: which way the terraces climb (away from the river)
    floor = z0 + 8.0 * ridx + 1.5 * col
    du = np.minimum(u - col, col + 1 - u) * cx; dv = np.minimum(v - row, row + 1 - v) * cy
    d = np.minimum(du, dv)                                   # distance to the nearest dike centre line
    # the dike top sits over the higher neighbour's floor
    nb_floor = floor + 8.0 * (dv < du) * (ridx < nrow - 1) * 0 + 0   # placeholder, refined below
    dike = 1.0 - smoothstep(PADDY_DIKE_HW - 6.0, PADDY_DIKE_HW + 10.0, d)
    # near a dike shared with a higher row the floor side rises to that dike's top
    top = floor + PADDY_DIKE_H + 8.0 * ((dv < du) & (((v - row) > 0.5) == (rows_up > 0)) & (ridx < nrow - 1))
    top = np.where(d < PADDY_DIKE_HW + 10.0, top, floor)
    h = floor + (top - floor) * dike - PADDY_WATER_D * (1.0 - dike) * smoothstep(PADDY_DIKE_HW + 10.0, PADDY_DIKE_HW + 40.0, d)
    return h, inside, floor


def features(x, y, h, flats=True):
    """flags' terraces, bases, karst skirts, paddies, roads, craters"""
    x = np.asarray(x, float); y = np.asarray(y, float)
    yr = y - river_y(x)
    # bases and knolls
    h = plateau(x, y, CT_BASE, CT_PLATEAU_R, CT_FOOT_R, CT_Z, h, warp=0.10, seed=11)
    h = plateau(x, y, T_BASE, T_PLATEAU_R, T_FOOT_R, T_Z, h, warp=0.14, seed=12)
    h = plateau(x, y, VILLAGE, VILLAGE_R, VILLAGE_FOOT, VILLAGE_Z, h, warp=0.12, seed=13)
    h = plateau(x, y, CRASH, CRASH_R, CRASH_FOOT, CRASH_Z, h, warp=0.12, seed=14)
    hb = float(base_terrain(*TEMPLE))
    h = plateau(x, y, TEMPLE, TEMPLE_R, TEMPLE_FOOT, hb + TEMPLE_H, h, warp=0.10, seed=15)
    # the firebase road spur: fill only, crest from the plateau rim down to the ground at its end
    (sa, sb, shw, sk) = SPUR
    if 'za' not in _SPUR_Z:
        _SPUR_Z['za'] = CT_Z; _SPUR_Z['zb'] = None
        _SPUR_Z['zb'] = float(features(np.array([sb[0]]), np.array([sb[1]]), base_terrain(np.array([sb[0]]), np.array([sb[1]])), flats=False)[0])
    if _SPUR_Z['zb'] is not None:
        d, u = seg_dist(x, y, [sa, sb])
        crest = _SPUR_Z['za'] + (_SPUR_Z['zb'] - _SPUR_Z['za']) * u
        ridge = crest - np.maximum(d - shw, 0.0) * sk * (1.0 + 0.25 * fbm(x / 210.0, y / 210.0, 6.1, 2, seed=57))
        h = np.maximum(h, ridge)
    # karst skirts (talus cones under the towers)
    for (kx, ky, kr, kh, ks) in KARST:
        d = _dist(x, y, (kx, ky))
        h = h + 140.0 * (1.0 - smoothstep(kr - 60.0, kr + 420.0, d)) * (1.0 + 0.08 * fbm(x / 90.0, y / 90.0, ks, 2, seed=20 + ks))
    # paddies
    for (x0, x1, yr0, yr1, cx, cy, rows_up) in ((PADDY_X0, PADDY_X1, PADDY_YR0, PADDY_YR1, PADDY_CELL_X, PADDY_CELL_Y, -1),
                                               (PADDY2_X0, PADDY2_X1, PADDY2_YR0, PADDY2_YR1, PADDY2_CELL_X, PADDY2_CELL_Y, 1)):
        z0 = 14.0 if rows_up < 0 else 16.0
        ph, inside, _ = paddy_height(x, yr, x0, x1, yr0, yr1, cx, cy, rows_up, z0)
        # blend into the surroundings over 70 u outside the region
        dx = np.maximum(np.maximum(x0 - x, x - x1), 0); dy = np.maximum(np.maximum(yr0 - yr, yr - yr1), 0)
        dout = np.hypot(dx, dy)
        w = 1.0 - smoothstep(0.0, 70.0, dout)
        h = h * (1 - w) + ph * w
    ix, iy, ir0, ir1 = ISLAND
    wi = 1.0 - smoothstep(ir0, ir1, _dist(x, y, (ix, iy)))
    if np.any(wi > 0):
        zi = 14.0 + 8.0 * 1 + 1.5 * 2 + PADDY_DIKE_H + 6.0          # the dike top at the flag junction (row index 1, column 2)
        h = h * (1 - wi) + np.maximum(h, zi) * wi
    # gullies and the oxbow
    for (hw, dep, pts) in GULLIES:
        d, u = seg_dist(x, y, pts)
        prof = (1.0 - smoothstep(hw * 0.3, hw * 1.6, d))
        h = h - dep * prof * prof * (0.7 + 0.3 * fbm(x / 120.0, y / 120.0, 3.3, 2, seed=50))
    d, u = seg_dist(x, y, OXBOW)
    h = h - OXBOW_DEPTH * (1.0 - smoothstep(OXBOW_HW * 0.35, OXBOW_HW * 1.5, d)) ** 1.5
    # craters
    for (cx, cy, r, dep) in CRATERS:
        d = _dist(x, y, (cx, cy)) / r
        bowl = np.where(d < 1.0, -dep * (1.0 - d * d) ** 2, 0.0) + np.where((d > 0.8) & (d < 1.5), dep * 0.18 * np.sin(np.clip((d - 0.8) / 0.7, 0, 1) * np.pi), 0.0)
        h = h + bowl
    if flats:
        for k, (fx, fy, r0, r1) in enumerate(FLATS):
            if k not in _FLAT_Z:
                _FLAT_Z[k] = float(features(np.array([fx]), np.array([fy]), base_terrain(np.array([fx]), np.array([fy])), flats=False)[0])
            w = 1.0 - smoothstep(r0, r1, _dist(x, y, (fx, fy)))
            h = h * (1 - w) + _FLAT_Z[k] * w
    return h


_FLAT_Z = {}
_SPUR_Z = {}


def _road_profile(pts, hw, k=0):
    """heights along a road: the carved terrain sampled at the vertices and smoothed, so the road climbs gently"""
    P = np.asarray(pts, float)
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1); cum = np.concatenate([[0], np.cumsum(seg)])
    n = max(8, int(cum[-1] / 60))
    t = np.linspace(0, cum[-1], n + 1)
    xs = np.interp(t, cum, P[:, 0]); ys = np.interp(t, cum, P[:, 1])
    z = carved(xs, ys, roads=k)             # the ground with the roads listed before this one: a branch starts at the height of the road it leaves
    z = np.convolve(np.pad(z, 3, mode='edge'), np.ones(7) / 7, mode='valid')
    # grade limit: the mean of the fill envelope (never steeper going down) and the cut envelope (never steeper going up); both are
    # ROAD_MAX_GRADE-Lipschitz, so is their mean, and it equals the ground wherever the ground is gentle enough already
    k = ROAD_MAX_GRADE; D = np.abs(t[:, None] - t[None, :])
    hi = (z[None, :] - k * D).max(1); lo = (z[None, :] + k * D).min(1)
    z = 0.5 * (hi + lo)
    return cum[-1], t, z


_ROAD_CACHE = {}


def roads_apply(x, y, h, upto=None):
    x = np.asarray(x, float); y = np.asarray(y, float)
    yr = y - river_y(x)                                   # no road or trail reshapes a paddy cell (they end at the paddy edge)
    keep = 1.0 - (((x > PADDY_X0 - 20) & (x < PADDY_X1 + 20) & (yr > PADDY_YR0 - 20) & (yr < PADDY_YR1 + 20)) |
                  ((x > PADDY2_X0 - 20) & (x < PADDY2_X1 + 20) & (yr > PADDY2_YR0 - 20) & (yr < PADDY2_YR1 + 20))).astype(float)
    wmax = np.zeros(x.shape)
    for k, (hw, pts) in enumerate(ROADS):
        if upto is not None and k >= upto: break
        if k not in _ROAD_CACHE: _ROAD_CACHE[k] = _road_profile(pts, hw, k)
        L, t, z = _ROAD_CACHE[k]
        d, u = seg_dist(x, y, pts)
        zr = np.interp(u * L, t, z)
        w = (1.0 - smoothstep(hw, hw * 2.3, d)) * keep * (1.0 - wmax)      # a branch never reshapes the road it leaves
        h = h * (1 - w) + zr * w
        wmax = np.maximum(wmax, 1.0 - smoothstep(hw, hw * 1.6, d))
    return h


# overhaul 7 falls pass (skink52: "the waterfall doesn't appear to intersect with the actual water ... or if it does, it does it behind
# the ground mesh"): the plunge pool was a 400-u slot. The curtain's foot (dy +-196) landed on the shore at both ends (the water at the
# plunge line only reached dy -188 / +208) and the bank brows (+5..+90 u) hid the foot from the banks. plunge_basin() widens the pool
# under and in front of the fall into a round basin with low beaches; it never touches the shelf behind the fall (x < FALL_X + 100; the
# ground beside the lip front at |dy| > 236 drops up to 4 u). The blend reaches |dy| 350: mv_places boulder 4's footing drops 11 u,
# boulder 3's 1 u (review, 21 Dec). MV_PLUNGE_BASIN=0 turns it off.
PLUNGE = (FALL_X + 235.0, 320.0, 125.0, 292.0)  # centre x, half-axis downstream, half-axis upstream, half-axis across (u)
PLUNGE_P = 3.0                                  # superellipse exponent: flatter sides, so the basin is full width at the plunge line
PLUNGE_ON = os.environ.get('MV_PLUNGE_BASIN', '1') != '0'


def plunge_basin(x, y, h):
    """lower the ground round the foot of the fall to a bowl: floor WATER_Z - 30 inside, a beach rising to WATER_Z + 40 at the rim,
    blended out to the old ground over r 1.0 .. 1.2 (r = 1 on the superellipse PLUNGE). Only ever lowers."""
    px, axf, axb, ay = PLUNGE
    yr = y - river_y(x); u = (x - px) / np.where(x > px, axf, axb)
    r = (np.abs(u) ** PLUNGE_P + np.abs(yr / ay) ** PLUNGE_P) ** (1.0 / PLUNGE_P)
    bowl = WATER_Z - 30.0 + 70.0 * smoothstep(0.58, 1.15, r)
    return h - np.maximum(0.0, h - bowl) * (1.0 - smoothstep(1.0, 1.2, r))


def carved(x, y, roads=True):
    """terrain after the river carve (the ground players stand on, roads optional)"""
    x = np.asarray(x, float); y = np.asarray(y, float)
    h = features(x, y, base_terrain(x, y))
    yr = y - river_y(x); a = np.abs(yr)
    # river bed: upstream of the fall the whole channel is FALL_H higher; a plunge pool right below the fall
    up = smoothstep(FALL_X + 24.0, FALL_X - 24.0, x) * FALL_H
    pool = -22.0 * smoothstep(FALL_X + 330.0, FALL_X + 40.0, x) * smoothstep(FALL_X - 20.0, FALL_X + 20.0, x)
    deep = 12.0 + (CHANNEL_D - 12.0) * (1.0 - smoothstep(30.0, 135.0, a))
    deep = deep * (1.0 - 0.6 * smoothstep(MARSH_X0, MARSH_X0 + 800.0, x))
    ford = 6.0 + (FORD_D - 6.0) * (1.0 - smoothstep(60.0, 150.0, a))
    wf = np.zeros(np.shape(x))
    for (fx, fh) in FORDS: wf = np.maximum(wf, 1.0 - smoothstep(fh - 70.0, fh + 50.0, np.abs(x - fx)))
    bed = WATER_Z - (deep * (1.0 - wf) + ford * wf) + up + pool
    bank = smoothstep(RIVER_HW, BANK_W, a)
    hb = np.maximum(h, bed + 22.0 + up * 0)       # the floodplain never sits below the bank top
    hr = bed * (1 - bank) + hb * bank
    h = np.where(a < BANK_W, hr, h)
    if PLUNGE_ON: h = plunge_basin(x, y, h)       # overhaul 7 falls pass: the plunge pool's basin (above)
    # marsh pools east: let the ground dip under the water
    if roads is True: h = roads_apply(x, y, h)
    elif roads: h = roads_apply(x, y, h, upto=int(roads))        # roads = k: only the first k roads (0 / False: none)
    return h


_DETAIL = None


def detail_field():
    """the Field from tools/data/detail.png (docs/IMAGE_TERRAIN.md), or None if make_detail.py has not run"""
    global _DETAIL
    if _DETAIL is None:
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'detail.png')
        if os.path.isfile(p):
            import terrain_img
            _DETAIL = terrain_img.Field.load(p)
        else:
            _DETAIL = False
    return _DETAIL or None


def detail(x, y):
    """eroded relief added to the designed ground; exactly 0 on flags, bases, roads, paddies and water.
    Overhaul 5 (track W): tools/data/detail.png was eroded on the 18 Nov layout. Where overhaul 5 moved a protected feature (the north
    paddies, the oxbow, roads 2 and 5 and the causeway, the temple knoll, flag D) _detail_keep zeroes it there, with a 48-u feather, so
    the moved features stay as flat as make_detail.py would have left them without eroding the whole valley again. The old places keep
    their zero relief (smooth ground). A later make_detail.py run protects the new places itself (it reads these constants)."""
    f = detail_field()
    if f is None: return np.zeros(np.shape(x))
    return f(x, y) * _detail_keep(x, y)


def _detail_keep(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float); keep = np.ones(np.broadcast(x, y).shape)
    if keep.size == 0: return keep
    for (x0, y0, x1, y1), fn in _DETAIL_GUARDS:
        m = (x >= x0) & (x <= x1) & (y >= y0) & (y <= y1)
        if m.any(): keep = np.where(m, np.minimum(keep, fn(x, y)), keep)
    return keep


def _guard_path(hw, pts):
    P = np.asarray(pts, float); r = hw + 48.0
    def fn(x, y): return smoothstep(hw, r, seg_dist(x, y, pts)[0])
    return (P[:, 0].min() - r, P[:, 1].min() - r, P[:, 0].max() + r, P[:, 1].max() + r), fn


def _guard_disc(cx, cy, r0):
    def fn(x, y): return smoothstep(r0, r0 + 48.0, _dist(x, y, (cx, cy)))
    return (cx - r0 - 48.0, cy - r0 - 48.0, cx + r0 + 48.0, cy + r0 + 48.0), fn


def _guard_paddy2():
    def fn(x, y):
        yr = y - river_y(x)
        dx = np.maximum(np.maximum(PADDY2_X0 - 110.0 - x, x - PADDY2_X1 - 110.0), 0.0)
        dy = np.maximum(np.maximum(PADDY2_YR0 - 110.0 - yr, yr - PADDY2_YR1 - 110.0), 0.0)
        return smoothstep(0.0, 48.0, np.hypot(dx, dy))
    ry = river_y(np.linspace(PADDY2_X0, PADDY2_X1, 32))
    return (PADDY2_X0 - 160.0, float(ry.min()) + PADDY2_YR0 - 160.0, PADDY2_X1 + 160.0, float(ry.max()) + PADDY2_YR1 + 160.0), fn


# the same margins as make_detail.protect_mask
_DETAIL_GUARDS = [_guard_paddy2(), _guard_path(OXBOW_HW * 1.6, OXBOW), _guard_path(ROADS[2][0] * 2.3 + 32.0, ROADS[2][1]),
                  _guard_path(ROADS[5][0] * 2.3 + 32.0, ROADS[5][1]), _guard_disc(TEMPLE[0], TEMPLE[1], TEMPLE_R * 1.10 + 60.0),
                  _guard_disc(FLAGS[3][2][0], FLAGS[3][2][1], 500.0)]


def height_base(x, y):
    """the designed ground (what make_detail.py erodes; never includes the detail layer)"""
    return carved(x, y, roads=True)


def height_ref(x, y):
    """height() spelled out: the designed ground + the eroded detail layer; overhaul 5: the moat is cut outside the ring wall"""
    h = height_base(x, y) + detail(x, y)
    return moat_cut(x, y, h)


# ---------------------------------------------------------------- height() in a hurry (22 Dec 2026)
# The generator asks for the ground at 1 to 50 points several hundred thousand times; spelled out, one such call is about 60 noise
# octaves and 60 feature passes (10 ms), nearly all of it numpy's overhead. _height_n gives the same bits: every feature that is flat 0
# at a point is skipped there (its box below reaches past where its weight ends), the noise octaves run in one pass
# (noise.fbm_stack), and short requests are remembered. A change to base_terrain / features / roads_apply / carved must be made in both:
# `python layout.py check-height` compares them. MV_FAST_HEIGHT=0 = spelled out.
FAST_HEIGHT = os.environ.get('MV_FAST_HEIGHT', '1') != '0'
_FBM_MAX = 2.8                          # |fbm| stays under this (unit gradients: 1.6 x sqrt 3)
_HMEMO, _HMEMO_N, _HMEMO_CAP = {}, 64, 300000
_HF = {}


def _disc(p, r): return (p[0] - r, p[1] - r, p[0] + r, p[1] + r)


def _pbox(pts, r):
    P = np.asarray(pts, float); return (float(P[:, 0].min()) - r, float(P[:, 1].min()) - r, float(P[:, 0].max()) + r, float(P[:, 1].max()) + r)


def _hf_init():
    height_ref(np.zeros(1), np.zeros(1))                       # fills _SPUR_Z, _FLAT_Z, _ROAD_CACHE and the detail field
    hb = float(base_terrain(*TEMPLE))
    _HF['plateaus'] = [(c, r0, r1, z, w, sd, _disc(c, r1 * (1.0 + _FBM_MAX * w))) for c, r0, r1, z, w, sd in (
        (CT_BASE, CT_PLATEAU_R, CT_FOOT_R, CT_Z, 0.10, 11), (T_BASE, T_PLATEAU_R, T_FOOT_R, T_Z, 0.14, 12), (VILLAGE, VILLAGE_R, VILLAGE_FOOT, VILLAGE_Z, 0.12, 13),
        (CRASH, CRASH_R, CRASH_FOOT, CRASH_Z, 0.12, 14), (TEMPLE, TEMPLE_R, TEMPLE_FOOT, hb + TEMPLE_H, 0.10, 15))]
    _HF['gullies'] = [(hw, dep, pts, _pbox(pts, hw * 1.6)) for hw, dep, pts in GULLIES]
    _HF['roads'] = [(hw, pts, _pbox(pts, hw * 2.3)) for hw, pts in ROADS]
    _HF['craters'] = [(cx, cy, r, dep, _disc((cx, cy), 1.5 * r)) for cx, cy, r, dep in CRATERS]
    _HF['oxbow'] = _pbox(OXBOW, OXBOW_HW * 1.5)


def _height_n(x, y):
    """height at 1-D float arrays x, y"""
    if 'plateaus' not in _HF: _hf_init()
    n = len(x); bx0, bx1, by0, by1 = float(x.min()), float(x.max()), float(y.min()), float(y.max())
    ALL = slice(None)

    def near(b):
        """the points inside the box b: None, all of them, or their indices"""
        if bx1 < b[0] or bx0 > b[2] or by1 < b[1] or by0 > b[3]: return None
        if n <= 8: return ALL
        k = np.nonzero((x >= b[0]) & (x <= b[2]) & (y >= b[1]) & (y <= b[3]))[0]
        return None if not len(k) else ALL if len(k) == n else k
    yr = y - river_y(x); a = np.abs(yr)
    # ---- base_terrain
    h = 10.0 + 40.0 * smoothstep(500.0, 1300.0, a) + 200.0 * smoothstep(1300.0, 2800.0, a) + 190.0 * smoothstep(2800.0, 4300.0, a)
    h += 320.0 * smoothstep(4600.0, 6800.0, a)
    if bx0 < -4900.0: h += smoothstep(-4900.0, -6100.0, x) * 260.0 * smoothstep(180.0, 520.0, a)
    n_big, n_mid = noise.fbm_stack(((x / 900.0, y / 900.0, 0.3, 4, 1), (x / 260.0, y / 260.0, 0.7, 3, 2)))
    h += (18.0 * n_big + 7.0 * n_mid) * (0.35 + 0.65 * smoothstep(400.0, 1600.0, a))
    if bx1 > MARSH_X0:
        marsh = smoothstep(MARSH_X0, MARSH_X0 + 700.0, x) * (1.0 - smoothstep(700.0, 1000.0, a)); k = np.nonzero(marsh)[0]
        if len(k):
            m = marsh[k]; xk, yk = x[k], y[k]
            h[k] = h[k] * (1.0 - m) + m * (-22.0 + 28.0 * noise.fbm_stack(((xk / 170.0, yk / 170.0, 1.1, 3, 3),))[0])
    # ---- features
    for c, r0, r1, z, warp, sd, b in _HF['plateaus']:
        k = near(b)
        if k is None: continue
        xk, yk = x[k], y[k]; d = _dist(xk, yk, c)
        ang = np.arctan2(yk - c[1], xk - c[0])
        w = 1.0 + warp * noise.fbm_stack(((np.cos(ang) * 2.1, np.sin(ang) * 2.1, sd * 0.37, 3, sd + 40),))[0]
        s = 1.0 - smoothstep(r0 * w, r1 * w, d); s = s * s * (3 - 2 * s)
        h[k] = h[k] + (z - h[k]) * s
    (sa, sb, shw, sk) = SPUR
    if _SPUR_Z['zb'] is not None:
        d, u = seg_dist(x, y, [sa, sb]); top = max(_SPUR_Z['za'], _SPUR_Z['zb'])
        k = np.nonzero(top - np.maximum(d - shw, 0.0) * sk * (1.0 - 0.25 * _FBM_MAX) > h - 1.0)[0]
        if len(k):
            crest = _SPUR_Z['za'] + (_SPUR_Z['zb'] - _SPUR_Z['za']) * u[k]
            h[k] = np.maximum(h[k], crest - np.maximum(d[k] - shw, 0.0) * sk * (1.0 + 0.25 * noise.fbm_stack(((x[k] / 210.0, y[k] / 210.0, 6.1, 2, 57),))[0]))
    for (kx, ky, kr, kh, ks) in KARST:
        k = near((kx - kr - 420.0, ky - kr - 420.0, kx + kr + 420.0, ky + kr + 420.0))
        if k is None: continue
        xk, yk = x[k], y[k]
        h[k] = h[k] + 140.0 * (1.0 - smoothstep(kr - 60.0, kr + 420.0, _dist(xk, yk, (kx, ky)))) * (1.0 + 0.08 * noise.fbm_stack(((xk / 90.0, yk / 90.0, ks, 2, 20 + ks),))[0])
    for (x0, x1, yr0, yr1, cx, cy, rows_up) in ((PADDY_X0, PADDY_X1, PADDY_YR0, PADDY_YR1, PADDY_CELL_X, PADDY_CELL_Y, -1),
                                               (PADDY2_X0, PADDY2_X1, PADDY2_YR0, PADDY2_YR1, PADDY2_CELL_X, PADDY2_CELL_Y, 1)):
        if bx1 < x0 - 70.0 or bx0 > x1 + 70.0: continue
        dx = np.maximum(np.maximum(x0 - x, x - x1), 0); dy = np.maximum(np.maximum(yr0 - yr, yr - yr1), 0)
        w = 1.0 - smoothstep(0.0, 70.0, np.hypot(dx, dy)); k = np.nonzero(w)[0]
        if not len(k): continue
        ph = paddy_height(x[k], yr[k], x0, x1, yr0, yr1, cx, cy, rows_up, 14.0 if rows_up < 0 else 16.0)[0]
        h[k] = h[k] * (1 - w[k]) + ph * w[k]
    ix, iy, ir0, ir1 = ISLAND
    k = near((ix - ir1, iy - ir1, ix + ir1, iy + ir1))
    if k is not None:
        wi = 1.0 - smoothstep(ir0, ir1, _dist(x[k], y[k], (ix, iy)))
        h[k] = h[k] * (1 - wi) + np.maximum(h[k], 14.0 + 8.0 * 1 + 1.5 * 2 + PADDY_DIKE_H + 6.0) * wi
    for hw, dep, pts, b in _HF['gullies']:
        k = near(b)
        if k is None: continue
        xk, yk = x[k], y[k]; d, u = seg_dist(xk, yk, pts)
        prof = (1.0 - smoothstep(hw * 0.3, hw * 1.6, d))
        if prof.any(): h[k] = h[k] - dep * prof * prof * (0.7 + 0.3 * noise.fbm_stack(((xk / 120.0, yk / 120.0, 3.3, 2, 50),))[0])
    k = near(_HF['oxbow'])
    if k is not None:
        d, u = seg_dist(x[k], y[k], OXBOW)
        h[k] = h[k] - OXBOW_DEPTH * (1.0 - smoothstep(OXBOW_HW * 0.35, OXBOW_HW * 1.5, d)) ** 1.5
    for cx, cy, r, dep, b in _HF['craters']:
        k = near(b)
        if k is None: continue
        d = _dist(x[k], y[k], (cx, cy)) / r
        h[k] = h[k] + (np.where(d < 1.0, -dep * (1.0 - d * d) ** 2, 0.0) + np.where((d > 0.8) & (d < 1.5), dep * 0.18 * np.sin(np.clip((d - 0.8) / 0.7, 0, 1) * np.pi), 0.0))
    for q, (fx, fy, r0, r1) in enumerate(FLATS):
        k = near((fx - r1, fy - r1, fx + r1, fy + r1))
        if k is None: continue
        w = 1.0 - smoothstep(r0, r1, _dist(x[k], y[k], (fx, fy)))
        h[k] = h[k] * (1 - w) + _FLAT_Z[q] * w
    # ---- carved: the river bed
    k = np.nonzero(a < BANK_W)[0]
    if len(k):
        xk, ak = x[k], a[k]
        up = smoothstep(FALL_X + 24.0, FALL_X - 24.0, xk) * FALL_H
        pool = -22.0 * smoothstep(FALL_X + 330.0, FALL_X + 40.0, xk) * smoothstep(FALL_X - 20.0, FALL_X + 20.0, xk)
        deep = 12.0 + (CHANNEL_D - 12.0) * (1.0 - smoothstep(30.0, 135.0, ak))
        deep = deep * (1.0 - 0.6 * smoothstep(MARSH_X0, MARSH_X0 + 800.0, xk))
        ford = 6.0 + (FORD_D - 6.0) * (1.0 - smoothstep(60.0, 150.0, ak))
        wf = np.zeros(len(k))
        for (fx, fh) in FORDS: wf = np.maximum(wf, 1.0 - smoothstep(fh - 70.0, fh + 50.0, np.abs(xk - fx)))
        bed = WATER_Z - (deep * (1.0 - wf) + ford * wf) + up + pool
        bank = smoothstep(RIVER_HW, BANK_W, ak)
        h[k] = bed * (1 - bank) + np.maximum(h[k], bed + 22.0 + up * 0) * bank
    if PLUNGE_ON:
        px, axf, axb, ay = PLUNGE
        k = np.nonzero((x > px - 1.21 * axb) & (x < px + 1.21 * axf) & (a < 1.21 * ay))[0]
        if len(k): h[k] = plunge_basin(x[k], y[k], h[k])
    # ---- roads_apply
    keep = wmax = None
    for q, (hw, pts, b) in enumerate(_HF['roads']):
        k = near(b)
        if k is None: continue
        if keep is None:
            keep = 1.0 - (((x > PADDY_X0 - 20) & (x < PADDY_X1 + 20) & (yr > PADDY_YR0 - 20) & (yr < PADDY_YR1 + 20)) |
                          ((x > PADDY2_X0 - 20) & (x < PADDY2_X1 + 20) & (yr > PADDY2_YR0 - 20) & (yr < PADDY2_YR1 + 20))).astype(float)
            wmax = np.zeros(n)
        L, t, z = _ROAD_CACHE[q]
        d, u = seg_dist(x[k], y[k], pts)
        zr = np.interp(u * L, t, z)
        w = (1.0 - smoothstep(hw, hw * 2.3, d)) * keep[k] * (1.0 - wmax[k])
        h[k] = h[k] * (1 - w) + zr * w
        wmax[k] = np.maximum(wmax[k], 1.0 - smoothstep(hw, hw * 1.6, d))
    # ---- height
    f = detail_field()
    if f is not None: h = h + f(x, y) * _detail_keep(x, y)
    return moat_cut(x, y, h)


def height(x, y):
    """final ground height = the designed ground + the eroded detail layer; overhaul 5: the moat is cut outside the ring wall"""
    if not FAST_HEIGHT: return height_ref(x, y)
    x = np.asarray(x, float); y = np.asarray(y, float)
    if x.shape != y.shape: x, y = np.broadcast_arrays(x, y)
    shp = x.shape; x = x.ravel(); y = y.ravel(); n = len(x)
    if n == 0: return np.zeros(shp)
    if n <= _HMEMO_N:
        if _HF.get('plunge') is not PLUNGE_ON: _HMEMO.clear(); _HF['plunge'] = PLUNGE_ON      # (mv_waterfall's check turns it off for a look)
        keys = list(zip(x.tolist(), y.tolist())); v = [_HMEMO.get(q) for q in keys]
        if None in v:
            v = _height_n(x, y)
            if len(_HMEMO) > _HMEMO_CAP: _HMEMO.clear()
            _HMEMO.update(zip(keys, v.tolist()))
        h = np.array(v, float)
    elif n <= 4096: h = _height_n(x, y)
    else: h = np.concatenate([_height_n(x[i:i + 4096], y[i:i + 4096]) for i in range(0, n, 4096)])
    return h.reshape(shp) if shp else h[0]


def check_height(n=300000):
    """height() against height_ref(): random points over the terrain, every feature's surroundings, lattice corners; -> points that differ"""
    rng = np.random.RandomState(5); P = [rng.uniform((-TERRAIN_X - 200, -TERRAIN_Y - 200), (TERRAIN_X + 200, TERRAIN_Y + 200), (n, 2))]
    c = [CT_BASE, T_BASE, VILLAGE, CRASH, TEMPLE, ISLAND[:2], (PLUNGE[0], float(river_y(PLUNGE[0])))] + [q[:2] for q in KARST + list(CRATERS) + FLATS]
    c += [p for q in ROADS for p in q[1]] + [p for q in GULLIES for p in q[2]] + OXBOW + [(q, float(river_y(q))) for q in np.arange(-7000.0, 7001.0, 500.0)]
    for r in (60.0, 700.0): P.append(np.repeat(np.asarray(c, float), 400, 0) + rng.normal(0.0, r, (400 * len(c), 2)))
    P.append(np.stack(np.meshgrid(np.arange(-7168.0, 7169.0, 64.0), np.arange(-6144.0, 6145.0, 64.0)), -1).reshape(-1, 2)); P = np.concatenate(P)
    ref = np.concatenate([height_ref(P[i:i + 4096, 0], P[i:i + 4096, 1]) for i in range(0, len(P), 4096)])
    bad = int((height(P[:, 0], P[:, 1]) != ref).sum())
    k = rng.choice(len(P), 6000, replace=False)                # one, four and nine at a time: the short path
    one = [height(P[i, 0], P[i, 1]) for i in k[:2000]] + [v for i in range(2000, 4000, 4) for v in height(P[k[i:i + 4], 0], P[k[i:i + 4], 1])]
    one += [v for i in range(4000, 5998, 9) for v in height(P[k[i:i + 9], 0], P[k[i:i + 9], 1])]
    bad += int((np.array(one) != ref[k[:len(one)]]).sum())
    print('height: %d points, %d differ from height_ref' % (len(P) + len(one), bad)); return bad


# ================================================================ overhaul 5 (track W): the walled valley
# OVERHAUL_5.md 4.2, layout "LEAD A": an Angkor Thom style outer ring (640 u) with a moat outside it, the B court round the bridge flag
# (480 u, Angkor Wat's second enclosure) and the naga causeway from its east gopura to temple D's west gopura. Every wall body is a
# world mesh (tools/mv_khmer.py, placed by mv_places.walls()): only world geometry blocks vis, props never do (cs2-gotchas 212 / 215).
# Temple D's own C3 / C2 enclosures are track D's (tools/mv_temple.py); they can use mv_khmer.wall_run.
RING = [(-5800.0, -1500.0), (-3000.0, -4600.0), (5600.0, -4600.0), (5600.0, 1500.0), (3000.0, 4600.0), (-5800.0, 4600.0)]   # convex, CCW
RING_H, RING_T = 640.0, 96.0           # over the highest ground of each bay; thickness
B_COURT = (-1400.0, -1500.0, 1400.0, 1500.0)
B_COURT_H, B_COURT_T = 480.0, 64.0
WALL_BAY = 512.0                       # wall bodies are cut into bays at most this long; each bay's top follows its own highest ground
WALL_FOOT = 64.0                       # a body goes this far under the lowest ground of its bay
# KARST_SKY (5, 7, 8; with KARST above): the towers outside the ring (skybox silhouettes, track K); the ring does not stop at them
GATE_HW = 96.0                         # half width of a land gopura passage (192 u; the roads are 70-120 wide)
GATE_H = 224.0                         # its clear height over the road
WATER_GATE_HW = 270.0                  # half width of a water gate: the channel and both banks pass under the arch
WATER_GATE_CLEAR = 150.0               # the arch is solid from this far over the water (OVERHAUL_5 4.2)
GOPURA_HL = {'ring': 288.0, 'court': 240.0}     # half length along the wall of a gopura body (land gates)
CAUSEWAY = [(1400.0, 900.0), (1750.0, 900.0)]   # on ROADS[2]: B court east gopura -> temple D west gopura (1750, 900)
CAUSEWAY_HW, CAUSEWAY_H = 128.0, 20.0           # deck half width; deck top over the road (ramps at both ends)
MOAT_BERM, MOAT_W, MOAT_BANK, MOAT_DEPTH, MOAT_REACH = 96.0, 600.0, 192.0, 40.0, 768.0


def ring_edges():
    """[(a, b, unit along, unit outward normal, length)] of the ring polygon"""
    out = []
    for i in range(len(RING)):
        a = np.array(RING[i], float); b = np.array(RING[(i + 1) % len(RING)], float)
        d = b - a; l_ = float(np.linalg.norm(d)); u = d / l_
        out.append((a, b, u, np.array([u[1], -u[0]]), l_))
    return out


_RING_E = ring_edges()


def ring_dist(x, y):
    """signed distance from the ring wall's centre line: > 0 outside (max over the edge planes: mitred, exact along the sides)"""
    x = np.asarray(x, float); y = np.asarray(y, float)
    d = None
    for (a, b, u, n, l_) in _RING_E:
        q = (x - a[0]) * n[0] + (y - a[1]) * n[1]; d = q if d is None else np.maximum(d, q)
    return d


def in_ring(x, y, margin=0.0):
    """inside the ring wall, at least `margin` from its centre line (props, nav, the script's on-foot rule)"""
    return ring_dist(x, y) < -margin


# overhaul 6 W2 (OVERHAUL_6 W2.3, Playtest 7: "shrink the foot-playable area, preferably with rubble and destroyed walls"): the FOOT line.
# The ring wall stays where it is (and so does the helicopter box, AIR_HARD 600); a line of collapsed walls and rubble fields
# (tools/mv_ruins.py, player clips behind them) stands 350 u inside the straight sides and 450 u inside the two chamfers, with
# corner cuts at the south-east (the firebase's back) and the north-west (between karst 1 and 2). It keeps the river's two ends
# whole: the waterfall, its pool and the shelf behind it (west), the intact PBR and the marsh channel (east) stay in play up to the
# ring. Foot area 13.6 % smaller (50-u grid count inside the ring wall). Everything between the FOOT line and the ring is the freed band: no props (the jungle
# rule cuts them, mv_places.World.ring_keep), no nav. CCW, vertices; the edges on the ring itself are the river notches' outer sides.
FOOT_W2 = [(-5450.0, -1216.0), (-2709.0, -4250.0), (4400.0, -4250.0), (5250.0, -3400.0), (5250.0, -560.0), (5600.0, -560.0), (5600.0, 520.0),
           (5250.0, 520.0), (5250.0, 1217.0), (2706.0, 4250.0), (-4700.0, 4250.0), (-5450.0, 3500.0), (-5450.0, 300.0), (-5800.0, 300.0),
           (-5800.0, -760.0), (-5450.0, -760.0)]
# round 6 J1 (PLAN_R6 1, design B; skink52 22 Dec: "shrink the foot-playable space in the map corners without T/CT spawns, corners stay
# open for helicopter flight"): the two chamfer edges with no base (SW and NE; CT is SE, T is NW) bend inward. Each inner end stays
# where it was (the waterfall shelf and pool SW, the marsh notch NE stay whole); each outer end runs to the outer base of a karst tower,
# which is the bastion (SW: karst 6's west base, NE: karst 4's east base; their crowns stay heli-only landing spots in the band). Foot
# area 83.02 -> 79.44 M u2 (-4.3 %: SW -1.96, NE -1.62), on top of W2's -13.6 %. The ring, the air box and heliBounds are unchanged:
# helicopters move by script, so the band's player clip does not stop them. Lost: the high corner sniper perches (no objective near);
# no base-to-flag route uses the corners. Every flag, spawn, road, trail, gully, paddy, portal, aid post and interior keeps > 400 u
# inside (the farm flat 280). FOOT_NATURAL: these six edges get the natural style in mv_ruins.foot_line (karst boulders and rubble
# mounds, light walls only). MV_FOOT_CORNERS=0: the W2 line (FOOT_W2) as built in gen 8.
FOOT_CORNERS = os.environ.get('MV_FOOT_CORNERS', '1') != '0'
_SW_CUT = [(-5450.0, -1216.0), (-4600.0, -1700.0), (-3150.0, -2850.0), (-1900.0, -4250.0)]
_NE_CUT = [(5250.0, 1217.0), (4500.0, 1700.0), (3150.0, 3000.0), (1840.0, 4250.0)]


def _foot_cut(F):
    out = []
    for p in F:
        if p == (-5450.0, -1216.0): out += _SW_CUT
        elif p == (5250.0, 1217.0): out += _NE_CUT
        elif p in ((-2709.0, -4250.0), (2706.0, 4250.0)): continue
        else: out.append(p)
    return out


FOOT = _foot_cut(FOOT_W2) if FOOT_CORNERS else list(FOOT_W2)
FOOT_NATURAL = ({(a, b) for cut in (_SW_CUT, _NE_CUT) for a, b in zip(cut[:-1], cut[1:])} if FOOT_CORNERS else set())


def foot_dist(x, y):
    """signed distance from the FOOT line (< 0 inside the foot area, > 0 in the freed band or beyond)"""
    return _blocks(_foot_dist, x, y)


def _foot_dist(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float)
    best = np.full(np.broadcast(x, y).shape, 1e18); inside = np.zeros(best.shape, bool)
    n = len(FOOT)
    for i in range(n):
        (ax, ay), (bx, by) = FOOT[i], FOOT[(i + 1) % n]
        ex, ey = bx - ax, by - ay
        t = np.clip(((x - ax) * ex + (y - ay) * ey) / (ex * ex + ey * ey), 0.0, 1.0)
        best = np.minimum(best, np.hypot(x - ax - t * ex, y - ay - t * ey))
        inside ^= ((ay > y) != (by > y)) & (x < ex * (y - ay) / (ey + 1e-12) + ax)
    return np.where(inside, -best, best)


def in_foot(x, y, margin=0.0):
    return foot_dist(x, y) < -margin


def foot_lines():
    """the FOOT edges that are not on the ring wall: [(a, b)] (each gets collapsed walls and rubble, mv_ruins.foot_line)"""
    out = []
    for i in range(len(FOOT)):
        a, b = FOOT[i], FOOT[(i + 1) % len(FOOT)]
        if abs(float(ring_dist(*a))) < 1.0 and abs(float(ring_dist(*b))) < 1.0: continue
        out.append((a, b))
    return out

def in_court(x, y, margin=0.0):
    x0, y0, x1, y1 = B_COURT
    x = np.asarray(x, float); y = np.asarray(y, float)
    return (x > x0 + margin) & (x < x1 - margin) & (y > y0 + margin) & (y < y1 - margin)


def _crossing(pts, axis, value, lo, hi):
    """where a polyline crosses the line {axis = value} between lo and hi on the other axis: the other coordinate, or None"""
    o = 1 - axis
    for p, q in zip(pts[:-1], pts[1:]):
        if (p[axis] - value) * (q[axis] - value) <= 0 and p[axis] != q[axis]:
            t = (value - p[axis]) / (q[axis] - p[axis]); c = p[o] + t * (q[o] - p[o])
            if lo <= c <= hi: return float(c)
    return None


def ring_gates():
    """the ring's gopuras: (name, (x, y), edge index, kind). 'blind': a false gate (a sealed gopura; no road leaves the valley), on the
    village's north axis, the crash site's south axis and the middle of both chamfers. 'water': where the river crosses the west wall
    (above the waterfall: the fall and its pool stay inside, x -5600) and the east wall (into the marsh)."""
    e = _RING_E
    mid = lambda i: tuple(((e[i][0] + e[i][1]) / 2).tolist())
    return [('ring_n', (VILLAGE[0], 4600.0), 4, 'blind'), ('ring_s', (CRASH[0], -4600.0), 1, 'blind'),
            ('ring_ne', mid(3), 3, 'blind'), ('ring_sw', mid(0), 0, 'blind'),
            ('ring_w', (-5800.0, float(river_y(-5800.0))), 5, 'water'), ('ring_e', (5600.0, float(river_y(5600.0))), 2, 'water')]


def court_gates():
    """the B court's gopuras: (name, (x, y), side, kind). The land gates stand where the roads cross the walls (ROADS 1 north, 2 east,
    0 south, 4 west), the water gates where the river does. side: 'n', 'e', 's', 'w'."""
    x0, y0, x1, y1 = B_COURT
    out = []
    for nm, k, side in (('court_n', 1, 'n'), ('court_e', 2, 'e'), ('court_s', 0, 's'), ('court_w', 4, 'w')):
        pts = ROADS[k][1]
        if side in ('n', 's'):
            c = _crossing(pts, 1, y1 if side == 'n' else y0, x0, x1); p = (c, y1 if side == 'n' else y0)
        else:
            c = _crossing(pts, 0, x1 if side == 'e' else x0, y0, y1); p = (x1 if side == 'e' else x0, c)
        if c is None: raise ValueError('road %d does not cross the B court %s wall' % (k, side))
        out.append((nm, (round(p[0], 1), round(p[1], 1)), side, 'land'))
    out.append(('court_ww', (x0, float(river_y(x0))), 'w', 'water'))
    out.append(('court_we', (x1, float(river_y(x1))), 'e', 'water'))
    return out


# breaches (OVERHAUL_5 4.6: every court gate gets one nearby, so a held gate is not a stalemate): (name, (x, y), side, half width)
BREACH_END = 84.0      # each crumbled wall end (mv_khmer.breach) is this long; the opening between them is 2 x the half width
COURT_BREACHES = [('breach_n', (700.0, 1500.0), 'n', 96.0), ('breach_e', (1400.0, -750.0), 'e', 96.0),
                  ('breach_s', (-800.0, -1500.0), 's', 96.0), ('breach_w', (-1400.0, 800.0), 'w', 96.0)]


def court_sides():
    """the B court's four sides as (side, a, b, inward normal), counter-clockwise"""
    x0, y0, x1, y1 = B_COURT
    return [('s', (x0, y0), (x1, y0), (0.0, 1.0)), ('e', (x1, y0), (x1, y1), (-1.0, 0.0)),
            ('n', (x1, y1), (x0, y1), (0.0, -1.0)), ('w', (x0, y1), (x0, y0), (1.0, 0.0))]


def wall_runs():
    """every wall body as straight runs: dict(name, kind, a, b, H, T, inward normal, gaps [(t0, t1, what)] along a..b). Gaps are the
    gopura bodies, the breaches and (ring) the karst towers it runs into (to 0.4 r from the axis: the end is inside the rock)."""
    runs = []
    gates = ring_gates()
    for i, (a, b, u, n, l_) in enumerate(_RING_E):
        gaps = []
        for nm, p, ei, kind in gates:
            if ei != i: continue
            t = float(np.dot(np.array(p) - a, u))
            hl = WATER_GATE_HW + 64.0 if kind == 'water' else GOPURA_HL['ring']
            gaps.append((t - hl, t + hl, nm))
        for (kx, ky, kr, kh, ks) in KARST:
            if ks in KARST_SKY: continue
            d = float(np.dot(np.array([kx, ky]) - a, n)); rr = 0.4 * kr
            if abs(d) < rr:
                t = float(np.dot(np.array([kx, ky]) - a, u)); h_ = math.sqrt(rr * rr - d * d)
                if t + h_ > 0 and t - h_ < l_: gaps.append((t - h_, t + h_, 'karst%d' % ks))
        runs.append(dict(name='ring_%d' % i, kind='ring', a=tuple(a.tolist()), b=tuple(b.tolist()), H=RING_H, T=RING_T,
                         inward=(-float(n[0]), -float(n[1])), gaps=sorted(gaps), ext=RING_T / 2))
    cg = court_gates()
    for side, a, b, inw in court_sides():
        a_ = np.array(a); u = (np.array(b) - a_) / np.linalg.norm(np.array(b) - a_); gaps = []
        for nm, p, sd, kind in cg:
            if sd != side: continue
            t = float(np.dot(np.array(p) - a_, u)); hl = WATER_GATE_HW + 64.0 if kind == 'water' else GOPURA_HL['court']
            gaps.append((t - hl, t + hl, nm))
        for nm, p, sd, hw in COURT_BREACHES:
            if sd != side: continue
            t = float(np.dot(np.array(p) - a_, u)); gaps.append((t - hw - BREACH_END, t + hw + BREACH_END, nm))   # the crumbled ends stand in the gap
        runs.append(dict(name='court_' + side, kind='court', a=a, b=b, H=B_COURT_H, T=B_COURT_T, inward=inw, gaps=sorted(gaps), ext=B_COURT_T / 2))
    return runs


def wall_bays(a, b, H, T, gaps=(), bay=WALL_BAY, ext=0.0):
    """the solid bays of a run a -> b (gaps cut out; ext: the run reaches this far past both ends, to close the corners):
    [(t0, t1, z_bottom, z_top)] with t along a..b. z_top = the highest ground across the bay's footprint + H; z_bottom = the lowest
    ground round it (1 u out to each side of the wall plus 40) - WALL_FOOT."""
    a = np.asarray(a, float); b = np.asarray(b, float); l_ = float(np.linalg.norm(b - a)); u = (b - a) / l_; n = np.array([u[1], -u[0]])
    spans = [(-ext, l_ + ext)]
    for g0, g1, _ in sorted(gaps):
        nxt = []
        for s0, s1 in spans:
            if g1 <= s0 or g0 >= s1: nxt.append((s0, s1)); continue
            if g0 > s0: nxt.append((s0, g0))
            if g1 < s1: nxt.append((g1, s1))
        spans = nxt
    out = []
    for s0, s1 in spans:
        if s1 - s0 < 8.0: continue
        k = max(1, int(math.ceil((s1 - s0) / bay)))
        for j in range(k):
            t0 = s0 + (s1 - s0) * j / k; t1 = s0 + (s1 - s0) * (j + 1) / k
            ts = np.linspace(t0, t1, max(3, int((t1 - t0) / 32.0) + 1))
            top = max(float(height(a[0] + u[0] * ts + n[0] * o, a[1] + u[1] * ts + n[1] * o).max()) for o in (-T / 2, 0.0, T / 2))
            bot = min(float(height(a[0] + u[0] * ts + n[0] * o, a[1] + u[1] * ts + n[1] * o).min()) for o in (-T / 2 - 40.0, 0.0, T / 2 + 40.0))
            out.append((t0, t1, bot - WALL_FOOT, top + H))
    return out


# ---------------------------------------------------------------- the moat (outside the ring)
# A band MOAT_BERM .. MOAT_BERM + MOAT_W out from the wall's outer face. It follows the ground: each ring side is cut into reaches of
# about MOAT_REACH, each with its own water level (24 u under the lowest ground of its band) and floor (MOAT_DEPTH under that), so the
# moat steps down the valley sides with a stone weir at every step (mv_terrain.build_moat). Reaches at the river or the marsh (ground
# within 30 u of the water line) stay dry and uncut: the river runs through the water gates on its own.
_MOAT = None


def moat_band():
    """(d0, d1): the moat band's distances from the ring's centre line"""
    d0 = RING_T / 2 + MOAT_BERM
    return d0, d0 + MOAT_W


def moat_table():
    """per ring edge: dict(edge, bounds (reach boundaries in t, extended to the mitred corners), levels (water z or nan: dry))"""
    global _MOAT
    if _MOAT is not None: return _MOAT
    d0, d1 = moat_band(); dm = (d0 + d1) / 2
    tab = []
    for i, (a, b, u, n, l_) in enumerate(_RING_E):
        # how far the band reaches past each end at the mitred corners (offset lines of the neighbouring edges meet on the bisector)
        def ext(nb):
            c_ = float(np.clip(np.dot(n, nb), -1.0, 1.0)); half = math.acos(c_) / 2.0
            return d1 * math.tan(half)
        e0 = ext(_RING_E[i - 1][3]); e1 = ext(_RING_E[(i + 1) % len(_RING_E)][3])
        k = max(1, int(round(l_ / MOAT_REACH)))
        bnd = [l_ * j / k for j in range(k + 1)]; bnd[0] = -e0; bnd[-1] = l_ + e1
        lev = []
        for j in range(k):
            ts = np.linspace(max(bnd[j], 0.0), min(bnd[j + 1], l_), 17)
            g = np.concatenate([height_base(a[0] + u[0] * ts + n[0] * dd, a[1] + u[1] * ts + n[1] * dd) + detail(a[0] + u[0] * ts + n[0] * dd, a[1] + u[1] * ts + n[1] * dd)
                                for dd in (d0, d0 + MOAT_BANK / 2, dm, d1 - MOAT_BANK / 2, d1)])
            # the river and the marsh: dry (the water gates carry the river); a reach whose band dips to the river's own level
            near_river = float(np.min(np.abs(a[1] + u[1] * ts - river_y(a[0] + u[0] * ts)))) < BANK_W + 360.0
            lev.append(float('nan') if near_river or g.min() < WATER_Z + 30.0 else float(g.min()) - 24.0)
        tab.append(dict(edge=i, bounds=bnd, levels=lev))
    # the corner reaches keep their own levels (a weir on the mitre bisector: one shared level was the lower of the two and cut 230 u)
    _MOAT = tab
    return tab


def moat_level(x, y):
    """(level, edge index, t) per point: the water z of the reach the point's band position falls in (nan: dry or not in the band)"""
    x = np.atleast_1d(np.asarray(x, float)); y = np.atleast_1d(np.asarray(y, float))
    tab = moat_table()
    D = np.array([(x - a[0]) * n[0] + (y - a[1]) * n[1] for (a, b, u, n, l_) in _RING_E])
    ei = np.argmax(D, axis=0); lev = np.full(x.shape, np.nan); tt = np.zeros(x.shape)
    for i, (a, b, u, n, l_) in enumerate(_RING_E):
        m = ei == i
        if not m.any(): continue
        t = (x[m] - a[0]) * u[0] + (y[m] - a[1]) * u[1]; tt[m] = t
        k = np.clip(np.searchsorted(tab[i]['bounds'], t) - 1, 0, len(tab[i]['levels']) - 1)
        lev[m] = np.asarray(tab[i]['levels'])[k]
    return lev, ei, tt


def moat_cut(x, y, h):
    """the ground h lowered into the moat: flat floor (level - MOAT_DEPTH) across the band, banks MOAT_BANK wide"""
    d = ring_dist(x, y)
    d0, d1 = moat_band()
    sel = (d > d0) & (d < d1)
    if not np.any(sel): return h
    h = np.array(h, float, copy=True); shp = h.shape
    xs = np.broadcast_to(np.asarray(x, float), shp)[sel]; ys = np.broadcast_to(np.asarray(y, float), shp)[sel]; ds = np.broadcast_to(d, shp)[sel]
    lev, _, _ = moat_level(xs, ys)
    w = smoothstep(d0, d0 + MOAT_BANK, ds) * smoothstep(d1, d1 - MOAT_BANK, ds)
    ok = ~np.isnan(lev)
    hs = h[sel]
    floor = np.where(ok, lev - MOAT_DEPTH, hs)
    hs = np.where(ok, np.minimum(hs, hs * (1.0 - w) + floor * w), hs)
    h[sel] = hs
    return h



def wall_tops():
    """[(x0, y0, x1, y1, half thickness, top z)] of every bay (ring and B court) plus the gopuras, for the script's terrain grid and
    the checks (the gopura bodies are wall top + 260: the receding storeys and the crest)"""
    out = []
    for r in wall_runs():
        a = np.array(r['a'], float); b = np.array(r['b'], float); u = (b - a) / np.linalg.norm(b - a)
        for t0, t1, zb, zt in wall_bays(r['a'], r['b'], r['H'], r['T'], r['gaps'], ext=r['ext']):
            p, q = a + u * t0, a + u * t1
            out.append((float(p[0]), float(p[1]), float(q[0]), float(q[1]), r['T'] / 2, round(zt, 1)))
        for g0, g1, nm in r['gaps']:
            if nm.startswith(('karst', 'breach')): continue
            p, q = a + u * g0, a + u * g1
            ts = np.linspace(g0, g1, 9); g = height(a[0] + u[0] * ts, a[1] + u[1] * ts)
            out.append((float(p[0]), float(p[1]), float(q[0]), float(q[1]), r['T'] / 2 + 64.0, round(float(g.max()) + r['H'] + 260.0, 1)))
    return out


def ground_low(x, y):
    """for make_skybox.py: the terrain beyond the edge (no roads, no features)"""
    return base_terrain(x, y)


def slope(x, y, eps=8.0):
    """slope in degrees"""
    x = np.asarray(x, float); y = np.asarray(y, float)
    x, y = np.broadcast_arrays(x, y)
    h = height(np.stack([x + eps, x - eps, x, x]), np.stack([y, y, y + eps, y - eps]))        # one request, not four
    dzdx = (h[0] - h[1]) / (2 * eps); dzdy = (h[2] - h[3]) / (2 * eps)
    return np.degrees(np.arctan(np.hypot(dzdx, dzdy)))


# ---------------------------------------------------------------- masks
def in_play(x, y):
    return (np.abs(np.asarray(x, float)) <= MAP_X) & (np.abs(np.asarray(y, float)) <= MAP_Y)


def water_dist(x, y):
    """distance to the river centre line (approx: along y) """
    return np.abs(np.asarray(y, float) - river_y(x))


def road_dist(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float)
    best = np.full(x.shape, 1e9); hwb = np.zeros(x.shape)
    for hw, pts in ROADS:
        d, _ = seg_dist(x, y, pts)
        m = d - hw < best - hwb
        best = np.where(m, d, best); hwb = np.where(m, hw, hwb)
    return best, hwb


def in_paddies(x, y):
    x = np.asarray(x, float); yr = np.asarray(y, float) - river_y(x)
    a = (x >= PADDY_X0 - 40) & (x <= PADDY_X1 + 40) & (yr >= PADDY_YR0 - 40) & (yr <= PADDY_YR1 + 40)
    b = (x >= PADDY2_X0 - 40) & (x <= PADDY2_X1 + 40) & (yr >= PADDY2_YR0 - 40) & (yr <= PADDY2_YR1 + 40)
    return a | b


def karst_dist(x, y):
    """distance to the nearest karst base circle (negative inside)"""
    x = np.asarray(x, float); y = np.asarray(y, float)
    best = np.full(x.shape, 1e9)
    for (kx, ky, kr, kh, ks) in KARST:
        best = np.minimum(best, _dist(x, y, (kx, ky)) - kr)
    return best


def clearing(x, y):
    """0..1: how open the ground is (1 = no trees): flags, bases, roads, water, paddies, karst, pads and pits"""
    x = np.asarray(x, float); y = np.asarray(y, float)
    c = np.zeros(x.shape)
    for _, _, (fx, fy) in FLAGS: c = np.maximum(c, 1.0 - smoothstep(FLAG_R + 120.0, FLAG_R + 420.0, _dist(x, y, (fx, fy))))
    c = np.maximum(c, 1.0 - smoothstep(CT_PLATEAU_R + 80.0, CT_PLATEAU_R + 380.0, _dist(x, y, CT_BASE)))
    c = np.maximum(c, 0.55 * (1.0 - smoothstep(T_PLATEAU_R - 100.0, T_PLATEAU_R + 300.0, _dist(x, y, T_BASE))))   # the camp keeps trees
    rd, hw = road_dist(x, y); c = np.maximum(c, 1.0 - smoothstep(hw + 30.0, hw + 110.0, rd))
    c = np.maximum(c, 1.0 - smoothstep(BANK_W - 40.0, BANK_W + 160.0, water_dist(x, y)))
    c = np.maximum(c, in_paddies(x, y).astype(float))
    c = np.maximum(c, 1.0 - smoothstep(-20.0, 90.0, karst_dist(x, y)))
    return np.clip(c, 0, 1)


def jungle(x, y):
    """tree density 0..1 before clearings: dense on the slopes and around the camp, patchy groves on the floodplain"""
    x = np.asarray(x, float); y = np.asarray(y, float)
    a = water_dist(x, y)
    slopes = smoothstep(1100.0, 2200.0, a)
    groves = smoothstep(0.15, 0.45, fbm(x / 520.0, y / 520.0, 2.2, 3, seed=31)) * 0.75
    camp = 0.8 * (1.0 - smoothstep(T_PLATEAU_R, T_FOOT_R + 600.0, _dist(x, y, T_BASE)))
    farms = smoothstep(0.42, 0.62, fbm(x / 1400.0 + 3.0, y / 1400.0, 5.5, 2, seed=33) * 0.5 + 0.5) * smoothstep(1300.0, 1800.0, a)
    slopes = slopes * (1.0 - 0.85 * farms)                              # hillside farm clearings and burnt patches
    d = np.maximum(np.maximum(slopes, groves), camp)
    gorge = smoothstep(-4900.0, -5600.0, x) * smoothstep(300.0, 800.0, a)
    d = np.maximum(d, gorge)
    return np.clip(d * (1.0 - clearing(x, y)), 0, 1)


def grass(x, y):
    """elephant grass 0..1: open floodplain and terraces, not under dense jungle"""
    x = np.asarray(x, float); y = np.asarray(y, float)
    a = water_dist(x, y)
    g = smoothstep(0.0, 0.35, fbm(x / 380.0, y / 380.0, 4.4, 3, seed=32)) * (1.0 - smoothstep(1800.0, 2800.0, a)) * smoothstep(BANK_W + 60.0, BANK_W + 300.0, a)
    return np.clip(g * (1.0 - jungle(x, y)) * (1.0 - clearing(x, y) * 0.85), 0, 1)


# ---------------------------------------------------------------- terrain paint (Valve blend materials; weight 1 = layer B)
def grid_slope(Z, cell):
    """slope in degrees of a regular height grid Z[i, j] (x along i)"""
    dzdx = np.gradient(Z, cell, axis=0); dzdy = np.gradient(Z, cell, axis=1)
    return np.degrees(np.arctan(np.hypot(dzdx, dzdy)))


def paint_weight(x, y, z, sl=None, gully_mud=True):
    """returns (blend B weight 0..1, tint 0.6..1.0) for the ground material of a point. sl: slope in degrees (else computed)"""
    x = np.asarray(x, float); y = np.asarray(y, float)
    a = water_dist(x, y)
    if sl is None: sl = slope(x, y)
    wet = 1.0 - smoothstep(BANK_W, BANK_W + 420.0, a)                  # mud near the water
    rd, hw = road_dist(x, y); road = 1.0 - smoothstep(hw - 10.0, hw + 40.0, rd)
    rock = smoothstep(28.0, 48.0, sl)
    j = jungle(x, y)
    n = fbm(x / 140.0, y / 140.0, 0.5, 3, seed=41) * 0.5 + 0.5
    # the valley material is mud(A)/grass(B): grass where dry and flat, mud where wet, on roads and under the canopy
    if gully_mud:
        for (hw, dep, pts) in GULLIES:
            d, _ = seg_dist(x, y, pts); wet = np.maximum(wet, 1.0 - smoothstep(hw, hw * 2.2, d))
        d, _ = seg_dist(x, y, OXBOW); wet = np.maximum(wet, 1.0 - smoothstep(OXBOW_HW, OXBOW_HW * 1.8, d))
    w = np.clip(1.0 - wet * 0.9 - road - j * 0.6 - rock + (n - 0.5) * 0.35, 0, 1)
    tint = np.clip(1.0 - 0.35 * j - 0.12 * wet + 0.08 * (n - 0.5), 0.55, 1.0)
    return w, tint


# ---------------------------------------------------------------- points of interest
def gz(x, y, clearance=0.0):
    return float(height(np.array([x], float), np.array([y], float))[0]) + clearance


def ring(centre, r, n, start=0.0):
    return [(centre[0] + r * math.cos(start + 2 * math.pi * k / n), centre[1] + r * math.sin(start + 2 * math.pi * k / n)) for k in range(n)]


def pol(c, r, deg):
    a = math.radians(deg)
    return (c[0] + r * math.cos(a), c[1] + r * math.sin(a))


def _gate_angle():
    """where road 0 crosses the firebase wall ring (degrees from the base centre)"""
    c = CT_BASE; r = CT_PLATEAU_R - 110.0
    a = np.array(ROADS[0][1][1], float); b = np.array(ROADS[0][1][0], float)
    for t in np.linspace(0.0, 1.0, 2001):
        p = a + (b - a) * t
        if math.hypot(p[0] - c[0], p[1] - c[1]) <= r: return math.degrees(math.atan2(p[1] - c[1], p[0] - c[0])) % 360.0
    return 142.0


_CT_PAD_ANG = (-34.0, 23.5) if PT9_PADS else (-34.0, 23.5, 81.5)    # PT9: the north pad (81.5) goes; ct_1 stays the live pad, ct_2 the second helicopter's


def firebase():
    """CT firebase plan (on the plateau, z = CT_Z). 11 Nov: laid out again for the real prop sizes (480-u pads, 430-u gun pits):
    pads east, the battery west / south, the gate where the road crosses the wall, bunkers on the wall ring between them."""
    c = CT_BASE
    gate_a = _gate_angle()
    wall_r = CT_PLATEAU_R - 110.0
    b_ang = [110.0, 146.0, 215.0, 276.0, 355.0, 52.5]        # 12 Nov review: between the pads, not behind them (rotor cylinders)
    r0 = ROADS[0][1][0]
    return dict(
        centre=c, z=CT_Z,
        fdc=(c[0] - 40.0, c[1] + 60.0), fdc_yaw=90.0,                     # the FDC bunker (plotting table in its porch, opening north)
        # overhaul 4 (OVERHAUL_4 3, playtest feedback "less cluttered"): TWO howitzers, 312 u clear between their pit walls (was three
        # 640 u out, 45 deg apart: 8-26 u between walls). A search over the wire disc (pads' rotor cylinders, bunkers, tower, quad .50,
        # fuel point, TOC, FDC, spawn ring, ammo point, the gate track and road, the wall) found no spot for a third pit with a 140-u
        # walkway; these two keep 36 u or more from every other solid (scratch search, OVERHAUL_4 "Track A")
        guns=[pol(c, 600.0, 177.0), pol(c, 620.0, 261.0)], pit_r=232.0,
        ammo=(c[0] + 220.0, c[1] + 40.0),
        pads=[pol(c, 680.0, a) for a in _CT_PAD_ANG], pad_angles=list(_CT_PAD_ANG), pad_scale=0.72,
        pad_clear=363.0,                                                   # rotor radius 303 + 60: nothing taller than 24 u inside (tools/check_play.py check 4)
        sally=[9.0, 236.0],
        pad_yaw=180.0,
        toc=(c[0] - 460.0, c[1] + 600.0), toc_yaw=90.0,           # 12 Nov review: clear of the north-west bunker and its M2 gunner's spot
        tents=[], tent_yaws=[],
        bunkers=[pol(c, wall_r - 50.0, a) for a in b_ang], bunker_angles=b_ang,
        m2=[0, 1, 5],                                                      # the big bunkers (indices; until playtest 9b each had an M2 nest beside it)
        # playtest 9b (skink52: guns that aim into rock): the M2 nests in the wall ring, (bearing, gun yaw). The two beside the north bunkers looked
        # into the hill's outcrops 290-400 u off (0-40 deg of free arc, 65 ground cells in reach). Picked with tools/mv_gunsight.py on every
        # bearing of the ring: two cover the road, the paddies and the crash site from the west wall south of the gate (their fields cross), one
        # looks north past the outcrops toward the temple. mv_gunsight.py --check keeps them honest
        nests=[(175.0, 181.0), (184.5, 166.0), (66.0, 84.0)],
        tower=pol(c, 975.0, 244.0),           # 12 Nov review: at 268 its legs stood in the south bunker, at 261 in the wall and pit 3's ring
        quad50=pol(c, 985.0, 193.0),          # 12 Nov review: at 186 gun pit 1's ammo rack stood inside its sandbag ring
        gate=pol(c, wall_r, gate_a), gate_angle=gate_a,
        road_in=[pol(c, wall_r + 40.0, gate_a), r0, (c[0] - 330.0, c[1] + 300.0), (c[0] - 150.0, c[1] - 120.0)],   # track inside the wall
        wire_r=wall_r,
        fuel=pol(c, 930.0, 290.0),
        # pass 4 review: the deploy point (rack + spawn ring) 190 u west, toward the gate (was c + (-20, -230)): every CT route walked round
        # gun pit 1 to the gate first (C-E mirror balance 1.11). Measured on the pass 3 walk graph before the move: A-D 1.06 -> 1.01,
        # C-E 1.11 -> 1.05, B 1.06 -> 1.04 (further west the ring meets pit 2's sandbags, further north the FDC bunker)
        rack=(c[0] - 200.0, c[1] - 180.0),
        spawns=ring((c[0] - 200.0, c[1] - 180.0), 130.0, 16, start=0.3))


def _T_PADS(c):
    """T pads. 12 Nov review: west and north-east off the karst talus (the ground rose 28 / 112 u inside their rotor cylinders).
    PT9: two pads, the east one first. Both carry the Mi-8TV (mv_models.HELI_ON_PAD), the script's PREFER tie goes to the lower pad
    number, so pad 1 (east, where the live Mi-8TV has always stood) stays the live one and pad 2 (south) holds the second helicopter
    (CONFIG.HELI.SECOND, own tickets below 200). Nearest T spawn to a pad: 760 u (south), above PILOT_SWITCH.PAD_RADIUS 700"""
    west, south, east = (c[0] - 870.0, c[1] - 430.0), (c[0] + 150.0, c[1] - 950.0), (c[0] + 985.0, c[1] + 174.0)
    return [east, south] if PT9_PADS else [west, south, east]


def _T_CMD(c):
    """PT9 issue 6: the T command post and munitions reserve on the old west pad's cleared rotor disc (flat, z 300).
    Offsets are in the post's own frame: +x faces the camp centre (`face`, about 24.4 deg), +y to its left; world = local(*centre, face,
    dx, dy) (mv_places.local), cmd_world() gives them all. `yaw` is each item's yaw relative to `face` (world yaw = face + yaw[k]).
    Built by mv_places.cmd_post() (PT9 job J5); None with the old three pads.
    PT9 review (22 Dec): laid out again with the real prop bounds (out/props.json; the first plan used 260 x 180 for the 316 x 244
    camp_hut and 90 x 60 for plot_table_t): the old plan put the camo net over the hut (thatch ridge 177 u, net 150 u: the roof came
    through it), the mast and the hooch under the nets, the map table into the blast wall and the hut's open front, the hooch into
    bay 1 and the mast's guys onto the hut. Checked with scratch pt9/impl/J2_review/cmd_eval.py: >= 36 u between solids, a 64-u lane
    in front of the hut, nothing taller than the net under a net, no net post or guy peg in a prop, every footprint and post on
    ground within 3 u, clear of the camp's pits, spawns, hooches, the ammo point and the south pad's rotor cylinder (r 492)"""
    if not PT9_PADS: return None
    ctr = (c[0] - 880.0, c[1] - 400.0)                                               # (-4780, 2500)
    face = math.degrees(math.atan2(c[1] - ctr[1], c[0] - ctr[0]))
    return dict(centre=ctr, face=face, keep_r=560.0,   # keep_r: the post's own disc for optional dressing (bay 3 and the bay net reach past it: keep each item too)
                hut=(-60.0, 150.0),                    # command hut (camp_hut, open front +x toward the camp) with a plot_table_t inside
                table=(260.0, 70.0),                   # second plot_table_t (the map table) in front of the hut under net_hut, 2 folding chairs, lantern
                blast=(200.0, 210.0),                  # L blast wall: 2 x sandbag_wall_128 (crouch cover) facing the hut front, 79 u out (lane 98..177)
                blast_legs=[((200.0, 210.0), 90.0), ((270.0, 278.0), 0.0)],    # ((x, y), yaw rel. face) of the two walls; leg 2 closes the north end
                net_hut=(315.0, 175.0),                # camo_net (scale 0.7: 392 x 294, 105 u high) over the map table and the blast wall, NOT over the hut
                radio=(-210.0, -30.0),                 # comm_station by the mast, south-west of the hut
                mast=(-300.0, -150.0),                 # antenna_mast (guys at r 150, 30 / 150 / 270 deg + yaw)
                hooch=(45.0, -150.0),                  # hooch_c: signals / sleeping lean-to, cots and rucksacks
                pol=(-330.0, 80.0),                    # POL point behind the hut: drums on pallets under a tarp, jerry cans (140 x 90)
                bays=[(-150.0, -450.0), (130.0, -470.0), (360.0, -260.0)], bay_r=95.0, bay_berm_h=34.0,   # 3 bermed munition bays, mouths toward the hut track
                net_bays=(-10.0, -410.0),              # camo_net (scale 0.75) over bays 1-2 (playtest 9b: was -480 / 0.85, its edge hung in the south DShK's port)
                yaw=dict(hut=0.0, table=0.0, radio=0.0, mast=0.0, hooch=0.0, pol=0.0, net_hut=0.0, net_bays=-4.1),
                net_scale=dict(net_hut=0.7, net_bays=0.75))


def cmd_world(cmd):
    """{item: (x, y)} or {item: [(x, y), ...]} of a camp()['cmd'] plan in world coordinates (radar, checks, J5's placement), plus
    yaw {item: world yaw}, net_scale {net: scale} and blast_legs [(x, y, world yaw), ...]"""
    if not cmd: return {}
    ox, oy = cmd['centre']; a = math.radians(cmd['face']); ca, sa = math.cos(a), math.sin(a)
    w = lambda d: (round(ox + ca * d[0] - sa * d[1], 1), round(oy + sa * d[0] + ca * d[1], 1))
    out = dict(centre=(ox, oy))
    for k in ('hut', 'net_hut', 'table', 'radio', 'mast', 'blast', 'hooch', 'net_bays', 'pol'): out[k] = w(cmd[k])
    out['bays'] = [w(b) for b in cmd['bays']]
    out['blast_legs'] = [w(p) + (round(cmd['face'] + y, 1),) for p, y in cmd.get('blast_legs', [])]
    out['yaw'] = {k: round(cmd['face'] + y, 1) for k, y in cmd.get('yaw', {}).items()}
    out['net_scale'] = dict(cmd.get('net_scale', {}))
    return out


def camp():
    """T camp plan. 12 Nov: laid out again for the converted Mi-8 (741 long, rotor disc 836 across: masts at least 870 apart, wheels on
    flat ground, nothing tall under a disc): pads west / south / north-east, the rocket battery in the middle firing down the valley,
    hooches on the north-west side under the karst, the tunnel portal on the east edge. No nets over the pads (a helicopter cannot
    lift through one); one net covers the ammunition point."""
    c = T_BASE
    return dict(
        centre=c, z=T_Z,
        # overhaul 4 fix pass: 64 u further from pit 2 (the hut stood 2 u past its berm toe). gen 11 G2 (CHECK_spawn S1c T): from (-174, +163) to
        # (-364, +223): it stood 351 u from the T ring, so only an 0.8 net fitted there and the crowns K1-K3 saw the ring past it (176 cells)
        fdc=(c[0] - 364.0, c[1] + 223.0), fdc_yaw=-30.0,
        # overhaul 4 (OVERHAUL_4 3): THREE launchers, at least 140 u clear between berms (was four, pits 1 and 2 57 u apart). No four
        # spots on flat ground (slope < 7 deg) keep 140 u between berms and clear of the rotor cylinders, hooches, FDC hut, ammo point,
        # spawn ring, AA pits, fires, tunnel portal and roads (scratch search, OVERHAUL_4 "Track A")
        # playtest 9b (skink52: "aims into the wall, could be swapped"): launcher 1 from (-120, -330), 136 u behind the south palisade that its
        # rockets for the paddies went through, to AA pit 1's old place in the north, with the whole camp between it and the wall it fires over;
        # launcher 3 30 u further from the east palisade (its rockets for the village went through it). mv_gunsight.py: every line clear
        rockets=[(c[0] + 180.0, c[1] + 930.0), (c[0] + 240.0, c[1] + 210.0), (c[0] + 430.0, c[1] + 720.0)], pit_r=105.0,
        # gen 10 (TRIAGE B3 #17, mv_readability lane 1: the dump stood in the 600 x 256 u strip behind the lane end (-3660, 2870), y
        # 2740..3010, 15 kit props): from (c + (-330, -60)) = (-4230, 2840) to (-3730, 3370), north of the strip, between rocket pits 2 / 3,
        # the hooch at (-3990, 3500) and AA pit 1. Searched against the placement state at the dump's turn (every footprint and keep-out
        # recorded before it, the hooch and cook fires placed after it, the as-built posts): with mv_places' 0.7x mirrored dump
        # (T_AMMO_V10) every item stands on ground within 10 u of level, 207+ u in from the posts, 339+ u off a road, in no gen 9
        # readability strip. (The pocket south of the covered way is CP bay 3's keep-out; the plateau's west half is the CP, hooch and
        # gardens.) MV_T_AMMO_V10=0: the old point
        ammo=(c[0] + 170.0, c[1] + 470.0) if os.environ.get('MV_T_AMMO_V10', '1') != '0' else (c[0] - 330.0, c[1] - 60.0),
        # gen 9 (PLAN_SPAWN S3 review L2): AA pit 2 from (c + (820, -420)) = (-3080, 2480), where the SP3 palisade crossed its floor, to
        # (-3140, 2370): 192 u inside the posts (inner clip 156 u, berm foot 136), 247 u clear of pad 1's rotor cylinder, 332 u from the
        # camp tunnel portal, 377 u from gate G-C's traverse, flat (z 300); scratchpad gen9/aa_search3.py
        # playtest 9b: the two DShKs stand 78 u behind the palisade, each at a firing port cut in it (layout_perim.t_ports: the bank down to a
        # low log sill, the culms left out over PORT_W). Before, both stood in the middle of the camp with 0 deg of free arc and 7 / 8 ground cells in
        # reach. A scan of the whole wall with the port open and both helicopters parked: 938 cells for the south one (the paddies, flag A), 1,016 for the
        # east one. (Launcher 1's old spot itself has 250, 38 of them past 1,500 u: the south helipad's shelf hides the valley from there.) yaw: square to the wall
        aa=[(c[0] - 691.1, c[1] - 1091.3), (c[0] + 848.1, c[1] - 687.8)], aa_yaw=[-31.0, -39.0],        # (playtest 10: 22 u nearer to the wall, up to the embrasure: 56 u behind the posts)
        # playtest 9b: the ZPU-4, PAVN's counterpart to the US quad .50, on the open ground west of the spawn screen: nothing within 700 u
        # stands over 18 deg from its guns, all round (the best spot inside the wall that is clear of pits, huts and the rotor discs)
        zpu4=(c[0] - 300.0, c[1] - 300.0), zpu4_yaw=-32.0,
        pads=_T_PADS(c),
        pad_yaw=180.0,        # PLAN_SPAWN review: nose west; at 0 the Mi-8 tail rotor (578 u aft of the hub) stood in the SP3 palisade
        cmd=_T_CMD(c),
        hooches=[(c[0] - 90.0, c[1] + 600.0, -90.0), (c[0] - 600.0, c[1] + 600.0, -30.0), (c[0] - 380.0, c[1] + 820.0, -70.0),
                 (c[0] - 120.0, c[1] + 920.0, -90.0), (c[0] - 800.0, c[1] + 280.0, 10.0)],
        fires=[(c[0] - 200.0, c[1] + 330.0), (c[0] - 250.0, c[1] + 640.0), (c[0] + 40.0, c[1] + 680.0)],
        tunnel=TUNNEL_PORTALS[0],
        rack=(c[0] + 80.0, c[1] - 80.0),
        spawns=ring((c[0] + 80.0, c[1] - 80.0), 115.0, 16, start=0.7))


# tunnel plan (T camp): portals and the gallery graph in the x/y plane. The floor follows the ground about 150 u down and ramps up
# to each portal (mv_places.tunnel_plan). 11 Nov: the camp portal moved to the east edge (the old one sat on a rocket pit).
_J1 = (T_BASE[0] + 640.0, T_BASE[1] - 600.0)
TUNNEL_PORTALS = [(T_BASE[0] + 520.0, T_BASE[1] - 300.0),          # camp (inside the base, east edge)
                  (-3100.0, 1750.0),                                # south slope exit toward the paddies trail
                  (-2300.0, 2850.0)]                                # exit toward the village road
# overhaul 2 (playtest feedback 10, "expand the underground"): a fourth T gallery, Cu Chi style, from J2 on the village gallery 1,700 u
# east under the valley side to a mouth on the village's west yard (flag C, 712 u from the flag's centre), and for CT a timber-framed
# sap (covered communication trench) from just outside the firebase gate, under the spur road, to a mouth on the crash-site terrace
# (flag E, 553 u from its centre). Each connected network is its own system (its own field and mesh: mv_places.tunnel_plan(i)).
_J2 = (-2650.0, 2725.0)                                             # on gallery 1, halfway from (-3000, 2600) to the village-road exit
T_VILLAGE_PORTAL = (-1000.0, 2280.0)
CT_SAP_PORTALS = [(2770.0, -2455.0),                                # outside the firebase wire, 150 u north of the gate (z 620)
                  (720.0, -2760.0)]                                 # the crash-site terrace, south-east of flag E (z 110)
TUNNEL_SYSTEMS = [
    dict(name='t', team='t',
         portals=[(T_BASE[0] + 520.0, T_BASE[1] - 300.0),           # camp (inside the base, east edge)
                  (-3100.0, 1750.0),                                # south slope exit toward the paddies trail
                  (-2300.0, 2850.0),                                # exit toward the village road
                  T_VILLAGE_PORTAL],                                # overhaul 2: the village (flag C)
         galleries=[[(T_BASE[0] + 520.0, T_BASE[1] - 300.0), _J1, (-3300.0, 2050.0), (-3100.0, 1750.0)],
                    [_J1, (-3000.0, 2600.0), _J2, (-2300.0, 2850.0)],
                    [(-3300.0, 2050.0), (-3000.0, 2600.0)],          # cross cut
                    [_J2, (-2250.0, 2580.0), (-1750.0, 2470.0), (-1350.0, 2330.0), T_VILLAGE_PORTAL],    # overhaul 2: the village gallery
                    [_J1, (_J1[0] + 300.0, _J1[1] - 60.0)]],        # stub into the chamber (always the last gallery of its system)
         chamber=(_J1[0] + 300.0, _J1[1] - 60.0), chamber_r=120.0,
         depth={3: 200.0}),                                         # gallery index: floor depth under the ground (default 150)
    dict(name='ct', team='ct',
         portals=list(CT_SAP_PORTALS),
         galleries=[[CT_SAP_PORTALS[0], (2560.0, -2620.0), (2150.0, -2585.0), (1650.0, -2500.0), (1250.0, -2480.0), (950.0, -2640.0), CT_SAP_PORTALS[1]]],
         chamber=None, chamber_r=0.0, depth={0: 210.0}),
]
# every portal (mv_tunnel_1.. in this order: the three camp exits, the village, the firebase sap, the crash-site sap) and every gallery
TUNNEL_PORTALS = [p for s_ in TUNNEL_SYSTEMS for p in s_['portals']]
TUNNEL_GALLERIES = [g for s_ in TUNNEL_SYSTEMS for g in s_['galleries']]
# 12 Nov review: the chamber stood 183 u from the junction and on the cross cut: its flat floor swallowed the ramp of the stub (a 64-u drop
# in, 90 u from the cross cut, no way out). It is 306 u out now, clear of every gallery: the 25-degree ramp ends before the chamber wall.
TUNNEL_CHAMBER = (_J1[0] + 300.0, _J1[1] - 60.0)
TUNNEL_CHAMBER_R = 120.0
TUNNEL_HW = 40.0


def flag_z(letter):
    """z of a flag's base: the ground, or the bridge deck for B"""
    for l, name, c in FLAGS:
        if l == letter: return BRIDGE_DECK_Z if l == 'b' else temple_court_z() if l == 'd' else gz(*c)      # D: the temple court floor (track D)
    raise KeyError(letter)


def flag_spawns(letter):
    for l, name, c in FLAGS:
        if l == letter:
            if l == 'b':     # both bridge heads, beside the road beyond the ramps (never in the river)
                e = BRIDGE_LEN / 2 + BRIDGE_RAMP + 90.0
                out = []
                for s in (-1, 1):
                    for (dx, dy) in ((-150.0, 0.0), (150.0, 0.0), (-150.0, 110.0), (150.0, 110.0)):
                        p = (c[0] + dx, c[1] + s * (e + dy))
                        # overhaul 6 integration: with the bridge 184 u further south, the south head's outer east spawn fell in the
                        # oxbow lake (96 u from its line, half width 110): such a spawn steps west in 30-u steps, clear of the lake by 60
                        while float(seg_dist(np.array([p[0]]), np.array([p[1]]), OXBOW)[0][0]) < OXBOW_HW + 60.0: p = (p[0] - 30.0, p[1])
                        if p in out: p = (p[0] - 120.0, p[1])
                        out.append(p)
                return out
            if l == 'd': return [(TEMPLE[0] + dx, TEMPLE[1] + dy) for (dx, dy) in TEMPLE_SPAWNS]     # overhaul 5 track D: in the C2 court
            return ring(c, 230.0, 8, start=0.4)
    raise KeyError(letter)


def mounted_guns():
    """neutral emplaced guns: (name, kind, (x, y), yaw)"""
    b = FLAGS[1][2]; d = TEMPLE
    # playtest 9b: the bridge gun stood 54 u beside the ramp, the truss in front of it (22 deg of free level arc, 427 ground cells in reach). It is on
    # the south bank west of the bridge now, across the river from its north twin (mv_places.mirror_guns), looking up the river and at the north bank
    return [('bridge', 'm2', (b[0] - 320.0, b[1] - 497.0), 140.0),
            # playtest 9: the temple DShK is back on the central terrace C1 (one try stood it before the ford: PAVN then won 19 % of the simulated rounds,
            # 48 % with it up here; nobody had asked to move it). It stood at the terrace's south-east corner, over a yard nobody comes through. Now the
            # south-west corner, traced over every spot of the terrace (tools/mv_gunsight.py): both river banks beside the stair, the west
            # court and the end of the causeway, about twice what it reached before, no flag spawn point and hardly any of the flag's own circle.
            # It turns all the way round (a gun of either side); the yaw is where it rests. The gunner's spot is beside the west flight's head
            ('temple', 'dshk', (d[0] - 116.0, d[1] - 124.0), 290.0)]


# overhaul 6 integration (critic C2): four limestone outcrops on the CT hill's N / W shoulders (built by tools/mv_ruins.py; why and how
# they were picked is in its comment). (x, y, base radius, height over the ground at the centre). Final fix (21 Dec): they live here so
# export() can put them in the AI pilots' height grid and the 'outcrops' list (approxGround, the mock world): before, the script's
# altitude planner and both sims flew through them as bare hill.
CT_OUTCROPS = [(2420.0, -1950.0, 190.0, 700.0), (2330.0, -2230.0, 200.0, 700.0), (3600.0, -1200.0, 240.0, 620.0), (3250.0, -1420.0, 230.0, 620.0)]


# ---------------------------------------------------------------- export for the script / radar / board
def export(path):
    fb = firebase(); cp = camp()
    data = dict(
        map=dict(x=MAP_X, y=MAP_Y, air=[AIR_X, AIR_Y, AIR_Z], water_z=WATER_Z, lobby_z=LOBBY_Z, park_z=PARK_Z),
        flags=[dict(id=l, name=n, x=c[0], y=c[1], z=flag_z(l), r=FLAG_R, **({'box': list(TEMPLE_FLAG_BOX)} if l == 'd' else {})) for l, n, c in FLAGS],
        ct=dict(centre=list(CT_BASE), z=CT_Z, guns=[list(g) for g in fb['guns']], fdc=list(fb['fdc']), pads=[list(p) for p in fb['pads']], pad_yaw=fb['pad_yaw']),
        t=dict(centre=list(T_BASE), z=T_Z, guns=[list(g) for g in cp['rockets']], fdc=list(cp['fdc']), pads=[list(p) for p in cp['pads']], pad_yaw=cp['pad_yaw'],
               **({'cmd': {k: (v if isinstance(v, dict) else list(v) if isinstance(v, tuple) else [list(q) for q in v]) for k, v in cmd_world(cp['cmd']).items()}} if cp.get('cmd') else {})),
        karst=[dict(x=k[0], y=k[1], r=k[2], h=k[3], top=gz(k[0], k[1]) + k[3] + (0.0 if k[4] in KARST_LANDABLE else CROWN_UP[0])) for k in KARST],
        tunnels=[list(p) for p in TUNNEL_PORTALS], bridge=dict(x=BRIDGE_X, y=BRIDGE_Y, deck_z=BRIDGE_DECK_Z, length=BRIDGE_LEN),
        river=[[float(x), float(river_y(x))] for x in np.linspace(-MAP_X, MAP_X, 65)],
    )
    # coarse ground heights for the script's AI pilots: z[j * nx + i] is the ground at (x0 + i * cell, y0 + j * cell)
    cell = 128.0; tx0, ty0 = -AIR_X - 40.0, -AIR_Y - 60.0
    nx = int(round(-2 * tx0 / cell)) + 1; ny = int(round(-2 * ty0 / cell)) + 1
    GX, GY = np.meshgrid(tx0 + np.arange(nx) * cell, ty0 + np.arange(ny) * cell)          # rows = y, columns = x
    ZG = np.maximum(height(GX, GY), WATER_Z)
    # overhaul 5 (track W): the walls and gopuras are in the AI's height grid (approxGround plans altitude on it: a pilot flying low
    # over the valley must climb over the ring and the B court), within one cell of each wall. The ring polygon and the hard wall go to
    # the script as map.ring / map.air_hard (CONFIG.HELI.BOUNDS.HARD, and the on-foot-outside-the-ring rule, are the src owner's)
    tops = wall_tops()
    for (x0_, y0_, x1_, y1_, ht_, zt_) in tops:
        dd, _ = seg_dist(GX.ravel(), GY.ravel(), [(x0_, y0_), (x1_, y1_)])
        m_ = (dd <= ht_ + cell * 0.75).reshape(ZG.shape)
        ZG = np.where(m_, np.maximum(ZG, zt_), ZG)
    # (final fix) the CT-hill outcrops in the grid too, one cell wider than their base, at their top
    data['outcrops'] = []
    for (ox, oy, orr, oh) in CT_OUTCROPS:
        top = max([float(gz(ox, oy))] + [float(gz(ox + orr * math.cos(a_), oy + orr * math.sin(a_))) for a_ in np.linspace(0, 2 * math.pi, 12, endpoint=False)]) + oh + CROWN_UP[1]   # the highest ground under it + H: errs high
        data['outcrops'].append(dict(x=ox, y=oy, r=orr, h=oh, top=round(top, 1)))
        m_ = (np.hypot(GX - ox, GY - oy) <= orr + cell * 0.75)
        ZG = np.where(m_, np.maximum(ZG, top), ZG)
    data['terrain'] = dict(x0=tx0, y0=ty0, cell=cell, nx=nx, ny=ny, z=[int(round(v)) for v in ZG.ravel()])
    data['map']['air_hard'] = AIR_HARD
    data['map']['ring'] = [list(p) for p in RING]
    data['map']['foot'] = [list(p) for p in FOOT]      # overhaul 6 W2: the foot line (rubble + clips; for the script's on-foot rule if wanted)
    data['walls'] = dict(ring=dict(poly=[list(p) for p in RING], h=RING_H, t=RING_T), court=dict(rect=list(B_COURT), h=B_COURT_H, t=B_COURT_T),
                         gates=[dict(name=n_, x=p_[0], y=p_[1], kind=k_) for n_, p_, _, k_ in ring_gates() + court_gates()],
                         breaches=[dict(name=n_, x=p_[0], y=p_[1], hw=hw_) for n_, p_, _, hw_ in COURT_BREACHES],
                         tops=[[round(v, 1) for v in t_] for t_ in tops])
    # emplaced guns as the map built them (mv_entities writes mounts.json beside this file): mountinfo["N"] matches mv_mount_N
    mj = os.path.join(os.path.dirname(os.path.abspath(path)), 'mounts.json')
    if os.path.exists(mj):
        ms = json.load(open(mj))
        data['mountinfo'] = {str(m['n']): m for m in ms}
        data['mounts'] = ms
    # overhaul 2: aid stations as the map built them (mv_entities writes aid.json): {letter: {pos: [x, y, z], yaw, prompt: [x, y, z]}};
    # pos is the mv_aid_<letter> entity (the medical crate), prompt the spot a player stands at to take a medi-shot
    aj = os.path.join(os.path.dirname(os.path.abspath(path)), 'aid.json')
    if os.path.exists(aj): data['aid'] = json.load(open(aj))
    # playtest 10: the barbed wire and the rope as built (mv_entities writes wire.json): dict(runs=[[[x, y, ground z], ...]], half, h, ropes)
    wj = os.path.join(os.path.dirname(os.path.abspath(path)), 'wire.json')
    if os.path.exists(wj): data['wire'] = json.load(open(wj))
    data['tunnel_systems'] = [dict(name=s_['name'], team=s_['team'], portals=[list(p) for p in s_['portals']]) for s_ in TUNNEL_SYSTEMS]
    # the models the map is built with (tools/mv_models.py): seats, hubs, trunnions, pintles for the script
    import mv_models
    data['models'] = mv_models.export(out=os.path.dirname(os.path.abspath(path)))
    json.dump(data, open(path, 'w'), indent=1)
    return data


if __name__ == '__main__':
    import sys
    if sys.argv[1:] == ['check-height']: sys.exit(1 if check_height() else 0)
    print(json.dumps(export(sys.argv[1] if len(sys.argv) > 1 else 'layout.json'), indent=1)[:2000])
