"""create/s2/kv3bin.py on synthetic fixtures (s2fixtures.py, built with kv3write at test time): blocks, RERL, VPK iteration,
the zstd backend chain, damaged input, KV3 text output, and the old projects/cs21.6/tools import path. zstd cases skip when this
machine has no zstd backend (Python 3.14+, libzstd or Node 22.15+). AI-generated.

  python -m unittest discover -s tools/tests -p "test_kv3bin.py" -v
"""
import importlib.util, os, struct, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s2fixtures as F
import kv3bin, kv3write as W
import vpkdir


def _zstd_backend():
    try:
        return kv3bin.zstd_decompress(W.zstd_compress(b'kv3' * 50), 150) == b'kv3' * 50
    except Exception:   # no backend: the zstd tests skip
        return False


ZSTD = _zstd_backend()


class Blocks(unittest.TestCase):
    def test_read_block_and_rerl(self):
        f = F.vmat_c(5, 1)
        self.assertEqual(sorted(kv3bin.read_resource(f)['blocks']), ['DATA', 'RERL'])
        self.assertIsNone(kv3bin.read_block(f, 'NOPE'))
        self.assertEqual(kv3bin.rerl(f), [(0x1122334455667788, 'materials/test/water_normal.vtex')])
        self.assertEqual(kv3bin.decode_resource(f)['m_shaderName'], 'csgo_water_fancy.vfx')

    def test_rerl_several_and_none(self):
        refs = [(1, 'a.vtex'), (2, 'materials/b/c.vmat'), (2 ** 64 - 1, 'x')]
        f = W.resource({'RERL': W.rerl_block(refs), 'DATA': W.dumps_kv3({})})
        self.assertEqual(kv3bin.rerl(f), refs)
        self.assertEqual(kv3bin.rerl(W.resource({'DATA': W.dumps_kv3({})})), [])

    def test_not_a_resource(self):
        with self.assertRaises(ValueError):
            kv3bin.read_resource(b'\0' * 32)

    def test_damaged_kv3(self):
        raw = bytearray(W.dumps_kv3({'a': 'b'}, version=4))
        with self.assertRaises(ValueError):
            kv3bin.decode_kv3(b'XXXX' + bytes(raw[4:]))
        struct.pack_into('<I', raw, len(raw) - 4, 0x12345678)    # the trailer after the types
        with self.assertRaises(ValueError):
            kv3bin.decode_kv3(bytes(raw))

    def test_text_output(self):
        txt = kv3bin.to_kv3_text(kv3bin.decode_kv3(W.dumps_kv3(F.flagged_value()), keep_flags=True)[1])
        self.assertTrue(txt.startswith('<!-- kv3 encoding:text'))
        self.assertIn('resource_name:"models/a.vmdl"', txt)
        self.assertIn('subclass:', txt)


class Vpk(unittest.TestCase):
    def test_iter_vpk(self):
        files = {'materials/a.vmat_c': F.vmat_c(4, 0), 'materials/b.vmat_c': F.vmat_c(5, 1), 'scripts/x.txt': b'hi'}
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'pak01_dir.vpk')
            with open(p, 'wb') as h:
                h.write(F.vpk_dir(files))
            got = list(vpkdir.iter_vpk(p, 'vmat_c'))
            self.assertEqual([n for n, _ in got], ['materials/a.vmat_c', 'materials/b.vmat_c'])
            self.assertEqual(got[1][1], files['materials/b.vmat_c'])
            self.assertEqual(len(list(vpkdir.iter_vpk(p, '.vmat_c', limit=1))), 1)
            self.assertEqual(kv3bin.main(['kv3bin', '--vpk', p, 'vmat_c']), 0)


class Zstd(unittest.TestCase):
    def test_no_backend_is_one_clear_error(self):
        saved = kv3bin._zstd_backends
        kv3bin._zstd_backends = lambda: []
        try:
            with self.assertRaisesRegex(RuntimeError, 'Python 3.14'):
                kv3bin.zstd_decompress(b'\x28\xb5\x2f\xfd', 4)
        finally:
            kv3bin._zstd_backends = saved

    @unittest.skipUnless(ZSTD, 'no zstd backend (Python 3.14+, libzstd or Node 22.15+)')
    def test_zstd_kv3(self):
        v, expect = F.every_node_type()
        for version in (4, 5):
            with self.subTest(version=version):
                self.assertEqual(kv3bin.decode_kv3(W.dumps_kv3(v, version=version, comp=2))[1], expect)

    @unittest.skipUnless(ZSTD, 'no zstd backend (Python 3.14+, libzstd or Node 22.15+)')
    def test_wrong_size_is_an_error(self):
        with self.assertRaises(ValueError):
            kv3bin.zstd_decompress(W.zstd_compress(b'abcd'), 5)


class OldPath(unittest.TestCase):
    def test_cs16_shim_loads_this_module(self):
        shim = os.path.join(F.REPO, 'projects', 'cs21.6', 'tools', 'kv3bin.py')
        spec = importlib.util.spec_from_file_location('kv3bin_shim_test', shim)
        m = importlib.util.module_from_spec(spec)
        sys.modules['kv3bin_shim_test'] = m
        try:
            spec.loader.exec_module(m)
            got = sys.modules['kv3bin_shim_test']
            self.assertTrue(hasattr(got, 'rerl') and hasattr(got, '_flagged'))
            self.assertTrue(os.path.samefile(got.__file__, os.path.join(F.S2, 'kv3bin.py')))
        finally:
            sys.modules.pop('kv3bin_shim_test', None)


if __name__ == '__main__':
    unittest.main()
