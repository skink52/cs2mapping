"""look.py: pictures of the riding poses on the bikes with our real uniforms, on the graphics card (tankgl).
  python look.py <fam> <bike> <out.jpg> [views=...] [keys=s-40,s0,s40] [pass=p0] [slug=...]       poses from ride.mjs (poses_<fam>_<bike>.json)       AI-generated (Claude) for skink52."""
import json, os, pickle, sys
sys.dont_write_bytecode = True; os.environ.setdefault('NUMBA_NUM_THREADS', '2'); H = os.path.dirname(os.path.abspath(__file__)); R = 'C:/source1/cs2mapping'
sys.path[:0] = [H, H + '/..', H + '/../../tanks', R + '/create', R + '/create/playermodels']
import numpy as np
import cs2view, dmx9, shots, families
import tankgl as G
from PIL import Image
WORK = families.WORK; ROOT = families.STAGE[:-len('/models/player/gmod')]
quat = lambda q: np.array([[1 - 2 * (q[1] ** 2 + q[2] ** 2), 2 * (q[0] * q[1] - q[2] * q[3]), 2 * (q[0] * q[2] + q[1] * q[3])], [2 * (q[0] * q[1] + q[2] * q[3]), 1 - 2 * (q[0] ** 2 + q[2] ** 2), 2 * (q[1] * q[2] - q[0] * q[3])], [2 * (q[0] * q[2] - q[1] * q[3]), 2 * (q[1] * q[2] + q[0] * q[3]), 1 - 2 * (q[0] ** 2 + q[1] ** 2)]])
_M, _T = {}, {}
def pose(J): return {j: (quat(v['q']), np.array(v['p'], float)) for j, v in J.items()}
def man(slug, P, lod=False):
    """the uniform in a pose: items for tankgl.render"""
    if slug not in _M:
        b = cs2view.body_path(ROOT, slug); _M[slug] = [cs2view.meshes(b, ROOT, None, k) for k in range(len([e for e in dmx9.DMX.load(b).elements if e.type == 'DmeMesh']))]
    cs2view._G['left'] = families.left(slug); out = []
    for i, p in enumerate(_M[slug]):
        Q, N, UV, fs = cs2view.posed(p, P)
        for k, (f, (tex, cut, both)) in enumerate(fs):
            f = np.asarray(f)
            if not len(f): continue
            if (slug, i, k) not in _T:
                c = np.asarray(tex)[..., :3].astype(np.uint8); h, w = c.shape[:2]; _T[slug, i, k] = G.pack_tex(dict(color=c.copy(), normal=np.tile(np.array([128, 128, 255], np.uint8), (h, w, 1)), rough=np.full((h, w), 205, np.uint8), metal=np.zeros((h, w), np.uint8), ao=np.full((h, w), 255, np.uint8)))
            out.append(dict(V=Q.astype(float), N=N.astype(float), F=f.reshape(-1, 3), UV=UV.astype(float), tex=_T[slug, i, k]))
    return out


VIEWS = dict(back=((-95, 0, 92), (4, 0, 46), 40), front=((112, 0, 58), (6, 0, 46), 32), side=((4, 150, 44), (2, 0, 40), 34), sideR=((4, -150, 44), (2, 0, 40), 34), cam=((-130, 0, 74), (0, 0, 58), 60), handL=((30, 46, 58), (11, 13, 41), 26), handR=((30, -46, 58), (11, -13, 41), 26),
             topL=((-8, 22, 66), (11, 14, 41), 34), undL=((34, 34, 30), (11, 14, 41), 28), undR=((34, -34, 30), (11, -14, 41), 28), q=((100, 78, 66), (0, 0, 38), 36), waist=((-20, 80, 46), (-14, 0, 42), 30), waistL=((18, 52, 62), (-10, 6, 47), 26), waistR=((18, -52, 62), (-10, -6, 47), 26), waistB=((-60, 62, 70), (-12, 4, 47), 24), above=((-4, 0, 170), (0, 0, 40), 34))
def scene(b, J, keys, slug, lean=0): return b.items(steer=keys) + man(slug, pose(J))


def main():
    a = [x for x in sys.argv[1:] if '=' not in x]; kv = dict(x.split('=', 1) for x in sys.argv[1:] if '=' in x); fam, bike, out = a; J = json.load(open('%s/poses_%s_%s.json' % (WORK, fam, bike))); slug = kv.get('slug', families.MAIN[fam]); b = shots.Bike(bike); rows = []; W, Hh = [int(x) for x in kv.get('size', '520x400').split('x')]
    for v in kv.get('views', 'back,front,side').split(','):
        e, at, fov = VIEWS[v]; row = []
        for k in kv.get('keys', 's-40,s-20,s0,s20,s40').split(','):
            it = b.items(steer=float(k[1:]) if k[0] == 's' else 0) + man(slug, pose(J[k]))
            if 'pass' in kv: it += man(kv.get('slug2', slug), pose(J[kv['pass']]))
            row.append(shots.shot(it, e, at, '%s %s %s' % (fam, k, v), W, Hh, fov=fov))
        rows.append(row)
    w = max(sum(x.shape[1] for x in r) for r in rows); Image.fromarray(np.vstack([np.hstack(r) for r in rows])).save(out, quality=90); print(out)


if __name__ == '__main__': main()
