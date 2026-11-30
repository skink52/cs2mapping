"""zfight.placed: mesh origins are absolute, under brush entities too, and rotation counts. AI-generated."""
import os, sys, unittest
sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')))
import vmapedit as V, zfight, dmx

TEMPLATE = os.path.join(os.path.dirname(os.path.abspath(zfight.__file__)), 'box_template.vmap')


class Placed(unittest.TestCase):
    def setUp(self):
        self.m = V.Map(TEMPLATE)
        self.n = next(i for i in self.m.children(self.m.world) if self.m.type(i) == b'CMapMesh')

    def check(self):
        a = sorted(tuple(round(v, 2) for v in p) for p in self.m.mesh_points(self.n))
        b = sorted({tuple(round(v, 2) for v in p) for n, _, _, loop in zfight.faces(self.m) if n == self.n for p in loop})
        self.assertEqual(sorted(set(a)), b)

    def test_world(self): self.check()

    def test_under_an_entity(self):
        m, n = self.m, self.n
        e = m.new_entity('func_brush', [500, -300, 40], {})
        kids = dmx.geta(m.E[m.world], b'children'); kids[2] = [x for x in kids[2] if x != n]
        dmx.geta(m.E[e], b'children')[2].append(n)
        a = dmx.geta(m.E[n], b'origin'); a[2] = type(a[2])([500.0, -300.0, 40.0])
        self.check()

    def test_rotated(self):
        a = dmx.geta(self.m.E[self.n], b'angles'); a[2] = type(a[2])([0.0, 30.0, 0.0])
        self.check()


if __name__ == '__main__':
    unittest.main()
