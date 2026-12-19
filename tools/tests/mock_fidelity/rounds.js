// Fixture for tools/tests/test_mock_fidelity.py: GameRules.TerminateRound / AddTeamScore / GetTeamScore / StartWarmup / EndWarmup.
import { Instance, Console, GameRules, CSRoundEndReason } from 'cs_script/point_script';

Instance.OnScriptInput('t', () => { GameRules.TerminateRound(CSRoundEndReason.TERRORISTS_WIN, 1); });
Instance.OnScriptInput('ct', () => { GameRules.TerminateRound(CSRoundEndReason.CTS_WIN, 1); });
Instance.OnScriptInput('draw', () => { GameRules.TerminateRound(CSRoundEndReason.DRAW, 1); });
Instance.OnScriptInput('score', () => {
  GameRules.AddTeamScore(2, 5); GameRules.AddTeamScore(3, 2);
  Console.SetConvar('fid_score', GameRules.GetTeamScore(2) + ',' + GameRules.GetTeamScore(3));
});
Instance.OnScriptInput('warm', () => { GameRules.StartWarmup(); });
Instance.OnScriptInput('endwarm', () => { GameRules.EndWarmup(); Console.SetConvar('fid_warm_same_tick', GameRules.IsWarmupPeriod() ? '1' : '0'); });
