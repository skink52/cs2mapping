// rounds.js: TerminateRound with each reason (winner from the reason, a draw not counted), a no-op once the round is over and
// in warmup, team scores, StartWarmup / EndWarmup (warmup ends one tick later).
const fails = [], ends = [];
const at = (api, s) => api.tick === Math.round(s * 64);
const want = (ok, msg) => { if (!ok) fails.push(msg); };
export default {
  setup(api) {
    for (let s = 0; s < api.players.length; s++) api.manual.add(s);
    api.cvars.mp_ignore_round_win_conditions = '1';           // no round ends but the script's own
    (api.hooks.OnRoundEnd ||= []).push((e) => ends.push(e));
  },
  tick(api) {
    if (at(api, 1)) { api.input('t'); want(api.roundOver && ends.length === 1 && ends[0].winningTeam === 2 && api.rounds === 1, `TERRORISTS_WIN: ${JSON.stringify(ends)} rounds ${api.rounds}`);
      api.input('ct'); want(ends.length === 1, 'TerminateRound after the round ended was not a no-op'); }
    if (at(api, 3)) { want(!api.roundOver, 'no restart 1 s after TerminateRound(..., 1)'); api.input('ct');
      want(ends.length === 2 && ends[1].winningTeam === 3 && ends[1].reason === api.RR.CTS_WIN && api.rounds === 2, `CTS_WIN: ${JSON.stringify(ends[1])} rounds ${api.rounds}`); }
    if (at(api, 5)) { api.input('draw'); want(ends.length === 3 && ends[2].winningTeam === 0 && api.rounds === 2, `DRAW: ${JSON.stringify(ends[2])} rounds ${api.rounds} (a draw is not a round played)`); }
    if (at(api, 6)) want(api.teamScore(2) === 0 && api.teamScore(3) === 0, `TerminateRound added to the scores: ${api.teamScore(2)},${api.teamScore(3)}`);
    if (at(api, 7)) { api.input('score'); want(api.cvar('fid_score') === '5,2' && api.teamScore(2) === 5, `scores ${api.cvar('fid_score')}`); }
    if (at(api, 8)) { api.input('warm'); want(api.warmup && !api.roundOver, 'StartWarmup did not restart the round in warmup');
      api.input('t'); want(ends.length === 3 && !api.roundOver, 'TerminateRound in warmup ended the round'); }
    if (at(api, 9)) { api.input('endwarm'); want(api.cvar('fid_warm_same_tick') === '1', 'EndWarmup ended warmup in the same tick'); }
    if (api.tick === Math.round(9 * 64) + 2) want(!api.warmup, 'warmup still on two ticks after EndWarmup');
  },
  check() { want(ends.length === 3, `${ends.length} round ends, want 3`); return fails; },
};
