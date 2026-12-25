"""mg_trenchwarfare layout: one source of truth for the map generator, the radar/targeting renders and the script.

World: x runs between the lines (T / German side west, x < 0; CT / British side east, x > 0), y along the front.
Everything is generated for the CT side and mirrored (x -> -x) for T.
"""
import contextlib
import numpy as np
from scipy import ndimage
from noise import fbm, perlin, hash01

SIDES = {'ct': 1, 't': -1}
MAP_X, MAP_Y = 7168, 6144          # terrain half extents
SKY_Z0, SKY_Z1 = -700, 6400

# ---------------------------------------------------------------- trench plan (CT side, x > 0)
XF, XB = 1641.0, 1791.0            # fire-trench bay / traverse-passage centre lines
XS = 2150.0                        # support trench
HW = 36.0                          # half width (72 wide floor)
STEP_D = 30.0                      # fire-step depth (in front of the bay floor)
# 17 Nov 2026 short front (docs/SHORT_FRONT_DESIGN.md): 5 bays (was 15), the centre third. The forest skirmish and the mine galleries
# keep their size and move in with the trench ends: FRONT_DY (-1920) is how far each end moved toward the centre; fy() moves a literal
# y that belongs to a trench end (or the woods / galleries beyond it) by that much, keeping its sign.
P = 384.0; NBAY = 5; Y0 = -NBAY * P / 2.0
FRONT_Y = NBAY * P / 2.0           # 960: the fire trench runs y -FRONT_Y..FRONT_Y
FRONT_DY = FRONT_Y - 2880.0        # -1920 (2880 = the 15-bay front's end)
WOOD_DY = FRONT_DY                 # the woods (north) move south by 1920
TUN_DY = -FRONT_DY                 # the galleries (south) move north by 1920


def fy(v):
    """a y literal of the 15-bay map that sits at or beyond a trench end, moved with that end"""
    return v + (FRONT_DY if v > 0 else -FRONT_DY)

DEPTH = 72.0                       # floor below local ground
# communication trenches: (y where it leaves the traverse passage, y where it runs into the support trench), one zig-zag each at |x| COMM_X.
# 24 Dec 2026 (skink52: "one corridor either end of the trench to go from front to back"): one near each end instead of the one in the middle.
COMM_X = 1930.0
COMMS = [(832.0, 640.0), (-704.0, -800.0)]
COMMS_MIDDLE = [(64.0, 160.0)]     # the one before that; plan('middle') below is only for make_map.py
SHELTER_Y = [-576.0, 288.0]        # heal shelters off the support trench (15 bays: -1056, 576, 2304); niche at station_x(y)
MORTAR_X = 3200.0
MORTAR_Y = [-560.0, 560.0]         # 2 pits a side (15 bays: 5, -1600..1600 step 800); the user: "too many mortar stations"
HANGAR_X = 6150.0
RES = 16.0                         # trench raster cell
RX0, RX1 = 1300.0, 2600.0          # raster extent (x), CT side
RY0, RY1 = -FRONT_Y - 640.0, FRONT_Y + 640.0   # 15 bays: -3200, 3200


def station_x(y):
    """the support trench's centre x at y (CT side): it dog-legs XS / XS + 48 every 768 (segments()); the dressing-station niches
    and shelters stand off it there (short front 18 Nov 2026: with 5 bays a station can sit on an XS + 48 run)"""
    yA = Y0 + 96; k = int(max(0.0, (y - yA)) // 768.0)
    return XS + (48.0 if k % 2 else 0.0)


def fire_centreline():
    pts = []
    for i in range(NBAY):
        ya = Y0 + i * P
        pts += [(XF, ya), (XF, ya + 256), (XB, ya + 256), (XB, ya + P)]
    pts.append((XF, Y0 + NBAY * P))
    # collapse: consecutive (XB, ya+P) -> (XF, ya+P) jog handled as a segment
    return pts


_PLAN = 'ends'


@contextlib.contextmanager
def plan(name):
    """'ends' = the trench as it is; 'middle' = with the one communication trench of before 24 Dec 2026. make_map.py draws its scatter on the
    old plan, so everything away from the changed trench keeps its place (skink52's edits and later stages name objects by their place)"""
    global _PLAN
    old, _PLAN = _PLAN, name
    try: yield
    finally: _PLAN = old


def comms():
    return COMMS if _PLAN == 'ends' else COMMS_MIDDLE


def segments():
    """axis-aligned centre-line segments with a kind tag"""
    segs = []
    pts = fire_centreline()
    for a, b in zip(pts[:-1], pts[1:]):
        segs.append((a, b, 'fire'))
    yA, yB = Y0 + 96, Y0 + NBAY * P - 96
    # support trench with a small dog-leg every 768
    ys = np.arange(yA, yB + 1, 768.0)
    sp = []
    for k, y in enumerate(ys):
        x = XS + (48 if k % 2 else 0)
        sp.append((x, y))
        if k + 1 < len(ys):
            sp.append((x, y + 640)); sp.append((XS + (0 if k % 2 else 48), y + 640))
    for a, b in zip(sp[:-1], sp[1:]):
        if a != b: segs.append((a, b, 'support'))
    # communication trenches from the traverse passage back to the support trench, one zig-zag each
    for (yf, yr) in comms():
        xs = [XB, COMM_X, COMM_X, XS]
        yy = [yf, yf, yr, yr]
        for k in range(3):
            segs.append(((xs[k], yy[k]), (xs[k + 1], yy[k + 1]), 'comm'))
    # shelter niches
    for y in SHELTER_Y:
        segs.append(((station_x(y), y), (station_x(y) + 150, y), "niche"))
    return segs


def support_x_at(y):
    """support trench centre x at y"""
    best = None
    for (a, b, kind) in segments():
        if kind != 'support': continue
        if a[0] == b[0] and min(a[1], b[1]) - HW <= y <= max(a[1], b[1]) + HW:
            best = a[0]
    return best if best is not None else XS


def rects():
    """union of rectangles (x0, y0, x1, y1, kind) that make up the dug trench (CT side)"""
    out = []
    for (a, b, kind) in segments():
        w = HW if kind != 'niche' else 56
        x0, x1 = min(a[0], b[0]) - (HW if kind == 'niche' else w), max(a[0], b[0]) + w
        y0, y1 = min(a[1], b[1]) - w, max(a[1], b[1]) + w
        if kind == 'niche': x0 = min(a[0], b[0]); x1 = max(a[0], b[0]) + 8
        out.append((x0, y0, x1, y1, kind))
    # fire-steps: in front of every bay
    for i in range(NBAY):
        ya = Y0 + i * P
        out.append((XF - HW - STEP_D, ya - HW + 4, XF - HW, ya + 256 + HW - 4, 'step'))
    return out


def firesteps():
    """(x_wall, y0, y1) front-wall runs where fire-step props go"""
    return [(XF - HW - STEP_D, Y0 + i * P - HW + 4, Y0 + i * P + 256 + HW - 4) for i in range(NBAY)]


class Raster:
    def __init__(self):
        self.nx = int((RX1 - RX0) / RES); self.ny = int((RY1 - RY0) / RES)
        m = np.zeros((self.nx, self.ny), bool)
        for (x0, y0, x1, y1, kind) in rects():
            i0 = int(round((x0 - RX0) / RES)); i1 = int(round((x1 - RX0) / RES))
            j0 = int(round((y0 - RY0) / RES)); j1 = int(round((y1 - RY0) / RES))
            m[max(i0, 0):i1, max(j0, 0):j1] = True
        self.mask = m
        dout, ind = ndimage.distance_transform_edt(~m, return_indices=True)
        din = ndimage.distance_transform_edt(m)
        self.sd = (dout - din) * RES            # signed distance (units) at cell centres, <0 inside
        self.near_x = RX0 + (ind[0] + 0.5) * RES  # nearest trench cell centre x
        self.near_y = RY0 + (ind[1] + 0.5) * RES

    def sample(self, x, y):
        """signed distance and nearest trench x for CT-side coordinates (bilinear on the cell grid)"""
        fx = (np.asarray(x) - RX0) / RES - 0.5; fy = (np.asarray(y) - RY0) / RES - 0.5
        inside = (fx > -1) & (fx < self.nx) & (fy > -1) & (fy < self.ny)
        c = np.stack([np.clip(fx, 0, self.nx - 1), np.clip(fy, 0, self.ny - 1)])
        d = ndimage.map_coordinates(self.sd, c, order=1, mode='nearest')
        nx = ndimage.map_coordinates(self.near_x, c, order=0, mode='nearest')
        return np.where(inside, d, 4000.0), nx

    def front_weight(self, x, y):
        """0..1 low parapet (toward the enemy) against high parados, smooth round the corners (a 14-u step in one cell cracked there)"""
        if not hasattr(self, '_fw'):
            X, Y = np.meshgrid(RX0 + (np.arange(self.nx) + 0.5) * RES, RY0 + (np.arange(self.ny) + 0.5) * RES, indexing='ij')
            ex = np.maximum(self.near_x - X - 8.0, 0.0); ey = np.maximum(np.abs(self.near_y - Y) - 8.0, 0.0)
            c = np.where(ex > 0, ex / np.sqrt(ex ** 2 + ey ** 2 + 1e-9), 0.0)
            t = np.clip((c - 0.45) / 0.4, 0, 1); w = t * t * (3 - 2 * t)
            out = (~self.mask).astype(float)
            self._fw = ndimage.gaussian_filter(w * out, 0.9) / np.maximum(ndimage.gaussian_filter(out, 0.9), 1e-6)
        fx = (np.asarray(x, float) - RX0) / RES - 0.5; fy = (np.asarray(y, float) - RY0) / RES - 0.5
        return ndimage.map_coordinates(self._fw, np.stack([np.clip(fx, 0, self.nx - 1), np.clip(fy, 0, self.ny - 1)]), order=1, mode='nearest')

    def walls(self):
        """boundary runs between trench and earth: list of (p0, p1, inward_normal) in CT coordinates"""
        m = self.mask
        out = []
        # vertical boundaries (walls running along y): between cell (i-1, j) and (i, j)
        for i in range(1, self.nx):
            diff = m[i - 1] != m[i]
            j = 0
            while j < self.ny:
                if diff[j]:
                    k = j
                    while k < self.ny and diff[k] and m[i - 1, k] == m[i - 1, j]: k += 1
                    x = RX0 + i * RES
                    n = (1, 0) if m[i, j] else (-1, 0)
                    out.append(((x, RY0 + j * RES), (x, RY0 + k * RES), n))
                    j = k
                else:
                    j += 1
        for j in range(1, self.ny):
            diff = m[:, j - 1] != m[:, j]
            i = 0
            while i < self.nx:
                if diff[i]:
                    k = i
                    while k < self.nx and diff[k] and m[k, j - 1] == m[i, j - 1]: k += 1
                    y = RY0 + j * RES
                    n = (0, 1) if m[i, j] else (0, -1)
                    out.append(((RX0 + i * RES, y), (RX0 + k * RES, y), n))
                    i = k
                else:
                    i += 1
        return out


# ---------------------------------------------------------------- craters
def craters(seed=7):
    rng = np.random.RandomState(seed)
    out = []
    def add(n, xr, yr, rr, dep):
        for _ in range(n):
            out.append((rng.uniform(*xr), rng.uniform(*yr), rng.uniform(*rr), rng.uniform(*dep)))
    add(170, (-1480, 1480), (fy(-3600), fy(3600)), (70, 190), (0.35, 0.55))     # big, overlapping: no man's land
    add(420, (-1500, 1500), (fy(-3700), fy(3700)), (36, 78), (0.26, 0.42))   # 1 Dec 2026: was 24..70 (a 24-u hole is 3 grid cells: it read as squares)
    for s in (-1, 1):
        add(40, sorted((s * 2350, s * 3900)), (fy(-3300), fy(3300)), (40, 150), (0.25, 0.45))   # behind the lines
        add(30, sorted((s * 3900, s * 5200)), (fy(-4200), fy(4200)), (40, 120), (0.2, 0.35))
    add(60, (-1500, 1500), (-5800, 5800), (40, 140), (0.25, 0.4))       # flanks of no man's land
    return np.array(out)


CRATERS = craters()
_R = {}
def raster():
    if _PLAN not in _R: _R[_PLAN] = Raster()
    return _R[_PLAN]


def ground_low(x, y):
    return 22 * fbm(x / 2600.0, y / 2600.0, 0.5, 3, seed=11) + 6 * fbm(x / 900.0, y / 900.0, 1.5, 2, seed=12)


def trench_dist(x, y):
    """signed distance to the nearest trench (either side) and whether that point is on the front side"""
    R = raster()
    x = np.asarray(x, float); y = np.asarray(y, float)
    side = np.sign(x); side[side == 0] = 1
    d, _ = R.sample(np.abs(x), y)
    # 0..1: earth between the wall and no man's land (the low parapet) or the rest (the high parados). 1 Dec 2026: from the direction to the
    # nearest trench cell, not from which side of its middle the point is: along the cross walls of the traverses that flipped every 16 u,
    # so half the bags there stood 14 u over the earth
    return d, R.front_weight(np.abs(x), y)


def bank(d, front):
    """parapet (front) / parados (rear) height above local ground at distance d (>0) from the wall"""
    # 1 Dec 2026: flat for the first 26 u, so the sandbags (22 u deep) lie on the earth; before, it fell away under them (they hung 3 u off it
    # at the back and stood 3 u in it at the front). Tops = the bag courses' own bedding (make_map BAG_Z), the rifle line is where it was
    top = 19.2 + (5.6 - 19.2) * np.asarray(front, float)
    t = np.clip((d - 26.0) / 88.0, 0, 1)
    return top * (1 - t) ** 1.6 - 2.5 * t


def crater_field(x, y, near_trench):
    h = np.zeros_like(x)
    if not x.size: return h
    x0, x1, y0, y1 = x.min(), x.max(), y.min(), y.max()
    E = CRATERS[:, 2] * 1.9
    near_ = (CRATERS[:, 0] + E > x0) & (CRATERS[:, 0] - E < x1) & (CRATERS[:, 1] + E > y0) & (CRATERS[:, 1] - E < y1)
    for (cx, cy, r, dep) in CRATERS[near_]:
        ext = r * 1.9
        sel = (np.abs(x - cx) < ext) & (np.abs(y - cy) < ext)
        if not sel.any(): continue
        rho = np.sqrt((x[sel] - cx) ** 2 + (y[sel] - cy) ** 2) / r
        dd = dep * r
        inner = -dd * np.clip(1 - rho ** 2, 0, None) ** 1.3 + 0.12 * dd * rho ** 3
        outer = 0.12 * dd * np.exp(-(rho - 1) * 3.0)
        v = np.where(rho < 1, inner, outer)
        pr = max(r * 0.9, 64.0)                                   # 1 Dec 2026: was r * 0.6 (down to 14 u, under the grid)
        v *= 1 + 0.25 * perlin(x[sel] / pr, y[sel] / pr, cx * 0.01)
        h[sel] += v
    return h * (1 - near_trench)


# ---------------------------------------------------------------- mortar dugouts (1 Dec 2026, the user: "raise the ground around the pit to
# make it more of a dugout"; before, the crew stood in a shallow dish behind a knee-high bag ring). A flat floor PIT_DEPTH under the
# ground, a lined wall at PIT_R, an earth bank thrown up all round it: low toward the enemy (a standing man sees over the bags), over
# head height on the flanks and behind. The bank's surface is its own round sheet (make_map.py) with the terrain tiles just under it.
PIT_R = 192.0              # inner edge of the bank (the lining stands just inside it)
PIT_DEPTH = 22.0           # floor below the ground at the pit's centre
PIT_FRONT, PIT_REAR = 20.0, 66.0     # bank crest above that ground: toward the enemy / flanks and rear
PIT_OUT = 470.0            # the bank has run out into the ground here


def pit_crest(c):
    """bank crest above ground; c = cosine of the angle from the enemy's direction (1 = straight ahead)"""
    t = np.clip((0.78 - c) / 0.5, 0, 1); t = t * t * (3 - 2 * t)
    return PIT_FRONT + (PIT_REAR - PIT_FRONT) * t


def pit_near(x, y):
    """1 in a mortar dugout and its bank, fading to 0 outside"""
    out = np.zeros(np.shape(x))
    for s in (-1, 1):
        for my in MORTAR_Y:
            r = np.hypot(np.asarray(x) - s * MORTAR_X, np.asarray(y) - my)
            t = np.clip((PIT_OUT + 110.0 - r) / 150.0, 0, 1)
            out = np.maximum(out, t * t * (3 - 2 * t))
    return out


def pit_shape(x, y, g, under=False):
    """the ground with the dugouts in it: floor, bank. under: the terrain tiles' version (floor carried to the wall, 2 u under the sheet)"""
    x = np.asarray(x, float); y = np.asarray(y, float); g = np.array(g, float)
    for s in (-1, 1):
        for my in MORTAR_Y:
            cx = s * MORTAR_X
            r = np.hypot(x - cx, y - my)
            sel = r < PIT_OUT
            if not sel.any(): continue
            rs = np.maximum(r[sel], 1e-6)
            c = -s * (x[sel] - cx) / rs                                  # cosine from the enemy's direction (-s x)
            base = float(ground_low(np.array([cx]), np.array([my]))[0])
            crest = pit_crest(c)
            # the outer face: the crest is ~30 u wide, then a smooth run-out, rumpled
            t = np.clip((rs - 232.0) / (PIT_OUT - 232.0), 0, 1)
            fall = 1 - t * t * (3 - 2 * t)
            lump = 5.0 * fbm(x[sel] / 110.0, y[sel] / 110.0, 6.5, 2, seed=17) * np.clip((rs - 215.0) / 60.0, 0, 1) * np.clip((PIT_OUT - rs) / 80.0, 0, 1)
            heap = 8.0 * np.clip((rs - 208.0) / 12.0, 0, 1) * fall                # the earth stands up behind the bags (no daylight under them)
            bank = base * fall + g[sel] * (1 - fall) + (crest + heap) * fall + lump
            if under: v = np.where(rs < PIT_R + 20.0, base - PIT_DEPTH, bank - 2.0 * np.clip((PIT_OUT - 20.0 - rs) / 40.0, 0, 1))
            else: v = bank
            g[sel] = v
    return g


def pit_floor(s, k):
    return float(ground_low(np.array([s * MORTAR_X]), np.array([MORTAR_Y[k]]))[0]) - PIT_DEPTH


def pit_bank(x, y):
    """surface of a dugout's bank sheet (valid for PIT_R <= r <= PIT_OUT)"""
    x = np.asarray(x, float); y = np.asarray(y, float)
    g0 = ground_low(x, y)
    churn = 2.2 * fbm(x / 90.0, y / 90.0, 3.5, 1, seed=14)
    return pit_shape(x, y, g0 + churn * (1 - pit_near(x, y)))


def height(x, y):
    """main terrain height (the trench pit floor where carved; under the parapet layer next to trenches)"""
    x = np.asarray(x, float); y = np.asarray(y, float)
    g0 = ground_low(x, y)
    d, front = trench_dist(x, y)
    near = np.clip(1 - (np.minimum(np.abs(d), 4000) - 120) / 260.0, 0, 1)
    nml = np.clip(1 - (np.abs(x) - 1350) / 250.0, 0, 1)
    # 1 Dec 2026 (the user: rough squares, soften it): two octaves instead of four (the last two were shorter than the 16-u grid can carry)
    # and one soft short swell instead of two
    churn = 7 * fbm(x / 170.0, y / 170.0, 2.5, 2, seed=13) * nml + 2.2 * fbm(x / 90.0, y / 90.0, 3.5, 1, seed=14)
    quiet = np.maximum(near, pit_near(x, y))                  # no churn or craters through the trenches or the mortar dugouts' banks
    g = g0 + churn * (1 - quiet) + crater_field(x, y, quiet)
    g = pit_shape(x, y, g, under=True)
    carved = d < 48
    under = (d >= 48) & (d < 116)
    z = np.where(carved, g0 - DEPTH, np.where(under, g0 + bank(np.maximum(d, 0), front) - 4, g))
    return z


def parapet(x, y):
    """parapet/parados layer height (valid where 2 <= d <= 116)"""
    g0 = ground_low(x, y)
    d, front = trench_dist(x, y)
    rumple = 1.5 * fbm(x / 60.0, y / 60.0, 4.5, 1, seed=15) * np.clip((d - 24.0) / 24.0, 0, 1)      # none under the bags
    return g0 + bank(np.maximum(d, 0), front) + rumple, d


# ---------------------------------------------------------------- points of interest
def floor_z(x, y):
    return float(ground_low(np.array([x]), np.array([y]))[0] - DEPTH)


def ground_at(x, y):
    return float(height(np.array([float(x)]), np.array([float(y)]))[0])


def infantry_spawns(s):
    """one in each bay (on the floor, facing the enemy) + 3 in the support trench (15 bays: 15 + 5)"""
    out = []
    for i in range(NBAY):
        y = Y0 + i * P + 128
        out.append((s * (XF + 8), y))
    for y in (-704.0, 448.0, 144.0):                     # clear of the communication trenches' mouths (y -836..-764 and 604..676)
        out.append((s * support_x_at(y), y))
    return out


def heal_points(s):
    return [(s * (station_x(y) + 64), y) for y in SHELTER_Y]


def mortar_pits(s):
    return [(s * MORTAR_X, y) for y in MORTAR_Y]


def mortar_stations(s, k):
    """mortar tube (centre), plotting table, ammo box for pit k (0-based); rear = away from the enemy"""
    cx, cy = s * MORTAR_X, MORTAR_Y[k]
    rear = s
    return dict(mortar=(cx, cy), table=(cx + rear * 85, cy + 55), ammo=(cx + rear * 60, cy - 75))


def plane_spawns(s):
    return [(s * (HANGAR_X - 640 + (60 if k % 2 else 0)), y) for k, y in enumerate((-720, -360, 0, 360, 720))]


def mines():
    """(x0, y0, x1, y1, kind) of the mines as they are since 24 Dec 2026 (tools/mine_plan.py), with the open cuts; for the radar and the checks. tunnels() below is the old plan: make_map.py and patch_terrain.py still shape the
    ground by it (moving it would move craters and what stands on them), and stage 9w_mine takes the old galleries out again"""
    import mine_plan as P
    k = {'E1': 'sap', 'E2': 'sap', 'H': 'chamber', 'D': 'chamber', 'S': 'chamber', 'C': 'chamber', 'K': 'chamber', 'Z': 'chamber', 'LP': 'post'}
    out = [(float(r[0]), float(r[1]), float(r[2]), float(r[3]), k.get(n.rstrip("'"), 'gallery')) for n, r in P.rooms().items()]
    for x0, x1, yt, yp, _, _ in P.HEADS.values(): out += [(float(x0), float(yp), float(x1), float(yt), 'cut'), (float(-x1), float(yp), float(-x0), float(yt), 'cut')]
    return out


# ---------------------------------------------------------------- mine tunnels at the south end (both sides meet under no man's land)
TUN_CELL = 16.0
TUN_FLOOR = -260.0
TUN_PORTAL_Y = -2816.0 + TUN_DY; TUN_SAP_Y = -3232.0 + TUN_DY; TUN_SAP_X = (2096.0, 2192.0); TUN_SAP_XC = 2144.0
TUN_LANDING = (2032.0, -3360.0 + TUN_DY, 2208.0, -3232.0 + TUN_DY)


def tunnels():
    """(x0, y0, x1, y1, kind) world rects on a 16-unit grid, both sides; kinds: sap, landing, gallery, cross, post, chamber.
    The sap leaves the south end of the support trench (XS)."""
    ct = [(2096, -3232, 2192, -2816, 'sap'), (2032, -3360, 2208, -3232, 'landing'),
          (176, -3312, 2032, -3232, 'gallery'), (1952, -3488, 2032, -3312, 'cross'), (176, -3488, 1952, -3408, 'gallery'),
          (736, -3408, 816, -3312, 'cross'), (1376, -3408, 1456, -3312, 'cross'), (992, -3232, 1056, -3168, 'post'), (432, -3536, 496, -3488, 'post'),
          (1648, -3232, 1712, -3168, 'post')]
    out = []
    for (x0, y0, x1, y1, k) in ct:                           # the 15-bay coordinates, moved north with the support trench's end
        y0 += TUN_DY; y1 += TUN_DY
        out.append((float(x0), float(y0), float(x1), float(y1), k)); out.append((float(-x1), float(y0), float(-x0), float(y1), k))
    out.append((-176.0, -3536.0 + TUN_DY, 176.0, -3200.0 + TUN_DY, 'chamber'))
    return out
