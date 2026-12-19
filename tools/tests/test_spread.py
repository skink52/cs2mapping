"""create/spread.py (first contact on check_play's walk graph) on layouts written with create/gen_layout: two mirrored rooms joined by a
corridor (contact across the corridor, mirrored about its middle), the same with the T spawn nearer its door (the contact moves toward
CT by the head start), an L-shaped corridor (no contact before the corner), byte-identical JSON on a rerun, the PNG and the adapter hook;
territory (area / exploration balance and the line of scrimmage: mirrored = balanced at x 768, a T spawn 128 u nearer its door moves the
line toward CT) and site timings (a drop-in site with a long way back is a one-way entry; a mirrored site is symmetric).
Both teams run at knife speed here so a mirrored layout gives mirrored times. Synthetic maps; no game files.

  python -m unittest discover -s tools/tests -p "test_spread.py" -v
"""
import io, math, os, shutil, sys, tempfile, unittest
from contextlib import redirect_stdout
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cs2mcp_fixtures as F
F.need_create()
sys.path.append(F.CREATE)
import check_play as CP
import spread as S

# T room 0..512, CT room 1024..1536 (y 0..512), a corridor along their north side (y 512..640); one door in each room's north wall,
# centred (x 256 and 1280), with a lintel (doors 96 of 128 u high). Mirrored about x = 768. T spawn at (256, TY), CT at (1280, 128).
CORRIDOR = r'''
import os, sys
sys.path.insert(0, CREATE)
import vmapgen, vmaplib, primitives as P, gen_layout
P.CATALOG = None
d = vmapgen.open_map(os.path.join(TOOLS, 'box_template.vmap'), os.path.dirname(OUT))
gen_layout.write(gen_layout.build({'ceiling': False, 'rooms': {'t': [0, 0, 512, 512], 'ct': [1024, 0, 1536, 512], 'corr': [0, 512, 1536, 640]},
                                   'doors': [['t', 'corr', 64, 96], ['ct', 'corr', 64, 96]]}), 't')
vmaplib.ent('info_player_terrorist', (256, TY, 8), group='t')
vmaplib.ent('info_player_counterterrorist', (1280, 128, 8), group='t')
vmapgen.finish(d, OUT, group='t')
'''
# an L: a corridor north (x 0..128, y 0..1024) and one east from its top (x 128..1152, y 896..1024); T at the south end, CT at the east
ELL = r'''
import os, sys
sys.path.insert(0, CREATE)
import vmapgen, vmaplib, primitives as P, gen_layout
P.CATALOG = None
d = vmapgen.open_map(os.path.join(TOOLS, 'box_template.vmap'), os.path.dirname(OUT))
gen_layout.write(gen_layout.build({'ceiling': False, 'rooms': {'v': [0, 0, 128, 1024], 'h': [128, 896, 1152, 1024]},
                                   'doors': [['v', 'h', 128, 128]]}), 't')
vmaplib.ent('info_player_terrorist', (64, 64, 8), group='t')
vmaplib.ent('info_player_counterterrorist', (1088, 960, 8), group='t')
vmapgen.finish(d, OUT, group='t')
'''
CORNER = (64.0, 960.0)
# a drop-in site: T room (z 0) drops 64 u through a door into the site (z -64); the way back is a door into a side room, a stair up its
# west end and a door into the T room. The drop door has no lintel (check_play's ledge drop needs no blocker over body height
# beside the ledge). CT stands in the site's far corner.
DROP = r'''
import os, sys
sys.path.insert(0, CREATE)
import vmapgen, vmaplib, primitives as P, gen_layout
P.CATALOG = None
d = vmapgen.open_map(os.path.join(TOOLS, 'box_template.vmap'), os.path.dirname(OUT))
gen_layout.write(gen_layout.build({'ceiling': False, 'rooms': {'t': [0, 0, 512, 640], 'site': {'box': [512, 0, 1280, 512], 'z': -64},
                                                               'side': {'box': [512, 512, 1280, 640], 'z': -64}},
                                   'doors': [['t', 'site', 64, 200], ['t', 'side', 64, 96], ['site', 'side', 64, 96]]}), 't')
P.add(P.stairs((516, 516, -64), (772, 636, 0), 4, rise='-x'), 't')
vmaplib.ent('info_player_terrorist', (256, 256, 8), group='t')
vmaplib.ent('info_player_counterterrorist', (1216, 64, -56), group='t')
vmapgen.finish(d, OUT, group='t')
'''
EXT_DROP = (-64, -64, 1344, 704)


class Map(CP.Adapter):
    name = 'spread_test'
    def __init__(self, cache, extent):
        self.cache_dir = cache; self.extent = extent
    def worlds(self, ctx):
        return {'t': [(e['name'], *e['o']) for e in ctx.ents if e['cls'] == 'info_player_terrorist'],
                'ct': [(e['name'], *e['o']) for e in ctx.ents if e['cls'] == 'info_player_counterterrorist']}


# grid groups of 8 cells (128 u) start at extent x0 - 320: x0 = y0 = -64 puts group edges on x = 768 (the mirror line) and y = 512
EXT_CORR = (-64, -64, 1600, 704)
EXT_ELL = (-64, -64, 1216, 1088)


def first_batch(res):
    c = res['contacts']
    return [x for x in c if x['t_s'] == c[0]['t_s']] if c else []


class Spread(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tempfile.mkdtemp(prefix='cs2map_spread_')
        d = os.path.join(cls.root, 'content', 'csgo_addons', 'test_addon', 'maps')
        cls.mirror = F.make_map(os.path.join(d, 'mirror.vmap'), 'TY = 128\n' + CORRIDOR)
        cls.ahead = F.make_map(os.path.join(d, 'ahead.vmap'), 'TY = 384\n' + CORRIDOR)
        cls.ell = F.make_map(os.path.join(d, 'ell.vmap'), ELL)
        cls.ahead128 = F.make_map(os.path.join(d, 'ahead128.vmap'), 'TY = 256\n' + CORRIDOR)
        cls.drop = F.make_map(os.path.join(d, 'drop.vmap'), DROP)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    def sim(self, path, extent, **kw):
        ctx = CP.open_ctx(path, Map(os.path.join(self.root, 'cache'), extent))
        st = S.spawn_starts(ctx)
        self.assertTrue(st[0] and st[1])
        return ctx, S.simulate(ctx, st, S.team_speeds('knife'), **kw)

    def test_mirrored_corridor(self):
        ctx, res = self.sim(self.mirror, EXT_CORR)
        fb = first_batch(res)
        self.assertTrue(fb, 'no contact')
        for c in fb:                                            # both in the corridor, T west of the middle, CT east of it
            self.assertTrue(512 < c['t_cell'][1] < 640 and 512 < c['ct_cell'][1] < 640, c)
            self.assertLess(c['t_cell'][0], 768); self.assertGreater(c['ct_cell'][0], 768)
            self.assertEqual(c['t_arrival_s'], c['ct_arrival_s'])
        mids = [(c['t_cell'][0] + c['ct_cell'][0]) / 2 for c in fb]
        self.assertAlmostEqual(sum(mids) / len(mids), 768.0, delta=1.0)          # the corridor's middle
        self.assertEqual(sorted(1536 - c['ct_cell'][0] for c in fb), sorted(c['t_cell'][0] for c in fb))   # mirrored pairs
        self.assertEqual(res['speeds'], {'t': 250.0, 'ct': 250.0})
        self.assertEqual(res['level'], 'simulated')

    def test_shorter_t_path(self):
        _, a = self.sim(self.mirror, EXT_CORR)
        _, b = self.sim(self.ahead, EXT_CORR)
        fa, fb = first_batch(a), first_batch(b)
        self.assertTrue(fa and fb)
        # T starts 256 u nearer its door: at the moment CT comes into the corridor T is 256 u (16 cells) further east
        self.assertEqual(fa[0]['t_s'], fb[0]['t_s'])                             # CT's side of the map is unchanged
        shift = (max(c['t_cell'][0] for c in fb) - max(c['t_cell'][0] for c in fa)) / CP.CELL
        self.assertLessEqual(abs(shift - 256 / CP.CELL), 8, shift)               # to within one 8-cell group
        self.assertTrue(all(c['ct_cell'][0] > 1024 for c in fb))

    def test_l_corridor(self):
        _, res = self.sim(self.ell, EXT_ELL)
        self.assertTrue(res['contacts'], 'no contact')
        near = lambda p: math.dist(p[:2], CORNER) <= 256
        for c in res['contacts']:                               # nobody sees round the corner: one of the two is at it
            self.assertTrue(near(c['t_cell']) or near(c['ct_cell']), c)
        # and nothing before one team is that close to the corner
        tt = min(t for x, y, z, t in res['arrival_t'] if near((x, y)))
        tc = min(t for x, y, z, t in res['arrival_ct'] if near((x, y)))
        self.assertGreaterEqual(res['contacts'][0]['t_s'], min(tt, tc))

    def test_deterministic_json_and_outputs(self):
        _, a = self.sim(self.mirror, EXT_CORR)
        _, b = self.sim(self.mirror, EXT_CORR)
        self.assertEqual(S.to_json(a).encode(), S.to_json(b).encode())
        # the CLI writes the same bytes twice, and a picture
        outs = []
        for k in range(2):
            j = os.path.join(self.root, 'out%d.json' % k); png = os.path.join(self.root, 'out%d.png' % k)
            with redirect_stdout(io.StringIO()):
                rc = S.main([self.mirror, '--extent=' + ','.join(map(str, EXT_CORR)), '--speeds', 'knife', '--json', j, '--png', png,
                             '--cache-dir', os.path.join(self.root, 'cache')])
            self.assertEqual(rc, 0)
            self.assertTrue(os.path.getsize(png) > 1000)
            outs.append(open(j, 'rb').read())
        self.assertEqual(outs[0], outs[1])
        import json
        d = json.loads(outs[0])
        self.assertEqual(sorted(d), sorted(['level', 'manual_check_required', 'model', 'speeds', 'cell', 'group', 'audible', 'eye', 'chest',
                                            'starts', 'groups', 'reached_cells', 'arrival_t', 'arrival_ct', 'contacts', 'map']))

    def test_adapter_hook_and_team_speeds(self):
        A = Map(os.path.join(self.root, 'cache'), EXT_CORR)
        A.extra_checks = lambda ctx: [S.extra_check('t', 'ct')]
        with redirect_stdout(io.StringIO()) as out:
            ctx = CP.run(self.mirror, A, only={'S'})
        r = ctx.res['S']
        self.assertEqual(r['speeds'], {'t': 215.0, 'ct': 225.0})
        c = r['contacts'][0]
        self.assertTrue(512 < c['t_cell'][1] < 640 and 512 < c['ct_cell'][1] < 640, c)
        self.assertIn('first contact', out.getvalue())

    def test_audible(self):
        _, res = self.sim(self.mirror, EXT_CORR, audible=1100.0)
        self.assertTrue(any(c['kind'] == 'sound' for c in res['contacts']))
        self.assertLess(res['contacts'][0]['t_s'], first_batch(self.sim(self.mirror, EXT_CORR)[1])[0]['t_s'])

    # ---- territory and line of scrimmage
    def terr(self, path, extent):
        ctx, res = self.sim(path, extent)
        return ctx, res, S.territory(ctx.G, *res['_times'], starts=S.spawn_starts(ctx), W=ctx.weighted('open'))

    def test_territory_mirrored(self):
        _, res, tr = self.terr(self.mirror, EXT_CORR)
        self.assertNotIn('territory', res)                                    # simulate() alone is unchanged
        self.assertAlmostEqual(tr['area_balance'], 1.0, delta=1e-6)
        self.assertAlmostEqual(tr['exploration_balance'], 1.0, delta=1e-6)
        self.assertEqual(tr['area_cells']['t'], tr['area_cells']['ct'])
        self.assertGreater(tr['area_cells']['t'], 0)
        self.assertGreater(tr['scrimmage']['cells'], 0)
        self.assertAlmostEqual(tr['scrimmage']['mean_xy'][0], 768.0, delta=16)
        pts = [p for pl in tr['scrimmage']['polylines'] for p in pl]
        self.assertTrue(pts)
        for p in pts: self.assertAlmostEqual(p[0], 768.0, delta=16)
        self.assertEqual(tr['level'], 'simulated')

    def test_territory_moves_with_head_start(self):
        _, _, a = self.terr(self.mirror, EXT_CORR)
        _, _, b = self.terr(self.ahead128, EXT_CORR)
        # T 128 u nearer its door at knife speed: the line moves about 64 u toward CT and T holds more ground
        self.assertGreater(b['scrimmage']['mean_xy'][0], a['scrimmage']['mean_xy'][0] + 32)
        self.assertLess(b['area_balance'], a['area_balance'] - 1e-6)
        self.assertGreater(b['area_cells']['t'], b['area_cells']['ct'])
        self.assertTrue(any('area balance' in w for w in S.balance_warnings({'territory': b}, min_area_balance=0.999)))
        self.assertEqual(S.balance_warnings({'territory': a}), [])

    # ---- sites
    def test_sites_drop_in_is_one_way(self):
        ctx = CP.open_ctx(self.drop, Map(os.path.join(self.root, 'cache'), EXT_DROP))
        st = S.spawn_starts(ctx)
        r = S.sites(ctx, st, {'a': [512, 0, 1280, 512, -64, 96]}, S.team_speeds('knife'))
        t = r['sites']['a']['t']
        self.assertIsNotNone(t['back_s'], r)
        self.assertGreater(t['asymmetry'], 1.5)
        self.assertTrue(t['one_way_entry'])
        self.assertTrue(any('one-way entry for T' in f for f in r['flags']))
        self.assertIn('rule of thumb', r['targets_note'])

    def test_sites_mirrored(self):
        ctx = CP.open_ctx(self.mirror, Map(os.path.join(self.root, 'cache'), EXT_CORR))
        st = S.spawn_starts(ctx)
        r = S.sites(ctx, st, {'a': [0, 0, 512, 512], 'b': [[1024, 0, 0], [1536, 512, 128]]}, S.team_speeds('knife'))
        a, b = r['sites']['a'], r['sites']['b']
        self.assertAlmostEqual(b['t']['asymmetry'], 1.0, delta=0.01)
        self.assertAlmostEqual(a['ct']['asymmetry'], 1.0, delta=0.01)
        self.assertFalse(b['t']['one_way_entry'])
        self.assertAlmostEqual(a['ct']['there_s'], b['t']['there_s'], delta=0.02)     # mirrored
        self.assertAlmostEqual(b['ct_lead_s'], b['t']['there_s'] - b['ct']['there_s'], delta=0.02)
        self.assertEqual(len(r['rotations']), 2)
        self.assertAlmostEqual(r['rotations'][0]['dist'], r['rotations'][1]['dist'], delta=1.0)
        self.assertEqual(sorted(r['site_gap_s']), ['ct', 't'])
        self.assertEqual(S.parse_targets('t=10-20,gap=3')['t'], (10.0, 20.0))

    def test_cli_territory_and_sites(self):
        import json
        outs = []
        for k in range(2):
            j = os.path.join(self.root, 'terr%d.json' % k); png = os.path.join(self.root, 'terr%d.png' % k)
            with redirect_stdout(io.StringIO()) as out:
                rc = S.main([self.mirror, '--extent=' + ','.join(map(str, EXT_CORR)), '--speeds', 'knife', '--json', j, '--png', png,
                             '--territory', '--site', 'b=1024,0,1536,512', '--cache-dir', os.path.join(self.root, 'cache')])
            self.assertEqual(rc, 0)
            self.assertIn('territory: area balance 1', out.getvalue())
            with open(j, 'rb') as f: outs.append(f.read())
        self.assertEqual(outs[0], outs[1])
        d = json.loads(outs[0])
        self.assertIn('territory', d); self.assertIn('b', d['sites']['sites'])


if __name__ == '__main__':
    unittest.main()
