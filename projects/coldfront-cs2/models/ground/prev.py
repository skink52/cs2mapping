"""quick look at single layers: python prev.py <module.function> [res]  -> out/prev/<name>.jpg (colour | lit from the side), and the measured mean colour"""
import sys, os, time, importlib
import numpy as np, cv2
from gtex import *
def look(nm, d, o='out/prev'):
    os.makedirs(o, exist_ok=True); n = d['nrm']; l = np.array([.75, .35, .56]); sh = np.clip(n @ (l / np.linalg.norm(l)), 0, 1) * 1.5 + .5 * d['ao']; A = d['col'] * d['ao'][..., None] ** .5; a = np.concatenate([SRGB(np.clip(d['col'] * 1.6, 0, 1)), SRGB(np.clip(d['col'] * sh[..., None] * 1.6, 0, 1))], 1)
    cv2.imwrite('%s/%s.jpg' % (o, nm), (a[..., ::-1] * 255).astype(np.uint8)); m = d['col'].reshape(-1, 3).mean(0); print(nm, 'mean', '#%02x%02x%02x' % tuple(int(v * 255 + .5) for v in SRGB(m)), 'dLab %.2f' % np.linalg.norm(lab(m) - lab(C(d['target']))), 'rough %.2f' % d['rough'].mean(), 'slope', (np.degrees(np.arccos(np.clip(n[..., 2], 0, 1))).mean()).round(1), 'h', np.percentile(d['h'], [1, 50, 99]).round(2))
if __name__ == '__main__':
    m, f = sys.argv[1].split('.'); t0 = time.time(); r = getattr(importlib.import_module(m), f)(*[int(a) for a in sys.argv[2:]]); print('%.1f s' % (time.time() - t0)); [look(k, v) for k, v in r.items()]
    for k in r: a = cv2.imread('out/prev/%s.jpg' % k); n = a.shape[0]; c = n * 5 // 16; cv2.imwrite('out/prev/%s_z.jpg' % k, cv2.hconcat([a[c:2 * c, c:2 * c], a[c:2 * c, n + c:n + 2 * c]]))
