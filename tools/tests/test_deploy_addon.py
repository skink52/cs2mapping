"""create/deploy_addon.py guards and create/sndevents.py merge: the rules between a deploy and the user's own work.

tools_state: which process rows hold a deploy ('-tools -addon NAME' holds; '-addon NAME_2' is another addon; -tools with no -addon and a
hidden command line are 'unknown', which also holds). main(): a destination .vmap that is not the recorded base is KEPT (Hammer-edited),
--strict-vmap stops the whole deploy (exit 5), a base or last-deploy map is replaced after a checked backup, and an open tools game
holds an --apply (exit 3). sndevents.merge: only the TAG block changes. Temp folders only; the process list is faked, no CS2.

  python -m unittest discover -s tools/tests -p "test_deploy_addon.py" -v
"""
import contextlib, hashlib, io, json, os, shutil, sys, tempfile, unittest, zlib
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for _p in (os.path.join(REPO, 'create'), os.path.join(REPO, 'tools')):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import deploy_addon as D   # noqa: E402
import sndevents as S      # noqa: E402

CS2 = r'"C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive\game\bin\win64\cs2.exe"'
RC = r'"C:\cs2\game\bin\win64\resourcecompiler.exe"'


def row(cl, name='cs2.exe', pid='100', exe=''):
    return (pid, name, exe, cl)


class ToolsState(unittest.TestCase):
    def st(self, rows, addon='mg_test'):
        return D.tools_state(addon, rows=rows)[0]

    def test_tools_on_this_addon_holds(self):
        self.assertEqual(self.st([row(CS2 + ' -tools -addon mg_test')]), 'open')
        self.assertEqual(self.st([row(CS2 + ' -addon MG_TEST -tools -steam')]), 'open')            # Source names ignore case

    def test_longer_addon_name_is_another_addon(self):
        for other in ('mg_test_2', 'mg_test2', 'xmg_test', 'mg_testing'):
            state, text, notes = D.tools_state('mg_test', rows=[row(CS2 + ' -tools -addon ' + other)])
            self.assertEqual(state, 'closed', other)
            self.assertTrue(any('another addon' in n for n in notes), notes)
        self.assertEqual(self.st([row(CS2 + ' -tools -addon mg_test_2')], addon='mg_test_2'), 'open')

    def test_game_and_server_without_tools_do_not_hold(self):
        state, _, notes = D.tools_state('mg_test', rows=[row(CS2 + ' -addon mg_test +map mg_test'),
                                                         row(r'C:\cs2server\cs2.exe -dedicated +map mg_test', pid='7')])
        self.assertEqual(state, 'closed')
        self.assertTrue(any('dedicated server' in n for n in notes) and any(': game,' in n for n in notes), notes)
        self.assertEqual(self.st([row(CS2 + ' -toolsx -addon mg_test')]), 'closed')                # -tools is a whole word

    def test_tools_without_addon_and_hidden_command_line_are_unknown(self):
        self.assertEqual(self.st([row(CS2 + ' -tools')]), 'unknown')
        self.assertEqual(self.st([row('')]), 'unknown')                                            # elevated: no command line
        self.assertEqual(self.st([row(CS2 + ' -tools'), row(CS2 + ' -tools -addon mg_test', pid='2')]), 'open')   # open wins
        self.assertEqual(D.tools_state('mg_test', rows=None, err='could not list processes (X)')[:2],
                         ('unknown', 'could not list processes (X)'))

    def test_compiler_and_hammer(self):
        self.assertEqual(self.st([row(RC + r' -i "C:\cs2\content\csgo_addons\mg_test\maps\mg_test.vmap"', name='resourcecompiler.exe')]), 'open')
        self.assertEqual(self.st([row(RC + r' -i "C:/cs2/content/csgo_addons/mg_other/maps/x.vmap"', name='resourcecompiler.exe')]), 'closed')
        self.assertEqual(self.st([row('', name='hammer.exe')]), 'open')                            # hidden: assume ours
        self.assertEqual(self.st([row('hammer.exe mg_other.vmf', name='hammer.exe')]), 'closed')

    def test_no_processes(self):
        self.assertEqual(D.tools_state('mg_test', rows=[]), ('closed', 'no tools instance or compile on mg_test', []))


class Deploy(unittest.TestCase):
    """main() on temp addon folders; D.processes is replaced so no real process list is read"""
    ADDON = 'mg_test'

    def setUp(self):
        self.d = tempfile.mkdtemp(prefix='deploytest_')
        self.content = os.path.join(self.d, 'content'); self.game = os.path.join(self.d, 'game')
        self.rec = os.path.join(self.d, 'records'); self.tree = os.path.join(self.d, 'stage')
        self.live = os.path.join(self.content, self.ADDON)
        for p in (os.path.join(self.live, 'maps'), os.path.join(self.game, self.ADDON), os.path.join(self.tree, 'maps'),
                  os.path.join(self.tree, 'scripts')):
            os.makedirs(p)
        self.base = b'VMAP base the patches were made from'
        self.put(os.path.join(self.live, 'maps', 'mg_test.vmap'), self.base)
        self.put(os.path.join(self.tree, 'maps', 'mg_test.vmap'), b'VMAP patched')
        self.put(os.path.join(self.tree, 'scripts', 'a.txt'), b'new script')
        self.rows = []
        self._orig = D.processes
        D.processes = lambda: (list(self.rows), None)

    def tearDown(self):
        D.processes = self._orig
        shutil.rmtree(self.d, ignore_errors=True)

    @staticmethod
    def put(p, data):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as f: f.write(data)

    @staticmethod
    def get(p):
        with open(p, 'rb') as f: return f.read()

    def run_main(self, *extra):
        argv = ['--addon', self.ADDON, '--tree', self.tree, '--record-dir', self.rec, '--content', self.content, '--game', self.game,
                '--json', os.path.join(self.d, 'out', 'r.json')] + list(extra)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = D.main(argv)
        with open(os.path.join(self.d, 'out', 'r.json'), encoding='utf-8') as f:
            res = json.load(f)
        return code, out.getvalue(), res

    def live_map(self):
        return self.get(os.path.join(self.live, 'maps', 'mg_test.vmap'))

    def map_backups(self):
        b = os.path.join(self.live, 'backups')
        return [os.path.join(dp, f) for dp, _, fs in os.walk(b) for f in fs] if os.path.isdir(b) else []

    def test_hammer_edited_map_is_kept_rest_deploys(self):
        self.put(os.path.join(self.live, 'maps', 'mg_test.vmap'), b'VMAP saved in Hammer since')   # not the base any more
        code, out, res = self.run_main('--vmap-base', hashlib.sha256(self.base).hexdigest(), '--apply')
        self.assertEqual(code, 0, out)
        self.assertEqual(self.live_map(), b'VMAP saved in Hammer since')
        self.assertIn('KEPT', out)
        self.assertEqual([h['rel'] for h in res['held']], ['content/maps/mg_test.vmap'])
        self.assertEqual(self.get(os.path.join(self.live, 'scripts', 'a.txt')), b'new script')
        self.assertEqual(self.map_backups(), [])

    def test_strict_vmap_stops_everything(self):
        self.put(os.path.join(self.live, 'maps', 'mg_test.vmap'), b'VMAP saved in Hammer since')
        code, out, res = self.run_main('--vmap-base', hashlib.sha256(self.base).hexdigest(), '--strict-vmap', '--apply')
        self.assertEqual(code, 5, out)
        self.assertEqual(self.live_map(), b'VMAP saved in Hammer since')
        self.assertFalse(os.path.exists(os.path.join(self.live, 'scripts', 'a.txt')))
        self.assertFalse(os.path.isdir(self.rec) and any(f.endswith('.json') and '_deploy_' in f for f in os.listdir(self.rec)))

    def test_no_base_given_keeps_the_map(self):
        code, out, res = self.run_main('--apply')
        self.assertEqual(code, 0, out)
        self.assertEqual(self.live_map(), self.base)
        self.assertEqual(len(res['held']), 1)

    def test_base_by_sha_or_crc_is_replaced_after_a_backup(self):
        for key in (hashlib.sha256(self.base).hexdigest(), '%08x' % (zlib.crc32(self.base) & 0xffffffff)):
            self.put(os.path.join(self.live, 'maps', 'mg_test.vmap'), self.base)
            code, out, res = self.run_main('--vmap-base', key.upper(), '--apply')                  # hashes compare case-blind
            self.assertEqual(code, 0, out)
            self.assertEqual(self.live_map(), b'VMAP patched')
            self.assertEqual(res['held'], [])
            self.assertIn(self.base, [self.get(p) for p in self.map_backups()])
            self.assertTrue(all(os.sep + 'deploy_' in p for p in self.map_backups()))

    def test_what_the_last_deploy_wrote_is_replaced(self):
        code, out, _ = self.run_main('--vmap-base', hashlib.sha256(self.base).hexdigest(), '--apply')
        self.assertEqual(code, 0, out)
        self.put(os.path.join(self.tree, 'maps', 'mg_test.vmap'), b'VMAP patched again')
        code, out, res = self.run_main('--apply')                                                  # no base now: the record is enough
        self.assertEqual(code, 0, out)
        self.assertEqual(self.live_map(), b'VMAP patched again')
        self.assertIn('last deploy wrote', ' '.join(f['vmap_rule'] or '' for f in res['files']))

    def test_force_vmap_replaces_but_backs_up(self):
        self.put(os.path.join(self.live, 'maps', 'mg_test.vmap'), b'VMAP saved in Hammer since')
        code, out, _ = self.run_main('--force-vmap', '--apply')
        self.assertEqual(code, 0, out)
        self.assertEqual(self.live_map(), b'VMAP patched')
        self.assertIn(b'VMAP saved in Hammer since', [self.get(p) for p in self.map_backups()])

    def test_open_tools_game_holds_apply(self):
        for cl, want in ((CS2 + ' -tools -addon mg_test', 3), (CS2 + ' -tools', 3), ('', 3)):
            self.rows = [row(cl)]
            code, out, res = self.run_main('--vmap-base', hashlib.sha256(self.base).hexdigest(), '--apply')
            self.assertEqual(code, want, (cl, out))
            self.assertEqual(self.live_map(), self.base)
            self.assertFalse(os.path.exists(os.path.join(self.live, 'scripts', 'a.txt')))
        self.rows = [row(CS2 + ' -tools -addon mg_test')]
        code, out, _ = self.run_main('--vmap-base', hashlib.sha256(self.base).hexdigest())          # a dry run still reports
        self.assertEqual(code, 0)
        self.assertIn('would be HELD', out)
        code, out, _ = self.run_main('--vmap-base', hashlib.sha256(self.base).hexdigest(), '--apply', '--allow-open')
        self.assertEqual(code, 0, out)
        self.assertEqual(self.live_map(), b'VMAP patched')

    def test_other_addon_open_does_not_hold(self):
        self.rows = [row(CS2 + ' -tools -addon mg_test_2')]
        code, out, _ = self.run_main('--vmap-base', hashlib.sha256(self.base).hexdigest(), '--apply')
        self.assertEqual(code, 0, out)
        self.assertEqual(self.live_map(), b'VMAP patched')

    def test_lock_file_holds(self):
        lock = os.path.join(self.d, 'gen.lock'); self.put(lock, b'')
        code, out, _ = self.run_main('--lock', lock, '--apply')
        self.assertEqual(code, 4, out)
        self.assertFalse(os.path.exists(os.path.join(self.live, 'scripts', 'a.txt')))

    def test_dry_run_writes_nothing_but_the_json(self):
        code, out, _ = self.run_main('--vmap-base', hashlib.sha256(self.base).hexdigest())
        self.assertEqual(code, 0, out)
        self.assertEqual(self.live_map(), self.base)
        self.assertFalse(os.path.exists(os.path.join(self.live, 'scripts', 'a.txt')))
        self.assertFalse(os.path.exists(self.rec))

    def test_merge_sndevents_keeps_other_events(self):
        live = S.wrap([S.event_base_3d('theirs.base')])
        self.put(os.path.join(self.live, 'soundevents', 'soundevents_addon.vsndevts'), live.encode())
        self.put(os.path.join(self.tree, 'soundevents', 'soundevents_addon.vsndevts'),
                 S.wrap([S.event_3d('ours.beep', 'sounds/ours/beep.vsnd', 1000)]).encode())
        code, out, res = self.run_main('--merge-sndevents', 'ours', '--apply')
        self.assertEqual(code, 0, out)
        text = self.get(os.path.join(self.live, 'soundevents', 'soundevents_addon.vsndevts')).decode()
        self.assertEqual(sorted(S.event_names(text)), ['ours.beep', 'theirs.base'])
        self.assertIn('1 other events kept', ' '.join(g['note'] for g in res['generated']))


class SndMerge(unittest.TestCase):
    OURS = [S.event_3d('ours.a', 'sounds/ours/a.vsnd', 1500), S.event_csgo_music('ours.music', 'sounds/ours/m.vsnd')]

    def test_empty_template_is_a_complete_file(self):
        t = S.merge('', S.wrap(self.OURS), 'ours')
        self.assertTrue(t.startswith(S.KV3_HEAD))
        self.assertEqual(S.event_names(t), ['ours.a', 'ours.music'])
        self.assertIn(S.markers('ours')[0], t)

    def test_block_goes_after_the_root_brace_and_others_stay(self):
        tpl = S.wrap([S.event_base_3d('theirs.base'), S.event_base('theirs.one', 'theirs.base', 'sounds/t/1.vsnd')])
        t = S.merge(tpl, S.wrap(self.OURS), 'ours')
        self.assertEqual(S.event_names(t), ['ours.a', 'ours.music', 'theirs.base', 'theirs.one'])
        self.assertTrue(t.startswith(S.KV3_HEAD + '\n{\n\t' + S.markers('ours')[0]))

    def test_rerun_replaces_only_our_block(self):
        tpl = S.wrap([S.event_base_3d('theirs.base')])
        once = S.merge(tpl, S.wrap(self.OURS), 'ours')
        self.assertEqual(S.merge(once, S.wrap(self.OURS), 'ours'), once)                           # idempotent
        new = S.merge(once, S.wrap([S.event_3d('ours.b', 'sounds/ours/b.vsnd', 900)]), 'ours')
        self.assertEqual(S.event_names(new), ['ours.b', 'theirs.base'])
        self.assertEqual(new.count(S.markers('ours')[0]), 1)
        self.assertEqual(S.merge(new, once, 'ours'), once)                                          # an earlier merge result as events

    def test_another_tags_block_is_kept(self):
        tpl = S.merge(S.wrap([S.event_base_3d('theirs.base')]), S.wrap([S.event_3d('ours_two.x', 'sounds/x.vsnd', 500)]), 'ours_two')
        t = S.merge(tpl, S.wrap(self.OURS), 'ours')
        t = S.merge(t, S.wrap(self.OURS), 'ours')                                                  # 'ours' never takes 'ours_two'
        self.assertEqual(sorted(S.event_names(t)), ['ours.a', 'ours.music', 'ours_two.x', 'theirs.base'])
        self.assertIn(S.markers('ours_two')[0], t)

    def test_name_clash_outside_our_block_refuses(self):
        tpl = S.wrap([S.event_3d('ours.a', 'sounds/theirs/a.vsnd', 100)])
        with self.assertRaises(ValueError):
            S.merge(tpl, S.wrap(self.OURS), 'ours')

    def test_template_without_root_brace_refuses(self):
        with self.assertRaises(ValueError):
            S.merge('"x" = { }', S.wrap(self.OURS), 'ours')

    def test_bare_events_and_body_of(self):
        bare = '\n'.join(self.OURS)
        self.assertEqual(S.body_of(bare), bare)
        self.assertEqual(S.event_names(S.body_of(S.wrap(self.OURS))), ['ours.a', 'ours.music'])
        self.assertEqual(S.event_names(S.merge(S.wrap([S.event_base_3d('t.b')]), bare, 'ours')), ['ours.a', 'ours.music', 't.b'])

    def test_curve_shape(self):
        ev = S.event_3d('x.y', 'sounds/x.vsnd', 1000, full=0.25)
        self.assertIn('250.0, 1.00', ev); self.assertIn('1000.0, 0.00', ev)
        self.assertIn('volume_convar = "snd_menumusic_volume"', S.event_csgo_music('m', 's.vsnd'))
        self.assertNotIn('volume_convar', S.event_csgo_music('m', 's.vsnd', volume_convar=None))


if __name__ == '__main__':
    unittest.main()
