// Mock scenario for gen_script's spawn-equip section with a [{strip: true, items: ["weapon_knife"]}] equip, run by
// tools/tests/test_spawnequip.py:
//   node create/test/mock_point_script.mjs <map>_io.js players=8 seconds=40 round=12 scenario=tools/tests/spawnequip_scenario.mjs
// Slots 0-3 join silently before the first round (no OnPlayerReset, as on a map load): the sweep must still strip them to a knife.
// A weapon given after a normal spawn (slot 4 in round 1, slot 0 in round 2) must survive the sweeps.
const MISSED = [0, 1, 2, 3];
const classes = (p) => (p ? p.w.map((w) => w._c) : []);
const fails = [];
let gave1 = false, checked1 = false, round2At = 0, gave2 = false, checked2 = false;

export default {
  setup(api) {
    for (let s = 0; s < api.players.length; s++) api.manual.add(s);
    for (const s of MISSED) api.connect(s, false, 2 + (s % 2), true);
  },
  tick(api) {
    const t = api.time;
    if (!gave1 && t >= 0.2) { gave1 = true; api.pawn(4).GiveNamedItem('weapon_ak47', false); }
    if (!checked1 && t >= 6) {
      checked1 = true;
      for (const s of MISSED) {
        const w = classes(api.pawn(s));
        if (w.length !== 1 || !w[0].includes('knife')) fails.push(`slot ${s} (no OnPlayerReset) has [${w}] 6 s in, want only a knife`);
      }
      if (!classes(api.pawn(4)).includes('weapon_ak47')) fails.push('slot 4 lost the weapon it got after spawning (swept although equipped)');
    }
    if (api.rounds >= 1 && !api.roundOver && !round2At) round2At = t;
    if (round2At && !gave2 && t >= round2At + 0.2) { gave2 = true; api.pawn(0).GiveNamedItem('weapon_ak47', false); }
    if (round2At && !checked2 && t >= round2At + 6) {
      checked2 = true;
      const w = classes(api.pawn(0));
      if (!w.includes('weapon_ak47')) fails.push(`round 2: slot 0 has [${w}], lost the weapon it got after spawning`);
      for (let s = 0; s < api.players.length; s++) {
        const p = api.pawn(s);
        if (p && p.IsAlive() && !classes(p).some((c) => c.includes('knife'))) fails.push(`round 2: slot ${s} has no knife`);
      }
    }
  },
  check() {
    if (!checked1) fails.push('never reached the first-round check');
    if (!checked2) fails.push('never reached the round-2 check');
    return fails;
  },
};
