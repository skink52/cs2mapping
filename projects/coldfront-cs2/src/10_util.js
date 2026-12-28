// ------------------------------------------------------------------ 10_util: maths, entities, log, traces, damage, effects, module registry
// Vectors, entity cache, log, hurt and the effect pools come from monsoon's 10_util.js (39209ce5); the registry, the trace limit and the
// hitscan against boxes are new (plan sections 5.1, 5.3, 14).
/** @typedef {{ x: number, y: number, z: number }} V */
/** @typedef {{ pitch: number, yaw: number, roll: number }} A */
/** @typedef {{ f: V, l: V, u: V }} Bs */
/** @typedef {{ o: V, B: Bs, h: number[], key: string }} OBox */
const T = 2, CT = 3, TEAMS = [T, CT];
const D2R = Math.PI / 180, R2D = 180 / Math.PI;
const TEAM_NAME = CONFIG.TEAMS;
const sideOf = (team) => (team === T ? "e" : "w");                    // the letter of entity names and LAYOUT.bases
const teamOfSide = (s) => (s === "e" ? T : s === "w" ? CT : 0);
const otherTeam = (team) => (team === T ? CT : T);
const PARK_Z = LAYOUT.map.park_z, LOBBY_Z = LAYOUT.map.lobby_z, SKY_Z = LAYOUT.map.sky_z, DATUM = LAYOUT.datum || 0;
const BOUNDS = LAYOUT.map.bounds;

let TNOW = 0, TICK = 0;                          // game time read once per think; ticks since the script started
const now = () => Instance.GetGameTime();
const clock = typeof performance !== "undefined" && performance && typeof performance.now === "function" ? () => performance.now() : () => Date.now();
/** @type {any} */
const stats = { rounds: 0, ticks: 0, kills: {}, deaths: 0, captures: 0, capsBy: {}, results: [], bleed: { 2: 0, 3: 0 }, lost: { 2: 0, 3: 0 }, joins: 0, blocked: 0, errors: 0, perfLines: 0 };
const bump = (k, n) => { stats[k] = (stats[k] || 0) + (n === undefined ? 1 : n); };

function v3(x, y, z) { return { x, y, z }; }
function vadd(a, b, k) { return { x: a.x + b.x * k, y: a.y + b.y * k, z: a.z + b.z * k }; }
function vsub(a, b) { return { x: a.x - b.x, y: a.y - b.y, z: a.z - b.z }; }
function vscale(a, k) { return { x: a.x * k, y: a.y * k, z: a.z * k }; }
function vlen(a) { return Math.sqrt(a.x * a.x + a.y * a.y + a.z * a.z); }
function vnorm(a) { const l = vlen(a) || 1; return { x: a.x / l, y: a.y / l, z: a.z / l }; }
function vdot(a, b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
function dist2(a, b) { const dx = a.x - b.x, dy = a.y - b.y; return Math.sqrt(dx * dx + dy * dy); }
function dist3(a, b) { const dx = a.x - b.x, dy = a.y - b.y, dz = a.z - b.z; return Math.sqrt(dx * dx + dy * dy + dz * dz); }
function clampN(x, a, b) { return x < a ? a : x > b ? b : x; }
function wrap180(x) { return ((x + 180) % 360 + 360) % 360 - 180; }
function finiteV(a) { return !!a && Number.isFinite(a.x) && Number.isFinite(a.y) && Number.isFinite(a.z); }
function gauss() { let u = 0, v = 0; while (u === 0) u = Math.random(); while (v === 0) v = Math.random(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); }
function arr3(a) { return { x: a[0], y: a[1], z: a[2] || 0 }; }
// Source AngleVectors: forward / left / up of an entity with these angles (pitch + = nose down)
function angleBasis(ang) {
  const p = ang.pitch * D2R, y = ang.yaw * D2R, r = ang.roll * D2R;
  const sp = Math.sin(p), cp = Math.cos(p), sy = Math.sin(y), cy = Math.cos(y), sr = Math.sin(r), cr = Math.cos(r);
  return { f: v3(cp * cy, cp * sy, -sp), l: v3(sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, sr * cp), u: v3(cr * sp * cy + sr * sy, cr * sp * sy - sr * cy, cr * cp) };
}
function anglesFromBasis(f, l, u) { return { pitch: -Math.asin(clampN(f.z, -1, 1)) * R2D, yaw: Math.atan2(f.y, f.x) * R2D, roll: Math.atan2(l.z, u.z) * R2D }; }
function dirOf(ang) { const p = ang.pitch * D2R, y = ang.yaw * D2R, c = Math.cos(p); return { x: c * Math.cos(y), y: c * Math.sin(y), z: -Math.sin(p) }; }
function angOf(d) { return { pitch: -Math.asin(clampN(d.z, -1, 1)) * R2D, yaw: Math.atan2(d.y, d.x) * R2D, roll: 0 }; }
function local(pos, B, off) {       // off = [forward, left, up]
  return v3(pos.x + B.f.x * off[0] + B.l.x * off[1] + B.u.x * off[2], pos.y + B.f.y * off[0] + B.l.y * off[1] + B.u.y * off[2], pos.z + B.f.z * off[0] + B.l.z * off[1] + B.u.z * off[2]);
}
function toLocal(pos, B, w) { const d = vsub(w, pos); return [vdot(d, B.f), vdot(d, B.l), vdot(d, B.u)]; }
// the same rotation as a, written continuous with the angles sent last tick (no +180/-180 jumps)
function anglesNear(a, prev) {
  if (!prev || !Number.isFinite(prev.pitch) || !Number.isFinite(prev.yaw) || !Number.isFinite(prev.roll)) return a;
  return { pitch: prev.pitch + wrap180(a.pitch - prev.pitch), yaw: prev.yaw + wrap180(a.yaw - prev.yaw), roll: prev.roll + wrap180(a.roll - prev.roll) };
}
// a view direction held inside a cone round a centre yaw (pitch + = down)
function clampAim(eye, centreYaw, cone, up, down) {
  return { pitch: clampN(wrap180(eye.pitch), -up, down), yaw: centreYaw + clampN(wrap180(eye.yaw - centreYaw), -cone, cone), roll: 0 };
}
// distance along a ray (unit dir) at which it enters a sphere, or -1
function raySphere(s, dir, len, c, r) {
  const wx = c.x - s.x, wy = c.y - s.y, wz = c.z - s.z, t = wx * dir.x + wy * dir.y + wz * dir.z;
  if (t < 0 || t > len + r) return -1;
  const d2 = wx * wx + wy * wy + wz * wz - t * t;
  return d2 > r * r ? -1 : Math.max(0, t - Math.sqrt(r * r - d2));
}
function inPoly(poly, x, y) {
  let inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const a = poly[i], b = poly[j];
    if ((a[1] > y) !== (b[1] > y) && x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]) inside = !inside;
  }
  return inside;
}
function outOfMap(x, y, m) { return x < BOUNDS[0] - m || y < BOUNDS[1] - m || x > BOUNDS[2] + m || y > BOUNDS[3] + m; }
const baseOf = (team) => LAYOUT.bases[sideOf(team)];

// ------------------------------------------------------------------ console
function log(text) { Console.Log(CONFIG.TAG + text); }
const errAt = new Map();
function logErr(where, e) {                      // the same place at most once a minute
  stats.errors++;
  const t = now(), last = errAt.get(where);
  if (last !== undefined && t - last < 60) return;
  errAt.set(where, t); log("error in " + where + ": " + e + (e && e.stack ? " " + e.stack : ""));
}
const onceSaid = new Set();
function logOnce(key, text) { if (!onceSaid.has(key)) { onceSaid.add(key); log(text); } }
// everything said goes through the server console: `;` would end the command, `"` breaks the quoting, control characters have no business there
function say(text) { Console.ServerCommand("say " + String(text).replace(/[;"\x00-\x1f\x7f]/g, " ").slice(0, 200)); }
const sayQueue = []; let sayAt = 0;
function sayLater(text) { sayQueue.push(String(text)); while (sayQueue.length > CONFIG.CHAT.SAY_MAX) sayQueue.shift(); }
function tickSay() { if (sayQueue.length && TNOW >= sayAt) { sayAt = TNOW + CONFIG.CHAT.SAY_GAP; say(sayQueue.shift()); } }

// ------------------------------------------------------------------ module registry (plan 5.1)
/** @type {any[]} */
const mods = [];
/** @type {any} */
let modHooks = {};
let modT = 0, inThink = false;                  // events that come between two frames are nobody's milliseconds
/** @type {any} */
const modMs = {};                                // module -> script ms since the last perf line
function mod(m) { mods.push(m); modHooks = {}; }
const hasMod = (name) => mods.some((m) => m.name === name);
function hooksOf(hook) { return modHooks[hook] || (modHooks[hook] = mods.filter((m) => typeof m[hook] === "function").sort((a, b) => (a.order || 50) - (b.order || 50))); }
function lap(name) { if (!CONFIG.PERF.MODULES) return; const t = clock(); modMs[name] = (modMs[name] || 0) + (t - modT); modT = t; }
// one call per module that has the hook; a throwing one is logged with its name and the others still run
function runHook(hook, a, b, c) {
  const list = hooksOf(hook);
  for (let i = 0; i < list.length; i++) { const m = list[i]; try { m[hook](a, b, c); } catch (e) { logErr(m.name + "." + hook, e); } if (inThink && hook !== "foot" && hook !== "hud") lap(m.name); }
}
// the first answer that is not undefined / false wins
function askHook(hook, ev) {
  const list = hooksOf(hook);
  for (let i = 0; i < list.length; i++) { const m = list[i]; try { const r = m[hook](ev); if (r) return r; } catch (e) { logErr(m.name + "." + hook, e); } }
  return undefined;
}

// what flies: kinds and the list. 43_proj.js steps it; any file may put its kind in
/** @type {{ kind: { [name: string]: any }, list: any[], cap: { [name: string]: number }, seq: number }} */
const PJ = { kind: {}, list: [], cap: { shell: 6, rocket: 12, missile: 4, aa: 24, g25: 16, g40: 16, g105: 16 }, seq: 0 };

// ------------------------------------------------------------------ entities (cached per round: CS2 re-creates the map entities every round)
function live(e) { try { return e && e.IsValid() ? e : undefined; } catch (err) { return undefined; } }
const entCache = new Map(), missing = new Set();
function ent(name) {
  const c = entCache.get(name);
  if (c !== undefined) return c === null ? undefined : c;
  let e; try { const list = Entities.FindByName(name); e = list && list.length ? live(list[0]) : undefined; } catch (err) { e = undefined; }
  entCache.set(name, e || null);
  return e;
}
function need(name) { const e = ent(name); if (!e && !missing.has(name)) { missing.add(name); log("missing entity " + name); } return e; }
function fire(name, input, value, delay) {
  const e = ent(name); if (!e) return false;
  try { e.FireInput({ input, value, delay: delay || 0 }); return true; } catch (err) { entCache.delete(name); return false; }
}
function fireEnt(e, input, value, delay) { if (!e) return; try { e.FireInput({ input, value, delay: delay || 0 }); } catch (err) {} }
function parkPos(i) { return v3(CONFIG.PARK_XY.x + (i || 0) * 8, CONFIG.PARK_XY.y, PARK_Z); }
function parkEnt(e, i) { if (e) { try { e.Teleport({ position: parkPos(i), velocity: v3(0, 0, 0) }); } catch (err) {} } }

// ------------------------------------------------------------------ players
function toPawn(e) {
  if (!e) return undefined;
  try { if (typeof e.GetPlayerPawn === "function") return live(e.GetPlayerPawn()); } catch (err) {}
  try { if (typeof e.GetPlayerController === "function") return live(e); } catch (err) {}
  return undefined;
}
// a human who plays a bot's body (OnBotControl) has that pawn while it lives
function pawnOf(slot) {
  if (!(slot >= 0)) return undefined;
  const bc = botCtl.size ? botCtl.get(slot) : undefined; if (bc && live(bc.pawn)) return bc.pawn;
  const c = Instance.GetPlayerController(slot); try { return c ? live(c.GetPlayerPawn()) : undefined; } catch (e) { return undefined; }
}
function slotOfPawn(pawn) { try { const c = pawn.GetPlayerController(); return c ? c.GetPlayerSlot() : -1; } catch (e) { return -1; } }
function nameOf(slot) { const p = players.get(slot); if (p && p.name) return p.name; const c = Instance.GetPlayerController(slot); try { return c ? c.GetPlayerName() : "?"; } catch (e) { return "?"; } }
function isAlive(pawn) { try { return !!pawn && pawn.IsAlive(); } catch (e) { return false; } }
function eyeOf(pawn) { try { const e = pawn.GetEyeAngles(); if (e && Number.isFinite(e.pitch) && Number.isFinite(e.yaw)) return e; } catch (err) {} return { pitch: 0, yaw: 0, roll: 0 }; }

// ------------------------------------------------------------------ traces: counted, and limited to 40 a tick (plan section 14)
let traceTick = 0;
/** @type {any} */
const traceBy = {};
const NO_HIT = (end) => ({ didHit: false, fraction: 1, startedInSolid: false, end, normal: v3(0, 0, 1), hitEntity: undefined });
// kind: "proj" and "gun" always run; "cover", "exit", "guard", "ai", "use" return null when their share of the tick is used up: try again next tick
function trace(kind, cfg, shape) {
  const cap = CONFIG.TRACES.WAIT[kind];
  if (cap !== undefined && traceTick >= cap) { bump("traceWaits"); return null; }
  traceTick++; traceBy[kind] = (traceBy[kind] || 0) + 1;
  try {
    const r = shape === "sphere" ? Instance.TraceSphere(cfg) : shape === "player" ? Instance.TracePlayer(cfg) : shape === "box" ? Instance.TraceBox(cfg) : Instance.TraceLine(cfg);
    return r || NO_HIT(cfg.end);
  } catch (e) { logErr("trace " + kind, e); return NO_HIT(cfg.end); }
}
// solid things the script moves: { ent, v }. Only the hulls are; flying parts, wrecks and tubes have no collision on the map (docs/SCRIPT_PLAN.md 13).
// A trace is told of two at most, his own and the nearest on the way: three or more take the engine's slower path (point_script.d.ts, BaseTraceConfig)
/** @type {{ ent: any, v: any }[]} */
let hitIgnore = [];
const IGN_R = 200;
function ignoreFor(a, b, own) {
  let e1 = own || undefined, e2, t2 = 9; if (!hitIgnore.length) return e1; const dx = b.x - a.x, dy = b.y - a.y, L = dx * dx + dy * dy || 1;
  for (let i = 0; i < hitIgnore.length; i++) {
    const h = hitIgnore[i]; if (h.ent === own) continue; const q = h.v.pose.pos, t = clampN(((q.x - a.x) * dx + (q.y - a.y) * dy) / L, 0, 1), x = a.x + dx * t - q.x, y = a.y + dy * t - q.y;
    if (t < t2 && x * x + y * y < IGN_R * IGN_R) { t2 = t; e2 = h.ent; }
  }
  return e2 ? (e1 ? [e1, e2] : e2) : e1;
}
// ground height: the baked grid on tank ground, one trace elsewhere. zRef = a height at or above the floor that is meant
function groundZ(x, y, zRef) {
  const g = grOk ? grHeight(x, y) : NaN;
  if (Number.isFinite(g) && grSurf(x, y) < 5 && (zRef === undefined || Math.abs(g - zRef) < 60)) return g;
  const z0 = zRef === undefined ? SKY_Z - 50 : zRef + 40;
  const a = v3(x, y, z0), b = v3(x, y, z0 - 6000), tr = trace("gun", { start: a, end: b, ignoreEntity: ignoreFor(a, b), ignorePlayers: true });
  return tr && tr.didHit ? tr.end.z : DATUM;
}

// ------------------------------------------------------------------ damage (plan 5.3)
let dmgSrc = "";                                 // what deals script damage right now; "" = CS2's own weapons
let scriptHurting = 0;                           // > 0 inside hurt / scriptKill: only then may a seated man's damage count
function hurt(victim, damage, byPawn, type, src) {
  if (!(damage >= 1) || !victim) return;
  const was = dmgSrc; dmgSrc = src || was; scriptHurting++;
  try { victim.TakeDamage({ damage, damageTypes: type || CSDamageTypes.BULLET, attacker: byPawn || undefined, inflictor: byPawn || undefined }); } catch (e) {}
  scriptHurting--; dmgSrc = was;
}
function scriptKill(victim, byPawn, src) {
  if (!victim) return;
  const vp = players.get(slotOfPawn(victim)), was = dmgSrc; dmgSrc = src || "script"; scriptHurting++;
  if (vp) vp.scripted = true;
  try {
    victim.TakeDamage({ damage: 1000, damageTypes: CSDamageTypes.BLAST, damageFlags: CSDamageFlags.FORCE_DEATH | CSDamageFlags.IGNORE_ARMOR, attacker: byPawn || undefined, inflictor: byPawn || undefined });
  } catch (e) {}
  if (vp) vp.scripted = false;
  scriptHurting--; dmgSrc = was;
}
// whom to name as attacker: his pawn while he lives, else his controller (CS2 names nobody for a dead pawn). undefined after he left or changed side
function creditOf(slot, team) {
  const p = slot >= 0 ? players.get(slot) : undefined; if (!p || p.team !== team) return undefined;
  const w = pawnOf(slot); if (w && isAlive(w)) return w; return live(Instance.GetPlayerController(slot));
}
// the slot of an attacker, a pawn or a controller; -1 = no player
function slotOfEnt(e) { if (!e) return -1; try { if (typeof e.GetPlayerPawn === "function") return e.GetPlayerSlot(); if (typeof e.GetPlayerController === "function") return slotOfPawn(e); } catch (err) {} return -1; }

// ------------------------------------------------------------------ guns: heat and rate of fire, shared by every scripted machine gun
// G = { RPS, HEAT: s of fire until hot, COOL: s from hot to cold }. st from gunFresh(). True when a round leaves this tick
function gunFresh() { return { heat: 0, locked: false, next: 0, shots: 0 }; }
function gunTick(st, G, firing, dt) {
  if (st.locked && st.heat <= 0.25) st.locked = false;
  const can = firing && !st.locked;
  if (can) { st.heat = Math.min(1, st.heat + dt / G.HEAT); if (st.heat >= 1) st.locked = true; } else if (st.heat > 0) st.heat = Math.max(0, st.heat - dt / G.COOL);
  if (!can || TNOW < st.next) return false;
  st.next = Math.max(TNOW - 0.02, st.next) + 1 / G.RPS; st.shots++;
  return true;
}
function spreadDir(dir, s) { return s > 0 ? vnorm(v3(dir.x + gauss() * s, dir.y + gauss() * s, dir.z + gauss() * s)) : dir; }
// one hitscan round: world and men by trace, vehicles by box. o = { pos, dir, range, by (slot), team, dmg, src, ignore, veh: damage to a vehicle | 0, skip }
// returns the distance it flew
function hitscan(o) {
  const end = vadd(o.pos, o.dir, o.range), tr = glTrace("gun", { start: o.pos, end, ignoreEntity: ignoreFor(o.pos, end, o.ignore), traceHitboxes: true }, true);
  let d = tr && tr.didHit ? tr.fraction * o.range : o.range;
  if (d < o.range && tr.hitEntity) try { if (tr.hitEntity.GetEntityName().startsWith("cf_bike_")) d += 14; } catch (e) {}      // the bike's solid box lies round the men's boxes: on into it, as bkBullet does
 
  const vh = vehHit(o.pos, vadd(o.pos, o.dir, d), { team: 0, skip: o.skip, r: 0 });
  if (vh) { d *= vh.t; const K = vehDef(vh.v); if (K.shot) { K.shot(vh, o); return d; } if (o.veh > 0 && vehFoe(vh.v, o.team)) vehDamage(vh.v, o.veh, o.by, o.src, vh.point); return d; }
  const gh = gsHit(o.pos, vadd(o.pos, o.dir, d), TNOW, TNOW);
  if (gh) { if (o.air > 0) gsDamage(o.air, o.by, o.src); return d * gh.t; }
  if (tr && tr.didHit && tr.hitEntity) {
    const hp = toPawn(tr.hitEntity);
    if (hp && isAlive(hp) && hp.GetTeamNumber() !== o.team && !safeFrom(tr.end, o.src, o.team)) hurt(hp, o.dmg, creditOf(o.by, o.team), CSDamageTypes.BULLET, o.src);
  }
  return d;
}

// ------------------------------------------------------------------ effect pools
const fxAt = { boom: 0, muzzle: 0, tracer: 0 };
function fxPoint(pool, count, pos, ang) {
  const i = (fxAt[pool]++ % count) + 1, nm = "cf_fx_" + pool + "_" + i, e = need(nm); if (!e) return "";
  try { e.Teleport(ang ? { position: pos, angles: ang } : { position: pos }); } catch (err) { return ""; }
  fire(nm, "Stop"); fire(nm, "Start", undefined, 0.02);
  return nm;
}
function fxBoom(pos) { fxPoint("boom", CONFIG.POOL.BOOM, pos); }
function fxMuzzle(pos, ang) { if (SHED < 4 || (TICK & 1)) fxPoint("muzzle", CONFIG.POOL.MUZZLE, pos, ang); }
const tracers = [], tracerSize = [];
// size: how thick and long it grows on its way; at 1 it is under a pixel wide past 2,000 u (seen in CS2, 28 Dec: the gunner saw none of his own rounds)
function tracer(start, dir, len, size) {
  if (SHED >= 4 && (TICK & 1)) return;
  const i = (fxAt.tracer++ % CONFIG.POOL.TRACER) + 1, e = need("cf_fx_tracer_" + i); if (!e) return;
  for (let k = tracers.length - 1; k >= 0; k--) if (tracers[k].ent === e) tracers.splice(k, 1);
  const r = { ent: e, i, pos: vadd(start, dir, Math.min(45, len / 2)), dir, left: len - Math.min(45, len / 2), ang: angOf(dir), first: true, gone: 0, size: size || 1 };      // its tail starts at the muzzle
  tracerGrow(r); tracers.push(r);
}
function tracerGrow(r) {      // whole steps: a call only when it changes
  const k = Math.max(1, Math.min(r.size, Math.round(r.gone / 250 * 2) / 2)); if (tracerSize[r.i] === k) return;
  tracerSize[r.i] = k; try { r.ent.SetModelScale(k); } catch (err) {}
}
function tickTracers(dt) {
  for (let i = tracers.length - 1; i >= 0; i--) {
    const r = tracers[i], step = Math.min(r.left, CONFIG.TRACER_SPEED * dt);
    r.pos = vadd(r.pos, r.dir, step); r.left -= step; r.gone += step;
    if (r.left <= 0) { parkEnt(r.ent, r.i); tracers.splice(i, 1); continue; }
    try { if (r.first) { r.first = false; r.ent.Teleport({ position: r.pos, angles: r.ang }); } else { r.ent.Move({ position: r.pos }); if (r.size > 1) tracerGrow(r); } } catch (e) { tracers.splice(i, 1); }
  }
}
// round stings: a point_soundevent cf_snd_<event>; a missing one is skipped
function sting(event, delay) { if (CONFIG.PHASE.STINGS) fire("cf_snd_" + event, "StartSound", undefined, delay); }
