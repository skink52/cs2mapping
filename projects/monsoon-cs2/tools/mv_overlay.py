"""mg_monsoon overhaul 7 round 2: Valve-style static overlays as world meshes (de_inferno / de_ancient's way to break hard lines).

CS2's Hammer overlays compile into thin world meshes (worldnodes/*_mesh_overlay*); a generator gets the same result with thin strips
and quads carrying csgo_static_overlay materials a little off the surface, physicsType none, no shadows, vis-excluded (nothing can
touch, block or occlude them: gameplay, collision, nav and vis are unchanged). build(W) runs after mv_vines (every stone mesh is in)
and reads W.stone (mv_placecheck.StoneMask) and W.view_solids (every solid world mesh's triangles, for the ray casts).

  GROUND  ground contact strips where stone meets the terrain (de_inferno uses these 37 times): the outline of the stone mask
          (cells whose stone stands 14 u or more over the ground and reaches down to it; contoured, smoothed and simplified) gets a
          24-46 u strip lying on the ground outside it, its inner edge 8 u under the stone, conforming to the terrain mesh (sampled
          every <= 10 u along, 4 rows across, 1.3 u over the terrain mesh as W.T's grid and the vmap's quad split give it: mv_placecheck's
          coplanar test wants 0.5 u). Runs of 160-420 u alternate overlay_ground_border_leaves_01 / _dirt_01 (2048x512 strips, dense edge at
          v = 1 against the wall), crossfaded 28 u at each change (the two runs 0.6 u apart), tapered at open ends. Never in water,
          the paddies or the moat; never over other stone; strips never overlap each other (an 8-u claim grid).
  LEAK    water stains down tall wall faces (vines.edges: stone 150 u or more over the ground, open in front): de_inferno's
          trim_decal_leakage_01 / _b / _c (the streak part of the atlas, v 0.33-1) 40-84 u wide, 50-230 u long, starting under the
          coping or ledge found by ray casts down the face (else 3 u under the top), every vertex ray-cast onto the real face
          (the most proud of 3 samples 2.5 u apart, 0.7 u off it), so it follows batter, courses and bevels and stops at an
          opening, a corner or the ground (never lower than 64 u over it: the foot moss is below).
  MOSS    moss growing up wall feet (walls 50 u and more high: ring, temple, ruins, cover stubs): shared_base moss_decal_01a's
          two ground-line rows (5:1 grass / moss and 4:1 mound), 70-140 u wide, its dense edge 3 u under the ground line at
          each column, ray-cast onto the face 1.1 u off it.
Everything is merged per 1024-u cell into one mesh (several materials), bake=False by default (lit from the light probes like the
lianas; MV_OVL_BAKE=1 bakes them). Deterministic: fixed seeds, own streams.
Flags: MV_OVERLAY=0 off; MV_OVL_GROUND=0, MV_OVL_LEAK=0, MV_OVL_MOSS=0 per kind; MV_OVL_BAKE=1 lightmapped;
  MV_OVL_MOSS_MOAT_BAND=0 moss tests the moat everywhere (as round 2; default 1: only in the moat band, round 3e).
  LITTER  (round 3, tools/mv_litter.py) leaf-litter and dirt patches (overlay_ground_nature_debris_01 / dirt_debris_01) under tree
          crowns, along path edges and in wall corners, clear of the strips above; its own cell meshes, written after these.
          MV_LITTER=0 off.
  FLOOR   (round 5, R6) stone-on-stone contact inside the temple and the B court (_zone): a 12-34 u border strip
          (overlay_ground_border_dirt_01 / _leaves_01, dense edge at the wall, runs of 160-420 u crossfaded 24 u) where a floor meets
          a stone wall, pier or plinth 30 u or more high, FLOOR_OFF 1.3 u over the floor; the floor is a world face 2.5 u or more over
          the terrain mesh, or the terrain mesh itself where GROUND never goes (the stone mask over the ground: the walk under a
          gallery roof). Every strip vertex is tested (an up-facing face within 1.6 u, not inside a solid, dry); a column narrows
          to 0.7 / 0.5 of its width before it is dropped; strips never overlap each other or GROUND's (SAT within 1.5 u).
          Debris drifts (overlay_ground_nature_debris_01, 26-50 u, DRIFT_OFF 2.85 u: over the strips) in inside corners and at a
          jamb of each 40-260 u gap in a wall line (doorways, collapsed bays).
  GRIME   (round 5, R6) de_overpass top_grime_1..4 (static_overlay blend 3, unlit) bands 12-34 u deep at the top of stone wall
          faces in _zone() (under a coping, a string course or a roof edge, at a set-back or an open top), GRIME_OFF 1.35 u off the
          face (leaks 0.7: they start under the same coping), the band's foot 56 u or more over the ground (over the foot moss).
  Flags (round 5): MV_FLOOR=0, MV_FLOOR_DRIFT=0, MV_GRIME=0 off; MV_FLOOR_TRIS / MV_GRIME_TRIS caps (24000 / 14000);
  MV_FLOOR_HMAX (160: a floor at most this far over the ground); MV_FLOOR_DRIFTS (260).
  (R6 review) grime quads keep off the registered kit props (W.PL: the quoins stand 0.85-1.85 u proud of the face, coplanar with a
  band at GRIME_OFF); MV_GRIME_PROPS=0 off.
  MARKS   (round 6, J5: V2 / V9 / V10 / V17) build_marks(W), after mv_dress_mil (mv_litter.build_mud calls it): road ruts with wet
          treads, a grass crown and rut puddles; vehicle tracks and oil; sandbag sand spill; scorch under craters / wrecks / fires;
          bullet pocking near the flags; plaster damage on the school and shrine. See the section at the end of this file for the
          rules and the flags (MV_OVL_MARKS=0 all off).
AO overlays under arches (de_anubis ao_arch01/02) were looked at and left out: they are lightmappedgeneric F_OVERLAY materials (not
static_overlay) and doorways are not marked in the stone mask; a later pass can add them with the gopura data.
AI-generated (Claude) for skink52, 21 Dec 2026. Unit tested offline against the gen-5 map's stone and terrain; not compiled, not seen in game.
"""
import math, os, zlib
import numpy as np
import layout as L
from noise import cross
import mv_placecheck as PCK
import vmesh

GROUND_DIRT = 'materials/shared_base/overlay/overlay_ground_border_dirt_01.vmat'
GROUND_LEAVES = 'materials/shared_base/overlay/overlay_ground_border_leaves_01.vmat'
LEAKS = ['materials/de_inferno/decals/inferno_trim_decal_leakage_01.vmat', 'materials/de_inferno/decals/inferno_trim_decal_leakage_01_b.vmat',
         'materials/de_inferno/decals/inferno_trim_decal_leakage_01_c.vmat']
MOSS = 'materials/shared_base/decals/moss/moss_decal_01a.vmat'
# the real colour texture sizes (vtexread, 21 Dec 2026): written uvs are in repeats, so these only feed Hammer's face parameters
for _m, _s in ((GROUND_DIRT, (2048, 512)), (GROUND_LEAVES, (2048, 512)), (MOSS, (2048, 2048))) + tuple((m, (1024, 1024)) for m in LEAKS):
    vmesh.TEX_SIZE[_m] = _s
MOSS_ROWS = [(0.47, 0.665, 5.0), (0.74, 1.0, 3.9)]       # (v top, v bottom (the dense ground line), width / height) in the atlas
FLAT_SKIP = ((1600.0, 1029.0, 24.0), (1841.35, 1052.0, 628.0))      # (playtest 10 review) a wall-foot moss in one plane with a causeway stone, two grime bands in one plane (check_world 15, 335 and 152 u2): left out
def _flat_skip(V, kind):
    hit = any(np.linalg.norm(np.clip(np.array(q), V.min(0), V.max(0)) - np.array(q)) < 4.0 for q in FLAT_SKIP)
    if hit: STATS['flat_skip'] = STATS.get('flat_skip', []) + [kind]
    return hit
LEAK_V = (0.33, 1.0)                                       # the streak part of the trim leakage atlas (above it: a plaster trim band)

ON = os.environ.get('MV_OVERLAY', '1') != '0'
KIND_ON = {k: os.environ.get('MV_OVL_' + k.upper(), '1') != '0' for k in ('ground', 'leak', 'moss')}
BAKE = os.environ.get('MV_OVL_BAKE', '0') == '1'
MOAT_BAND = os.environ.get('MV_OVL_MOAT_BAND', '0') == '1'      # (round 3) dry(): the moat test only in the moat band (strips: off = as round 2)
G_OFF, LEAK_OFF, MOSS_OFF = 1.3, 0.7, 1.1                 # u off the terrain mesh / the face (ground: along the strip's normal)
MOSS_MOAT_BAND = os.environ.get('MV_OVL_MOSS_MOAT_BAND', '1') != '0'   # (round 3e) moss: the moat test only in its band (0: as round 2)
U_RELAX = None                                             # (review) see ground_strips' u: None = one u per column for all rows
XF_OFF = 0.75                                              # (review) a crossfading run over its neighbour, along the normal (ZF_D is 0.5)
STATS = dict(ground_strips=0, ground_quads=0, ground_wet=0, ground_on_stone=0, ground_overlap=0, ground_folded=0, leaks=0, leak_quads=0, leak_tries=0, moss=0, moss_quads=0, moss_tries=0,
             meshes=0, tris=0, outline_cells=0)


# ---------------------------------------------------------------- terrain mesh height (upper bound)
def mesh_hi(x, y): return mesh_z(x, y, True)


_TER = [None, {}]      # the World's vmapgen.Terrain (W.T: the grid the terrain mesh was written from) and its tile grids


def grid_z(x, y, hi=True):
    """the terrain mesh's own height at (x, y) from W.T's tile grids (edge-lerped T-junctions included): the higher (hi) / lower of the
    two triangle splits of the quad (which diagonal CS2 picks is not known); points outside the tiles: nan"""
    T, cache = _TER
    x = np.atleast_1d(np.asarray(x, float)); y = np.atleast_1d(np.asarray(y, float)); out = np.full(x.shape, np.nan)
    x0, y0 = min(k[0] for k in T.tiles), min(k[1] for k in T.tiles); t_ = T.tile
    kx = np.floor((x - x0) / t_) * t_ + x0; ky = np.floor((y - y0) / t_) * t_ + y0
    if len(x) == 1: parts = [slice(None)]
    else:                                                 # the points of each tile together (one sort, not one mask per tile)
        kid = kx * 1048576.0 + ky; by = np.argsort(kid, kind='stable'); parts = np.split(by, np.nonzero(np.diff(kid[by]))[0] + 1) if len(x) else []
    for m in parts:
        key = (int(kx[m][0]), int(ky[m][0]))
        if key not in T.tiles: continue
        if key not in cache: cache[key] = T.grid(*key)
        X, Y, Z = cache[key]; r = T.tiles[key]; n = X.shape[0] - 1
        fx = (x[m] - key[0]) / r; fy = (y[m] - key[1]) / r
        i = np.clip(np.floor(fx).astype(int), 0, n - 1); j = np.clip(np.floor(fy).astype(int), 0, n - 1); u = fx - i; v = fy - j
        h00, h10, h01, h11 = Z[i, j], Z[i + 1, j], Z[i, j + 1], Z[i + 1, j + 1]
        a_ = np.where(u >= v, h00 + u * (h10 - h00) + v * (h11 - h10), h00 + v * (h01 - h00) + u * (h11 - h01))
        b_ = np.where(u + v <= 1, h00 + u * (h10 - h00) + v * (h01 - h00), h11 + (1 - u) * (h01 - h11) + (1 - v) * (h10 - h11))
        out[m] = a_ if hi == 'a' else b_ if hi == 'b' else np.maximum(a_, b_) if hi else np.minimum(a_, b_)
    return out


def mesh_z(x, y, hi=True):
    """W.T's grid when the World has one (grid_z), else an estimate. hi: the highest the terrain MESH can be at points (x, y): layout.height at the corners of the terrain cell, both triangle splits, at
    the tile's own cell size and at its coarsest neighbour's (shared edges of a finer tile follow the coarser one); max of all"""
    import mv_terrain as TER
    x = np.atleast_1d(np.asarray(x, float)); y = np.atleast_1d(np.asarray(y, float))
    if _TER[0] is not None:
        # hi: the split the vmap's quads give when fanned from their first corner (grid_sheet [a, b, c, d]: diagonal (i+1, j)-(i, j+1));
        # against the gen-5 map's own triangles (mv_shots / check_play read it that way) it is exact: p99 0.00 u over 2,486 points,
        # where the higher split floated 1.4 u at p90, 5.5 u at p99. lo: the lower of both
        g = grid_z(x, y, 'b' if hi else False)
        if np.isfinite(g).all(): return g
    out = np.full(x.shape, -np.inf if hi else np.inf)
    tx = np.floor(x / 512.0) * 512.0 + 256.0; ty = np.floor(y / 512.0) * 512.0 + 256.0
    cs = np.empty(x.shape); cn = np.empty(x.shape); memo = {}
    for k in range(len(x)):
        key = (tx[k], ty[k])
        if key not in memo:
            memo[key] = (TER._tile_cs(*key), max(TER._tile_cs(key[0] + i * 512.0, key[1] + j * 512.0) for i in (-1, 0, 1) for j in (-1, 0, 1)))
        cs[k], cn[k] = memo[key]
    for c in (cs, cn):
        x0 = np.floor(x / c) * c; y0 = np.floor(y / c) * c; u = (x - x0) / c; v = (y - y0) / c
        h00 = L.height(x0, y0); h10 = L.height(x0 + c, y0); h01 = L.height(x0, y0 + c); h11 = L.height(x0 + c, y0 + c)
        a_ = np.where(u >= v, h00 + u * (h10 - h00) + v * (h11 - h10), h00 + v * (h01 - h00) + u * (h11 - h01))
        b_ = np.where(u + v <= 1, h00 + u * (h10 - h00) + v * (h01 - h00), h11 + (1 - u) * (h01 - h11) + (1 - v) * (h10 - h11))
        out = np.maximum(out, np.maximum(a_, b_)) if hi else np.minimum(out, np.minimum(a_, b_))
    return np.maximum(out, L.height(x, y)) if hi else np.minimum(out, L.height(x, y))


def dry(x, y, g=None, moat_band=None):
    """not in the river, the paddies or a wet moat reach. moat_band (round 3): test the moat only in its band (None: MOAT_BAND)"""
    x = np.atleast_1d(np.asarray(x, float)); y = np.atleast_1d(np.asarray(y, float))
    g = L.height(x, y) if g is None else g
    ok = (g > L.WATER_Z + 8.0) & (L.water_dist(x, y) > L.RIVER_HW + 12.0) & ~L.in_paddies(x, y) & (L.karst_dist(x, y) > 8.0)
    if getattr(L, 'RING', None) is not None and hasattr(L, 'moat_level'):
        try:
            lev = L.moat_level(x, y)[0]
            # (round 3) moat_level gives the nearest reach's level for ANY point, not only in the moat band: every ground point under
            # that level reads as moat water anywhere in the valley (gen-5 test: 345 of the 457 trees inside the FOOT line; the ground
            # strips drop 11,609 quads as wet with it, 4,629 without). Only the band (and 40 u round it) is moat. mv_litter always tests
            # the band; the strips keep the old test unless MV_OVL_MOAT_BAND=1 (it adds ~18,000 strip quads: coordinator's call)
            wet = np.isfinite(lev) & (g < lev + 6.0)
            if (MOAT_BAND if moat_band is None else moat_band) and hasattr(L, 'moat_band') and hasattr(L, 'ring_dist'):
                d0, d1 = L.moat_band(); rd = L.ring_dist(x, y)
                wet &= (rd > d0 - 40.0) & (rd < d1 + 40.0)
            ok &= ~wet
        except Exception:
            pass
    return ok


def fbm1(s, seed, scale):
    """smooth 1-D noise in [-1, 1] along an arc length"""
    r = np.random.RandomState(seed); ph = r.uniform(0, 2 * np.pi, 3)
    return (0.55 * np.sin(s / scale + ph[0]) + 0.3 * np.sin(s / (scale * 0.43) + ph[1]) + 0.15 * np.sin(s / (scale * 0.19) + ph[2]))


# ---------------------------------------------------------------- mesh collector
class Collector:
    """pieces (verts, quads, uvs, mat, tint) per 1024-u cell -> one non-solid, unshadowed, vis-excluded mesh per cell"""
    def __init__(self): self.cells = {}

    def add(self, V, F, UV, mat, tint=None, key=None):
        V = np.asarray(V, float)
        T = np.ones((len(V), 4)) if tint is None else np.asarray(tint, float)
        # (round 3e) only the vertices the faces use: a strip allocates a quad's corners before its fold tests and _grid_faces keeps
        # every grid point when it drops a folded quad, so a piece could carry vertices no face uses. polymesh_open gives such a vertex
        # vertexEdgeIndices 0 (an edge that does not leave it) and no ring: check_mesh 'vertexedge' + 'pinch vertex' on 30 of gen 6's
        # overlay meshes (a malformed half-edge mesh has hung resourcecompiler's map load). Faces and uvs are unchanged
        if not len(F): return
        c = key or (int(V[:, 0].mean() // 1024), int(V[:, 1].mean() // 1024))      # (the cell from every vertex, as before)
        F = [[int(i) for i in q] for q in F]
        used = sorted({i for q in F for i in q})
        if len(used) != len(V):
            STATS['unused_verts'] = STATS.get('unused_verts', 0) + len(V) - len(used)
            re = {o: n for n, o in enumerate(used)}
            V = V[used]; T = T[used]; F = [[re[i] for i in q] for q in F]
        self.cells.setdefault(c, []).append((V, F, UV, mat, T))

    def meshes(self):
        """-> [(polymesh element, n_tris)] (also what the tests check)"""
        out = []
        for c in sorted(self.cells):
            V, F, UV, M, T = [], [], [], [], []
            for v, f, uv, m, t in self.cells[c]:
                o = len(V); V += [tuple(p) for p in v]; F += [[i + o for i in q] for q in f]; UV += uv; M += [m] * len(f); T += list(t)
            pa = np.zeros((len(V), 4))
            mesh = vmesh.polymesh_open(V, F, M, paint=pa, tint=np.asarray(T, float), uvs=UV, smooth=60.0)
            out.append((mesh, sum(len(q) - 2 for q in F), (V, F, UV, M, T)))
        return out

    def write(self, group):
        n = 0
        for mesh, nt, _ in self.meshes():
            vmesh.mesh_node(mesh, group, bake=BAKE, shadows=False, visexclude=True, physics='none', smoothing=60.0)
            n += 1; STATS['tris'] += nt
        return n


# ---------------------------------------------------------------- ray casts against the solid world meshes
class Faces:
    """the near-vertical triangles of W.view_solids, binned on a 64-u grid, for horizontal ray casts"""
    B = 64.0

    def __init__(self, solids):
        T = np.concatenate([np.asarray(s, float).reshape(-1, 3, 3) for s in solids]) if solids else np.zeros((0, 3, 3))
        if len(T):
            n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); a = np.linalg.norm(n, axis=1)
            ok = a > 1e-6; T, n, a = T[ok], n[ok], a[ok]; n = n / a[:, None]
            k = np.abs(n[:, 2]) < 0.5; T, n = T[k], n[k]
        else:
            n = np.zeros((0, 3))
        self.T, self.N = T, n
        if not len(T): self.idx = {}; return
        lo = np.floor(T[:, :, :2].min(1) / self.B).astype(np.int64); hi = np.floor(T[:, :, :2].max(1) / self.B).astype(np.int64)
        wx = hi[:, 0] - lo[:, 0] + 1; wy = hi[:, 1] - lo[:, 1] + 1; sp = wx * wy
        ti = np.repeat(np.arange(len(T)), sp); st = np.repeat(np.cumsum(sp) - sp, sp); k = np.arange(sp.sum()) - st
        cx = lo[ti, 0] + k % wx[ti]; cy = lo[ti, 1] + k // wx[ti]
        key = cx * 1000003 + cy; o = np.argsort(key, kind='stable'); key = key[o]; ti = ti[o]
        b = np.nonzero(np.diff(key))[0] + 1; s0 = np.concatenate([[0], b]); s1 = np.concatenate([b, [len(key)]])
        self.idx = {int(key[a_]): ti[a_:b_] for a_, b_ in zip(s0, s1)}

    def near(self, pts):
        ks = set()
        for p in pts:
            ks.add(int(math.floor(p[0] / self.B)) * 1000003 + int(math.floor(p[1] / self.B)))
        parts = [self.idx[k] for k in ks if k in self.idx]
        return np.unique(np.concatenate(parts)) if parts else np.zeros(0, np.int64)

    def cast(self, O, d, reach=90.0):
        """rays O (n, 3) along the horizontal unit d (3,) -> (t (n,) nan = miss, normal (n, 3)) of the first face facing the ray"""
        O = np.asarray(O, float); n_ = len(O)
        tt = np.full(n_, np.nan); NN = np.zeros((n_, 3))
        if not len(self.T) or not n_: return tt, NN
        sp = [O[i] + d * s for i in range(n_) for s in (0.0, reach * 0.5, reach)]
        c = self.near(sp)
        if not len(c): return tt, NN
        T = self.T[c]; N = self.N[c]
        fac = (N @ d) < -0.2                                     # faces turned toward the ray
        T, N = T[fac], N[fac]
        if not len(T): return tt, NN
        e1 = T[:, 1] - T[:, 0]; e2 = T[:, 2] - T[:, 0]
        pv = cross(np.broadcast_to(d, e2.shape), e2); det = (e1 * pv).sum(1)
        inv = 1.0 / np.where(np.abs(det) < 1e-9, np.nan, det)
        S = O[:, None, :] - T[None, :, 0]                        # (n, m, 3)
        u = (S * pv[None]).sum(2) * inv[None]
        q = cross(S, e1[None])
        v = (q * d[None, None]).sum(2) * inv[None]
        t = (q * e2[None]).sum(2) * inv[None]
        ok = (u >= -1e-4) & (v >= -1e-4) & (u + v <= 1 + 1e-4) & (t > 0.0) & (t < reach)
        t = np.where(ok, t, np.inf)
        j = np.argmin(t, axis=1); tm = t[np.arange(n_), j]
        hit = np.isfinite(tm)
        tt[hit] = tm[hit]; NN[hit] = N[j[hit]]
        return tt, NN


# ---------------------------------------------------------------- the stone outline (marching squares on the smoothed mask)
def outline(st, h_min=14.0, sigma=1.0):
    """-> list of polylines (k, 2) along the outline of stone standing h_min or more over the ground and reaching down to it, with
    the outward side marked by the field: (pts, closed)"""
    from scipy import ndimage
    zt, zb = st.zt, st.zb
    I, J = np.nonzero(zt > -1e8)
    if not len(I): return [], None
    X = PCK.GX0 + (I + 0.5) * PCK.CELL; Y = PCK.GY0 + (J + 0.5) * PCK.CELL; G = L.height(X, Y)
    wall = ((zt[I, J] - G) > h_min) & (zb[I, J] < G + 6.0)
    M = np.zeros(zt.shape, np.float32); M[I[wall], J[wall]] = 1.0
    STATS['outline_cells'] = int(wall.sum())
    if not wall.any(): return [], M
    i0, i1 = max(I[wall].min() - 4, 0), min(I[wall].max() + 5, zt.shape[0]); j0, j1 = max(J[wall].min() - 4, 0), min(J[wall].max() + 5, zt.shape[1])
    f = ndimage.gaussian_filter(M[i0:i1, j0:j1], sigma)
    segs = _march(f, 0.5)
    lines = _chain(segs)
    out = []
    for pts, closed in lines:
        P = np.array([[PCK.GX0 + (i0 + a + 0.5) * PCK.CELL, PCK.GY0 + (j0 + b + 0.5) * PCK.CELL] for a, b in pts])
        P = _simplify(P, 1.6, closed)
        if len(P) >= 2: out.append((P, closed))
    return out, (f, i0, j0)


def _march(f, lev):
    """marching squares: -> list of ((edge key a, point a), (edge key b, point b)) segments"""
    nx, ny = f.shape
    b = f > lev
    segs = []
    c = b[:-1, :-1].astype(np.int32) | (b[1:, :-1].astype(np.int32) << 1) | (b[1:, 1:].astype(np.int32) << 2) | (b[:-1, 1:].astype(np.int32) << 3)
    I, J = np.nonzero((c > 0) & (c < 15))

    def ep(i, j, e):
        # edges: 0 bottom (i,j)-(i+1,j), 1 right (i+1,j)-(i+1,j+1), 2 top (i,j+1)-(i+1,j+1), 3 left (i,j)-(i,j+1)
        if e == 0: a, bb, key = (i, j), (i + 1, j), ('h', i, j)
        elif e == 1: a, bb, key = (i + 1, j), (i + 1, j + 1), ('v', i + 1, j)
        elif e == 2: a, bb, key = (i, j + 1), (i + 1, j + 1), ('h', i, j + 1)
        else: a, bb, key = (i, j), (i, j + 1), ('v', i, j)
        fa, fb = f[a], f[bb]; t = (lev - fa) / (fb - fa) if fb != fa else 0.5
        return key, (a[0] + (bb[0] - a[0]) * t, a[1] + (bb[1] - a[1]) * t)
    TAB = {1: [(3, 0)], 2: [(0, 1)], 3: [(3, 1)], 4: [(1, 2)], 6: [(0, 2)], 7: [(3, 2)], 8: [(2, 3)], 9: [(2, 0)], 11: [(2, 1)],
           12: [(1, 3)], 13: [(1, 0)], 14: [(0, 3)]}
    for i, j in zip(I.tolist(), J.tolist()):
        k = int(c[i, j])
        if k in (5, 10):
            ctr = (f[i, j] + f[i + 1, j] + f[i + 1, j + 1] + f[i, j + 1]) / 4 > lev
            # saddles: a high centre joins the two high corners (cut off the low ones), a low centre keeps them apart
            pr = ([(0, 1), (2, 3)] if ctr else [(3, 0), (1, 2)]) if k == 5 else ([(3, 0), (1, 2)] if ctr else [(0, 1), (2, 3)])
        else:
            pr = TAB[k]
        for ea, eb in pr: segs.append((ep(i, j, ea), ep(i, j, eb)))
    return segs


def _chain(segs):
    """join segments sharing edge keys into polylines -> [(points, closed)]"""
    adj = {}; P = {}
    for s, ((ka, pa), (kb, pb)) in enumerate(segs):
        adj.setdefault(ka, []).append(s); adj.setdefault(kb, []).append(s); P[ka] = pa; P[kb] = pb
    used = np.zeros(len(segs), bool); out = []
    for s0 in range(len(segs)):
        if used[s0]: continue
        used[s0] = True
        ka, kb = segs[s0][0][0], segs[s0][1][0]
        fwd = [ka, kb]
        for direction in (0, 1):
            cur = fwd[-1] if direction == 0 else fwd[0]
            while True:
                nxt = [s for s in adj.get(cur, ()) if not used[s]]
                if not nxt: break
                s = nxt[0]; used[s] = True
                a_, b_ = segs[s][0][0], segs[s][1][0]
                cur = b_ if a_ == cur else a_
                if direction == 0: fwd.append(cur)
                else: fwd.insert(0, cur)
        closed = len(fwd) > 2 and fwd[0] == fwd[-1]
        pts = [P[k] for k in (fwd[:-1] if closed else fwd)]
        out.append((pts, closed))
    return out


def _simplify(P, tol, closed):
    """Douglas-Peucker (iterative); a closed loop is split at its farthest pair first"""
    if len(P) < 3: return P
    if closed:
        k = int(np.argmax(np.linalg.norm(P - P[0], axis=1)))
        a = _dp(P[:k + 1], tol); b = _dp(np.vstack([P[k:], P[:1]]), tol)
        return np.vstack([a[:-1], b[:-1]])
    return _dp(P, tol)


def _dp(P, tol):
    keep = np.zeros(len(P), bool); keep[0] = keep[-1] = True; stack = [(0, len(P) - 1)]
    while stack:
        a, b = stack.pop()
        if b <= a + 1: continue
        d = P[b] - P[a]; l = np.linalg.norm(d)
        Q = P[a + 1:b] - P[a]
        dist = np.abs(Q[:, 0] * d[1] - Q[:, 1] * d[0]) / l if l > 1e-9 else np.linalg.norm(Q, axis=1)
        k = int(np.argmax(dist))
        if dist[k] > tol: keep[a + 1 + k] = True; stack += [(a, a + 1 + k), (a + 1 + k, b)]
    return P[keep]


def _resample(P, closed, step):
    Q = np.vstack([P, P[:1]]) if closed else P
    seg = np.linalg.norm(np.diff(Q, axis=0), axis=1); s = np.concatenate([[0.0], np.cumsum(seg)])
    n = max(2, int(math.ceil(s[-1] / step)) + 1)
    S = np.linspace(0.0, s[-1], n)
    keep_s = np.unique(np.concatenate([S, s]))                   # keep the simplified corners
    keep_s = keep_s[np.concatenate([[True], np.diff(keep_s) > 2.0])]          # no sliver steps (a corner 0-2 u from a sample)
    if keep_s[-1] < s[-1]: keep_s[-1] = s[-1]
    X = np.interp(keep_s, s, Q[:, 0]); Y = np.interp(keep_s, s, Q[:, 1])
    R = np.stack([X, Y], 1)
    if closed: R = R[:-1]; keep_s = keep_s[:-1]
    return R, keep_s, s[-1]


# ---------------------------------------------------------------- (a) ground contact strips
def _sat(A, B, tol=0.3):
    """two convex polygons (k, 2) overlap by more than tol (separating axis test on every edge normal of both)"""
    for P_ in (A, B):
        e = np.roll(P_, -1, axis=0) - P_
        for nx_, ny_ in zip(-e[:, 1], e[:, 0]):
            l_ = math.hypot(nx_, ny_)
            if l_ < 1e-9: continue
            a_ = (A[:, 0] * nx_ + A[:, 1] * ny_) / l_; b_ = (B[:, 0] * nx_ + B[:, 1] * ny_) / l_
            if a_.max() < b_.min() + tol or b_.max() < a_.min() + tol: return False
    return True


def ground_strips(W, C, rng):
    lines, fld = outline(W.stone)
    if not lines: return
    f, i0, j0 = fld

    def field(p):
        a = (p[:, 0] - PCK.GX0) / PCK.CELL - 0.5 - i0; b = (p[:, 1] - PCK.GY0) / PCK.CELL - 0.5 - j0
        from scipy import ndimage
        return ndimage.map_coordinates(f, [a, b], order=1, mode='constant', cval=0.0)
    claim = {}
    st = W.stone
    jobs = []; npts = 0
    rows = np.array([-8.0, 0.0, 1 / 3, 2 / 3, 1.0])
    for li, (P, closed) in enumerate(lines):
        R, s, tot = _resample(P, closed, 10.0)
        if tot < 48.0 or len(R) < 3: continue
        n_ = len(R)
        # outward normals: per segment, the side where the field falls
        Q = np.vstack([R, R[:1]]) if closed else R
        t_seg = np.diff(Q, axis=0); t_seg /= np.maximum(np.linalg.norm(t_seg, axis=1), 1e-9)[:, None]
        nseg = np.stack([t_seg[:, 1], -t_seg[:, 0]], 1)
        mid = (Q[:-1] + Q[1:]) / 2
        flip = field(mid + nseg * 6.0) > field(mid - nseg * 6.0)
        nseg[flip] *= -1
        if closed: nv = nseg + np.roll(nseg, 1, axis=0)
        else: nv = np.vstack([2.0 * nseg[:1], nseg[:-1] + nseg[1:], 2.0 * nseg[-1:]])
        nl = np.linalg.norm(nv, axis=1); nv = nv / np.maximum(nl, 1e-9)[:, None]
        ca = np.clip(nl / 2.0, 0.62, 1.0)                     # mitre (capped)
        # widths and runs
        seed = 7100 + li
        w0 = float(rng.uniform(26.0, 40.0))
        wv = w0 * (1.0 + 0.22 * fbm1(s, seed, 40.0)) * ca          # narrower round a sharp corner (a mitred fan smeared the leaves)
        runs = []; a = 0.0; k = int(rng.randint(2))
        near_w = float(np.mean(L.water_dist(R[:, 0], R[:, 1]))) < L.RIVER_HW + 300.0
        while a < tot - 1.0:
            ln = float(rng.uniform(160.0, 420.0)); b = min(tot, a + ln)
            if tot - b < 80.0: b = tot
            mat = GROUND_DIRT if (k % 2 == 1 or (near_w and rng.uniform() < 0.5)) else GROUND_LEAVES
            runs.append((a, b, mat)); a = b; k += 1
        for ri, (a, b, mat) in enumerate(runs):
            lo, hi = (a - 14.0 if ri > 0 else a), (b + 14.0 if ri < len(runs) - 1 else b)
            sel = np.nonzero((s >= lo - 1e-6) & (s <= hi + 1e-6))[0]
            whole = closed and len(runs) == 1                    # a closed loop in one run: no ends, its last quad wraps to the first point
            ss = s[sel]
            if whole: sel = np.append(np.arange(n_), 0); ss = np.append(s, tot)
            if len(sel) < 2: continue
            taper = np.ones(len(sel))
            if not whole:                                        # every run end tapers (a closed loop of several runs: a tapered break at s = 0)
                for e_ in (lo, hi): taper = np.minimum(taper, np.clip(np.abs(ss - e_) / 28.0, 0.0, 1.0))
            # (review) the width narrows at open ends only; at a crossfade both runs keep the same vertices (alpha fades them), so
            # the overlap is two parallel sheets XF_OFF apart: with each run's own narrowing their quads crossed at a slant there
            # (mv_placecheck 15 measures plane distance, 0.37 u in the gen-5 test)
            tw = np.ones(len(sel))
            if not whole:
                for e_, xf in ((lo, ri > 0), (hi, ri < len(runs) - 1)):
                    if not xf: tw = np.minimum(tw, np.clip(np.abs(ss - e_) / 28.0, 0.0, 1.0))
            ww = wv[sel] * (0.25 + 0.75 * tw)
            # vertices: rows across (inner 8 u under the stone, the outline, then 3 out to the width)
            pts = []
            for r in rows:
                d = np.full(len(sel), r) if r < 0 or r == 0.0 else r * ww
                pts.append(R[sel] + nv[sel] * d[:, None])
            pts = np.stack(pts, 1)                               # (m, 5, 2)
            # tint: a little variation per run (dirtier / lighter), alpha 0 at the outer edge of a tapered end
            tv = float(rng.uniform(0.82, 1.0))
            jobs.append(dict(li=li, ri=ri, sel=sel, ss=ss, taper=taper, flat=pts.reshape(-1, 2), mat=mat, tv=tv, w0=w0, R=R, nv=nv, n_=n_, closed=closed))
            npts += len(sel) * len(rows)
    # every vertex's heights in one go (layout.height costs ~20 ms a call whatever its size)
    if not jobs: return
    FL = np.concatenate([j['flat'] for j in jobs])
    # each vertex on the terrain mesh + G_OFF (1.3 u: over a convex crease between a quad's corners, 10 x 12 u apart, 1.0 u let 0.8 %
    # of the gen-5 samples come within 0.5 u; a max of neighbour samples instead floated the strips 2-19 u on slopes)
    ZH = mesh_hi(FL[:, 0], FL[:, 1])
    e_ = 4.0                                                       # (review) the terrain mesh's normal z at each vertex (>= 0.3)
    gx_ = (mesh_hi(FL[:, 0] + e_, FL[:, 1]) - mesh_hi(FL[:, 0] - e_, FL[:, 1])) / (2 * e_)
    gy_ = (mesh_hi(FL[:, 0], FL[:, 1] + e_) - mesh_hi(FL[:, 0], FL[:, 1] - e_)) / (2 * e_)
    NZ = np.clip(1.0 / np.sqrt(1.0 + gx_ ** 2 + gy_ ** 2), 0.3, 1.0)
    GQ = L.height(FL[:, 0], FL[:, 1]); DQ = dry(FL[:, 0], FL[:, 1], GQ)
    ci = np.clip(((FL[:, 0] - PCK.GX0) / PCK.CELL).astype(int), 0, PCK.GNX - 1); cj = np.clip(((FL[:, 1] - PCK.GY0) / PCK.CELL).astype(int), 0, PCK.GNY - 1)
    OV_ = st.zt[ci, cj] > GQ + 1.5                       # over other stone (a deck, a step, another block): its cell stands over the ground
    o_ = 0
    vrow = np.array([1.0, 0.93, 0.62, 0.31, 0.0])
    for jb in jobs:
        li, ri, sel, ss, taper, mat, tv, w0, R, nv, n_, closed = (jb[k] for k in ('li', 'ri', 'sel', 'ss', 'taper', 'mat', 'tv', 'w0', 'R', 'nv', 'n_', 'closed'))
        m_ = len(sel) * len(rows); sl = slice(o_, o_ + m_); o_ += m_
        V3 = np.concatenate([jb['flat'], ZH[sl][:, None]], 1).reshape(len(sel), len(rows), 3)
        # (review) the offsets are measured along the strip's own normal, not straight up: mv_placecheck 15 measures plane distance
        # along the normal (ZF_D 0.5), so a vertical 1.3 / 0.6 u fell under it on slopes (a crossfade over 34 degrees, the terrain over
        # 67): 40 cells of the gen-5 test failed. Vertical lift = offset / nz (nz >= 0.3: at most 4.3 / 6.7 u on the steepest strips)
        # (nz from the terrain mesh's slope at each vertex, so two crossfading runs lift a shared vertex alike)
        V3[:, :, 2] += (G_OFF + (XF_OFF if ri % 2 else 0.0)) / NZ[sl].reshape(len(sel), len(rows))
        dq = DQ[sl].reshape(len(sel), len(rows)); over = OV_[sl].reshape(len(sel), len(rows))
        # (review) one u per column for every row, from the mean length of the visible rows (outline to outer edge). u per row from
        # that row's own length drifted apart row to row (the outer row is longer round every convex corner): by a few corners each
        # quad's outer edge was 0.3-0.5 of a repeat (600-1000 texels) along from its inner edge, a shear that drew the leaves as the
        # long streaks in the ground_temple render. A corner now stretches only its own quads
        dlr = np.linalg.norm(np.diff(V3[:, :, :2], axis=0), axis=2)                    # (m - 1, rows)
        dl = dlr[:, 1:].mean(1)                                                         # (m - 1,)
        U = np.repeat((ss[0] + np.concatenate([[0.0], np.cumsum(dl)]))[:, None] / (4.0 * w0), len(rows), axis=1)
        if U_RELAX is not None:                       # each row's own extra length, leaking away (U_RELAX per sample): no drift
            D = np.zeros(len(rows))
            for i_ in range(len(dl)):
                D = D * U_RELAX + (dlr[i_] - dl[i_]); U[i_ + 1] += D / (4.0 * w0)
        if True:
            Vl, Fl, UVl, Tl = [], [], [], []
            vid = {}; acc = {}                                   # acc: this strip's accepted pieces per 16-u cell (the fold test)
            dR = R[sel[1:]] - R[sel[:-1]]; nvs = nv[sel[:-1]]
            sgn = 1.0 if float((dR[:, 0] * nvs[:, 1] - dR[:, 1] * nvs[:, 0]).sum()) >= 0 else -1.0     # (along x out).z over the run

            def vtx(i, r):
                if (i, r) not in vid:
                    vid[(i, r)] = len(Vl); Vl.append(V3[i, r]); Tl.append((tv, tv, tv, float(min(1.0, 0.2 + taper[i]))))
                return vid[(i, r)]
            for i in range(len(sel) - 1):
                if sel[i + 1] != sel[i] + 1 and not (closed and sel[i] == n_ - 1 and sel[i + 1] == 0): continue
                if not (dq[i, 1:].all() and dq[i + 1, 1:].all()): STATS['ground_wet'] += 1; continue
                if over[i, 2:].any() or over[i + 1, 2:].any(): STATS['ground_on_stone'] += 1; continue
                # claim: the cells of this quad outside the stone (the outline row on: review, two lines' strips met over their inner
                # rows, coplanar, mv_placecheck 15); the same line may share a cell only with its next two samples (and its own
                # crossfade, same sample): an inside corner's quads 3-6 samples apart overlapped
                cells = set()
                for r in (1, 2, 3, 4):
                    for p in (V3[i, r], V3[i + 1, r], (V3[i, r] + V3[i + 1, r]) / 2):
                        cells.add((int(p[0] // 8.0), int(p[1] // 8.0)))
                gi = sel[i]
                clash = False
                for cc in cells:
                    o = claim.get(cc)
                    if o is None: continue
                    dg = abs(o[1] - gi); dg = min(dg, n_ - dg) if closed else dg
                    if o[0] != li or dg > 2: clash = True; break
                if clash: STATS['ground_overlap'] += 1; continue
                for cc in cells: claim.setdefault(cc, (li, gi))
                for r in range(len(rows) - 1):
                    a0, a1, b1, b0 = vtx(i, r), vtx(i + 1, r), vtx(i + 1, r + 1), vtx(i, r + 1)
                    q = [a0, a1, b1, b0]
                    uv = [(U[i, r], vrow[r]), (U[i + 1, r], vrow[r]), (U[i + 1, r + 1], vrow[r + 1]), (U[i, r + 1], vrow[r + 1])]
                    # wound once per strip (rows run outward, so along x out is up on one side of the line only); a quad that comes
                    # out the other way is folded (a tight inside corner): dropped, never flipped (a flipped quad breaks the mesh)
                    nrm = np.cross(Vl[a1] - Vl[a0], Vl[b0] - Vl[a0]); nr2 = np.cross(Vl[b0] - Vl[b1], Vl[a1] - Vl[b1])   # both triangles
                    if nrm[2] * sgn <= 0.3 * np.linalg.norm(nrm) or nr2[2] * sgn <= 0.3 * np.linalg.norm(nr2): STATS['ground_folded'] += 1; continue
                    if sgn < 0: q = q[::-1]; uv = uv[::-1]
                    # (review) a dart-shaped (concave) quad round a corner: fanned from its first corner (as the compiler and
                    # mv_placecheck do) its two triangles overlapped each other (coplanar: mv_placecheck 15). Split it at its reflex
                    # corner instead; two reflex corners: dropped
                    Q2 = np.array([Vl[j][:2] for j in q]); e = np.roll(Q2, -1, axis=0) - Q2
                    cz = e[:, 0] * np.roll(e, 1, axis=0)[:, 1] - e[:, 1] * np.roll(e, 1, axis=0)[:, 0]     # <= 0 at a convex corner (CCW)
                    rf = np.nonzero(cz > 1e-6)[0]
                    if len(rf) == 0: pf, pu = [q], [uv]
                    elif len(rf) == 1:
                        k0 = int(rf[0]); o4 = [(k0 + d_) % 4 for d_ in range(4)]
                        pf = [[q[o4[0]], q[o4[1]], q[o4[2]]], [q[o4[0]], q[o4[2]], q[o4[3]]]]
                        pu = [[uv[o4[0]], uv[o4[1]], uv[o4[2]]], [uv[o4[0]], uv[o4[2]], uv[o4[3]]]]
                    else: STATS['ground_folded'] += 1; continue
                    # (review) a fold: round an inside corner the rows cross, and once the flipped quad is dropped its neighbours
                    # still lie over each other (same plane: mv_placecheck 15, 24 cells of the gen-5 test). A piece overlapping an
                    # earlier piece of this strip that shares no vertex with it is dropped (separating axes; both are convex)
                    pp = [np.array([Vl[j][:2] for j in f_]) for f_ in pf]
                    lo2 = np.min([p_.min(0) for p_ in pp], axis=0); hi2 = np.max([p_.max(0) for p_ in pp], axis=0)
                    gk = {(a_, b_) for a_ in range(int(lo2[0] // 16), int(hi2[0] // 16) + 1) for b_ in range(int(lo2[1] // 16), int(hi2[1] // 16) + 1)}
                    hit_ = False
                    for gk_ in gk:
                        for (f2, p2) in acc.get(gk_, ()):
                            if any(j in f2 for f_ in pf for j in f_): continue
                            if any(_sat(p_, p2) for p_ in pp): hit_ = True; break
                        if hit_: break
                    if hit_: STATS['ground_fold_overlap'] = STATS.get('ground_fold_overlap', 0) + 1; continue
                    if len(pf) == 2: STATS['ground_darts'] = STATS.get('ground_darts', 0) + 1
                    for f_, p_ in zip(pf, pp):
                        for gk_ in gk: acc.setdefault(gk_, []).append((set(f_), p_))
                    Fl += pf; UVl += pu
            if Fl:
                C.add(np.array(Vl), Fl, UVl, mat, tint=np.array(Tl))
                STATS['ground_strips'] += 1; STATS['ground_quads'] += len(Fl)


# ---------------------------------------------------------------- wall faces (vines' edge finder, any height)
def face_spots(st, h_min):
    """-> [(x, y, top z, ground z, (nx, ny), bottom z)] wall-face cells whose stone stands h_min over the ground (mv_vines.edges's rule)"""
    import mv_vines as V
    if h_min >= 150.0: return V.edges(st)
    zt, zb = st.zt, st.zb
    I, J = np.nonzero(zt > -1e8)
    X = PCK.GX0 + (I + 0.5) * PCK.CELL; Y = PCK.GY0 + (J + 0.5) * PCK.CELL
    G = L.height(X, Y)
    tall = (zt[I, J] - G) > h_min
    I, J, X, Y, G = I[tall], J[tall], X[tall], Y[tall], G[tall]
    out = []
    for di, dj in ((3, 0), (-3, 0), (0, 3), (0, -3)):
        i2 = np.clip(I + di, 0, PCK.GNX - 1); j2 = np.clip(J + dj, 0, PCK.GNY - 1)
        g2 = L.height(PCK.GX0 + (i2 + 0.5) * PCK.CELL, PCK.GY0 + (j2 + 0.5) * PCK.CELL)
        i1 = np.clip(I + di // 3, 0, PCK.GNX - 1); j1 = np.clip(J + dj // 3, 0, PCK.GNY - 1)
        g1 = L.height(PCK.GX0 + (i1 + 0.5) * PCK.CELL, PCK.GY0 + (j1 + 0.5) * PCK.CELL)
        k = np.nonzero((zt[i2, j2] < g2 + 12.0) & (zt[i1, j1] < g1 + 12.0))[0]
        for q in k:
            out.append((float(X[q]) + di / 3 * PCK.CELL * 0.5, float(Y[q]) + dj / 3 * PCK.CELL * 0.5, float(zt[I[q], J[q]]), float(G[q]),
                        (di / 3.0, dj / 3.0), float(zb[I[q], J[q]])))
    return out


def thin(pts, sp, rng):
    """greedy Poisson thinning per facing in a random order (mv_vines.thin with a fixed spacing function)"""
    order = rng.permutation(len(pts)); kept = []; grid = {}
    for k in order:
        p = pts[k]; d = sp(p); cx, cy = int(p[0] // 256), int(p[1] // 256); ok = True
        for a in range(cx - 1, cx + 2):
            for b in range(cy - 1, cy + 2):
                for q in grid.get((p[4], a, b), ()):
                    if math.hypot(p[0] - q[0], p[1] - q[1]) < max(d, sp(q)): ok = False; break
                if not ok: break
            if not ok: break
        if ok: kept.append(p); grid.setdefault((p[4], cx, cy), []).append(p)
    return kept


def in_temple(x, y): return math.hypot(x - L.TEMPLE[0], y - L.TEMPLE[1]) < L.TEMPLE_FOOT + 300.0


def _face_frame(FC, x, y, z, n):
    """the real face behind a wall-face cell: cast at (x, y, z) from 40 u out -> (unit normal (2,), depth to it) or None"""
    n = np.array([n[0], n[1], 0.0]); O = np.array([[x + n[0] * 40.0, y + n[1] * 40.0, z]])
    t, N = FC.cast(O, -n)
    if not np.isfinite(t[0]): return None
    nh = np.array([N[0][0], N[0][1], 0.0]); l = np.linalg.norm(nh)
    if l < 0.85 or abs(N[0][2]) > 0.3: return None
    nh /= l
    if np.dot(nh, n) < 0.6: return None
    return nh, O[0] - n * t[0]                     # face normal (horizontal) and the hit point


# (playtest 10) on the temple the worn slabs' edges stand up to 1.5 u proud of the wall under them, 13-21 u high: a decal's vertices there clear the proudest stone the
# decal can span (its rows are up to 34 u apart), else the slab's face lay 0.15 u in front of the grime (check_world 15). lip: what stands out further is a ledge
WORN_DZ, WORN_LIP = (0.0, 2.5, -2.5, 5.0, -5.0, 8.0, -8.0, 12.0, -12.0, 16.0, -16.0, 21.0, -21.0, 27.0, -27.0), 2.2
def _worn(x, y): return dict(dzs=WORN_DZ, lip=WORN_LIP) if in_temple(x, y) else {}


def _conform(FC, P0, nh, off, tol=6.0, dzs=(0.0, 2.5, -2.5), lip=4.5):
    """vertices P0 (r, c, 3) on/near a face of outward normal nh -> moved onto the face (the most proud of 3 samples 2.5 u apart
    vertically) + off; -> (P, ok (r, c))"""
    r, c, _ = P0.shape
    O = P0.reshape(-1, 3) + nh * 30.0
    best = np.full(len(O), np.inf); t0 = None
    for dz in dzs:
        t, N = FC.cast(O + np.array([0.0, 0.0, dz]), -nh, reach=60.0)
        good = np.isfinite(t) & ((N @ nh) > 0.75)
        if t0 is None: t0 = np.where(good, t, np.nan)
        else: good &= ~(np.isfinite(t0) & (t0 - t > lip))      # a bevel joint, not a coping lip or a string course 4.5 u proud
        best = np.where(good & (t < best), t, best)
    ok = np.isfinite(best) & (np.abs(best - 30.0) < tol)
    P = O - nh[None] * np.where(np.isfinite(best), best - off, 30.0)[:, None]
    return P.reshape(r, c, 3), ok.reshape(r, c)


def _grid_faces(P, UV, nh):
    """quads over a (r, c) grid of points, wound to face nh -> (V, F, UVs)"""
    r, c, _ = P.shape
    V = P.reshape(-1, 3); F = []; U = []
    # one winding for the whole grid (from its overall span), so neighbouring quads never share an edge the same way round
    sgn = 1.0 if np.dot(np.cross(P[0, -1] - P[0, 0], P[-1, 0] - P[0, 0]), nh) >= 0 else -1.0
    for i in range(r - 1):
        for j in range(c - 1):
            q = [i * c + j, i * c + j + 1, (i + 1) * c + j + 1, (i + 1) * c + j]
            uv = [UV[i][j], UV[i][j + 1], UV[i + 1][j + 1], UV[i + 1][j]]
            nrm = np.cross(V[q[1]] - V[q[0]], V[q[3]] - V[q[0]]); nr2 = np.cross(V[q[3]] - V[q[2]], V[q[1]] - V[q[2]])
            if np.dot(nrm, nh) * sgn <= 0.8 * np.linalg.norm(nrm) or np.dot(nr2, nh) * sgn <= 0.8 * np.linalg.norm(nr2): continue        # folded, or tipped over 37 deg off the face (a lip): left out
            if sgn < 0: q = q[::-1]; uv = uv[::-1]
            F.append(q); U.append(uv)
    return V, F, U


def _taken(placed, hp, nh, w, z0, z1):
    """(review) another decal of this kind already on this stretch of face: a wall face cell is found from each grid direction it
    faces, so a diagonal face (the ring's corner walls, the B court) got two leaks / two mosses in one plane, overlapping (mv_placecheck
    15, 22,000 u2 in the gen-5 test). placed: [(hp, nh, w, z0, z1)]"""
    tg = np.array([-nh[1], nh[0], 0.0])
    for hp2, nh2, w2, a2, b2 in placed:
        if float(nh @ nh2) < 0.5 or b2 < z0 - 2.0 or a2 > z1 + 2.0: continue
        d = hp2 - hp
        if abs(float(d[:2] @ nh[:2])) < 10.0 and abs(float(d @ tg)) < (w + w2) / 2.0 + 6.0: return True
    return False


# ---------------------------------------------------------------- (b) leak streaks
def leaks(W, C, FC, rng, budget=320):
    E = face_spots(W.stone, 150.0)
    if not E: return
    keep = thin(E, lambda p: 115.0 if in_temple(p[0], p[1]) else 175.0, rng)
    placed = []
    # (gen 10, check_world 15 Z3) leak strips keep off registered prop faces as grime does (MV_GRIME_PROPS): LEAK_OFF 0.7 u is the
    # face of the tympanum relief tiles (aztec_wall_04_surface_deco_*, back 0.5 u into the course): 4 pairs on C3 gopura_n's
    # pediment, y 1777, 120-262 u2. A strip is cut above the first row inside a tile's bounds + 1 u (dropped under 6 rows; the rng
    # draws of a dropped strip are still taken, so every other leak is unchanged). The tiles come from mv_khmer.KIT_BOXES (W.PL holds
    # the placer's 24-u default box for these stock models, not the tile). MV_LEAK_PROPS=0: as before
    PB = _kit_tiles() if LEAK_PROPS else None
    hit = None
    for (x, y, zt, g, n, zb) in keep:
        if STATS['leaks'] >= budget: break
        if rng.uniform() > (0.75 if in_temple(x, y) else 0.5): continue
        STATS['leak_tries'] += 1
        fr = _face_frame(FC, x, y, zt - 40.0, n)
        if fr is None: continue
        nh, hp = fr
        # the coping / ledge: going down from the top, the first step where the face falls back 1.2 u or more
        zs = np.arange(zt - 2.0, zt - 92.0, -3.0)
        O = np.stack([np.full(len(zs), hp[0] + nh[0] * 40.0), np.full(len(zs), hp[1] + nh[1] * 40.0), zs], 1)
        t, N = FC.cast(O, -nh)
        z0 = None
        for k in range(1, len(zs)):
            if np.isfinite(t[k]) and np.isfinite(t[k - 1]) and t[k] - t[k - 1] > 1.2: z0 = float(zs[k]) - 1.0; break
        if z0 is None:
            k = np.nonzero(np.isfinite(t))[0]
            if not len(k): continue
            z0 = float(zs[k[0]]) - 3.0
        w = float(rng.uniform(40.0, 84.0)); Lk = min(float(rng.uniform(0.3, 0.65)) * (zt - g), 230.0)
        z1 = max(z0 - Lk, g + 64.0)
        if z0 - z1 < 40.0: continue
        if _taken(placed, hp, nh, w, z1, z0): STATS['leak_dupes'] = STATS.get('leak_dupes', 0) + 1; continue
        tg = np.array([-nh[1], nh[0], 0.0])
        cols = np.linspace(-w / 2, w / 2, 5); rows = np.arange(z0, z1 - 0.1, -8.0)
        if rows[-1] > z1 + 1.0: rows = np.append(rows, z1)
        P0 = np.array([[hp + tg * cc + np.array([0.0, 0.0, zz - hp[2]]) for cc in cols] for zz in rows])
        P, ok = _conform(FC, P0, nh, LEAK_OFF, **_worn(x, y))
        if PB is not None:                                     # (gen 10) not on a registered prop's face (the kit tiles)
            hit = _in_tiles(PB, P.reshape(-1, 3)).reshape(ok.shape)
            if hit.any(): STATS['leak_props'] = STATS.get('leak_props', 0) + 1
            g0_ = ok.all(1); m0_ = len(g0_) if g0_.all() else int(np.argmin(g0_))         # the strip's length without the test
            ok = ok & ~hit
        good = ok.all(1)
        m = len(good) if good.all() else int(np.argmin(good))
        if m < 6:
            if PB is not None and hit.any() and m0_ >= 6:      # dropped by the prop test: the draws a placed leak takes, so every
                rng.uniform(0.8, 1.3); rng.uniform(0, 1); rng.uniform(0.38, 0.55); rng.randint(len(LEAKS))   # later leak is as before
            continue
        P = P[:m]; rows = rows[:m]
        s_ = float(rng.uniform(0.8, 1.3)); u0 = float(rng.uniform(0, 1)); du = w / (128.0 * s_)
        vv = LEAK_V[0] + (LEAK_V[1] - LEAK_V[0]) * (z0 - rows) / max(z0 - z1, 1.0)
        UV = [[(u0 + du * (cc + w / 2) / w, float(v)) for cc in cols] for v in vv]
        V, F, U = _grid_faces(P, UV, nh)
        # vertex colour (the material paints it, F_PAINT_VERTEX_COLORS): Valve's leak atlas is pale plaster grey; tinted dark, green-brown,
        # it reads as a water and algae stain. Alpha 0 on the two side columns (a soft edge if the shader takes vertex alpha; unverified)
        T = np.ones((len(rows[:m]), len(cols), 4)); k_ = float(rng.uniform(0.38, 0.55))
        T[:, :, 0] = k_; T[:, :, 1] = k_ * 1.02; T[:, :, 2] = k_ * 0.82; T[:, 0, 3] = 0.0; T[:, -1, 3] = 0.0
        T = T.reshape(-1, 4)
        mat_ = LEAKS[rng.randint(len(LEAKS))]; placed.append((hp, nh, w, z1, z0))
        C.add(V, F, U, mat_, tint=T)
        STATS['leaks'] += 1; STATS['leak_quads'] += len(F)


# ---------------------------------------------------------------- (c) moss at wall feet
def _mrej(k): STATS.setdefault('moss_rej', {}); STATS['moss_rej'][k] = STATS['moss_rej'].get(k, 0) + 1


def moss(W, C, FC, rng, budget=520):
    E = face_spots(W.stone, 50.0)
    if not E: return
    keep = thin(E, lambda p: 150.0 if in_temple(p[0], p[1]) else 240.0, rng)
    placed = []
    # phase 1: draws, the face behind each spot and the decal's foot points (layout.height is ~20 ms a call: asked once, below)
    jobs = []
    for (x, y, zt, g, n, zb) in keep:
        if len(jobs) >= budget * 1.6: break
        if rng.uniform() > 0.6: continue
        # (round 3e) no 'stone reaches the ground' test on the mask here (it was zb > g + 6): the mask's zb is the lowest stone over the
        # cell CENTRE, which a vertical face never covers, so a wall standing on the ground reads its top (or a plinth's) as its
        # bottom; gen 6 dropped 752 of ~900 wall-foot spots that way and placed 0 mosses of 145 tries. _conform below casts every
        # vertex onto the face from 3 u under the ground line up, so a raised deck or a pier's soffit still finds no face and is skipped
        v0, v1, asp = MOSS_ROWS[rng.randint(2)]
        w = float(rng.uniform(70.0, 140.0)); hs = float(rng.uniform(0.95, 1.25))
        STATS['moss_tries'] += 1
        fr = _face_frame(FC, x, y, g + 20.0, n)
        if fr is None: _mrej('face'); continue
        nh, hp = fr
        h = min(w / asp * hs, 52.0, zt - g - 6.0)
        if h < 12.0: _mrej('low'); continue
        if _taken(placed, hp, nh, w, g - 30.0, g + h + 10.0): STATS['moss_dupes'] = STATS.get('moss_dupes', 0) + 1; continue
        placed.append((hp, nh, w, g - 30.0, g + h + 10.0))
        tg = np.array([-nh[1], nh[0], 0.0])
        cols = np.linspace(-w / 2, w / 2, 6)
        base = hp + tg[None] * cols[:, None] + np.array([nh[0], nh[1], 0.0]) * 2.0
        jobs.append((nh, base, h, v0, v1, cols))
    if not jobs: return
    B = np.concatenate([j[1] for j in jobs])
    # (round 3e) the moat test only in the moat band (as mv_litter): moat_level gives every point of the valley its nearest reach's
    # level, so off the band every wall foot under that level read as moat water (gen-6 data: 394 of the ~900 tries)
    GB = L.height(B[:, 0], B[:, 1]); GL = mesh_z(B[:, 0], B[:, 1], hi=False); DR = dry(B[:, 0], B[:, 1], GB, moat_band=MOSS_MOAT_BAND)
    for k, (nh, base, h, v0, v1, cols) in enumerate(jobs):
        if STATS['moss'] >= budget: break
        sl = slice(k * len(cols), (k + 1) * len(cols))
        if not DR[sl].all(): _mrej('wet'); continue
        zb_ = np.minimum(GB[sl], GL[sl]) - 3.0                  # the dense edge just under the ground line (field and mesh), per column
        fr_ = np.linspace(0.0, 1.0, 5)
        P0 = np.array([[np.array([base[j, 0] - nh[0] * 2.0, base[j, 1] - nh[1] * 2.0, zb_[j] + f_ * h]) for j in range(len(cols))] for f_ in fr_])
        P, ok = _conform(FC, P0, nh, MOSS_OFF, **_worn(float(base[0, 0]), float(base[0, 1])))
        if not ok.all(): _mrej('conform'); continue
        UV = [[(float(j) / (len(cols) - 1), v1 - (v1 - v0) * f_) for j in range(len(cols))] for f_ in fr_]
        V, F, U = _grid_faces(P, UV, nh)
        if len(F) < 16: _mrej('folded'); continue                                  # (20 quads: a few folded on a ragged foot is fine, more is not)
        T = np.ones((len(fr_), len(cols), 4)); T[:, 0, 3] = 0.0; T[:, -1, 3] = 0.0; T[-1, :, 3] = 0.0     # soft sides and top (vertex alpha)
        if _flat_skip(np.asarray(V), 'moss'): continue
        C.add(V, F, U, MOSS, tint=T.reshape(-1, 4))
        STATS['moss'] += 1; STATS['moss_quads'] += len(F)


# ---------------------------------------------------------------- (round 5, R6) FLOOR and GRIME: stone-on-stone contact and top grime
# Widmark's "occlusion detail in a cheap overlay" for the inside of the temple and the courts, where GROUND (stone on the terrain)
# does not reach: the clean line where a stone floor (gallery walk, court, terrace, ghat landing) meets a wall or pier, and the clean
# tops of wall faces under copings, string courses and roof edges. Both are found on W.view_solids only (no layout data): a wall
# face is a triangle within 14 deg of vertical; FLOOR: an up-facing face in front of it inside its own height span (a floor), the
# wall 40 u or more over it; GRIME: the top of a face plane (a soffit, a set-back or an open top over it). Stone only (the stone
# mask stands behind the face), never on the terrain (GROUND's), never in the water.
FLOOR_OFF, FLOOR_XF, DRIFT_OFF, GRIME_OFF = 1.3, 0.75, 2.85, 1.35    # u off the floor / the face (leaks 0.7, moss 1.1: >= 0.5 apart)
DRIFT = 'materials/shared_base/overlay/overlay_ground_nature_debris_01.vmat'
GRIMES = [('materials/de_overpass/overlays/top_grime_1.vmat', 8.0), ('materials/de_overpass/overlays/top_grime_2.vmat', 4.0),
          ('materials/de_overpass/overlays/top_grime_3.vmat', 2.0), ('materials/de_overpass/overlays/top_grime_4.vmat', 4.0)]
# (vtexread 21 Dec 2026: 1024 x 128 / 256 / 512 / 256, dense edge at v = 0 (the top); blend mode 3, unlit, no vertex colour)
for _m, _s in ((DRIFT, (1024, 1024)), (GRIMES[0][0], (1024, 128)), (GRIMES[1][0], (1024, 256)), (GRIMES[2][0], (1024, 512)), (GRIMES[3][0], (1024, 256))):
    vmesh.TEX_SIZE[_m] = _s
KIND_ON['floor'] = os.environ.get('MV_FLOOR', '1') != '0'
KIND_ON['drift'] = os.environ.get('MV_FLOOR_DRIFT', '1') != '0'
# (round 6B, gen 8 review: "every pillar foot gets the same brown wedge") the short runs (a pier plinth's sides, under VARY_LEN) vary
# per run, from their own position (the strips' main draws run as before; the drifts after a bare run draw differently): 1 in VARY_SKIP
# left bare, the rest cut back 0-45 % from one end and 0.55-1.1 x as wide; a corner drift between two short runs 1 in 2.
# MV_FLOOR_VARY=0: every run as round 5
FLOOR_VARY = os.environ.get('MV_FLOOR_VARY', '1') != '0'
VARY_LEN, VARY_SKIP, VARY_DRIFT = 170.0, 0.33, 0.5


def _vary_rng(*v):
    return np.random.RandomState(zlib.crc32(('fv' + ' %.0f' * len(v) % tuple(v)).encode()) & 0x7fffffff)
KIND_ON['grime'] = os.environ.get('MV_GRIME', '1') != '0'
FLOOR_TRIS, GRIME_TRIS = int(os.environ.get('MV_FLOOR_TRIS', '24000')), int(os.environ.get('MV_GRIME_TRIS', '14000'))   # caps (R6: +40 k in all)
WALL_NZ = 0.25                                             # |normal z| of a wall face (14 deg off vertical)
FLOOR_HMAX = float(os.environ.get('MV_FLOOR_HMAX', '160'))   # a floor at most this far over the ground (higher: roofs, tower tiers)
DRIFT_MAX = int(os.environ.get('MV_FLOOR_DRIFTS', '260'))     # at most this many debris drifts


class HFaces:
    """the near-horizontal triangles (|nz| >= 0.35) of W.view_solids on a 32-u grid, for vertical ray casts"""
    B = 32.0

    def __init__(self, solids):
        T = np.concatenate([np.asarray(s, float).reshape(-1, 3, 3) for s in solids]) if solids else np.zeros((0, 3, 3))
        if len(T):
            n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); a = np.linalg.norm(n, axis=1)
            ok = a > 1e-6; T, n, a = T[ok], n[ok], a[ok]; n = n / a[:, None]
            k = np.abs(n[:, 2]) >= 0.35; T, n = T[k], n[k]
        else:
            n = np.zeros((0, 3))
        self.T, self.NZ = T, (n[:, 2] if len(n) else np.zeros(0))
        self.idx = {}
        if not len(T): return
        a, b, c = T[:, 0], T[:, 1], T[:, 2]
        self.den = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
        lo = np.floor(T[:, :, :2].min(1) / self.B).astype(np.int64); hi = np.floor(T[:, :, :2].max(1) / self.B).astype(np.int64)
        wx = hi[:, 0] - lo[:, 0] + 1; wy = hi[:, 1] - lo[:, 1] + 1; sp = wx * wy
        ti = np.repeat(np.arange(len(T)), sp); st = np.repeat(np.cumsum(sp) - sp, sp); k = np.arange(sp.sum()) - st
        cx = lo[ti, 0] + k % wx[ti]; cy = lo[ti, 1] + k // wx[ti]
        key = cx * 1000003 + cy; o = np.argsort(key, kind='stable'); key = key[o]; ti = ti[o]
        b_ = np.nonzero(np.diff(key))[0] + 1; s0 = np.concatenate([[0], b_]); s1 = np.concatenate([b_, [len(key)]])
        self.idx = {int(key[i]): ti[i:j] for i, j in zip(s0, s1)}

    def cast(self, P, up, reach):
        """vertical rays from P (n, 3), up (+z) or down, at most reach -> (distance (n,) nan = miss, nz of the face hit (n,))"""
        P = np.asarray(P, float).reshape(-1, 3); n_ = len(P)
        D = np.full(n_, np.nan); NZ = np.zeros(n_)
        if not n_ or not self.idx: return D, NZ
        reach = np.broadcast_to(np.asarray(reach, float), (n_,))
        key = np.floor(P[:, 0] / self.B).astype(np.int64) * 1000003 + np.floor(P[:, 1] / self.B).astype(np.int64)
        o = np.argsort(key, kind='stable'); ks = key[o]
        b_ = np.nonzero(np.diff(ks))[0] + 1; s0 = np.concatenate([[0], b_]); s1 = np.concatenate([b_, [len(ks)]])
        for i0, i1 in zip(s0, s1):
            c = self.idx.get(int(ks[i0]))
            if c is None: continue
            pi = o[i0:i1]
            for c_ in np.array_split(c, max(1, len(c) * len(pi) // 400000 + 1)):
                T = self.T[c_]; den = self.den[c_]; px = P[pi, 0][:, None]; py = P[pi, 1][:, None]
                a, b, cc = T[:, 0], T[:, 1], T[:, 2]
                with np.errstate(divide='ignore', invalid='ignore'):
                    l1 = ((b[:, 1] - cc[:, 1]) * (px - cc[:, 0]) + (cc[:, 0] - b[:, 0]) * (py - cc[:, 1])) / den
                    l2 = ((cc[:, 1] - a[:, 1]) * (px - cc[:, 0]) + (a[:, 0] - cc[:, 0]) * (py - cc[:, 1])) / den
                l3 = 1.0 - l1 - l2
                ins = (l1 >= -1e-6) & (l2 >= -1e-6) & (l3 >= -1e-6)
                z = l1 * a[:, 2] + l2 * b[:, 2] + l3 * cc[:, 2]
                d = (z - P[pi, 2][:, None]) if up else (P[pi, 2][:, None] - z)
                ok = ins & (d >= (1e-3 if up else -1e-3)) & (d <= reach[pi][:, None])
                d = np.where(ok, d, np.inf); j = np.argmin(d, axis=1); dm = d[np.arange(len(pi)), j]
                hit = np.isfinite(dm) & ~(np.isfinite(D[pi]) & (D[pi] <= dm))
                D[pi[hit]] = dm[hit]; NZ[pi[hit]] = self.NZ[c_][j[hit]]
        return D, NZ


def _hcast(FC, O, d, reach):
    """horizontal rays O (n, 3) along their own unit directions d (n, 3) -> t (n,) (nan = miss): Faces.cast in local batches
    (rays grouped by their origin's 64-u cell and their direction to 1 deg)"""
    O = np.asarray(O, float).reshape(-1, 3); d = np.asarray(d, float).reshape(-1, 3); t = np.full(len(O), np.nan)
    if not len(O): return t
    ang = np.round(np.degrees(np.arctan2(d[:, 1], d[:, 0]))).astype(np.int64)
    key = (np.floor(O[:, 0] / 64.0).astype(np.int64) * 1000003 + np.floor(O[:, 1] / 64.0).astype(np.int64)) * 1000 + (ang % 360)
    o = np.argsort(key, kind='stable'); ks = key[o]
    b_ = np.nonzero(np.diff(ks))[0] + 1
    for g in np.split(o, b_):
        dd = d[g].mean(0); dd[2] = 0.0; dd /= max(np.linalg.norm(dd), 1e-9)
        tt, _ = FC.cast(O[g], dd, reach=reach)
        t[g] = tt
    return t


def _stone_behind(st, P, nh, zmin, depth=4.0):
    """the stone mask stands to zmin or higher depth u behind the face at points P (n, 2) of outward normal nh (n, 2)"""
    Q = P - nh * depth
    ci = np.clip(((Q[:, 0] - PCK.GX0) / PCK.CELL).astype(int), 0, PCK.GNX - 1); cj = np.clip(((Q[:, 1] - PCK.GY0) / PCK.CELL).astype(int), 0, PCK.GNY - 1)
    return st.zt[ci, cj] >= zmin


def _wall_samples(FC, step=8.0):
    """sample points on the wall faces (|nz| <= WALL_NZ): -> dict(p (n, 2) on the face, nh (n, 2), s (n,) along the face's tangent,
    zlo / zhi (n,) the face's height span there, w (n,) the sample's share of the face along, tri (n,))"""
    T, N = FC.T, FC.N
    k = np.abs(N[:, 2]) <= WALL_NZ
    T, N, ti = T[k], N[k], np.nonzero(k)[0]
    nh = N[:, :2] / np.maximum(np.linalg.norm(N[:, :2], axis=1), 1e-9)[:, None]
    tg = np.stack([-nh[:, 1], nh[:, 0]], 1)
    S = np.einsum('tkc,tc->tk', T[:, :, :2], tg)                     # (t, 3) along
    smin, smax = S.min(1), S.max(1)
    K = np.maximum(1, np.ceil((smax - smin) / step).astype(int))
    r = np.repeat(np.arange(len(T)), K); st_ = np.repeat(np.cumsum(K) - K, K); j = np.arange(K.sum()) - st_
    ds = (smax - smin)[r] / K[r]; s = smin[r] + (j + 0.5) * ds
    zlo = np.full(len(r), np.inf); zhi = np.full(len(r), -np.inf)
    for a_, b_ in ((0, 1), (1, 2), (2, 0)):
        sa, sb = S[r, a_], S[r, b_]; za, zb_ = T[r, a_, 2], T[r, b_, 2]
        lo_, hi_ = np.minimum(sa, sb), np.maximum(sa, sb)
        m = (s >= lo_ - 1e-6) & (s <= hi_ + 1e-6) & (hi_ - lo_ > 1e-6)
        f = np.where(m, (s - sa) / np.where(np.abs(sb - sa) > 1e-9, sb - sa, 1.0), 0.0)
        z = za + f * (zb_ - za)
        zlo = np.where(m, np.minimum(zlo, z), zlo); zhi = np.where(m, np.maximum(zhi, z), zhi)
    ok = np.isfinite(zlo) & np.isfinite(zhi) & (zhi - zlo > 0.5)
    d0 = np.einsum('tc,tc->t', T[:, 0, :2], nh)
    p = nh[r] * d0[r][:, None] + tg[r] * s[:, None]
    out = dict(p=p, nh=nh[r], s=s, zlo=zlo, zhi=zhi, w=ds, tri=ti[r])
    return {k_: v[ok] for k_, v in out.items()}


def _runs(p, nh, z, w, min_len=20.0, gap=10.0, kind=None):
    """contact samples (points p (n, 2), facings nh, heights z, each covering w along, kind (n,) 0 / 1) -> straight runs: clustered
    by kind, facing (1.5 deg gaps), height (1.5 u), plane offset (1.5 u), then along (gap u) -> [dict(nh (2,), tg (2,), d, z, s0,
    s1, kind)]"""
    out = []
    if not len(p): return out
    kind = np.zeros(len(p), int) if kind is None else np.asarray(kind, int)
    ang = np.degrees(np.arctan2(nh[:, 1], nh[:, 0])) + 1000.0 * kind          # (kinds never share a cluster)

    def split(idx, v, g):
        o = idx[np.argsort(v[idx], kind='stable')]
        b_ = np.nonzero(np.diff(v[o]) > g)[0] + 1
        return np.split(o, b_)
    for ga in split(np.arange(len(p)), ang, 1.5):
        for gz in split(ga, z, 1.5):
            n_ = nh[gz].mean(0); n_ /= max(np.linalg.norm(n_), 1e-9); tg = np.array([-n_[1], n_[0]])
            dd = p @ n_
            for gd in split(gz, dd, 1.5):
                ss = p[gd] @ tg
                lo_ = ss - w[gd] / 2; hi_ = ss + w[gd] / 2
                o = np.argsort(lo_, kind='stable'); lo_, hi_ = lo_[o], hi_[o]
                a0, a1 = lo_[0], hi_[0]
                for x0, x1 in list(zip(lo_[1:], hi_[1:])) + [(np.inf, np.inf)]:
                    if x0 > a1 + gap:
                        if a1 - a0 >= min_len:
                            out.append(dict(nh=n_, tg=tg, d=float(np.median(dd[gd])), z=float(np.median(z[gd])), s0=float(a0), s1=float(a1),
                                            kind=int(kind[gd[0]])))
                        a0, a1 = x0, x1
                    else:
                        a1 = max(a1, x1)
    return out


def _zone(x, y):
    """(R6) where FLOOR and GRIME go: the temple (its courts, galleries, terraces and the ghat: within TEMPLE_FOOT + 300 u of its
    centre) and the B court (its box + 200 u)"""
    x = np.asarray(x, float); y = np.asarray(y, float)
    m = np.hypot(x - L.TEMPLE[0], y - L.TEMPLE[1]) < L.TEMPLE_FOOT + 300.0
    bx = getattr(L, 'B_COURT', None)
    if bx is not None: m |= (x > bx[0] - 200.0) & (x < bx[2] + 200.0) & (y > bx[1] - 200.0) & (y < bx[3] + 200.0)
    return m


_ST = [None]           # the World's stone mask while FLOOR runs (_over_stone)


def _over_stone(X, Y, G=None):
    """GROUND's own 'over other stone' test (ground_strips OV_): the stone mask's cell stands 1.5 u or more over the ground. Its
    strips never lie there, so FLOOR may lie on the terrain mesh there (the walk under a gallery roof, a pier's foot inside it)"""
    st = _ST[0]
    if st is None: return np.zeros(len(X), bool)
    G = L.height(X, Y) if G is None else G
    ci = np.clip(((X - PCK.GX0) / PCK.CELL).astype(int), 0, PCK.GNX - 1); cj = np.clip(((Y - PCK.GY0) / PCK.CELL).astype(int), 0, PCK.GNY - 1)
    return st.zt[ci, cj] > G + 1.5


def _floor_ok(HF, X, Y, f, tol=1.6):
    """floor points (X, Y) near heights f: -> (ok, z): an up-facing world face within tol of f under each point, 2.5 u or more over
    the terrain mesh (a stone floor), or else the terrain mesh itself within tol of f where GROUND never goes (_over_stone); nothing
    solid round it (the first face over it does not face up: not inside a pier, a relief or a wall; none within 6 u); dry"""
    X = np.asarray(X, float); Y = np.asarray(Y, float); f = np.broadcast_to(np.asarray(f, float), X.shape)
    if not len(X): return np.zeros(0, bool), np.zeros(0)
    P = np.stack([X, Y, f + tol + 1.0], 1)
    dz, nz = HF.cast(P, False, 2 * tol + 1.0)
    z = P[:, 2] - dz
    gm = mesh_hi(X, Y); G = L.height(X, Y)
    okh = np.isfinite(dz) & (nz > 0.8)
    okh &= (np.abs(np.where(okh, z, f) - f) <= tol) & (np.where(okh, z, -1e9) > gm + 2.5)
    okt = ~okh & (np.abs(gm - f) <= tol) & _over_stone(X, Y, G)
    ok = okh | okt
    zz = np.where(okh, z, np.where(okt, gm, f))
    du, nu = HF.cast(np.stack([X, Y, zz + 0.3], 1), True, 1200.0)
    ok &= ~(np.isfinite(du) & (nu > 0.3))                          # inside something closed
    ok &= ~(np.isfinite(du) & (du < 6.0))                          # a slot under a low soffit
    ok &= dry(X, Y, np.minimum(zz, G), moat_band=True)
    return ok, zz


def _accept(acc, pp, z, owner, dz=1.5, tol=0.3):
    """(SAT, as the ground strips) the convex piece pp (k, 2) at height z overlaps no accepted piece of another owner within dz"""
    lo2 = pp.min(0); hi2 = pp.max(0)
    for a_ in range(int(lo2[0] // 16), int(hi2[0] // 16) + 1):
        for b_ in range(int(lo2[1] // 16), int(hi2[1] // 16) + 1):
            for (o2, z2, p2) in acc.get((a_, b_), ()):
                if o2 == owner or abs(z2 - z) > dz: continue
                if _sat(pp, p2, tol): return False
    return True


def _claim(acc, pp, z, owner):
    lo2 = pp.min(0); hi2 = pp.max(0)
    for a_ in range(int(lo2[0] // 16), int(hi2[0] // 16) + 1):
        for b_ in range(int(lo2[1] // 16), int(hi2[1] // 16) + 1): acc.setdefault((a_, b_), []).append((owner, z, pp))


def floor_strips(W, C, FC, HF, rng, budget=None):
    """FLOOR: a 12-34 u border strip (overlay_ground_border_dirt_01 / _leaves_01, dense edge at the wall) on stone floors (2.5 u or
    more over the terrain mesh, at most FLOOR_HMAX over the ground) and on the terrain mesh where GROUND never goes (the stone mask
    stands over the ground: the walk under a gallery roof, round the piers) along the foot of every stone wall and pier that stands 30 u or
    more over them, in _zone(); small nature-debris drifts in the inside corners and at a jamb of each gap in a wall line (doorways,
    collapsed bays). -> STATS floor_* / drift_*"""
    budget = FLOOR_TRIS if budget is None else budget
    st = W.stone; _ST[0] = st
    WS = _wall_samples(FC)
    zn = _zone(WS['p'][:, 0], WS['p'][:, 1])
    WS = {k: v[zn] for k, v in WS.items()}
    if not len(WS['s']): return
    # every up-facing level in front of each sample inside its own height span (a sill, a ledge, then the walk floor under them):
    # down-casts from its top, each going on under the face the last one hit (up to 6 levels)
    X = WS['p'][:, 0] + WS['nh'][:, 0] * 4.0; Y = WS['p'][:, 1] + WS['nh'][:, 1] * 4.0
    z0 = WS['zhi'] - 0.3; alive = np.ones(len(X), bool); hi_, hz_ = [], []
    for _ in range(6):
        ii = np.nonzero(alive & (z0 > WS['zlo'] - 7.0))[0]
        if not len(ii): break
        dz, nz = HF.cast(np.stack([X[ii], Y[ii], z0[ii]], 1), False, z0[ii] - WS['zlo'][ii] + 7.0)
        fin = np.isfinite(dz); z_ = z0[ii] - np.nan_to_num(dz); up_ = fin & (nz > 0.8)
        hi_.append(ii[up_]); hz_.append(z_[up_])
        alive[ii[~fin]] = False; z0[ii[fin]] = z_[fin] - 0.5
    idx = np.concatenate(hi_) if hi_ else np.zeros(0, int); f = np.concatenate(hz_) if hz_ else np.zeros(0)
    gm = mesh_hi(X, Y)                                             # the terrain mesh 4 u out
    keep = f > gm[idx] + 2.5
    idx, f = idx[keep], f[keep]; kind = np.zeros(len(idx), int)
    X12 = WS['p'][:, 0] + WS['nh'][:, 0] * 12.0; Y12 = WS['p'][:, 1] + WS['nh'][:, 1] * 12.0
    tt = np.nonzero((WS['zlo'] - 7.0 <= gm) & (gm <= WS['zhi']) & _over_stone(X12, Y12))[0]
    idx = np.concatenate([idx, tt]); f = np.concatenate([f, gm[tt]]); kind = np.concatenate([kind, np.ones(len(tt), int)])
    STATS['floor_samples'] = int(len(idx)); STATS['floor_samples_terrain'] = int(len(tt))
    if not len(idx): return
    P2 = WS['p'][idx]; NH = WS['nh'][idx]
    keep = _stone_behind(st, P2, NH, f + 30.0) & (f - L.height(P2[:, 0], P2[:, 1]) <= FLOOR_HMAX)
    idx, f, P2, NH, kind = idx[keep], f[keep], P2[keep], NH[keep], kind[keep]
    STATS['floor_contacts'] = int(len(idx))
    runs = _runs(P2, NH, f, WS['w'][idx], kind=kind)
    runs.sort(key=lambda r: (-(r['s1'] - r['s0']), r['z'], r['d']))
    STATS['floor_runs'] = len(runs)
    if not runs: return
    # every run's columns (every <= 10 u along), batched: a wall 30 u or more over the floor (not a step, a kerb or a plinth), the
    # room in front of it (a facing wall or pier: at most 0.45 of it), the widest of 1 / 0.7 / 0.5 x the width whose 3 points pass
    S_, B_, RI = [], [], []
    for ri, R_ in enumerate(runs):
        nc = max(2, int(math.ceil((R_['s1'] - R_['s0']) / 10.0)) + 1)
        S = np.linspace(R_['s0'], R_['s1'], nc); S_.append(S); B_.append(R_['nh'][None] * R_['d'] + R_['tg'][None] * S[:, None]); RI.append(np.full(nc, ri))
    S_all = np.concatenate(S_); B_all = np.concatenate(B_); RI = np.concatenate(RI)
    NHc = np.array([r['nh'] for r in runs])[RI]; Zc = np.array([r['z'] for r in runs])[RI]
    ter = np.array([r['kind'] == 1 for r in runs])[RI]
    if ter.any(): Zc[ter] = mesh_hi(B_all[ter, 0] + NHc[ter, 0] * 1.5, B_all[ter, 1] + NHc[ter, 1] * 1.5)
    t_ = _hcast(FC, np.c_[B_all + NHc * 30.0, Zc + 30.0], np.c_[-NHc, np.zeros(len(RI))], 60.0)
    tall = np.isfinite(t_) & (t_ > 22.0) & (t_ < 44.0)            # (a pier's shaft may stand back 14 u from its plinth)            # (30 u: a parapet or a sill counts, a step or a kerb does not)
    tf = _hcast(FC, np.c_[B_all + NHc * 0.5, Zc + 10.0], np.c_[NHc, np.zeros(len(RI))], 80.0)
    W0 = rng.uniform(16.0, 32.0, len(runs))
    wv = np.concatenate([np.clip(W0[ri] * (1.0 + 0.2 * fbm1(S, 9100 + ri, 36.0)), 12.0, 34.0) for ri, S in enumerate(S_)])
    wv = np.where(np.isfinite(tf), np.minimum(wv, 0.45 * np.nan_to_num(tf, nan=1e9)), wv)
    # (the atlas's alpha passes the 0.5 test only in its last ~12 % at the dense edge: v 1 -> 0.5 across the strip, so the visible
    # dirt / leaf line is 5-8 u wide on a floor seen at eye height, not GROUND's 2-4 u: a temple floor is read close up)
    rows = (-4.0, 0.0, 0.5, 1.0); vrow = (1.0, 0.98, 0.78, 0.5)
    wsel = np.zeros(len(RI)); Z = np.repeat(Zc[:, None], 4, 1).astype(float)
    for fr_ in (1.0, 0.7, 0.5):
        ii = np.nonzero((wsel == 0) & tall & (wv * fr_ >= 9.0))[0]
        if not len(ii): continue
        # (the wall-line row is tested 1.5 u out: on the face's own plane the casts graze the wall itself)
        Q = np.concatenate([B_all[ii] + NHc[ii] * np.maximum(r_ * wv[ii] * fr_, 1.5)[:, None] for r_ in rows[1:]])
        ok, zz = _floor_ok(HF, Q[:, 0], Q[:, 1], np.tile(Zc[ii], 3))
        ok = ok.reshape(3, -1).all(0); zz = zz.reshape(3, -1)
        jj = ii[ok]; wsel[jj] = wv[jj] * fr_; Z[jj, 1:] = zz[:, ok].T
    STATS['floor_cols'] = int(len(RI)); STATS['floor_cols_ok'] = int((wsel > 0).sum())
    o0 = np.concatenate([[0], np.cumsum([len(S) for S in S_])])
    acc = {}; ntri = 0
    for cell in C.cells.values():                                  # GROUND's strips: never under or over them (coplanar)
        for V, F, UV, mat, T in cell:
            if mat not in (GROUND_DIRT, GROUND_LEAVES): continue
            V = np.asarray(V, float)
            for q in F: _claim(acc, V[q][:, :2], float(V[q][:, 2].mean()), 'ground')
    for ri, R_ in enumerate(runs):
        sl = slice(o0[ri], o0[ri + 1]); S = S_[ri]; B = B_[ri]; wsr = wsel[sl]; Zr = Z[sl]; good = wsr > 0
        R_['good'] = good; R_['S'] = S
        if good.sum() < 2: continue
        if ntri >= budget: STATS['floor_budget_cut'] = STATS.get('floor_budget_cut', 0) + 1; continue
        n_, tg, s0, s1, w0 = R_['nh'], R_['tg'], R_['s0'], R_['s1'], float(W0[ri])
        # material runs of 160-420 u along (dirt / leaves), crossfaded 24 u (the odd runs FLOOR_XF over the even ones)
        cuts = [s0]; a = s0
        while a < s1 - 1.0:
            a = min(s1, a + float(rng.uniform(160.0, 420.0)))
            if s1 - a < 60.0: a = s1
            cuts.append(a)
        k0 = int(rng.randint(2))
        if FLOOR_VARY and s1 - s0 < VARY_LEN:
            rv = _vary_rng(B[0][0], B[0][1], B[-1][0], B[-1][1])
            if rv.uniform() < VARY_SKIP:
                good = np.zeros_like(good); STATS['floor_vary_bare'] = STATS.get('floor_vary_bare', 0) + 1
            else:
                cut = float(rv.uniform(0.0, 0.45)) * (s1 - s0)
                good = good & ((S >= s0 + cut) if rv.uniform() < 0.5 else (S <= s1 - cut))
                wsr = np.where(wsr > 0, np.maximum(wsr * float(rv.uniform(0.55, 1.1)), 9.0), 0.0)
                STATS['floor_vary_cut'] = STATS.get('floor_vary_cut', 0) + 1
            R_['good'] = good
        up = (tg[0] * n_[1] - tg[1] * n_[0]) > 0                      # columns along tg, rows out along n_: (tg x n_).z
        for mi in range(len(cuts) - 1):
            lo, hi = cuts[mi] - (12.0 if mi > 0 else 0.0), cuts[mi + 1] + (12.0 if mi < len(cuts) - 2 else 0.0)
            mat = GROUND_DIRT if (mi + k0) % 2 else GROUND_LEAVES
            lift = FLOOR_OFF + (FLOOR_XF if mi % 2 else 0.0)
            sel = np.nonzero((S >= lo - 1e-6) & (S <= hi + 1e-6) & good)[0]
            tv = float(rng.uniform(0.74, 0.92))
            if len(sel) < 2: continue
            ends = [e_ for e_, xf in ((lo, mi > 0), (hi, mi < len(cuts) - 2)) if xf]
            Vl, Fl, UVl, Tl = [], [], [], []; vid = {}

            def vtx(i, r):
                if (i, r) not in vid:
                    p_ = B[i] + n_ * (rows[r] if r < 2 else rows[r] * wsr[i])
                    al = min(1.0, 0.2 + min(abs(S[i] - e_) for e_ in ends) / 24.0) if ends else 1.0
                    vid[(i, r)] = len(Vl); Vl.append((p_[0], p_[1], Zr[i, r] + lift)); Tl.append((tv, tv, tv * 0.96, al))
                return vid[(i, r)]
            for a_, b_ in zip(sel[:-1], sel[1:]):
                if b_ != a_ + 1: continue
                for r in range(3):
                    q = [vtx(a_, r), vtx(b_, r), vtx(b_, r + 1), vtx(a_, r + 1)]
                    pp = np.array([Vl[j][:2] for j in q]); zq = float(np.mean([Vl[j][2] for j in q]))
                    zs_ = [Vl[j][2] for j in q]
                    if max(zs_) - min(zs_) > 0.5 * float(np.ptp(pp, axis=0).max()) + 0.5:          # a walk floor: no bank steeper than 1 in 2
                        STATS['floor_steep'] = STATS.get('floor_steep', 0) + 1; continue
                    if not _accept(acc, pp, zq, ri): STATS['floor_overlap'] = STATS.get('floor_overlap', 0) + 1; continue
                    _claim(acc, pp, zq, ri)
                    U = (S[a_] / (4.0 * w0), S[b_] / (4.0 * w0))
                    uv = [(U[0], vrow[r]), (U[1], vrow[r]), (U[1], vrow[r + 1]), (U[0], vrow[r + 1])]
                    if not up: q = q[::-1]; uv = uv[::-1]
                    Fl.append(q); UVl.append(uv)
            if Fl:
                C.add(np.array(Vl), Fl, UVl, mat, tint=np.array(Tl))
                STATS['floor_strips'] = STATS.get('floor_strips', 0) + 1; STATS['floor_quads'] = STATS.get('floor_quads', 0) + len(Fl); ntri += 2 * len(Fl)
    STATS['floor_tris'] = ntri
    if KIND_ON['drift']: _drifts(C, HF, runs, rng, acc)


def _drift(C, HF, K, ax, ay, z, size, rng, acc, owner):
    """one debris drift: a 3 x 3 grid from K along ax (-3 .. size) and ay (-3 .. size), conformed to the floor at z (the rows at -3
    lie in the walls at the floor's height, hidden); a quad whose floor points fail is left out (2 of 4 or more kept) -> quads"""
    a_ = np.array([-3.0, size * 0.5, size]); b_ = np.array([-3.0, size * 0.5, size])
    G = K[None, None] + a_[:, None, None] * ax[None, None] + b_[None, :, None] * ay[None, None]      # (3, 3, 2)
    pp = np.array([G[0, 0], G[2, 0], G[2, 2], G[0, 2]])
    if not _accept(acc, pp, z + DRIFT_OFF, ('drift', owner), dz=0.5): STATS['drift_overlap'] = STATS.get('drift_overlap', 0) + 1; return 0
    ok, zz = _floor_ok(HF, G[:, :, 0].ravel(), G[:, :, 1].ravel(), z)
    du, nu = HF.cast(np.c_[G.reshape(-1, 2), np.full(9, z + 0.3)], True, 1200.0)
    ins = np.isfinite(du) & (nu > 0.3)                             # in a wall or pier: hidden, at the floor's height
    ok = (ok | ins).reshape(3, 3); zz = np.where(ins, z, zz).reshape(3, 3)
    V = np.c_[G.reshape(-1, 2), zz.reshape(-1) + DRIFT_OFF]
    # the debris atlas's dense middle near the corner: the walls' line at uv ~0.3, the far side at ~0.95 (its alpha fades out there)
    u0, v0, sw = float(rng.uniform(0.0, 0.05)), float(rng.uniform(0.0, 0.05)), bool(rng.randint(2))
    fa = lambda x: 0.3 + 0.65 * x / size
    UVg = [[((u0 + fa(b_[j]), v0 + fa(a_[i])) if sw else (u0 + fa(a_[i]), v0 + fa(b_[j]))) for j in range(3)] for i in range(3)]
    up = (ax[0] * ay[1] - ax[1] * ay[0]) > 0
    F, U = [], []
    for i in range(2):
        for j in range(2):
            if not (ok[i, j] and ok[i + 1, j] and ok[i + 1, j + 1] and ok[i, j + 1]): continue
            q = [i * 3 + j, (i + 1) * 3 + j, (i + 1) * 3 + j + 1, i * 3 + j + 1]
            uv = [UVg[i][j], UVg[i + 1][j], UVg[i + 1][j + 1], UVg[i][j + 1]]
            if not up: q = q[::-1]; uv = uv[::-1]
            F.append(q); U.append(uv)
    if len(F) < 2: STATS['drift_floor'] = STATS.get('drift_floor', 0) + 1; return 0
    T = np.ones((9, 4)); T[:, :3] = float(rng.uniform(0.7, 0.9))
    T[:, 3] = [0.25 if (a_[i] >= size or b_[j] >= size) else 1.0 for i in range(3) for j in range(3)]
    C.add(V, F, U, DRIFT, tint=T)
    _claim(acc, pp, z + DRIFT_OFF, ('drift', owner))
    return len(F)


def _drifts(C, HF, runs, rng, acc, cap=None):
    """drifts in the inside corners (two placed runs whose wall lines cross within 12 u of an end of each, at 50-130 deg, each in
    front of the other) and at one jamb of a gap of 40-260 u in a wall line (a doorway, a collapsed bay)"""
    cap = DRIFT_MAX if cap is None else cap
    live = [k for k, r in enumerate(runs) if r.get('good') is not None and r['good'].sum() >= 2]
    ends = {}
    for k in live:
        R_ = runs[k]
        for s_ in (R_['s0'], R_['s1']):
            e = R_['nh'] * R_['d'] + R_['tg'] * s_
            ends.setdefault((int(e[0] // 24), int(e[1] // 24)), []).append(k)
    n = 0; seen = set()
    for k in live:
        A = runs[k]
        for s_ in (A['s0'], A['s1']):
            e = A['nh'] * A['d'] + A['tg'] * s_
            for i in (-1, 0, 1):
                for j in (-1, 0, 1):
                    for b in ends.get((int(e[0] // 24) + i, int(e[1] // 24) + j), ()):
                        if b <= k or (k, b) in seen: continue
                        seen.add((k, b))
                        if n >= cap: continue
                        B_ = runs[b]
                        if abs(A['z'] - B_['z']) > 4.0 or A['kind'] != B_['kind'] or abs(float(A['nh'] @ B_['nh'])) > 0.64: continue
                        M = np.array([A['nh'], B_['nh']])
                        if abs(np.linalg.det(M)) < 1e-6: continue
                        K = np.linalg.solve(M, [A['d'], B_['d']])          # the corner: where the two wall lines cross
                        sa = float(K @ A['tg']); sb = float(K @ B_['tg'])
                        if min(abs(sa - A['s0']), abs(sa - A['s1'])) > 12.0 or min(abs(sb - B_['s0']), abs(sb - B_['s1'])) > 12.0: continue
                        ma = A['nh'] * A['d'] + A['tg'] * (A['s0'] + A['s1']) / 2; mb = B_['nh'] * B_['d'] + B_['tg'] * (B_['s0'] + B_['s1']) / 2
                        if float(B_['nh'] @ ma) - B_['d'] <= 0 or float(A['nh'] @ mb) - A['d'] <= 0: continue   # convex: an outside corner
                        if rng.uniform() > 0.85: continue
                        if FLOOR_VARY and max(A['s1'] - A['s0'], B_['s1'] - B_['s0']) < VARY_LEN and \
                                _vary_rng(K[0], K[1]).uniform() < VARY_DRIFT: STATS['drift_vary_bare'] = STATS.get('drift_vary_bare', 0) + 1; continue
                        ax = A['tg'] * (1.0 if (A['s0'] + A['s1']) / 2 > sa else -1.0)      # along A, out of the corner
                        ay = B_['tg'] * (1.0 if (B_['s0'] + B_['s1']) / 2 > sb else -1.0)   # along B, out of the corner
                        zk = A['z'] if A['kind'] == 0 else float(mesh_hi(K[:1] + (ax + ay)[:1] * 8.0, K[1:] + (ax + ay)[1:] * 8.0)[0])
                        q = _drift(C, HF, K, ax, ay, zk, float(rng.uniform(26.0, 50.0)), rng, acc, (k, b))
                        if q: n += 1; STATS['drift_corner'] = STATS.get('drift_corner', 0) + 1; STATS['drift_quads'] = STATS.get('drift_quads', 0) + q
    lines = {}
    for k in live:
        R_ = runs[k]; ang = math.degrees(math.atan2(R_['nh'][1], R_['nh'][0]))
        lines.setdefault((int(round(ang)) % 360, int(round(R_['d'] / 4.0))), []).append(k)
    for k in live:
        A = runs[k]; ang = math.degrees(math.atan2(A['nh'][1], A['nh'][0])); ka, kd = int(round(ang)) % 360, int(round(A['d'] / 4.0))
        best = None
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                for b in lines.get(((ka + i) % 360, kd + j), ()):
                    B_ = runs[b]
                    if b == k or float(A['nh'] @ B_['nh']) < 0.985 or abs(A['d'] - B_['d']) > 3.0 or abs(A['z'] - B_['z']) > 4.0: continue
                    e0 = B_['nh'] * B_['d'] + B_['tg'] * B_['s0']; e1 = B_['nh'] * B_['d'] + B_['tg'] * B_['s1']
                    g = min(float(e0 @ A['tg']), float(e1 @ A['tg'])) - A['s1']      # B starts g u past A's end, on A's line
                    if 40.0 <= g <= 260.0 and (best is None or g < best[0]): best = (g, b)
        if best is None or n >= cap: continue
        if rng.uniform() > 0.6: continue
        g, b = best
        jamb, sgn = (A['s1'], 1.0) if rng.uniform() < 0.5 else (A['s1'] + g, -1.0)  # one jamb: the drift lies in the gap's mouth from it
        size = float(rng.uniform(26.0, 44.0))
        K = A['nh'] * A['d'] + A['tg'] * (jamb - sgn * size * 0.3)
        zk = A['z'] if A['kind'] == 0 else float(mesh_hi(K[:1] + A['nh'][:1] * 8.0, K[1:] + A['nh'][1:] * 8.0)[0])
        q = _drift(C, HF, K, A['tg'] * sgn, A['nh'], zk, size, rng, acc, (k, b, 'gap'))
        if q: n += 1; STATS['drift_gap'] = STATS.get('drift_gap', 0) + 1; STATS['drift_quads'] = STATS.get('drift_quads', 0) + q
    STATS['drifts'] = n


def _kit_tiles():
    """(gen 10) the relief tiles mv_khmer.put placed (KIT_BOXES) -> (o (n, 3), cos / sin of yaw (n, 2), lo (n, 3), hi (n, 3)) scaled,
    in each tile's own frame; None when there are none"""
    try:
        import mv_khmer as KH_
    except ImportError:
        return None
    B = getattr(KH_, 'KIT_BOXES', None)
    if not B: return None
    o = np.array([b['o'] for b in B], float); a = np.radians([b['yaw'] for b in B])
    sc = np.array([b['sc'] for b in B], float)
    lo = np.array([b['lo'] for b in B], float) * sc; hi = np.array([b['hi'] for b in B], float) * sc
    return o, np.c_[np.cos(a), np.sin(a)], np.minimum(lo, hi), np.maximum(lo, hi)


def _in_tiles(TB, Q, pad=1.0):
    """(gen 10) points Q (n, 3) inside a tile's model bounds + pad (in its own frame) -> (n,) bool"""
    Q = np.asarray(Q, float).reshape(-1, 3); out = np.zeros(len(Q), bool)
    if TB is None or not len(Q): return out
    o, cs, lo, hi = TB
    r = np.linalg.norm(np.maximum(np.abs(lo), np.abs(hi)), axis=1) + pad
    qlo = Q.min(0); qhi = Q.max(0)
    for i in np.nonzero((o[:, 0] + r >= qlo[0]) & (o[:, 0] - r <= qhi[0]) & (o[:, 1] + r >= qlo[1]) & (o[:, 1] - r <= qhi[1]) &
                        (o[:, 2] + r >= qlo[2]) & (o[:, 2] - r <= qhi[2]))[0]:
        d = Q - o[i]
        lx = d[:, 0] * cs[i, 0] + d[:, 1] * cs[i, 1]; ly = -d[:, 0] * cs[i, 1] + d[:, 1] * cs[i, 0]
        out |= (lx >= lo[i, 0] - pad) & (lx <= hi[i, 0] + pad) & (ly >= lo[i, 1] - pad) & (ly <= hi[i, 1] + pad) & \
               (d[:, 2] >= lo[i, 2] - pad) & (d[:, 2] <= hi[i, 2] + pad)
    return out


LEAK_PROPS = os.environ.get('MV_LEAK_PROPS', '1') != '0'     # (gen 10) leak strips keep off the relief tiles (leaks(), _kit_tiles); 0 = as before
GRIME_PROPS = os.environ.get('MV_GRIME_PROPS', '1') != '0'   # (R6 review) bands keep off registered kit props (W.PL); 0 = as before


def _prop_boxes(W, zone=None):
    """(R6 review) the registered non-foliage prop footprints (W.PL.items, oriented boxes) in _zone() + 300 u: -> (c (n, 2), cs (n, 2)
    cos / sin, h (n, 2), z (n, 2)). The stock quoins (aztec_wall_stone_04_corner_180_02 / _03) stand 0.85-1.85 u proud of the wall
    face on both sides of a corner: check_zfight with props found two top_grime_2 bands coplanar with their faces (51 and 43 u2;
    gen 7a stub, R6 review). zone (round 6): another area test f(x, y) -> bool array instead of _zone (the pocking near the flags)"""
    zone = _zone if zone is None else zone
    import check_play as CP
    items = getattr(getattr(W, 'PL', None), 'items', None) or []
    rows = [f for f in items if not any(k in f.get('model', '') for k in CP.FOLIAGE) and 'reserve/' not in f.get('model', '')
            and min(f['h']) > 0]
    if not rows: return None
    c = np.array([f['c'] for f in rows], float); h = np.array([f['h'] for f in rows], float)
    a = np.array([f['a'] for f in rows], float); z = np.array([f['z'] for f in rows], float)
    r = np.hypot(h[:, 0], h[:, 1])
    m = zone(c[:, 0], c[:, 1]) | zone(c[:, 0] + 300.0, c[:, 1]) | zone(c[:, 0] - 300.0, c[:, 1]) | zone(c[:, 0], c[:, 1] + 300.0) | zone(c[:, 0], c[:, 1] - 300.0)
    if zone is _zone: STATS['grime_prop_boxes'] = int(m.sum())
    return c[m], np.c_[np.cos(a[m]), np.sin(a[m])], h[m], z[m], r[m]


def _in_boxes(PB, Q, nh, pad=1.0, ztol=0.75):
    """points Q (n, 3) of a band facing nh (2,) on a box face of _prop_boxes parallel to the band (within ztol of its plane, inside
    its other extents + pad) -> (n,) bool. Only a coplanar face fights: a coping or trim prop the band runs under or into (its
    front stands further out, the band's top is hidden in it) does not count"""
    Q = np.asarray(Q, float).reshape(-1, 3); out = np.zeros(len(Q), bool)
    if PB is None or not len(Q): return out
    c, cs, h, z, r = PB
    lo = Q[:, :2].min(0); hi = Q[:, :2].max(0)
    k = np.nonzero((c[:, 0] + r + pad >= lo[0]) & (c[:, 0] - r - pad <= hi[0]) & (c[:, 1] + r + pad >= lo[1]) & (c[:, 1] - r - pad <= hi[1]))[0]
    for i in k:
        ax = (cs[i], np.array([-cs[i, 1], cs[i, 0]]))
        dx = Q[:, 0] - c[i, 0]; dy = Q[:, 1] - c[i, 1]
        uv = [dx * a_[0] + dy * a_[1] for a_ in ax]
        zin = (Q[:, 2] >= z[i, 0] - pad) & (Q[:, 2] <= z[i, 1] + pad)
        for j in (0, 1):
            if abs(float(ax[j] @ nh)) < 0.99: continue            # this box face is not parallel to the band
            out |= zin & (np.abs(np.abs(uv[j]) - h[i, j]) <= ztol) & (np.abs(uv[1 - j]) <= h[i, 1 - j] + pad)
    return out


def grime(W, C, FC, rng, budget=None):
    """GRIME: de_overpass top_grime_1..4 bands (blend 3, dense edge at the top) 12-34 u deep on stone wall faces at the top of a face
    plane (the face is there 1 u under it and not 1.5 u over it: a coping, a string course or a roof edge over it, a set-back or an
    open top), the band's foot 56 u or more over the ground (the foot moss is under it). -> STATS grime_*"""
    budget = GRIME_TRIS if budget is None else budget
    PB = _prop_boxes(W) if GRIME_PROPS else None
    # (gen 11, B1.5) the tympanum relief tiles too: check_world 15 names a merged overlay mesh by its FIRST material, so its "leak decal
    # 4108" pairs on C3 gopura_n (y 1777) were these bands (GRIME_OFF 1.35 u = the tiles' carved face), not a leak
    TB = _kit_tiles() if GRIME_PROPS else None
    st = W.stone
    WS = _wall_samples(FC, step=12.0)
    zn = _zone(WS['p'][:, 0], WS['p'][:, 1])
    WS = {k: v[zn] for k, v in WS.items()}
    if not len(WS['s']): return
    zt = WS['zhi']; P2 = WS['p']; NH = WS['nh']
    G = L.height(P2[:, 0], P2[:, 1])
    m = (zt - G > 76.0) & (zt - WS['zlo'] > 2.0)
    m &= _stone_behind(st, P2, NH, zt - 2.0)
    idx = np.nonzero(m)[0]
    if not len(idx): return
    d3 = np.c_[-NH[idx], np.zeros(len(idx))]
    O1 = np.c_[P2[idx] + NH[idx] * 30.0, zt[idx] - 1.0]; O2 = np.c_[P2[idx] + NH[idx] * 30.0, zt[idx] + 1.5]
    t1 = _hcast(FC, O1, d3, 60.0); t2 = _hcast(FC, O2, d3, 60.0)
    top = np.isfinite(t1) & (np.abs(t1 - 30.0) < 2.0) & ~(np.isfinite(t2) & (np.abs(t2 - 30.0) < 0.8))
    idx = idx[top]
    STATS['grime_tops'] = int(len(idx))
    runs = _runs(P2[idx], NH[idx], zt[idx], WS['w'][idx], min_len=32.0, gap=8.0)
    runs.sort(key=lambda r: -(r['s1'] - r['s0']))
    STATS['grime_runs'] = len(runs)
    placed = []; ntri = 0
    for ri, R_ in enumerate(runs):
        if ntri >= budget: STATS['grime_budget_cut'] = STATS.get('grime_budget_cut', 0) + 1; continue
        if rng.uniform() > 0.8: continue
        n_, tg, d, z, s0, s1 = R_['nh'], R_['tg'], R_['d'], R_['z'], R_['s0'], R_['s1']
        mat, asp = GRIMES[rng.randint(len(GRIMES))]
        h = float(rng.uniform(14.0, 30.0))
        # the same plane, overlapping in height and along, as a band already placed (a face sampled twice): left out
        dup = False
        for (n2, d2, z2, h2, e0, e1) in placed:
            if float(n_ @ n2) < 0.95 or abs(d - d2) > 2.0 or z - h > z2 + 0.5 or z2 - h2 > z + 0.5: continue
            a2, b2 = sorted((float(e0 @ tg), float(e1 @ tg)))
            if max(s0, a2) < min(s1, b2): dup = True; break
        if dup: STATS['grime_dupes'] = STATS.get('grime_dupes', 0) + 1; continue
        nc = max(2, int(math.ceil((s1 - s0) / 24.0)) + 1); S = np.linspace(s0 + 1.0, s1 - 1.0, nc)
        B = n_[None] * d + tg[None] * S[:, None]
        gg = L.height(B[:, 0], B[:, 1])
        hz = np.clip(h * (1.0 + 0.15 * fbm1(S, 9300 + ri, 30.0)), 12.0, 34.0)
        rows = np.array([0.0, 1.0])                               # one quad high (the face is planar; _conform follows it)
        P0 = np.stack([np.c_[B, z - 0.4 - r_ * hz] for r_ in rows], 0)                 # (2, nc, 3)
        nh3 = np.array([n_[0], n_[1], 0.0])
        P, ok = _conform(FC, P0, nh3, GRIME_OFF, tol=4.0, **_worn(float(B[0, 0]), float(B[0, 1])))
        good = ok.all(0) & (z - hz - gg >= 56.0)
        if good.sum() < 2: STATS['grime_conform'] = STATS.get('grime_conform', 0) + 1; continue
        Vl, Fl, UVl = [], [], []; vid = {}
        u0 = float(rng.uniform(0, 1))

        def vtx(i, r):
            if (i, r) not in vid: vid[(i, r)] = len(Vl); Vl.append(P[r, i])
            return vid[(i, r)]
        for a_ in range(nc - 1):
            b_ = a_ + 1
            if not (good[a_] and good[b_]): continue
            if PB is not None and _in_boxes(PB, [(P[0, a_] * (1 - t_) + P[0, b_] * t_) * (1 - v_) + (P[1, a_] * (1 - t_) + P[1, b_] * t_) * v_ for v_ in (0.0, 0.5, 1.0) for t_ in (0.0, 0.25, 0.5, 0.75, 1.0)], n_).any():
                STATS['grime_prop'] = STATS.get('grime_prop', 0) + 1; continue      # (R6 review) on a quoin / kit prop's face: left out
            if TB is not None and _in_tiles(TB, [(P[0, a_] * (1 - t_) + P[0, b_] * t_) * (1 - v_) + (P[1, a_] * (1 - t_) + P[1, b_] * t_) * v_ for v_ in (0.0, 0.25, 0.5, 0.75, 1.0) for t_ in (0.0, 0.25, 0.5, 0.75, 1.0)]).any():
                STATS['grime_tile'] = STATS.get('grime_tile', 0) + 1; continue      # (gen 11) on a relief tile
            for r in range(len(rows) - 1):
                q = [vtx(a_, r), vtx(b_, r), vtx(b_, r + 1), vtx(a_, r + 1)]
                U = [u0 + S[a_] / (h * asp), u0 + S[b_] / (h * asp)]
                uv = [(U[0], rows[r]), (U[1], rows[r]), (U[1], rows[r + 1]), (U[0], rows[r + 1])]
                V4 = np.array([Vl[j] for j in q])
                if float(np.cross(V4[1] - V4[0], V4[3] - V4[0]) @ nh3) < 0: q = q[::-1]; uv = uv[::-1]; V4 = V4[::-1]
                nrm = np.cross(V4[1] - V4[0], V4[3] - V4[0]); nr2 = np.cross(V4[3] - V4[2], V4[1] - V4[2])
                if float(nrm @ nh3) <= 0.8 * np.linalg.norm(nrm) or float(nr2 @ nh3) <= 0.8 * np.linalg.norm(nr2): continue    # folded / tipped
                Fl.append(q); UVl.append(uv)
        if len(Fl) < 2: continue
        T = np.ones((len(Vl), 4))
        if mat.endswith('top_grime_4.vmat') and _flat_skip(np.array(Vl), 'grime'): continue
        C.add(np.array(Vl), Fl, UVl, mat, tint=T)
        placed.append((n_, d, z, float(hz.max()), B[0], B[-1]))
        STATS['grime'] = STATS.get('grime', 0) + 1; STATS['grime_quads'] = STATS.get('grime_quads', 0) + len(Fl); ntri += 2 * len(Fl)
    STATS['grime_tris'] = ntri


def build(W, write=True):
    """-> STATS; write=False keeps the Collector (tests) in STATS['_collector']"""
    if not ON: return STATS
    import time
    C = Collector(); t0 = time.time(); tm = {}
    _TER[0] = getattr(W, 'T', None) if hasattr(getattr(W, 'T', None), 'grid') else None; _TER[1].clear()
    if KIND_ON['ground']: ground_strips(W, C, np.random.RandomState(8801)); tm['ground'] = time.time() - t0
    FC = None
    if KIND_ON['leak'] or KIND_ON['moss']:
        FC = Faces(getattr(W, 'view_solids', None) or []); tm['faces'] = time.time() - t0
    _FC_CACHE[0] = FC                                # (round 6) build_marks reuses it (the pocking: one Faces build per map)
    if KIND_ON['leak']: leaks(W, C, FC, np.random.RandomState(8802)); tm['leak'] = time.time() - t0
    if KIND_ON['moss']: moss(W, C, FC, np.random.RandomState(8803)); tm['moss'] = time.time() - t0
    # (round 5, R6) FLOOR (+ its debris drifts) and GRIME: stone floors at wall feet, top grime under copings; own seeds, after the
    # kinds above so they come out as before. MV_FLOOR=0 / MV_FLOOR_DRIFT=0 / MV_GRIME=0 off
    if KIND_ON['floor'] or KIND_ON['grime']:
        if FC is None: FC = Faces(getattr(W, 'view_solids', None) or []); _FC_CACHE[0] = FC
        if KIND_ON['floor']:
            HF = HFaces(getattr(W, 'view_solids', None) or []); tm['hfaces'] = time.time() - t0
            floor_strips(W, C, FC, HF, np.random.RandomState(8804)); tm['floor'] = time.time() - t0
        if KIND_ON['grime']: grime(W, C, FC, np.random.RandomState(8805)); tm['grime'] = time.time() - t0
    # (round 3) LITTER: leaf-litter / dirt patches under tree crowns, along path edges and in wall corners (tools/mv_litter.py, its own
    # meshes, written after these so the kinds above come out as before); kept clear of the ground strips in C. MV_LITTER=0 off
    LT = None
    if os.environ.get('MV_LITTER', '1') != '0':
        import mv_litter
        LT = mv_litter.build(W, C, write=write); tm['litter'] = time.time() - t0
    STATS['seconds'] = {k: round(v, 1) for k, v in tm.items()}
    if write: STATS['meshes'] = C.write(W.group)
    else: STATS['_collector'] = C
    if LT is not None:
        if write and LT.get('_pending') is not None: LT['meshes'] = LT.pop('_pending')()
        STATS['litter'] = {k: v for k, v in LT.items() if not k.startswith('_')}
        if not write: STATS['_litter_collector'] = LT.get('_collector')
    print('  overlays (overhaul 7 round 2): %s' % {k: v for k, v in STATS.items() if not k.startswith('_')})
    return STATS


# ================================================================ round 6 (J5_ground): ground and battle marks
# build_marks(W) runs after mv_dress_mil (it reads W.mud_spots 'track' / 'sand' entries): mv_litter.build_mud calls it at its end, so the
# hook mv_places already has (the mud fans line after detail_pass) runs it. Every piece is an overlay mesh like the kinds above (physics
# none, no shadows, vis-excluded); the ground marks never overlap a ground strip, a litter or mud patch, a flat ground prop, stone or a
# world mesh near the ground, a building, or each other (an 8-u raster, mv_litter's), and are draped on the terrain mesh with mv_litter's
# lift (1.3 u along the normal, every triangle of the chosen diagonal >= 1.0 u clear), so no two faces are coplanar.
#   RUT     (V2) the 7 roads: two tyre-track strips (de_train train_tiretracks_decal_01, tiling along the road) 30 u wide on a smoothed
#           centre line, gauge 24-32 u either side wandering +-5 u; darker fresh treads (decals/tiretracks_01) 0.9 u over them at the
#           ruts' low points (where the water stands); a grass crown strip (de_overpass dirt_corner_static_overlay_1) on about half of
#           the centre; broken at fords / bridges / stone / other overlays and 120 u round the flag poles; puddle props in the deepest
#           dips (mv_litter.rut_puddles: urban_puddle_model01a; rain_puddle_ripples_small on those inside a rain tile, within
#           mv_atmos' wet caps and named for the script's fx gate)
#   TRACK   (V10) every vehicle in W.mud_spots kind 'track' (mv_dress_mil): two track / tyre strips 300-600 u back from its rear along
#           its heading (curving a little), tracked vehicles train_tiretracks, wheeled ones tiretracks_01, fading out (vertex alpha);
#           an oil stain (decals/scorch1, small) at the engine end, only outside the hull's footprint
#   SPILL   (V17) sandbag walls (W.mud_spots kind 'sand'): 1-2 sand spill strips (decals/sanddecal01, its opaque edge against the
#           wall's footprint, fading outward) at the foot of 70 % of the walls
#   SCAR    (V9) decals/scorch1 under the craters (2.6 x r), round the wrecks (footprint + 40 u, outside it) and under ground fires
#           (whole marks only: a ground-refused quad inside 0.6 of the radius shrinks the patch, then drops it; no straight cuts)
#   POCK    (V9) bullet pocking (decals/holes128_*) in clusters of 2-4 at 80-170 u on stone walls within 900 u of a flag that face away
#           from it, and on the concrete models near the flags (french_bunker, checkpoint, the bunkers)
#   PLASTER (V9) hr plaster_damage_2 patches and the infer_plaster_damaged foot band on the school and the shrine (ray cast on the
#           models' own triangles)
# Flags: MV_OVL_MARKS=0 all off; MV_OVL_RUT, MV_OVL_CROWN, MV_OVL_TRACK, MV_OVL_SPILL, MV_OVL_SCAR, MV_OVL_POCK, MV_OVL_PLASTER =0 one off;
# MV_OVL_MARKS_BAKE (default 1: the lightmappedgeneric F_OVERLAY decals (scorch1, holes128, tiretracks, plaster) are lightmapped world
# overlays in Valve's maps; 0 = probe-lit like the static overlays); MV_OVL_MARKS_FADE (3000; the ruts 5000); MV_OVL_RUT_PUDDLES (10).
# AI-generated (Claude) for skink52, 22 Dec 2026. Simulated on the gen-7a stub; not compiled, not seen in game.
_FC_CACHE = [None]
RUT_BASE = 'materials/de_train/train_tiretracks_decal_01.vmat'       # csgo_lightmappedgeneric F_OVERLAY, tiles along v, tread in u 0.2-0.7
RUT_WET = 'materials/decals/tiretracks_01.vmat'                      # dark tread (mean 44/39/35), u 0.25-0.65, faded ends (one repeat a piece)
CROWN = 'materials/de_overpass/nature/dirt_corner_static_overlay_1.vmat'    # csgo_static_overlay, grass / moss band v 0.3-0.7, tiles along u
SCORCH = 'materials/decals/scorch1.vmat'
HOLES = ['materials/decals/holes128_01.vmat', 'materials/decals/holes128_02.vmat', 'materials/decals/holes128_03.vmat',
         'materials/decals/holes128_07.vmat', 'materials/decals/holes128_08.vmat']
HOLE_BIG = 'materials/decals/holes128_05.vmat'
PLASTER = 'materials/decals/hr_decals/plaster_damage_2.vmat'
PLASTER_FOOT = 'materials/decals/infer_plaster_damaged.vmat'          # 1024 x 256, the damage along its bottom (v 0.5-1)
SAND = 'materials/decals/sanddecal01.vmat'           # lightmappedgeneric F_OVERLAY, 256 x 512, opaque at u 0 fading to u 1 (a spill edge)
for _m, _s in ((RUT_BASE, (256, 512)), (RUT_WET, (256, 512)), (CROWN, (1024, 1024)), (SCORCH, (128, 128)), (HOLE_BIG, (128, 128)),
               (PLASTER, (512, 512)), (PLASTER_FOOT, (1024, 256)), (SAND, (256, 512))) + tuple((m, (128, 128)) for m in HOLES):
    vmesh.TEX_SIZE[_m] = _s
LMG = {RUT_BASE, RUT_WET, SCORCH, HOLE_BIG, PLASTER, PLASTER_FOOT, SAND} | set(HOLES)        # lightmappedgeneric overlays (baked by default)
MARKS_ON = os.environ.get('MV_OVL_MARKS', '1') != '0'
MK_ON = {k: os.environ.get('MV_OVL_' + k.upper(), '1') != '0' for k in ('rut', 'crown', 'track', 'spill', 'scar', 'pock', 'plaster')}
# (V17 spill held: the sanddecal01 strips render as pale opaque slabs in the GPU review (rend9b c_spill). MV_OVL_SPILL=1 turns it on)
MK_ON['spill'] = os.environ.get('MV_OVL_SPILL', '0') != '0'
MARKS_BAKE = os.environ.get('MV_OVL_MARKS_BAKE', '1') != '0'
MARKS_FADE = float(os.environ.get('MV_OVL_MARKS_FADE', '3000'))
RUT_FADE = 5000.0
RUT_W, RUT_GAUGE = 30.0, (24.0, 32.0)        # strip width (the tread is about half of it), centre-line offset range
WET_LIFT = 0.9                                # the fresh tread over the rut base, along the normal (ZF_D 0.5)
PUDDLE_MAX = int(os.environ.get('MV_OVL_RUT_PUDDLES', '10'))
POCK_OFF = 2.0          # off the face: clear of LEAK 0.7, MOSS 1.1, GRIME 1.35 (0.5 u or more) and of the quoin props (_in_boxes 0.75 u)
WRECK_KEYS = ('c123_fuselage', 'c123_engine', 'heli_wreck', 'huey_wreck', 'wreck')
FIRE_KEYS = ('fire', 'burning', 'smoke_dark', 'smokestack')
PLASTER_WALL_KEY = 'wall_plaster'         # (r6 review) the school's / shrine's wall material (de_ancient hr_ancient_wall_plaster_01); doors, windows and frames are in the model's own atlas
MSTATS = {}
_WD = []                # the wall decals placed: (centre, radius, normal, offset)


def _mk(k, n=1): MSTATS[k] = MSTATS.get(k, 0) + n


MARKS_OCC = [None]


class _Occ:
    """the 8-u cells no ground mark may touch: mv_litter's blocked raster (ground strips, stone over the ground, world meshes near the
    ground), every litter and mud patch, the flat ground props and tarps (discs); building footprints (own bounds + 4 u) for the vertex
    test; marks claim their own cells"""
    def __init__(self, W):
        import mv_litter as ML
        self.ML = ML
        BL = ML._CTX.get('BL')
        if BL is None: BL = ML._blocked_raster(W, ML._CTX.get('C_ovl'))
        self.R = BL.copy()
        n = 0
        for P_ in list(ML._CTX.get('acc', [])) + list(ML._CTX.get('mud', [])):
            I, J = ML._patch_cells(P_['x'], P_['y'], P_['s'], P_['yaw'], P_['m'], P_['o']); self.R[I, J] = True; n += 1
        MSTATS['occ_patches'] = n
        self.rows = ML.prop_rows(W)
        FL = [tuple(r) for r in ML._flat_props(W, self.rows)]
        for m, x, y, z, yaw, s in self.rows:
            if any(k in m for k in ('tarp', 'poncho', 'ground_sheet', 'urban_puddle')):
                b = ML._bounds(W, m); r = 60.0 if b is None else 0.5 * math.hypot(b[1][0] - b[0][0], b[1][1] - b[0][1]) * abs(s)
                FL.append((x, y, r))
        for x, y, r in FL: self.disc(x, y, r + ML.EXP)
        MSTATS['occ_flat'] = len(FL)
        self.F = []
        for m, x, y, z, yaw, s in self.rows:
            if not any(k in m for k in ML.BUILDING_KEYS): continue
            b = ML._bounds(W, m)
            if b is None: continue
            lo, hi = b; hx = (hi[0] - lo[0]) / 2 * abs(s) + 4.0; hy = (hi[1] - lo[1]) / 2 * abs(s) + 4.0
            cx = (hi[0] + lo[0]) / 2 * s; cy = (hi[1] + lo[1]) / 2 * s; a = math.radians(yaw); c_, s_ = math.cos(a), math.sin(a)
            self.F.append((x + c_ * cx - s_ * cy, y + s_ * cx + c_ * cy, hx, hy, a))
        for b in getattr(W, 'bld', ()) or ():
            self.F.append((b['c'][0], b['c'][1], b['h'][0] + 4.0, b['h'][1] + 4.0, b.get('a', 0.0)))

    def disc(self, x, y, r):
        ML = self.ML; k = int(math.ceil(r / ML.CELL)) + 1
        i0 = int(math.floor((x - ML.GX0) / ML.CELL)); j0 = int(math.floor((y - ML.GY0) / ML.CELL))
        I, J = np.meshgrid(np.arange(i0 - k, i0 + k + 1), np.arange(j0 - k, j0 + k + 1), indexing='ij'); I = I.ravel(); J = J.ravel()
        ok = (I >= 0) & (I < ML.GNX) & (J >= 0) & (J < ML.GNY)
        I, J = I[ok], J[ok]
        d = np.hypot(ML.GX0 + (I + 0.5) * ML.CELL - x, ML.GY0 + (J + 0.5) * ML.CELL - y)
        m = d <= r; self.R[I[m], J[m]] = True

    def hit(self, X, Y):
        i, j, ok = self.ML._cells(X, Y); out = np.ones(len(i), bool); out[ok] = self.R[i[ok], j[ok]]
        return out

    def claim(self, V3, tris):
        T2 = np.asarray(V3, float)[np.asarray(tris, np.int64)][:, :, :2]
        self.ML._mark_tris(self.R, T2)


def _vok(X, Y, occ, slope=35.0, bld=True):
    """ground mark vertices: dry, inside the ring, slope, not on the occupied raster, not in a building -> bool (n,)"""
    import mv_litter as ML
    X = np.asarray(X, float); Y = np.asarray(Y, float)
    G = ML._gz(X, Y)
    ok = dry(X, Y, G, moat_band=True)
    ok &= L.in_ring(X, Y, 120.0) if getattr(L, 'RING', None) is not None else L.in_play(X, Y)
    e = 6.0
    gx = (ML._gz(X + e, Y) - ML._gz(X - e, Y)) / (2 * e); gy = (ML._gz(X, Y + e) - ML._gz(X, Y - e)) / (2 * e)
    ok &= np.degrees(np.arctan(np.hypot(gx, gy))) <= slope
    ok &= ~occ.hit(X, Y)
    if bld and occ.F: ok &= ~ML._in_foot(occ.F, X, Y)
    return ok


def _box_in(box, X, Y):
    """points inside an oriented box (cx, cy, hx, hy, a rad)"""
    cx, cy, hx, hy, a = box; c_, s_ = math.cos(a), math.sin(a); dx = np.asarray(X, float) - cx; dy = np.asarray(Y, float) - cy
    return (np.abs(dx * c_ + dy * s_) <= hx) & (np.abs(-dx * s_ + dy * c_) <= hy)


def _drape(V, QA):
    """mv_litter's ground fit for quads QA (m, 4; counter-clockwise from above) over the points V (n, 2): -> (z (n,), useB (m,),
    clearance min, float max). Each quad is split on the diagonal that follows the terrain mesh better, every triangle lifted until it
    clears the terrain mesh by CLR along its normal (28 samples a triangle)"""
    import mv_litter as ML
    keep = ML.STATS.get('height_iters')
    Z, Zt = ML._z0(V); B_ = ML._bary()
    sA = np.stack([QA[:, [0, 1, 2]], QA[:, [0, 2, 3]]], 1); sB = np.stack([QA[:, [0, 1, 3]], QA[:, [1, 2, 3]]], 1)

    def fit(sp):
        tr = sp.reshape(-1, 3); tz = ML._tz(V, tr); pz = (B_[None] * Z[tr][:, None, :]).sum(2)
        return np.abs(pz - tz - ML.OFF).max(1).reshape(-1, 2).max(1), tz.reshape(len(sp), 2, -1)
    eA, tzA = fit(sA); eB, tzB = fit(sB); useB = eB < eA
    TR = np.where(useB[:, None, None], sB, sA).reshape(-1, 3); TZ = np.where(useB[:, None, None], tzB, tzA).reshape(len(TR), -1)
    Zs, cmin, fmax = ML._heights(V, Z, TR, TZ)
    ML.STATS['height_iters'] = keep
    return Zs, useB, float(cmin.min()) if len(cmin) else 0.0, float(fmax.max()) if len(fmax) else 0.0


def _tris(QA, UVq, useB):
    """quads + per-corner uvs -> triangles and their uvs, on the chosen diagonals"""
    F, U = [], []
    for q, uv, b in zip(QA.tolist(), UVq, useB.tolist()):
        o = ((0, 1, 3), (1, 2, 3)) if b else ((0, 1, 2), (0, 2, 3))
        for t in o: F.append([q[k] for k in t]); U.append([tuple(uv[k]) for k in t])
    return F, U


def _vnz(V3, F):
    """each vertex's smallest |normal z| over the triangles that use it (the lift a parallel layer needs: offset / nz)"""
    V3 = np.asarray(V3, float); T = np.asarray(F, np.int64)
    n = np.cross(V3[T[:, 1]] - V3[T[:, 0]], V3[T[:, 2]] - V3[T[:, 0]]); nz = np.abs(n[:, 2]) / np.maximum(np.linalg.norm(n, axis=1), 1e-9)
    out = np.ones(len(V3))
    for c in range(3): np.minimum.at(out, T[:, c], nz)
    return np.clip(out, 0.5, 1.0)


def _ground_piece(C, occ, V2, QA, UVq, mat, tint=None, kind='mark', claim=True):
    """drape the kept quads, add them to C, claim their cells -> (V3, F, useB) or None"""
    if not len(QA): return None
    QA = np.asarray(QA, np.int64)
    Z, useB, cmin, fmax = _drape(np.asarray(V2, float), QA)
    V3 = np.c_[np.asarray(V2, float), Z]
    F, U = _tris(QA, UVq, useB)
    C.add(V3, F, U, mat, tint=tint)
    if claim: occ.claim(V3, F)
    _mk(kind + '_quads', len(QA)); _mk(kind + '_tris', len(F))
    MSTATS['clear_min'] = round(min(MSTATS.get('clear_min', 99.0), cmin), 2); MSTATS['float_max'] = round(max(MSTATS.get('float_max', 0.0), fmax), 2)
    return V3, F, useB


def _strip_grid(Cl, rows):
    """a centre line Cl (m, 2) and offsets across (k,) -> points (m, k, 2) on its normals (left of the direction of travel), normals"""
    t = np.gradient(Cl, axis=0); t /= np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]
    nrm = np.stack([-t[:, 1], t[:, 0]], 1)
    return Cl[:, None, :] + nrm[:, None, :] * np.asarray(rows, float)[None, :, None], nrm


def _line(pts, step=16.0, sigma=4.0):
    """a polyline resampled every step u and smoothed (a road's corners rounded so the inner ruts do not fold) -> (P (m, 2), s (m,))"""
    from scipy.ndimage import gaussian_filter1d
    P = np.asarray(pts, float); seg = np.linalg.norm(np.diff(P, axis=0), axis=1); s = np.concatenate([[0.0], np.cumsum(seg)])
    n = max(2, int(math.ceil(s[-1] / step)) + 1); S = np.linspace(0.0, s[-1], n)
    Q = np.c_[np.interp(S, s, P[:, 0]), np.interp(S, s, P[:, 1])]
    if sigma > 0 and len(Q) > 6:
        Q = np.c_[gaussian_filter1d(Q[:, 0], sigma, mode='nearest'), gaussian_filter1d(Q[:, 1], sigma, mode='nearest')]
        Q[0], Q[-1] = P[0], P[-1]
    s2 = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))])
    return Q, s2


def _quads_of(Pg, okv):
    """grid points Pg (m, k, 2), vertex ok (m, k) -> (V2, QA, (i, r) per quad): quads with all four corners ok, wound CCW from above;
    a folded quad (a corner's inner rows crossed) is left out"""
    m, k, _ = Pg.shape
    V2 = Pg.reshape(-1, 2); QA = []; ij = []
    for i in range(m - 1):
        for r in range(k - 1):
            if not (okv[i, r] and okv[i + 1, r] and okv[i + 1, r + 1] and okv[i, r + 1]): continue
            q = [i * k + r, (i + 1) * k + r, (i + 1) * k + r + 1, i * k + r + 1]
            P = V2[q]; a = 0.5 * float(sum(P[j, 0] * P[(j + 1) % 4, 1] - P[(j + 1) % 4, 0] * P[j, 1] for j in range(4)))
            if abs(a) < 4.0: continue
            if a < 0: q = [q[0], q[3], q[2], q[1]]
            P = V2[q]
            e1 = (P[1, 0] - P[0, 0]) * (P[2, 1] - P[0, 1]) - (P[1, 1] - P[0, 1]) * (P[2, 0] - P[0, 0])
            e2 = (P[2, 0] - P[0, 0]) * (P[3, 1] - P[0, 1]) - (P[2, 1] - P[0, 1]) * (P[3, 0] - P[0, 0])
            e3 = (P[1, 0] - P[0, 0]) * (P[3, 1] - P[0, 1]) - (P[1, 1] - P[0, 1]) * (P[3, 0] - P[0, 0])
            e4 = (P[2, 0] - P[1, 0]) * (P[3, 1] - P[1, 1]) - (P[2, 1] - P[1, 1]) * (P[3, 0] - P[1, 0])
            if min(e1, e2, e3, e4) <= 0: _mk('folded'); continue          # both diagonals must keep the winding (convex)
            QA.append(q); ij.append((i, r))
    return V2, np.array(QA, np.int64).reshape(-1, 4), ij


def _grid_uv(QA, fn):
    """per-quad per-corner uvs from fn(vertex index)"""
    return [[fn(int(v)) for v in q] for q in QA.tolist()]


def _long_runs(ij, n):
    """quads (i, r) of a strip -> bool mask: the ones in a run of n or more consecutive steps i (any row)"""
    if not ij: return np.zeros(0, bool)
    I = sorted({i for i, r in ij}); run = {}; s0 = 0
    for k in range(1, len(I) + 1):
        if k == len(I) or I[k] != I[k - 1] + 1:
            for i in I[s0:k]: run[i] = k - s0
            s0 = k
    return np.array([run[i] >= n for i, r in ij], bool)


# ---------------------------------------------------------------- RUT (V2)
def ruts(W, CR, occ, rng):
    """the road ruts, fresh wet treads at their low points, the grass crown, puddles (mv_litter.rut_puddles) -> MSTATS rut_*"""
    import mv_litter as ML
    flags = [c for _, _, c in L.FLAGS]
    lines = []
    for k, (hw, pts) in enumerate(L.ROADS):
        P, s = _line(pts)
        if len(P) < 4: continue
        lines.append((k, hw, P, s, float(np.clip(hw * 0.6, *RUT_GAUGE))))
    # puddle candidates: the deepest dips along each rut line (window +-80 u, 1.5 u or more under its rim), 500 u or more apart
    cands = []
    for k, hw, P, s, g in lines:
        Pg, _ = _strip_grid(P, [-g, g])
        for side in (0, 1):
            Q = Pg[:, side]; z = ML._gz(Q[:, 0], Q[:, 1]); w = 5
            for i in range(w, len(Q) - w):
                win = z[i - w:i + w + 1]
                if z[i] > win.min() + 1e-6: continue
                dep = float(win.max() - z[i])
                if dep < 0.6: continue
                if min(math.hypot(Q[i, 0] - c[0], Q[i, 1] - c[1]) for c in flags) < 160.0: continue     # (not on the pole's own pad)
                cands.append((dep, float(Q[i, 0]), float(Q[i, 1]), k, float(s[i])))
    cands.sort(key=lambda c: -c[0])
    pick = []
    for c in cands:                      # (rut_puddles takes them in order, PUDDLE_MAX at most: a refused one makes room for the next)
        if len(pick) >= 3 * PUDDLE_MAX: break
        if sum(1 for p in pick if p[3] == c[3]) >= 4: _mk('puddle_road_cap'); continue
        if any(math.hypot(c[1] - p[1], c[2] - p[2]) < 400.0 for p in pick): _mk('puddle_spacing'); continue
        if not _vok([c[1]], [c[2]], occ, slope=9.0)[0]: _mk('puddle_ground'); continue
        pick.append(c)
    MSTATS['rut_puddle_cands'] = len(cands)
    placed = []
    if pick and hasattr(ML, 'rut_puddles'): placed = ML.rut_puddles(W, [(c[1], c[2]) for c in pick], occ) or []
    for x, y, r in placed: occ.disc(x, y, r + ML.EXP)
    MSTATS['rut_puddles'] = len(placed); MSTATS['rut_ripples'] = getattr(ML, 'PUDDLE_STATS', {}).get('ripples', 0)
    wet_pts = [(x, y) for x, y, r in placed]
    # the strips, road by road (a road's own pieces never overlap; the road claims its cells once it is done)
    for k, hw, P, s, g in lines:
        m = len(P)
        wan = 5.0 * fbm1(s, 9600 + k, 90.0)
        taper = np.clip(np.minimum(s, s[-1] - s) / 48.0, 0.3, 1.0)
        fd = np.min([np.hypot(P[:, 0] - c[0], P[:, 1] - c[1]) for c in flags], axis=0)
        near_flag = fd < 120.0
        road_tris = []
        Cl0, nrm = _strip_grid(P, [0.0]); Cl0 = Cl0[:, 0]
        for side, sg in ((0, -1.0), (1, 1.0)):
            off = sg * g + wan * (1.0 if side else 0.8)
            rows = np.array([-RUT_W / 2, 0.0, RUT_W / 2])
            Cl = Cl0 + nrm * off[:, None]
            Pg = Cl[:, None, :] + nrm[:, None, :] * (rows[None, :, None] * taper[:, None, None])
            okv = _vok(Pg[..., 0].ravel(), Pg[..., 1].ravel(), occ).reshape(m, 3) & ~near_flag[:, None]
            V2, QA, ij = _quads_of(Pg, okv)
            if not len(QA): continue
            # u across the strip, v along: one texture height every 2 x RUT_W
            vv = s / (2.0 * RUT_W); uu = np.array([0.0, 0.5, 1.0]) if sg > 0 else np.array([1.0, 0.5, 0.0])
            UVq = _grid_uv(QA, lambda vi: (float(uu[vi % 3]), float(vv[vi // 3])))
            T = np.ones((len(V2), 4)); T[:, :3] = 0.92
            res = _ground_piece(CR, occ, V2, QA, UVq, RUT_BASE, tint=T, kind='rut', claim=False)
            if res is None: continue
            V3, F, useB = res; road_tris.append((V3, F)); _mk('rut_strips')
            # fresh wet treads: one texture repeat (4 samples, 64 u) at the rut's own low points and through the puddles
            z = ML._gz(Cl[:, 0], Cl[:, 1]); w = 4; nw = 0
            low = [i for i in range(w, m - w) if z[i] <= z[i - w:i + w + 1].min() + 1e-6 and z[i - w:i + w + 1].max() - z[i] > 0.8]
            for x, y in wet_pts:
                d_ = np.hypot(Cl[:, 0] - x, Cl[:, 1] - y)
                if d_.min() < 120.0: low.append(int(np.argmin(d_)))
            used = set(); nz = None
            for i0 in sorted(set(low)):
                if nw >= 6: break
                seg = [j for j in range(i0 - 2, i0 + 2) if 0 <= j < m - 1]
                sel = [n_ for n_, (i, r) in enumerate(ij) if i in seg]
                if len(sel) < 4 or used & set(seg): continue
                used |= set(seg)
                if nz is None: nz = _vnz(V3, F)
                a_, b_ = s[seg[0]], s[seg[-1] + 1]
                V3w = V3.copy(); V3w[:, 2] += WET_LIFT / nz
                QW = QA[sel]
                UVw = _grid_uv(QW, lambda vi: (float(uu[vi % 3]), float(0.06 + 0.88 * (s[vi // 3] - a_) / max(b_ - a_, 1e-6))))
                Fw, Uw = _tris(QW, UVw, useB[sel])
                Tw = np.ones((len(V3w), 4)); Tw[:, :3] = 0.8
                CR.add(V3w, Fw, Uw, RUT_WET, tint=Tw); _mk('rut_wet'); _mk('rut_wet_tris', len(Fw)); nw += 1
        # the crown: grass on the centre line where the noise is up (runs of a few hundred u), away from the flags and the bases
        if MK_ON['crown']:
            cw = 2.0 * g - RUT_W - 6.0
            if cw >= 12.0:
                bd = np.minimum(np.hypot(P[:, 0] - L.CT_BASE[0], P[:, 1] - L.CT_BASE[1]), np.hypot(P[:, 0] - L.T_BASE[0], P[:, 1] - L.T_BASE[1]))
                on = (fbm1(s, 9700 + k, 160.0) > -0.12) & (fd > L.FLAG_R) & (bd > 900.0)
                rows = np.array([-cw / 2, 0.0, cw / 2])
                Cl = Cl0 + nrm * (wan * 0.9)[:, None]
                Pg = Cl[:, None, :] + nrm[:, None, :] * (rows[None, :, None] * taper[:, None, None])
                okv = _vok(Pg[..., 0].ravel(), Pg[..., 1].ravel(), occ).reshape(m, 3) & on[:, None]
                V2, QA, ij = _quads_of(Pg, okv)
                if len(QA):
                    uc = s / (cw / 0.36); vc = np.array([0.32, 0.5, 0.68])
                    UVq = _grid_uv(QA, lambda vi: (float(uc[vi // 3]), float(vc[vi % 3])))
                    res = _ground_piece(CR, occ, V2, QA, UVq, CROWN, kind='crown', claim=False)
                    if res is not None: road_tris.append(res[:2]); _mk('crown_strips')
        for V3, F in road_tris: occ.claim(V3, F)


# ---------------------------------------------------------------- a draped patch (scorch, oil, sand)
def _patch(C, occ, cx, cy, size, yaw, mat, n, tint, kind, keep_out=None, uv=(0.0, 0.0, 1.0, 1.0), min_quads=2, core=0.6):
    """an n x n grid, size u square at (cx, cy) turned yaw deg, uv rect over it; quads failing the ground rules or with a corner inside
    an oriented box of keep_out are left out. The radial decals (scorch, oil) are darkest out to about 0.6 of their half size: a quad
    refused by the ground rules inside that circle would cut a straight edge through the mark, so the patch is tried at 0.8, 0.64 and
    0.5 of its size instead, and dropped if it still cuts (the keep_out boxes may cut it: they are under a hull or a wall)
    -> number of quads"""
    a = math.radians(yaw); c_, s_ = math.cos(a), math.sin(a)
    for k_sz in (1.0, 0.8, 0.64, 0.5):
        sz = size * k_sz
        t = np.linspace(-0.5, 0.5, n + 1) * sz
        U, V = np.meshgrid(t, t, indexing='ij')
        Pg = np.stack([cx + U * c_ - V * s_, cy + U * s_ + V * c_], -1)
        okg = _vok(Pg[..., 0].ravel(), Pg[..., 1].ravel(), occ).reshape(n + 1, n + 1)
        qg = okg[:-1, :-1] & okg[1:, :-1] & okg[1:, 1:] & okg[:-1, 1:]
        tc = 0.5 * (t[:-1] + t[1:]); QU, QV = np.meshgrid(tc, tc, indexing='ij')
        if core and (~qg & (np.hypot(QU, QV) < core * sz / 2)).any(): _mk(kind + '_shrunk'); continue
        okv = okg.copy()
        for b in keep_out or (): okv &= ~_box_in(b, Pg[..., 0], Pg[..., 1])
        V2, QA, ij = _quads_of(Pg, okv)
        if len(QA) < min_quads: continue
        k = n + 1
        fn = lambda vi: (float(uv[0] + (uv[2] - uv[0]) * (vi // k) / n), float(uv[1] + (uv[3] - uv[1]) * (vi % k) / n))
        T = np.tile(np.asarray(tint, float), (len(V2), 1))
        _ground_piece(C, occ, V2, QA, _grid_uv(QA, fn), mat, tint=T, kind=kind)
        _mk(kind); return len(QA)
    _mk(kind + '_dropped'); return 0


# ---------------------------------------------------------------- TRACK (V10) + oil
def _spots(W, kind):
    return [sp for sp in (getattr(W, 'mud_spots', None) or []) if isinstance(sp, dict) and sp.get('kind') == kind]


def tracks(W, C, CR, occ, rng):
    for sp in _spots(W, 'track'):
        x, y, yaw = float(sp['x']), float(sp['y']), float(sp.get('yaw', 0.0))
        hx, hy = float(sp.get('hx', 90.0)), float(sp.get('hy', 45.0)); typ = sp.get('typ', 'wheeled'); tw = float(sp.get('tw', 9.0))
        box = (x, y, hx + 2.0, hy + 2.0, math.radians(yaw))
        f = np.array([math.cos(math.radians(yaw)), math.sin(math.radians(yaw))])
        # the trail behind it: 300-600 u back, its heading turning by up to +-25 deg along the way (it came off the road on a curve)
        Lt = float(rng.uniform(300.0, 600.0)); turn = math.radians(float(rng.uniform(-25.0, 25.0)))
        S = np.arange(0.0, Lt + 1e-6, 16.0); hd = math.radians(yaw) + math.pi + turn * (S / Lt) ** 1.5
        st = np.c_[np.cos(hd), np.sin(hd)]
        P = np.array([x, y]) - f * (hx + 8.0) + np.cumsum(np.vstack([[0.0, 0.0], st[:-1] * 16.0]), axis=0)
        g = max(hy - tw * 0.5 - (6.0 if typ == 'tracked' else 3.0), tw)
        wt = tw / 0.5                    # the strip width that puts the texture's tread tw wide
        mat = RUT_BASE                                                   # (playtest 10 review) for wheels too: RUT_WET fades out at both ends of every repeat, laid end to end it made a dashed line
        fade = np.clip((Lt - S) / (0.35 * Lt), 0.0, 1.0)
        n_ = 0
        Cl0, nrm = _strip_grid(P, [0.0]); Cl0 = Cl0[:, 0]
        for sg in (-1.0, 1.0):
            Cl = Cl0 + nrm * sg * g
            rows = np.array([-wt / 2, 0.0, wt / 2]) if wt > 20.0 else np.array([-wt / 2, wt / 2]); k = len(rows)
            Pg = Cl[:, None, :] + nrm[:, None, :] * rows[None, :, None]
            okv = _vok(Pg[..., 0].ravel(), Pg[..., 1].ravel(), occ).reshape(len(S), k)
            okv &= ~_box_in(box, Pg[..., 0], Pg[..., 1])
            V2, QA, ij = _quads_of(Pg, okv)
            keep = _long_runs(ij, 6)                  # a scrap of track between two patches reads as a dark dash: 6 steps (96 u) or more
            QA = QA[keep]; ij = [q for q, k_ in zip(ij, keep) if k_]
            if len(QA) < 3: _mk('track_dropped'); continue
            uu = np.linspace(0.0, 1.0, k); vv = S / (2.0 * wt)
            I_ = np.unique([q[0] for q in ij]); near = np.array([min([i - s_ for s_ in I_ if s_ <= i and s_ - 1 not in I_] or [0]) for i in range(len(S))]) / 3.0      # a strip cut off by something fades in over 3 steps, no square end
            T = np.ones((len(V2), 4)); T[:, :3] = 0.85; T[:, 3] = np.repeat(np.minimum(fade, np.clip(near, 0.0, 1.0)), k)
            _ground_piece(CR, occ, V2, QA, _grid_uv(QA, lambda vi: (float(uu[vi % k]), float(vv[vi // k]))), mat, tint=T, kind='track')
            n_ += 1
        if n_: _mk('track_vehicles')
        # an oil stain at the engine end (only the part outside the hull: it seeps out from under it)
        if typ != 'cart' and MK_ON['scar']:
            sz = float(rng.uniform(70.0, 100.0))
            o = np.array([x, y]) + f * (hx + sz * 0.12) + np.array([-f[1], f[0]]) * float(rng.uniform(-0.3, 0.3)) * hy     # half under the deck
            _patch(C, occ, o[0], o[1], sz, float(rng.uniform(0, 360)), SCORCH, 4, (0.55, 0.5, 0.45, 0.85), 'oil', keep_out=[box])


# ---------------------------------------------------------------- SPILL (V17)
def spill(W, C, occ, rng):
    """sand spilt along the foot of a sandbag wall: decals/sanddecal01 (opaque along one edge, fading out across: the opaque edge laid
    5 u off the wall's footprint), 60-110 u along the wall, 28-44 u out, on 70 % of the walls 30 u long or more, 1-2 a wall. Whole
    strips only (a cut one shows a straight edge)"""
    for sp in _spots(W, 'sand'):
        x, y, a = float(sp['x']), float(sp['y']), float(sp.get('a', 0.0)); hx, hy = float(sp.get('hx', 60.0)), float(sp.get('hy', 20.0))
        if hx < hy: hx, hy, a = hy, hx, a + 90.0                  # along = the long side
        u = rng.uniform()
        n = 0 if u < 0.3 else 1 if u < 0.85 else 2
        if hx < 15.0 or not n: _mk('spill_skip'); continue
        ar = math.radians(a); f = np.array([math.cos(ar), math.sin(ar)]); nv = np.array([-f[1], f[0]])
        for k in range(n):
            Ls = float(rng.uniform(60.0, 110.0)); wo = float(rng.uniform(28.0, 44.0)); side = 1.0 if rng.uniform() < 0.5 else -1.0
            along = float(rng.uniform(-0.5, 0.5)) * max(hx * 2.0 - Ls, 0.0) * 0.5
            ts = np.linspace(-Ls / 2, Ls / 2, 5); out = np.linspace(0.0, wo, 3)
            c0 = np.array([x, y]) + f * along
            Pg = c0[None, None, :] + f[None, None, :] * ts[:, None, None] + nv[None, None, :] * side * (hy + 5.0 + out[None, :, None])     # (just past the footprint's +4 u building pad)
            okv = _vok(Pg[..., 0].ravel(), Pg[..., 1].ravel(), occ).reshape(5, 3)
            V2, QA, ij = _quads_of(Pg, okv)
            if len(QA) < 8: _mk('spill_dropped'); continue
            v0 = float(rng.uniform(0.0, 0.5))
            fn = lambda vi: (float(out[vi % 3] / wo), float(v0 + (ts[vi // 3] + Ls / 2) / (2.0 * wo)))
            k_ = float(rng.uniform(0.82, 0.95))
            T = np.tile(np.array([0.92 * k_, 0.86 * k_, 0.74 * k_, 1.0]), (len(V2), 1))
            _ground_piece(C, occ, V2, QA, _grid_uv(QA, fn), SAND, tint=T, kind='spill'); _mk('spill')


# ---------------------------------------------------------------- SCAR (V9): scorch on the ground
def _bounds_of(W, m, s=1.0):
    try:
        lo, hi = W.B(m)
        return (hi[0] - lo[0]) / 2 * abs(s), (hi[1] - lo[1]) / 2 * abs(s)
    except Exception:
        return None


def _wrecks(W, rows):
    """(x, y, hx, hy, yaw deg) of the burnt wrecks: W.wrecks when mv_places fills it (dicts x, y / o[, yaw, model] or (model, x, y,
    yaw) rows), else the vehicles more than 1,500 u from both bases and the crash site's hulk"""
    import mv_dress_mil as D
    out = []
    WR = getattr(W, 'wrecks', None)
    if WR:
        for w in WR:
            try:
                if isinstance(w, dict):
                    o = w.get('o') or (w.get('x'), w.get('y')); m = w.get('model', '') or ''; yw = float(w.get('yaw', 0.0) or 0.0)
                else: m, o, yw = w[0], (w[1], w[2]), float(w[3] if len(w) > 3 and w[3] is not None else 0.0)
                b = _bounds_of(W, m) if m else None; hx, hy = (b if b else (90.0, 50.0))
                out.append((float(o[0]), float(o[1]), hx, hy, yw))
            except Exception:
                _mk('wreck_unread')
        MSTATS['wreck_src'] = 'W.wrecks'
        return out
    MSTATS['wreck_src'] = 'heuristic'
    for m, x, y, z, yaw, s in rows:
        nm = m.split('/')[-1]
        if 'ox_cart' in nm: continue
        hulk = any(k in nm for k in WRECK_KEYS)
        if not (hulk or D.veh_kind(m)): continue
        if hulk or min(math.hypot(x - L.CT_BASE[0], y - L.CT_BASE[1]), math.hypot(x - L.T_BASE[0], y - L.T_BASE[1])) > 1500.0:
            b = _bounds_of(W, m, s); hx, hy = (b if b else (90.0, 50.0))
            out.append((x, y, hx, hy, yaw))
    return out


def scars(W, C, occ, rng):
    for (cx, cy, r, dep) in L.CRATERS:
        if not L.in_play(cx, cy): continue
        sz = 2.6 * r; n = int(np.clip(round(sz / 24.0), 6, 16))          # 24-u quads: the bowl is followed, not bridged
        _patch(C, occ, cx, cy, sz, float(rng.uniform(0, 360)), SCORCH, n, (0.8, 0.78, 0.75, 0.8), 'scorch_crater', min_quads=3)
    for (x, y, hx, hy, yw) in _wrecks(W, occ.rows):
        sz = 2.0 * max(hx, hy) + 80.0; n = int(np.clip(round(sz / 24.0), 6, 14))
        box = (x, y, hx + 2.0, hy + 2.0, math.radians(yw))
        _patch(C, occ, x, y, sz, float(rng.uniform(0, 360)), SCORCH, n, (1.0, 1.0, 1.0, 0.9), 'scorch_wreck', keep_out=[box], min_quads=3)
    import vmaplib as VL
    for e in list(getattr(VL, 'new_children', [])):
        if getattr(e, 'type', None) != 'CMapEntity': continue
        ep = e.get('entity_properties')
        if ep is None or ep.get('classname') != 'info_particle_system': continue
        fx = (ep.get('effect_name') or '').lower()
        if not any(k in fx for k in FIRE_KEYS) or 'rain' in fx or 'sky' in fx: continue
        o = e.get('origin') or (0, 0, 0); g = float(L.height(np.array([float(o[0])]), np.array([float(o[1])]))[0])
        if float(o[2]) - g > 160.0: continue
        _patch(C, occ, float(o[0]), float(o[1]), float(rng.uniform(120.0, 170.0)), float(rng.uniform(0, 360)), SCORCH, 6, (1.0, 1.0, 1.0, 0.85), 'scorch_fire')


# ---------------------------------------------------------------- POCK / PLASTER (V9): walls
def _wall_decal(C, FC, hp, nh, cu, cz, w, h, mat, uv, off, PB=None, tint=None, kind='pock', n=2, only=None):
    """a w x h decal on the face found at hp (normal nh), cu along it, centred at z cz, conformed to the face (_conform) off u out.
    only (r6 review): Faces of the surface the decal may lie on (a model's plaster wall material): every vertex must land on it
    within 0.3 u of where it lands on FC, so a patch never runs over a door leaf, a window or a frame of another material"""
    tg = np.array([-nh[1], nh[0], 0.0])
    cen = np.array([hp[0], hp[1], cz]) + tg * cu; rad = 0.5 * math.hypot(w, h)
    for c2, r2, n2, o2 in _WD:                          # no two wall decals overlap at offsets under ZF_D apart (z-fight)
        if abs(o2 - off) < 0.5 and float(np.dot(n2, nh)) > 0.5 and np.linalg.norm(c2 - cen) < rad + r2: _mk(kind + '_overlap'); return False
    us = np.linspace(-w / 2, w / 2, n + 1); zs = np.linspace(cz + h / 2, cz - h / 2, n + 1)
    P0 = np.array([[np.array([hp[0], hp[1], zz]) + tg * (cu + u_) for u_ in us] for zz in zs])
    P, ok = _conform(FC, P0, nh, off, tol=6.0)
    if not ok.all(): _mk(kind + '_conform'); return False
    if only is not None:
        Po, oko = _conform(only, P0, nh, off, tol=6.0)
        if not oko.all() or float(np.abs(Po - P).max()) > 0.3: _mk(kind + '_opening'); return False
    if PB is not None and _in_boxes(PB, P.reshape(-1, 3), nh[:2]).any(): _mk(kind + '_prop'); return False
    UV = [[(uv[0] + (uv[2] - uv[0]) * j / n, uv[1] + (uv[3] - uv[1]) * i / n) for j in range(n + 1)] for i in range(n + 1)]
    V, F, U = _grid_faces(P, UV, nh)
    if len(F) < n * n: _mk(kind + '_fold'); return False
    T = np.ones((len(V), 4)) if tint is None else np.tile(np.asarray(tint, float), (len(V), 1))
    C.add(V, F, U, mat, tint=T); _mk(kind); _mk(kind + '_quads', len(F)); _WD.append((cen, rad, np.asarray(nh, float), off))
    return True


def _cluster(C, FC, hp, nh, g, ztop, rng, PB, kind, k):
    """k bullet holes (15 %: the big one) 80-170 u up, +-42 u along the face"""
    placed = 0
    for j in range(k):
        big = rng.uniform() < 0.15
        s = float(rng.uniform(24.0, 34.0) if big else rng.uniform(10.0, 22.0))
        cz = g + float(rng.uniform(80.0, 170.0)); cu = float(rng.uniform(-42.0, 42.0))
        mat = HOLE_BIG if big else HOLES[rng.randint(len(HOLES))]
        if cz + s / 2 > ztop - 6.0: continue
        if _wall_decal(C, FC, hp, nh, cu, cz, s, s, mat, (0, 0, 1, 1), POCK_OFF, PB=PB, kind=kind, n=1 if s < 16 else 2): placed += 1
    return placed


def _flag_d(x, y):
    return float(min(math.hypot(x - c[0], y - c[1]) for _, _, c in L.FLAGS))


def pocks(W, C, rng):
    """stone walls within 900 u of a flag, the face turned away from it (the side attackers shoot at); 34 clusters at most"""
    FC = _FC_CACHE[0]
    if FC is None: FC = Faces(getattr(W, 'view_solids', None) or []); _FC_CACHE[0] = FC
    st = getattr(W, 'stone', None)
    if st is None: return
    E = []
    for p in face_spots(st, 60.0):
        if _flag_d(p[0], p[1]) > 900.0 or p[2] - p[3] < 110.0: continue
        fl = min((c for _, _, c in L.FLAGS), key=lambda c: math.hypot(p[0] - c[0], p[1] - c[1]))
        d = np.array([p[0] - fl[0], p[1] - fl[1]]); d /= max(np.linalg.norm(d), 1e-9)
        if float(d @ np.array(p[4])) > 0.3: E.append(p)
    MSTATS['pock_spots'] = len(E)
    if not E: return
    keep = thin(E, lambda p: 220.0, rng)
    PB = _prop_boxes(W, zone=lambda x, y: np.array([_flag_d(a, b) < 1000.0 for a, b in zip(np.atleast_1d(x), np.atleast_1d(y))]))
    nc = 0
    for (x, y, zt, g, n, zb) in keep:
        if nc >= 34: break
        fr = _face_frame(FC, x, y, g + 120.0, n)
        if fr is None: _mk('pock_noface'); continue
        nh, hp = fr
        if _cluster(C, FC, hp, nh, g, zt, rng, PB, 'pock', int(rng.randint(2, 5))): nc += 1
    MSTATS['pock_clusters'] = nc


def _model_tris(m, x, y, z, yaw, s, key=None):
    """a placed model's own triangles (mv_shots.model_parts: its SMD / glb) in world space (n, 3, 3), or None. key (r6 review): only
    the parts whose texture key holds it"""
    import mv_shots as MS
    parts = MS.model_parts(m)
    if key is not None: parts = [p for p in (parts or []) if key in str(p[3] or '').lower()]
    if not parts: return None
    T = np.concatenate([np.asarray(p[0], float).reshape(-1, 3, 3) for p in parts])
    a = math.radians(yaw); R = np.array([[math.cos(a), -math.sin(a), 0.0], [math.sin(a), math.cos(a), 0.0], [0.0, 0.0, 1.0]])
    return (T.reshape(-1, 3) @ R.T * s + np.array([x, y, z])).reshape(-1, 3, 3)


def buildings(W, C, rows, rng):
    """plaster damage on the school and the shrine; bullet pocking on the concrete near the flags (french_bunker, checkpoint, the
    bunkers), on the faces turned away from the nearest flag: ray cast on each model's own triangles"""
    for m, x, y, z, yaw, s in rows:
        nm = m.split('/')[-1][:-5]
        pl = MK_ON['plaster'] and nm in ('school', 'shrine')
        pk = MK_ON['pock'] and nm in ('french_bunker', 'checkpoint', 'bunker_large', 'bunker_small', 'fdc_bunker') and _flag_d(x, y) < 1500.0
        if not (pl or pk): continue
        try:
            T = _model_tris(m, x, y, z, yaw, s)
        except Exception as e:
            MSTATS['model_err'] = repr(e)[:100]; T = None
        b = _bounds_of(W, m)
        if T is None or b is None: _mk('model_missing'); continue
        FB = Faces([T]); lo, hi = W.B(m)
        FP = None
        if pl:                                   # (r6 review) the plaster wall material only: no patch over the door leaf / windows
            try:
                TP = _model_tris(m, x, y, z, yaw, s, key=PLASTER_WALL_KEY)
            except Exception:
                TP = None
            if TP is None: _mk('plaster_nowall'); pl = False
            else: FP = Faces([TP])
            if not (pl or pk): continue
        a = math.radians(yaw); f = np.array([math.cos(a), math.sin(a)]); nv = np.array([-f[1], f[0]])
        c = np.array([x, y]) + f * (hi[0] + lo[0]) / 2 * s + nv * (hi[1] + lo[1]) / 2 * s
        hx, hy = b[0] * s, b[1] * s
        fl = min((cc for _, _, cc in L.FLAGS), key=lambda cc: math.hypot(x - cc[0], y - cc[1]))
        for dn, ext, along in ((f, hx, hy), (-f, hx, hy), (nv, hy, hx), (-nv, hy, hx)):
            if pk and not pl and float(dn @ (c - np.array(fl[:2]))) < 0: continue
            want = int(rng.randint(1, 3)); got = 0; foot = False
            for j in range(8):                     # up to 8 tries a side for 1-2 patches (a patch over a window or a door does not conform)
                if got >= want: break
                t = float(rng.uniform(-0.6, 0.6)) * along
                p0 = c + dn * ext + np.array([-dn[1], dn[0]]) * t
                g = float(L.height(np.array([p0[0]]), np.array([p0[1]]))[0])
                fr = None
                for zz in (60.0, 90.0, 35.0):        # (cast from 40 u out to the middle: walls sit well inside a roof's or veranda's bounds)
                    d3 = np.array([dn[0], dn[1], 0.0]); O = np.array([[p0[0] + dn[0] * 40.0, p0[1] + dn[1] * 40.0, g + zz]])
                    t_, N_ = FB.cast(O, -d3, reach=ext + 40.0)
                    if not np.isfinite(t_[0]) or abs(N_[0][2]) > 0.3: continue
                    nh = np.array([N_[0][0], N_[0][1], 0.0]); l_ = np.linalg.norm(nh)
                    if l_ < 0.85 or float(nh @ d3) / l_ < 0.6: continue
                    fr = (nh / l_, O[0] - d3 * t_[0]); break
                if fr is None: _mk('bld_noface'); continue
                nh, hp = fr
                if pl:
                    w = float(rng.uniform(36.0, 80.0))
                    if _wall_decal(C, FB, hp, nh, 0.0, g + float(rng.uniform(40.0, 120.0)), w, w, PLASTER, (0, 0, 1, 1), 0.8, kind='plaster', only=FP): got += 1
                    if not foot and rng.uniform() < 0.7:
                        wf = float(rng.uniform(100.0, 170.0)); hf = 34.0; u0 = float(rng.uniform(0, 0.5))
                        foot = _wall_decal(C, FB, hp, nh, float(rng.uniform(-20, 20)), g + 1.0 + hf / 2, wf, hf, PLASTER_FOOT,
                                           (u0, 0.45, u0 + wf / 247.0, 1.0), 1.4, kind='plaster_foot', only=FP)
                if pk and _cluster(C, FB, hp, nh, g, z + hi[2] * s, rng, None, 'pock_bld', int(rng.randint(2, 5))): got += 1


# ---------------------------------------------------------------- entry
def build_marks(W, write=True):
    """round 6 (J5_ground): RUT, TRACK, SPILL, SCAR, POCK, PLASTER -> MSTATS. Runs after mv_dress_mil and mv_litter's mud (mv_litter.
    build_mud calls it). write=False keeps the Collectors in MSTATS['_collector'] / ['_collector_r'] (tests)"""
    import time
    MSTATS.clear(); _WD.clear()
    if not (ON and MARKS_ON): MSTATS['off'] = True; return MSTATS
    t0 = time.time()
    if _TER[0] is None and hasattr(getattr(W, 'T', None), 'grid'): _TER[0] = W.T; _TER[1].clear()
    occ = _Occ(W); MSTATS['t_occ'] = round(time.time() - t0, 1)
    MARKS_OCC[0] = occ                       # (fix round 23 Dec) kept: a later layer that lays ground strips (mv_village_life) must see these marks
    C = Collector(); CR = Collector()
    if MK_ON['rut']: ruts(W, CR, occ, np.random.RandomState(8811)); MSTATS['t_rut'] = round(time.time() - t0, 1)
    if MK_ON['track']: tracks(W, C, CR, occ, np.random.RandomState(8812)); MSTATS['t_track'] = round(time.time() - t0, 1)
    if MK_ON['spill']: spill(W, C, occ, np.random.RandomState(8813)); MSTATS['t_spill'] = round(time.time() - t0, 1)
    if MK_ON['scar']: scars(W, C, occ, np.random.RandomState(8814)); MSTATS['t_scar'] = round(time.time() - t0, 1)
    if MK_ON['pock']: pocks(W, C, np.random.RandomState(8815)); MSTATS['t_pock'] = round(time.time() - t0, 1)
    if MK_ON['plaster'] or MK_ON['pock']: buildings(W, C, occ.rows, np.random.RandomState(8816)); MSTATS['t_bld'] = round(time.time() - t0, 1)
    if write:
        n = 0; nt = 0
        for col, fade in ((CR, RUT_FADE), (C, MARKS_FADE)):
            for mesh, t_, (V, F, UV, M, T) in col.meshes():
                bake = BAKE or (MARKS_BAKE and any(m_ in LMG for m_ in M))
                e_ = vmesh.mesh_node(mesh, W.group, bake=bake, shadows=False, visexclude=True, physics='none', smoothing=60.0)
                if fade > 0:
                    e_.attr('fademindist')[2] = float(fade * 0.8); e_.attr('fademaxdist')[2] = float(fade)
                n += 1; nt += t_
        MSTATS['meshes'] = n; MSTATS['tris'] = nt
    else:
        MSTATS['_collector'] = C; MSTATS['_collector_r'] = CR
    MSTATS['seconds'] = round(time.time() - t0, 1)
    print('  marks (round 6): %s' % {k: v for k, v in MSTATS.items() if not k.startswith('_')})
    return MSTATS
