"""Backfilling older ports without a compile (20 Dec 2026): bsp2vmf_lite --entities gives laserhurt / spotbeam / smoke a VMF when the
decompiled one is gone, laserhurt and stage_d have a --dry-run that writes nothing, and assets overlay_decals rebuilds missing static
overlay materials from CS:GO (new files only, never over an existing one). Synthetic BSP, VPK and maps; no CS2, no map content.

  python -m unittest discover -s tools/tests -p "test_legacy_backfill.py" -v
"""
import os, shutil, struct, subprocess, sys, tempfile, unittest
TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vmf as vmfmod, bsp2vmf_lite, smokestack, spotbeam, assets, vmapedit as V, watervol, dmx
from test_borrowed_d1 import FakeVPK, Ctx as AssetCtx, vtf_rgb

ESC = '\x1b'
ENTS = ('{\n"classname" "worldspawn"\n"mapversion" "1"\n}\n'
        '{\n"classname" "env_laser"\n"targetname" "beam1"\n"LaserTarget" "beam1_end"\n"damage" "100"\n"spawnflags" "1"\n"origin" "0 0 64"\n}\n'
        '{\n"classname" "info_target"\n"targetname" "beam1_end"\n"origin" "256 0 64"\n}\n'
        '{\n"classname" "func_dustmotes"\n"targetname" "motes"\n"model" "*1"\n"origin" "100 0 0"\n"SpawnRate" "40"\n}\n'
        '{\n"classname" "point_spotlight"\n"targetname" "spot"\n"origin" "0 500 0"\n"angles" "90 0 0"\n"spotlightwidth" "30"\n}\n'
        '{\n"classname" "func_button"\n"targetname" "btn"\n"model" "*2"\n'
        '"OnPressed" "beam1' + ESC + 'Toggle' + ESC + ESC + '0' + ESC + '-1"\n"OnPressed" "spot,LightOff,,0,-1"\n}\n'
        '{\n"classname" "env_beam"\n"targetname" "zap"\n"LightningStart" "zap_a"\n"damage" "50"\n"origin" "0 -300 64"\n}\n'
        '{\n"classname" "info_target"\n"targetname" "zap_a"\n"origin" "0 -300 256"\n}\n'
        '{\n"classname" "infodecal"\n"texture" "decals/x"\n"origin" "1 2 3"\n}\n')
MODELS = [((-1024, -1024, -64), (1024, 1024, 512)), ((0, 0, 0), (128, 64, 32)), ((-8, -8, -8), (8, 8, 8))]


def fake_bsp(path, ents=ENTS, models=MODELS):
    """VBSP 21 with only the entity lump (0) and the model lump (14) filled; every other lump empty"""
    lumps = {0: ents.encode('latin-1') + b'\0', 14: b''.join(struct.pack('<9f3i', *lo, *hi, 0, 0, 0, 0, 0, 0) for lo, hi in models)}
    head = bytearray(8 + 16 * 64 + 4); struct.pack_into('<4si', head, 0, b'VBSP', 21)
    body = b''; off = len(head)
    for i, data in sorted(lumps.items()):
        struct.pack_into('<iiii', head, 8 + 16 * i, off + len(body), len(data), 0, 0); body += data
    with open(path, 'wb') as f: f.write(bytes(head) + body)


class LiteEntities(unittest.TestCase):
    def setUp(s):
        s.tmp = tempfile.mkdtemp(); s.bsp = os.path.join(s.tmp, 'm.bsp'); fake_bsp(s.bsp); s.vmf = os.path.join(s.tmp, 'm.vmf')
    def tearDown(s): shutil.rmtree(s.tmp, ignore_errors=True)

    def classes(s):
        with open(s.vmf, encoding='utf-8') as f: root = vmfmod.parse(f.read())
        return root, [e.get('classname') for e in root.ch if e.name == 'entity']

    def test_default_unchanged(s):
        bsp2vmf_lite.main(s.bsp, s.vmf)
        s.assertEqual(s.classes()[1], ['infodecal'])                                   # no point entities without --entities

    def test_entities(s):
        bsp2vmf_lite.main(s.bsp, s.vmf, entities=True, brushes_too=False)
        root, cls = s.classes()
        s.assertEqual(sorted(cls), sorted(['infodecal', 'env_laser', 'info_target', 'func_dustmotes', 'point_spotlight', 'func_button', 'env_beam', 'info_target']))
        btn = next(e for e in root.ch if e.name == 'entity' and e.get('classname') == 'func_button')
        conns = [x for x in btn.ch if x.name == 'connections']
        s.assertEqual(len(conns), 1); s.assertEqual(len(conns[0].kv), 2)               # both OnPressed kept, in connections
        s.assertIsNone(btn.get('OnPressed'))
        fx = smokestack.vmf_effects(s.vmf)                                             # the dust box: model *1 moved by its origin
        s.assertEqual(len(fx), 1)
        cls_, kv, ctr, ang, size = fx[0]
        s.assertEqual(cls_, 'func_dustmotes'); s.assertEqual([round(x) for x in ctr], [164, 32, 16]); s.assertEqual([round(x) for x in size], [128, 64, 32])
        sp = spotbeam.from_vmf(s.vmf)
        s.assertEqual([x.get('targetname') for x in sp], ['spot'])

    def test_cli_entities_only(s):
        r = subprocess.run([sys.executable, '-I', os.path.join(TOOLS, 'bsp2vmf_lite.py'), s.bsp, s.vmf, '--entities-only'], capture_output=True, text=True)
        s.assertEqual(r.returncode, 0, r.stderr); s.assertIn('other entities', r.stdout)
        s.assertIn('env_laser', s.classes()[1])


def blank():
    m = V.Map(watervol.TEMPLATE)
    for n in list(m.children(m.world)): m.remove_node(n)
    return m


class DryRuns(unittest.TestCase):
    def setUp(s):
        s.tmp = tempfile.mkdtemp()
        bsp = os.path.join(s.tmp, 'm.bsp'); fake_bsp(bsp); s.vmf = os.path.join(s.tmp, 'm.vmf')
        bsp2vmf_lite.main(bsp, s.vmf, entities=True, brushes_too=False)
    def tearDown(s): shutil.rmtree(s.tmp, ignore_errors=True)

    def test_laserhurt_dry_run_writes_nothing(s):
        m = blank(); m.new_entity('func_brush', [128, 0, 64], {'targetname': 'beam1'})
        src = os.path.join(s.tmp, 'in.vmap'); m.save(src); n0 = len(os.listdir(s.tmp))
        with open(src, 'rb') as f: before = f.read()
        r = subprocess.run([sys.executable, os.path.join(TOOLS, 'laserhurt.py'), src, s.vmf, '--dry-run'], capture_output=True, text=True)
        s.assertEqual(r.returncode, 0, r.stderr)
        s.assertIn('would add 2 trigger_hurt', r.stdout); s.assertIn('beam1_hurt', r.stdout)
        s.assertIn('zap_hurt (damage 50, starts off)', r.stdout)                          # env_beam: LightningStart -> the beam itself
        with open(src, 'rb') as f: s.assertEqual(f.read(), before)
        s.assertEqual(len(os.listdir(s.tmp)), n0)
        out = os.path.join(s.tmp, 'out.vmap')                                          # the real run from the BSP-made VMF
        r = subprocess.run([sys.executable, os.path.join(TOOLS, 'laserhurt.py'), src, s.vmf, out], capture_output=True, text=True)
        s.assertEqual(r.returncode, 0, r.stderr)
        r = subprocess.run([sys.executable, os.path.join(TOOLS, 'laserhurt.py'), out, s.vmf, '--dry-run'], capture_output=True, text=True)
        s.assertIn('would add 0 trigger_hurt', r.stdout)                               # rerun-safe

    def test_laserhurt_neighbouring_lasers_each_get_a_hurt(s):
        """a diagonal laser's hurt must not count as covering the lasers inside its bounding box, nor a chain sharing an end point"""
        ents = [('d1', '0 0 400', 'd1e', '384 0 200'), ('h1', '0 0 300', 'h1e', '384 0 300'),           # crossing fan in one plane
                ('c1', '0 500 0', 'c2', '0 500 300'), ('c2', '0 500 300', 'c3', '0 700 300')]          # chain: c2 starts where c1 ends
        txt = 'world\n{\n"classname" "worldspawn"\n}\n'; seen = set()
        for n, o, t, to in ents:
            txt += 'entity\n{\n"classname" "env_laser"\n"targetname" "%s"\n"LaserTarget" "%s"\n"damage" "500"\n"spawnflags" "1"\n"origin" "%s"\n}\n' % (n, t, o)
            if t not in [e[0] for e in ents] and t not in seen:
                seen.add(t); txt += 'entity\n{\n"classname" "info_target"\n"targetname" "%s"\n"origin" "%s"\n}\n' % (t, to)
        vmf = os.path.join(s.tmp, 'fan.vmf')
        with open(vmf, 'w') as f: f.write(txt)
        src = os.path.join(s.tmp, 'fan.vmap'); blank().save(src)
        r = subprocess.run([sys.executable, os.path.join(TOOLS, 'laserhurt.py'), src, vmf, '--dry-run'], capture_output=True, text=True)
        s.assertEqual(r.returncode, 0, r.stderr)
        s.assertIn('would add 4 trigger_hurt', r.stdout)

    def test_laserhurt_earlier_runs_hurt_does_not_hide_a_neighbour(s):
        """a hurt an earlier run added (old code, or a VMF that lacked the neighbour) is read as its thin segment, not its box"""
        las = lambda n, o, t, to: ('entity\n{\n"classname" "env_laser"\n"targetname" "%s"\n"LaserTarget" "%s"\n"damage" "500"\n"spawnflags" "1"\n'
                                    '"origin" "%s"\n}\nentity\n{\n"classname" "info_target"\n"targetname" "%s"\n"origin" "%s"\n}\n' % (n, t, o, t, to))
        w = 'world\n{\n"classname" "worldspawn"\n}\n'
        v1 = os.path.join(s.tmp, 'one.vmf'); v2 = os.path.join(s.tmp, 'two.vmf')
        with open(v1, 'w') as f: f.write(w + las('d1', '0 0 400', 'd1e', '384 0 200'))
        with open(v2, 'w') as f: f.write(w + las('d1', '0 0 400', 'd1e', '384 0 200') + las('h1', '0 0 300', 'h1e', '384 0 300'))
        src = os.path.join(s.tmp, 'one.vmap'); blank().save(src); out = os.path.join(s.tmp, 'one_out.vmap')
        r = subprocess.run([sys.executable, os.path.join(TOOLS, 'laserhurt.py'), src, v1, out], capture_output=True, text=True)
        s.assertEqual(r.returncode, 0, r.stderr); s.assertIn('added 1 trigger_hurt', r.stdout)
        r = subprocess.run([sys.executable, os.path.join(TOOLS, 'laserhurt.py'), out, v2, '--dry-run'], capture_output=True, text=True)
        s.assertEqual(r.returncode, 0, r.stderr)
        s.assertIn('would add 1 trigger_hurt along lasers: h1_hurt', r.stdout)            # d1 stays covered by its own hurt

    def test_laserhurt_needs_out_without_dry_run(s):
        r = subprocess.run([sys.executable, os.path.join(TOOLS, 'laserhurt.py'), 'a.vmap', s.vmf], capture_output=True, text=True)
        s.assertNotEqual(r.returncode, 0); s.assertIn('usage', r.stderr)

    def test_stage_d_dry_run_writes_nothing(s):
        root = os.path.join(s.tmp, 'root'); a = 'mg_test'
        os.makedirs(os.path.join(root, 'content', a, 'maps')); os.makedirs(os.path.join(root, 'source1', 'maps'))
        blank().save(os.path.join(root, 'content', a, 'maps', a + '.vmap'))
        shutil.copy(s.vmf, os.path.join(root, 'source1', 'maps', a + '.vmf'))
        r = subprocess.run([sys.executable, os.path.join(TOOLS, 'stage_d.py'), a, root, 'smoke,spotbeam', '--dry-run'], capture_output=True, text=True)
        s.assertEqual(r.returncode, 0, r.stderr)
        s.assertIn('dry run, nothing written', r.stdout)
        s.assertIn('1 func_dustmotes', r.stdout); s.assertIn('point_spotlight: 1 beams', r.stdout)
        s.assertFalse(os.path.exists(os.path.join(root, 'out')))


DECAL_VMT = b'"LightmappedGeneric"\n{\n "$basetexture" "decals/blood7"\n "$translucent" "1"\n}\n'
MOD_VMT = b'"DecalModulate"\n{\n "$basetexture" "decals/dirt"\n}\n'


class OverlayDecals(unittest.TestCase):
    def setUp(s):
        s.tmp = tempfile.mkdtemp(); s.c = AssetCtx(s.tmp); os.makedirs(os.path.join(s.c.content, 'materials', 'decals'))
        with open(os.path.join(s.c.content, 'materials', 'decals', 'have.vmat'), 'w') as f: f.write('x')
        s.csgo = FakeVPK({'materials/decals/blood7.vmt': DECAL_VMT, 'materials/decals/blood7.vtf': vtf_rgb(),
                          'materials/decals/dirt.vmt': MOD_VMT, 'materials/decals/dirt.vtf': vtf_rgb(),
                          'materials/decals/wall.vmt': DECAL_VMT})
        s.cs2 = FakeVPK({'materials/decals/stock.vmat_c': b'..F_OVERLAY..F_TRANSLUCENT', 'materials/decals/plain.vmat_c': b'..F_LAYERS..'})
        s._use = assets.overlay_use
        mats = {'materials/decals/%s.vmat' % n for n in ('blood7', 'dirt', 'wall', 'have', 'stock', 'plain', 'nosource')}
        assets.overlay_use = lambda m: (mats, {'materials/decals/wall.vmat'})
    def tearDown(s):
        assets.overlay_use = s._use; shutil.rmtree(s.tmp, ignore_errors=True)

    def test_verdicts(s):
        r = assets.overlay_decals(None, s.c, assets.Source(s.c, s.csgo, {}), s.cs2, {})
        v = {os.path.basename(k)[:-5]: x for k, x in r.items()}
        s.assertTrue(v['blood7'].startswith('built')); s.assertIn('DecalModulate', v['dirt'])
        s.assertIn('also on brush faces', v['wall']); s.assertEqual(v['have'], 'in the addon already')
        s.assertIn('F_OVERLAY', v['stock']); s.assertIn('without F_OVERLAY', v['plain']); s.assertEqual(v['nosource'], 'no CS:GO source')
        t = s.c.files['materials/decals/blood7.vmat'].decode()
        s.assertIn('csgo_static_overlay', t); s.assertIn('materials\\decals\\blood7_mask.png', t)
        s.assertIn('materials/decals/blood7.png', s.c.files); s.assertIn('materials/decals/blood7_mask.png', s.c.files)
        s.assertNotIn('materials/decals/wall.vmat', s.c.files); s.assertNotIn('materials/decals/have.vmat', s.c.files)
        s.assertTrue(any('overlay decals not rebuilt' in t and 'wall.vmat' in t for t in s.c.todo))

    def test_apply_writes_new_files_only(s):
        files = {'materials/decals/have.vmat': b'new', 'materials/decals/blood7.vmat': b'vmat', '../escape.txt': b'no'}
        n, kept = assets.write_new_files(files, s.c.content)
        s.assertEqual(n, 1)
        s.assertEqual(sorted(kept), ['../escape.txt', 'materials/decals/have.vmat'])
        with open(os.path.join(s.c.content, 'materials', 'decals', 'have.vmat')) as f: s.assertEqual(f.read(), 'x')   # never overwritten
        s.assertFalse(os.path.exists(os.path.join(s.c.root, 'content', 'escape.txt')))

    def test_cli_needs_dash_for_apply(s):
        with s.assertRaises(SystemExit):
            assets.main(['overlay-decals', 'x.vmap', s.c.content, os.path.join(s.tmp, 'o'), '--apply'])
        with s.assertRaises(SystemExit):
            assets.main(['upgrade-blends', 'x.vmap', s.c.content, '-'])


class StageCStockOverlays(unittest.TestCase):
    """stage C overlays: a material CS2 ships itself is no longer listed as 'vmat not in addon' (12 ports' TO CHECK lines were these)"""
    def test_stock_listed_apart(s):
        import stage_c
        tmp = tempfile.mkdtemp()
        try:
            c = AssetCtx(tmp); os.makedirs(c.content); c.cs2v = FakeVPK({'materials/decals/stock.vmat_c': b'F_OVERLAY'})
            old = stage_c.overlay_materials
            stage_c.overlay_materials = lambda m: ['materials/decals/stock.vmat', 'materials/decals/miss.vmat']
            try: stage_c.overlays(None, c)
            finally: stage_c.overlay_materials = old
            s.assertEqual(c.overlay_skipped, ['materials/decals/miss.vmat (vmat not in addon)'])
            s.assertEqual(c.overlay_stock, ['materials/decals/stock.vmat'])
            s.assertTrue(any(t.startswith('overlays on stock CS2 materials') and 'stock.vmat' in t for t in c.todo))
            s.assertFalse(any(t.startswith('overlay materials not converted') and 'stock.vmat' in t for t in c.todo))
            c2 = AssetCtx(tmp); stage_c.overlays(None, c2, only=['materials/decals/stock.vmat'])   # no CS2 VPK staged: as before
            s.assertEqual(c2.overlay_skipped, ['materials/decals/stock.vmat (vmat not in addon)'])
        finally: shutil.rmtree(tmp, ignore_errors=True)

if __name__ == '__main__':
    unittest.main()
