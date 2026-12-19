"""propshadows.py: prop_static No Shadows (VMF 1) back where the importer wrote 2 (19 Dec 2026). Temp vmaps from tools/box_template.vmap
plus a synthetic VMF; no map content, no CS2.

  python -m unittest discover -s tools/tests -p "test_propshadows.py" -v
"""
import io, os, contextlib, shutil, sys, tempfile, types, unittest
TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)
import vmapedit as V, propshadows as P

TEMPLATE = os.path.join(TOOLS, 'box_template.vmap')
# (hammer id, model, origin, VMF disableshadows or None for no key, vmap value)
PROPS = [
    (10, 'models/props/crate.mdl', (0, 0, 0), '1', '2'),          # fixed
    (11, 'models/props/crate.mdl', (100, 0, 0.4), '1', '2'),      # fixed (the vmap copy is 0.6 u higher: within 1 u)
    (12, 'models/props/barrel.mdl', (0, 200, 0), None, '2'),      # no key: vmap left alone, reported
    (13, 'models/props/barrel.mdl', (0, 300, 0), '0', '0'),       # agree
    (14, 'models/props/lamp.mdl', (50, 50, 50), '1', '3'),        # other mismatch: reported only
    (15, 'models/props/stack.mdl', (500, 500, 0), '1', '2'),      # ambiguous spot, VMF 1 / 0, left alone
    (16, 'models/props/stack.mdl', (500, 500, 0.5), '0', '2'),
    (17, 'models/props/twin.mdl', (-500, 0, 0), '1', '2'),        # ambiguous spot but all 1 / 2: fixed
    (18, 'models/props/twin.mdl', (-500, 0, 0), '1', '2'),
]
VMF_ONLY = (19, 'models/props/gone.mdl', (9, 9, 9), '1')          # no vmap match


def make_vmf(path):
    out = ['world\n{\n\t"id" "1"\n\t"classname" "worldspawn"\n}\n']
    for hid, model, o, v, _ in PROPS + [VMF_ONLY + (None,)]:
        kv = [('id', str(hid)), ('classname', 'prop_static'), ('model', model), ('origin', '%g %g %g' % o)]
        if v is not None: kv.append(('disableshadows', v))
        out.append('entity\n{\n' + ''.join('\t"%s" "%s"\n' % x for x in kv) + '}\n')
    with open(path, 'w', encoding='utf-8') as f: f.write(''.join(out))


def make_vmap(path):
    m = V.Map(TEMPLATE)
    for hid, model, o, _, vv in PROPS:
        if hid == 11: o = (o[0], o[1], o[2] + 0.6)
        m.new_entity('prop_static', o, {'model': model.replace('.mdl', '.vmdl').upper() if hid == 10 else model.replace('.mdl', '.vmdl'),
                                        'disableshadows': vv, 'solid': '6'})
    m.new_entity('prop_static', (1000, 1000, 0), {'model': 'models/props/new.vmdl', 'disableshadows': '2'})   # vmap only
    m.save(path)


def raw(path):
    with open(path, 'rb') as f: return f.read()


def values(path):
    m = V.Map(path)
    return sorted((P.model_key(m.P(e, 'model')), tuple(round(x, 1) for x in m.origin(e)), m.P(e, 'disableshadows')) for e in m.by_class('prop_static'))


class PropShadows(unittest.TestCase):
    def setUp(s):
        s.d = tempfile.mkdtemp(prefix='propshadows_')
        s.vmap = os.path.join(s.d, 'x.vmap'); s.vmf = os.path.join(s.d, 'x.vmf')
        make_vmap(s.vmap); make_vmf(s.vmf)

    def tearDown(s): shutil.rmtree(s.d, ignore_errors=True)

    def run_pass(s):
        m = V.Map(s.vmap); c = types.SimpleNamespace(log=[], todo=[])
        return m, c, P.run(m, c, s.vmf)

    def test_restores_only_vmf_no_shadows(s):
        m, c, st = s.run_pass()
        got = {(P.model_key(m.P(e, 'model')), tuple(round(x, 1) for x in m.origin(e))): m.P(e, 'disableshadows') for e in m.by_class('prop_static')}
        s.assertEqual(got[('models/props/crate', (0, 0, 0))], '1')               # case + .vmdl ignored
        s.assertEqual(got[('models/props/crate', (100, 0, 1.0))], '1')
        s.assertEqual(got[('models/props/barrel', (0, 200, 0))], '2')            # VMF no key: untouched
        s.assertEqual(got[('models/props/lamp', (50, 50, 50))], '3')             # mismatch reported, not changed
        s.assertEqual(sorted(v for k, v in got.items() if k[0] == 'models/props/stack'), ['2', '2'])
        s.assertEqual(sorted(v for k, v in got.items() if k[0] == 'models/props/twin'), ['1'])   # dict: one key for the two twins
        s.assertEqual([m.P(e, 'disableshadows') for e in m.by_class('prop_static') if 'twin' in m.P(e, 'model')], ['1', '1'])
        s.assertEqual(got[('models/props/new', (1000, 1000, 0))], '2')
        s.assertEqual(st['fixed'], 4); s.assertEqual(st['unmatched'], 1); s.assertEqual(st['vmap_only'], 1); s.assertEqual(st['ambiguous'], 2)
        s.assertEqual(st['same'], 1)
        todo = '\n'.join(c.todo)
        s.assertIn('ambiguous, left alone', todo); s.assertIn('stack', todo)
        s.assertIn('VMF 0 (Enabled), vmap other', todo); s.assertIn('id 12', todo)
        s.assertIn('other mismatch', todo); s.assertIn('Only Baked', todo)
        s.assertIn('no vmap prop', todo); s.assertIn('id 19', todo)
        s.assertTrue(c.log[0].startswith('propshadows: 4 prop_static'))

    def test_second_run_changes_nothing(s):
        m, c, st = s.run_pass(); m.save(s.vmap)
        m2, c2, st2 = s.run_pass()
        s.assertEqual(st2['fixed'], 0)
        s.assertEqual(m2.dumps(), V.Map(s.vmap).dumps())

    def test_tolerance(s):
        m = V.Map(s.vmap); c = types.SimpleNamespace(log=[], todo=[])
        st = P.run(m, c, s.vmf, tol=0.1)
        s.assertEqual(st['fixed'], 4)          # the crate 0.6 u off no longer matches; the two stack props now match one each
        s.assertEqual(st['unmatched'], 2)

    def test_cli_dry_run_writes_nothing(s):
        before = raw(s.vmap); store = os.path.join(s.d, 'store')
        with contextlib.redirect_stdout(io.StringIO()) as out:
            s.assertEqual(P.main([s.vmap, '--vmf', s.vmf, '--dry-run', '--store', store]), 0)
        s.assertIn('dry run, nothing written', out.getvalue())
        s.assertEqual(raw(s.vmap), before)
        s.assertFalse(os.path.exists(store))

    def test_cli_backs_up_then_writes(s):
        before = raw(s.vmap); store = os.path.join(s.d, 'store')
        with contextlib.redirect_stdout(io.StringIO()):
            s.assertEqual(P.main([s.vmap, '--vmf', s.vmf, '--store', store]), 0)
        import mapbackup
        st = mapbackup.Store(store); ents = st.entries(s.vmap)
        s.assertEqual(len(ents), 1); s.assertEqual(ents[0]['kind'], 'before-propshadows')
        s.assertEqual(st.read(ents[0]), before)
        s.assertEqual(sum(1 for *_, v in values(s.vmap) if v == '1'), 4)

    def test_cli_missing_vmf(s):
        with contextlib.redirect_stdout(io.StringIO()):
            s.assertEqual(P.main([s.vmap, '--vmf', os.path.join(s.d, 'nope.vmf'), '--dry-run']), 2)

    def test_stage_d_pass(s):
        import stage_d
        root = os.path.join(s.d, 'root'); addon = 'x_test'
        os.makedirs(os.path.join(root, 'content', addon, 'maps')); os.makedirs(os.path.join(root, 'source1', 'maps'))
        shutil.copy(s.vmap, os.path.join(root, 'content', addon, 'maps', addon + '.vmap'))
        shutil.copy(s.vmf, os.path.join(root, 'source1', 'maps', addon + '.vmf'))
        c = stage_d.run(addon, root, ['propshadows'])
        s.assertTrue(any(l.startswith('propshadows: 4') for l in c.log), c.log)
        m = V.Map(data=c.files['maps/%s.vmap' % addon])
        s.assertEqual(sum(1 for e in m.by_class('prop_static') if m.P(e, 'disableshadows') == '1'), 4)
        # the addon's map itself is not written: stage passes write to <root>/out
        s.assertEqual(raw(os.path.join(root, 'content', addon, 'maps', addon + '.vmap')), raw(s.vmap))


if __name__ == '__main__':
    unittest.main()
