"""faceindex.py + reach.py: faces and props as arrays, the flood fill from the spawns, escapes through a gap, void edges,
kill triggers, teleport destinations and a stock prop (data/stock_prop_facts.jsonl) closing the gap; perfcheck.py (cost,
never seen), preview3d.py (top view, contact sheet, one perspective view) and region.py (cut, spawns, refusals) on the same maps.

  python -m unittest discover -s tools/tests -p "test_reach.py" -v
"""
import os, shutil, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cs2mcp_fixtures as F
import faceindex as FI
import reach as R
import perfcheck as PC
import preview3d as PV
import region as RG

CRATE = 'models/props/de_ancient/ancient_crates/ancient_crate_assembly_100x100_01.vmdl'   # collision 100 x 100, 68.6 high

BUILD = r'''
import os, sys
sys.path.insert(0, CREATE)
import vmapgen, vmaplib, primitives as P
P.CATALOG = None
d = vmapgen.open_map(os.path.join(TOOLS, 'box_template.vmap'), os.path.dirname(OUT))
P.add(P.box((0, 0, -32), (1400, 1024, 0)), group='t')                        # floor, runs 376 u past the east wall
P.add(P.box((-16, -16, 0), (0, 1040, 160)), group='t')                       # west wall
P.add(P.box((0, -16, 0), (1024, 0, 160)), group='t')                         # south wall
P.add(P.box((0, 1024, 0), (1024, 1040, 160)), group='t')                     # north wall
P.add(P.box((1024, 0, 0), (1040, 480, 160)), group='t')                      # east wall with a 64-unit gap at y 480-544
P.add(P.box((1024, 544, 0), (1040, 1024, 160)), group='t')
P.add(P.box((1300, 0, -600), (1400, 1024, -560)), group='t')                 # a pit floor far under the east end
P.add(P.box((-400, 0, 400), (-300, 100, 440)), group='t')                    # a lone platform nobody walks to
P.add(P.box((0, 0, -2000), (64, 64, -1968), 'materials/tools/toolsnodraw.vmat'), group='t')
P.add(P.box((3000, 3000, -1500), (3100, 3100, -1400), 'materials/hidden.vmat'), group='t')   # far under the floor's horizon: never seen
vmaplib.ent('info_player_terrorist', (200, 200, 0), group='t')
vmaplib.ent('info_teleport_destination', (-350, 50, 440), group='t', targetname='tp')
if BLOCK:
    vmaplib.ent('prop_static', (1016, 512, 0), group='t', model=CRATE, solid='6')
vmapgen.finish(d, OUT, group='t')
'''


def build(root, name, block):
    code = 'BLOCK = %r\nCRATE = %r\n' % (block, CRATE) + BUILD
    return F.make_map(os.path.join(root, 'content', 'csgo_addons', 'test_addon', 'maps', name), code)


class Maps(unittest.TestCase):
    """builds the two test maps once per class (no tests of its own)"""
    @classmethod
    def setUpClass(cls):
        cls.root = tempfile.mkdtemp(prefix='cs2map_reach_')
        os.environ['CS2MAP_CACHE'] = os.path.join(cls.root, 'cache')
        cls.open_map = build(cls.root, 'open.vmap', False)
        cls.blocked_map = build(cls.root, 'blocked.vmap', True)

    @classmethod
    def tearDownClass(cls):
        os.environ.pop('CS2MAP_CACHE', None)
        shutil.rmtree(cls.root, ignore_errors=True)

    def codes(self, res, code):
        return [f for f in res['findings'] if f['code'] == code]


class Reach(Maps):
    def test_scene(self):
        sc = FI.load(self.open_map)
        self.assertEqual(len(sc.spawns), 1)
        self.assertEqual(len(sc.teleports), 1)
        nodraw = [i for i, m in enumerate(sc.materials) if 'toolsnodraw' in m]
        self.assertTrue(nodraw and ((sc.flags[sc.mat == nodraw[0]] & FI.TOOL) > 0).all())
        again = FI.load(self.open_map)                      # from the cache
        self.assertEqual(again.tris.shape, sc.tris.shape)
        self.assertEqual(again.spawns, sc.spawns)
        self.assertTrue(os.listdir(os.path.join(self.root, 'cache', 'faces')))

    def test_escape_through_gap(self):
        res = R.check(FI.load(self.open_map), R.parse_area('0,0,1024,1024'), teleports=False)
        esc = self.codes(res, 'escape')
        self.assertEqual(len(esc), 1, res['findings'])
        self.assertGreater(esc[0]['at'][0], 1024)

    def test_void_edge_and_pit(self):
        res = R.check(FI.load(self.open_map), teleports=False)
        voids = self.codes(res, 'void_edge')
        self.assertTrue(voids, res['findings'])
        for v in voids:                                     # the east floor ends in nothing; the pit at x 1300+ is floor below
            self.assertGreater(v['at'][0], 1040)

    def test_kill_trigger_covers_the_drop(self):
        sc = FI.load(self.open_map)
        sc.triggers = [('trigger_hurt', [1040, -100, -3000], [1500, 1100, -100])]
        self.assertFalse(self.codes(R.check(sc, teleports=False), 'void_edge'))

    def test_prop_closes_the_gap(self):
        res = R.check(FI.load(self.blocked_map), R.parse_area('0,0,1024,1024'), teleports=False)
        self.assertFalse(self.codes(res, 'escape'), res['findings'])
        self.assertFalse(self.codes(res, 'void_edge'), res['findings'])
        sc = FI.load(self.blocked_map)
        crate = [p for p in sc.props if p['model'] == CRATE][0]
        self.assertEqual(crate['tris'], 9372)
        self.assertLess(abs(crate['foot'][0][1] - (512 - 50.7)), 0.5)
        res = R.check(sc, R.parse_area('0,0,1024,1024'), props=False, teleports=False)
        self.assertTrue(self.codes(res, 'escape'))           # without props the gap is open again

    def test_teleport_destination_seeds(self):
        sc = FI.load(self.blocked_map)
        without = R.flood(sc, teleports=False)
        with_tp = R.flood(sc)
        self.assertEqual((without['seeds'], with_tp['seeds']), (1, 2))
        self.assertGreater(int(with_tp['reached'].sum()), int(without['reached'].sum()))

    def test_cli_png(self):
        png = os.path.join(self.root, 'top.png')
        self.assertEqual(R.main([self.open_map, '--area', '0,0,1024,1024', '--png', png, '--no-teleports']), 1)
        self.assertTrue(os.path.getsize(png) > 100)
        self.assertEqual(R.main([self.blocked_map, '--area', '0,0,1024,1024', '--no-teleports']), 0)


class CostPreviewRegion(Maps):
    def test_cost_and_never_seen(self):
        res = PC.cost(FI.load(self.blocked_map))
        self.assertEqual(res['heaviest_props'][0]['model'], CRATE)
        self.assertEqual(res['triangles']['props'], 9372)
        self.assertGreater(res['triangles']['meshes'], 0)
        ns = res['never_seen']
        self.assertIsInstance(ns, dict, ns)
        hidden = [o['at'] for o in ns['objects']]
        self.assertTrue(any(a[0] == 3050 and a[1] == 3050 for a in hidden), ns)
        self.assertFalse(any(abs(a[0] - 700) < 400 for a in hidden), ns)    # the walled yard players stand in

    def test_previews(self):
        from PIL import Image
        sc = FI.load(self.blocked_map)
        out = os.path.join(self.root, 'sheet.png')
        PV.render(sc, out, size=(320, 180))
        self.assertEqual(Image.open(out).size, (640, 540))
        top = os.path.join(self.root, 'top.png')
        PV.render(sc, top, view='top', size=(200, 200), box=(0, 0, 1400, 1024))
        img = Image.open(top).convert('RGB')
        self.assertNotEqual(img.getpixel((100, 100)), (24, 24, 28))       # the floor is drawn
        eye = os.path.join(self.root, 'eye.png')
        PV.render(sc, eye, eye=(200, 200, 64), ang=(10, 0), size=(160, 90))   # standing on the floor: near plane clipping
        px = Image.open(eye).convert('RGB').getpixel((80, 85))
        self.assertNotEqual(px, (198, 216, 232))                            # the floor in front, not sky

    def test_region(self):
        res = RG.cut(self.blocked_map, [[0, 0, 600, 600]])
        self.assertTrue(res['out'].endswith('blocked_region.vmap'))
        self.assertEqual((res['spawns_inside'], res['spawns_added']), (1, 0))
        sc = FI.load(res['out'], cache=False)
        lo, hi = sc.tris.reshape(-1, 3).min(axis=0), sc.tris.reshape(-1, 3).max(axis=0)
        self.assertLess(hi[0], 2000)                                        # the far hidden box is gone
        self.assertEqual(len(sc.spawns), 1)
        self.assertEqual(len(sc.teleports), 0)                              # spatial point entities outside the box go
        self.assertFalse([p for p in sc.props if p['model'] == CRATE])      # the crate at x 1016 is outside
        res2 = RG.cut(self.blocked_map, [[2900, 2900, 3200, 3200]])
        self.assertEqual(res2['spawns_added'], 2)                           # no spawn inside: T and CT added
        with self.assertRaises(ValueError):
            RG.cut(self.blocked_map, [[0, 0, 10, 10]], out=self.blocked_map)
        with self.assertRaises(ValueError):
            RG.cut(self.blocked_map, [[0, 0, 10, 10]], out=self.open_map)   # an existing map that is not a region


if __name__ == '__main__':
    unittest.main()
