"""create/check_play.py --heights (cover_heights): crates, stacks, a crate on a ledge, a wall, and what is not cover (a table, a bridge, a roof, a
platform with a ramp, a player clip). Synthetic, no CS2, no map file.

  python -m unittest discover -s tools/tests -p "test_cover_heights.py" -v
"""
import contextlib, io, os, shutil, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cs2mcp_fixtures as F
F.need_create()
sys.path.append(F.CREATE); sys.path.append(os.path.join(F.CREATE, 'test'))
import play_nav_test as S
CP, W, CLIP = S.CP, S.W, S.CLIP

FLOOR = ((0, 0, -64), (1024, 512, 0), W)


def pieces(boxes, only='1', floor=(FLOOR,), box=None):
    ctx, _ = S.run(S.scene(list(floor) + boxes, S.SPAWN), only, nav_model=False, from_above=False)
    return CP.cover_heights(ctx, box), ctx


class Heights(unittest.TestCase):
    def hs(self, *a, **k): return sorted(p['h'] for p in pieces(*a, **k)[0])

    def test_crates(self):
        got, _ = pieces([((400, 200, 0), (464, 264, 64), W), ((640, 192, 0), (832, 384, 96), W)])
        self.assertEqual([p['h'] for p in got], [96, 64])                          # the largest first
        self.assertTrue(640 < got[0]['x'] < 832 and 192 < got[0]['y'] < 384)
        self.assertEqual(self.hs([((400, 200, 0), (464, 264, 64), W)], only='9'), [64])        # check 1 not run

    def test_stack_counts_from_the_floor(self):
        self.assertEqual(self.hs([((600, 200, 0), (728, 328, 48), W), ((632, 232, 48), (696, 296, 112), W)]), [48, 112])
        self.assertEqual(self.hs([((600, 200, 0), (664, 264, 48), W), ((600, 200, 48), (664, 264, 96), W)]), [96])     # same size: one number
        self.assertEqual(self.hs([((600, 200, -8), (664, 264, 56), W)]), [56])      # sunk into the floor

    def test_ledge_gives_a_range(self):
        got, _ = pieces([((600, 224, -64), (664, 288, 64), W)], floor=(((0, 0, -64), (632, 512, 0), W), ((632, 0, -128), (1024, 512, -40), W)))
        self.assertEqual([(p['h_lo'], p['h_hi']) for p in got], [(64, 104)])

    def test_crate_under_a_balcony(self):
        stairs = [((200 + 16 * i, 0, 0), (216 + 16 * i, 96, 16 * (i + 1)), W) for i in range(8)]
        got = self.hs(stairs + [((328, 0, 0), (1024, 96, 128), W), ((600, 96, 0), (664, 160, 64), W), ((800, 300, 0), (864, 364, 80), W)])
        self.assertEqual(got, [64, 80])                                             # stepping off the balcony onto it does not make it a floor

    def test_not_cover(self):
        self.assertEqual(self.hs([((600, 200, 0), (664, 264, 16), W)]), [])         # a step
        self.assertEqual(self.hs([((600, 200, 0), (664, 264, 64), CLIP)]), [])      # a player clip stops no bullet
        self.assertEqual(self.hs([((600, 200, 0), (664, 264, 240), W)]), [])        # a pillar
        self.assertEqual(self.hs([((600, 100, 120), (760, 400, 136), W)]), [])      # a bridge
        steps = [((400 + 32 * i, 200, 0), (432 + 32 * i, 328, 16 * (i + 1)), W) for i in range(4)] + [((528, 200, 0), (720, 328, 64), W)]
        self.assertEqual(self.hs(steps), [])                                       # a platform players walk up to

    def test_under_a_ceiling(self):
        room = [((0, 0, 0), (1024, 16, 128), W), ((0, 496, 0), (1024, 512, 128), W), ((0, 16, 0), (16, 496, 128), W), ((1008, 16, 0), (1024, 496, 128), W),
                ((0, 0, 128), (1024, 512, 136), W)]
        self.assertEqual(self.hs(room + [((600, 200, 0), (664, 264, 64), W)]), [64])        # the crate, not the roof or its walls

    def test_box_and_picture(self):
        two = [((400, 200, 0), (464, 264, 64), W), ((800, 200, 0), (864, 264, 80), W)]
        got, ctx = pieces(two, box=(700, 0, 1024, 512)); self.assertEqual([p['h'] for p in got], [80])
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d, True); out = io.StringIO(); all_ = CP.cover_heights(ctx)
        with contextlib.redirect_stdout(out): CP.render(ctx, os.path.join(d, 'a.png'), (0, 0, 1024, 512), heights=all_)
        self.assertIn('cover heights: 2 written\n', out.getvalue()); self.assertTrue(os.path.getsize(os.path.join(d, 'a.png')) > 1000)
        with contextlib.redirect_stdout(out): CP.render(ctx, os.path.join(d, 'b.png'), (0, 0, 1024, 512), heights=all_ + all_)
        self.assertIn('2 written, 2 left out', out.getvalue())


if __name__ == '__main__':
    unittest.main()
