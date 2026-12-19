"""The lowest map-writing layer, tested directly (no map build in a child process): create/vmesh.py split_pinches and
polymesh_open(vnormal=...), create/vmapgen.py Terrain seams and surf_z, scale_world, path_hints, create/patch_vmap.py re-runs,
and create/check_mesh.py's check() / check_map() / exit codes. Only reads and writes temp folders and tools/box_template.vmap.
One module per layer, as srctools lays out its tests (github.com/TeamSpen210/srctools/tree/master/tests; layout idea only).

  python -m unittest tools.tests.test_mapfab -v
"""
import contextlib, io, json, math, os, shutil, subprocess, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cs2mcp_fixtures as F
F.need_create()
sys.path.append(F.CREATE)
import numpy as np
import vmesh, vmaplib, vmapgen
CM = F.check_mesh()

TEMPLATE = os.path.join(F.TOOLS, 'box_template.vmap')
MAT = 'materials/dev/reflectivity_50.vmat'
# two quads that touch only at vertex 2: a pinch (two face fans meeting at a corner, as two diagonal open cells do)
PINCH_V = [(0, 0, 0), (64, 0, 0), (64, 64, 0), (0, 64, 0), (128, 64, 0), (128, 128, 0), (64, 128, 0)]
PINCH_F = [[0, 1, 2, 3], [2, 4, 5, 6]]


def stream(data_el, name):
    for st in data_el.get('streams'):
        if st.get('semanticName') == name: return np.asarray(st.get('data'), float)
    raise KeyError(name)


def corner_normals(m):
    """[(position, stored normal)] for every face corner (half-edges with a face; a corner's normal is its end vertex's)"""
    P = stream(m.get('vertexData'), 'position'); N = stream(m.get('faceVertexData'), 'normal')
    ev = m.get('edgeVertexIndices'); ef = m.get('edgeFaceIndices')
    return [(P[ev[i]], N[i]) for i in range(len(ev)) if ef[i] >= 0]


def extents(m):
    P = stream(m.get('vertexData'), 'position')
    return P.min(0), P.max(0)


def quiet(fn, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()): return fn(*a, **k)


class Pinches(unittest.TestCase):
    def test_split_adds_one_vertex(self):
        v, f, _, _, added = vmesh.split_pinches(PINCH_V, PINCH_F)
        self.assertEqual(added, 1)
        self.assertEqual(len(v), len(PINCH_V) + 1)
        self.assertEqual(f[0], [0, 1, 2, 3])                     # the first fan keeps vertex 2, the second gets the copy
        self.assertEqual(f[1][0], 7); self.assertEqual(tuple(v[7]), tuple(v[2]))

    def test_shared_edge_is_not_a_pinch(self):
        _, _, _, _, added = vmesh.split_pinches([(0, 0, 0), (64, 0, 0), (64, 64, 0), (0, 64, 0), (128, 0, 0), (128, 64, 0)],
                                                [[0, 1, 2, 3], [1, 4, 5, 2]])
        self.assertEqual(added, 0)

    def test_check_catches_unsplit_and_passes_split(self):
        # without the split the writer gives two boundary half-edges the same next: check() must say so
        with mock.patch.object(vmesh, 'split_pinches', lambda v, f, p=None, t=None: (v, f, p, t, 0)):
            raw = vmesh.polymesh_open(PINCH_V, PINCH_F, [MAT] * 2)
        errs = CM.check(raw)
        self.assertTrue({'next-not-permutation', 'pinch vertex'} & set(errs), errs)
        self.assertEqual(CM.check(vmesh.polymesh_open(PINCH_V, PINCH_F, [MAT] * 2)), [])

    def test_lmres_face_limit(self):
        n = 91                                                     # 91 x 91 = 8281 faces > LMRES_MAX 8000
        X, Y = np.meshgrid(np.arange(n + 1) * 16.0, np.arange(n + 1) * 16.0, indexing='ij')
        v, f, mats = vmesh.grid_sheet(X, Y, np.zeros_like(X), lambda i, j: vmapgen.LMRES)
        errs = CM.check(vmesh.polymesh_open(v, f, mats))
        self.assertEqual(errs, ['toolslightmapres shell %d faces > %d' % (n * n, CM.LMRES_MAX)])


def sheet(x0, x1, height, cell=16.0, y0=0.0, y1=64.0, **kw):
    xs = np.arange(x0, x1 + 1e-9, cell); ys = np.arange(y0, y1 + 1e-9, cell)
    X, Y = np.meshgrid(xs, ys, indexing='ij'); Z = height(X, Y)
    v, f, mats = vmesh.grid_sheet(X, Y, Z, lambda i, j: MAT)
    return vmesh.polymesh_open(v, f, mats, **kw)


def wave(X, Y): return 24 * np.sin(np.asarray(X) / 37.0) + 9 * np.cos(np.asarray(Y) / 23.0)


def wave_normal(P):
    P = np.asarray(P, float)
    dzx = 24 / 37.0 * np.cos(P[:, 0] / 37.0); dzy = -9 / 23.0 * np.sin(P[:, 1] / 23.0)
    n = np.stack([-dzx, -dzy, np.ones_like(dzx)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


class VNormal(unittest.TestCase):
    def test_flat_field_takes_the_field_normal(self):
        n0 = np.array([-0.25, -0.1, 1.0]); n0 /= np.linalg.norm(n0)
        m = sheet(0, 64, lambda X, Y: 0.25 * X + 0.1 * Y, vnormal=lambda P: np.tile(n0, (len(P), 1)))
        self.assertEqual(CM.check(m), [])
        cn = corner_normals(m)
        self.assertEqual(len(cn), 4 * 4 * 4)                      # 16 quads, 4 corners each
        for _, n in cn: np.testing.assert_allclose(n, n0, atol=1e-6)

    def test_adjacent_sheets_match_along_the_seam(self):
        def seam(m):
            return {round(p[1], 3): n for p, n in corner_normals(m) if abs(p[0] - 64) < 1e-6}
        a = sheet(0, 64, wave, vnormal=wave_normal); b = sheet(64, 128, wave, vnormal=wave_normal)
        sa, sb = seam(a), seam(b)
        self.assertEqual(sorted(sa), [0.0, 16.0, 32.0, 48.0, 64.0])
        self.assertEqual(sorted(sa), sorted(sb))
        for y in sa: np.testing.assert_allclose(sa[y], sb[y], atol=1e-9)
        # the control: flat (per-face) normals on the same surface do differ across the seam, so the test can fail
        fa, fb = seam(sheet(0, 64, wave)), seam(sheet(64, 128, wave))
        self.assertGreater(max(np.linalg.norm(fa[y] - fb[y]) for y in fa), 1e-3)


class TerrainSeams(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='cs2m_mapfab_')
        quiet(vmapgen.open_map, TEMPLATE, self.tmp)             # resets vmaplib.new_children
        # left tile 32-u cells, right tile 128-u cells: the left tile's x = 512 edge must follow the coarse edge
        self.T = vmapgen.Terrain(wave, 0, 0, 1024, 512, tile=512, res=lambda cx, cy: 32 if cx < 512 else 128)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_edge_heights_match(self):
        Xf, Yf, Zf = self.T.grid(0, 0); Xc, Yc, Zc = self.T.grid(512, 0)
        self.assertEqual((Zf.shape, Zc.shape), ((17, 17), (5, 5)))
        np.testing.assert_allclose(Xf[-1], 512); np.testing.assert_allclose(Xc[0], 512)
        # every fine vertex on the shared edge lies on the coarse tile's edge polyline: no crack
        np.testing.assert_allclose(Zf[-1], np.interp(Yf[-1], Yc[0], Zc[0]), atol=1e-9)
        np.testing.assert_allclose(Zf[-1][::4], Zc[0], atol=1e-9)
        # and the fine tile's other (outer) edges keep the true height
        np.testing.assert_allclose(Zf[0], wave(Xf[0], Yf[0]), atol=1e-9)

    def test_built_meshes_pass_check(self):
        nq = self.T.build(MAT, smooth_normals=True)
        self.assertEqual(nq, 16 * 16 + 4 * 4)
        meshes = [c.get('meshData') for c in vmaplib.new_children if c.type == 'CMapMesh']
        self.assertEqual(len(meshes), 2)
        self.assertEqual([CM.check(m) for m in meshes], [[], []])

    def test_surf_z(self):
        flat = vmapgen.Terrain(lambda X, Y: np.full(np.shape(X), 37.0), 0, 0, 512, 512, tile=512, res=lambda cx, cy: 64)
        for x, y in ((10, 10), (100, 300), (256, 256), (511, 3)):
            self.assertAlmostEqual(flat.surf_z(x, y, pad=0), 37.0)    # on flat ground it is the mesh height
            self.assertAlmostEqual(flat.surf_z(x, y), 37.0)
        # on a slope it is never below the mesh at that point and never above the cell's highest corner (a clearance for the
        # quad's unknown split, by design: see surf_z's docstring)
        X, Y, Z = self.T.grid(0, 0); r = 32
        for x, y in ((40, 40), (100, 333), (250, 17), (77, 470)):
            i, j = int(x // r), int(y // r)
            c = Z[i:i + 2, j:j + 2]; u, v = (x - i * r) / r, (y - j * r) / r
            bil = c[0, 0] * (1 - u) * (1 - v) + c[1, 0] * u * (1 - v) + c[0, 1] * (1 - u) * v + c[1, 1] * u * v
            s = self.T.surf_z(x, y, pad=0)
            self.assertGreaterEqual(s, bil - 1e-9); self.assertLessEqual(s, c.max() + 1e-9)


class ScaleWorld(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='cs2m_mapfab_')
        quiet(vmapgen.open_map, TEMPLATE, self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def nodes(self):
        light = vmaplib.ent('light_omni2', (100, -50, 30), range='512', size_params='10 20 30', brightness_lumens='100',
                            lightsourceradius='-1', fogstart='abc')
        vol = vmaplib.ent('env_combined_light_probe_volume', (0, 0, 64), box_mins='-128 -64 -32', box_maxs='128 64 32')
        prop = vmaplib.ent('prop_static', (8, 8, 0), model='models/test/crate.vmdl')
        mesh = vmesh.mesh_node(vmesh.box_mesh(-16, -8, 0, 48, 24, 40, MAT), group='t')
        mesh.set('origin', mesh.attr('origin')[1], (5.0, 6.0, 7.0))
        return light, vol, prop, mesh

    def test_origins_meshes_and_keys(self):
        light, vol, prop, mesh = self.nodes()
        lo0, hi0 = extents(mesh.get('meshData'))
        n = vmapgen.scale_world(vmaplib.new_children, 2)
        self.assertEqual(n['nodes'], 4); self.assertEqual(n['models'], 1); self.assertEqual(n['verts'], 8)
        self.assertEqual(tuple(light.get('origin')), (200.0, -100.0, 60.0))
        self.assertEqual(tuple(mesh.get('origin')), (10.0, 12.0, 14.0))
        lo, hi = extents(mesh.get('meshData'))
        np.testing.assert_allclose(lo, 2 * lo0); np.testing.assert_allclose(hi, 2 * hi0)
        ep = light.get('entity_properties')
        self.assertEqual(ep.get('range'), '1024')
        self.assertEqual(ep.get('size_params'), '20 40 30')          # only the first 2 numbers are lengths
        self.assertEqual(ep.get('brightness_lumens'), '400')         # area key: s^2
        self.assertEqual(ep.get('lightsourceradius'), '-1')          # a negative 'use the default' stays
        self.assertEqual(ep.get('fogstart'), 'abc')                  # not a number: left alone
        self.assertEqual(tuple(prop.get('scales')), (2.0, 2.0, 2.0))
        self.assertEqual(vol.get('entity_properties').get('box_maxs'), '256 128 64')
        self.assertTrue(set(vmapgen.SCALE_KEYS) >= {'range', 'size_params', 'box_mins', 'box_maxs'})

    @unittest.expectedFailure
    def test_box_mins_scale_with_box_maxs(self):
        # KNOWN BUG (found 19 Dec 2026 by this test, not fixed here: vmapgen.py belongs to another work item): scale_world leaves
        # every negative number alone (meant for -1 'use the default'), so box_mins '-128 -64 -32' stays while box_maxs doubles:
        # a scaled volume grows only on its + side and its centre moves. Remove expectedFailure once scale_world scales box_mins.
        _, vol, _, _ = self.nodes()
        vmapgen.scale_world(vmaplib.new_children, 2)
        self.assertEqual(vol.get('entity_properties').get('box_mins'), '-256 -128 -64')


class PathHints(unittest.TestCase):
    PTS = [(x, 0.0, 0.0) for x in range(0, 4000, 50)]               # 80 samples on a line

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='cs2m_mapfab_')
        quiet(vmapgen.open_map, TEMPLATE, self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_unmerged_chunks_overlap(self):
        out = vmapgen.path_hints(self.PTS, chunk=10, closed=False)
        self.assertEqual(len(out), 8)
        with self.assertRaises(AssertionError): vmapgen.assert_no_overlap(out)
        self.assertEqual(sum(1 for c in vmaplib.new_children if c.get('entity_properties').get('classname') == 'visibility_hint'), 8)

    def test_merge_leaves_no_overlap(self):
        out = vmapgen.path_hints(self.PTS, chunk=10, closed=False, merge=True)
        vmapgen.assert_no_overlap(out)                                # path_hints asserts this itself; must not raise
        self.assertLess(len(out), 8)
        for p in self.PTS:                                            # every sample still inside a hint
            self.assertTrue(any(all(b[k] <= p[k] <= b[k + 3] for k in range(3)) for b in out), p)
        self.assertEqual(sum(1 for c in vmaplib.new_children if c.get('entity_properties').get('classname') == 'visibility_hint'), len(out))


class PatchVmap(unittest.TestCase):
    def test_second_run_adds_nothing(self):
        import patch_vmap
        tmp = tempfile.mkdtemp(prefix='cs2m_mapfab_')
        try:
            p = {'group': 'patch', 'add': [{'classname': 'info_target', 'origin': [0, 0, 64], 'targetname': 'mark1'},
                                           {'classname': 'prop_dynamic', 'origin': [32, 0, 0], 'model': 'models/test/crate.vmdl'}]}
            one, two = os.path.join(tmp, 'one.vmap'), os.path.join(tmp, 'two.vmap')
            self.assertEqual(quiet(patch_vmap.patch, TEMPLATE, one, tmp, p), (2, 0, 0))
            self.assertEqual(quiet(patch_vmap.patch, one, two, tmp, p), (0, 0, 0))
            ents = lambda path: sorted(str(vmapgen.props_of(c).get('classname')) for c in vmapgen.entities(quiet(vmapgen.open_map, path, tmp)))
            self.assertEqual(ents(one), ents(two))
            self.assertEqual(ents(two).count('info_target'), 1)
            self.assertEqual(CM.check_map(two)['bad'], 0)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class CheckMeshContract(unittest.TestCase):
    """the command line: exit 0 clean, 1 bad mesh, 2 usage / missing map; --json; --help; the human last line"""
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix='cs2m_mapfab_')
        # a map with one pinched mesh: the template plus the unsplit two-quad mesh
        d = quiet(vmapgen.open_map, TEMPLATE, cls.tmp)
        with mock.patch.object(vmesh, 'split_pinches', lambda v, f, p=None, t=None: (v, f, p, t, 0)):
            vmesh.mesh_node(vmesh.polymesh_open(PINCH_V, PINCH_F, [MAT] * 2), group='t')
        cls.bad = os.path.join(cls.tmp, 'bad.vmap')
        quiet(vmapgen.finish, d, cls.bad, group='t', first_run_cleanup=False)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_cli(self, *args):
        return subprocess.run([sys.executable, os.path.join(F.CREATE, 'check_mesh.py')] + list(args), capture_output=True, text=True,
                              cwd=self.tmp, timeout=120)

    def test_check_map(self):
        good = CM.check_map(TEMPLATE)
        self.assertEqual((good['meshes'], good['bad'], good['problems']), (2, 0, []))
        self.assertEqual((good['level'], good['manual_check_required']), ('untested', True))
        bad = CM.check_map(self.bad)
        self.assertEqual((bad['meshes'], bad['bad']), (2, 1))    # the template's stale visbility mesh is pruned by finish() (prune_refs)
        self.assertEqual(bad['problems'][0]['faces'], 2)
        self.assertTrue({'next-not-permutation', 'pinch vertex'} & set(bad['problems'][0]['errors']))

    def test_main_codes(self):
        out = io.StringIO(); err = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(CM.main([TEMPLATE]), 0)
            self.assertEqual(CM.main([self.bad]), 1)
            self.assertEqual(CM.main([TEMPLATE, self.bad]), 1)
            self.assertEqual(CM.main([os.path.join(self.tmp, 'missing.vmap')]), 2)
            with self.assertRaises(SystemExit) as e: CM.main([])
            self.assertEqual(e.exception.code, 2)
        self.assertIn('no such map', err.getvalue())

    def test_cli(self):
        r = self.run_cli(TEMPLATE)
        self.assertEqual(r.returncode, 0, r.stderr); self.assertTrue(r.stdout.strip().endswith(' 2 meshes 0 bad'), r.stdout)
        r = self.run_cli(self.bad, '--json', 'rep.json')
        self.assertEqual(r.returncode, 1, r.stderr); self.assertTrue(r.stdout.strip().endswith(' 2 meshes 1 bad'), r.stdout)
        rep = json.load(open(os.path.join(self.tmp, 'rep.json')))
        self.assertEqual((rep['bad'], rep['level'], rep['manual_check_required']), (1, 'untested', True))
        r = self.run_cli(TEMPLATE, self.bad, '--json', 'both.json')
        self.assertEqual(r.returncode, 1)
        self.assertEqual([x['bad'] for x in json.load(open(os.path.join(self.tmp, 'both.json')))], [0, 1])
        self.assertEqual(self.run_cli().returncode, 2)
        self.assertEqual(self.run_cli('missing.vmap').returncode, 2)
        h = self.run_cli('--help')
        self.assertEqual(h.returncode, 0); self.assertIn('usage: python check_mesh.py', h.stdout)

    def test_cli_isolated(self):
        # build scripts run it as python -I (no script folder on sys.path): it must still find its dmx.py
        r = subprocess.run([sys.executable, '-I', os.path.join(F.CREATE, 'check_mesh.py'), TEMPLATE], capture_output=True, text=True,
                           cwd=self.tmp, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr)


class OtherCli(unittest.TestCase):
    def run_py(self, name, *args):
        return subprocess.run([sys.executable, os.path.join(F.CREATE, name)] + list(args), capture_output=True, text=True,
                              cwd=F.CREATE, timeout=120)

    def test_placer_help(self):
        r = self.run_py('placer.py', '--help')
        self.assertEqual(r.returncode, 0, r.stderr); self.assertIn('usage', r.stdout)
        self.assertEqual(self.run_py('placer.py').returncode, 2)
        self.assertEqual(self.run_py('placer.py', 'missing.vmap').returncode, 2)

    def test_geomcheck_fail_above(self):
        tmp = tempfile.mkdtemp(prefix='cs2m_mapfab_')
        try:
            # a 512 x 1 u needle quad: a sliver (and nothing worse)
            d = quiet(vmapgen.open_map, TEMPLATE, tmp)
            vmesh.mesh_node(vmesh.polymesh_open([(0, 0, 0), (512, 0, 0), (512, 1, 0), (0, 1, 0)], [[0, 1, 2, 3]], [MAT]), group='t')
            path = os.path.join(tmp, 'sliver.vmap')
            quiet(vmapgen.finish, d, path, group='t', first_run_cleanup=False)
            import mesh_geomcheck as G
            self.assertEqual([x[0] for x in G.scan(path, 't')], ['sliver'])
            self.assertEqual(len(G.failing(G.scan(path, 't'), 'sliver')), 1)
            self.assertEqual(G.failing(G.scan(path, 't'), 'twisted'), [])
            self.assertEqual(self.run_py('mesh_geomcheck.py', path).returncode, 0)              # default: a report, exit 0
            self.assertEqual(self.run_py('mesh_geomcheck.py', path, '--fail-above', 'sliver').returncode, 1)
            self.assertEqual(self.run_py('mesh_geomcheck.py', path, '--fail-above', 'spike').returncode, 0)
            self.assertEqual(self.run_py('mesh_geomcheck.py', path, '--fail-above', 'nonsense').returncode, 2)
            self.assertEqual(self.run_py('mesh_geomcheck.py', os.path.join(tmp, 'missing.vmap')).returncode, 2)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    unittest.main()
