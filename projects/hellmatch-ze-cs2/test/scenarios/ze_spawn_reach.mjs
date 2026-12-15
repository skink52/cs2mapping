// 16 Dec 2026 (skink52's playtest: "demons spawn in the arena but on the other side of walls that aren't accessible yet"):
// every zombie that comes in (AI of the horde, the level's own monsters, zombie players rising) can walk to a live human
// of its arena as the level is open at that moment. 4 humans + 12 bots, 60 s, zemap=e1m1 (the worst level before the fix:
// AI in the void behind the atrium's slanted walls, in the monster closet behind the south yard's bars).
//   the check is test/ze_reach_walk.cjs (a walk over an 8-unit grid with Doom's step, headroom, one-sided and blocking
//   lines, shut doors and lifts), independent of the game's own sector graph
//   CT human 1 and 5 CT bots die at 3 s (zombie players in the T arena), another T-arena human every 15 s
//   a stage boss is exempt (it always comes, at the sidecar's spot) but still never out in the void
// The full sweep over every level and stage is node test/ze_spawn_reach.cjs all 400 (about a minute).
import { createRequire } from 'module';
import { rm, pe, killDoom, timeline, invariants, checker, god, arenaOf } from './_lib.mjs';
const require = createRequire(import.meta.url);
const { ReachWalk } = require('../ze_reach_walk.cjs');
const { probs, want } = checker();
const seen = { players: 0, ai: 0, bad: [] };
const walkers = new Map();
const walkerFor = (a) => { let w = walkers.get(a.level); if (!w) { w = new ReachWalk(a.level); walkers.set(a.level, w); } return w; };

function checkSpawn(a, mo, what, boss) {
  if (!mo || !a || !a.ze || a.zeFinale) return;
  const hs = a.ze.humans().map((p) => p.mo).filter(Boolean);
  if (!hs.length) return;
  const w = walkerFor(a), at = `${Math.round(mo.x)},${Math.round(mo.y)} sector ${a.level.sectorAt(mo.x, mo.y).id}`;
  if (!w.inSector(mo.x, mo.y)) { seen.bad.push(`t=${(a.leveltime / 35).toFixed(1)} ${a.mapId} ${what} at ${at}: out in the void`); return; }
  if (boss) return;
  const r = w.check(a, mo.x, mo.y, hs, { monster: what.startsWith('AI'), float: !!(mo.flags & 0x4000) });
  if (!r.ok) seen.bad.push(`t=${(a.leveltime / 35).toFixed(1)} ${a.mapId} ${what} at ${at}`);
}
function hook(api) {
  const R = api.ctx.__ZeRound.prototype, sz = R.spawnZombie;
  R.spawnZombie = function (a, p) { const ok = sz.call(this, a, p); if (ok) { seen.players++; checkSpawn(a, p.mo, 'zombie player ' + p.name); } return ok; };
}
let aiHooked = false;
function hookAi(api) {
  const a = arenaOf(api, 2);
  if (aiHooked || !a || !a.director) return;
  aiHooked = true;
  const D = Object.getPrototypeOf(a.director), sa = D.spawnAt, pa = D.placeAt;
  D.spawnAt = function (type, x, y, opts) { const mo = sa.call(this, type, x, y, opts); if (mo) { seen.ai++; checkSpawn(this.a, mo, 'AI ' + type, opts && opts.boss); } return mo; };
  if (pa) D.placeAt = function (type, x, y, angle, opts) { const mo = pa.call(this, type, x, y, angle, opts); if (mo) { seen.ai++; checkSpawn(this.a, mo, 'AI ' + type + ' (map monster)', opts && opts.boss); } return mo; };
}
function killOneT(api) {
  const a = arenaOf(api, 2);
  const hs = a ? [...a.players.values()].filter((p) => p.isBot && !p.zclass && p.playerstate === 'live') : [];
  if (hs.length > 2) { hs[0].powers[0] = 0; killDoom(api, hs[0].slot, null); api.log(`T bot ${hs[0].name} killed`); }
}
const steps = timeline([
  [3, (api) => {
    killDoom(api, 1, null);
    let n = 0;
    for (const p of arenaOf(api, 3).players.values()) if (p.isBot && !p.zclass && p.playerstate === 'live' && n < 5) { killDoom(api, p.slot, null); n++; }
    api.log(`CT human 1 and ${n} CT bots killed: zombies in the T arena`);
  }],
  [15, killOneT], [30, killOneT], [45, killOneT],
]);
export default {
  setup(api) { for (const s of [0, 1, 2, 3]) api.manual.add(s); hook(api); },
  tick(api) {
    god(api); hookAi(api);
    // the T arena's human bots are kept alive (there have to be humans to reach), except the ones killed above
    const a = arenaOf(api, 2);
    if (a) for (const p of a.players.values()) if (p.isBot && !p.zclass && p.playerstate === 'live') p.powers[0] = 1 << 20;
    steps(api); invariants(api, probs);
  },
  check(api) {
    api.log(`zombie players spawned ${seen.players}, AI ${seen.ai}; cut off: ${seen.bad.length}`);
    for (const b of seen.bad.slice(0, 8)) probs.add('spawned where no live human can be walked to: ' + b);
    want(seen.players >= 3 && seen.ai >= 20, `enough spawns to judge: ${seen.players} players, ${seen.ai} AI`);
    return [...probs];
  },
};
