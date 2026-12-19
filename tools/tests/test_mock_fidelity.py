"""create/test/mock_point_script.mjs matches CS2 where it used to hide bugs: a second OnScriptInput handler is ignored and flagged,
hooks=all|first|last, GameRules.TerminateRound / AddTeamScore / GetTeamScore / StartWarmup / EndWarmup, save data carried between
runs (save=), the size limit (savemax=) and the write-rate checks, ServerCommand applied at the end of the tick (cmdnow: at once).
Plus api.py --check's WARN for a name or hook registered twice. Simulated in the mock engine (fixtures in mock_fidelity/). AI-generated."""
import os, shutil, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cs2mcp_fixtures as F

FIX = os.path.join(HERE, 'mock_fidelity')
MOCK = os.path.join(F.CREATE, 'test', 'mock_point_script.mjs')


def mock(script, *args):
    r = subprocess.run(['node', MOCK, os.path.join(FIX, script)] + [a.replace('@FIX', FIX) for a in args],
                       capture_output=True, text=True, timeout=120)
    return r.returncode, r.stdout + r.stderr


@unittest.skipUnless(shutil.which('node'), 'needs node for the mock engine')
class Mock(unittest.TestCase):
    def setUp(s): F.need_create()

    def test_duplicate_input_keeps_first(s):
        rc, out = mock('dup_input.js', 'players=2', 'seconds=2', 'noinputs=go', 'scenario=@FIX/dup_input_scenario.mjs')
        s.assertEqual(rc, 1, out)
        s.assertIn('Callback "go" already registered (CS2 ignores this one)', out)
        s.assertIn('dup_input_scenario.mjs: all checks passed', out)     # the first handler ran

    def test_hooks_modes(s):
        for mode, want in (('all', 'a=1 b=1'), ('first', 'a=1 b=0'), ('last', 'a=0 b=1')):
            rc, out = mock('hooks.js', 'players=2', 'seconds=1', 'hooks=' + mode, 'scenario=@FIX/hooks_scenario.mjs')
            s.assertEqual(rc, 0, out); s.assertIn('hooks ran ' + want, out, mode)
            s.assertIn('registered more than once (hooks=%s' % mode, out)

    def test_terminate_round_scores_warmup(s):
        rc, out = mock('rounds.js', 'players=4', 'seconds=12', 'noinputs=t,ct,draw,score,warm,endwarm', 'scenario=@FIX/rounds_scenario.mjs')
        s.assertEqual(rc, 0, out[-3000:])
        s.assertIn('rounds_scenario.mjs: all checks passed', out)
        s.assertIn('team scores T 0 CT 0', out)                           # EndWarmup starts the match again (the mock's reading)

    def test_save_carried_between_runs(s):
        tmp = tempfile.mkdtemp()
        try:
            f = os.path.join(tmp, 'save.txt')
            for n in ('1', '2'):
                rc, out = mock('save.js', 'players=2', 'seconds=2', 'noinputs=big,twice,spam', 'save=' + f)
                s.assertEqual(rc, 0, out)
                with open(f, encoding='utf-8') as fh: s.assertEqual(fh.read(), n)
        finally: shutil.rmtree(tmp, ignore_errors=True)

    def test_savemax_throws(s):
        rc, out = mock('save.js', 'players=2', 'seconds=2', 'noinputs=big,twice,spam', 'fire=big@1', 'savemax=1000')
        s.assertEqual(rc, 1, out); s.assertIn('2000 bytes, over savemax=1000', out)
        rc, out = mock('save.js', 'players=2', 'seconds=2', 'noinputs=big,twice,spam', 'fire=big@1')   # 2000 bytes is under the 1 MB default
        s.assertEqual(rc, 0, out)

    def test_save_rate(s):
        rc, out = mock('save.js', 'players=2', 'seconds=3', 'noinputs=big,twice,spam', 'fire=twice@1')
        s.assertEqual(rc, 1, out); s.assertIn('SetSaveData called more than once in one tick', out)
        rc, out = mock('save.js', 'players=2', 'seconds=4', 'noinputs=big,twice,spam', 'fire=spam@1')
        s.assertEqual(rc, 1, out); s.assertIn('more than about once a second', out)

    def test_server_command_queued(s):
        rc, out = mock('cmd.js', 'players=2', 'seconds=3', 'noinputs=cmd,read', 'fire=cmd@1,read@2', 'scenario=@FIX/cmd_scenario.mjs')
        s.assertEqual(rc, 1, out)
        s.assertIn('cmd now=undefined later=7 setconvar=400', out)          # old value in the same tick; SetConvar at once
        s.assertIn('read of mp_roundtime in the same tick ServerCommand set it', out)

    def test_cmdnow_restores_old_behaviour(s):
        rc, out = mock('cmd.js', 'players=2', 'seconds=3', 'noinputs=cmd,read', 'fire=cmd@1,read@2', 'scenario=@FIX/cmd_scenario.mjs', 'cmdnow')
        s.assertEqual(rc, 0, out); s.assertIn('cmd now=7 later=7 setconvar=400', out)

    def test_unknown_hooks_mode(s):
        rc, out = mock('hooks.js', 'seconds=1', 'hooks=some')
        s.assertEqual(rc, 2, out)


class ApiWarn(unittest.TestCase):
    def setUp(s):
        F.need_create(); sys.path.insert(0, os.path.join(F.CREATE, 'test'))
        import api; s.api = api

    def test_duplicate_names_warned(s):
        w = s.api.duplicates(os.path.join(FIX, 'dup_input.js'))
        s.assertEqual(len(w), 1, w); s.assertEqual(w[0][0], 5); s.assertIn('script input "go" registered again (first at line 4', w[0][1])
        w = s.api.duplicates(os.path.join(FIX, 'hooks.js'))
        s.assertEqual(len(w), 1, w); s.assertIn('Instance.OnRoundStart registered again', w[0][1])
        s.assertEqual(s.api.duplicates(os.path.join(FIX, 'rounds.js')), [])   # different names: nothing

    def test_warn_does_not_fail(s):
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf): rc = s.api.main(['--strict', '--check', os.path.join(FIX, 'dup_input.js')])
        s.assertEqual(rc, 0, buf.getvalue()); s.assertIn('WARN script input "go"', buf.getvalue()); s.assertIn('1 warning (never fail)', buf.getvalue())


if __name__ == '__main__': unittest.main()
