"""mapcheck.py report-only lints: OnPlayerUse review, .vts point_scripts, func_movelinear damage with teammates non-solid. Runs without CS2
(the full check(), which reads CS2's FGDs, skips when they are absent).

  python -m unittest discover -s tools/tests -p "test_mapcheck.py" -v
"""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import vmapedit as V, watervol, dmx, mapcheck


def empty_map():
    m = V.Map(watervol.TEMPLATE); dmx.geta(m.E[m.world], b'children')[2] = []
    return m


def kinds(found):
    return [k for k, _ in found]


class OnPlayerUse(unittest.TestCase):
    def test_caller_activator(self):
        m = empty_map()
        b = m.new_entity('func_button', [0, 0, 0], {'targetname': 'btn'})
        m.add_conn(b, 'OnPlayerUse', '!activator', 'SetHealth', '100')
        m.add_conn(b, 'OnPlayerUse', '!caller', 'Lock')
        m.add_conn(b, 'OnPressed', '!activator', 'SetHealth', '100')          # not OnPlayerUse
        m.add_conn(b, 'OnPlayerUse', 'door', 'Open')                          # named target: fine
        f = mapcheck.on_player_use(m, m.entities())
        self.assertEqual(kinds(f), ['use_review', 'use_review'])
        self.assertIn('!activator.SetHealth', f[0][1]); self.assertIn('18 May 2026', f[0][1])

    def test_none(self):
        m = empty_map()
        b = m.new_entity('func_button', [0, 0, 0], {'targetname': 'btn'})
        m.add_conn(b, 'OnPlayerUse', 'door', 'Open')
        self.assertEqual(mapcheck.on_player_use(m, m.entities()), [])


class VtsScripts(unittest.TestCase):
    def test_vts(self):
        m = empty_map()
        m.new_entity('point_script', [0, 0, 0], {'targetname': 'old', 'cs_script': 'scripts/old_thing.vts'})
        m.new_entity('point_script', [0, 0, 0], {'targetname': 'new', 'cs_script': 'maps/scripts/io.vjs'})
        f = mapcheck.vts_scripts(m, m.entities())
        self.assertEqual(kinds(f), ['vts_script']); self.assertIn('old', f[0][1]); self.assertIn('8 Jul 2026', f[0][1])

    def test_none(self):
        m = empty_map()
        m.new_entity('point_script', [0, 0, 0], {'cs_script': 'maps/scripts/io.vjs'})
        self.assertEqual(mapcheck.vts_scripts(m, m.entities()), [])


class MoverDamage(unittest.TestCase):
    def setUp(self):
        m = self.m = empty_map()
        m.new_entity('func_movelinear', [0, 0, 0], {'targetname': 'crusher', 'blockdamage': '50'})
        m.new_entity('func_movelinear', [0, 0, 0], {'targetname': 'lift', 'blockdamage': '0'})
        m.new_entity('point_servercommand', [0, 0, 0], {'targetname': 'cmd'})
        self.auto = m.new_entity('logic_auto', [0, 0, 0], {})

    def test_solid_teammates_off_in_io(self):
        self.m.add_conn(self.auto, 'OnMapSpawn', 'cmd', 'Command', 'mp_solid_teammates 0')
        f = mapcheck.mover_damage(self.m, self.m.entities())
        self.assertEqual(kinds(f), ['mover_damage']); self.assertIn('crusher', f[0][1]); self.assertIn('untested', f[0][1])

    def test_cfg_text(self):
        self.assertEqual(kinds(mapcheck.mover_damage(self.m, self.m.entities(), cfg_texts=['mp_freezetime 0\nmp_solid_teammates "0"\n'])), ['mover_damage'])

    def test_teammates_solid(self):
        self.m.add_conn(self.auto, 'OnMapSpawn', 'cmd', 'Command', 'mp_solid_teammates 1')
        self.assertEqual(mapcheck.mover_damage(self.m, self.m.entities()), [])
        self.assertEqual(mapcheck.mover_damage(self.m, self.m.entities(), cfg_texts=['mp_solid_teammates 10']), [])


@unittest.skipUnless(__import__('fgdcat').fgd_paths(), 'CS2 not installed (mapcheck.check reads its FGDs)')
class FullCheck(unittest.TestCase):
    def test_in_check(self):
        m = empty_map()
        b = m.new_entity('func_button', [0, 0, 0], {'targetname': 'btn'})
        m.add_conn(b, 'OnPlayerUse', '!activator', 'SetHealth', '100')
        m.new_entity('point_script', [0, 0, 0], {'cs_script': 'scripts/x.vts'})
        found, _, _ = mapcheck.check(m)
        self.assertIn('use_review', kinds(found)); self.assertIn('vts_script', kinds(found))
        self.assertNotIn('mover_damage', kinds(found))


if __name__ == '__main__':
    unittest.main()
