"""tools/vmatc.py: synthetic vmat_c files (s2fixtures.material_value, written as KV3 v4 and v5, raw and LZ4) all decode through
kv3bin and give the same vmat text from to_vmat(); set_param edits it. No stock material is read. AI-generated.

  python -m unittest discover -s tools/tests -p "test_vmatc.py" -v
"""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s2fixtures as F
import vmatc


class VmatC(unittest.TestCase):
    def test_v4_and_v5_give_the_same_vmat(self):
        texts = {}
        for version in (4, 5):
            for comp in (0, 1):
                texts[(version, comp)] = vmatc.to_vmat(vmatc.parse(F.vmat_c(version, comp)), 'materials/test/water_test.vmat_c')
        self.assertEqual(len(set(texts.values())), 1, texts)
        t = texts[(5, 1)]
        self.assertIn('\tshader "csgo_water_fancy.vfx"', t)
        self.assertIn('\tF_REFLECTION 1', t)
        self.assertIn('\tF_TRANSLUCENT 0', t)                         # UINT32_ZERO (node type 26)
        self.assertIn('\tg_flFresnelExponent "2.500000"', t)
        self.assertIn('\tg_vWaterFogColor "[0.500000 0.250000 0.125000 1.000000]"', t)
        self.assertNotIn('TextureColor', t)                          # unset-texture default colours are left out
        self.assertIn('\tg_tNormal "materials/test/water_normal.vtex_c"', t)
        self.assertIn('\t\twater "1"', t)
        self.assertNotIn('Representative', t)
        self.assertIn('\t\tPhysicsSurfaceProperties "water"', t)

    def test_set_param(self):
        t = vmatc.to_vmat(vmatc.parse(F.vmat_c(5, 1)))
        t2 = vmatc.set_param(t, 'g_flFresnelExponent', '"4.000000"')
        self.assertIn('\tg_flFresnelExponent "4.000000"', t2)
        self.assertNotIn('"2.500000"', t2)
        t3 = vmatc.set_param(t, 'g_flNew', '"1.000000"')
        self.assertIn('\tshader "csgo_water_fancy.vfx"\n\tg_flNew "1.000000"\n', t3)

    def test_data_block(self):
        self.assertEqual(vmatc.data_block(F.vmat_c(4, 0))[:4], bytes([4, 0x33, 0x56, 0x4b]))


if __name__ == '__main__':
    unittest.main()
