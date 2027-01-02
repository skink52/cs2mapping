"""scriptmover.py: trains to never-solid func_brushes and the version 2 table for tools/scriptmover.js (paths with corners and loops,
path_track outputs and flags, train inputs and outputs, several paths, templates, kill triggers, refresh), and tools/moverhull.py: meshes
that aren't boxes become convex pieces that fill exactly the drawn solid (random points against each shape's own formula, and volumes).
Synthetic maps built from tools/box_template.vmap.

  python -m unittest discover -s tools/tests -p "test_scriptmover.py" -v
"""
import contextlib, io, itertools, json, math, os, random, shutil, subprocess, sys, tempfile, types, unittest
sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))), os.path.dirname(os.path.abspath(__file__))]
import vmapedit as V, watervol, scriptmover as SM, moverhull as MH, make_ramp_test as RT, dmx

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def blank():
    m = V.Map(watervol.TEMPLATE)
    tm = V.Map(watervol.TEMPLATE)
    kids = dmx.geta(m.E[m.world], b'children'); kids[2] = []
    def box(mn, mx, parent=None, mat=b'materials/dev/reflectivity_50.vmat'):
        j = watervol.box(m, tm, tm.children(tm.world)[0], mn, mx, mat)
        dmx.geta(m.E[parent if parent is not None else m.world], b'children')[2].append(j)
        return j
    return m, box


def ctx(): return types.SimpleNamespace(log=[])


def conn(m, e, out, tgt, inp, p=''):
    for cn in m.conns(e):
        t = m.conn_tuple(cn)
        if t[0] == out and t[1] == tgt and t[2] == inp and (p is None or t[3] == p): return t
    return None


class Base(unittest.TestCase):
    def build(self):
        m, box = blank()
        self.m = m
        # ping-pong: pp on pA -> pB, both ends OnPass !activator Reverse; a button drives it
        self.pp = m.new_entity('func_tracktrain', [0, 0, 0], {'targetname': 'pp', 'target': 'pA', 'speed': '200', 'startspeed': '300', 'spawnflags': '18',
                                                              'velocitytype': '1', 'ManualAccelSpeed': '50', 'dmg': '15'})
        box([-4, -64, 0], [4, 64, 96], self.pp)
        m.add_conn(self.pp, 'OnStart', 'snd_start', 'PlaySound')
        self.pA = m.new_entity('path_track', [0, 0, 0], {'targetname': 'pA', 'target': 'pB'})
        self.pB = m.new_entity('path_track', [600, 0, 0], {'targetname': 'pB', 'speed': '400'})
        for n in (self.pA, self.pB): m.add_conn(n, 'OnPass', '!activator', 'Reverse')
        m.add_conn(self.pB, 'OnPass', 'relay_b', 'Trigger', '', 0.5, 1)
        btn = m.new_entity('func_button', [0, 200, 0], {'targetname': 'btn'})
        m.add_conn(btn, 'OnPressed', 'pp', 'StartForward')
        m.add_conn(btn, 'OnPressed', 'pp', 'SetSpeed', '0.5')
        m.add_conn(btn, 'OnPressed', 'pp', 'TeleportToPathTrack', 'pB')
        m.add_conn(btn, 'OnPressed', 'pp', 'Toggle')
        # a template-spawned block on a closed square loop, killed by a trigger that filters on its name
        self.blk = m.new_entity('func_tracktrain', [0, 1000, 0], {'targetname': 'blk', 'target': 'L0', 'speed': '250', 'startspeed': '250', 'spawnflags': '16'})
        box([-24, 976, 0], [24, 1024, 64], self.blk)
        for i, (x, y) in enumerate([(0, 1000), (800, 1000), (800, 1800), (0, 1800)]):
            m.new_entity('path_track', [x, y, 0], {'targetname': 'L%d' % i, 'target': 'L%d' % ((i + 1) % 4)})
        tpl = m.new_entity('point_template', [0, 900, 0], {'targetname': 'blk_tpl', 'Template01': 'blk'})
        self.tpl = tpl
        flt = m.new_entity('filter_activator_name', [0, 0, 0], {'targetname': 'f_blk', 'filtername': 'blk*'})
        kz = m.new_entity('trigger_multiple', [0, 0, 0], {'targetname': 'kz', 'filtername': 'f_blk'})
        box([700, 1500, 0], [900, 1600, 100], kz)
        m.add_conn(kz, 'OnStartTouch', '!activator', 'Kill')
        relay = m.new_entity('logic_relay', [0, 0, 0], {'targetname': 'stop_all'})
        m.add_conn(relay, 'OnTrigger', 'blk', 'Stop')
        m.add_conn(relay, 'OnTrigger', '*', 'SetSpeedReal', '600')
        m.add_conn(relay, 'OnTrigger', 'blk', 'Kill')
        return m

    def run_tool(self, movers='pp,blk'):
        c = ctx()
        t = SM.run(self.m, c, movers, 'mover_script', 'scripts/movers.vjs')
        return t, c


class Convert(Base):
    def setUp(self):
        self.build(); self.t, self.c = self.run_tool()
        self.g = {g['nodes'][0]['name']: g for g in self.t['groups']}

    def test_trains_become_never_solid_brushes(self):
        m = self.m
        for e in (self.pp, self.blk):
            self.assertEqual(m.cls(e), 'func_brush'); self.assertEqual(m.P(e, 'Solidity'), '1')
            self.assertIsNone(m.P(e, 'target', None)); self.assertTrue(json.loads(m.P(e, 'scriptmover_train'))['target'])
            for ms in SM.meshes(m, e): self.assertEqual(m.g(ms, b'physicsType'), b'none')

    def test_groups_paths_and_loop(self):
        self.assertEqual(sorted(self.g), ['L0', 'pA'])
        pp, lp = self.g['pA'], self.g['L0']
        self.assertFalse(pp['loop']); self.assertTrue(lp['loop'])
        self.assertEqual([n['name'] for n in lp['nodes']], ['L0', 'L1', 'L2', 'L3'])
        self.assertAlmostEqual(lp['tableLength'], 3200)
        self.assertEqual(pp['templated'], []); self.assertEqual(lp['templated'], ['blk'])
        self.assertIsNone(pp['killAt']); self.assertGreater(lp['killAt'], 800); self.assertLess(lp['killAt'], 1600)
        self.assertEqual(lp['pieces']['blk'], [{'mins': [-24, -24, 0], 'maxs': [24, 24, 64]}])

    def test_node_outputs_and_speed(self):
        a, b = self.g['pA']['nodes']
        self.assertEqual(a['out']['OnPass'], [{'target': '!activator', 'value': '', 'delay': 0, 'times': -1, 'cmd': 'Reverse'}])
        self.assertEqual(b['out']['OnPass'][1], {'target': 'relay_b', 'value': '', 'delay': 0.5, 'times': 1, 'input': 'Trigger'})
        self.assertEqual(b['speed'], 400)
        self.assertIsNotNone(conn(self.m, self.pB, 'OnPass', '!activator', 'Reverse'))   # kept in the map: the table is reread from it

    def test_train_settings_and_outputs(self):
        t = self.g['pA']['train']['pp']
        self.assertEqual((t['speed'], t['maxSpeed'], t['spawnflags'], t['velocityType'], t['accel'], t['dmg']), (200, 300, 18, 1, 50, 15))
        self.assertEqual(t['out']['OnStart'][0]['input'], 'PlaySound')

    def test_inputs_rewired(self):
        m, ins = self.m, self.t['inputs']
        btn = m.by_class('func_button')[0]
        for name, cmd, val in [('StartForward_pp', 'StartForward', ''), ('SetSpeed_0p5_pp', 'SetSpeed', '0.5'), ('TeleportToPathTrack_pB_pp', 'TeleportToPathTrack', 'pB'),
                               ('Toggle_pp', 'Toggle', '')]:
            self.assertEqual(ins[name], [{'target': 'pp', 'cmd': cmd, 'value': val}], name)
            self.assertIsNotNone(conn(m, btn, 'OnPressed', 'mover_script', 'RunScriptInput', name), name)
        relay = by(m, 'stop_all')
        self.assertIsNotNone(conn(m, relay, 'OnTrigger', 'mover_script', 'RunScriptInput', 'Stop_blk'))
        self.assertEqual(ins['WallSpeed_300'], [{'target': '*', 'cmd': 'SetSpeedReal', 'value': 300}])   # all the movers, clamped to the max
        self.assertIsNotNone(conn(m, relay, 'OnTrigger', 'blk_live*', 'Kill'))                          # twin for adopted copies
        self.assertIsNotNone(conn(m, relay, 'OnTrigger', 'mover_script', 'RunScriptInput', 'Kill_blk'))
        self.assertEqual(ins['Kill_blk'], [{'target': 'blk', 'cmd': 'Kill', 'value': ''}])
        self.assertIsNotNone(conn(m, self.tpl, 'OnEntitySpawned', 'mover_script', 'RunScriptInput', 'WallSpawned'))
        ps = by(m, 'mover_script')
        self.assertEqual(m.cls(ps), 'point_script'); self.assertEqual(json.loads(m.P(ps, 'scriptmover_inputs')), ins)

    def test_refresh_rereads_table(self):
        t2, c2 = self.run_tool()
        self.assertTrue(any('refreshing the table only' in x for x in c2.log))
        self.assertEqual(json.dumps(t2, sort_keys=True), json.dumps(self.t, sort_keys=True))

    def test_refresh_converts_new_outputs(self):
        btn2 = self.m.new_entity('func_button', [0, 300, 0], {'targetname': 'btn2'})
        self.m.add_conn(btn2, 'OnPressed', 'pp', 'Reverse')
        t2, c2 = self.run_tool()
        self.assertEqual(t2['inputs']['Reverse_pp'], [{'target': 'pp', 'cmd': 'Reverse', 'value': ''}])
        self.assertIsNotNone(conn(self.m, btn2, 'OnPressed', 'mover_script', 'RunScriptInput', 'Reverse_pp'))
        for k, v in self.t['inputs'].items(): self.assertEqual(t2['inputs'][k], v)
        self.assertTrue(any('1 new outputs converted: Reverse_pp' in x for x in c2.log))

    def test_written_into_the_template_parses(self):
        d = tempfile.mkdtemp()
        try:
            js = os.path.join(d, 'movers.js'); shutil.copy(os.path.join(TOOLS, 'scriptmover.js'), js)
            SM.write_js(js, self.t)
            with open(js, encoding='utf-8') as f: s = f.read()
            body = s[s.index(SM.BEGIN) + len(SM.BEGIN):s.index(SM.END)].strip()
            self.assertEqual(json.loads(body[len('const MOVER = '):-1]), self.t)
            node = shutil.which('node')
            if node:   # the script runs this table in the stand-in engine (tools/tests/scriptmover_sim.mjs table=)
                tj = os.path.join(d, 'table.json')
                with open(tj, 'w', encoding='utf-8') as f: json.dump(self.t, f)
                r = subprocess.run([node, os.path.join(TOOLS, 'tests', 'scriptmover_sim.mjs'), 'table=' + tj], capture_output=True, text=True, timeout=120)
                self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-2000:])
        finally:
            shutil.rmtree(d, ignore_errors=True)


class Refusals(Base):
    def test_old_one_path_script_refused(self):
        self.build(); t, _ = self.run_tool()
        d = tempfile.mkdtemp()
        try:
            js = os.path.join(d, 'movingwall.js')
            shutil.copy(os.path.join(TOOLS, '..', 'ports', 'ba_jail_seaside', 'scripts', 'movingwall.js'), js)
            with self.assertRaises(SystemExit) as cm: SM.write_js(js, t)
            self.assertIn('tools/scriptmover.js', str(cm.exception))
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_same_name_on_two_paths_refused(self):
        m = self.build()
        dup = m.new_entity('func_tracktrain', [0, 1000, 0], {'targetname': 'pp', 'target': 'L0', 'speed': '1'})
        tm = V.Map(watervol.TEMPLATE)
        j = watervol.box(m, tm, tm.children(tm.world)[0], [-4, 936, 0], [4, 1064, 96], b'materials/dev/reflectivity_50.vmat')
        dmx.geta(m.E[dup], b'children')[2].append(j)
        with self.assertRaises(SystemExit): self.run_tool()


class PathFlags(unittest.TestCase):
    def test_disabled_and_teleport(self):
        m, box = blank()
        tr = m.new_entity('func_tracktrain', [0, 0, 0], {'targetname': 'tr', 'target': 'a', 'spawnflags': '16'})
        box([-4, -64, 0], [4, 64, 96], tr)
        m.new_entity('path_track', [0, 0, 0], {'targetname': 'a', 'target': 'b'})
        m.new_entity('path_track', [300, 0, 0], {'targetname': 'b', 'target': 'c'})
        m.new_entity('path_track', [300, 600, 0], {'targetname': 'c', 'target': 'd', 'spawnflags': '16'})
        m.new_entity('path_track', [600, 600, 0], {'targetname': 'd', 'target': 'e'})
        m.new_entity('path_track', [900, 600, 0], {'targetname': 'e', 'spawnflags': '1'})
        c = ctx()
        t = SM.run(m, c, 'tr', 's', 'scripts/s.vjs')
        nodes = t['groups'][0]['nodes']
        self.assertEqual([n['name'] for n in nodes], ['a', 'b', 'c', 'd'])           # e is disabled: the path ends before it
        self.assertEqual([n['teleport'] for n in nodes], [False, False, True, False])
        self.assertTrue(any('starts disabled' in x for x in c.log))


# ------------------------------------------------------------------------------------------------ meshes that aren't boxes
def extrude(prof, y0, y1):
    """a (x, z) outline (counter-clockwise seen from -y) pushed along y: outward faces, the ends as single, maybe concave, polygons"""
    a = [(x, y0, z) for x, z in prof]; b = [(x, y1, z) for x, z in prof]; k = len(prof)
    return [a, b[::-1]] + [[a[i], b[i], b[(i + 1) % k], a[(i + 1) % k]] for i in range(k)]


def in_poly(poly, y, z):
    c = False
    for (y1, z1), (y2, z2) in zip(poly, poly[1:] + poly[:1]):
        if (z1 > z) != (z2 > z) and y < y1 + (y2 - y1) * (z - z1) / (z2 - z1): c = not c
    return c


def area(poly): return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1]))) / 2


def piece_planes(p):
    """[(n, d)] of a table piece as the script gets them: from the corners alone, every triple with all the others behind it"""
    if 'verts' not in p:
        return [(tuple(float(k == a) for k in range(3)), p['maxs'][a]) for a in range(3)] + [(tuple(-float(k == a) for k in range(3)), -p['mins'][a]) for a in range(3)]
    vs = p['verts']; out = []
    for a, b, c in itertools.combinations(vs, 3):
        n = MH.cross(MH.sub(b, a), MH.sub(c, a)); L = MH.norm(n)
        if L < 0.05 * max(math.dist(a, b), math.dist(b, c), math.dist(c, a)): continue
        n = tuple(x / L for x in n); ds = [MH.dot(n, v) - MH.dot(n, a) for v in vs]
        if max(ds) <= 0.02: out.append((n, MH.dot(n, a) + max(ds)))
        elif min(ds) >= -0.02: out.append((tuple(-x for x in n), -MH.dot(n, a) - min(ds)))
    return out


def piece_volume(p):
    if 'verts' not in p: return math.prod(p['maxs'][k] - p['mins'][k] for k in range(3))
    return MH.poly_volume(MH.hull(p['verts'])[1])


TRI, VEE, ROUND = RT.HOLES['tri'], RT.HOLES['v'], RT.HOLES['round']
DIAMOND = [(0.0, 10.0), (50.0, 60.0), (0.0, 110.0), (-50.0, 60.0)]
SLAB = ((-160.0, -64.0), (160.0, 192.0))


class Meshes(unittest.TestCase):
    """each shape as ONE mesh of a func_tracktrain -> the table's pieces, checked against the shape's own definition"""
    def tool(self, *polys_list, origin=(0, 0, 0), angles=None, scales=None, reload=False):
        m, _ = blank(); tm = V.Map(watervol.TEMPLATE)
        t = m.new_entity('func_tracktrain', list(origin), {'targetname': 'tr', 'target': 'a', 'spawnflags': '16'})
        for polys in polys_list:
            ms = RT.closed_mesh(m, tm, polys, 'materials/dev/reflectivity_50.vmat', t)
            if any(abs(x) > 0 for x in origin) or angles: dmx.set_(m.E[ms], b'origin', dmx.T_V3, [float(x) for x in origin])
            if angles: dmx.set_(m.E[ms], b'angles', dmx.T_QANG, [float(x) for x in angles])
            if scales: dmx.set_(m.E[ms], b'scales', dmx.T_V3, [float(x) for x in scales])
        m.new_entity('path_track', list(origin), {'targetname': 'a', 'target': 'b'})
        m.new_entity('path_track', [origin[0] + 300, origin[1], origin[2]], {'targetname': 'b'})
        if reload: m = V.Map(data=m.dumps())     # float32, as Hammer saves it
        c = ctx(); t = SM.run(m, c, 'tr', 's', 'scripts/s.vjs')
        self.m, self.log = m, c.log
        return t['groups'][0]['pieces']['tr']

    def same_solid(self, ps, inside, volume, n=6000, near=0.05, back=None, pad=8.0):
        """union of the pieces == the solid: points, total volume, and no point in two pieces. back: a point of the pieces -> the shape's own space"""
        for p in ps:
            if 'verts' in p:
                self.assertGreaterEqual(len(p['verts']), 4); self.assertEqual(len(p['verts']), len({tuple(v) for v in p['verts']}))
                for k in range(3):
                    self.assertEqual(p['mins'][k], min(v[k] for v in p['verts'])); self.assertEqual(p['maxs'][k], max(v[k] for v in p['verts']))
        self.assertAlmostEqual(sum(map(piece_volume, ps)) / volume, 1.0, delta=0.001)
        planes = [piece_planes(p) for p in ps]; rng = random.Random(7)
        lo = [min(p['mins'][k] for p in ps) - pad for k in range(3)]; hi = [max(p['maxs'][k] for p in ps) + pad for k in range(3)]
        hits = skipped = 0
        for _ in range(n):
            q = [rng.uniform(lo[k], hi[k]) for k in range(3)]
            ds = [max(MH.dot(nn, q) - d for nn, d in pl) for pl in planes]     # < 0: inside that piece
            if any(abs(d) < near for d in ds): skipped += 1; continue            # on a face, give or take the rounding
            k = sum(d < 0 for d in ds); self.assertLessEqual(k, 1, 'pieces overlap at %s' % q)
            self.assertEqual(k == 1, inside(*(back(q) if back else q)), 'at %s' % q); hits += k
        self.assertGreater(hits, n / 50); self.assertLess(skipped, n / 5)

    def test_wedge_is_one_piece_with_its_six_corners(self):
        ps = self.tool(RT.ramp_polys(0, 0, 32, 100, 50))
        self.assertEqual(ps, [{'mins': [-50, -32, 0], 'maxs': [50, 32, 50], 'verts': [[-50, -32, 0], [-50, -32, 50], [-50, 32, 0], [-50, 32, 50], [50, -32, 0], [50, 32, 0]]}])
        self.assertTrue(any(x.endswith(': 1 convex piece') for x in self.log)); self.assertFalse(any('WARNING' in x for x in self.log))
        self.same_solid(ps, lambda x, y, z: abs(y) < 32 and abs(x) < 50 and 0 < z < (50 - x) / 2, 100 * 50 / 2 * 64)

    def test_trainpush_still_gets_boxes(self):
        self.tool(RT.ramp_polys(0, 0, 32, 100, 50)); c = ctx()          # tools/trainpush.py calls it this way; its script knows only bounds
        self.assertEqual(SM.pieces_of(self.m, by(self.m, 'tr'), c), [{'mins': [-50, -32, 0], 'maxs': [50, 32, 50]}]); self.assertIn('not a box', c.log[0])

    def test_box_meshes_stay_boxes(self):
        plain = self.tool(RT.box_polys((-10, -20.123, 0), (10, 20, 30.456)))
        self.assertEqual(plain, [{'mins': [-10, -20.12, 0], 'maxs': [10, 20, 30.46]}]); self.assertFalse(any('mesh 1' in x for x in self.log))
        cut = RT.box_polys((-10, -20.123, 0), (10, 20, 30.456)); f = cut.pop(1)           # the top in two halves: 10 vertices, still that box
        a, b = MH.lerp(f[0], f[1], 0.5), MH.lerp(f[2], f[3], 0.5); cut += [[f[0], a, b, f[3]], [a, f[1], f[2], b]]
        self.assertEqual(self.tool(cut), plain)                                          # its neighbours keep the long edge: a T-junction

    def test_rotated_blocks_are_one_piece(self):
        box = RT.box_polys((-40, -8, -20), (40, 8, 20)); inside = lambda x, y, z: abs(x) < 40 and abs(y) < 8 and abs(z) < 20
        for ang in ((0, 30, 0), (20, 45, 10), (0, 0, 33)):
            R = V.rot_matrix(ang); back = lambda q: [sum(R[r][k] * q[r] for r in range(3)) for k in range(3)]
            turned = [[tuple(V.xform(p, (0, 0, 0), ang)) for p in f] for f in box]
            for ps in (self.tool(box, angles=ang), self.tool(turned), self.tool(turned, origin=(9000, -7000, 300), reload=True)):
                self.assertEqual(len(ps), 1); self.assertEqual(len(ps[0]['verts']), 8); self.same_solid(ps, inside, 80 * 16 * 40, 3000, back=back)

    def test_mirrored_and_scaled_mesh(self):
        ps = self.tool(RT.ramp_polys(0, 0, 32, 100, 50), angles=(0, 0, 0), scales=(-1, 1, 2))
        self.assertEqual(len(ps), 1); self.same_solid(ps, lambda x, y, z: abs(y) < 32 and abs(x) < 50 and 0 < z < 50 + x, 100 * 100 / 2 * 64)

    def test_holes_through_a_slab(self):
        for hole, n in ((TRI, 3), (VEE, 3), (DIAMOND, 4), (ROUND, 16)):
            polys = RT.holed_wall_polys(-8.0, 8.0, *SLAB, hole)
            inside = lambda x, y, z: abs(x) < 8 and abs(y) < 160 and -64 < z < 192 and not in_poly(hole, y, z)
            vol = 16 * (320 * 256 - area(hole))
            for kw in ({}, {'origin': (6000, 5000, 100), 'reload': True}):
                ps = self.tool(polys, **kw)
                self.assertEqual(len(ps), n); self.same_solid(ps, inside, vol); self.assertFalse(any('WARNING' in x for x in self.log), self.log)
            self.assertTrue(any('%d convex pieces' % n in x for x in self.log))
        self.assertGreaterEqual(min(RT.hole_margin(h) for h in RT.HOLES.values()), RT.MARGIN)

    def test_rotated_slab_with_a_hole(self):
        ang = (10, 25, 40); R = V.rot_matrix(ang); back = lambda q: [sum(R[r][k] * q[r] for r in range(3)) for k in range(3)]
        ps = self.tool(RT.holed_wall_polys(-8.0, 8.0, *SLAB, ROUND), origin=(6000, 5000, 100), angles=ang, reload=True)
        self.assertLessEqual(len(ps), 17)
        self.same_solid(ps, lambda x, y, z: abs(x) < 8 and abs(y) < 160 and -64 < z < 192 and not in_poly(ROUND, y, z), 16 * (320 * 256 - area(ROUND)), back=back)

    def test_concave_outlines(self):
        ell = [(0, 0), (100, 0), (100, 20), (20, 20), (20, 100), (0, 100)]
        arc = lambda r, k: [(r * math.cos(math.pi * i / 12), 40 + r * math.sin(math.pi * i / 12)) for i in range(13)][::k]
        arch = [(80.0, 0.0)] + arc(80, 1) + [(-80.0, 0.0), (-50.0, 0.0)] + arc(50, -1) + [(50.0, 0.0)]
        stairs = [(0, 0), (128, 0), (128, 64), (96, 64), (96, 48), (64, 48), (64, 32), (32, 32), (32, 16), (0, 16)]
        star = [((60 if i % 2 else 25) * math.sin(math.pi * i / 5), (60 if i % 2 else 25) * math.cos(math.pi * i / 5)) for i in range(10)][::-1]
        for name, prof, most in (('L', ell, 2), ('arch', arch, 14), ('stairs', stairs, 4), ('star', star, 6)):
            ps = self.tool(extrude(prof, -30.0, 30.0))
            self.assertLessEqual(len(ps), most, name); self.assertFalse(any('WARNING' in x for x in self.log), self.log)
            self.same_solid(ps, lambda x, y, z: abs(y) < 30 and in_poly(prof, x, z), 60 * area(prof))
            if name in ('L', 'stairs'): self.assertFalse(any('verts' in p for p in ps))       # axis-aligned cuts are written as boxes

    def test_one_face_round_the_hole(self):
        """a hole joined to its face's outline by an edge used both ways, instead of a face cut into parts"""
        out = [(-160.0, -64.0), (160.0, -64.0), (160.0, 192.0), (-160.0, 192.0)]; h = DIAMOND[::-1]
        ring = out + out[:1] + h + h[:1]; fr = [(8.0, *p) for p in ring]; polys = [fr, [(-8.0, *p) for p in ring][::-1]]
        for loop in (out, h): polys += [[(-8.0, *a), (-8.0, *b), (8.0, *b), (8.0, *a)] for a, b in zip(loop, loop[1:] + loop[:1])]
        res = MH.pieces(polys); self.assertEqual((res.kind, len(res.pieces), res.warn), ('decomposed', 4, False))
        ps = [{'mins': list(p.corners[0]), 'maxs': list(p.corners[1])} if p.box else SM.convex_piece(p.corners) for p in res.pieces]
        self.same_solid(ps, lambda x, y, z: abs(x) < 8 and abs(y) < 160 and -64 < z < 192 and not in_poly(DIAMOND, y, z), 16 * (320 * 256 - area(DIAMOND)))

    def test_several_solids_and_a_cavity_in_one_mesh(self):
        two = self.tool(RT.box_polys((0, 0, 0), (10, 10, 10)) + RT.ramp_polys(60, 5, 5, 40, 20))
        self.assertEqual(sorted('verts' in p for p in two), [False, True])
        hollow = RT.box_polys((-30, -30, -30), (30, 30, 30)) + [f[::-1] for f in RT.box_polys((-10, -10, -10), (10, 10, 10))]
        ps = self.tool(hollow); self.assertEqual(len(ps), 6)
        self.same_solid(ps, lambda x, y, z: max(abs(x), abs(y), abs(z)) < 30 and not max(abs(x), abs(y), abs(z)) < 10, 60 ** 3 - 20 ** 3)

    def test_warped_quad(self):
        polys = RT.box_polys((-32, -32, 0), (32, 32, 32)); lift = lambda p: (p[0], p[1], 48.0) if p == (32, 32, 32) else p
        ps = self.tool([[lift(p) for p in f] for f in polys]); self.assertEqual(len(ps), 1); self.assertIn([32, 32, 48], ps[0]['verts'])

    def test_open_convex_mesh_uses_its_hull(self):
        whole = RT.ramp_polys(0, 0, 32, 100, 50); full = self.tool(whole)
        open_ = [f for f in whole if any(p[2] > 0 for p in f)]; self.assertEqual(len(open_), 4)          # the bottom deleted
        self.assertEqual(self.tool(open_), full); self.assertTrue(any('open' in x and 'hull' in x for x in self.log)); self.assertFalse(any('WARNING' in x for x in self.log))

    def test_open_concave_mesh_uses_its_bounds(self):
        ell = extrude([(0, 0), (100, 0), (100, 20), (20, 20), (20, 100), (0, 100)], 0.0, 30.0)
        self.assertEqual(self.tool(ell[:2] + ell[3:]), [{'mins': [0, 0, 0], 'maxs': [100, 30, 100]}])
        self.assertTrue(any('WARNING' in x and 'bounding box' in x for x in self.log), self.log)
        # a slab whose hole lost its inner faces: every face left lies on the hull, but the hull shuts the hole: say so
        slab = [f for f in RT.holed_wall_polys(-8.0, 8.0, *SLAB, TRI) if not all((p[1], p[2]) in TRI for p in f)]
        self.tool(slab); self.assertTrue(any('WARNING' in x and 'closes any hole' in x for x in self.log), self.log)

    def test_piece_cap(self):
        hole = [(56 * math.cos(2 * math.pi * i / 90), 44 + 56 * math.sin(2 * math.pi * i / 90)) for i in range(90)]
        ps = self.tool(RT.holed_wall_polys(-8.0, 8.0, *SLAB, hole))
        self.assertLessEqual(len(ps), 64); self.assertTrue(any('WARNING tr mesh 1' in x and 'limit of 64' in x for x in self.log), self.log)
        planes = [piece_planes(p) for p in ps]; rng = random.Random(3)       # the hole is still there, a hair smaller; the wall is still solid
        for _ in range(1500):
            q = (rng.uniform(-7.9, 7.9), rng.uniform(-159, 159), rng.uniform(-63, 191)); d = math.hypot(q[1], q[2] - 44)
            solid = any(max(MH.dot(n, q) - e for n, e in pl) < 0.01 for pl in planes)
            if d < 54: self.assertFalse(solid, q)
            elif d > 56.1: self.assertTrue(solid, q)

    def test_too_many_pieces_on_one_mover(self):
        self.tool(*[RT.ramp_polys(0, 70 * i, 32, 100, 50) for i in range(151)]); self.assertTrue(any('151 collision pieces' in x for x in self.log))

    def test_refresh_gives_the_same_table(self):
        ps = self.tool(RT.holed_wall_polys(-8.0, 8.0, *SLAB, ROUND), RT.ramp_polys(0, 0, 32, 100, 50), origin=(6000.5, 5000.25, 100), angles=(0, 37, 0), reload=True)
        m = V.Map(data=self.m.dumps()); c = ctx(); t = SM.run(m, c, 'tr', 's', 'scripts/s.vjs')
        self.assertTrue(any('refreshing the table only' in x for x in c.log)); self.assertEqual(json.dumps(t['groups'][0]['pieces']['tr']), json.dumps(ps))

    def test_same_name_copies(self):
        def two(second):
            m, _ = blank(); tm = V.Map(watervol.TEMPLATE)
            for o, polys in (((0, 0, 0), RT.holed_wall_polys(-8.0, 8.0, *SLAB, ROUND)), ((7000.3, -9000.7, 11.1), second)):
                t = m.new_entity('func_tracktrain', list(o), {'targetname': 'tr', 'target': 'a', 'spawnflags': '16'})
                ms = RT.closed_mesh(m, tm, polys, 'materials/dev/reflectivity_50.vmat', t)
                dmx.set_(m.E[ms], b'origin', dmx.T_V3, [float(x) for x in o]); dmx.set_(m.E[ms], b'angles', dmx.T_QANG, [0.0, 37.0, 0.0])
            m.new_entity('path_track', [0, 0, 0], {'targetname': 'a', 'target': 'b'}); m.new_entity('path_track', [300, 0, 0], {'targetname': 'b'})
            return SM.run(V.Map(data=m.dumps()), ctx(), 'tr', 's', 'scripts/s.vjs')
        self.assertEqual(len(two(RT.holed_wall_polys(-8.0, 8.0, *SLAB, ROUND))['groups'][0]['pieces']['tr']), 16)
        with self.assertRaises(SystemExit): two(RT.holed_wall_polys(-8.0, 8.0, *SLAB, DIAMOND))


class ScriptCopies(unittest.TestCase):
    OLD = '// pieces may one day have .verts; see p.verts\n%s\nconst MOVER = {"version": 2, "groups": [], "inputs": {}};\n%s\nfor (const g of MOVER.groups) use(g.pieces, p.mins);  // not p.verts\n' % (SM.BEGIN, SM.END)
    WEDGE = {'version': 2, 'groups': [{'pieces': {'tr': [SM.convex_piece([(0, 0, 0), (9, 0, 0), (0, 9, 0), (0, 0, 9)])]}}], 'inputs': {}}
    BOXES = {'version': 2, 'groups': [{'pieces': {'tr': [{'mins': [0, 0, 0], 'maxs': [1, 1, 1]}]}}], 'inputs': {}}

    def setUp(self): self.d = tempfile.mkdtemp(); self.js = os.path.join(self.d, 'x.js')
    def tearDown(self): shutil.rmtree(self.d, ignore_errors=True)
    def put(self, s):
        with open(self.js, 'w', encoding='utf-8', newline='') as f: f.write(s)

    def test_script_without_convex_pieces_refused(self):
        self.put(self.OLD)
        with self.assertRaises(SystemExit) as cm: SM.write_js(self.js, self.WEDGE)
        self.assertIn('tools/scriptmover.js', str(cm.exception)); self.assertIn('tr has', str(cm.exception))
        with open(self.js, encoding='utf-8') as f: self.assertEqual(f.read(), self.OLD)
        SM.write_js(self.js, self.BOXES)                                       # boxes only: any copy will do
        with self.assertRaises(SystemExit): SM.write_js(self.js, self.WEDGE)

    def test_script_with_convex_pieces_accepted(self):
        for code in ('if (p.verts && p.verts.length) hull(p);', 'const { mins, maxs, verts } = p;', 'const q = p["verts"];'):
            self.put(self.OLD + code + '\n'); SM.write_js(self.js, self.WEDGE); SM.write_js(self.js, self.WEDGE)      # and over its own table
            with open(self.js, encoding='utf-8') as f: self.assertIn('"verts": [[0.0, 0.0, 0.0]', f.read())

    def test_the_template_takes_them(self):
        shutil.copy(os.path.join(TOOLS, 'scriptmover.js'), self.js); SM.write_js(self.js, self.WEDGE)

    def test_refused_before_the_map_is_saved(self):
        m, _ = blank(); tm = V.Map(watervol.TEMPLATE); t = m.new_entity('func_tracktrain', [0, 0, 0], {'targetname': 'tr', 'target': 'a', 'spawnflags': '16'})
        RT.closed_mesh(m, tm, RT.ramp_polys(0, 0, 32, 100, 50), 'materials/dev/reflectivity_50.vmat', t)
        m.new_entity('path_track', [0, 0, 0], {'targetname': 'a', 'target': 'b'}); m.new_entity('path_track', [300, 0, 0], {'targetname': 'b'})
        src, out = os.path.join(self.d, 'a.vmap'), os.path.join(self.d, 'b.vmap'); m.save(src); self.put(self.OLD)
        with self.assertRaises(SystemExit), contextlib.redirect_stdout(io.StringIO()):
            SM.main([src, out, '--movers', 'tr', '--script', 's', '--cs-script', 'scripts/s.vjs', '--js', self.js])
        self.assertFalse(os.path.exists(out))


class RampTestMap(unittest.TestCase):
    def test_builds_and_converts(self):
        """make_ramp_test.py on a bare map (the real one starts from Valve's template), the real tool, and the simulator's smoke run"""
        d = tempfile.mkdtemp()
        try:
            out, js, tj = (os.path.join(d, x) for x in ('ramp_test.vmap', 'ramp_test.js', 'table.json')); shutil.copy(os.path.join(TOOLS, 'scriptmover.js'), js)
            with contextlib.redirect_stdout(io.StringIO()) as log: self.assertEqual(RT.main([watervol.TEMPLATE, out, '--js', js, '--table', tj]), 0)
            self.assertNotIn('WARNING', log.getvalue())
            m = V.Map(out); self.assertEqual(len([e for e in m.by_class('func_brush') if m.name(e).startswith('lane')]), 10); self.assertFalse(m.by_class('func_tracktrain'))
            with open(tj, encoding='utf-8') as f: t = json.load(f)
            n = {k: len(p) for g in t['groups'] for k, p in g['pieces'].items()}
            self.assertEqual(n, {'lane1_ramp30': 1, 'lane2_ramp30fast': 1, 'lane3_ramp45': 1, 'lane4_ramp60': 1, 'lane5_parked': 1, 'lane6_tri': 3, 'lane7_v': 3,
                                 'lane8_round': 16, 'lane9_box': 1, 'lane10_scoop': 1})
            self.assertEqual(t['inputs']['Stop'], [{'target': 'lane*', 'cmd': 'Stop', 'value': ''}])
            for b in m.by_class('func_button'): self.assertTrue(all(m.conn_tuple(c)[1:3] == ('ramp_script', 'RunScriptInput') for c in m.conns(b)))
            node = shutil.which('node')
            if node:
                r = subprocess.run([node, os.path.join(TOOLS, 'tests', 'scriptmover_sim.mjs'), 'table=' + tj], capture_output=True, text=True, timeout=120)
                self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-2000:])
        finally:
            shutil.rmtree(d, ignore_errors=True)


def by(m, n): return SM.by_name(m, n)[0]


if __name__ == '__main__':
    unittest.main()
