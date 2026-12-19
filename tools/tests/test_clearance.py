"""create/clearance.py, primitives.cover / cover_class and gen_kits.cover_class: stairs players can walk, slopes they slide on, doors
and ceilings they fit under, cover heights. Pure geometry; no game files.

  python -m unittest discover -s tools/tests -p "test_clearance.py" -v
"""
import hashlib, math, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cs2mcp_fixtures as F
F.need_create()
sys.path.append(F.CREATE)
import primitives as P
import movement as MV
import clearance as C
import gen_layout, gen_buildings, gen_kits


def _h(o): return hashlib.sha256(repr(o).encode()).hexdigest()[:16]


class Stairs(unittest.TestCase):
    def test_riser_and_tread(self):
        ok = C.check_stairs((0, 0, 0), (160, 64, 180), 10)                              # 18 u risers, 16 u treads: walkable,
        self.assertEqual([n for n in ok if n.startswith('problem')], [])                # but 48 degrees is too steep to clip smooth
        self.assertEqual(len(ok), 1); self.assertIn('stair_clip', ok[0])
        self.assertEqual(C.check_stairs((0, 0, 0), (256, 64, 128), 16), [])            # 8 / 16
        bad = C.check_stairs((0, 0, 0), (160, 64, 190), 10)                             # 19 u risers
        self.assertEqual(len(bad), 1); self.assertIn('riser 19', bad[0])
        bad = C.check_stairs((0, 0, 0), (150, 64, 80), 10, '+x')                        # 15 u treads
        self.assertTrue(any('tread 15' in n for n in bad))
        self.assertTrue(C.check_stairs((0, 0, 0), (64, 150, 80), 10, '-y'))              # tread measured along the rise axis
        self.assertEqual(C.check_stairs((0, 0, 0), (64, 160, 80), 10, '-y'), [])

    def test_stairs_for(self):
        s = C.stairs_for(128)
        self.assertEqual((s['steps'], s['riser'], s['tread'], s['run']), (16, 8.0, 16.0, 256.0))
        self.assertEqual(C.stairs_for(128, run=384)['tread'], 24.0)
        self.assertEqual(C.stairs_for(100)['steps'], 13)
        with self.assertRaises(ValueError): C.stairs_for(128, run=200)
        with self.assertRaises(ValueError): C.stairs_for(128, riser=19)

    def test_primitives_strict(self):
        P.stairs((0, 0, 0), (160, 64, 180), 10, strict=True)
        with self.assertRaises(ValueError): P.stairs((0, 0, 0), (160, 64, 190), 10, strict=True)
        P.stairs((0, 0, 0), (160, 64, 190), 10)                                         # not strict: no change


class Slopes(unittest.TestCase):
    def wedge(self, deg):
        return P.wedge((0, 0, 0), (100, 64, 100 * math.tan(math.radians(deg))), '+x')

    def test_45_walks_46_slides(self):
        self.assertAlmostEqual(MV.MAX_WALK_DEG, 45.573, places=3)
        self.assertEqual(C.check_shape(self.wedge(45)), [])
        bad = C.check_shape(self.wedge(46), 'ramp')
        self.assertEqual(len(bad), 1); self.assertIn('slide', bad[0])
        self.assertEqual(C.check_shape(self.wedge(46), 'surf_ramp_1'), [])
        self.assertEqual(C.check_shape(self.wedge(46), surf=True), [])
        self.assertEqual(len(C.slopes(self.wedge(30))), 1)
        self.assertEqual(C.check_shape(P.box((0, 0, 0), (64, 64, 64))), [])
        self.assertEqual(C.slopes(P.stairs((0, 0, 0), (128, 64, 64), 8)), [])


class Openings(unittest.TestCase):
    def test_doors(self):
        self.assertEqual(C.check_openings([(64, 96)]), [])
        n = C.check_openings([{'width': 64, 'height': 72, 'between': ['a', 'b']}])
        self.assertEqual(len(n), 1); self.assertTrue(n[0].startswith('warning:')); self.assertIn('crouch only', n[0])
        self.assertTrue(C.check_openings([(32, 96)])[0].startswith('problem:'))
        self.assertTrue(C.check_openings([(64, 54)])[0].startswith('problem:'))
        self.assertEqual(C.check_openings([(33, 73)]), [])

    def test_ceilings(self):
        self.assertEqual(C.check_ceilings({'a': 128}), [])
        self.assertIn('crouch only', C.check_ceilings({'a': {'height': 64}})[0])
        self.assertTrue(C.check_ceilings({'a': 50})[0].startswith('problem:'))

    def test_layout_and_building_notes(self):
        plan = {'rooms': {'a': [0, 0, 256, 256], 'b': [256, 0, 512, 256]}, 'doors': [['a', 'b', 64, 96]]}
        out = gen_layout.build(plan)
        self.assertEqual(out['clearance'], [])
        self.assertEqual(_h(out['shapes']), '610904add60a5e65')                         # geometry as before the lint (19 Dec 2026)
        low = gen_layout.build({'rooms': plan['rooms'], 'doors': [['a', 'b', 64, 72]]})
        self.assertEqual(len(low['clearance']), 1); self.assertIn('crouch only', low['clearance'][0])
        b = gen_buildings.building((0, 0, 384, 256), 2)
        self.assertEqual(b['clearance'], [])
        self.assertEqual(_h(b['shapes']), '197b304efe54922c')
        self.assertTrue(gen_buildings.building((0, 0, 384, 256), 2, door_size=(28, 104))['clearance'][0].startswith('problem:'))
        self.assertTrue(gen_buildings.building((0, 0, 384, 256), 2, floor_h=70)['clearance'])


class Cover(unittest.TestCase):
    def test_classes(self):
        lo, hi = MV.COVER['headglitch']
        self.assertTrue(MV.PLAYER_CROUCH_HEIGHT < lo < hi < MV.EYE)                    # head shows standing, hides crouching
        self.assertTrue(MV.EYE < MV.COVER['full'])
        self.assertEqual([P.cover_class(h) for h in (72, 58, 56, 60, 50, 44, 30)],
                         ['full', 'headglitch', 'headglitch', 'headglitch', 'crouch', 'low', 'low'])

    def test_cover_blocks(self):
        for kind, h, w in (('full', 72, 64), ('headglitch', 58, 64), ('low', 44, 48)):
            s = P.cover(kind, (100, 200, 8))
            self.assertEqual(P.check(s), [])
            zs = [v[2] for v in s[0]]; xs = [v[0] for v in s[0]]
            self.assertAlmostEqual(max(zs) - min(zs), h); self.assertAlmostEqual(min(zs), 8)
            self.assertAlmostEqual(max(xs) - min(xs), w)
            self.assertEqual(P.cover_class(max(zs) - min(zs)), kind)
        r = P.cover('full', (0, 0, 0), facing=45)
        self.assertEqual(P.check(r), []); self.assertAlmostEqual(max(v[0] for v in r[0]), 32 * math.sqrt(2))
        self.assertEqual(P.check(P.cover('low', (0, 0, 0), facing=(0, 1))), [])
        self.assertEqual(P.cover_class(max(v[2] for v in P.cover(50, (0, 0, 0))[0])), 'crouch')
        with self.assertRaises(ValueError): P.cover('tall', (0, 0, 0))

    def test_kit_parts(self):
        kit = gen_kits.load('street_small')
        got = {p['key']: gen_kits.cover_class(p) for p in kit['parts']}
        self.assertEqual(got['crate32'], 'low'); self.assertEqual(got['barrel'], 'crouch'); self.assertEqual(got['streetlight'], 'full')


if __name__ == '__main__':
    unittest.main()
