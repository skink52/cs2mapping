// !watch holds until !back (27 Dec 2026: the first turn of the view ended it); an idle player still comes back by moving.
// Also run for Hellmatch: FDM_SCRIPT=<hellmatch-cs2>/out/addon/maps/scripts/freedm.js, option novote. Run: 4 humans, 0 bots, 100 s.
import { rm, pe, checker } from './_lib.mjs';
const { probs, want } = checker();
const say = (api, slot, text) => api.hooks.OnPlayerChat({ player: api.ctrl(slot), text });
const bottom = (api, slot) => api.hudLine(slot, 'fdm_spec', 32);
const turn = (api, slot) => { const p = api.ctrl(slot).pawn; if (p) p.eye.yaw = (p.eye.yaw + 5) % 360; };
let t0 = 0, step = 0, round0 = 0, held = 0, idle = 0;
function tick(api) {
  const x = pe(api, 0), t = api.time; if (!x) return;
  if (!step && t >= 9 && x.status === 'playing') { say(api, 0, '!watch'); t0 = t; step = 1; round0 = rm(api).roundNumber; return; }
  if (step === 1) {
    turn(api, 0);                                   // he looks around all the time
    if (t > t0 + 0.5 && api.dbg().phase === 'running' && x.status === 'spectating') { held++; /* CHAT: = the mock's own !help */ want(/^(WATCHING|CHAT:)/.test(bottom(api, 0)), `his line while turning: "${bottom(api, 0)}"`); }
    want(x.status !== 'playing', 'put back into a game without !back');
    if (t > t0 + 45 && rm(api).roundNumber > round0) { say(api, 0, '!back'); want(!x.afk, '!back ends it'); step = 2; t0 = t; }
  } else if (step === 2 && t > t0 + 1) {            // marked idle (not by !watch): moving brings him back
    const y = pe(api, 1);
    if (y.status === 'playing') { y.afk = true; y.watching = false; idle = 1; api.manual.add(1); rm(api).leaveArena(y, 'afk'); rm(api).spectate(y); step = 3; t0 = t; }
  } else if (step === 3) { turn(api, 1); if (t > t0 + 1) { want(!pe(api, 1).afk, 'an idle player who moves is back'); step = 4; } }
}
export default { setup(api) { api.manual.add(0); }, tick, check: () => { want(step === 4 && held > 100, `ran to the end: step ${step}, held ${held}`); return [...probs]; } };
