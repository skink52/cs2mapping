// lab_main.js: frame, players, output, commands and events of mg_tanklab (CONTRACT.md sections 4.1-4.3).
// Everything here is prefixed lab / LAB; the other files are one name each. All functions the experiments and seats use live here.
// AI-generated (Claude) for skink52. Simulated only: nothing here has been seen in CS2.
const LAB_CMDS = ["mp_warmup_end", "mp_freezetime 0", "mp_roundtime 60", "mp_ignore_round_win_conditions 1", "mp_autoteambalance 0", "mp_limitteams 0",
  "mp_respawn_on_death_t 1", "mp_respawn_on_death_ct 1", "mp_timelimit 180", "mp_maxrounds 999", "mp_autokick 0", "bot_join_after_player 0", "bot_auto_vacate 0",
  "bot_difficulty 0", "bot_quota_mode normal", "bot_quota 20", "sv_infinite_ammo 1"];
// never mp_timelimit 0 together with mp_maxrounds 0: the match then ends after its first round (cs2mapping gotcha g-da972f).
// How bots are held still. Both commands carry the cheat flag: without sv_cheats 1 the server refuses them and the bots walk about
const LAB_HOLD = { stop: "bot_zombie 0; bot_stop 1", zombie: "bot_stop 0; bot_zombie 1" };
// Unattended: with nobody on the server !auto starts by itself this long after the map load. The switch is a convar without cheat protection that the
// Workshop list allows: mp_teamname_1 labauto | labauto_quick (start even with a player there) | labmanual (never by itself)
const LAB_ALONE = 20, LAB_SWITCH = "mp_teamname_1";
const LAB_GOTV = ["SourceTV", "CSTV", "GOTV"];                                 // IsBot() is false for it and there is no IsHLTV
const LAB_HELP = "!auto [quick] | !stop | !e1..!e10 | !e2 me | !g1..!g7 | !drive !gun !solo <id> !out | !cam hull|anchor|self|dolly | !tour <id> <name> [speed] | !form <id> <form> | !world trace|grid | !tune street|fast|base | !home !reset !bots !dbg !status";
const lab = {
  now: 0, dt: 0, last: 0, tick: 0, ready: false, tanks: [], on: [], byId: new Map(), parts: new Map(), roster: [], slots: new Map(), ents: new Map(), errs: new Map(),
  world: null, worlds: {}, ioIgnore: [], dbg: 0, god: false, killing: false, crush: true, expectRestart: false, toPark: new Set(), conns: new Set(),
  tally: null, clock: { on: false, ms: 0, core: 0, worst: 0, n: 0 }, says: [], sayAt: 0, shown: [], holdMode: "stop", spots: new Map(), men: new Map(), setDown: new Map(), step: new Map(), profile: "base", acts: {}, game: "", autoAt: 0, self: { done: false, from: -1, sw: "", pollAt: 0, human: false }, readAt: 0, progress: "", wheelSent: [],
};

// ------------------------------------------------------------------ vectors
function labV(x, y, z) { return { x, y, z }; }
function labAdd(a, d, k) { return { x: a.x + d.x * k, y: a.y + d.y * k, z: a.z + d.z * k }; }
function labSub(a, b) { return { x: a.x - b.x, y: a.y - b.y, z: a.z - b.z }; }
function labScale(a, k) { return { x: a.x * k, y: a.y * k, z: a.z * k }; }
function labLerp(a, b, t) { return { x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t, z: a.z + (b.z - a.z) * t }; }
function labDist(a, b) { return Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z); }
function labNorm(a) { const n = Math.hypot(a.x, a.y, a.z) || 1; return { x: a.x / n, y: a.y / n, z: a.z / n }; }
function labClamp(v, a, b) { return v < a ? a : v > b ? b : v; }
function labWrap(a) { a = (a + 180) % 360; if (a < 0) a += 360; return a - 180; }
function labRound(v) { return Math.round(v * 100) / 100; }
/** first fraction 0..1 where the segment comes within r of c, or -1 */
function labSegSphere(p0, p1, c, r) {
  const d = labSub(p1, p0), m = labSub(p0, c), a = d.x * d.x + d.y * d.y + d.z * d.z, b = m.x * d.x + m.y * d.y + m.z * d.z, k = m.x * m.x + m.y * m.y + m.z * m.z - r * r;
  if (k <= 0) return 0;
  const D = b * b - a * k; if (a < 1e-9 || D < 0) return -1;
  const t = (-b - Math.sqrt(D)) / a; return t >= 0 && t <= 1 ? t : -1;
}

// ------------------------------------------------------------------ output (CONTRACT 4.2)
function labRaw(s) { Console.Log(s.length > 220 ? s.slice(0, 220) : s); }
function labLog(s) { labRaw("[tl] " + s); }
function labDbg(level, s) { if (lab.dbg >= level) labLog(s); }
function labErr(name, e) {
  const t = lab.errs.get(name); if (t !== undefined && lab.now - t < 5 && lab.now >= t) return;
  lab.errs.set(name, lab.now); labLog("exception in " + name + ": " + (e && e.stack ? String(e.stack).split("\n").slice(0, 3).join(" | ") : e));
}
// every line said carries [lab]: `say` comes back through OnPlayerChat with no player, and a help text full of "!auto" must not run it
/** to the log at once, to chat one line a second (labTalk): `say` inside a chat callback is lost, and lines sent faster than that are too. The newest four count */
function labSay(s) {
  labLog(s); lab.shown = lab.shown.filter((q) => q.s !== s).concat([{ s, until: lab.now + 8 }]).slice(-4);
  lab.says = lab.says.filter((q) => q !== s); lab.says.push(s); while (lab.says.length > 4) lab.says.shift();
}
function labTalk() {
  if (!lab.says.length || (lab.now < lab.sayAt && lab.sayAt - lab.now < 5)) return;
  lab.sayAt = lab.now + 1.05; labCmd("say [lab] " + String(lab.says.shift()).replace(/[;"]/g, ","));
}
function labKv(kv) {
  let s = "";
  for (const k of Object.keys(kv || {})) {
    let v = kv[k]; if (v === undefined || k === "ok") continue;
    if (typeof v === "number") v = Number.isFinite(v) ? labRound(v) : "none"; else if (typeof v === "boolean") v = v ? 1 : 0;
    s += " " + k + "=" + String(v).replace(/\s+/g, "_");
  }
  return s;
}
function labResult(exp, name, kv, status) {
  const line = "[tlr] " + exp + " " + name + labKv(kv) + " -> " + status; labRaw(line);
  lab.progress = line.slice(6);
  if (status === "FAIL" || status === "PASS") labBoard(exp + " " + name + "\n" + status);
}
function labProgress(s) { lab.progress = s; labLog(s + (LabExp.isAuto() ? " then ~" + LabExp.left() + "s" : "")); }
function labBoard(s) { labFire("bd_result", "SetMessage", s); }
function labGuard(name, fn, a, b) { try { return fn(a, b); } catch (e) { labErr(name, e); } return undefined; }

// ------------------------------------------------------------------ engine helpers
function labNow() { return lab.now; }
function labDt() { return lab.dt || 1 / 64; }
function labCmd(s) { for (const c of s.split(";")) { try { Console.ServerCommand(c.trim()); } catch (e) { labErr("command", e); } } }
function labAlive(e) { try { return !!e && e.IsValid(); } catch (err) { return false; } }
function labFind(name) {
  let e = lab.ents.get(name); if (labAlive(e)) return e;
  try { e = Entities.FindByName(name)[0]; } catch (err) { e = undefined; }
  if (e) lab.ents.set(name, e); return e;
}
function labFire(name, input, value) {
  const e = labFind(name); if (!e) return;
  try { if (value === undefined) e.FireInput({ input }); else e.FireInput({ input, value }); } catch (err) { labErr("input " + input, err); }
}
/** bots stand still and wait for the lab's own velocity (mode found by the control) / bots think for themselves */
function labFreeze() { labCmd(LAB_HOLD[lab.holdMode]); }
function labWake() { labCmd("bot_stop 0; bot_zombie 0"); }
function labHoldMode(m) { if (m && LAB_HOLD[m]) lab.holdMode = m; return lab.holdMode; }
/** a line through everything in `ignore` and through players. null when the call failed */
function labLine(start, end, ignore) {
  try { return Instance.TraceLine(ignore && ignore.length ? { start, end, ignoreEntity: ignore, ignorePlayers: true } : { start, end, ignorePlayers: true }); } catch (e) { labErr("TraceLine", e); return null; }
}
/** the same for a ball of radius r: the solver sweeps the hull's outline as thick lines, so posts thinner than the gaps between its rays are met */
function labThick(start, end, radius, ignore) {
  try { return Instance.TraceSphere(ignore && ignore.length ? { start, end, radius, ignoreEntity: ignore, ignorePlayers: true } : { start, end, radius, ignorePlayers: true }); } catch (e) { labErr("TraceSphere", e); return null; }
}
function labVehicleEnts() { return [...lab.parts.keys()]; }
/** can he stand at pos? The pawn's own hull test (it sees player clip); when a player or a vehicle is what stands there, a box test without those */
function labFits(pawn, pos, ignore) {
  const s = labV(pos.x, pos.y, pos.z + 2);
  let r; try { r = Instance.TracePlayer({ start: s, player: pawn, isDucked: false }); } catch (e) { labErr("TracePlayer", e); return false; }
  if (!r.startedInSolid) return true;
  const h = r.hitEntity; if (!h) return false;
  const soft = h instanceof CSPlayerPawn || ignore.includes(h); if (!soft) return false;
  try { return !Instance.TraceBox({ start: s, end: labV(s.x, s.y, s.z + 1), mins: labV(-16, -16, 0), maxs: labV(16, 16, 72), ignoreEntity: ignore, ignorePlayers: true }).startedInSolid; } catch (e) { return false; }
}
function labConnect(target, output, callback) { let id; try { id = Entities.ConnectOutput({ target, output, callback }); } catch (e) { labErr("ConnectOutput", e); } if (id !== undefined) lab.conns.add(id); return id; }
function labDisconnect(id) { if (id === undefined || !lab.conns.delete(id)) return; try { Entities.DisconnectOutput(id); } catch (e) {} }
function labDisconnectAll() { for (const id of [...lab.conns]) labDisconnect(id); }
/** counters since the last labTally(true): shots (who, from where, which way), bullet impacts (whose), impacts per vehicle part, blast hits per player,
 *  damage that reached a crew man. `on` = the tank whose place is kept with each shot */
function labTally(clear, on) {
  const none = () => ({ fire: 0, shots: [], imps: [], part: {}, blast: {}, crewHurt: 0, on: on || null }), t = lab.tally || none();
  if (clear || !lab.tally) lab.tally = none(); return t;
}
/** does the segment go through the solid part of this tank's hull or turret? z 30 up: the stand-in's model begins 24 above the ground. 3 u inside the outline, so a graze is no hit */
function labCross(tank, pose, p0, p1) {
  const H = tank.cfg.hull, a = TankCore.toLocal(pose.pos, pose.basis, p0), b = TankCore.toLocal(pose.pos, pose.basis, p1), lo = [H.x0 + 3, -H.y + 3, 30], hi = [H.x1 - 3, H.y - 3, H.z1 - 6];
  const A = [a.x, a.y, a.z], D = [b.x - a.x, b.y - a.y, b.z - a.z]; let t0 = 0, t1 = 1;
  for (let i = 0; i < 3; i++) {
    if (Math.abs(D[i]) < 1e-9) { if (A[i] < lo[i] || A[i] > hi[i]) return false; continue; }
    const u = (lo[i] - A[i]) / D[i], v = (hi[i] - A[i]) / D[i]; t0 = Math.max(t0, Math.min(u, v)); t1 = Math.min(t1, Math.max(u, v));
  }
  return t0 <= t1;
}
/** live fire judged shot by shot, for the given shooters only: `aimed` = its real line (eye to the farthest impact; the aim when nothing was reported)
 *  goes through the tank, `hit` = the tank was named in one of its impacts */
function labShots(T, tank, slots) {
  const o = { fired: 0, others: 0, aimed: 0, hit: 0, silent: 0 };
  for (const s of T.shots) {
    if (!slots.includes(s.slot)) { o.others++; continue; }
    o.fired++; let far = null, d = 0, mine = false;
    for (const i of T.imps) { if (i.slot !== s.slot || Math.abs(i.at - s.at) > 2.5 / 64) continue; if (i.tank === tank) mine = true; const k = labDist(i.pos, s.from); if (k > d) { d = k; far = i.pos; } }
    if (!far) o.silent++;
    if (mine || (s.pose && labCross(tank, s.pose, s.from, far || labAdd(s.from, s.dir, 2600)))) { o.aimed++; if (mine) o.hit++; }
  }
  return o;
}
/** ms spent since it was switched on: whole think, solver part, worst single tick, ticks. Date.now() has whole ms: averages over hundreds of ticks are good, single ticks +-1 */
function labClock(on) { const c = lab.clock, r = { ms: c.ms, core: c.core, worst: c.worst, n: c.n }; lab.clock = { on, ms: 0, core: 0, worst: 0, n: 0 }; return r; }
function labGod(on) { lab.god = on; }
function labExpectRestart(on) { lab.expectRestart = on; }
function labCrush() { return lab.crush; }
function labKill(pawn) {
  lab.killing = true;
  try { pawn.TakeDamage({ damage: 1000, damageTypes: CSDamageTypes.GENERIC, damageFlags: CSDamageFlags.FORCE_DEATH | CSDamageFlags.IGNORE_ARMOR }); if (pawn.IsAlive()) pawn.Kill(); } catch (e) { labErr("kill", e); }
  lab.killing = false;
}
function labHealth(pawn) { try { return pawn.GetHealth(); } catch (e) { return 0; } }

// ------------------------------------------------------------------ players: read once a tick
function labReadRoster() {
  const R = [];
  for (const c of Instance.GetAllPlayerControllers()) {
    if (!c || !c.IsValid() || !c.IsConnected()) continue;
    const pawn = c.GetPlayerPawn(); if (!pawn || !pawn.IsValid()) continue;
    const team = c.GetTeamNumber(); if (team < 2) continue;
    const bot = c.IsBot(); if (!bot && LAB_GOTV.includes(c.GetPlayerName())) continue;
    R.push({ slot: c.GetPlayerSlot(), pawn, bot, team, alive: pawn.IsAlive(), pos: pawn.GetAbsOrigin(), vel: pawn.GetAbsVelocity() });
  }
  lab.all = R; lab.roster = R.filter((p) => p.alive); lab.slots.clear(); for (const p of lab.roster) lab.slots.set(p.slot, p);
}
/** living players in a team; all = the dead ones too */
function labPlayers(all) { return all ? lab.all || [] : lab.roster; }
function labPlayer(slot) { const p = lab.slots.get(slot); return p && labAlive(p.pawn) ? p : undefined; }
function labPawnOf(slot) { try { const c = Instance.GetPlayerController(slot); return c ? c.GetPlayerPawn() : undefined; } catch (e) { return undefined; } }
function labSlotOf(pawn) { try { const c = pawn.GetPlayerController() || pawn.GetOriginalPlayerController(); return c ? c.GetPlayerSlot() : -1; } catch (e) { return -1; } }
function labPlace(slot, pos, yaw) {
  const p = labPlayer(slot); if (!p) return;
  try { p.pawn.Teleport({ position: pos, velocity: labV(0, 0, 0) }); if (yaw !== undefined) p.pawn.SetEyeAngles({ pitch: 0, yaw, roll: 0 }); } catch (e) { labErr("place", e); }
}
function labGridAt(name, i) { const h = YARD.points[name]; return labV(h[0] - 96 + 48 * (i % 5), h[1] - 72 + 48 * (Math.floor(i / 5) % 8), 2); }
/** each bot has its own place in the pen for good, so nobody is put on top of another when only some are parked */
function labSpot(slot) {
  let k = lab.spots.get(slot); if (k !== undefined) return k;
  const used = new Set(lab.spots.values()); k = 0; while (used.has(k)) k++;
  lab.spots.set(slot, k); return k;
}
function labParkBots(only) {
  for (const p of labPlayers()) {
    if (!p.bot || !labAlive(p.pawn)) continue; const k = labSpot(p.slot);
    if (Seats.isCrew(p.slot) || (only && !only.has(p.slot))) continue;
    try { p.pawn.SetMoveType(CSMoveType.WALK); } catch (e) {}
    labPlace(p.slot, labGridAt("hold", k), 180);
  }
}
/** n bots standing about at a named point, 96 apart */
function labCrowd(name, n) { const h = YARD.points[name]; let i = 0; for (const p of labPlayers()) if (p.bot && !Seats.isCrew(p.slot) && i < n) { labPlace(p.slot, labV(h[0] - 192 + 96 * (i % 5), h[1] - 144 + 96 * Math.floor(i / 5), 2), 90 * i); i++; } }

// ------------------------------------------------------------------ starting !auto without anybody
/** is a person connected, in a team or not? GOTV is none */
function labHuman() {
  for (const c of Instance.GetAllPlayerControllers()) if (c && c.IsValid() && c.IsConnected() && !c.IsBot() && !LAB_GOTV.includes(c.GetPlayerName())) return true;
  return false;
}
function labSwitch() {
  let s; try { s = Console.GetConvarString(LAB_SWITCH); } catch (e) { labErr("switch", e); }
  s = String(s || "").trim().toLowerCase(); return s === "labauto" || s === "labauto_quick" || s === "labmanual" ? s : "";
}
/** one automatic start per map load. Any command typed before it calls it off */
function labSelfStart() {
  const S = lab.self; if (S.done || LabExp.busy() || LabExp.isAuto()) return;
  if (lab.now >= S.pollAt) { S.pollAt = lab.now + 1; S.sw = labSwitch(); }
  if (S.sw === "labmanual") return;
  let why = "";
  if (S.sw) { if (lab.now - S.from >= LAB_ALONE) why = "switch " + S.sw; }
  else if (BUILD.autostart > 0) { if (!lab.autoAt) { if (lab.roster.length) lab.autoAt = lab.now + BUILD.autostart; } else if (lab.now >= lab.autoAt) why = "built with --auto " + BUILD.autostart; }
  else if (lab.now - S.from >= LAB_ALONE && !S.human) { if (labHuman()) { S.human = true; labLog("a player is here: no automatic start. !auto runs it"); } else why = "nobody here"; }
  if (!why) return;
  S.done = true; labLog("automatic start: " + why); LabExp.runAuto(S.sw === "labauto_quick");
}

// ------------------------------------------------------------------ worlds and tanks
const labIo = {
  /** through players and vehicles: the lab's props are never part of the world. isWorld false = the answer must not be cached */
  trace(ax, ay, az, bx, by, bz, rad) {
    const s = labV(ax, ay, az), e = labV(bx, by, bz), ign = lab.ioIgnore.slice(); let r = null, clean = true;
    for (let i = 0; i < 4; i++) {
      r = rad > 0 ? labThick(s, e, rad, ign) : labLine(s, e, ign); if (!r) return { hit: false, fraction: 1, z: bz, solidStart: false, isWorld: false };
      const h = r.hitEntity; if (!(r.didHit || r.startedInSolid) || !h || h.IsWorld()) break;
      if (!(lab.parts.has(h) || h.GetClassName().startsWith("prop_"))) break;
      clean = false; ign.push(h);
    }
    return { hit: r.didHit, fraction: r.fraction, z: r.end.z, solidStart: r.startedInSolid, isWorld: clean };
  },
};
function labWorld() { return lab.world; }
function labSetWorld(name) { const w = lab.worlds[name]; if (!w) return false; lab.world = w; return true; }
function labTanks() { return lab.on; }
function labTank(id) { const t = lab.byId.get(id); return t && ApplyA.bound(t) ? t : undefined; }
function labPart(ent) { return ent ? lab.parts.get(ent) || null : null; }
function labHomePos(id) { const h = YARD.tanks[id].home; return labV(h[0], h[1], h[2]); }
function labPut(tank, pos, yaw) { tank.wrote = tank.wrote1 = tank.real = tank.realTurret = tank.realBase = null; tank.ap.reset(tank, { pos, yaw }); }
function labHome(tank) { tank.ctl = null; labPut(tank, labHomePos(tank.id), YARD.tanks[tank.id].home[3]); }
function labMakeTanks() {
  lab.tanks = [];
  for (const id of Object.keys(YARD.tanks)) {
    const def = YARD.tanks[id], size = YARD.sizes[def.size], over = { hull: size.hull, ring: size.ring }; if (def.size === "monument") over.cols = [-114, -57, 0, 57, 114];
    const t = TankCore.makeTank(id, TankCore.makeConfig(over), { pos: labHomePos(id), yaw: def.home[3] });
    t.team = 0; t.noCrush = !lab.crush; t.ap = def.arch === "E" ? ApplyE : ApplyA; t.def = def; t.halts = 0;
    lab.tanks.push(t); lab.byId.set(id, t);
  }
}
/** finds every entity again: at the start, after each round start and when a hull has gone */
function labBind() {
  lab.ents.clear(); lab.parts.clear(); lab.on = [];
  const api = { Entities, Instance, log: labLog };
  for (const t of lab.tanks) labGuard("bind " + t.id, () => {
    if (!t.ap.bind(t, t.def, api)) return;
    for (const k of ["hull", "turret"]) if (t.ent[k]) lab.parts.set(t.ent[k], { tank: t, part: k });
    t.driven = false; t.driver = undefined; labHome(t); lab.on.push(t);
  });
  labLog("bound " + lab.on.length + " of " + lab.tanks.length + " tanks");
}

// ------------------------------------------------------------------ the tick
function labInputOf(t) { return t.ctl ? t.ctl(t, lab.dt) : Seats.inputOf(t); }
function labDrive() {
  for (const t of lab.on) {
    lab.ioIgnore = [t.ent.hull, t.ent.turret].filter((e) => !!e);
    if (t.asleep) t.contacts.length = 0;
    labGuard("drive " + t.id, () => t.ap.drive(t, labInputOf(t), lab.dt, lab.world));
  }
  lab.ioIgnore = [];
  const A = lab.on.filter((t) => t.def.arch === "A"); if (A.every((t) => t.asleep)) return;
  for (const c of TankCore.separateTanks(A, lab.world) || []) {
    for (const id of [c.a, c.b]) { const t = lab.byId.get(id && id.id ? id.id : id); if (t) t.asleep = false; }
    if (c.rel > 60) labDbg(0, "ram " + (c.a.id || c.a) + " " + (c.b.id || c.b) + " at " + labRound(c.rel));
  }
}
/** all scripted tanks against all men at once: a man between two tanks is one case, not two */
function labPush() {
  const P = []; for (const p of lab.roster) if (!Seats.isCrew(p.slot)) P.push({ id: p.slot, x: p.pos.x, y: p.pos.y, z: p.pos.z, vx: p.vel.x, vy: p.vel.y, vz: p.vel.z, team: p.team });
  const R = (t) => t.cfg.push.range, T = lab.on.filter((t) => t.def.arch === "A" && P.some((p) => Math.abs(p.x - t.pos.x) < R(t) && Math.abs(p.y - t.pos.y) < R(t)));
  if (!T.length) { if (lab.men.size) lab.men.clear(); return; }
  const near = P.filter((p) => T.some((t) => Math.abs(p.x - t.pos.x) < R(t) && Math.abs(p.y - t.pos.y) < R(t))), ign = [];
  for (const t of T) for (const e of [t.ent.hull, t.ent.turret]) if (e) ign.push(e);
  const probe = { fits: (id, x, y, z) => { const p = labPlayer(id); return !!p && labFits(p.pawn, labV(x, y, z), ign); }, floor: (x, y, zr) => lab.world.ground(x, y, zr),
    line: (ax, ay, az, bx, by, bz) => { const r = labLine(labV(ax, ay, az), labV(bx, by, bz), ign); return !!r && !r.didHit && !r.startedInSolid; } };
  lab.ioIgnore = ign;
  for (const a of TankCore.pushAll(T, near, lab.dt, lab.now, probe, lab.men)) labGuard("push " + a.kind, labAct, lab.byId.get(a.tank), a);      // a man merely pushed aside names no tank: several may have done it
  lab.ioIgnore = [];
}
function labAct(t, a) {
  lab.acts[a.kind] = (lab.acts[a.kind] || 0) + 1;
  // the solver has already taken the tank back for both: "halt" stops it, "hold" keeps its speed for the moment the man needs to get out of the way
  if (a.kind === "halt" || a.kind === "hold") { if (t && a.kind === "halt") t.halts++; labDbg(2, a.tank + " " + a.kind); return; }
  const p = labPlayer(a.id); if (!p) return;
  if (a.kind === "hurt" || a.kind === "crush") {
    const by = !t || t.driver === undefined ? undefined : labPlayer(t.driver), d = { damage: a.kind === "crush" ? 1000 : a.damage, damageTypes: CSDamageTypes.VEHICLE };
    if (by) Object.assign(d, { attacker: by.pawn, inflictor: by.pawn });
    p.pawn.TakeDamage(d); return;
  }
  if (a.eject) lab.setDown.set(a.id, lab.now);                                 // put beside the hull on purpose, up to 250 u away: E2 keeps that apart from what the engine does
  if (a.pos) lab.step.set(a.id, Math.max(lab.step.get(a.id) || 0, labDist(a.pos, p.pos)));      // the longest move the solver asked for in one tick, set-downs too
  const w = {}; if (a.pos) w.position = a.pos; if (a.vel) w.velocity = a.vel;
  if (a.pos && labDist(a.pos, p.pos) >= 8) p.pawn.Teleport(w); else p.pawn.Move(w);
}
function labApply() { for (const t of lab.on) labGuard("apply " + t.id, () => t.ap.apply(t, lab.dt)); }
/** where the engine has the hulls at the start of this tick, and what was written the tick before and the one before that */
function labReadBack() {
  const busy = LabExp.busy(); if (!busy) return;
  for (const t of lab.on) {
    if (!t.ctl && !t.path && busy !== "e2") { t.real = null; if (!t.driven) continue; }
    t.wrote1 = t.wrote; t.wrote = Object.assign({}, t.written);
    const r = t.ap.read(t); r.basis = TankCore.basis(r.angles); t.real = r;
    t.wrote.tyaw = t.tyaw;
    if (busy === "e4" && t.ent.turret) {                                       // the turret and what it sits on, read in the same tick
      const on = t.ent.vis || t.ent.hull; t.realTurret = { pos: t.ent.turret.GetAbsOrigin(), angles: t.ent.turret.GetAbsAngles() }; t.realBase = { pos: on.GetAbsOrigin(), angles: on.GetAbsAngles() };
    }
  }
}
/** D1 has loose road wheels: angle = distance / 25 rad */
function labWheels() {
  const t = labTank("D1"); if (!t || t.asleep) return;
  const o = t.out.visual, B = o.basis;
  for (let i = 0; i < 8; i++) {
    const e = labFind("wheel_" + (i + 1)); if (!e) continue;
    const left = i < 4, a = (left ? t.distL : t.distR) / 25, c = Math.cos(a), s = Math.sin(a), k = (u, v, m, n) => labV(u.x * m + v.x * n, u.y * m + v.y * n, u.z * m + v.z * n);
    const ang = TankCore.anglesOf({ f: k(B.f, B.u, c, -s), l: B.l, u: k(B.u, B.f, c, s) }, lab.wheelSent[i]); lab.wheelSent[i] = ang;
    e.Move({ position: TankCore.toWorld(o.pos, B, labV(-90 + 60 * (i % 4), left ? 66 : -66, 25)), angles: ang });
  }
}
function labDraw() {
  if (lab.dbg < 1) return;
  for (const t of lab.on) {
    if (t.asleep) continue; const H = t.cfg.hull, o = t.out.pose, c = [];
    for (const z of [H.z0 + 4, H.z1]) for (const [x, y] of [[H.x0, -H.y], [H.x1, -H.y], [H.x1, H.y], [H.x0, H.y]]) c.push(TankCore.toWorld(o.pos, o.basis, labV(x, y, z)));
    const L = (i, j) => Instance.DebugLine({ start: c[i], end: c[j], duration: 0.03, color: { r: 90, g: 220, b: 255 } });
    for (let i = 0; i < 4; i++) { L(i, (i + 1) % 4); L(4 + i, 4 + (i + 1) % 4); L(i, 4 + i); }
    for (const q of t.contacts) if (Number.isFinite(q.x)) Instance.DebugSphere({ center: labV(q.x, q.y, q.z), radius: 6, duration: 0.05, color: { r: 255, g: 80, b: 60 } });
    if (t.out.muzzle) Instance.DebugLine({ start: t.out.muzzle.pos, end: labAdd(t.out.muzzle.pos, t.out.muzzle.dir, 600), duration: 0.03, color: { r: 90, g: 255, b: 90 } });
  }
}
function labReadout() {
  if (lab.now < lab.readAt) return; lab.readAt = lab.now + 0.25;
  Instance.DebugScreenText({ text: "tanklab  " + (LabExp.busy() || "idle") + "  " + lab.progress, x: 30, y: 60, duration: 0.3, color: { r: 200, g: 255, b: 200 } });
  let y = 80; lab.shown = lab.shown.filter((q) => q.until > lab.now && q.until - lab.now < 20);
  for (const q of lab.shown) { Instance.DebugScreenText({ text: q.s, x: 30, y, duration: 0.3, color: { r: 255, g: 230, b: 150 } }); y += 20; }
  for (const r of Seats.crew.values()) {
    if (r.bot || !r.tank) continue; const t = r.tank;
    Instance.DebugScreenText({ text: t.id + " " + r.seat + " v " + Math.round(t.v) + " turn " + Math.round(t.w) + " pitch " + Math.round(t.pitch) + " turret " + Math.round(t.tyaw) + " " + t.blocked, x: 30, y, duration: 0.3, color: { r: 255, g: 255, b: 255 } }); y += 20;
  }
}
function labThink() {
  const now = Instance.GetGameTime();
  Instance.SetNextThink(now);                                                  // first, so no exception below can stop the lab
  lab.now = now; lab.tick++;
  lab.dt = labClamp(now - lab.last, 0, 0.05); lab.last = now;
  if (!lab.ready || !(lab.dt > 0)) return;
  const T0 = lab.clock.on ? Date.now() : 0;
  labGuard("roster", labReadRoster);
  if (lab.on.some((t) => !ApplyA.bound(t))) { labGuard("crew off", () => Seats.leaveAll("round")); labGuard("rebind", labBind); }
  labGuard("readback", labReadBack);
  labGuard("seats", () => Seats.inputs(lab.dt, now));
  const t0 = lab.clock.on ? Date.now() : 0;
  labGuard("drive", labDrive); labGuard("push", labPush); labGuard("apply", labApply);
  if (lab.clock.on) lab.clock.core += Date.now() - t0;
  labGuard("gunship", () => Gunship.tick(now));
  labGuard("crew", Seats.place);
  labGuard("shells", () => Seats.tickShells(lab.dt, now));
  labGuard("wheels", labWheels);
  if (lab.toPark.size) { const s = new Set(lab.toPark); lab.toPark.clear(); if (!LabExp.busy()) labGuard("park bots", labParkBots, s); }
  if (lab.clock.on) { const d = Date.now() - T0, c = lab.clock; c.ms += d; c.n++; if (d > c.worst) c.worst = d; }     // all but the experiment's own bookkeeping and the debug drawing
  labGuard("experiment", LabExp.step);
  labGuard("draw", labDraw); labGuard("readout", labReadout);
  labGuard("autostart", labSelfStart); labGuard("talk", labTalk);
}

// ------------------------------------------------------------------ commands: chat with "!", the script's inputs, and the console command tl
function labNearest(slot) {
  const p = labPlayer(slot); if (!p) return undefined; let best, d = 1e9;
  for (const t of lab.on) { const k = labDist(p.pos, t.pos); if (k < d) { d = k; best = t; } } return best;
}
/** what a profile means on the ground, by driving the solver's own motor model: turning circle and end speed on full lock, way to roll out from top speed */
function labFeel(cfg) {
  const go = { throttle: 1, steer: 1, brake: false, slow: false, aimPoint: null }, off = { throttle: 0, steer: 0, brake: false, slow: false, aimPoint: null };
  const mk = () => { const t = TankCore.makeTank("feel", cfg, { pos: labV(0, 0, 0), yaw: 0 }); t.v = cfg.vmaxRoad; return t; };
  const a = mk(), b = mk(); let coast = 0;
  for (let i = 0; i < 512; i++) TankCore.driveModel(a, go, 1 / 64);
  for (let i = 0; i < 1280 && Math.abs(b.v) > 0.5; i++) { TankCore.driveModel(b, off, 1 / 64); coast += b.v / 64; }
  return { lock_speed: a.v, lock_rate: a.w, radius: Math.abs(a.v) / Math.max(1e-6, Math.abs(a.w) * Math.PI / 180), coast };
}
function labProfile(name) { let n = 0; for (const t of lab.tanks) if (TankCore.setProfile(t.cfg, name)) n++; if (n) lab.profile = name; return n > 0; }
function labTune(a) {
  const k = a[0], v = Number(a[1]);
  if (!k || k === "show") {
    const c = lab.tanks[0].cfg, f = labFeel(c);
    labLog("tune" + labKv({ profile: lab.profile, vmaxRoad: c.vmaxRoad, vmaxField: c.vmaxField, vmaxRev: c.vmaxRev, accel: c.accel, brake: c.brake, coastDecel: c.coast, pivotRate: c.pivotRate, topTurnRate: c.topTurnRate, turretRate: c.turretRate, crush: lab.crush }));
    labSay(lab.profile + ": top " + c.vmaxRoad + ", full lock " + Math.round(f.lock_speed) + " u/s at " + labRound(f.lock_rate) + " deg/s, radius " + Math.round(f.radius) + " u, rolls out in " + Math.round(f.coast) + " u"); return;
  }
  if (TankCore.PROFILES[k]) { labProfile(k); labTune([]); return; }
  if (k === "crush") { lab.crush = v !== 0; for (const t of lab.tanks) t.noCrush = !lab.crush; labSay("crush " + (lab.crush ? "on" : "off")); return; }
  if (k === "ewrite") { if (a[1] !== "move" && a[1] !== "teleport") { labSay("!tune ewrite move|teleport"); return; } for (const t of lab.tanks) t.eWrite = a[1]; labSay("E writes with " + a[1]); return; }
  const path = k.split("."), leaf = path[path.length - 1]; let n = 0;
  for (const t of lab.tanks) { let c = t.cfg; for (const q of path.slice(0, -1)) c = c && c[q]; if (c && typeof c[leaf] === "number" && Number.isFinite(v)) { c[leaf] = v; n++; } else if (c && typeof c[leaf] === "boolean" && Number.isFinite(v)) { c[leaf] = v !== 0; n++; } }
  labSay(n ? k + " = " + v : "no number named " + k);
}
function labCommand(text, slot) {
  const w = text.trim().split(/\s+/), c = (w[0] || "").toLowerCase(), a = w.slice(1), low = a.map((x) => x.toLowerCase());
  const tank = () => { const id = Object.keys(YARD.tanks).find((k) => k.toLowerCase() === low[0]); return a.length ? (id ? labTank(id) : undefined) : labNearest(slot); };
  if (c !== "status" && c !== "help" && c !== "heard") lab.self.done = true;             // somebody is at the controls
  if (c === "auto") { LabExp.runAuto(low.includes("quick")); return true; }
  if (c === "stop") { LabExp.stop(); labSay("stopped"); return true; }
  const e = /^e(\d+)$/.exec(c), g = /^g([1-7])$/.exec(c);
  if (e) { if (!LabExp.begin(c, low, slot)) labSay("no experiment " + c); return true; }
  if (g) { if (g[1] === "6") LabExp.begin("g6", low, slot); else Gunship.probe(Number(g[1]), low, slot); return true; }
  if (c === "drive" || c === "gun" || c === "solo") {
    const t = tank(); if (slot === undefined || !t) { labSay(slot === undefined ? "!" + c + " needs a player" : "no such tank"); return true; }
    if (Seats.enter(slot, t, c === "gun" ? "gunner" : c === "solo" ? "solo" : "driver")) labLog("seat " + c + " " + t.id); return true;
  }
  if (c === "out") { if (slot !== undefined) Seats.leave(slot, "cmd"); return true; }
  if (c === "cam") { if (slot === undefined || !["hull", "anchor", "self", "dolly"].includes(low[0]) || !Seats.view(slot, low[0], low[1] === undefined ? undefined : Number(low[1]))) labSay("!cam hull|anchor|self|dolly, in a seat"); return true; }
  if (c === "tour") {
    const t = tank(), n = Object.keys(YARD.tours).find((k) => k.toLowerCase() === low[1]); if (!t || !n) { labSay("!tour <id> " + Object.keys(YARD.tours).join("|") + " [speed]"); return true; }
    LabExp.atTour(t, n); LabExp.tour(t, n, Number(a[2]) || 240, "shuttle"); labSay(t.id + " on tour " + n); return true;
  }
  if (c === "form") { const t = tank(); if (!t || !low[1]) labSay("!form <id> <form>"); else labSay(t.ap.setForm(t, low[1]) ? t.id + " is " + low[1] : "form " + low[1] + " needs another tank"); return true; }
  if (c === "world") { labSay(labSetWorld(low[0]) ? "world " + low[0] : "!world trace|grid (now " + lab.world.name + ")"); return true; }
  if (c === "tune") { labTune(a); return true; }
  if (c === "home") { for (const t of lab.on) labHome(t); return true; }
  if (c === "reset") { LabExp.stop(); for (const p of labPlayers(true)) if (p.bot && !p.alive) labGuard("revive", () => p.pawn.Reset()); labSay("yard reset"); return true; }
  if (c === "bots") { labCmd("bot_quota " + labClamp(Math.round(Number(a[0]) || 0), 0, 40)); return true; }
  if (c === "dbg") { lab.dbg = labClamp(Number(a[0]) || 0, 0, 2); labSay("dbg " + lab.dbg); return true; }
  if (c === "heard") { if (slot !== undefined) labSay(LabExp.heard(slot, low[0] !== "no")); return true; }
  if (c === "status") {
    labLog("status" + labKv({ version: BUILD.version, exp: LabExp.busy() || "idle", world: lab.world.name, tanks: lab.on.length, players: lab.roster.length, bots: lab.roster.filter((p) => p.bot).length, crew: Seats.crew.size, map: Instance.GetMapName(), host: Instance.IsDedicatedServer() ? "dedicated" : "listen" }));
    LabExp.table(); return true;
  }
  if (c === "help") { labSay(LAB_HELP); return true; }
  return false;
}
const LAB_WORDS = ["auto", "stop", "home", "reset", "status", "help"].concat(Array.from({ length: 10 }, (_, i) => "e" + (i + 1)), Array.from({ length: 7 }, (_, i) => "g" + (i + 1)));

// ------------------------------------------------------------------ start, rounds, events
function labInit() {
  lab.last = lab.now = Instance.GetGameTime();
  if (!lab.tanks.length) labMakeTanks();
  if (!lab.worlds.trace) { lab.worlds.trace = TankCore.makeTraceWorld(labIo); if (GRID) lab.worlds.grid = TankCore.makeGridWorld(GRID); lab.world = lab.worlds.trace; }
  for (const c of LAB_CMDS) labCmd(c);
  labFreeze(); try { lab.game = "type " + Instance.GetGameType() + " mode " + Instance.GetGameMode(); } catch (e) { labErr("game mode", e); }
  labBind(); lab.ready = true; if (lab.self.from < 0) lab.self.from = lab.now;
  labLog("ready " + BUILD.version + ", world " + lab.world.name + ", game " + lab.game + ". !help");
}
Instance.SetThink(labThink);
Instance.SetNextThink(Instance.GetGameTime());
Instance.OnActivate(() => { labGuard("init", labInit); });
Instance.OnRoundStart(() => {
  labGuard("round", () => {
    lab.now = Instance.GetGameTime();
    Seats.leaveAll("round"); Seats.clear(); Gunship.clear();
    for (const c of LAB_CMDS) if (!/^(mp_warmup_end|bot_quota)/.test(c)) labCmd(c);
    labFreeze(); if (lab.tanks.length) labBind();                                           // first: the old hulls are gone
    if (!lab.expectRestart) LabExp.roundCut();
  });
});
Instance.OnScriptReload({
  before: () => { labGuard("reload", () => { LabExp.stop(); Seats.leaveAll("reload"); for (const t of lab.on) t.ap.release(t); }); return { rows: LabExp.rows(), done: lab.self.done }; },
  after: (m) => { labGuard("reload", () => { labInit(); if (m && m.rows) LabExp.setRows(m.rows); if (m && m.done) lab.self.done = true; }); },
});
Instance.OnPlayerChat((ev) => {
  labGuard("chat", () => {
    if ((ev.text || "").includes("[lab]")) return;                           // our own line coming back
    const m = /(?:^|\s)!([a-z].*)$/i.exec(ev.text || ""); if (!m) return;
    labCommand(m[1], ev.player ? ev.player.GetPlayerSlot() : undefined);      // "say !auto" from the server console has no player
  });
});
for (const labWord of LAB_WORDS) Instance.OnScriptInput(labWord, () => { labGuard("input " + labWord, () => labCommand(labWord, undefined)); });
Console.RegisterCheatCommand("tl", (args) => { labGuard("tl", () => { if (!labCommand(String(args || "help").replace(/^\s*tl\s+/, ""), undefined)) labLog("unknown: " + args); }); });
Instance.OnPlayerReset((ev) => {
  labGuard("reset", () => { const s = labSlotOf(ev.player); if (s < 0) return; Seats.onReset(s, ev.player); const c = Instance.GetPlayerController(s); if (c && c.IsBot()) lab.toPark.add(s); });
});
Instance.OnPlayerTeamChanged((ev) => { labGuard("team", () => { const s = labSlotOf(ev.player); if (s >= 0) Seats.leave(s, "dead"); }); });
Instance.OnPlayerDisconnect((ev) => { labGuard("disconnect", () => { Seats.leave(ev.playerSlot, "gone"); }); });
Instance.OnPlayerKill((ev) => { labGuard("kill", () => { const s = labSlotOf(ev.player); if (s >= 0) Seats.leave(s, "dead"); }); });
Instance.OnModifyPlayerDamage((ev) => {
  if (lab.killing) return undefined;
  return labGuard("damage", () => {
    const s = labSlotOf(ev.player);
    if (Seats.shield(s)) return { abort: true };
    if (!lab.god) return undefined;
    if (ev.damageTypes & CSDamageTypes.BLAST && lab.tally) lab.tally.blast[s] = (lab.tally.blast[s] || 0) + 1;
    return { abort: true };                                                    // experiments need living bots
  });
});
Instance.OnPlayerDamage((ev) => { labGuard("hurt", () => { if (lab.tally && !lab.killing && Seats.isCrew(labSlotOf(ev.player))) lab.tally.crewHurt += ev.damage; }); });
const labOwner = (w) => { const p = w && labAlive(w) ? w.GetOwner() : undefined; return p instanceof CSPlayerPawn ? p : undefined; };
Instance.OnGunFire((ev) => {
  if (!lab.tally) return;
  labGuard("shot", () => {
    const T = lab.tally, p = labOwner(ev.weapon); T.fire++; if (!p || T.shots.length > 4000) return;
    const t = T.on, o = t && (t.real || (t.out && t.out.pose)), g = ev.weapon.GetClassName();
    T.shots.push({ slot: labSlotOf(p), at: Instance.GetGameTime(), from: p.GetEyePosition(), dir: TankCore.basis(p.GetEyeAngles()).f, gun: g, pose: o ? { pos: labScale(o.pos, 1), basis: o.basis } : null });
  });
});
Instance.OnBulletImpact((ev) => {
  labGuard("impact", () => {
    const q = labPart(ev.hitEntity), T = lab.tally, p = T ? labOwner(ev.weapon) : undefined;
    if (T && p && T.imps.length < 8000) T.imps.push({ slot: labSlotOf(p), at: Instance.GetGameTime(), pos: labScale(ev.position, 1), tank: q ? q.tank : null, part: q ? q.part : "", gun: ev.weapon.GetClassName() });
    if (!q) return;
    const k = q.tank.id + "_" + q.part; if (T) T.part[k] = (T.part[k] || 0) + 1;
    if (lab.dbg >= 1) labLog("impact " + k + " at " + Math.round(ev.position.x) + " " + Math.round(ev.position.y) + " " + Math.round(ev.position.z));
  });
});
