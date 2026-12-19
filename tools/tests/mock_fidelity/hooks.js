// Fixture for tools/tests/test_mock_fidelity.py: one Instance.On<Event> registered twice (hooks=all|first|last).
import { Instance, Console } from 'cs_script/point_script';

Instance.OnRoundStart(() => { Console.SetConvar('fid_a', String(+(Console.GetConvarString('fid_a') || 0) + 1)); });
Instance.OnRoundStart(() => { Console.SetConvar('fid_b', String(+(Console.GetConvarString('fid_b') || 0) + 1)); });
