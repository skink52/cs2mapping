// ------------------------------------------------------------------ 20_players: records, roster, classes, equipment, uniforms, deploy
// Rules and the safe-model rule from monsoon's 20_players.js (39209ce5); the roster is new: pawns come from events, so a tick needs few reads.
const players = new Map();                       // slot -> p
const botCtl = new Map();                        // slot of a human who plays a bot's body -> { pawn, bot }
const botTaken = new Map();                      // slot of that bot -> the human's slot; the bot's own record waits
/** @type {{ p: any, slot: number, pawn: any, team: number, alive: boolean, pos: V, vel: V, posAt: number }[]} */
const roster = [];
/** @type {any[]} */
const rosterAt = [];

function P(slot) {
  let p = players.get(slot); if (p) return p;
  p = {
    slot, bot: false, team: 0, name: "", cls: "rifleman", clsNext: "", kit: "rifle",
    deployed: false, deployAt: 0, deployedAt: -99, spawnAt: -99, spawnSel: "base", scripted: false,
    seat: null, held: null, torch: null, hold: { kind: "", t: 0, need: 0, pt: null, at: null }, safe: { until: -1, inside: false, enemyT: 0, said: 0 },
    in: inRec(), hudp: hudRec(), pt: null, ptText: "", ptNo: null, hidden: false, stowed: null,
    streak: 0, stk: stkRec(), dmgBy: new Map(), rsPaid: 0, rsSeen: new Map(),
    rk: 0, rdeaths: 0, noTicket: false, caps: 0, defs: 0, teamAt: -99, here: "", hereT: 0, afkTry: 0, afkN: 0, crateNext: -99, refillMain: false,
    afkAt: 0, afkPos: null, afkYaw: 999, afk: false, aidAt: -99, aidLook: 0,
    skinKey: "", skinBase: "", skinModel: "", skinDone: false, skinPend: "", skinAt: 0, skinAsk: "", skinAskAt: -99, wear: {}, wearGot: false, wearAskAt: -99, wearAsks: 0, paint: "", up: null, upGot: false, upAskAt: -99, upAsks: 0,
    aiRole: "", aiMod: null, aiAt: 0, leashPos: null, leashMoved: 0, fightAt: -99, bipodSince: 0, bipod: false, tkBar: 0, tkLost: 0,
    goal: "", lobbyAt: 0, readyAt: 0, deployDue: false, diedAt: 0, cam: null, camMode: "",
  };
  players.set(slot, p);
  return p;
}
const seated = (p) => !!p.seat;
const onSide = (p) => p.team === T || p.team === CT;
function sideCount(team, fn) { let n = 0; for (const p of players.values()) if (p.team === team && (!fn || fn(p))) n++; return n; }

// ------------------------------------------------------------------ roster
function rosterRow(slot) {
  let r = rosterAt[slot]; if (r) return r;
  r = { p: P(slot), slot, pawn: undefined, team: 0, alive: false, pos: v3(0, 0, -99999), vel: v3(0, 0, 0), posAt: -1 };
  rosterAt[slot] = r; roster.push(r);
  return r;
}
function rosterDrop(slot) { const r = rosterAt[slot]; if (!r) return; rosterAt[slot] = undefined; const i = roster.indexOf(r); if (i >= 0) roster.splice(i, 1); }
// a recorder's seat (CONFIG.HUD.SKIP) is a bot to every rule: nothing is drawn, said or counted for it
const botNow = (c, name) => !!c.IsBot() || CONFIG.HUD.SKIP.includes(name);
// who sits in this slot now, from his controller: at a join, and once every 64 ticks to repair a missed event
function rosterRead(slot) {
  if (botTaken.has(slot)) return null;
  const c = Instance.GetPlayerController(slot);
  if (!c) { if (rosterAt[slot] || players.has(slot)) forget(slot); return null; }
  let on = true; try { on = c.IsConnected(); } catch (e) {}      // CS2 can leave a departed man's controller in the slot
  if (!on) { if (rosterAt[slot] || players.has(slot)) forget(slot); return null; }
  let name = ""; try { name = c.GetPlayerName() || ""; } catch (e) {}
  const old = players.get(slot);
  if (old && old.name && name && old.name !== name && rosterAt[slot]) { let b = old.bot; try { b = botNow(c, name); } catch (e) {} if (b !== old.bot) forget(slot, true); }      // the slot changed hands with no event
  const fresh = !rosterAt[slot], r = rosterRow(slot), p = r.p;
  try { p.bot = botNow(c, name || p.name); } catch (e) {}
  if (name) p.name = name;
  r.pawn = pawnOf(slot);
  if (fresh) { p.afkAt = TNOW; bump("joins"); if (!p.bot) { hqReset(p); } }
  rosterState(r);
  return r;
}
function rosterState(r) {
  const p = r.p, w = r.pawn; let team = 0, alive = false;
  try { if (w) { alive = w.IsAlive(); team = w.GetTeamNumber(); } } catch (e) { r.pawn = undefined; }
  if (!r.pawn) r.pawn = pawnOf(r.slot);
  r.alive = alive;
  if (team !== r.team || team !== p.team) { r.team = team; if (team !== p.team) teamChange(p, w, team); }
}
function rosterPos(r) {
  try {
    const o = r.pawn.GetAbsOrigin(); if (!finiteV(o)) return;
    const dt = TNOW - r.posAt;
    if (dt > 0 && dt < 0.2) { const d = vsub(o, r.pos); r.vel = vlen(d) < 1200 * dt + 8 ? vscale(d, 1 / dt) : v3(0, 0, 0); } else if (dt !== 0) r.vel = v3(0, 0, 0);
    r.pos = o; r.posAt = TNOW;
  } catch (e) { r.pawn = undefined; }
}
// step 1: life and side every 4th tick by slot, position every 2nd, one slot a tick asked for anew
function tickRoster() {
  rosterRead(TICK & 63);
  for (let i = roster.length - 1; i >= 0; i--) {
    const r = roster[i];
    if (((TICK + r.slot) & 3) === 0) rosterState(r);
    if (r.alive && r.pawn && ((TICK + r.slot) & 1) === 0) rosterPos(r);
  }
}
function onFootNear(pos, r, team) {
  const out = [];
  for (const q of roster) if (q.alive && q.p.deployed && !q.p.seat && (!team || q.team === team) && dist3(q.pos, pos) <= r) out.push(q);
  return out;
}

// ------------------------------------------------------------------ classes and kits
const classOf = (c) => CONFIG.CLASSES[c] || CONFIG.CLASSES.rifleman;
const srvCls = (c) => classOf(c).as || c;       // the class as the server and its shop know it
function classLimit(team, c) { return classOf(c).max || 99; }
function classFree(p, c) { return sideCount(p.team, (q) => q !== p && (q.cls === c || q.clsNext === c)) < classLimit(p.team, c); }
// what his class carries now: its better weapon once he has earned and taken it
const classKit = (p) => (stkGun(p) ? classOf(p.cls).up : classOf(p.cls).kit);
// deployed: from the next deploy on. In the briefing room: at once
function changeClass(p, c, quiet) {
  if (!CONFIG.CLASSES[c]) return false;
  if (!p.deployed) p.clsNext = "";
  if ((p.clsNext || p.cls) === c) { if (!quiet) toast(p, classOf(c).label, 2); return true; }
  if (!classFree(p, c)) { bump("classDenied"); if (!quiet) toast(p, classOf(c).label + " FULL", 2.5); return false; }
  if (p.deployed) { p.clsNext = c === p.cls ? "" : c; if (!quiet) toast(p, classOf(c).label + " NEXT DEPLOY", 2.5); } else { if (c !== p.cls) p.stk.got.delete("gun"); p.cls = c; p.clsNext = ""; p.kit = classKit(p); p.skinDone = false; }
  return true;
}
// what he picked while he was out there is his class as soon as he is back in the briefing room, so that the card shows it and MOUSE1 can pass it
function classDue(p) {
  const c = p.clsNext; p.clsNext = ""; if (!c || c === p.cls) return;
  if (classFree(p, c)) { p.cls = c; p.stk.got.delete("gun"); } p.kit = classKit(p); p.skinDone = false;
}
function stepClass(p, dir) {
  const L = CONFIG.CLASS_ORDER, i = Math.max(0, L.indexOf(p.cls));
  for (let k = 1; k < L.length; k++) { const c = L[(i + dir * k + L.length * k) % L.length]; if (classFree(p, c)) { changeClass(p, c, true); return; } }
}

// ------------------------------------------------------------------ equipment
// CS2 calls a weapon_mp5sd in the hand "weapon_mp7" (seen 26 Dec): so ask for guns here and by classNameOf, never the engine alone
function findGun(pawn, c) { const w = pawn.FindWeapon(c); if (w || c !== "weapon_mp5sd") return w; const m = pawn.FindWeapon("weapon_mp7"); return m && classNameOf(m) === c ? m : undefined; }
function give(pawn, cls, deployIt) {
  try { if (findGun(pawn, cls)) return; pawn.GiveNamedItem(cls, !!deployIt); const L = CONFIG.OWN_GUNS.ON && ownLook[cls], m = L && L[pawn.GetTeamNumber()]; if (m) findGun(pawn, cls).SetModel(m); } catch (e) {}
}
const NADES = ["weapon_hegrenade", "weapon_smokegrenade", "weapon_molotov", "weapon_incgrenade", CONFIG.AID.ITEM];      // the server's shop sells fire too
function gunsOf(p, team) { const K = CONFIG.KITS[p.kit] || CONFIG.KITS.rifle; return [K.weapon[team], CONFIG.PISTOL[team]]; }
// a new issue: armour, full weapons, the medi-shot, the frag pouch
function equip(p, pawn) {
  p.stowed = null;
  try { pawn.DestroyWeapons(); } catch (e) {}
  const [main, side] = gunsOf(p, p.team);
  give(pawn, "weapon_knife", false); give(pawn, side, false); give(pawn, main, true);
  if (p.stk.got.has("grenades")) for (const c of STK.GRENADES) give(pawn, c, false);
  if (CONFIG.AID.ON) give(pawn, CONFIG.AID.ITEM, false);
  try { pawn.SetArmor(CONFIG.ARMOR); pawn.SetHasHelmet(CONFIG.HELMET); } catch (e) {}
}
// his own knife, whatever its class is called. The script never takes it for another one
function knifeOf(pawn) { try { for (const w of [pawn.FindWeapon("weapon_knife"), pawn.FindWeaponBySlot(CSGearSlot.KNIFE)]) if (w && /knife|bayonet/.test(classNameOf(w))) return w; } catch (e) {} return undefined; }
// everything out of his hands; knife = all but his own knife, and that one in them
function bareHands(pawn, knife) {
  try {
    if (!knife || !knifeOf(pawn)) { pawn.DestroyWeapons(); if (knife) give(pawn, "weapon_knife", true); return; }
    for (const s of [CSGearSlot.RIFLE, CSGearSlot.PISTOL, CSGearSlot.GRENADES, CSGearSlot.BOOSTS]) for (let i = 0; i < 6; i++) { const w = pawn.FindWeaponBySlot(s); if (!w) break; pawn.DestroyWeapon(w); }
    const z = pawn.FindWeapon("weapon_taser"); if (z) pawn.DestroyWeapon(z); const k = knifeOf(pawn); if (k && pawn.GetActiveWeapon() !== k) pawn.SwitchToWeapon(k);
  } catch (e) { logErr("bare hands", e); }
}
// a seat reads MOUSE1, so his own weapons are put away; unstow brings them back with the rounds they had, no more. knife = he keeps that one, in his hands
function stow(p, pawn, knife) {
  toEnd(p, pawn);                                // the torch is never one of the things that come back
  if (p.stowed) { if (knife) bareHands(pawn, true); return; }
  /** @type {any[]} */
  const keep = [], [main, side] = gunsOf(p, p.team);
  const look = (c, full) => { try { const w = findGun(pawn, c); if (!w) return false; const k = full ? { c, clip: w.GetClipAmmo(), res: w.GetReserveAmmo() } : { c }; if (full && c !== main && c !== side && !(k.clip + k.res > 0)) return false; keep.push(k); return true; } catch (e) { return false; } };
  if (!look(main, true)) for (const c of laMains) if (c !== main && look(c, true)) break;      // a main gun he picked up from the ground is his as well
  look(side, true); for (const c of NADES) look(c, false);
  p.stowed = keep; bareHands(pawn, knife);
}
function unstow(p, pawn) {
  const keep = p.stowed; p.stowed = null; if (!keep) return;
  if (!knifeOf(pawn)) give(pawn, "weapon_knife", false);
  for (let i = 0; i < keep.length; i++) {
    const k = keep[i]; give(pawn, k.c, i === 0);
    if (k.clip === undefined) continue;
    try { const w = findGun(pawn, k.c); if (w) { w.SetClipAmmo(k.clip | 0); w.SetReserveAmmo(k.res | 0); } } catch (e) {}
  }
}
// a man inside a vehicle: too small to see and frozen, or back to normal
function setHidden(p, pawn, on) {
  p.hidden = on; if (!pawn) return;
  try { pawn.SetModelScale(on ? 0.02 : 1); pawn.SetMoveType(on ? CSMoveType.NONE : CSMoveType.WALK); } catch (e) {}
}

// ------------------------------------------------------------------ uniforms: only models the map has loaded, never on a dead or just spawned pawn
const cachedModels = new Set(), mapModels = new Set(); let modelsRead = false;      // mapModels: what this build of the map loads itself; cachedModels: also what the server's plugin has loaded
function loadModels() {                          // once a map: the cache props are the same in every round. All of them: CS2 may have deleted one (v16: two), the ones after it still count
  if (modelsRead) return; modelsRead = true; cachedModels.clear();
  for (let i = 1; i <= CONFIG.SKINS.CACHE; i++) { const e = /** @type {any} */ (ent("cf_cache_" + i)); if (!e) continue; try { const m = e.GetModelName(); if (m) cachedModels.add(m); } catch (err) {} }
  const add = (v) => { if (typeof v === "string") { if (/\.vmdl$/.test(v)) cachedModels.add(v); } else if (v && typeof v === "object") Object.values(v).forEach(add); };
  add(LAYOUT.precache); add(LAYOUT.skins); mapModels.clear(); for (const m of cachedModels) mapModels.add(m);
  ownLooksRead((m) => mapModels.has(m));
}
const inHull = (p) => !!(p.seat && p.seat.v);
const skinsOf = (team, key) => (CONFIG.SKINS[team][key] || []).filter((m) => cachedModels.has(m));
// inside a vehicle: the crew look he bought; else the look he bought for his class stays on; else the gunner's uniform in the gunship, the crew's in a tank.
// "gunner" is the map's own word: the server's shop knows rifleman, sniper, support and crew only (29_skins.js SKIN_KEYS)
function skinKey(p) {
  if (!inHull(p) || p.seat.v.kind === "bike" || (p.wear[srvCls(p.cls)] && !p.wear.crew)) return srvCls(p.cls); if (p.wear.crew) return "crew";
  return p.seat.v.kind === "gunship" && skinsOf(p.team, "gunner").length ? "gunner" : skinsOf(p.team, "crew").length ? "crew" : srvCls(p.cls);
}
function skinFor(p, key) {
  const own = wearModel(p, key); if (own) return own;
  let L = skinsOf(p.team, key); if (!L.length) L = skinsOf(p.team, "rifleman");
  return L.length ? L[p.slot % L.length] : "";
}
function skinSafe(p, pawn) { return isAlive(pawn) && TNOW - p.spawnAt >= CONFIG.SKINS.GRACE; }
// a model on a dead pawn or in its first 0.2 s can crash clients when it has cloth bones (repo: ClothCrashGuard). Every SetModel goes through here
function setModelSafe(p, pawn, m) {
  if (srv.on && srv.skins) { p.skinPend = ""; srvSkin(p, m); return true; }
  if (!skinSafe(p, pawn)) { p.skinPend = m; bump("skinHeld"); return false; }
  p.skinPend = "";
  try { pawn.SetModel(m); } catch (e) { logErr("skin", e); return false; }
  bump("skinSets"); skinRestore(p, pawn);
  return true;
}
function skinRestore(p, pawn) { if (p.hidden) { try { pawn.SetModelScale(0.02); } catch (e) {} } }
function tickSkin(p, pawn) {
  if (!CONFIG.SKINS.ON || !onSide(p) || TNOW < p.skinAt) return;
  const key = p.team + ":" + skinKey(p); if (p.skinDone && p.skinKey === key) return;
  if (!skinSafe(p, pawn)) return;
  let cur = ""; try { cur = pawn.GetModelName(); } catch (e) { return; }
  if (!p.skinBase) p.skinBase = cur;               // what the game gave him: the way back when the build has no uniform for his class
  const m = skinFor(p, skinKey(p)) || p.skinBase; p.skinDone = true; p.skinKey = key;
  if (!m) return;
  if (cur === m) { p.skinModel = m; p.skinPend = ""; return; }
  if (setModelSafe(p, pawn, m)) p.skinModel = m; else p.skinDone = false;
}

// the same prop with another model: a pool or a rack that serves both sides. CS2 only takes a model some map entity has loaded (tools/gen/play.py hangs one of each)
/** @type {Map<string, { e: any, m: string }>} */ const lookNow = new Map();
function setLook(name, model) {
  const e = ent(name), k = lookNow.get(name); if (!e || !model || (k && k.e === e && k.m === model)) return e;
  try { e.SetModel(model); lookNow.set(name, { e, m: model }); } catch (err) { logErr("model of " + name, err); }
  return e;
}

// ------------------------------------------------------------------ deploy points
/** @type {any} */
let points = null;
// positions come from the LAYOUT (it wins, plan section 13), else from the map's targets of that name
function listOf(prefix, max, own) {
  if (own && own.length) return own.map((s) => ({ pos: arr3(s), ang: { pitch: 0, yaw: s[3] || 0, roll: 0 }, used: 0, side: s[4] || "", group: s[5] || 0 }));
  const out = [];
  for (let i = 1; i <= max; i++) { const e = ent(prefix + i); if (!e) break; out.push({ pos: e.GetAbsOrigin(), ang: e.GetAbsAngles(), used: 0 }); }
  return out;
}
function loadPoints() {
  points = { spawn: {}, lobby: {}, flag: {} };
  for (const t of TEAMS) {
    const s = sideOf(t), b = LAYOUT.bases[s];
    points.spawn[t] = listOf("cf_spawn_" + s + "_", 40, b.spawns); if (!points.spawn[t].length) need("cf_spawn_" + s + "_1");
    points.lobby[t] = listOf("cf_lobby_" + s + "_", 40, b.lobby); if (!points.lobby[t].length) need("cf_lobby_" + s + "_1");
  }
  // at a flag the points come in groups; a point may be for one side only: [x, y, z, yaw, "w" | "e" | "", group]
  for (const f of LAYOUT.flags) {
    const L = listOf("cf_flagspawn_" + f.id + "_", 24, f.spawns), F = (points.flag[f.id] = { 2: [], 3: [] });
    for (const t of TEAMS) for (const s of L) if (!s.side || s.side === sideOf(t)) { let g = F[t].find((x) => x.id === (s.group || 0)); if (!g) F[t].push(g = { id: s.group || 0, list: [], mid: v3(0, 0, 0) }); g.list.push(s); }
    for (const t of TEAMS) for (const g of F[t]) { for (const s of g.list) g.mid = vadd(g.mid, s.pos, 1); g.mid = vscale(g.mid, 1 / g.list.length); }
  }
}
// the points of the groups no enemy is near to
function flagSpots(f, team) {
  const C = CONFIG.SAFE.FLAG_CLEAR; /** @type {any[]} */ let out = [];
  for (const g of points.flag[f.id][team]) {
    let ok = true; for (let i = 0; i < roster.length && ok; i++) { const r = roster[i]; if (r.team === team || r.team < T || !r.alive || !r.p.deployed) continue; const dx = r.pos.x - g.mid.x, dy = r.pos.y - g.mid.y; ok = dx * dx + dy * dy > C * C || Math.abs(r.pos.z - g.mid.z) > 1500; }
    if (ok) out = out.concat(g.list);
  }
  return out;
}
// a place on or just before a tank is the last choice
function hullNear(at) {
  for (const v of vehs) { if (v.state === "none" || !v.pose || Math.abs(v.pose.pos.z - at.z) > 250) continue; const q = v.pose.pos, w = v.vel || v3(0, 0, 0), k = 0.5; if (Math.hypot(q.x + w.x * k - at.x, q.y + w.y * k - at.y) < 210 + Math.hypot(w.x, w.y) * k) return true; }
  return false;
}
// Two men in one place stick to each other for good (gotcha g-500a05), so a place with a living man in it is taken. Places are read 32 times a second:
// place() writes the new one at once, so the next man of the same tick sees it
function takenAt(x, y, z, slot) {
  const B = CONFIG.SAFE.BODY; for (let i = 0; i < roster.length; i++) { const r = roster[i], q = r.pos; if (Math.abs(q.x - x) < B && Math.abs(q.y - y) < B && Math.abs(q.z - z) < 80 && r.alive && r.slot !== slot && !r.p.hidden) return true; }
  return false;
}
// the free point with the most room round it, or null
function freeSpot(list, slot) {
  /** @type {any[]} */ const men = []; for (const r of roster) if (r.alive && r.slot !== slot && r.p.deployed && !r.p.hidden) men.push(r.pos);
  const B = CONFIG.SAFE.BODY, cars = vehs.length > 0; let best = null, bs = -1e9;
  for (const s of list) {
    let c = 0, full = false; for (let i = 0; i < men.length && !full; i++) { const q = men[i], dx = Math.abs(q.x - s.pos.x), dy = Math.abs(q.y - s.pos.y); if (dx > 200 || dy > 200) continue; if (dx < B && dy < B && Math.abs(q.z - s.pos.z) < 80) full = true; else { const d = Math.sqrt(dx * dx + dy * dy); if (d < 200) c += 200 - d; } }
    if (full) continue; if (cars && hullNear(s.pos)) c += 1e5;
    const v = -c - s.used * 30 + Math.random() * 40; if (v > bs) { bs = v; best = s; }
  }
  if (best) best.used++;
  return best;
}
// every point is taken: a free place beside one of them, tried with his own hull from a step above to a step below. undefined = the traces are used up
function besideSpot(list, p, pawn) {
  const n = list.length; if (!n) return null; const from = Math.floor(Math.random() * n);
  for (const R of CONFIG.SAFE.RINGS) for (let i = 0; i < Math.min(n, 4); i++) {
    const s = list[(from + i) % n], a0 = Math.random() * 6.283;
    for (let k = 0; k < 8; k++) {
      const x = s.pos.x + Math.cos(a0 + k * 0.785) * R, y = s.pos.y + Math.sin(a0 + k * 0.785) * R; if (takenAt(x, y, s.pos.z, p.slot)) continue;
      const t = trace("exit", { start: v3(x, y, s.pos.z + 20), end: v3(x, y, s.pos.z - 40), player: pawn }, "player"); if (!t) return undefined;
      if (!t.startedInSolid && t.didHit) { bump("besides"); return { pos: v3(x, y, t.end.z), ang: s.ang }; }
    }
  }
  return null;
}
function place(p, pawn, dest) {
  if (!dest) return;
  const at = v3(dest.pos.x, dest.pos.y, dest.pos.z + 4);
  try { pawn.Teleport({ position: at, angles: dest.ang, velocity: v3(0, 0, 0) }); if (dest.ang) pawn.SetEyeAngles(dest.ang); } catch (e) {}
  const r = rosterAt[p.slot]; if (r) { r.pos = at; r.vel = v3(0, 0, 0); r.posAt = TNOW; r.putAt = TICK; }
}
function spawnChoices(p) { return ["base"].concat(flags.filter((f) => flagOpen(f, p.team)).map((f) => f.id)); }
// the briefing room has a place for each man of a side: his own by slot, or the next free one
function toLobby(p, pawn) { const L = points.lobby[p.team] || [], n = L.length; let k = p.slot >> 1; for (let i = 0; i < n; i++) { const q = L[(k + i) % n].pos; if (!takenAt(q.x, q.y, q.z, p.slot)) { k += i; break; } } if (n) place(p, pawn, L[k % n]); }
// where he may go now: { s, flag }, or null = nowhere in this tick
function deployPlace(p, pawn) {
  const f = flagById(p.bot ? botSpawnChoice(p) : p.spawnSel), open = !!f && flagOpen(f, p.team);
  for (const flag of open ? [true, false] : [false]) { const L = flag ? flagSpots(f, p.team) : points.spawn[p.team], s = freeSpot(L, p.slot) || besideSpot(L, p, pawn); if (s) return { s, flag }; }
  return null;
}
// false = no free place in this tick: asked again a moment later
function deploy(p, pawn) {
  const to = deployPlace(p, pawn); if (!to) { bump("deployWaits"); return false; }
  if (p.clsNext) classDue(p);
  if (!classFree(p, p.cls)) p.cls = "rifleman";
  p.kit = classKit(p); p.dmgBy.clear(); holdStop(p);
  p.deployed = true; p.deployedAt = TNOW; p.afkAt = TNOW; p.afkPos = null; p.pt = null; p.ptText = ""; p.leashPos = null; p.leashMoved = TNOW;
  // he may come from a seat, without a new body: full health and a new load all the same
  p.eng = null; setHidden(p, pawn, false); try { if (pawn.GetHealth() < 100) pawn.SetHealth(100); } catch (e) {}
  equip(p, pawn);
  if (to.flag) bump("flagSpawns");
  place(p, pawn, to.s);
  p.safe.until = TNOW + (to.flag ? CONFIG.SAFE.FLAG_COVER : CONFIG.SAFE.BASE_COVER); p.safe.inside = !to.flag; p.safe.enemyT = 0; p.safe.said = 0;
  bump("deploys");
  return true;
}
