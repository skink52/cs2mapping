"""trainpush.py: keep real, solid func_tracktrains (and func_tanktrains) from catching players, with a small script that only handles
each train's leading face. The trains are left exactly as they are (solid, engine-moved, every input and output native); the tool only
writes the trains' collision boxes into a copy of tools/trainpush.js and adds the point_script that runs it.

Why: in CS2 a solid train catches a player only on the face it is moving towards, and lets go once it moves away; its trailing face and
sides block normally and players stand on it fine (in game, 21 Dec 2026, tools/tests/make_trainface_test.py). The script moves a
player who is about to be hit just ahead of that face, at the train's speed, so the face never reaches him. Use it for movers players
climb on or ride (ledges sliding out of a wall, platforms); tools/scriptmover.py is the other fix, where the mover is never solid
and the script does all the collision (thin walls with holes, the hole-in-the-wall game).

  python trainpush.py <map.vmap> <out.vmap> --movers "ledge*,plat_?" --script <point_script name> --cs-script scripts/<x>.vjs
                      --js <copy of trainpush.js> [--dry-run]

What it does:
- every func_tracktrain / func_tanktrain whose name matches --movers (several patterns, comma-separated, wildcards, any case) gets an
  entry: its name and one box per mesh, relative to its origin (a non-box mesh is used as its bounding box, with a warning);
- warnings: a train that moves up or down (untested: a lift's top leads going up, its bottom going down), a path with diagonal segments (the script pushes along the main axis only), a
  train that turns with its path (Fixed Orientation off: its boxes are measured unturned), an unnamed or unmatched train;
- two different trains with the same name are refused (copies of one template are fine);
- a point_script <script> (cs_script = --cs-script) is added if missing;
- the table between `// @trainpush-begin` and `// @trainpush-end` in --js is rewritten. A rerun refreshes it.
Status: the script's approach is in-game verified on the test map (listen server, skink52, 21 Dec 2026); this tool and the world check
are unit tested and simulated (tools/tests/test_trainpush.py, tools/tests/trainpush_sim.mjs), not yet run on a real map.
"""
import argparse, fnmatch, json, re, sys, types
import vmapedit as V
import scriptmover as SM

BEGIN, END = '// @trainpush-begin', '// @trainpush-end'
TRAINS = ('func_tracktrain', 'func_tanktrain')
FIXED_ORIENTATION = 16


def run(m, c, movers, script, cs_script):
    pats = [p.strip() for p in movers.split(',') if p.strip()]
    found = [e for e in m.entities() if m.cls(e) in TRAINS and m.name(e)
             and any(fnmatch.fnmatchcase(m.name(e).lower(), p.lower()) for p in pats)]
    for e in m.entities():
        if m.cls(e) in TRAINS and not (m.name(e) or ''):
            c.log.append('trainpush: WARNING an unnamed %s at %s is left out: name it in Hammer' % (m.cls(e), [round(x) for x in m.origin(e)]))
    if not found:
        c.log.append('trainpush: no func_tracktrain / func_tanktrain matches %r' % movers); return None
    table = {'version': 1, 'trains': []}
    seen = {}
    for e in found:
        n = m.name(e); k0 = len(c.log); pcs = SM.pieces_of(m, e, c)
        c.log[k0:] = [x.replace('scriptmover: ', 'trainpush: ') for x in c.log[k0:]]
        if not pcs:
            c.log.append('trainpush: WARNING %s has no meshes: left out' % n); continue
        key = n.lower()
        if key in seen:
            if seen[key] != pcs:
                c.log.append('trainpush: two different trains are both named %s: rename one in Hammer (and the outputs that name it)' % n)
                return None
            continue
        seen[key] = pcs
        table['trains'].append({'name': n, 'pieces': pcs})
        # path checks: vertical or diagonal segments, turning with the path
        chain, loop = SM.path_chain(m, m.P(e, 'target', '') or '')
        pts = [m.origin(t) for t in chain] + ([m.origin(chain[0])] if loop else [])
        moves = 0; vertical = diagonal = turns = False; last_axis = None
        for a, b in zip(pts, pts[1:]):
            d = [b[k] - a[k] for k in range(3)]
            big = [k for k in range(3) if abs(d[k]) > 0.5]
            if not big: continue
            moves += 1
            if 2 in big: vertical = True
            if len(big) > 1: diagonal = True
            ax = max(range(3), key=lambda k: abs(d[k]))
            if last_axis is not None and ax != last_axis: turns = True
            last_axis = ax
        if not chain: c.log.append('trainpush: WARNING %s has no path (First Stop Target %r not found)' % (n, m.P(e, 'target', '')))
        if vertical: c.log.append('trainpush: WARNING %s moves up or down: only the pushing of its leading face is scripted; untested' % n)
        if diagonal: c.log.append('trainpush: WARNING %s has diagonal path segments: players are pushed along the main axis only' % n)
        if turns and not int(SM.fnum(m.P(e, 'spawnflags', '0'))) & FIXED_ORIENTATION:
            c.log.append('trainpush: WARNING %s turns with its path (Fixed Orientation off): its boxes are measured unturned' % n)
    if not table['trains']: return None
    ex = SM.by_name(m, script)
    if ex and (m.cls(ex[0]) != 'point_script'):
        c.log.append('trainpush: %s is a %s, not a point_script: pick another --script name' % (script, m.cls(ex[0]))); return None
    if ex:
        if (m.P(ex[0], 'cs_script', '') or '') != cs_script:
            c.log.append('trainpush: point_script %s cs_script %r -> %r' % (script, m.P(ex[0], 'cs_script', ''), cs_script))
            m.setp(ex[0], 'cs_script', cs_script)
    else:
        o = m.origin(found[0])
        m.new_entity('point_script', [o[0], o[1], o[2] - 64], {'targetname': script, 'cs_script': cs_script})
        c.log.append('trainpush: added point_script %s (%s)' % (script, cs_script))
    c.log.append('trainpush: %d trains (%s), %d boxes' % (len(table['trains']), ', '.join(t['name'] for t in table['trains']),
                                                       sum(len(t['pieces']) for t in table['trains'])))
    return table


def write_js(path, table):
    with open(path, encoding='utf-8', newline='') as f: s = f.read()
    if BEGIN not in s or END not in s or s.index(END) < s.index(BEGIN):
        raise SystemExit('trainpush: %s has no %s ... %s block: copy tools/trainpush.js and pass that as --js' % (path, BEGIN, END))
    nl = '\r\n' if '\r\n' in s else '\n'
    i, j = s.index(BEGIN), s.index(END)
    body = 'const TABLE = ' + json.dumps(table, separators=(', ', ': ')) + ';' + nl
    body = re.sub(r'(\{"name")', lambda mt: nl + '    ' + mt.group(1), body)   # one train a line
    s = s[:i] + BEGIN + nl + body + s[j:]
    with open(path, 'w', encoding='utf-8', newline='') as f: f.write(s)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('vmap'); ap.add_argument('out')
    ap.add_argument('--movers', required=True, help='comma-separated name patterns (wildcards, any case), e.g. "ledge*,plat_?"')
    ap.add_argument('--script', required=True); ap.add_argument('--cs-script', required=True); ap.add_argument('--js', required=True)
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args(argv)
    m = V.Map(a.vmap); c = types.SimpleNamespace(log=[])
    table = run(m, c, a.movers, a.script, a.cs_script)
    print('\n'.join(c.log))
    if not table: return 1
    if a.dry_run:
        print(json.dumps(table)[:3000]); return 0
    print('saved %d bytes -> %s' % (m.save(a.out), a.out))
    write_js(a.js, table); print('table -> %s' % a.js)
    return 0


if __name__ == '__main__':
    sys.exit(main())
