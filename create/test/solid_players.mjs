// solid_players.mjs: solid players and a solid world for the stand-in engine (mock_point_script.mjs), whose players otherwise walk through each
// other and whose traces answer at random. For anyone whose script puts players somewhere: it fails when the script puts one player into
// another, into a wall or over nothing, or leaves two stuck.
//
// Any script, without writing a test (a flat floor at the height of the lowest info_player_* point; the points must lie at one height):
//   node create/test/mock_point_script.mjs <script.js> <entities.json> players=64 seconds=60 scenario=create/test/solid_players.mjs
//   SOLID_WORLD=<world.json> before it: your own solids, [{ "min": [x, y, z], "max": [x, y, z] }, ...] (the floor is one of them)
// In a scenario of your own (create/test/README.md "Scenario files"; freespot_test.mjs is one):
//   import { solidPlayers } from './solid_players.mjs';   const S = solidPlayers({ world, strict: true });
//   export default { tick() { S.tick(); }, check() { return S.fails(); } };
//   (made while the scenario loads, not in setup(): the first players join, and are put somewhere, before setup() runs)
//   world   the solids, as above                      strict  also fail for players who were stacked by the engine or by the test, not by the script
//   stuck   seconds two may be in each other (2)      solid   (a, b) => boolean, are these two pawns solid to each other (all are)
//   With the mock's `calls` option the calls of this file are counted too (some 6000 a tick at 64 players): measure cost without it.
//   S.n     counts: put, mostInTick, stuckSteps, blocked, enginePairs        S.pairs()  who is in whom now, S.box(pawn)  he touches a solid
//
// What it models: a player is a box, 32 x 32 x 72 (54 ducked). Who starts a step inside another cannot move; who would walk into another or a
// wall steps round or stops; without ground he falls. TraceLine, TraceBox, TraceSphere (as a box) and TracePlayer are exact against the solids
// and the players (ignorePlayers, ignoreEntity). Not modelled: slopes, stairs, jumps, player clips, props of the map, pushing. TraceBullet is left as it is.
// How far checked: Simulated (freespot_test.mjs shows that it reports the fault and that it stays quiet without it). Whether CS2 frees two
// stuck players by itself in some cases is not modelled; on one map it was seen in CS2 not to.
// AI-generated code for skink52's cs2mapping. Licence: PolyForm Noncommercial 1.0.0 (see LICENSE).
import fs from 'node:fs';

const AX = ['x', 'y', 'z'], EPS = 1e-6, vec = (a) => ({ x: a[0], y: a[1], z: a[2] }), ZERO = { x: 0, y: 0, z: 0 };
/** a box swept from s to e against the solid b: null, or { t, axis, sign, inside } */
function sweep(s, e, mins, maxs, b) {
  let t0 = -Infinity, t1 = Infinity, axis = 'z', sign = 1, inside = true;
  for (const k of AX) {
    const lo = b.min[k] - maxs[k], hi = b.max[k] - mins[k], d = e[k] - s[k];
    if (s[k] <= lo + EPS || s[k] >= hi - EPS) inside = false;
    if (Math.abs(d) < 1e-9) { if (s[k] <= lo + EPS || s[k] >= hi - EPS) return null; continue; }
    const a = (lo - s[k]) / d, c = (hi - s[k]) / d, near = Math.min(a, c), far = Math.max(a, c);
    if (near > t0) { t0 = near; axis = k; sign = d > 0 ? -1 : 1; } if (far < t1) t1 = far;
  }
  if (inside) return { t: 0, axis: 'z', sign: 1, inside: true };
  return t0 >= -EPS && t0 <= 1 && t1 - t0 > EPS ? { t: Math.max(0, t0), axis, sign, inside: false } : null;
}

export function solidPlayers(o = {}) {
  const { Instance, CSPlayerPawn, CSInputs: IN } = globalThis.__mock_cs2, everyone = () => Instance.GetAllPlayerControllers(), time = () => Instance.GetGameTime(), STUCK = o.stuck ?? 2, solid = o.solid || (() => true);
  const world = (o.world || []).map((b) => ({ min: Array.isArray(b.min) ? vec(b.min) : b.min, max: Array.isArray(b.max) ? vec(b.max) : b.max }));
  const n = { put: 0, mostInTick: 0, stuckSteps: 0, blocked: 0, enginePairs: 0 }, bad = new Map(), since = new Map(), put = new Set(), byScript = new Set();
  const men = () => everyone().filter((c) => c.connected && c.pawn && c.pawn._ok && c.pawn._alive && c._team >= 2).map((c) => c.pawn);
  const tall = (p) => (p.IsDucked() ? 54 : 72), HULL = (h) => [{ x: -16, y: -16, z: 0 }, { x: 16, y: 16, z: h }];
  const asBox = (p) => ({ min: { x: p._p.x - 16, y: p._p.y - 16, z: p._p.z }, max: { x: p._p.x + 16, y: p._p.y + 16, z: p._p.z + tall(p) }, ent: p });
  function trace(s, e, mins, maxs, skipPlayers, ignore) {
    const list = skipPlayers ? world : world.concat(men().map(asBox)); let hit = null, b0 = null;
    for (const b of list) { if (b.ent && ignore.includes(b.ent)) continue; const h = sweep(s, e, mins, maxs, b); if (h && (!hit || h.inside || h.t < hit.t)) { hit = h; b0 = b; if (h.inside) break; } }
    const len = Math.hypot(e.x - s.x, e.y - s.y, e.z - s.z), t = hit ? Math.max(0, hit.t - (len ? 0.03125 / len : 0)) : 1;      // (it stops a hair before the surface, as Source does)
    return { didHit: !!hit, startedInSolid: !!hit && hit.inside, fraction: t, end: { x: s.x + (e.x - s.x) * t, y: s.y + (e.y - s.y) * t, z: s.z + (e.z - s.z) * t },
      normal: hit ? { ...ZERO, [hit.axis]: hit.sign } : { ...ZERO }, hitEntity: b0 && b0.ent ? b0.ent : undefined };
  }
  const ign = (c) => [].concat(c.ignoreEntity || []);
  Instance.TraceLine = (c) => trace(c.start, c.end, ZERO, ZERO, !!c.ignorePlayers, ign(c));
  Instance.TraceBox = (c) => trace(c.start, c.end, c.mins, c.maxs, !!c.ignorePlayers, ign(c));
  Instance.TraceSphere = (c) => trace(c.start, c.end, { x: -c.radius, y: -c.radius, z: -c.radius }, { x: c.radius, y: c.radius, z: c.radius }, !!c.ignorePlayers, ign(c));
  Instance.TracePlayer = (c) => trace(c.start, c.end || c.start, ...HULL((c.isDucked ?? c.player.IsDucked()) ? 54 : 72), false, [c.player]);
  for (const m of ['Teleport', 'Move']) { const f = CSPlayerPawn.prototype[m]; CSPlayerPawn.prototype[m] = function (...a) { const r = f.apply(this, a); if (a[0] && a[0].position) { put.add(this); byScript.add(this.ctl.slot); } return r; }; }

  const say = (k, m) => { if (!bad.has(k)) bad.set(k, m + ' (t ' + time().toFixed(2) + ')'); };
  const who = (p) => 'slot ' + p.ctl.slot, at = (p) => AX.map((k) => Math.round(p._p[k])).join(' ');
  function hit(a, b) {
    if (Math.abs(a._p.x - b._p.x) >= 31 || Math.abs(a._p.y - b._p.y) >= 31 || !solid(a, b)) return false;
    const dz = Math.abs(a._p.z - b._p.z); return dz < 52 || dz < tall(a._p.z < b._p.z ? a : b) - 2;
  }
  const pairs = () => { const l = men(), r = []; for (let i = 0; i < l.length; i++) for (let j = i + 1; j < l.length; j++) if (hit(l[i], l[j])) r.push([l[i], l[j]]); return r; };
  const box = (p) => { const [a, b] = HULL(tall(p)); return world.some((w) => AX.every((k) => p._p[k] + b[k] > w.min[k] + 1 && p._p[k] + a[k] < w.max[k] - 1)); };
  function look() {      // after the script had its say
    const P = pairs(), seen = new Set();
    for (const p of put) {
      if (!p._ok || !p._alive) continue; n.put++;
      if (box(p)) say('wall', 'the script put ' + who(p) + ' into a solid at ' + at(p));
      else if (!trace(p._p, { ...p._p, z: p._p.z - 400 }, ...HULL(72), true, []).didHit) say('ground', 'the script put ' + who(p) + ' over nothing at ' + at(p));
    }
    n.mostInTick = Math.max(n.mostInTick, put.size);
    for (const [a, b] of P) {
      const k = a.ctl.slot + ' ' + b.ctl.slot, mine = byScript.has(a.ctl.slot) || byScript.has(b.ctl.slot); seen.add(k);
      if (put.has(a) || put.has(b)) say('put', 'the script put ' + who(a) + ' and ' + who(b) + ' into each other at ' + at(a));
      if (!since.has(k)) { since.set(k, time()); if (!mine) n.enginePairs++; }
      if (time() - since.get(k) > STUCK && (o.strict || mine)) say('stuck', who(a) + ' and ' + who(b) + ' have been stuck in each other for ' + STUCK + ' s');
    }
    for (const k of [...since.keys()]) if (!seen.has(k)) since.delete(k);
    put.clear();
  }
  function walk() {
    const l = men(), was = pairs(), inOther = new Set(was.flat());
    for (const p of l) {
      const y = p._eye.yaw * Math.PI / 180, f = (p.keys & IN.FORWARD ? 1 : 0) - (p.keys & IN.BACK ? 1 : 0), s = (p.keys & IN.LEFT ? 1 : 0) - (p.keys & IN.RIGHT ? 1 : 0);
      if (inOther.has(p)) { if (f || s) n.stuckSteps++; continue; }
      const go = (dx, dy, dz) => trace(p._p, { x: p._p.x + dx, y: p._p.y + dy, z: p._p.z + dz }, ...HULL(tall(p)), false, l.filter((q) => q === p || !solid(p, q)));
      if (f || s) {
        const v = 250 / 64 / Math.hypot(f, s), dx = (Math.cos(y) * f - Math.sin(y) * s) * v, dy = (Math.sin(y) * f + Math.cos(y) * s) * v; let r = go(dx, dy, 0);
        if (r.didHit) { n.blocked++; r = [go(-dy, dx, 0), go(dy, -dx, 0)].find((q) => !q.didHit) || null; }
        if (r) p._p = r.end;
      }
      const d = go(0, 0, -10); if (!d.startedInSolid && d.fraction > 0.01) p._p = d.end;
    }
  }
  return { n, pairs, box, trace, tick() { look(); byScriptGone(); walk(); Instance.QueueAfterThinks(look); }, fails: () => { look(); return [...bad.values()].map((m) => 'solid: ' + m); } };
  function byScriptGone() { for (const c of everyone()) if (!c.pawn || !c.pawn._alive) byScript.delete(c.slot); }      // (his next place is the engine's until the script moves him)
}

// used as the scenario itself
let S = null;
if (globalThis.__mock_cs2 && process.argv.some((a) => /^scenario=(.*[\\/])?solid_players\.mjs$/.test(a))) {
  const own = process.env.SOLID_WORLD, pts = ['info_player_terrorist', 'info_player_counterterrorist', 'info_player_start'].flatMap((c) => globalThis.__mock_cs2.Entities.FindByClass(c)).map((e) => e.GetAbsOrigin().z), floor = pts.length ? Math.min(...pts) : 0;
  S = solidPlayers({ world: own ? JSON.parse(fs.readFileSync(own, 'utf8')) : [{ min: [-16384, -16384, floor - 64], max: [16384, 16384, floor] }] });
}
export default { tick() { S.tick(); }, check() { console.log('solid players: ' + JSON.stringify(S.n)); return S.fails(); } };
