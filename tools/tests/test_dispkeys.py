"""hammer_resave.disp_keys (stage A): the dispinfo subkeys BSPSource leaves out (19 Dec 2026). A hand-written VMF fragment, no map content.

  python -m unittest discover -s tools/tests -p "test_dispkeys.py" -v
"""
import os, sys, unittest
TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)
import hammer_resave as H, vmf


def dispinfo(power, extra=''):
    n = (1 << power) + 1
    rows = lambda v: ''.join('\t\t\t\t\t"row%d" "%s"\n' % (i, ' '.join([v] * n)) for i in range(n))
    return ('\t\t\t\tdispinfo\n\t\t\t\t{\n\t\t\t\t\t"power" "%d"\n\t\t\t\t\t"startposition" "[0 0 0]"\n\t\t\t\t\t"flags" "0"\n'
            '\t\t\t\t\t"elevation" "0"\n\t\t\t\t\t"subdiv" "0"\n\t\t\t\t\tnormals\n\t\t\t\t\t{\n%s\t\t\t\t\t}\n'
            '\t\t\t\t\tdistances\n\t\t\t\t\t{\n%s\t\t\t\t\t}\n%s'
            '\t\t\t\t\talphas\n\t\t\t\t\t{\n%s\t\t\t\t\t}\n\t\t\t\t\ttriangle_tags\n\t\t\t\t\t{\n\t\t\t\t\t}\n'
            '\t\t\t\t\tallowed_verts\n\t\t\t\t\t{\n\t\t\t\t\t\t"10" "-1 -1 -1 -1 -1 -1 -1 -1 -1 -1"\n\t\t\t\t\t}\n\t\t\t\t}\n') % (
        power, rows('0 0 1'), rows('0'), extra, rows('255'))


def solid(sid, disp):
    return ('\tsolid\n\t{\n\t\t"id" "%d"\n\t\tside\n\t\t{\n\t\t\t"id" "%d"\n\t\t\t"plane" "(0 0 0) (0 64 0) (64 64 0)"\n'
            '\t\t\t"material" "DEV/DEV_MEASUREGENERIC01"\n%s\t\t}\n\t}\n') % (sid, sid * 10, disp)


KEEP = ('\t\t\t\t\toffsets\n\t\t\t\t\t{\n' + ''.join('\t\t\t\t\t\t"row%d" "%s"\n' % (i, ' '.join(['1 2 3'] * 5)) for i in range(5)) +
        '\t\t\t\t\t}\n')
TEXT = ('versioninfo\n{\n\t"editorversion" "400"\n}\nworld\n{\n\t"id" "1"\n\t"classname" "worldspawn"\n' +
        solid(2, dispinfo(2)) + solid(3, dispinfo(3)) + solid(4, dispinfo(4)) + solid(5, dispinfo(2, KEEP)) + '}\n' +
        'entity\n{\n\t"id" "9"\n\t"classname" "func_detail"\n' + solid(6, dispinfo(3)) + '}\n')


def disps(root):
    out = []; stack = list(root.ch)
    while stack:
        n = stack.pop(0)
        if n.name == 'dispinfo': out.append(n)
        else: stack = n.ch + stack
    return out


def block(d, name): return next((c for c in d.ch if c.name == name), None)


class DispKeys(unittest.TestCase):
    def setUp(s):
        s.notes = []
        s.out = H.resave(TEXT, s.notes)
        s.d = disps(vmf.parse(s.out))

    def test_shapes_and_values(s):
        s.assertEqual(len(s.d), 5)
        for d, power in zip(s.d[:3] + s.d[4:], (2, 3, 4, 3)):
            n = (1 << power) + 1
            for name, triple in (('offsets', '0 0 0'), ('offset_normals', '0 0 1')):
                b = block(d, name)
                s.assertIsNotNone(b, '%s missing at power %d' % (name, power))
                s.assertEqual([k for k, _ in b.kv], ['row%d' % i for i in range(n)])
                for _, v in b.kv: s.assertEqual(v, ' '.join([triple] * n))
            tags = block(d, 'triangle_tags')
            s.assertEqual(len(tags.kv), 1 << power)
            for _, v in tags.kv: s.assertEqual(v.split(), ['9'] * (2 << power))

    def test_inserted_before_distances(s):
        for d in s.d:
            names = [c.name for c in d.ch]
            s.assertLess(names.index('offset_normals'), names.index('distances'))
            s.assertEqual(names[0], 'normals')
            s.assertEqual(names[-3:], ['alphas', 'triangle_tags', 'allowed_verts'])

    def test_existing_block_untouched(s):
        d = s.d[3]   # power 2 with its own offsets
        offs = [c for c in d.ch if c.name == 'offsets']
        s.assertEqual(len(offs), 1)
        for _, v in offs[0].kv: s.assertEqual(v, ' '.join(['1 2 3'] * 5))
        s.assertIsNotNone(block(d, 'offset_normals'))   # only the missing one added
        s.assertEqual(block(d, 'allowed_verts').kv, [('10', '-1 -1 -1 -1 -1 -1 -1 -1 -1 -1')])

    def test_filled_tags_untouched(s):
        t = TEXT.replace('triangle_tags\n\t\t\t\t\t{\n\t\t\t\t\t}', 'triangle_tags\n\t\t\t\t\t{\n\t\t\t\t\t\t"row0" "1 1"\n\t\t\t\t\t}', 1)
        d = disps(vmf.parse(H.resave(t, [])))
        s.assertEqual(block(d[0], 'triangle_tags').kv, [('row0', '1 1')])

    def test_note_and_idempotent(s):
        s.assertTrue(any(n.startswith('dispkeys: 5 displacements') and '5 empty triangle_tags' in n for n in s.notes), s.notes)
        again = []
        s.assertEqual(H.resave(s.out, again), s.out)
        s.assertFalse([n for n in again if n.startswith('dispkeys')])

    def test_bad_power_left_alone(s):
        root = vmf.parse(dispinfo(2).replace('"power" "2"', '"power" "x"'))
        notes = []
        s.assertEqual(H.disp_keys(root, notes), (0, 0))
        s.assertIsNone(block(root.ch[0], 'offsets'))
        s.assertTrue(any('no usable power' in n for n in notes))


if __name__ == '__main__':
    unittest.main()
