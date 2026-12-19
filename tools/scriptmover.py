"""Script-moved movers: CS2 moving brush entities trap players, so the mover becomes a never-solid func_brush the script moves and collides.

CS2 movers (func_tracktrain here) catch players and leave them stuck inside. The parented func_brush fix (moversolid.py) did not work in
game (skink52, 19 Dec 2026). This tool does the map half of the replacement; the script half (moving the wall along its path, pushing
and blocking players, letting them through holes) is a cs_script such as ports/ba_jail_seaside/scripts/movingwall.js.

For each func_tracktrain matched by --movers (fnmatch on targetname, case-insensitive):
- its meshes must be axis-aligned boxes (8 vertices): each becomes a collision piece, relative to the entity origin, in the script's table;
- it becomes a func_brush, Solidity Never Solid, drawn (train keys dropped); it keeps its name, meshes and point_template;
- a moversolid twin `<name>_solid` is removed, with the template slots and outputs that named it, and the end path_track's
  `OnPass -> !activator Kill` that moversolid added;
- outputs aimed at it (exact name or a wildcard that matches it) with SetSpeedReal X become `<script> RunScriptInput WallSpeed_X`;
  Kill / KillHierarchy outputs get a twin aimed at `<name>_live*` (the script renames a wall `<name>_live<n>` when it adopts it) and
  the same output also sends `<script> RunScriptInput KillWalls`; Alpha / Color / Enable / Disable / Toggle get the `_live*` twin
  too; anything else aimed at a wall, and the train's own outputs, are reported (func_brush never fires train outputs);
- every point_template that spawns it sends `OnEntitySpawned -> <script> RunScriptInput WallSpawned`.
The converted walls keep `scriptmover_path` / `scriptmover_height` / `scriptmover_speed` / `scriptmover_maxspeed` keys, so a rerun on a
converted map refreshes the table (pieces, path, kill distance) without touching the wiring again.
Then a point_script `<script>` (cs_script = --cs-script) is added if missing, and the table between `// @scriptmover-begin` and
`// @scriptmover-end` in --js is rewritten: names, path start/end (the trains' first path_track and the last one of its chain, plus the
train's height), the distance along the path where the wall used to touch its kill trigger (a trigger_multiple whose filter matches
the movers' names and that Kills !activator), each train's initial speed, the speeds the map sets, and the pieces.

  python scriptmover.py <map.vmap> <out.vmap> --movers "movingwall_wall*" --script movingwall_script
                        --cs-script scripts/movingwall.vjs --js <movingwall.js> [--kill-at U] [--dry-run]
Names are the map's own: find them with `mapdigest.py <map> --class func_tracktrain` (and func_tanktrain); --movers takes several
patterns (comma-separated, wildcards, any case). An unnamed train must be named first (Hammer, or vmapedit). Movers on different
paths, or two different movers sharing one name, are refused with what to do.
Back the map up first (docs/reference/file-safety.md); <out> may be the same path. Status: in-game verified on a listen server
(skink52, ba_jail_seaside, 19 Dec 2026). How-to for other mappers: docs/porting/scripted-movers.md.
"""
import argparse, fnmatch, json, math, re, sys, types
import dmx
import vmapedit as V

TRAINS = ('func_tracktrain', 'func_tanktrain')
TRAIN_KEYS = ('target', 'speed', 'startspeed', 'orientationtype', 'height', 'velocitytype', 'wheels', 'bank', 'dmg', 'volume',
              'MoveSound', 'MovePingSound', 'StartSound', 'StopSound', 'ManualSpeedChanges', 'ManualAccelSpeed', 'ManualDecelSpeed',
              'ManualTurnRate', 'MoveSoundMinPitch', 'MoveSoundMaxPitch', 'MoveSoundMinTime', 'MoveSoundMaxTime', 'velocity')
BEGIN, END = '// @scriptmover-begin', '// @scriptmover-end'


def meshes(m, e): return [ch for ch in m.children(e) if m.type(ch) == b'CMapMesh']
def r(x): return round(float(x), 2)


def pieces_of(m, e, c):
    o = m.origin(e); out = []
    for ms in meshes(m, e):
        pts = m.mesh_points(ms)
        if not pts: continue
        lo = [min(p[k] for p in pts) for k in range(3)]; hi = [max(p[k] for p in pts) for k in range(3)]
        if len(pts) != 8 or any(not any(abs(p[k] - b[k]) < 0.05 for b in (lo, hi)) for p in pts for k in range(3)):
            c.log.append('scriptmover: WARNING %s has a mesh that is not a box (%d verts): its bounding box is used' % (m.name(e), len(pts)))
        out.append({'mins': [r(lo[k] - o[k]) for k in range(3)], 'maxs': [r(hi[k] - o[k]) for k in range(3)]})
    return out


def by_name(m, n):
    return [e for e in m.entities() if (m.name(e) or '').lower() == n.lower()]


def name_matches(target, name):
    t = target.lower(); n = name.lower()
    return t == n or (t.endswith('*') and n.startswith(t[:-1]))


def path_chain(m, first):
    chain = []; seen = set(); cur = first
    while cur and cur.lower() not in seen:
        seen.add(cur.lower()); e = by_name(m, cur)
        if not e: break
        chain.append(e[0]); cur = m.P(e[0], 'target', '') or ''
    return chain


def kill_distance(m, movers_lower, start, d, box, length, c):
    """distance along the path where the wall's box first touches a kill trigger that filters on the movers' names"""
    best = None
    filters = {m.name(f).lower(): (m.P(f, 'filtername', '') or '') for f in m.by_class('filter_activator_name') if m.name(f)}
    for t in m.by_class('trigger_multiple', 'trigger_once'):
        if not any(m.conn_tuple(cn)[1].lower() == '!activator' and m.conn_tuple(cn)[2].lower() in ('kill', 'killhierarchy') for cn in m.conns(t)):
            continue
        pat = filters.get((m.P(t, 'filtername', '') or '').lower())
        if not pat or not any(fnmatch.fnmatch(n, pat.lower()) for n in movers_lower): continue
        b = m.bounds(t)
        if not b: continue
        # sample the path finely; the walls move along one axis-aligned line in every map this was written for
        s = 0.0
        while s <= length:
            p = [start[k] + d[k] * s for k in range(3)]
            if all(p[k] + box[1][k] >= b[0][k] and p[k] + box[0][k] <= b[1][k] for k in range(3)):
                if best is None or s < best: best = s
                break
            s += 0.5
        c.log.append('scriptmover: kill trigger %s at %.1f along the path' % (m.name(t) or '(unnamed)', s if s <= length else -1))
    return length if best is None else best


def K(m, e, train_key, crumb, d='0'):
    """a train key, or the breadcrumb a converted wall keeps of it"""
    v = m.P(e, train_key, None) if m.cls(e) in TRAINS else m.P(e, crumb, None)
    return d if v in (None, '') else v


def label(m, e):
    o = m.origin(e)
    return '%s (%s at %.0f %.0f %.0f)' % (m.name(e) or '(unnamed)', m.cls(e), o[0], o[1], o[2])


def run(m, c, movers, script, cs_script, kill_at_override=None):
    pats = [p.strip().lower() for p in movers.split(',') if p.strip()]
    def wanted(e): return m.name(e) and any(fnmatch.fnmatch(m.name(e).lower(), p) for p in pats) and meshes(m, e)
    trains = [e for e in m.entities() if wanted(e) and m.cls(e) in TRAINS]
    done_brush = [e for e in m.entities() if wanted(e) and m.cls(e) == 'func_brush' and m.P(e, 'scriptmover_path', '')]
    refresh = False
    if not trains:
        if not done_brush:
            c.log.append('scriptmover: no func_tracktrain (or converted wall) matches %s' % movers)
            return None
        trains = done_brush; refresh = True
        c.log.append('scriptmover: %d walls already converted: refreshing the table only' % len(trains))
    elif done_brush:
        raise SystemExit('scriptmover: %s matches both trains and converted walls; convert one group at a time' % movers)
    names = sorted(m.name(e) for e in trains); low = [n.lower() for n in names]
    # path: from the first train (all trains of one group share it)
    first = K(m, trains[0], 'target', 'scriptmover_path', '')
    others = sorted({m.name(t) for t in trains if K(m, t, 'target', 'scriptmover_path', '').lower() != first.lower()})
    if others:
        raise SystemExit('scriptmover: the movers do not share one path (%s starts at %r; %s do not). Convert each path\'s movers in its '
                         'own run, each with its own --script name and its own copy of the .js' % (m.name(trains[0]), first, ', '.join(others)))
    chain = path_chain(m, first)
    if len(chain) < 2: raise SystemExit('scriptmover: %s has no path_track chain from %r' % (names[0], first))
    if len(chain) > 2: c.log.append('scriptmover: WARNING path has %d corners; the script runs a straight line from the first to the last' % len(chain))
    h = float(K(m, trains[0], 'height', 'scriptmover_height'))
    a = [m.origin(chain[0])[k] + (h if k == 2 else 0) for k in range(3)]
    b = [m.origin(chain[-1])[k] + (h if k == 2 else 0) for k in range(3)]
    length = sum((b[k] - a[k]) ** 2 for k in range(3)) ** 0.5
    if length < 1: raise SystemExit('scriptmover: path %s -> %s has no length' % (m.name(chain[0]), m.name(chain[-1])))
    d = [(b[k] - a[k]) / length for k in range(3)]
    for t in trains:
        if m.cls(t) in TRAINS and not int(float(m.P(t, 'spawnflags', '0') or 0)) & 16:
            yaw = m.g(t, b'angles', [0, 0, 0])[1]
            if abs(((math.degrees(math.atan2(d[1], d[0])) - yaw) + 180) % 360 - 180) > 1:
                c.log.append('scriptmover: WARNING %s is not Fixed Orientation and does not face its path: CS:GO turned it, the script will not' % m.name(t))
    # one table entry per name: walls that share a name must be the same wall (several copies of one template are fine)
    pieces = {}
    for e in trains:
        n = m.name(e); ps = pieces_of(m, e, c)
        if n in pieces and pieces[n] != ps:
            raise SystemExit('scriptmover: two different movers are both named %r (%s). Give them different names in Hammer (and update '
                             'the outputs that name them) or convert them in separate runs' % (n, ', '.join(label(m, x) for x in trains if m.name(x) == n)))
        pieces[n] = ps
    names = sorted(pieces); low = [n.lower() for n in names]
    allp = [p for ps in pieces.values() for p in ps]
    box = ([min(p['mins'][k] for p in allp) for k in range(3)], [max(p['maxs'][k] for p in allp) for k in range(3)])
    kill_at = kill_distance(m, low, a, d, box, length, c)
    if kill_at_override is not None:
        kill_at = min(float(kill_at_override), length); c.log.append('scriptmover: removal distance set by --kill-at: %.1f' % kill_at)
    elif kill_at >= length:
        c.log.append('scriptmover: no kill trigger found that filters on the movers\' names: walls are removed at the path end (%.1f u); '
                     'pass --kill-at <units along the path> if the map removes them earlier some other way' % length)
    speed = {m.name(e): r(float(K(m, e, 'speed', 'scriptmover_speed'))) for e in trains}          # Initial Speed (0 = stands still)
    max_speed = {m.name(e): r(float(K(m, e, 'startspeed', 'scriptmover_maxspeed'))) for e in trains}  # Max Speed: SetSpeedReal clamps to it
    table = {'names': names, 'pathStart': m.name(chain[0]), 'pathEnd': m.name(chain[-1]), 'start': [r(x) for x in a], 'end': [r(x) for x in b],
             'height': r(h), 'killAt': r(kill_at), 'speed': speed, 'maxSpeed': max_speed, 'speeds': None, 'pieces': pieces}
    if refresh:
        table['speeds'] = sorted({int(round(float(re.sub(r'^WallSpeed_', '', m.conn_tuple(cn)[3]))))
                                  for _, cn in m.all_conns() if m.conn_tuple(cn)[1] == script and m.conn_tuple(cn)[3].startswith('WallSpeed_')}) or [200]
        c.log.append('scriptmover: table refreshed: path %s -> %s (%.1f u, removed at %.1f)' % (m.name(chain[0]), m.name(chain[-1]), length, kill_at))
        return table

    # moversolid's twins and what pointed at them
    twins = {n + '_solid' for n in low}
    had_twin = set()
    for e in list(m.entities()):
        if (m.name(e) or '').lower() in twins and m.cls(e) == 'func_brush':
            had_twin.add(m.name(e).lower()[:-len('_solid')])
            m.remove_node(e); c.log.append('scriptmover: removed moversolid twin %s' % m.name(e))
    for t in m.by_class('point_template'):
        for i in range(1, 65):
            k = 'Template%02d' % i
            if (m.P(t, k, '') or '').lower() in twins: m.setp(t, k, '')
    end_name = m.name(chain[-1]).lower()

    mx_all = max(max_speed.values()) if max_speed else 0
    speeds = set(); killers = set(); twins_out = []; n_speed = n_kill = 0
    for e in m.entities():
        arr = dmx.geta(m.E[e], b'connectionsData')
        if not arr: continue
        keep = []
        for ci in arr[2]:
            cn = m.E[ci]; o, tgt, inp, p, dl, times = m.conn_tuple(cn)
            tl = tgt.lower()
            if tl in twins: continue
            if (m.name(e) or '').lower() == end_name and (o, tl, inp.lower()) == ('OnPass', '!activator', 'kill'): continue
            hits = [n for n in low if name_matches(tgt, n)]
            if hits and inp.lower() == 'setspeedreal':
                try: sp = float(p or 0)
                except ValueError:
                    c.log.append('scriptmover: WARNING bad SetSpeedReal %r on %s (left as is)' % (p, m.name(e))); keep.append(ci); continue
                sp = int(round(min(sp, mx_all) if mx_all > 0 else sp)); speeds.add(sp)
                dmx.set_(cn, b'targetName', dmx.T_STR, script.encode()); dmx.set_(cn, b'inputName', dmx.T_STR, b'RunScriptInput')
                dmx.set_(cn, b'overrideParam', dmx.T_STR, ('WallSpeed_%d' % sp).encode()); n_speed += 1
            elif hits and inp.lower() in ('setspeed', 'setspeeddir', 'setspeeddiraccel', 'stop', 'startforward', 'startbackward', 'reverse', 'toggle'):
                c.log.append('scriptmover: WARNING %s %s -> %s %s is not handled by the script (left as is)' % (m.name(e), o, tgt, inp))
            elif hits and inp.lower() in ('kill', 'killhierarchy', 'alpha', 'color', 'enable', 'disable', 'toggle'):
                # the script renames adopted walls <name>_live<n>: the same output to those, the original stays for unadopted ones
                if not tgt.endswith('*'): twins_out.append((e, o, tgt + '_live*', inp, p, dl, times))
                if inp.lower() in ('kill', 'killhierarchy'): killers.add((e, o, dl, times)); n_kill += 1
            elif hits:
                c.log.append('scriptmover: WARNING %s %s -> %s %s is not handled by the script (left as is)' % (m.name(e), o, tgt, inp))
            keep.append(ci)
        arr[2][:] = keep
    for e, o, tgt, inp, p, dl, times in twins_out:
        if not any(m.conn_tuple(cn)[:5] == (o, tgt, inp, p, dl) for cn in m.conns(e)):
            m.add_conn(e, o, tgt, inp, p, dl, times)
    for e, o, dl, times in killers:
        if not any(m.conn_tuple(cn)[:5] == (o, script, 'RunScriptInput', 'KillWalls', dl) for cn in m.conns(e)):
            m.add_conn(e, o, script, 'RunScriptInput', param='KillWalls', delay=dl, times=times)
    for t in trains:
        for cn in m.conns(t):
            c.log.append('scriptmover: WARNING %s output %s is a train output; a func_brush never fires it' % (m.name(t), m.conn_tuple(cn)[0]))

    spawners = []
    for t in m.by_class('point_template'):
        if any((m.P(t, 'Template%02d' % i, '') or '').lower() in low for i in range(1, 65)):
            spawners.append(m.name(t))
            if not any(m.conn_tuple(cn)[:4] == ('OnEntitySpawned', script, 'RunScriptInput', 'WallSpawned') for cn in m.conns(t)):
                m.add_conn(t, 'OnEntitySpawned', script, 'RunScriptInput', 'WallSpawned', 0.0)

    for e in trains:
        props = m.props(e); n = m.name(e)
        m.setp(e, 'scriptmover_path', m.P(e, 'target', '') or ''); m.setp(e, 'scriptmover_height', str(h))
        m.setp(e, 'scriptmover_speed', str(speed[n])); m.setp(e, 'scriptmover_maxspeed', str(max_speed[n]))
        for k in TRAIN_KEYS: dmx.delete(props, k.encode())
        m.setp(e, 'classname', 'func_brush'); m.setp(e, 'Solidity', '1'); m.setp(e, 'solidbsp', '0'); m.setp(e, 'spawnflags', '2')
        m.setp(e, 'StartDisabled', '0')
        # moversolid hid the train and drew its twin: draw the wall again. Otherwise keep the train's own render settings.
        if n.lower() in had_twin and (m.P(e, 'rendermode', '') or '') in ('kRenderNone', '10'): m.setp(e, 'rendermode', 'kRenderNormal')
        for ms in meshes(m, e):   # never solid: no collision at all, the script does it
            dmx.set_(m.E[ms], b'physicsType', dmx.T_STR, b'none')

    ex = by_name(m, script)
    if ex and (m.cls(ex[0]) != 'point_script' or (m.P(ex[0], 'cs_script', '') or '') != cs_script):
        c.log.append('scriptmover: WARNING %s exists as %s cs_script=%r' % (script, m.cls(ex[0]), m.P(ex[0], 'cs_script')))
        if m.cls(ex[0]) == 'point_script': m.setp(ex[0], 'cs_script', cs_script)
    if not ex:
        anchor = m.origin(chain[0])
        m.new_entity('point_script', [anchor[0], anchor[1], anchor[2] - 64], {'targetname': script, 'cs_script': cs_script})
        c.log.append('scriptmover: added point_script %s (%s)' % (script, cs_script))
    c.log.append('scriptmover: %d movers -> never-solid func_brush (%s); %d speed outputs -> WallSpeed_%s; %d kill outputs; templates %s; '
                 'path %s -> %s (%.1f u, removed at %.1f)' % (len(trains), ', '.join(names), n_speed, '/'.join(str(s) for s in sorted(speeds)),
                 n_kill, ', '.join(spawners), m.name(chain[0]), m.name(chain[-1]), length, kill_at))
    table['speeds'] = sorted(speeds) or [200]
    return table


def write_js(path, table):
    s = open(path, encoding='utf-8', newline='').read()
    if BEGIN not in s or END not in s or s.index(END) < s.index(BEGIN):
        raise SystemExit('scriptmover: %s has no %s ... %s block' % (path, BEGIN, END))
    nl = '\r\n' if '\r\n' in s else '\n'
    i, j = s.index(BEGIN), s.index(END)
    body = 'const MOVER = ' + json.dumps(table, separators=(', ', ': ')) + ';' + nl
    body = re.sub(r'(\{"mins")', lambda mt: nl + '    ' + mt.group(1), body)   # one piece a line
    s = s[:i] + BEGIN + nl + body + s[j:]
    open(path, 'w', encoding='utf-8', newline='').write(s)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('vmap'); ap.add_argument('out')
    ap.add_argument('--movers', required=True, help='comma-separated name patterns (wildcards, any case), e.g. "wall_*,hitw_train?"')
    ap.add_argument('--kill-at', type=float, help='distance along the path where the walls are removed (default: where they touch their kill trigger, else the path end)')
    ap.add_argument('--script', required=True); ap.add_argument('--cs-script', required=True); ap.add_argument('--js', required=True)
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args(argv)
    m = V.Map(a.vmap); c = types.SimpleNamespace(log=[])
    table = run(m, c, a.movers, a.script, a.cs_script, a.kill_at)
    print('\n'.join(c.log))
    if not table: return 1
    if a.dry_run:
        print(json.dumps(table)[:2000]); return 0
    print('pruned %d orphaned elements' % m.prune())
    print('saved %d bytes -> %s' % (m.save(a.out), a.out))   # the map first: if it can't be saved, the script keeps its old table
    write_js(a.js, table); print('table -> %s' % a.js)
    return 0


if __name__ == '__main__':
    sys.exit(main())
