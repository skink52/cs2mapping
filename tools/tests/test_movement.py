"""create/movement.py and the tools that use it: ledges of 50 / 60 / 70 u are reached by a jump / only by a crouch-jump / not at all
in tools/reach.py and in create/check_play.py's jump graphs; pits of those depths are stuck pockets a jump / a crouch-jump / nothing
gets out of (check 1); gen_gameplay's per-team timings; check 9 counts point_nav_walkable entities (gen_gameplay.place_competitive)
as nav seeds and reads NONAVSPACE / NONAVNONSOLID as no-nav boxes. Synthetic maps written with create/vmapgen; no game files.

  python -m unittest discover -s tools/tests -p "test_movement.py" -v
"""
import io, math, os, shutil, sys, tempfile, unittest
from contextlib import redirect_stdout
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cs2mcp_fixtures as F
F.need_create()
sys.path.append(F.CREATE)
import numpy as np
import faceindex as FI
import reach as R
import movement as MV
import gen_gameplay
import check_play as CP

LEDGES = ((100, 50), (400, 60), (700, 70))           # (x0, height): 200 x 300 platforms at y 600..900

# Floor 0..1024 x 0..1024 (top z 0, 100 thick) walled in; three platforms at the north (50, 60, 70 u high) and three pits at the
# south (50, 60, 70 u deep, 200 x 200) cut into the floor. One T spawn between them.
BUILD = r'''
import os, sys
sys.path.insert(0, CREATE)
import vmapgen, vmaplib, primitives as P
P.CATALOG = None
d = vmapgen.open_map(os.path.join(TOOLS, 'box_template.vmap'), os.path.dirname(OUT))
P.add(P.box((0, 0, -100), (1024, 100, 0)), group='t')
P.add(P.box((0, 300, -100), (1024, 1024, 0)), group='t')
for a, b in ((0, 100), (300, 400), (600, 700), (900, 1024)):
    P.add(P.box((a, 100, -100), (b, 300, 0)), group='t')
for x0, depth in ((100, 50), (400, 60), (700, 70)):
    P.add(P.box((x0, 100, -100), (x0 + 200, 300, -depth)), group='t')
P.add(P.box((-16, -16, -100), (0, 1040, 200)), group='t'); P.add(P.box((1024, -16, -100), (1040, 1040, 200)), group='t')
P.add(P.box((0, -16, -100), (1024, 0, 200)), group='t'); P.add(P.box((0, 1024, -100), (1024, 1040, 200)), group='t')
for x0, h in ((100, 50), (400, 60), (700, 70)):
    P.add(P.box((x0, 600, 0), (x0 + 200, 900, h)), group='t')
vmaplib.ent('info_player_terrorist', (512, 450, 0), group='t')
vmapgen.finish(d, OUT, group='t')
'''

# a defuse plan written by gen_gameplay (spawns, buyzones, sites, two point_nav_walkable) in a gen_layout room
PLAN = r'''
import os, sys
sys.path.insert(0, CREATE)
import vmapgen, primitives as P, gen_layout, gen_gameplay
P.CATALOG = None
d = vmapgen.open_map(os.path.join(TOOLS, 'box_template.vmap'), os.path.dirname(OUT))
gen_layout.write(gen_layout.build({'ceiling': False, 'rooms': {'a': [0, 0, 1024, 512]}}), 't')
plan = gen_gameplay.competitive('defuse', {'t': (200, 256, 0), 'ct': (824, 256, 0), 'a': (512, 100, 0), 'b': (512, 400, 0)})
gen_gameplay.place_competitive(plan, 't')
vmapgen.finish(d, OUT, group='t')
'''


class Spot(CP.Adapter):
    name = 'movement_test'
    extent = (-64, -64, 1088, 1088)
    def __init__(self, cache, pts):
        self.cache_dir = cache; self._pts = pts
    def worlds(self, ctx): return {'t': self._pts}


class Constants(unittest.TestCase):
    def test_values(self):
        self.assertEqual((MV.STEP, MV.JUMP_HEIGHT, MV.CROUCH_JUMP_HEIGHT), (18.0, 55.83, 66.02))
        self.assertEqual((MV.speed('t'), MV.speed('ct'), MV.speed('knife'), MV.speed('weapon_awp')), (215.0, 225.0, 250.0, 200.0))
        self.assertAlmostEqual(MV.seconds(2150, 'ak47'), 10.0)
        with self.assertRaises(ValueError): MV.speed('negev')
        self.assertEqual((CP.STEP, CP.JUMP, CP.CROUCH_JUMP), (18.0, 55.83, 66.02))
        self.assertEqual((R.JUMP, R.CROUCH_JUMP, R.STEP), (55.83, 66.02, 18.5))     # reach.py keeps 0.5 u slack on the step

    def test_clearance_cover_nav(self):
        self.assertEqual((MV.PASS_STAND, MV.PASS_CROUCH, MV.PASS_WIDTH, MV.STAIR_TREAD_MIN), (73.0, 55.0, 33.0, 16.0))
        self.assertEqual((MV.PASS_STAND, MV.PASS_CROUCH, MV.PASS_WIDTH), (MV.PLAYER_HEIGHT + 1, MV.PLAYER_CROUCH_HEIGHT + 1, MV.PLAYER_WIDTH + 1))
        self.assertAlmostEqual(MV.MAX_WALK_DEG, math.degrees(math.acos(0.7))); self.assertAlmostEqual(MV.MAX_WALK_DEG, 45.573, places=3)
        self.assertEqual(MV.COVER['full'], MV.PLAYER_HEIGHT)
        lo, hi = MV.COVER['headglitch']
        self.assertTrue(MV.PLAYER_CROUCH_HEIGHT < lo < hi < MV.EYE)
        self.assertTrue(MV.COVER['low'] < MV.EYE_CROUCH)
        self.assertEqual((MV.NAV_RADIUS * 2, MV.NAV_HEIGHT, MV.NAV_CROUCH_HEIGHT, MV.NAV_CLIMB), (32.0, 71.0, 35.5, 16.0))
        self.assertEqual((MV.NAV_MAX_SLOPE_DEG, MV.NAV_JUMP_UP, MV.NAV_JUMP_DOWN, MV.NAV_JUMP_ACROSS), (50.0, 68.0, 157.0, 64.0))
        self.assertTrue(MV.NAV_CLIMB <= MV.STEP and MV.NAV_JUMP_UP > MV.CROUCH_JUMP_HEIGHT)


class Timing(unittest.TestCase):
    def test_team_speeds(self):
        anchors = {'t': (0, 0, 0), 'ct': (4000, 0, 0), 'a': (2150, 0, 0), 'b': (2150, 2000, 0)}
        pl = gen_gameplay.competitive('defuse', anchors)
        ta, ca = pl['timings']['t-a'], pl['timings']['ct-a']
        self.assertEqual((ta['units'], ca['units']), (2150, 1850))
        self.assertEqual((ta['speed'], ca['speed']), (215.0, 225.0))
        self.assertEqual(ta['team_s'], 10.0); self.assertEqual(ca['team_s'], round(1850 / 225, 1))
        self.assertEqual((ta['knife_s'], ta['rifle_s']), (8.6, 10.0))
        kn = gen_gameplay.competitive('defuse', anchors, timing='knife')['timings']
        self.assertEqual((kn['t-a']['team_s'], kn['ct-a']['team_s']), (8.6, 7.4))
        self.assertAlmostEqual(gen_gameplay.team_seconds(450, 'ct'), 2.0)
        with self.assertRaises(ValueError): gen_gameplay.competitive('defuse', anchors, timing='walk')


class NavTags(unittest.TestCase):
    def test_tags(self):
        box = (0, 0, 0, 64, 64, 64)
        sc = {'navboxes': [('WALKABLESEED', 's', box), ('NONAV', 'a', box), ('NONAVSPACE', 'b', box), ('nonavnonsolid', 'c', box),
                           ('NONAV NONAVSPACE', 'd', box), ('AVOID', 'e', box)],
              'ents': [{'cls': 'point_nav_walkable', 'name': '', 'o': (10.0, 20.0, 4.0)}, {'cls': 'info_target', 'name': 'x', 'o': (0, 0, 0)}]}
        self.assertEqual([b[1] for b in CP.nav_nonav(sc)], ['a', 'b', 'c', 'd'])
        seeds = CP.nav_seeds(sc)
        self.assertEqual([b[0] for b in seeds], ['WALKABLESEED', 'point_nav_walkable'])
        self.assertEqual(seeds[1][2], (10.0, 20.0, 4.0, 10.0, 20.0, 4.0))


@unittest.skipUnless(__import__('fgdcat').fgd_paths(), 'CS2 not installed (the map build reads its FGDs)')
class Maps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tempfile.mkdtemp(prefix='cs2map_movement_')
        os.environ['CS2MAP_CACHE'] = os.path.join(cls.root, 'cache')
        cls.ledges = F.make_map(os.path.join(cls.root, 'content', 'csgo_addons', 'test_addon', 'maps', 'ledges.vmap'), BUILD)
        cls.plan = F.make_map(os.path.join(cls.root, 'content', 'csgo_addons', 'test_addon', 'maps', 'plan.vmap'), PLAN)

    @classmethod
    def tearDownClass(cls):
        os.environ.pop('CS2MAP_CACHE', None)
        shutil.rmtree(cls.root, ignore_errors=True)

    def on_ledge(self, pts, x0, h):
        return (pts[:, 0] > x0) & (pts[:, 0] < x0 + 200) & (pts[:, 1] > 600) & (pts[:, 1] < 900) & (np.abs(pts[:, 2] - h) < 1)

    def test_reach_ledges(self):
        r = R.flood(FI.load(self.ledges))
        W = R.world(r)
        got = []
        for x0, h in LEDGES:
            m = self.on_ledge(W, x0, h)
            self.assertGreater(m.sum(), 50)
            got.append((h, bool(r['reached'][m].any()), bool(r['reached_crouch'][m].any())))
        self.assertEqual(got, [(50, True, True), (60, False, True), (70, False, False)])
        # a play area with a notch round the 50 and 60 platforms: players escape onto the 50 one, only a crouch-jump gets onto the 60 one
        area = [(0, 0), (1024, 0), (1024, 1024), (0, 1024), (0, 904), (604, 904), (604, 596), (0, 596)]
        res = R.check(FI.load(self.ledges), area)
        esc = [f for f in res['findings'] if f['code'] == 'escape']; cj = [f for f in res['findings'] if f['code'] == 'crouch_jump']
        self.assertTrue(esc); self.assertEqual(len(cj), 1, res['findings'])
        self.assertTrue(400 < cj[0]['at'][0] < 600 and abs(cj[0]['at'][2] - 60) < 1, cj)
        self.assertEqual(cj[0]['severity'], 'warning')
        self.assertGreater(res['crouch_jump_only'], 0)

    def test_check_play_ledges_and_pits(self):
        A = Spot(os.path.join(self.root, 'cp'), [('t1', 512.0, 450.0, 0.0)])
        with redirect_stdout(io.StringIO()):
            ctx = CP.run(self.ledges, A, only={'1'})
        G = ctx.G
        st = G.nodes_near(512, 450, 0)
        self.assertTrue(st)
        tiers = {'walk': G.walk, 'jump': CP.jump_graph(G, CP.JUMP), 'crouch': CP.jump_graph(G, CP.CROUCH_JUMP)}
        got = {}
        for name, g in tiers.items():
            r = CP.reach(g, st)
            got[name] = [any(r[i] for i in G.nodes_near(x0 + 100, 750, h, 40, 4)) for x0, h in LEDGES]
        self.assertEqual(got, {'walk': [False, False, False], 'jump': [True, False, False], 'crouch': [True, True, False]})
        # pits: walked into by a drop; out by a jump (50), only by a crouch-jump (60), not at all (70)
        p1 = ctx.res['1']
        pits = {}
        for p in p1['pocket_list']:
            for x0, depth in ((100, 50), (400, 60), (700, 70)):
                if x0 < p['x'] < x0 + 200 and 100 < p['y'] < 300: pits[depth] = p
        self.assertEqual(sorted(pits), [50, 60, 70], p1['pocket_list'])
        self.assertEqual(pits[50]['no_jump_out'], 0)
        self.assertGreater(pits[60]['no_jump_out'], 200); self.assertEqual(pits[60]['no_crouch_jump_out'], 0)
        self.assertGreater(pits[70]['no_crouch_jump_out'], 200)
        self.assertEqual((p1['pockets_no_jump'], p1['pockets_crouch_jump_out']), (1, 1))

    def test_point_nav_walkable_seeds(self):
        A = Spot(os.path.join(self.root, 'cp2'), [('t1', 200.0, 256.0, 8.0)])
        A.extent = (-64, -64, 1088, 576)
        with redirect_stdout(io.StringIO()):
            ctx = CP.run(self.plan, A, only={'9'})
        r9 = ctx.res['9']
        self.assertEqual(r9['seed_points'], 2)
        self.assertGreater(r9['seeds'], 0)
        self.assertEqual(r9['bad_seeds'], [])
        self.assertGreater(r9['seed_flood_cells'], 1000)


if __name__ == '__main__':
    unittest.main()
