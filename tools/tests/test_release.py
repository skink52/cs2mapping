"""release.py: dependency walk from a map, compiled-file mapping, PUBLISH.md, apply into a new addon (never uploads).

  python -m unittest discover -s tools/tests -p "test_release.py" -v
"""
import os, shutil, sys, time, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cs2mcp_fixtures as F
import release as R
import fgdcat, radarvtex

F_PNG = b'\x89PNG\r\n\x1a\n\0\0\0\rIHDR' + (1024).to_bytes(4, 'big') * 2 + b'\x08\x06\0\0\0'      # the header of a 1024 px png

# a cut-down gameinfo.gi: comments, a [$CONDITION] tag, other blocks around AddonConfig, and no "sounds" folder on purpose
GAMEINFO = '''"GameInfo"
{
	game	"Counter-Strike 2" // a comment
	FileSystem { SearchPaths { Game csgo [$WIN64] } }
	AddonConfig
	{
		"VpkDirectories"
		{
			"exclude"       "maps/content_examples"
			"include"       "maps"
			"include"       "materials"
			"include"       "models"
			"include"       "soundevents"
			"include"       "panorama/images/overheadmaps"
			"include"       "resource/overviews"
			"include"       "addoninfo.txt"
		}
		"AllowAddonDownload" "1"
	}
	ToolsEnvironment { "ErrorMaterialIsFatalError" "1" }
}
'''


class Release(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root, cls.vmap = F.temp_root()
        c = os.path.join(cls.root, 'content', 'csgo_addons', 'test_addon')
        g = os.path.join(cls.root, 'game', 'csgo_addons', 'test_addon')
        F.write(os.path.join(c, 'models', 'test', 'crate.vmdl'),
                '<!-- kv3 -->\n{ rootNode = { children = [ { _class = "RenderMeshFile" filename = "models/test/crate.fbx" } '
                '{ _class = "MaterialRemap" to = "materials/test/crate.vmat" } { to = "materials/dev/reflectivity_50.vmat" } ] } }')
        F.write(os.path.join(c, 'models', 'test', 'crate.fbx'), 'fbx')
        F.write(os.path.join(c, 'materials', 'test', 'crate.vmat'), 'Layer0\n{\n\tshader "csgo_complex.vfx"\n\tTextureColor "materials/test/crate_color.png"\n}\n')
        F.write(os.path.join(c, 'materials', 'test', 'crate_color.png'), 'png')
        F.write(os.path.join(c, 'materials', 'test', 'unused.vmat'), 'Layer0 { }')
        F.write(os.path.join(c, 'soundevents', 'soundevents_addon.vsndevts'), '<!-- kv3 -->\n{ ev = { vsnd_files_track_01 = "sounds/test/a.vsnd" } }')
        F.write(os.path.join(c, 'sounds', 'test', 'a.wav'), 'wav')
        F.write(os.path.join(c, 'addoninfo.txt'), '"AddonInfo" { }')
        F.write(os.path.join(c, 'resource', 'overviews', 'test_map.txt'), '"test_map" { }')
        F.write(os.path.join(c, 'panorama', 'images', 'overheadmaps', 'test_map_radar_psd.png'), F_PNG, 'wb')
        F.write(os.path.join(c, 'panorama', 'images', 'overheadmaps', 'test_map_radar_psd.vtex'), radarvtex.text('panorama/images/overheadmaps/test_map_radar_psd.png', 1024))
        for rel in ('maps/test_map.vpk', 'models/test/crate.vmdl_c', 'materials/test/crate.vmat_c', 'soundevents/soundevents_addon.vsndevts_c'):
            F.write(os.path.join(g, *rel.split('/')), b'x' * 1000, 'wb')
        old = time.time() - 3600
        os.utime(os.path.join(g, 'materials', 'test', 'crate.vmat_c'), (old, old))          # older than its source: stale
        F.write(os.path.join(cls.root, 'game', 'csgo', 'gameinfo.gi'), GAMEINFO)      # this install's VpkDirectories leave out sounds/
        cls.plan = R.Plan(cls.vmap, 'test_map_release', cs2=cls.root).build()
        cls.s = cls.plan.summary()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    def test_sources(self):
        src = set(self.s['sources'])
        for rel in ('models/test/crate.vmdl', 'models/test/crate.fbx', 'materials/test/crate.vmat', 'materials/test/crate_color.png',
                    'soundevents/soundevents_addon.vsndevts', 'sounds/test/a.wav', 'addoninfo.txt', 'resource/overviews/test_map.txt',
                    'panorama/images/overheadmaps/test_map_radar_psd.png', 'panorama/images/overheadmaps/test_map_radar_psd.vtex'):
            self.assertIn(rel, src)
        self.assertNotIn('materials/test/unused.vmat', src)
        self.assertEqual(self.s['maps'], ['maps/test_map.vmap'])

    def test_missing_and_compiled(self):
        self.assertIn('materials/test/sky.vmat', self.s['missing'])
        self.assertIn('models/test/missing.vmdl', self.s['missing'])
        self.assertIn('maps/test_map.vpk', self.s['compiled'])
        self.assertIn('sounds/test/a.vsnd_c', self.s['compiled_missing'])
        self.assertIn('materials/test/crate.vmat_c', self.s['compiled_stale'])
        self.assertNotIn('materials/test/crate_color.vtex_c', self.s['compiled_missing'])    # images compile inside the vmat
        self.assertIn('Build first', self.s['publish_md']); self.assertIn('**test_map_release**', self.s['publish_md'])

    def test_vpk_dirs_fixture(self):
        d = R.vpk_dirs(self.root)
        self.assertEqual(d['exclude'], ['maps/content_examples'])
        self.assertIn('resource/overviews', d['include']); self.assertNotIn('sounds', d['include'])
        self.assertTrue(R.in_workshop_vpk('maps/test_map.vpk', d))
        self.assertTrue(R.in_workshop_vpk('Materials\\Test\\crate.vmat_c', d))       # case and backslashes
        self.assertTrue(R.in_workshop_vpk('addoninfo.txt', d))
        self.assertFalse(R.in_workshop_vpk('maps/content_examples/x.vpk', d))
        self.assertFalse(R.in_workshop_vpk('materialsx/a.vmat_c', d))                   # a prefix is a whole folder name
        self.assertFalse(R.in_workshop_vpk('panorama/scripts/x.vjs_c', d))
        self.assertIsNone(R.vpk_dirs(os.path.join(self.root, 'nowhere')))

    def test_not_in_workshop_vpk(self):
        self.assertEqual(self.s['not_in_workshop_vpk'], ['sounds/test/a.vsnd_c'])          # planned (compiled_missing) under sounds/
        self.assertTrue(self.s['vpk_dirs_checked'])
        md = self.s['publish_md']
        self.assertIn('Not in the Workshop VPK', md)
        self.assertIn('## Before you upload', md)
        self.assertIn('mat_print_error_materials', md); self.assertIn('map_workshop test_map_release test_map', md)
        self.assertLess(md.index('## Before you upload'), md.index('## Upload (by hand)'))

    def test_lossy_radar_stops_a_release(self):
        p = os.path.join(self.plan.content, 'panorama', 'images', 'overheadmaps', 'test_map_radar_psd.vtex')
        with open(p) as f: good = f.read()
        self.assertEqual(self.s['radar_lossy'], []); self.addCleanup(F.write, p, good); F.write(p, good.replace('BGRA8888', 'BC7'))
        s = R.Plan(self.vmap, 'test_map_release', cs2=self.root).build().summary()
        self.assertEqual(len(s['radar_lossy']), 1); self.assertIn('The radar loses quality', s['publish_md'])
        F.write(p, good); css = os.path.join(self.plan.content, 'panorama', 'styles', 'custom_game', 'hud.css')
        F.write(css, '.p { background-image: url("file://{images}/overheadmaps/test_map_radar.psd"); }'); self.addCleanup(os.remove, css)
        self.assertEqual(len(R.Plan(self.vmap, 'test_map_release', cs2=self.root).build().summary()['radar_lossy']), 1)      # the css would make DXT5 of it

    def test_kv1(self):
        t = R.kv1('"a" "1" // x\n b { c "2" d [$X] { e f } } "tail"')
        self.assertEqual(t, [('a', '1'), ('b', [('c', '2'), ('d', [('e', 'f')])])])

    @unittest.skipUnless(os.path.isfile(os.path.join(fgdcat.cs2_root(), 'game', 'csgo', 'gameinfo.gi')), 'needs a CS2 install')
    def test_real_install(self):
        d = R.vpk_dirs()
        self.assertIsNotNone(d)
        for folder in ('maps', 'materials', 'models', 'soundevents'): self.assertIn(folder, d['include'])
        self.assertTrue(R.in_workshop_vpk('maps/x.vpk', d))

    def test_apply(self):
        out = os.path.join(self.root, 'out')
        res = self.plan.apply(out)
        self.assertTrue(os.path.exists(os.path.join(out, 'content', 'csgo_addons', 'test_map_release', 'maps', 'test_map.vmap')))
        self.assertTrue(os.path.exists(os.path.join(out, 'game', 'csgo_addons', 'test_map_release', 'maps', 'test_map.vpk')))
        self.assertTrue(os.path.exists(os.path.join(out, 'content', 'csgo_addons', 'test_map_release', 'PUBLISH.md')))
        self.assertFalse(os.path.exists(os.path.join(out, 'content', 'csgo_addons', 'test_map_release', 'materials', 'test', 'unused.vmat')))
        with self.assertRaises(FileExistsError): self.plan.apply(out)
        import contextlib, io
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(R.main([self.vmap, '--name', 'test_addon']), 0)             # dry run never refuses
        with self.assertRaises(ValueError): R.Plan(self.vmap, 'test_addon', cs2=self.root).build().apply(self.root, force=True)


if __name__ == '__main__':
    unittest.main()
