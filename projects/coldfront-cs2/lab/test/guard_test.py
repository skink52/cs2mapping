"""guard_test.py: starts itself through tools/desk.py and runs k4game.WindowGuard against a window that keeps trying to become active. No CS2.
Passes when that window never came in front on the user's desktop. AI-generated (Claude)."""
import os, subprocess, sys
sys.dont_write_bytecode = True
D = os.path.dirname(os.path.abspath(__file__)); T = os.path.join(os.path.dirname(D), 'tools'); sys.path.insert(0, T)
if not os.environ.get('LAB_DESK'):
    r = subprocess.run([sys.executable, '-u', T + '/desk.py', '--', sys.executable, '-u', os.path.abspath(__file__)], capture_output=True, text=True)
    ok = r.returncode == 0 and 'focus_on_user_desktop=0' in r.stdout and r.stdout.count('dummy done') == 3
    print(r.stdout + r.stderr[-800:] + ('PASS' if ok else 'FAIL')); sys.exit(not ok)
import k4game as K
for mode in ('quiet', 'lift', 'force'):
    p = subprocess.Popen([sys.executable, '-u', D + '/dummy_window.py', mode]); g = K.WindowGuard(p.pid); g.start(); p.wait(20); g.stop = True; g.join(2)
    print(mode, 'guard saw', g.rect, 'incidents', g.log, 'moves', g.moves, flush=True)
