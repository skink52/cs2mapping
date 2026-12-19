"""tools/compiledcheck.py: the entity-lump parser, the dedupe of templated entities, the I/O and entity diff against a small vmap
built from tools/box_template.vmap, the RERL reference resolver, the cubemap check and the sound-event names. Synthetic fixtures in
tools/tests/data/compiled_lump_sample (hand-written, no map content). The test that calls Source2Viewer-CLI is skipped when it is
not installed. AI-generated.

  python -m unittest discover -s tools/tests -p "test_compiledcheck.py" -v
"""
import collections, contextlib, io, json, os, shutil, subprocess, sys, tempfile, unittest
TESTS = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(TESTS)
sys.path.insert(0, TOOLS)
import compiledcheck as C
import vmapedit as V
import mapdigest

DATA = os.path.join(TESTS, 'data', 'compiled_lump_sample')


def read(name):
    with open(os.path.join(DATA, name), encoding='utf-8') as h: return h.read()


def lumps():
    return {'default_ents': read('default_ents.vents'), '20#entitylumpname': read('20#entitylumpname.vents')}


def build_vmap(path):
    """the source map the fixture lumps were 'compiled' from, with one connection more and one less"""
    m = V.Map(os.path.join(TOOLS, 'box_template.vmap'))
    a = m.new_entity('logic_relay', [10, 20, 30], {'targetname': 'relay_a'})
    m.add_conn(a, 'OnTrigger', 'door_1', 'Open', '', 0.5, 1)
    m.add_conn(a, 'OnTrigger', 'nobody_home', 'Kill')
    m.add_conn(a, 'OnTrigger', 'relay_b', 'AddOutput', 'OnTrigger>door_1>Close>>0>-1')
    m.add_conn(a, 'OnTrigger', 'cmd', 'Command', 'say {hello} world')
    m.add_conn(a, 'OnTrigger', 'door_1', 'Toggle', '', 0, 3)
    m.add_conn(a, 'OnTrigger', 'awp spawner', 'Enable')
    m.add_conn(a, 'OnTrigger', '!activator', 'SetHealth', '100')
    m.add_conn(a, 'OnTrigger', 'door_1', 'Lock')                     # not in the compiled lump: io_lost
    m.new_entity('func_door', [0, 0, 0], {'targetname': 'door_1', 'parentname': 'lift'})
    m.new_entity('logic_relay', [0, 0, 0], {'targetname': 'relay_b'})
    m.new_entity('point_servercommand', [0, 0, 0], {'targetname': 'cmd'})
    m.new_entity('game_player_equip', [0, 0, 0], {'targetname': 'awp spawner'})
    t = m.new_entity('point_template', [0, 0, 0], {'targetname': 'tmpl'})
    m.add_conn(t, 'OnEntitySpawned', 'relay_b', 'Trigger', '', 1.25)
    m.new_entity('prop_dynamic', [0, 0, 0], {'targetname': 'spawned_prop'})   # its OnUser1 is only in the lumps: io_added
    m.new_entity('point_soundevent', [0, 0, 0], {'targetname': 'snd_a', 'soundName': 'Test.Addon_Event'})
    m.new_entity('ambient_generic', [0, 0, 0], {'targetname': 'snd_b', 'message': 'test.no_such_event'})
    m.new_entity('point_soundevent', [0, 0, 0], {'targetname': 'snd_c', 'soundName': 'Stock.Event_One'})
    m.new_entity('func_button', [0, 0, 0], {'targetname': 'button', 'message': 'not a sound'})
    m.new_entity('prop_static', [0, 0, 0], {'model': 'models/x.vmdl'})
    m.new_entity('prop_static', [0, 0, 0], {'model': 'models/y.vmdl'})
    m.new_entity('visibility_hint', [0, 0, 0], {'hintType': '3'})
    m.new_entity('env_cubemap', [0, 0, 0], {})
    m.new_entity('func_tanktrain', [0, 0, 0], {'targetname': 'train_nomesh'})
    tr = m.new_entity('func_tanktrain', [0, 0, 0], {'targetname': 'train_mesh'})
    mesh = next(n for n, _ in m.walk() if m.type(n) == b'CMapMesh')
    m.remove_node(mesh)
    import dmx
    dmx.geta(m.E[tr], b'children')[2].append(mesh)
    m.save(path)


class Parser(unittest.TestCase):
    def test_entities_keys_and_connections(self):
        ents = C.parse_lump(read('default_ents.vents'))
        self.assertEqual(len(ents), 13)
        self.assertEqual([e['index'] for e in ents[:3]], [0, 1, 2])
        a = ents[1]
        self.assertEqual(a['keys']['classname'], 'logic_relay')
        self.assertEqual(a['keys']['targetname'], '[PR#]relay_a')
        self.assertEqual(a['keys']['origin'], '[ 10.0, 20.0, 30.0 ]')
        self.assertEqual(ents[0]['keys']['targetname'], '')
        c = a['conns'][0]
        self.assertEqual((c['output'], c['delay'], c['times'], c['input'], c['rest']), ('OnTrigger', 0.5, 1, 'Open', '[PR#]door_1'))
        self.assertEqual(a['conns'][4]['times'], 3)
        self.assertEqual(a['conns'][1]['times'], -1)
        self.assertEqual(a['conns'][1]['delay'], 0.0)

    def test_connection_line_forms(self):
        c = C.parse_connection('@OnPressed Delay=0.15 Only2Times Test [PR#]fire_lit13\n')
        self.assertEqual((c['delay'], c['times'], c['input'], c['rest']), (0.15, 2, 'Test', '[PR#]fire_lit13'))
        c = C.parse_connection('@OnPressed Command [PR#]firegame say Put it out! ')
        self.assertEqual(c['rest'], '[PR#]firegame say Put it out! ')     # trailing space in a param kept

    def test_split_target(self):
        self.assertEqual(C.split_target('[PR#]awp spawner', {'awp spawner', 'awp'}), ('awp spawner', ''))
        self.assertEqual(C.split_target('[PR#]awp spawner', {'awp'}), ('awp', 'spawner'))
        self.assertEqual(C.split_target('[PR#]relay_b OnTrigger>[PR#]door_1>Close>>0>-1', set()),
                         ('relay_b', 'OnTrigger>door_1>Close>>0>-1'))
        self.assertEqual(C.split_target('[PR#]cmd say {hello} world', {'cmd'}), ('cmd', 'say {hello} world'))
        self.assertEqual(C.split_target('!activator 100'), ('!activator', '100'))

    def test_lump_name(self):
        self.assertEqual(C.lump_name('x/8042#entitylumpname.vents'), '8042#entitylumpname')
        self.assertEqual(C.lump_name('default_ents.vents'), 'default_ents')


class Dedupe(unittest.TestCase):
    def test_templated_entity_kept_once_from_child_lump(self):
        ents, dropped = C.compiled_entities(lumps())
        self.assertEqual(dropped, 1)
        sp = [e for e in ents if e['name'] == 'spawned_prop']
        self.assertEqual(len(sp), 1)
        self.assertEqual(sp[0]['lump'], '20#entitylumpname')
        self.assertEqual(sp[0]['edges'], [('OnUser1', 'spawned_prop', 'FireUser2', '', 2.0, -1)])
        self.assertEqual(len(ents), 13)

    def test_entities_without_id_are_kept(self):
        t = '====0====\nclassname                      "a"\n\n====1====\nclassname                      "a"\n'
        ents, dropped = C.compiled_entities({'default_ents': t})
        self.assertEqual((len(ents), dropped), (2, 0))


class AgainstVmap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix='compiledcheck_test_')
        cls.vmap = os.path.join(cls.tmp, 'test_map.vmap')
        build_vmap(cls.vmap)
        cls.ents, _ = C.compiled_entities(lumps())

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_io_diff(self):
        r = C.io_section(mapdigest.digest(self.vmap), self.ents)
        self.assertEqual(r['vmap_edges'], 9)
        self.assertEqual(r['compiled_edges'], 9)
        self.assertEqual([(x['name'], x['input'], x['target']) for x in r['io_lost']], [('relay_a', 'lock', 'door_1')])
        self.assertEqual([(x['name'], x['output'], x['input']) for x in r['io_added']], [('spawned_prop', 'onuser1', 'fireuser2')])
        self.assertEqual(r['dangling_targets'], {'nobody_home': 1})
        self.assertEqual(r['dangling_parents'], {'lift': 1})

    def test_entities_diff(self):
        r = C.entities_section(C.vmap_entity_info(self.vmap), self.ents)
        lost = {(x['class'], x['name']): x.get('note') for x in r['entities_lost']}
        self.assertEqual(lost, {('env_cubemap', ''): None, ('func_tanktrain', 'train_mesh'): None,
                                ('func_tanktrain', 'train_nomesh'): 'lost (probably no geometry; reason unverified)'})
        self.assertEqual(r['expected_lost'], {'prop_static': 2, 'visibility_hint': 1})
        self.assertEqual(r['expected_added'], {'cable_dynamic': 1, 'worldspawn': 1})
        self.assertEqual(r['entities_added'], [])


class Refs(unittest.TestCase):
    def test_parse_and_resolve(self):
        refs = C.parse_rerl(read('rerl_sample.txt').splitlines(True))
        self.assertEqual(list(refs), ['maps/test_map/entities/thing_10.vmdl_c', 'maps/test_map/world.vwrld_c',
                                      'maps/test_map/entities/default_ents.vents_c'])
        self.assertEqual(len(refs['maps/test_map/world.vwrld_c']), 4)
        avail = {'materials/test/stock_wall.vmat_c', 'materials/test/addon_floor.vmat_c', 'scripts/test_script.vjs_c'}
        r = C.resolve_refs(refs, avail, 'test_map')
        self.assertEqual(r['references'], 8)
        self.assertEqual(r['allowed'], {'*.vvis': 1, '_bakeresourcecache': 1})
        self.assertEqual(r['unresolved'], {'maps/test_map/world.vwrld_c': ['models/test/missing prop.vmdl'],
                                           'maps/test_map/entities/default_ents.vents_c': ['models/test/missing prop.vmdl']})
        self.assertEqual(r['unresolved_count'], 2)
        self.assertEqual(r['cubemap_refs_unresolved'], ['maps/test_map/cubemaps/env_cubemap_array.vtex'])
        r2 = C.resolve_refs(refs, avail | {'models/test/missing prop.vmdl_c', 'maps/test_map/cubemaps/env_cubemap_array.vtex_c'}, 'test_map')
        self.assertEqual((r2['unresolved'], r2['cubemap_refs_unresolved']), ({}, []))

    def test_sibling_skybox_and_addon_folder(self):
        tmp = tempfile.mkdtemp()
        try:
            d = os.path.join(tmp, 'my_addon', 'maps'); os.makedirs(d)
            v = os.path.join(d, 'm.vpk'); open(v, 'wb').close()
            self.assertIsNone(C.sibling_skybox(v))
            open(os.path.join(d, 'm3dskybox.vpk'), 'wb').close()
            self.assertEqual(C.sibling_skybox(v), os.path.join(d, 'm3dskybox.vpk'))
            self.assertEqual(C.addon_game_folder(v), os.path.join(tmp, 'my_addon'))
            self.assertIn('maps/m.vpk', C.folder_listing(os.path.join(tmp, 'my_addon')))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class Cubemaps(unittest.TestCase):
    def test_not_baked(self):
        r = C.cubemap_section(collections.Counter({'env_cubemap': 2, 'env_combined_light_probe_volume': 1}), set(), 'Test_Map')
        self.assertEqual([f['code'] for f in r['findings']], ['cubemaps_not_baked'])
        self.assertIn('buildcubemaps in game', r['findings'][0]['message'])
        self.assertIn('reported by cs2-map-mcp', r['findings'][0]['message'])

    def test_baked_or_none(self):
        arr = {'maps/test_map/cubemaps/env_cubemap_array.vtex_c'}
        self.assertEqual(C.cubemap_section(collections.Counter({'env_cubemap_box': 1}), arr, 'test_map')['findings'], [])
        self.assertEqual(C.cubemap_section(collections.Counter({'logic_relay': 1}), set(), 'test_map')['findings'], [])


class Sounds(unittest.TestCase):
    def test_top_level_names(self):
        self.assertEqual(C.soundevent_names(read('soundevents_sample.txt')), {'Test.Addon_Event', 'test.parent'})

    def test_fallback_scanner(self):
        broken = '{\n\tone.event = \n\t{\n\t\tx = 1\n\t}\n\ttwo.event = { a = [ 1, 2 ] }\n\tthree = \n'
        self.assertEqual(C.soundevent_names(broken), {'one.event', 'two.event', 'three'})

    def test_unknown_events(self):
        ents, _ = C.compiled_entities(lumps())
        used = C.compiled_sounds(ents)
        self.assertEqual(set(used), {'Test.Addon_Event', 'test.no_such_event', 'Stock.Event_One'})
        r = C.sounds_section(used, {'stock.event_one'}, C.soundevent_names(read('soundevents_sample.txt')))
        self.assertEqual(r['unknown_events'], {'test.no_such_event': 1})


class Report(unittest.TestCase):
    """check() and main() with the CLI calls replaced by the fixtures"""
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='compiledcheck_test_')
        game = os.path.join(self.tmp, 'game_addon', 'maps'); os.makedirs(game)
        self.vpk = os.path.join(game, 'test_map.vpk'); open(self.vpk, 'wb').close()
        self.vmap = os.path.join(self.tmp, 'test_map.vmap'); build_vmap(self.vmap)
        self.saved = {k: getattr(C, k) for k in ('s2v_version', 'read_lumps', 'read_rerl', 'vpk_listing', 'stock_sound_names')}
        C.s2v_version = lambda s2v, cwd: '21.2.test'
        C.read_lumps = lambda s2v, vpk, tmp: lumps()
        C.read_rerl = lambda s2v, vpk, tmp: C.parse_rerl(read('rerl_sample.txt').splitlines())
        C.vpk_listing = lambda p: {'materials/test/stock_wall.vmat_c', 'materials/test/addon_floor.vmat_c', 'scripts/test_script.vjs_c'}
        C.stock_sound_names = lambda s2v, paks, tmp: ({'stock.event_one'}, 'test')
        cs2 = os.path.join(self.tmp, 'cs2')
        for g in ('csgo', 'core'):
            os.makedirs(os.path.join(cs2, 'game', g)); open(os.path.join(cs2, 'game', g, 'pak01_dir.vpk'), 'wb').close()
        self.cs2 = cs2

    def tearDown(self):
        for k, v in self.saved.items(): setattr(C, k, v)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_report_shape_and_exit(self):
        out = os.path.join(self.tmp, 'r.json')
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = C.main([self.vpk, self.vmap, '--s2v', 'unused', '--cs2', self.cs2, '--json', out, '--lumps'])
        self.assertEqual(code, 1)                                     # io_lost and unresolved refs
        with open(out, encoding='utf-8') as h: r = json.load(h)
        self.assertEqual(r['level'], 'Compiled (output checked)')
        self.assertTrue(r['manual_check_required'])
        self.assertEqual(r['s2v_version'], '21.2.test')
        self.assertEqual(sorted(r['sections']), sorted(C.SECTIONS))
        self.assertEqual(r['sections']['cubemaps']['findings'][0]['code'], 'cubemaps_not_baked')
        self.assertEqual(len(r['compiled_entities']), 13)
        self.assertIn('FAIL', buf.getvalue())

    def test_sections_subset_passes(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = C.main([self.vpk, self.vmap, '--s2v', 'unused', '--cs2', self.cs2, '--sections', 'cubemaps,sounds'])
        self.assertEqual(code, 0)
        self.assertIn('cubemaps_not_baked', buf.getvalue())

    def test_bad_section_and_missing_cli(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(C.main([self.vpk, self.vmap, '--sections', 'nope']), 2)
        for k, v in self.saved.items(): setattr(C, k, v)               # the real CLI wrapper
        with contextlib.redirect_stderr(err):
            self.assertEqual(C.main([self.vpk, self.vmap, '--s2v', os.path.join(self.tmp, 'no_such.exe'), '--cs2', self.cs2]), 2)
        self.assertIn('not found', err.getvalue())


def _s2v():
    try:
        import cs2paths
        p = cs2paths.get('s2v_cli')
    except Exception:
        return None
    return p if p and os.path.isfile(p) else None


@unittest.skipUnless(_s2v(), 'Source2Viewer-CLI not installed')
class RealCli(unittest.TestCase):
    def test_version_and_exit_codes(self):
        tmp = tempfile.mkdtemp(prefix='compiledcheck_cli_')
        try:
            self.assertTrue(C.s2v_version(_s2v(), tmp))
            empty = os.path.join(tmp, 'empty'); os.makedirs(empty)
            with self.assertRaises(C.CheckError) as cm:                # a folder with nothing matching: CLI exit 1
                C.run_s2v(_s2v(), ['-i', empty, '-e', 'vents_c', '-d', '-o', os.path.join(tmp, 'o'), '-q'], tmp, 'on an empty folder', timeout=120)
            self.assertIn('exit 1', str(cm.exception))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__': unittest.main()
