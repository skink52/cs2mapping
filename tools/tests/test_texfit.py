"""create/vmesh.py face texture fitting (fit_face_params, tex_axes / scale / shift, uv_mismatch) and create/texsize.py lookups.

Synthetic faces and temp folders only: no CS2, no map content. pak01 is switched off (TEXSIZE_NO_PAK) and the cache goes to a temp file.

  python -m unittest discover -s tools/tests -p "test_texfit.py" -v
"""
import json, math, os, random, shutil, struct, sys, tempfile, unittest
os.environ['TEXSIZE_NO_PAK'] = '1'
_CACHE_DIR = tempfile.mkdtemp(prefix='texfit_cache_')
os.environ['TEXSIZE_CACHE'] = os.path.join(_CACHE_DIR, 'texsize.json')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cs2mcp_fixtures as F
F.need_create()
import numpy as np


def with_create(fn):
    """run fn with create/ first on the path and create/dmx.py as dmx (other tests hold tools/dmx.py under that name; as in
    test_primitives), then put the tools module back; create/ stays at the end of the path for texsize's lazy imports"""
    saved = sys.modules.pop('dmx', None)
    sys.path.insert(0, F.CREATE)
    try:
        return fn()
    finally:
        sys.path.remove(F.CREATE)
        if F.CREATE not in sys.path: sys.path.append(F.CREATE)
        sys.modules.pop('dmx', None)
        if saved is not None: sys.modules['dmx'] = saved


def _imports():
    import vmesh, texsize, vmaplib, vtexread
    return vmesh, texsize, vmaplib
vmesh, texsize, vmaplib = with_create(_imports)

MISSING = 'materials/texfit_test/nothing_here.vmat'          # resolves to nothing, so tex_size() falls back to 1024


def unit(a): a = np.asarray(a, float); return a / np.linalg.norm(a)


def frac_err(a, b):
    e = np.asarray(a, float) - np.asarray(b, float); return float(np.max(np.abs(e - np.round(e))))


def random_face(rng, n):
    """a planar convex n-gon at a random place and orientation, plus its in-plane basis"""
    nrm = unit(rng.normal(size=3)); t1 = unit(np.cross(nrm, rng.normal(size=3))); t2 = np.cross(nrm, t1)
    c = rng.uniform(-2000, 2000, 3); r = rng.uniform(16, 400)
    angs = sorted(rng.uniform(0, 2 * math.pi, n)) if n > 3 else [0.0, 2.1, 4.0]
    pts = [c + r * (math.cos(a) * t1 + math.sin(a) * t2) for a in angs]
    return np.array(pts), nrm, t1, t2


def dump(e, seen=None):
    """everything an element tree would write, minus guids (repr keeps every bit of a float)"""
    seen = seen if seen is not None else set()
    if e is None: return None
    if id(e) in seen: return ('ref', e.name)
    seen.add(id(e))
    out = [e.type, e.name]
    for n, t, v in e.attrs:
        if t == vmesh.T_ELEMENT: out.append((n, dump(v, seen)))
        elif t == vmesh.T_ELEMENT + vmesh.ARRAY: out.append((n, [dump(x, seen) for x in v]))
        else: out.append((n, t, repr(v)))
    return out


class Fit(unittest.TestCase):
    def test_round_trip_random(self):
        rng = np.random.default_rng(7)
        for trial in range(200):
            n = 3 if trial % 2 else 4
            pts, nrm, t1, t2 = random_face(rng, n)
            th = rng.uniform(0, 2 * math.pi)
            U = math.cos(th) * t1 + math.sin(th) * t2; V = np.cross(nrm, U)
            su, sv = rng.uniform(0.05, 4), rng.uniform(0.05, 4); ou, ov = rng.uniform(-900, 900, 2)
            tw, th_ = random.Random(trial).choice([(64, 64), (128, 128), (512, 256), (1024, 1024)])
            uvs = vmesh.face_texcoords(pts, U, V, (su, sv), (ou, ov), (tw, th_))
            fU, fV, fs, fo = vmesh.fit_face_params(pts, uvs, (tw, th_))
            back = vmesh.face_texcoords(pts, fU, fV, fs, fo, (tw, th_))
            self.assertLess(float(np.max(np.abs(np.array(back) - np.array(uvs)))), 1e-5)
            self.assertAlmostEqual(fs[0], su, delta=su * 1e-6); self.assertAlmostEqual(fs[1], sv, delta=sv * 1e-6)
            self.assertGreater(float(np.dot(fU, U)), 1 - 1e-6); self.assertGreater(float(np.dot(fV, V)), 1 - 1e-6)
            self.assertAlmostEqual(fo[0], ou, delta=1e-4); self.assertAlmostEqual(fo[1], ov, delta=1e-4)
            # wrapped shifts (as Hammer stores them) give the same texture, whole repeats apart
            wU, wV, ws, wo = vmesh.fit_face_params(pts, uvs, (tw, th_), wrap=True)
            self.assertTrue(0 <= wo[0] < tw and 0 <= wo[1] < th_)
            self.assertLess(frac_err(vmesh.face_texcoords(pts, wU, wV, ws, wo, (tw, th_)), uvs), 1e-5)

    def test_skewed_and_mirrored(self):
        rng = np.random.default_rng(3)
        pts, nrm, t1, t2 = random_face(rng, 4)
        A = np.array([[0.7, 0.4], [-0.2, 1.3]])          # a skewed, non-orthogonal layout; then a mirrored one
        for M in (A, np.array([[-1.0, 0.0], [0.0, 1.0]]) @ A):
            uvs = [tuple(M @ np.array([np.dot(p, t1), np.dot(p, t2)]) / 256.0 + (0.3, -0.7)) for p in pts]
            fU, fV, fs, fo = vmesh.fit_face_params(pts, uvs, (512, 512))
            self.assertLess(float(np.max(np.abs(np.array(vmesh.face_texcoords(pts, fU, fV, fs, fo, (512, 512))) - np.array(uvs)))), 1e-5)
            self.assertAlmostEqual(abs(float(np.dot(fU, nrm))), 0.0, places=9)    # the axes lie in the face
            self.assertLess(abs(float(np.dot(fU, fV))), 0.99)                     # skewed, not parallel

    def test_ngon_beyond_brute_force(self):
        rng = np.random.default_rng(11)
        pts, nrm, t1, t2 = random_face(rng, 24)
        uvs = vmesh.face_texcoords(pts, t2, -t1, (0.5, 0.5), (10.0, 20.0), (1024, 1024))
        fU, fV, fs, fo = vmesh.fit_face_params(pts, uvs, (1024, 1024))
        self.assertLess(float(np.max(np.abs(np.array(vmesh.face_texcoords(pts, fU, fV, fs, fo, (1024, 1024))) - np.array(uvs)))), 1e-5)

    def test_degenerate_falls_back(self):
        before = vmesh.FIT_FALLBACKS[0]
        pts = [(0, 0, 0), (10, 0, 0), (20, 0, 0), (30, 0, 0)]                  # colinear
        U, V, s, o = vmesh.fit_face_params(pts, [(0.1, 0.2)] * 4, (512, 512), normal=(0, 0, 1), default_scale=0.25)
        self.assertEqual((U, V, s), ((1.0, 0.0, 0.0), (0.0, -1.0, 0.0), (0.25, 0.25)))
        self.assertEqual(vmesh.FIT_FALLBACKS[0], before + 1)
        # first corner lands on its uv
        c = vmesh.face_texcoords(pts[:1], U, V, s, o, (512, 512))[0]
        self.assertAlmostEqual(c[0], 0.1); self.assertAlmostEqual(c[1], 0.2)
        # a proper face whose uvs collapse to one point also falls back
        vmesh.fit_face_params([(0, 0, 0), (64, 0, 0), (64, 64, 0)], [(0.5, 0.5)] * 3, (512, 512))
        self.assertEqual(vmesh.FIT_FALLBACKS[0], before + 2)

    def test_fixed_axes_mode(self):
        pts = [(0, 0, 8), (128, 0, 8), (128, 64, 8), (0, 64, 8)]
        want = [(0, 0), (2, 0), (2, 1), (0, 1)]
        U, V, (su, sv), (ou, ov) = vmesh.fit_face_params(pts, want, (512, 512), axes=((1.0, 0, 0), (0, 1.0, 0)))
        self.assertEqual((U, V), ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0)))
        self.assertAlmostEqual(su, 128 / 1024.0); self.assertAlmostEqual(sv, 64 / 512.0)
        self.assertLess(float(np.max(np.abs(np.array(vmesh.face_texcoords(pts, U, V, (su, sv), (ou, ov), (512, 512))) - np.array(want)))), 1e-9)


def quad_mesh():
    verts = [(0, 0, 0), (128, 0, 0), (128, 64, 0), (0, 64, 0), (128, 0, 64), (0, 0, 64)]
    faces = [[0, 1, 2, 3], [0, 5, 4, 1]]                         # floor + a wall sharing an edge
    return verts, faces, [MISSING, MISSING]


def mesh_arrays(m):
    fv, fd = vmesh._streams(m, 'faceVertexData'), vmesh._streams(m, 'faceData')
    return fv, fd


class Writer(unittest.TestCase):
    def setUp(self):
        vmaplib.OUT = ''; vmesh.TEX_SIZE.clear()

    def test_defaults_unchanged(self):
        """the new arguments at their defaults (or spelled out) write exactly what the old call wrote"""
        verts, faces, mats = quad_mesh()
        base = dump(vmesh.polymesh_open(verts, faces, mats))
        self.assertEqual(dump(vmesh.polymesh_open(verts, faces, mats, scale=[0.25, 0.25], shift=None)), base)
        self.assertEqual(dump(vmesh.polymesh_open(verts, faces, mats, tex_axes=[None, None], shift=[(0.0, 0.0), None])), base)
        # and the planar texcoords are still dot(p, axis) / (1024 * scale), w = 0
        m = vmesh.polymesh_open(verts, faces, mats)
        fv, fd = mesh_arrays(m)
        self.assertEqual(fd['textureScale'][0], (0.25, 0.25)); self.assertEqual(fd['textureAxisU'][0][3], 0.0)
        dest, efaces = m.get('edgeVertexIndices'), m.get('edgeFaceIndices')
        for h, f in enumerate(efaces):
            if f == 0:                                          # the floor: Hammer's top axes (1, 0, 0) / (0, -1, 0)
                p = verts[dest[h]]
                self.assertEqual(tuple(fv['texcoord'][h]), (p[0] / 256.0, -p[1] / 256.0))
        self.assertEqual(vmesh.uv_mismatch(m), [])

    def test_defaults_match_previous_version(self):
        """byte-for-byte against the committed vmesh.py before this change, when git has it (skipped otherwise)"""
        import subprocess, importlib.util
        try:
            src = subprocess.run(['git', 'show', '523f55e1:create/vmesh.py'], cwd=F.REPO, capture_output=True, text=True, timeout=60)
        except Exception:
            self.skipTest('no git')
        if src.returncode != 0: self.skipTest('old vmesh.py not in this clone')
        d = tempfile.mkdtemp(prefix='texfit_old_')
        try:
            p = os.path.join(d, 'vmesh_old.py')
            with open(p, 'w', encoding='utf-8') as fh: fh.write(src.stdout)
            spec = importlib.util.spec_from_file_location('vmesh_old', p); old = importlib.util.module_from_spec(spec)
            with_create(lambda: spec.loader.exec_module(old))
            verts, faces, mats = quad_mesh()
            for kw in ({}, {'scale': 0.5}, {'smooth': 60.0}):
                self.assertEqual(dump(vmesh.polymesh_open(verts, faces, mats, **kw)), dump(old.polymesh_open(verts, faces, mats, **kw)))
            self.assertEqual(dump(vmesh.box_mesh(0, 0, 0, 64, 32, 16, MISSING)), dump(old.box_mesh(0, 0, 0, 64, 32, 16, MISSING)))
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_uvs_write_fitted_params(self):
        verts, faces, mats = quad_mesh()
        vmesh.TEX_SIZE[MISSING] = (256, 128)
        th = math.radians(30)
        def lay(p): return ((math.cos(th) * p[0] + math.sin(th) * p[1]) / 200.0 + 0.4, (-math.sin(th) * p[0] + math.cos(th) * p[1]) / 90.0 - 0.2)
        def lay_w(p): return (p[0] / 64.0, p[2] / 32.0 + 0.25)
        uvs = [[lay(verts[i]) for i in faces[0]], [lay_w(verts[i]) for i in faces[1]]]
        m = vmesh.polymesh_open(verts, faces, mats, uvs=uvs)
        self.assertEqual(vmesh.uv_mismatch(m), [])
        fv, fd = mesh_arrays(m)
        self.assertAlmostEqual(fd['textureScale'][0][0], 200.0 / 256, places=6); self.assertAlmostEqual(fd['textureScale'][0][1], 90.0 / 128, places=6)
        self.assertAlmostEqual(fd['textureAxisU'][0][0], math.cos(th), places=6)
        self.assertTrue(0 <= fd['textureAxisU'][0][3] < 256 and 0 <= fd['textureAxisV'][0][3] < 128)
        # the old writer kept planar axes and one scale: the same uvs then disagree with the face parameters
        bad = fd['textureAxisU'][0]; fd['textureAxisU'][0] = (1.0, 0.0, 0.0, 0.0)
        self.assertEqual([f for f, _ in vmesh.uv_mismatch(m)], [0]); fd['textureAxisU'][0] = bad

    def test_tex_axes_and_shift(self):
        verts, faces, mats = quad_mesh()
        vmesh.TEX_SIZE[MISSING] = (512, 512)
        ta = [((0.0, 1.0, 0.0), (1.0, 0.0, 0.0), (16.0, 32.0), (0.5, 2.0)), None]
        m = vmesh.polymesh_open(verts, faces, mats, tex_axes=ta, shift=[None, (8.0, 4.0)], scale=[0.25, (0.25, 0.125)])
        fv, fd = mesh_arrays(m)
        self.assertEqual(fd['textureAxisU'][0], (0.0, 1.0, 0.0, 16.0)); self.assertEqual(fd['textureScale'][0], (0.5, 2.0))
        self.assertEqual(fd['textureAxisV'][1][3], 4.0); self.assertEqual(fd['textureScale'][1], (0.25, 0.125))
        dest, efaces = m.get('edgeVertexIndices'), m.get('edgeFaceIndices')
        for h, f in enumerate(efaces):
            if f != 0: continue
            p = verts[dest[h]]
            self.assertAlmostEqual(fv['texcoord'][h][0], (p[1] / 0.5 + 16.0) / 512); self.assertAlmostEqual(fv['texcoord'][h][1], (p[0] / 2.0 + 32.0) / 512)
            self.assertEqual(tuple(fv['tangent'][h][:3]), (0.0, 1.0, 0.0))
        self.assertEqual(vmesh.uv_mismatch(m), [])
        # Hammer's parameters are world space (position + node origin): read as if its node sat at y = 37, face 0 (U along y, 0.5 u
        # per texel) is 74 texels off, not a whole 512 repeat, so it disagrees; the wall's axes ignore y and still agree
        self.assertEqual([f for f, _ in vmesh.uv_mismatch(m, origin=(0.0, 37.0, 0.0))], [0])
        with self.assertRaises(ValueError): vmesh.polymesh_open(verts, faces, mats, tex_axes=ta, uvs=[[(0, 0)] * 4] * 2)


def put(path, data):
    with open(path, 'wb' if isinstance(data, bytes) else 'w', **({} if isinstance(data, bytes) else {'encoding': 'utf-8'})) as f: f.write(data)


def vtex_bytes(w, h):
    """the smallest vtex_c texsize.vtex_header (vtexread's layout) reads: resource header, one DATA block, w / h at DATA + 20"""
    data_at = 28
    out = struct.pack('<IHHII', 0, 12, 1, 8, 1)                     # size, header version, version, block offset (from 8), count
    out += struct.pack('<4sII', b'DATA', data_at - 20, 40)          # block entry at 16: tag, offset from its own field (20), size
    out += struct.pack('<HH', 1, 0) + b'\0' * 16 + struct.pack('<HHHBB', w, h, 1, 4, 1) + b'\0' * 12
    return out


class TexSize(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix='texsize_')
        self.content = os.path.join(self.root, 'content', 'csgo_addons', 'demo'); self.game = os.path.join(self.root, 'game', 'csgo_addons', 'demo')
        os.makedirs(os.path.join(self.content, 'materials', 'demo')); os.makedirs(os.path.join(self.game, 'materials', 'demo'))
        texsize._cache = None; texsize._warned.clear()
        os.environ['TEXSIZE_CACHE'] = os.path.join(self.root, 'cache.json')

    def tearDown(self):
        os.environ['TEXSIZE_CACHE'] = os.path.join(_CACHE_DIR, 'texsize.json'); texsize._cache = None   # later tests: not the removed folder
        shutil.rmtree(self.root, ignore_errors=True)

    def png(self, rel, w, h):
        from PIL import Image
        Image.new('RGB', (w, h)).save(os.path.join(self.content, *rel.split('/')))

    def vmat(self, name, colour):
        put(os.path.join(self.content, 'materials', 'demo', name + '.vmat'),
            'Layer0\n{\n\tshader "csgo_complex.vfx"\n\tTextureColor "%s"\n}\n' % colour)

    def compiled(self, name, w, h):
        ref = 'materials/demo/%s_color_psd_1a2b3c4d.vtex' % name
        put(os.path.join(self.game, 'materials', 'demo', name + '.vmat_c'),
            b'\0' * 32 + b'materials/demo/%s_normal_tga_aaaa.vtex\0' % name.encode() + ref.encode() + b'\0')
        put(os.path.join(self.game, *(ref + '_c').split('/')), vtex_bytes(w, h))

    def test_colour_ref(self):
        self.assertEqual(texsize.colour_ref(['materials/a/x_ao_tga_1.vtex', 'materials/a/x_color_png_2.vtex']), 'materials/a/x_color_png_2.vtex')
        self.assertIsNone(texsize.colour_ref(['materials/tools/toolsgrey_vmat_g_tcolor_175bb260.vtex']))   # generated from a constant
        self.assertIsNone(texsize.colour_ref(['materials/default/default_normal_tga_7be61377.vtex']))         # no colour texture

    def test_header(self):
        self.assertEqual(texsize.vtex_header(vtex_bytes(256, 128)), (256, 128))

    def test_priority(self):
        self.png('materials/demo/brick_color.png', 300, 200); self.vmat('brick', 'materials/demo/brick_color.png')
        self.compiled('brick', 64, 32); self.compiled('tile', 128, 512)
        self.assertEqual(texsize.lookup('materials/demo/brick.vmat', self.content), (300, 200, 'content'))       # 1 beats 2
        self.assertEqual(texsize.lookup('materials/demo/tile.vmat', self.content), (128, 512, 'compiled'))       # 2 (colour, not normal)
        self.vmat('ghost', 'materials/demo/missing.tga')                                                         # 1 names no file
        self.compiled('ghost', 32, 16)
        self.assertEqual(texsize.lookup('materials/demo/ghost.vmat', self.content), (32, 16, 'compiled'))
        self.assertEqual(texsize.lookup('materials/tools/toolsskybox.vmat', self.content), (128, 128, 'tools'))  # 3
        self.assertEqual(texsize.size('materials/tools/toolsnodraw.vmat'), (64, 64))
        self.assertIsNone(texsize.lookup('materials/demo/none.vmat', self.content))
        self.assertEqual(texsize.size('materials/demo/none.vmat', self.content, fallback=(512, 512)), (512, 512))  # 4
        self.assertIn('materials/demo/none.vmat', texsize._warned)

    def test_cache_and_mtime(self):
        self.png('materials/demo/brick_color.png', 300, 200); self.vmat('brick', 'materials/demo/brick_color.png')
        self.assertEqual(texsize.size('materials/demo/brick.vmat', self.content), (300, 200))
        with open(os.environ['TEXSIZE_CACHE'], encoding='utf-8') as f: saved = json.load(f)
        self.assertEqual([v['source'] for v in saved.values()], ['content'])
        texsize._cache = None
        self.assertEqual(texsize.size('materials/demo/brick.vmat', self.content), (300, 200))                    # from the cache
        self.png('materials/demo/brick_color.png', 64, 64)
        st = os.stat(os.path.join(self.content, 'materials', 'demo', 'brick_color.png'))
        os.utime(os.path.join(self.content, 'materials', 'demo', 'brick_color.png'), (st.st_atime, st.st_mtime + 5))
        self.assertEqual(texsize.size('materials/demo/brick.vmat', self.content), (64, 64))                      # file changed

    def test_vmesh_uses_texsize_explicit_wins(self):
        self.png('materials/demo/brick_color.png', 256, 256); self.vmat('brick', 'materials/demo/brick_color.png')
        vmesh.TEX_SIZE.clear(); vmaplib.OUT = self.content
        try:
            self.assertEqual(vmesh.tex_size('materials/demo/brick.vmat'), (256, 256))
            vmesh.TEX_SIZE['materials/demo/brick.vmat'] = (1024, 1024)
            self.assertEqual(vmesh.tex_size('materials/demo/brick.vmat'), (1024, 1024))
            self.assertEqual(vmesh.tex_size(MISSING), (1024, 1024))
        finally:
            vmaplib.OUT = ''; vmesh.TEX_SIZE.clear()


def tearDownModule():
    shutil.rmtree(_CACHE_DIR, ignore_errors=True)


if __name__ == '__main__':
    unittest.main()
