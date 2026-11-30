"""Stage D water's choice of meshes, trigsplit's flat pieces, matscroll's see-through materials, disprestore's lids (1 Dec 2026, mg_kohztec_course).
AI-generated. Built on tools/box_template.vmap, no map content."""
import os, sys, unittest
import numpy as np
sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')))
import dmx, vmapedit as V, watervol as W, repair, texfix, displid, splitfaces as SF

WATER = b'materials/anubis/anubis_water_canal.vmat'
TRIG = b'materials/tools/toolstrigger.vmat'


class Ctx:
    def __init__(s): s.log, s.todo = [], []


class Base(unittest.TestCase):
    def setUp(self):
        self.m = V.Map(W.TEMPLATE); self.tm = V.Map(W.TEMPLATE); self.tn = self.tm.children(self.tm.world)[0]

    def box(self, mn, mx, mat, ent=None):
        j = W.box(self.m, self.tm, self.tn, mn, mx, mat)
        dmx.geta(self.m.E[self.m.world if ent is None else ent], b'children')[2].append(j)
        return j

    def ent(self, cls, mn, mx, mat, **kv):
        e = self.m.new_entity(cls, [0, 0, 0], kv)
        self.box(mn, mx, mat, e)
        return e


class Water(Base):
    POOL = ([0, 0, 0], [512, 512, 96])

    def hurt(self, mn, mx, **kv):
        return self.ent('trigger_hurt', mn, mx, TRIG, **{'damage': '200', 'StartDisabled': '0', **kv})

    def todo(self): return len(W.candidates(self.m))

    def test_rest_of_the_water_when_some_is_func_water(self):
        self.ent('func_water', [2000, 0, 0], [2200, 200, 90], WATER)
        self.box(*self.POOL, WATER)
        self.assertEqual(self.todo(), 1)
        self.assertEqual(W.run(self.m, Ctx()), 1)
        self.assertEqual(len(self.m.by_class('func_water')), 2)
        self.assertEqual(self.todo(), 0)

    def test_touching_func_water_is_left_alone(self):
        a = self.ent('func_water', [512, 0, 0], [700, 200, 90], WATER)
        self.box(*self.POOL, WATER); W.run(self.m, Ctx())
        self.assertEqual(sum(self.m.type(n) == b'CMapMesh' for n in self.m.children(a)), 1)

    def test_waterfall_sheet_is_not_water(self):
        self.box([0, 0, 0], [512, 4, 256], b'materials/watersource/waterfall/waterfallfull_512_clear.vmat')
        self.assertEqual(self.todo(), 0)

    def test_instant_kill_keeps_it_scenery(self):
        self.box(*self.POOL, WATER); self.hurt([0, 0, 0], [512, 512, 95])
        self.assertEqual(self.todo(), 0)
        c = Ctx(); self.assertEqual(W.run(self.m, c), 0)
        self.assertIn('scenery', ' '.join(c.log))

    def test_not_kept(self):
        for mn, mx, kv in (([0, 0, 0], [512, 512, 95], {'damage': '50'}), ([0, 0, 0], [512, 512, 95], {'StartDisabled': '1'}),
                           ([0, 0, 0], [512, 512, 95], {'filtername': 'f'}), ([0, 0, 0], [512, 512, 95], {'targetname': 'switched'}),
                           ([0, 0, 0], [256, 512, 95], {}), ([0, 0, 0], [512, 512, 20], {})):
            with self.subTest(kv=kv, mx=mx):
                self.setUp(); self.box(*self.POOL, WATER); self.hurt(mn, mx, **kv)
                self.assertEqual(self.todo(), 1)


class TrigSplit(Base):
    def flat(self, e, z):
        """a loose single face under the trigger, as the importer leaves it"""
        j = self.box([0, 0, z], [64, 64, z + 8], TRIG, e)
        polys, _ = SF.mesh_read(self.m, j)
        top = max(polys, key=lambda p: min(c['pos'][2] for c in p['corners']))
        self.assertIsNone(SF.mesh_write(self.m, j, [top]))
        return j

    def count(self): return len(self.m.by_class('trigger_multiple'))

    def test_loose_face_dropped(self):
        e = self.ent('trigger_multiple', [0, 0, 0], [64, 64, 8], TRIG); self.flat(e, 0)
        repair.split_triggers(self.m, Ctx())
        self.assertEqual(self.count(), 1)
        ms = [n for n in self.m.children(e) if self.m.type(n) == b'CMapMesh']
        self.assertEqual(len(ms), 1); lo, hi = self.m.bounds(ms[0]); self.assertAlmostEqual(hi[2] - lo[2], 8, 2)

    def test_two_volumes_and_a_face(self):
        e = self.ent('trigger_multiple', [0, 0, 0], [64, 64, 8], TRIG); self.flat(e, 0); self.box([200, 0, 0], [264, 64, 8], TRIG, e)
        repair.split_triggers(self.m, Ctx())
        self.assertEqual(self.count(), 2)

    def test_only_flat_pieces_are_kept(self):
        e = self.m.new_entity('trigger_multiple', [0, 0, 0], {}); self.flat(e, 0); self.flat(e, 100)
        repair.split_triggers(self.m, Ctx())
        self.assertEqual(self.count(), 2)

    def test_thickness_at_an_angle(self):
        P = np.array([[0, 0, 0], [64, 0, 64], [64, 64, 64], [0, 64, 0]], float)
        self.assertLess(repair._thickness(P), 1e-6)
        self.assertAlmostEqual(repair._thickness(np.vstack([P, P + np.array([-1, 0, 1]) * 10 / 2 ** .5])), 10, 3)


class MatScroll(unittest.TestCase):
    T = 'Layer0\n{\n    shader "%s"\n    %s\n    TextureColor "a.png"\n}\n'

    def test_translucent(self):
        t = texfix.unlit_blend(self.T % ('csgo_unlitgeneric.vfx', 'F_TRANSLUCENT 1'))
        self.assertIn('F_BLEND_MODE 1', t); self.assertNotIn('F_TRANSLUCENT', t); self.assertEqual(texfix.unlit_blend(t), t)

    def test_alpha_test(self):
        t = texfix.unlit_blend(self.T % ('csgo_unlitgeneric.vfx', 'F_ALPHA_TEST 1'))
        self.assertIn('F_BLEND_MODE 2', t); self.assertIn('g_flAlphaTestReference', t)

    def test_others_untouched(self):
        for s, f in (('csgo_complex.vfx', 'F_TRANSLUCENT 1'), ('csgo_unlitgeneric.vfx', 'F_BLEND_MODE 4'), ('csgo_unlitgeneric.vfx', '')):
            t = self.T % (s, f); self.assertEqual(texfix.unlit_blend(t), t)


def disp(corners, depth, n=9):
    """a displacement over 4 corners, pushed `depth` u straight down in the middle; Source winding (fnormal = minus the outward normal)"""
    C = np.array(corners, float); base = np.zeros((n, n, 3))
    for r in range(n):
        for c in range(n):
            a = C[0] + (C[1] - C[0]) * r / (n - 1); b = C[3] + (C[2] - C[3]) * r / (n - 1); base[r, c] = a + (b - a) * c / (n - 1)
    k = np.sin(np.linspace(0, np.pi, n)); pos = base.copy(); pos[..., 2] -= depth * np.outer(k, k)
    f = np.cross(C[1] - C[0], C[3] - C[0])
    return dict(n=n, base=base, pos=pos, corners=C, fnormal=f / np.linalg.norm(f))


class Lids(unittest.TestCase):
    TOP = [[0, 0, 64], [0, 1024, 64], [1024, 1024, 64], [1024, 0, 64]]       # outward normal up
    BOTTOM = [[0, 0, 32], [1024, 0, 32], [1024, 1024, 32], [0, 1024, 32]]    # outward normal down

    def test_pit_underside_is_a_lid(self):
        self.assertIn(1, displid.lids([disp(self.TOP, 340), disp(self.BOTTOM, 340)]))

    def test_ordinary_ground_keeps_its_body(self):
        self.assertEqual(displid.lids([disp(self.TOP, 40)]), {})
        side = [[p[0] + 1024, p[1], p[2]] for p in self.TOP]
        self.assertEqual(displid.lids([disp(self.TOP, 40), disp(side, 60)]), {})


if __name__ == '__main__':
    unittest.main()
