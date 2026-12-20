"""Pass / step names: stage_d.py, run_pass.py and run_c.py refuse a name they don't know (exit 2, a difflib suggestion, nothing run and
nothing written), and the known-name sets match what run() acts on (20 Dec 2026). No map content, no CS2.

  python -m unittest discover -s tools/tests -p "test_passnames.py" -v
"""
import os, re, shutil, subprocess, sys, tempfile, unittest
TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
import stage_c, stage_d, csgocompat


def read(p):
    with open(p, encoding='utf-8') as f: return f.read()


def run_body_names(path, var):
    s = read(path)
    body = s[s.index('\ndef run('):s.index("if __name__")]
    names = set(re.findall(r"'(\w+)' (?:not )?in %s\b" % var, body))
    for t in re.findall(r"for p in \(([^)]*)\)", body): names |= set(re.findall(r"'(\w+)'", t))
    return names


class Sets(unittest.TestCase):
    def test_stage_c_set_matches_run(s):
        s.assertEqual(stage_c.KNOWN_STEPS, run_body_names(os.path.join(TOOLS, 'stage_c.py'), 'steps') | set(csgocompat.PASSES))

    def test_stage_d_set_matches_run(s):
        s.assertEqual(stage_d.KNOWN_PASSES, run_body_names(os.path.join(TOOLS, 'stage_d.py'), 'passes') | set(csgocompat.PASSES))

    def test_stage_c_default_list_is_known(s):
        m = re.search(r"steps = passes or \[([^\]]+)\]", read(os.path.join(TOOLS, 'stage_c.py')))
        s.assertEqual(set(re.findall(r"'(\w+)'", m.group(1))) - stage_c.KNOWN_STEPS, set())

    def test_run_c_default_list_is_known(s):
        m = re.search(r"else \[p for p in \[([^\]]+)\]", read(os.path.join(TOOLS, 'run_c.py')))
        s.assertEqual(set(re.findall(r"'(\w+)'", m.group(1))) - stage_c.KNOWN_STEPS, set())

    def test_autoport_stage_d_names_are_known(s):
        ap = read(os.path.join(REPO, 'autoport', 'autoport.py')); pr = read(os.path.join(REPO, 'autoport', 'profiles.py'))
        names = set(re.findall(r"'(\w+)'\)", re.search(r"AUTO_PASSES = \[(.*)\]", ap).group(1)))
        names |= set(re.findall(r"chosen\.append\(\('', '(\w+)'\)\)", ap))
        names |= set(re.findall(r"vis='(\w+)'", pr)) | {'visfit', 'visfit_detail', 'visfit_lean'}
        for t in re.findall(r"passes=\(([^)]*)\)", pr): names |= set(re.findall(r"'(\w+)'", t))
        s.assertTrue(len(names) > 8, names)
        s.assertEqual(names - stage_d.KNOWN_PASSES, set())


class Parse(unittest.TestCase):
    def test_parse(s):
        names, errs = stage_c.parse_names('beams, lights,,probefix', stage_d.KNOWN_PASSES)
        s.assertEqual(names, ['beams', 'lights', 'probefix']); s.assertEqual(errs, [])
        names, errs = stage_c.parse_names('beams,probfix', stage_d.KNOWN_PASSES)
        s.assertEqual(len(errs), 1); s.assertIn("unknown pass 'probfix'", errs[0]); s.assertIn('probefix', errs[0])
        s.assertEqual(stage_c.parse_names(' , ', stage_d.KNOWN_PASSES)[1], ['no pass names given'])
        s.assertNotIn('did you mean', stage_c.parse_names('zzzzzz', stage_d.KNOWN_PASSES)[1][0])


class Cli(unittest.TestCase):
    """the real scripts on a temp root: a bad name exits 2 before the map is read or anything is written"""
    def setUp(s):
        s.root = tempfile.mkdtemp(prefix='passnames_'); s.addon = 'x_test'
        s.maps = os.path.join(s.root, 'content', s.addon, 'maps'); os.makedirs(s.maps)
        shutil.copy(os.path.join(TOOLS, 'box_template.vmap'), os.path.join(s.maps, s.addon + '.vmap'))
        s.log = os.path.join(s.maps, s.addon + '_cleanup_log.txt')
        with open(s.log, 'w', encoding='utf-8') as f: f.write('CS2 post-import clean - x_test\n')

    def tearDown(s): shutil.rmtree(s.root, ignore_errors=True)

    def tree(s):
        return sorted(os.path.relpath(os.path.join(d, f), s.root) for d, _, fs in os.walk(s.root) for f in fs)

    def call(s, script, *args):
        return subprocess.run([sys.executable, os.path.join(TOOLS, script)] + list(args), capture_output=True, text=True, timeout=120)

    def check_refused(s, script, names, want):
        before = s.tree(); log = read(s.log)
        r = s.call(script, s.addon, s.root, names)
        s.assertEqual(r.returncode, 2, r.stderr + r.stdout)
        s.assertIn(want, r.stderr); s.assertIn('nothing run, nothing written', r.stderr)
        s.assertEqual(s.tree(), before); s.assertEqual(read(s.log), log)
        s.assertFalse(os.path.exists(os.path.join(s.root, 'out')))
        return r

    def test_stage_d_typo(s):
        r = s.check_refused('stage_d.py', 'beams,probfix', "unknown pass 'probfix'")
        s.assertIn('did you mean probefix', r.stderr)

    def test_run_pass_typo(s):
        r = s.check_refused('run_pass.py', 'trigmatt', "unknown step 'trigmatt'")
        s.assertIn('trigmat', r.stderr)

    def test_run_pass_stage_d_only_name(s):
        s.check_refused('run_pass.py', 'navseed', "unknown step 'navseed'")     # a stage D pass, not a stage C step

    def test_run_c_typo(s):
        s.check_refused('run_c.py', 'lihgts', "unknown step 'lihgts'")

    def test_missing_argument(s):
        for script in ('stage_d.py', 'run_pass.py'):
            r = s.call(script, s.addon, s.root)
            s.assertEqual(r.returncode, 2); s.assertIn('usage:', r.stderr)

    def test_known_name_still_runs(s):
        r = s.call('stage_d.py', s.addon, s.root, 'navseed')
        s.assertEqual(r.returncode, 0, r.stderr)
        out = read(os.path.join(s.root, 'out', s.addon, 'maps', s.addon + '_cleanup_log.txt'))
        s.assertIn('Follow-up pass', out); s.assertIn('navseed', out)


if __name__ == '__main__':
    unittest.main()
