"""mg_monsoon overhaul 6 W4 (Playtest 7 placement bugs): the placement checks and the stone footprint mask they share.

Playtest 7 (mv-1.2.1): "tree stumps inside the large wall around the bridge", "lions that make no sense (four between the temple and
the bridge stare into a wall)", "z-fighting in several areas", "no texture on the underside of the wall on the walkway between C and
the bridge". check_world runs these as checks 13-16:

13 scatter in stone: no jungle / foliage / rock / log / tree instance has its core (trees: the trunk disc; plants: the middle half of
   their bounds; rocks and logs: 70 % of their bounds) inside a stone world mesh (walls, gopuras, temple D, ruins, cover, lion bases)
   that stands over the instance's base. Wall-top roots and vines are left out (they drape over the stone by design). The
   generator (mv_places.World.prop) keeps every scatter layer STONE_MARGIN (32 u) off the same footprints, and the walls' own
   dressing (mv_khmer / mv_temple / mv_ruins) off the stone itself; a sweep at the end of the build removes what later stone covered.
14 lions: every guardian lion has its mirrored partner (guardian_statue left of the pair's axis as seen from in front... see
   mv_temple.lion_for) within 600 u facing the same way, and LION_VIEW (512 u) of clear view in front of its head, ray-tested against
   world meshes, terrain and solid prop hulls (5 rays, -8..+8 deg).
15 z-fight: coplanar overlaps. Two faces (world meshes, terrain, the large flat faces of props) facing the same way whose planes are
   within ZF_D (0.5 u) and which overlap by more than ZF_AREA (4 u2); and ground-hugging faces (paths, slabs, reliefs, decks) whose
   samples lie within ZF_D of the terrain mesh under them.
16 undersides: no down-facing world-mesh face with a nodraw / tools material that a player can see: some vertex over the terrain
   (+2 u) and nothing within 2 u under its centre.

usage: python mv_placecheck.py <map.vmap> [13 14 15 16]   -> out/placecheck.json; exit 1 when a check fails
AI-generated (Claude) for skink52, 20 Dec 2026. Unit tested on the generated map only; not compiled, not seen in game."""
import os, sys, json, math, time, pickle, glob
from collections import Counter, defaultdict
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import dmx; dmx.COMPACT = True      # big maps as packed arrays: a tenth of the memory (dmx.COMPACT)
sys.path.insert(0, os.path.normpath(os.path.join(HERE, '..', '..', '..', 'tools')))
OUT = os.path.normpath(os.path.join(HERE, '..', 'out'))

STONE_MARGIN = 32.0          # every scatter layer keeps this far off the stone footprints (OVERHAUL_6 W4.1)
STONE_KEYS = ('de_ancient/hr_ancient_wall', 'de_ancient/hr_ancient_blend_wall', 'hr_ancient_roof_stone', 'hr_ancient_ground_paver', 'mv/ground/mv_ground_paver',
              'de_ancient/hr_ancient_ceiling')
SCATTER_KEYS = ('banyan', 'rubber_tree', 'dead_tree', 'rs_jungle_tree', 'palm', 'rs_coconut', 'rs_mangrove', 'nypa', 'foliage', 'fern', 'grass',
                'reeds', 'rice_clump', 'rice_row', 'taro', 'yucca', 'jungle_bush', 'weeds', 'leaf_plant', 'bamboo_clump', 'stairs_02_rock', 'root_tangle',
                'log_fallen')
SCATTER_SKIP = ('roots', 'vine', 'de_anubis/foliage/ivy')   # (ov7b r3) wall ivy: mv_vines ray-fits it to the stone itself                     # drape over walls and roots by design
TREE_LIKE = ('banyan', 'rubber_tree', 'dead_tree', 'rs_jungle_tree', 'palm_tree_0', 'rs_coconut', 'rs_mangrove', 'rs_jungle_palm')
ROCK_LIKE = ('stairs_02_rock', 'log_fallen', 'root_tangle')
LION_VIEW = 512.0
ZF_D, ZF_AREA = 0.5, 4.0
ZF_GROUND = 1500.0        # a face lying in the ground: listed from ZF_AREA, failed from this (rock and wreck bellies set into the ground: 100-1,000 u2)
CELL = 8.0
GX0, GY0, GNX, GNY = -7200.0, -6200.0, 1800, 1550


def is_scatter(model):
    m = model.lower()
    return any(k in m for k in SCATTER_KEYS) and not any(k in m for k in SCATTER_SKIP)


def is_stone(mat):
    m = (mat or '').lower()
    return any(k in m for k in STONE_KEYS)


def core(model, lo, hi, sc, trunk=None):
    """(radius, height) of the part of a scatter instance that must not stand in stone"""
    sx = abs(sc[0]); sz = abs(sc[2]); ex = max(hi[0] - lo[0], hi[1] - lo[1]) * sx; h = (hi[2] - lo[2]) * sz
    m = model.lower()
    if trunk is not None: return trunk * sx, min(h, 96.0)
    if any(k in m for k in TREE_LIKE): return max(6.0, 0.12 * ex), min(h, 96.0)
    if any(k in m for k in ROCK_LIKE): return max(4.0, 0.35 * ex), min(h, 48.0)
    return max(4.0, 0.25 * ex), min(h, 40.0)


def core_centres(model, lo, hi, sc, yaw, trunk=None):
    """W4 fix pass (review W4-R3): the xy offsets (from the origin) at which the core is tested: the origin, and for a model without a
    known trunk also the centre of its bounds (a bush or a grass clump whose mass stands off its origin)"""
    out = [(0.0, 0.0)]
    if trunk is None:
        cx = 0.5 * (lo[0] + hi[0]) * sc[0]; cy = 0.5 * (lo[1] + hi[1]) * sc[1]
        if math.hypot(cx, cy) > 2.0:
            a = math.radians(yaw); out.append((cx * math.cos(a) - cy * math.sin(a), cx * math.sin(a) + cy * math.cos(a)))
    return out


# ---------------------------------------------------------------- stone footprint mask
class StoneMask:
    """per 8-u cell: the highest and lowest z of stone over it (top / bottom faces of the stone world meshes)"""
    def __init__(self):
        self.zt = np.full((GNX, GNY), -1e9, np.float32); self.zb = np.full((GNX, GNY), 1e9, np.float32); self.n = 0

    def add_tris(self, T):
        T = np.asarray(T, float)
        if not len(T): return
        e1 = T[:, 1] - T[:, 0]; e2 = T[:, 2] - T[:, 0]; nz = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
        T = T[np.abs(nz) > 1e-3]
        for t in T:
            x0, y0 = t[:, 0].min(), t[:, 1].min(); x1, y1 = t[:, 0].max(), t[:, 1].max()
            i0 = int(math.ceil((x0 - GX0) / CELL - 0.5)); i1 = int(math.floor((x1 - GX0) / CELL - 0.5))
            j0 = int(math.ceil((y0 - GY0) / CELL - 0.5)); j1 = int(math.floor((y1 - GY0) / CELL - 0.5))
            i0, j0 = max(i0, 0), max(j0, 0); i1, j1 = min(i1, GNX - 1), min(j1, GNY - 1)
            if i1 < i0 or j1 < j0:            # smaller than a cell: its nearest cell
                i0 = i1 = int(np.clip(round((t[:, 0].mean() - GX0) / CELL - 0.5), 0, GNX - 1))
                j0 = j1 = int(np.clip(round((t[:, 1].mean() - GY0) / CELL - 0.5), 0, GNY - 1))
                px = np.array([[GX0 + (i0 + 0.5) * CELL]]); py = np.array([[GY0 + (j0 + 0.5) * CELL]]); force = True
            else:
                px, py = np.meshgrid(GX0 + (np.arange(i0, i1 + 1) + 0.5) * CELL, GY0 + (np.arange(j0, j1 + 1) + 0.5) * CELL, indexing='ij'); force = False
            a, b, c = t
            den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
            if abs(den) < 1e-9: continue
            l1 = ((b[1] - c[1]) * (px - c[0]) + (c[0] - b[0]) * (py - c[1])) / den
            l2 = ((c[1] - a[1]) * (px - c[0]) + (a[0] - c[0]) * (py - c[1])) / den
            l3 = 1 - l1 - l2
            ins = (l1 >= -1e-6) & (l2 >= -1e-6) & (l3 >= -1e-6)
            if force: ins[:] = True
            if not ins.any(): continue
            z = np.clip(l1 * a[2] + l2 * b[2] + l3 * c[2], t[:, 2].min(), t[:, 2].max())
            sl = (slice(i0, i1 + 1), slice(j0, j1 + 1))
            zt = self.zt[sl]; zb = self.zb[sl]
            zt[ins] = np.maximum(zt[ins], z[ins]); zb[ins] = np.minimum(zb[ins], z[ins])
            self.n += 1

    def hit(self, x, y, r, z0, z1, margin=0.0):
        """True when stone stands over (z0 + 2) somewhere within r + margin of (x, y) and reaches under z1"""
        R = r + margin
        i0 = max(int((x - R - GX0) / CELL), 0); i1 = min(int((x + R - GX0) / CELL), GNX - 1)
        j0 = max(int((y - R - GY0) / CELL), 0); j1 = min(int((y + R - GY0) / CELL), GNY - 1)
        if i1 < i0 or j1 < j0: return False
        px, py = np.meshgrid(GX0 + (np.arange(i0, i1 + 1) + 0.5) * CELL, GY0 + (np.arange(j0, j1 + 1) + 0.5) * CELL, indexing='ij')
        d = np.hypot(px - x, py - y) <= R + CELL * 0.5
        zt = self.zt[i0:i1 + 1, j0:j1 + 1]; zb = self.zb[i0:i1 + 1, j0:j1 + 1]
        return bool((d & (zt > z0 + 2.0) & (zb < z1)).any())


def mesh_tris_by_face(m, n):
    """triangles, the material of each and its face index for one CMapMesh node (vmapedit.Map m)"""
    import check_play as CP
    md = m.g(n, b'meshData')
    if md is None or md < 0: return None
    mats = [x.decode().lower() for x in m.g(md, b'materials') or []]
    pos = None
    for st_ in m.g(m.g(md, b'vertexData'), b'streams') or []:
        if m.E[st_]['name'].startswith(b'position'): pos = m.g(st_, b'data')
    fd = m.g(md, b'faceData'); mi = None
    for st_ in m.g(fd, b'streams') or []:
        if m.E[st_]['name'].startswith(b'materialindex'): mi = m.g(st_, b'data')
    fei, evi, nxt, vdi, fdi = (m.g(md, k) for k in (b'faceEdgeIndices', b'edgeVertexIndices', b'edgeNextIndices', b'vertexDataIndices', b'faceDataIndices'))
    if pos is None or fei is None: return None
    o = m.g(n, b'origin', [0, 0, 0]); a = m.g(n, b'angles', [0, 0, 0]); sc = m.g(n, b'scales', [1, 1, 1])
    P = np.array(pos, float) * np.array(sc, float)
    if any(a): P = P @ CP.rot_matrix(a).T
    P = P + np.array(o, float)
    T = []; Mt = []; Fi = []
    for f, he in enumerate(fei):
        loop = []; h = he
        for _ in range(64):
            loop.append(vdi[evi[h]]); h = nxt[h]
            if h == he: break
        k_ = mi[fdi[f]] if (mi is not None and fdi is not None) else 0
        mat = mats[k_] if 0 <= k_ < len(mats) else (mats[0] if mats else '')
        for k in range(1, len(loop) - 1):
            T.append((P[loop[0]], P[loop[k]], P[loop[k + 1]])); Mt.append(mat); Fi.append(f)
    return np.array(T, float).reshape(-1, 3, 3), Mt, Fi, mats


def load_faces(vmap):
    """every world-mesh triangle with its own face material: dict(T, mat (index into mats), mesh, mats, meshes); cached"""
    import check_play as CP
    import layout as L
    st = os.stat(vmap); cp = os.path.join(OUT, 'cache', 'faces_%d_%d.pkl' % (st.st_size, int(st.st_mtime)))
    if os.path.exists(cp): return pickle.load(open(cp, 'rb'))
    import vmapedit as V
    m = V.Map(vmap)
    Ts = []; Mi = []; Me = []; mats = {}; meshes = []
    for n, _ in m.walk():
        if m.type(n) != b'CMapMesh': continue
        r = mesh_tris_by_face(m, n)
        if r is None or not len(r[0]): continue
        T, Mt, Fi, mm = r
        if T[:, :, 2].max() < L.LOBBY_Z + 1500: continue
        mid = len(meshes)
        m0 = mm[0] if mm else ''
        kind = 'clip' if 'toolsplayerclip' in m0 else 'tool' if all('materials/tools/' in x for x in mm) else 'water' if 'water' in m0 else \
            'terrain' if any(k in m0 for k in CP.TERRAIN_MATS) else 'world'
        meshes.append(dict(kind=kind, mats=mm, lo=T.reshape(-1, 3).min(0).tolist(), hi=T.reshape(-1, 3).max(0).tolist()))
        Ts.append(T); Mi += [mats.setdefault(x, len(mats)) for x in Mt]; Me += [mid] * len(T)
    res = dict(T=np.concatenate(Ts), mat=np.array(Mi, np.int32), mesh=np.array(Me, np.int32), mats=[k for k, _ in sorted(mats.items(), key=lambda kv: kv[1])], meshes=meshes)
    os.makedirs(os.path.dirname(cp), exist_ok=True)
    for old in glob.glob(os.path.join(OUT, 'cache', 'faces_*.pkl')):
        try: os.remove(old)
        except OSError: pass
    pickle.dump(res, open(cp, 'wb'), protocol=4)
    return res


def mask_from_faces(F):
    import layout as L
    M_ = StoneMask()
    kind = np.array([F['meshes'][i]['kind'] for i in range(len(F['meshes']))], object)
    stone_mat = np.array([is_stone(x) for x in F['mats']])
    sel = (kind[F['mesh']] == 'world') & stone_mat[F['mat']]
    T = F['T'][sel]
    # parts wholly under the terrain (footings) do not matter
    top = T[:, :, 2].max(1); c = T.mean(1)
    g = L.height(c[:, 0], c[:, 1])
    M_.add_tris(T[top > g - 2.0])
    return M_


# ---------------------------------------------------------------- 13 scatter in stone
def _trunk(model):
    import mv_stock as S
    import mv_models as M
    import lod_banyan
    m = {lod_banyan.our_model(sm): sm for sm in lod_banyan.stock_models()}.get(model, model)
    m = __import__('mv_foliage_lod').canon().get(m, m)      # round 8
    if m in S.TRUNK: return S.TRUNK[m]
    if m in M.TRUNK: return M.TRUNK[m]
    return S.TRUNK_MV.get(m.split('/')[-1][:-5])

def check_scatter(sc, F, M_=None):
    import check_play as CP
    M_ = M_ or mask_from_faces(F)
    trunk_of = {t[5]: t for t in sc['trunks']}
    bad = []; n = 0
    # (map join) tag 'heap' (mv_ruins._heap_plant): plants that root in a rubble mound's own stone on purpose
    import json
    sj_ = os.environ.get('MV_WORLD_SITES') or os.path.join(CP.OUT, 'world_sites.json')
    heap = [(e[0], e[1], e[2]) for e in json.load(open(sj_)).get('exceptions', []) if e[4] == 'heap'] if os.path.exists(sj_) else []
    for i, p in enumerate(sc['props']):
        if not is_scatter(p['model']) or any(p['model'] == m_ and abs(p['o'][0] - x_) < 1.0 and abs(p['o'][1] - y_) < 1.0 for m_, x_, y_ in heap): continue
        n += 1
        tr = trunk_of.get(i)
        # the generator's own rule (mv_places.World.stone_keep): the trunk radius the placer used (S.TRUNK, S.TRUNK_MV, M.TRUNK) round the
        # origin, else the core of the bounds round the origin AND round the bounds' centre (W4 fix pass, review W4-R3)
        known = _trunk(p['model'])
        r, h = core(p['model'], p['mlo'], p['mhi'], p['s'], trunk=known if known is not None else (tr[4] / abs(p['s'][0]) if tr else None))
        z0 = p['o'][2]
        tk = known if known is not None else (tr[4] / abs(p['s'][0]) if tr else None)
        for dx, dy in core_centres(p['model'], p['mlo'], p['mhi'], p['s'], p.get('yaw', 0.0), trunk=tk):
            if M_.hit(p['o'][0] + dx, p['o'][1] + dy, r, z0, z0 + h):
                bad.append(dict(model=p['model'].split('/')[-1][:-5], o=[round(v) for v in p['o']], r=round(r, 1), at='bounds centre' if dx or dy else 'origin')); break
    return dict(tested=n, bad=bad)


# ---------------------------------------------------------------- 14 lions
def lion_rays(x, y, z, yaw, occ, height, dist=LION_VIEW, eye=72.0):
    """-> (clear fraction of 5 rays, worst clear distance). occ(P0, P1) -> distance fraction to the first hit (1.0: none)"""
    res = []
    for da in (-8.0, -4.0, 0.0, 4.0, 8.0):            # the generator's fan (mv_temple.LION_FAN)
        a = math.radians(yaw + da); d = (math.cos(a), math.sin(a))
        x1, y1 = x + d[0] * dist, y + d[1] * dist
        p0 = np.array([x + d[0] * 50.0, y + d[1] * 50.0, z + eye]); g1 = float(height(np.array([x1]), np.array([y1]))[0])
        p1 = np.array([x1, y1, max(g1 + 40.0, z + eye - dist * 0.25)])
        f = occ(p0, p1)
        ts = np.linspace(0.0, 1.0, 33); P = p0[None] + (p1 - p0)[None] * ts[:, None]
        gz = height(P[:, 0], P[:, 1]); under = np.nonzero(gz > P[:, 2] - 4.0)[0]
        if len(under): f = min(f, float(ts[under[0]]))
        res.append(50.0 + f * (dist - 50.0))
    return sum(1 for r_ in res if r_ >= dist - 1.0) / len(res), min(res)


def check_lions(sc):
    import check_play as CP
    import layout as L
    import mv_support as MSU
    import mv_open_edges as OE
    k_ = sc['kinds']; idx = np.nonzero((k_ == CP.K_WORLD) | (k_ == CP.K_HULL))[0]
    TI = OE.TriIndex(sc['tris'][idx]); src = sc['srcs'][idx]
    lions = [(i, p) for i, p in enumerate(sc['props']) if 'guardian_statue' in p['model']]
    out = []
    for i, p in lions:
        x, y, z = p['o']; yaw = p['yaw']
        def occ(p0, p1, me=i):
            lo = np.minimum(p0, p1) - 2; hi = np.maximum(p0, p1) + 2
            B = TI.B; ids = set()
            for a in range(int(math.floor(lo[0] / B)), int(math.floor(hi[0] / B)) + 1):
                for b in range(int(math.floor(lo[1] / B)), int(math.floor(hi[1] / B)) + 1): ids.update(TI.b.get((a, b), ()))
            if not ids: return 1.0
            ids = np.fromiter(ids, np.int64); ids = ids[src[ids] != me]
            T = TI.T[ids]
            if not len(T): return 1.0
            ts = np.linspace(0, 1, 65); best = 1.0
            hit = MSU.seg_hits(np.repeat(p0[None], 64, 0) + (p1 - p0)[None] * ts[:-1, None], np.repeat(p0[None], 64, 0) + (p1 - p0)[None] * ts[1:, None], T)
            k = np.nonzero(hit)[0]
            return float(ts[k[0]]) if len(k) else 1.0
        frac, worst = lion_rays(x, y, z, yaw, occ, L.height)
        mate = None
        for j, q in lions:
            if j == i: continue
            if math.hypot(q['o'][0] - x, q['o'][1] - y) < 600.0 and abs(((q['yaw'] - yaw + 180) % 360) - 180) < 5.0 and q['model'] != p['model']:
                mate = j; break
        out.append(dict(model=p['model'].split('/')[-1][:-5], o=[round(v) for v in p['o']], yaw=round(yaw), clear=round(frac, 2), worst=round(worst),
                        paired=mate is not None, ok=bool(frac >= 0.99 and mate is not None)))
    return dict(lions=out, bad=[l_ for l_ in out if not l_['ok']])


# ---------------------------------------------------------------- 15 z-fight
def _clip(poly, a, b):
    """Sutherland-Hodgman: keep the part of poly (k, 2) left of the edge a -> b"""
    out = []
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        sp = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]); sq = (b[0] - a[0]) * (q[1] - a[1]) - (b[1] - a[1]) * (q[0] - a[0])
        if sp >= 0: out.append(p)
        if (sp >= 0) != (sq >= 0):
            t = sp / (sp - sq); out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out


def _area(poly):
    if len(poly) < 3: return 0.0
    s = 0.0
    for i in range(len(poly)):
        p, q = poly[i], poly[(i + 1) % len(poly)]; s += p[0] * q[1] - q[0] * p[1]
    return abs(s) / 2


def tri_overlap(A, B, n, centre=False):
    """overlap area of two coplanar-ish triangles (3, 3) projected on the plane with normal n"""
    k = int(np.argmax(np.abs(n))); ax = [i for i in range(3) if i != k]
    pa = [(float(v[ax[0]]), float(v[ax[1]])) for v in A]; pb = [(float(v[ax[0]]), float(v[ax[1]])) for v in B]
    def ccw(p):
        return p if (p[1][0] - p[0][0]) * (p[2][1] - p[0][1]) - (p[1][1] - p[0][1]) * (p[2][0] - p[0][0]) >= 0 else p[::-1]
    pa = ccw(pa); pb = ccw(pb)
    poly = list(pa)
    for i in range(3):
        poly = _clip(poly, pb[i], pb[(i + 1) % 3])
        if not poly: return (0.0, None) if centre else 0.0
    # projected area -> true area
    if centre:
        if len(poly) < 3: return 0.0, None
        q = np.array(poly).mean(0); c3 = np.zeros(3); c3[ax[0]], c3[ax[1]] = q
        c3[k] = (float(n @ A[0]) - n[ax[0]] * q[0] - n[ax[1]] * q[1]) / n[k]
        return _area(poly) / max(abs(float(n[k])), 1e-6), c3
    return _area(poly) / max(abs(float(n[k])), 1e-6)


def prop_faces(sc, min_area=48.0):
    """the large flat faces of placed props (not foliage), world frame: (T, src prop index, model)"""
    import check_play as CP
    import mv_open_edges as OE
    Ts = []; S_ = []
    for i, p in enumerate(sc['props']):
        m = p['model']
        if any(k in m for k in CP.FOLIAGE) or 'guardian' in m: continue
        mm = OE.model_mesh(m)
        if mm is None or not len(mm[0]): continue
        T = mm[0]; two = mm[1]
        A = 0.5 * np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) * abs(p['s'][0] * p['s'][1])
        sel = (A >= min_area) & ~two
        if not sel.any(): continue
        Tw = (T[sel] * np.array(p['s'], float)) @ CP.rot_matrix(p['a']).T + np.array(p['o'], float)
        nw = np.cross(Tw[:, 1] - Tw[:, 0], Tw[:, 2] - Tw[:, 0]); nz = nw[:, 2] / np.maximum(np.linalg.norm(nw, axis=1), 1e-9)
        Tw = Tw[~((nz < -0.7) & (Tw[:, :, 2].max(1) <= p['o'][2] + 2.0))]          # bottoms on the ground: never seen
        Ts.append(Tw); S_ += [i] * len(Tw)
    return (np.concatenate(Ts) if Ts else np.zeros((0, 3, 3))), np.array(S_, np.int64)


class Winding:
    """inside test for points against the closed world meshes (generalised winding number, so a mesh of overlapping boxes counts as
    the union of its boxes)"""
    def __init__(self, F):
        kinds = np.array([m_['kind'] for m_ in F['meshes']], object)
        self.F = F; self.lo = np.array([m_['lo'] for m_ in F['meshes']]); self.hi = np.array([m_['hi'] for m_ in F['meshes']])
        self.world = kinds == 'world'
        order = np.argsort(F['mesh'], kind='stable'); ms = F['mesh'][order]
        self.start = np.searchsorted(ms, np.arange(len(F['meshes']))); self.end = np.searchsorted(ms, np.arange(len(F['meshes'])), side='right')
        self.order = order
        # (gen 10 check) a CLOSED mesh on a terrain material is a solid too: since gen 10 the T berm and the T screen / covered-way cores
        # are on TER.BLEND_VALLEY (load_faces: 'terrain'), and the bamboo post feet buried 14 u in the berm read as 4 exposed self-overlaps.
        # Closed = every edge (vertex positions to 1/8 u) used by exactly two triangles; the terrain tiles are open sheets
        for k in np.nonzero(kinds == 'terrain')[0]:
            Tk = F['T'][self.order[self.start[k]:self.end[k]]]
            if not len(Tk) or len(Tk) > 20000: continue
            q = np.round(Tk * 8.0).astype(np.int64).reshape(-1, 3)
            _, inv = np.unique(q, axis=0, return_inverse=True); inv = inv.reshape(-1, 3)
            e = np.sort(np.concatenate([inv[:, [0, 1]], inv[:, [1, 2]], inv[:, [2, 0]]]), axis=1)
            _, c = np.unique(e, axis=0, return_counts=True)
            if (c == 2).all(): self.world[k] = True

    def number(self, p, k):
        T = self.F['T'][self.order[self.start[k]:self.end[k]]] - p
        la = np.linalg.norm(T[:, 0], axis=1); lb = np.linalg.norm(T[:, 1], axis=1); lc = np.linalg.norm(T[:, 2], axis=1)
        num = np.einsum('ij,ij->i', T[:, 0], np.cross(T[:, 1], T[:, 2]))
        den = la * lb * lc + np.einsum('ij,ij->i', T[:, 0], T[:, 1]) * lc + np.einsum('ij,ij->i', T[:, 0], T[:, 2]) * lb + np.einsum('ij,ij->i', T[:, 1], T[:, 2]) * la
        return float(np.abs(np.arctan2(num, den).sum() * 2.0 / (4.0 * math.pi)))

    def inside(self, p, skip=()):
        p = np.asarray(p, float)
        for k in np.nonzero(self.world & (self.lo <= p + 0.01).all(1) & (self.hi >= p - 0.01).all(1))[0]:
            if int(k) in skip: continue
            if self.number(p, int(k)) > 0.5: return True
        return False


def check_zfight(sc, F, with_props=True, verbose=False):
    import layout as L
    import check_play as CP
    t0 = time.time()
    kinds = np.array([m_['kind'] for m_ in F['meshes']], object)
    vis_mat = np.array([not ('materials/tools/' in x) for x in F['mats']])
    sel = np.isin(kinds[F['mesh']], ['world', 'terrain', 'water']) & vis_mat[F['mat']]
    T = F['T'][sel]; src = F['mesh'][sel].astype(np.int64); mkind = kinds[F['mesh'][sel]]
    if with_props:
        Tp, Sp = prop_faces(sc)
        T = np.concatenate([T, Tp]); src = np.concatenate([src, -1 - Sp]); mkind = np.concatenate([mkind, np.array(['prop'] * len(Tp), object)])
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); ar = np.linalg.norm(n, axis=1)
    ok = ar > 1e-6; T, src, mkind, n, ar = T[ok], src[ok], mkind[ok], n[ok], ar[ok]
    n = n / ar[:, None]; d = (n * T[:, 0]).sum(1)
    hits = []
    seen = set()
    for off in (0.0, 0.5):
        q = np.floor(n * 24.0 + off).astype(np.int64); qd = np.floor(d / 2.0 + off).astype(np.int64)
        key = ((q[:, 0] + 64) * 129 + (q[:, 1] + 64)) * 129 + (q[:, 2] + 64)
        key = key * 4000003 + qd
        order = np.argsort(key, kind='stable'); ks = key[order]
        bnd = np.nonzero(np.diff(ks))[0] + 1; groups = np.split(order, bnd)
        for g in groups:
            if len(g) < 2: continue
            if len(set(src[g].tolist())) < 2 and len(g) > 400: continue
            nt = g[mkind[g] != 'terrain']
            if not len(nt): continue
            # 2D cells (32 u) within the group: candidates share a cell; only pairs with a non-terrain face
            lo = T[g].min(1); hi = T[g].max(1); cells = defaultdict(list)
            for k_, ti in enumerate(g):
                for cx in range(int(lo[k_, 0] // 32), int(hi[k_, 0] // 32) + 1):
                    for cy in range(int(lo[k_, 1] // 32), int(hi[k_, 1] // 32) + 1):
                        cells[(cx, cy)].append(k_)
                        if (int(hi[k_, 0] // 32) - int(lo[k_, 0] // 32)) * (int(hi[k_, 1] // 32) - int(lo[k_, 1] // 32)) > 400: break
            pos = {int(ti): k_ for k_, ti in enumerate(g)}
            LO, HI = lo.tolist(), hi.tolist()                      # plain numbers: the loop below runs millions of times
            for ia in nt:
                ka = pos[int(ia)]; cand = set()
                dom = int(np.argmax(np.abs(n[ia]))); tol = [-ZF_D if c == dom else 0.05 for c in range(3)]      # the plane axis: within ZF_D; the others: a real overlap
                (h0, h1, h2), (l0, l1, l2) = [HI[ka][c] - tol[c] for c in range(3)], [LO[ka][c] + tol[c] for c in range(3)]
                for cx in range(int(lo[ka, 0] // 32), int(hi[ka, 0] // 32) + 1):
                    for cy in range(int(lo[ka, 1] // 32), int(hi[ka, 1] // 32) + 1): cand.update(cells.get((cx, cy), ()))
                for kb in cand:
                    if kb == ka: continue
                    a, b = LO[kb], HI[kb]
                    if a[0] > h0 or b[0] < l0 or a[1] > h1 or b[1] < l1 or a[2] > h2 or b[2] < l2: continue
                    ib = g[kb]
                    pr = (min(ia, ib), max(ia, ib))
                    if pr in seen: continue
                    seen.add(pr)
                    if float(n[ia] @ n[ib]) < 0.996: continue
                    if mkind[ia] == 'water' or mkind[ib] == 'water':
                        if not (mkind[ia] == 'water' and mkind[ib] == 'water'): continue
                    dist = np.abs((T[ib] - T[ia][0]) @ n[ia]).max()
                    if dist > ZF_D: continue
                    A_, c_ = tri_overlap(T[ia], T[ib], n[ia], centre=True)
                    if A_ > 0.5:
                        if c_[2] < float(L.height(np.array([c_[0]]), np.array([c_[1]]))[0]) - 1.0: continue      # under the ground: never seen
                        hits.append((int(ia), int(ib), A_, c_))
    # exposed? Just in front of the overlap, a ray along the normal: inside a solid it meets that solid's far face (facing the same
    # way) first, and the overlap is never seen (the faces between two bays, a course's end inside the next bay)
    import mv_open_edges as OE
    vis_idx = np.nonzero(mkind != 'water')[0]
    TIv = OE.TriIndex(T[vis_idx]); nv = n[vis_idx]
    def exposed(c_, nn):
        p = c_ + nn * 0.3
        ids = _ids_near(TIv, np.minimum(p, p + nn * 600.0) - 1.0, np.maximum(p, p + nn * 600.0) + 1.0)
        if not len(ids): return True
        t_, ks = _ray_first(p, nn, TIv.T[ids], 600.0, ties=True)
        if ks is None: return True
        return not any(float(nv[ids[j]] @ nn) > 0.3 for j in ks)
    # W4 fix pass (review W4-R1): the ray above misreads a point inside a mesh made of overlapping boxes (it meets an inner box's entry
    # face first and calls the pair exposed: the bay ends of two abutting ring bays, 1674 / 1675). A point 0.3 u in front of the overlap
    # that lies inside any closed world mesh (winding number) is never seen either
    WN = Winding(F)
    hits = [h_ for h_ in hits if exposed(h_[3], n[h_[0]]) and not WN.inside(h_[3] + n[h_[0]] * 0.3)]
    # gather per pair of sources
    per = defaultdict(lambda: [0.0, None, None])
    def nm(s):
        if s < 0:
            p = sc['props'][-1 - s]; return 'prop ' + p['model'].split('/')[-1][:-5]
        return '%s mesh %d (%s)' % (F['meshes'][s]['kind'], s, F['meshes'][s]['mats'][0].split('/')[-1][:-5] if F['meshes'][s]['mats'] else '?')
    for ia, ib, A_, c_ in hits:
        k = tuple(sorted((int(src[ia]), int(src[ib]))))
        e = per[k]; e[0] += A_
        if e[1] is None: e[1] = [round(float(v)) for v in c_]; e[2] = [round(float(v), 2) for v in n[ia]]
    pairs = [dict(a=nm(k[0]), b=nm(k[1]), area=round(v[0], 1), at=v[1], n=v[2], same=k[0] == k[1]) for k, v in per.items()]
    pairs.sort(key=lambda r: -r['area'])
    bad = [r for r in pairs if r['area'] >= ZF_AREA and not (r['same'] and r['a'].startswith('prop '))]
    model = [r for r in pairs if r['area'] >= ZF_AREA and r['same'] and r['a'].startswith('prop ')]
    # ground-hugging faces over the terrain mesh
    gsel = (mkind != 'terrain') & (mkind != 'water')             # water meets the ground at every shore by design
    gh = ground_hug(sc, F, T[gsel], src[gsel], n[gsel], nm)
    gh_small = [r for r in gh if r['area'] < ZF_GROUND]; gh = [r for r in gh if r['area'] >= ZF_GROUND]
    return dict(pairs=pairs[:400], bad=bad, model=model, ground=gh, ground_small=gh_small, seconds=round(time.time() - t0))


def ground_hug(sc, F, T, src, n, nm):
    """up-facing non-terrain faces whose samples lie within ZF_D of the terrain mesh (either side) over more than ZF_AREA"""
    import check_play as CP
    import mv_open_edges as OE
    import mv_support as MSU
    kinds = np.array([m_['kind'] for m_ in F['meshes']], object)
    tsel = kinds[F['mesh']] == 'terrain'
    TT = F['T'][tsel]
    if not len(TT): return []
    TI = OE.TriIndex(TT)
    up = np.nonzero(n[:, 2] > 0.5)[0]
    rng = np.random.RandomState(15)
    WN = Winding(F)              # W4 fix pass: a face lying in the ground inside a stone solid (a footing's top under the body on it) is never seen
    per = defaultdict(lambda: [0.0, 0, None])
    import layout as L
    # W4 fix pass: only a face lying ALONG the ground (within 10 deg of the ground's own slope) can z-fight with it over an area; a
    # face crossing it (the c123's curved hull sunk into the flat ground, 1,598 u2 at 25-60 deg) meets it on a line
    cu = T[up].mean(1); e_ = 4.0
    gx = (L.height(cu[:, 0] + e_, cu[:, 1]) - L.height(cu[:, 0] - e_, cu[:, 1])) / (2 * e_)
    gy = (L.height(cu[:, 0], cu[:, 1] + e_) - L.height(cu[:, 0], cu[:, 1] - e_)) / (2 * e_)
    tn = np.stack([-gx, -gy, np.ones_like(gx)], 1); tn /= np.linalg.norm(tn, axis=1)[:, None]
    up = up[(n[up] * tn).sum(1) >= 0.985]
    for i in up:
        t = T[i]; A = 0.5 * np.linalg.norm(np.cross(t[1] - t[0], t[2] - t[0]))
        if A < 2.0: continue
        k = int(min(64, max(3, A / 16.0)))
        r1 = np.sqrt(rng.rand(k)); r2 = rng.rand(k)
        P = (1 - r1)[:, None] * t[0] + (r1 * (1 - r2))[:, None] * t[1] + (r1 * r2)[:, None] * t[2]
        near = TI.near(P.min(0) - [1, 1, 40], P.max(0) + [1, 1, 40])
        if not len(near): continue
        p0 = P - [0, 0, ZF_D]; p1 = P + [0, 0, ZF_D]
        h = MSU.seg_hits(p0, p1, near)
        if h.sum() >= 2 and h.mean() >= 0.3:
            h = h & np.array([not WN.inside(q + [0.0, 0.0, 0.3]) for q in P])
        if h.sum() >= 2 and h.mean() >= 0.3:          # a face lying in the ground, not one crossing it (a shore line, a sunk wreck)
            e = per[int(src[i])]; e[0] += A * h.mean(); e[1] += int(h.sum())
            if e[2] is None: e[2] = [round(float(v)) for v in P[h][0]]
    out = [dict(a=nm(s), area=round(v[0], 1), samples=v[1], at=v[2]) for s, v in per.items() if v[0] >= ZF_AREA]
    out.sort(key=lambda r: -r['area'])
    return out


def check_cracks(F):
    """15b (W4 pass 2 lesson): no see-through slit between two wall bays: at every bay boundary of the ring and the B court runs, rays
    straight across the wall (40 u inside its foot and top) 0.3 and 0.6 u either side of the boundary must all meet stone where the
    same rays 24 u inside the bay do"""
    import layout as L
    import mv_open_edges as OE
    import mv_support as MSU
    kinds = np.array([m_['kind'] for m_ in F['meshes']], object)
    TW = F['T'][kinds[F['mesh']] == 'world']
    TI = OE.TriIndex(TW)
    out = []; n = 0
    for run in L.wall_runs():
        a = np.array(run['a'], float); b = np.array(run['b'], float); l_ = float(np.linalg.norm(b - a)); u = (b - a) / l_; nn = np.array([u[1], -u[0]])
        bays = L.wall_bays(run['a'], run['b'], run['H'], run['T'], run['gaps'], ext=run['ext'])
        ends = sorted({round(t, 3) for (t0, t1, zb, zt) in bays for t in (t0, t1)})
        for t in ends:
            nb = [bb for bb in bays if bb[0] - 0.01 <= t <= bb[1] + 0.01]
            if len(nb) < 2: continue                                     # a run end or a gap: not between two bays
            z0 = max(bb[2] for bb in nb) + L.WALL_FOOT + 40.0; z1 = min(bb[3] for bb in nb) - 64.0
            if z1 <= z0: continue
            zs = np.arange(z0, z1, 16.0); n += 1
            def blocked(tt):
                p = a + u * tt
                P0 = np.array([[p[0] - nn[0] * (run['T'] + 40), p[1] - nn[1] * (run['T'] + 40), z] for z in zs])
                P1 = np.array([[p[0] + nn[0] * (run['T'] + 40), p[1] + nn[1] * (run['T'] + 40), z] for z in zs])
                near = TI.near(np.minimum(P0, P1).min(0) - 2, np.maximum(P0, P1).max(0) + 2)
                return MSU.seg_hits(P0, P1, near) if len(near) else np.zeros(len(zs), bool)
            ref = blocked(t - 24.0) & blocked(t + 24.0)
            for dt in (-0.6, -0.3, 0.3, 0.6):
                hole = ref & ~blocked(t + dt)
                if hole.any():
                    p = a + u * t; out.append(dict(run=run['name'], at=[round(float(p[0])), round(float(p[1])), round(float(zs[hole][0]))], rays=int(hole.sum()))); break
    return dict(boundaries=n, cracks=out)


# ---------------------------------------------------------------- 16 undersides
def check_undersides(F):
    import layout as L
    import mv_support as MSU
    import mv_open_edges as OE
    kinds = np.array([m_['kind'] for m_ in F['meshes']], object)
    tool = np.array([('materials/tools/' in x) for x in F['mats']])
    # a render mesh (it has a visible material somewhere) whose down face is a tools material
    render = np.array([any('materials/tools/' not in x for x in m_['mats']) for m_ in F['meshes']])
    T = F['T']; n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); ar = np.linalg.norm(n, axis=1); nz = n[:, 2] / np.maximum(ar, 1e-9)
    cand = np.nonzero((kinds[F['mesh']] == 'world') & render[F['mesh']] & tool[F['mat']] & (nz < -0.7) & (ar > 1e-3))[0]
    V = T[cand].reshape(-1, 3); g = L.height(V[:, 0], V[:, 1]).reshape(-1, 3)
    above = (T[cand][:, :, 2] > g + 2.0).any(1)
    cand = cand[above]
    allw = np.nonzero(np.isin(kinds[F['mesh']], ['world', 'terrain']))[0]
    TI = OE.TriIndex(T[allw])
    # round 6B (F3, gen 8 mesh 1895; MV_PC_UNDER_BODY=0: as gen 8): a stepped wall's upper body stands in the lower one, whose own bottom
    # is buried deeper than the terrain; the straight-down ray met the terrain (and a buried rock) inside the lower body first and read
    # the upper body's bottom as seen. Against the face's own mesh alone the face is inside that mesh's stone when both hold: straight
    # down, its first own face points down (the lower body's bottom), and straight up, it leaves more own bodies than it enters (the
    # lower body's top over it; review: the down test alone also hid a face over a buried own body with no top)
    msh = F['mesh'][allw]
    in_body = os.environ.get('MV_PC_UNDER_BODY', '1') != '0'
    out = []
    nT = np.cross(TI.T[:, 1] - TI.T[:, 0], TI.T[:, 2] - TI.T[:, 0]); nTz = nT[:, 2] / np.maximum(np.linalg.norm(nT, axis=1), 1e-9)
    for i in cand:
        c = T[i].mean(0)
        # seen when, looking straight down from just under it, the first surface is a floor (a top face or the terrain) more than 2 u
        # down, or nothing: a bottom face set inside another solid (a body standing in its footing) meets that solid's own bottom first
        ids = _ids_near(TI, c - [1, 1, 3000], c + [1, 1, 0])
        p = c - [0, 0, 0.3]
        if len(ids):
            t_, k_ = _ray_first(p, np.array([0.0, 0.0, -1.0]), TI.T[ids], 3000.0, ties=True)
            # (coincident faces: a body's top under a band's bottom at the same z: any of the tied first hits facing down = inside)
            if k_ is not None and (any(nTz[ids[j]] < 0.0 for j in k_) or t_ < 2.0): continue
            iw = ids[msh[ids] == F['mesh'][i]] if in_body else ids[:0]
            if len(iw):
                t2_, k2_ = _ray_first(p, np.array([0.0, 0.0, -1.0]), TI.T[iw], 3000.0, ties=True)
                if k2_ is not None and any(nTz[iw[j]] < 0.0 for j in k2_):
                    iu = _ids_near(TI, c - [1, 1, 1], c + [1, 1, 3000]); iu = iu[msh[iu] == F['mesh'][i]]
                    if _ray_net_exits(p, TI.T[iu], nTz[iu], 3000.0) >= 1: continue
        out.append(dict(mesh=int(F['mesh'][i]), mat=F['mats'][F['mat'][i]].split('/')[-1], at=[round(float(v)) for v in c], area=round(float(ar[i]) / 2, 1)))
    per = defaultdict(lambda: [0, 0.0, None])
    for r in out:
        e = per[r['mesh']]; e[0] += 1; e[1] += r['area']
        if e[2] is None: e[2] = r['at']
    rows = [dict(mesh=k, faces=v[0], area=round(v[1]), at=v[2], mat=F['meshes'][k]['mats'][0].split('/')[-1]) for k, v in per.items()]
    rows.sort(key=lambda r: -r['area'])
    return dict(faces=len(out), area=round(sum(r['area'] for r in out)), meshes=rows)


def _ids_near(TI, lo, hi):
    B = TI.B; ids = set()
    for a in range(int(math.floor(lo[0] / B)), int(math.floor(hi[0] / B)) + 1):
        for b in range(int(math.floor(lo[1] / B)), int(math.floor(hi[1] / B)) + 1): ids.update(TI.b.get((a, b), ()))
    if not ids: return np.zeros(0, np.int64)
    ids = np.fromiter(ids, np.int64)
    return ids[(TI.lo[ids] <= hi).all(1) & (TI.hi[ids] >= lo).all(1)]


def _ray_net_exits(p, T, nz, tmax):
    """(round 6B) straight up from p: own faces crossed pointing up (leaving a body) minus pointing down (entering one), each distinct
    height counted once (a ray through a shared edge of two triangles meets both): >= 1 = p is inside a closed body of these faces"""
    if not len(T): return 0
    d = np.array([0.0, 0.0, 1.0]); e1 = T[:, 1] - T[:, 0]; e2 = T[:, 2] - T[:, 0]
    h = np.cross(d[None], e2); a = (e1 * h).sum(1); ok = np.abs(a) > 1e-9
    f = np.where(ok, 1.0 / np.where(ok, a, 1.0), 0.0); s = p[None] - T[:, 0]; u = f * (s * h).sum(1)
    q = np.cross(s, e1); v = f * (q * d[None]).sum(1); t = f * (q * e2).sum(1)
    hit = ok & (u >= -1e-6) & (u <= 1 + 1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6) & (t > 1e-4) & (t <= tmax) & (np.abs(nz) > 0.05)
    ups = {round(float(t[j]) / 0.05) for j in np.nonzero(hit & (nz > 0))[0]}; dns = {round(float(t[j]) / 0.05) for j in np.nonzero(hit & (nz < 0))[0]}
    return len(ups) - len(dns)


def _ray_first(p, d, T, tmax, ties=False):
    """-> (distance, index) of the first triangle of T hit by the ray p + t d, 0 < t <= tmax, or (None, None)"""
    e1 = T[:, 1] - T[:, 0]; e2 = T[:, 2] - T[:, 0]
    h = np.cross(d[None], e2); a = (e1 * h).sum(1); ok = np.abs(a) > 1e-9
    f = np.where(ok, 1.0 / np.where(ok, a, 1.0), 0.0); s = p[None] - T[:, 0]; u = f * (s * h).sum(1)
    q = np.cross(s, e1); v = f * (q * d[None]).sum(1); t = f * (q * e2).sum(1)
    hit = ok & (u >= -1e-6) & (u <= 1 + 1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6) & (t > 1e-4) & (t <= tmax)
    if not hit.any(): return None, None
    k = np.nonzero(hit)[0]; k0 = k[np.argmin(t[k])]
    if ties: return float(t[k0]), [int(j) for j in k if t[j] <= t[k0] + 0.05]
    return float(t[k0]), int(k0)


def run(vmap, which=('13', '14', '15', '16'), sc=None, verbose=True):
    import check_play as CP
    sc = sc or CP.load_scene(vmap)
    F = load_faces(vmap)
    res = {}; fails = []
    if '13' in which:
        r = check_scatter(sc, F); res['13'] = r
        c = Counter(b['model'] for b in r['bad'])
        print('13 scatter in stone: %d scatter instances, %d with their core in a stone mesh%s' % (r['tested'], len(r['bad']), (' (' + ', '.join('%s %d' % kv for kv in c.most_common(8)) + ')') if c else ''))
        for b in r['bad'][:12]: print('    %s at %s (core r %.0f)' % (b['model'], b['o'], b['r']))
        if r['bad']: fails.append('scatter in stone')
    if '14' in which:
        r = check_lions(sc); res['14'] = r
        print('14 lions: %d placed, %d paired, %d with %d u of clear view, %d bad' % (len(r['lions']), sum(l_['paired'] for l_ in r['lions']),
              sum(l_['clear'] >= 0.99 for l_ in r['lions']), LION_VIEW, len(r['bad'])))
        for b in r['lions']: print('    %s at %s yaw %d: clear %.0f %% (nearest hit %d u), %s' % (b['model'], b['o'], b['yaw'], b['clear'] * 100, b['worst'], 'paired' if b['paired'] else 'NO PAIR'))
        if r['bad']: fails.append('lions')
    if '15' in which:
        r = check_zfight(sc, F); res['15'] = r
        print('15 z-fight: %d coplanar overlaps >= %.0f u2 (of %d pairs found), %d faces hugging the terrain mesh within %.1f u (%.0f s)' % (
            len(r['bad']), ZF_AREA, len(r['pairs']), len(r['ground']), ZF_D, r['seconds']))
        for b in r['bad'][:15]: print('    %.0f u2  %s + %s at %s' % (b['area'], b['a'], b['b'], b['at']))
        for b in r['ground'][:10]: print('    %.0f u2  %s on the terrain at %s' % (b['area'], b['a'], b['at']))
        if r['ground_small']: print('    listed, under %.0f u2 in the ground (rock / wreck bellies): ' % ZF_GROUND + ', '.join('%s %.0f' % (b['a'][5:] if b['a'].startswith('prop ') else b['a'], b['area']) for b in r['ground_small'][:12]))
        mm = {}
        for b in r['model']: mm[b['a']] = mm.get(b['a'], 0) + b['area']
        if mm: print('    inside our own models (decal cards 0.06-0.26 u over their board, coplanar faces; a model rebuild + compile, not placement): ' +
                     ', '.join('%s %.0f u2 x%d' % (k[5:], v / max(1, sum(1 for b in r['model'] if b['a'] == k)), sum(1 for b in r['model'] if b['a'] == k)) for k, v in sorted(mm.items(), key=lambda kv: -kv[1])))
        if r['bad'] or r['ground']: fails.append('z-fight')
        c = check_cracks(F); res['15b'] = c
        print('15b cracks: %d bay boundaries of the ring and B court runs, %d with a see-through slit' % (c['boundaries'], len(c['cracks'])))
        for b in c['cracks'][:10]: print('    %s at %s (%d rays through)' % (b['run'], b['at'], b['rays']))
        if c['cracks']: fails.append('cracks')
    if '16' in which:
        r = check_undersides(F); res['16'] = r
        print('16 undersides: %d visible down faces with a nodraw / tools material (%d u2) in %d meshes' % (r['faces'], r['area'], len(r['meshes'])))
        for b in r['meshes'][:12]: print('    mesh %d (%s): %d faces, %d u2, e.g. at %s' % (b['mesh'], b['mat'], b['faces'], b['area'], b['at']))
        if r['faces']: fails.append('undersides')
    json.dump(res, open(os.path.join(OUT, 'placecheck.json'), 'w'), indent=1, default=str)
    return res, fails


if __name__ == '__main__':
    args = [a for a in sys.argv[1:] if not a.startswith('-')]
    which = tuple(a for a in args[1:]) or ('13', '14', '15', '16')
    _, f = run(args[0], which)
    print('RESULT: ' + ('clean' if not f else 'FAILED: ' + ', '.join(f)))
    sys.exit(1 if f else 0)
