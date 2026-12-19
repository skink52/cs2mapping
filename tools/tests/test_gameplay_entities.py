"""create/gen_gameplay.py game-mode entity setups (20 Dec 2026): bomb_site_designation per site, trigger_bomb_reset boxes, tiered spawns
(priority 0 / 1) with spacing and wall-gap notes, hostage rings, deathmatch / arms race spawns (Poisson disc) and vmapgen.map_params(dm=).
The legacy digests were taken from the 19 Dec 2026 gen_gameplay.py (origin/main f04f330c) with an empty FGD catalog: calls without the new
arguments (or with reserve=0, spacing=48) must keep producing exactly that output, apart from the bomb_site_designation key.
Unit tested only; what the game does with the keys is Untested."""
import hashlib, json, math, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cs2mcp_fixtures as F
sys.path.insert(0, F.CREATE)
import primitives as P, fgdcat, gen_gameplay as G, vmapgen

DEFUSE = {'t': (0, 0, 0), 'ct': (3000, 0, 0), 'a': (2500, 1500, 0), 'b': (2200, -1500, 0)}
HOSTAGE = {'t': (0, 0, 0), 'ct': (1000, 0, 0), 'a': (800, 500, 0)}
WINGMAN = {'t': (0, 0, 0), 'ct': (900, 0, 0), 'a': (500, 400, 64)}
LEGACY = {'defuse': (DEFUSE, '10a8cc34a7d98ca0'), 'hostage': (HOSTAGE, '91a2afe74148085d'), 'wingman': (WINGMAN, 'ba200d3baf2437d1')}


def keys(e):
    return {a[0]: a[2] for a in e.get('entity_properties').attrs}


def ent_sig(nodes):
    return [[[a[0], a[2]] for a in e.get('entity_properties').attrs] + [list(e.get('origin')), list(e.get('angles'))] for e in nodes]


def digest(plan, nodes):
    keep = {k: plan[k] for k in ('spawns', 'buyzones', 'sites', 'hostages', 'rescue', 'timings')}
    return hashlib.sha256(json.dumps([keep, ent_sig(nodes)], sort_keys=True).encode()).hexdigest()[:16]


def min_gap(pts):
    return min(math.dist(a[:2], b[:2]) for i, a in enumerate(pts) for b in pts[i + 1:])


class EmptyCatalog(unittest.TestCase):
    """no FGD defaults: the output is the same with or without CS2 installed"""
    def setUp(self):
        self._cat = P.CATALOG; P.CATALOG = fgdcat.Catalog({}, set())

    def tearDown(self):
        P.CATALOG = self._cat


class Competitive(EmptyCatalog):
    def test_site_designations(self):
        nodes = G.place_competitive(G.competitive('defuse', DEFUSE))
        sites = {keys(e)['targetname']: keys(e)['bomb_site_designation'] for e in nodes if keys(e)['classname'] == 'func_bomb_target'}
        self.assertEqual(sites, {'site_a': '0', 'site_b': '1'})

    def test_bomb_reset(self):
        plan = G.competitive('defuse', DEFUSE, bomb_reset=[[(-64, -64, -512), (64, 64, -256)]])
        resets = [e for e in G.place_competitive(plan) if keys(e)['classname'] == 'trigger_bomb_reset']
        self.assertEqual(len(resets), 1); self.assertEqual(list(resets[0].get('origin')), [0.0, 0.0, -384.0])
        self.assertEqual(len(resets[0].attr('children')[2]), 1)                          # its trigger mesh
        with self.assertRaises(ValueError): G.competitive('hostage', HOSTAGE, bomb_reset=[[(0, 0, 0), (1, 1, 1)]])

    def test_legacy_output_unchanged(self):
        for kind, (anchors, want) in LEGACY.items():
            n = 2 if kind == 'wingman' else 5
            for kw in ({}, {'per_team': n, 'reserve': 0, 'spacing': 48}):
                plan = G.competitive(kind, anchors, **kw)
                nodes = [e for e in G.place_competitive(plan) if keys(e)['classname'] != 'func_bomb_target']
                self.assertEqual(digest(plan, nodes), want, (kind, kw))
                self.assertTrue(all('priority' not in keys(e) for e in nodes))

    def test_tiers(self):
        plan = G.competitive('defuse', DEFUSE, **G.STANDARD)
        for team, cls in ((2, 'info_player_terrorist'), (3, 'info_player_counterterrorist')):
            self.assertEqual(len(plan['spawns'][team]), 16)
            self.assertEqual(plan['priority'][team].count(0), 5); self.assertEqual(plan['priority'][team].count(1), 11)
            self.assertGreaterEqual(min_gap(plan['spawns'][team]), 64 - 1e-9)
            centre = DEFUSE['t' if team == 2 else 'ct']
            d = [math.dist(p[:2], centre[:2]) for p in plan['spawns'][team]]
            self.assertLessEqual(max(d[:5]), min(d[5:]) + 1e-9)                       # priority 0 nearest the anchor
        ents = [keys(e) for e in G.place_competitive(plan) if keys(e)['classname'] == 'info_player_terrorist']
        self.assertEqual(sorted(e['priority'] for e in ents), ['0'] * 5 + ['1'] * 11)
        self.assertTrue(all(e['enabled'] == '1' for e in ents))
        w = G.competitive('wingman', WINGMAN, reserve=2, spacing=128)
        self.assertEqual([w['priority'][3].count(p) for p in (0, 1)], [2, 2]); self.assertGreaterEqual(min_gap(w['spawns'][3]), 128 - 1e-9)

    def test_balance_notes(self):
        self.assertTrue(any('128' in b and 'apart' in b for b in G.competitive('defuse', DEFUSE, spacing=64)['balance']))
        self.assertFalse(any('apart' in b for b in G.competitive('defuse', DEFUSE, spacing=128)['balance']))
        wall = [[-300, 150, 0], [300, 160, 128]]                                       # 16-spawn T grid reaches y = 192 at spacing 128
        notes = G.competitive('defuse', DEFUSE, reserve=11, spacing=128, walls=[wall])['balance']
        self.assertTrue(any(n.startswith('team 2:') and 'wall' in n for n in notes)); self.assertFalse(any(n.startswith('team 3:') for n in notes))
        lay = {'shapes': [('wall_x0_0', P.box((-4, -64, 0), (4, 64, 128))), ('floor_a', P.box((0, 0, -8), (64, 64, 0)))]}
        self.assertEqual(G.wall_boxes(lay), [[[-4, -64, 0], [4, 64, 128]]])

    def test_hostage_ring(self):
        h = G.competitive('hostage', HOSTAGE, hostages=4)['hostages']
        self.assertEqual(len(h), 4); self.assertGreaterEqual(min_gap(h), 48 - 1e-6)
        self.assertTrue(all(abs(math.dist(p[:2], HOSTAGE['a'][:2]) - 48) < 0.01 for p in h))
        self.assertEqual(len(G.competitive('hostage', HOSTAGE, hostages=8)['hostages']), 8)


ROOMS = {'rooms': {'hall': {'box': [0, 0, 1024, 768], 'z': 0}, 'side': {'box': [1024, 0, 1536, 512], 'z': 64}}}


class Deathmatch(EmptyCatalog):
    def test_deterministic_and_spaced(self):
        a = G.dm_spawns(ROOMS, count=20, seed=3); b = G.dm_spawns(ROOMS, count=20, seed=3)
        self.assertEqual(a, b); self.assertNotEqual(a, G.dm_spawns(ROOMS, count=20, seed=4))
        pts = [s['origin'] for s in a['spawns']]
        self.assertEqual(len(pts), 20); self.assertGreaterEqual(min_gap(pts), 128 - 0.02)
        self.assertEqual(a['warnings'], [])
        self.assertEqual({s['cls'] for s in a['spawns']}, {'info_deathmatch_spawn'})

    def test_wall_clear_and_floor(self):
        plan = G.dm_spawns(ROOMS, count=40, wall_clear=96, seed=2)
        for s in plan['spawns']:
            x, y, z = s['origin']
            room = [r for r in ROOMS['rooms'].values() if r['box'][0] <= x <= r['box'][2] and r['box'][1] <= y <= r['box'][3]][0]
            bx = room['box']
            self.assertGreaterEqual(min(x - bx[0], bx[2] - x, y - bx[1], bx[3] - y), 96 - 0.01)
            self.assertEqual(z, room['z'] + 8)
            self.assertIn(s['angles'][1], (0.0, 90.0, 180.0, 270.0))

    def test_yaw_faces_far_wall(self):
        s = G.dm_spawns([[0, 0, 2048, 256]], count=1, wall_clear=64, min_gap=4096)['spawns'][0]
        self.assertEqual(s['angles'][1], 0.0 if s['origin'][0] < 1024 else 180.0)

    def test_cap_warning(self):
        plan = G.dm_spawns([[0, 0, 512, 512]], count=24, min_gap=128, wall_clear=64)
        self.assertLess(len(plan['spawns']), 24)
        self.assertTrue(any('only %d of 24' % len(plan['spawns']) in w for w in plan['warnings']))
        self.assertTrue(any('narrower' in w for w in G.dm_spawns([[0, 0, 100, 1000]], count=4)['warnings']))

    def test_walk_points_and_boxes(self):
        pts = [(x * 32.0, y * 32.0, 16.0) for x in range(40) for y in range(10)]
        plan = G.dm_spawns(pts, count=12, min_gap=128, seed=5)
        self.assertEqual(len(plan['spawns']), 12); self.assertGreaterEqual(min_gap([s['origin'] for s in plan['spawns']]), 128)
        self.assertTrue(all(s['origin'][2] == 24.0 for s in plan['spawns']))
        boxed = G.dm_spawns([[[0, 0, 32], [800, 800, 160]]], count=6)
        self.assertTrue(all(s['origin'][2] == 40.0 for s in boxed['spawns']))

    def test_armsrace_split(self):
        plan = G.dm_spawns([[0, 0, 3000, 512]], count=10, cls='armsrace', anchors=((0, 256, 0), (3000, 256, 0)), seed=1)
        t = [s for s in plan['spawns'] if s['cls'] == 'info_armsrace_terrorist']
        ct = [s for s in plan['spawns'] if s['cls'] == 'info_armsrace_counterterrorist']
        self.assertEqual((len(t), len(ct)), (5, 5))
        self.assertLess(max(s['origin'][0] for s in t), min(s['origin'][0] for s in ct))
        auto = G.dm_spawns([[0, 0, 3000, 512]], count=7, cls='armsrace')
        self.assertEqual(sorted(s['cls'] for s in auto['spawns']).count('info_armsrace_terrorist'), 4)
        with self.assertRaises(ValueError): G.dm_spawns(ROOMS, cls='info_player_terrorist')

    def test_place_and_map_params(self):
        nodes = G.place_dm_spawns(G.dm_spawns(ROOMS, count=4), 'dm')
        self.assertEqual([keys(e)['classname'] for e in nodes], ['info_deathmatch_spawn'] * 4)
        self.assertTrue(all(keys(e)['enabled'] == '1' for e in nodes))
        self.assertEqual(keys(vmapgen.map_params((0, 0, 0)))['disableautogenerateddmspawns'], '1')
        self.assertEqual(keys(vmapgen.map_params((0, 0, 0), dm='auto'))['disableautogenerateddmspawns'], '0')
        with self.assertRaises(ValueError): vmapgen.map_params((0, 0, 0), dm='mixed')


@unittest.skipUnless(__import__('fgdcat').fgd_paths(), 'CS2 not installed (checks the installed csgo.fgd)')
class AgainstFgd(unittest.TestCase):
    def test_classes_and_keys(self):
        cat = fgdcat.load()
        self.assertTrue(cat.is_entity('trigger_bomb_reset'))
        self.assertEqual(cat.defaults('func_bomb_target').get('bomb_site_designation'), '0')
        for cls in ('info_player_terrorist', 'info_player_counterterrorist', 'info_armsrace_terrorist', 'info_armsrace_counterterrorist'):
            self.assertTrue({'priority', 'enabled'} <= set(cat.keys(cls)), cls)
        self.assertIn('enabled', cat.keys('info_deathmatch_spawn'))
        self.assertIn('disableautogenerateddmspawns', cat.keys('info_map_parameters'))

    def test_strict_placement(self):
        saved = P.CATALOG; P.CATALOG = None
        try:
            nodes = G.place_dm_spawns(G.dm_spawns(ROOMS, count=6, cls='armsrace'))      # strict: raises on an unknown class or key
            self.assertEqual(len(nodes), 6)
            for e in G.place_competitive(G.competitive('defuse', DEFUSE, **G.STANDARD)):
                if keys(e)['classname'] == 'info_player_terrorist': self.assertIn(keys(e)['priority'], ('0', '1'))
        finally:
            P.CATALOG = saved


if __name__ == '__main__':
    unittest.main()
