// !watch by the last living human of a side (27 Dec 2026: he kept his own still picture and HUD, and the chat named the result
// twice), then by the only other player too, when there is nobody left to look at.
// Run: 2 humans, 0 bots, 40 s.
import { rm, pe, timeline, checker } from './_lib.mjs';
const { probs, want } = checker();
const say = (api, slot, text) => api.hooks.OnPlayerChat({ player: api.ctrl(slot), text });
const bottom = (api, slot) => api.hudLine(slot, 'fdm_spec', 32);
const overs = (api) => api.stats.says.filter((m) => /OVERRUN/.test(m) && !/Round over/.test(m)).length;
let n0 = 0, other = 1, me = 0, t0 = 0;
const steps = timeline([
  [9, (api) => {
    want(rm(api).state === 'running' && !rm(api).survival && rm(api).arenas.length === 2, 'a ZE round with two arenas runs');
    n0 = overs(api); say(api, me, '!watch');
  }],
  [9.6, (api) => {
    const x = pe(api, me);
    want(x.status === 'spectating' && x.spec.target === pe(api, other).slot, `he looks at the other side's human: ${x.status} ${JSON.stringify(x.spec)}`);
    want(/^WATCHING/.test(bottom(api, me)), 'his bottom line: "' + bottom(api, me) + '"');
  }],
  [12, (api) => {
    want(overs(api) - n0 === 1, `the result is said ${overs(api) - n0} times`);
    want(/^WATCHING/.test(bottom(api, me)), 'his bottom line after the end: "' + bottom(api, me) + '"');
    say(api, other, '!watch');
  }],
  [12.6, (api) => { for (const s of [me, other]) want(/^WATCHING/.test(bottom(api, s)) && api.hudClass(s, 'fdm_root') === 'Lobby', `nobody left: slot ${s} shows "${bottom(api, s)}", ${api.hudClass(s, 'fdm_root')}`); }],
]);
export default { setup(api) { api.manual.add(0); api.manual.add(1); }, tick: steps, check: () => [...probs] };
