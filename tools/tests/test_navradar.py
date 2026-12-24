"""C3 navradar.py: a tiny synthetic nav (two floors joined by a connection, a ladder, an island) written in the test for
nav versions 30, 33, 35 and 36, parsed, rendered, and framed like radar.py; the tail after the ladders (generation parameters,
KV3 blocks) read to the last byte, and a cut tail refused. No game files, except one test that reads de_dust2's nav from a CS2
install when there is one (skipped otherwise).

  python -m unittest discover -s tools/tests -p "test_navradar.py" -v
"""
import os, shutil, struct, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
import navradar as N

def _dust2():
    root = os.environ.get('CS2_ROOT') or r'C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive'
    return os.path.join(root, 'game', 'csgo', 'maps', 'de_dust2.vpk')        # opened directly, never searched for
DUST2 = _dust2()

SQUARES = [  # (id, corners): a low floor, a high floor next to it (joined), and a far-off island
    (1, [(0, 0, 0), (512, 0, 0), (512, 512, 0), (0, 512, 0)]),
    (2, [(512, 0, 128), (1024, 0, 128), (1024, 512, 128), (512, 512, 128)]),
    (3, [(3000, 3000, 0), (3064, 3000, 0), (3064, 3064, 0), (3000, 3064, 0)]),
]
CONN = {1: {1: [(2, 3)]}, 2: {3: [(1, 1)]}}          # area -> edge -> [(other area, other edge)]


def kv3(buf1=b'\0' * 4, buf2=b'\x01\x00\xdd\xee\xff'):
    """A stored (uncompressed) binary KV3 v5 block shaped like the navs on the PC: 120-byte header + two buffers."""
    h = b'\x053VK' + b'\x11' * 16 + struct.pack('<IHH4I2H4I2I4I4I4I', 0, 0, 0, 0, 1, 0, 1, 0, 0, len(buf1) + len(buf2),
                                                len(buf1) + len(buf2), 0, 0, 0, 0, len(buf1), 0, len(buf2), 0, 0, 0, 0, 0, 0, 0, 0, 0)
    assert len(h) == 120
    return h + buf1 + buf2


def tail(ver=36, sub=1, gen=13):
    """what follows the ladders: no transformed bounds, generation params (one hull, the stock player hull), KV3 blocks"""
    b = bytearray(struct.pack('<i', 0))
    b += struct.pack('<iIfffiiffifi', gen, 1, 128, 1.5, 2.0, 8, 20, 120, 2.0, 1200, 45.0, 4)
    if gen >= 7: b += struct.pack('<f', -1)
    if gen >= 12: b += b'player\0' + b'\0'
    b += struct.pack('<i', 1 if gen >= 12 else 7)                   # hull count: stored always, read as 3 before gen 12
    for _ in range(1 if gen >= 12 else 3):
        if gen >= 9: b += b'\x01'
        b += struct.pack('<ff', 16, 71)
        if gen >= 8: b += b'\x01' + struct.pack('<f', 35.5)
        if gen >= 13: b += b'\x00' + struct.pack('<f', 17.5)
        b += struct.pack('<fifff', 16, 50, 157, 64, 68)
        if gen >= 11: b += struct.pack('<i', 0)
    if gen >= 10: b += b'\x00'
    return bytes(b)


def build(ver, full=False, gen=13):
    b = bytearray(struct.pack('<IIIB', N.MAGIC, ver, 1, 1))
    b += struct.pack('<H', 1) + struct.pack('<H', 5) + b'Yard\0' + b'\0'
    def align(): b.extend(b'\0' * (-len(b) % 8))
    if ver >= 36: align(); b += kv3()
    if ver >= 31:
        corners = [c for _, cs in SQUARES for c in cs]
        b += struct.pack('<I', len(corners)) + b''.join(struct.pack('<3f', *c) for c in corners)
        b += struct.pack('<I', len(SQUARES))
        for i, (_, cs) in enumerate(SQUARES):
            b += struct.pack('<B', 4) + struct.pack('<4I', *range(4 * i, 4 * i + 4))
            if ver >= 35: b += struct.pack('<I', N.NO_MOVABLE)
        if ver >= 32: b += struct.pack('<I', 0)              # no corner gravity
    if ver >= 35: b += struct.pack('<I', 1) + b'mover\0' + b'\0' * 48
    if ver >= 36: align(); b += kv3()
    b += struct.pack('<I', len(SQUARES))
    for i, (aid, cs) in enumerate(SQUARES):
        b += struct.pack('<IqB', aid, 0, 0)
        b += struct.pack('<I', i) if ver >= 31 else struct.pack('<I', 4) + b''.join(struct.pack('<3f', *c) for c in cs)
        b += struct.pack('<f', 0)
        for e in range(4):
            cs_ = CONN.get(aid, {}).get(e, [])
            b += struct.pack('<I', len(cs_)) + b''.join(struct.pack('<II', *c) for c in cs_)
        b += struct.pack('<B', 1) + struct.pack('<I3fB', 7, 10, 10, 0, 1) if aid == 1 else struct.pack('<B', 0)
        b += struct.pack('<I', 0)                            # encounter paths
        b += struct.pack('<I', 1 if aid == 1 else 0) + (struct.pack('<I', 1) if aid == 1 else b'')
        b += struct.pack('<I', 0)
    b += struct.pack('<I', 1)                                # one ladder from area 1 up to area 2
    b += struct.pack('<If3f3ffI', 1, 32, 500, 256, 128, 500, 256, 0, 128, 2) + struct.pack('<5I', 2, 0, 0, 0, 1)
    if ver >= 33: b += struct.pack('<2I', 0, 0)
    if not full:
        b += struct.pack('<i', 0)                            # transformed bounds (not read)
        return bytes(b)
    b += tail(ver, gen=gen)
    if ver >= 36: align(); b += kv3()                        # extra hull params
    align(); b += kv3()                                      # custom data (sub-version 1)
    return bytes(b)


class Parse(unittest.TestCase):
    def test_versions(self):
        for ver in (30, 31, 33, 35, 36):
            with self.subTest(ver=ver):
                n = N.read_nav(build(ver))
                self.assertEqual(n['version'], ver)
                self.assertEqual(n['places'], ['Yard'])
                self.assertEqual([a['id'] for a in n['areas']], [1, 2, 3])
                np.testing.assert_allclose(n['areas'][1]['corners'][0], (512, 0, 128))
                self.assertEqual(n['areas'][0]['connections'][1], [(2, 3)])
                self.assertEqual(n['areas'][0]['ladders_above'], [1])
                L = n['ladders'][0]
                self.assertEqual((L['id'], L['width'], L['top'], L['areas'][0]), (1, 32, (500, 256, 128), 2))
                self.assertEqual(n['end'], len(build(ver)) - 4)

    def test_rejects(self):
        with self.assertRaises(N.NavError): N.read_nav(b'\0' * 32)
        bad = bytearray(build(36)); bad[4] = 29
        with self.assertRaises(N.NavError): N.read_nav(bytes(bad))
        bad = bytearray(build(36)); i = bad.index(b'\x053VK'); bad[i] = 4
        with self.assertRaises(N.NavError): N.read_nav(bytes(bad))

    def test_tail_to_eof(self):
        for ver in (35, 36):
            with self.subTest(ver=ver):
                d = build(ver, full=True)
                n = N.read_nav(d, full=True)
                self.assertEqual(n['end'], len(d))
                g = n['gen']
                self.assertEqual((g['nav_gen_version'], g['hull_preset'], len(g['hulls'])), (13, 'player', 1))
                h = g['hulls'][0]
                self.assertEqual((h['radius'], h['height'], h['short_height'], h['max_climb'], h['max_slope']), (16, 71, 35.5, 16, 50))
                self.assertEqual((h['max_jump_down'], h['max_jump_across'], h['max_jump_up']), (157, 64, 68))
                self.assertEqual(n['extra_kv3'] is not None, ver >= 36); self.assertIsNotNone(n['custom_kv3'])
                self.assertEqual(n['areas'][0]['hiding'], 1)

    def test_tail_old_gen(self):
        """NavGenVersion < 12: the hull count is stored but ignored, 3 hulls follow (ValveResourceFormat NavMeshGenerationParams.cs)"""
        d = build(36, full=True, gen=11)
        n = N.read_nav(d, full=True)
        self.assertEqual(n['end'], len(d)); self.assertEqual(len(n['gen']['hulls']), 3)
        self.assertNotIn('hull_preset', n['gen'])

    def test_tail_cut_or_long(self):
        d = build(36, full=True)
        for bad in (d[:-3], d[:len(build(36)) + 20], d + b'\0' * 8):
            with self.assertRaises(N.NavError): N.read_nav(bad, full=True)
        self.assertEqual(len(N.read_nav(d[:-3])['areas']), 3)                 # the area read alone still works

    def test_custom_data_never_raises(self):
        d = build(36, full=True); n = N.read_nav(d, full=True)
        cd, why = N.custom_data(d, n)                                          # a dummy block: refused, with a reason
        self.assertIsNone(cd); self.assertTrue(why)

    @unittest.skipUnless(os.path.exists(DUST2), 'needs a CS2 install (maps/de_dust2.vpk)')
    def test_dust2_to_eof(self):
        name, d = N.load(DUST2)
        n = N.read_nav(d, full=True)
        self.assertEqual(n['end'], len(d)); self.assertGreater(len(n['areas']), 1000)
        self.assertGreater(n['gen']['hulls'][0]['radius'], 0)

    def test_islands(self):
        g = N.islands(N.read_nav(build(36))['areas'])
        self.assertEqual(sorted(map(len, g)), [1, 2])

    def test_expand(self):
        Q = N.expand(np.array(SQUARES[0][1], float), 16)
        np.testing.assert_allclose(Q[:, :2].min(0), (-16, -16)); np.testing.assert_allclose(Q[:, :2].max(0), (528, 528))
        Q = N.expand(np.array(SQUARES[0][1][::-1], float), 16)  # either winding grows outwards
        np.testing.assert_allclose(Q[:, :2].min(0), (-16, -16))


class Render(unittest.TestCase):
    def setUp(self): self.tmp = tempfile.mkdtemp()
    def tearDown(self): shutil.rmtree(self.tmp, ignore_errors=True)

    def test_render_and_cli(self):
        nav = N.read_nav(build(36))
        img, (px, py, scale, span), st = N.render(nav, 256, min_island=2)
        self.assertEqual(img.size, (256, 256)); self.assertEqual(st['islands_dropped'], 1); self.assertEqual(st['areas'], 2)
        self.assertAlmostEqual(span, 1024 * 1.06 + 256, delta=12)      # radar.py framing on the two floors
        A = np.asarray(img)
        def at(x, y): return A[int((py - y) / scale), int((x - px) / scale)]
        lo, hi, out = at(256, 256), at(768, 256), at(256, 900)
        self.assertEqual(lo[3], 255); self.assertEqual(hi[3], 255); self.assertEqual(out[3], 0)
        self.assertGreater(int(hi[:3].sum()), int(lo[:3].sum()) + 100)  # the higher floor is lighter
        p = os.path.join(self.tmp, 'm.nav')
        with open(p, 'wb') as f: f.write(build(35))
        png, txt = os.path.join(self.tmp, 'r.png'), os.path.join(self.tmp, 'o.txt')
        self.assertEqual(N.main([p, png, '--overview', txt, '--ct', '0,0', '--min-island', '2']), 0)
        with open(txt) as f: t = f.read()
        for k in ('"m"', '"material"\t"overviews/m_radar"', '"pos_x"', '"scale"', '"CTSpawn_x"'): self.assertIn(k, t)
        from PIL import Image
        with Image.open(png) as im: self.assertEqual(im.size, (1024, 1024))
        self.assertEqual([f for f in os.listdir(self.tmp) if f.endswith('.vtex')], [])
        import radarvtex                                                # named as the game's radar: a lossless .vtex of the same size beside it
        self.assertEqual(N.main([p, os.path.join(self.tmp, 'm_radar_psd.png'), '--size', '2048', '--min-island', '2']), 0)
        with open(os.path.join(self.tmp, 'm_radar_psd.vtex')) as f: v = f.read()
        self.assertEqual(radarvtex.problems(v, 2048), []); self.assertIn('overheadmaps/m_radar_psd.png', v)


if __name__ == '__main__':
    unittest.main()
