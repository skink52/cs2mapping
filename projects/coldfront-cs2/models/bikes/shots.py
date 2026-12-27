"""Contact sheets of the bikes on the graphics card (tankgl), in grey after build.py --mesh, in colour after a full build.
  python shots.py [w|e] [--sheet views,close,lods,rider] [--dir DIR]       AI-generated (Claude) for skink52."""
import argparse, json, os, pickle, sys
sys.dont_write_bytecode = True
import numpy as np
from PIL import Image, ImageDraw
import bikekit as B, importlib
import tankgl as G, tankkit as K
OUT = 'D:/work/warfare3/models/bikes/out/pk'; DIR = 'D:/work/warfare3/look2/bikes'; RIDER = 'D:/work/warfare3/look2/rider/make'
for q in ('D:/work/warfare3/look2/cut/QUIET', 'D:/work/GPU_RESERVED.txt'):
    if os.path.exists(q): sys.exit('graphics card reserved: ' + q)


class Bike:
    def __init__(s, side): s.__dict__.update(pickle.load(open('%s/%s.pkl' % (OUT, side), 'rb'))); s.T = importlib.import_module('bike_' + side); s.bx = {}
    def full(s, k):          # the shipped maps: rough, metal and ao may differ in size, the renderer wants them alike
        q = dict(s.tex[k]); h = max(q[x].shape[0] for x in ('rough', 'metal', 'ao'))
        for x in ('rough', 'metal', 'ao'): f = h // q[x].shape[0]; q[x] = np.repeat(np.repeat(q[x], f, 0), f, 1)
        return q
    def items(s, l=0, skin='camo', at=(0, 0, 0), rot=None, stand=False, steer=0.0, clay=False):
        g = s.T.g; X = np.eye(3) if rot is None else rot; at = np.asarray(at, float); a = np.radians(steer); d = g.dir; C = np.array([[0, -d[2], d[1]], [d[2], 0, -d[0]], [-d[1], d[0], 0]]); Q = np.eye(3) + np.sin(a) * C + (1 - np.cos(a)) * C @ C; out = []
        if s.tex and not clay: s.bx.get(skin) or s.bx.__setitem__(skin, G.pack_tex(s.full(skin)))
        for n, RR, t, off in [('body', np.eye(3), B.V3(0, 0, 0), 0), ('fork', Q, g.pivot, g.pivot), ('wheel', Q, g.pivot + Q @ (g.front - g.pivot), 0), ('wheel', np.eye(3), g.rear, 0)] + ([('stand', np.eye(3), B.V3(0, 0, 0), 0)] if stand else []):
            m = s.P[n][l]; it = dict(V=m.V - off, N=m.N, F=m.F, R=X @ RR, t=at + X @ t, tint=(0.42, 0.42, 0.40))
            if s.tex and not clay: it.update(UV=s.UV[n][l], tex=s.bx[skin])
            out.append(it)
        return out


def label(a, t): im = Image.fromarray(a); d = ImageDraw.Draw(im); d.rectangle((0, 0, 8 + 6.4 * len(t), 16), fill=(20, 20, 20)); d.text((4, 2), t, fill=(235, 235, 225)); return np.asarray(im)
def save(rows, name):
    W = max(sum(a.shape[1] for a in r) for r in rows); rows = [np.hstack(r + ([np.full((r[0].shape[0], W - sum(a.shape[1] for a in r), 3), 30, np.uint8)] if sum(a.shape[1] for a in r) < W else [])) for r in rows]
    os.makedirs(DIR, exist_ok=True); p = '%s/%s.jpg' % (DIR, name); Image.fromarray(np.vstack(rows)).save(p, quality=90); print(p, flush=True)


def shot(it, eye, at, t, W=800, H=600, fov=32, **kw): return label(G.render(it, eye, at, W, H, fov, sun=kw.pop('sun', (0.45, 0.55, 0.55)), overcast=kw.pop('ov', 0.45), **kw), t)
def views(b, n):
    I = b.items(stand=True, rot=B.R('x', -b.T.LEAN) if 0 else None); c = (0, 0, 24); box = K.geo.Mesh(); it = b.items()
    save([[shot(I, (120, 95, 52), c, 'front three-quarter, left'), shot(I, (125, -85, 45), c, 'front three-quarter, right')], [shot(it, (0, 160, 28), c, 'left side'), shot(it, (0, -160, 28), c, 'right side')], [shot(I, (-120, 90, 55), c, 'rear three-quarter, left'), shot(I, (-115, -95, 45), c, 'rear three-quarter, right')]], n + '_views')


def close(b, n):
    it = b.items(steer=0); g = b.T.g
    save([[shot(it, (10, 62, 26), (1, 0, 16), 'engine, left'), shot(it, (14, -62, 28), (1, 0, 16), 'engine, right')], [shot(it, (g.hub + 22, 42, 20), (g.hub, 0, 13), 'front wheel'), shot(it, (-62, 40, 34), (-28, 0, 20), 'rear: drive and springs')],
          [shot(it, (-24, 6, 62), (12, 0, 40), 'bar from the saddle', fov=46), shot(it, (62, 24, 46), (18, 0, 34), 'lamp and bar')], [shot(it, (-14, 40, 62), (-14, 0, 32), 'seat and tank'), shot(it, (-85, -30, 34), (-36, 0, 22), 'tail')]], n + '_close')


def lods(b, n):
    L = [[shot(b.items(l), (d * .72, d * .62, 30 + d * .1), (0, 0, 22), 'LOD%d at %d u, %d triangles' % (l, d, sum(len(i['F']) for i in b.items(l))), 520, 390, fov=f) for l, d, f in ((0, 200, 28), (1, 200, 28), (2, 200, 28))], [shot(b.items(l), (d * .72, d * .62, 30 + d * .1), (0, 0, 22), 'LOD%d at its switch, %d u' % (l, d), 390, 260, fov=(16 if d < 1000 else 8)) for l, d in ((0, 450), (1, 450), (1, 1200), (2, 1200))]]
    if b.tex: L.append([shot(b.items(0, 'burnt', rot=B.R('x', r), at=(0, 0, z)), e, (0, 0, 16), 'burnt', 780, 520, fov=30) for r, z, e in ((0, 0, (110, 105, 55)), (-72, 9.5, (-40, 130, 70)))])
    save(L, n + '_lods')


def rider(b, n):
    sys.path.insert(0, RIDER); import view as V
    M = [V.load('cfwcommando' if b.side == 'w' else 'cfespetsnaz')]; it = b.items(); dx = b.T.g.dx
    for clip in ('drive_idle', 'ride_idle'):
        for k, (a, tex, _) in V.man(M[0], clip).items():
            c = np.asarray(tex)[..., :3].astype(np.uint8); h, w = c.shape[:2]; t = dict(color=c.copy(), normal=np.tile(np.array([128, 128, 255], np.uint8), (h, w, 1)), rough=np.full((h, w), 205, np.uint8), metal=np.zeros((h, w), np.uint8), ao=np.full((h, w), 255, np.uint8)); m = len(a); f = np.arange(m).reshape(-1, 3)
            it.append(dict(V=a[:, :3].astype(float), N=a[:, 3:6].astype(float), F=f, UV=a[:, 6:8].astype(float), tex=G.pack_tex(t), t=(dx, 0, 0)))
    BX = B.BikeKit(0); BX.box(-60, 22, 0, -56, 50, 72, 'paint', bev=0.3); q = BX.mesh(); it.append(dict(V=q.V, N=q.N, F=q.F, tint=(0.5, 0.25, 0.2))); c = (-4, 0, 36)
    save([[shot(it, (0, 200, 45), c, 'riders; the red board is 72 u high'), shot(it, (150, -110, 60), c, 'riders')], [shot(it, (30, 62, 46), (6, 6, 36), 'hands and bar'), shot(it, (30, 66, 20), (-4, 6, 14), 'feet and pegs')], [shot(it, (-60, -90, 40), (-12, 0, 24), 'right side, feet'), shot(it, (100, 60, 50), (0, 0, 34), 'front, left')]], n + '_rider')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('side', nargs='*', default=['w', 'e']); ap.add_argument('--sheet', default='views,close,lods'); ap.add_argument('--dir', default=DIR); a = ap.parse_args(); DIR = a.dir
    for s in a.side or ['w', 'e']:
        b = Bike(s)
        for q in a.sheet.split(','): globals()[q](b, b.T.NAME)
