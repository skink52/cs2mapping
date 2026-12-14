// Mock scenario for the course-finish section (tools/coursefinish.js), run by tools/tests/test_coursefinish.py:
//   node create/test/mock_point_script.mjs <map>_io.js players=8 seconds=100 noinputs=Finish scenario=tools/tests/coursefinish_scenario.mjs
// Knives taken at round start come back in the sweep; finishers are slain and score 100, 80, 65 in order, a second finish scores
// nothing; 60 s after the first finish everyone still alive is slain; the next round starts the order again.
const knifeless = (p) => p && p.IsAlive() && !p.w.some((w) => w._c.includes('knife'));
const fails = [];
const got = [];
let stripped = false, firstAt = 0, knifeChecked = false, swept = false, round2 = false;

function finish(api, slot) {
  const c = api.ctrl(slot), p = api.pawn(slot);
  const before = c.score;
  api.input('Finish', { activator: p });
  got.push([slot, c.score - before, p.IsAlive()]);
}

export default {
  setup(api) {
    for (let s = 0; s < api.players.length; s++) api.manual.add(s);
  },
  tick(api) {
    const t = api.time;
    if (!stripped && t >= 0.2) {      // the first-round bug: players who spawned before the script was active have no knife
      stripped = true;                // (after the OnPlayerReset tick, which would otherwise hand it back)
      for (let s = 0; s < api.players.length; s++) {
        const p = api.pawn(s);
        if (p) for (const w of p.w.filter((x) => x._c.includes('knife'))) p.DestroyWeapon(w);
      }
    }
    if (!knifeChecked && t >= 6) {
      knifeChecked = true;
      for (let s = 0; s < api.players.length; s++) if (knifeless(api.pawn(s))) fails.push(`slot ${s} has no knife 6 s into the first round`);
    }
    if (!firstAt && t >= 10) { firstAt = t; finish(api, 0); finish(api, 1); finish(api, 2); finish(api, 0); }
    if (firstAt && !swept && t >= firstAt + 59) {
      const alive = api.players.filter((c) => c.pawn && c.pawn.IsAlive()).length;   // the mock reconnects one player halfway
      if (alive < 4) fails.push(`only ${alive} alive 59 s after the first finish: slain before the countdown ran out`);
      swept = true;
    }
    if (swept && t >= firstAt + 61 && t < firstAt + 61.05) {
      const alive = api.players.filter((c) => c.pawn && c.pawn.IsAlive()).length;
      if (alive) fails.push(`${alive} still alive 61 s after the first finish`);
    }
    if (!round2 && api.rounds >= 1 && t > firstAt + 68) {   // the wipe ends the round, the next starts 3 s later
      round2 = true;
      const s = 5, c = api.ctrl(s), before = c.score;
      api.input('Finish', { activator: api.pawn(s) });
      if (c.score - before !== 100) fails.push(`first finisher of round 2 scored ${c.score - before} (want 100)`);
    }
  },
  check() {
    const want = [[0, 100, false], [1, 80, false], [2, 65, false], [0, 0, false]];
    if (JSON.stringify(got) !== JSON.stringify(want)) fails.push(`finishes ${JSON.stringify(got)} (want ${JSON.stringify(want)})`);
    if (!round2) fails.push('no second round reached');
    return fails;
  },
};
