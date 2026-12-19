"""mapsanity.py: spawns on floors / in floors / without headroom / over the void, probes, team checks. Runs without CS2.

  python -m unittest discover -s tools/tests -p "test_mapsanity.py" -v
"""
import os, shutil, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cs2mcp_fixtures as F
import mapsanity


class Geometry(unittest.TestCase):
    def test_z_at_and_floor(self):
        tri = ((0, 0, 0), (100, 0, 0), (0, 100, 10))
        self.assertAlmostEqual(mapsanity.z_at(tri, 10, 50), 5.0)
        self.assertIsNone(mapsanity.z_at(tri, 90, 90))
        self.assertAlmostEqual(mapsanity.floor_below([tri], (10, 10, 20)), 1.0)
        self.assertIsNone(mapsanity.floor_below([tri], (10, 10, 500)))
        roof = ((-50, -50, 40), (50, -50, 40), (0, 50, 40))
        self.assertEqual(mapsanity.ceiling_above([roof], (0, 0, 0)), 40)
        self.assertIsNone(mapsanity.ceiling_above([roof], (0, 0, -40)))   # 80 above the feet: clear

    def test_ray_escapes(self):
        import numpy as np
        q = lambda a, b, c, d: [(a, b, c), (a, c, d)]
        box = []                                                            # a closed 200 u cube round the origin
        for s in (-100, 100):
            box += q((s, -100, -100), (s, 100, -100), (s, 100, 100), (s, -100, 100))
            box += q((-100, s, -100), (100, s, -100), (100, s, 100), (-100, s, 100))
            box += q((-100, -100, s), (100, -100, s), (100, 100, s), (-100, 100, s))
        T = np.array(box, float)
        self.assertEqual(mapsanity.ray_escapes(T, (0, 0, 0)), [])
        self.assertEqual(len(mapsanity.ray_escapes(T, (500, 0, 0))), 5)    # outside: only the ray back toward the cube hits
        self.assertEqual(mapsanity.ray_escapes(T[:-2], (0, 0, 0)), [(0.0, 0.0, 1.0)])   # no roof: one open side


class FixtureMap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root, cls.vmap = F.temp_root()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    def codes(self, res):
        out = {}
        for f in res['findings']: out.setdefault(f['code'], []).append(f['text'])
        return out

    def test_spawns(self):
        res = mapsanity.run(self.vmap)
        c = self.codes(res)
        self.assertEqual(len(c['spawn_in_floor']), 1); self.assertIn('200 100 0', c['spawn_in_floor'][0])
        self.assertEqual(len(c['spawn_headroom']), 1); self.assertIn('340 340 8', c['spawn_headroom'][0])
        self.assertIn('32.0 u above', c['spawn_headroom'][0])
        self.assertEqual(len(c['spawn_not_on_floor']), 1); self.assertIn('2000 2000 400', c['spawn_not_on_floor'][0])
        self.assertNotIn('100 100 8', ' '.join(sum(c.values(), [])))       # the good spawn
        self.assertEqual(res['errors'], 1)

    def test_lighting_and_world(self):
        c = self.codes(mapsanity.run(self.vmap))
        self.assertIn('1 of 4 spawns', c['probe_uncovered'][0])
        self.assertNotIn('sun_missing', c); self.assertNotIn('sky_missing', c)
        self.assertIn('lightmapres_missing', c); self.assertIn('nav_seed_missing', c)
        self.assertNotIn('probe_oversize', c); self.assertNotIn('sky_moondome', c)
        self.assertIn('256 256 64 is in the void', c['probe_origin_void'][0])     # the fixture is an open floor, not a sealed map
        self.assertIn('sky_shell_missing', c)                                     # env_sky, no toolsskybox face

    def test_modes(self):
        c = self.codes(mapsanity.run(self.vmap, 'classic', min_spawns=2))
        self.assertIn('bombsite_missing', c)
        self.assertEqual(len(c['spawn_count']), 1)                          # CT has 1 < 2; T has 3


def empty_map():
    import vmapedit as V, watervol, dmx
    m = V.Map(watervol.TEMPLATE); dmx.geta(m.E[m.world], b'children')[2] = []
    return m


def codes(m, name=None):
    out = {}
    for f in mapsanity.check(m, 'classic', name=name): out.setdefault(f['code'], []).append(f['text'])
    return out


class BombSites(unittest.TestCase):
    """func_bomb_target designation and env_cs_place (point-style boxes: no meshes, so _box_of reads box_mins / box_maxs)"""
    def test_dup_and_missing_place(self):
        m = empty_map()
        m.new_entity('func_bomb_target', [0, 0, 0], {'targetname': 'site1'})                       # unset = 0 (A)
        m.new_entity('func_bomb_target', [2000, 0, 0], {'targetname': 'site2', 'bomb_site_designation': '0'})
        m.new_entity('env_cs_place', [0, 0, 0], {'place_name': 'BombsiteA', 'box_mins': '-256 -256 -64', 'box_maxs': '256 256 64'})
        c = codes(m, 'de_test')
        self.assertEqual(len(c['bombsite_designation_dup']), 1); self.assertIn('site2', c['bombsite_designation_dup'][0])
        self.assertEqual(len(c['bombsite_place_missing']), 1); self.assertIn('site2', c['bombsite_place_missing'][0])
        self.assertNotIn('places_none', c)

    def test_clean_sites(self):
        m = empty_map()
        m.new_entity('func_bomb_target', [0, 0, 0], {'targetname': 'a'})
        m.new_entity('func_bomb_target', [2000, 0, 0], {'targetname': 'b', 'bomb_site_designation': '1'})
        m.new_entity('env_cs_place', [0, 0, 0], {'place_name': 'BombsiteA', 'box_mins': '-256 -256 -64', 'box_maxs': '256 256 64'})
        m.new_entity('env_cs_place', [2000, 0, 0], {'place_name': 'Bombsite B', 'box_mins': '-256 -256 -64', 'box_maxs': '256 256 64'})
        c = codes(m, 'de_test')
        for k in ('bombsite_designation_dup', 'bombsite_place_missing', 'places_none'): self.assertNotIn(k, c)

    def test_places_none(self):
        m = empty_map()
        self.assertIn('places_none', codes(m, 'cs_office_test'))
        self.assertNotIn('places_none', codes(m, 'mg_test'))
        self.assertNotIn('places_none', codes(m))                         # no name: not checked
        m.new_entity('env_cs_place', [0, 0, 0], {'place_name': 'Lobby'})
        self.assertNotIn('places_none', codes(m, 'de_test'))


class NavMarkup(unittest.TestCase):
    def test_unknown_tag(self):
        m = empty_map()
        m.new_entity('func_nav_markup', [0, 0, 0], {'targetname': 'ok', 'navProperty_NavGen': 'WALKABLESEED', 'navProperty_NavAttributes': 'AVOID'})
        m.new_entity('func_nav_markup', [0, 0, 0], {'targetname': 'bad', 'navProperty_NavGen': 'NONAV JUMP', 'navProperty_NavAttributes': 'CROUCH'})
        c = codes(m)['nav_markup_unknown_tag']
        self.assertEqual(len(c), 2)
        self.assertTrue(all('bad' in t for t in c)); self.assertIn('JUMP', c[0]); self.assertIn('CROUCH', c[1])
        self.assertNotIn('nav_seed_missing', codes(m))                     # the WALKABLESEED one counts as a seed


@unittest.skipUnless(__import__('fgdcat').fgd_paths(), 'CS2 not installed (reads its FGDs)')
class FgdLists(unittest.TestCase):
    def test_constants_match_installed_fgd(self):
        import fgdcat
        sites, default, gen, attr = mapsanity.fgd_lists(fgdcat.load())
        self.assertEqual(sites, mapsanity.BOMB_SITES); self.assertEqual(default, mapsanity.BOMB_SITE_DEFAULT)
        self.assertEqual(set(gen), set(mapsanity.NAV_GEN_TAGS)); self.assertEqual(set(attr), set(mapsanity.NAV_ATTR_TAGS))
        self.assertIn(mapsanity.PLACE_KEY, fgdcat.load().keys('env_cs_place'))


def fake_bsp(path, n_props, compress=False):
    """a VBSP 21 header with only a game lump (lump 35) holding a 'dprp' lump: 1 model name, 1 sprite, n_props props (52 bytes each)"""
    import struct
    dprp = struct.pack('<i', 1) + b'models/x.mdl'.ljust(128, b'\0') + struct.pack('<i', 1) + b'\0' * 32 + struct.pack('<i', n_props) + b'\0' * 52 * n_props
    packed = dprp
    if compress:
        import lzma
        filt = [{'id': lzma.FILTER_LZMA1, 'dict_size': 1 << 16, 'lc': 3, 'lp': 0, 'pb': 2}]
        body = lzma.compress(dprp, format=lzma.FORMAT_RAW, filters=filt)
        props = bytes([(2 * 5 + 0) * 9 + 3]) + struct.pack('<I', 1 << 16)
        packed = b'LZMA' + struct.pack('<II', len(dprp), len(body)) + props + body
    head = 8 + 16 * 64 + 4
    gl_off = head; gl = struct.pack('<i', 2) + b'\0' * 32                  # entry + the dummy end entry
    data_off = gl_off + len(gl)
    gl = struct.pack('<i', 2) + struct.pack('<iHHii', 0x64707270, 1 if compress else 0, 4, data_off, len(dprp)) + struct.pack('<iHHii', 0, 0, 0, data_off + len(packed), 0)
    lumps = [(0, 0, 0, 0)] * 64; lumps[35] = (gl_off, len(gl), 0, 0)
    with open(path, 'wb') as f:
        f.write(b'VBSP' + struct.pack('<i', 21) + b''.join(struct.pack('<iiii', *l) for l in lumps) + struct.pack('<i', 1) + gl + packed)


class DetailProps(unittest.TestCase):
    def test_counts(self):
        import tempfile
        d = tempfile.mkdtemp()
        try:
            for n, comp in ((0, False), (3, False), (5, True)):
                p = os.path.join(d, 'm%d.bsp' % n); fake_bsp(p, n, comp)
                self.assertEqual(mapsanity.detail_prop_count(p), n)
        finally: shutil.rmtree(d, ignore_errors=True)


if __name__ == '__main__':
    unittest.main()
