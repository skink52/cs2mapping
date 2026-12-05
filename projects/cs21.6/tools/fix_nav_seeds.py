"""Put the nav seeds back on every sub-map: one point_nav_walkable 16 u over a T spawn and one over a CT spawn of each map.

Why (5 Dec 2026): convert_map.py placed one seed per map, then its map-wide pass moved every point_nav_walkable (the template's and
the three per-map ones) to dust2's T spawn, 48 u in the air. The compiled nav had 2062 areas on nuke, 1540 on train and 73 on dust2,
so bots on dust2 stood at their spawn. (convert_map.py is fixed too; this patches the existing map without re-running it, keeping
any Hammer edits.)

usage: python -I tools/fix_nav_seeds.py <in.vmap> <out.vmap>      (reads the sub-map split from the spawns; never writes <in>)
  The nav only changes with a full map build (-nav); an entity-only compile does not rebuild it.
"""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'tools'))
import vmapedit   # noqa: E402

GAP = 1500.0     # spawns closer than this belong to the same sub-map


def clusters(pts):
    groups = []
    for p in pts:
        for g in groups:
            if np.hypot(*(np.array(g[0][:2]) - p[:2])) < GAP: g.append(p); break
        else: groups.append([p])
    return groups


def main(src, dst):
    m = vmapedit.Map(src)
    seeds = m.by_class('point_nav_walkable')
    parent = m.parent_of().get(seeds[0], m.world) if seeds else m.world
    spawn = {t: [np.array(m.origin(e), float) for e in m.by_class(c)] for t, c in (('T', 'info_player_terrorist'), ('CT', 'info_player_counterterrorist'))}
    want = []
    for t in ('T', 'CT'):
        for g in clusters(spawn[t]):
            c = np.mean(g, 0)
            p = min(g, key=lambda q: np.linalg.norm(q - c))      # the spawn nearest the middle of its group
            want.append(p + (0, 0, 16))
    for i, p in enumerate(want):
        if i < len(seeds):
            dict_ = m.E[seeds[i]]
            vmapedit.dmx.set_(dict_, b'origin', vmapedit.T_V3, [float(x) for x in p])
        else:
            m.new_entity('point_nav_walkable', p, {'targetname': ''}, parent=parent)
    for e in seeds[len(want):]: m.remove_node(e)
    m.save(dst)
    print('nav seeds: %d (was %d, all at %s)' % (len(want), len(seeds), m.origin(seeds[0]) if seeds else '-'))
    for p in want: print('  ', [round(x, 1) for x in p])


if __name__ == '__main__':
    main(*sys.argv[1:3])
