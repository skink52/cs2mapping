"""vmapmerge.py: block-level 3-way .vmap merge on synthetic maps built from tools/box_template.vmap. Runs without CS2 or Hammer.

  python -m unittest discover -s tools/tests -p "test_vmapmerge.py" -v
"""
import json, os, shutil, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path.insert(0, TOOLS)
import dmx
import vmapedit as V
import vmapmerge as M
import mapdigest
from dmx import T_ELEM, T_INT, T_U64, T_V3, T_QANG, T_BOOL, T_STR, ARR

TEMPLATE = os.path.join(TOOLS, 'box_template.vmap')


def add_group(m, parent=None):
    g = m.new_el(b'CMapGroup', [[b'nodeID', T_INT, m.next_node_id()], [b'referenceID', T_U64, 0], [b'children', ARR + T_ELEM, []],
                               [b'variableTargetKeys', ARR + T_STR, []], [b'variableNames', ARR + T_STR, []],
                               [b'origin', T_V3, [0.0, 0.0, 0.0]], [b'angles', T_QANG, [0.0, 0.0, 0.0]], [b'scales', T_V3, [1.0, 1.0, 1.0]],
                               [b'transformLocked', T_BOOL, False], [b'force_hidden', T_BOOL, False], [b'editorOnly', T_BOOL, False],
                               [b'customVisGroup', T_STR, b''], [b'randomSeed', T_INT, 1234]])
    dmx.geta(m.E[m.world if parent is None else parent], b'children')[2].append(g)
    return g


def add_mesh(m):
    """a copy of the template's world mesh (new GUIDs, next nodeID) as a world child"""
    src = V.Map(TEMPLATE)
    mesh = next(c for c in src.children(src.world) if src.type(c) == b'CMapMesh')
    j = m.import_subtree(src, mesh, {}, [m.next_node_id()])
    dmx.geta(m.E[m.world], b'children')[2].append(j)
    return j


def vis_add(m, node, flag=0):
    vis = m.g(m.root, b'visbility')
    dmx.geta(m.E[vis], b'nodes')[2].append(node); dmx.geta(m.E[vis], b'hiddenFlags')[2].append(flag)


def find(m, name):
    hits = [e for e in m.entities() if m.name(e) == name]
    return hits[0] if hits else None


def base_bytes():
    m = V.Map(TEMPLATE)
    a = m.new_entity('logic_relay', (0, 0, 64), {'targetname': 'relay_a', 'spawnflags': '0'})
    m.new_entity('logic_relay', (64, 0, 64), {'targetname': 'relay_b', 'spawnflags': '0'})
    g = add_group(m)
    c = m.new_entity('info_target', (0, 64, 64), {'targetname': 'in_group'}, parent=g)
    for n in (a, g, c): vis_add(m, n)
    return m.dumps()


def world_meshes(m):
    return [c for c in m.children(m.world) if m.type(c) == b'CMapMesh']


class Merge(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix='vmapmerge_')
        self.base = base_bytes()

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def two(self):
        return V.Map(data=self.base), V.Map(data=self.base)

    def write(self, name, data):
        p = os.path.join(self.dir, name)
        with open(p, 'wb') as f: f.write(data)
        return p

    def test_a_edit_in_ours_mesh_in_theirs(self):
        o, t = self.two()
        o.setp(find(o, 'relay_a'), 'spawnflags', '1')
        add_mesh(t)
        rep, out = M.merge(self.base, o.dumps(), t.dumps())
        self.assertIsNotNone(out)
        self.assertEqual(rep['counts']['kept_ours'], 1)
        self.assertEqual(rep['counts']['taken_theirs'], 1)
        self.assertEqual(rep['counts']['conflicts'], 0)
        r = V.Map(data=out)
        self.assertEqual(r.P(find(r, 'relay_a'), 'spawnflags'), '1')
        self.assertEqual(len(world_meshes(r)), 2)
        self.assertEqual(rep['level'], 'Unit tested')

    def test_b_conflict_then_prefer(self):
        o, t = self.two()
        o.setp(find(o, 'relay_a'), 'spawnflags', '1')
        t.setp(find(t, 'relay_a'), 'spawnflags', '2')
        ob, tb = o.dumps(), t.dumps()
        rep, out = M.merge(self.base, ob, tb)
        self.assertIsNone(out)
        self.assertEqual(len(rep['conflicts']), 1)
        self.assertIn('relay_a', rep['conflicts'][0]['label'])
        self.assertEqual(rep['conflicts'][0]['kind'], 'changed differently on both sides')
        for side, want in (('theirs', '2'), ('ours', '1')):
            rep, out = M.merge(self.base, ob, tb, prefer=side)
            r = V.Map(data=out)
            self.assertEqual(r.P(find(r, 'relay_a'), 'spawnflags'), want)
            self.assertEqual(rep['conflicts'][0]['resolved'], side)
        # the command line refuses to write while the conflict stands
        paths = [self.write(n, d) for n, d in (('base.vmap', self.base), ('ours.vmap', ob), ('theirs.vmap', tb))]
        outp = os.path.join(self.dir, 'out.vmap'); repp = os.path.join(self.dir, 'out.json')
        self.assertEqual(M.main(paths + ['-o', outp, '--report', repp]), 3)
        self.assertFalse(os.path.exists(outp))
        with open(repp) as f: self.assertEqual(json.load(f)['counts']['conflicts'], 1)
        self.assertEqual(M.main(paths + ['-o', outp, '--prefer', 'theirs']), 0)
        self.assertTrue(os.path.exists(outp))
        self.assertEqual(M.main(paths + ['-o', outp, '--prefer', 'theirs']), 2)          # exists, no --force
        self.assertEqual(M.main(paths + ['-o', paths[1], '--force', '--prefer', 'ours']), 2)  # never over an input

    def test_c_save_as_repaired_by_digest(self):
        o, t = self.two()
        for e in o.E: e['guid'] = V.guid()                  # Save As: every GUID new
        o.setp(find(o, 'relay_b'), 'spawnflags', '4')       # an edit, so this node pairs by class+nodeID, not by digest
        t.setp(find(t, 'relay_a'), 'spawnflags', '8')
        rep, out = M.merge(self.base, o.dumps(), t.dumps())
        self.assertIsNotNone(out)
        self.assertTrue(rep['repaired'] and rep['repaired'][0]['side'] == 'ours')
        self.assertEqual(rep['repaired'][0]['paired'], rep['repaired'][0]['nodes'])
        self.assertEqual(rep['counts']['conflicts'], 0)
        r = V.Map(data=out)
        self.assertEqual(len(r.entities()), len(V.Map(data=self.base).entities()))   # nothing doubled
        self.assertEqual(r.P(find(r, 'relay_b'), 'spawnflags'), '4')
        self.assertEqual(r.P(find(r, 'relay_a'), 'spawnflags'), '8')

    def test_c2_ambiguous_digest_reported(self):
        b = V.Map(data=self.base)
        tw = [b.new_entity('info_target', (500, 500, 0), {'targetname': 'twin'}) for _ in range(2)]
        for e in tw:                                          # identical twins: same digest and same class+nodeID
            dmx.set_(b.E[e], b'referenceID', T_U64, 5); dmx.set_(b.E[e], b'nodeID', T_INT, 900)
        base = b.dumps()
        o, t = V.Map(data=base), V.Map(data=base)
        for e in o.E: e['guid'] = V.guid()
        rep, out = M.merge(base, o.dumps(), t.dumps())
        amb = [a for a in rep['ambiguous'] if 'twin' in a['label']]
        self.assertEqual(len(amb), 2, rep['ambiguous'])
        self.assertEqual(amb[0]['count_here'], 2)
        self.assertEqual(rep['repaired'][0]['paired'], rep['repaired'][0]['nodes'] - 2)
        r = V.Map(data=out)                                   # unpaired twins: base's copies deleted (ours' side), ours' kept
        self.assertEqual(len([e for e in r.entities() if r.name(e) == 'twin']), 2)

    def test_d_group_deleted_child_added_orphan(self):
        o, t = self.two()
        g_o = next(c for c in o.children(o.world) if o.type(c) == b'CMapGroup')
        o.remove_node(g_o)
        g_t = next(c for c in t.children(t.world) if t.type(c) == b'CMapGroup')
        d = t.new_entity('info_target', (0, 128, 64), {'targetname': 'added_to_group'}, parent=g_t)
        vis_add(t, d, 1)
        rep, out = M.merge(self.base, o.dumps(), t.dumps())
        self.assertIsNotNone(out)
        self.assertEqual(len(rep['orphans']), 1)
        self.assertIn('added_to_group', rep['orphans'][0]['label'])
        self.assertIn('CMapGroup', rep['orphans'][0]['lost_parent'])
        r = V.Map(data=out)
        d2 = find(r, 'added_to_group')
        self.assertIn(d2, r.children(r.world))
        self.assertIsNone(find(r, 'in_group'))
        self.assertFalse([c for c in r.children(r.world) if r.type(c) == b'CMapGroup'])
        vis = r.E[r.g(r.root, b'visbility')]
        nodes, flags = dmx.get(vis, b'nodes'), dmx.get(vis, b'hiddenFlags')
        self.assertEqual(len(nodes), len(flags))
        self.assertEqual(flags[nodes.index(d2)], 1)                  # theirs' visibility entry came with its new node
        self.assertEqual(len(nodes), 3 - 2 + 1)                      # base 3, group + child gone, one new; the template's 10 stale
        # entries (none of them in the world tree) are gone too: vmapedit.remove_node runs prune_refs() since 19 Dec 2026, so ours dropped them

    def test_e_nodeid_collision_renumbered(self):
        o, t = self.two()
        x = o.new_entity('info_target', (1, 1, 1), {'targetname': 'ours_new'})
        y = t.new_entity('info_target', (2, 2, 2), {'targetname': 'theirs_new'})
        self.assertEqual(o.g(x, b'nodeID'), t.g(y, b'nodeID'))
        rep, out = M.merge(self.base, o.dumps(), t.dumps())
        self.assertEqual(len(rep['renumbered']), 1)
        self.assertIn('theirs_new', rep['renumbered'][0]['label'])
        r = V.Map(data=out)
        ids = [r.g(n, b'nodeID') for n, _ in r.walk()]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(r.g(find(r, 'ours_new'), b'nodeID'), o.g(x, b'nodeID'))
        # next run: base = this theirs, ours = the merged map; the renumbered node must not look edited (no false conflict)
        tb = t.dumps(); t2 = V.Map(data=tb)
        t2.setp(find(t2, 'theirs_new'), 'spawnflags', '5')
        rep2, out2 = M.merge(tb, out, t2.dumps())
        self.assertEqual(rep2['counts']['conflicts'], 0, rep2['conflicts'])
        self.assertEqual(V.Map(data=out2).P(find(V.Map(data=out2), 'theirs_new'), 'spawnflags'), '5')

    def test_f_roundtrip_digest_and_selection(self):
        o, t = self.two()
        b_o = find(o, 'relay_b')
        sel = o.new_el(b'CMapSelectionSetData', [[b'selectedObjects', ARR + T_ELEM, [b_o, find(o, 'relay_a')]]])
        dmx.set_(o.E[o.g(o.root, b'rootSelectionSet')], b'selectionSetData', T_ELEM, sel)
        t.remove_node(find(t, 'relay_b'))                    # theirs drops relay_b, which ours has selected
        add_mesh(t)
        paths = [self.write(n, d) for n, d in (('base.vmap', self.base), ('ours.vmap', o.dumps()), ('theirs.vmap', t.dumps()))]
        outp = os.path.join(self.dir, 'merged.vmap')
        self.assertEqual(M.main(paths + ['-o', outp]), 0)
        raw = open(outp, 'rb').read()
        self.assertEqual(dmx.dumps(dmx.loads(raw)), raw)    # codec round trip
        r = V.Map(outp)
        self.assertEqual(r.doc.prefix, dmx.loads(open(paths[1], 'rb').read()).prefix)  # ours' prefix block kept
        d = mapdigest.digest(outp)
        names = {e['name'] for e in d['entities']}
        self.assertIn('relay_a', names); self.assertNotIn('relay_b', names)
        sd = r.g(r.g(r.root, b'rootSelectionSet'), b'selectionSetData')
        self.assertEqual(r.g(sd, b'selectedObjects'), [find(r, 'relay_a')])
        vis = r.E[r.g(r.root, b'visbility')]
        self.assertEqual(len(dmx.get(vis, b'nodes')), len(dmx.get(vis, b'hiddenFlags')))
        guids = [e['guid'] for e in r.E]
        self.assertEqual(len(guids), len(set(guids)))
        # a second merge of the result with itself changes nothing
        rep, out = M.merge(raw, raw, raw)
        c = rep['counts']
        self.assertEqual(c['kept_ours'] + c['taken_theirs'] + c['both_same'] + c['conflicts'] + c['orphans'] + c['renumbered'], 0)

    def test_generator_with_fresh_guids(self):
        o, t = self.two()
        for e in t.E: e['guid'] = V.guid()                  # a generator that writes new GUIDs on every run
        o.setp(find(o, 'relay_a'), 'spawnflags', '1')
        t.new_entity('info_target', (3, 3, 3), {'targetname': 'gen_new'})
        rep, out = M.merge(self.base, o.dumps(), t.dumps())
        self.assertEqual(rep['repaired'][0]['side'], 'theirs')
        self.assertEqual(rep['counts']['conflicts'], 0)
        r = V.Map(data=out)
        self.assertEqual(len(r.entities()), len(o.entities()) + 1)
        self.assertEqual(r.P(find(r, 'relay_a'), 'spawnflags'), '1')

    def test_dry_run_and_two_way(self):
        o, t = self.two()
        o.new_entity('info_target', (1, 1, 1), {'targetname': 'only_ours'})
        t.new_entity('info_target', (9, 9, 9), {'targetname': 'only_theirs'})
        t.setp(find(t, 'relay_a'), 'spawnflags', '2')         # no base: a key both have with different digests is a conflict
        paths = [self.write(n, d) for n, d in (('ours.vmap', o.dumps()), ('theirs.vmap', t.dumps()))]
        outp = os.path.join(self.dir, 'two.vmap')
        import contextlib, io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(M.main(['-'] + paths + ['-o', outp, '--dry-run', '--prefer', 'ours']), 0)
        self.assertEqual(json.loads(buf.getvalue())['counts']['conflicts'], 1)
        self.assertFalse(os.path.exists(outp))
        rep, out = M.merge(None, o.dumps(), t.dumps(), prefer='ours')
        self.assertEqual(rep['counts']['conflicts'], 1)
        r = V.Map(data=out)
        self.assertIsNotNone(find(r, 'only_ours')); self.assertIsNotNone(find(r, 'only_theirs'))
        self.assertEqual(r.P(find(r, 'relay_a'), 'spawnflags'), '0')

    def test_digest_ignores_guids_seed_and_children(self):
        o, t = self.two()
        a = find(t, 'relay_a')
        dmx.set_(t.E[a], b'randomSeed', T_INT, 77)
        t.E[t.g(a, b'entity_properties')]['guid'] = V.guid()
        so, st = M.Side('ours', data=o.dumps()), M.Side('theirs', data=t.dumps())
        k = so.key_of[find(o, 'relay_a')]
        self.assertEqual(so.digest[k], st.digest[k])
        g = next(c for c in so.map.children(so.world) if so.map.type(c) == b'CMapGroup')
        kg = so.key_of[g]
        t.new_entity('info_target', (0, 0, 0), {}, parent=next(c for c in t.children(t.world) if t.type(c) == b'CMapGroup'))
        st = M.Side('theirs', data=t.dumps())
        self.assertEqual(so.digest[kg], st.digest[kg])               # a new child does not change the group


if __name__ == '__main__':
    unittest.main()
