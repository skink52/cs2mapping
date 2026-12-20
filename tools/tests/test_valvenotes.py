"""valvenotes.py: a hand-written, synthetic GetNewsForApp fixture (tools/tests/data/valvenotes_fixture.json: made-up identifiers, no
Valve text) against a fixture repo folder written in the test. Sections kept, identifiers pulled, the ones the repo never mentions
flagged, --since. No network.

  python -m unittest discover -s tools/tests -p "test_valvenotes.py" -v
"""
import contextlib, datetime as dt, io, json, os, shutil, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import valvenotes as VN

FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'valvenotes_fixture.json')
TYPINGS = """declare module "cs_script/point_script" {
    class Widget {
        KnownCall(): void;
    }
}
"""


class ValveNotes(unittest.TestCase):
    def setUp(self):
        self.repo = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.repo, 'docs'))
        with open(os.path.join(self.repo, 'docs', 'gotchas.md'), 'w') as f: f.write('| sv_fixture_known_cvar | set it to 1 |\n')
        with open(os.path.join(self.repo, 'docs', 'typings.d.ts'), 'w') as f: f.write(TYPINGS)
        os.makedirs(os.path.join(self.repo, 'tools', 'tests', 'data'))
        shutil.copy(FIX, os.path.join(self.repo, 'tools', 'tests', 'data', 'valvenotes_fixture.json'))   # must not count as a mention
        with open(FIX, encoding='utf-8') as f: self.data = json.load(f)

    def tearDown(self): shutil.rmtree(self.repo, ignore_errors=True)

    def test_sections_and_lines(self):
        secs = VN.sections(self.data['appnews']['newsitems'][0]['contents'])
        self.assertEqual([n for n, _ in secs], ['MAPS', 'MAP SCRIPTING', 'GAMEPLAY', 'MISC'])
        self.assertEqual(secs[1][1], ['Added Widget.SpinFixture', 'Added Widget.KnownCall', 'Added the env_fixture_gadget entity'])
        plain = VN.sections(self.data['appnews']['newsitems'][1]['contents'])
        self.assertEqual(plain[0][0], 'WORKSHOP')

    def test_identifiers(self):
        self.assertEqual(VN.identifiers('Fixture servers now need the -fixture_round_files startup flag'), [('flag', '-fixture_round_files')])
        self.assertEqual(VN.identifiers('Added Widget.SpinFixture'), [('call', 'Widget.SpinFixture')])
        self.assertEqual(VN.identifiers('Added the env_fixture_gadget entity and map_2'), [('name', 'env_fixture_gadget')])
        self.assertEqual(VN.identifiers('.vjs files in the addon'), [('file', '.vjs')])
        self.assertEqual(VN.identifiers('Stability improvements, well-known pre-cache.'), [])

    def test_report_flags_unmentioned(self):
        rep = VN.report(self.data, VN.RepoText(self.repo))
        flagged = {(r['date'], ln['section'], tuple(ln['missing'])) for r in rep for ln in r['lines']}
        self.assertEqual(flagged, {
            ('2026-09-21', 'MAP SCRIPTING', ('Widget.SpinFixture',)),          # KnownCall is declared in the typings' class
            ('2026-09-21', 'MAP SCRIPTING', ('env_fixture_gadget',)),
            ('2026-09-21', 'MISC', ('-fixture_round_files',)),                # sv_fixture_known_cvar is in docs: not flagged
            ('2026-11-18', 'WORKSHOP', ('fixture_ws_upload_flag',)),
        })                                                                     # GAMEPLAY is not a kept section
        rep = VN.report(self.data, VN.RepoText(self.repo), show_all=True)
        covered = [ln for r in rep for ln in r['lines'] if not ln['missing']]
        self.assertEqual(sorted(ln['line'] for ln in covered), ['Added Widget.KnownCall', 'Added sv_fixture_known_cvar'])

    def test_since_and_sections(self):
        rep = VN.report(self.data, VN.RepoText(self.repo), since=dt.date(2026, 10, 1))
        self.assertEqual([r['date'] for r in rep], ['2026-11-18'])
        rep = VN.report(self.data, VN.RepoText(self.repo), keep=('GAMEPLAY',))
        self.assertEqual([ln['missing'] for r in rep for ln in r['lines']], [['sv_fixture_gameplay_only']])

    def test_cli_json(self):
        out = os.path.join(self.repo, 'r.json')
        b = io.StringIO()
        with contextlib.redirect_stdout(b): code = VN.main(['--file', FIX, '--repo', self.repo, '--json', out])
        self.assertEqual(code, 0)
        self.assertIn('4 lines name something the repo never mentions', b.getvalue())
        with open(out, encoding='utf-8') as f: d = json.load(f)
        self.assertEqual((d['level'], d['manual_check_required'], d['flagged'], d['last_date']), ('untested', True, 4, '2026-11-18'))

    def test_bad_file_exit_2(self):
        with contextlib.redirect_stderr(io.StringIO()): self.assertEqual(VN.main(['--file', os.path.join(self.repo, 'missing.json')]), 2)


if __name__ == '__main__':
    unittest.main()
