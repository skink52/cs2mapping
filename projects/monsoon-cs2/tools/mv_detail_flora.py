"""mg_monsoon overhaul 7 round 3, world detail: wall / ledge / tree vegetation ("flora" layer). Purely visual: every prop is
solid 0 (no collision, no nav, no cover), shadows off, with a fade distance; nothing in a road's half width + 40 u, within
FLAG_R + 60 of a flag, in the bases, the paddies, the fords, the bridge or on a walk floor (World.sites surfaces).

build(W) runs at the end of mv_places.build (after mv_vines and mv_overlay), so it sees every stone mesh and prop:
  1. EDGES. Wall tops and ledges are found on the stone mask (W.stone, mv_placecheck.StoneMask: per 8-u cell the highest / lowest stone)
     and then measured on the real triangles of the world meshes (W.view_solids): a horizontal ray finds the face, a down ray the top,
     rays every few tens of units down the face its profile (where it steps out or opens), a down ray in front the drop to the
     ground / water / lower stone, an up ray that nothing overhangs the top. A piece hangs only where its whole hang lies on a face
     that holds (no step out under it, no opening), so nothing floats off the face or cuts into the stone below.
  2. FOLIAGE2 (de_ancient's hr_ancient_tropical_foliage_02 family): aztec_tropical_foliage2_edge_hanging_01/02/03 on wall tops,
     copings and ledges (origin on the top at the face, the hang down the face; their local -x is the face's outward normal), with
     aztec_tropical_foliage2_edge_01 either side and aztec_tropical_foliage2_single_vine_01/02 strands among them.
  3. ROOTS: hr_aztec_banyan_{small,medium}_roots_* over the taller drops, sized by the drop (small < 110 u, medium 110-250, the
     long ones 250 +), turned by a per-model fit (ROOT_FIT: the direction and inset that keep the most root on and near the face).
     (r3 review) only where a tree stands on the top within ROOT_TREE_R: roots with no tree read as a claw on a bare crest.
     (r4) and only over drops of ROOT_MIN_HANG (110 u) +: on a low ruin block the small spread read as a stump on the block.
  (r3 review) every wall piece also passes supported(): its own mesh points (SUP_PTS / ROOT_PTS) on, in or within 30 u of the stone;
     the ground patches are tilted to the terrain (ground_tilt).
  4. EPIPHYTES: aztex_fern_style_a/b_wall_scatter_01 hung pendant from a wall top (roll 180: flat back on the face, fronds 10-120 u
     down it). Stood upright on a face their core would be in the stone (check_world 13 tests a vertical cylinder above the origin),
     so they grow down from the lip.
  5. GROUND PATCHES: aztec_tropical_foliage2_ground_patch_01 at wall feet (tucked against the face, its core clear of the stone:
     (r4) on the mask AND on the world meshes' own triangles, core_clear(), as the mask's cells hang on how a face is triangulated),
     _ground_patch_edge_01 along path edges (road half width + 40..+120, straight side to the path).
  6. BANYAN VINES: Valve pairs each big banyan with its drape: hr_aztec_banyan_medium_0x_vines / large_01_vines at the same origin,
     angles and scale as the near-play medium / large banyans (ours stand as models/mv/foliage_banyan copies; lod_banyan maps them).
  7. FLOWERING IVY: about half of mv_vines' wall ivy (ivy02a/b/c / ivy02_pillar fitted to a face, World.exc tag 'wall'; (r4) never a
     liana's leaf clump) takes the de_anubis *_flowers0x variant (same mesh bounds; changes the model on the placed entity and on
     its World.exc entries, matched within EXC_TOL of the origin, tag kept; nothing else).
  8-11. (r5) BANK ROOTS, BRIDGE and LIMB STRANDS, ROCK PATCHES: see "(round 5, PLAN_R5 R10)" above bank_edges().
  12. (r6, PLAN_R6 V12) TIERS: ground patches, pendant ferns, two small banyans with root drapes on the tops 220 u + over the ground
     (towers 2-5, wall runs one per 300-500 u), off the landing crowns and landable tops: see "(round 6, PLAN_R6 V12)" above build().
Spacing: nothing of this layer within 70 u of an ivy drape, roots card, vine drape or liana leaf clump already on the wall; pieces are
tested against the footprints of every placed prop (kit trims, copings, rubble) so none passes through one.
Bounds (Hammer local, measured from the compiled pak01 meshes with tools/sky_meshes.mjs) are in BOUNDS; build() merges them into
the bounds table the World uses; bounds_table() gives them to the checks (mv_stock.bounds_table should merge it, as it does mv_khmer's).
MV_DETAIL_FLORA=0 turns the layer off; MV_FLORA_{EDGE,ROOTS,FERN,PATCH,VINES,FLOWERS}=0 each part; (r5) MV_FLORA_R5=0 the round-5 parts
(MV_FLORA_{BANK,BRIDGEVINE,LIMBVINE,ROCKPATCH}=0 each); (r6) MV_FLORA_TIERS=0 the tier plants.
AI-generated (Claude) for skink52, 21 Dec 2026. Generated and checked offline only (stub World on the gen-5 map); not compiled, not seen in game.
"""
import math, os
import numpy as np
import layout as L
from noise import cross
import mv_stock as S
import mv_placecheck as PCK

ON = os.environ.get('MV_DETAIL_FLORA', '1') != '0'
def _on(k): return ON and os.environ.get('MV_FLORA_' + k, '1') != '0'

AZ = 'models/props/de_aztec/hr_aztec/aztec_foliage/'
ANU = 'models/de_anubis/foliage/'
F2_HANG = [AZ + 'aztec_tropical_foliage2_edge_hanging_0%d.vmdl' % k for k in (1, 2, 3)]
F2_EDGE = AZ + 'aztec_tropical_foliage2_edge_01.vmdl'
F2_VINE = [AZ + 'aztec_tropical_foliage2_single_vine_01.vmdl', AZ + 'aztec_tropical_foliage2_single_vine_02.vmdl']
F2_PATCH = AZ + 'aztec_tropical_foliage2_ground_patch_01.vmdl'
F2_PATCH_EDGE = AZ + 'aztec_tropical_foliage2_ground_patch_edge_01.vmdl'
FERN_WALL = [AZ + 'aztex_fern_style_a_wall_scatter_01.vmdl', AZ + 'aztex_fern_style_b_wall_scatter_01.vmdl']
ROOTS_S = [AZ + 'hr_aztec_banyan_small_roots_01.vmdl']
ROOTS_M = [AZ + 'hr_aztec_banyan_medium_roots_01.vmdl', AZ + 'hr_aztec_banyan_medium_roots_03.vmdl', AZ + 'hr_aztec_banyan_small_roots_02.vmdl']
ROOTS_L = [AZ + 'hr_aztec_banyan_medium_roots_02.vmdl', AZ + 'hr_aztec_banyan_medium_roots_04.vmdl']
VINES_OF = {AZ + 'hr_aztec_banyan_medium_0%d.vmdl' % k: AZ + 'hr_aztec_banyan_medium_0%d_vines.vmdl' % k for k in (1, 2, 3)}
VINES_OF[AZ + 'hr_aztec_banyan_large_01.vmdl'] = AZ + 'hr_aztec_banyan_large_01_vines.vmdl'
FLOWERS = {ANU + 'ivy02a.vmdl': [ANU + 'ivy02a_flowers01.vmdl', ANU + 'ivy02a_flowers02.vmdl'],
           ANU + 'ivy02b.vmdl': [ANU + 'ivy02b_flowers01.vmdl', ANU + 'ivy02b_flowers02.vmdl'],
           ANU + 'ivy02c.vmdl': [ANU + 'ivy02c_flowers01.vmdl', ANU + 'ivy02c_flowers02.vmdl'],
           ANU + 'ivy02_pillar.vmdl': [ANU + 'ivy02_pillar_flowers01.vmdl']}
# (r4) of the wall ivy (World.exc tag 'wall'; gen 7a: 81 of 149 ivy, the rest liana clumps). Was 0.9 of the ivy that passed the old
# tests, which in gen 7a were nearly all liana clumps (47 of 51 swaps in the harness): about half the wall ivy flowers, as before a
# quarter or so of all ivy
FLOWER_P = 0.45
EXC_TOL = 0.6        # u: a World.exc entry (rounded to 0.1) belongs to the entity at its origin within this, per axis

# (lo, hi, LOD0 triangles): measured from pak01 (tools/sky_meshes.mjs, 21 Dec 2026), Hammer local axes (the vertex buffer's own)
_B = {
    'aztec_tropical_foliage2_edge_01': ((-5.9, -28.5, -12.2), (17.4, 27.0, 4.9), 694),
    'aztec_tropical_foliage2_edge_hanging_01': ((-4.9, -12.9, -57.6), (16.1, 15.2, 5.1), 542),
    'aztec_tropical_foliage2_edge_hanging_02': ((-7.1, -15.4, -126.4), (16.4, 17.1, 4.9), 1138),
    'aztec_tropical_foliage2_edge_hanging_03': ((-5.9, -29.4, -35.7), (19.0, 27.1, 4.9), 960),
    'aztec_tropical_foliage2_ground_patch_01': ((-30.2, -33.8, 0.1), (29.3, 25.4, 6.1), 891),
    'aztec_tropical_foliage2_ground_patch_edge_01': ((0.0, -29.9, 0.1), (35.4, 29.0, 8.3), 626),
    'aztec_tropical_foliage2_single_vine_01': ((-5.3, -5.6, -124.6), (-0.8, 6.0, 1.8), 255),
    'aztec_tropical_foliage2_single_vine_02': ((-2.5, -5.0, -69.1), (0.4, 4.9, 0.3), 159),
    'aztex_fern_style_a_wall_scatter_01': ((-9.3, -58.6, 8.9), (2.2, 45.3, 119.3), 1045),
    'aztex_fern_style_b_wall_scatter_01': ((-8.1, -36.0, 18.3), (1.4, 47.8, 103.1), 1384),
    'hr_aztec_banyan_large_01_vines': ((-218.6, -153.1, -72.2), (214.2, 306.5, 657.3), 5065),
    'hr_aztec_banyan_medium_01_vines': ((-108.5, -26.7, 34.8), (136.4, 33.6, 448.5), 2384),
    'hr_aztec_banyan_medium_02_vines': ((-59.5, -91.6, 126.2), (61.7, 29.6, 938.5), 2511),
    'hr_aztec_banyan_medium_03_vines': ((-87.1, -29.8, 145.0), (145.7, 198.8, 736.8), 3715),
    'hr_aztec_banyan_medium_roots_01': ((-81.2, -102.4, -92.2), (92.3, 90.8, 0.0), 1045),
    'hr_aztec_banyan_medium_roots_02': ((-87.7, -108.1, -231.1), (114.7, 116.8, 0.4), 1365),
    'hr_aztec_banyan_medium_roots_03': ((-80.8, -95.0, -161.4), (87.0, 90.6, 0.4), 1125),
    'hr_aztec_banyan_medium_roots_04': ((-114.2, -105.7, -244.6), (87.2, 99.3, 1.5), 1182),
    'hr_aztec_banyan_small_roots_01': ((-41.2, -37.7, -42.0), (46.6, 41.2, -0.1), 1045),
    'hr_aztec_banyan_small_roots_02': ((-55.6, -62.6, -171.1), (44.2, 30.4, 0.5), 1266),
}
BOUNDS = {}; TRIS = {}
for _m in [F2_EDGE, F2_PATCH, F2_PATCH_EDGE] + F2_HANG + F2_VINE + FERN_WALL + ROOTS_S + ROOTS_M + ROOTS_L + list(VINES_OF.values()):
    _n = _m.split('/')[-1][:-5]; BOUNDS[_m] = (_B[_n][0], _B[_n][1]); TRIS[_m] = _B[_n][2]
# ivy: the plain models' own LOD0 counts and their flowering variants' (the flowers keep the plain model's bounds entry, whatever it is)
TRIS.update({ANU + 'ivy02a.vmdl': 205, ANU + 'ivy02b.vmdl': 78, ANU + 'ivy02c.vmdl': 174, ANU + 'ivy02_pillar.vmdl': 155,
             ANU + 'ivy02a_flowers01.vmdl': 361, ANU + 'ivy02a_flowers02.vmdl': 361, ANU + 'ivy02b_flowers01.vmdl': 178,
             ANU + 'ivy02b_flowers02.vmdl': 178, ANU + 'ivy02c_flowers01.vmdl': 326, ANU + 'ivy02c_flowers02.vmdl': 326,
             ANU + 'ivy02_pillar_flowers01.vmdl': 263})
# roots over an edge: (the model's local direction (deg) that is turned onto the face's outward normal, inset of the origin behind the
# face (u)). Fit on the meshes (most hanging root within 40 u in front of the face, little beyond 60 u, nothing of the top beyond 15 u).
# These are curtains that hang on both sides of a wall: 40-80 % of the hanging part is in front, the rest is inside the stone
ROOT_FIT = {AZ + 'hr_aztec_banyan_medium_roots_01.vmdl': (235.0, 12.0), AZ + 'hr_aztec_banyan_medium_roots_02.vmdl': (230.0, 26.0),
            AZ + 'hr_aztec_banyan_medium_roots_03.vmdl': (325.0, 0.0), AZ + 'hr_aztec_banyan_medium_roots_04.vmdl': (135.0, 26.0),
            AZ + 'hr_aztec_banyan_small_roots_01.vmdl': (320.0, 4.0), AZ + 'hr_aztec_banyan_small_roots_02.vmdl': (285.0, 0.0)}
# 40 points of each root model's hanging part (local u, farthest-point sample of the pak01 mesh): the hug test turns them onto the
# face and wants each one that is in front of the stone to have stone close behind it (a curtain past a pillar's corner, or out
# over a recess, hangs in the air)
ROOT_PTS = {AZ + k: np.array(v, float) for k, v in {
    'hr_aztec_banyan_medium_roots_01.vmdl': [(39,-59,-92),(0,91,-92),(-79,-3,-92),(6,14,-27),(77,34,-92),(-27,-76,-92),(-17,23,-92),(-4,-34,-58),(44,-6,-68),(28,47,-92),(-37,-22,-92),(89,-9,-92),(-23,4,-57),(-63,33,-92),(4,-100,-92),(19,-25,-88),(-18,59,-92),(16,15,-77),(5,-22,-27),(3,-66,-83),(-53,1,-73),(49,13,-92),(-19,-46,-92),(4,43,-73),(22,-11,-50),(-16,-4,-28),(52,-13,-92),(7,65,-92),(-63,-27,-92),(-15,-23,-80),(18,-43,-70),(6,25,-56),(28,12,-55),(-40,6,-92),(18,-49,-92),(21,-3,-29),(-12,-24,-40),(67,-3,-80),(-34,15,-73),(-32,-11,-71)],
    'hr_aztec_banyan_medium_roots_02.vmdl': [(72,28,-231),(-10,-20,-30),(-38,70,-171),(60,-90,-107),(-87,-9,-106),(36,10,-133),(-31,-94,-97),(31,113,-194),(86,-25,-173),(-18,-2,-94),(17,32,-188),(20,-47,-119),(114,20,-188),(-20,23,-142),(24,-17,-69),(110,54,-227),(-14,-47,-85),(4,77,-185),(61,-28,-138),(49,4,-183),(-52,-29,-88),(-1,14,-53),(-52,10,-121),(5,-84,-102),(43,-17,-107),(7,19,-110),(20,-3,-30),(35,-68,-95),(81,8,-171),(-29,-35,-113),(-17,44,-168),(35,-108,-97),(62,33,-201),(9,-7,-134),(8,20,-155),(18,-44,-87),(-24,-3,-127),(-10,-24,-67),(8,10,-81),(42,-14,-162)],
    'hr_aztec_banyan_medium_roots_03.vmdl': [(-44,22,-161),(83,-8,-21),(-26,-87,-70),(48,60,-106),(-16,4,-29),(-21,-20,-103),(24,-58,-26),(38,14,-63),(-3,65,-136),(-79,-24,-156),(85,38,-55),(-7,-40,-61),(4,21,-99),(-30,-24,-148),(33,89,-134),(18,-10,-39),(-11,3,-134),(-15,3,-74),(-30,-49,-118),(40,31,-92),(6,33,-129),(53,-6,-32),(-5,-71,-52),(3,21,-47),(22,-32,-60),(18,45,-105),(-7,-42,-91),(64,19,-54),(-5,-21,-27),(-39,7,-139),(19,7,-81),(29,64,-124),(-22,-61,-71),(-18,5,-107),(15,10,-24),(10,-51,-45),(-9,-8,-48),(54,45,-78),(26,-8,-62),(-18,-91,-48)],
    'hr_aztec_banyan_medium_roots_04.vmdl': [(-15,95,-245),(-11,-103,-48),(70,36,-71),(-90,2,-138),(-34,-1,-43),(19,54,-157),(-108,-42,-64),(-52,57,-187),(52,-63,-54),(-26,23,-111),(32,1,-31),(-38,-56,-58),(-73,-6,-83),(26,42,-101),(84,-9,-53),(25,74,-202),(7,-40,-56),(-19,88,-200),(7,13,-65),(-38,33,-152),(46,3,-67),(-18,59,-170),(47,51,-133),(-5,33,-138),(-18,-4,-90),(2,17,-31),(-42,-25,-71),(-59,-1,-123),(-22,-30,-32),(-7,-70,-47),(-46,-88,-55),(-78,-29,-60),(-6,34,-86),(-47,8,-74),(-92,-24,-98),(24,-61,-44),(15,-24,-32),(27,-17,-60),(-1,43,-111),(-46,59,-214)],
    'hr_aztec_banyan_small_roots_01.vmdl': [(15,-11,-42),(-41,-1,-42),(2,41,-42),(-4,6,-15),(-15,-32,-42),(35,17,-42),(-16,17,-42),(10,15,-42),(-11,-8,-39),(46,-3,-42),(10,-6,-23),(1,-24,-37),(18,7,-30),(-2,13,-30),(-27,-9,-42),(30,-1,-38),(-31,12,-42),(-12,32,-42),(0,-38,-42),(-18,4,-35),(-3,21,-42),(-2,-8,-16),(35,-13,-42),(13,-27,-42),(-2,-11,-30),(-7,5,-42),(23,19,-42),(-8,2,-27),(8,4,-16),(19,4,-42),(-11,-19,-42),(6,29,-42),(17,-4,-33),(5,4,-28),(-30,2,-41),(6,-15,-36),(27,10,-42),(24,-10,-40),(-11,11,-36),(3,18,-35)],
    'hr_aztec_banyan_small_roots_02.vmdl': [(-9,27,-171),(0,-12,-39),(-45,-31,-110),(25,9,-106),(-3,-63,-70),(42,-23,-74),(-44,-1,-157),(-11,-8,-85),(-13,25,-123),(10,-31,-71),(-31,-3,-121),(15,21,-133),(20,-9,-85),(-4,0,-110),(-54,-19,-132),(-14,-43,-82),(-2,1,-61),(-22,-21,-106),(-12,24,-147),(17,-52,-68),(-9,-24,-73),(-39,-8,-139),(9,-10,-100),(4,9,-124),(38,-5,-87),(12,-10,-70),(-11,-28,-92),(2,-46,-78),(25,-24,-80),(-39,-16,-114),(4,-1,-85),(-16,-8,-117),(-6,-14,-54),(-17,-6,-100),(-1,4,-43),(-8,-10,-70),(10,-21,-81),(11,4,-103),(-18,-56,-79),(23,-2,-97)],
}.items()}
HANG = {m: -BOUNDS[m][0][2] for m in F2_HANG + F2_VINE + ROOTS_S + ROOTS_M + ROOTS_L}
FADE_F2, FADE_ROOTS, FADE_PATCH, FADE_VINES = ('2700', '3200'), ('4000', '4500'), ('2200', '2700'), ('4500', '5000')

# budget (this layer's share of overhaul 7 round 3): props and LOD0 triangles, the ivy swap's extra triangles included
# (r5) R10's parts add about 120 props and under 120 k triangles (PLAN_R5 R10 cost): the budget grows by that, only with them on
R5 = ON and os.environ.get('MV_FLORA_R5', '1') != '0'
MAX_PROPS, MAX_TRIS = (720, 770000) if R5 else (600, 650000)
CAP = dict(f2_hang=170, f2_edge=100, f2_vine=60, roots=45, fern=55, patch_wall=60, patch_path=20, banyan_vines=80,
           roots_bank=24, vine_bridge=24, vine_limb=40, patch_rock=30)
ROAD_PAD, FLAG_PAD = 40.0, 60.0
# (r3 review) hanging banyan roots only under a tree that stands on the structure / bank within this many u: on a bare wall crest they
# read from eye height as a dark claw or starfish on the coping (renders out/ov7/wf3/flora_review), roots with no tree to come from
ROOT_TREE_R = float(os.environ.get('MV_FLORA_ROOT_TREE_R', '260'))
# (r4) roots only over drops of this much: gen 7a's four were all small_roots_01 on 60-86 u ruin blocks and cover walls, where the
# flat root spread reads from eye height as a stump sitting on the block (out/ov7/wf3/flora_review/cmp_fix_roots0.png), not as roots
# hanging off a structure
ROOT_MIN_HANG = 110.0
NEAR_EXISTING = 70.0                 # off the ivy / roots / drapes already on the walls
EXIST_KEYS = ('ivy02', 'roots', 'vine_drape', 'root_tangle', 'aztec_tropical_foliage2', 'wall_scatter')

STATS = dict(edge_cells=0, candidates=0, refined=0, f2_hang=0, f2_edge=0, f2_vine=0, roots=0, fern=0, patch_wall=0, patch_path=0,
             banyan_vines=0, flowers=0, props=0, tris=0, skipped=dict(), roots_bank=0, vine_bridge=0, vine_limb=0, patch_rock=0, bank_lips=0)


def _skip(why):
    STATS['skipped'][why] = STATS['skipped'].get(why, 0) + 1


def bounds_table():
    """the bounds of this layer's models for the checks (check_play / check_world / mv_placecheck read mv_stock.bounds_table)"""
    t = dict(BOUNDS)
    for plain, fl in FLOWERS.items():
        if plain in S.STOCK:
            for f in fl: t[f] = S.STOCK[plain]
    return t


def in_temple(x, y): return math.hypot(x - L.TEMPLE[0], y - L.TEMPLE[1]) < L.TEMPLE_FOOT + 300.0


def yaw_mx(n):
    """yaw (deg) that turns the model's local -x onto the outward normal n (the foliage2 pieces and the wall ferns: wall at +x)"""
    return math.degrees(math.atan2(-n[1], -n[0]))


# ---------------------------------------------------------------- triangles of the world meshes, for rays
class TriIndex:
    def __init__(self, T, cell=32.0):
        T = np.asarray(T, np.float64).reshape(-1, 3, 3); self.T = T; self.cell = cell
        e1 = T[:, 1] - T[:, 0]; e2 = T[:, 2] - T[:, 0]; nn = np.cross(e1, e2); ln = np.linalg.norm(nn, axis=1)
        ok = ln > 1e-6; T, e1, e2, nn, ln = T[ok], e1[ok], e2[ok], nn[ok], ln[ok]
        self.T, self.e1, self.e2, self.N = T, e1, e2, nn / ln[:, None]
        lo = T.min(1); hi = T.max(1)
        i0 = np.floor(lo[:, 0] / cell).astype(np.int64); i1 = np.floor(hi[:, 0] / cell).astype(np.int64)
        j0 = np.floor(lo[:, 1] / cell).astype(np.int64); j1 = np.floor(hi[:, 1] / cell).astype(np.int64)
        ni = i1 - i0 + 1; nj = j1 - j0 + 1; n = ni * nj
        idx = np.repeat(np.arange(len(T)), n); off = np.arange(int(n.sum())) - np.repeat(np.cumsum(n) - n, n)
        ii = i0[idx] + off // nj[idx]; jj = j0[idx] + off % nj[idx]
        key = (ii + 4096) * 8192 + (jj + 4096)
        o = np.argsort(key, kind='stable'); self.keys = key[o]; self.ids = idx[o]

    def near(self, x0, y0, x1, y1):
        c = self.cell; out = []
        for i in range(int(math.floor(min(x0, x1) / c)), int(math.floor(max(x0, x1) / c)) + 1):
            k0 = (i + 4096) * 8192 + 4096
            a = np.searchsorted(self.keys, k0 + int(math.floor(min(y0, y1) / c)), 'left'); b = np.searchsorted(self.keys, k0 + int(math.floor(max(y0, y1) / c)), 'right')
            if b > a: out.append(self.ids[a:b])
        if not out: return np.zeros(0, np.int64)
        return out[0] if len(out) == 1 else np.concatenate(out)       # (duplicates do not change a nearest hit)

    def rays(self, O, d, tmax):
        """first hits of several rays with one direction d (unit) from origins O (k, 3): -> (k,) t (nan = no hit), (k, 3) normals"""
        O = np.asarray(O, float).reshape(-1, 3); d = np.asarray(d, float); P1 = O + d * tmax
        lo = np.minimum(O, P1).min(0); hi = np.maximum(O, P1).max(0)
        ids = self.near(lo[0], lo[1], hi[0], hi[1])
        tout = np.full(len(O), np.nan); nout = np.zeros((len(O), 3))
        if not len(ids): return tout, nout
        v0 = self.T[ids, 0]; e1 = self.e1[ids]; e2 = self.e2[ids]
        # cheap reject: triangles whose z range misses every ray's z range (rays here are horizontal or vertical)
        zl = np.minimum(O[:, 2], P1[:, 2]).min() - 1.0; zh = np.maximum(O[:, 2], P1[:, 2]).max() + 1.0
        tz0 = np.minimum(np.minimum(v0[:, 2], v0[:, 2] + e1[:, 2]), v0[:, 2] + e2[:, 2]); tz1 = np.maximum(np.maximum(v0[:, 2], v0[:, 2] + e1[:, 2]), v0[:, 2] + e2[:, 2])
        k_ = (tz1 >= zl) & (tz0 <= zh)
        if not k_.any(): return tout, nout
        ids, v0, e1, e2 = ids[k_], v0[k_], e1[k_], e2[k_]
        p = cross(d, e2); det = (e1 * p).sum(1); okd = np.abs(det) > 1e-9; inv = 1.0 / np.where(okd, det, 1.0)
        for r in range(len(O)):
            s = O[r] - v0; u = (s * p).sum(1) * inv; q = cross(s, e1); v = (q @ d) * inv; t = (e2 * q).sum(1) * inv
            ok = okd & (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6) & (t > 1e-4) & (t <= tmax)
            if ok.any():
                k = int(np.argmin(np.where(ok, t, 1e18))); tout[r] = t[k]; nout[r] = self.N[ids[k]]
        return tout, nout

    def ray(self, o, d, tmax):
        """first hit along o + t d (d unit), 0 < t <= tmax: (t, unit normal) or (None, None)"""
        t, n = self.rays([o], d, tmax)
        return (None, None) if np.isnan(t[0]) else (float(t[0]), n[0])


def root_hugs(TI, m, x, y, z, yaw, sc, n, gap=55.0, need=0.8):
    """the root curtain's sample points that hang in front of the stone each have stone within gap u behind them (ray toward the face)"""
    Pm = ROOT_PTS.get(m)
    if Pm is None: return True
    c, s_ = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    Pw = np.c_[x + (Pm[:, 0] * c - Pm[:, 1] * s_) * sc, y + (Pm[:, 0] * s_ + Pm[:, 1] * c) * sc, z + Pm[:, 2] * sc]
    back = np.array([-n[0], -n[1], 0.0])
    # a point is in the stone when a ray outward from it hits a back face first; simpler: cast toward the face from gap + 200 u out
    O = Pw - back * 200.0
    t, _ = TI.rays(O, back, 200.0 + gap)
    front = ~np.isnan(t) & (t < 200.0)            # stone met before the point itself: the point is behind the face (hidden), fine
    hug = ~np.isnan(t) & (t >= 200.0)             # stone within gap u behind the point
    air = np.isnan(t)                             # nothing within gap behind it: hangs in the air
    k = (~front).sum()
    return k == 0 or hug.sum() >= need * k


# (r3 review) 32 points of each wall piece's mesh (local u, farthest-point sample of the pak01 vertices, 21 Dec 2026): the support test
# turns them into the world and wants nearly all of them on, in or close to the stone. The centre-line measure alone let 23 of 73
# edge_hanging_03 (59 u wide) and 18 of 55 wall ferns hang a quarter or more of their leaves in the air past a pillar's corner or a
# short coping's end
SUP_PTS = {AZ + k: np.array(v, float) for k, v in {
    'aztec_tropical_foliage2_edge_01.vmdl': [(-1,7,-12),(10,-27,1),(3,27,3),(15,-4,3),(-3,-14,-8),(16,15,1),(-4,0,3),(2,-13,5),(-5,14,0),(-2,-27,-5),(6,7,1),(16,-16,1),(-2,20,-9),(-4,-3,-7),(5,17,1),(-1,-21,3),(4,-4,1),(15,5,2),(-2,6,-2),(-3,-8,0),(-2,21,-1),(8,-17,1),(3,-28,1),(11,-11,2),(-1,-16,-2),(9,23,1),(-5,11,-6),(-1,7,4),(-1,-20,-8),(10,11,1),(5,-23,1),(-1,18,5)],
    'aztec_tropical_foliage2_edge_hanging_01.vmdl': [(-1,7,-58),(0,-8,5),(-1,12,-22),(0,-12,-21),(4,13,1),(-2,-7,-42),(-2,10,-40),(15,-1,2),(-3,2,-10),(-1,0,-29),(-3,-11,-8),(-1,-4,-53),(-1,13,-11),(3,2,2),(-3,-3,-19),(-2,4,-47),(-3,-9,-31),(-2,9,-30),(10,7,1),(-1,-4,-2),(-1,7,-4),(7,-5,2),(-1,3,-36),(-3,6,-17),(-2,-5,-12),(-2,-13,1),(5,-11,1),(-2,4,-23),(-3,0,-42),(-2,-4,-35),(-4,13,-4),(-2,-5,-24)],
    'aztec_tropical_foliage2_edge_hanging_02.vmdl': [(-2,4,-126),(0,-8,5),(-3,17,-59),(-3,-9,-89),(-1,-12,-33),(-2,15,-18),(-3,-9,-60),(-2,13,-102),(8,12,2),(-1,12,-80),(-1,9,-40),(-2,-6,-14),(-2,-2,-111),(0,-1,-73),(16,-1,2),(-2,-5,-46),(-2,3,-26),(-4,5,0),(-6,5,-55),(-2,5,-92),(-1,10,-113),(-4,9,-69),(-2,15,-5),(-1,-6,-100),(-1,6,-11),(-2,14,-29),(-3,-1,-82),(-3,-8,-24),(-1,-15,-16),(-2,-1,-35),(-3,15,-90),(-1,12,-50)],
    'aztec_tropical_foliage2_edge_hanging_03.vmdl': [(-2,-15,-36),(3,27,3),(18,-16,2),(-1,23,-32),(-4,-1,-10),(-1,-28,-13),(16,7,1),(-1,-16,2),(-2,4,-27),(-2,20,-13),(-1,7,4),(-1,-14,-18),(-1,-27,-27),(8,-27,2),(6,-4,2),(15,20,2),(-5,-27,-2),(-4,20,-2),(-1,8,-15),(6,15,1),(-2,-4,-20),(-2,-18,-8),(8,-14,5),(-2,10,-5),(-3,25,-21),(-1,-4,-32),(-2,7,-36),(-3,27,-7),(-3,-6,-2),(7,4,2),(-4,-23,-20),(14,-1,1)],
    'aztec_tropical_foliage2_single_vine_01.vmdl': [(-2,0,-125),(-2,1,2),(-3,-2,-61),(-4,0,-93),(-2,-1,-29),(-4,5,-14),(-2,-1,-77),(-2,-1,-45),(-3,2,-109),(-2,-6,-13),(-4,5,-38),(-2,3,-54),(-3,5,-83),(-1,1,-7),(-1,-1,-19),(-1,-3,-100),(-4,-5,-52),(-1,1,-70),(-2,1,-117),(-2,-4,-39),(-2,-1,-85),(-4,5,-27),(-3,3,-64),(-2,-3,-3),(-1,1,-34),(-3,3,-103),(-1,0,-12),(-2,4,-43),(-2,-3,-67),(-3,4,-78),(-5,6,-33),(-2,2,-89)],
    'aztec_tropical_foliage2_single_vine_02.vmdl': [(0,-1,-69),(0,1,0),(-1,1,-35),(-1,-4,-18),(-1,2,-52),(-1,4,-25),(0,-1,-9),(-1,-2,-60),(0,-3,-44),(-2,-3,-28),(-1,-5,-38),(-2,2,-18),(-2,3,-40),(-2,-1,-23),(-1,-5,-33),(-1,-2,-4),(-1,2,-46),(-2,3,-30),(-2,2,-57),(-1,0,-64),(0,1,-14),(-1,-1,-49),(-1,-1,-54),(-1,-4,-9),(0,-1,-38),(-1,2,-3),(0,1,-27),(-1,2,-11),(-2,-4,-22),(-1,0,-42),(0,2,-23),(-2,0,-30)],
    'aztex_fern_style_a_wall_scatter_01.vmdl': [(-6,-20,9),(1,-2,119),(-8,42,55),(-2,-49,72),(-4,-5,59),(-3,-58,29),(-1,26,91),(-4,20,24),(-2,-37,107),(-6,-31,41),(-6,-9,91),(-2,-5,31),(-2,18,67),(-2,-25,71),(-2,-42,14),(-4,-57,93),(-1,15,45),(1,40,78),(-2,10,104),(-7,-46,53),(-6,-20,113),(-3,-33,89),(0,5,80),(0,35,32),(-2,-20,53),(1,-31,26),(1,-21,97),(0,31,47),(-1,-9,75),(1,-49,41),(-2,-7,106),(-2,-34,59)],
    'aztex_fern_style_b_wall_scatter_01.vmdl': [(-4,0,18),(1,27,103),(-5,-28,74),(-6,39,53),(-2,8,71),(-3,-30,38),(-4,23,31),(0,-6,50),(0,-21,99),(0,35,77),(-1,3,97),(-3,18,53),(-3,-36,57),(-5,-10,69),(-1,-20,23),(-4,21,82),(0,1,33),(-1,-6,84),(-8,-17,42),(-7,1,60),(0,28,43),(-4,31,65),(-1,-23,86),(-3,8,85),(-3,-21,63),(-2,-32,25),(0,13,30),(0,14,94),(-1,-18,76),(-1,20,71),(-2,26,91),(0,18,39)]}.items()}


def rot(ang):
    """check_play.rot_matrix: (pitch, yaw, roll) degrees -> 3 x 3 (local -> world)"""
    p, y, r = (math.radians(a) for a in ang)
    cp, sp, cy, sy, cr, sr = math.cos(p), math.sin(p), math.cos(y), math.sin(y), math.cos(r), math.sin(r)
    return np.array([[cp * cy, sp * sr * cy - cr * sy, sp * cr * cy + sr * sy], [cp * sy, sp * sr * sy + cr * cy, sp * cr * sy - sr * cy], [-sp, cp * sr, cp * cr]])


def supported(TI, m, x, y, z, ang, sc, n, reach=30.0, need=0.88, pts=None):
    """(r3 review) share of the model's sample points that are in the stone, or have stone within reach u behind them (toward the
    face; or 12 u under them, for leaves over the lip) or a surface within reach u under them, is at least need. A point past a corner or out over a recess has neither."""
    Pm = SUP_PTS.get(m) if pts is None else pts
    if Pm is None or TI is None: return True
    Pw = (Pm * sc) @ rot(ang).T + np.array([x, y, z])
    nv = np.array([n[0], n[1], 0.0]); nv /= max(np.linalg.norm(nv), 1e-9)
    t1, N1 = TI.rays(Pw, nv, 200.0)
    inside = ~np.isnan(t1) & ((N1 @ nv) > 0.2)
    t2, _ = TI.rays(Pw, -nv, reach)
    t3, _ = TI.rays(Pw, np.array([0.0, 0.0, -1.0]), reach)
    ok = inside | ~np.isnan(t2) | ~np.isnan(t3)
    if not ok.all():                  # leaves curling over the lip (a few u out, at or over the top): the face is just under them
        k = ~ok; t4, _ = TI.rays(Pw[k] - np.array([0.0, 0.0, 12.0]), -nv, reach); ok[k] = ~np.isnan(t4)
    return float(ok.mean()) >= need


def ground_tilt(x, y, yaw, r):
    """(r3 review) pitch / roll (deg) that lay a flat ground piece along the terrain round (x, y) (heights r u out along its local x and y),
    and the terrain height under its origin. Left level, a patch on a 15-20 deg slope held its downhill leaves 10-27 u off the ground."""
    a = math.radians(yaw); c, s_ = math.cos(a), math.sin(a)
    X = np.array([x, x + c * r, x - c * r, x - s_ * r, x + s_ * r]); Y = np.array([y, y + s_ * r, y - s_ * r, y + c * r, y - c * r])
    h = L.height(X, Y)
    sx = (h[1] - h[2]) / (2 * r); sy = (h[3] - h[4]) / (2 * r)
    return -math.degrees(math.atan(sx)), math.degrees(math.atan(sy)), float(h[0])


def water_z(x, y):
    """the water level under (x, y), -1e9 where there is none (the river and the upper river, the moat, low ground in the marsh / oxbow)"""
    yr = abs(y - float(L.river_y(x)))
    if yr < L.RIVER_HW + 40.0: return L.UPPER_WATER_Z if x < L.FALL_X else L.WATER_Z
    try:
        d = float(L.ring_dist(x, y)); d0, d1 = L.moat_band()
        if d0 - 20.0 < d < d1 + 20.0:
            lev = float(L.moat_level(x, y)[0][0])
            if not math.isnan(lev): return lev
    except Exception:
        pass
    return -1e9


def keep_out(W, x, y, pad=0.0):
    """why (x, y) may hold nothing of this layer, or None"""
    d, hw = L.road_dist(np.array([x]), np.array([y]))
    if float(d[0]) - float(hw[0]) < ROAD_PAD + pad: return 'road'
    for _, _, (fx, fy) in L.FLAGS:
        if math.hypot(x - fx, y - fy) < L.FLAG_R + FLAG_PAD + pad: return 'flag'
    if math.hypot(x - L.CT_BASE[0], y - L.CT_BASE[1]) < L.CT_PLATEAU_R + 150.0: return 'base'
    if math.hypot(x - L.T_BASE[0], y - L.T_BASE[1]) < L.T_PLATEAU_R + 150.0: return 'base'
    if bool(L.in_paddies(np.array([x]), np.array([y]))[0]): return 'paddies'
    for fx, hl in L.FORDS:
        if abs(x - fx) < hl + 120.0 and abs(y - float(L.river_y(fx))) < L.RIVER_HW + 220.0: return 'ford'
    if abs(x - L.BRIDGE_X) < 260.0 and abs(y - L.BRIDGE_Y) < L.BRIDGE_LEN / 2 + L.BRIDGE_RAMP + 150.0: return 'bridge'
    for (ix, iy, ir) in W.sites.get('interiors', ()):
        if math.hypot(x - ix, y - iy) < ir + 60.0: return 'interior'
    return None


def keep_out_many(W, X, Y, pad=0.0):
    """keep_out() for arrays: -> array of reasons ('' = free)"""
    X = np.asarray(X, float); Y = np.asarray(Y, float); why = np.full(len(X), '', object)
    def put(m, w):
        m = m & (why == ''); why[m] = w
    d, hw = L.road_dist(X, Y); put(d - hw < ROAD_PAD + pad, 'road')
    for _, _, (fx, fy) in L.FLAGS: put(np.hypot(X - fx, Y - fy) < L.FLAG_R + FLAG_PAD + pad, 'flag')
    put(np.hypot(X - L.CT_BASE[0], Y - L.CT_BASE[1]) < L.CT_PLATEAU_R + 150.0, 'base')
    put(np.hypot(X - L.T_BASE[0], Y - L.T_BASE[1]) < L.T_PLATEAU_R + 150.0, 'base')
    put(np.asarray(L.in_paddies(X, Y), bool), 'paddies')
    for fx, hl in L.FORDS: put((np.abs(X - fx) < hl + 120.0) & (np.abs(Y - float(L.river_y(fx))) < L.RIVER_HW + 220.0), 'ford')
    put((np.abs(X - L.BRIDGE_X) < 260.0) & (np.abs(Y - L.BRIDGE_Y) < L.BRIDGE_LEN / 2 + L.BRIDGE_RAMP + 150.0), 'bridge')
    for (ix, iy, ir) in W.sites.get('interiors', ()): put(np.hypot(X - ix, Y - iy) < ir + 60.0, 'interior')
    return why


def on_walk_floor(W, x, y, z, tol=20.0):
    for (x0, y0, x1, y1, zs) in W.sites.get('surfaces', ()):
        if x0 - 8 <= x <= x1 + 8 and y0 - 8 <= y <= y1 + 8 and abs(z - zs) < tol: return True
    return False


# ---------------------------------------------------------------- edges
def edge_cells(st, min_h=40.0):
    """stone-mask cells at a top edge: -> array (x, y, zt, nx, ny) (n: the outward normal of the face, from the open cells round it)"""
    zt = st.zt
    has = zt > -1e8
    I, J = np.nonzero(has)
    if not len(I): return np.zeros((0, 5))
    # the ground on a 32-u grid (layout.height is slow: one value per 4 x 4 cells, nearest)
    BI, BJ = I // 4, J // 4
    blocks = np.unique(BI * 100000 + BJ)
    bi, bj = blocks // 100000, blocks % 100000
    gb = L.height(PCK.GX0 + (bi * 4 + 2) * PCK.CELL, PCK.GY0 + (bj * 4 + 2) * PCK.CELL)
    gmap = dict(zip(blocks.tolist(), gb.tolist()))
    G = np.array([gmap[int(k)] for k in (BI * 100000 + BJ)])
    tall = zt[I, J] - G > min_h
    I, J, G = I[tall], J[tall], G[tall]
    Zt = zt[I, J]
    NX, NY = PCK.GNX, PCK.GNY
    def surf(i2, j2):
        """the top at a neighbour: its stone, else (about) the ground under the cell we stand on"""
        i2 = np.clip(i2, 0, NX - 1); j2 = np.clip(j2, 0, NY - 1)
        z2 = zt[i2, j2]
        return np.where(z2 > -1e8, np.maximum(z2, G), G)
    nx = np.zeros(len(I)); ny = np.zeros(len(I)); nopen = np.zeros(len(I))
    for di in range(-3, 4):
        for dj in range(-3, 4):
            if di == 0 and dj == 0: continue
            r = math.hypot(di, dj)
            if r > 3.2: continue
            op = surf(I + di, J + dj) < Zt - 30.0
            nx += op * di / r; ny += op * dj / r; nopen += op
    ln = np.hypot(nx, ny)
    ok = (nopen >= 3) & (ln > 1.2)
    nx = np.where(ok, nx / np.maximum(ln, 1e-9), 0); ny = np.where(ok, ny / np.maximum(ln, 1e-9), 0)
    # a real edge: 8 u out along n the top has dropped, 8 u in it holds
    o1 = surf(I + np.round(nx).astype(int), J + np.round(ny).astype(int)) < Zt - 30.0
    i1 = surf(I - np.round(nx).astype(int), J - np.round(ny).astype(int)) >= Zt - 4.0
    ok &= o1 & i1
    X = PCK.GX0 + (I + 0.5) * PCK.CELL; Y = PCK.GY0 + (J + 0.5) * PCK.CELL
    return np.stack([X[ok], Y[ok], Zt[ok], nx[ok], ny[ok]], 1)


def thin_xy(pts, sp, rng, key=None):
    order = rng.permutation(len(pts)); kept = []; grid = {}
    c = max(sp, 1.0)
    for k in order:
        p = pts[k]; kk = key(p) if key else 0
        cx, cy = int(p[0] // c), int(p[1] // c); ok = True
        for a in (cx - 1, cx, cx + 1):
            for b in (cy - 1, cy, cy + 1):
                for q in grid.get((kk, a, b), ()):
                    if (p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 < sp * sp: ok = False; break
                if not ok: break
            if not ok: break
        if ok: kept.append(p); grid.setdefault((kk, cx, cy), []).append(p)
    return kept


def seen_weight(r):
    """how much a face is seen from where people play: temple D and the B court most, the ruins and gopuras inside the foot line,
    less behind it (the freed band, the ring's inner face), the ring's outer face (the moat side: only the helicopters see it) least"""
    x, y, n = r['x'], r['y'], r['n']
    if in_temple(x, y): return 1.0
    if hasattr(L, 'in_court') and bool(np.asarray(L.in_court(np.array([x]), np.array([y]), -60.0)).ravel()[0]): return 0.9
    if hasattr(L, 'ring_dist'):
        d0 = float(np.asarray(L.ring_dist(x, y)).ravel()[0]); d1 = float(np.asarray(L.ring_dist(x + n[0] * 30.0, y + n[1] * 30.0)).ravel()[0])
        if d0 > -200.0 and d1 > d0 + 10.0: return 0.08
    if hasattr(L, 'foot_dist') and float(np.asarray(L.foot_dist(x, y)).ravel()[0]) > 0.0: return 0.35
    return 0.75


def facing(n): return int(round(math.degrees(math.atan2(n[1], n[0])) / 45.0)) % 8


def refine(TI, x, y, zt, n, g2=None):
    """measure one edge candidate on the triangles. -> dict or (None, why)"""
    n = np.array([n[0], n[1], 0.0]); n /= max(np.linalg.norm(n), 1e-9)
    z0 = zt - 8.0
    # 1 the face: from 40 u out, in along -n
    t, N = TI.ray((x + n[0] * 40.0, y + n[1] * 40.0, z0), -n, 80.0)
    if t is None: return None, 'no face'
    if abs(N[2]) > 0.35 or (N[0] * n[0] + N[1] * n[1]) < 0.6: return None, 'face not square'
    nh = np.array([N[0], N[1], 0.0]); nh /= np.linalg.norm(nh)
    ex, ey = x + n[0] * (40.0 - t), y + n[1] * (40.0 - t)
    n = nh
    # 2 the top, 8 u in (a bevelled lip is lower); flat 8..17 u in (the edge pieces lie 17 u onto it)
    dn = np.array([0, 0, -1.0]); up = np.array([0, 0, 1.0])
    tt, NN = TI.rays([(ex - n[0] * k, ey - n[1] * k, zt + 40.0) for k in (8.0, 12.0, 17.0)], dn, 80.0)
    if np.isnan(tt[0]) or NN[0][2] < 0.85: return None, 'no top'
    ztop = zt + 40.0 - float(tt[0])
    flat = bool(np.all(~np.isnan(tt)) and np.all(np.abs(zt + 40.0 - tt - ztop) < 2.5) and np.all(NN[:, 2] > 0.85))
    # 3 nothing over the top (a lintel, the next course) or over its outer side
    tu, _ = TI.rays([(ex - n[0] * 6.0, ey - n[1] * 6.0, ztop + 0.5), (ex + n[0] * 6.0, ey + n[1] * 6.0, ztop - 6.0)], up, 70.0)
    clear_up = bool(np.all(np.isnan(tu)))
    # 4 the drop in front: the first surface down from 12 / 30 u out (world mesh, ground or water)
    B = [(ex + n[0] * k, ey + n[1] * k) for k in (12.0, 30.0)]
    if g2 is None: g2 = L.height(np.array([b[0] for b in B]), np.array([b[1] for b in B]))      # (17 ms a call: batch it where you can)
    tb, _ = TI.rays([(b[0], b[1], ztop - 2.0) for b in B], dn, max(ztop - 2.0 - float(g2.min()) + 4.0, 1.0))
    below = []
    for i, (bx, by) in enumerate(B):
        g = float(g2[i]); w = water_z(bx, by)
        zb = ztop - 2.0 - tb[i] if not np.isnan(tb[i]) else g
        kind = 'world' if not np.isnan(tb[i]) and zb > g + 2.0 else 'terrain'
        if zb < g: zb = g
        if w > zb: zb, kind = w, 'water'
        below.append((zb, kind, g))
    zb, kind, g = max(below, key=lambda b: b[0])
    D = ztop - zb
    # 5 the face's profile down the drop: where it steps out (> 3 u) or opens / falls back (> 14 u)
    hang_max = D - 10.0; recess = 0
    H = []; h = 6.0
    while h < D - 6.0:
        H.append(h); h += 6.0 if h < 30.0 else 14.0
    if H:
        tf, _ = TI.rays([(ex + n[0] * 30.0, ey + n[1] * 30.0, ztop - h) for h in H], -n, 60.0)
        for h, t_ in zip(H, tf):
            f = None if np.isnan(t_) else 30.0 - t_
            if f is None or f < -14.0:
                recess += 1
                if f is None: hang_max = min(hang_max, h - (4.0 if h < 40.0 else 8.0)); break
            elif f > 3.0:
                hang_max = min(hang_max, h - 8.0); break
    return dict(x=ex, y=ey, top=ztop, n=(float(n[0]), float(n[1])), drop=D, below=kind, zb=zb, ground=g, hang=hang_max, flat=flat,
                clear=clear_up, recess=recess), None


# ---------------------------------------------------------------- the layer
class Layer:
    def __init__(self, W):
        import placer
        self.W = W; self.props = 0; self.tris = 0; self.mine = []
        self.sp = {}                                   # spacing grids per class
        self.PLx = placer.Placer(bounds=W.B)           # every placed prop that is not a tree: kit trims, copings, rubble, ivy ...
        self.exist = []                                # ivy / roots / drapes already on the walls
        self.trees = []                                # (entity, stock model, o, a, s, fademaxdist)
        self.trunks = []                               # (r3 review) every tree's origin: hanging roots go only where a tree stands above
        self.trunk_m = []                              # (r5 review) their models (bank roots: no palm)
        import lod_banyan as LB
        canon = {LB.our_model(m): m for m in LB.stock_models()}
        canon.update({v: k for k, v in getattr(W, 'lod_swap', {}).items()})
        import vmaplib as VL
        self.VL = VL
        for e in VL.new_children:
            ep = _eprops(e)
            if ep is None: continue
            cls = _ep(ep, 'classname')
            if cls not in ('prop_static', 'prop_dynamic'): continue
            m = _ep(ep, 'model') or ''
            if not m.endswith('.vmdl'): continue
            m = canon.get(m, m)
            o = tuple(e.attr('origin')[2]); a = tuple(e.attr('angles')[2]); s = tuple(e.attr('scales')[2])
            if o[2] < L.LOBBY_Z + 1000: continue
            if m in VINES_OF:
                self.trees.append((e, m, o, a, s, _ep(ep, 'fademaxdist'))); self.trunks.append(o); self.trunk_m.append(m)
                continue
            if any(k in m for k in EXIST_KEYS): self.exist.append((o[0], o[1], o[2]))
            if any(k in m for k in ('banyan', 'palm', 'rubber_tree', 'dead_tree', 'rs_jungle_tree', 'mangrove', 'nypa', 'bamboo')) and '_roots' not in m:
                if any(k in m for k in ('banyan', 'rubber_tree', 'rs_jungle_tree', 'dead_tree', 'tree')): self.trunks.append(o); self.trunk_m.append(m)
                continue
            try:
                f = self.PLx.footprint(m, o[0], o[1], o[2], a[1], s)
                f['model'] = m; self.PLx.add(f)
            except Exception:
                pass
        self.EX = np.array(self.exist, float).reshape(-1, 3)
        self.TR = np.array(self.trunks, float).reshape(-1, 3)

    def tree_above(self, x, y, ztop, r=ROOT_TREE_R):
        """(r3 review) a tree trunk within r u that stands on this top or higher (it grows on the ruin / bank the roots hang from)"""
        if not len(self.TR): return False
        d = (self.TR[:, 0] - x) ** 2 + (self.TR[:, 1] - y) ** 2
        return bool(((d < r * r) & (self.TR[:, 2] > ztop - 60.0)).any())

    # spacing
    def far(self, cls, x, y, r):
        g = self.sp.get(cls, {}); c = int(x // 256), int(y // 256)
        for a in range(c[0] - 1, c[0] + 2):
            for b in range(c[1] - 1, c[1] + 2):
                for (qx, qy) in g.get((a, b), ()):
                    if (qx - x) ** 2 + (qy - y) ** 2 < r * r: return False
        return True

    def mark(self, cls, x, y):
        self.sp.setdefault(cls, {}).setdefault((int(x // 256), int(y // 256)), []).append((x, y))

    def near_existing(self, x, y, z, r=NEAR_EXISTING):
        if not len(self.EX): return False
        d = (self.EX[:, 0] - x) ** 2 + (self.EX[:, 1] - y) ** 2
        return bool(((d < r * r) & (np.abs(self.EX[:, 2] - z) < 260.0)).any())

    def budget_ok(self, model, n=1):
        return self.props + n <= MAX_PROPS and self.tris + TRIS.get(model, 1000) * n <= MAX_TRIS

    def clash(self, model, x, y, z0, z1, yaw, hx=None, hy=None, cx=0.0, cy=0.0):
        """does a box (the model's footprint or a given local box) touch a placed prop's footprint"""
        a = math.radians(yaw); c, s_ = math.cos(a), math.sin(a)
        if hx is None:
            lo, hi = BOUNDS.get(model, ((-8, -8, 0), (8, 8, 8)))
            cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2; hx, hy = (hi[0] - lo[0]) / 2, (hi[1] - lo[1]) / 2
        f = dict(c=(x + c * cx - s_ * cy, y + s_ * cx + c * cy), h=(hx, hy), a=a, z=(z0, z1), model='probe')
        return self.PLx.hits(f) is not None

    def clash_hard(self, x, y, z0, z1, yaw, hx, hy, soft=None):
        """(round 5) clash() with a given box, plants (SOFT_KEYS: reeds, taro, ferns ... that a root curtain may lie among) not counted"""
        soft = SOFT_KEYS if soft is None else soft
        a = math.radians(yaw)
        f = dict(c=(x, y), h=(hx, hy), a=a, z=(z0, z1), model='probe')
        seen = set()
        for k in self.PLx._keys(f):
            for idx in self.PLx.grid.get(k, ()):
                if idx in seen: continue
                seen.add(idx); g = self.PLx.items[idx]
                if any(s_ in g.get('model', '') for s_ in soft): continue
                if self.PLx.overlap(f, g, self.PLx.skip_degenerate): return g
        return None

    def put(self, model, x, y, z, yaw, cls, pitch=0.0, roll=0.0, scale=1.0, fade=FADE_F2, tag='wall', **kw):
        if not self.budget_ok(model): _skip('budget'); return None
        if tag == 'wall': kw.setdefault('ring_ok', True); kw.setdefault('on_stone', True)     # hung on the stone by design (as mv_vines' ivy)
        e = self.W.prop(None, x, y, z, yaw, pitch=pitch, roll=roll, stock=model, solid='0', reg=False, scale=scale, tag=tag,
                        disableshadows='1', fademindist=fade[0], fademaxdist=fade[1], **kw)
        if e is None: _skip('World.prop refused ' + cls); return None
        self.props += 1; self.tris += TRIS.get(model, 0); STATS[cls] += 1
        self.mine.append((model, x, y, z)); self.mark(cls, x, y); self.mark('any', x, y)
        return e


def _eprops(e):
    for a in e.attrs:
        if a[0] == 'entity_properties': return a[2]
    return None


def _ep(ep, k):
    for a in ep.attrs:
        if a[0] == k: return a[2]
    return None


def _set_ep(ep, k, v):
    for a in ep.attrs:
        if a[0] == k: a[2] = v; return True
    return False


def scatter_ok(W, model, x, y, z, sc, yaw):
    """mv_placecheck check 13's own test (core cylinder over the origin, no margin) on the stone mask"""
    lo, hi = BOUNDS[model]
    r, h = PCK.core(model, lo, hi, (sc, sc, sc))
    for dx, dy in PCK.core_centres(model, lo, hi, (sc, sc, sc), yaw):
        if W.stone.hit(x + dx, y + dy, r, z, z + h, 0.0): return False
    return True


# (r4) check_world 13 found 3 gen-7a ground patches with their core in a wall foot that this layer's own mask test had passed. The
# mask is per 8-u cell and depends on how a face is cut into triangles: mask_from_faces drops a triangle whose centroid stands more than
# 2 u over the ground under it (footings), so a long wall face split two ways (here by the generator, there by the vmap's half-edge
# loops) keeps a different half; a near-vertical side only marks the cells whose centres its sliver covers. At (2069, 4330) the
# chamfer of a battered plinth 6-9 u over the ground was in the check's mask and not in ours. core_clear() tests the core cylinder
# against the world meshes' own triangles instead (any solid world mesh, so it is at least as strict), with CORE_REACH for the
# check's cell rounding (it counts cell centres within r + 4 u, a cell being 8 u)
CORE_REACH = 10.0


def _clip_slab(t, z0, z1):
    """the part of triangle t (3, 3) between z0 and z1: polygon (k, 3) or None"""
    P = [np.asarray(p, float) for p in t]
    for zc, keep_above in ((z0, True), (z1, False)):
        out = []
        for k in range(len(P)):
            a, b = P[k], P[(k + 1) % len(P)]
            ia = (a[2] >= zc) if keep_above else (a[2] <= zc); ib = (b[2] >= zc) if keep_above else (b[2] <= zc)
            if ia: out.append(a)
            if ia != ib:
                s = (zc - a[2]) / (b[2] - a[2]); out.append(a + (b - a) * s)
        P = out
        if not P: return None
    return np.array(P)


def _dist2d(Pl, x, y):
    """xy distance from (x, y) to polygon Pl (k, 3): 0 inside"""
    q = Pl[:, :2]; n = len(q); inside = False; d = 1e18
    for k in range(n):
        a, b = q[k], q[(k + 1) % n]; ab = b - a; L2 = float(ab @ ab)
        s = 0.0 if L2 < 1e-12 else min(max(((x - a[0]) * ab[0] + (y - a[1]) * ab[1]) / L2, 0.0), 1.0)
        d = min(d, math.hypot(a[0] + ab[0] * s - x, a[1] + ab[1] * s - y))
        if (a[1] > y) != (b[1] > y) and x < a[0] + (y - a[1]) * ab[0] / (b[1] - a[1]): inside = not inside
    return 0.0 if inside and n >= 3 else d


def core_clear(TI, model, x, y, z, sc, yaw, reach=CORE_REACH):
    """(r4) no world-mesh triangle crosses check 13's core cylinder (mv_placecheck.core / core_centres: from z + 2 to z + h) within
    its radius + reach"""
    if TI is None: return True
    lo, hi = BOUNDS[model]
    r, h = PCK.core(model, lo, hi, (sc, sc, sc)); R = r + reach; z0, z1 = z + 2.0, z + h
    for dx, dy in PCK.core_centres(model, lo, hi, (sc, sc, sc), yaw):
        cx, cy = x + dx, y + dy
        ids = TI.near(cx - R, cy - R, cx + R, cy + R)
        if not len(ids): continue
        T = TI.T[np.unique(ids)]
        k = (T[:, :, 2].max(1) > z0) & (T[:, :, 2].min(1) < z1) & (T[:, :, 0].max(1) > cx - R) & (T[:, :, 0].min(1) < cx + R) & \
            (T[:, :, 1].max(1) > cy - R) & (T[:, :, 1].min(1) < cy + R)
        for t in T[k]:
            Pl = _clip_slab(t, z0, z1)
            if Pl is not None and _dist2d(Pl, cx, cy) <= R: return False
    return True


def wall_pieces(W, Ly, rng):
    TI = Ly.TI
    E = edge_cells(W.stone, 40.0); STATS['edge_cells'] = len(E)
    if not len(E): return []
    pts = [tuple(p) for p in E]
    keep = thin_xy(pts, 26.0, rng, key=lambda p: facing((p[3], p[4])))
    STATS['candidates'] = len(keep)
    C = []
    K = np.array(keep, float)
    KO = keep_out_many(W, K[:, 0], K[:, 1])
    K = K[KO == ''] ; [_skip('edge: ' + w) for w in KO[KO != '']]
    # the ground 12 and 30 u in front of each face (the cell is within ~6 u of it): one layout.height call
    GB = L.height(np.concatenate([K[:, 0] + K[:, 3] * 14.0, K[:, 0] + K[:, 3] * 32.0]), np.concatenate([K[:, 1] + K[:, 4] * 14.0, K[:, 1] + K[:, 4] * 32.0]))
    GB = np.stack([GB[:len(K)], GB[len(K):]], 1)
    for q, (x, y, zt, nx, ny) in enumerate(K):
        r, why = refine(TI, x, y, zt, (nx, ny), g2=GB[q])
        if r is None: _skip('edge: ' + why); continue
        if r['drop'] < 40.0: _skip('edge: low drop'); continue
        if on_walk_floor(W, r['x'], r['y'], r['top']): _skip('edge: walk floor'); continue
        r['temple'] = in_temple(r['x'], r['y']); r['vis'] = seen_weight(r)
        C.append(r)
    STATS['refined'] = len(C)
    order = rng.permutation(len(C))
    C = [C[k] for k in order]
    out = []

    def common_ok(r, x, y, z, model):
        if keep_out(W, x, y): _skip('piece: keep-out'); return False
        if Ly.near_existing(x, y, z): _skip('piece: near ivy / roots'); return False
        return True

    # ---- roots over the taller drops (big structures first)
    if _on('ROOTS'):
        for r in sorted(C, key=lambda r: -min(r['drop'], 400.0) * r['vis'] * (1.0 + 0.5 * rng.uniform())):
            if STATS['roots'] >= CAP['roots']: break
            if not r['clear'] or r['hang'] < 50.0: continue
            if rng.uniform() > r['vis']: continue
            if r['hang'] < ROOT_MIN_HANG: _skip('roots: drop too low'); continue
            if not Ly.far('roots', r['x'], r['y'], 300.0 if r['temple'] else 420.0) or not Ly.far('any', r['x'], r['y'], 90.0): continue
            hm = r['hang']
            pool = ROOTS_L if hm >= 250.0 else ROOTS_M if hm >= 110.0 else ROOTS_S
            m = pool[rng.randint(len(pool))]
            sc = float(np.clip(rng.uniform(0.85, 1.15), 0.7, hm / HANG[m]))
            if sc < 0.7: continue
            a0, inset = ROOT_FIT[m]; n = r['n']
            yaw = math.degrees(math.atan2(n[1], n[0])) - a0
            x, y = r['x'] - n[0] * inset * sc, r['y'] - n[1] * inset * sc
            z = r['top'] - 1.0
            if not common_ok(r, x, y, z, m): continue
            if not Ly.tree_above(r['x'], r['y'], r['top']): _skip('roots: no tree above'); continue
            if not root_hugs(TI, m, x, y, z, yaw, sc, n): _skip('roots: hangs in the air'); continue
            if not supported(TI, m, x, y, z, (0.0, yaw, 0.0), sc, n, need=0.8, pts=ROOT_PTS[m]): _skip('roots: hangs in the air (2)'); continue
            # the hanging part's column in front of the face must touch no placed prop (trims, panels)
            yw = math.degrees(math.atan2(n[1], n[0]))
            if Ly.clash(m, r['x'] + n[0] * 20.0, r['y'] + n[1] * 20.0, z - HANG[m] * sc, z - 6.0, yw, hx=20.0, hy=70.0 * sc): _skip('roots: prop on the face'); continue
            if Ly.put(m, x, y, z, yaw, 'roots', scale=sc, fade=FADE_ROOTS) is not None: out.append(('roots', r))
    # ---- foliage2 clusters: one hanging piece, edge pieces either side, single vines among them
    if _on('EDGE'):
        for r in C:
            if STATS['f2_hang'] >= CAP['f2_hang']: break
            if not r['clear'] or not r['flat'] or r['hang'] < 30.0: continue
            if rng.uniform() > r['vis']: continue
            if not Ly.far('f2_hang', r['x'], r['y'], 150.0 if r['temple'] else 240.0) or not Ly.far('any', r['x'], r['y'], 55.0): continue
            hm = r['hang']; n = r['n']; t_ = (-n[1], n[0])
            ok_m = [m for m in F2_HANG if HANG[m] * 0.8 <= hm]
            if not ok_m: continue
            w = np.array([{0: 1.0, 1: 1.3, 2: 0.8}[F2_HANG.index(m)] for m in ok_m]); w /= w.sum()
            m = ok_m[int(rng.choice(len(ok_m), p=w))]
            sc = float(min(rng.uniform(0.85, 1.25), hm / HANG[m]))
            yaw = yaw_mx(n) + rng.uniform(-5, 5)
            x, y, z = r['x'] - n[0] * 0.5, r['y'] - n[1] * 0.5, r['top'] + 0.3
            if not common_ok(r, x, y, z, m): continue
            if not scatter_ok(W, m, x, y, z, sc, yaw): _skip('f2: core in stone'); continue
            lo, hi = BOUNDS[m]
            if Ly.clash(m, x, y, z - HANG[m] * sc, z + 5.0, yaw, hx=(hi[0] - lo[0]) / 2 * sc, hy=(hi[1] - lo[1]) / 2 * sc,
                        cx=(lo[0] + hi[0]) / 2 * sc, cy=(lo[1] + hi[1]) / 2 * sc): _skip('f2: prop on the face'); continue
            if not supported(TI, m, x, y, z, (0.0, yaw, 0.0), sc, n): _skip('f2: leaves in the air'); continue
            if Ly.put(m, x, y, z, yaw, 'f2_hang', scale=sc) is None: continue
            out.append(('f2_hang', r))
            # edge pieces either side (where the top and face hold there too)
            for side in (-1.0, 1.0):
                if STATS['f2_edge'] >= CAP['f2_edge'] or rng.uniform() < 0.35: continue
                s2 = float(rng.uniform(0.8, 1.15)); dl = side * (rng.uniform(34.0, 48.0) + 12.0 * sc)
                r2, why = refine(Ly.TI, r['x'] + t_[0] * dl + n[0] * 4.0, r['y'] + t_[1] * dl + n[1] * 4.0, r['top'] + 8.0, n, g2=np.array([r['ground'], r['ground']]))
                if r2 is None or not r2['flat'] or not r2['clear'] or abs(r2['top'] - r['top']) > 3.0 or r2['hang'] < 14.0: _skip('f2 edge: edge does not hold'); continue
                x2, y2, z2 = r2['x'] - r2['n'][0] * 0.5, r2['y'] - r2['n'][1] * 0.5, r2['top'] + 0.3
                yaw2 = yaw_mx(r2['n']) + rng.uniform(-6, 6)
                if keep_out(W, x2, y2) or Ly.near_existing(x2, y2, z2): continue
                if not scatter_ok(W, F2_EDGE, x2, y2, z2, s2, yaw2): _skip('f2 edge: core in stone'); continue
                lo, hi = BOUNDS[F2_EDGE]
                if Ly.clash(F2_EDGE, x2, y2, z2 - 14.0, z2 + 5.0, yaw2, hx=(hi[0] - lo[0]) / 2 * s2, hy=(hi[1] - lo[1]) / 2 * s2,
                            cx=(lo[0] + hi[0]) / 2 * s2, cy=(lo[1] + hi[1]) / 2 * s2): continue
                if not supported(TI, F2_EDGE, x2, y2, z2, (0.0, yaw2, 0.0), s2, r2['n']): _skip('f2 edge: leaves in the air'); continue
                Ly.put(F2_EDGE, x2, y2, z2, yaw2, 'f2_edge', scale=s2)
            # single vines in twos and threes beside the hanging piece, on drops of 90 u and more
            if _on('VINE1') and r['hang'] >= 80.0 and STATS['f2_vine'] < CAP['f2_vine'] and rng.uniform() < 0.55:
                for k in range(rng.randint(2, 4)):
                    if STATS['f2_vine'] >= CAP['f2_vine']: break
                    mv = F2_VINE[rng.randint(2)]
                    sv = float(min(rng.uniform(0.8, 1.3), (r['hang'] - 6.0) / HANG[mv]))
                    if sv < 0.6: continue
                    dl = (1 if k % 2 else -1) * rng.uniform(16.0, 34.0) * (1 + k // 2)
                    xv, yv = r['x'] + t_[0] * dl - n[0] * 0.3, r['y'] + t_[1] * dl - n[1] * 0.3
                    r3, _ = refine(Ly.TI, xv + n[0] * 4.0, yv + n[1] * 4.0, r['top'] + 8.0, n, g2=np.array([r['ground'], r['ground']]))
                    if r3 is None or abs(r3['top'] - r['top']) > 3.0 or r3['hang'] < HANG[mv] * sv or not r3['clear']: continue
                    if keep_out(W, r3['x'], r3['y']): continue
                    # (r3 review) the strand on the face, clear of kit trims / panels on it, and not off a corner into the air
                    xv, yv, zv, yv_ = r3['x'] - r3['n'][0] * 0.3, r3['y'] - r3['n'][1] * 0.3, r3['top'] + 0.2, yaw_mx(r3['n']) + rng.uniform(-20, 20)
                    if Ly.clash(mv, xv, yv, zv - HANG[mv] * sv, zv - 4.0, yv_, hx=6.0 * sv, hy=6.0 * sv): _skip('f2 vine: prop on the face'); continue
                    if not supported(TI, mv, xv, yv, zv, (0.0, yv_, 0.0), sv, r3['n']): _skip('f2 vine: in the air'); continue
                    Ly.put(mv, xv, yv, zv, yv_, 'f2_vine', scale=sv)
    # ---- pendant wall ferns
    if _on('FERN'):
        for r in C:
            if STATS['fern'] >= CAP['fern']: break
            if not r['clear'] or not r['flat'] or r['hang'] < 125.0: continue
            if rng.uniform() > r['vis']: continue
            if not Ly.far('fern', r['x'], r['y'], 220.0 if r['temple'] else 360.0) or not Ly.far('any', r['x'], r['y'], 70.0): continue
            m = FERN_WALL[rng.randint(2)]; lo, hi = BOUNDS[m]
            sc = float(min(rng.uniform(0.8, 1.15), (r['hang'] - 4.0) / hi[2]))
            n = r['n']; yaw = yaw_mx(n) + rng.uniform(-4, 4)
            # roll 180: local z down, y mirrored, x (the flat back at +x 1.4-2.2) unchanged: the back 0.5 u off the face
            x, y, z = r['x'] + n[0] * (hi[0] * sc + 0.5), r['y'] + n[1] * (hi[0] * sc + 0.5), r['top'] - 0.5
            if not common_ok(r, x, y, z, m): continue
            if not scatter_ok(W, m, x, y, z, sc, yaw): _skip('fern: core in stone'); continue
            if Ly.clash(m, x, y, z - hi[2] * sc, z - lo[2] * sc, yaw, hx=(hi[0] - lo[0]) / 2 * sc, hy=(hi[1] - lo[1]) / 2 * sc,
                        cx=(lo[0] + hi[0]) / 2 * sc, cy=-(lo[1] + hi[1]) / 2 * sc): _skip('fern: prop on the face'); continue
            if not supported(TI, m, x, y, z, (0.0, yaw, 180.0), sc, n): _skip('fern: fronds in the air'); continue
            if Ly.put(m, x, y, z, yaw, 'fern', roll=180.0, scale=sc) is not None: out.append(('fern', r))
    # ---- ground patches at wall feet (the foot of the same faces, where the ground in front is open terrain)
    if _on('PATCH'):
        lo, hi = BOUNDS[F2_PATCH]
        P = []
        for r in C:
            if r['below'] != 'terrain' or r['drop'] < 50.0: continue
            if rng.uniform() > r['vis']: continue
            n = r['n']; sc = float(rng.uniform(0.8, 1.2))
            rc, _ = PCK.core(F2_PATCH, lo, hi, (sc, sc, sc))
            dist = rc + CORE_REACH + 2.0 + rng.uniform(0.0, 6.0)     # (r4) out past core_clear's reach (was rc + 6..12)
            P.append((r, sc, r['x'] + n[0] * dist, r['y'] + n[1] * dist, float(rng.uniform(0, 360))))
        if P:
            X = np.array([p[2] for p in P]); Y = np.array([p[3] for p in P])
            Gs = L.height(np.concatenate([X, X + 8, X - 8, X, X]), np.concatenate([Y, Y, Y, Y + 8, Y - 8])).reshape(5, -1)
            SL = np.degrees(np.arctan(np.hypot(Gs[1] - Gs[2], Gs[3] - Gs[4]) / 16.0))
            KO = keep_out_many(W, X, Y, 30.0)
        for k, (r, sc, x, y, yaw) in enumerate(P):
            if STATS['patch_wall'] >= CAP['patch_wall']: break
            g = float(Gs[0][k])
            if abs(g - r['ground']) > 10.0 or water_z(x, y) > g - 4.0: _skip('patch: not on open ground'); continue
            if SL[k] > 22.0: _skip('patch: slope'); continue
            if KO[k] or not Ly.far('patch', x, y, 160.0 if r['temple'] else 260.0): continue
            tb, _ = Ly.TI.ray((x, y, g + 60.0), np.array([0, 0, -1.0]), 70.0)
            if tb is not None and g + 60.0 - tb > g + 1.5: _skip('patch: on a world mesh'); continue
            if on_walk_floor(W, x, y, g): continue
            if not scatter_ok(W, F2_PATCH, x, y, g - 1.0, sc, yaw): _skip('patch: core in stone'); continue
            if not core_clear(Ly.TI, F2_PATCH, x, y, g - 1.0, sc, yaw): _skip('patch: core at a wall mesh'); continue
            if Ly.clash(F2_PATCH, x, y, g - 2.0, g + 8.0, yaw, hx=30.0 * sc, hy=30.0 * sc): _skip('patch: prop there'); continue
            W.dressing, d0 = True, W.dressing          # the walls' own dressing: core out of the stone, no extra margin (World.stone_keep)
            try:
                pt, rl, _ = ground_tilt(x, y, yaw, 22.0 * sc)
                e = Ly.put(F2_PATCH, x, y, g - 1.0, yaw, 'patch_wall', pitch=pt, roll=rl, scale=sc, fade=FADE_PATCH, tag=None)
            finally:
                W.dressing = d0
            if e is not None: Ly.mark('patch', x, y)
    return out


def path_patches(W, Ly, rng):
    """ground_patch_edge_01 along path edges: straight side toward the path, half width + 40 .. + 120 out"""
    lo, hi = BOUNDS[F2_PATCH_EDGE]
    for hw, pts in L.ROADS:
        P = np.asarray(pts, float)
        seg = np.linalg.norm(np.diff(P, axis=0), axis=1); s_tot = float(seg.sum())
        for s in np.arange(rng.uniform(0, 300), s_tot, 300.0):
            if STATS['patch_path'] >= CAP['patch_path']: return
            if rng.uniform() < 0.45: continue
            k = int(np.searchsorted(np.cumsum(seg), s)); k = min(k, len(seg) - 1)
            t = (s - (np.cumsum(seg)[k] - seg[k])) / max(seg[k], 1e-6)
            a = P[k] + (P[k + 1] - P[k]) * t; u = (P[k + 1] - P[k]) / max(seg[k], 1e-6); nrm = np.array([-u[1], u[0]]) * (1 if rng.uniform() < 0.5 else -1)
            off = hw + ROAD_PAD + 6.0 + rng.uniform(0.0, 50.0)
            x, y = float(a[0] + nrm[0] * off), float(a[1] + nrm[1] * off)
            if keep_out(W, x, y): continue
            g = float(L.height(np.array([x]), np.array([y]))[0])
            if water_z(x, y) > g - 4.0 or on_walk_floor(W, x, y, g): continue
            if not Ly.far('patch', x, y, 200.0): continue
            yaw = math.degrees(math.atan2(nrm[1], nrm[0]))          # local +x (away from the straight side at x 0) away from the path
            sc = float(rng.uniform(0.85, 1.2))
            if not scatter_ok(W, F2_PATCH_EDGE, x, y, g - 1.0, sc, yaw): continue
            if not core_clear(Ly.TI, F2_PATCH_EDGE, x, y, g - 1.0, sc, yaw): _skip('patch edge: core at a wall mesh'); continue
            if Ly.clash(F2_PATCH_EDGE, x, y, g - 2.0, g + 9.0, yaw): continue
            pt, rl, _ = ground_tilt(x + math.cos(math.radians(yaw)) * 17.0 * sc, y + math.sin(math.radians(yaw)) * 17.0 * sc, yaw, 18.0 * sc)
            if abs(pt) > 22.0 or abs(rl) > 22.0: continue
            if Ly.put(F2_PATCH_EDGE, x, y, g - 1.0, yaw, 'patch_path', pitch=pt, roll=rl, scale=sc, fade=FADE_PATCH, tag=None) is not None: Ly.mark('patch', x, y)


def banyan_vines(W, Ly, rng):
    """the *_vines drape of each near-play medium / large banyan, nearest to where people walk first, as the budget allows"""
    rows = []
    for (e, m, o, a, s, fmax) in Ly.trees:
        x, y = o[0], o[1]
        dflag = min(math.hypot(x - fx, y - fy) for _, _, (fx, fy) in L.FLAGS)
        d, hw = L.road_dist(np.array([x]), np.array([y]))
        rows.append((min(dflag - L.FLAG_R, float(d[0] - hw[0])), e, m, o, a, s, fmax))
    rows.sort(key=lambda r: r[0])
    for (dp, e, m, o, a, s, fmax) in rows:
        if STATS['banyan_vines'] >= CAP['banyan_vines']: break
        if dp > 2600.0: break
        vm = VINES_OF[m]
        if not Ly.budget_ok(vm): continue
        x, y, z = o
        lo, hi = BOUNDS[vm]; yw = math.radians(a[1]); c, s_ = math.cos(yw), math.sin(yw)
        # every point of the drape's footprint off the keep-outs (roads + 40, flags + 60 ...)
        pts = [(lx * s[0], ly * s[1]) for lx in (lo[0], 0.5 * (lo[0] + hi[0]), hi[0]) for ly in (lo[1], 0.5 * (lo[1] + hi[1]), hi[1])]
        bad = next((w for w in (keep_out(W, x + c * px - s_ * py, y + s_ * px + c * py) for px, py in pts) if w), None)
        if bad: _skip('banyan vines: ' + bad); continue
        try:
            fm = float(fmax) if fmax not in (None, '', '0', '-1') else None
        except ValueError:
            fm = None
        fade = FADE_VINES if fm is None or fm >= float(FADE_VINES[1]) else ('%g' % max(fm - 500.0, 0.0), '%g' % fm)
        if Ly.put(vm, x, y, z, a[1], 'banyan_vines', pitch=a[0], roll=a[2], scale=tuple(s), fade=fade, tag='tree', ring_ok=True) is None: continue


def flower_swap(W, Ly, rng):
    """about FLOWER_P of the wall ivy props -> their flowering variant (same bounds); the World.exc entry follows the model.
    (r4) Only ivy that mv_vines fitted to a wall face (its World.exc entry tagged 'wall'): a liana's leaf clump ('liana') or a drape
    of the old path ('hanging') keeps its plain model. The entry is found within EXC_TOL of the entity's origin, not on rounded keys:
    gen 7a's two swapped clumps had y 1639.5 in W.exc and 1639.47 on the entity (1640 against 1639), so no entry matched, the
    'hanging' / 'liana' test saw nothing, the entry kept the plain model and check_world 2 / check_play 6 read the flowers untagged
    (off the ground 260 / 240 u, floating 170 u)."""
    exc = {}
    for i, ex in enumerate(W.exc):
        exc.setdefault(ex[0], []).append(i)
    for e in Ly.VL.new_children:
        ep = _eprops(e)
        if ep is None or _ep(ep, 'classname') != 'prop_static': continue
        m = _ep(ep, 'model') or ''
        if m not in FLOWERS: continue
        o = e.attr('origin')[2]
        h = (int(abs(o[0] * 13.7 + o[1] * 7.3 + o[2] * 3.1)) * 2654435761) % (1 << 32) / float(1 << 32)     # stable per spot
        if h >= FLOWER_P: continue
        ix = [i for i in exc.get(m, ()) if abs(W.exc[i][1] - o[0]) <= EXC_TOL and abs(W.exc[i][2] - o[1]) <= EXC_TOL and abs(W.exc[i][3] - o[2]) <= EXC_TOL]
        tags = {W.exc[i][4] if len(W.exc[i]) > 4 else '' for i in ix}
        if not ix: _skip('flowers: ivy not listed'); continue
        if tags != {'wall'}: _skip('flowers: not wall ivy (%s)' % '/'.join(sorted(t for t in tags if t != 'wall') or ['?'])); continue
        # check 13 skips ivy (mv_placecheck.SCATTER_SKIP 'de_anubis/foliage/ivy', the flowers included): wall ivy lies on the stone by
        # design, so its core is only tested if the check would test the flowering model
        st = S.STOCK.get(m)
        if st is not None and getattr(W, 'stone', None) is not None and PCK.is_scatter(FLOWERS[m][0]):
            try:
                a = e.attr('angles')[2]; scl = e.attr('scales')[2]; sc_ = (float(scl[0]), float(scl[1]), float(scl[2]))
            except Exception:
                a, sc_ = (0.0, 0.0, 0.0), (1.0, 1.0, 1.0)
            r_, h_ = PCK.core(m, st[0], st[1], sc_)
            if any(W.stone.hit(o[0] + dx, o[1] + dy, r_, o[2], o[2] + h_, 0.0) for dx, dy in PCK.core_centres(m, st[0], st[1], sc_, float(a[1]))):
                _skip('flowers: ivy core in stone'); continue
        fl = FLOWERS[m]; nm = fl[int(h / FLOWER_P * len(fl)) % len(fl)]
        dt = TRIS[nm] - TRIS[m]
        if Ly.tris + dt > MAX_TRIS: break
        _set_ep(ep, 'model', nm)
        for i in ix: W.exc[i][0] = nm                  # (its tag stays 'wall')
        W.count[m] = W.count.get(m, 1) - 1; W.count[nm] = W.count.get(nm, 0) + 1
        Ly.tris += dt; STATS['flowers'] += 1


# ---------------------------------------------------------------- (round 5, PLAN_R5 R10) ledge and bank detail
# DICE's "vines along meshes, moss planes on rocks" and the ruin-overgrowth rule that roots come from a tree: four more parts, each
# solid 0, shadows off, out of the keep-outs (the strands under the bridge deck hang outside its walk floor and test only the flag
# keep-out, see BRIDGE_IN_FLAG), each with its own RandomState so the parts above keep every placement they had:
#   - BANK ROOTS: hr_aztec_banyan_*_roots from a tree on the river bank down the bank into the water: the lip BANK_MIN_SEEN u or more
#     over the water, the bank BANK_MIN_SLOPE deg or steeper, a tree on the bank top within ROOT_TREE_R; the curtain is tilted down
#     the slope and must lie on it (bank_pose: BANK_FIT of its visible sample points within 24 u of the bank or the water). These
#     are the roots ROOT_MIN_HANG left out of gen 7a (no tree stands over a stone drop of 110 u +): a bank under a tree is where
#     roots read;
#   - BRIDGE STRANDS: single_vine under the truss spans' outer edges, over the water, their tips BRIDGE_TIP u over it;
#   - LIMB STRANDS: single_vine from the bark undersides of the near-play banyans' limbs 250-450 u up (the model's own triangles,
#     mv_open_edges' mesh cache), hanging free (no limb or world mesh under them), tips LIMB_CLEAR u or more over the ground;
#   - ROCK PATCHES: ground_patch_01 on the flat crowns of the boulders by the falls and the river: the carved stair / river rock
#     props (their own mesh: the patch rests on it, tag 'stack') and the world-mesh boulders (an isolated stone mass on the mask,
#     core_clear and check 13's own test at the crown, tag 'rock').
# MV_FLORA_R5=0 turns all four off (and the budget back to 600 / 650 k); MV_FLORA_{BANK,BRIDGEVINE,LIMBVINE,ROCKPATCH}=0 each part.
BANK_MIN_SEEN = 30.0       # the lip over the water (PLAN_R5 asked 60 u: gen 7a has 142 such lips and none under a tree; its banks
BANK_MIN_SLOPE = 22.0      # stand 35-45 u at 25-35 deg) and the bank's slope from the waterline to the lip
BANK_FIT = 0.8             # bank_pose's score a curtain needs
# (r5 review) the de_anubis palm_tree_* count as trunks (their names hold 'tree'): 6 of the harness's 15 bank curtains had only a palm
# by them, banyan aerial roots out of a palm. The bank tree must be no palm; MV_FLORA_BANK_NO_PALM=0: any trunk, as first built
BANK_NO_PALM = os.environ.get('MV_FLORA_BANK_NO_PALM', '1') != '0'
# (r5 review) the patch mesh reaches 36 u from its origin (bounds -30..29, -34..25 at scale 1) but the crown test probed 18 u x scale:
# the outer ring hung up to 100 u over the boulders' sides (6 % of its vertices 6 u + off the support, 4 of 23 over 10 %). The flat
# test stays at 18 u x scale and _rim() adds 12 points at PATCH_RR x scale that must each meet the rock no more than PATCH_DROP under
# the patch base (a rounded crown is fine, an edge over the side is not); MV_FLORA_PATCH_FULL=0: the 18-u test only, as first built
PATCH_FULL = os.environ.get('MV_FLORA_PATCH_FULL', '1') != '0'
PATCH_RR, PATCH_DROP = 30.0, 5.0
SOFT_KEYS = ('reeds', 'taro', 'leaf_plant', 'fern', 'foliage', 'grass', 'weeds', 'lily', 'lilies', 'shrub', 'dogwood', 'debris_leaves',
             'rice', 'moss')
BRIDGE_TIP = 24.0
# flag B stands on the bridge: every point under the deck over the water is inside its keep-out (FLAG_R + FLAG_PAD = 410 u), so the
# strands are placed only with MV_FLORA_BRIDGE_IN_FLAG=1 (they hang under the deck's outer edge, off the walk floor: a call for skink52)
BRIDGE_IN_FLAG = os.environ.get('MV_FLORA_BRIDGE_IN_FLAG', '0') == '1'
LIMB_Z = (250.0, 450.0)
LIMB_CLEAR = 110.0
TRUSS = 'models/mv/truss_span/truss_span.vmdl'
ROCK_PROPS = ('aztec_stairs_02_rock_', 'aztec_river_rock_0', 'aztec_wall_03_stone_0')
_MESHES = {}


def model_tris(m):
    """(round 5) a model's LOD0 triangles (model space) and their materials from mv_open_edges' mesh cache, or None. It never runs the
    exporter: a stock model not in the cache (out/sky_cache) or one of ours not in the addon is skipped"""
    if m in _MESHES: return _MESHES[m]
    r = None
    try:
        import mv_open_edges as OE
        ok = os.path.exists(os.path.join(OE.ADDON, m.replace('/', os.sep))) if m.startswith('models/mv/') else \
            os.path.exists(os.path.join(OE.CACHE, m.replace('/', '__') + '.json'))
        if ok:
            mm = OE.model_mesh(m)
            if mm is not None and len(mm[0]): r = (np.asarray(mm[0], float), np.asarray(mm[2], object))
    except Exception:
        r = None
    _MESHES[m] = r
    return r


def to_world(T, o, a, s):
    return (np.asarray(T, float) * np.asarray(s, float)) @ rot(a).T + np.asarray(o, float)


def _fade_of(fmax, fade):
    try:
        fm = float(fmax) if fmax not in (None, '', '0', '-1') else None
    except ValueError:
        fm = None
    return fade if fm is None or fm >= float(fade[1]) else ('%g' % max(fm - 500.0, 0.0), '%g' % fm)


def bank_edges():
    """(round 5) river bank lips: every 24 u along the river, both banks, a profile out from the river; the lip is where the bank
    levels off (the next two 8-u steps rise 2.5 u or less each) once the ground stands BANK_MIN_SEEN over the water. The bank must be
    a bank, not a beach: from the waterline to the lip at least BANK_MIN_SLOPE deg -> list of dict(x, y, top, seen (over the water),
    slope (deg), run (u from the waterline), n: the bank face's outward normal (downhill), w: water level). (Gen 7a has almost no cut
    banks: 142 lips stand 60 u over the water, none under a tree; its banks are 35-45 u, 25-35 deg, so the roots lie down the slope:
    see bank_roots)"""
    xs = np.arange(-L.MAP_X - 200.0, L.MAP_X + 200.0, 24.0)
    yc = np.asarray(L.river_y(xs), float); tx, ty = L.river_dir(xs); tx = np.asarray(tx, float); ty = np.asarray(ty, float)
    s = np.arange(L.RIVER_HW - 120.0, L.RIVER_HW + 330.0, 8.0)
    out = []
    for side in (-1.0, 1.0):
        nx, ny = -ty * side, tx * side                           # away from the river
        X = xs[:, None] + nx[:, None] * s[None]; Y = yc[:, None] + ny[:, None] * s[None]
        H = L.height(X.ravel(), Y.ravel()).reshape(X.shape)
        for i in range(len(xs)):
            w = L.UPPER_WATER_Z if xs[i] < L.FALL_X else L.WATER_Z
            if H[i, 0] >= w: continue                            # no water at the profile's start
            dry = np.nonzero(H[i] >= w)[0]
            iw = int(dry[0]) - 1                                 # the last point under the water before the bank (the waterline next)
            if iw + 3 >= len(s) - 2: continue
            for j in range(iw + 1, len(s) - 2):
                top = float(H[i, j])
                if top - w < BANK_MIN_SEEN: continue
                if H[i, j + 1] - top > 2.5 or H[i, j + 2] - H[i, j + 1] > 2.5: continue
                run = (j - iw) * 8.0; sl = math.degrees(math.atan2(top - w, run))
                if sl >= BANK_MIN_SLOPE:
                    out.append(dict(x=float(X[i, j]), y=float(Y[i, j]), top=top, seen=top - w, slope=sl, run=run, n=(-float(nx[i]), -float(ny[i])), w=w))
                break
    if out:                                                      # the face normal: downhill across the face, half way down it
        P = np.array([(r['x'] + r['n'][0] * r['run'] * 0.5, r['y'] + r['n'][1] * r['run'] * 0.5) for r in out])
        G = L.height(np.concatenate([P[:, 0] + 8, P[:, 0] - 8, P[:, 0], P[:, 0]]), np.concatenate([P[:, 1], P[:, 1], P[:, 1] + 8, P[:, 1] - 8])).reshape(4, -1)
        for k, r in enumerate(out):
            g = np.array([G[1, k] - G[0, k], G[3, k] - G[2, k]]); ln = float(np.hypot(*g))
            if ln > 1e-6 and float(g @ np.array(r['n'])) / ln > 0.6: r['n'] = (float(g[0] / ln), float(g[1] / ln))
    return out


def _axis_rot(t, phi):
    """rotation matrix about the unit axis t by phi (rad), Rodrigues"""
    t = np.asarray(t, float); K = np.array([[0, -t[2], t[1]], [t[2], 0, -t[0]], [-t[1], t[0], 0]])
    return np.eye(3) + math.sin(phi) * K + (1 - math.cos(phi)) * (K @ K)


def mat_angles(M):
    """(pitch, yaw, roll) deg with rot(angles) == M (rot's convention: Rz(yaw) Ry(pitch) Rx(roll))"""
    p = math.degrees(math.asin(max(-1.0, min(1.0, -M[2, 0]))))
    if abs(M[2, 0]) < 0.9999:
        y = math.degrees(math.atan2(M[1, 0], M[0, 0])); r = math.degrees(math.atan2(M[2, 1], M[2, 2]))
    else:
        y = math.degrees(math.atan2(-M[0, 1], M[1, 1])); r = 0.0
    return (p, y, r)


def bank_pose(m, x, y, top, n, slope, sc, w, insets=(0.0, 8.0, 16.0)):
    """(round 5) the root curtain laid down the bank: turned by ROOT_FIT onto the face's normal n, then tilted about the bank line so
    its hang (local -z) runs down the slope; origin `inset` u behind the lip, on the ground. -> (angles, origin, score) or None.
    score: of its sample points over the ground and the water (the rest is in the bank or under the water: hidden) at least 12, the
    share within 24 u over the surface under them (the bank, or the water the tips reach into: lying on it, not standing off it), less
    0.5 when one stands 60 u + off it. Tilts of 0.6 .. 1.0 x (90 - slope) and the insets are tried (one layout.height call), the best
    kept"""
    a0, _ = ROOT_FIT[m]; Pm = ROOT_PTS[m] * sc
    yaw = math.radians(math.degrees(math.atan2(n[1], n[0])) - a0)
    Rz = np.array([[math.cos(yaw), -math.sin(yaw), 0.0], [math.sin(yaw), math.cos(yaw), 0.0], [0.0, 0.0, 1.0]])
    t = np.array([-n[1], n[0], 0.0])
    O = [(x - n[0] * k, y - n[1] * k) for k in insets]
    gz0 = L.height(np.array([o[0] for o in O]), np.array([o[1] for o in O]))
    var = []
    for i, (x0, y0) in enumerate(O):
        z0 = min(top, float(gz0[i])) - 1.5
        for k in (0.6, 0.75, 0.9, 1.0):
            phi = math.radians((90.0 - slope) * k)
            for sg in (1.0, -1.0):
                Rt = _axis_rot(t, sg * phi)
                if float((Rt @ np.array([0.0, 0.0, -1.0]))[:2] @ np.array(n[:2])) <= 0.0: continue      # the hang swung onto the bank top
                M = Rt @ Rz
                var.append((M, (x0, y0, z0), Pm @ M.T + np.array([x0, y0, z0])))
    if not var: return None
    P = np.concatenate([v[2] for v in var]); G = L.height(P[:, 0], P[:, 1]).reshape(len(var), -1)
    best = None
    for (M, o, Pw), g in zip(var, G):
        sf = np.maximum(g, w)
        vis = Pw[:, 2] > sf + 1.0
        if vis.sum() < 12: continue
        gap = Pw[vis, 2] - sf[vis]
        sc_ = float((gap <= 24.0).mean()) - (0.5 if gap.max() > 60.0 else 0.0)
        if best is None or sc_ > best[2]: best = (mat_angles(M), o, sc_)
    return best


def mesh_near(TI, x0, y0, x1, y1, z0, z1):
    """(round 5) does any world-mesh triangle reach into the box"""
    if TI is None: return False
    ids = TI.near(x0, y0, x1, y1)
    if not len(ids): return False
    T = TI.T[np.unique(ids)]
    return bool(((T[:, :, 0].max(1) > x0) & (T[:, :, 0].min(1) < x1) & (T[:, :, 1].max(1) > y0) & (T[:, :, 1].min(1) < y1) &
                 (T[:, :, 2].max(1) > z0) & (T[:, :, 2].min(1) < z1)).any())


def bank_roots(W, Ly, rng):
    """(round 5) a root curtain from a bank-top tree down the river bank into the water (bank_pose), the longer models on the
    longer banks; the lip, the waterline and the curtain clear of keep-outs, world meshes and placed props"""
    E = bank_edges(); STATS['bank_lips'] = len(E)
    if not E or not len(Ly.TR): return
    for r in sorted(E, key=lambda r: -min(r['seen'], 120.0) * (0.6 + 0.8 * rng.uniform())):
        if STATS['roots_bank'] >= CAP['roots_bank']: break
        x, y, top, n = r['x'], r['y'], r['top'], r['n']
        if not Ly.far('roots', x, y, 320.0) or not Ly.far('any', x, y, 90.0): continue
        # a tree on the bank top: within ROOT_TREE_R, on the land side of the lip, standing at the top's level
        d2 = (Ly.TR[:, 0] - x) ** 2 + (Ly.TR[:, 1] - y) ** 2
        land = (Ly.TR[:, 0] - x) * n[0] + (Ly.TR[:, 1] - y) * n[1] < 20.0
        if BANK_NO_PALM: land = land & np.array(['palm' not in m_ for m_ in Ly.trunk_m], bool)
        if not ((d2 < ROOT_TREE_R ** 2) & land & (Ly.TR[:, 2] > top - 60.0) & (Ly.TR[:, 2] < top + 120.0)).any(): _skip('bank roots: no tree on the bank'); continue
        Ls = r['seen'] / max(math.sin(math.radians(r['slope'])), 0.2) + 30.0         # down the slope to 30 u under the water
        pool = ROOTS_L if Ls >= 200.0 else ROOTS_M if Ls >= 110.0 else [ROOTS_M[0]]
        m = pool[rng.randint(len(pool))]
        hi_sc = (Ls + 40.0) / HANG[m]
        if hi_sc < 0.7: _skip('bank roots: bank too short'); continue
        sc = float(np.clip(rng.uniform(0.85, 1.15), 0.7, hi_sc))
        why = keep_out(W, x, y) or keep_out(W, x + n[0] * r['run'], y + n[1] * r['run'])
        if why: _skip('bank roots: ' + why); continue
        pose = bank_pose(m, x, y, top, n, r['slope'], sc, r['w'], insets=(0.0, 8.0 * sc, 16.0 * sc))
        if pose is None or pose[2] < BANK_FIT: _skip('bank roots: off the bank'); continue
        ang, (x0, y0, z0), _ = pose
        if Ly.near_existing(x0, y0, z0): _skip('bank roots: near ivy / roots'); continue
        # the curtain's own points (all of them, buried ones too) clear of world meshes by 6 u (bank stones, a ruin's foot)
        Pw = (ROOT_PTS[m] * sc) @ rot(ang).T + np.array([x0, y0, z0]); lo_ = Pw.min(0) - 6.0; hi_ = Pw.max(0) + 6.0
        if mesh_near(Ly.TI, lo_[0], lo_[1], hi_[0], hi_[1], lo_[2], hi_[2]): _skip('bank roots: world mesh there'); continue
        hr = 0.5 * r['run'] + 12.0
        if Ly.clash_hard(x + n[0] * hr, y + n[1] * hr, r['w'] - 10.0, z0 - 4.0, math.degrees(math.atan2(n[1], n[0])), hr, 70.0 * sc) is not None:
            _skip('bank roots: prop on the bank'); continue
        if Ly.put(m, x0, y0, z0, ang[1], 'roots_bank', pitch=ang[0], roll=ang[2], scale=sc, fade=FADE_ROOTS, tag=None) is not None:
            Ly.mark('roots', x, y)


def bridge_vines(W, Ly, rng):
    """(round 5) single_vine strands under the truss spans' outer edges (the deck's underside found by a ray up into the span's own
    mesh), over the water only, tips BRIDGE_TIP u over it, in loose groups"""
    spans = []
    for e in Ly.VL.new_children:
        ep = _eprops(e)
        if ep is None or _ep(ep, 'classname') != 'prop_static' or not (_ep(ep, 'model') or '').endswith('truss_span.vmdl'): continue
        spans.append((tuple(e.attr('origin')[2]), tuple(e.attr('angles')[2]), tuple(e.attr('scales')[2])))
    mt = model_tris(TRUSS)
    if not spans or mt is None: _skip('bridge vines: no span / mesh'); return
    T0 = mt[0]; lo = T0.reshape(-1, 3).min(0); hi = T0.reshape(-1, 3).max(0)
    TIb = TriIndex(np.concatenate([to_world(T0, o, a, s) for o, a, s in spans]))
    up = np.array([0.0, 0.0, 1.0]); dn = -up
    for o, a, s in spans:
        Rm = rot(a)
        for xl in np.arange(lo[0] + 24.0, hi[0] - 24.0, 30.0):
            if rng.uniform() < 0.4: continue
            for side in (-1.0, 1.0):
                if STATS['vine_bridge'] >= CAP['vine_bridge']: return
                if rng.uniform() < 0.45: continue
                p = Rm @ (np.array([xl + rng.uniform(-8, 8), side * (hi[1] - 6.0), lo[2] - 60.0]) * np.asarray(s, float)) + np.asarray(o, float)
                t, N = TIb.ray(p, up, 200.0)
                if t is None or N[2] > -0.5: continue
                zt = float(p[2] + t)
                if zt > o[2] + 10.0: continue                      # not under the deck: the truss's upper chord
                bx, by = float(p[0]), float(p[1])
                g = float(L.height(np.array([bx]), np.array([by]))[0]); w = water_z(bx, by)
                if w < g + 4.0: _skip('bridge vines: over dry ground'); continue
                room = zt - w - BRIDGE_TIP
                mv = F2_VINE[1] if room < 110.0 else F2_VINE[rng.randint(2)]
                sv = float(min(rng.uniform(0.75, 1.15), room / HANG[mv]))
                if sv < 0.5: _skip('bridge vines: no room'); continue
                if not BRIDGE_IN_FLAG and any(math.hypot(bx - fx, by - fy) < L.FLAG_R + FLAG_PAD for _, _, (fx, fy) in L.FLAGS):
                    _skip('bridge vines: flag'); continue
                if Ly.TI is not None and Ly.TI.ray((bx, by, zt - 1.0), dn, HANG[mv] * sv)[0] is not None: _skip('bridge vines: pier'); continue
                if Ly.clash_hard(bx, by, zt - HANG[mv] * sv, zt - 3.0, 0.0, 5.0, 5.0, soft=SOFT_KEYS + ('truss_span',)) is not None:
                    _skip('bridge vines: prop'); continue          # (the span it hangs from not counted: its box reaches the underside)
                ac = Rm @ np.array([0.0, side, 0.0])
                Ly.put(mv, bx, by, zt + 0.5, yaw_mx(ac) + rng.uniform(-25, 25), 'vine_bridge', scale=sv, tag='bridge', ring_ok=True)


def limb_vines(W, Ly, rng):
    """(round 5) single_vine strands from the bark undersides of the near-play banyans' limbs LIMB_Z u up, nearest to where people
    walk first: up to 3 a tree, 60 u apart, hanging free (no limb of the tree and no world mesh under them), tips LIMB_CLEAR u or
    more over the ground and the water"""
    rows = []
    for (e, m, o, a, s, fmax) in Ly.trees:
        dflag = min(math.hypot(o[0] - fx, o[1] - fy) for _, _, (fx, fy) in L.FLAGS)
        d, hw = L.road_dist(np.array([o[0]]), np.array([o[1]]))
        rows.append((min(dflag - L.FLAG_R, float(d[0] - hw[0])), m, o, a, s, fmax))
    rows.sort(key=lambda r: r[0])
    dn = np.array([0.0, 0.0, -1.0])
    for (dp, m, o, a, s, fmax) in rows:
        if STATS['vine_limb'] >= CAP['vine_limb'] or dp > 2600.0: break
        mt = model_tris(m)
        if mt is None: continue
        bark = np.array(['trunk' in str(x) for x in mt[1]], bool)
        Tw = to_world(mt[0][bark], o, a, s)
        nn = np.cross(Tw[:, 1] - Tw[:, 0], Tw[:, 2] - Tw[:, 0]); ar = np.linalg.norm(nn, axis=1); nz = nn[:, 2] / np.maximum(ar, 1e-9)
        C = Tw.mean(1); hz = C[:, 2] - o[2]
        cand = np.nonzero((nz < -0.5) & (hz > LIMB_Z[0]) & (hz < LIMB_Z[1]) & (ar > 12.0))[0]
        if not len(cand): continue
        TIt = TriIndex(Tw); placed = []; fade = _fade_of(fmax, FADE_F2)
        for k in rng.permutation(cand)[:30]:
            if len(placed) >= 3 or STATS['vine_limb'] >= CAP['vine_limb']: break
            cx, cy, cz = (float(v) for v in C[k])
            if any(math.hypot(cx - px, cy - py) < 60.0 for px, py in placed): continue
            mv = F2_VINE[rng.randint(2)]; sv = float(rng.uniform(0.8, 1.2))
            base = max(float(L.height(np.array([cx]), np.array([cy]))[0]), water_z(cx, cy))
            sv = min(sv, (cz - base - LIMB_CLEAR) / HANG[mv])
            if sv < 0.6: _skip('limb vines: low limb'); continue
            if keep_out(W, cx, cy): _skip('limb vines: keep-out'); continue
            if TIt.ray((cx, cy, cz - 3.0), dn, HANG[mv] * sv)[0] is not None: _skip('limb vines: limb under it'); continue
            if Ly.TI is not None and Ly.TI.ray((cx, cy, cz - 3.0), dn, HANG[mv] * sv)[0] is not None: _skip('limb vines: world mesh under it'); continue
            if Ly.put(mv, cx, cy, cz + 1.0, float(rng.uniform(0, 360)), 'vine_limb', scale=sv, fade=fade, tag='tree', ring_ok=True) is not None:
                placed.append((cx, cy))


def _near_water(x, y):
    """by the river (RIVER_HW + 400) or the falls: scalars or arrays"""
    x = np.asarray(x, float); yr = np.abs(np.asarray(y, float) - np.asarray(L.river_y(x), float))
    return (yr < L.RIVER_HW + 400.0) | ((np.abs(x - L.FALL_X) < 900.0) & (yr < 1200.0))


def _patch_on(W, Ly, x, y, z, sc, yaw, tag, rock_top=None):
    """place one rock patch at its crown point (after the flat test); -> entity or None"""
    if STATS['patch_rock'] >= CAP['patch_rock']: return None
    if keep_out(W, x, y) or on_walk_floor(W, x, y, z) or in_temple(x, y): return None
    if hasattr(L, 'in_court') and bool(np.asarray(L.in_court(np.array([x]), np.array([y]), 0.0)).ravel()[0]): return None
    if not Ly.far('patch_rock', x, y, 140.0) or Ly.near_existing(x, y, z, 50.0): return None
    if not scatter_ok(W, F2_PATCH, x, y, z, sc, yaw): _skip('rock patch: core in stone'); return None
    if not core_clear(Ly.TI, F2_PATCH, x, y, z, sc, yaw): _skip('rock patch: core at a wall mesh'); return None
    W.dressing, d0 = True, W.dressing
    try:
        e = Ly.put(F2_PATCH, x, y, z, yaw, 'patch_rock', scale=sc, fade=FADE_PATCH, tag=tag)
    finally:
        W.dressing = d0
    if e is not None: Ly.mark('patch_rock', x, y)
    return e


def _rim(TI, x, y, z, rr, drop=None):
    """(r5 review) 12 points at rr round a patch each meet a surface (not a wall face) no more than drop under z and 3.5 over it"""
    drop = PATCH_DROP if drop is None else drop
    P = [(x + rr * math.cos(k * math.pi / 6), y + rr * math.sin(k * math.pi / 6), z + 30.0) for k in range(12)]
    t, N = TI.rays(P, np.array([0.0, 0.0, -1.0]), 30.0 + drop)
    if np.isnan(t).any() or (N[:, 2] < 0.3).any(): return False
    return bool(((z + 30.0 - t) <= z + 3.5).all())


def _flat(TI, x, y, z, rr, tol=3.5):
    """the 9 points of a patch (centre + 8 at rr) all hit an up-facing surface within tol of z under them, nothing over them"""
    up = np.array([0.0, 0.0, 1.0]); dn = -up
    P = [(x, y)] + [(x + rr * math.cos(k * math.pi / 4), y + rr * math.sin(k * math.pi / 4)) for k in range(8)]
    t, N = TI.rays([(px, py, z + 30.0) for px, py in P], dn, 60.0)
    if np.isnan(t).any() or (N[:, 2] < 0.85).any(): return False
    zz = z + 30.0 - t
    if (np.abs(zz - z) > tol).any(): return False
    tu, _ = TI.rays([(x, y, z + 2.0)], up, 150.0)
    return bool(np.isnan(tu[0]))


def rock_patches(W, Ly, rng):
    # 1 the carved rock props by the river and the falls (their own mesh: a patch resting on the crown is listed 'stack', check_play 6
    #   then counts the rock's top as its support)
    rocks = []
    for e in Ly.VL.new_children:
        ep = _eprops(e)
        if ep is None or _ep(ep, 'classname') != 'prop_static': continue
        m = _ep(ep, 'model') or ''
        if not any(k in m for k in ROCK_PROPS): continue
        o = tuple(e.attr('origin')[2])
        if o[2] < L.LOBBY_Z + 1000 or not bool(_near_water(o[0], o[1])): continue
        rocks.append((m, o, tuple(e.attr('angles')[2]), tuple(e.attr('scales')[2])))
    for k in rng.permutation(len(rocks)):
        if STATS['patch_rock'] >= CAP['patch_rock']: break
        m, o, a, s = rocks[k]
        mt = model_tris(m)
        if mt is None: continue
        Tw = to_world(mt[0], o, a, s); zmax = float(Tw[:, :, 2].max())
        g = float(L.height(np.array([o[0]]), np.array([o[1]]))[0])
        if zmax < max(g, water_z(o[0], o[1])) + 14.0: _skip('rock patch: rock too low'); continue
        TIr = TriIndex(Tw, cell=16.0)
        lo = Tw.reshape(-1, 3).min(0); hi = Tw.reshape(-1, 3).max(0)
        G_ = [(gx, gy) for gx in np.arange(lo[0] + 6.0, hi[0] - 5.0, 6.0) for gy in np.arange(lo[1] + 6.0, hi[1] - 5.0, 6.0)]
        if not G_: continue
        t, N = TIr.rays([(gx, gy, zmax + 20.0) for gx, gy in G_], np.array([0.0, 0.0, -1.0]), 80.0)
        zz = zmax + 20.0 - t
        top = ~np.isnan(t) & (N[:, 2] > 0.9) & (zz > zmax - 3.0)
        if top.sum() < 4: _skip('rock patch: no flat crown'); continue
        Q = np.array(G_)[top]; c = Q.mean(0); j = int(np.argmin(np.hypot(Q[:, 0] - c[0], Q[:, 1] - c[1])))
        x, y = (float(v) for v in Q[j]); z0 = float(zz[top][j])
        rmax = float(np.percentile(np.hypot(Q[:, 0] - x, Q[:, 1] - y), 80)) + 6.0
        sc = float(min(rng.uniform(0.55, 0.85), rmax / 26.0))
        if sc < 0.45: _skip('rock patch: crown too small'); continue
        if not _flat(TIr, x, y, z0, 18.0 * sc, tol=4.0): _skip('rock patch: crown not flat'); continue
        if PATCH_FULL:                                  # (r5 review) the largest scale whose rim stays on the rock
            s_ok = next((s_ for s_ in (sc, 0.85 * sc, 0.7 * sc) if s_ >= 0.4 and _rim(TIr, x, y, z0, PATCH_RR * s_)), None)
            if s_ok is None: _skip('rock patch: rim over the edge'); continue
            sc = s_ok
        if mesh_near(Ly.TI, x - 30 * sc, y - 30 * sc, x + 30 * sc, y + 30 * sc, z0 + 1.0, z0 + 40.0): continue
        _patch_on(W, Ly, x, y, z0 - 0.5, sc, float(rng.uniform(0, 360)), 'stack')
    # 2 the world-mesh boulders (mv_places' falls boulders, karst breakers): crowns on the stone mask that stand 24 u + over the
    #   ground, an isolated mass (the mask falls to the ground 150 u out in 6 of 8 directions: a wall runs on, a boulder does not)
    st = W.stone; TI = Ly.TI
    if TI is None: return
    I, J = np.nonzero(st.zt > -1e8)
    X = PCK.GX0 + (I + 0.5) * PCK.CELL; Y = PCK.GY0 + (J + 0.5) * PCK.CELL
    near = _near_water(X, Y)
    I, J, X, Y = I[near], J[near], X[near], Y[near]
    if not len(I): return
    Zt = st.zt[I, J]; G = L.height(X, Y)
    hi_ = Zt - G > 24.0
    I, J, X, Y, Zt, G = I[hi_], J[hi_], X[hi_], Y[hi_], Zt[hi_], G[hi_]
    # local crowns: the highest cell within 3 cells
    best = {}
    for q in np.argsort(-Zt):
        key = (int(I[q]) // 6, int(J[q]) // 6)
        if key in best: continue
        best[key] = q
    cand = np.array(sorted(best.values()), np.int64)
    # isolated: 150 u out in 6 of 8 directions the mask is down to (near) the ground (one layout.height call for all of them)
    dirs = np.array([(math.cos(k * math.pi / 4), math.sin(k * math.pi / 4)) for k in range(8)])
    OX = X[cand][:, None] + dirs[None, :, 0] * 150.0; OY = Y[cand][:, None] + dirs[None, :, 1] * 150.0
    GO = L.height(OX.ravel(), OY.ravel()).reshape(OX.shape)
    oi = np.clip(((OX - PCK.GX0) / PCK.CELL).astype(int), 0, PCK.GNX - 1); oj = np.clip(((OY - PCK.GY0) / PCK.CELL).astype(int), 0, PCK.GNY - 1)
    iso = ((st.zt[oi, oj] < GO + 24.0).sum(1) >= 6)
    for c_ in np.nonzero(~iso)[0]: _skip('rock patch: not an isolated rock')
    cand = cand[iso]
    for q in rng.permutation(cand):
        if STATS['patch_rock'] >= CAP['patch_rock']: break
        x, y, zc, g = float(X[q]), float(Y[q]), float(Zt[q]), float(G[q])
        if water_z(x, y) > zc - 14.0: continue
        t, N = TI.ray((x, y, zc + 40.0), np.array([0.0, 0.0, -1.0]), 80.0)
        if t is None or N[2] < 0.9: continue
        z0 = zc + 40.0 - t
        sc = float(rng.uniform(0.55, 0.85))
        ok = False
        for s_try in ((sc, 0.75 * sc, 0.55, 0.45, 0.4) if PATCH_FULL else (sc, 0.75 * sc, 0.55)):
            if s_try < (0.4 if PATCH_FULL else 0.45): break
            if _flat(TI, x, y, z0, 18.0 * s_try) and (not PATCH_FULL or _rim(TI, x, y, z0, PATCH_RR * s_try)): sc = s_try; ok = True; break
        if not ok: _skip('rock patch: crown not flat'); continue
        _patch_on(W, Ly, x, y, z0 - 0.5, sc, float(rng.uniform(0, 360)), 'rock')


# ---------------------------------------------------------------- (round 6, PLAN_R6 V12) plants on the high tiers and wall tops
# A ruin this old carries plants on its tops: Ta Prohm's towers, the de_ancient gallery roofs. Gen 7a's tops 220 u + over the ground
# (the prasat storeys, the C2 corner towers and gopura tops, the C3 / B court / ring wall copings, the ruin towers) were bare stone.
# TIERS: on the stone mask, every cell whose top stands TIER_MIN + over the ground, TIER_DT in from the top's edge (the middle of a
# coping, not its rolled lip), off the karst, the landing crowns and any top big enough to land on (an inscribed disc TIER_LAND_DT:
# check_play 4 wants a 150-u disc), off the keep-outs and walk floors. A compact top (TIER_TOWER both ways) is a tower: 2-5 plants on
# it; a long one (a wall run) gets one plant every 300-500 u. Plants: aztec_tropical_foliage2_ground_patch_01 on the flat top (the rock
# patches' _flat / _rim tests at the largest scale that holds), a pendant wall fern off the nearest edge where the face drops 125 u +
# (wall_pieces' fern rule), and at most TIER_TREES small banyans (hr_aztec_banyan_small_0x at 150-240 u, its crown clear of any stone
# over the top) on the most seen towers, each with a root drape over the nearest edge (wall_pieces' root rule: the tree now stands
# above it). All solid 0, shadows off, fade TIER_FADE; nothing within TIER_LAND_R of a landing spot or a landable crown, nothing in a
# rotor cylinder (World.prop). MV_FLORA_TIERS=0 turns it off (and the budget back).
TIERS = ON and os.environ.get('MV_FLORA_TIERS', '1') != '0'
TIER_MIN = float(os.environ.get('MV_FLORA_TIER_MIN', '220'))
TIER_DT = 26.0             # u in from the top's edge (mask distance): a 72-u coping keeps its middle 20 u
TIER_TOWER = 460.0         # a top whose extent is under this both ways is a tower
TIER_LAND_DT = 140.0       # a top part this far from every edge could take a helicopter (check_play 4: a 150-u disc): kept TIER_LAND_PAD off
TIER_LAND_PAD = 240.0
TIER_LAND_R = 450.0        # off world_sites' landing spots and the landable karst crowns (layout.KARST_LANDABLE)
TIER_TREES = int(os.environ.get('MV_FLORA_TIER_TREES', '2'))
TIER_FADE = ('6000', '8000')
TIER_WALL_SP = (300.0, 500.0)
TIER_JIT = [(24.0 * math.cos(a), 24.0 * math.sin(a)) for a in np.radians(np.arange(0.0, 360.0, 60.0))]   # retry offsets round a site
TIER_NEAR = 30.0          # off an ivy drape / roots card already on the top's lip (their origins sit at the lip; the patch stays on the flat top)
TIER_BANYAN = [AZ + 'hr_aztec_banyan_small_01.vmdl', AZ + 'hr_aztec_banyan_small_02.vmdl']
_B.update({'hr_aztec_banyan_small_01': ((-162.0, -135.8, -0.1), (127.4, 157.2, 402.5), 5039),
           'hr_aztec_banyan_small_02': ((-171.5, -160.2, -0.1), (147.1, 138.8, 610.3), 4559)})     # (pak01, sky_cache: lo, hi, LOD0 tris)
for _m in TIER_BANYAN:
    _n = _m.split('/')[-1][:-5]; BOUNDS[_m] = (_B[_n][0], _B[_n][1]); TRIS[_m] = _B[_n][2]
CAP.update(tier_patch=95, tier_fern=30, tier_tree=TIER_TREES, tier_roots=4)
if TIERS: MAX_PROPS, MAX_TRIS = MAX_PROPS + 135, MAX_TRIS + 140000
for _k in ('tier_patch', 'tier_fern', 'tier_tree', 'tier_roots', 'tier_sites', 'tier_towers'): STATS[_k] = 0


def _tier_vis(x, y):
    """how much a top is seen from play: temple D and the B court most, tops inside the foot line, less behind it (the band, the ring)"""
    if in_temple(x, y): return 1.0
    if hasattr(L, 'in_court') and bool(np.asarray(L.in_court(np.array([x]), np.array([y]), -60.0)).ravel()[0]): return 0.9
    if hasattr(L, 'foot_dist') and float(np.asarray(L.foot_dist(x, y)).ravel()[0]) > 0.0: return 0.4
    return 0.75


def _tier_land(W):
    """the helicopter landing spots: world_sites 'landing' (W.sites or out/world_sites.json) and the landable karst crowns"""
    pts = [(float(l_[0]), float(l_[1])) for l_ in (W.sites.get('landing') or [])]
    if not pts:
        try:
            import json
            pts = [(float(l_[0]), float(l_[1])) for l_ in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'out', 'world_sites.json'))).get('landing', [])]
        except Exception:
            pts = []
    pts += [(kx, ky) for (kx, ky, kr, kh, ks) in L.KARST_ALL if ks in getattr(L, 'KARST_LANDABLE', ())]
    return pts


def _tier_top(TI, x, y, zt):
    """the flat top under (x, y) near zt: z or None (an up-facing triangle, nothing over it)"""
    t, N = TI.ray((x, y, zt + 40.0), np.array([0.0, 0.0, -1.0]), 90.0)
    if t is None: _skip('tier: no top under the cell'); return None
    if N[2] < 0.85: _skip('tier: top not flat (a roof or crest)'); return None
    z = zt + 40.0 - t
    tu, _ = TI.ray((x, y, z + 2.0), np.array([0.0, 0.0, 1.0]), 300.0)
    if tu is not None: _skip('tier: stone over the top'); return None
    return z


def _tier_patch(W, Ly, TI, x, y, z, rng):
    """one ground patch at its largest scale that lies flat on the top (the rock patches' tests); -> True when placed"""
    if STATS['tier_patch'] >= CAP['tier_patch']: return False
    s0 = float(rng.uniform(0.6, 0.95))
    for sc in (s0, 0.8 * s0, 0.65 * s0, 0.45):
        if sc < 0.42: break
        if _flat(TI, x, y, z, 18.0 * sc) and _rim(TI, x, y, z, PATCH_RR * sc): break
    else:
        _skip('tier patch: top not flat'); return False
    yaw = float(rng.uniform(0, 360))
    if mesh_near(TI, x - 30 * sc, y - 30 * sc, x + 30 * sc, y + 30 * sc, z + 1.0, z + 40.0): _skip('tier patch: stone over it'); return False
    if not scatter_ok(W, F2_PATCH, x, y, z - 0.5, sc, yaw): _skip('tier patch: core in stone'); return False
    if not core_clear(TI, F2_PATCH, x, y, z - 0.5, sc, yaw): _skip('tier patch: core at a wall mesh'); return False
    if Ly.clash(F2_PATCH, x, y, z - 2.0, z + 8.0, yaw, hx=30.0 * sc, hy=30.0 * sc): _skip('tier patch: prop there'); return False
    W.dressing, d0 = True, W.dressing
    try:
        e = Ly.put(F2_PATCH, x, y, z - 0.5, yaw, 'tier_patch', scale=sc, fade=TIER_FADE, tag='rock', ring_ok=True)
    finally:
        W.dressing = d0
    return e is not None


def _tier_edge(Ly, EK, E, x, y, z, r=90.0):
    """the nearest high edge cells of this top (refined on the triangles): [(dist, refine dict)] nearest first"""
    out = []
    for k in EK.query_ball_point((x, y), r):
        ex, ey, ezt, nx, ny = E[k]
        if abs(ezt - z) > 10.0: continue
        rr, why = refine(Ly.TI, ex, ey, ezt, (nx, ny))
        if rr is None or abs(rr['top'] - z) > 6.0: continue
        out.append((math.hypot(rr['x'] - x, rr['y'] - y), rr))
        if len(out) >= 6: break
    return sorted(out, key=lambda t: t[0])


def _tier_fern(W, Ly, EK, E, x, y, z, rng):
    """a pendant wall fern off the nearest edge of the top where the face drops 125 u + (wall_pieces' fern rule)"""
    if STATS['tier_fern'] >= CAP['tier_fern']: return False
    ed = _tier_edge(Ly, EK, E, x, y, z, r=140.0)
    if not ed: _skip('tier fern: no refined edge'); return False
    for d, r in ed:
        if not r['clear'] or not r['flat'] or r['hang'] < 125.0: _skip('tier fern: edge not clear / flat / high'); continue
        if keep_out(W, r['x'], r['y']) or Ly.near_existing(r['x'], r['y'], r['top'], 40.0) or not Ly.far('fern', r['x'], r['y'], 220.0): continue
        m = FERN_WALL[rng.randint(2)]; lo, hi = BOUNDS[m]
        sc = float(min(rng.uniform(0.8, 1.15), (r['hang'] - 4.0) / hi[2]))
        n = r['n']; yaw = yaw_mx(n) + rng.uniform(-4, 4)
        fx, fy, fz = r['x'] + n[0] * (hi[0] * sc + 0.5), r['y'] + n[1] * (hi[0] * sc + 0.5), r['top'] - 0.5
        if not scatter_ok(W, m, fx, fy, fz, sc, yaw): continue
        if Ly.clash(m, fx, fy, fz - hi[2] * sc, fz - lo[2] * sc, yaw, hx=(hi[0] - lo[0]) / 2 * sc, hy=(hi[1] - lo[1]) / 2 * sc,
                    cx=(lo[0] + hi[0]) / 2 * sc, cy=-(lo[1] + hi[1]) / 2 * sc): continue
        if not supported(Ly.TI, m, fx, fy, fz, (0.0, yaw, 180.0), sc, n): _skip('tier fern: fronds in the air'); continue
        if Ly.put(m, fx, fy, fz, yaw, 'tier_fern', roll=180.0, scale=sc, fade=TIER_FADE) is not None:
            Ly.mark('fern', r['x'], r['y']); return True
    return False


def _tier_roots(W, Ly, EK, E, x, y, z, rng):
    """a root drape over the nearest edge of the top the tree stands on (wall_pieces' root rule)"""
    if STATS['tier_roots'] >= CAP['tier_roots']: return False
    for d, r in _tier_edge(Ly, EK, E, x, y, z, r=150.0):
        if not r['clear'] or r['hang'] < ROOT_MIN_HANG: continue
        hm = r['hang']; pool = ROOTS_L if hm >= 250.0 else ROOTS_M
        for m in [pool[k] for k in rng.permutation(len(pool))]:
            sc = float(np.clip(rng.uniform(0.85, 1.1), 0.7, hm / HANG[m]))
            if sc < 0.7: continue
            a0, inset = ROOT_FIT[m]; n = r['n']
            yaw = math.degrees(math.atan2(n[1], n[0])) - a0
            rx, ry, rz = r['x'] - n[0] * inset * sc, r['y'] - n[1] * inset * sc, r['top'] - 1.0
            if keep_out(W, rx, ry) or Ly.near_existing(rx, ry, rz): continue
            if not root_hugs(Ly.TI, m, rx, ry, rz, yaw, sc, n): continue
            if not supported(Ly.TI, m, rx, ry, rz, (0.0, yaw, 0.0), sc, n, need=0.8, pts=ROOT_PTS[m]): continue
            yw = math.degrees(math.atan2(n[1], n[0]))
            if Ly.clash(m, r['x'] + n[0] * 20.0, r['y'] + n[1] * 20.0, rz - HANG[m] * sc, rz - 6.0, yw, hx=20.0, hy=70.0 * sc): continue
            if Ly.put(m, rx, ry, rz, yaw, 'tier_roots', scale=sc, fade=TIER_FADE) is not None: return True
    _skip('tier roots: no edge holds a drape'); return False


def _tier_tree(W, Ly, TI, x, y, z, rng):
    """a small banyan on the top: trunk on a flat disc, its crown clear of the stone over the top; -> True when placed"""
    if STATS['tier_tree'] >= CAP['tier_tree']: return False
    if not _flat(TI, x, y, z, 12.0, tol=6.0): _skip('tier tree: top not flat'); return False
    for m in [TIER_BANYAN[k] for k in rng.permutation(len(TIER_BANYAN))]:
        lo, hi = BOUNDS[m]
        sc = float(rng.uniform(150.0, 240.0) / hi[2])
        cr = 0.55 * max(hi[0] - lo[0], hi[1] - lo[1]) * sc            # the crown's reach round the trunk
        if mesh_near(TI, x - cr, y - cr, x + cr, y + cr, z + 30.0, z + hi[2] * sc): _skip('tier tree: stone in the crown'); continue
        if W.stone.hit(x, y, cr, z + 30.0, z + hi[2] * sc, 0.0): _skip('tier tree: stone in the crown (mask)'); continue
        if Ly.clash(m, x, y, z, z + hi[2] * sc, 0.0, hx=cr, hy=cr): _skip('tier tree: prop in the crown'); continue
        yaw = float(rng.uniform(0, 360))
        W.dressing, d0 = True, W.dressing
        try:
            e = Ly.put(m, x, y, z - 1.0, yaw, 'tier_tree', scale=sc, fade=TIER_FADE, tag='tree', ring_ok=True, on_stone=True)
        finally:
            W.dressing = d0
        if e is None: continue
        Ly.trunks.append((x, y, z)); Ly.trunk_m.append(m); Ly.TR = np.array(Ly.trunks, float).reshape(-1, 3)
        return True
    return False


def tier_plants(W, Ly, rng):
    TI = Ly.TI; st = W.stone
    if TI is None: return
    from scipy import ndimage
    from scipy.spatial import cKDTree
    I, J = np.nonzero(st.zt > -1e8)
    if not len(I): return
    BI, BJ = I // 4, J // 4                                     # the ground per 32-u block (as edge_cells)
    blocks = np.unique(BI * 100000 + BJ); bi, bj = blocks // 100000, blocks % 100000
    gb = L.height(PCK.GX0 + (bi * 4 + 2) * PCK.CELL, PCK.GY0 + (bj * 4 + 2) * PCK.CELL)
    gmap = dict(zip(blocks.tolist(), gb.tolist()))
    G = np.array([gmap[int(k)] for k in (BI * 100000 + BJ)])
    hi_ = st.zt[I, J] - G >= TIER_MIN
    M = np.zeros(st.zt.shape, bool); M[I[hi_], J[hi_]] = True
    dt = ndimage.distance_transform_edt(M) * PCK.CELL
    land_top = ndimage.distance_transform_edt(~(dt >= TIER_LAND_DT)) * PCK.CELL <= TIER_LAND_PAD      # tops a helicopter could take
    lab, nlab = ndimage.label(M, structure=np.ones((3, 3)))
    ci, cj = np.nonzero(M & (dt >= TIER_DT) & ~land_top)
    if not len(ci): return
    X = PCK.GX0 + (ci + 0.5) * PCK.CELL; Y = PCK.GY0 + (cj + 0.5) * PCK.CELL; Zt = st.zt[ci, cj]; LB = lab[ci, cj]
    ok = np.asarray(L.karst_dist(X, Y), float) > 150.0
    for (kx, ky, kr, kh, ks) in L.KARST_ALL: ok &= np.hypot(X - kx, Y - ky) > kr + 200.0
    for (lx, ly) in _tier_land(W): ok &= np.hypot(X - lx, Y - ly) > TIER_LAND_R
    KO = keep_out_many(W, X, Y, 40.0); ok &= KO == ''
    [_skip('tier: ' + w) for w in set(KO[KO != ''])]
    X, Y, Zt, LB, D_ = X[ok], Y[ok], Zt[ok], LB[ok], dt[ci[ok], cj[ok]]
    if not len(X): return
    E = edge_cells(st, TIER_MIN - 20.0); EK = cKDTree(E[:, :2]) if len(E) else None
    objs = ndimage.find_objects(lab)
    sites = []                                                  # (priority, x, y, zt, kind, component)
    for k in np.unique(LB):
        sl = objs[k - 1]; m_ = lab[sl] == k
        ext = ((sl[0].stop - sl[0].start) * PCK.CELL, (sl[1].stop - sl[1].start) * PCK.CELL)
        q = np.nonzero(LB == k)[0]
        tower = max(ext) <= TIER_TOWER and m_.sum() * PCK.CELL ** 2 <= 120000.0
        order = q[rng.permutation(len(q))]
        if tower:
            STATS['tier_towers'] += 1
            want = int(min(rng.randint(2, 6), 1 + m_.sum() * PCK.CELL ** 2 / 6000.0)); got = []
            for i in sorted(order, key=lambda i: -D_[i])[:max(1, len(order) // 3)] + list(order):     # the roomiest cells first (the tree)
                if len(got) >= want: break
                if all(math.hypot(X[i] - X[j], Y[i] - Y[j]) >= 60.0 for j in got): got.append(i)
            vis = _tier_vis(float(X[got[0]]), float(Y[got[0]])) if got else 0.0
            for n_, i in enumerate(got): sites.append((vis * (1.0 + 0.3 * rng.uniform()), float(X[i]), float(Y[i]), float(Zt[i]), 'tower' if n_ == 0 else 'tower+', int(k), float(D_[i])))
        else:
            got = []
            for i in order:
                if all(math.hypot(X[i] - X[j], Y[i] - Y[j]) >= sp for j, sp in got):
                    got.append((i, float(rng.uniform(*TIER_WALL_SP))))
            for (i, _) in got:
                v = _tier_vis(float(X[i]), float(Y[i]))
                sites.append((v * (0.6 + 0.6 * rng.uniform()), float(X[i]), float(Y[i]), float(Zt[i]), 'wall', int(k), float(D_[i])))
    sites.sort(key=lambda s: -s[0])
    STATS['tier_sites'] = len(sites)
    tree_tops = set()
    for (pri, x, y, zt, kind, comp, dd) in sites:
        if Ly.props >= MAX_PROPS: break
        if rng.uniform() > min(1.0, pri + 0.45): _skip('tier: unseen top'); continue
        z = _tier_top(TI, x, y, zt)
        for (jx, jy) in (() if z is not None else TIER_JIT):          # a crumbled or sloped spot: the flat beside it
            if keep_out(W, x + jx, y + jy): continue
            z = _tier_top(TI, x + jx, y + jy, zt)
            if z is not None: x, y = x + jx, y + jy; break
        if z is None: continue
        if on_walk_floor(W, x, y, z): _skip('tier: walk floor'); continue
        if Ly.near_existing(x, y, z, TIER_NEAR): _skip('tier: by ivy / roots'); continue
        if not Ly.far('any', x, y, 45.0): _skip('tier: by another piece'); continue
        if kind == 'tower' and EK is not None and pri >= 0.75 and dd >= 30.0 and comp not in tree_tops and STATS['tier_tree'] < CAP['tier_tree']:
            if _tier_tree(W, Ly, TI, x, y, z, rng):
                tree_tops.add(comp); _tier_roots(W, Ly, EK, E, x, y, z, rng); continue
        if EK is not None and rng.uniform() < (0.35 if kind == 'wall' else 0.25):
            if _tier_fern(W, Ly, EK, E, x, y, z, rng): continue
            _skip('tier fern: no edge holds one (a patch instead)')
        _tier_patch(W, Ly, TI, x, y, z, rng)


def build(W):
    if not ON:
        print('  flora detail (round 3): off (MV_DETAIL_FLORA=0)'); return STATS
    # (r3 review) where mv_stock already lists one of these models (rounded), the checks (check 13 via mv_stock.bounds_table) measure
    # with that entry: use the same one here, or a patch at the margin passes our test and fails theirs
    for k in list(BOUNDS):
        if k in S.STOCK: BOUNDS[k] = (tuple(S.STOCK[k][0]), tuple(S.STOCK[k][1]))
    # this layer's bounds into the table the World measures with (placer.Bounds caches per model: set them before any use)
    W.B.table.update(bounds_table())
    for k in list(bounds_table()): W.B.cache.pop(k, None)
    S.STOCK.update({k: v for k, v in bounds_table().items() if k not in S.STOCK})
    import time
    t0 = time.time(); rng = np.random.RandomState(7731)
    Ly = Layer(W)
    T = [t for t in getattr(W, 'view_solids', ()) if len(t)]
    Ly.TI = TriIndex(np.concatenate(T)) if T else None
    if Ly.TI is not None and (_on('EDGE') or _on('ROOTS') or _on('FERN') or _on('PATCH')):
        wall_pieces(W, Ly, rng); STATS['t_walls'] = round(time.time() - t0, 1)
    if _on('PATCH'): path_patches(W, Ly, np.random.RandomState(7732))
    if R5:                  # (r5) R10: after the parts above (their placements unchanged), before the flowers and drapes take the rest
        for k_, fn_, sd_ in (('BANK', bank_roots, 7741), ('BRIDGEVINE', bridge_vines, 7742), ('LIMBVINE', limb_vines, 7743), ('ROCKPATCH', rock_patches, 7744)):
            t1 = time.time()
            if _on(k_): fn_(W, Ly, np.random.RandomState(sd_))
            STATS['t_' + k_.lower()] = round(time.time() - t1, 1)
    if TIERS:               # (r6) V12: after the round-5 parts (their placements unchanged: its own RandomState), before the flowers and drapes
        t1 = time.time(); tier_plants(W, Ly, np.random.RandomState(7745)); STATS['t_tiers'] = round(time.time() - t1, 1)
    if _on('FLOWERS'): flower_swap(W, Ly, np.random.RandomState(7734))      # (before the banyan drapes: they take what is left of the budget)
    if _on('VINES'): banyan_vines(W, Ly, np.random.RandomState(7733))
    STATS['props'] = Ly.props; STATS['tris'] = Ly.tris; STATS['seconds'] = round(time.time() - t0, 1)
    W.flora_layer = Ly
    sk = STATS['skipped']; STATS['skipped'] = dict(sorted(sk.items(), key=lambda kv: -kv[1]))
    print('  flora detail (round 3): %s' % STATS)
    return STATS
