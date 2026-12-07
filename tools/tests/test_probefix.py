"""probefix.py: open air / void / solid from a point, tiling under the voxel cap, origin search. Runs without CS2.

  python -m unittest discover -s tools/tests -p "test_probefix.py" -v
"""
import os, sys, unittest
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import probefix as PF


def cube(c, h, inward):
    """12 triangles of an axis box; outward-facing (a solid block) or inward-facing (a room's walls, seen from inside)"""
    c = np.asarray(c, float); out = []
    for ax in range(3):
        for sgn in (-1, 1):
            u, v = [a for a in range(3) if a != ax]
            n = np.zeros(3); n[ax] = sgn
            q = []
            for du, dv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                p = c.copy(); p[ax] += sgn * h; p[u] += du * h; p[v] += dv * h; q.append(p)
            t1, t2 = (q[0], q[1], q[2]), (q[0], q[2], q[3])
            for t in (t1, t2):
                N = np.cross(t[1] - t[0], t[2] - t[0])
                if (N @ n > 0) == inward: t = (t[0], t[2], t[1])
                out.append(t)
    return out


class State(unittest.TestCase):
    def setUp(self):
        self.F = PF.Faces(T=cube((0, 0, 0), 500, True) + cube((200, 0, 0), 50, False))   # a room with a solid block in it

    def test_air_void_solid(self):
        self.assertEqual(self.F.state((-200, 0, 0))[0], 'air')
        self.assertEqual(self.F.state((200, 0, 0))[0], 'solid')             # inside the block: back faces all round
        self.assertEqual(self.F.state((2000, 0, 0))[0], 'void')
        self.assertAlmostEqual(self.F.state((-200, 0, 0))[1], 300)          # nearest face: the -x wall

    def test_air_origin_avoids_the_block(self):
        o = PF.air_origin(self.F, (100, -50, -50), (260, 50, 50), np.zeros((0, 3)), 24)
        self.assertIsNotNone(o)
        self.assertEqual(self.F.state(o)[0], 'air')
        self.assertIsNone(PF.air_origin(self.F, (160, -40, -40), (240, 40, 40), np.zeros((0, 3)), 24))   # all inside the block

    def test_stand_points_first(self):
        o = PF.air_origin(self.F, (-400, -400, -400), (400, 400, 400), np.array([(-300.0, 100, 0)]), 48)
        self.assertEqual(list(o), [-300, 100, 0])


class Tiles(unittest.TestCase):
    def test_cap(self):
        T = PF.tiles((0, 0, 0), (11344, 11776, 4352), 48)                  # kohztec's whole-map volume: 236x245x91 voxels
        self.assertEqual(len(T), 6)
        for a, b in T: self.assertTrue(all((b[k] - a[k]) / 48 <= PF.MAX_VOX + 1e-6 for k in range(3)))
        self.assertEqual(min(a[0] for a, _ in T), 0); self.assertAlmostEqual(max(b[0] for _, b in T), 11344)
        self.assertEqual(len(PF.tiles((0, 0, 0), (2000, 300, 900), 24)), 1)


if __name__ == '__main__':
    unittest.main()
