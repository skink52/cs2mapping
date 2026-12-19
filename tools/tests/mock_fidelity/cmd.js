// Fixture for tools/tests/test_mock_fidelity.py: ServerCommand applies at the end of the tick, Console.SetConvar at once.
import { Instance, Console } from 'cs_script/point_script';

Instance.OnScriptInput('cmd', () => {
  Console.ServerCommand('mp_roundtime 7');
  Console.SetConvar('fid_now', String(Console.GetConvarString('mp_roundtime')));
  Console.SetConvar('sv_gravity', 400);
  Console.SetConvar('fid_setconvar', String(Console.GetConvarNumber('sv_gravity')));
});
Instance.OnScriptInput('read', () => { Console.SetConvar('fid_later', String(Console.GetConvarString('mp_roundtime'))); });
