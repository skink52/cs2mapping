"""autoport.py step `mapchecks`, second half: tools/compiledcheck.py and tools/navcheck.py on the built .vpk (compiled_checks).
compiledcheck is a test double (it needs Source 2 Viewer CLI and a real compiled map): a stub in a temp tools folder that prints a
canned report and exits with the code the test asks for. navcheck is the real tool, run on a VPK written here holding a synthetic
nav (tools/tests/test_navcheck.py's writer), an empty nav, or no nav. Each case runs the real step through autoport.run_steps in a
child process with a temp pipeline folder (CS2PORT), so the map's state, notes and hold decision are autoport's own. No CS2.

  python -m unittest discover -s autoport/tests -p "test_compiled_checks.py" -v
"""
import json, os, shutil, struct, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
AUTOPORT = os.path.dirname(HERE); TOOLS = os.path.join(os.path.dirname(AUTOPORT), 'tools')
sys.path[:0] = [TOOLS, os.path.join(TOOLS, 'tests')]
from test_navcheck import write_nav

BUILD = r'''
import sys; sys.path.insert(0, %(tools)r)
import dmx, vmapedit as V, watervol as W
m = V.Map(W.TEMPLATE)
for n in list(m.children(m.world)): m.remove_node(n)
tm = V.Map(W.TEMPLATE); tnode = tm.children(tm.world)[0]
w = dmx.geta(m.E[m.world], b'children')[2]
w.append(W.box(m, tm, tnode, [0, 0, -16], [1024, 1024, 0], b'materials/dev/reflectivity_50.vmat'))
m.new_entity('info_player_terrorist', %(spawn)r, {})
m.save(%(out)r)
'''

# compiledcheck stand-in: logs its argv, prints the report in FAKE_CC_REPORT (or a stderr line), exits FAKE_CC_EXIT
STUB_CC = r'''
import json, os, sys
open(os.environ['FAKE_CALLS'], 'a').write(json.dumps(['compiledcheck'] + sys.argv[1:]) + '\n')
rep = os.environ.get('FAKE_CC_REPORT')
if rep: print(open(rep).read())
else: print('compiledcheck: Source2Viewer-CLI not found', file=sys.stderr)
sys.exit(int(os.environ.get('FAKE_CC_EXIT', '0')))
'''
# navcheck: the repo's real tool, with its argv logged
SHIM_NAV = r'''
import json, os, runpy, sys
open(os.environ['FAKE_CALLS'], 'a').write(json.dumps(['navcheck'] + sys.argv[1:]) + '\n')
sys.path.insert(0, %(tools)r)
sys.argv[0] = os.path.join(%(tools)r, 'navcheck.py')
runpy.run_path(sys.argv[0], run_name='__main__')
'''

CHILD = r'''
import argparse, json, os, sys
sys.path[:0] = [%(autoport)r, %(tools)r]
import common, autoport
autoport.TOOLS = %(stubs)r                      # stub compiledcheck + navcheck shim; no reach.py / perfcheck.py there
m = autoport.Map('mg_test', %(run)r, opts=argparse.Namespace(allow_missing=%(allow)r))
m.vmap, m.vpk = %(vmap)r, %(vpk)r
m.state['done'] = %(done)r
ok = autoport.run_steps(m, ['mapchecks'])
print('RESULT ' + json.dumps({'ok': ok, 'notes': [[i['kind'], i['text']] for i in m.state['issues']], 'held': bool(autoport.holding(m)),
                              'files': sorted(os.listdir(%(run)r))}))
'''


def write_vpk(path, files):
    """a VPK v1 directory file with every file's bytes in its preload (tools/vpk.py reads that back)"""
    tree = bytearray()
    by_ext = {}
    for name, data in files.items():
        d, _, f = name.rpartition('/'); stem, _, ext = f.rpartition('.')
        by_ext.setdefault(ext, {}).setdefault(d or ' ', []).append((stem, data))
    for ext, dirs in by_ext.items():
        tree += ext.encode() + b'\0'
        for d, items in dirs.items():
            tree += d.encode() + b'\0'
            for stem, data in items:
                tree += stem.encode() + b'\0' + struct.pack('<IHHIIH', 0, len(data), 0x7fff, 0, 0, 0xffff) + data
            tree += b'\0'
        tree += b'\0'
    tree += b'\0'
    with open(path, 'wb') as f: f.write(struct.pack('<III', 0x55aa1234, 1, len(tree)) + bytes(tree))


def report(io_lost=(), unresolved=None, note=None):
    refs = {'references': 12, 'files': 3, 'unresolved': unresolved or {}, 'unresolved_count': sum(len(v) for v in (unresolved or {}).values()), 'allowed': {}}
    if note: refs['note'] = note
    return {'map': 'mg_test', 'level': 'Compiled (output checked)', 'manual_check_required': True, 'sections': {
        'io': {'vmap_edges': 4, 'compiled_edges': 4 - len(io_lost), 'io_lost': list(io_lost), 'io_added': [], 'dangling_targets': {}, 'dangling_parents': {}},
        'entities': {'vmap_entities': 2, 'compiled_entities': 2, 'entities_lost': [], 'entities_added': [], 'expected_lost': {}, 'expected_added': {}},
        'refs': refs,
        'cubemaps': {'findings': []}, 'sounds': {'used': 0, 'unknown_events': {}}}}

LOST = {'class': 'func_button', 'name': 'b1', 'output': 'OnPressed', 'target': 'door1', 'input': 'Open', 'param': '', 'delay': 0, 'times': -1}


class CompiledChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = tempfile.mkdtemp(prefix='autoport_compiled_')
        cls.vmaps = {}
        for key, spawn in (('on', [256, 256, 8]), ('off', [5000, 5000, 8])):
            p = os.path.join(cls.base, 'mg_test_%s.vmap' % key)
            r = subprocess.run([sys.executable, '-c', BUILD % {'tools': TOOLS, 'out': p, 'spawn': spawn}], capture_output=True, text=True)
            assert r.returncode == 0, r.stderr
            cls.vmaps[key] = p

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.base, ignore_errors=True)

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='case_', dir=self.base)
        self.port = os.path.join(self.tmp, 'cs2port'); os.makedirs(self.port)
        self.run_dir = os.path.join(self.tmp, 'run'); os.makedirs(self.run_dir)
        self.stubs = os.path.join(self.tmp, 'tools'); os.makedirs(self.stubs)
        with open(os.path.join(self.stubs, 'compiledcheck.py'), 'w') as f: f.write(STUB_CC)
        with open(os.path.join(self.stubs, 'navcheck.py'), 'w') as f: f.write(SHIM_NAV % {'tools': TOOLS})
        self.calls = os.path.join(self.tmp, 'calls.jsonl')
        self.vpk = os.path.join(self.tmp, 'mg_test.vpk')

    def child(self, rep=None, code=0, nav=b'default', done=('build',), allow=False, vmap='on', vpk=True):
        if vpk: write_vpk(self.vpk, {} if nav is None else {'maps/mg_test.nav': write_nav() if nav == b'default' else nav})
        env = dict(os.environ, CS2PORT=self.port, CS2MAPPING=os.path.dirname(AUTOPORT), PYTHONIOENCODING='utf-8',
                   CS2MAP_CACHE=os.path.join(self.tmp, 'cache'), FAKE_CALLS=self.calls, FAKE_CC_EXIT=str(code))
        env.pop('FAKE_CC_REPORT', None)
        if rep is not None:
            p = os.path.join(self.tmp, 'report.json')
            with open(p, 'w') as f: json.dump(rep, f)
            env['FAKE_CC_REPORT'] = p
        src = CHILD % {'autoport': AUTOPORT, 'tools': TOOLS, 'stubs': self.stubs, 'run': self.run_dir, 'vmap': self.vmaps[vmap],
                       'vpk': self.vpk, 'done': list(done), 'allow': allow}
        r = subprocess.run([sys.executable, '-c', src], capture_output=True, text=True, env=env, cwd=self.tmp, timeout=600)
        line = [l for l in r.stdout.splitlines() if l.startswith('RESULT ')]
        self.assertTrue(line, r.stdout[-1500:] + r.stderr[-1500:])
        res = json.loads(line[0][7:])
        res['calls'] = []
        if os.path.exists(self.calls):
            with open(self.calls) as f: res['calls'] = [json.loads(l)[0] for l in f]
        res['text'] = ' | '.join(t for _, t in res['notes'])
        return res

    def kinds(self, res, prefix):
        return [k for k, t in res['notes'] if t.startswith(prefix)]

    def test_clean_build_reports_without_holding(self):
        res = self.child(report())
        self.assertTrue(res['ok'])
        self.assertEqual(res['calls'], ['compiledcheck', 'navcheck'])
        self.assertFalse(res['held'], res['notes'])
        self.assertEqual(self.kinds(res, 'Compiled check'), ['minor'])
        self.assertIn('Compiled check (Compiled (output checked)): I/O 4 of 4 vmap connections compiled, 0 lost', res['text'])
        self.assertEqual(self.kinds(res, 'Nav check'), ['minor'])
        self.assertIn('4 areas, 2 islands', res['text'])
        self.assertIn('mg_test_compiledcheck.json', res['files'])
        self.assertIn('mg_test_navcheck.json', res['files'])

    def test_exit_1_lost_io_and_refs_hold(self):
        res = self.child(report([LOST], {'maps/mg_test/world.vwrld_c': ['materials/gone.vmat']}), code=1)
        self.assertTrue(res['held'], res['notes'])
        self.assertEqual(self.kinds(res, 'Compiled check: 1 connections'), ['io'])
        self.assertIn('func_button b1 OnPressed > door1 Open', res['text'])
        self.assertEqual(self.kinds(res, 'Compiled check: 1 references'), ['missing'])
        self.assertIn('materials/gone.vmat', res['text'])

    def test_allow_missing_lets_unresolved_refs_through(self):
        res = self.child(report(unresolved={'a.vmdl_c': ['materials/gone.vmat']}), code=1, allow=True)
        self.assertEqual(self.kinds(res, 'Compiled check: 1 references'), ['missing'])
        self.assertFalse(res['held'], res['notes'])
        res = self.child(report([LOST]), code=1, allow=True)
        self.assertTrue(res['held'], res['notes'])          # lost I/O is an 'io' hold, which --allow-missing does not lift

    def test_exit_1_unexplained_still_holds(self):
        res = self.child(report(), code=1)
        self.assertTrue(res['held'], res['notes'])
        self.assertIn('exited 1 with no lost I/O', res['text'])

    def test_refs_without_pak01_do_not_hold(self):
        res = self.child(report(unresolved={'a.vmdl_c': ['materials/x.vmat']}, note='CS2 pak01 not found under X: stock references cannot resolve'), code=1)
        self.assertFalse(res['held'], res['notes'])
        self.assertIn('were not counted', res['text'])

    def test_could_not_run_is_minor(self):
        res = self.child(None, code=2)
        self.assertFalse(res['held'], res['notes'])
        self.assertIn('compiledcheck.py not run on mg_test.vpk (exit 2): compiledcheck: Source2Viewer-CLI not found', res['text'])
        self.assertEqual(res['calls'], ['compiledcheck', 'navcheck'])        # navcheck still runs

    def test_empty_nav_is_a_minor_note(self):
        res = self.child(report(), nav=write_nav(areas=[], links={}, ladders=()))
        self.assertEqual(self.kinds(res, 'Nav check'), ['minor'])
        self.assertIn('the nav is empty (0 areas)', res['text'])
        self.assertFalse(res['held'])

    def test_no_nav_file_is_flagged(self):
        res = self.child(report(), nav=None)
        self.assertEqual(self.kinds(res, 'Nav check'), ['review'])
        self.assertIn('NO .nav FILE', res['text'])
        self.assertFalse(res['held'])

    def test_spawn_off_the_nav_is_review_not_hold(self):
        res = self.child(report(), vmap='off')
        self.assertEqual(self.kinds(res, 'Nav check'), ['review'])
        self.assertIn('first error: info_player_terrorist', res['text'])
        self.assertFalse(res['held'])

    def test_nothing_runs_without_a_build(self):
        res = self.child(report(), done=())
        self.assertEqual(res['calls'], [])
        self.assertFalse([t for _, t in res['notes'] if t.startswith(('Compiled', 'compiledcheck', 'Nav', 'navcheck'))], res['notes'])

    def test_build_without_vpk(self):
        res = self.child(report(), vpk=False)
        self.assertEqual(res['calls'], [])
        self.assertEqual(self.kinds(res, 'Compiled checks not run'), ['minor'])


if __name__ == '__main__':
    unittest.main()
