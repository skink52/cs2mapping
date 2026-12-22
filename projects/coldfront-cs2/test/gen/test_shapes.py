"""test_shapes.py: offline tests of tools/gen/shapes.py (a second of work, no layout, no map).   python test/gen/test_shapes.py
AI-generated (Claude) for skink52."""
import math, os, random, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
for p in ('C:/source1/cs2mapping/tools', 'C:/source1/cs2mapping/create', ROOT + '/tools/gen'): sys.path.insert(0, p)
import numpy as np
import primitives as P, shapes as S
bad = []


def ok(name, cond):
    if not cond: bad.append(name)


def solid(name, s, vol=None):
    e = P.check(s); ok('%s: %s' % (name, e), not e)
    if vol is not None: ok('%s: volume %.1f, wants %.1f' % (name, P.volume(s), vol), abs(P.volume(s) - vol) < 1e-3 * abs(vol) + 0.01)


r = random.Random(1)
for k in range(200):                                                     # a cell minus a turned rectangle: the area adds up, pieces are convex and do not overlap the hole
    c = S.rect((0, 0), (64, 64)); h = S.ccw(S.rect((r.uniform(-60, 60), r.uniform(-60, 60)), (r.uniform(10, 90), r.uniform(10, 90)), r.uniform(0, 90))); ps = S.minus(c, h); cut = c
    for i in range(4): cut = S.clip(cut, h[i - 1], h[i]) if len(cut) > 2 else []
    inner = S.area(cut) if len(cut) > 2 else 0.0; ok('minus area %d' % k, abs(sum(S.area(p) for p in ps) + inner - 4096) < 2.0)
    ok('minus convex %d' % k, all(S.convex(p) for p in ps))
solid('ribbon', S.ribbon([(0, 0), (100, 0), (200, 80)], 20, [0, 5, 9], [50, 60, 70], 'wall'))
solid('ribbon straight', S.ribbon([(0, 0), (100, 0)], 20, [0, 0], [50, 50], 'wall'), 100000)
p = S.ccw(S.rect((10, 20), (300, 200), 30)); q = S.grow(p, -12); s, quads = S.wall(p[0], p[1], q[0], q[1], 0, 200, [(100, 64, -99, 104), (220, 48, 44, 92)], 'wall')
solid('wall', s)
for kind in ('gable', 'hip'):
    for sz in ((300, 200), (200, 300), (200, 200)): solid('%s %s' % (kind, sz), S.roof(S.rect((5, 5), sz, 20), 100, kind, 80, 'tile'))
solid('stair', S.stair((0, 0), (100, 170), 60, -200, 0, 'slab')); s = S.stair((0, 0), (192, 0), 56, 0, 144, 'slab')
ok('stair top', max(v[2] for v in s[0]) == 144 and max(v[0] for v in s[0] if v[2] < 13) <= 192)
s, parts = S.turn_stair((0, 0), (104, 104), 10, 0, 144, 'slab'); solid('turn stair', s); ok('turn stair area', abs(sum(S.area(a) for a, _ in parts) - 104 * 104) < 3)
solid('cone', S.cone((0, 0), 3900, 0, 3000, 40, 'salt', benches=5))
X, Y = np.meshgrid(np.arange(0, 257, 32.0), np.arange(0, 257, 32.0), indexing='ij'); Z = 0.1 * X + 5 * np.sin(Y / 40); h = S.ccw(S.rect((120, 130), (150, 60), 33))
v, f, m = S.sheet(X, Y, Z, lambda x, y: 'field', [h])
A = sum(S.area([v[i][:2] for i in k]) for k in f); ok('sheet area %.1f' % A, abs(A - (65536 - 9000)) < 3); ok('sheet faces up', all(S.area([v[i][:2] for i in k]) > 0 for k in f))
e = set()
for k in f:
    for i in range(len(k)): ok('sheet edge used twice', (k[i - 1], k[i]) not in e); e.add((k[i - 1], k[i]))
ok('stations', S.stations([(0, 0), (300, 0)], 0, 300, 128) == [0, 100, 200, 300]); ok('spans', S.spans(100, [(50, 20)]) == [(0, 40), (60, 100)])
ok('touch', S.touch(S.rect((0, 0), (10, 10)), S.rect((8, 0), (10, 10), 45)) and not S.touch(S.rect((0, 0), (10, 10)), S.rect((20, 0), (10, 10))))
print('shapes: %s' % ('all right' if not bad else '%d wrong: %s' % (len(bad), '; '.join(bad[:8])))); sys.exit(bool(bad))
