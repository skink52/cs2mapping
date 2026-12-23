"""The market house and the pictures of it: python hero.py [view ...] [--draft]. AI-generated (Claude) for skink52."""
import os, sys, math
from assemble import house


def market_house(lods=(0, 1, 2), **kw):
    """on the footprint of S2a: 230 x 330, eave 390, ridge 127, its gable to the square"""
    a = dict(seed=16, side='west', ridge=127, facade='timber', tint=0, front=2, free=(60, 4, 300, 120), lit=True, dormers=[(1, -72), (1, 58)], chimneys=[(28, 14)], red=False, figure='cx', carve=True, floors='even', mix=False, plinth=14.0, kept=True, sign=0, shop_plain=False, shop_w=100.0, stack=1, door_cell='door1', paint=(.20, .32, .25), lods=lods)
    a.update(kw); return house((230, 330), 390, 'gable', **a)


VIEWS = {   # eye, target, fov, size
    'front34': ((-330, 520, 64), (-15, 90, 205), 74, (1200, 900)), 'front': ((0, 560, 64), (0, 165, 230), 70, (1000, 1000)), 'eye60': ((-62, 229, 64), (-40, 165, 74), 82, (1200, 800)), 'eye_shop': ((60, 250, 64), (62, 165, 72), 80, (1200, 800)),
    'lit': ((-92, 206, 66), (-84, 165, 70), 75, (1000, 800)), 'side': ((-440, 90, 64), (-115, 0, 205), 74, (1200, 900)), 'up': ((-190, 250, 64), (-100, 150, 330), 74, (1100, 900)), 'roof': ((-700, 500, 900), (0, 0, 330), 36, (1200, 900)),
    'back': ((-300, -470, 64), (0, -60, 210), 74, (1200, 900)), 'gunship': ((-2263, 2263, 3200), (0, 0, 200), 8, (1000, 800)), 'gunship40': ((-2263, 2263, 3200), (0, 0, 200), 20, (1000, 800))}


def setup(h, lod=0):
    import scene
    scene.reset(); scene.ground(); scene.sun(125, 38, 1.6); scene.add('body', h['body']); scene.add('extra', h['extra']); scene.add('trim', h['trim'][lod]); scene.add('glass', h['glass'])
    from mesh import Mesh; from atlas import suv
    def nb(x0, y0, x1, y1, z):                                # plain neighbours, for light and scale only
        m = Mesh(); P = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        for i in range(4): a, b = P[i], P[(i + 1) % 4]; l = math.dist(a, b); m.add([(*a, 0), (*b, 0), (*b, z), (*a, z)], [suv('plaster', 0, 0), suv('plaster', l, 0), suv('plaster', l, 140), suv('plaster', 0, 140)], 'a', 'body', (.75, .73, .7))
        m.add([(*p, z) for p in P], [suv('plaster', 0, 0)] * 4, 'a', 'body', (.4, .3, .28)); return m
    scene.add('nb', nb(119, -165, 330, 165, 430)); scene.add('nb2', nb(-760, -190, -470, 90, 330))
    for p in h['parts']:
        if p['kind'] == 'light': scene.lamp(p['at'], p['colour'], 26000)
    return scene


if __name__ == '__main__':
    A = [a for a in sys.argv[1:] if not a.startswith('--')] or list(VIEWS); out = os.environ.get('SHOTS', 'renders'); h = market_house(); print('body', h['body'].tris(), 'trim', [t.tris() for t in h['trim']])
    sc = setup(h); dr = '--draft' in sys.argv
    for v in A: e, t, f, r = VIEWS[v]; sc.shot(os.path.join(out, 'market_%s.jpg' % v), e, t, f, tuple(q * 3 // 4 for q in r) if dr else r, 12 if dr else 48)
