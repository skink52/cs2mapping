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
                 (round 6 J1) each edge draws from its own stream keyed on its end points; the six corner-cut edges
                 (layout.FOOT_NATURAL) are karst boulders and rubble mounds instead (foot_natural; switches MV_FOOT_SEED_HASH,
                 MV_FOOT_NATURAL, MV_FOOT_BASTION, all default on).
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
import mv_bevel as BV          # overhaul 7 texture / mesh pass: bevelled blocks and noisy moss paint (MV_BEVEL=0: boxes as before)
STATS = dict(walls=0, mounds=0, boulders=0, cover=0, cover_skipped=0, clips=0, props=0)

# ---------------------------------------------------------------- data (chosen offline, see the module docstring)
# (kind, x, y, yaw for walls / radius for boulders): out/ov6/w2/sight/picked.json, greedy on the pre-W2 map's sight grid
# (after pass 2: the 1st pick moved from (-2872, -925) to (-3050, -960): its east end stood on flag A's DShK mirror gun spot (-2692, -855),
# which moved 160 u onto a bank edge (check_play 6: its sandbag cover 34 u over a drop))
# (after pass 2: the 10th pick moved from (1548, -823) to (1900, -1000): its clip plugged the B court's east breach (1400, -750), the CT walk
# to flag B +532 u, check_play 1b BB 1.06 -> 1.17; in the code for the next regeneration, not in the W2 map)
# (playtest 9: the 1st pick moved from (-3050, -960), yaw 12, to (-2990, -880), yaw -5: its west half stood in flag A's north-west rice cell. It now runs along the
# paddies' north bund, 30 u and more outside it: a boundary wall, not a wall somebody planted rice round)
# (pass 2: the 4th pick moved from (1563, -2077) to (1900, -2100): it lengthened the CT walk to flag B by 518 u, check_play 1b BB 1.06 -> 1.16)
BREAKERS = [
    ('wall', -2990, -880, -5), ('wall', -3636, -1486, 72), ('wall', -1950, -2293, 52), ('wall', 1900, -2100, 95),
    ('boulder', -997, -1629, 190), ('boulder', -1581, 3061, 190), ('boulder', -3689, -787, 190), ('wall', -1924, 105, 163),
    ('wall', -1461, 2254, 92), ('boulder', 1900, -1000, 190), ('wall', -3195, 529, 12), ('boulder', -4600, -623, 190),
    ('wall', -2281, 747, 172), ('boulder', -1150, 2990, 190),       # (W2 fix pass, review W2-R7) the 14th from (-868, 2919): it took hooch_a (-785, 2769)'s spot (at (-1050, 2990) its keep-out rim still did)
    # east half (the CT hill's views over the valley; the occlusion proxy's top cells), hand-placed and proxy-checked: out/ov6/w2/occ/exp.py EAST
    ('boulder', 2300, -3300, 190), ('boulder', 3000, -500, 190), ('wall', 4300, -700, 0),
    ('boulder', 900, 3000, 190), ('wall', 2400, 3000, 120), ('boulder', 3800, 2300, 190), ('wall', 4200, 1150, 90)]
# (kind, x, y, yaw): out/ov6/w2/sight/cover_pick.py on check_play 13's distance map
# playtest 9 (skink52 at (-871, 731) and flag A: "people wouldnt build a rice paddy around wall sized rocks ... position stones around where the
# rice paddies would be instead of interrupting"): no COVER piece stands in a paddy any more (_cover_ok), and the five that did, with one
# whose end reached into one, are moved to dry ground along the nearest bund, parallel to it: (-920, 776, 63), (-696, 1000, 46),
# (-1880, -1592, 269), (-1880, -1240, 291), (-3256, -1624, 87), (-984, 328, 79). The list keeps its length and order (each piece draws
# from its own stream by index). What stands for them in the cells is mv_places.paddy_cover: sandbags on the dikes, two broken carts
COVER = [
    ('stub', -905, 1108, 20), ('stub', 2216, 2664, 344), ('lintel', -792, -920, 133), ('stub', -4472, -1528, 92), ('stub', 712, -3736, 197),
    ('stub', 4296, 712, 265), ('stub', -3224, 1032, 353), ('stub', -856, -3736, 116), ('lintel', -1728, -1690, 90), ('stub', 4168, 104, 239),
    ('lintel', 3976, -1400, 199), ('lintel', -2776, -184, 11), ('stub', 1832, -88, 133), ('lintel', 4392, -408, 247), ('stub', 4648, -1688, 242),
    ('lintel', -984, -504, 121), ('stub', 3272, -1656, 191), ('stub', -536, 424, 52), ('stub', 584, -3032, 196), ('stub', 1960, 2216, 10),
    ('stub', 3272, -984, 218), ('lintel', -1728, -1075, 90), ('lintel', 1960, -2136, 279), ('stub', -2584, -3736, 188), ('lintel', 424, 3592, 338),
    ('stub', -690, 1190, 20), ('lintel', -3352, -2200, 140), ('stub', 1544, 3048, 299), ('lintel', 2280, -888, 164), ('stub', 2536, -2456, 268),
    ('stub', -376, -1080, 187), ('stub', -2552, 3336, 66), ('stub', -3320, 1544, 111), ('lintel', -1912, -632, 317), ('lintel', 1288, 2088, 254),
    ('stub', -2424, -184, 344), ('lintel', -4120, -504, 34), ('stub', -4984, -504, 51), ('lintel', -3512, -88, 25), ('stub', -1464, -1816, 273),
    ('stub', 200, -3832, 174), ('lintel', 2216, -24, 195), ('stub', 968, -88, 244), ('lintel', 1192, -2296, 260), ('lintel', 2952, 40, 241),
    ('stub', -3256, -1964, 4), ('stub', 1384, -3928, 204), ('stub', 3816, -792, 247), ('lintel', -984, 302, 15), ('stub', 4392, 1000, 273),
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


# (overhaul 7 texture pass) the fallen lintel's stone: the stone_01 moss blend (paint below), was plain WALL_RUIN grey
LINTEL = 'materials/de_ancient/hr_ancient_blend_wall_stone_01_grey-moss-wet-b.vmat' if BV.ON else WALL_RUIN
import vmesh as _vm
import os as _os
# (overhaul 7 round 2) Valve tiles de_ancient's stone every 128 u (16 texels a unit on the 2048 textures; Hammer scale 0.0625): a 1024
# forced size at scale 0.25 made every block twice Valve's (toy-like). 512 = Valve's repeat (vmesh TRUE_TEXSCALE writes 0.0625).
# (review) mv_khmer's STONE_TEX, so the one switch every module reads (MV_VALVE_TEXSCALE=0: the old 256-u repeat) reverts this too
_vm.TEX_SIZE[LINTEL] = K.STONE_TEX


def gmin_line(F, t0, t1, s):
    return float(K.gline(F, t0, t1, s).min())


def gmax_line(F, t0, t1, s):
    return float(K.gline(F, t0, t1, s).max())


def _blk(W, rec):
    W.sites.setdefault('vis_blockers', []).append(rec)


def _paint_moss(zb, rise=60.0):
    return lambda q: max(0.0, min(1.0, 1.0 - (q[2] - zb - 16.0) / rise))


def _wall_paint(F, ts, col_top, g_lo, name):
    """(overhaul 7 texture pass) moss on a ruin wall: ground moss (as before: 1 up to 16 u over the lowest ground, gone 60 u higher),
    a noisy floor (0.05-0.45: stone shows through, never one value per face) and moss on the last 14 u under the broken top of the
    column it stands in (rain and leaf litter collect on ledges). MV_BEVEL=0: the old ramp"""
    if not BV.ON: return _paint_moss(g_lo)
    seed = zlib.crc32(name.encode()) % 997
    top = lambda p: float(np.interp(float(np.dot(np.asarray(p[:2], float) - F.a, F.u)), ts, col_top))
    return BV.moss(base=0.12, amp=0.33, seed=seed, zb=g_lo + 16.0, rise=60.0, top=top, top_band=14.0, top_amt=0.45)


# ---------------------------------------------------------------- a collapsed wall section
def _wall_rng(name):
    """(W2 fix pass) each wall section draws from its own stream, so how a wall is built never moves the line's pieces or the breakers"""
    return np.random.RandomState(zlib.crc32(name.encode()) % (2 ** 31))


BLOCK_REST = _os.environ.get('MV_RUIN_REST', '1') != '0'


def rest_blocks(blocks):
    """(pt9, "physics defying stone bricks") a block is as high as the lowest point of the broken profile over it, the one on top is there when the profile
    allows its own course: so a block of the next course stood on air over a lower neighbour (up to 46 u of daylight, or on nothing where that one was left out).
    Every block another one stands on by 6 u or more is whole now, from the top course down; only what carries nothing is broken"""
    for c in range(max((q['c'] for q in blocks), default=0), 0, -1):
        up = [q for q in blocks if q['c'] == c and q['on']]
        for q in blocks:
            if q['c'] != c - 1 or not any(min(u['tb'] + u['m'], q['tb'] + q['m']) - max(u['tb'], q['tb']) >= 6.0 for u in up): continue
            if not q['on']: q['on'] = True; q['made'] = 1
            if q['zt'] < q['z1']: q.update(zt=q['z1'], tp=None, broken=False); STATS['blocks_rested'] = STATS.get('blocks_rested', 0) + 1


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
    # (overhaul 7 mesh pass) the footing and the plinth course are bevelled blocks (rounded corners, rolled top edge), not frustums
    sh = [face_mats(BV.bbox(F, -16.0, l_ + 16.0, -h - 16.0, h + 16.0, zb, g_lo + 26.0, WALL_RUIN_MOSS, r=6.0, rt=4.0, taper=(6.0, 6.0)), F, *M4),
          face_mats(BV.bbox(F, -7.0, l_ + 7.0, -h - 7.0, h + 7.0, g_lo + 18.0, g_lo + 50.0, WALL_RUIN_MOSS, r=4.0, rt=3.5, taper=(2.5, 2.5),
                            rng=np.random.RandomState(zlib.crc32((name + 'p').encode()) % (2 ** 31))), F, *M4)]
    brng = np.random.RandomState(zlib.crc32((name + 'b').encode()) % (2 ** 31))   # the bevels' own draws: the wall's layout stream is unchanged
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
    blocks = []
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
                    if zt <= z + 14.0: blocks.append(dict(c=c, tb=tb, m=m, hh=h - rec, ds=0.0, z=z, z1=z1, zt=zt, tp=None, broken=False, on=False))
                    else:
                        hh = h - rec + float(rng.uniform(-1.0, 1.0)); ds = float(rng.uniform(-1.0, 1.0))
                        broken = top_ < z1 + 30.0
                        tp_ = (float(rng.uniform(2, 9)), float(rng.uniform(2, 7))) if broken else None
                        # (overhaul 7 mesh pass) every ashlar block bevelled 2-5 u (weathered: radii and roll drawn per block), so each
                        # joint reads as a shadow line and no top arris is knife-edged; broken tops roll over more
                        blocks.append(dict(c=c, tb=tb, m=m, hh=hh, ds=ds, z=z, z1=z1, zt=zt, tp=tp_, broken=broken, on=True))
                    tb += m
            i = j + 1
        z = z1; c += 1
    if BLOCK_REST: rest_blocks(blocks)
    for q in blocks:
        if not q['on']: continue
        sh.append(face_mats(BV.bbox(F, q['tb'], q['tb'] + q['m'], -q['hh'] + q['ds'], q['hh'] + q['ds'], q['z'] if q['c'] else zb + 1.0, q['zt'], WALL_MOSS, taper=q['tp'],
                                    r=3.5, rt=5.0 if q['broken'] else 3.0, rng=brng if 'made' not in q else np.random.RandomState(int(q['tb'] * 8.0 + q['z']) % 99991)),
                            F, WALL_MOSS, WALL_MOSS, WALL_RUIN, WALL_MOSS))
        q0, q1 = max(0, int(math.ceil(q['tb'] / 8.0))), min(len(ts) - 1, int((q['tb'] + q['m']) / 8.0))
        col_top[q0:q1 + 1] = np.maximum(col_top[q0:q1 + 1], q['zt'])
        if q['zt'] > g_lo + 96.0: hh_max = max(hh_max, q['hh'] + abs(q['ds']))
    K.add_mesh(W, sh, paint=_wall_paint(F, ts, col_top, g_lo, name))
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
        # (overhaul 7 round 2) rubble strips along the footing (its face 16 u out at the ground; 1.5 u in, so no gap shows)
        edge_rubble(W, F, l_, h + 14.5, name, sides=(1,) if light else (-1, 1), big=not light, n_max=3 if light else 5)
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
            # (pt9) both pieces climb toward the wall: 01's top lies at its +x, 02's at its -x (compiled meshes), so both take the wall's own direction. 02 was
            # turned 180: its foot stood at the wall and its top hung 60-85 u out over nothing (15 of 15 on the map)
            put(W, 'rubble_corner_01' if side > 0 else 'rubble_corner_02', (pj[0], pj[1], gc_), F.yaw_u(),
                scale=(1.0, (2 * h - 20.0) / (101.0 if side > 0 else 75.0), (H * 0.5 + 20.0) / 263.0), solid='6', skin='moss_wet', fade=5000)       # (review 24 Dec: as wide as the wall and 0.2 more, the column's upper stones stuck out of the battered face, two mossy blocks in mid-air on it at (-1501, 2481)); STATS['props'] += 1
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
            K.root_edge(W, K.ROOT_EDGES[rng.randint(len(K.ROOT_EDGES))], (pe[0], pe[1], zt - 3.0), F.yaw_n(sd), float(rng.uniform(1.5, 2.6)))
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


# ---------------------------------------------------------------- rubble edge strips at a ruin's foot (overhaul 7 round 2)
EDGE_RUBBLE_ON = _os.environ.get('MV_RUIN_EDGE_RUBBLE', '1') != '0'
EDGE_SKIN = 'blend_grey_moss_topmoss_wet'          # stone_01 rubble: grey stone, painted moss, moss on whatever faces up
EDGE_FADE = {'e256': (2000, 2400), 'e128': (1700, 2100), 'debris': (1000, 1300)}


def _edge_ok(W, x, y, r=14.0):
    """a rubble strip's outer half: open ground by put_ground's rules (no paddies, base plateaus, water, steep ground) and nothing
    recorded there (huts, rocks, piles, road and spawn keep-outs: the strips stay off every walking surface they were kept off)"""
    if bool(L.in_paddies(x, y)) or float(L.water_dist(x, y)) < L.RIVER_HW + 30.0: return False
    if math.hypot(x - L.CT_BASE[0], y - L.CT_BASE[1]) < L.CT_PLATEAU_R + 40.0 or math.hypot(x - L.T_BASE[0], y - L.T_BASE[1]) < L.T_PLATEAU_R + 40.0: return False
    if hasattr(W, 'free') and not W.free(float(x), float(y), r): return False         # (the cheap tests first: layout.height is ~20 ms a call)
    return float(L.slope(x, y)) <= 22.0 and float(L.height(x, y)) >= L.WATER_Z + 12.0


def edge_rubble(W, F, l_, s_face, name, sides=(1,), big=False, t_pad=30.0, n_max=6):
    """Valve's no-collision rubble edge strips (de_aztec aztec_wall_stone_01_rubble_128 / 256_edge, stone_05 edge debris; research: de_ancient
    breaks every wall-to-ground line with fallen stone) laid along a ruin's foot, their back edge on the footing face (s_face from the
    frame's line), +y out, on the lowest ground under them 1.5 u down, moss / topmoss skin, faded (1 LOD each). Not solid, not
    registered: collision, clips, cover heights and nav are untouched. big: the 256-u strips too (breakers). Own stream."""
    if not EDGE_RUBBLE_ON: return 0
    import mv_stock as S
    rng = np.random.RandomState(zlib.crc32((name + 'edge').encode()) % (2 ** 31))
    n = 0
    for sd in sides:
        t = t_pad + float(rng.uniform(0.0, 40.0)); k = 0
        while t < l_ - t_pad and k < n_max:
            r_ = rng.uniform()
            if big and r_ < 0.3: m, kind = S.RUBBLE_EDGE_256[rng.randint(2)], 'e256'
            elif r_ < 0.75: m, kind = S.RUBBLE_EDGE_128[rng.randint(2)], 'e128'
            else: m, kind = S.EDGE_DEBRIS[0], 'debris'
            lo, hi = S.STOCK[m]
            sx = float(rng.uniform(0.9, 1.25)); sy = float(rng.uniform(0.8, 1.0)); sz = float(rng.uniform(0.85, 1.2))
            ln = (hi[0] - lo[0]) * sx
            if t + ln > l_ - t_pad + 20.0: break
            o = F.n * sd; xm = np.array([o[1], -o[0]])                # model +y along o (out of the wall), model +x = o turned -90
            yaw = math.degrees(math.atan2(o[1], o[0])) - 90.0
            p = F.w(t + ln / 2.0, sd * s_face) - xm * ((lo[0] + hi[0]) / 2.0 * sx)   # the strip's middle on the face, its back (y ~ 0) on it
            # (review) the probe stands at least 18 u out with r 12: the debris strips (9 u deep) probed at 0.6 of their depth with r 14
            # reached into their own wall's registered footprint (h + 16 / d + 4), so World.free refused every one (0 of 38 placed)
            mid = F.w(t + ln / 2.0, sd * (s_face + max((hi[1] * sy) * 0.6, 18.0)))
            # (round 4) not where the slope along it would bury it whole (mv_places World.hidden_strip: gen 7a's edge debris at
            # (-5400, 3268), check_play 6 'floating' 52.9 u over the wall footing under the ground)
            if _edge_ok(W, mid[0], mid[1], r=12.0) and not (hasattr(W, 'hidden_strip') and W.hidden_strip(m, float(p[0]), float(p[1]), yaw, (sx, sy, sz), 'min', -1.5)):
                fd = EDGE_FADE[kind]
                e = W.prop(None, float(p[0]), float(p[1]), None, yaw, stock=m, scale=(sx, sy, sz), solid='0', reg=False, tag='rock', fit='min', dz=-1.5,
                           ring_ok=True, skin=EDGE_SKIN if kind != 'debris' else 'grey_wet', fademindist='%d' % fd[0], fademaxdist='%d' % fd[1])
                if e is not None:
                    n += 1; STATS['edge_rubble'] = STATS.get('edge_rubble', 0) + 1
                    STATS['edge_rubble_' + kind] = STATS.get('edge_rubble_' + kind, 0) + 1
            t += ln + float(rng.uniform(25.0, 110.0)); k += 1
    return n


# ---------------------------------------------------------------- a rubble mound
# gen 11 (gen 10 render check: the corner mounds, n_sw_line / n_sw_air, still read as a tilted pale flagstone slab with a hard wedge end).
# MV_MOUND_WALL (default on): a mound is what it stands for, a collapsed wall under its own rubble and the jungle:
#   heap     the old frustum's mass (the same foot, flanks and height, so the crest / core clips, the reservation and the draws are gen 10's)
#            as rings of 25-u quads with round corners, lumps and hollows of 6-15 u, its top 70 u slumped 20-45 u (under the crest clip); its own
#            uvs run round and up it at 230 u a repeat, so the rock layer reads as rubble stones, not as 60-u flagstones, mostly under moss
#   remains  1-3 pieces of the wall it was: courses of bevelled ashlar with ragged stepped ends standing out of the slumped crest
#   blocks   fallen ashlar half sunk in the flanks, thickest below the remains
# The remains and blocks have no collision and are left out of vis (nobody reaches the crest: clip; blocks near the foot stand under 14 u
# proud). Every second foot plant grows on the heap instead (no extra props). Own streams: nothing else re-rolls. =0: gen 10's mounds
MOUND_WALL = _os.environ.get('MV_MOUND_WALL', '1') != '0'
HEAP_REP, HEAP_CORNER = 230.0, 36.0


def _heap(F, l_, half, inset, zb, zt, name):
    """the heap's mesh in the mound's frame -> dict(v world verts, f faces, uv, paint, tint, m materials, at(t, s) -> (z, unit normal) or None,
    segs [(t0, t1, rise)], crest(t))"""
    R = np.random.RandomState(zlib.crc32((name + 'heap').encode()) % (2 ** 31)); sd = zlib.crc32(name.encode()) % 9973
    it, is_ = inset; zc = zt - 70.0; mid = l_ / 2.0
    n_ = 1 if l_ < 230.0 else 2 if l_ < 420.0 else 3; segs = []             # the wall's remains: one in each n-th of the length, off its middle
    for k in range(n_):
        ln = float(R.uniform(0.60, 0.88)) * (l_ - 60.0) / n_; c = 30.0 + (l_ - 60.0) * (k + float(R.uniform(0.38, 0.62))) / n_
        segs.append((c - ln / 2, c + ln / 2, float(R.uniform(52.0, 112.0))))
    ph = R.uniform(0, 2 * math.pi, 3)
    crest = lambda t: zt - (32.0 + 8.0 * math.sin(t / 47.0 + ph[0]) + 5.0 * math.sin(t / 19.0 + ph[1]))
    A0, B0 = mid + 20.0, half
    nt = max(6, int(round(2 * A0 / 25.0))); ns = 7; nc = 3                 # points on a long side, a short side, inside a corner arc
    def ring(A, B):
        r = min(HEAP_CORNER, B - 3.0); out = []
        for (ca, cb, a0) in ((A - r, -(B - r), -90.0), (A - r, B - r, 0.0), (-(A - r), B - r, 90.0), (-(A - r), -(B - r), 180.0)):
            arc = [(ca + r * math.cos(math.radians(a0 + 90.0 * k / (nc + 1))), cb + r * math.sin(math.radians(a0 + 90.0 * k / (nc + 1)))) for k in range(nc + 2)]
            m = ns if a0 in (-90.0, 90.0) else nt                         # the straight side after this corner
            nx = {-90.0: (A, B - r), 0.0: (-(A - r), B), 90.0: (-A, -(B - r)), 180.0: (A - r, -B)}[a0]
            out += arc + [(arc[-1][0] + (nx[0] - arc[-1][0]) * k / m, arc[-1][1] + (nx[1] - arc[-1][1]) * k / m) for k in range(1, m)]
        return out
    nq = max(6, int(round(math.hypot(zt - zb, is_) / 25.0))); base = ring(A0, B0); np_ = len(base)
    RG = np.array([ring(A0 - it * q_ / nq, B0 - is_ * q_ / nq) for q_ in range(nq + 1)]) + np.array([mid, 0.0]); ZR = zb + (zt - zb) * np.arange(nq + 1) / nq
    e = np.roll(RG, -1, 1) - np.roll(RG, 1, 1); e = np.stack([e[..., 1], -e[..., 0]], 2); e /= np.maximum(np.linalg.norm(e, axis=2, keepdims=True), 1e-6)
    D = np.zeros((nq + 1, np_)); Z = np.zeros((nq + 1, np_))                 # lumps along the plan normal, 12 u in to 17 out (the core clip is 20 in), and up
    for q_ in range(1, nq + 1):
        for i in range(np_):
            w = F.w(*RG[q_, i]); z = ZR[q_]
            D[q_, i] = max(-12.0, min(17.0, 20.0 * BV._fbm(w[0] / 95.0, w[1] / 95.0, z / 80.0, sd, 2) + 12.0 * BV._fbm(w[0] / 36.0, w[1] / 36.0, z / 34.0, sd + 5, 2))) * (0.5 if q_ == nq else 1.0)
            Z[q_, i] = 5.0 * BV._fbm(w[0] / 45.0, w[1] / 45.0, 3.0, sd + 9, 2)
    for _ in range(24):                                                     # no foothold: a flank face under 48 deg (outside the crest clip) has its lumps eased
        G3 = np.empty((nq + 1, np_, 3)); G3[..., :2] = RG + e * D[..., None]; G3[..., 2] = ZR[:, None]
        for q_ in range(nq + 1):                                            # the slumped top (the crest clip stands over all of it)
            if ZR[q_] > zc: G3[q_, :, 2] = [zc + (ZR[q_] - zc) * (crest(t) - zc) / 70.0 for t in G3[q_, :, 0]]
        G3[..., 2] += Z
        p0, p1, p2, p3 = G3[:-1], np.roll(G3[:-1], -1, 1), np.roll(G3[1:], -1, 1), G3[1:]
        soft = np.zeros((nq, np_), bool); cs = (p0 + p1 + p2 + p3) / 4.0
        for a_, b_, c_ in ((p0, p1, p2), (p0, p2, p3), (p0, p1, p3), (p1, p2, p3)):
            n3 = np.cross(b_ - a_, c_ - a_); soft |= n3[..., 2] > 0.665 * np.linalg.norm(n3, axis=2)
        soft &= ~((np.abs(cs[..., 1]) < 60.0) & (cs[..., 2] > zc - 2.0))
        if not soft.any(): break
        k = np.ones((nq + 1, np_)); hit = soft | np.roll(soft, 1, 1); k[:-1][hit] = 0.78; k[1:][hit] = 0.78; D *= k; Z *= k
    rows = [[tuple(p) for p in g] for g in G3.tolist()]; hol = D.tolist(); base = [tuple(p) for p in base]
    top = rows[-1]; ends_ = [[top[i] for i in range(0, ns + 2 * nc + 3)], [top[i % np_] for i in range(ns + 2 * nc + 2 + nt, 2 * ns + 4 * nc + 5 + nt)]]
    L3 = np.array([p for r in rows for p in r] + [tuple(np.mean(q, 0)) for q in ends_] + [(mid, 0.0, zb)], float); hol = np.array([d for r in hol for d in r] + [0.0] * 3)
    f, uv, m = [], [], []; seg_ = np.linalg.norm(np.diff(np.array(base + base[:1]), axis=0), axis=1); cum = np.concatenate([[0.0], np.cumsum(seg_)])
    ru = cum[-1] / max(1, round(cum[-1] / HEAP_REP)); lv = math.hypot(zt - zb, is_) / nq
    for q_ in range(nq):
        for i in range(np_):
            j = (i + 1) % np_; f.append([q_ * np_ + i, q_ * np_ + j, (q_ + 1) * np_ + j, (q_ + 1) * np_ + i])
            uv.append([(cum[i] / ru, -q_ * lv / HEAP_REP), (cum[i + 1] / ru, -q_ * lv / HEAP_REP), (cum[i + 1] / ru, -(q_ + 1) * lv / HEAP_REP), (cum[i] / ru, -(q_ + 1) * lv / HEAP_REP)])
    o = nq * np_; c1 = nc + 1; e_ = c1 + ns                                 # the crest: strips between the long sides, a fan at each end
    s1 = [o + e_ + c1 + k for k in range(nt)] + [o + e_ + c1 + nt]          # side +s, t falling
    s0 = [o + (2 * e_ + 2 * c1 + nt + k) % np_ for k in range(nt + 1)]      # side -s, t rising
    for k in range(nt): f.append([s1[k], s1[k + 1], s0[nt - k - 1], s0[nt - k]])
    for k_, k0 in enumerate((0, e_ + c1 + nt)): f += [[o + i, o + i + 1, len(L3) - 3 + k_] for i in range(k0, k0 + e_ + c1)] + [[o + k0 + e_ + c1, o + k0, len(L3) - 3 + k_]]
    uv += [[(L3[i][0] / HEAP_REP, L3[i][1] / HEAP_REP) for i in fc] for fc in f[len(uv):]]
    m = [TER.BLEND_ROCK] * len(f)
    for i in range(np_): f.append([(i + 1) % np_, i, len(L3) - 1]); uv.append([(0.0, 0.0), (0.0, 1.0), (1.0, 0.0)]); m.append(TER.NODRAW)
    fall = lambda t: max([0.0] + [min(1.0, (min(t - a_, b_ - t) + 40.0) / 60.0) for a_, b_, _ in segs])
    V = np.c_[np.array([F.w(p[0], p[1]) for p in L3]), L3[:, 2]]
    pa = np.zeros(len(L3)); ti = np.ones(len(L3))
    for i, (p, w) in enumerate(zip(L3, V)):
        h = (p[2] - zb) / max(zt - zb, 1.0); n1 = BV._fbm(w[0] / 75.0, w[1] / 75.0, w[2] / 75.0, sd + 21, 2); n2 = BV._fbm(w[0] / 24.0, w[1] / 24.0, w[2] / 24.0, sd + 23, 2)
        pa[i] = max(0.0, min(1.0, 0.88 + 0.55 * n1 + 0.45 * n2 - 0.34 * fall(p[0]) * min(1.0, max(0.0, (h - 0.35) / 0.3))))
        ti[i] = max(0.62, min(1.0, 0.80 + 0.011 * hol[i] + 0.12 * n2 - 0.10 * (1.0 - h)))
    tr = np.array([[L3[fc[0]], L3[fc[k]], L3[fc[k + 1]]] for fc in f[:-np_] for k in range(1, len(fc) - 1)]); nn_ = np.cross(tr[:, 1] - tr[:, 0], tr[:, 2] - tr[:, 0])
    ok_ = np.abs(nn_[:, 2]) > 1e-6; tr, nn_ = tr[ok_], nn_[ok_]

    def at(t, s):
        """the heap's top under (t, s) of the frame: (z, unit normal in frame axes t, s, z), None beside it"""
        d = lambda a_, b_: (tr[:, b_, 0] - tr[:, a_, 0]) * (s - tr[:, a_, 1]) - (tr[:, b_, 1] - tr[:, a_, 1]) * (t - tr[:, a_, 0])
        g = np.stack([d(0, 1), d(1, 2), d(2, 0)]); k = np.nonzero((g >= -1e-6).all(0) | (g <= 1e-6).all(0))[0]
        if not len(k): return None
        z = tr[k, 0, 2] - (nn_[k, 0] * (t - tr[k, 0, 0]) + nn_[k, 1] * (s - tr[k, 0, 1])) / nn_[k, 2]; j = k[int(np.argmax(z))]
        nv = nn_[j] / np.linalg.norm(nn_[j]); return float(z.max()), nv if nv[2] > 0 else -nv
    return dict(v=V, f=f, uv=uv, m=m, paint=pa, tint=ti, at=at, segs=segs, crest=crest, R=R)


def _ruin_deco(W, sh, paint, tint, s01=True):
    """stone dressing as one world mesh without collision, left out of vis: the walls' block height, tint and top moss (as mv_temple._deco_mesh).
    paint / tint: per vertex, moss and a factor on the walls' tint"""
    import mv_moss as MOSS
    v, f, m = [], [], []
    for a_, b_, c_ in sh: o = len(v); v += list(a_); f += [[i + o for i in q] for q in b_]; m += list(c_)
    pa = np.zeros((len(v), 4)); pa[:, 0] = np.clip(paint, 0.0, 1.0); ti = np.ones((len(v), 4)); sf = W.sites.get('surfaces', ()) if isinstance(getattr(W, 'sites', None), dict) else ()
    ty = MOSS.topmoss_y(v, f, m, sf)
    if ty is not None: pa[:, 1] = np.clip(ty, 0.0, 1.0)
    t2 = MOSS.stone_tint(v, f, m, ti, sf); ti = np.array(ti if t2 is None else t2, float); ti[:, :3] *= np.asarray(tint, float)[:, None]
    with K.block_scale(s01=s01, on=K.STONE_BLOCK_KHMER):
        _vm.mesh_node(_vm.polymesh_open(v, f, m, paint=pa, tint=ti, smooth=BV.SMOOTH), W.group, bake=True, shadows=True, visexclude=True, physics='none', smoothing=BV.SMOOTH)
    STATS['deco_tris'] = STATS.get('deco_tris', 0) + sum(len(q) - 2 for q in f)


def mound_wall(W, F, l_, half, inset, zb, zt, name):
    """(gen 11) a rubble mound as a collapsed, overgrown wall (MOUND_WALL) -> the heap (_heap)"""
    H = _heap(F, l_, half, inset, zb, zt, name); R = H['R']; v = H['v']
    # the wall's remains: courses on one grid through all pieces, each piece a ragged stair falling to both ends
    sh = []; pt = []; tn = []; spots = []; mz = BV.moss(base=0.34, amp=0.45, seed=zlib.crc32(name.encode()) % 997, freq=1.0 / 60.0); z0 = min(H['crest'](t) for t in np.linspace(0.0, l_, 24)) - 52.0; courses = []
    while z0 < zt + 96.0: ch = float(R.uniform(27.0, 37.0)); courses.append((z0, z0 + ch)); z0 += ch
    for (t0, t1, rise) in H['segs']:
        pk = float(R.uniform(0.3, 0.7)); w = R.uniform(0, 2 * math.pi)
        def reach(t):
            f_ = (t - t0) / (t1 - t0); e = f_ / pk if f_ < pk else (1.0 - f_) / (1.0 - pk)
            return H['crest'](t) + rise * (0.10 + 0.90 * min(1.0, 2.1 * max(e, 0.0)) * (0.82 + 0.18 * math.sin(t / 61.0 + 2.0 * w))) + 9.0 * math.sin(t / 23.0 + w) - 4.0
        below = []                                               # (map join) what stands of the course below: [(t from, t to)]
        for c, (za, z1) in enumerate(courses):
            here = []
            t = t0 + (float(R.uniform(12.0, 40.0)) if c % 2 else 0.0)
            while t < t1 - 20.0:
                m_ = min(float(R.uniform(40.0, 88.0)), t1 - t); r_ = reach(t + m_ / 2.0)
                if r_ >= za + 0.5 * (z1 - za) and not (r_ < z1 + 8.0 and R.uniform() < 0.18):
                    br = r_ < z1 + 26.0; hh = 29.0 - min(5.0, 1.2 * c) + float(R.uniform(-2.0, 2.0)); ds = float(R.uniform(-3.0, 3.0)) * (2.0 if br else 0.6)
                    # (pt9) a broken top is up to 7 u lower only where no block of the next course can stand on it: those hung over a slit of daylight
                    lo_ = float(R.uniform(0.0, 7.0)) if br else 0.0; nh_ = courses[c + 1][1] - courses[c + 1][0] if c + 1 < len(courses) else 99.0
                    if BLOCK_REST and lo_ and max(reach(x_) for x_ in np.linspace(max(t - 44.0, t0), min(t + m_ + 44.0, t1), 9)) >= z1 + 0.5 * nh_: lo_ = 0.0
                    b_ = BV.bbox(F, t + 0.6, t + m_ - 0.6, -hh + ds, hh + ds, za + 0.6, z1 - lo_, WALL_MOSS,
                                 taper=(float(R.uniform(1.0, 6.0)), float(R.uniform(1.0, 5.0))) if br else None, r=3.5, rt=4.5 if br else 2.5, rng=R)
                    k_ = H['crest'](t + m_ / 2.0); tone = float(R.uniform(0.74, 0.93))
                    # a block with under 60 % of its length on the course below or on the heap is left out: whole blocks hung over a missing course,
                    # with daylight under them (its draws are made all the same, so no other block changes)
                    q_ = np.linspace(t + 1.0, t + m_ - 1.0, 9)
                    if np.mean([H['crest'](x_) > za - 2.0 or any(a_ <= x_ <= e_ for a_, e_ in below) for x_ in q_]) >= 0.6:
                        here.append((t, t + m_))
                        sh.append(face_mats(b_, F, WALL_MOSS, WALL_MOSS, WALL_RUIN, WALL_MOSS, bottom=WALL_MOSS))      # (map join, place 16) stone below too: a block over a gap or a broken course is seen from under it
                        pt += [mz(p) + 0.40 * max(0.0, 1.0 - (p[2] - k_ + 16.0) / 34.0) for p in b_[0]]; tn += [tone] * len(b_[0])
                    else: STATS['mound_hanging'] = STATS.get('mound_hanging', 0) + 1
                t += m_
            below = here
    # fallen blocks: half sunk in the flanks, most of them below the remains and on the play side
    B3 = np.array([[F.u[0], F.n[0], 0.0], [F.u[1], F.n[1], 0.0], [0.0, 0.0, 1.0]]); nb = 0
    for k in range(int(l_ / 13.0)):
        if R.uniform() < 0.7: a_, b_, _ = H['segs'][R.randint(len(H['segs']))]; t = float(R.uniform(a_ - 30.0, b_ + 30.0))
        else: t = float(R.uniform(-10.0, l_ + 10.0))
        s = (1.0 if R.uniform() < 0.72 else -1.0) * float(R.uniform(30.0, half - 14.0)); q = H['at'](t, s)
        if q is None: continue
        z, nv = q; wp = F.w(t, s); g = float(K.ground(wp[0], wp[1])[0])
        if z < g + 6.0 or (s < 0.0 and z < zt - 78.0): continue                  # (the band side under the crest is never seen)
        big = float(R.uniform(0.7, 1.3)) * (0.8 if z < g + 70.0 else 1.0); sz = np.array([R.uniform(34.0, 66.0), R.uniform(24.0, 38.0), R.uniform(19.0, 30.0)]) * big
        up = 0.72 * nv + np.array([0.0, 0.0, 0.28]) + R.normal(0.0, 0.17, 3); up /= np.linalg.norm(up); a_ = float(R.uniform(0.0, 2 * math.pi))
        x = np.cross([math.cos(a_), math.sin(a_), 0.0], up); x /= np.linalg.norm(x); Q = B3 @ np.stack([x, np.cross(up, x), up], 1)
        pr = min(float(R.uniform(0.18, 0.55)) * sz[2], 10.0 if z < g + 80.0 else 99.0)       # how far it stands out of the heap
        c = np.array([wp[0], wp[1], z]) + B3 @ (up * (pr - sz[2] / 2.0))
        bv, bf, bm = BV.wbox((-sz / 2).tolist(), (sz / 2).tolist(), WALL_RUIN_MOSS, r=3.0, rt=3.5, rng=R)
        bv = [tuple((Q @ np.asarray(p, float) + c).tolist()) for p in bv]; n3 = B3 @ nv; sh.append((bv, bf, [WALL_RUIN_MOSS] * len(bf))); nb += 1; spots.append((wp[0], wp[1], z))
        out = (np.array(bv) - np.array([wp[0], wp[1], z])) @ n3; bs = float(R.uniform(0.0, 0.42))       # mossy where it meets the earth, less on what stands out
        pt += np.clip(bs + 0.55 * np.clip(1.0 - (out + 3.0) / 11.0, 0.0, 1.0), 0.0, 1.0).tolist(); tn += (float(R.uniform(0.76, 0.95)) * np.clip(0.92 + out / 80.0, 0.84, 1.0)).tolist()
    # the heap itself, bare rubble showing round each fallen block
    if spots:
        q = np.array(spots); dd = np.sqrt(((v[:, None] - q[None]) ** 2).sum(2)).min(1); H['paint'] = np.clip(H['paint'] - 0.38 * np.clip(1.0 - (dd - 14.0) / 34.0, 0.0, 1.0), 0.0, 1.0)
    pa = np.zeros((len(v), 4)); pa[:, 0] = H['paint']; pa[:, 2] = TER.wet_z(v[:, 0], v[:, 1], v[:, 2]); ti = np.ones((len(v), 4)); ti[:, :3] = H['tint'][:, None]
    n0 = len(W.solids); W.solid_tris(v, H['f'])                             # as World.shape: the spawn / seat tests and the view rays know it
    if len(W.solids) > n0: W.view_solids.append(W.solids[-1])
    _vm.mesh_node(_vm.polymesh_open(v.tolist(), H['f'], H['m'], paint=pa, tint=ti, uvs=H['uv'], smooth=60.0), W.group, bake=True, shadows=True, smoothing=60.0)
    if sh: _ruin_deco(W, sh, pt, tn)
    STATS['mound_blocks'] = STATS.get('mound_blocks', 0) + nb
    return H


def _heap_plant(W, F, heap, m, j, l_, half, yaw, scale):
    """(gen 11) a foot plant on the heap instead: on its play flank, in the earth between the blocks. -> placed"""
    R = np.random.RandomState((zlib.crc32(('plant %.0f %.0f' % tuple(F.a)).encode()) + j) % (2 ** 31))
    if R.uniform() < 0.3: return True                         # the slot stays empty: more plants find room up here than at the foot (prop count)
    for _ in range(6):
        t, s = float(R.uniform(20.0, l_ - 20.0)), float(R.uniform(4.0, half * 0.62)); q = heap['at'](t, s)
        if q is None or any(a_ - 16.0 < t < b_ + 16.0 and abs(s) < 52.0 for a_, b_, _r in heap['segs']): continue
        p = F.w(t, s)
        if bool(L.in_paddies(p[0], p[1])) or float(L.height(p[0], p[1])) < L.WATER_Z + 14.0: return False
        kw = {} if 'fern' in m else dict(fademindist='3000', fademaxdist='3600')
        # (map join) tag 'heap': its origin is off the terrain, in the heap's own stone, on purpose (world 2, place 13, play 6)
        e = W.prop(None, float(p[0]), float(p[1]), q[0] - (4.0 if 'fern' in m else 7.0), yaw, stock=m, solid='0', reg=False, scale=scale, tag='heap', **kw)
        if e is not None: STATS['veg_heap'] = STATS.get('veg_heap', 0) + 1; return True
    return False


def rubble_mound(W, a, b, H, rng, name, half=120.0, clips=None):
    """a ridge of fallen masonry a -> b: a frustum (top inset to about 30 u each side: 50-60 degree flanks, nobody climbs it) subdivided and
    noised, rock / moss blend painted by height; kit rubble set into its flanks (not solid: the mound is the collision). -> its top.
    clips: (gen 10, foot_natural) a list: the crest clip is not made here but queued on it with the core clip's data, and
    natural_mound_clips() makes both once every corner-cut boulder is known"""
    rng = _wall_rng(name)                                     # (W2 fix pass) its own stream, as ruin_wall
    a = np.asarray(a, float); b = np.asarray(b, float); l_ = float(np.linalg.norm(b - a)); u = (b - a) / l_; n = np.array([-u[1], u[0]])
    F = Frame(a, u, n)
    g_lo = min(gmin_line(F, -20, l_ + 20, s) for s in (-half, 0.0, half)); g_hi = max(gmax_line(F, 0, l_, s) for s in (-half * 0.5, 0.0, half * 0.5))
    zb = g_lo - 40.0; zt = g_hi + H
    inset_s = half - 24.0; inset_t = min(l_ * 0.3, 90.0)        # (after pass 2: half 150 -> 120, flanks 53-63 deg: a noised 47-deg face let a player onto one)
    box = fbox(F, -20.0, l_ + 20.0, -half, half, zb, zt, TER.BLEND_ROCK, top=(inset_t, inset_s))
    heap = None
    if MOUND_WALL:                                          # gen 11: a collapsed, overgrown wall (mound_wall); the noise draw is kept
        rng.randint(1, 10 ** 6); heap = mound_wall(W, F, l_, half, (inset_t, inset_s), zb, zt, name)
    elif MOUND_LOOK:
        # (gen 10, gen 9 render check H: the mounds read as pale flagstone slabs with hard wedge faces) 3 x 3 faces and 16-u noise break the
        # planes; the paint runs from the visible ground line (not the buried base) and keeps moss (B) at 0.95 -> 0.45 up to the crest, with a
        # low-frequency break-up, so the rock (A, the pale flagstone) shows in patches instead of over every flank
        m = ME.noise(ME.subdivide(box, 3), 16.0, 90.0, int(rng.randint(1, 10 ** 6)))
        # the crest sags 0-24 u in slow waves along the ridge (a hash of the name: no draw, nothing re-rolls), so its skyline is not one
        # straight edge; only down, so the crest / core clips and the blocker top (zt - 12) still stand over it
        ph = (zlib.crc32(name.encode()) % 6283) / 1000.0; lam = l_ / max(1.0, round(l_ / 170.0))
        mv_ = [tuple(q) if q[2] < zt - 30.0 else (q[0], q[1], q[2] - 12.0 * (1.0 - math.cos(2.0 * math.pi * float(np.dot(np.array(q[:2]) - a, u)) / lam + ph)))
               for q in m[0]]
        m = (mv_, m[1], m[2])
        g0 = zb + 40.0
        W.shape(m, paint=lambda q, g0=g0, zt=zt: max(0.0, min(1.0, 0.95 - 0.5 * (q[2] - g0) / max(zt - g0, 1.0) + 0.25 * math.sin(q[0] * 0.031 + q[1] * 0.027))),
                smoothing=60.0)
    else:
        m = ME.noise(ME.subdivide(box, 2), 7.0, 70.0, int(rng.randint(1, 10 ** 6)))
        W.shape(m, paint=lambda q, zb=zb, zt=zt: max(0.0, min(1.0, 0.85 - 0.7 * (q[2] - zb) / max(zt - zb, 1.0))), smoothing=60.0)
    K.reg_box(W, F, -24.0, l_ + 24.0, -half - 8.0, half + 8.0, zb, zt + 20.0, name)
    # (after pass 3) a player clip over the top: from K3's talus a player stepped onto a mound's 48-u crest, and its steep flanks have no
    # walkable face to step down to (check_play 1 precise flood: STUCK at (-3436, 4245)). Over the crest only: the flanks stay as they are
    if clips is not None:
        clips.append(dict(F=F, l=l_, half=half, inset=(inset_t, inset_s), zb=zb, zt=zt, a=a, b=b, name=name))
    else:
        K.add_clip(W, fbox(F, -24.0, l_ + 24.0, -half * 0.55, half * 0.55, zt - 70.0, zt + 160.0, TER.CLIP)); STATS['clips'] += 1
        # (gen 10 review) the W2 line's mounds get the core clip too: MV_MOUND_LOOK's 16-u noise is on them as well, and without it
        # check_play's 16-u graph stepped into foot_mound_4fdec731_17 (S edge) over its buried foot and on into the band behind
        # (an escapable 200k u2 pocket at PADW 12, offline flood on the gen 9 scene; the player box never got in)
        if FOOT_MOUND_CLIP and MOUND_LOOK: _core_clip(W, F, l_, half, (inset_t, inset_s), zb, zt)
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
        if rng.uniform() < 0.5: m_, yw, sc = (S.TROPICAL_M + S.TROPICAL_L)[rng.randint(4)], float(rng.uniform(0, 360)), float(rng.uniform(0.9, 1.4))
        else: m_, yw, sc = S.FERNS[rng.randint(len(S.FERNS))], float(rng.uniform(0, 360)), float(rng.uniform(1.1, 1.7))
        if heap is not None and j % 2 and _heap_plant(W, F, heap, m_, j, l_, half, yw, sc): continue
        _veg(W, m_, p[0], p[1], yw, sc, **({'sink': 1.5} if 'fern' in m_ else {}))
    return zt


# ---------------------------------------------------------------- a karst boulder
def karst_boulder(W, x, y, r, H, seed, name):
    """our karst tower's mesh (mv_terrain.karst_mesh: fluted fBm walls, undercut foot, peaked top, rock / moss blend) at boulder size,
    coarser (24 x 10): a limestone outcrop the jungle grew round. A clip cylinder just outside it from 60 u up (no ledge)."""
    kk = TER.karst_mesh(x, y, r, H, seed, False, W.group, n_th=24, n_t=10)
    W.keep_disc(x, y, r * 1.12, z=kk['z0'], name='boulder', h=H + 200.0)
    g = float(K.ground(x, y)[0])
    # (playtest 10) on the rock's own outline (mv_rockclip), not a cylinder in front of it
    # (playtest 14) under a summit (mv_karst.summit) the clip ends where the summit begins, closed inside the rock; before, a flat invisible lid stood 200 u
    # over the top. old_: that lid's height, still what the placing and the mounds' crest clips go by, so nothing else moves
    import mv_karst, mv_rockclip; q_ = getattr(mv_karst.finish, 'last', None); old_ = kk.get('old_top', kk['top']) + 200.0; cz_ = kk.get('cap_z')
    if q_ is None or _os.environ.get('MV_INNER_CLIPS', '0') == '1': W.clip(P.cylinder((x, y), r * 1.08, g + 60.0, old_, sides=16, mat=TER.CLIP))
    else: W.clip(mv_rockclip.fit(q_['V'], q_['F'], x, y, g + 60.0, old_ if cz_ is None else cz_ - 40.0, n=32, dz=40.0, edge=r * 1.08, edge_z=None if cz_ is None else cz_ - 110.0, end='flat' if cz_ is None else 'in')); c_ = P.cylinder((x, y), r * 1.08, g + 60.0, old_, sides=16, mat=TER.CLIP); W.solid_tris(c_[0], c_[1])
    STATS['clips'] += 1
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
# round 6 J1 (PLAN_R6 1.1 item 2, the corner cuts). (a) MV_FOOT_SEED_HASH: each FOOT edge draws from its own stream, keyed on a hash of
# its rounded end points (lengths, heights, set-backs, the wall / mound order and the piece names), so a vertex added or moved elsewhere
# never re-rolls the edges that did not change (W2 keyed them on the edge index and one shared stream: the corner cut's 4 new vertices
# reshuffled every edge after them). =0: the W2 seeding (gen 8). (b) MV_FOOT_NATURAL: the edges in layout.FOOT_NATURAL (the six corner-
# cut edges) are built natural: karst boulders (the breakers' mesh, r 150-220) every 600-800 u, set back toward the band, with rubble
# mounds between them and now and then a light ruin wall; still world meshes, so they still block vis. =0: walls and mounds as W2.
# (c) MV_FOOT_BASTION: a piece within r + 40 of a BREAKERS boulder or a CT outcrop is trimmed like karst (breaker 19 at (3800, 2300)
# straddles the NE cut 53 u inside it: it is the bastion there; clip_line may pass through it). =0: as W2.
FOOT_SEED_HASH = _os.environ.get('MV_FOOT_SEED_HASH', '1') != '0'
FOOT_NATURAL = _os.environ.get('MV_FOOT_NATURAL', '1') != '0'
FOOT_BASTION = _os.environ.get('MV_FOOT_BASTION', '1') != '0'
FOOT_BOULDER_R, FOOT_BOULDER_STEP = (150.0, 220.0), (600.0, 800.0)
# gen 10 (gen 9 check_play 1, TRIAGE A1): the STUCK pocket at the NE corner (3223, 2935) was the terrain INSIDE rubble mound
# foot_mound_6e584932_n4 (its closed frustum stands over the ground there, 149..407 over ground 198-230): the 16-u walk graph stepped
# into it over the mound's steep buried foot (a 3-cell step-off; the 4-u player-box flood from the same spots never gets in), and its
# crest clip (zt - 70 .. zt + 160 = 334..564) stopped 200-210 u under the two boulder clips beside it (763 / 774). MV_FOOT_MOUND_CLIP
# (default on): a corner-cut mound gets (a) a core clip, a frustum 20 u inside its own flanks (the noise is 16 u) from its buried base
# zb to the crest clip, so no floor is left inside it and none of it shows on the play side, and (b) its crest clip's top raised to the
# higher of zt + 160 and the clip top of any corner-cut boulder (any edge) within r + 60 of either of its ends. =0: as gen 9.
FOOT_MOUND_CLIP = _os.environ.get('MV_FOOT_MOUND_CLIP', '1') != '0'
CORE_INSET = 20.0
# gen 10 (gen 9 render check H): MV_MOUND_LOOK (default on): 3 x 3 subdivision, 16-u noise and the ground-line moss gradient in
# rubble_mound. =0: gen 9's 2 x 2, 7-u noise and base-up paint. Its noise draw is the same one, so nothing else re-rolls
MOUND_LOOK = _os.environ.get('MV_MOUND_LOOK', '1') != '0'
_NAT_BOULDERS, _NAT_MOUNDS = [], []          # foot_line: the corner-cut boulders (x, y, r, clip top) and the mounds' queued clips


def _edge_key(a, b):
    """the stream key of a FOOT edge: a hash of its rounded end points (not its index)"""
    return zlib.crc32(('foot %d %d %d %d' % (round(a[0]), round(a[1]), round(b[0]), round(b[1]))).encode()) % (2 ** 31 - 2 ** 20)


def _bastions():
    return [(float(x), float(y), float(r)) for (k, x, y, r) in BREAKERS if k == 'boulder'] + [(float(x), float(y), float(r)) for (x, y, r, h) in CT_OUTCROPS]


def _clear(xs, ys, pad=40.0):
    """open for a foot-line piece: off the river, off the karst towers and (MV_FOOT_BASTION) off the breaker boulders / CT outcrops"""
    ok = (L.water_dist(xs, ys) > L.RIVER_HW + 30.0) & (L.karst_dist(xs, ys) > 40.0)
    if FOOT_BASTION:
        for (bx, by, br) in _bastions(): ok &= np.hypot(np.asarray(xs, float) - bx, np.asarray(ys, float) - by) > br + pad
    return ok


def _trim(a, u, t, m):
    """(pass 2) the longest clear run of a piece t..t+m along a + u t, or None (under 100 u)"""
    tt_ = np.linspace(t, t + m, 33); xx_ = a[0] + u[0] * tt_; yy_ = a[1] + u[1] * tt_
    okk = _clear(xx_, yy_)
    best, cur, bs = (0, 0), 0, 0
    for q_, o_ in enumerate(okk):
        if o_:
            if cur == 0: bs = q_
            cur += 1
            if cur > best[1] - best[0]: best = (bs, bs + cur)
        else: cur = 0
    if best[1] > best[0] and tt_[best[1] - 1] - tt_[best[0]] >= 100.0: return a + u * tt_[best[0]], a + u * tt_[best[1] - 1]
    return None


def foot_natural(W, a, b, er, ek, tag):
    """(round 6 J1) a corner-cut edge in the natural style: karst boulders every 600-800 u, set back 25-50 % of r toward the band,
    rubble mounds between them (light ruin walls on about one gap in four over 300 u). -> pieces placed"""
    import mv_stock as S
    l_ = float(np.linalg.norm(b - a)); u = (b - a) / l_; out_n = np.array([u[1], -u[0]]); n_ = 0; pieces = []
    t = float(er.uniform(120.0, 260.0)); spots = []
    while t < l_ - 120.0:
        r = float(er.uniform(*FOOT_BOULDER_R)); spots.append((t, r)); t += float(er.uniform(*FOOT_BOULDER_STEP))
    ends = [0.0]
    for j, (t, r) in enumerate(spots):
        c = a + u * t + out_n * r * float(er.uniform(0.25, 0.5)); H = r * float(er.uniform(1.9, 2.2))
        ok = bool(_clear(np.array([c[0]]), np.array([c[1]]), pad=40.0 + r)[0]) and float(L.karst_dist(c[0], c[1])) > r * 0.5
        if ok:
            kk_ = karst_boulder(W, float(c[0]), float(c[1]), r, H, 7000 + (ek + j) % 9000, 'foot_boulder_%s_%d' % (tag, j))
            _NAT_BOULDERS.append((float(c[0]), float(c[1]), r, float(kk_.get('old_top', kk_['top'])) + 200.0))     # (gen 10) its clip's top (karst_boulder; since playtest 14 the old one)
            dress_boulder(W, float(c[0]), float(c[1]), r, np.random.RandomState((ek + 977 * (j + 1)) % (2 ** 31)))
            ends += [t - r * 0.85, t + r * 0.85]; n_ += 1
    ends.append(l_); gaps = []
    for j in range(0, len(ends) - 1, 2):                    # each gap between boulders in mound-sized pieces (<= 460 u, as W2's)
        g0, g1 = ends[j], ends[j + 1]; ns = max(1, int(math.ceil((g1 - g0) / 460.0)))
        gaps += [(g0 + (g1 - g0) * s_ / ns, g0 + (g1 - g0) * (s_ + 1) / ns) for s_ in range(ns)]
    for j, (t0, t1) in enumerate(gaps):
        if t1 - t0 < 60.0: continue
        q = _trim(a, u, t0, t1 - t0) if not _clear(*(a[:, None] + u[:, None] * np.linspace(t0, t1, 9)[None])).all() else (a + u * t0, a + u * t1)
        if q is None: continue
        p, qq = q; rj = np.random.RandomState((ek + 9001 + int(t0)) % (2 ** 31))
        mid = (p + qq) / 2 + out_n * float(rj.uniform(0.0, 30.0)); hl = float(np.linalg.norm(qq - p)) / 2 + 20.0
        ang = math.radians(float(rj.uniform(-4.0, 4.0))); uj = np.array([u[0] * math.cos(ang) - u[1] * math.sin(ang), u[0] * math.sin(ang) + u[1] * math.cos(ang)])
        pj, qj = mid - uj * hl, mid + uj * hl
        if hl > 170.0 and rj.uniform() < 0.25: ruin_wall(W, pj, qj, float(rj.uniform(240.0, 320.0)), rj, 'foot_wall_%s_n%d' % (tag, j), light=True)
        else: rubble_mound(W, pj, qj, float(rj.uniform(130.0, 190.0)), rj, 'foot_mound_%s_n%d' % (tag, j), clips=_NAT_MOUNDS if FOOT_MOUND_CLIP else None)
        n_ += 1
    return n_


def natural_mound_clips(W):
    """(gen 10, TRIAGE A1) the corner-cut mounds' clips, made once every corner-cut boulder is placed (a mound at an edge's end sits by the
    next edge's first boulder): the crest clip, its top raised to the highest boulder clip within r + 60 of either mound end, and the core
    clip that fills the mound's inside from its buried base. -> (clips, raised)"""
    n = up = 0
    for q in _NAT_MOUNDS:
        F, l_, half, zb, zt = q['F'], q['l'], q['half'], q['zb'], q['zt']
        top = zt + 160.0
        for (bx, by, br, bt) in _NAT_BOULDERS:
            if min(math.hypot(e[0] - bx, e[1] - by) for e in (q['a'], q['b'])) <= br + 60.0 and bt > top: top = bt
        up += top > zt + 160.0
        zc = zt - 70.0
        K.add_clip(W, fbox(F, -24.0, l_ + 24.0, -half * 0.55, half * 0.55, zc, top, TER.CLIP)); STATS['clips'] += 1; n += 1
        n += _core_clip(W, F, l_, half, q['inset'], zb, zt)
    del _NAT_MOUNDS[:]
    return n, up


def _core_clip(W, F, l_, half, inset, zb, zt):
    """(gen 10) a rubble mound's core clip: a frustum CORE_INSET inside its flanks from its buried base zb up to its crest clip's
    bottom (zt - 70), so the walk graph finds no floor inside the mound and none of it shows on the play side. -> clips made (0 / 1)"""
    zc = zt - 70.0; f = (zc - zb) / max(zt - zb, 1.0); it, is_ = inset; d = CORE_INSET
    t0, t1, s0, s1 = -20.0 + d, l_ + 20.0 - d, -half + d, half - d
    if t1 - t0 - 2 * it * f > 10.0 and s1 - s0 - 2 * is_ * f > 10.0:
        K.add_clip(W, fbox(F, t0, t1, s0, s1, zb, zc + 1.0, TER.CLIP, top=(it * f, is_ * f))); STATS['clips'] += 1
        return 1
    return 0


# gen 9 check_play 1: STUCK pocket (15,872 u2, no jump out) at the NE corner cut (3223, 2935), under / on the rubble-mound clip
# (3074, 2792, 334)-(3374, 3079, 564) between two MV_FOOT_NATURAL boulder clips (tops 763 / 774). Its 16-u cells as column runs
# (x0, y0, x1, y1), filled from the ground (196) to over both boulder clips (984): no floor is left at either level. Valid for the
# FOOT_SEED_HASH pieces of edges 11 / 12: re-derive from check_play's pocket_list after any change there
# (gen 10: kept as a backstop; MV_FOOT_MOUND_CLIP's core clip is the fix: the pocket was the inside of foot_mound_6e584932_n4)
FOOT_POCKET_FILL = [[3136, 2928, 3152, 2944], [3152, 2912, 3168, 2960], [3168, 2896, 3184, 2976], [3184, 2880, 3200, 2992],
                    [3200, 2864, 3216, 3008], [3216, 2848, 3232, 3024], [3232, 2832, 3248, 3008], [3248, 2880, 3264, 2992],
                    [3264, 2912, 3280, 2992], [3280, 2928, 3296, 2976]]
# (map join, play 1: STUCK at (4680, 1480)) the round ends of foot_mound_1ede57e7_n1 / _n2 leave a notch the old square ends filled; a rock
# shuts its mouth, so who steps down from the rock can't get out. (x0, y0, x1, y1, z0, z1), only with MOUND_WALL; derive again after a change there
MOUND_NOTCH_FILL = [[4672, 1456, 4704, 1488, 30, 200]]


def foot_line(W, rng):
    """layout.foot_lines(): walls and mounds end to end (karst and water left open: the towers are the bastions), a clip wall behind"""
    n_ = 0
    del _NAT_BOULDERS[:]; del _NAT_MOUNDS[:]
    natural = getattr(L, 'FOOT_NATURAL', set()) if FOOT_NATURAL else set()
    for i, (a, b) in enumerate(L.foot_lines()):
        ab = (tuple(map(float, a)), tuple(map(float, b)))
        a = np.asarray(a, float); b = np.asarray(b, float); l_ = float(np.linalg.norm(b - a)); u = (b - a) / l_
        out_n = np.array([u[1], -u[0]])                                # FOOT is counter-clockwise: the band is on the right
        ek = _edge_key(a, b); tag = '%08x' % ek
        er = np.random.RandomState(ek) if FOOT_SEED_HASH else rng      # (round 6 J1 a) the edge's own stream
        if ab in natural:
            n_ += foot_natural(W, a, b, er, ek, tag); continue
        t = 0.0; k = (ek % 2) if FOOT_SEED_HASH else i; same = 0; ne = 0
        while t < l_ - 30.0:
            wall = k % 2 == 0
            m = float(er.uniform(300.0, 460.0) if wall else er.uniform(200.0, 300.0))
            if l_ - t - m < 160.0: m = l_ - t
            p = a + u * t; q = a + u * (t + m); mid = (p + q) / 2
            ts = np.linspace(0, 1, 9); xs = p[0] + (q[0] - p[0]) * ts; ys = p[1] + (q[1] - p[1]) * ts
            ok_ = _clear(xs, ys)
            if not ok_.all() and ok_.any():                 # (pass 2) trim to the clear run (pass 1 dropped the piece: gaps beside K3 / K6)
                pq = _trim(a, u, t, m)
                if pq is not None: p, q = pq; ok_ = np.ones(1, bool)
            if ok_.all():
                # (W2 fix pass, review W2-R4: from the air the line read as a regular second palisade) each piece set back 0-36 u
                # toward the band and turned up to 4 degrees, its ends run on 14 u so neighbours still overlap on the play side; walls
                # and mounds no longer strictly alternate (below). Its own stream, so the line's lengths and heights stay as drawn
                rj = np.random.RandomState(((ek + 9001 + int(t)) % (2 ** 31)) if FOOT_SEED_HASH else 9001 + 31 * i + int(t)); mid = (p + q) / 2
                ang = math.radians(float(rj.uniform(-4.0, 4.0))); uj = np.array([u[0] * math.cos(ang) - u[1] * math.sin(ang), u[0] * math.sin(ang) + u[1] * math.cos(ang)])
                mid = mid + out_n * float(rj.uniform(0.0, 36.0)); hl = float(np.linalg.norm(q - p)) / 2 + 14.0
                pj, qj = mid - uj * hl, mid + uj * hl
                nm = ('%s_%d' % (tag, ne)) if FOOT_SEED_HASH else '%d' % n_
                if wall: ruin_wall(W, pj, qj, float(er.uniform(260.0, 380.0)), er, 'foot_wall_' + nm, light=True)
                else: rubble_mound(W, pj, qj, float(er.uniform(130.0, 190.0)), er, 'foot_mound_' + nm)
                n_ += 1; ne += 1
            t += m
            k = k + 1 if np.random.RandomState(((ek + 7001 + int(t)) % (2 ** 31)) if FOOT_SEED_HASH else 7001 + 31 * i + int(t)).uniform() < 0.75 or same >= 1 else k
            same = 0 if (k % 2 == 0) != wall else same + 1
    nm_, up_ = natural_mound_clips(W)
    if nm_: print('foot line (gen 10): %d corner-cut mound clips (crest + core), %d crest tops raised to a boulder clip' % (nm_, up_))
    n_clip = clip_line(W)
    if _os.environ.get('MV_FOOT_POCKET_FILL', '1') != '0':
        for (x0_, y0_, x1_, y1_) in FOOT_POCKET_FILL:
            W.clip(P.box((x0_ + 6.0, y0_ + 6.0, 190.0), (x1_ - 6.0, y1_ - 6.0, 984.0), mat=TER.CLIP)); STATS['clips'] += 1
        for (x0_, y0_, x1_, y1_, z0_, z1_) in (MOUND_NOTCH_FILL if MOUND_WALL else ()):
            W.clip(P.box((x0_ + 6.0, y0_ + 6.0, z0_), (x1_ - 6.0, y1_ - 6.0, z1_), mat=TER.CLIP)); STATS['clips'] += 1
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


# gen 11 (gen 10 render check: "near-block smear", r_court's left foreground is a cover stub 36 u from the eye): the map's stone is drawn at
# 22.7-u courses (mv_khmer.BLOCK_U, a 205-u repeat: 10 texels a unit). Cover is always seen from 30-150 u, where one course filled the
# picture, so these low blocks take 15.5-u courses (a 140-u repeat, 14.6 texels a unit; Valve draws 16). MV_COVER_BLOCK_U=22.7: as before
COVER_BLOCK_U = float(_os.environ.get('MV_COVER_BLOCK_U', '15.5'))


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
    if any(bool(L.in_paddies(*F.w(t_, s_))) for t_ in np.linspace(-4.0, ln + 4.0, 7) for s_ in (-d - 4.0, d + 4.0)): STATS['cover_skipped'] += 1; return None      # playtest 9: no end of it in a rice paddy either (40 u clear)
    if not _free(W, F, -6.0, ln + 6.0, -d - 6.0, d + 6.0, g_lo - 20.0, g_hi + 90.0): STATS['cover_skipped'] += 1; return None
    # (overhaul 6 final fix, the B-court walls shot: a stub's lowest block showed its cut underside and end on a slope) the footing goes
    # 26 u under the lowest ground along its centre line and both sides, 10 u past either end (was 18 u under the side lines only)
    g_foot = min(g_lo, min(gmin_line(F, -10.0, ln + 10.0, s) for s in (-d - 8, 0.0, d + 8)))
    zb = g_foot - 26.0; sh = []
    brng = np.random.RandomState(zlib.crc32((name + 'b').encode()) % (2 ** 31))   # (overhaul 7) bevel draws, own stream
    if kind == 'stub':
        c1 = g_hi + float(rng.uniform(30.0, 36.0)); t = 0.0
        while t < ln - 1:                                             # bottom course, full length
            m = min(float(rng.uniform(40.0, 66.0)), ln - t)
            if ln - t - m < 24.0: m = ln - t
            ds = float(rng.uniform(-3.0, 3.0)) * 0.4                 # (final fix: +-1.2 u, was +-3: the courses read as stacked boxes)
            z1_ = c1 - 1.0 + rng.uniform(-2, 2)
            sh.append(face_mats(BV.bbox(F, t + 0.5, t + m - 0.5, -d + ds, d + ds, zb, z1_, WALL_MOSS, taper=(1.5, 1.5), r=3.5, rt=3.0, rng=brng), F, WALL_MOSS, WALL_MOSS, WALL_RUIN, WALL_MOSS))
            t += m
        t = float(rng.uniform(0.0, 30.0)); stop = ln - float(rng.uniform(0.0, 50.0)); top = c1
        while t < stop - 20:                                          # top course, broken off
            m = min(float(rng.uniform(40.0, 66.0)), stop - t)
            hz = float(rng.uniform(26.0, 38.0)); ds = float(rng.uniform(-4.0, 4.0)) * 0.5
            sh.append(face_mats(BV.bbox(F, t + 0.5, t + m - 0.5, -d + 2 + ds, d - 2 + ds, c1, c1 + hz, WALL_MOSS, taper=(2.0, 2.0), r=4.0, rt=4.5, rng=brng), F, WALL_MOSS, WALL_MOSS, WALL_RUIN, WALL_MOSS))
            top = max(top, c1 + hz); t += m + float(rng.uniform(0.0, 6.0))
    else:
        top = g_hi + float(rng.uniform(48.0, 56.0))
        # (overhaul 7 mesh pass) the fallen lintel: a worn block, rounded 6 u in two steps, in the moss blend (was plain grey with
        # 3 u frustum tops: a crisp box lying in the grass)
        sh.append(face_mats(BV.bbox(F, 0.0, ln, -d, d, zb, top, LINTEL, taper=(3.0, 3.0), r=6.0, rt=6.0, seg=2, rng=brng), F, LINTEL, LINTEL, LINTEL, LINTEL))
    bu_, K.BLOCK_U = K.BLOCK_U, COVER_BLOCK_U                      # (gen 11) a finer stone on what players crouch behind (COVER_BLOCK_U)
    try:
        K.add_mesh(W, sh, paint=_paint_moss(g_lo, 40.0) if not BV.ON else
                   BV.moss(base=0.1, amp=0.3, seed=zlib.crc32(name.encode()) % 997, zb=g_lo + 8.0, rise=40.0, top=top, top_band=12.0, top_amt=0.4))
    finally: K.BLOCK_U = bu_
    K.reg_box(W, F, -4.0, ln + 4.0, -d - 4.0, d + 4.0, zb, top, name)
    W.sites.setdefault('cover', []).append([round(x, 1), round(y, 1), round(top - g_lo, 1), kind])
    # (overhaul 7 round 2) fallen chips along its feet (no collision; its own stream, so the cover draws below are unchanged)
    edge_rubble(W, F, ln, d - 1.0, name, sides=(-1, 1), big=False, t_pad=12.0, n_max=1)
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
    if bool(L.in_paddies(x, y)): return False                      # playtest 9: nobody plants rice round a wall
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
