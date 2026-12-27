// ------------------------------------------------------------------ 28_crate: the SUPPORT's ammo crate and the MEDIC's health box (docs/DESIGN.md 3.1)
// Playtest 7: "Support putting down ammo crates would be cool." A SUPPORT soldier on foot holds E (34_ability; or types
// !crate): a crate is put down in front of him. (Playtest 10, 24 Dec) the MEDIC's health box is the same thing with another content (c.kind "health",
// CONFIG.HEALTHBOX): one box alive a man whichever it is, the same cooldown, the same rule of the server's (its lines `crate` / `crategone` ask for both). One alive per soldier, CONFIG.CRATE.COOLDOWN (45) s between two (27_server.js
// crateRequest: the plugin's rule where it keeps the economy, else the script's). A teammate on foot who walks within RADIUS with less than full
// ammo gets his primary and pistol reserve filled; it is a deed of the crate's owner per teammate refilled (each
// teammate once per AGAIN s per crate; what the server pays for it is shown as a "+1 RESUPPLY" toast: 27_server srvState). A crate ends after LIFE s, after REFILLS refills, when its owner leaves
// the side or puts down a new one, and at a round's end.
// The prop: a pooled map prop mv_crate_<k> (CONFIG.CRATE.POOL; none in the map yet: docs/SCRIPT.md "Ammo crate") is moved into place;
// without one the crate is spawned (Entities.Spawn, experimental in cs_script, of CLASS with the side's MODEL, precached at activation);
// if that fails too the crate still works where it was put down, unseen (stats.crateNoProp; the toast says so).
const crates = [];                // { slot, team, kind: "ammo" | "health", pos, ent, pooled, k, until, left, seen: Map(slot -> time), at }
const boxNades = [];              // HE grenades in the air while a box is down: { e, slot, team, pos, until }
let crateSeq = 0, cratePrecached = false, crateTickAt = 0;

function crateCfg() { return CONFIG.CRATE; }
const HEALTHBOX = Object.assign({}, CONFIG.CRATE, CONFIG.HEALTHBOX);      // what a box is: the crate's numbers with its own on top
function boxCfg(c) { return c && c.kind === "health" ? HEALTHBOX : CONFIG.CRATE; }
function boxKind(p) { return p && (CONFIG.ABILITY.CLASS || {})[p.cls] === "health" ? "health" : "ammo"; }
function boxName(kind) { return kind === "health" ? "HEALTH BOX" : "AMMO CRATE"; }
// once per activation: the two crate models on the clients (Instance.Precache is experimental: its absence or a throw is harmless)
function cratePrecache() {
  const K = crateCfg();
  if (cratePrecached || !K.ON || !K.PRECACHE) return;
  cratePrecached = true;
  try { if (typeof Instance.Precache === "function") Instance.Precache({ resources: Object.values(K.MODEL || {}).filter((m) => typeof m === "string") }); } catch (e) { logErr("crate precache", e); }
}
function isSupport(p) { return !!p && p.role === "infantry" && !!classOf(p.cls).crate; }
// HOLD E / !crate: may he put one down here? The answer comes from crateRequest -> crateAnswer -> crateHooks.granted (crateDrop)
function crateKey(p, pawn) {
  const K = crateCfg();
  const kind = boxKind(p);
  if (!K.ON || (p.bot && !boxCfg({ kind }).BOTS)) return false;
  if (!isSupport(p)) { if (!p.bot) toast(p, "SUPPORT OR MEDIC ONLY", 2.5); return false; }
  let alive = false; try { alive = !!pawn && pawn.IsAlive(); } catch (e) {}
  if (!alive || !p.deployed || p.heli || p.mount >= 0 || p.board) { if (!p.bot) toast(p, "ON FOOT ONLY", 2.5); return false; }
  let spot = crateSpot(p, pawn, 0);
  for (let k = 1; p.bot && !spot && k < 4; k++) spot = crateSpot(p, pawn, 90 * k);      // (a bot does not turn round by itself)
  if (!spot) { stats.crateNoRoom = (stats.crateNoRoom || 0) + 1; if (!p.bot) toast(p, "NO ROOM", 2); return false; }
  p.crateSpot = spot; p.crateAskAt = TNOW; p.crateKind = kind;
  // one alive: with one down, the request asks to replace it; granted (the cooldown over), crateDrop ends the old one
  crateRequest(p, crates.some((c) => c.slot === p.slot));
  return true;
}
// in front of him on the ground: AHEAD u out along his eye yaw, pulled in short of a wall, put on the ground under it (not on a roof:
// the ground trace starts at his eye); refused on a step of more than STEP u or in the water
function crateSpot(p, pawn, turn) {
  const K = crateCfg();
  let o, eye; try { o = pawn.GetAbsOrigin(); eye = pawn.GetEyePosition(); } catch (e) { return null; }
  if (!finiteV(o)) return null;
  if (!finiteV(eye)) eye = v3(o.x, o.y, o.z + 64);
  const yaw = eyeOf(pawn).yaw + turn, f = v3(Math.cos(yaw * D2R), Math.sin(yaw * D2R), 0);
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
  const kind = p.crateKind === "health" ? "health" : "ammo", B = boxCfg({ kind });
  const c = { id: ++crateSeq, slot: p.slot, team: p.team, kind, pos: spot.pos, yaw: spot.yaw, ent: undefined, pooled: false, k: -1, at: TNOW, until: TNOW + B.LIFE, left: B.REFILLS, seen: new Map(), given: 0, hp: B.HP || 0, name: "", hitBy: -1, hitAt: -1 };
  crateProp(c);
  crates.push(c);
  stats.cratesDown = (stats.cratesDown || 0) + 1;
  if (!c.ent) stats.crateNoProp = (stats.crateNoProp || 0) + 1;
  if (kind === "health") stats.medBoxes = (stats.medBoxes || 0) + 1;
  if (!p.bot) toast(p, boxName(kind) + " DOWN", 2);
}
// a pooled prop first, else a spawned one, else none (the crate still works)
function crateProp(c) {
  const K = boxCfg(c), ang = { pitch: 0, yaw: c.yaw, roll: 0 };
  for (let k = 1; k <= (K.POOL_MAX | 0); k++) {
    if (crates.some((x) => x.pooled && x.kind === c.kind && x.k === k)) continue;
    const e = ent(K.POOL + k); if (!e) break;
    try { e.Teleport({ position: v3(c.pos.x, c.pos.y, c.pos.z + 2), angles: ang, velocity: v3(0, 0, 0) }); c.ent = e; c.pooled = true; c.k = k; c.name = K.POOL + k; stats.cratePooled = (stats.cratePooled || 0) + 1; return; } catch (err) {}
  }
  if (!K.SPAWN) return;
  cratePrecache();
  // the health box has one model for both sides; a map built before it has none: CS2's medi-shot, which lies at every aid station, stands in
  const model = c.kind === "health" ? (ent(HEALTHBOX.HOLDER) ? HEALTHBOX.MODEL : HEALTHBOX.FALLBACK) : (K.MODEL || {})[c.team];
  if (!model) return;
  try {
    const kv = Object.assign({ classname: K.CLASS, origin: v3(c.pos.x, c.pos.y, c.pos.z + 2), angles: ang, model, targetname: "mv_crate_s" + c.id }, K.KEYVALUES || {});
    const out = Entities.Spawn([kv]);
    const e = Array.isArray(out) ? live(out[0]) : undefined;
    if (e) { c.ent = e; c.name = kv.targetname; stats.crateSpawned = (stats.crateSpawned || 0) + 1; }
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
    if (p.team === c.team && !p.bot && (why === "used" || why === "time")) toast(p, boxName(c.kind) + (why === "used" ? " EMPTY" : " GONE"), 2);
  }
}
// every crate's owner gone from the side, every crate (round end: clearWorld; a script reload starts with none)
function crateDropAll(slot) {
  if (slot === undefined) boxNades.length = 0;
  for (const c of crates.slice()) if (slot === undefined || c.slot === slot) crateEnd(c, slot === undefined ? "round" : "owner"); }
// full ammo: the kit's primary and the pistol, reserve to the weapon's own maximum (its vdata). Returns true when any weapon was short.
// (overhaul 6 final fix) the units are not known: this addon's weapons.vdata sets m_bReserveAmmoAsClips on the magazine weapons
// (AK-47 4, AWP 2, glock 5) and the Nova counts rounds (25), and nobody has seen what GetMaxReserveAmmo / GetReserveAmmo return in CS2.
// Both are read and written in the API's own unit, and "short" is MIN_ROUNDS of that unit OR MIN_FRAC of the maximum, so the rule
// pays in rounds (90: 10 short) and in magazines (4: one short) alike. p.refillPrim = the primary's shortfall as a fraction (0..1).
function ammoShort(K, miss, maxR) { return miss >= K.MIN_ROUNDS || (maxR > 0 && miss / maxR >= (K.MIN_FRAC || 1)); }
function refillAmmo(p, pawn) {
  const team = p.team, names = [], K = crateCfg();
  const KIT = CONFIG.KITS[p.role === "air" ? "pilot" : p.kit];
  if (KIT && KIT.weapon && KIT.weapon[team] && p.kit !== "at") names.push(KIT.weapon[team]);
  names.push(pistolOf(p, team));
  let short = false; p.refillPrim = 0; p.refillPrimShort = false;
  for (const n of names) {
    let w; try { w = findGun(pawn, n); } catch (e) {}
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
// a health box: HEAL points for a man short of MIN_MISSING or more. True when he got some
function healAt(B, r, pawn) {
  let hp = 0, max = 100; try { hp = pawn.GetHealth(); max = pawn.GetMaxHealth() || 100; } catch (e) {}
  if (!(hp > 0) || max - hp < B.MIN_MISSING) return false;
  const to = Math.round(Math.min(max, hp + B.HEAL));
  try { pawn.SetHealth(to); } catch (e) { return false; }
  stats.healed = (stats.healed || 0) + (to - hp); r.p.healGot = to - hp;
  return true;
}
// ---- (playtest 11) the enemy destroys a box: CONFIG.BOX_HIT, CRATE.HP / BOOM, HEALTHBOX.HP (09_cfg_ability.js). Nothing here runs without a box on the ground
function crateOfEntity(e) {
  if (!crates.length || !e) return undefined;
  let nm = ""; try { nm = e.GetEntityName(); } catch (err) { return undefined; }
  return crates.find((c) => c.ent === e || (nm && c.name === nm));
}
// dmg to box c by a man (slot, team; slot -1: nobody) with src (the script's own source, "" = a CS2 weapon). His own side can't harm it; the man
// who put an ammunition crate down can (25 Dec, skink52: "only the person that placed it"): a trap he sets off himself
function crateMine(c, slot) { return c.kind === "ammo" && slot >= 0 && slot === c.slot && CONFIG.BOX_HIT.OWNER; }
function crateHurt(c, dmg, slot, team, src, as) {
  if (!CONFIG.BOX_HIT.ON || !(c.hp > 0) || !(dmg > 0) || (team === c.team && !crateMine(c, slot)) || (team !== T && team !== CT)) return;
  c.hp -= dmg;
  if (c.hp > 0) return;
  const B = boxCfg(c), p = players.get(c.slot), q = slot >= 0 ? players.get(slot) : undefined, ent0 = c.ent, name = boxName(c.kind);
  const boom = B.BOOM && !inOwnBase(c.team, c.pos) && !inOwnSanct(c.team, c.pos);
  stats.cratesShot = (stats.cratesShot || 0) + 1;
  crateEnd(c, "destroyed");
  if (p && !p.bot && p.team === c.team && p !== q) toast(p, "YOUR " + name + " IS DESTROYED", 2.5);
  if (q && !q.bot && q.team === team) toast(q, name + " DESTROYED", 2);
  if (boom) crateBoom(B.BOOM, c.pos, ent0, slot, team, src, as);
  else { puff(v3(c.pos.x, c.pos.y, c.pos.z + 12)); if (cfxOn()) try { cfxSay("snd_debris", c.pos, 2.2); } catch (e) {} }
}
// a bullet of CS2's own: the weapon's damage at that distance. One round reports going in and coming out: a man's second hit in a tick is the same round
function crateBullet(c, weapon, at) {
  let pw, slot = -1; try { pw = toPawn(weapon.GetOwner()); slot = slotOfPawn(pw); } catch (e) {}
  const p = slot >= 0 ? players.get(slot) : undefined;
  if (!p || (p.team === c.team && !crateMine(c, slot)) || p.heli || p.mount >= 0 || p.board || (c.hitBy === slot && c.hitAt === TNOW)) return;      // (a seated man's gun is for show)
  c.hitBy = slot; c.hitAt = TNOW;
  let dmg = 0;
  try { const D = weapon.GetData(), o = pw.GetEyePosition(), m = D.GetRangeModifier(); dmg = D.GetDamage(); if (m > 0 && m < 1 && finiteV(o) && finiteV(at)) dmg *= Math.pow(m, dist3(o, at) / 500); } catch (e) {}
  crateHurt(c, dmg > 0 ? dmg : CONFIG.BOX_HIT.BULLET, slot, p.team, "");
}
// a burst of the script's own (40_arty blast: shell, rocket, missile, crash), with the fall-off men get
function crateBlast(o) {
  for (const c of crates.slice()) { const d = dist3(v3(c.pos.x, c.pos.y, c.pos.z + 14), o.pos); if (d < o.radius) crateHurt(c, o.damage * Math.pow(1 - d / o.radius, 1.2), o.slot, o.team, o.src || "arty", o.as); }
}
function crateNade(e) {
  let slot = -1, pos; try { if (e.GetClassName() !== "hegrenade_projectile") return; slot = slotOfPawn(e.GetThrower()); pos = e.GetAbsOrigin(); } catch (err) { return; }
  const p = slot >= 0 ? players.get(slot) : undefined;
  if (p && finiteV(pos)) boxNades.push({ e, slot, team: p.team, pos, until: TNOW + 8 });
}
// every tick while one is in the air: where it is; gone = it went off there
function tickBoxNades() {
  const H = CONFIG.BOX_HIT.HE;
  for (let i = boxNades.length - 1; i >= 0; i--) {
    const n = boxNades[i];
    if (live(n.e)) { try { const o = n.e.GetAbsOrigin(); if (finiteV(o)) n.pos = o; } catch (e) {} if (TNOW > n.until) boxNades.splice(i, 1); continue; }
    boxNades.splice(i, 1);
    for (const c of crates.slice()) { const d = dist3(v3(c.pos.x, c.pos.y, c.pos.z + 14), n.pos); if (d < H.RADIUS) crateHurt(c, H.DAMAGE * Math.exp(-4.5 * d * d / (H.RADIUS * H.RADIUS)), n.slot, n.team, ""); }
  }
}
// the ammunition crate goes up. src: what set it off, when that was the script's (a shell's kill stays a shell's: it feeds no killstreak), else "crate"
function crateBoom(X, pos, ent0, slot, team, src, as) {
  const at = v3(pos.x, pos.y, pos.z + 16), S = src && src !== "mount" ? src : "crate";
  if (!cfxBurst({ pos: at, src: "crate" })) effects(at, false);
  stats.crateBooms = (stats.crateBooms || 0) + 1;
  const by = creditOf(slot, team), ign = ent0 ? hitIgnore.concat([ent0]) : hitIgnore;
  for (const r of roster) {
    if (!r.alive || r.seated || !r.p.deployed || (r.team === team && r.slot !== slot) || TNOW - (r.p.boomAt === undefined ? -99 : r.p.boomAt) < X.AGAIN) continue;
    const chest = v3(r.pos.x, r.pos.y, r.pos.z + 40), d = dist3(chest, at);
    if (d >= X.RADIUS) continue;
    let tr; try { tr = Instance.TraceLine({ start: v3(at.x, at.y, at.z + 14), end: chest, ignoreEntity: ign, ignorePlayers: true }); } catch (e) {}
    if (tr && tr.didHit && tr.fraction < 0.98) continue;
    r.p.boomAt = TNOW; stats.crateBoomHits = (stats.crateBoomHits || 0) + 1;
    hurt(r.pawn, X.DAMAGE * (d <= X.NEAR ? 1 : (X.RADIUS - d) / (X.RADIUS - X.NEAR)), by, CSDamageTypes.BLAST, S, as, CSDamageFlags.IGNORE_ARMOR);
  }
}
// every EVERY s: teammates on foot at a crate are refilled; the crate's owner earns a point per teammate who needed it
function tickCrates() {
  const K = crateCfg();
  if (boxNades.length) tickBoxNades();
  if (!crates.length || !K.ON) return;
  if (TNOW < crateTickAt) return;
  crateTickAt = TNOW + K.EVERY;
  for (const c of crates.slice()) {
    if (TNOW >= c.until) { crateEnd(c, "time"); continue; }
    const owner = players.get(c.slot);
    if (!owner || owner.team !== c.team) { crateEnd(c, "owner"); continue; }
    // a physics crate may have been knocked about: it is where its prop is
    if (c.ent && !c.pooled) { const e = live(c.ent); if (!e) { crateEnd(c, "broken"); continue; } try { const o = e.GetAbsOrigin(); if (finiteV(o)) c.pos = o; } catch (err) {} }
    const B = boxCfg(c), med = c.kind === "health";
    for (const r of roster) {
      if (!r.alive || r.team !== c.team || r.seated || !r.p.deployed || r.p.heli || r.p.mount >= 0) continue;
      if (dist2(r.pos, c.pos) > B.RADIUS || Math.abs(r.pos.z - c.pos.z) > B.Z) continue;
      const last = c.seen.get(r.slot);
      if (last !== undefined && TNOW - last < B.AGAIN) continue;
      const pawn = pawnOf(r.slot); if (!pawn) continue;
      if (!(med ? healAt(B, r, pawn) : refillAmmo(r.p, pawn))) continue;                  // full already (or nearly): no point, not counted
      c.seen.set(r.slot, TNOW); c.left--; c.given++;
      if (med) stats.medHeals = (stats.medHeals || 0) + 1; else stats.crateRefills = (stats.crateRefills || 0) + 1;
      if (med && r.slot !== c.slot) {
        // the deed `heal`: the resupply's own limits (a teammate once per AGAIN s whatever box it was, PAY_ROUND a round)
        const seen = owner.healSeen instanceof Map ? owner.healSeen : (owner.healSeen = new Map()), lp = seen.get(r.slot);
        if ((lp === undefined || TNOW - lp >= B.AGAIN) && (owner.healPaid | 0) < (B.PAY_ROUND || 99)) { reqEarn(owner, "heal"); srvEvent(owner, "heal"); seen.set(r.slot, TNOW); owner.healPaid = (owner.healPaid | 0) + 1; owner.merit++; }
      } else if (r.slot !== c.slot) {
        stats.crateResupplies = (stats.crateResupplies || 0) + 1;
        // (S5 balance pass) a deed only for a teammate whose primary was short of MIN_ROUNDS (not for a few pistol rounds),
        // at most once per AGAIN s per teammate whatever crate it was (the memory is the owner's, so a crate put down again does not
        // reset it), and at most PAY_ROUND of them a round: a squad firing off ten rounds and stepping back in farmed about 6 a minute
        const seen = owner.rsSeen instanceof Map ? owner.rsSeen : (owner.rsSeen = new Map()), lp = seen.get(r.slot);
        const pay = !!r.p.refillPrimShort && (lp === undefined || TNOW - lp >= K.AGAIN) && (owner.rsPaid | 0) < (K.PAY_ROUND || 99);
        if (pay) { reqEarn(owner, "resupply"); srvEvent(owner, "resupply"); seen.set(r.slot, TNOW); owner.rsPaid = (owner.rsPaid | 0) + 1; } else stats.crateUnpaid = (stats.crateUnpaid || 0) + 1;
      }
      if (!r.p.bot) toast(r.p, med ? "+" + r.p.healGot + " HEALTH" : "AMMO", 1.2);
      if (c.left <= 0) { crateEnd(c, "used"); break; }
    }
  }
}
crateHooks.granted = crateDrop;
