"""PLAN_SPAWN (22 Dec 2026, job SP3): the base perimeters and the spawn screens as DATA. Read-only on layout.py: every line here is
derived from layout.camp() / layout.firebase() / layout.ROADS / layout.KARST (pads, pits, gate, roads, karst), so a layout change moves
the walls with it. tools/mv_perimeter.py builds what this describes (build(W) in mv_places); the probe below checks it on its own:

    python tools/layout_perim.py            # summary + clearances (wall top z along the line, pad_clear, CP items, pits, gates)
    python tools/layout_perim.py --json f   # the whole plan as json (radar, checks)

Bearings follow the LOS report: 0 = east, 90 = north, counter-clockwise, from the base centre unless stated.

T camp (PAVN): an earth berm (BERM_H 40) with a palisade on its crest whose top stands at absolute z T_TOP (T_Z + 130) wherever it
stands, at least PAL_MIN over the crest. The line (PLAN_SPAWN 1.3 "the wall line"):
  * r T_R (1150) round the camp centre, except
  * a SCALLOP round every T pad: a circle of rotor_r + 74 + SCALLOP_ADD (= 540 for the Mi-8) round the pad's rotor hub, so the pads
    and their whole rotor cylinders stay OUTSIDE the wall (a wall cannot stand in the 492-u keep-out);
  * the command post enclosure (PT9 issue 6, only when layout.camp()['cmd'] exists): bearings CP_ARC at r CP_R (1480), radial legs at
    both ends;
  * no wall where the line runs into a karst tower (the wall runs KARST_OVERLAP into the tower's base circle and stops: K1).
  (PLAN_SPAWN's table says "38 -> 342 ccw through the north" for the karst sector; with the other rows that can only be 38 -> 175.
  The wall is kept continuous there too (the camp edge in the north is banyans and bamboo fences, which move with every jungle seed),
  and stops only at K1, whose base circle cuts the r 1150 line.)
  Gates: wherever a road or trail of layout.ROADS crosses the line (G-C on road 1, G-A on trail 6), GATE_W wide, a dog-leg log
  traverse TRAV_OFF inside where it fits (lanes TRAV_OFF - half its thickness wide round both ends; with the spawn ring 380-420 u
  inside both gates it does not, and the spawn screen is closed across each gate's cone instead: gate_cones()), fire steps behind
  the wall on both sides. Each
  scallop has a PAD gate (PAD_GATE_W) at its apex toward the pad, unless a road gate is within PAD_GATE_MERGE of the apex (it serves).
T spawn screen: log-and-earth revetment segments T_SCREEN['h'] high on a circle round the spawn ring (the rack), closed across every
gate cone (bearings where a line from a spawn point out through a gate crosses it), openings just outside each cone and toward the
command post, so a line out of an opening meets the palisade. A camo net over the ring.
Command post covered way (PT9 only): a log revetment from the screen's CP opening to the CP blast wall, on its south (valley) side.

CT firebase (US 1968): the existing 3-course bag wall stays. Added (PLAN_SPAWN 1.3):
  * CT-W triple concertina in the band WIRE_R0..WIRE_R1 outside the bags (props from tools/p_perim.py, SP2; skipped if not built),
    gaps at the gate and both sally gaps; ground within WIRE_DZ of CT_Z only (the plateau top);
  * CT-R a drum-and-PSP revetment just inside the bags over the east (pad) arc REV_ARC, on the circle REV_R, kept outside every pad's
    pad_clear and REV_CLEAR off the bunkers and M2 nests, open at the 9-deg sally;
  * CT-G the gate blast wall: NOT the r 960 arc of the plan (at bearing 149 it stands inside the north-west bunker, bunker_large at
    r 1040 / 146 deg reaches r 900-1180 over 139-153 deg, and the track has no lane round either end: bunker to the north, gun pit 1
    and the quad .50 ring 59 u apart to the south). It is a straight sandbag-and-timber wall in the gate's own frame (u inward from
    the bag line, v to the north), from the end of the south sandbag stub (u 110, v -126) parallel to the track's first leg
    (which heads 42 deg north of the inward radial), so every line from the gap toward the spawn ring (south of the radial) meets it
    and the track keeps its line (no re-route of road_in);
  * CT-S the spawn screen: drum revetment segments round the CT spawn ring like the T one;
  * the ct_3 supply depot when PT9 freed the north pad.
"""
import os, sys, math, json
import numpy as np
import layout as L

ON = os.environ.get('MV_PERIM', '1') != '0'

# ---------------------------------------------------------------- T camp
T_C = tuple(L.T_BASE); T_Z = float(L.T_Z)
T_TOP = T_Z + 130.0                 # palisade top, absolute
T_R = 1150.0
CP_R, CP_ARC = 1480.0, (185.0, 240.0)
SCALLOP_ADD = 48.0                  # over the rotor keep-out (rotor_r + 74, mv_places.camp keep_disc)
ROTOR_KEEP_ADD = 74.0
KARST_OVERLAP = 32.0
LINE_STEP = 0.25                    # deg, polar march of the line
BERM_H, BERM_CREST, BERM_FOOT = 40.0, 40.0, 30.0       # height, crest width, how far the section goes under the ground
BERM_OUT_DEG = 30.0                 # outer face (walkable: no pocket against the palisade foot)
PAL_MIN = 90.0                      # palisade at least this over the berm crest (on rising ground the top goes over T_TOP)
PAL_POST_R, PAL_POST_STEP = 8.5, 16.0
GATE_W = 160.0
PAD_GATE_W, PAD_GATE_MERGE = 128.0, 320.0
TRAV_OFF, TRAV_EXT, TRAV_T = 150.0, 100.0, 24.0         # plan: 120 inward; 150 keeps the lanes round it >= 128 (150 - 12 - the revetment)
STEP_LEN = 128.0
STEP_TIERS = ((36.0, 40.0), (72.0, 40.0))              # (top over the ground, depth): two jumpable tiers, the back one first
STEP_GAP = 8.0                      # from the gate edge along the wall
PUNJI_BAND = (60.0, 120.0)          # outside the berm toe, never on a road or trail
# spawn screen (round the rack = the spawn ring's centre)
T_SCREEN = dict(r=215.0, h=128.0, t=30.0, seg=150.0, open_w=100.0, stub_r=320.0, stub_over=48.0)
CT_SCREEN = dict(r=200.0, h=128.0, t=30.0, seg=140.0, open_w=96.0, stub_r=285.0, stub_over=56.0)
NET = dict(off=80.0, brg=105.0, scale=1.0, top=150.0)  # PLAN_SPAWN 1.3 T-S camo net (bearing from the ring centre toward the crowns)
# gen 10 (J3, check_spawn S1c): a second T net toward K3 / K2 (bearings 62 / 106 from the ring; K1-K3 crown cells still saw the ring
# past the first net), and a CT net over the CT ring toward K6 (bearing 191, 5,300 u) and K4 (108, 7,300 u). A crown line falls
# about 12 deg (K6) to 34 deg (K3) onto the ring, so a net over the spawn points stops it only where the net reaches that far toward
# the crown: (net top - eye) / slope = ~300 u (K6), ~80 u (K3) past the spawn point. MV_PERIM_NET2=1 / MV_PERIM_CT_NET=0: switches.
# Measured with check_spawn --walls on mg_monsoon_ov9 (gen 10, J3; simulated): ONE stock camo_net at scale 1 centred on the CT ring
# takes CT S1c 43 -> 0, and one at scale 1 centred 100 u north of the T ring takes T S1c 176 -> 34; a second, smaller T net beside
# the gen 9 one (every free spot the placer finds, bearings 24-66) changes nothing (176). The full-size nets do not fit today: the
# firebase antenna_mast (3413, -3265; its guy-wire footprint 262 x 228) stands 341 u from the CT ring, and camp_hut (-4074, 3063)
# 351 u from the T ring on the K1 / K2 side. Hence NET2 is off by default and the CT net logs 'no spot' until the mast moves.
# gen 11 (G2): both moved (mv_places MAST_RING 505: the mast at (3217, -3291); layout.camp fdc: the hut at (-4264, 3123)). The CT
# net stands at scale 1, (3588, -3123); the T net at 0.95, (-3839, 2825): a full-size one fits only over rocket pit 2 (S1c T 34-37; at 0.95: 68).
# NET2 stays off: with it S1c is the same.
# Map join: those two places put poles in howitzer 1, the walls and the gate roads; the built ones are mv_perimeter.T_NET_AT / CT_NET_AT (0.8).
NET_T2 = dict(brg=64.0, offs=(140.0, 100.0, 60.0, 180.0, 220.0), scales=(0.9, 0.85, 0.75, 0.7, 0.65, 0.6))
NET_CT = dict(offs=(0.0, 40.0, 80.0, 120.0, 160.0, 200.0), scales=(1.0, 0.9, 0.8, 0.7))
K1_LIP = os.environ.get('MV_PERIM_K1LIP', '0') == '1'  # A5: off by default (see mv_perimeter.k1_lip)
COVERED_H, COVERED_OFF = 96.0, 90.0                    # PT9 covered way: height, offset south of the walk line

# ---------------------------------------------------------------- CT firebase
WIRE_R0, WIRE_R1, WIRE_DZ = 1150.0, 1230.0, 12.0
WIRE_GAPS = 'gate:8,sally:4'
REV_R, REV_T, REV_ARC = 1058.0, 28.0, (290.0, 70.0)    # centre line, thickness, arc (through 0)
REV_CLEAR = 36.0
REV_TIERS = 2                       # drums high (34 u each) + a sandbag cap (h2, 38): ~106 u
# gen 10 (J3, check_spawn S1b): the CT ring was seen hard from ground outside the wire on 7 bearings, every line 5-7 u over the
# firebase's 3-course bag wall (tops z 677-679) where it crosses r 1000-1095 from the ring. Those crossings, as bearings from the
# firebase centre: 93-113 (the clusters at (3848, -1720) / (3720, -1720)), 193 / 205 (west, (2696, -3000) / (2824, -3320)), 231 ((3208, -3832)), 254
# ((3784, -4152)); 305 ((4808, -3640)) is in the pad arc. CT-R (top ~724) runs over these arcs too, inside the bags. The rest of
# the wall stays at bag height (77 u), so CT can still fire over it there (eye 684); the gate (+-9 deg), the sallies, the bunkers
# and the M2 nests keep their gaps. MV_PERIM_CT_R_ARCS=pad: the pad arc only (gen 9).
REV_ARCS_S1B = ((84.0, 130.0), (178.0, 272.0))
CT_R_ARCS = os.environ.get('MV_PERIM_CT_R_ARCS', 'pad+s1b')
REV_GATE_GAP = 9.5                  # CT-R keeps this many degrees either side of the gate bearing clear (the bag wall's gap is 6.2)
CT_GATE_WALL = [(110.0, -126.0), (250.0, 0.0)]          # (u, v) in the gate frame: u inward from the bag line, v north (CT-G)
CT_GATE_TOP = 100.0


def pol(c, r, deg): return L.pol(c, r, deg)


def brg(c, p): return math.degrees(math.atan2(p[1] - c[1], p[0] - c[0])) % 360.0


def adiff(a, b): return (a - b + 180.0) % 360.0 - 180.0


def _rotor_r():
    try:
        import mv_models as M
        h = M.pick('hip', place=True); return float(h['rotor_r']), (float(h['hub'][0]), float(h['hub'][1]))
    except Exception:
        return 418.0, (0.0, 0.0)


def camp(): return L.camp()


def t_ring():
    return tuple(L.camp()['rack'])


def t_cp():
    cp = L.camp()
    return L.cmd_world(cp['cmd']) if cp.get('cmd') else None


def t_scallops():
    """[(x, y, R, pad)]: the circles the wall keeps the pads behind (round the rotor hub)"""
    cp = L.camp(); rr, hub = _rotor_r(); out = []
    a = math.radians(cp['pad_yaw']); ca, sa = math.cos(a), math.sin(a)
    for p in cp['pads']:
        hx, hy = p[0] + ca * hub[0] - sa * hub[1], p[1] + sa * hub[0] + ca * hub[1]
        out.append((hx, hy, rr + ROTOR_KEEP_ADD + SCALLOP_ADD, tuple(p)))
    return out


def _R0(th):
    cmd = L.camp().get('cmd')
    if cmd and CP_ARC[0] <= th <= CP_ARC[1]: return CP_R
    return T_R


def t_line():
    """the closed wall line: list of (bearing, r, x, y, kind) every LINE_STEP deg; kind 'arc' / 'cp' / 'scallop:<k>' / 'karst'"""
    sc = t_scallops(); out = []
    for th in np.arange(0.0, 360.0, LINE_STEP):
        R = _R0(th); kind = 'cp' if R == CP_R else 'arc'
        u = (math.cos(math.radians(th)), math.sin(math.radians(th)))
        for k, (hx, hy, Rs, _) in enumerate(sc):
            dx, dy = hx - T_C[0], hy - T_C[1]
            along = dx * u[0] + dy * u[1]; perp = abs(-dx * u[1] + dy * u[0])
            if along > 0 and perp < Rs:
                r_in = along - math.sqrt(Rs * Rs - perp * perp)
                if r_in < R: R = r_in; kind = 'scallop:%d' % k
        x, y = T_C[0] + R * u[0], T_C[1] + R * u[1]
        if float(L.karst_dist(np.array([x]), np.array([y]))[0]) < -KARST_OVERLAP: kind = 'karst'
        out.append((float(th), float(R), x, y, kind))
    return out


def _seg_x(p, q, a, b):
    """intersection of segments pq and ab -> (t along pq, point) or None"""
    d1 = (q[0] - p[0], q[1] - p[1]); d2 = (b[0] - a[0], b[1] - a[1])
    den = d1[0] * d2[1] - d1[1] * d2[0]
    if abs(den) < 1e-9: return None
    t = ((a[0] - p[0]) * d2[1] - (a[1] - p[1]) * d2[0]) / den; s = ((a[0] - p[0]) * d1[1] - (a[1] - p[1]) * d1[0]) / den
    if 0.0 <= t <= 1.0 and 0.0 <= s <= 1.0: return t, (p[0] + t * d1[0], p[1] + t * d1[1])
    return None


def _arclen(pts):
    s = [0.0]
    for a, b in zip(pts, pts[1:] + pts[:1]): s.append(s[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    return s


def _frame_at(pts, s_tab, s):
    """point, unit tangent (ccw along the line) at arc length s of the closed polyline"""
    n = len(pts); S = s_tab[-1]; s = s % S
    i = int(np.searchsorted(s_tab, s, 'right') - 1); i = min(max(i, 0), n - 1)
    a, b = pts[i], pts[(i + 1) % n]; L_ = max(s_tab[i + 1] - s_tab[i], 1e-9); t = (s - s_tab[i]) / L_
    tx, ty = (b[0] - a[0]) / L_, (b[1] - a[1]) / L_
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), (tx, ty)


def t_plan():
    """the T wall as runs and gates. -> dict(line, runs=[[(x, y), ...]], gates=[...], karst=[(s0, s1)], length)"""
    line = t_line(); pts = [(q[2], q[3]) for q in line]; kinds = [q[4] for q in line]
    s_tab = _arclen(pts); S = s_tab[-1]
    cut = []                                         # (s0, s1, why)
    gates = []
    # road / trail crossings
    for ri, (hw, rpts) in enumerate(L.ROADS):
        for a, b in zip(rpts[:-1], rpts[1:]):
            for i in range(len(pts)):
                hit = _seg_x(pts[i], pts[(i + 1) % len(pts)], a, b)
                if hit is None: continue
                s = s_tab[i] + hit[0] * (s_tab[i + 1] - s_tab[i])
                if any(abs((s - g['s'] + S / 2) % S - S / 2) < GATE_W for g in gates): continue
                gates.append(dict(name='G-%s' % {1: 'C', 6: 'A'}.get(ri, 'R%d' % ri), s=s, w=GATE_W, road=ri, kind='road'))
    # pad gates at the scallop apices (nearest point of each scallop to the camp centre), unless a road gate is close
    for k, (hx, hy, Rs, pad) in enumerate(t_scallops()):
        idx = [i for i, kd in enumerate(kinds) if kd == 'scallop:%d' % k]
        if not idx: continue
        i0 = min(idx, key=lambda i: line[i][1]); ap = pts[i0]
        if any(math.dist(_frame_at(pts, s_tab, g['s'])[0], ap) < PAD_GATE_MERGE for g in gates):
            for g in gates:
                if math.dist(_frame_at(pts, s_tab, g['s'])[0], ap) < PAD_GATE_MERGE: g['pad'] = k + 1
            continue
        gates.append(dict(name='G-P%d' % (k + 1), s=s_tab[i0], w=PAD_GATE_W, road=None, kind='pad', pad=k + 1))
    # each gate: frame, traverse, fire steps
    for g in gates:
        (x, y), (tx, ty) = _frame_at(pts, s_tab, g['s'])
        nx, ny = -ty, tx                                 # left of a ccw line = inward
        if (T_C[0] - x) * nx + (T_C[1] - y) * ny < 0: nx, ny = -nx, -ny
        g.update(p=(x, y), t=(tx, ty), n=(nx, ny), brg=brg(T_C, (x, y)))
        hl = g['w'] / 2.0 + TRAV_EXT if g['kind'] == 'road' else g['w'] / 2.0 + 48.0
        off = TRAV_OFF if g['kind'] == 'road' else TRAV_OFF - 20.0
        c = (x + nx * off, y + ny * off)
        g['traverse'] = [(c[0] - tx * hl, c[1] - ty * hl), (c[0] + tx * hl, c[1] + ty * hl)]
        g['steps'] = []
        if g['kind'] == 'road':
            for sd in (-1.0, 1.0):
                s0 = g['s'] + sd * (g['w'] / 2.0 + STEP_GAP); s1 = s0 + sd * STEP_LEN
                g['steps'].append((min(s0, s1), max(s0, s1)))
        cut.append((g['s'] - g['w'] / 2.0, g['s'] + g['w'] / 2.0, g['name']))
    # karst stretches
    i = 0; n = len(pts)
    while i < n:
        if kinds[i] == 'karst':
            j = i
            while j + 1 < n and kinds[j + 1] == 'karst': j += 1
            cut.append((s_tab[i], s_tab[j + 1], 'karst')); i = j + 1
        else: i += 1
    # runs: the closed line minus the cuts (arc length intervals, wrap handled by unrolling from the first cut's end)
    cut.sort(key=lambda c_: c_[0] % S)
    runs = []
    if not cut: runs.append((0.0, S))
    else:
        cs = [((a % S), (a % S) + (b - a)) for a, b, _ in cut]
        for k, (a, b) in enumerate(cs):
            na = cs[(k + 1) % len(cs)][0] + (S if k + 1 == len(cs) else 0.0)
            if na - b > 24.0: runs.append((b, na))
    run_pts = []
    for (a, b) in runs:
        m = max(2, int((b - a) / 16.0) + 1)
        run_pts.append([_frame_at(pts, s_tab, a + (b - a) * j / (m - 1))[0] for j in range(m)])
    return dict(line=line, pts=pts, s_tab=s_tab, length=S, runs=runs, run_pts=run_pts, gates=gates, cuts=cut)


# playtest 9b: firing ports for the two DShKs (layout.camp aa / aa_yaw): the culms left out over PORT_W, the bank cut down to a log sill PORT_SILL high
# (their pintle stands 49 u up, 78 u behind the posts: about 18 deg down over it, about 37 deg to each side for the gunner's eye, 50 for the barrel). The
# player clip runs on across the port: rounds and sight pass, nobody walks in or out
# playtest 10 (skink52: "large enough to shoot out of but clearly smaller than a body"): an embrasure now, not a gap, and no clip. The bank runs on under
# it, a sill log on the bank, a lintel log over the opening and the culms on from there: open over PORT_W and from PORT_Z[0] to PORT_Z[1] over the gun's own
# ground, 34 u high (a man is 72 u tall, 54 crouched; level fire up to 5 degrees up for the eye). The guns came 22 u nearer (layout.camp aa), so barrel and eye see through it
PORT_W, PORT_Z = 168.0, (37.0, 71.0)


def t_ports():
    """[dict(run, s, w, p, t, n, gun, yaw)]: for each DShK the point of the wall in front of it (run index, arc length along that run), the wall's
    direction t and inward normal n there"""
    out = []
    cp = L.camp()
    for (gx, gy), yaw in zip(cp['aa'], cp['aa_yaw']):
        best = None
        for ri, pts in enumerate(t_plan()['run_pts']):
            s = 0.0
            for a, b in zip(pts, pts[1:]):
                l = math.dist(a, b); ux, uy = (b[0] - a[0]) / l, (b[1] - a[1]) / l; t = max(0.0, min(l, (gx - a[0]) * ux + (gy - a[1]) * uy))
                d = math.hypot(gx - a[0] - ux * t, gy - a[1] - uy * t)
                if best is None or d < best[0]: best = (d, ri, s + t, (a[0] + ux * t, a[1] + uy * t), (ux, uy))
                s += l
        d, ri, s, p, (ux, uy) = best
        out.append(dict(run=ri, s=s, w=PORT_W, p=p, t=(ux, uy), n=(-uy, ux), gun=(gx, gy), yaw=yaw, d=d))
    return out


def merge_openings(ops, sp):
    """[(bearing, stub)] sorted, openings closer than one opening width merged (a stub if either had one)"""
    ops = sorted(((o % 360.0), st) for o, st in ops); m = []
    for o, st in ops:
        if m and abs(adiff(o, m[-1][0])) < math.degrees(sp['open_w'] / sp['r']): m[-1] = ((m[-1][0] + adiff(o, m[-1][0]) / 2.0) % 360.0, m[-1][1] or st)
        else: m.append((o, st))
    if len(m) > 1 and abs(adiff(m[0][0], m[-1][0])) < math.degrees(sp['open_w'] / sp['r']):
        a, b = m.pop(), m[0]; m[0] = ((a[0] + adiff(b[0], a[0]) / 2.0) % 360.0, a[1] or b[1])
    return m


def screen(ring, sp, openings):
    """spawn screen round `ring`: straight segments on a circle of sp['r'] with gaps at `openings` ([(bearing from the ring, stub)]),
    a stub wall at sp['stub_r'] across each gap that asks for one. -> [(a, b, kind)] (kind 'screen' / 'stub')"""
    r = sp['r']; half = math.degrees((sp['open_w'] / 2.0) / r)
    openings = [(o, True) if not isinstance(o, tuple) else o for o in openings]
    segs = []
    n = max(8, int(round(2 * math.pi * r / sp['seg'])))
    for k in range(n):
        a0 = 360.0 * k / n; a1 = 360.0 * (k + 1) / n
        pieces = [(a0, a1)]
        for o, _ in openings:
            nxt = []
            for (p0, p1) in pieces:
                lo, hi = o - half, o + half
                for sh in (-360.0, 0.0, 360.0):
                    l_, h_ = lo + sh, hi + sh
                    if h_ <= p0 or l_ >= p1: continue
                    if l_ > p0: nxt.append((p0, l_))
                    if h_ < p1: nxt.append((h_, p1))
                    break
                else: nxt.append((p0, p1)); continue
            pieces = nxt
        for (p0, p1) in pieces:
            if (p1 - p0) * math.pi / 180.0 * r < 40.0: continue
            segs.append((pol(ring, r, p0), pol(ring, r, p1), 'screen'))
    for o, st in openings:
        if not st: continue
        hw = math.degrees((sp['open_w'] / 2.0 + sp['stub_over']) / sp['stub_r'])
        segs.append((pol(ring, sp['stub_r'], o - hw), pol(ring, sp['stub_r'], o + hw), 'stub'))
    return segs


def gate_cones(ring, spawns, gates, r, far=900.0, margin=6.0):
    """bearing intervals (from the ring centre) where a line from a spawn point out through a gate gap crosses the screen circle r:
    the screen must be closed there. -> [(lo, hi, gate name)]"""
    out = []
    for g in gates:
        (x, y), (tx, ty), (nx, ny) = g['p'], g['t'], g['n']
        bs = []
        for s in np.linspace(-g['w'] / 2.0, g['w'] / 2.0, 9):
            q = (x + tx * s, y + ty * s)
            for sp in spawns:
                # the line sp -> q (and on beyond it): where it is at distance r from the ring centre
                dx, dy = q[0] - sp[0], q[1] - sp[1]; L_ = math.hypot(dx, dy); ux, uy = dx / L_, dy / L_
                fx, fy = sp[0] - ring[0], sp[1] - ring[1]
                b_ = fx * ux + fy * uy; c_ = fx * fx + fy * fy - r * r; disc = b_ * b_ - c_
                if disc < 0: continue
                t_ = -b_ + math.sqrt(disc)
                if t_ > 0: bs.append(brg(ring, (sp[0] + ux * t_, sp[1] + uy * t_)))
        if not bs: continue
        m = bs[0]; d = [adiff(b, m) for b in bs]
        out.append(((m + min(d) - margin) % 360.0, (m + max(d) + margin) % 360.0, g['name']))
    return out


def _in_iv(b, iv):
    lo, hi = iv[0], iv[1]
    return (adiff(b, lo) >= 0 and adiff(hi, b) >= 0)


def t_screen():
    """T spawn screen: no opening inside a gate cone (a line from the ring out through G-A / G-C would meet no wall); the walk-out
    openings sit just outside each cone (the palisade behind them closes the line), toward the CP when PT9 is in"""
    pl = t_plan(); ring = t_ring(); spawns = [tuple(p) for p in L.camp()['spawns']]
    gates = [g for g in pl['gates']]
    cones = gate_cones(ring, spawns, gates, T_SCREEN['r'])
    half = math.degrees((T_SCREEN['open_w'] / 2.0) / T_SCREEN['r'])
    ops = []
    for lo, hi, nm in cones:
        cands = [(lo - half - 2.0) % 360.0, (hi + half + 2.0) % 360.0]
        cands = [c for c in cands if not any(_in_iv((c + s) % 360.0, iv) for iv in cones for s in (-half, 0.0, half))]
        if not cands: continue
        # the side toward the camp centre (the walk then runs along the inside of the wall to the gate)
        cands.sort(key=lambda c: -math.cos(math.radians(adiff(c, brg(ring, T_C)))))
        ops.append((cands[0], False))
    cpw = t_cp()
    if cpw:
        b = brg(ring, cpw['centre'])
        if not any(_in_iv(b, iv) for iv in cones): ops.append((b, False))
    m = merge_openings(ops, T_SCREEN)
    return dict(ring=ring, openings=[o for o, _ in m], ops=m, cones=cones, segs=screen(ring, T_SCREEN, m))


def t_net():
    ring = t_ring(); return dict(c=pol(ring, NET['off'], NET['brg']), yaw=NET['brg'] - 90.0, scale=NET['scale'], top=NET['top'])


def t_covered():
    """PT9 covered way: one or two straight log revetments on the valley side of the walk from the screen's CP opening to the CP"""
    cpw = t_cp()
    if not cpw: return []
    ring = t_ring(); b = brg(ring, cpw['centre'])
    a0 = pol(ring, T_SCREEN['r'] + 40.0, b)
    end = cpw.get('blast') or cpw['centre']
    d = math.dist(a0, end); ux, uy = (end[0] - a0[0]) / d, (end[1] - a0[1]) / d
    sx, sy = uy, -ux                                    # right of the walk: the valley (south) side for a westward walk
    if sy > 0: sx, sy = -sx, -sy
    p = (a0[0] + sx * COVERED_OFF, a0[1] + sy * COVERED_OFF); q = (end[0] + sx * COVERED_OFF - ux * 120.0, end[1] + sy * COVERED_OFF - uy * 120.0)
    return [(p, q)]


# ---------------------------------------------------------------- CT
def ct_ring(): return tuple(L.firebase()['rack'])


def ct_gate_frame():
    fb = L.firebase(); c = fb['centre']; ga = fb['gate_angle']; wr = fb['wire_r']
    g = pol(c, wr, ga); u = (-math.cos(math.radians(ga)), -math.sin(math.radians(ga))); v = (-u[1], u[0])
    if v[1] < 0: v = (-v[0], -v[1])                     # v to the north
    return g, u, v


def ct_gate_wall():
    g, u, v = ct_gate_frame()
    return [(g[0] + u[0] * a + v[0] * b, g[1] + u[1] * a + v[1] * b) for a, b in CT_GATE_WALL]


def ct_wire_arcs():
    """(a0, a1) bearing arcs of the concertina band (ccw), outside the gate and sally gaps"""
    fb = L.firebase(); gaps = []
    for kind, w in (x.split(':') for x in WIRE_GAPS.split(',')):
        for a in ([fb['gate_angle']] if kind == 'gate' else fb['sally']): gaps.append((a, float(w)))
    # the sap portal (outside the wire, 150 u north of the gate): a gap of its own if it is not in the gate gap
    for p in L.CT_SAP_PORTALS:
        r_ = math.dist(p, fb['centre'])
        if WIRE_R0 - 150.0 < r_ < WIRE_R1 + 150.0: gaps.append((brg(fb['centre'], p), math.degrees(150.0 / r_)))
    arcs = []; cur = None
    for th in np.arange(0.0, 360.0, 0.5):
        free = all(abs(adiff(th, a)) > w for a, w in gaps)
        if free and cur is None: cur = [th, th]
        if free: cur[1] = th + 0.5
        if not free and cur is not None: arcs.append(tuple(cur)); cur = None
    if cur is not None:
        if arcs and arcs[0][0] == 0.0: arcs[0] = (cur[0] - 360.0, arcs[0][1])
        else: arcs.append(tuple(cur))
    return arcs


def ct_rev_arcs():
    """the bearing arcs (from the firebase centre, ccw) CT-R runs over: the pad arc, plus (gen 10, MV_PERIM_CT_R_ARCS) the S1b arcs"""
    return [REV_ARC] + (list(REV_ARCS_S1B) if 's1b' in CT_R_ARCS else [])


def ct_rev_points(step=6.0, arc=None):
    """CT-R centre-line samples [(bearing, r, x, y)] over one arc (default REV_ARC), kept out of each pad's pad_clear (inner face),
    the sally gaps and (gen 10) the gate gap"""
    fb = L.firebase(); c = fb['centre']; out = []
    a0, a1 = arc or REV_ARC; span = (a1 - a0) % 360.0
    for k in range(int(span / 0.5) + 1):
        th = (a0 + 0.5 * k) % 360.0
        if any(abs(adiff(th, s)) < 3.3 + 1.5 for s in fb['sally']): out.append(None); continue
        if abs(adiff(th, fb['gate_angle'])) < REV_GATE_GAP: out.append(None); continue
        ok = None
        for r_ in (REV_R, REV_R + 4.0, REV_R + 8.0):
            x, y = pol(c, r_, th)
            if all(math.dist((x, y), p) - REV_T / 2.0 >= fb['pad_clear'] + 2.0 for p in fb['pads']): ok = (th, r_, x, y); break
        out.append(ok)
    return out


def ct_screen():
    fb = L.firebase(); ring = ct_ring(); g, _, _ = ct_gate_frame()
    ops = [(brg(ring, q), True) for q in (g, fb['fdc'], fb['ammo'], fb['toc'], fb['tower'])]
    m = merge_openings(ops, CT_SCREEN)
    return dict(ring=ring, openings=[o for o, _ in m], ops=m, segs=screen(ring, CT_SCREEN, m))


def ct_depot():
    """PT9 phase B: the freed north pad (layout _CT_PAD_ANG drops 81.5) -> a supply depot on its PSP disc; None otherwise"""
    fb = L.firebase()
    if any(abs(adiff(a, 81.5)) < 1.0 for a in fb['pad_angles']): return None
    c = pol(fb['centre'], 680.0, 81.5); face = brg(c, fb['centre'])
    return dict(c=c, face=face)


def _seg_pt(p, a, b):
    ax, ay = b[0] - a[0], b[1] - a[1]; l2 = ax * ax + ay * ay or 1e-9
    t = max(0.0, min(1.0, ((p[0] - a[0]) * ax + (p[1] - a[1]) * ay) / l2))
    return math.hypot(p[0] - a[0] - ax * t, p[1] - a[1] - ay * t)


TAIL_CLEAR = 24.0                   # (SP3 review) the parked tail rotor (and the boom end) from the palisade line: post r ~10 + margin


def tail_conflicts():
    """(SP3 review, 22 Dec) the wall line keeps every pad's MAIN rotor out (the scallop), but not the parked airframe's tail: the Mi-8's
    tail rotor is 513 u aft of the hub and 139 u long (hip_tail bounds), so it reaches 578 u from the hub, past the 540 scallop. The
    script traces only the main rotor disc, so nothing breaks in play, but the parked tail rotor stands in the palisade on the parked
    heading (camp() pad_yaw). -> warnings ([] when clear). The fix is a layout one (pad_yaw 180 for the T camp: both tails point away
    from the camp, measured clear), not a wall one: rocket pit 2's berm foot is 8 u from the pad-1 tail tip, no room for a wall between."""
    try:
        import mv_models as M
        h = M.pick('hip', place=True); th = h['tail_hub']; lo, hi = M.bounds_table()['models/mv/ext/hip/hip_tail.vmdl']
    except Exception:
        th, lo, hi = (-513.2, 22.21, 157.27), (-64.6, 0, 0), (73.6, 0, 0)
    cp = L.camp(); a = math.radians(cp['pad_yaw']); ca, sa = math.cos(a), math.sin(a)
    pl = t_plan(); out = []
    for k, p in enumerate(cp['pads']):
        ends = []
        for dx in (lo[0], hi[0]):
            lx, ly = th[0] + dx, th[1]; ends.append((p[0] + ca * lx - sa * ly, p[1] + sa * lx + ca * ly))
        d = min(_seg_pt(q, ends[0], ends[1]) for r in pl['run_pts'] for q in r)
        if d < TAIL_CLEAR:
            out.append('T pad %d (%.0f, %.0f): the parked tail rotor is %.0f u from the palisade line (pad_yaw %.0f; < %.0f: it stands in the posts)' % (k + 1, p[0], p[1], d, cp['pad_yaw'], TAIL_CLEAR))
    return out


def pit_conflicts():
    """(SP3 review) the T wall section against the camp's pits (berm arcs as camp() builds them: rocket pits r pit_r + 26, foot 28;
    AA pits r 112, foot 24): the inner clip (-36) / revetment (-26) / posts (0) inside a berm's foot circle. -> warnings"""
    cp = L.camp(); pl = t_plan(); out = []
    pits = [('rocket pit %d' % (i + 1), p, cp['pit_r'] + 26.0, 28.0) for i, p in enumerate(cp['rockets'])]      # (playtest 9b: no AA pits any more: the DShKs stand at ports, t_ports())
    for nm, p, r, hb in pits:
        for off, what in ((0.0, 'posts'), (-26.0, 'inner revetment'), (-36.0, 'inner clip')):
            d = min(math.dist(p, q) for run in pl['run_pts'] for q in _offset_line(run, off))
            if d < r + hb: out.append('%s: the %s come to %.0f u of its centre (berm foot r %.0f%s)' % (nm, what, d, r + hb, ', INSIDE its floor' if d < r - hb else ''))
    return out


def _offset_line(pts, d):
    out = []
    for i in range(len(pts)):
        a = pts[max(i - 1, 0)]; b = pts[min(i + 1, len(pts) - 1)]; tx, ty = b[0] - a[0], b[1] - a[1]; l = math.hypot(tx, ty) or 1.0
        out.append((pts[i][0] + ty / l * d, pts[i][1] - tx / l * d))
    return out


# ---------------------------------------------------------------- probe
def ground(pts):
    P = np.asarray(pts, float)
    return L.height(P[:, 0], P[:, 1])


def summary():
    pl = t_plan(); out = []
    fb = L.firebase(); cp = L.camp()
    out.append('T wall: line %.0f u, %d runs %.0f u of wall, %d gates: %s' % (pl['length'], len(pl['runs']), sum(b - a for a, b in pl['runs']), len(pl['gates']),
               ', '.join('%s %.1f deg (%s%s)' % (g['name'], g['brg'], g['kind'], ', pad %d' % g['pad'] if g.get('pad') else '') for g in pl['gates'])))
    out.append('  cuts: ' + ', '.join('%s %.0f-%.0f' % (w, a, b) for a, b, w in pl['cuts']))
    allp = [q for r in pl['run_pts'] for q in r]; g_ = ground(allp)
    tops = np.maximum(T_TOP, g_ + BERM_H + PAL_MIN)
    out.append('  ground along the wall %.0f..%.0f; palisade top %.0f..%.0f (T_TOP %.0f); palisade over the crest %.0f..%.0f' % (
        g_.min(), g_.max(), tops.min(), tops.max(), T_TOP, (tops - g_ - BERM_H).min(), (tops - g_ - BERM_H).max()))
    for k, (hx, hy, Rs, pad) in enumerate(t_scallops()):
        d = min(math.dist((hx, hy), q) for q in allp)
        out.append('  pad %d (%.0f, %.0f): scallop R %.0f, nearest wall point %.0f u from the hub (rotor keep-out %.0f)' % (k + 1, pad[0], pad[1], Rs, d, Rs - SCALLOP_ADD))
    ring = t_ring()
    for nm, p in [('rocket pit %d' % (i + 1), q) for i, q in enumerate(cp['rockets'])] + [('AA pit %d' % (i + 1), q) for i, q in enumerate(cp['aa'])] + \
                 [('tunnel', cp['tunnel']), ('ammo', cp['ammo']), ('fdc', cp['fdc']), ('ring', ring)]:
        d = min(math.dist(p, q) for q in allp)
        out.append('  %-12s %.0f u from the wall' % (nm, d))
    cpw = t_cp()
    if cpw:
        for k, v in cpw.items():
            if k in ('yaw', 'net_scale', 'blast_legs'): continue
            for q in (v if isinstance(v, list) else [v]):
                out.append('  CP %-8s at (%.0f, %.0f): %.0f u from the wall, r %.0f' % (k, q[0], q[1], min(math.dist(q, w) for w in allp), math.dist(q, T_C)))
        cpl = [q for q in allp if CP_ARC[0] - 1 <= brg(T_C, q) <= CP_ARC[1] + 1]
        if cpl: out.append('  CP wall ground %.0f..%.0f (T_Z %.0f: plan moves a leg in when > 40 under)' % (ground(cpl).min(), ground(cpl).max(), T_Z))
    for g in pl['gates']:
        tr = g['traverse']; dr = min(math.dist(ring, q) for q in tr)
        out.append('  %s at (%.0f, %.0f) brg %.1f: traverse %.0f u long %.0f inside, %.0f u from the ring centre' % (g['name'], g['p'][0], g['p'][1], g['brg'], math.dist(*tr), math.dist(g['p'], ((tr[0][0] + tr[1][0]) / 2, (tr[0][1] + tr[1][1]) / 2)), dr))
    for w_ in tail_conflicts() + pit_conflicts(): out.append('  WARN ' + w_)
    sc = t_screen()
    out.append('T screen: %d segments, openings %s; gate cones %s' % (len(sc['segs']), ', '.join('%.0f' % o for o in sc['openings']), ', '.join('%s %.0f-%.0f' % (n, a, b) for a, b, n in sc['cones'])))
    # CT
    c = fb['centre']
    rv = [q for a_ in ct_rev_arcs() for q in ct_rev_points(arc=a_) if q]
    out.append('CT-R: %d samples, r %.0f..%.0f; min distance inner face to a pad %.0f (pad_clear %.0f)' % (
        len(rv), min(q[1] for q in rv), max(q[1] for q in rv), min(math.dist((q[2], q[3]), p) - REV_T / 2 for q in rv for p in fb['pads']), fb['pad_clear']))
    gw = ct_gate_wall()
    out.append('CT-G: (%.0f, %.0f) -> (%.0f, %.0f), %.0f u; pit 1 %.0f u, quad .50 %.0f u, bunker 146 %.0f u (centres)' % (
        gw[0][0], gw[0][1], gw[1][0], gw[1][1], math.dist(*gw), min(math.dist(fb['guns'][0], q) for q in gw), min(math.dist(fb['quad50'], q) for q in gw),
        min(math.dist(fb['bunkers'][1], q) for q in gw)))
    out.append('CT-W arcs: ' + ', '.join('%.1f-%.1f' % a for a in ct_wire_arcs()))
    cs = ct_screen()
    out.append('CT screen: %d segments, openings %s' % (len(cs['segs']), ', '.join('%.0f' % o for o in cs['openings'])))
    out.append('CT depot: %s' % ct_depot())
    return '\n'.join(out)


def _runs(pts):
    out = [[]]
    for q in pts:
        if q is None:
            if out[-1]: out.append([])
        else: out[-1].append([q[2], q[3]])
    return [r for r in out if len(r) > 1]


def export():
    pl = t_plan()
    return dict(t=dict(top=T_TOP, runs=[[list(map(float, q)) for q in r] for r in pl['run_pts']],
                       gates=[dict(name=g['name'], p=list(g['p']), brg=g['brg'], w=g['w'], kind=g['kind'], traverse=[list(q) for q in g['traverse']]) for g in pl['gates']],
                       screen=[[list(a), list(b), k] for a, b, k in t_screen()['segs']], net=t_net(), covered=[[list(a), list(b)] for a, b in t_covered()]),
                ct=dict(wire=dict(r0=WIRE_R0, r1=WIRE_R1, arcs=ct_wire_arcs()), rev=[r_ for a_ in ct_rev_arcs() for r_ in _runs(ct_rev_points(arc=a_))],
                        gate_wall=[list(q) for q in ct_gate_wall()], screen=[[list(a), list(b), k] for a, b, k in ct_screen()['segs']], depot=ct_depot()))


if __name__ == '__main__':
    if '--json' in sys.argv:
        json.dump(export(), open(sys.argv[sys.argv.index('--json') + 1], 'w'), indent=1)
    print(summary())
