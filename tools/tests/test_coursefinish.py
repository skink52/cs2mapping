"""coursefinish: end trigger rewired to the io script's Finish, the script section added / replaced, and the section's behaviour on the
mock engine (finish order scores, countdown slay, first-round knife). AI-generated."""
import os, shutil, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
sys.path.insert(0, HERE)
import coursefinish as C, vmapedit as V


def read(p):
    with open(p, encoding='utf-8') as f: return f.read()

REPO = os.path.abspath(os.path.join(HERE, '..', '..'))


def make_addon(root, addon='mg_test_course'):
    d = os.path.join(root, addon, 'maps'); os.makedirs(d)
    m = V.Map(os.path.join(REPO, 'tools', 'box_template.vmap'))
    m.new_entity('info_player_terrorist', [0, 0, 0], {})
    end = m.new_entity('trigger_teleport', [500, 0, 0], {'targetname': 'winner', 'target': 'winnertp', 'spawnflags': '4097'})
    m.add_conn(end, 'OnStartTouch', 'loserhurt', 'Enable', '', 10)
    auto = m.new_entity('logic_auto', [0, 0, 64], {'spawnflags': '1'})
    m.add_conn(auto, 'OnMapSpawn', 'winner', 'Disable')
    m.add_conn(auto, 'OnMapSpawn', 'server_cmd', 'Command', 'mp_autokick 0')
    btn = m.new_entity('func_button', [480, 0, 0], {'targetname': 'endbutton'})
    m.add_conn(btn, 'OnPressed', 'kill', 'Enable', '', 5)
    m.save(os.path.join(d, addon + '.vmap'))
    return os.path.join(root, addon)


class Wiring(unittest.TestCase):
    def setUp(s):
        s.tmp = tempfile.mkdtemp(); os.environ['CS2MAP_BACKUPS'] = os.path.join(s.tmp, 'bk')
    def tearDown(s): shutil.rmtree(s.tmp, ignore_errors=True)

    def outputs(s, m):
        return {(m.name(e) or m.cls(e)): [m.conn_tuple(c)[:4] for c in m.conns(e)] for e in m.entities() if m.conns(e)}

    def test_rewire_and_rerun(s):
        content = make_addon(s.tmp)
        C.run(content, 'winner', drop=['endbutton'])
        vmap = os.path.join(content, 'maps', 'mg_test_course.vmap')
        m = V.Map(vmap); out = s.outputs(m)
        s.assertEqual(out['winner'], [('OnStartTouch', 'mg_test_course_io_script', 'RunScriptInput', 'Finish')])
        s.assertEqual(out['logic_auto'], [('OnMapSpawn', 'server_cmd', 'Command', 'mp_autokick 0')])   # winner.Disable gone, the rest kept
        s.assertNotIn('endbutton', out)
        w = [e for e in m.entities() if m.name(e) == 'winner'][0]
        s.assertEqual(m.P(w, 'target'), '')
        s.assertEqual([m.P(e, 'cs_script') for e in m.by_class('point_script')], ['maps/scripts/mg_test_course_io.vjs'])
        js = read(os.path.join(content, 'maps', 'scripts', 'mg_test_course_io.js'))
        s.assertEqual(js.count(C.SECTION_START), 1)
        C.run(content, 'winner')                                   # rerun: one script entity, one section, one output
        m = V.Map(vmap)
        s.assertEqual(len(m.by_class('point_script')), 1)
        s.assertEqual(len(s.outputs(m)['winner']), 1)
        js2 = read(os.path.join(content, 'maps', 'scripts', 'mg_test_course_io.js'))
        s.assertEqual(js2, js)

    def test_unnamed_end_gets_a_name(s):
        content = make_addon(s.tmp)
        m = V.Map(os.path.join(content, 'maps', 'mg_test_course.vmap'))
        i = [e for e in m.entities() if m.name(e) == 'winner'][0]
        m.setp(i, 'targetname', ''); m.save(os.path.join(content, 'maps', 'mg_test_course.vmap'))
        log = C.run(content, '#%d' % i, dry=True)
        s.assertIn('end trigger #%d named %s' % (i, C.END_NAME), log)


class Section(unittest.TestCase):
    SEC = C.section([100, 80], 10, 60)

    def test_existing_script_keeps_its_code(s):
        old = 'import { Instance } from "cs_script/point_script";\n\n' + C.THINK_LOOP + '\nInstance.OnScriptInput("Cmd_0", () => {});\n'
        js = C.script_text(old, 'mg_x', 'mg_x_io_script', s.SEC)
        s.assertIn('Cmd_0', js); s.assertIn('const FINISH_SCORES = [100, 80];', js)
        for name in C.TYPES + ('Console',): s.assertRegex(js.split('\n')[0], r'\b%s\b' % name)
        s.assertEqual(C.script_text(js, 'mg_x', 'mg_x_io_script', C.section([50], 5, 30)).count(C.SECTION_START), 1)

    def test_no_think_loop_refused(s):
        with s.assertRaises(SystemExit): C.script_text('Instance.SetThink(() => {});\n', 'mg_x', 'mg_x_io_script', s.SEC)


@unittest.skipUnless(shutil.which('node'), 'needs node for the mock engine')
class Mock(unittest.TestCase):
    def test_scenario(s):
        import cs2mcp_fixtures as F
        F.need_create()                                            # the mock engine lives in create/test (not in the PC copy)
        tmp = tempfile.mkdtemp()
        try:
            p = os.path.join(tmp, 'mg_x_io.js')
            with open(p, 'w', encoding='utf-8') as f: f.write(C.script_text(None, 'mg_x', 'mg_x_io_script', C.section([100, 80, 65, 50], 10, 60)))
            r = subprocess.run(['node', os.path.join(REPO, 'create', 'test', 'mock_point_script.mjs'), p, 'players=8', 'seconds=100', 'round=300',
                                'noinputs=Finish', 'scenario=' + os.path.join(HERE, 'coursefinish_scenario.mjs')],
                               capture_output=True, text=True, timeout=300)
            s.assertIn('OK: no errors', r.stdout, r.stdout[-2000:])
        finally: shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__': unittest.main()
