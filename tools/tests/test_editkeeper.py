"""create/vmapgen.EditKeeper with stable node GUIDs + digest(), nested CMapGroups in finish(), and prune_refs() (vmapgen and
tools/vmapedit.py). Synthetic Hammer edits on copies of a map generated from tools/box_template.vmap, in a temp folder.

  python -m unittest discover -s tools/tests -p "test_editkeeper.py" -v
"""
import io, contextlib, json, os, shutil, sys, tempfile, unittest, uuid
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cs2mcp_fixtures as F
F.need_create()
sys.path.insert(0, F.CREATE)          # create/dmx.py first (tools/dmx.py is a byte-identical libsync copy)
import dmx, vmaplib, vmapgen as G
from dmx import Element, T_STRING, T_ELEMENT, T_INT, T_FLOAT, ARRAY

TEMPLATE = os.path.join(F.TOOLS, 'box_template.vmap')
GROUP = 'gen'
LIGHT = 'light_omni2'


def quiet(fn, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()) as out:
        r = fn(*a, **k)
    return r, out.getvalue()


def generate(src, out, prev=None, edits=None, keys=True):
    """the test generator: a light, a trigger, a marker, a hint, two crates, a room mesh and a shell mesh, all in GROUP"""
    def build():
        d = G.open_map(src, os.path.dirname(out))
        K = G.EditKeeper(d, prev, GROUP, edits_json=edits) if prev else None
        k = (lambda name: name) if keys else (lambda name: None)
        G.ent(LIGHT, (0, 0, 96), group=GROUP, key=k('light'), targetname='lamp', brightness_lumens='1000')
        G.ent('trigger_multiple', (0, 128, 32), group=GROUP, key=k('trig'), targetname='trig', filtername='')
        G.ent('info_target', (64, 0, 0), group=GROUP, key=k('marker'), targetname='marker')
        G.hint((-512, -512, -64, 512, 512, 256), 'Low', group=GROUP, key=k('hint'))
        G.ent('prop_static', (200, 0, 0), group=GROUP, key=k('crate_a'), model='models/props/crate_a.vmdl')
        G.ent('prop_static', (264, 0, 0), group=GROUP, key=k('crate_b'), model='models/props/crate_b.vmdl')
        G.room((-256, -256, 0, 256, 256, 192), 'materials/dev/reflectivity_30.vmat', group=GROUP, key=k('room'))
        G.shell((1024, 0, 0, 1152, 128, 128), 'materials/dev/reflectivity_50.vmat', group=GROUP, key=k('shell'))
        G.finish(d, out, group=GROUP, keeper=K)
        return K
    return quiet(build)


def nodes(d):
    return list(G.walk_nodes(G.world_of(d)))


def by_cls(d, cls):
    return [c for c in G.entities(d) if G.props_of(c).get('classname') == cls]


def meshes(d, mat):
    return [c for c in nodes(d) if c.type == 'CMapMesh' and mat in (c.get('meshData').get('materials') or [])]


def stream(mesh_node, data_name, stream_name):
    for st in mesh_node.get('meshData').get(data_name).get('streams'):
        if st.get('standardAttributeName') == stream_name: return st
    raise KeyError(stream_name)


ROOM, SHELL = 'materials/dev/reflectivity_30.vmat', 'materials/dev/reflectivity_50.vmat'


class EditKeeperTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='editkeeper_')
        self.p = lambda n: os.path.join(self.tmp, n)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def user_edits(self, src, dst, delete_hint=True):
        """what skink52 might do in Hammer: a key, an output, a texture axis, a vertex inside the bbox, Ctrl+G on two crates,
        delete the hint"""
        d = dmx.DMX.load(src); w = G.world_of(d); kids = w.attr('children')
        G.props_of(by_cls(d, LIGHT)[0]).set('brightness_lumens', T_STRING, '5000')
        trig = by_cls(d, 'trigger_multiple')[0]
        c = Element('DmeConnectionData', '')
        c.attrs = [['outputName', T_STRING, 'OnStartTouch'], ['targetType', T_INT, 7], ['targetName', T_STRING, 'lamp'],
                   ['inputName', T_STRING, 'TurnOff'], ['overrideParam', T_STRING, ''], ['delay', T_FLOAT, 0.0], ['timesToFire', T_INT, -1]]
        trig.attr('connectionsData')[2].append(c)
        room = meshes(d, ROOM)[0]
        ax = stream(room, 'faceData', 'textureAxisU').attr('data'); ax[2] = list(ax[2]); ax[2][0] = (0.0, 1.0, 0.0, 0.0)
        shell = meshes(d, SHELL)[0]
        pos = stream(shell, 'vertexData', 'position').attr('data'); pos[2] = list(pos[2])
        x, y, z = pos[2][0]; pos[2][0] = (x + 16.0, y + 16.0, z + 16.0)          # a corner pulled inward: same bbox, same vertex count
        crates = by_cls(d, 'prop_static')
        grp = Element('CMapGroup', '')
        grp.attrs = [['nodeID', T_INT, 99999], ['referenceID', dmx.T_UINT64, 12345], ['children', T_ELEMENT + ARRAY, list(crates)],
                     ['variableTargetKeys', T_STRING + ARRAY, []], ['variableNames', T_STRING + ARRAY, []],
                     ['origin', dmx.T_VEC3, (0.0, 0.0, 0.0)], ['angles', dmx.T_QANGLE, (0.0, 0.0, 0.0)],
                     ['scales', dmx.T_VEC3, (1.0, 1.0, 1.0)], ['customVisGroup', T_STRING, '']]
        kids[2] = [k for k in kids[2] if k not in crates] + [grp]
        if delete_hint: kids[2] = [k for k in kids[2] if k not in by_cls(d, 'visibility_hint')]
        d.elements = [d.root]; d.save(dst)
        return dst

    def test_keyed_guids_are_stable(self):
        generate(TEMPLATE, self.p('a.vmap')); generate(TEMPLATE, self.p('b.vmap'))
        ga = {c.guid for c in nodes(dmx.DMX.load(self.p('a.vmap')))}
        gb = {c.guid for c in nodes(dmx.DMX.load(self.p('b.vmap')))}
        self.assertEqual(ga, gb); self.assertEqual(len(ga), 8)
        g, ref = vmaplib.stable_id(GROUP, 'light')
        self.assertEqual(g, uuid.uuid5(vmaplib.NODE_NS, 'gen/light').bytes)
        light = by_cls(dmx.DMX.load(self.p('a.vmap')), LIGHT)[0]
        self.assertEqual((light.guid, light.get('referenceID')), (g, ref))
        G.open_map(TEMPLATE, self.tmp)
        G.ent('info_target', (0, 0, 0), group=GROUP, key='dup')
        with self.assertRaises(ValueError): G.ent('info_target', (8, 0, 0), group=GROUP, key='dup')
        G.ent('info_target', (8, 0, 0), group='other', key='dup')          # the group is part of the identity
        u = G.ent('info_target', (0, 0, 0), group=GROUP)                     # no key: random as before
        self.assertNotEqual(u.guid, vmaplib.stable_id(GROUP, 'None')[0])

    def test_digest(self):
        generate(TEMPLATE, self.p('a.vmap'))
        d1, d2 = dmx.DMX.load(self.p('a.vmap')), dmx.DMX.load(self.p('a.vmap'))
        n1, n2 = nodes(d1), nodes(d2)
        for a, b in zip(n1, n2):
            for e in vmaplib.walk(b, set()):
                if e is not b: e.guid = uuid.uuid4().bytes               # Hammer makes new sub-element GUIDs each save
            b.attr('nodeID')[2] += 7; b.attr('randomSeed')[2] += 1
            self.assertEqual(G.digest(a), G.digest(b))
        m = meshes(d2, SHELL)[0]
        pos = stream(m, 'vertexData', 'position').attr('data'); pos[2] = list(pos[2]); pos[2][1] = (pos[2][1][0], pos[2][1][1], pos[2][1][2] + 1)      # up off the floor: inside the bbox
        self.assertNotEqual(G.digest(meshes(d1, SHELL)[0]), G.digest(m))
        self.assertEqual(G.obj_sig(meshes(d1, SHELL)[0]), G.obj_sig(m))  # the old signature could not see that edit

    def test_edits_survive_regeneration(self):
        edits = self.p('user_edits.json')
        generate(TEMPLATE, self.p('gen_1.vmap'))
        self.user_edits(self.p('gen_1.vmap'), self.p('user_1.vmap'))
        K, log = generate(self.p('user_1.vmap'), self.p('gen_2.vmap'), prev=self.p('gen_1.vmap'), edits=edits)
        self.assertEqual(K.stats['mode'], 'guid', log)
        self.assertEqual((K.stats['edited'], K.stats['deleted'], K.stats['added']), (4, 1, 0), log)
        self.check_gen2(dmx.DMX.load(self.p('gen_2.vmap')))
        skip = json.load(open(edits))
        self.assertIn('guid:' + vmaplib.stable_id(GROUP, 'hint')[0].hex(), skip)
        self.assertIn('guid:' + vmaplib.stable_id(GROUP, 'light')[0].hex(), skip)
        # the next round: the user saves gen_2 unchanged, the generator runs again: nothing moves, nothing comes back
        shutil.copy(self.p('gen_2.vmap'), self.p('user_2.vmap'))
        K, log = generate(self.p('user_2.vmap'), self.p('gen_3.vmap'), prev=self.p('gen_2.vmap'), edits=edits)
        self.assertEqual((K.stats['edited'], K.stats['deleted'], K.stats['added']), (0, 0, 0), log)
        d3 = dmx.DMX.load(self.p('gen_3.vmap'))
        self.check_gen2(d3)
        self.assertEqual(len(nodes(d3)), len(nodes(dmx.DMX.load(self.p('gen_2.vmap')))))

    def check_gen2(self, d):
        all_nodes = nodes(d)
        guids = [c.guid for c in all_nodes]
        self.assertEqual(len(guids), len(set(guids)), 'duplicate GUIDs')
        lights = by_cls(d, LIGHT)
        self.assertEqual(len(lights), 1)
        self.assertEqual(G.props_of(lights[0]).get('brightness_lumens'), '5000')
        self.assertEqual(lights[0].get('customVisGroup'), 'user_edits')
        trig = by_cls(d, 'trigger_multiple')
        self.assertEqual(len(trig), 1)
        self.assertEqual([c.get('targetName') for c in trig[0].get('connectionsData')], ['lamp'])
        rooms = meshes(d, ROOM)
        self.assertEqual(len(rooms), 1)
        self.assertEqual(tuple(stream(rooms[0], 'faceData', 'textureAxisU').get('data')[0]), (0.0, 1.0, 0.0, 0.0))
        shells = meshes(d, SHELL)
        self.assertEqual(len(shells), 1)
        self.assertEqual(tuple(stream(shells[0], 'vertexData', 'position').get('data')[0]), (1040.0, 16.0, 16.0))
        self.assertEqual(len(by_cls(d, 'prop_static')), 2)                  # grouped crates: not duplicated
        self.assertEqual([c for c in all_nodes if c.type == 'CMapGroup'], [])   # the user group held only them
        self.assertEqual(by_cls(d, 'visibility_hint'), [])                  # deleted stays deleted
        marker = by_cls(d, 'info_target')
        self.assertEqual(len(marker), 1); self.assertEqual(marker[0].get('customVisGroup'), GROUP)   # untouched: regenerated

    def test_grouped_edit_kept_in_group(self):
        generate(TEMPLATE, self.p('gen_1.vmap'))
        self.user_edits(self.p('gen_1.vmap'), self.p('user_1.vmap'), delete_hint=False)
        d = dmx.DMX.load(self.p('user_1.vmap'))
        G.props_of(by_cls(d, 'prop_static')[0]).set('rendercolor', T_STRING, '255 0 0')       # edit one crate inside the group
        d.elements = [d.root]; d.save(self.p('user_1b.vmap'))
        K, log = generate(self.p('user_1b.vmap'), self.p('gen_2.vmap'), prev=self.p('gen_1.vmap'), edits=self.p('e.json'))
        d2 = dmx.DMX.load(self.p('gen_2.vmap'))
        props = by_cls(d2, 'prop_static')
        self.assertEqual(len(props), 2, log)
        grp = [c for c in nodes(d2) if c.type == 'CMapGroup']
        self.assertEqual(len(grp), 1)
        self.assertEqual([G.props_of(c).get('rendercolor') for c in grp[0].get('children')], ['255 0 0'])
        self.assertEqual(len(by_cls(d2, 'visibility_hint')), 1)

    def test_delete_one_of_same_signature(self):
        """two keyed nav seeds share one obj_sig (func_nav_markup at the origin): deleting one must not drop the other
        (review fix 19 Dec 2026: GUID-mode signatures are 'gsig:' entries, applied to unkeyed nodes only)"""
        def gen(src, out, prev=None):
            def build():
                d = G.open_map(src, self.tmp)
                K = G.EditKeeper(d, prev, GROUP, edits_json=self.p('e.json')) if prev else None
                G.nav_seed((0, 0, 0, 64, 64, 8), group=GROUP, key='seed_a')
                G.nav_seed((512, 0, 0, 576, 64, 8), group=GROUP, key='seed_b')
                G.finish(d, out, group=GROUP, keeper=K)
            return quiet(build)
        gen(TEMPLATE, self.p('gen_1.vmap'))
        d = dmx.DMX.load(self.p('gen_1.vmap')); kids = G.world_of(d).attr('children')
        a = [c for c in by_cls(d, 'func_nav_markup') if c.guid == vmaplib.stable_id(GROUP, 'seed_a')[0]]
        self.assertEqual(len(a), 1)
        kids[2] = [c for c in kids[2] if c is not a[0]]; d.elements = [d.root]; d.save(self.p('user_1.vmap'))
        gen(self.p('user_1.vmap'), self.p('gen_2.vmap'), prev=self.p('gen_1.vmap'))
        left = by_cls(dmx.DMX.load(self.p('gen_2.vmap')), 'func_nav_markup')
        self.assertEqual([c.guid for c in left], [vmaplib.stable_id(GROUP, 'seed_b')[0]])

    def test_unkeyed_maps(self):
        """maps generated before keys: GUIDs Hammer kept still work (digest), and a Save As (all GUIDs new) falls back to obj_sig"""
        generate(TEMPLATE, self.p('gen_1.vmap'), keys=False)
        d = dmx.DMX.load(self.p('gen_1.vmap'))
        G.props_of(by_cls(d, LIGHT)[0]).set('brightness_lumens', T_STRING, '5000')
        d.elements = [d.root]; d.save(self.p('user_1.vmap'))
        K, log = generate(self.p('user_1.vmap'), self.p('gen_2.vmap'), prev=self.p('gen_1.vmap'), edits=self.p('e1.json'), keys=False)
        self.assertEqual((K.stats['mode'], K.stats['edited']), ('guid', 1), log)
        d2 = dmx.DMX.load(self.p('gen_2.vmap'))
        self.assertEqual([G.props_of(c).get('brightness_lumens') for c in by_cls(d2, LIGHT)], ['5000'])
        self.assertEqual(len(meshes(d2, ROOM)), 1)
        # Save As: every element GUID new; the light moved 32 u (a signature-visible edit)
        d = dmx.DMX.load(self.p('gen_1.vmap'))
        for e in vmaplib.walk(d.root, set()): e.guid = uuid.uuid4().bytes
        lt = by_cls(d, LIGHT)[0]; lt.set('origin', dmx.T_VEC3, (32.0, 0.0, 96.0))
        d.elements = [d.root]; d.save(self.p('user_saveas.vmap'))
        K, log = generate(self.p('user_saveas.vmap'), self.p('gen_3.vmap'), prev=self.p('gen_1.vmap'), edits=self.p('e2.json'), keys=False)
        self.assertEqual((K.stats['mode'], K.stats['edited']), ('signature', 1), log)
        d3 = dmx.DMX.load(self.p('gen_3.vmap'))
        self.assertEqual([tuple(c.get('origin')) for c in by_cls(d3, LIGHT)], [(32.0, 0.0, 96.0)])
        self.assertEqual((len(meshes(d3, ROOM)), len(meshes(d3, SHELL)), len(by_cls(d3, 'prop_static'))), (1, 1, 2))

    def test_first_run_prunes_refs(self):
        d = G.open_map(TEMPLATE, self.tmp)
        root = d.root; vis = root.get('visbility')
        self.assertEqual(len(vis.get('nodes')), 10)                          # the template's own stale entries
        box = G.world_of(d).get('children')[0]                               # Hammer's default box: dropped on the first run
        live = G.ent('info_target', (0, 0, 0), targetname='mine')
        G.world_of(d).attr('children')[2].append(live); vmaplib.new_children.remove(live)
        G.ent('info_target', (0, 0, 8), group=GROUP, key='gen_marker', targetname='gen_marker')
        vis.attr('nodes')[2] = [box, live] + list(vis.get('nodes')); vis.attr('hiddenFlags')[2] = [0, 1] + list(vis.get('hiddenFlags'))
        data = Element('CObjectSelectionSetDataElement', ''); data.attrs = [['selectedObjects', T_ELEMENT + ARRAY, [box, live]]]
        ss = Element('CMapSelectionSet', ''); ss.attrs = [['children', T_ELEMENT + ARRAY, []], ['selectionSetName', T_STRING, 'mine'],
                                                          ['selectionSetData', T_ELEMENT, data]]
        root.get('rootSelectionSet').attr('children')[2].append(ss)
        quiet(G.finish, d, self.p('first.vmap'), group=GROUP)
        out = dmx.DMX.load(self.p('first.vmap'))
        world = G.world_of(out); tree = {id(world)} | {id(c) for c in G.walk_nodes(world)}
        v = out.root.get('visbility')
        self.assertEqual(len(v.get('hiddenFlags')), len(v.get('nodes')))
        self.assertEqual([c for c in v.get('nodes') if id(c) not in tree], [])          # 0 orphans
        self.assertEqual([(G.props_of(c).get('targetname'), f) for c, f in zip(v.get('nodes'), v.get('hiddenFlags'))], [('mine', 1)])
        sel = out.root.get('rootSelectionSet').get('children')[0].get('selectionSetData').get('selectedObjects')
        self.assertEqual([G.props_of(c).get('targetname') for c in sel], ['mine'])
        orphans = [e for e in out.elements if e.type in ('CMapMesh', 'CMapEntity', 'CMapGroup') and id(e) not in tree]
        self.assertEqual(orphans, [])
        # tools/vmapedit.py: remove_node prunes the same arrays
        import vmapedit as V
        m = V.Map(self.p('first.vmap'))
        mine = [e for e in m.entities() if m.name(e) == 'mine'][0]
        self.assertTrue(m.remove_node(mine))
        vi = dmx.get(m.E[m.root], b'visbility')
        self.assertEqual((dmx.get(m.E[vi], b'nodes'), dmx.get(m.E[vi], b'hiddenFlags')), ([], []))
        ssd = m.g(m.children(dmx.get(m.E[m.root], b'rootSelectionSet'))[0], b'selectionSetData')
        self.assertEqual(m.g(ssd, b'selectedObjects'), [])
        self.assertEqual(V.prune_refs(m), 0)
        m.prune(); m.save(self.p('edited.vmap'))
        self.assertEqual([G.props_of(c).get('targetname') for c in G.entities(dmx.DMX.load(self.p('edited.vmap')))], ['gen_marker'])


if __name__ == '__main__':
    unittest.main()
