"""Moving brush entities trap players in CS2: make the mover non-solid and give it a solid func_brush twin parented to it.

Technique from skink52 (5 Dec 2026): CS2 movers (func_tracktrain, func_tanktrain, func_door, func_movelinear, ...) catch players and leave
them stuck inside. A func_brush covering the same shape, parented to the mover, is the solid part instead and doesn't trap them.

For each mover matched by --movers (fnmatch on targetname, case-insensitive):
- a func_brush `<mover><suffix>` (default `_solid`) gets deep copies of the mover's meshes, Solidity "Always Solid", parentname = the mover;
- --draw brush (default): the brush draws the meshes, the mover is set kRenderNone; --draw mover: the mover keeps drawing and the
  brush's copies are toolsnodraw (collision only);
- the mover is made non-solid: trains (func_tracktrain / func_tanktrain) get spawnflag 8 "Passable"; other classes get their meshes'
  physicsType set to "none" (they still move and fire outputs);
- a point_template that lists the mover lists the brush too (so ForceSpawn spawns the pair, parent link intact);
- every output aimed at the mover by exact name with Kill / KillHierarchy / Enable / Disable / Toggle / SetParent / ClearParent /
  Alpha / Color is copied to the brush (Kill on a parent also kills children; the copy is belt and braces);
- --onpass-kill PATH: the path_track PATH gets `OnPass -> !activator Kill`, for maps whose trigger used to kill the (formerly solid)
  train at the end of its path: a non-solid train may no longer touch that trigger;
- --runtime-parent: leave parentname empty and parent at spawn instead (point_template OnEntitySpawned, else port_logic_auto
  OnMapSpawn/OnMultiNewRound -> SetParent), the fallback for movers whose parented func_brush won't render/Enable
  (docs/reference/cs2-gotchas.md: func_rotating, ttt_minecraft's doors).

Status: DOES NOT WORK (skink52, in game 19 Dec 2026, ba_jail_seaside's hole-in-the-wall). Kept for the record; use scriptmover.py
(the script moves the wall and does the collision) instead.

  python moversolid.py <map.vmap> <out.vmap> --movers "movingwall_wall*" [--draw brush|mover] [--suffix _solid]
                       [--onpass-kill movingwall_path2] [--runtime-parent] [--dry-run]
Back the map up first (docs/reference/file-safety.md); <out> may be the same path.
"""
import argparse, fnmatch, random, sys, types
import dmx
import vmapedit as V

NODRAW = b'materials/tools/toolsnodraw.vmat'
TRAINS = ('func_tracktrain', 'func_tanktrain')
MIRROR = {'kill', 'killhierarchy', 'enable', 'disable', 'toggle', 'setparent', 'clearparent', 'alpha', 'color'}


def meshes(m, e): return [ch for ch in m.children(e) if m.type(ch) == b'CMapMesh']


def make_nonsolid(m, e):
    if m.cls(e) in TRAINS:
        sf = int(float(m.P(e, 'spawnflags', '0') or 0))
        m.setp(e, 'spawnflags', str(sf | 8))
        return 'Passable flag'
    for ms in meshes(m, e):
        dmx.set_(m.E[ms], b'physicsType', dmx.T_STR, b'none')
    return 'mesh physicsType none'


def attach_runtime(m, mover, brush, templates):
    """parent at spawn: from the template that spawns the pair, else from port_logic_auto"""
    if templates:
        for t in templates:
            m.add_conn(t, 'OnEntitySpawned', brush, 'SetParent', mover, 0.0)
        return
    la = [e for e in m.by_class('logic_auto') if m.name(e) == 'port_logic_auto']
    la = la[0] if la else m.new_entity('logic_auto', m.origin(m.entities()[0]), {'targetname': 'port_logic_auto', 'spawnflags': '0'})
    for out in ('OnMapSpawn', 'OnMultiNewRound'):
        m.add_conn(la, out, brush, 'SetParent', mover, 0.0)


def run(m, c, movers, draw='brush', suffix='_solid', onpass_kill=None, runtime_parent=False):
    pats = [p.strip().lower() for p in movers.split(',') if p.strip()]
    targets = [e for e in m.entities() if m.name(e) and any(fnmatch.fnmatch(m.name(e).lower(), p) for p in pats)
               and meshes(m, e) and not m.name(e).lower().endswith(suffix.lower())]
    taken = {m.name(e).lower() for e in m.entities() if m.name(e)}
    tmpl = [e for e in m.by_class('point_template')]
    done = []
    for mv in targets:
        name = m.name(mv); bname = name + suffix
        if bname.lower() in taken:
            c.log.append('moversolid: %s skipped, %s already exists' % (name, bname)); continue
        b = m.new_entity('func_brush', m.origin(mv), {
            'targetname': bname, 'parentname': '' if runtime_parent else name, 'Solidity': '2', 'solidbsp': '0', 'spawnflags': '2',
            'StartDisabled': '0', 'rendermode': 'kRenderNormal', 'renderamt': m.P(mv, 'renderamt', '255') or '255',
            'rendercolor': m.P(mv, 'rendercolor', '255 255 255') or '255 255 255', 'disableshadows': m.P(mv, 'disableshadows', '0') or '0',
            'disablereceiveshadows': m.P(mv, 'disablereceiveshadows', '0') or '0'}, angles=m.g(mv, b'angles', [0, 0, 0]))
        kids = dmx.geta(m.E[b], b'children')[2]
        for ms in meshes(m, mv):
            j = m.import_subtree(m, ms, {}, [m.next_node_id()])
            if m.g(j, b'referenceID') is not None:  # a copy must not share the original's Hammer reference id
                dmx.set_(m.E[j], b'referenceID', dmx.T_U64, random.getrandbits(63))
            if draw == 'mover':
                md = m.g(j, b'meshData'); mats = m.g(md, b'materials') or []
                dmx.set_(m.E[md], b'materials', dmx.ARR + dmx.T_STR, [NODRAW] * max(1, len(mats)))
            kids.append(j)
        how = make_nonsolid(m, mv)
        if draw == 'brush': m.setp(mv, 'rendermode', 'kRenderNone')
        # templates that spawn the mover spawn the brush too
        spawners = []
        for t in tmpl:
            keys = ['Template%02d' % i for i in range(1, 65)]
            vals = [m.P(t, k, '') or '' for k in keys]
            if any(v.lower() == name.lower() for v in vals):
                free = next((k for k, v in zip(keys, vals) if not v), None)
                if free: m.setp(t, free, bname); spawners.append(t)
                else: c.log.append('moversolid: WARNING %s full, %s not added' % (m.name(t), bname))
        # outputs aimed at the mover by exact name that change its existence / visibility / parent
        for e, cn in list(m.all_conns()):
            o, tgt, inp, p, dl, times = m.conn_tuple(cn)
            if tgt.lower() == name.lower() and inp.lower() in MIRROR:
                m.add_conn(e, o, bname, inp, p, dl, times)
        if runtime_parent: attach_runtime(m, name, bname, spawners)
        taken.add(bname.lower()); done.append('%s (%s, %d meshes%s)' % (name, how, len(kids), ', template ' + ','.join(m.name(t) for t in spawners) if spawners else ''))
    if onpass_kill:
        pt = [e for e in m.by_class('path_track') if m.name(e).lower() == onpass_kill.lower()]
        if pt:
            if not any(m.conn_tuple(cn)[:3] == ('OnPass', '!activator', 'Kill') for cn in m.conns(pt[0])):
                m.add_conn(pt[0], 'OnPass', '!activator', 'Kill', '', 0.0)
        else: c.log.append('moversolid: WARNING path_track %s not found' % onpass_kill)
    c.log.append('moversolid: %d movers made non-solid with a solid func_brush twin `<name>%s` (%s, draws: %s): %s' % (
        len(done), suffix, 'SetParent at spawn' if runtime_parent else 'parentname in map', draw, '; '.join(done)))
    return len(done)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('vmap'); ap.add_argument('out')
    ap.add_argument('--movers', required=True, help='comma-separated targetname patterns (fnmatch)')
    ap.add_argument('--draw', choices=('brush', 'mover'), default='brush')
    ap.add_argument('--suffix', default='_solid')
    ap.add_argument('--onpass-kill')
    ap.add_argument('--runtime-parent', action='store_true')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args(argv)
    m = V.Map(a.vmap); c = types.SimpleNamespace(log=[])
    n = run(m, c, a.movers, a.draw, a.suffix, a.onpass_kill, a.runtime_parent)
    print('\n'.join(c.log))
    if n and not a.dry_run:
        print('saved %d bytes -> %s' % (m.save(a.out), a.out))
    return 0 if n else 1


if __name__ == '__main__':
    sys.exit(main())
