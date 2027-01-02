// ------------------------------------------------------------------ 45_launcher: hand-held AT and AA tubes: racks, carrying, trigger, putting away, bots (plan section 5.7, g2)
// A tube is a stock weapon class with our model (CONFIG.LAUNCHER.WEAPON). It takes the place of the main gun, which is kept here (class, clip,
// reserve) and given back once: 0.9 s after the last round, when the tube is put away, or on the way into a seat. The rocket is ours (43_proj).
// p.held = { kind: "at" | "aa", cls: "rack" | "class", make: "w" | "e", rounds, weapon, stored: { c, clip, res } | null, at, loadAt, backAt, .. }
/** @typedef {{ id: string, pos: V, kind: string, side: string, flag: string, tubes: number, nextAt: number, home: any[], yaw: number, look: string }} Rack */
/** @type {Rack[]} */
const laRacks = [];
/** @type {any[]} */
const laPicks = [];                              // tubes lying about: { n, id, pos, kind, cls, make, rounds, until }
/** @type {any[]} */
const laDue = [];                                // main guns on their way back: { p, pawn, gun: { c, clip, res }, at, till, given }
/** @type {{ [weapon: string]: string }} */
const laClass = {};                              // weapon class -> "at" | "aa"
for (const k of ["at", "aa"]) for (const c of Object.values(CONFIG.LAUNCHER.WEAPON[k])) laClass[c] = k;
/** @type {string[]} */
let laMains = [];                                // every main gun a kit of either side can hold
// our models by kind and make (atw, ate, aaw, aae): { rack, ground, round, slots: places on the rack [x, y, z, pitch, yaw, roll] }. Without them every tube looks like the map's stand-in
const laLook = (kind, make) => (LAYOUT.models && LAYOUT.models.tubes && LAYOUT.models.tubes[kind + make]) || null;
const laT = CONFIG.LAB.LAUNCHER;
const laFixed = () => laT.HANDS === "fixed";
function laHeld(p) { return p.held ? p.held.kind : ""; }
function laFind(pawn, c) { try { return findGun(pawn, c); } catch (e) { return undefined; } }
function laStrip(pawn, c) { const w = laFind(pawn, c); if (w) { try { pawn.DestroyWeapon(w); } catch (e) {} } return !!w; }
function laInHand(pawn) { try { return classNameOf(pawn.GetActiveWeapon()); } catch (e) { return ""; } }
function laMainOf(pawn) { for (const c of laMains) { const w = laFind(pawn, c); if (w) return w; } return undefined; }
// Loaded or fired is seen on the tube itself. With our weapons.vdata its material reads the clip (models/aa/handheld.py): the holder's own game takes the round away in the very picture of the shot, for him and for
// everybody else, and the stock gun makes no sound, no flash, no tracer. A server that does not take our file gives a real UMP: `bare`. Then the clip stays at 0, the key alone fires, and he gets the fixed model
// loaded or empty with the weapon: CS2 shows a model to the hand only when it is set in the tick in which the weapon is given
function laBare(w, kind) { try { return w.GetData().GetMaxClipAmmo() !== (kind === "aa" ? CONFIG.LAUNCHER.FIRED : 1); } catch (e) { return false; } }
function laHand(h, state) { const K = laLook(h.kind, h.make), m = K && K.rack && /^(.*\/)([a-z_]+)_[a-z]+\.vmdl$/.exec(K.rack); return m ? m[1] + m[2] + "_hand_" + state + ".vmdl" : ""; }
// only on such a server: the weapon once more, with the other model
function laSwap(p, pawn, state) {
  const h = p.held, m = laHand(h, state); if (!m) { laClip(p, pawn, 0); return; }
  const was = ownLook[h.weapon]; ownLook[h.weapon] = { [T]: m, [CT]: m }; laStrip(pawn, h.weapon); give(pawn, h.weapon, true);      // give() puts that model on in the same tick
  if (was) ownLook[h.weapon] = was; else delete ownLook[h.weapon];
  const w = laFind(pawn, h.weapon); if (w) { laClip(p, pawn, 0); try { pawn.SwitchToWeapon(w); } catch (e) {} }
}
// rounds the stock gun may show: 1 = its own shot starts ours, 0 = it only clicks. Written when it changes
function laClip(p, pawn, n) {
  const w = laFind(pawn, p.held.weapon); if (!w) return false;
  try { w.SetClipAmmo(laT.TRIGGER === "poll" || p.held.bare ? 0 : n); w.SetReserveAmmo(0); } catch (e) {}
  return true;
}

// ------------------------------------------------------------------ the main gun: put away, given back once
function laStore(pawn) {
  const w = laMainOf(pawn); if (!w) return null;
  let g = null; try { g = { c: classNameOf(w), clip: w.GetClipAmmo() | 0, res: w.GetReserveAmmo() | 0 }; pawn.DestroyWeapon(w); } catch (e) { logErr("store gun", e); }
  return g;
}
// wait = s until it is given. Looked at again until it is really there: a gun that did not arrive is given again, one he threw away is not
function laReturn(p, pawn, gun, wait) {
  if (!gun) return;
  const d = { p, pawn, gun, at: TNOW + wait, till: TNOW + wait + 2, given: false }; laDue.push(d);
  if (!(wait > 0)) laGiveBack(d);
}
// true = settled
function laGiveBack(d) {
  const { p, pawn, gun } = d; if (!isAlive(pawn)) return true;
  if (p.seat) {                                  // he climbed into a seat meanwhile: it lies with the other weapons put away there
    if (p.stowed && !p.stowed.some((k) => laMains.includes(k.c))) p.stowed.unshift({ c: gun.c, clip: gun.clip, res: gun.res });
    return true;
  }
  const have = laMainOf(pawn);
  if (have) {
    if (d.given && !d.set) laAmmo(have, gun);
    return true;                                 // his own, or another one he took from the ground: never two
  }
  if (p.held) return true;
  const hand = laInHand(pawn); give(pawn, gun.c, !hand || laClass[hand] !== undefined || hand.startsWith("weapon_knife")); d.given = true; bump("gunsBack");
  const w = laFind(pawn, gun.c); if (w) { laAmmo(w, gun); d.set = true; }
  d.at = TNOW + 0.25;
  return false;
}
function laAmmo(w, gun) { try { w.SetClipAmmo(gun.clip); w.SetReserveAmmo(gun.res); } catch (e) {} }
function laDueOf(p) { const i = laDue.findIndex((d) => d.p === p); return i < 0 ? null : laDue.splice(i, 1)[0]; }

// ------------------------------------------------------------------ taking a tube, putting it away
function laGive(p, pawn, kind, cls, rounds, make) {
  if (p.held || p.seat || !p.deployed || !(rounds > 0) || !CONFIG.LAUNCHER.WEAPON[kind] || !isAlive(pawn)) return false;
  const m = make === "w" || make === "e" ? make : sideOf(p.team), weapon = CONFIG.LAUNCHER.WEAPON[kind][m], due = laDueOf(p);
  toEnd(p, pawn);
  let stored = due && !laMainOf(pawn) ? due.gun : null;
  if (laT.SLOT !== "add") stored = laStore(pawn) || stored;
  for (const c of Object.keys(laClass)) laStrip(pawn, c);
  holdStop(p);
  p.held = { kind, cls, make: m, rounds, weapon, stored, at: TNOW, loadAt: 0, backAt: 0, trigAt: -9, upAt: -9, seen: false, bare: false, fixed: null };
  give(pawn, weapon, true); laReady(p, pawn);
  bump("tubes_" + kind);
  if (!p.bot && cls === "rack") hintOnce(p, "one", "ONE SHOT");
  return true;
}
// the weapon is in his inventory: rounds set, in his hands
function laReady(p, pawn) {
  const h = p.held, w = laFind(pawn, h.weapon); if (!w) return;
  h.seen = true; h.bare = laBare(w, h.kind); if (h.bare) { bump("tubesBare"); logOnce("bare", "our weapons.vdata does not rule here: the tubes fire by the key alone"); laSwap(p, pawn, "loaded"); return; }
  laClip(p, pawn, h.kind === "aa" ? 0 : 1); try { pawn.SwitchToWeapon(w); } catch (e) {}
}
// why: "key" (he dropped it), "seat", "lost" (a plugin or a swap took it), "death", or what a leave() says. The gun comes back at once on the way to
// a seat (the seat puts it away with the rest), a moment later after a drop (CS2 is still busy with his hands), never to a dead man
function laDrop(p, pawn, why) {
  const h = p.held; if (!h) return;
  p.held = null; msDrop(p); drawSight(p, null);
  if (h.fixed) { if (isAlive(pawn) && why !== "deploy" && why !== "round") { try { pawn.SetMoveType(CSMoveType.WALK); } catch (e) {} unstow(p, pawn); } else p.stowed = null; return; }
  const up = isAlive(pawn);
  if (up) laStrip(pawn, h.weapon);
  if (why === "round" || why === "deploy" || why === "team" || why === "disconnect") return;
  if (h.rounds > 0 && why !== "lost") {
    if (up && h.cls === "class" && classOf(p.cls).engineer) enStock(p).rockets = Math.min(2 * CONFIG.ENGINEER.ROCKETS, enStock(p).rockets + h.rounds);
    else laPut(p, h, up);
  }
  if (up) laReturn(p, pawn, h.stored, why === "seat" ? 0 : 0.05);
}
// an unfired tube on the ground, or back on its rack when that is beside him
function laPut(p, h, up) {
  const r = rosterAt[p.slot], C = CONFIG.LAUNCHER; if (!r || !r.p.deployed && up) return;
  if (up && h.cls === "rack") for (const q of laRacks) if (q.kind === h.kind && q.tubes < C.RACK.TUBES && laMayUse(q, p.team) && dist3(q.pos, r.pos) < C.RACK.BACK_R) { q.tubes++; laShow(q); return; }
  if (outOfMap(r.pos.x, r.pos.y, 0) || r.pos.z < LOBBY_Z + 800) return;
  const N = CONFIG.POOL.PICKUP; if (laPicks.length >= N) laPickEnd(laPicks[0]);
  let n = 1; while (laPicks.some((x) => x.n === n)) n++;
  const a = Math.random() * 360, pos = v3(r.pos.x, r.pos.y, groundZ(r.pos.x, r.pos.y, r.pos.z)), k = { n, id: "tube" + n, pos, kind: h.kind, cls: h.cls, make: h.make, rounds: h.rounds, until: TNOW + C.PICKUP.LIFE };
  const K = laLook(h.kind, h.make), e = setLook("cf_pickup_" + n, K && K.ground); if (e) { try { e.Teleport({ position: v3(pos.x, pos.y, pos.z + (K ? 4 : 2)), angles: { pitch: 0, yaw: a, roll: K ? 90 : 0 } }); } catch (err) {} }      // ours lies on its side
  laPicks.push(k); bump("tubesDropped");
  prAdd({ id: k.id, kind: "tube", pos, r: C.PICKUP.R, prio: 65, eyeZ: 20, can: (q) => (q.held || q.bot ? "" : k.kind === "at" ? "ROCKET" : "MISSILE"),
    use: (q, pawn) => { if (laPicks.includes(k) && laGive(q, pawn, k.kind, k.cls, k.rounds, k.make)) laPickEnd(k); } });
}
function laPickEnd(k) { const i = laPicks.indexOf(k); if (i < 0) return; laPicks.splice(i, 1); prDrop(k.id); parkEnt(ent("cf_pickup_" + k.n), 80 + k.n); }

// ------------------------------------------------------------------ racks
function laMayUse(q, team) { if (q.flag) { const f = flagById(q.flag); return !!f && f.owner === team; } return !q.side || q.side === sideOf(team); }
// whose make of tube a rack shows and gives out: its side's, its flag's owner's, else that of the half of the map it stands in
function laMake(q) { const f = q.flag ? flagById(q.flag) : null; return q.side || (f && f.owner > 1 ? sideOf(f.owner) : q.pos.x < (LAYOUT.map.bounds[0] + LAYOUT.map.bounds[2]) / 2 ? "w" : "e"); }
function laDress(q) {
  const s = laMake(q), K = laLook(q.kind, s); if (!K || q.look === s) return; q.look = s;
  q.home.forEach((t, i) => { setLook("cf_rack_" + q.id + "_t" + (i + 1), K.rack); const h = laSlot(K.slots[i], q.pos, q.yaw); t.pos = h.pos; t.ang = h.ang; if (t.on) t.on = undefined; }); laShow(q);
}
function laSlot(h, q, yaw) { const y = yaw * D2R; return { pos: v3(q.x + h[0] * Math.cos(y) - h[1] * Math.sin(y), q.y + h[0] * Math.sin(y) + h[1] * Math.cos(y), q.z + h[2]), ang: { pitch: h[3], yaw: wrap180(yaw + h[4]), roll: h[5] } }; }
function laShow(q) { q.home.forEach((t, i) => { const on = i < q.tubes; if (t.on === on || !t.ent) return; t.on = on; if (on) { try { t.ent.Teleport({ position: t.pos, angles: t.ang }); } catch (e) {} } else parkEnt(t.ent, 90 + i); }); }
// where the tubes hang on their rack, in its own frame: read once a map from the places the map gives them, before any was ever moved. After a script reload
// they may be at the parking place: then the old answer comes back with restore(), or they stand side by side
/** @type {{ [name: string]: number[] }} */ const laHomes = {};
function laHome(e, name, q, yaw, i) {
  let h = laHomes[name], y = yaw * D2R;
  if (!h) { try { const o = e.GetAbsOrigin(), a = e.GetAbsAngles(), dx = o.x - q.x, dy = o.y - q.y; if (Math.hypot(dx, dy) < 200 && Math.abs(o.z - q.z) < 200) h = laHomes[name] = [dx * Math.cos(y) + dy * Math.sin(y), -dx * Math.sin(y) + dy * Math.cos(y), o.z - q.z, a.pitch, wrap180(a.yaw - yaw), a.roll]; } catch (err) {} }
  if (!h) h = [0, (i - 2) * 12, 40, 0, 0, 0];
  return laSlot(h, q, yaw);
}
function laMainsRead() { laMains = [...new Set(/** @type {any[]} */ (Object.values(CONFIG.KITS)).flatMap((k) => [k.weapon[T], k.weapon[CT]]))]; }
function laLoad() {
  laRacks.length = 0; laMainsRead();
  const C = CONFIG.LAUNCHER;
  for (const a of LAYOUT.racks || []) {
    /** @type {Rack} */
    const q = { id: a.id, pos: arr3(a.at), kind: a.kind === "aa" ? "aa" : "at", side: a.side || "", flag: a.flag || "", tubes: C.RACK.TUBES, nextAt: 0, home: [], yaw: a.yaw || 0, look: "" };
    for (let i = 1; i <= C.RACK.TUBES; i++) { const nm = a.id + "_t" + i, e = ent("cf_rack_" + nm), h = laHome(e, nm, q.pos, a.yaw || 0, i); q.home.push({ ent: e, pos: h.pos, ang: h.ang, on: true }); }
    laDress(q);
    laRacks.push(q);
    prAdd({ id: "rack" + a.id, kind: "rack", pos: q.pos, r: C.RACK.R, prio: 60, can: (p) => laRackText(q, p), use: (p, pawn) => laTake(q, p, pawn) });
  }
  if (!laRacks.length) logOnce("racks", "no launcher racks in the layout");
}
const laEngineer = (p) => !!classOf(p.cls).engineer;
function laRackText(q, p) {
  if (p.held || !laMayUse(q, p.team)) return "";
  if (q.kind === "at" && !laFixed() && laEngineer(p) && enStock(p).rockets > 0) return "ROCKETS";
  if (q.kind === "aa" && q.tubes > 0 && msFor(p.team) && !msHurts()) return "NO TARGET";
  return q.tubes > 0 ? (q.kind === "at" ? "ROCKET" : "MISSILE") : "EMPTY";
}
function laTake(q, p, pawn) {
  if (p.held || !laMayUse(q, p.team)) return;
  if (q.kind === "at" && !laFixed() && laEngineer(p) && enStock(p).rockets > 0) { enTake(p, pawn); return; }
  if (q.tubes <= 0) return;
  if (laFixed()) { laStand(q, p, pawn); return; }
  if (!laGive(p, pawn, q.kind, "rack", 1, q.look || q.side)) return;
  laUsed(q);
}
function laUsed(q) { if (q.tubes >= CONFIG.LAUNCHER.RACK.TUBES) q.nextAt = TNOW + CONFIG.LAUNCHER.RACK.REFILL; q.tubes--; laShow(q); }
// LAB.LAUNCHER.HANDS "fixed": no tube in the hands. He stands at the rack with his weapons away and fires its tubes; E or an empty rack ends it
function laStand(q, p, pawn) {
  holdStop(p); stow(p, pawn); try { pawn.SetMoveType(CSMoveType.NONE); } catch (e) {}
  p.held = { kind: q.kind, cls: "rack", make: q.look || q.side || sideOf(p.team), rounds: 1, weapon: "", stored: null, at: TNOW, loadAt: 0, backAt: 0, trigAt: -9, upAt: TNOW, seen: true, fixed: q };
  inEat(p); bump("tubesFixed");
}

// ------------------------------------------------------------------ the shot
// via: "gun" = CS2 says the weapon fired, "key" = MOUSE1 seen by the script. One of them is enough; the second one is dropped
function laTrigger(p, pawn, via) {
  const h = p.held, C = CONFIG.LAUNCHER, mode = h && (h.fixed || h.bare) ? "poll" : laT.TRIGGER; if (!h || p.seat || h.rounds <= 0 || h.backAt || TNOW < h.loadAt || TNOW - h.trigAt < C.TWICE) return false;
  if ((via === "gun" && mode === "poll") || (via === "key" && mode === "gunfire") || (via === "key" && TNOW - h.at < C.DRAW)) return false;
  if (via === "key" && !h.fixed) { if (laInHand(pawn) !== h.weapon) return false; h.upAt = TNOW; }
  h.trigAt = TNOW;
  const no = (why, text) => { bump("no_" + why); toast(p, text, 1.2); if (!h.fixed) laClip(p, pawn, h.kind === "aa" && msLock(p).state !== "lock" ? 0 : 1); return false; };
  const L = h.kind === "aa" ? msLock(p) : null; if (L && L.state !== "lock") return no("lock", !msFor(p.team) ? "NO AIRCRAFT" : msHurts() ? "NO LOCK" : "NO TARGET");
  let eye; try { eye = pawn.GetEyePosition(); } catch (e) { return false; }
  const dir = dirOf(eyeOf(pawn)), tip = vadd(eye, dir, C.NOSE), nose = glTrace("gun", { start: eye, end: tip, ignoreEntity: ignoreFor(eye, tip, pawn), ignorePlayers: true });
  if (nose && nose.didHit) return no("nose", "TOO CLOSE");
  if (!laLaunch(p, pawn, h.kind, h.cls, eye, dir, h.make)) return no("full", "NOT NOW");
  p.safe.until = -1; p.fightAt = TNOW;
  if (h.fixed) { laUsed(h.fixed); h.loadAt = TNOW + C.FIXED.GAP; if (h.fixed.tubes <= 0) h.rounds = 0; } else h.rounds--;
  if (h.rounds <= 0) h.backAt = TNOW + C.BACK; else if (!h.fixed) h.loadAt = TNOW + C.RELOAD;
  if (h.bare) laSwap(p, pawn, "empty"); else if (!h.fixed) laClip(p, pawn, h.kind === "aa" ? C.FIRED : 0);
  return true;
}
// a round leaves: the back-blast first, then the projectile from the eyes, so it flies where the cross is; its prop starts in the tube's mouth
function laLaunch(p, pawn, kind, cls, eye, dir, make) {
  const K = laLook(kind, make), M = CONFIG.LAUNCHER.MOUTH, a = angOf(dir), B = angleBasis(a), show = vadd(vadd(vadd(eye, dir, M[0]), B.l, -M[1]), B.u, -M[2]), pj = pjFire({ kind: kind === "aa" ? "missile" : "rocket", pos: eye, dir, by: p.slot, team: p.team, tag: cls, ignore: pawn, show, look: K && K.round }); if (!pj) return false;
  laBackblast(p, pawn, eye, dir); bump(kind === "aa" ? "missiles" : "rockets");
  if (!fxOwn(kind === "aa" ? "eject" : "launch", show, a)) fxMuzzle(show, a);
  const gz = groundZ(eye.x, eye.y, eye.z - 50); if (SHED < 4 && eye.z - gz < 90) fxOwn("ldust", v3(eye.x, eye.y, gz + 2), { pitch: 0, yaw: a.yaw, roll: 0 });
  sndAt(kind === "aa" ? "missile" : "rocket", eye);
  return true;
}
function laBackblast(p, pawn, eye, dir) {
  const K = CONFIG.LAUNCHER.BACKBLAST; if (!K.ON) return;
  const by = pawn, back = vscale(dir, -1), cos = Math.cos(K.CONE * D2R);
  for (const r of roster) {
    if (r.p === p || !r.alive || !r.pawn || !r.p.deployed || r.p.hidden || (!K.TEAM && r.team === p.team) || safeFrom(r.pos, "rocket", p.team)) continue;
    const d = vsub(v3(r.pos.x, r.pos.y, r.pos.z + 50), eye), n = vlen(d); if (n > K.LEN || n < 1 || vdot(d, back) / n < cos) continue;
    bump("backblasts"); hurt(r.pawn, K.DMG, by, CSDamageTypes.BLAST, "rocket");
  }
  const wall = vadd(eye, back, K.WALL), w = glTrace("gun", { start: eye, end: wall, ignoreEntity: ignoreFor(eye, wall, pawn), ignorePlayers: true }, true);
  if (w && w.didHit) hurt(pawn, K.SELF, undefined, CSDamageTypes.BLAST, "rocket");
}
PJ.kind.rocket = {
  move: "ballistic", v0: CONFIG.LAUNCHER.AT.V, g: CONFIG.LAUNCHER.AT.G, motor: CONFIG.LAUNCHER.AT.MOTOR, acc: CONFIG.LAUNCHER.AT.ACC, vmax: CONFIG.LAUNCHER.AT.VMAX, life: CONFIG.LAUNCHER.AT.LIFE, r: 2, ents: "cf_rocket_", trail: true,
  onHit(pj, h) {
    const A = CONFIG.LAUNCHER.AT, q = pj.by >= 0 ? players.get(pj.by) : undefined; let skip = -1;
    if (h.kind === "veh") laHitVeh(pj, h, q);
    else if (h.kind === "gunship") gsDamage(A.AIR, pj.by, "rocket");
    else if (h.kind === "man") { skip = h.slot; const r = rosterAt[h.slot]; if (r && r.team !== pj.team && !safeFrom(h.pos, "rocket", pj.team)) hurt(h.pawn, A.DIRECT, creditOf(pj.by, pj.team), CSDamageTypes.BLAST, "rocket"); }
    boomAt(h.kind === "veh" || h.kind === "gunship" ? "armour" : "rocket", h.pos, h.kind === "man" ? null : h.normal);
    blast({ pos: h.pos, normal: h.normal, r0: A.R0, r1: A.R1, dmg: A.DMG, edge: A.EDGE, by: pj.by, team: pj.team, src: "rocket", skip });
  },
};
function laHitVeh(pj, h, q) {
  const v = h.v; stats["rk_" + h.face] = (stats["rk_" + h.face] || 0) + 1;
  if (!vehFoe(v, pj.team) || !vehAlive(v) || safeFrom(v.pose.pos, "rocket", pj.team)) return;
  const done = v.kind === "tank" ? tkHurtBy(v, pj.tag || "rack", h.face, pj.by) : vehDamage(v, v.kind === "bike" ? v.hp : CONFIG.LAUNCHER.AT.AIR, pj.by, "rocket", h.pos);
  if (q && done > 0) toast(q, h.face.toUpperCase(), 1.2);
}

// ------------------------------------------------------------------ bots keep their rifles; the script fires for them
/** @type {any} */
const laBot = { at: { 2: 0, 3: 0 }, aa: { 2: 0, 3: 0 }, men: new Map() };
function laFireFor(p, pawn, dir, kind) {
  let eye; try { eye = pawn.GetEyePosition(); pawn.SetEyeAngles(angOf(dir)); } catch (e) { return false; }
  const tip = vadd(eye, dir, CONFIG.LAUNCHER.NOSE), nose = glTrace("gun", { start: eye, end: tip, ignoreEntity: ignoreFor(eye, tip, pawn), ignorePlayers: true }); if (nose && nose.didHit) return false;
  if (!laLaunch(p, pawn, kind || "at", "rack", eye, dir, sideOf(p.team))) return false;
  p.safe.until = -1; p.fightAt = TNOW;
  return true;
}
// s a rocket needs for d units: thrown, pushed, then at its full speed
function laTime(d) {
  const A = CONFIG.LAUNCHER.AT, d1 = A.V * A.MOTOR, t2 = (A.VMAX - A.V) / A.ACC, d2 = (A.V + A.VMAX) / 2 * t2; if (d <= d1) return d / A.V;
  return d <= d1 + d2 ? A.MOTOR + (Math.sqrt(A.V * A.V + 2 * A.ACC * (d - d1)) - A.V) / A.ACC : A.MOTOR + t2 + (d - d1 - d2) / A.VMAX;
}
function laBotTick(r) {
  const B = CONFIG.LAUNCHER.BOT, p = r.p; if (!B.ON || p.seat || TNOW < p.deployedAt + 3) return;
  let m = laBot.men.get(r.slot); if (!m) laBot.men.set(r.slot, m = { at: 0, v: null, since: 0 });
  if (TNOW < m.at) return;
  const eye = v3(r.pos.x, r.pos.y, r.pos.z + 62), see = (to) => { const t = glTrace("ai", { start: eye, end: to, ignoreEntity: ignoreFor(eye, to), ignorePlayers: true }); return !!t && (!t.didHit || t.fraction > 0.97); };
  if (gsNow && gsNow.team !== r.team && TNOW >= laBot.aa[r.team] && msOpen()) {
    const at = gsPose(TNOW).pos, d = dist3(at, eye);
    if (d < CONFIG.MISSILE.RANGE && !gsFlares() && !inSafe(r.team, r.pos) && see(at) && laFireFor(p, r.pawn, vscale(vsub(at, eye), 1 / d), "aa")) { m.at = TNOW + B.AIR_MAN; laBot.aa[r.team] = TNOW + B.AIR_GAP * (0.8 + Math.random() * 0.4); return; }
  }
  if (TNOW < laBot.at[r.team]) { m.v = null; return; }
  let best = null, bd = B.RANGE;
  for (const v of vehs) { if (v.kind !== "tank" || v.team === r.team || !vehAlive(v) || vehCrew(v) === 0) continue; const d = dist3(v.pose.pos, r.pos); if (d < bd && d > B.MIN) { bd = d; best = v; } }
  if (!best || safeFrom(best.pose.pos, "rocket", r.team) || !see(vadd(best.pose.pos, v3(0, 0, 1), 60))) { m.v = null; return; }
  if (m.v !== best) { m.v = best; m.since = TNOW; return; }
  if (TNOW - m.since < B.SEEN) return;
  const A = CONFIG.LAUNCHER.AT, t = laTime(bd), k = B.LEAD[0] + Math.random() * (B.LEAD[1] - B.LEAD[0]), to = vadd(best.pose.pos, best.vel, t * k); to.z += 45 + 0.5 * A.G * t * t;
  if (!laFireFor(p, r.pawn, spreadDir(vnorm(vsub(to, eye)), B.SPREAD), "at")) return;
  bump("botRockets"); m.v = null; m.at = TNOW + B.MAN_GAP; laBot.at[r.team] = TNOW + B.TEAM_GAP;
}

// ------------------------------------------------------------------ a man with a tube, every tick
function laFoot(p, pawn) {
  const h = p.held, r = rosterAt[p.slot]; if (!r) return;
  if (h.fixed) {
    if (inPressed(p, IN.USE) && TNOW - h.at > 0.3) { inEat(p); laDrop(p, pawn, "key"); return; }
    if (h.backAt && TNOW >= h.backAt) { laDrop(p, pawn, "key"); return; }
  } else {
    if (!h.seen) { laReady(p, pawn); if (!h.seen && TNOW - h.at > 1) { laDrop(p, pawn, "lost"); return; } }
    if (h.backAt) { if (TNOW >= h.backAt) laDone(p, pawn); return; }
    if (h.loadAt && TNOW >= h.loadAt) { h.loadAt = 0; if (h.bare) laSwap(p, pawn, "loaded"); else laClip(p, pawn, 1); }
    // CS2 may put an empty gun away by itself when the trigger is pulled: take it up again
    if (h.upAt > 0 && TNOW - h.upAt > 0.1) { h.upAt = -9; const w = laInHand(pawn) !== h.weapon ? laFind(pawn, h.weapon) : undefined; if (w) { bump("tubeUp"); try { pawn.SwitchToWeapon(w); } catch (e) {} } }
    if (((TICK + p.slot) % CONFIG.LAUNCHER.GUARD) === 0 && h.seen && !laFind(pawn, h.weapon)) { bump("tubesLost"); laDrop(p, pawn, "lost"); return; }
  }
  if (h.kind === "aa") msFoot(p, pawn, r);
  if (inPressed(p, IN.ATTACK)) laTrigger(p, pawn, "key");
}
// the empty tube is gone, the rifle is back
function laDone(p, pawn) { const h = p.held; p.held = null; msDrop(p); drawSight(p, null); laStrip(pawn, h.weapon); laReturn(p, pawn, h.stored, 0); }
mod({
  name: "launcher", order: 15, load: laLoad,       // before 62_spawnsafe (21): its onDamage must answer first
  foot(p, pawn) { if (p.held && !p.bot) laFoot(p, pawn); },
  tick() {
    for (let i = laDue.length - 1; i >= 0; i--) { const d = laDue[i]; if (TNOW >= d.at && (laGiveBack(d) || TNOW > d.till)) { const k = laDue.indexOf(d); if (k >= 0) laDue.splice(k, 1); } }
    for (let i = laPicks.length - 1; i >= 0; i--) if (TNOW >= laPicks[i].until) laPickEnd(laPicks[i]);
    if ((TICK & 15) === 3) for (const q of laRacks) { laDress(q); if (q.tubes < CONFIG.LAUNCHER.RACK.TUBES && TNOW >= q.nextAt) { q.tubes++; q.nextAt = TNOW + CONFIG.LAUNCHER.RACK.REFILL; laShow(q); } }
    const n = CONFIG.LAUNCHER.BOT.EVERY * (SHED >= 3 ? 2 : 1); if (game.phase === "battle") for (const r of roster) if (r.p.bot && r.alive && r.p.deployed && r.pawn && ((TICK + r.slot) % n) === 0) laBotTick(r);
  },
  // the stock shot of a tube starts ours; nobody else may count it as a rifle shot
  onGunFire(ev) { if (!laClass[ev.cls]) return undefined; if (ev.p.held && ev.p.held.weapon === ev.cls) laTrigger(ev.p, ev.pawn, "gun"); return true; },
  onDamage(ev) { return ev.weapon && !ev.src && laClass[classNameOf(ev.weapon)] ? { abort: true } : undefined; },
  leave(p, pawn, why) {
    if (p.held) laDrop(p, pawn, why);
    if (why !== "key" && why !== "vehicle") laDueOf(p);        // dead, gone or in a new life: no gun is owed any more
    if (why === "disconnect" || why === "team") laBot.men.delete(p.slot);
  },
  // a restart by the script alone keeps the entities: the taken tubes go back on their racks
  reset(soft) { if (soft) for (const q of laRacks) { q.tubes = CONFIG.LAUNCHER.RACK.TUBES; laShow(q); } for (const k of laPicks.slice()) laPickEnd(k); laDue.length = 0; laBot.men.clear(); for (const t of TEAMS) { laBot.at[t] = 0; laBot.aa[t] = 0; } },
  save() { return { homes: laHomes, tubes: laRacks.map((q) => [q.id, q.tubes]) }; },
  restore(d) { if (!d) return; Object.assign(laHomes, d.homes || {}); for (const [id, n] of d.tubes || []) { const q = laRacks.find((x) => x.id === id); if (!q) continue; q.tubes = clampN(n | 0, 0, CONFIG.LAUNCHER.RACK.TUBES); q.nextAt = TNOW + CONFIG.LAUNCHER.RACK.REFILL; const a = LAYOUT.racks.find((x) => x.id === id); q.home.forEach((t, i) => { const h = laHome(t.ent, id + "_t" + (i + 1), q.pos, (a && a.yaw) || 0, i + 1); t.pos = h.pos; t.ang = h.ang; t.on = undefined; }); q.look = ""; laDress(q); laShow(q); } },
  counts() { return { tubes: roster.reduce((a, r) => a + (r.p.held ? 1 : 0), 0) }; },
});
// G on a tube: the stock gun must not lie about. The drop of a main gun he is owed cancels what is owed: one gun, not two
Instance.OnWeaponDrop(({ weapon, dropper }) => {
  try {
    TNOW = now(); const c = classNameOf(weapon), pawn = live(dropper), p = pawn ? players.get(slotOfPawn(pawn)) : undefined;
    if (laClass[c]) { try { weapon.Remove(); } catch (e) {} if (p && p.held && p.held.weapon === c) laDrop(p, pawn, "key"); return; }
    if (c === CONFIG.GUNSHIP.SEAT.WEAPON && p && p.seat && p.seat.v && p.seat.v.kind === "gunship") { try { weapon.Remove(); } catch (e) {} return; }      // the gunner's hidden scope; gsZoom gives a new one
    if (toDropped(p, weapon, c)) return;              // SUPPORT's torch
    if (p && tkOwnGunDrop(p, weapon, c)) return;      // the driver's pistol for show
    if (p && laDue.some((d) => d.p === p && d.given && d.gun.c === c)) laDueOf(p);
  } catch (e) { logErr("OnWeaponDrop", e); }
});
