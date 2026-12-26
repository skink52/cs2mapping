"""The new mines of mg_trenchwarfare (24 Dec 2026): the one plan everything reads (patch_mine.py, mine_mesh.py, build_mine.py, check_mine.py, mine_view.py).
British half (x > 0), world units, 16-u grid; the German half is the mirror (x -> -x). Two levels: deep floor DEEP, upper floor UPPER. AI-generated (Claude) for skink52.

ROOMS   name: (x0, y0, x1, y1, floor, roof over floor, what).  floor = a number or ('x' | 'y', a0, z0, a1, z1) for a ramp; z0 None = the floor of the trench it leaves (each side has its own)
HEADS   the open cuts that lead down from the trench, with the daylight in them; behind YP the incline has a roof
COVER   what stops bullets and hides men: (kind, x0, y0, x1, y1, height), over the floor of the room it stands in"""
import math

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
    'K': (848, -1680, 1024, -1328, DEEP, 120, 'turn-out: the haulage way steps 192 u sideways'),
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
COVER = [
    ('screen', 436, -1392, 460, -1328, 76, 'L1a'), ('screen', 708, -1488, 732, -1424, 76, 'L1a'),
    ('screen', 936, -1456, 960, -1328, 76, 'K'), ('timber', 960, -1536, 1008, -1472, 56, 'K'),
    ('low', 1084, -1296, 1108, -1200, 50, 'C'), ('low', 1300, -1392, 1324, -1296, 50, 'C'), ('charge', 1152, -1332, 1248, -1260, 42, 'C'),
    ('screen', 1124, -1680, 1148, -1616, 76, 'L1b'), ('screen', 1360, -1584, 1384, -1520, 76, 'L1b'),
    ('bags', 1408, -1216, 1460, -1152, 74, 'F'), ('bags', 1484, -1496, 1536, -1432, 74, 'F'),
    ('bags', 1240, -1053, 1304, -1008, 74, 'L3'), ('bags', 1000, -1120, 1064, -1075, 74, 'L3'), ('bags', 780, -1053, 844, -1008, 74, 'L3'),
    ('bags', 376, -1165, 440, -1120, 74, 'B0'), ('bags', 168, -1232, 213, -1168, 74, 'B0'),
    ('screen', 1932, -1712, 1956, -1584, 76, 'D'),
    ('screen', 1648, -1840, 1672, -1787, 76, 'U2a'), ('screen', 1424, -1765, 1448, -1712, 76, 'U2a'),
    ('bombs', 1032, -1864, 1112, -1792, 72, 'S'),
    ('screen', 756, -1868, 780, -1808, 76, 'U2b'), ('screen', 520, -1936, 544, -1876, 76, 'U2b'),
    ('screen', 188, -1472, 212, -1344, 76, 'H'), ('low', 90, -1720, 186, -1696, 50, 'H'),
    ('truck', 560, -1430, 632, -1386, 46, 'L1a'), ('truck', 1444, -1622, 1516, -1578, 46, 'L1b'), ('tipped', 116, -1612, 188, -1562, 40, 'H'),
    ('rail', 72, -1824, 200, -1808, 36, 'Hb'),
]
MIDC = [('pump', -64, -1800, 64, -1716, 104, 'H'), ('hoist', -36, -1668, 36, -1596, 46, 'H'), ('low', -48, -1512, 48, -1488, 50, 'H'),
        ('winch', -66, -1884, 66, -1820, 82, 'Hb'), ('fall', -52, -1216, 52, -1088, 90, 'Z')]


def cover():
    """[(kind, x0, y0, x1, y1, z0, z1, side)] for both halves, in world z"""
    o = []
    for lst, mirror in ((COVER, True), (MIDC, False)):
        for k, x0, y0, x1, y1, h, rm in lst:
            z = DECK if rm == 'Hb' else floor_at((ROOMS.get(rm) or MID.get(rm)), (x0 + x1) / 2, (y0 + y1) / 2)
            o.append((k, x0, y0, x1, y1, z, z + h, 1 if mirror else 0))
            if mirror: o.append((k, -x1, y0, -x0, y1, z, z + h, -1))
    return o


# ---------------------------------------------------------------- lamps: (kind, x, y, height over the floor, lumens, range, room). bulb = electric, big rooms; flame = hurricane lamp; candle; sky = the grey light that comes down the air shaft
LAMPS = [
    ('flame', 2152, -1090, 88, 300, 150, 'E1'), ('flame', 2152, -1250, 88, 300, 160, 'E1'), ('flame', 2152, -1410, 88, 300, 160, 'E1'),
    ('flame', 1928, -1040, 88, 300, 150, 'E2'), ('flame', 1928, -1190, 88, 300, 160, 'E2'), ('flame', 1928, -1352, 96, 340, 170, 'T2'),
    ('flame', 1744, -1352, 88, 300, 170, 'R2'), ('flame', 1616, -1352, 88, 300, 170, 'R2'),
    ('flame', 1472, -1352, 96, 460, 200, 'F'), ('flame', 1472, -1090, 96, 420, 190, 'F'),
    ('bulb', 2072, -1660, 100, 640, 260, 'D'), ('bulb', 2140, -1772, 92, 460, 200, 'D'), ('bulb', 1916, -1772, 92, 420, 190, 'D'), ('flame', 1904, -1530, 92, 300, 170, 'D'),
    ('flame', 1776, -1632, 88, 300, 170, 'W'), ('flame', 1648, -1632, 88, 300, 170, 'W'),
    ('bulb', 1456, -1600, 104, 420, 220, 'L1b'), ('bulb', 1232, -1600, 104, 420, 220, 'L1b'),
    ('bulb', 1200, -1296, 106, 620, 250, 'C'), ('bulb', 916, -1600, 104, 420, 210, 'K'), ('bulb', 888, -1400, 104, 360, 190, 'K'),
    ('bulb', 668, -1408, 104, 420, 220, 'L1a'), ('bulb', 400, -1408, 104, 400, 210, 'L1a'),
    # 26 Dec 2026: the gallery was too dark in CS2 with two lamps on 736 u; now one every 220 or so, and one a side at the fall of the break-in
    ('flame', 1360, -1064, 88, 400, 210, 'L3'), ('flame', 1150, -1064, 88, 400, 210, 'L3'), ('flame', 936, -1064, 88, 400, 210, 'L3'), ('flame', 728, -1064, 88, 400, 210, 'L3'), ('flame', 616, -1160, 88, 380, 200, 'J'), ('candle', 540, -1024, 42, 220, 150, 'LP'),
    ('flame', 1744, -1776, 94, 320, 180, 'U2a'), ('flame', 1536, -1776, 94, 320, 180, 'U2a'), ('flame', 1328, -1776, 94, 320, 180, 'U2a'),
    ('bulb', 1072, -1744, 100, 460, 220, 'S'), ('flame', 992, -1890, 96, 260, 160, 'S'), ('flame', 784, -1744, 88, 300, 170, 'Q'), ('flame', 584, -1696, 88, 300, 180, 'V'), ('flame', 584, -1540, 88, 260, 160, 'V'),
    ('flame', 848, -1872, 94, 320, 180, 'U2b'), ('flame', 656, -1872, 94, 320, 180, 'U2b'), ('flame', 432, -1872, 94, 320, 180, 'U2b'),
    ('flame', 480, -1176, 88, 340, 190, 'B0'), ('flame', 288, -1176, 88, 380, 200, 'B0'), ('flame', 92, -1150, 92, 320, 170, 'Z'), ('bulb', 208, -1664, 148, 760, 330, 'H'), ('flame', 168, -1872, 92, 280, 170, 'H'), ('flame', 256, -1280, 88, 260, 150, 'Hn'),
]
LAMPS_MID = [('sky', 0, -1632, 214, 1700, 320, 'H'), ('bulb', 0, -1420, 168, 900, 340, 'H'), ('flame', 0, -1872, 96, 420, 230, 'Hb'), ('flame', 0, -1052, 92, 420, 190, 'Z')]
COLOR = {('sky', 0): '150 184 232', ('bulb', 1): '255 216 164', ('bulb', -1): '255 200 146', ('bulb', 0): '255 208 155', ('flame', 1): '255 188 116', ('flame', -1): '255 176 100', ('flame', 0): '255 182 108', ('candle', 1): '255 170 96', ('candle', -1): '255 170 96'}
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
    'haulage way': [(1932, -816), (1928, -1352), (1536, -1352), (1450, -1400), (1450, -1560), (1390, -1630), (1160, -1580), (1024, -1580), (900, -1560), (890, -1420), (760, -1390), (560, -1456), (400, -1440), (250, -1420), (170, -1330 - 10), (0, -1450)],
    'listening gallery': [(1932, -816), (1928, -1352), (1536, -1352), (1490, -1240), (1480, -1064), (1330, -1090), (1160, -1036), (930, -1090), (700, -1036), (616, -1170), (470, -1200), (300, -1150), (130, -1140), (90, -1100), (90, -1050), (0, -1050)],
}
if __name__ == '__main__':
    a = sum((r[2] - r[0]) * (r[3] - r[1]) for r in rooms().values()); print('%d rooms, %.2f M sq u' % (len(rooms()), a / 1e6), '%d lamps, %d pieces of cover' % (len(lamps()), len(cover())))
    print('sap A %.1f deg, sap B %.1f deg' % tuple(math.degrees(math.atan((z0 - z1) / d)) for z0, z1, d in ((-80, UPPER, 576), (-80, -232, 464))))
