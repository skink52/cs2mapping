"""Basic tests for map-editing passes that had none (14 Dec 2026): each pass runs on a small map built on tools/box_template.vmap,
the way stage_d / run_pass call it (run(m, c) with stage C's Ctx), and the test checks the entity or change it is meant to make.
No map content, no CS2.

  python -m unittest discover -s tools/tests -p "test_passes_basic.py" -v
"""
import os, subprocess, sys, tempfile, unittest
TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)
import dmx, vmapedit as V, watervol as W
from stage_c import Ctx

FLOOR = b'materials/dev/reflectivity_50.vmat'


def blank():
    m = V.Map(W.TEMPLATE)
    for n in list(m.children(m.world)): m.remove_node(n)
    return m


def add_box(m, mn, mx, mat=FLOOR, ent=None):
    tm = V.Map(W.TEMPLATE); tnode = tm.children(tm.world)[0]
    parent = m.world if ent is None else ent
    dmx.geta(m.E[parent], b'children')[2].append(W.box(m, tm, tnode, list(mn), list(mx), mat))


def room(m):
    """a closed 1024 x 1024 x 256 room (floor, roof, four walls, 16 thick) around the origin"""
    for mn, mx in (((-512, -512, -16), (512, 512, 0)), ((-512, -512, 256), (512, 512, 272)), ((-528, -512, 0), (-512, 512, 256)),
                   ((512, -512, 0), (528, 512, 256)), ((-512, -528, 0), (512, -512, 256)), ((-512, 512, 0), (512, 528, 256))):
        add_box(m, mn, mx)


def reload(m, d):
    p = os.path.join(d, 'x.vmap'); m.save(p); return V.Map(p)


def conns(m):
    return [m.conn_tuple(c) for _, c in m.all_conns()]


VMF = '''world
{
\t"id" "1"
\t"classname" "worldspawn"
}
entity
{
\t"id" "2"
\t"classname" "env_laser"
\t"targetname" "beam1"
\t"LaserTarget" "beam1_end"
\t"damage" "100"
\t"spawnflags" "1"
\t"origin" "0 0 64"
}
entity
{
\t"id" "3"
\t"classname" "info_target"
\t"targetname" "beam1_end"
\t"origin" "256 0 64"
}
entity
{
\t"id" "4"
\t"classname" "func_button"
\t"targetname" "btn"
\t"origin" "0 64 32"
\tconnections
\t{
\t\t"OnPressed" "beam1,Toggle,,0,-1"
\t\t"OnPressed" "door1,Open,,0,-1"
\t}
}
'''


class Passes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.d = self.tmp.name
        self.c = Ctx('mg_test', self.d)

    def tearDown(self): self.tmp.cleanup()

    def test_respawnable(self):
        import respawnable
        m = blank()
        m.new_entity('prop_physics_respawnable', [0, 0, 0], {'model': 'models/x.vmdl', 'RespawnTime': '30'})
        msg = respawnable.run(m)
        self.assertIn('1 prop_physics_respawnable', msg)
        m = reload(m, self.d)
        self.assertEqual(m.by_class('prop_physics_respawnable'), [])
        p = m.by_class('prop_physics')[0]; name = m.name(p)
        self.assertTrue(name)
        self.assertEqual(m.P(p, 'RespawnTime', None), None)
        self.assertEqual(m.P(m.by_class('point_template')[0], 'Template01'), name)
        self.assertIn(('OnBreak', name + '_respawn', 'ForceSpawn', '', 30.0, -1), [tuple(t) for t in conns(m)])
        self.assertEqual(respawnable.run(m), 'respawnable: none')                         # re-runnable

    def test_tesla(self):
        import tesla
        m = blank()
        m.new_entity('point_tesla', [0, 0, 64], {'targetname': 'zap', 'm_Color': '255 0 0', 'm_flRadius': '100'})
        b = m.new_entity('logic_relay', [0, 0, 0], {'targetname': 'r'})
        m.add_conn(b, 'OnTrigger', 'zap', 'TurnOn'); m.add_conn(b, 'OnTrigger', 'zap', 'TurnOff', '', 5.0)
        self.assertEqual(tesla.run(m, self.c), 1)
        self.assertEqual(m.by_class('point_tesla'), [])
        ps = m.by_class('info_particle_system')[0]
        self.assertEqual(m.P(ps, 'effect_name'), 'particles/port_tesla/tesla_ff0000.vpcf')
        self.assertIn('particles/port_tesla/tesla_ff0000.vpcf', self.c.files)
        self.assertEqual(sorted(t[2] for t in conns(m)), ['Start', 'Stop'])

    def test_firefx(self):
        import firefx
        m = blank()
        m.new_entity('env_fire', [0, 0, 0], {'targetname': 'fire1', 'firesize': '64', 'health': '20', 'spawnflags': '16', 'damagescale': '1'})
        r = m.new_entity('logic_relay', [0, 0, 0], {'targetname': 'r'})
        m.add_conn(r, 'OnTrigger', 'fire1', 'StartFire'); m.add_conn(r, 'OnTrigger', 'fire1', 'Extinguish', '', 3.0)
        firefx.run(m, self.c)
        names = {m.name(e): m.cls(e) for e in m.entities()}
        self.assertEqual(names.get('fire1_fx'), 'info_particle_system')
        self.assertEqual(names.get('fire1_hurt'), 'trigger_hurt')
        t = conns(m)
        self.assertIn('fire1_fx', [x[1] for x in t if x[2] == 'Start'])
        self.assertIn('fire1_hurt', [x[1] for x in t if x[2] == 'Enable'])
        self.assertTrue(any(x[1] == 'fire1_fx' and x[2] == 'Kill' for x in t))           # burns out after its health (20 s)
        self.assertTrue(any(x[1] == 'fire1_hurt' and x[2] == 'Disable' for x in t))      # Extinguish

    def test_lightwall(self):
        import lightwall
        m = blank(); room(m)
        near = m.new_entity('light_omni2', [500, 0, 128], {'targetname': 'near'})          # 12 u off the +x wall
        mid = m.new_entity('light_omni2', [0, 0, 128], {'targetname': 'mid'})
        moved, skipped = lightwall.run(m, 24.0)
        self.assertEqual([x[0] for x in moved], ['near'])
        self.assertEqual(skipped, 0)
        self.assertAlmostEqual(m.origin(near)[0], 488.0, places=3)
        self.assertEqual(m.origin(mid), [0, 0, 128])

    def test_waterprobe(self):
        import waterprobe
        m = blank()
        w = m.new_entity('func_water', [0, 0, 0], {})
        add_box(m, (-400, -100, -64), (400, 100, 0), b'materials/test/water.vmat', ent=w)
        for x in (-256, 256):
            m.new_entity('env_combined_light_probe_volume', [x, 0, 0], {'box_mins': '-256 -256 -128', 'box_maxs': '256 256 128', 'indoor_outdoor_level': '1'})
        self.assertEqual(waterprobe.run(m, self.c), 1)
        new = m.by_class('env_combined_light_probe_volume')[-1]
        self.assertEqual(int(float(m.P(new, 'indoor_outdoor_level'))), 2)
        self.assertEqual(waterprobe.run(m, self.c), 0)                                   # its own volume holds the surface now

    def test_skyvis(self):
        import skyvis
        sky = b'materials/tools/toolsskybox.vmat'
        def shells(walls):
            m = blank(); room(m)
            if not walls: m.remove_node([n for n in m.children(m.world) if m.type(n) == b'CMapMesh'][2])                          # take the -x wall out: the room leaks
            add_box(m, (-2048, -2048, 1024), (2048, 2048, 1040), sky)                       # a slab over everything, no spawn inside
            add_box(m, (-600, -600, -100), (600, 600, 400), sky)                           # a shell around the room
            m.new_entity('info_player_terrorist', [0, 0, 8], {})
            skyvis.run(m, self.c)
            return [bool(m.g(n, b'visexclude')) for n in [n for n in m.children(m.world) if m.type(n) == b'CMapMesh'][-2:]]
        self.assertEqual(shells(True), [False, True])                                       # sealed room: the shell leaves vis
        self.assertTrue(self.c.todo)
        self.assertEqual(shells(False), [False, False])                                     # leaky room: the shell stays

    def test_droppedio(self):
        import droppedio
        vmf = os.path.join(self.d, 'mg_test.vmf'); open(vmf, 'w').write(VMF)
        m = blank()
        m.new_entity('func_button', [0, 64, 32], {'targetname': 'btn'})
        m.new_entity('func_brush', [0, 0, 64], {'targetname': 'beam1'})
        droppedio.run(m, self.c, vmf)
        rep = self.c.files.get('maps/mg_test_dropped_io.txt', b'').decode()
        self.assertIn('btn', rep, rep)
        self.assertIn('beam1', rep)
        self.assertIn('door1', rep)
        self.assertEqual(droppedio.run(m, self.c, os.path.join(self.d, 'none.vmf')), 0)

    def test_laserhurt(self):
        vmf = os.path.join(self.d, 'mg_test.vmf'); open(vmf, 'w').write(VMF)
        m = blank()
        b = m.new_entity('func_button', [0, 64, 32], {'targetname': 'btn'})
        m.new_entity('func_brush', [128, 0, 64], {'targetname': 'beam1'})
        m.add_conn(b, 'OnPressed', 'beam1', 'Toggle')
        src, out = os.path.join(self.d, 'in.vmap'), os.path.join(self.d, 'out.vmap'); m.save(src)
        r = subprocess.run([sys.executable, os.path.join(TOOLS, 'laserhurt.py'), src, vmf, out], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        o = V.Map(out)
        h = [e for e in o.by_class('trigger_hurt') if o.name(e) == 'beam1_hurt']
        self.assertEqual(len(h), 1)
        self.assertEqual(o.P(h[0], 'StartDisabled'), '0')                                  # spawnflags 1: the beam starts on
        self.assertIn(('OnPressed', 'beam1_hurt', 'Toggle'), [tuple(t[:3]) for t in conns(o)])

    def test_uvflip_leaves_floors(self):
        import uvflip
        m = blank()
        add_box(m, (-64, -64, -16), (64, 64, 0), b'materials/test/torch.vmat')
        self.assertEqual(uvflip.run(m, ['nomatch']), 0)
        n = uvflip.run(m, ['torch'])
        self.assertEqual(uvflip.run(m, ['torch']), 0)                                     # rerun-safe
        self.assertLessEqual(n, 4)                                                         # only the four sides can flip, never the top or bottom

    def test_probefill(self):
        import probefill
        m = blank()
        old = m.new_entity('env_combined_light_probe_volume', [0, 0, 0], {'box_mins': '-64 -64 -64', 'box_maxs': '64 64 64', 'indoor_outdoor_level': '0'})
        for x in (0, 3000):
            m.new_entity('info_player_terrorist', [x, 0, 0], {})
        n = probefill.run(m, self.c)
        self.assertGreaterEqual(n, 2)                                                     # at least one tile per cluster
        vols = m.by_class('env_combined_light_probe_volume')
        self.assertEqual(len(vols), n + 1)
        self.assertEqual(m.P(old, 'indoor_outdoor_level'), '1')                            # the existing volume is kept above the tiles
        for e in vols[1:]:
            size = [b - a for a, b in zip(*[[float(v) for v in m.P(e, k).split()] for k in ('box_mins', 'box_maxs')])]
            self.assertLessEqual(max(size[:2]), probefill.TILE + 1e-6)
        for x in (0, 3000):                                                                # each spawn is inside a tile
            self.assertTrue(any(all(float(m.P(e, 'box_mins').split()[k]) + m.origin(e)[k] <= p <= float(m.P(e, 'box_maxs').split()[k]) + m.origin(e)[k]
                                    for k, p in enumerate([x, 0, 0])) for e in vols[1:]))

    def test_probecover(self):
        import probecover
        def build():
            m = blank()
            m.new_entity('env_combined_light_probe_volume', [0, 0, 0], {'box_mins': '-256 -256 -256', 'box_maxs': '256 256 256'})
            inside = m.new_entity('func_brush', [0, 0, 0], {'targetname': 'in'}); add_box(m, (-32, -32, 0), (32, 32, 64), ent=inside)
            out = m.new_entity('func_breakable', [1000, 0, 0], {'targetname': 'out'}); add_box(m, (968, -32, 0), (1032, 32, 64), ent=out)
            return m
        m = build(); probecover.run(m, self.c)
        self.assertEqual(len(m.by_class('env_combined_light_probe_volume')), 1)            # report only
        todo = [t for t in self.c.todo if 'not fully inside' in t]
        self.assertTrue(todo and 'func_breakable out' in todo[0] and 'func_brush in' not in todo[0], self.c.todo)
        m = build(); probecover.run(m, self.c, fix=True)
        vols = m.by_class('env_combined_light_probe_volume')
        self.assertEqual(len(vols), 2)
        self.assertGreater(m.origin(vols[1])[0], 900)

    def test_restore_ents(self):
        vmf = os.path.join(self.d, 'mg_test.vmf')
        open(vmf, 'w').write(VMF + '''entity
{
\t"id" "5"
\t"classname" "func_button"
\t"targetname" "btn2"
\t"wait" "3"
\t"origin" "200 0 32"
\tsolid
\t{
\t\t"id" "6"
\t\tside
\t\t{
\t\t\t"id" "7"
\t\t\t"plane" "(199 -1 31) (201 -1 31) (201 1 31)"
\t\t}
\t\tside
\t\t{
\t\t\t"id" "8"
\t\t\t"plane" "(199 -1 33) (201 1 33) (201 -1 33)"
\t\t}
\t}
\tconnections
\t{
\t\t"OnPressed" "door1,Open,,0.5,1"
\t}
}
''')
        m = blank()
        b = m.new_entity('func_button', [0, 64, 32], {'targetname': 'btn', 'wait': '1'})
        add_box(m, (-8, 56, 24), (8, 72, 40), b'materials/tools/toolsinvisible.vmat', ent=b)
        src, out = os.path.join(self.d, 'in.vmap'), os.path.join(self.d, 'out.vmap'); m.save(src)
        r = subprocess.run([sys.executable, os.path.join(TOOLS, 'restore_ents.py'), src, vmf, out, 'btn2'], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        o = V.Map(out)
        e = [x for x in o.by_class('func_button') if o.name(x) == 'btn2']
        self.assertEqual(len(e), 1)
        self.assertEqual(o.origin(e[0]), [200, 0, 32])
        self.assertEqual(o.P(e[0], 'wait'), '3')
        self.assertEqual([tuple(o.conn_tuple(c)) for c in o.conns(e[0])], [('OnPressed', 'door1', 'Open', '', 0.5, 1)])
        lo, hi = o.bounds(e[0])
        self.assertEqual([round(x) for x in lo + hi], [199, -1, 31, 201, 1, 33])
        self.assertEqual([x for x in o.by_class('func_button') if o.name(x) == 'btn'] != [], True)  # the template stays


if __name__ == '__main__':
    unittest.main()
