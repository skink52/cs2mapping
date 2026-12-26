"""What stands in the new mines, computed from mine_plan.py: timber sets, wall lining, rails, lamps, cover, the furniture of every room, signs. Both halves; the German one gets its own kit.
props(zt) -> [dict(m model file, o, a, s, solid, why, tint, skin)]; lights(zt) -> [dict(o, color, lumens, range, shadow)]; clips() -> boxes for players. AI-generated (Claude) for skink52."""
import json, math, os
import numpy as np
import mine_paths as MP
import mine_plan as P
TW = lambda n: 'models/tw/%s/%s.vmdl' % (n, n)
PASS = {'E1': ('y', 112, 104), 'E2': ('y', 112, 104), 'R2': ('x', 112, 104), 'F': ('y', 128, 112), 'W': ('x', 96, 104), 'L1b': ('x', 160, 120), 'Cs': ('y', 96, 104), 'Cn': ('y', 96, 104), 'L1a': ('x', 160, 120), 'L3': ('x', 112, 104), 'J': ('y', 112, 104), 'LP': ('x', 112, 104),
        'U2a': ('x', 128, 112), 'U2b': ('x', 128, 112), 'Q': ('x', 96, 104), 'V': ('y', 112, 104), 'Hn': ('y', 96, 104), 'B0': ('x', 112, 104), 'T2': ('x', 112, 112)}
LINED = {'D': .97, 'S': .97, 'C': .92, 'K': .85, 'H': .85, 'U2a': .72, 'U2b': .72, 'L1a': .62, 'L1b': .62, 'E1': .7, 'E2': .7, 'T2': .8, 'R2': .5, 'F': .5, 'W': .55, 'Q': .5, 'V': .45, 'Cs': .8, 'Cn': .7, 'Hn': .7, 'L3': .13, 'J': .12, 'LP': .4, 'B0': .13, 'Z': .15, 'Hs': 0}
DE = {'rk_bunk_gb': 'rk_bunk_de', 'rk_bed_gb': 'rk_bed_de', 'rk_case_gb': 'rk_case_de', 'rk_case_gb_b': 'rk_case_de_b', 'rk_case_gb_s': 'rk_case_de_s', 'rk_pack_gb': 'rk_pack_de', 'rk_pack_gb_lie': 'rk_pack_de_lie', 'rk_oilkit_gb': 'rk_oilkit_de', 'rk_shelf_gb': 'rk_shelf_de', 'rk_rifle_gb_stand': 'rk_rifle_de_stand', 'rk_rifle_gb_lie': 'rk_rifle_de_lie',
      'crate_long': 'crate_german', 'tk_phone_gb': 'tk_phone_de', 'tk_mess_gb': 'tk_mess_de', 'tk_bottle_gb': 'tk_bottle_de', 'tk_respirator_gb': 'tk_gasmask_de', 'tk_bombs_mills': 'tk_grenades_de', 'tk_flare_gb': 'tk_flare_de', 'helmet_brodie': 'helmet_stahl', 'tk_rumjar': 'tk_bottle_de', 'tk_mine_gb_': 'tk_mine_de_'}
_B = None


def bounds(n):
    global _B
    if _B is None:
        j = json.load(open(os.path.join(os.path.dirname(MP.NEW), 'models.json'))); _B = {k: (v['lo'], v['hi']) for k, v in j.items()}
        for k, v in json.load(open(os.path.join(MP.TOOLS, 'prop_bounds.json'))).items(): _B.setdefault(k.split('/')[-1][:-5], v)
    return _B.get(n)


def occupied(x, y, z=None):
    """rooms over a point"""
    return [k for k, r in P.rooms().items() if r[0] < x < r[2] and r[1] < y < r[3]]


def h01(*k):
    import hashlib
    return int(hashlib.md5(repr(k).encode()).hexdigest()[:8], 16) / 0xffffffff


# ---------------------------------------------------------------- timber sets and lining (British half and middle; mirrored below)
def set_places():
    """{room: [(t, x, y)]}: where a set can stand: wall behind both posts, no cover piece in the way"""
    out = {}; cov = [c for c in P.cover() if c[7] >= 0]
    for n, (ax, W, h) in PASS.items():
        r = P.ROOMS.get(n) or P.MID[n]; a0, a1 = (r[0], r[2]) if ax == 'x' else (r[1], r[3]); mid = (r[1] + r[3]) / 2 if ax == 'x' else (r[0] + r[2]) / 2; lo = max(a0, 0) if n in P.MID else a0; got = []; t = a0 + 14
        pt = lambda t, o: (t, mid + o) if ax == 'x' else (mid + o, t)
        def ok(t):
            if n == 'B0' and abs(t) < 128 + 10: return False
            for sg in (-1, 1):
                for d in (-6, 6):
                    p = pt(t + d, sg * (W / 2 + 5))
                    if occupied(*p): return False
                q = pt(t, sg * (W / 2 - 6))
                for c in cov:
                    if c[1] - 7 < q[0] < c[3] + 7 and c[2] - 7 < q[1] < c[4] + 7: return False
            return True
        while t <= a1 - 12:
            c = next((v for d in (0, 6, -6, 12, -12, 18, -18, 24, -24) for v in (t + d,) if a0 + 9 <= v <= a1 - 9 and ok(v) and (not got or v - got[-1] > 34)), None)
            if c is None: t += 24; continue
            got.append(c); t = c + 64
        out[n] = [(t, *pt(t, 0)) for t in got if n not in P.MID or t >= 0]
    return out


def walls():
    """[(room, side, a0, a1)] stretches of closed wall of every room of the British half and the middle"""
    out = []; R = P.rooms()
    for n in list(P.ROOMS) + list(P.MID):
        r = R[n]
        for side in ('x-', 'x+', 'y-', 'y+'):
            lo, hi = (r[1], r[3]) if side[0] == 'x' else (r[0], r[2]); w = {'x-': r[0], 'x+': r[2], 'y-': r[1], 'y+': r[3]}[side]; op = []
            for k, q in R.items():
                if k == n: continue
                a, b = (max(q[1], lo), min(q[3], hi)) if side[0] == 'x' else (max(q[0], lo), min(q[2], hi)); e = 2.0; pr = w + (e if side[1] == '+' else -e)
                if b > a and (q[0] < pr < q[2] if side[0] == 'x' else q[1] < pr < q[3]): op.append((a, b))
            if n in P.HEADS and side == 'y+': continue
            if n == 'H': op += [(-1808, -1520)] if side[0] == 'x' else []
            t = lo
            for a, b in sorted(op) + [(hi, hi)]:
                if a - t > 20: out.append((n, side, w, t, a))
                t = max(t, b)
    return out


def lining(zt):
    o = []; crumbs = []
    for n, side, w, a, b in walls():
        r = P.ROOMS.get(n) or P.MID[n]; h = r[5] or 240; H = 104 if h <= 113 else 120; q = LINED.get(n, .5); rm = isinstance(r[4], tuple); ramp = 0.0; yaw = {'x-': -90, 'x+': 90, 'y-': 0, 'y+': 180}[side]; t = a
        if n in P.MID and b <= 0: continue
        if rm and (r[4][0] == 'x') == (side[0] == 'y'): f = r[4]; z0 = zt[1][n] if f[2] is None else f[2]; ramp = math.degrees(math.atan((f[4] - z0) / (f[3] - f[1])))      # rise along + axis
        while b - t > 22:
            L = 128 if b - t >= 124 and h01('L', n, side, round(t)) < .55 else 64; k = min(1.0, (b - t) / L)
            if b - t - L * k < 22: k = (b - t) / L
            if k > 1.35 and L == 64: L, k = 128, (b - t) / 128
            c = t + L * k / 2; x, y = (w, c) if side[0] == 'x' else (c, w)
            if n in P.MID and x < -1 and side[0] == 'y' and c + L * k / 2 <= 1: t += L * k; continue
            on = h01('on', n, side, round(c)) < q; v = h01('v', n, side, round(c)); var = 'a' if v < .42 else 'b' if v < .72 else 'c'; z = P.floor_at(r, x, y, zt[1].get(n, -80)); loc = yaw % 360; along = {0: 1, 180: -1, 90: 1, 270: -1}[loc]          # model +x runs along + or - axis
            if on:
                for lev in ((0, 1) if h > 200 else (0,)):
                    if lev and h01('up', n, side, round(c)) < .3: continue
                    o.append(dict(m='mine_lag_%d_%d_%s' % (L, H, var), o=(x, y, z + lev * 120.0), a=(-ramp * along, yaw, 0), s=(k, 1, 1), solid='0', why='wall lining', pair=n not in P.MID or abs(x) > 1, tint=1))
            elif L * k > 60 and not rm and h01('cr', n, side, round(c)) < .8: crumbs.append((x, y, z, yaw, L * k / 124.0 if L == 128 else L * k / 124.0))
            if on and L == 128 and n in ('L1a', 'L1b', 'K', 'F', 'D') and h01('c2', round(x), round(y)) < .22: crumbs.append((x, y, z, yaw, L * k / 124.0))
            t += L * k
    for x, y, z, yaw, k in crumbs: o.append(dict(m='mine_crumbs', o=(x, y, z), a=(0, yaw, 0), s=(k, 1, 1), solid='0', why='clay at the foot of the wall', pair=True))
    return o


# ---------------------------------------------------------------- furniture of the rooms (British half): (model, x, y, height over the floor, yaw, solid, options)
F = []
def put(m, x, y, z=0, yaw=0, solid=0, rm=None, **k): F.append(dict(m=m, x=x, y=y, z=z, yaw=yaw, solid='6' if solid else '0', rm=rm, **k))
WT, BT = 30.1, 18.1      # table and bench tops
# dugout: bunks along the north and south walls, the table under the lamp, stove, aid post in the south east corner
put('rk_bunk_gb', 2034, -1492, 0, 180, 1, 'D'); put('rk_bunk_gb', 1946, -1492, 0, 180, 1, 'D'); put('rk_bunk_gb', 1974, -1821, 0, 0, 1, 'D')
put('rk_table_m', 2072, -1658, 0, 90, 1, 'D'); put('rk_bench_m', 2046, -1662, 0, 91, 1, 'D'); put('rk_bench_m', 2099, -1652, 0, 88, 1, 'D'); put('rk_papers', 2070, -1642, WT, 82, 0, 'D'); put('tk_mess_gb', 2074, -1672, WT, 30, 0, 'D'); put('tk_candle', 2064, -1662, WT, 0, 0, 'D'); put('tk_rumjar', 2079, -1684, WT, 0, 0, 'D'); put('tk_bottle_gb', 2066, -1682, WT, 60, 0, 'D')
put('tl_brazier', 2004, -1650, 0, 40, 1, 'D'); put('rk_sacks', 1880, -1496, 0, 85, 0, 'D'); put('rk_barrel', 1876, -1556, 0, 0, 1, 'D'); put('rk_pack_gb', 2078, -1486, 0, 172, 0, 'D'); put('helmet_brodie', 2034, -1484, 70, 20, 0, 'D', skip=1); put('rk_pack_gb_lie', 1928, -1822, 0, 12, 0, 'D'); put('rk_blanket', 1950, -1818, 0, 0, 0, 'D', skip=1)
put('rk_rifle_gb_stand', 2094, -1480, 0, -86, 0, 'D'); put('rk_rifle_gb_stand', 1898, -1478, 0, -95, 0, 'D'); put('tk_respirator_gb', 1912, -1482, 0, 200, 0, 'D')
put('rk_stretcher', 2184, -1756, 17, 90, 0, 'D'); put('rk_box', 2184, -1722, 0, 8, 1, 'D'); put('rk_box', 2184, -1790, 0, -6, 1, 'D'); put('crate_medical', 2152, -1824, 0, 4, 1, 'D'); put('crate_medical', 2113, -1826, 0, -5, 1, 'D'); put('crate_medical', 2134, -1825, 18.8, 3, 1, 'D'); put('rk_shelf_gb', 2176, -1826, 0, 0, 1, 'D', skip=1); put('tl_bucket', 2160, -1700, 0, 0, 0, 'D'); put('stretcher', 2199, -1548, 14, 90, 0, 'D', a=(0, 90, 74)); put('rk_bunk_gb', 2190, -1640, 0, 90, 1, 'D'); put('rk_bed_gb', 2048, -1818, 0, 2, 0, 'D'); put('rk_oilkit_gb', 2060, -1666, WT, 40, 0, 'D'); put('duckboard_128', 2136, -1546, .4, 86, 0, 'D'); put('duckboard_128', 1978, -1768, .4, -8, 0, 'D'); put('rk_box', 2026, -1624, 0, 30, 1, 'D'); put('rk_rifle_gb_lie', 2020, -1816, 1, 84, 0, 'D', skip=1); put('rk_case_gb', 1884, -1600 + 58, 0, 90, 1, 'D', skip=1); put('rk_case_gb_s', 1888, -1700, 0, 80, 1, 'D', skip=1); put('tl_tins', 1996, -1628, 0, 0, 0, 'D'); put('rk_sacks', 2196, -1692, 0, 88, 0, 'D')
put('tk_mine_gb_aid', 2202.5, -1789, 66, 180, 0, 'D'); put('tk_mine_gb_out', 2092, -1476.5, 74, -90, 0, 'D'); put('tk_mine_gb_high', 1860, -1698, 66, 0, 0, 'D'); put('tk_mine_gb_haul', 1860, -1566, 66, 0, 0, 'D')
# way out signs and the mouths
put('tk_mine_gb_out', 1868.0 + 4, -1290 - 40, 66, 0, 0, 'T2'); put('tk_mine_gb_haul', 1980, -1352, 66, 180, 0, 'T2')
put('tl_tools', 1977, -1398, 0, 200, 0, 'T2'); put('tl_planks', 1926, -1398, 0, 4, 0, 'T2'); put('tl_bucket', 1880, -1398, 0, 30, 0, 'T2')
# foot drive
put('tk_mine_gb_listen', 1412.5, -1140, 66, 0, 0, 'F'); put('mine_spoil', 1512, -1034, 0, 200, 0, 'F'); put('tl_planks', 1524, -1250, 0, 88, 0, 'F'); put('tl_planks', 1522, -1252, 8, 93, 0, 'F'); put('tl_tools', 1529, -1200, 0, 180, 0, 'F'); put('tl_bagpile', 1424, -1500, 0, 90, 0, 'F'); put('tk_mine_gb_out', 1531.5, -1420, 66, 180, 0, 'F'); put('mine_curtain', 1472, -1013, 0, 90, 0, 'F', skip=1)
# haulage way
for x in (1504, 1376, 1248, 1120, 992): put('mine_rail_128', x, -1600, 0, 0, 0, 'L1b')
put('mine_rail_64', 1536 + 0, -1600, 0, 0, 0, 'L1b', skip=1); put('mine_turnplate', 888, -1600, 0, 0, 0, 'K'); put('mine_turnplate', 888, -1408, 0, 0, 0, 'K'); put('mine_rail_128', 888, -1504, 0, 90, 0, 'K')
for x in (790, 662, 534, 406): put('mine_rail_128', x, -1408, 0, 0, 0, 'L1a')
put('mine_rail_64', 310, -1408, 0, 0, 0, 'H')
put('tl_planks', 1180, -1532, 0, 2, 0, 'L1b'); put('tl_planks', 1184, -1534, 8, -3, 0, 'L1b'); put('tl_wirereel', 1292, -1668, 0, 12, 0, 'L1b'); put('rk_barrel', 1090, -1534, 0, 0, 1, 'L1b'); put('mine_spoil', 1064, -1668, 0, 0, 0, 'L1b'); put('tl_tools', 1240, -1530, 0, -92, 0, 'L1b', skip=1); put('rk_case_gb', 1420, -1666, 0, 3, 1, 'L1b'); put('rk_case_gb_b', 1424, -1667, 14.7, -5, 1, 'L1b'); put('tl_bucket', 1388, -1662, 0, 0, 0, 'L1b')
put('mine_spoil', 878, -1670, 0, 0, 0, 'K'); put('rk_barrel', 1008, -1664, 0, 0, 1, 'K'); put('tl_planks', 884, -1338, 0, 1, 0, 'K'); put('tk_mine_gb_charge', 1019.5, -1312 - 116, 70, 180, 0, 'K'); put('tl_wirereel', 992, -1346, 0, 95, 0, 'K')
put('tl_bagpile', 780, -1342, 0, 0, 0, 'L1a'); put('tl_planks', 520, -1476, 0, 1, 0, 'L1a'); put('rk_case_gb', 644, -1474, 0, 0, 1, 'L1a'); put('mine_spoil', 356, -1346, 0, 0, 0, 'L1a'); put('tl_tools', 600, -1481, 0, 90, 0, 'L1a'); put('tl_bucket', 820, -1476, 0, 0, 0, 'L1a')
# charge room: the enemy's charge under this line. The kit is the ENEMY's (swap = 1 turns it round)
put('mine_exploder', 1262, -1300, 0, 20, 0, 'C', skip=1); put('rk_table_s', 1352, -1250, 0, 90, 1, 'C'); put('mine_exploder', 1352, -1246, WT, 196, 0, 'C'); put('tk_candle', 1350, -1262, WT, 0, 0, 'C'); put('tk_phone_de', 1354, -1236, WT, 170, 0, 'C', enemy=1); put('crate_german', 1050, -1186, 0, 3, 1, 'C', enemy=1); put('crate_german', 1052, -1187, 14.8, -4, 1, 'C', enemy=1); put('tl_wirereel', 1336, -1184, 0, 30, 0, 'C')
put('tl_bagpile', 1170, -1244, 0, 5, 0, 'C'); put('tl_bagpile', 1218, -1245, 0, -4, 0, 'C'); put('tl_bagpile', 1190, -1346, 0, 178, 0, 'C'); put('tl_planks', 1056, -1410, 0, 2, 0, 'C'); put('tk_mine_gb_charge', 1228 - .5 + 0, -1428.5 + 9, 74, 90, 0, 'C'); put('helmet_stahl', 1050, -1187, 29.6, 40, 0, 'C', enemy=1); put('tl_tools', 1240, -1175, 0, -90, 0, 'C')
# listening gallery and post
put('tl_bench', 526, -1022, 0, 0, 1, 'LP'); put('mine_geophone', 512, -1052, 0, 24, 0, 'LP'); put('tk_phone_gb', 512, -1022, 17.6, 12, 0, 'LP'); put('tk_candle', 540, -1022, 17.6, 0, 0, 'LP'); put('tk_mine_gb_listen', 452.5, -1064, 58, 0, 0, 'LP'); put('rk_sacks', 470, -1104, 0, 10, 0, 'LP'); put('rk_blanket', 480, -1024, 0, 8, 0, 'LP'); put('tl_bucket', 548, -1108, 0, 0, 0, 'LP')
put('duckboard_128', 1340, -1080, .5, 1, 0, 'L3'); put('duckboard_128', 912, -1088, .5, 2, 0, 'L3'); put('duckboard_128', 682, -1046, .5, -1, 0, 'L3'); put('mine_spoil', 1386, -1030, 0, 0, 0, 'L3'); put('tl_planks', 1090, -1018, 0, 0, 0, 'L3'); put('tl_tools', 690, -1014, 0, -90, 0, 'L3', skip=1); put('mine_spoil', 648, -1210, 0, 120, 0, 'J')
put('duckboard_128', 480, -1196, .5, 1, 0, 'B0'); put('mine_spoil', 530, -1138, 0, 40, 0, 'B0')
# high drive and bomb store
put('tl_bagpile', 1800, -1724, 0, 2, 0, 'U2a'); put('rk_case_gb', 1590, -1828, 0, 2, 1, 'U2a'); put('tl_planks', 1500, -1828, 0, -2, 0, 'U2a'); put('mine_spoil', 1370, -1822, 0, 0, 0, 'U2a'); put('tk_mine_gb_out', 1700, -1716.5, 66, -90, 0, 'U2a'); put('tl_bucket', 1290, -1724, 0, 0, 0, 'U2a'); put('rk_barrel', 1250, -1824, 0, 0, 1, 'U2a')
put('tk_mine_gb_bombs', 1212.5, -1862, 68, 180, 0, 'S'); put('mine_shelf', 932, -1760 + 0, 0, 0, 1, 'S', skip=1); put('mine_shelf', 1072, -1932, 0, 90, 1, 'S'); put('mine_shelf', 1212, -1880 - 0, 0, 180, 1, 'S', skip=1)
for i, (x, z) in enumerate(((1024, 15.2), (1062, 15.2), (1104, 15.2), (1040, 44.2), (1082, 44.2), (1116, 44.2), (1030, 73.2), (1076, 73.2))): put(('crate_shells', 'rk_case_gb_s')[i % 2], x, -1919, z, (i * 37 % 9) - 4, 0, 'S')
for i, (x, z) in enumerate(((1053, 73.2), (1112, 73.2))): put('tk_bombs_mills', x, -1918, z, 90 * i, 0, 'S')
for i, (dx, dy, z, yw) in enumerate(((-21.5, 16, 0, 0), (21.5, 17, 0, 1), (-21.5, -14, 0, -1), (21.5, -13, 0, 1), (-21.5, 15, 14.7, 1), (21.5, 16, 14.7, -1), (-21.5, -13, 14.7, 0), (21.5, -14, 14.7, 1), (-6, 14, 29.4, 3), (-9, -12, 29.4, -2), (28, 3, 29.4, 88), (-4, 2, 44.2, 14))): put('rk_case_gb', 1072 + dx, -1828 + dy, z, yw, 1, 'S')
put('tk_bombs_mills', 1100, -1826, 44.1, 80, 0, 'S'); put('rk_case_gb', 1072, -1760, 0, 8, 1, 'S'); put('tk_bombs_mills', 1070, -1760, 14.7, 186, 0, 'S'); put('crate_shells', 948, -1712, 0, 90, 1, 'S'); put('crate_shells', 966, -1712, 0, 88, 1, 'S'); put('crate_shells', 957, -1712, 12.8, 93, 1, 'S'); put('rk_barrel', 1196, -1714, 0, 0, 1, 'S'); put('rk_rifle_gb_stand', 1150, -1702, 0, -90, 0, 'S')
put('tl_planks', 860, -1926, 0, 0, 0, 'U2b'); put('mine_spoil', 700, -1824, 0, 0, 0, 'U2b'); put('rk_case_gb', 590, -1820, 0, 0, 1, 'U2b'); put('tl_bagpile', 420, -1922, 0, 3, 0, 'U2b'); put('tk_mine_gb_mid', 360, -1812.5, 66, -90, 0, 'U2b'); put('rk_sacks', 470, -1820, 0, 4, 0, 'U2b')
put('mine_spoil', 612, -1512, 0, 0, 0, 'V'); put('tl_planks', 540, -1600, 0, 90, 0, 'V'); put('tk_mine_gb_high', 532.5, -1720, 66, 0, 0, 'V'); put('duckboard_128', 588, -1600, .5, 91, 0, 'V')
# hall
put('tk_mine_gb_haul', 315.5, -1500 + 8, 70, 180, 0, 'H'); put('tk_mine_gb_mid', 315.5, -1352 + 14, 70, 180, 0, 'H', skip=1); put('mine_spoil', 138, -1346, 0, 0, 0, 'H'); put('mine_timber', 262, -1900, 0, 90, 1, 'H'); put('rk_case_gb', 206, -1488, 0, 4, 1, 'H', skip=1); put('rk_barrel', 300, -1840, 0, 0, 1, 'H'); put('rk_barrel', 298, -1864, 0, 0, 1, 'H'); put('tl_planks', 166, -1918, 0, 0, 0, 'H'); put('tl_planks', 164, -1919, 8.4, 4, 0, 'H'); put('rk_sacks', 96, -1920, 0, 2, 0, 'H'); put('tl_wirereel', 206, -1550, 0, 45, 0, 'H', skip=1); put('duckboard_128', 268, -1496, .6, 88, 0, 'H'); put('tl_bagpile', 62, -1346, 0, 0, 0, 'H')
put('rk_case_gb', 250, -1920, 0, 0, 1, 'Hb'); put('tl_bagpile', 170, -1924, 0, 0, 0, 'Hb'); put('rk_rifle_gb_stand', 206, -1930, 0, 90, 0, 'Hb'); put('tl_lantern', 118, -1826, 0, 0, 0, 'Hb', skip=1)
MIDDLE = [('mine_hall_frame', 0, -1632, P.DEEP, 0, 1), ('mine_deck', 0, -1632, P.DEEP, 0, 1), ('mine_pump', 0, -1758, P.DEEP, 0, 1), ('mine_hoist', 0, -1632, P.DEEP, 0, 1), ('mine_winch', 0, -1852, P.DECK, 0, 1), ('mine_fall', 0, -1152, P.DEEP, 0, 1), ('mine_frame_z', 0, -1144, P.DEEP, 0, 0)]


def mirror(p):
    o, a = p['o'], p['a']; return dict(p, o=(-o[0], o[1], o[2]), a=(a[0], (180 - a[1]) % 360, -a[2]))


def german(n):
    if n in DE: return DE[n]
    for k, v in DE.items():
        if k.endswith('_') and n.startswith(k): return n.replace(k, v)
    return n


def props(zt=None, g=None):
    zt = zt or {1: dict(E1=-80.0, E2=-80.0), -1: dict(E1=-80.0, E2=-80.0)}; o = []
    # ---- sets
    for n, l in set_places().items():
        ax, W, h = PASS[n]; r = P.ROOMS.get(n) or P.MID[n]
        for t, x, y in l:
            if n == 'T2': continue
            v = 'abc'[int(h01('set', n, round(t)) * 3)]
            for sd in (1, -1) if (n not in P.MID or abs(x) > 1) else (1,):
                z = P.floor_at(r, x, y, zt[sd].get(n, -80)); p = dict(m='mine_set_%d_%d_%s' % (W, h, v), o=(x, y, z), a=(0, 0 if ax == 'x' else 90, 0), s=(1, 1, 1), solid='0', why='timber set', tint=1); o.append(p if sd > 0 else mirror(p))
    # ---- lining, crumbs
    L = lining(zt)
    for p in L:
        o.append(p); q = mirror(p); nm = occupied(p['o'][0] + (.5 if p['a'][1] % 360 == 270 else -.5 if p['a'][1] % 360 == 90 else 0), p['o'][1] + (.5 if p['a'][1] % 360 == 0 else -.5 if p['a'][1] % 360 == 180 else 0)); b = next((k for k in nm if k in ('E1', 'E2')), None)
        if b: r = P.ROOMS[b]; q['o'] = (q['o'][0], q['o'][1], P.floor_at(r, p['o'][0], p['o'][1], zt[-1][b])); f = r[4]; q['a'] = ((math.degrees(math.atan((f[4] - zt[-1][b]) / (f[3] - f[1])))) * (1 if q['a'][1] % 360 == 270 else -1), q['a'][1], 0)
        if abs(p['o'][0]) > 1: o.append(q)
    # ---- room frames, heads
    for nm in 'DCSK':
        r = P.ROOMS[nm]; c = ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2, r[4])
        for sd, t in ((1, 'ct'), (-1, 't')): o.append(dict(m='mine_frame_%s_%s' % (nm.lower(), t), o=(sd * c[0], c[1], c[2]), a=(0, 0, 0), s=(1, 1, 1), solid='6' if nm in 'DC' else '0', why='room timber'))
    for hn, (x0, x1, yt, yp, t0, t1) in P.HEADS.items():
        for sd, t in ((1, 'ct'), (-1, 't')): o.append(dict(m='mine_head_%s_%s' % (hn.lower(), t), o=(sd * (t0 + t1) / 2, yt, zt[sd][hn]), a=(0, 0, 0), s=(1, 1, 1), solid='0', why='open cut: lining, steps, portal'))
    for m, x, y, z, yaw, so in MIDDLE: o.append(dict(m=m, o=(x, y, z), a=(0, yaw, 0), s=(1, 1, 1), solid='6' if so else '0', why='middle', tint=1))
    # ---- cover
    KIND = {'screen': None, 'low': 'mine_low_96', 'bags': 'mine_bags', 'timber': 'mine_timber', 'charge': 'mine_charge', 'truck': 'mine_truck', 'tipped': 'mine_truck_tipped'}
    for k, x0, y0, x1, y1, z0, z1, sd in P.cover():
        if sd < 0 or k not in KIND: continue
        cx, cy, dx, dy = (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0; yaw = 0; z = z0
        if k == 'screen': m = 'mine_screen_64' if max(dx, dy) < 90 else 'mine_screen_128'; yaw = 90 if dy > dx else 0
        elif k == 'low': m = KIND[k]; yaw = 90 if dy > dx else 0
        elif k == 'bags':
            m = KIND[k]; nr = [(occupied(cx, y1 + 4), 180), (occupied(cx, y0 - 4), 0), (occupied(x1 + 4, cy), 90), (occupied(x0 - 4, cy), -90)]; yaw = next((a for q, a in nr if not q), 0); w_ = 26 * min(1, min(dx, dy) / 52.0) if min(dx, dy) < 50 else 26; q = {180: (0, y1 - w_ - cy), 0: (0, y0 + w_ - cy), 90: (x1 - w_ - cx, 0), -90: (x0 + w_ - cx, 0)}[yaw]; cx, cy = cx + q[0], cy + q[1]
        elif k == 'truck': m = KIND[k]; z += 5.7
        elif k == 'tipped': m = KIND[k]; yaw = 0; cy += 8
        elif k == 'charge': m = KIND[k]; yaw = 0
        else: m = KIND[k]
        sc = (max(dx, dy) / 64.0, 1, 1) if m == 'mine_screen_64' else (1, min(dx, dy) / 52.0, 1) if k == 'bags' and min(dx, dy) < 50 else (1, 1, 1)
        p = dict(m=m, o=(cx, cy, z), a=(0, yaw, 0), s=sc, solid='6', why='cover: ' + k, tint=1); o += [p, mirror(p)] if abs(cx) > 1 else [p]
    # ---- lamps
    S = set_places()
    for l in P.lamps():
        k, x, y, h, lm, rg, rm, sd = l; r = P.ROOMS.get(rm) or P.MID.get(rm); z = P.lamp_z(l, zt[1 if x > 0 else -1].get(rm, -80)); ax = abs(x)
        if k in ('candle', 'sky'): continue
        if k == 'bulb': o.append(dict(m='mine_bulb_long' if rm == 'H' else 'mine_bulb', o=(x, y, z), a=(0, 40 * h01(x, y), 0), s=(1, 1, 1), solid='0', why='electric lamp', lamp=1)); continue
        if S.get(rm): t, sx, sy = min(S[rm], key=lambda q: math.hypot(q[1] - ax, q[2] - y)); ax_, y_ = (sx, y) if PASS[rm][0] == 'x' else (ax, sy); near = math.hypot(ax_ - ax, y_ - y) < 40
        else: near = False
        top = (P.floor_at(r, ax_, y_, zt[1 if x > 0 else -1].get(rm, -80)) + PASS[rm][2] - 9.6) if near else P.lamp_z((k, x, y, 0, 0, 0, rm), zt[1 if x > 0 else -1].get(rm, -80)) + {'D': 116, 'S': 108, 'H': 112, 'Hb': 100, 'Z': 101, 'T2': 110, 'LP': 95}.get(rm, 94)
        X, Y = (math.copysign(ax_, x) if x else 0, y_) if near else (x, y); o.append(dict(m='tl_lantern', o=(X, Y, top - 13.4), a=(0, 90 * h01(x, y, 2), 0), s=(1, 1, 1), solid='0', why='hurricane lamp', lamp=1))
    # ---- furniture
    for f in F:
        if f.get('skip'): continue
        r = P.ROOMS.get(f['rm']) or P.MID.get(f['rm']); z = (P.DECK if f['rm'] == 'Hb' else P.floor_at(r, f['x'], f['y'])) + f['z']; a = f.get('a') or (0, f['yaw'], 0)
        for sd in (1, -1):
            m = f['m'];
            if f.get('enemy'): m = m if sd > 0 else {v: k for k, v in DE.items()}.get(m, m)
            elif sd < 0: m = german(m)
            p = dict(m=m, o=(f['x'], f['y'], z), a=a, s=(1, 1, 1), solid=f['solid'], why='dressing ' + f['rm'], tint=1); o.append(p if sd > 0 else mirror(p))
    # ---- cable and pump main along the haulage way and the high drive
    for rm, y, z, m, x0, x1, yaw, zz in (('L1a', -1331.5, 92, 'mine_cable', 330, 848, 180, 0), ('L1b', -1523.5, 92, 'mine_cable', 1030, 1400, 180, 0), ('U2b', -1932.5, 88, 'mine_cable', 330, 928, 0, 0), ('U2a', -1836.5, 88, 'mine_cable', 1220, 1856, 0, 0), ('L1a', -1484, 14, 'mine_pipe_128', 330, 848, 0, 0), ('L1b', -1676, 14, 'mine_pipe_128', 1024, 1568, 0, 0)):
        r = P.ROOMS[rm]; x = x0 + 64
        while x < x1 - 40:
            if all(not occupied(x + d, y + (8 if y > (r[1] + r[3]) / 2 else -8)) for d in (-60, 0, 60)): p = dict(m=m, o=(x, y, r[4] + z), a=(0, yaw, 0), s=(1, 1, 1), solid='0', why='cable and pipes'); o += [p, mirror(p)]
            x += 128
    if g is None: import mine_mesh as MM; g = MM.Grid(zt)
    base = [p for p in o if p['why'].startswith(('dressing', 'cover', 'clay at')) or p['m'] in ('mine_pump', 'mine_hoist', 'mine_low_96', 'mine_fall')]; on = []
    for p in base:
        b = bounds(p['m']) or ((-14, -14, 0), (14, 14, 20)); x, y = p['o'][:2]; c, s_ = math.cos(math.radians(p['a'][1])), math.sin(math.radians(p['a'][1])); lv = min((P.floor_at(r, x, y, zt[1 if x > 0 else -1].get(k.rstrip("'"), -80)) for k, r in P.rooms().items() if r[0] <= x <= r[2] and r[1] <= y <= r[3]), default=0)
        lo, hi = np.array(b[0][:2]) * p['s'][:2] * .85, np.array(b[1][:2]) * p['s'][:2] * .85; q = [(u, v) for u in np.linspace(lo[0], hi[0], 4) for v in np.linspace(lo[1], hi[1], 4)]; dz = g.noise([x + c * u - s_ * v for u, v in q], [y + s_ * u + c * v for u, v in q])
        if p['why'] == 'dressing Hb' or p['o'][2] - lv > 60 and 'rail' not in p['m'] and not p['m'].startswith(('tk_mine', 'mine_')) and p['o'][2] - lv > 100: continue
        if p['o'][2] - lv < 6.0: d_ = float(np.percentile(dz, 40 if p['m'].startswith(('duckboard', 'mine_rail', 'mine_turn')) else 25)) - .2; p['dz'] = d_; on.append((x, y, max(6.0, np.abs(np.r_[lo, hi]).max()), d_))
    for p in base:
        if 'dz' not in p and not p['m'].startswith('tk_mine') and p['why'] != 'dressing Hb': q = [(math.hypot(p['o'][0] - x, p['o'][1] - y), d_) for x, y, r, d_ in on if math.hypot(p['o'][0] - x, p['o'][1] - y) < r + 4]; p['dz'] = min(q)[1] if q else 0.0
        p['o'] = (*p['o'][:2], p['o'][2] + p.pop('dz', 0.0))
    for p in o: p['o'] = tuple(round(float(v), 3) for v in p['o']); p['a'] = tuple(round(float(v), 3) for v in p['a'])
    return o


def lights(zt=None):
    zt = zt or {1: dict(E1=-80.0, E2=-80.0), -1: dict(E1=-80.0, E2=-80.0)}; o = []
    for l in P.lamps(): k, x, y, h, lm, rg, rm, sd = l; o.append(dict(o=(float(x), float(y), P.lamp_z(l, zt[1 if x > 0 else -1].get(rm, -80)) - (5 if k == 'bulb' else 0)), color=P.COLOR[(k, sd)], lumens=lm, range=rg, shadow=P.shadowed(k, x, y), kind=k, room=rm, h=float(h)))
    return o


if __name__ == '__main__':
    import collections
    p = props(); C = collections.Counter(q['m'] for q in p); print(len(p), 'props'); miss = [m for m in C if bounds(m) is None and not m.startswith('rk_')]; print('no bounds:', miss)
    for k, v in sorted(C.items()): print(v, k, end='; ')
    print(); print({k: len(v) for k, v in set_places().items()})
