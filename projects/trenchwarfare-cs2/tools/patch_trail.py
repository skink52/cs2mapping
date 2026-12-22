"""The track that thins out from the last ladder toward the wood (22 Dec 2026, docs/OVERHAUL_WARFARE.md section 5), both sides, as one guarded delta patch (chain stage 5t_trail).
usage: python tools/patch_trail.py --in V --out V [--targets T] [--report R]
The digging of the front line peters out here: two low bag walls, planks, a bag pile, a wire reel, a felled log, each further from the next. Existing models only, vis group tw_gen (8p_float seats them,
7_nav plans round them, 9t_tint colours them). Every piece must pass, or it moves (up to 160 u), or it is left out and reported:
  route      its whole box is at least CLEAR u from the line the players run (ladder top, 95 u north, then the diagonal to the wood: patch_screens.run_geometry)
  sight      its top is at most LOW u over the ground: a crouched player (eyes 46) looks over it
  room       6 u from every other prop's box (wire, trees, screens and what skink52 placed), ground under it level enough
AI-generated (Claude) for skink52."""
import math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import patch_seams as PS, patch_screens as SC, look_lib as L      # noqa: E402
import numpy as np                                                # noqa: E402
CLEAR, LOW = 72.0, 34.0
TRAIL = [('sandbag_low_128', 1790, 1092, 82, '6'), ('tl_planks', 1764, 1168, 76, '0'), ('sandbag_low_128', 1786, 1236, 96, '6'), ('tl_bagpile', 1750, 1300, 20, '0'), ('duckboard_128', 1716, 1380, 100, '0'),      # model, x, y, yaw (British side), solid
         ('sandbag_low', 1748, 1440, 98, '6'), ('tl_wirereel', 1700, 1470, 40, '0'), ('log_fallen', 1690, 1600, 72, '6')]


def route(s):
    """the run's corner points on side s: ladder top, 95 u north of it, the wood's entrance"""
    ex, ey, s1, u, n, ln = SC.run_geometry(); return [np.array(p, float) * (s, 1) for p in ((ex, ey), s1, s1 + u * ln)]


def off_route(R, b):
    """least distance from the box b (look_lib.Room.box) to the route"""
    c = [b['c'] + b['ax'] * i * b['h'][0] + b['ay'] * j * b['h'][1] for i in np.linspace(-1, 1, 9) for j in (-1, 0, 1)]; best = 1e9
    for p, q in zip(R[:-1], R[1:]):
        d = q - p; k = d @ d
        for x in c: best = min(best, float(np.hypot(*(x - p - d * min(1, max(0, (x - p) @ d / k))))))
    return best


def main():
    a = L.args(__doc__); K = L.Patch(a, 'patch_trail', PS.V, PS.dmx, PS.safepath); G = L.ground(K.m); room = L.Room(L.user_rows(L.prop_rows(K.m))); out, left = [], []
    moves = sorted(((dx, dy) for dx in range(-160, 161, 16) for dy in range(-112, 113, 16)), key=lambda d: d[0] ** 2 + d[1] ** 2)
    for s in (1, -1):
        R = route(s)
        for n, x, y, yaw, sol in TRAIL:
            why = {}
            for dx, dy in moves:
                p = L.seat(G, dict(model='models/tw/%s/%s.vmdl' % (n, n), o=[s * (x + dx), y + dy, 0.0], a=[0.0, float(yaw * s), 0.0], s=[1, 1, 1]), sink=.8); b = room.box(p)
                if abs(p['o'][0]) > 1880: why['side'] = 1; continue
                if off_route(R, b) < CLEAR: why['route'] = why.get('route', 0) + 1; continue
                if p['rough'] > 11: why['uneven'] = why.get('uneven', 0) + 1; continue
                if b['z1'] - G['z'](*p['o'][:2]) > LOW: why['too high'] = why.get('too high', 0) + 1; continue
                h = room.hits(p, 6.0, 0.0)
                if h: k = h[0]['model'].split('/')[-1]; why[k] = why.get(k, 0) + 1; continue
                room.add(p); K.prop(p['model'], p['o'], p['a'], 'tw_gen', 'the track to the wood', solid=sol, bakelighting='0', disableshadows='0')
                out.append(dict(model=n, side='CT' if s > 0 else 'T', at=[round(v, 1) for v in p['o']], angles=[round(v, 1) for v in p['a']], moved=[dx, dy], from_route=round(off_route(R, b)), top=round(b['z1'] - G['z'](*p['o'][:2]), 1), solid=sol)); break
            else: left.append(dict(model=n, side='CT' if s > 0 else 'T', why=why))
    K.rep.update(placed=out, left_out=left)
    for r in out: print('  %(side)-2s %(model)-16s %(at)s moved %(moved)s, %(from_route)s u from the run, top %(top)s u, solid %(solid)s' % r)
    for r in left: print('  LEFT OUT %s' % r)
    K.save('%d pieces of the track, %d left out' % (len(out), len(left)))


if __name__ == '__main__': main()
