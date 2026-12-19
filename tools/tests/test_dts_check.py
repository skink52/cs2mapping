"""create/test/dts_check.py: declarations added, removed and changed between two typings files, CR ignored, comment-only changes
told apart, exit codes, and the CI mode (--copies) on this checkout. Unit tested on two small fixture files. AI-generated."""
import io, os, shutil, sys, tempfile, unittest
from contextlib import redirect_stdout
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cs2mcp_fixtures as F

F.need_create()
sys.path.insert(0, os.path.join(F.CREATE, 'test'))
import dts_check as D  # noqa: E402

FIX = os.path.join(HERE, 'mock_fidelity')
OLD, NEW = os.path.join(FIX, 'old.d.ts'), os.path.join(FIX, 'new.d.ts')


def run(*argv):
    buf = io.StringIO()
    with redirect_stdout(buf): rc = D.main(list(argv))
    return rc, buf.getvalue()


class Diff(unittest.TestCase):
    def test_added_removed_changed(s):
        d = D.diff(D.read(OLD), D.read(NEW))
        s.assertFalse(d['same'])
        s.assertTrue(any(x.startswith('IGameRules.TerminateRound:') for x in d['added']), d)
        s.assertTrue(any(x.startswith('CSRoundEndReason.TERRORISTS_WIN') for x in d['added']), d)
        s.assertTrue(any(x.startswith('IGameRules.OldCall:') for x in d['removed']), d)
        s.assertEqual([x.split(':')[0] for x in d['changed']], ['IGameRules.GetRoundsPlayed'], d)   # a doc change alone is not a change

    def test_cli_exit_codes(s):
        rc, out = run('--dts', OLD, '--against', NEW)
        s.assertEqual(rc, 1, out); s.assertIn('+ IGameRules.TerminateRound', out); s.assertIn('- IGameRules.OldCall', out); s.assertIn('~ IGameRules.GetRoundsPlayed', out)
        rc, out = run('--dts', OLD, '--against', OLD)
        s.assertEqual(rc, 0, out); s.assertIn('SAME', out)
        rc, out = run('--dts', OLD, '--against', os.path.join(FIX, 'no_such.d.ts'))
        s.assertEqual(rc, 1, out); s.assertIn('MISSING', out)

    def test_crlf_and_comments(s):
        tmp = tempfile.mkdtemp()
        try:
            crlf, com = os.path.join(tmp, 'crlf.d.ts'), os.path.join(tmp, 'com.d.ts')
            text = D.read(OLD)
            with open(crlf, 'w', encoding='utf-8', newline='') as f: f.write(text.replace('\n', '\r\n'))
            with open(com, 'w', encoding='utf-8', newline='\n') as f: f.write(text.replace('gone soon', 'gone very soon'))
            s.assertEqual(run('--dts', OLD, '--against', crlf)[0], 0)
            rc, out = run('--dts', OLD, '--against', com)
            s.assertEqual(rc, 1); s.assertIn('comments or whitespace only', out)
        finally: shutil.rmtree(tmp, ignore_errors=True)


class Repo(unittest.TestCase):
    def test_copies_listed_and_in_step(s):                      # what CI runs
        labels = [l for l, _ in D.copies()]
        s.assertIn('hellmatch-ze-cs2:test/types/point_script.d.ts', labels)
        rc, out = run('--copies')
        s.assertEqual(rc, 0, out)


if __name__ == '__main__': unittest.main()
