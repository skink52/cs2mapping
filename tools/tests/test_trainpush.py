"""trainpush.py: the trains' boxes into tools/trainpush.js's table, the point_script, warnings, refusals, and the table run in the sim.

  python -m unittest discover -s tools/tests -p "test_trainpush.py" -v
"""
import json, os, shutil, subprocess, sys, tempfile, types, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import vmapedit as V, trainpush as TP, dmx
from test_scriptmover import blank

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def ctx(): return types.SimpleNamespace(log=[])


class T(unittest.TestCase):
    def setUp(self):
        m, box = blank(); self.m = m; self.box = box
        self.l1 = m.new_entity('func_tracktrain', [0, 0, 32], {'targetname': 'ledge1', 'target': 'a1', 'spawnflags': '18'})
        box([-48, -32, 32], [48, 32, 48], self.l1)
        m.new_entity('path_track', [0, 0, 32], {'targetname': 'a1', 'target': 'b1'}); m.new_entity('path_track', [0, 64, 32], {'targetname': 'b1'})
        self.door = m.new_entity('func_tracktrain', [400, 0, 0], {'targetname': 'Door', 'target': 'd1', 'spawnflags': '2'})
        box([384, -96, 0], [416, -24, 96], self.door); box([384, 24, 0], [416, 96, 96], self.door)
        m.new_entity('path_track', [400, 0, 0], {'targetname': 'd1', 'target': 'd2'}); m.new_entity('path_track', [800, 0, 0], {'targetname': 'd2', 'target': 'd3'})
        m.new_entity('path_track', [800, 300, 100], {'targetname': 'd3'})
        m.new_entity('func_tracktrain', [0, 900, 0], {'targetname': 'other', 'target': 'a1'})

    def test_table_and_point_script(self):
        c = ctx(); t = TP.run(self.m, c, 'ledge*,door', 'tp_script', 'scripts/tp.vjs')
        self.assertEqual([x['name'] for x in t['trains']], ['ledge1', 'Door'])
        self.assertEqual(t['trains'][0]['pieces'], [{'mins': [-48, -32, 0], 'maxs': [48, 32, 16]}])
        self.assertEqual(len(t['trains'][1]['pieces']), 2)
        ps = [e for e in self.m.entities() if self.m.cls(e) == 'point_script']
        self.assertEqual(len(ps), 1); self.assertEqual(self.m.P(ps[0], 'cs_script'), 'scripts/tp.vjs')
        self.assertEqual(self.m.cls(self.l1), 'func_tracktrain')   # the trains are left as they are
        log = '\n'.join(c.log)
        self.assertIn('Door moves up or down', log); self.assertIn('Door has diagonal path segments', log)
        self.assertIn('Door turns with its path (Fixed Orientation off)', log)
        self.assertNotIn('ledge1 turns', log)
        # rerun: no second point_script, same table
        t2 = TP.run(self.m, ctx(), 'ledge*,door', 'tp_script', 'scripts/tp.vjs')
        self.assertEqual(t2, t)
        self.assertEqual(len([e for e in self.m.entities() if self.m.cls(e) == 'point_script']), 1)

    def test_refusals(self):
        self.assertIsNone(TP.run(self.m, ctx(), 'nothing*', 's', 'scripts/s.vjs'))
        dup = self.m.new_entity('func_tracktrain', [0, 2000, 0], {'targetname': 'ledge1', 'target': 'a1'})
        self.box([0, 2000, 0], [10, 2010, 10], dup)
        c = ctx(); self.assertIsNone(TP.run(self.m, c, 'ledge1', 's', 'scripts/s.vjs'))
        self.assertTrue(any('two different trains are both named ledge1' in x for x in c.log))
        self.m.new_entity('info_target', [0, 0, 0], {'targetname': 'taken'})
        self.assertIsNone(TP.run(self.m, ctx(), 'door', 'taken', 'scripts/s.vjs'))

    def test_written_template_runs_in_the_sim(self):
        t = TP.run(self.m, ctx(), 'ledge*,door', 'tp_script', 'scripts/tp.vjs')
        d = tempfile.mkdtemp()
        try:
            js = os.path.join(d, 'tp.js'); shutil.copy(os.path.join(TOOLS, 'trainpush.js'), js)
            TP.write_js(js, t)
            s = open(js, encoding='utf-8').read()
            body = s[s.index(TP.BEGIN) + len(TP.BEGIN):s.index(TP.END)].strip()
            self.assertTrue(body.startswith('const TABLE = ') and body.endswith(';'))
            self.assertEqual(json.loads(body[len('const TABLE = '):-1]), t)
            TP.write_js(js, t)   # rerun keeps one block
            self.assertEqual(open(js, encoding='utf-8').read().count(TP.BEGIN), 1)
            with self.assertRaises(SystemExit): TP.write_js(os.path.join(TOOLS, 'scriptmover.py'), t)
        finally: shutil.rmtree(d)
        if shutil.which('node'):
            r = subprocess.run(['node', os.path.join(TOOLS, 'tests', 'trainpush_sim.mjs')], capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-2000:])


if __name__ == '__main__':
    unittest.main()
