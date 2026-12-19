"""First contact: where T and CT first see each other if both teams run out of spawn at once, on check_play's walk graph.

  python create/spread.py <map.vmap> [--extent=x0,y0,x1,y1] [--json out.json] [--png out.png] [--speeds team|knife|T,CT]
                          [--group 8] [--audible [1100]] [--model-root DIR ...] [--no-cache]
                          [--territory [0.35]] [--sites] [--site NAME=x0,y0,x1,y1[,z0,z1] ...] [--targets t=12-15,ct=6-9,lead=5-8,gap=2]

  in a project's check_play adapter:   import spread
                                       def extra_checks(self, ctx): return [spread.extra_check('t', 'ct')]   (world labels)

  --territory [S]: per-team safe areas, area balance b_a, exploration balance b_e and the line of scrimmage (below); S = safety threshold.
  --sites / --site: per-site arrival and return times from each team's spawn centroid, asymmetry, CT lead, site gap, rotations, flagged
                    against --targets (func_bomb_target meshes named site_<x> or bomb_<x>, and/or boxes given with --site).
  import spread; spread.balance_warnings(res) -> ['area balance 0.71 < 0.8 ...', ...] for a generator's plan['balance'] list.

Read-only. Exit 0 = a contact was found, 1 = the teams never see each other, 2 = the map could not be read.

Method (reimplemented from the published method of cs2_meeting_points / cs2-nav by Jan-Eric Nitschke,
github.com/JanEricNitschke/cs2_meeting_points, MIT, and its write-up at janericnitschke.github.io/cs2_meeting_points; no code copied):
  1. arrival times: a multi-source Dijkstra from each team's spawn nodes over create/check_play.py's open walk graph (16-u cells, steps
     18 u, drops, ladders), cost = walking distance / the team's speed (create/movement.py: T 215, CT 225 u/s, or both at knife 250).
  2. both fronts merged by time: every (team, node) in order of arrival, ties to T.
  3. cells grouped about 8 x 8 (--group), each block split by floor layer (a new group where heights jump more than a standing jump).
  4. each group has two probe cells per team: the first cell the team reaches there and the cell nearest the group's middle. When a
     team reaches a probe it is tested with check_play's line of sight (eye 64.09 u over the floor to chest 40 u, both ways) against
     the probes the enemy has reached (a pair is skipped only when both groups are already spotted, as in cs2-nav). Each clear
     line is a first-contact pair {t_s, t_cell, ct_cell, dist} and both groups become spotted. Cells reached at the same time are one batch (both teams' probes tested before any group
     of the batch counts as spotted), so a mirrored layout gives mirrored contacts; within a batch T is listed first.
  5. spottedness spreads along paths: a cell whose previous step on its shortest path lies in a group spotted for its team marks its own
     group spotted too (a player who was seen and kept running).
  --audible R: a pair also counts when the two cells are within R u (straight line through walls; cs2-nav's footstep range is 1100).

Limits (say them when quoting a result): no boosts, no acceleration, no jumps or crouch-jumps (the walk graph only), no grenades, no
utility, no peeking; ladders cost their horizontal distance only; a group is one 128-u patch, so groups can see across thin walls and a
group is seen only through its two probe cells; the 2.5D height-grid line of sight takes the highest solid over each cell, so it
errs toward "blocked" under overhangs, lintels and bridges (and through doorways with a wall over them).

Territory (--territory; formulas from Cachia, Liapis & Yannakakis, 'Multi-Level Evolution of Shooter Levels', AIIDE 2015, where they are
geometric heuristics on the tile grid of generated Cube 2 deathmatch levels (that paper's bot runs measure fighting time and kill ratio,
not these); the safety normalisation is adapted for two teams' arrival times, not theirs):
  safety_i = (t_other - t_own) / (t_other + t_own) per cell (1 where only team i gets there); A_i = cells with safety_i > S (0.35);
  area balance b_a = 1 - 1/(W(W-1)) sum_{i!=j} |A_i - A_j| / max(A_i, A_j)   (W = 2 teams);
  exploration E_i = cells team i fills, in its own arrival order, until it reaches the enemy spawn / walkable cells; b_e as b_a over E_i;
  line of scrimmage = cells with |t_T - t_CT| < 1 s; its polyline joins the points where t_T - t_CT changes sign along walk edges.
Sites (--sites): timing targets are a rule of thumb, reported by alby13/CS2-Map-Generator-Kit AI_GUIDE.md (MIT; for 215 u/s, "starting
points" with no measurements): T 12-15 s, CT 6-9 s to a site, CT there 5-8 s first, a team's two sites within ~1-2 s.

Verification: Simulated (walk-graph model after cs2_meeting_points; not compared with real play). The code is Unit tested on synthetic
layouts (tools/tests/test_spread.py, 19 Dec 2026; territory and sites 20 Dec 2026). Docs: docs/creation/competitive-analysis.md. Written by Claude (AI); not hand-written.
"""
import argparse, json, math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path: sys.path.insert(0, HERE)
import movement as MV
import check_play as CP

T, CT = 0, 1
LOS_SKIP = 8.0                 # u at each end of a sight line left untested (half a cell: the cell a player stands in)
TEAMS = ('t', 'ct')


def team_speeds(spec='team'):
    """'team' -> T 215, CT 225; 'knife' -> 250 both; 'a,b' -> T a, CT b"""
    if spec in (None, 'team'): return (MV.TEAM_SPEED['t'], MV.TEAM_SPEED['ct'])
    if spec == 'knife': return (MV.RUN, MV.RUN)
    if isinstance(spec, (tuple, list)): return (float(spec[0]), float(spec[1]))
    a, b = str(spec).split(','); return (float(a), float(b))


def _r(v, n=2):
    return None if v is None else round(float(v), n)


def groups_of(G, ids, size=8):
    """group index per node id (sorted ids): size x size cell blocks, each split where its floor heights jump more than JUMP_HEIGHT"""
    ids = np.asarray(ids, np.int64)
    k, c = ids // CP.NC, ids % CP.NC
    bi, bj = (c // CP.NY) // size, (c % CP.NY) // size
    z = _z(G, ids)
    order = np.lexsort((ids, z, bj, bi))
    gid = np.zeros(len(ids), np.int64)
    g = -1; last = None
    for o in order.tolist():
        key = (int(bi[o]), int(bj[o]))
        if last is None or key != last[0] or z[o] - last[1] > MV.JUMP_HEIGHT: g += 1
        last = (key, float(z[o])); gid[o] = g
    return gid


def _z(G, ids):
    ids = np.asarray(ids, np.int64)
    return G.Z[ids // CP.NC, ids % CP.NC]


def xyz(G, n):
    x, y, z = CP.node_xyz(G, n)
    return [_r(x, 1), _r(y, 1), _r(z, 1)]


def simulate(ctx, starts, speeds=(215.0, 225.0), group=8, audible=None, state='open', eye=MV.EYE, chest=MV.CHEST):
    """starts: (T node ids, CT node ids). -> {arrival_t, arrival_ct, contacts, groups, ...} (plain data, deterministic)"""
    from scipy.sparse import csgraph
    G = ctx.G
    W = ctx.weighted(state)
    dist, pred = [], []
    for team in (T, CT):
        st = sorted(set(int(i) for i in starts[team]))
        if not st:
            dist.append(np.full(W.shape[0], np.inf)); pred.append(np.full(W.shape[0], -9999)); continue
        d, p, _ = csgraph.dijkstra(W, indices=st, min_only=True, return_predecessors=True)
        dist.append(d); pred.append(p)
    times = [dist[t] / speeds[t] for t in (T, CT)]
    reached = np.nonzero(np.isfinite(times[T]) | np.isfinite(times[CT]))[0]
    gid_of = {}
    if len(reached):
        gid = groups_of(G, reached, group)
        gid_of = dict(zip(reached.tolist(), gid.tolist()))
    ngroups = (max(gid_of.values()) + 1) if gid_of else 0
    # ---- the cell nearest each group's middle, per team (among the cells that team reaches): the group's second probe
    centre = [dict(), dict()]
    if len(reached):
        P_ = np.array([CP.node_xyz(G, n) for n in reached.tolist()], float)
        for team in (T, CT):
            ok = np.isfinite(times[team][reached])
            by_g = {}
            for q in np.nonzero(ok)[0].tolist(): by_g.setdefault(int(gid[q]), []).append(q)
            for g_, qs in by_g.items():
                m = P_[qs, :2].mean(0); d2 = ((P_[qs, :2] - m) ** 2).sum(1)
                best = min(range(len(qs)), key=lambda k: (round(float(d2[k]), 3), int(reached[qs[k]])))
                centre[team][g_] = int(reached[qs[best]])
    # ---- both fronts merged by time (ties to T, then by node id); cells reached at the same time are one batch
    ev = []
    for team in (T, CT):
        ids = reached[np.isfinite(times[team][reached])]
        ev.append(np.stack([np.round(times[team][ids], 6), np.full(len(ids), team), ids.astype(float)], 1) if len(ids) else np.zeros((0, 3)))
    ev = np.concatenate(ev) if ev else np.zeros((0, 3))
    ev = ev[np.lexsort((ev[:, 2], ev[:, 1], ev[:, 0]))] if len(ev) else ev
    first = [dict(), dict()]               # team -> {group: (node, time)}: the team's first cell in the group
    probes = [dict(), dict()]              # team -> {group: [node, ...]}: its first cell and its middle cell, once reached
    spotted = [np.zeros(ngroups, bool), np.zeros(ngroups, bool)]
    pos = {}
    contacts = []
    def p3(n):
        if n not in pos: pos[n] = np.array(CP.node_xyz(G, n), float)
        return pos[n]
    rows = ev.tolist(); i = 0
    while i < len(rows):
        j = i
        while j < len(rows) and rows[j][0] == rows[i][0]: j += 1
        tm = rows[i][0]; new = []
        for _, team, n in rows[i:j]:
            team, n = int(team), int(n)
            g = gid_of[n]
            pr = int(pred[team][n])
            if pr >= 0 and pr in gid_of and spotted[team][gid_of[pr]]: spotted[team][g] = True
            if g not in first[team]:
                first[team][g] = (n, tm); probes[team][g] = [n]; new.append((team, g, n))
            elif n == centre[team].get(g) and n not in probes[team][g]:
                probes[team][g].append(n); new.append((team, g, n))
        before = [spotted[T].copy(), spotted[CT].copy()]
        tested = set()
        for team, g, n in new:
            enemy = 1 - team
            mine = before[team][g]           # cs2-nav's rule: skip a pair only when both groups are already spotted
            cand = [(eg, en) for eg in sorted(probes[enemy]) if not (mine and before[enemy][eg]) for en in probes[enemy][eg]
                    if ((n, en) if team == T else (en, n)) not in tested]
            if not cand: continue
            for _, en in cand: tested.add((n, en) if team == T else (en, n))
            me = p3(n); other = np.array([p3(en) for _, en in cand])
            a_eye = np.repeat((me + [0, 0, eye])[None], len(cand), 0); a_chest = np.repeat((me + [0, 0, chest])[None], len(cand), 0)
            see = CP.los(ctx, a_eye, other + [0, 0, chest], skip=LOS_SKIP) | CP.los(ctx, other + [0, 0, eye], a_chest, skip=LOS_SKIP)
            dd = np.linalg.norm(other - me, axis=1)
            heard = (dd <= audible) if audible else np.zeros(len(cand), bool)
            for q in np.nonzero(see | heard)[0].tolist():
                eg, en = cand[q]
                tn, cn = (n, en) if team == T else (en, n)
                contacts.append({'t_s': _r(tm), 'by': TEAMS[team], 'kind': 'sight' if see[q] else 'sound', 't_cell': xyz(G, tn), 'ct_cell': xyz(G, cn),
                                 'dist': _r(dd[q], 1), 't_arrival_s': _r(times[T][tn]), 'ct_arrival_s': _r(times[CT][cn])})
                spotted[enemy][eg] = True; spotted[team][g] = True
        i = j
    def field(team):
        return [xyz(G, n) + [_r(t)] for g, (n, t) in sorted(first[team].items(), key=lambda kv: (kv[1][1], kv[1][0]))]
    return {'level': 'simulated', 'manual_check_required': True,
            'model': 'walk-graph model after cs2_meeting_points; not compared with real play',
            'speeds': {'t': speeds[T], 'ct': speeds[CT]}, 'cell': CP.CELL, 'group': group, 'audible': audible, 'eye': _r(eye), 'chest': _r(chest),
            'starts': {'t': len(starts[T]), 'ct': len(starts[CT])}, 'groups': ngroups,
            'reached_cells': {'t': int(np.isfinite(times[T]).sum()), 'ct': int(np.isfinite(times[CT]).sum())},
            'arrival_t': field(T), 'arrival_ct': field(CT), 'contacts': contacts,
            '_times': times}


def to_json(res):
    return json.dumps({k: v for k, v in res.items() if not k.startswith('_')}, indent=1)


def picture(ctx, res, dst, box=None):
    """the arrival field (T orange, CT blue: whoever gets there first, darker = later) and the contact lines (the first contact bright red,
    later ones dark red), drawn through check_play.render"""
    G = ctx.G
    tt, tc = res['_times']
    K = G.K
    first = np.minimum(tt, tc)
    rgb = np.zeros((CP.NX, CP.NY, 3)); mask = np.zeros((CP.NX, CP.NY), bool)
    fin = first[np.isfinite(first)]
    tmax = float(fin.max()) if len(fin) else 1.0
    for k in range(K - 1, -1, -1):                      # the top layer last, so it wins
        sl = slice(k * CP.NC, (k + 1) * CP.NC)
        a, b = tt[sl], tc[sl]
        m = np.isfinite(a) | np.isfinite(b)
        if not m.any(): continue
        shade = 1.0 - 0.6 * np.clip(np.minimum(a, b) / max(tmax, 1e-6), 0, 1)
        col = np.where((a <= b)[:, None], np.array([255, 150, 40]), np.array([60, 140, 255])) * shade[:, None]
        m2 = m.reshape(CP.NX, CP.NY)
        rgb[m2] = col.reshape(CP.NX, CP.NY, 3)[m2]; mask |= m2
    t0 = res['contacts'][0]['t_s'] if res['contacts'] else None
    lines = [((c['t_cell'][0], c['t_cell'][1]), (c['ct_cell'][0], c['ct_cell'][1]), (255, 30, 30) if c['t_s'] == t0 else (140, 30, 30))
             for c in reversed(res['contacts'])]                       # the first contacts bright red and on top, later ones dark red
    for pl in (res.get('territory') or {}).get('scrimmage', {}).get('polylines', []):     # the line of scrimmage, yellow
        if len(pl) == 1: pl = [(pl[0][0] - 8, pl[0][1]), (pl[0][0] + 8, pl[0][1])]
        lines += [(pl[k], pl[k + 1], (255, 230, 0)) for k in range(len(pl) - 1)]
    for st in (res.get('sites') or {}).get('sites', {}).values():                           # site boxes, white
        x0, y0, x1, y1 = st['box'][:4]
        lines += [((x0, y0), (x1, y0), (255, 255, 255)), ((x1, y0), (x1, y1), (255, 255, 255)),
                  ((x1, y1), (x0, y1), (255, 255, 255)), ((x0, y1), (x0, y0), (255, 255, 255))]
    CP.render(ctx, dst, box, field=(rgb, mask), lines=lines)
    return dst


# ---------------------------------------------------------------- territory, line of scrimmage, sites (simulated)

def _balance(vals):
    """1 - 1/(W(W-1)) sum_{i != j} |A_i - A_j| / max(A_i, A_j)   (Cachia, Liapis & Yannakakis; a pair of zeros counts as balanced)"""
    W = len(vals); s = 0.0
    for i in range(W):
        for j in range(W):
            if i != j and max(vals[i], vals[j]) > 0: s += abs(vals[i] - vals[j]) / max(vals[i], vals[j])
    return 1.0 - s / (W * (W - 1)) if W > 1 else 1.0


def territory(G, tT, tCT, safety=0.35, starts=None, W=None, group=8, scrimmage_s=1.0):
    """per-team safe areas, area balance b_a, exploration balance b_e and the line of scrimmage from the two arrival-time fields
    (seconds per node; inf = never). starts: (T nodes, CT nodes) for exploration; W: the weighted walk graph for the scrimmage polyline."""
    tT = np.asarray(tT, float); tCT = np.asarray(tCT, float)
    ft, fc = np.isfinite(tT), np.isfinite(tCT)
    walk = ft | fc
    nw = int(walk.sum())
    out = {'level': 'simulated', 'safety_threshold': safety, 'scrimmage_s': scrimmage_s, 'walkable_cells': nw,
           'source': 'Cachia, Liapis & Yannakakis, Multi-Level Evolution of Shooter Levels (AIIDE 2015; tile-grid heuristics on Cube 2 levels); safety normalisation adapted'}
    areas = []
    for own, oth, fo, fx in ((tT, tCT, ft, fc), (tCT, tT, fc, ft)):
        sf = np.full(len(own), -np.inf)
        both = fo & fx
        den = own[both] + oth[both]
        sf[both] = np.where(den > 0, (oth[both] - own[both]) / np.where(den > 0, den, 1), 0.0)
        sf[fo & ~fx] = 1.0
        areas.append(int((sf > safety).sum()))
    out['area_cells'] = {'t': areas[0], 'ct': areas[1]}
    out['area_u2'] = {'t': _r(areas[0] * CP.CELL ** 2, 0), 'ct': _r(areas[1] * CP.CELL ** 2, 0)}
    out['area_balance'] = _r(_balance(areas), 6)
    if starts is not None:
        ex = []
        for own, enemy in ((tT, starts[CT]), (tCT, starts[T])):
            te = [own[int(n)] for n in enemy if np.isfinite(own[int(n)])]
            ex.append(float((own[walk] <= min(te)).sum()) / nw if te and nw else 0.0)
        out['exploration'] = {'t': _r(ex[0], 4), 'ct': _r(ex[1], 4)}
        out['exploration_balance'] = _r(_balance(ex), 6)
    band = np.nonzero(ft & fc & (np.abs(tT - tCT) < scrimmage_s))[0]
    sc = {'cells': int(len(band))}
    if len(band):
        P = np.array([CP.node_xyz(G, n) for n in band.tolist()], float)
        sc['mean_xy'] = [_r(P[:, 0].mean(), 1), _r(P[:, 1].mean(), 1)]
    sc['polylines'] = scrimmage_lines(G, tT, tCT, W, group) if W is not None else []
    out['scrimmage'] = sc
    return out


def scrimmage_lines(G, tT, tCT, W, group=8):
    """points where t_T - t_CT changes sign along a walk edge (interpolated), averaged per spread group, chained nearest-first into
    polylines (a gap over 1.5 groups starts a new one)"""
    C = W.tocoo(); a, b = C.row, C.col
    d = tT - tCT
    ok = np.isfinite(d[a]) & np.isfinite(d[b]) & (d[a] < 0) & (d[b] >= 0)
    a, b = a[ok], b[ok]
    if not len(a): return []
    Pa = np.array([CP.node_xyz(G, n) for n in a.tolist()], float); Pb = np.array([CP.node_xyz(G, n) for n in b.tolist()], float)
    f = (-d[a] / np.maximum(d[b] - d[a], 1e-12))[:, None]
    X = Pa + (Pb - Pa) * f
    gid = groups_of(G, a, group)
    pts = []
    for g in sorted(set(gid.tolist())):
        m = X[gid == g].mean(0); pts.append([_r(m[0], 1), _r(m[1], 1), _r(m[2], 1)])
    gap = 1.5 * group * CP.CELL
    left = sorted(pts); cen = np.mean(np.array(left)[:, :2], 0); lines = []
    while left:
        s0 = max(left, key=lambda p: (round(math.hypot(p[0] - cen[0], p[1] - cen[1]), 3), p))
        line = [s0]; left.remove(s0)
        while left:
            q = min(left, key=lambda p: (round(math.dist(p[:2], line[-1][:2]), 3), p))
            if math.dist(q[:2], line[-1][:2]) > gap: break
            line.append(q); left.remove(q)
        lines.append(line)
    return lines


DEFAULT_TARGETS = {'t': (12.0, 15.0), 'ct': (6.0, 9.0), 'lead': (5.0, 8.0), 'gap': 2.0}
TARGETS_NOTE = 'rule of thumb, reported by alby13/CS2-Map-Generator-Kit AI_GUIDE.md (MIT); no measurements'


def parse_targets(spec):
    """'t=12-15,ct=6-9,lead=5-8,gap=2' (any subset) -> targets dict"""
    out = dict(DEFAULT_TARGETS)
    for part in (spec or '').split(','):
        if not part.strip(): continue
        k, _, v = part.partition('=')
        k = k.strip()
        if k not in out: raise ValueError('target %r: one of %s' % (k, ', '.join(sorted(out))))
        out[k] = float(v) if k == 'gap' else tuple(float(x) for x in v.split('-'))
    return out


def norm_box(box):
    """[x0, y0, x1, y1], [x0, y0, x1, y1, z0, z1] or gen_gameplay's [[x0, y0, z0], [x1, y1, z1]] -> (x0, y0, x1, y1, z0|None, z1|None)"""
    if len(box) == 2 and hasattr(box[0], '__len__'):
        (x0, y0, z0), (x1, y1, z1) = box
        return (float(min(x0, x1)), float(min(y0, y1)), float(max(x0, x1)), float(max(y0, y1)), float(min(z0, z1)), float(max(z0, z1)))
    if len(box) == 6 and box[4] is None: box = box[:4]
    v = [float(x) for x in box]
    if len(v) == 4: return (min(v[0], v[2]), min(v[1], v[3]), max(v[0], v[2]), max(v[1], v[3]), None, None)
    if len(v) == 6: return (min(v[0], v[2]), min(v[1], v[3]), max(v[0], v[2]), max(v[1], v[3]), min(v[4], v[5]), max(v[4], v[5]))
    raise ValueError('a site box is x0,y0,x1,y1 or x0,y0,x1,y1,z0,z1')


def bomb_sites(path):
    """{name: (x0, y0, x1, y1, z0, z1)} from the func_bomb_target meshes in a .vmap (targetname site_a / bomb_a -> 'a'; else the name)"""
    tools = os.path.join(os.path.dirname(HERE), 'tools')
    if tools not in sys.path: sys.path.append(tools)
    import vmapedit as V
    m = V.Map(path); par = m.parent_of(); out = {}
    for n, _ in m.walk():
        if m.type(n) != b'CMapMesh': continue
        p_ = par.get(n)
        if p_ is None or m.type(p_) != b'CMapEntity' or m.cls(p_) != 'func_bomb_target': continue
        md = m.g(n, b'meshData'); pos = None
        if md is None or md < 0: continue
        for st_ in m.g(m.g(md, b'vertexData'), b'streams') or []:
            if m.E[st_]['name'].startswith(b'position'): pos = m.g(st_, b'data')
        if not pos: continue
        o = m.g(n, b'origin', [0, 0, 0]); a = m.g(n, b'angles', [0, 0, 0]); s = m.g(n, b'scales', [1, 1, 1])
        P = np.array(pos, float) * np.array(s, float)
        if any(a): P = P @ CP.rot_matrix(a).T
        P = P + np.array(o, float)
        nm = m.name(p_) or 'site'
        for pre in ('site_', 'bomb_', 'bombsite_'):
            if nm.lower().startswith(pre): nm = nm[len(pre):]; break
        lo, hi = P.min(0), P.max(0)
        if nm in out:
            q = out[nm]; lo = np.minimum(lo, [q[0], q[1], q[4]]); hi = np.maximum(hi, [q[2], q[3], q[5]])
        out[nm] = (float(lo[0]), float(lo[1]), float(hi[0]), float(hi[1]), float(lo[2]), float(hi[2]))
    return out


def site_nodes(ctx, box):
    x0, y0, x1, y1, z0, z1 = norm_box(box)
    G = ctx.G
    ids = np.nonzero(np.diff(ctx.weighted('open').indptr) > 0)[0]         # walk-graph nodes with a way out
    k, c = ids // CP.NC, ids % CP.NC
    x = CP.X0 + (c // CP.NY + 0.5) * CP.CELL; y = CP.Y0 + (c % CP.NY + 0.5) * CP.CELL; z = G.Z[k, c]
    m = (x >= x0) & (x <= x1) & (y >= y0) & (y <= y1)
    if z0 is not None: m &= (z >= z0 - 24) & (z <= z1)
    return sorted(ids[m].tolist())


def centroid_node(ctx, nodes):
    """the start node nearest the team's start-node centroid (ties: lowest id)"""
    P = np.array([CP.node_xyz(ctx.G, n) for n in nodes], float)
    c = P.mean(0); d = np.round(((P - c) ** 2).sum(1), 3)
    return int(sorted(zip(d.tolist(), nodes))[0][1])


def sites(ctx, starts, boxes, speeds=(215.0, 225.0), targets=None, one_way=1.5):
    """per site: each team's walk time from its spawn centroid, the time back, asymmetry (back / there; > one_way = one-way entry),
    CT lead (T time - CT time); per team the gap between its fastest and slowest site; rotations between sites; flags against targets"""
    from scipy.sparse import csgraph
    targets = dict(DEFAULT_TARGETS, **(targets or {}))
    W = ctx.weighted('open')
    cen = [centroid_node(ctx, sorted(set(int(i) for i in starts[t]))) if starts[t] else None for t in (T, CT)]
    fwd = [csgraph.dijkstra(W, indices=[c], min_only=True) if c is not None else None for c in cen]
    names = sorted(boxes); out = {}; flags = []; back = {}
    for nm in names:
        ids = site_nodes(ctx, boxes[nm])
        st = {'box': [_r(v, 1) for v in norm_box(boxes[nm]) if v is not None], 'cells': len(ids)}
        if not ids:
            st['note'] = 'no walkable cell in the box'; out[nm] = st; flags.append('%s: no walkable cell in the site box' % nm); continue
        back[nm] = csgraph.dijkstra(W, indices=ids, min_only=True)
        for team, tk in ((T, 't'), (CT, 'ct')):
            if cen[team] is None: continue
            f = float(np.min(fwd[team][ids])); r = float(back[nm][cen[team]])
            ts, rs = f / speeds[team], r / speeds[team]
            ratio = (rs / ts) if (np.isfinite(ts) and np.isfinite(rs) and ts > 0) else None
            ow = (not np.isfinite(rs) and np.isfinite(ts)) or (ratio is not None and ratio > one_way)
            st[tk] = {'there_s': _r(ts) if np.isfinite(ts) else None, 'back_s': _r(rs) if np.isfinite(rs) else None,
                      'asymmetry': _r(ratio, 3), 'one_way_entry': bool(ow)}
            if ow: flags.append('%s: one-way entry for %s (back %s s / there %s s)' % (nm, tk.upper(), st[tk]['back_s'], st[tk]['there_s']))
            lo, hi = targets[tk]
            if np.isfinite(ts) and not (lo <= ts <= hi): flags.append('%s: %s %.2f s outside %g-%g s' % (nm, tk.upper(), ts, lo, hi))
            if not np.isfinite(ts): flags.append('%s: %s never gets there' % (nm, tk.upper()))
        if 't' in st and 'ct' in st and st['t']['there_s'] is not None and st['ct']['there_s'] is not None:
            st['ct_lead_s'] = _r(st['t']['there_s'] - st['ct']['there_s'])
            lo, hi = targets['lead']
            if not (lo <= st['ct_lead_s'] <= hi): flags.append('%s: CT lead %.2f s outside %g-%g s' % (nm, st['ct_lead_s'], lo, hi))
        out[nm] = st
    gap = {}
    for tk in ('t', 'ct'):
        ts = [out[n][tk]['there_s'] for n in names if tk in out[n] and out[n][tk]['there_s'] is not None]
        if len(ts) > 1:
            gap[tk] = _r(max(ts) - min(ts))
            if gap[tk] > targets['gap']: flags.append('%s: sites %.2f s apart (> %g s)' % (tk.upper(), gap[tk], targets['gap']))
    rot = []
    for a in names:
        for b in names:
            if a == b or a not in back or b not in back: continue
            d = float(np.min(back[a][site_nodes(ctx, boxes[b])]))
            rot.append({'from': a, 'to': b, 'dist': _r(d, 1) if np.isfinite(d) else None,
                        't_s': _r(d / speeds[T]) if np.isfinite(d) else None, 'ct_s': _r(d / speeds[CT]) if np.isfinite(d) else None})
    return {'level': 'simulated', 'from': 'spawn centroid (the start cell nearest the mean of each team\'s start cells)',
            'speeds': {'t': speeds[T], 'ct': speeds[CT]}, 'one_way_ratio': one_way, 'sites': out, 'site_gap_s': gap, 'rotations': rot,
            'targets': {k: (list(v) if isinstance(v, tuple) else v) for k, v in sorted(targets.items())}, 'targets_note': TARGETS_NOTE,
            'evidence': 'Xenopoulos et al. arXiv 2011.01324 (reported: per-team site graph distance carries win-probability signal in CS:GO; no targets)',
            'flags': flags}


def balance_warnings(res, min_area_balance=0.8, min_exploration_balance=0.8):
    """warning strings from a simulate() result with territory / sites blocks, for a generator's plan['balance'] list (simulated)"""
    out = []
    tr = res.get('territory') or {}
    if tr.get('area_balance') is not None and tr['area_balance'] < min_area_balance:
        out.append('area balance %.2f < %.2f (T %d / CT %d safe cells; simulated)' % (tr['area_balance'], min_area_balance,
                                                                                   tr['area_cells']['t'], tr['area_cells']['ct']))
    if tr.get('exploration_balance') is not None and tr['exploration_balance'] < min_exploration_balance:
        out.append('exploration balance %.2f < %.2f (simulated)' % (tr['exploration_balance'], min_exploration_balance))
    out += ['%s (simulated; %s)' % (f, TARGETS_NOTE) for f in (res.get('sites') or {}).get('flags', [])]
    return out


def summary_extra(res):
    """one line each for the territory and sites blocks (empty when neither was asked for)"""
    out = []
    tr = res.get('territory')
    if tr:
        sc = tr['scrimmage']
        out.append('territory: area balance %g (T %d / CT %d safe cells), exploration balance %s, scrimmage %d cells%s (simulated)'
                   % (tr['area_balance'], tr['area_cells']['t'], tr['area_cells']['ct'], tr.get('exploration_balance'), sc['cells'],
                      ' around (%g, %g)' % tuple(sc['mean_xy']) if 'mean_xy' in sc else ''))
    st = res.get('sites')
    if st:
        for nm, v in sorted(st['sites'].items()):
            if 't' not in v and 'ct' not in v: continue
            out.append('site %s: T %s s (back %s), CT %s s (back %s), CT lead %s s' % (nm, v.get('t', {}).get('there_s'), v.get('t', {}).get('back_s'),
                       v.get('ct', {}).get('there_s'), v.get('ct', {}).get('back_s'), v.get('ct_lead_s')))
        out += ['flag: ' + f for f in st['flags']]
    return out


def summary(res):
    c = res['contacts']
    if not c: return 'no contact (T and CT never see each other on the walk graph)'
    f = c[0]
    return ('first contact %.2f s: T at (%g, %g, %g), CT at (%g, %g, %g), %.0f u apart; %d contact pairs, %d groups (simulated, not compared with real play)'
            % (f['t_s'], *f['t_cell'], *f['ct_cell'], f['dist'], len(c), res['groups']))


def extra_check(world_t='t', world_ct='ct', speeds='team', group=8, audible=None, png=None, cid='S', title='first contact'):
    """an Adapter.extra_checks entry: (id, title, fn(ctx)) on the worlds' start nodes (Adapter.worlds labels)"""
    def fn(ctx):
        st = (ctx.home.get(world_t, []), ctx.home.get(world_ct, []))
        res = simulate(ctx, st, team_speeds(speeds), group, audible)
        if png: picture(ctx, res, png)
        lines = ['%.2f s %s: T %s - CT %s (%.0f u)' % (c['t_s'], c['kind'], c['t_cell'], c['ct_cell'], c['dist']) for c in res['contacts']]
        return dict(result={k: v for k, v in res.items() if not k.startswith('_') and not k.startswith('arrival')}, summary=summary(res), lines=lines)
    return (cid, title, fn)


class _Map(CP.Adapter):
    name = 'spread'


def spawn_starts(ctx):
    out = ([], [])
    for e in ctx.ents:
        team = T if e['cls'] == 'info_player_terrorist' else CT if e['cls'] == 'info_player_counterterrorist' else None
        if team is None: continue
        out[team].extend(ctx.nodes(*e['o']))
    return tuple(sorted(set(o)) for o in out)


def main(argv=None):
    ap = argparse.ArgumentParser(description='where T and CT first see each other (read-only; simulated)')
    ap.add_argument('vmap'); ap.add_argument('--extent'); ap.add_argument('--json'); ap.add_argument('--png')
    ap.add_argument('--speeds', default='team'); ap.add_argument('--group', type=int, default=8)
    ap.add_argument('--audible', type=float, nargs='?', const=MV.FOOTSTEP_RANGE, default=None)
    ap.add_argument('--model-root', action='append', default=[]); ap.add_argument('--cache-dir'); ap.add_argument('--verbose', action='store_true')
    ap.add_argument('--territory', type=float, nargs='?', const=0.35, default=None, help='safe areas, balance, line of scrimmage (threshold)')
    ap.add_argument('--sites', action='store_true', help='site timings from the func_bomb_target meshes')
    ap.add_argument('--site', action='append', default=[], help='NAME=x0,y0,x1,y1[,z0,z1] (implies --sites)')
    ap.add_argument('--targets', help='t=12-15,ct=6-9,lead=5-8,gap=2 (rule of thumb defaults)')
    a = ap.parse_args(argv)
    A = _Map(); A.model_roots = list(a.model_root); A.cache_dir = a.cache_dir
    try:
        if a.extent: A.extent = tuple(float(v) for v in a.extent.split(','))
        sc = CP.load_scene(a.vmap, A, a.verbose)
        if not a.extent:
            T_ = sc['tris'].reshape(-1, 3)
            if not len(T_): raise ValueError('no geometry')
            lo, hi = T_.min(0), T_.max(0)
            A.extent = (float(lo[0]), float(lo[1]), float(hi[0]), float(hi[1]))
        ctx = CP.open_ctx(a.vmap, A, a.verbose, sc=sc)
    except (OSError, ValueError) as ex:
        print('cannot read %s: %s' % (a.vmap, ex), file=sys.stderr); return 2
    st = spawn_starts(ctx)
    sp = team_speeds(a.speeds)
    res = simulate(ctx, st, sp, a.group, a.audible)
    res['map'] = os.path.basename(a.vmap)
    if a.territory is not None:
        res['territory'] = territory(ctx.G, *res['_times'], safety=a.territory, starts=st, W=ctx.weighted('open'), group=a.group)
    if a.sites or a.site:
        try:
            boxes = bomb_sites(a.vmap) if a.sites else {}
            for spec in a.site:
                nm, _, v = spec.partition('=')
                boxes[nm] = norm_box([float(x) for x in v.split(',')])
            res['sites'] = sites(ctx, st, boxes, sp, parse_targets(a.targets))
        except ValueError as ex:
            print('bad --site / --targets: %s' % ex, file=sys.stderr); return 2
    if a.json:
        os.makedirs(os.path.dirname(os.path.abspath(a.json)), exist_ok=True)
        with open(a.json, 'w', encoding='utf-8', newline='\n') as f: f.write(to_json(res) + '\n')
    if a.png: picture(ctx, res, a.png)
    print('# %s: %d T / %d CT start cells; %s' % (res['map'], len(st[T]), len(st[CT]), summary(res)))
    for c in res['contacts'][:20]: print('  %.2f s %s by %s: T %s  CT %s  %.0f u' % (c['t_s'], c['kind'], c['by'], c['t_cell'], c['ct_cell'], c['dist']))
    for line in summary_extra(res): print('# ' + line)
    return 0 if res['contacts'] else 1


if __name__ == '__main__':
    sys.exit(main())
