"""mg_monsoon world detail, ground and water dressing (round 3, 21 Dec 2026): the layer large jungle maps put on the ground under
everything else. Purely visual: every prop is solid 0 (no collision, no nav, no cover), fades, casts no sun shadow, and keeps out of
the roads (half width + 40 u), the flags (FLAG_R + 60), the bases, tunnel mouths, walk-in rooms, platform tops, the bridge, the fords,
the paddy dikes and the temple court. build(W) runs last in mv_places.build (after mv_vines and mv_overlay), reads every prop placed
before it (vmaplib.new_children) and the stone mask (W.stone), and returns a stats dict.

  ROOTS     tree_root_cluster_1 (hr_massive, 3,447 tris, flat surface roots) round the trunk of medium / large banyans near play,
            scaled to the trunk, z = terrain mesh - 2, pitched / rolled to the slope, tinted 120 105 85 (mv_shots does not draw a prop's
            rendercolor: the roots read pale in its shots; judge the colour in game). Max ROOTS_MAX.
  LEAVES    ground_leaves_1 (877 tris, brown litter) beside medium / large banyans and rubber trees within 2,500 u of a flag, on the
            downhill side, 40-130 u off the trunk, conformed to the terrain mesh.
  RCARDS    2-3 hr_aztec_roots_edge_03 / _05 (24 tris) radiating from small banyans near play, one end against the trunk, the other
            in the ground.
  DEBRIS    clusters of 3-6 ch2_detail_debris_leaves_001..005 (4-16 tris, tinted 150 130 95) at wall feet and stair feet: 56-110 u off the
            stone (mv_overlay's ground strips own the first 46 u), 0.6 u or more over the terrain mesh.
  ROCKS     groups of 3-6 aztec_river_rock_01..05 at the river's waterline every 250-400 u along both banks, half sunk; none in the
            fords, within 150 u of the bridge or in the waterfall's own dressing (x < FALL_X + 450).
  LILY      rafts of lily_pad (+ 1 in 6 lily flowers) on still water: the oxbow, the plunge pool's quiet sides, paddy cell corners,
            a few moat reaches; z = the water sheet + 0.3 (tag 'water': check_play's under-water test lets them be).
  PUDDLES   urban_puddle_model01a / 02a on flat low spots beside the roads (just outside the keep-out), the village yard and bunker
            aprons; at most one per 300 u of road; top face 0.7-2.0 u over the terrain mesh (mv_placecheck 15 wants 0.5);
            rain_puddle_ripples_small on 1 in 4.
  PEBBLES   aztec_ground_rock_01_rock_cluster_01..07 (S.ROCK_CLUSTERS) on trail edges where a trail crosses a stream or the river and
            along trails, one per 600 u.
Round 4 (gen 7a checks): DEBRIS and LEAVES are single-sided pieces lying along the ground; HRaster.risk() predicts check_world 11's
back-face listing from every terrain eye within 1,500 u and a piece is only placed where no eye would see its back. The litter (LEAVES)
shows its backs from under ~9 deg almost everywhere, so it is off by default; the debris cards use 001-004 (005 overlaps itself
coplanar, check_world 15's "inside our own models"); the debris and the puddles keep off mv_litter's patches (W.litter_patches; a card
and a puddle were coplanar with dirt patches over 397 and 214 u2).
Round 6 (PLAN_R6 V14): FOOTRUB rubble edge pieces where the ground has buried a wall's plinth course by 30 u +, CREST grass tufts on
convex crests over 25 deg, GULLY washed stones in the tributary gully beds; all off the PT9 ghat glacis (see "(round 6" above build()).
Round 6B (gen 8 r_corner): a debris card that falls on a litter patch lies on the litter (mv_litter.surface_z, LIT_CLR over it) instead
of being skipped (MV_DG_DEBRIS_LITTER=0: skipped); LITLEAF lays a few leaf cards inside the rim of the tree litter (MV_DG_LITLEAF=0 off,
MV_DG_LITLEAF_MAX). Both are drawn so that every card placed before is where it was.
Env flags: MV_DETAIL_GROUND=0 off; MV_DG_<KIND>=0 per kind (ROOTS, DEBRIS, ROCKS, LILY, PUDDLES, PEBBLES, FOOTRUB, CREST, GULLY; MV_DG_R6=0
the three round-6 kinds); RCARDS is off unless MV_DG_RCARDS=1 (review r3d), LEAVES unless MV_DG_LEAVES=1 (round 4).
The checks (check_play / check_world) read bounds from mv_stock.bounds_table: EXTRA_BOUNDS here are merged into mv_stock.STOCK and the
World's placer table at build time; placements are designed to pass with those bounds and with the checks' 24-u default box alike.
AI-generated (Claude) for skink52, 21 Dec 2026. Unit tested offline on the gen-5 map (scratch harness); not compiled, not seen in game.
"""
import os, math, zlib
import numpy as np
import layout as L
import mv_stock as S

ON = os.environ.get('MV_DETAIL_GROUND', '1') != '0'
KINDS = ('roots', 'leaves', 'rcards', 'debris', 'rocks', 'lily', 'puddles', 'pebbles')
# (review r3d: the root cards are off by default: hr_aztec_roots_edge is a hanging root curtain, and stood up at a trunk foot it read as a
# hairy fence beside the tree in the GPU shots; MV_DG_RCARDS=1 brings them back)
# (round 4: the leaf litter is off by default too: ground_leaves_1 is a crumpled single-sided pile that shows the backs of its leaves
# from under ~9 deg over its plane, so check_world 11 listed 17 of gen 7a's 100 and the back-face predictor (HRaster.risk) found every
# spot but 2 at risk, at 280 s of tries; mv_litter's tree patches now carry the litter under the trees. MV_DG_LEAVES=1 brings it back,
# gated by the predictor)
KIND_ON = {k: os.environ.get('MV_DG_' + k.upper(), '0' if k in ('rcards', 'leaves') else '1') != '0' for k in KINDS}

AZ = 'models/props/de_aztec/hr_aztec/aztec_foliage/'
RR = 'models/props/de_aztec/hr_aztec/aztec_stairs/aztec_river_rock_0%d.vmdl'
ROOT_CLUSTER = 'models/props/hr_massive/tree_root_1/tree_root_cluster_1.vmdl'
LEAVES = 'models/foliage/ground/ground_leaves_1.vmdl'
RCARDS = [AZ + 'hr_aztec_roots_edge_03.vmdl', AZ + 'hr_aztec_roots_edge_05.vmdl']
DEBRIS = ['models/de_cache_s2/debris/detail_debris/ch2_detail_debris_leaves_00%d.vmdl' % k for k in (1, 2, 3, 4, 5)]
LILY_PAD = 'models/props/de_inferno/hr_i/lily_pad/lily_pad.vmdl'
LILY_FLOWER = 'models/props/de_inferno/hr_i/lily_pad/lily.vmdl'
PUDDLES = ['models/effects/urban_puddle_model01a.vmdl', 'models/effects/urban_puddle_model02a.vmdl']
RIPPLES = 'particles/rain_fx/rain_puddle_ripples_small.vpcf'
# (round 6B, gen 8 r_corner) a debris card that falls on one of mv_litter's patches lies on the litter (LIT_CLR over its solved surface,
# mv_litter.surface_z) instead of being skipped (gen 8: 403 skips, debris 97 -> 64, the orange leaf scatter gone from r_corner). Its
# colour comes from its own position (the main draws run as before: every off-litter card is where it was). MV_DG_DEBRIS_LITTER=0: skipped
DEBRIS_LITTER = os.environ.get('MV_DG_DEBRIS_LITTER', '1') != '0'
LIT_CLR, LIT_STEP, LIT_FLOAT = 0.7, 0.6, 5.0      # over the litter (> ZF_D 0.5); each later on-litter card of a cluster 0.6 higher; at most this over the terrain
# (r6B review) the litter itself floats 1-6 u over the terrain (mv_litter float_p50 2.85): a card hanging past a patch's edge showed 2-4.9 u
# of air under its off-litter part (63 of 107 cards in the gen-8 harness). Its samples off the litter may stand at most LIT_OVER over the
# terrain mesh. MV_DG_LITTER_OVERHANG=1: any overhang up to LIT_FLOAT, as first built
LIT_OVER = 1.5 if os.environ.get('MV_DG_LITTER_OVERHANG', '0') == '0' else LIT_FLOAT
RIPPLE_RAIN = os.environ.get('MV_DG_RIPPLE_RAINONLY', '1') != '0'      # (r6 review) puddle ripples only inside the rain tiles


def _in_rain(x, y):
    """inside a rain tile (mv_places.weather(): 800-u squares over the 5 flags and the 2 bases)"""
    return any(abs(x - c[0]) < 400.0 and abs(y - c[1]) < 400.0 for c in [f[2] for f in L.FLAGS] + [L.CT_BASE, L.T_BASE])
PEBBLES = list(S.ROCK_CLUSTERS)
# bounds (lo, hi) measured from the pak01 meshes (Source2Viewer glb exports, 21 Dec 2026); LOD0 triangles for the stats
EXTRA_BOUNDS = {
    ROOT_CLUSTER: ((-65.9, -55.9, -5.1), (62.3, 66.8, 6.9)),
    LILY_PAD: ((-16.6, -14.6, 0.2), (19.0, 37.2, 0.4)),
    LILY_FLOWER: ((-6.1, -6.7, 0.1), (5.2, 6.7, 5.6)),
    PUDDLES[0]: ((-29.8, -32.0, 0.0), (32.0, 32.0, 1.0)),
    PUDDLES[1]: ((-59.7, -64.0, 0.0), (64.0, 64.0, 1.0)),
    DEBRIS[0]: ((-12.6, -17.5, 0.2), (12.6, 17.5, 0.3)), DEBRIS[1]: ((-9.5, -7.7, 0.2), (9.5, 7.7, 0.3)),
    DEBRIS[2]: ((-11.4, -8.2, 0.2), (11.4, 8.2, 0.3)), DEBRIS[3]: ((-3.9, -7.0, 0.2), (3.9, 7.0, 0.3)),
    DEBRIS[4]: ((-14.9, -18.6, 0.2), (14.9, 18.6, 1.2)),
    RR % 1: ((-16.0, -24.5, -10.0), (16.0, 24.5, 10.0)), RR % 2: ((-17.0, -14.0, -25.0), (17.0, 14.0, 26.0)),
    RR % 3: ((-23.5, -27.0, -30.0), (23.5, 27.0, 31.0)), RR % 4: ((-20.0, -19.0, -29.0), (20.0, 19.0, 29.0)),
    RR % 5: ((-26.0, -18.0, -38.0), (26.0, 18.0, 38.0)),
}
TRIS = {ROOT_CLUSTER: 3447, LEAVES: 877, RCARDS[0]: 24, RCARDS[1]: 24, LILY_PAD: 217, LILY_FLOWER: 396, PUDDLES[0]: 36, PUDDLES[1]: 36,
        DEBRIS[0]: 4, DEBRIS[1]: 4, DEBRIS[2]: 4, DEBRIS[3]: 4, DEBRIS[4]: 16, RR % 1: 224, RR % 2: 268, RR % 3: 294, RR % 4: 406, RR % 5: 286}
TRIS.update(dict(zip(PEBBLES, (2544, 1295, 1428, 531, 730, 547, 609))))
FADE = dict(roots=(2600, 3200), leaves=(2000, 2500), rcards=(2200, 2800), debris=(1200, 1500), rocks=(2400, 3000), lily=(1600, 2000),
            puddles=(1600, 2000), pebbles=(2000, 2500))
# budget (round 3 brief: <= 650 props, <= 550 k LOD0 tris, <= 30 particles)
ROOTS_MAX, LEAVES_MAX, RCARD_TREES, DEBRIS_CLUSTERS, ROCK_PROPS, LILY_PROPS, PUDDLE_MAX, PEBBLE_MAX, RIPPLE_MAX = 60, 100, 28, 26, 140, 110, 42, 34, 10
ROAD_PAD, FLAG_PAD = 40.0, 60.0
RAFT_MAX = dict(oxbow=8, plunge=6, paddy=12, moat=4)
STATS = {}
PLACED = []            # (kind, model, x, y, z, r): for later layers to space against (also W.detail_ground)


# ---------------------------------------------------------------- terrain mesh height
class Mesh:
    """the terrain mesh's own height (the vmap's quads fanned from their first corner: mv_overlay found that split exact against the
    gen-5 triangles) from a vmapgen.Terrain grid: W.T, else one built the way mv_terrain.build_terrain does"""
    def __init__(self, T=None):
        if T is None or not hasattr(T, 'grid'):
            import vmapgen as G
            import mv_terrain as TER
            T = G.Terrain(L.height, -L.TERRAIN_X, -L.TERRAIN_Y, L.TERRAIN_X, L.TERRAIN_Y, tile=512, res=TER.tile_res)
        self.T = T; self.cache = {}
        self.x0 = min(k[0] for k in T.tiles); self.y0 = min(k[1] for k in T.tiles)

    def z(self, x, y, mode='b'):
        """mode 'b': the vmap's split; 'hi' / 'lo': the higher / lower of both splits"""
        T = self.T
        x = np.atleast_1d(np.asarray(x, float)); y = np.atleast_1d(np.asarray(y, float)); out = L.height(x, y).astype(float)
        t_ = T.tile
        kx = np.floor((x - self.x0) / t_) * t_ + self.x0; ky = np.floor((y - self.y0) / t_) * t_ + self.y0
        for key in {(int(a), int(b)) for a, b in zip(kx.tolist(), ky.tolist())}:
            if key not in T.tiles: continue
            if key not in self.cache: self.cache[key] = T.grid(*key)
            X, Y, Z = self.cache[key]; r = T.tiles[key]; n = X.shape[0] - 1
            m = (kx == key[0]) & (ky == key[1])
            fx = (x[m] - key[0]) / r; fy = (y[m] - key[1]) / r
            i = np.clip(np.floor(fx).astype(int), 0, n - 1); j = np.clip(np.floor(fy).astype(int), 0, n - 1); u = fx - i; v = fy - j
            h00, h10, h01, h11 = Z[i, j], Z[i + 1, j], Z[i, j + 1], Z[i + 1, j + 1]
            a_ = np.where(u >= v, h00 + u * (h10 - h00) + v * (h11 - h10), h00 + v * (h01 - h00) + u * (h11 - h01))
            b_ = np.where(u + v <= 1, h00 + u * (h10 - h00) + v * (h01 - h00), h11 + (1 - u) * (h01 - h11) + (1 - v) * (h10 - h11))
            out[m] = b_ if mode == 'b' else np.maximum(a_, b_) if mode == 'hi' else np.minimum(a_, b_)
        return out


def normal(x, y, h=24.0):
    dzx = (L.height(np.array([x + h]), np.array([y])) - L.height(np.array([x - h]), np.array([y])))[0] / (2 * h)
    dzy = (L.height(np.array([x]), np.array([y + h])) - L.height(np.array([x]), np.array([y - h])))[0] / (2 * h)
    n = np.array([-dzx, -dzy, 1.0]); return n / np.linalg.norm(n)


def tilt(n, yaw):
    """(pitch, roll) that turn a model's +z onto the unit normal n at this yaw (Source angles: check_play.rot_matrix)"""
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    a = n[0] * c + n[1] * s; b = -n[0] * s + n[1] * c
    return math.degrees(math.atan2(a, n[2])), -math.degrees(math.asin(max(-1.0, min(1.0, b))))


def rot(ang):
    p, y, r = (math.radians(a) for a in ang)
    cp, sp, cy, sy, cr, sr = math.cos(p), math.sin(p), math.cos(y), math.sin(y), math.cos(r), math.sin(r)
    return np.array([[cp * cy, sp * sr * cy - cr * sy, sp * cr * cy + sr * sy], [cp * sy, sp * sr * sy + cr * cy, sp * cr * sy - sr * cy], [-sp, cp * sr, cp * cr]])


def fit_flat(M, model, x, y, yaw, sc, face_z, clear=(0.6, 2.2), n=None, k=5, q=None):
    """a flat model (its up face face_z over its origin) laid along the slope at (x, y): -> (z, pitch, roll) with that face clear[0] or
    more over the terrain mesh at every sample of its footprint and at most clear[1] over it anywhere (else None: the ground bends
    too much under it)"""
    lo, hi = EXTRA_BOUNDS.get(model) or S.STOCK[model]
    if n is None:                          # the plane that fits the terrain mesh under the footprint best (least squares)
        c_, s_ = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        u0 = np.linspace(lo[0], hi[0], k) * sc; v0 = np.linspace(lo[1], hi[1], k) * sc; U0, V0 = np.meshgrid(u0, v0)
        qx = x + c_ * U0.ravel() - s_ * V0.ravel(); qy = y + s_ * U0.ravel() + c_ * V0.ravel()
        A = np.stack([np.ones(qx.size), qx - x, qy - y], 1)
        cf = np.linalg.lstsq(A, M.z(qx, qy, 'hi'), rcond=None)[0]
        n = np.array([-cf[1], -cf[2], 1.0]); n /= np.linalg.norm(n)
    p, r = tilt(n, yaw)
    R = rot((p, yaw, r))
    u = np.linspace(lo[0], hi[0], k) * sc; v = np.linspace(lo[1], hi[1], k) * sc
    U, V = np.meshgrid(u, v); P = np.stack([U.ravel(), V.ravel(), np.full(U.size, face_z * sc)], 1) @ R.T
    gx = x + P[:, 0]; gy = y + P[:, 1]
    g = M.z(gx, gy, 'hi')
    dz = g - P[:, 2]                       # the origin z that puts this sample exactly on the mesh
    z = (float(dz.max()) if q is None else float(np.percentile(dz, q))) + clear[0]   # q: a percentile (soft litter may dip into the ground)
    if abs(z - float(L.height(np.array([x]), np.array([y]))[0])) > 5.0: return None    # the mesh and the layout disagree here (a hole, a cut): skip
    if float(z - dz.min()) > clear[1]: return None
    return z, p, r


# ---------------------------------------------------------------- back faces seen from walkable eyes (round 4, check_world 11)
# The debris cards and the leaf litter are single-sided and lie along the ground: a walkable eye below a card's plane (a card on a lip
# or a step's crest, seen from the foot) sees only its back, and the crumpled litter shows the backs of its tilted leaves from under
# about 9 deg over its plane. gen 7a: 19 debris cards and 17 litter piles were listed by check_world 11 (mv_open_edges.placement).
# Per model: the back-face area (u2 at scale 1) and the back-face share of the model's pixels from elevation BF_E (deg) over its own xy
# plane, worst azimuth of 24, measured with mv_open_edges' own GPU renderer (r4 scratch table.py). The check fails an instance seen from
# an eye where share >= 5 %, >= 20 px of its 128-px view and >= 12 px at 1080p (= area x scale^2 x (720 / d)^2): risk() predicts that
# from every terrain point within 1,500 u (an eye 64 u over it) that sees the piece over the terrain (2.5D), with margins.
BF_E = (-6, -5, -4, -3, -2, -1, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 18, 21, 25, 30)
_CARD = lambda a: (tuple(round(a * (6 - k) / 6.0 * 1.0, 1) for k in range(6)) + (0.0,) * 20, (1.0,) * 6 + (0.0,) * 20)
BF = {
    LEAVES: ((486.9, 410.2, 340.5, 285.7, 216.8, 148.0, 68.9, 99.4, 97.9, 85.3, 78.3, 68.1, 64.2, 46.2, 45.4, 41.5, 31.3, 29.0, 29.7, 25.1,
              21.9, 18.0, 14.1, 12.5, 9.4, 3.9),
             (0.955, 0.946, 0.899, 0.857, 0.863, 0.778, 0.575, 0.555, 0.406, 0.277, 0.216, 0.173, 0.145, 0.093, 0.082, 0.065, 0.046, 0.039,
              0.035, 0.028, 0.023, 0.017, 0.011, 0.009, 0.006, 0.002)),
    DEBRIS[0]: _CARD(56.6), DEBRIS[1]: _CARD(19.0), DEBRIS[2]: _CARD(19.6), DEBRIS[3]: _CARD(8.7),
    # the surface roots: under 3.3 % back faces from any side on their own, but sunk 2 u into a slope and seen from below its plane
    # over a crest, the terrain hides the rest and the open root ends make the share (gen-7a harness: one at (-509, -2913), 12 %, from
    # 197 u downhill). Read as a card: no eye below the cluster's plane (33 u2 = its back area from 6 deg under)
    ROOT_CLUSTER: _CARD(33.3),
}
BF_NEAR, BF_EYE, BF_CELL = 1500.0, 64.0, 32.0
BF_SHOW, BF_PX, BF_REAL = 0.05 * 0.6, 20.0 * 0.5, 12.0 * 0.5        # the check's thresholds with margins (its eyes are random picks)


class HRaster:
    """L.height on a 32-u grid over the ring (bilinear), with the cells an eye can stand on (not steep, not deep water, in the ring)"""
    def __init__(self):
        x0, x1, y0, y1 = -L.TERRAIN_X, L.TERRAIN_X, -L.TERRAIN_Y, L.TERRAIN_Y
        self.x0, self.y0, c = x0, y0, BF_CELL
        xs = np.arange(x0, x1 + 1, c); ys = np.arange(y0, y1 + 1, c)
        X, Y = np.meshgrid(xs, ys, indexing='ij')
        inside = np.ones(X.shape, bool)
        if getattr(L, 'RING', None) is not None and hasattr(L, 'ring_dist'): inside = L.ring_dist(X.ravel(), Y.ravel()).reshape(X.shape) < 40.0
        H = np.full(X.shape, -1e4)
        H[inside] = L.height(X[inside], Y[inside])
        self.H = H; self.X = X; self.Y = Y
        gx, gy = np.gradient(np.where(inside, H, 0.0), c)
        sl = np.degrees(np.arctan(np.hypot(gx, gy)))
        self.eye = inside & (sl < 45.0)                # (the check walks the river bed too: gen 7a's eyes at z -83)

    def z(self, x, y):
        fx = (np.asarray(x, float) - self.x0) / BF_CELL; fy = (np.asarray(y, float) - self.y0) / BF_CELL
        i = np.clip(np.floor(fx).astype(int), 0, self.H.shape[0] - 2); j = np.clip(np.floor(fy).astype(int), 0, self.H.shape[1] - 2)
        u = np.clip(fx - i, 0, 1); v = np.clip(fy - j, 0, 1); H = self.H
        return (H[i, j] * (1 - u) * (1 - v) + H[i + 1, j] * u * (1 - v) + H[i, j + 1] * (1 - u) * v + H[i + 1, j + 1] * u * v)

    def risk(self, model, x, y, z, ang, sc):
        """number of terrain eyes within BF_NEAR that would see this piece's back faces over the check's thresholds (0 = safe)"""
        tab = BF.get(model)
        if tab is None: return 0
        lo, hi = EXTRA_BOUNDS.get(model) or S.STOCK[model]
        R = rot(ang); nrm = R[:, 2]
        c = np.array([x, y, z]) + R @ (np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2]) * sc)
        rad = 0.5 * math.sqrt(sum((hi[k] - lo[k]) ** 2 for k in range(3))) * sc
        c_ = BF_CELL; r_ = int(BF_NEAR / c_) + 1
        i0 = int((x - self.x0) / c_); j0 = int((y - self.y0) / c_)
        si = slice(max(i0 - r_, 0), i0 + r_ + 1); sj = slice(max(j0 - r_, 0), j0 + r_ + 1)
        ok = self.eye[si, sj]
        P = np.stack([self.X[si, sj][ok], self.Y[si, sj][ok], self.H[si, sj][ok] + BF_EYE], 1)
        if not len(P): return 0
        D = P - c; d = np.linalg.norm(D, axis=1)
        m = (d > rad + 8.0) & (d < BF_NEAR); P, D, d = P[m], D[m], d[m]
        e = np.degrees(np.arcsin(np.clip(D @ nrm / d, -1, 1)))
        ab = np.interp(e, BF_E, tab[0]) * sc * sc; sh = np.interp(e, BF_E, tab[1])
        ppu = (128.0 / 1.1) / (2.0 * max(rad, 4.0))
        m = (sh >= BF_SHOW) & (ab * ppu * ppu >= BF_PX) & (ab * (720.0 / d) ** 2 >= BF_REAL)
        if not m.any(): return 0
        P, d = P[m], d[m]; o_ = np.argsort(d); P, d = P[o_], d[o_]
        # 2.5D sight over the terrain, the piece's own footprint (rad + 24 u round it) left out: the line from the eye to its centre.
        # Nearest eyes first, in chunks: the first eye that sees it settles it
        t = np.linspace(0.0, 1.0, 64)[None, :]
        for k in range(0, len(P), 512):
            Pk, dk = P[k:k + 512], d[k:k + 512]
            keep = (1.0 - t) * dk[:, None] > rad + 24.0
            Q = Pk[:, None, :] + t[..., None] * (c[None, None, :] - Pk[:, None, :])
            hz = self.z(Q[..., 0], Q[..., 1])
            seen = int((~((hz > Q[..., 2] + 1.0) & keep).any(1)).sum())
            if seen: return seen
        return 0


# ---------------------------------------------------------------- keep-outs
class Keep:
    def __init__(self, W):
        self.W = W
        sites = getattr(W, 'sites', {}) or {}
        self.inter = [tuple(t) for t in sites.get('interiors', [])]
        self.surf = [tuple(s) for s in sites.get('surfaces', [])]
        self.mounts = []
        for m in sites.get('mounts', []) or []:
            try:
                p_ = m['pos'] if isinstance(m, dict) else m
                self.mounts.append((float(p_[0]), float(p_[1])))
            except Exception: pass
        self.portals = list(getattr(L, 'TUNNEL_PORTALS', []))

    def ok(self, x, y, r, roads=True, water=False):
        """True when a footprint of radius r at (x, y) keeps out of every play space (see the module text)"""
        X = np.atleast_1d(np.asarray(x, float)); Y = np.atleast_1d(np.asarray(y, float)); ok = np.ones(X.shape, bool)
        if roads:
            for hw, pts in L.ROADS:
                d, _ = L.seg_dist(X, Y, pts); ok &= d > hw + ROAD_PAD + r
        for _, _, (fx, fy) in L.FLAGS: ok &= np.hypot(X - fx, Y - fy) > L.FLAG_R + FLAG_PAD + r
        ok &= np.hypot(X - L.CT_BASE[0], Y - L.CT_BASE[1]) > max(L.firebase().get('wire_r', 1090.0), 1200.0) + 150.0 + r
        ok &= np.hypot(X - L.T_BASE[0], Y - L.T_BASE[1]) > 1250.0 + r
        for (px, py) in self.portals: ok &= np.hypot(X - px, Y - py) > 220.0 + r
        for (px, py) in self.mounts: ok &= np.hypot(X - px, Y - py) > 130.0 + r
        for t in self.inter: ok &= np.hypot(X - t[0], Y - t[1]) > t[2] + 12.0 + r
        for (x0, y0, x1, y1, z) in self.surf:
            ok &= ~((X > x0 - r - 20) & (X < x1 + r + 20) & (Y > y0 - r - 20) & (Y < y1 + r + 20))
        # the bridge (deck + ramps) and 150 u round it
        bx, by = L.BRIDGE_X, L.BRIDGE_Y; hl = L.BRIDGE_LEN / 2 + L.BRIDGE_RAMP
        dx = np.maximum(np.abs(X - bx) - 130.0, 0.0); dy = np.maximum(np.abs(Y - by) - hl, 0.0)
        ok &= np.hypot(dx, dy) > 150.0 + r
        # fords (both banks and the crossing)
        wd = L.water_dist(X, Y)
        for (fx, hl_) in L.FORDS: ok &= ~((np.abs(X - fx) < hl_ + 60.0 + r) & (wd < L.BANK_W + 120.0))
        # the temple court (flag D's floor) and its stairs
        tb = L.TEMPLE_FLAG_BOX
        ok &= ~((X > tb[0] - 40 - r) & (X < tb[2] + 40 + r) & (Y > tb[1] - 40 - r) & (Y < tb[3] + 40 + r))
        if not water: ok &= ~L.in_paddies(X, Y)
        if getattr(L, 'RING', None) is not None and not water: ok &= L.ring_dist(X, Y) < -(60.0 + r) if hasattr(L, 'ring_dist') else ok
        return ok if np.ndim(x) else bool(ok[0])


# ---------------------------------------------------------------- what is already there
def _kv(e):
    p = e.attr('entity_properties')[2]
    return {a[0]: a[2] for a in p.attrs}


def scan(W):
    """every prop_static placed so far: dict(model (stock name for our banyan copies), o, yaw, s, solid, r, kind)"""
    import vmaplib
    try:
        import lod_banyan
        canon = {lod_banyan.our_model(sm): sm for sm in lod_banyan.stock_models()}
        canon.update({v: k for k, v in getattr(W, 'lod_swap', {}).items()})
    except Exception:
        canon = {}
    out = []
    for e in vmaplib.new_children:
        if getattr(e, 'type', None) != 'CMapEntity': continue
        kv = _kv(e)
        if kv.get('classname') not in ('prop_static', 'prop_dynamic'): continue
        m = kv.get('model', '')
        if not m.endswith('.vmdl'): continue
        m = canon.get(m, m)
        o = tuple(e.attr('origin')[2]); a = tuple(e.attr('angles')[2]); s = tuple(e.attr('scales')[2])
        try: lo, hi = W.B(m)
        except Exception: lo, hi = (-12, -12, 0), (12, 12, 24)
        r = 0.5 * math.hypot((hi[0] - lo[0]) * s[0], (hi[1] - lo[1]) * s[1])
        sm = m.lower()
        kind = ('tree' if any(k in sm for k in ('banyan', 'rubber_tree', 'dead_tree', 'palm', 'rs_jungle_tree', 'mangrove')) and '_roots' not in sm
                else 'rock' if any(k in sm for k in ('rock', 'stone', 'rubble', 'collapsed', 'debris', 'boulder', 'lintel', 'fallen_blocks'))
                else 'root' if 'root' in sm or 'vine' in sm or 'ivy' in sm
                else 'solid' if kv.get('solid', '6') != '0'
                else 'plant')
        out.append(dict(model=m, o=o, yaw=a[1], s=s, solid=kv.get('solid', '6') != '0', r=r, kind=kind, z_hi=o[2] + hi[2] * s[2]))
    return out


class Grid:
    def __init__(self, items, cell=256.0):
        self.cell = cell; self.g = {}
        for it in items: self.add(it)

    def add(self, it):
        self.g.setdefault((int(it['o'][0] // self.cell), int(it['o'][1] // self.cell)), []).append(it)

    def near(self, x, y, r):
        k = int(math.ceil((r + 300.0) / self.cell))
        i0, j0 = int(x // self.cell), int(y // self.cell)
        for i in range(i0 - k, i0 + k + 1):
            for j in range(j0 - k, j0 + k + 1):
                for it in self.g.get((i, j), ()):
                    if math.hypot(it['o'][0] - x, it['o'][1] - y) < r + it['r']: yield it


# ---------------------------------------------------------------- stone distance (mv_overlay's ground strips lie within 46 u of it)
class StoneDist:
    def __init__(self, W):
        st = getattr(W, 'stone', None); self.ok = st is not None and getattr(st, 'n', 0) > 0
        if not self.ok: return
        import mv_placecheck as PCK
        from scipy import ndimage
        self.PCK = PCK; self.st = st
        I, J = np.nonzero(st.zt > -1e8)
        X = PCK.GX0 + (I + 0.5) * PCK.CELL; Y = PCK.GY0 + (J + 0.5) * PCK.CELL
        g = L.height(X, Y)
        stand = (st.zt[I, J] > g + 14.0) & (st.zb[I, J] < g + 30.0)       # stone standing on / out of the ground here
        M = np.zeros(st.zt.shape, bool); M[I[stand], J[stand]] = True
        self.any = np.zeros(st.zt.shape, bool); self.any[I, J] = True
        self.d = ndimage.distance_transform_edt(~M) * PCK.CELL
        self.da = ndimage.distance_transform_edt(~self.any) * PCK.CELL

    def ij(self, x, y):
        P = self.PCK
        i = np.clip(((np.asarray(x, float) - P.GX0) / P.CELL).astype(int), 0, P.GNX - 1); j = np.clip(((np.asarray(y, float) - P.GY0) / P.CELL).astype(int), 0, P.GNY - 1)
        return i, j

    def dist(self, x, y, any_stone=True):
        """distance to the nearest stone cell (any stone mesh over the ground when any_stone, else stone standing on the ground)"""
        if not self.ok: return np.full(np.shape(x), 1e9)
        i, j = self.ij(x, y)
        return (self.da if any_stone else self.d)[i, j]


# ---------------------------------------------------------------- placing
class Ctx:
    def __init__(self, W, seed):
        self.W = W; self.rng = np.random.RandomState(seed); self.lit_defer = []
        self.M = Mesh(getattr(W, 'T', None)); self.K = Keep(W)
        self.items = scan(W); self.G = Grid(self.items); self.SD = StoneDist(W)
        self.mine = Grid([])
        # (round 4) the back-face predictor for the flat single-sided pieces, and mv_litter's patches (W.litter_patches: x, y, half size,
        # material, source, layer; a square of that half size, any yaw): the debris cards keep off them (gen 7a, check_world 15: a card
        # coplanar with a dirt patch over 397 u2 at (-279, -1035))
        self.HR = HRaster() if (KIND_ON['debris'] or KIND_ON['leaves'] or KIND_ON['roots']) else None
        self.LP = Grid([dict(o=(float(p[0]), float(p[1]), 0.0), r=float(p[2]) * 1.42) for p in (getattr(W, 'litter_patches', None) or [])], cell=128.0)
        self.n = {k: 0 for k in KINDS}; self.tris = {k: 0 for k in KINDS}; self.skip = {}
        self.parts = 0

    def miss(self, why): self.skip[why] = self.skip.get(why, 0) + 1

    def clear_of(self, x, y, r, kinds=('rock', 'root', 'solid', 'tree'), mine=True, tree_pad=0.0, mine_skip=()):
        for it in self.G.near(x, y, r):
            if it['kind'] in kinds:
                rr = it['r'] if it['kind'] != 'tree' else _trunk_r(it) + tree_pad
                if math.hypot(it['o'][0] - x, it['o'][1] - y) < r + rr: return False
        if mine:
            for it in self.mine.near(x, y, r):
                if it['kind'][5:] in mine_skip: continue
                if math.hypot(it['o'][0] - x, it['o'][1] - y) < r + it['r']: return False
        return True

    def on_litter(self, x, y, r):
        return any(True for _ in self.LP.near(x, y, r))

    def backs_seen(self, model, x, y, z, ang, sc):
        return self.HR is not None and self.HR.risk(model, x, y, z, ang, sc) > 0

    def stone_free(self, x, y, r, z):
        st = getattr(self.W, 'stone', None)
        return st is None or not st.hit(x, y, r, z - 40.0, z + 300.0, margin=6.0)

    def put(self, kind, model, x, y, z, yaw, pitch=0.0, roll=0.0, scale=1.0, tag=None, color=None, ring_ok=False, r=None, defer=None):
        f0, f1 = FADE[kind]
        kw = dict(fademindist='%d' % f0, fademaxdist='%d' % f1, disableshadows='1')
        if ring_ok: kw['ring_ok'] = True
        e = self.W.prop(None, float(x), float(y), float(z), float(yaw), pitch=float(pitch), roll=float(roll), scale=float(scale), stock=model, solid='0',
                        reg=False, tag=tag, **kw)
        if e is None:
            self.miss(kind + ' refused by World.prop'); return None
        if color is not None:
            for a in e.attr('entity_properties')[2].attrs:
                if a[0] == 'rendercolor': a[2] = color
        # physicsType: a prop_static of a model with no physics mesh has none; solid 0 makes every stock model non-solid. Nothing to add.
        lo, hi = EXTRA_BOUNDS.get(model) or S.STOCK.get(model, ((-12, -12, 0), (12, 12, 24)))
        rr = r if r is not None else 0.5 * math.hypot(hi[0] - lo[0], hi[1] - lo[1]) * scale
        it = dict(model=model, o=(x, y, z), r=rr, kind='mine:' + kind, ang=(float(pitch), float(yaw), float(roll)), sc=float(scale))   # (gen 10) ang / sc: LIT_PLANE
        if defer is None: self.mine.add(it)
        else: defer.append(it)          # (round 6B) registered later (the on-litter debris: the debris sites after it are tried as before)
        PLACED.append((kind, model, round(float(x), 1), round(float(y), 1), round(float(z), 1), round(rr, 1)))
        self.n[kind] += 1; self.tris[kind] += TRIS.get(model, 0)
        return e


def _trunk_r(it):
    m = it['model']
    tr = S.TRUNK.get(m)
    if tr is None: tr = S.TRUNK_MV.get(m.split('/')[-1][:-5], 12.0)
    return tr * it['s'][0]


def _play_d(X, Y):
    """distance to the nearest flag point and the nearest road (centre line) -> (flag d, road d)"""
    X = np.atleast_1d(np.asarray(X, float)); Y = np.atleast_1d(np.asarray(Y, float))
    fd = np.min([np.hypot(X - c[0], Y - c[1]) for _, _, c in L.FLAGS], axis=0)
    rd = np.min([L.seg_dist(X, Y, pts)[0] - hw for hw, pts in L.ROADS], axis=0)
    return fd, rd


def _water_z(x, y):
    """the water sheet's z over (x, y) by the layout (river / marsh / oxbow: WATER_Z; above the fall: UPPER_WATER_Z), else None"""
    if x < L.FALL_X: return L.UPPER_WATER_Z
    return L.WATER_Z


# ---------------------------------------------------------------- A / B: trees
def trees(C):
    big, small = [], []
    for it in C.items:
        m = it['model']
        if it['kind'] != 'tree': continue
        if 'banyan_medium' in m or 'banyan_large' in m or 'rubber_tree' in m: big.append(it)
        elif 'banyan_small' in m: small.append(it)
    return big, small


def roots_and_leaves(C):
    big, small = trees(C)
    if not big and not small: return
    X = np.array([t['o'][0] for t in big]); Y = np.array([t['o'][1] for t in big])
    fd, rd = _play_d(X, Y) if len(big) else (np.zeros(0), np.zeros(0))
    order = np.argsort(np.minimum(fd, rd + 1200.0)) if len(big) else []
    rng = C.rng
    nroot = nleaf = 0
    for k in order:
        t = big[k]; x, y, z0 = t['o']
        near_flag = fd[k] < 2500.0; near_play = near_flag or rd[k] < 700.0
        if not near_play: continue
        tr = _trunk_r(t); g = float(C.M.z([x], [y])[0]); n = normal(x, y)
        slope = math.degrees(math.acos(n[2]))
        if g < L.WATER_Z + 8.0: C.miss('tree in water'); continue
        # roots round the trunk (banyans only: the rubber tree's hull is a solid box round its trunk)
        if KIND_ON['roots'] and nroot < ROOTS_MAX and 'banyan' in t['model'] and slope < 24.0:
            sc = float(np.clip((2.0 * tr + 80.0) / 125.0, 1.0, 2.2)) * rng.uniform(0.95, 1.1)
            R_ = 64.0 * sc
            has_roots = any(it['kind'] == 'root' and math.hypot(it['o'][0] - x, it['o'][1] - y) < 150.0 for it in C.G.near(x, y, 150.0))
            if has_roots: C.miss('roots: tree has roots already')
            elif not C.K.ok(x, y, R_): C.miss('roots: keep-out')
            elif not C.clear_of(x, y, R_, kinds=('rock', 'solid'), mine=True): C.miss('roots: something in the way')
            elif not C.stone_free(x, y, R_ * 0.8, g): C.miss('roots: stone')
            else:
                yaw = rng.uniform(0, 360); p, r = tilt(n, yaw)
                if C.backs_seen(ROOT_CLUSTER, x, y, g - 2.0 * sc, (p, yaw, r), sc): C.miss('roots: seen from below its plane')
                elif C.put('roots', ROOT_CLUSTER, x, y, g - 2.0 * sc, yaw, p, r, sc, color='%d %d %d' % (120 + rng.randint(-8, 9), 105 + rng.randint(-6, 7), 85 + rng.randint(-6, 7)), r=R_ * 0.9):
                    nroot += 1
        # leaf litter beside the trunk, downhill
        if KIND_ON['leaves'] and nleaf < LEAVES_MAX and near_flag:
            dh = math.atan2(-n[1], -n[0]) if math.hypot(n[0], n[1]) > 0.02 else rng.uniform(0, 2 * math.pi)
            placed = False
            for tries in range(8):
                a = math.atan2(-n[1], -n[0]) if tries == 0 and math.hypot(n[0], n[1]) > 0.02 else rng.uniform(0, 2 * math.pi)
                a = (a if tries == 0 else a) + rng.uniform(-0.6, 0.6)
                off = tr + rng.uniform(40.0, 130.0) * (1.0 if tries < 3 else 0.7)
                lx, ly = x + off * math.cos(a), y + off * math.sin(a)
                sc = rng.uniform(0.6, 1.0) if tries < 3 else rng.uniform(0.5, 0.7); R_ = 80.0 * sc
                if not C.K.ok(lx, ly, R_ * 0.8): C.miss('leaves: keep-out'); continue
                gl = float(C.M.z([lx], [ly])[0])
                if gl < L.WATER_Z + 8.0 or L.water_dist(lx, ly) < L.RIVER_HW + 30.0: C.miss('leaves: wet'); continue
                if C.SD.ok and float(C.SD.dist(lx, ly)) < R_ + 50.0: C.miss('leaves: near stone (overlay strips)'); continue
                if not C.clear_of(lx, ly, R_ * 0.6, kinds=('rock', 'solid'), mine=True, mine_skip=('roots',)): C.miss('leaves: something in the way'); continue
                yaw = rng.uniform(0, 360)
                f = fit_flat(C.M, LEAVES, lx, ly, yaw, sc, 0.6, clear=(0.2, 4.0), q=70)
                if f is None: C.miss('leaves: ground bends'); continue
                # (round 4: the crumpled litter shows the backs of its leaves from under ~9 deg over its plane; gen 7a: 17 of 100 listed by
                # check_world 11 and the predictor finds 98 at risk. Sinking it does not help: the backs are on the crests. Only spots no
                # walkable eye sees at a low angle keep one; mv_litter's tree patches carry the litter under the trees)
                if C.backs_seen(LEAVES, lx, ly, f[0], (f[1], yaw, f[2]), sc): C.miss('leaves: backs seen from a walkable eye'); continue
                if C.put('leaves', LEAVES, lx, ly, f[0], yaw, f[1], f[2], sc, r=R_ * 0.8): nleaf += 1; placed = True; break
    # small banyans: root cards radiating from the trunk
    if KIND_ON['rcards'] and small:
        X = np.array([t['o'][0] for t in small]); Y = np.array([t['o'][1] for t in small])
        fd, rd = _play_d(X, Y)
        order = np.argsort(np.minimum(fd, rd + 900.0))
        ntree = 0
        for k in order:
            if ntree >= RCARD_TREES: break
            if not (fd[k] < 2200.0 or rd[k] < 450.0): continue
            t = small[k]; x, y, _ = t['o']; tr = _trunk_r(t)
            g = float(C.M.z([x], [y])[0])
            if g < L.WATER_Z + 8.0: continue
            if not C.K.ok(x, y, tr + 70.0): C.miss('rcards: keep-out'); continue
            if any(it['kind'] == 'root' for it in C.G.near(x, y, 140.0)): C.miss('rcards: roots there already'); continue
            if not C.clear_of(x, y, tr + 60.0, kinds=('rock', 'solid'), mine=True): C.miss('rcards: something in the way'); continue
            if not C.stone_free(x, y, tr + 50.0, g): C.miss('rcards: stone'); continue
            m_ = int(rng.randint(2, 4)); a0 = rng.uniform(0, 360); ok_ = 0
            for q in range(m_):
                a = a0 + q * 360.0 / m_ + rng.uniform(-25, 25)
                model = RCARDS[int(rng.randint(0, 2))]
                ok_ += bool(root_card(C, model, x, y, tr, a, rng))
            if ok_: ntree += 1


def root_card(C, model, x, y, tr, a, rng):
    """one hr_aztec_roots_edge card running from the trunk down into the ground along direction a: the card's long axis (x) radial,
    pitched so its inner end is 22-34 u up the trunk and its outer end 6 u in the ground"""
    lo, hi = S.STOCK[model]
    sc = rng.uniform(0.75, 1.0)
    half = 0.5 * (hi[0] - lo[0]) * sc
    ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
    # the card's centre half its length out from the trunk surface; the root tilts down outward
    cx, cy = x + (tr * 0.75 + half * 0.85) * ca, y + (tr * 0.75 + half * 0.85) * sa
    gi = float(C.M.z([x + tr * ca], [y + tr * sa])[0]); go = float(C.M.z([x + (tr + 2 * half) * ca], [y + (tr + 2 * half) * sa])[0])
    zi = gi + rng.uniform(22.0, 34.0); zo = go - 6.0
    pitch = math.degrees(math.atan2(zi - zo, 2 * half * 0.85))      # yaw a + 180: +x points at the trunk, so a positive pitch lifts... down
    yaw = a + 180.0
    # with yaw = a + 180 the model's +x points at the trunk; pitch > 0 tips +x down, so the trunk end must go UP: negative pitch
    z = 0.5 * (zi + zo) - (hi[2] + lo[2]) * 0.5 * sc * 0.0
    roll = rng.uniform(-12.0, 12.0)
    return C.put('rcards', model, cx, cy, z, yaw, -pitch, roll, sc, tag='tree', color='%d %d %d' % (200 + rng.randint(-10, 11), 190 + rng.randint(-10, 11), 175), r=half)


# ---------------------------------------------------------------- A: wall-foot litter
def debris(C):
    if not C.SD.ok: C.miss('debris: no stone mask'); return
    rng = C.rng
    d = C.SD.d; P = C.SD.PCK
    I, J = np.nonzero((d >= 60.0) & (d <= 104.0))
    if not len(I): return
    sel = rng.permutation(len(I))[:60000]; I, J = I[sel], J[sel]
    X = P.GX0 + (I + 0.5) * P.CELL; Y = P.GY0 + (J + 0.5) * P.CELL
    ok = C.K.ok(X, Y, 40.0) & (C.SD.dist(X, Y, True) >= 56.0)
    X, Y = X[ok], Y[ok]
    if not len(X): return
    fd, rd = _play_d(X, Y)
    pr = np.minimum(fd, rd + 600.0) + rng.uniform(0, 900.0, len(X))
    order = np.argsort(pr)
    taken = []
    seen_cells = set()            # (round 4) 96-u cells round a site passed over for being seen from below: its neighbours are the same lip
    ncl = 0
    # (round 4) the ground height and slope of the candidates in priority order, 1,500 at a time (vectorised: one point at a time,
    # L.slope / the mesh height cost 0.1 s a call, about three minutes over the sites the back-face test now passes over)
    GS = {}
    for n_, k in enumerate(order):
        if ncl >= DEBRIS_CLUSTERS: break
        x, y = float(X[k]), float(Y[k])
        if any(math.hypot(x - a, y - b) < 420.0 for a, b in taken): continue
        if (int(x // 96.0), int(y // 96.0)) in seen_cells: continue
        if n_ // 1500 not in GS:
            ks = order[(n_ // 1500) * 1500:(n_ // 1500 + 1) * 1500]
            GS[n_ // 1500] = (C.M.z(X[ks], Y[ks]), L.slope(X[ks], Y[ks]))
        g = float(GS[n_ // 1500][0][n_ % 1500]); sl_ = float(GS[n_ // 1500][1][n_ % 1500])
        if g < L.WATER_Z + 8.0 or sl_ > 20.0: continue
        if not C.clear_of(x, y, 50.0, kinds=('rock', 'solid', 'root'), mine=True): continue
        # (round 4) a site whose middle card would show its back is passed over whole (the per-card test below is the real one; this
        # saves ~2 minutes of per-card tries on lips and crests)
        f0 = fit_flat(C.M, DEBRIS[0], x, y, 0.0, 1.2, 0.2, clear=(0.65, 6.0), k=3)
        if f0 is not None and C.backs_seen(DEBRIS[0], x, y, f0[0], (f0[1], 0.0, f0[2]), 1.2):
            C.miss('debris: site seen from below'); i_, j_ = int(x // 96.0), int(y // 96.0)
            seen_cells.update((i_ + a, j_ + b) for a in (-1, 0, 1) for b in (-1, 0, 1)); continue
        nc = 0; nl = 0
        for q in range(int(rng.randint(3, 7))):
            a = rng.uniform(0, 2 * math.pi); rr = rng.uniform(0, 55.0)
            px, py = x + rr * math.cos(a), y + rr * math.sin(a)
            if float(C.SD.dist(px, py, True)) < 52.0 or not C.K.ok(px, py, 20.0): continue
            # (round 4) not 005: its own cards overlap coplanar inside the model (check_world 15 "inside our own models", 69 u2 x22 in
            # gen 7a; a stock model, nothing to rebuild) and it stands 1.2 u: the same draw shares go to 001-004
            model = DEBRIS[int(rng.choice(5, p=[0.4, 0.2, 0.27, 0.13, 0.0]))]; yaw = rng.uniform(0, 360); sc = rng.uniform(0.9, 1.5)
            lo, hi = EXTRA_BOUNDS[model]
            if C.on_litter(px, py, 0.5 * math.hypot(hi[0] - lo[0], hi[1] - lo[1]) * sc + 4.0):
                if not DEBRIS_LITTER: C.miss('debris: on a litter patch'); continue
                if _debris_on_litter(C, model, px, py, yaw, sc, lo, hi, nl): nl += 1
                continue
            # (review r3d: two cards of one cluster fitted to the same plane overlapped coplanar, 786 u2 in mv_placecheck 15: each card of a
            # cluster lies 0.6 u over the one before, more than ZF_D apart; a 6-card cluster's top card stays under 5.4 u, check_play 6 allows 6)
            f = fit_flat(C.M, model, px, py, yaw, sc, lo[2], clear=(0.65 + 0.6 * nc, 2.4 + 0.6 * nc), k=3)       # the LOWEST card face (005 has faces 0.2-1.2)
            if f is None: continue
            # (round 4: a card on a lip or a step's crest showed its back to the eyes below it; gen 7a: 19 listed by check_world 11)
            if C.backs_seen(model, px, py, f[0], (f[1], yaw, f[2]), sc): C.miss('debris: back seen from a walkable eye'); continue
            col = '%d %d %d' % (150 + rng.randint(-14, 15), 130 + rng.randint(-12, 13), 95 + rng.randint(-10, 11))
            if C.put('debris', model, px, py, f[0], yaw, f[1], f[2], sc, color=col, tag='rock'): nc += 1     # tag: check_play's buried test reads a 0.1-u card on a slope as sunk
        if nc: ncl += 1; taken.append((x, y))      # (on-litter cards alone do not take a cluster: the sites after it stay as they were)
    STATS['debris_clusters'] = ncl
    for it in C.lit_defer: C.mine.add(it)        # (round 6B) the on-litter cards: in the way of the layers placed after the debris
    del C.lit_defer[:]


LIT_PLANE = os.environ.get('MV_DG_LIT_PLANE', '1') != '0'      # (gen 10) on-litter cards clear the cards they overlap face to face


def _card_face(it, x, y):
    """(gen 10) the height of a placed card's lowest face plane over (x, y) (arrays), nan where (x, y) falls outside the card's
    rectangle; None for an item without its angles (older items) or bounds"""
    if 'ang' not in it or it['model'] not in EXTRA_BOUNDS: return None
    lo, hi = EXTRA_BOUNDS[it['model']]; s = it['sc']; R = rot(it['ang'])
    c0 = np.asarray(it['o'], float) + R @ np.array([0.0, 0.0, lo[2] * s]); n = R[:, 2]
    if abs(n[2]) < 0.3: return None
    z = c0[2] - (n[0] * (x - c0[0]) + n[1] * (y - c0[1])) / n[2]
    d = np.stack([x - c0[0], y - c0[1], z - c0[2]], 1) @ R          # local (u, v, w): w is 0 on the plane
    inside = (d[:, 0] >= lo[0] * s) & (d[:, 0] <= hi[0] * s) & (d[:, 1] >= lo[1] * s) & (d[:, 1] <= hi[1] * s)
    return np.where(inside, z, np.nan)


def _debris_on_litter(C, model, px, py, yaw, sc, lo, hi, nl, kind='debris', defer=True):
    """(round 6B) one debris card on mv_litter's surface: the ground-fitted card raised until its lowest face clears the litter under its
    footprint by LIT_CLR (+ LIT_STEP per earlier on-litter card of the cluster: no two coplanar), at most LIT_FLOAT over the terrain mesh,
    its back not seen from a walkable eye -> placed?"""
    try:
        import mv_litter as ML_
    except ImportError:
        C.miss('debris: on a litter patch'); return False
    f = fit_flat(C.M, model, px, py, yaw, sc, lo[2], clear=(0.65, 2.4), k=3)
    if f is None: C.miss('debris litter: ground bends'); return False
    z, p_, r_ = f
    R = rot((p_, yaw, r_))
    u = np.linspace(lo[0], hi[0], 4) * sc; v = np.linspace(lo[1], hi[1], 4) * sc; U, V = np.meshgrid(u, v)
    P = np.stack([U.ravel(), V.ravel(), np.full(U.size, lo[2] * sc)], 1) @ R.T
    gx = px + P[:, 0]; gy = py + P[:, 1]
    lz = ML_.surface_z(gx, gy)
    if not np.isfinite(lz).any(): C.miss('debris litter: no litter under it'); return False
    need = float(np.max(np.where(np.isfinite(lz), lz - P[:, 2], -np.inf))) + LIT_CLR + LIT_STEP * nl
    z = max(z, need)
    rr = 0.5 * math.hypot(hi[0] - lo[0], hi[1] - lo[1]) * sc
    near = [it for it in list(C.mine.near(px, py, rr)) + C.lit_defer if it['kind'] in ('mine:debris', 'mine:litleaf') and math.hypot(it['o'][0] - px, it['o'][1] - py) < rr + it['r']]
    if LIT_PLANE:
        # (gen 10, gen 9 check_world 15: ch2_detail_debris_leaves_003 on _002 / _001 at (-1287, -1707), 112-119 u2 coplanar) the step
        # below compared ORIGIN heights only: two cards 0.6 u apart at their origins but tilted 4-5 deg the other way cross each other a
        # few dozen u out. Now each card it overlaps is tested face to face: this card's lowest face over a 7 x 7 grid, against the
        # other card's lowest face plane where the grid falls inside that card's rectangle; lifted until it clears it by LIT_STEP
        # everywhere there (then the LIT_FLOAT / overhang / back-face tests below decide as before). MV_DG_LIT_PLANE=0: the origin test
        uq = np.linspace(lo[0], hi[0], 7) * sc; vq = np.linspace(lo[1], hi[1], 7) * sc; Uq, Vq = np.meshgrid(uq, vq)
        Pq = np.stack([Uq.ravel(), Vq.ravel(), np.full(Uq.size, lo[2] * sc)], 1) @ R.T
        qx_ = px + Pq[:, 0]; qy_ = py + Pq[:, 1]
        for _ in range(len(near) + 1):
            need_ = None
            for it in near:
                h_ = _card_face(it, qx_, qy_)
                if h_ is None: continue
                d_ = z + Pq[:, 2] - h_; m_ = np.isfinite(d_)
                if not m_.any() or float(d_[m_].min()) >= LIT_STEP - 1e-3: continue
                need_ = max(need_ if need_ is not None else -1e18, z + LIT_STEP - float(d_[m_].min()))
            if need_ is None: break
            z = need_
    else:
        for _ in range(len(near)):                   # over any card it overlaps (placed or on-litter): LIT_STEP apart, never coplanar
            hit = [it['o'][2] for it in near if abs(it['o'][2] - z) < LIT_STEP]
            if not hit: break
            z = max(hit) + LIT_STEP
    fl = z + P[:, 2] - C.M.z(gx, gy, 'hi')
    if float(fl.max()) > LIT_FLOAT: C.miss('debris litter: would float'); return False
    if (~np.isfinite(lz)).any() and float(fl[~np.isfinite(lz)].max()) > LIT_OVER: C.miss('debris litter: overhangs the patch edge'); return False
    if C.backs_seen(model, px, py, z, (p_, yaw, r_), sc): C.miss('debris: back seen from a walkable eye'); return False
    rs = np.random.RandomState(zlib.crc32(('dl %.0f %.0f' % (px, py)).encode()) & 0x7fffffff)
    col = '%d %d %d' % (150 + rs.randint(-14, 15), 130 + rs.randint(-12, 13), 95 + rs.randint(-10, 11))
    if C.put(kind, model, px, py, z, yaw, p_, r_, sc, color=col, tag='rock', defer=C.lit_defer if defer else None):
        STATS[kind + '_on_litter'] = STATS.get(kind + '_on_litter', 0) + 1; return True
    return False


# ---------------------------------------------------------------- D: river rocks at the waterline
def waterline(x, side):
    """(d, ground) at the first point out from the river's centre line on this side where the ground reaches the water (-3 u)"""
    ry = float(L.river_y(x)); wz = _water_z(x, ry)
    ds = np.arange(L.RIVER_HW - 80.0, L.RIVER_HW + 120.0, 4.0)
    g = L.height(np.full(ds.shape, x), ry + side * ds)
    k = np.nonzero(g >= wz - 3.0)[0]
    if not len(k): return None
    return float(ds[k[0]]), wz


def river_rocks(C):
    rng = C.rng
    x = L.FALL_X + 450.0; nprop = 0; groups = 0
    side_next = {-1: L.FALL_X + 450.0 + rng.uniform(0, 200.0), 1: L.FALL_X + 450.0 + rng.uniform(100.0, 300.0)}
    for side in (-1, 1):
        x = side_next[side]
        while x < L.MARSH_X0 - 100.0 and nprop < ROCK_PROPS:
            step = rng.uniform(250.0, 400.0)
            wl = waterline(x, side)
            if wl is None: x += step; continue
            d0, wz = wl
            ry = float(L.river_y(x))
            cx, cy = x, ry + side * (d0 - 6.0)
            if not C.K.ok(cx, cy, 70.0, water=True) or (getattr(L, 'RING', None) is not None and L.ring_dist(np.array([cx]), np.array([cy]))[0] > -120.0):
                C.miss('rocks: keep-out'); x += step; continue
            if not C.stone_free(cx, cy, 60.0, wz):
                C.miss('rocks: stone'); x += step; continue
            if any(it['kind'] in ('rock', 'solid') and 'reeds' not in it['model'] for it in C.G.near(cx, cy, 70.0)):
                C.miss('rocks: rocks there already'); x += step; continue
            nr = int(rng.randint(3, 7)); got = 0
            dirx = L.river_dir(x) if hasattr(L, 'river_dir') else (1.0, 0.0)
            tx, ty = (float(dirx[0]), float(dirx[1])) if np.ndim(dirx) else (1.0, 0.0)
            nn = math.hypot(tx, ty) or 1.0; tx, ty = tx / nn, ty / nn
            for q in range(nr * 3):
                if got >= nr: break
                along = rng.uniform(-55.0, 55.0); across = side * rng.uniform(-28.0, 22.0)
                px = cx + tx * along - ty * across * side * side; py = cy + ty * along + tx * across
                k = int(rng.choice(5, p=[0.28, 0.18, 0.2, 0.2, 0.14])) + 1
                model = RR % k
                lo, hi = EXTRA_BOUNDS[model]
                sc = rng.uniform(0.7, 1.4) * (1.0 if k == 1 else 0.85)
                hz = -lo[2] * sc
                rr_ = 0.5 * max(hi[0] - lo[0], hi[1] - lo[1]) * sc
                if not C.clear_of(px, py, rr_ * 0.8, kinds=('rock', 'solid'), mine=True): continue
                g = float(C.M.z([px], [py], 'lo')[0])
                oz = g - rng.uniform(0.0, 0.3) * hz
                oz = max(oz, wz - 7.0)
                if oz > g + 5.0 or oz - hz > g + 1.0: continue          # would stand on its bottom in the water (or float under the 24-u box)
                if oz + hi[2] * sc < wz + 2.0: continue                    # wholly under the water: nobody sees it
                yaw = rng.uniform(0, 360); pitch = rng.uniform(-15, 15); roll = rng.uniform(-15, 15)
                if C.put('rocks', model, px, py, oz, yaw, pitch, roll, sc, tag='rock', r=rr_): got += 1; nprop += 1
            if got: groups += 1
            x += step
    STATS['rock_groups'] = groups


# ---------------------------------------------------------------- D: lily rafts
def lily_spots(C):
    """[(x, y, water z, radius, max pads, ring_ok)] still-water raft centres"""
    rng = C.rng; out = []
    # the oxbow: water half width 86 along L.OXBOW; rafts 25-70 u off the centre line, both sides
    P = np.asarray(L.OXBOW, float); seg = np.linalg.norm(np.diff(P, axis=0), axis=1); cum = np.concatenate([[0], np.cumsum(seg)])
    for s in np.arange(60.0, cum[-1] - 40.0, rng.uniform(150.0, 210.0)):
        i = min(int(np.searchsorted(cum, s) - 1), len(P) - 2); t = (s - cum[i]) / max(seg[i], 1e-6)
        q = P[i] + t * (P[i + 1] - P[i]); d = (P[i + 1] - P[i]) / max(seg[i], 1e-6); nrm = np.array([-d[1], d[0]])
        off = rng.choice([-1, 1]) * rng.uniform(15.0, 50.0)
        out.append((float(q[0] + nrm[0] * off), float(q[1] + nrm[1] * off), L.WATER_Z, 34.0, 12, False, 'oxbow'))
    # the plunge pool's quiet sides: downstream of the foam (x > FALL_X + 200), near the sides of the basin (|yr| 150-230)
    px, axf, axb, ay = L.PLUNGE
    for sx in (-1, 1):
        for xx in (L.FALL_X + 250.0, L.FALL_X + 340.0, L.FALL_X + 430.0):
            out.append((xx + rng.uniform(-20, 20), float(L.river_y(xx)) + sx * rng.uniform(165.0, 205.0), L.WATER_Z, 32.0, 9, False, 'plunge'))
    # paddy cell corners (both sets): 46-70 u in from both dike lines, water = the cell floor - 1
    for (x0, x1, yr0, yr1, cx, cy, rows_up, z0) in ((L.PADDY_X0, L.PADDY_X1, L.PADDY_YR0, L.PADDY_YR1, L.PADDY_CELL_X, L.PADDY_CELL_Y, -1, 14.0),
                                                   (L.PADDY2_X0, L.PADDY2_X1, L.PADDY2_YR0, L.PADDY2_YR1, L.PADDY2_CELL_X, L.PADDY2_CELL_Y, 1, 16.0)):
        ncol = int(round((x1 - x0) / cx)); nrow = int(round((yr1 - yr0) / cy))
        cells = [(c, r_) for c in range(ncol) for r_ in range(nrow)]
        rng.shuffle(cells)
        for (c, r_) in cells[:max(2, len(cells) // 2)]:
            ridx = (nrow - 1 - r_) if rows_up < 0 else r_
            floor = z0 + 8.0 * ridx + 1.5 * c
            ux, uy = rng.choice([0, 1]), rng.choice([0, 1])
            ex = x0 + (c + ux) * cx + (1 - 2 * ux) * rng.uniform(72.0, 96.0)
            ey = yr0 + (r_ + uy) * cy + (1 - 2 * uy) * rng.uniform(72.0, 96.0)
            out.append((float(ex), float(ey + float(L.river_y(ex))), floor - 1.0, 18.0, 5, False, 'paddy'))
    # a few moat reaches (outside the ring: seen from the helicopters and the wall walk)
    if getattr(L, 'RING', None) is not None and hasattr(L, 'moat_level'):
        d0, d1 = L.moat_band()
        for (a, b, u, nrm, l_) in L.ring_edges():
            for t in np.arange(300.0, l_ - 300.0, 900.0):
                if rng.rand() < 0.8: continue
                dd = d0 + (d1 - d0) * rng.uniform(0.25, 0.4)
                x_, y_ = a[0] + u[0] * t + nrm[0] * dd, a[1] + u[1] * t + nrm[1] * dd
                lev = L.moat_level(np.array([x_]), np.array([y_]))[0][0]
                if np.isfinite(lev): out.append((float(x_), float(y_), float(lev), 30.0, 10, True, 'moat'))
    return out


def lilies(C):
    rng = C.rng; nprop = 0; rafts = {}
    spots = lily_spots(C)
    for (x, y, wz, R, nmax, ring_ok, where) in spots:
        if nprop >= LILY_PROPS: break
        if rafts.get(where, 0) >= RAFT_MAX.get(where, 99): continue
        if not C.K.ok(x, y, R, roads=True, water=True): C.miss('lily: keep-out'); continue
        if where == 'paddy' and L.in_paddies(np.array([x]), np.array([y]))[0] and math.hypot(x - L.ISLAND[0], y - L.ISLAND[1]) < L.ISLAND[2] + 60.0: continue
        n = int(rng.randint(max(3, nmax // 2), nmax + 1)); got = 0
        for q in range(n * 2):
            if got >= n or nprop >= LILY_PROPS: break
            a = rng.uniform(0, 2 * math.pi); rr = R * math.sqrt(rng.rand())
            px, py = x + rr * math.cos(a), y + rr * math.sin(a)
            flower = rng.rand() < 1.0 / 6.0
            model = LILY_FLOWER if flower else LILY_PAD
            sc = rng.uniform(0.7, 1.5) if not flower else rng.uniform(0.9, 1.3)
            if where == 'paddy': sc *= 0.8
            g = float(C.M.z([px], [py], 'hi')[0])
            if g > wz - 1.2: continue                                   # the pad would lie on (or under) the ground
            if not C.stone_free(px, py, 20.0 * sc, wz): continue
            if not C.clear_of(px, py, 14.0 * sc, kinds=('rock', 'solid', 'tree'), mine=False): continue
            if any(math.hypot(it['o'][0] - px, it['o'][1] - py) < 12.0 * sc for it in C.mine.near(px, py, 20.0)): continue
            if C.put('lily', model, px, py, wz + 0.3, rng.uniform(0, 360), 0.0, 0.0, sc, tag='water', ring_ok=ring_ok, r=16.0 * sc):
                got += 1; nprop += 1
        if got: rafts[where] = rafts.get(where, 0) + 1
    STATS['lily_rafts'] = rafts


# ---------------------------------------------------------------- D: puddles
def puddle_spots(C):
    rng = C.rng; out = []
    # beside the roads: the shoulder line just outside the keep-out, local low points along it
    for hw, pts in L.ROADS:
        P = np.asarray(pts, float)
        seg = np.linalg.norm(np.diff(P, axis=0), axis=1); cum = np.concatenate([[0], np.cumsum(seg)])
        ss = np.arange(20.0, cum[-1] - 20.0, 24.0)
        if not len(ss): continue
        idx = np.clip(np.searchsorted(cum, ss) - 1, 0, len(P) - 2); t = (ss - cum[idx]) / np.maximum(seg[idx], 1e-6)
        Q = P[idx] + t[:, None] * (P[idx + 1] - P[idx]); D = (P[idx + 1] - P[idx]) / np.maximum(seg[idx], 1e-6)[:, None]
        Nn = np.stack([-D[:, 1], D[:, 0]], 1)
        for side, off in [(sd, hw + ROAD_PAD + o_) for sd in (-1, 1) for o_ in (66.0, 120.0, 175.0)]:
            # (a small puddle's footprint, <= 62 u, outside the keep-out; and a second line further out, the ditch side)
            S_ = Q + side * off * Nn
            g = L.height(S_[:, 0], S_[:, 1])
            for k in range(3, len(ss) - 3):
                if g[k] > g[k - 3:k + 4].min() + 0.01: continue          # a low point along the shoulder (+-72 u)
                if g[k - 3:k + 4].max() - g[k] < 0.3: continue           # not a real dip
                out.append((float(S_[k, 0]), float(S_[k, 1]), 'road', float(ss[k]), id(pts) * 2 + side))
    # the village yard (outside flag C's keep-out, inside the village)
    vx, vy = L.VILLAGE
    for k in range(240):
        a = rng.uniform(0, 2 * math.pi); r = rng.uniform(L.FLAG_R + FLAG_PAD + 60.0, L.VILLAGE_R + 150.0)
        out.append((vx + r * math.cos(a), vy + r * math.sin(a), 'yard', 0.0, -1))
    # bunker aprons: in front of the bunkers out in the field
    for it in C.items:
        if any(k in it['model'] for k in ('bunker_large', 'bunker_small', 'french_bunker')):
            for q in range(4):
                a = math.radians(it['yaw'] + 90.0 * q); r = it['r'] + 60.0
                out.append((it['o'][0] + r * math.cos(a), it['o'][1] + r * math.sin(a), 'apron', 0.0, -2))
    return out


def puddles(C):
    rng = C.rng; n = 0; nfx = 0; last = {}
    cnt = {}
    spots = puddle_spots(C)
    pri = {'apron': 0, 'yard': 1, 'road': 2}
    spots.sort(key=lambda s: (pri[s[2]], rng.rand()))
    per = {'apron': 10, 'yard': 12, 'road': PUDDLE_MAX}
    for (x, y, where, s_along, key) in spots:
        if n >= PUDDLE_MAX: break
        if cnt.get(where, 0) >= per[where]: continue
        if where == 'road' and any(abs(s_along - s0) < 300.0 for s0 in last.get(key, [])): continue
        big = where == 'apron' and rng.rand() < 0.5
        model = PUDDLES[1] if big else PUDDLES[0]
        sc = rng.uniform(0.8, 1.15) if big else rng.uniform(0.9, 1.4)
        R_ = (64.0 if big else 32.0) * sc * 1.42
        if not C.K.ok(x, y, R_): C.miss('puddles: keep-out ' + where); continue
        g = float(C.M.z([x], [y])[0])
        if g < L.WATER_Z + 10.0 or L.water_dist(x, y) < L.RIVER_HW + 80.0: C.miss('puddles: wet'); continue
        if L.slope(np.array([x]), np.array([y]))[0] > 7.0: C.miss('puddles: slope'); continue
        if C.SD.ok and float(C.SD.dist(x, y)) < R_ + 50.0: C.miss('puddles: near stone'); continue
        # (round 4: gen 7a, check_world 15: a puddle coplanar with an mv_litter dirt patch over 214 u2 at (658, 961))
        if C.on_litter(x, y, R_): C.miss('puddles: on a litter patch'); continue
        if not C.clear_of(x, y, R_, kinds=('rock', 'solid', 'root', 'tree'), mine=True, tree_pad=30.0): C.miss('puddles: something in the way'); continue
        # (review r3d: a puddle lay under a bush's canopy in the GPU shots: open ground only, clear of every plant's core)
        if any(it['kind'] == 'plant' and math.hypot(it['o'][0] - x, it['o'][1] - y) < R_ * 0.8 + 0.6 * it['r'] for it in C.G.near(x, y, R_)):
            C.miss('puddles: under a plant'); continue
        yaw = rng.uniform(0, 360)
        f = fit_flat(C.M, model, x, y, yaw, sc, 1.0, clear=(0.7, 2.0), k=6)
        if f is None: C.miss('puddles: ground bends'); continue
        e = C.put('puddles', model, x, y, f[0], yaw, f[1], f[2], sc, r=R_, tag='rock')      # tag: check_play's buried test reads a 1-u slab on a slope as sunk
        if e is None: continue
        n += 1; cnt[where] = cnt.get(where, 0) + 1
        if where == 'road': last.setdefault(key, []).append(s_along)
        if nfx < RIPPLE_MAX and n % 4 == 1 and (not RIPPLE_RAIN or _in_rain(x, y)):
            # (r6 review, V22) only where it rains (the 800-u tiles over the flags and bases: an always-on ripple in dry jungle read as a
            # leak), named into the script's particle gate (mv_atmos_fog_*; 90 + n keeps clear of mv_litter's / mv_atmos' indices, and
            # mv_atmos counts it in its ripples cap)
            C.W.particle(x, y, f[0] + 1.0 * sc + 0.5, RIPPLES, name='mv_atmos_fog_ripples_%d' % (90 + nfx)); nfx += 1
    STATS['puddles_by_place'] = cnt; STATS['ripple_fx'] = nfx


# ---------------------------------------------------------------- D: pebble clusters on trail edges
def pebbles(C):
    rng = C.rng; n = 0
    cand = []
    for hw, pts in L.ROADS:
        P = np.asarray(pts, float)
        seg = np.linalg.norm(np.diff(P, axis=0), axis=1); cum = np.concatenate([[0], np.cumsum(seg)])
        ss = np.arange(rng.uniform(100, 400), cum[-1] - 40.0, 600.0 if hw <= 45.0 else 900.0)
        for s in ss:
            i = min(int(np.searchsorted(cum, s) - 1), len(P) - 2); t = (s - cum[i]) / max(seg[i], 1e-6)
            q = P[i] + t * (P[i + 1] - P[i]); d = (P[i + 1] - P[i]) / max(seg[i], 1e-6); nrm = np.array([-d[1], d[0]])
            side = rng.choice([-1, 1]); off = hw + ROAD_PAD + rng.uniform(96.0, 130.0)
            cand.append((float(q[0] + side * off * nrm[0]), float(q[1] + side * off * nrm[1]), 1))
    # stream / river crossings: both sides of each trail where it meets a gully or the river (just outside the keep-out)
    for hw, pts in L.ROADS:
        P = np.asarray(pts, float)
        for (gw, gd, gp) in L.GULLIES:
            for k in range(len(P) - 1):
                for s in np.linspace(0, 1, 40):
                    q = P[k] + s * (P[k + 1] - P[k])
                    dg, _ = L.seg_dist(np.array([q[0]]), np.array([q[1]]), gp)
                    if dg[0] < gw:
                        d = (P[k + 1] - P[k]) / max(np.linalg.norm(P[k + 1] - P[k]), 1e-6); nrm = np.array([-d[1], d[0]])
                        for side in (-1, 1):
                            off = hw + ROAD_PAD + rng.uniform(96.0, 120.0)
                            cand.append((float(q[0] + side * off * nrm[0]), float(q[1] + side * off * nrm[1]), 0))
                        break
    cand.sort(key=lambda c: (c[2], rng.rand()))
    for (x, y, pri) in cand:
        if n >= PEBBLE_MAX: break
        k = int(rng.choice(7, p=[0.08, 0.14, 0.12, 0.18, 0.16, 0.16, 0.16]))
        model = PEBBLES[k]; lo, hi = S.STOCK[model]
        sc = rng.uniform(0.8, 1.2); R_ = 0.5 * math.hypot(hi[0] - lo[0], hi[1] - lo[1]) * sc
        if not C.K.ok(x, y, R_ * 0.8): C.miss('pebbles: keep-out'); continue
        g = float(C.M.z([x], [y], 'lo')[0])
        if g < L.WATER_Z + 6.0: C.miss('pebbles: wet'); continue
        if L.slope(np.array([x]), np.array([y]))[0] > 18.0: C.miss('pebbles: slope'); continue
        if not C.stone_free(x, y, R_, g): C.miss('pebbles: stone'); continue
        if C.SD.ok and float(C.SD.dist(x, y)) < R_ + 40.0: C.miss('pebbles: near stone'); continue
        if not C.clear_of(x, y, R_ * 0.8, kinds=('rock', 'solid', 'root'), mine=True): C.miss('pebbles: something in the way'); continue
        yaw = rng.uniform(0, 360); p, r = tilt(normal(x, y), yaw)
        if C.put('pebbles', model, x, y, g - 0.6 * sc, yaw, p, r, sc, r=R_): n += 1


# ---------------------------------------------------------------- (round 6, PLAN_R6 V14) wall-foot rubble, crest tufts, gully wash
# FOOTRUB  aztec_wall_stone_01_rubble_128_edge_01 / _02 (and _05_edge_debris_01 beside them) at the foot of a wall where the terrain
#          has climbed more than FOOT_BURY u over its plinth course: the wall then reads as cut into the ground, a hard terrain line
#          on the stone. The plinth is measured on the world-mesh triangles: rays into the face every 4 u up from the ground find the
#          step where the face falls back over the plinth course (mv_khmer: 12 u proud); where the ground has covered it, the plinth top
#          is the one measured at the nearest foot within FOOT_NEAR along the same face. The piece lies with its flat back on the face
#          (local +y out of the wall), pitched / rolled to the ground, sunk FOOT_SINK.
# CREST    ground_mid_grass_01a / ground_tall_grass_01a tufts (2-4, 0.55-0.85 scale: under 40 u) on convex terrain crests steeper than
#          CREST_SLOPE deg (the bank and ridge breaks where the grass on a real slope survives the run-off), nearest play first.
# GULLY    the erosion in the tributary gullies (layout.GULLIES): small aztec_ground_rock_01 clusters (04-07) washed into the bed every
#          GULLY_STEP u, sunk, tilted to the bed. (A real erosion overlay strip belongs to mv_overlay's ground strips: see the r6 report.)
# All keep out of the PT9 ghat glacis and its wedge (GLACIS_BOX: mv_temple glacis(), the slot check's x 2120..2460, y 392..504, + 60 u).
# MV_DG_FOOTRUB / _CREST / _GULLY = 0 each; MV_DG_R6=0 all three.
R6 = ON and os.environ.get('MV_DG_R6', '1') != '0'
for _k in ('footrub', 'crest', 'gully'):
    KIND_ON[_k] = R6 and os.environ.get('MV_DG_' + _k.upper(), '1') != '0'
KINDS = KINDS + ('footrub', 'crest', 'gully')
AW = 'models/props/de_aztec/hr_aztec/aztec_walls/'
FOOTRUB = [AW + 'aztec_wall_stone_01_rubble_128_edge_01.vmdl', AW + 'aztec_wall_stone_01_rubble_128_edge_02.vmdl']
FOOTDEB = AW + 'aztec_wall_stone_05_edge_debris_01.vmdl'
TUFTS = ['models/foliage/weeds/ground_mid_grass_01a.vmdl', 'models/foliage/weeds/ground_tall_grass_01a.vmdl']
WASH = [AW + 'aztec_ground_rock_01_rock_cluster_0%d.vmdl' % k for k in (4, 5, 6, 7)]
EXTRA_BOUNDS.update({FOOTRUB[0]: ((-50.5, -0.7, -0.9), (57.7, 40.4, 22.0)), FOOTRUB[1]: ((-57.4, -0.8, -0.7), (65.0, 47.0, 18.6)),
                     FOOTDEB: ((-34.2, -0.9, -1.2), (34.5, 9.3, 4.7))})          # (pak01 via out/sky_cache, 22 Dec 2026)
TRIS.update({FOOTRUB[0]: 1752, FOOTRUB[1]: 3640, FOOTDEB: 386, TUFTS[0]: 346, TUFTS[1]: 136})
FADE.update(footrub=(2400, 3000), crest=(1800, 2300), gully=(2000, 2500))
FOOT_BURY, FOOT_NEAR, FOOT_SINK, FOOTRUB_MAX = 30.0, 160.0, 4.0, 30
CREST_SLOPE, CREST_MAX, CREST_SPACE = 25.0, 60, 260.0
GULLY_STEP, GULLY_MAX = 170.0, 24
GLACIS_BOX = (2060.0, 332.0, 2520.0, 564.0)


def _glacis(x, y):
    X = np.atleast_1d(np.asarray(x, float)); Y = np.atleast_1d(np.asarray(y, float))
    return (X > GLACIS_BOX[0]) & (X < GLACIS_BOX[2]) & (Y > GLACIS_BOX[1]) & (Y < GLACIS_BOX[3])


def _world_tris(W):
    """the solid world meshes as a ray index (the flora layer's when it ran: same triangles)"""
    TI = getattr(getattr(W, 'flora_layer', None), 'TI', None)
    if TI is not None: return TI
    T = [t for t in (getattr(W, 'view_solids', None) or []) if len(t)]
    if not T: return None
    import mv_detail_flora as FL
    return FL.TriIndex(np.concatenate(T))


def _fmiss(C, why):
    C.miss('footrub: ' + why); d = STATS.setdefault('footrub_miss', {}); d[why] = d.get(why, 0) + 1


def foot_rubble(C):
    W = C.W; st = getattr(W, 'stone', None)
    TI = _world_tris(W)
    if st is None or TI is None or not C.SD.ok: C.miss('footrub: no stone mask / world triangles'); return
    import mv_placecheck as PCK
    from scipy import ndimage
    from scipy.spatial import cKDTree
    rng = C.rng
    I, J = np.nonzero(st.zt > -1e8)
    X = PCK.GX0 + (I + 0.5) * PCK.CELL; Y = PCK.GY0 + (J + 0.5) * PCK.CELL
    g = L.height(X, Y)
    stand = (st.zt[I, J] > g + 60.0) & (st.zb[I, J] < g + 30.0)          # a wall standing out of the ground (not a low curb or a slab)
    M = np.zeros(st.zt.shape, bool); M[I[stand], J[stand]] = True
    d = ndimage.distance_transform_edt(~M) * PCK.CELL
    gi, gj = np.gradient(d)
    fi, fj = np.nonzero((d >= 8.0) & (d < 16.0))
    fx = PCK.GX0 + (fi + 0.5) * PCK.CELL; fy = PCK.GY0 + (fj + 0.5) * PCK.CELL
    key = (fx // 32).astype(np.int64) * 100000 + (fy // 32).astype(np.int64)
    _, first = np.unique(key, return_index=True)
    fi, fj, fx, fy = fi[first], fj[first], fx[first], fy[first]
    ok = C.K.ok(fx, fy, 30.0) & ~_glacis(fx, fy)
    fi, fj, fx, fy = fi[ok], fj[ok], fx[ok], fy[ok]
    if not len(fx): return
    gf = L.height(fx, fy)
    ring = [L.height(fx + r * math.cos(a), fy + r * math.sin(a)) for a in np.radians(np.arange(0, 360, 30)) for r in (90.0, 180.0)]
    rise = gf - np.min(ring, 0)
    rise90 = gf - np.min([L.height(fx + 90.0 * math.cos(a), fy + 90.0 * math.sin(a)) for a in np.radians(np.arange(0, 360, 30))], 0)
    sel = np.nonzero(rise > 60.0)[0]                          # the ground climbs along / across the wall here: a plinth can be under it
    meas = []                                                 # (x, y, g, nx, ny, face t, plinth top or None)
    for q in sel:
        nx, ny = gi[fi[q], fj[q]], gj[fi[q], fj[q]]; ln = math.hypot(nx, ny)
        if ln < 1e-6: continue
        n = np.array([nx / ln, ny / ln, 0.0])
        O = [(fx[q] + n[0] * 30.0, fy[q] + n[1] * 30.0, gf[q] + 3.0 + 4.0 * k) for k in range(24)]
        t, N = TI.rays(O, -n, 90.0)
        if np.isnan(t[:3]).any() or (np.abs(N[:3, 2]) > 0.4).any(): continue        # no wall face at the ground here
        k = np.nonzero(np.diff(t) >= 7.0)[0]
        meas.append((float(fx[q]), float(fy[q]), float(gf[q]), float(n[0]), float(n[1]), float(t[0]), (float(gf[q]) + 3.0 + 4.0 * (k[0] + 1)) if len(k) else None,
                     float(rise90[q])))
    STATS['footrub_measured'] = len(meas)
    vis = [m for m in meas if m[6] is not None]
    KV = cKDTree(np.array([m[:2] for m in vis])) if vis else None
    sites = []
    for m in meas:
        if m[6] is not None: continue
        same = [vis[j] for j in (KV.query_ball_point(m[:2], FOOT_NEAR) if KV is not None else []) if vis[j][3] * m[3] + vis[j][4] * m[4] >= 0.8]
        if same:                                                  # the plinth top measured along the same face
            v = min(same, key=lambda v: math.hypot(v[0] - m[0], v[1] - m[1]))
            b = m[2] - v[6]
        else:                                                     # no step anywhere near: mv_khmer's rule (footing 40 + plinth course 24 over the lowest ground)
            b = m[7] - 40.0 - 24.0
        if b > FOOT_BURY: sites.append((b, m[:7]))
    STATS['footrub_sites'] = len(sites)
    fd, rd = _play_d(np.array([s[1][0] for s in sites] or [0.0]), np.array([s[1][1] for s in sites] or [0.0]))
    order = np.argsort(np.minimum(fd, rd + 500.0) + rng.uniform(0, 400.0, len(fd)))[:len(sites)]
    taken = []
    for k in order:
        if C.n['footrub'] >= FOOTRUB_MAX: break
        b, (x0, y0, g0, nx, ny, t0, _) = sites[k]
        if any(math.hypot(x0 - a, y0 - b_) < 110.0 for a, b_ in taken): continue
        model = FOOTRUB[1] if b > 55.0 and rng.uniform() < 0.6 else FOOTRUB[0]
        yaw = math.degrees(math.atan2(ny, nx)) - 90.0 + rng.uniform(-3.0, 3.0)        # local +y out of the wall
        ex, ey = x0 + nx * (30.0 - t0) + nx * 0.5, y0 + ny * (30.0 - t0) + ny * 0.5     # the face, half a unit out
        sc = float(rng.uniform(0.85, 1.15))
        lo, hi = EXTRA_BOUNDS[model]
        cx, cy = ex + nx * 20.0 * sc, ey + ny * 20.0 * sc
        if not C.clear_of(cx, cy, 40.0 * sc, kinds=('rock', 'root'), mine=True): _fmiss(C, 'rubble / roots at the foot'); continue
        # a solid prop out in front (a crate, sandbags): the wall's own pieces stand behind the face, so only the strip in front counts
        if not C.clear_of(ex + nx * 52.0 * sc, ey + ny * 52.0 * sc, 14.0, kinds=('solid',), mine=False): _fmiss(C, 'a solid prop in front'); continue
        if not C.K.ok(cx, cy, 30.0) or _glacis(cx, cy)[0]: _fmiss(C, 'keep-out'); continue
        p_, r_ = tilt(normal(cx, cy), yaw)
        if float(L.height(cx, cy)) < L.WATER_Z + 10.0: _fmiss(C, 'in the river'); continue      # playtest 9: the water gates' piers and jambs, stone by stone now, are walls to this pass too
        z = float(C.M.z([cx], [cy], 'lo')[0]) - FOOT_SINK * sc
        if C.put('footrub', model, ex, ey, z, yaw, p_, r_, sc, tag='rock', ring_ok=True, r=0.5 * math.hypot(hi[0] - lo[0], hi[1] - lo[1]) * sc):
            taken.append((x0, y0))
            if rng.uniform() < 0.5:                               # a scatter of chips along the face beside it
                s2 = (1 if rng.uniform() < 0.5 else -1) * (62.0 * sc + 24.0)
                tx, ty = -ny, nx
                dx, dy = ex + tx * s2, ey + ty * s2
                if C.K.ok(dx, dy, 20.0) and not _glacis(dx, dy)[0] and C.clear_of(dx + nx * 6, dy + ny * 6, 30.0, kinds=('rock', 'solid', 'root'), mine=True):
                    p2, r2 = tilt(normal(dx, dy), yaw)
                    C.put('footrub', FOOTDEB, dx, dy, float(C.M.z([dx], [dy], 'lo')[0]) - 1.5, yaw, p2, r2, float(rng.uniform(0.9, 1.2)), tag='rock', ring_ok=True)


def crest_tufts(C):
    HR = C.HR or HRaster()
    rng = C.rng
    H_ = HR.H; c = BF_CELL
    gx, gy = np.gradient(H_, c)
    sl = np.degrees(np.arctan(np.hypot(gx, gy)))
    lap = (np.roll(H_, 1, 0) + np.roll(H_, -1, 0) + np.roll(H_, 1, 1) + np.roll(H_, -1, 1) - 4 * H_) / (c * c)
    cand = HR.eye & (sl > CREST_SLOPE) & (sl < 50.0) & (lap < -0.004) & (H_ > L.WATER_Z + 20.0)
    I, J = np.nonzero(cand)
    if not len(I): return
    X = HR.X[I, J] + rng.uniform(-10, 10, len(I)); Y = HR.Y[I, J] + rng.uniform(-10, 10, len(I))
    ok = C.K.ok(X, Y, 50.0) & ~_glacis(X, Y) & (C.SD.dist(X, Y, True) > 60.0)
    X, Y = X[ok], Y[ok]
    if not len(X): return
    fd, rd = _play_d(X, Y)
    order = np.argsort(np.minimum(fd, rd + 300.0) + rng.uniform(0, 700.0, len(X)))
    taken = []
    STATS['crest_cells'] = int(len(X))
    for k in order:
        if C.n['crest'] >= CREST_MAX: break
        x, y = float(X[k]), float(Y[k])
        if any(math.hypot(x - a, y - b) < CREST_SPACE for a, b in taken): continue
        if not C.clear_of(x, y, 40.0, kinds=('rock', 'solid', 'root', 'tree'), mine=True): C.miss('crest: something there'); continue
        if not C.stone_free(x, y, 30.0, float(L.height(np.array([x]), np.array([y]))[0])): C.miss('crest: stone'); continue
        nn = 0
        for q in range(int(rng.randint(2, 5))):
            if C.n['crest'] >= CREST_MAX: break
            a = rng.uniform(0, 2 * math.pi); rr = rng.uniform(0.0, 42.0) if q else 0.0
            px, py = x + rr * math.cos(a), y + rr * math.sin(a)
            if not C.K.ok(px, py, 30.0) or _glacis(px, py)[0]: continue
            if not C.clear_of(px, py, 18.0, kinds=('rock', 'solid', 'root', 'tree'), mine=True): continue
            model = TUFTS[int(rng.uniform() < 0.35)]; sc = float(rng.uniform(0.55, 0.85)); yaw = rng.uniform(0, 360)
            p_, r_ = tilt(normal(px, py), yaw)
            z = float(C.M.z([px], [py], 'lo')[0]) - 1.5
            # (gen 10, gen 9 check_world 2) tag: set on the terrain mesh's low split, which lies under L.height on a convex crest
            if C.put('crest', model, px, py, z, yaw, p_ * 0.6, r_ * 0.6, sc, tag='rock', r=14.0): nn += 1     # grass grows up, not square to the slope
        if nn: taken.append((x, y))


def gully_wash(C):
    rng = C.rng
    for (gw, gd, gp) in L.GULLIES:
        P = np.asarray(gp, float)
        seg = np.linalg.norm(np.diff(P, axis=0), axis=1); cum = np.concatenate([[0], np.cumsum(seg)])
        for s in np.arange(rng.uniform(40, GULLY_STEP), cum[-1] - 60.0, GULLY_STEP):
            if C.n['gully'] >= GULLY_MAX: return
            i = min(int(np.searchsorted(cum, s) - 1), len(P) - 2); t = (s - cum[i]) / max(seg[i], 1e-6)
            q = P[i] + t * (P[i + 1] - P[i]); dv = (P[i + 1] - P[i]) / max(seg[i], 1e-6); nrm = np.array([-dv[1], dv[0]])
            x, y = float(q[0] + nrm[0] * rng.uniform(-0.3, 0.3) * gw), float(q[1] + nrm[1] * rng.uniform(-0.3, 0.3) * gw)
            model = WASH[rng.randint(len(WASH))]; lo, hi = S.STOCK[model]
            sc = float(rng.uniform(0.7, 1.0)); R_ = 0.5 * math.hypot(hi[0] - lo[0], hi[1] - lo[1]) * sc
            if not C.K.ok(x, y, R_ * 0.8) or _glacis(x, y)[0]: C.miss('gully: keep-out'); continue
            g = float(C.M.z([x], [y], 'lo')[0])
            if g < L.WATER_Z + 6.0: C.miss('gully: wet'); continue
            if float(L.slope(np.array([x]), np.array([y]))[0]) > 24.0: C.miss('gully: slope'); continue
            if not C.stone_free(x, y, R_, g): C.miss('gully: stone'); continue
            if not C.clear_of(x, y, R_ * 0.8, kinds=('rock', 'solid', 'root'), mine=True): C.miss('gully: something there'); continue
            yaw = math.degrees(math.atan2(dv[1], dv[0])) + rng.uniform(-25, 25); p_, r_ = tilt(normal(x, y), yaw)
            # (r6 review) mud-stained, as the debris: untinted, these pale clusters read as white chips on the dark gully mud. The tint
            # comes from the spot (not C.rng), so every placement is as before
            h_ = (int(abs(x) * 7.0 + abs(y) * 13.0) % 97) / 96.0
            col = '%d %d %d' % (128 + int(20 * h_), 116 + int(16 * h_), 92 + int(12 * h_))
            C.put('gully', model, x, y, g - 0.6 * sc, yaw, p_, r_, sc, color=col, r=R_)


# ---------------------------------------------------------------- build
def _bounds(W):
    for m, b in EXTRA_BOUNDS.items(): S.STOCK.setdefault(m, b)
    if getattr(W, 'B', None) is not None:
        for m, b in EXTRA_BOUNDS.items(): W.B.table.setdefault(m, b)
        W.B.cache.clear()


# ---------------------------------------------------------------- (round 6B) LITLEAF: leaf cards over the tree litter
# gen 8 r_corner: the orange leaf scatter of gen 7a came from the LEAVES kind (off since round 4: its tilted leaves show their backs)
# and the debris clusters keep to the stone (60-104 u off it), so the tree litter under the court trees reads as one flat colour.
# LITLEAF lays 2-4 of the debris cards (001-004, 0.8-1.25) inside the rim of a tree-litter patch (layer 0-2, nature or dirt), lifted over
# the litter (_debris_on_litter: LIT_CLR, LIT_STEP, back-face test), nearest play first with a random spread, LITLEAF_SPACE u apart,
# at most LITLEAF_MAX cards (4 tris each, fade 1200-1500, no shadows: +64 props, +256 LOD0 tris at most). Own seed, run last: nothing above moves.
# MV_DG_LITLEAF=0: off
KINDS = KINDS + ('litleaf',)
KIND_ON['litleaf'] = ON and os.environ.get('MV_DG_LITLEAF', '1') != '0'
FADE['litleaf'] = FADE['debris']
LITLEAF_MAX, LITLEAF_SPACE = int(os.environ.get('MV_DG_LITLEAF_MAX', '64')), 220.0


def litter_leaves(C):
    rng = C.rng
    LP = [p for p in (getattr(C.W, 'litter_patches', None) or []) if len(p) > 4 and p[4] == 'tree']
    if not LP: C.miss('litleaf: no tree litter'); return
    X = np.array([p[0] for p in LP]); Y = np.array([p[1] for p in LP])
    fd, rd = _play_d(X, Y)
    pr = np.minimum(fd, rd + 300.0) + rng.uniform(0, 1400.0, len(X))
    taken = []; n = 0
    for k in np.argsort(pr):
        if n >= LITLEAF_MAX: break
        x, y, h = float(X[k]), float(Y[k]), float(LP[k][2])
        if h < 24.0 or any(math.hypot(x - a, y - b) < LITLEAF_SPACE for a, b in taken): continue
        if not L.in_play(np.array([x]), np.array([y]))[0]: continue
        ng = 0
        for q in range(int(rng.randint(2, 5))):
            a = rng.uniform(0, 2 * math.pi); rr = h * rng.uniform(0.3, 0.75)
            px, py = x + rr * math.cos(a), y + rr * math.sin(a)
            model = DEBRIS[int(rng.choice(4, p=[0.4, 0.2, 0.27, 0.13]))]; yaw = rng.uniform(0, 360); sc = rng.uniform(0.8, 1.25)
            lo, hi = EXTRA_BOUNDS[model]
            if not C.K.ok(px, py, 20.0) or not C.clear_of(px, py, 0.5 * math.hypot(hi[0] - lo[0], hi[1] - lo[1]) * sc, kinds=('rock', 'solid', 'root', 'tree'), mine=False):
                C.miss('litleaf: something there'); continue
            if _debris_on_litter(C, model, px, py, yaw, sc, lo, hi, ng, kind='litleaf', defer=False): ng += 1; n += 1
            if n >= LITLEAF_MAX: break
        if ng: taken.append((x, y))
    STATS['litleaf_groups'] = len(taken)


def build(W):
    """-> stats dict. Runs last in mv_places.build (sees every earlier prop and the finished stone mask)."""
    STATS.clear(); del PLACED[:]
    if not ON:
        print('  detail ground (round 3): off (MV_DETAIL_GROUND=0)'); return dict(off=True)
    import time
    t0 = time.time()
    _bounds(W)
    C = Ctx(W, 31337)
    tm = dict(setup=round(time.time() - t0, 1))
    for seed, fn, on in ((31301, roots_and_leaves, KIND_ON['roots'] or KIND_ON['leaves'] or KIND_ON['rcards']), (31302, debris, KIND_ON['debris']),
                         (31303, river_rocks, KIND_ON['rocks']), (31304, lilies, KIND_ON['lily']), (31305, puddles, KIND_ON['puddles']),
                         (31306, pebbles, KIND_ON['pebbles']), (31307, foot_rubble, KIND_ON['footrub']), (31308, crest_tufts, KIND_ON['crest']),
                         (31309, gully_wash, KIND_ON['gully']), (31310, litter_leaves, KIND_ON['litleaf'])):      # (r6) V14 last, own seeds: everything above is placed as before
        if not on: continue
        t1 = time.time(); C.rng = np.random.RandomState(seed); fn(C); tm[fn.__name__] = round(time.time() - t1, 1)
    STATS['timing'] = tm
    W.detail_ground = list(PLACED)
    if os.environ.get('MV_RIVER_FOAM', '1') != '0':          # round 6 V5 (J3): foam collars and wakes at the river rocks
        import mv_waterfall as WF_; WF_.rock_collars(W)
    STATS.update(props=sum(C.n.values()), tris=sum(C.tris.values()), particles=STATS.get('ripple_fx', 0), by_kind=dict(C.n), tris_by_kind=dict(C.tris),
                 skipped=dict(sorted(C.skip.items(), key=lambda kv: -kv[1])[:16]), seconds=round(time.time() - t0, 1))
    print('  detail ground (round 3): %d props, %d LOD0 tris, %d particles; %s (%.0f s)' % (STATS['props'], STATS['tris'], STATS['particles'],
          ', '.join('%s %d' % kv for kv in C.n.items()), STATS['seconds']))
    # (round 7 R7-B) the first-person ground layer (weeds, scraps, trodden soil at the feet of things; world meshes, no props). mv_places calls it
    # itself after the last ground layer (NEARFIELD_LATE); this is the call for an mv_places without that hook. MV_NEARFIELD=0: off
    import mv_places as PL_
    if not getattr(PL_, 'NEARFIELD_LATE', False):
        import mv_nearfield; STATS['nearfield'] = mv_nearfield.build(W, late=False)
    return dict(STATS)
