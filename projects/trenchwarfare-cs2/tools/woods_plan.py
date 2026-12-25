"""The plan of the way to the wood and of the wood itself, one design mirrored for both sides: outline, wire, ground, set pieces. Used by tools/patch_woods.py (writes the map), check_play.py (outline) and previews.
Nothing here reads or writes a map: props come in as look_lib.prop_rows, the ground as look_lib.ground. AI-generated (Claude) for skink52, 24 Dec 2026.

Outline (British side, x mirrored for the Germans): the 110-u gap at the end of the fire trench opens at once to about 200 u, the lane is about 300 u wide half way and 430 u where it meets the wood.
Clip walls, wire, screens and the shelf of firm ground all follow the same chords of about 127 u, so what stops a player is what they see:
  chord line            the player clip
  WIRE u outside        one unbroken barbed-wire fence on screw pickets
  COIL u outside        rolls of wire at its foot (part of the chords)
  SCREEN u outside      hessian road screens (lane, enemy side only), felled-tree obstacles (wood), field telephone line (lane, outer side)
Ground: pits inside the outline are filled to a shallow hollow no steeper than SLOPE, the fill goes on SHELF u beyond the wire and then falls away into what is left of the old crater. Shell holes to fight from are dug
where the plan wants them. The ground round the two brown trees skink52 placed keeps its height."""
import math
import numpy as np
from shapely.geometry import LineString, Point, Polygon

WIRE, COIL, SCREEN, SHELF, SLOPE = 24.0, 60.0, 74.0, 120.0, 0.58
SPINE = [(1716.0, 992.0), (1716.0, 1087.0), (1080.0, 1640.0)]                  # the line players run (check_play)
OUTER = [(1771, 996), (1812, 1096), (1802, 1190), (1715, 1310), (1590, 1455), (1500, 1590), (1440, 1730), (1370, 1860), (1290, 1990), (1215, 2120), (1130, 2285), (905, 2430), (755, 2455), (455, 2493), (300, 2482), (150, 2498), (0, 2478)]
INNER = [(1661, 996), (1606, 1062), (1490, 1142), (1342, 1262), (1210, 1368), (1090, 1452), (960, 1504), (850, 1528), (650, 1527), (0, 1527)]
LANE_IN, LANE_OUT = 740.0, 1130.0                                                               # arc length of the lane on each line
KEEP = [(-652.0, 1573.0), (299.0, 2484.0)]                                                      # skink52's brown trees: ground untouched
HOLES = [(690, 1690, 84, 28), (905, 1950, 88, 27), (215, 2120, 96, 33), (690, 2290, 84, 26), (1310, 1610, 86, 24)]          # x, y, radius, depth; both sides
MID = [(0, 1846, 92, 32)]
PADS = [(0, 1638, 104), (690, 1862, 100), (-690, 1862, 100), (1198, 1712, 80), (-1198, 1712, 80)]          # x, y, radius of ground levelled for the limber, the gun pits and the bag walls
MDL = lambda n: 'models/tw/%s/%s.vmdl' % (n, n)
POLY = Polygon([(x, y) for x, y in OUTER] + [(-x, y) for x, y in OUTER[::-1][1:]] + [(-x, y) for x, y in INNER] + [(x, y) for x, y in INNER[::-1][1:]])


def chords():
    """[dict(side, line 'in' / 'out', i, a, b, mid, yaw, out = unit vector away from play, lane)] in a fixed order"""
    R = []
    for line, pts, lane in (('in', INNER, LANE_IN), ('out', OUTER, LANE_OUT)):
        l = LineString(pts); n = int(round(l.length / 127.0)); P = [np.array(l.interpolate(k / n, normalized=True).coords[0]) for k in range(n + 1)]
        for s in (1, -1):
            for i in range(n):
                a, b = P[i] * (s, 1), P[i + 1] * (s, 1); d = (b - a) / np.linalg.norm(b - a); o = np.array([-d[1], d[0]]); m = (a + b) / 2
                if POLY.contains(Point(*(m + o * 40))): o = -o      # (8 u was too near at two German bends: fence and clip stood 24 u inside the play area)
                R.append(dict(side=s, line=line, i=i, a=a, b=b, mid=m, L=float(np.linalg.norm(b - a)), yaw=math.degrees(math.atan2(d[1], d[0])), out=o, lane=(i + .5) * l.length / n < lane))
    return R
CH = chords()
PLAY = Polygon([c['a'] for c in CH if c['line'] == 'out' and c['side'] > 0] + [(0, 2478)] + [c['a'] for c in CH if c['line'] == 'out' and c['side'] < 0][::-1] + [c['a'] for c in CH if c['line'] == 'in' and c['side'] < 0] + [(0, 1527)] + [c['a'] for c in CH if c['line'] == 'in' and c['side'] > 0][::-1])          # what the clip walls enclose
inside = lambda x, y, grow=0.0: (PLAY.buffer(grow) if grow else PLAY).contains(Point(x, y))


def spine_gap(x, y): return LineString(SPINE).distance(Point(abs(x), y))


# ---------------------------------------------------------------- ground
def deep(grid):
    """look_lib.ground leaves out faces under z -190 (galleries) and says 0 there; the deepest pit in this area has some. Closes such holes in the grid from their rims, in place"""
    from scipy import ndimage
    a, b, c, d = (6400 - 2752) // 4, (6400 - 1096) // 4, (7424 - 2048) // 4, (7424 + 2048) // 4; g = grid[a:b, c:d]; lab, n = ndimage.label(g == 0); done = 0
    for k in range(1, n + 1):
        m = lab == k; rim = ndimage.binary_dilation(m) & ~m
        if rim.any() and np.median(g[rim]) < -140: idx = ndimage.distance_transform_edt(m, return_distances=False, return_indices=True); g[m] = g[idx[0][m], idx[1][m]] - 3; done += int(m.sum())
    return done


GX, GY = np.arange(-2048, 2049, 16.0), np.arange(960, 2753, 16.0)
def heights(z):
    """(old, new) height grids [iy, ix] over GX x GY; z = the ground's height function"""
    from scipy import ndimage
    import shapely
    H = np.array([[z(x, y) for x in GX] for y in GY]); X, Y = np.meshgrid(GX, GY); Q = shapely.points(X, Y); d = shapely.distance(PLAY, Q)          # 0 inside
    base = ndimage.gaussian_filter(np.clip(H, -8, 14), 9.0); new = H.copy()
    floor = base - 20 - np.maximum(0, d - SHELF) * 0.8; floor[(d > SHELF + 150)] = -1e4; new = np.maximum(new, floor); new = np.where(d <= SHELF, np.minimum(new, base + 20), new)
    s = np.where(d <= SHELF, SLOPE, 1.0)          # fill only: every point is at least its neighbour minus the slope
    for _ in range(60):
        o = new.copy()
        for dy, dx in ((0, 1), (1, 0), (0, -1), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)): new = np.maximum(new, np.where(d < SHELF + 150, np.roll(np.roll(o, dy, 0), dx, 1) - s * 16 * math.hypot(dx, dy), -1e4))
        if np.abs(new - o).max() < .05: break
    f = new - H; new = H + ndimage.gaussian_filter(f, .8) * (f > 0) + 0 * f; new = np.where(f < 0, H + f, new)
    for hx, hy, r, dp in [(s_ * h[0],) + tuple(h[1:]) for h in HOLES for s_ in (1, -1)] + MID:
        a = np.arctan2(Y - hy, X - hx); q = np.hypot(X - hx, Y - hy) / (r * (1 + .10 * np.sin(2 * a + hx) + .06 * np.sin(3 * a + hy))); dig = dp * np.clip(1 - q ** 2, 0, 1) ** 1.25; w = np.exp(-((q - 1.12) / .22) ** 2) * 5.0
        flat = float(np.median(new[(q < 1.3) & (q > .9)])); new = np.where(q < 1, new + (flat - new) * np.clip((1 - q) * 3, 0, 1) * .8, new) - dig + w
    for px, py, r in PADS: q = np.hypot(X - px, Y - py) / r; k = np.clip((1.15 - q) / .45, 0, 1); k = k * k * (3 - 2 * k); new = new * (1 - k) + float(np.median(new[q < 1])) * k
    ends = {}; K_ = np.zeros_like(new); S_ = np.zeros_like(new); M_ = np.zeros_like(new)          # the strip under the wire and the screens runs even from chord to chord: a stiff 128-u section would hang over a crater's lip
    for c in CH:
        for e in 'ab': p = c[e] + c['out'] * 34; ends.setdefault(tuple(np.round(c[e]).astype(int)), []).append(float(new[np.hypot(X - p[0], Y - p[1]) < 34].mean()))
    for c in CH:
        u = (c['b'] - c['a']) / c['L']; t_ = np.clip(((X - c['a'][0]) * u[0] + (Y - c['a'][1]) * u[1]) / c['L'], 0, 1); px, py = X - c['a'][0] - u[0] * t_ * c['L'], Y - c['a'][1] - u[1] * t_ * c['L']; o = px * c['out'][0] + py * c['out'][1]; g = np.hypot(px - o * c['out'][0], py - o * c['out'][1])
        k = np.clip((92 - np.abs(o - 36)) / 44, 0, 1) * np.clip(1 - g / 24, 0, 1); k = k * k * (3 - 2 * k); ha, hb = (np.mean(ends[tuple(np.round(c[e]).astype(int))]) for e in 'ab'); K_ += k; S_ += k * (ha + (hb - ha) * t_); M_ = np.maximum(M_, k)
    new = np.where(K_ > 1e-6, new * (1 - M_) + S_ / np.maximum(K_, 1e-6) * M_, new)
    w = np.clip((Y - 1096) / 48, 0, 1) * np.clip((2690 - Y) / 60, 0, 1)          # trench end and its parapet sheet
    for kx, ky in KEEP: w = w * np.clip((np.hypot(X - kx, Y - ky) - 40) / 70, 0, 1)
    return H, H + (new - H) * w


def lift(H, N):
    """the change of height as a bilinear function of arrays x, y (0 outside the grid)"""
    D = N - H
    def f(x, y):
        x, y = np.asarray(x, float), np.asarray(y, float); u, v = (x - GX[0]) / 16, (y - GY[0]) / 16; ok = (u >= 0) & (v >= 0) & (u <= len(GX) - 1) & (v <= len(GY) - 1); i = np.clip(u.astype(int), 0, len(GX) - 2); j = np.clip(v.astype(int), 0, len(GY) - 2); a, b = np.clip(u - i, 0, 1), np.clip(v - j, 0, 1)
        return np.where(ok, (D[j, i] * (1 - a) + D[j, i + 1] * a) * (1 - b) + (D[j + 1, i] * (1 - a) + D[j + 1, i + 1] * a) * b, 0.0)
    return f


# ---------------------------------------------------------------- what goes, what stays
FENCE = ('wire_fence_a', 'wire_fence_b', 'wire_coil', 'cheval')
CLUTTER = ('stump_', 'log_fallen', 'sandbag_', 'crate_', 'tl_', 'duckboard', 'wreck_wheel', 'screen_hessian', 'helmet_', 'casings', 'ammo_', 'revet_')
short = lambda p: p['model'].split('/')[-1][:-5]
is_tree = lambda n: 'tree_' in n and 'shattered' not in n
def goes(p):
    """why a generated prop of the old wood leaves, or ''"""
    n = short(p); x, y = p['o'][0], p['o'][1]
    if y < 1010 or abs(x) > 1900 or y > 2700: return ''
    if n in FENCE: return 'old fence' if inside(x, y, 75) else ''
    if p['vg'] == 'tw_screens': return 'old screens'
    if n.startswith(CLUTTER) or n.startswith('tree_shattered'):
        if inside(x, y, 105): return 'old scatter in the wood'
        if y > 1040 and abs(x) > 1500 and y < 1700 and p['vg'] == 'tw_gen': return 'old track to the wood'
    return ''


# ---------------------------------------------------------------- set pieces: British side; f = 'x' front along local x, 'y' front along local y, '' none (how the German copy is turned)
P_ = [  # model British, model German, x, y, yaw, front, solid, reach of the search, why
    ('wd_nest_a', 'wd_nest_b', 690, 1865, 176, 'x', '6', 70, 'abandoned machine-gun pit'),
    ('wd_breastwork_a', 'wd_breastwork_a', 1010, 1740, 84, 'y', '6', 60, 'log breastwork at the lane\'s mouth'),
    ('wd_breastwork_b', 'wd_breastwork_b', 930, 2130, 98, 'y', '6', 60, 'shot-up log breastwork'),
    ('wd_breastwork_b', 'wd_breastwork_b', 335, 1690, 80, 'y', '6', 60, 'shot-up log breastwork, south'),
    ('wd_breastwork_a', 'wd_breastwork_a', 405, 2222, 96, 'y', '6', 60, 'log breastwork, north'),
    ('sandbag_wall_128', 'sandbag_wall_128', 560, 2090, 78, 'y', '6', 60, 'bag wall'),
    ('sandbag_low_128', 'sandbag_low_128', 1165, 1905, 104, 'y', '6', 60, 'bags at the telephone post'),
    ('log_fallen', 'log_fallen', 800, 1634, 8, '', '6', 90, 'felled trunk'),
    ('log_fallen', 'log_fallen', 330, 2384, 8, '', '6', 90, 'felled trunk'),
    ('wd_breastwork_b', 'wd_breastwork_b', 1590, 1345, 136, 'y', '6', 50, 'shot-up log breastwork in the lane'),
    ('log_fallen', 'log_fallen', 1405, 1482, 132, '', '6', 70, 'felled trunk in the lane'),
    ('wd_breastwork_a', 'wd_breastwork_a', 1198, 1712, 80, 'y', '6', 60, 'log breastwork in the lane'),
    ('tree_shattered_c', 'tree_shattered_c', 585, 1640, 40, '', '6', 60, 'splintered tree at a shell hole'),
    ('tree_shattered_a', 'tree_shattered_a', 985, 2010, 200, '', '6', 60, 'splintered tree at a shell hole'),
    ('tree_shattered_d', 'tree_shattered_d', 170, 2215, 310, '', '6', 110, 'splintered tree at a shell hole'),
    ('tree_shattered_b', 'tree_shattered_b', 1290, 1725, 80, '', '6', 60, 'splintered tree at a shell hole'),
    ('stump_a', 'stump_a', 430, 1600, 10, '', '6', 60, 'stump'), ('stump_a', 'stump_a', 760, 2230, 120, '', '6', 60, 'stump'), ('stump_b', 'stump_b', 820, 1890, 250, '', '6', 60, 'stump'), ('stump_a', 'stump_a', 250, 1960, 77, '', '6', 60, 'stump'), ('stump_b', 'stump_b', 1400, 1540, 77, '', '6', 60, 'stump'),
    ('crate_long', 'crate_german', 765, 1930, 25, '', '6', 60, 'ammunition crates behind the gun'), ('crate_long', 'crate_german', 1130, 1840, 100, '', '6', 60, 'crate at the telephone post'),
    ('tl_bagpile', 'tl_bagpile', 900, 1770, 30, '', '6', 60, 'dumped bags'), ('tl_wirereel', 'tl_wirereel', 1255, 1870, 60, '', '0', 50, 'wire reel'), ('tl_planks', 'tl_planks', 1660, 1180, 50, '', '0', 60, 'planks in the lane'),
    ('duckboard_128', 'duckboard_128', 1716, 1064, 92, '', '0', 44, 'last duckboard of the trench'),
    ('wd_grave_gb', 'wd_grave_de', 1062, 2222, 214, 'x', '6', 60, 'field grave'), ('wd_grave_gb', 'wd_grave_de', 1010, 2275, 220, 'x', '6', 60, 'field grave')]
SEEDS = [(1110, 1780), (1110, 2230)]          # the nav seeds: nothing solid on them
MIDDLE = [('wd_limber', -20, 1636, 6, '6', 48, 'broken limber'), ('log_fallen', 0, 2110, 50, '6', 60, 'felled trunk in the middle'), ('stump_a', -10, 2330, 0, '6', 40, 'stump')]
LOW = {'wd_nest_a', 'wd_nest_b', 'wd_breastwork_a', 'wd_breastwork_b', 'wd_abatis_a', 'wd_abatis_b', 'wd_cable', 'wd_grave_gb', 'wd_grave_de', 'wd_limber', 'wd_vickers', 'wd_mg08'}          # their lowest points are meant to be in the ground
FADE = {'wd_cable': (1900, 2300), 'casings': (900, 1200), 'helmet_brodie': (900, 1200), 'helmet_stahl': (900, 1200), 'tl_planks': (1500, 1900), 'tl_wirereel': (1500, 1900), 'tk_phone_gb': (900, 1200), 'tk_phone_de': (900, 1200), 'wd_vickers': (2100, 2500), 'wd_mg08': (2100, 2500)}
TINTAS = {'wd_nest': 'sandbag_low', 'wd_breast': 'log_fallen', 'wd_abatis': 'log_fallen'}


def on_line(c, off, z):
    """origin and angles of a 128-u piece on chord c, off u outside the clip wall, laid along the ground"""
    m = c['mid'] + c['out'] * off; h = [z(*(c['a'] + (c['b'] - c['a']) * q + c['out'] * off)) for q in (0, 1, .25, .5, .75)]; h[0], h[1] = max(h[0], h[2] - 12), max(h[1], h[4] - 12); up = max([0.0] + [v - h[0] - (h[1] - h[0]) * q - 5 for v, q in zip(h[2:], (.25, .5, .75))])          # an end over the trench does not dip into it; over a hump it stands on the hump
    return [float(m[0]), float(m[1]), (h[0] + h[1]) / 2 + up - .5], [-math.degrees(math.atan((h[1] - h[0]) / c['L'])), c['yaw'], 0.0]


TAILS = {      # where the way's wire begins, at the end of the fire trench, it runs out (skink52, 25 Dec 2026: "stops a bit abruptly"): (line, sides) -> pieces from .. to (|x|, y), lean, sunk, scale of depth and height, how far the far end drops into the ground
    ('in', (1, -1)): [('wire_fence_a', (1627, 998), (1529, 1012), 7, 2, 1, .95, 12), ('wire_fence_b', (1531, 1011), (1424, 1003), 24, 3, 1, .82, 10)],          # side 1: its end meets the belt in front of the trench at x 1401
    ('in', (-1,)): [('wire_coil', (1436, 1004), (1340, 990), 12, 7, 1.1, .62, 8)],
    ('out', (1, -1)): [('wire_fence_b', (1801, 1011), (1897, 990), -8, 1, 1, .93, 24), ('wire_fence_a', (1895, 991), (1994, 1003), -31, 3, 1, .8, 34), ('wire_coil', (1990, 1000), (2084, 984), -10, 8, 1.15, .55, 8)]}


def tails(z):
    R = []
    for (line, sides), P in TAILS.items():
        for s in sides:
            for n, a, b, lean, sunk, sy, sz, drop in P:
                a, b = np.array(a, float) * (s, 1), np.array(b, float) * (s, 1); d = b - a; q = float(np.linalg.norm(d)); o, g = on_line(dict(a=a, b=b, mid=(a + b) / 2, out=np.zeros(2), L=q, yaw=math.degrees(math.atan2(d[1], d[0]))), 0.0, z)
                R.append(dict(model=MDL(n), o=[o[0], o[1], o[2] - sunk - drop / 2], a=[g[0] + math.degrees(math.atan(drop / q)), g[1], float(lean * s)], s=[q / 128 * 1.01, sy, sz], solid='0', why='the wire runs out at the trench end', vg='tw_gen'))
    return R


def user_wire(props, z):
    """skink52's fences and rolls of wire along the way and the wood: ([(row, row at its place on the new line)], {kind: chords left for ours})"""
    free = {k: list(range(len(CH))) for k in ('fence', 'coil')}; moved = []; free['coil'] = [j for j in free['coil'] if CH[j]['i']]
    for p in sorted((p for p in props if short(p) in FENCE and p['o'][1] > 1010 and inside(p['o'][0], p['o'][1], 110)), key=lambda p: (short(p), p['o'])):
        kind = 'coil' if short(p) == 'wire_coil' else 'fence'; j = min((j for j in free[kind] if (CH[j]['side'] > 0) == (p['o'][0] > 0) or abs(p['o'][0]) < 70), key=lambda j: math.dist(CH[j]['mid'], p['o'][:2])); free[kind].remove(j)
        o, a = on_line(CH[j], COIL if kind == 'coil' else WIRE, z); moved.append((p, dict(p, o=o, a=a)))
    return moved, free


def plan(L, props, z, users):
    """L = look_lib; props = rows as they will stand after skink52's edits; z(x, y) = the NEW ground; users(p) -> True for a piece of skink52's.
    -> dict(gone=[(p, why)], add=[dict(model, o, a, s, solid, why, vg)], user=[(p, new place)], left=[...])"""
    G = dict(z=z)
    for k, b in list(L.BOUNDS.items()):          # roots, stakes and the lowest bags are meant to be in the ground: seat on the origin's height
        if k.startswith('models/tw/') and b[0][2] < -2 and (k.split('/')[-1][:-5] in LOW or k.split('/')[-1].startswith(('stump_', 'tree_shattered', 'log_fallen'))): L.BOUNDS[k] = [[b[0][0], b[0][1], 0.0], b[1]]
    gone, stay, uw = [], [], []
    for p in props:
        if users(p): (uw if short(p) in FENCE and inside(p['o'][0], p['o'][1], 110) and p['o'][1] > 1010 else stay).append(p); continue
        w = goes(p); (gone.append((p, w)) if w else stay.append(p))
    add, left = [], []
    # ---- the wire: skink52's own pieces take the chord nearest to where they put them, ours fill every other one
    moved, free = user_wire(uw, z); pose = lambda c, off: on_line(c, off, z)
    for j in free['fence']:
        c = CH[j]
        if not c['i']: d = (c['b'] - c['a']) / c['L']; q = c['a'] + d * 26; c = dict(c, a=q, mid=(q + c['b']) / 2, L=c['L'] - 26)          # the first section starts on the bank, not over the trench
        o, a = pose(c, WIRE); add.append(dict(model=MDL('wire_fence_' + 'ab'[(c['i'] * 3 + (c['line'] == 'in')) % 2]), o=o, a=a, s=[c['L'] / 128 * 1.01, 1, 1], solid='0', why='wire along the way to the wood', vg='tw_gen'))
    for j in free['coil']:
        c = CH[j]
        if c['i'] and (c['i'] * 5 + (c['line'] == 'in') * 2) % 7 < (4 if c['lane'] and c['line'] == 'in' else 3 if c['lane'] else 2): o, a = pose(c, COIL); add.append(dict(model=MDL('wire_coil'), o=o, a=a, s=[1, 1, 1], solid='0', why='roll of wire at the fence', vg='tw_gen'))
    add += tails(z)
    # ---- behind the wire
    for c in CH:
        n = None
        if c['line'] == 'in' and c['lane'] and c['i'] in (1, 2, 4, 5): n, off, yaw = ('screen_hessian_a', 'screen_hessian_b')[c['i'] % 2], SCREEN + 14, c['yaw']; vg = 'tw_screens'
        elif not c['lane'] and c['i'] % 3 == 1: n, off, yaw, vg = ('wd_abatis_a', 'wd_abatis_b')[(c['i'] // 3 + (c['side'] > 0)) % 2], SCREEN + 38, math.degrees(math.atan2(-c['out'][1], -c['out'][0])) - 90, 'tw_gen'
        elif c['line'] == 'in' and c['i'] == 6: n, off, yaw, vg = 'cheval', SCREEN + 30, c['yaw'] + 8, 'tw_gen'
        if n:
            m = c['mid'] + c['out'] * off; p = L.seat(G, dict(model=MDL(n), o=[float(m[0]), float(m[1]), 0.0], a=[0.0, yaw, 0.0], s=[1, 1, 1]), sink=1.0); add.append(dict(p, solid='0' if n.startswith('wd_') else '6', why='behind the wire', vg=vg))
    solid = lambda p: str(p.get('solid', '6')) not in ('0', '')
    # ---- living trees on the wire or on the run leave; the others are part of the room
    keep = []
    for p in stay:
        n = short(p); x, y = p['o'][0], p['o'][1]
        if is_tree(n) and not users(p) and 1010 < y < 2650 and abs(x) < 1950 and (abs(PLAY.exterior.distance(Point(x, y)) * (-1 if inside(x, y) else 1) - 10) < 34 or spine_gap(x, y) < 58): gone.append((p, 'tree on the wire or on the run')); continue
        keep.append(p)
    grass = lambda p: L.bounds(p['model']) is None; soft = lambda p: any(k in short(p) for k in ('dogwood', 'viburnum'))
    room = L.Room([p for p in keep + [a for a in add if 'wire' not in a['model'] and 'abatis' not in a['model']] if not grass(p) and not soft(p)]); new = []
    def try_(n, x, y, yaw, sol, reach, why, side, pad=36.0):
        no = {}; pad = 8.0 if n.startswith(('stump', 'tree', 'crate', 'tl_', 'wd_grave')) else pad
        for dx, dy in sorted(((i, j) for i in range(-reach, reach + 1, 12) for j in range(-reach, reach + 1, 12)), key=lambda d: (d[0] ** 2 + d[1] ** 2, d)):
            if side == 0 and abs(dx) > 40: continue
            p = dict(model=MDL(n), o=[x + dx, y + dy, 0.0], a=[0.0, yaw, 0.0], s=[1, 1, 1]); b = room.box(p); C = [b['c'] + b['ax'] * i * b['h'][0] + b['ay'] * j * b['h'][1] for i in (-1, 0, 1) for j in (-1, 0, 1)]
            if not all(inside(*q, grow=-44 if sol != '0' else -20) for q in C): no['outline'] = no.get('outline', 0) + 1; continue
            if sol != '0' and any(math.hypot(abs(x + dx) - sx, y + dy - sy) < 34 + max(b['h'][:2]) for sx, sy in SEEDS): no['nav seed'] = no.get('nav seed', 0) + 1; continue
            if sol != '0' and min(spine_gap(*q) for q in C) < 46: no['run'] = no.get('run', 0) + 1; continue
            p = L.seat(G, p, grid=9.0, sink=.8, lean=9.0)
            if p['rough'] > (20 if n == 'log_fallen' else 11 if n.startswith('wd_breast') else 15 if n.startswith('wd_') else 9 if n.startswith('sandbag') else 12): no['uneven'] = no.get('uneven', 0) + 1; continue
            h = [q for q in room.hits(p, pad if sol != '0' else 4.0, 0.0) if not (is_tree(short(q)) and not users(q) and (side == 0 or 'wall in the lane' in why or 'small_beech' in short(q)))]
            if h: no[short(h[0])] = no.get(short(h[0]), 0) + 1; continue
            if n.startswith('wd_breast'):          # the lowest log lies in the ground along its whole length, both faces
                R = L.rot(p['a']); gap = [float(v[2] - z(v[0], v[1])) for u in np.linspace(b['h'][0] * -.95, b['h'][0] * .95, 9) for w in (-5, 5) for v in [np.array(p['o']) + R @ np.array([u, w, 0.0])]]; p['o'][2] -= min(max(4.0, max(gap) + 1), 14.0); q_ = round(max(gap), 1); p['sunk'] = q_
            q = dict(p, solid=sol, why=why, vg='tw_gen', moved=[dx, dy]); room.add(q); add.append(q); new.append(q); return q
        left.append(dict(model=n, at=[round(x), round(y)], why=no)); return None
    turn = lambda yaw, f, s: yaw if s > 0 else (180 - yaw if f == 'x' else -yaw if f == 'y' else 180 - yaw)
    def extra(n, base, dx, dy, dz, yaw, why, sol='0'):
        """a piece placed relative to another (its local x, y)"""
        t = math.radians(base['a'][1]); x, y = base['o'][0] + dx * math.cos(t) - dy * math.sin(t), base['o'][1] + dx * math.sin(t) + dy * math.cos(t); p = dict(model=MDL(n), o=[x, y, 0.0], a=[0.0, base['a'][1] + yaw, 0.0], s=[1, 1, 1])
        if dz is None: p = L.seat(G, p, sink=.4)
        else: p['o'][2] = base['o'][2] + dz
        add.append(dict(p, solid=sol, why=why, vg='tw_gen')); return p
    for q in MIDDLE: try_(q[0], q[1], q[2], q[3], q[4], q[5], q[6], 0)
    for gb, de, x, y, yaw, f, sol, reach, why in P_:
        for s in (1, -1):
            n = gb if s > 0 else de; q = try_(n, s * x, y, turn(yaw, f, s), sol, reach, why, s)
            if q is None: continue
            if n.startswith('wd_nest'):
                extra('wd_vickers' if s > 0 else 'wd_mg08', q, 1.0, 0, None, 4 * s, 'abandoned machine gun', '6'); extra('helmet_brodie' if s > 0 else 'helmet_stahl', q, -24, 27 * s, None, 70, 'helmet left in the pit'); extra('tk_bombs_mills' if s > 0 else 'tk_grenades_de', q, -30, -29 * s, None, 30, 'bombs left in the pit')
            if 'telephone post' in why and 'crate' in n: hi = L.BOUNDS[MDL(n)][1][2]; extra('tk_phone_gb' if s > 0 else 'tk_phone_de', q, 3, 0, hi - .2, 20, 'field telephone on the crate'); extra('helmet_brodie' if s > 0 else 'helmet_stahl', q, 4, 27, None, 200, 'helmet at the telephone')
            if n == 'wd_grave_de' : extra('helmet_stahl', q, -14, 5, 5.4, 200, 'helmet on the grave')
    # ---- the field telephone line: outside the wire of the outer side, stake to stake, its last piece comes in to the post
    for s in (1, -1):
        l = LineString([(x, y) for x, y in OUTER]).parallel_offset(SCREEN + 14, 'right'); l = l if Point(l.coords[0]).distance(Point(1771, 996)) < 400 else LineString(list(l.coords)[::-1]); k = 0
        while (k + 1) * 192 + 120 < 1450:
            a, b = (np.array(l.interpolate(120 + v * 192).coords[0]) * (s, 1) for v in (k, k + 1)); d = b - a; m = (a + b) / 2; za, zb = z(*a), z(*b)
            add.append(dict(model=MDL('wd_cable'), o=[float(m[0]), float(m[1]), min((za + zb) / 2, z(*m) + 1)], a=[-math.degrees(math.atan2(zb - za, np.linalg.norm(d))), math.degrees(math.atan2(d[1], d[0])), 0.0], s=[float(np.linalg.norm(d)) / 192, 1, 1], solid='0', why='field telephone line', vg='tw_gen')); k += 1
    # bushes that would grow through a new piece
    for p in keep:
        if 'small_beech' in short(p) and not users(p) and any(math.hypot(abs(p['o'][0]) - h[0], p['o'][1] - h[1]) < h[2] * .8 for h in HOLES + MID): gone.append((p, 'young tree in a shell hole'))
        elif is_tree(short(p)) and not users(p) and any(room.gap(room.box(p), room.box(q)) < 4 for q in new): gone.append((p, 'tree in a new piece'))
        if soft(p) and not users(p):
            b = p['o']; h = [q for q in new if math.dist(q['o'][:2], b[:2]) < (140 if short(q).startswith('wd_nest') else 46 + max(L.Room.box(q)['h']) * .6)]
            if h: gone.append((p, 'bush in a new piece'))
    for q in add:
        n = short(q); t = next((v for k, v in TINTAS.items() if n.startswith(k)), None); q['tint'] = L.tint(MDL(t) if t else q['model'], q['o']); q['fade'] = FADE.get(n)
    return dict(gone=gone, add=add, user=moved, left=left, keep=keep, room=room)
