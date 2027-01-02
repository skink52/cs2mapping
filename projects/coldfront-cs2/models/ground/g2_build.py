"""g2_build.py: rebuilds the whole winter ground set from nothing into out/addon (materials/coldfront/ground2) and out/addon/ground2.json.

  python g2_build.py                 everything         python g2_build.py sett grass      only the layers these belong to (and the .vmat files again)
  python g2_build.py --out <folder>  somewhere else     python g2_build.py --jobs 4        painters at the same time (default: half the cores, at least 2)
  python g2_build.py sett --variant b      sets G2_VARIANT=b for the painters and writes to out/var_b (only while a family still has two ways to paint it)
Needs numpy, scipy, numba, pillow, opencv-python-headless. A painter is a function without arguments in g2_<family>.py -> {layer: dict(unit, col, nrm, rough, h, ao)}: linear colour, normal, roughness, height in units, occlusion.
AI-generated for skink52. Rendered in software, not seen in CS2."""
import os, sys, time
JOBS = int(sys.argv[sys.argv.index('--jobs') + 1]) if '--jobs' in sys.argv else max(2, (os.cpu_count() or 4) // 2)
os.environ.setdefault('NUMBA_NUM_THREADS', str(max(1, (os.cpu_count() or 4) // JOBS))); os.environ.setdefault('OMP_NUM_THREADS', '2'); sys.dont_write_bytecode = True
if '--variant' in sys.argv: os.environ['G2_VARIANT'] = sys.argv[sys.argv.index('--variant') + 1]
import importlib, json
from concurrent.futures import ProcessPoolExecutor
import numpy as np, cv2
import gtex as GT
import g2_table as TB, g2_vmats as VM
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, 'out', 'addon')


def u8(a): return (np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)


def save(f, a): cv2.imwrite(f + '.part.png', a, [cv2.IMWRITE_PNG_COMPRESSION, 3]); os.replace(f + '.part.png', f + '.png')      # whole or not at all: others may be looking


def paint(job):
    """runs one painter and saves its layers. Mean colour is set exactly (TB.COLOUR), height goes to 0..1 between its .2 and 99.8 per cent"""
    fn, tex = job; cv2.setNumThreads(1); t0 = time.time(); m, f = fn.split('.'); r = getattr(importlib.import_module(m), f)(); w = lambda n, k, a: save('%s/cf_g2_%s_%s' % (tex, n, k), a); out = {}
    for n, d in r.items():
        assert d['col'].shape == (2048, 2048, 3), (n, d['col'].shape)
        col = GT.to_mean(d['col'].astype(np.float32), '#' + TB.COLOUR[n]); lo, hi = np.percentile(d['h'][::2, ::2], [.2, 99.8]); nr = d['nrm'] / np.linalg.norm(d['nrm'], axis=-1, keepdims=True)
        w(n, 'color', u8(GT.SRGB(np.clip(col / TB.GREY, 0, .92)))[..., ::-1]); w(n, 'normal', u8(nr * .5 + .5)[..., ::-1]); w(n, 'rough', u8(d['rough'])); w(n, 'height', u8((d['h'] - lo) / max(hi - lo, 1e-6))); w(n, 'ao', u8(d['ao']))
        out[n] = dict(unit=TB.LAYER[n][1], mean='#%02x%02x%02x' % tuple(int(v * 255 + .5) for v in GT.SRGB(col.reshape(-1, 3).mean(0))), rough=round(float(d['rough'].mean()), 3), height=[round(float(lo), 2), round(float(hi), 2)])
    print('%-20s %5.1f s  %s' % (fn, time.time() - t0, ' '.join(out)), flush=True); return out


def macro(tex, res=1024):
    """large light and dark patches over all layers: one picture for 4,096 u, middle grey = no change"""
    t = GT.T(4096, res, 'macro'); l = .75 * t.noise('l', 200, 1500, 1.1) + .45 * t.noise('m', 60, 300, .8); w = t.noise('w', 400, 2000, 1); a = np.clip(.5 + .052 * np.stack([l + .22 * w, l, l - .22 * w], -1), .30, .70); a += .5 - a.mean((0, 1)); cv2.imwrite(tex + '/cf_g2_macro.png', u8(a)[..., ::-1])


def main(argv):
    if '-h' in argv or '--help' in argv: print(__doc__); return
    t0 = time.time(); out = os.path.abspath(argv[argv.index('--out') + 1]) if '--out' in argv else os.path.join(HERE, 'out', 'var_' + argv[argv.index('--variant') + 1]) if '--variant' in argv else OUT; skip = {argv.index(k) + 1 for k in ('--out', '--jobs', '--variant') if k in argv}; only = [a for i, a in enumerate(argv) if a[:2] != '--' and i not in skip]
    tex = out + '/' + VM.REL; os.makedirs(tex, exist_ok=True); bad = [k for k in only if k not in TB.LAYER and k != 'overlays']
    if bad: raise SystemExit('no such layer: %s. Known: %s' % (', '.join(bad), ', '.join(TB.LAYER)))
    jobs = sorted({v[0] for k, v in TB.LAYER.items() if not only or k in only}); have = [j for j in jobs if os.path.exists(os.path.join(HERE, j.split('.')[0] + '.py'))]; T = {}
    if set(jobs) - set(have): print('not written yet:', ', '.join(sorted(set(jobs) - set(have))))
    if not only or not os.path.exists(tex + '/cf_g2_macro.png'): macro(tex)
    with ProcessPoolExecutor(min(JOBS, max(1, len(have)))) as ex:
        for r in ex.map(paint, [(j, tex) for j in have]): T.update(r)
    ov = []
    if os.path.exists(HERE + '/g2_overlay.py'): import g2_overlay as OV; ov = OV.paint(tex) if not only or 'overlays' in only else OV.LIST
    lock = open(out + '/.lock', 'w')                                                   # several people build into one folder: one after the other from here on
    try: import fcntl; fcntl.flock(lock, fcntl.LOCK_EX)
    except ImportError: pass
    own, miss = VM.write(out, [o for o in ov if os.path.exists('%s/cf_g2_%s_mask.png' % (tex, o[0]))]); j = out + '/layers2.json'; L = json.load(open(j)) if os.path.exists(j) else {}; L.update(T); json.dump(L, open(j, 'w'), indent=1)
    print('%d materials, %d overlays, %.0f MB, %.0f s%s' % (len(own['g']), len(own['m']), sum(os.path.getsize(tex + '/' + f) for f in os.listdir(tex)) / 1e6, time.time() - t0, '; without pictures yet: ' + ', '.join(miss) if miss else '')); return 0


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
