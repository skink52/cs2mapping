"""build.py: paints every layer, writes the .vmat files, the tables and the macro picture into out/addon. python build.py [layer ...] paints only those. AI-generated (Claude) for skink52."""
import importlib, json, os, sys, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np, cv2
from gtex import *
import table as TB
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, 'out', 'addon'); REL = 'materials/coldfront/ground'; TEX = os.path.join(OUT, REL)


def macro(res=1024):
    """large light and dark patches over all layers: one picture for 4,096 u, turned 23 degrees, middle grey = no change. Form of Monsoon's mv_ground_macro.png"""
    t = T(4096, res, 'macro'); l = .75 * t.noise('l', 200, 1500, 1.1) + .45 * t.noise('m', 60, 300, .8); w = t.noise('w', 400, 2000, 1); a = .5 + .052 * np.stack([l + .22 * w, l, l - .22 * w], -1); a = np.clip(a, .30, .70); a += .5 - a.mean((0, 1)); cv2.imwrite(os.path.join(TEX, 'cf_ground_macro.png'), (a[..., ::-1] * 255 + .5).astype(np.uint8)); return float(a.std())


def paint(job):
    cv2.setNumThreads(1); t0 = time.time(); m, f = job.split('.'); r = getattr(importlib.import_module(m), f)(); out = {}
    for k, d in r.items():
        lo, hi = save(TEX, k, d['col'], d['nrm'], d['rough'], d.get('blend', d['h']), d['ao']); c = d['col'].reshape(-1, 3).mean(0); out[k] = dict(unit=int(d['unit']), res=d['h'].shape[0], target=d['target'], mean='#%02x%02x%02x' % tuple(int(v * 255 + .5) for v in SRGB(c)), dLab=round(float(np.linalg.norm(lab(c) - lab(C(d['target'])))), 2), rough=round(float(d['rough'].mean()), 2), height=[round(lo, 2), round(hi, 2)], light_max=round(float(np.percentile(d['col'].mean(-1), 99.9)), 2))
    print('%-22s %5.1f s' % (job, time.time() - t0), flush=True); return out


def main(only=()):
    bad = [k for k in only if k not in TB.LAYER]
    if bad: raise SystemExit('no such layer: %s. Known: %s' % (', '.join(bad), ', '.join(TB.LAYER)))
    os.makedirs(TEX, exist_ok=True); p = os.path.join(HERE, 'out', 'layers.json'); L = json.load(open(p)) if only and os.path.exists(p) else {}; jobs = sorted({v[0] for k, v in TB.LAYER.items() if not only or k in only}, key=lambda j: j)
    with ProcessPoolExecutor(2) as ex:
        for r in ex.map(paint, jobs): L.update(r)
    macro(); json.dump(L, open(p, 'w'), indent=1); print('%-14s %5s %5s  %-8s %-8s %5s %5s' % ('layer', 'unit', 'res', 'wanted', 'got', 'dLab', 'rough')); [print('%-14s %5d %5d  %-8s %-8s %5.2f %5.2f' % (k, v['unit'], v['res'], v['target'], v['mean'], v['dLab'], v['rough'])) for k, v in sorted(L.items())]
    import decals, vmats
    if not only: decals.paint(TEX)
    if only and all(os.path.exists(os.path.join(TEX, k + '.vmat')) for k in list(TB.MAT) + list(TB.DECAL)): print('.vmat files kept as they are'); return
    vmats.write(OUT, L); print('without a template: on the PC run  python vmats.py --template <decompiled Valve blend>  now')


if __name__ == '__main__': main(sys.argv[1:])
