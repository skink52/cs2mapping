"""Props of the south extension. Every one: probe lit (bakelighting 0), no fade, no LOD pin, so equal models merge and no lightmap charts are made.
Local +y of the revetments, sandbags and fire steps points into the earth (measured on the live end bay; round 1 had them turned round)."""
import math
import numpy as np
from ext2 import *
SOLID, SOFT = '6', '0'

SEAT = (('sandbag_wall_128', 1685., -1520., -2.), ('sandbag_wall_128', 1676., -1695., -2.), ('wire_coil', 1628., -1034., -15.), ('wire_coil', -1628., -1034., -15.), ('tl_bagpile', -1622., -1128., -1.), ('wire_coil', -1234.6, -1240., -1.))
def yaw_wall(nx, ny): return math.degrees(math.atan2(-ny, -nx)) - 90.0        # n = into the trench

def place(RS, STEPS, top, dist_, pools, C, kept):
    R = np.random.RandomState(1922); out = []; g0 = lambda x, y: float(LY.ground_low(np.array([float(x)]), np.array([float(y)]))[0])
    def put(zone, m, x, y, z, yaw=0., pitch=0., s=(1, 1, 1), solid=SOFT, shadow=True): out.append(dict(zone=zone, m=m, o=[x, y, z], a=[pitch, yaw, 0.], s=[float(v) for v in s], solid=solid, bake='0', noshadow='0' if shadow else '1'))
    zone = lambda y: 'A' if y > NEAR else 'B' if y > MID else 'C'
    def slope(x, y, yaw, h): c, s_ = math.cos(math.radians(yaw)) * h, math.sin(math.radians(yaw)) * h; return -math.degrees(math.atan2(g0(x + c, y + s_) - g0(x - c, y - s_), 2 * h))
    for s in (1, -1):
        for p, q in union_edges(RS[s], 0, MID, CUT, split=False):
            dx, dy = q[0] - p[0], q[1] - p[1]; Lw = math.hypot(dx, dy); n = (-dy / Lw, dx / Lw); front = n[0] > .5; my = (p[1] + q[1]) / 2; fire = max(p[0], q[0]) < 1960
            if Lw < 40 or not fire: continue
            c = max(1, int(math.ceil(Lw / 128.0 - .15)))
            for k in range(c):
                f = (k + .5) / c; x, y = s * (p[0] + dx * f), p[1] + dy * f; yw = yaw_wall(n[0] * s, n[1]); g = g0(x, y); ru = float(ruin(np.array([x]), np.array([y]))[0]); t = g + (6 if front else 18); pk = slope(x, y, yw, Lw / c / 2); sx = Lw / c / 128.0
                if y > NEAR: put('A', ['revet_planks_a_128', 'revet_planks_b_128', 'revet_iron_128', 'revet_planks_broken_128'][R.randint(4)], x, y, t - 96 - 10 * ru, yw, pk, (sx, 1, 1), shadow=False)
                if ru < .55 and (y > NEAR or (front and R.rand() < .75)): put(zone(y), 'sandbag_low_128' if front else 'sandbag_wall_128', x - n[0] * s, y - n[1], t - (1.0 if front else -.5) - 8 * ru, yw + R.uniform(-2, 2), pk, (sx, 1, 1))
        for y in (-1056, -1120, -1184, -1380, -1444, -1508, -1572): put('A', 'firestep', s * 1575.0, y, g0(s * 1575, y) - LY.DEPTH, yaw_wall(s, 0))
        for y in (-1100, -1210): put('A', 'duckboard_128', s * 1641.0, y, g0(s * 1641, y) - LY.DEPTH - .5, 90 + R.uniform(-8, 8))
        # the block: three courses of sandbags across the trench, a knife rest and wire behind them, all south of the clip slab (y -996)
        fz = g0(s * 1628, -1004) - LY.DEPTH
        for k in range(3):
            for j, bx in enumerate((1599 + 3 * (k % 2), 1655 + 3 * (k % 2))): put('block', 'sandbag_wall_a', s * bx, -1003.5 - 1.5 * k, fz + 16.0 * k - .5, 180.0 + R.uniform(-1.5, 1.5), 0, (.86, 1, 1), SOLID)
        put('block', 'cheval', s * 1628, -1064, fz + 2, 6 * s, 0, (1, 1, 1), SOLID); put('block', 'wire_coil', s * 1628, -1034, fz + 24, 0, 0, (.82, 1, 1)); put('block', 'tl_planks', s * 1664, -1096, fz + 1, 70); put('block', 'tl_bagpile', s * 1622, -1128, fz + 2, 30)
        for xw, coil, gap, yend in ((1390, 0, .22, EDGE + 60), (1235, 1, .3, MID)):      # wire belts: rows of the live map carried on
            y = -1240.0
            while y > yend:
                if R.rand() > gap:
                    x = s * (xw + drift(y, s) + R.uniform(-18, 18))
                    if not any(math.hypot(x - p['c'][0], y - p['c'][1]) < p['r'] + 40 for p in pools): put(zone(y), 'wire_coil' if coil else ('wire_fence_a', 'wire_fence_b')[R.randint(2)], x, y, top(x, y) - 2, yaw_wall(s, 0) + R.uniform(-8, 8), shadow=False)
                y -= 128 if y > MID else 160
        y = -1280.0
        while y > EDGE + 40: x = s * (LY.XS + 234 + drift(y, s)); put(zone(y), 'tl_telepole', x, y, top(x, y) - 2, -90.0, solid=SOLID); y -= 256
    pts = [(p['o'][0], p['o'][1], 60) for p in kept] + [(p['c'][0], p['c'][1], p['r'] + 30) for p in pools]
    for nm, n, xr, gap in (('tree_shattered_a', 8, 2600, 300), ('tree_shattered_b', 9, 2600, 300), ('tree_shattered_c', 14, 2600, 240), ('tree_shattered_d', 7, 2600, 300), ('stump_a', 22, 2600, 160), ('stump_b', 22, 2600, 160), ('log_fallen', 6, 2600, 300), ('cheval', 8, 1300, 200)):
        k = t = 0
        while k < n and t < 4000:
            t += 1; x, y = R.uniform(-xr, xr), R.uniform(EDGE + 80, -1650)
            if dist_(x, y) < 130 or any((x - a) ** 2 + (y - b) ** 2 < max(r, 0) ** 2 for a, b, r in pts): continue
            q = R.uniform(.85, 1.2); put(zone(y), nm, x, y, top(x, y) - 7, R.uniform(0, 360), R.uniform(-5, 5), (q, q, q), SOLID if 'tree' in nm else SOFT); pts.append((x, y, gap)); k += 1
    for m, x, y, dz in SEAT:                                 # r3: tools/check_float.py (a deploy gate) called these floating; heights from tools/patch_float.py
        k = [p for p in out if p['m'] == m and abs(p['o'][0] - x) < 3 and abs(p['o'][1] - y) < 3]
        if len(k) != 1: raise SystemExit('ext_props: SEAT %s %s %s found %d times' % (m, x, y, len(k)))
        k[0]['o'][2] += dz
    return out
