"""mg_monsoon round 7 (R7-B, PLAN_R7 item 2): the first-person ground layer where people stand. Jungle, litter and flora keep out of the two
bases, so there the flat grass picture met sandbags, tents and bunkers on a hard line. build(W) follows the real contact edges:

  FOOT     every placed thing that touches the ground (its own triangles near the terrain, else its bounds) and every solid world mesh are
           drawn into a 4-u raster round the zones below: foot (something meets the ground here), clearance (how high the lowest thing over
           the cell is), roof (under cover), tall (the thing is over 40 u). Nothing is hard-coded to a prop, so it follows whatever stands
           there when it runs.
  WEEDS    small modelled plants (leaves and blades as real geometry, no cards) 4-44 u off a foot: clumps with gaps between them, denser in
           corners and under the wire, thin on the walked lines, none on roads, pads, spawns, doors, seats, flags or under a roof.
           Under 14 u high; up to 24 u only within 12 u of something over 40 u high.
  SCRAPS   loose stones at the feet, spent cases round the emplaced guns, torn sandbags at sandbag walls, a few boards at doors and crates.
  SOIL     trodden soil round the same feet: a 12-u grid that follows the terrain, its vertex alpha falling with the distance, broken up by the
           picture's own alpha; it stops at mv_overlay's / mv_litter's ground overlays, roads and water.

All of it is world geometry: no prop_static, no physics, no shadow, vis-excluded, not baked (lit from the light probes like the overlays), one
mesh per 1,024-u cell, and NO fade: K3 measured that a faded piece becomes its own scene object, while unfaded overlay meshes merge per area.
Own random stream; nothing placed before it moves and nothing after it reads it.

Where it is called: mv_places.build() after mv_litter.build_mud (every prop, rut and mud patch is there): mv_places.NEARFIELD_LATE = True says so.
Without that hook mv_detail_ground.build() calls it at its own end: then the props of mv_dress_mil / mv_dress_temple come later and get no weeds,
and the soil's cells are claimed in mv_litter's raster so the later mud and ruts keep off them.
Flags: MV_NEARFIELD=0 off. MV_NF_WEEDS / MV_NF_SCRAPS / MV_NF_SOIL =0 one part off; MV_NF_TRIS (110000) cap of the standing geometry.
The world meshes have no wind: the weeds stand still.
AI-generated (Claude) for skink52, 22 Dec 2026. Checked offline and in our own renderer; not compiled, not seen in game."""
import os, math, time, zlib
import numpy as np
import layout as L
import p_nearfield as P

ON = os.environ.get('MV_NEARFIELD', '1') != '0'
PART = {k: os.environ.get('MV_NF_' + k.upper(), '1') != '0' for k in ('weeds', 'scraps', 'soil')}
TRI_CAP = int(os.environ.get('MV_NF_TRIS', '110000'))
C = 4.0                             # raster cell
LOW_H, TALL_H, TALL_D = 14.0, 24.0, 12.0
SOIL_OFF = 1.3                      # over the terrain mesh, along the normal (mv_overlay.G_OFF; mv_placecheck 15 wants 0.5)
SOIL_STEP = 12.0
ON_SOIL = 1.5                       # what lies flat on the ground is this much higher where the soil sheet is under it (else it sinks in or flickers)
SHEET_H = 3.4                       # a scene's cloth or mat: what is lower than this over the ground
STATS = {}
_OVL = []                           # the other ground overlays' triangles (one read per build)
SPOTS = []                          # (kind, x, y, height over the ground) of every weed and scrap, for the checks
DEBUG = []

NOT_FOOT = ('banyan', 'rubber_tree', 'tree', 'palm', 'foliage', 'fern', 'grass', 'weed', 'reed', 'taro', 'yucca', 'bush', 'plant', 'leaves', 'lily', 'rice_row', 'vine', 'ivy', 'root', 'puddle',
            'litter', 'lightshaft', 'shaft', 'rotor', 'smoke', 'crane_wires', 'bamboo_clump', 'flower', 'dogwood', 'shrub', 'nypa', 'mangrove', 'apache', '/hip/', 'huey')
WIRE = ('concertina', 'barbed', 'wire_coil')
FLAT = ('psp_pad', 'helipad', 'duckboard', 'mat_')            # walked on: nothing over their edge
BAG = ('sandbag', 'gun_pit', 'bunker', 'fdc')
BOARDS = ('crate', 'tent', 'hooch', 'camp_hut', 'bunker', 'latrine', 'conex', 'rack', 'supply')


def zones(W):
    """(x, y, radius, weight, name): where people stand. The bases first, then the flags, the other emplaced guns, bunkers and huts"""
    z = [(L.CT_BASE[0], L.CT_BASE[1], 1330.0, 1.0, 'ct'), (L.T_BASE[0], L.T_BASE[1], 1330.0, 1.0, 't')]
    for k, _, c in L.FLAGS: z.append((c[0], c[1], 620.0, 0.55, 'flag ' + k))
    s = getattr(W, 'sites', {}) or {}
    for m in s.get('mounts') or []:
        p = m['pos'] if isinstance(m, dict) else m; z.append((float(p[0]), float(p[1]), 260.0, 0.8, 'gun'))
    for a in (s.get('aid') or {}).values():
        if isinstance(a, dict) and a.get('pos'): z.append((float(a['pos'][0]), float(a['pos'][1]), 220.0, 0.6, 'aid'))
    for x, y, r in s.get('interiors') or []:
        if r < 220.0: z.append((float(x), float(y), float(r) + 90.0, 0.6, 'hut'))
    return z


def gz(x, y):
    import mv_litter as ML
    return ML._gz(x, y)


# ---------------------------------------------------------------- the raster
class Raster:
    """4-u cells over one window (zones that touch share one)"""
    def __init__(s, x0, y0, x1, y1):
        s.x0, s.y0 = math.floor(x0 / C) * C, math.floor(y0 / C) * C; s.nx, s.ny = int((x1 - s.x0) / C) + 1, int((y1 - s.y0) / C) + 1; sh = (s.nx, s.ny)
        for k in ('foot', 'flat', 'wire', 'bag', 'brd', 'stone', 'roof', 'soil', 'hug', 'bank'): setattr(s, k, np.zeros(sh, bool))
        s.clear = np.full(sh, 1e4, 'f4'); s.top = np.zeros(sh, 'f4')
        s.X, s.Y = np.meshgrid(s.x0 + (np.arange(s.nx) + 0.5) * C, s.y0 + (np.arange(s.ny) + 0.5) * C, indexing='ij')
        s.g = gz(s.X.ravel(), s.Y.ravel()).reshape(sh)

    def ij(s, x, y):
        i = np.floor((np.asarray(x, float) - s.x0) / C).astype(np.int64); j = np.floor((np.asarray(y, float) - s.y0) / C).astype(np.int64)
        return i, j, (i >= 0) & (j >= 0) & (i < s.nx) & (j < s.ny)

    def near_sheet(s, Q):
        """marks the cells where a level face lies at the height the soil sheet will have"""
        i, j, ok = s.ij(Q[:, 0], Q[:, 1]); i, j, z = i[ok], j[ok], Q[ok, 2]; h = z - s.g[i, j]; k = (h > SOIL_OFF - 0.65) & (h < SOIL_OFF + 0.75); s.hug[i[k], j[k]] = True

    def at(s, A, x, y):
        from scipy import ndimage as ND
        return ND.map_coordinates(np.asarray(A, 'f4'), [(np.asarray(x) - s.x0) / C - 0.5, (np.asarray(y) - s.y0) / C - 0.5], order=1, mode='nearest')

    def draw(s, Q, kind):
        """points Q (n, 3) on a thing's surface. kind: 'solid' | 'flat' | 'wire' | 'stone' (a world mesh) | 'net' (a canopy: no foot, no roof)"""
        i, j, ok = s.ij(Q[:, 0], Q[:, 1]); i, j, z = i[ok], j[ok], Q[ok, 2]
        if not len(i): return
        h = z - s.g[i, j]; k = (h > -9.0) & (h < 7.0)
        if kind == 'wire': s.wire[i[k], j[k]] = True; return
        if kind != 'net':
            if kind == 'bank': s.bank[i[k], j[k]] |= ~s.foot[i[k], j[k]]; kind = 'stone'      # (playtest 10 review) ground, not a thing's foot: see soil()
            else: s.bank[i[k], j[k]] = False
            s.foot[i[k], j[k]] = True
            if kind == 'flat': s.flat[i[k], j[k]] = True; return
            if kind == 'stone': s.stone[i[k], j[k]] = True
            r = (h > 72.0) & (h < 420.0); s.roof[i[r], j[r]] = True
            np.maximum.at(s.top, (i, j), np.where(h < 420.0, h, 0.0).astype('f4'))
        k = h > -2.0; np.minimum.at(s.clear, (i[k], j[k]), h[k].astype('f4'))


def _sample(T, step=3.6):
    """points over triangles T (n, 3, 3), no gap over about step, corners included"""
    if not len(T): return np.zeros((0, 3))
    e = np.max([np.linalg.norm(T[:, a] - T[:, b], axis=1) for a, b in ((1, 0), (2, 0), (2, 1))], axis=0); n = np.clip(np.ceil(e / step).astype(int), 1, 160); out = []
    for k in np.unique(n):
        t = T[n == k]; a, b = np.meshgrid(np.arange(k + 1) / k, np.arange(k + 1) / k); m = a + b <= 1.0 + 1e-9; a, b = a[m], b[m]; st = max(1, 2000000 // len(a))
        for q in range(0, len(t), st):
            u = t[q:q + st]; out.append((u[:, None, 0] * (1 - a - b)[None, :, None] + u[:, None, 1] * a[None, :, None] + u[:, None, 2] * b[None, :, None]).reshape(-1, 3))
    return np.concatenate(out)


def _cut(T, x0, y0, x1, y1, z0, z1, size=72.0):
    """triangles cut down to `size`-u pieces, the pieces outside the box dropped on the way (a wall's upper half is never sampled)"""
    out = []
    while len(T):
        lo, hi = T.min(1), T.max(1); T = T[(hi[:, 0] > x0) & (lo[:, 0] < x1) & (hi[:, 1] > y0) & (lo[:, 1] < y1) & (hi[:, 2] > z0) & (lo[:, 2] < z1)]
        if not len(T): break
        e = np.stack([np.linalg.norm(T[:, (k + 1) % 3] - T[:, k], axis=1) for k in range(3)], 1); k = e.argmax(1); big = e.max(1) > size; out.append(T[~big]); T, k = T[big], k[big]
        if not len(T): break
        r = np.arange(len(T)); a, b, c = T[r, k], T[r, (k + 1) % 3], T[r, (k + 2) % 3]; m = (a + b) / 2; T = np.concatenate([np.stack([a, m, c], 1), np.stack([m, b, c], 1)])
    return np.concatenate(out) if out else np.zeros((0, 3, 3))


def _level(T):
    """the triangles that lie level and face up"""
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); return T[n[:, 2] > 0.97 * np.maximum(np.linalg.norm(n, axis=1), 1e-9)]


_CLOUD = {}; _TOPS = {}
def tops(model):
    """points on a model's level faces: a tray or a log's flat lying at the soil sheet's own height would flicker with it"""
    if model not in _TOPS:
        Q = np.zeros((0, 3))
        try:
            import mv_shots as MS
            ps = MS.model_parts(model)
            if ps: Q = _sample(_level(np.concatenate([np.asarray(p[0], float).reshape(-1, 3, 3) for p in ps])), 2.5)
        except Exception: pass
        _TOPS[model] = Q[np.unique(np.round(Q / 2.0).astype(np.int64), axis=0, return_index=True)[1]] if len(Q) else Q
    return _TOPS[model]


def cloud(W, model):
    """a model's surface as points on a 2-u lattice (its own triangles; its bounds box where the mesh cannot be read)"""
    if model not in _CLOUD:
        T = None
        try:
            import mv_shots as MS
            ps = MS.model_parts(model)
            if ps: T = np.concatenate([np.asarray(p[0], float).reshape(-1, 3, 3) for p in ps])
        except Exception: T = None
        if T is None or not len(T):
            try: lo, hi = W.B(model)
            except Exception: lo, hi = (-12, -12, 0), (12, 12, 24)
            STATS['bounds_only'] = STATS.get('bounds_only', 0) + 1; (x0, y0, z0), (x1, y1, z1) = lo, hi
            c = np.array([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], float)
            T = c[np.array([(0, 1, 2), (0, 2, 3), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)])]
        Q = _sample(T); _CLOUD[model] = Q[np.unique(np.round(Q / 2.0).astype(np.int64), axis=0, return_index=True)[1]]
    return _CLOUD[model]


def _rot(p, y, r):
    p, y, r = (math.radians(a) for a in (p, y, r)); cp, sp, cy, sy, cr, sr = math.cos(p), math.sin(p), math.cos(y), math.sin(y), math.cos(r), math.sin(r)
    return np.array([[cp * cy, sp * sr * cy - cr * sy, sp * cr * cy + sr * sy], [cp * sy, sp * sr * sy + cr * cy, sp * cr * sy - sr * cy], [-sp, cp * sr, cp * cr]])


def props(W):
    """every placed prop: (model, origin, angles, scales)"""
    import vmaplib as VL
    out = []
    for e in VL.new_children:
        if getattr(e, 'type', None) != 'CMapEntity': continue
        ep = e.get('entity_properties')
        if ep is None or ep.get('classname') not in ('prop_static', 'prop_dynamic', 'prop_physics_override', 'prop_physics_multiplayer'): continue
        m = ep.get('model') or ''
        if m.endswith('.vmdl'): out.append((m, e.get('origin'), e.get('angles') or (0, 0, 0), e.get('scales') or (1, 1, 1)))
    return out


def fill(W, R, rows):
    x1, y1 = R.x0 + R.nx * C, R.y0 + R.ny * C; n = 0
    for m, o, a, s in rows:
        if not (R.x0 - 300 < o[0] < x1 + 300 and R.y0 - 300 < o[1] < y1 + 300): continue
        nm = m.lower(); b = nm.split('/')[-1]
        if any(k in nm for k in NOT_FOOT) and 'sandbag' not in b: continue
        kind = 'wire' if any(k in b for k in WIRE) else 'flat' if any(k in b for k in FLAT) else 'net' if 'camo_net' in b else 'solid'
        Q = (cloud(W, m) * np.array(s, float)) @ _rot(*[float(v) for v in a]).T + np.array(o, float); R.draw(Q, kind); n += 1
        if kind == 'solid':
            Q2 = tops(m)
            if len(Q2): R.near_sheet((Q2 * np.array(s, float)) @ _rot(*[float(v) for v in a]).T + np.array(o, float))
            for keys, A in ((BAG, R.bag), (BOARDS, R.brd)):
                if not any(k in b for k in keys): continue
                i, j, ok = R.ij(Q[:, 0], Q[:, 1]); i, j = i[ok], j[ok]; q = Q[ok, 2] < R.g[i, j] + 10.0; A[i[q], j[q]] = True
    for T in getattr(W, 'view_solids', None) or []:
        T0 = T; T = np.asarray(T, float).reshape(-1, 3, 3)
        if not len(T): continue
        lo, hi = T.min(1), T.max(1); k = (hi[:, 0] > R.x0) & (lo[:, 0] < x1) & (hi[:, 1] > R.y0) & (lo[:, 1] < y1)
        if not k.any(): continue
        T = _cut(T[k], R.x0, R.y0, x1, y1, float(R.g.min()) - 40.0, float(R.g.max()) + 330.0); c = T.mean(1); i, j, _ = R.ij(c[:, 0], c[:, 1]); g = R.g[np.clip(i, 0, R.nx - 1), np.clip(j, 0, R.ny - 1)]
        T = T[(T[:, :, 2].min(1) < g + 330.0) & (T[:, :, 2].max(1) > g - 40.0) & ~((T[:, :, 2].min(1) > g + 40.0) & (np.abs(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])[:, 2]) < 1.0))]      # (upright faces off the ground say nothing here)
        if len(T): R.draw(_sample(T), 'bank' if any(T0 is q for q in getattr(W, 'bank_solids', ())) else 'stone'); T = _level(T); R.near_sheet(_sample(T)) if len(T) else None
    return n


def overlay_tris(W):
    """(n, 3, 2): the up-facing triangles of every non-solid world mesh so far (mv_overlay's strips and marks, mv_litter's patches, mud, ruts) and
    a square for every flat ground prop: the soil keeps off them (two sheets a hair apart flicker)"""
    import vmaplib as VL
    out = []
    for e in VL.new_children:
        if getattr(e, 'type', None) != 'CMapMesh' or e.get('physicsType') != 'none': continue
        md = e.get('meshData'); pos = next((np.array(q.get('data'), float) for q in md.get('vertexData').get('streams') if q.name.startswith('position')), None); fei, evi, nxt, vdi = (md.get(k) for k in ('faceEdgeIndices', 'edgeVertexIndices', 'edgeNextIndices', 'vertexDataIndices'))
        if pos is None or not len(pos): continue
        T = []
        for he in fei:
            l_ = []; h = he
            for _ in range(64):
                l_.append(vdi[evi[h]]); h = nxt[h]
                if h == he: break
            T += [(l_[0], l_[k], l_[k + 1]) for k in range(1, len(l_) - 1)]
        out.append(pos[np.array(T, np.int64).reshape(-1, 3)])
    T = np.concatenate(out) if out else np.zeros((0, 3, 3)); n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); return T[np.abs(n[:, 2]) > 0.5 * np.maximum(np.linalg.norm(n, axis=1), 1e-9)]


def occupied(W, R, rows):
    """the raster's cells another ground overlay covers, one cell more all round"""
    from scipy import ndimage as ND
    if not _OVL: _OVL.append(overlay_tris(W))
    M = np.zeros(R.foot.shape, bool); T = _OVL[0]; g = R.g; c = T.mean(1) if len(T) else np.zeros((0, 3)); i, j, ok = R.ij(c[:, 0], c[:, 1]) if len(T) else (np.zeros(0, int),) * 3
    if len(T):
        k = np.zeros(len(T), bool); k[ok] = np.abs(c[ok, 2] - g[i[ok], j[ok]]) < 14.0; Q = _sample(T[k], 3.0); i, j, ok = R.ij(Q[:, 0], Q[:, 1]); M[i[ok], j[ok]] = True
    single = ('/vg_can.', '/vg_ruck.', '/vg_ruck_t.')
    for m, o, a, s_ in rows:      # (map join) the scene sets too: their cloths and cases lie lower than the soil sheet
        if ('/vg_' in m and not any(k in m for k in single) or any(k in m for k in ('urban_puddle', 'detail_debris', 'ground_leaves', 'tree_root_cluster', 'tarp', 'poncho', 'ground_sheet'))) and R.x0 < o[0] < R.x0 + R.nx * C and R.y0 < o[1] < R.y0 + R.ny * C:
            Q = (cloud(W, m) * np.array(s_, float)) @ _rot(*[float(v) for v in a]).T + np.array(o, float); i, j, ok = R.ij(Q[:, 0], Q[:, 1]); M[i[ok], j[ok]] = True
    M = ND.binary_dilation(M, iterations=1) | R.hug
    for m, o, a, s_ in rows:                                       # (round 7 review) mv_vignette's scenes lie on cloths, mats and spread nets 1-2 u thick: the soil sheet would lie over their rims (a spoil heap's foot may go under it)
        if '/vg_' not in m or 'sandfill' in m or not (R.x0 < o[0] < R.x0 + R.nx * C and R.y0 < o[1] < R.y0 + R.ny * C): continue
        Q = (cloud(W, m) * np.array(s_, float)) @ _rot(*[float(v) for v in a]).T + np.array(o, float); i, j, ok = R.ij(Q[:, 0], Q[:, 1]); i, j, h = i[ok], j[ok], Q[ok, 2] - g[i[ok], j[ok]]
        if not len(i): continue
        i0, j0 = i.min(), j.min(); t = np.full((i.max() - i0 + 5, j.max() - j0 + 5), -9.0); np.maximum.at(t, (i - i0 + 2, j - j0 + 2), h); sheet = ND.binary_opening((t > -2.0) & (t < SHEET_H), structure=np.ones((2, 2), bool))
        x, y = np.nonzero(ND.binary_closing(sheet, iterations=2) & (t > -2.0)); M[x + i0 - 2, y + j0 - 2] = True
    return M


# ---------------------------------------------------------------- where it may stand
def _noise(x, y, s, seed):
    from noise import fbm
    return np.asarray(fbm(np.asarray(x) / s, np.asarray(y) / s, 0.5, 3, seed=seed), float)


def _segd(X, Y, a, b):
    a, b = np.asarray(a, float)[:2], np.asarray(b, float)[:2]; d = b - a; t = np.clip(((X - a[0]) * d[0] + (Y - a[1]) * d[1]) / max(float(d @ d), 1e-6), 0, 1)
    return np.hypot(X - a[0] - t * d[0], Y - a[1] - t * d[1])


def fields(W, R, Z):
    """the maps the placing reads: d (to a foot), corner, walk (0..1), w (zone weight), ban (nothing here), low (at most this high)"""
    from scipy import ndimage as ND
    F = {}; X, Y = R.X, R.Y; foot = R.foot; sh = foot.shape; s_ = getattr(W, 'sites', {}) or {}
    near = lambda M: ND.distance_transform_edt(~M) * C if M.any() else np.full(sh, 1e4)
    F['d'] = near(foot); F['dt'] = near(foot & (ND.maximum_filter(R.top, 5) > 40.0) & ~R.flat); F['dw'] = near(R.wire)
    F['bag'] = near(R.bag); F['brd'] = near(R.brd); F['flat'] = near(R.flat); F['big'] = near(R.stone & (ND.maximum_filter(R.top, 7) > 170.0)); F['kit'] = near(foot & ~(R.stone & (ND.maximum_filter(R.top, 7) > 170.0)))
    F['corner'] = ND.gaussian_filter((foot & ~R.flat).astype('f4'), 24.0 / C)
    w = np.zeros(sh); ws = np.zeros(sh)
    for x, y, r, k, nm in Z:
        q = np.clip((r - np.hypot(X - x, Y - y)) / 140.0, 0, 1); ws = ws if nm.startswith('flag') else np.maximum(ws, q); w = np.maximum(w, k * q)
    # inside a base's ring of works, not out at the wire
    for c in (L.CT_BASE, L.T_BASE): w = np.where(np.hypot(X - c[0], Y - c[1]) < 1330.0, np.maximum(w * np.clip(1.0 - (np.hypot(X - c[0], Y - c[1]) - 1110.0) / 200.0, 0.10, 1.0), 0.0), w)
    F['w'] = w; F['ws'] = np.where(np.minimum(np.hypot(X - L.CT_BASE[0], Y - L.CT_BASE[1]), np.hypot(X - L.T_BASE[0], Y - L.T_BASE[1])) < 1330.0, np.clip((w - 0.28) * 5.0, 0, 1), ws); ban = np.zeros(sh, bool); low = np.full(sh, LOW_H)
    roof = ND.binary_closing(R.roof, iterations=3); F['roof'] = roof; ban |= ND.binary_erosion(roof, iterations=int(28 / C))
    for x, y, r in s_.get('interiors') or []: ban |= (np.hypot(X - x, Y - y) < r * 0.55) & roof
    ban |= R.stone & (R.top > 1.0)                                # a stone or deck face over the ground is a floor, not soil
    for hw, pts in L.ROADS: ban |= L.seg_dist(X.ravel(), Y.ravel(), pts)[0].reshape(sh) < hw + 6.0
    for _, _, c in L.FLAGS: ban |= np.hypot(X - c[0], Y - c[1]) < 130.0
    fb, cp = L.firebase(), L.camp(); pts = [(p, 44.0) for p in list(fb['spawns']) + list(cp['spawns'])]
    for k, _, _c in L.FLAGS: pts += [(p, 40.0) for p in L.flag_spawns(k)]
    for m in s_.get('mounts') or []:
        if isinstance(m, dict) and m.get('seat') is not None: pts.append((m['seat'], 34.0))
    for b in (s_.get('board') or {}).values(): pts += [(q, 30.0) for q in b.get('seats', [])] if isinstance(b, dict) else []
    for k in (s_.get('kit') or {}).values(): pts.append((k, 60.0))
    for l_ in (s_.get('racks') or {}).values(): pts += [(q, 44.0) for q in l_]
    for a in (s_.get('aid') or {}).values(): pts += [(a['prompt'], 40.0)] if isinstance(a, dict) and a.get('prompt') else []
    for l_ in (s_.get('guns') or {}).values(): pts += [(q, 95.0) for q in l_]                  # the howitzers and rocket rails are entities (mv_entities, later)
    for p, r in pts: ban |= np.hypot(X - float(p[0]), Y - float(p[1])) < r
    for p in getattr(L, 'TUNNEL_PORTALS', []): ban |= np.hypot(X - p[0], Y - p[1]) < 150.0
    for x0, y0, x1, y1, z in s_.get('surfaces') or []: ban |= (X > x0 - 8) & (X < x1 + 8) & (Y > y0 - 8) & (Y < y1 + 8)
    # walked: the lines between the spawn ring and what people go to, and in front of doors
    walk = np.zeros(sh)
    def line(a, b, r=46.0): np.maximum(walk, np.clip(1.25 - _segd(X, Y, a, b) / r, 0, 1), out=walk)
    for q in (fb, cp):
        hub = np.mean(np.asarray(q['spawns'], float)[:, :2], 0)
        for t in list(q.get('pads', [])) + [q[k] for k in ('gate', 'ammo', 'toc') if q.get(k) is not None] + list(q.get('guns', q.get('rockets', []))) + list(q.get('aa', [])): line(hub, t)
        r_ = q.get('road_in') or []
        for a, b in zip(r_[:-1], r_[1:]): line(a, b, 60.0)
    for m in getattr(W, 'mud_spots', None) or []:
        if isinstance(m, dict) and str(m.get('src', '')).startswith('door'):
            a = math.radians(float(m.get('dir') or 0.0)); u = np.array([math.cos(a), math.sin(a)]); p = np.array([m['x'], m['y']], float); line(p - 30 * u, p + 70 * u, 38.0)
    F['walk'] = walk
    for l_ in (s_.get('pads') or {}).values():                     # low round the pads
        for p in l_: low = np.where(np.hypot(X - p[0], Y - p[1]) < 235.0, 9.0, low)
    import mv_overlay as OV
    q = w > 0; dry = np.zeros(sh, bool); dry[q] = OV.dry(X[q], Y[q], R.g[q], moat_band=True); ban |= ~dry
    gx, gy = np.gradient(ND.gaussian_filter(R.g, 2.0), C); F['slope'] = np.degrees(np.arctan(np.hypot(gx, gy))); ban |= F['slope'] > 38.0
    if getattr(L, 'RING', None) is not None: ban |= ~np.asarray(L.in_ring(X.ravel(), Y.ravel(), 40.0)).reshape(sh)
    F['ban'] = ban; F['low'] = low; return F


# ---------------------------------------------------------------- placing
class Bin:
    """standing pieces per 1,024-u cell"""
    def __init__(s): s.c = {}; s.tris = 0; s.n = {}
    def add(s, kind, sh, x, y, z, yaw, sc=1.0, tint=(1, 1, 1), tilt=None, ground=None):
        c_, s_ = math.cos(yaw), math.sin(yaw); M = np.array([[c_, -s_, 0], [s_, c_, 0], [0, 0, 1.0]]); M = M if tilt is None else tilt @ M
        V = sh['V'] * sc @ M.T; s.c.setdefault((int(x // 1024), int(y // 1024)), []).append((V + np.array([x, y, z]), sh, sh['N'] @ M.T, np.asarray(tint, float)))
        s.tris += sh['tris']; s.n[kind] = s.n.get(kind, 0) + 1; SPOTS.append((kind, float(x), float(y), float(V[:, 2].max()) + z - (z if ground is None else ground)))


def _slope_m(x, y, e=5.0):
    """the rotation that leans +z onto the terrain's normal at (x, y)"""
    g = gz(np.array([x + e, x - e, x, x]), np.array([y, y, y + e, y - e])); n = np.array([-(g[0] - g[1]) / (2 * e), -(g[2] - g[3]) / (2 * e), 1.0]); n /= np.linalg.norm(n)
    v = np.cross((0, 0, 1.0), n); K_ = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]]); return np.eye(3) + K_ + K_ @ K_ / (1.0 + float(n[2]))


def weeds(W, R, F, B, rng, lib, cap):
    """clumps, not singles: a centre drawn from the overgrown stretches of the feet, then 3-9 plants round it, the tall ones against the thing and the
    low ones outward; and a few low drifts of creeper out on the grass, off the walked lines"""
    X, Y, d = R.X, R.Y, F['d']; dd = np.minimum(d, F['dw'] + 3.0)
    n1 = np.clip(_noise(X, Y, 120.0, 7301) * 1.5 + 0.5, 0, 1); n2 = np.clip(_noise(X, Y, 34.0, 7302) * 1.5 + 0.5, 0, 1); cor = np.clip(F['corner'] / 0.30, 0, 1.4)
    over = np.clip((n1 * 0.62 + n2 * 0.38 - 0.48 + 0.20 * cor + 0.13 * (F['dt'] < 26.0)) * 4.0, 0, 1); over = np.maximum(over, 0.24 * ((F['dt'] < 15.0) & (F['kit'] < 15.0))); wire = (F['dw'] < d) * 1.0
    free = ~(F['ban'] | (d < 3.0) | (F['flat'] < 7.0)) & (F['w'] > 0.05); calm = np.maximum(1.0 - 0.94 * np.clip(F['walk'], 0, 1), 0.75 * (F['dt'] < 16.0))      # (nobody walks along the foot of a wall)
    pr = over * np.clip(1.0 - (dd - 13.0) / 16.0, 0, 1) * F['w'] ** 1.5 * calm * np.where((F['kit'] > 60.0) & (wire < 1), 0.22, 1.0) * np.where(F['dt'] < 26.0, 1.0, 0.50) * (1.0 - 0.8 * wire) * free
    taken = {}; got = 0; centres = {}

    def one(x, y, kind, o, k_=1.0, gap=0.42):
        """one plant, if there is room for it -> 1 / 0"""
        i, j, ok = R.ij(x, y); i, j = int(i), int(j)
        if not bool(ok) or not free[i, j] or rng.uniform() > calm[i, j] + 0.05: return 0
        near_t = float(F['dt'][i, j]) < TALL_D - 3.0
        if kind in ('tall', 'herb') and not (near_t and F['low'][i, j] > 10): kind = 'grass'
        sh = lib[kind][rng.randint(len(lib[kind]))]; lim = (TALL_H if kind in ('tall', 'herb') else float(F['low'][i, j])) - 0.4 - (up := ON_SOIL if R.soil[i, j] and kind in ('creeper', 'rosette') else 0.0); sc = min(rng.uniform(0.80, 1.20) * (0.78 + 0.30 * o) * k_ * (rng.uniform(1.0, 1.55) if kind == 'rosette' and near_t else 1.0), lim / sh['h'])
        if sc < 0.45: return 0
        r = 0.62 * sh['r'] * sc; ci, cj = int(x // 9), int(y // 9)
        if d[i, j] < 0.55 * r: return 0                             # its leaves would stand in the thing
        if any(math.hypot(x - a, y - b) < gap * (r + e) for u_ in (-1, 0, 1) for v_ in (-1, 0, 1) for a, b, e in taken.get((ci + u_, cj + v_), ())): return 0
        k = int(math.ceil(r * 0.6 / C)); w_ = R.clear[max(i - k, 0):i + k + 1, max(j - k, 0):j + k + 1]; hang = w_[(w_ > 5.0) & (w_ < 60.0)]
        if len(hang) and float(hang.min()) < sh['h'] * sc + 2.0 and not near_t: return 0      # something low over it (a truck's floor, a table)
        zz = gz(np.array([x, x + 4, x - 4, x, x]), np.array([y, y, y, y + 4, y - 4])); z = float(min(zz[0], zz.mean())) - 0.5 + up
        shade = (0.82 if F['roof'][i, j] else 1.0) * rng.uniform(0.90, 1.10) * (0.88 + 0.20 * float(n2[i, j])); hue = rng.uniform(-0.05, 0.05)
        B.add(kind, sh, x, y, z, rng.uniform(0, 6.2832), sc, tint=(shade * (1 + hue), shade, shade * (1 - hue)), tilt=_slope_m(x, y) if kind in ('creeper', 'rosette') else None, ground=float(zz[0]))
        taken.setdefault((ci, cj), []).append((x, y, r)); return 1

    def spread(P_, n, gap, maxn):
        """up to maxn centres drawn from the density P_, no two within gap"""
        cs = np.cumsum(P_.ravel()); out = []
        if cs[-1] <= 0: return out
        for q in np.searchsorted(cs, rng.uniform(0, cs[-1], n)):
            i, j = divmod(int(q), R.ny); x = R.x0 + (i + rng.uniform()) * C; y = R.y0 + (j + rng.uniform()) * C; ci, cj = int(x // gap), int(y // gap)
            if any(math.hypot(x - a, y - b) < gap for u_ in (-1, 0, 1) for v_ in (-1, 0, 1) for a, b in centres.get((ci + u_, cj + v_), ())): continue
            centres.setdefault((ci, cj), []).append((x, y)); out.append((x, y, i, j))
            if len(out) >= maxn: break
        return out
    # drifts first (a small fixed share), then the clumps until the cap
    centres.clear(); op = np.clip((n1 - 0.52) * 5, 0, 1) * (dd > 44.0) * (dd < 260.0) * np.clip((F['w'] - 0.75) * 6, 0, 1) * calm * free
    for x, y, i, j in spread(op, 400, 220.0, 8):
        a0 = rng.uniform(0, 6.2832); el = rng.uniform(1.3, 2.4); rr = rng.uniform(16.0, 30.0)
        for q in range(int(rr * rr * el / 42.0)):
            t, u = rng.uniform(0, 6.2832), math.sqrt(rng.uniform()) ** 1.3; px, py = rr * el * u * math.cos(t), rr * u * math.sin(t)
            got += one(x + px * math.cos(a0) - py * math.sin(a0), y + px * math.sin(a0) + py * math.cos(a0), 'creeper' if rng.uniform() < 0.70 else 'rosette' if rng.uniform() < 0.6 else 'grass', 0.4, k_=0.95 - 0.35 * u, gap=0.60)
    centres.clear(); n = int(min(float(pr.sum()) * C * C / 160.0, 12000)); gi, gj = np.gradient(d)
    for x, y, i, j in spread(pr, n, 21.0, 100000):
        if B.tris >= cap: STATS['weed_cap'] = STATS.get('weed_cap', 0) + 1; break
        o = float(over[i, j]); ux, uy = float(gi[i, j]), float(gj[i, j]); l_ = math.hypot(ux, uy) or 1.0; ux, uy = ux / l_, uy / l_; mix = rng.uniform()
        for q in range(int(2.5 + 6.5 * o * rng.uniform(0.6, 1.0))):
            s_, t_ = rng.normal(0, 10.5), abs(rng.normal(0, 8.0)) - 4.0; px, py = x - uy * s_ + ux * t_, y + ux * s_ + uy * t_; e = t_ + float(d[i, j]); u = rng.uniform()
            kind = ('tall' if u < 0.55 else 'herb') if e < 9.0 and o > 0.5 and u < 0.72 and mix > 0.35 else ('grass' if u < 0.62 else 'rosette' if u < 0.84 else 'creeper') if mix > 0.25 else ('rosette' if u < 0.5 else 'creeper' if u < 0.8 else 'grass')
            got += one(px, py, kind, o, k_=1.0 if e < 20.0 else 0.8)
    STATS['weeds'] = STATS.get('weeds', 0) + got


def scraps(W, R, F, B, rng, lib):
    n = STATS.setdefault('scraps', dict(stone=0, case=0, rag=0, plank=0))
    def drop(kind, sh, x, y, sc, tint, dz=0.0):
        i, j, k = R.ij(x, y); i, j = int(i), int(j)
        if not bool(k) or F['ban'][i, j] or R.foot[i, j] or R.clear[i, j] < sh['h'] * sc + 1.0 or F['flat'][i, j] < 6.0: return False
        g = float(gz(np.array([x]), np.array([y]))[0]); B.add(kind, sh, x, y, g + dz + (ON_SOIL if R.soil[i, j] else 0.0), rng.uniform(0, 6.2832), sc, tint=tint, tilt=_slope_m(x, y), ground=g); n[kind] += 1; return True
    # stones along the feet: many small, few big, in broken runs
    I, J = np.nonzero((F['d'] > 3.0) & (F['d'] < 30.0) & ~F['ban'] & (F['w'] > 0.3))
    if len(I):
        pn = np.clip(_noise(R.X[I, J], R.Y[I, J], 60.0, 7303) * 1.6 + 0.35, 0, 1) * F['w'][I, J] * np.exp(-F['d'][I, J] / 14.0); want = int(min(420, pn.sum() * C * C / 620.0, (pn > 0).sum()))
        for q in rng.choice(len(I), size=want, replace=False, p=pn / pn.sum()) if want else []:
            s = 0.8 + 2.6 * rng.uniform() ** 2.6; b = rng.uniform(0.72, 1.02)
            drop('stone', lib['stone'][rng.randint(len(lib['stone']))], R.X[I[q], J[q]] + rng.uniform(-2, 2), R.Y[I[q], J[q]] + rng.uniform(-2, 2), s, (b, b * 0.97, b * 0.92), dz=0.05 * s)
    # spent cases: thrown to the right of the gun and a little behind it
    for g in (getattr(W, 'sites', {}) or {}).get('mounts') or []:
        if not isinstance(g, dict): continue
        yw = math.radians(float(g.get('yaw', 0.0))); gx, gy = float(g['pos'][0]), float(g['pos'][1]); big = 1.35 if g.get('kind') in ('dshk', 'quad50', 'zpu4') else 1.15; c = 0
        for t in range(90):
            if c >= (34 if g.get('kind') in ('quad50', 'zpu4') else 24): break
            a = yw - math.pi / 2 + rng.normal(0, 0.55); r = 16.0 + abs(rng.normal(0, 17.0)); b = rng.uniform(0.75, 1.1)
            c += drop('case', lib['case'][0], gx + r * math.cos(a), gy + r * math.sin(a), big, (b, b * 0.97, b * 0.9), dz=0.12)
    # torn bags at the sandbag walls, boards at crates, tents and huts: spaced, never in a walked line
    for kind, near, lo, hi, gap, cap in (('rag', 'bag', 8.0, 22.0, 260.0, 27), ('plank', 'brd', 10.0, 26.0, 240.0, 20)):
        D = F[near]; I, J = np.nonzero((D > lo) & (D < hi) & (F['d'] > lo - 2) & ~F['ban'] & (F['walk'] < 0.35) & (F['w'] > 0.4) & (F['slope'] < 12.0)); done = []
        for q in rng.permutation(len(I)):
            if len(done) >= cap: break
            i, j = int(I[q]), int(J[q]); x, y = float(R.X[i, j]), float(R.Y[i, j])
            if any(math.hypot(x - a, y - b) < gap for a, b in done): continue
            sh = lib[kind][rng.randint(len(lib[kind]))]; rr = sh['r'] * 0.9; ang = rng.uniform(0, 6.2832)
            if kind == 'plank':                                    # along the thing it lies by, a little off square
                ang = math.atan2(D[i, min(j + 2, R.ny - 1)] - D[i, max(j - 2, 0)], D[min(i + 2, R.nx - 1), j] - D[max(i - 2, 0), j]) + math.pi / 2 + rng.normal(0, 0.22)
            t = np.linspace(-rr, rr, 9); tx, ty = x + t * math.cos(ang), y + t * math.sin(ang); a, b, k = R.ij(tx, ty)
            if not k.all() or R.foot[a, b].any() or F['ban'][a, b].any() or R.clear[a, b].min() < 5.0: continue
            zz = gz(tx, ty)
            if zz.max() - zz.min() > 3.0: continue
            q_ = rng.uniform(0.80, 1.05); B.add(kind, sh, x, y, float(zz.max()) + (0.25 if kind == 'plank' else 0.55) + (ON_SOIL if R.soil[a, b].any() else 0.0), ang, tint=(q_, q_ * 0.98, q_ * 0.94), tilt=_slope_m(x, y), ground=float(zz[4])); done.append((x, y)); n[kind] += 1


def soil(W, R, F, late, rows):
    """the trodden soil of one window -> [(V, faces, uvs, tint)] per 1,024-u cell"""
    from scipy import ndimage as ND
    import mv_overlay as OV, mv_litter as ML, vmapgen as G
    BL = ML._CTX.get('BL'); occ = occupied(W, R, rows); S = SOIL_STEP; at = R.at
    gx = np.arange(math.ceil(R.x0 / S) * S, R.x0 + R.nx * C - S, S); gy = np.arange(math.ceil(R.y0 / S) * S, R.y0 + R.ny * C - S, S); X, Y = (a.copy() for a in np.meshgrid(gx, gy, indexing='ij'))
    # (playtest 10 review) the palisade's earth bank runs out into the ground (mv_bank.py): it is no thing with a foot. The soil that lay along its buried edge drew
    # a dark line like a drain round the whole camp, the very join skink52 named ("the dirt mound ... doesnt blend well to the ground mesh")
    ft = R.foot & ~R.bank; fd = ND.distance_transform_edt(~ft) * C if ft.any() else np.full(ft.shape, 1e4)
    dist = np.where(ft, -(ND.distance_transform_edt(ft) - 0.5) * C, fd - 0.5 * C); d = at(dist, X, Y); stone_top = R.stone & (R.top > 1.0) & ~R.flat
    # reach of the soil: about 10-60 u, wider in corners and on walked lines
    reach = 25.0 + 15.0 * np.clip(_noise(X, Y, 46.0, 7304) * 1.5, -0.75, 1.2) + 26.0 * np.clip(at(F['corner'], X, Y), 0, 0.5) + 14.0 * at(F['walk'], X, Y) + 14.0 * np.clip(1.0 - at(F['flat'], X, Y) / 30.0, 0, 1)
    a = np.clip(1.12 - 0.85 * np.maximum(d, 0) / np.maximum(reach, 6.0), 0, 1) * at(F['ws'], X, Y) * np.where(at(F['big'], X, Y) < 30.0, 0.0, 1.0)      # (flags have mv_overlay's and mv_litter's ground pieces)
    # a pad's edge: a vertex under the pad moves out to its rim, so the soil ends at the matting and does not lie 0.3 u under its top
    gdx, gdy = np.gradient(ND.gaussian_filter(dist, 1.0), C); pad = (at(ND.maximum_filter(R.flat, 3), X, Y) > 0.5) & (d < 0); ux, uy = at(gdx, X, Y), at(gdy, X, Y); l_ = np.maximum(np.hypot(ux, uy), 1e-6)
    mv = pad & (d > -S * 0.75); X[mv] += (ux / l_ * (1.5 - d))[mv]; Y[mv] += (uy / l_ * (1.5 - d))[mv]; dead = (pad & ~mv) | (d < -15.0)
    for hw, pts in L.ROADS: dead |= L.seg_dist(X.ravel(), Y.ravel(), pts)[0].reshape(X.shape) < hw - 4.0
    g = gz(X.ravel(), Y.ravel()).reshape(X.shape); q = a > 0; dry = np.zeros(X.shape, bool); dry[q] = OV.dry(X[q], Y[q], g[q], moat_band=True); a = np.where(dry & (at(F['slope'], X, Y) < 32.0), a, 0.0)
    a = np.where(at(F['roof'], X, Y) > 0.5, np.minimum(a, 0.62), a)
    h = at(occ, X, Y) > 0.02; h2 = at(occ, X + S / 2, Y + S / 2) > 0.02; h2 |= (at(occ, X + S / 2, Y) > 0.02) | (at(occ, X, Y + S / 2) > 0.02) | (at(occ, X + S, Y + S / 2) > 0.02) | (at(occ, X + S / 2, Y + S) > 0.02); dead |= h
    corners = lambda A, f: f.reduce([A[:-1, :-1], A[1:, :-1], A[1:, 1:], A[:-1, 1:]])
    keep = ~corners(dead, np.logical_or) & (corners(a, np.maximum) > 0.66) & (corners(d, np.maximum) > 0.0) & ~corners(at(stone_top, X, Y) > 0.5, np.logical_and) & ~h2[:-1, :-1]
    area = lambda a_, b_, c_: (b_[0] - a_[0]) * (c_[1] - a_[1]) - (b_[1] - a_[1]) * (c_[0] - a_[0]); q00, q10, q11, q01 = ((A[0], A[1]) for A in zip(*[(M[:-1, :-1], M[1:, :-1], M[1:, 1:], M[:-1, 1:]) for M in (X, Y)]))
    keep &= (area(q00, q10, q11) > 6.0) & (area(q00, q11, q01) > 6.0)      # a cell folded over by the vertices moved to a pad's rim
    keep = np.asarray(G.fix_pinches(keep), bool); use = np.zeros(X.shape, int)
    for u in (0, 1):
        for v in (0, 1): use[u:X.shape[0] - 1 + u, v:X.shape[1] - 1 + v] += keep
    a = np.where((use > 0) & (use < 4) & (d > 1.0) & ~mv, np.minimum(a, 0.30), a)      # the sheet's outer rim fades: no quad edge is ever drawn as a line
    I, J = np.nonzero(keep); STATS['soil_quads'] = STATS.get('soil_quads', 0) + int(len(I))
    if not len(I): return []
    for u in np.linspace(0, 1, 5):
        for v in np.linspace(0, 1, 5):
            i, j, ok = R.ij(((1 - u) * (1 - v) * X[:-1, :-1] + u * (1 - v) * X[1:, :-1] + u * v * X[1:, 1:] + (1 - u) * v * X[:-1, 1:])[keep], ((1 - u) * (1 - v) * Y[:-1, :-1] + u * (1 - v) * Y[1:, :-1] + u * v * Y[1:, 1:] + (1 - u) * v * Y[:-1, 1:])[keep]); R.soil[i[ok], j[ok]] = True
    vx = use > 0; P2 = np.stack([X[vx], Y[vx]], 1); e = 5.0; z_ = lambda ax, ay: gz(P2[:, 0] + ax, P2[:, 1] + ay); g0 = z_(0, 0)
    nz = 1.0 / np.sqrt(1 + ((z_(e, 0) - z_(-e, 0)) / (2 * e)) ** 2 + ((z_(0, e) - z_(0, -e)) / (2 * e)) ** 2)
    ex = np.zeros(len(P2))                                         # a fold of the terrain mesh between two vertices: lift both by what it stands over the chord
    for ax, ay in ((S / 2, 0), (-S / 2, 0), (0, S / 2), (0, -S / 2), (S / 2, S / 2), (-S / 2, -S / 2), (S / 2, -S / 2), (-S / 2, S / 2)): ex = np.maximum(ex, z_(ax, ay) - 0.5 * (g0 + z_(2 * ax, 2 * ay)))
    z = g0 + SOIL_OFF / np.clip(nz, 0.4, 1) + np.minimum(ex, 2.5); idx = np.full(X.shape, -1); idx[vx] = np.arange(len(P2)); STATS['soil_lift'] = round(max(STATS.get('soil_lift', 0.0), float((z - g0).max())), 2)
    br = (0.60 + 0.34 * np.clip(d[vx] / 20.0, 0, 1)) * (0.94 + 0.16 * np.clip(_noise(P2[:, 0], P2[:, 1], 70.0, 7305), -1, 1)); T = np.stack([br, br * 0.98, br * 0.95, a[vx]], 1)      # darker in the angle: no baked or drawn shadow falls there
    T[:, :3] *= np.clip(0.45 + 0.55 * ML._ground_rgb(P2[:, 0], P2[:, 1], g0, mud_only=True) / np.array([[96.0, 82.0, 66.0]]), 0.5, 1.15)
    V = np.c_[P2, z]; out = {}; res = []
    for i, j in zip(I.tolist(), J.tolist()): out.setdefault((int(gx[i] // 1024), int(gy[j] // 1024)), []).append([idx[i, j], idx[i + 1, j], idx[i + 1, j + 1], idx[i, j + 1]])
    ca, sa = math.cos(0.35) / P.SOIL_U, math.sin(0.35) / P.SOIL_U
    for c, fs in sorted(out.items()):
        fs = np.array(fs); us, inv = np.unique(fs, return_inverse=True); inv = inv.reshape(fs.shape); v = V[us]; uv = np.stack([v[:, 0] * ca + v[:, 1] * sa, v[:, 0] * sa - v[:, 1] * ca], 1)
        res.append((v, inv.tolist(), [[tuple(uv[k]) for k in f] for f in inv], np.clip(T[us], 0, 1)))
    if not late and BL is not None:                                # the early call: later mud and ruts keep off
        i, j, ok = ML._cells(P2[:, 0], P2[:, 1]); BL[i[ok], j[ok]] = True
    return res


def _same(q, Nn):
    if len(q) != len(Nn): raise ValueError('nearfield: a shape has a pinched vertex')
    return Nn


def _tri(F, UV):
    """fans of triangles: a triangle's uvs are always the ones Hammer derives from its face parameters; a bent quad's are not"""
    return [[f[0], f[k], f[k + 1]] for f in F for k in range(1, len(f) - 1)], [[u[0], u[k], u[k + 1]] for u in UV for k in range(1, len(u) - 1)]


def write(W, B, soils):
    import vmesh
    vmesh.TEX_SIZE[P.PLANTS] = (P.N, P.N); vmesh.TEX_SIZE[P.SOIL] = (P.N, P.N); n = 0; node = dict(bake=False, shadows=False, visexclude=True, physics='none', smoothing=60.0)
    for c in sorted(B.c):
        V, F, UV, T, Nn = [], [], [], [], []; o = 0
        for v, sh, nn, ti in B.c[c]:
            V.append(v); F += [[i + o for i in f] for f in sh['F']]; UV += sh['UV']; T.append(np.c_[np.clip(sh['T'][:, None] * ti[None], 0, 1), np.ones(len(v))]); Nn.append(nn); o += len(v)
        V, Nn, T = np.concatenate(V), np.concatenate(Nn), np.concatenate(T); F, UV = _tri(F, UV)
        vmesh.mesh_node(vmesh.polymesh_open(V, F, [P.PLANTS] * len(F), paint=np.zeros((len(V), 4)), tint=T, uvs=UV, vnormal=lambda q, Nn=Nn: _same(q, Nn)), W.group, **node); n += 1
    for v, f, uv, t in soils:
        f, uv = _tri(f, uv)
        vmesh.mesh_node(vmesh.polymesh_open(v, f, [P.SOIL] * len(f), paint=np.zeros((len(v), 4)), tint=t, uvs=uv, smooth=60.0), W.group, **node); n += 1
    return n


def windows(Z):
    """zones that touch share one window; the two bases first"""
    boxes = []
    for x, y, r, k, nm in Z:
        b = [x - r - 40, y - r - 40, x + r + 40, y + r + 40]; hit = True
        while hit:
            hit = False
            for q in boxes:
                if q[0] < b[2] and q[2] > b[0] and q[1] < b[3] and q[3] > b[1]: b = [min(b[0], q[0]), min(b[1], q[1]), max(b[2], q[2]), max(b[3], q[3])]; boxes.remove(q); hit = True; break
        boxes.append(b)
    base = lambda b: any(b[0] < c[0] < b[2] and b[1] < c[1] < b[3] for c in (L.CT_BASE, L.T_BASE))
    return sorted(boxes, key=lambda b: (not base(b), -(b[2] - b[0]) * (b[3] - b[1])))


def build(W, late=None):
    """-> stats. late: True when every other layer is placed (mv_places' hook), False from mv_detail_ground"""
    STATS.clear(); del SPOTS[:]; del _OVL[:]
    if not ON: print('  near field (round 7): off (MV_NEARFIELD=0)'); return dict(off=True)
    t0 = time.time(); import mv_overlay as OV, mv_places as PL
    if OV._TER[0] is None and hasattr(getattr(W, 'T', None), 'grid'): OV._TER[0] = W.T; OV._TER[1].clear()
    late = bool(getattr(PL, 'NEARFIELD_LATE', False)) if late is None else late; lib = P.library(); Z = zones(W); rows = props(W); B = Bin(); soils = []; BX = windows(Z); STATS['windows'] = len(BX)
    if getattr(W, 'out', None): STATS['files_written'] = len(P.materials(W.out))
    for k, b in enumerate(BX):
        t1 = time.time()
        rng = np.random.RandomState(zlib.crc32(('nearfield %d %d' % (round((b[0] + b[2]) / 1024), round((b[1] + b[3]) / 1024))).encode()) & 0x7fffffff)
        R = Raster(*b); STATS['feet'] = STATS.get('feet', 0) + fill(W, R, rows); F = fields(W, R, Z)
        if PART['soil']: soils += soil(W, R, F, late, rows)
        if PART['scraps']: scraps(W, R, F, B, rng, lib)
        if PART['weeds']: weeds(W, R, F, B, rng, lib, min(TRI_CAP, B.tris + (0.45 if k < 2 else 1.0) * TRI_CAP))
        STATS.setdefault('window_s', []).append(round(time.time() - t1, 1))
        if DEBUG: DEBUG.append((R, F))
    n = write(W, B, soils); STATS.update(late=late, meshes=n, tris=B.tris, soil_tris=2 * STATS.get('soil_quads', 0), kinds=dict(B.n), seconds=round(time.time() - t0, 1)); W.nearfield = [(k, round(x, 1), round(y, 1), round(h, 1)) for k, x, y, h in SPOTS]
    print('  near field (round 7): %d weeds and scraps (%d tris), %d soil tris, %d meshes, no props; %s (%.0f s)' % (len(SPOTS), B.tris, STATS['soil_tris'], n, ', '.join('%s %d' % kv for kv in sorted(B.n.items())), STATS['seconds']))
    return dict(STATS)
