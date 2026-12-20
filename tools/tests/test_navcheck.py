"""navcheck.py: synthetic v36 navs written in the test (two islands, a jump, a one-way drop into a dead end, a ladder with no top
area, an empty nav), checked for islands, drops, traps, jumps, ladders, and spawns / sites / points over the main island.
One test builds a small .vmap with create/primitives.py (skipped without create/). No game files.

  python -m unittest discover -s tools/tests -p "test_navcheck.py" -v
"""
import json, os, shutil, struct, sys, tempfile, unittest, io, contextlib
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import navradar as NR
import navcheck as NC
from test_navradar import kv3, tail


def sq(x0, y0, x1, y1, z):
    return [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]


# 1 floor z 0; 2 next to it at z 48 (two-way: a jump); 3 at z -100 below 2's far edge (2 -> 3 only: a drop into a dead end);
# 4 far away (a second island). One ladder from area 1 with no top area.
AREAS = [(1, sq(0, 0, 512, 512, 0)), (2, sq(512, 0, 1024, 512, 48)), (3, sq(1024, 0, 1536, 512, -100)), (4, sq(3000, 3000, 3064, 3064, 0))]
LINKS = {1: {1: [2]}, 2: {3: [1], 1: [3]}}            # area -> edge -> [other area]


def write_nav(areas=AREAS, links=LINKS, ladders=((9, (0, 0, 0, 0, 1, 0, 0)),), crouch=(2,)):
    b = bytearray(struct.pack('<IIIB', NR.MAGIC, 36, 1, 1)) + struct.pack('<H', 0) + b'\0'
    def align(): b.extend(b'\0' * (-len(b) % 8))
    align(); b += kv3()
    corners = [c for _, cs in areas for c in cs]
    b += struct.pack('<I', len(corners)) + b''.join(struct.pack('<3f', *c) for c in corners)
    b += struct.pack('<I', len(areas))
    for i in range(len(areas)): b += struct.pack('<B', 4) + struct.pack('<4I', *range(4 * i, 4 * i + 4)) + struct.pack('<I', NR.NO_MOVABLE)
    b += struct.pack('<I', 0) + struct.pack('<I', 0)
    align(); b += kv3()
    b += struct.pack('<I', len(areas))
    for i, (aid, cs) in enumerate(areas):
        b += struct.pack('<IqB', aid, NC.CROUCH if aid in crouch else 0, 0) + struct.pack('<I', i) + struct.pack('<f', 0)
        for e in range(4):
            o = links.get(aid, {}).get(e, [])
            b += struct.pack('<I', len(o)) + b''.join(struct.pack('<II', x, 0) for x in o)
        b += struct.pack('<B', 0) + struct.pack('<I', 0) + struct.pack('<I', 0) + struct.pack('<I', 0)
    b += struct.pack('<I', len(ladders))
    for lid, ids in ladders:
        b += struct.pack('<If3f3ffI', lid, 32, 100, 100, 128, 100, 100, 0, 128, 0) + struct.pack('<7I', *ids)
    b += tail()
    align(); b += kv3(); align(); b += kv3()
    return bytes(b)


def nav(data=None):
    data = data or write_nav()
    return NR.read_nav(data, full=True), data


def codes(found):
    out = {}
    for f in found: out.setdefault(f['code'], []).append(f['text'])
    return out


class Check(unittest.TestCase):
    def test_reads_to_eof(self):
        n, d = nav()
        self.assertEqual(n['end'], len(d)); self.assertEqual(n['gen']['hulls'][0]['max_climb'], 16)

    def test_islands_drops_traps_jumps_ladders(self):
        found, s = NC.check(*nav())
        c = codes(found)
        self.assertEqual([x['areas'] for x in s['islands']], [3, 1])
        self.assertEqual(s['crouch_areas'], 1)
        self.assertIn('2 islands', c['islands'][0])
        self.assertEqual(s['drops'], 1); self.assertIn('2 -> 3 (-148 u)', c['drop'][0])
        self.assertEqual(s['traps'], 1); self.assertIn('(3)', c['trap'][0])
        self.assertEqual(s['jumps'], 1); self.assertIn('1 <-> 2 rises 48 u', c['jump'][0])
        self.assertEqual(s['ladders_unlinked'], 1); self.assertIn('no top area', c['ladder_end'][0])
        self.assertIn('custom_data', c)                                          # a dummy block: reported, not fatal
        self.assertEqual([f for f in found if f['severity'] == 'error'], [])
        self.assertAlmostEqual(s['islands'][0]['m2'], 3 * 512 * 512 * NC.M2, delta=0.1)

    def test_points_and_volumes(self):
        pts = [('terrorist spawn', (100, 100, 8)), ('ct spawn', (3030, 3030, 8)), ('void', (9000, 9000, 0)), ('high', (100, 100, 400)),
               ('near the edge', (520, 520, 40))]
        vols = [('func_buyzone ok', ((0, 0, 0), (256, 256, 128))), ('func_bomb_target off', ((3000, 3000, 0), (3064, 3064, 64))),
                ('func_buyzone wide', ((-2000, -100, 0), (900, 300, 72)))]   # centre over no area, but area 1's centre is inside
        found, s = NC.check(*nav(), points=pts, volumes=vols)
        off = codes(found)['off_island']
        self.assertEqual(len(off), 4, off)
        txt = ' | '.join(off)
        self.assertIn('ct spawn', txt); self.assertIn('island 2', txt); self.assertIn('void', txt); self.assertIn('high', txt)
        self.assertIn('func_bomb_target off', txt)
        self.assertNotIn('terrorist spawn', txt); self.assertNotIn('buyzone', txt)
        self.assertEqual([p['what'] for p in s['placed'] if p['ok']], ['terrorist spawn', 'near the edge', 'func_buyzone ok', 'func_buyzone wide'])
        found, _ = NC.check(*nav(), points=pts, volumes=vols, lobby=True)   # holding-room maps: warnings, not errors
        c = codes(found)
        self.assertNotIn('off_island', c); self.assertEqual(len(c['off_island_lobby']), 4)
        self.assertTrue(all(f['severity'] == 'warning' for f in found if f['code'] == 'off_island_lobby'))

    def test_empty_and_min_areas(self):
        found, _ = NC.check(*nav(write_nav(areas=[], links={}, ladders=())))
        self.assertEqual(codes(found).keys() & {'no_areas'}, {'no_areas'})
        found, _ = NC.check(*nav(), min_areas=10)
        self.assertIn('few_areas', codes(found))
        found, _ = NC.check(*nav())
        self.assertIn('small_nav', codes(found))

    def test_scc(self):
        comps = NC.scc(4, {0: {1}, 1: {0, 2}, 2: {3}, 3: {2}})
        self.assertEqual(sorted(sorted(c) for c in comps), [[0, 1], [2, 3]])


class Cli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.nav = os.path.join(self.tmp, 'm.nav')
        with open(self.nav, 'wb') as f: f.write(write_nav())
    def tearDown(self): shutil.rmtree(self.tmp, ignore_errors=True)

    def run_main(self, *args):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf): code = NC.main([self.nav] + list(args))
        return code, buf.getvalue()

    def test_exit_codes(self):
        code, out = self.run_main()
        self.assertEqual(code, 0); self.assertIn('NavGenVersion 13', out); self.assertIn('bot behaviour not In-game verified', out)
        code, out = self.run_main('--points', 'spawn:100,100,8', 'far:3030,3030,8', '--json')
        self.assertEqual(code, 1)
        r = json.loads(out)
        self.assertEqual(r['errors'], 1); self.assertEqual(r['level'], 'untested'); self.assertIn('far', r['findings'][-1]['text'])
        code, _ = self.run_main('--points', 'far:3030,3030,8', '--lobby')
        self.assertEqual(code, 0)
        code, _ = self.run_main('--min-areas', '50')
        self.assertEqual(code, 1)
        bad = os.path.join(self.tmp, 'bad.nav')
        with open(bad, 'wb') as f: f.write(b'\0' * 40)
        with contextlib.redirect_stderr(io.StringIO()): self.assertEqual(NC.main([bad]), 2)

    def test_vmap_spawns(self):
        import cs2mcp_fixtures as F
        try: F.need_create()
        except unittest.SkipTest as ex: self.skipTest(str(ex))
        build = r'''
import os, sys
sys.path.insert(0, CREATE)
import vmapgen, vmaplib, primitives as P
sys.path.append(TOOLS)
import fgdcat
P.CATALOG = fgdcat.Catalog.from_texts([FGD_CORE, FGD_GAME])
d = vmapgen.open_map(os.path.join(TOOLS, 'box_template.vmap'), os.path.dirname(OUT))
P.entity('info_player_terrorist', (100, 100, 8), group='t')
P.entity('info_player_counterterrorist', (3030, 3030, 8), group='t')
vmaplib.ent('func_buyzone', (128, 128, 0), group='t', box_mins='-64 -64 0', box_maxs='64 64 64')
vmapgen.finish(d, OUT, group='t', first_run_cleanup=True)
'''
        vmap = F.make_map(os.path.join(self.tmp, 'addon', 'maps', 'm.vmap'), build)
        pts, vols = NC.vmap_targets(vmap)
        self.assertEqual(sorted(p[0].split()[0] for p in pts), ['info_player_counterterrorist', 'info_player_terrorist'])
        self.assertEqual(len(vols), 1)
        code, out = self.run_main('--vmap', vmap)
        self.assertEqual(code, 1)
        self.assertIn('info_player_counterterrorist', out); self.assertNotIn('error\toff_island\tinfo_player_terrorist', out)


if __name__ == '__main__':
    unittest.main()
