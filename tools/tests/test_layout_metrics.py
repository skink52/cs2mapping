"""create/layout_metrics.py (layout topology) on create/gen_layout plans and one map built from a plan: the mirrored corridor (no loops,
two dead ends, the corridor the choke, 100 % mirror symmetry), a square of four rooms with a dead-end annex (one loop, two edge-disjoint
routes), the graph algorithms on small hand graphs (Brandes, Menger), byte-identical JSON on a rerun, exit 2 on a bad input, and the
cell-level metrics on the mirrored corridor map. Synthetic layouts; no game files.

  python -m unittest discover -s tools/tests -p "test_layout_metrics.py" -v
"""
import io, json, os, shutil, sys, tempfile, unittest
from contextlib import redirect_stdout, redirect_stderr
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cs2mcp_fixtures as F
F.need_create()
sys.path.append(F.CREATE)
import layout_metrics as LM

CORRIDOR = {'ceiling': False, 'rooms': {'t': [0, 0, 512, 512], 'ct': [1024, 0, 1536, 512], 'corr': [0, 512, 1536, 640]},
            'doors': [['t', 'corr', 64, 96], ['ct', 'corr', 64, 96]]}
# t (spawn) - a - m (ct spawn) - b - t: a square of rooms; d hangs off a (a dead end)
SQUARE = {'rooms': {'t': [0, 0, 256, 256], 'a': [256, 0, 512, 256], 'b': [0, 256, 256, 512], 'm': [256, 256, 512, 512], 'd': [512, 0, 640, 256]},
          'doors': [['t', 'a', 64, 96], ['t', 'b', 64, 96], ['a', 'm', 64, 96], ['b', 'm', 64, 96], ['a', 'd', 64, 96]]}
MAP = r'''
import os, sys
sys.path.insert(0, CREATE)
import vmapgen, vmaplib, primitives as P, gen_layout
P.CATALOG = None
d = vmapgen.open_map(os.path.join(TOOLS, 'box_template.vmap'), os.path.dirname(OUT))
gen_layout.write(gen_layout.build(%r), 't')
vmaplib.ent('info_player_terrorist', (256, 128, 8), group='t')
vmaplib.ent('info_player_counterterrorist', (1280, 128, 8), group='t')
vmapgen.finish(d, OUT, group='t')
''' % CORRIDOR
EXT = (-64, -64, 1600, 704)


class Graphs(unittest.TestCase):
    def test_brandes_path(self):
        adj = LM.make_graph('abc', [('a', 'b', 1), ('b', 'c', 1)])
        bc = LM.betweenness(adj)
        self.assertAlmostEqual(bc['b'], 1.0); self.assertAlmostEqual(bc['a'], 0.0)
        self.assertEqual(LM.loops(adj), 0)

    def test_brandes_split_paths(self):
        # a square a-b-d, a-c-d: b and c each carry half of the a-d shortest paths
        adj = LM.make_graph('abcd', [('a', 'b', 1), ('b', 'd', 1), ('a', 'c', 1), ('c', 'd', 1)])
        bc = LM.betweenness(adj)
        self.assertAlmostEqual(bc['b'], bc['c']); self.assertAlmostEqual(bc['b'], 1 / 6)
        self.assertEqual(LM.loops(adj), 1)
        self.assertEqual(LM.edge_disjoint_paths(adj, 'a', 'd'), 2)
        self.assertEqual(LM.edge_disjoint_paths(adj, 'a', 'b'), 2)

    def test_menger_bridge(self):
        # two triangles joined by one edge: one edge-disjoint path across
        adj = LM.make_graph('abcdef', [('a', 'b', 1), ('b', 'c', 1), ('c', 'a', 1), ('c', 'd', 1), ('d', 'e', 1), ('e', 'f', 1), ('f', 'd', 1)])
        self.assertEqual(LM.edge_disjoint_paths(adj, 'a', 'f'), 1)
        self.assertEqual(LM.loops(adj), 2)
        # parallel doors count separately
        adj2 = LM.make_graph('ab', [('a', 'b', 1), ('a', 'b', 2)])
        self.assertEqual(LM.edge_disjoint_paths(adj2, 'a', 'b'), 2); self.assertEqual(LM.loops(adj2), 1)


class Plan(unittest.TestCase):
    def test_corridor(self):
        r = LM.plan_metrics(CORRIDOR)
        self.assertEqual(r['loops'], 0)
        self.assertEqual(sorted(r['dead_ends']), ['ct', 't'])
        self.assertEqual(r['choke'], ['corr'])
        self.assertAlmostEqual(r['betweenness']['corr'], 1.0)
        self.assertEqual(r['symmetry']['max'], 100.0)
        self.assertEqual(r['symmetry']['x'], 100.0); self.assertEqual(r['symmetry']['bisector'], 100.0)
        self.assertAlmostEqual(r['free_space'], (2 * 512 * 512 + 1536 * 128) / (1536 * 640), places=3)
        self.assertEqual(r['eccentricity']['t'], r['eccentricity']['ct'])
        self.assertEqual(r['level'], 'simulated')

    def test_square_with_annex(self):
        r = LM.plan_metrics(SQUARE, spawns={'t': 't', 'ct': 'm'}, sites={'a': 'a', 'd': 'd'})
        self.assertEqual(r['loops'], 1)
        self.assertEqual(r['dead_ends'], ['d'])
        self.assertEqual(r['routes'], {'ct-a': 2, 'ct-d': 1, 't-a': 2, 't-d': 1})
        self.assertEqual(r['choke'][0], 'a')                       # every path to the annex runs through a
        self.assertLess(r['symmetry']['max'], 100.0)
        self.assertLess(r['eccentricity']['a'], r['eccentricity']['d'])

    def test_build_output_same_as_plan(self):
        r = LM.plan_metrics(CORRIDOR)
        rooms, ds = LM._rooms_doors(CORRIDOR)
        out = {'rooms': {n: {'box': list(v['box']), 'centre': list(v['centre'])} for n, v in rooms.items()},
               'doors': [{'between': d['between'], 'at': d['at'], 'width': 64} for d in ds]}
        self.assertEqual(LM.to_json(LM.plan_metrics(out)), LM.to_json(r))

    def test_cli_json_deterministic_and_bad_input(self):
        root = tempfile.mkdtemp(prefix='cs2map_lm_')
        try:
            p = os.path.join(root, 'plan.json')
            with open(p, 'w') as f: json.dump(SQUARE, f)
            outs = []
            for k in range(2):
                j = os.path.join(root, 'o%d.json' % k)
                with redirect_stdout(io.StringIO()) as o:
                    self.assertEqual(LM.main([p, '--spawn', 't=t', '--spawn', 'ct=m', '--json', j]), 0)
                self.assertIn('1 loops', o.getvalue())
                with open(j, 'rb') as f: outs.append(f.read())
            self.assertEqual(outs[0], outs[1])
            with redirect_stderr(io.StringIO()):
                self.assertEqual(LM.main([os.path.join(root, 'missing.json')]), 2)
                self.assertEqual(LM.main([p, '--spawn', 't=nope']), 2)
        finally:
            shutil.rmtree(root, ignore_errors=True)


class Cells(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tempfile.mkdtemp(prefix='cs2map_lmcell_')
        cls.map = F.make_map(os.path.join(cls.root, 'content', 'csgo_addons', 'test_addon', 'maps', 'lm.vmap'), MAP)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    def test_cell_metrics_mirrored(self):
        import check_play as CP, spread as S
        A = S._Map(); A.cache_dir = os.path.join(self.root, 'cache'); A.extent = EXT
        ctx = CP.open_ctx(self.map, A)
        st = S.spawn_starts(ctx)
        r = LM.cell_metrics(ctx, st)
        self.assertGreater(r['nodes'], 10)
        self.assertEqual(r['components'], 1)
        self.assertGreaterEqual(r['symmetry']['x'], 99.0)
        self.assertGreaterEqual(r['symmetry']['bisector'], 99.0)
        self.assertAlmostEqual(r['symmetry_axes']['x'][0], 768.0, delta=8)
        self.assertIsInstance(r['sketchbook']['choke_groups'], int)
        self.assertTrue(r['choke'])
        # the busiest groups are in the corridor
        y = r['group_xyz'][r['choke'][0]][1]
        self.assertGreater(y, 480)
        self.assertEqual(LM.to_json(r), LM.to_json(LM.cell_metrics(ctx, st)))


if __name__ == '__main__':
    unittest.main()
