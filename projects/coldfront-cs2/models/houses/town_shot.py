"""The whole layout in one picture: python town_shot.py [view ...] [--layout=file] [--draft]; each house at the LOD it would have there. AI-generated (Claude) for skink52."""
import os, sys, json, math
import numpy as np
import scene
from town import plan, LAYOUT
from assemble import house
from concurrent.futures import ProcessPoolExecutor

V = {'gunship': ((-2263, -2263, 3200), (0, 0, 100), 73, 1.0), 'gunship_zoom40': ((-2263, -2263, 3200), (0, 100, 150), 40, 2.75), 'market': ((-150, -330, 64), (-60, 420, 210), 78, 1.0), 'ring': ((-1330, -560, 80), (-1200, 300, 190), 74, 1.0), 'above': ((-150, -1500, 1300), (0, 100, 0), 62, 1.0),
     'north': ((520, 1290, 64), (690, 560, 110), 82, 1.0), 'north_above': ((1250, 1900, 900), (420, 860, 40), 62, 1.0), 'south': ((-150, -1330, 64), (420, -760, 120), 82, 1.0), 'south_above': ((-300, -1700, 760), (330, -760, 40), 62, 1.0)}          # the last four: the destroyed quarters of layout change 1


def one(p): return p, house(**p['args'])


if __name__ == '__main__':
    A = [a for a in sys.argv[1:] if a[0] != '-'] or list(V); dr = '--draft' in sys.argv; out = os.environ.get('SHOTS', 'renders'); L = json.load(open(next((a[9:] for a in sys.argv if a[:9] == '--layout='), LAYOUT)))
    with ProcessPoolExecutor(4) as ex: H = list(ex.map(one, plan(L), chunksize=2))
    for v in A:
        e, t, f, zoom = V[v]; scene.reset(); scene.ground(9000); scene.sun(205 - 90, 38, 1.6); n = [0, 0, 0, 0]
        for p, h in H:
            d = math.dist((*p['at'], 150), e) / zoom; lod = 0 if d < 900 else 1 if d < 2600 else 2; n[lod] += 1; n[3] += h['body'].tris() + h['extra'].tris() + h['trim'][lod].tris(); loc = (*p['at'], p['z'])
            for k, m in (('b', h['body']), ('e', h['extra']), ('g', h['glass']), ('t', h['trim'][lod])): scene.add(p['id'] + k, m, loc, p['yaw'])
        print(v, 'houses at LOD0/1/2: %d/%d/%d, %d triangles if every house were in view' % tuple(n)); scene.shot(out + '/town_%s.jpg' % v, e, t, f, (1280, 720) if dr else (1920, 1080), 12 if dr else 40)
