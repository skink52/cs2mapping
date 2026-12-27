// suicide.mjs: a death with no damage event ("kill" in the console, a plugin's suicide) leaves one body: ours, with CS2's own ragdoll hidden like after a shot;
// and with too few players the HUD says WAITING and the count, no clock. A scenario of create/test/mock_point_script.mjs, players=4 (run_mock.sh). AI-generated (Claude) for skink52.
const PREP = 1, ACTIVE = 2, bad = [], want = (ok, t) => { if (!ok && bad.length < 12) bad.push(t); };
let step = 0, at = 0, v = -1, clock = 0, waits = 0, twos = 0;
const T = () => globalThis.__ttt, hud = (api, s) => ['KRole.role', 'KSub.sub', 'TopT.t'].map((x) => api.hudVar(s, ...x.split('.'))).join(' | ');
export default {
  tick(api) {
    const t = T(); if (!t || api.time < 3) return;
    if (step === 0 && t.phase === ACTIVE) {
      v = [...t.players.values()].findIndex((p) => p.role === 1 && api.pawn(p.slot).IsAlive()); v = [...t.players.keys()][v]; const pw = api.pawn(v);
      pw._alive = false; pw._hp = 0; api.fire('OnPlayerKill', { player: pw, attacker: undefined, inflictor: undefined, weapon: undefined });
      want(pw.GetModelScale() < 0.1, `the dead player's own ragdoll is not hidden: scale ${pw.GetModelScale()}`); want(t.bodies.filter((b) => b.slot === v && b.ent).length === 1, 'not one body of ours'); step = 1; at = api.time;
    } else if (step === 1 && t.phase === PREP && api.pawn(v) && api.pawn(v).IsAlive() && api.time > at + 3) {
      want(api.pawn(v).GetModelScale() === 1, `alive again with scale ${api.pawn(v).GetModelScale()}`);
      for (const s of [2, 3]) api.disconnect(api.ctrl(s)); step = 2; at = api.time;
    } else if (step === 2 && t.phase === PREP && api.time > at + 40) {                // (two are left, now and then one of them dead; three are needed)
      const h = hud(api, 0); waits++; if (/\d:\d\d/.test(h)) clock++;
      twos += /2\/3$/.test(h); want(/^WAITING \| Players ([12]\/3) \| WAITING \1$/.test(h), 'two players read: ' + h);
      if (api.time > at + 60) { api.connect(2, false, 2); step = 3; at = api.time; }
    } else if (step === 3 && t.phase === ACTIVE) { want(!/WAITING/.test(hud(api, 0)) || api.time < at + 1, 'WAITING in a round: ' + hud(api, 0)); if (api.time > at + 20) step = 4; }
  },
  check() { want(step >= 3 && waits > 100, `ran to the end: step ${step}, ${waits} looks`); want(twos > 100, 'never 2/3'); want(!clock, clock + ' looks with a clock'); return bad; },
};
