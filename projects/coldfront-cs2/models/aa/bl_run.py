"""bl_run.py: runs launchers/make.py (and any script here that needs the bpy wheel) under an installed Blender on Windows, with numba, scipy and Pillow of this PC's Python:
  blender.exe -b --factory-startup --python bl_run.py -- launchers/make.py at_e mesh tex lod out --jobs 2
Blender's Python and the PC's must have the same version (3.13 both). Its helper processes come back the same way; kit.py's file locks are switched off. AI-generated (Claude) for skink52."""
import sys, os, runpy, types, subprocess
a = sys.argv[sys.argv.index('--') + 1:]
import numpy          # Blender's own, before the PC's
sys.path.append(os.environ.get('CF_SITE', os.path.expandvars(r'%LOCALAPPDATA%\Programs\Python\Python313\Lib\site-packages')))
if os.name == 'nt': sys.modules['fcntl'] = types.SimpleNamespace(LOCK_EX=2, LOCK_NB=4, LOCK_UN=8, flock=lambda f, op: None); os.makedirs('/tmp', exist_ok=True)
import bpy
BL, ME, _P = bpy.app.binary_path, os.path.abspath(__file__), subprocess.Popen


class P(_P):
    def __init__(s, cmd, *x, **k):
        if isinstance(cmd, list) and cmd and cmd[0] == sys.executable: cmd = [BL, '-b', '--factory-startup', '--python', ME, '--'] + [c for c in cmd[1:] if c != '-B']
        super().__init__(cmd, *x, **k)


subprocess.Popen = P; sys.dont_write_bytecode = True; sys.argv = a; sys.path.insert(0, os.path.dirname(os.path.abspath(a[0]))); rc = 0
try: runpy.run_path(a[0], run_name='__main__')
except SystemExit as e: rc = e.code if isinstance(e.code, int) else int(e.code is not None); rc and print(e.code)
except BaseException:
    import traceback; traceback.print_exc(); rc = 1
sys.stdout.flush(); os._exit(rc)
