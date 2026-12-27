// chatans_hook.mjs: words typed in chat are answered in chat too, and !air without a seat says first that a flag earns it (playtest 14). AI-generated (Claude) for skink52.
//   node test/mock.mjs 4 60 humans=3 [plugin=1] hook=test/chatans_hook.mjs
export function makeHook(E) {
  const { hooks, stats, fail, ctls } = E, P = (c) => E.D().players.get(c.slot), said = (n0) => (stats.chat || []).slice(n0).map((x) => x.text), T = () => E.time();
  const steps = [], say = (c, t) => hooks.chat({ player: c, text: t, team: c.team }); let n0 = 0, at = 0, i = 0, c = null, done = 0, shown = '';
  const step = (wait, go, check) => steps.push({ wait, go, check });
  const far = () => { const q = P(c); q.rq = 0; q.seatLives = 0; q.cls = 'rifleman'; q.clsPick = false; q.clsNext = ''; q.lastCombat = -99; };
  const toast = (re) => (l, t) => re.test(t) ? '' : 'the screen says "' + t + '"', line = (re) => (l) => l.length === 1 && re.test(l[0]) ? '' : 'chat: ' + JSON.stringify(l), none = (l) => l.length ? 'chat: ' + JSON.stringify(l) : '', both = (...f) => (l, t) => f.map((g) => g(l, t)).filter(Boolean).join('; ');
  const eco = () => E.D().fn.costOf('pilot') !== undefined;
  step(3.4, () => { far(); say(c, '!air'); }, both((l, t) => (eco() ? /^PILOT: CAPTURE A FLAG OR \d+ PTS$/ : /^PILOT: CAPTURE A FLAG$/).test(t) ? '' : 'the screen says "' + t + '"', line(/^\[mv\] .*the pilot seat is earned first: capture a flag.*then !pilot$/)));
  step(3.4, () => { P(c).seatLives = 2; say(c, '!air'); }, both(toast(/^PILOT: AT YOUR PAD$/), line(/you have the pilot seat: type !pilot at your helipad/)));
  step(3.4, () => { far(); say(c, '!class support'); }, line(/SUPPORT from your next life/));
  step(3.4, () => say(c, '!class support'), line(/you are SUPPORT already/));
  step(3.4, () => say(c, '!class'), line(/you are SUPPORT\. !class infantry \| /));
  step(3.4, () => { for (let k = 0; k < 6; k++) say(c, '!class'); }, line(/you are SUPPORT/));      // six in a row: one line
  step(33, () => {}, none);
  step(1.6, () => say(c, '!class'), none);                                                        // half a minute later he has seen that the screen answers
  step(3.4, () => say(c, '!class'), line(/you are SUPPORT/));                                      // he asks again: in chat too
  return {
    act() {
      if (T() < 1) return;
      if (!c) { c = ctls.find((x) => x && !x.bot && x.pawn.hp > 0 && P(x) && P(x).deployed && !P(x).heli && P(x).mount < 0 && !P(x).board && !E.D().fn.nearOwnPad(x.team, x.pawn.pos)); if (!c) return; at = 0; }
      c.stunt = 'chatans'; c.god = true; c.pawn.keys = 0;
      if (at && T() < at) return;
      if (at) { const e = steps[i].check(said(n0).filter((l) => l.includes(E.D().fn.nameOf ? E.D().fn.nameOf(c.slot) : '')), shown); if (e) fail('chat answers, step ' + (i + 1) + ': ' + e); else done++; i++; at = 0; if (i >= steps.length) { i = -1; } }
      if (i < 0 || i >= steps.length) { at = 1e9; return; }
      n0 = (stats.chat || []).length; steps[i].go(); shown = (P(c).hud.get('mv_toast_text') || {}).w || ''; at = T() + steps[i].wait;
    },
    after() {}, end() { if (done !== steps.length) fail('chat answers: ' + done + ' of ' + steps.length + ' steps'); console.log('chat answers: ' + done + ' of ' + steps.length + ' steps right'); },
  };
}
