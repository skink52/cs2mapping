"""mg_monsoon performance pass 2 (render budget, 22 Dec 2026): the last pass over the generated map, after mv_perf. It rewrites render keys of
prop_static entities only: nothing is added, moved or removed, no collision, no material. Why each rule is safe and what it is worth:
design/monsoon_perf/REPORT.md. AI-generated (Claude) for skink52. Simulated (mv_cost.py), not seen in CS2.

MV_PERF2=0 turns the pass off. Each part has its own switch:
  MV_PERF2_UNFADE   (1) small props with few triangles at range (UNFADE) lose their fade, so they merge: a faded prop_static is a scene object of
                    its own (measured, mv_perf.py). The 289 rice rows alone are 130 objects in the worst views, for 3,500 triangles. They are
                    drawn further out than before, never less. 0: off
  MV_PERF2_WRAPPED  (1) a model placed as our LOD wrapper (models/mv/stock_lod/) with a far LOD (a switch at FAR_T or later) loses its fade
                    too: the LOD does the fade's work. Does nothing until lod_banyan.py --stock2 has been run and compiled. 0: off
  MV_PERF2_QUOIN    (4000) the carved corner stones (corner_180_02 / _03: 1,724 / 2,030 triangles, one LOD) fade out at this distance instead of
                    6,000. They stand 0.85-1.85 u proud of the same stone's wall: under half a pixel at 4,000 u. The other wall relief fades
                    at 3,000 already. 0: off
  MV_PERF2_SHADE    (1) a prop that stands wholly in the shade of the map's own walls and ground casts no sun shadow: everything its shadow
                    could fall on is in that same shade. Tested against the world meshes that cast, seen from the sun. 0: off
  MV_PERF2_OCCLUDE  (0) visoccluder 1 on the solid buildings, containers, armour and high sandbag walls (OCCLUDER), so the compiled vis may hide what is
                    behind them (props never block it by default). Off: vis time and popping have to be seen in a compile first. 1: on

build(W): called by make_map.py after mv_perf.build.    python mv_perf2.py <in.vmap> <out.vmap>: the pass on a finished map (for tests).
"""
import os, re, sys
from collections import Counter
import numpy as np

# measured with mv_cost.py, 58 eyes x 12 directions, LODs at 1080p: each adds under about 1,300 triangles per scene object saved in the
# worst views. Not here: light shafts, puddles, fallen leaves, ground grass (cards that shimmer at range), wall trims, vines, root clusters
UNFADE = re.compile(r'/(rice_row_[abc]|zone_stake|aztec_fern_style_[abc]_0\d|aztec_tropical_foliage_small_01|aztec_tropical_foliage2_single_vine_02|hr_aztec_roots_edge_0\d'
                    r'|aztec_wall_02_pilaster_05|aztec_river_rock_0[25]|drum_(od|rust)|ammo_can|vg_can|ammo_box_01_(medium|large)|nva_ammo_case(_open)?|crate_wooden_01_[de]'
                    r'|cot|radio_prc25|fish_trap|it_lantern1(_off)?)\.vmdl$')
QUOIN = re.compile(r'/aztec_wall_stone_04_corner_180_0[23]\.vmdl$')
OCCLUDER = re.compile(r'/(hooch_[abc]|camp_hut|school|bunker_large|bunker_small|fdc_bunker|french_bunker|gp_tent|conex|m113|t54|sandbag_w_h[34])\.vmdl$')
FAR_T = 200.0
CELL = 12.0          # MV_PERF2_SHADE: cell of the picture from the sun, u. A cell counts as covered when the eight round it are covered too
MARGIN = 2.0         # and the cover is at least this much nearer the sun than the prop's nearest point


def _env(n, d): return os.environ.get(n, d).strip().lower()


def shaded(M, sun):
    """per prop that casts: does all of its bounds stand in the shade of the world meshes that cast? sun: unit vector toward it"""
    from scipy.ndimage import minimum_filter
    s = np.asarray(sun, float); s = s / np.linalg.norm(s); a = np.cross([0.0, 0.0, 1.0], s); a /= np.linalg.norm(a); B = np.stack([a, np.cross(s, a), s])
    T = M.occ[M.occ_cast].astype(float) @ B.T; lo = T.reshape(-1, 3).min(0) - 10 * CELL; n = ((T.reshape(-1, 3).max(0) - lo) / CELL).astype(int) + 11; D = np.full((n[0], n[1]), -1e9)
    edge = np.sqrt(((T[:, [1, 2, 0], :2] - T[:, :, :2]) ** 2).sum(2)).max(1); k = np.maximum(np.ceil(edge / (0.7 * CELL)).astype(int), 1)      # samples closer than a cell
    for q in np.unique(k):
        t = T[k == q]; u, v = np.meshgrid(np.arange(q + 1), np.arange(q + 1)); m = u + v <= q; u = u[m] / q; v = v[m] / q; st = max(1, 2000000 // len(u))
        for i in range(0, len(t), st):
            x = t[i:i + st]; P = (x[:, None, 0] + (x[:, 1] - x[:, 0])[:, None] * u[None, :, None] + (x[:, 2] - x[:, 0])[:, None] * v[None, :, None]).reshape(-1, 3)
            np.maximum.at(D, (((P[:, 0] - lo[0]) / CELL).astype(int), ((P[:, 1] - lo[1]) / CELL).astype(int)), P[:, 2])
    D = minimum_filter(D, 3); c8 = np.array([(x, y, z) for x in (0, 1) for y in (0, 1) for z in (0, 1)], float); out = np.zeros(len(M.model), bool)
    for i in np.nonzero(M.cast)[0]:
        W = (((M.lo[i] + c8 * (M.hi[i] - M.lo[i])) * M.S[i]) @ M.R[i].T + M.O[i]) @ B.T
        x0, y0 = ((W.min(0)[:2] - lo[:2]) / CELL).astype(int); x1, y1 = ((W.max(0)[:2] - lo[:2]) / CELL).astype(int)
        if x0 < 0 or y0 < 0 or x1 >= n[0] or y1 >= n[1]: continue
        out[i] = bool((D[x0:x1 + 1, y0:y1 + 1] > W[:, 2].max() + MARGIN).all())
    return out


def apply(M, env=_env):
    """the pass on a map read by mv_cost.parse / load -> counts"""
    if env('MV_PERF2', '1') == '0': return dict(off='MV_PERF2=0')
    from mv_perf import _set, _drop
    import check_world as CW
    st = Counter(); by = Counter(); q = float(env('MV_PERF2_QUOIN', '4000') or 0); un = env('MV_PERF2_UNFADE', '1') != '0'; wr = env('MV_PERF2_WRAPPED', '1') != '0'
    far = {m for m in set(M.model) if wr and '/stock_lod/' in m and CW.model_lods(m)[-1][0] >= FAR_T}
    for e, m, f in zip(M.ents, M.model, M.fade):
        if f <= 0: continue
        p = e.get('entity_properties'); st['faded_before'] += 1
        if (un and UNFADE.search(m)) or m in far: _drop(p, 'fademindist', 'fademaxdist'); st['unfaded'] += 1; by[m.split('/')[-1][:-5]] += 1
        elif q > 0 and QUOIN.search(m) and f > q: _set(p, 'fademaxdist', '%g' % q); _set(p, 'fademindist', '%g' % (0.8 * q)); st['quoins_nearer'] += 1
    if env('MV_PERF2_OCCLUDE', '0') != '0':
        for e, m in zip(M.ents, M.model):
            if OCCLUDER.search(m): _set(e.get('entity_properties'), 'visoccluder', '1'); st['occluders'] += 1
    if env('MV_PERF2_SHADE', '1') != '0':
        import mv_env
        for i in np.nonzero(shaded(M, mv_env.sun_dir()))[0]: _set(M.ents[i].get('entity_properties'), 'disableshadows', '1'); st['shadow_off_in_shade'] += 1
        st['casters_before'] = int(M.cast.sum())
    st = dict(st); st['unfaded_by'] = dict(by.most_common(8)); return st


def build(W=None):
    """make_map.py: everything generated so far (vmaplib.new_children)"""
    if _env('MV_PERF2', '1') == '0': print('mv_perf2: off'); return
    import vmaplib, mv_cost
    N = []
    for c in vmaplib.new_children:
        if c.type in ('CMapEntity', 'CMapMesh'): N.append((c, None)); N += list(mv_cost.walk(c, c if c.type == 'CMapEntity' else None))
    st = apply(mv_cost.parse(N)); print('mv_perf2 (render budget): %s' % st); return st


if __name__ == '__main__':
    if len(sys.argv) != 3 or os.path.abspath(sys.argv[1]) == os.path.abspath(sys.argv[2]): print(__doc__); sys.exit(2)
    import mv_cost
    M = mv_cost.load(sys.argv[1]); print('mv_perf2: %s' % apply(M)); M.doc.save(sys.argv[2])
