"""mg_monsoon places (stage 4): the firebase, the camp and its tunnels, the five flags, waterfall, marsh, karst nests, road and
crater dressing, then the jungle. Each place is its own function with its own seeded RandomState, so adding to one never
reshuffles another. Everything goes through prop() (placer footprints: optional dressing uses check=True and is skipped when it
would touch something already there).

Shared with mv_entities.py through the World object W (module global, made in build()):
  W.PL      the placer (footprints of every prop, keep-out discs for pads / pits / spawns / roads)
  W.sites   positions the script entities need (kit stations, flag poles, mounts, racks, boards, pads, tunnel mouths, walkable
            platform tops that are not terrain)
  W.exc     props whose origin is deliberately off the ground (stacked, hanging, in water, on a platform): check_world.py skips them

World geometry (not props) made here with create/primitives.py + meshedit.py: temple terraces and stairs, bridge abutments and
ramps, pit berms (swept rings), tunnel portal arches, waterfall boulders (noise-deformed), karst player clips. Weather: fxkit rain
tiles over the flags and bases only, one lightning timer.
"""
import os, sys, json, math, heapq
from collections import Counter
import numpy as np
import vmaplib, vmesh, vmapgen as G, placer
from vmaplib import ent
import layout as L
import mv_terrain as TER
import mv_stock as S
import mv_models as M
import terrain_img as TI
import mv_moss as MOSS
import lod_banyan as LB
from noise import cross, fbm, smoothstep

_CREATE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'create'))
if _CREATE not in sys.path: sys.path.append(_CREATE)       # appended: the project's own dmx / vmaplib / vmesh copies keep winning
import primitives as P
import meshedit as ME
import fxkit
if os.environ.get('MV_CLOUD_DATA'): import cloud_data; P.CATALOG = cloud_data.Catalog()       # the game's .fgd files are not in the cloud (never set on the PC)

DIRT = TER.ground_mat('materials/de_ancient/hr_ancient_ground_dirt_02_wet.vmat')     # W6 fix pass: our dry copies (tools/mv_ground.py)
MUD = TER.ground_mat('materials/de_ancient/hr_ancient_ground_mud_03_wet.vmat')
STONE = 'materials/de_ancient/hr_ancient_wall_stone_03_moss_wet.vmat'
STONE_TOP = 'materials/de_ancient/hr_ancient_wall_stone_01_grey_wet.vmat'
CONCRETE = 'materials/concrete/hr_c/hr_concrete_wall_004.vmat'
LADDER = 'materials/tools/toolsinvisibleladder_wood.vmat'
WOOD = 'materials/de_ancient/hr_ancient_ceiling_wood_01_base.vmat'
# walk-in huts (collision track, 16 Dec 2026): (length, width) of p_village.hooch; door on local +x at L/2, floor 10 u over the origin,
# door opening 78 u high (p_village.DOOR_H). Used to lift a hut on a slope so terrain never comes through its floor or blocks its
# doorway (check_play 12 found 3 sham doors: two huts sunk 16-22 u into rising ground, one with a drum on the doorstep)
HUTS = {'hooch_a': (220.0, 160.0), 'hooch_b': (180.0, 140.0), 'hooch_c': (260.0, 180.0)}
HUT_FLOOR, HUT_DOOR_H = 10.0, 78.0
# overhaul 3 integration: stacking height where the bounds top is not what the next one rests on. rocket_crate is an open crate whose
# lid leans beside it (bounds top 28.3, walls 24): stacked at 28.6 the upper crate floated 4-13 u over the lower one's walls and rockets
# (check_play 6, once its hulls were fitted to the drawn crate); its own floor plank lies on the walls at 24 and clears the lower lid
STACK_H = {'rocket_crate': 24.0}
DECK_LIP = 3.0         # the bridge ramps' head over BRIDGE_DECK_Z (bridge())
BUILDING_KEYS = ('hooch', 'camp_hut', 'school', 'gp_tent', 'fdc_bunker', 'bunker_', 'guard_tower', 'checkpoint', 'french_bunker', 'khmer_tower', 'khmer_gate',
                 'c123_fuselage', 'conex', 'market_stall', 'latrine', 'shrine')       # tools/check_play.py BUILDINGS
LADDER_MODEL = 'models/props/de_aztec/hr_aztec/aztec_scaffolding/aztec_scaffold_ladder_128.vmdl'
for _m in (DIRT, MUD, CONCRETE, WOOD): vmesh.TEX_SIZE[_m] = (1024, 1024)
# overhaul 7 round 2: de_ancient stone at Valve's own density (128 u a repeat; Hammer scale 0.0625 on the 2048 textures). vmesh.ancient_tile
# makes it so for every de_ancient wall / roof stone and paver whatever TEX_SIZE says; MV_ANCIENT_TILE=0 = 256 u as before
for _m in (STONE, STONE_TOP): vmesh.TEX_SIZE[_m] = vmesh.ANCIENT_WH if vmesh.ANCIENT_TILE else (1024, 1024)
vmesh.TEX_SIZE[LADDER] = (64, 64)
FIRE = 'particles/burning_fx/env_fire_small.vpcf'
SMOKE_DARK = 'particles/burning_fx/barrel_burning_engine_smoke_dark.vpcf'
SMOKESTACK = 'particles/ambient_fx/ambient_smokestack.vpcf'
STORM_AZ = (140.0, 205.0, 270.0)
STORM_FX = ('particles/rain_fx/storm_cloud_lightning.vpcf', 'particles/rain_fx/storm_lightning_01_branch_parent_01.vpcf')   # round 6 V20
PROBED_KEYS = ('foliage', 'palm', 'weeds', 'grass', 'rice_clump', 'rice_row', 'reeds', 'bamboo_clump', 'rubber_tree', 'dead_tree', 'vine', 'root', 'camo_net',
               'parachute', 'sandbag', 'ext/rs_', 'creeper_curtain')

W = None
# ---------------------------------------------------------------- overhaul 1: render budget per prop (check_world check 10 measures it)
# The valley is open, so vis culls little (docs/SKYBOX_PERF.md "Main map"): distance fade, LODs and the sun-shadow budget are the
# levers. Fade keys follow mg_trenchwarfare round 2 (ROUND2_PLAN J); heights decide what may fade without opening a sightline:
#   ground cover under 60 u (ferns, rice, grass sets, low plants): fade 2400-3200, no sun shadow (it hides nobody, even crouched)
#   concealing foliage 60-450 u (elephant grass, reeds, bushes, tall plants, small palms, bamboo): fade 5000-6000, where a standing
#     player is a few pixels in the fog; no sun shadow under 160 u
#   small clutter under 40 u that is not foliage (cans, baskets): fade 2600-3200, no sun shadow
#   trees, buildings, cover, vehicles: never fade here (banyans: jungle() decides by distance to where people walk)
TREE_KEYS = ('banyan', 'rubber_tree', 'dead_tree', 'rs_jungle_tree', 'palm_tree_0', 'palm_tree_hr', 'rs_coconut_palm', 'rs_jungle_palm', 'rs_mangrove')
# (gen 10, gen 9 render review M) a keep-out for trees in front of each B-court land gopura door, both faces: the gen 9 re-roll stood
# rubber trees and palms in the south door's view (one hid a lion) and a nypa palm dead centre in front of the west door. A box from
# the wall's centre line out GOPURA_KEEP[0] u (the body and footing reach 112 u, so ~200 u past the face) and GOPURA_KEEP[1] u to each
# side of the passage axis (the 192-u door + its jambs). A tree (GOPURA_KEEP_KEYS, trunk disc) there is placed as before and recorded,
# and World.drop_gopura() takes it out at the very end of build(), with what stands on or round it (its co-located *_vines drape,
# tree_root clusters, root cards and leaf litter round the trunk), so no draw anywhere changes. (Harness run 1 refused it in
# World.prop instead: callers skip their follow-on draws for a refused tree, and mv_detail_ground / mv_detail_flora read the tree
# list, so 45 tree_root yaws and a few banyans elsewhere re-rolled.) Dressing (walls, temple, ruins) and ring_ok props are not
# touched. MV_GOPURA_KEEP=0: as gen 9
GOPURA_KEEP = (312.0, 216.0)
NEARFIELD_LATE = True      # (round 7 R7-B) build() calls mv_nearfield after the last ground layer; mv_detail_ground then leaves it out
GOPURA_KEEP_KEYS = TREE_KEYS + ('palm', 'nypa', 'bamboo_clump', 'mangrove', 'foliage_large', 'dogwood')     # (harness run 1: 'bamboo' also took 4 village bamboo fences / walls; gen 10 render check: + the W door's bushes)
WET_CLEAR = 4.0            # overhaul 7 round 3: dry-ground plants and rubble stand on ground at least this far over layout.WATER_Z
SWEEP_MARGIN = 4.0         # overhaul 7 round 3: World.sweep_stone's margin for jungle scatter (see there)
SWEEP_DROP = [('aztec_tropical_foliage_medium_01', -2875.0, -105.0, 12.0)]   # gen 8: (model key, x, y, r) scatter that World.sweep_stone drops by position
FOLIAGE_KEYS = ('foliage', 'fern', 'grass', 'reeds', 'rice_clump', 'rice_row', 'taro', 'yucca', 'bush', 'weeds', 'plant', 'palm_tree_small', 'nypa', 'bamboo', 'zone_stake')
# fix pass (16 Dec): foliage 60-450 u tall (elephant grass, reeds, bushes, bamboo, small palms) can hide a player, so it fades only where
# the fog has nearly closed (cubemap fog 300-9,000 u, max 0.88: make_map): a door gunner 2,000 u up and 4,800 u out, or a scoped
# sniper, saw the grass vanish at 5,000-6,000 and the man in it stand on bare ground. Ground cover under 60 u and clutter keep their fade.
FADE_LOW, FADE_MID, FADE_CLUTTER = ('2400', '3200'), ('8500', '9000'), ('2600', '3200')
# overhaul 2 perf pass: mid-size dressing (40-120 u across) that is too low to be cover (under 30 u: baskets, jars, low crates, logs,
# rubble) faded only at the far plane; it now fades with the clutter's far band and casts no sun shadow (it has a baked / probe shadow).
# Anything 30 u or taller stays (a man crouched behind it must not stand on bare ground at range: the fix pass 16 Dec rule).
FADE_DRESS = ('3600', '4400')
DRESS_COVER_H = 30.0
BAND_SHADOW = 700.0          # overhaul 2: in-play banyans this far from where people walk cast no sun shadow (they still fade at BAND_FAR)


def gz(x, y):
    return L.gz(float(x), float(y))


def relief(model, x, y, yaw, sc=1.0):
    """how uneven the ground is under a footprint (max - min at the centre and the four corners)"""
    f = W.PL.footprint(model, x, y, 0.0, yaw, (sc,) * 3)
    c, s_ = math.cos(f['a']), math.sin(f['a']); hx, hy = f['h']
    xs = [f['c'][0]] + [f['c'][0] + c * a * hx - s_ * b * hy for a in (-1, 1) for b in (-1, 1)]
    ys = [f['c'][1]] + [f['c'][1] + s_ * a * hx + c * b * hy for a in (-1, 1) for b in (-1, 1)]
    g = L.height(np.array(xs), np.array(ys)); return float(g.max() - g.min())


def rot(yaw):
    a = math.radians(yaw)
    return math.cos(a), math.sin(a)


def tri_box(T, lo, hi):
    """per triangle of T (N, 3, 3): does it intersect the box lo..hi (separating axis test: 3 box axes, the face normal, 9 edge
    crosses). The same test as tools/check_play.py check 10."""
    lo = np.asarray(lo, float); hi = np.asarray(hi, float)
    c = (lo + hi) / 2; h = (hi - lo) / 2
    V = np.asarray(T, float) - c
    out = np.ones(len(V), bool)
    for a in range(3): out &= ~((V[:, :, a].min(1) > h[a]) | (V[:, :, a].max(1) < -h[a]))
    E = (V[:, 1] - V[:, 0], V[:, 2] - V[:, 1], V[:, 0] - V[:, 2])
    n = cross(E[0], E[1])
    out &= np.abs((n * V[:, 0]).sum(1)) <= (np.abs(n) * h).sum(1)
    for e in E:
        for a in range(3):
            ax = np.zeros(3); ax[a] = 1.0
            Lx = cross(ax, e)
            p = (V * Lx[:, None, :]).sum(2); rr = (np.abs(Lx) * h).sum(1)
            out &= ~((p.min(1) > rr) | (p.max(1) < -rr))
    return out


def local(x, y, yaw, lx, ly):
    """world position of the local point (lx, ly) of something at (x, y) turned by yaw"""
    c, s = rot(yaw)
    return x + c * lx - s * ly, y + s * lx + c * ly


# ---------------------------------------------------------------- overhaul 5 (track K): outside the ring wall
# The outer ring wall (layout RING, published by track W) closes the valley; the outside is the 3D skybox's (tools/make_sky.py). No ground
# eye sees the outside ground or anything up to 300 u over it past the wall (out/scratch_ov5/sky/seam.py), so props there are left out:
# the moat band (water) and the wall take nothing, nor does the inside within RING_CLEAR of the wall. What stays outside is a CANOPY of
# trees beyond the moat (trunk RING_BANK past the moat's outer edge, layout.moat_band; tree models RING_CANOPY_H tall or more): helicopters fly over that land (their box is a rectangle; at the chamfered
# corners it reaches 3.4 k u past the moat) and players on the landable karst crowns see it, and skybox content cannot stand where a
# helicopter flies (it draws behind everything). MV_RING_CULL=0 turns the filter off; MV_RING_CULL=1 applies it with the approved LEAD A
# polygon before layout has RING; MV_RING_CANOPY=0 also leaves out the canopy (the bare outer bank then shows from the air).
RING_LEADA = [(-5800.0, -1500.0), (-3000.0, -4600.0), (5600.0, -4600.0), (5600.0, 1500.0), (3000.0, 4600.0), (-5800.0, 4600.0)]
BAND_TREE_FADE = (2600.0, 3200.0)   # overhaul 6 W2 fix pass: trees in the freed band behind the foot line (World.ring_keep)
HIDDEN_PROUD = 4.0                  # overhaul 7 round 4 review: World.hidden_strip leaves out a strip whose top stands at most this over the ground
RING_CLEAR = 0.5 * float(getattr(L, 'RING_T', 96.0)) + 16.0     # wall half thickness (layout RING_T) + 16: no prop's footprint inside that
RING_BANK = 100.0                  # canopy trunks stand this far past the moat's outer edge, on the bank, not in the water
RING_CANOPY_H = 300.0              # tree models at least this tall (bounds x scale) make the canopy; undergrowth goes


def ring_polygon():
    """the ring polygon the filter uses, or None (filter off)"""
    env = os.environ.get('MV_RING_CULL', '')
    if env == '0': return None
    poly = getattr(L, 'RING', None)
    if poly is None and env == '1': poly = RING_LEADA
    return None if poly is None else [(float(p[0]), float(p[1])) for p in poly]


def ring_dist(poly, x, y):
    """signed distance from (x, y) to the ring wall's centre line: > 0 outside, < 0 inside (even-odd inside test). Only for
    MV_RING_CULL=1 without layout RING; with it, layout.ring_dist (mitred, the same numbers along the sides) is used"""
    best, inside = 1e18, False
    for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]):
        ex, ey = bx - ax, by - ay
        t = min(max(((x - ax) * ex + (y - ay) * ey) / (ex * ex + ey * ey), 0.0), 1.0)
        best = min(best, math.hypot(x - ax - t * ex, y - ay - t * ey))
        if (ay > y) != (by > y) and x < ex * (y - ay) / (ey + 1e-12) + ax: inside = not inside
    return -best if inside else best


class World:
    def __init__(self, d, group, out, T, karst, clone):
        self.d, self.group, self.out, self.T, self.karst, self.clone = d, group, out, T, karst, clone
        pj = os.path.join(os.path.dirname(os.path.abspath(out)), 'props.json')
        table, self.built = S.bounds_table(pj)
        self.B = placer.Bounds(props_json=pj, out=out, prefix='mv', table=table)
        self.PL = placer.Placer(bounds=self.B)
        self.count = {}; self.skipped = {}; self.exc = []; self.missing = set(); self.big_skips = []; self.rotors = []; self.rotor_skips = {}; self.bld = []; self.hut_lifts = []
        self.berms = []; self.berm_avoid = False      # overhaul 3: berm arcs (centre, r, half foot, a0, a1); clutter skips them when berm_avoid
        self.gap_guard = False                         # round 6 F1: clutter keeps out of the gaps between two solids (firebase(); MV_CLUTTER_GAP=0 off)
        if os.environ.get('MV_PLACES_WRECKS', '1') != '0': self.wrecks = []    # round 6 J8: the burnt wrecks for mv_overlay V9 / mv_dress_mil V10 (dicts model, x, y, yaw)
        self.solids = []; self._solid_cat = None
        # overhaul 6 W4.1 (Playtest 7: "tree stumps inside the large wall around the bridge"): the stone footprint mask (every stone world
        # mesh over the ground, mv_placecheck.StoneMask). Scatter layers keep STONE_MARGIN off it; the walls' own dressing (dressing True:
        # mv_khmer / mv_temple / mv_ruins) keeps its core out of the stone; sweep_stone() drops what later stone covered
        import mv_placecheck as PCK
        self.PCK = PCK; self.stone = PCK.StoneMask(); self.view_solids = []; self.dressing = False; self.scatter_ents = []; self.stone_cut = Counter(); self.stone_swept = Counter()
        # perf track (overhaul 2 point 11): stock banyan -> our LOD'd copy (tools/lod_banyan.py) where that copy is in the addon. Only the
        # entity's model changes: bounds, footprints, rotor / roof rules and every random draw still use the stock model
        self.lod_swap = LB.swap_table(out)
        # overhaul 5 integration (track L, OVERHAUL_5_STOCK K5): the heavy stock stone pieces whose LOD wrapper passed its audit
        if hasattr(LB, 'stock_swap_table'): self.lod_swap.update(LB.stock_swap_table(out))
        # overhaul 5 (track K): the walled valley (ring_keep)
        self.ring = ring_polygon(); self.ring_cut = Counter(); self.ring_canopy = Counter()
        self.foot_cut = Counter(); self.foot_other = Counter()          # overhaul 6 W2 (ring_keep)
        self.foot_band = Counter(); self.band_tree = False               # W2 fix pass: the band dressed again (ring_keep)
        self.tree_keep = []; self.tree_kept = Counter(); self.gop_doomed = []   # (gen 10) gopura door keep-outs for trees (GOPURA_KEEP, drop_gopura)
        self.sites = dict(kit={}, flagpole={}, mounts=[], racks=dict(ct=[], t=[]), board={}, guns=dict(ct=[], t=[]), pads=dict(ct=[], t=[]),
                          tunnels=[], surfaces=[], fires=[], nonav=[], seeds=[], waypoints=[], landing=[])

    # ---------------------------------------------------------------- props
    def probed(self, model, scale):
        if any(k in model for k in PROBED_KEYS): return True
        lo, hi = self.B(model)
        return max((hi[i] - lo[i]) * abs(scale[i]) for i in range(3)) < 40.0

    def budget(self, model, scale):
        """overhaul 1: (disableshadows, (fademindist, fademaxdist) or None) by the rules at the top of this file"""
        if any(k in model for k in TREE_KEYS): return '0', None
        lo, hi = self.B(model)
        h = (hi[2] - lo[2]) * abs(scale[2]); dim = max((hi[i] - lo[i]) * abs(scale[i]) for i in range(3))
        if any(k in model for k in FOLIAGE_KEYS):
            if h < 60.0: return '1', FADE_LOW
            if h < 450.0: return ('1' if h < 160.0 else '0'), FADE_MID
            return '0', None
        if dim < 40.0: return '1', FADE_CLUTTER
        if dim < 120.0 and h < DRESS_COVER_H and not any(k in model for k in BUILDING_KEYS): return '1', FADE_DRESS
        return '0', None

    def ring_keep(self, model, x, y, sc, trunk=None):
        """overhaul 5 (track K): may this prop stand here, given the ring wall? Inside: when its footprint (trees: the trunk) stays
        RING_CLEAR off the wall line. Outside: only canopy trees beyond the moat (see RING_CLEAR above). Counts what it leaves out."""
        lo, hi = self.B(model)
        tree = any(k in model for k in TREE_KEYS)
        if trunk is not None: r = trunk * abs(sc[0])
        elif tree: r = 0.12 * max(hi[0] - lo[0], hi[1] - lo[1]) * abs(sc[0])       # about the trunk and root flare of a banyan / palm
        else: r = 0.5 * math.hypot((hi[0] - lo[0]) * abs(sc[0]), (hi[1] - lo[1]) * abs(sc[1]))
        d = float(L.ring_dist(x, y)) if hasattr(L, 'ring_dist') and getattr(L, 'RING', None) is not None else ring_dist(self.ring, x, y)
        # overhaul 6 W2: the freed band between the FOOT line (mv_ruins' rubble and walls) and the ring: no trees, foliage or loose rocks
        # (nobody walks there; their triangles were drawn over the rubble from most of the valley). Anything else placed there is listed
        # (W.foot_other) for review, not cut: base and site layouts are fixed and were checked to stay inside the line
        # (W2 fix pass, review W2-R2) the band is no longer stripped: cut bare it read from the helicopters as a bald strip between the
        # ruins and the ring wall's exposed foot (443 -> 123 plants). Foliage, rocks and logs stay as the jungle places them; trees stay
        # too, faded out past BAND_TREE_FADE and without sun shadows (World.band_tree: prop() applies it), so they hide the wall's foot
        # from the helicopters and the foot line's players but cost nothing in the long views across the valley (occlusion proxy:
        # the band's 320 plants back unfaded +0.25 M on the grid average, trees faded at 3,200 u +0.08 M, foliage alone +0.03 M).
        # MV_FOOT_BAND=cut restores the W2 cut
        self.band_tree = False
        if d < -(r + RING_CLEAR) and hasattr(L, 'foot_dist') and os.environ.get('MV_FOOT', '1') != '0':
            fd = float(L.foot_dist(x, y))
            if fd > -min(r, 60.0):
                # (gen 10, gen 9 check_world W-P3) tree_root_cluster (mv_detail_ground ROOTS round the band banyans) is band dressing like a stump
                if tree or any(k in model for k in FOLIAGE_KEYS + ('rock', 'stone_0', 'rubble', 'collapsed', 'stump', 'log', 'tree_root')):
                    if os.environ.get('MV_FOOT_BAND', 'dress') == 'cut':
                        self.foot_cut[model] += 1
                        return False
                    self.foot_band[model] += 1
                    self.band_tree = bool(tree) and fd > 0.0
                    return True
                if 'punji' in model:        # (gen 10, gen 9 check_world W-P3) trap patches stay out of the freed band (F4: W.foot_other == 0)
                    self.foot_cut[model] += 1
                    return False
                self.foot_other[model] += 1
        if d < -(r + RING_CLEAR): return True
        moat_out = L.moat_band()[1] if hasattr(L, 'moat_band') else 48.0 + 96.0 + 600.0       # the moat's outer edge from the centre line
        if (tree and os.environ.get('MV_RING_CANOPY', '1') != '0' and d > moat_out + RING_BANK + r
                and (hi[2] - lo[2]) * abs(sc[2]) >= RING_CANOPY_H):
            self.ring_canopy[model] += 1
            return True
        self.ring_cut[model] += 1
        return False

    def ground(self, model, x, y, yaw, scale, fit):
        """z for a prop: 'o' = the ground under its origin, 'min' = the lowest ground under its footprint (never floats)"""
        if fit == 'o': return gz(x, y)
        f = self.PL.footprint(model, x, y, 0.0, yaw, scale)
        c, s = math.cos(f['a']), math.sin(f['a']); hx, hy = f['h']
        xs = [f['c'][0]] + [f['c'][0] + c * sx * hx - s * sy * hy for sx in (-1, 1) for sy in (-1, 1)]
        ys = [f['c'][1]] + [f['c'][1] + s * sx * hx + c * sy * hy for sx in (-1, 1) for sy in (-1, 1)]
        return float(L.height(np.array(xs), np.array(ys)).min())

    def hidden_strip(self, model, x, y, yaw, scale, fit='min', dz=0.0):
        """overhaul 7 round 4 (gen 7a check_play 6: aztec_wall_stone_05_edge_debris_01 at (-5400, 3268) 'floating' 52.9 u): True when a
        flat strip laid with fit / dz would have its top under layout.height at its footprint centre AND 60 % out toward each corner
        (check_play 6's samples). Laid at the lowest ground under it on a slope along its length, such a strip is buried there,
        and check_play 6 measures it against the next surface down (a wall footing, a tunnel roof) as floating. Gen 7a had 8 such
        (6 edge debris, 2 rubble_128_edge_02, all non-solid). (review) It is not buried whole: its low end still stands out of the slope (gen 7a,
        an 11 x 11 grid over the whole footprint: the debris' bounds top 2.7-3.4 u over the ground on 7-18 % of it, the two 128-u
        strips 16.4 / 16.8 u, a visible block of rubble), so a strip is left out only when its top stands at most HIDDEN_PROUD (4 u)
        over the ground anywhere on that grid: the 6 debris slivers go, the 2 rubble strips stay (neither was flagged). MV_HIDDEN_STRIPS=0:
        placed as before"""
        if os.environ.get('MV_HIDDEN_STRIPS', '1') == '0': return False
        sc = (scale,) * 3 if isinstance(scale, (int, float)) else tuple(scale)
        top = self.ground(model, x, y, yaw, sc, fit) + dz + self.B(model)[1][2] * sc[2]
        f = self.PL.footprint(model, x, y, 0.0, yaw, sc)
        c, s = math.cos(f['a']), math.sin(f['a']); hx, hy = f['h']
        xs = [f['c'][0]] + [f['c'][0] + 0.6 * (c * sx * hx - s * sy * hy) for sx in (-1, 1) for sy in (-1, 1)]
        ys = [f['c'][1]] + [f['c'][1] + 0.6 * (s * sx * hx + c * sy * hy) for sx in (-1, 1) for sy in (-1, 1)]
        if not (L.height(np.array(xs), np.array(ys)) > top).all(): return False
        u_, v_ = np.meshgrid(np.linspace(-1.0, 1.0, 11), np.linspace(-1.0, 1.0, 11)); u_ = u_.ravel() * hx; v_ = v_.ravel() * hy
        g_ = L.height(f['c'][0] + c * u_ - s * v_, f['c'][1] + s * u_ + c * v_)
        return bool(float((top - g_).max()) <= HIDDEN_PROUD)

    def hut_floor(self, hut, x, y, yaw, z):
        """the lowest origin z for a walk-in hut at (x, y): its floor (z + HUT_FLOOR) 4 u over the highest ground inside its walls, and
        its doorway (z + HUT_FLOOR + HUT_DOOR_H) 82 u over the ground on the doorstep (a standing 72-u player walks in under the lintel
        and the roof-cap clip). -> (z, ok): ok when the floor is at most 16 u over the doorstep (a step, no jump) and at most 36 u over
        the lowest ground under it (the stilts reach 40 u under the floor in p_village.hooch: no gap shows)"""
        L_, W_ = HUTS[hut]; c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        def w(lx, ly): return x + c * lx - s * ly, y + s * lx + c * ly
        inner = [w(lx, ly) for lx in np.linspace(-L_ / 2 + 12, L_ / 2 - 12, 7) for ly in np.linspace(-W_ / 2 + 12, W_ / 2 - 12, 5)]
        door = [w(L_ / 2 + d, ly) for d in (8.0, 24.0, 40.0) for ly in (-16.0, 0.0, 16.0)]
        gin = L.height(np.array([p[0] for p in inner]), np.array([p[1] for p in inner]))
        gi = float(gin.max()); gmin = float(gin.min())
        gdd = L.height(np.array([p[0] for p in door]), np.array([p[1] for p in door])); gd = float(gdd.max())
        z2 = max(z, gi + 4.0 - HUT_FLOOR, gd + 82.0 - HUT_FLOOR - HUT_DOOR_H)
        # overhaul 3 integration: the step is judged on the LOWEST doorstep ground too. The highest alone let hooch_b at (212, 2869)
        # through with the ground 7 u under its floor 40 u out but 25 u under it at the threshold (a dip in front of the door): a
        # 25-u step, check_play 12's only sham door after the collision track
        return z2, (z2 + HUT_FLOOR - float(gdd.min()) <= 16.0) and (z2 - gmin <= 36.0)

    def prop(self, name, x, y, z=None, yaw=0.0, pitch=0.0, roll=0.0, scale=1.0, stock=None, solid='6', reg=True, check=False, pad=0.0,
             dz=0.0, fit='o', tag=None, trunk=None, **kw):
        """prop_static. z None = on the ground (fit). reg: record the footprint; check: place only when it touches nothing recorded.
        trunk: footprint is a disc of this radius (trees). tag: why its origin is off the ground (check_world exception)."""
        model = stock or S.mv(name)
        sc = (scale,) * 3 if isinstance(scale, (int, float)) else tuple(scale)
        ring_ok = kw.pop('ring_ok', False)          # overhaul 5: dressing that belongs on or outside the ring wall (gates, moat ghats)
        gop_ = None
        if self.tree_keep and not ring_ok and not self.dressing and any(k in model for k in GOPURA_KEEP_KEYS) and 'tree_root' not in model:
            lo_k, hi_k = self.B(model)
            r_k = trunk * abs(sc[0]) if trunk is not None else 0.12 * max(hi_k[0] - lo_k[0], hi_k[1] - lo_k[1]) * abs(sc[0])
            for (gx_, gy_, nx_, ny_) in self.tree_keep:
                al_ = (x - gx_) * nx_ + (y - gy_) * ny_; la_ = -(x - gx_) * ny_ + (y - gy_) * nx_
                if abs(al_) <= GOPURA_KEEP[0] + r_k and abs(la_) <= GOPURA_KEEP[1] + r_k:
                    gop_ = (float(x), float(y), float(r_k), model); break
        if self.ring is not None and not ring_ok and not self.ring_keep(model, x, y, sc, trunk): return None
        if self.ring is not None and not ring_ok and self.band_tree:     # W2 fix pass: a tree in the freed band (see ring_keep)
            kw.update(fademindist='%g' % BAND_TREE_FADE[0], fademaxdist='%g' % BAND_TREE_FADE[1], disableshadows='1'); self.band_tree = False
        z_fit = False
        if z is None:
            z_fit = True
            z = self.ground(model, x, y, yaw, sc, fit)
            if fit != 'o' and abs(z - gz(x, y)) > 6.0 and tag is None: tag = 'slope'
        hut = model.split('/')[-1][:-5] if stock is None and model.split('/')[-1][:-5] in HUTS else None
        lift_ = None        # (gen 10) the hut_lifts entry, recorded only once the hut stands (gen 9 listed huts the overlap check then refused)
        if hut and z_fit:
            # collision track: a hut on rising ground is lifted until its floor clears the terrain and its doorway the doorstep; when
            # that leaves a step over 16 u or more than the stilts can hide, the door is turned (uphill first) or the hut is not placed
            for dyaw in (0.0, 180.0, 90.0, -90.0):
                z2, ok = self.hut_floor(hut, x, y, yaw + dyaw, z)
                if ok: break
            if not ok:
                self.big_skips.append('%s at (%.0f, %.0f): no door direction with a walkable doorstep (slope)' % (hut, x, y))
                return None
            if dyaw: lift_ = (hut + ' turned %+.0f' % dyaw, round(x), round(y), round(z2 - z, 1)); yaw = yaw + dyaw
            elif z2 > z + 0.5: lift_ = (hut, round(x), round(y), round(z2 - z, 1))
            if z2 > z + 6.0: tag = tag or 'slope'
            z = z2
        if name == 'log_fallen' and z_fit and not pitch and not roll:
            # (24 Dec) a 230-u trunk lies along the slope, sunk a little: level on its middle's height, an end or its root plate stood clear of the ground
            c_, s_ = math.cos(math.radians(yaw)), math.sin(math.radians(yaw)); h_ = L.height(x + c_ * 95.0 * np.array([-1.0, 0.0, 1.0]), y + s_ * 95.0 * np.array([-1.0, 0.0, 1.0]))
            pitch = max(-20.0, min(20.0, math.degrees(math.atan2(float(h_[0] - h_[2]), 190.0)))); z = min(float(h_[1]), 0.5 * float(h_[0] + h_[2])) - 3.0
        z += dz
        if dz and tag is None and abs(dz) > 6.0: tag = 'offset'
        stone_rec = None
        on_stone = kw.pop('on_stone', False)     # overhaul 7 V5: wall ivy hangs on the stone by design (mv_vines)
        if self.PCK.is_scatter(model) and not on_stone and os.environ.get('MV_STONE_KEEP', '1') != '0':
            # (the walls' own kit, mv_khmer.put / put_ground, passes ring_ok: dressing, core only)
            ok_, r_c, h_c, cs_c = self.stone_keep(model, x, y, z, sc, trunk, dressing=self.dressing or ring_ok, yaw=yaw)
            if not ok_:
                self.stone_cut[model] += 1
                return None
            stone_rec = (model, cs_c, z, r_c, h_c, z + self.B(model)[1][2] * sc[2], 0.0 if (self.dressing or ring_ok or solid != '0') else SWEEP_MARGIN)
        if trunk is not None:
            lo, hi = self.B(model)
            f = dict(c=(x, y), h=(trunk * sc[0] + pad, trunk * sc[0] + pad), a=0.0, z=(z, z + hi[2] * sc[2]), model=model)
        else:
            f = self.PL.footprint(model, x, y, z, yaw, sc, pad)
        hit = self.PL.hits(f) if check else None
        tree_like = trunk is not None or any(k in model for k in ('banyan', 'palm', 'tree', 'bamboo', 'mangrove', 'nypa'))
        if hit is None and tree_like and '_roots' not in model and self.bld:
            lo_, hi_ = self.B(model); cr_ = 0.8 * 0.3 * max(hi_[0] - lo_[0], hi_[1] - lo_[1]) * sc[0]
            for b_ in self.bld:                                  # 12 Nov review: no crown through a roof (check_play check 6)
                if abs(b_['c'][0] - x) > cr_ + 400.0 or abs(b_['c'][1] - y) > cr_ + 400.0: continue
                c_, s_ = math.cos(b_['a']), math.sin(b_['a']); dx_, dy_ = x - b_['c'][0], y - b_['c'][1]
                u_, v_ = dx_ * c_ + dy_ * s_, -dx_ * s_ + dy_ * c_
                if math.hypot(max(abs(u_) - b_['h'][0], 0.0), max(abs(v_) - b_['h'][1], 0.0)) < cr_: hit = b_; break
        if hit is None and self.rotors and not model.endswith(('psp_pad.vmdl',)) and tag != 'heli':
            crown = None
            if tree_like:
                lo_, hi_ = self.B(model); crown = 0.3 * max(hi_[0] - lo_[0], hi_[1] - lo_[1]) * sc[0]
            r_ = self.in_rotor(f if crown is None else dict(f, c=(x, y)), f['z'][1], crown)
            if r_ is not None:                                  # 12 Nov review: nothing over 24 u in a rotor cylinder, required or not
                self.rotor_skips[model.split('/')[-1][:-5]] = self.rotor_skips.get(model.split('/')[-1][:-5], 0) + 1
                return None
        if hit is not None:
            self.skipped[model] = self.skipped.get(model, 0) + 1
            if max(f['h']) > 95.0 and trunk is None and not kw.get('_quiet'):       # a building or vehicle that did not fit: say what was in the way
                self.big_skips.append('%s at (%.0f, %.0f) blocked by %s at (%.0f, %.0f)' % (model.split('/')[-1][:-5], x, y, hit['model'].split('/')[-1][:-5], hit['c'][0], hit['c'][1]))
            return None
        kw.pop('_quiet', None)
        if any(k in model for k in BUILDING_KEYS): self.bld.append(f)
        # pass 2 review: the pens were stuck pockets (step in over the trough, no way out). Overhaul 2 (collision audit, check_play 12): the
        # clip stood 2 u outside the pen's whole bounds up to 110 u, an invisible wall 74 u over a 36-u fence; now inside the fence line
        # (no grow) and 6 u over the lean-to's thatch (58)
        if model.endswith('/pig_pen.vmdl'): self.clip_footprint(f, h=64.0, grow=-2.0)
        # pass 3 review: a hut roof was a stuck pocket. Overhaul 2 (skink52: "collision around the buildings near flag A is dodgy"): the
        # clip was the hut's whole bounds (roof overhang + 2 u) from the ground up, so a player stopped 24 u short of every wattle wall and
        # of the door, at any height. It is a roof cap now: from the eave (the hull's roof box starts at 88 / 96) to 320 u
        if model.endswith(('/hooch_a.vmdl', '/hooch_b.vmdl', '/hooch_c.vmdl')):
            # overhaul 3 fix pass: the cap was a box from the eave (origin + 88) up, over the whole footprint: an invisible ceiling 78 u
            # over the hut floor inside every hooch (a jump stopped at head height, the table could not be jumped on). Now a roof shell:
            # two 55-degree wedges that sit on the thatch's outer surface (p_village.roof_hulls' top line), so the room under the thatch
            # is open and a player who lands on a roof slides off it (the thatch itself is 35-36 degrees, walkable)
            self.roof_clip(x, y, z, yaw, *HUTS[model.split('/')[-1][:-5]])
        # (overhaul 3 fix pass) walk-in rooms keep their nav: mv_entities.nav_play_mask leaves NONAV off these discs (village huts at
        # (-785, 2769) and (272, 2809) were wholly under NONAV, two more half covered: bots never cleared them)
        if reg and model.endswith(('/hooch_a.vmdl', '/hooch_b.vmdl', '/hooch_c.vmdl', '/bunker_large.vmdl', '/bunker_small.vmdl')):
            lo_, hi_ = self.B(model)
            self.sites.setdefault('interiors', []).append((round(x, 1), round(y, 1), round(math.hypot(hi_[0] - lo_[0], hi_[1] - lo_[1]) / 2.0, 1)))
            if hut and reg:                                     # the doorstep stays clear of dressing placed after the hut
                c_, s_ = math.cos(math.radians(yaw)), math.sin(math.radians(yaw)); dl = HUTS[hut][0] / 2 + 40.0
                self.keep(x + c_ * dl, y + s_ * dl, 36.0, z=z, h=120.0, name='doorstep')
        if reg:
            if pad:
                f = dict(f); f['h'] = (f['h'][0] - pad, f['h'][1] - pad)
            self.PL.add(f)
        shadows, fade = self.budget(model, sc)
        if 'disableshadows' in kw: shadows = kw.pop('disableshadows')
        if fade is not None and 'fademaxdist' not in kw: kw.update(fademindist=fade[0], fademaxdist=fade[1])
        # overhaul 7 V2: a stone kit piece lying on the ground takes its moss skin (the pale 'default' read as clean stone dropped on the grass)
        skin0 = kw.pop('skin', 'default')         # (world pass review) a base skin: stone_05 debris has no moss skin, its 'default' is pale
        skin_ = MOSS.ground_skin(model, skin0) if (tag == 'rock' or model in S.ROCKS) and z < gz(x, y) + 40.0 else skin0
        e = ent('prop_static', (x, y, z), (pitch, yaw, roll), group=self.group, model=self.lod_swap.get(model, model), rendercolor='255 255 255', skin=skin_, solid=solid,
                bakelighting='0' if self.probed(model, sc) else '1', disableshadows=shadows, lodlevel='-1', baketoworld='0', rendertocubemaps='1', **kw)
        if sc != (1, 1, 1): e.attr('scales')[2] = tuple(float(v) for v in sc)
        self.count[model] = self.count.get(model, 0) + 1
        if stone_rec is not None: self.scatter_ents.append((e,) + stone_rec)
        if stock is None and name not in self.built: self.missing.add(name)
        if tag:
            self.exc.append([model, round(x, 1), round(y, 1), round(z, 1), tag])
            # (integration) a swapped model (banyan copy, stock LOD wrapper) is in the vmap under its own path: list it under that too, so
            # check_world 2 / check_play 6 match the entity (the eroded crests on the wall tops read as 812 u off the ground)
            if self.lod_swap.get(model, model) != model: self.exc.append([self.lod_swap[model], round(x, 1), round(y, 1), round(z, 1), tag])
        self.last_z = z
        self.last_yaw = yaw         # (gen 10) the yaw the prop got (a hut's door may have been turned above): village() records it
        if lift_ is not None: self.hut_lifts.append(lift_)
        if gop_ is not None: self.gop_doomed.append((e,) + gop_)
        return e

    GOP_DEPS = ('tree_root', 'roots_edge', 'ground_leaves', 'banyan_medium_roots')

    def drop_gopura(self):
        """(gen 10) take out the trees recorded in the gopura door keep-outs (GOPURA_KEEP) and what belongs to them: anything at the same
        origin (the *_vines drape mv_detail_flora put on a banyan), and GOP_DEPS (root clusters, root cards, leaf litter) whose origin is
        within the trunk radius + 120 u. Called last in build(), so every draw was taken as in gen 9."""
        import vmaplib as VL
        if not self.gop_doomed: return 0
        ids = {id(d[0]) for d in self.gop_doomed}; T_ = [(d[1], d[2], d[3]) for d in self.gop_doomed]
        drop = []
        for c in VL.new_children:
            if getattr(c, 'type', None) != 'CMapEntity': continue
            try:
                kv = {a[0]: a[2] for a in c.attr('entity_properties')[2].attrs}
            except Exception:
                continue
            if kv.get('classname') != 'prop_static': continue
            m = kv.get('model', ''); o = c.attr('origin')[2]
            if id(c) in ids: drop.append((c, m)); continue
            for (tx, ty, tr) in T_:
                d_ = math.hypot(float(o[0]) - tx, float(o[1]) - ty)
                if d_ <= 4.0 or (d_ <= tr + 120.0 and any(k in m for k in self.GOP_DEPS)):
                    drop.append((c, m)); break
        did = {id(c) for c, _ in drop}
        VL.new_children[:] = [c for c in VL.new_children if id(c) not in did]
        for c, m in drop:
            VL.counts['prop_static'] = VL.counts.get('prop_static', 1) - 1
            self.count[m] = self.count.get(m, 1) - 1
            self.tree_kept[m] += 1
        return len(drop)

    def sprop(self, logical, x, y, z=None, yaw=0.0, **kw):
        """a piece of dressing from the model table (mv_models.STATIC): the converted model when it is in the addon, else our prop,
        else nothing. Returns the entity or None."""
        model = M.static(logical)
        if model is None: return None
        return self.prop(None, x, y, z, yaw, stock=model, **kw)

    def park(self, logical, x, y, yaw, search=260.0, step=40.0, max_slope=6.0, within=None, **kw):
        """a parked vehicle at (x, y) or the nearest spot within `search` where it touches nothing (keep-outs included) and the ground
        is level; -> (x, y) or None"""
        n = int(search / step)
        spots = sorted(((i * step, j * step) for i in range(-n, n + 1) for j in range(-n, n + 1) if math.hypot(i, j) * step <= search), key=lambda q: q[0] * q[0] + q[1] * q[1])
        sl_ = L.slope(np.array([x + q[0] for q in spots]), np.array([y + q[1] for q in spots]))      # pass 2: one vectorised slope call
        for (dx, dy), slv in zip(spots, sl_):
            px, py = x + dx, y + dy
            if within is not None and math.hypot(px - within[0], py - within[1]) > within[2]: continue
            if slv > max_slope or self.taken(M.static(logical), px, py, yaw, 10.0): continue
            # overhaul 2: the centre's slope alone let a jeep's corner hang over the firebase plateau's edge (check_play 6: 43 % buried, after
            # the CT sap's mouth took its old spot): the ground under the footprint's corners must lie within 16 u
            f_ = self.PL.footprint(M.static(logical), px, py, 0.0, yaw, (1.0, 1.0, 1.0)); c_, s_ = math.cos(f_['a']), math.sin(f_['a']); hx_, hy_ = f_['h']
            zc_ = L.height(np.array([f_['c'][0] + c_ * sx * hx_ - s_ * sy * hy_ for sx in (-1, 1) for sy in (-1, 1)]),
                           np.array([f_['c'][1] + s_ * sx * hx_ + c_ * sy * hy_ for sx in (-1, 1) for sy in (-1, 1)]))
            if float(np.max(zc_) - np.min(zc_)) > 16.0: continue
            if self.sprop(logical, px, py, None, yaw, fit='min', check=True, pad=10.0, _quiet=True, **kw) is not None: return (px, py)
        self.big_skips.append('%s: no free level spot within %.0f of (%.0f, %.0f)' % (logical, search, x, y))
        return None

    def mount(self, kind, team, x, y, yaw, z=None, cover=True, tag=None):
        """an emplaced gun: the stand (static), the script's gun part on its pintle (W.sites), the gunner's spot behind it and a
        sandbag horseshoe in front (the converted sandbag_cover, else a one-course arc of ours)"""
        g = M.pick(kind); zz = gz(x, y) if z is None else z
        self.prop(None, x, y, zz, yaw, stock=g['stand'], tag=tag)
        px, py = local(x, y, yaw, g['pintle'][0], g['pintle'][1]); seat = local(x, y, yaw, -g['seat_back'], 0.0)
        self.sites['mounts'].append(dict(kind=kind, team=team, pos=(px, py, zz + g['pintle'][2]), yaw=yaw, seat=seat))
        self.keep(seat[0], seat[1], 24.0, z=zz, name='seat')
        if z is None and team == 'any': self.keep_path([local(x, y, yaw, 90.0, 0.0), local(x, y, yaw, 420.0, 0.0)], 80.0, name='port')      # playtest 9b: nothing optional close in front of it (a log lay in the temple gun's line)
        if cover:
            cm = M.static('sandbag_cover')
            if cm is not None and (g['variant'] == 'ext' or g.get('cover') == 'ext'):
                cx, cy = local(x, y, yaw, 12.0, 0.0)
                self.prop(None, cx, cy, zz, yaw + 90.0, stock=cm, tag=tag)
            else:
                self.bag_arc(x, y, g['cover_r'], yaw - 78, yaw + 78, layers=1, model='sandbag_low', z=z, cap=False)
        return g

    def trunk_clip(self, x, y, z, r, h=110.0):
        """player clip round the trunk of a tree whose own hull is one convex blob (placed non-solid)"""
        self.clip(P.cylinder((x, y), r, z - 8.0, z + h, sides=6, mat=TER.CLIP))

    def cap(self, pts, model, layers, z=None):
        """pass 2 review: a player clip over a sandbag wall, from 16 u up to 70 u over its top. The staggered courses made a stair at
        every wall end (18-u steps), so players walked along the wall tops and dropped into gaps they could not climb out of (the
        firebase pit corners in check_play's pocket list). Bullets and grenades are not stopped by a player clip.
        (playtest 10, skink52: "invisible clips all over the US base ... on top of the sandbags": none any more. Simulated without them: nobody is stuck, the
        reports of that round, lane clips_camps. inner_clip())"""
        lo, hi = self.B(S.mv(model)); hw = (hi[1] - lo[1]) / 2 - 1.0; top = 200.0      # inside the bags' own footprint (no gap gets narrower); 200 u up: no roof is a step onto it
        pts = [tuple(q) for q in pts]
        if len(pts) == 2:      # a straight run: resample so the clip follows the ground
            n_ = max(1, int(math.hypot(pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]) / 48.0))
            pts = [(pts[0][0] + (pts[1][0] - pts[0][0]) * j / n_, pts[0][1] + (pts[1][1] - pts[0][1]) * j / n_) for j in range(n_ + 1)]
        path = [(x, y, (gz(x, y) if z is None else z)) for (x, y) in pts]
        try: self.inner_clip(P.sweep(path, [(-hw, 16.0), (hw, 16.0), (hw, top), (-hw, top)], mat=TER.CLIP))
        except ValueError: pass

    def roof_clip(self, x, y, z, yaw, L_, W_, wall_h=84.0, floor_z=10.0, ridge_k=0.42, overhang=22.0, steep=55.0):
        """overhaul 3 fix pass: a player clip over a gabled hooch roof only (p_village.hut_hulls / roof_hulls geometry, ridge along the
        hut's local x): one convex wedge a side from the roof's outer top line (eave + 2 to ridge + 12, plus 1 u) up to a knife edge
        over the ridge, its outer face `steep` degrees (over 45: nobody stands on it). The room under the thatch stays open.
        (playtest 10: off with the other inner clips; who lands on a roof walks down it)"""
        top = floor_z + wall_h; ridge = top + W_ * ridge_k + 12.0 + 1.0; eave = top - 6.0 + 2.0 + 1.0
        span = W_ / 2 + overhang + 2.0; xr = L_ / 2 + overhang + 2.0
        peak = eave + span * math.tan(math.radians(steep))
        for sd in (-1.0, 1.0):
            tri = [(sd * span, eave), (0.0, ridge), (0.0, peak)]
            # sweep along local x at the hut's height: sweep's sideways axis is -y for a +x path, so -sd puts the wedge on side sd
            sec = [(-a, b) for (a, b) in tri]
            sh = P.sweep([(x - xr, y, z), (x + xr, y, z)], sec, mat=TER.CLIP)
            self.inner_clip(P.rotate_z(sh, yaw, (x, y, 0.0)))

    def clip_footprint(self, f, h=110.0, grow=2.0, z_from=None):
        """a player clip box over a placed footprint (an enclosure nobody should drop into: pig pens); z_from: start this far over the
        footprint's base instead of under it (a roof cap that leaves the walls to the model's own hull)"""
        hx, hy = f['h'][0] + grow, f['h'][1] + grow; cx, cy = f['c']; z0 = f['z'][0]
        b = P.box((cx - hx, cy - hy, z0 - 6.0 if z_from is None else z0 + z_from), (cx + hx, cy + hy, z0 + h), mat=TER.CLIP)
        self.inner_clip(P.rotate_z(b, math.degrees(f['a']), (cx, cy, 0.0)))

    def scan(self, name, cx, cy, rmax, yaws, stock=None, step=40.0, max_slope=10.0, pad=8.0, rmin=0.0, ok=None, **kw):
        """pass 2 review: the first free spot for a prop anywhere in a disc (nearest the centre first, every yaw in turn); -> (x, y, yaw) or None"""
        model = stock or S.mv(name); n = int(rmax / step)
        spots = sorted(((i * step, j * step) for i in range(-n, n + 1) for j in range(-n, n + 1) if rmin <= math.hypot(i, j) * step <= rmax), key=lambda q: q[0] * q[0] + q[1] * q[1])
        sl_ = L.slope(np.array([cx + q[0] for q in spots]), np.array([cy + q[1] for q in spots])) if spots else []     # one vectorised call (L.slope is slow per point)
        for (dx, dy), slv in zip(spots, sl_):
            px, py = cx + dx, cy + dy
            if slv > max_slope or (ok is not None and not ok(px, py)): continue
            free_ = [yw for yw in yaws if not self.taken(model, px, py, yw, pad)]
            if not free_: continue
            for yw in free_:
                if self.prop(name, px, py, None, yw, stock=stock, check=True, pad=pad, _quiet=True, **kw) is not None: return (px, py, yw)
        self.big_skips.append('%s: no free spot in the disc r %.0f round (%.0f, %.0f)' % (name or stock, rmax, cx, cy))
        return None

    def keep(self, x, y, r, z=None, h=260.0, name='zone'):
        """keep-out disc (a square footprint) for optional dressing and trees: pads, pits, spawns, paths"""
        if z is None: z = gz(x, y)
        self.PL.add(dict(c=(x, y), h=(r, r), a=0.0, z=(z - 60.0, z + h), model='keepout/%s.vmdl' % name))

    def keep_path(self, pts, hw, step=None, name='path'):
        step = step or hw
        for a, b in zip(pts[:-1], pts[1:]):
            n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / step))
            for k in range(n + 1):
                self.keep(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n, hw, name=name)

    def keep_disc(self, x, y, R, z=None, name='pad', h=260.0):
        """a round keep-out (the square keep() of radius R reaches 1.41 R at its corners): a centre square and twelve small ones on the rim"""
        self.keep(x, y, R * 0.70, z=z, name=name, h=h)
        for a in range(0, 360, 30): self.keep(*L.pol((x, y), R * 0.84, a), R * 0.20, z=z, name=name, h=h)

    def rotor_ok(self, model, x, y, sc=1.0, lanes=True):
        """may something tall stand here: outside every pad's rotor cylinder (rotor radius + 60, tools/check_play.py check 4) by its own
        crown radius, and off the pads' approach lanes"""
        lo, hi = self.B(model); ex = 0.3 * max(hi[0] - lo[0], hi[1] - lo[1]) * sc; top = None
        for (hx, hy, rr, dirs, pz) in self.rotors:
            d = math.hypot(x - hx, y - hy)
            if d < rr + ex + 12.0: return False
            if lanes and d < 1850.0:
                for a in dirs:
                    c, s_ = rot(a); t = (x - hx) * c + (y - hy) * s_
                    if t > 0 and abs(-(x - hx) * s_ + (y - hy) * c) < ex + 56.0:
                        # 12 Nov review: the lane is a 30-degree glide from 60 u over the pad (check_play check 4); a crown under it is fine
                        if top is None: top = gz(x, y) + hi[2] * sc
                        if top + 48.0 > pz + 60.0 + 0.577 * max(t - ex, 0.0): return False
        return True

    def in_rotor(self, f, top, crown=None):
        """the pad whose rotor cylinder (rotor radius + 60, up to 600 u) a footprint reaching `top` stands in, or None. crown: a tree,
        measured from its trunk by 0.3 of its crown width as check_play does"""
        for (hx, hy, rr, dirs, pz) in self.rotors:
            if top <= pz + 24.0 or abs(f['c'][0] - hx) > rr + 700.0 or abs(f['c'][1] - hy) > rr + 700.0: continue
            if crown is not None: d = math.hypot(f['c'][0] - hx, f['c'][1] - hy) - crown
            else:
                c, s_ = math.cos(f['a']), math.sin(f['a']); dx, dy = hx - f['c'][0], hy - f['c'][1]
                u, v = dx * c + dy * s_, -dx * s_ + dy * c
                d = math.hypot(max(abs(u) - f['h'][0], 0.0), max(abs(v) - f['h'][1], 0.0))
            if d < rr: return (hx, hy)
        return None

    def taken(self, model, x, y, yaw, pad=0.0, scale=1.0):
        """quick test before the slow ground calls: does the model's footprint here touch anything recorded, at any height"""
        sc = (scale,) * 3 if isinstance(scale, (int, float)) else tuple(scale)
        f = self.PL.footprint(model, x, y, 0.0, yaw, sc, pad); f['z'] = (-1e6, 1e6)
        return self.PL.hits(f) is not None

    def fit(self, name, x, y, yaw, search=200.0, step=40.0, max_slope=14.0, stock=None, within=None, max_relief=None, **kw):
        """a prop at (x, y) or the nearest free spot within `search`; -> (x, y) or None (listed in big_skips). max_relief (overhaul 5
        Q1): skip spots where the ground under the footprint varies more than this (a corner would hang over a terrace edge)"""
        n = int(search / step)
        spots = sorted(((i * step, j * step) for i in range(-n, n + 1) for j in range(-n, n + 1) if math.hypot(i, j) * step <= search), key=lambda q: q[0] * q[0] + q[1] * q[1])
        kw.setdefault('pad', 6.0)
        for dx, dy in spots:
            px, py = x + dx, y + dy
            if within is not None and math.hypot(px - within[0], py - within[1]) > within[2]: continue
            if self.taken(stock or S.mv(name), px, py, yaw, kw.get('pad', 0.0), kw.get('scale', 1.0)) or float(L.slope(px, py)) > max_slope: continue
            if max_relief is not None and relief(stock or S.mv(name), px, py, yaw, kw.get('scale', 1.0)) > max_relief: continue
            if self.prop(name, px, py, None, yaw, stock=stock, check=True, _quiet=True, **kw) is not None: return (px, py)
        self.big_skips.append('%s: no free spot within %.0f of (%.0f, %.0f)' % (name or stock, search, x, y))
        return None

    def ladder(self, x, y, z0, z1, yaw):
        """a climbable ladder at (x, y) from z0 to z1, its rungs facing yaw (the climber stands on that side): the stock wooden
        scaffold ladder (128 u pieces, not solid) and the invisible ladder volume"""
        c_, s_ = rot(yaw); Rm = np.array([[c_, -s_, 0], [s_, c_, 0], [0, 0, 1.0]])
        vmesh.mesh_node(vmesh.oriented_box_mesh((x + c_ * 6.0, y + s_ * 6.0, (z0 + z1) / 2 + 8.0), (8.0, 15.0, (z1 - z0) / 2 + 8.0), Rm, LADDER), self.group, bake=False,
                        shadows=False, visexclude=True)
        zz = z0
        while zz < z1 - 8.0:
            self.prop(None, x, y, zz, yaw, stock=LADDER_MODEL, solid='0', reg=False, tag='platform'); zz += 128.0
        self.keep(x + c_ * 34.0, y + s_ * 34.0, 22.0, z=z0, name='ladder')

    def hull_hits(self, x, y, z0, z1, r=16.0):
        """does a player-sized box (x +- r, y +- r, z0..z1) touch any solid world mesh or player clip made so far"""
        c = self._solid_cat                      # [box of each solid (lo x y z, hi x y z), how many are in, solid -> (tris, tris' lo, hi)]
        if c is None: c = self._solid_cat = [np.empty((1024, 6)), 0, {}]
        n = len(self.solids)
        if len(c[0]) < n: c[0] = np.concatenate([c[0], np.empty((n + 1024, 6))])
        for i in range(c[1], n):
            T = self.solids[i]; c[0][i] = np.concatenate([T.min((0, 1)), T.max((0, 1))]) if len(T) else (np.inf,) * 3 + (-np.inf,) * 3
        c[1] = n; b = c[0][:n].T
        lo = np.array([x - r, y - r, z0]); hi = np.array([x + r, y + r, z1])
        for i in np.nonzero((b[3] >= lo[0]) & (b[0] <= hi[0]) & (b[4] >= lo[1]) & (b[1] <= hi[1]) & (b[5] >= lo[2]) & (b[2] <= hi[2]))[0].tolist():
            if i not in c[2]: T = self.solids[i]; c[2][i] = (T, T.min(1), T.max(1))
            T, tmin, tmax = c[2][i]
            k = np.nonzero((tmax >= lo).all(1) & (tmin <= hi).all(1))[0]
            if len(k) and tri_box(T[k], lo, hi).any(): return True
        return False

    def hit_soft(self, f, why=None, tag='', ignore=(), soft=('keepout/',)):
        """overhaul 2: the first recorded footprint f touches, skipping models that start with one of `soft` (placement reservations)
        or contain one of `ignore`; -> the footprint or None. why: a Counter of what was in the way"""
        PL = self.PL; seen = set()
        for k in PL._keys(f):
            for idx in PL.grid.get(k, ()):
                if idx in seen: continue
                seen.add(idx); g = PL.items[idx]; m_ = g.get('model', '')
                if m_.startswith(soft) or any(k_ in m_ for k_ in ignore): continue
                if PL.overlap(f, g, PL.skip_degenerate):
                    if why is not None: why[tag + m_.split('/')[-1][:-5]] += 1
                    return g
        return None

    def free_solid(self, x, y, r=18.0, z=None, h=72.0, why=None, ignore=()):
        """overhaul 2: like free(), but keep-out discs (roads, spawns, seeds: placement reservations, nothing a player bumps into) do not
        count: for a spot a player only stands on (the aid station's USE prompt). why: a Counter of what was in the way"""
        if z is None: z = gz(x, y)
        f = dict(c=(x, y), h=(r, r), a=0.0, z=(z + 1.0, z + h), model='probe'); PL = self.PL; seen = set()
        for k in PL._keys(f):
            for idx in PL.grid.get(k, ()):
                if idx in seen: continue
                seen.add(idx); g = PL.items[idx]
                if g.get('model', '').startswith('keepout/') or any(k in g.get('model', '') for k in ignore): continue
                if PL.overlap(f, g, PL.skip_degenerate):
                    if why is not None: why['prompt: ' + g.get('model', '?').split('/')[-1][:-5]] += 1
                    return False
        return True

    def free(self, x, y, r=18.0, z=None, h=72.0):
        if z is None: z = gz(x, y)
        return self.PL.hits(dict(c=(x, y), h=(r, r), a=0.0, z=(z + 1.0, z + h), model='probe')) is None

    # ---------------------------------------------------------------- world geometry
    def solid_tris(self, verts, faces):
        """playtest 1 (T spawns in a rocket pit's berm clip): every solid world mesh and player clip is kept as triangles, so a spawn
        or seat can be tested with a real player hull (mv_entities.stand; tools/check_play.py check 10 does the same on the vmap)"""
        V = np.asarray(verts, float)
        tri = [(V[f[0]], V[f[k]], V[f[k + 1]]) for f in faces for k in range(1, len(f) - 1)]
        if tri: self.solids.append(np.array(tri, float))

    def undersides(self, shape):
        """overhaul 6 W4.4 (Playtest 7: "no texture on the underside of the wall on the walkway between C and the bridge"): a face that
        points down and has a nodraw material stays nodraw only where it is buried (every vertex at most 2 u over the ground). Over the
        ground (a gopura's passage soffit, a water gate's arch, a course or panel that overhangs the one under it, a cornice) it takes
        the shape's own side stone. check_world 16 (tools/mv_placecheck.py) tests the result on the vmap."""
        v, f, m = shape
        V = np.asarray(v, float); idx = []
        for i, (fc, mm) in enumerate(zip(f, m)):
            if mm != TER.NODRAW or len(fc) < 3: continue
            nrm = np.asarray(P.newell(v, fc), float)
            ln = float(np.linalg.norm(nrm))
            if ln > 1e-9 and nrm[2] / ln < -0.5: idx.append(i)
        if not idx: return shape
        side = Counter(mm for fc, mm in zip(f, m) if 'materials/tools/' not in mm)
        if not side: return shape
        stone = side.most_common(1)[0][0]
        vs = sorted({j for i in idx for j in f[i]}); g = dict(zip(vs, L.height(V[vs, 0], V[vs, 1]).tolist()))
        m2 = list(m); n_ = 0
        for i in idx:
            if any(V[j, 2] > g[j] + 2.0 for j in f[i]): m2[i] = stone; n_ += 1
        if n_: self.under_fixed = getattr(self, 'under_fixed', 0) + n_
        return (v, f, m2) if n_ else shape

    def stone_add(self, v, f, m):
        """W4.1: the stone faces of a world mesh into the stone mask (the parts over the ground)"""
        if not any(self.PCK.is_stone(mm) for mm in m): return
        V = np.asarray(v, float)
        tri = [(V[fc[0]], V[fc[k]], V[fc[k + 1]]) for fc, mm in zip(f, m) if self.PCK.is_stone(mm) for k in range(1, len(fc) - 1)]
        if not tri: return
        T = np.array(tri, float); c = T.mean(1)
        T = T[T[:, :, 2].max(1) > L.height(c[:, 0], c[:, 1]) - 2.0]
        self.stone.add_tris(T)

    def stone_keep(self, model, x, y, z, sc, trunk=None, dressing=False, yaw=0.0):
        """W4.1: may this scatter instance stand here, given the stone? -> (ok, core radius, core height, core centres)
        (W4 fix pass, review W4-R3: a model without a known trunk is tested round its bounds' centre too)"""
        lo, hi = self.B(model)
        r, h = self.PCK.core(model, lo, hi, sc, trunk=trunk)
        cs = [(x + dx, y + dy) for dx, dy in self.PCK.core_centres(model, lo, hi, sc, yaw, trunk=trunk)]
        for cx, cy in cs:
            if self.stone.hit(cx, cy, r, z, z + h, 0.0 if dressing else self.PCK.STONE_MARGIN): return False, r, h, cs
        return True, r, h, cs

    def sweep_stone(self):
        """W4.1: after the last stone (mv_ruins' cover comes after the jungle): drop every scatter instance whose core a later stone mesh
        covers (no margin here: the cover's own overgrowth stays). Overhaul 7 round 3: scatter that was placed with the full
        STONE_MARGIN and has no collision (the jungle layers' plants, not the walls' own dressing, not a solid rock or log: cover
        stays as it was) is swept with SWEEP_MARGIN (4 u, half a mask cell): gen 5's one
        check_world 13 plant (aztec_tropical_foliage_medium_01 at (-2875, -105)) had its core 2 u into the corner of a ruin cover slab
        built after it, a one-cell graze the sweep's mask did not see"""
        import vmaplib as VL
        drop = []; self.lion_swept = Counter(); lion_ids = set()
        for rec in self.scatter_ents:
            e, model, cs, z, r, h, top = rec[:7]; mg = rec[7] if len(rec) > 7 else 0.0
            if any(self.stone.hit(x, y, r, z, z + h, mg) for x, y in cs): drop.append(rec); continue
            # gen 8 (round 5B R10 review): named grazes the mask cannot see (check_world 13 on gen 7a: a plant's core 2 u into a ruin cover
            # slab's corner, a one-cell graze at margin 0); dropped by position. A spot that no longer matches after a layout change is not hit
            if cs and any(k_ in model and math.hypot(cs[0][0] - x_, cs[0][1] - y_) <= r_ for k_, x_, y_, r_ in SWEEP_DROP): drop.append(rec); continue
            # W4 fix pass (review W4-R6): a plant placed before a lion pair, standing in its view corridor above the corridor's floor
            for (cx, cy, hx, hy, a, z0, z1) in getattr(self, 'lion_views', ()):
                if top <= z0 or z >= z1: continue
                ca, sa = math.cos(a), math.sin(a)
                if any(abs((x - cx) * ca + (y - cy) * sa) <= hx + r and abs(-(x - cx) * sa + (y - cy) * ca) <= hy + r for x, y in cs):
                    drop.append(rec); self.lion_swept[model] += 1; lion_ids.add(id(e)); break
        if not drop: return 0
        ids = {id(rec[0]) for rec in drop}
        VL.new_children[:] = [c for c in VL.new_children if id(c) not in ids]
        for e, model, *_ in drop:
            VL.counts['prop_static'] = VL.counts.get('prop_static', 1) - 1
            self.count[model] = self.count.get(model, 1) - 1
            if id(e) not in lion_ids: self.stone_swept[model] += 1
        return len(drop)

    def unfight(self, shape):
        """overhaul 6 W4.3 (Playtest 7: "z-fighting in several areas"): a face of this shape that lies in the plane of an earlier face
        (of this shape or of any world mesh placed before it) facing the same way (within 0.5 u, normals within 5 deg) and overlaps it
        is moved ZF_NUDGE (0.75 u) back into its own solid (W4 fix pass: or 0.75 u out, see below), so one face alone shows there (wall corners: a run's end face in the
        next run's outer face; a buttress's side in a module's side; bay ends; temple gallery soffits). Only faces whose neighbours all
        stand square to them are moved (boxes, the top of a frustum), so every face stays flat; check_world 15 tests the result."""
        v, f, m = shape
        V = np.asarray(v, float); nf = len(f)
        if not hasattr(self, 'zf_reg'): self.zf_reg = {}; self.zf_moved = 0; self.zf_skipped = 0
        reg = self.zf_reg; PCK = self.PCK
        N = []; D = []
        for fc in f:
            nn = np.asarray(P.newell(v, fc), float); ln = float(np.linalg.norm(nn)); nn = nn / ln if ln > 1e-9 else nn
            N.append(nn); D.append(float(nn @ V[fc[0]]))
        vf = {}
        for i, fc in enumerate(f):
            for j in fc: vf.setdefault(j, []).append(i)
        def key(nn, d): return (int(round(nn[0] * 40)), int(round(nn[1] * 40)), int(round(nn[2] * 40)), int(math.floor(d)))
        def tris(fc): return [np.array([V[fc[0]], V[fc[k]], V[fc[k + 1]]]) for k in range(1, len(fc) - 1)]
        moved = set(); local = []; LB_ = np.empty((7, nf))         # LB_: d, lo, hi of each face in local, for find's first look
        def lset(k, e): LB_[0, k] = e[1]; LB_[1:4, k] = e[2]; LB_[4:7, k] = e[3]
        def flat(g):
            q = V[f[g]]
            if len(q) < 4: return True
            nn = np.asarray(P.newell(V, f[g]), float); ln = float(np.linalg.norm(nn))
            return ln > 1e-9 and float(np.abs((q - q[0]) @ (nn / ln)).max()) < 1e-3
        def inner(i):
            """face i lies at least 1 u inside the shape's extent along its own normal"""
            return float(V[f[i][0]] @ N[i]) < float((V @ N[i]).max()) - 1.0
        def try_move(i, out_=False):
            """move face i 0.75 u back along its normal (out_: 0.75 u out) when every face that shares a corner with it stays flat
            (boxes, frustums)"""
            if not out_ and float((V @ N[i]).max() - (V @ N[i]).min()) <= 3.0: return False
            old = {j: V[j].copy() for j in f[i]}
            for j in f[i]: V[j] = V[j] + N[i] * (0.75 if out_ else -0.75)
            if all(flat(g) for j in f[i] for g in vf[j]): return True
            for j, p in old.items(): V[j] = p
            return False
        skip_m = lambda mm: 'materials/tools/' in mm or 'water' in mm or 'mv/ground/' in mm or 'groundmud' in mm
        def find(i, Ti, lo, hi, di):
            """the first earlier face (registry or this shape) coplanar with face i at plane di, same facing, overlapping it"""
            k0 = key(N[i], di); cands = []
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        for dd in (-1, 0, 1): cands += reg.get((k0[0] + dx, k0[1] + dy, k0[2] + dz, k0[3] + dd), ())
            a0, a1, a2 = (hi + 0.01).tolist(); b0, b1, b2 = (lo - 0.01).tolist()
            cands = [c for c in cands if abs(c[1] - di) <= 0.5 and not (c[2][0] > a0 or c[2][1] > a1 or c[2][2] > a2 or c[3][0] < b0 or c[3][1] < b1 or c[3][2] < b2)]
            q = LB_[:, :len(local)]
            cands += [local[k] for k in np.nonzero((np.abs(q[0] - di) <= 0.5) & (q[1] <= a0) & (q[2] <= a1) & (q[3] <= a2) & (q[4] >= b0) & (q[5] >= b1) & (q[6] >= b2))[0].tolist()]
            for (nn, d, lo2, hi2, T2, *li) in cands:
                if float(nn @ N[i]) < 0.996: continue
                ov_ = sum(PCK.tri_overlap(a, b, N[i]) for a in Ti for b in T2)
                if ov_ > 0.5: return True, (li[0] if li else None), ov_, T2
            return False, None, 0.0, None
        for i, fc in enumerate(f):
            if skip_m(m[i]) or float(np.linalg.norm(N[i])) < 0.5: continue
            Ti = tris(fc); lo = V[fc].min(0); hi = V[fc].max(0)
            hit, other, ov_, T2_ = find(i, Ti, lo, hi, D[i])
            if hit:
                # W4 pass 2 lesson: moving a face that lies on the shape's own outer extent BACK opened 0.75-u see-through slits where
                # the next bay (a later mesh) abuts it. So a face moves back only when it lies inside its shape's extent (a buttress
                # side in a module's side, a course end inside the bay) or when the other face covers it whole (nothing of it is left
                # to open a slit). W4 fix pass (review W4-R1): every other pair (wall corners across two runs, bay ends at the extent,
                # gallery soffits, partial overlaps) has the face moved 0.75 u OUT instead: the solid grows over the other face, which
                # can never open a slit (it pushes 0.75 u into whatever abuts it)
                ar_ = lambda TT: sum(0.5 * float(np.linalg.norm(np.cross(t[1] - t[0], t[2] - t[0]))) for t in TT)
                cov_i = ov_ / max(ar_(Ti), 1e-6); cov_o = ov_ / max(ar_(T2_), 1e-6)
                done = None
                if other is None:
                    if cov_i > 0.97 and try_move(i): done = i
                    elif try_move(i, out_=True): done = i; self.zf_out = getattr(self, 'zf_out', 0) + 1
                else:
                    if inner(i) and try_move(i): done = i
                    elif other not in moved and inner(other) and try_move(other): done = other
                    elif cov_i > 0.97 and try_move(i): done = i
                    elif other not in moved and cov_o > 0.97 and try_move(other): done = other
                    elif try_move(i, out_=True): done = i; self.zf_out = getattr(self, 'zf_out', 0) + 1
                # W4 fix pass 2 lesson: two later faces over one earlier face both moved out 0.75 u and met again (the C2 gallery
                # soffits 3040 / 3218 at z 357.8): a face moved out is tested again at its new plane and moved on, up to 3 steps
                if done == i:
                    for _ in range(2):
                        Ti_ = tris(fc); d_ = float(N[i] @ V[fc[0]])
                        h2 = find(i, Ti_, V[fc].min(0), V[fc].max(0), d_)
                        if not h2[0] or not try_move(i, out_=True): break
                        self.zf_out2 = getattr(self, 'zf_out2', 0) + 1
                if done is None: self.zf_skipped += 1
                else:
                    moved.add(done); self.zf_moved += 1
                    if done == i: Ti = tris(fc); lo = V[fc].min(0); hi = V[fc].max(0)
                    else:
                        for k_l, e_l in enumerate(local):
                            if e_l[5] == other:
                                fo = f[other]; local[k_l] = (N[other], float(N[other] @ V[fo[0]]), V[fo].min(0), V[fo].max(0), tris(fo), other); lset(k_l, local[k_l])
            local.append((N[i], float(N[i] @ V[fc[0]]), lo, hi, Ti, i)); lset(len(local) - 1, local[-1])
        # (overhaul 6 integration: a second pass that re-tested the faces next to a moved face was tried and taken out again: on the
        # ring it pushed bay ends and outer faces round until the inner faces overlapped over 2,100-2,500 u2, out/ov6/integ/placecheck_pass1.json)
        out = (([tuple(map(float, p)) for p in V], f, m) if moved else shape)
        # register every visible face of the result
        V2 = np.asarray(out[0], float)
        for i, fc in enumerate(f):
            if skip_m(m[i]) or float(np.linalg.norm(N[i])) < 0.5: continue
            d = float(N[i] @ V2[fc[0]])
            reg.setdefault(key(N[i], d), []).append((N[i], d, V2[fc].min(0).tolist(), V2[fc].max(0).tolist(), [np.array([V2[fc[0]], V2[fc[k]], V2[fc[k + 1]]]) for k in range(1, len(fc) - 1)]))
        return out

    def shape(self, shape, bake=True, shadows=True, visexclude=False, paint=None, smoothing=None, uvmap=None, paint_y=None, gmoss=1.0):
        """smoothing: an angle (deg) -> smooth vertex normals across faces within it (vmesh.polymesh_open smooth=: CS2 shades a mesh
        with its stored normals, the node's smoothingAngle is ignored); None = flat, as boxes should be. uvmap: None = Hammer's planar
        default per face; ('rock', cx, cy, repeat_u) = rock_uvs() on the final mesh (a boulder: no texture seam over its crown).
        paint_y (round 2): vertex paint .y, the topmoss amount of Valve's 3-layer topmoss blends (mv_moss.TOPMOSS): a number for every
        vertex or a function of the position; None = mv_moss.topmoss_y (noisy, mossy tops and ledges, clean walk floors) whenever the
        mesh has a TOPMOSS face (the paint stream is then always written). gmoss (playtest 9): share of the ground moss it takes (steps
        people walk on stay readable as steps)"""
        probs = P.check(shape)
        if probs: raise ValueError('bad shape: ' + '; '.join(probs[:3]))
        if not visexclude:
            shape = self.undersides(shape)
            if os.environ.get('MV_UNFIGHT', '1') != '0':
                shape = self.unfight(shape)
                probs = P.check(shape)
                if probs: raise ValueError('bad shape after the z-fight nudge: ' + '; '.join(probs[:3]))
        v, f, m = shape
        # overhaul 7 V2: bare grey stone near the ground -> Valve's moss blend of it, sliced low, moss painted up from the ground
        floor = None
        v, f, m, mossy = MOSS.prepare(v, f, m) if not visexclude else (v, f, m, False)
        # overhaul 7 world pass: full-moss slabs -> the moss blend, diced, a noisy moss floor painted (after prepare: both slice, and
        # floor is per vertex of the final mesh)
        if not visexclude: v, f, m, floor = MOSS.full_moss(v, f, m)
        n0 = len(self.solids); self.solid_tris(v, f)
        if not visexclude and len(self.solids) > n0: self.view_solids.append(self.solids[-1])      # W4.2: what a lion's view rays test (no clips)
        self.stone_add(v, f, m)
        pa = ti = None
        if paint is not None:
            pa = np.array([[float(paint(p)), 0.0, 0.0, 0.0] for p in v]); ti = np.ones((len(v), 4))
            pa[:, 2] = TER.wet_z(np.asarray(v)[:, 0], np.asarray(v)[:, 1], np.asarray(v)[:, 2])     # W6: z = wetness, only near water
        if mossy:
            if pa is None:
                pa = np.zeros((len(v), 4)); ti = np.ones((len(v), 4))
                pa[:, 2] = TER.wet_z(np.asarray(v)[:, 0], np.asarray(v)[:, 1], np.asarray(v)[:, 2])
            pa[:, 0] = np.maximum(pa[:, 0], MOSS.ground_moss(v) * gmoss)
        if floor is not None:
            if pa is None:
                pa = np.zeros((len(v), 4)); ti = np.ones((len(v), 4))
                pa[:, 2] = TER.wet_z(np.asarray(v)[:, 0], np.asarray(v)[:, 1], np.asarray(v)[:, 2])
            pa[:, 0] = np.maximum(pa[:, 0], floor)
        # overhaul 7 round 2: topmoss (.y). Valve's topmoss blends grow moss on up-facing stone times .y; .y 0 = the plain -b blend
        ty = None
        if paint_y is not None:
            ty = np.array([float(paint_y(p)) for p in v]) if callable(paint_y) else np.full(len(v), float(paint_y))
        elif not visexclude:
            ty = MOSS.topmoss_y(v, f, m, self.sites.get('surfaces', ()) if isinstance(getattr(self, 'sites', None), dict) else ())
        if ty is not None:
            if pa is None:
                pa = np.zeros((len(v), 4)); ti = np.ones((len(v), 4))
                pa[:, 2] = TER.wet_z(np.asarray(v)[:, 0], np.asarray(v)[:, 1], np.asarray(v)[:, 2])
            pa[:, 1] = np.clip(ty, 0.0, 1.0)
        # round 5 R1: macro tint + painted occlusion on the stone (mv_moss.stone_tint; MV_STONE_TINT=0: tint 1 as before)
        if not visexclude:
            ti_ = MOSS.stone_tint(v, f, m, ti, self.sites.get('surfaces', ()) if isinstance(getattr(self, 'sites', None), dict) else ())
            if ti_ is not None and pa is None: pa = np.zeros((len(v), 4))      # paint stream alongside the tint stream (all 0 = as before)
            ti = ti_
        sm = smoothing if os.environ.get('MV_MESH_SMOOTH', '1') != '0' else None
        if callable(uvmap): uvs = uvmap(v, f); uvmap = None        # (round 7 C) the caller's own per-corner uvs (mv_vignette.pit_berm)
        else: uvs = rock_uvs(v, f, *uvmap[1:]) if uvmap and uvmap[0] == 'rock' and os.environ.get('MV_ROCK_UV', '1') != '0' else None
        if uvmap and uvmap[0] == 'arc' and os.environ.get('MV_ARC_UV', '1') != '0': uvs = arc_uvs(v, f, *uvmap[1:])
        return vmesh.mesh_node(vmesh.polymesh_open(v, f, m, paint=pa, tint=ti, smooth=sm, uvs=uvs), self.group, bake=bake, shadows=shadows,
                               visexclude=visexclude, smoothing=40.0 if smoothing is None else smoothing)

    def clip(self, shape):
        return self.shape(shape, bake=False, shadows=False, visexclude=True)

    def inner_clip(self, shape):
        """(playtest 10) a clip INSIDE the play area: none is written any more. Its volume still counts for what is placed after it (hull_hits), so taking the clips
        out moves nothing else on the map: every screen, wall and spawn stands where it was tested. MV_INNER_CLIPS=1 writes them again"""
        if INNER_CLIPS: return self.clip(shape)
        self.solid_tris(shape[0], shape[1]); return None

    def surface(self, x0, y0, x1, y1, z):
        """a walkable top that is not terrain (terrace, deck): spawns and props stand on it"""
        self.sites['surfaces'].append([min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1), z])

    def particle(self, x, y, z, effect, name=None, active=True):
        kw = dict(targetname=name) if name else {}
        return ent('info_particle_system', (x, y, z), group=self.group, effect_name=effect, start_active='1' if active else '0', **kw)

    def lamp(self, x, y, z, lumens, color='255 184 110', rng_=150.0):
        """unshadowed baked lamp (CS2 has 4 shadow slots per overlap)"""
        return ent('light_omni2', (x, y, z), (90, 0, 0), group=self.group, brightness_units='1', brightness_lumens=str(int(lumens)), brightness='1',
                   color=color, range='%.0f' % rng_, directlight='3', castshadows='0', colormode='0', enabled='1', bouncescale='1.0', shape='0')

    def fill_light(self, x, y, z, lumens, color='255 208 152', rng_=400.0):
        """(playtest 10) light that stands in for a bounce the bake cannot find: Static (directlight 1), baked shadows only. It ends up in the
        lightmap and the light probes; there is no light at run time and no frame cost"""
        self.fills = getattr(self, 'fills', 0) + 1
        return ent('light_omni2', (float(x), float(y), float(z)), (90, 0, 0), group=self.group, brightness_units='1', brightness_lumens=str(int(lumens)), brightness='1',
                   color=color, range='%.0f' % rng_, directlight='1', castshadows='2', colormode='0', enabled='1', bouncescale='1.0', shape='0')

    # ---------------------------------------------------------------- sandbags
    # playtest 1 (p3): walls were 2-4 stacked 19-u props of loose pillows, each standing on the ground at its own centre (floating on
    # slopes, gaps between pieces). A wall is now a row of full-height segments (p_sandbag_mv: 80 u long, interlocking end to end,
    # battered, footing courses under z 0), each pitched along the ground and set on the lowest ground it covers.
    SB_HEIGHT = {'sandbag_low': 14.0, 'sandbag_low_128': 14.0}            # old per-layer heights: layers x this = the wall height asked for

    def sb_model(self, model, layers, radius=None):
        """the wall class for an old (model, layers) request: h1 27, h2 38, h3 57, h4 76 u; arcs r 118 / 232 (straight past r 500)"""
        ht = self.SB_HEIGHT.get(model, 19.0) * layers
        h = min(((27.0, 'h1'), (38.0, 'h2'), (57.0, 'h3'), (76.0, 'h4')), key=lambda q: abs(q[0] - ht))[1]
        if radius is None or radius >= 500.0: return 'sandbag_w_' + h
        rc = min((118.0, 232.0), key=lambda r_: abs(r_ - radius))
        if h in ('h3', 'h4'): h = 'h2'
        return 'sandbag_a%d_%s' % (int(rc), h)

    def sb_seg(self, name, x, y, yaw, z=None, sx=1.0, tag=None, length=80.0):
        """one segment centred at (x, y): on the ground (z None) pitched to the ground along it (up to 8 deg; the footing takes the
        rest) and set so its base is 1 u under the lowest ground of its footprint; or at z (a deck, a crown)"""
        c, s_ = rot(yaw); L2 = length * sx / 2.0
        pitch = 0.0
        if z is None:
            ss = np.linspace(-L2, L2, 7)
            pts = [(x + c * t_ - s_ * w_, y + s_ * t_ + c * w_, t_) for t_ in ss for w_ in (-15.0, 0.0, 15.0)]
            g = L.height(np.array([q[0] for q in pts]), np.array([q[1] for q in pts])); tt = np.array([q[2] for q in pts])
            k_ = float(np.clip(np.polyfit(tt, g, 1)[0], -0.14, 0.14))         # rise per unit along the wall
            z = float((g - tt * k_).min()) - 1.0
            pitch = -math.degrees(math.atan(k_))
            if tag is None and abs(z - gz(x, y)) > 6.0: tag = 'slope'
        return self.prop(name, x, y, z, yaw, pitch=pitch, scale=(sx, 1.0, 1.0), tag=tag)

    def bag_arc(self, cx, cy, r, a0, a1, layers=2, model='sandbag_wall', z=None, seed_rng=None, cap=True):
        """sandbag wall along a circle arc (degrees, a0 < a1), its inner face toward the centre. cap False (overhaul 4: one-course gun
        pits): no player clip over it, so a wall under the jump height can be jumped (a single course has no stair to walk up)"""
        name = self.sb_model(model, layers, r)
        rc = None if name.startswith('sandbag_w_') else float(name.split('_a')[1].split('_')[0])
        span = math.radians(a1 - a0) * r; n = max(1, int(round(span / 80.0)))
        done = 0
        for i in range(n):
            th = a0 + (i + 0.5) * (a1 - a0) / n
            c, s_ = rot(th)
            sx = math.radians((a1 - a0) / n) * r / 80.0
            # a straight piece stands on the chord's middle; an arc piece's origin is on its own centre line (the arc at radius r)
            rr = r * math.cos(math.radians((a1 - a0) / n / 2.0)) if rc is None else r
            if self.sb_seg(name, cx + rr * c, cy + rr * s_, th + 90.0, z, sx=sx, tag=None if z is None else 'platform') is not None: done += 1
        if done and cap:
            n_ = max(2, int(math.ceil((a1 - a0) / 4.0)))
            self.cap([(cx + r * math.cos(math.radians(a0 + (a1 - a0) * j / n_)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * j / n_))) for j in range(n_ + 1)],
                     name, layers, z)

    def bag_line(self, p, q, layers=2, model='sandbag_wall', z=None, cap=True, tag='platform'):
        """cap False (overhaul 4 fix pass): no player clip over a wall under the jump height (1-2 courses), as the gun pits"""
        name = self.sb_model(model, layers)
        d = math.hypot(q[0] - p[0], q[1] - p[1]); n = max(1, int(round(d / 80.0)))
        yaw = math.degrees(math.atan2(q[1] - p[1], q[0] - p[0]))
        done = 0
        for i in range(n):
            t = (i + 0.5) / n
            if self.sb_seg(name, p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t, yaw, z, sx=d / (n * 80.0), tag=None if z is None else tag) is not None: done += 1
        if done and cap: self.cap([p, q], name, layers, z)

    def berm_arc(self, cx, cy, r, a0, a1, base=56.0, top=20.0, h=34.0, mat=DIRT, seg=14.0, clip=True):
        """earth bank swept along an arc (world geometry): a trapezoid section, ends capped. clip False (overhaul 4: rocket pits): no
        player clip over the crest (it was 14 u to h + 70: an invisible wall twice the jump height over a 34-u bank)"""
        import mv_vignette as VIG
        if VIG.ON and mat is DIRT and not clip: return VIG.pit_berm(self, cx, cy, r, a0, a1, base, top, h, seg)      # (round 7 C) the T pits: valley blend, painted foot and crest; MV_VIGNETTE=0 off
        n = max(3, int((a1 - a0) / seg))
        path = []
        for i in range(n + 1):
            c, s = rot(a0 + (a1 - a0) * i / n)
            path.append((cx + r * c, cy + r * s, gz(cx + r * c, cy + r * s)))
        sec = [(-base / 2, -10.0), (base / 2, -10.0), (top / 2, h), (-top / 2, h)]
        # round 2: the dirt runs along the bank and over its crest (arc_uvs) instead of the planar default, which seamed every ~45 deg
        # round the arc where a slope's dominant axis flips (MV_ARC_UV=0: planar)
        self.shape(P.sweep(path, sec, mat=mat), smoothing=60.0, uvmap=('arc', cx, cy, r, sec, 256.0))
        self.berms.append((cx, cy, r, base / 2, a0, a1))
        if clip:
            try: self.clip(P.sweep(path, [(-base / 2, 14.0), (base / 2, 14.0), (base / 2, h + 70.0), (-base / 2, h + 70.0)], mat=TER.CLIP))   # pass 2 review: nobody walks the crest (cap())
            except ValueError: pass

    def in_berm(self, x, y, pad=8.0):
        """(x, y) on the foot of a berm arc (world geometry the placer footprints do not see)"""
        for (cx, cy, r, hb, a0, a1) in self.berms:
            d = math.hypot(x - cx, y - cy)
            if abs(d - r) > hb + pad: continue
            a = (math.degrees(math.atan2(y - cy, x - cx)) - a0) % 360.0
            if a <= (a1 - a0) + math.degrees((hb + pad) / max(r, 1.0)): return True
        return False

    def stack(self, name, x, y, yaw, n, z=None, check=True, jitter=None):
        """n of a prop on top of each other; returns how many were placed"""
        lo, hi = self.B(S.mv(name)); z0 = gz(x, y) if z is None else z; done = 0
        dh = STACK_H.get(name, hi[2] - lo[2] if lo[2] >= 0 else hi[2])
        for k in range(n):
            e = self.prop(name, x, y, z0 + k * dh, yaw + (jitter.uniform(-6, 6) if jitter is not None else 0.0),
                          check=check and k == 0, pad=1.0 if k == 0 else 0.0, tag='stack' if k else None)
            if e is None: break
            done += 1
        return done


CLUTTER_RELIEF = 10.0     # overhaul 5 Q1: u of ground relief under a clutter prop's footprint (centre + corners) at most


INNER_CLIPS = os.environ.get('MV_INNER_CLIPS', '0') == '1'          # playtest 10 (skink52: "the blocking clips ruin immersion"): no player clip inside the play area
CLUTTER_POS = os.environ.get('MV_CLUTTER_POS_SEED', '1') != '0'     # round 6 F1: clutter / debris / pots draw from a stream seeded by their spot
CLUTTER_STORY = os.environ.get('MV_CLUTTER_STORY', '1') != '0'      # round 6 J8 V13: small clutter only within STORY_R of an anchor
CLUTTER_GAP = os.environ.get('MV_CLUTTER_GAP', '0') == '1'          # round 6 F1: opt-in (MV_CLUTTER_GAP=1): with W.gap_guard, no clutter that narrows a gap
# between two solids. Measured not needed (the seat keeps alone reopen mv_mountseat_1) and it costs firebase() 26 kit props, so it is off
STORY_H, STORY_R = 30.0, 60.0       # V13 (A-V8): an item under 30 u tall stands within 60 u of an anchor (a recorded prop 30 u tall or more)
GAP_W = 34.0                        # F1: a clutter prop keeps this clear of all but one other solid (a 32-u player passes beside it)


def spot_rng(salt, cx, cy, *extra):
    """round 6 F1 (gen 8 review X1): a RandomState seeded by a call site's spot, not by how much of a shared stream ran before it: a
    keep-out or a placement upstream no longer reshuffles every clutter ring after it"""
    import zlib
    return np.random.RandomState(zlib.crc32(('%s|%d|%d|%s' % (salt, int(round(cx)), int(round(cy)), extra)).encode()) & 0x7FFFFFFF)


def _anchor_near(x, y, r, min_h, skip=()):
    """V13: a recorded footprint at least min_h tall (not a keep-out or probe) within r of (x, y)"""
    f = dict(c=(x, y), h=(r, r), a=0.0, z=(-1e6, 1e6)); PL = W.PL; seen = set()
    for k in PL._keys(f):
        for idx in PL.grid.get(k, ()):
            if idx in seen or idx in skip: continue
            seen.add(idx); g = PL.items[idx]; m_ = g.get('model', '')
            if m_.startswith('keepout/') or m_ == 'probe' or g['z'][1] - g['z'][0] < min_h: continue
            if PL.overlap(f, g, False): return True
    return False


def _gap_closer(f, pad):
    """F1: does footprint f, grown by pad, touch two or more recorded solids (not keep-outs) that do not touch each other: a prop there
    narrows the walk between them below a player's width (gen 8: a jerry can closed the gap between the TOC tent and bunker 0, and with
    it the only way to mv_mountseat_1)"""
    g_ = dict(f, h=(f['h'][0] + pad, f['h'][1] + pad)); PL = W.PL; seen = set(); hit = []
    for k in PL._keys(g_):
        for idx in PL.grid.get(k, ()):
            if idx in seen: continue
            seen.add(idx); g = PL.items[idx]; m_ = g.get('model', '')
            if m_.startswith('keepout/') or m_ == 'probe' or g['z'][1] - g['z'][0] < 8.0: continue
            if PL.overlap(g_, g, False): hit.append(g)
    for a in range(len(hit)):
        for b in range(a + 1, len(hit)):
            if not PL.overlap(dict(hit[a], h=(hit[a]['h'][0] + 16.0, hit[a]['h'][1] + 16.0)), hit[b], False): return True
    return False


def _kit(e):
    """(round 7 C) remembers a piece of loose kit: mv_vignette.build moves it into a scene later"""
    if e is not None: W.__dict__.setdefault('story_kit', []).append(e)
    return e


def clutter(rng, items, cx, cy, r0, r1, tries=8, z=None, face=None, avoid=()):
    """optional small props in a ring around a point: items = [(name, count)]; each tries a few spots and is skipped when blocked;
    avoid = [(x, y, r)] discs no prop lands in (a walking gap: small props ignore W.keep's walk reservations).
    round 6: rng is replaced by spot_rng (CLUTTER_POS); an item under STORY_H stands within STORY_R of an anchor or of an item this call
    placed (CLUTTER_STORY, V13 story clusters); with W.gap_guard a spot that narrows a gap between two solids is refused (CLUTTER_GAP)"""
    if CLUTTER_POS: rng = spot_rng('clutter', cx, cy, r0, r1, tuple(items))
    n = 0; mine = []
    for name, cnt in items:
        lo_, hi_ = W.B(S.mv(name)); small = CLUTTER_STORY and (hi_[2] - lo_[2]) < STORY_H
        for _ in range(cnt):
            for _t in range(tries):
                a = rng.uniform(0, 2 * math.pi); r = rng.uniform(r0, r1)
                x, y = cx + r * math.cos(a), cy + r * math.sin(a)
                if z is None and float(L.slope(x, y)) > 16.0: continue
                if any(math.hypot(x - ax_, y - ay_) < ar_ for (ax_, ay_, ar_) in avoid): continue
                if W.berm_avoid and W.in_berm(x, y): continue       # overhaul 3: an ammo can landed inside rocket pit 3's berm (check_play 6)
                yaw_ = rng.uniform(0, 360) if face is None else face + rng.uniform(-25, 25)
                # overhaul 5 Q1: not across a step (a basket half off the flag A island over the paddy water: check_play 6 corners)
                if z is None and relief(S.mv(name), x, y, yaw_) > CLUTTER_RELIEF: continue
                if small and not (any(math.hypot(x - mx_, y - my_) < STORY_R for (mx_, my_) in mine) or _anchor_near(x, y, STORY_R, STORY_H)):
                    STORY_LOG['drop'] += 1; continue
                if CLUTTER_GAP and W.gap_guard and _gap_closer(W.PL.footprint(S.mv(name), x, y, gz(x, y), yaw_), GAP_W):
                    STORY_LOG['gap'] += 1; continue
                e = _kit(W.prop(name, x, y, z, yaw_, check=True, pad=3.0, fit='o'))
                if e is not None: n += 1; mine.append((x, y)); break
    return n


STORY_LOG = Counter()


def rock_z(m, x, y, yaw, sc, k):
    """overhaul 5 Q1: the origin z for a stone (S.ROCKS / S.RUBBLE, origin near its centre) set k of its under-origin depth into the
    ground, measured from the LOWEST ground under its footprint (centre and four corners: the smooth field and the terrain mesh's low
    side, TER.mesh_low) instead of the ground under its origin, which left the downhill corner of a stone on a slope hanging up to 31 u
    (check_play 6 at the corners)"""
    lo, hi = W.B(m)
    f = W.PL.footprint(m, x, y, 0.0, yaw, (sc,) * 3)
    c, s = math.cos(f['a']), math.sin(f['a']); hx, hy = f['h']
    xs = np.array([f['c'][0]] + [f['c'][0] + c * a * hx - s * b * hy for a in (-1, 1) for b in (-1, 1)])
    ys = np.array([f['c'][1]] + [f['c'][1] + s * a * hx + c * b * hy for a in (-1, 1) for b in (-1, 1)])
    g = min(float(np.min(L.height(xs, ys))), float(np.min(TER.mesh_low(xs, ys))), gz(x, y))
    return g - lo[2] * sc * k


DEBRIS_RUBBLE = os.environ.get('MV_DEBRIS_RUBBLE', '1') != '0'      # round 6 J8 V13: Valve rubble (moss skin) round the wrecks, not cut blocks
RUBBLE_BITS = None


def debris(rng, x, y, r0, r1, n=8, kit=(('ammo_can', 2), ('jerry_can', 1), ('drum_rust', 1), ('ammo_crate', 1))):
    """thrown-about small stuff and stones round a wreck. round 6 V13 (DEBRIS_RUBBLE): the stones are Valve's rubble edge / corner
    pieces (moss skin via MOSS.ground_skin), small, 40 % sunk and non-solid (under 30 u: no cover), not the cut wall blocks that read as
    cubes dropped on the grass; the same draws per stone"""
    global RUBBLE_BITS
    if CLUTTER_POS: rng = spot_rng('debris', x, y, r0, r1, n)
    k = clutter(rng, list(kit), x, y, r0, r1)
    if RUBBLE_BITS is None: RUBBLE_BITS = S.RUBBLE_EDGE_128 + S.RUBBLE_CORNER
    for _ in range(n):
        a = rng.uniform(0, 2 * math.pi); r = rng.uniform(r0, r1); px, py = x + r * math.cos(a), y + r * math.sin(a)
        if float(L.slope(px, py)) > 20.0 or gz(px, py) < L.WATER_Z + 6.0: continue
        if DEBRIS_RUBBLE:
            m = RUBBLE_BITS[rng.randint(len(RUBBLE_BITS))]; sc = rng.uniform(0.45, 0.75); lo, hi = W.B(m)
            yaw_ = rng.uniform(0, 360)
            zr = rock_z(m, px, py, yaw_, sc, 1.0) - 0.4 * (hi[2] - lo[2]) * sc
            if W.prop(None, px, py, zr, yaw_, stock=m, scale=sc, check=True, pad=2.0, tag='rock', solid='0') is not None: k += 1
            continue
        m = S.ROCKS[rng.randint(len(S.ROCKS))]; sc = rng.uniform(0.5, 1.0); lo, hi = W.B(m)
        yaw_ = rng.uniform(0, 360)
        if W.prop(None, px, py, rock_z(m, px, py, yaw_, sc, 0.5) - 2.0, yaw_, stock=m, scale=sc, check=True, pad=2.0, tag='rock') is not None: k += 1
    return k


def rotor_plan():
    """every pad's rotor cylinder and its three approach lanes (compass directions nearest the way into the base), before anything is placed"""
    out = []
    for plan, kinds, base in ((L.firebase(), M.HELI_ON_PAD['ct'], L.CT_BASE), (L.camp(), M.HELI_ON_PAD['t'], L.T_BASE)):
        for p, kind in zip(plan['pads'], kinds):
            h = M.apache() if kind == 'apache' else M.pick(kind, place=True)
            if h is None: h = dict(rotor_r=303.0, hub=(0.0, 0.0, 156.0))
            hx, hy = local(p[0], p[1], plan['pad_yaw'], h['hub'][0], h['hub'][1])
            inward = math.degrees(math.atan2(base[1] - hy, base[0] - hx)) + (180.0 if plan is not None and base == L.CT_BASE else 0.0)   # the firebase is approached from outside, the camp across its clearing
            pz = gz(hx, hy); rr = float(h['rotor_r']) + 60.0
            # 12 Nov review: the three lanes are the compass directions nearest the way in whose ground stays under the glide
            # (30 degrees from 60 u over the pad, as check_play check 4 measures); trees are then kept off them (rotor_ok)
            d_ = np.arange(rr, 1800.0, 32.0); clear = []
            for k in range(8):
                a = k * 45.0; c_, s_ = rot(a)
                g = L.height(hx + c_ * d_, hy + s_ * d_)
                for (kx, ky, kr, kh, ks) in L.KARST:          # the towers are meshes, not in layout.height
                    g = np.where(np.hypot(hx + c_ * d_ - kx, hy + s_ * d_ - ky) < kr * 1.15, pz + 5000.0, g)
                if (g + 40.0 <= pz + 60.0 + 0.577 * d_).all(): clear.append(a)
            key = lambda a: abs((a - inward + 180.0) % 360.0 - 180.0)
            dirs = sorted(clear, key=key)[:3] or [round(inward / 45.0) * 45.0]
            out.append((hx, hy, rr, dirs, pz))
    return out


# ================================================================ tunnels: the plan (also used for the terrain holes)
_TUN = None
TUN_H, TUN_CH_H, TUN_K = 104.0, 140.0, 0.47
TUN_K_ENTRY, TUN_ENTRY = 0.7, 90.0           # the entrance shaft: 35 degrees for its first 90 u (overhaul 1: was 0.8 over 130 u, 39 degrees:
                                             # the roof began while the floor was still on it and a standing player hit the lip)
TUN_K_JUNC, TUN_JUNC_R = 0.36, 130.0         # overhaul 1: within this of a junction the floor grades at most 20 degrees (J1 had 43-69-degree faces)
TUN_NEAR = 96.0                              # overhaul 1: samples of different galleries closer than this grade against each other too


def _dijkstra(n, adj, init, k=1.0):
    """lowest value reachable: val[j] = min(init[i] + k * path length i..j)"""
    val = list(init); heap = [(v, i) for i, v in enumerate(val) if v < 1e17]; heapq.heapify(heap)
    while heap:
        v, i = heapq.heappop(heap)
        if v > val[i] + 1e-9: continue
        for j, d in adj[i]:
            nv = v + k * d
            if nv < val[j] - 1e-9: val[j] = nv; heapq.heappush(heap, (nv, j))
    return np.array(val)


def tunnel_plans():
    """overhaul 2: one plan per connected tunnel system (layout.TUNNEL_SYSTEMS: the T network, the CT sap)"""
    return [tunnel_plan(i) for i in range(len(L.TUNNEL_SYSTEMS))]


def tunnel_plan(si=0):
    """the gallery plan of tunnel system si: samples every 16 u with their floors (graded from the portals), a 16-u grid of occupied
    cells with floor / roof heights (nav markup, checks); then tunnel_field() makes the mesh, the terrain cells it replaces, frames and
    lamps. Depends on layout only. (Overhaul 2: one field per system, so the CT sap 6,000 u away does not grow the T field's box.)"""
    global _TUN
    if _TUN is None: _TUN = {}
    if si in _TUN: return _TUN[si]
    SYS = L.TUNNEL_SYSTEMS[si]; GALS = SYS['galleries']; PORTS = SYS['portals']; CHB = SYS['chamber']
    stub_gi = len(GALS) - 1 if CHB is not None else -1
    galleries_ext = []
    pts = []; adj = []; gal = []; ext = []
    def node(p, g):
        pts.append(p); adj.append([]); gal.append(g); ext.append(False); return len(pts) - 1
    for gi, g in enumerate(GALS):
        g = list(g)
        # a shallow lead-in trench 56 u beyond each portal, so the cut always ends in a step a player walks over
        if g[0] in PORTS:
            d = math.hypot(g[1][0] - g[0][0], g[1][1] - g[0][1]); g.insert(0, (g[0][0] - (g[1][0] - g[0][0]) / d * 56.0, g[0][1] - (g[1][1] - g[0][1]) / d * 56.0))
        if g[-1] in PORTS:
            d = math.hypot(g[-2][0] - g[-1][0], g[-2][1] - g[-1][1]); g.append((g[-1][0] - (g[-2][0] - g[-1][0]) / d * 56.0, g[-1][1] - (g[-2][1] - g[-1][1]) / d * 56.0))
        galleries_ext.append(g)
        prev = None; seg_i = -1
        for a, b in zip(g[:-1], g[1:]):
            seg_i += 1
            d = math.hypot(b[0] - a[0], b[1] - a[1]); n = max(1, int(round(d / 16.0)))
            for t in range(n + 1):
                if t == 0 and prev is not None: continue
                i = node((a[0] + (b[0] - a[0]) * t / n, a[1] + (b[1] - a[1]) * t / n), gi)
                if (seg_i == 0 and a not in GALS[gi] and t < n) or (b not in GALS[gi] and t > 0): ext[i] = True
                if prev is not None:
                    dd = math.hypot(pts[i][0] - pts[prev][0], pts[i][1] - pts[prev][1])
                    adj[i].append((prev, dd)); adj[prev].append((i, dd))
                prev = i
    Pn = np.array(pts); n = len(pts)
    for i in range(n):
        for j in range(i + 1, n):
            if gal[i] != gal[j] and abs(Pn[i, 0] - Pn[j, 0]) < 1.0 and abs(Pn[i, 1] - Pn[j, 1]) < 1.0:
                adj[i].append((j, 0.0)); adj[j].append((i, 0.0))
            elif gal[i] != gal[j] and abs(Pn[i, 0] - Pn[j, 0]) < TUN_NEAR and abs(Pn[i, 1] - Pn[j, 1]) < TUN_NEAR:
                # overhaul 1: galleries that pass close in plan (the cross cut runs 85 u from J1, over the stub) share one floor surface in the
                # field (the blended floor in tunnel_field), so their floors are graded against each other as well as along the graph
                dd_ = math.hypot(Pn[i, 0] - Pn[j, 0], Pn[i, 1] - Pn[j, 1])
                if dd_ < TUN_NEAR: adj[i].append((j, dd_)); adj[j].append((i, dd_))
    juncs_ = [q for q in {tuple(map(float, q)) for g_ in GALS for q in g_} if sum(1 for g_ in GALS if tuple(map(float, q)) in [tuple(map(float, r)) for r in g_]) > 1]
    dj = np.min([np.hypot(Pn[:, 0] - q[0], Pn[:, 1] - q[1]) for q in juncs_], axis=0) if juncs_ else np.full(n, 1e9)
    portal_idx = [int(np.argmin(np.hypot(Pn[:, 0] - p[0], Pn[:, 1] - p[1]))) for p in PORTS]
    dp = _dijkstra(n, adj, [0.0 if i in portal_idx else 1e18 for i in range(n)])
    g = np.min([L.height(Pn[:, 0] + ox, Pn[:, 1] + oy) for ox, oy in ((0, 0), (40, 0), (-40, 0), (0, 40), (0, -40))], axis=0)
    cap = np.where(np.array(gal) == stub_gi, 240.0, 150.0)      # the stub runs on down so the chamber keeps its roof
    # overhaul 2: per gallery depth (layout.TUNNEL_SYSTEMS 'depth'): at 150 u the void's top is ~45 u under the ground, where the smooth
    # union with the ground already bends the surface (terrain cells cut all along: a 64-u tile under the CT sap failed the hole assert)
    for gi_, dep_ in (SYS.get('depth') or {}).items(): cap = np.where(np.array(gal) == gi_, float(dep_), cap)
    # playtest 1: the entrance is a steep stepped shaft (TUN_K_ENTRY for the first TUN_ENTRY u from each portal, log treads on it), so
    # the roof starts about 140 u in instead of 250 (the old 25-degree ramp made a 100-u deep open cut most of a gallery long)
    target = g - np.minimum(cap, 8.0 + np.minimum(dp, TUN_ENTRY) * TUN_K_ENTRY + np.maximum(dp - TUN_ENTRY, 0.0) * TUN_K)
    target = np.where(np.array(ext), g - 6.0, target)
    def _k(i, j):
        k_ = TUN_K_ENTRY if max(dp[i], dp[j]) < TUN_ENTRY else TUN_K
        return min(k_, TUN_K_JUNC) if min(dj[i], dj[j]) < TUN_JUNC_R else k_
    adj_k = [[(j, d * _k(i, j)) for j, d in adj[i]] for i in range(n)]
    f = _dijkstra(n, adj_k, list(target), k=1.0)
    if CHB is not None:
        ch = np.array(CHB, float); f_ch = float(f[int(np.argmin(np.hypot(Pn[:, 0] - ch[0], Pn[:, 1] - ch[1])))]); R = float(SYS['chamber_r'])
    else:
        ch = Pn.mean(0); f_ch = None; R = 0.0           # no chamber: the grid box from the galleries alone, nothing 'in the chamber'
    # grid
    x0 = math.floor((min(Pn[:, 0].min(), ch[0] - R) - 96) / 32) * 32; x1 = math.ceil((max(Pn[:, 0].max(), ch[0] + R) + 96) / 32) * 32
    y0 = math.floor((min(Pn[:, 1].min(), ch[1] - R) - 96) / 32) * 32; y1 = math.ceil((max(Pn[:, 1].max(), ch[1] + R) + 96) / 32) * 32
    gx = np.arange(x0, x1 + 1, 16.0); gy = np.arange(y0, y1 + 1, 16.0)
    nx, ny = len(gx) - 1, len(gy) - 1
    CX, CY = np.meshgrid((gx[:-1] + gx[1:]) / 2, (gy[:-1] + gy[1:]) / 2, indexing='ij')
    occ = np.zeros((nx, ny), bool)
    for gl in galleries_ext:
        d, _ = L.seg_dist(CX, CY, gl); occ |= d <= L.TUNNEL_HW
    if CHB is not None: occ |= np.hypot(CX - ch[0], CY - ch[1]) <= R
    VX, VY = np.meshgrid(gx, gy, indexing='ij')
    near = np.zeros(VX.shape, np.int64); best = np.full(VX.shape, 1e18)
    for i in range(n):
        d2 = (VX - Pn[i, 0]) ** 2 + (VY - Pn[i, 1]) ** 2
        m = d2 < best; best[m] = d2[m]; near[m] = i
    FZ = np.round(f[near] * 2) / 2
    in_ch = (np.hypot(VX - ch[0], VY - ch[1]) <= R + 12.0) if CHB is not None else np.zeros(VX.shape, bool)
    if CHB is not None: FZ[in_ch] = round(f_ch * 2) / 2
    # pass 2 review: the floor took each grid vertex from its nearest gallery sample, so where the stub leaves the junction two galleries
    # at different depths met in one cell (a 32-u drop over 16 u: a stuck pocket at (-3176, 2280)). Limit the floor's grade between
    # neighbouring vertices of the passages to 0.75 (lowering the higher side; the chamber stays flat)
    used = np.zeros(VX.shape, bool)
    for di in (0, 1):
        for dj in (0, 1): used[di:nx + di, dj:ny + dj] |= occ
    free_ = used & ~in_ch
    for _ in range(400):
        F0 = FZ.copy(); Fu = np.where(used, FZ, np.inf)
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            sh = np.full(FZ.shape, np.inf)
            sh[max(di, 0):FZ.shape[0] + min(di, 0), max(dj, 0):FZ.shape[1] + min(dj, 0)] = Fu[max(-di, 0):FZ.shape[0] + min(-di, 0), max(-dj, 0):FZ.shape[1] + min(-dj, 0)]
            FZ = np.where(free_, np.minimum(FZ, sh + 0.75 * 16.0 * math.hypot(di, dj)), FZ)
        if np.abs(FZ - F0).max() < 0.01: break
    FZ = np.round(FZ * 2) / 2
    CZ = FZ + np.where(in_ch, TUN_CH_H, TUN_H)
    # playtest 1 (p1, p6): the galleries, the chamber and the three mouths are one smooth field now (tunnel_field), meshed by surface
    # nets; the plan above (samples, floors, the 16-u grid) is kept for the floors, the nav markup and the checks
    CZ = FZ + np.where(in_ch, TUN_CH_H, TUN_TOP)
    t_ = dict(gx=gx, gy=gy, occ=occ, FZ=FZ, CZ=CZ, f_ch=f_ch, samples=Pn, floor=f, gal=np.array(gal), galleries=galleries_ext, portal_idx=portal_idx,
              in_ch=in_ch, si=si, name=SYS['name'], portals=list(PORTS), chamber=CHB, chamber_r=float(SYS['chamber_r']))
    _TUN[si] = t_
    tunnel_field(t_)
    return t_


# ---------------------------------------------------------------- the tunnel field (playtest 1)
# Cu Chi-style hand-dug galleries: an ovoid section (44 u half width at 46 u over the floor, roof at 102 over it, a 50-u flat floor),
# walls displaced by noise, the floor nearly flat; a domed chamber; where the ground comes within ~14 u of the void the two blend
# (smooth union), which opens the mouths as rounded cuts with a lip instead of square holes. Timber frames (posts touching the floor
# and the wall, a cap beam against the roof) stand where the section is cut flat to fit them: three with lagging boards at each mouth,
# single frames along the galleries and at the chamber door. Spoil heaps beside the mouths. One mesh for the earth under the ground
# (dirt walls, mud floor, uvs that follow the gallery), one for the ground around the mouths (the valley blend material, painted).
TUN_A, TUN_B, TUN_VC = 44.0, 56.0, 46.0
TUN_TOP = TUN_VC + TUN_B
CH_R, CH_B, CH_VC = 138.0, 104.0, 40.0
FR_U, FR_TOP = 35.0, 94.0
# overhaul 1 (tunnel mouths walkable standing): a standing player on a grade rests on the uphill edge of his 32 x 32 box (up to 22.6 u
# along the gallery when it runs diagonally), so the roof over a slope needs 72 + 2 * 22.6 * grade over the centre-line floor; under a
# cap beam (4.5 u half width along the gallery) the hull's uphill edge is up to (2 * 22.6 + 4.5) * grade over the beam's own floor, plus
# a 4-u log tread. The ovoid grows by TUN_HEAD * grade; the framed sections' flat top is FR_TOP_K * grade + 72 + FR_MARGIN (tread and
# 4 u to spare, check_play 11 wants 76) + the 8.2 u the cap beam hangs under it.
TUN_HEAD, FR_MARGIN, BEAM_UNDER, FR_TOP_K = 48.0, 8.0, 8.2, 50.0
SN_H, SN_K = 8.0, 14.0
TIMBER = 'materials/de_train/hr_train_s2/wood/hrts2_wood_timber_framing_01_wet.vmat'
vmesh.TEX_SIZE[TIMBER] = (1024, 1024)


def _smax(a, b, k):
    h = np.clip(k - np.abs(a - b), 0.0, None) / k
    return np.maximum(a, b) + h * h * k * 0.25


def _gal_tables(t):
    """per gallery: its polyline, the arc length and floor of its plan samples, where its frames stand"""
    out = []
    for gi, g in enumerate(t['galleries']):
        idx = np.nonzero(t['gal'] == gi)[0]
        P = t['samples'][idx]; seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
        poly = np.asarray(g, float); pl = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(poly, axis=0), axis=1))])
        cum = np.concatenate([[0.0], np.cumsum(seg)]); f = t['floor'][idx]
        gr = np.abs(np.gradient(f, np.maximum.accumulate(cum + np.arange(len(cum)) * 1e-6))) if len(f) > 1 else np.zeros(len(f))
        gr = np.array([gr[np.abs(cum - c) <= 24.0].max() for c in cum])            # the steepest grade within a hull's reach
        frtop = np.maximum(FR_TOP, 72.0 + FR_MARGIN + BEAM_UNDER + FR_TOP_K * gr)
        out.append(dict(gi=gi, idx=idx, P=P, cum=cum, f=f, gr=gr, top=TUN_TOP + TUN_HEAD * gr, frtop=frtop, poly=poly, pl=pl, frames=[], spans=[]))
    return out


TUN_PP_MAXEXP = 2.0     # fix pass: auto exposure may lift a gallery 2.0x (the valley's master volume stops at 1.35)
TUN_PP_STEP = 256.0     # gallery pieces per volume (u along the gallery)
# overhaul 5 Q2 (skink52, mv-1.0.1: "goes black then returns for seemingly no reason"): the master volume was never compiled (make_map),
# and the tunnel volumes left gaps (T gallery 0 had its first 145 u inside the T-spawn portal uncovered, the CT sap 46 % in three
# islands), each gap another 1-s fade. Now: short fades, fast adaptation, exposure held 1.0..2.0 (dark but readable: never darker than
# the valley's 1.0, never more than 2x lifted), every roofed stretch covered from where the roof starts to where it ends.
TUN_PP_MINEXP = 1.0
TUN_PP_FADE = 0.25      # s
TUN_PP_SPEED = 4.0      # exposurespeedup / down
TUN_PP_FINE = 64.0      # a 256-u piece whose box cannot fit under the ground is tried again in 64-u pieces
TUN_PP_MIN_H = 72.0     # a box top clipped under the ground must still stand this far over the piece's highest floor (a standing eye is 64)
TUN_PP_EYE = 64.0


def _pp_box(P_, fz_, tz_, Hm, pad=56.0):
    """the exposure box over gallery samples P_ (floor fz_, roof tz_): footprint +- pad, floor - 16 up to roof + 12, its top clipped to
    8 u under the lowest ground over the footprint (sampled every <= 32 u), so no surface ground stands inside it; None when that leaves
    less than TUN_PP_MIN_H over the highest floor"""
    if not len(P_): return None
    lo_ = np.array([P_[:, 0].min() - pad, P_[:, 1].min() - pad, float(fz_.min()) - 16.0])
    hi_ = np.array([P_[:, 0].max() + pad, P_[:, 1].max() + pad, float(tz_.max()) + 12.0])
    nx_ = max(5, int(math.ceil((hi_[0] - lo_[0]) / 32.0)) + 1); ny_ = max(5, int(math.ceil((hi_[1] - lo_[1]) / 32.0)) + 1)
    gx_, gy_ = np.meshgrid(np.linspace(lo_[0], hi_[0], nx_), np.linspace(lo_[1], hi_[1], ny_))
    hi_[2] = min(hi_[2], float(np.min(Hm(gx_.ravel(), gy_.ravel()))) - 8.0)
    if hi_[2] < float(fz_.max()) + TUN_PP_MIN_H: return None
    return lo_, hi_


# (gen 10, round 6 J2 review finding: F5_env_review item 8) the tunnel light probe was one box over the whole system (t['box']: every
# gallery +- 240 u, from under the floors to the surface): at priority 2 it covered village hooch (-785, 2769) 83 %, hooch (-698, 2046)
# 47 % and the CT bunker (3042, -2321) 28 %, tied with their room volumes (also 2: undefined), and it flood-filled huts from underground.
# Now one volume per gallery piece of TUN_PROBE_STEP u, as the exposure volumes are cut: footprint +- TUN_PROBE_PAD, floor - 16 up to the
# roof + 12, its top clipped 8 u under the lowest ground over it (_pp_box), so no surface (no hut) stands in one; a piece at a mouth,
# where the ground falls away, gets a box only over the walking width (pad 30) up to its roof; the chamber gets its own. Voxel 32 and
# level 2 as before; the first keeps the old targetname. MV_TUN_PROBE_TILES=0: the one box
TUN_PROBE_TILES = os.environ.get('MV_TUN_PROBE_TILES', '1') != '0'
TUN_PROBE_STEP, TUN_PROBE_PAD = 320.0, 56.0


# playtest 14 ("a really dark shadow spot", US base, 2729 -2517): a piece at a mouth that _pp_box could not fit got a box up to its HIGHEST
# roof (tunnel_probe_ct: z 355..701 over ground at 612). It flood-filled from its origin down in the tunnel, so its probes above the
# ground baked black (0.007 against the 0.187 of the volume under it) and lit hands, guns, players and grass there. Now every probe box
# is fitted under the OPEN surface (the terrain with the mouths' cut-outs in it, not the uncut terrain) and there is no way round that:
# a mouth's first box starts where one fits under the roof; the open cut itself is lit by the outdoor volumes. The exposure volumes
# (tunnel_exposure) stay: they were always clipped under the uncut terrain, and reach into the open cut on purpose (overhaul 5 Q2).
# Checked on the map by tools/mv_check_volumes.py. MV_TUN_BOX_FIT=0: the boxes of before
TUN_BOX_FIT = os.environ.get('MV_TUN_BOX_FIT', '1') != '0'
TUN_BOX_GAP, TUN_BOX_GRID = 8.0, 8.0


def tunnel_open(t, Hm):
    """-> f(x, y): the surface open to the sky: the uncut terrain, and inside the replaced terrain cells the top of the cut-out's mesh"""
    import mv_check_volumes as CV
    V, faces = t['mesh']; V = np.asarray(V, float); hb = t['region']; bx0, by0 = t['reg_origin']
    ii, jj = np.nonzero(hb); x0, y0 = (ii.min() + bx0) * 32.0, (jj.min() + by0) * 32.0
    nx, ny = int((ii.max() - ii.min() + 1) * 32 / TUN_BOX_GRID) + 1, int((jj.max() - jj.min() + 1) * 32 / TUN_BOX_GRID) + 1
    T = np.array([V[[lp[0], lp[k], lp[k + 1]]] for lp in faces for k in range(1, len(lp) - 1)])
    Z = CV.top(T, x0, y0, nx, ny, TUN_BOX_GRID)
    def Ho(x, y):
        x, y = np.asarray(x, float), np.asarray(y, float); h = np.asarray(Hm(x, y), float).copy()
        ci, cj = np.floor(x / 32.0).astype(int) - bx0, np.floor(y / 32.0).astype(int) - by0
        cut = (ci >= 0) & (cj >= 0) & (ci < hb.shape[0]) & (cj < hb.shape[1]); cut[cut] = hb[ci[cut], cj[cut]]
        if cut.any():
            i = np.clip(np.round((x[cut] - x0) / TUN_BOX_GRID).astype(int), 0, nx - 1); j = np.clip(np.round((y[cut] - y0) / TUN_BOX_GRID).astype(int), 0, ny - 1); z = Z[j, i]
            h[cut] = np.where(z > -1e8, z, h[cut])
        return h
    return Ho


def tunnel_boxes(t, G_, Ho, step):
    """[(lo, hi)]: boxes along every gallery (and one over the chamber), each from under the floor to over the roof and nowhere within
    TUN_BOX_GAP of the open surface Ho (tunnel_probes). Greedy: the longest piece (step, down to 16 u) and the widest pad that fit; where none does (an
    open cut, a lip) it moves on 8 u"""
    def fit(P_, fz_, tz_, pad):
        lo_ = np.array([P_[:, 0].min() - pad, P_[:, 1].min() - pad, float(fz_.min()) - 16.0]); hi_ = np.array([P_[:, 0].max() + pad, P_[:, 1].max() + pad, float(tz_.max()) + 12.0])
        gx_, gy_ = np.meshgrid(*(np.arange(lo_[k] - TUN_BOX_GRID, hi_[k] + 2 * TUN_BOX_GRID, TUN_BOX_GRID) for k in (0, 1)))      # and a step round it: the lips are steep
        hi_[2] = min(hi_[2], float(Ho(gx_.ravel(), gy_.ravel()).min()) - TUN_BOX_GAP)
        return (lo_, hi_) if hi_[2] >= float(fz_.max()) + TUN_PP_MIN_H else None
    boxes = []
    for G in G_:
        if len(G['cum']) < 2: continue
        tz = G['f'] + np.maximum(G['top'], G['frtop']); at = lambda s, v: np.interp(s, G['cum'], v); s_end = float(G['cum'][-1]); s0 = 0.0
        while s0 < s_end - 8.0:
            got = None; L_ = min(step, s_end - s0)
            if 0.0 < s_end - s0 - L_ < 0.35 * step: L_ = s_end - s0                # no sliver at the end
            while got is None and L_ >= 16.0:
                s = np.append(np.arange(s0, s0 + L_, 8.0), s0 + L_); P_ = np.c_[at(s, G['P'][:, 0]), at(s, G['P'][:, 1])]
                for pad in (56.0, 40.0, 30.0):
                    got = fit(P_, at(s, G['f']), at(s, tz), pad)
                    if got is not None: break
                if got is None: L_ = L_ / 2 if L_ > 64.0 else L_ - 16.0
            if got is None: s0 += 8.0; continue
            boxes.append(got); s0 += L_
    if t.get('chamber') is not None and t.get('f_ch') is not None:
        cx_, cy_ = t['chamber']; R_ = CH_R + 8.0; f_ = np.array([float(t['f_ch'])]); b_ = fit(np.array([[cx_, cy_]], float), f_, f_ + TUN_CH_H, R_)
        if b_ is not None: boxes.append(b_)
    # a box wholly inside another (the galleries meet at the junctions) lights nothing of its own
    return [b for k, b in enumerate(boxes) if not any(k != q and (c[0] <= b[0] + 0.1).all() and (c[1] >= b[1] - 0.1).all() and (q < k or not (np.allclose(b[0], c[0]) and np.allclose(b[1], c[1]))) for q, c in enumerate(boxes))]


def tunnel_cover(G_, Ho, boxes):
    """per gallery (index, u of centre line under a real roof, u of it with an eye TUN_PP_EYE over the floor in a box)"""
    out = []
    for G in G_:
        s = np.arange(0.0, float(G['cum'][-1]) + 0.1, 8.0); x, y, f = (np.interp(s, G['cum'], v) for v in (G['P'][:, 0], G['P'][:, 1], G['f'])); z = f + TUN_PP_EYE; r = Ho(x, y) > f + 80.0
        i = np.zeros(len(s), bool)
        for lo_, hi_ in boxes: i |= (x >= lo_[0]) & (x <= hi_[0]) & (y >= lo_[1]) & (y <= hi_[1]) & (z >= lo_[2]) & (z <= hi_[2])
        out.append((int(G['gi']), 8.0 * int(r.sum()), 8.0 * int((r & i).sum())))
    return out


def tunnel_probes(t, G_, Hm):
    boxes = []; nmouth = 0; Ho = tunnel_open(t, Hm) if TUN_BOX_FIT else None
    if TUN_BOX_FIT: boxes = tunnel_boxes(t, G_, Ho, TUN_PROBE_STEP)
    for G in (() if TUN_BOX_FIT else G_):
        n_ = len(G['cum'])
        if n_ < 2: continue
        s_end = float(G['cum'][-1]); s0 = 0.0
        while s0 < s_end - 0.5:
            s1 = min(s_end, s0 + TUN_PROBE_STEP)
            if s_end - s1 < 0.35 * TUN_PROBE_STEP: s1 = s_end           # no sliver at the end
            sel = (G['cum'] >= s0 - 4.0) & (G['cum'] <= s1 + 4.0)
            P_, fz_, tz_ = G['P'][sel], G['f'][sel], (G['f'] + np.maximum(G['top'], G['frtop']))[sel]
            b_ = _pp_box(P_, fz_, tz_, Hm, pad=TUN_PROBE_PAD)
            if b_ is None and len(P_):                                  # a mouth piece: the walking width only, up to its roof
                b_ = (np.array([P_[:, 0].min() - 30.0, P_[:, 1].min() - 30.0, float(fz_.min()) - 16.0]),
                      np.array([P_[:, 0].max() + 30.0, P_[:, 1].max() + 30.0, float(tz_.max()) + 12.0])); nmouth += 1
            if b_ is not None: boxes.append(b_)
            s0 = s1
    if not TUN_BOX_FIT and t.get('chamber') is not None and t.get('f_ch') is not None:
        cx_, cy_ = t['chamber']; fch_ = float(t['f_ch']); R_ = CH_R + 8.0
        boxes.append((np.array([cx_ - R_, cy_ - R_, fch_ - 16.0]), np.array([cx_ + R_, cy_ + R_, fch_ + TUN_CH_H + 12.0])))
    base = 'tunnel_probe' if t['si'] == 0 else 'tunnel_probe_' + t['name']
    for k, (lo_, hi_) in enumerate(boxes):
        c_ = (lo_ + hi_) / 2; h_ = (hi_ - lo_) / 2
        W.clone('env_combined_light_probe_volume', tuple(float(v) for v in c_), box_mins='%g %g %g' % tuple(-h_), box_maxs='%g %g %g' % tuple(h_),
                voxel_size='32.0', targetname=base if k == 0 else '%s_%d' % (base, k), indoor_outdoor_level='2')
    t['probe_boxes'] = [(tuple(float(v) for v in lo_), tuple(float(v) for v in hi_)) for lo_, hi_ in boxes]
    print('tunnels %s: %d light probe volumes (%d mouth pieces), %.0f k u3 (the one box: %.0f k u3)' % (
        t['name'], len(boxes), nmouth, sum(float(np.prod(hi_ - lo_)) for lo_, hi_ in boxes) / 1e3,
        (t['box'][3] - t['box'][0]) * (t['box'][4] - t['box'][1]) * (t['box'][5] - t['box'][2] + 16) / 1e3))
    if TUN_BOX_FIT: print('  under the open surface; roofed centre line in a probe volume at eye height: ' + ', '.join('g%d %.0f of %.0f u' % (g, c, r) for g, r, c in tunnel_cover(G_, Ho, boxes)))


def tunnel_exposure(t, G_, Hm):
    """fix pass (review of overhaul 2): the master post_processing_volume caps auto exposure at 1.35 (the canopy shade reads as shade), which
    leaves the galleries (200 u down, a lamp every ~210 u) too dark between lamps. Non-master volumes with the same film grade, exposure
    TUN_PP_MINEXP..TUN_PP_MAXEXP. Overhaul 5 Q2: each roofed run of a gallery (from where the roof starts to form, the ground within SN_K
    of the void's top, as the mouth frames use, to where it ends) is covered in TUN_PP_STEP pieces; a piece whose box would reach the
    ground is clipped under it (_pp_box) or retried in TUN_PP_FINE pieces, instead of being skipped. Prints the eye-height coverage of the
    roofed centre line per gallery (the target is 100 %)."""
    boxes = []; nfine = nmiss = 0
    for G in G_:
        cover = np.asarray(Hm(G['P'][:, 0], G['P'][:, 1]), float) - (G['f'] + np.maximum(G['top'], G['frtop']))
        roofed = cover >= -SN_K
        k = 0; n_ = len(roofed)
        while k < n_:
            if not roofed[k]: k += 1; continue
            k1 = k
            while k1 + 1 < n_ and roofed[k1 + 1]: k1 += 1
            s_a, s_b = float(G['cum'][k]), float(G['cum'][k1])
            s0 = s_a
            while True:
                s1 = min(s_b, s0 + TUN_PP_STEP)
                sel = (G['cum'] >= s0 - 4.0) & (G['cum'] <= s1 + 4.0) & roofed
                b_ = _pp_box(G['P'][sel], G['f'][sel], (G['f'] + np.maximum(G['top'], G['frtop']))[sel], Hm)
                if b_ is not None: boxes.append(b_)
                else:
                    for q0 in np.arange(s0, max(s1, s0 + 1.0), TUN_PP_FINE):       # the fallback: 64-u pieces
                        q1 = min(s1, q0 + TUN_PP_FINE)
                        sel = (G['cum'] >= q0 - 4.0) & (G['cum'] <= q1 + 4.0) & roofed
                        b_ = _pp_box(G['P'][sel], G['f'][sel], (G['f'] + np.maximum(G['top'], G['frtop']))[sel], Hm, pad=48.0)
                        if b_ is None:       # at a mouth's lip the ground falls away beside the gallery: a box only over the walking width
                            b_ = _pp_box(G['P'][sel], G['f'][sel], (G['f'] + np.maximum(G['top'], G['frtop']))[sel], Hm, pad=30.0)
                        if b_ is not None: boxes.append(b_); nfine += 1
                        else: nmiss += 1
                if s1 >= s_b - 0.5: break
                s0 = s1
            k = k1 + 1
    if t.get('chamber') is not None and t.get('f_ch') is not None:      # the domed chamber (r CH_R) gets its own box
        cx_, cy_ = t['chamber']; fch_ = float(t['f_ch']); R_ = CH_R + 8.0
        b_ = _pp_box(np.array([[cx_ - R_ + 56.0, cy_ - R_ + 56.0], [cx_ + R_ - 56.0, cy_ + R_ - 56.0]]), np.array([fch_, fch_]),
                     np.array([fch_ + TUN_CH_H, fch_ + TUN_CH_H]), Hm)
        if b_ is not None: boxes.append(b_)
        else: nmiss += 1
    for (lo_, hi_) in boxes:
        e = ent('post_processing_volume', tuple((lo_ + hi_) / 2), group=W.group, StartDisabled='0', spawnflags='4097',
                postprocessing='postprocess/mg_monsoon.vpost', master='0', minexposure='%.2f' % TUN_PP_MINEXP, maxexposure='%.2f' % TUN_PP_MAXEXP,
                enableexposure='1', fadetime='%.2f' % TUN_PP_FADE, exposurespeedup='%.1f' % TUN_PP_SPEED, exposurespeeddown='%.1f' % TUN_PP_SPEED)
        e.attr('children')[2].append(vmesh.mesh_node(vmesh.box_mesh(*lo_, *hi_, TER.NODRAW), W.group, attach=False, bake=False, shadows=False))
    # coverage of the roofed centre line at eye height (and the chamber floor), per gallery
    B_ = np.array([np.r_[lo_, hi_] for (lo_, hi_) in boxes]) if boxes else np.zeros((0, 6))
    def inside(x, y, z):
        return bool(((B_[:, 0] <= x) & (x <= B_[:, 3]) & (B_[:, 1] <= y) & (y <= B_[:, 4]) & (B_[:, 2] <= z) & (z <= B_[:, 5])).any())
    cov = []
    for G in G_:
        cover = np.asarray(Hm(G['P'][:, 0], G['P'][:, 1]), float) - (G['f'] + np.maximum(G['top'], G['frtop']))
        rr = np.nonzero(cover >= -SN_K)[0]
        if not len(rr): cov.append('g%d -' % G['gi']); continue
        ok = np.array([inside(G['P'][i, 0], G['P'][i, 1], G['f'][i] + TUN_PP_EYE) for i in rr])
        ds = np.gradient(G['cum'])[rr]
        cov.append('g%d %.0f u %.0f %%' % (G['gi'], float(ds.sum()), 100.0 * float((ds * ok).sum()) / max(float(ds.sum()), 1e-6)))
        t.setdefault('pp_cover', []).append(dict(gi=int(G['gi']), roofed=round(float(ds.sum()), 1), covered=round(float((ds * ok).sum()), 1)))
    print('tunnels %s: %d exposure volumes (%d of them 64-u fallbacks; exposure %.2f..%.2f, fade %.2f s), %d pieces could not fit under the ground; '
          'roofed centre line covered at eye height: %s' % (t['name'], len(boxes), nfine, TUN_PP_MINEXP, TUN_PP_MAXEXP, TUN_PP_FADE, nmiss, ', '.join(cov)))


def _frtop(G, s):
    return float(np.interp(s, G['cum'], G['frtop']))


def _gal_cols(G, X, Y):
    """distance to the gallery's centre line, signed side, arc length, floor, the unit direction there"""
    d, tn = L.seg_dist(X, Y, G['poly'])
    s = tn * G['pl'][-1]
    F = np.interp(s, G['cum'], G['f'])
    k = np.clip(np.searchsorted(G['pl'], s) - 1, 0, len(G['poly']) - 2)
    a = G['poly'][k]; b = G['poly'][k + 1]; dv = b - a; dv = dv / np.linalg.norm(dv, axis=-1, keepdims=True)
    px = a[..., 0] + dv[..., 0] * (s - G['pl'][k]); py = a[..., 1] + dv[..., 1] * (s - G['pl'][k])
    side = np.sign(dv[..., 0] * (Y - py) - dv[..., 1] * (X - px)); side = np.where(side == 0, 1.0, side)
    return d, d * side, s, F, dv


def _frame_w(G, s):
    """1 at a timber frame (the section cut flat to it), 0 a little way off"""
    w = np.zeros(np.shape(s))
    for (sa, sb) in G['spans']:
        dd = np.maximum(np.maximum(sa - s, s - sb), 0.0)
        w = np.maximum(w, 1.0 - smoothstep(4.0, 20.0, dd))
    for sc in G['frames']:
        w = np.maximum(w, 1.0 - smoothstep(7.0, 22.0, np.abs(s - sc)))
    return w


def tunnel_field(t):
    from scipy import ndimage
    import snets
    G_ = _gal_tables(t); t['gtab'] = G_
    HASCH = t['chamber'] is not None
    ch = np.array(t['chamber'] if HASCH else (1e7, 1e7), float); fch = t['f_ch']
    Pn = t['samples']
    # terrain mesh heights (bilinear in its 32-u cells: the tiles round the portals are 32-u grids of layout.height)
    gx0, gy0 = float(Pn[:, 0].min() - 320), float(Pn[:, 1].min() - 320)
    gx32 = np.arange(math.floor(gx0 / 32) * 32, math.ceil((Pn[:, 0].max() + 320) / 32) * 32 + 1, 32.0)
    gy32 = np.arange(math.floor(gy0 / 32) * 32, math.ceil((Pn[:, 1].max() + 320) / 32) * 32 + 1, 32.0)
    H32 = np.asarray(L.height(*np.meshgrid(gx32, gy32, indexing='ij')), float)
    def Hm(x, y):
        u = (np.asarray(x, float) - gx32[0]) / 32.0; v = (np.asarray(y, float) - gy32[0]) / 32.0
        i = np.clip(np.floor(u).astype(int), 0, len(gx32) - 2); j = np.clip(np.floor(v).astype(int), 0, len(gy32) - 2); fu = u - i; fv = v - j
        return H32[i, j] * (1 - fu) * (1 - fv) + H32[i + 1, j] * fu * (1 - fv) + H32[i, j + 1] * (1 - fu) * fv + H32[i + 1, j + 1] * fu * fv
    t['Hm'] = Hm
    # ---- the mouths: where the roof starts (16 u of cover over the ovoid), the framed entrance from there 72 u in
    juncs = []
    for G in G_:
        for q in G['poly']:
            if sum(1 for H_ in G_ for r in H_['poly'] if abs(r[0] - q[0]) < 1 and abs(r[1] - q[1]) < 1) > 1: juncs.append(q)
    mouths = []
    for k, pi in enumerate(t['portal_idx']):
        gi = int(t['gal'][pi]); G = G_[gi]; pos = int(np.nonzero(G['idx'] == pi)[0][0])
        inward = 1 if pos < len(G['idx']) / 2 else -1
        order = range(pos, len(G['idx'])) if inward > 0 else range(pos, -1, -1)
        # overhaul 1: the framed entrance starts where the roof starts to form (the ground within SN_K of the void's top: the smooth
        # union's lip), not 16 u further in, so the flat-topped frame section carries the whole lip
        cover = Hm(G['P'][:, 0], G['P'][:, 1]) - (G['f'] + G['top'])
        sm = None
        for q in order:
            if cover[q] >= -SN_K: sm = q; break
        sm = pos if sm is None else sm
        s_m = float(G['cum'][sm]); s_p = float(G['cum'][pos])
        span = (s_m - 4.0, s_m + 72.0) if inward > 0 else (s_m - 72.0, s_m + 4.0)
        G['spans'].append(span)
        frames = [s_m + inward * o for o in (0.0, 36.0, 72.0)]
        # inside: the leash target (mv_tunnel_N) stays where it was, 3 samples (48 u) in from the portal; its z stands clear of the shaft
        # floor and the treads under a player there (the highest floor within 24 u along the gallery)
        ins = min(max(pos + 3 * inward, 0), len(G['idx']) - 1)
        near_ = np.abs(G['cum'] - G['cum'][ins]) <= 18.0
        f_ins = float(G['f'][near_].max()) + 1.5            # a standing hull's uphill edge clears the shaft floor (check_play 10)
        dvec = G['P'][min(max(sm + inward, 0), len(G['idx']) - 1)] - G['P'][sm]; dvec = dvec / max(np.linalg.norm(dvec), 1e-9)
        mouths.append(dict(k=k, gi=gi, inward=inward, s_m=s_m, s_p=s_p, frames=frames, pos=(float(Pn[pi, 0]), float(Pn[pi, 1]), float(t['floor'][pi])),
                           mouth=(float(G['P'][sm, 0]), float(G['P'][sm, 1]), float(G['f'][sm])), dir=(float(dvec[0]), float(dvec[1])),
                           inside=(float(G['P'][ins, 0]), float(G['P'][ins, 1]), f_ins), arch=None))
    # single frames along the galleries (every ~190 u, clear of the entrances, junctions and the lead-in), one at the chamber door
    for G in G_:
        Lg = float(G['cum'][-1])
        for s in np.arange(120.0, Lg - 60.0, 120.0):
            p = np.array([np.interp(s, G['cum'], G['P'][:, 0]), np.interp(s, G['cum'], G['P'][:, 1])])
            if any(sa - 70.0 < s < sb + 70.0 for sa, sb in G['spans']): continue
            if any(math.hypot(p[0] - q[0], p[1] - q[1]) < 150.0 for q in juncs): continue      # build 1: a post stood in the next gallery's mouth
            k_ = np.clip(np.searchsorted(G['pl'], s) - 1, 0, len(G['poly']) - 2); dv_ = G['poly'][k_ + 1] - G['poly'][k_]; dv_ = dv_ / np.linalg.norm(dv_)
            posts_ = [p + np.array([-dv_[1], dv_[0]]) * sg_ * FR_U for sg_ in (-1.0, 1.0)]
            if any(_gal_cols(H_, np.array([q_[0]]), np.array([q_[1]]))[0][0] < TUN_A + 20.0 for H_ in G_ if H_ is not G for q_ in posts_): continue
            if math.hypot(p[0] - ch[0], p[1] - ch[1]) < CH_R + 40.0: continue
            if Hm(p[0], p[1]) - (float(np.interp(s, G['cum'], G['f'])) + float(np.interp(s, G['cum'], G['top']))) < 20.0: continue     # only under a roof
            G['frames'].append(float(s))
    if HASCH:
        stub = G_[-1]; Ls = float(stub['cum'][-1])
        stub['frames'].append(Ls - CH_R * 0.93 - 6.0)
    # spoil: the earth dug out, heaped beside each mouth (a larger heap on one side, a smaller one across)
    heaps = []
    for m in mouths:
        ox, oy = -m['dir'][0], -m['dir'][1]                      # outward
        nx_, ny_ = -oy, ox
        sd_ = 1.0 if m['k'] % 2 == 0 else -1.0
        for (lat, out, along, across, hh) in ((96.0, 30.0, 70.0, 40.0, 13.0), (-88.0, 70.0, 46.0, 30.0, 7.0)):
            cx_ = m['pos'][0] + nx_ * lat * sd_ + ox * out; cy_ = m['pos'][1] + ny_ * lat * sd_ + oy * out
            heaps.append((cx_, cy_, ox, oy, along, across, hh))
    def spoil(X, Y):
        s_ = np.zeros(np.shape(X))
        for (cx_, cy_, ox, oy, along, across, hh) in heaps:
            dx, dy = X - cx_, Y - cy_
            r2 = ((dx * ox + dy * oy) / along) ** 2 + ((-dx * oy + dy * ox) / across) ** 2
            n_ = 1.0 + 0.18 * fbm(X / 30.0, Y / 30.0, 4.4, 2, seed=91)
            s_ = np.maximum(s_, hh * n_ * np.clip(1 - r2, 0, 1) ** 2)
        return s_
    t['spoil'] = spoil
    # ---- the sampling box (corners at 8k + 4 in x and y: cell centres fall on the 8-u lattice, so the terrain's 32-u lines are cell centres)
    x0 = math.floor((Pn[:, 0].min() - 240) / 8) * 8 + 4.0; x1 = math.ceil((Pn[:, 0].max() + 240) / 8) * 8 + 4.0
    y0 = math.floor((Pn[:, 1].min() - 240) / 8) * 8 + 4.0; y1 = math.ceil((Pn[:, 1].max() + 240) / 8) * 8 + 4.0
    xs = np.arange(x0, x1 + 0.1, SN_H); ys = np.arange(y0, y1 + 0.1, SN_H)
    XC, YC = np.meshgrid(xs, ys, indexing='ij')
    Hc = Hm(XC, YC) + spoil(XC, YC)
    z0 = math.floor((min(float(t['floor'].min()), fch if HASCH else 1e9) - 30.0) / 8) * 8 + 2.0; z1 = math.ceil((float(Hc.max()) + 30.0) / 8) * 8 + 2.0
    zs = np.arange(z0, z1 + 0.1, SN_H)
    Z = zs[None, None, :]
    # ---- the void: each gallery's ovoid (or the frame's flat-sided section), the chamber's dome, smooth union, noise on the walls
    sds = []; vv = []; ww = []
    # overhaul 1: ONE floor for all galleries, each gallery's floor weighted by closeness to its centre line. With a floor per gallery the
    # union of two galleries that overlap in plan at different floors (the J1 junction, the cross cut over the stub) left steps and
    # 43-69-degree faces where one gallery's floor ran into the other's wall
    cols_ = [_gal_cols(G, XC, YC) for G in G_]
    wsum = np.zeros(XC.shape); fsum = np.zeros(XC.shape); dmin = np.full(XC.shape, 1e18); fnear = np.zeros(XC.shape)
    for (d, ds_, s, F, _) in cols_:
        w_ = np.exp(-(d / 36.0) ** 2); wsum += w_; fsum += w_ * F
        m_ = d < dmin; dmin[m_] = d[m_]; fnear[m_] = F[m_]
    Fb = np.where(wsum > 1e-9, fsum / np.maximum(wsum, 1e-12), fnear)
    # distance to the nearest portal (no roof or floor noise near the mouths, where people walk in and out)
    dport = np.min([np.hypot(XC - p_[0], YC - p_[1]) for p_ in t['portals']], axis=0)
    for G, (d, ds_, s, F, _) in zip(G_, cols_):
        a = TUN_A * (1.0 + 0.07 * fbm(s / 160.0, G['gi'] * 3.1, 0.5, 2, seed=93))
        v = Z - Fb[:, :, None]
        ex = (TUN_HEAD * np.interp(s, G['cum'], G['gr']))[:, :, None]                 # more headroom over a grade
        vc_ = TUN_VC + ex / 2.0; b_ = TUN_B + ex / 2.0
        e = (np.sqrt((d[:, :, None] / a[:, :, None]) ** 2 + ((v - vc_) / b_) ** 2) - 1.0) * np.minimum(TUN_A, b_) * 0.92
        sg = np.maximum(e, -v)
        fr = np.maximum(np.maximum(np.abs(d)[:, :, None] - FR_U, v - np.interp(s, G['cum'], G['frtop'])[:, :, None]), -v)
        w = _frame_w(G, s)[:, :, None]
        sds.append(sg * (1 - w) + fr * w); vv.append(v); ww.append(np.broadcast_to(w, v.shape))
    if HASCH:
        rc = np.hypot(XC - ch[0], YC - ch[1])[:, :, None]; vc = Z - fch
        e = (np.sqrt((rc / CH_R) ** 2 + ((vc - CH_VC) / CH_B) ** 2) - 1.0) * CH_B * 0.92
        sds.append(np.maximum(e, -vc)); vv.append(np.broadcast_to(vc, e.shape)); ww.append(np.zeros(e.shape))
    S_ = np.stack(sds, 0); sel = S_.argmin(0)
    sd = S_[0]
    for k_ in range(1, len(sds)): sd = -_smax(-sd, -S_[k_], 10.0)
    vsel = np.take_along_axis(np.stack(vv, 0), sel[None], 0)[0]; wsel = np.take_along_axis(np.stack(ww, 0), sel[None], 0)[0]
    near = np.abs(sd) < 26.0
    X3 = np.broadcast_to(XC[:, :, None], sd.shape)[near]; Y3 = np.broadcast_to(YC[:, :, None], sd.shape)[near]; Z3 = np.broadcast_to(Z, sd.shape)[near]
    nz_ = fbm(X3 / 30.0, Y3 / 30.0, Z3 / 30.0, 3, seed=88) + 0.7 * fbm(X3 / 95.0, Y3 / 95.0, Z3 / 95.0, 2, seed=89)
    # overhaul 1: rough walls, but no noise on the floor (v < 2) and little on the roof over a standing hull (v > 90: it pulled the roof
    # down by up to 12-16 u), and the roof and floor plain near the portals
    v_ = vsel[near]
    pf = np.broadcast_to(smoothstep(100.0, 220.0, dport)[:, :, None], sd.shape)[near]
    amp = smoothstep(2.0, 12.0, v_) * (1.0 + 6.0 * smoothstep(3.0, 24.0, v_) * (1.0 - smoothstep(70.0, 90.0, v_)))
    amp = amp * np.where(v_ > 60.0, 0.35 + 0.65 * pf, 1.0)
    sd[near] += amp * nz_ * (1.0 - wsel[near])
    phi_t = Z - Hc[:, :, None]
    phi = _smax(phi_t, -sd, SN_K)
    # ---- the terrain cells the field changes near the surface (+ the spoil): cut from the terrain, meshed here instead
    infl = (np.abs(phi - phi_t) > 0.02) & (np.abs(phi_t) < 20.0)          # the void (or its blend) changes the ground's own surface here
    if os.environ.get("MV_TUN_DEBUG") == t["name"]: np.savez(os.environ.get("MV_TUN_DEBUG_OUT", "tun_debug.npz"), infl=infl.any(2), XC=XC, YC=YC, sdmin=np.where(Z > Hc[:, :, None] - 40.0, sd, 1e9).min(2), Hc=Hc)
    flag_col = (infl & (np.abs(phi_t) < 14.0)).any(2) | (spoil(XC, YC) > 0.01)
    bx0 = int(math.floor(x0 / 32)); by0 = int(math.floor(y0 / 32))
    nbx = int(math.floor(x1 / 32)) - bx0 + 1; nby = int(math.floor(y1 / 32)) - by0 + 1
    hb = np.zeros((nbx, nby), bool)
    ii = (np.floor(XC / 32).astype(int) - bx0)[flag_col]; jj = (np.floor(YC / 32).astype(int) - by0)[flag_col]
    hb[ii, jj] = True
    hb = ndimage.binary_dilation(hb, np.ones((3, 3), bool))
    import vmapgen as VG
    hb = VG.fix_pinches(hb)
    holes = set((int(i + bx0), int(j + by0)) for i, j in zip(*np.nonzero(hb)))
    # cell centres on the 8-u lattice; a centre on a 32-u line belongs to the region when either side of it does (closed region)
    cxs = xs[:-1] + SN_H / 2; cys = ys[:-1] + SN_H / 2
    def in_region(cx, cy):
        out = np.zeros(np.broadcast(cx, cy).shape, bool)
        for ex in (0, 1):
            for ey in (0, 1):
                bi = np.floor(cx / 32).astype(int) - ex * (np.mod(cx, 32) == 0); bj = np.floor(cy / 32).astype(int) - ey * (np.mod(cy, 32) == 0)
                ok = (bi - bx0 >= 0) & (bi - bx0 < nbx) & (bj - by0 >= 0) & (bj - by0 < nby)
                out |= ok & hb[np.clip(bi - bx0, 0, nbx - 1), np.clip(bj - by0, 0, nby - 1)]
        return out
    CXc, CYc = np.meshgrid(cxs, cys, indexing='ij')
    reg = in_region(CXc, CYc)
    Hcc = Hm(CXc, CYc) + spoil(CXc, CYc)
    include = reg[:, :, None] | (zs[None, None, 1:] < Hcc[:, :, None] - 12.0)
    phi, n_amb = snets.fix_ambiguous(phi)
    V, Q, cell = snets.surface_nets(phi, x0, y0, z0, SN_H, include=include)
    # ---- inside the region, where nothing but the ground is (the field equals the terrain's in the whole column), every vertex of a
    # column collapses to one at the cell centre on the terrain mesh: there the patch is the terrain's own grid, and on its edge (a 32-u
    # line of the terrain) its vertices lie exactly on the terrain's edges
    pc = ~infl.any(2)
    pure = pc[:-1, :-1] & pc[1:, :-1] & pc[:-1, 1:] & pc[1:, 1:] & reg
    colv = {}
    vmap = np.arange(len(V))
    newV = list(map(tuple, V))
    for vi, (ci, cj, ck) in enumerate(cell):
        if not pure[ci, cj] or abs(V[vi, 2] - Hcc[ci, cj]) > 16.0: continue          # only the ground sheet (a gallery deep under it stays)
        key = (int(ci), int(cj))
        if key not in colv:
            colv[key] = len(newV); newV.append((float(cxs[ci]), float(cys[cj]), float(Hcc[ci, cj])))
        vmap[vi] = colv[key]
    V = np.array(newV, float)
    faces = []
    for q in vmap[Q]:
        lp = [int(q[0])]
        for x_ in q[1:]:
            if int(x_) != lp[-1]: lp.append(int(x_))
        if len(lp) > 1 and lp[-1] == lp[0]: lp.pop()
        if len(set(lp)) == len(lp) >= 3: faces.append(lp)
    used = np.zeros(len(V), bool)
    for lp in faces: used[lp] = True
    remap = -np.ones(len(V), np.int64); remap[used] = np.arange(int(used.sum())); V = V[used]
    faces = [[int(remap[i]) for i in lp] for lp in faces]
    # manifold check (Hammer refuses a non-manifold edge; a pinched vertex hangs the compile: vmesh splits those)
    E = {}
    for lp in faces:
        for k_ in range(len(lp)):
            a_, b_ = lp[k_], lp[(k_ + 1) % len(lp)]
            E[(a_, b_)] = E.get((a_, b_), 0) + 1
    bad = [e_ for e_, c_ in E.items() if c_ > 1 or E.get((e_[1], e_[0]), 0) > 1]
    t.update(holes=holes, region=hb, reg_origin=(bx0, by0), mesh=(V, faces), n_amb=n_amb, n_bad_edges=len(bad), mouths=mouths, heaps=heaps,
             box=(float(Pn[:, 0].min() - 240), float(Pn[:, 1].min() - 240), float(z0), float(Pn[:, 0].max() + 240), float(Pn[:, 1].max() + 240), float(z1)),
             sn=dict(xs=xs, ys=ys, zs=zs, x0=x0, y0=y0, z0=z0))
    # the plan's 16-u cells open to the sky (the nav markup keeps those open): roof within 14 u of the ground
    gx, gy, occ = t['gx'], t['gy'], t['occ']
    CXp, CYp = np.meshgrid((gx[:-1] + gx[1:]) / 2, (gy[:-1] + gy[1:]) / 2, indexing='ij')
    czc = np.maximum(np.maximum(t['CZ'][:-1, :-1], t['CZ'][1:, :-1]), np.maximum(t['CZ'][:-1, 1:], t['CZ'][1:, 1:]))
    t['open'] = occ & (czc + 14.0 > Hm(CXp, CYp))
    # lamps: every ~210 u along each gallery where it is roofed, hung 18 u under the roof
    lamps = []
    for G in G_:
        for q in range(6, len(G['idx']), 13):
            x_, y_ = G['P'][q]
            if Hm(x_, y_) - (G['f'][q] + G['top'][q]) > 20.0 and math.hypot(x_ - ch[0], y_ - ch[1]) > CH_R: lamps.append((float(x_), float(y_), float(G['f'][q]) + float(G['top'][q]) - 18.0))
    t['lamps'] = lamps
    if bad: print('WARNING tunnel mesh: %d non-manifold edges, e.g. at %s' % (len(bad), [tuple(round(float(c)) for c in V[e_[0]]) for e_ in bad[:4]]))
    print('tunnel field: %d x %d x %d samples, %d ambiguous faces fixed, %d terrain cells cut, %d verts, %d faces, %d bad edges' %
          (len(xs), len(ys), len(zs), n_amb, len(holes), len(V), len(faces), len(bad)))


def tunnel_floor(x, y):
    t = min(tunnel_plans(), key=lambda t_: float(np.min(np.hypot(t_['samples'][:, 0] - x, t_['samples'][:, 1] - y))))
    i = int(np.argmin(np.hypot(t['samples'][:, 0] - x, t['samples'][:, 1] - y)))
    if t['chamber'] is not None and math.hypot(x - t['chamber'][0], y - t['chamber'][1]) <= t['chamber_r'] + 12: return t['f_ch']
    return float(t['floor'][i])


BUNKER_DUG = False      # True only with a p_base.bunker whose floor is under the ground (the cut is whole 32-u cells: a jagged pit)


def bunker_rects():
    """(x, y, yaw, interior half length, half width) of the firebase bunkers. Their floors were dug 24 u in with the terrain cut
    inside; since 16 Dec 2026 (collision track) the floor is on the ground and nothing is cut (BUNKER_DUG False, p_base.bunker)"""
    fb = L.firebase(); out = []
    for i, (p, a) in enumerate(zip(fb['bunkers'], fb['bunker_angles'])):
        out.append((p[0], p[1], a, 90.0, 66.0) if i in fb['m2'] else (p[0], p[1], a, 66.0, 51.0))
    return out


def terrain_holes(CX, CY, r):
    """cells left out of the terrain: the ground round the tunnel mouths (the tunnel mesh carries it) and the dug floors inside the
    firebase bunkers"""
    cut = np.zeros(CX.shape, bool)
    for t in tunnel_plans():
        if not t['holes']: continue
        bx = np.floor(CX / 32.0).astype(np.int64); by = np.floor(CY / 32.0).astype(np.int64)
        x0, y0, _, x1, y1, _ = t['box']
        if CX.max() >= x0 and CX.min() <= x1 and CY.max() >= y0 and CY.min() <= y1:
            sel = (CX >= x0) & (CX <= x1) & (CY >= y0) & (CY <= y1)
            if sel.any():
                hit = np.array([(int(a), int(b)) in t['holes'] for a, b in zip(bx[sel], by[sel])])
                if hit.any(): assert r <= 32, 'tunnel portal in a coarse terrain tile (see mv_terrain.tile_res)'
                cut[sel] |= hit
    for (x, y, yaw, hl, hw) in (bunker_rects() if BUNKER_DUG else ()):
        if abs(CX - x).min() > 200 or abs(CY - y).min() > 200: continue
        c, s = rot(yaw)
        lx = (CX - x) * c + (CY - y) * s; ly = -(CX - x) * s + (CY - y) * c
        m = r * 0.71 + 2.0      # the whole cell (any orientation) inside the interior
        cut |= (np.abs(lx) < hl - m) & (np.abs(ly) < hw - m)
    return cut


def _log(p0, p1, r, mat=TIMBER, sides=7):
    """a round log between two points (a closed prism)"""
    sec = [(r * math.cos(2 * math.pi * k / sides), r * math.sin(2 * math.pi * k / sides)) for k in range(sides)]
    up = (0.0, 0.0, 1.0) if abs(p1[2] - p0[2]) < 0.9 * math.dist(p0, p1) else (1.0, 0.0, 0.0)
    return P.sweep([p0, p1], sec, mat=mat, up=up)


def _timber_uvs(logs, v, f):
    """(map join) uvs for the tunnels' merged timber: the material is a trim sheet with a blank pale band, planar mapping ran straight over it. As mv_perimeter does:
    every log and squared timber along one wood strip, a log's cut ends on the end grain. logs: vertices of the round logs, which come first"""
    import mv_perimeter as MPR
    V = np.asarray(v, float); n = 0
    while n < len(f) and max(f[n]) < logs: n += 1
    out = []; T = MPR.TRIM; E = MPR.TRIM_END; R = MPR.TRIM_END_R
    for k in range(n):
        fc = list(f[k]); q = V[fc]; j = min(fc) // 14; lo, hi = T[j % len(T)]; log = V[14 * j:14 * j + 14]; c = log.mean(0)
        if len(fc) > 4:                                      # a cut end
            c = q.mean(0); r = max(float(np.linalg.norm(q - c, axis=1).max()), 1e-6); u = (q[0] - c) / np.linalg.norm(q[0] - c); nn = np.cross(q[1] - q[0], q[2] - q[0]); w = np.cross(nn / max(float(np.linalg.norm(nn)), 1e-9), u); e = E[j % len(E)]
            out.append([(float(e[0] + R * ((p - c) @ u) / r), float(e[1] + R * ((p - c) @ w) / r)) for p in q]); continue
        ax = log[7:].mean(0) - log[:7].mean(0); ln = float(np.linalg.norm(ax)); ax /= max(ln, 1e-9); r = float(np.linalg.norm(log[0] - log[:7].mean(0))); rep = (hi - lo) * 2 / (2 * math.pi * r)
        row = []
        for i, p in zip(fc, q):
            a = i % 7; t = (0.0, 0.25, 0.5, 0.75, 1.0, 0.67, 0.33)[a]; row.append((float(((p - log[0]) @ ax) * rep + 0.37 * j), float(lo + (hi - lo) * t)))      # seven sides: up in four, down in three, none flat
        out.append(row)
    return out + MPR.trim_uvs(v, f[n:])


def _beam(c, along, half, mat=TIMBER):
    """a squared timber centred at c: half = (half length along `along`, half width across, half height)"""
    b = P.box((c[0] - half[0], c[1] - half[1], c[2] - half[2]), (c[0] + half[0], c[1] + half[1], c[2] + half[2]), mat=mat)
    return P.rotate_z(b, math.degrees(math.atan2(along[1], along[0])), (c[0], c[1], 0.0))


def tunnels():
    """overhaul 2: every tunnel system (the T network with the village gallery, the CT sap)"""
    for t in tunnel_plans(): _tunnel_system(t, np.random.RandomState(4104 + 7 * t['si']))
    sap_positions()


def _tunnel_system(t, rng):
    V, faces = t['mesh']; Hm = t['Hm']; spoil = t['spoil']; G_ = t['gtab']
    HASCH = t['chamber'] is not None
    ch = np.array(t['chamber'] if HASCH else (1e7, 1e7), float); fch = t['f_ch']
    # ---- per face: ground round the mouths (valley blend, painted) or the dug earth (dirt walls / roof, mud floor, uvs along the gallery)
    Vf = [V[lp] for lp in faces]
    cen = np.array([p.mean(0) for p in Vf])
    nrm = np.array([np.cross(p[1] - p[0], p[2] - p[0]) + (np.cross(p[2] - p[0], p[3] - p[0]) if len(p) > 3 else 0.0) for p in Vf])
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
    Hf = Hm(cen[:, 0], cen[:, 1]) + spoil(cen[:, 0], cen[:, 1])
    depth = Hf - cen[:, 2]
    ground = (depth < 10.0) & (nrm[:, 2] > -0.2)
    floor_ = ~ground & (nrm[:, 2] > 0.55)
    # nearest gallery / chamber of each face (for its uv)
    best = np.full(len(cen), 1e9); bk = np.full(len(cen), -1); cols = []
    for k, G in enumerate(G_):
        d, ds_, s, F, _ = _gal_cols(G, cen[:, 0], cen[:, 1]); cols.append((ds_, s, F))
        m = d < best; best[m] = d[m]; bk[m] = k
    rch = np.hypot(cen[:, 0] - ch[0], cen[:, 1] - ch[1]); in_chm = rch - CH_R * 0.85 < best
    TS = 160.0                                                                              # u per texture repeat in the tunnel
    def corner_uv(fi, lp):
        p = V[lp]
        if floor_[fi]: return [(q[0] / TS, q[1] / TS) for q in p]
        if in_chm[fi]:
            az = np.arctan2(p[:, 1] - ch[1], p[:, 0] - ch[0])
            if az.max() - az.min() > math.pi: az = np.where(az < 0, az + 2 * math.pi, az)
            return [(a_ * CH_R * 0.8 / TS, -q[2] / TS) for a_, q in zip(az, p)]
        G = G_[int(bk[fi])]
        d, ds_, s, F, _ = _gal_cols(G, p[:, 0], p[:, 1])
        th = np.arctan2(ds_, p[:, 2] - F - TUN_VC)
        if th.max() - th.min() > math.pi: th = np.where(th < 0, th + 2 * math.pi, th)
        return [(s_ / TS, a_ * 52.0 / TS) for s_, a_ in zip(s, th)]
    nb = 0
    for part, sel in (('earth', ~ground), ('ground', ground)):
        idx = np.nonzero(sel)[0]
        if not len(idx): continue
        used = sorted(set(i for fi in idx for i in faces[fi])); rm = {v: k for k, v in enumerate(used)}
        pv = V[used]; pf = [[rm[i] for i in faces[fi]] for fi in idx]
        if part == 'earth':
            mats = [MUD if floor_[fi] else DIRT for fi in idx]
            uvs = [corner_uv(fi, faces[fi]) for fi in idx]
            m_ = vmesh.polymesh_open(pv, pf, mats, uvs=uvs)
            vmesh.mesh_node(m_, W.group, bake=True, shadows=True, smoothing=70.0)
            W.solid_tris(pv, pf)
        else:
            # the valley's own paint (mv_terrain.paint per point), turned to mud toward the cut and on the spoil, back to the terrain's
            # own values over the last 40 u before the edge of the cut-out (where the patch meets the terrain mesh)
            x_, y_, z_ = pv[:, 0], pv[:, 1], pv[:, 2]
            w_, tint_ = L.paint_weight(x_, y_, z_, L.slope(x_, y_))
            if TER.img('mud') is not None:
                fr_ = np.abs(L.detail(x_, y_)) > 0.5
                w_ = np.where(fr_, np.clip(w_ - 0.8 * TER.img('mud')(x_, y_) - 0.6 * TER.img('rock')(x_, y_), 0, 1), w_)
                tint_ = np.where(fr_, np.clip(tint_ * (1.12 - 0.24 * TER.img('cavity')(x_, y_)), 0.55, 1.0), tint_)
            # W6 fix pass (review W6-R3): the terrain's raised-ground dryness too (mv_terrain.paint: grass +0.65 x dry, tint +0.06 x dry,
            # no wetness), so the patch's grass, layer-3 mask and wetness meet the terrain's own values at the cut-out's edge
            dry_ = TER.dry_of(x_, y_, z_)
            w_ = np.clip(w_ + 0.65 * dry_, 0, 1); tint_ = np.clip(tint_ + 0.06 * dry_, 0.55, 1.0)
            w_, tint_ = TER.finish_paint(x_, y_, z_, w_, tint_, cell=TER.cell_at(x_, y_))   # round 5 R2: meet the terrain's Overlay paint
            reg = t['region']; bx0, by0 = t['reg_origin']
            fine = np.kron(reg, np.ones((4, 4), bool))                                     # the cut-out on an 8-u grid
            edt = ndimage_edt(fine) * 8.0
            fi_ = np.clip(((x_ / 8.0) - bx0 * 4).astype(int), 0, fine.shape[0] - 1); fj_ = np.clip(((y_ / 8.0) - by0 * 4).astype(int), 0, fine.shape[1] - 1)
            keep_ = smoothstep(8.0, 44.0, edt[fi_, fj_])                                   # 0 at the edge: the terrain's paint
            dax = np.min([_gal_cols(G, x_, y_)[0] for G in G_], axis=0)
            mud = np.maximum(1.0 - smoothstep(48.0, 120.0, dax), np.clip(spoil(x_, y_) / 9.0, 0, 1)) * keep_
            w_ = w_ * (1.0 - 0.95 * mud); tint_ = tint_ * (1.0 - 0.08 * mud)
            pa = np.zeros((len(pv), 4)); pa[:, 0] = w_; pa[:, 1] = TER.layer3_mask(x_, y_, w_); pa[:, 2] = TER.wet_z(x_, y_, z_, dry=dry_)   # W6: x grass, y mud 2, z wet
            ti = np.ones((len(pv), 4)); ti[:, 0] = ti[:, 1] = ti[:, 2] = tint_
            m_ = vmesh.polymesh_open(pv, pf, [TER.BLEND_VALLEY] * len(pf), paint=pa, tint=ti, smooth=60.0)    # scale 0.25 as the terrain tiles
            TER.restream_ground(m_, normal_fn=TER.shared_normal)                            # W6: smoothed normals, the terrain's own on shared points (fix pass R3), world UVs as the terrain
            vmesh.mesh_node(m_, W.group, bake=True, shadows=True, smoothing=60.0)
            W.solid_tris(pv, pf)
        nb += len(pf)
    # ---- timber: frames (two posts on the floor against the walls, a cap beam against the roof, ends set into the earth), lagging boards
    # on the walls and over the caps through each framed entrance, half-buried log treads down the ramps
    tim = []
    def frame_at(G, s, lag=False):
        p = np.array([np.interp(s, G['cum'], G['P'][:, 0]), np.interp(s, G['cum'], G['P'][:, 1])])
        F = float(np.interp(s, G['cum'], G['f'])); ft = _frtop(G, s)                   # overhaul 1: the frame's height follows the grade
        _, _, _, _, dv = _gal_cols(G, np.array([p[0]]), np.array([p[1]])); dv = dv[0]
        nx_, ny_ = -dv[1], dv[0]
        for sg in (-1.0, 1.0):
            cx_, cy_ = p[0] + nx_ * sg * (FR_U - 4.2), p[1] + ny_ * sg * (FR_U - 4.2)       # 4.5-u log: its outer side 0.3 u into the wall
            tim.append(_log((cx_, cy_, F - 3.0), (cx_ + rng.uniform(-0.6, 0.6), cy_ + rng.uniform(-0.6, 0.6), F + ft - 8.0), 4.5))
        tim.append(_beam((p[0], p[1], F + ft - 4.0), (nx_, ny_), (FR_U + 5.0, 4.5, 4.2)))
        return p, F, dv, ft
    for G in G_:
        for s in G['frames']: frame_at(G, s)
    for m in t['mouths']:
        G = G_[m['gi']]; ps = []
        for s in m['frames']: ps.append(frame_at(G, s))
        for (pa_, Fa, dv, ta_), (pb_, Fb, _, tb_) in zip(ps[:-1], ps[1:]):                          # lagging between neighbouring frames
            nx_, ny_ = -dv[1], dv[0]
            for sg in (-1.0, 1.0):
                for hz in np.arange(10.0, min(ta_, tb_) - 12.0, 9.5):
                    a_ = (pa_[0] + nx_ * sg * (FR_U - 0.6), pa_[1] + ny_ * sg * (FR_U - 0.6), Fa + hz); b_ = (pb_[0] + nx_ * sg * (FR_U - 0.6), pb_[1] + ny_ * sg * (FR_U - 0.6), Fb + hz)
                    mid = ((a_[0] + b_[0]) / 2, (a_[1] + b_[1]) / 2, (a_[2] + b_[2]) / 2 + rng.uniform(-0.6, 0.6))
                    ln = math.hypot(b_[0] - a_[0], b_[1] - a_[1]) / 2 + 3.0
                    bm = P.box((mid[0] - ln, mid[1] - 1.1, mid[2] - 4.2), (mid[0] + ln, mid[1] + 1.1, mid[2] + 4.2), mat=TIMBER)
                    tim.append(P.rotate_z(bm, math.degrees(math.atan2(dv[1], dv[0])), (mid[0], mid[1], 0.0)))
            for off in np.arange(-FR_U + 4.0, FR_U - 3.0, 8.6):                            # roof boards across the caps
                mid = ((pa_[0] + pb_[0]) / 2 + nx_ * off, (pa_[1] + pb_[1]) / 2 + ny_ * off, (Fa + ta_ + Fb + tb_) / 2 + 0.6)
                ln = math.hypot(pb_[0] - pa_[0], pb_[1] - pa_[1]) / 2 + 4.0
                bm = P.box((mid[0] - ln, mid[1] - 4.0, mid[2] - 1.1), (mid[0] + ln, mid[1] + 4.0, mid[2] + 1.1), mat=TIMBER)
                tim.append(P.rotate_z(bm, math.degrees(math.atan2(dv[1], dv[0])), (mid[0], mid[1], 0.0)))
        # treads: from the outer end of the cut to the framed entrance, a log every ~26 u where the floor climbs
        inw = m['inward']; s0 = m['s_p'] - inw * 56.0; s1 = m['s_m'] + inw * 72.0
        s_leash = float(m['s_p']) + inw * 48.0
        for s in np.arange(min(s0, s1) + 10.0, max(s0, s1) - 6.0, 26.0):
            if abs(s - s_leash) < 22.0: continue                    # no tread under the leash target (mv_tunnel_N) and its standing hull
            F0 = float(np.interp(s - 8, G['cum'], G['f'])); F1 = float(np.interp(s + 8, G['cum'], G['f']))
            if abs(F1 - F0) / 16.0 < 0.18: continue
            p = np.array([np.interp(s, G['cum'], G['P'][:, 0]), np.interp(s, G['cum'], G['P'][:, 1])]); F = float(np.interp(s, G['cum'], G['f']))
            _, _, _, _, dv = _gal_cols(G, np.array([p[0]]), np.array([p[1]])); dv = dv[0]; nx_, ny_ = -dv[1], dv[0]
            hw = 26.0 if any(sa <= s <= sb for sa, sb in G['spans']) else 22.0
            tim.append(_log((p[0] - nx_ * hw, p[1] - ny_ * hw, F + 0.6), (p[0] + nx_ * hw, p[1] + ny_ * hw, F + 0.6 + rng.uniform(-0.8, 0.8)), 3.4))
    # one mesh per mouth area and one for the rest (closed shells)
    if tim:
        logs = [s_ for s_ in tim if len(s_[0]) == 14]; sh = P.merge(*(logs + [s_ for s_ in tim if len(s_[0]) != 14]))
        W.shape(sh, smoothing=35.0, uvmap=(lambda v, f: _timber_uvs(14 * len(logs), v, f)) if os.environ.get('MV_TUNNEL_STRIPS', '1') != '0' else None)
    # ---- lamps (unshadowed, baked): along the galleries, two in the chamber, one under each entrance's inner cap
    for (x, y, z) in t['lamps']: W.lamp(x, y, z, 380, rng_=170.0)
    if HASCH:
        for dx, dy in ((-50, 30), (50, -30)): W.lamp(ch[0] + dx, ch[1] + dy, fch + TUN_CH_H - 16, 620, '255 180 104', 190.0)
    for m in t['mouths']:
        G = G_[m['gi']]; s = m['frames'][-1]
        W.lamp(float(np.interp(s, G['cum'], G['P'][:, 0])), float(np.interp(s, G['cum'], G['P'][:, 1])), float(np.interp(s, G['cum'], G['f'])) + _frtop(G, s) - 16.0, 300, rng_=150.0)
    # the chamber: caches, cots, a radio table; placed on the floor (z given: the terrain above is not their ground)
    def tp(name, dx, dy, yaw, n=1):
        x, y = ch[0] + dx, ch[1] + dy
        for k in range(n):
            lo, hi = W.B(S.mv(name))
            if W.prop(name, x, y, fch + k * hi[2], yaw + rng.uniform(-5, 5), check=k == 0, pad=1.0, tag='tunnel') is None: break     # no crate on thin air (playtest 1)
    # overhaul 1: the west door (gallery 3 comes in at about dy +25) kept clear: the jerry can stood in it (check_play 11: 4.3 u of
    # clearance over it) and the second rocket crate beside it; the crate is on the stack now, the can by the water jar
    for (nm, dx, dy, yaw, n) in (('rocket_crate', -55, 60, 0, 3), ('ammo_crate', 60, 70, 0, 3), ('ammo_crate', 84, 40, 80, 2),
                                 ('rice_basket', 20, 88, 0, 1), ('rice_basket', -14, 92, 0, 1), ('water_jar', -88, -30, 0, 1), ('cot', 70, -40, 60, 1),
                                 ('cot', 30, -78, 20, 1), ('plot_table_t', -30, -70, 200, 1), ('radio_prc25', 96, 0, 0, 1), ('rucksack', -50, -40, 0, 1),
                                 ('ammo_can', 40, 20, 30, 1), ('jerry_can', -80, -62, 0, 1)):
        if HASCH: tp(nm, dx, dy, yaw, n)
    # ---- the mouths: leash targets, keep-outs; vines and roots hanging over the earth lip above each entrance frame; ferns on the lip;
    # a root tangle half buried in the bigger spoil heap
    for k, m in enumerate(t['mouths']):
        W.sites['tunnels'].append(m['inside'])
        W.keep(m['pos'][0], m['pos'][1], 70.0, name='tunnel')
        G = G_[m['gi']]; s = m['frames'][0] - m['inward'] * 4.6
        mx_, my_ = float(np.interp(s, G['cum'], G['P'][:, 0])), float(np.interp(s, G['cum'], G['P'][:, 1]))
        ox, oy = -m['dir'][0], -m['dir'][1]
        zl = float(Hm(np.array([mx_ + ox * 2]), np.array([my_ + oy * 2]))[0])
        if zl - (float(np.interp(s, G['cum'], G['f'])) + _frtop(G, s)) > 6.0:
            W.prop('vine_drape', mx_ + ox * 1.0, my_ + oy * 1.0, zl - 1.0, math.degrees(math.atan2(oy, ox)) - 90.0, scale=(0.62, 1.0, (zl - float(np.interp(s, G['cum'], G['f'])) - 76.0) / 153.0),
                   solid='0', reg=False, tag='hanging')
        for j in range(5):
            a_ = rng.uniform(0, 2 * math.pi); r_ = rng.uniform(70.0, 120.0); fx_, fy_ = m['pos'][0] + r_ * math.cos(a_), m['pos'][1] + r_ * math.sin(a_)
            dax = min(_gal_cols(G2, np.array([fx_]), np.array([fy_]))[0][0] for G2 in G_)
            if dax < 62.0: continue
            dv_ = np.hypot(V[:, 0] - fx_, V[:, 1] - fy_); nv_ = dv_ < 9.0                # on the cut-out's own mesh (the lip is rounded below the terrain)
            zf_ = float(V[nv_, 2].max()) if nv_.any() else float(Hm(np.array([fx_]), np.array([fy_]))[0])
            W.prop(None, fx_, fy_, zf_ - 1.5, rng.uniform(0, 360), stock=S.FERNS[rng.randint(len(S.FERNS))], solid='0', reg=False, scale=rng.uniform(0.9, 1.3),
                   tag='tunnel lip' if abs(zf_ - gz(fx_, fy_)) > 6.0 else None)
    for (cx_, cy_, ox, oy, along, across, hh) in t['heaps'][::2]:
        W.prop('root_tangle', cx_ - ox * 20.0, cy_ - oy * 20.0, float(Hm(np.array([cx_]), np.array([cy_]))[0]) + hh * 0.6 - 30.0, math.degrees(math.atan2(oy, ox)),
               solid='0', reg=False, tag='roots')
    # keep trees and dressing off the cut-out
    hb = t['region']; bx0, by0 = t['reg_origin']
    for i, j in zip(*np.nonzero(hb)):
        x_, y_ = (i + bx0) * 32.0 + 16.0, (j + by0) * 32.0 + 16.0
        W.keep(x_, y_, 18.0, z=float(Hm(np.array([x_]), np.array([y_]))[0]), name='tunnel')
    x0, y0, z0, x1, y1, z1 = t['box']
    if TUN_PROBE_TILES:
        tunnel_probes(t, G_, Hm)
    else:
        W.clone('env_combined_light_probe_volume', ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), box_mins='%g %g %g' % (-(x1 - x0) / 2, -(y1 - y0) / 2, -(z1 - z0) / 2 - 8),
                box_maxs='%g %g %g' % ((x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2 + 8), voxel_size='32.0', targetname='tunnel_probe' if t['si'] == 0 else 'tunnel_probe_' + t['name'], indoor_outdoor_level='2')
    import vmapgen as VG
    # overhaul 2: Low vis hints per gallery segment (from under its floor to just over its roof) and over each mouth and the chamber, not
    # one box over the whole system: the T system now reaches the village, and a box over it would put 3,000 x 1,300 u of open valley
    # surface under a Low hint (more vis clusters, compile time) for nothing
    nh = 0
    for G in G_:
        for a_, b_ in zip(G['poly'][:-1], G['poly'][1:]):
            sel_ = L.seg_dist(G['P'][:, 0], G['P'][:, 1], [tuple(a_), tuple(b_)])[0] < 24.0
            if not sel_.any(): continue
            fz_ = G['f'][sel_]; tz_ = (G['f'] + np.maximum(G['top'], G['frtop']))[sel_]
            VG.hint((min(a_[0], b_[0]) - 80.0, min(a_[1], b_[1]) - 80.0, float(fz_.min()) - 16.0, max(a_[0], b_[0]) + 80.0, max(a_[1], b_[1]) + 80.0,
                     float(tz_.max()) + 12.0), 'Low', W.group); nh += 1
    for m in t['mouths']:
        VG.hint((m['pos'][0] - 140.0, m['pos'][1] - 140.0, m['pos'][2] - 24.0, m['pos'][0] + 140.0, m['pos'][1] + 140.0, m['pos'][2] + 140.0), 'Low', W.group); nh += 1
    if HASCH:
        R_ = CH_R + 24.0
        VG.hint((ch[0] - R_, ch[1] - R_, fch - 16.0, ch[0] + R_, ch[1] + R_, fch + TUN_CH_H + 24.0), 'Low', W.group); nh += 1
    print('tunnels %s: %d Low hints' % (t['name'], nh))
    tunnel_exposure(t, G_, Hm)
    print('tunnels: %d mesh faces (%d terrain cells cut), %d timber pieces, %d lamps, %d frames' % (nb, len(t['holes']), len(tim), len(t['lamps']) + 5,
                                                                                                   sum(len(G2['frames']) for G2 in G_) + 3 * len(t['mouths'])))


def sap_positions():
    """overhaul 2: the CT trench line beyond the sap's crash-site mouth: three sandbagged fighting positions (half rings, r 118, 38 u: cover
    for a crouched rifleman) stepping from the mouth toward flag E's zone edge, each open at the back toward the mouth, with an ammo can
    and a rucksack. Placed with the tunnels (before the crash site) so its dressing keeps clear of them."""
    rng = np.random.RandomState(4150)
    mx, my = L.CT_SAP_PORTALS[1]; fx, fy = [c for l, _, c in L.FLAGS if l == 'e'][0]
    a = math.atan2(fy - my, fx - mx); dist = math.hypot(fx - mx, fy - my)
    ux, uy = math.cos(a), math.sin(a); n = 0
    for (t_, lat) in ((0.20, 175.0), (0.26, -160.0), (0.06, 270.0)):
        bx, by = mx + ux * dist * t_ - uy * lat, my + uy * dist * t_ + ux * lat
        # the first free spot within 160 u of the planned one (the regen of 16 Dec placed none: every planned centre had something
        # recorded within 120 u: the mouth's spoil heaps and keep-outs). Free = nothing recorded within 100 u
        spot = None
        for rr in (0.0, 40.0, 80.0, 120.0, 160.0):
            for k in range(max(1, int(rr / 20.0))):
                aa = 2.0 * math.pi * k / max(1, int(rr / 20.0)); cx, cy = bx + math.cos(aa) * rr, by + math.sin(aa) * rr
                if math.hypot(cx - fx, cy - fy) < L.FLAG_R + 40.0 or math.hypot(cx - mx, cy - my) < 170.0: continue
                if float(L.slope(cx, cy)) > 14.0 or not W.free(cx, cy, 100.0): continue
                spot = (cx, cy); break
            if spot: break
        if spot is None: print('sap: no free spot near (%.0f, %.0f)' % (bx, by)); continue
        cx, cy = spot
        face = math.degrees(math.atan2(fy - cy, fx - cx))
        W.bag_arc(cx, cy, 118.0, face - 62.0, face + 62.0, layers=2, model='sandbag_wall')
        for nm, off in (('ammo_can', (-40.0, 30.0)), ('rucksack', (-60.0, -34.0))):
            _kit(W.prop(nm, *local(cx, cy, face, *off), None, rng.uniform(0, 360), check=True, pad=2.0))
        W.keep(cx - math.cos(math.radians(face)) * 40.0, cy - math.sin(math.radians(face)) * 40.0, 70.0, name='foxhole')
        n += 1
    print('sap: %d fighting positions beyond the crash-site mouth' % n)


def ndimage_edt(mask):
    """distance (in cells) from each cell inside the mask to the nearest cell outside it"""
    from scipy import ndimage
    return ndimage.distance_transform_edt(np.pad(mask, 1))[1:-1, 1:-1]


# ================================================================ CT firebase
# PT9 issue 8 (playtest 9: the "welcome to the valley" board stands in the road): it stood on the gate radial (yaw 162.7) while road 0
# leaves at 204.8, so the board crossed the road's north half (its north post 10 u off the centre line), placed before the road's
# keep-out and with no check. Now it stands north of road 0 and the gate track, outside the sandbag wall, facing the arrivals (yaw: road
# 0's outbound direction - 4), at the first spot of SIGN_SPOTS whose whole board (hull y -84..84) keeps SIGN_ROAD_CLEAR from road 0's
# centre line and SIGN_TRACK_CLEAR from the gate track's, and that touches nothing recorded (check=True). Spots: (r over the wire,
# degrees off the gate angle, yaw offset); the first is (2810, -2390), 104 u off road 0 (PT9 signscan2: post ground step 4.6 u, slope
# 0.2 deg, 184 u to the nearest solid prop); the rest are signscan2's next level spots. None fits: the sign is left out (noted).
# MV_SIGN_OFFROAD=0: the old spot on the gate radial.
SIGN_OFFROAD = os.environ.get('MV_SIGN_OFFROAD', '1') != '0'
SIGN_SPOTS = ((113.4, -7.79, 0.0), (127.4, -6.97, -10.0), (95.1, -9.28, -10.0), (156.2, -5.37, -10.0))
SIGN_ROAD_CLEAR, SIGN_TRACK_CLEAR, SIGN_HALF = 96.0, 76.0, 86.0
SIGN_LOG = []


def fsb_sign_offroad(fb, c, wr, ga):
    r0 = L.ROADS[0][1]
    out_ = math.degrees(math.atan2(r0[1][1] - r0[0][1], r0[1][0] - r0[0][0])) % 360.0       # road 0 outbound (the arrivals walk the other way)
    for (dr, da, dy) in SIGN_SPOTS:
        x, y = L.pol(c, wr + dr, ga + da); yaw = out_ - 4.0 + dy
        lx, ly = -math.sin(math.radians(yaw)), math.cos(math.radians(yaw))                 # the board's long axis (model +y)
        ks = np.linspace(-SIGN_HALF, SIGN_HALF, 9); px = x + lx * ks; py = y + ly * ks
        d0 = float(np.min(L.seg_dist(px, py, r0)[0])); di = float(np.min(L.seg_dist(px, py, fb['road_in'])[0]))
        if d0 < SIGN_ROAD_CLEAR or di < SIGN_TRACK_CLEAR or float(np.min(np.hypot(px - c[0], py - c[1]))) < wr + 40.0: continue
        if W.prop('fsb_sign', x, y, None, yaw, check=True) is not None:
            SIGN_LOG.append('fsb_sign at (%.0f, %.0f) yaw %.1f: %.0f u off road 0, %.0f off the gate track' % (x, y, yaw, d0, di)); return True
    SIGN_LOG.append('fsb_sign: no spot of SIGN_SPOTS clear of the roads and recorded props; left out'); return False


FB_SEAT_KEEP = os.environ.get('MV_FB_SEAT_KEEP', '1') != '0'     # round 6 F1: the M2 nests' seats and the gun pits' openings reserved first


def free_traps():
    """(playtest 10) the two gaps in the bases that only a clip kept people out of, opened: one thing in each is moved, so a man walks out
    (measured with check_play's 4-u player box). Entities found by model and place; nothing there = nothing to do"""
    import vmaplib
    for model, x, y, dx, dy in (('nva_ammo_case_open', -3772.0, 3286.0, -26.0, -20.0), ('latrine', 3191.0, -3603.0, 40.0, -20.0)):
        for e in vmaplib.new_children:
            if e.type != 'CMapEntity': continue
            o = e.get('origin'); q = e.get('entity_properties')
            if math.hypot(o[0] - x, o[1] - y) > 12.0 or not (q.get('model') or '').endswith('/%s.vmdl' % model): continue
            nx_, ny_ = float(o[0]) + dx, float(o[1]) + dy; e.attr('origin')[2] = (nx_, ny_, float(o[2]) + gz(nx_, ny_) - gz(float(o[0]), float(o[1])))
            for f in W.PL.items:
                if f.get('model', '').endswith('/%s.vmdl' % model) and math.hypot(f['c'][0] - o[0], f['c'][1] - o[1]) < 60.0: f['c'] = (f['c'][0] + dx, f['c'][1] + dy)
            print('  open gap: %s moved from (%.0f, %.0f) by (%.0f, %.0f)' % (model, x, y, dx, dy)); break
        else: print('  open gap: no %s at (%.0f, %.0f): look at check_play 1 / 1c there' % (model, x, y))


def base_flags():
    """(playtest 10, skink52: "flags aren't dynamic props, where they could be") a flag pole of each side in its own base: the nearest free level spot to the deploy
    point, out of the walk lanes, the rotor discs and every gun's near field. The entity is mv_entities' (mv_baseflag_t / _ct, no script needed)"""
    W.sites['baseflag'] = {}; m = S.mv('flag_pole'); mo = [(q['pos'], q['yaw']) for q in W.sites['mounts']]; pads = [p for b in (L.firebase(), L.camp()) for p in b['pads']]
    # (playtest 10 review) not under a camouflage net: they are not in the placer's list (reg=False), and the US pole stood right through one
    import vmaplib as VL_
    nets = []
    for e in VL_.new_children:
        ep = e.get('entity_properties') if getattr(e, 'type', None) == 'CMapEntity' else None
        if ep is not None and (ep.get('model') or '').endswith('/camo_net.vmdl'): nets.append((e.get('origin'), math.radians(float((e.get('angles') or (0, 0, 0))[1])), e.get('scales') or (1, 1, 1)))
    lo_, hi_ = W.B(S.mv('camo_net'))
    def under(x, y, pad=34.0):
        for o, a, s in nets:
            dx, dy = x - o[0], y - o[1]; u, v = dx * math.cos(a) + dy * math.sin(a), dy * math.cos(a) - dx * math.sin(a)
            if lo_[0] * s[0] - pad < u < hi_[0] * s[0] + pad and lo_[1] * s[1] - pad < v < hi_[1] * s[1] + pad: return True
        return False
    for tg, b, ring in (('ct', L.firebase(), L.firebase()['rack']), ('t', L.camp(), L.camp()['rack'])):
        best = None; sp = b['spawns']
        for i in range(-22, 23):
            for j in range(-22, 23):
                x, y = ring[0] + 20.0 * i, ring[1] + 20.0 * j; d = math.hypot(x - ring[0], y - ring[1])
                if not 130.0 < d < 440.0 or (best is not None and d >= best[0]): continue
                if any(math.dist((x, y), q) < 70.0 for q in sp) or any(math.dist((x, y), q) < 470.0 for q in pads) or not W.rotor_ok(m, x, y): continue
                if any(math.hypot(x - q[0], y - q[1]) < 420.0 and abs((math.degrees(math.atan2(y - q[1], x - q[0])) - yw + 180.0) % 360.0 - 180.0) < 24.0 for q, yw in mo): continue
                if under(x, y) or float(L.slope(x, y)) > 5.0 or not W.free_solid(x, y, 30.0, h=420.0): continue
                f = dict(c=(x, y), h=(30.0, 30.0), a=0.0, z=(gz(x, y) - 4.0, gz(x, y) + 400.0), model='probe')
                if W.PL.hits(f) is not None or W.hull_hits(x, y, gz(x, y) + 6.0, gz(x, y) + 400.0, r=26.0): continue
                best = (d, x, y)
        if best is None: W.big_skips.append('base flag %s: no free spot within 440 u of the deploy point' % tg); continue
        _, x, y = best; z = gz(x, y); W.sites['baseflag'][tg] = (x, y, z, 24.0); W.PL.add(dict(c=(x, y), h=(24.0, 24.0), a=0.0, z=(z - 6.0, z + 400.0), model=m)); print('  base flag %s at (%.0f, %.0f), %.0f u from the deploy point, %d nets looked at' % (tg, x, y, best[0], len(nets)))


def firebase():
    rng = np.random.RandomState(4101)
    fb = L.firebase(); c = fb['centre']; z = fb['z']; wr = fb['wire_r']
    W.gap_guard = True                  # round 6 F1: the firebase's clutter keeps out of the gaps between two solids (clutter(), CLUTTER_GAP)
    ang = lambda p: math.degrees(math.atan2(p[1] - c[1], p[0] - c[0]))
    # keep-outs first: track, pads, pits, spawns
    W.keep_path(fb['road_in'], 62.0, name='track')
    for p in fb['pads']: W.keep_disc(p[0], p[1], fb['pad_clear'] + 14.0)             # the whole rotor cylinder: nothing optional stands in it
    for p in fb['guns']: W.keep(p[0], p[1], fb['pit_r'] - 12.0, name='pit')
    for p in fb['spawns']: W.keep(p[0], p[1], 26.0, name='spawn')
    W.keep(fb['fuel'][0], fb['fuel'][1], 185.0, name='fuel'); W.keep(fb['tower'][0], fb['tower'][1], 135.0, name='tower')
    rx, ry = fb['rack']
    W.prop('arms_rack_ct', rx, ry, None, 90.0); W.sites['kit']['ct'] = (rx, ry, gz(rx, ry))
    # ---- bunkers on the wall ring; the M2 nests where they have a field of fire (playtest 9b: layout.firebase nests; they stood beside the big bunkers)
    gaps = [(fb['gate_angle'], 6.2, 'gate')] + [(a_, 3.3, 'sally') for a_ in fb['sally']]
    for i, (p, a) in enumerate(zip(fb['bunkers'], fb['bunker_angles'])):
        big = i in fb['m2']
        W.prop('bunker_large' if big else 'bunker_small', p[0], p[1], gz(*p), a)
        gaps.append((a, 8.6 if big else 7.6, 'bunker'))
    for na, nyaw in fb['nests']:
        nx_, ny_ = L.pol(c, wr - 6.0, na)
        gaps.append((na, 3.6, 'nest'))
        g_m = W.mount('m2', 'ct', nx_, ny_, nyaw)
        if FB_SEAT_KEEP:            # round 6 F1 (gen 8: mv_mountseat_1 unreachable): the gunner's spot and its back, kept before any clutter
            sxm, sym = local(nx_, ny_, nyaw, -g_m['seat_back'], 0.0); W.keep(sxm, sym, 48.0, name='walk')
            W.keep(*local(nx_, ny_, nyaw, -g_m['seat_back'] - 70.0, 0.0), 40.0, name='walk')
        for k_ in range(2): W.prop('ammo_can', *L.pol((nx_, ny_), 30.0, nyaw + 150 + 60 * k_), None, rng.uniform(0, 360), check=True)
    # ---- the perimeter: three layers of sandbags with a player clip above, open at the gate and two sally gaps
    gaps.sort()
    def in_gap(th):
        return any(abs((th - a + 180) % 360 - 180) < w for a, w, _ in gaps)
    step = 0.5; th = 0.0; runs = []; cur = None
    while th < 360.0:
        if not in_gap(th):
            if cur is None: cur = [th, th]
            cur[1] = th
        elif cur is not None: runs.append(cur); cur = None
        th += step
    if cur is not None: runs.append(cur)
    nb = 0
    for a0, a1 in runs:
        if a1 - a0 < 5.0: continue
        W.bag_arc(c[0], c[1], wr, a0, a1 + step, layers=3, model='sandbag_wall_128', seed_rng=rng); nb += 1
    # clip: everywhere except the gate and the sally gaps (the nests and bunkers are not ways in)
    # (playtest 10: gone. The bags are a wall a man climbs with a crouched jump; the wire in front of them slows and cuts him: LAYOUT.wire)
    th = 0.0 if INNER_CLIPS else 360.0
    while th < 360.0:
        mid = th + 2.0
        if not any(abs((mid - a + 180) % 360 - 180) < w + 0.4 for a, w, kind in gaps if kind in ('gate', 'sally')):
            p = L.pol(c, wr + 14.0, th); q = L.pol(c, wr + 14.0, th + 4.0)
            TER.clip_slab(p, q, z - 30.0, z + 132.0, W.group, t=8.0)
        th += 4.0
    # (playtest 9b, skink52: "the signs honestly are unnecessary") the claymore and mines signs outside the wall went. Their draws stay, so the
    # base's dressing after them keeps its random sequence
    a = 8.0
    while a < 360.0:
        if not in_gap(a) and rng.uniform() > 0.2: rng.uniform(-10, 18); rng.uniform(-14, 14)
        a += rng.uniform(16.0, 34.0)
    a = rng.uniform(10.0, 30.0)
    while a < 360.0: rng.uniform(-30, 40); rng.uniform(-18, 18); a += rng.uniform(32.0, 62.0)
    # ---- gate: the firebase sign, guard post, sandbag stubs
    ga = fb['gate_angle']
    if SIGN_OFFROAD: fsb_sign_offroad(fb, c, wr, ga)
    else: W.prop('fsb_sign', *L.pol(c, wr + 60.0, ga + 7.2), None, ga)
    # 12 Nov review: the culvert bunker (266 x 201) is dropped: the gate track, the pits and pad 3's rotor cylinder leave no spot for it inside
    # the wall (40-u grid scan); the gate keeps its sandbag stubs and guard post
    for s in (-1, 1):
        p = L.pol(c, wr - 30.0, ga + s * 6.6); q = L.pol(c, wr - 110.0, ga + s * 7.0)
        W.bag_line(p, q, layers=2, cap=False)          # (overhaul 4 fix pass: 38 u, under the jump: no invisible wall over it)
    for kind, a in [('sally', a_) for a_ in fb['sally']]:        # a blast wall inside each sally gap (walk round it)
        da0, da1 = (-6.0, -1.2) if abs(a - 236.0) < 1.0 else (-3.6, 3.6)        # the south-west one stops short of the guard tower
        # gen 10 check (CHECK_spawn S1b): 3 courses (top z 677) let 22 ground cells outside the wire see the CT ring 6 u over the
        # south-west wall (bearing 233); 4 courses (sandbag_w_h4, top z ~696) take S1b 49 / 28 -> 39 / 22 (check_spawn --walls, simulated)
        p = L.pol(c, wr - 80.0, a + da0); q = L.pol(c, wr - 80.0, a + da1); W.bag_line(p, q, layers=4 if abs(a - 236.0) < 1.0 else 3)
    # playtest 9b: a blast wall 90 u behind the two west nests: their horseshoes are 31 u lower than the bag wall they replace, and 20 ground cells
    # outside looked over them at the spawn ring (lines at z ~673; four courses stand to ~696). Walk round it: 60 u free at its north end, 37 at the quad .50's
    W.bag_line(L.pol(c, wr - 150.0, 174.5), L.pol(c, wr - 150.0, 182.5), layers=4)
    # ---- gun pits (overhaul 4, OVERHAUL_4 3): ONE course of sandbags (27 u, under the 54-u jump) with no player clip, so the wall that
    # looks jumpable is; two openings, 60 deg toward the base centre and 40 deg at the back (no pit is a dead end). The ready rack
    # stands INSIDE the pit within 90 u of the breech, on the side away from the sight seat (mv_entities mv_gunseat_ct_<k>, ARTY.SEAT_OFF
    # [-30, 112]); shells and clutter only against the outer face of the wall, never in an opening.
    for k, g in enumerate(fb['guns']):
        ea = math.degrees(math.atan2(c[1] - g[1], c[0] - g[0]))
        W.bag_arc(g[0], g[1], fb['pit_r'], ea + 30.0, ea + 160.0, layers=1, seed_rng=rng, cap=False)
        W.bag_arc(g[0], g[1], fb['pit_r'], ea + 200.0, ea + 330.0, layers=1, seed_rng=rng, cap=False)
        yaw = math.degrees(math.atan2(-g[1], -g[0]))           # laid on the middle of the valley
        W.sites['guns']['ct'].append((g[0], g[1], gz(*g), yaw))
        # the gun's right, beside the breech (the seat is on its left); 150 u out leaves a 50-u lane between the rack and the carriage
        # (scratch check_play: at 105 u the 8-u gap made a pocket a player could not leave without a jump)
        rx, ry = local(g[0], g[1], yaw, -30.0, -150.0)
        W.prop('ammo_rack_105', rx, ry, None, yaw)
        W.sites['racks']['ct'].append((rx, ry, gz(rx, ry)))
        # shells and crates against the outer wall face, away from both openings (outer radius + 40, at the sides)
        for side in (1.0, -1.0):
            sa = ea + 180.0 + side * 70.0
            for j in range(3):
                sx, sy = L.pol(g, fb['pit_r'] + 44.0 + 9.0 * j, sa)
                if float(L.slope(sx, sy)) < 8.0: _kit(W.prop('shell_105', sx, sy, gz(sx, sy) + 3.0, sa + 90.0 + rng.uniform(-4, 4), check=True))
        # overhaul 4 fix pass: the openings stay clear of the camp clutter placed after this (a 19.8-u rucksack stood in pit 2's front gap)
        # (round 6 F1: and of this pit's own clutter: the keeps go first with FB_SEAT_KEEP)
        if FB_SEAT_KEEP: W.keep(*L.pol(g, fb['pit_r'] + 50.0, ea), 70.0, name='walk'); W.keep(*L.pol(g, fb['pit_r'] + 40.0, ea + 180.0), 50.0, name='walk')
        clutter(rng, [('ammo_crate', 2), ('ammo_can', 2), ('jerry_can', 1)], *L.pol(g, fb['pit_r'] + 60.0, ea + 95.0), 10.0, 50.0)
        if not FB_SEAT_KEEP: W.keep(*L.pol(g, fb['pit_r'] + 50.0, ea), 70.0, name='walk'); W.keep(*L.pol(g, fb['pit_r'] + 40.0, ea + 180.0), 50.0, name='walk')
    # ---- FDC bunker, the plotting table in its porch, antennas
    fx, fy = fb['fdc']; fyaw = fb['fdc_yaw']
    W.prop('fdc_bunker', fx, fy, None, fyaw)
    # overhaul 3 fix pass: the table stood across the porch (fyaw + 90: its 96-u length over 71 u between the sandbag walls, legs in the
    # bags, a 34-u slot behind it). Now along the porch, pushed back against the shut CONEX doors (x 43-139, |y| <= 30 inside |y| 35.7):
    # no slot behind it, nothing in the bags; the board is used from the porch front (64 u from its centre, STATION_RADIUS + 20 = 100)
    tx, ty = local(fx, fy, fyaw, 91.0, 0.0)
    W.prop('plot_table', tx, ty, None, fyaw, reg=False)
    W.sites['board']['ct'] = dict(pos=(tx, ty, gz(tx, ty)), yaw=fyaw, seats=[local(fx, fy, fyaw, 215.0 + 44.0 * (j // 3), -60.0 + 60.0 * (j % 3)) for j in range(6)])
    for s_ in W.sites['board']['ct']['seats']: W.keep(s_[0], s_[1], 22.0, name='seat')
    # 12 Nov review: no antenna masts. Their guy anchors span 262 x 227 u and no such spot is left between the rotor cylinders, the pits
    # and the track (scanned on a 40-u grid); the converted comm stations at the TOC and the FDC carry the whip antennas instead
    # ---- ammo point: CONEXes and crate stacks behind a low wall
    ax, ay = fb['ammo']
    W.prop('conex', ax, ay, None, 200.0); W.prop('conex', ax - 1, ay + 107, None, 200.0)     # W4 fix pass: was (+6, +88) yaw 196: the roofs overlapped 401 u2 at one height (z-fight; the box is 98 u long on its model y, props.json lists x / y swapped); now side by side 2 u apart
    for (dx, dy, n) in ((-90, 0, 3), (-92, 46, 2), (-88, 92, 3), (-132, 30, 2)): W.stack('ammo_crate', ax + dx, ay + dy, rng.uniform(-10, 10), n, jitter=rng)     # playtest 1: the last stack 8 u east, against the new battered wall, not in it
    W.bag_line((ax - 176, ay - 90), (ax - 176, ay + 140), layers=2); W.bag_line((ax - 140, ay - 96), (ax + 70, ay - 96), layers=2)      # playtest 1: 4 u east (the new wall is 30 thick at its base): ~8 u clear of the FDC bunker and the crates
    clutter(rng, [('ammo_can', 6), ('jerry_can', 2), ('drum_od', 2), ('ammo_crate', 3)], ax - 80, ay + 40, 30.0, 150.0)
    # ---- pads: PSP planking, the pad sign; helicopters come with the entities
    for k, (p, a) in enumerate(zip(fb['pads'], fb['pad_angles'])):
        W.prop('psp_pad', p[0], p[1], gz(*p) + 0.5, a, scale=fb['pad_scale'], reg=False)
        W.sites['pads']['ct'].append((p[0], p[1], gz(*p) + 2.0))
        W.fit('lz_sign', *L.pol(p, fb['pad_clear'] + 40.0, a + 180.0 + 30.0), a + 90.0, search=120.0, step=30.0)
    # ---- TOC and crew tents, antennas, cots and kit
    tx, ty = fb['toc']
    W.prop('gp_tent', tx, ty, None, fb['toc_yaw'], scale=0.85)        # a smaller GP tent: the full size touched the north-west bunker
    clutter(rng, [('cot', 2), ('rucksack', 3), ('jerry_can', 2), ('ammo_can', 2), ('radio_prc25', 1), ('drum_od', 1)], tx + 130.0, ty, 10.0, 90.0)
    # 12 Nov review: no crew tents besides the TOC: a GP tent needs 422 x 282 u and none is free inside the wire once the three rotor
    # cylinders (r 363 + 14), the gun pits and the track are kept clear (40-u grid scan, every yaw). Cots and kit stand by the TOC instead.
    clutter(rng, [('cot', 3), ('rucksack', 3), ('jerry_can', 1), ('ammo_can', 2)], tx - 140.0, ty - 140.0, 10.0, 110.0)
    # ---- tower with its ladder (the ladder side faces the base centre)
    tx, ty = fb['tower']; ta = ang((tx, ty))
    W.prop('guard_tower', tx, ty, None, ta)
    lx, ly = local(tx, ty, ta, -103.0, 0.0); c_, s_ = rot(ta)
    Rm = np.array([[c_, -s_, 0], [s_, c_, 0], [0, 0, 1.0]])
    vmesh.mesh_node(vmesh.oriented_box_mesh((lx, ly, z + 158.0), (9.0, 15.0, 156.0), Rm, LADDER), W.group, bake=False, shadows=False, visexclude=True)
    W.keep(*local(tx, ty, ta, -140.0, 0.0), 40.0, name='ladder')
    # ---- the quad .50 in its own sandbag ring (the gun part is an entity)
    qx, qy = fb['quad50']; qa = ang((qx, qy))
    f_ = W.PL.footprint(S.mv('quad50_mount'), qx, qy, gz(qx, qy), qa)
    W.prop('quad50_mount', qx, qy, None, qa)
    # pass 2 review: the mount's 24-u base was the step players dropped off into the gaps round the ring (build 4 pockets); the gunner
    # works it from the seat behind, so its top is clipped (from 20 u up; bullets pass)
    W.inner_clip(P.rotate_z(P.box((f_['c'][0] - f_['h'][0], f_['c'][1] - f_['h'][1], gz(qx, qy) + 20.0), (f_['c'][0] + f_['h'][0], f_['c'][1] + f_['h'][1], gz(qx, qy) + 200.0), mat=TER.CLIP), math.degrees(f_['a']), (f_['c'][0], f_['c'][1], 0.0)))
    W.bag_arc(qx, qy, 118.0, qa + 200.0 + 0.0, qa + 520.0, layers=2, seed_rng=rng, cap=False)   # open toward the centre (overhaul 4 fix pass: 38 u, no cap clip)
    # (playtest 10: no clip over the mount any more) two crates of its belts fill the two gaps between it and the bags in which a man could only have jumped about: from a
    # crate's lid (22 u) he steps over the bags (37 u)
    for ca, cr in ((-93.0, 79.0), (-57.0, 84.0)):      # (the second stood in the trailer's corner at -46, 74)
         W.prop('ammo_crate', *L.pol((qx, qy), cr, ca), None, ca + 90.0, reg=False)
    W.sites['mounts'].append(dict(kind='quad50', team='ct', pos=(qx, qy, gz(qx, qy) + 66.0), yaw=qa, seat=local(qx, qy, qa, -150.0, 0.0)))
    W.keep(*local(qx, qy, qa, -150.0, 0.0), 24.0, name='seat')
    # ---- fuel point: two bladders in a sandbag revetment, drums
    ux, uy = fb['fuel']; ua = ang((ux, uy))
    W.prop('fuel_bladder', ux, uy, None, ua + 90.0)
    for (dx, dy) in ((-150, -110), (-160, 20), (-150, 110)):
        W.prop('drum_stack', *local(ux, uy, ua, dx, dy), None, ua + rng.uniform(-30, 30), check=True)
    clutter(rng, [('drum_od', 5), ('drum_rust', 3), ('jerry_can', 4)], *local(ux, uy, ua, -130.0, 0.0), 20.0, 150.0)
    # ---- arms rack (kit station) at the deploy point, water, latrine, odds and ends
    rx, ry = fb['rack']
    W.fit('water_trailer', *L.pol(c, 935.0, 230.0), 135.0, search=300.0, step=30.0, within=(c[0], c[1], wr - 70.0))     # the one free corner (south-west, between pit 3 and pad 1)
    W.fit('latrine', *L.pol(c, 1000.0, 228.0), 48.0, search=120.0, within=(c[0], c[1], wr - 60.0))
    # pass 2 review: the wind sock for the pads, beside the pad cluster but outside every rotor cylinder and off the approach lanes
    pc = (sum(p[0] for p in fb['pads']) / len(fb['pads']), sum(p[1] for p in fb['pads']) / len(fb['pads']))     # (gen 8 / PT9: 2 pads with layout.PT9_PADS)
    ws_ = W.scan('windsock', pc[0], pc[1], 760.0, (200.0,), step=30.0, max_slope=8.0, pad=10.0, ok=lambda x, y: W.rotor_ok(S.mv('windsock'), x, y) and math.hypot(x - c[0], y - c[1]) < wr - 60.0)
    # pass 2 review: the items world review 1 dropped inside the wire, re-tried with a scan of the whole wire disc (30-u grid, four yaws,
    # nearest the base centre first); whatever still finds no spot is listed in big_skips
    inside = lambda x, y: math.hypot(x - c[0], y - c[1]) < wr - 90.0
    yaws4 = tuple(ang((0, 0)) + d_ for d_ in (0.0, 90.0, 45.0, 135.0))
    got_ = {}
    if getattr(L, 'PT9_PADS', False):
        # gen 8 (PT9 J5, J2 review): CT's north pad (81.5 deg) went; its freed ~377-u disc inside the wire gets a crew tent and kit, so CT
        # does not get its own bare patch (T's issue 6). W.fit keeps it out of the two remaining rotor cylinders by itself (prop())
        nx_, ny_ = L.pol(c, 680.0, 81.5)
        q_ = W.fit('gp_tent', nx_, ny_, ang((nx_, ny_)) + 90.0, search=240.0, step=30.0, max_slope=9.0, scale=0.85, pad=12.0, within=(c[0], c[1], wr - 120.0))
        if q_ is not None:
            clutter(np.random.RandomState(4113), [('cot', 3), ('rucksack', 3), ('ammo_can', 2), ('jerry_can', 1)], q_[0], q_[1], 190.0, 260.0)   # own rng: the firebase keeps its sequence
        print('firebase (PT9): crew tent in the freed north pad disc %s' % ('at (%.0f, %.0f)' % q_ if q_ is not None else 'NOT placed'))
    # pass 4 review: the deploy point moved west (layout.firebase), which frees the ground between the FDC, pit 3 and pad 1's cylinder.
    # The culvert bunker and the M113 stand at the gate since pass 3 (placed below), so they are no longer tried inside; the second
    # latrine is tried only away from the wall (pass 2: its roof by the wall was the step onto the wall caps)
    # (build 2: nearest the centre first, it stood against the FDC bunker's back wall; now with a 40-u pad and 450 u out at least)
    inner = lambda x, y: 450.0 < math.hypot(x - c[0], y - c[1]) < wr - 280.0
    # Build 1 of pass 4: the water trailer (first in the scan) took the freed strip by the FDC (190 u wide between the spawn ring and the
    # wind sock: the mast needs 248 with its pad, a crew tent 260), so the latrine goes first and the trailer back to its pass 3 spot
    # gen 11 G2 (CHECK_spawn S1c CT): the mast (guy footprint 262 x 228) stood 341 u from the CT ring and blocked mv_perimeter.ct_net ('no spot
    # (in the way: antenna_mast 1769)'). It stands MAST_RING u or more off the ring now (620 leaves it no spot at all, 440 a net at 0.8), on a finer
    # grid with more yaws; back to the old scan when that finds nothing
    MAST_RING = float(os.environ.get('MV_MAST_RING', '505'))
    got_['antenna_mast'] = W.scan('antenna_mast', c[0], c[1], wr - 90.0, tuple(yaws4[0] + 15.0 * k_ for k_ in range(12)), step=20.0, max_slope=9.0, pad=4.0,
                                  ok=lambda x, y: inside(x, y) and math.hypot(x - rx, y - ry) >= MAST_RING) or W.scan('antenna_mast', c[0], c[1], wr - 90.0, yaws4, step=30.0, max_slope=9.0, pad=10.0, ok=inside)
    for nm_, yw_, kw_, ok_ in (('gp_tent', yaws4, dict(scale=0.85), inside), ('latrine', yaws4, {}, inner),
                               ('water_trailer', yaws4, {}, inside)):
        if nm_ in ('water_trailer', 'latrine') and W.count.get(S.mv(nm_), 0) >= (1 if nm_ == 'water_trailer' else 2): continue
        got_[nm_] = W.scan(nm_, c[0], c[1], wr - 90.0, yw_, step=30.0, max_slope=9.0, pad=40.0 if nm_ == 'latrine' else 10.0, ok=ok_, **kw_)
        if nm_ == 'gp_tent' and got_[nm_] is not None:
            clutter(rng, [('cot', 3), ('rucksack', 2), ('ammo_can', 1)], got_[nm_][0], got_[nm_][1], 10.0, 80.0)
    print('firebase pass 2: wind sock %s; %s' % ('placed' if ws_ else 'NOT placed', ', '.join('%s %s' % (k, 'placed' if v else 'no spot') for k, v in got_.items())))
    for a in (70.0, 118.0, 200.0, 255.0, 345.0):
        clutter(rng, [('drum_od', 1), ('ammo_crate', 1), ('rucksack', 1), ('jerry_can', 1), ('drum_rust', 1)], *L.pol(c, 940.0, a), 10.0, 90.0)
    clutter(rng, [('ammo_crate', 3), ('rucksack', 4), ('ammo_can', 4), ('radio_prc25', 1)], rx, ry, 150.0, 260.0)
    # overhaul 1 (FPS, translucent overdraw): no smoke column from the burn barrel behind the latrine (7 always-on smokestacks -> 3)
    # ---- radios at the TOC and the FDC, vehicles parked beside the track (converted models; skipped when not in the addon)
    tx, ty = fb['toc']
    if M.is_ext(M.static('comm_station')):
        W.park('comm_station', *local(tx, ty, fb['toc_yaw'], 250.0, 70.0), fb['toc_yaw'] + 180.0, search=300.0, step=20.0, max_slope=11.0, within=(c[0], c[1], wr - 80.0))
        W.park('comm_station', *local(fx, fy, fyaw, 60.0, 112.0), fyaw + 90.0, search=300.0, step=20.0, max_slope=11.0, within=(c[0], c[1], wr - 80.0))     # 12 Nov review: the FDC radio did not fit at 160 / 6 deg
    n_v = 0
    # the M113 has no room inside the wire: it stands at the bridge and on the roads
    # 12 Nov review: no jeeps inside the wire either. The only free corner (south-west, between pit 3 and pad 1) holds the water trailer
    # and the latrine; one M151 is parked beside the spur road below the gate (playtest 9b: north of it, out of the west nests' field of fire)
    W.keep_path(L.ROADS[0][1][:3], L.ROADS[0][0] + 6.0, name='road')
    if M.is_ext(M.static('jeep_us') or '') and W.park('jeep_us', 2640.0, -2470.0, 200.0, search=360.0, max_slope=8.0) is not None: n_v += 1
    # weeds along the foot of the wall outside (the wire is never mown), ration boxes and cans in the lee of the bunkers
    for a in np.arange(3.0, 360.0, 5.0):
        if in_gap(a) or rng.uniform() < 0.3: continue
        x, y = L.pol(c, wr + 30.0 + rng.uniform(-4, 14), a); m = (S.WEEDS + S.FERNS[:2])[rng.randint(len(S.WEEDS) + 2)]
        if W.free(x, y, 8.0): W.prop(None, x, y, gz(x, y) - 1.5, rng.uniform(0, 360), stock=m, solid='0', reg=False, scale=rng.uniform(1.0, 1.6))
    # overhaul 4 fix pass: the way into the ammo point's yard is the 36-u corner between its two walls; the bunker clutter (a rucksack
    # since the pit keep-outs moved it) stood in front of it: no clutter there
    yard_mouth = [(fb['ammo'][0] - 170.0, fb['ammo'][1] - 150.0, 110.0)]
    for (p, a) in zip(fb['bunkers'], fb['bunker_angles']):
        clutter(rng, [('ammo_can', 2), ('ammo_crate', 1), ('rucksack', 1), ('jerry_can', 1)], *L.pol(p, 190.0, a + 180.0), 10.0, 70.0, avoid=yard_mouth)
    # pass 2 review: dead-end gaps nobody walks into, only drops into (from the parapet of the south-west bunker, over the drums between
    # the quad .50 ring and pit 2, behind the sally blast wall) are clipped off: check_play's stuck cells of build 3 as column runs, each
    # inset 6 u so the clip never reaches a walkable neighbour. The firebase is laid out from its own RandomState: these stay put while
    # firebase() itself is unchanged; re-derive them (check_play pocket list) after any change here.
    # pass 4 review: re-derived after the deploy point moved (layout.firebase), on build 2 of pass 4 (check_play's stuck cells inside the
    # wire with the old fill taken out of the scene) and joined with the pass 2 cells (build 3: the new cells alone left the pass 2 remnant
    # pockets open again in the south-west yard). New cells: the ammo point's yard behind its crate stacks, the foot of the tower ladder,
    # one cell by pit 3 and two by the east bunker; build 4's three remnant cells (two in the south-west yard, one at the ladder foot)
    POCKET_FILL = [[2880, -3056, 2896, -3040, 620], [2896, -3280, 2912, -3264, 620], [2896, -3056, 2912, -3040, 620], [2912, -3312, 2928, -3264, 620], [2912, -3216, 2928, -3200, 620], [2912, -3040, 2928, -3024, 620], [2928, -3360, 2944, -3264, 620], [2928, -3216, 2944, -3200, 620], [2928, -3040, 2944, -3024, 620], [2944, -3392, 2960, -3264, 620], [2944, -3040, 2960, -3024, 620], [2960, -3408, 2976, -3264, 620], [2960, -3216, 2976, -3200, 620], [2976, -3392, 2992, -3264, 620], [2992, -3376, 3008, -3296, 620], [2992, -3264, 3008, -3248, 620], [2992, -3200, 3008, -3184, 620], [3008, -3376, 3024, -3248, 620], [3024, -3360, 3040, -3232, 620], [3040, -3344, 3056, -3232, 620], [3056, -3344, 3072, -3248, 620], [3056, -3216, 3072, -3184, 620], [3072, -3328, 3088, -3216, 620], [3088, -3632, 3104, -3616, 620], [3088, -3328, 3104, -3216, 620], [3104, -3360, 3120, -3296, 620], [3120, -3376, 3136, -3344, 620], [3136, -3408, 3152, -3376, 620], [3152, -3424, 3168, -3408, 620], [3200, -3552, 3216, -3536, 620], [3600, -3776, 3616, -3744, 620], [3616, -3760, 3632, -3744, 620], [3632, -3760, 3648, -3744, 620], [3664, -3776, 3680, -3760, 620], [3968, -2928, 3984, -2848, 620], [3984, -2928, 4000, -2912, 620], [3984, -2880, 4000, -2848, 620], [4000, -2928, 4016, -2912, 620], [4016, -2928, 4032, -2880, 620], [4016, -2800, 4032, -2784, 620], [4032, -2928, 4048, -2880, 620], [4032, -2800, 4048, -2784, 620], [4048, -2928, 4064, -2880, 620], [4048, -2800, 4064, -2784, 620], [4064, -2928, 4080, -2912, 620], [4096, -3536, 4112, -3520, 620], [4864, -3136, 4880, -3104, 620], [2944, -3216, 2960, -3200, 620], [2976, -3200, 2992, -3184, 620], [3648, -3776, 3664, -3760, 620], [3040, -3232, 3056, -3216, 620], [3056, -3248, 3072, -3232, 620], [3056, -3232, 3072, -3216, 620], [2992, -3296, 3008, -3280, 620], [2992, -3280, 3008, -3264, 620], [3104, -3616, 3120, -3600, 620], [3120, -3600, 3136, -3584, 620], [3504, -3472, 3520, -3456, 620],
                   [3600, -3744, 3616, -3728, 620],      # overhaul 3: a 16-u cell beside pit 2's ring end the cells above missed (check_play 1, no jump out)
                   # overhaul 3 fix pass: pockets the 12-u widening missed and the 4-u player-box flood confirms (check_play 1 precise): the dip
                   # between the FSB sign, the gate's sandbag wall and the wall-cap clip; one cell by the latrine; two by the drums at pit 2
                   [2784, -2720, 2800, -2704, 597], [2784, -2704, 2800, -2688, 597], [3072, -3616, 3088, -3600, 620],
                   [3616, -3792, 3632, -3776, 620], [3632, -3792, 3648, -3776, 620]]
    # playtest 1: the new full-height sandbag walls (thicker, battered) left 4 small pockets by the quad .50's ammo stack, its drum, the
    # latrine and pit 2's ring end (check_play pocket_list cells, build 1); their cells are filled too
    for (x0_, y0_, x1_, y1_, z_) in POCKET_FILL:
        # overhaul 4 fix pass: not the cells round the new gun pits (pit 2's ring end of overhaul 3 is gone): there they were 4-u invisible
        # posts 55-90 u outside the pit wall, on the landing of a jump over it (tools/pit_jump_probe.py)
        if any(math.hypot((x0_ + x1_) / 2.0 - g[0], (y0_ + y1_) / 2.0 - g[1]) < 380.0 for g in fb['guns']): continue      # (playtest 10: with the caps gone none of them traps anybody but two, free_traps())
        W.inner_clip(P.box((x0_ + 6.0, y0_ + 6.0, z_ - 6.0), (x1_ - 6.0, y1_ - 6.0, z_ + 200.0), mat=TER.CLIP))
    # pass 3 review: the gate. Two of the items the wire has no room for stand outside it, on the flat apron south of the road where it
    # leaves the gate (the plateau runs 110-240 u past the wire there, z 620): the culvert bunker as the gate's guard bunker and the
    # M113 parked beside the road. Both stay south of the road: the routes out of the gate (check_play 1b) turn north-west. Placed last,
    # so nothing above (the firebase's RandomState, the POCKET_FILL cells) moves.
    def apron(x, y, lo=10.0, hi=48.0):
        r_ = math.hypot(x - c[0], y - c[1]); da_ = (ang((x, y)) - ga + 180.0) % 360.0 - 180.0
        return 1140.0 <= r_ <= 1330.0 and lo <= da_ <= hi
    gate_ = {}
    # (playtest 9b: the culvert bunker had found no spot in gen 11; with the signs and the M113 out of the way it did, right in front of the two west
    # nests' guns and across the wire: it stays out)
    if M.is_ext(M.static('apc') or ''):
        # (playtest 9b: further out, 1330-1470: it stood in the wire's band and the wire was left out round it)
        far_ = lambda x, y: max(relief(M.static('apc'), x, y, ga), relief(M.static('apc'), x, y, ga + 90.0)) < 12.0 and 1330.0 <= math.hypot(x - c[0], y - c[1]) <= 1470.0 and 14.0 <= (ang((x, y)) - ga + 180.0) % 360.0 - 180.0 <= 48.0
        gate_['m113'] = W.scan(None, *L.pol(c, 1370.0, ga + 34.0), 320.0, (ga, ga + 180.0, ga + 90.0), stock=M.static('apc'), step=20.0, max_slope=8.0, pad=40.0, ok=far_)
        if not gate_['m113']:          # (playtest 9 integration) no level ground there: on the flat south-west of the wire, 70-80 deg round from the gate, clear of the guns' fields
            sw_ = lambda x, y: relief(M.static('apc'), x, y, ga) < 9.0 and 1315.0 <= math.hypot(x - c[0], y - c[1]) <= 1470.0
            gate_['m113'] = W.scan(None, *L.pol(c, 1350.0, ga + 75.0), 220.0, (ga, ga + 180.0), stock=M.static('apc'), step=20.0, max_slope=8.0, pad=40.0, ok=sw_)
        if gate_['m113']:          # build 1 of pass 3: its roof was a stuck pocket (nobody climbs the APC): a clip over its footprint
            # overhaul 2 (check_play 12): from the ground up the clip was a wall 2 u outside the APC's bounds, 41 u off its sloped glacis;
            # a roof cap now (from 12 u under its top: nobody stands on it, the hull handles the sides)
            q_ = gate_['m113']; fq_ = W.PL.footprint(M.static('apc'), q_[0], q_[1], gz(q_[0], q_[1]), q_[2])
            W.clip_footprint(fq_, h=150.0, z_from=max(40.0, fq_['z'][1] - fq_['z'][0] - 12.0))
    print('firebase gate (pass 3): %s' % ', '.join('%s %s' % (k, 'placed' if v else 'no spot') for k, v in gate_.items()))
    # (overhaul 4 fix pass: the firebase seed is set on the open ground south-west of the centre, where stand() used to put it: the
    # centre itself is the ammo point's clipped-off yard (POCKET_FILL), and once nothing stood on it the seed landed there, off the nav)
    W.sites['seeds'] += [(c[0] - 100.0, c[1] - 80.0), fb['rack']]
    G.lmres_box((c[0] - 200, c[1] - 200, z, c[0] + 200, c[1] + 200, z + 160), W.group)
    W.gap_guard = False
    print('firebase: %d wall runs, %d mounts, %d parked vehicles' % (nb, len(W.sites['mounts']), n_v))


# ================================================================ T camp
def cmd_post(cp):
    """gen 8 (PT9 issue 6, job J5): the T command post and munitions reserve on the old west pad's cleared rotor disc, from the plan in
    layout.camp()['cmd'] (J2's review layout, checked with real bounds by scratch J2_review/cmd_eval.py): the command hut with a plot table
    inside, the map table in front under a camo net, an L blast wall (two sandbag_wall_128 legs, two courses), radio, mast, a signals
    hooch, the POL point, three bermed munition bays (mouths toward the hut) under a second net. Every item is recorded (bay 3 and the
    bay net reach past keep_r 560). Own rng stream: the camp's dressing keeps its random sequence. Not seen in game."""
    rng = np.random.RandomState(4111)
    cm = cp['cmd']; w = L.cmd_world(cm); face = cm['face']; yw = w.get('yaw', {}); sc = w.get('net_scale', {})
    got = {}
    hx, hy = w['hut']; hyaw = yw.get('hut', face)
    got['hut'] = W.prop('camp_hut', hx, hy, None, hyaw, check=True, pad=4.0)
    if got['hut'] is not None:
        W.prop('plot_table_t', *local(hx, hy, hyaw, -40.0, 0.0), None, hyaw + 90.0, reg=False)
        W.keep(*local(hx, hy, hyaw, 190.0, 0.0), 32.0, name='walk')                      # the 64-u lane in front of the hut's open front
    tx, ty = w['table']
    got['table'] = W.prop('plot_table_t', tx, ty, None, yw.get('table', face), check=True, pad=2.0)
    for (bx, by, byaw) in w.get('blast_legs', []):
        got.setdefault('blast', 0); got['blast'] += W.stack('sandbag_wall_128', bx, by, byaw, 2, check=True)
    mx, my = w['mast']
    got['mast'] = W.prop('antenna_mast', mx, my, None, yw.get('mast', face), check=True, pad=4.0)
    rx, ry = w['radio']
    if M.is_ext(M.static('comm_station')): got['radio'] = W.park('comm_station', rx, ry, yw.get('radio', face) + 180.0, search=80.0, step=20.0, max_slope=11.0)
    else: got['radio'] = W.prop('radio_prc25', rx, ry, None, yw.get('radio', face), check=True, pad=2.0)
    ox, oy = w['hooch']; oyaw = yw.get('hooch', face)
    got['hooch'] = W.prop('hooch_c', ox, oy, None, oyaw, fit='min', check=True, pad=4.0)
    if got['hooch'] is not None: clutter(rng, [('cot', 2), ('rucksack', 2), ('radio_prc25', 1)], *local(ox, oy, oyaw, 200.0, 0.0), 10.0, 50.0)
    px, py = w['pol']; pyaw = yw.get('pol', face)                                          # POL point: drum stacks, loose drums and cans (no tarp model)
    got['pol'] = 0
    if os.environ.get('MV_CMD_POL2', '1') != '0':
        # round 6 F1 (gen 8: 'pol 1'): each stack tries a few spots round the POL point until two stand (the plan's two first)
        for dx, dys in ((-38.0, (0.0, 30.0, -30.0, 60.0, -60.0)), (38.0, (0.0, 30.0, -30.0, 60.0, -60.0)), (-96.0, (0.0, 40.0, -40.0)), (96.0, (0.0, 40.0, -40.0)),
                        (-38.0, (95.0, -95.0, 125.0, -125.0)), (-150.0, (0.0, 50.0, -50.0, 100.0, -100.0))):
            if got['pol'] >= 2: break
            yw_ = pyaw + rng.uniform(-8, 8)
            for dy in dys:
                if W.prop('drum_stack', *local(px, py, pyaw, dx, dy), None, yw_, check=True, pad=2.0) is not None: got['pol'] += 1; break
    else:
        for dx in (-38.0, 38.0):
            if W.prop('drum_stack', *local(px, py, pyaw, dx, 0.0), None, pyaw + rng.uniform(-8, 8), check=True, pad=2.0) is not None: got['pol'] += 1
    clutter(rng, [('drum_od', 2), ('drum_rust', 1), ('jerry_can', 3)], px, py, 70.0, 110.0)
    got['bays'] = 0
    case = M.static('ammo_case_nva')
    for (bx, by) in w['bays']:
        ea = math.degrees(math.atan2(hy - by, hx - bx))                                   # the mouth faces the hut
        import mv_spoil; mv_spoil.bay(W, len(W.berms), (bx, by), cm['bay_r'], ea, cm['bay_berm_h'])      # playtest 9b: was a perfect ring of earth
        W.stack('rocket_crate', *local(bx, by, ea, -30.0, -18.0), ea + 90.0, 3, check=False)
        rng.uniform(-6, 6)      # (map join) the draw of a second stack that stood half inside the first: two 86-u crates do not fit end to end in the bay
        if case is not None:
            lo_, hi_ = W.B(case)
            for q in range(2): W.prop(None, *local(bx, by, ea, 18.0, -30.0), gz(*local(bx, by, ea, 18.0, -30.0)) + q * (hi_[2] - 0.5), ea + rng.uniform(-5, 5), stock=case, tag='stack' if q else None)
        W.keep(bx, by, cm['bay_r'] + 30.0, name='pit'); got['bays'] += 1
    for nm in ('net_hut', 'net_bays'):                                                    # the nets last: nothing taller stands under them (plan check)
        nx, ny = w[nm]
        got[nm] = W.prop('camo_net', nx, ny, None, yw.get(nm, face), scale=sc.get(nm, 1.0), reg=False)
    print('camp (PT9): command post %s' % ', '.join('%s %s' % (k, v if isinstance(v, int) else ('ok' if v is not None else 'NOT placed')) for k, v in got.items()))


POTS3 = os.environ.get('MV_VILLAGE_POTS3', '1') != '0'      # round 6 F1: up to 3 pots a stall (pots before the baskets, 16 tries)
POTS = [('models/ar_shoots/shoots_pottery_02.vmdl', 1.3), ('models/props/de_dust/hr_dust/dust_pottery/dust_pottery_01.vmdl', 1.15),
        ('models/props/de_dust/hr_dust/dust_pottery/dust_pottery_04.vmdl', 1.0)]     # PT9 9b (J3): Valve pottery (mv_stock bounds)


def pot_stock(rng, cx, cy, r0, r1, n, tries=6):
    """gen 8 (PT9 9b-C): Valve pottery clutter round a point (stock models at J3's scales; W.prop, since mv_stock.mv() cannot scale)"""
    k = 0
    if CLUTTER_POS: rng = spot_rng('pots', cx, cy, r0, r1, n)
    for _ in range(n):
        m, s_ = POTS[rng.randint(len(POTS))]
        for _t in range(tries):
            a = rng.uniform(0, 2 * math.pi); r = rng.uniform(r0, r1); x, y = cx + r * math.cos(a), cy + r * math.sin(a)
            if float(L.slope(x, y)) > 14.0 or (W.berm_avoid and W.in_berm(x, y)): continue
            if W.prop(None, x, y, None, rng.uniform(0, 360), stock=m, scale=s_ * rng.uniform(0.92, 1.08), check=True, pad=3.0) is not None: k += 1; break
    return k


def _pad_pile_spot(cp, p, rr, hip):
    """(gen 9 review, PLAN_SPAWN L1) the centre of a T pad's drums / cans pile (clutter r 10..80). Tries the pad_yaw spot (120 fwd,
    rr + 170 to the side), then the gen 8 one (frame yaw 0), then a ring 600-720 u round the pad; takes the first on the pad's outer
    side (farther from the camp centre than the pad: the pads stand outside the T wall) and clear of the planned T wall (200) and its
    gates (300), the roads (170), the AA / rocket pits (250), the tunnel portals (200), the rotor cylinder (rr + 154), the parked tail
    rotor (250) and the foot line (200), on ground that is mostly under 16 deg. At yaw 180 the first spot is pad 1's palisade by AA
    pit 2 / pad 2's plateau slope; the gen 8 spot keeps pad 1's pile but puts pad 2's in gate G-A's mouth. None clear: the first.
    MV_CAMP_PAD_PILE_SEARCH=0: the plain pad_yaw spot"""
    yaw = cp['pad_yaw']
    cands = [local(p[0], p[1], yaw, 120.0, rr + 170.0), local(p[0], p[1], 0.0, 120.0, rr + 170.0)]
    if os.environ.get('MV_CAMP_PAD_PILE_SEARCH', '1') == '0': return cands[0]
    cands += [(p[0] + r_ * math.cos(math.radians(t_)), p[1] + r_ * math.sin(math.radians(t_))) for r_ in (600.0, 640.0, 680.0, 720.0) for t_ in range(0, 360, 10)]
    wall, gates = [], []
    try:
        import layout_perim as LP_
        if LP_.ON:
            pl_ = LP_.t_plan(); wall = [q for r_ in pl_['run_pts'] for q in r_]; gates = [g['p'] for g in pl_['gates']]
    except ImportError:
        pass
    wall = np.array(wall, float).reshape(-1, 2)
    segs = [(np.array(a_, float), np.array(b_, float)) for r_ in L.ROADS for a_, b_ in zip(r_[1][:-1], r_[1][1:])]
    def road_d(s):
        s = np.array(s, float); best = 1e18
        for a_, b_ in segs:
            e = b_ - a_; t = float(np.clip(np.dot(s - a_, e) / max(float(np.dot(e, e)), 1e-9), 0.0, 1.0)); best = min(best, float(np.linalg.norm(s - a_ - t * e)))
        return best
    pits = list(cp['aa']) + list(cp['rockets'])
    th_ = hip.get('tail_hub'); tail = local(p[0], p[1], yaw, th_[0], th_[1]) if th_ else None
    c = cp['centre']; rp = math.dist(c, p)
    ang = np.radians(np.arange(0.0, 360.0, 30.0))
    for s in cands:
        if math.dist(c, s) < rp or math.dist(s, p) < rr + 154.0: continue
        if len(wall) and float(np.min(np.hypot(wall[:, 0] - s[0], wall[:, 1] - s[1]))) < 200.0: continue
        if any(math.dist(s, g) < 300.0 for g in gates) or any(math.dist(s, q) < 250.0 for q in pits): continue
        if any(math.dist(s, q) < 200.0 for q in L.TUNNEL_PORTALS) or (tail is not None and math.dist(s, tail) < 250.0): continue
        if float(L.foot_dist(s[0], s[1])) > -200.0 or road_d(s) < 170.0: continue
        xs = np.concatenate([[s[0]]] + [s[0] + rad * np.cos(ang) for rad in (40.0, 80.0)]); ys = np.concatenate([[s[1]]] + [s[1] + rad * np.sin(ang) for rad in (40.0, 80.0)])
        if float(np.mean(np.asarray(L.slope(xs, ys)) > 16.0)) > 0.25: continue
        return s
    return cands[0]


def zpu4_stand(cp):
    """playtest 9b: the PAVN anti-air gun (layout.camp zpu4), the US quad .50's counterpart: a mount of kind 'zpu4' when mv_models.GUNS has it and
    its models are built, else the one-piece ZPU-4 as dressing. No ring: shallow spoil on the valley side, open all round to walk. The mount itself
    joins W.sites['mounts'] last (mirror_guns), so mv_mount_1..10 keep their numbers"""
    x, y = cp['zpu4']; yaw = cp['zpu4_yaw']; W.zpu4 = None
    g = M.GUNS.get('zpu4'); ok = False
    if g is not None:
        try: v = M.pick('zpu4'); ok = all(M.have(v[q]) for q in ('stand', 'gun'))
        except KeyError: ok = False
    if ok:
        n = len(W.sites['mounts']); W.mount('zpu4', 't', x, y, yaw, cover=False); W.zpu4 = W.sites['mounts'].pop(n)
    else:
        print('camp: WARNING no zpu4 models yet (mv_models.GUNS / out/addon): the ZPU-4 stands as dressing, no gun to man')
        W.prop(None, x, y, None, yaw, stock=M.static('zpu4'))
    import mv_spoil; mv_spoil.aa_stand(W, (x, y), yaw)


def camp():
    rng = np.random.RandomState(4102)
    W.berm_avoid = True                 # overhaul 3: the camp's dressing keeps off its pit berms (camp only, so no other place reshuffles)
    cp = L.camp(); c = cp['centre']; z = cp['z']
    road = L.ROADS[1][1]
    W.keep_path([road[-2], road[-1]], 66.0, name='road')
    for p in cp['spawns']: W.keep(p[0], p[1], 26.0, name='spawn')
    rx, ry = cp['rack']
    W.prop('arms_rack_t', rx, ry, None, 0.0); W.sites['kit']['t'] = (rx, ry, gz(rx, ry))
    # ---- helicopter stands: bare swept earth (no net over a pad: nothing may stand under the rotor disc), drums and cans beside them
    hip = M.pick('hip', place=True); rr = hip['rotor_r']; hlen = hip['length']
    for k, p in enumerate(cp['pads']):
        W.sites['pads']['t'].append((p[0], p[1], gz(*p) + 1.0))
        # gen 8 (PT9 issue 5, J2): the lime-wash H and stone ring (helipad_t, flat, non-solid; its origin on the ground, stones sunk)
        if getattr(L, 'PT9_PADS', False): W.prop('helipad_t', p[0], p[1], gz(*p) + 0.25, cp['pad_yaw'], reg=False, solid='0')
        for dx in np.arange(-hlen * 0.7 + 60.0, hlen * 0.3 + 1.0, 110.0): W.keep(*local(p[0], p[1], cp['pad_yaw'], dx, 0.0), 120.0, name='pad')
        hx, hy = local(p[0], p[1], cp['pad_yaw'], hip['hub'][0], hip['hub'][1])
        W.keep_disc(hx, hy, rr + 74.0)                                                # the whole rotor cylinder (rotor radius + 60): nothing optional stands in it
        # (gen 9, PLAN_SPAWN L1 follow-up; gen 9 review) pad_yaw 180 swings this pile to the pad's other side (pad 1's into the palisade
        # by AA pit 2, pad 2's down the plateau slope), and the gen 8 spot puts pad 2's in gate G-A's mouth: _pad_pile_spot takes the
        # first clear one (MV_CAMP_PAD_PILE_SEARCH=0: the plain pad_yaw spot)
        clutter(rng, [('drum_rust', 2), ('jerry_can', 2), ('rocket_crate', 1)], *_pad_pile_spot(cp, p, rr, hip), 10.0, 80.0)
    # ---- keep-outs of everything fixed first (pits, AA pits, the trail south), then the FDC hut, so optional dressing sees them all
    W.keep_path(L.ROADS[6][1][:2], 44.0, name='road')
    for g in cp['rockets']: W.keep(g[0], g[1], cp['pit_r'] + 30.0, name='pit')
    for a, ay_ in zip(cp['aa'], cp['aa_yaw']):
        W.keep(a[0], a[1], 60.0, name='pit'); W.keep(*local(a[0], a[1], ay_, -86.0, 0.0), 48.0, name='walk'); W.keep(*local(a[0], a[1], ay_, -160.0, 0.0), 40.0, name='walk')
    if cp.get('zpu4'): W.keep(*cp['zpu4'], 150.0, name='pit')
    fx, fy = cp['fdc']; fyaw = cp['fdc_yaw']
    W.prop('camp_hut', fx, fy, None, fyaw)
    tx, ty = local(fx, fy, fyaw, -40.0, 0.0)
    W.prop('plot_table_t', tx, ty, None, fyaw + 90.0, reg=False)
    W.sites['board']['t'] = dict(pos=(tx, ty, gz(tx, ty)), yaw=fyaw, seats=[local(fx, fy, fyaw, 196.0 + 46.0 * (j // 4), -90.0 + 60.0 * (j % 4)) for j in range(8)])
    for s_ in W.sites['board']['t']['seats']: W.keep(s_[0], s_[1], 22.0, name='seat')
    # ---- gen 8 (PT9 issue 6): the command post on the old west pad's disc, then the T wind sock (both before the optional dressing)
    if cp.get('cmd'): cmd_post(cp)
    if getattr(L, 'PT9_PADS', False):
        pc_ = (sum(p[0] for p in cp['pads']) / len(cp['pads']), sum(p[1] for p in cp['pads']) / len(cp['pads']))
        # gen 11 G2: 80 u off the planned palisade (its pole stood 33 u from the posts, in the inner revetment, the sock through the culms) and
        # clear of the spawn screen; a finer grid and more yaws, back to the old scan when that finds nothing
        try: import layout_perim as LPw; _pw = [q for r_ in LPw.t_plan()['run_pts'] for q in r_] if LPw.ON else []
        except ImportError: _pw = []
        sock_ = lambda x, y: W.rotor_ok(S.mv('windsock_t'), x, y) and math.hypot(x - c[0], y - c[1]) < L.T_PLATEAU_R - 120.0
        ws_t = W.scan('windsock_t', pc_[0], pc_[1], 760.0, (200.0, 110.0, 155.0, 245.0), step=20.0, max_slope=8.0, pad=4.0,
                      ok=lambda x, y: math.hypot(x - rx, y - ry) > 420.0 and all(math.hypot(x - q[0], y - q[1]) >= 80.0 for q in _pw) and sock_(x, y)) or             W.scan('windsock_t', pc_[0], pc_[1], 760.0, (200.0,), step=30.0, max_slope=8.0, pad=10.0, ok=sock_)
        print('camp (PT9): wind sock %s' % ('at (%.0f, %.0f)' % ws_t[:2] if ws_t else 'NOT placed'))
    # ---- rocket pits (overhaul 4, OVERHAUL_4 3): a 26-u earth berm with no player clip (under the jump, and its sloped face walks), open
    # 64 deg toward the camp centre and 40 deg at the back; the rocket crates (ready rack) inside the pit, away from the sight seat
    # (mv_gunseat_t_<k>, ARTY.SEAT_OFF [-88, 4]) (nothing outside the berm: the walkway and the pad cylinder stay clear)
    for k, g in enumerate(cp['rockets']):
        ea = math.degrees(math.atan2(c[1] - g[1], c[0] - g[0])); yaw = math.degrees(math.atan2(-g[1], -g[0]))
        # playtest 9b (skink52: "the mortar mounds are still unnaturally geometric"): no ring any more. What a crew leaves that has dug in for
        # weeks: uneven heaps of spoil in front and at one side (mv_spoil.py), the gun open at the back and between them
        import mv_spoil; mv_spoil.launcher_pit(W, k, g, yaw, ea)
        W.sites['guns']['t'].append((g[0], g[1], gz(*g), yaw))
        # (overhaul 4 integration) gun-local (0, -58), turned 180 deg: the crates' far side 6 u clear of the launcher's bounds (y -37..69,
        # x +-60) and their corners inside the berm toe (r 98 < 103); at (-35, -60) they stood 8 u into the launcher (check_world 3)
        rx, ry = local(g[0], g[1], yaw, 0.0, -58.0)
        W.stack('rocket_crate', rx, ry, yaw + 180.0, 2, check=False)
        W.sites['racks']['t'].append((rx, ry, gz(rx, ry)))
        rng.uniform(40, 80)                                     # (the spare crate outside went: it stood in pad t_1's rotor cylinder; the draw keeps the sequence)
    for _ in range(4 - len(cp['rockets'])): rng.uniform(40, 80)   # (four pits drew four times: the camp's dressing after this keeps its old random sequence)
    # ---- the DShKs at their firing ports in the palisade (playtest 9b: mv_perimeter.t_ports builds the port), and the ZPU-4's stand
    for a, ay_ in zip(cp['aa'], cp['aa_yaw']): W.mount('dshk', 't', a[0], a[1], ay_, cover=False)
    if cp.get('zpu4'): zpu4_stand(cp)
    # ---- hooches on the north-west side
    nh = 0
    for k, (hx, hy, hyaw) in enumerate(cp['hooches']):
        nm = ('hooch_a', 'hooch_c', 'hooch_b')[k % 3]
        if W.prop(nm, hx, hy, None, hyaw, fit='min', check=True, pad=4.0) is None: continue
        nh += 1
        dx, dy = local(hx, hy, hyaw, 225.0, 0.0)
        clutter(rng, [('rice_basket', 2), ('water_jar', 1), ('rucksack', 1), ('ammo_crate', 1)], dx, dy, 10.0, 80.0)
    # more huts under the trees on the north side wherever one fits, a fenced garden plot and a cook corner beside every hut
    for (dx_, dy_, hyaw) in ((-330.0, 1010.0, -80.0), (420.0, 880.0, -120.0), (-1010.0, 560.0, 20.0), (640.0, 1010.0, -100.0)):
        if nh >= 8: break
        q = W.fit(('hooch_b', 'hooch_a', 'hooch_c')[nh % 3], c[0] + dx_, c[1] + dy_, hyaw, search=160.0, max_slope=12.0, fit='min', pad=8.0, within=(c[0], c[1], L.T_PLATEAU_R - 60.0))
        if q is None: continue
        nh += 1
        clutter(rng, [('rice_basket', 2), ('water_jar', 1), ('rucksack', 1)], *local(q[0], q[1], hyaw, 225.0, 0.0), 10.0, 80.0)
    for k, (hx, hy, hyaw) in enumerate(cp['hooches']):
        gx_, gy_ = local(hx, hy, hyaw, -40.0, 250.0 if k % 2 else -250.0)
        for (ox, oy, fyaw) in ((-70, 0, 90.0), (70, 0, 90.0), (0, 64, 0.0)):
            fx_, fy_ = local(gx_, gy_, hyaw, ox, oy)
            W.prop('bamboo_fence', fx_, fy_, None, hyaw + fyaw, fit='min', check=True, pad=3.0)
        for _ in range(4):
            px_, py_ = local(gx_, gy_, hyaw, rng.uniform(-50, 50), rng.uniform(-40, 40)); m = (S.TARO + S.TROPICAL_S)[rng.randint(len(S.TARO) + len(S.TROPICAL_S))]
            # (overhaul 4 integration: recorded, so the camp clutter placed after the gardens keeps off the plants; a rice basket stood on
            # one, check_play 6 "dressing inside a solid" at (-4207, 3560))
            if W.free(px_, py_, 10.0): W.prop(None, px_, py_, gz(px_, py_) - 1.0, rng.uniform(0, 360), stock=m, solid='0', reg=True, scale=rng.uniform(0.5, 0.8))
        clutter(rng, [('drying_rack', 1), ('fish_trap', 1), ('haystack', 1)], *local(hx, hy, hyaw, -230.0, 0.0), 10.0, 70.0, face=hyaw)
    # (gen 10, gen 9 check_play 6) AA pit 2 stands 192 u inside the palisade (layout_perim T line), and its ring put an ammo_crate 60 % into
    # the berm at (-2988, 2243): the ring keeps AA_RING_WALL u off the planned run points (16 u apart) within 330 u of the pit (the berm's
    # inner toe is ~50 u in from the posts: crest 40 / 2 + foot 30). clutter() draws from spot_rng, whose key leaves `avoid` out, so the
    # other pits' clutter stays put. 90 u (first try, harness run 1) left pit 2 with no ring at all: its far side is taken, every gen 9
    # ring item stood 26-88 u from the posts. MV_AA_RING_PERIM=0: as gen 9
    AA_RING_WALL = float(os.environ.get('MV_AA_RING_WALL', '60'))
    _aw = []
    if os.environ.get('MV_AA_RING_PERIM', '1') != '0':
        try:
            import layout_perim as LP_
            if LP_.ON: _aw = [q for r_ in LP_.t_plan()['run_pts'] for q in r_]
        except ImportError:
            pass
    # (playtest 10 review) the guns stand 22 u nearer to their ports now: nothing of theirs outside the palisade either (two cans lay on the open ground before the east port)
    _out = lambda a: [(q[0] + (q[0] - a[0]) * k_, q[1] + (q[1] - a[1]) * k_, 60.0) for q in _aw if math.hypot(q[0] - a[0], q[1] - a[1]) < 230.0 for k_ in (0.35, 0.8, 1.3)]
    for a in cp['aa']: clutter(rng, [('ammo_can', 2), ('ammo_crate', 1)], a[0], a[1], 172.0, 205.0,     # overhaul 3: a little further off the AA berm (foot at 136 u)
                               avoid=[(q[0], q[1], AA_RING_WALL) for q in _aw if math.hypot(q[0] - a[0], q[1] - a[1]) < 330.0] + _out(a))
    # ---- ammo point: rocket crates, PAVN ammunition cases; the radio by the FDC hut; cook fires; parked vehicles
    ax, ay = cp['ammo']
    # gen 10 (TRIAGE B3 #17): the point moved north of the lane 1 strip (layout.camp), into a gap between rocket pits 2 / 3 and the
    # north hooch, so the dump is laid out 0.7x and mirrored north-south (its open cases away from the hooch). The same draws in the same
    # order. MV_T_AMMO_V10=0: the gen 9 layout (as layout.camp's own switch)
    AK_ = (0.7, -0.7) if os.environ.get('MV_T_AMMO_V10', '1') != '0' else (1.0, 1.0)
    for (dx, dy, n) in ((0, 0, 3), (60, -30, 2), (-50, 40, 2)): W.stack('rocket_crate', ax + dx * AK_[0], ay + dy * AK_[1], rng.uniform(0, 180), n, jitter=rng)
    # overhaul 4 (track A): the fourth stack (20, 70) went. It used to be blocked by the old rocket pits' dressing; with those gone it stood
    # and closed a stuck pocket among the ammo cases and baskets (check_play on the scratch build, (-4160, 2920)). Its two draws are kept.
    rng.uniform(0, 180); rng.uniform(-6, 6)
    case = M.static('ammo_case_nva')
    for (dx, dy, n) in ((-120, -60, 3), (-150, 20, 2), (110, 60, 2), (130, -80, 3)):
        lo_, hi_ = W.B(case); yw = rng.uniform(0, 180); dx, dy = dx * AK_[0], dy * AK_[1]
        for q in range(n):
            if W.prop(None, ax + dx, ay + dy, gz(ax + dx, ay + dy) + q * (hi_[2] - 0.5), yw + rng.uniform(-5, 5), stock=case, check=q == 0, pad=1.0,
                      tag='stack' if q else None) is None: break
    W.sprop('ammo_case_nva_open', ax + 40.0 * AK_[0], ay - 110.0 * AK_[1], None, rng.uniform(0, 360), check=True, pad=2.0)
    W.sprop('ammo_case_nva_open', ax - 60.0 * AK_[0], ay + 120.0 * AK_[1], None, rng.uniform(0, 360), check=True, pad=2.0)
    if M.is_ext(M.static('comm_station')): W.park('comm_station', *local(fx, fy, fyaw, 30.0, 150.0), fyaw + 180.0, search=300.0, step=20.0, max_slope=11.0)
    clutter(rng, [('ammo_crate', 3), ('ammo_can', 3), ('rice_basket', 2)], ax, ay, 60.0 * AK_[0], 190.0 * AK_[0])
    for (x, y) in cp['fires']:
        if W.prop('cook_fire', x, y, None, rng.uniform(0, 360), check=True, pad=6.0) is None: continue
        W.particle(x, y, gz(x, y) + 10.0, FIRE); W.sites['fires'].append((x, y, gz(x, y) + 10.0))
        clutter(rng, [('rice_basket', 2), ('water_jar', 2), ('log_fallen', 1)], x, y, 60.0, 130.0)
    n_v = 0
    # overhaul 4 fix pass: the parked vehicles keep 64 u clear of the rocket pits' berm toe (r pit_r + 54); the BM21 stood 9 u past pit 2's
    for g in cp['rockets']: W.keep_disc(g[0], g[1], cp['pit_r'] + 118.0, name='pit')
    # playtest 9b: and out of the ground between gate G-A and the spawn screen, where launcher 1 stood (a jeep took it and kept two pieces of the screen out)
    W.keep_disc(c[0] - 120.0, c[1] - 330.0, cp['pit_r'] + 118.0, name='pit')
    for nm, dx, dy, yw in (('bm21', 760.0, 60.0, 187.0), ('truck_nva', 900.0, -230.0, 172.0), ('jeep_nva', -560.0, 60.0, 20.0), ('jeep_nva', 260.0, -140.0, 172.0)):      # (playtest 9b: the parked ZPU-4 is a gun now: zpu4_stand)
        if M.is_ext(M.static(nm) or '') and W.park(nm, c[0] + dx, c[1] + dy, yw, search=700.0, within=(c[0], c[1], L.T_PLATEAU_R - 220.0)) is not None: n_v += 1
    for (dx, dy, yaw) in ((170, 70, 80.0), (-620, 300, 20.0), (780, 70, 170.0)):
        W.prop('propaganda_board', c[0] + dx, c[1] + dy, None, yaw, check=True, pad=4.0, fit='min')       # (overhaul 5 Q1: one leg hung 18 u on the slope)
    for a in (100.0, 200.0, 260.0, 330.0):
        clutter(rng, [('drum_rust', 1), ('rocket_crate', 1), ('rucksack', 2), ('rice_basket', 1)], *L.pol(c, 520.0, a), 20.0, 120.0)
    for a in (20.0, 65.0, 140.0, 180.0, 230.0, 295.0):                # the lived-in look: more of everything between the pits
        clutter(rng, [('rice_basket', 2), ('water_jar', 1), ('rucksack', 2), ('ammo_can', 2), ('cot', 1), ('log_fallen', 1), ('jerry_can', 1)], *L.pol(c, rng.uniform(250.0, 760.0), a), 20.0, 130.0)
    if cp['fires']: W.particle(cp['fires'][0][0], cp['fires'][0][1], gz(*cp['fires'][0]) + 40.0, SMOKESTACK)
    # ---- punji stakes beside the approaches (never on the path itself)
    n = 0
    for pts in (L.ROADS[1][1][-3:], L.ROADS[6][1][:3]):
        Pp = np.array(pts, float)
        for a, b in zip(Pp[:-1], Pp[1:]):
            d = np.linalg.norm(b - a); u = (b - a) / d; nrm = np.array([-u[1], u[0]])
            for t in np.arange(120.0, d - 60.0, 210.0):
                q = a + u * t + nrm * rng.choice([-1, 1]) * rng.uniform(110, 190)
                if math.hypot(q[0] - c[0], q[1] - c[1]) < L.T_PLATEAU_R - 60.0 or float(L.slope(q[0], q[1])) > 18.0: continue
                if W.prop('punji_stakes', q[0], q[1], None, rng.uniform(0, 360), check=True, pad=10.0, solid='0') is not None: n += 1
    W.sites['seeds'] += [(c[0], c[1]), cp['rack']]
    W.berm_avoid = False
    print('camp: %d hooches, %d punji patches, %d parked vehicles' % (nh, n, n_v))


# ================================================================ flags
def flag_site(letter, px, py, pz=None, crate=None, crate_yaw=0.0, yaw=0.0):
    """the flag pole spot (the pole itself is a prop_dynamic made with the entities) and the supply crate kit station"""
    pz = gz(px, py) if pz is None else pz
    W.sites['flagpole'][letter] = (px, py, pz, yaw)
    # overhaul 1: the 400-u pole. Solid for placement and stand(): the pole, cairn and sandbags (+-24). Its 140-u cloth flies along the
    # pole's local +x (fixed yaw; the capture poses only move it up and down) at z 280-400: a keep-out strip over the cloth in that height
    # band, so tree crowns and tall buildings stay out of it and low dressing may stand under it (a +-150 square here cost flag A three
    # haystacks: W.free tests discs without z)
    W.PL.add(dict(c=(px, py), h=(24.0, 24.0), a=0.0, z=(pz - 6.0, pz + 400.0), model=S.mv('flag_pole')))
    a_ = math.radians(yaw)
    W.PL.add(dict(c=(px + 76.0 * math.cos(a_), py + 76.0 * math.sin(a_)), h=(78.0, 16.0), a=a_, z=(pz + 265.0, pz + 410.0), model='keepout/flag_cloth.vmdl'))
    # fix pass (16 Dec): the cloth also hangs low. At pose 0 (lowered before every new colour goes up) it spans z +25..+136 over the same
    # strip, so the same keep-out from the base up to +140; flag A's supply crate stood in it and the lowered cloth ran through the crate
    W.PL.add(dict(c=(px + 76.0 * math.cos(a_), py + 76.0 * math.sin(a_)), h=(78.0, 16.0), a=a_, z=(pz, pz + 140.0), model='keepout/flag_cloth_low.vmdl'))
    if crate is not None:
        cz = gz(*crate) if len(crate) < 3 else crate[2]
        cloth_clear(letter, px, py, pz, yaw, crate[0], crate[1], cz, crate_yaw)
        W.prop('supply_crate', crate[0], crate[1], cz, crate_yaw, tag='platform')
        W.sites['kit'][letter] = (crate[0], crate[1], cz)
    for p in L.flag_spawns(letter): W.keep(p[0], p[1], 26.0, z=surf_z(p[0], p[1]), name='spawn')


def cloth_clear(letter, px, py, pz, yaw, cx, cy, cz, cyaw, model='supply_crate'):
    """fix pass (16 Dec): a prop beside a flag pole must not stand in the cloth's fly line at its low poses (the strip +-16 u either side
    of the pole's +x, 154 u out, z pz+16..pz+140). Raises, so a generator change cannot put it back."""
    lo, hi = W.B(S.mv(model))
    def corners(x0, y0, a, xs, ys):
        c, s_ = math.cos(math.radians(a)), math.sin(math.radians(a))
        return [(x0 + c * u - s_ * v, y0 + s_ * u + c * v) for u, v in ((xs[0], ys[0]), (xs[1], ys[0]), (xs[1], ys[1]), (xs[0], ys[1]))]
    P = corners(cx, cy, cyaw, (lo[0], hi[0]), (lo[1], hi[1]))
    Q = corners(px, py, yaw, (-2.0, 154.0), (-16.0, 16.0))
    def sep(A, B):
        for poly in (A, B):
            for i in range(4):
                (x0, y0), (x1, y1) = poly[i], poly[(i + 1) % 4]; nx, ny = y1 - y0, x0 - x1
                a = [nx * x + ny * y for x, y in A]; b = [nx * x + ny * y for x, y in B]
                if max(a) < min(b) or max(b) < min(a): return True
        return False
    if not sep(P, Q) and cz + min(hi[2], 50.0) > pz + 16.0 and cz < pz + 140.0:
        raise RuntimeError('flag %s: the %s at (%.0f, %.0f) stands in the lowered flag cloth\'s fly line: move it or turn the pole' % (letter, model, cx, cy))


ZONE_STEP = 15.0            # degrees between the capture-zone stakes


AID_MARK = 'weapons/models/healthshot/weapon_healthshot.vmdl'
AID_TOP = 21.1          # the lower chest's lid (tools/p_station.py aid_post; playtest 9b: the aid posts have a model of their own, they shared the kit stations' supply_crate)


def aid_stations():
    """overhaul 2 (skink52 10: an aid station at each flag; contract: mv_aid_<letter>): a supply crate (the medical chest) with a cot
    beside it and a rucksack, 140-300 u from the flag pole on flat dry ground or a platform top, never in the lowered cloth's fly line,
    with a clear standing spot 52 u in front of the crate for the USE prompt. The entities (mv_aid_<l>: the medi-shot marker on the
    crate lid; mv_aid_<l>_use: where a player stands) are made by mv_entities from W.sites['aid']. Nearest to r 200 first."""
    rng = np.random.RandomState(4160)
    lo, hi = W.B(S.mv('aid_post'))
    W.sites['aid'] = {}
    if os.environ.get('MV_AID_DUMP'):                                  # debug: the placer state here, for tools-side iteration
        import pickle
        try: pickle.dump(dict(items=W.PL.items, sites=W.sites), open(os.environ['MV_AID_DUMP'], 'wb'))
        except Exception as e_: print('aid dump failed: %s' % e_)
    # playtest 9b: A and B keep the spots their posts had (with the smaller model the search put B's on the bridge deck, in the way)
    for l_, q_ in (('a', (-2473.5, -1383.3)), ('b', (226.5, -162.8))): W.sites.setdefault('aid_pref', {}).setdefault(l_, [q_])
    for letter, (px, py, pz, pyaw) in sorted(W.sites['flagpole'].items()):
        # overhaul 5 track D: a flag may name preferred spots first (W.sites['aid_pref'][letter]: temple D's in its roofed west gallery)
        cands = [(x_, y_, math.hypot(x_ - px, y_ - py)) for (x_, y_) in W.sites.get('aid_pref', {}).get(letter, [])]
        for r in (200.0, 170.0, 230.0, 140.0, 260.0, 290.0, 320.0, 350.0, 380.0, 410.0, 440.0, 470.0, 500.0, 530.0, 560.0, 590.0, 620.0):   # 320-620: fallback (16 Dec: the flags are built up; the village's C)
            for k in range(24):
                a = math.radians(k * 15.0 + 7.5); cands.append((px + r * math.cos(a), py + r * math.sin(a), r))
        done = None; why = Counter()
        for (x, y, r) in cands:
            z = surf_z(x, y); g = gz(x, y); on_plat = abs(z - g) > 2.0
            if not on_plat and (g < L.WATER_Z + 6.0 or float(L.slope(x, y)) > 9.0): why['wet/slope'] += 1; continue
            # the bridge flag: on the deck or at a bridge head (overhaul 2 regen: the deck's sandbag walls leave no room for the crate)
            if math.hypot(x - px, y - py) < 120.0: continue
            # (overhaul 6 integration) with the bridge 184 u south the bridge flag's crate found the south bank right beside the truss
            # (x 150, under its side: check_world 15, 168 u2 against the truss): on the ground it keeps 200 u off the bridge's axis
            if letter == 'b' and not on_plat and abs(x - L.BRIDGE_X) < 200.0: why['beside the truss'] += 1; continue
            for dyaw in (0.0, 90.0, -90.0, 180.0):                          # the crate's front (+x) toward the pole first, then the other sides
                yaw = math.degrees(math.atan2(py - y, px - x)) + dyaw
                done = _aid_try(letter, px, py, pz, pyaw, x, y, z, yaw, on_plat, hi, why)
                if done: break
            if done: break
        if done is None:
            W.big_skips.append('aid station %s: no spot (%s)' % (letter, ', '.join('%s %d' % kv for kv in why.most_common(8)))); continue
        _aid_dress(letter, done, hi, rng)
    print('aid stations: %s' % ', '.join('%s r %.0f' % (l, math.hypot(v['pos'][0] - W.sites['flagpole'][l][0], v['pos'][1] - W.sites['flagpole'][l][1]))
                                          for l, v in sorted(W.sites['aid'].items())))


def _aid_try(letter, px, py, pz, pyaw, x, y, z, yaw, on_plat, hi, why):
    try: cloth_clear(letter, px, py, pz, pyaw, x, y, z, yaw, model='aid_post')
    except RuntimeError: why['cloth'] += 1; return None
    fx_, fy_ = local(x, y, yaw, hi[0] + 36.0, 0.0)              # the standing spot in front of the lid
    zf_ = surf_z(fx_, fy_)
    if abs(zf_ - z) > 8.0: why['step at prompt'] += 1; return None
    if (not on_plat and gz(fx_, fy_) < L.WATER_Z + 6.0) or not W.free_solid(fx_, fy_, 18.0, zf_, why=why, ignore=('truss_span',)): why['prompt not free'] += 1; return None
    fc_ = W.PL.footprint(S.mv('aid_post'), x, y, 0.0, yaw, (1.0, 1.0, 1.0), 6.0); fc_['z'] = (-1e6, 1e6)
    # the crate may stand in a soft reservation (the flag's zone, a nav seed, a tunnel gallery under it, a foxhole's back) but not on a
    # road, a spawn, a seat, a pad, a ladder foot or a stair, and not in another prop (any height: the old W.taken test)
    if W.hit_soft(fc_, why, 'crate: ', ignore=('truss_span',),             # the bridge truss's box covers the deck it frames
                  soft=('keepout/zone', 'keepout/seed', 'keepout/flag.', 'keepout/gallery', 'keepout/tunnel', 'keepout/foxhole', 'keepout/road')) is not None:
        why['crate taken'] += 1; return None
    # the road keep-outs carry a wide margin (the village's C has a road at half the bearings): the crate may stand on the verge, its
    # centre 36 u past the road's edge (its own half-width is ~44: the crate's corner may touch the worn edge)
    rd_, hw_ = L.road_dist(np.array([x]), np.array([y]))
    if float(rd_[0] - hw_[0]) < 36.0: why['crate: on the road'] += 1; return None
    if not on_plat:          # overhaul 5 Q1: no corner over a drop (aid B's crate had two corners 14-25 u out over the river bank)
        c_, s_ = math.cos(fc_['a']), math.sin(fc_['a']); hx_, hy_ = fc_['h']
        if min(gz(fc_['c'][0] + c_ * sx * hx_ - s_ * sy * hy_, fc_['c'][1] + s_ * sx * hx_ + c_ * sy * hy_) for sx in (-1, 1) for sy in (-1, 1)) < z - 8.0:
            why['crate corner over a drop'] += 1; return None
    if on_plat:                                                              # the whole crate on the platform (the bridge deck's edge)
        c_, s_ = math.cos(fc_['a']), math.sin(fc_['a']); hx_, hy_ = fc_['h']
        if any(abs(surf_z(fc_['c'][0] + c_ * sx * hx_ - s_ * sy * hy_, fc_['c'][1] + s_ * sx * hx_ + c_ * sy * hy_) - z) > 2.0 for sx in (-1, 1) for sy in (-1, 1)):
            why['crate off the platform'] += 1; return None
    if W.prop('aid_post', x, y, z, yaw, check=False, pad=4.0, tag='platform' if on_plat else None, _quiet=True) is None: why['crate prop refused'] += 1; return None
    return (x, y, z, yaw, fx_, fy_, zf_)


AID_COT_CLEAR = 72.0


def _aid_dress(letter, done, hi, rng):
    x, y, z, yaw, fx_, fy_, zf_ = done
    W.keep(fx_, fy_, 22.0, z=zf_, name='aid')                         # the prompt spot stays clear of later dressing
    # a cot beside the crate (the stretcher of the aid post) and the medic's pack; optional
    cot = False
    for (nm, lx, ly, dyaw) in (('cot', -10.0, 70.0, 0.0), ('cot', -10.0, -70.0, 0.0), ('rucksack', -46.0, 0.0, 30.0)):
        if nm == 'cot' and cot: continue                                 # one cot: the second side is the fallback
        # (fix pass, review of overhaul 2: at D the cot closed the gap between the crate and a temple pillar and left a 48 x 224 u slot
        # behind the crate, check_play 1's new pocket) a cot only where a man can still walk past its far side: a free 64-u disc
        # AID_COT_CLEAR u further out than the cot
        if nm == 'cot':
            ox_, oy_ = local(x, y, yaw, lx, ly + math.copysign(AID_COT_CLEAR, ly))
            if not W.free_solid(ox_, oy_, 32.0, z if on_plat_(x, y, z) else None, ignore=('truss_span',)): continue
            # and on the crate's own floor: the fallback side at D stood inside the temple platform (check_play 6: buried 100 %)
            cx_, cy_ = local(x, y, yaw, lx, ly)
            if any(abs(surf_z(*local(cx_, cy_, yaw, ax_, ay_)) - z) > 6.0 for ax_ in (-40.0, 0.0, 40.0) for ay_ in (-16.0, 16.0)): continue
        if W.prop(nm, *local(x, y, yaw, lx, ly), z if on_plat_(x, y, z) else None, yaw + dyaw + rng.uniform(-6, 6), check=True, pad=2.0,
                  tag='platform' if on_plat_(x, y, z) else None, _quiet=True) is not None and nm == 'cot': cot = True
    W.sites['aid'][letter] = dict(pos=(x, y, z + AID_TOP), yaw=yaw, prompt=(fx_, fy_, zf_), crate=(x, y, z))


def on_plat_(x, y, z):
    return abs(z - gz(x, y)) > 2.0


def zone_rings():
    """overhaul 1: a ring of bamboo stakes with white rags at each flag's capture radius (layout.FLAG_R, which 60_conquest's CONQUEST
    radius matches), one every ZONE_STEP degrees, so the zone edge reads on the ground the way Day of Defeat's did. A stake that would hit
    something already placed, stand in water or on a slope over 30 deg is left out (the ring stays readable with gaps). Non-solid,
    fades with the other low clutter (World.budget)."""
    rng = np.random.RandomState(4140)
    for letter, (fx, fy, fz, _) in sorted(W.sites['flagpole'].items()):
        n = 0
        for k in range(int(round(360.0 / ZONE_STEP))):
            a = math.radians(k * ZONE_STEP + rng.uniform(-2.0, 2.0)); r0 = L.FLAG_R + rng.uniform(-6.0, 6.0)
            yw, pt, rl = math.degrees(a) + 90.0 + rng.uniform(-20, 20), rng.uniform(-6, 6), rng.uniform(-6, 6)
            for dr in (0.0, -16.0, 16.0, -32.0, 32.0):              # a little in or out where a hut, a wall or the water is in the way
                x, y = fx + (r0 + dr) * math.cos(a), fy + (r0 + dr) * math.sin(a)
                if gz(x, y) < L.WATER_Z + 4.0: continue
                if letter == 'd':                                  # ov5 fix pass: D's capture area is cut to the C2 enclosure (layout.TEMPLE_FLAG_BOX)
                    bx = L.TEMPLE_FLAG_BOX
                    if not (bx[0] <= x <= bx[2] and bx[1] <= y <= bx[3]): continue
                z = surf_z(x, y)
                # never on a platform (terrace, deck): its recorded top is not the mesh's everywhere (a build with them had five
                # stakes floating 14-22 u on the temple terraces), nor on a slope over 22 deg
                if abs(z - gz(x, y)) > 2.0 or float(L.slope(x, y)) > 22.0: continue
                if W.prop('zone_stake', x, y, z - 6.0, yw, pitch=pt, roll=rl, solid='0', check=True, pad=3.0, tag='stake') is not None:
                    n += 1; break
        W.sites.setdefault('zone_stakes', {})[letter] = n


def surf_z(x, y):
    """the walkable surface at a point: a platform top if one covers it, else the ground"""
    z = gz(x, y)
    for (x0, y0, x1, y1, zt) in W.sites['surfaces']:
        if x0 <= x <= x1 and y0 <= y <= y1: z = max(z, zt)
    return z


def paddies():
    rng = np.random.RandomState(4111)
    fx, fy = L.FLAGS[0][2]
    # (fix pass 16 Dec: the crate was at (+120, -4), on the cloth's fly line: the lowered cloth ran through it at every capture)
    flag_site('a', fx, fy, crate=(fx - 60.0, fy + 90.0), crate_yaw=0.0)
    # the threshing floor (layout.ISLAND): a field hut, haystacks, a cart; 12 Nov review: flag A had 4 pieces of head-height cover
    # 12 Nov review (final): no field hut here. At (fx - 36, fy + 78) its south wall stood 18 u from the pole and, with the stacks and
    # baskets round it, closed the flag in (check_play 1: flag A unreachable). The flag stands in the open middle of the floor.
    W.keep(fx, fy, 70.0, name='flag'); W.keep(fx, fy - 60.0, 30.0, name='seed')
    for (dx, dy) in ((108.0, -78.0), (-112.0, -70.0), (118.0, 84.0), (-150.0, 60.0)):
        # 13 Nov (playtest 1 build): scale 0.92. Batch P's rice-straw stack is ~100 u across (was 92) and only 1 of 4 then fitted on
        # the island's flat top between the flag keep-out, spawns and crate (a wider search or the shoulder did not help: too steep),
        # which left flag A at 12-13 head-height cover pieces (check_play 3 wants 14). At 0.92 it is the old footprint, 96 u tall.
        W.fit('haystack', fx + dx, fy + dy, rng.uniform(0, 360), search=60.0, step=20.0, pad=2.0, within=(fx, fy, L.ISLAND[2] + 10.0), scale=0.92, fit='min')     # (overhaul 5 Q1: on the island's lowest corner: one hung 21 u over the paddy edge; max_relief lost two of them, and flag A needs them as cover)
    W.stack('ammo_crate', fx + 150.0, fy + 10.0, rng.uniform(0, 180), 4, jitter=rng)
    # rice-straw stacks standing in the cells round the island (head-height cover in the open water; the flag itself stays reachable
    # from every side: the second review build closed it in with a crate stack beside the pole)
    for (dx, dy) in ((-212.0, -151.0), (212.0, 151.0), (212.0, -151.0), (-212.0, 151.0), (-212.0, -454.0), (212.0, -454.0), (-212.0, 454.0), (212.0, 454.0)):      # the middle of the cells round the junction
        dx += rng.uniform(-40, 40); dy += rng.uniform(-36, 36)                                # pass 2 review: not on the exact cell centres
        x_, y_ = fx + dx, fy + dy + float(L.river_y(fx + dx)) - float(L.river_y(fx))
        if L.in_paddies(np.array([x_]), np.array([y_]))[0] and W.free(x_, y_, 60.0):
            W.prop('haystack', x_, y_, gz(x_, y_) - 3.0, rng.uniform(0, 360), check=True, pad=4.0, tag='water')
    W.prop('ox_cart', fx + 6.0, fy - 108.0, None, 168.0, check=True)
    W.prop('drying_rack', fx - 128.0, fy + 6.0, None, 84.0, check=True, pad=2.0)
    clutter(rng, [('rice_basket', 4), ('ammo_crate', 1), ('water_jar', 2), ('fish_trap', 1)], fx, fy, 110.0, 150.0)
    for i in range(0, 5):                                  # bamboo on the dike junctions round the flag (wade round them)
        for j in range(0, 4):
            jx = L.PADDY_X0 + i * L.PADDY_CELL_X; jy = float(L.river_y(jx)) + L.PADDY_YR0 + j * L.PADDY_CELL_Y
            d_ = math.hypot(jx - fx, jy - fy)
            if d_ < 220.0 or d_ > 620.0: continue
            W.prop('bamboo_clump', jx + rng.uniform(-6, 6), jy + rng.uniform(-6, 6), gz(jx, jy) - 3.0, rng.uniform(0, 360), trunk=S.TRUNK_MV['bamboo_clump'], scale=rng.uniform(0.8, 1.0), tag='tree')     # rooted in the dike crest
    # the farm on its terrace south of the paddies
    c = L.FARM
    # collision track (16 Dec 2026, skink52: "collision around the buildings near A flag is dodgy"): hooch_c 40 u forward off the bank
    # behind it (its back 30 u into rising ground: terrain through the floor at the back wall, mv_places.hut_floor). Overhaul 3
    # integration: (57, -190) put it into hooch_b (check_world 3, the only overlap of the regenerated map); (20, -200) clears both huts
    # and both pig pens, with 2.8 u of ground rise under its floor (scratch measure with placer footprints)
    farm = ((-170, 90, -40.0, 'hooch_a'), (170, 110, 215.0, 'hooch_b'), (20, -200, 95.0, 'hooch_c'))
    for (dx, dy, yaw, nm) in farm: W.prop(nm, c[0] + dx, c[1] + dy, None, yaw, fit='min')
    for (dx, dy, yaw, nm) in farm:
        clutter(rng, [('rice_basket', 2), ('water_jar', 2)], *local(c[0] + dx, c[1] + dy, yaw, 225.0, 0.0), 10.0, 60.0)
    W.prop('pig_pen', c[0] - 230, c[1] - 150, None, 20.0, fit='min', check=True)
    W.prop('pig_pen', c[0] + 250, c[1] - 120, None, 100.0, fit='min', check=True)
    W.keep(c[0], c[1] + 300.0, 40.0, name='seed')                                     # the farm's nav seed
    W.fit('ox_cart', c[0] + 40, c[1] + 40, 150.0, search=480.0, step=30.0, max_relief=12.0, fit='min')          # (overhaul 5 Q1: a wheel hung 65 u over the terrace edge) 12 Nov review: re-fitted (blocked by a hooch); 13 Nov: 260 -> 360, batch P's cart with its straw load is 190 u long (was 164) and found no spot
    W.prop('well', c[0] - 20, c[1] + 220, None, 10.0, check=True)
    for (dx, dy) in ((-60, -60), (210, 0), (-260, 30), (120, 250)): W.prop('haystack', c[0] + dx, c[1] + dy, None, rng.uniform(0, 360), check=True, pad=4.0)
    for (dx, dy, yaw) in ((-110, 240, 10.0), (240, 230, 80.0), (-300, -40, 95.0)): W.prop('drying_rack', c[0] + dx, c[1] + dy, None, yaw, check=True, pad=4.0)
    for a in np.arange(200.0, 345.0, 24.0):                       # a fence round the south side of the yard
        x, y = L.pol(c, 318.0, a); W.prop('bamboo_fence', x, y, None, a + 90.0, fit='min', check=True)
    W.particle(c[0] + 40, c[1] + 130, gz(c[0] + 40, c[1] + 130) + 8.0, FIRE) if W.prop('cook_fire', c[0] + 40, c[1] + 130, None, 0.0, check=True, pad=4.0) else None
    clutter(rng, [('rice_basket', 5), ('water_jar', 4), ('fish_trap', 3)], c[0], c[1], 60.0, 300.0)
    # a sunken sampan in the oxbow, fish traps on the dikes, a sampan on the river bank north of A
    ox, oy = L.OXBOW[2]
    W.prop('sampan_open', ox, oy, L.WATER_Z - 20.0, 25.0, roll=24.0, pitch=6.0, tag='water')
    sx = fx + 240.0; sy = float(L.river_y(sx)) - L.RIVER_HW + 30.0
    W.prop('sampan', sx, sy, L.WATER_Z - 8.0, math.degrees(math.atan2(*L.river_dir(sx)[::-1])), tag='water')
    W.sites['seeds'] += [(fx, fy - 60.0), (c[0], c[1] + 300.0)]           # the farm seed on the open ground north of the huts (their yard is a 40-u gap)
    W.sites['nonav'] += []


def paddy_cover():
    """playtest 9 (skink52: "people wouldnt build a rice paddy around wall sized rocks", "things being in the paddies makes sense in war"): the
    cover the five stone pieces in the paddies gave (mv_ruins.COVER, moved to the bunds' outside), made of what the war put there:
    sandbag walls on top of the dikes (57 u over the dike: standing cover from the water behind it, crouching cover on the dike), two
    ox carts broken down in the mud, and four more straw stacks where the stones had hidden a head (check_play 13 / 14 with them in,
    simulated on a scratch build: flag A 16 head-height pieces and 6 sniper lanes, the paddies' ground at most 244 u from cover). (group: 0 = flag A's field, 1 = the north field; along: 'x' on a row dike, 'y' on a column dike;
    n: which dike line; a, b: from .. to along it, x for a row, y over the river's centre line for a column)"""
    n = 0
    for (grp, along, k, a, b) in ((0, 'x', 1, -3335.0, -3175.0), (0, 'x', 1, -2085.0, -1925.0), (0, 'x', 2, -2005.0, -1845.0), (1, 'y', 1, 806.0, 966.0)):
        x0, yr0, cx_, cy_ = (L.PADDY_X0, L.PADDY_YR0, L.PADDY_CELL_X, L.PADDY_CELL_Y) if grp == 0 else (L.PADDY2_X0, L.PADDY2_YR0, L.PADDY2_CELL_X, L.PADDY2_CELL_Y)
        if along == 'x': p, q = [(t, float(L.river_y(t)) + yr0 + k * cy_) for t in (a, b)]
        else: p, q = [(x0 + k * cx_, float(L.river_y(x0 + k * cx_)) + t) for t in (a, b)]
        n0 = sum(W.count.values()); W.bag_line(p, q, layers=3, tag='slope'); n += sum(W.count.values()) - n0
    for (x, y, yaw, roll, pitch) in ((-1948.0, -1372.0, 158.0, 10.0, 5.0), (-668.0, 958.0, 32.0, -11.0, 4.0)):
        # the axle's lower wheel to its hub in the mud, the higher one's rim 8 u under the cell's floor
        sink = 39.7 * math.sin(math.radians(abs(roll))) + 8.0
        for (dx, dy) in ((0, 0), (-30, 0), (30, 0), (0, 40), (0, -40), (-60, 0), (60, 0), (-60, 40), (60, -40)):
            if W.prop('ox_cart', x + dx, y + dy, gz(x + dx, y + dy) - sink, yaw, roll=roll, pitch=pitch, check=True, tag='water', _quiet=True) is not None: n += 1; break
        else: W.big_skips.append('paddy cover: ox_cart near (%.0f, %.0f)' % (x, y))
    for (x, y, yaw) in ((-1882.0, -1620.0, 20.0), (-1880.0, -1100.0, 80.0), (-3262.0, -1680.0, 140.0), (-1090.0, 600.0, 10.0)):
        for (dx, dy) in ((0, 0), (0, -40), (0, 40), (-40, 0), (40, 0), (0, -80)):          # a dike's sandbags or a bamboo clump may be there first
            if W.prop('haystack', x + dx, y + dy, gz(x + dx, y + dy) - 3.0, yaw, scale=0.92, check=True, pad=2.0, tag='water', _quiet=True) is not None: n += 1; break
    print('paddy cover (playtest 9): %d pieces on the dikes and in the cells' % n)
    return n


def bridge():
    rng = np.random.RandomState(4112)
    bx, by = L.BRIDGE_X, L.BRIDGE_Y; dz = L.BRIDGE_DECK_Z; half = L.BRIDGE_LEN / 2; ramp = L.BRIDGE_RAMP
    lo, hi = W.B(S.mv('truss_span')); wdeck = min(hi[1] - lo[1], 200.0)
    for s in (-1, 1):
        W.prop('truss_span', bx, by + s * half / 2, dz, 90.0, tag='bridge')
        # abutment + approach ramp (world geometry): the ramp runs from the road up to the deck, a retaining block under it
        y_in = by + s * half; y_out = by + s * (half + ramp)
        g_out = gz(bx, y_out) - 3.0
        ya, yb = min(y_in, y_out), max(y_in, y_out)
        # overhaul 3 integration: the ramp head 3 u over dz. The span's fitted hulls follow its drawn planks (1-4.3 u over dz), so the
        # old head at dz left a 4.4-6.4 u lip at the deck joint (check_play 8, limit 4); the drawn ramp now meets the planks too
        W.shape(P.wedge((bx - wdeck / 2, ya, g_out), (bx + wdeck / 2, yb, dz + DECK_LIP), rise='-y' if s > 0 else '+y', mat=DIRT))
        W.shape(P.box((bx - wdeck / 2, ya, g_out - 70.0), (bx + wdeck / 2, yb, g_out), mat=CONCRETE))
        W.shape(P.box((bx - wdeck / 2 - 16, min(y_in, y_in - s * 34), g_out - 70.0), (bx + wdeck / 2 + 16, max(y_in, y_in - s * 34), dz - 0.5), mat=CONCRETE))
        W.keep_path([(bx, y_in), (bx, y_out + s * 120.0)], wdeck / 2 + 10.0, name='ramp')
        # a sandbag chicane at the foot of the ramp
        if s < 0:
            W.bag_line((bx - 150, y_out + s * 40), (bx - 20, y_out + s * 40), layers=4)
            W.bag_line((bx + 20, y_out + s * 150), (bx + 150, y_out + s * 150), layers=4)
    W.surface(bx - wdeck / 2, by - half, bx + wdeck / 2, by + half, dz)
    W.prop('bridge_pier', bx, by, dz + lo[2], 90.0, tag='bridge')            # its origin is the bearing seat under the span ends
    flag_site('b', bx + 50.0, by, dz, crate=(bx - 34.0, by - 130.0, dz), crate_yaw=90.0, yaw=90.0)
    # 12 Nov review: the deck was a 1200-u shooting gallery (3 pieces of head-height cover). Staggered four-course sandbag blocks from
    # alternate trusses, at least 150 u apart, and a CONEX: one side of the deck always stays open (check_play 1b: the first try put an ox
    # cart beside a block and closed the deck, so CT walked round by the north ramp, 1500 u further than T)
    for (sy, side) in ((-470.0, -1), (-320.0, 1), (250.0, -1), (430.0, 1), (560.0, -1)):
        W.bag_line((bx + side * 68.0, by + sy), (bx + side * 2.0, by + sy), layers=4, z=dz)
    W.prop('conex', bx - 30.0, by + 110.0, dz, 92.0, tag='bridge')
    for (dx, dy, n) in ((44.0, 330.0, 2), (-48.0, -210.0, 2)): W.stack('ammo_crate', bx + dx, by + dy, rng.uniform(0, 180), n, z=dz, check=False)
    # and fighting positions on both banks beside the piers (four-course bags), the fight under the span
    for s_ in (-1, 1):
        for sx_ in (-1, 1):
            yb_ = L.RIVER_B + s_ * (L.BANK_W + 70.0); x0_ = bx + sx_ * 170.0      # (integration: from the river, the bridge moved 184 u south)
            if gz(x0_, yb_) > L.WATER_Z + 12.0 and float(L.slope(x0_, yb_)) < 18.0: W.bag_line((x0_, yb_), (x0_ + sx_ * 96.0, yb_), layers=4)
    for s_ in (-1, 1):
        for (dx, dyb) in ((-230.0, 60.0), (250.0, 90.0), (-380.0, 150.0), (400.0, 40.0)):
            px_ = bx + dx; py_ = L.RIVER_B + s_ * (L.BANK_W + dyb)
            if gz(px_, py_) > L.WATER_Z + 16.0 and float(L.slope(px_, py_)) < 20.0:
                W.prop('bamboo_clump', px_, py_, gz(px_, py_) - 3.0, rng.uniform(0, 360), trunk=S.TRUNK_MV['bamboo_clump'], check=True, pad=20.0, scale=rng.uniform(0.85, 1.05))
    # the burnt truck is 135 wide and the deck 160: on the span it would close the bridge, so it sits run off the road at the south ramp
    # south head: the French bunker and the neutral M2; north head: the shot-up checkpoint
    name, kind, (mx, my), myaw = L.mounted_guns()[0]
    W.prop('french_bunker', bx - 300.0, by - half - 150.0, None, 90.0, fit='min', dz=1.5)     # W4.3: its floor lay in the terrain's plane (14,056 u2 z-fight)
    W.mount('m2', 'any', mx, my, myaw)
    # the burnt truck: run off the road south of the ramp (too wide for the deck), clear of the gun pit and the spawns
    # playtest 10 ("it's too stuck ... too deep in dirt"): it lay across a 45-u dip with both ends in the banks (park() asked only for four level corners).
    # It is bogged down in the dip now: on its wheels, to the hubs, turned and tilted as the ground is (mv_bogged.py; its wheels: mv_m35_wheels.py)
    import mv_bogged; tp_ = mv_bogged.place(W, 'truck_us', bx + 330.0, by - half - ramp - 220.0, 62.0)
    if tp_ is None: q_ = W.park('truck_us', bx + 330.0, by - half - ramp - 220.0, 62.0, search=320.0, max_slope=10.0); tp_ = q_ and (q_[0], q_[1], 62.0)
    if tp_ is not None:
        wreck(M.static('truck_us'), tp_[0], tp_[1], tp_[2])
        debris(rng, tp_[0], tp_[1], 150.0, 260.0)            # overhaul 1: no dark smoke over the burnt truck at the bridge (3 -> 2)
    if W.prop('checkpoint', bx, by + half + ramp + 150.0, None, 90.0, fit='min', dz=2.0) is not None: W.sites['ropes'] = [(bx, by + half + ramp + 150.0, W.last_z, 90.0)]      # (playtest 10: its pull rope is a prop of its own and swings)
           # 12 Nov review: the ramp's blend poked 1.5 u through its floor
    W.sprop('apc', bx - 300.0, by + half + 250.0, None, 35.0, fit='min', check=True)
    for s in (-1, 1):
        clutter(rng, [('drum_rust', 2), ('ammo_crate', 2), ('log_fallen', 1), ('rice_basket', 1)], bx + s * 220.0, by + s * (half + ramp), 20.0, 150.0)
    W.sites['seeds'] += [(bx, by - half - ramp - 150.0), (bx, by + half + ramp + 150.0)]


HUT_YAW = os.environ.get('MV_VILLAGE_HUT_YAW', '1') != '0'      # (gen 10) village() lays a hut's yard out on the yaw the hut got (doorstep turn); 0: the asked yaw


def village():
    rng = np.random.RandomState(4113)
    c = L.VILLAGE
    for k in (1, 5): W.keep_path([c, L.ROADS[k][1][L.ROADS[k][1].index(c) - 1]] if k == 1 else [c, L.ROADS[k][1][1]], 70.0, name='road')
    W.keep_path([c, L.ROADS[1][1][3]], 70.0, name='road')
    flag_site('c', c[0] + 100.0, c[1] + 80.0, crate=(c[0] + 40.0, c[1] + 190.0), crate_yaw=30.0)
    W.prop('well', c[0] - 110.0, c[1] + 110.0, None, 20.0)
    W.prop('school', *L.pol(c, 480.0, 72.0), None, 252.0, fit='o')
    # huts: some face the yard from between the roads, the rest stand along the three roads, gable end to the road
    huts = [(x, y, a + 180.0, nm) for (r, a, nm) in ((450, 22, 'hooch_a'), (450, 114, 'hooch_c'), (450, 208, 'hooch_c'), (455, 236, 'hooch_b'))
            for (x, y) in (L.pol(c, r, a),)]
    legs = [L.ROADS[1][1][1], L.ROADS[1][1][3], L.ROADS[5][1][1]]
    road_huts = []
    for t, lat in ((350.0, 240.0), (560.0, 240.0), (300.0, 440.0), (470.0, 450.0)):
        for q in legs:
            dq = math.hypot(q[0] - c[0], q[1] - c[1]); ux, uy = (q[0] - c[0]) / dq, (q[1] - c[1]) / dq
            for sd in (1, -1):
                road_huts.append((c[0] + ux * t - uy * sd * lat, c[1] + uy * t + ux * sd * lat, math.degrees(math.atan2(ux * sd, -uy * sd)) + 180.0,
                                  ('hooch_b', 'hooch_a', 'hooch_c')[(len(huts) + len(road_huts)) % 3]))
    nh = 0; placed = []
    def put_huts(lst):
        nonlocal nh
        for (x, y, yaw, nm) in lst:
            yaw += rng.uniform(-8, 8)
            if nh >= 10 or math.hypot(x - c[0], y - c[1]) > 700.0 or W.prop(nm, x, y, None, yaw, fit='min', check=True, pad=4.0) is None: continue
            nh += 1; placed.append((x, y, W.last_yaw if HUT_YAW else yaw))
    put_huts(huts)
    # pass 2 review: the yard re-planned. Its own pieces go right after the designed huts (before the extra huts take the room), at
    # designed spots: the spirit house on the open north side between the school and the west road, the market stalls along the
    # road edges (a market street on the temple road, one stall on the south road), the ox cart by the west road
    # pass 3 review: the road-side huts came before the stalls and took the lane edges (the third stall never fitted): now the market
    # lane on the temple road is laid out first, three stalls facing each other across it with their baskets round them, then the
    # road-side huts fill in behind and around it; the spirit house gets its offerings
    def road_pt(q, t, lat):
        dq = math.hypot(q[0] - c[0], q[1] - c[1]); ux, uy = (q[0] - c[0]) / dq, (q[1] - c[1]) / dq
        return c[0] + ux * t - uy * lat, c[1] + uy * t + ux * lat, math.degrees(math.atan2(uy, ux))
    leg_s, leg_w, leg_e = L.ROADS[1][1][1], L.ROADS[1][1][3], L.ROADS[5][1][1]
    sh_ = W.fit('shrine', *L.pol(c, 250.0, 112.0), 292.0, search=150.0, step=20.0, pad=6.0, within=(c[0], c[1], 700.0))
    if sh_ is not None:          # offerings on the ground in front of the spirit house (it faces 292 deg: its front is local +x)
        for (fw_, lt_, nm_) in ((52.0, -18.0, 'rice_basket'), (50.0, 20.0, 'water_jar')):
            W.prop(nm_, *local(sh_[0], sh_[1], 292.0, fw_, lt_), None, rng.uniform(0, 360), check=True, pad=2.0)
    nst = 0; rng_pot = np.random.RandomState(4127); npot = 0           # gen 8 (PT9 9b-C): pottery by each stall, own rng stream
    for (q, t, lat, flip) in ((leg_e, 240.0, 132.0, 0.0), (leg_e, 300.0, -132.0, 180.0), (leg_e, 380.0, 132.0, 0.0), (leg_e, 440.0, -132.0, 180.0),
                              (leg_s, 250.0, -132.0, 180.0), (leg_w, 250.0, 132.0, 0.0)):
        if nst >= 3: break
        x_, y_, yw_ = road_pt(q, t, lat)
        if W.fit('market_stall', x_, y_, yw_ + flip + 180.0, search=60.0, step=15.0, pad=4.0, within=(c[0], c[1], 700.0)) is not None:
            nst += 1
            if POTS3:      # round 6 F1 (gen 8: 2 pots for 3 stalls): the pots first, closer in, more tries; then the baskets round them
                npot += pot_stock(rng_pot, *road_pt(q, t, lat + (40.0 if lat > 0 else -40.0))[:2], 30.0, 110.0, 3, tries=16)
            clutter(rng, [('rice_basket', 3), ('water_jar', 1), ('fish_trap', 1)], *road_pt(q, t, lat + (40.0 if lat > 0 else -40.0))[:2], 20.0, 70.0)
            if not POTS3: npot += pot_stock(rng_pot, *road_pt(q, t, lat + (40.0 if lat > 0 else -40.0))[:2], 50.0, 95.0, 3)
    print('village (PT9 9b-C): %d pots by the stalls' % npot)
    x_, y_, yw_ = road_pt(leg_w, 330.0, -150.0)
    W.fit('ox_cart', x_, y_, yw_ + 170.0, search=200.0, step=30.0, within=(c[0], c[1], 760.0))
    # two drying platforms at eave height beside huts (posts, a deck, a ladder, a rail): the "roof access" of the design. A hut's own
    # roof is a pitched thatch with a box hull: standing on that floats, a deck does not.
    npl = 0
    # pass 2 review: beside a hut first; else a free-standing platform on the yard ring (the second one never found a hut-side spot)
    # pass 3 review: beside the designed huts before the road-side huts take their flanks; a ring spot only after all the huts
    def platforms(cands):
      nonlocal npl
      for (x, y, yaw, *fr) in cands:
        if npl >= 2: break
        for (sd, fwd, lat) in ([(1, 0.0, 0.0), (-1, 0.0, 0.0)] if fr[0] else [(sd_, f_, l_) for l_ in (190.0, 240.0, 290.0) for f_ in (20.0, -70.0, 100.0, -150.0, 170.0) for sd_ in (1, -1)]):
            px, py = local(x, y, yaw, fwd, sd * lat)
            if math.hypot(px - c[0], py - c[1]) > 730.0 or float(L.slope(px, py)) > (12.0 if fr[0] else 8.0): continue
            if not all(W.free(*local(px, py, yaw, ox, oy), 26.0) for ox in (-60, 0, 60) for oy in (-50, 0, 50)) or not W.free(*local(px, py, yaw, 100.0, 0.0), 30.0): continue
            g0 = min(gz(*local(px, py, yaw, ox, oy)) for ox in (-60, 60) for oy in (-48, 48)); zt = max(gz(*local(px, py, yaw, ox, oy)) for ox in (-60, 60) for oy in (-48, 48)) + 92.0
            parts = [P.box((-64, -52, zt - 6.0), (64, 52, zt), mat=WOOD)] + [P.box((ox - 5, oy - 5, g0 - 12.0), (ox + 5, oy + 5, zt - 6.0), mat=WOOD) for ox in (-56, 56) for oy in (-44, 44)]
            parts += [P.box((-64, sd * 46 - 3, zt), (64, sd * 46 + 3, zt + 4.0), mat=WOOD)]
            for sh in parts:
                sh = P.translate(sh, (px, py, 0.0)); W.shape(P.rotate_z(sh, yaw, (px, py, 0.0)))
            for ox in (-31.5, 31.5):                        # a rail on the outer side (overhaul 5 Q1: +-40 put each end 10 u past the 128-u deck,
                # and lat 47 its face on the bevelled edge; integration: the 69.5-u fence at 0.9 x length and +-31.5, so the two neither
                # overlap (+-29 at full length overlapped 6 u, check_world 3) nor pass the deck's ends)
                W.prop('bamboo_fence_64', *local(px, py, yaw, ox, sd * 45.0), zt, yaw, scale=(0.9, 1.0, 1.0), tag='platform', reg=False)
            lx, ly = local(px, py, yaw, 70.0, 0.0)
            W.ladder(lx, ly, gz(lx, ly), zt, yaw)
            for ox in (-56, 0, 56):
                for oy in (-44, 0, 44): W.keep(*local(px, py, yaw, ox, oy), 30.0, name='platform')
            rng.uniform(0, 360)       # (keeps the village's random sequence) pass 3: the basket stood in the rack and the rail on a turned deck (check_world): it waits at the ladder's foot now
            W.prop('rice_basket', *local(px, py, yaw, 112.0, sd * 34.0), None, yaw + 20.0, check=True, pad=2.0)
            W.prop('drying_rack', *local(px, py, yaw, -6.0, -sd * 26.0), zt, yaw, tag='platform', reg=False)     # (overhaul 5 Q1: was (-10, -30): a corner past the deck)
            W.sites['waypoints'].append(('village platform %d' % (npl + 1), px, py, zt))
            npl += 1; break
    platforms([tuple(q) + (False,) for q in placed])
    put_huts(road_huts)
    # pass 3 review: the road-side and extra huts come after the market lane and the two platforms; the extras stay on the terrace
    # (r 620 at most: at 680-700 they took the knocked-out T-54's and a bamboo thicket's spots below it)
    # 12 Nov review: 6 of the 9 designed huts stood. The rest go wherever one fits on the terrace (smallest first)
    for (r_, a_) in ((330.0, 300.0), (360.0, 160.0), (560.0, 330.0), (300.0, 250.0), (585.0, 275.0), (560.0, 150.0), (590.0, 40.0), (360.0, 5.0),
                     (600.0, 210.0), (610.0, 120.0), (600.0, 300.0), (620.0, 20.0), (520.0, 60.0), (620.0, 170.0), (620.0, 340.0),
                     (680.0, 300.0), (680.0, 100.0), (680.0, 0.0), (700.0, 150.0), (700.0, 50.0), (700.0, 350.0)):      # (not 200-280 deg below the terrace: T-54, thicket)
        if len(placed) >= 9: break
        x, y = L.pol(c, r_, a_); yaw = a_ + 180.0 + rng.uniform(-10, 10)
        q = None
        for yw_ in (yaw, yaw + 90.0):        # gable end or eave to the yard, whichever fits
            q = W.fit('hooch_b', x, y, yw_, search=180.0, step=30.0, max_slope=12.0, fit='min', pad=8.0, within=(c[0], c[1], 780.0))
            if q is not None: yaw = W.last_yaw if HUT_YAW else yw_; break
        if q is not None: placed.append((q[0], q[1], yaw))
    # pass 4 review: the 9th hut. The list above leaves 8 since pass 3 (the market lane and the second platform took one hut's room);
    # one more ring of spots on the terrace edge (not 195-285 deg: T-54, thicket), each at least 300 u from every hut already standing
    # (the huts here stand 300-400 apart) and fitted with a 24-u pad, so it stands in its own yard rather than wedged between neighbours
    for r_ in (620.0, 660.0, 700.0, 740.0):
        for a_ in np.arange(0.0, 360.0, 10.0):
            if len(placed) >= 9: break
            if 195.0 < a_ < 285.0: continue
            x, y = L.pol(c, r_, a_)
            if min(math.hypot(x - p[0], y - p[1]) for p in placed) < 300.0: continue
            yaw = a_ + 180.0
            q = None
            for yw_ in (yaw, yaw + 90.0):
                q = W.fit('hooch_b', x, y, yw_, search=60.0, step=30.0, max_slope=14.0, fit='min', pad=24.0, within=(c[0], c[1], 790.0))
                if q is not None: yaw = W.last_yaw if HUT_YAW else yw_; break
            if q is not None: placed.append((q[0], q[1], yaw)); print('village: 9th hut at (%.0f, %.0f), r %.0f' % (q[0], q[1], math.hypot(q[0] - c[0], q[1] - c[1])))
    # F1 review (round 6): the spot-seeded clutter (CLUTTER_POS) no longer draws from this function's rng, so the hut yaw jitter above
    # shifted and the ring found no 6th hut (harness: 6 -> 5 huts, the hut at (389, 2398) lost). When fewer than VILLAGE_HUT_MIN stand,
    # one more ring pass: 240 u apart, a 90-u search, the same two yaws and terrace limits. Never runs when the huts are already there,
    # so it changes nothing otherwise. MV_VILLAGE_HUT_MIN=0 off
    hut_min = int(os.environ.get('MV_VILLAGE_HUT_MIN', '6'))
    if os.environ.get('MV_VILLAGE_HUT_G8', '1') != '0' and hut_min > len(placed):
        # (gen 10, gen 9 check_play PL-P5) gen 8's sixth hut: hooch_b at (389, 2398), asked at yaw 164 and turned +180 by the doorstep
        # rule (World.prop). Gen 9 lost it when the clutter rng change moved the hut jitter. Tried first, as gen 8 placed it (prop with
        # check: a blocked try is listed in big_skips with what blocks it), then within 60 u. MV_VILLAGE_HUT_G8=0: as gen 9
        q = (389.0, 2398.0) if W.prop('hooch_b', 389.0, 2398.0, None, 164.0, fit='min', check=True, pad=4.0) is not None else \
            W.fit('hooch_b', 389.0, 2398.0, 164.0, search=60.0, step=15.0, max_slope=14.0, fit='min', pad=4.0, within=(c[0], c[1], 790.0))
        if q is not None:
            placed.append((q[0], q[1], W.last_yaw if HUT_YAW else 164.0))
            print('village: hut %d at the gen 8 spot (%.0f, %.0f), yaw %.0f' % (len(placed), q[0], q[1], placed[-1][2]))
        else:
            print('village: the gen 8 hut spot (389, 2398) is blocked (see "did not fit")')
    for r_ in (600.0, 640.0, 680.0, 720.0, 760.0):
        for a_ in np.arange(5.0, 360.0, 10.0):
            if len(placed) >= hut_min: break
            if 195.0 < a_ < 285.0: continue
            x, y = L.pol(c, r_, a_)
            if min(math.hypot(x - p[0], y - p[1]) for p in placed) < 240.0: continue
            yaw = a_ + 180.0; q = None
            for yw_ in (yaw, yaw + 90.0):
                q = W.fit('hooch_b', x, y, yw_, search=90.0, step=30.0, max_slope=14.0, fit='min', pad=16.0, within=(c[0], c[1], 790.0))
                if q is not None: yaw = W.last_yaw if HUT_YAW else yw_; break
            if q is not None: placed.append((q[0], q[1], yaw)); print('village: hut %d (MV_VILLAGE_HUT_MIN) at (%.0f, %.0f), r %.0f' % (len(placed), q[0], q[1], math.hypot(q[0] - c[0], q[1] - c[1])))
    platforms([(c[0] + r_ * math.cos(math.radians(a_)), c[1] + r_ * math.sin(math.radians(a_)), a_ + 90.0, True) for r_ in (330.0, 400.0, 470.0, 540.0, 610.0)
               for a_ in np.arange(5.0, 360.0, 12.0) if not 195.0 < a_ < 285.0])
    # pass 2 review: three cook fires in front of huts (the yard ones were crowded out), each with its pots and a smoke column on one
    nfire = 0
    for (x, y, yaw) in placed:
        if nfire >= 3: break
        for (fw_, lt_) in ((200.0, 70.0), (200.0, -70.0), (230.0, 0.0), (-200.0, 60.0), (-200.0, -60.0)):
            q = W.fit('cook_fire', *local(x, y, yaw, fw_, lt_), rng.uniform(0, 360), search=60.0, step=20.0, pad=8.0, within=(c[0], c[1], 760.0))
            if q is not None:
                W.particle(q[0], q[1], gz(*q) + 10.0, FIRE); W.sites['fires'].append((q[0], q[1], gz(*q) + 10.0))
                # overhaul 1: no smokestack over the village cook fire (the burnt hut on the east side keeps its column)
                clutter(rng, [('water_jar', 1), ('rice_basket', 1), ('log_fallen', 1)], q[0], q[1], 50.0, 90.0)
                nfire += 1; break
    nh = 0
    for (x, y, yaw) in placed:
        nh += 1
        # a fenced garden on one side of the hut: taro and greens in rows
        sd0 = 1 if nh % 2 else -1; spot = None
        for (sd, lat, fw) in ((sd0, 185.0, -70.0), (-sd0, 185.0, -70.0), (sd0, 230.0, 0.0), (-sd0, 230.0, 0.0), (sd0, 185.0, 60.0), (-sd0, 185.0, 60.0)):
            gx_, gy_ = local(x, y, yaw, fw, sd * lat)
            if all(W.free(*local(gx_, gy_, yaw, ox, oy), 26.0) for ox in (-50, 0, 50) for oy in (-36, 0, 36)) and math.hypot(gx_ - c[0], gy_ - c[1]) < 760.0: spot = (gx_, gy_, sd); break
        if spot is not None:
            gx_, gy_, sd = spot
            for (ox, oy, fyaw) in ((-62, 0, 90.0), (0, sd * 56, 0.0)):         # two sides only: three and the hut wall made a pen (a stuck pocket)
                W.prop('bamboo_fence', *local(gx_, gy_, yaw, ox, oy), None, yaw + fyaw, fit='min', check=True, pad=3.0)
            for _ in range(5):
                px_, py_ = local(gx_, gy_, yaw, rng.uniform(-48, 48), rng.uniform(-40, 40)); m = (S.TARO + S.TROPICAL_S)[rng.randint(len(S.TARO) + len(S.TROPICAL_S))]
                if W.free(px_, py_, 10.0): W.prop(None, px_, py_, gz(px_, py_) - 1.0, rng.uniform(0, 360), stock=m, solid='0', reg=True, scale=rng.uniform(0.5, 0.8))     # registered: later clutter keeps out of the beds
        clutter(rng, [('rice_basket', 2), ('water_jar', 1)], *local(x, y, yaw, 215.0, 0.0), 10.0, 50.0)
        bx_, by_ = local(x, y, yaw, -210.0, 0.0)
        clutter(rng, [(('haystack', 'pig_pen', 'drying_rack')[nh % 3], 1)], bx_, by_, 0.0, 60.0, face=yaw)
        if nh == 3:      # the bombed east side: smoke from a burnt hut
            W.particle(x, y, gz(x, y) + 150.0, SMOKESTACK)
    for a in np.arange(15.0, 360.0, 45.0):                  # 12 Nov review: the yard read empty between the huts
        clutter(rng, [('rice_basket', 2), ('water_jar', 2), ('fish_trap', 1), ('drying_rack', 1), ('haystack', 1)], *L.pol(c, rng.uniform(260.0, 520.0), a), 20.0, 110.0)
    # ---- hedge banks and bamboo thickets round the outside of the terrace (converted foliage; walk-through), wherever one fits
    nx_ = 0
    for logical, want, a0 in (('hedge', 5, 6.0), ('bamboo_thicket', 8, 0.0)):
        model = M.static(logical); got = 0
        if not M.is_ext(model): continue
        for a in np.arange(a0, 360.0 + a0, 12.0):
            if got >= want: break
            for rr_ in (690.0, 730.0, 770.0):
                x, y = L.pol(c, rr_, a)
                rd_, hw_ = L.road_dist(np.array([x]), np.array([y]))
                if rd_[0] < hw_[0] + 100.0 or float(L.slope(x, y)) > 22.0: continue
                if W.prop(None, x, y, None, a + (0.0 if logical == 'hedge' else rng.uniform(0, 360)), stock=model, solid='0', fit='min', check=True, pad=30.0,
                          _quiet=True) is not None: got += 1; break
        nx_ += got
    for a in np.arange(0.0, 360.0, 13.0):                         # broken fence ring at the edge of the terrace
        if rng.uniform() < 0.45: continue
        x, y = L.pol(c, 610.0 + rng.uniform(-14, 14), a)
        W.prop('bamboo_fence', x, y, None, a + 90.0 + rng.uniform(-6, 6), fit='min', check=True, pad=6.0)
    clutter(rng, [('rice_basket', 8), ('water_jar', 6), ('haystack', 3), ('drying_rack', 3), ('fish_trap', 2), ('log_fallen', 2)], c[0], c[1], 120.0, 560.0)
    for a in np.arange(15.0, 360.0, 40.0):                        # palms between the huts
        x, y = L.pol(c, rng.uniform(250, 600), a + rng.uniform(-12, 12)); m = S.PALMS[rng.randint(len(S.PALMS))]
        W.prop(None, x, y, gz(x, y) - 4.0, rng.uniform(0, 360), stock=m, trunk=S.TRUNK[m], check=True, pad=30.0, scale=rng.uniform(0.9, 1.15))
    W.sites['seeds'] += [c]
    print('village: %d hooches, %d platforms, %d market stalls, %d cook fires, shrine %s, %d hedges / thickets' % (nh, npl, nst, nfire, 'yes' if sh_ else 'NO', nx_))


def temple():
    """temple D. Overhaul 5 track D: a walled Angkor-style complex (C3 enclosure, C2 gallery, C1 terrace and prasat) built by
    tools/mv_temple.py; the pass 1-3 knoll platform, khmer_tower / khmer_gate and the procedural lions are retired (the old function is
    kept in out/scratch_ov5/trackd/old_temple.py and in git history)"""
    import mv_temple
    return mv_temple.build()


def wreck(model, x, y, yaw):
    """round 6 J8 (PLAN_R6 V9 / V10 hook): a burnt wreck mv_overlay scorches round and mv_dress_mil gives tracks; W.wrecks is set only
    with MV_PLACES_WRECKS (else they fall back to their own heuristic)"""
    if hasattr(W, 'wrecks') and model: W.wrecks.append(dict(model=model, x=float(x), y=float(y), yaw=float(yaw)))


def crash_site():
    rng = np.random.RandomState(4115)
    c = L.CRASH; z = gz(*c)
    road = L.ROADS[0][1]
    W.keep_path([road[2], c, road[4]], 72.0, name="road"); W.keep_path([c, L.ROADS[3][1][1]], 50.0, name='road')
    # (fix pass 16 Dec: the crate was at (+190, -190), its corner in the lowered cloth's fly line like flag A's: 40 u further south)
    flag_site('e', c[0] + 60.0, c[1] - 130.0, crate=(c[0] + 190.0, c[1] - 230.0), crate_yaw=60.0)
    # the C-123: fuselage north of the road, a wing torn off behind it, an engine further along the slide, burning
    fx, fy, fyaw = L.C123                                   # layout flattens the ground under its cargo floor
    W.prop('c123_fuselage', fx, fy, None, fyaw, fit='min', dz=-2.0); wreck(S.mv('c123_fuselage'), fx, fy, fyaw)      # W4 fix pass: 2 u lower (aimed at check 15's ground hug, 1,598 u2; that turned out to be the curved hull crossing the flat ground, not a face lying in it: the check now tests the face's tilt against the ground)
    # the torn wing: on the flattest free spot of the slide (12 Nov review: on a slope fit='min' buried half of it; a wing is 20 u thick)
    cand = sorted(((relief(S.mv('c123_wing'), *local(fx, fy, fyaw, wx_, wy_), fyaw + 64.0), wx_, wy_) for wx_ in (-360.0, -260.0, -160.0, -60.0) for wy_ in (480.0, 560.0, 640.0, 720.0, 800.0)))
    for (rl_, wx_, wy_) in cand:
        if rl_ > 12.0: break
        if W.prop('c123_wing', *local(fx, fy, fyaw, wx_, wy_), None, fyaw + 64.0, fit='min', check=True, _quiet=True) is not None:
            wreck(S.mv('c123_wing'), *local(fx, fy, fyaw, wx_, wy_), fyaw + 64.0); break
    else: W.big_skips.append('c123_wing: no free spot with under 12 u of relief')
    ex, ey = local(fx, fy, fyaw, 470.0, -150.0)
    if W.prop('c123_engine', ex, ey, None, fyaw + 30.0, fit='min', check=True) is not None:
        wreck(S.mv('c123_engine'), ex, ey, fyaw + 30.0)
        W.particle(ex, ey, gz(ex, ey) + 30.0, FIRE); W.particle(ex, ey, gz(ex, ey) + 60.0, SMOKE_DARK)
    W.particle(*local(fx, fy, fyaw, -300.0, 0.0), z + 120.0, SMOKESTACK)
    slide = [local(fx, fy, fyaw, t, 0.0) for t in (-900.0, -500.0, 0.0, 500.0)]      # the swath it cut through the trees
    for (dx, dy) in ((-160, -230), (200, -250), (-330, 40), (330, 60), (-60, 480), (420, 330)):
        if W.prop('cargo_pallet', c[0] + dx, c[1] + dy, None, rng.uniform(0, 360), check=True, pad=4.0) is not None and rng.uniform() < 0.7:
            W.prop('parachute_silk', c[0] + dx + rng.uniform(-90, 90), c[1] + dy + rng.uniform(60, 120), None, rng.uniform(0, 360), check=True, solid='0')
    clutter(rng, [('supply_stack', 3), ('ammo_crate', 3), ('drum_od', 2), ('rucksack', 3), ('jerry_can', 2)], c[0], c[1], 90.0, 420.0)
    debris(rng, fx, fy, 200.0, 420.0, n=14, kit=(('ammo_can', 3), ('ammo_crate', 2), ('drum_od', 1), ('rucksack', 2), ('jerry_can', 2)))
    debris(rng, ex, ey, 60.0, 170.0, n=8, kit=(('drum_rust', 1), ('ammo_can', 1)))
    for t_ in (-380.0, -620.0, -840.0):                      # the swath: splintered trunks along the slide
        lx_, ly_ = local(fx, fy, fyaw, t_, rng.uniform(-90, 90))
        if float(L.slope(lx_, ly_)) < 16.0: W.prop(('log_fallen', 'root_tangle')[int(t_) % 2], lx_, ly_, None, fyaw + rng.uniform(-30, 30), check=True, pad=6.0)
    # the rubber plantation: straight rows over the terrace, gapped along the road and the crash swath
    n = 0; ca, sa = rot(14.0)
    for i in np.arange(-840.0, 841.0, 128.0):
        for j in np.arange(-840.0, 841.0, 92.0):
            x = c[0] + ca * i - sa * j + rng.uniform(-7, 7); y = c[1] + sa * i + ca * j + rng.uniform(-7, 7)
            if math.hypot(x - c[0], y - c[1]) > L.CRASH_R + 200.0 or float(L.slope(x, y)) > 16.0: continue
            if float(L.seg_dist(np.array([x]), np.array([y]), slide)[0][0]) < 150.0: continue
            rd, hw = L.road_dist(np.array([x]), np.array([y]))
            if rd[0] < hw[0] + 60.0: continue
            if W.prop('rubber_tree', x, y, gz(x, y) - 3.0, rng.uniform(0, 360), trunk=S.TRUNK_MV['rubber_tree'], check=True, pad=14.0,
                      scale=rng.uniform(0.92, 1.1)) is not None: n += 1
    W.sites['seeds'] += [(c[0], c[1] - 60.0)]
    print('crash site: %d rubber trees' % n)


# ================================================================ waterfall, marsh, karst, roads, craters
def foreground(X, Y, road=280.0):
    """(overhaul 7 V4) where players walk and look at plants up close: within `road` of a road's edge, 900 u of a flag, the two
    bases' working areas and temple D's courts -> bool array"""
    X = np.asarray(X, float); Y = np.asarray(Y, float)
    rd, hw = L.road_dist(X, Y)
    m = (rd - hw) < road
    for _, _, (fx, fy) in L.FLAGS: m |= np.hypot(X - fx, Y - fy) < 900.0
    m |= np.hypot(X - L.CT_BASE[0], Y - L.CT_BASE[1]) < 1300.0
    m |= np.hypot(X - L.T_BASE[0], Y - L.T_BASE[1]) < 1000.0
    m |= np.hypot(X - L.TEMPLE[0], Y - L.TEMPLE[1]) < L.TEMPLE_FOOT + 300.0
    m |= np.hypot(X - L.FALL_X, Y - float(L.river_y(L.FALL_X))) < 900.0      # the falls: a play spot (gen-2 review: reed cards in shot)
    return m


def round_box(shape, c, hxy, z0, z1, R):
    """(overhaul 7 V3) every vertex of a (subdivided) box moved onto the rounded box with the same extents: edges and corners become
    quarter rounds of radius R (the bottom, z0, stays square: it is buried)"""
    v, f, m = shape
    V = np.asarray(v, float).copy()
    cz = (z0 + z1) / 2.0; h = np.array([hxy[0], hxy[1], (z1 - z0) / 2.0])
    R = min(R, *(h * 0.95))
    q = V - np.array([c[0], c[1], cz])
    inner = h - R
    k = np.clip(q, -inner, inner)
    d = q - k
    dn = np.linalg.norm(d, axis=1)
    top = q[:, 2] > -inner[2]                                        # not on the bottom band: rounded in 3D
    ok = (dn > 1e-6) & top
    q[ok] = k[ok] + d[ok] / dn[ok, None] * R
    # the bottom band (buried, and the first few u over the ground): vertical edges rounded in plan only, so the sides run straight down
    lo = ~top
    d2 = d[:, :2]; dn2 = np.linalg.norm(d2, axis=1); ok2 = lo & (dn2 > 1e-6)
    q[ok2, :2] = k[ok2, :2] + d2[ok2] / dn2[ok2, None] * R
    V = q + np.array([c[0], c[1], cz])
    return ([tuple(p) for p in V], f, m)


# overhaul 7 world pass (audit offender 7: the falls boulders read as laid-stone "pills" with a texture seam over the crown):
# Valve's natural rock face (de_ancient ground_rock_04: strata, not ground_rock_01's cobbles) with its moss blend, wrapped round the
# boulder (rock_uvs), a few fracture facets and a second, finer noise octave, normals smoothed. MV_BOULDER_V2=0 = the old boulders.
BOULDER_MAT = 'materials/de_ancient/hr_ancient_blend_groundrock04-groundmoss02-wet-b.vmat'
vmesh.TEX_SIZE.setdefault(BOULDER_MAT, (1024, 1024))
BOULDER_V2 = os.environ.get('MV_BOULDER_V2', '1') != '0'


def rock_uvs(v, f, cx, cy, rep=320.0):
    """per face corner uvs (texture repeats) for a rock round a vertical axis at (cx, cy): u = angle x horizontal radius (arc length
    round the rock), v = z + (r_max - r) (up the side, then on inward over the crown), so the picture runs on over the top without
    the planar default's seam where a face's dominant axis changes; the strata of a rock texture stay level. rep: world u per repeat"""
    V = np.asarray(v, float)
    dx, dy = V[:, 0] - cx, V[:, 1] - cy
    r = np.hypot(dx, dy); a = np.arctan2(dy, dx); rmax = float(r.max())
    rm = max(float(np.median(r[V[:, 2] < np.median(V[:, 2])])), 1.0)     # one radius for the whole rock: u is the same at a shared corner
    out = []
    for fc in f:
        ang = a[fc].copy(); a0 = ang[0]
        ang = a0 + (ang - a0 + np.pi) % (2 * np.pi) - np.pi          # unwrapped round the face's first corner (the one seam: angle +-pi)
        rr = r[fc]
        out.append([(float(ang[k] * rm / rep), float((V[i, 2] + (rmax - rr[k])) / rep)) for k, i in enumerate(fc)])
    return out


def arc_uvs(v, f, cx, cy, r, sec, rep=256.0):
    """per face corner uvs (repeats) for a section swept along a circle arc round (cx, cy) at radius r (berm_arc): u = arc length at
    radius r, v = the distance along the section's outline (each corner's nearest section corner, the section's y over the ground of
    its path point), so the texture follows the bank and runs on over the crest without a seam. A face whose corners share one angle
    (an end cap) gets planar uvs in its own plane (radial offset, z)"""
    V = np.asarray(v, float)
    dx, dy = V[:, 0] - cx, V[:, 1] - cy
    rr = np.hypot(dx, dy); a = np.arctan2(dy, dx)
    # review fix: unwrap round the arc's middle (the circular mean), so u runs on without a jump where atan2 wraps at +-180 deg (an
    # arc of 128-288 deg often crosses it: the faces either side differed by 2 pi r / rep repeats there)
    am = math.atan2(float(np.sin(a).sum()), float(np.cos(a).sum())); a = am + (a - am + np.pi) % (2 * np.pi) - np.pi
    gp = L.height(cx + r * np.cos(a), cy + r * np.sin(a))                  # ground at the path point the corner was swept from
    S_ = np.asarray(sec, float)
    # the section runs foot - foot - crest - crest: measure the outline from the first foot the other way round, up over the crest
    order = [0] + list(range(len(S_) - 1, 0, -1))
    cum2 = np.zeros(len(S_)); acc = 0.0
    for k in range(1, len(order)):
        acc += float(np.hypot(*(S_[order[k]] - S_[order[k - 1]]))); cum2[order[k]] = acc
    loc = np.stack([rr - r, V[:, 2] - gp], 1)
    near = np.argmin(((loc[:, None, :] - S_[None, :, :]) ** 2).sum(2), 1)
    vv = cum2[near]
    out = []
    for fc in f:
        ang = a[fc].copy(); a0 = ang[0]
        ang = a0 + (ang - a0 + np.pi) % (2 * np.pi) - np.pi
        if np.ptp(ang) * r < 0.5:                                           # an end cap
            out.append([(float((rr[i] - r) / rep), float(V[i, 2] / rep)) for i in fc])
        else:
            out.append([(float(ang[k] * r / rep), float(vv[i] / rep)) for k, i in enumerate(fc)])
    return out


def facet(shape, c, seed, n=3, depth=0.22, size=100.0):
    """fracture facets: n random tilted planes through the rock's upper half; vertices past a plane are pulled most of the way onto it
    (topology kept, so the mesh stays closed), which reads as a broken flat face once the normals are smoothed"""
    v, f, m = shape
    V = np.asarray(v, float).copy(); rr = np.random.RandomState(9100 + seed)
    for _ in range(n):
        az = rr.uniform(0, 2 * np.pi); tilt = math.radians(rr.uniform(30, 65))
        nv = np.array([math.cos(az) * math.sin(tilt), math.sin(az) * math.sin(tilt), math.cos(tilt)])
        d = V @ nv; w = d.max() - depth * size * rr.uniform(0.6, 1.0)
        over = np.maximum(d - w, 0.0)
        V -= np.outer(over * 0.85, nv)
    return ([tuple(p) for p in V], f, m)


# fix round 23 Dec 2026 (our look list: "rock towers at the falls too alike"): the six rocks round the fall were one rounded box each with a
# little noise, all with the same round mossy cap. Each now has a build of its own before the facets and the noise: 1 a tower split by a
# deep cleft, its outer half broken off lower; 2 a leaning slab with a sloping crest; 3 a low block on a wide ledge; 4 a bare, pointed
# stump turned on its corner; 7 ribs with a stepped crown; 8 a stack of three blocks, undercut at the joints. Nothing reaches outside the
# old footprint (parts only move inward and down), so the clearances to the lip, the gate and the walkway stay. MV_FALLS_ROCKS=0: as before
FALLS_ROCKS = os.environ.get('MV_FALLS_ROCKS', '1') != '0'
FALLS_MOSS = {1: 0.9, 2: 0.55, 3: 1.1, 4: 0.30, 7: 0.75, 8: 1.0}


def falls_rock(shape, c, hxy, z0, z1, k):
    """the build of falls boulder k (1, 2, 3, 4, 7, 8): shape = the subdivided box pulled onto its rounded box"""
    v, f, m = shape; V = np.asarray(v, float).copy(); hx, hy = hxy; rr = np.random.RandomState(9700 + k)
    X, Y = (V[:, 0] - c[0]) / hx, (V[:, 1] - c[1]) / hy; T = np.clip((V[:, 2] - z0) / (z1 - z0), 0.0, 1.0); H = z1 - z0
    S = lambda a, b, q: (lambda t: t * t * (3.0 - 2.0 * t))(np.clip((q - a) / (b - a), 0.0, 1.0))
    up = S(0.30, 0.55, T)                                  # the buried foot stays as it is
    a = np.arctan2(Y, X); dz = np.zeros(len(V)); s = np.ones(len(V)); sx = np.zeros(len(V)); sy = np.zeros(len(V)); out = 1.0 if c[1] > L.river_y(c[0]) else -1.0      # out: away from the water
    if k == 1:
        q = Y * out - 0.12 + 0.35 * X + 0.10 * np.sin(5.0 * T); cleft = np.exp(-(q / 0.13) ** 2) * up
        dz = -0.34 * H * S(0.0, 0.16, q) * S(0.45, 1.0, T) - 0.20 * H * cleft * S(0.6, 1.0, T); s = 1.0 - 0.30 * cleft - 0.10 * S(0.5, 1.0, T)
    elif k == 2:
        s = 1.0 - 0.36 * S(0.35, 1.0, T); sy = out * 0.30 * hy * S(0.35, 1.0, T); sx = -0.16 * hx * S(0.35, 1.0, T)
        dz = -0.30 * H * np.clip(0.5 - 0.5 * Y * out + 0.25 * X, 0.0, 1.2) * S(0.55, 1.0, T)      # the crest runs down toward the water
    elif k == 3:
        s = 1.0 - 0.36 * S(0.50, 0.60, T) * (0.75 + 0.25 * np.sin(2.0 * a + 0.8)); dz = -0.16 * H * S(0.62, 1.0, T) - 0.05 * H * np.sin(3.0 * a) * up; sx = -0.14 * hx * S(0.50, 0.60, T)
    elif k == 4:
        sq = 1.0 / np.maximum(np.abs(np.cos(a - 0.6)) + np.abs(np.sin(a - 0.6)), 1.0); s = (1.0 + (1.30 * sq - 1.0) * up * 0.8) * (1.0 - 0.52 * S(0.40, 1.0, T)); s = np.minimum(s, 1.0)
        sx = 0.12 * hx * S(0.45, 1.0, T); dz = -0.10 * H * (0.5 + 0.5 * np.sin(a * 2.0 + 1.0)) * S(0.6, 1.0, T)
    elif k == 7:
        rib = 0.5 + 0.5 * np.cos(5.0 * a + 0.9 + 0.8 * np.sin(4.0 * T)); s = 1.0 - (0.20 * (1.0 - rib) ** 1.5 + 0.12 * S(0.55, 1.0, T)) * up
        st = np.floor((a + np.pi) / (2 * np.pi) * 5.0 + 0.2) % 5; dz = -H * np.array([0.02, 0.22, 0.10, 0.30, 0.15])[st.astype(int)] * S(0.55, 1.0, T)
    elif k == 8:
        for t0_, w, off, tw in ((0.58, 0.035, (-0.07, 0.10 * out), 0.10), (0.79, 0.030, (0.10, -0.02 * out), 0.16)):
            s = s * (1.0 - 0.17 * np.exp(-((T - t0_ - 0.03 * np.sin(2.0 * a + 9.0 * t0_)) / w) ** 2)) * (1.0 - tw * S(t0_, t0_ + 0.03, T)); sx = sx + off[0] * hx * S(t0_, t0_ + 0.03, T); sy = sy + off[1] * hy * S(t0_, t0_ + 0.03, T)
        dz = -0.10 * H * (0.5 + 0.5 * np.cos(a - 2.2)) * S(0.8, 1.0, T)
    P_ = np.stack([c[0] + np.clip(X * s + sx / hx, -1.0, 1.0) * hx, c[1] + np.clip(Y * s + sy / hy, -1.0, 1.0) * hy, V[:, 2] + dz], 1)
    return ([tuple(p) for p in P_], f, m)


def waterfall():
    import mv_waterfall as WF
    rng = np.random.RandomState(4121)
    x = L.FALL_X; y = float(L.river_y(x)); wz = L.UPPER_WATER_Z
    # 12 Nov review: the designed path behind the fall was missing. The river now leaves the cliff over a rock lip and falls 112 u out from
    # it; a shelf 10 u over the pool runs behind the curtain from bank to bank (80 u of headroom under the lip).
    # overhaul 6 W5 (Playtest 7: "the small waterfall doesn't make a waterfall"): the 7 de_anubis water_wall02 curtains (7 u thick, 690 u
    # wide over a 432-u lip, scrolling up) are gone; tools/mv_waterfall.py builds the fall (three layered sheets over the full lip width,
    # from the lip water to under the pool, foam ring, stock particles, sound, wet lip rocks) after the lip below. Its numbers live there.
    CUR = WF.CUR
    # fix round 24 Dec (skink52: "the sides of the waterfall float", "it's not dirt the waterfall falls off, it's solid stone"): one modelled
    # rock from bank to bank (tools/mv_falls_rock.py) stands for the slab, the curbs and boulders 1-4; MV_FALLS_BEDROCK=0: as before
    import mv_falls_rock as FRK
    slab, curbs = WF.lip_shapes(P, ME, TER.BLEND_ROCK)       # the rock lip under the lip water and its two side curbs (overhaul 6 W5: moved there)
    if FRK.ON: FRK.build(W); curbs = []
    else: W.shape(slab, paint=lambda p: 0.15)
    WF.lip_water(W.group, TER.WATER)       # the lip's water, from the upper river's slanted end line to the lip edge (W5)
    for cb in curbs:                       # rock curbs along both sides of the lip: the sheet's long edges end in them, not in the air
        W.shape(cb, paint=lambda p: 0.2)
    WF.build(W)                            # overhaul 6 W5: the fall itself
    shelf_z = L.WATER_Z + 10.0
    # playtest 1: down to under the plunge pool's new bed (the channel is CHANNEL_D deep now; at WATER_Z - 60 the shelf floated over it)
    W.shape(P.box((x + 22.0, y - 240.0, L.WATER_Z - L.CHANNEL_D - 50.0), (x + 100.0, y + 240.0, shelf_z), mat=TER.BLEND_ROCK), paint=lambda p: 0.3)
    W.surface(x + 22.0, y - 240.0, x + 100.0, y + 240.0, shelf_z)
    W.sites['waypoints'].append(('behind the waterfall', x + 62.0, y, shelf_z))
    for dy in (() if FRK.ON else (-280.0, 280.0)): W.prop(None, x + 60.0, y + dy, gz(x + 60.0, y + dy) - 1.0, rng.uniform(0, 360), stock=S.FERNS[rng.randint(len(S.FERNS))], solid='0', reg=False, scale=1.3)      # at the shelf ends, not under the lip
    # boulders flanking the fall and in the pool: noise-deformed blocks with the rock / moss blend painted by height
    for (dx, dy, sx, sy, sh, seed) in ((-40, -372, 230, 190, 230, 1), (-30, 382, 250, 180, 260, 2), (200, -330, 150, 130, 120, 3), (210, 340, 140, 150, 110, 4),
                                       (-200, -340, 260, 200, 280, 7), (-210, 350, 240, 220, 300, 8)):
        if FRK.ON and seed <= 4: W.keep(x + dx, y + dy, max(sx, sy) * 0.6, name='boulder'); continue      # part of the bedrock now
        # (overhaul 6 final fix) 5 and 6, the two pool boulders at (260, -60) / (330, 120), are gone: the river rocks below stand there
        # (moved onto the bank in the 21 Dec generation they read as flat mossy boxes in the falls shot; out/ov6/fixfinal/patch_boulders.py)
        cx, cy = x + dx, y + dy; zb = min(gz(cx - sx / 2, cy), gz(cx + sx / 2, cy), gz(cx, cy)) - 50.0
        # W7 review (W7-R2): the two pool boulders (5, 6) stood on the deep bed: one topped out 11 u over the water as a flat mossy
        # slab, the other under it. A pool boulder now breaks the surface by 22-30 u, rounder (more noise, one more subdivision) and
        # mostly bare wet rock (moss only on its crown)
        pool = zb + sh + 50.0 < L.WATER_Z + 24.0
        if pool: sh = L.WATER_Z + 22.0 + 4.0 * seed % 9 - zb - 50.0
        if pool:
            # overhaul 6 integration (W7 leftover: the noised box still read as a flat mossy slab on the water in the falls shot): a pool
            # boulder is one of Valve's carved stair rocks (de_aztec rock_07, moss_wet) at 2.8 x, tipped 12-28 deg, breaking the surface
            # by about 30 u, on the old block sunk 18 u under the water
            import mv_khmer as KH
            rr = np.random.RandomState(7300 + seed); ang = float(rr.uniform(0, 360))
            # (integration: map pass 1 placed three, 3.6 / 3.0 / 2.4 x, which check_world 3 called interpenetrating solids; pass 2 made the
            # two leaning ones non-solid at 2.4 / 2.0 x and check_play 6 called them dressing inside a solid. One rock per boulder now: the
            # final map had the two small ones dropped by patch_vmap (out/ov6/integ/patch_rocks.json), which this matches; the draws of
            # the other two are kept so the big rock's pose stays the same)
            for k_, (key, sc_, off, dz_) in enumerate((('rock_07', 2.8, 0.0, 4.0), ('rock_05', 2.4, 0.62, -3.0), ('rock_03', 2.0, 0.58, -6.0))):
                a_ = math.radians(ang + 140.0 * k_); r_ = off * 0.5 * max(sx, sy)
                if k_:
                    rr.uniform(0, 360); rr.uniform(12, 28); rr.choice([-1, 1]); rr.uniform(8, 20); rr.choice([-1, 1]); continue
                # (overhaul 6 final fix) no boulder of this list is in the pool any more (5 and 6 moved onto the bank, see below): the
                # pool rocks are placed after this loop
                continue
            sh = L.WATER_Z - 18.0 - zb - 50.0         # the noised block below stays as their footing, 18 u under the water (its noise +-16)
        b = ME.subdivide(P.box((cx - sx / 2, cy - sy / 2, zb), (cx + sx / 2, cy + sy / 2, zb + sh + 50.0), mat=TER.BLEND_ROCK), 4 if pool else 3)
        # overhaul 7 V3 (skink52: "the blocks next to the waterfall have heavy green blends on their sides but the top is cut squarely ...
        # just a hard 90 degrees"): the subdivided box is pulled onto a rounded box (radius 38 % of its smaller side; the buried bottom
        # stays square) before the noise, one more subdivision, so the crown rolls over into the sides
        if not pool and os.environ.get('MV_ROUND_BOULDERS', '1') != '0':
            b = round_box(ME.subdivide(P.box((cx - sx / 2, cy - sy / 2, zb), (cx + sx / 2, cy + sy / 2, zb + sh + 50.0), mat=TER.BLEND_ROCK), 10),
                          (cx, cy), (sx / 2, sy / 2), zb, zb + sh + 50.0, (0.26 if FALLS_ROCKS else 0.38) * min(sx, sy))
            if FALLS_ROCKS: b = falls_rock(b, (cx, cy), (sx / 2, sy / 2), zb, zb + sh + 50.0, seed)
        b = ME.noise(b, min(sx, sy) * (0.2 if pool else 0.09), 60.0 if pool else 80.0, seed)
        zt = zb + sh + 50.0
        uvm = None
        if not pool and BOULDER_V2:
            b = facet(b, (cx, cy), seed, n=3, size=min(sx, sy))
            b = ME.noise(b, min(sx, sy) * 0.025, 26.0, seed + 50)          # a finer octave: chips and lumps on the facets
            b = (b[0], b[1], [BOULDER_MAT if mm == TER.BLEND_ROCK else mm for mm in b[2]])
            uvm = ('rock', cx, cy, 320.0)
            Vb = np.asarray(b[0], float); zt = float(Vb[:, 2].max())         # the facets lowered the crown: moss follows the real top
        if pool: W.shape(b, paint=lambda p, zt=zt: max(0.0, min(0.55, 0.55 * (p[2] - (zt - 18.0)) / 18.0)), smoothing=70.0)
        elif uvm:
            # moss on the crown and the up-facing facets only (fBm-broken edge), wet bare rock down the sides
            W.shape(b, paint=lambda p, zt=zt, sh=sh, sd=seed: max(0.0, min(1.0, (1.15 * FALLS_MOSS.get(sd, 1.0) if FALLS_ROCKS else 1.15) * (p[2] - (zt - sh * 0.42)) / (sh * 0.42)
                                                                          + 0.35 * float(fbm(p[0] * 0.02, p[1] * 0.02, p[2] * 0.02, 2, seed=sd)))),
                    smoothing=70.0, uvmap=uvm)
        else: W.shape(b, paint=lambda p, zt=zt, sh=sh: max(0.0, min(1.0, 0.25 + 0.75 * (p[2] - (zt - sh * 0.5)) / (sh * 0.5))), smoothing=70.0)
        if uvm and os.environ.get('MV_BOULDER_RUBBLE', '1') != '0':
            # fallen chips round the foot (Valve's rubble edge strips, moss skin, no collision): the rock sheds onto the bank instead of
            # standing on it like a placed block. Origin just inside the rounded footprint, +y out
            rr_ = np.random.RandomState(9300 + seed)
            for k_ in range(2):
                ph = rr_.uniform(0, 2 * np.pi); c_, s_ = math.cos(ph), math.sin(ph)
                rad = 1.0 / max(((abs(c_) / (sx / 2)) ** 4 + (abs(s_) / (sy / 2)) ** 4) ** 0.25, 1e-6) - 14.0
                px_, py_ = cx + c_ * rad, cy + s_ * rad
                mdl = S.RUBBLE_EDGE_128[rr_.randint(2)] if k_ else S.EDGE_DEBRIS[0]      # (the 256-u strips run straight past a round rock's foot)
                if WF and np.hypot(px_ - (L.FALL_X + 150.0), py_ - y) < 260.0: continue     # not into the plunge pool / the curtain
                # overhaul 7 round 3 (gen 5, check_play 6: two strips under water at (-5628, -521) / (-5690, -507)): on dry ground only,
                # the carved ground (layout.height: the river carve and the plunge basin) WET_CLEAR over the water (water_z: these two
                # were by the boulder upstream of the fall, under UPPER_WATER_Z)
                if gz(px_, py_) <= water_z(px_) + WET_CLEAR: continue
                # (round 4) not where the slope along it would bury it whole (World.hidden_strip: gen 7a's (-5519, 176) / (-5334, 111))
                if W.hidden_strip(mdl, px_, py_, math.degrees(ph) - 90.0, 1.0, 'min', -2.0): continue
                # (review) fit 'min': the lowest ground under the strip's footprint, so its outer end never floats on a sloping bank
                W.prop(None, px_, py_, None, math.degrees(ph) - 90.0, stock=mdl, solid='0', reg=False, tag='rock', fit='min', dz=-2.0,
                       skin='default' if k_ else 'grey_wet', fademindist='2600', fademaxdist='3200')
        W.keep(cx, cy, max(sx, sy) * 0.6, name='boulder')
        # overhaul 6 W5: the boulders join the stone mask (W4.1), so sweep_stone() drops scatter the wall dressing put where a boulder
        # now stands (W4 fix pass: check_world 13's one hit was an edge-cluster fern at (-5712, 154) inside boulder 2)
        bv, bf = np.asarray(b[0], float), b[1]
        bt = np.array([(bv[fc[0]], bv[fc[k]], bv[fc[k + 1]]) for fc in bf for k in range(1, len(fc) - 1)], float)
        bt = bt[bt[:, :, 2].max(1) > L.height(bt.mean(1)[:, 0], bt.mean(1)[:, 1]) - 2.0]
        W.stone.add_tris(bt)
    # (overhaul 6 final fix, the falls shot: the pool boulders were Valve's carved stair rock, read as two flat slabs lying across the
    # fall's foot) two rounded wet river rocks (de_aztec aztec_river_rock_03, the lip's kind) at 2.3 x, level, their tops 26 / 34 u over
    # the pool, bottoms under its bed, where the pool boulders 5 / 6 stood; those two noised blocks moved onto the bank (above). In the
    # 21 Dec map these two came by patch (out/ov6/fixfinal/patch_pool.py: the generation had moved the boulders without them)
    # overhaul 7 round 3 (gen 5, check_world 3 / 15: both pool rocks interpenetrating and z-fighting another aztec_river_rock_03 at the
    # same spot): out/ov6/fixfinal/patch_pool.py added these two to the 21 Dec map in vis group 'gen', not ours (mv_gen), so every
    # generation since keeps that copy from the source map as user content and places its own on top of it. The copy is dropped from
    # the source map here (same model within 2 u of a rock this code places, outside our group); MV_POOL_DEDUPE=0 keeps it
    if os.environ.get('MV_POOL_DEDUPE', '1') != '0':
        W.pool_dupes = drop_template_copies(W.d, W.group, [(m_, x_, y_) for (m_, x_, y_, *_r) in WF.pool_rocks()])
        if W.pool_dupes: print('  waterfall: %d stale template cop%s of the pool rocks dropped from the source map' % (W.pool_dupes, 'y' if W.pool_dupes == 1 else 'ies'))
    for (model_, px_, py_, pz_, yaw_, sc_) in WF.pool_rocks():
        W.prop(None, px_, py_, pz_, yaw_, stock=model_, scale=sc_, solid='6', reg=False, tag='water', ring_ok=True)
    for _ in range(40):
        fx, fy = x + rng.uniform(-300, 520), y + rng.choice([-1, 1]) * rng.uniform(230, 520)
        m = (S.FERNS + S.TROPICAL_M)[rng.randint(len(S.FERNS) + 2)]
        if float(L.slope(fx, fy)) < 38.0 and gz(fx, fy) > L.WATER_Z + 4.0 and W.free(fx, fy, 14.0): W.prop(None, fx, fy, gz(fx, fy) - 2.0, rng.uniform(0, 360), stock=m, solid='0', reg=False, scale=rng.uniform(1.0, 1.7))
    TER.clip_box(x - 60.0, y - 260.0, wz - 24.0, x - 34.0, y + 260.0, wz + 200.0, W.group)      # nobody walks up the river from the lip
    W.sites['nonav'].append((x - 400.0, y - 500.0, x + 60.0, y + 500.0))


def water_z(x):
    """(overhaul 7 round 3) the river's water level at x: UPPER_WATER_Z above the fall, WATER_Z below (as mv_detail_ground)"""
    return L.UPPER_WATER_Z if x < L.FALL_X else L.WATER_Z


def drop_template_copies(d, group, targets, tol=2.0):
    """(overhaul 7 round 3) remove from the source map's world every prop entity outside `group` whose model and origin (within tol u)
    match one of targets [(model, x, y)]: a patched-in copy of something the generator now places itself. -> the number removed"""
    import vmapgen as VG
    world = VG.world_of(d); n = [0]

    def strip(node):
        ca = node.attr('children')
        if ca is None or not ca[2]: return
        keep = []
        for c in ca[2]:
            if c.type == 'CMapEntity' and c.get('customVisGroup', '') != group:
                ep = VG.props_of(c); o = c.get('origin') or (0.0, 0.0, 0.0)
                mdl = (ep.get('model') if ep is not None else '') or ''
                if any(mdl == m_ and abs(o[0] - x_) <= tol and abs(o[1] - y_) <= tol for (m_, x_, y_) in targets): n[0] += 1; continue
            strip(c); keep.append(c)
        ca[2] = keep
    strip(world)
    return n[0]


def marsh():
    rng = np.random.RandomState(4122)
    x = 5450.0; y = float(L.river_y(x)) + 150.0
    pm = M.static('pbr')
    if M.is_ext(pm):      # the intact PBR floats in the channel, nosed toward the south bank
        x = 5560.0; y = float(L.river_y(x)) - 40.0
        W.prop(None, x, y, L.WATER_Z - M.PBR_DRAFT, 172.0, stock=pm, tag='water')
        W.keep(x, y, 150.0, z=L.WATER_Z - 30.0, name='boat')
    else:
        W.prop('pbr_wreck', x, y, gz(x, y) - 2.0, 200.0)             # its origin is the river bed; the model already lists
        W.particle(x, y, L.WATER_Z + 60.0, SMOKESTACK)
    W.prop('sampan', 5180.0, float(L.river_y(5180.0)) - 190.0, L.WATER_Z - 8.0, 70.0, tag='water')
    nd = 0
    for _ in range(140):
        px = rng.uniform(L.MARSH_X0, L.MAP_X - 80.0); py = float(L.river_y(px)) + rng.uniform(-950, 950); g = gz(px, py)
        if not (L.WATER_Z - 14.0 < g < L.WATER_Z + 40.0) or nd >= 30: continue
        if W.prop('dead_tree', px, py, g - 5.0, rng.uniform(0, 360), trunk=S.TRUNK_MV['dead_tree'], check=True, pad=30.0, scale=rng.uniform(0.8, 1.2)) is not None: nd += 1
    for _ in range(8):                  # fish traps before the reeds, so the reeds keep off them (12 Nov review)
        px = rng.uniform(L.MARSH_X0, L.MAP_X - 200.0); py = float(L.river_y(px)) + rng.uniform(-600, 600)
        if abs(gz(px, py) - L.WATER_Z) < 16.0: W.prop('fish_trap', px, py, max(gz(px, py), L.WATER_Z - 6.0), rng.uniform(0, 360), check=True, tag='water')      # staked in the water
    n = 0
    for _ in range(900):
        px = rng.uniform(L.MARSH_X0 - 100.0, L.MAP_X - 40.0); py = float(L.river_y(px)) + rng.uniform(-1050, 1050); g = gz(px, py)
        if g < L.WATER_Z - 22.0 or g > L.WATER_Z + 26.0: continue
        if n < 330 and W.free(px, py, 22.0):
            W.prop('reeds', px, py, g - 2.0, rng.uniform(0, 360), solid='0', reg=False, scale=rng.uniform(0.9, 1.4)); n += 1
    nm_ = 0
    for logical, cnt, sc0, sc1, zlo, zhi in (('mangrove', 26, 0.8, 1.15, -16.0, 14.0), ('palm_nypa', 46, 0.9, 1.4, -6.0, 30.0)):
        model = M.static(logical)
        if not M.is_ext(model): continue
        k = 0
        for _ in range(cnt * 14):
            if k >= cnt: break
            px = rng.uniform(L.MARSH_X0 - 300.0, L.MAP_X - 120.0); py = float(L.river_y(px)) + rng.uniform(-1000, 1000); g = gz(px, py)
            if not (L.WATER_Z + zlo < g < L.WATER_Z + zhi): continue
            tr = M.TRUNK.get(model)
            # playtest 1: the banks are steeper since the channel is deeper: stand on the coarse terrain mesh's low side (as the nypa
            # palms of the understorey since pass 4), never on the smooth field over it
            zt_ = min(g, float(TER.mesh_low(px, py)[0])) - 3.0
            if W.prop(None, px, py, zt_, rng.uniform(0, 360), stock=model, solid='0', scale=rng.uniform(sc0, sc1), trunk=tr if tr is not None else 36.0, check=True, pad=20.0,
                      reg=tr is not None, tag='rooted in slope' if zt_ < g - 7.5 else None) is not None: k += 1
        nm_ += k
    print('marsh: %d reeds, %d dead trees, %d mangroves / nypa palms' % (n, nd, nm_))


def rock_clip(kx, ky, kr, ks, z0, z1, old_z1=None):
    """(playtest 10) the tower's clip on the rock's own outline (mv_rockclip): the old cylinder stood up to 130 u in front of it, from 40 u over the ground.
    (playtest 14) it ends at z1, closed inside the rock: a flat, invisible lid stood 260 u over the towers nobody lands on. The map-edge part (kr * 1.13)
    stands 260 u over the ground (nobody on foot gets higher) and goes back onto the rock above that. old_z1: the old top, for the placing only"""
    import mv_karst, mv_rockclip
    q = mv_karst._SPOTS.get(ks)
    if INNER_CLIPS or q is None: return P.cylinder((kx, ky), kr * 1.13, z0, z1, sides=16, mat=TER.CLIP)
    c_ = P.cylinder((kx, ky), kr * 1.13, z0, z1 if old_z1 is None else old_z1, sides=16, mat=TER.CLIP); W.solid_tris(c_[0], c_[1])      # (the old volume still counts for the placing: nothing else moves)
    if not mv_karst.SUMMIT: return mv_rockclip.fit(q['V'], q['F'], kx, ky, z0, z1 if old_z1 is None else old_z1, edge=kr * 1.13)
    return mv_rockclip.fit(q['V'], q['F'], kx, ky, z0, z1, dz=24.0, edge=kr * 1.13, edge_z=z0 - 40.0 + 260.0, end='in')


def karst_dressing():
    """player clips round every tower (cylinders: nobody climbs the walls; the landable crowns stay open) and the sniper nests"""
    rng = np.random.RandomState(4123)
    for kk, (kx, ky, kr, kh, ks) in zip(W.karst, L.KARST):
        land = ks in L.KARST_LANDABLE
        z0 = kk['z0'] + 110.0
        if land:
            W.clip(rock_clip(kx, ky, kr, ks, z0, kk['z0'] + 70.0 + kh * 0.86))
            # 12 Nov review: the nest ringed the middle of the crown (a crate at the centre, bags at 140 u, four of them past the rim in
            # the air): a helicopter had nowhere to put down. The nest is a crescent at the rim on the valley side; the landing disc
            # (150 u) is the rest of the crown.
            rm = kk['rim_min']; face = math.degrees(math.atan2(-ky, -kx)); fc, fs = rot(face)
            cz_ = lambda x_, y_: (TER.crown_z(kk, x_, y_) or kk['rim']) - 1.0
            ra = rm - 30.0
            for a0_ in (-44.0, -14.0, 16.0):
                zs_ = [cz_(*L.pol((kx, ky), ra + 12.0, face + a_)) for a_ in (a0_, a0_ + 14.0, a0_ + 28.0)]
                W.bag_arc(kx, ky, ra, face + a0_, face + a0_ + 28.0, layers=2, model='sandbag_low', z=min(zs_) - 1.5)
            cx_, cy_ = kx + fc * (rm - 120.0), ky + fs * (rm - 120.0)         # clear of the bag crescent (check_world: crate in the bags)
            W.prop('supply_stack', cx_, cy_, cz_(cx_, cy_) - 1.0, face + 90.0, tag='karst')
            for (nm, df, dl) in (('radio_prc25', -8.0, 84.0), ('rucksack', 4.0, -84.0), ('ammo_can', -20.0, 104.0), ('ammo_crate', -24.0, -104.0)):
                px_, py_ = cx_ + fc * df - fs * dl, cy_ + fs * df + fc * dl
                W.prop(nm, px_, py_, cz_(px_, py_), rng.uniform(0, 360), tag='karst')
            dl_ = max(0.0, min(rm - 156.0, 60.0))
            W.sites['landing'].append((kx - fc * dl_, ky - fs * dl_, kk['top'], ks))
        else:
            old_ = kk.get('old_top', kk['top']) + 260.0; W.clip(rock_clip(kx, ky, kr, ks, z0, kk['cap_z'] - 70.0 if kk.get('cap_z') is not None else old_, old_))
        W.keep(kx, ky, kr * 1.05, z=kk['z0'], h=kh + 200.0, name='karst')
        W.sites['nonav'].append((kx - kr * 1.3, ky - kr * 1.3, kx + kr * 1.3, ky + kr * 1.3))


# playtest 10 integration: the M113 at flag B's south side stays where it was tested (the truck beside it was turned, so the search found an earlier free spot 400 u
# east and the scene of kit round the M113 lost its anchor). Tried first, then the search as before
WRECK_AT = {('apc', 0): (-270.38, -1167.64)}


def roads_and_craters():
    rng = np.random.RandomState(4124)
    for k, (hw, pts) in enumerate(L.ROADS):
        W.keep_path(pts, hw + 6.0, step=hw * 1.4, name='road')
        if k in (0, 1) and len(pts) > 2: W.sites['seeds'].append(pts[len(pts) // 2])
    # wrecks and signs beside the roads
    for (nm, k, t, off, yaw) in (('truck_us', 0, 0.42, 120.0, 30.0), ('apc', 0, 0.78, -130.0, 100.0), ('truck_nva', 1, 0.62, 125.0, 200.0),
                                 ('ox_cart', 1, 0.2, -150.0, 80.0), ('apc', 2, 0.55, 110.0, 310.0), ('t54', 1, 0.12, 150.0, None)):
        Pp = np.array(L.ROADS[k][1], float); seg = np.linalg.norm(np.diff(Pp, axis=0), axis=1); cum = np.concatenate([[0], np.cumsum(seg)])
        if nm in M.STATIC:         # the converted vehicles are bigger than the hulks they replace: stand clear of the road by their own size
            lo_, hi_ = W.B(M.static(nm)); off = math.copysign(max(abs(off), L.ROADS[k][0] + 30.0 + math.hypot(hi_[0] - lo_[0], hi_[1] - lo_[1]) / 2), off)
        for t_ in [t + d_ for d_ in (0.0, 0.03, -0.03, 0.06, -0.06, 0.09, -0.09, 0.12, -0.12, 0.15, -0.15, 0.18, -0.18, 0.21, -0.21)] + [t + 0.5 * d_ for d_ in (0.03, -0.03, 0.09, -0.09)]:       # slide along the road until the spot is level and free
            placed_ = False
            for offk in (1.0, 1.4, -1.0, -1.4) if (nm, k) not in WRECK_AT or t_ != t else (0.0,) + (1.0, 1.4, -1.0, -1.4):      # either side of the road, nearer or further off it
                s_ = t_ * cum[-1]; i = max(0, min(int(np.searchsorted(cum, s_) - 1), len(seg) - 1)); u = (Pp[i + 1] - Pp[i]) / seg[i]
                q = Pp[i] + u * (s_ - cum[i]) + np.array([-u[1], u[0]]) * off * offk
                if offk == 0.0: q = np.array(WRECK_AT[nm, k])
                yw = math.degrees(math.atan2(u[1], u[0])) + 168.0 if yaw is None else yaw      # the knocked-out tank, slewed off the road, still pointing down it
                if float(L.slope(q[0], q[1])) >= 12.0: continue              # burial is judged by the relief under the footprint below
                if relief(M.static(nm) if nm in M.STATIC else S.mv(nm), q[0], q[1], yw) > 26.0: continue      # (14 lost all four wrecks)
                e = W.sprop(nm, q[0], q[1], None, yw, fit='min', check=True, pad=6.0, _quiet=True) if nm in M.STATIC else W.prop(nm, q[0], q[1], None, yw, fit='min', check=True, pad=6.0, _quiet=True)
                if e is None: continue
                if nm == 't54': W.particle(q[0], q[1], gz(q[0], q[1]) + 110.0, SMOKE_DARK)
                if nm != 'ox_cart': debris(rng, q[0], q[1], 130.0, 230.0, n=7)
                if nm != 'ox_cart': wreck(M.static(nm) if nm in M.STATIC else S.mv(nm), q[0], q[1], yw)
                placed_ = True; break
            if placed_: break
        else: print('  road wreck %s on road %d: no level free spot' % (nm, k))
    for k, (hw, pts) in enumerate(L.ROADS):
        Pp = np.array(pts, float); seg = np.linalg.norm(np.diff(Pp, axis=0), axis=1)
        for a, b, d in zip(Pp[:-1], Pp[1:], seg):
            u = (b - a) / d; nrm = np.array([-u[1], u[0]])
            for t in np.arange(rng.uniform(150, 300), d, rng.uniform(420, 620)):
                q = a + u * t + nrm * rng.choice([-1, 1]) * (hw + rng.uniform(46, 110))
                if float(L.slope(q[0], q[1])) > 20.0 or gz(q[0], q[1]) < L.WATER_Z + 10.0: continue
                nm = ('log_fallen', 'root_tangle', 'log_fallen', 'drum_rust')[rng.randint(4)]
                W.prop(nm, q[0], q[1], None, rng.uniform(0, 360), check=True, pad=6.0)
    # craters: stones thrown out on the rim, a splintered log in some
    n = 0
    for (cx, cy, r, dep) in L.CRATERS:
        if not L.in_play(cx, cy): continue
        for j in range(3):
            a = rng.uniform(0, 360); x, y = L.pol((cx, cy), r * rng.uniform(1.0, 1.35), a)
            m = S.ROCKS[rng.randint(len(S.ROCKS))]; sc = rng.uniform(1.2, 2.4); lo, hi = W.B(m)
            # pass 4 review: pad 4 -> 40. A stone 20 u from a hut's corner left a one-cell gap between them that a player could drop into
            # off the stone and only jump out of (the 256 u2 village pocket at (-1064, 1976)); 40 u is a gap a player walks through
            yaw_ = rng.uniform(0, 360)
            if W.prop(None, x, y, rock_z(m, x, y, yaw_, sc, 0.5), yaw_, stock=m, scale=sc, check=True, pad=40.0, tag='rock') is not None: n += 1
        if rng.uniform() < 0.4:
            x, y = L.pol((cx, cy), r * 1.5, rng.uniform(0, 360))
            if float(L.slope(x, y)) < 18.0: W.prop('log_fallen', x, y, None, rng.uniform(0, 360), check=True, pad=6.0)
    k_ = 0
    for (cx, cy, r, dep) in L.CRATERS:                       # two fresh craters still smoke
        if k_ >= 2 or not L.in_play(cx, cy) or abs(cy - float(L.river_y(cx))) > 2600.0: continue
        if rng.uniform() < 0.35: k_ += 1                     # overhaul 1: no smoke from the craters any more (the draw stays: same rng)
    print('roads and craters: %d crater stones' % n)


# ================================================================ the jungle
BAND_FAR = 1500.0


def band_dist(X, Y):
    """overhaul 1: distance from where people walk: roads and trails, the flag zones, the bases, the river banks (negative inside)"""
    X = np.asarray(X, float); Y = np.asarray(Y, float)
    rd, hw = L.road_dist(X, Y); d = rd - hw
    for _, _, (fx, fy) in L.FLAGS: d = np.minimum(d, np.hypot(X - fx, Y - fy) - L.FLAG_R - 300.0)
    d = np.minimum(d, np.hypot(X - L.CT_BASE[0], Y - L.CT_BASE[1]) - L.CT_FOOT_R)
    d = np.minimum(d, np.hypot(X - L.T_BASE[0], Y - L.T_BASE[1]) - L.T_FOOT_R)
    return np.minimum(d, L.water_dist(X, Y) - 200.0)


CANOPY_FROZEN = os.environ.get('MV_JUNGLE_FROZEN', '1') != '0'      # round 6 F1: per-candidate banyan draws from a table (canopy_draws)
CANOPY_VARIETY = os.environ.get('MV_JUNGLE_VARIETY', '1') != '0'    # round 6 J8 V21: large / medium banyan variety on the far slopes
# The rotor plan rng 4131's stream was last consumed under (gen 7a: three pads a side, layout.PT9_PADS off): (hub x, hub y, rotor r + 60,
# lane directions, pad z), as rotor_plan() gave it with MV_PT9_PADS=0. Only the order of the draws reads it; where a tree may stand is
# decided by the live W.rotors as before. Do not change it: changing it re-rolls the forest
CANOPY_STREAM_ROTORS = [(4463.746, -3280.251, 363.4, [315.0, 0.0, 270.0], 620.0), (4523.601, -2628.851, 363.4, [45.0, 0.0, 90.0], 620.0),
                        (4000.51, -2227.469, 363.4, [90.0, 45.0, 135.0], 620.0), (-4770.0, 2470.0, 478.0, [45.0, 0.0, 315.0], 300.0),
                        (-3750.0, 1950.0, 478.0, [90.0, 135.0, 45.0], 300.0), (-2915.0, 3074.0, 478.0, [180.0, 225.0, 270.0], 300.0)]
VARIETY_SCALE = (1.5, 1.8)          # V21: a far-slope large banyan's medium stand-in at this scale (B-V13); their LOD chains exist (perf r1)
VARIETY_HMAX = 1100.0              # F1 review: a V21 tree is no taller than this (the large banyan it stands in for is 830-1035 u; medium_02 at
# 1.6 was 1,720-1,770 u, its top past the valley probe volume's z 2000: check_world 8); MV_JUNGLE_VARIETY_HCAP=0 leaves the scale


def _hash01(*v):
    """a deterministic number in [0, 1) from a few integers (grid index, salt): draws that depend on no stream"""
    import zlib
    return (zlib.crc32(('%s' % (v,)).encode()) & 0xFFFFFF) / float(0x1000000)


def canopy_draws(rng, X, Y, Z, sl, ok, inside, thin, band=None):
    """round 6 F1: the canopy's model, scale and yaw for every candidate, drawn from rng 4131 BEFORE any placement test, replaying the
    order gen 7a drew them in: u, the model pick and the scale for every candidate; the yaw only where the old loop reached the prop()
    call (not an edge cut, not in the river, rotor_ok under CANOPY_STREAM_ROTORS). The real loop then takes D[i] whatever W says, so a
    new keep-out drops only the trees it touches. A yaw the old loop never drew (its tree was in a rotor lane of a pad that has since
    gone) is hashed from the grid index. -> {i: (model, scale, yaw, variety)}; variety: V21 changed the pick (CANOPY_VARIETY)"""
    live = W.rotors; W.rotors = CANOPY_STREAM_ROTORS
    out = {}
    try:
        for i in np.nonzero(ok)[0]:
            i = int(i); u = rng.uniform(); s_ = float(sl[i])
            if u < 0.13 and s_ < 13.0: m = S.BANYAN_L[0]; sc = rng.uniform(0.8, 1.0)
            elif u < 0.62 and s_ < 22.0: m = S.BANYAN_M[rng.randint(3)]; sc = rng.uniform(0.85, 1.2)
            else: m = S.BANYAN_S[rng.randint(2)]; sc = rng.uniform(0.9, 1.35)
            m_ = m
            if not inside[i]:
                if thin[i] < 0.4: out[i] = (m, sc, 0.0, False); continue
                if m_ not in S.BANYAN_S: m_ = S.BANYAN_S[i % 2]
            yaw = None
            if float(Z[i]) >= L.WATER_Z + 8.0 and W.rotor_ok(m_, float(X[i]), float(Y[i]), sc): yaw = float(rng.uniform(0, 360))
            out[i] = (m, sc, yaw if yaw is not None else 360.0 * _hash01(i, 4133), False)
    finally:
        W.rotors = live
    if CANOPY_VARIETY and band is not None:
        # V21 (B-V13): the one large banyan model repeats exactly across the far slopes. Past BAND_FAR (where nobody walks: the cover and
        # sightline trees near play keep their gen 7a picks) every other large one, by a grid-index hash, becomes a medium banyan at
        # VARIETY_SCALE, and a medium whose nearest earlier far candidate (within 420 u) has the same model takes the next medium model
        far = [i for i in out if inside[i] and band[i] > BAND_FAR]
        for i in far:
            m, sc, yaw, _ = out[i]
            if m == S.BANYAN_L[0] and _hash01(i, 4134) < 0.5:
                out[i] = (S.BANYAN_M[int(_hash01(i, 4135) * 3) % 3], VARIETY_SCALE[0] + (VARIETY_SCALE[1] - VARIETY_SCALE[0]) * _hash01(i, 4136), yaw, True)
        fx = np.array([X[i] for i in far]); fy = np.array([Y[i] for i in far])
        for k, i in enumerate(far):
            m, sc, yaw, v = out[i]
            if m not in S.BANYAN_M or k == 0: continue
            d = np.hypot(fx[:k] - X[i], fy[:k] - Y[i]); j = int(np.argmin(d))
            if d[j] < 420.0 and out[far[j]][0] == m:
                out[i] = (S.BANYAN_M[(S.BANYAN_M.index(m) + 1) % 3], sc, yaw, True)
        if os.environ.get('MV_JUNGLE_VARIETY_HCAP', '1') != '0':
            for i in far:       # F1 review: the height cap on every changed pick (a swap to medium_02 kept a scale meant for medium_01)
                m, sc, yaw, v = out[i]
                if v: h_ = float(W.B(m)[1][2]); out[i] = (m, min(sc, VARIETY_HMAX / h_), yaw, v) if h_ > 1.0 else out[i]
    return out


RICE_ROWS = os.environ.get('MV_RICE_ROWS', '1') != '0'        # round 6 E3: transplanted rows and bund tufts (rice_rows); 0 = the 50-u grid
RICE_ROW_DV, RICE_ROW_DU = (27.0, 3.0), (22.0, 4.0)            # E3 (PLAN_SPAWN 4.2): rows 27 +- 3 u apart, a clump every 22 +- 4 along a row
RICE_EDGE = 30.0                                               # E3: off the dike centre line (the toe is at PADDY_DIKE_HW + 10 = 28)
RICE_GAP = 0.08                                                # E3: missing hills
RICE_THIN_A = (600.0, 0.4)                                     # E3: 40 % fewer inside flag A's disc (r 600): its dike lanes stay readable
RICE_TOP = 46.0                                                # E3: under the crouch eye (visual only: not in check_play's soft grid)
TUFT_STEP = (60.0, 90.0)                                       # E3: bund tufts every 60-90 u on the dike tops, under 20 u
TUFT_H = 20.0
BUND_TUFT_MESH = os.environ.get('MV_BUND_TUFT_MESH', '1') != '0'     # (gen 10) bund tufts on the terrain mesh's low split (rice_rows)
# E3 prop budget: single hills on the plan's spacing are ~1,800 props (gen 8: 308 clumps, 8,089 prop_static against check_world's 9,000).
# 'strip' (the default until round 7 K1) puts one rice_clump_b per run of about 4-5 hills, stretched along the row (x RICE_STRIP_SX ~ 100 u) and narrowed
# across it (y RICE_STRIP_SY ~ 25 u), the stand-in for PLAN_SPAWN's merged rice_row mesh (a p_rice.py, not this job's); 'hills' = one
# clump per hill (MV_RICE_MODE=hills)
# (round 7 K1) 'row' (default): the merged rows of p_rice.py, rice_row_a / b (five hills, ~108 u) and rice_row_c (three, ~71 u, where the row's
# end, the island or a bund leaves no room for five), at one uniform scale, so they instance (the strips never did). Without the models in
# the addon and in out/props.json: 'strip'
RICE_MODE = os.environ.get('MV_RICE_MODE', 'row')
RICE_ROW_M, RICE_ROW_SHORT = ('rice_row_a', 'rice_row_b'), 'rice_row_c'
RICE_ROW_SC, RICE_ROW_GAP = (0.95, 1.05), (-6.0, 0.0)          # uniform scale; between two props' bounds (the end leaves of two hills cross)
RICE_ROW_TOP = 33.0                                            # no rice_row top over this (u over the floor under it)
RICE_STRIP_SX, RICE_STRIP_SY, RICE_STRIP_GAP = (1.30, 1.55), 0.38, (4.0, 12.0)
# (gen 10, gen 9 render review M: the rows read too sparse from mid distance, every strip the same model) wider strips (y 0.38 -> 0.55:
# 25 -> 36 u across a row, still well inside the 27-u row pitch plus the hills' own gaps) with shorter gaps (4-12 -> 2-8 u), and
# RICE_STRIP_A of the strips (picked from the strip's own draws: no new draw, nothing else moves) planted as two rice_clump_a hills,
# each half the strip long and as wide as a strip, for a second silhouette in the rows. MV_RICE_STRIP_V10=0: the gen 9 strips
if os.environ.get('MV_RICE_STRIP_V10', '1') != '0':
    RICE_STRIP_SY, RICE_STRIP_GAP = 0.55, (2.0, 8.0)
    RICE_STRIP_A = float(os.environ.get('MV_RICE_STRIP_A', '0.3'))
else:
    RICE_STRIP_A = 0.0


def rice_rows(cnt):
    """round 6 E3 (PLAN_SPAWN 4.2): paddy rice as transplanted hills, rows along each cell's long axis (x), 27 +- 3 u apart with a 1-2
    degree wobble per row, a hill every 22 +- 4 u, 8 % gaps, 30 u off the dike centre lines; 40 % thinner within 600 u of flag A. The
    floor test is the old one (not on the island or a dike). Non-solid, unrecorded, every hill under RICE_TOP: no cover, no sightline.
    Small grass tufts (under TUFT_H) on the dike tops every 60-90 u where nothing recorded stands (W.free: the flag A haystack, cart and
    crates keep their fits). Each cell and each dike run draws from its own spot_rng, so nothing else moves"""
    fa = L.FLAGS[0][2]
    lo_a, hi_a = W.B(S.mv('rice_clump_a')); lo_b, hi_b = W.B(S.mv('rice_clump_b'))
    zmax = 14.0 + 8.0 * 3 + 1.5 * 4 + 6.0
    cnt['rice'] = 0; cnt['rice_thin_a'] = 0; cnt['bund_tufts'] = 0
    mode = RICE_MODE
    if mode == 'row' and not all(n_ in W.built and os.path.isfile(os.path.join(W.out, S.mv(n_).replace('/', os.sep))) for n_ in RICE_ROW_M + (RICE_ROW_SHORT,)):
        print('rice_rows: no rice_row models (build_all_props.py rice_row_a rice_row_b rice_row_c): strips instead'); mode = 'strip'

    def row_fit(px, py, yw, hl):
        """(round 7 K1) lowest floor under a merged row's middle and end hills, None where one of them is not on open paddy floor"""
        c_, s_ = math.cos(math.radians(yw)), math.sin(math.radians(yw)); zs = []
        for t_ in (0.0, -1.0, 1.0):
            qx, qy = px + t_ * hl * c_, py + t_ * hl * s_; g_ = gz(qx, qy)
            if g_ > zmax or not W.free(qx, qy, 10.0): return None
            zs.append(g_)
        return min(zs) if max(zs) - min(zs) <= 4.0 else None
    tuft = S.WEEDS[1]; lo_t, hi_t = W.B(tuft); st_max = TUFT_H / max(hi_t[2] - lo_t[2], 1.0)
    for (x0, x1, yr0, yr1, cx, cy) in ((L.PADDY_X0, L.PADDY_X1, L.PADDY_YR0, L.PADDY_YR1, L.PADDY_CELL_X, L.PADDY_CELL_Y),
                                       (L.PADDY2_X0, L.PADDY2_X1, L.PADDY2_YR0, L.PADDY2_YR1, L.PADDY2_CELL_X, L.PADDY2_CELL_Y)):
        ncx = int(round((x1 - x0) / cx)); ncy = int(round((yr1 - yr0) / cy))
        for a in range(ncx):
            for b in range(ncy):
                ux0, vy0 = x0 + a * cx, yr0 + b * cy
                rr = spot_rng('rice', ux0, vy0)
                v = vy0 + RICE_EDGE + rr.uniform(0.0, 6.0)
                while v <= vy0 + cy - RICE_EDGE:
                    wob = math.radians(rr.uniform(1.0, 2.0)) * (1.0 if rr.uniform() < 0.5 else -1.0)
                    u = ux0 + RICE_EDGE + rr.uniform(0.0, 10.0)
                    if mode == 'row':
                        end = ux0 + cx - RICE_EDGE; lc_, hc_ = W.B(S.mv(RICE_ROW_SHORT))
                        # what the row cannot fill (under one short model) is split between its two ends, by the draw u was made with
                        lf_ = W.B(S.mv(RICE_ROW_M[0])); lf_ = lf_[1][0] - lf_[0][0] - 3.0; sl_ = (end - ux0 - RICE_EDGE) % lf_; sl_ -= (hc_[0] - lc_[0]) if sl_ >= hc_[0] - lc_[0] else 0.0
                        u = ux0 + RICE_EDGE + (u - ux0 - RICE_EDGE) / 10.0 * sl_
                        while True:
                            w_ = rr.uniform(size=7); sc = RICE_ROW_SC[0] + (RICE_ROW_SC[1] - RICE_ROW_SC[0]) * float(w_[2])
                            nm_ = RICE_ROW_M[int(w_[1] * 2.0) % 2]; lo_, hi_ = W.B(S.mv(nm_)); ln = (hi_[0] - lo_[0]) * sc; lnc = (hc_[0] - lc_[0]) * sc
                            if u + ln > end:
                                if u + lnc > end: break
                                nm_, ln = RICE_ROW_SHORT, lnc
                            mu = u + ln / 2.0; u += ln + RICE_ROW_GAP[0] + (RICE_ROW_GAP[1] - RICE_ROW_GAP[0]) * float(w_[4])
                            if w_[0] < RICE_GAP: continue
                            def put(m_, d_, l_):
                                # one row model d_ along from the run's middle; False when its hills are not all on open floor
                                px = mu + d_; py = v + (px - (ux0 + cx / 2.0)) * math.tan(wob) + (w_[5] - 0.5) * 3.0 + float(L.river_y(px))
                                yw = math.degrees(math.atan2(float(L.river_y(px + 20.0)) - float(L.river_y(px - 20.0)), 40.0) + wob) + (180.0 if w_[6] < 0.5 else 0.0)
                                z_ = row_fit(px, py, yw, l_ / 2.0 - 12.0)
                                if z_ is None: return False
                                if math.hypot(px - fa[0], py - fa[1]) < RICE_THIN_A[0] and w_[3] < RICE_THIN_A[1]: cnt['rice_thin_a'] += 1; return True
                                if W.prop(m_, px, py, z_ - 1.0, yw, solid='0', reg=False, scale=min(sc, (RICE_ROW_TOP + 1.0) / W.B(S.mv(m_))[1][2])) is not None:
                                    cnt['rice'] += 1; cnt[m_] = cnt.get(m_, 0) + 1
                                return True
                            # five hills where they fit; else three at each end of the run that is on open floor
                            if put(nm_, 0.0, ln): continue
                            ok_ = [put(RICE_ROW_SHORT, d_, lnc) for d_ in ((lnc - ln) / 2.0, (ln - lnc) / 2.0)] if nm_ != RICE_ROW_SHORT else [False]
                            if not any(ok_): cnt['rice_no_room'] = cnt.get('rice_no_room', 0) + 1
                        v += RICE_ROW_DV[0] + RICE_ROW_DV[1] * (2.0 * rr.uniform() - 1.0)
                        continue
                    if mode == 'strip':
                        while u <= ux0 + cx - RICE_EDGE - 30.0:
                            w_ = rr.uniform(size=7)
                            sx = RICE_STRIP_SX[0] + (RICE_STRIP_SX[1] - RICE_STRIP_SX[0]) * float(w_[2]); ln = (hi_b[0] - lo_b[0]) * sx
                            ln = min(ln, ux0 + cx - RICE_EDGE - u); sx = ln / (hi_b[0] - lo_b[0])
                            mu = u + ln / 2.0; u += ln + RICE_STRIP_GAP[0] + (RICE_STRIP_GAP[1] - RICE_STRIP_GAP[0]) * float(w_[4])
                            if w_[0] < RICE_GAP or sx < 0.5: continue
                            pr = v + (mu - (ux0 + cx / 2.0)) * math.tan(wob) + (w_[5] - 0.5) * 3.0
                            py = pr + float(L.river_y(mu)); px = mu - (lo_b[0] + hi_b[0]) / 2.0 * sx
                            if math.hypot(px - fa[0], py - fa[1]) < RICE_THIN_A[0] and w_[3] < RICE_THIN_A[1]: cnt['rice_thin_a'] += 1; continue
                            g_ = gz(px, py)
                            if g_ > zmax or not W.free(px, py, 10.0): continue
                            # the row runs along x in the cell's own frame; the river bend tilts it in the world by d(river_y)/dx
                            yw = math.degrees(math.atan2(float(L.river_y(mu + 20.0)) - float(L.river_y(mu - 20.0)), 40.0) + wob) + (180.0 if w_[6] < 0.5 else 0.0)
                            sz = min(0.85 + 0.3 * float(w_[1]), (RICE_TOP - 1.0) / (hi_b[2] + 1.0))
                            if RICE_STRIP_A > 0.0 and (2.0 * float(w_[6])) % 1.0 < RICE_STRIP_A:
                                # (gen 10) two rice_clump_a hills over the strip's length, the strip's width across the row
                                sxa = (ln / 2.0) / (hi_a[0] - lo_a[0]); sya = (hi_b[1] - lo_b[1]) * RICE_STRIP_SY / (hi_a[1] - lo_a[1])
                                sza = min(0.85 + 0.3 * float(w_[1]), (RICE_TOP - 1.0) / (hi_a[2] + 1.0))
                                ca_, sa_ = math.cos(math.radians(yw)), math.sin(math.radians(yw))
                                for k_ in (-1.0, 1.0):
                                    qx = mu + k_ * ln / 4.0 * ca_ - (lo_a[0] + hi_a[0]) / 2.0 * sxa; qy = py + k_ * ln / 4.0 * sa_
                                    if not W.free(qx, qy, 10.0): continue
                                    W.prop('rice_clump_a', qx, qy, gz(qx, qy) - 1.0, yw, solid='0', reg=False, scale=(sxa, sya, sza)); cnt['rice'] += 1
                                    cnt['rice_a'] = cnt.get('rice_a', 0) + 1
                                continue
                            W.prop('rice_clump_b', px, py, g_ - 1.0, yw, solid='0', reg=False, scale=(sx, RICE_STRIP_SY, sz)); cnt['rice'] += 1
                        v += RICE_ROW_DV[0] + RICE_ROW_DV[1] * (2.0 * rr.uniform() - 1.0)
                        continue
                    while u <= ux0 + cx - RICE_EDGE:
                        w_ = rr.uniform(size=7)
                        pr = v + (u - (ux0 + cx / 2.0)) * math.tan(wob) + (w_[5] - 0.5) * 4.0; px = u + (w_[6] - 0.5) * 4.0
                        u += RICE_ROW_DU[0] + RICE_ROW_DU[1] * (2.0 * w_[4] - 1.0)
                        if w_[0] < RICE_GAP or not (vy0 + RICE_EDGE - 2.0 <= pr <= vy0 + cy - RICE_EDGE + 2.0): continue
                        py = pr + float(L.river_y(px))
                        if math.hypot(px - fa[0], py - fa[1]) < RICE_THIN_A[0] and w_[3] < RICE_THIN_A[1]: cnt['rice_thin_a'] += 1; continue
                        g_ = gz(px, py)
                        if g_ > zmax or not W.free(px, py, 10.0): continue
                        b_ = w_[1] < 0.25; lo_, hi_ = (lo_b, hi_b) if b_ else (lo_a, hi_a)
                        sc = min(0.9 + 0.35 * float(w_[2]), (RICE_TOP - 1.0) / (hi_[2] + 1.0))
                        W.prop('rice_clump_' + ('b' if b_ else 'a'), px, py, g_ - 1.0, 360.0 * float(w_[3]), solid='0', reg=False, scale=sc); cnt['rice'] += 1
                    v += RICE_ROW_DV[0] + RICE_ROW_DV[1] * (2.0 * rr.uniform() - 1.0)
        # bund tufts along every dike line of this paddy (the cell edges), on the crown only
        lines = [((x0 + a * cx, yr0), (x0 + a * cx, yr1)) for a in range(ncx + 1)] + [((x0, yr0 + b * cy), (x1, yr0 + b * cy)) for b in range(ncy + 1)]
        for (pa, pb) in lines:
            rt = spot_rng('bund', pa[0], pa[1], pb[0], pb[1])
            dl = math.hypot(pb[0] - pa[0], pb[1] - pa[1]); ux, uy = (pb[0] - pa[0]) / dl, (pb[1] - pa[1]) / dl
            t = rt.uniform(20.0, 60.0)
            while t < dl - 20.0:
                w_ = rt.uniform(size=4)
                qx = pa[0] + ux * t - uy * (w_[0] - 0.5) * 10.0; qr = pa[1] + uy * t + ux * (w_[0] - 0.5) * 10.0
                t += TUFT_STEP[0] + (TUFT_STEP[1] - TUFT_STEP[0]) * float(w_[3])
                qy = qr + float(L.river_y(qx)); g_ = gz(qx, qy)
                # the crown: well over the cell floor 40 u either side (across the dike)
                fl = min(gz(qx - uy * 45.0, qy + ux * 45.0), gz(qx + uy * 45.0, qy - ux * 45.0))
                if g_ - fl < 14.0 or not W.free(qx, qy, 12.0): continue
                # (gen 10, gen 9 check_play 6: 2 tufts 6.5 / 7.7 u over the ground at (-1244, 898) / (-1163, 930)) the dike crown is 12 u
                # wide and the terrain mesh's 32-u cells cut under it, up to ~8 u below layout.height: set on the mesh's low split
                # (TER.mesh_low), never over the smooth field. MV_BUND_TUFT_MESH=0: on layout.height as gen 9
                gm_ = min(g_, float(TER.mesh_low(qx, qy)[0])) if BUND_TUFT_MESH else g_
                # (tag: under layout.height on purpose, so check_world 2's analytic ground test lists it as an exception, as the crest tufts)
                W.prop(None, qx, qy, gm_ - 1.0, 360.0 * float(w_[1]), stock=tuft, solid='0', reg=False, scale=0.7 * st_max + 0.3 * st_max * float(w_[2]),
                       tag='rock' if g_ - gm_ > 4.0 else None); cnt['bund_tufts'] += 1


def jungle():
    rng = np.random.RandomState(4131)
    cnt = dict(canopy=0, under=0, fern=0, grass=0, rice=0, palm=0, bamboo=0, small_tree=0, ravine=0)
    # what the eroded ground suggests (tools/data images, docs/IMAGE_TERRAIN.md): fewer trees in stream beds and on rock, more beside the
    # streams, undergrowth where it is damp. The design (clearings, groves, farms) stays in layout.jungle / layout.grass; these multiply it.
    i_tree = lambda x, y: (0.35 + 0.65 * TER.img_at('trees', x, y)) * 1.3
    i_under = lambda x, y: 0.4 + 1.5 * TER.img_at('undergrowth', x, y, 0.4)
    i_grass = lambda x, y: 0.5 + 0.75 * TER.img_at('grass', x, y, 0.67)
    X_ = {k: M.static(k) for k in ('bamboo', 'palm_jungle', 'palm_coconut', 'tree_small', 'palm_nypa', 'taro', 'ferns', 'bush', 'grass_tall', 'grass_low')}
    X_ = {k: v for k, v in X_.items() if M.is_ext(v)}                # the converted Rising Storm foliage that is in the addon
    XE, YE = L.MAP_X + 380.0, L.MAP_Y + 380.0

    def grid(step, jit=0.42):
        xs = np.arange(-XE, XE, step); ys = np.arange(-YE, YE, step)
        X, Y = np.meshgrid(xs, ys, indexing='ij')
        X = X + rng.uniform(-jit, jit, X.shape) * step; Y = Y + rng.uniform(-jit, jit, Y.shape) * step
        return X.ravel(), Y.ravel()

    def near_play(X, Y):
        d = np.minimum(np.hypot(X - L.CT_BASE[0], Y - L.CT_BASE[1]) - L.CT_FOOT_R, np.hypot(X - L.T_BASE[0], Y - L.T_BASE[1]) - L.T_FOOT_R)
        return (L.water_dist(X, Y) < 3300.0) | (d < 300.0)

    # ---- canopy trees: banyans, tiered: dense where people fight, thinner on the far slopes and beyond the edge
    X, Y = grid(200.0)
    dens = np.clip(L.jungle(X, Y) * i_tree(X, Y), 0, 1); sl = L.slope(X, Y); Z = L.height(X, Y)
    rd, hw = L.road_dist(X, Y)
    inside = L.in_play(X, Y)
    fill = 0.30 * (1.0 - L.clearing(X, Y)) * (fbm(X / 700.0, Y / 700.0, 7.7, 2, seed=36) * 0.5 + 0.75)
    p = np.maximum(dens, np.where(inside, fill, 0.0)) * np.where(near_play(X, Y) & inside, 0.95, 0.5)
    ok = (rng.uniform(size=X.shape) < p) & (sl < 30.0) & (Z > L.WATER_Z + 26.0) & (rd > hw + 120.0) & ~L.in_paddies(X, Y)
    # overhaul 1 (FPS): the stock banyans are 4.6-25 k triangles with ONE LOD (docs/SKYBOX_PERF.md), 8.7 M triangles in all. Away from where
    # people walk (roads and trails, the flags, the bases, the river) a banyan casts no sun shadow and fades out at 6500-7500 from the
    # camera (fog is past 70 % there); past the play edge (the skybox's front row carries on beyond) 4 in 10 are left out and the rest
    # are the small banyans (a medium there grew past the far probe volume's top, check_world 8). A separate rng (4132) thins them, so the jungle's own draws (and every later placement) stay as they were.
    band = band_dist(X, Y)
    thin = np.random.RandomState(4132).uniform(size=X.shape)
    cnt.update(canopy_far=0, canopy_edge_cut=0)
    # round 6 F1 (gen 8 review X1): the per-tree draws come from a table made before any placement test (canopy_draws), so a keep-out
    # or footprint added upstream no longer re-rolls every later banyan (gen 8: 204 of 575 same-spot banyans changed model). The table
    # replays rng 4131 as gen 7a consumed it, so the trees come back to their gen 7a models / scales / yaws. MV_JUNGLE_FROZEN=0: old loop
    D_ = canopy_draws(rng, X, Y, Z, sl, ok, inside, thin, band) if CANOPY_FROZEN else None
    if D_ is not None: cnt['canopy_variety'] = sum(1 for v in D_.values() if v[3])
    for i in np.nonzero(ok)[0]:
        s_ = float(sl[i])
        if D_ is None:
            u = rng.uniform()
            if u < 0.13 and s_ < 13.0: m = S.BANYAN_L[0]; sc = rng.uniform(0.8, 1.0)
            elif u < 0.62 and s_ < 22.0: m = S.BANYAN_M[rng.randint(3)]; sc = rng.uniform(0.85, 1.2)
            else: m = S.BANYAN_S[rng.randint(2)]; sc = rng.uniform(0.9, 1.35)
        else:
            m, sc, yaw_d, _v = D_[int(i)]
        if not inside[i]:
            if thin[i] < 0.4: cnt['canopy_edge_cut'] += 1; continue
            if m not in S.BANYAN_S: m = S.BANYAN_S[int(i) % 2]    # small only, no rng draw (a medium grew past the far probe volume's top)
        tr = S.TRUNK[m]
        if float(Z[i]) < L.WATER_Z + 8.0: continue                 # 12 Nov review: one banyan stood in the river at the temple
        if not W.rotor_ok(m, float(X[i]), float(Y[i]), sc): continue
        sink = 7.0 + math.tan(math.radians(s_)) * tr * sc * 0.6
        far_ = (not inside[i]) or band[i] > BAND_FAR
        kw_ = dict(disableshadows='1', fademindist='6500', fademaxdist='7500') if far_ and inside[i] else dict(disableshadows='1') if far_ else {}
        if not kw_ and band[i] > BAND_SHADOW: kw_ = dict(disableshadows='1'); cnt['canopy_noshadow'] = cnt.get('canopy_noshadow', 0) + 1
        yaw_ = rng.uniform(0, 360) if D_ is None else yaw_d
        if W.prop(None, float(X[i]), float(Y[i]), float(Z[i]) - min(sink, 8.0) if sink <= 8.0 else float(Z[i]) - sink, yaw_, stock=m, trunk=tr,
                  check=True, pad=22.0, scale=sc, tag='tree' if sink > 8.0 else None, **kw_) is not None:
            cnt['canopy'] += 1; cnt['canopy_far'] += int(far_)
    # overhaul 5 (integration, track K's request): the band beyond the moat out to the terrain edge (the grid above stops at MAP + 380,
    # the skybox's front row starts past the sky shell): small banyans (canopy height, so World.ring_keep keeps them) on their own
    # RandomState, so nothing above moves. Only beyond the moat's outer bank; no shadows (nobody stands out there)
    if hasattr(L, 'moat_band'):
        rb = np.random.RandomState(4161); xe2, ye2 = L.TERRAIN_X - 150.0, L.TERRAIN_Y - 150.0
        xs2 = np.arange(-xe2, xe2, 200.0); ys2 = np.arange(-ye2, ye2, 200.0)
        X2, Y2 = np.meshgrid(xs2, ys2, indexing='ij'); X2 = X2.ravel(); Y2 = Y2.ravel()
        U2 = rb.uniform(size=(len(X2), 6))
        X2 = X2 + (U2[:, 0] - 0.5) * 0.84 * 200.0; Y2 = Y2 + (U2[:, 1] - 0.5) * 0.84 * 200.0
        out2 = ((np.abs(X2) > XE) | (np.abs(Y2) > YE)) & (np.abs(X2) < xe2) & (np.abs(Y2) < ye2)
        out2 &= L.ring_dist(X2, Y2) > L.moat_band()[1] + 200.0
        Z2 = L.height(X2, Y2); sl2 = L.slope(X2, Y2)
        cnt['canopy_outer'] = 0
        for i in np.nonzero(out2 & (U2[:, 2] < 0.55) & (sl2 < 30.0) & (Z2 > L.WATER_Z + 26.0))[0]:
            m = S.BANYAN_S[int(U2[i, 3] * 2) % 2]; sc = 0.95 + 0.4 * float(U2[i, 4]); tr = S.TRUNK[m]
            sink = 7.0 + math.tan(math.radians(float(sl2[i]))) * tr * sc * 0.6
            if W.prop(None, float(X2[i]), float(Y2[i]), float(Z2[i]) - sink, float(U2[i, 5]) * 360.0, stock=m, trunk=tr, check=True, pad=22.0, scale=sc,
                      tag='tree' if sink > 8.0 else None, disableshadows='1') is not None:
                cnt['canopy_outer'] += 1
    # (overhaul 3 fix pass) every pass below the canopy draws from its own RandomState, and every candidate takes its draws before any
    # test can reject it (pre-drawn rows): a hut, a footprint or a rule change elsewhere moves only the plants it touches, not the rest of
    # the map. mv-1.0's first integration shifted one shared stream and reshuffled 1,280 of 1,291 grass props map-wide. The canopy keeps
    # rng 4131 as it was (its banyans are what the perf and sightline numbers were measured on).
    def rows(seed, n, k):
        return iter(np.random.RandomState(seed).uniform(size=(max(int(n), 1), k)))
    def U(u, a, b): return a + (b - a) * float(u)
    def I(u, n): return min(int(float(u) * n), n - 1)
    # ---- palms along the river banks
    xs_p = np.arange(-5400.0, 4950.0, 150.0); pr_ = rows(5133, len(xs_p) * 2, 16)
    for x in xs_p:
        for s in (-1, 1):
            u = next(pr_)
            if u[0] > 0.5 or abs(x - L.BRIDGE_X) < 420.0: continue
            px = x + U(u[1], -60, 60); py = float(L.river_y(px)) + s * (L.BANK_W + U(u[2], 30, 190))
            if L.in_paddies(np.array([px]), np.array([py]))[0] or gz(px, py) < L.WATER_Z + 20.0 or float(L.slope(px, py)) > 18.0: continue
            r_, h_ = L.road_dist(np.array([px]), np.array([py]))
            if r_[0] < h_[0] + 50.0: continue
            xp = [X_[k] for k in ('palm_coconut', 'palm_jungle') if k in X_]
            if not W.rotor_ok(S.PALMS[0], px, py, 1.2): continue
            if xp and u[3] < 0.45:
                m = xp[I(u[4], len(xp))]; sc = U(u[5], 1.0, 1.35)
                if W.prop(None, px, py, gz(px, py) - 4.0, U(u[6], 0, 360), stock=m, trunk=M.TRUNK[m], check=True, pad=24.0, scale=sc, solid='0') is not None:
                    W.trunk_clip(px, py, gz(px, py), M.TRUNK[m] * sc); cnt['palm'] += 1
            else:
                m = S.PALMS[I(u[4], len(S.PALMS))]
                if W.prop(None, px, py, gz(px, py) - 4.0, U(u[6], 0, 360), stock=m, trunk=S.TRUNK[m], check=True, pad=24.0, scale=U(u[5], 0.85, 1.2)) is not None: cnt['palm'] += 1
            if u[7] < 0.35:
                bx_, by_ = px + U(u[8], -150, 150), py + s * U(u[9], 40, 160)
                if gz(bx_, by_) > L.WATER_Z + 20.0 and float(L.slope(bx_, by_)) < 16.0 and float(L.clearing(np.array([bx_]), np.array([by_]))[0]) < 0.9:
                    if 'bamboo' in X_ and u[10] < 0.6:     # a grove you walk through: the canes are thin, the model is not solid
                        if W.prop(None, bx_, by_, gz(bx_, by_) - 3.0, U(u[11], 0, 360), stock=X_['bamboo'], trunk=M.TRUNK[X_['bamboo']], check=True, pad=20.0,
                                  scale=U(u[12], 0.9, 1.25), solid='0') is not None: cnt['bamboo'] += 1
                    elif W.prop('bamboo_clump', bx_, by_, gz(bx_, by_) - 3.0, U(u[11], 0, 360), trunk=S.TRUNK_MV['bamboo_clump'], check=True, pad=20.0,
                                scale=U(u[12], 0.85, 1.2)) is not None: cnt['bamboo'] += 1
    # ---- bamboo groves on the floodplain and the terraces (the converted grove is the best foliage piece: walk-through canes)
    if 'bamboo' in X_:
        br_ = rows(5134, 260, 8)
        for _ in range(260):
            if cnt['bamboo'] >= 46: break
            u = next(br_)
            bx_ = U(u[0], -L.MAP_X + 300.0, L.MARSH_X0); by_ = float(L.river_y(bx_)) + (1 if u[1] < 0.5 else -1) * U(u[2], L.BANK_W + 120.0, 2300.0)
            if not L.in_play(bx_, by_) or L.in_paddies(np.array([bx_]), np.array([by_]))[0] or float(L.slope(bx_, by_)) > 14.0: continue
            if float(L.clearing(np.array([bx_]), np.array([by_]))[0]) > 0.5 or gz(bx_, by_) < L.WATER_Z + 24.0: continue
            if not W.rotor_ok(X_['bamboo'], bx_, by_, 1.3): continue
            if W.prop(None, bx_, by_, gz(bx_, by_) - 3.0, U(u[3], 0, 360), stock=X_['bamboo'], trunk=M.TRUNK[X_['bamboo']], check=True, pad=30.0,
                      scale=U(u[4], 0.9, 1.3), solid='0') is not None: cnt['bamboo'] += 1
    # ---- understorey: tall tropical plants, small palms, yucca and taro under the canopy (walk-through, no collision)
    rng = np.random.RandomState(5135)                 # (fix pass: the understorey's own stream; grid() draws from it too)
    X, Y = grid(150.0)
    m_ = near_play(X, Y) & L.in_play(X, Y)
    X, Y = X[m_], Y[m_]
    dens = np.maximum(L.jungle(X, Y), 0.25 * (1.0 - L.clearing(X, Y))) * i_under(X, Y); sl = L.slope(X, Y); Z = L.height(X, Y)
    ok = (rng.uniform(size=X.shape) < dens * 1.1) & (sl < 34.0) & (Z > L.WATER_Z + 14.0) & ~L.in_paddies(X, Y)
    under = S.TROPICAL_L * 3 + S.TROPICAL_M * 3 + S.PALMS_SMALL + S.YUCCA + S.TARO + [X_[k] for k in ('bush', 'bush', 'palm_nypa', 'taro') if k in X_]
    idx = np.nonzero(ok)[0]
    if len(idx) > 2100: idx = rng.choice(idx, 2100, replace=False)
    ur_ = rows(5145, len(idx), 6)
    for i in idx:
        u = next(ur_)
        m = under[I(u[0], len(under))]
        if not W.free(float(X[i]), float(Y[i]), 10.0, float(Z[i])): continue
        if 'tree_small' in X_ and cnt['small_tree'] < 160 and float(sl[i]) < 20.0 and u[1] < 0.1:      # a slim tree: non-solid model, clipped trunk
            m = X_['tree_small']; sc = U(u[2], 1.0, 1.5)
            if not W.rotor_ok(m, float(X[i]), float(Y[i]), sc): continue
            if W.prop(None, float(X[i]), float(Y[i]), float(Z[i]) - 4.0, U(u[3], 0, 360), stock=m, trunk=M.TRUNK[m], check=True, pad=16.0, scale=sc, solid='0') is not None:
                W.trunk_clip(float(X[i]), float(Y[i]), float(Z[i]), M.TRUNK[m] * sc); cnt['small_tree'] += 1
            continue
        z_ = float(Z[i]) - 3.0
        if 'nypa' in m:         # pass 4 review: a nypa stood 7.4 u over a slope (check_play 6 reads it as a tree on a 36-u trunk footprint over
            # the coarse terrain mesh): sink it to the mesh's low side under that footprint
            # (listed as rooted in the slope when that is more than 8 u under the smooth field: check_world's ground test)
            z_ = min(float(Z[i]), float(TER.mesh_low(float(X[i]), float(Y[i]))[0])) - 3.0 - 18.0 * math.tan(math.radians(float(sl[i])))
        W.prop(None, float(X[i]), float(Y[i]), z_, U(u[3], 0, 360), stock=m, solid='0', reg=False,
               scale=U(u[4], 0.9, 1.3) if M.is_ext(m) else U(u[4], 0.9, 1.5), tag='rooted in slope' if z_ < float(Z[i]) - 7.5 else None); cnt['under'] += 1
    # ---- ferns and small plants: only near where people walk (roads, flags, bases)
    rng = np.random.RandomState(5136)
    X, Y = grid(105.0)
    rd, hw = L.road_dist(X, Y)
    nf = np.full(X.shape, 1e9)
    for _, _, (fx, fy) in L.FLAGS: nf = np.minimum(nf, np.hypot(X - fx, Y - fy))
    nf = np.minimum(nf, np.minimum(np.hypot(X - L.CT_BASE[0], Y - L.CT_BASE[1]) - 900.0, np.hypot(X - L.T_BASE[0], Y - L.T_BASE[1]) - 300.0))
    m_ = ((rd < 420.0) | (nf < 950.0)) & L.in_play(X, Y)
    X, Y = X[m_], Y[m_]
    dens = (L.jungle(X, Y) + 0.25 * (1.0 - L.clearing(X, Y))) * i_under(X, Y); sl = L.slope(X, Y); Z = L.height(X, Y)
    ok = (rng.uniform(size=X.shape) < dens * 1.1) & (sl < 36.0) & (Z > L.WATER_Z + 10.0) & ~L.in_paddies(X, Y)
    small = S.FERNS * 2 + S.TROPICAL_S + S.WEEDS + [X_[k] for k in ('ferns', 'ferns', 'grass_low') if k in X_]
    idx = np.nonzero(ok)[0]
    if len(idx) > 1500: idx = rng.choice(idx, 1500, replace=False)
    fr_ = rows(5146, len(idx), 3)
    for i in idx:
        u = next(fr_)
        m = small[I(u[0], len(small))]
        if not W.free(float(X[i]), float(Y[i]), 8.0, float(Z[i])): continue
        W.prop(None, float(X[i]), float(Y[i]), float(Z[i]) - 1.5, U(u[1], 0, 360), stock=m, solid='0', reg=False,
               scale=U(u[2], 0.8, 1.1) if M.is_ext(m) else U(u[2], 1.0, 1.7)); cnt['fern'] += 1
    # ---- ferns and bushes along the eroded ravines: points straight from the undergrowth image (the same every run)
    F = TER.img('undergrowth')
    if F is not None and ('ferns' in X_ or 'bush' in X_):
        FX_, FY_ = F.XY
        damp = F.Z * L.in_play(FX_, FY_) * (np.abs(L.detail(FX_, FY_)) > 6.0) * (L.water_dist(FX_, FY_) < 3300.0)
        rav = [X_[k] for k in ('ferns', 'ferns', 'bush') if k in X_]
        rr_ = rows(5137, 700, 3)
        for (x, y) in TI.scatter_density(F.like(damp), spacing=110.0, seed=7, limit=700):
            u = next(rr_)
            if float(L.slope(x, y)) > 36.0 or gz(x, y) < L.WATER_Z + 10.0 or not W.free(x, y, 10.0): continue
            m = rav[I(u[0], len(rav))]
            z_ = min(gz(x, y), float(TER.mesh_low(x, y)[0])) - 2.5        # on the terrain mesh's low side (the ravine banks are steep)
            W.prop(None, float(x), float(y), z_, U(u[1], 0, 360), stock=m, solid='0', reg=False, scale=U(u[2], 0.8, 1.15),
                   tag='rooted in slope' if z_ < gz(x, y) - 7.5 else None); cnt['ravine'] += 1
    # ---- elephant grass fields on the floodplain and terraces (cover from the air)
    rng = np.random.RandomState(5138)
    X, Y = grid(66.0, jit=0.48)
    m_ = L.in_play(X, Y) & (L.water_dist(X, Y) < 2900.0)
    X, Y = X[m_], Y[m_]
    g = np.clip(L.grass(X, Y) * i_grass(X, Y), 0, 1); sl = L.slope(X, Y); Z = L.height(X, Y); rd, hw = L.road_dist(X, Y)
    ok = (g > 0.12) & (rng.uniform(size=X.shape) < np.minimum(1.0, g * 1.7)) & (sl < 20.0) & (Z > L.WATER_Z + 14.0) & (rd > hw + 26.0)
    idx = np.nonzero(ok)[0]
    if len(idx) > 2300: idx = rng.choice(idx, 2300, replace=False)
    gr_ = rows(5148, len(idx), 8)
    fg_ = foreground(X[idx], Y[idx]); fgi = dict(zip(idx.tolist(), fg_.tolist())); cnt['grass_to_shrub'] = 0
    for i in idx:
        u = next(gr_)
        if not W.free(float(X[i]), float(Y[i]), 20.0, float(Z[i])): continue
        # overhaul 7 V4: where people walk the flat grass cards read badly up close: a Valve 3D shrub (dogwood) or a big tropical plant
        # stands there instead (the same draws, so nothing else moves)
        if fgi[int(i)] and u[7] < 0.85:
            sh_ = (S.DOGWOOD * 2 + S.TROPICAL_L)[I(u[4], 2 * len(S.DOGWOOD) + len(S.TROPICAL_L))]
            W.prop(None, float(X[i]), float(Y[i]), float(Z[i]) - 3.0, U(u[2], 0, 360), stock=sh_, solid='0', reg=False, scale=U(u[5], 0.85, 1.15))
            cnt['grass'] += 1; cnt['grass_to_shrub'] += 1
            continue
        # overhaul 1: uniform scales only. A non-uniformly scaled static prop is not instanced (the compile made 1,412 unique fragments of
        # rs_elephant_grass, 109 MB of the map's 206 MB of vertex data): the 2 - 2.5 x height is baked into two pre-scaled copies
        # (mv_models.ensure_tall_grass: x 1.7 and x 2.1 in z) and the copy nearest the old height / width ratio is placed at the old
        # width. The same random draws as before, so nothing else moves.
        if 'grass_tall' in X_ and u[0] < 0.3:        # the converted patch is 48 u high: 2 - 2.5 x makes it elephant grass
            hs = U(u[1], 2.0, 2.5)
            yaw_ = U(u[2], 0, 360); sxy = U(u[3], 1.0, 1.3)
            tall = M.tall_grass(hs / sxy)
            W.prop(None, float(X[i]), float(Y[i]), float(Z[i]) - 4.0, yaw_, stock=tall[0] if tall else X_['grass_tall'], solid='0', reg=False,
                   scale=sxy if tall else (sxy, sxy, hs)); cnt['grass'] += 1
            continue
        nm_ = 'elephant_grass_' + 'abc'[I(u[4], 3)]; yaw_ = U(u[2], 0, 360); sxy = U(u[5], 0.9, 1.3); sz_ = U(u[6], 0.9, 1.25)
        W.prop(nm_, float(X[i]), float(Y[i]), float(Z[i]) - 2.0, yaw_, solid='0', reg=False, scale=math.sqrt(sxy * sz_)); cnt['grass'] += 1
    # ---- reeds along both river banks, at the water line (12 Nov review: the banks were bare mud from the gorge to the marsh)
    cnt['reeds'] = 0
    xs_r = np.arange(-5450.0, L.MARSH_X0, 44.0); rd_ = rows(5139, len(xs_r) * 2, 5)
    for x in xs_r:
        for s in (-1, 1):
            u = next(rd_)
            if u[0] < 0.3 or abs(x - L.BRIDGE_X) < 130.0: continue
            px = x + U(u[1], -18, 18); py = float(L.river_y(px)) + s * (L.RIVER_HW + U(u[2], -22.0, 34.0)); g_ = gz(px, py)
            if not (L.WATER_Z - 14.0 < g_ < L.WATER_Z + 12.0) or not W.free(px, py, 14.0): continue
            if bool(foreground(np.array([px]), np.array([py]), 200.0)[0]):
                # overhaul 7 V4: by the fords, bridges and bank paths the reed cards give way to taro (Valve's 3D leaf plants) or nothing
                if u[0] < 0.62: continue
                # overhaul 7 round 3 (gen 5, check_play 6: 30 taro / leaf plants under water, the reed spots in the new plunge basin):
                # taro is a dry-bank plant: from a wet reed spot it moves up the bank (away from the river, 8-u steps, up to 64 u) to
                # the first ground WET_CLEAR over the water, or the spot stays bare
                if g_ <= water_z(px) + WET_CLEAR:
                    py2 = None
                    for k_ in range(1, 9):
                        if gz(px, py + s * 8.0 * k_) > water_z(px) + WET_CLEAR: py2 = py + s * 8.0 * k_; break
                    if py2 is None or not W.free(px, py2, 14.0): cnt['reeds_wet_bare'] = cnt.get('reeds_wet_bare', 0) + 1; continue
                    py = py2; g_ = gz(px, py); cnt['taro_up_bank'] = cnt.get('taro_up_bank', 0) + 1
                W.prop(None, px, py, g_ - 2.0, U(u[3], 0, 360), stock=S.TARO[I(u[4], len(S.TARO))], solid='0', reg=False, scale=U(u[4], 1.0, 1.4)); cnt['reeds_to_taro'] = cnt.get('reeds_to_taro', 0) + 1
                continue
            W.prop('reeds', px, py, g_ - 2.0, U(u[3], 0, 360), solid='0', reg=False, scale=U(u[4], 0.9, 1.35)); cnt['reeds'] += 1
    # ---- rice in the paddy cells (in the water, off the dikes)
    if RICE_ROWS:
        rice_rows(cnt)
        print('jungle:', cnt)
        return cnt
    for (x0, x1, yr0, yr1, cx, cy) in ((L.PADDY_X0, L.PADDY_X1, L.PADDY_YR0, L.PADDY_YR1, L.PADDY_CELL_X, L.PADDY_CELL_Y),
                                       (L.PADDY2_X0, L.PADDY2_X1, L.PADDY2_YR0, L.PADDY2_YR1, L.PADDY2_CELL_X, L.PADDY2_CELL_Y)):
        xs_c = np.arange(x0 + 20.0, x1 - 19.0, 50.0); ys_c = np.arange(yr0 + 20.0, yr1 - 19.0, 50.0)
        rc_ = rows(5141 + int(x0) % 97, len(xs_c) * len(ys_c), 6)
        for x in xs_c:
            for yr in ys_c:
                w_ = next(rc_)
                px = x + U(w_[0], -12, 12); pr = yr + U(w_[1], -12, 12)
                u = (px - x0) / cx % 1.0; v = (pr - yr0) / cy % 1.0
                if min(u, 1 - u) * cx < 52.0 or min(v, 1 - v) * cy < 52.0 or w_[2] < 0.08: continue
                py = pr + float(L.river_y(px))
                if not W.free(px, py, 10.0) or gz(px, py) > 14.0 + 8.0 * 3 + 1.5 * 4 + 6.0: continue      # not on the island or a dike
                W.prop('rice_clump_' + 'ab'[I(w_[3], 2)], px, py, gz(px, py) - 1.0, U(w_[4], 0, 360), solid='0', reg=False, scale=U(w_[5], 0.9, 1.25)); cnt['rice'] += 1
    print('jungle:', cnt)
    return cnt


def weather():
    """light rain over the flags and the two bases only (one particle system each), distant lightning as a faint screen flash"""
    spots = [c for _, _, c in L.FLAGS] + [L.CT_BASE, L.T_BASE]
    for k, c in enumerate(spots):
        z = surf_z(c[0], c[1]) + 420.0
        fxkit.weather_tiles(((c[0] - 400.0, c[1] - 400.0, z - 400.0), (c[0] + 400.0, c[1] + 400.0, z)), kind='particles/rain_fx/rain_storm_outer.vpcf' if False else 'rain',
                            name='mv_rain_%d' % (k + 1), tile=1024.0, start=True, group=W.group)
    storm = os.environ.get('MV_STORM_LIGHTNING', '1') != '0'
    lt = fxkit.lightning('mv_lightning', (0.0, 0.0, 2600.0), interval=38.0, duration=0.35, thunder=None, start=True, group=W.group, alpha=13 if storm else 26)
    if storm:
        # round 6 J8 V20 (B-V7b): the flash comes from the sky edge. Valve's storm-cloud lightning (de_train's storm set, pak01) at three
        # points past the play edge at z 3,000, fired by the same timer (one after another) and stopped 2.5 s later; the screen flash is
        # halved (alpha 26 -> 13). MV_STORM_LIGHTNING=0: the old flash only. Fill cost: in game, cl_showfps facing the horizon
        # on an ellipse just past the play edge (inside the terrain skirt), at 140 / 205 / 270 degrees: the sun (mv_env, light yaw 205)
        # stands at azimuth 25, so the bolts are on the far side of the sky from it (the flash reads against the darker half)
        x_e = min(L.MAP_X + 900.0, L.TERRAIN_X - 300.0); y_e = min(L.MAP_Y + 900.0, L.TERRAIN_Y - 300.0)
        spots = [(x_e * math.cos(math.radians(a_)), y_e * math.sin(math.radians(a_))) for a_ in STORM_AZ]
        timer = lt['nodes'][0]
        for k, (x, y) in enumerate(spots):
            nm = 'mv_storm_%d' % (k + 1)
            W.particle(x, y, 3000.0, STORM_FX[0], name=nm, active=False)
            if k == 0: W.particle(x, y, 3000.0, STORM_FX[1], name=nm, active=False)        # its branch bolts (same name: one Start)
            P.connect(timer, 'OnTimer', nm, 'Start', delay=0.45 * k, check_output=False)
            P.connect(timer, 'OnTimer', nm, 'Stop', delay=0.45 * k + 2.5, check_output=False)


# ================================================================ build

def mirror_guns():
    """overhaul 2 (game track balance, docs/SCRIPT.md "Overhaul 2 balance"): the two free guns either side can take (the bridge M2 at B,
    the temple DShK at D) both stood on CT's half of the map; one seed put all 1,431 emplaced-gun rounds of a round on the bridge M2.
    Their point mirrors give T's half the same: an M2 at the bridge's north head (the bridge gun mirrored through the bridge centre,
    beside the north ramp as the original stands beside the south one) and a DShK near flag A (the temple gun mirrored through the map
    centre). The mirror point is a wish: the gun goes on the nearest dry, level, free spot within SEARCH u that is still within
    TIE u of its flag (60_conquest / 50_mounted tie a free gun to a flag within CONFIG.MOUNT.FLAG_TIE = 1200). Simulated: mixed-set T
    win rate 33 % -> 40-45 %, emplaced-gun deaths even (sim_balance, 40 seeds)."""
    (_, k0, (bx_, by_), byaw), (_, k1, (tx_, ty_), tyaw) = L.mounted_guns()
    cx, cy = L.BRIDGE_X, L.BRIDGE_Y
    # playtest 9b (skink52: "aims straight into a sandbag"): the north gun's mirror point is behind the north bank's 4-course bag wall and beside
    # the truss (0 deg of free arc). It stands on level ground west of that wall now, looking down the river side of the bridge: 1,080 ground cells
    # in reach, the south gun has 1,200 (tools/mv_gunsight.py, scan of the whole north head)
    wants = [('m2', (-352.0, 502.0), 240.0, L.FLAGS[1][2], 'bridge north'),
             ('dshk', (-(L.TEMPLE[0] + 112.0), -(L.TEMPLE[1] - 110.0)), 130.0, L.FLAGS[0][2], 'flag A')]      # (playtest 9b: the point it always had; the temple gun itself moved)
    SEARCH, TIE = 520.0, 1050.0
    for kind, (wx, wy), yaw, (fx, fy), what in wants:
        best = None
        for r in np.arange(0.0, SEARCH + 1.0, 40.0):
            for k in range(max(1, int(r / 40.0) * 6)):
                a = 2 * math.pi * k / max(1, int(r / 40.0) * 6)
                x, y = wx + r * math.cos(a), wy + r * math.sin(a)
                if math.hypot(x - fx, y - fy) > TIE: continue
                z = gz(x, y)
                if z < L.WATER_Z + 16.0 or float(L.slope(x, y)) > 9.0: continue
                if bool(L.in_paddies(np.array([x]), np.array([y]))[0]) and math.hypot(x - L.ISLAND[0], y - L.ISLAND[1]) > L.ISLAND[2]: continue
                if abs(surf_z(x, y) - z) > 2.0: continue                       # not on a platform / deck
                # the stand, the gunner behind it and the sandbag horseshoe in front: a 90-u disc, man height, free of everything
                # (playtest 9b: the wish itself was measured: solids only, 76 u)
                if not (W.free(x, y, r=90.0, h=90.0) or r == 0.0 and W.free_solid(x, y, 76.0, h=90.0)): continue
                g_ = M.pick(kind); sx_, sy_ = local(x, y, yaw, -g_['seat_back'], 0.0)
                if not W.free(sx_, sy_, r=24.0, h=72.0) or float(L.slope(sx_, sy_)) > 12.0: continue
                best = (x, y); break
            if best: break
        if best is None:
            W.big_skips.append('mirror gun %s (%s) near (%.0f, %.0f)' % (kind, what, wx, wy)); continue
        W.mount(kind, 'any', best[0], best[1], yaw)
        print('  mirror gun %s (%s): (%.0f, %.0f) yaw %.0f, %.0f u from the wish, %.0f u from its flag' % (
            kind, what, best[0], best[1], yaw, math.hypot(best[0] - wx, best[1] - wy), math.hypot(best[0] - fx, best[1] - fy)))

    if getattr(W, 'zpu4', None): W.sites['mounts'].append(W.zpu4); print('  zpu4: mount %d' % len(W.sites['mounts']))      # playtest 9b: last, so the others keep their numbers


# ---------------------------------------------------------------- overhaul 5 (track W): the walled valley
def walls():
    """the ring wall, the B court, their gopuras, breaches and corner towers and the naga causeway (tools/mv_khmer.py): world meshes
    (they block vis) dressed with the stock hr_aztec kit. Before everything else but the karst, so every later prop keeps off them.
    MV_WALLS=0 leaves them out (the overhaul 4 valley)"""
    if os.environ.get('MV_WALLS', '1') == '0' or getattr(L, 'RING', None) is None: return None
    import mv_khmer
    # (integration) the bridge's north checkpoint (bridge(): placed later, unchecked) stands inside the B court near its north wall:
    # keep the wall-foot dressing off its footprint (a court-foot rock went through it, check_world 3)
    W.keep(L.BRIDGE_X, L.BRIDGE_Y + L.BRIDGE_LEN / 2 + L.BRIDGE_RAMP + 150.0, 190.0, name='checkpoint')
    return mv_khmer.build(W)


def gopura_keepouts():
    """(gen 10) W.tree_keep: (x, y, nx, ny) per B-court land gate (layout.court_gates, the door axis = the side's inward normal)"""
    if os.environ.get('MV_GOPURA_KEEP', '1') == '0' or not hasattr(L, 'court_gates'): return
    nrm = {s_: n_ for s_, a_, b_, n_ in L.court_sides()}
    for nm, p, sd, kind in L.court_gates():
        if kind != 'land': continue
        W.tree_keep.append((float(p[0]), float(p[1]), float(nrm[sd][0]), float(nrm[sd][1])))


def detail_pass():
    """overhaul 7 round 3: the detail modules, each build(W) -> stats, in this order (each switch off with its own env flag). A module
    that is not there is skipped with a note; errors inside one are not caught."""
    for name in ('mv_detail_flora', 'mv_detail_ground', 'mv_atmos', 'mv_dress_mil', 'mv_dress_temple', 'mv_tint'):
        try:
            mod = __import__(name)
        except ImportError as e:
            if getattr(e, 'name', None) not in (None, name): raise
            print('  %s: not found, skipped' % name); continue
        st = mod.build(W)
        print('  %s: %s' % (name, st))


def overlay_pass():
    """overhaul 7 round 2: tools/mv_overlay.build(W) -> stats dict, after the vines (every stone mesh and prop is in). Skipped with a
    note when the module or its build() is missing; an error inside build() is not swallowed. MV_OVERLAY=0 skips it."""
    if os.environ.get('MV_OVERLAY', '1') == '0':
        print('  overlays (round 2): off (MV_OVERLAY=0)'); return None
    try:
        import mv_overlay
    except ImportError as e:
        if getattr(e, 'name', None) not in (None, 'mv_overlay'): raise       # mv_overlay exists but one of ITS imports failed: report it
        print('  overlays (round 2): tools/mv_overlay.py not found, skipped'); return None
    if not callable(getattr(mv_overlay, 'build', None)):
        print('  overlays (round 2): mv_overlay has no build(W), skipped'); return None
    st = mv_overlay.build(W)
    print('  overlays (round 2): %s' % (st,))
    return st


# playtest 10: the thatched huts were almost black inside. Measured in the baked map: 0.003-0.008 on their inner walls against 0.06-0.12 outside, and the
# exposure cannot open further with a bright doorway in view. Two of the three huts have an oil lamp on the table (p_village_tv.household) and the camp
# huts a storm lantern under the ridge, none of them gave light; hooch_c gets the stock lantern under its loft's edge. One small warm light at each, as the tunnels'
# lamps are: Stationary, no shadow, range 190 u, so hands and weapons take it too. They bring the inner walls to 0.025-0.04, a third to a half of the shade outside (55 L / (4 pi d2), mv_khmer.GATE_FILL). OFF (24 Dec: skink52 was asked about the dark huts and wants no change for its own sake): MV_HUT_LAMPS=1 puts them in. {model: ((x, y, z) in the model, lumens, lantern prop?)}.
HUT_LAMPS = {'hooch_a': ((22.0, 29.0, 58.0), 140, False), 'hooch_b': ((6.0, 41.0, 58.0), 110, False), 'hooch_c': ((-14.0, 34.0, 70.0), 160, True), 'camp_hut': ((20.0, 0.0, 104.0), 140, False)}


def hut_lamps():
    """(playtest 10) -> how many lights"""
    if os.environ.get('MV_HUT_LAMPS', '0') == '0': return 0
    n = 0; seen = set()
    for f in W.bld:
        nm = f.get('model', '').split('/')[-1][:-5]
        if nm not in HUT_LAMPS or (nm, round(f['c'][0]), round(f['c'][1])) in seen: continue
        seen.add((nm, round(f['c'][0]), round(f['c'][1])))
        (lx, ly, lz), lm, prop_ = HUT_LAMPS[nm]; lo, hi = W.B(f['model']); a = f['a']; c_, s_ = math.cos(a), math.sin(a)
        bx, by = (lo[0] + hi[0]) / 2.0, (lo[1] + hi[1]) / 2.0                            # the footprint's middle is the bounds' middle, not the origin
        ox, oy, oz = f['c'][0] - (c_ * bx - s_ * by), f['c'][1] - (s_ * bx + c_ * by), f['z'][0] - lo[2]
        x, y, z = ox + c_ * lx - s_ * ly, oy + s_ * lx + c_ * ly, oz + lz
        if prop_:                                                                        # its bail (13 u over the origin) on the joist at 92 u
            W.prop(None, x, y, oz + 79.0, math.degrees(a), stock='models/props/cs_italy/it_lantern1.vmdl', solid='0', reg=False, check=False, tag='hang', disableshadows='1', ring_ok=True)
        W.lamp(x, y, z, lm, color='255 180 104', rng_=190.0); n += 1
    print('  hut lamps (playtest 10): %d' % n)
    return n


def build(d, group, out, T, karst, clone):
    global W
    W = World(d, group, out, T, karst, clone)
    W.rotors = rotor_plan()
    for kk, (kx, ky, kr, kh, ks) in zip(W.karst, L.KARST):      # 12 Nov review: the towers before anything else (a camp hut stood inside karst 1)
        W.keep_disc(kx, ky, kr * 1.12, z=kk['z0'], name='karst', h=kh + 400.0)
    W.dressing = True                                # overhaul 6 W4.1: the walls' own dressing (core out of the stone, no margin)
    walls()                                          # overhaul 5 (track W): the ring, the B court, their gopuras and the causeway
    gopura_keepouts()                                # (gen 10) no tree in front of a court gopura door (GOPURA_KEEP)
    ruins = None
    if os.environ.get('MV_RUINS', '1') != '0' and getattr(L, 'RING', None) is not None:
        import mv_ruins as ruins                     # overhaul 6 W2: the foot line (rubble, collapsed walls, clips) and the sightline breakers
        ruins.build_lines(W)
    W.dressing = False
    M.ensure_dyn(out)                                # the prop_dynamic twin of the converted crash hulk
    M.ensure_tall_grass(out)                         # overhaul 1: pre-scaled elephant grass (uniform scales instance)
    tunnels()
    firebase()
    camp()
    import mv_perimeter; mv_perimeter.build(W)       # PLAN_SPAWN SP3: T palisade + gates, spawn screens, net, CT-R / CT-G / CT-S (before dressing)
    base_flags()                                     # playtest 10: each side's own flag, flying
    W.dressing = True; temple(); W.dressing = False      # platforms before the flag keep-outs that stand on them (W4.1: its dressing)
    paddies(); paddy_cover(); bridge(); village(); crash_site()
    waterfall(); marsh(); karst_dressing()
    roads_and_craters()
    aid_stations()                                   # overhaul 2: before the jungle and the stakes take the flat spots
    mirror_guns()                                    # overhaul 2: mv_mount_9 / 10, after every other gun (the numbers stay)
    cnt = jungle()
    zone_rings()                                     # overhaul 1: after the jungle (placed first they cost the flags trunk cover: check_play 3)
    if ruins is not None:
        W.dressing = True; ruins.build_cover(W); W.dressing = False   # overhaul 6 W2: stone cover where check_play 13 found none within 256 u
    nsw = W.sweep_stone()                            # overhaul 6 W4.1: scatter a later stone mesh covered (+ fix pass: plants in a lion's view)
    import mv_vines; mv_vines.build(W)               # overhaul 7 V5: wall ivy and liana ropes, read off the finished stone mask
    # (playtest 9 integration) the one real trap on the map, in gen 11 too: a man who jumps in between the rocket crates and the open case in the PAVN camp cannot get
    # out (check_play 1, -3736 3320): filled with player clip
    # (playtest 10: no clip; the case and the latrine behind the south-west bunker are moved apart instead)
    if INNER_CLIPS: W.clip(P.box((-3748.0, 3308.0, 294.0), (-3724.0, 3332.0, 500.0), mat=TER.CLIP))
    else: free_traps()
    import mv_strips; mv_strips.build(W)             # pt9: the root curtains and bundles onto the real stone, none past a wall's end; MV_STRIPS=0 off
    import mv_vignette; mv_vignette.build(W)         # round 7 C: the loose kit into story clusters (after all stone, before overlays and detail); MV_VIGNETTE=0 off
    overlay_pass()                                   # overhaul 7 round 2: tools/mv_overlay.py (decals / ground-border strips); MV_OVERLAY=0 off
    detail_pass()                                    # overhaul 7 round 3: flora / ground / atmos / military / temple dressing modules
    import mv_litter; print('  mud fans (round 5 R8c): %s' % {k: v for k, v in mv_litter.build_mud(W).items() if not k.startswith('_')})
    print('  ground moss (overhaul 7 V2): %s' % MOSS.STATS)
    print('  lion views (W4 fix pass): %d plants placed before a lion pair dropped from its view corridor (%s)' % (
        sum(W.lion_swept.values()), ', '.join('%s %d' % (m.split('/')[-1][:-5], n) for m, n in W.lion_swept.most_common(6))))
    weather()
    hut_lamps()                                      # playtest 10: the huts' oil lamps give light
    W.drop_gopura()                                  # (gen 10) the trees in front of the court gopura doors, last (no draw changes)
    import mv_wallevents; print('  wall events (round 7 D): %s' % mv_wallevents.build(W))      # banyan roots, slumps and creepers on the ring / court walls; own streams, no footprints. MV_WALL_R7=0 off
    import mv_village_life; print('  village life: %s' % mv_village_life.build(W))      # shrines, wells, small civilian scenes; after every other pass (nothing else moves); MV_VILLAGE_LIFE=0 off
    import mv_village_life as VLF; print('  zone stakes in later kit: %d moved' % VLF.free_stakes(W))
    import mv_nearfield; mv_nearfield.build(W, late=True)      # round 7 R7-B: weeds, scraps and trodden soil where people stand (no props); after the village scenes, whose worn earth it keeps off; MV_NEARFIELD=0 off
    import mv_chickens; print('  chickens: %s' % mv_chickens.build(W))      # fix round 24 Dec: CS2's own chicken entities by the village and the paddies; MV_CHICKENS=0 off
    print('  stone footprints (W4.1): %d scatter props kept off the stone (%s); %d swept after the cover (%s); %d nodraw undersides over the ground given stone (W4.4)' % (
        sum(W.stone_cut.values()), ', '.join('%s %d' % (m.split('/')[-1][:-5], n) for m, n in W.stone_cut.most_common(8)),
        nsw, ', '.join('%s %d' % (m.split('/')[-1][:-5], n) for m, n in W.stone_swept.most_common(6)), getattr(W, 'under_fixed', 0)))
    print('  z-fight (W4.3 + fix pass): %d world-mesh faces moved 0.75 u off a coplanar overlapping face (%d of them out, over the other face; %d moved on a further step), %d left (a neighbour would bend)' % (
        getattr(W, 'zf_moved', 0), getattr(W, 'zf_out', 0), getattr(W, 'zf_out2', 0), getattr(W, 'zf_skipped', 0)))
    n = sum(W.count.values())
    for b in W.big_skips: print('  did not fit: ' + b)
    if W.ring is not None:          # overhaul 5 (track K)
        print('  ring wall: %d props outside the ring or in the wall footing left out (%s); %d canopy trees kept beyond the moat (%s)' % (
            sum(W.ring_cut.values()), ', '.join('%s %d' % (m.split('/')[-1][:-5], n) for m, n in W.ring_cut.most_common(8)),
            sum(W.ring_canopy.values()), ', '.join('%s %d' % (m.split('/')[-1][:-5], n) for m, n in W.ring_canopy.most_common(5))))
    if W.foot_band:
        print('  foot line (W2 fix pass): %d plants / trees / rocks kept in the freed band, trees faded at %g-%g u (%s)' % (
            sum(W.foot_band.values()), BAND_TREE_FADE[0], BAND_TREE_FADE[1], ', '.join('%s %d' % (m.split('/')[-1][:-5], n) for m, n in W.foot_band.most_common(8))))
    if W.foot_cut or W.foot_other:
        print('  foot line (W2): %d props left out of the freed band (%s); not cut, in the band: %s' % (
            sum(W.foot_cut.values()), ', '.join('%s %d' % (m.split('/')[-1][:-5], n) for m, n in W.foot_cut.most_common(6)),
            ', '.join('%s %d' % (m.split('/')[-1][:-5], n) for m, n in W.foot_other.most_common(10)) or 'nothing'))
    if W.tree_kept: print('  gopura doors (gen 10): %d trees out of the %d door keep-outs, %d props in all with their drapes / roots / litter (%s)' % (
        len(W.gop_doomed), 2 * len(W.tree_keep), sum(W.tree_kept.values()), ', '.join('%s %d' % (m.split('/')[-1][:-5], n) for m, n in W.tree_kept.most_common(8))))
    if W.hut_lifts: print('  huts lifted / turned on rising ground (floor over the terrain, doorway clear): ' + ', '.join('%s (%d, %d) +%.0f u' % h for h in W.hut_lifts))
    if W.rotor_skips: print('  kept out of the rotor cylinders: ' + ', '.join('%s %d' % kv for kv in sorted(W.rotor_skips.items(), key=lambda kv: -kv[1])))
    print('places: %d prop_static (%d models), %d skipped for overlap, %d exceptions; props not built yet: %s' % (
        n, len(W.count), sum(W.skipped.values()), len(W.exc), ', '.join(sorted(W.missing)) or 'none'))
    return W
