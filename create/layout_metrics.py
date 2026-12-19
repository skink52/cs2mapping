"""Layout topology metrics: loops, edge-disjoint routes, eccentricity, betweenness chokes, dead ends, free space and symmetry, for a
create/gen_layout plan (rooms and doors) or for a map's walk graph (create/check_play.py, cells grouped as in create/spread.py).

  python create/layout_metrics.py plan.json [--spawn t=ROOM --spawn ct=ROOM] [--site a=ROOM ...] [--json out.json] [--top 3]
  python create/layout_metrics.py map.vmap [--extent=x0,y0,x1,y1] [--group 8] [--axis-x X] [--axis-y Y] [--json out.json]
                                           [--model-root DIR ...] [--cache-dir DIR]

  import layout_metrics as LM
  LM.plan_metrics(plan_or_build_output, spawns={'t': 'tspawn', 'ct': 'ctspawn'}, sites={'a': 'site_a'})  -> dict
  LM.cell_metrics(ctx, starts=(t_nodes, ct_nodes), group=8)                                            -> dict

Read-only. Exit 0 = metrics written, 2 = the input could not be read. JSON is deterministic (sorted keys, rounded numbers).

Plan level (a plan for gen_layout.build, or build()'s output): rooms are nodes, doors are edges weighted centre -> door -> centre (u, 3D).
  loops        independent cycles, E - V + C (doors between the same two rooms count separately)
  routes       spawn -> site edge-disjoint path counts (Menger: max flow with unit door capacities, BFS augmenting paths)
  eccentricity per room (longest shortest path to a room it can reach, u) and their mean; diameter / radius
  betweenness  Brandes, weighted, undirected, normalised by (n-1)(n-2)/2; the top rooms (--top, betweenness > 0) are flagged choke
  dead ends    rooms with one door;   free space = room floor area / the rooms' bounding box area
  symmetry     % of 16-u room cells whose mirror is also a room cell, about the bbox's vertical (x) and horizontal (y) middle lines and,
               when both spawns are named, the spawn-to-spawn perpendicular bisector; max of them
Cell level (a .vmap): check_play's open walk graph, cells reached from either team's spawns, grouped 8 x 8 by floor layer (spread.groups_of);
  groups are nodes, joined where a walk edge crosses between them (weight: distance between group centroids).
  eccentricity / betweenness / chokes as above over the groups; symmetry over the walkable cells (2D, all floor layers projected);
  sketchbook   Sentient-Sketchbook-style counts on the group graph (their tiles are our 128-u groups; adapted): choke = a group with
               exactly 2 neighbouring groups, dead end = exactly 1.

Sources (definitions only; reimplemented, no code copied):
  de Donato, Lanzi & Loiacono, arXiv 2605.30570 (May 2026), 'Procedural Generation of First Person Shooter Maps using Map-Elites': loops,
    alternative paths, average eccentricity, free space (walkable / all tiles), x / y / maxSymmetry (bot duels in Project Arena, Unity); it
    defines no betweenness metric. Their code repository (github.com/SimoDedo/MAPElites_FPS_Maps) returned 404 on 19 and 20 Dec 2026.
  Pech, Hingston, Masek & Lam, 'Identifying Attributes for Characterizing Game Area Types in Virtual Terrain', DiGRA 2011
    (pcgworkshop.com/archive/pech2016identifying.pdf): graph-connectivity measures (degree, closeness, betweenness ...) and isovists as
    features for classifying area types, choke points among them, in 70 areas of Savage: The Battle for Newerth maps. Ranking rooms by
    betweenness alone and calling the top ones chokes is our simplification, not their classifier.
  Liapis, Yannakakis & Togelius, Sentient Sketchbook, FDG 2013: chokepoint (2 passable neighbours) and dead-end (1) tiles.
  Menger's theorem / Edmonds-Karp; Brandes 2001 (betweenness).

Verification: Simulated (topology of the plan / walk graph; not compared with real play). Unit tested on gen_layout fixtures
(tools/tests/test_layout_metrics.py, 20 Dec 2026). Not playtested: a "choke" here is a graph property, not a measured fight spot.
Written by Claude (AI); not hand-written.
"""
import argparse, collections, heapq, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path: sys.path.insert(0, HERE)

SYM_CELL = 16.0
SCALE = 100            # weights are kept as integer hundredths of a unit, so equal-length paths tie exactly (Brandes path counts)


def _r(v, n=2):
    return None if v is None else round(float(v), n)


# ---------------------------------------------------------------- graph algorithms (adjacency: {u: [(v, w_int, edge_id), ...]})

def make_graph(nodes, edges):
    """nodes: iterable of hashable ids; edges: [(u, v, weight_u)] undirected -> adjacency with integer weights and edge ids"""
    adj = {n: [] for n in sorted(nodes, key=str)}
    for k, (u, v, w) in enumerate(edges):
        wi = max(1, int(round(float(w) * SCALE)))
        adj[u].append((v, wi, k)); adj[v].append((u, wi, k))
    for n in adj: adj[n].sort(key=lambda e: (str(e[0]), e[1], e[2]))
    return adj


def components(adj):
    seen, comps = set(), []
    for s in adj:
        if s in seen: continue
        comp, q = [], collections.deque([s]); seen.add(s)
        while q:
            u = q.popleft(); comp.append(u)
            for v, _, _ in adj[u]:
                if v not in seen: seen.add(v); q.append(v)
        comps.append(comp)
    return comps


def loops(adj):
    """independent cycles E - V + C"""
    E = sum(len(a) for a in adj.values()) // 2
    return E - len(adj) + len(components(adj))


def dijkstra(adj, src):
    """-> (dist {node: int}, sigma {node: shortest path count}, preds {node: [..]}, order of settling)"""
    srcs = [src] if not isinstance(src, (list, tuple, set)) else sorted(src, key=str)
    dist, sigma, preds, order = {}, collections.defaultdict(int), collections.defaultdict(list), []
    heap = [(0, str(s), s) for s in srcs]
    for s in srcs: sigma[s] = 1
    best = {s: 0 for s in srcs}
    heapq.heapify(heap)
    while heap:
        d, _, u = heapq.heappop(heap)
        if u in dist: continue
        dist[u] = d; order.append(u)
        for v, w, _ in adj[u]:
            nd = d + w
            if v in dist: continue
            if v not in best or nd < best[v]:
                best[v] = nd; sigma[v] = sigma[u]; preds[v] = [u]; heapq.heappush(heap, (nd, str(v), v))
            elif nd == best[v]:
                sigma[v] += sigma[u]; preds[v].append(u)
    return dist, sigma, preds, order


def eccentricity(adj):
    """{node: longest shortest path (u) to a node it reaches}"""
    out = {}
    for s in adj:
        d = dijkstra(adj, s)[0]
        out[s] = max(d.values()) / SCALE
    return out


def betweenness(adj):
    """Brandes 2001 on a weighted undirected graph, normalised by (n-1)(n-2)/2 (0 when n < 3)"""
    cb = dict.fromkeys(adj, 0.0)
    for s in adj:
        dist, sigma, preds, order = dijkstra(adj, s)
        delta = dict.fromkeys(order, 0.0)
        for w in reversed(order):
            for v in preds[w]:
                delta[v] += sigma[v] / sigma[w] * (1.0 + delta[w])
            if w != s: cb[w] += delta[w]
    n = len(adj)
    norm = (n - 1) * (n - 2) if n > 2 else 0          # each pair is counted twice (from both ends): /2 * 2/((n-1)(n-2))
    return {k: (v / norm if norm else 0.0) for k, v in cb.items()}


def edge_disjoint_paths(adj, s, t):
    """Menger: the largest number of edge-disjoint s-t paths = max flow with capacity 1 per undirected edge (BFS augmenting paths)"""
    if s == t or s not in adj or t not in adj: return 0
    flow = collections.defaultdict(int)               # (u, v, eid) -> flow u -> v (antisymmetric)
    total = 0
    while True:
        prev = {s: None}; q = collections.deque([s])
        while q and t not in prev:
            u = q.popleft()
            for v, _, k in adj[u]:
                if v not in prev and flow[(u, v, k)] < 1:
                    prev[v] = (u, k); q.append(v)
        if t not in prev: return total
        v = t
        while prev[v] is not None:
            u, k = prev[v]; flow[(u, v, k)] += 1; flow[(v, u, k)] -= 1; v = u
        total += 1


def graph_metrics(adj, top=3):
    ecc = eccentricity(adj)
    bc = betweenness(adj)
    deg = {n: len(adj[n]) for n in adj}
    ranked = [n for n in sorted(adj, key=lambda n: (-round(bc[n], 9), str(n))) if bc[n] > 0][:top]
    ev = list(ecc.values())
    return {'nodes': len(adj), 'edges': sum(deg.values()) // 2, 'components': len(components(adj)), 'loops': loops(adj),
            'eccentricity': {str(n): _r(v, 1) for n, v in ecc.items()}, 'eccentricity_mean': _r(sum(ev) / len(ev) if ev else 0, 1),
            'diameter': _r(max(ev) if ev else 0, 1), 'radius': _r(min(ev) if ev else 0, 1),
            'betweenness': {str(n): _r(v, 4) for n, v in bc.items()}, 'choke': [str(n) for n in ranked],
            'dead_ends': [str(n) for n in adj if deg[n] == 1]}


# ---------------------------------------------------------------- symmetry

def mirror_symmetry(cells, cell, axes):
    """cells: set of (i, j) on a grid of `cell` u with origin (0, 0); axes: {name: ('x', a) | ('y', a) | ('line', (mx, my), (nx, ny))}
    -> {name: % of cells whose mirror (nearest cell) is in the set}, plus 'max'"""
    out = {}
    n = len(cells)
    for name, ax in axes.items():
        hit = 0
        for i, j in cells:
            x, y = (i + 0.5) * cell, (j + 0.5) * cell
            if ax[0] == 'x': x = 2 * ax[1] - x
            elif ax[0] == 'y': y = 2 * ax[1] - y
            else:
                (mx, my), (nx, ny) = ax[1], ax[2]
                d = (x - mx) * nx + (y - my) * ny; x, y = x - 2 * d * nx, y - 2 * d * ny
            if (int(math.floor(x / cell)), int(math.floor(y / cell))) in cells: hit += 1
        out[name] = _r(100.0 * hit / n if n else 0.0, 2)
    out['max'] = max(out.values()) if out else 0.0
    return out


def bisector(a, b):
    """the perpendicular bisector of a -> b as ('line', midpoint, unit normal), or None when a == b"""
    dx, dy = b[0] - a[0], b[1] - a[1]; L = math.hypot(dx, dy)
    if L < 1e-9: return None
    return ('line', ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), (dx / L, dy / L))


# ---------------------------------------------------------------- plan level

def _rooms_doors(plan):
    """rooms {name: {'box', 'centre'}} and doors [{'between', 'at'}] from a gen_layout plan or build() output (no geometry built)"""
    if plan.get('doors') and isinstance(plan['doors'][0], dict):
        rooms = {n: {'box': tuple(r['box']), 'centre': tuple(r['centre'])} for n, r in plan['rooms'].items()}
        return rooms, [{'between': list(d['between']), 'at': list(d['at'])} for d in plan['doors']]
    import gen_layout as GL
    rooms = {n: GL._room(n, s, plan) for n, s in plan['rooms'].items()}
    doors = []
    for spec in plan.get('doors', []):
        a, b = spec[0], spec[1]
        e = GL.shared_edge(rooms[a], rooms[b])
        if e is None: raise ValueError('door %s-%s: the rooms share no wall' % (a, b))
        axis, c, (lo, hi) = e; mid = (lo + hi) / 2; z = max(rooms[a]['z'], rooms[b]['z'])
        doors.append({'between': [a, b], 'at': [c, mid, z] if axis == 'x' else [mid, c, z]})
    return rooms, doors


def plan_metrics(plan, spawns=None, sites=None, top=3):
    rooms, doors = _rooms_doors(plan)
    def _names(v):       # only {name: room name}; gen_gameplay's 'spawns' ({2: [points]}) is not a room map and is ignored
        return v if isinstance(v, dict) and v and all(isinstance(k, str) and isinstance(r, str) for k, r in v.items()) else None
    spawns = dict(spawns or _names(plan.get('spawns')) or {k: k for k in ('t', 'ct') if k in rooms})
    sites = dict(sites or _names(plan.get('sites_rooms')) or {k: k for k in ('a', 'b') if k in rooms})
    for k, r in list(spawns.items()) + list(sites.items()):
        if r not in rooms: raise ValueError('%s: no room %r' % (k, r))
    edges = []
    for d in doors:
        a, b = d['between']; ca, cb, p = rooms[a]['centre'], rooms[b]['centre'], d['at']
        edges.append((a, b, math.dist(ca, p) + math.dist(p, cb)))
    adj = make_graph(rooms, edges)
    out = graph_metrics(adj, top)
    area = sum((r['box'][2] - r['box'][0]) * (r['box'][3] - r['box'][1]) for r in rooms.values())
    X0 = min(r['box'][0] for r in rooms.values()); Y0 = min(r['box'][1] for r in rooms.values())
    X1 = max(r['box'][2] for r in rooms.values()); Y1 = max(r['box'][3] for r in rooms.values())
    out['free_space'] = _r(area / max((X1 - X0) * (Y1 - Y0), 1e-9), 4)
    cells = set()
    for r in rooms.values():
        x0, y0, x1, y1 = r['box']
        for i in range(int(math.floor(x0 / SYM_CELL)), int(math.ceil(x1 / SYM_CELL))):
            for j in range(int(math.floor(y0 / SYM_CELL)), int(math.ceil(y1 / SYM_CELL))):
                if x0 <= (i + 0.5) * SYM_CELL <= x1 and y0 <= (j + 0.5) * SYM_CELL <= y1: cells.add((i, j))
    axes = {'x': ('x', (X0 + X1) / 2), 'y': ('y', (Y0 + Y1) / 2)}
    if 't' in spawns and 'ct' in spawns:
        bs = bisector(rooms[spawns['t']]['centre'], rooms[spawns['ct']]['centre'])
        if bs: axes['bisector'] = bs
    out['symmetry'] = mirror_symmetry(cells, SYM_CELL, axes)
    out['routes'] = {'%s-%s' % (tk, sk): edge_disjoint_paths(adj, tr, sr) for tk, tr in sorted(spawns.items()) for sk, sr in sorted(sites.items())}
    out['spawns'] = spawns; out['sites'] = sites
    out.update(level='simulated', input='plan', manual_check_required=True)
    return out


# ---------------------------------------------------------------- cell level

def cell_metrics(ctx, starts, group=8, top=3, axis_x=None, axis_y=None):
    """ctx: check_play.open_ctx; starts: (T node ids, CT node ids) -> group-graph topology, Sentient-Sketchbook counts, cell symmetry"""
    import numpy as np
    from scipy.sparse import csgraph
    import check_play as CP, spread as S
    W = ctx.weighted('open')
    allst = sorted(set(int(i) for i in starts[0]) | set(int(i) for i in starts[1]))
    if allst:
        d = csgraph.dijkstra(W, indices=allst, min_only=True)
        reached = np.nonzero(np.isfinite(d))[0]
    else:
        deg = np.asarray((W != 0).sum(1)).ravel() + np.asarray((W != 0).sum(0)).ravel()
        reached = np.nonzero(deg > 0)[0]
    gid = S.groups_of(ctx.G, reached, group) if len(reached) else np.zeros(0, np.int64)
    gof = dict(zip(reached.tolist(), gid.tolist()))
    P = np.array([CP.node_xyz(ctx.G, n) for n in reached.tolist()], float) if len(reached) else np.zeros((0, 3))
    ng = int(gid.max()) + 1 if len(gid) else 0
    cen = np.zeros((ng, 3)); cnt = np.zeros(ng)
    np.add.at(cen, gid, P); np.add.at(cnt, gid, 1)
    cen = cen / np.maximum(cnt, 1)[:, None]
    C = W.tocoo(); pairs = set()
    for a, b in zip(C.row.tolist(), C.col.tolist()):
        ga, gb = gof.get(a), gof.get(b)
        if ga is not None and gb is not None and ga != gb: pairs.add((min(ga, gb), max(ga, gb)))
    edges = [(a, b, float(np.linalg.norm(cen[a] - cen[b]))) for a, b in sorted(pairs)]
    adj = make_graph(range(ng), edges)
    out = graph_metrics(adj, top)
    out['group_xyz'] = {str(g): [_r(v, 1) for v in cen[g]] for g in range(ng)}
    nb = {g: len({v for v, _, _ in adj[g]}) for g in adj}
    out['sketchbook'] = {'choke_groups': sum(1 for v in nb.values() if v == 2), 'dead_end_groups': sum(1 for v in nb.values() if v == 1),
                         'note': 'Sentient-Sketchbook counts on 128-u groups (adapted: their tiles are our groups)'}
    cells = set()
    for n in reached.tolist():
        x, y = CP.cell_xy(n % CP.NC)
        cells.add((int(math.floor(x / CP.CELL)), int(math.floor(y / CP.CELL))))
    if cells:
        xs = [(i + 0.5) * CP.CELL for i, _ in cells]; ys = [(j + 0.5) * CP.CELL for _, j in cells]
        ax = (min(xs) + max(xs)) / 2 if axis_x is None else float(axis_x)
        ay = (min(ys) + max(ys)) / 2 if axis_y is None else float(axis_y)
        axes = {'x': ('x', ax), 'y': ('y', ay)}
        cs = []
        for team in (0, 1):
            pts = [CP.node_xyz(ctx.G, n) for n in starts[team]]
            cs.append((sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)) if pts else None)
        if cs[0] and cs[1]:
            bs = bisector(cs[0], cs[1])
            if bs: axes['bisector'] = bs
        out['symmetry'] = mirror_symmetry(cells, CP.CELL, axes)
        out['symmetry_axes'] = {k: ([_r(v[1], 1)] if v[0] != 'line' else [_r(c, 1) for c in v[1]] + [_r(c, 4) for c in v[2]]) for k, v in axes.items()}
    else:
        out['symmetry'] = {'max': 0.0}
    out['cells'] = len(cells); out['group'] = group
    out.update(level='simulated', input='walk graph', manual_check_required=True)
    return out


# ---------------------------------------------------------------- output

def to_json(res):
    return json.dumps(res, indent=1, sort_keys=True)


def summary(res):
    s = res.get('symmetry', {})
    txt = ('%d nodes, %d edges, %d loops, %d dead ends, choke %s, mean eccentricity %g u, max symmetry %g %%'
           % (res['nodes'], res['edges'], res['loops'], len(res['dead_ends']), ','.join(res['choke']) or '-', res['eccentricity_mean'], s.get('max', 0)))
    if 'routes' in res and res['routes']: txt += ', routes ' + ' '.join('%s=%d' % kv for kv in sorted(res['routes'].items()))
    if 'free_space' in res: txt += ', free space %g' % res['free_space']
    if 'sketchbook' in res: txt += ', sketchbook chokes %d / dead ends %d' % (res['sketchbook']['choke_groups'], res['sketchbook']['dead_end_groups'])
    return txt + ' (simulated topology, not playtested)'


def _kv(items):
    out = {}
    for s in items or []:
        k, _, v = s.partition('=')
        if not v: raise ValueError('expected NAME=ROOM, got %r' % s)
        out[k] = v
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description='layout topology metrics (read-only; simulated)')
    ap.add_argument('input', help='a gen_layout plan (.json) or a map (.vmap)')
    ap.add_argument('--spawn', action='append'); ap.add_argument('--site', action='append'); ap.add_argument('--top', type=int, default=3)
    ap.add_argument('--json'); ap.add_argument('--extent'); ap.add_argument('--group', type=int, default=8)
    ap.add_argument('--axis-x', type=float); ap.add_argument('--axis-y', type=float)
    ap.add_argument('--model-root', action='append', default=[]); ap.add_argument('--cache-dir'); ap.add_argument('--verbose', action='store_true')
    a = ap.parse_args(argv)
    try:
        if a.input.lower().endswith('.vmap'):
            import check_play as CP, spread as S
            A = S._Map(); A.model_roots = list(a.model_root); A.cache_dir = a.cache_dir
            if a.extent: A.extent = tuple(float(v) for v in a.extent.split(','))
            sc = CP.load_scene(a.input, A, a.verbose)
            if not a.extent:
                T_ = sc['tris'].reshape(-1, 3)
                if not len(T_): raise ValueError('no geometry')
                lo, hi = T_.min(0), T_.max(0); A.extent = (float(lo[0]), float(lo[1]), float(hi[0]), float(hi[1]))
            ctx = CP.open_ctx(a.input, A, a.verbose, sc=sc)
            res = cell_metrics(ctx, S.spawn_starts(ctx), a.group, a.top, a.axis_x, a.axis_y)
        else:
            with open(a.input, encoding='utf-8') as f: plan = json.load(f)
            res = plan_metrics(plan, _kv(a.spawn) or None, _kv(a.site) or None, a.top)
    except (OSError, ValueError, KeyError) as ex:
        print('cannot read %s: %s' % (a.input, ex), file=sys.stderr); return 2
    res['map'] = os.path.basename(a.input)
    if a.json:
        os.makedirs(os.path.dirname(os.path.abspath(a.json)), exist_ok=True)
        with open(a.json, 'w', encoding='utf-8', newline='\n') as f: f.write(to_json(res) + '\n')
    print('# %s: %s' % (res['map'], summary(res)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
