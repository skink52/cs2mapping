"""Which props hang over the ground or are buried in it (1 Dec 2026, the user: "the sandbags and some of the props in the trenches are floating
or in the ground too, so check for that"). Reads a map, writes only the report.

usage: python tools/check_float.py <map.vmap> [--stage out/addon] [--json out/final/float.json] [--all] [--eps 2.0]

For every prop_static of ours (models/tw/, not planes, players, ladders, lanterns or what hangs on a wall by design) over the battlefield, from
its render mesh (first LOD): the underside is sampled in 5-u columns (the lowest mesh point of each), and under every column the highest
thing that can carry it: ground, sheets, world meshes, or the hull of another prop. gap = underside - support.
  floating   the prop's LEAST gap is over --eps, or more than 60 % of its contact columns (those within 4 u of its lowest point) hang
             by more than --eps + 1.5
  over a hole   (sandbag rows, 28 Dec 2026) 56 u or more of its length have nothing under them over the whole width
  buried     more than 75 % of the mesh's height is below the visible ground (median over its columns): nothing of it reads
Exit 1 when anything generated (vis groups tw_gen, tw_screens) is floating or buried (the user's own objects, vis group tw_user /
none, are listed only). tools/patch_float.py (chain stage 8p_float) uses load / candidates / measure to seat the generated ones. Level: simulated.
AI-generated (Claude) for skink52.
"""
import argparse, importlib.util, json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
spec = importlib.util.spec_from_file_location('tw_check_play', os.path.join(HERE, 'check_play.py'))
TP = importlib.util.module_from_spec(spec); sys.modules['tw_check_play'] = TP; spec.loader.exec_module(TP)
import numpy as np      # noqa: E402
import look_lib as LL      # noqa: E402
CP = TP.CP
SKIP = ('/fx/', '/players/', 'plane_', '/ladder/', 'tl_lantern', 'tl_gong', 'sign_', 'tunnel_set', 'hangar', 'shelter', 'revet_', 'firestep',
        '_dyn', 'tl_periscope', 'stretcher', 'tree_shattered', 'stump', 'wreck_', 'tank_', 'ammo_niche',
        '/bare/')       # living trees and bushes (tools/bare_trees.py): the 90 samples fall on the crown, not the trunk, and a bush overhangs the slope it grows on; the stock ones they replace, at the same places, were never sampled either
COL = 5.0
HOLE = 56                # sandbag rows only (over_hole): the two over the mine's second entrance had 80 and 88, the next of 437 has 40
GENERATED = ('tw_gen', 'tw_screens', 'tw_life')     # vis groups of what our tools place (tools/patch_float.py seats these; the rest is skink52's)


def verts_of(model, cache={}):
    if model not in cache:
        vf = CP.vmdl_files(TP.A, model)
        cache[model] = np.unique(np.round(np.concatenate([CP.smd_tris(f, s).reshape(-1, 3) for f, s in vf[0][:1]]), 1), axis=0) if vf and vf[0] else None
    return cache[model]


def tops(T, x, y):
    """z of every triangle (N, 3, 3) at the point (nan where it misses)"""
    a, b, c = T[:, 0], T[:, 1], T[:, 2]
    d = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
    with np.errstate(divide='ignore', invalid='ignore'):
        u = ((b[:, 1] - c[:, 1]) * (x - c[:, 0]) + (c[:, 0] - b[:, 0]) * (y - c[:, 1])) / d
        v = ((c[:, 1] - a[:, 1]) * (x - c[:, 0]) + (a[:, 0] - c[:, 0]) * (y - c[:, 1])) / d
    w = 1 - u - v
    ok = (np.abs(d) > 1e-9) & (u >= -1e-4) & (v >= -1e-4) & (w >= -1e-4)
    return np.where(ok, u * a[:, 2] + v * b[:, 2] + w * c[:, 2], np.nan)


def closed_ends(map_path):
    """24 Dec 2026: the drawn earth of the two closed trench ends (tools/patch_block.py). It has no collision, so the scene leaves it out, but the bags, wire and knife rest there lie on it"""
    if HERE not in sys.path: sys.path.append(HERE)      # (patch_float.py loads this file and takes the folder off the path)
    import patch_start as PS
    m = PS.V.Map(map_path); R = []
    for n, _ in m.walk():
        if m.type(n) != b'CMapMesh' or (m.g(n, b'customVisGroup') or b'') != b'tw_mud': continue
        q = LL.mesh_tris(m, n)
        if q is None: continue
        c = q[0].mean(1); k = (np.abs(np.abs(c[:, 0]) - 1628) < 90) & (c[:, 1] > -1180) & (c[:, 1] < -990)
        if k.any(): R.append(q[0][k])
    return R


def load(map_path, stage):
    """the scene of a map (cached by check_play) and a 128-u grid over its triangles; water and clips carry nothing"""
    TP.A.model_roots = [os.path.abspath(stage)] + [r for r in TP.A.model_roots if os.path.normcase(r) != os.path.normcase(os.path.abspath(stage))]
    sc = CP.load_scene(map_path, TP.A)
    T, K, S = sc['tris'], sc['kinds'], sc['srcs']
    use = (K != CP.K_WATER) & (K != CP.K_CLIP)
    T, K, S = T[use], K[use], S[use]
    # trench life (patch_life.py, not solid so that nobody catches on it) can still carry a helmet or tins: its hulls count as support, for this check only
    L_ = [(i, h) for i, p in enumerate(sc['props']) if p.get('vg') == 'tw_life' for h in [LL.placed(p, hull=True)] if h is not None]
    L_ += [(10 ** 9, h) for h in closed_ends(map_path)]      # carries, but does not bury
    if L_:
        T = np.concatenate([T] + [h.astype(T.dtype) for _, h in L_]); K = np.concatenate([K, np.full(sum(len(h) for _, h in L_), CP.K_HULL, K.dtype)])
        S = np.concatenate([S] + [np.full(len(h), i, S.dtype) for i, h in L_])
    lo, hi = T.min(1), T.max(1)
    G = 128.0
    cell = {}
    for i0 in range(len(T)):
        if hi[i0, 0] - lo[i0, 0] > 2000: continue
        for gx in range(int(lo[i0, 0] // G), int(hi[i0, 0] // G) + 1):
            for gy in range(int(lo[i0, 1] // G), int(hi[i0, 1] // G) + 1): cell.setdefault((gx, gy), []).append(i0)
    return dict(sc=sc, T=T, K=K, S=S, lo=lo, hi=hi, cell=cell, G=G)


def candidates(ctx):
    """(index, prop) of every prop this check samples"""
    for pi, p in enumerate(ctx['sc']['props']):
        if p.get('vg') in ('tw_kit', 'tw_mine'): continue      # small things on the drawn mud banks, which are no support in this scene (they are not solid), and on the room's furniture: tools/check_kit.py measures them on the drawn triangles
        mdl = p['model']
        if not mdl.startswith('models/tw/') or any(k in mdl for k in SKIP): continue
        o = p['o']
        if o[2] < -230 or abs(o[0]) > 3800 or abs(o[1]) > 2300: continue       # galleries, lobby, airfields: not asked for
        if verts_of(mdl) is None: continue
        yield pi, p


def measure(ctx, pi, p, o, eps=2.0):
    """the prop p (index pi) with its origin at o: dict(state, least, median, hang, buried) or None (nothing under it)"""
    T, S, lo, hi, cell, G = ctx['T'], ctx['S'], ctx['lo'], ctx['hi'], ctx['cell'], ctx['G']
    V = verts_of(p['model'])
    W = (V * np.array(p['s'])) @ CP.rot_matrix(p['a']).T + np.array(o)
    kx = np.floor(W[:, 0] / COL).astype(int); ky = np.floor(W[:, 1] / COL).astype(int)
    cols = {}
    for q in range(len(W)):
        k = (kx[q], ky[q]); z = W[q, 2]
        c = cols.get(k)
        if c is None or z < c[2]: cols[k] = (W[q, 0], W[q, 1], z)
    C = np.array(list(cols.values()))
    zmin, zmax = W[:, 2].min(), W[:, 2].max()
    if len(C) > 90: C = C[np.linspace(0, len(C) - 1, 90).astype(int)]
    ids = sorted({i for gx in range(int(W[:, 0].min() // G), int(W[:, 0].max() // G) + 1) for gy in range(int(W[:, 1].min() // G), int(W[:, 1].max() // G) + 1)
                  for i in cell.get((gx, gy), ())})
    ids = np.array(ids, int)
    if not len(ids): return None
    ids = ids[(S[ids] != pi) & (lo[ids, 0] <= W[:, 0].max()) & (hi[ids, 0] >= W[:, 0].min()) & (lo[ids, 1] <= W[:, 1].max()) & (hi[ids, 1] >= W[:, 1].min())]
    TT, SS = T[ids], S[ids]
    gap, under = [], []
    for x, y, z in C:
        zs = tops(TT, x, y)
        world = zs[(SS < 0) & np.isfinite(zs)]
        s_ = zs[np.isfinite(zs) & (zs <= z + 7.0)]
        g_ = world[world <= zmax + 40.0]
        under.append((g_.max() if len(g_) else -1e9))
        gap.append(-7.0 if len(g_) and g_.max() > z + 7.0 else z - s_.max() if len(s_) else 99.0)      # under the ground: not hanging
    gap = np.array(gap); under = np.array(under)
    contact = C[:, 2] <= zmin + 4.0
    hang = float(np.mean(gap[contact] > eps + 1.5)) if contact.any() else 0.0
    bur = float(np.median(np.clip((under - zmin) / max(zmax - zmin, 1.0), 0, 1)))
    st = 'floating' if gap.min() > eps or hang > 0.6 else 'buried' if bur > 0.75 else ''
    return dict(state=st, least=round(float(gap.min()), 1), median=round(float(np.median(gap[contact])), 1) if contact.any() else 0.0,
                hang=round(hang, 2), buried=round(bur, 2), height=float(zmax - zmin))


def over_hole(ctx, pi, p):
    """28 Dec 2026: how long the stretch (u, in 8-u steps along the prop's long side) is under which nothing carries it over its whole width. A row of bags may stick out over the trench edge all
    along; over an opening it has nothing under either edge. The plank blockers of the mine mouths do not count as support: they go when the mine opens"""
    T, S, lo, hi = ctx['T'], ctx['S'], ctx['lo'], ctx['hi']
    if 'gone' not in ctx: ctx['gone'] = np.array([i for i, q in enumerate(ctx['sc']['props']) if 'mine_blocker' in q['model'] or 'revet_planks_broken_dyn' in q['model']] or [-10 ** 8])
    V = verts_of(p['model']); W = (V * np.array(p['s'])) @ CP.rot_matrix(p['a']).T + np.array(p['o']); ax = int(np.ptp(V[:, 1]) > np.ptp(V[:, 0])); u = V[:, ax] * p['s'][ax]; low = {}
    for q in range(len(W)):
        c = (int(W[q, 0] // COL), int(W[q, 1] // COL))
        if c not in low or W[q, 2] < W[low[c], 2]: low[c] = q
    zmin = W[:, 2].min(); ids = np.where((S != pi) & ~np.isin(S, ctx['gone']) & (lo[:, 0] <= W[:, 0].max()) & (hi[:, 0] >= W[:, 0].min()) & (lo[:, 1] <= W[:, 1].max()) & (hi[:, 1] >= W[:, 1].min()))[0]; best = {}
    for q in low.values():
        x, y, z = W[q]
        if z > zmin + 6: continue
        zs = tops(T[ids], x, y); ok = np.isfinite(zs); s_ = zs[ok & (zs <= z + 7)]; g_ = zs[ok & (S[ids] < 0)]
        k = int((u[q] - u.min()) // 8); best[k] = min(best.get(k, 999), 0 if len(g_) and g_.max() > z + 7 else z - s_.max() if len(s_) else 99)
    return 8 * sum(g > 6 for g in best.values())


def user_added():
    """15 Dec 2026: (model path, position) of every object skink52 added in Hammer (user_edits.json 'add'); they count as the user's
    own whatever vis group they carry (a copy of a generated prop keeps tw_gen)"""
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'user_edits.json')
    if not os.path.isfile(p): return []
    return [(e['keys'].get('model', ''), e['at']) for c in json.load(open(p, encoding='utf-8')).get('captures', []) for e in c['edits'] if e['op'] == 'add']


def is_user_added(ua, model, at, tol=2.0):
    m = model.replace('\\', '/').rsplit('/', 1)[-1]
    return any(um.rsplit('/', 1)[-1] in (m, m + '.vmdl') and math.dist(ua_at, at) <= tol for um, ua_at in ua)


def where_of(o):
    return 'pit' if any(math.hypot(abs(o[0]) - 3200, o[1] - my) < 520 for my in (-560, 560)) else 'trench' if abs(o[0]) > 1480 else 'nml'


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('map'); ap.add_argument('--stage', default=os.path.join(PROJ, 'out', 'addon')); ap.add_argument('--json', default=os.path.join(PROJ, 'out', 'final', 'float.json'))
    ap.add_argument('--all', action='store_true'); ap.add_argument('--eps', type=float, default=2.0)
    a = ap.parse_args(argv)
    ctx = load(a.map, a.stage)
    rows = []
    n = 0
    for pi, p in candidates(ctx):
        n += 1
        r = measure(ctx, pi, p, p['o'], a.eps)
        if r is None: continue
        if not r['state'] and 'sandbag' in p['model'] and p['o'][2] > -40 and r['hang'] > 0.25 and over_hole(ctx, pi, p) >= HOLE: r['state'] = 'over a hole'
        if r['state'] or a.all:
            o = p['o']
            rows.append(dict(state=r['state'], model=p['model'].rsplit('/', 1)[-1][:-5], at=[round(v, 1) for v in o], vg=p.get('vg') or '', least=r['least'],
                             median=r['median'], hang=r['hang'], buried=r['buried'], where=where_of(o)))
    ua = user_added()
    for r in rows:
        if r['vg'] in GENERATED and is_user_added(ua, r['model'], r['at']): r['vg'] = 'tw_user (user_edits add, vis group %s)' % r['vg']
    gen = [r for r in rows if r['state'] and r['vg'] in GENERATED]
    from collections import Counter
    c = Counter((r['where'], r['state'], r['model']) for r in gen)
    for k, v in sorted(c.items()): print('  %-7s %-11s %-26s %d' % (k + (v,)))
    us = [r for r in rows if r['state'] and r['vg'] not in GENERATED]
    if us: print("  the user's own (listed only): %s" % ', '.join('%s %s %s' % (r['state'], r['model'], r['at']) for r in us))
    os.makedirs(os.path.dirname(a.json), exist_ok=True)
    json.dump(rows, open(a.json, 'w'), indent=0)
    print('check_float: %d props sampled; %d floating, %d buried (generated)' % (n, sum(r['state'] == 'floating' for r in gen), sum(r['state'] == 'buried' for r in gen)))
    return 1 if gen else 0


if __name__ == '__main__':
    sys.exit(main())
