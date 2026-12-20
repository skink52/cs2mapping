"""The --json report contract of docs/reference/compatibility.md (Machine-readable reports): every map checker's --json object carries
"level" and "manual_check_required". Each checker runs as a subprocess on a copy of tools/box_template.vmap in a temp addon tree
(navcheck on a synthetic .nav); fgdcheck and mapcheck need CS2's FGDs and skip without them. Also mapcheck's CLI: --help, exit codes,
no FGDs found.

  python -m unittest discover -s tools/tests -p "test_report_contract.py" -v
"""
import json, os, shutil, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path.insert(0, TOOLS); sys.path.insert(0, HERE)
import fgdcat, vmapedit as V

HAVE_FGD = bool(fgdcat.fgd_paths())
VMAP_CHECKERS = ['perfcheck', 'visualcheck', 'reach', 'release', 'csgocompat', 'mapsanity']
EXTRA = {'perfcheck': ['--no-cache'], 'reach': ['--no-cache']}


def run(args, env=None):
    e = dict(os.environ); e.update(env or {})
    return subprocess.run([sys.executable] + args, capture_output=True, text=True, encoding='utf-8', errors='replace', env=e, timeout=300)


class Contract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix='report_contract_')
        md = os.path.join(cls.tmp, 'content', 'csgo_addons', 'contract_addon', 'maps'); os.makedirs(md)
        cls.vmap = os.path.join(md, 'contract_addon.vmap')
        shutil.copy(os.path.join(TOOLS, 'box_template.vmap'), cls.vmap)
        os.makedirs(os.path.join(cls.tmp, 'game', 'csgo_addons', 'contract_addon', 'maps'))
        cls.env = {'CS2MAP_CACHE': os.path.join(cls.tmp, 'cache.json')}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def check(self, args):
        r = run(args, self.env)
        self.assertIn(r.returncode, (0, 1), '%s: exit %d %s' % (args[0], r.returncode, r.stderr[-400:]))
        d = json.loads(r.stdout)
        self.assertEqual(d.get('level'), 'untested', args[0])
        self.assertIs(d.get('manual_check_required'), True, args[0])
        return d

    def test_vmap_checkers(self):
        for c in VMAP_CHECKERS:
            with self.subTest(checker=c):
                self.check([os.path.join(TOOLS, c + '.py'), self.vmap, '--json'] + EXTRA.get(c, []))

    def test_navcheck(self):
        import test_navcheck as TN
        nav = os.path.join(self.tmp, 'contract.nav')
        with open(nav, 'wb') as f: f.write(TN.write_nav())
        self.check([os.path.join(TOOLS, 'navcheck.py'), nav, '--json'])

    @unittest.skipUnless(HAVE_FGD, 'CS2 not installed (fgdcheck and mapcheck read its FGDs)')
    def test_fgd_checkers(self):
        for c in ('fgdcheck', 'mapcheck'):
            with self.subTest(checker=c):
                self.check([os.path.join(TOOLS, c + '.py'), self.vmap, '--json'] + (['--no-assets'] if c == 'fgdcheck' else []))


def fake_cs2(root):
    """a CS2 folder with one tiny core .fgd: func_button with an output, logic_relay with an input"""
    d = os.path.join(root, 'game', 'core'); os.makedirs(d)
    with open(os.path.join(d, 'base.fgd'), 'w', encoding='utf-8') as f:
        f.write('@PointClass = logic_relay : "relay"\n[\n\tinput Trigger(void) : ""\n\toutput OnTrigger(void) : ""\n]\n'
                '@SolidClass = func_button : "button"\n[\n\toutput OnPressed(void) : ""\n]\n'
                '@SolidClass = worldspawn : "world"\n[\n]\n')
    return root


class MapcheckCLI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix='mapcheck_cli_')
        cls.cs2 = fake_cs2(os.path.join(cls.tmp, 'cs2'))
        cls.clean = os.path.join(cls.tmp, 'clean.vmap'); shutil.copy(os.path.join(TOOLS, 'box_template.vmap'), cls.clean)
        import watervol, dmx
        m = V.Map(watervol.TEMPLATE); dmx.geta(m.E[m.world], b'children')[2] = []
        b = m.new_entity('func_button', [0, 0, 0], {'targetname': 'btn'})
        m.new_entity('logic_relay', [0, 0, 0], {'targetname': 'relay'})
        m.add_conn(b, 'OnPressed', 'relay', 'Trigger')
        m.add_conn(b, 'OnPressed', 'nothing_called_this', 'Trigger')        # dangling
        cls.dirty = os.path.join(cls.tmp, 'dirty.vmap'); m.save(cls.dirty)
        cls.py = os.path.join(TOOLS, 'mapcheck.py')

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_help(self):
        r = run([self.py, '--help'])
        self.assertEqual(r.returncode, 0); self.assertIn('--json', r.stdout)

    def test_usage_error(self):
        self.assertEqual(run([self.py]).returncode, 2)

    def test_no_fgds_is_not_clean(self):
        r = run([self.py, self.clean], {'CS2_ROOT': os.path.join(self.tmp, 'missing')})
        self.assertEqual(r.returncode, 2); self.assertIn('no .fgd files', r.stderr); self.assertNotIn('summary', r.stdout)
        self.assertEqual(run([self.py, self.clean, '--cs2', os.path.join(self.tmp, 'missing')]).returncode, 2)

    def test_unreadable_map(self):
        r = run([self.py, os.path.join(self.tmp, 'nope.vmap'), '--cs2', self.cs2])
        self.assertEqual(r.returncode, 2); self.assertIn('cannot read', r.stderr)

    def test_clean_exit_0(self):
        r = run([self.py, self.clean, '--cs2', self.cs2])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr); self.assertIn('summary\t0 excluded', r.stdout)

    def test_dangling_exit_1_and_json(self):
        r = run([self.py, self.dirty, '--cs2', self.cs2, '--json'])
        self.assertEqual(r.returncode, 1, r.stderr)
        d = json.loads(r.stdout)
        self.assertEqual(d['counts']['dangling'], 1); self.assertEqual(d['remaining'], 1)
        self.assertEqual(d['level'], 'untested'); self.assertIs(d['manual_check_required'], True)
        self.assertEqual(d['fgd_files'], 1)
        self.assertEqual([f['kind'] for f in d['findings']], ['dangling'])

    def test_cs2_root_from_settings_file(self):
        """fgdcat.cs2_root() (and so mapcheck) follows cs2mapping.toml's cs2_root when CS2_ROOT is unset"""
        cfg = os.path.join(self.tmp, 'cs2mapping.toml')
        with open(cfg, 'w', encoding='utf-8') as f: f.write('[paths]\ncs2_root = %s\n' % json.dumps(self.cs2))
        env = {'CS2MAPPING_CONFIG': cfg, 'CS2_ROOT': ''}
        r = run(['-c', 'import sys; sys.path.insert(0, %r); import fgdcat; print(fgdcat.cs2_root())' % TOOLS], env)
        self.assertEqual(os.path.normcase(r.stdout.strip()), os.path.normcase(self.cs2), r.stderr)
        self.assertEqual(run([self.py, self.clean], env).returncode, 0)

    def test_fix_writes_and_exits_0(self):
        out = os.path.join(self.tmp, 'fixed.vmap')
        r = run([self.py, self.dirty, out, '--cs2', self.cs2])
        self.assertEqual(r.returncode, 0, r.stderr)          # autoport treats a non-zero fix run as a failed step
        self.assertIn('1 dangling outputs removed', r.stdout); self.assertTrue(os.path.exists(out))
        self.assertEqual(run([self.py, out, '--cs2', self.cs2]).returncode, 0)


if __name__ == '__main__':
    unittest.main()
