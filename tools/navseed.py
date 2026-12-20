"""Nav seeds for a ported map: a point_nav_walkable on the floor under each T / CT spawn cluster.

CS2 builds a nav mesh only from walkable seeds (point_nav_walkable, or a func_nav_markup with navProperty_NavGen WALKABLESEED) and
floods out from them over everything a player can walk to. Valve's importer writes none, so a port compiles an empty nav (834 bytes,
0 areas) and bots stand still: 49 of our ports on 20 Dec 2026 (docs/reference/nav-sweep-2026-12-20.md). Seeding at the spawns keeps
only the walkable islands players can reach from a spawn (the approach reported by PtxDK/cs2-navmesh-generator and
Kroytz/cs2-hammer-nav-exporter, both MIT; this is our own code).

Rules:
- spawns are info_player_terrorist and info_player_counterterrorist (info_player_start / info_deathmatch_spawn only when the map has
  neither), taken in a fixed order (class, then x, y, z);
- a spawn within --radius (256 u) of a seed, one already in the map or one this run plans, is covered and gets none; so a cluster of
  spawns gets one seed, and a second run adds nothing (idempotent; a seed point that would land within --radius of a seed is
  skipped too, so a spawn high over its floor never gets a duplicate on a second run);
- the seed goes LIFT (8 u) above the highest solid floor found under the spawn's 32 x 32 footprint, from SINK (8 u) above its origin
  down to DROP (512 u) below it (mapsanity.solid_triangles / floor_below: tool, trigger and nav-markup faces are not floor);
  a spawn with no floor under it gets no seed and is listed;
- existing seeds are never moved, renamed or removed. New ones are named port_navseed_<n>.

  python navseed.py <map.vmap> [--apply] [--out FILE] [--radius 256] [--store DIR] [--json]
Report-only by default: prints the seeds it would place. --apply writes them: over the map itself it first saves the map with mapbackup
(kind before-navseed; undo: mapbackup.py restore <map> latest), then writes through vmapedit's atomic save. Close Hammer first (it keeps
the map in memory and saves over the edit). Exit 0, or 2 for a bad argument.
Stage D pass `navseed` (opt-in, never a stage C default) runs the same thing and writes to <root>/out/<addon>/ like every stage pass.
Status: Unit tested (synthetic maps from box_template.vmap). Not compiled with the seeds yet: check with `rcompile.py map --navcheck`
(areas > 0, no off-island spawns) and tools/navcheck.py; bot movement still needs an In-game check.
"""
import argparse, json, math, os, sys, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vmapedit as V
import mapsanity as MS

SPAWN_CLASSES = ('info_player_terrorist', 'info_player_counterterrorist')
FALLBACK_CLASSES = ('info_player_start', 'info_deathmatch_spawn')
RADIUS = 256.0     # a spawn this close to a seed needs no seed of its own
LIFT = 8.0         # seed height above the floor
SINK = 8.0         # floors up to this far above the spawn origin count (spawns sunk into the floor)
DROP = 512.0       # how far below the spawn to look for the floor
PREFIX = 'port_navseed_'
COLS = [(0.0, 0.0)] + [(sx * 15.5, sy * 15.5) for sx in (-1, 1) for sy in (-1, 1)]   # the 32 x 32 footprint, centre first


def _fmt(p): return ' '.join('%g' % round(x, 1) for x in p)


def existing_seeds(m):
    """-> [(label, xyz)] for point_nav_walkable entities and func_nav_markup WALKABLESEED (at the centre of its box when it has one)"""
    out = []
    for e in m.by_class('point_nav_walkable'):
        out.append(('point_nav_walkable %s' % (m.name(e) or '(unnamed)'), [float(x) for x in m.origin(e)]))
    for e in m.by_class('func_nav_markup'):
        if 'walkableseed' not in (m.P(e, 'navProperty_NavGen', '') or '').lower(): continue
        b = m.bounds(e)
        p = [(b[0][k] + b[1][k]) / 2.0 for k in range(3)] if b else [float(x) for x in m.origin(e)]
        out.append(('func_nav_markup %s' % (m.name(e) or '(unnamed)'), p))
    return out


def spawns_of(m):
    sp = m.by_class(*SPAWN_CLASSES)
    if not sp: sp = m.by_class(*FALLBACK_CLASSES)
    return sorted(sp, key=lambda e: (m.cls(e), tuple(round(x, 3) for x in m.origin(e))))


def plan(m, radius=RADIUS):
    """-> {'spawns', 'existing': [(label, xyz)], 'place': [{'origin', 'team', 'spawn', 'covers'}], 'covered' (spawns that got no seed of
    their own), 'covered_existing' (of those, near a seed already in the map), 'no_floor': [label]}.
    Reads only."""
    spawns = spawns_of(m)
    seeds = existing_seeds(m)
    res = {'spawns': len(spawns), 'existing': seeds, 'place': [], 'covered': 0, 'covered_existing': 0, 'no_floor': []}
    if not spawns: return res
    cells = {(int(math.floor((m.origin(e)[0] + dx) / MS.CELL)), int(math.floor((m.origin(e)[1] + dy) / MS.CELL)))
             for e in spawns for dx in (-16, 16) for dy in (-16, 16)}
    tris = MS.solid_triangles(m, cells)
    points = [p for _, p in seeds]
    r2 = radius * radius
    for e in spawns:
        o = [float(x) for x in m.origin(e)]
        label = '%s %s at %s' % (m.cls(e), m.name(e) or '(unnamed)', _fmt(o))
        hit = next((i for i, p in enumerate(points) if sum((p[k] - o[k]) ** 2 for k in range(3)) <= r2), None)
        if hit is not None:
            res['covered'] += 1
            j = hit - len(seeds)
            if j >= 0: res['place'][j]['covers'] += 1
            else: res['covered_existing'] += 1
            continue
        near = [t for t in tris if min(p[0] for p in t) <= o[0] + 17 and max(p[0] for p in t) >= o[0] - 17
                and min(p[1] for p in t) <= o[1] + 17 and max(p[1] for p in t) >= o[1] - 17]
        floor = None
        for dx, dy in COLS:
            z = MS.floor_below(near, (o[0] + dx, o[1] + dy, o[2]), start=SINK, drop=DROP)
            if z is not None and (floor is None or z > floor[2]): floor = (o[0] + dx, o[1] + dy, z)
            if dx == dy == 0 and z is not None: break                  # the centre column has a floor: seed straight under the spawn
        if floor is None:
            res['no_floor'].append(label); continue
        p = [round(floor[0], 2), round(floor[1], 2), round(floor[2] + LIFT, 2)]
        # the seed point itself near a seed (a spawn high over its floor: farther than radius from its own seed of an earlier run):
        # covered, so a second run never duplicates it
        hit = next((i for i, q in enumerate(points) if sum((q[k] - p[k]) ** 2 for k in range(3)) <= r2), None)
        if hit is not None:
            res['covered'] += 1
            j = hit - len(seeds)
            if j >= 0: res['place'][j]['covers'] += 1
            else: res['covered_existing'] += 1
            continue
        points.append(p)
        team = {'info_player_terrorist': 'T', 'info_player_counterterrorist': 'CT'}.get(m.cls(e), m.cls(e))
        res['place'].append({'origin': p, 'team': team, 'spawn': label, 'covers': 1})
    return res


def _free_names(m, n):
    used = {m.name(e) for e in m.entities()}
    out, i = [], 1
    while len(out) < n:
        if PREFIX + str(i) not in used: out.append(PREFIX + str(i))
        i += 1
    return out


def run(m, c, apply=False, radius=RADIUS):
    """Stage D pass / library call. Appends a line to c.log (applied) or c.todo (report, or spawns with no floor). -> stats dict"""
    res = plan(m, radius)
    st = {'spawns': res['spawns'], 'existing': len(res['existing']), 'would_place' if not apply else 'placed': len(res['place']),
          'covered': res['covered'], 'covered_existing': res['covered_existing'], 'no_floor': len(res['no_floor']),
          'seeds': [dict(x) for x in res['place']]}
    if not res['spawns']:
        c.todo.append('navseed: no T / CT spawns (nor info_player_start / info_deathmatch_spawn): nothing to seed from'); return st
    names = _free_names(m, len(res['place'])) if apply else []
    for x, nm in zip(res['place'], names):
        m.new_entity('point_nav_walkable', x['origin'], {'targetname': nm})
        x['name'] = nm
    st['seeds'] = [dict(x) for x in res['place']]
    desc = '; '.join('%s %s (%d spawns)' % (x['team'], _fmt(x['origin']), x['covers']) for x in res['place'])[:700]
    head = 'navseed: %d spawns, %d seeds already in the map, %d spawns already within %g u of one' % (
        res['spawns'], len(res['existing']), res['covered_existing'], radius)
    if apply and res['place']:
        c.log.append('%s; placed %d point_nav_walkable %g u over the floor: %s' % (head, len(res['place']), LIFT, desc))
        c.todo.append('navseed: rebuild with -nav (rcompile.py map --navcheck) and check the nav has areas and every spawn is on it; bots not In-game verified')
    elif res['place']:
        c.todo.append('%s; would place %d point_nav_walkable (stage D navseed / navseed.py --apply): %s' % (head, len(res['place']), desc))
    else:
        c.log.append('%s; no seed needed' % head)
    if res['no_floor']:
        c.todo.append('navseed: %d spawns with no solid floor within %g u below (no seed placed; check them in Hammer): %s'
                      % (len(res['no_floor']), DROP, '; '.join(res['no_floor'])[:700]))
    return st


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('vmap'); ap.add_argument('--out', help='write here instead of over the map (with --apply)')
    ap.add_argument('--apply', action='store_true', help='write the seeds (default: report only)')
    ap.add_argument('--radius', type=float, default=RADIUS)
    ap.add_argument('--store', help='mapbackup store (default: CS2MAP_BACKUPS / cs2paths backups)')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args(argv)
    if not os.path.isfile(a.vmap):
        print('no map at %s' % a.vmap, file=sys.stderr); return 2
    if a.radius <= 0:
        print('--radius must be > 0', file=sys.stderr); return 2
    m = V.Map(a.vmap); c = types.SimpleNamespace(log=[], todo=[])
    st = run(m, c, apply=a.apply, radius=a.radius)
    if a.json: print(json.dumps(st, indent=1))
    else: print('\n'.join(c.log + ['TO CHECK: ' + t for t in c.todo]))
    if not a.apply or not st.get('placed'):
        print('(report only, nothing written)' if not a.apply else 'nothing to change', file=sys.stderr if a.json else sys.stdout); return 0
    out = a.out or a.vmap
    if os.path.isfile(out) and os.path.abspath(out) == os.path.abspath(a.vmap):
        import mapbackup
        b = mapbackup.Store(a.store).save(a.vmap, kind='before-navseed')
        print('backed up -> %s' % ((b or {}).get('stamp') or 'newest copy already has these bytes'))
    print('saved %d bytes -> %s' % (m.save(out), out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
