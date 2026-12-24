// freespot.js: a free place for every player a cs_script puts down. For any script that teleports players to spawn points, out of vehicles or
// back into the field. Players are solid to each other (always to enemies, to team-mates with mp_solid_teammates 1): two put on one spot stay
// stuck inside each other. It happens as soon as more players come at once than there are points, also when each choice "looks where the others
// are": a list of positions made at the start of the tick does not show who was put down since. Whether CS2's own GetAbsOrigin does is not known here.
//
// Use: a module for create/build_script.mjs (copy it to <modules>/NN_freespot.js), or paste it under the one import line of a script; it needs
// Instance from "cs_script/point_script". No import, no export: all modules share one scope.
//   const spots = makeFreeSpot();                                           // settings: the first lines of the function
//   spots.place(slot, pawn, point, { angles, others: allPointsOfHisSide });  // instead of pawn.Teleport: puts him there or beside it
//   const at = spots.freeSpot(slot, pawn, point);                           // or only asks: the place (now noted as his), null = no room
//   spots.note(slot, pos);                                                  // after a Teleport of your own, so that the next one sees him
//   (one makeFreeSpot a script: two do not see each other's players within a tick, nor does another script's)
//   spots.tickUnstick();                                                    // every tick, in the think: parts whoever is stuck anyway
//   with mp_solid_teammates 0:  makeFreeSpot({ solid: (a, b) => a.GetTeamNumber() !== b.GetTeamNumber() })      // or tickUnstick parts team-mates who may overlap
//
// A place is taken when his box (32 x 32 x 72) fits, there is ground at most DROP below, no wall lies between it and the point asked for, and
// nobody is there, players put down earlier in the same tick included. The point asked for is itself only checked for players: your points must
// be good ones. No pawn, or a point that is no place (NaN): null, and nothing is moved. It draws no random numbers. Vehicles, booths: say who is not in the way with `ignore`, who must not be moved with `fixed`.
// A roster of your own (`men`) saves the engine calls (about 4 a player, once in a tick that asks and every EVERY ticks for tickUnstick).
//
// How far checked: Simulated (create/test/freespot_test.mjs with solid_players.mjs: 64 players at 16 points in one tick); api.py --strict and
// tscheck.sh pass (tscheck.sh with the import line above it). The script it was taken from is Simulated only as well; the fault itself was seen in CS2, on another map.
// Player clips: TraceBox does not see them; TracePlayer without an end is the check for them (docs/reference/cs_script-notes.md "Moving things"; computed
// for one map, not seen in game). It only rules out more places; without it the box trace decides, without that lines.
// Not handled: two crouching with no standing room near them stay as they are (a place needs standing room).
// AI-generated code for skink52's cs2mapping. Licence: PolyForm Noncommercial 1.0.0 (see LICENSE).

/** @param {any} [cfg] */
function makeFreeSpot(cfg) {
  const C = Object.assign({
    GAP: 34,                                       // u between two players' middles, on x or y (a player is 32 wide)
    RINGS: [36, 72, 108, 144, 190, 240, 300],      // how far round a taken point others are tried
    TRIES: 40,                                     // at most this many places are traced for one player
    STEP: 24, DROP: 60,                            // the ground may lie this much higher / lower than the point
    EVERY: 32,                                     // ticks between two looks for stuck players; stuck twice in a row = moved
    /** @type {(pawn: any, slot: number) => boolean} */ ignore: () => false,      // not solid and never moved: in a vehicle, in a booth
    /** @type {(pawn: any, slot: number) => boolean} */ fixed: () => false,       // in the way, but never moved by tickUnstick: sits at a gun
    /** @type {(a: any, b: any) => boolean} */ solid: () => true,                 // are these two pawns solid to each other; for tickUnstick
    /** @type {(x: number, y: number, z: number) => boolean} */ allowed: () => true,      // false: outside the play area
    /** @type {null | (() => { slot: number, pawn: any, pos: any }[])} */ men: null,       // the living players now; null: asked of the engine
  }, cfg);
  const stats = { taken: 0, none: 0, freed: 0 }, jam = new Map(), BOX = { mins: { x: -16, y: -16, z: 0 }, maxs: { x: 16, y: 16, z: 72 } };
  /** @type {{ slot: number, pawn: any, pos: any }[]} */ let field = [];
  /** @type {{ x: number, y: number, z: number }[]} */ let full = [];      // points found without room in this tick: not searched again for everyone who asks
  const REACH = C.RINGS[C.RINGS.length - 1] + C.GAP, good = (p) => !!p && Number.isFinite(p.x) && Number.isFinite(p.y) && Number.isFinite(p.z);
  const near = (p, q) => Math.abs(p.x - q.x) < REACH && Math.abs(p.y - q.y) < REACH;
  let fieldAt = -1, ticks = 0;

  function ask() {
    const l = [];
    for (const c of Instance.GetAllPlayerControllers()) {
      try { if (!c.IsConnected()) continue; const pawn = c.GetPlayerPawn(); if (pawn && pawn.IsAlive()) l.push({ slot: c.GetPlayerSlot(), pawn, pos: pawn.GetAbsOrigin() }); } catch (e) {}
    }
    return l;
  }
  // who is where, once a tick; from then on whoever is put somewhere is noted here
  function now() {
    let l; const last = fieldAt;
    try { const t = Instance.GetGameTime(); if (t === fieldAt) return field; fieldAt = t; full = []; l = C.men ? C.men() : ask(); } catch (e) { if (fieldAt === last) return field; l = []; }      // (the engine refuses: he is still put down)
    field = l.filter((m) => good(m.pos) && !C.ignore(m.pawn, m.slot)).map((m) => ({ slot: m.slot, pawn: m.pawn, pos: m.pos }));
    return field;
  }
  function note(slot, pos, pawn) {
    if (!good(pos)) return;
    const l = now(), m = l.find((x) => x.slot === slot), q = { x: pos.x, y: pos.y, z: pos.z };
    if (m) { full = full.filter((f) => !near(m.pos, f) || near(q, f)); m.pos = q; if (pawn) m.pawn = pawn; } else l.push({ slot, pawn, pos: q });
  }
  const taken = (men, x, y, z) => men.some((m) => Math.abs(m.pos.x - x) < C.GAP && Math.abs(m.pos.y - y) < C.GAP && Math.abs(m.pos.z - z) < 74);

  // the height he would stand at with his box at (x, y), or null
  function standZ(pawn, from, x, y) {
    const V = (px, py, pz) => ({ x: px, y: py, z: pz });
    const clear = (h0, z1) => !Instance.TraceLine({ start: V(from.x, from.y, from.z + h0), end: V(x, y, z1), ignorePlayers: true }).didHit;
    let z, tr;
    try {      // from a step up, then from the floor itself: under a low roof there is no room for the step
      for (const up of [C.STEP, 2]) { tr = Instance.TraceBox({ start: V(x, y, from.z + up), end: V(x, y, from.z - C.DROP), mins: BOX.mins, maxs: BOX.maxs, ignorePlayers: true }); if (!tr.startedInSolid) break; }
      if (tr.startedInSolid || !tr.didHit) return null;
      z = tr.end.z + 1;
    } catch (e) {      // no box trace: a floor under him and a clear line at the head must do
      try { tr = Instance.TraceLine({ start: V(x, y, from.z + C.STEP), end: V(x, y, from.z - C.DROP), ignorePlayers: true }); if (tr.startedInSolid || !tr.didHit || !clear(66, tr.end.z + 66)) return null; z = tr.end.z + 1; } catch (e2) { return null; }
    }
    if (!C.allowed(x, y, z)) return null;
    try { if (!clear(40, z + 40)) return null; } catch (e) { return null; }
    try { if (pawn && Instance.TracePlayer({ start: V(x, y, z), player: pawn, isDucked: false }).startedInSolid) return null; } catch (e) {}
    return z;
  }
  /** `pos` when nobody is on it, else the nearest place round it; null: none within TRIES. What it returns is noted as his
   * @param {number} slot @param {any} pawn @param {any} pos */
  function freeSpot(slot, pawn, pos) {
    if (!good(pos)) return null;
    const men = now().filter((m) => m.slot !== slot && near(m.pos, pos));
    let to = taken(men, pos.x, pos.y, pos.z) ? null : { x: pos.x, y: pos.y, z: pos.z };
    if (!to) {
      stats.taken++;
      if (full.some((f) => f.x === pos.x && f.y === pos.y && f.z === pos.z)) { stats.none++; return null; }
      let tries = 0;
      for (const r of C.RINGS) {
        const n = Math.min(24, Math.floor(2 * Math.PI * r / 36));
        for (let k = 0; k < n && !to && tries < C.TRIES; k++) {
          const a = (k + slot % n) * 2 * Math.PI / n, x = pos.x + Math.cos(a) * r, y = pos.y + Math.sin(a) * r;
          if (taken(men, x, y, pos.z)) continue;
          tries++; const z = standZ(pawn, pos, x, y); if (z !== null && !taken(men, x, y, z)) to = { x, y, z };
        }
        if (to || tries >= C.TRIES) break;
      }
      if (!to) { stats.none++; full.push({ x: pos.x, y: pos.y, z: pos.z }); return null; }
    }
    note(slot, to, pawn); return to;
  }
  /** Teleports him to `pos` or beside it; no room there: to the first of `others` with room; else to `pos` all the same (tickUnstick looks again).
   * Where he is now; null: no pawn, or `pos` is no place and `others` have no room
   * @param {number} slot @param {any} pawn @param {any} pos @param {any} [o] angles, others: points (vectors) */
  function place(slot, pawn, pos, o) {
    try { if (!pawn || !pawn.IsValid()) return null; } catch (e) { return null; }
    let at = freeSpot(slot, pawn, pos);
    for (const q of (o && o.others) || []) { if (at) break; at = freeSpot(slot, pawn, q); }
    if (!at) { if (!good(pos)) return null; at = { x: pos.x, y: pos.y, z: pos.z }; note(slot, at, pawn); }
    const to = /** @type {any} */ ({ position: at, velocity: { x: 0, y: 0, z: 0 } }); if (o && o.angles) to.angles = o.angles;
    pawn.Teleport(to); return at;
  }
  const ducked = (m) => { try { return m.pawn.IsDucked(); } catch (e) { return false; } };
  function inside(a, b) {
    if (Math.abs(a.pos.x - b.pos.x) >= 31 || Math.abs(a.pos.y - b.pos.y) >= 31) return false;
    const low = a.pos.z < b.pos.z ? a : b, dz = Math.abs(a.pos.z - b.pos.z); return dz < 52 || (dz < 70 && !ducked(low));      // (72 tall, 54 ducked; higher: he stands on his head)
  }
  /** The net under it: two inside each other, whatever put them there, are parted after two looks (about a second) */
  function tickUnstick() {
    if (++ticks % C.EVERY) return;
    const l = now().slice(), was = new Map(jam); jam.clear();
    for (const m of l) {      // (the first of a pair moves; the second is then looked at where the first is now)
      if (C.fixed(m.pawn, m.slot) || !l.some((o) => o !== m && inside(m, o) && C.solid(m.pawn, o.pawn))) continue;
      if (!was.has(m.slot)) { jam.set(m.slot, 1); continue; }
      const from = m.pos, to = freeSpot(m.slot, m.pawn, from); if (!to) { jam.set(m.slot, 1); continue; }      // (no room: he stays, and is looked at again)
      try { m.pawn.Teleport({ position: { x: to.x, y: to.y, z: to.z + 1 }, velocity: { x: 0, y: 0, z: 0 } }); stats.freed++; } catch (e) {}
    }
  }
  return { freeSpot, place, note, tickUnstick, stats };
}
