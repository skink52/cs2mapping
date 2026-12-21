// ------------------------------------------------------------------ 28_crate: the SUPPORT class's ammo crate (overhaul 6, S3; docs/DESIGN.md 3.1)
// Playtest 7: "Support putting down ammo crates would be cool." A SUPPORT soldier on foot presses F away from an arms rack (or types
// !crate): a crate is put down in front of him. One alive per soldier, CONFIG.CRATE.COOLDOWN (45) s between two (27_server.js
// crateRequest: the plugin's rule in server mode, else the script's). A teammate on foot who walks within RADIUS with less than full
// ammo gets his primary and pistol reserve filled; the crate's owner earns CONFIG.REQ.RESUPPLY ("+1") per teammate refilled (each
// teammate once per AGAIN s per crate), shown as a "+1" toast. A crate ends after LIFE s, after REFILLS refills, when its owner leaves
// the side or puts down a new one, and at a round's end.
// The prop: a pooled map prop mv_crate_<k> (CONFIG.CRATE.POOL; none in the map yet: docs/SCRIPT.md "Ammo crate") is moved into place;
// without one the crate is spawned (Entities.Spawn, experimental in cs_script, of CLASS with the side's MODEL, precached at activation);
// if that fails too the crate still works where it was put down, unseen (stats.crateNoProp; the toast says so).
const crates = [];                // { slot, team, pos, ent, pooled, k, until, left, seen: Map(slot -> time), at }
let crateSeq = 0, cratePrecached = false, crateTickAt = 0;

function crateCfg() { return CONFIG.CRATE; }
// once per activation: the two crate models on the clients (Instance.Precache is experimental: its absence or a throw is harmless)
function cratePrecache() {
  const K = crateCfg();
  if (cratePrecached || !K.ON || !K.PRECACHE) return;
  cratePrecached = true;
  try { if (typeof Instance.Precache === "function") Instance.Precache({ resources: Object.values(K.MODEL || {}).filter((m) => typeof m === "string") }); } catch (e) { logErr("crate precache", e); }
}
function isSupport(p) { return !!p && p.role === "infantry" && !!classOf(p.cls).crate; }
// F / !crate: may he put one down here? The answer comes from crateRequest -> crateAnswer -> crateHooks.granted (crateDrop)
function crateKey(p, pawn) {
  const K = crateCfg();
  if (!K.ON || (p.bot && !K.BOTS)) return false;
  if (!isSupport(p)) { if (!p.bot) toast(p, "AMMO CRATES: SUPPORT ONLY", 2.5); return false; }
  let alive = false; try { alive = !!pawn && pawn.IsAlive(); } catch (e) {}
  if (!alive || !p.deployed || p.heli || p.mount >= 0 || p.board) { if (!p.bot) toast(p, "ON FOOT: F FOR A CRATE", 2.5); return false; }
  const spot = crateSpot(p, pawn);
  if (!spot) { stats.crateNoRoom = (stats.crateNoRoom || 0) + 1; if (!p.bot) toast(p, "NO ROOM FOR A CRATE", 2); return false; }
  p.crateSpot = spot; p.crateAskAt = TNOW;
  // one alive: with one down, the request asks to replace it; granted (the cooldown over), crateDrop ends the old one
  crateRequest(p, crates.some((c) => c.slot === p.slot));
  return true;
}
// in front of him on the ground: AHEAD u out along his eye yaw, pulled in short of a wall, put on the ground under it (not on a roof:
// the ground trace starts at his eye); refused on a step of more than STEP u or in the water
function crateSpot(p, pawn) {
  const K = crateCfg();
  let o, eye; try { o = pawn.GetAbsOrigin(); eye = pawn.GetEyePosition(); } catch (e) { return null; }
  if (!finiteV(o)) return null;
  if (!finiteV(eye)) eye = v3(o.x, o.y, o.z + 64);
  const yaw = eyeOf(pawn).yaw, f = v3(Math.cos(yaw * D2R), Math.sin(yaw * D2R), 0);
  let d = K.AHEAD;
  try {
    const from = v3(o.x, o.y, o.z + 36), tr = Instance.TraceLine({ start: from, end: vadd(from, f, K.AHEAD + 20), ignoreEntity: pawn, ignorePlayers: true });
    if (tr && tr.didHit) d = Math.max(0, tr.fraction * (K.AHEAD + 20) - 20);
  } catch (e) {}
  if (d < K.AHEAD * 0.4) return null;
  const x = o.x + f.x * d, y = o.y + f.y * d, z = groundZ(x, y, eye.z + 8);
  if (!Number.isFinite(z) || Math.abs(z - o.z) > K.STEP || z < WATER_Z + 2) return null;
  return { pos: v3(x, y, z), yaw: wrap180(yaw + 90) };
}
// the request was granted (crateHooks.granted): the crate goes down where he asked
function crateDrop(p) {
  const K = crateCfg(), spot = p.crateSpot;
  p.crateSpot = null;
  if (!spot || TNOW - (p.crateAskAt || -99) > (CONFIG.SERVER.ANSWER_WAIT || 3) + 1 || (p.team !== T && p.team !== CT)) {
    // (S3 review R5) too late or off the side: no new crate. A replace grant had already counted his old crate out and the new one in,
    // so the count of one stands for the old crate, which stays down (its own crateEnd sends the crategone); with no old crate the
    // granted one is counted out here. The local rule's cooldown is given back (no crate was placed); the plugin keeps its own.
    stats.crateLate = (stats.crateLate || 0) + 1;
    const cl = crateLocal.get(p.slot); if (cl && !srvHuman(p)) cl.at = -1e9;
    if (!crates.some((x) => x.slot === p.slot)) crateGone(p);
    return;
  }
  // (one alive) the old crate gives way to this one: the rule already counted it out (crateRequest replace), so no crategone
  for (const o of crates.filter((x) => x.slot === p.slot)) crateEnd(o, "replaced");
  const c = { id: ++crateSeq, slot: p.slot, team: p.team, pos: spot.pos, yaw: spot.yaw, ent: undefined, pooled: false, k: -1, at: TNOW, until: TNOW + K.LIFE, left: K.REFILLS, seen: new Map(), given: 0 };
  crateProp(c);
  crates.push(c);
  stats.cratesDown = (stats.cratesDown || 0) + 1;
  if (!c.ent) stats.crateNoProp = (stats.crateNoProp || 0) + 1;
  if (!p.bot) toast(p, c.ent ? "AMMO CRATE DOWN" : "AMMO CRATE DOWN (NO PROP)", 2);
}
// a pooled prop first, else a spawned one, else none (the crate still works)
function crateProp(c) {
  const K = crateCfg(), ang = { pitch: 0, yaw: c.yaw, roll: 0 };
  for (let k = 1; k <= (K.POOL_MAX | 0); k++) {
    if (crates.some((x) => x.pooled && x.k === k)) continue;
    const e = ent(K.POOL + k); if (!e) break;
    try { e.Teleport({ position: v3(c.pos.x, c.pos.y, c.pos.z + 2), angles: ang, velocity: v3(0, 0, 0) }); c.ent = e; c.pooled = true; c.k = k; stats.cratePooled = (stats.cratePooled || 0) + 1; return; } catch (err) {}
  }
  if (!K.SPAWN) return;
  cratePrecache();
  const model = (K.MODEL || {})[c.team];
  if (!model) return;
  try {
    const kv = Object.assign({ classname: K.CLASS, origin: v3(c.pos.x, c.pos.y, c.pos.z + 2), angles: ang, model, targetname: "mv_crate_s" + c.id }, K.KEYVALUES || {});
    const out = Entities.Spawn([kv]);
    const e = Array.isArray(out) ? live(out[0]) : undefined;
    if (e) { c.ent = e; stats.crateSpawned = (stats.crateSpawned || 0) + 1; }
  } catch (err) { stats.crateSpawnFail = (stats.crateSpawnFail || 0) + 1; if (stats.crateSpawnFail <= 3) logErr("crate spawn", err); }
}
function crateEnd(c, why) {
  const i = crates.indexOf(c); if (i < 0) return;
  crates.splice(i, 1);
  if (c.ent) {
    if (c.pooled) parkEnt(c.ent, 60 + c.k);
    else { try { if (live(c.ent)) c.ent.Remove(); } catch (e) {} }
    c.ent = undefined;
  }
  stats.crateEnds = stats.crateEnds || {}; stats.crateEnds[why] = (stats.crateEnds[why] || 0) + 1;
  const p = players.get(c.slot);
  // (S3 review R5) counted out whatever side he is on now (an owner who changed sides kept a count of one otherwise); the toast only on his side
  if (p) {
    if (why !== "replaced") crateGone(p);
    if (p.team === c.team && !p.bot && (why === "used" || why === "time")) toast(p, why === "used" ? "AMMO CRATE EMPTY" : "AMMO CRATE GONE", 2);
  }
}
// every crate's owner gone from the side, every crate (round end: clearWorld; a script reload starts with none)
function crateDropAll(slot) { for (const c of crates.slice()) if (slot === undefined || c.slot === slot) crateEnd(c, slot === undefined ? "round" : "owner"); }
// full ammo: the kit's primary and the pistol, reserve to the weapon's own maximum (its vdata). Returns true when any weapon was short.
// (overhaul 6 final fix) the units are not known: this addon's weapons.vdata sets m_bReserveAmmoAsClips on the magazine weapons
// (AK-47 4, AWP 2, glock 5) and the Nova counts rounds (25), and nobody has seen what GetMaxReserveAmmo / GetReserveAmmo return in CS2.
// Both are read and written in the API's own unit, and "short" is MIN_ROUNDS of that unit OR MIN_FRAC of the maximum, so the rule
// pays in rounds (90: 10 short) and in magazines (4: one short) alike. p.refillPrim = the primary's shortfall as a fraction (0..1).
function ammoShort(K, miss, maxR) { return miss >= K.MIN_ROUNDS || (maxR > 0 && miss / maxR >= (K.MIN_FRAC || 1)); }
function refillAmmo(p, pawn) {
  const team = p.team, names = [], K = crateCfg();
  const KIT = CONFIG.KITS[p.kit];
  if (KIT && !KIT.noPrimary && KIT.weapon && KIT.weapon[team] && p.kit !== "at") names.push(KIT.weapon[team]);
  names.push(pistolOf(p, team));
  let short = false; p.refillPrim = 0; p.refillPrimShort = false;
  for (const n of names) {
    let w; try { w = pawn.FindWeapon(n); } catch (e) {}
    if (!w) continue;
    try {
      const D = w.GetData(), maxR = D ? D.GetMaxReserveAmmo() : 0;
      const r = w.GetReserveAmmo();
      if (Number.isFinite(maxR) && maxR > 0 && Number.isFinite(r) && r < maxR) {
        w.SetReserveAmmo(maxR | 0);
        const s = ammoShort(K, maxR - r, maxR); if (s) short = true;
        if (n === names[0] && names.length > 1) { p.refillPrim = (maxR - r) / maxR; p.refillPrimShort = s; }
      }
    } catch (e) {}
  }
  return short;
}
// every EVERY s: teammates on foot at a crate are refilled; the crate's owner earns a point per teammate who needed it
function tickCrates() {
  const K = crateCfg();
  if (!crates.length || !K.ON) return;
  if (TNOW < crateTickAt) return;
  crateTickAt = TNOW + K.EVERY;
  for (const c of crates.slice()) {
    if (TNOW >= c.until) { crateEnd(c, "time"); continue; }
    const owner = players.get(c.slot);
    if (!owner || owner.team !== c.team) { crateEnd(c, "owner"); continue; }
    // a physics crate may have been knocked about: it is where its prop is
    if (c.ent && !c.pooled) { const e = live(c.ent); if (!e) { crateEnd(c, "broken"); continue; } try { const o = e.GetAbsOrigin(); if (finiteV(o)) c.pos = o; } catch (err) {} }
    for (const r of roster) {
      if (!r.alive || r.team !== c.team || r.seated || !r.p.deployed || r.p.heli || r.p.mount >= 0) continue;
      if (dist2(r.pos, c.pos) > K.RADIUS || Math.abs(r.pos.z - c.pos.z) > K.Z) continue;
      const last = c.seen.get(r.slot);
      if (last !== undefined && TNOW - last < K.AGAIN) continue;
      const pawn = pawnOf(r.slot); if (!pawn) continue;
      if (!refillAmmo(r.p, pawn)) continue;                  // full already (or nearly): no point, not counted
      c.seen.set(r.slot, TNOW); c.left--; c.given++;
      stats.crateRefills = (stats.crateRefills || 0) + 1;
      if (r.slot !== c.slot) {
        stats.crateResupplies = (stats.crateResupplies || 0) + 1;
        // (S5 balance pass) the point is paid only for a teammate whose primary was short of MIN_ROUNDS (not for a few pistol rounds),
        // at most once per AGAIN s per teammate whatever crate it was (the memory is the owner's, so a crate put down again does not
        // reset it), and at most PAY_ROUND points a round: a squad firing off ten rounds and stepping back in farmed about 6 a minute
        const seen = owner.rsSeen instanceof Map ? owner.rsSeen : (owner.rsSeen = new Map()), lp = seen.get(r.slot);
        const pay = !!r.p.refillPrimShort && (lp === undefined || TNOW - lp >= K.AGAIN) && (owner.rsPaid | 0) < (K.PAY_ROUND || 99);
        const n = pay ? reqResupply(owner, 1) : 0;
        if (pay) { seen.set(r.slot, TNOW); owner.rsPaid = (owner.rsPaid | 0) + 1; } else stats.crateUnpaid = (stats.crateUnpaid || 0) + 1;
        if (!owner.bot && n > 0) toast(owner, "+" + n + " RESUPPLY", 1.5);      // (less HUD: no toast for an unpaid refill)
      }
      if (!r.p.bot) toast(r.p, "AMMO", 1.2);
      if (c.left <= 0) { crateEnd(c, "used"); break; }
    }
  }
}
crateHooks.granted = crateDrop;
