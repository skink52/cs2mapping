"""autoport.py step `mapchecks`: tools/reach.py and tools/perfcheck.py on the built map, report-only (never a holding note).
Runs the real step in a child process with a temp pipeline folder (CS2PORT) and a map built on tools/box_template.vmap: a floor
with an open edge (a void edge for reach.py) and a spawn. No CS2, no map content.

  python -m unittest discover -s autoport/tests -p "test_mapchecks.py" -v
"""
import json, os, shutil, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
AUTOPORT = os.path.dirname(HERE); TOOLS = os.path.join(os.path.dirname(AUTOPORT), 'tools')

BUILD = r'''
import sys; sys.path.insert(0, %(tools)r)
import dmx, vmapedit as V, watervol as W
m = V.Map(W.TEMPLATE)
for n in list(m.children(m.world)): m.remove_node(n)
tm = V.Map(W.TEMPLATE); tnode = tm.children(tm.world)[0]
w = dmx.geta(m.E[m.world], b'children')[2]
w.append(W.box(m, tm, tnode, [0, 0, -16], [1024, 1024, 0], b'materials/dev/reflectivity_50.vmat'))      # floor, open on every side
m.new_entity('info_player_terrorist', [512, 512, 8], {})
m.save(%(out)r)
'''

CHILD = r'''
import json, os, sys, types
sys.path[:0] = [%(autoport)r, %(tools)r]
import common, autoport
autoport.TOOLS = %(tools)r                       # the repo's tools (the real run uses the PC copy)
if len(sys.argv) > 1: autoport.MAPCHECK_SECONDS = float(sys.argv[1])
notes = []
m = types.SimpleNamespace(addon='mg_test', vmap=%(vmap)r, run_dir=%(run)r, note=lambda kind, text, reopen=False: notes.append([kind, text]))
autoport.mapchecks(m)
print('RESULT ' + json.dumps({'notes': notes, 'files': sorted(os.listdir(%(run)r)), 'steps': common.BUILD_STEPS, 'hold': list(common.HOLD_KINDS)}))
'''


class MapChecks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='autoport_mapchecks_')
        self.port = os.path.join(self.tmp, 'cs2port'); os.makedirs(self.port)
        self.run_dir = os.path.join(self.tmp, 'run'); os.makedirs(self.run_dir)
        self.vmap = os.path.join(self.tmp, 'mg_test.vmap')
        r = subprocess.run([sys.executable, '-c', BUILD % {'tools': TOOLS, 'out': self.vmap}], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def child(self, *args, vmap=None):
        env = dict(os.environ, CS2PORT=self.port, CS2MAPPING=os.path.dirname(AUTOPORT), PYTHONIOENCODING='utf-8', CS2MAP_CACHE=os.path.join(self.tmp, 'cache'))
        code = CHILD % {'autoport': AUTOPORT, 'tools': TOOLS, 'vmap': vmap or self.vmap, 'run': self.run_dir}
        r = subprocess.run([sys.executable, '-c', code] + list(args), capture_output=True, text=True, env=env, cwd=self.tmp, timeout=600)
        line = [l for l in r.stdout.splitlines() if l.startswith('RESULT ')]
        self.assertTrue(line, r.stdout[-1500:] + r.stderr[-1500:])
        return json.loads(line[0][7:])

    def test_reports_without_holding(self):
        res = self.child()
        self.assertEqual(res['steps'][:2], ['build', 'mapchecks'])
        kinds = [k for k, _ in res['notes']]
        self.assertFalse(set(kinds) & set(res['hold']), res['notes'])
        texts = ' | '.join(t for _, t in res['notes'])
        self.assertIn('Reach check: 1 void edge', texts)                       # the open floor edge
        self.assertIn('Draw cost:', texts)
        self.assertIn('mg_test_reach.json', res['files'])
        self.assertIn('mg_test_perfcheck.json', res['files'])
        self.assertIn('mg_test_reach.png', res['files'])

    def test_timeout_is_a_minor_note(self):
        res = self.child('0.001')
        self.assertEqual([k for k, _ in res['notes']], ['minor', 'minor'], res['notes'])
        self.assertTrue(all('not run' in t for _, t in res['notes']))

    def test_no_map_no_notes(self):
        res = self.child(vmap=os.path.join(self.tmp, 'missing.vmap'))
        self.assertEqual(res['notes'], [])


if __name__ == '__main__':
    unittest.main()
