"""First contact: where T and CT first see each other if both teams run out of spawn at once, on check_play's walk graph.

  python create/spread.py <map.vmap> [--extent=x0,y0,x1,y1] [--json out.json] [--png out.png] [--speeds team|knife|T,CT]
                          [--group 8] [--audible [1100]] [--model-root DIR ...] [--no-cache]

  in a project's check_play adapter:   import spread
                                       def extra_checks(self, ctx): return [spread.extra_check('t', 'ct')]   (world labels)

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

Verification: Simulated (walk-graph model after cs2_meeting_points; not compared with real play). The code is Unit tested on synthetic
layouts (tools/tests/test_spread.py, 19 Dec 2026). Docs: docs/creation/competitive-analysis.md. Written by Claude (AI); not hand-written.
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
    return round(float(v), n)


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
    CP.render(ctx, dst, box, field=(rgb, mask), lines=lines)
    return dst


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
    res = simulate(ctx, st, team_speeds(a.speeds), a.group, a.audible)
    res['map'] = os.path.basename(a.vmap)
    if a.json:
        os.makedirs(os.path.dirname(os.path.abspath(a.json)), exist_ok=True)
        with open(a.json, 'w', encoding='utf-8', newline='\n') as f: f.write(to_json(res) + '\n')
    if a.png: picture(ctx, res, a.png)
    print('# %s: %d T / %d CT start cells; %s' % (res['map'], len(st[T]), len(st[CT]), summary(res)))
    for c in res['contacts'][:20]: print('  %.2f s %s by %s: T %s  CT %s  %.0f u' % (c['t_s'], c['kind'], c['by'], c['t_cell'], c['ct_cell'], c['dist']))
    return 0 if res['contacts'] else 1


if __name__ == '__main__':
    sys.exit(main())
