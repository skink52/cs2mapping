"""Review pictures of the aircraft in software (tw_gunview's renderer): sides, close-ups, cockpit views from the script's eye point, LODs.

usage: python tw_airview.py <plane> <what> <out.jpg> [--tex 2048] [--clay] [--lod n] [--level]
  what: sides | near | cockpit | lods | faces | shot:<eye x,y,z>:<target x,y,z>:<fov>[:sun|cloud] | atlas | report
Review tool only; needs numba, scipy. AI-generated for skink52.
"""
import os, sys, math, hashlib, pickle, tempfile, importlib, time
import numpy as np
from PIL import Image
import tw_gunview as V
import bake, geo

MODS = {'plane_spad7': 'p_spad7', 'plane_dr1': 'p_dr1'}
SIDES = [('front', (1, 0.10, 0.05)), ('rear', (-1, -0.10, 0.10)), ('port', (0.02, 1, 0.03)), ('starboard', (-0.02, -1, 0.03)), ('above', (-0.02, 0, 1)), ('below', (-0.02, 0.0, -1)), ('three-quarter front', (0.8, 0.75, 0.30)), ('three-quarter front, starboard', (0.85, -0.7, 0.42)), ('three-quarter rear', (-0.75, 0.8, 0.42)), ('three-quarter rear, from below', (-0.6, -0.8, -0.35))]
_C = {}


def load(name, tex=2048, lod=0, clay=False):
    base = name.replace('_prop', ''); mod = importlib.import_module(MODS[base])
    if (name, tex) not in _C:
        t = time.time(); s = mod.specs([name])[name]; m0 = s['lods'][0]; size = min(tex, s['size']) if not name.endswith('_prop') else min(1024, tex); src = b''.join(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f + '.py'), 'rb').read() for f in ('tw_airmat', 'tw_gunmat', MODS[base]))
        p = os.path.join(tempfile.gettempdir(), 'tw_aircache'); os.makedirs(p, exist_ok=True); p = os.path.join(p, '%s_%d_%s.pkl' % (name, size, hashlib.md5(src + m0.V.tobytes() + m0.T.tobytes()).hexdigest()[:10]))
        if clay: b = None
        elif os.path.exists(p): b = pickle.load(open(p, 'rb'))
        else:
            b = bake.bake(m0, dict(s['shaders']), size=size, res=s.get('res'), ground=None, fill=s.get('fill', 0.8)); b = {k: b[k].astype(np.float16) for k in ('color', 'normal', 'rough', 'ao', 'metal', 'mask')}; pickle.dump(b, open(p, 'wb'))
        if b is None: z = np.ones((8, 8)); b = dict(color=z[..., None] * [0.52, 0.51, 0.49], normal=z[..., None] * [0, 0, 1.0], rough=z * 0.6, ao=z, metal=z * 0)
        _C[name, tex] = (s, {k: v.astype(np.float32) for k, v in b.items()}, bake.pack(m0.charts, size, s.get('fill', 0.8))[1], size); print('%s ready in %.0f s' % (name, time.time() - t), flush=True)
    s, b, rects, size = _C[name, tex]; m = s['lods'][min(lod, len(s['lods']) - 1)]; return m, bake.atlas_uv(m, rects, size), b


def plane(name, tex=2048, lod=0, clay=False, spin=25.0):
    mod = importlib.import_module(MODS[name]); return [load(name, tex, lod, clay), V.place(load(name + '_prop', tex, lod, clay), mod.HUB * mod.SCALE, R=geo.rot('x', spin))]


def main():
    a = sys.argv[1:]; name, what, out = a[0], a[1], a[2]; opt = lambda o, d: type(d)(a[a.index(o) + 1]) if o in a else d; tex, lod, clay = opt('--tex', 2048), opt('--lod', 0), '--clay' in a; mod = importlib.import_module(MODS[name])
    if what == 'lods':
        ims = []; F = []; e, c = np.array([260, 330, 170.0]), np.array([0, 0, 58.0])
        for l in range(4):
            A = plane(name, tex, l, clay); n = [len(q[0].F) for q in A]; ims.append(V.label(V.render(A, e, c, 820, 600, 44, 'cloud', ground=0.0), 'LOD%d  %d + %d triangles' % (l, *n))); F.append(np.maximum.reduce([V.draw(q[0].V[q[0].F], 1640, 1200, e, c, 44)[0] for q in A]) >= 0)
        for l in range(1, 4): print('LOD%d: outline differs from LOD0 in %.2f %%, from LOD%d in %.2f %% of its area' % (l, 100 * (F[l] ^ F[0]).sum() / F[0].sum(), l - 1, 100 * (F[l] ^ F[l - 1]).sum() / F[0].sum()))
        V.grid(ims, 2, out); return
    if what == 'faces':          # everything seen from its back in magenta
        A = plane(name, tex, lod, True); c = np.array([0, 0, 56.0]); near = [(np.array(e, float), np.array(q, float), f_, t) for t, e, q, f_, _ in mod.VIEWS] + [(c + np.array(d) / np.linalg.norm(d) * 420, c, 44, t) for t, d in SIDES]
        V.grid(V.par([((A, e, q, 640, 430, f_, 'cloud'), dict(ground=False, debug=True), t) for e, q, f_, t in near]), 4, out); return
    A = plane(name, tex, lod, clay); lo, hi = np.min([q[0].V.min(0) for q in A], 0), np.max([q[0].V.max(0) for q in A], 0)
    if what == 'sides':
        c = np.array([0, 0, 56.0]); jobs = [((A, c + np.array(d) / np.linalg.norm(d) * 420, c, 900, 560, 44 if abs(d[2]) < 0.9 else 50, 'cloud' if i % 3 else 'sun'), dict(sun=(0.45, 0.6, 0.75), ground=0.0 if d[2] > 0 else False), t) for i, (t, d) in enumerate(SIDES)]; V.grid(V.par(jobs), 2, out)
    elif what == 'near':
        jobs = [((A, e, q, 960, 660, f, sk), dict(sun=(0.4, 0.55, 0.75), ground=0.0), '%s: %.0f u away' % (t, np.linalg.norm(np.subtract(e, q)))) for t, e, q, f, sk in mod.VIEWS]; V.grid(V.par(jobs), 2, out)
    elif what == 'cockpit':
        E = np.array(mod.EYE); jobs = []; P0 = np.array([40, 0, 84.0])
        for t, e, d, f in (('the script\'s eye today (40, 0, 84), straight ahead, 90 deg (4:3)', P0, (1, 0, 0), 106), ('recommended eye (%g, %g, %g)' % tuple(E), E, (1, 0, 0), 106), ('down at the instruments', E, (1, 0, -0.75), 90), ('left', E, (0.35, 1, -0.05), 100), ('up and forward', E, (1, 0.2, 0.5), 100), ('back over the tail', E, (-1, 0.25, -0.12), 100)): jobs.append(((A, e, e + np.array(d, float) * 50, 960, 540, f, 'cloud'), dict(ground=-900.0), t))
        V.grid(V.par(jobs), 2, out)
    elif what.startswith('shot:'):
        q = what.split(':'); p = lambda t: [float(v) for v in t.split(',')]; Image.fromarray(V.render(A, p(q[1]), p(q[2]), 1400, 900, float(q[3]), q[4] if len(q) > 4 else 'cloud', sun=(0.4, 0.55, 0.75), ground=-900.0 if '--air' in a else 0.0)).save(out, quality=90)
    elif what == 'atlas': b = A[0][2]; Image.fromarray((np.clip(np.concatenate([b['color'], b['normal'] * 0.5 + 0.5], 1), 0, 1) * 255).astype(np.uint8)).resize((2048, 1024)).save(out, quality=88)
    elif what == 'report':
        s = _C[name, tex][0]; m = A[0][0]; b = A[0][2]; mats = np.array([c['mat'] for c in m.charts]); rects = _C[name, tex][2]
        for q in np.unique(mats):
            px = [b['color'][int(r[1]):int(r[1] + r[3]), int(r[0]):int(r[0] + r[2])].reshape(-1, 3) for i, r in enumerate(rects) if mats[i] == q]; px = np.concatenate(px); print('%-8s average sRGB %s, linear luminance %.3f, %5.1f %% of the atlas' % (q, (px.mean(0) * 255).round().astype(int).tolist(), float((np.clip(px, 0, 1) ** 2.2 @ [0.2126, 0.7152, 0.0722]).mean()), 100 * len(px) / b['color'][..., 0].size))
        print('bounds', lo.round(1), hi.round(1), 'triangles', [len(q.F) for q in s['lods']])


if __name__ == '__main__': main()
