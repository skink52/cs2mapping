"""Unit tests of tools/layout_eval.py and layout_core.py on small layouts with known answers.

  python test/test_layout_eval.py               all tests (about 40 s; whole evaluations take most of it)
  python test/test_layout_eval.py --demo x.json writes the mirrored full-size demo layout (a test pattern, not a design)
Written by Claude (AI); not hand-written.
"""
import json, math, os, sys, unittest
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'tools'))
import layout_core as C
import layout_eval as E


def box(w=4000, h=3000, **k):
    """a flat field with two bases and one flag in the middle"""
    d = dict(boundary=[[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]], flags=[dict(id='A', at=[0, 0], r=350)],
             bases=dict(west=dict(at=[-w / 2 + 500, 0], spawns=[[-w / 2 + 500, 0]]), east=dict(at=[w / 2 - 500, 0], spawns=[[w / 2 - 500, 0]])))
    d.update(k); return d


def demo():
    """10,000 x 8,000 test pattern, mirrored about x = 0: five flags, houses in blocks, a river with a bridge and a ford, a rail bank, tank loop"""
    d = dict(name='demo_mirror', boundary=[[-5000, -4000], [5000, -4000], [5000, 4000], [-5000, 4000]], datum=0, mirror={'A': 'E', 'B': 'D'}, targets={}, links=[['A', 'B'], ['B', 'C'], ['C', 'D'], ['D', 'E'], ['A', 'C'], ['C', 'E']])
    d['flags'] = [dict(id='A', name='Farm', at=[-2350, 1500], r=380, tank='favoured'), dict(id='B', name='Yard', at=[-1900, -1000], r=350), dict(id='C', name='Market', at=[0, 0], r=350, tank='none'), dict(id='D', name='Depot', at=[1900, -1000], r=350), dict(id='E', name='Mill', at=[2350, 1500], r=380, tank='favoured')]
    H, W, HD, CV, RD, T, K, WD, FT = [], [], [], [], [], [], [], [], []

    def both(L, o):
        L.append(o); m = json.loads(json.dumps(o)); f = lambda p: [-p[0]] + list(p[1:])
        for k in ('at',):
            if k in m: m[k] = f(m[k])
        for k in ('line', 'poly', 'doors', 'gaps', 'spawns'):
            if k in m: m[k] = [f(p) for p in m[k]]
        if 'yaw' in m: m['yaw'] = 180 - m['yaw']
        if 'box' in m: a = m['box']; m['box'] = [-a[2], a[1], -a[0], a[3]]
        if 'id' in m: m['id'] += '_e'
        if m.get('side') == 'west': m['side'] = 'east'
        L.append(m)

    def house(x, y, w, h, z=300, enter=False, **k):
        o = dict(id='h%d' % len(H), box=[x - w / 2, y - h / 2, x + w / 2, y + h / 2], h=z, ridge=170, **k)
        if enter: o.update(enter=True, doors=[[x, y - h / 2, 64], [x, y + h / 2, 64]], windows='auto', upper=True)
        both(H, o)
    for x, y, w, h, en in ((-560, 330, 420, 360, 1), (-560, -330, 420, 360, 0), (-230, 620, 300, 320, 0), (-230, -640, 300, 320, 1), (-1050, 240, 360, 420, 0), (-1050, -260, 360, 300, 1), (-1500, 560, 420, 300, 0),
                           (-1480, 60, 320, 420, 1), (-1950, -1540, 700, 320, 1), (-2360, -900, 260, 420, 0), (-1420, -1050, 300, 420, 1), (-2350, 1960, 600, 300, 1), (-2850, 1480, 260, 400, 0), (-1750, 1750, 320, 400, 0), (-2050, 1080, 380, 260, 1),
                           (-3200, -500, 420, 300, 0), (-3150, 420, 300, 420, 1), (-1000, 1150, 420, 300, 0), (-980, 1700, 340, 420, 1), (-900, -1500, 420, 340, 0), (-420, -1180, 320, 320, 1), (-380, 1500, 320, 420, 0), (-3350, 1300, 400, 300, 0), (-2900, -1500, 420, 320, 0)): house(x, y, w, h, enter=bool(en))
    d['canopies'] = [dict(id='arcade_n', box=[-200, 120, 200, 260], clear=130), dict(id='arcade_s', box=[-200, -260, 200, -120], clear=130)]
    both(W, dict(line=[[-3800, -1200], [-3800, -250]], h=170, t=24)); both(W, dict(line=[[-3800, 250], [-3800, 900]], h=170, t=24)); both(W, dict(line=[[-3500, -330], [-3500, 330]], h=170, t=24)); both(W, dict(line=[[-4900, 1200], [-4120, 1200]], h=170, t=24)); both(W, dict(line=[[-4900, -1200], [-3800, -1200]], h=170, t=24, gaps=[[-4300, -1200, 420]]))
    for ln in ([[-3300, 900], [-2700, 950]], [[-1500, 1250], [-1500, 2300]], [[-2200, 2200], [-1500, 2400]], [[-2700, -100], [-1800, 0]], [[-3000, -1150], [-2700, -500]], [[-800, 2150], [-100, 2150]]): both(HD, dict(line=ln, h=130, t=48))
    for i in range(26): a, r = i * 2.399, 260 + 88 * i; x, y = -abs(r * math.cos(a)) - 90, r * math.sin(a) * 1.05; both(CV, dict(at=[x, y], size=[120, 48], yaw=(i * 37) % 180, h=60)) if not any(o['box'][0] - 80 < x < o['box'][2] + 80 and o['box'][1] - 80 < y < o['box'][3] + 80 for o in H) else None
    d['terrain'] = dict(base=0, hills=[dict(at=[-3700, 3000], r=1500, h=260), dict(at=[3700, 3000], r=1500, h=260)], ridges=[dict(line=[[-1500, 3100], [1500, 3100]], w=900, top=150, h=170)])
    d['embankments'] = [dict(id='rail', line=[[-4400, -2350], [4400, -2350]], h=110, crest=200, slope=1.5, gaps=[[-2000, -2350, 300], [2000, -2350, 300]])]
    d['water'] = [dict(id='river', line=[[-5100, -3100], [5100, -3100]], w=360, z=-40, depth=70, fords=[[-1200, -3100, 420, 30], [1200, -3100, 420, 30]])]
    d['bridges'] = [dict(id='bridge', line=[[0, -3500], [0, -2700]], w=440, z=10, tank=False)]
    both(RD, dict(id='mainw', line=[[-4300, -1900], [-4300, 0], [-4050, 800], [-3500, 2050], [-1350, 2750], [0, 2750]], w=360, surface='asphalt', tank=True)); both(RD, dict(id='southw', line=[[-4300, -1900], [-2650, -1900], [0, -1900]], w=360, surface='slab', tank=True)); both(RD, dict(id='lane', line=[[-3400, 0], [-1300, -80], [0, 0]], w=200, surface='cobble'))
    d['tank_routes'] = [dict(id='loop', loop=True, line=[[-4300, -1900], [-4300, 0], [-4050, 800], [-3500, 2050], [-1350, 2750], [1350, 2750], [3500, 2050], [4050, 800], [4300, 0], [4300, -1900]])]
    d['tank_parks'] = []; both(d['tank_parks'], dict(id='tp', side='west', at=[-4300, -1500], yaw=90)); d['repair'] = []; both(d['repair'], dict(at=[-4300, -1000]))
    d['bases'] = dict(west=dict(at=[-4600, 0], spawns=[[-4700 + 80 * (i % 4), -280 + 80 * (i // 4)] for i in range(32)], poly=[[-4950, -1150], [-3850, -1150], [-3850, 1150], [-4950, 1150]]))
    w = d['bases']['west']; d['bases']['east'] = dict(at=[4600, 0], spawns=[[-x, y] for x, y in w['spawns']], poly=[[-x, y] for x, y in w['poly']])
    d['aa'] = []; both(d['aa'], dict(id='aa', at=[-2400, 500])); both(K, dict(at=[-4500, 350], kind='AT'))
    for f in d['flags']: K.append(dict(at=[f['at'][0] + 60, f['at'][1] + 200 * (1 if f['at'][1] >= 0 else -1)], kind='AT'))
    both(FT, dict(id='alley', line=[[-810, 30], [-810, 520]], infantry_only=True)); both(d.setdefault('trees', []), dict(at=[-2650, 1750], h=420, r=130)); both(WD, dict(poly=[[-4700, 2400], [-3600, 2500], [-3700, 3600], [-4800, 3600]]))
    d.update(buildings=H, walls=W, hedges=HD, cover=CV, roads=RD, racks=K, woods=WD, foot_routes=FT, railcars=[dict(at=[-700, -2350], yaw=0), dict(at=[700, -2350], yaw=0)],
             landmarks=[dict(id='heap', at=[0, 5200], r=1500, h=1500, shape='cone'), dict(id='tower', at=[0, 3300], size=[200, 200], h=900, shape='tower')], story=['test pattern only']); return d


def rast(**k): return C.Raster(C.Layout(box(**k)))


class Foot(unittest.TestCase):
    def test_straight_time(self):
        W = C.Walk(rast()); a, b = W.near([-1500, -700]), W.near([1300, 800]); d, p = W.field([a]); xy, u = W.pull(W.path(p, b)); want = math.dist(W.P[a, :2], W.P[b, :2])
        self.assertAlmostEqual(u, want, delta=2); self.assertLess(d[b] / want, 1.03); self.assertGreaterEqual(d[b] / want, 0.999)

    def test_detour_round_wall(self):
        W = C.Walk(rast(walls=[dict(line=[[0, -600], [0, 1500]], h=200)])); d, p = W.field([W.near([-800, 0])]); _, u = W.pull(W.path(p, W.near([800, 0]))); self.assertAlmostEqual(u, 2 * math.hypot(800, 624), delta=25)

    def test_door_and_gap(self):
        h = dict(box=[-300, -300, 300, 300], h=300, enter=True, doors=[[0, -300, 56], [0, 300, 56]]); W = C.Walk(rast(buildings=[h])); d, p = W.field([W.near([0, -800])]); _, u = W.pull(W.path(p, W.near([0, 800]))); self.assertAlmostEqual(u, 1600, delta=16)
        W = C.Walk(rast(buildings=[dict(h, doors=[[0, -300, 56]])])); d, _ = W.field([W.near([0, -800])]); self.assertGreater(d[W.near([0, 800])], 1750); self.assertTrue(np.isfinite(d[W.near([0, 0])]))
        for w, ok in ((16, False), (40, True)):
            W = C.Walk(rast(walls=[dict(line=[[0, -1500], [0, 1500]], h=200, gaps=[[0, 0, w]])])); d, _ = W.field([W.near([-800, 0])]); self.assertEqual(bool(np.isfinite(d[W.near([800, 0])])), ok, w)

    def test_slopes(self):
        for h, ok in ((300, True), (560, False)):       # a cosine ridge: steepest = h * pi / 2 / half width: 43 and 60 degrees
            W = C.Walk(rast(terrain=dict(ridges=[dict(line=[[0, -3000], [0, 3000]], w=1000, h=h)]))); d, _ = W.field([W.near([-1200, 0])]); self.assertEqual(bool(np.isfinite(d[W.near([1200, 0])])), ok, h)

    def test_bridge_over_cut_and_passage(self):
        W = C.Walk(rast(terrain=dict(cuts=[dict(line=[[0, -3000], [0, 3000]], w=300, top=280, depth=220)]), bridges=[dict(line=[[-200, 0], [200, 0]], w=300)])); d, p = W.field([W.near([-800, 0])])
        _, u = W.pull(W.path(p, W.near([800, 0]))); self.assertAlmostEqual(u, 1600, delta=30); under = np.flatnonzero((W.layer == 0) & (np.hypot(W.P[:, 0], W.P[:, 1]) < 20)); self.assertTrue(len(under)); self.assertLess(W.P[under[0], 2], -200)
        wall = [dict(line=[[0, -1500], [0, 1500]], h=300, t=200)]; W = C.Walk(rast(walls=wall, passages=[dict(line=[[-160, 0], [160, 0]], w=96)])); d, _ = W.field([W.near([-800, 0])]); self.assertAlmostEqual(d[W.near([800, 0])], 1600, delta=40)


class Lines(unittest.TestCase):
    def test_known_lines(self):
        S = C.Sight(rast(walls=[dict(line=[[0, -500], [0, 500]], h=100)], canopies=[dict(box=[-1500, -1200, -1000, -900], clear=130)], fences=[dict(line=[[1000, -500], [1000, 500]])]))
        q = lambda a, b: bool(S.pairs([a], [b])[0])
        self.assertFalse(q((-600, 0, 64), (600, 0, 64))); self.assertTrue(q((-600, 700, 64), (600, 700, 64))); self.assertTrue(q((-600, 0, 104), (600, 0, 104)))
        self.assertFalse(q((-100, 0, 164), (100, 0, 30))); self.assertTrue(q((-100, 0, 240), (100, 0, 30))); self.assertFalse(q((-1250, -1050, 64), (-1250, -1050 + 1, 3000))); self.assertTrue(q((-1600, -1050, 64), (-900, -1050, 64))); self.assertTrue(q((600, 0, 64), (1500, 0, 64)))

    def test_window_and_door(self):
        S = C.Sight(rast(buildings=[dict(box=[-300, -300, 300, 300], h=300, enter=True, doors=[[0, -300, 64]], windows=[[0, 300, 64]])])); self.assertTrue(S.pairs([(0, -900, 64)], [(0, 900, 64)])[0]); self.assertFalse(S.pairs([(0, -900, 40)], [(0, 900, 40)])[0]); self.assertFalse(S.pairs([(150, -900, 64)], [(150, 900, 64)])[0])

    def test_gpu_equals_cpu(self):
        R = C.Raster(C.Layout(demo())); g = C.Sight(R)
        if not g.ctx: self.skipTest('no GPU')
        rng = np.random.default_rng(1); P = np.c_[rng.uniform(-4800, 4800, 1500), rng.uniform(-3800, 3800, 1500), np.zeros(1500)]; P[:, 2] = R.height(P[:, 0], P[:, 1]) + rng.uniform(40, 300, 1500); Q = P[rng.permutation(1500)]
        a, b = g.pairs(P, Q), C.Sight(R, cpu=True).pairs(P, Q); self.assertGreater((a == b).mean(), 0.985); self.assertTrue(0.02 < a.mean() < 0.9)      # the CPU samples every 4 u and may step over a corner

    def test_symmetric(self):
        R = C.Raster(C.Layout(demo())); g = C.Sight(R); rng = np.random.default_rng(2); P = np.c_[rng.uniform(-4800, 4800, 4000), rng.uniform(-3800, 3800, 4000), rng.uniform(40, 200, 4000)]; Q = P[::-1]; self.assertGreater((g.pairs(P, Q) == g.pairs(Q, P)).mean(), 0.999)

    def test_house_shade(self):
        """at 45 degrees a flat 300 u house hides a 40 u target up to 260 u behind it"""
        S = C.Sight(rast(buildings=[dict(box=[-200, -400, 0, 400], h=300, roof='flat')])); far = 3000.0
        self.assertFalse(S.pairs([(240 - far, 0, 40 + far)], [(240, 0, 40)])[0]); self.assertTrue(S.pairs([(280 - far, 0, 40 + far)], [(280, 0, 40)])[0])


class Tanks(unittest.TestCase):
    def reach(self, a, b, **k):
        T = C.Tank(rast(**k)); f = T.field(a); g = T.grid(f[0]); i, j = int((b[0] - T.R.x0) / 32), int((b[1] - T.R.y0) / 32); return g[j, i]

    def test_gates(self):
        for w, ok in ((130, False), (200, True)): self.assertEqual(bool(np.isfinite(self.reach([-900, 0], [900, 0], walls=[dict(line=[[0, -1500], [0, 1500]], h=100, gaps=[[0, 0, w]])]))), ok, w)

    def test_corner(self):
        for w, ok in ((200, False), (300, True)):       # an L street between solid blocks; g3 found 219 u at least
            b = [dict(box=[-2000, -1500, -w / 2, -w / 2], h=300), dict(box=[w / 2, -1500, 2000, 1500], h=300), dict(box=[-2000, w / 2, w / 2, 1500], h=300)]
            self.assertEqual(bool(np.isfinite(self.reach([-1000, 0], [0, -900], buildings=b))), ok, w)

    def test_time_and_ford(self):
        t = self.reach([-1500, 0], [1500, 0], roads=[dict(line=[[-1900, 0], [1900, 0]], w=400, surface='asphalt', tank=True)]); self.assertAlmostEqual(t, 3000 / 400, delta=.6)
        w = dict(line=[[0, -1600], [0, 1600]], w=300, z=-20, depth=70, bank_slope=.4); self.assertFalse(np.isfinite(self.reach([-900, 0], [900, 0], water=[w]))); self.assertTrue(np.isfinite(self.reach([-900, 0], [900, 0], water=[dict(w, fords=[[0, 0, 500, 30]])])))

    def test_kerb_wall_bollards(self):
        for k, ok in ((dict(walls=[dict(line=[[0, -1500], [0, 1500]], h=20)]), True), (dict(walls=[dict(line=[[0, -1500], [0, 1500]], h=44)]), False), (dict(bollards=[dict(line=[[0, -1500], [0, 1500]], gap=120)]), False), (dict(canopies=[dict(box=[-100, -1500, 100, 1500], clear=130)]), False), (dict(canopies=[dict(box=[-100, -1500, 100, 1500], clear=200)]), True)):
            self.assertEqual(bool(np.isfinite(self.reach([-900, 0], [900, 0], **k))), ok, k)


class Whole(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.r, cls.e = E.evaluate(demo()); cls.c = {c['id']: c for c in cls.r['checks']}

    def test_mirror_is_fair(self):
        self.assertTrue(self.c['time_fair']['ok'], self.c['time_fair']); self.assertGreater(self.c['territory']['value'], .97); bad = [a for a in self.r['asymmetry'] if not a['ok']]; self.assertEqual(bad, [])

    def test_times(self):
        u = self.r['foot_first_flag_s']['west']; self.assertGreater(u['at_215'], u['at_250']); self.assertGreater(u['at_225'] * 225, 2400); self.assertTrue(self.c['first_contact']['value'] < 30)

    def test_aa(self):
        for a in self.r['aa'].values(): d = a['off_centre']; self.assertAlmostEqual(a['slant'][0], math.hypot(3200 - d, 3140), delta=15); self.assertAlmostEqual(a['slant'][1], math.hypot(3200 + d, 3140), delta=15); self.assertEqual(a['in_range'], 1.0)

    def test_checks_complete(self):
        self.assertEqual(set(self.c), set(E.LIMITS) - {'uniform_value'}); json.dumps(self.r, default=str); self.assertLess(self.r['run']['seconds'], 60)

    def test_lanes_of_the_demo_are_clear(self):
        for k in ('tank_park', 'tank_straight', 'tank_corner', 'tank_sweep', 'tank_slope', 'tank_under_tank', 'tank_drop', 'tank_heights', 'foot_only', 'tank_loop'): self.assertTrue(self.c[k]['ok'], self.c[k])

    def test_tank_none(self): self.assertTrue(self.c['flag_tank_none']['ok'], self.c['flag_tank_none'])


class Small(unittest.TestCase):
    def ev(self, **k): r, _ = E.evaluate(box(**k)); return r, {c['id']: c for c in r['checks']}

    def test_open_field(self):
        r, c = self.ev(); self.assertFalse(c['spawn_seen']['ok']); self.assertFalse(c['open_crossing']['ok']); self.assertAlmostEqual(r['orbit_cover']['A']['cover'], 0, delta=.001); self.assertAlmostEqual(r['foot_s']['west>A'], 1500 / 225, delta=.15)
        self.assertAlmostEqual(r['foot_first_flag_s']['west']['at_250'], 6, delta=.15); self.assertLess(r['first_contacts'][0]['t_s'], 0.7); self.assertGreater(r['sight']['over_2000']['points_with_one'], .5); self.assertFalse(c['tank_park']['ok']); self.assertEqual(r['budget']['items'], {})

    def test_roof_over_flag_and_walled_spawn(self):
        r, c = self.ev(canopies=[dict(box=[-1300, -1300, 1300, 1300], clear=140)], walls=[dict(line=[[-1250, -1490], [-1250, 1490]], h=300), dict(line=[[1250, -1490], [1250, 1490]], h=300, gaps=[[1250, 1400, 80]])], bases=dict(west=dict(spawns=[[-1500, 0]], poly=[[-2000, -1500], [-1250, -1500], [-1250, 1500], [-2000, 1500]]), east=dict(spawns=[[1500, 0]]))); self.assertEqual(r['orbit_cover']['A']['roof'], 1.0); self.assertGreater(r['orbit_cover']['A']['cover'], .99)
        self.assertEqual(r['spawn_exposure']['west']['ground']['places'], 0); self.assertTrue(any('no way on foot' in w for w in r['warnings']))

    def test_crossing_length(self):
        cv = [dict(at=[x, 0], size=[32, 60], h=60) for x in (-1000, -700, 0, 700, 1000)]
        r, c = self.ev(cover=cv, flags=[dict(id='A', at=[350, 0], r=350)]); v = max(r['cover']['crossings']['per_route'].values()); self.assertAlmostEqual(v, 700, delta=100)      # the 48 u reach of a bank and the piece itself shorten it

    def test_infantry_only(self):
        for w, ok in ((140, True), (320, False)):
            b = [dict(box=[-600, w / 2, 600, 900], h=300), dict(box=[-600, -900, 600, -w / 2], h=300)]; r, c = self.ev(buildings=b, foot_routes=[dict(id='x', line=[[-600, 0], [600, 0]], infantry_only=True)], tank_parks=[dict(side='west', at=[-1000, 0]), dict(side='east', at=[1000, 0])]); self.assertEqual(c['foot_only']['ok'], ok, r['infantry_only'])

    def test_lane_checks(self):
        W = [dict(line=[[-1900, s * 150], [1900, s * 150]], h=120, t=20) for s in (1, -1)]; rt = [dict(id='l', line=[[-1500, 0], [1500, 0]])]; pk = [dict(side='west', at=[-1000, 0]), dict(side='east', at=[1000, 0])]
        r, c = self.ev(walls=W, tank_routes=rt, tank_parks=pk); self.assertTrue(c['tank_straight']['ok']); self.assertAlmostEqual(r['tank_lanes']['l']['narrowest'], 280, delta=16); self.assertTrue(c['tank_sweep']['ok']); self.assertTrue(c['tank_heights']['ok'])
        r, c = self.ev(walls=W, tank_routes=rt, tank_parks=pk, cover=[dict(id='kerb', at=[0, 120], size=[60, 30], h=36)]); self.assertFalse(c['tank_straight']['ok']); self.assertFalse(c['tank_heights']['ok'])
        L = [[-1500, 0], [0, 0], [0, 1300]]; r, c = self.ev(tank_routes=[dict(id='c', line=L)], tank_parks=pk); self.assertTrue(c['tank_corner']['ok']); self.assertAlmostEqual(r['tank_lanes']['c']['turns'][0]['deg'], 90, delta=3)
        for w, ok in ((300, False), (460, True)):
            b = [dict(box=[-2000, w / 2, -w / 2, 1500], h=300), dict(box=[w / 2, -1500, 2000, 1500], h=300), dict(box=[-2000, -1500, w / 2, -w / 2], h=300)]
            r, c = self.ev(tank_routes=[dict(id='c', line=L)], tank_parks=pk[:1], buildings=b, flags=[dict(id='A', at=[-600, 0], r=300)], bases=dict(west=dict(spawns=[[-1500, 0]]), east=dict(spawns=[[0, 1000]]))); self.assertEqual(c['tank_corner']['ok'], ok); self.assertEqual(c['tank_straight']['ok'], True); self.assertAlmostEqual(r['tank_lanes']['c']['turns'][0]['clear'], w, delta=16)

    def test_aa_sky(self):
        o = [[-1500, -1400], [1500, 1400]]; r, c = self.ev(aa=[dict(id='a', at=o[0]), dict(id='b', at=o[1])], landmarks=[dict(id='t', at=[1500, 1000], size=[200, 200], h=600)]); a, b = r['aa']['a'], r['aa']['b']; self.assertEqual(a['sky_blocked_deg'], 0); self.assertAlmostEqual(b['sky_blocked_deg'], 2 * math.degrees(math.atan(100 / 300)), delta=6)
        self.assertFalse(c['aa_sky']['ok']); self.assertTrue(c['aa_count']['ok']); self.assertEqual(a['lap_share'], 1.0); self.assertLess(b['lap_share'], 1.0)

    def test_bad_input(self):
        with self.assertRaises(ValueError): E.evaluate(box(bases={}))
        self.assertTrue(C.Layout(box(houses=[])).problems())


if __name__ == '__main__':
    if '--demo' in sys.argv: json.dump(demo(), open(sys.argv[sys.argv.index('--demo') + 1], 'w'), indent=1); sys.exit()
    unittest.main(verbosity=1)
