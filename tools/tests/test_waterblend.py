"""tools/waterblend.py --horizon: water to the horizon through the 3D skybox (a new skybox map, or one the map already has).
Maps are built on tools/box_template.vmap, the material is a stand-in csgo_water_fancy vmat: no map content, no CS2.

  python -m unittest discover -s tools/tests -p "test_waterblend.py" -v
"""
import os, sys, tempfile, unittest
TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)
import dmx, vmapedit as V, watervol as W, waterblend as WB

WATER = 'materials/test/sea_water.vmat'
VMAT = '''// THIS FILE IS AUTO-GENERATED

Layer0
{
\tshader "csgo_water_fancy.vfx"

\tF_REFLECTION_TYPE 2 // SSR over Environment Cube Map
\tg_flSkyBoxFadeRange "0.000"
\tg_flSkyBoxScale "16.000"
\tg_vMapUVMax "[0.000 0.000]"
\tg_vMapUVMin "[0.000 0.000]"
}
'''


def build(path, water=((-1000, -500, -200), (1000, 500, 64)), sky_ref=None):
    m = V.Map(W.TEMPLATE)
    for n in list(m.children(m.world)): m.remove_node(n)
    tm = V.Map(W.TEMPLATE); tnode = tm.children(tm.world)[0]
    world = dmx.geta(m.E[m.world], b'children')[2]
    world.append(W.box(m, tm, tnode, [-4000, -4000, -400], [4000, 4000, -300], b'materials/dev/reflectivity_50.vmat'))
    world.append(W.box(m, tm, tnode, [-4000, -4000, 3000], [4000, 4000, 3100], b'materials/tools/toolsskybox.vmat'))
    e = m.new_entity('func_water', [0, 0, 0], {})
    dmx.geta(m.E[e], b'children')[2].append(W.box(m, tm, tnode, list(water[0]), list(water[1]), WATER.encode()))
    m.new_entity('light_environment', [0, 0, 500], {'brightness': '2'})
    m.new_entity('info_player_terrorist', [0, 0, 80], {})
    if sky_ref is not None:
        m.new_entity('skybox_reference', sky_ref, {'targetMapName': 'maps/test_3dskybox.vmap', 'worldGroupID': 'skyboxWorldGroup0'})
    m.save(path)


def sky_map(path, cam=(500, 500, -3000), scale=16):
    m = V.Map(W.TEMPLATE)
    for n in list(m.children(m.world)): m.remove_node(n)
    c = m.new_entity('sky_camera', list(cam), {'scale': str(scale)})
    m.save(path)


class Horizon(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); d = self.tmp.name
        self.content = d
        os.makedirs(os.path.join(d, 'materials', 'test')); os.makedirs(os.path.join(d, 'maps'))
        open(os.path.join(d, WATER), 'w').write(VMAT)
        self.main = os.path.join(d, 'maps', 'test.vmap')
        self.out = os.path.join(d, 'maps', 'test_out.vmap'); self.sky = os.path.join(d, 'maps', 'test_3dskybox.vmap')

    def tearDown(self): self.tmp.cleanup()

    def water_box(self, m):
        ws, lo, hi = WB.water_of(m)
        return ws, lo, hi

    def test_new_skybox(self):
        build(self.main)
        files, log = WB.horizon(self.main, self.out, self.sky, self.content, 'test', None)
        main, sky = V.Map(self.out), V.Map(self.sky)
        refs = main.by_class('skybox_reference')
        self.assertEqual(len(refs), 1)
        self.assertEqual(main.P(refs[0], 'targetMapName'), 'maps/test_3dskybox.vmap')
        cams = sky.by_class('sky_camera')
        self.assertEqual(float(sky.P(cams[0], 'scale')), 16)                     # CS2's default, core/base.fgd
        self.assertEqual(dmx.get(sky.E[sky.world], b'mapUsageType'), b'skybox')
        self.assertEqual(len(sky.by_class('light_environment')), 1)                  # copied
        self.assertFalse(sky.by_class('info_player_terrorist') or sky.by_class('func_water'))
        ws, lo, hi = self.water_box(sky)
        self.assertAlmostEqual(hi[2], 4.0, places=3)                                # main water top 64 / 16
        self.assertAlmostEqual(hi[0] - lo[0], 16250, places=1)                      # 130 000 world units each way at 1:16
        self.assertTrue(all(x == 'materials/test/test_water_skybox.vmat' for _, x in ws))
        self.assertEqual(len(sky.by_class('env_combined_light_probe_volume')), 1)
        mv, sv = files['materials/test/test_water.vmat'], files['materials/test/test_water_skybox.vmat']
        self.assertIn('g_flSkyBoxFadeRange "0.100000"', mv)
        self.assertIn('g_flSkyBoxScale "16.000000"', mv)
        self.assertIn('g_vMapUVMin "[-1000 -500', mv)
        self.assertIn('F_REFLECTION_TYPE 2', mv)                                    # main water keeps its reflections
        self.assertIn('F_REFLECTION_TYPE 2', sv)                                    # the same water texture in the skybox
        self.assertIn('g_flSkyBoxFadeRange "0.000000"', sv)
        self.assertEqual(sv.split('\n', 1)[1].replace('g_flSkyBoxFadeRange "0.000000"', '').split('g_vMapUVMax')[0],
                         mv.split('\n', 1)[1].replace('g_flSkyBoxFadeRange "0.100000"', '').split('g_vMapUVMax')[0])   # only the fade and MapUV differ
        files, log = WB.horizon(self.main, self.out, self.sky + '2', self.content, 'test', None, sky_cubemap=True)
        self.assertIn('F_REFLECTION_TYPE 1', files['materials/test/test_water_skybox.vmat'])   # the _skybox variant, opt-in
        self.assertFalse(any(l.startswith('warning') for l in log), log)

    def test_existing_skybox(self):
        build(self.main, sky_ref=(0, 0, 100))
        sky_map(self.sky, cam=(500, 500, -3000), scale=16)
        self.assertRaises(SystemExit, WB.horizon, self.main, self.out, self.sky, self.content, 'test', None)   # needs --sky
        WB.horizon(self.main, self.out, self.sky, self.content, 'test', None, sky_in=self.sky, reach=16000, scale=100)   # the skybox's own 16 wins
        main, sky = V.Map(self.out), V.Map(self.sky)
        self.assertEqual(len(main.by_class('skybox_reference')), 1)                # not added twice
        ws, lo, hi = self.water_box(sky)
        self.assertAlmostEqual(hi[2], -3000 + (64 - 100) / 16, places=3)           # cam z + (top - ref z) / scale
        self.assertAlmostEqual((lo[0] + hi[0]) / 2, 500, places=3)                 # water centre (0, 0) under the reference
        self.assertAlmostEqual(hi[0] - lo[0], 2000, places=1)                       # 16 000 / 16 each way

    def test_skybox_with_water_refused(self):
        build(self.main)
        WB.horizon(self.main, self.out, self.sky, self.content, 'test', None)
        with self.assertRaises(SystemExit) as cm:
            WB.horizon(self.out, self.out, self.sky, self.content, 'test', None, sky_in=self.sky)
        self.assertIn('already has water', str(cm.exception))

    def test_warns_without_sky_faces(self):
        build(self.main)
        m = V.Map(self.main)
        for n, mats in list(WB.meshes(m)):
            if 'materials/tools/toolsskybox.vmat' in mats: m.remove_node(n)
        m.save(self.main)
        files, log = WB.horizon(self.main, self.out, self.sky, self.content, 'test', None)
        self.assertTrue(any('no toolsskybox' in l for l in log))

    def test_draw_limit_warning(self):
        build(self.main, water=((-25000, -500, -200), (1000, 500, 64)))
        files, log = WB.horizon(self.main, self.out, self.sky, self.content, 'test', None)
        self.assertIn('WARNING: the water reaches 25000', ' '.join(log))             # CS2 stops drawing water 20 000 from the origin

if __name__ == '__main__':
    unittest.main()
