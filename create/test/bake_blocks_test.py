"""create/bake_blocks.py with a script that is still being written (AI-generated code).

    python create/test/bake_blocks_test.py            about 15 s, needs numpy; makes its files in a temp folder
"""
import os, subprocess, sys, tempfile, time, unittest
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import bake_blocks as bb

TOOL = os.path.join(os.path.dirname(os.path.abspath(bb.__file__)), 'bake_blocks.py')


def script(probes=46, end='exit 0'):
    """the shape of the compiler's script-gpu.vrad3 at 2048 (Dec 2026): lightmap, run list of the probe volumes, their routines, ending"""
    t = ['gpu_init', 'lightmap_image_gpu 2048 2048 1024', '', 'run compute_all_lightmap_blocks', 'run process_all_lightmap_blocks', '',
         'process_all_lightmap_blocks:', '    lightmap_image_encode_ahd', '    done', '', 'compute_all_lightmap_blocks:', '    timer_start']
    for k in range(4): t += ['    lightmap_load_block_gpu lightmap_info.dat %d' % k, '    lightmap_compute_block_gpu 1024 4096 0.025']
    t += ['    done', '', 'lpv_type ambient_cube'] + ['run compute_lpv_%d' % (549312000 + k) for k in range(probes)] + ['']
    for k in range(probes): t += ['compute_lpv_%d:' % (549312000 + k), '    lpv_cells 9 8 20'] + ['    print ....%d' % i for i in range(11)] + ['    done', '']
    return '\r\n'.join(t + ['lpv_free_memory', '', '// HACK! Avoid cleanup', end]) + '\r\n'


class Whole(unittest.TestCase):
    def test_every_cut_is_seen(self):
        s = script()
        self.assertTrue(bb.whole(s)); self.assertEqual(bb.missing(s), [])
        for n in range(0, len(s.rstrip()), 7): self.assertFalse(bb.whole(s[:n]), n)

    def test_other_ending_needs_rest(self):
        s = script(end='quit'); self.assertFalse(bb.whole(s, 0.5)); self.assertTrue(bb.whole(s, 2)); self.assertFalse(bb.whole(s[:-4], 9))

    def test_cut_script_stays_as_it_is(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'script-gpu.vrad3'); half = script()[:9000].encode()
            with open(p, 'wb') as f: f.write(half)
            self.assertIsNone(bb.fix(p, 512, 60))
            with open(p, 'rb') as f: self.assertEqual(f.read(), half)


class Beside(unittest.TestCase):
    def run_beside(self, pieces, pause):
        with tempfile.TemporaryDirectory() as d:
            np.arange(2048 * 2048, dtype='<u4').tofile(os.path.join(d, 'lightmap_info.dat')); p = os.path.join(d, 'script-gpu.vrad3')
            h = subprocess.Popen([sys.executable, TOOL, d], stdout=subprocess.PIPE, text=True)
            try:
                h.stdout.readline(); data = script().encode(); n = len(data) // pieces + 1
                with open(p, 'wb') as f:
                    for i in range(0, len(data), n): f.write(data[i:i + n]); f.flush(); time.sleep(pause)
                line = h.stdout.readline(); time.sleep(0.2)
            finally: h.terminate(); h.wait(); h.stdout.close()
            with open(p, encoding='utf-8', newline='') as f: got = f.read()
            self.assertIn('rewritten', line); self.assertEqual(got, bb.rewrite(script(), 512)[0]); self.assertEqual(bb.missing(got), [])
            self.assertEqual(os.path.getsize(os.path.join(d, 'lightmap_info_512.dat')), 2048 * 2048 * 4)

    def test_written_at_once(self): self.run_beside(1, 0)
    def test_written_in_pieces(self): self.run_beside(12, 0.03)
    def test_written_slowly(self): self.run_beside(4, 1.2)


if __name__ == '__main__': unittest.main()
