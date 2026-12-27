"""The mines of mg_trenchwarfare: the one plan everything reads (patch_mine.py, mine_mesh.py, build_mine.py, check_mine.py, mine_view.py). 24 Dec 2026; 27 Dec 2026 ONE old clay mine after docs/MINE_ONE.md:
one haulage line from dugout to dugout, blocked by the barricade at x 0; both armies broke into it from their ends.
British half (x > 0), world units, 16-u grid; the German half is the mirror (x -> -x). Two levels: deep floor DEEP, upper floor UPPER. AI-generated (Claude) for skink52.

ROOMS   name: (x0, y0, x1, y1, floor, roof over floor, what).  floor = a number or ('x' | 'y', a0, z0, a1, z1) for a ramp; z0 None = the floor of the trench it leaves (each side has its own)
HEADS   the open cuts that lead down from the trench, with the daylight in them; behind YP the incline has a roof
COVER   what stops bullets and hides men: (kind, x0, y0, x1, y1, height), over the floor of the room it stands in
RAILS   centre line of the haulage way; TRUCKS stand on it (in COVER, no floor noise under them); PEEKS the holes in the two walls of bags
AGE     old (grey round timber), mixed (every second piece new), new (sawn in the war)
CHARGE_FX  the entities of the charge (src/modules/81_mine.js, docs/SCRIPT.md); GAPS_OK  the narrow places that stay, each with its reason (check_mine.py)"""
import math, os

DEEP, UPPER, DECK = -392.0, -264.0, -264.0
CELL = 16.0
ROOMS = {
    'E1': (2096, -1472, 2208, -1040, ('y', -896, None, -1472, UPPER), 104, 'Sap A, from the end of the support trench'),
    'E2': (1872, -1296, 1984, -976, ('y', -832, None, -1296, -232.0), 104, 'Sap B, from the new south corridor'),
    'T2': (1872, -1408, 1984, -1296, -232.0, 112, 'turn of sap B'),
    'R2': (1536, -1408, 1872, -1296, ('x', 1872, -232.0, 1536, DEEP), 104, 'second leg of sap B'),
    'F': (1408, -1520, 1536, -1008, DEEP, 112, 'foot drive'),
    'D': (1856, -1840, 2208, -1472, UPPER, 128, 'dugout: bunks, table, aid post'),
    'W': (1568, -1680, 1856, -1584, ('x', 1856, UPPER, 1568, DEEP), 104, 'way down from the dugout'),
    'L1b': (1024, -1680, 1568, -1520, DEEP, 120, 'haulage way, outer'),
    'C': (1024, -1424, 1376, -1168, DEEP, 128, "charge room (the enemy's mine under this line)"),
    'Cs': (1232, -1520, 1328, -1424, DEEP, 104, 'its south door'),
    'Cn': (1136, -1168, 1232, -1120, DEEP, 104, 'its north door'),
    'K': (848, -1680, 1024, -1328, DEEP, 120, 'the bend: the haulage line swings from y -1408 to y -1632'),
    'L1a': (320, -1488, 848, -1328, DEEP, 120, 'haulage way, inner'),
    'L3': (672, -1120, 1408, -1008, DEEP, 104, 'listening gallery'),
    'J': (560, -1232, 672, -1008, DEEP, 104, 'its bend'),
    'LP': (448, -1120, 560, -1008, DEEP, 104, 'listening post'),
    'U2a': (1216, -1840, 1856, -1712, UPPER, 112, 'high drive, outer'),
    'S': (928, -1936, 1216, -1696, UPPER, 120, 'bomb store'),
    'U2b': (320, -1936, 928, -1808, UPPER, 112, 'high drive, inner'),
    'Q': (640, -1792, 928, -1696, ('x', 928, UPPER, 640, DEEP), 104, 'way down from the bomb store'),
    'V': (528, -1792, 640, -1488, DEEP, 104, 'foot of that ramp'),
    'Hn': (208, -1328, 304, -1232, DEEP, 104, 'north door of the hall'),
    'Hs': (224, -1808, 320, -1520, ('y', -1808, DECK, -1520, DEEP), None, 'stairs of the hall (roof = the hall roof)'),
}
MID = {
    'H': (-320, -1936, 320, -1328, DEEP, 240, 'the hall'),
    'B0': (-560, -1232, 560, -1120, DEEP, 104, 'listening gallery, middle'),
    'Z': (-128, -1264, 128, -1024, DEEP, 112, 'the break-in'),
}
HALL_ROOF = DEEP + 240.0
DECK_BOX = (-320, -1936, 320, -1808)                    # the timber balcony over the hall floor, top at DECK; 12 u thick with its joists
SHAFT = (-48, -1680, 48, -1584)                         # the old air shaft: from the hall roof to the grass, open to the sky
SHAFT_LIP = 10.0                                        # its lining stands this far out of the ground
# name: (x0, x1, y of the trench wall it opens, YP = y where the roof begins, trench opening x0..x1, room behind)
HEADS = {'E1': (2104, 2200, -896, -1040, 2116, 2180), 'E2': (1880, 1976, -832, -976, 1892, 1972)}
TRENCH_Z = -72.0                                        # under layout.ground_low at the mouth; the stage measures it


def mir_room(r):
    f = r[4]
    if isinstance(f, tuple) and f[0] == 'x': f = ('x', -f[1], f[2], -f[3], f[4])
    return (-r[2], r[1], -r[0], r[3], f) + r[5:]


def rooms(side=0):
    """{name: room}; side 1 British half, -1 German half (names with '), 0 both and the middle"""
    o = {}
    if side >= 0: o.update(ROOMS)
    if side <= 0: o.update({k + "'": mir_room(r) for k, r in ROOMS.items()})
    if side == 0: o.update(MID)
    return o


def floor_at(r, x, y, zt=-80.0):
    f = r[4]
    if not isinstance(f, tuple): return float(f)
    a = x if f[0] == 'x' else y; z0 = zt if f[2] is None else f[2]
    return z0 + (a - f[1]) / (f[3] - f[1]) * (f[4] - z0)


def room_at(x, y, pad=0.0, upper=None):
    """names of the rooms over (x, y)"""
    return [k for k, r in rooms().items() if r[0] - pad < x < r[2] + pad and r[1] - pad < y < r[3] + pad]


# ---------------------------------------------------------------- cover (British half; MIDC once)
#   kind -> prop: 'screen' sandbag wall 76 high, 'low' sandbag wall 50 high, 'bags' stack of spoil bags 74 high
PILE_NORTH = os.environ.get('TW_MINE_PILE', '1') == '1'      # skink52's pile (wheelbarrow, two barrels, two crates), which the stage of 24 Dec carried from the old landing into the outer haulage way: True (27 Dec) = at its north wall; then the tub of pit props stands on the line. TW_MINE_PILE=0 = 100 u south, where the stage had put it, now in the middle of the rails (check_mine.py calls that a fault)
PILE = {1: (3116, -2909), -1: (3124, -2912), 'sunk': 6.3}      # a piece from (x, y) goes to (+-(PILE[side][0] - |x|), PILE[side][1] - y), turned half round: all five pieces as skink52 stood them. Measured with their real shapes (STOCK): clear of the clay, the post at x 1102, the spoil heap and a passing tub. sunk: barrel_03_a and the crate on it hung 6.3 over the floor in his map too
COVER = [
    ('screen', 436, -1488, 460, -1432, 76, 'L1a'), ('screen', 500, -1386, 524, -1328, 76, 'L1a'), ('screen', 812, -1488, 836, -1445, 76, 'L1a'),      # the third one cuts the diagonal from the hall through the bend into the outer way (1555 u)
    ('hole', 936, -1456, 960, -1328, 76, 'K'), ('timber', 1507, -1593, 1559, -1529, 56, 'L1b'),
    ('low', 1084, -1316, 1108, -1220, 50, 'C'), ('low', 1300, -1372, 1324, -1276, 50, 'C'), ('charge', 1152, -1332, 1248, -1260, 42, 'C'),
    ('screen', 1360, -1584, 1384, -1520, 76, 'L1b'),
    ('bags', 1408, -1216, 1460, -1152, 74, 'F'), ('bags', 1484, -1522, 1536, -1458, 74, 'F'),
    ('bags', 1240, -1064, 1304, -1008, 74, 'L3'), ('bags', 1000, -1120, 1064, -1064, 74, 'L3'), ('bags', 780, -1064, 844, -1008, 74, 'L3'),
    ('bags', 376, -1165, 440, -1120, 74, 'B0'), ('bags', 168, -1232, 213, -1168, 74, 'B0'),
    ('screen', 1932, -1712, 1956, -1584, 76, 'D'),
    ('screen', 1648, -1840, 1672, -1787, 76, 'U2a'), ('screen', 1424, -1765, 1448, -1712, 76, 'U2a'),
    ('bombs', 1032, -1864, 1112, -1792, 72, 'S'),
    ('screen', 756, -1868, 780, -1808, 76, 'U2b'), ('screen', 520, -1936, 544, -1876, 76, 'U2b'),
    ('low', 124, -1720, 220, -1696, 50, 'H'),
    ('truck', 624, -1430, 696, -1386, 46, 'L1a'), ('truck', 882, -1654, 954, -1610, 46, 'K'), ('truck', 17, -1430, 89, -1386, 46, 'H'), ('tipped', 74, -1612, 146, -1562, 40, 'H'),
    ('fill', 872, -1672, 960, -1654, 30, 'K'), ('stop', 856, -1652, 872, -1612, 24, 'K'),
    ('rail', 72, -1824, 200, -1808, 36, 'Hb'),
] + ([('truck_props', 1204, -1654, 1276, -1610, 80, 'L1b'), ('fill', 1196, -1672, 1284, -1654, 30, 'L1b')] if PILE_NORTH else [])
MIDC = [('pump', -64, -1800, 64, -1716, 104, 'H'), ('hoist', -36, -1668, 36, -1596, 46, 'H'), ('barricade', -14, -1544, 14, -1328, 80, 'H'),
        ('winch', -66, -1884, 66, -1820, 82, 'Hb'), ('fall', -52, -1216, 52, -1088, 90, 'Z')]
PEEKS = [(948, -1400, 16, 44, 68), (0, -1356, 16, 44, 68)]       # x, y, width, from, to over the floor: a standing (64) and a crouched (46) eye both look through


# ---------------------------------------------------------------- the haulage line (British half and the middle; docs/MINE_ONE.md section 2)
RAIL_TOP, GAUGE, RAD, BEND = 5.7, 22.0, 160.0, math.degrees(math.acos(1 - 112.0 / 160.0))       # top of the rail over the floor; centre to centre of the rails; radius; each of the two bends turns 72.54 degrees
TABLES = [(0.0, -1408.0), (0.0, -1559.0)]              # the two turning plates of the old mine: where the stub leaves the line (now half under the barricade), and at the shaft foot, where a tub was turned to be tipped into the bucket: the one a man walks over
TABLE_R = 37.0                                          # outside of its fixed ring; the clay banked round it ends at 46
INCLINE = math.degrees(math.atan((UPPER - DEEP) / 288.0))


def rails():
    """{part: [(x, y, z over nothing: world z of the floor)]} centre lines, points every 8 u or closer"""
    W = ROOMS['W']; z = lambda x: DEEP if x < 1568 else floor_at(W, min(x, 1856), 0); line = lambda a, b: [(float(x), y, z(x)) for x, y in zip(_steps(a[0], b[0]), [a[1]] * 9999)]; arc = []
    for k in range(17): q = math.radians(BEND * k / 16); arc.append((783.4 + RAD * math.sin(q), -1568 + RAD * math.cos(q), DEEP))
    for k in range(1, 17): q = math.radians(BEND * (1 - k / 16)); arc.append((1088.6 - RAD * math.sin(q), -1472 - RAD * math.cos(q), DEEP))
    return {'inner': line((0, -1408), (783.4, -1408)), 'bend': arc, 'outer': line((1088.6, -1632), (1568, -1632)), 'incline': line((1568, -1632), (1856, -1632)), 'dugout': line((1856, -1632), (1920, -1632)), 'siding': line((872, -1632), (1088.6, -1632)), 'stub': [(0.0, y, DEEP) for y in _steps(TABLES[1][1], TABLES[0][1])]}


def _steps(a, b): n = max(1, int(math.ceil(abs(b - a) / 8.0))); return [a + (b - a) * i / n for i in range(n + 1)]
def rail_dist(x, y):
    """how far a point is from the nearest centre line, both halves"""
    global _RL
    import numpy as np
    if _RL is None: q = np.array([[*a[:2], *b[:2]] for l in rails().values() for a, b in zip(l, l[1:])]); q = np.concatenate([q, q * (-1, 1, -1, 1)]); _RL = q[:, :2], q[:, 2:] - q[:, :2]
    p = np.stack([np.asarray(x, float).ravel(), np.asarray(y, float).ravel()], 1); A, D = _RL; o = []
    for i in range(0, len(p), 4000): w = p[i:i + 4000, None] - A; t = np.clip((w * D).sum(2) / (D ** 2).sum(1), 0, 1); o.append(np.sqrt(((w - t[..., None] * D) ** 2).sum(2).min(1)))
    return np.concatenate(o).reshape(np.shape(x))
_RL = None

# ---------------------------------------------------------------- how old the timber is
OLD, MIXED = ('H', 'Hs', 'Hb', 'L1a', 'V', 'Q', 'U2b'), ('K', 'L1b', 'W')
def age(rm, k=0):
    """'_old' or '' (sawn in the war) for the k-th piece of a room"""
    return '_old' if rm in OLD or rm in MIXED and k % 2 == 0 else ''


def cover():
    """[(kind, x0, y0, x1, y1, z0, z1, side)] for both halves, in world z"""
    o = []
    for lst, mirror in ((COVER, True), (MIDC, False)):
        for k, x0, y0, x1, y1, h, rm in lst:
            z = DECK if rm == 'Hb' else floor_at((ROOMS.get(rm) or MID.get(rm)), (x0 + x1) / 2, (y0 + y1) / 2)
            o.append((k, x0, y0, x1, y1, z, z + h, 1 if mirror else 0))
            if mirror: o.append((k, -x1, y0, -x0, y1, z, z + h, -1))
    return o


# ---------------------------------------------------------------- lamps: (kind, x, y, height over the floor, lumens, range, room). bulb = electric, big rooms; old = the mine's own oil lamp on its hook (same light, a little warmer); flame = hurricane lamp; candle; sky = the grey light that comes down the air shaft
LAMPS = [
    ('flame', 2152, -1090, 88, 300, 150, 'E1'), ('flame', 2152, -1250, 88, 300, 160, 'E1'), ('flame', 2152, -1410, 88, 300, 160, 'E1'),
    ('flame', 1928, -1040, 88, 300, 150, 'E2'), ('flame', 1928, -1190, 88, 300, 160, 'E2'), ('flame', 1928, -1352, 96, 340, 170, 'T2'),
    ('flame', 1744, -1352, 88, 300, 170, 'R2'), ('flame', 1616, -1352, 88, 300, 170, 'R2'),
    ('flame', 1472, -1352, 96, 460, 200, 'F'), ('flame', 1472, -1090, 96, 420, 190, 'F'),
    ('bulb', 2072, -1660, 100, 640, 260, 'D'), ('bulb', 2140, -1772, 92, 460, 200, 'D'), ('bulb', 1916, -1772, 92, 420, 190, 'D'), ('flame', 1904, -1530, 92, 300, 170, 'D'),
    ('flame', 1776, -1632, 88, 300, 170, 'W'), ('flame', 1648, -1632, 88, 300, 170, 'W'),
    ('bulb', 1456, -1600, 104, 420, 220, 'L1b'), ('bulb', 1232, -1600, 104, 420, 220, 'L1b'),
    ('bulb', 1200, -1296, 106, 620, 250, 'C'), ('bulb', 916, -1600, 104, 420, 210, 'K'), ('bulb', 888, -1400, 104, 360, 190, 'K'),
    ('old', 668, -1408, 104, 420, 220, 'L1a'), ('old', 400, -1408, 104, 400, 210, 'L1a'),
    # 26 Dec 2026: the gallery was too dark in CS2 with two lamps on 736 u; now one every 220 or so, and one a side at the fall of the break-in
    ('flame', 1360, -1064, 88, 400, 210, 'L3'), ('flame', 1150, -1064, 88, 400, 210, 'L3'), ('flame', 936, -1064, 88, 400, 210, 'L3'), ('flame', 728, -1064, 88, 400, 210, 'L3'), ('flame', 616, -1160, 88, 380, 200, 'J'), ('candle', 540, -1024, 42, 220, 150, 'LP'),
    ('flame', 1744, -1776, 94, 320, 180, 'U2a'), ('flame', 1536, -1776, 94, 320, 180, 'U2a'), ('flame', 1328, -1776, 94, 320, 180, 'U2a'),
    ('bulb', 1072, -1744, 100, 460, 220, 'S'), ('flame', 992, -1890, 96, 260, 160, 'S'), ('flame', 784, -1744, 88, 300, 170, 'Q'), ('flame', 584, -1696, 88, 300, 180, 'V'), ('flame', 584, -1540, 88, 260, 160, 'V'),
    ('flame', 848, -1872, 94, 320, 180, 'U2b'), ('flame', 656, -1872, 94, 320, 180, 'U2b'), ('flame', 432, -1872, 94, 320, 180, 'U2b'),
    ('flame', 480, -1176, 88, 340, 190, 'B0'), ('flame', 288, -1176, 88, 380, 200, 'B0'), ('flame', 92, -1150, 92, 320, 170, 'Z'), ('old', 208, -1664, 148, 760, 330, 'H'), ('flame', 168, -1872, 92, 280, 170, 'H'), ('flame', 256, -1280, 88, 260, 150, 'Hn'),
]
LAMPS_MID = [('sky', 0, -1632, 214, 1700, 320, 'H'), ('old', 0, -1420, 168, 900, 340, 'H'), ('flame', 0, -1872, 96, 420, 230, 'Hb'), ('flame', 0, -1052, 92, 420, 190, 'Z')]
COLOR = {('sky', 0): '150 184 232', ('bulb', 1): '255 216 164', ('bulb', -1): '255 200 146', ('bulb', 0): '255 208 155', ('old', 1): '255 200 140', ('old', -1): '255 200 140', ('old', 0): '255 200 140', ('flame', 1): '255 188 116', ('flame', -1): '255 176 100', ('flame', 0): '255 182 108', ('candle', 1): '255 170 96', ('candle', -1): '255 170 96'}
SHADOWED = {(208, -1664), (-208, -1664), (0, -1420)}       # three lamps throw shadows, all in the hall


GAIN = 1.5                                             # first look on 24 Dec: the pools were right, the ground between them too dark
SHADOW_ALSO = {('bulb', 2072, -1660), ('bulb', 1200, -1296), ('bulb', 1072, -1744), ('bulb', 916, -1600)}      # one key lamp in each big room of a side; no place sees more than three of all these


def lamps():
    """[(kind, x, y, height, lumens, range, room, side)] of both halves"""
    G = lambda l: (*l[:4], int(l[4] * GAIN), *l[5:]); return [(*G(l), 1) for l in LAMPS] + [(l[0], -l[1], *G(l)[2:], -1) for l in LAMPS] + [(*G(l), 0) for l in LAMPS_MID]
def shadowed(kind, x, y): return (x, y) in SHADOWED or (kind, abs(x), y) in SHADOW_ALSO


def lamp_z(l, zt=-80.0):
    r = ROOMS.get(l[6]) or MID.get(l[6]); return (DECK if l[6] == 'Hb' else floor_at(r, abs(l[1]) if l[6] in ROOMS else l[1], l[2], zt)) + l[3]


# ---------------------------------------------------------------- for the script (00_config MINE) and the checks
CHARGE_ROOM = (1024, -1424, 1376, -1168, DEEP - 28, DEEP + 142)
POST, STORE, AID = (504, -1064, DEEP), (1072, -1770, UPPER), (2150, -1768, UPPER)
SPEED = 230.0
ROUTES = {       # way points of the three ways from sap A / B to the enemy's (British half; the rest is the mirror)
    'high drive': [(2148, -880), (2152, -1500), (2040, -1756), (1860, -1756), (1700, -1748), (1560, -1776), (1420, -1808), (1216, -1776), (1140, -1760), (1000, -1770), (930, -1872), (800, -1900), (640, -1872), (500, -1840), (320, -1900), (0, -1900)],
    'haulage way': [(1932, -816), (1928, -1352), (1536, -1352), (1450, -1400), (1450, -1500), (1440, -1560), (1400, -1628), (1330, -1632), (1290, -1570), (1180, -1592), (1150, -1640), (1040, -1645), (930, -1530), (890, -1470), (850, -1400), (800, -1385), (735, -1440), (600, -1452), (480, -1409), (380, -1400), (250, -1440), (130, -1500), (0, -1570)],
    'listening gallery': [(1932, -816), (1928, -1352), (1536, -1352), (1490, -1240), (1480, -1064), (1330, -1090), (1160, -1036), (930, -1090), (700, -1036), (616, -1170), (470, -1200), (300, -1150), (130, -1140), (90, -1100), (90, -1050), (0, -1050)],
}
NAV_SEEDS = [(2060, -1600, UPPER), (-2060, -1600, UPPER), (170, -1480, DEEP), (1200, -1216, DEEP), (-1200, -1216, DEEP), (990, -1500, DEEP), (-990, -1500, DEEP), (700, -1880, UPPER), (-700, -1880, UPPER)]      # the seed of the hall stood where the barricade is now, two in the bend on the rails

# ---------------------------------------------------------------- the charge: what the script switches (British half; suffix _ct = the room under the British line; the other is the mirror, _t). World z
CHARGE_FX = dict(
    fx={'blast': ('particles/explosions_fx/explosion_c4_interior.vpcf', (1200, -1296, -340)), 'smoke': ('particles/burning_fx/env_fire_small_smoke.vpcf', (1200, -1296, -386)), 'spark': ('particles/ambient_fx/ambient_sparks.vpcf', (1248, -1296, -346)),
        **{'dust_*_%d' % (i + 1): ('particles/ambient_fx/impact_dirt.vpcf', (x, y, -384)) for i, (x, y) in enumerate(((1280, -1500), (1184, -1130), (1080, -1600), (1440, -1600), (1000, -1064), (1340, -1064), (930, -1500), (1472, -1250)))}},
    light={'fuselight': ('255 190 110', 450, 260, (1248, -1296, -336)), 'flash': ('255 214 160', 12000, 900, (1200, -1296, -330))},
    shake={'shake': (16, 520, 1.6, 40, (1200, -1296, -512)), 'rumble': (4, 1600, 2.5, 12, (1200, -1296, -340))},
    snd={'fuse': ('tw.mine_fuse', (1248, -1296, -346)), 'snd': ('tw.mine_blast', (1200, -1296, -340)), 'ring': ('tw.mine_ring', (1200, -1296, -512)), 'shout_*_ct': ('tw.mine_out_ct', (1280, -1440, -330)), 'shout_*_t': ('tw.mine_out_t', (1280, -1440, -330))},
    lamp=(1200, -1296), near=[(1232, -1600), (1456, -1600), (888, -1400), (1150, -1064), (1360, -1064)],
    wreck=[('mine_wreck_a', 1196, -1292, 24), ('mine_wreck_b', 1072, -1188, -38), ('mine_wreck_c', 1342, -1392, 152)])      # model, x, y, yaw: on the floor of the room, never across a door
CHARGE_WAYS = [[(1260, -1394), (1260, -1570), (1180, -1596)], [(1184, -1184), (1184, -1100), (1090, -1044), (930, -1044)], [(992, -1484), (900, -1560)], [(880, -1560)]]        # the bots' ways out and their standing place (CONFIG.MINE.CHARGE WAY_S, WAY_N, WAY_W, BOT_TO): 32 wide, nothing may stand there. check_mine.py compares them with src/modules/00_config.js: change both
GAPS_OK = [(46, -1825, 14, 'inside the winch: between its drum and the rail of the balcony'), (2097, -1654, 14, 'a bench 18 high fills it, between table and brazier')]          # x (either half), y, within, why


# ---------------------------------------------------------------- CS2's own models that stand down here (skink52's pile): their real sizes, read off the game's files with create/s2/prop_mesh.mjs (27 Dec 2026). placer.STOCK guesses 26 x 44 for a barrel, and with that a barrel stood in the wall
STOCK = {'models/generic/barrel_kit_01/barrel_02_a.vmdl': ((-17.5, -17.5, 0), (17.5, 17.5, 48)), 'models/generic/barrel_kit_01/barrel_03_a.vmdl': ((-17.5, -17.5, 0), (17.5, 17.5, 48)), 'models/generic/crate_wooden_01/crate_wooden_01_c.vmdl': ((-10.9, -21.9, 0), (11.1, 22.1, 22)), 'models/de_overpass/junk/wheelbarrow01a/wheelbarrow01a.vmdl': ((-33.3, -15.0, 0), (34.8, 15.0, 28.2))}
def stock(L):
    """tells look_lib (L) the real sizes, and the real shapes where the installed game can be read: the drawn triangles, and one closed hull of them for what stops a man (CS2's own hull is not known). The shapes are Valve's: they stay in out/step45/stock and go nowhere"""
    import json, subprocess; import numpy as np; import mine_paths as MP; from scipy.spatial import ConvexHull
    d = os.path.join(MP.OUT, 'step45', 'stock'); file = lambda m: os.path.join(d, m.split('/')[-1][:-5] + '.json'); L.BOUNDS.update({m: [list(b[0]), list(b[1])] for m, b in STOCK.items()}); want = [m for m in STOCK if not os.path.isfile(file(m))]
    if want:
        os.makedirs(d, exist_ok=True)
        try: subprocess.run(['node', os.path.join(MP.PROJ, '..', '..', 'create', 's2', 'prop_mesh.mjs'), *[m + '_c' for m in want], '--vpk', os.environ.get('TW_CSGO', r'C:\source1\links\cs2_root\game\csgo'), '--mesh', d], check=True, capture_output=True, creationflags=0x40 if os.name == 'nt' else 0)
        except (OSError, subprocess.CalledProcessError) as e: print("mine_plan.stock: CS2's own shapes cannot be read, boxes of their real size instead:", (getattr(e, 'stderr', b'') or str(e).encode())[-200:])
    for m in STOCK:
        if not os.path.isfile(file(m)): continue
        t = np.concatenate([np.array(q['P'], float).reshape(-1, 3)[np.array(q['I']).reshape(-1, 3)] for q in json.load(open(file(m)))]); v = t.reshape(-1, 3); L._M[(m, False)] = t; L._H[m] = [v[ConvexHull(v).vertices]]
        if np.abs(np.array([v.min(0), v.max(0)]) - STOCK[m]).max() > .2: raise SystemExit('mine_plan.STOCK: %s has another size in the game now: %s' % (m, [v.min(0).round(1).tolist(), v.max(0).round(1).tolist()]))


if __name__ == '__main__':
    a = sum((r[2] - r[0]) * (r[3] - r[1]) for r in rooms().values()); print('%d rooms, %.2f M sq u' % (len(rooms()), a / 1e6), '%d lamps, %d pieces of cover' % (len(lamps()), len(cover())))
    print('sap A %.1f deg, sap B %.1f deg' % tuple(math.degrees(math.atan((z0 - z1) / d)) for z0, z1, d in ((-80, UPPER, 576), (-80, -232, 464))))
