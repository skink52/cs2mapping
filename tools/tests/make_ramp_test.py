"""Builds ramp_test: the in-game test of tools/scriptmover.js on slopes and holes (docs/porting/scripted-movers.md). Moving ramps that launch
players, a ramp to walk and ride on, and moving walls with a triangular, a V and a round hole. Every mover starts as a func_tracktrain; with
--js the real tools/scriptmover.py is run on the finished map, and the table goes into that copy of tools/scriptmover.js.

  python tools/tests/make_ramp_test.py <Valve addon_template map .vmap> <out .vmap> [--js <addon>/scripts/ramp_test.js] [--table <out.json>]
  (--js: copy tools/scriptmover.js there first; the map's point_script runs scripts/<that name>.vjs. --table: also write the table for
   node tools/tests/scriptmover_sim.mjs table=<out.json>)

Starts from Valve's addon template map (spawns, sky, light, post-processing); its rooms, labels, buy zones and bomb sites are removed and a
hall is built around the spawns (x -2016..3040, y -3232..640, 1024 u of open height). Players spawn in the north looking south; an aisle (x 400..624)
runs south between two columns of lanes, 512 u apart. In every lane the mover goes along x; a ramp's low edge (toe) points +x (east).
  1 lane1_ramp30      30 deg ramp, 128 high, back and forth at 200 u/s        2 lane2_ramp30fast  the same at 600 u/s
  3 lane3_ramp45      45 deg, 600 u/s, nothing above it up to the sky         4 lane4_ramp60      60 deg (too steep to stand on), 400 u/s
  5 lane5_parked      25 deg, parked: walk up, down and across it, stand on it; buttons drive it east and back west at 150 u/s
  6 lane6_tri / 7 lane7_v / 8 lane8_round   walls 16 u thick with one hole: triangle point up, V (point down), 16-sided circle; 150 u/s
  9 lane9_box         a plain box wall, the control (the collision that already works in game)
  10 lane10_scoop     40 deg ramp, 200 u/s, stops with its toe against a wall: stand with your back to that wall. Comes back by itself after 2 s
The walls' holes reach below the floor (the walls do too), so there is no sill: a player standing on the yellow line in a hole's path passes
untouched. Each hole leaves at least MARGIN u on both sides of a 32 x 32 x 72 player standing there (checked at build time, printed).
Buttons (E): one a lane, start / stop (Toggle); lane 5 has east / west, lane 10 a go button; a stop-all by the spawns and one halfway down
the aisle. Nothing moves until a button is pressed (Initial Speed 0): in trainface_test, what started at map spawn only lasted the warmup,
because movers are reset at round start. After a restart every mover is parked at the start of its path and its button works again.
"""
import argparse, json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import dmx, vmapedit as V, watervol, splitfaces as SF, scriptmover as SM, moverhull as MH
import numpy as np

FLOOR = 'materials/dev/reflectivity_30.vmat'
WALL = 'materials/dev/reflectivity_50.vmat'
RAMP = 'materials/dev/dev_measuregeneric01.vmat'     # 64 u squares
MARK = 'materials/dev/reflectivity_90.vmat'
SKY = 'materials/tools/toolsskybox.vmat'
TEX = {RAMP: (128, 0.5), SKY: (512, 0.125)}         # material -> (texture size, scale); others 512 at 0.25

X0, X1, Y0, Y1, ZT = -2016, 3040, -3232, 640, 1024  # the hall
DEEP = 96                                           # floor thickness; the holed walls reach WALL_LOW into it
WALL_LOW, WALL_TOP, WALL_HALF = -64, 192, 160
MARGIN = 16.0                                       # least clearance beside the player in every hole
PLAYER = (16.0, 72.0)                               # half width, height


# ------------------------------------------------------------------------------------------------ meshes from polygons
def closed_mesh(m, tm, polys, mat, parent=None):
    """one CMapMesh from outward polygons (lists of points, world space), textured flat on every face -> node. tm: the box template map"""
    j = m.import_subtree(tm, tm.children(tm.world)[0], {}, [m.next_node_id()])
    dmx.set_(m.E[m.g(j, b'meshData')], b'materials', dmx.ARR + dmx.T_STR, [mat.encode()])
    dmx.set_(m.E[j], b'origin', dmx.T_V3, [0.0, 0.0, 0.0])
    size, sc = TEX.get(mat, (512, 0.25)); out = []
    for p in polys:
        n, _, _ = MH._plane(p)
        if abs(n[2]) > 0.999: u, v = (1.0, 0.0, 0.0), (0.0, -1.0, 0.0)
        else:                                                      # along the slope: u level, v straight down it, so squares stay square
            L = math.hypot(n[0], n[1]); u = (-n[1] / L, n[0] / L, 0.0)
            if u[0] + u[1] < 0: u = (-u[0], -u[1], 0.0)
            v = MH.cross(n, u); v = v if v[2] < 0 else (-v[0], -v[1], -v[2])
        w = -1.0 if MH.dot(MH.cross(n, u), v) < 0 else 1.0
        fvd = lambda q: {'texcoord:0': np.array([MH.dot(q, u) / (size * sc), MH.dot(q, v) / (size * sc)]), 'normal:0': np.array(n),
                         'tangent:0': np.array(u + (w,))}
        out.append({'attrs': {'textureScale:0': [sc, sc], 'textureAxisU:0': list(u) + [0.0], 'textureAxisV:0': list(v) + [0.0],
                              'materialindex:0': 0, 'flags:0': 0, 'lightmapScaleBias:0': 0},
                    'corners': [{'pos': np.array(q, float), 'fvd': fvd(q)} for q in p]})
    err = SF.mesh_write(m, j, out)
    if err: raise ValueError('closed_mesh: ' + err)
    dmx.geta(m.E[parent if parent is not None else m.world], b'children')[2].append(j)
    return j


def box_polys(mn, mx):
    x0, y0, z0 = mn; x1, y1, z1 = mx
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    return [[v[i] for i in f] for f in ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (3, 0, 4, 7))]


def extrude_x(prof, x0, x1):
    """a convex or concave (y, z) outline, counter-clockwise seen from +x, pushed from x0 to x1"""
    a = [(x0, y, z) for y, z in prof]; b = [(x1, y, z) for y, z in prof]; k = len(prof)
    return [b, a[::-1]] + [[a[i], a[(i + 1) % k], b[(i + 1) % k], b[i]] for i in range(k)]


def ramp_polys(x, y, half, length, height, z=0.0):
    """a wedge centred on (x, y): full height at its west end, down to z at its toe in the east (+x)"""
    a, b = x - length / 2, x + length / 2; p = [(a, z), (b, z), (a, z + height)]
    s = [(px, y - half, pz) for px, pz in p]; n = [(px, y + half, pz) for px, pz in p]
    return [s, n[::-1]] + [[s[i], n[i], n[(i + 1) % 3], s[(i + 1) % 3]] for i in range(3)]


def holed_wall_polys(x0, x1, lo, hi, hole):
    """a slab across the x axis with one convex hole through it, one closed mesh whose faces are all convex. lo, hi: (y, z) corners of the slab;
    hole: (y, z) outline, counter-clockwise seen from +x. Lines from the hole's middle through its corners cut the front and back into pieces"""
    cy, cz = (sum(p[k] for p in hole) / len(hole) for k in (0, 1)); k = len(hole)
    def out(p):          # from the middle through p to the slab's outline
        dy, dz = p[0] - cy, p[1] - cz
        t = min([(hi[0] - cy) / dy if dy > 1e-9 else (lo[0] - cy) / dy if dy < -1e-9 else 1e9, (hi[1] - cz) / dz if dz > 1e-9 else (lo[1] - cz) / dz if dz < -1e-9 else 1e9])
        return (cy + dy * t, cz + dz * t)
    ang = lambda p: math.atan2(p[1] - cz, p[0] - cy)
    corners = [(lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1])]
    polys = []; at = lambda x, ps: [(x, y, z) for y, z in ps]
    for i in range(k):
        a, b = hole[i], hole[(i + 1) % k]; A, B = out(a), out(b); span = (ang(b) - ang(a)) % (2 * math.pi)
        mid = sorted((q for q in corners if 1e-6 < (ang(q) - ang(a)) % (2 * math.pi) < span - 1e-6), key=lambda q: (ang(q) - ang(a)) % (2 * math.pi))
        rim = [A] + mid + [B]
        face = [a] + rim + [b]                       # counter-clockwise from +x: out along the first line, round the rim, back in
        polys += [at(x1, face), at(x0, face[::-1])]
        polys.append([(x0, *b), (x0, *a), (x1, *a), (x1, *b)])                        # inside of the hole
        for p, q in zip(rim, rim[1:]): polys.append([(x0, *p), (x0, *q), (x1, *q), (x1, *p)])
    return polys


def hole_margin(hole, height=PLAYER[1], step=0.5):
    """least space beside a player standing on z 0 in the middle (y 0, relative) of a convex hole"""
    best = math.inf; z = 0.0
    while z <= height:
        ys = []
        for (y1, z1), (y2, z2) in zip(hole, hole[1:] + hole[:1]):
            if min(z1, z2) <= z <= max(z1, z2) and z1 != z2: ys.append(y1 + (y2 - y1) * (z - z1) / (z2 - z1))
        if len(ys) < 2: return -math.inf
        best = min(best, max(ys) - PLAYER[0], -min(ys) - PLAYER[0]); z += step
    return best


T60 = math.tan(math.radians(60))
HOLES = {'tri': [(-144 / T60, -16.0), (144 / T60, -16.0), (0.0, 128.0)],                                    # equal sides, point up
         'v': [(0.0, -56.0), (168 / T60, 112.0), (-168 / T60, 112.0)],                                       # the same, point down
         'round': [(56 * math.cos(math.pi * (i + 0.5) / 8), 44 + 56 * math.sin(math.pi * (i + 0.5) / 8)) for i in range(16)]}


def mesh_problems(m, ms):
    """[] for a sound closed mesh: half-edges consistent, every edge shared by two faces, faces outward"""
    bad = SF.mesh_check(m, ms); f = SM.mesh_faces(m, ms); pts, loops = MH._weld(f)
    if len(loops) != len(f): bad.append('faces without area')
    op = MH._open_edges(loops)
    if op: bad.append('%d open edges' % sum(op.values()))
    if MH.poly_volume(f) <= 0: bad.append('faces inward')
    for st in m.g(m.g(m.g(ms, b'meshData'), b'faceVertexData'), b'streams'):
        if any(not all(map(math.isfinite, v)) for v in m.g(st, b'data')): bad.append('bad numbers in %s' % m.E[st]['name'].decode())
    return bad


# ------------------------------------------------------------------------------------------------ the map
def build(src, out):
    m = V.Map(src); tm = V.Map(watervol.TEMPLATE)

    # keep the template's spawns, sky, sun, fog, soundscape and post-processing; drop its rooms, zones and labels
    for n in [n for n in m.children(m.world) if m.type(n) == b'CMapMesh']: m.remove_node(n)
    for e in m.entities():
        c = m.cls(e); o = m.origin(e)
        if c in ('point_worldtext', 'func_bomb_target', 'func_buyzone', 'info_map_parameters') or \
           (c in ('env_combined_light_probe_volume', 'env_soundscape') and o[1] > 960): m.remove_node(e)
        elif c.startswith('info_player_'): dmx.set_(m.E[e], b'angles', dmx.T_QANG, [0.0, 270.0, 0.0])        # look at the lanes
        elif c in ('counterterrorist_team_intro', 'terrorist_team_intro', 'team_select', 'end_of_match'):
            dmx.set_(m.E[e], b'origin', dmx.T_V3, [o[0], 480.0, o[2]])                                       # they stood where the lanes are
        elif c == 'cs_minimap_boundary':
            dmx.set_(m.E[e], b'origin', dmx.T_V3, [X0 - 64.0, Y1 + 64.0, ZT + 64.0] if o[2] > 0 else [X1 + 64.0, Y0 - 64.0, -64.0])
        elif c == 'env_combined_light_probe_volume':
            m.setp(e, 'box_mins', '%f %f %f' % (X0 - o[0], Y0 - o[1], -o[2])); m.setp(e, 'box_maxs', '%f %f %f' % (X1 - o[0], Y1 - o[1], ZT - o[2]))
            m.setp(e, 'voxel_size', '128.0')

    def mesh(polys, mat=WALL, parent=None): return closed_mesh(m, tm, polys, mat, parent)
    def box(mn, mx, mat=WALL, parent=None): return mesh(box_polys(mn, mx), mat, parent)
    def mark(x0, y0, x1, y1): box((x0, y0, 0), (x1, y1, 0.5), MARK)
    def label(text, x, y, size=64):     # flat on the floor, read looking south
        m.new_entity('point_worldtext', [x, y, 2], {'message': text, 'enabled': '1', 'fullbright': '1', 'color': '255 200 0 255', 'font_size': str(size),
                                                    'font_name': 'Arial Black', 'world_units_per_pixel': '0.25', 'justify_horizontal': '1',
                                                    'justify_vertical': '0', 'depth_render_offset': '0.125'}, angles=(0, 180, 0))
    def button(name, x, y, mat=RAMP):   # a block on a stand, pressed with E
        box((x - 24, y - 16, 0), (x + 24, y + 16, 40))
        b = m.new_entity('func_button', [x, y, 56], {'targetname': name, 'spawnflags': '1025', 'wait': '1', 'speed': '5', 'lip': '0',
                                                     'movedir': '0 0 0', 'sounds': '0', 'locked_sound': '0'})
        box((x - 16, y - 8, 40), (x + 16, y + 8, 72), mat, b)
        return b
    def mover(name, a, b, y, speed, polys, ends):
        """a func_tracktrain that goes from x = a to b; ends: 'reverse' (back and forth) or None (stops there). polys: relative to its origin"""
        t = m.new_entity('func_tracktrain', [a, y, 0], {
            'targetname': name, 'target': name[4:] + '_a', 'startspeed': str(speed), 'speed': '0', 'spawnflags': '18', 'velocitytype': '0',
            'orientationtype': '0', 'height': '0', 'wheels': '50', 'bank': '0', 'dmg': '0', 'MoveSound': '', 'MoveSoundPitch': '100'})
        ms = mesh([[(x + a, py + y, z) for x, py, z in p] for p in polys], RAMP, t)
        pa = m.new_entity('path_track', [a, y, 0], {'targetname': name[4:] + '_a', 'target': name[4:] + '_b'})
        pb = m.new_entity('path_track', [b, y, 0], {'targetname': name[4:] + '_b'})
        if ends == 'reverse':
            for p in (pa, pb): m.add_conn(p, 'OnPass', '!activator', 'Reverse')
        return ms, pb

    # the hall: floor, 128 u walls, sky round and over it
    box((X0, Y0, -DEEP), (X1, Y1, 0), FLOOR)
    for mn, mx in (((X0, Y0 - 16), (X1, Y0)), ((X0, Y1), (X1, Y1 + 16)), ((X0 - 16, Y0 - 16), (X0, Y1 + 16)), ((X1, Y0 - 16), (X1 + 16, Y1 + 16))):
        box((*mn, -DEEP), (*mx, 128)); box((*mn, 128), (*mx, ZT), SKY)
    box((X0 - 16, Y0 - 16, ZT), (X1 + 16, Y1 + 16, ZT + 16), SKY)
    for y in (-800, -1312, -1824, -2336):                                            # a line on the floor between the rows
        box((X0 + 32, y - 258, 0), (380, y - 254, 0.5), WALL); box((644, y - 258, 0), (X1 - 32, y - 254, 0.5), WALL)

    W, E = (-1700.0, -300.0), (900.0, 2300.0)                                         # where a mover's origin goes, west and east column
    rows = {1: (W, -800.0), 2: (E, -800.0), 3: (W, -1312.0), 4: (E, -1312.0), 5: (W, -1824.0), 10: (E, -1824.0), 6: (W, -2336.0),
            7: (E, -2336.0), 8: (W, -2848.0), 9: (E, -2848.0)}
    btn_x = lambda k: 340.0 if rows[k][0] is W else 684.0
    def lane(k, text):
        (a, b), y = rows[k]
        label(text, (a + b) / 2, y + 190)
        return a, b, y
    def toggle(k, name):
        b = button('btn%d' % k, btn_x(k), rows[k][1] + 170); m.add_conn(b, 'OnPressed', name, 'Toggle')
        label('%d START / STOP (E)' % k, btn_x(k), rows[k][1] + 220, 48)
    movers = {}

    def ramp(k, name, deg, height, speed, text):
        a, b, y = lane(k, '%d %s' % (k, text))
        ms, end = mover(name, a, b, y, speed, ramp_polys(0, 0, 96, height / math.tan(math.radians(deg)), height), 'reverse')
        mark((a + b) / 2 - 24, y - 2, (a + b) / 2 + 24, y + 2); mark((a + b) / 2 - 2, y - 24, (a + b) / 2 + 2, y + 24)    # a cross: stand here
        toggle(k, name); movers[name] = ms
    ramp(1, 'lane1_ramp30', 30, 128.0, 200, 'RAMP 30 deg, 200 u/s\nstand on the cross')
    ramp(2, 'lane2_ramp30fast', 30, 128.0, 600, 'RAMP 30 deg, 600 u/s\nstand on the cross')
    ramp(3, 'lane3_ramp45', 45, 128.0, 600, 'RAMP 45 deg, 600 u/s\nstand on the cross')
    ramp(4, 'lane4_ramp60', 60, 128.0, 400, 'RAMP 60 deg, 400 u/s\ntoo steep to stand on')

    a, b, y = lane(5, '5 PARKED RAMP 25 deg, 150 u/s\nwalk up, down and across, jump, ride it')
    mid = (a + b) / 2 - 200                                    # parked mid-lane; its buttons stand apart, one drives it each way
    movers['lane5_parked'], _ = mover('lane5_parked', mid, b, y, 150, ramp_polys(0, 0, 128, 112 / math.tan(math.radians(25)), 112.0), None)
    for name, x, inp, text in (('btn5e', 340.0, 'StartForward', '5 DRIVE EAST'), ('btn5w', 180.0, 'StartBackward', '5 DRIVE WEST'), ('btn5s', 20.0, 'Stop', '5 STOP')):
        bt = button(name, x, y + 170); m.add_conn(bt, 'OnPressed', 'lane5_parked', inp); label(text, x, y + 220, 48)

    margins = {}
    for k, name, hole, text in ((6, 'lane6_tri', 'tri', 'TRIANGLE HOLE'), (7, 'lane7_v', 'v', 'V HOLE'), (8, 'lane8_round', 'round', 'ROUND HOLE')):
        margins[hole] = hole_margin(HOLES[hole])
        if margins[hole] < MARGIN - 0.01: raise ValueError('hole %s leaves %.1f u beside the player' % (hole, margins[hole]))
        a, b, y = lane(k, '%d WALL, %s, 150 u/s\nstand on the line: %d u to spare each side' % (k, text, margins[hole]))
        movers[name], _ = mover(name, a, b, y, 150, holed_wall_polys(-8.0, 8.0, (-WALL_HALF, WALL_LOW), (WALL_HALF, WALL_TOP), HOLES[hole]), 'reverse')
        mark(a + 100, y - 2, b - 100, y + 2); toggle(k, name)
    a, b, y = lane(9, '9 PLAIN BOX WALL (control), 150 u/s')
    movers['lane9_box'], _ = mover('lane9_box', a, b, y, 150, box_polys((-8, -WALL_HALF, 0), (8, WALL_HALF, WALL_TOP)), 'reverse'); toggle(9, 'lane9_box')

    a, b, y = lane(10, '10 RAMP 40 deg, 200 u/s, INTO A WALL\nstand with your back to the wall')
    L = 128 / math.tan(math.radians(40)); wall_x = 2200.0
    box((wall_x, y - 160, 0), (wall_x + 64, y + 160, 512))
    movers['lane10_scoop'], end = mover('lane10_scoop', a, wall_x - 4 - L / 2, y, 200, ramp_polys(0, 0, 96, L, 128.0), None)
    m.add_conn(end, 'OnPass', '!activator', 'StartBackward', '', 2.0)                   # waits against the wall, then goes home and stops there
    mark(wall_x - 40, y - 16, wall_x - 4, y + 16)
    bt = button('btn10', btn_x(10), y + 170); m.add_conn(bt, 'OnPressed', 'lane10_scoop', 'StartForward'); label('10 GO (E)', btn_x(10), y + 220, 48)

    for name, y in (('stop_all_1', -430.0), ('stop_all_2', -1900.0)):
        bt = button(name, 512.0, y, MARK); m.add_conn(bt, 'OnPressed', 'lane*', 'Stop'); label('STOP ALL (E)', 512, y + 50, 48)
    label('RAMP TEST: lanes 1 3 5 6 8 west, 2 4 10 7 9 east. Press E at a lane\'s button', 512, -330)

    problems = ['%s: %s' % (n, p) for n, ms in movers.items() for p in mesh_problems(m, ms)]
    if problems: raise ValueError('; '.join(problems))
    m.prune(); m.save(out)
    return margins


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0]); ap.add_argument('src'); ap.add_argument('out')
    ap.add_argument('--js'); ap.add_argument('--table')
    a = ap.parse_args(argv)
    if os.path.abspath(a.src) == os.path.abspath(a.out): raise SystemExit('make_ramp_test: <out> must not be the template map')
    margins = build(a.src, a.out)
    print('wrote %s; clearance beside the player: %s' % (a.out, ', '.join('%s %.1f u' % x for x in margins.items())))
    if a.js:                             # the real tool, as a mapper runs it
        vjs = 'scripts/%s.vjs' % os.path.splitext(os.path.basename(a.js))[0]
        if SM.main([a.out, a.out, '--movers', 'lane*', '--script', 'ramp_script', '--cs-script', vjs, '--js', a.js]): raise SystemExit('scriptmover failed')
        if a.table:
            with open(a.js, encoding='utf-8') as f: s = f.read()
            body = s[s.index(SM.BEGIN) + len(SM.BEGIN):s.index(SM.END)].strip()
            with open(a.table, 'w', encoding='utf-8') as f: f.write(body[len('const MOVER = '):-1])
    m = V.Map(a.out)                     # read back what was written
    bad = ['%s: %s' % (m.name(e), p) for e in m.entities() for ms in SM.meshes(m, e) for p in mesh_problems(m, ms)]
    if bad: raise SystemExit('\n'.join(bad))
    return 0


if __name__ == '__main__':
    sys.exit(main())
