"""Default stage C steps that had no tests: pbrmatch's surface values, visfit's box fitting and hint replacement, stage_c.py's entity
conversions (wall, equip, push, cmd, roundcfg, score, speed, io, dead, rendermode, renderamt) and the pure parts of ropes, steam,
particles, beams and ovlquad. Small maps built on tools/box_template.vmap, a fake stock index and a fake VPK listing; no CS2.

  python -m unittest discover -s tools/tests -p "test_stage_c_steps.py" -v
"""
import json, math, os, shutil, sys, tempfile, unittest
import numpy as np
TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)
import dmx, vmapedit as V, watervol as W   # noqa: E402
import stage_c, pbrmatch as PB, visfit, ropes, steam, particles, beams, ovlquad   # noqa: E402
from stage_c import Ctx   # noqa: E402


def blank():
    m = V.Map(W.TEMPLATE)
    for n in list(m.children(m.world)): m.remove_node(n)
    return m


def add_box(m, mn, mx, ent=None, mat=b'materials/dev/reflectivity_50.vmat'):
    tm = V.Map(W.TEMPLATE); tnode = tm.children(tm.world)[0]
    dmx.geta(m.E[m.world if ent is None else ent], b'children')[2].append(W.box(m, tm, tnode, list(mn), list(mx), mat))


def conns(m, e=None):
    return [m.conn_tuple(c) for x, c in m.all_conns() if e is None or x == e]


class TempCtx(unittest.TestCase):
    ADDON = 'mg_steptest'

    def setUp(self):
        self.d = tempfile.mkdtemp(prefix='stagec_')
        self.c = Ctx(self.ADDON, self.d)

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)


# ------------------------------------------------------------------ pbrmatch
class Pbr(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = tempfile.mkdtemp(prefix='pbrix_')
        p = os.path.join(cls.d, 'ix.json')
        rows = [{'path': 'materials/brick/hr_brick_white_01.vmat', 'shader': 'csgo_complex', 'sp': 'brick', 'fam': 'brick',
                 'stems': ['hr_brick_white_01'], 'rough': 0.71, 'metal': 0.0},
                {'path': 'materials/metal/metal_shiny_plate.vmat', 'shader': 'csgo_complex', 'sp': 'metal', 'fam': 'metal',
                 'stems': ['metal_shiny_plate'], 'rough': 0.35, 'metal': 1.0}]
        fams = {'metal': {'n': 40, 'rough': 0.59, 'metal': 0.0, 'metallic_share': 0.1},
                'water': {'n': 6, 'rough': 0.03, 'metal': 0.0, 'metallic_share': 0.0},
                'brick': {'n': 20, 'rough': 0.8, 'metal': 0.0, 'metallic_share': 0.0}}
        with open(p, 'w') as f: json.dump({'rows': rows, 'families': fams, 'surfaceprops': ['metal', 'Wood', 'brick']}, f)
        cls.ix = PB.Index(p)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)

    def sv(self, mat, **kv):
        return PB.surface_values(self.ix, mat, {('$' + k): v for k, v in kv.items()})

    def test_metal_without_envmap_is_family_median_not_metallic(self):
        rough, metal, why, hit, cu = self.sv('materials/x/rusty_thing', surfaceprop='metal')
        self.assertEqual((rough, metal, hit, cu), (0.59, 0.0, None, None))
        self.assertTrue(why.startswith('family metal'))

    def test_metal_with_envmap_gets_a_shine_cue(self):
        rough, metal, why, hit, cu = self.sv('materials/x/rusty_thing', surfaceprop='metal', envmap='env_cubemap')
        self.assertEqual((rough, metal), (0.59, 0.0))                       # metalness never from surface_values on a family guess
        self.assertEqual(cu, (1.0, PB.SHINY_ROUGH, ''))
        s, r, mask = self.sv('m', surfaceprop='metal', envmap='env_cubemap', envmaptint='[.1 .1 .1]', envmapmask='x/mask')[4]
        self.assertAlmostEqual(s, 0.1); self.assertAlmostEqual(r, PB.SHINY_ROUGH + (PB.S1_ROUGH - PB.SHINY_ROUGH) * 0.9)
        self.assertEqual(mask, '$envmapmask')
        self.assertIsNone(self.sv('m', surfaceprop='metal', envmap='env_cubemap', envmaptint='0 0 0')[4])   # a black tint is no shine
        self.assertIsNone(self.sv('m', surfaceprop='metal', envmap='0')[4])

    def test_phong_cue(self):
        s, r, mask = self.sv('m', phong='1', phongexponent='20', bumpmap='x/n')[4]
        self.assertAlmostEqual(r, PB.phong_rough(20)); self.assertEqual(mask, '$bumpmap')
        self.assertEqual(PB.phong_rough(1e6), 0.2); self.assertAlmostEqual(PB.phong_rough(0), (2 / 3.0) ** 0.25)   # exponent floored at 1

    def test_min_rough_floor(self):
        self.assertEqual(self.sv('materials/x/pond', surfaceprop='water')[0], PB.MIN_ROUGH)

    def test_unknown_surface_is_importer_default(self):
        for sp in ('default', 'unobtainium', None):
            kv = {} if sp is None else {'surfaceprop': sp}
            rough, metal, why, hit, cu = self.sv('materials/x/thing', **kv)
            self.assertEqual((rough, metal, hit), (PB.S1_ROUGH, 0.0, None), sp)
            self.assertIn('importer default', why)

    def test_name_match_wins_and_only_for_the_main_layer(self):
        rough, metal, why, hit, _ = self.sv('materials/x/metal_shiny_plate', surfaceprop='brick')
        self.assertEqual((rough, metal), (0.35, 1.0)); self.assertTrue(why.startswith('name '))
        self.assertIsNone(PB.surface_values(self.ix, 'materials/x/metal_shiny_plate', {'$surfaceprop2': 'brick'}, '$surfaceprop2')[3])
        self.assertIsNone(self.ix.by_name('materials/x/black', 'black'))     # too generic a name to be the same art

    def test_set_get_round_trip(self):
        plain = 'Layer0\n{\n\tshader "csgo_complex.vfx"\n\tTextureRoughness "materials/default/default_rough.tga"\n}\n'
        t = PB._set(plain, 'TextureRoughness', '[0.500 0.500 0.500 0.000]')
        self.assertEqual(PB._get(t, 'TextureRoughness'), '[0.500 0.500 0.500 0.000]')
        self.assertEqual(t.count('TextureRoughness'), 1)
        t = PB._set(t, 'TextureMetalness', '[0.000 0.000 0.000 0.000]')            # new key: after the shader line, file's style
        self.assertIn('shader "csgo_complex.vfx"\n\tTextureMetalness "[0.000', t)
        quoted = 'Layer0\n{\n\t"shader"\t\t"csgo_complex.vfx"\n\t"TextureNormal"\t\t"a.tga"\n}\n'
        q = PB._set(PB._set(quoted, 'TextureNormal', 'b.tga'), 'F_DETAIL_TEXTURE', '1')
        self.assertEqual((PB._get(q, 'TextureNormal'), PB._get(q, 'F_DETAIL_TEXTURE')), ('b.tga', '1'))
        self.assertIn('"TextureNormal"\t\t"b.tga"', q); self.assertIn('"F_DETAIL_TEXTURE"\t\t"1"', q)
        self.assertEqual(PB._set(q, 'TextureNormal', 'b.tga'), q)                   # same value: same text

    def test_family_tex_stem_and_surface_names(self):
        self.assertEqual(PB.family('world.metalvehicle'), 'metal'); self.assertEqual(PB.family(''), '')
        self.assertEqual(PB.tex_stem('materials/x/hr_brick_white_01_color_psd_e618d81f_Color1.png'), 'hr_brick_white_01')
        self.assertEqual(PB.cs2_surface('wood_crate', self.ix.surf), 'Wood')
        self.assertIsNone(PB.cs2_surface('default', self.ix.surf)); self.assertIsNone(PB.cs2_surface('unobtainium', self.ix.surf))


# ------------------------------------------------------------------ visfit
class Visfit(unittest.TestCase):
    def covered(self, boxes):
        out = []
        for a, b in boxes:
            out += [(x, y, z) for x in range(a[0], b[0]) for y in range(a[1], b[1]) for z in range(a[2], b[2])]
        return out

    def test_boxes_from_cells_cover_exactly_once(self):
        self.assertEqual(visfit.boxes_from_cells({(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0)}), [((0, 0, 0), (2, 2, 1))])
        cells = {(0, 0, 0), (1, 0, 0), (2, 0, 0), (0, 1, 0), (0, 2, 0), (5, 5, 5), (0, 0, 1)}
        cov = self.covered(visfit.boxes_from_cells(cells))
        self.assertEqual(len(cov), len(set(cov))); self.assertEqual(set(cov), cells)
        self.assertEqual(visfit.boxes_from_cells(set()), [])

    def test_merge_boxes_joins_own_cells_but_never_over_the_other_type(self):
        own = {(0, 0, 0), (1, 0, 0)}
        boxes = [((0, 0, 0), (1, 1, 1)), ((1, 0, 0), (2, 1, 1))]
        self.assertEqual(visfit.merge_boxes(boxes, own, set()), [((0, 0, 0), (2, 1, 1))])
        own = {(0, 0, 0), (2, 0, 0)}
        self.assertEqual(sorted(visfit.merge_boxes([((0, 0, 0), (1, 1, 1)), ((2, 0, 0), (3, 1, 1))], own, {(1, 0, 0)})),
                         [((0, 0, 0), (1, 1, 1)), ((2, 0, 0), (3, 1, 1))])

    def test_clip_hints_shrinks_to_play_air(self):
        P = np.zeros((8, 8, 8), bool); P[1:3, 1:3, 0:2] = True                        # 16-unit voxels: air in x,y 16..48, z 0..32
        lo = np.zeros(3)
        out = visfit.clip_hints([('Low', np.array([0., 0, 0]), np.array([128., 128, 128]))], P, lo, 16.0, grid=16.0)
        self.assertEqual(len(out), 1)
        self.assertEqual([list(out[0][1]), list(out[0][2])], [[16, 16, 0], [48, 48, 32]])
        self.assertEqual(visfit.clip_hints([('Low', np.array([96., 96, 96]), np.array([128., 128, 128]))], P, lo, 16.0), [])

    def test_apply_replaces_every_existing_hint(self):
        """documented behaviour (tools/README.md): hand-placed visibility_hints are removed too; visfit.run logs how many it replaced"""
        m = blank()
        m.new_entity('visibility_hint', (0, 0, 0), {'hintType': '2', 'box_mins': '-8 -8 -8', 'box_maxs': '8 8 8'})
        visfit.apply(m, {'hints': [('Low', np.array([-64., -64, 0]), np.array([64., 64, 128]))], 'exclude': [], 'extra': []})
        hs = m.by_class('visibility_hint')
        self.assertEqual(len(hs), 1)
        self.assertEqual((m.P(hs[0], 'hintType'), m.P(hs[0], 'box_mins'), m.P(hs[0], 'box_maxs')), ('3', '-64 -64 -64', '64 64 64'))
        self.assertEqual(m.origin(hs[0]), [0, 0, 64])

    def test_run_logs_the_hints_it_replaced(self):
        m = blank()
        for mn, mx in (((-512, -512, -16), (512, 512, 0)), ((-512, -512, 256), (512, 512, 272)), ((-528, -512, 0), (-512, 512, 256)),
                       ((512, -512, 0), (528, 512, 256)), ((-512, -528, 0), (512, -512, 256)), ((-512, 512, 0), (512, 528, 256))):
            add_box(m, mn, mx)                                                             # a closed room
        m.new_entity('info_player_terrorist', (0, 0, 16), {})
        m.new_entity('visibility_hint', (0, 0, 64), {'hintType': '2', 'box_mins': '-8 -8 -8', 'box_maxs': '8 8 8'})   # "hand-placed"
        d = tempfile.mkdtemp(prefix='visfit_'); self.addCleanup(shutil.rmtree, d, True)
        c = Ctx('mg_steptest', d)
        visfit.run(m, c)
        self.assertIn('(replacing 1 Medium)', c.log[0])
        self.assertEqual(sorted(m.P(e, 'hintType') for e in m.by_class('visibility_hint')), ['3', '9'])   # Low over the room, one Lowest


# ------------------------------------------------------------------ stage_c entity conversions
class Entities(TempCtx):
    def test_matches(self):
        self.assertEqual(stage_c.matches('Door*', ['door1', 'door2', 'xdoor']), ['door1', 'door2'])
        self.assertEqual(stage_c.matches('DOOR1', ['door1', 'door10']), ['door1'])

    def test_wall_toggle(self):
        m = blank()
        w = m.new_entity('func_wall_toggle', (0, 0, 0), {'targetname': 'wall', 'spawnflags': '1'})
        b = m.new_entity('func_button', (0, 0, 0), {'targetname': 'b'})
        m.add_conn(b, 'OnPressed', 'wall', 'TurnOff'); m.add_conn(b, 'OnPressed', 'wall', 'Toggle'); m.add_conn(b, 'OnDamaged', 'WALL', 'turnon')
        stage_c.wall_toggle(m, self.c)
        self.assertEqual([m.P(w, k) for k in ('classname', 'Solidity', 'StartDisabled', 'spawnflags', 'rendermode')],
                         ['func_brush', '0', '1', '2', 'kRenderNormal'])
        self.assertEqual([x[2] for x in conns(m, b)], ['Disable', 'Toggle', 'Enable'])

    def test_player_equip_and_items(self):
        m = blank()
        e = m.new_entity('game_player_equip', (0, 0, 0), {'targetname': 'eq', 'spawnflags': '0', 'weapon_AK47': '1', 'item_kevlar': '1'})
        u = m.new_entity('game_player_equip', (0, 0, 0), {'targetname': 'useonly', 'spawnflags': '1', 'weapon_knife': '1'})
        t = m.new_entity('trigger_multiple', (0, 0, 0), {'targetname': 't'})
        m.add_conn(t, 'OnStartTouch', 'eq', 'Use'); m.add_conn(t, 'OnTrigger', 'useonly', 'TriggerForAllPlayers')
        stage_c.player_equip(m, self.c)
        self.assertIsNone(m.P(e, 'weapon_AK47'))
        self.assertEqual([m.P(e, 'weapon%d' % i) for i in range(3)], ['weapon_ak47', '', ''])           # item_ out of the slots
        self.assertEqual(m.P(u, 'weapon0'), 'weapon_knife')
        self.assertEqual(self.c.equip_items, {'eq': ['item_kevlar']})
        self.assertIn(('OnStartTouch', 'eq', 'TriggerForActivatedPlayer', '', 0.0, -1), conns(m, t))
        self.assertIn(('OnStartTouch', self.c.script, 'RunScriptInput', 'Item_eq', 0.0, -1), conns(m, t))
        self.assertEqual(self.c.spawn_equips, [{'strip': False, 'items': ['weapon_ak47', 'item_kevlar']}])   # not Use Only: every spawn

    def test_render_alpha_and_modes(self):
        m = blank()
        a = m.new_entity('prop_dynamic', (0, 0, 0), {'renderamt': '180', 'rendermode': '0'})
        b = m.new_entity('prop_dynamic', (0, 0, 0), {'renderamt': '180', 'rendermode': '1'})
        stage_c.render_alpha(m, self.c)
        self.assertEqual((m.P(a, 'renderamt'), m.P(b, 'renderamt')), ('255', '180'))
        es = {v: m.new_entity('func_brush', (0, 0, 0), {'rendermode': v}) for v in ('0', '1', '2', '5', '6', '10', 'kRenderGlow', 'kRenderNone', 'odd')}
        n = stage_c.render_modes(m, self.c)
        got = {v: m.P(e, 'rendermode') for v, e in es.items()}
        self.assertEqual(got, {'0': '0', '1': 'kRenderTransAlpha', '2': 'kRenderTransAlpha', '5': 'kRenderTransAlpha', '6': 'kRenderNone',
                               '10': 'kRenderNone', 'kRenderGlow': 'kRenderTransAlpha', 'kRenderNone': 'kRenderNone', 'odd': 'odd'})
        self.assertEqual(n, 7)                                                          # b (rendermode 1) too
        self.assertEqual(stage_c.render_modes(m, self.c), 0)                            # rerun-safe

    def test_trigger_push(self):
        m = blank()
        p = m.new_entity('trigger_push', (0, 0, 0), {'targetname': 'p', 'pushdir': '0 90 0', 'speed': '400', 'spawnflags': '1'})
        add_box(m, (-32, -32, 0), (32, 32, 64), ent=p)
        phys = m.new_entity('trigger_push', (0, 0, 0), {'pushdir': '0 0 0', 'speed': '400', 'spawnflags': '8'})
        nomesh = m.new_entity('trigger_push', (0, 0, 0), {'targetname': 'nomesh', 'pushdir': '0 0 0', 'speed': '1', 'spawnflags': '1'})
        stage_c.trigger_push(m, self.c)
        self.assertEqual(m.cls(p), 'trigger_multiple'); self.assertIsNone(m.P(p, 'pushdir'))
        self.assertEqual((m.P(p, 'spawnflags'), m.P(p, 'wait')), ('4097', '0'))
        self.assertEqual(list(self.c.push), ['1'])
        np.testing.assert_allclose(self.c.push['1']['dir'], [0, 1, 0], atol=1e-6)
        self.assertEqual(self.c.push['1']['speed'], 400.0)
        self.assertEqual([x[1:4] for x in conns(m, p)], [(self.c.script, 'RunScriptInput', 'PushIn_1'), (self.c.script, 'RunScriptInput', 'PushOut_1')])
        self.assertEqual(m.cls(phys), 'trigger_push')                                     # physics-only: left for `launch`
        self.assertEqual(m.cls(nomesh), 'trigger_push'); self.assertTrue(any('nomesh' in t for t in self.c.todo))

    def test_servercommand_score_speed_to_script(self):
        m = blank()
        for cls, nm, kv in (('point_servercommand', 'sc', {}), ('game_score', 'gs', {'points': '5'}), ('player_speedmod', 'spd', {})):
            m.new_entity(cls, (0, 0, 0), dict(kv, targetname=nm))
        r = m.new_entity('logic_relay', (0, 0, 0), {'targetname': 'r'})
        m.add_conn(r, 'OnTrigger', 'sc', 'Command', 'mp_restartgame 1', 1.0)
        m.add_conn(r, 'OnTrigger', 'gs', 'ApplyScore'); m.add_conn(r, 'OnTrigger', 'spd', 'ModifySpeed', '1.5')
        stage_c.servercommand(m, self.c); stage_c.game_score(m, self.c); stage_c.speedmod(m, self.c)
        self.assertEqual(conns(m, r), [('OnTrigger', self.c.script, 'RunScriptInput', 'Cmd_0', 1.0, -1),
                                       ('OnTrigger', self.c.script, 'RunScriptInput', 'Score_5', 0.0, -1),
                                       ('OnTrigger', self.c.script, 'RunScriptInput', 'Speed_1.5', 0.0, -1)])
        self.assertEqual((self.c.commands, self.c.scores, self.c.speeds), (['mp_restartgame 1'], {5}, {1.5}))
        self.assertEqual(m.by_class('point_servercommand', 'game_score', 'player_speedmod'), [])

    def test_io_fixups(self):
        m = blank()
        la = m.new_entity('logic_auto', (0, 0, 0), {'globalstate': 'is_pc'})
        m.new_entity('func_door', (0, 0, 0), {'targetname': 'Door1', 'movedir': '0 90'})
        m.add_conn(la, 'OnMapSpawn', 'door1', 'Open'); m.add_conn(la, 'OnMapSpawn', '!activator', 'Kill'); m.add_conn(la, 'OnMapSpawn', 'door*', 'Close')
        stage_c.io_fixups(m, self.c)
        self.assertEqual(m.P(la, 'globalstate'), '')
        self.assertEqual([x[1] for x in conns(m, la)], ['Door1', '!activator', 'door*'])
        self.assertEqual(m.P(m.by_class('func_door')[0], 'movedir'), '0 90 0')

    def round_map(self, ct=1, t=0):
        m = blank()
        for i in range(ct): m.new_entity('info_player_counterterrorist', (i * 64, 0, 0), {})
        for i in range(t): m.new_entity('info_player_terrorist', (i * 64, 512, 0), {})
        return m

    def cmds(self, m):
        return sorted(x[3] for x in conns(m) if x[2] == 'Command')

    def test_round_setup_one_team_minigame(self):
        m = self.round_map(ct=2, t=0)
        stage_c.round_setup(m, self.c)
        self.assertEqual(self.cmds(m), ['mp_freezetime 0', 'mp_limitteams 0', 'mp_roundtime 10', 'mp_solid_teammates 0', 'sv_airaccelerate 2000'])
        eq = [e for e in m.by_class('game_player_equip') if m.name(e) == 'port_knife_equip']
        self.assertEqual(len(eq), 1); self.assertEqual(m.P(eq[0], 'weapon0'), 'weapon_knife')
        before = conns(m)
        stage_c.round_setup(m, self.c)                                                    # rerun adds nothing
        self.assertEqual(conns(m), before)
        self.assertEqual(len(m.by_class('point_servercommand')), 1)

    def test_round_setup_defusal_keeps_map_roundtime(self):
        c = Ctx('de_steptest', self.d)
        m = self.round_map(ct=1, t=1)
        stage_c.round_setup(m, c)
        self.assertEqual(self.cmds(m), ['mp_freezetime 0', 'mp_limitteams 1', 'sv_airaccelerate 2000'])
        self.assertEqual(m.by_class('game_player_equip'), [])

    def test_round_setup_respects_the_maps_own_commands(self):
        m = self.round_map(ct=1, t=1)
        m.new_entity('point_servercommand', (0, 0, 0), {'targetname': 'cmd'})
        la = m.new_entity('logic_auto', (0, 0, 0), {})
        m.add_conn(la, 'OnMapSpawn', 'cmd', 'Command', 'mp_roundtime 150'); m.add_conn(la, 'OnMapSpawn', 'cmd', 'Command', 'sv_airaccelerate 150')
        stage_c.round_setup(m, self.c)
        self.assertEqual(self.cmds(m), ['mp_freezetime 0', 'mp_roundtime 150', 'mp_solid_teammates 0', 'sv_airaccelerate 2000'])
        self.assertEqual({x[1] for x in conns(m)}, {'cmd'})                                 # the map's own servercommand, no second one

    def test_dead_entities(self):
        m = blank()
        m.new_entity('env_sun', (0, 0, 0), {'targetname': 'sun'})
        m.new_entity('point_viewcontrol', (0, 0, 0), {})
        cam = m.new_entity('point_viewcontrol', (0, 0, 0), {'targetname': 'cam'})
        h1 = m.new_entity('prop_hallucination', (0, 0, 0), {'targetname': 'ghost'})
        h2 = m.new_entity('prop_hallucination', (0, 0, 0), {})
        bs = m.new_entity('func_breakable_surf', (0, 0, 0), {})
        pm = m.new_entity('func_physbox_multiplayer', (0, 0, 0), {})
        m.new_entity('logic_relay', (0, 0, 0), {'vscripts': 'x.nut'})
        r = m.new_entity('logic_relay', (0, 0, 0), {'targetname': 'r'})
        m.add_conn(r, 'OnTrigger', 'cam', 'Enable'); m.add_conn(r, 'OnTrigger', 'ghost', 'Enable'); m.add_conn(r, 'OnTrigger', 'x', 'RunScriptCode', 'f()')
        stage_c.dead_entities(m, self.c)
        self.assertEqual(m.by_class('env_sun'), [])
        self.assertEqual(m.by_class('point_viewcontrol'), [cam])
        self.assertEqual((m.cls(h1), m.cls(h2)), ('prop_dynamic', 'prop_static'))
        self.assertEqual((m.cls(bs), m.P(bs, 'material'), m.P(bs, 'health')), ('func_breakable', '0', '1'))
        self.assertEqual(m.cls(pm), 'func_physbox')
        todo = ' '.join(self.c.todo)
        self.assertIn('VScript', todo); self.assertIn('RunScriptCode', todo); self.assertIn('point_viewcontrol cam', todo)


# ------------------------------------------------------------------ ropes, steam, particles, beams, ovlquad
class Ropes(unittest.TestCase):
    def test_segments(self):
        rs = [{'targetname': 'a', 'nextkey': 'B', 'origin': '0 0 0'}, {'targetname': 'b', 'nextkey': 'a', 'origin': '100 0 0'},
              {'targetname': 'c', 'nextkey': 'gone', 'origin': '5 5 5'}, {'targetname': 'd', 'origin': '9 9 9'}]
        segs, broken = ropes.segments(rs)
        self.assertEqual([(x['targetname'], y['targetname']) for x, y in segs], [('a', 'b')])         # a<->b once
        self.assertEqual(broken, ['c'])

    def test_sag(self):
        a = np.zeros(3)
        self.assertAlmostEqual(ropes.sag_for(a, np.array([400., 0, 0])), ropes.SAG_K * 20)
        self.assertEqual(ropes.sag_for(a, np.array([0., 1, 300])), 0.0)                              # steep and short: straight
        self.assertGreater(ropes.sag_for(a, np.array([10., 0, 2000])), 0.0)                          # steep but long: sags a little
        self.assertAlmostEqual(ropes.sag_for(a, np.array([800., 0, 0]), slack=100), math.sqrt(3 * 800 * 100 / 8))
        self.assertEqual(ropes.sag_for(a, a), 0.0)

    def test_material_and_cap_angles(self):
        self.assertEqual(ropes.material('cable/cable.vmt'), (ropes.CABLE_MAT, False, False))
        self.assertEqual(ropes.material('Rope/Rope'), (ropes.ROPE_MAT, True, False))
        self.assertEqual(ropes.material(''), (ropes.ROPE_MAT, True, True))
        for d in ((0, 0, 1), (0, 0, -1), (1, 0, 0), (0, -1, 0), (1, 1, -1)):
            p, y, r = ropes.cap_angles(np.array(d, float))
            p, y = math.radians(p), math.radians(y)
            up = np.array([math.sin(p) * math.cos(y), math.sin(p) * math.sin(y), math.cos(p)])
            np.testing.assert_allclose(up, np.array(d) / np.linalg.norm(d), atol=1e-9)


class Steam(unittest.TestCase):
    def test_particle_name_defaults_and_values(self):
        n = steam.particle_name({})
        self.assertEqual(n, 'steam_s120_p15_z10_25_r26_j80_l8_a255_cffffff_e0_t0')
        self.assertEqual(steam.particle_name({'speed': 'bad', 'rendercolor': '300 -4 10', 'renderamt': '128', 'spawnflags': '3', 'type': '1',
                                              'startsize': '2.5'}),
                         'steam_s120_p15_z2d5_25_r26_j80_l8_a128_cff000a_e1_t1')
        self.assertEqual(steam._col({'rendercolor': 'x y z'}), (255, 255, 255))

    def test_vpcf(self):
        plain = steam.vpcf({}, 'materials/port_steam/puff.vtex')
        self.assertIn('C_OP_Decay', plain); self.assertIn('materials/port_steam/puff.vtex', plain)
        self.assertIn('%g' % steam.HEAT_REFRACT, steam.vpcf({'type': '1'}, 'materials/port_steam/heat.vtex'))


class Particles(TempCtx):
    class FakeVPK:
        files = ['particles/maps/de_dust/dust_embers.vpcf_c', 'particles/a/twice.vpcf_c', 'particles/b/twice.vpcf_c', 'materials/x.vmat_c']

    def test_bare(self):
        self.assertTrue(particles._bare(' dust_embers '))
        for ef in ('', 'particles/x.vpcf', 'x.vpcf', 'a\\b', None): self.assertFalse(particles._bare(ef), ef)

    def test_run(self):
        m = blank()
        es = {n: m.new_entity('info_particle_system', (0, 0, 0), {'effect_name': n})
              for n in ('dust_embers', 'twice', 'custom_fx', 'mine', 'particles/ok.vpcf')}
        self.c.write('particles/mine/MINE.vpcf', b'x')
        self.c.cs2v = None
        self.assertEqual(particles.run(m, self.c), 0); self.assertIn('not staged', self.c.todo[-1])
        self.c.cs2v = self.FakeVPK(); self.c.todo = []
        self.assertEqual(particles.run(m, self.c), 2)
        got = {n: m.P(e, 'effect_name') for n, e in es.items()}
        self.assertEqual(got, {'dust_embers': 'particles/maps/de_dust/dust_embers.vpcf', 'twice': 'twice', 'custom_fx': 'custom_fx',
                               'mine': 'particles/mine/MINE.vpcf', 'particles/ok.vpcf': 'particles/ok.vpcf'})
        self.assertEqual(len(self.c.todo), 2)                                              # several paths; no path


class Beams(TempCtx):
    def test_materials(self):
        out = beams.materials(self.c, [(255, 0, 0), (0, 128, 255)])
        self.assertEqual(out, {(255, 0, 0): 'materials/lasers/laser_ff0000.vmat', (0, 128, 255): 'materials/lasers/laser_0080ff.vmat'})
        for rel in ('materials/lasers/laser_trans.png', 'materials/lasers/laser_selfillum.png', 'materials/lasers/laser_ff0000_color.png'):
            self.assertTrue(self.c.files[rel].startswith(b'\x89PNG'), rel)
        self.assertIn(b'laser_0080ff_color.png', self.c.files['materials/lasers/laser_0080ff.vmat'])
        trans, core = beams._profile()
        self.assertEqual(len(trans), 128); self.assertLess(trans[0], 0.01); self.assertGreater(trans[63], 0.95)


class OvlQuad(TempCtx):
    def test_normal_and_overlap(self):
        np.testing.assert_allclose(ovlquad._normal([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)]), (0, 0, 1))
        self.assertIsNone(ovlquad._normal([(0, 0, 0), (1, 0, 0), (2, 0, 0)]))
        sq = [(0, 0), (10, 0), (10, 10), (0, 10)]
        self.assertTrue(ovlquad._overlap((5, 5, 15, 15), sq))
        self.assertFalse(ovlquad._overlap((10, 0, 20, 10), sq))                           # touching edges: no overlap
        self.assertFalse(ovlquad._overlap((0, 0, 4, 4), [(6, 0), (10, 0), (10, 4)]))

    def test_quad_material(self):
        self.assertEqual(ovlquad.quad_material(self.c, 'materials/o/missing.vmat'), 'vmat not in the addon')
        self.c.write('materials/o/sign.vmat', 'Layer0\n{\n\tshader "csgo_static_overlay.vfx"\n\tTextureColor "materials/o/sign_color.png"\n'
                                               '\tTextureTranslucency "materials/o/sign_mask.png"\n\tg_vColorTint "[1.000 0.500 0.500 0.000]"\n}\n')
        q, col, tr = ovlquad.quad_material(self.c, 'materials/o/sign.vmat')
        self.assertEqual((q, col, tr), ('materials/o/sign_quad.vmat', 'materials/o/sign_color.png', True))
        body = self.c.files[q].decode()
        self.assertIn('F_TRANSLUCENT 1', body); self.assertIn('g_vColorTint "[1.000 0.500 0.500 0.000]"', body)
        self.assertIn('g_flOpacityScale "1.000"', body)
        self.c.write('materials/o/plain.vmat', 'Layer0\n{\n\tshader "x.vfx"\n}\n')
        self.assertEqual(ovlquad.quad_material(self.c, 'materials/o/plain.vmat'), 'no TextureColor in its vmat')


if __name__ == '__main__':
    unittest.main()
