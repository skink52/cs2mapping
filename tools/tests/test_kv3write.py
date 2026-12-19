"""create/s2/kv3write.py: binary KV3 v4/v5 written for every node type (incl. 26/27 UINT32_ZERO/ONE, typed arrays, flags, blobs in
LZ4 frames) and read back by create/s2/kv3bin.py and by create/s2/kv3.mjs (Node 22+; skipped without it). zstd cases need
Python 3.14+ or Node 22.15+ and skip otherwise. Fixtures are built at test time (s2fixtures.py). AI-generated.

  python -m unittest discover -s tools/tests -p "test_kv3write.py" -v
"""
import json, os, shutil, subprocess, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s2fixtures as F
import kv3bin, kv3write as W


def _node_major():
    if not shutil.which('node'):
        return 0
    try:
        out = subprocess.run(['node', '--version'], capture_output=True, text=True, timeout=30).stdout
        return int(out.strip().lstrip('v').split('.')[0])
    except (OSError, ValueError, subprocess.SubprocessError):
        return 0


NODE = _node_major()


def _node_zstd():
    """kv3.mjs reads zstd only when node's own zlib has it (22.15+); Python may have zstd when node does not"""
    if not NODE:
        return False
    try:
        r = subprocess.run(['node', '-e', "process.exit(typeof require('zlib').zstdDecompressSync==='function'?0:3)"],
                           capture_output=True, timeout=30)
        return r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


NODE_ZSTD = _node_zstd()


def _zstd_ok():
    try:
        return kv3bin.zstd_decompress(W.zstd_compress(b'abc' * 10), 30) == b'abc' * 10
    except Exception:   # no backend on this machine
        return False


ZSTD = _zstd_ok()
COMPS = [0, 1] + ([2] if ZSTD else [])

JS = r"""
import fs from "node:fs";
import { readKV3 } from %s;
const v = readKV3(fs.readFileSync(0));
process.stdout.write(JSON.stringify(v, (k, x) => (x && x.blob !== undefined && x.data !== undefined
  ? { blob: x.blob, hex: x.data ? Buffer.from(x.data).toString("hex") : null } : x)));
"""


def _jsonable(v):
    """kv3bin's value in the shape kv3.mjs prints it (blobs as {blob, hex}, uint64 past 2^53 as a string)"""
    if isinstance(v, bytes):
        return {'blob': len(v), 'hex': v.hex()}
    if isinstance(v, dict):
        return {k: _jsonable(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_jsonable(x) for x in v]
    if isinstance(v, int) and not isinstance(v, bool) and v > 2 ** 53:
        return str(v)
    return v


class RoundTrip(unittest.TestCase):
    def test_every_node_type(self):
        v, expect = F.every_node_type()
        for version in (4, 5):
            for comp in COMPS:
                with self.subTest(version=version, comp=comp):
                    fmt, got = kv3bin.decode_kv3(W.dumps_kv3(v, version=version, comp=comp))
                    self.assertEqual(fmt, W.GENERIC)
                    self.assertEqual(got, expect)

    def test_uint32_zero_one_are_written_as_26_27(self):
        raw = W.dumps_kv3({'a': W.Typed(26, 0), 'b': W.Typed(27, 1)}, version=4)
        self.assertIn(bytes([9, 26, 27]), raw)         # the type stream: object, UINT32_ZERO, UINT32_ONE
        self.assertEqual(kv3bin.decode_kv3(raw)[1], {'a': 0, 'b': 1})

    def test_flags_survive(self):
        v = F.flagged_value()
        for version in (4, 5):
            got = kv3bin.decode_kv3(W.dumps_kv3(v, version=version, comp=1), keep_flags=True)[1]
            self.assertEqual(got, v)
            self.assertEqual((got['model'].flag, got['snd'].flag, got['sub'].flag), (2, 4, 5))

    def test_kv3text_flagged_is_accepted(self):
        import kv3text
        got = kv3bin.decode_kv3(W.dumps_kv3({'m': kv3text.Flagged('resource_name', 'x.vmdl')}), keep_flags=True)[1]
        self.assertEqual((got['m'], got['m'].flag), ('x.vmdl', 2))

    def test_blob_frames(self):
        big = bytes(range(256)) * 200                  # 51200 bytes: 4 frames of <= 16384
        raw = W.dumps_kv3({'b': big, 'c': b'xy'}, version=4, comp=1)
        self.assertEqual(kv3bin.decode_kv3(raw)[1], {'b': big, 'c': b'xy'})

    def test_resource_container(self):
        data = W.dumps_kv3({'k': 'v'}, version=5, comp=1)
        f = W.resource({'DATA': data}, version=3)
        info = kv3bin.read_resource(f)
        self.assertEqual(info['version'], 3)
        self.assertEqual(kv3bin.read_block(f, 'DATA'), data)
        self.assertEqual(kv3bin.decode_resource(f), {'k': 'v'})

    def test_bad_input(self):
        with self.assertRaises(ValueError):
            W.dumps_kv3({}, version=3)
        with self.assertRaises(TypeError):
            W.dumps_kv3({'x': object()})
        with self.assertRaises(ValueError):
            W.resource({'TOOLONG': b''})


@unittest.skipUnless(NODE >= 22, 'needs Node 22+')
class SameBytesThroughNode(unittest.TestCase):
    def decode_js(self, raw):
        uri = json.dumps(os.path.join(F.S2, 'kv3.mjs').replace('\\', '/'))
        uri = json.dumps('file:///' + json.loads(uri).lstrip('/'))
        r = subprocess.run(['node', '--input-type=module', '-e', JS % uri], input=raw, capture_output=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr.decode('utf-8', 'replace'))
        return json.loads(r.stdout)

    def test_node_reads_what_python_reads(self):
        v, _ = F.every_node_type()
        for version in (4, 5):
            for comp in [c for c in COMPS if c != 2 or NODE_ZSTD]:
                with self.subTest(version=version, comp=comp):
                    raw = W.dumps_kv3(v, version=version, comp=comp)
                    self.assertEqual(self.decode_js(raw), _jsonable(kv3bin.decode_kv3(raw)[1]))


if __name__ == '__main__':
    unittest.main()
