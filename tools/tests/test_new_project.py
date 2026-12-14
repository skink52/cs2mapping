"""`python cs2mapping.py new-project`: the starter template (create/starter/) copied with its names filled in, and the licence pair.

  python -m unittest discover -s tools/tests -p "test_new_project.py" -v
"""
import contextlib, io, os, shutil, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cs2mcp_fixtures as _F; _F.need_repo('create', 'cs2mapping.py')   # the PC copy has no create / cs2mapping.py
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [REPO, os.path.join(REPO, 'create', 'test')]
import cs2mapping, api


class NewProject(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def make(self, *a, **kw):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            rc = cs2mapping.new_project(*a, dest_root=self.root, **kw)
        return rc, out.getvalue()

    def test_files_names_and_licence(self):
        rc, out = self.make('mg_demo', addon='mg_demo_addon')
        self.assertEqual(rc, 0)
        d = os.path.join(self.root, 'mg_demo')
        for f in ('README.md', 'NOTES.md', 'TESTING.md', 'run.py', 'deploy.txt', 'src/mg_demo.js', 'test/entities.json',
                  'LICENSE', 'LICENSE-CC-BY-NC-4.0.txt'):
            self.assertTrue(os.path.isfile(os.path.join(d, f)), f)
        for dp, _, fns in os.walk(d):
            for fn in fns:
                with open(os.path.join(dp, fn), encoding='utf-8') as fh:
                    self.assertNotIn("__NAME__", fh.read() + fn)
        with open(os.path.join(d, 'run.py'), encoding='utf-8') as f: run = f.read()
        self.assertIn("ADDON = 'mg_demo_addon'", run)
        with open(os.path.join(d, 'README.md'), encoding='utf-8') as f: self.assertIn('AI-generated code', f.read())
        with open(os.path.join(d, 'NOTES.md'), encoding='utf-8') as f: self.assertIn('**Status: Active**', f.read())
        with open(os.path.join(d, 'LICENSE'), encoding='utf-8') as f: lic = f.read()
        for must in ('PolyForm Noncommercial License 1.0.0', 'Required Notice: Copyright (c)', 'Attribution: "mg_demo by skink52"'):
            self.assertIn(must, lic)
        with open(os.path.join(d, 'LICENSE-CC-BY-NC-4.0.txt'), encoding='utf-8') as f:
            self.assertIn('Attribution-NonCommercial 4.0 International', f.read())
        self.assertFalse(os.path.exists(d + '.part'))

    def test_script_calls_only_current_api(self):
        self.make('mg_demo')
        decls = api.parse(os.path.join(REPO, 'create', 'test', 'point_script.d.ts'))
        unknown, dep = api.check(decls, os.path.join(self.root, 'mg_demo', 'src', 'mg_demo.js'))
        self.assertEqual((unknown, dep), ([], []))

    def test_author_and_refusals(self):
        rc, _ = self.make('mg_x', author='someone')
        with open(os.path.join(self.root, 'mg_x', 'LICENSE'), encoding='utf-8') as f: lic = f.read()
        self.assertIn('Required Notice: Copyright (c) %s someone' % cs2mapping.time.strftime('%Y'), lic)
        self.assertEqual(self.make('mg_x')[0], 1)                      # exists: nothing written
        self.assertEqual(self.make('Bad Name')[0], 2)
        self.assertEqual(self.make('../escape')[0], 2)
        self.assertEqual(sorted(os.listdir(self.root)), ['mg_x'])


    def test_project_outside_the_repo_or_on_another_drive(self):
        from unittest import mock
        real = os.path.relpath
        def other_drive(path, start=None):                       # the repo on D:, the new folder on C: (CI's Windows runner)
            if start == cs2mapping.REPO: raise ValueError("path is on mount 'C:', start on mount 'D:'")
            return real(path, start)
        with mock.patch.object(cs2mapping.os.path, 'relpath', side_effect=other_drive):
            rc, out = self.make('mg_far')
        self.assertEqual(rc, 0)
        self.assertIn(os.path.abspath(os.path.join(self.root, 'mg_far')), out)
        self.assertEqual(cs2mapping._rel(os.path.join(cs2mapping.REPO, 'projects', 'x')), 'projects/x')


if __name__ == '__main__':
    unittest.main()
