"""mg_monsoon overhaul 6 W3: floating-parts check (check_world 12). Playtest 7: "spire fences float where they don't fit".

Every placed piece of stone ornament (the hr_aztec / de_ancient kit on the walls, gopuras, towers and temple D: trims, crowns, combs,
caps, rails, posts, quoins, frames, tiles, panels, pilasters, lintels, crests, sculpture, our guardian lions) must rest on something over
at least SUPPORT (80 %) of the side it rests on:
  - its bottom (every model-space triangle facing down, world frame): a support surface at most DROP (8 u) under the sample point;
  - its back, for the pieces hung on a face (trims, frames, tiles, panels, pilasters: the model's front axis, FRONT): a support surface
    at most GAP (6 u) behind the sample point.
Friezes (HANG_TOP, crown_02) are also judged on each end fifth of their length (an end in the air past a short face fails), and a piece
is never supported by another copy of its own model (W3 review fix, 20 Dec 2026).
A sample point also counts as supported when it is inside a closed world mesh or a prop's collision hull (set into a body: generalised
winding number over 0.5 for any one solid, round 4; was an odd number of crossings straight up), or under the terrain. Support = world meshes, terrain, the collision hulls of solid props and the render meshes of the other props
touching it (not foliage), never the piece itself. Samples: up to NS points per instance on those triangles, area weighted (seeded).

usage: python mv_support.py <map.vmap> [--only key,key] [--all]   -> out/support_placed.json; exit 1 when an instance is under SUPPORT
AI-generated (Claude) for skink52, 19 Dec 2026. Unit tested on the generated map only; not compiled, not seen in game."""
import os, sys, json, math, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from noise import cross
OUT = os.path.join(HERE, '..', 'out')

SUPPORT = 0.80
DROP, GAP, NS = 8.0, 6.0, 240
# which models are tested: wall / temple ornament (ground rocks, rubble piles, foliage, roots and candles are not: check_play 6 tests those)
TEST = ('aztec_trims/', 'aztec_walls/aztec_wall_02_', 'aztec_walls/aztec_wall_stone_04_corner', 'aztec_walls/aztec_wall_stone_04_doorlintel',
        'aztec_walls/aztec_wall_stone_01_64x256', 'aztec_walls/aztec_wall_03_rubble_corner', 'aztec_walls/aztec_wall_03_collapsed_edge',
        'aztec_roofs/', 'aztec_sculpture/', 'guardian_statue')
SKIP = ('floor_relief', 'surface_deco')            # floor reliefs lie in the paving (their bottom is under it by design); tiles: see FRONT
# model-space front axis of the pieces hung on a face (docs/OVERHAUL_5_STOCK.md 2, mv_khmer header): their back is -front
FRONT = {'trims_style_a': (0, 1, 0), 'trims_style_c': (0, 1, 0), 'frame_angle': (0, 1, 0), 'frame_64x56': (0, 1, 0), 'frame_84x56': (0, 1, 0),
         'deco_panel': (0, 1, 0), 'doorframe': (0, 1, 0), 'pilaster_06': (0, -1, 0), 'surface_deco': (-1, 0, 0),
         'roof_trim': (1, 0, 0), 'doorlintel': (0, 1, 0)}
EITHER = ('doorlintel',)
HANG_TOP = ('crown_02',)        # a frieze course: stands on a ledge (a tier, a cornice ring) or hangs from the cornice band right over it
SPAN = ('wall_02_trim_03_',)    # balustrade rails between posts: judged on their two end fifths (what bears on the posts)        # set on a face over a passage (mv_khmer minor gopura) or laid in rubble (temple bays): its back or its bottom


_WRAP = {}


def tested(model):
    if '/stock_lod/' in model:                          # (map join) our LOD wrapper of a stock piece: judged by the stock path (else lod_banyan --stock2 hides 571 pieces)
        if not _WRAP: import lod_banyan as LB; _WRAP.update({LB.stock_lod_model(m): m for m in LB.STOCK_HEAVY + LB.STOCK_2})
        model = _WRAP.get(model, model)
    return any(k in model for k in TEST) and not any(k in model for k in SKIP)


def front_of(model):
    for k, v in FRONT.items():
        if k in model: return np.array(v, float)
    return None


def seg_hits(P0, P1, T, count=False):
    """segments P0[i] -> P1[i] against triangles T (N, 3, 3): bool hit per segment (or the number of crossings)"""
    n = len(P0); out = np.zeros(n, np.int64 if count else bool)
    if not len(T) or not n: return out
    e1 = T[:, 1] - T[:, 0]; e2 = T[:, 2] - T[:, 0]
    for c0 in range(0, n, max(1, 400000 // max(len(T), 1))):
        p0 = P0[c0:c0 + max(1, 400000 // max(len(T), 1))]; d = P1[c0:c0 + len(p0)] - p0
        h = np.cross(d[:, None, :], e2[None]); a = (e1[None] * h).sum(2); ok = np.abs(a) > 1e-9
        f = np.where(ok, 1.0 / np.where(ok, a, 1.0), 0.0)
        s = p0[:, None, :] - T[None, :, 0]; u = f * (s * h).sum(2)
        q = np.cross(s, e1[None]); v = f * (q * d[:, None, :]).sum(2); t = f * (q * e2[None]).sum(2)
        hit = ok & (u >= 0) & (u <= 1) & (v >= 0) & (u + v <= 1) & (t >= 0) & (t <= 1)
        out[c0:c0 + len(p0)] = hit.sum(1) if count else hit.any(1)
    return out


def samples(T, mask, n, rng):
    """area-weighted points on the triangles T[mask]"""
    Tm = T[mask]
    if not len(Tm): return np.zeros((0, 3))
    A = 0.5 * np.linalg.norm(np.cross(Tm[:, 1] - Tm[:, 0], Tm[:, 2] - Tm[:, 0]), axis=1)
    if A.sum() <= 0: return np.zeros((0, 3))
    k = rng.choice(len(Tm), size=n, p=A / A.sum())
    r1 = np.sqrt(rng.rand(n)); r2 = rng.rand(n)
    return (1 - r1)[:, None] * Tm[k, 0] + (r1 * (1 - r2))[:, None] * Tm[k, 1] + (r1 * r2)[:, None] * Tm[k, 2]


WINDING = os.environ.get('MV_SUPPORT_WINDING', '1') != '0'
# round 4 (check_world 12 in gen 7a: 86 pilasters; round 3c's 8 leftovers): the inside test counted crossings straight up PER MESH, so a
# point inside two overlapping closed boxes of ONE mesh (a wall's footing box and the buttress box over it, both in the same world
# mesh) crossed 2 faces and read as outside. MV_SUPPORT_WINDING=1 (default): inside = the generalised winding number of that mesh's
# whole triangle set (as mv_placecheck.Winding) > 0.5: 1 in one box, 2 where two overlap, 0 outside, so a mesh of overlapping boxes
# counts as the union of its boxes. MV_SUPPORT_WINDING=0: the old parity test.


def winding(P, T):
    """generalised winding number of the points P (n, 3) against the triangles T (m, 3, 3) (Van Oosterom-Strackee solid angles)"""
    out = np.zeros(len(P))
    if not len(T) or not len(P): return out
    step = max(1, 400000 // len(T))
    for c0 in range(0, len(P), step):
        A = T[None, :, 0] - P[c0:c0 + step, None]; B = T[None, :, 1] - P[c0:c0 + step, None]; C = T[None, :, 2] - P[c0:c0 + step, None]
        la, lb, lc = (np.sqrt((X * X).sum(2)) for X in (A, B, C))
        num = (A * cross(B, C)).sum(2)
        den = la * lb * lc + (A * B).sum(2) * lc + (A * C).sum(2) * lb + (B * C).sum(2) * la
        out[c0:c0 + step] = np.arctan2(num, den).sum(1) / (2.0 * math.pi)
    return out


def instance(r, T, near_sup, near_solid, front, rng, height=None, either=False, solid_src=None, span=False, hang_top=False, solid_tris=None):
    """-> dict(bottom=(supported, n), back=(supported, n), frac) for one placed instance (model triangles T in model space).
    solid_tris: sid -> every triangle of that solid (the winding test, WINDING); None = the parity test on near_solid"""
    import check_play as CP
    R = CP.rot_matrix(r['a']); s = np.array(r['s'], float); o = np.array(r['o'], float)
    Tw = (T * s) @ R.T + o
    nrm = np.cross(Tw[:, 1] - Tw[:, 0], Tw[:, 2] - Tw[:, 0]); ln = np.linalg.norm(nrm, axis=1); nrm = nrm / np.maximum(ln, 1e-9)[:, None]
    down = (nrm[:, 2] < -0.5) & (ln > 1e-6)
    zmin = Tw[:, :, 2].min()
    if not down.any():                                       # open bottom: the lowest 2 u band of the mesh
        down = Tw[:, :, 2].min(1) < zmin + 2.0
    # only the bottom of the piece rests (an underside up in a cornice's profile does not): the down faces within 30 % of its height
    hgt = Tw[:, :, 2].max() - zmin
    down &= Tw.mean(1)[:, 2] < zmin + max(3.0, min(16.0, 0.1 * hgt))       # (a lion's jaw, a cornice's soffit: not what it stands on)
    Pb = samples(Tw, down, NS, rng)
    if span and len(Pb):
        ax = R @ np.array([1.0, 0.0, 0.0]); d_ = Pb @ ax; lo_, hi_ = d_.min(), d_.max(); k_ = 0.2 * (hi_ - lo_)
        Pb = Pb[(d_ < lo_ + k_) | (d_ > hi_ - k_)]
    res = dict()
    def ok_pts(P, d):
        if not len(P): return np.zeros(0, bool)
        a = seg_hits(P + d * 1.0, P - d * (DROP if d[2] > 0.5 else GAP), near_sup)
        ins = np.zeros(len(P), bool)
        if len(near_solid) and WINDING and solid_tris is not None:
            # inside any one solid over the footprint (a solid holding the point has a face over it): winding number of its whole
            # triangle set, so overlapping boxes of one mesh count as their union (round 4)
            for sid in np.unique(solid_src):
                todo = ~ins
                if not todo.any(): break
                ins[todo] |= np.abs(winding(P[todo], solid_tris(int(sid)))) > 0.5
        elif len(near_solid):                               # inside a closed mesh: odd crossings straight up, counted per mesh (two
            for sid in np.unique(solid_src):                # overlapping bodies, a pilaster set into a wall and a tower, are each odd)
                ins |= seg_hits(P + 0.01, P + np.array([0.0, 0.0, 6000.0]), near_solid[solid_src == sid], count=True) % 2 == 1
        bur = height(P[:, 0], P[:, 1]) > P[:, 2] + 1.0 if height is not None else np.zeros(len(P), bool)
        return a | ins | bur
    ob = ok_pts(Pb, np.array([0.0, 0.0, 1.0]))
    res['bottom'] = (int(ob.sum()), int(len(ob)))
    Pr = Pb
    if hang_top:
        zmax = Tw[:, :, 2].max(); up = (nrm[:, 2] > 0.5) & (ln > 1e-6) & (Tw.mean(1)[:, 2] > zmax - max(3.0, min(16.0, 0.1 * hgt)))
        Pt = samples(Tw, up, NS, rng)
        ot = ok_pts(Pt, np.array([0.0, 0.0, -1.0])) if len(Pt) else np.zeros(0, bool)
        res['top'] = (int(ot.sum()), int(len(ot)))
        if len(ot) and ot.mean() > ob.mean(): ob = ot; Pr = Pt
        # W3 fix (review W3-R2): a frieze longer than the face it sits on has its ends in the air while its middle stands on the ledge;
        # the whole-length share hid that (the prasat crown_02 friezes, 105 u on 49-u faces, passed at 0.85). Each end fifth along the
        # model's long axis (x) must be supported too: the piece's share is the lowest of the whole and the two ends.
        if len(ob) >= 20:
            ax = R @ np.array([1.0, 0.0, 0.0]); d_ = Pr @ ax; lo_, hi_ = d_.min(), d_.max(); k_ = 0.2 * (hi_ - lo_)
            ends = [ob[d_ < lo_ + k_], ob[d_ > hi_ - k_]]
            res['ends'] = [round(float(e.mean()), 3) if len(e) else 1.0 for e in ends]
            worst = min(res['ends'])
            if worst < ob.mean():
                res['frac'] = round(worst, 3); res['lo'] = Tw.reshape(-1, 3).min(0).round(1).tolist(); res['hi'] = Tw.reshape(-1, 3).max(0).round(1).tolist()
                return res
    tot, n = int(ob.sum()), len(ob)                         # a piece hung on a face is judged by its back only
    if front is not None:
        fw = R @ front
        # the back: the model's own surface within 3 u of its rearmost plane along the front axis (any face: an open-backed pilaster's
        # flanges, a frame's back ring; not the inside of its front plate, which faces back but stands proud)
        Pa = samples(Tw, ln > 1e-6, NS * 12, rng)
        d_ = Pa @ fw
        Pk = Pa[d_ < d_.min() + 3.0][:NS] if len(Pa) else Pa
        ok_ = ok_pts(Pk, fw)
        res['back'] = (int(ok_.sum()), int(len(ok_)))
        if either and tot / max(n, 1) >= ok_.sum() / max(len(ok_), 1): pass
        else: tot, n = int(ok_.sum()), len(ok_)
    res['frac'] = round(tot / max(n, 1), 3)
    res['lo'] = Tw.reshape(-1, 3).min(0).round(1).tolist(); res['hi'] = Tw.reshape(-1, 3).max(0).round(1).tolist()
    return res


def check(vmap, only=None, verbose=True, scene=None):
    """check_world 12 -> dict(tested, failed [rows], per_model {model: [instances, failed, worst frac]})"""
    import check_play as CP
    import mv_open_edges as OE
    import layout as L
    t0 = time.time()
    sc = scene or CP.load_scene(vmap)
    k_ = sc['kinds']; srcs = sc['srcs']
    rows = [p for p in sc['props'] if tested(p['model'])]
    if only: rows = [p for p in rows if any(k in p['model'] for k in only)]
    sup_mask = (k_ == CP.K_WORLD) | (k_ == CP.K_TERRAIN) | (k_ == CP.K_HULL)
    idx_sup = np.nonzero(sup_mask)[0]
    TI = OE.TriIndex(sc['tris'][idx_sup]); src_sup = srcs[idx_sup]; kind_sup = k_[idx_sup]
    # round 4: every triangle of each solid (world mesh / prop hull), for the winding-number inside test
    _so = np.argsort(srcs, kind='stable'); _ss = srcs[_so]; _solid_cache = {}
    solid_ok = (k_ == CP.K_WORLD) | (k_ == CP.K_HULL)
    def solid_tris(sid):
        if sid not in _solid_cache:
            i0, i1 = np.searchsorted(_ss, sid), np.searchsorted(_ss, sid, side='right'); ii = _so[i0:i1]
            _solid_cache[sid] = sc['tris'][ii[solid_ok[ii]]]
            if len(_solid_cache) > 4096: _solid_cache.pop(next(iter(_solid_cache)))
        return _solid_cache[sid]
    # the TriIndex keeps its own order: map back through the ids it returns
    rng = np.random.RandomState(1203)
    out = []; per = {}
    # other props' visual meshes support too (a rail on its posts: the stock posts' collision is lower than their carved cap)
    plo = np.array([p['lo'] for p in sc['props']], float); phi = np.array([p['hi'] for p in sc['props']], float)
    _vis = {}
    def vis(i):
        if i in _vis: return _vis[i]
        p = sc['props'][i]; mm = OE.model_mesh(p['model']); v = None
        if mm is not None and len(mm[0]) and mm[1].mean() <= 0.5 and not any(k in p['model'] for k in ('foliage', 'fern', 'roots', 'banyan', 'vine')):
            v = (mm[0] * np.array(p['s'], float)) @ CP.rot_matrix(p['a']).T + np.array(p['o'], float)
        _vis[i] = v; return v
    pidx = {id(p): i for i, p in enumerate(sc['props'])}
    for n_, r in enumerate(rows):
        rng = np.random.RandomState(1203 + n_)                  # per instance: a result does not depend on which others were tested
        mm = OE.model_mesh(r['model'])
        if mm is None or not len(mm[0]): continue
        T = mm[0]
        lo, hi = np.array(r['lo']) - 12.0, np.array(r['hi']) + 12.0
        me = pidx[id(r)]
        ids = _near_ids(TI, lo, hi); ids = ids[src_sup[ids] != me]
        near = TI.T[ids]
        nb = np.nonzero((plo <= hi).all(1) & (phi >= lo).all(1))[0]
        # W3 fix (review W3-R2): never another copy of the same model (four friezes crossing at a ring's corners held each other up),
        # and never another tested ornament piece for a frieze (crown_02): a frieze rests on stone, not on a neighbouring frieze
        ht = any(k in r['model'] for k in HANG_TOP)
        nb = [i for i in nb if i != me and sc['props'][i]['model'] != r['model'] and not (ht and tested(sc['props'][i]['model']))]
        extra = [v for v in (vis(i) for i in nb) if v is not None]
        if extra: near = np.concatenate([near] + extra)
        # the inside test casts straight up: every solid triangle over the footprint, however high (a wall's top is far over its trims)
        ids2 = _near_ids(TI, lo, np.array([hi[0], hi[1], 1e6])); ids2 = ids2[(src_sup[ids2] != me) & (kind_sup[ids2] != CP.K_TERRAIN)]
        solid = TI.T[ids2]; solid_src = src_sup[ids2]
        res = instance(r, T, near, solid, front_of(r['model']), rng, height=lambda x, y: L.height(x, y), either=any(k in r['model'] for k in EITHER), solid_src=solid_src, span=any(k in r['model'] for k in SPAN), hang_top=any(k in r['model'] for k in HANG_TOP), solid_tris=solid_tris)
        pm = per.setdefault(r['model'], [0, 0, 1.0]); pm[0] += 1; pm[2] = min(pm[2], res['frac'])
        if res['frac'] < SUPPORT:
            pm[1] += 1
            out.append(dict(model=r['model'], name=r['name'], o=[round(v) for v in r['o']], a=[round(v, 1) for v in r['a']], s=[round(v, 2) for v in r['s']], **res))
        if verbose and n_ % 500 == 499: print('    12 support: %d / %d, %d under %.0f %%, %.0f s' % (n_ + 1, len(rows), len(out), SUPPORT * 100, time.time() - t0), flush=True)
    return dict(tested=len(rows), failed=out, per_model=per, seconds=round(time.time() - t0))


def _near_ids(TI, lo, hi):
    B = TI.B; ids = set()
    for i in range(int(math.floor(lo[0] / B)), int(math.floor(hi[0] / B)) + 1):
        for j in range(int(math.floor(lo[1] / B)), int(math.floor(hi[1] / B)) + 1):
            ids.update(TI.b.get((i, j), ()))
    if not ids: return np.zeros(0, np.int64)
    ids = np.fromiter(ids, np.int64)
    ok = (TI.lo[ids] <= hi).all(1) & (TI.hi[ids] >= lo).all(1)
    return ids[ok]


def report(res, n=30):
    print('12 support (floating parts): %d ornament instances tested, %d under %.0f %% of their resting side supported (%.0f s)'
          % (res['tested'], len(res['failed']), SUPPORT * 100, res['seconds']))
    bad = sorted(((m, v) for m, v in res['per_model'].items() if v[1]), key=lambda kv: -kv[1][1])
    for m, v in bad[:12]: print('    %-60s %3d of %3d, worst %.2f' % (m.split('/')[-1], v[1], v[0], v[2]))
    for f in sorted(res['failed'], key=lambda f: f['frac'])[:n]:
        print('    %.2f %s at %s yaw %.0f scale %s (bottom %s%s)' % (f['frac'], f['model'].split('/')[-1][:-5], f['o'], f['a'][1], f['s'], f['bottom'],
                                                          ', back %s' % (f['back'],) if 'back' in f else ''))


def main(argv):
    vmap = argv[0]
    only = None
    if '--only' in argv: only = argv[argv.index('--only') + 1].split(',')
    res = check(vmap, only=only)
    report(res)
    json.dump(res, open(os.path.join(OUT, 'support_placed.json'), 'w'), indent=1)
    return 1 if res['failed'] else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
