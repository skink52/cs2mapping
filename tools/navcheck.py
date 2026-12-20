"""Check a compiled CS2 map's nav mesh: read the whole .nav (tools/navradar.py read_nav(full=True)) and report what bots will
have to walk on. It checks the compiled nav; bot behaviour is not In-game verified.

  python tools/navcheck.py <map.vpk|map.nav> [--vmap map.vmap] [--json] [--min-areas N] [--points name:x,y,z ...] [--lobby]

Reports
  version, generation parameters (NavGenVersion, cell sizes) and the hulls (radius, height, crouch, climb, slope, jump distances)
  areas, CrouchHeight areas (flag 0x10000), islands (connected groups, ladders included) with area count, m2 and bounding box
  drops      one-way links (a -> b with no b -> a), with the height lost
  traps      groups of areas that can be dropped into and have no way back out (a sink in the link graph, not the main island)
  jumps      two-way links that rise more than the hull's MaxClimb (up to MaxJumpUpDist): bots must jump them
  ladders    with no top area or no bottom area (0, or an id that is not in the nav)
  hiding spots: the old in-area ones, and from the custom-data block when it decodes (create/s2/kv3bin.py): per-area spots with
             their flags (InCover 1, GoodSniperSpot 2, IdealSniperSpot 4, Exposed 8, after ValveResourceFormat) and the areas whose
             earliest-occupy time is at the 120 s cap (team order [T, CT] inferred from de_dust2's spawns, not In-game verified)
  --vmap     every info_player_terrorist / info_player_counterterrorist and the centre of every func_bomb_target, func_buyzone and
             func_hostage_rescue must lie over a main-island area (XY inside the area grown by the hull radius, area z within
             72 u). A volume whose centre misses passes when a main-island area centre lies inside its box (z padded by 72).
  --points   extra points that must be over the main island, e.g. --points ctspawn:-300,2100,-120
  --lobby    the map spawns players in a holding room and teleports them in (a script-built lobby, as mg_trenchwarfare,
             mg_monsoon, mg_cs2_fighter do): spawns / volumes off the main island become warnings (off_island_lobby), not errors.
             Bots spawned there still need the script to move them; that is not checked here.

Exit 0 = no errors; 1 = no nav areas, fewer than --min-areas, or a spawn / site / point off the main island; 2 = the file can't be
read. Everything else is a warning or info (text mode prints 5 info lines of each kind, --json up to 20). Lines are
SEVERITY<tab>CODE<tab>text, as tools/mapsanity.py prints. Jumps need MaxJumpUpDist: it is 0 on NavGenVersion 12 navs (cs_italy).

Units: 1 Hammer unit = 1 inch, so m2 = units2 x 0.00064516.
The nav layout follows ValveResourceFormat NavMesh/*.cs (MIT), as navradar.py says.
"""
import argparse, collections, json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import navradar as NR

CROUCH = 0x10000
Z_TOL = 72.0
M2 = 0.0254 ** 2
CAP = 120.0
SPAWNS = ('info_player_terrorist', 'info_player_counterterrorist')
VOLUMES = ('func_bomb_target', 'func_buyzone', 'func_hostage_rescue')
SEV = {'no_areas': 'error', 'few_areas': 'error', 'off_island': 'error', 'off_island_lobby': 'warning', 'tail_unread': 'warning', 'islands': 'warning',
       'drop': 'info', 'trap': 'warning', 'jump': 'info', 'ladder_end': 'warning', 'custom_data': 'info', 'small_nav': 'warning'}
CHECKED = 'the compiled nav; bot behaviour not In-game verified'


def poly_area(C):
    x, y = C[:, 0], C[:, 1]
    return abs(float((x * np.roll(y, -1) - np.roll(x, -1) * y).sum())) / 2


def inside(P, x, y):
    """XY point in polygon (even-odd)"""
    n = len(P); c = False
    for i in range(n):
        x1, y1 = P[i, 0], P[i, 1]; x2, y2 = P[i - 1, 0], P[i - 1, 1]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: c = not c
    return c


def z_on(C, x, y):
    """the area's height at (x, y) from its best-fit plane"""
    A = np.c_[C[:, 0], C[:, 1], np.ones(len(C))]
    a, b, c = np.linalg.lstsq(A, C[:, 2], rcond=None)[0]
    return float(a * x + b * y + c)


def edge_rise(Ca, Cb):
    """z(b) - z(a) at the pair of corners nearest each other in XY: the step a link crosses"""
    d = np.hypot(Ca[:, None, 0] - Cb[None, :, 0], Ca[:, None, 1] - Cb[None, :, 1])
    i, j = np.unravel_index(int(d.argmin()), d.shape)
    return float(Cb[j, 2] - Ca[i, 2])


def graph(areas, ladders):
    """directed links {i: set(j)} between area indices: the area connections plus ladders both ways (top areas <-> bottom areas)"""
    ix = {a['id']: i for i, a in enumerate(areas)}
    out = collections.defaultdict(set)
    for i, a in enumerate(areas):
        for edge in a['connections']:
            for other, _ in edge:
                j = ix.get(other)
                if j is not None and j != i: out[i].add(j)
    for L in ladders:
        ends = [ix[x] for x in L['areas'] if x and x in ix]
        for i in ends:
            for j in ends:
                if i != j: out[i].add(j)
    return out, ix


def components(n, out):
    """undirected groups of 0..n-1, biggest first"""
    par = list(range(n))
    def find(i):
        while par[i] != i: par[i] = par[par[i]]; i = par[i]
        return i
    for i, js in out.items():
        for j in js: par[find(i)] = find(j)
    g = collections.defaultdict(list)
    for i in range(n): g[find(i)].append(i)
    return sorted(g.values(), key=lambda v: (-len(v), v[0]))


def scc(n, out):
    """strongly connected components (iterative Tarjan): list of lists"""
    index = [None] * n; low = [0] * n; on = [False] * n; st = []; res = []; k = 0
    for s in range(n):
        if index[s] is not None: continue
        work = [(s, iter(sorted(out.get(s, ()))))]
        index[s] = low[s] = k; k += 1; st.append(s); on[s] = True
        while work:
            v, it = work[-1]
            for w in it:
                if index[w] is None:
                    index[w] = low[w] = k; k += 1; st.append(w); on[w] = True
                    work.append((w, iter(sorted(out.get(w, ()))))); break
                if on[w]: low[v] = min(low[v], index[w])
            else:
                work.pop()
                if work: low[work[-1][0]] = min(low[work[-1][0]], low[v])
                if low[v] == index[v]:
                    c = []
                    while True:
                        w = st.pop(); on[w] = False; c.append(w)
                        if w == v: break
                    res.append(c)
    return res


def check(nav, data=None, points=(), volumes=(), min_areas=0, lobby=False):
    """findings + summary for a read nav (read_nav(full=True), or the partial dict with a 'tail_error'). points: [(label, (x,y,z))]
    that must be over the main island; volumes: [(label, (mins, maxs))] whose centre (or an area centre inside) must be."""
    found = []
    def add(code, text, **kw):
        found.append(dict(severity=SEV[code], code=code, text=text, **kw))
    gen = nav.get('gen')
    all_areas = nav['areas']
    hulls = collections.Counter(a['hull'] for a in all_areas)
    main_hull = min(hulls, key=lambda h: (-hulls[h], h)) if hulls else 0
    hp = (gen or {}).get('hulls') or []                                # the parameters of the hull the checked areas belong to
    hull0 = hp[main_hull] if 0 <= main_hull < len(hp) else (hp[0] if hp else {})
    radius = float(hull0.get('radius', 16.0)); climb = float(hull0.get('max_climb', 18.0)); jump_up = float(hull0.get('max_jump_up', 64.0))
    if nav.get('tail_error'): add('tail_unread', 'generation parameters not read (%s): hull 16 / climb 18 / jump 64 assumed' % nav['tail_error'])
    areas = [a for a in all_areas if a['hull'] == main_hull and len(a['corners']) >= 3]
    summ = dict(version=nav['version'], subversion=nav['subversion'], areas=len(all_areas), hulls=dict(hulls), main_hull=main_hull,
                crouch_areas=sum(1 for a in all_areas if a['flags'] & CROUCH), ladders=len(nav['ladders']), places=len(nav['places']))
    if gen:
        summ['gen'] = {k: v for k, v in gen.items() if k != 'hulls'}; summ['hull_params'] = gen['hulls']
    if not areas:
        add('no_areas', 'the nav has no areas: bots have nothing to walk on (no walkable seeds? see rcompile.py hints)')
        return found, summ
    if len(all_areas) < min_areas: add('few_areas', '%d nav areas, fewer than --min-areas %d' % (len(all_areas), min_areas))
    elif len(all_areas) < 200:
        add('small_nav', '%d nav areas: a small nav (stock maps have 1,300-3,900); fine if bots are not used' % len(all_areas))
    out, ix = graph(areas, nav['ladders'])
    groups = components(len(areas), out)
    main = set(groups[0])
    isl = []
    for g in groups:
        P = np.concatenate([areas[i]['corners'] for i in g])
        isl.append(dict(areas=len(g), m2=round(sum(poly_area(areas[i]['corners']) for i in g) * M2, 1),
                        bbox=[[round(float(v)) for v in P.min(0)], [round(float(v)) for v in P.max(0)]]))
    summ['islands'] = isl
    if len(groups) > 1:
        add('islands', '%d islands: main %d areas (%.0f m2); the others hold %d areas in all, largest %d'
            % (len(groups), isl[0]['areas'], isl[0]['m2'], sum(x['areas'] for x in isl[1:]), isl[1]['areas']))
    # drops and jumps
    drops, jumps = [], []
    for i, js in out.items():
        for j in js:
            rise = edge_rise(areas[i]['corners'], areas[j]['corners'])
            if i not in out.get(j, ()): drops.append((i, j, rise))
            elif i < j and climb < abs(rise) <= jump_up: jumps.append((i, j, rise))
    summ['drops'] = len(drops); summ['jumps'] = len(jumps)
    for i, j, rise in sorted(drops, key=lambda t: t[2])[:20]:
        add('drop', 'one-way link area %d -> %d (%+.0f u)' % (areas[i]['id'], areas[j]['id'], rise))
    for i, j, rise in sorted(jumps, key=lambda t: -abs(t[2]))[:20]:
        add('jump', 'jump link area %d <-> %d rises %.0f u (climb %g, jump up %g)' % (areas[i]['id'], areas[j]['id'], abs(rise), climb, jump_up))
    # traps: sink components (no way out) other than the one holding the most areas, that something drops into
    comps = scc(len(areas), out)
    cid = {}
    for k, c in enumerate(comps):
        for v in c: cid[v] = k
    biggest = max(range(len(comps)), key=lambda k: len(comps[k]))
    has_out = set(); has_in = set()
    for i, js in out.items():
        for j in js:
            if cid[i] != cid[j]: has_out.add(cid[i]); has_in.add(cid[j])
    traps = [k for k in range(len(comps)) if k != biggest and k in has_in and k not in has_out]
    summ['traps'] = len(traps)
    for k in sorted(traps, key=lambda k: -len(comps[k]))[:20]:
        c = comps[k]
        add('trap', '%d area(s) (%s) can be dropped into with no way back out' % (len(c), ', '.join(str(areas[v]['id']) for v in sorted(c)[:6])
                                                                           + (' ...' if len(c) > 6 else '')))
    # ladders
    ids = {a['id'] for a in all_areas}
    bad = 0
    for L in nav['ladders']:
        top = [x for x in L['areas'][:4] if x and x in ids]; bottom = [x for x in L['areas'][4:] if x and x in ids]
        miss = [n for n, v in (('top', top), ('bottom', bottom)) if not v]
        if miss:
            bad += 1
            add('ladder_end', 'ladder %d (top %s, bottom %s): no %s area' % (L['id'], _v(L['top']), _v(L['bottom']), ' or '.join(miss)))
    summ['ladders_unlinked'] = bad
    # hiding spots
    summ['hiding_spots_inline'] = sum(a.get('hiding', 0) for a in all_areas)
    if data is not None and nav.get('gen') is not None:
        cd, why = NR.custom_data(data, nav)
        if cd is None: add('custom_data', 'custom data not read: %s' % why); summ['custom_data'] = None
        else:
            spots = [h for a in cd['areas'] for h in a['hiding_spots']]
            capped = [a['id'] for a in cd['areas'] if a['earliest_occupy'] and any(float(t) >= CAP for t in a['earliest_occupy'])]
            summ['custom_data'] = dict(keys=cd['keys'], hiding_spots=len(spots),
                                       hiding_flags=dict(collections.Counter(n for h in spots for n in h['names'])),
                                       earliest_occupy_capped=len(capped),
                                       note='earliest_occupy team order [T, CT] inferred, not In-game verified; approach / encounter '
                                            'entries kept raw, meaning unverified')
    # spawns, sites and named points over the main island
    grown = {}
    def over(x, y, z, pool):
        for i in pool:
            C = areas[i]['corners']
            lo, hi = C[:, :2].min(0) - radius, C[:, :2].max(0) + radius
            if not (lo[0] <= x <= hi[0] and lo[1] <= y <= hi[1]): continue
            if i not in grown: grown[i] = NR.expand(C, radius)
            if len(grown[i]) >= 3 and inside(grown[i], x, y) and abs(z_on(C, x, y) - z) <= Z_TOL: return i
        return None
    def where(x, y, z):
        i = over(x, y, z, main)
        if i is not None: return None
        j = over(x, y, z, range(len(areas)))
        if j is None: return 'over no nav area'
        k = next(n for n, g in enumerate(groups) if j in g)
        return 'over area %d of island %d (%d areas), not the main island' % (areas[j]['id'], k + 1, len(groups[k]))
    placed = []
    for label, p in points:
        w = where(*p)
        placed.append(dict(what=label, at=[round(v, 1) for v in p], ok=w is None))
        if w: add('off_island_lobby' if lobby else 'off_island', '%s at %s is %s' % (label, _v(p), w))
    cents = np.array([a['corners'].mean(0) for a in areas]) if areas else np.zeros((0, 3))
    mi = np.array(sorted(main))
    for label, (lo, hi) in volumes:
        c = [(lo[k] + hi[k]) / 2 for k in range(3)]
        w = where(c[0], c[1], lo[2])
        if w is not None:
            C = cents[mi]
            hit = ((C[:, 0] >= lo[0]) & (C[:, 0] <= hi[0]) & (C[:, 1] >= lo[1]) & (C[:, 1] <= hi[1])
                   & (C[:, 2] >= lo[2] - Z_TOL) & (C[:, 2] <= hi[2] + Z_TOL))
            if hit.any(): w = None
        placed.append(dict(what=label, at=[round(v, 1) for v in c], ok=w is None))
        if w: add('off_island_lobby' if lobby else 'off_island', '%s (centre %s) is %s, and no main-island area lies inside it' % (label, _v(c), w))
    if placed: summ['placed'] = placed
    return found, summ


def _v(p): return '%.0f %.0f %.0f' % tuple(p)


def vmap_targets(path):
    """(points, volumes) from a .vmap: spawns as points, bomb / buy / rescue volumes as boxes (tools/vmapedit + mapsanity's box reader)"""
    import vmapedit as V, mapsanity as MS
    m = V.Map(path)
    pts, vols = [], []
    for e in m.entities():
        c = m.cls(e).lower()
        if c in SPAWNS and m.P(e, 'enabled', '1') != '0':
            pts.append(('%s %s' % (c, m.name(e) or m.g(e, b'nodeID')), tuple(float(v) for v in m.origin(e))))
        elif c in VOLUMES:
            lo, hi = MS._box_of(m, e)
            vols.append(('%s %s' % (c, m.name(e) or m.g(e, b'nodeID')), (tuple(lo), tuple(hi))))
    return pts, vols


def parse_point(s):
    name, _, xyz = s.rpartition(':')
    v = tuple(float(x) for x in xyz.split(','))
    if len(v) != 3: raise ValueError('--points wants name:x,y,z, got %r' % s)
    return (name or 'point', v)


def run(src, vmap=None, points=(), min_areas=0, lobby=False):
    name, data = NR.load(src)
    try: nav = NR.read_nav(data, full=True)
    except NR.NavError as ex:
        nav = NR.read_nav(data); nav['tail_error'] = str(ex)
    pts, vols = list(points), []
    if vmap:
        p2, vols = vmap_targets(vmap); pts += p2
    found, summ = check(nav, data, pts, vols, min_areas, lobby)
    c = collections.Counter('%s/%s' % (f['severity'], f['code']) for f in found)
    return dict(map=name, errors=sum(f['severity'] == 'error' for f in found), warnings=sum(f['severity'] == 'warning' for f in found),
                counts=dict(sorted(c.items())), summary=summ, findings=found, level='untested', manual_check_required=True, checked=CHECKED)


def main(argv=None):
    ap = argparse.ArgumentParser(description='Check a compiled map nav mesh (islands, drops, jumps, ladders, spawns on the main island)')
    ap.add_argument('src', help='compiled map .vpk or a loose .nav')
    ap.add_argument('--vmap', help='the map source: spawns, bomb sites, buy zones and rescue zones must be over the main island')
    ap.add_argument('--points', nargs='*', default=[], help='name:x,y,z points that must be over the main island')
    ap.add_argument('--min-areas', type=int, default=0, help='error when the nav has fewer areas than this')
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--lobby', action='store_true', help='spawns in a holding room the script teleports from: off-island spawns / volumes are warnings')
    a = ap.parse_args(argv)
    try:
        res = run(a.src, a.vmap, [parse_point(p) for p in a.points], a.min_areas, a.lobby)
    except (OSError, ValueError, KeyError) as ex:
        print('navcheck: cannot read %s: %s' % (a.src, ex), file=sys.stderr); return 2
    if a.json: print(json.dumps(res, indent=1, default=str)); return 1 if res['errors'] else 0
    s = res['summary']
    print('%s: nav v%d.%d, %d areas (hulls %s), %d crouch, %d ladders' % (res['map'], s['version'], s['subversion'], s['areas'], s['hulls'],
                                                                         s['crouch_areas'], s['ladders']))
    if s.get('gen'):
        h = s['hull_params'][0] if s['hull_params'] else {}
        print('generation: NavGenVersion %d, cell %.2f x %.2f; hull 0 radius %g height %g climb %g slope %d jump down %g across %g up %g'
              % (s['gen']['nav_gen_version'], s['gen']['cell_size'], s['gen']['cell_height'], h.get('radius', 0), h.get('height', 0),
                 h.get('max_climb', 0), h.get('max_slope', 0), h.get('max_jump_down', 0), h.get('max_jump_across', 0), h.get('max_jump_up', 0)))
    for k, x in enumerate(s.get('islands', [])[:8]):
        print('island %d: %d areas, %.0f m2, bbox %s .. %s' % (k + 1, x['areas'], x['m2'], x['bbox'][0], x['bbox'][1]))
    if 'drops' in s: print('drops %d, traps %d, jumps %d, ladders without an end %d, inline hiding spots %d'
                           % (s['drops'], s['traps'], s['jumps'], s['ladders_unlinked'], s['hiding_spots_inline']))
    if s.get('custom_data'):
        cd = s['custom_data']
        print('custom data: %d hiding spots %s, %d areas at the %g s earliest-occupy cap (%s)'
              % (cd['hiding_spots'], cd['hiding_flags'], cd['earliest_occupy_capped'], CAP, cd['note']))
    shown = collections.Counter()
    for f in res['findings']:
        shown[f['code']] += 1
        if f['severity'] == 'info' and shown[f['code']] > 5: continue          # the first 5 drops / jumps; --json has 20 of each
        print('%s\t%s\t%s' % (f['severity'], f['code'], f['text']))
    print('# %s: %d errors, %d warnings; checks %s' % (res['map'], res['errors'], res['warnings'], CHECKED))
    return 1 if res['errors'] else 0


if __name__ == '__main__':
    sys.exit(main())
