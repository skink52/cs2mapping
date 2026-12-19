"""dlldiff.py on small synthetic DLL-like blobs written to a temp folder (no game files). AI-generated."""
import json, os, shutil, struct, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import dlldiff as D
import fgdcat


def u16(s): return s.encode('utf-16-le')


def blob(strings, wide=(), ts=0x652585A8, machine=0x8664, version=''):
    """an MZ/PE header (machine, timestamp), then the strings NUL-separated (file order kept), then UTF-16LE runs"""
    head = bytearray(0x80)
    head[0:2] = b'MZ'
    struct.pack_into('<I', head, 0x3c, 0x40)
    head[0x40:0x44] = b'PE\0\0'
    struct.pack_into('<HHI', head, 0x44, machine, 1, ts)
    body = b'\0'.join(s.encode('ascii') for s in strings) + b'\0'
    w = b''.join(u16(s) + b'\0\0' for s in wide)
    if version: w += b'\0\0' + u16('FileVersion\0') + b'\0\0' + u16(version) + b'\0\0'
    return bytes(head) + b'\0\x01\x02' + body + b'\x03\x04' + w


CSGO = ['CFuncWallToggle', 'func_wall_toggle', 'm_spawnflags',          # linked entity, kept in CS2
        'CEnvScreenOverlay', 'env_screenoverlay',                      # linked entity, gone from CS2
        'player_death',                                                # an event: entity-like, never linked
        'glowstyle', 'm_nGlowStyle',                                   # keyfield before its member
        'speed', 'm_flSpeed',                                          # keyfield kept in CS2
        'SetAnimation', 'InputSetAnimation',                           # input with an API entry in CS2
        'TurnOn', 'InputTurnOn',                                       # input gone, but "TurnOn" is still a CS2 string
        'InputGagEnable',                                              # input gone without trace
        'InputSystemVersion001',                                       # interface name, not an input
        'm_OnTrigger', 'OnTrigger', 'OnFoundEnemy',
        'mp_restartround', 'sv_cheats', 'prop_active_gib_limit',
        '.?AVCBaseEntity@@']
CS2 = ['func_wall_toggle', 'CFuncWallToggle', 'player_death', 'speed', 'TurnOn', 'path_mover', 'CPathMover',
       'CDynamicProp_API::SetAnimation', 'CDynamicProp_API::SetAnimationLooping', 'CBaseEntity_API::Kill',
       'OnTrigger', 'OnPathEnd', 'sv_cheats', 'mp_restartgame', 'CBaseEntity', 'm_flSpeed']


class Strings(unittest.TestCase):
    def test_ascii_and_wide_runs(self):
        runs, wide = D.scan_strings(blob(['abc', 'prop_dynamic', 'x'], wide=['WideName']))
        self.assertEqual([t for _, t in runs if 'prop' in t], ['prop_dynamic'])
        self.assertNotIn('abc', [t for _, t in runs])            # under MIN_LEN
        self.assertIn('WideName', wide)
        offs = [o for o, _ in runs]
        self.assertEqual(offs, sorted(offs))

    def test_pe_info(self):
        info = D.pe_info(blob(['hello'], version='1.38.8.1'))
        self.assertEqual(info['machine'], 'x64')
        self.assertEqual(info['pe_timestamp'][:10], '2023-10-10')
        self.assertEqual(info['file_version'], '1.38.8.1')
        self.assertEqual(D.pe_info(b'not a pe file at all')['machine'], '')

    def test_label(self):
        lab = D.build_label({'name': 'server.dll', 'file_version': '', 'pe_timestamp': '2026-12-15 00:44:43Z', 'mtime': ''})
        self.assertEqual(lab, 'server.dll build 2026-12-15')


class Linking(unittest.TestCase):
    def test_scores(self):
        self.assertEqual(D.link_score('prop_dynamic', 'CDynamicProp'), 1.0)
        self.assertEqual(D.link_score('env_laser', 'CEnvLaser'), 1.0)
        self.assertEqual(D.link_score('keyframe_rope', 'CRopeKeyframe'), 1.0)
        self.assertLess(D.link_score('env_sprite', 'CSpriteOriented'), D.LINK_MIN)
        self.assertLess(D.link_score('prop_dynamic', 'CCSChickenManager'), D.LINK_MIN)
        self.assertEqual(D.link_score('func_door', 'CFuncDoor_API'), 1.0)


class Extract(unittest.TestCase):
    def setUp(self):
        self.c = D.extract(*D.scan_strings(blob(CSGO)))

    def test_entities(self):
        e = self.c['entities']
        self.assertEqual(e['func_wall_toggle'], 'CFuncWallToggle')
        self.assertEqual(e['env_screenoverlay'], 'CEnvScreenOverlay')
        self.assertEqual(e['player_death'], '')                  # entity-like, not linked
        self.assertNotIn('prop_active_gib_limit', [k for k, v in e.items() if v])

    def test_io_convars_keys_schema(self):
        c = self.c
        self.assertEqual(set(c['inputs']), {'SetAnimation', 'TurnOn', 'GagEnable'})
        self.assertEqual(c['outputs'], {'OnTrigger', 'OnFoundEnemy'})
        self.assertTrue({'mp_restartround', 'sv_cheats'} <= c['convars'])
        self.assertEqual(c['keyfields'], {'glowstyle', 'speed'})
        self.assertIn('CBaseEntity', c['cclasses'])              # from RTTI
        self.assertIn('m_nGlowStyle', c['members'])

    def test_api_inputs_have_owners(self):
        c = D.extract(*D.scan_strings(blob(CS2)))
        self.assertEqual(c['inputs']['SetAnimation'], ['CDynamicProp'])
        self.assertEqual(c['inputs']['Kill'], ['CBaseEntity'])


FGD = '''
@PointClass = func_wall_toggle_no : "" []
@SolidClass = path_mover : "a mover" [
    input SetAnimation(void) : ""
    input Kill(void) : ""
    output OnPathEnd(void) : ""
    output OnCase01(void) : ""
    movespeed(float) : "Speed" : "100"
]
@PointClass = env_screenoverlay : "" []
'''


class Diff(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.game = os.path.join(self.tmp, 'game')
        os.makedirs(self.game)
        self.files = {}
        for side, strings in (('csgo', CSGO), ('cs2', CS2)):
            p = os.path.join(self.game, side + '_server.dll')
            with open(p, 'wb') as f: f.write(blob(strings))
            self.files[side] = [p]
        p = os.path.join(self.game, 'engine2.dll')
        with open(p, 'wb') as f: f.write(blob(['OnFoundEnemy']))
        self.files['cs2_extra'] = [p]
        self.out = os.path.join(self.tmp, 'out')

    def tearDown(self): shutil.rmtree(self.tmp, ignore_errors=True)

    def run_it(self, **kw):
        return D.run_diff(self.files, self.out, **kw)

    def test_report(self):
        rep = self.run_it()
        d = rep['diff']
        self.assertEqual(rep['level'], 'untested')
        self.assertTrue(rep['manual_check_required'])
        self.assertEqual(d['entities']['removed'], ['env_screenoverlay'])
        self.assertEqual(d['entities']['kept'], ['func_wall_toggle'])
        self.assertEqual(d['entities']['kept_linked'], ['func_wall_toggle'])
        self.assertEqual(d['entities']['added'], ['path_mover'])
        self.assertIn('player_death', d['entity_names_unlinked']['kept'])
        i = d['inputs']
        self.assertEqual(i['kept'], ['SetAnimation'])
        self.assertEqual(i['absent'], ['GagEnable'])
        self.assertEqual(i['no_api_but_string'], ['TurnOn'])
        self.assertEqual(sorted(i['added']), ['Kill', 'SetAnimationLooping'])
        self.assertEqual(i['cs2_owners']['SetAnimation'], ['CDynamicProp'])
        o = d['outputs']
        self.assertEqual(o['kept'], ['OnTrigger'])
        self.assertEqual(o['removed'], [])                       # OnFoundEnemy lives in the extra DLL
        self.assertEqual(o['only_in_other_cs2_dlls'], ['OnFoundEnemy'])
        self.assertEqual(o['added'], ['OnPathEnd'])
        self.assertIn('mp_restartround', d['convars']['removed'])
        self.assertIn('mp_restartgame', d['convars']['added'])
        self.assertEqual(d['keyvalues']['removed'], ['glowstyle'])
        self.assertEqual(d['keyvalues']['kept'], ['speed'])
        for name in ('dlldiff.json', 'dlldiff.md'):
            self.assertTrue(os.path.isfile(os.path.join(self.out, name)))
        with open(os.path.join(self.out, 'dlldiff.json'), encoding='utf-8') as f:
            self.assertEqual(json.load(f)['method'], 'string scan')
        with open(os.path.join(self.out, 'dlldiff.md'), encoding='utf-8') as f:
            md = f.read()
        self.assertIn('string scan of csgo_server.dll build 2023-10-10', md)
        self.assertIn('Untested', md)
        self.assertIn('`env_screenoverlay`', md)

    def test_fgd_crosscheck(self):
        cat = fgdcat.Catalog.from_texts([FGD])
        rep = self.run_it(fgd=cat)
        f = rep['diff']['fgd']
        self.assertEqual(f['removed_but_in_fgd'], ['env_screenoverlay'])
        self.assertEqual(f['removed_agree'], 0)
        self.assertEqual(f['kept_but_not_in_fgd'], ['func_wall_toggle'])
        self.assertEqual(f['added_in_fgd'], 1)                   # path_mover
        self.assertIn('env_screenoverlay', f['fgd_entities_without_cs2_string'])
        self.assertEqual(f['io']['fgd_inputs'], 2)
        self.assertEqual(f['io']['fgd_inputs_with_api_entry'], 2)
        self.assertEqual(f['io']['fgd_outputs_no_string'], ['OnCase01'])
        self.assertEqual(rep['diff']['keyvalues']['added'], [])  # movespeed is no CS2 string

    def test_crosscheck_and_uses(self):
        doc = os.path.join(self.tmp, 'notes.md')
        with open(doc, 'w', encoding='utf-8') as f:
            f.write('`env_screenoverlay` is gone; `func_wall_toggle` too; `not_an_entity` and `SetAnimation` ignored.')
        vmf = os.path.join(self.tmp, 'm.vmf')
        with open(vmf, 'w', encoding='utf-8') as f:
            f.write('entity\n{\n"classname" "env_screenoverlay"\n}\nentity\n{\n"classname" "func_wall_toggle"\n}\n'
                    'entity\n{\n"classname" "func_wall_toggle"\n}\n')
        rep = self.run_it(crosscheck_files=[doc], uses_files=[vmf])
        rows = {r['name']: r for r in rep['crosscheck']['notes.md']}
        self.assertEqual(set(rows), {'env_screenoverlay', 'func_wall_toggle'})
        self.assertFalse(rows['env_screenoverlay']['cs2'])
        self.assertTrue(rows['func_wall_toggle']['cs2_linked'])
        uses = rep['uses']['rows']
        self.assertEqual([(r['name'], r['count']) for r in uses], [('func_wall_toggle', 2), ('env_screenoverlay', 1)])

    def test_refuses_out_in_game_folder(self):
        with self.assertRaises(SystemExit):
            D.run_diff(self.files, os.path.join(self.game, 'report'), forbidden=(self.game,))
        self.assertFalse(os.path.exists(os.path.join(self.game, 'report')))

    def test_missing_side(self):
        files = dict(self.files, cs2=[os.path.join(self.tmp, 'nope.dll')])
        with self.assertRaises(SystemExit):
            D.run_diff(files, self.out)

    def test_steam_inf(self):
        p = os.path.join(self.tmp, 'steam.inf')
        with open(p, 'w') as f: f.write('PatchVersion=1.42.0.2\nVersionDate=Dec 16 2026\n')
        self.assertEqual(D.steam_inf(p)['PatchVersion'], '1.42.0.2')
        self.assertEqual(D.steam_inf(os.path.join(self.tmp, 'none.inf')), {})


if __name__ == '__main__': unittest.main()
