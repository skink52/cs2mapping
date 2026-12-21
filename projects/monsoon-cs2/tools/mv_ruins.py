"""mg_monsoon overhaul 6 track W2: ruins that break sightlines, close the foot area and give cover (docs/OVERHAUL_6.md W2).

Playtest 7 (skink52): "performance is still lacking" (large boulders and more stone walls to interrupt vis), "shrink the foot-playable
area, preferably with rubble and destroyed walls", "a distinct lack of cover ... particularly in the open sections, so sniper will
probably be op". One job: the same ruined walls, rubble and boulders block vis, cut the sniper lanes and give cover.

Every blocking piece is a WORLD MESH (closed boxes / a karst sheet through mv_places.World.shape or mv_terrain.karst_mesh): only world
geometry feeds CS2's vis (cs2-gotchas 212 / 215; prop_static never occludes). The hr_aztec kit (mv_khmer.KIT) dresses them as prop_static
(rubble corners, collapsed edges and piles, loose rubble, fallen stones, ferns), the same pieces the ring and the B court use.

  foot_line(W)   layout.FOOT's inner edges (layout.foot_lines): collapsed wall sections (ruin_wall, 230-380 u) alternating with rubble
                 mounds (rubble_mound, 130-190 u, too steep to climb), and one player clip wall behind them (on the band side, never on
                 them) from under the ground to 560 u over it. The freed band behind is cleared by mv_places.World.ring_keep.
  breakers(W)    BREAKERS: sightline breakers chosen on check_play's own line-of-sight grid (out/ov6/w2/sight/pick.py: greedy, each
                 closes the most flag / base spawn lanes over 2,500 u that are still open): ruined wall sections 300 u x 440 u and
                 karst boulders (mv_terrain.karst_mesh at boulder size, the towers' own mesh, peaked, rock / moss blend) 340 u.
  cover(W)       COVER: low stone cover (two-course ashlar stubs 60-76 u, fallen lintels 50 u, a kit rock beside each), placed where
                 check_play 13 measured the walkable ground farther than 256 u from any cover (out/ov6/w2/sight/cover_pick.py).
Every blocker is recorded in W.sites['vis_blockers'] (segments / discs with their lowest top): world_sites.json carries them to the
occlusion proxy (out/ov6/w2/occ) and mv_entities.nonav_boxes (no nav on their tops). Tops are clipped (nobody stands on a ruin).
AI-generated (Claude) for skink52, 19 Dec 2026. Generated and checked offline only (check_play 1-14, check_world, the proxy); not compiled.
W2 review fix pass (20 Dec 2026): walls rebuilt as coursed masonry with a broken profile and flush clips (ruin_wall), overgrown (overgrow:
root curtains, ferns, tall plants, placed after every ruin), the foot line set back / turned per piece and no longer strictly alternating,
breaker 13 moved off a village hut, 57 more cover spots. Generated and checked offline only; not compiled.
"""
import math, zlib
import numpy as np
import layout as L
import mv_terrain as TER
import mv_khmer as K
from mv_khmer import Frame, fbox, face_mats, put, put_ground, WALL, WALL_MOSS, WALL_RUIN, WALL_RUIN_MOSS

P = K.P
import meshedit as ME          # create/ (on sys.path through mv_khmer)
STATS = dict(walls=0, mounds=0, boulders=0, cover=0, cover_skipped=0, clips=0, props=0)

# ---------------------------------------------------------------- data (chosen offline, see the module docstring)
# (kind, x, y, yaw for walls / radius for boulders): out/ov6/w2/sight/picked.json, greedy on the pre-W2 map's sight grid
# (after pass 2: the 1st pick moved from (-2872, -925) to (-3050, -960): its east end stood on flag A's DShK mirror gun spot (-2692, -855),
# which moved 160 u onto a bank edge (check_play 6: its sandbag cover 34 u over a drop))
# (after pass 2: the 10th pick moved from (1548, -823) to (1900, -1000): its clip plugged the B court's east breach (1400, -750), the CT walk
# to flag B +532 u, check_play 1b BB 1.06 -> 1.17; in the code for the next regeneration, not in the W2 map)
# (pass 2: the 4th pick moved from (1563, -2077) to (1900, -2100): it lengthened the CT walk to flag B by 518 u, check_play 1b BB 1.06 -> 1.16)
BREAKERS = [
    ('wall', -3050, -960, 12), ('wall', -3636, -1486, 72), ('wall', -1950, -2293, 52), ('wall', 1900, -2100, 95),
    ('boulder', -997, -1629, 190), ('boulder', -1581, 3061, 190), ('boulder', -3689, -787, 190), ('wall', -1924, 105, 163),
    ('wall', -1461, 2254, 92), ('boulder', 1900, -1000, 190), ('wall', -3195, 529, 12), ('boulder', -4600, -623, 190),
    ('wall', -2281, 747, 172), ('boulder', -1150, 2990, 190),       # (W2 fix pass, review W2-R7) the 14th from (-868, 2919): it took hooch_a (-785, 2769)'s spot (at (-1050, 2990) its keep-out rim still did)
    # east half (the CT hill's views over the valley; the occlusion proxy's top cells), hand-placed and proxy-checked: out/ov6/w2/occ/exp.py EAST
    ('boulder', 2300, -3300, 190), ('boulder', 3000, -500, 190), ('wall', 4300, -700, 0),
    ('boulder', 900, 3000, 190), ('wall', 2400, 3000, 120), ('boulder', 3800, 2300, 190), ('wall', 4200, 1150, 90)]
# (kind, x, y, yaw): out/ov6/w2/sight/cover_pick.py on check_play 13's distance map
COVER = [
    ('stub', -920, 776, 63), ('stub', 2216, 2664, 344), ('lintel', -792, -920, 133), ('stub', -4472, -1528, 92), ('stub', 712, -3736, 197),
    ('stub', 4296, 712, 265), ('stub', -3224, 1032, 353), ('stub', -856, -3736, 116), ('lintel', -1880, -1592, 269), ('stub', 4168, 104, 239),
    ('lintel', 3976, -1400, 199), ('lintel', -2776, -184, 11), ('stub', 1832, -88, 133), ('lintel', 4392, -408, 247), ('stub', 4648, -1688, 242),
    ('lintel', -984, -504, 121), ('stub', 3272, -1656, 191), ('stub', -536, 424, 52), ('stub', 584, -3032, 196), ('stub', 1960, 2216, 10),
    ('stub', 3272, -984, 218), ('lintel', -1880, -1240, 291), ('lintel', 1960, -2136, 279), ('stub', -2584, -3736, 188), ('lintel', 424, 3592, 338),
    ('stub', -696, 1000, 46), ('lintel', -3352, -2200, 140), ('stub', 1544, 3048, 299), ('lintel', 2280, -888, 164), ('stub', 2536, -2456, 268),
    ('stub', -376, -1080, 187), ('stub', -2552, 3336, 66), ('stub', -3320, 1544, 111), ('lintel', -1912, -632, 317), ('lintel', 1288, 2088, 254),
    ('stub', -2424, -184, 344), ('lintel', -4120, -504, 34), ('stub', -4984, -504, 51), ('lintel', -3512, -88, 25), ('stub', -1464, -1816, 273),
    ('stub', 200, -3832, 174), ('lintel', 2216, -24, 195), ('stub', 968, -88, 244), ('lintel', 1192, -2296, 260), ('lintel', 2952, 40, 241),
    ('stub', -3256, -1624, 87), ('stub', 1384, -3928, 204), ('stub', 3816, -792, 247), ('lintel', -984, 328, 79), ('stub', 4392, 1000, 273),
    ('stub', 4232, -1496, 207), ('lintel', 3592, -1560, 210), ('stub', -4152, 1608, 19), ('lintel', -664, -184, 113), ('stub', 584, 40, 225),
    ('stub', -3000, 2088, 75), ('stub', 1576, -440, 134), ('stub', -3224, -120, 14), ('stub', 4200, 1576, 294), ('stub', 936, 552, 274),
    ('stub', -4312, 104, 22), ('lintel', -2488, -952, 6), ('lintel', -3352, -664, 61), ('lintel', 3880, 136, 227), ('lintel', -440, 3368, 5),
    ('stub', 3912, 744, 255), ('stub', -728, -664, 119), ('stub', 2120, 3528, 306), ('lintel', 2312, 2952, 337),
    # (W2 fix pass, review W2-R6) 40 more where the W2 map still had walkable ground over 256 u from any cover (flags max 323 u, banks 276,
    # fields 400; check_play 13's own distance map of that map): out/ov6/w2fix/cover_pick2.py
    ('lintel', -2104, 1160, 175), ('stub', -3048, 3560, 196), ('stub', -2424, 3368, 25), ('lintel', 1520, -2248, 67),
    ('stub', -3288, 1528, 211), ('stub', -1864, 1096, 103), ('lintel', 2536, -2488, 348), ('stub', 1296, -2296, 185),
    ('stub', -4024, 1528, 23), ('lintel', -3688, 2360, 72), ('stub', -3008, -680, 345), ('stub', 576, -3304, 42),
    ('lintel', -3176, 3736, 218), ('stub', -2760, 3496, 167), ('stub', -4744, 2072, 68), ('lintel', 584, -3000, 0),
    ('stub', -1752, 904, 75), ('stub', 1512, -2624, 311), ('lintel', -4136, -1448, 250), ('stub', 1096, -3736, 6),
    ('stub', 3512, 2712, 275), ('lintel', -1032, 1144, 44), ('stub', 2536, 2408, 191), ('stub', -4344, -1880, 325),
    ('lintel', -3304, 2168, 312), ('stub', 2616, -2344, 152), ('stub', -2648, 472, 183), ('lintel', -2832, 2648, 112),
    ('stub', 664, 1240, 251), ('stub', -5048, 2824, 189), ('lintel', -3424, 1472, 290), ('stub', 2384, -136, 312),
    ('stub', -1736, 680, 201), ('lintel', 1064, -1184, 38), ('stub', 1704, 3264, 260), ('stub', 1600, 2248, 137),
    ('lintel', -1000, -1160, 343), ('stub', 2936, -1848, 195), ('stub', 4568, 584, 72), ('lintel', -616, -3592, 339),
    # (W2 fix pass 2) 17 more from the fix-pass map's own distance map (out/ov6/w2fix/cover3_new.json: picks over 150 u from any above)
    ('stub', 4552, 1464, 211), ('lintel', -2192, -3848, 348), ('stub', -2128, -152, 167), ('stub', 3880, 1384, 75),
    ('stub', -4776, 2840, 311), ('lintel', 2632, -824, 250), ('stub', 3664, 152, 6), ('stub', 1920, 2520, 275),
    ('lintel', -3120, 1144, 44), ('stub', 664, -1160, 191), ('stub', 928, -3400, 325), ('lintel', 1096, -680, 312),
    ('stub', 1848, -1464, 152), ('stub', -2960, 856, 183), ('lintel', -4760, 56, 112), ('stub', -2120, 3384, 251),
    ('stub', -3432, 808, 189),
    # (overhaul 6 integration) flag B's capture ring moved 184 u south with the bridge: check_play 13's flags zone had its widest
    # cover-free disc (321 u) at (520, -600), on the south-east bank beside the new ring
    ('stub', 520, -600, 40)]
# overhaul 6 integration (critic C2): the occlusion proxy's three eyes on the CT firebase hill (3000, -2300) 5.00 M, (3900, -1400) 4.77,
# (3900, -2300) 4.68 (target 4.5) looked over the hill's north and west shoulders at the whole valley (sectors N / NW / W: 2.9-3.2 M of
# it past 2,500 u). Four limestone outcrops (the karst boulder mesh, taller: 620-700 u) on those shoulders below the perimeter, off the
# roads, the gully, the cover spots and the line of CT's walking route to D (nav corridor 2, x 2664: the two west ones keep 244 / 343
# u from it, so the route keeps 150+ u of open slope beside them; check_play 1b measures it). Picked on the end-check proxy
# (out/ov6/integ/occ/greedy_ct.py, exp_ct.py case x_a700): hill eyes 4.29 / 4.12 / 4.20 M, grid max 4.99 -> 4.29, avg 3.40 -> 3.30
# (simulated). (x, y, radius, height)
CT_OUTCROPS = L.CT_OUTCROPS      # (final fix) the list lives in layout.py now: export() puts them in the script's AI height grid + 'outcrops'
WALL_H, WALL_L, BOULDER_R, BOULDER_H = 330.0, 440.0, 190.0, 380.0     # a wall's middle modules stand >= 0.78 H = 257 u over their own ground


def gmin_line(F, t0, t1, s):
    return float(K.gline(F, t0, t1, s).min())


def gmax_line(F, t0, t1, s):
    return float(K.gline(F, t0, t1, s).max())


def _blk(W, rec):
    W.sites.setdefault('vis_blockers', []).append(rec)


def _paint_moss(zb, rise=60.0):
    return lambda q: max(0.0, min(1.0, 1.0 - (q[2] - zb - 16.0) / rise))


# ---------------------------------------------------------------- a collapsed wall section
def _wall_rng(name):
    """(W2 fix pass) each wall section draws from its own stream, so how a wall is built never moves the line's pieces or the breakers"""
    return np.random.RandomState(zlib.crc32(name.encode()) % (2 ** 31))


def ruin_wall(W, a, b, H, rng, name, T=72.0, clip=True, dress=True, light=False):
    """a ruined laterite / sandstone wall a -> b, H over its ground, built as masonry (W2 fix pass, review W2-R4: the W2 walls were a row
    of upright boxes with flat tops, which read as a second palisade): a stepped, chamfered footing; horizontal courses 30-46 u high of
    ashlar blocks 40-96 u long, joints staggered course to course, each course set back 0-1.5 u more than the one under it (a batter) and
    each block 0-2 u in or out; the height follows a broken profile (stepped ends falling to 0.42 H course by course, a surviving taller
    pier, on most sections a V-shaped breach), so the silhouette is a ragged stair, not a line. Tops of broken blocks are chamfered.
    The middle (0.12-0.88 of the length) stays >= 0.72 H (foot walls) / 0.84 H (breakers: >= 257 u at H 330) for vis.
    Player clip: over the wall's own footprint only (flush, 2 u proud of the widest course) from 96 u up, so nobody stands on a course
    top and nothing invisible stands in front of the stone (review W2-R9: the W2 clip stood 24 u proud of both faces).
    -> the lowest top of the middle (the vis blocker top)."""
    rng = _wall_rng(name)
    a = np.asarray(a, float); b = np.asarray(b, float); l_ = float(np.linalg.norm(b - a)); u = (b - a) / l_; n = np.array([-u[1], u[0]])
    F = Frame(a, u, n); h = T / 2
    g_lo = min(gmin_line(F, -16, l_ + 16, s) for s in (-h - 16, 0.0, h + 16)); g_hi = max(gmax_line(F, 0, l_, s) for s in (-h, 0.0, h))
    zb = g_lo - 24.0              # (pass 2) 24 u under the lowest ground (was WALL_FOOT 64: over the T village gallery it became its roof)
    M4 = (WALL_RUIN_MOSS,) * 4
    sh = [face_mats(fbox(F, -16.0, l_ + 16.0, -h - 16.0, h + 16.0, zb, g_lo + 26.0, WALL_RUIN_MOSS, top=(6.0, 6.0)), F, *M4),
          face_mats(fbox(F, -7.0, l_ + 7.0, -h - 7.0, h + 7.0, g_lo + 18.0, g_lo + 50.0, WALL_RUIN_MOSS, top=(2.5, 2.5)), F, *M4)]
    # the broken profile, as a share of H over the ground under each point
    breaker = not light
    notch = None
    if l_ > 300.0 and rng.uniform() < (0.5 if breaker else 0.65):
        notch = (float(rng.uniform(0.3, 0.7)), float(rng.uniform(0.06, 0.11)), float(rng.uniform(0.85, 0.9) if breaker else rng.uniform(0.72, 0.8)))
    pier = (float(rng.uniform(0.2, 0.8)), float(rng.uniform(0.08, 0.16)))
    base = 0.93 if breaker else 0.88
    wob = rng.uniform(0, 2 * math.pi, 3)
    def env(t):
        f = t / l_; e = min(f, 1.0 - f) if l_ > 300.0 else (0.12 if 0.0 < f < 1.0 else 0.0)
        v = base + 0.04 * math.sin(7.0 * f + wob[0]) + 0.03 * math.sin(17.0 * f + wob[1])
        if abs(f - pier[0]) < pier[1]: v = max(v, 1.0 - 0.02 * math.sin(23.0 * f + wob[2]))
        if notch and abs(f - notch[0]) < notch[1]: v = min(v, notch[2] + (base - notch[2]) * abs(f - notch[0]) / notch[1])
        if e < 0.12: v = min(v, 0.42 + (v - 0.42) * e / 0.12)
        return v
    ts = np.arange(0.0, l_ + 0.1, 8.0)
    gt = np.array([gmax_line(F, max(0.0, t - 8.0), min(l_, t + 8.0), 0.0) for t in ts])
    reach = gt + H * np.array([env(t) for t in ts])                  # how high the stone still stands over each t
    z = g_lo + 50.0 - float(rng.uniform(8.0, 20.0)); c = 0; col_top = np.full(len(ts), g_lo + 50.0); hh_max = h - 9.0
    while z < reach.max() - 12.0:
        ch = float(rng.uniform(30.0, 46.0)); z1 = z + ch
        rec = min(9.0, 1.5 * c)                                          # the batter
        ok = reach >= z + 0.55 * ch
        i = 0
        while i < len(ts):                                               # each run of t where this course still stands
            if not ok[i]: i += 1; continue
            j = i
            while j + 1 < len(ts) and ok[j + 1]: j += 1
            t0, t1 = ts[i] - (4.0 if i == 0 else 0.0), ts[j] + (4.0 if j == len(ts) - 1 else 0.0)
            if t1 - t0 >= 24.0:
                tb = t0; first = True
                while tb < t1 - 1.0:
                    m = float(rng.uniform(40.0, 96.0)) * (float(rng.uniform(0.35, 0.8)) if first and c % 2 else 1.0)    # staggered joints
                    first = False
                    m = min(m, t1 - tb)
                    if t1 - tb - m < 20.0: m = t1 - tb
                    k0, k1 = int(tb / 8.0), min(len(ts) - 1, int((tb + m) / 8.0))
                    top_ = float(reach[k0:k1 + 1].min()) if k1 >= k0 else z1
                    zt = min(z1, top_) + float(rng.uniform(-3.0, 3.0)) if top_ < z1 + 6.0 else z1 + float(rng.uniform(-1.0, 1.0))
                    # (overhaul 6 integration, check_world 15: 27 of the 44 pairs) a block topping out 0-3 u over z1 ran its faces into
                    # the next course's (within 0.5 u of the same plane: the batter and the +-1 u jitter): no block above its course
                    # line, and a whole course block ends at it exactly (the draws are kept, so nothing else moves)
                    zt = min(zt, z1) if top_ < z1 + 6.0 else z1
                    if zt > z + 14.0:
                        hh = h - rec + float(rng.uniform(-1.0, 1.0)); ds = float(rng.uniform(-1.0, 1.0))
                        broken = top_ < z1 + 30.0
                        sh.append(face_mats(fbox(F, tb, tb + m, -hh + ds, hh + ds, z if c else zb + 1.0, zt, WALL_MOSS,
                                                 top=(float(rng.uniform(2, 9)), float(rng.uniform(2, 7))) if broken else None), F, WALL_MOSS, WALL_MOSS, WALL_RUIN, WALL_MOSS))
                        q0, q1 = max(0, int(math.ceil(tb / 8.0))), min(len(ts) - 1, int((tb + m) / 8.0))
                        col_top[q0:q1 + 1] = np.maximum(col_top[q0:q1 + 1], zt)
                        if zt > g_lo + 96.0: hh_max = max(hh_max, hh + abs(ds))
                    tb += m
            i = j + 1
        z = z1; c += 1
    K.add_mesh(W, sh, paint=_paint_moss(g_lo))
    K.reg_box(W, F, -16.0, l_ + 16.0, -h - 16.0, h + 16.0, zb, g_hi + H + 20.0, name)
    if clip:
        K.add_clip(W, fbox(F, -4.0, l_ + 4.0, -hh_max - 2.0, hh_max + 2.0, g_lo + 96.0, float(col_top.max()) + 140.0, TER.CLIP)); STATS['clips'] += 1
    mid = (ts >= 0.12 * l_) & (ts <= 0.88 * l_)
    top = float(col_top[mid].min()) if mid.any() else float(col_top.max())
    hmin = float((col_top - gt)[mid].min()) if mid.any() else float((col_top - gt).min())
    _blk(W, dict(kind='seg', a=[float(a[0]), float(a[1])], b=[float(b[0]), float(b[1])], hw=h, top=round(top, 1), h_min=round(hmin, 1), name=name))
    STATS['walls'] += 1
    if dress:
        dress_wall(W, F, l_, h, H, rng, light=light)
        overgrow(W, F, l_, h, ts, col_top, rng, sides=(1,) if light else (-1, 1))
    return top


def _pg(W, key, x, y, *a, **kw):
    """put_ground, except in the paddies (their dike bamboo is placed later, unchecked: W2 pass 1 had a pile in a clump)"""
    if bool(L.in_paddies(x, y)): return None
    # (after pass 2) nor inside a base plateau: its sandbags and wire are placed later, unchecked (a pile in the firebase sandbags, check_world 3)
    if math.hypot(x - L.CT_BASE[0], y - L.CT_BASE[1]) < L.CT_PLATEAU_R + 40.0 or math.hypot(x - L.T_BASE[0], y - L.T_BASE[1]) < L.T_PLATEAU_R + 40.0: return None
    if float(L.slope(x, y)) > 22.0: return None             # (pass 2) on steeper ground the lowest-corner fit leaves a corner over a drop (check_play 6)
    return put_ground(W, key, x, y, *a, **kw)


def dress_wall(W, F, l_, h, H, rng, light=False):
    """the kit at a ruin: rubble corners on both ends (breakers only: 8-10 k triangles each), collapsed piles, fallen stones and ferns
    along both feet; collapsed edges and loose rubble (4-5 k each) on the breakers only. The foot line's 47 walls take the light set
    (piles 1.4 k, stones 0.3 k) so the line costs little where it is seen end-on. Piles fade at 2,500 u, stones and ferns at 1,500"""
    for side, te in ((1, 0.0), (-1, l_)):
        g = gmax_line(F, te, te + side * 80.0, 0.0)
        if not light:
            pj = F.w(te + side * 18.0, 0.0)
            # (overhaul 6 integration: its foot 4 u under the LOWEST ground round the wall end (+-110 u along, the wall's width + 20
            # across) and at least 18 u under the highest (was 6): the one at (1917, -1922) rested 0.79 of its down faces on stone /
            # ground at 6 and at 10 u (check_world 12's rule is 0.80); 8 u lower it measures 0.996 (out/ov6/integ/sup_try.py))
            gc_ = min(g - 18.0, min(gmin_line(F, te - 110.0, te + 110.0, s_) for s_ in (-h - 20.0, 0.0, h + 20.0)) - 4.0)
            put(W, 'rubble_corner_01' if side > 0 else 'rubble_corner_02', (pj[0], pj[1], gc_), F.yaw_u() + (0 if side > 0 else 180.0),
                scale=(1.0, 2 * h / 100.0 + 0.2, (H * 0.5 + 20.0) / 263.0), solid='6', skin='moss_wet', fade=5000); STATS['props'] += 1
        pe = F.w(te - side * 70.0, (1 if light else rng.choice([-1, 1])) * (h + 40.0))
        _pg(W, 'collapsed_pile', pe[0], pe[1], F.yaw_u() + rng.uniform(-40, 40), scale=rng.uniform(1.0, 1.4), skin='moss_wet', sink=4.0, fade=2500)
    for sd in ((1,) if light else (-1, 1)):                 # the foot line: the play side only (frame n points into the foot area)
        n_ = max(1, int(l_ / (220.0 if light else 140.0)))
        for j in range(n_):
            tt = (j + rng.uniform(0.2, 0.8)) * l_ / n_
            r_ = rng.uniform()
            if not light and r_ < 0.2:
                p = F.w(tt, sd * (h + rng.uniform(46, 80)))
                _pg(W, 'collapsed_edge', p[0], p[1], F.yaw_n(sd) + rng.uniform(-25, 25), scale=rng.uniform(0.8, 1.1), skin='moss_wet', sink=6.0, fade=2500)
            elif not light and r_ < 0.35:
                p = F.w(tt, sd * (h + rng.uniform(50, 90)))
                _pg(W, 'rubble_loose', p[0], p[1], rng.uniform(0, 360), scale=rng.uniform(0.8, 1.2), skin='moss_wet', sink=3.0, fade=2500)
            elif r_ < 0.55:
                p = F.w(tt, sd * (h + rng.uniform(40, 90)))
                _pg(W, 'collapsed_pile', p[0], p[1], F.yaw_n(sd) + rng.uniform(-40, 40), scale=rng.uniform(0.9, 1.3), skin='moss_wet', sink=4.0, fade=2500)
            else:
                p = F.w(tt, sd * (h + rng.uniform(40, 160)))
                _pg(W, K.ROCKS[rng.randint(len(K.ROCKS))], p[0], p[1], rng.uniform(0, 360), scale=rng.uniform(1.3, 2.2),
                           pitch=rng.uniform(-20, 20), roll=rng.uniform(-20, 20), fade=1500, skin='moss_wet', sink=3.0)
            if rng.uniform() < 0.5:
                p = F.w(tt + rng.uniform(-40, 40), sd * (h + rng.uniform(20, 60)))
                _pg(W, K.FERNS[rng.randint(len(K.FERNS))], p[0], p[1], F.yaw_n(sd) + rng.uniform(-30, 30), scale=rng.uniform(1.2, 1.8), solid='0', fade=1500)


_VEG_Q = []        # (W2 fix pass) plants wait until every ruin and its kit rocks are placed (pass 1 of the fix: a fern stood in a rock the
_DEFER = [False]   # next section put down after it, check_play 6); build_lines flushes the queue


def _veg(W, m, x, y, yaw, scale, sink=3.0):
    """(W2 fix pass) a walk-through plant at a ruin's foot, by the jungle's own understorey rules (not in paddies, a base plateau, water
    or on steep ground; skipped where anything solid is recorded)"""
    if _DEFER[0]: _VEG_Q.append((m, x, y, yaw, scale, sink)); return None
    if bool(L.in_paddies(x, y)) or float(L.slope(x, y)) > 30.0 or float(L.height(x, y)) < L.WATER_Z + 14.0: return None
    if math.hypot(x - L.CT_BASE[0], y - L.CT_BASE[1]) < L.CT_PLATEAU_R + 40.0 or math.hypot(x - L.T_BASE[0], y - L.T_BASE[1]) < L.T_PLATEAU_R + 40.0: return None
    if hasattr(W, 'free') and not W.free(float(x), float(y), 10.0): return None
    kw = {} if 'fern' in m else dict(fademindist='3000', fademaxdist='3600')      # tall plants: gone past 3,600 u (the long views)
    e = W.prop(None, float(x), float(y), float(L.height(x, y)) - sink, yaw, stock=m, solid='0', reg=False, scale=scale, **kw)
    if e is not None: STATS['veg'] = STATS.get('veg', 0) + 1
    return e


def overgrow(W, F, l_, h, ts, col_top, rng, sides=(1,)):
    """(W2 fix pass, reviews W2-R3 / R4) the jungle taking a ruin back: root curtains (hr_aztec roots_edge, 16-24 triangles, made to hang
    over an edge) draped over the top courses, a root bundle over a pier, tall tropical plants, ferns and bushes along its foot. It also
    gives back the understorey the ruins displaced (W2 lost about 360 plants inside the foot area)."""
    import mv_stock as S
    import mv_models as M
    bush = M.static('bush') if hasattr(M, 'static') else None
    bush = bush if bush and M.is_ext(bush) else None
    for sd in sides:
        for j in range(max(1, int(l_ / 120.0))):
            tt = (j + float(rng.uniform(0.15, 0.85))) * l_ / max(1, int(l_ / 120.0))
            k = min(len(ts) - 1, int(tt / 8.0)); zt = float(col_top[k])
            if zt < float(col_top.max()) - 160.0: continue
            pe = F.w(tt, sd * (h + 1.0))
            put(W, K.ROOT_EDGES[rng.randint(len(K.ROOT_EDGES))], (pe[0], pe[1], zt - 3.0), F.yaw_n(sd) - 90.0, scale=float(rng.uniform(1.5, 2.6)), ref=(0.5, 0.0, 1.0))
        if rng.uniform() < 0.6:
            k = int(np.argmax(col_top)); pb = F.w(ts[k] + float(rng.uniform(-30, 30)), sd * (h + 18.0))
            put(W, 'roots_bundle_0%d' % (1 + rng.randint(2)), (pb[0], pb[1], float(col_top[k]) - 26.0), float(rng.uniform(0, 360)), scale=float(rng.uniform(1.8, 2.8)), ref=(0.5, 0.5, 1.0))
        for j in range(max(1, int(l_ / 95.0))):
            tt = float(rng.uniform(-20.0, l_ + 20.0)); r_ = rng.uniform()
            p = F.w(tt, sd * (h + float(rng.uniform(28.0, 110.0))))
            if r_ < 0.2:                          # (fix pass 2: 0.4 -> 0.2, the proxy average)
                _veg(W, (S.TROPICAL_M + S.TROPICAL_L)[rng.randint(4)], p[0], p[1], float(rng.uniform(0, 360)), float(rng.uniform(0.9, 1.4)))
            elif r_ < 0.8:
                if rng.uniform() < 0.5: _veg(W, S.FERNS[rng.randint(len(S.FERNS))], p[0], p[1], float(rng.uniform(0, 360)), float(rng.uniform(1.1, 1.7)), sink=1.5)
                else: _pg(W, K.FERNS[rng.randint(len(K.FERNS))], p[0], p[1], F.yaw_n(sd) + float(rng.uniform(-30, 30)), scale=float(rng.uniform(1.2, 1.8)), solid='0', fade=1500)
            elif bush:
                _veg(W, bush, p[0], p[1], float(rng.uniform(0, 360)), float(rng.uniform(0.9, 1.3)))


# ---------------------------------------------------------------- a rubble mound
def rubble_mound(W, a, b, H, rng, name, half=120.0):
    """a ridge of fallen masonry a -> b: a frustum (top inset to about 30 u each side: 50-60 degree flanks, nobody climbs it) subdivided and
    noised, rock / moss blend painted by height; kit rubble set into its flanks (not solid: the mound is the collision). -> its top"""
    rng = _wall_rng(name)                                     # (W2 fix pass) its own stream, as ruin_wall
    a = np.asarray(a, float); b = np.asarray(b, float); l_ = float(np.linalg.norm(b - a)); u = (b - a) / l_; n = np.array([-u[1], u[0]])
    F = Frame(a, u, n)
    g_lo = min(gmin_line(F, -20, l_ + 20, s) for s in (-half, 0.0, half)); g_hi = max(gmax_line(F, 0, l_, s) for s in (-half * 0.5, 0.0, half * 0.5))
    zb = g_lo - 40.0; zt = g_hi + H
    inset_s = half - 24.0; inset_t = min(l_ * 0.3, 90.0)        # (after pass 2: half 150 -> 120, flanks 53-63 deg: a noised 47-deg face let a player onto one)
    box = fbox(F, -20.0, l_ + 20.0, -half, half, zb, zt, TER.BLEND_ROCK, top=(inset_t, inset_s))
    m = ME.noise(ME.subdivide(box, 2), 7.0, 70.0, int(rng.randint(1, 10 ** 6)))
    W.shape(m, paint=lambda q, zb=zb, zt=zt: max(0.0, min(1.0, 0.85 - 0.7 * (q[2] - zb) / max(zt - zb, 1.0))), smoothing=60.0)
    K.reg_box(W, F, -24.0, l_ + 24.0, -half - 8.0, half + 8.0, zb, zt + 20.0, name)
    # (after pass 3) a player clip over the top: from K3's talus a player stepped onto a mound's 48-u crest, and its steep flanks have no
    # walkable face to step down to (check_play 1 precise flood: STUCK at (-3436, 4245)). Over the crest only: the flanks stay as they are
    K.add_clip(W, fbox(F, -24.0, l_ + 24.0, -half * 0.55, half * 0.55, zt - 70.0, zt + 160.0, TER.CLIP)); STATS['clips'] += 1
    # kit rubble at both feet, on the ground (pass 1 set it into the flanks on the analytic frustum: buried / floating on the noised
    # mesh, check_play 6)
    for sd in (1,):                                         # the play side (the band behind is not walked)
        for j in range(max(1, int(l_ / 180.0))):
            p = F.w(rng.uniform(10, l_ - 10), sd * (half + rng.uniform(16, 70)))
            if rng.uniform() < 0.45:
                _pg(W, 'collapsed_pile', p[0], p[1], F.yaw_n(sd) + rng.uniform(-40, 40), scale=rng.uniform(1.0, 1.4), skin='moss_wet', sink=4.0, fade=2500)
            else:
                _pg(W, K.ROCKS[rng.randint(len(K.ROCKS))], p[0], p[1], rng.uniform(0, 360), scale=rng.uniform(1.4, 2.2), pitch=rng.uniform(-20, 20),
                    fade=1500, skin='moss_wet', sink=3.0)
    _blk(W, dict(kind='seg', a=[float(a[0]), float(a[1])], b=[float(b[0]), float(b[1])], hw=inset_s * 0.5 + 10.0, top=round(zt - 12.0, 1), name=name))
    STATS['mounds'] += 1
    import mv_stock as S                                    # (W2 fix pass) plants at its foot and roots over its crest, as on the walls
    for j in range(max(1, int(l_ / 120.0))):
        p = F.w(float(rng.uniform(0, l_)), half + float(rng.uniform(20.0, 90.0)))
        if rng.uniform() < 0.5: _veg(W, (S.TROPICAL_M + S.TROPICAL_L)[rng.randint(4)], p[0], p[1], float(rng.uniform(0, 360)), float(rng.uniform(0.9, 1.4)))
        else: _veg(W, S.FERNS[rng.randint(len(S.FERNS))], p[0], p[1], float(rng.uniform(0, 360)), float(rng.uniform(1.1, 1.7)), sink=1.5)
    return zt


# ---------------------------------------------------------------- a karst boulder
def karst_boulder(W, x, y, r, H, seed, name):
    """our karst tower's mesh (mv_terrain.karst_mesh: fluted fBm walls, undercut foot, peaked top, rock / moss blend) at boulder size,
    coarser (24 x 10): a limestone outcrop the jungle grew round. A clip cylinder just outside it from 60 u up (no ledge)."""
    kk = TER.karst_mesh(x, y, r, H, seed, False, W.group, n_th=24, n_t=10)
    W.keep_disc(x, y, r * 1.12, z=kk['z0'], name='boulder', h=H + 200.0)
    g = float(K.ground(x, y)[0])
    W.clip(P.cylinder((x, y), r * 1.08, g + 60.0, kk['top'] + 200.0, sides=16, mat=TER.CLIP)); STATS['clips'] += 1
    top = float(min(kk['rim_z']))
    _blk(W, dict(kind='disc', c=[float(x), float(y)], r=round(r * 0.8, 1), top=round(top, 1), name=name))
    STATS['boulders'] += 1
    return kk


def dress_boulder(W, x, y, r, rng):
    dry = lambda px, py: float(L.water_dist(px, py)) > L.RIVER_HW + 40.0 and float(L.height(px, py)) > L.WATER_Z + 14.0   # (W2 fix pass: a rock in the river, check_play 6)
    for j in range(6):
        a = rng.uniform(0, 2 * math.pi); d = r * rng.uniform(1.15, 1.6)
        k_, ya_, sc_, pi_, ro_ = K.ROCKS[rng.randint(len(K.ROCKS))], rng.uniform(0, 360), rng.uniform(1.4, 2.6), rng.uniform(-25, 25), rng.uniform(-25, 25)
        if dry(x + math.cos(a) * d, y + math.sin(a) * d):
            put_ground(W, k_, x + math.cos(a) * d, y + math.sin(a) * d, ya_, scale=sc_, pitch=pi_, roll=ro_, fade=1500, skin='moss_wet', sink=4.0)
    for j in range(4):
        a = rng.uniform(0, 2 * math.pi); d = r * rng.uniform(1.1, 1.3)
        k_, sc_ = K.FERNS[rng.randint(len(K.FERNS))], rng.uniform(1.3, 2.0)
        if dry(x + math.cos(a) * d, y + math.sin(a) * d):
            put_ground(W, k_, x + math.cos(a) * d, y + math.sin(a) * d, math.degrees(a) + 180.0, scale=sc_, solid='0', fade=1500)
    import mv_stock as S                                    # (W2 fix pass) tall plants round its foot (its own stream: the breakers' draws stay)
    rv = np.random.RandomState(int(abs(x) * 7 + abs(y) * 13) % (2 ** 31))
    for j in range(5):
        a = rv.uniform(0, 2 * math.pi); d = r * rv.uniform(1.15, 1.45)
        _veg(W, (S.TROPICAL_M + S.TROPICAL_L)[rv.randint(4)], x + math.cos(a) * d, y + math.sin(a) * d, float(rv.uniform(0, 360)), float(rv.uniform(1.0, 1.5)))


# ---------------------------------------------------------------- the foot line
def foot_line(W, rng):
    """layout.foot_lines(): walls and mounds end to end (karst and water left open: the towers are the bastions), a clip wall behind"""
    n_ = 0
    for i, (a, b) in enumerate(L.foot_lines()):
        a = np.asarray(a, float); b = np.asarray(b, float); l_ = float(np.linalg.norm(b - a)); u = (b - a) / l_
        out_n = np.array([u[1], -u[0]])                                # FOOT is counter-clockwise: the band is on the right
        t = 0.0; k = i; same = 0
        while t < l_ - 30.0:
            wall = k % 2 == 0
            m = float(rng.uniform(300.0, 460.0) if wall else rng.uniform(200.0, 300.0))
            if l_ - t - m < 160.0: m = l_ - t
            p = a + u * t; q = a + u * (t + m); mid = (p + q) / 2
            ts = np.linspace(0, 1, 9); xs = p[0] + (q[0] - p[0]) * ts; ys = p[1] + (q[1] - p[1]) * ts
            ok_ = (L.water_dist(xs, ys) > L.RIVER_HW + 30.0) & (L.karst_dist(xs, ys) > 40.0)
            if not ok_.all() and ok_.any():                 # (pass 2) trim to the clear run (pass 1 dropped the piece: gaps beside K3 / K6)
                tt_ = np.linspace(t, t + m, 33); xx_ = a[0] + u[0] * tt_; yy_ = a[1] + u[1] * tt_
                okk = (L.water_dist(xx_, yy_) > L.RIVER_HW + 30.0) & (L.karst_dist(xx_, yy_) > 40.0)
                best, cur, bs = (0, 0), 0, 0
                for q_, o_ in enumerate(okk):
                    if o_:
                        if cur == 0: bs = q_
                        cur += 1
                        if cur > best[1] - best[0]: best = (bs, bs + cur)
                    else: cur = 0
                if tt_[best[1] - 1] - tt_[best[0]] >= 100.0:
                    p = a + u * tt_[best[0]]; q = a + u * tt_[best[1] - 1]; ok_ = np.ones(1, bool)
            if ok_.all():
                # (W2 fix pass, review W2-R4: from the air the line read as a regular second palisade) each piece set back 0-36 u
                # toward the band and turned up to 4 degrees, its ends run on 14 u so neighbours still overlap on the play side; walls
                # and mounds no longer strictly alternate (below). Its own stream, so the line's lengths and heights stay as drawn
                rj = np.random.RandomState(9001 + 31 * i + int(t)); mid = (p + q) / 2
                ang = math.radians(float(rj.uniform(-4.0, 4.0))); uj = np.array([u[0] * math.cos(ang) - u[1] * math.sin(ang), u[0] * math.sin(ang) + u[1] * math.cos(ang)])
                mid = mid + out_n * float(rj.uniform(0.0, 36.0)); hl = float(np.linalg.norm(q - p)) / 2 + 14.0
                pj, qj = mid - uj * hl, mid + uj * hl
                if wall: ruin_wall(W, pj, qj, float(rng.uniform(260.0, 380.0)), rng, 'foot_wall_%d' % n_, light=True)
                else: rubble_mound(W, pj, qj, float(rng.uniform(130.0, 190.0)), rng, 'foot_mound_%d' % n_)
                n_ += 1
            t += m
            k = k + 1 if np.random.RandomState(7001 + 31 * i + int(t)).uniform() < 0.75 or same >= 1 else k
            same = 0 if (k % 2 == 0) != wall else same + 1
    n_clip = clip_line(W)
    return n_


CLIP_OFF, CLIP_T, CLIP_UP = 170.0, 16.0, 560.0


def clip_offsets(off=CLIP_OFF):
    """the FOOT polygon offset `off` outward, mitred: one vertex per FOOT vertex (the two neighbouring edges' offset lines meet there)"""
    n = len(L.FOOT); out = []
    for i in range(n):
        p0, p1, p2 = (np.asarray(L.FOOT[(i - 1) % n], float), np.asarray(L.FOOT[i], float), np.asarray(L.FOOT[(i + 1) % n], float))
        u0 = (p1 - p0) / np.linalg.norm(p1 - p0); u1 = (p2 - p1) / np.linalg.norm(p2 - p1)
        n0 = np.array([u0[1], -u0[0]]); n1 = np.array([u1[1], -u1[0]])             # outward (FOOT is counter-clockwise)
        m = n0 + n1; c = float(np.dot(m, n0))
        out.append(p1 + m * (off / c if abs(c) > 1e-6 else off))
    return out


def clip_line(W):
    """(pass 2) one player clip wall behind the whole line, on the FOOT polygon offset CLIP_OFF outward with mitred corners, in 256-u
    pieces that follow the ground: pass 1 ran each line's clip on its own with 40-u ends and skipped the pieces inside karst, which left
    up to 140-u gaps at the convex corners and round K6 / K3: check_play 1 found the band behind enterable (19 stuck pockets, 0.47 M u2).
    Through a karst tower or a ring wall a clip piece is harmless (inside solid), so none is skipped."""
    off = clip_offsets(); n = len(L.FOOT); k = 0
    lines = {tuple(map(tuple, (np.asarray(a, float), np.asarray(b, float)))) for a, b in L.foot_lines()}
    for i in range(n):
        a, b = tuple(map(float, L.FOOT[i])), tuple(map(float, L.FOOT[(i + 1) % n]))
        if (a, b) not in lines: continue
        c0, c1 = off[i], off[(i + 1) % n]; l_ = float(np.linalg.norm(c1 - c0)); u = (c1 - c0) / l_; nn = np.array([-u[1], u[0]])
        F = Frame(c0, u, nn)
        for t0 in np.arange(-CLIP_T, l_ + CLIP_T, 256.0):
            t1 = min(t0 + 256.0, l_ + CLIP_T)
            xs = np.linspace(c0[0] + u[0] * t0, c0[0] + u[0] * t1, 6); ys = np.linspace(c0[1] + u[1] * t0, c0[1] + u[1] * t1, 6); g = L.height(xs, ys)
            K.add_clip(W, fbox(F, t0, t1, -CLIP_T / 2, CLIP_T / 2, float(g.min()) - 60.0, float(g.max()) + CLIP_UP, TER.CLIP)); STATS['clips'] += 1; k += 1
    return k


def breakers(W, rng):
    for j, (kind, x, y, a) in enumerate(BREAKERS):
        if kind == 'wall':
            u = (math.cos(math.radians(a)), math.sin(math.radians(a)))
            ruin_wall(W, (x - u[0] * WALL_L / 2, y - u[1] * WALL_L / 2), (x + u[0] * WALL_L / 2, y + u[1] * WALL_L / 2), WALL_H, rng, 'breaker_wall_%d' % j)
        else:
            karst_boulder(W, x, y, a, BOULDER_H, 31 + j, 'breaker_boulder_%d' % j)
            dress_boulder(W, x, y, a, rng)
    rc = np.random.RandomState(6203)                      # (integration) the CT hill outcrops: their own stream, after the breakers
    for j, (x, y, r, H) in enumerate(CT_OUTCROPS):
        karst_boulder(W, x, y, r, H, 61 + j, 'ct_outcrop_%d' % j)
        dress_boulder(W, x, y, r, rc)


# ---------------------------------------------------------------- cover
def _free(W, F, t0, t1, s0, s1, z0, z1):
    c = F.w((t0 + t1) / 2, (s0 + s1) / 2)
    f = dict(c=(float(c[0]), float(c[1])), h=((t1 - t0) / 2, abs(s1 - s0) / 2), a=math.atan2(F.u[1], F.u[0]), z=(z0, z1), model='wall/cover.vmdl')
    return W.PL.hits(f) is None


def cover_piece(W, kind, x, y, yaw, rng, name):
    """low stone cover (>= 56 u over the ground beside it, 30-44 u deep): 'stub' two courses of ashlar, the top one broken; 'lintel' a
    fallen lintel block half sunk. World meshes (a few dozen triangles); a kit rock or fallen stone beside it. Skipped when it would
    touch anything placed before it (huts, trees, keep-outs)."""
    u = np.array([math.cos(math.radians(yaw)), math.sin(math.radians(yaw))]); n = np.array([-u[1], u[0]])
    ln = float(rng.uniform(128.0, 200.0)) if kind == 'stub' else float(rng.uniform(150.0, 200.0))
    a = np.array([x, y]) - u * ln / 2
    F = Frame(a, u, n)
    d = 20.0 if kind == 'stub' else 22.0
    g_lo = min(gmin_line(F, 0, ln, s) for s in (-d - 8, d + 8)); g_hi = max(gmax_line(F, 0, ln, s) for s in (-d, 0.0, d))
    if g_hi - g_lo > 40.0: STATS['cover_skipped'] += 1; return None
    if not _free(W, F, -6.0, ln + 6.0, -d - 6.0, d + 6.0, g_lo - 20.0, g_hi + 90.0): STATS['cover_skipped'] += 1; return None
    # (overhaul 6 final fix, the B-court walls shot: a stub's lowest block showed its cut underside and end on a slope) the footing goes
    # 26 u under the lowest ground along its centre line and both sides, 10 u past either end (was 18 u under the side lines only)
    g_foot = min(g_lo, min(gmin_line(F, -10.0, ln + 10.0, s) for s in (-d - 8, 0.0, d + 8)))
    zb = g_foot - 26.0; sh = []
    if kind == 'stub':
        c1 = g_hi + float(rng.uniform(30.0, 36.0)); t = 0.0
        while t < ln - 1:                                             # bottom course, full length
            m = min(float(rng.uniform(40.0, 66.0)), ln - t)
            if ln - t - m < 24.0: m = ln - t
            ds = float(rng.uniform(-3.0, 3.0)) * 0.4                 # (final fix: +-1.2 u, was +-3: the courses read as stacked boxes)
            sh.append(face_mats(fbox(F, t + 0.5, t + m - 0.5, -d + ds, d + ds, zb, c1 - 1.0 + rng.uniform(-2, 2), WALL_MOSS, top=(1.5, 1.5)), F, WALL_MOSS, WALL_MOSS, WALL_RUIN, WALL_MOSS))
            t += m
        t = float(rng.uniform(0.0, 30.0)); stop = ln - float(rng.uniform(0.0, 50.0)); top = c1
        while t < stop - 20:                                          # top course, broken off
            m = min(float(rng.uniform(40.0, 66.0)), stop - t)
            hz = float(rng.uniform(26.0, 38.0)); ds = float(rng.uniform(-4.0, 4.0)) * 0.5
            sh.append(face_mats(fbox(F, t + 0.5, t + m - 0.5, -d + 2 + ds, d - 2 + ds, c1, c1 + hz, WALL_MOSS, top=(2.0, 2.0)), F, WALL_MOSS, WALL_MOSS, WALL_RUIN, WALL_MOSS))
            top = max(top, c1 + hz); t += m + float(rng.uniform(0.0, 6.0))
    else:
        top = g_hi + float(rng.uniform(48.0, 56.0))
        sh.append(face_mats(fbox(F, 0.0, ln, -d, d, zb, top, WALL_RUIN, top=(3.0, 3.0)), F, WALL_RUIN, WALL_RUIN, WALL_RUIN, WALL_RUIN))
    K.add_mesh(W, sh, paint=_paint_moss(g_lo, 40.0))
    K.reg_box(W, F, -4.0, ln + 4.0, -d - 4.0, d + 4.0, zb, top, name)
    W.sites.setdefault('cover', []).append([round(x, 1), round(y, 1), round(top - g_lo, 1), kind])
    p = F.w(rng.uniform(0, ln), rng.choice([-1, 1]) * (d + rng.uniform(30, 70)))
    k_, ya_, sc_, pi_ = K.ROCKS[rng.randint(len(K.ROCKS))], rng.uniform(0, 360), rng.uniform(1.2, 2.0), rng.uniform(-20, 20)
    # (W2 fix pass) not in the water: a moved cover piece by the river put its rock 9 u under (check_play 6; dropped from that map by patch)
    if float(L.water_dist(p[0], p[1])) > L.RIVER_HW + 30.0 and float(L.height(p[0], p[1])) > L.WATER_Z + 10.0:
        _pg(W, k_, p[0], p[1], ya_, scale=sc_, pitch=pi_, fade=1500, skin='moss_wet', sink=3.0, solid='0')   # (pass 2) not solid: foliage (unregistered) stood in two of them
    STATS['cover'] += 1
    return top


COVER_TRIES = [(0.0, 0.0, 0.0), (0.0, 70.0, 0.0), (0.0, -70.0, 0.0), (0.0, 0.0, 35.0), (0.0, 0.0, -35.0), (90.0, 0.0, 0.0),
               (0.0, 140.0, 0.0), (0.0, -140.0, 0.0), (90.0, 90.0, 0.0), (90.0, -90.0, 0.0),
               (0.0, 210.0, 20.0), (0.0, -210.0, -20.0), (90.0, 180.0, 0.0), (90.0, -180.0, 0.0)]     # (W2 fix pass: 4 more, 23 of 109 were given up)


def _cover_ok(x, y):
    """(after pass 2) a cover spot must be open ground: pass 2's moved tries put three pieces in the river at the west ford (T's way to
    flag A: check_play 9 nav route 4,757 -> 10,490 u). The same rules as the pick (out/ov6/w2/sight/cover_pick.py)"""
    rd, hw = L.road_dist(np.array([x]), np.array([y]))
    if rd[0] - hw[0] < 50.0 or float(L.water_dist(x, y)) < L.RIVER_HW + 60.0 or float(L.slope(x, y)) > 16.0: return False
    if float(L.karst_dist(x, y)) < 120.0 or float(L.foot_dist(x, y)) > -120.0: return False
    if any(math.hypot(x - c[0], y - c[1]) < 170.0 for _, _, c in L.FLAGS): return False
    if any(math.hypot(x - sx, y - sy) < 90.0 for l in 'abcde' for (sx, sy) in L.flag_spawns(l)): return False
    for (fx0, fy0, fx1, fy1) in [((L.FORDS[i][0] - L.FORDS[i][1]), -1e9, (L.FORDS[i][0] + L.FORDS[i][1]), 1e9) for i in range(len(L.FORDS))]:
        if fx0 - 80.0 < x < fx1 + 80.0 and float(L.water_dist(x, y)) < L.BANK_W + 120.0: return False      # the fords and their banks
    return True


def cover(W, rng):
    """each COVER spot: the piece as picked, else (W2 pass 2: 24 of 69 found their spot taken by a tree or a hut in pass 1) turned, or
    moved up to 140 u across / along, before it is given up. Each try draws from its own stream so a skip does not move the others"""
    for j, (kind, x, y, yaw) in enumerate(COVER):
        for k, (dyaw, dn, dyaw2) in enumerate(COVER_TRIES):
            a = math.radians(yaw + dyaw); ox, oy = -math.sin(a) * dn, math.cos(a) * dn
            if not _cover_ok(x + ox, y + oy):
                if k < len(COVER_TRIES) - 1: continue
                STATS['cover_skipped'] += 1; break
            n0 = STATS['cover']
            cover_piece(W, kind, x + ox, y + oy, yaw + dyaw + dyaw2, np.random.RandomState(6203 + 97 * j + k), 'cover_%d' % j)
            if STATS['cover'] > n0:
                if k: STATS['cover_moved'] = STATS.get('cover_moved', 0) + 1
                break
            if k < len(COVER_TRIES) - 1: STATS['cover_skipped'] -= 1


def build_lines(W):
    """the foot line and the breakers: right after the ring (mv_places.walls), so every later prop keeps off them"""
    rng = np.random.RandomState(6201)
    W.B.table.update(K.bounds_table()); W.B.cache.clear()
    _DEFER[0] = True; del _VEG_Q[:]
    n = foot_line(W, rng)
    breakers(W, np.random.RandomState(6202))
    _DEFER[0] = False
    for q in _VEG_Q: _veg(W, *q)
    print('ruins (overhaul 6 W2): foot line %d pieces (%d walls, %d mounds), %d breakers (%d boulders); %d clips, %d kit props so far' % (
        n, STATS['walls'], STATS['mounds'], len(BREAKERS), STATS['boulders'], STATS['clips'], STATS['props']))


def build_cover(W):
    """the cover pass: after the jungle and the zone stakes (it fills the gaps they leave)"""
    cover(W, np.random.RandomState(6203))
    print('ruins (overhaul 6 W2): cover %d placed (%d turned or moved off a taken spot), %d given up (slope or something already there)' % (
        STATS['cover'], STATS.get('cover_moved', 0), STATS['cover_skipped']))
