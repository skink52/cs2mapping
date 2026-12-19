// Fixture for tools/tests/test_mock_fidelity.py: the same script input registered twice. CS2 keeps the first handler.
import { Instance, Console } from 'cs_script/point_script';

Instance.OnScriptInput('go', () => { Console.SetConvar('fid_handler', 'first'); });
Instance.OnScriptInput('go', () => { Console.SetConvar('fid_handler', 'second'); });
