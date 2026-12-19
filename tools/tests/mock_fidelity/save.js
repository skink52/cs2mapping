// Fixture for tools/tests/test_mock_fidelity.py: save data carried between runs, the size limit and the write rate.
import { Instance } from 'cs_script/point_script';

const n = +(Instance.GetSaveData() || 0);
Instance.OnActivate(() => { Instance.SetSaveData(String(n + 1)); });
Instance.OnScriptInput('big', () => { Instance.SetSaveData('x'.repeat(2000)); });
Instance.OnScriptInput('twice', () => { Instance.SetSaveData('a'); Instance.SetSaveData('b'); });
let spam = 0;
Instance.OnScriptInput('spam', () => { Instance.SetThink(() => { Instance.SetSaveData(String(++spam)); Instance.SetNextThink(Instance.GetGameTime() + 0.25); }); Instance.SetNextThink(Instance.GetGameTime()); });
