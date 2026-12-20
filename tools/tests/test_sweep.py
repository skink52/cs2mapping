"""sweep.py on a fake addon tree in a temp folder: map VPKs holding synthetic navs (test_navcheck.write_nav), a 3D skybox VPK, a test
addon, a skip-list addon, an empty nav and a VPK with no nav; navcheck and mapsanity runs, the table, --json, exit codes. No game files.

  python -m unittest discover -s tools/tests -p "test_sweep.py" -v
"""
import io, contextlib, json, os, shutil, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path.insert(0, TOOLS); sys.path.insert(0, HERE)
import sweep
import test_navcheck as TN
from s2fixtures import vpk_dir


class Sweep(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix='sweep_')
        cls.game = os.path.join(cls.tmp, 'game'); cls.content = os.path.join(cls.tmp, 'content')
        full = TN.write_nav()
        empty = TN.write_nav(areas=[], links={}, ladders=(), crouch=())
        cls.vpks = {('alpha', 'alpha'): {'maps/alpha.nav': full}, ('alpha', 'alpha_3dskybox'): {'maps/alpha_3dskybox.nav': full},
                    ('bravo', 'bravo'): {'maps/bravo.nav': empty}, ('charlie', 'charlie'): {'maps/charlie.vwrld_c': b'x'},
                    ('zz_test', 'zz_test'): {'maps/zz_test.nav': full}, ('secret_addon', 'secret'): {'maps/secret.nav': full}}
        for (addon, name), files in cls.vpks.items():
            d = os.path.join(cls.game, addon, 'maps'); os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, name + '.vpk'), 'wb') as f: f.write(vpk_dir(files))
        os.makedirs(os.path.join(cls.game, 'no_maps_addon'))
        cm = os.path.join(cls.content, 'alpha', 'maps'); os.makedirs(cm)
        import vmapedit as V
        m = V.Map(os.path.join(TOOLS, 'box_template.vmap'))
        m.new_entity('info_player_terrorist', [100, 100, 0], {})            # over area 1: on the main island
        m.new_entity('info_player_counterterrorist', [3032, 3032, 0], {})   # over area 4: the second island
        m.save(os.path.join(cm, 'alpha.vmap'))
        cls.skips = os.path.join(cls.tmp, 'skip.txt')
        with open(cls.skips, 'w', encoding='utf-8') as f: f.write('# local\nsecret*\n')
        cls.old = os.environ.get('CS2MAP_SWEEP_SKIP'); os.environ['CS2MAP_SWEEP_SKIP'] = cls.skips

    @classmethod
    def tearDownClass(cls):
        if cls.old is None: os.environ.pop('CS2MAP_SWEEP_SKIP', None)
        else: os.environ['CS2MAP_SWEEP_SKIP'] = cls.old
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def main(self, *args):
        buf, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
            rc = sweep.main(list(args) + ['--game-root', self.game, '--content-root', self.content, '--jobs', '2'])
        return rc, buf.getvalue(), err.getvalue()

    def test_enumeration(self):
        found, skipped = sweep.maps(self.game, self.content, skips=sweep.read_skips(self.skips))
        self.assertEqual([m['map'] for m in found], ['alpha', 'bravo', 'charlie'])
        self.assertTrue(found[0]['vmap'].endswith('alpha.vmap')); self.assertIsNone(found[1]['vmap'])
        why = {(s['addon'], s['map']): s['why'] for s in skipped}
        self.assertEqual(why, {('alpha', 'alpha_3dskybox'): '3D skybox', ('secret_addon', None): 'skip list', ('zz_test', None): 'test addon'})
        self.assertEqual([m['map'] for m in sweep.maps(self.game, self.content, include_tests=True)[0]], ['alpha', 'bravo', 'charlie', 'secret', 'zz_test'])
        self.assertEqual([m['map'] for m in sweep.maps(self.game, self.content, addons=['BRAVO'])[0]], ['bravo'])

    def test_skybox_and_test_names(self):
        for n in ('de_nuketown3dskty', 'mg_x_3d_skybox', 'ba_jail_keimusho3dskybox'): self.assertTrue(sweep.SKYBOX.search(n), n)
        self.assertFalse(sweep.SKYBOX.search('mg_3dmaze'))
        for n in ('testing', 'test', 'zz_hulltest', 'clothtest_jig1', 'tw_weapontest', 'cs_script_demo'): self.assertTrue(sweep.TEST.search(n), n)
        for n in ('mg_trenchwarfare', 'mg_monsoon', 'ttt_terrortrain', 'cs16_dust2'): self.assertFalse(sweep.TEST.search(n), n)

    def test_navcheck_table(self):
        rc, out, err = self.main('navcheck')
        self.assertEqual(rc, 1)                                   # alpha's off-island spawn, bravo's empty nav, charlie's missing nav
        self.assertIn('# navcheck sweep: 3 maps (0 exit 0, 2 exit 1, 1 could not run); 3 skipped', out)
        self.assertIn('Empty nav (0 areas), 1: bravo', out)
        self.assertIn('| alpha | 4 | 2 (main 3) | 1 | 1 | 1 | 1 (1 with a missing end) | 1 |', out)
        self.assertIn('charlie (charlie): exit 2', out); self.assertIn('has no maps/*.nav', out)
        self.assertNotIn(self.game, out)                          # paths shortened to the file name
        self.assertIn('[3/3]', err)

    def test_navcheck_json(self):
        rc, out, _ = self.main('navcheck', '--json', '--addons', 'alpha', '--lobby', 'alpha')
        self.assertEqual(rc, 0)                                   # --lobby: the off-island spawn is a warning
        d = json.loads(out)
        self.assertEqual(d['level'], 'untested'); self.assertIs(d['manual_check_required'], True)
        self.assertEqual(d['totals']['maps'], 1); self.assertEqual(d['totals']['with_nav'], 1)
        r = d['maps'][0]
        self.assertEqual(r['report']['summary']['areas'], 4); self.assertTrue(r['vmap'])
        self.assertEqual([p['ok'] for p in r['report']['summary']['placed']], [True, False])   # --vmap was passed

    def test_mapsanity_needs_vmap(self):
        rc, out, _ = self.main('mapsanity', '--json')
        d = json.loads(out)
        self.assertEqual([m['map'] for m in d['maps']], ['alpha'])
        self.assertIn({'addon': 'bravo', 'map': 'bravo', 'why': 'no source vmap'}, d['skipped'])
        self.assertEqual(d['maps'][0]['report']['level'], 'untested')

    def test_extra_args_and_errors(self):
        self.assertEqual(sweep.command('navcheck', {'vpk': 'a.vpk', 'vmap': None, 'map': 'a'}, {'a'}, ['--min-areas', '9'])[2:],
                         ['a.vpk', '--lobby', '--json', '--min-areas', '9'])
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            self.assertEqual(sweep.main(['navcheck', '--game-root', os.path.join(self.tmp, 'nope'), '--content-root', self.content]), 2)
            self.assertEqual(sweep.main(['navcheck', '--game-root', self.game, '--content-root', self.content, '--addons', 'none_such']), 2)
        with contextlib.redirect_stderr(buf), self.assertRaises(SystemExit):
            sweep.main(['nosuchchecker'])


if __name__ == '__main__':
    unittest.main()
