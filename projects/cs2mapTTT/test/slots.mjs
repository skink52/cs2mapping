// slots.mjs: does somebody who takes over a slot start fresh? A bot's OnPlayerConnect has no player (seen in CS2, 27 Dec 2026) and a slot can change hands with no event at all; before 1.2.3 the newcomer could keep the
// old one's karma, credits or a kill that was waiting. Three ways in: with events, without a disconnect, without any event. A scenario of create/test/mock_point_script.mjs (run_mock.sh adds a line to the script that shows
// its state here). AI-generated (Claude) for skink52
const names = new WeakMap(), bad = [], n = { events: 0, nodisconnect: 0, silent: 0, back: 0 }; let made = 0, next = '', due = [];
const nameOf = (c) => { let s = names.get(c); if (!s) names.set(c, s = next || 'Name' + ++made); return s; };
const hard = (t) => { if (bad.length < 12) bad.push(t); };
export default {
  setup(api) { api.ctrl(0).constructor.prototype.GetPlayerName = function () { return nameOf(this); }; for (const c of api.players) if (c) nameOf(c); },
  tick(api) {
    const T = globalThis.__ttt; if (!T || api.tick < 640) return;
    for (const d of due.filter((x) => x.at <= api.tick)) d.look(); due = due.filter((x) => x.at > api.tick);
    if (api.tick % 96) return;
    const k = api.tick / 96, slot = 1 + k * 7 % 14, old = T.players.get(slot), c0 = api.ctrl(slot), way = ['events', 'nodisconnect', 'silent'][k % 3], bot = k % 4 < 2; if (!old || !c0 || !old.ctrl) return;
    const was = nameOf(c0), low = 300 + k % 300; old.karma = low; old.karmaBase = low; old.credits = 9; old.cleanRound = false; old.lastHit = { slot: 0, t: api.time, types: 0, weapon: null }; old.msg = 'for ' + was;
    const back = k % 5 === 4; next = back ? was : ''; if (way === 'events') api.disconnect(c0); const c = api.connect(slot, bot, 2 + k % 2, way === 'silent'); nameOf(c); next = ''; n[way]++; if (back) n.back++;
    due.push({ at: api.tick + 2, look() {
      const p = T.players.get(slot); if (api.ctrl(slot) !== c) return; const who = `slot ${slot} (${way}, ${bot ? 'bot' : 'human'}, phase ${T.phase})`;
      if (!p || p === old) return hard(`${who}: ${nameOf(c)} plays on with the state of ${was}`);
      if (p.ctrl !== c || p.name !== nameOf(c)) hard(`${who}: the script takes ${nameOf(c)} for ${p.name}`); if (p.credits > 3) hard(`${who}: he has the credits of ${was}`);
      if (Math.abs(p.karma - (back ? low : 1000)) > 60) hard(`${who}: karma ${p.karma}, it should be ${back ? low : 1000}${back ? ' (he was here before)' : ''}`);
    } });
  },
  check() { if (!n.events || !n.nodisconnect || !n.silent || !n.back) bad.push('slots.mjs saw too little: ' + JSON.stringify(n)); console.log('slots.mjs: ' + JSON.stringify(n)); return bad; },
};
