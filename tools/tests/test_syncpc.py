"""tools/syncpc.py (cs2mapping.py sync-pc): the PC copy against the clone, by content; --apply copies new and changed files only.
A throwaway git repo and workspace in temp folders; no CS2, nothing outside them is touched.

  python -m unittest discover -s tools/tests -p "test_syncpc.py" -v
"""
import io, os, shutil, subprocess, sys, tempfile, unittest
from contextlib import redirect_stdout
TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)
import syncpc as S


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f: f.write(data if isinstance(data, bytes) else data.encode())


def git(repo, *a):
    subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@t', '-c', 'commit.gpgsign=false'] + list(a), cwd=repo,
                   check=True, capture_output=True)


class SyncPC(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='syncpc_')
        self.repo, self.ws, self.cs2 = (os.path.join(self.tmp, x) for x in ('repo', 'ws', 'cs2'))
        r = self.repo
        write(os.path.join(r, 'tools', 'a.py'), 'A = 1\n')
        write(os.path.join(r, 'tools', 'b.py'), 'B = 1\n')
        write(os.path.join(r, 'tools', 'c.py'), 'C = 1\n')
        write(os.path.join(r, 'tools', 'weapons', 'w.py'), 'W\n')
        write(os.path.join(r, 'autoport', 'x.py'), 'X = 1\n')
        write(os.path.join(r, 'docs', 'porting', 'pipeline.md'), '# pipeline\n')
        write(os.path.join(r, 'scripts', 'build_maps.ps1'), '# 1024\n')
        write(os.path.join(r, 'scripts', 'vmap_refs.py'), 'R\n')
        git(r, 'init', '-q'); git(r, 'add', '-A'); git(r, 'commit', '-q', '-m', 'one')
        write(os.path.join(r, 'tools', 'b.py'), 'B = 2\n'); git(r, 'commit', '-q', '-am', 'two')
        write(os.path.join(r, 'tools', 'new_wip.py'), 'WIP\n')                          # untracked
        w = self.ws
        write(os.path.join(w, 'tools', 'a.py'), b'A = 1\r\n')                          # same, CRLF only
        write(os.path.join(w, 'tools', 'b.py'), 'B = 1\n')                             # an older committed version
        write(os.path.join(w, 'tools', 'c.py'), 'C = 1  # edited on the PC\n')          # matches no version
        write(os.path.join(w, 'tools', 'pc_only.py'), 'P\n')
        write(os.path.join(w, 'build_maps.ps1'), '# 2048\n')
        self.roots = {'workspace': w, 'cs2_root': self.cs2}

    def tearDown(self): shutil.rmtree(self.tmp, ignore_errors=True)

    def states(self, **kw):
        return {i['repo']: i['state'] for i in S.plan(self.repo, self.roots, **kw)['items']}

    def test_states(self):
        st = self.states()
        self.assertEqual(st['tools/a.py'], 'same')
        self.assertEqual(st['tools/b.py'], 'changed')
        self.assertEqual(st['tools/c.py'], 'pc-edited')
        self.assertEqual(st['autoport/x.py'], 'new')
        self.assertEqual(st['docs/porting/pipeline.md'], 'new')
        self.assertEqual(st['scripts/build_maps.ps1'], 'kept')
        self.assertEqual(st['scripts/vmap_refs.py'], 'new')
        self.assertEqual(st['tools/new_wip.py'], 'untracked')
        self.assertNotIn('tools/weapons/w.py', st)
        p = S.plan(self.repo, self.roots)
        self.assertEqual([os.path.basename(x) for x in p['pc_only']], ['pc_only.py'])
        self.assertEqual(self.states(untracked=True)['tools/new_wip.py'], 'new')
        self.assertEqual(self.states(force=True)['tools/c.py'], 'changed')

    def test_targets(self):
        t = {i['repo']: i['pc'] for i in S.plan(self.repo, self.roots)['items']}
        self.assertEqual(t['docs/porting/pipeline.md'], os.path.join(self.ws, 'cs2_port_pipeline.md'))
        self.assertEqual(t['scripts/vmap_refs.py'], os.path.join(self.cs2, 'game', 'csgo', 'import_scripts', 'vmap_refs.py'))
        self.assertEqual(t['autoport/x.py'], os.path.join(self.ws, 'autoport', 'x.py'))

    def test_dry_run_writes_nothing(self):
        with redirect_stdout(io.StringIO()) as out:
            code = S.main([], repo=self.repo, roots=self.roots)
        self.assertEqual(code, 1)
        self.assertIn('dry run', out.getvalue())
        self.assertFalse(os.path.exists(os.path.join(self.ws, 'autoport', 'x.py')))
        self.assertEqual(open(os.path.join(self.ws, 'tools', 'b.py')).read(), 'B = 1\n')

    def test_apply(self):
        with redirect_stdout(io.StringIO()):
            code = S.main(['--apply'], repo=self.repo, roots=self.roots)
        self.assertEqual(code, 0)
        rd = lambda *p: open(os.path.join(*p), 'rb').read()
        self.assertEqual(rd(self.ws, 'tools', 'b.py'), b'B = 2\n')
        self.assertEqual(rd(self.ws, 'autoport', 'x.py'), b'X = 1\n')
        self.assertEqual(rd(self.ws, 'cs2_port_pipeline.md'), b'# pipeline\n')
        self.assertEqual(rd(self.ws, 'tools', 'a.py'), b'A = 1\r\n')                  # same content: not rewritten
        self.assertEqual(rd(self.ws, 'tools', 'c.py'), b'C = 1  # edited on the PC\n')  # PC edit kept
        self.assertEqual(rd(self.ws, 'build_maps.ps1'), b'# 2048\n')                   # kept
        self.assertTrue(os.path.exists(os.path.join(self.ws, 'tools', 'pc_only.py')))  # never deleted
        self.assertFalse(os.path.exists(os.path.join(self.ws, 'tools', 'new_wip.py')))
        with redirect_stdout(io.StringIO()):
            self.assertEqual(S.main([], repo=self.repo, roots=self.roots), 0)         # nothing left (pc-edited isn't "to copy")

    def test_without_git(self):
        shutil.rmtree(os.path.join(self.repo, '.git'), ignore_errors=True)
        st = self.states()
        self.assertEqual(st['tools/b.py'], 'changed')             # no history to check against: plain changed
        self.assertEqual(st['tools/new_wip.py'], 'new')

    def test_uncommitted_copy_is_not_a_pc_edit(self):
        write(os.path.join(self.repo, 'tools', 'b.py'), 'B = 3  # uncommitted\n')
        with redirect_stdout(io.StringIO()):
            self.assertEqual(S.main(['--apply'], repo=self.repo, roots=self.roots), 0)
        write(os.path.join(self.repo, 'tools', 'b.py'), 'B = 4\n'); git(self.repo, 'commit', '-q', '-am', 'four')
        self.assertEqual(self.states()['tools/b.py'], 'changed')                          # sync-pc's own copy, not a PC edit
        self.assertEqual(self.states()['tools/c.py'], 'pc-edited')


if __name__ == '__main__':
    unittest.main()
