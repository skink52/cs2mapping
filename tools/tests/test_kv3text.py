"""tools/kv3text.py: blobs (#[ hex ]), flagged strings/objects/arrays, 0x ints, and the property that the KV3 text
create/s2/kv3bin.py writes from compiled files reads back to the same value: loads(to_kv3_text(v)) == v, on synthetic values
(seeded random trees plus hand-picked cases). No game file is read. AI-generated.

  python -m unittest discover -s tools/tests -p "test_kv3text.py" -v
"""
import os, random, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s2fixtures as F   # noqa: F401  (puts create/s2 and tools on sys.path)
import kv3bin, kv3text as T
from kv3text import Flagged


def _rand_value(r, depth=0):
    kinds = ['int', 'float', 'str', 'bool', 'null', 'bytes'] + (['dict', 'list'] if depth < 4 else [])
    k = r.choice(kinds)
    if k == 'int': return r.choice([0, 1, -1, r.randint(-2 ** 40, 2 ** 40)])
    if k == 'float': return r.randint(-10 ** 6, 10 ** 6) / 64.0          # exact in kv3bin's 6-decimal text
    if k == 'str': return ''.join(r.choice('abc XYZ_/.:"\\\u00e9') for _ in range(r.randint(0, 12)))
    if k == 'bool': return r.random() < 0.5
    if k == 'null': return None
    if k == 'bytes': return bytes(r.randrange(256) for _ in range(r.choice([0, 1, 31, 32, 33, 70])))
    if k == 'list': return [_rand_value(r, depth + 1) for _ in range(r.randint(0, 20))]
    return {r.choice(['m_name', 'a', 'key two', 'x.y', '_q', 'n%d' % i]) + str(i): _rand_value(r, depth + 1) for i in range(r.randint(0, 6))}


class Property(unittest.TestCase):
    def test_kv3bin_text_reads_back(self):
        r = random.Random(20261220)
        for i in range(300):
            v = {'root': _rand_value(r)}
            with self.subTest(i=i):
                self.assertEqual(T.loads(kv3bin.to_kv3_text(v)).root, v)

    def test_own_dumps_reads_back(self):
        r = random.Random(7)
        for i in range(200):
            v = {'root': _rand_value(r)}
            with self.subTest(i=i):
                self.assertEqual(T.loads(T.dumps(v)).root, v)


class Syntax(unittest.TestCase):
    def test_blob(self):
        self.assertEqual(T.loads('{ b = #[ 00 01 fF\n 10 ] }').root, {'b': b'\x00\x01\xff\x10'})
        self.assertEqual(T.loads('{ b = #[] }').root, {'b': b''})
        with self.assertRaises(ValueError):
            T.loads('{ b = #[ 0g ] }')
        with self.assertRaises(ValueError):
            T.loads('{ b = #[ 00 ')

    def test_blob_dump_is_32_a_line(self):
        out = T.dumps({'b': bytes(range(70))})
        lines = [l for l in out.splitlines() if l.strip() and all(len(p) == 2 for p in l.split())]
        self.assertEqual([len(l.split()) for l in lines], [32, 32, 6])
        self.assertEqual(T.loads(out).root, {'b': bytes(range(70))})

    def test_flags(self):
        root = T.loads('{ m = resource_name:"a.vmdl" s = subclass:\n\t{ k = 1 } l = panorama:[ 1, 2 ] b = resource:#[ 01 ] w = x: }').root
        self.assertEqual(root['m'], Flagged('resource_name', 'a.vmdl'))
        self.assertEqual(root['s'], Flagged('subclass', {'k': 1}))
        self.assertEqual(root['l'], Flagged('panorama', [1, 2]))
        self.assertEqual(root['b'], Flagged('resource', b'\x01'))
        self.assertEqual(root['w'], 'x:')                 # a bare word ending in ':' with no value after it stays a word
        self.assertEqual(T.loads(T.dumps(root)).root, root)

    def test_kv3bin_flagged_text(self):
        v = kv3bin.decode_kv3(F.W.dumps_kv3(F.flagged_value()), keep_flags=True)[1]
        root = T.loads(kv3bin.to_kv3_text(v)).root
        self.assertEqual(root, {'model': Flagged('resource_name', 'models/a.vmdl'), 'snd': Flagged('soundevent', 'weapons.shot'),
                                'sub': Flagged('subclass', {'k': 1})})

    def test_hex_int(self):
        self.assertEqual(T.loads('{ a = 0x1F b = -0x10 c = 0X0 }').root, {'a': 31, 'b': -16, 'c': 0})


if __name__ == '__main__':
    unittest.main()
