"""Script-moved movers: CS2 moving brush entities trap players, so the mover becomes a never-solid func_brush the script moves and collides.

CS2 movers (func_tracktrain / func_tanktrain) catch players and leave them stuck inside. The parented func_brush fix (moversolid.py) did not
work in game (skink52, 19 Dec 2026). This tool does the map half of the replacement; the script half (moving each mover along its path,
pushing and blocking players, letting them through holes) is tools/scriptmover.js, the template you copy into the addon.

For each func_tracktrain / func_tanktrain matched by --movers (fnmatch on targetname, case-insensitive):
- its meshes become collision pieces in the script's table, relative to the entity origin (tools/moverhull.py does the geometry): an
  axis-aligned box is a box piece {mins, maxs}; a wedge, a rotated block or any other closed convex mesh is one convex piece {mins, maxs,
  verts}; a closed mesh that isn't convex (a hole of any shape cut through a wall, an arch, an L) is cut into convex pieces that fill
  exactly the same space. A mesh with faces missing uses its convex hull if it is convex, else its bounding box, with a WARNING. A mesh
  needing over 64 pieces is simplified, with a WARNING. The log says what each mesh that isn't a box became;
- it becomes a func_brush, Solidity Never Solid, drawn (train keys dropped, kept as the `scriptmover_train` breadcrumb); it keeps its name,
  meshes, outputs and point_template;
- movers are grouped by path (the path_track their `target` names); one script handles every group. A path is the path_track chain from
  there (corners are fine); it is a loop if the chain closes. A disabled path_track ends the path (Source treats it as a dead end); a
  path_track's New Train Speed, Teleport and Disable Train flags, and its OnPass / OnTeleport outputs, go into the table (a func_brush
  passes no path_track, so the script fires them: train inputs aimed at !activator or a mover run in the script, other outputs it fires);
- the train's own outputs (OnStart, OnNextPoint, OnArrivedAtDestinationNode) go into the table for the script to fire;
- outputs aimed at a mover (exact name or a wildcard that matches it) with a train input become `<script> RunScriptInput <name>`, the
  name listed in the table with what it does: SetSpeedReal X on all the movers is `WallSpeed_X` (as before), anything else
  `<Input>[_<value>][_<target>]` (the target left off when it covers all the movers), e.g. `Reverse_lift_a`, `SetSpeed_0p5`.
  Handled: SetSpeed, SetSpeedReal, SetSpeedDir, SetSpeedDirAccel, SetSpeedForwardModifier, SetMaxSpeed, Stop, Resume, StartForward,
  StartBackward, Toggle, Reverse, TeleportToPathTrack, MoveToPathNode, MoveToPathNodeBackward.
  Kill / KillHierarchy get a twin aimed at `<name>_live*` (the script renames a mover `<name>_live<n>` when it adopts it) and also send the
  script `KillWalls` (all the movers) or `Kill_<target>`; Alpha / Color / Enable / Disable get the `_live*` twin too; anything else aimed
  at a mover is reported;
- every point_template that spawns it sends `OnEntitySpawned -> <script> RunScriptInput WallSpawned`; those names are listed as templated
  (removed at a round restart; a mover placed in the map is reset to its path start instead);
- a moversolid twin `<name>_solid` is removed, with the template slots and outputs that named it, and (only where there was a twin) the end
  path_track's `OnPass -> !activator Kill` that moversolid added.
Then a point_script `<script>` (cs_script = --cs-script) is added if missing (its `scriptmover_inputs` key keeps the input list for reruns),
and the table between `// @scriptmover-begin` and `// @scriptmover-end` in --js is rewritten: per group the names, the path_tracks, the
removal distance (where a mover used to touch a kill trigger that filters on the movers' names and Kills !activator; none = it stops at the
end of its path, as in Source), each train's speeds, flags and outputs, and the pieces; and the inputs.
A rerun on a converted map refreshes the table (pieces, paths, outputs) and converts only outputs aimed at the movers that are new
since the last run (wiring already done is left as it is).

  python scriptmover.py <map.vmap> <out.vmap> --movers "movingwall_wall*" --script movingwall_script
                        --cs-script scripts/movingwall.vjs --js <scriptmover.js copy> [--kill-at U] [--dry-run]
Names are the map's own: find them with `mapdigest.py <map> --class func_tracktrain` (and func_tanktrain); --movers takes several
patterns (comma-separated, wildcards, any case). An unnamed train must be named first (Hammer, or vmapedit). Two different movers sharing
one name are refused with what to do. --js must be a copy of tools/scriptmover.js (it takes the version 2 table); the older one-path
script ports/ba_jail_seaside/scripts/movingwall.js is refused, and so is a copy from before convex pieces when the table has any (both
before the map is saved).
Back the map up first (docs/reference/file-safety.md); <out> may be the same path. Status: the one-way case is in-game verified on a listen
server (skink52, ba_jail_seaside, 19 Dec 2026, with the older script); reversing, loops, corners, the inputs and outputs, several paths and
convex pieces are unit tested and simulated only (tools/tests/test_scriptmover.py, tools/tests/scriptmover_sim.mjs; in-game test map for
slopes, ramps and holes: tools/tests/make_ramp_test.py). How-to: docs/porting/scripted-movers.md.
"""
import argparse, fnmatch, json, math, re, sys, types
import dmx
import moverhull as MH
import vmapedit as V

TRAINS = ('func_tracktrain', 'func_tanktrain')
TRAIN_KEYS = ('target', 'speed', 'startspeed', 'orientationtype', 'height', 'velocitytype', 'wheels', 'bank', 'dmg', 'volume',
              'MoveSound', 'MovePingSound', 'StartSound', 'StopSound', 'ManualSpeedChanges', 'ManualAccelSpeed', 'ManualDecelSpeed',
              'ManualTurnRate', 'MoveSoundMinPitch', 'MoveSoundMaxPitch', 'MoveSoundMinTime', 'MoveSoundMaxTime', 'velocity')
# train inputs the script runs (lower case -> the script's command name)
TRAIN_INPUTS = {k.lower(): k for k in ('SetSpeed', 'SetSpeedReal', 'SetSpeedDir', 'SetSpeedDirAccel', 'SetSpeedForwardModifier', 'SetMaxSpeed',
                                       'Stop', 'Resume', 'StartForward', 'StartBackward', 'Toggle', 'Reverse', 'TeleportToPathTrack',
                                       'MoveToPathNode', 'MoveToPathNodeBackward')}
KILLS = ('kill', 'killhierarchy')
TWIN_INPUTS = ('alpha', 'color', 'enable', 'disable')
TRAIN_OUTPUTS = ('OnStart', 'OnNextPoint', 'OnNext', 'OnArrivedAtDestinationNode')
NODE_OUTPUTS = ('OnPass', 'OnTeleport')
PATH_DISABLED, PATH_DISABLE_TRAIN, PATH_TELEPORT = 0x1, 0x8, 0x10
BEGIN, END = '// @scriptmover-begin', '// @scriptmover-end'
MAX_PIECES = 150   # a mover with more than this gets a warning: every piece is tested against every player near it, every tick


def meshes(m, e): return [ch for ch in m.children(e) if m.type(ch) == b'CMapMesh']
def r(x): return round(float(x), 2)
def fnum(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d


def mesh_faces(m, ms):
    """a CMapMesh's faces as world-space corner loops, outward (node origin, angles and scales applied; a mirroring scale is turned back)"""
    md = m.g(ms, b'meshData')
    if md is None: return []
    dest, nxt, first, vdi = (m.g(md, k) or [] for k in (b'edgeVertexIndices', b'edgeNextIndices', b'faceEdgeIndices', b'vertexDataIndices'))
    pts = m.mesh_points(ms); sc = m.g(ms, b'scales', [1, 1, 1]); out = []
    for h0 in first:
        loop = []; h = h0
        for _ in range(len(dest)):
            loop.append(pts[vdi[dest[h]]]); h = nxt[h]
            if h == h0: break
        out.append(loop[::-1] if sc[0] * sc[1] * sc[2] < 0 else loop)
    return out


def convex_piece(corners):
    """a table entry for a convex solid: its corners to 3 decimals, in a fixed order, and their bounds"""
    vs = sorted({tuple(round(float(x), 3) + 0.0 for x in p) for p in corners})
    return {'mins': [min(p[k] for p in vs) for k in range(3)], 'maxs': [max(p[k] for p in vs) for k in range(3)], 'verts': [list(p) for p in vs]}


def pieces_of(m, e, c, convex=False):
    """a mover's meshes as table pieces. convex=False: boxes only, a mesh that isn't one as its bounding box (tools/trainpush.js reads no verts)"""
    o = m.origin(e); out = []
    def say(s):
        if s not in c.log: c.log.append(s)    # copies of one template say the same
    for i, ms in enumerate(meshes(m, e)):
        pts = m.mesh_points(ms)
        if not pts: continue
        lo = [min(p[k] for p in pts) for k in range(3)]; hi = [max(p[k] for p in pts) for k in range(3)]
        box = {'mins': [r(lo[k] - o[k]) for k in range(3)], 'maxs': [r(hi[k] - o[k]) for k in range(3)]}
        if len(pts) == 8 and all(any(abs(p[k] - b[k]) < 0.05 for b in (lo, hi)) for p in pts for k in range(3)):
            out.append(box); continue         # a plain box: the in-game verified case
        if not convex:
            c.log.append('scriptmover: WARNING %s has a mesh that is not a box (%d verts): its bounding box is used' % (m.name(e), len(pts)))
            out.append(box); continue
        what = '%s mesh %d (%d verts)' % (m.name(e), i + 1, len(pts))
        res = MH.pieces([[[p[k] - o[k] for k in range(3)] for p in f] for f in mesh_faces(m, ms)])
        if res.kind == 'bounds' or not res.pieces:
            say('scriptmover: WARNING %s is not a box, %s' % (what, res.note)); out.append(box); continue
        if len(res.pieces) == 1 and res.pieces[0].box and not res.warn:
            say('scriptmover: %s: a box%s' % (what, ' (%s)' % res.note if res.note else '')); out.append(box); continue
        nb = 0
        for p in res.pieces:
            if p.box: nb += 1; out.append({'mins': [round(x, 3) + 0.0 for x in p.corners[0]], 'maxs': [round(x, 3) + 0.0 for x in p.corners[1]]})
            else: out.append(convex_piece(p.corners))
        n = len(res.pieces)
        say('scriptmover: %s%s: %d convex piece%s%s%s' % ('WARNING ' if res.warn else '', what, n, '' if n == 1 else 's',
                                                          ' (%d of them boxes)' % nb if nb else '', '; ' + res.note if res.note else ''))
    if len(out) > MAX_PIECES:
        say('scriptmover: WARNING %s has %d collision pieces (over %d): the script tests each one against every player near it; simplify its '
            'meshes' % (m.name(e), len(out), MAX_PIECES))
    return out


def same_pieces(a, b):
    """the same mover twice? Plain boxes (2 decimals) must match to the digit; cut meshes (3 decimals) allow the float noise of copies placed at
    different spots"""
    if a == b: return True
    if len(a) != len(b): return False
    tol = 0.02 if any('verts' in p for p in a) else 0.005
    near = lambda x, y: all(abs(x[k] - y[k]) <= tol for k in range(3))
    def same(p, q):
        if not (near(p['mins'], q['mins']) and near(p['maxs'], q['maxs']) and ('verts' in p) == ('verts' in q)): return False
        return 'verts' not in p or (len(p['verts']) == len(q['verts']) and all(any(near(v, w) for w in q['verts']) for v in p['verts']))
    left = list(b)
    for p in a:
        k = next((i for i, q in enumerate(left) if same(p, q)), None)
        if k is None: return False
        left.pop(k)
    return True


def by_name(m, n):
    return [e for e in m.entities() if (m.name(e) or '').lower() == n.lower()]


def name_matches(target, name):
    t = target.lower(); n = name.lower()
    return t == n or (t.endswith('*') and n.startswith(t[:-1]))


def path_chain(m, first, c=None):
    """the path_tracks from `first` along their targets; (chain, loop). Stops before a disabled path_track (Source: a dead end)."""
    chain = []; seen = {}; cur = first; loop = False
    while cur:
        if cur.lower() in seen:
            loop = seen[cur.lower()] == 0
            if not loop and c: c.log.append('scriptmover: WARNING path from %s runs into a loop at %s; the path stops there' % (first, cur))
            break
        e = by_name(m, cur)
        if not e: break
        if int(fnum(m.P(e[0], 'spawnflags', '0'))) & PATH_DISABLED:
            if c: c.log.append('scriptmover: WARNING path_track %s starts disabled: the path ends before it (enabling it later is not handled)' % cur)
            break
        seen[cur.lower()] = len(chain); chain.append(e[0])
        if c and (m.P(e[0], 'altpath', '') or ''):
            c.log.append('scriptmover: WARNING path_track %s has an alternate path (%s): only the main path is followed' % (cur, m.P(e[0], 'altpath')))
        cur = m.P(e[0], 'target', '') or ''
    return chain, loop and len(chain) > 2


def kill_distance(m, movers_lower, pts, box, c):
    """distance along the path (a list of points) where the mover's box first touches a kill trigger that filters on the movers' names"""
    best = None
    filters = {m.name(f).lower(): (m.P(f, 'filtername', '') or '') for f in m.by_class('filter_activator_name') if m.name(f)}
    for t in m.by_class('trigger_multiple', 'trigger_once'):
        if not any(m.conn_tuple(cn)[1].lower() == '!activator' and m.conn_tuple(cn)[2].lower() in KILLS for cn in m.conns(t)):
            continue
        pat = filters.get((m.P(t, 'filtername', '') or '').lower())
        if not pat or not any(fnmatch.fnmatch(n, pat.lower()) for n in movers_lower): continue
        b = m.bounds(t)
        if not b: continue
        hit = None; s0 = 0.0
        for a, z in zip(pts, pts[1:]):
            L = math.dist(a, z); s = 0.0
            while s <= L and hit is None:
                p = [a[k] + (z[k] - a[k]) * (s / L if L else 0) for k in range(3)]
                if all(p[k] + box[1][k] >= b[0][k] and p[k] + box[0][k] <= b[1][k] for k in range(3)): hit = s0 + s
                s += 0.5
            if hit is not None: break
            s0 += L
        c.log.append('scriptmover: kill trigger %s at %.1f along the path' % (m.name(t) or '(unnamed)', -1 if hit is None else hit))
        if hit is not None and (best is None or hit < best): best = hit
    return best


def crumb(m, e):
    """the train's keys: from the train, or the breadcrumb a converted mover keeps"""
    if m.cls(e) in TRAINS:
        d = {k: m.P(e, k, None) for k in TRAIN_KEYS + ('spawnflags',)}
        return {k: v for k, v in d.items() if v not in (None, '')}
    try: d = json.loads(m.P(e, 'scriptmover_train', '') or '{}')
    except ValueError: d = {}
    if not d:   # converted by the first version of this tool
        d = {'target': m.P(e, 'scriptmover_path', ''), 'height': m.P(e, 'scriptmover_height', '0'), 'speed': m.P(e, 'scriptmover_speed', '0'),
             'startspeed': m.P(e, 'scriptmover_maxspeed', '0'), 'spawnflags': '16'}
    return d


def label(m, e):
    o = m.origin(e)
    return '%s (%s at %.0f %.0f %.0f)' % (m.name(e) or '(unnamed)', m.cls(e), o[0], o[1], o[2])


def out_entry(m, cn, low, c, where):
    """one output as a table entry: a train command (aimed at !activator / !self or a mover) or an output for the script to fire"""
    o, tgt, inp, p, dl, times = m.conn_tuple(cn)
    tl = tgt.lower(); il = inp.lower()
    e = {'target': tgt, 'value': p or '', 'delay': r(dl or 0), 'times': int(times if times is not None else -1)}
    mover = tl in ('!activator', '!self', '!caller') or any(name_matches(tgt, n) for n in low)
    if mover and (il in TRAIN_INPUTS or il in KILLS):
        e['cmd'] = TRAIN_INPUTS.get(il, 'Kill')
    else:
        if mover and tl.startswith('!') and il not in TWIN_INPUTS:
            c.log.append('scriptmover: WARNING %s %s -> %s %s: the script fires it on the func_brush, which may not take that input' % (where, o, tgt, inp))
        e['input'] = inp
    return o, e


def tag(s): return re.sub(r'[^A-Za-z0-9_]', '', s.replace('*', '_any').replace('.', 'p').replace('-', 'm'))


def input_name(cmd, value, target, all_movers, taken, action):
    v = ''
    if value not in (None, ''):
        f = fnum(value, None)
        v = '_' + (tag(('%g' % f)) if f is not None else tag(str(value)))
    base = cmd + v + ('' if all_movers else '_' + tag(target))
    name, k = base, 2
    while name in taken and taken[name] != action: name = '%s_%d' % (base, k); k += 1
    return name


def run(m, c, movers, script, cs_script, kill_at_override=None):
    pats = [p.strip().lower() for p in movers.split(',') if p.strip()]
    def wanted(e): return m.name(e) and any(fnmatch.fnmatch(m.name(e).lower(), p) for p in pats) and meshes(m, e)
    trains = [e for e in m.entities() if wanted(e) and m.cls(e) in TRAINS]
    done_brush = [e for e in m.entities() if wanted(e) and m.cls(e) == 'func_brush' and (m.P(e, 'scriptmover_train', '') or m.P(e, 'scriptmover_path', ''))]
    refresh = False
    if not trains:
        if not done_brush:
            c.log.append('scriptmover: no func_tracktrain (or converted mover) matches %s' % movers)
            return None
        trains = done_brush; refresh = True
        c.log.append('scriptmover: %d movers already converted: refreshing the table only' % len(trains))
    elif done_brush:
        raise SystemExit('scriptmover: %s matches both trains and converted movers; convert one group at a time' % movers)
    info = {id(e): crumb(m, e) for e in trains}
    T = lambda e: info[id(e)]

    # one table entry per name: movers that share a name must be the same mover (several copies of one template are fine)
    pieces = {}; path_of = {}
    for e in trains:
        n = m.name(e); ps = pieces_of(m, e, c, convex=True); pth = (T(e).get('target') or '').lower()
        if n in pieces and (not same_pieces(pieces[n], ps) or path_of[n] != pth):
            raise SystemExit('scriptmover: two different movers are both named %r (%s). Give them different names in Hammer (and update '
                             'the outputs that name them) or convert them in separate runs' % (n, ', '.join(label(m, x) for x in trains if m.name(x) == n)))
        pieces.setdefault(n, ps); path_of[n] = pth
    names = sorted(pieces); low = [n.lower() for n in names]
    first_of = {}
    for e in trains: first_of.setdefault(m.name(e), e)
    templated = set()
    spawner_of = {}
    for t in m.by_class('point_template'):
        for i in range(1, 65):
            v = (m.P(t, 'Template%02d' % i, '') or '').lower()
            if v in low: templated.add(names[low.index(v)]); spawner_of.setdefault(m.name(t), t)

    # groups: one per path
    groups = []; by_path = {}
    for n in names: by_path.setdefault(path_of[n], []).append(n)
    for pth, gnames in sorted(by_path.items()):
        e0 = first_of[gnames[0]]
        if not pth: raise SystemExit('scriptmover: %s has no path (no target path_track)' % gnames[0])
        chain, loop = path_chain(m, T(e0)['target'], c)
        if len(chain) < 2: raise SystemExit('scriptmover: %s has no path_track chain from %r' % (gnames[0], T(e0)['target']))
        hs = {r(fnum(T(first_of[n]).get('height'))) for n in gnames}
        if len(hs) > 1: c.log.append('scriptmover: WARNING movers on path %s have different heights %s: %s is used' % (pth, sorted(hs), sorted(hs)[0]))
        h = sorted(hs)[0]
        pts = [[m.origin(t)[k] + (h if k == 2 else 0) for k in range(3)] for t in chain]
        segs = list(zip(pts, pts[1:] + ([pts[0]] if loop else [])))
        length = sum(math.dist(a, b) for a, b in segs)
        if length < 1: raise SystemExit('scriptmover: path %s has no length' % m.name(chain[0]))
        if len(chain) > 2: c.log.append('scriptmover: path %s: %d path_tracks%s' % (m.name(chain[0]), len(chain), ', a loop' if loop else ''))
        if any(abs(b[2] - a[2]) > 1 for a, b in segs):
            c.log.append('scriptmover: WARNING path %s goes up or down: vertical movement is not tested (a player standing on a mover is not carried up)' % m.name(chain[0]))
        for n in gnames:
            t = first_of[n]
            if int(fnum(T(t).get('spawnflags'))) & 16: continue
            yaws = {round(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))) % 360 for a, b in segs if math.dist(a[:2], b[:2]) > 1}
            yaw = m.g(t, b'angles', [0, 0, 0])[1]
            if len(yaws) > 1 or any(abs(((y - yaw) + 180) % 360 - 180) > 1 for y in yaws):
                c.log.append('scriptmover: WARNING %s is not Fixed Orientation and its path turns or does not face it: CS:GO turned it, the script will not' % n)
        nodes = []
        for i, t in enumerate(chain):
            fl = int(fnum(m.P(t, 'spawnflags', '0')))
            out = {}
            for cn in m.conns(t):
                o = m.conn_tuple(cn)[0]
                if o not in NODE_OUTPUTS: continue
                o, e = out_entry(m, cn, low, c, m.name(t))
                out.setdefault(o, []).append(e)
            nodes.append({'name': m.name(t), 'pos': [r(x) for x in pts[i]], 'speed': r(fnum(m.P(t, 'speed', '0'))),
                          'teleport': bool(fl & PATH_TELEPORT) and i > 0, 'disableTrain': bool(fl & PATH_DISABLE_TRAIN), 'out': out})
        allp = [p for n in gnames for p in pieces[n]]
        box = ([min(p['mins'][k] for p in allp) for k in range(3)], [max(p['maxs'][k] for p in allp) for k in range(3)]) if allp else ([0] * 3, [0] * 3)
        kill_at = kill_distance(m, [n.lower() for n in gnames], pts + ([pts[0]] if loop else []), box, c)
        if kill_at_override is not None:
            kill_at = min(float(kill_at_override), length); c.log.append('scriptmover: removal distance set by --kill-at: %.1f' % kill_at)
        elif kill_at is None:
            c.log.append('scriptmover: path %s: no kill trigger filters on these movers: they %s' % (
                m.name(chain[0]), 'loop' if loop else 'stop at the end of the path (as in Source), unless an output removes them'))
        train = {}
        for n in gnames:
            k = T(first_of[n]); tout = {}
            for cn in m.conns(first_of[n]):
                o = m.conn_tuple(cn)[0]
                if o not in TRAIN_OUTPUTS: continue
                o, e = out_entry(m, cn, low, c, n)
                tout.setdefault('OnNextPoint' if o == 'OnNext' else o, []).append(e)
            train[n] = {'speed': r(fnum(k.get('speed'))), 'maxSpeed': r(fnum(k.get('startspeed'))), 'spawnflags': int(fnum(k.get('spawnflags'))),
                        'velocityType': int(fnum(k.get('velocitytype'))), 'accel': r(fnum(k.get('ManualAccelSpeed'))),
                        'decel': r(fnum(k.get('ManualDecelSpeed'))), 'dmg': r(fnum(k.get('dmg'))), 'out': tout}
        groups.append({'names': gnames, 'templated': sorted(x for x in gnames if x in templated), 'nodes': nodes, 'loop': loop,
                       'height': h, 'killAt': None if kill_at is None else r(kill_at), 'tableLength': r(length),
                       'pieces': {n: pieces[n] for n in gnames}, 'train': train})
    table = {'version': 2, 'groups': groups, 'inputs': {}}
    chain_nodes = {nd['name'].lower() for g in groups for nd in g['nodes']}

    legacy = {}
    if refresh:
        ex = by_name(m, script)
        try: has_key = bool(ex and json.loads(m.P(ex[0], 'scriptmover_inputs', '') or '{}'))
        except ValueError: has_key = False
        if not has_key:   # converted by the first version of this tool: only WallSpeed_X existed
            for _, cn in m.all_conns():
                ct = m.conn_tuple(cn)
                if ct[1] == script and ct[3].startswith('WallSpeed_'):
                    sp = int(round(fnum(ct[3][len('WallSpeed_'):])))
                    legacy['WallSpeed_%d' % sp] = [{'target': '*', 'cmd': 'SetSpeedReal', 'value': sp}]
        # and on: outputs aimed at the movers since the last run (a new button in Hammer) are converted like the first time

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
    ends = {g['nodes'][-1]['name'].lower() for g in groups} if had_twin else set()

    mx_all = max([t['maxSpeed'] for g in groups for t in g['train'].values()] or [0])
    inputs = table['inputs']; taken = {}
    killers = set(); twins_out = []; n_conv = n_kill = 0
    for e in m.entities():
        arr = dmx.geta(m.E[e], b'connectionsData')
        if not arr: continue
        ename = (m.name(e) or '').lower()
        keep = []
        for ci in arr[2]:
            cn = m.E[ci]; o, tgt, inp, p, dl, times = m.conn_tuple(cn)
            tl = tgt.lower(); il = inp.lower()
            if tl in twins: continue
            if ename in ends and (o, tl, il) == ('OnPass', '!activator', 'kill'):
                c.log.append('scriptmover: removed moversolid\'s %s OnPass -> !activator Kill' % m.name(e)); continue
            hits = [n for n in low if name_matches(tgt, n)]
            if ename in chain_nodes and o in NODE_OUTPUTS: keep.append(ci); continue       # in the table; the script fires it
            if hits and il in TRAIN_INPUTS:
                all_movers = len(hits) == len(low)
                cmd = TRAIN_INPUTS[il]; val = p or ''
                if cmd == 'SetSpeedReal' and all_movers:
                    sp = fnum(val, None)
                    if sp is None: c.log.append('scriptmover: WARNING bad SetSpeedReal %r on %s (left as is)' % (p, m.name(e))); keep.append(ci); continue
                    sp = int(round(min(sp, mx_all) if mx_all > 0 else sp)); name = 'WallSpeed_%d' % sp; val = sp
                    action = [{'target': tgt, 'cmd': cmd, 'value': sp}]
                else:
                    action = [{'target': tgt, 'cmd': cmd, 'value': val}]
                    name = input_name(cmd, val, tgt, all_movers, taken, json.dumps(action))
                taken[name] = json.dumps(action); inputs[name] = action
                dmx.set_(cn, b'targetName', dmx.T_STR, script.encode()); dmx.set_(cn, b'inputName', dmx.T_STR, b'RunScriptInput')
                dmx.set_(cn, b'overrideParam', dmx.T_STR, name.encode()); n_conv += 1
            elif hits and (il in KILLS or il in TWIN_INPUTS):
                # the script renames adopted movers <name>_live<n>: the same output to those, the original stays for unadopted ones
                if not tgt.endswith('*'): twins_out.append((e, o, tgt + '_live*', inp, p, dl, times))
                done = il in KILLS and any(m.conn_tuple(x)[0] == o and m.conn_tuple(x)[1] == script and m.conn_tuple(x)[3].startswith('Kill')
                                           for x in m.conns(e))
                if il in KILLS and not done:
                    if len(hits) == len(low): name = 'KillWalls'
                    else:
                        action = [{'target': tgt, 'cmd': 'Kill', 'value': ''}]
                        name = input_name('Kill', '', tgt, False, taken, json.dumps(action)); taken[name] = json.dumps(action); inputs[name] = action
                    killers.add((e, o, name, dl, times)); n_kill += 1
            elif hits:
                c.log.append('scriptmover: WARNING %s %s -> %s %s is not handled by the script (left as is)' % (m.name(e), o, tgt, inp))
            keep.append(ci)
        arr[2][:] = keep
    for e, o, tgt, inp, p, dl, times in twins_out:
        if not any(m.conn_tuple(cn)[:5] == (o, tgt, inp, p, dl) for cn in m.conns(e)):
            m.add_conn(e, o, tgt, inp, p, dl, times)
    for e, o, name, dl, times in killers:
        if not any(m.conn_tuple(cn)[:5] == (o, script, 'RunScriptInput', name, dl) for cn in m.conns(e)):
            m.add_conn(e, o, script, 'RunScriptInput', param=name, delay=dl, times=times)
    for t in trains:
        for cn in m.conns(t):
            if m.conn_tuple(cn)[0] not in TRAIN_OUTPUTS:
                c.log.append('scriptmover: WARNING %s output %s is not a train output the script fires' % (m.name(t), m.conn_tuple(cn)[0]))

    for t in spawner_of.values():
        if not any(m.conn_tuple(cn)[:4] == ('OnEntitySpawned', script, 'RunScriptInput', 'WallSpawned') for cn in m.conns(t)):
            m.add_conn(t, 'OnEntitySpawned', script, 'RunScriptInput', 'WallSpawned', 0.0)

    for e in trains:
        props = m.props(e); n = m.name(e)
        m.setp(e, 'scriptmover_train', json.dumps(T(e), separators=(',', ':')))
        for k in TRAIN_KEYS: dmx.delete(props, k.encode())
        m.setp(e, 'classname', 'func_brush'); m.setp(e, 'Solidity', '1'); m.setp(e, 'solidbsp', '0'); m.setp(e, 'spawnflags', '2')
        m.setp(e, 'StartDisabled', '0')
        # moversolid hid the train and drew its twin: draw the mover again. Otherwise keep the train's own render settings.
        if n.lower() in had_twin and (m.P(e, 'rendermode', '') or '') in ('kRenderNone', '10'): m.setp(e, 'rendermode', 'kRenderNormal')
        for ms in meshes(m, e):   # never solid: no collision at all, the script does it
            dmx.set_(m.E[ms], b'physicsType', dmx.T_STR, b'none')

    ex = by_name(m, script)
    if ex and (m.cls(ex[0]) != 'point_script' or (m.P(ex[0], 'cs_script', '') or '') != cs_script):
        c.log.append('scriptmover: WARNING %s exists as %s cs_script=%r' % (script, m.cls(ex[0]), m.P(ex[0], 'cs_script')))
        if m.cls(ex[0]) == 'point_script': m.setp(ex[0], 'cs_script', cs_script)
    if not ex:
        anchor = m.origin(by_name(m, groups[0]['nodes'][0]['name'])[0])
        ex = [m.new_entity('point_script', [anchor[0], anchor[1], anchor[2] - 64], {'targetname': script, 'cs_script': cs_script})]
        c.log.append('scriptmover: added point_script %s (%s)' % (script, cs_script))
    if m.cls(ex[0]) == 'point_script':
        try: old = json.loads(m.P(ex[0], 'scriptmover_inputs', '') or '{}')
        except ValueError: old = {}
        old = {**legacy, **old, **inputs}; table['inputs'] = old
        m.setp(ex[0], 'scriptmover_inputs', json.dumps(old, separators=(',', ':')))
    if refresh:
        c.log.append('scriptmover: table refreshed: %d paths, %d movers, %d inputs (%d new outputs converted: %s)' % (
            len(groups), len(names), len(table['inputs']), n_conv + n_kill, ', '.join(sorted(inputs)) or 'none'))
        return table
    c.log.append('scriptmover: %d movers -> never-solid func_brush on %d paths (%s); %d inputs converted (%s); %d kill outputs; templates %s' % (
        len(trains), len(groups), '; '.join('%s: %s%s' % (g['nodes'][0]['name'], ', '.join(g['names']), ' (loop)' if g['loop'] else '') for g in groups),
        n_conv, ', '.join(sorted(inputs)) or 'none', n_kill, ', '.join(sorted(spawner_of)) or 'none'))
    return table


def takes_verts(script):
    """does this copy of scriptmover.js collide convex pieces? Looks for code (outside the table and comments) that reads a piece's verts"""
    if BEGIN in script and END in script: script = script[:script.index(BEGIN)] + script[script.index(END):]
    code = re.sub(r'/\*.*?\*/', '', script, flags=re.S)
    code = '\n'.join(re.sub(r'(^|\s)//.*$', '', ln) for ln in code.splitlines())
    return bool(re.search(r'\.\s*verts\b|\[\s*["\']verts["\']\s*\]|\{[^{}]*\bverts\b[^{}]*\}\s*(=|of\b)', code))


def read_js(path, table):
    """the script's text; SystemExit if it isn't a script that can take this table"""
    with open(path, encoding='utf-8', newline='') as f: s = f.read()
    if BEGIN not in s or END not in s or s.index(END) < s.index(BEGIN):
        raise SystemExit('scriptmover: %s has no %s ... %s block' % (path, BEGIN, END))
    if '"version": 2' not in s[s.index(BEGIN):s.index(END)] and 'MOVER.groups' not in s:
        raise SystemExit('scriptmover: %s takes the older one-path table (ports/ba_jail_seaside/scripts/movingwall.js). Copy '
                         'tools/scriptmover.js into the addon instead and pass that as --js' % path)
    sloped = sorted({n for g in table['groups'] for n, ps in g['pieces'].items() if any('verts' in p for p in ps)})
    if sloped and not takes_verts(s):
        raise SystemExit('scriptmover: %s is an older copy that only collides boxes, and %s ha%s sloped, rotated or holed meshes. Copy the '
                         'new tools/scriptmover.js over it (keep your settings at the top) and run this again' % (
                             path, ', '.join(sloped[:6]) + (' ...' if len(sloped) > 6 else ''), 's' if len(sloped) == 1 else 've'))
    return s


def write_js(path, table):
    s = read_js(path, table)
    nl = '\r\n' if '\r\n' in s else '\n'
    i, j = s.index(BEGIN), s.index(END)
    body = 'const MOVER = ' + json.dumps(table, separators=(', ', ': ')) + ';' + nl
    body = re.sub(r'(\{"mins")', lambda mt: nl + '    ' + mt.group(1), body)   # one piece a line
    s = s[:i] + BEGIN + nl + body + s[j:]
    with open(path, 'w', encoding='utf-8', newline='') as f: f.write(s)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('vmap'); ap.add_argument('out')
    ap.add_argument('--movers', required=True, help='comma-separated name patterns (wildcards, any case), e.g. "wall_*,hitw_train?"')
    ap.add_argument('--kill-at', type=float, help='distance along the path where the movers are removed (default: where they touch their kill trigger, else never)')
    ap.add_argument('--script', required=True); ap.add_argument('--cs-script', required=True); ap.add_argument('--js', required=True)
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args(argv)
    m = V.Map(a.vmap); c = types.SimpleNamespace(log=[])
    table = run(m, c, a.movers, a.script, a.cs_script, a.kill_at)
    print('\n'.join(c.log))
    if not table: return 1
    if a.dry_run:
        print(json.dumps(table)[:3000]); return 0
    read_js(a.js, table)      # a script that can't take the table is refused before anything is written
    print('pruned %d orphaned elements' % m.prune())
    print('saved %d bytes -> %s' % (m.save(a.out), a.out))   # the map first: if it can't be saved, the script keeps its old table
    write_js(a.js, table); print('table -> %s' % a.js)
    return 0


if __name__ == '__main__':
    sys.exit(main())
