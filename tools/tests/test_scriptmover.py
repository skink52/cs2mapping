"""scriptmover.py: trains to never-solid func_brushes and the version 2 table for tools/scriptmover.js (paths with corners and loops,
path_track outputs and flags, train inputs and outputs, several paths, templates, kill triggers, refresh). Synthetic maps built from
tools/box_template.vmap.

  python -m unittest discover -s tools/tests -p "test_scriptmover.py" -v
"""
import json, os, shutil, subprocess, sys, tempfile, types, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import vmapedit as V, watervol, scriptmover as SM, dmx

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


def by(m, n): return SM.by_name(m, n)[0]


if __name__ == '__main__':
    unittest.main()
