// Survival round (15 Dec 2026; run with the mock option "survival": every round is one): T and CT together in co-op arenas on
// the survival levels, waves start, the round ends with a survival result and a CS2 round end. Run: 4 humans + 4 bots, 540 s (the round can run its full 8 minutes).
import { rm, pe, checker } from './_lib.mjs';
import { god } from './_lib.mjs';
const { probs, want } = checker();
let seen = null, waves = 0, ended = null;
export default {
  setup(api) { },
  tick(api) {
    const r = rm(api);
    if (r.state === 'running' && r.arenas.length && !seen) {
      seen = { mode: r.modeKey, levels: r.arenas.map((a) => a.mapId), coop: r.arenas.every((a) => a.coop && a.director), sides: new Set(r.arenas.flatMap((a) => Array.from(a.players.values()).map((p) => p.person && p.person.csTeam))) };
    }
    for (const a of r.arenas) if (a.director && a.director.wave > waves) waves = a.director.wave;
    if (r.zeResult && !ended) ended = r.zeResult;
  },
  check(api) {
    want(seen && seen.mode === 'boss', 'the round was a Survival round: ' + JSON.stringify(seen && seen.mode));
    want(seen && seen.levels.every((id) => /^dm\d\ds$|^dm03f$/.test(id)), 'played on survival levels: ' + JSON.stringify(seen && seen.levels));
    want(seen && seen.coop, 'co-op arenas with a monster director');
    want(seen && seen.sides.has(2) && seen.sides.has(3), 'T and CT play together');
    want(waves >= 1, 'waves started: ' + waves);
    want(ended && ended.why === 'survival', 'round ended with a survival result: ' + JSON.stringify(ended));
    want(Object.keys(api.winReasons).length >= 1, 'CS2 saw the round end: ' + JSON.stringify(api.winReasons));
    return [...probs];
  },
};
