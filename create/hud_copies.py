"""Adds copies of a custom_hud_layout entity (<name>2, <name>3, ...) to a map. CS2 packs each custom_hud_layout into 98,304 bytes (measured 27 Dec 2026) shared by the
players on it, so a script spreads the players over several copies (Hellmatch fdm_hud, IRONFRAME ifr_hud). Nothing else in the map is
touched and copies that are already there are left alone, so it can be run again after any Hammer save.

usage: hud_copies.py <map.vmap> --name <entity name> --copies N [--observable 0] [--out <file>] [--dry-run]

Back the map up first (tools/mapbackup.py save); Hammer must not have it open. Needs only an entities build afterwards.
"""
import argparse, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
import vmapedit, dmx

ap = argparse.ArgumentParser()
ap.add_argument('map')
ap.add_argument('--name', required=True)
ap.add_argument('--copies', type=int, required=True, help='layouts in all, the first one included')
ap.add_argument('--observable', choices=('0', '1'), help='set this keyvalue on every copy: 0 = who watches a player is not shown his HUD (docs/creation/hud.md)')
ap.add_argument('--out')
ap.add_argument('--dry-run', action='store_true')
a = ap.parse_args()

m = vmapedit.Map(a.map)
huds = {m.name(e): e for e in m.by_class('custom_hud_layout')}
base = huds.get(a.name)
if base is None: sys.exit('no custom_hud_layout named %s in %s' % (a.name, a.map))
props = {k.decode(): v.decode('utf-8', 'replace') for k, t, v in m.E[m.g(base, b'entity_properties')]['attrs']
         if t == dmx.T_STR and k not in (b'classname', b'targetname')}
x, y, z = m.origin(base)
changed = []
if a.observable is not None:
    for n, e in huds.items():
        if n == a.name or (n.startswith(a.name) and n[len(a.name):].isdigit()):
            if m.P(e, 'observable') != a.observable: m.setp(e, 'observable', a.observable); changed.append(n)
    props['observable'] = a.observable
added = []
for k in range(2, a.copies + 1):
    name = '%s%d' % (a.name, k)
    if name in huds: continue
    m.new_entity('custom_hud_layout', (x, y - 8 * (k - 1), z), dict(props, targetname=name))
    added.append(name)
if changed: print('observable %s now on %s' % (a.observable, ', '.join(sorted(changed))))
print('layout keys %s; %d copies there, added %s' % (props, len(huds), ', '.join(added) or 'nothing'))
if (added or changed) and not a.dry_run:
    m.save(a.out or a.map)
    print('saved', a.out or a.map)
