"""openissues.py: fixture ports (README Open lists and cleanup logs written in the test) give the expected table rows, plan commands and
stale README lines. The deployed-map checks run on a fixture addon folder with the vmap digest stubbed. No game files, no network.

  python -m unittest discover -s tools/tests -p "test_openissues.py" -v
"""
import io, contextlib, json, os, shutil, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import openissues as O

OLD_LOG = """CS2 post-import clean - mg_old (2026-10-16)
- 12 lights rebuilt
- TO CHECK: the importer leaves these out (they're on its exclusion list, mostly cosmetic): 142 point_spotlight (spotlight beams), 3 func_dustmotes (dust motes), 1 env_lightglow (light glows)
- TO CHECK: 7 trigger_gravity (-) - not converted automatically, needs a look
- TO CHECK: overlay materials not converted: materials/decals/custom/old.vmat (vmat not in addon); materials/decals/blood1.vmat (vmat not in addon)
- TO CHECK: these lasers did damage in CS:GO but there is no trigger_hurt along them, so in CS2 they are only visual: la3 at 2496 4812 256 (damage 10000), la4 at 2496 4864 308 (damage 10000)
- TO CHECK: 35 static overlays have a projection depth >= 32 (can show as a box with the overlay invisible) - stage_d overlaydepth sets them to 8
- TO CHECK: materials still missing: materials/decals/custom/old.vmat (custom decal with no CS:GO source - left as is rather than swapped for an unrelated decal)
- TO CHECK: something no pattern knows about

Follow-up pass (2026-11-09): overlaydepth, visfit
- static overlays: projection depth set to 8 on 35 overlays
- TO CHECK: vis: if anything pops in or out of view where players stand
"""
OLD_README = """# mg_old

## History
- ported

## Open / to check

- these lasers did damage in CS:GO but there is no trigger_hurt along them, so in CS2 they are only visual: la3 at 2496 4812 256 (damage 10000),
  la4 at 2496 4864 308 (damage 10000)
- 35 static overlays have a projection depth >= 32 (can show as a box with the overlay invisible) - stage_d overlaydepth sets them to 8
- func_dustmotes weren't recreated.
"""
NEW_LOG = """CS2 post-import clean - mg_new (2026-12-01)
- TO CHECK: 20 static func_breakable / func_brush meshes are not fully inside an env_combined_light_probe_volume, so their lighting will be wrong (stage_d.py ... probecover adds volumes): func_brush a

== probecover (stage_d)
- probecover: added 4 light probe volumes around 20 static func_breakable / func_brush meshes that no volume fully covered: a
- TO CHECK: probecover: check the new probe volumes look right next to the walls
"""
NEW_README = """# mg_new

## Open

- 20 static func_breakable / func_brush meshes are not fully inside an env_combined_light_probe_volume, so their lighting will be wrong
- 1 game_ui (g1) - not converted automatically, needs a look
"""


def run(argv):
    b = io.StringIO()
    with contextlib.redirect_stdout(b): code = O.main(argv)
    return code, b.getvalue()


class OpenIssues(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(); self.ports = os.path.join(self.tmp, 'ports')
        for name, log, readme in (('mg_old', OLD_LOG, OLD_README), ('mg_new', NEW_LOG, NEW_README)):
            d = os.path.join(self.ports, name); os.makedirs(d)
            for fn, body in ((name + '_cleanup_log.txt', log), ('README.md', readme)):
                with open(os.path.join(d, fn), 'w', encoding='utf-8') as f: f.write(body)
        self.maps = os.path.join(self.tmp, 'maps'); os.makedirs(self.maps)
        open(os.path.join(self.maps, 'mg_new.vmf'), 'w').write('versioninfo{}')

    def tearDown(self): shutil.rmtree(self.tmp, ignore_errors=True)

    def issues(self, content=None):
        return {p['addon']: {it['key']: it for it in p['issues']} for p in O.scan(self.ports, content)}

    def test_match_exclusion_line_names_each_class(self):
        keys = O.match(OLD_LOG.splitlines()[2])
        self.assertEqual(keys, ['point_spotlight', 'dust_smoke', 'light_glow'])

    def test_read_open_joins_continuations(self):
        rows = O.read_open(os.path.join(self.ports, 'mg_old', 'README.md'))
        self.assertEqual(len(rows), 3)
        self.assertIn('la4 at 2496 4864 308', rows[0][1]); self.assertEqual(rows[0][0], 8)

    def test_status_from_log(self):
        s = self.issues()
        old, new = s['mg_old'], s['mg_new']
        self.assertEqual(old['point_spotlight']['count'], 142)
        self.assertEqual(old['dust_smoke']['count'], 3)
        self.assertEqual(old['laser_damage']['count'], 2)
        self.assertEqual(old['trigger_gravity']['status'], 'open')
        self.assertEqual(old['overlay_depth']['status'], 'fixed (log)')          # Follow-up pass ran overlaydepth after the TO CHECK
        self.assertIn('projection depth set to 8', old['overlay_depth']['why'])
        # the custom decal has no CS:GO source: left out, one vmat left to rebuild
        self.assertEqual(old['overlay_vmat']['vmats'], ['materials/decals/blood1.vmat'])
        self.assertEqual(old['overlay_vmat']['count'], 1)
        self.assertEqual(new['probe_cover']['status'], 'fixed (log)')            # == section and the pass's own log line
        self.assertEqual(new['game_ui']['status'], 'open (README only)')

    def test_table(self):
        code, out = run(['--ports', self.ports])
        self.assertEqual(code, 0)
        rows = {r['issue']: r for r in O.table(O.scan(self.ports))}
        self.assertEqual(rows['point_spotlight']['open_ports'], ['mg_old'])
        self.assertEqual(rows['probe_cover']['fixed_ports'], ['mg_new'])
        self.assertFalse(rows['light_glow']['planned'])
        self.assertIn('laserhurt', out); self.assertIn('Log lines no pattern matched: 4', out)

    def test_plan_commands(self):
        text, blocks, totals = O.plan(O.scan(self.ports), root=r'W:\work', pc=r'W:\pc', maps=self.maps, content=r'W:\addons', bsp_dirs=())
        self.assertEqual(totals, {'laserhurt': 1, 'gravity': 1, 'spotbeam': 1, 'smoke': 1, 'assets,overlays': 1, 'gameui': 1})
        old = text.split('# ---- mg_old')[1]
        self.assertIn('python "%s" mg_old "W:\\work" gravity,smoke,spotbeam' % os.path.join(r'W:\pc', 'tools', 'stage_d.py'), old)
        self.assertIn('python "%s" mg_old "W:\\work" assets,overlays' % os.path.join(r'W:\pc', 'tools', 'run_pass.py'), old)
        out_vmap = os.path.join(r'W:\work', 'out', 'mg_old', 'maps', 'mg_old.vmap')
        self.assertIn('laserhurt.py" "%s" "%s" "%s"' % (out_vmap, os.path.join(r'W:\work', 'source1', 'maps', 'mg_old.vmf'), out_vmap), old)
        self.assertIn('mg_old.vmf is missing', old)                    # no VMF in the maps folder for mg_old
        self.assertNotIn('overlaydepth', old.split('# needs:')[0])     # fixed by the follow-up pass: not planned
        self.assertLess(old.index('run_pass.py'), old.index('stage_d.py'))
        self.assertLess(old.index('stage_d.py'), old.index('laserhurt.py'))
        self.assertLess(old.index('laserhurt.py'), old.rindex('apply mg_old "W:\\work" --dry-run'))
        self.assertIn('root mg_old "W:\\work"', old)                     # pclocal gets the same root as the passes
        self.assertLess(old.index('apply mg_old "W:\\work" --dry-run'), old.index('stage_d.py'))   # a dry run before every apply
        new = text.split('# ---- mg_new')[1].split('# ---- ')[0]
        self.assertNotIn('is missing', new)
        self.assertIn('gameui', new)
        b = {x['addon']: x for x in blocks}
        self.assertEqual(b['mg_old']['items'][0]['source'], ('log', 6))
        only, _, t2 = O.plan(O.scan(self.ports), kind='gameplay', maps=self.maps, content=r'W:\addons', bsp_dirs=())
        self.assertEqual(t2, {'laserhurt': 1, 'gravity': 1, 'gameui': 1})
        _, _, t3 = O.plan(O.scan(self.ports), only={'laserhurt', 'spotbeam', 'smoke'}, maps=self.maps, content=r'W:\addons', bsp_dirs=())
        self.assertEqual(t3, {'laserhurt': 1, 'spotbeam': 1, 'smoke': 1})

    def test_plan_moves_earlier_out_aside(self):
        root = os.path.join(self.tmp, 'work'); os.makedirs(os.path.join(root, 'out', 'mg_old', 'maps'))
        text, _, _ = O.plan(O.scan(self.ports), root=root, maps=self.maps, content=r'W:\addons', bsp_dirs=())
        old = text.split('# ---- mg_old')[1].split('# ---- ')[0]
        d = os.path.join(root, 'out', 'mg_old')
        self.assertIn('move "%s" "%s.old_before-backfill"' % (d, d), old)
        self.assertNotIn('move "%s_game"' % d, old)                         # only folders that exist
        self.assertLess(old.index('move "'), old.index('run_pass.py'))

    def test_plan_finds_bsp(self):
        bd = os.path.join(self.tmp, 'bsps', 'ported'); os.makedirs(bd)
        open(os.path.join(bd, 'mg_old_v2.bsp'), 'wb').close(); open(os.path.join(bd, 'mg_old.bsp'), 'wb').close()
        text, _, _ = O.plan(O.scan(self.ports), maps=self.maps, content=r'W:\addons', bsp_dirs=[os.path.join(self.tmp, 'bsps')])
        self.assertIn('-o "%s" "%s"' % (os.path.join(self.maps, 'mg_old.vmf'), os.path.join(bd, 'mg_old.bsp')), text)
        self.assertIn('other BSPs that match', text)

    def test_stale(self):
        rows = O.stale(O.scan(self.ports))
        got = {(r['addon'], r['readme_line']) for r in rows}
        self.assertEqual(got, {('mg_old', 10), ('mg_new', 5)})        # overlaydepth line, probecover line; the laser and dust lines stay

    def content(self):
        c = os.path.join(self.tmp, 'addons')
        for a in ('mg_old', 'mg_new'): os.makedirs(os.path.join(c, a, 'maps'))
        open(os.path.join(c, 'mg_old', 'maps', 'mg_old.vmap'), 'wb').close()
        open(os.path.join(c, 'mg_new', 'maps', 'mg_renamed.vmap'), 'wb').close()
        os.makedirs(os.path.join(c, 'mg_old', 'materials', 'decals'))
        open(os.path.join(c, 'mg_old', 'materials', 'decals', 'blood1.vmat'), 'w').close()
        return c

    def test_content_checks(self):
        c = self.content()
        fake = {'summary': {'by_class': {'trigger_gravity': 7}, 'references': {'particles': {}}},
                'entities': [{'class': 'trigger_hurt', 'name': 'la3_hurt'}, {'class': 'trigger_hurt', 'name': 'la4_hurt'}]}
        orig = O.MapCheck.digest
        O.MapCheck.digest = lambda self: fake
        try:
            s = self.issues(c); ports = O.scan(self.ports, c)
        finally: O.MapCheck.digest = orig
        old = s['mg_old']
        self.assertEqual(old['laser_damage']['status'], 'fixed (map)')
        self.assertIn('la3_hurt', old['laser_damage']['why'])
        self.assertEqual(old['trigger_gravity']['status'], 'open'); self.assertIn('7 trigger_gravity', old['trigger_gravity']['why'])
        self.assertEqual(old['overlay_vmat']['status'], 'fixed (map)')
        self.assertEqual(old['point_spotlight']['status'], 'open')             # no materials/spotlights/: falls back to the log
        self.assertEqual([p['other_vmaps'] for p in ports if p['addon'] == 'mg_new'], [['mg_renamed.vmap']])
        text, _, _ = O.plan(ports, maps=self.maps, content=c, bsp_dirs=())
        new = text.split('# ---- mg_new')[1].split('# ---- ')[0]
        self.assertIn('NOT RUNNABLE AS IS', new)
        self.assertTrue(all(l.startswith('#') for l in new.strip().splitlines()))

    def test_unreadable_vmap_is_reported_not_fatal(self):
        c = self.content()                                    # mg_old.vmap is an empty file: mapdigest cannot read it
        s = self.issues(c)
        self.assertIn('vmap not read', s['mg_old']['trigger_gravity']['why'])
        self.assertEqual(s['mg_old']['trigger_gravity']['status'], 'open')

    def test_json_refuses_ports_folder(self):
        code, _ = run(['--ports', self.ports, '--json', os.path.join(self.ports, 'x.json')])
        self.assertEqual(code, 2)
        jp = os.path.join(self.tmp, 'r.json')
        code, _ = run(['--ports', self.ports, '--plan', '--maps', self.maps, '--bsp-dir', self.tmp, '--json', jp])
        self.assertEqual(code, 0)
        with open(jp) as f: d = json.load(f)
        self.assertEqual(d['level'], 'untested'); self.assertTrue(d['manual_check_required'])
        self.assertEqual(d['totals']['laserhurt'], 1)

    def test_patterns_name_real_passes(self):
        sd = open(os.path.join(O.HERE, 'stage_d.py'), encoding='utf-8').read()
        sc = open(os.path.join(O.HERE, 'stage_c.py'), encoding='utf-8').read()
        for p in O.PATTERNS:
            if p.how == 'stage_d': self.assertIn("'%s' in passes" % p.pass_, sd, p.key)
            if p.how == 'run_pass':
                for x in p.pass_.split(','): self.assertIn("'%s' in steps" % x, sc, p.key)
            if p.how == 'laserhurt': self.assertTrue(os.path.exists(os.path.join(O.HERE, 'laserhurt.py')))


if __name__ == '__main__':
    unittest.main()
