// Hats (28 Dec 2026): nobody has one without a server; hat_test; asking and answering; on the head in every tick, falls when he dies, never on a demon,
// an invisible man or whoever takes over the slot. Also for Hellmatch: FDM_SCRIPT=<hellmatch-cs2>/out/addon/maps/scripts/freedm.js, option novote.
// Run: 48 humans, 16 bots, 75 s.
import { rm, pe, timeline, checker } from './_lib.mjs';
const { probs, want } = checker(), SH = 0x40000, IDS = 'tophat wizard cowboy party crown viking propeller pumpkin cone halo horns chef pirate fez santa slime demon'.split(' ');
const inp = (api, n, slot) => api.hooks['input:' + n](slot === undefined ? {} : { activator: api.ctrl(slot).pawn });
const lines = (api, re) => (api.stats.hat || []).filter((l) => re.test(l)).length;
const each = (api, f) => { for (const v of api.dbg().views.values()) for (const [pl, h] of v.hats) f(pl, h, v); };
const count = (api) => { let n = 0; each(api, () => n++); return n; };
const live = (api) => { let n = 0; for (const a of rm(api).arenas) for (const p of a.players.values()) if (p.playerstate === 'live' && !p.zclass && !p.spectating && p.mo && !(p.mo.flags & SH)) n++; return n; };
const kill = (api, slot, over) => { const p = pe(api, slot).player; if (!p || !p.mo) return false; p.protectUntil = 0; p.powers[0] = 0; p.armorpoints = 0; p.arena.run(() => api.ctx.damageMobj(p.mo, null, null, p.health + over)); return p.playerstate !== 'live'; };
const said = new Map(); let seen = 0, most = 0, fell = 0, near = 0, late = new Map(), shadow = -1, dead = -1, gib = -1, first = [], looked = 0, test = 0;
const wear = (api, s, id) => { inp(api, id ? 'hat_wear_' + id : 'hat_none', s); said.set(s, id); };
const steps = timeline([
  [7, (api) => { want(lines(api, / -1 hello 1$/) >= 2, 'hello at the start and at the round: ' + lines(api, /hello/)); want(!lines(api, /want/) && !count(api), 'quiet without a plugin'); inp(api, 'hat_test'); test = 1; }],
  [11, (api) => { want(count(api) > live(api) * .8 && count(api) > 20, `hat_test: ${count(api)} hats, ${live(api)} marines`); each(api, (p, h) => { first[p.slot] = h.id; }); inp(api, 'hat_test'); }],
  [12, (api) => { let same = 0; each(api, (p, h) => { if (first[p.slot] === h.id) same++; }); want(!same, same + ' kept the hat of the first test'); inp(api, 'hat_test_off'); test = 0; }],
  [12.5, (api) => { want(!count(api), 'hat_test_off leaves ' + count(api)); want(!lines(api, /want/), 'asked without a plugin'); inp(api, 'hat_on'); }],
  [13.4, (api) => { const n = api.players.filter((c) => c.connected && !c.bot).length; want(lines(api, /want/) === n, `asked for ${lines(api, /want/)} of ${n}`); want(!count(api), 'hats before the answer'); inp(api, 'hat_test');
    for (let s = 0; s < 40; s++) wear(api, s, s === 5 ? null : IDS[s % 17]); }],
  [14, (api) => { want(count(api) > 15, count(api) + ' hats'); each(api, (p, h) => want(said.get(p.slot) === h.id, `slot ${p.slot} wears ${h.id}, said was ${said.get(p.slot)}`)); wear(api, 5, 'santa'); wear(api, 6, 'fez'); wear(api, 7, null); }],
  [18.6, (api) => { want(lines(api, / 45 want$/) === 2, 'the second question after 5 s: ' + lines(api, / 45 want$/)); want(lines(api, / 3 want$/) === 1, 'asked again after the answer'); for (let s = 40; s < 48; s++) wear(api, s, 'crown'); }],
  [19, (api) => { let n = 0; each(api, (p) => { if (p.slot === shadow) n++; }); const L = []; each(api, (p) => { if (p.slot < 48 && !pe(api, p.slot).bot) L.push(p.slot); }); [shadow, dead, gib] = L; want(gib !== undefined, 'three to work with'); }],
  [20, (api) => { let had = 0; for (const v of api.dbg().views.values()) had += v.fallen.length; want(kill(api, dead, 3), 'shot dead'); fell = had; }],
  [20.3, (api) => { let n = 0; for (const v of api.dbg().views.values()) n += v.fallen.length; want(n > fell, 'no hat fell'); want(kill(api, gib, 900), 'blown up'); }],
  [20.6, (api) => { each(api, (p) => want(p.slot !== gib || p.playerstate === 'live', 'a hat on pieces')); }],
  [22, (api) => { shadow = -1; const c = api.ctrl(dead); api.disconnect(c); const d = api.connect('newcomer', c.team, false); want(d.slot === dead, 'the same slot'); said.delete(dead); }],
  [24, (api) => { each(api, (p) => want(p.slot !== dead, 'the newcomer has the hat of who left')); want(lines(api, new RegExp(' ' + dead + ' want$')) >= 2, 'asked for the newcomer'); wear(api, dead, 'halo'); }],
  [26, (api) => { inp(api, 'hat_on'); }],
]);
function look(api) {
  const D = api.dbg(); if (D.phase !== 'running' || (!test && !said.size)) return;
  const used = new Set();
  for (const v of D.views.values()) {
    for (const p of v.props.values()) used.add(p);
    for (const h of [...v.hats.values(), ...v.fallen]) { want(h.p && !used.has(h.p) && h.p.ent.valid, 'a prop used twice'); used.add(h.p); }
    for (const f of v.fallen) { if (f.still) { near++; const a = v.arena.level, z = f.p.ent.pos.z - v.off[2]; want(Math.abs(z - f.z1 * 1.2) < .1, 'a fallen hat in the air'); } }
    most = Math.max(most, v.hats.size);
    for (const pl of v.arena.players.values()) {
      const h = v.hats.get(pl), mo = pl.mo, mp = mo && v.props.get(mo.id), hidden = !mo || mo.flags & SH, should = mp && !mp.hidden && !pl.zclass && pl.playerstate === 'live' && !pl.spectating && !hidden && mo.frame < 7 && (test || said.get(pl.slot)) && !(!pl.isBot && (pl.pitch || 0) < -35);
      if (h && pl.zclass) want(false, 'a demon with a hat'); if (h && hidden) want(false, 'a hat on an invisible man');
      const k = v.off + ':' + pl.slot; if (should && !h) { late.set(k, (late.get(k) || 0) + 1); want(late.get(k) < 90, `slot ${pl.slot} waits for his hat`); } else late.delete(k);
      if (!h || !should) continue;
      looked++; const a = h.p.ent.pos, b = mp.ent.pos, d = Math.hypot(a.x - b.x, a.y - b.y), z = a.z - b.z;
      want(d < 3 && z > 58 && z < 61, `not on his head: ${d.toFixed(1)} aside, ${z.toFixed(1)} up, frame ${mo.frame}`); want(Math.abs(((h.p.ent.ang.yaw - mp.ent.ang.yaw) % 360)) < .01, 'turned another way'); want(h.p.ent.color && h.p.ent.color.r === mp.ent.color.r, 'another light');
    }
  }
}
export default { tick(api) { steps(api); if (api.time > 19 && api.time < 22 && shadow >= 0) { const p = pe(api, shadow).player; if (p) { p.powers[2] = 1000; if (p.mo) p.mo.flags |= SH; } } api.late = 1; },
  after: look, check(api) { want(looked > 20000, looked + ' looks'); want(near > 50, near + ' looks at fallen hats'); api.log(`${looked} looks, most hats in one arena ${most}, ${lines(api, /want/)} questions`); return [...probs]; } };
