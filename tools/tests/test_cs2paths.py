"""tools/cs2paths.py (the settings file) and `cs2mapping.py init` / `doctor`'s download hints.

  python -m unittest discover -s tools/tests -p "test_cs2paths.py" -v
"""
import contextlib, io, os, shutil, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cs2mcp_fixtures as _F; _F.need_repo('cs2mapping.py')   # the PC copy has no cs2mapping.py
from unittest import mock
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(REPO, 'tools'), REPO]
import cs2paths, cs2mapping

ENVS = [k[1] for k in cs2paths.KEYS] + ['CS2MAPPING_CONFIG']


class Paths(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.file = os.path.join(self.tmp, 'cs2mapping.toml')
        self.env = mock.patch.dict(os.environ, {k: v for k, v in os.environ.items() if k not in ENVS}, clear=True)
        self.env.start()
        os.environ['CS2MAPPING_CONFIG'] = self.file

    def tearDown(self):
        self.env.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_no_file_gives_todays_defaults(self):
        os.environ['CS2MAPPING_CONFIG'] = 'none'
        r = cs2paths.resolve(detect=False)
        self.assertEqual(r['cs2_root']['value'], cs2paths.CS2_DEFAULT)
        self.assertEqual(r['source1']['value'], r'C:\source1')
        self.assertEqual(r['workspace']['value'], os.path.join(r'C:\source1', 'cs2port'))
        self.assertTrue(all(v['source'] == 'default' for v in r.values()))

    def test_precedence_argument_env_file_default(self):
        cs2paths.write(self.file, {'source1': r'D:\file_s1', 'cs2_root': r'D:\file_cs2'})
        os.environ['CS2_ROOT'] = r'E:\env_cs2'
        r = cs2paths.resolve(detect=False)
        self.assertEqual((r['cs2_root']['value'], r['cs2_root']['source']), (r'E:\env_cs2', 'env CS2_ROOT'))
        self.assertEqual(r['source1']['value'], r'D:\file_s1'); self.assertTrue(r['source1']['source'].startswith('file '))
        self.assertEqual(r['workspace']['value'], os.path.join(r'D:\file_s1', 'cs2port'))       # defaults follow the file's source1
        r = cs2paths.resolve({'cs2_root': r'F:\arg'}, detect=False)
        self.assertEqual((r['cs2_root']['value'], r['cs2_root']['source']), (r'F:\arg', 'argument'))

    def test_written_file_reads_back_with_both_readers(self):
        vals = {'cs2_root': r'C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive',
                'source1': r"D:\it's here", 'steamcmd': 'D:/steamcmd'}
        text = cs2paths.write(self.file, vals)
        self.assertEqual(cs2paths._parse_toml(text)['paths'], vals)
        self.assertEqual(cs2paths.file_values(self.file)[1], vals)
        self.assertIn('# workspace = ', text)                      # unset keys stay, commented out at their default

    def test_export_env_fills_only_unset_variables(self):
        cs2paths.write(self.file, {'cs2_root': r'D:\cs2', 'source1': r'D:\s1'})
        env = {'CS2_ROOT': r'E:\already'}
        done = cs2paths.export_env(environ=env)
        self.assertEqual(done, ['CS2MAP_SOURCE1'])
        self.assertEqual(env, {'CS2_ROOT': r'E:\already', 'CS2MAP_SOURCE1': r'D:\s1'})

    def test_broken_file_does_not_stop_export(self):
        with open(self.file, 'w') as f: f.write('[paths]\ncs2_root = unquoted path\n')
        err = io.StringIO()
        with contextlib.redirect_stderr(err): self.assertEqual(cs2paths.export_env(environ={}), [])
        self.assertIn('not read', err.getvalue())

    def test_library_folders(self):
        vdf = '''"libraryfolders"
{
	"0"
	{
		"path"		"C:\\\\Program Files (x86)\\\\Steam"
		"apps"
		{
			"228980"		"1"
		}
	}
	"1"
	{
		"path"		"D:\\\\SteamLibrary"
		"apps"
		{
			"730"		"40000000000"
		}
	}
}'''
        libs = cs2paths.library_folders(vdf)
        self.assertEqual(libs, [(r'C:\Program Files (x86)\Steam', {'228980'}), (r'D:\SteamLibrary', {'730'})])

    def test_init_writes_without_a_console_and_keeps_a_different_file(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), mock.patch.object(cs2paths, 'detect_cs2', return_value=r'D:\Steam\CS2'):
            rc = cs2mapping.init(self.file, sets=['steamcmd=D:\\steamcmd'])
        self.assertEqual(rc, 0)
        vals = cs2paths.file_values(self.file)[1]
        self.assertEqual(vals, {'cs2_root': r'D:\Steam\CS2', 'steamcmd': r'D:\steamcmd'})   # defaults stay commented out
        with contextlib.redirect_stdout(io.StringIO()), mock.patch.object(cs2paths, 'detect_cs2', return_value=None):
            self.assertEqual(cs2mapping.init(self.file, sets=['source1=D:\\other']), 1)
            self.assertEqual(cs2paths.file_values(self.file)[1], vals)                        # not overwritten
            self.assertEqual(cs2mapping.init(self.file, sets=['source1=D:\\other'], force=True), 0)
        self.assertEqual(cs2paths.file_values(self.file)[1]['source1'], r'D:\other')
        self.assertEqual(cs2paths.file_values(self.file)[1]['cs2_root'], r'D:\Steam\CS2')    # kept from the old file

    def test_init_one_drive_by_default_offload_optional(self):
        with contextlib.redirect_stdout(io.StringIO()) as out, mock.patch.object(cs2paths, 'detect_cs2', return_value=None):
            self.assertEqual(cs2mapping.init(self.file), 0)
        self.assertNotIn('backups', cs2paths.file_values(self.file)[1])              # default: next to the workspace, same drive
        self.assertIn('one drive', out.getvalue())
        with contextlib.redirect_stdout(io.StringIO()), mock.patch.object(cs2paths, 'detect_cs2', return_value=None):
            self.assertEqual(cs2mapping.init(self.file, offload=r'E:\cs2_offload', force=True), 0)
        self.assertEqual(cs2paths.file_values(self.file)[1]['backups'], os.path.join(r'E:\cs2_offload', 'map_backups'))

    def test_init_rejects_unknown_key(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cs2mapping.init(self.file, sets=['nope=1']), 2)
        self.assertFalse(os.path.exists(self.file))

    def test_doctor_names_a_download_and_a_folder_for_what_is_missing(self):
        s1 = os.path.join(self.tmp, 's1'); os.makedirs(os.path.join(s1, 'cs2port'))
        cs2paths.write(self.file, {'cs2_root': os.path.join(self.tmp, 'no_cs2'), 'source1': s1, 's2v_cli': os.path.join(self.tmp, 'x.exe')})
        rep = cs2mapping.doctor()
        self.assertFalse(rep['ok'])
        fx = {f['what']: f for f in rep['fixes']}
        self.assertIn('bspsrc-windows.zip', fx['bspsource']['get']); self.assertEqual(fx['bspsource']['put_it_in'], os.path.join(s1, 'bspsrc-windows'))
        self.assertIn('cli-windows-x64.zip', fx['s2v_cli']['get']); self.assertFalse(fx['s2v_cli']['required'])
        self.assertIn('cs2_root', fx); self.assertTrue(fx['cs2_root']['required'])
        self.assertEqual(rep['paths']['source1']['from'], 'file ' + self.file)
        reqs = [f['required'] for f in rep['fixes']]
        self.assertEqual(reqs, sorted(reqs, reverse=True))                                    # what blocks porting first
        out = io.StringIO()
        with contextlib.redirect_stdout(out): cs2mapping.show(rep)
        self.assertIn('How to get what is missing', out.getvalue())


if __name__ == '__main__':
    unittest.main()
