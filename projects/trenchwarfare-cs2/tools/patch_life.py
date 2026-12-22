"""Trench life in the ten fire bays (22 Dec 2026, docs/OVERHAUL_WARFARE.md section 4 batch 3), as one guarded delta patch (chain stage 8m_life, after 8p_float).
usage: python tools/patch_life.py --in V --out V [--targets T] [--report R]
Per bay two bomb boxes in the parapet (tw/ammo_niche) and three or four small groups along the REAR wall (crate with a helmet or tins, shell crate with a lantern, petrol tins, bucket, tools, bag pile, stretcher).
Existing models but for the bomb box. Vis group tw_life, all solid 0: a player, a bot or a thrown thing can never catch on them. Rules (tools/check_life.py measures them again on the final map):
  a piece on the floor lies inside the trench (not in a wall) and within DEEP u of the wall it stands at: the trench is 72 u wide, so 48 u stay free in front of it; nothing on the fire step or at a ladder's foot
  it touches no other prop, or it stands on the top of its own crate / the bench
  the bomb boxes hang over the fire step's back edge, 30 u or more from the ladder, and reach out 8 u: less than half of what a player's own body keeps free
AI-generated (Claude) for skink52."""
import math, os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import patch_seams as PS, look_lib as L      # noqa: E402
LY = PS.LY; DEEP = 24.0; TW = lambda n: 'models/tw/%s/%s.vmdl' % (n, n.split('/')[-1])
def bays():
    """[(side, y0, y1, rear wall y0, y1)]: a bay = a fire step; the rear wall is what the traverses leave of x = 1677"""
    R = LY.rects(); out = []
    for x0, y0, x1, y1, k in R:
        if k != 'step': continue
        c = [r for r in R if r[4] == 'fire' and r[2] > 1700 and r[1] < y1 + 8 and r[3] > y0 - 8]; lo = max([r[3] for r in c if (r[1] + r[3]) / 2 < (y0 + y1) / 2] or [y0]); hi = min([r[1] for r in c if (r[1] + r[3]) / 2 > (y0 + y1) / 2] or [y1]); out.append((y0, y1, lo, hi))
    return sorted(out)
def inside(x, y): return any(r[0] - .01 <= abs(x) <= r[2] + .01 and r[1] - .01 <= y <= r[3] + .01 for r in LY.rects())


def groups(s, rng):
    brit = s > 0; hat = 'helmet_brodie' if brit else 'helmet_stahl'; box = 'crate_long' if brit else 'crate_german'
    G = [[(box, 0, 0), (hat, 4, 1)], [('crate_shells', 0, 0), ('tl_lantern', -8, 1)], [('ext/petrol_can', 0, 0), ('ext/petrol_can', 10, 0)], [('tl_bucket', 0, 0)], [('tl_tools', 0, 0)], [('tl_bagpile', 0, 0)], [('stretcher', 0, 0)], [(box, 0, 0), ('tl_tins', -10, 1)]]
    rng.shuffle(G); return G


def main():
    a = L.args(__doc__); K = L.Patch(a, 'patch_life', PS.V, PS.dmx, PS.safepath); G = L.ground(K.m); P = L.user_rows(L.prop_rows(K.m)); room = L.Room(P); out, left = [], []; rx = max(r[2] for r in LY.rects() if r[4] == 'fire' and r[2] < 1700); BL = lambda n: L.BOUNDS[TW(n)]
    def put(n, o, ang, s, bay, why, on=None):
        q = dict(model=TW(n), o=o, a=ang, s=[1, 1, 1]); room.add(q); K.prop(q['model'], o, ang, 'tw_life', why); out.append(dict(model=n, bay=bay, at=[round(v, 1) for v in o], angles=[round(v, 1) for v in ang], on=on))
    for s in (1, -1):
        for i, (y0, y1, w0, w1) in enumerate(bays()):
            bay = '%s%d' % ('CT' if s > 0 else 'T', i + 1); rng = random.Random('life %s' % bay); lad = [p for p in P if '/ladder/' in p['model'] and p['o'][0] * s > 0 and 1560 < abs(p['o'][0]) < 1690 and y0 < p['o'][1] < y1]; n0 = len(out)
            fits = lambda q: (lambda b: all(inside(*(b['c'] + b['ax'] * i * b['h'][0] + b['ay'] * j * b['h'][1])) for i in (-1, 1) for j in (-1, 1)))(room.box(q))
            free = lambda q, pad=1.0: not room.hits(q, pad, .5, skip=lambda r: '/duckboard' in r['model'] or '/revet_' in r['model'])
            for part in ((y0 + 30, (y0 + y1) / 2 - 20), ((y0 + y1) / 2 + 20, y1 - 30)):                               # the bomb boxes, one each side of the ladder
                ys = [part[0] + 6 * k for k in range(int((part[1] - part[0]) / 6) + 1)]; rng.shuffle(ys)
                for y in ys:
                    z = G['z'](s * 1641, y) + 56.5; q = dict(model=TW('ammo_niche'), o=[s * 1576.0, y, z], a=[0, -90.0 * s, 0], s=[1, 1, 1])
                    if any(abs(p['o'][1] - y) < 47 for p in lad) or not free(q, 2.0): continue
                    if len([p for p in P if '/revet_' in p['model'] and 'broken' not in p['model'] and abs(p['o'][0] - s * 1572) < 6 and abs(p['o'][1] - y) < 47]) == 0: continue      # it needs boards behind it
                    put('ammo_niche', q['o'], q['a'], s, bay, 'bomb box, bay %s' % bay); break
                else: left.append('%s: no place for a bomb box' % bay)
            for g in groups(s, rng):
                if len(out) - n0 >= 8: break
                b = BL(g[0][0]); half = max(b[1][0], -b[0][0]); dep = max(b[1][1], -b[0][1]); ys = [w0 + half + 3 + 4 * k for k in range(int(max(0, w1 - w0 - 2 * half - 6) / 4) + 1)]; rng.shuffle(ys); done = False
                for y in ys:
                    yaw = 90.0 + rng.uniform(-5, 5); q = L.seat(G, dict(model=TW(g[0][0]), o=[s * (rx - dep - 1.5), y, 0], a=[0, yaw * s, 0], s=[1, 1, 1]), lean=4.0); bx = room.box(q); cs = [bx['c'] + bx['ax'] * i * bx['h'][0] + bx['ay'] * j * bx['h'][1] for i in (-1, 1) for j in (-1, 1)]
                    if not all(inside(*c) and rx - abs(c[0]) <= DEEP + 1.5 for c in cs) or not free(q): continue
                    put(g[0][0], q['o'], q['a'], s, bay, 'trench life, bay %s' % bay); done = True; top = q['o'][2] + b[1][2]; r = math.radians(q['a'][1])
                    for n, du, lay in g[1:]:
                        o = [q['o'][0] + du * math.cos(r), q['o'][1] + du * math.sin(r), top - BL(n)[0][2]] if lay else [q['o'][0], q['o'][1] + (15.0 if y + 24 < w1 else -15.0), 0]; p2 = dict(model=TW(n), o=o, a=[0, rng.uniform(0, 360) if lay else (yaw + 13) * s, 0], s=[1, 1, 1]); p2 = p2 if lay else L.seat(G, p2, lean=4.0)
                        for _ in range(12):                                                          # turned so that it does not reach into the boards behind
                            if not lay or fits(p2): break
                            p2['a'] = [0, rng.uniform(0, 360), 0]
                        if fits(p2) if lay else free(p2, .5): put(n, p2['o'], p2['a'], s, bay, 'trench life, bay %s' % bay, on=g[0][0] if lay else None)
                    break
                if not done: left.append('%s: %s' % (bay, g[0][0]))
    K.rep.update(placed=out, left_out=left); import collections
    print('  per bay: %s' % dict(collections.Counter(r['bay'] for r in out))); print('  models: %s' % dict(collections.Counter(r['model'] for r in out))); print('  no room for: %s' % (left or 'nothing left out')); K.save('trench life: %d props' % len(out))


if __name__ == '__main__': main()
