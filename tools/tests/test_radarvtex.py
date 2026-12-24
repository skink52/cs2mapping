"""Radars are lossless (skink52's rule, 24 Dec 2026): radarvtex.py's text and check, radarfix.py's correction, comparison and dry run,
release.py's gate and ci/check_repo.py's `radar` check, each against the old state (BC7, limited to 1024; a .psd with no .vtex).
No game files, no CS2.

  python -m unittest discover -s tools/tests -p "test_radarvtex.py" -v
"""
import contextlib, io, os, shutil, struct, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from PIL import Image
import radar, radarfix, radarvtex as R

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PIC = R.DIR + '/m_radar_psd.png'
OLD = R.text(PIC, 1024, 'BC7')                     # what radar.py, monsoon and trenchwarfare wrote until 24 Dec 2026


def vtex_c(a, fmt=28):
    """a compiled texture of our own: resource header, DATA block, one mip stored as it is"""
    h, w = a.shape[:2]; data = struct.pack('<HH4fHHHBBIII', 1, 8, 0, 0, 0, 0, w, h, 1, fmt, 1, 0, 0, 0)
    px = a[..., [2, 1, 0, 3]] if fmt == 28 else a
    return struct.pack('<IHHII', 28 + len(data), 12, 1, 8, 1) + struct.pack('<4sII', b'DATA', 8, len(data)) + data + px.tobytes()


class Radar(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.root, True)
        self.addons = os.path.join(self.root, 'content', 'csgo_addons'); self.content = os.path.join(self.addons, 'm')
        self.d = os.path.join(self.content, *R.DIR.split('/')); os.makedirs(self.d)
        self.g = os.path.join(self.root, 'game', 'csgo_addons', 'm', *R.DIR.split('/')); os.makedirs(self.g)

    def picture(self, n=16, name='m_radar_psd.png', alpha=True):
        a = np.random.RandomState(1).randint(0, 256, (n, n, 4)).astype(np.uint8)
        if not alpha: a[..., 3] = 255
        Image.fromarray(a, 'RGBA').save(os.path.join(self.d, name)); return a

    def put(self, name, text):
        with open(os.path.join(self.d, name), 'w', newline='\n') as f: f.write(text)

    def run_fix(self, *a):
        out = io.StringIO()
        with contextlib.redirect_stdout(out): code = radarfix.main(['--addons', self.addons, *a])
        return code, out.getvalue()

    def test_what_we_write_is_lossless(self):
        for n in (1024, 2048, 3000): self.assertEqual(R.problems(R.text(PIC, n), n), [])
        self.assertIn('"m_nOutputMaxDimension" "int" "2048"', R.text(PIC, 2048))

    def test_the_old_state_fails(self):
        self.assertIn('BC7 loses quality', ' '.join(R.problems(OLD, 1024)))
        for bad, why in ((R.text(PIC, 1024, 'DXT5'), 'DXT5'), (R.text(PIC, 1024).replace('"bool" "1"', '"bool" "0"'), 'm_bNoLod'),
                         (R.text(PIC, 1024).replace('"m_algorithm" "string" ""', '"m_algorithm" "string" "Box"'), 'mips'), ('', 'm_outputFormat')):
            self.assertIn(why, ' '.join(R.problems(bad, 1024)))
        self.assertIn('shrinks the 2048 px picture', ' '.join(R.problems(R.text(PIC, 1024), 2048)))       # lossless format, limited size
        self.assertEqual(R.problems(R.text(PIC, 0), 3000), [])                                            # 0 = no limit (compiled at 3000)

    def test_addon_folder(self):
        self.picture(2048); self.put('m_radar_psd.vtex', OLD); n, p = R.check(self.content)
        self.assertEqual((n, len(p)), (1, 2)); self.put('m_radar_psd.vtex', R.text(PIC, 2048)); self.assertEqual(R.check(self.content), (1, []))
        self.assertEqual(R.check(self.root), (0, []))

    def test_psd_without_vtex(self):
        with open(os.path.join(self.d, 'x_radar.psd'), 'wb') as f: f.write(b'8BPS' + struct.pack('>H6xHIIHH', 1, 3, 32, 48, 8, 3))
        self.assertEqual(R.size_of(os.path.join(self.d, 'x_radar.psd')), (48, 32)); self.assertIn('no .vtex', R.check(self.content)[1][0][1])
        R.save(self.content, 'x', Image.new('RGB', (48, 48))); self.assertEqual(R.check(self.content), (1, []))
        self.assertIn('one step off', ' '.join(R.problems(R.text(R.DIR + '/x_radar.psd', 48), 48)))
        s = os.path.join(self.content, 'panorama', 'styles', 'custom_game'); os.makedirs(s); css = '.p { background-image: url("file://{images}/overheadmaps/%s"); }'
        for name, bad in (('x_radar.psd', 1), ('x_radar_psd.vtex', 0)):
            with open(os.path.join(s, 'hud.css'), 'w') as f: f.write(css % name)
            self.assertEqual(len(R.check(self.content)[1]), bad)

    def test_stage_c_radar_uses_it(self):
        self.assertNotIn('VTEX', open(radar.__file__, encoding='utf-8').read().split('def write_image', 1)[1].split('if zsplit', 1)[0])
        self.assertIn('BC7', radar.VTEX)                                            # the small effect textures stay as they were

    def test_corrected_changes_only_what_costs_quality(self):
        self.assertEqual(radarfix.corrected(OLD, 1024), R.text(PIC, 1024)); self.assertEqual(radarfix.corrected(OLD, 2048), R.text(PIC, 2048))
        odd = OLD.replace('SheetTexture', 'InputTexture0').replace('\n', '\r\n')
        self.assertEqual(radarfix.corrected(odd, 1024), odd.replace('BC7', 'BGRA8888'))

    def test_compare_every_pixel_and_alpha(self):
        a = self.picture(); pic = os.path.join(self.d, 'm_radar_psd.png'); c = os.path.join(self.g, 'm_radar_psd.vtex_c')
        for fmt in (28, 4):
            open(c, 'wb').write(vtex_c(a, fmt)); self.assertEqual(radarfix.compare(c, pic), (True, 'identical'))
        b = a.copy(); b[3, 3, 3] ^= 1; open(c, 'wb').write(vtex_c(b)); self.assertFalse(radarfix.compare(c, pic)[0])
        open(c, 'wb').write(vtex_c(a[:8, :8])); self.assertIn('compiled at 8x8', radarfix.compare(c, pic)[1])

    def test_dry_run_writes_nothing(self):
        self.picture(); self.put('m_radar_psd.vtex', OLD); code, out = self.run_fix()
        self.assertEqual(code, 0); self.assertIn('would correct the .vtex', out)
        self.assertEqual(open(os.path.join(self.d, 'm_radar_psd.vtex')).read(), OLD); self.assertEqual(self.run_fix('--verify')[0], 1)

    def test_apply_backs_up_and_puts_back(self):
        a = self.picture(); self.put('m_radar_psd.vtex', OLD); c = os.path.join(self.g, 'm_radar_psd.vtex_c'); open(c, 'wb').write(b'old')
        keep = os.path.join(self.root, 'keep'); procs, comp, head = radarfix.processes, radarfix.compile_one, radarfix.header
        self.addCleanup(lambda: [setattr(radarfix, k, v) for k, v in (('processes', procs), ('compile_one', comp), ('header', head))])
        radarfix.header = lambda p: 'x'; cmp_ = radarfix.compare
        self.addCleanup(setattr, radarfix, 'compare', cmp_)
        radarfix.compare = lambda v, p: (False, 'old') if open(v, 'rb').read() in (b'old', b'broken') else cmp_(v, p)
        radarfix.processes = lambda: [('cs2.exe', '-tools -addon m -vconport 1')]
        self.assertIn('SKIPPED', self.run_fix('--apply', '--backup', keep)[1]); radarfix.processes = lambda: [('vrad3.exe', '')]
        self.assertEqual(self.run_fix('--apply', '--backup', keep)[0], 2); radarfix.processes = lambda: []
        radarfix.compile_one = lambda p, log: open(c, 'wb').write(b'broken')
        code, out = self.run_fix('--apply', '--backup', keep); self.assertEqual(code, 1); self.assertIn('FAILED', out)
        self.assertEqual(open(c, 'rb').read(), b'old'); self.assertEqual(open(os.path.join(self.d, 'm_radar_psd.vtex')).read(), OLD)
        radarfix.compile_one = lambda p, log: open(c, 'wb').write(vtex_c(a))
        code, out = self.run_fix('--apply', '--backup', keep); self.assertEqual(code, 0, out); self.assertIn('OK identical', out)
        self.assertEqual(R.check(self.content), (1, [])); self.assertEqual(open(os.path.join(keep, 'm', 'content', *R.DIR.split('/'), 'm_radar_psd.vtex')).read(), OLD)
        self.assertIn('0 made lossless', self.run_fix('--apply', '--backup', keep)[1])          # a second run finds nothing to do

    def test_psd_becomes_png_and_the_css_follows(self):
        a = self.picture(16, 'x.png', False); os.remove(os.path.join(self.d, 'x.png')); s = os.path.join(self.content, 'panorama', 'styles', 'custom_game'); os.makedirs(s)
        with open(os.path.join(self.d, 'm_radar.psd'), 'wb') as f:
            f.write(b'8BPS' + struct.pack('>H6xHIIHH', 1, 3, 16, 16, 8, 3) + bytes(14) + b''.join(a[..., i].tobytes() for i in range(3)))
        c = os.path.join(self.g, 'm_radar_psd.vtex_c'); hud = os.path.join(s, 'hud.css'); text = '.p { background-image: url("file://{images}/overheadmaps/m_radar.psd"); }\r\n'
        with open(hud, 'w', newline='') as f: f.write(text)
        gs = os.path.join(self.root, 'game', 'csgo_addons', 'm', 'panorama', 'styles', 'custom_game'); os.makedirs(gs)
        def compiler(p, log):
            if p.endswith('.vtex'): radarfix.write(c, vtex_c(a))
            else: radarfix.write(os.path.join(gs, 'hud.vcss_c'), b's2r://panorama/images/overheadmaps/m_radar_psd.vtex')
            return 0
        for k, v in (('processes', lambda: []), ('compile_one', compiler)): self.addCleanup(setattr, radarfix, k, getattr(radarfix, k)); setattr(radarfix, k, v)
        code, out = self.run_fix('--apply', '--backup', os.path.join(self.root, 'keep')); self.assertEqual(code, 0, out); self.assertIn('also after hud.css', out)
        with open(hud, newline='') as f: self.assertEqual(f.read(), text.replace('m_radar.psd', 'm_radar_psd.vtex'))
        self.assertEqual(R.check(self.content), (1, [])); self.assertEqual(self.run_fix('--verify')[0], 0)

    def test_busy(self):
        self.assertIsNone(radarfix.busy('mg_a', [('cs2.exe', '-tools -addon mg_ab')])); self.assertTrue(radarfix.busy('mg_a', [('cs2.exe', '-tools')]))
        self.assertTrue(radarfix.busy('mg_a', [('resourcecompiler.exe', '-i c:/x/mg_a/maps/mg_a.vmap')])); self.assertIsNone(radarfix.busy('mg_a', [('cs2.exe', '-dedicated')]))


@unittest.skipUnless(os.path.isdir(os.path.join(REPO, 'ci')), 'the PC copy has no ci')
class RepoCheck(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, os.path.join(REPO, 'ci'))
        import check_repo; self.C = check_repo

    def test_old_state_fails(self):
        self.assertEqual(len(self.C.radar_text_problems('projects/x/tools/make_radar.py', "VTEX = '''" + OLD + "'''\n")), 1)
        self.assertEqual(len(self.C.radar_text_problems('projects/x/tools/make_radar.py', "VTEX = '''" + OLD.split('"m_vClamp"')[0] + "'''\n")), 2)
        self.assertEqual(len(self.C.radar_text_problems('a/panorama/images/overheadmaps/m_radar_psd.vtex', OLD)), 1)
        for w in ("write_psd(os.path.join(path, MAP + '_radar.psd'), img)\n", "PRELOAD = [('CsPreR', 'overheadmaps/%s_radar.psd' % MAPNAME)]\n",
                  "url = f'overheadmaps/{MAP}_radar.psd'\n", "c.write('panorama/images/overheadmaps/%s_radar_psd.vtex' % m, radar.VTEX % dict(map=m))\n"):
            self.assertEqual(len(self.C.radar_text_problems('projects/x/tools/hud.py', w)), 1)

    def test_new_state_passes(self):
        self.assertEqual(self.C.radar_text_problems('x.py', "'''" + R.text(PIC, 1024) + "'''"), [])
        self.assertEqual(self.C.radar_text_problems('x.py', "radarvtex.save(OUT, MAP, img)\nP = 'overheadmaps/%s_radar_psd.vtex' % MAP\n"), [])
        self.assertEqual(self.C.radar_text_problems('x.py', OLD.replace(R.DIR, 'materials/glow')), [])      # not a radar


if __name__ == '__main__': unittest.main()
