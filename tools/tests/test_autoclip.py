"""create/autoclip.py: the playerclip ramp over stairs (on the nosings, above every tread, walkable), the clip cap over low rails,
the opt-in clip= arguments of primitives.stairs and gen_world.fence (defaults byte-identical), and, where CS2 is installed, that the
tool materials exist in its VPKs.

  python -m unittest discover -s tools/tests -p "test_autoclip.py" -v
"""
import hashlib, math, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cs2mcp_fixtures as F
F.need_create()
sys.path.append(F.CREATE)
import primitives as P
import movement as MV
import autoclip as AC
import gen_world


def _h(o): return hashlib.sha256(repr(o).encode()).hexdigest()[:16]


def _top_z(shape, x, y):
    """highest z where the vertical line at (x, y) meets an up-facing face plane inside the shape's xy bounds"""
    verts, faces, _ = shape; best = None
    for f in faces:
        n = P._unit(P.newell(verts, f))
        if n[2] <= 0.01: continue
        a = verts[f[0]]
        xs = [verts[i][0] for i in f]; ys = [verts[i][1] for i in f]
        if not (min(xs) - 1e-6 <= x <= max(xs) + 1e-6 and min(ys) - 1e-6 <= y <= max(ys) + 1e-6): continue
        z = a[2] - (n[0] * (x - a[0]) + n[1] * (y - a[1])) / n[2]
        best = z if best is None else max(best, z)
    return best


class StairClip(unittest.TestCase):
    def check_flight(self, mins, maxs, steps, rise):
        c = AC.stair_clip(mins, maxs, steps, rise)
        self.assertEqual(P.check(c), [])
        self.assertTrue(all(m == AC.PLAYERCLIP for m in c[2]))
        ax = 0 if rise[1] == 'x' else 1; mid = (mins[1 - ax] + maxs[1 - ax]) / 2
        xy = lambda a: (a, mid) if ax == 0 else (mid, a)
        for a, z in AC.nosings(mins, maxs, steps, rise):                               # every nosing on the clip's top, none above it
            self.assertAlmostEqual(_top_z(c, *xy(a)), z, delta=0.01)
        run = (maxs[ax] - mins[ax]) / steps; h = (maxs[2] - mins[2]) / steps; sg = 1 if rise[0] == '+' else -1
        start = mins[ax] if sg > 0 else maxs[ax]
        for i in range(steps):                                                         # above every tread, along its whole depth
            for t in (0.0, 0.3, 0.7, 1.0):
                a = start + sg * run * (i + t)
                self.assertGreaterEqual(_top_z(c, *xy(a)), mins[2] + h * (i + 1) - 1e-6)
        return c

    def test_on_nosings(self):
        self.check_flight((0, 0, 0), (256, 64, 128), 16, '+x')
        self.check_flight((0, 0, 0), (64, 160, 80), 10, '-y')
        self.check_flight((10, 20, 30), (210, 84, 190), 10, '-x')
        self.check_flight((0, 0, 0), (64, 64, 16), 1, '+y')

    def test_slope_limit(self):
        AC.stair_clip((0, 0, 0), (160, 64, 160), 10)                                   # 16 / 16: 45 degrees
        with self.assertRaises(ValueError): AC.stair_clip((0, 0, 0), (160, 64, 170), 10)   # 17 / 16: 46.7 degrees

    def test_stairs_clip_arg(self):
        default = P.stairs((0, 0, 0), (128, 64, 64), 8, '+x', tread_mat='materials/t.vmat')
        self.assertEqual(_h(default), '69525d7df331a53f')                              # byte-identical to before clip= (19 Dec 2026)
        s, c = P.stairs((0, 0, 0), (128, 64, 64), 8, '+x', tread_mat='materials/t.vmat', clip=True)
        self.assertEqual(s, default); self.assertEqual(P.check(c), [])

    def test_from_shapes(self):
        st = P.stairs((0, 0, 0), (64, 160, 80), 10, '-y')
        r = AC.from_shapes([('stairs_a', st), ('rail_1', P.box((0, 0, 30), (128, 3, 33))), ('tall_fence', P.box((0, 0, 0), (128, 4, 96))),
                            ('crate', P.box((0, 0, 0), (32, 32, 32)))])
        names = [n for n, _ in r['shapes']]
        self.assertEqual(names, ['stairs_a_clip', 'rail_1_clip'])
        self.assertEqual(r['shapes'][0][1], AC.stair_clip((0, 0, 0), (64, 160, 80), 10, '-y'))
        self.assertEqual(max(v[2] for v in r['shapes'][1][1][0]), 30 + MV.PLAYER_HEIGHT + 8)
        self.assertIn('rail_clip', AC.from_shapes([('fence_diag', P.box((0, 0, 0), (128, 128, 40)))])['skipped'][0])


class RailClip(unittest.TestCase):
    def test_covers_rail(self):
        path = [(0, 0, 0), (256, 0, 0), (256, 256, 16)]
        fence = gen_world.fence(path)
        self.assertEqual(_h(fence), '6e404818f31db07d')                                # default unchanged
        withclip = gen_world.fence(path, clip=True)
        self.assertEqual(withclip[:-1], fence)
        name, c = withclip[-1]
        self.assertEqual(name, 'playerclip'); self.assertEqual(P.check(c), [])
        self.assertTrue(all(m == AC.PLAYERCLIP for m in c[2]))
        fv = [v for _, s in fence for v in s[0]]; cv = c[0]
        for k in range(3):
            self.assertLessEqual(min(v[k] for v in cv), min(v[k] for v in fv) + 1e-6)
            self.assertGreaterEqual(max(v[k] for v in cv), max(v[k] for v in fv) - 1e-6)
        self.assertGreaterEqual(max(v[2] for v in cv if v[0] < 1), 80.0 - 1e-6)            # 80 u over the path z at the start
        self.assertGreaterEqual(max(v[2] for v in cv) - 16, 80.0 - 1e-6)

    def test_grenade_and_tall(self):
        _, g = gen_world.fence([(0, 0, 0), (128, 0, 0)], clip=True, grenade=True)[-1]
        self.assertTrue(all(m == AC.GRENADECLIP for m in g[2]))
        self.assertIsNone(AC.rail_clip([(0, 0, 0), (128, 0, 0)], 72, 4))                   # over a crouch-jump: no clip needed
        self.assertEqual(len(gen_world.fence([(0, 0, 0), (128, 0, 0)], height=72, clip=True)), len(gen_world.fence([(0, 0, 0), (128, 0, 0)], height=72)))


@unittest.skipUnless(__import__('fgdcat').fgd_paths(), 'CS2 not installed')
class ToolMaterials(unittest.TestCase):
    def test_exist_in_vpks(self):
        import fgdcat, vpkdir
        names = set()
        for sub in ('csgo', 'core'):
            p = os.path.join(fgdcat.cs2_root(), 'game', sub, 'pak01_dir.vpk')
            if os.path.isfile(p): names |= set(vpkdir.read_dir(p))
        self.assertEqual([m for m in AC.TOOL_MATERIALS if m + '_c' not in names], [])


if __name__ == '__main__':
    unittest.main()
