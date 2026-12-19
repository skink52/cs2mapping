"""radar.py vertical sections: overview_text with bomb sites, insets and "verticalsections" (parsed back with the repo's KeyValues
reader, vmf.parse), auto_split on synthetic floors (two storeys, one floor, floors side by side at different heights), bomb site
letters and fractions, the legacy overview text byte for byte, and run() on a stand-in map writing a default and a lower image.
No game files, no CS2.

  python -m unittest discover -s tools/tests -p "test_radar_sections.py" -v
"""
import os, re, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
import radar as R
import vmf

# radar.py's overview text before vertical sections were added (pos -1234 5678, scale 4.56, spawns 0.10/0.20 and 0.30/0.40)
LEGACY = '''// Overview (radar) description for m: rendered from the map geometry (floors shaded by height)
// Radar image: content\\csgo_addons\\m\\panorama\\images\\overheadmaps\\m_radar_psd.png

"m"
{
	"material"	"overviews/m_radar"	// texture file
	"pos_x"		"-1234"	// upper left world coordinate
	"pos_y"		"5678"
	"scale"		"4.56"
	"rotate"	"0"
	"zoom"		"1.0"

	// loading screen icons and positions
	"CTSpawn_x"	"0.10"
	"CTSpawn_y"	"0.20"
	"TSpawn_x"	"0.30"
	"TSpawn_y"	"0.40"
}
'''


def kv(text):
    """vmf.parse has no // comments: strip them (outside quotes) first."""
    return vmf.parse('\n'.join(re.sub(r'^((?:[^"/]|"[^"]*")*)//.*$', r'\1', ln) for ln in text.splitlines()))


def quad(x0, y0, x1, y1, z):
    return np.array([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], np.float64)


def stairs(x0, y0, z0, z1, step=16, width=128, depth=16):
    """Small treads between two storeys (each a tiny share of the floor area)."""
    return [quad(x0, y0 + i * depth, x0 + width, y0 + (i + 1) * depth, z) for i, z in enumerate(range(z0 + step, z1, step))]


class OverviewText(unittest.TestCase):
    def test_legacy_byte_identical(self):
        self.assertEqual(R.overview_text('m', -1234.4, 5678.2, 4.5612, (0.1, 0.2, 0.3, 0.4)), LEGACY)

    def test_split_parses_and_has_schema_keys(self):
        t = R.overview_text('m', -1234, 5678, 4.56, (0.1, 0.2, 0.3, 0.4), sites={'A': (0.25, 0.5), 'B': (0.75, 0.125)},
                            split=(-495, -11024, 11024), insets=(0.05, 0.06, 0.07, 0.08))
        self.assertTrue(t.startswith(LEGACY.rsplit('}', 1)[0]))      # the legacy keys come first, unchanged
        root = kv(t)
        self.assertEqual([n.name for n in root.ch], ['m'])
        m = root.ch[0]
        self.assertEqual(m.get('material'), 'overviews/m_radar')
        for k, v in (('bombA_x', 0.25), ('bombA_y', 0.5), ('bombB_x', 0.75), ('bombB_y', 0.125),
                     ('inset_left', 0.05), ('inset_top', 0.06), ('inset_right', 0.07), ('inset_bottom', 0.08)):
            self.assertAlmostEqual(float(m.get(k)), v, places=3, msg=k)
        (vs,) = [n for n in m.ch if n.name == 'verticalsections']
        sec = {n.name: n for n in vs.ch}
        self.assertEqual(set(sec), {'default', 'lower'})
        self.assertEqual((int(sec['default'].get('AltitudeMax')), int(sec['default'].get('AltitudeMin'))), (11024, -495))
        self.assertEqual((int(sec['lower'].get('AltitudeMax')), int(sec['lower'].get('AltitudeMin'))), (-495, -11024))
        used = set(k for k, _ in m.kv) | {n.name for n in m.ch} | {n.name for n in vs.ch} | {k for n in vs.ch for k, _ in n.kv}
        self.assertTrue(set(R.OVERVIEW_EXTRA_KEYS) <= used)

    def test_float_split_bounds_cover_high_maps(self):
        z, lo, hi = R.altitude_bounds(11700)
        self.assertTrue(lo < 11700 < hi and hi >= 10000 + 0 and lo <= -10000)
        z, lo, hi = R.altitude_bounds(0, -300, 12500)
        self.assertGreater(hi, 12500); self.assertLessEqual(lo, -10000)

    def test_sites_only(self):
        root = kv(R.overview_text('m', 0, 0, 1, (0.5, 0.5, 0.5, 0.5), sites={'A': (0.1, 0.9)}))
        m = root.ch[0]
        self.assertEqual(m.get('bombA_x'), '0.100'); self.assertIsNone(m.get('bombB_x')); self.assertEqual(m.ch, [])


class AutoSplit(unittest.TestCase):
    def test_two_storeys(self):
        ground = [quad(x, y, x + 256, y + 256, 0) for x in range(0, 1024, 256) for y in range(0, 1024, 256)]
        upper = [quad(x, y, x + 256, y + 256, 256) for x in range(0, 768, 256) for y in range(0, 1024, 256)]
        z = R.auto_split(ground + upper + stairs(800, 100, 0, 256))
        self.assertIsNotNone(z)
        self.assertTrue(16 < z < 256, z)
        self.assertTrue(all(P[:, 2].mean() >= z for P in upper) and all(P[:, 2].mean() < z for P in ground))

    def test_nuke_like_depth(self):
        top = [quad(0, 0, 2048, 2048, 0)]
        low = [quad(512, 512, 1536, 1536, -700)]
        z = R.auto_split(top + low)
        self.assertTrue(-700 < z < 0, z)

    def test_single_floor(self):
        self.assertIsNone(R.auto_split([quad(x, 0, x + 256, 256, 0) for x in range(0, 2048, 256)]))
        self.assertIsNone(R.auto_split([quad(0, 0, 512, 512, 0), quad(0, 512, 512, 1024, 8)]))   # a step is no storey
        self.assertIsNone(R.auto_split([]))

    def test_side_by_side_no_overlap(self):
        self.assertIsNone(R.auto_split([quad(0, 0, 1024, 1024, 0), quad(1024, 0, 2048, 1024, 512)]))
        self.assertIsNone(R.auto_split([quad(0, 0, 1024, 1024, 0), quad(3000, 0, 4024, 1024, 512)]))

    def test_small_mezzanine_is_not_a_storey(self):
        # a balcony holding under 20 % of the floor area gets no image of its own
        self.assertIsNone(R.auto_split([quad(0, 0, 2048, 2048, 0), quad(0, 0, 256, 256, 256)]))


class BombSites(unittest.TestCase):
    def test_letters(self):
        self.assertEqual(R.site_letter('0', 'whatever'), 'A')
        self.assertEqual(R.site_letter('1', 'site_a'), 'B')               # the designation wins
        self.assertEqual(R.site_letter('', 'site_a'), 'A')
        self.assertEqual(R.site_letter(None, 'BombSite_B'), 'B')
        self.assertEqual(R.site_letter('', 'bombsiteb'), 'B')
        self.assertIsNone(R.site_letter('', 'target_1'))

    def test_fracs_in_range(self):
        px, py, span = -1000.0, 1000.0, 2000.0
        f = R.site_fracs([('0', '', (-500, 500)), ('', 'site_b', (900, -900)), ('', 'site_b', (700, -700)),
                          ('', 'other', (0, 0)), ('', 'site_a', (5000, 5000))], px, py, span)
        self.assertEqual(set(f), {'A', 'B'})
        for x, y in f.values(): self.assertTrue(0 <= x <= 1 and 0 <= y <= 1)
        self.assertAlmostEqual(f['B'][0], 0.9); self.assertAlmostEqual(f['B'][1], 0.9)   # averaged, top-left origin

    def test_bomb_targets_origin_fallback(self):
        class M:                                  # brush-less targets: origin is used; designation and targetname read via m.P
            def by_class(s, *c): return [7, 8]
            def children(s, e): return []
            def type(s, e): return b''
            def origin(s, e): return [100.0 * e, -50.0, 3.0]
            def P(s, e, k, d=None): return {'bomb_site_designation': '1' if e == 8 else ''}.get(k, 'site_a' if e == 7 else '')
        self.assertEqual(R.bomb_targets(M()), [('', 'site_a', (700.0, -50.0)), ('1', '', (800.0, -50.0))])

    def test_insets(self):
        ins = R.insets_for((-800, -700), (600, 900), -1000, 1000, 2000)
        self.assertEqual(len(ins), 4)
        for v, e in zip(ins, (0.1, 0.05, 0.2, 0.15)): self.assertAlmostEqual(v, e)


class FakeMap:
    """Just what radar.run reads when the stand-in world_faces / world_polys are patched in."""
    def entities(self): return []
    def by_class(self, *c): return []
    def children(self, n): return []


class FakeAddon:
    addon = 'm'; textures = None
    def __init__(self): self.files = {}; self.game_files = {}; self.log = []
    def write(self, p, data): self.files[p] = data


class RunSplit(unittest.TestCase):
    def setUp(self):
        ground = [('dev/floor.vmat', quad(x, y, x + 256, y + 256, 0), None) for x in range(0, 1024, 256) for y in range(0, 1024, 256)]
        upper = [('dev/floor.vmat', quad(x, y, x + 256, y + 256, 256), None) for x in range(0, 768, 256) for y in range(0, 1024, 256)]
        self.faces = ground + upper
        self._wf, self._wp = R.world_faces, R.lighting.world_polys
        R.world_faces = lambda m: list(self.faces); R.lighting.world_polys = lambda m: []

    def tearDown(self):
        R.world_faces, R.lighting.world_polys = self._wf, self._wp

    def test_auto_writes_two_images(self):
        c = FakeAddon()
        R.run(FakeMap(), c, size=64, ss=1, split_z='auto')
        names = sorted(c.files)
        self.assertEqual(names, ['panorama/images/overheadmaps/m_lower_radar_psd.png', 'panorama/images/overheadmaps/m_lower_radar_psd.vtex',
                                 'panorama/images/overheadmaps/m_radar_psd.png', 'panorama/images/overheadmaps/m_radar_psd.vtex'])
        self.assertIn('m_lower_radar_psd.png', str(c.files['panorama/images/overheadmaps/m_lower_radar_psd.vtex']))
        t = c.game_files['resource/overviews/m.txt'].decode()
        m = kv(t).ch[0]
        (vs,) = [n for n in m.ch if n.name == 'verticalsections']
        split = int({n.name: n for n in vs.ch}['default'].get('AltitudeMin'))
        self.assertTrue(0 < split < 256)
        self.assertIsNotNone(m.get('inset_left'))
        self.assertIsNone(m.get('bombA_x'))                               # no bomb targets in the stand-in map

    def test_auto_on_one_floor_is_legacy(self):
        self.faces = [f for f in self.faces if f[1][0, 2] == 0]
        a, b = FakeAddon(), FakeAddon()
        R.run(FakeMap(), a, size=64, ss=1, split_z='auto'); R.run(FakeMap(), b, size=64, ss=1)
        self.assertEqual(sorted(a.files), ['panorama/images/overheadmaps/m_radar_psd.png', 'panorama/images/overheadmaps/m_radar_psd.vtex'])
        self.assertEqual(a.game_files, b.game_files)
        self.assertEqual(a.files, b.files)
        self.assertNotIn('verticalsections', a.game_files['resource/overviews/m.txt'].decode())


if __name__ == '__main__':
    unittest.main()
