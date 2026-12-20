"""navseed.py: point_nav_walkable seeds under spawn clusters (20 Dec 2026). Synthetic maps built on tools/box_template.vmap; no map
content, no CS2.

  python -m unittest discover -s tools/tests -p "test_navseed.py" -v
"""
import contextlib, io, os, shutil, sys, tempfile, types, unittest
TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vmapedit as V, navseed as N
from test_passes_basic import blank, add_box

T, CT = 'info_player_terrorist', 'info_player_counterterrorist'


def build(path, seeds=(), spawns=None):
    """two floors: a big one at z 0 (x -2048..0) and a raised one at z 128 (x 512..2048); spawns 2 u over them"""
    m = blank()
    add_box(m, (-2048, -1024, -16), (0, 1024, 0))
    add_box(m, (512, -1024, 112), (2048, 1024, 128))
    for cls, o in (spawns if spawns is not None else
                   [(T, (-1500, 0, 2)), (T, (-1450, 64, 2)), (T, (-1400, -64, 2)),        # one T cluster
                    (CT, (1000, 0, 130)), (CT, (1064, 0, 130)), (CT, (1500, 500, 130)),  # two CT clusters
                    (CT, (300, 0, 2))]):                                                  # over the gap: no floor
        m.new_entity(cls, o, {})
    for o in seeds: m.new_entity('point_nav_walkable', o, {'targetname': 'mine'})
    m.save(path)
    return path


def seeds(path):
    m = V.Map(path)
    return sorted((m.name(e), tuple(round(x, 1) for x in m.origin(e))) for e in m.by_class('point_nav_walkable'))


def raw(path):
    with open(path, 'rb') as f: return f.read()


class NavSeed(unittest.TestCase):
    def setUp(s):
        s.d = tempfile.mkdtemp(prefix='navseed_')
        s.vmap = build(os.path.join(s.d, 'x.vmap'))

    def tearDown(s): shutil.rmtree(s.d, ignore_errors=True)

    def test_plan_one_seed_per_cluster_on_the_floor(s):
        r = N.plan(V.Map(s.vmap))
        s.assertEqual(r['spawns'], 7)
        got = [(x['team'], tuple(x['origin']), x['covers']) for x in r['place']]
        # sorted by class: CT before T
        s.assertEqual(got, [('CT', (1000.0, 0.0, 136.0), 2), ('CT', (1500.0, 500.0, 136.0), 1), ('T', (-1500.0, 0.0, 8.0), 3)])
        s.assertEqual(r['covered'], 3); s.assertEqual(r['covered_existing'], 0)
        s.assertEqual(len(r['no_floor']), 1); s.assertIn('300 0 2', r['no_floor'][0])

    def test_report_only_changes_nothing(s):
        m = V.Map(s.vmap); before = m.dumps(); c = types.SimpleNamespace(log=[], todo=[])
        st = N.run(m, c)
        s.assertEqual(st['would_place'], 3); s.assertNotIn('placed', st)
        s.assertEqual(m.dumps(), before)
        s.assertTrue(any('would place 3 point_nav_walkable' in t for t in c.todo), c.todo)
        s.assertTrue(any('no solid floor' in t for t in c.todo), c.todo)

    def test_apply_then_second_run_adds_nothing(s):
        m = V.Map(s.vmap); c = types.SimpleNamespace(log=[], todo=[])
        st = N.run(m, c, apply=True)
        s.assertEqual(st['placed'], 3)
        s.assertEqual(sorted(m.name(e) for e in m.by_class('point_nav_walkable')), ['port_navseed_1', 'port_navseed_2', 'port_navseed_3'])
        m.save(s.vmap)
        m2 = V.Map(s.vmap); c2 = types.SimpleNamespace(log=[], todo=[])
        st2 = N.run(m2, c2, apply=True)
        s.assertEqual(st2['placed'], 0); s.assertEqual(st2['covered_existing'], 6)
        s.assertEqual(m2.dumps(), V.Map(s.vmap).dumps())
        s.assertTrue(any('no seed needed' in l for l in c2.log), c2.log)

    def test_high_spawn_idempotent(s):
        # a spawn 300 u over its floor is farther than 256 u from its own seed: a second run must still add nothing
        p = build(os.path.join(s.d, 'h.vmap'), spawns=[(T, (-1000, 0, 300))])
        m = V.Map(p); c = types.SimpleNamespace(log=[], todo=[])
        s.assertEqual(N.run(m, c, apply=True)['placed'], 1); m.save(p)
        m2 = V.Map(p)
        st = N.run(m2, c, apply=True)
        s.assertEqual(st['placed'], 0); s.assertEqual(st['covered_existing'], 1)
        s.assertEqual(len(m2.by_class('point_nav_walkable')), 1)

    def test_existing_seed_is_kept_and_respected(s):
        p = build(os.path.join(s.d, 'y.vmap'), seeds=[(-1300, 0, 8)])          # within 256 u of the whole T cluster
        m = V.Map(p); c = types.SimpleNamespace(log=[], todo=[])
        st = N.run(m, c, apply=True)
        s.assertEqual(st['existing'], 1); s.assertEqual(st['placed'], 2); s.assertEqual(st['covered_existing'], 3)
        s.assertIn(('mine', (-1300.0, 0.0, 8.0)), [(m.name(e), tuple(round(x, 1) for x in m.origin(e))) for e in m.by_class('point_nav_walkable')])

    def test_func_nav_markup_seed_counts(s):
        m = V.Map(s.vmap)
        e = m.new_entity('func_nav_markup', (0, 0, 0), {'navProperty_NavGen': 'WALKABLESEED'})
        add_box(m, (-1532, -32, 0), (-1468, 32, 16), mat=b'materials/tools/toolsnavattribute.vmat', ent=e)
        r = N.plan(m)
        s.assertEqual([x['team'] for x in r['place']], ['CT', 'CT'])
        s.assertEqual(r['covered_existing'], 3)

    def test_spawn_sunk_in_floor_and_fallback_classes(s):
        p = build(os.path.join(s.d, 'z.vmap'), spawns=[('info_player_start', (-1000, 0, -4))])
        r = N.plan(V.Map(p))
        s.assertEqual([tuple(x['origin']) for x in r['place']], [(-1000.0, 0.0, 8.0)])
        p2 = build(os.path.join(s.d, 'w.vmap'), spawns=[('info_player_start', (-1000, 0, 2)), (T, (-500, 0, 2))])
        s.assertEqual([x['team'] for x in N.plan(V.Map(p2))['place']], ['T'])   # start points ignored once T / CT exist

    def test_no_spawns(s):
        p = build(os.path.join(s.d, 'e.vmap'), spawns=[])
        c = types.SimpleNamespace(log=[], todo=[])
        st = N.run(V.Map(p), c)
        s.assertEqual(st['spawns'], 0); s.assertIn('no T / CT spawns', c.todo[0])

    def test_cli_report_writes_nothing(s):
        before = raw(s.vmap); store = os.path.join(s.d, 'store')
        with contextlib.redirect_stdout(io.StringIO()) as out:
            s.assertEqual(N.main([s.vmap, '--store', store]), 0)
        s.assertIn('report only, nothing written', out.getvalue())
        s.assertEqual(raw(s.vmap), before); s.assertFalse(os.path.exists(store))

    def test_cli_apply_backs_up_then_writes(s):
        before = raw(s.vmap); store = os.path.join(s.d, 'store')
        with contextlib.redirect_stdout(io.StringIO()):
            s.assertEqual(N.main([s.vmap, '--apply', '--store', store]), 0)
        import mapbackup
        st = mapbackup.Store(store); ents = st.entries(s.vmap)
        s.assertEqual(len(ents), 1); s.assertEqual(ents[0]['kind'], 'before-navseed')
        s.assertEqual(st.read(ents[0]), before)
        s.assertEqual(len(seeds(s.vmap)), 3)
        with contextlib.redirect_stdout(io.StringIO()) as out:                   # second apply: nothing to change, no new backup
            s.assertEqual(N.main([s.vmap, '--apply', '--store', store]), 0)
        s.assertIn('nothing to change', out.getvalue()); s.assertEqual(len(st.entries(s.vmap)), 1)

    def test_cli_bad_args(s):
        with contextlib.redirect_stderr(io.StringIO()):
            s.assertEqual(N.main([os.path.join(s.d, 'nope.vmap')]), 2)
            s.assertEqual(N.main([s.vmap, '--radius', '0']), 2)

    def test_stage_d_pass(s):
        import stage_d
        root = os.path.join(s.d, 'root'); addon = 'x_test'
        os.makedirs(os.path.join(root, 'content', addon, 'maps'))
        shutil.copy(s.vmap, os.path.join(root, 'content', addon, 'maps', addon + '.vmap'))
        c = stage_d.run(addon, root, ['navseed'])
        s.assertTrue(any(l.startswith('navseed: 7 spawns') and 'placed 3' in l for l in c.log), c.log)
        m = V.Map(data=c.files['maps/%s.vmap' % addon])
        s.assertEqual(len(m.by_class('point_nav_walkable')), 3)
        s.assertEqual(raw(os.path.join(root, 'content', addon, 'maps', addon + '.vmap')), raw(s.vmap))   # stage passes write to <root>/out

    def test_not_a_stage_c_step(s):
        import stage_c, stage_d
        s.assertIn('navseed', stage_d.KNOWN_PASSES)
        s.assertNotIn('navseed', stage_c.KNOWN_STEPS)


if __name__ == '__main__':
    unittest.main()
