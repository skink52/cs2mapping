"""Pictures and checks of the trench kit, on tw_gunview's software renderer (needs numba).
usage: python tw_kitview.py sheet|near|lods|check <prop>[,<prop>..] [out dir]     pictures go to ../../../design/trench_kit
       python tw_kitview.py shot <prop[+prop@x:y:z:yaw..]> <out.jpg> <eye x,y,z> <target x,y,z> <fov> [--cloud] [--lod n]
Each prop bakes alone at a quarter of its atlas for speed (TW_KITTEX=2048 for more). AI-generated (Claude) for skink52."""
import os, sys
import numpy as np
from PIL import Image
import tw_gunview as T, tw_guncheck, tw_kit, bake
import p_trenchkit as K
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'design', 'trench_kit'); _C = {}


def spec_of(n): return K.one(n)


def load(n, lod=0, clay=False):
    if n not in _C:
        s = K.one(n); size = int(os.environ.get('TW_KITTEX', 1024)); b, r = tw_kit.shared('view_' + n, [(n, s)], size); _C[n] = (s, b, r[n], size); print('  %s mean sRGB %s' % (n, (s['mean'] * 255).round().astype(int).tolist()))
    s, b, r, size = _C[n]; m = s['lods'][min(lod, 3)]; return m, bake.atlas_uv(m, r, size), b


T.LODN = 4; T.spec_of = spec_of; T.load = load; T._C = _C


def near(n, out):
    A = [load(n)]; s = _C[n][0]; m = A[0][0]; lo, hi = m.V.min(0), m.V.max(0); c = (lo + hi) / 2; r = np.linalg.norm(hi - lo) / 2; V = s['views'] or [('from %d u' % d, c + np.array(q) / np.linalg.norm(q) * max(d, r * 1.9), c, min(60, 2.2 * np.degrees(np.arctan(r / max(d, r * 1.9)))), sk) for d, q, sk in ((40, (-0.8, 0.7, 0.75), 'sun'), (40, (0.7, 0.8, 0.5), 'cloud'), (60, (0.8, -0.8, 0.6), 'sun'), (80, (-0.7, -0.7, 0.9), 'cloud'))]
    T.grid(T.par([((A, np.asarray(e, float), q, 800, 600, f, sk), dict(sun=(-0.35, 0.65, 0.7), ground=0.0 if s['ground'] is not None else float(lo[2])), '%s: %s, %.0f u away' % (n, t, np.linalg.norm(np.subtract(e, q)))) for t, e, q, f, sk in V]), 2, out)


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[0] == 'shot': fl = a[6:]; p3 = lambda t: [float(v) for v in t.split(',')]; Image.fromarray(T.render(T.scene(a[1], int(fl[fl.index('--lod') + 1]) if '--lod' in fl else 0), p3(a[3]), p3(a[4]), 1200, 800, float(a[5]), 'cloud' if '--cloud' in fl else 'sun', sun=(-0.35, 0.65, 0.7), ground=0.0)).save(a[2], quality=88)
    else:
        d = a[2] if len(a) > 2 else OUT; os.makedirs(d, exist_ok=True)
        for n in a[1].split(','):
            if a[0] == 'check': tw_guncheck.check(n)
            else: dict(sheet=T.sheet, near=near, lods=T.lod_sheet)[a[0]](n, os.path.join(d, '%s_%s.jpg' % (n, dict(sheet='sides').get(a[0], a[0]))))
