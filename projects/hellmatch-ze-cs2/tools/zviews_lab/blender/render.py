"""Render the zombie-view frames in Blender.

blender -b --factory-startup --python render.py -- [--frames ZIMPA,ZDMNB,...] [--res 1280] [--samples 64] [--out renders]
Each frame is built in a fresh scene and written to <out>/<NAME>.png (RGBA 16 bit, 4:3; post.py turns it into the
320x200 palette frame)."""
import os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import importlib
import zvlib as Z
import frames

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
arg = lambda k, d: argv[argv.index(k) + 1] if k in argv else d
names = arg('--frames', ','.join(frames.ALL)).split(',')
res = int(arg('--res', '1280'))
samples = int(arg('--samples', '64'))
out = os.path.abspath(os.path.join(HERE, arg('--out', 'renders')))
os.makedirs(out, exist_ok=True)
t00 = time.time()
for i, n in enumerate(names):
    t0 = time.time()
    Z.reset()
    frames.reset()
    Z.setup(res, samples, seed=1000 + i)
    frames.BUILD[n]()
    Z.render(os.path.join(out, n + '.png'))
    print('FRAME %s done %d/%d in %.1fs (total %.1fs)' % (n, i + 1, len(names), time.time() - t0, time.time() - t00), flush=True)
