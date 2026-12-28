// The stand-in for CS2 that test/mock.mjs, bench.mjs and sim_balance.mjs share: a box world, men with a 32 u hull, strict engine calls,
// every call counted by kind and tick. It proves the script's logic, never that something works in the game ("simulated").
// Limits: men are pushed by nothing, physics props do not fall, bullets are a hit chance with a line of sight, rotated boxes are traced as
// boxes grown by the hull. Men do not collide: a man set down closer than 32 u to another one is a failure instead (gotcha g-500a05).
// What it is strict about because CS2 is: unknown trace keys, credit to a dead pawn, a long row of Teleports, inputs with a delay, the sky. AI-generated (Claude) for skink52. Ideas from mg_monsoon's test/mock.mjs (39209ce5).
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { buildScript, IMPORTS } from "../tools/build_script.mjs";
import { synth } from "./layout_synth.mjs";
import { MockPlugin } from "./mock_plugin.mjs";
export const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const DEG = Math.PI / 180, TICK = 1 / 64;
const IN = { NONE: 0, FORWARD: 1, BACK: 2, LEFT: 4, RIGHT: 8, WALK: 16, DUCK: 32, JUMP: 64, USE: 128, ATTACK: 256, ATTACK2: 512, RELOAD: 1024, SHOW_SCORES: 2048, LOOK_AT_WEAPON: 4096 };
const DT = { GENERIC: 0, CRUSH: 1, BULLET: 2, SLASH: 4, BURN: 8, VEHICLE: 16, FALL: 32, BLAST: 64, CLUB: 128, SHOCK: 256 };
const DF = { NONE: 0, SUPPRESS_HEALTH_CHANGES: 1, SUPPRESS_PHYSICS_FORCE: 2, SUPPRESS_EFFECTS: 4, PREVENT_DEATH: 8, FORCE_DEATH: 16, SUPPRESS_DAMAGE_MODIFICATION: 32, IGNORE_ARMOR: 64 };
export const KEY = IN;
const WEAPONS = new Set(["knife", "glock", "hkp2000", "p250", "galilar", "famas", "negev", "m249", "ssg08", "ak47", "m4a1", "m4a1_silencer", "awp", "g3sg1", "hegrenade", "smokegrenade", "molotov", "incgrenade", "healthshot", "nova", "xm1014", "sawedoff", "mag7", "ump45", "mp5sd", "mp9", "sg556", "taser"].map((x) => "weapon_" + x));
// inputs the script may fire, by class. Checked by hand against the FGD notes of the repo's docs; an unknown one is a failure
const INPUTS = {
  prop_dynamic: ["Skin", "SetBodyGroup", "TurnOn", "TurnOff", "SetIdleAnimationNotLooping", "SetAnimationNotLooping", "SetIdleAnimationLooping", "SetAnimationLooping", "SetPlaybackRate", "Enable", "Disable", "Color", "Alpha"],
  info_particle_system: ["Start", "Stop", "StopPlayEndCap", "DestroyImmediately", "SetControlPoint"], point_soundevent: ["StartSound", "StopSound", "PauseSound", "StartSoundOnSingleClient", "StopSoundOnSingleClient"],
  prop_physics_override: ["Skin"],                // core/base.fgd: BasePropPhysics < BaseAnimGraph2 < Studiomodel, which has the input Skin; not seen in the game yet
  info_map_parameters: ["FireWinCondition"], light_omni2: ["Enable", "Disable"],
};
const fin = (v) => !!v && Number.isFinite(v.x) && Number.isFinite(v.y) && Number.isFinite(v.z);
// the sound entities follow the script's own table, as the generator's will
const SOUNDS = new Function("const CONFIG = {};\n" + fs.readFileSync(path.join(ROOT, "src", "09_cfg_sound.js"), "utf8") + "\nreturn CONFIG.SOUND.EVENTS;")();
let SEQ = 0;

// what the tail of the built script hands to the tests
const OPTIONAL = ["laGive", "laDrop", "stow", "unstow", "equip", "stkTake", "tkAll", "tkAiDrive", "aaLead", "gsPose", "GS", "gsLog"];      // null when a stand-in part does not have them
const EXPORTS = ["CONFIG", "LAYOUT", "VERSION", "players", "roster", "rosterAt", "flags", "game", "stats", "srv", "mods", "mounts", "vehs", "crates", "PJ", "hqStat", "hqBytes", "perf", "HUD_RULES", "tracers", "prPts", "botCtl", "botTaken", "vehExits",
  "P", "inHeld", "inPressed", "hurt", "scriptKill", "safeFrom", "rifleFade", "vehHit", "vehSegBox", "vehEnter", "vehLeave", "vehSwap", "vehDamage", "vehKill", "vehRespawn", "pjFire", "prFind", "callGunship", "flagOpen", "ownTickets", "aiPickTarget", "trace", "hitscan", "modMs", "classKit", "deploy", "anglesFromBasis", "angleBasis", "toast", "resetRound", "endGame", "loseTicket", "mountTake", "hText", "hClass", "hSwap", "hqFlush", "skinItems", "stkAdd", "stkGrant", "stkTake", "hasToken", "drawVehicle", "stow", "unstow"];

/** @param {any} o { players, humans, seed, layout, boxes, ground, plugin: opts | null, fake: { file: text }, config(CONFIG), slowclient, nohud, nogrid, driver, load: s } */
const BOOLS = new Set(["mp_respawn_on_death_t", "mp_respawn_on_death_ct", "mp_ignore_round_win_conditions", "mp_halftime", "mp_match_can_clinch", "mp_death_drop_taser"]);      // CS2 said so, 23 Dec
export async function makeSim(o = {}) {
  const syn = o.layout ? { L: o.layout, boxes: o.boxes || [], ground: o.ground } : synth();
  const L = JSON.parse(JSON.stringify(syn.L)); if (o.nogrid) delete L.grid;
  const ground2 = syn.ground || (() => L.datum || 0), ground = (x, y, z) => (z < L.map.lobby_z + 800 ? L.map.lobby_z : ground2(x, y));
  if (!o.cache && L.models && L.models.tubes) o = { ...o, cache: Object.values(L.models.tubes).flatMap((t) => [t.rack, t.ground, t.round]) };      // the map's cf_cache props and pools hold them: make_addon.py checks that
  let seed = (o.seed || 1) >>> 0; const realRandom = Math.random;
  const rnd = () => { seed = (seed + 0x6D2B79F5) >>> 0; let t = seed; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  const sim = /** @type {any} */ ({ time: 100, tick: 0, fails: [], logs: [], cmds: [], says: [], L, ctls: [], world: new Map(), hud: new Map(), hudKept: new Map(), counts: {}, tickCounts: {}, perTick: [], traceMs: 0, engineMs: 0, thinkMs: [], hooks: {}, later: [], fires: {}, panelIds: new Set(), classIds: new Set(), rounds: 0, damageBy: {}, stop: false, resets: 0, loading: new Set(), handMs: 0, handMax: 0, downs: [], hudBytes: {}, hudTop: 0, running: new Set(), deaf: {}, warm: !!o.warmup, frozen: 0, lateSent: 0, hudLost: 0, removed: 0, setModels: 0 });
  const fail = (t) => { if (sim.fails.length < 60 && !sim.fails.includes(t)) sim.fails.push(t); };
  const C = (k) => { sim.tickCounts[k] = (sim.tickCounts[k] || 0) + 1; };
  const bad = (t) => { fail(t); throw new Error(t); };
  // cvars: what the server has. o.late = { at: s, every?: s, cvars } = a mode config that is executed after the map's script and again at every round
  sim.cvars = { mp_freezetime: 15, mp_team_intro_time: 6.5, mp_maxrounds: 24, mp_timelimit: 0, mp_halftime: 1, mp_match_can_clinch: 1, mp_roundtime: 5, mp_respawn_on_death_t: 0, mp_respawn_on_death_ct: 0, mp_ignore_round_win_conditions: 0, mp_death_drop_gun: 1, mp_solid_teammates: 1, mp_free_armor: 0, mp_buytime: 20, mp_taser_recharge_time: 30, mp_death_drop_taser: 1, mp_weapons_allow_zeus: 0 };

  // ------------------------------------------------------------ boxes: a grid of 96 u cells (a real town has over 1,000 boxes), and the traces against them
  const CELL = 96, cells = new Map(), all = syn.boxes.map((b) => { const a = b.yaw * DEG; return { ...b, c: Math.cos(a), s: Math.sin(a), hx: b.size[0] / 2, hy: b.size[1] / 2, R: Math.hypot(b.size[0], b.size[1]) / 2 }; });
  for (const b of all) for (let i = Math.floor((b.at[0] - b.R - 50) / CELL); i <= Math.floor((b.at[0] + b.R + 50) / CELL); i++) for (let j = Math.floor((b.at[1] - b.R - 50) / CELL); j <= Math.floor((b.at[1] + b.R + 50) / CELL); j++) { const dx = (i + 0.5) * CELL - b.at[0], dy = (j + 0.5) * CELL - b.at[1], pad = CELL * 0.71 + 50; if (Math.abs(dx * b.c + dy * b.s) > b.hx + pad || Math.abs(-dx * b.s + dy * b.c) > b.hy + pad) continue; const k = i * 4096 + j; const c = cells.get(k); if (c) c.push(b); else cells.set(k, [b]); }
  const near = (x, y) => cells.get(Math.floor(x / CELL) * 4096 + Math.floor(y / CELL)) || [];
  function segBox(b, p, d, ex, ez) {              // entry share of p -> p+d into the box grown by ex / ez, or null
    const ax = p.x - b.at[0], ay = p.y - b.at[1], x = ax * b.c + ay * b.s, y = -ax * b.s + ay * b.c, dx = d.x * b.c + d.y * b.s, dy = -d.x * b.s + d.y * b.c;
    let t0 = -1e9, t1 = 1, n = -1;
    for (const [q, v, lo, hi, k] of [[x, dx, -b.hx - ex, b.hx + ex, 0], [y, dy, -b.hy - ex, b.hy + ex, 1], [p.z, d.z, b.z0 - ez, b.z1, 2]]) {
      if (Math.abs(v) < 1e-9) { if (q <= lo || q >= hi) return null; continue; }
      let u = (lo - q) / v, w = (hi - q) / v; if (u > w) [u, w] = [w, u];
      if (u > t0) { t0 = u; n = k; } if (w < t1) t1 = w; if (t0 >= t1) return null;
    }
    return t1 <= 0 ? null : { t: Math.max(0, t0), inside: t0 < 0, n };
  }
  const freeAt = (x, y, z, r) => !near(x, y).some((b) => { const q = segBox(b, { x, y, z: z + 0.5 }, { x: 0, y: 0, z: 1e-6 }, r, 71); return !!q && z + 18 < b.z1; });
  function sweep(cfg, ex, ez, self) {
    const p = cfg.start, e = cfg.end || cfg.start, d = { x: e.x - p.x, y: e.y - p.y, z: e.z - p.z }, len = Math.hypot(d.x, d.y, d.z);
    const ign = new Set([].concat(cfg.ignoreEntity || [])); if (self) ign.add(self);
    let t = 1, hit = false, solid = false, ent = null, normal = { x: 0, y: 0, z: 1 };
    const take = (h, en) => { if (h && (h.t < t || (h.inside && !solid))) { t = h.t; hit = true; solid = solid || h.inside; ent = en; const m = Math.hypot(d.x, d.y) || 1; normal = h.n === 2 ? { x: 0, y: 0, z: 1 } : { x: -d.x / m, y: -d.y / m, z: 0 }; } };
    const seen = new Set(), steps = Math.max(1, Math.ceil(Math.hypot(d.x, d.y) / 64)); let stop = false;
    for (let i = 0; i <= steps && !stop; i++) {
      const f = i / steps, x = p.x + d.x * f, y = p.y + d.y * f;
      for (const b of near(x, y)) if (!seen.has(b)) { seen.add(b); take(segBox(b, p, d, ex, ez), sim.worldEnt); }
      if (hit && t < (i - 3) / steps) stop = true;
    }
    // the ground: walked in steps, then halved
    if (p.z < ground(p.x, p.y, p.z) - 1) { t = 0; hit = true; solid = true; ent = sim.worldEnt; }
    else { const n = Math.max(2, Math.min(60, Math.ceil(len / 60))); let a = 0; for (let i = 1; i <= n; i++) { const f = i / n * t, z = p.z + d.z * f; if (z < ground(p.x + d.x * f, p.y + d.y * f, z) - 0.01) { let lo = a, hi = f; for (let k = 0; k < 9; k++) { const m = (lo + hi) / 2, zz = p.z + d.z * m; if (zz < ground(p.x + d.x * m, p.y + d.y * m, zz) - 0.01) hi = m; else lo = m; } if (lo < t) { t = lo; hit = true; ent = sim.worldEnt; normal = { x: 0, y: 0, z: 1 }; } break; } a = f; } }
    const sky = L.map.sky_z; if (sky && p.z < sky && e.z > sky) { const q = (sky - p.z) / d.z; if (q < t) { t = q; hit = true; ent = sim.worldEnt; normal = { x: 0, y: 0, z: -1 }; } }
    for (const s of sim.solids) if (s.valid && !ign.has(s) && s.pos.z > L.map.lobby_z + 800) { const a = s.ang.yaw * DEG, S = s.solid; take(segBox({ at: [s.pos.x + Math.cos(a) * (S[4] || 0), s.pos.y + Math.sin(a) * (S[4] || 0)], c: Math.cos(a), s: Math.sin(a), hx: S[0], hy: S[1], z0: s.pos.z + S[2], z1: s.pos.z + S[3] }, p, d, ex, ez), s); }
    if (!cfg.ignorePlayers) for (const c of sim.ctls) { if (!c || c.gone || c.pawn.hp <= 0 || ign.has(c.pawn) || c.pawn.scale < 0.5) continue; const q = c.pawn.pos; if (Math.abs(q.x - p.x) > len + 40 || Math.abs(q.y - p.y) > len + 40) continue; take(segBox({ at: [q.x, q.y], c: 1, s: 0, hx: 16, hy: 16, z0: q.z, z1: q.z + 72 }, p, d, ex, ez), c.pawn); }
    return { didHit: hit, fraction: hit ? t : 1, startedInSolid: solid, end: { x: p.x + d.x * t, y: p.y + d.y * t, z: p.z + d.z * t }, normal, hitEntity: hit ? ent : undefined };
  }
  const timed = (fn) => { const t = performance.now(), r = fn(); sim.traceMs += performance.now() - t; return r; };
  sim.freeAt = freeAt; sim.sweep = sweep; sim.ground = ground;

  // ------------------------------------------------------------ entities
  const chkPos = (v, w) => { if (!fin(v) || Math.abs(v.x) > 16384 || Math.abs(v.y) > 16384 || Math.abs(v.z) > 16384) bad("bad position in " + w + " " + JSON.stringify(v)); };
  const chkAng = (a, w) => { if (!a || !Number.isFinite(a.pitch) || !Number.isFinite(a.yaw) || !Number.isFinite(a.roll)) bad("bad angles in " + w); };
  const strict = (obj, name) => new Proxy(obj, { get(t, k, r) { if (typeof k === "symbol" || k in t) return Reflect.get(t, k, r); fail("unknown member " + name + "." + String(k)); return undefined; } });
  class Ent {
    constructor(name, cls, pos, ang) { this.name = name; this.cls = cls; this.pos = { ...pos }; this.ang = { pitch: 0, yaw: 0, roll: 0, ...ang }; this.vel = { x: 0, y: 0, z: 0 }; this.valid = true; this.model = ""; this.scale = 1; this.movedAt = -1; this.pend = null; this.parent = undefined; this.solid = null; }
    use(k) { C(k); if (!this.valid) throw new Error("method on an invalid entity " + (this.name || this.cls)); }
    IsValid() { C("chk"); return this.valid; } GetAbsOrigin() { this.use("get"); return { ...this.pos }; } GetAbsAngles() { this.use("get"); return { ...this.ang }; } GetAbsVelocity() { this.use("get"); return { ...this.vel }; }
    GetClassName() { this.use("get"); return this.cls; } GetEntityName() { C("chk"); return this.name; } GetModelName() { this.use("get"); return this.model; } GetTeamNumber() { return 0; }
    SetModelScale(v) { this.use("set"); if (!(v > 0)) bad("bad scale " + v); this.scale = v; } SetModel(m) { this.use("set"); if (this.cls === "prop_dynamic" && !sim.models.has(m)) fail("SetModel to a model that is not loaded: " + m); this.model = m; sim.looks = (sim.looks || 0) + 1; }
    SetColor(c) { this.use("set"); if (!c || ![c.r, c.g, c.b].every(Number.isFinite)) bad("bad colour"); this.color = { ...c }; } SetParent(p) { this.use("set"); this.parent = p; } GetParent() { return this.parent; }
    put(o, w) { if (o.position) { chkPos(o.position, w); } if (o.angles) chkAng(o.angles, w); if (o.velocity && !fin(o.velocity)) bad("bad velocity in " + w); }
    // a thing that is set again with Teleport tick after tick stutters on every screen: that is Move's work
    row(o) { if (!o.position || !o.angles && !o.velocity && this.cls !== "player") return; if (this.tpAt === sim.tick) return; this.tpRow = this.tpAt === sim.tick - 1 ? (this.tpRow || 0) + 1 : 0; this.tpAt = sim.tick; if (this.tpRow > 8) fail("teleported " + this.tpRow + " ticks in a row: " + (this.name || this.cls)); }
    set(o) { if (o.position) this.pos = { ...o.position }; if (o.angles) this.ang = { ...o.angles }; if (o.velocity) this.vel = { ...o.velocity }; }
    Teleport(o) { this.use("move"); if (this.cls === "player" && o.position) this.lastBy = [sim.tick, "Teleport", (new Error().stack || "").split("\n").slice(2, 5).map((l) => l.trim().split(" ")[1]).join(" < "), o.position]; this.put(o, "Teleport " + (this.name || this.cls)); this.row(o); if (this.cls === "player" && o.position && Math.hypot(o.position.x - this.pos.x, o.position.y - this.pos.y, o.position.z - this.pos.z) > 60) { sim.downs.push(this); this.downBy = (new Error().stack || "").split("\n").slice(2, 6).map((l) => l.trim().split(" ")[1]).join(" < "); } this.set(o); }
    Move(o) { this.use("move"); if (this.cls === "player") this.lastBy = [sim.tick, "Move", (new Error().stack || "").split("\n").slice(2, 5).map((l) => l.trim().split(" ")[1]).join(" < "), o.position]; this.put(o, "Move " + (this.name || this.cls)); if (this.movedAt === sim.tick) fail("moved twice in one tick: " + this.name); this.movedAt = sim.tick; this.pend = o; sim.moves.push(this); }
    Remove() { this.use("set"); if (!this.spawned) fail("Remove on a map entity " + this.name); this.valid = false; sim.removed++; }
    FireInput(o) { this.use("fire"); const ok = INPUTS[this.cls]; if (!ok || !ok.includes(o.input)) { fail("input " + o.input + " at " + this.name + " (" + this.cls + ")"); return; } sim.fires[this.name + "." + o.input] = (sim.fires[this.name + "." + o.input] || 0) + 1; this.last = o;
      // CS2: a second Start does nothing, a Stop and a Start in one tick cancel out: counted in sim.deaf
      if (this.cls === "info_particle_system") { const run = () => { if (!this.valid) return; if (o.input === "Start") { if (sim.running.has(this)) sim.deaf[this.name] = (sim.deaf[this.name] || 0) + 1; else if (this.stopAt === sim.tick) sim.deaf[this.name] = (sim.deaf[this.name] || 0) + 1; else this.plays = (this.plays || 0) + 1; sim.running.add(this); } else { if (sim.running.has(this)) this.stopAt = sim.tick; sim.running.delete(this); } }; if (o.delay > 0) sim.at(o.delay, run); else run(); } }
  }
  class Hud extends Ent {
    go(slot, panel) {
      C("hud"); const c = sim.ctls[slot]; if (c && c.bot) bad("HUD call for a bot, " + panel); if (o.nohud) throw new Error("no HUD here");
      const N = o.hudCopies || 32, want = slot % N ? "cf_hud_" + (slot % N + 1) : "cf_hud"; if (this.name !== want) fail("slot " + slot + " written on " + this.name);
      if (panel) { sim.panelIds.add(panel); if (sim.contract && !sim.contract.has(panel)) fail("HUD panel not in the contract: " + panel); }
      const sec = Math.floor(sim.time), hb = sim.hudBytes[this.name] || (sim.hudBytes[this.name] = { sec, n: 0 }); if (hb.sec !== sec) { hb.sec = sec; hb.n = 0; } hb.n += 1; if (hb.n > sim.hudTop) sim.hudTop = hb.n;
      if (sim.loading.has(slot)) { sim.hudLost++; return null; }
      let m = sim.hud.get(slot); if (!m) sim.hud.set(slot, m = new Map()); return m;
    }
    // what the entity holds, as mg_monsoon read it from server.dll (26 Dec 2026): an entry stays until the map changes; a reset or a value of "off" keeps it. A text's letters go with a reset
    keep(slot, key, len) { let L = sim.hudKept.get(this.name); if (!L) sim.hudKept.set(this.name, L = { names: new Set(), cls: new Set(), txt: new Map() }); const [i, c] = key.split("#"); L.names.add("#" + i); if (c) { L.names.add("." + c); L.cls.add(slot + " " + key); } else L.txt.set(slot + " " + key, len); }
    SetHasClassForPlayer(slot, panel, cls, on = false) { this.keep(slot, panel + "#" + cls); if (typeof on !== "boolean" || !cls) bad("bad class call " + panel + " " + cls); sim.classIds.add(cls); const m = this.go(slot, panel); if (m) m.set(panel + "#" + cls, on); }
    SetDialogVariableStringForPlayer(slot, panel, n, v) { this.keep(slot, panel, v.length); if (n !== "t" || typeof v !== "string") bad("bad dialog variable " + panel); if (/undefined|NaN|\[object|null/.test(v)) fail("bad HUD text " + panel + ": " + v); if (v.length > 64) fail("HUD text too long " + panel + ": " + v); const m = this.go(slot, panel); if (m) m.set(panel + "$", v); }
    ResetForPlayer(slot) { const L = sim.hudKept.get(this.name); if (L) for (const k of L.txt.keys()) if (k.startsWith(slot + " ")) L.txt.set(k, 0); this.go(slot, ""); if (!sim.loading.has(slot)) sim.hud.set(slot, new Map()); }
  }
  sim.shows = (slot, panel, cls) => !!(sim.hud.get(slot) && sim.hud.get(slot).get(panel + "#" + (cls || "show")));
  sim.text = (slot, panel) => (sim.hud.get(slot) && sim.hud.get(slot).get(panel + "$")) || "";
  const cf = path.join(ROOT, "docs", "SCRIPT_HUD.md"); sim.contract = null;
  if (fs.existsSync(cf)) { const t = fs.readFileSync(cf, "utf8"), a = t.indexOf("HUD-CONTRACT-BEGIN"), b = t.indexOf("HUD-CONTRACT-END"); if (a >= 0 && b > a) sim.contract = new Set(t.slice(a, b).match(/cf_[a-z0-9_]+/g)); }
  // one that was dropped stays a valid thing on the ground until something removes it (inferred)
  class Weapon {
    constructor(n, owner) { this.n = n; this.owner = owner; this.clip = n === "weapon_negev" || n === "weapon_m249" ? 100 : 30; this.max = 90; this.reserve = 90; this.born = sim.time; }
    /* seen in CS2: in the hand only in the tick of the hand-out */ SetModel(m) { C("set"); if (!sim.models.has(m)) fail("SetModel to a model that is not loaded: " + m); if (sim.time !== this.born) fail("a gun's model after the hand-out: nobody sees it in the hand"); this.model = m; }
    /* as CS2: an MP5-SD in the hand is a "weapon_mp7" */ GetClassName() { C("get"); return this.n === "weapon_mp5sd" ? "weapon_mp7" : this.n; } GetOwner() { C("chk"); return this.owner; } IsValid() { C("chk"); return !this.gone; } GetData() { return { GetMaxReserveAmmo: () => this.max, GetName: () => this.n }; }
    FireInput(o) { C("set"); if (o.input !== "Skin" || ![0, 1, 2, 3].includes(o.value)) bad("weapon input " + o.input + " " + o.value); this.skin = o.value; }
    GetClipAmmo() { C("get"); return this.clip; } GetReserveAmmo() { C("get"); return this.reserve; }
    SetClipAmmo(v) { C("set"); if (!Number.isInteger(v) || v < 0) bad("bad clip " + v); this.clip = v; } SetReserveAmmo(v) { C("set"); if (!Number.isInteger(v) || v < 0) bad("bad reserve " + v); this.reserve = v; }
    Remove() { C("set"); this.gone = true; const o = this.owner; o.weapons = o.weapons.filter((x) => x !== this); if (o.active === this) o.active = null; }
  }
  class Cam extends Ent {
    constructor(p) { super("", "camera", p.pos); this.p = p; this.mode = 0; }
    SetMode(m) { this.use("cam"); if (![0, 1, 2, 3].includes(m)) bad("bad camera mode " + m); this.mode = m; } GetMode() { return this.mode; } GetPlayer() { return this.p; }
    SetFollowConfig(c) { this.use("cam"); if (!c.followEntity || !c.followEntity.IsValid()) bad("camera follows nothing"); this.follow = c; }
  }
  class Pawn extends Ent {
    constructor(ctl) { super("", "player", { x: 0, y: 0, z: 0 }); this.ctl = ctl; this.hp = 100; this.armor = 0; this.weapons = []; this.active = null; this.keys = 0; this.mt = 2; this.eye = { pitch: 0, yaw: 0, roll: 0 }; this.model = ctl.team === 2 ? "agents/t.vmdl" : "agents/ct.vmdl"; this.born = sim.time; }
    GetPlayerController() { C("chk"); return this.driver || this.ctl; } GetOriginalPlayerController() { return this.ctl; } GetTeamNumber() { this.use("get"); return this.ctl.team; } IsAlive() { this.use("get"); return this.hp > 0; }
    GetHealth() { this.use("get"); return this.hp; } GetMaxHealth() { this.use("get"); return 100; } SetHealth(v) { this.use("set"); if (!Number.isInteger(v)) bad("SetHealth " + v); this.hp = v; } SetArmor(v) { this.use("set"); this.armor = v; } SetHasHelmet() { this.use("set"); }
    IsInputPressed(b) { this.use("key"); if (b & (b - 1)) bad("masked IsInputPressed " + b); return (this.keys & b) !== 0; } WasInputJustPressed() { bad("WasInputJustPressed is not used here"); }
    SetEyeAngles(a) { this.use("set"); chkAng(a, "eye"); this.eye = { ...a }; } GetEyeAngles() { this.use("get"); return { ...this.eye }; } GetEyePosition() { this.use("get"); return { x: this.pos.x, y: this.pos.y, z: this.pos.z + 64 }; }
    SetMoveType(m) { this.use("set"); if (![0, 2].includes(m)) bad("bad move type " + m); this.mt = m; } IsDucked() { this.use("get"); return !!(this.keys & IN.DUCK); } IsCrouched() { return this.IsDucked(); }
    SetModel(m) { this.use("set"); if (this.hp <= 0) fail("SetModel on a dead pawn"); if (!sim.pluginSets && sim.time - this.born < 0.2 - 1e-6) fail("SetModel in the first 0.2 s"); if (!sim.models.has(m)) fail("SetModel to a model that is not loaded: " + m); this.model = m; sim.setModels++; }
    IsScoped() { C("chk"); return !!this.scoped; }
    GetCustomCamera() { this.use("cam"); return this.cam || (this.cam = new Cam(this)); }
    DestroyWeapons() { this.use("weapon"); for (const w of this.weapons) w.gone = true; this.weapons = []; this.active = null; } DestroyWeapon(w) { this.use("weapon"); if (this.weapons.includes(w)) w.gone = true; this.weapons = this.weapons.filter((x) => x !== w); if (this.active === w) this.active = this.weapons[0] || null; }
    GiveNamedItem(n, dep) { this.use("weapon"); if (!WEAPONS.has(n)) bad("unknown weapon " + n); if (this.weapons.some((w) => w.n === n)) bad("duplicate weapon " + n); const w = new Weapon(n, this); this.weapons.push(w); if (dep || !this.active) this.active = w; }
    FindWeaponBySlot(q) { this.use("weapon"); return this.weapons.find((w) => (/knife|bayonet|taser/.test(w.n) ? 2 : /grenade|molotov/.test(w.n) ? 3 : /healthshot/.test(w.n) ? 5 : /glock|hkp|p250|cz75|usp|deagle|revolver|elite|fiveseven|tec9/.test(w.n) ? 1 : 0) === q); } FindWeapon(n) { this.use("weapon"); return this.weapons.find((w) => (w.n === "weapon_mp5sd" ? "weapon_mp7" : w.n) === n); } GetActiveWeapon() { this.use("get"); return this.active || undefined; } SwitchToWeapon(w) { if (this.weapons.includes(w)) this.active = w; }
    TakeDamage(d) {
      this.use("damage"); for (const k of ["attacker", "inflictor"]) if (d[k] instanceof Pawn && (d[k].hp <= 0 || !d[k].valid)) fail("a dead pawn as " + k + ": CS2 names nobody then"); if (!(d.damage > 0)) bad("bad damage " + d.damage); if (this.hp <= 0) return 0;
      let dmg = d.damage; const ev = { player: this, damage: dmg, damageTypes: d.damageTypes || 0, damageFlags: d.damageFlags || 0, hitGroup: 0, attacker: d.attacker, inflictor: d.inflictor, weapon: d.weapon };
      const r = sim.hooks.OnModifyPlayerDamage && sim.hooks.OnModifyPlayerDamage(ev); if (r && r.abort) { C("blocked"); return 0; } if (r && r.damage !== undefined) dmg = r.damage;
      sim.hooks.OnPlayerDamage && sim.hooks.OnPlayerDamage({ ...ev, damage: dmg }); this.hp -= Math.round(dmg); if ((d.damageFlags || 0) & DF.FORCE_DEATH) this.hp = 0;
      if (this.hp <= 0) { this.hp = 0; sim.hooks.OnPlayerKill && sim.hooks.OnPlayerKill({ player: this, attacker: d.attacker, inflictor: d.inflictor, weapon: d.weapon }); sim.plugin && sim.plugin.death(this.ctl.slot); const c = this.ctl, h = this.driver; if (h) sim.at(2, () => { if (sim.ctls[h.slot] === h && h.ctrl === this) sim.spawn(h); }); sim.at(2, () => { if (sim.ctls[c.slot] === c && c.pawn === this) sim.spawn(c); }); }
      return dmg;
    }
  }
  class Ctl extends Ent {
    constructor(slot, team, bot, name) { super("", "cs_player_controller", { x: 0, y: 0, z: 0 }); this.slot = slot; this.team = team; this.bot = bot; this.name2 = name || (bot ? "bot" : "man") + slot + "_" + (++sim.names); this.pawn = new Pawn(this); this.drv = {}; }
    GetPlayerSlot() { C("chk"); return this.slot; } GetPlayerPawn() { C("ctl"); return this.gone ? undefined : this.ctrl || this.pawn; } IsBot() { C("ctl"); return this.bot; } GetPlayerName() { C("ctl"); return this.name2; } IsConnected() { C("ctl"); return !this.gone; }
    GetTeamNumber() { return this.team; } IsControllingBot() { return !!this.ctrl; } GetControlledBotPawn() { return this.ctrl; }
  }
  sim.names = 0; sim.moves = []; sim.solids = []; sim.worldEnt = new Ent("world", "worldent", { x: 0, y: 0, z: 0 });

  // ------------------------------------------------------------ the map's entities, by the names of plan section 13
  function entities() {
    const out = [], P = L.map.park_z, add = (n, c, pos, yaw, x) => out.push({ n, c, pos, yaw: yaw || 0, ...x }), park = [0, 0, P];
    add("cf_script", "point_script", park); for (let i = 1; i <= (o.hudCopies || 32); i++) add(i > 1 ? "cf_hud_" + i : "cf_hud", "custom_hud_layout", park); add("cf_params", "info_map_parameters", park);
    for (const s of ["w", "e"]) { L.bases[s].spawns.forEach((q, i) => add("cf_spawn_" + s + "_" + (i + 1), "info_target", q, q[3])); L.bases[s].lobby.forEach((q, i) => add("cf_lobby_" + s + "_" + (i + 1), "info_target", q, q[3])); }
    for (const f of L.flags) { add("cf_flag_" + f.id, "info_target", f.pos); add("cf_pole_" + f.id, "prop_dynamic", f.pole || f.pos); f.spawns.forEach((q, i) => add("cf_flagspawn_" + f.id + "_" + (i + 1), "info_target", q, q[3])); }
    for (const t of L.tanks || []) { const n = "cf_tank_" + t.id; add(n + "_hull", "prop_physics_override", t.at, t.yaw, { solid: [150, 73, 0, 62] }); for (const k of ["_turret", "_barrel", "_roof_mg", "_track_l", "_track_r"]) add(n + k, "prop_dynamic", t.at, t.yaw); add(n + "_wreck", "prop_dynamic", park, 0, { solid: [150, 73, 0, 62] }); if (!o.noburn) { for (const k of ["_thin", "_dark", "_burn", "_death"]) add(n + k, "info_particle_system", park); add(n + "_fire", "point_soundevent", park); } add(n + "_cam", "info_target", t.at); add(n + "_dust", "info_particle_system", park); add(n + "_snd", "point_soundevent", t.at); }
    if (!o.nobikes) for (const b of L.bikes || []) { const n = "cf_bike_" + b.id[0] + "_" + b.id[1]; for (const k of ["_body", "_fork", "_wheel_f", "_wheel_r", "_rig_d", "_rig_p", "_fig_d", "_fig_p", "_hit", ...(o.nostand ? [] : ["_stand"])]) add(n + k, "prop_dynamic", park, 0, k === "_hit" ? { solid: [20, 9, 32, 74, -16] } : k === "_body" ? { solid: [40, 9, 6, 38] } : {}); add(n + "_cam", "info_target", park); add(n + "_smoke", "info_particle_system", park); add(n + "_snd", "point_soundevent", park); }
    for (const s of ["w", "e"]) { for (const k of ["_body", "_prop1", "_prop2", "_prop3", "_prop4", "_guns", "_gun_40", "_gun_105", "_station", "_wreck_tail", "_wreck_wing", "_wreck_engine"]) add("cf_gunship_" + s + k, "prop_dynamic", park); }
    add("cf_gunship_cam", "info_target", park); add("cf_gunship_smoke", "info_particle_system", park); add("cf_gunship_fire", "info_particle_system", park); for (let i = 1; i <= 6; i++) add("cf_gunship_flare_" + i, "info_particle_system", park);
    (L.aa || []).forEach((a, i) => { for (const k of ["_base", "_mount", "_guns", "_belt"]) add("cf_aa_" + (i + 1) + k, "prop_dynamic", a.at, a.yaw); add("cf_aa_" + (i + 1) + "_lamp", "light_omni2", a.at); });
    for (const r of L.racks || []) { add("cf_rack_" + r.id, "prop_dynamic", r.at, r.yaw); for (let i = 1; i <= 3; i++) add("cf_rack_" + r.id + "_t" + i, "prop_dynamic", r.at, r.yaw); }
    const K = L.pools; for (const [n, c, m] of [["shell", "prop_dynamic", K.shell], ["rocket", "prop_dynamic", K.rocket], ["missile", "prop_dynamic", K.missile], ["pickup", "prop_dynamic", K.pickup], ["mine", "prop_dynamic", K.mine], ["fx_boom", "info_particle_system", K.boom], ["fx_smoke", "info_particle_system", K.smoke], ["fx_muzzle", "info_particle_system", K.muzzle], ["fx_tracer", "prop_dynamic", K.tracer]]) for (let i = 1; i <= m; i++) { add("cf_" + n + "_" + i, c, park); if (n === "rocket" || n === "missile" || (n === "shell" && !o.noshotfx)) add("cf_" + n + "_" + i + "_trail", "info_particle_system", park); }
    if (!o.noshotfx) { for (const s of ["w", "e"]) for (let i = 1; i <= 2; i++) add("cf_fx_shot_" + s + "_" + i, "info_particle_system", park); for (let i = 1; i <= 4; i++) { add("cf_fx_shotdust_" + i, "info_particle_system", park); if (!o.nopave) add("cf_fx_shotpave_" + i, "info_particle_system", park); } }      // noshotfx: a map from before 24 Dec; nopave: without the paving dust
    if (!o.notorch) for (let i = 1; i <= 4; i++) { add("cf_fx_torch_" + i, "info_particle_system", park); add("cf_torch_" + i + "_snd", "point_soundevent", park); }      // notorch: a map from before 24 Dec
    for (const e of ["prep", "go", "last", "cap_e", "cap_w", "win_e", "win_w", "draw"]) add("cf_snd_" + e, "point_soundevent", park);
    for (const [e, q] of Object.entries(SOUNDS)) { add("cf_snd_" + e, "point_soundevent", park); for (let i = 1; i <= q.pool; i++) add("cf_snd3d_" + e + "_" + i, "point_soundevent", park); }
    (o.cache || []).forEach((m, i) => m && add("cf_cache_" + (i + 1), "prop_dynamic", park, 0, { model: m }));
    return out;
  }
  const defs = entities(); sim.entityCount = defs.length;
  sim.makeWorld = () => {
    for (const e of sim.world.values()) e.valid = false; sim.world.clear(); sim.solids = []; sim.running.clear(); sim.hud.clear(); sim.models = new Set((o.cache || []).concat("agents/t.vmdl", "agents/ct.vmdl"));
    for (const d of defs) { const e = new (d.c === "custom_hud_layout" ? Hud : Ent)(d.n, d.c, { x: d.pos[0], y: d.pos[1], z: d.pos[2] }, { yaw: d.yaw }); e.model = d.model || ""; if (d.solid) { e.solid = d.solid; sim.solids.push(e); } sim.world.set(d.n, e); }
  };
  sim.makeWorld();

  // ------------------------------------------------------------ players
  sim.at = (dt, fn) => sim.later.push({ t: sim.time + dt, fn });
  sim.spawn = (c) => {
    if (sim.ctls[c.slot] !== c || c.gone || c.spec) return; if (c.ctrl) { c.ctrl.driver = undefined; c.ctrl = undefined; sim.hooks.OnBotControl && sim.hooks.OnBotControl({ controller: c }); }
    c.pawn.valid = false; c.pawn = new Pawn(c); const l = L.bases[c.team === 2 ? "e" : "w"].lobby, q = l[c.slot % l.length]; c.pawn.pos = { x: q[0], y: q[1] + 3, z: q[2] }; c.drv = {}; sim.resets++;
    sim.plugin && sim.plugin.spawned(c.slot); sim.hooks.OnPlayerReset && sim.hooks.OnPlayerReset({ player: c.pawn });
  };
  sim.join = (slot, bot, team, name, load) => {
    const c = new Ctl(slot, team || (slot % 2 ? 3 : 2), bot, name); sim.ctls[slot] = c; sim.hooks.OnPlayerConnect && sim.hooks.OnPlayerConnect({ player: c });
    const up = () => { sim.loading.delete(slot); if (sim.ctls[slot] === c) sim.hooks.OnPlayerActivate && sim.hooks.OnPlayerActivate({ player: c }); };
    if (load > 0 && !bot) { sim.loading.add(slot); sim.at(load, up); } else up();
    sim.spawn(c); return c;
  };
  sim.leave = (slot, silent) => { const c = sim.ctls[slot]; if (!c) return; c.gone = true; if (c.ctrl) c.ctrl.driver = undefined; const h = c.pawn.driver; if (h) sim.at(2, () => { if (sim.ctls[h.slot] === h && h.ctrl === c.pawn) sim.spawn(h); }); c.pawn.valid = false; sim.loading.delete(slot); sim.hud.delete(slot); sim.plugin && sim.plugin.leave(slot); if (silent) sim.at(3, () => { if (sim.ctls[slot] === c) sim.ctls[slot] = undefined; }); else { sim.ctls[slot] = undefined; sim.hooks.OnPlayerDisconnect && sim.hooks.OnPlayerDisconnect({ playerSlot: slot }); } };
  sim.team = (slot, team) => { const c = sim.ctls[slot], old = c.team; if (c.pawn.hp > 0) { c.pawn.hp = 0; sim.hooks.OnPlayerKill && sim.hooks.OnPlayerKill({ player: c.pawn }); } c.team = team; sim.hooks.OnPlayerTeamChanged && sim.hooks.OnPlayerTeamChanged({ player: c.pawn, oldTeam: old }); sim.at(1, () => sim.spawn(c)); };
  sim.takeover = (hs, bs) => { const h = sim.ctls[hs], b = sim.ctls[bs]; h.ctrl = b.pawn; b.pawn.driver = h; sim.hooks.OnBotControl && sim.hooks.OnBotControl({ controller: h }); };
  sim.chat = (slot, text) => sim.hooks.OnPlayerChat && sim.hooks.OnPlayerChat({ player: sim.ctls[slot], text, team: 0 });
  sim.men = () => sim.ctls.filter((c) => c && !c.gone && c.pawn.hp > 0);
  sim.key = (slot, bits, secs) => { const c = sim.ctls[slot]; c.drv.hold = bits; c.drv.holdTill = sim.time + secs; };
  sim.newEnt = (name, cls) => new Ent(name, cls, { x: 0, y: 0, z: 0 });      // a thing of another addon: only an input names it
  sim.put = (slot, x, y, z) => { const p = sim.ctls[slot].pawn; p.pos = { x, y, z: z === undefined ? ground(x, y, 0) + 1 : z }; p.vel = { x: 0, y: 0, z: 0 }; };

  // ------------------------------------------------------------ the API object. Deprecated and unknown names are failures
  const ev = {}; for (const n of ["OnActivate", "OnRoundStart", "OnRoundEnd", "OnPlayerReset", "OnPlayerConnect", "OnPlayerActivate", "OnPlayerDisconnect", "OnPlayerTeamChanged", "OnBotControl", "OnPlayerKill", "OnPlayerDamage", "OnModifyPlayerDamage", "OnPlayerChat", "OnGunFire", "OnBulletImpact", "OnWeaponDrop", "OnKnifeAttack", "OnGrenadeThrow"]) ev[n] = (cb) => { if (sim.hooks[n]) fail("registered twice: " + n); sim.hooks[n] = (e) => { if (sim.inScript) return cb(e); sim.inScript = true; const tr = sim.traceMs, t = performance.now(); try { return cb(e); } finally { const ms = performance.now() - t - (sim.traceMs - tr); sim.inScript = false; sim.handMs += ms; if (ms > sim.handMax) sim.handMax = ms; } }; };
  sim.inputs = {}; let think = null; sim.nextThink = 0;
  const KEYS = { line: ["start", "end", "ignoreEntity", "ignorePlayers", "traceHitboxes"], player: ["start", "end", "player", "isDucked"] }; KEYS.sphere = KEYS.line.concat("radius"); KEYS.box = KEYS.line.concat("mins", "maxs");
  const chkTrace = (c, kind) => { for (const k of Object.keys(c)) if (!KEYS[kind].includes(k)) fail("Trace" + kind + " does not know " + k); if (Array.isArray(c.ignoreEntity) && c.ignoreEntity.length > 2) fail("a trace that ignores " + c.ignoreEntity.length + " entities takes the slow way"); if (!fin(c.start) || (c.end && !fin(c.end))) bad("bad trace"); for (const e of [].concat(c.ignoreEntity || [])) if (!(e instanceof Ent)) bad("bad ignoreEntity"); C("trace"); };
  const api = {
    Instance: strict({ ...ev, OnScriptInput: (n, cb) => { sim.inputs[n] = cb; }, OnScriptReload: (c) => { sim.reloadCb = c; }, SetThink: (f) => { if (think) fail("Think registered twice"); think = f; }, SetNextThink: (t) => { C("sys"); if (!Number.isFinite(t)) bad("bad next think"); sim.nextThink = t; }, GetGameTime: () => { C("sys"); return sim.time; },
      GetPlayerController: (s) => { C("ctl"); if (!(s >= 0 && s < 64)) bad("bad slot " + s); return sim.ctls[s]; }, GetAllPlayerControllers: () => sim.ctls.filter((c) => c && !c.gone), IsDedicatedServer: () => true,
      TraceLine: (c) => { chkTrace(c, "line"); return timed(() => sweep(c, 0, 0)); }, TraceSphere: (c) => { chkTrace(c, "sphere"); if (!(c.radius > 0)) bad("bad radius"); return timed(() => sweep(c, c.radius, c.radius)); }, TraceBox: (c) => { chkTrace(c, "box"); return timed(() => sweep(c, c.maxs.x, c.maxs.z)); },
      TracePlayer: (c) => { chkTrace(c, "player"); if (!(c.player instanceof Pawn)) bad("TracePlayer without a player"); return timed(() => sweep(c, 16, 72, c.player)); } }, "Instance"),
    Entities: strict({ FindByName: (n) => { C("find"); const e = sim.world.get(n); return e ? [e] : []; }, FindByClass: (c) => { C("find"); return [...sim.world.values()].filter((e) => e.cls === c && e.valid).concat(sim.mail.filter((e) => e.valid && c === "info_target")); }, Spawn: (l) => l.map((k) => { C("find"); if (!sim.models.has(k.model)) bad("spawn with a model that is not loaded"); const e = new Ent(k.targetname, k.classname, k.origin, k.angles); e.spawned = true; e.model = k.model; return e; }) }, "Entities"),
    Console: strict({ GetConvarNumber: (n) => { C("sys"); if (BOOLS.has(n)) fail("GetConvarNumber on a boolean convar: " + n); return sim.cvars[n]; }, GetConvarString: (n) => { C("sys"); return sim.cvars[n] === undefined ? undefined : String(sim.cvars[n]); }, GetConvarBoolean: (n) => { C("sys"); if (!BOOLS.has(n)) fail("GetConvarBoolean on a number convar: " + n); return sim.cvars[n] === undefined ? undefined : !!sim.cvars[n]; }, RegisterCheatCommand: (n, cb) => { (sim.typed = sim.typed || {})[n] = cb; }, Log: (t) => { sim.logs.push(sim.time.toFixed(1) + " " + t); if (o.echo) console.log(t); }, ServerCommand: (t) => { C("cmd"); if (/[;"\n]/.test(t)) fail("bad server command " + t); if (sim.plugin && sim.plugin.line(t)) return; if (/^echo cf_evt -?\d+ [a-z]+/.test(t)) { if (t.length >= 400) fail("line too long: " + t.slice(0, 80)); return; } if (t.startsWith("say ")) { sim.says.push(t.slice(4)); return; } if (!/^(mp_|bot_)[a-z_0-9]+( \S+)?$/.test(t)) fail("server command not allowed: " + t); sim.cmds.push(t); const [cv, val] = t.split(" "); if (val !== undefined && Number.isFinite(+val)) sim.cvars[cv] = +val; } }, "Console"),
    GameRules: strict({ TerminateRound: (r, d) => { sim.ends = (sim.ends || 0) + 1; sim.lastReason = r; if (!o.norestart) sim.at(d + 4, () => sim.newRound()); }, SetRoundRemainingTime: () => {}, GetTeamScore: (t) => (sim.score || {})[t] || 0, AddTeamScore: (t, n) => { sim.score = sim.score || { 2: 0, 3: 0 }; sim.score[t] += n; }, IsWarmupPeriod: () => { C("sys"); return sim.warm; }, EndWarmup: () => { C("sys"); if (!sim.warm) return; sim.warm = false; sim.warmEnds = (sim.warmEnds || 0) + 1; sim.at(0.1, () => sim.newRound()); }, IsFreezePeriod: () => sim.time < sim.frozen, IsTeamIntroPeriod: () => false }, "GameRules"),
    CSInputs: IN, CSMoveType: { NONE: 0, WALK: 2 }, CSDamageTypes: DT, CSDamageFlags: DF, CSGearSlot: { INVALID: -1, RIFLE: 0, PISTOL: 1, KNIFE: 2, GRENADES: 3, C4: 4, BOOSTS: 5 }, CSRoundEndReason: { DRAW: 2, CTS_WIN: 8, TERRORISTS_WIN: 9 }, CustomCameraMode: { DISABLED: 0, CONTROLLED: 1, CONTROLLED_POSITION: 2, FOLLOW_POSITION: 3 },
  };
  const late = o.late || null; sim.lateCfg = () => { if (!late) return; Object.assign(sim.cvars, late.cvars); sim.lateSent++; };
  sim.newRound = () => { sim.rounds++; if (late && late.rounds) sim.lateCfg(); sim.frozen = sim.time + (sim.cvars.mp_freezetime || 0); sim.introTill = sim.cvars.mp_team_intro_time ? sim.time + sim.cvars.mp_team_intro_time : 0; sim.makeWorld(); sim.hooks.OnRoundStart && sim.hooks.OnRoundStart({}); for (const c of sim.ctls) if (c && !c.gone) sim.spawn(c); };

  // ------------------------------------------------------------ the plugin's stand-in
  sim.mail = [];
  if (o.plugin) sim.plugin = new MockPlugin({ now: () => sim.time, ctl: (s) => sim.ctls[s] && !sim.ctls[s].gone ? sim.ctls[s] : null, input: (n, d) => sim.inputs[n] && sim.inputs[n](d), makeEnt: (n, hide) => { const e = new Ent(n, "info_target", { x: 0, y: 0, z: 0 }); if (!hide) sim.mail.push(e); return e; }, setModel: (p, m) => { sim.pluginSets = true; sim.models.add(m); p.SetModel(m); sim.pluginSets = false; }, log: () => {} }, o.plugin);

  // ------------------------------------------------------------ the script
  const b = process.env.CF_SCRIPT ? { text: fs.readFileSync(process.env.CF_SCRIPT, "utf8"), stubbed: [] } : buildScript({ layout: L, hud: {}, replace: o.fake });      // CF_SCRIPT: a finished script of the same layout (create/test/hud64.mjs)
  const id = "s" + (++SEQ) + "_" + process.pid; globalThis.__cfEngines = globalThis.__cfEngines || {}; globalThis.__cfEngines[id] = api;
  const text = b.text.replace(/^import .*$/m, "const { " + IMPORTS.join(", ") + " } = globalThis.__cfEngines[" + JSON.stringify(id) + "];") + "\nexport const __cf = { " + EXPORTS.filter((n) => n !== "x").join(", ") + ", get SHED() { return SHED; }, set SHED(v) { SHED = v; }, get gsNow() { return gsNow; }, get TNOW() { return TNOW; }, get TICK() { return TICK; }, get traceTick() { return traceTick; }" + OPTIONAL.map((n) => ", get " + n + "() { return typeof " + n + " === \"undefined\" ? null : " + n + "; }").join("") + " };\n";
  const dir = path.join(ROOT, "out"); fs.mkdirSync(dir, { recursive: true }); const file = path.join(dir, "_run_" + id + ".mjs"); fs.writeFileSync(file, text);
  Math.random = rnd;
  try { sim.D = (await import(pathToFileURL(file).href)).__cf; } finally { if (!o.keep) fs.unlinkSync(file); }
  sim.stubbed = b.stubbed; const D = sim.D;
  if (o.config) o.config(D.CONFIG);

  // ------------------------------------------------------------ the way for walking men: distance fields over 64 u cells (16 on a real layout, whose doors are narrow and stand at an angle), one for each goal
  const NC = o.layout ? 16 : 64, NR = o.layout ? 16.6 : 22, [x0, y0, x1, y1] = L.map.bounds, NX = Math.ceil((x1 - x0) / NC), NY = Math.ceil((y1 - y0) / NC), open = new Uint8Array(NX * NY), fields = new Map();
  for (let j = 0; j < NY; j++) for (let i = 0; i < NX; i++) open[j * NX + i] = freeAt(x0 + (i + 0.5) * NC, y0 + (j + 0.5) * NC, ground(x0 + (i + 0.5) * NC, y0 + (j + 0.5) * NC, 0), NR) ? 1 : 0;
  // bit k: a man can walk from the neighbour k into this cell (no edge over 18 u to climb and no corner in the way)
  const DIRS = [[1, 0], [-1, 0], [0, 1], [0, -1]], step4 = new Uint8Array(NX * NY).fill(15);
  if (o.layout) for (let j = 0; j < NY; j++) for (let i = 0; i < NX; i++) if (open[j * NX + i]) for (let k = 0; k < 4; k++) { const x = x0 + (i + 0.5) * NC, y = y0 + (j + 0.5) * NC; let z = ground(x, y, 0); for (let q = 1; q <= 4; q++) { const ax = x + DIRS[k][0] * q * NC / 4, ay = y + DIRS[k][1] * q * NC / 4, w = ground(ax, ay, 0); if (z - w > 18 || (q < 4 && !freeAt(ax, ay, w, 16.6))) { step4[j * NX + i] &= ~(1 << k); break; } z = w; } }
  const cellOf = (x, y) => Math.max(0, Math.min(NX - 1, Math.floor((x - x0) / NC))) + NX * Math.max(0, Math.min(NY - 1, Math.floor((y - y0) / NC)));
  // a goal inside a wall or a machine: the nearest open cell that is part of the big net
  let net = null; const nearOpen = (c) => {
    if (!net) { net = new Uint8Array(NX * NY); const b = cellOf(L.bases.w.spawns[0][0], L.bases.w.spawns[0][1]), q = [b]; net[b] = 1; for (let h = 0; h < q.length; h++) for (let k = 0; k < 4; k++) { const n = q[h] + DIRS[k][0] + DIRS[k][1] * NX; if (n >= 0 && n < net.length && open[n] && !net[n] && (step4[q[h]] >> k & 1)) { net[n] = 1; q.push(n); } } }
    const cx = c % NX, cy = (c / NX) | 0; let best = c, bd = 1e9; for (let a = -16; a <= 16; a++) for (let e = -16; e <= 16; e++) { const n = (cy + a) * NX + cx + e; if (cx + e >= 0 && cx + e < NX && n >= 0 && n < net.length && net[n] && a * a + e * e < bd) { bd = a * a + e * e; best = n; } } return best;
  };
  // where men stand at a flag of a real layout: up to 14 places in its circle that can be reached
  const stands = new Map(), standAt = (f) => { let l = stands.get(f.id); if (!l) { l = []; for (let i = 0; i < 60 && l.length < 14; i++) { const r = Math.sqrt(rnd()) * f.r * 0.9, a = rnd() * 6.283, c = cellOf(f.pos.x + Math.cos(a) * r, f.pos.y + Math.sin(a) * r); if (nearOpen(c) !== c) continue; const x = x0 + (c % NX + 0.5) * NC, y = y0 + (((c / NX) | 0) + 0.5) * NC; if (Math.abs(ground(x, y, 0) - f.pos.z) < 120) l.push({ x, y }); } if (!l.length) l.push({ x: f.pos.x, y: f.pos.y }); stands.set(f.id, l); } return l[(rnd() * l.length) | 0]; };
  function field(x, y) {
    let s = cellOf(x, y); if (o.layout) s = nearOpen(s);      // an open cell nobody can reach (between a pole and a machine) will not do either
    if (fields.has(s)) return fields.get(s);
    const d = new Float32Array(NX * NY).fill(1e9), q = [s]; d[s] = 0;
    for (let h = 0; h < q.length; h++) { const c = q[h], cx = c % NX, cy = (c / NX) | 0; for (let k = 0; k < 4; k++) { if (!(step4[c] >> k & 1)) continue; const nx = cx + DIRS[k][0], ny = cy + DIRS[k][1]; if (nx < 0 || ny < 0 || nx >= NX || ny >= NY) continue; const n = ny * NX + nx; if (open[n] && d[n] > d[c] + 1) { d[n] = d[c] + 1; q.push(n); } } }
    if (fields.size > 110) fields.delete(fields.keys().next().value); fields.set(s, d); return d;
  }
  sim.walk = (a, b) => field(b.x, b.y)[cellOf(a.x, a.y)] * NC;      // u to walk (along the grid's axes: up to 40 % too long)
  function wayTo(p, gx, gy) {
    const f = field(gx, gy), c = cellOf(p.x, p.y), cx = c % NX, cy = (c / NX) | 0; let best = c, bd = f[c];
    for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) { const nx = cx + a, ny = cy + b; if (nx < 0 || ny < 0 || nx >= NX || ny >= NY) continue; const n = ny * NX + nx; if (a && b && (!open[cy * NX + nx] || !open[ny * NX + cx])) continue; if (f[n] < bd - 1e-3) { bd = f[n]; best = n; } }
    return best === c ? { x: gx, y: gy } : { x: x0 + (best % NX + 0.5) * NC, y: y0 + (((best / NX) | 0) + 0.5) * NC };
  }
  sim.see = (a, b) => { const p = { x: a.x, y: a.y, z: a.z + 60 }; return !sweep({ start: p, end: { x: b.x, y: b.y, z: b.z + 45 }, ignorePlayers: true }, 0, 0).didHit; };
  const inLobby = (p) => p.pos.z < L.map.lobby_z + 800;
  sim.inLobby = (slot) => inLobby(sim.ctls[slot].pawn);

  // one man: in the briefing room he presses keys; outside he walks to a flag, fights, uses what he passes
  const BUSY = { fight: o.fight === undefined ? 1 : o.fight };
  function drive(c) {
    const p = c.pawn, d = c.drv, t = sim.time; p.keys = 0;
    if (d.holdTill > t) p.keys |= d.hold;
    if (p.ctl !== c && !c.ctrl) return;
    if (o.still || c.still || t < sim.frozen && o.late) return;
    const rec = D.players.get(c.slot);
    if (inLobby(p)) { if (!c.bot && ((sim.tick + c.slot * 7) % 90) < 4) p.keys |= [IN.ATTACK, IN.ATTACK2, IN.RELOAD, IN.LOOK_AT_WEAPON][(c.slot + ((sim.tick / 90) | 0)) & 3]; return; }
    const seated = p.mt === 0; if (seated) { if (c.seatDrive) c.seatDrive(c, p, t); else if (!c.bot && !(d.holdTill > t)) { p.eye = { pitch: -20 + 15 * Math.sin(t), yaw: p.eye.yaw + 0.5, roll: 0 }; if ((t * 2 | 0) % 3) p.keys |= IN.ATTACK; if ((t + c.slot) % 25 < 0.05) p.keys |= IN.USE; } return; }
    if (!d.goal || t > d.goalAt) {
      d.goalAt = t + 6 + rnd() * 6; const A = D.flags.filter((f) => f.active); let best = null, bs = 1e9;
      if (c.bot && rec && rec.goal && rnd() < 0.7) best = A.find((f) => f.id === rec.goal && f.owner !== c.team);
      if (!best) for (const f of A) { const s = field(f.pos.x, f.pos.y)[cellOf(p.pos.x, p.pos.y)] * NC * (0.6 + rnd() * 0.8) + (f.owner === c.team ? (f.prog > 0 ? 300 : 3500) : 0); if (s < bs) { bs = s; best = f; } }
      d.goal = best ? { x: best.pos.x + (rnd() - 0.5) * best.r, y: best.pos.y + (rnd() - 0.5) * best.r, f: best } : { x: 0, y: 0 };
      if (o.layout && best) { const q = standAt(best); d.goal.x = q.x; d.goal.y = q.y; } else if (!freeAt(d.goal.x, d.goal.y, ground(d.goal.x, d.goal.y, 0), 20)) { d.goal.x = best.pos.x; d.goal.y = best.pos.y; }
    }
    if (((sim.tick + c.slot * 3) & 31) === 0) {
      d.foe = null; let bd = 1500; for (const q of sim.ctls) if (q && !q.gone && q.team !== c.team && q.pawn.hp > 0 && !inLobby(q.pawn) && q.pawn.scale > 0.5) { const s = Math.hypot(q.pawn.pos.x - p.pos.x, q.pawn.pos.y - p.pos.y); if (s < bd) { bd = s; d.foe = q; d.fd = s; } }
      if (d.foe && !sim.see(p.pos, d.foe.pawn.pos)) d.foe = null;
    }
    const foe = d.foe && !d.foe.gone && d.foe.pawn.valid && d.foe.pawn.hp > 0 ? d.foe : null;
    if (foe) p.eye = { pitch: 0, yaw: Math.atan2(foe.pawn.pos.y - p.pos.y, foe.pawn.pos.x - p.pos.x) / DEG, roll: 0 };
    if (foe && BUSY.fight && t > (d.shotAt || 0) && p.active && p.weapons.includes(p.active) && !/knife|grenade|health/.test(p.active.n) && !(rec && rec.held)) {
      const w = p.active; d.shotAt = t + 0.12 + (rnd() < 0.2 ? 0.8 : 0); if (w.clip <= 0) { if (w.reserve > 0) { const n = Math.min(30, w.reserve); w.reserve -= n; w.clip = n; d.shotAt = t + 2.5; } } else {
        w.clip--; sim.hooks.OnGunFire && sim.hooks.OnGunFire({ weapon: w });
        if (rnd() < 0.10 * BUSY.fight * Math.min(1, 700 / Math.max(200, d.fd))) foe.pawn.TakeDamage({ damage: 24 + rnd() * 12, damageTypes: DT.BULLET, attacker: p, inflictor: p, weapon: w });
        else if (sim.hooks.OnBulletImpact && rnd() < 0.3) sim.hooks.OnBulletImpact({ weapon: w, position: { ...foe.pawn.pos }, hitEntity: sim.worldEnt });
      }
    }
    // things on his way: a key now and then
    if (!c.bot && rec) { const near = rec.pt; if (near && (sim.tick + c.slot * 11) % 200 < 3) p.keys |= IN.USE; const K = rec.stk; if ((sim.tick + c.slot * 17) % (K.token ? 260 : 700) < (K.token ? 40 : 3)) p.keys |= IN.LOOK_AT_WEAPON;      // the gunship is called with a hold
      if (D.GS && D.GS.want === c.slot && t > d.goalAt - 5) { const own = D.flags.filter((f) => f.owner === c.team).sort((a, b) => Math.hypot(a.pos.x - p.pos.x, a.pos.y - p.pos.y) - Math.hypot(b.pos.x - p.pos.x, b.pos.y - p.pos.y))[0], at = own ? own.pos : { x: L.bases[c.team === 2 ? "e" : "w"].at[0], y: L.bases[c.team === 2 ? "e" : "w"].at[1] }; d.goal = { x: at.x, y: at.y }; d.goalAt = t + 10; } }
    const far = Math.hypot(d.goal.x - p.pos.x, d.goal.y - p.pos.y), slow = foe && d.fd < 700 ? 0.35 : 1;
    if (far > 30 && !(d.holdTill > t && d.hold & IN.USE)) { const w = wayTo(p.pos, d.goal.x, d.goal.y), m = Math.hypot(w.x - p.pos.x, w.y - p.pos.y) || 1, v = 215 * slow; p.vel.x = (w.x - p.pos.x) / m * v; p.vel.y = (w.y - p.pos.y) / m * v; p.keys |= IN.FORWARD; if (!foe) p.eye.yaw = Math.atan2(p.vel.y, p.vel.x) / DEG; } else { p.vel.x = 0; p.vel.y = 0; if (c.slot % 8 === 6 || c.slot % 8 === 7) p.keys |= IN.DUCK; }
  }
  // walking with a 32 u hull: along walls, up steps of 18, falling
  function physics(p) {
    if (p.mt === 0 || p.hp <= 0) return; const dt = TICK, step = (nx, ny) => { const g = ground(nx, ny, p.pos.z); return g - p.pos.z <= 18.5 && freeAt(nx, ny, p.pos.z, 16) ? g : null; };
    let nx = p.pos.x + p.vel.x * dt, ny = p.pos.y + p.vel.y * dt, g = step(nx, ny);
    if (g === null) { g = step(nx, p.pos.y); if (g !== null) ny = p.pos.y; else { g = step(p.pos.x, ny); if (g !== null) nx = p.pos.x; else { nx = p.pos.x; ny = p.pos.y; g = ground(nx, ny, p.pos.z);
      const v = Math.hypot(p.vel.x, p.vel.y); if (o.layout && v > 60) { const k = p.side || 1, ax = nx - p.vel.y / v * 3 * k, ay = ny + p.vel.x / v * 3 * k, h = step(ax, ay); if (h !== null) { nx = ax; ny = ay; g = h; } else p.side = -k; } } } }      // round the corner of a turned box
    p.pos.x = nx; p.pos.y = ny; if (p.pos.z > g + 2) { p.vel.z -= 800 * dt; p.pos.z = Math.max(g, p.pos.z + p.vel.z * dt); } else { p.pos.z = g; p.vel.z = 0; }
  }
  sim.checkMen = () => { for (const c of sim.men()) { const p = c.pawn; if (inLobby(p) || p.mt === 0 || c.noCheck) continue; if (!freeAt(p.pos.x, p.pos.y, p.pos.z, 14)) fail("a man is inside a wall: slot " + c.slot + " at " + Math.round(p.pos.x) + " " + Math.round(p.pos.y) + (p.lastBy ? ", put there " + (sim.tick - p.lastBy[0]) + " ticks ago by " + JSON.stringify(p.lastBy.slice(1)) : "")); } };
  // one tick: engine, plugin, men, script
  sim.step = () => {
    sim.tick++; sim.time += TICK; for (const m of sim.mail) if (m.dieAt < sim.time) m.valid = false; if (sim.mail.length > 40) sim.mail = sim.mail.filter((m) => m.valid);
    for (let i = sim.later.length - 1; i >= 0; i--) if (sim.time >= sim.later[i].t) sim.later.splice(i, 1)[0].fn();
    if (sim.plugin) sim.plugin.tick();
    for (const c of sim.ctls) if (c && !c.gone && c.pawn.hp > 0) { drive(c); physics(c.pawn); }
    if (o.onTick) o.onTick(sim);
    if (think && sim.time >= sim.nextThink) { const tr = sim.traceMs, t = performance.now(); sim.inScript = true; try { think(); } finally { sim.inScript = false; } sim.thinkMs.push(performance.now() - t - (sim.traceMs - tr) + sim.handMs); sim.handMs = 0; }
    for (const e of sim.moves) { if (e.valid && e.pend) { e.set(e.pend); } e.pend = null; } sim.moves.length = 0;
    if (sim.downs.length) { for (const w of new Set(sim.downs)) { if (!w.valid || w.hp <= 0 || w.mt === 0 || w.ctl.noCheck || inLobby(w)) continue; for (const c of sim.men()) { const q = c.ctrl || c.pawn; if (q === w || q.mt === 0 || q.scale < 0.5 || inLobby(q)) continue; if (Math.abs(q.pos.x - w.pos.x) < 31 && Math.abs(q.pos.y - w.pos.y) < 31 && Math.abs(q.pos.z - w.pos.z) < 71) { sim.stacked = (sim.stacked || 0) + 1; if (!o.stackOk) fail("set down on another man: slot " + w.ctl.slot + " on " + c.slot + ", by " + w.downBy); } } } sim.downs.length = 0; }
    if (sim.tick % 32 === 0) for (const e of sim.running) if (e.valid && /_trail$/.test(e.name)) { const own = sim.world.get(e.name.slice(0, -6)); if (own && own.pos.z < L.map.park_z + 200) fail("a trail runs on a parked prop: " + e.name); }
    let n = 0; for (const k in sim.tickCounts) { const v = sim.tickCounts[k]; if (k !== "blocked") n += v; sim.counts[k] = (sim.counts[k] || 0) + v; }
    const tc = sim.tickCounts; sim.perTick.push([n, tc.trace || 0, tc.hud || 0]); if (o.keepCounts) sim.countLog = (sim.countLog || []).concat(tc); sim.tickCounts = {};
    if ((sim.tick & 7) === 0) sim.checkMen();
  };
  sim.run = (secs, until) => { const end = sim.time + secs; while (sim.time < end - 1e-9) { sim.step(); if (until && until()) return true; } return !until; };
  sim.start = () => { sim.hooks.OnActivate && sim.hooks.OnActivate({}); if (late) sim.at(late.at || 0, () => sim.lateCfg()); sim.newRound(); };
  sim.fill = (n, humans) => { for (let s = 0; s < n; s++) sim.join(s, s >= (humans === undefined ? n : humans), 0, undefined, o.slowclient ? 6 : 0); };
  sim.reload = () => { const m = JSON.parse(JSON.stringify(sim.reloadCb.before())); sim.reloadCb.after(m); return m; };
  sim.zero = () => { sim.thinkMs = []; sim.perTick = []; sim.counts = {}; };
  sim.done = () => { if (D.stats.errors) fail("the script logged " + D.stats.errors + " errors: " + sim.logs.filter((l) => /error in/.test(l)).slice(0, 3).join(" | ").slice(0, 900)); Math.random = realRandom; delete globalThis.__cfEngines[id]; return sim.fails; };
  sim.fail = fail;
  return sim;
}
export const pct = (a, q) => { const s = a.slice().sort((x, y) => x - y); return s[Math.min(s.length - 1, Math.floor(s.length * q))] || 0; };
export const mean = (a) => a.reduce((x, y) => x + y, 0) / Math.max(1, a.length);
export function ledger(sim) {
  const c = sim.perTick, w = sim.thinkMs; const col = (i) => c.map((x) => x[i]);
  return { ms: +pct(w, 0.5).toFixed(3), p95: +pct(w, 0.95).toFixed(3), max: +pct(w, 1).toFixed(1), hand: +sim.handMax.toFixed(1), calls: Math.round(mean(col(0))), callsMax: pct(col(0), 1), traces: +mean(col(1)).toFixed(1), tracesMax: pct(col(1), 1), hud: +mean(col(2)).toFixed(1), hudMax: pct(col(2), 1), ticks: c.length, by: Object.fromEntries(Object.entries(sim.counts).map(([k, v]) => [k, +(v / c.length).toFixed(1)])) };
}
