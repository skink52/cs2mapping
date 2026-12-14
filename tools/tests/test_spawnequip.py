"""gen_script spawn equips: players with no OnPlayerReset (first round on map load) are equipped by the round-start sweep, and the
sweep leaves alone players already equipped at spawn. Runs on the mock engine. AI-generated."""
import os, shutil, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
sys.path.insert(0, HERE)
import gen_script

REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
EQUIPS = [{'strip': True, 'items': ['weapon_knife']}]


def run_mock(js, *args):
    tmp = tempfile.mkdtemp()
    try:
        p = os.path.join(tmp, 'mg_x_io.js')
        with open(p, 'w', encoding='utf-8') as f: f.write(js)
        return subprocess.run(['node', os.path.join(REPO, 'create', 'test', 'mock_point_script.mjs'), p] + list(args),
                              capture_output=True, text=True, timeout=300).stdout
    finally: shutil.rmtree(tmp, ignore_errors=True)


class Section(unittest.TestCase):
    def test_sweep_in_section(s):
        js = gen_script.build('mg_x', 'mg_x_io_script', spawn_equips=EQUIPS)
        for x in ('Instance.OnRoundStart(startEquipSweeps)', 'const EQUIP_SWEEPS = [0.5, 2, 5];', 'startEquipSweeps();', 'CSGearSlot'):
            s.assertIn(x, js)


@unittest.skipUnless(shutil.which('node'), 'needs node for the mock engine')
class Mock(unittest.TestCase):
    def setUp(s):
        import cs2mcp_fixtures as F
        F.need_create()                                            # the mock engine lives in create/test (not in the PC copy)

    def test_scenario(s):
        js = gen_script.build('mg_x', 'mg_x_io_script', spawn_equips=EQUIPS)
        out = run_mock(js, 'players=8', 'seconds=40', 'round=12', 'scenario=' + os.path.join(HERE, 'spawnequip_scenario.mjs'))
        s.assertIn('OK: no errors', out, out[-2000:])

    def test_without_sweep_fails(s):                               # the scenario does catch the first-round gap
        js = gen_script.build('mg_x', 'mg_x_io_script', spawn_equips=EQUIPS).replace('const EQUIP_SWEEPS = [0.5, 2, 5];', 'const EQUIP_SWEEPS = [];')
        out = run_mock(js, 'players=8', 'seconds=40', 'round=12', 'scenario=' + os.path.join(HERE, 'spawnequip_scenario.mjs'))
        s.assertIn('no OnPlayerReset', out, out[-2000:])

    def test_silent_churn(s):
        js = gen_script.build('mg_x', 'mg_x_io_script', spawn_equips=[{'strip': False, 'items': ['weapon_knife', 'item_kevlar']}])
        out = run_mock(js, 'players=16', 'seconds=120', 'silent')
        s.assertIn('OK: no errors', out, out[-2000:])


if __name__ == '__main__': unittest.main()
