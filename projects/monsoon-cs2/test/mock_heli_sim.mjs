// Helicopter sim-model checks (overhaul 1, heli track; docs/HELI_SIM.md). Builds the script (tools/build_script.mjs), runs it against a
// small stand-in engine (flat ground at z 0, every named entity present) and drives src/30_heli.js directly: flight model, velHold,
// cockpit camera, sights, gun convergence, rockets, the held gunner weapon. test/mock.mjs stays the whole-game test.
//
// usage: node test/mock_heli_sim.mjs [verbose=1] [only=<scenario name part>]
// Exits 1 when a check fails. "simulated" only: feel, camera smoothness and the sight's FOV can only be judged in CS2.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { build } from '../tools/build_script.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const opt = Object.fromEntries(process.argv.slice(2).filter((a) => a.includes('=')).map((a) => a.split('=')));
const VERBOSE = opt.verbose === '1';
let time = 0;
const fin = (v) => v && Number.isFinite(v.x) && Number.isFinite(v.y) && Number.isFinite(v.z);
let groundZ = () => 0;                                        // the stand-in terrain (a scenario may change it)

// ------------------------------------------------------------------ stand-in engine
class Ent {
  constructor(name, cls, pos) { this.name = name; this.cls = cls; this.pos = { ...pos }; this.ang = { pitch: 0, yaw: 0, roll: 0 }; this.valid = true; this.parent = undefined; this.inputs = []; }
  IsValid() { return this.valid; } GetAbsOrigin() { return { ...this.pos }; } GetAbsAngles() { return { ...this.ang }; } GetAbsVelocity() { return { x: 0, y: 0, z: 0 }; }
  GetClassName() { return this.cls; } GetEntityName() { return this.name; } GetModelName() { return ''; }
  Teleport(o) { if (o.position) { if (!fin(o.position)) throw new Error('bad Teleport ' + this.name); this.pos = { ...o.position }; } if (o.angles) this.ang = { ...o.angles }; }
  Move(o) { this.Teleport(o); this.moves = (this.moves || 0) + 1; }
  SetParent(p) { this.parent = p; } GetParent() { return this.parent; }
  FireInput(o) { this.inputs.push(o.input); (this.fired || (this.fired = [])).push([o.input, o.value]); } SetModelScale(s) { this.scale = s; } GetTeamNumber() { return 0; }
}
class Weapon { constructor(n) { this.n = n; this.clip = 30; this.reserve = 90; this.removed = false; } GetClassName() { return this.n; } SetClipAmmo(v) { this.clip = v; } SetReserveAmmo(v) { this.reserve = v; } IsValid() { return !this.removed; } Remove() { this.removed = true; } }
class Cam extends Ent { constructor(pawn) { super('', 'camera', pawn.pos); this.mode = 0; this.parent = pawn; } SetMode(m) { this.mode = m; } GetMode() { return this.mode; } SetFollowConfig(c) { this.follow = c; } }
class Pawn extends Ent {
  constructor(ctl) { super('', 'player', { x: 0, y: 0, z: 0 }); this.ctl = ctl; this.keys = 0; this.eye = { pitch: 0, yaw: 0, roll: 0 }; this.weapons = []; this.active = null; this.mt = 2; }
  GetPlayerController() { return this.ctl; } GetTeamNumber() { return this.ctl.team; } IsAlive() { return true; }
  IsInputPressed(b) { return (this.keys & b) !== 0; } WasInputJustPressed() { return false; }
  GetEyeAngles() { return { ...this.eye }; } SetEyeAngles(a) { this.eye = { ...a }; } GetEyePosition() { return { x: this.pos.x, y: this.pos.y, z: this.pos.z + 64 }; }
  GetCustomCamera() { return this.cam || (this.cam = new Cam(this)); } SetMoveType(m) { this.mt = m; } GetMoveType() { return this.mt; } GetGroundEntity() { return undefined; }
  DestroyWeapons() { this.weapons = []; this.active = null; } DestroyWeapon(w) { this.weapons = this.weapons.filter((x) => x !== w); if (this.active === w) this.active = null; }
  GiveNamedItem(n, dep) { if (this.weapons.find((w) => w.n === n)) throw new Error('duplicate ' + n); const w = new Weapon(n); this.weapons.push(w); if (dep || !this.active) this.active = w; }
  FindWeapon(n) { return this.weapons.find((w) => w.n === n); } GetActiveWeapon() { return this.active || undefined; }
  SwitchToWeapon(w) { if (this.weapons.includes(w)) this.active = w; }
  // G: CS2 drops the weapon into the world and fires OnWeaponDrop
  DropWeapon(w) { this.weapons = this.weapons.filter((x) => x !== w); if (this.active === w) this.active = this.weapons[0] || null; if (hookDrop) hookDrop({ weapon: w, dropper: this }); }
  TakeDamage() { return 0; } SetArmor() {} SetHasHelmet() {} GetModelName() { return 'agents/x.vmdl'; } SetModel() {}
}
class Ctl { constructor(slot, team, bot) { this.slot = slot; this.team = team; this.bot = bot; this.pawn = new Pawn(this); }
  GetPlayerSlot() { return this.slot; } GetPlayerPawn() { return this.pawn; } IsBot() { return this.bot; } GetPlayerName() { return 'p' + this.slot; } GetTeamNumber() { return this.team; } IsConnected() { return true; } IsValid() { return true; } }
const world = new Map(), ctls = [];
let traces = 0, lastRound = null;
function traceLine(o) {
  traces++;
  if (!fin(o.start) || !fin(o.end)) throw new Error('bad trace');
  if (o.traceHitboxes) lastRound = { start: { ...o.start }, end: { ...o.end } };      // (a gun's round: 10_util hitscan)
  const d = { x: o.end.x - o.start.x, y: o.end.y - o.start.y, z: o.end.z - o.start.z };
  let f = 1;
  if (o.start.z < groundZ(o.start.x, o.start.y)) f = 0;
  else {
    const steps = 48;
    for (let i = 1; i <= steps; i++) {
      const t = i / steps;
      if (o.start.z + d.z * t < groundZ(o.start.x + d.x * t, o.start.y + d.y * t)) {
        let lo = (i - 1) / steps, hi = t;
        for (let k = 0; k < 12; k++) { const m = (lo + hi) / 2; if (o.start.z + d.z * m < groundZ(o.start.x + d.x * m, o.start.y + d.y * m)) hi = m; else lo = m; }
        f = lo; break;
      }
    }
  }
  return { didHit: f < 1, fraction: f, end: { x: o.start.x + d.x * f, y: o.start.y + d.y * f, z: o.start.z + d.z * f }, normal: { x: 0, y: 0, z: 1 }, hitEntity: f < 1 ? world.get('__world') : undefined, startedInSolid: f === 0 };
}
const L = JSON.parse(fs.readFileSync(path.join(root, 'out/layout.json'), 'utf8'));
const padPos = (name) => {           // mv_pad_<t|ct>_<n> and the helicopters on them: far apart on flat ground
  const m = /_(t|ct)_(\d)$/.exec(name); if (!m) return { x: 0, y: 0, z: 0 };
  return { x: (m[1] === 't' ? -1 : 1) * 3000, y: (+m[2] - 2) * 2500, z: 0 };
};
// (PT9) the pads the layout has (2 a side from the PT9 layout, 3 on older ones): pad props past that count are missing, as in the map
const padsIn = { t: (L.t.pads || []).length || 3, ct: (L.ct.pads || []).length || 3 };
const padMissing = (name) => { const m = /^mv_(pad|heli|rotor|tail|wreck)_(t|ct)_(\d)$/.exec(name); return !!m && +m[3] > padsIn[m[2]]; };
function entFor(name) {
  if (!world.has(name)) {
    let pos = { x: 0, y: 0, z: -4000 };
    if (/^mv_(pad|heli)_(t|ct)_\d$/.test(name)) pos = padPos(name);
    world.set(name, new Ent(name, name.startsWith('mv_heli_') ? 'prop_dynamic' : 'info_target', pos));
  }
  return world.get(name);
}
world.set('__world', new Ent('world', 'worldent', { x: 0, y: 0, z: 0 }));
const noop = () => {};
let hookDrop = null;
const Instance = {
  OnWeaponDrop: (f) => { hookDrop = f; },
  GetGameTime: () => time, SetThink: noop, SetNextThink: noop, OnActivate: noop, OnRoundStart: noop, OnPlayerReset: noop, OnPlayerDisconnect: noop,
  OnPlayerKill: noop, OnPlayerChat: noop, OnBulletImpact: noop, OnModifyPlayerDamage: noop, OnPlayerDamage: noop, OnGunFire: noop, OnScriptReload: noop,
  OnPlayerActivate: noop, OnBotControl: noop, OnScriptInput: noop, GetPlayerController: (s) => ctls[s], TraceLine: traceLine,
};
const Entities = { FindByName: (n) => (padMissing(n) ? [] : [entFor(n)]), FindByClass: () => [], FireInput: noop };
const logs = [];
const Console = { Log: (m) => { logs.push(String(m)); if (VERBOSE) console.log('LOG', m); }, ServerCommand: noop };
const GameRules = { TerminateRound: noop, AddTeamScore: noop, SetRoundRemainingTime: noop, GetRoundRemainingTime: () => 600, IsWarmupPeriod: () => false };
const IN = { NONE: 0, FORWARD: 1, BACK: 2, LEFT: 4, RIGHT: 8, WALK: 16, DUCK: 32, JUMP: 64, USE: 128, ATTACK: 256, ATTACK2: 512, RELOAD: 1024, SHOW_SCORES: 2048, LOOK_AT_WEAPON: 4096 };
globalThis.__cs = { Instance, Entities, Console, GameRules, CSInputs: IN, CSMoveType: { NONE: 0, WALK: 2 }, CSDamageTypes: { BULLET: 2, BLAST: 64, FALL: 32 },
  CSDamageFlags: { FORCE_DEATH: 16, IGNORE_ARMOR: 64 }, CSRoundEndReason: { DRAW: 2, CTS_WIN: 8, TERRORISTS_WIN: 9 }, CustomCameraMode: { DISABLED: 0, CONTROLLED: 1, CONTROLLED_POSITION: 2, FOLLOW_POSITION: 3 } };
// the sight contract (70_hud drawSight): captured here; the HUD track's own function is renamed out of the way for this test
const sights = new Map();
globalThis.drawSight = (p, s) => { sights.set(p.slot, s); };

// ------------------------------------------------------------------ load the built script with test hooks
const dest = path.join(root, 'out/_heli_sim_run.mjs');            // a scratch copy of the built script with test hooks
build(dest);
let src = fs.readFileSync(dest, 'utf8').replace(/import \{([^}]*)\} from "cs_script\/point_script";/, 'const {$1} = globalThis.__cs;');
src = src.replace(/function drawSight\(/g, 'function drawSight_hudTrack(');
src += `\nglobalThis.__heli = { CONFIG, helis, allHelis, players, P, loadHelis, tickHeli, tickSeat, enterHeli, leaveHeli, velHold, simOn, pilotEye, gunEye,
  rocketDir, rocketCCIP, clampAimBody, damageHeli, boardable, fireRockets, letDown, stats, setTime: (t) => { TNOW = t; },
  rockets, tickRockets, fireMissile, mslCfg, tickMissileAI, mslTrack, respawnHeli,
  dgPivot, dgMuzzle, dgBasis, dgDir, dgHeld, heliReport, dgTest: typeof dgTest === 'function' ? dgTest : () => {},
  pilotCam, pilotAimPoint, camCfg, pilotRounds, nextTick: () => { tickNo++; },
  heliStreak, boardable, launchRocket, padCount, activePads, awayPad, tickSecondHeli, relockSecond, heliReserve, secondUp: () => secondUp, allH: () => allHelis, game, feedLines,
   aiStrafeTarget, stealTarget, stealable, tickSteal, stealHeli, unsteal, tickStolen, explodeHeli, ownHeli, seatKnife, airframeOpen, setRoster: (r) => { roster = r; }, streak: (a, v, src) => { dmgSrc = src; heliStreak(a, v); dmgSrc = ""; } };\n`;
// overhaul 4: the R1 seat rule reads isPilot (track A, 20_players.js); until it lands, the rule as designed is stubbed in here
if (!/function isPilot\(/.test(src)) src += 'function isPilot(p) { return !!p && (p.bot ? p.aiRole === "pilot" : p.cls === "pilot"); }\n';
fs.writeFileSync(dest, src);
await import(pathToFileURL(dest).href);
const X = globalThis.__heli, CONFIG = X.CONFIG;  const HELD = () => CONFIG.HELI.GUNNER_WEAPON[2];      // (25 Dec) the PAVN door gunner's empty gun: the M60, or the RPD once its model is there
CONFIG.HUDCFG.SIGHT_EVERY = 1;      // (the game draws the sights every 2nd tick; this harness compares them with the rounds of the same tick)
X.setTime(0);
// the flight scenarios below drive every pad's airframe (helis[team][n - 1]); overhaul 2's one-a-side load has its own scenario at the end
const PER_SIDE0 = CONFIG.HELI.PER_SIDE; CONFIG.HELI.PER_SIDE = CONFIG.HELI.COUNT;
X.loadHelis();

// ------------------------------------------------------------------ helpers
const D2R = Math.PI / 180, R2D = 180 / Math.PI, DT = 1 / 64;
const fails = [], notes = [];
const check = (ok, what) => { if (!ok) fails.push(what); else if (VERBOSE) console.log('  ok', what); return ok; };
const wrap = (x) => ((x + 180) % 360 + 360) % 360 - 180;
// (PT9) clamped to the pads the layout has: a 2-pad layout drives pad 2 where a scenario names pad 3
const heliOf = (team, n) => X.helis[team][Math.min(n, X.helis[team].length) - 1];
const angTo = (from, to) => { const d = { x: to.x - from.x, y: to.y - from.y, z: to.z - from.z }, l = Math.hypot(d.x, d.y, d.z); return { pitch: -Math.asin(d.z / l) * R2D, yaw: Math.atan2(d.y, d.x) * R2D, roll: 0 }; };
const angBetween = (a, b) => Math.acos(Math.max(-1, Math.min(1, a.x * b.x + a.y * b.y + a.z * b.z))) * R2D;
function resetHeli(h, pos, yaw) {
  h.state = 'parked'; h.landed = true; h.hp = h.maxHp; h.pos = { ...pos }; h.vel = { x: 0, y: 0, z: 0 }; h.yaw = yaw || 0; h.pitch = 0; h.roll = 0;
  h.rotorSpeed = 1; h.rockets = h.M.ROCKETS; h.gun = { heat: 0, locked: false, next: 0, shots: 0, ammo: undefined, reloadAt: 0, impactAt: 0 }; h.pgun = { ...h.gun };
  h.coll = 0; h.nr = 1; h.engineOut = false; h.downAt = 0; h.hold = false; h.pRate = h.rRate = h.yRate = 0; h.otT = 0; h.otAcc = 0; h.warn = ''; h.warns = []; h.guardUntil = 0;
  h.alt = 0; h.gz = 0;
}
let nextSlot = 1;
function seat(h, idx, bot) {
  const slot = nextSlot++, c = new Ctl(slot, h.team, !!bot); ctls[slot] = c;
  const p = X.P(slot); p.ctl = c; p.bot = !!bot; p.team = h.team; p.deployed = true; p.role = 'air'; p.sane = true; p.heliView = undefined;
  c.pawn.pos = { ...h.pos };
  if (!X.enterHeli(p, c.pawn, h, idx)) throw new Error('could not seat slot ' + slot);
  return { p, c, pawn: c.pawn };
}
function unseatAll() { for (const [slot, p] of X.players) { if (p.heli) X.leaveHeli(p, ctls[slot].pawn, ''); } }
// one tick: keys and eye for each seated human, then the helicopter. drive(h) may change keys / eye first.
let prevKeys = new Map();
function step(h, riders, drive) {
  time += DT; X.setTime(time);
  if (drive) drive();
  for (const r of riders) {
    const held = r.pawn.keys, pressed = held & ~(prevKeys.get(r.p.slot) || 0); prevKeys.set(r.p.slot, held);
    if (r.p.heli) X.tickSeat(r.p, r.pawn, DT, pressed, held);
  }
  X.tickHeli(h, DT);
}
function run(h, riders, secs, drive) { const n = Math.round(secs / DT); for (let i = 0; i < n; i++) { step(h, riders, drive); if (h.state === 'dead') return false; } return true; }
// a stand-in human: holds SPACE until the collective lifts it, then climbs to alt and engages hover hold
function takeOffAndHold(h, pl, alt) {
  pl.pawn.eye = { pitch: 0, yaw: h.yaw, roll: 0 };
  pl.pawn.keys = IN.JUMP;
  run(h, [pl], 0.1);
  let t = 0;
  while (h.alt < alt && t < 20) { step(h, [pl]); t += DT; }
  pl.pawn.keys = IN.RELOAD; step(h, [pl]); pl.pawn.keys = 0;
  run(h, [pl], 4);
  return t;
}
const scen = [];
const scenario = (name, fn) => { if (!opt.only || name.includes(opt.only)) scen.push({ name, fn }); };
const fmt = (x, d) => (Math.round(x * Math.pow(10, d || 0)) / Math.pow(10, d || 0)).toString();

// ------------------------------------------------------------------ scenarios
scenario('hover hold, Mi-8 and Apache', () => {
  for (const [team, n] of [[2, 1], [3, 1]]) {
    const h = heliOf(team, n); resetHeli(h, padPos('mv_pad_' + (team === 2 ? 't' : 'ct') + '_' + n), 30);
    const pl = seat(h, 0);
    const tUp = takeOffAndHold(h, pl, 300);
    check(!h.landed && h.hold, h.M.label + ': airborne with hover hold on (took ' + fmt(tUp, 1) + ' s to 300)');
    run(h, [pl], 4);
    const p0 = { ...h.pos }; let maxD = 0, maxDz = 0;
    let kq = 0; run(h, [pl], 20, () => { if (VERBOSE && kq++ % 32 === 0) console.log('   HH', h.M.label, 'z', fmt(h.pos.z), 'vz', fmt(h.vel.z), 'coll', fmt(h.coll, 2), 'p', fmt(h.pitch, 1), 'nr', fmt(h.nr, 3), h.hold); maxD = Math.max(maxD, Math.hypot(h.pos.x - p0.x, h.pos.y - p0.y)); maxDz = Math.max(maxDz, Math.abs(h.pos.z - p0.z)); });
    notes.push(h.M.label + ' hover hold 20 s: drift ' + fmt(maxD) + ' u, height +-' + fmt(maxDz) + ' u, collective ' + fmt(h.coll * 100) + ' %, torque ' + fmt(h.tq * 100) + ' %');
    check(maxD < 40 && maxDz < 40, h.M.label + ': hover hold within 40 u for 20 s (drift ' + fmt(maxD) + ', height ' + fmt(maxDz) + ')');
    check(h.hp === h.maxHp, h.M.label + ': no damage in the hover');
    unseatAll();
  }
});
scenario('keys: takeoff, cruise, SAS, landing', () => {
  const h = heliOf(2, 1); resetHeli(h, { x: -6000, y: 0, z: 0 }, 0);
  const pl = seat(h, 0);
  takeOffAndHold(h, pl, 400);
  // W for 1.5 s: nose down; then let go: SAS levels it, speed builds and settles
  pl.pawn.keys = IN.FORWARD; run(h, [pl], 1.5);
  check(!h.hold, 'cyclic key cancels hover hold');
  const pitchW = h.pitch;
  pl.pawn.keys = 0; let maxV = 0; run(h, [pl], 6, () => { maxV = Math.max(maxV, h.speed); });
  notes.push('Mi-8: 1.5 s of W gave ' + fmt(pitchW) + ' deg nose down; then level after ' + fmt(Math.abs(h.pitch), 1) + ' deg, ' + fmt(maxV) + ' u/s');
  check(pitchW > 25 && Math.abs(h.pitch) < 5, 'W pitches the nose down, SAS returns it to level (' + fmt(pitchW) + ' -> ' + fmt(h.pitch, 1) + ')');
  check(maxV > 250, 'tilting forward made speed (' + fmt(maxV) + ' u/s)');
  // top speed with W held (pitch at its limit), the collective raised to hold height
  pl.pawn.keys = IN.FORWARD; let top = 0, kk = 0;
  run(h, [pl], 8, () => { pl.pawn.keys = (h.pitch < 18 ? IN.FORWARD : h.pitch > 22 ? IN.BACK : 0) | (h.vel.z < -20 && h.coll < 0.84 ? IN.JUMP : h.vel.z > 40 ? IN.DUCK : 0); top = Math.max(top, h.speed); if (VERBOSE && kk++ % 32 === 0) console.log('   W', 'x', fmt(h.pos.x), 'alt', fmt(h.alt), 'v', fmt(h.speed), 'vz', fmt(h.vel.z), 'p', fmt(h.pitch), 'coll', fmt(h.coll, 2), 'tq', fmt(h.tq, 2), h.warn, h.state, h.landed); });
  check(!h.soft, 'stayed inside the soft box for the speed run');
  notes.push('Mi-8 speed after 8 s at 20 deg nose down, holding height: ' + fmt(top) + ' u/s (' + fmt(top * 0.0254 * 3.6) + ' km/h), pitch ' + fmt(h.pitch) + ', torque ' + fmt(h.tq * 100) + ' %');
  check(top > 450 && top < 1800 && h.alt > 150, 'speed in a sane band, height held (' + fmt(top) + ' u/s, alt ' + fmt(h.alt) + ')');
  // slow down with S, then hover hold, then CTRL under hold: let down onto flat ground
  pl.pawn.keys = IN.BACK; run(h, [pl], 1.2); pl.pawn.keys = 0;
  run(h, [pl], 0.5); pl.pawn.keys = IN.RELOAD; step(h, [pl]); pl.pawn.keys = 0;
  run(h, [pl], 12);
  check(h.speed < 60, 'hover hold brought it to a stop (' + fmt(h.speed) + ' u/s)');
  const hp0 = h.hp, hl0 = X.stats.hardLandings;
  let t = 0; pl.pawn.keys = IN.DUCK;
  while (!h.landed && t < 30 && h.state === 'flying') { step(h, [pl]); t += DT; }
  pl.pawn.keys = IN.DUCK; run(h, [pl], 1.5); pl.pawn.keys = 0;
  check(h.landed && h.state === 'parked', 'let down under hover hold: landed (t ' + fmt(t, 1) + ' s)');
  check(X.stats.hardLandings === hl0 && h.hp === hp0, 'a soft landing, no damage');
  run(h, [pl], 1);
  check(h.landed, 'stays down with the collective lowered');
  unseatAll();
});
scenario('full collective: rotor droop and overtorque', () => {
  const h = heliOf(2, 2); resetHeli(h, { x: -3000, y: 2500, z: 0 }, 0);
  const pl = seat(h, 0);
  pl.pawn.keys = IN.JUMP; let minNr = 9, seen = new Set(), hp0 = h.hp;
  run(h, [pl], 10, () => { if (!h.landed) minNr = Math.min(minNr, h.nr); for (const w of h.warns) seen.add(w); });
  notes.push('Mi-8 10 s full collective: rotor RPM down to ' + fmt(minNr * 100) + ' %, warnings ' + [...seen].join(', ') + ', airframe ' + fmt(hp0) + ' -> ' + fmt(h.hp) + ', climb ' + fmt(h.vel.z) + ' u/s');
  check(minNr < 0.95 && seen.has('OVERTORQUE') && h.hp < hp0, 'full collective droops the rotor, warns OVERTORQUE and costs airframe');
  check(h.state === 'flying', 'and still flies');
  unseatAll();
});
scenario('VRS: straight down under power', () => {
  const h = heliOf(3, 2); resetHeli(h, { x: 3000, y: 0, z: 0 }, 90);
  const pl = seat(h, 0);
  takeOffAndHold(h, pl, 1500);
  pl.pawn.keys = IN.RELOAD; step(h, [pl]); pl.pawn.keys = 0;           // hold off
  check(!h.hold, 'hover hold toggled off with R');
  pl.pawn.keys = IN.DUCK; run(h, [pl], 0.25); pl.pawn.keys = 0;
  let maxVrs = 0, minVz = 0, kv = 0;
  run(h, [pl], 6, () => { if (VERBOSE && kv++ % 32 === 0) console.log('   VRS z', fmt(h.alt), 'vz', fmt(h.vel.z), 'coll', fmt(h.coll, 2), 'ias', fmt(h.ias), 'vrs', fmt(h.vrs, 2)); maxVrs = Math.max(maxVrs, h.vrs); minVz = Math.min(minVz, h.vel.z); });
  notes.push('Apache, collective ' + fmt(h.coll * 100) + ' % at no airspeed: sink ' + fmt(-minVz) + ' u/s, vortex ring ' + fmt(maxVrs * 100) + ' %');
  check(maxVrs > 0.3 && h.warns !== undefined, 'vortex ring state develops (' + fmt(maxVrs * 100) + ' %)');
  // recovery: forward cyclic
  pl.pawn.keys = IN.FORWARD; run(h, [pl], 1.2); pl.pawn.keys = IN.JUMP; run(h, [pl], 2); pl.pawn.keys = 0; run(h, [pl], 3);
  check(h.vrs < 0.1 && h.state === 'flying', 'forward cyclic and power fly out of it (vrs ' + fmt(h.vrs * 100) + ' %, alt ' + fmt(h.alt) + ')');
  unseatAll();
});
// engine out at 1500 u at cruise speed: the pilot lowers the collective, keeps the speed, flares at 450 u and cushions with the collective
// at 90 u. Holding the collective up instead bleeds the rotor RPM away.
function autorotation(flare) {
  const h = heliOf(2, 3); resetHeli(h, { x: -6000, y: 4000, z: 0 }, 0);
  const pl = seat(h, 0);
  takeOffAndHold(h, pl, 1500);
  pl.pawn.keys = IN.FORWARD; run(h, [pl], 2.5); pl.pawn.keys = 0; run(h, [pl], 2);
  const killer = new Ctl(40, 3, false); ctls[40] = killer; const kp = X.P(40); kp.team = 3; kp.ctl = killer;
  h.hp = 10; X.damageHeli(h, 20, 40, 'rifle');
  check(h.engineOut && h.state === 'flying', 'a hit to 0 hp with a small overkill: engine out, not the spin-in');
  let minNr = 9, maxNr = 0, phase = 'down', k = 0, vsTd = 0, gsTd = 0, al0 = X.stats.autoLandings || 0, crewOutAt = -1, lost0 = X.stats.heliLost;
  run(h, [pl], 40, () => {
    if (VERBOSE && k++ % 16 === 0 && !h.landed) console.log('   AR', phase, 'alt', fmt(h.alt), 'vz', fmt(h.vel.z), 'gs', fmt(h.speed), 'nr', fmt(h.nr, 2), 'p', fmt(h.pitch), 'coll', fmt(h.coll, 2));
    if (!pl.p.heli && crewOutAt < 0) crewOutAt = time;
    if (h.landed || h.state !== 'flying') { pl.pawn.keys = 0; return; }
    minNr = Math.min(minNr, h.nr); maxNr = Math.max(maxNr, h.nr); vsTd = h.vel.z; gsTd = h.speed; if (h.alt < 30 && VERBOSE) console.log('   TD alt', fmt(h.alt), 'vz', fmt(h.vel.z), 'gs', fmt(h.speed), 'p', fmt(h.pitch), 'r', fmt(h.roll), h.state, h.engineOut);
    if (!flare) { pl.pawn.keys = 0; return; }                         // sits on the collective: no autorotation
    const att = (want) => (h.pitch < want - 2 ? IN.FORWARD : h.pitch > want + 2 ? IN.BACK : 0);
    if (h.alt > 900 && phase === 'down') { pl.pawn.keys = (h.coll > 0.03 ? IN.DUCK : 0) | att(10); return; }
    if (h.alt > 350 && h.speed > 150) { phase = 'flare'; pl.pawn.keys = (h.coll > 0.03 ? IN.DUCK : 0) | att(-25); return; }
    phase = 'cushion'; pl.pawn.keys = (h.alt < 380 ? IN.JUMP : 0) | att(-5);
  });
  const r0 = () => (X.stats.autoLandings || 0) > al0;
  notes.push('autorotation ' + (flare ? 'collective down + flare + cushion' : 'collective left up') + ': rotor ' + fmt(minNr * 100) + '..' + fmt(maxNr * 100) + ' %, ' +
             (r0() ? 'landed' : 'lost') + ' (touchdown sink ' + fmt(-vsTd) + ' u/s, ground speed ' + fmt(gsTd) + ')');
  const r = { landed: (X.stats.autoLandings || 0) > al0, state: h.state };
  r.scuttled = r.landed && (h.state === 'dead' || X.stats.heliLost > lost0); r.crewOut = r.landed && !pl.p.heli;
  unseatAll();
  return r;
}
scenario('engine out: autorotation and flare', () => {
  const a = autorotation(true);
  check(a.landed, 'collective down, flare low, cushion: a survivable landing');
  check(a.scuttled && a.crewOut, 'the crew gets out, the airframe is scuttled');
  const b = autorotation(false);
  check(!b.landed, 'holding the collective up after engine failure: lost');
});
// fix pass (16 Dec): an engine-out helicopter whose pilot drops out (disconnect, AFK, team change) is flown down by letDown: the autopilot
// must autorotate (collective down, cushion low), not fly a powered let-down that stalls the rotor and kills the riders
scenario('engine out, pilot gone: the autopilot autorotates', () => {
  const h = heliOf(2, 3); resetHeli(h, { x: -6000, y: 4000, z: 0 }, 0);
  const pl = seat(h, 0), rider = seat(h, 3);
  takeOffAndHold(h, pl, 1500);
  const killer = new Ctl(41, 3, false); ctls[41] = killer; const kp = X.P(41); kp.team = 3; kp.ctl = killer;
  h.hp = 10; X.damageHeli(h, 20, 41, 'rifle');
  check(h.engineOut, 'engine out');
  h.seats[0].slot = -1; pl.p.heli = null; pl.p.seat = -1;         // the pilot disconnects (dropSeats)
  const al0 = X.stats.autoLandings || 0, cl0 = X.stats.crashLandings; let minNr = 9, vsTd = 0, k = 0;
  let boardTried = false, boardRefused = false;
  run(h, [rider], 40, () => {
    if (h.landed && h.engineOut && !boardTried) {                       // a teammate walks up to the downed airframe
      boardTried = true;
      const w = new Ctl(42, 2, false); ctls[42] = w; const wp = X.P(42); wp.ctl = w; wp.team = 2; wp.deployed = true; wp.role = 'air'; wp.sane = true;
      w.pawn.pos = { x: h.pos.x + 100, y: h.pos.y, z: h.pos.z };
      boardRefused = !X.boardable(wp, w.pawn.pos) && !X.enterHeli(wp, w.pawn, h, 0);
    }
    if (!h.landed && h.state === 'flying') { minNr = Math.min(minNr, h.nr); vsTd = h.vel.z; } if (VERBOSE && k++ % 32 === 0 && !h.landed) console.log('   ARauto alt', fmt(h.alt), 'vz', fmt(h.vel.z), 'nr', fmt(h.nr, 2), 'coll', fmt(h.coll, 2), 'gs', fmt(h.speed)); });
  const ok = (X.stats.autoLandings || 0) > al0 && X.stats.crashLandings === cl0;
  notes.push('engine out, pilot gone (letDown autorotation): rotor down to ' + fmt(minNr * 100) + ' %, ' + (ok ? 'landed' : 'lost') + ' (touchdown sink ' + fmt(-vsTd) + ' u/s)');
  check(boardTried && boardRefused, 'a downed engine-out airframe offers no seat (boardable / enterHeli refuse it)');
  check(ok, 'the pilotless engine-out helicopter autorotates to a survivable landing (rotor min ' + fmt(minNr * 100) + ' %, sink ' + fmt(-vsTd) + ')');
  unseatAll();
});
// fix pass (16 Dec): a human on binary keys flies a steady cruise. Keys are decided every 0.25 s at most (4 changes a second): W / S
// until the nose is near 15 deg down, SPACE / CTRL against the climb rate. With trim the attitude stays where the key left it, so the
// cyclic goes quiet; without it (TRIM.ON false) the nose sags back to level and the pilot keeps tapping W.
function humanCruise(trim) {
  const TR = CONFIG.HELI.SIM.SAS.TRIM, was = TR.ON; TR.ON = trim;
  const h = heliOf(2, 1); resetHeli(h, { x: -6000, y: -4600, z: 0 }, 38);
  const pl = seat(h, 0);
  takeOffAndHold(h, pl, 600);
  pl.pawn.eye = { pitch: 0, yaw: 38, roll: 0 };
  pl.pawn.keys = IN.FORWARD; run(h, [pl], 0.25);                       // W cancels the hold
  let next = 0, cyc = 0, changes = 0, lateChanges = 0, t = 0, pitchLate = [], spLate = [], minAlt = 1e9, prevCyc = -1;
  run(h, [pl], 18, () => {
    t += DT;
    if (t < next) return;
    next = t + 0.25;
    const want = h.speed < 250 ? 30 : 15;                               // hold W through ETL, then the cruise attitude
    cyc = h.pitch < want - 4 ? IN.FORWARD : h.pitch > want + 4 ? IN.BACK : 0;
    const col = h.vel.z < -60 ? IN.JUMP : h.vel.z > 60 ? IN.DUCK : 0;
    if (cyc !== prevCyc) { changes++; if (t > 10) lateChanges++; } prevCyc = cyc;
    pl.pawn.keys = cyc | col;
    if (t > 10) { pitchLate.push(h.pitch); spLate.push(h.speed); minAlt = Math.min(minAlt, h.alt); }
    if (VERBOSE) console.log('   CR', fmt(t, 2), 'p', fmt(h.pitch, 1), 'v', fmt(h.speed), 'vz', fmt(h.vel.z), 'alt', fmt(h.alt), 'coll', fmt(h.coll, 2), 'tq', fmt(h.tq, 2), h.state, h.warn);
  });
  TR.ON = was;
  const mean = (a) => a.reduce((x, y) => x + y, 0) / Math.max(1, a.length);
  const r = { changes, lateChanges, pitch: mean(pitchLate), speed: mean(spLate), minAlt, alive: h.state === 'flying' };
  unseatAll();
  return r;
}
scenario('human keys: a trimmed cruise at 4 key changes a second', () => {
  const a = humanCruise(true), b = humanCruise(false);
  notes.push('human cruise, trim on: pitch ' + fmt(a.pitch, 1) + ' deg, ' + fmt(a.speed) + ' u/s, cyclic key changes ' + a.changes + ' (last 8 s: ' + a.lateChanges + '), min alt ' + fmt(a.minAlt) +
             '; trim off: pitch ' + fmt(b.pitch, 1) + ', ' + fmt(b.speed) + ' u/s, changes ' + b.changes + ' (last 8 s: ' + b.lateChanges + ')');
  check(a.alive && Math.abs(a.pitch - 15) < 5 && a.speed > 450, 'trim: the cruise attitude holds with human-rate keys (pitch ' + fmt(a.pitch, 1) + ', ' + fmt(a.speed) + ' u/s)');
  check(a.lateChanges <= 4, 'trim: the cyclic goes quiet once trimmed (' + a.lateChanges + ' key changes in the last 8 s)');
  check(a.minAlt > 150, 'trim: height held with the collective (min alt ' + fmt(a.minAlt) + ')');
});
scenario('AI velocity requests: patrol, letDown, landing on the pad', () => {
  const h = heliOf(3, 3); resetHeli(h, { x: 3000, y: 2500, z: 0 }, 180);
  const bot = seat(h, 0, true);
  const H = CONFIG.HELI;
  const wps = [{ x: -2500, y: 2000 }, { x: -2000, y: -3000 }, { x: 2500, y: -2500 }, { x: 3000, y: 2500 }];
  let wi = 0, strikes = 0, maxAlt = 0, minAlt = 1e9, phase = 'takeoff', landT = -1, hits0 = X.stats.hardLandings + X.stats.crashLandings, ot0 = X.stats.overtorque || 0;
  const hp0 = h.hp;
  // the same request shape tickAIPilot produces (85_ai.js): fwd / side / coll fractions, yaw
  const req = () => {
    if (phase === 'takeoff') { h.inp = { fwd: 0, side: 0, coll: 1, yaw: h.yaw, fire: false, aim: null, spread: 0 }; if (h.alt > 260) phase = 'patrol'; return; }
    const g = phase === 'home' || phase === 'land' ? { x: 3000, y: 2500 } : wps[wi];
    const dx = g.x - h.pos.x, dy = g.y - h.pos.y, d = Math.hypot(dx, dy) || 1e-6;
    const sp = Math.min(H.V_FWD * 0.6, d * 0.6), vx = dx / d * sp, vy = dy / d * sp, cy = Math.cos(h.yaw * D2R), sy = Math.sin(h.yaw * D2R);
    const inp = { fwd: Math.max(-1, Math.min(1, (vx * cy + vy * sy) / H.V_FWD)), side: Math.max(-1, Math.min(1, (vx * sy - vy * cy) / H.V_SIDE)), coll: 0, yaw: d > 250 ? Math.atan2(dy, dx) * R2D : 180, fire: false, aim: null, spread: 0 };
    if (phase === 'land') inp.coll = d < 110 && h.speed < 110 ? -0.6 : Math.max(-0.6, Math.min(0.6, (160 - h.pos.z) / 150));
    else inp.coll = Math.max(-0.7, Math.min(1, (520 - h.alt) / 150));
    h.inp = inp;
    if (phase === 'patrol' && d < 700) { wi++; if (wi >= wps.length) phase = 'home'; }
    if (phase === 'home' && d < 90 && h.speed < 120) phase = 'land';
  };
  const ok = run(h, [], 240, () => {
    if (h.landed && phase === 'land') { if (landT < 0) landT = time; h.inp = { fwd: 0, side: 0, coll: 0, yaw: h.yaw }; return; }
    req();
    if (!h.landed) { maxAlt = Math.max(maxAlt, h.alt); if (phase === 'patrol') minAlt = Math.min(minAlt, h.alt); }
    if (h.warn === 'ROTOR STRIKE' || h.warn === 'COLLISION') strikes++;
  });
  notes.push('AI patrol: ' + wi + '/' + wps.length + ' waypoints, alt ' + fmt(minAlt) + '..' + fmt(maxAlt) + ', ' + (landT > 0 ? 'landed on the pad' : 'not landed (' + phase + ')') + ', airframe ' + fmt(h.hp) + '/' + h.maxHp);
  check(ok && wi >= wps.length, 'AI request flies the whole patrol');
  check(landT > 0 && Math.hypot(h.pos.x - 3000, h.pos.y - 2500) < 200, 'AI request lands on its pad');
  check(strikes === 0 && h.hp === hp0 && X.stats.hardLandings + X.stats.crashLandings === hits0 && (X.stats.overtorque || 0) === ot0, 'no strikes, hard landings or overtorque on the AI flight');
  // letDown from 500 u: a soft landing on its own
  resetHeli(h, { x: 3000, y: 2500, z: 0 }, 0); phase = 'takeoff';
  run(h, [], 6, () => { if (phase === 'takeoff') { h.inp = { fwd: 0, side: 0, coll: 1, yaw: h.yaw }; if (h.alt > 500) phase = 'drop'; } else h.inp = X.letDown(h); });
  const hl = X.stats.hardLandings;
  run(h, [], 20, () => { h.inp = X.letDown(h); });
  check(h.landed && X.stats.hardLandings === hl, 'letDown settles it softly (' + (h.landed ? 'landed' : 'alt ' + fmt(h.alt)) + ')');
  unseatAll();
});
scenario('cockpit camera, F toggle, restore', () => {
  const h = heliOf(3, 1); resetHeli(h, { x: 3000, y: -2500, z: 0 }, 45);
  const pl = seat(h, 0), cam = pl.pawn.cam;
  check(cam && cam.mode === 2 && pl.p.camKind === 'cockpit', 'the pilot starts in the cockpit (CONTROLLED_POSITION)');
  takeOffAndHold(h, pl, 300);
  pl.pawn.keys = IN.RIGHT; run(h, [pl], 0.6); pl.pawn.keys = 0; run(h, [pl], 0.2);
  const e = X.pilotEye(h);
  check(Math.hypot(cam.pos.x - e.x, cam.pos.y - e.y, cam.pos.z - e.z) < 1 && cam.moves > 10, 'the camera rides at the eye point, moved every tick');
  check(h.view === 'cockpit', 'h.view = cockpit');
  pl.pawn.keys = IN.LOOK_AT_WEAPON; step(h, [pl]); pl.pawn.keys = 0; step(h, [pl]);
  check(cam.mode === 3 && h.view === 'chase', 'F: chase view (FOLLOW_POSITION)');
  pl.pawn.keys = IN.LOOK_AT_WEAPON; step(h, [pl]); pl.pawn.keys = 0; step(h, [pl]);
  check(cam.mode === 2 && h.view === 'cockpit', 'F again: cockpit');
  h.inp = null; for (let i = 0; i < 64 * 20 && !h.landed; i++) { time += DT; X.setTime(time); h.inp = X.letDown(h); X.tickHeli(h, DT); }
  X.leaveHeli(pl.p, pl.pawn, '');
  check(cam.mode === 0 && cam.parent === pl.pawn, 'leaving restores the camera (DISABLED, parent back)');
});
// (overhaul 5, helicam: docs/OVERHAUL_5_HELICAM.md section 5) the chase camera raised so the hull sits in the lower third and the centre
// crosshair is clear air; the script's camera rebuilt from the offset SENT, its clip mirror, and the guns converging on the centre ray
scenario('chase camera above the hull', () => {
  const H = CONFIG.HELI, FOCAL = 720;
  const basis = (e) => { const p = e.pitch * D2R, y = e.yaw * D2R, sp = Math.sin(p), cp = Math.cos(p), sy = Math.sin(y), cy = Math.cos(y);
    return { f: { x: cp * cy, y: cp * sy, z: -sp }, l: { x: -sy, y: cy, z: 0 }, u: { x: sp * cy, y: sp * sy, z: cp } }; };
  const add = (a, b, k) => ({ x: a.x + b.x * k, y: a.y + b.y * k, z: a.z + b.z * k }), sub = (a, b) => ({ x: a.x - b.x, y: a.y - b.y, z: a.z - b.z });
  const dot = (a, b) => a.x * b.x + a.y * b.y + a.z * b.z, len = (a) => Math.hypot(a.x, a.y, a.z);
  const origin = (h) => ({ x: h.pos.x, y: h.pos.y, z: h.pos.z + h.groundOff });
  const below = (cam, B, pt) => { const d = sub(pt, cam), x = dot(d, B.f); return -dot(d, B.u) / x * FOCAL; };     // px below the centre (1080 high)
  const local = (h, m) => { const o = origin(h), b = h.B; return add(add(add(o, b.f, m[0]), b.l, m[1]), b.u, m[2]); };
  const tick = () => { time += DT; X.setTime(time); };
  const toChase = (h, pl) => { pl.pawn.keys = IN.LOOK_AT_WEAPON; step(h, [pl]); pl.pawn.keys = 0; step(h, [pl]); };
  const want = { apache: [-620, 0, 140], hip: [-800, 0, 180], hip_gun: [-800, 0, 180] };
  for (const [team, n, label] of [[3, 1, 'Apache'], [2, 1, 'Mi-8']]) {
    groundZ = () => 0;
    const h = heliOf(team, n); resetHeli(h, { x: team === 3 ? 3000 : -3000, y: -2500, z: 0 }, 30);
    const pl = seat(h, 0), cam = pl.pawn.cam, K = X.camCfg(h), w = want[h.kind] || want.apache;
    let sends = 0; const sf = cam.SetFollowConfig.bind(cam); cam.SetFollowConfig = (c) => { sends++; sf(c); };
    // (PT9 issue 4) 480, was 600: the faster climb overshoots the hover-hold target, and from 537 u the 10-degree look-down ray of the
    // gun-pip check below lands past the Mi-8 nose gun's range (pip at SIGHT.FAR); at 480 the check runs at about the old height
    takeOffAndHold(h, pl, 480);
    toChase(h, pl);
    const fo = cam.follow && cam.follow.followOffset, co = cam.follow && cam.follow.cameraOffset;
    check(cam.mode === 3 && fo && fo.z === 150 && co && Math.abs(co.x - w[0]) < 7 && co.y === 0 && Math.abs(co.z - w[2]) < 7,
      label + ' chase: followOffset z 150, cameraOffset ' + w.join(', ') + ' (sent ' + (co ? [co.x, co.y, co.z].map((v) => fmt(v, 1)).join(', ') : '-') + ')');
    // 2. the hull below the crosshair at 0 / 10 / 20 deg look-down; the centre ray never crosses the hit sphere
    for (const pitch of [0, 10, 20]) {
      pl.pawn.eye = { pitch, yaw: h.yaw, roll: 0 }; tick();
      const e = pl.pawn.eye, B = basis(e), c = X.pilotCam(pl.p, h, e), o = origin(h);
      const hull = below(c, B, add(o, { x: 0, y: 0, z: 1 }, 70)), hub = below(c, B, add(o, h.B.u, h.M.ROTOR_Z));
      const sc = add(o, { x: 0, y: 0, z: 1 }, H.HIT_UP), t = dot(sub(sc, c), B.f), miss = len(sub(sc, add(c, B.f, t))) - H.HIT_RADIUS;
      notes.push(label + ' chase at ' + pitch + ' deg down: hull ' + fmt(hull) + ' px below centre, hub ' + fmt(hub) + ' px, centre ray ' + fmt(miss) + ' u clear of the hit sphere');
      check(hull >= 200 && hull <= 280 && hub >= 120 && miss > 0, label + ' chase ' + pitch + ' down: hull 200-280 px below, hub 120+ px below, ray clear of the hull (' + fmt(hull) + ' / ' + fmt(hub) + ' / ' + fmt(miss) + ')');
    }
    // 3. easing at speed uses the sent values, rate-limited
    pl.pawn.eye = { pitch: 0, yaw: h.yaw, roll: 0 };
    pl.pawn.keys = IN.RELOAD; step(h, [pl]); pl.pawn.keys = 0;          // hover hold off
    const s0 = sends, t0 = time;
    run(h, [pl], 3, () => { pl.pawn.keys = IN.FORWARD | (h.vel.z < -40 ? IN.JUMP : h.vel.z > 40 ? IN.DUCK : 0); });
    pl.pawn.keys = 0;
    const co2 = cam.follow.cameraOffset, inBand = -co2.x >= K.BACK - 0.01 && -co2.x <= K.BACK_FAST + 0.01 && co2.z >= K.LIFT - 0.01 && co2.z <= K.LIFT_FAST + 0.01;
    notes.push(label + ' chase after 3 s forward (' + fmt(h.speed) + ' u/s): offset (' + fmt(co2.x) + ', 0, ' + fmt(co2.z) + '), ' + (sends - s0) + ' sends');
    check(inBand && -co2.x > K.BACK + 20, label + ' the chase offset eases back and up with speed, inside BACK..BACK_FAST / LIFT..LIFT_FAST');
    check(sends - s0 <= Math.floor((time - t0) / K.EVERY) + 1, label + ' SetFollowConfig at most once per EVERY');
    tick();
    const e3 = pl.pawn.eye, B3 = basis(e3), o3 = origin(h), piv = add(o3, { x: 0, y: 0, z: 1 }, cam.follow.followOffset.z);
    const exp = add(add(add(piv, B3.f, co2.x), B3.l, co2.y), B3.u, co2.z), got = X.pilotCam(pl.p, h, e3);
    check(len(sub(got, exp)) < 0.5 && pl.p.camClip === 1, label + ' pilotCam = pivot + R(eye) * the SENT offset (' + fmt(len(sub(got, exp)), 2) + ' u), camClip 1 in the open');
    // 4. the clip mirror: a wall 300 u behind the pivot
    const hf = { x: Math.cos(h.yaw * D2R), y: Math.sin(h.yaw * D2R) };
    groundZ = (x, y) => ((x - piv.x) * hf.x + (y - piv.y) * hf.y < -300 ? 1e5 : 0);
    tick();
    const gc = X.pilotCam(pl.p, h, e3), backH = -((gc.x - piv.x) * hf.x + (gc.y - piv.y) * hf.y);
    notes.push(label + ' chase against a wall 300 u behind the pivot: camera ' + fmt(backH, 1) + ' u back, camClip ' + fmt(pl.p.camClip, 3));
    check(pl.p.camClip < 1 && backH <= 300 - K.CLIP_PAD * 0.9 && backH > 200, label + ' a wall 300 u behind: the camera is pulled in short of it (' + fmt(backH, 1) + ' u)');
    groundZ = () => 0; tick();
    X.pilotCam(pl.p, h, e3);
    check(pl.p.camClip === 1, label + ' wall gone: camClip 1');
    // 6. near target: a wall 180 u past the pivot is on the crosshair (the pre-overhaul-5 skip started the trace 200 u past it)
    groundZ = (x, y) => ((x - piv.x) * hf.x + (y - piv.y) * hf.y > 180 ? 1e5 : 0);
    tick();
    const ap = X.pilotAimPoint(pl.p, h, e3), fwd = (ap.x - piv.x) * hf.x + (ap.y - piv.y) * hf.y;
    check(Math.abs(fwd - 180) < 4, label + ' a wall 180 u past the pivot: the aim point is on it (' + fmt(fwd, 1) + ' u)');
    groundZ = () => 0;
    // 5. convergence: hover again, look down, the pilot's gun lays on the camera-ray ground hit
    pl.pawn.keys = IN.RELOAD; step(h, [pl]); pl.pawn.keys = 0;
    if (!h.hold) { pl.pawn.keys = IN.RELOAD; step(h, [pl]); pl.pawn.keys = 0; }
    run(h, [pl], 2, () => { pl.pawn.keys = h.vel.z < -40 ? IN.JUMP : h.vel.z > 40 ? IN.DUCK : 0; });
    const lookDown = h.kind === 'apache' ? 15 : 10;
    pl.pawn.eye = { pitch: lookDown, yaw: h.yaw, roll: 0 };
    const gunKey = h.M.PILOT_GUN === 'chin' || (h.M.PILOT_GUN && h.M.PILOT_GUN.key === 'alt') ? IN.ATTACK2 : IN.ATTACK;
    run(h, [pl], 1, () => { pl.pawn.keys = gunKey; pl.pawn.eye = { pitch: lookDown, yaw: h.yaw, roll: 0 }; });
    pl.pawn.keys = 0;
    tick();
    const e5 = pl.pawn.eye, c5 = X.pilotCam(pl.p, h, e5), f5 = basis(e5).f, tg = -c5.z / f5.z, truth = add(c5, f5, tg);
    const aim = X.pilotAimPoint(pl.p, h, e5);
    check(len(sub(aim, truth)) < 2, label + ' ' + lookDown + ' deg down: the aim point is the analytic ray / ground hit (' + fmt(len(sub(aim, truth)), 2) + ' u)');
    const G = h.M.PILOT_GUN === 'chin' ? h.M.GUN : h.M.PILOT_GUN, st = h.M.PILOT_GUN === 'chin' ? h.gun : h.pgun;
    const mz = local(h, G.muzzle), wdir = (() => { const d = sub(aim, mz), l = len(d); return { x: d.x / l, y: d.y / l, z: d.z / l }; })();
    const gerr = st.dir ? angBetween(st.dir, wdir) : 99, sg = sights.get(pl.p.slot), pipMiss = sg && sg.pips && sg.pips.gun ? len(sub(sg.pips.gun, aim)) : 1e9;
    notes.push(label + ' chase ' + lookDown + ' deg down at ' + fmt(h.alt) + ' u: pilot gun ' + fmt(gerr, 2) + ' deg off muzzle -> aim point, clamped ' + !!st.clamped + ', gun pip ' + fmt(pipMiss, 1) + ' u from it');
    check(!st.clamped && gerr < 1, label + ' the pilot gun converges on the centre-ray point (' + fmt(gerr, 2) + ' deg)');
    check(pipMiss < 24, label + ' the gun pip sits on the aim point (' + fmt(pipMiss, 1) + ' u)');
    // riders: the same chase offsets
    const ri = h.seats.findIndex((q, i) => i > 0 && q.kind === 'rider' && q.slot < 0);
    if (ri > 0) {
      const r = seat(h, ri), rc = r.pawn.cam, rco = rc && rc.follow && rc.follow.cameraOffset;
      check(rc && rc.mode === 3 && rco && rco.x === -K.BACK && rco.z === K.LIFT && rc.follow.followOffset.z === K.FUP, label + ' a rider gets the same chase view');
    }
    unseatAll(); groundZ = () => 0;
  }
});
scenario('pilot gun: Mi-8 nose gun reaches 30 down / 15 left', () => {
  // (PT9) the slick Mi-8's MOUSE1 nose gun: skipped when the layout has no slick (the Mi-8TV has the same gun on MOUSE2)
  const h = X.helis[2].find((x) => x.kind === 'hip'); if (!h) { notes.push('Mi-8 nose gun: no slick Mi-8 on this layout, skipped'); return; }
  resetHeli(h, { x: -3000, y: -2500, z: 0 }, 0);
  const pl = seat(h, 0);
  takeOffAndHold(h, pl, 600);
  const B = h.B, o = { x: h.pos.x, y: h.pos.y, z: h.pos.z + h.groundOff };
  // a ground point 30 deg below the nose's horizon and 15 deg to its left
  const yaw = h.yaw + 15, dist = (h.pos.z) / Math.tan(30 * D2R);
  const tgt = { x: o.x + Math.cos(yaw * D2R) * dist, y: o.y + Math.sin(yaw * D2R) * dist, z: 0 };
  let err = 99, clamped = true, sight;
  run(h, [pl], 2.5, () => { pl.pawn.eye = angTo(X.pilotEye(h), tgt); pl.pawn.keys = IN.ATTACK; });
  pl.pawn.keys = 0;
  const G = h.M.PILOT_GUN, muzzle = (() => { const b = h.B; const m = G.muzzle; return { x: o.x + b.f.x * m[0] + b.l.x * m[1] + b.u.x * m[2], y: h.pos.y + b.f.y * m[0] + b.l.y * m[1] + b.u.y * m[2], z: h.pos.z + h.groundOff + b.f.z * m[0] + b.l.z * m[1] + b.u.z * m[2] }; })();
  const want = (() => { const d = { x: tgt.x - muzzle.x, y: tgt.y - muzzle.y, z: tgt.z - muzzle.z }, l = Math.hypot(d.x, d.y, d.z); return { x: d.x / l, y: d.y / l, z: d.z / l }; })();
  err = angBetween(h.pgun.dir, want); clamped = h.pgun.clamped; sight = sights.get(pl.p.slot);
  notes.push('Mi-8 nose gun at a target 30 deg down / 15 deg left: aim error ' + fmt(err, 2) + ' deg, shots ' + h.pgun.shots + ', clamped ' + clamped);
  check(err < 1.5 && !clamped && h.pgun.shots > 5, 'the flexible nose gun lays on the target (' + fmt(err, 2) + ' deg)');
  check(sight && sight.pips && sight.pips.gun && Math.hypot(sight.pips.gun.x - tgt.x, sight.pips.gun.y - tgt.y) < 60, 'the gun pipper sits on the target');
  check(sight && sight.cam && sight.pips.bore && sight.xhair !== 'off', 'sight published with the camera pose and the boresight');
  // past the arc: 70 deg left -> clamped, reticle "limit"
  const t2 = { x: o.x + Math.cos((h.yaw + 70) * D2R) * 800, y: o.y + Math.sin((h.yaw + 70) * D2R) * 800, z: 0 };
  run(h, [pl], 1, () => { pl.pawn.eye = angTo(X.pilotEye(h), t2); });
  check(h.pgun.clamped && sights.get(pl.p.slot).xhair === 'limit', 'a target outside the arc: the gun stops, the reticle reads "limit"');
  unseatAll();
});
scenario('rockets: CCIP with the nose on the target', () => {
  const h = heliOf(3, 2); resetHeli(h, { x: 3000, y: 0, z: 0 }, 180);
  const pl = seat(h, 0);
  takeOffAndHold(h, pl, 500);
  const o = { x: h.pos.x, y: h.pos.y, z: h.pos.z + h.groundOff };
  const tgt = { x: o.x - 1500, y: o.y, z: 0 };
  // fly the nose onto the target: S / W until the CCIP is on it (hover hold off for the run)
  pl.pawn.keys = IN.RELOAD; step(h, [pl]); pl.pawn.keys = 0;
  let best = 1e9;
  run(h, [pl], 6, () => {
    pl.pawn.eye = angTo(X.pilotEye(h), tgt);
    const c = h.ccip; const miss = c ? Math.hypot(c.x - tgt.x, c.y - tgt.y) : 1e9; best = Math.min(best, miss);
    const short = c ? Math.hypot(c.x - o.x, c.y - o.y) < Math.hypot(tgt.x - o.x, tgt.y - o.y) : false;
    pl.pawn.keys = (c && miss < 60 ? 0 : short ? IN.BACK : IN.FORWARD) | (h.vel.z < -60 ? IN.JUMP : h.vel.z > 60 ? IN.DUCK : 0);
  });
  notes.push('Apache rockets: best CCIP miss while flying the nose onto a target 1500 u ahead: ' + fmt(best) + ' u (blast ' + CONFIG.HELI.ROCKET.BLAST + ')');
  check(best < CONFIG.HELI.ROCKET.BLAST * 0.5, 'the CCIP can be flown onto the target (' + fmt(best) + ' u)');
  const s = sights.get(pl.p.slot);
  check(s && s.pips && (s.pips.rkt || s.pips.fpm), 'rocket CCIP / flight-path marker published');
  const r0 = h.rockets; h.inp = { mode: 'keys', fwd: 0, side: 0, coll: 0, yaw: h.yaw, fire: true, aim: X.rocketDir(h, tgt), fixed: true, spread: 0 };
  X.tickHeli(h, DT);
  check(h.rockets === r0 - 1, 'a human pilot fires one rocket along the pods\' line (overhaul 4: single rockets)');
  unseatAll();
});
scenario('door gunner: convergence, reticle, held gun', () => {
  const h = heliOf(2, 2); resetHeli(h, { x: -3000, y: 2500, z: 0 }, 0);
  const pilot = seat(h, 0, true);
  const g = seat(h, 1);
  check(g.pawn.weapons.some((w) => w.n === HELD() && w.clip === 0 && w.reserve === 0) && g.pawn.active && g.pawn.active.n === HELD(), 'a human gunner holds an empty RPD (dummy)');
  check(g.pawn.cam.mode === 2 && g.p.camKind === 'gun', 'gunner on the sight eye camera');
  h.inp = { fwd: 0, side: 0, coll: 1, yaw: h.yaw };
  for (let i = 0; i < 64 * 4; i++) { time += DT; X.setTime(time); h.inp = { fwd: 0, side: 0, coll: h.alt < 400 ? 1 : 0, yaw: 0 }; X.tickSeat(g.p, g.pawn, DT, 0, 0); X.tickHeli(h, DT); }
  const eyeP = X.gunEye(h);
  const tgt = { x: h.pos.x + 300, y: h.pos.y + 1500, z: 0 };   // off the left door, ahead a little
  g.pawn.eye = angTo(eyeP, tgt);
  const sp0 = h.M.GUN.spread; h.M.GUN.spread = 0; lastRound = null;
  X.tickSeat(g.p, g.pawn, DT, 0, IN.ATTACK);
  h.M.GUN.spread = sp0;
  const s = sights.get(g.p.slot);
  // the round really fired (23 Dec: read from its trace), from the muzzle, passes the camera-ray hit point
  const muz = lastRound.start, dq = { x: lastRound.end.x - muz.x, y: lastRound.end.y - muz.y, z: lastRound.end.z - muz.z }, dl = Math.hypot(dq.x, dq.y, dq.z);
  const hit = s.pips.gun, d = { x: dq.x / dl, y: dq.y / dl, z: dq.z / dl }, w = { x: hit.x - muz.x, y: hit.y - muz.y, z: hit.z - muz.z }, t = w.x * d.x + w.y * d.y + w.z * d.z;
  const miss = Math.hypot(w.x - d.x * t, w.y - d.y * t, w.z - d.z * t);
  notes.push('door gun convergence: the round line passes ' + fmt(miss, 1) + ' u from the reticle point ' + fmt(Math.hypot(w.x, w.y, w.z)) + ' u out');
  check(miss < 8 && s.xhair === 'show', 'door gun rounds converge on the reticle (' + fmt(miss, 1) + ' u)');
  g.pawn.eye = { pitch: 0, yaw: h.yaw - 90, roll: 0 };                       // the other side: outside the door arc
  X.tickSeat(g.p, g.pawn, DT, 0, 0);
  check(sights.get(g.p.slot).xhair === 'limit', 'outside the arc: reticle "limit"');
  h.gun.locked = true; h.gun.heat = 1; X.tickSeat(g.p, g.pawn, DT, 0, 0);
  check(sights.get(g.p.slot).xhair === 'hot', 'overheated: reticle "hot"'); h.gun.locked = false; h.gun.heat = 0;
  // fix pass: CS2 switches away from an empty gun; the drop key throws it out of the door
  if (!g.pawn.FindWeapon('weapon_knife')) g.pawn.GiveNamedItem('weapon_knife'); g.pawn.active = g.pawn.FindWeapon('weapon_knife');
  for (let i = 0; i < 16; i++) { X.tickSeat(g.p, g.pawn, DT, 0, 0); X.tickHeli(h, DT); }
  check(g.pawn.active && g.pawn.active.n === HELD(), 'the held gun is selected again after CS2 switched to the knife');
  const dropped = g.pawn.FindWeapon(HELD()); g.pawn.DropWeapon(dropped);
  check(dropped.removed, 'a dropped held gun is removed from the world (OnWeaponDrop)');
  for (let i = 0; i < 16; i++) { X.tickSeat(g.p, g.pawn, DT, 0, 0); X.tickHeli(h, DT); }
  const again = g.pawn.FindWeapon(HELD());
  check(again && again !== dropped && again.clip === 0 && g.pawn.active === again, 'and a new empty one is put in his hands');
  X.leaveHeli(g.p, g.pawn, '');
  check(!g.pawn.weapons.some((w) => w.n === HELD() && w.clip === 0), 'the empty RPD is taken away on leaving');
  check(sights.get(g.p.slot).xhair === 'off', 'the sight is cleared on leaving');
  const b = seat(h, 1, true);
  check(!b.pawn.weapons.some((w) => w.n === HELD()), 'a bot gunner never gets the held gun');
  unseatAll();
});
// 23 Dec (09_cfg_guns.js): the gunners' and pilots' eyes in the hull's frame, the gun as a part that turns, the two emitters of a gun's report
const inHull = (h, p) => { const B = h.B, o = { x: p.x - h.pos.x, y: p.y - h.pos.y, z: p.z - h.pos.z - h.groundOff }; return [B.f, B.l, B.u].map((a) => o.x * a.x + o.y * a.y + o.z * a.z); };
const lineMiss = (r, q) => { const d = { x: r.end.x - r.start.x, y: r.end.y - r.start.y, z: r.end.z - r.start.z }, l = Math.hypot(d.x, d.y, d.z), w = { x: q.x - r.start.x, y: q.y - r.start.y, z: q.z - r.start.z }, t = (w.x * d.x + w.y * d.y + w.z * d.z) / l;
  return Math.hypot(w.x - d.x / l * t, w.y - d.y / l * t, w.z - d.z / l * t); };
const fwdOf = (a) => { const p = a.pitch * D2R, y = a.yaw * D2R; return { x: Math.cos(p) * Math.cos(y), y: Math.cos(p) * Math.sin(y), z: -Math.sin(p) }; };
scenario('gun parts: the door gun and the chin gun turn, are heard, and the gunners see', () => {
  for (const [team, eyeWant] of [[2, null], [3, [100, 0, 6]]]) {
    const h = heliOf(team, 1), part = h.M.GUN.PART, gun = world.get('mv_dgun_' + h.tag), near = (a, b, e) => a.every((x, i) => Math.abs(x - b[i]) < e);
    resetHeli(h, { x: team === 2 ? -3000 : 3000, y: 2500, z: 0 }, 30);
    const g = seat(h, 1); seat(h, 0, true);
    if (team === 3) check(X.gunEye(h).z - h.pos.z >= h.M.GUN.EYE_CLEAR - 0.1, 'on the pad the AH-64 gunner\'s eye stays over the ground (' + fmt(X.gunEye(h).z - h.pos.z, 1) + ')');
    for (let i = 0; i < 64 * 4; i++) { time += DT; X.setTime(time); h.inp = { fwd: i > 128 ? 1 : 0, side: 0, coll: h.alt < 500 ? 1 : 0, yaw: 30 }; g.pawn.eye = { pitch: 10, yaw: h.yaw + h.M.GUN.yaw, roll: 0 }; X.tickSeat(g.p, g.pawn, DT, 0, 0); X.tickHeli(h, DT); }
    check(h.alt > 250, 'in the air for the gunner test (' + fmt(h.alt) + ')');
    const e0 = inHull(h, X.gunEye(h));
    if (eyeWant) { check(near(e0, eyeWant, 0.5), 'the AH-64 gunner looks from under the hull (' + e0.map((x) => fmt(x)) + ')'); check(e0[2] < 16, 'below the chin gun\'s turret (z 16.6 on the mesh)'); }
    else check(near(e0, [part.PIVOT[0], part.PIVOT[1] - 22, part.PIVOT[2] + 14.5], 4), 'the door gunner\'s eye behind the receiver (' + e0.map((x) => fmt(x)) + ')');
    let worst = 0, turned = new Set();
    for (const [dy, pit] of [[0, 12], [35, 20], [-35, 20], [team === 3 ? 95 : 55, 30], [team === 3 ? -95 : -55, 30]]) {
      const n0 = {}; for (const k of ['a', 'b', 'c']) { const e = world.get('mv_heli_' + h.tag.slice(0, h.tag.length - 2) + '_snd_' + (h.M.GUN.snd || 'door') + '_' + k); n0[k] = e ? e.inputs.filter((x) => x === 'StartSound').length : 0; }
      const S2 = CONFIG.GUN_STOCK.HELI[h.home], st = S2 ? world.get(h.stockSnd) : null, s0 = st ? st.inputs.filter((x) => x === 'StartSound').length : 0, sp = h.M.GUN.spread; h.M.GUN.spread = 0;
      for (let i = 0; i < 64; i++) { time += DT; X.setTime(time); g.pawn.eye = { pitch: pit, yaw: h.yaw + h.M.GUN.yaw + dy, roll: 0 }; lastRound = null; X.tickSeat(g.p, g.pawn, DT, 0, IN.ATTACK);
        if (lastRound && !h.gun.clamped) worst = Math.max(worst, lineMiss(lastRound, sights.get(g.p.slot).pips.gun)); if (i < 63) X.tickHeli(h, DT); }
      h.M.GUN.spread = sp;
      X.tickHeli(h, DT);                                          // (the part follows the aim with the hull's next step)
      const f = fwdOf(gun.ang), d = X.dgDir(h), off = Math.acos(Math.min(1, f.x * d.x + f.y * d.y + f.z * d.z)) * R2D;
      check(off < (pit > part.DRAW[1] - 3 ? 25 : 1.5) || team === 3, 'the gun part points where the gun shoots (' + fmt(off, 1) + ' deg off at ' + dy + ' / ' + pit + ')');
      turned.add(Math.round(wrap(gun.ang.yaw - h.yaw - h.M.GUN.yaw) / 5) * 5);
      const pv = inHull(h, gun.pos); check(near(pv, part.PIVOT, 0.6), 'the part stays on its pivot (' + pv.map((x) => fmt(x, 1)) + ')');
      let ours = 0; for (const k in n0) { const e = world.get('mv_heli_' + h.tag.slice(0, h.tag.length - 2) + '_snd_' + (h.M.GUN.snd || 'door') + '_' + k); ours += e.inputs.filter((x) => x === 'StartSound').length - n0[k]; }
      const stock = st ? st.inputs.filter((x) => x === 'StartSound').length - s0 : 0;
      check(ours >= 3 && stock === (S2 ? ours : 0), 'one second of fire: ' + ours + ' reports of ours, ' + stock + ' of CS2\'s own');
      h.gun.heat = 0; h.gun.locked = false; h.gun.ammo = h.M.GUN.belt;
    }
    check(turned.size >= 5, 'the gun was seen in ' + turned.size + ' directions (' + [...turned] + ')');
    check(worst < 6, 'rounds meet the crosshair\'s point (' + fmt(worst, 1) + ' u)');
    // (24 Dec) no second emitter for the helicopters; the reports come from the gun itself (here every pad has its airframe, and the side's one set of emitters rides with the last of them)
    if (!CONFIG.GUN_STOCK.HELI[h.home]) check(!h.stockSnd, 'no second emitter');
    for (const k of ['a', 'b', 'c']) { const e = world.get(h.snd[(h.M.GUN.snd || 'door') + '_' + k]), src = e && (e.fired || []).filter((x) => x[0] === 'SetSourceEntity').pop(); check(src && new RegExp('^mv_dgun_' + h.tag.slice(0, -1) + '\\d$').test(src[1]), 'report ' + k + ' comes from the gun part (' + (src && src[1]) + ')'); }
    const eng = world.get(h.snd.rotor), es = eng && (eng.fired || []).filter((x) => x[0] === 'SetSourceEntity').pop(); check(es && new RegExp('^mv_heli_' + h.tag.slice(0, -1) + '\\d$').test(es[1]), 'the rotor is still heard from the hull');
    notes.push((team === 2 ? 'Mi-8TV door gun' : 'AH-64 chin gun') + ': eye ' + e0.map((x) => fmt(x)).join(', ') + '; rounds ' + fmt(worst, 1) + ' u off the crosshair point; part seen at yaw ' + [...turned].join(' / '));
    X.leaveHeli(g.p, g.pawn, ''); for (let i = 0; i < 100; i++) { time += DT; X.setTime(time); X.tickHeli(h, DT); }
    check(Math.abs(wrap(gun.ang.yaw - h.yaw - h.M.GUN.yaw)) < 6, 'nobody at it: the gun back at rest');
    // a map without the part: everything as before, nothing thrown
    const keep = h.dgun; h.dgun = undefined; const g2 = seat(h, 1); g2.pawn.eye = { pitch: 15, yaw: h.yaw + h.M.GUN.yaw, roll: 0 }; lastRound = null; X.tickSeat(g2.p, g2.pawn, DT, 0, IN.ATTACK);
    check(lastRound && near(inHull(h, lastRound.start), h.M.GUN.muzzle, 1.5), 'no part on the map: the round leaves the old muzzle'); h.dgun = keep;
    unseatAll();
  }
  const h = heliOf(2, 1), pe = inHull(h, X.pilotEye(h)); check(Math.abs(pe[0] - 162) < 0.5 && Math.abs(pe[1] - 22) < 0.5 && Math.abs(pe[2] - 87) < 0.5, 'the Mi-8 pilot\'s eye in his seat, under the cockpit roof (' + pe.map((x) => fmt(x)) + ')');
});
// (24 Dec) the state the guns were tested in and stood still: one man alone, in the gunner's seat of an airframe on its pad, engine off, nobody at the
// stick. The scenario above always had a pilot aboard and flew, so it never came through the landed branch of tickHeliCore, which places nothing
scenario('gun parts on the ground: a man alone at the gun, engine off', () => {
  const yawOf = (h, g) => wrap(g.ang.yaw - h.yaw - h.M.GUN.yaw);
  for (const team of [2, 3]) {
    const h = heliOf(team, 1), gun = world.get('mv_dgun_' + h.tag), what = team === 2 ? 'Mi-8 door gun' : 'AH-64 chin gun'; X.respawnHeli(h); h.rotorSpeed = 0;
    const aim = (r, dy, pit, n, keys) => { for (let i = 0; i < n; i++) step(h, [r], () => { r.pawn.eye = { pitch: pit, yaw: h.yaw + h.M.GUN.yaw + dy, roll: 0 }; r.pawn.keys = keys || 0; }); };
    const g = seat(h, 1); aim(g, 0, 5, 20);
    check(h.landed && h.rotorSpeed === 0 && h.seats[0].slot < 0, what + ': on the pad, engine off, nobody at the stick');
    const cam0 = { ...g.p.cam.pos }, seen = [];
    for (const [dy, pit] of [[-35, 20], [35, 5], [0, 25]]) {
      aim(g, dy, pit, 40, IN.ATTACK); const y = yawOf(h, gun), d = X.dgDir(h), f = fwdOf(gun.ang), off = Math.acos(Math.min(1, f.x * d.x + f.y * d.y + f.z * d.z)) * R2D; seen.push(y);
      check(Math.abs(y - dy) < 8, what + ' on the pad: aimed ' + dy + ' deg along, the part stands at ' + fmt(y, 1)); check(off < 1.5 || pit > h.M.GUN.PART.DRAW[1] - 3, what + ' on the pad: ' + fmt(off, 1) + ' deg off the line it shoots along');
      if (h.M.GUN.PART.EYE) { const e = X.gunEye(h), c = g.p.cam.pos; check(Math.hypot(e.x - c.x, e.y - c.y, e.z - c.z) < 0.5, 'the gunner\'s camera goes round with the gun (' + fmt(Math.hypot(e.x - c.x, e.y - c.y, e.z - c.z), 1) + ' u from its eye)'); }
    }
    if (h.M.GUN.PART.EYE) check(Math.hypot(g.p.cam.pos.x - cam0.x, g.p.cam.pos.y - cam0.y) > 1, 'the camera moved at all');
    const m0 = gun.moves || 0; aim(g, 0, 25, 64); check((gun.moves || 0) - m0 <= 2, 'a gun held still is not sent again (' + ((gun.moves || 0) - m0) + ' moves in a second)');
    X.leaveHeli(g.p, g.pawn, ''); for (let i = 0; i < 20; i++) step(h, []); check(Math.abs(yawOf(h, gun)) < 1, what + ' on the pad: back at rest when he is out (' + fmt(yawOf(h, gun), 1) + ')');
    check(logs.some((l) => l.includes('gun part ' + h.tag) && / turned \d+ deg/.test(l)), 'the console says by how much the part turned');
    // the AH-64's pilot, alone, engine not up yet: the chin gun looks where he looks
    if (h.M.PILOT_GUN === 'chin') { const p1 = seat(h, 0); aim2(p1, 40); check(Math.abs(yawOf(h, gun) - 40) < 8, 'the chin gun follows the lone pilot\'s look on the pad (' + fmt(yawOf(h, gun), 1) + ')'); X.leaveHeli(p1.p, p1.pawn, ''); }
    function aim2(r, dy) { for (let i = 0; i < 64; i++) step(h, [r], () => { r.pawn.eye = { pitch: 10, yaw: h.yaw + dy, roll: 0 }; r.pawn.keys = 0; }); }
    for (let i = 0; i < 20; i++) step(h, []);
    // the console command: every airframe's part swings with nobody aboard, and the line says what the entity itself reports
    logs.length = 0; X.dgTest('sweep'); let lo = 999, hi = -999; for (let i = 0; i < 64 * 7; i++) { step(h, []); lo = Math.min(lo, yawOf(h, gun)); hi = Math.max(hi, yawOf(h, gun)); }
    check(hi - lo > 60, 'mv_dgun sweep swings it ' + fmt(hi - lo) + ' deg'); check(Math.abs(yawOf(h, gun)) < 1, 'and puts it back');
    check(logs.some((l) => l.includes('mv_dgun ' + h.tag) && l.includes('MOVES')), 'mv_dgun says that it moves: ' + (logs.find((l) => l.includes('mv_dgun ' + h.tag)) || 'nothing'));
    const keep = gun.Move; gun.Move = () => {}; logs.length = 0; X.dgTest('sweep'); for (let i = 0; i < 64 * 7; i++) step(h, []); gun.Move = keep;
    check(logs.some((l) => l.includes('mv_dgun ' + h.tag) && l.includes('STANDS STILL')), 'and says so when the entity does not turn');
    for (let i = 0; i < 20; i++) step(h, []); X.respawnHeli(h); unseatAll(); notes.push(what + ' on the pad, one man, engine off: part seen at ' + seen.map((x) => fmt(x)).join(' / ') + ' deg');
  }
});
scenario('arcade fallback still flies', () => {
  CONFIG.HELI.MODEL = 'arcade';
  const h = heliOf(3, 3); resetHeli(h, { x: 3000, y: 2500, z: 0 }, 0);
  const pl = seat(h, 0);
  pl.pawn.keys = IN.JUMP; run(h, [pl], 3); pl.pawn.keys = IN.FORWARD; run(h, [pl], 3); pl.pawn.keys = 0;
  check(!h.landed && h.alt > 300 && h.speed > 300, 'arcade: climbs and moves (alt ' + fmt(h.alt) + ', ' + fmt(h.speed) + ' u/s)');
  check(Number.isFinite(h.coll) && Number.isFinite(h.ias) && Array.isArray(h.warns), 'arcade fills the instrument fields');
  unseatAll();
  CONFIG.HELI.MODEL = 'sim';
});

// overhaul 2: one live helicopter a side, the preferred airframes, the spare props parked, any own pad repairs; the pilot's kit on exit;
// the Apache eye outside the windscreen; the sound emitters bound to the hull and the engine sounds switched on their edges
scenario('overhaul 2: one a side, pilot kit, Apache eye, sound states', () => {
  CONFIG.HELI.PER_SIDE = PER_SIDE0; X.loadHelis();
  check(X.helis[2].length === 1 && X.helis[3].length === 1, 'one live helicopter a side (' + X.helis[2].length + '/' + X.helis[3].length + ')');
  check(X.helis[2][0].kind === 'hip_gun' && X.helis[3][0].kind === 'apache', 'the armed Mi-8 and the Apache are the live ones (' + X.helis[2][0].kind + ', ' + X.helis[3][0].kind + ')');
  const spare = world.get('mv_heli_t_' + X.activePads(2).all.find((n) => !X.activePads(2).live.includes(n)));      // (PT9: the live T pad is pad 1 on the PT9 layout)
  check(spare && spare.pos.z < -1000 && X.helis[2][0].pads.length === X.padCount(2), 'the spare props are parked, their pads kept as landing spots (' + X.helis[2][0].pads.length + ' of ' + X.padCount(2) + ' pads)');
  const h = X.helis[3][0]; resetHeli(h, padPos('mv_pad_ct_' + h.n), 0);
  const e = X.pilotEye(h), o = { x: h.pos.x, y: h.pos.y, z: h.pos.z + h.groundOff }, B = h.B, d = { x: e.x - o.x, y: e.y - o.y, z: e.z - o.z };
  const ef = [d.x * B.f.x + d.y * B.f.y + d.z * B.f.z, d.x * B.l.x + d.y * B.l.y + d.z * B.l.z, d.x * B.u.x + d.y * B.u.y + d.z * B.u.z];
  check(Math.abs(ef[0] - 158) < 1 && Math.abs(ef[1]) < 1 && Math.abs(ef[2] - 112) < 1, 'Apache pilot eye at (158, 0, 112) in the nose frame (' + ef.map((x) => fmt(x)).join(', ') + ')');
  h.rotorSpeed = 0;                                                     // from cold: the turbine start plays
  const rot = world.get('mv_heli_ct_snd_rotor');
  const pl = seat(h, 0);
  pl.pawn.keys = IN.JUMP; run(h, [pl], 3); pl.pawn.keys = 0;
  check(rot.inputs.includes('SetSourceEntity') && rot.inputs.includes('StartSound'), 'the rotor loop emitter is bound to the hull and started');
  check(world.get('mv_heli_ct_snd_start').inputs.includes('StartSound') && world.get('mv_heli_ct_snd_cockpit').inputs.includes('StartSound'), 'turbine start and cockpit loop play (' + JSON.stringify(h.aud) + ')');
  h.inp = null; for (let i = 0; i < 64 * 20 && !h.landed; i++) { time += DT; X.setTime(time); h.inp = X.letDown(h); X.tickHeli(h, DT); }
  // (integration pass: the pilot's medi-shot comes with his deploy (equip, CONFIG.AID.PILOT) and rides through the seat with the grenades;
  // this harness seats him without a deploy, so he boards holding the one his deploy gave him)
  if (CONFIG.AID && CONFIG.AID.ON && CONFIG.AID.PILOT && pl.p.stowed) pl.p.nadesHeld = ['weapon_healthshot'];
  pl.p.deployedAt = 5; X.leaveHeli(pl.p, pl.pawn, '');
  check(pl.pawn.FindWeapon(CONFIG.KITS.smg.weapon[3]) && !pl.pawn.FindWeapon('weapon_hkp2000') && pl.pawn.FindWeapon('weapon_healthshot'), 'a CT pilot out of the Apache carries the submachine gun of the MEDIC, no pistol, and a medi-shot');
  const again = seat(h, 0); again.p.deployedAt = 5; X.leaveHeli(again.p, again.pawn, '');
  X.damageHeli(h, 1000, -1);
  check(!h.aud.rot || h.state !== 'dead', 'the rotor loop is stopped with the airframe');
  unseatAll();
});

// overhaul 2 integration: guided missiles in the flight model's world. An AI-flown Apache holds the T Mi-8TV inside its nose cone: it
// locks after LOCK_TIME x AI_LOCK s, fires one locked missile that homes onto the (moving) target and takes HELI hp; a missile command
// guided by a human pilot follows his crosshair point; the pad re-arms the rails
scenario('overhaul 2: missiles (AI lock, homing, unlocked shot, re-arm)', () => {
  CONFIG.HELI.PER_SIDE = PER_SIDE0; X.loadHelis(); groundZ = () => 0;
  const ha = X.helis[3][0], ht = X.helis[2][0], MS = X.mslCfg(ha);
  check(!!MS && ha.msl === MS.COUNT && ht.msl === X.mslCfg(ht).COUNT, 'both live airframes carry missiles (' + ha.msl + ' / ' + ht.msl + ')');
  resetHeli(ha, { x: 0, y: -2000, z: 900 }, 90); ha.landed = false; ha.state = 'flying'; ha.alt = 700;
  resetHeli(ht, { x: 0, y: 600, z: 960 }, -90); ht.landed = false; ht.state = 'flying'; ht.alt = 700;
  const bot = seat(ha, 0, true); ha.ai = { state: 'attack' };
  const m0 = X.stats.missiles, hp0 = ht.hp; let t = 0, hitAt = 0;
  while (t < 10 && !hitAt) {
    time += DT; X.setTime(time); t += DT;
    ha.pos = { x: 0, y: -2000, z: 900 }; ha.vel = { x: 0, y: 0, z: 0 }; ha.yaw = 90; ha.pitch = 0; ha.roll = 0; ha.landed = false; ha.state = 'flying';
    ht.pos = { x: 60 * t, y: 600, z: 960 }; ht.vel = { x: 60, y: 0, z: 0 }; ht.landed = false; ht.state = 'flying';
    X.tickHeli(ha, DT); X.tickRockets(DT);
    if (ht.hp < hp0) hitAt = t;
  }
  check(X.stats.missiles === m0 + 1 && X.stats.mslLocked > 0, 'the AI pilot fired one locked missile (' + (X.stats.missiles - m0) + ')');
  check(hitAt > MS.LOCK_TIME * MS.AI_LOCK && hitAt < 6, 'it homed onto the crossing helicopter (hit at ' + hitAt.toFixed(2) + ' s, ' + Math.round(hp0 - ht.hp) + ' hp)');
  check(hp0 - ht.hp >= MS.HELI - 0.01, 'a hit takes at least HELI hp (' + Math.round(hp0 - ht.hp) + ')');
  notes.push('missile (AI): locked and hit a target crossing at 60 u/s, 2600 u out, in ' + hitAt.toFixed(2) + ' s');
  ha.ai = null; unseatAll();
  // (overhaul 4: no command guidance) a missile launched with no target flies to the crosshair point it was launched toward, straight
  resetHeli(ha, { x: 0, y: -2000, z: 900 }, 90); ha.landed = false; ha.state = 'flying'; ha.alt = 700;
  ht.state = 'parked'; ht.landed = true; ht.pos = { x: 6000, y: 6000, z: 0 };
  const pl = seat(ha, 0); ha.mslAt = 0;
  ha.mslAim = { x: 0, y: 2500, z: 0 }; ha.mslTgt = null;
  check(X.fireMissile(ha, pl.p.slot, false), 'an unlocked launch');
  const r = X.rockets[X.rockets.length - 1];
  let last = null;
  for (let i = 0; i < 64 * 6 && X.rockets.includes(r); i++) {
    time += DT; X.setTime(time);
    ha.pos = { x: 0, y: -2000, z: 900 }; ha.vel = { x: 0, y: 0, z: 0 }; ha.landed = false; ha.state = 'flying';
    if (i === 32) ha.mslAim = { x: 600, y: 2500, z: 0 };            // a crosshair moved after the launch no longer steers it
    X.tickRockets(DT); last = { ...r.pos };
  }
  check(!X.rockets.includes(r) && last && Math.hypot(last.x, last.y - 2500) < 150, 'it flew straight to the launch crosshair point, ignoring a later one (came down at ' + (last ? Math.round(last.x) + ', ' + Math.round(last.y) : '?') + ')');
  // re-arm: on the pad, one missile at a time, REARM_TIME for a full load
  resetHeli(ha, ha.pad.pos, ha.pad.yaw); ha.msl = 0; ha.mslAcc = 0;
  const t1 = time; let full = 0;
  for (let i = 0; i < 64 * (MS.REARM_TIME + 5) && !full; i++) { time += DT; X.setTime(time); ha.inp = null; X.tickHeli(ha, DT); if (ha.msl === MS.COUNT) full = time - t1; }
  check(full > MS.REARM_TIME * 0.9 && full < MS.REARM_TIME + 2, 'the pad re-armed the rails in ' + full.toFixed(1) + ' s (REARM_TIME ' + MS.REARM_TIME + ')');
  unseatAll();
});

// fix pass (review of overhaul 2): missile geometry. A lock off the nose is refused (GATE); a homing missile at a target inside the gate,
// crossing at up to 500 u/s, hits from 800 to 3,000 u; a forced homing shot at a target straight behind leaves forward, not backwards;
// command shots 37 and 51 deg below the nose come down inside the blast radius.
scenario('fix pass: missile gate, off-boresight homing, unlocked shots fly straight', () => {
  CONFIG.HELI.PER_SIDE = PER_SIDE0; X.loadHelis(); groundZ = () => 0;
  const ha = X.helis[3][0], ht = X.helis[2][0], MS = X.mslCfg(ha);
  const S0 = { x: 0, y: -2000, z: 1500 };
  const hold = (h, pos, yaw) => { h.pos = { ...pos }; h.vel = { x: 0, y: 0, z: 0 }; h.yaw = yaw; h.pitch = 0; h.roll = 0; h.landed = false; h.state = 'flying'; };
  const place = (h, pos, yaw) => { resetHeli(h, pos, yaw); h.landed = false; h.state = 'flying'; h.alt = pos.z; };
  place(ha, S0, 90); ha.tick = 0;
  const flyT = (ang, D) => { const a = (90 + ang) * D2R; return { x: S0.x + Math.cos(a) * D, y: S0.y + Math.sin(a) * D, z: S0.z + 40 }; };
  // the gate: the target 90 deg off the nose, the look line on it, 2 s of seeking: never a lock
  place(ht, flyT(90, 1500), 0);
  let st = 'off', locked = false;
  for (let i = 0; i < 128; i++) { time += DT; X.setTime(time); hold(ha, S0, 90); X.tickHeli(ha, DT); ha.tick++;
    const c = { x: ha.pos.x, y: ha.pos.y, z: ha.pos.z + 100 }, d = { x: ht.pos.x - c.x, y: ht.pos.y - c.y, z: ht.pos.z + CONFIG.HELI.HIT_UP - c.z }, l = Math.hypot(d.x, d.y, d.z);
    st = X.mslTrack(ha, c, { x: d.x / l, y: d.y / l, z: d.z / l }, MS, MS.CONE, false); if (st === 'lock') locked = true; }
  check(!locked && st === 'seek' && ha.mslOff, 'a target 90 deg off the nose is seen but never locked (state ' + st + ', off-nose ' + ha.mslOff + ', GATE ' + MS.GATE + ')');
  // homing inside the gate
  const res = [];
  for (const ang of [0, 20, MS.GATE - 5]) for (const D of [800, 1500, 3000]) for (const vc of [0, 500]) {
    place(ha, S0, 90); place(ht, flyT(ang, D), 0); ht.hp = ht.maxHp; ha.msl = MS.COUNT; ha.mslAt = 0; ha.mslTgt = ht;
    const a = (90 + ang) * D2R, cross = { x: -Math.sin(a) * vc, y: Math.cos(a) * vc, z: 0 };
    const h0 = X.stats.mslHeliHits;
    X.fireMissile(ha, -1, true);
    let hit = false;
    for (let i = 0; i < 64 * 7 && !hit; i++) { time += DT; X.setTime(time); hold(ha, S0, 90);
      ht.pos = { x: ht.pos.x + cross.x * DT, y: ht.pos.y + cross.y * DT, z: ht.pos.z }; ht.vel = { ...cross }; ht.state = 'flying'; ht.landed = false;
      X.tickRockets(DT); hit = X.stats.mslHeliHits > h0; }
    for (const q of X.rockets.slice()) if (q.guide) X.rockets.splice(X.rockets.indexOf(q), 1);
    res.push({ ang, D, vc, hit });
  }
  const miss = res.filter((r) => !r.hit);
  check(!miss.length, 'homing inside the gate hits at 0 / 20 / ' + (MS.GATE - 5) + ' deg, 800-3000 u, crossing 0 / 500 u/s (' + (res.length - miss.length) + '/' + res.length + (miss.length ? '; missed ' + miss.map((r) => r.ang + 'deg ' + r.D + 'u ' + r.vc + 'u/s').join(', ') : '') + ')');
  notes.push('missile geometry: ' + (res.length - miss.length) + '/' + res.length + ' homing shots inside the ' + MS.GATE + ' deg gate hit (to 3000 u, crossing to 500 u/s)');
  // a forced homing shot at a target straight behind leaves forward (RAIL), and turns round without a one-tick flip
  place(ha, S0, 90); place(ht, flyT(178, 1500), 0); ha.mslAt = 0; ha.msl = MS.COUNT; ha.mslTgt = ht;
  X.fireMissile(ha, -1, true);
  const r = X.rockets[X.rockets.length - 1], v = r.vel, vl = Math.hypot(v.x, v.y, v.z);
  const offNose = Math.acos(Math.max(-1, Math.min(1, v.y / vl))) * R2D;
  let maxStep = 0, prev = { x: v.x / vl, y: v.y / vl, z: v.z / vl };
  for (let i = 0; i < 64 * 3 && X.rockets.includes(r); i++) { time += DT; X.setTime(time); hold(ha, S0, 90); X.tickRockets(DT);
    const l = Math.hypot(r.vel.x, r.vel.y, r.vel.z), n = { x: r.vel.x / l, y: r.vel.y / l, z: r.vel.z / l }; maxStep = Math.max(maxStep, angBetween(prev, n)); prev = n; }
  for (const q of X.rockets.slice()) if (q.guide) X.rockets.splice(X.rockets.indexOf(q), 1);
  check(offNose <= MS.RAIL + 0.5 && maxStep <= MS.TURN_MAX / 64 + 0.5, 'a shot at a target behind leaves ' + fmt(offNose, 1) + ' deg off the nose (RAIL ' + MS.RAIL + '), at most ' + fmt(maxStep, 2) + ' deg a tick');
  // (overhaul 4) unlocked shots from a hover fly straight: 15 deg below the nose it lands on the crosshair point; 51 deg below it leaves
  // FREE_RAIL deg off the nose and keeps that line (no turn: an unguided missile never curves)
  ht.state = 'parked'; ht.landed = true; ht.pos = { x: 6000, y: 6000, z: 0 };
  for (const [up, ahead] of [[300, 1120], [1000, 800]]) {
    const P0 = { x: 0, y: -2000, z: up };
    place(ha, P0, 90); ha.mslAt = 0; ha.msl = MS.COUNT; ha.mslTgt = null; ha.seats[0].slot = -1;
    ha.B = { f: { x: 0, y: 1, z: 0 }, l: { x: -1, y: 0, z: 0 }, u: { x: 0, y: 0, z: 1 } };     // level, nose +y (resetHeli keeps the last pose's basis)
    const aim = { x: 0, y: -2000 + ahead, z: 0 }; ha.mslAim = aim;
    X.fireMissile(ha, -1, false);
    const m = X.rockets[X.rockets.length - 1]; let last = null, maxTurn = 0, pv = null;
    for (let i = 0; i < 64 * 6 && X.rockets.includes(m); i++) { time += DT; X.setTime(time); hold(ha, P0, 90); X.tickRockets(DT); last = { ...m.pos };
      const l = Math.hypot(m.vel.x, m.vel.y, m.vel.z), n = { x: m.vel.x / l, y: m.vel.y / l, z: m.vel.z / l }; if (pv) maxTurn = Math.max(maxTurn, angBetween(pv, n)); pv = n; }
    const down = Math.atan2(up, ahead) * R2D, d = last ? Math.hypot(last.x - aim.x, last.y - aim.y, last.z - aim.z) : 1e9;
    if (down <= MS.FREE_RAIL) check(d < MS.BLAST, 'an unlocked shot ' + fmt(down) + ' deg below the nose lands ' + fmt(d) + ' u from the crosshair point');
    check(maxTurn < 0.05, 'an unlocked shot ' + fmt(down) + ' deg below the nose flies straight (largest turn ' + fmt(maxTurn, 3) + ' deg a tick)');
    notes.push('missile unlocked ' + up + ' u up / ' + ahead + ' u ahead (' + fmt(down) + ' deg down): ' + fmt(d) + ' u off the crosshair point (FREE_RAIL ' + MS.FREE_RAIL + ')');
  }
  unseatAll();
});

// fix pass: the engine sound states follow the engine command. From cold: the turbine start, the rotor loop only START_LOOP s later; the
// pilot out on the pad: the stop at once and the rotor loop off within STOP_OVERLAP s; a respawned airframe makes no sound on its pad.
scenario('fix pass: engine sound timing', () => {
  CONFIG.HELI.PER_SIDE = PER_SIDE0; X.loadHelis(); groundZ = () => 0;
  const h = X.helis[3][0], C = CONFIG.HELI.SOUND; resetHeli(h, padPos('mv_pad_ct_' + h.n), 0); h.rotorSpeed = 0;
  const em = (r) => world.get('mv_heli_ct_snd_' + r), count = (r, inp) => em(r) ? em(r).inputs.filter((x) => x === inp).length : 0;
  const st0 = count('start', 'StartSound'), r0 = count('rotor', 'StartSound');
  const pl = seat(h, 0); let tRot = -1, t = 0;
  for (let i = 0; i < 64 * 5; i++) { step(h, [pl]); t += DT; if (tRot < 0 && count('rotor', 'StartSound') > r0) tRot = t; }
  check(count('start', 'StartSound') === st0 + 1, 'one turbine start from cold');
  check(tRot >= C.START_LOOP - 0.05 && tRot <= C.START_LOOP + 0.1, 'the rotor loop comes in ' + fmt(tRot, 2) + ' s after the start (START_LOOP ' + C.START_LOOP + ')');
  const s0 = count('stop', 'StartSound'), ro0 = count('rotor', 'StopSound');
  pl.p.deployedAt = 5; X.leaveHeli(pl.p, pl.pawn, ''); let tStop = -1, tOff = -1; t = 0;
  for (let i = 0; i < 64 * 4; i++) { time += DT; X.setTime(time); X.tickHeli(h, DT); t += DT; if (tStop < 0 && count('stop', 'StartSound') > s0) tStop = t; if (tOff < 0 && count('rotor', 'StopSound') > ro0) tOff = t; }
  check(tStop >= 0 && tStop < 0.05, 'the turbine stop plays as the pilot gets out (' + fmt(tStop, 2) + ' s)');
  check(tOff >= 0 && tOff - tStop <= C.STOP_OVERLAP + 0.05, 'the rotor loop ends ' + fmt(tOff - tStop, 2) + ' s into the stop (STOP_OVERLAP ' + C.STOP_OVERLAP + ')');
  // a round reset with the engine on: the fresh airframe on its pad plays no shutdown
  const pl2 = seat(h, 0); run(h, [pl2], 4); unseatAll();
  const s1 = count('stop', 'StartSound'); h.aud.eng = true;
  X.respawnHeli(h); h.rotorSpeed = 0;
  for (let i = 0; i < 64; i++) { time += DT; X.setTime(time); X.tickHeli(h, DT); }
  check(count('stop', 'StartSound') === s1, 'a respawned airframe plays no turbine stop on its pad (' + (count('stop', 'StartSound') - s1) + ')');
});

// ------------------------------------------------------------------ overhaul 4 (docs/OVERHAUL_4.md 4-8, heli weapons track)
// a stand-in soldier for the rocket tests: a roster entry whose pawn keeps its health
function soldier(slot, team, pos) {
  const c = new Ctl(slot, team, true); ctls[slot] = c;
  const pw = c.pawn; pw.pos = { ...pos }; pw.hp = 100;
  pw.TakeDamage = (o) => { if (pw.hp > 0) pw.hp -= o.damage; return o.damage; }; pw.IsAlive = () => pw.hp > 0; pw.GetHealth = () => Math.max(0, pw.hp);
  const p = X.P(slot); p.ctl = c; p.bot = true; p.team = team; p.deployed = true;
  return { slot, p, pawn: pw, alive: true, team, pos: { ...pos }, seated: false, bot: true };
}
const flyAt = (h, pos, yaw) => { resetHeli(h, pos, yaw); h.landed = false; h.state = 'flying'; h.alt = pos.z; h.hold = true; h.holdZ = pos.z; };
// one rocket from a point straight down onto a ground point (a 60 deg dive), run to its burst
function rocketAt(team, slot, ground, warhead) {
  const R = CONFIG.HELI.ROCKET, W = warhead || R, a = 60 * D2R;
  const from = { x: ground.x - Math.cos(a) * 600, y: ground.y, z: ground.z + Math.sin(a) * 600 }, d = { x: Math.cos(a), y: 0, z: -Math.sin(a) };
  X.launchRocket({ pos: from, vel: { x: d.x * R.SPEED, y: 0, z: d.z * R.SPEED }, team, slot, grav: 0, blast: W.BLAST, damage: W.DAMAGE, heli: W.HELI, life: 3,
                   gunRadius: W.GUN_DISABLE, direct: warhead ? 0 : R.DIRECT, src: warhead ? 'helibarrage' : 'helirocket' });
  const r = X.rockets[X.rockets.length - 1];
  for (let i = 0; i < 64 * 3 && X.rockets.includes(r); i++) { time += DT; X.setTime(time); X.tickRockets(DT); }
}
scenario('overhaul 4: rockets: 4 a pad stop, single, pods L R L R, re-armed one at a time', () => {
  CONFIG.HELI.PER_SIDE = PER_SIDE0; X.loadHelis(); groundZ = () => 0;
  const R = CONFIG.HELI.ROCKET;
  for (const h of [X.helis[3][0], X.helis[2][0]]) {
    check(h.M.ROCKETS === 4 && h.rockets === 4, h.M.label + ' carries 4 rockets (' + h.rockets + ')');
    flyAt(h, { x: 0, y: -2000, z: 1500 }, 90);
    const pl = seat(h, 0); pl.pawn.eye = { pitch: 10, yaw: 90, roll: 0 };
    const n0 = X.rockets.length, launches = [];
    let held = 0;
    for (let i = 0; i < 64 * 3; i++) {            // MOUSE1 held for 3 s
      pl.pawn.keys = IN.ATTACK; step(h, [pl]); held += DT;
      const before = launches.length;
      for (const r of X.rockets.slice(n0)) if (!r._seen) { r._seen = true; launches.push({ t: time, local: (r.pos.x - h.pos.x) * Math.cos((h.yaw + 90) * D2R) + (r.pos.y - h.pos.y) * Math.sin((h.yaw + 90) * D2R) }); }
      if (launches.length > before + 1) break;
    }
    pl.pawn.keys = 0; step(h, [pl]);
    const sides = launches.map((q) => q.local > 0 ? 'L' : 'R').join('');
    const gaps = launches.slice(1).map((q, k) => q.t - launches[k].t);
    check(launches.length === 4 && h.rockets === 0, h.M.label + ': MOUSE1 held 3 s fires exactly 4 rockets (' + launches.length + ', left ' + h.rockets + ')');
    check(sides === 'LRLR', h.M.label + ': the pods alternate left, right (' + sides + ')');
    check(gaps.every((g) => g >= R.INTERVAL - 0.02), h.M.label + ': one at a time, ' + R.INTERVAL + ' s apart (' + gaps.map((g) => fmt(g, 2)).join(', ') + ')');
    const r1 = X.rockets.length; pl.pawn.keys = IN.ATTACK; run(h, [pl], 1); pl.pawn.keys = 0;
    check(X.rockets.length === r1, h.M.label + ': empty, MOUSE1 fires nothing until a pad stop');
    // in the field on the ground (not a pad): nothing comes back; on the own pad: one at a time, all 4 in REARM_TIME
    resetHeli(h, { x: 0, y: -2000, z: 0 }, 90); h.rockets = 0; h.rearmAcc = 0;
    for (let i = 0; i < 64 * 10; i++) { time += DT; X.setTime(time); h.inp = null; X.tickHeli(h, DT); }
    check(h.rockets === 0, h.M.label + ': no re-arm away from a pad (' + h.rockets + ')');
    resetHeli(h, h.pad.pos, h.pad.yaw); h.rockets = 0; h.rearmAcc = 0;
    const t1 = time; let full = 0, steps = 0, prev = 0;
    for (let i = 0; i < 64 * 30 && !full; i++) { time += DT; X.setTime(time); h.inp = null; X.tickHeli(h, DT); if (h.rockets !== prev) { steps++; prev = h.rockets; } if (h.rockets === 4) full = time - t1; }
    const RT = h.M.REARM_TIME || CONFIG.HELI.REARM_TIME;
    check(full > RT * 0.9 && full < RT + 1 && steps === 4, h.M.label + ': the pad re-armed 4 rockets one at a time in ' + fmt(full, 1) + ' s (REARM_TIME ' + RT + ', ' + steps + ' steps)');
    unseatAll();
  }
});
scenario('overhaul 4: rocket warhead: a near miss does not kill a man, a direct hit does; the barrage still does', () => {
  CONFIG.HELI.PER_SIDE = PER_SIDE0; X.loadHelis(); groundZ = () => 0;
  const B = CONFIG.HELI.BARRAGE, rows = [];
  ctls[40] = new Ctl(40, 3, false); X.P(40).ctl = ctls[40]; X.P(40).team = 3;
  for (const [what, off, brg] of [['direct', 0, false], ['near-direct 30 u', 30, false], ['near miss 50 u', 50, false], ['near miss 60 u', 60, false], ['near miss 100 u', 100, false], ['barrage 60 u', 60, true], ['barrage 120 u', 120, true]]) {
    const man = soldier(41, 2, { x: 0, y: 0, z: 0 });
    X.setRoster([man]);
    // direct: the rocket's path through his chest; near misses: the burst on the ground `off` u beside him (y)
    rocketAt(3, 40, { x: 0, y: off, z: 0 }, brg ? B : null);
    rows.push({ what, hp: Math.max(0, man.pawn.hp) });
  }
  X.setRoster([]);
  const hp = Object.fromEntries(rows.map((r) => [r.what, r.hp]));
  check(hp['direct'] <= 0, 'a direct rocket hit kills (hp left ' + hp['direct'] + ')');
  // (overhaul 4 fix pass: a direct hit is the rocket's path through the body (two DIRECT_R spheres, hips and chest, inside the 32-u hull);
  // a burst 30 u beside his feet passes outside it and only the small blast reaches him)
  check(hp['near-direct 30 u'] > 0, 'a rocket 30 u beside his feet (outside his body) leaves him alive (' + fmt(hp['near-direct 30 u']) + ' hp)');
  check(hp['near miss 50 u'] > 0 && hp['near miss 60 u'] > 0 && hp['near miss 100 u'] > 0, 'a rocket 50 / 60 / 100 u away leaves him alive (' + [50, 60, 100].map((d) => hp['near miss ' + d + ' u']).map((x) => fmt(x)).join(' / ') + ' hp)');
  check(hp['barrage 60 u'] <= 0, 'a barrage rocket 60 u away still kills (the mv-1.0.1 warhead)');
  notes.push('rocket vs a man (hp left of 100): ' + rows.map((r) => r.what + ' ' + fmt(r.hp)).join(', '));
});
// (overhaul 4 fix pass, review 4) a hovering pilot with the CCIP held exactly on a man standing still: the pods' dispersion
// (ROCKET.SPREAD_MIN, gaussian per axis as fireRockets) and the body hit test must leave at most about 30 % kills per rocket
scenario('overhaul 4 fix pass: rockets are poor against a man standing still (hover 1500 u out, 400 u up, perfect aim)', () => {
  CONFIG.HELI.PER_SIDE = PER_SIDE0; X.loadHelis(); groundZ = () => 0;
  const R = CONFIG.HELI.ROCKET, s = Math.max(0.008, R.SPREAD_MIN || 0);
  let sd = 4242; const rnd = () => { sd = (sd * 1103515245 + 12345) % 2147483648; return sd / 2147483648; };
  const g = () => { let u = 0; while (u === 0) u = rnd(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * rnd()); };
  const from = { x: -1500, y: 0, z: 400 };
  // the launch line whose ground point is the man's feet (the CCIP), with the rocket's own gravity
  let d = { x: 1500, y: 0, z: -400 }; { const l = Math.hypot(d.x, d.z); d = { x: d.x / l, y: 0, z: d.z / l }; }
  for (let it = 0; it < 40; it++) {
    let p = { ...from }, v = { x: d.x * R.SPEED, y: 0, z: d.z * R.SPEED };
    while (p.z > 0) { v.z -= R.GRAVITY * DT; p = { x: p.x + v.x * DT, y: 0, z: p.z + v.z * DT }; }
    if (Math.abs(p.x) < 1) break;
    d = { x: d.x, y: 0, z: d.z - p.x / 6000 }; const l = Math.hypot(d.x, d.z); d = { x: d.x / l, y: 0, z: d.z / l };
  }
  ctls[40] = new Ctl(40, 3, false); X.P(40).ctl = ctls[40]; X.P(40).team = 3;
  const N = 160; let kills = 0, hpSum = 0;
  for (let k = 0; k < N; k++) {
    const man = soldier(41, 2, { x: 0, y: 0, z: 0 }); X.setRoster([man]);
    const dd = { x: d.x + g() * s, y: d.y + g() * s, z: d.z + g() * s }, l = Math.hypot(dd.x, dd.y, dd.z);
    X.launchRocket({ pos: from, vel: { x: dd.x / l * R.SPEED, y: dd.y / l * R.SPEED, z: dd.z / l * R.SPEED }, team: 3, slot: 40, grav: R.GRAVITY, blast: R.BLAST, damage: R.DAMAGE,
                     heli: R.HELI, life: R.LIFE, gunRadius: R.GUN_DISABLE, direct: R.DIRECT, src: 'helirocket' });
    const r = X.rockets[X.rockets.length - 1];
    for (let i = 0; i < 64 * 3 && X.rockets.includes(r); i++) { time += DT; X.setTime(time); X.tickRockets(DT); }
    if (man.pawn.hp <= 0) kills++;
    hpSum += Math.max(0, man.pawn.hp);
  }
  X.setRoster([]);
  check(kills / N <= 0.30, 'rockets from a hover at a man standing still kill at most 30 % (' + Math.round(100 * kills / N) + ' % of ' + N + ', spread ' + s + ')');
  notes.push('rockets vs a man standing still, hover 1500 u out 400 u up, CCIP on his feet: ' + Math.round(100 * kills / N) + ' % kills of ' + N + ', mean hp left ' + Math.round(hpSum / N));
});
scenario('overhaul 4: missiles: MOUSE1 at a LOCK homes and visibly curves; MOUSE1 without one fires a rocket', () => {
  CONFIG.HELI.PER_SIDE = PER_SIDE0; X.loadHelis(); groundZ = () => 0;
  const ha = X.helis[3][0], ht = X.helis[2][0], MS = X.mslCfg(ha);
  const S0 = { x: 0, y: -2000, z: 1500 };
  flyAt(ha, S0, 90); ha.msl = MS.COUNT; ha.tick = 0;
  const pl = seat(ha, 0);
  // no lock: MOUSE1 = one rocket, no missile
  ht.state = 'parked'; ht.landed = true; ht.pos = { x: 6000, y: 6000, z: 0 };
  pl.pawn.eye = { pitch: 5, yaw: 90, roll: 0 };
  run(ha, [pl], 0.5);
  const m0 = X.stats.missiles, rk0 = ha.rockets;
  pl.pawn.keys = IN.ATTACK; step(ha, [pl]); pl.pawn.keys = 0; run(ha, [pl], 0.3);
  check(X.stats.missiles === m0 && ha.rockets === rk0 - 1, 'MOUSE1 with no lock: one rocket, no missile (' + (rk0 - ha.rockets) + ' rockets, ' + (X.stats.missiles - m0) + ' missiles)');
  // a lock on a helicopter crossing 2200 u ahead at 450 u/s; the eye on it (the seeker and the pedals follow the look)
  const tpos = (t) => ({ x: -700 + 450 * t, y: S0.y + 2200, z: S0.z + 40 });
  let t = 0, tLock = 0;
  const drive = () => { t += DT; const p = tpos(t); ht.pos = p; ht.vel = { x: 450, y: 0, z: 0 }; ht.state = 'flying'; ht.landed = false; ht.hp = ht.maxHp;
    pl.pawn.eye = angTo(X.pilotEye(ha), { x: p.x, y: p.y, z: p.z + CONFIG.HELI.HIT_UP }); };
  for (let i = 0; i < 64 * 4 && !tLock; i++) { step(ha, [pl], drive); if (ha.mslSt === 'lock') tLock = t; }
  check(tLock > 0, 'the seeker locks the crossing helicopter (after ' + fmt(tLock, 2) + ' s)');
  const shown = sights.get(pl.p.slot);
  const n0 = X.stats.missiles, r0 = ha.rockets, h0 = X.stats.mslHeliHits;
  pl.pawn.keys = IN.ATTACK; step(ha, [pl], drive); pl.pawn.keys = 0;
  const m = X.rockets.find((q) => q.guide && q.guide.tgt === ht);
  check(X.stats.missiles === n0 + 1 && ha.rockets === r0 && !!m, 'MOUSE1 at the LOCK: one homing missile and no rocket');
  check(!!m && m.i > CONFIG.POOL.ROCKET - CONFIG.HELI.FX.MSL_SLOTS, 'the missile flies on a missile prop (slot ' + (m && m.i) + ')');
  let d0 = null, turn = 0, hit = false;
  for (let i = 0; i < 64 * 6 && !hit; i++) {
    step(ha, [pl], drive); X.tickRockets(DT);
    if (X.rockets.includes(m)) { const l = Math.hypot(m.vel.x, m.vel.y, m.vel.z), n = { x: m.vel.x / l, y: m.vel.y / l, z: m.vel.z / l }; if (!d0) d0 = n; else turn = Math.max(turn, angBetween(d0, n)); }
    hit = X.stats.mslHeliHits > h0;
  }
  check(hit, 'the locked missile hits the crossing helicopter');
  check(turn > 8, 'it visibly curves onto it (' + fmt(turn, 1) + ' deg off its launch line)');
  notes.push('missile (human keys): lock in ' + fmt(tLock, 2) + ' s on a helicopter crossing at 450 u/s 2200 u out, MOUSE1, curved ' + fmt(turn, 1) + ' deg, hit');
  unseatAll(); ht.state = 'parked'; ht.landed = true; ht.pos = { ...ht.pad.pos };
});
scenario('overhaul 4: barrage: 5 airframe kills earn one, loaded only on the own pad, one held, 16 rippled', () => {
  CONFIG.HELI.PER_SIDE = PER_SIDE0; X.loadHelis(); groundZ = () => 0;
  const B = CONFIG.HELI.BARRAGE, h = X.helis[3][0];
  flyAt(h, { x: 0, y: -2000, z: 1500 }, 90);
  const pl = seat(h, 0), gn = seat(h, 1);
  const v = X.P(60); v.team = 2;
  const kill = (a, src) => X.streak(a.p, v, src);
  kill(gn, 'heligun'); kill(gn, 'heligun'); kill(pl, 'helirocket'); kill(pl, 'heligun');
  check((pl.p.brgStreak | 0) === 4 && !(pl.p.brgTok > 0), 'four airframe kills (two by the gunner) count for the pilot (' + pl.p.brgStreak + ')');
  kill(pl, 'rifle');
  check((pl.p.brgStreak | 0) === 4, 'a kill with something else does not count');
  kill(pl, 'helimissile');
  check(pl.p.brgTok === 1 && (pl.p.brgStreak | 0) === 0 && X.stats.barrageEarned >= 1, 'the fifth earns a barrage (token ' + pl.p.brgTok + ')');
  for (let k = 0; k < 6; k++) kill(gn, 'heligun');
  check(pl.p.brgTok === 1, 'at most one held (' + pl.p.brgTok + ')');
  // a death resets the streak, not the token
  pl.p.brgStreak = 3; X.streak(undefined, pl.p, 'rifle');
  check((pl.p.brgStreak | 0) === 0 && pl.p.brgTok === 1, 'his death resets the streak, the token stays');
  kill(pl, 'helibarrage'); check((pl.p.brgStreak | 0) === 0, 'barrage kills never count');
  // in the air: nothing loads; landed in the field: nothing loads
  run(h, [pl], 3);
  check(!(h.brg > 0) && h.rockets === 4, 'no barrage in the air');
  unseatAll(); resetHeli(h, { x: 0, y: -2000, z: 0 }, 90); const pl2 = seat(h, 0); pl2.p.brgTok = 1; pl2.pawn.keys = 0;
  for (let i = 0; i < 64 * (B.LOAD + 3); i++) { time += DT; X.setTime(time); X.tickHeli(h, DT); }
  check(!(h.brg > 0) && pl2.p.brgTok === 1, 'landed away from a pad: not loaded');
  // on the own pad: loaded after LOAD s, in place of the rockets
  resetHeli(h, h.pad.pos, h.pad.yaw); let tl = 0; const t0 = time;
  for (let i = 0; i < 64 * (B.LOAD + 3) && !tl; i++) { time += DT; X.setTime(time); X.tickHeli(h, DT); if (h.brg > 0) tl = time - t0; }
  check(h.brg === B.COUNT && h.rockets === 0 && pl2.p.brgTok === 0, 'the own pad loads it in ' + fmt(tl, 1) + ' s: BRG ' + h.brg + ', rockets ' + h.rockets + ', token used');
  for (let i = 0; i < 64 * 25; i++) { time += DT; X.setTime(time); X.tickHeli(h, DT); }
  check(h.brg === B.COUNT && h.rockets === 0, 'while it is loaded the pad does not re-arm rockets over it');
  // fire: MOUSE1 held ripples all 16 at INTERVAL
  flyAt(h, { x: 0, y: -2000, z: 1500 }, 90); h.brg = B.COUNT; h.rockets = 0;
  pl2.pawn.eye = { pitch: 10, yaw: 90, roll: 0 };
  const f0 = X.stats.barrageFired || 0; let tFire = 0;
  for (let i = 0; i < 64 * 3 && h.brg > 0; i++) { pl2.pawn.keys = IN.ATTACK; step(h, [pl2]); tFire += DT; }
  pl2.pawn.keys = 0;
  check(h.brg === 0 && (X.stats.barrageFired || 0) - f0 === B.COUNT, 'MOUSE1 held ripples ' + ((X.stats.barrageFired || 0) - f0) + ' rockets in ' + fmt(tFire, 2) + ' s');
  check(tFire < B.COUNT * B.INTERVAL + 0.2, 'at about ' + B.INTERVAL + ' s apart');
  resetHeli(h, h.pad.pos, h.pad.yaw); h.rockets = 0; h.brg = 0;
  for (let i = 0; i < 64 * 22; i++) { time += DT; X.setTime(time); X.tickHeli(h, DT); }
  check(h.rockets === 4 && !(h.brg > 0), 'the next pad stop re-arms the normal 4 (' + h.rockets + ')');
  unseatAll();
  // an AI pilot with a barrage loaded picks the biggest enemy group in strafe range over a lone man nearer the helicopter
  flyAt(h, { x: 0, y: -2000, z: 800 }, 90);
  const lone = soldier(80, 2, { x: 0, y: -1200, z: 0 });
  const grp = [soldier(81, 2, { x: 300, y: -400, z: 0 }), soldier(82, 2, { x: 420, y: -380, z: 0 }), soldier(83, 2, { x: 350, y: -250, z: 0 })];
  X.setRoster([lone, ...grp]);
  h.brg = B.COUNT;
  const tb = X.aiStrafeTarget(h);
  check(!!tb && tb.slot >= 81 && tb.slot <= 83, 'an AI pilot aims a loaded barrage at the group of 3, not the lone man nearer (target slot ' + (tb && tb.slot) + ')');
  h.brg = 0; X.setRoster([]);
});
scenario('overhaul 4: seat rule: a PILOT gets the pilot seat (a bot gives it up), anyone else the gunner seat', () => {
  CONFIG.HELI.PER_SIDE = PER_SIDE0; X.loadHelis(); groundZ = () => 0;
  const h = X.helis[3][0]; resetHeli(h, h.pad.pos, h.pad.yaw); h.owner = -1;
  const mk = (slot, cls, bot) => { const c = new Ctl(slot, 3, !!bot); ctls[slot] = c; const p = X.P(slot); p.ctl = c; p.bot = !!bot; p.team = 3; p.deployed = true; p.cls = cls; p.role = 'infantry'; p.aiRole = bot ? cls : ''; c.pawn.pos = { ...h.pos }; return { p, c, pawn: c.pawn }; };
  const rifle = mk(70, 'rifleman'), pilot = mk(71, 'pilot');
  const b1 = X.boardable(rifle.p, h.pos), b2 = X.boardable(pilot.p, h.pos);
  check(b1 && h.seats[b1.idx].kind === 'gunner', 'a rifleman on E: the gunner seat (' + (b1 && h.seats[b1.idx].kind) + ')');
  check(b2 && b2.idx === 0, 'a PILOT on E: the pilot seat (' + (b2 && h.seats[b2.idx].kind) + ')');
  // a bot flying it: the PILOT takes the seat, the rifleman still gets the gunner seat
  const bot = mk(72, 'pilot', true); h.owner = 72; X.enterHeli(bot.p, bot.pawn, h, 0);
  const b3 = X.boardable(pilot.p, h.pos), b4 = X.boardable(rifle.p, h.pos);
  check(b3 && b3.idx === 0, 'a PILOT on E with a bot at the controls: the pilot seat');
  check(b4 && b4.idx !== 0, 'a rifleman with a bot at the controls: never the pilot seat (' + (b4 && h.seats[b4.idx].kind) + ')');
  // a human pilot already flying: a second PILOT gets the gunner seat
  unseatAll(); h.owner = -1; X.enterHeli(pilot.p, pilot.pawn, h, 0);
  const p2 = mk(73, 'pilot'), b5 = X.boardable(p2.p, h.pos);
  check(b5 && h.seats[b5.idx].kind === 'gunner', 'a second PILOT while a human flies: the gunner seat');
  unseatAll();
});

// overhaul 6, S3: a PILOT steals an empty, landed enemy airframe: hold E 3 s (cancelled by damage to him or to it, by letting go, by
// anyone aboard, by lift-off); it changes sides (helis[], h.team: its rockets and its loss are the thief side's), he is in its pilot
// seat; destroyed, it goes home (its side, its own pad at the respawn). Simulated only.
scenario('S3 steal: hold E on a landed empty enemy airframe', () => {
  CONFIG.HELI.PER_SIDE = PER_SIDE0; X.loadHelis(); groundZ = () => 0;
  const h = X.helis[2][0], home = { ...h.pad.pos };
  resetHeli(h, { x: 0, y: 0, z: 0 }, 0); h.rotorSpeed = 0; h.owner = -1;                  // landed in the field
  const mk = (slot, team, cls, bot) => { const c = new Ctl(slot, team, !!bot); ctls[slot] = c; const p = X.P(slot); p.ctl = c; p.bot = !!bot; p.team = team; p.deployed = true; p.cls = cls; p.role = 'infantry'; p.aiRole = ''; p.heli = null; p.seat = -1; p.steal = null; if (cls === 'pilot') p.unlocks.add('pilot'); c.pawn.pos = { x: h.pos.x + 160, y: h.pos.y + 40, z: 0 }; return { p, c, pawn: c.pawn }; };
  const thief = mk(80, 3, 'pilot'), rifle = mk(81, 3, 'rifleman'), tpil = mk(82, 2, 'pilot', true);
  check(X.stealTarget(thief.p, thief.pawn.pos) === h, 'S3 steal: a CT PILOT on foot next to the empty T airframe has it as a target');
  check(!X.stealTarget(rifle.p, rifle.pawn.pos), 'S3 steal: a rifleman has no steal target');
  check(!X.stealTarget(thief.p, { x: h.pos.x + 900, y: h.pos.y, z: 0 }), 'S3 steal: 900 u away: none');
  // someone aboard (a bot in the gunner seat): not stealable; in the air: not stealable
  X.enterHeli(tpil.p, tpil.pawn, h, 1);
  check(!X.stealable(h), 'S3 steal: an airframe with a man aboard is not stealable');
  X.leaveHeli(tpil.p, tpil.pawn, ''); h.landed = false; h.state = 'flying';
  check(!X.stealable(h), 'S3 steal: an airframe in the air is not stealable');
  h.landed = true; h.state = 'parked';
  const t = (held, pressed) => { time += DT; X.setTime(time); return X.tickSteal(thief.p, thief.pawn, thief.pawn.pos, held, pressed); };
  // a press starts it; damage to him cancels it
  let r = t(IN.USE, IN.USE); check(!!thief.p.steal && r && r.hold > 0, 'S3 steal: E press starts the hold');
  for (let i = 0; i < 64; i++) t(IN.USE, 0);
  thief.p.stealHurtAt = time; r = t(IN.USE, 0);
  check(!thief.p.steal && h.team === 2, 'S3 steal: damage to the thief cancels it');
  // a held E without a fresh press does not start one; a hit on the airframe cancels it; letting go cancels it
  t(IN.USE, 0); check(!thief.p.steal, 'S3 steal: an E still held starts nothing');
  t(0, 0); t(IN.USE, IN.USE); for (let i = 0; i < 32; i++) t(IN.USE, 0);
  X.damageHeli(h, 1, -1, 'crash'); t(IN.USE, 0);
  check(!thief.p.steal && h.team === 2, 'S3 steal: a hit on the airframe cancels it');
  t(0, 0); t(IN.USE, IN.USE); for (let i = 0; i < 32; i++) t(IN.USE, 0); t(0, 0);
  check(!thief.p.steal && h.team === 2, 'S3 steal: letting go of E cancels it');
  // the full 3 s
  t(IN.USE, IN.USE); const t0 = time; let done = false, n = 0;
  while (!done && n++ < 64 * 5) { const q = t(IN.USE, 0); done = !!(q && q.done); }
  const took = time - t0;
  check(done && h.team === 3 && X.helis[3].includes(h) && !X.helis[2].includes(h) && h.stolen, 'S3 steal: after the hold it is the CT side\'s (team ' + h.team + ')');
  check(Math.abs(took - CONFIG.STEAL.HOLD) < 0.05, 'S3 steal: the hold takes ' + CONFIG.STEAL.HOLD + ' s (' + took.toFixed(2) + ')');
  check(thief.p.heli === h && thief.p.seat === 0 && h.owner === thief.p.slot, 'S3 steal: the thief sits in its pilot seat and owns it');
  check(h.pads.length >= 2 && h.pad !== h.homePad, 'S3 steal: its pads are the thief side\'s now');
  // its weapons fire for the thief side
  if (h.M.ROCKETS) { h.rockets = h.M.ROCKETS; h.rocketAt = 0; h.landed = false; const n0 = X.rockets.length; X.fireRockets(h, thief.pawn, { x: 1, y: 0, z: -0.2 }, 0); const rk = X.rockets[X.rockets.length - 1];
    check(X.rockets.length > n0 && rk.team === 3 && rk.slot === thief.p.slot, 'S3 steal: its rockets are the CT side\'s (team ' + (rk && rk.team) + ')'); X.rockets.length = n0; h.landed = true; }
  // its old side shoots it down: their kill, the CT side's loss; it goes home
  const shooter = mk(83, 2, 'rifleman', true);
  const lost0 = X.stats.heliLostTeam[3];
  X.leaveHeli(thief.p, thief.pawn, ''); X.damageHeli(h, 9999, shooter.p.slot, 'rifle');
  check(X.stats.heliLostTeam[3] === lost0 + 1, 'S3 steal: the loss is the thief side\'s');
  check(h.team === 2 && X.helis[2].includes(h) && !X.helis[3].includes(h) && !h.stolen, 'S3 steal: destroyed, it is the T side\'s again');
  time += CONFIG.HELI.RESPAWN + 1; X.setTime(time); X.tickHeli(h, DT);
  check(h.state === 'parked' && Math.hypot(h.pos.x - home.x, h.pos.y - home.y) < 1, 'S3 steal: it respawns on its own pad (' + Math.round(h.pos.x) + ', ' + Math.round(h.pos.y) + ')');
  notes.push('S3 steal: held ' + took.toFixed(2) + ' s; cancels ' + JSON.stringify(X.stats.stealCancels) + '; steals ' + X.stats.steals);
});

// S3 review R6: a stolen airframe parked and left empty for CONFIG.STEAL.ABANDON s goes home (its own side, its own pad); a rider stops
// the count. Simulated only.
scenario('S3 steal: an abandoned stolen airframe goes home', () => {
  CONFIG.HELI.PER_SIDE = PER_SIDE0; X.loadHelis(); groundZ = () => 0;
  const h = X.helis[2][0], home = { ...h.pad.pos };
  resetHeli(h, { x: 0, y: 0, z: 0 }, 0); h.rotorSpeed = 0; h.owner = -1; h.landed = true; h.state = 'parked';
  const mk = (slot, team, cls) => { const c = new Ctl(slot, team, false); ctls[slot] = c; const p = X.P(slot); p.ctl = c; p.bot = false; p.team = team; p.deployed = true; p.cls = cls; p.role = 'infantry'; p.aiRole = ''; p.heli = null; p.seat = -1; p.steal = null; p.unlocks.add('pilot'); c.pawn.pos = { x: h.pos.x + 160, y: h.pos.y + 40, z: 0 }; return { p, c, pawn: c.pawn }; };
  const thief = mk(84, 3, 'pilot');
  X.stealHeli(h, thief.p, thief.pawn);
  check(h.stolen && h.team === 3, 'S3 abandon: stolen');
  const A = CONFIG.STEAL.ABANDON, run = (secs) => { const end = time + secs; while (time < end) { time += 0.25; X.setTime(time); X.tickStolen(); } };
  // the thief aboard: no count
  run(A + 5);
  check(h.stolen && h.team === 3, 'S3 abandon: with the thief aboard it stays stolen');
  X.leaveHeli(thief.p, thief.pawn, ''); h.landed = true; h.state = 'parked';
  run(A * 0.5);
  check(h.stolen, 'S3 abandon: empty half the time: still stolen');
  X.enterHeli(thief.p, thief.pawn, h, 0); run(2); X.leaveHeli(thief.p, thief.pawn, ''); h.landed = true; h.state = 'parked';
  run(A * 0.7);
  check(h.stolen, 'S3 abandon: boarding again restarts the count');
  const r0 = X.stats.stealAbandoned || 0;
  run(A * 0.4);
  check(!h.stolen && h.team === 2 && X.helis[2].includes(h) && !X.helis[3].includes(h) && (X.stats.stealAbandoned || 0) === r0 + 1, 'S3 abandon: empty ' + A + ' s: home to the T side');
  check(Math.hypot(h.pos.x - home.x, h.pos.y - home.y) < 1 && h.owner === -1, 'S3 abandon: on its own pad (' + Math.round(h.pos.x) + ', ' + Math.round(h.pos.y) + '), no owner');
  notes.push('S3 abandon: home after ' + A + ' s empty; returns ' + X.stats.stealAbandoned);
});

// (S5 balance pass) a respawned airframe cannot be stolen for CONFIG.STEAL.RESPAWN_GUARD s (a PILOT camping the enemy pad took each one
// as it appeared); a stolen airframe with only a bot gunner aboard still goes home after ABANDON; a PILOT seat is open to a human only
// while an airframe is (airframeOpen). Simulated only.
scenario('S5 steal guard, gunner-only abandon, airframe open', () => {
  CONFIG.HELI.PER_SIDE = PER_SIDE0; X.loadHelis(); groundZ = () => 0;
  unseatAll();
  const h = X.helis[2][0], G = CONFIG.STEAL.RESPAWN_GUARD;
  for (const x of X.allHelis) { x.owner = -1; x.yieldTo = -1; }
  X.respawnHeli(h); h.rotorSpeed = 0; h.owner = -1;
  check(G > 0 && !X.stealable(h), 'S5 guard: a respawned airframe is not stealable at once');
  time += G * 0.5; X.setTime(time); check(!X.stealable(h), 'S5 guard: not at half the guard (' + (G * 0.5) + ' s)');
  time += G * 0.5 + 0.1; X.setTime(time); check(X.stealable(h), 'S5 guard: stealable after ' + G + ' s');
  const mk = (slot, team, cls, bot) => { const c = new Ctl(slot, team, !!bot); ctls[slot] = c; const p = X.P(slot); p.ctl = c; p.bot = !!bot; p.team = team; p.deployed = true; p.cls = cls; p.role = 'infantry'; p.aiRole = ''; p.heli = null; p.seat = -1; p.steal = null; if (cls === 'pilot') p.unlocks.add('pilot'); c.pawn.pos = { x: h.pos.x + 160, y: h.pos.y + 40, z: 0 }; return { p, c, pawn: c.pawn }; };
  // airframe open: free -> yes; another human owns the side's only one -> no; his own -> yes; an AI pilot's -> yes
  const a1 = mk(90, 2, 'rifleman'), a2 = mk(91, 2, 'rifleman'), ab = mk(92, 2, 'rifleman', true);
  const live2 = X.helis[2].filter((x) => x.ent);
  check(X.airframeOpen(a1.p), 'S5 open: a free airframe is open');
  for (const x of live2) x.owner = a2.p.slot;
  check(!X.airframeOpen(a1.p) && X.airframeOpen(a2.p), 'S5 open: every airframe another human\'s: closed to him, open to its owner');
  for (const x of live2) x.owner = ab.p.slot;
  check(X.airframeOpen(a1.p), 'S5 open: an AI pilot\'s airframe is open (it comes home for him)');
  for (const x of live2) x.owner = -1;
  // stolen, then left with only a bot gunner aboard: home after ABANDON
  resetHeli(h, { x: 0, y: 0, z: 0 }, 0); h.rotorSpeed = 0; h.landed = true; h.state = 'parked';
  const thief = mk(93, 3, 'pilot'), gun = mk(94, 3, 'rifleman', true);
  X.stealHeli(h, thief.p, thief.pawn);
  check(h.stolen && h.team === 3, 'S5 abandon: stolen');
  X.leaveHeli(thief.p, thief.pawn, ''); h.landed = true; h.state = 'parked';
  const gi = h.seats.findIndex((s, i) => i > 0 && s.kind === 'gunner');
  if (gi > 0) X.enterHeli(gun.p, gun.pawn, h, gi);
  const A = CONFIG.STEAL.ABANDON, r0 = X.stats.stealAbandoned || 0, end = time + A + 3;
  while (time < end) { time += 0.25; X.setTime(time); X.tickStolen(); }
  check(gi > 0 && !h.stolen && h.team === 2 && (X.stats.stealAbandoned || 0) === r0 + 1, 'S5 abandon: a bot gunner alone does not keep it: home after ' + A + ' s');
  check(!gun.p.heli && h.seats.every((s) => s.slot !== gun.p.slot), 'S5 abandon: the thief side\'s bot gunner gets out before it goes home (round 2, P3)');
  unseatAll();
  notes.push('S5 steal guard ' + G + ' s; gunner-only abandon home; airframeOpen 4 cases');
});

// (overhaul 6, S4) knife sparks: the seated pawn swung its knife into the hull. Every seat stows bare (no knife; a human door gunner
// holds only the empty dummy MG); a knife swung aboard anyway is taken (OnKnifeAttack -> seatKnife); leaving re-equips the knife
scenario('S4 no knife aboard', () => {
  CONFIG.HELI.PER_SIDE = PER_SIDE0; X.loadHelis(); groundZ = () => 0;
  unseatAll();
  const h = X.helis[3][0]; resetHeli(h, { x: 2000, y: -2000, z: 0 }, 0); h.owner = -1;
  const kinds = h.seats.map((x) => x.kind), out = [];
  for (let i = 0; i < h.seats.length; i++) {
    const r = seat(h, i);
    r.pawn.GiveNamedItem('weapon_knife'); r.pawn.GiveNamedItem('weapon_p250');     // he walked up with a kit
    X.leaveHeli(r.p, r.pawn, ''); X.enterHeli(r.p, r.pawn, h, i);
    const held = r.pawn.weapons.map((w) => w.n), want = kinds[i] === 'gunner' && r.p.heldGun ? [r.p.heldGun] : [];
    out.push(kinds[i] + ' [' + held + ']');
    check(held.join(',') === want.join(','), 'S4: the ' + kinds[i] + ' seat ' + i + ' holds [' + held + '], expected [' + want + ']');
    for (let k = 0; k < 16; k++) { X.tickSeat(r.p, r.pawn, DT, 0, 0); }
    check(!r.pawn.weapons.some((w) => /knife/.test(w.n)), 'S4: no knife in the ' + kinds[i] + ' seat after 16 ticks');
    r.pawn.GiveNamedItem('weapon_knife'); const k0 = X.stats.seatKnife || 0;
    check(X.seatKnife(r.p, r.pawn, r.pawn.FindWeapon('weapon_knife')) && !r.pawn.FindWeapon('weapon_knife') && (X.stats.seatKnife || 0) === k0 + 1, 'S4: a knife swung in the ' + kinds[i] + ' seat is taken');
  }
  const r = [...X.players.values()].find((p) => p.heli === h && p.seat === 0);
  if (r) { const pawn = ctls[r.slot].pawn; X.leaveHeli(r, pawn, 'role'); check(!!pawn.FindWeapon('weapon_knife'), 'S4: a role change out of the seat gives the knife back'); check(!X.seatKnife(r, pawn, pawn.FindWeapon('weapon_knife')), 'S4: on foot a knife is left alone'); }
  unseatAll();
  notes.push('S4 seats: ' + out.join(', '));
});

// (balance, 22 Dec) the bot-flown AH-64's gun in a small game
scenario('a small game: weaker gun for a bot-flown AH-64 only', () => {
  unseatAll(); CONFIG.HELI.PER_SIDE = PER_SIDE0; X.loadHelis(); groundZ = () => 0;
  const ros = (t, c) => { X.setRoster([...Array(t).fill(2), ...Array(c).fill(3)].map((team, i) => ({ slot: 40 + i, p: X.P(40 + i), alive: false, team }))); X.nextTick(); };
  const ah = X.helis[3][0], mi = X.helis[2][0], dmg = (h) => X.pilotRounds(h, h.M.GUN).damage, full = ah.M.GUN.damage, k = ah.M.AI.LOW_GUN;
  check(k === 0.6 && CONFIG.AI.LOW_MEN === 11, 'small game: LOW_GUN 0.6, LOW_MEN 11');
  const bot = seat(ah, 0, true); seat(mi, 0, true);
  ros(11, 11); check(Math.abs(dmg(ah) - full * k) < 1e-9 && X.pilotRounds(ah, ah.M.GUN).heli === ah.M.GUN.heli, 'small game: 11 a side, a bot: ' + dmg(ah) + ' instead of ' + full + ', the same against helicopters');
  check(dmg(mi) === mi.M.GUN.damage, 'small game: the Mi-8 is unchanged');
  ros(11, 12); check(dmg(ah) === full, 'small game: 12 on one side is no small game');
  ros(6, 6); bot.p.bot = false; check(dmg(ah) === full, 'small game: a human pilot has the full gun'); bot.p.bot = true;
  X.setRoster([]); unseatAll();
});
// (skink52, 22 Dec) the second helicopter early for a side more than SECOND.BEHIND tickets behind
scenario('second helicopter for the side that is behind', () => {
  unseatAll(); CONFIG.HELI.PER_SIDE = PER_SIDE0; groundZ = () => 0; X.loadHelis();
  const S = CONFIG.HELI.SECOND, G = X.game, r = X.heliReserve[2], c = X.heliReserve[3], set = (a, b) => { G.tickets[2] = a; G.tickets[3] = b; X.tickSecondHeli(); };
  const lose = (secs) => { X.damageHeli(r, 10000, -1); const end = time + secs; while (time < end) { time += 0.25; X.setTime(time); if (!r.locked) X.tickHeli(r, 0.25); X.tickSecondHeli(); } };
  check(S.BEHIND === 100 && S.BEHIND_HYST === 20, 'gap: CONFIG.HELI.SECOND.BEHIND 100, BEHIND_HYST 20');
  G.over = false; G.phase = 'battle'; G.round = 21; set(350, 450);
  check(r.locked && c.locked, 'gap: exactly 100 behind is not more than 100');
  set(349, 450); check(!r.locked && X.helis[2].length === 2, 'gap: 101 behind gets the second at 349 own tickets');
  check(c.locked && X.helis[3].length === 1, 'gap: the leader does not');
  set(349, 435); lose(CONFIG.HELI.RESPAWN + 2);
  check(!r.locked && r.state === 'parked', 'gap: lost at 86 behind (inside the hysteresis): replaced');
  set(349, 400); check(!r.locked && r.state === 'parked', 'gap: closed to 51: the airframe in the game stays');
  const e0 = X.stats.secondEnded || 0; lose(CONFIG.HELI.RESPAWN + 2);
  check(r.locked && !X.secondUp()[2] && X.helis[2].length === 1 && !X.allH().includes(r) && (X.stats.secondEnded || 0) === e0 + 1, 'gap: lost after it closed: not replaced, locked again');
  set(349, 445); check(r.locked, 'gap: 96 behind again: no new one yet (no flicker)');
  set(330, 445); check(!r.locked && r.state === 'parked' && r.hp === r.maxHp, 'gap: past 100 again: a fresh one');
  set(199, 210); lose(CONFIG.HELI.RESPAWN + 2);
  check(!r.locked && r.state === 'parked', 'gap: closed, but under 200 own tickets: replaced for the rest of the round');
  G.round = 22; set(500, 500); check(r.locked && c.locked, 'gap: a new round locks it');
  // (review) the wait for a lost one does not outlive its round
  G.round = 23; set(349, 455); set(349, 400); lose(CONFIG.HELI.WRECK_TIME + 2); G.round = 24; set(500, 500); set(349, 455); check(!r.locked, 'gap: a new round, 106 behind: the second comes at once');
  G.round = 25; set(500, 500);
  const b0 = S.BEHIND; S.BEHIND = 0; set(250, 500); check(r.locked, 'gap: BEHIND 0 switches the rule off'); S.BEHIND = b0;
  G.phase = 'prep'; unseatAll(); X.loadHelis();
});
// (PT9 issue 7, skink52 22 Dec) the second helicopter: a side whose OWN tickets fall below CONFIG.HELI.SECOND.BELOW (200) in the battle
// phase gets its reserve airframe, each side on its own count, latched for the round; a new round relocks it. Tickets are set directly.
scenario('PT9: second helicopter at own tickets < 200', () => {
  unseatAll();
  CONFIG.HELI.PER_SIDE = PER_SIDE0; groundZ = () => 0;
  const S = CONFIG.HELI.SECOND, G = X.game;
  for (const nm of ['mv_heli_t_snd_rotor', 'mv_heli_ct_snd_rotor', 'mv_heli_t_1_snd_rotor', 'mv_heli_ct_2_snd_rotor']) { const e = world.get(nm); if (e) e.fired = []; }
  X.loadHelis();
  const rT = X.heliReserve[2], rC = X.heliReserve[3], lT = X.helis[2][0], lC = X.helis[3][0];
  const AT = X.activePads(2), AC = X.activePads(3);
  notes.push('PT9 second: pads T ' + X.padCount(2) + ' (live ' + AT.live + ', reserve ' + AT.reserve + '), CT ' + X.padCount(3) + ' (live ' + AC.live + ', reserve ' + AC.reserve + '); reserve kinds ' + (rT && rT.kind) + ' / ' + (rC && rC.kind));
  check(!!S && S.ON && S.BELOW === 200, 'PT9 second: CONFIG.HELI.SECOND on, BELOW 200');
  const behind0 = S.BEHIND; S.BEHIND = 0;      // the own-tickets rule alone; the gap has its own scenario below
  check(!!rT && !!rC && rT.locked && rC.locked && rT.n === S.PAD[2] && rC.n === S.PAD[3] && !AT.live.includes(rT.n) && !AC.live.includes(rC.n), 'PT9 second: one locked reserve a side on SECOND.PAD (T ' + (rT && rT.n) + ', CT ' + (rC && rC.n) + '), never a live pad');
  check(X.helis[2].length === 1 && X.helis[3].length === 1 && !X.allH().includes(rT) && !X.allH().includes(rC), 'PT9 second: the reserves are not in helis[] / allHelis while locked');
  const propT = world.get(rT.name), propC = world.get(rC.name);
  check(propT.pos.z < -1000 && propC.pos.z < -1000 && rT.pad.pos.z > -1000, 'PT9 second: the reserve props are parked, their pads measured where the map put them');
  const hp0 = rT.hp; X.damageHeli(rT, 500, -1);
  check(rT.hp === hp0 && rT.state === 'parked', 'PT9 second: a locked reserve takes no damage');
  // sound: the side set binds only the first airframe; the reserve binds its per-pad set
  const srcOf = (nm) => ((world.get(nm) || {}).fired || []).filter((f) => f[0] === 'SetSourceEntity').map((f) => f[1]);
  const sT = srcOf('mv_heli_t_snd_rotor'), sC = srcOf('mv_heli_ct_snd_rotor'), pT = srcOf('mv_heli_' + rT.tag + '_snd_rotor');
  check(sT.length > 0 && sT.every((x) => x === lT.name) && sC.every((x) => x === lC.name) && rT.snd.rotor === 'mv_heli_' + rT.tag + '_snd_rotor' && pT.every((x) => x === rT.name),
    'PT9 second: mv_heli_<side>_snd_* bound only to the first airframe (' + [...new Set(sT)] + '), the reserve on its per-pad set (' + rT.snd.rotor + ')');
  // the rule
  G.over = false; G.phase = 'battle'; G.round = 7; G.tickets[2] = 199; G.tickets[3] = 150;
  G.phase = 'prep'; X.tickSecondHeli();
  check(rT.locked && rC.locked, 'PT9 second: nothing in the prep phase');
  G.phase = 'battle'; G.tickets[2] = 200; G.tickets[3] = 500; X.tickSecondHeli();
  check(rT.locked && rC.locked && X.helis[2].length === 1, 'PT9 second: 200 tickets is not below 200: locked');
  const f0 = X.stats.feed || 0, s0 = X.stats.secondHelis || 0;
  G.tickets[2] = 199; X.tickSecondHeli();
  check(!rT.locked && X.secondUp()[2] && X.helis[2].length === 2 && X.helis[2].includes(rT) && X.allH().includes(rT), 'PT9 second: T at 199 gets its second (T ' + X.helis[2].length + ')');
  check(rC.locked && !X.secondUp()[3] && X.helis[3].length === 1, 'PT9 second: CT at 500 does not (each side on its own count)');
  const d = Math.hypot(propT.pos.x - rT.pad.pos.x, propT.pos.y - rT.pad.pos.y);
  check(rT.state === 'parked' && d < 1 && propT.pos.z > -1000 && rT.hp === rT.maxHp && rT.guardUntil > time, 'PT9 second: the T reserve stands on its pad, full health, spawn guard on (' + fmt(d, 1) + ' u off)');
  check((X.stats.secondHelis || 0) === s0 + 1 && (X.stats.feed || 0) - f0 === 2 && X.feedLines[1] && X.feedLines[1].team === 2 && /second/i.test(X.feedLines[1].text) && X.feedLines[0].team === 3 && /second/i.test(X.feedLines[0].text), 'PT9 second: one unlock, a feed line to each side');
  G.tickets[2] = 50; X.tickSecondHeli();
  check((X.stats.secondHelis || 0) === s0 + 1 && X.helis[2].length === 2, 'PT9 second: latched (no second unlock at 50 tickets)');
  // a CT airframe standing on the CT reserve pad holds the unlock back until it leaves
  const keep = { ...lC.pos }; lC.pos = { ...rC.pad.pos };
  G.tickets[3] = 199; const w0 = X.stats.secondWait || 0; X.tickSecondHeli();
  check(rC.locked && (X.stats.secondWait || 0) === w0 + 1, 'PT9 second: CT at 199 waits while its reserve pad is taken');
  lC.pos = keep; X.tickSecondHeli();
  check(!rC.locked && X.helis[3].length === 2, 'PT9 second: CT gets its second once the pad is clear');
  // a stolen enemy airframe is never parked on a reserve pad
  for (const team of [2, 3]) {
    const other = X.helis[5 - team].find((x) => !x.reserve), ap = X.awayPad(team, other), rp = X.heliReserve[team].pad.pos;
    check(Math.hypot(ap.pos.x - rp.x, ap.pos.y - rp.y) > CONFIG.HELI.PAD_RADIUS, 'PT9 second: awayPad(' + team + ') is not the reserve pad (' + fmt(Math.hypot(ap.pos.x - rp.x, ap.pos.y - rp.y)) + ' u from it)');
  }
  // lost: it respawns on its own pad after RESPAWN like any airframe
  X.damageHeli(rT, 10000, -1);
  check(rT.state === 'dead', 'PT9 second: the unlocked reserve can be destroyed');
  const tEnd = time + CONFIG.HELI.RESPAWN + 2;
  while (time < tEnd && rT.state === 'dead') { time += 0.25; X.setTime(time); X.tickHeli(rT, 0.25); }
  check(rT.state === 'parked' && Math.hypot(rT.pos.x - rT.pad.pos.x, rT.pos.y - rT.pad.pos.y) < 1 && !rT.locked, 'PT9 second: back on its pad after RESPAWN ' + CONFIG.HELI.RESPAWN + ' s');
  // a crew aboard at a new round: out, relocked, parked, lists back to one a side (the fallback path: game.round changed)
  const pl = seat(rT, 0);
  G.tickets[2] = 500; G.tickets[3] = 500; G.round = 8; const k0 = X.stats.secondRelocks || 0;
  X.tickSecondHeli();
  check(rT.locked && rC.locked && !X.secondUp()[2] && !X.secondUp()[3] && X.helis[2].length === 1 && X.helis[3].length === 1 && !X.allH().includes(rT) && !X.allH().includes(rC),
    'PT9 second: a new round relocks both (helis ' + X.helis[2].length + ' / ' + X.helis[3].length + ')');
  check(!pl.p.heli && rT.seats.every((s) => s.slot < 0) && propT.pos.z < -1000 && propC.pos.z < -1000 && (X.stats.secondRelocks || 0) === k0 + 2, 'PT9 second: its pilot got out and the props are parked again');
  X.relockSecond();
  check((X.stats.secondRelocks || 0) === k0 + 2, 'PT9 second: relockSecond twice is a no-op');
  // a stolen second airframe at the round end goes home and is relocked
  G.tickets[2] = 150; X.tickSecondHeli();
  rT.team = 3; X.helis[2].splice(X.helis[2].indexOf(rT), 1); X.helis[3].push(rT); rT.stolen = true; rT.homePad = rT.pad; rT.homePads = rT.pads;
  X.relockSecond();
  check(rT.locked && rT.team === 2 && !rT.stolen && !X.helis[3].includes(rT) && !X.helis[2].includes(rT), 'PT9 second: a stolen second airframe goes home and is relocked at the round end');
  // SECOND off: no reserve built
  S.ON = false; X.loadHelis();
  check(!X.heliReserve[2] && !X.heliReserve[3] && X.activePads(2).reserve.length === 0, 'PT9 second: SECOND.ON false builds no reserve');
  X.tickSecondHeli();
  S.ON = true; S.BEHIND = behind0; X.loadHelis(); G.phase = 'prep';
  unseatAll();
  notes.push('PT9 second: unlock at < ' + S.BELOW + ' own tickets, ' + (X.stats.secondHelis || 0) + ' unlocks, ' + (X.stats.secondRelocks || 0) + ' relocks, ' + (X.stats.secondWait || 0) + ' pad waits');
});

// ov5 fix pass (review 5): where the soft wall takes the stick at full cruise. HARD 300 + AHEAD 2.5 took it over the T base (y 3300-3470)
// and the CT pads (x 4565); HARD 600 + AHEAD 1.5 starts the turn about 1,150 u before the AIR box edge at cruise (over the ring wall band:
// y ~4100 against the wall at 4600, x ~5280 against 5600 / -5800) and the airframe stays inside the hard wall and the sky shell
scenario('soft wall onset', () => {
  const ring = L.map.ring || [], ext = { 'y+': Math.max(...ring.map((p) => p[1])), 'x+': Math.max(...ring.map((p) => p[0])), 'x-': -Math.min(...ring.map((p) => p[0])) };
  const runs = [['north from y 0 (x -3800)', { x: -3800, y: 0, z: 0 }, 90, 'y', 'y+'], ['north from y -2000 (x 0)', { x: 0, y: -2000, z: 0 }, 90, 'y', 'y+'],
                ['east from x 0 (y -2900)', { x: 0, y: -2900, z: 0 }, 0, 'x', 'x+'], ['west from x 0 (y 2900)', { x: 0, y: 2900, z: 0 }, 180, 'x', 'x-']];
  const B = CONFIG.HELI.BOUNDS;
  for (const team of [3, 2]) for (const [nm, p0, yaw, ax, side] of runs) {
    const h = heliOf(team, 1); resetHeli(h, p0, yaw);
    const pl = seat(h, 0);
    takeOffAndHold(h, pl, 500);
    let onset = null, top = 0, maxOut = -1e9, t = 0;
    while (t < 25 && h.state !== 'dead') {
      step(h, [pl], () => { pl.pawn.eye = { pitch: 0, yaw, roll: 0 }; pl.pawn.keys = (h.pitch < 18 ? IN.FORWARD : h.pitch > 22 ? IN.BACK : 0) | (h.vel.z < -20 && h.coll < 0.84 ? IN.JUMP : h.vel.z > 40 ? IN.DUCK : 0); });
      t += DT; top = Math.max(top, h.speed);
      maxOut = Math.max(maxOut, Math.abs(h.pos[ax]));
      if (onset === null && h.soft) onset = { pos: Math.round(h.pos[ax]), v: Math.round(h.speed) };
    }
    const air = ax === 'x' ? L.map.air[0] : L.map.air[1];
    notes.push(h.M.label + ' ' + nm + ': top ' + Math.round(top) + ' u/s; soft wall from |' + ax + '| ' + (onset && Math.abs(onset.pos)) + ' (ring ' + Math.round(ext[side]) + ', AIR ' + air + '); farthest ' + Math.round(maxOut) + '; ' + h.state);
    if (h.state === 'dead') fails.push('soft wall onset: ' + h.M.label + ' ' + nm + ' died at the hard wall');
    if (!onset) fails.push('soft wall onset: ' + h.M.label + ' ' + nm + ' never reached the soft wall');
    else if (Math.abs(onset.pos) < ext[side] - 700) fails.push('soft wall onset: ' + h.M.label + ' ' + nm + ' took the stick at |' + ax + '| ' + Math.abs(onset.pos) + ', more than 700 u inside the ring (' + Math.round(ext[side]) + ')');
    if (maxOut > air + B.HARD) fails.push('soft wall onset: ' + h.M.label + ' ' + nm + ' passed the hard wall');
    unseatAll();
  }
});

// ------------------------------------------------------------------ F4 corners (round 6 J1): exit refused outside the foot area
scenario('R6 J1 exit guard', () => {
  const foot = L.map.foot; notes.push('FOOT vertices in layout.json: ' + foot.length);
  const h = heliOf(3, 1), OUT = { x: -4200, y: -3100, z: 0 }, IN_ = { x: -3000, y: -1500, z: 0 };
  const ridx = h.seats.findIndex((s) => s.kind !== 'pilot');
  // 1 landed in the band: the pilot's E (tickSeat) is refused, he stays seated, the note is shown
  resetHeli(h, OUT, 135); let pl = seat(h, 0); const p0 = { ...pl.pawn.pos };
  time += 1; X.setTime(time); X.tickSeat(pl.p, pl.pawn, DT, IN.USE, IN.USE);
  check(pl.p.heli === h && h.seats[0].slot === pl.p.slot, 'R6 1: landed in the band, the pilot E is refused (still seated)');
  check(h.exitNoteAt === time, 'R6 1: the NO EXIT note was sent');
  time += 0.5; X.setTime(time); X.tickSeat(pl.p, pl.pawn, DT, IN.USE, IN.USE);
  check(pl.p.heli === h && h.exitNoteAt === time - 0.5, 'R6 1b: a second press within 1.5 s: refused, no second note');
  // 2 the switch: EXIT_GUARD 0 lets him out
  CONFIG.RING.EXIT_GUARD = 0; time += 2; X.setTime(time); X.tickSeat(pl.p, pl.pawn, DT, IN.USE, IN.USE);
  check(!pl.p.heli && h.seats[0].slot < 0, 'R6 2: EXIT_GUARD 0: he gets out in the band as before'); CONFIG.RING.EXIT_GUARD = 1;
  // 3 landed inside: out as before
  resetHeli(h, IN_, 135); pl = seat(h, 0); time += 2; X.setTime(time); X.tickSeat(pl.p, pl.pawn, DT, IN.USE, IN.USE);
  check(!pl.p.heli, 'R6 3: landed inside the foot area, the pilot gets out');
  // 4 a rope over the band (rider seat), then a jump with speed carrying him outside / inside
  if (ridx >= 0) {
    resetHeli(h, { x: OUT.x, y: OUT.y, z: 200 }, 135); h.landed = false; h.state = 'flying'; h.alt = 200; h.speed = 0;
    let r = seat(h, ridx); time += 2; X.setTime(time); X.leaveHeli(r.p, r.pawn, 'use');
    check(r.p.heli === h, 'R6 4: a fast-rope over the band is refused');
    h.state = 'crashing'; X.leaveHeli(r.p, r.pawn, 'use');
    check(!r.p.heli, 'R6 5: from a crashing airframe he may jump anywhere');
    resetHeli(h, { x: IN_.x, y: IN_.y, z: 200 }, 135); h.landed = false; h.state = 'flying'; h.alt = 200; h.speed = 0;
    r = seat(h, ridx); X.leaveHeli(r.p, r.pawn, 'use'); check(!r.p.heli, 'R6 6: a fast-rope over the foot area is allowed');
    // 7/8 a jump at 2000 u flying 300 u/s south-west: the fall (2.24 s) carries him ~670 u. The start is found on the layout's own
    // FOOT line (any FOOT): a spot 250 u inside whose landing point is past FOOT_M; flying back north-east lands inside
    const fd = (x, y) => { const F = L.map.foot; let b = 1e18, ins = false; for (let i = 0; i < F.length; i++) { const a = F[i], c = F[(i + 1) % F.length], ex = c[0] - a[0], ey = c[1] - a[1];
      const t = Math.max(0, Math.min(1, ((x - a[0]) * ex + (y - a[1]) * ey) / (ex * ex + ey * ey))); b = Math.min(b, Math.hypot(x - a[0] - t * ex, y - a[1] - t * ey));
      if ((a[1] > y) !== (c[1] > y) && x < ex * (y - a[1]) / (ey || 1e-12) + a[0]) ins = !ins; } return ins ? -b : b; };
    let st = null;
    for (let k = 0; k < 400 && !st; k++) { const x = -1500 - 10 * k, y = x; if (fd(x, y) < -250 && fd(x - 520, y - 520) > CONFIG.RING.FOOT_M + 120) st = { x, y }; }
    check(!!st, 'R6 7: found a jump start 250 u inside the SW line');
    if (st) {
      resetHeli(h, { x: st.x, y: st.y, z: 2000 }, 225); h.landed = false; h.state = 'flying'; h.alt = 2000; h.speed = 300; h.vel = { x: -212, y: -212, z: 0 };
      r = seat(h, ridx); X.leaveHeli(r.p, r.pawn, 'use'); check(r.p.heli === h, 'R6 7: a jump whose fall carries him into the band is refused');
      h.vel = { x: 212, y: 212, z: 0 }; X.leaveHeli(r.p, r.pawn, 'use'); check(!r.p.heli, 'R6 8: the same jump flying back over the foot area is allowed');
      notes.push('R6 jump start (' + st.x + ', ' + st.y + '), FOOT ' + L.map.foot.length + ' vertices');
    }
    // 9 a forced exit ('' : a vanished airframe, a steal, dropSeats) is never refused
    resetHeli(h, OUT, 135); r = seat(h, ridx); X.leaveHeli(r.p, r.pawn, ''); check(!r.p.heli, 'R6 9: a forced exit in the band is not refused');
  } else notes.push('no rider seat on ' + h.M.label);
  unseatAll();
});

scenario('R6 review: EXIT_M margin and downed airframe', () => {
  const F = L.map.foot;
  const fd = (x, y) => { let b = 1e18, ins = false; for (let i = 0; i < F.length; i++) { const a = F[i], c = F[(i + 1) % F.length], ex = c[0] - a[0], ey = c[1] - a[1];
    const t = Math.max(0, Math.min(1, ((x - a[0]) * ex + (y - a[1]) * ey) / (ex * ex + ey * ey))); b = Math.min(b, Math.hypot(x - a[0] - t * ex, y - a[1] - t * ey));
    if ((a[1] > y) !== (c[1] > y) && x < ex * (y - a[1]) / (ey || 1e-12) + a[0]) ins = !ins; } return ins ? -b : b; };
  const h = heliOf(3, 1), IN_ = { x: -3000, y: -1500, z: 0 };
  // the pilot's door offset for yaw 135, measured from an allowed exit well inside
  resetHeli(h, IN_, 135); let pl = seat(h, 0); time += 2; X.setTime(time); X.tickSeat(pl.p, pl.pawn, DT, IN.USE, IN.USE);
  const off = { x: pl.pawn.pos.x - IN_.x, y: pl.pawn.pos.y - IN_.y }; notes.push('door offset ' + Math.round(off.x) + ', ' + Math.round(off.y));
  // walk the heli along the south side's outward normal (-y) so the door lands at a chosen distance past the line (x 1000: south side y -4250)
  const at = (want) => { let y = -4000; for (let k = 0; k < 4000; k++) { if (fd(1000 + off.x, y + off.y) >= want) break; y -= 1; } return { x: 1000, y, z: 0 }; };
  for (const [want, refused] of [[20, false], [70, true], [160, true], [190, true]]) {      // (24 Dec 2026: RING.EXIT_M 40, it was 140)
    const pos = at(want); resetHeli(h, pos, 135); pl = seat(h, 0); time += 2; X.setTime(time); X.tickSeat(pl.p, pl.pawn, DT, IN.USE, IN.USE);
    check((pl.p.heli === h) === refused, 'R6rv: door ' + want + ' u past the line: ' + (refused ? 'refused' : 'allowed') + ' (door at ' + Math.round(fd(pos.x + off.x, pos.y + off.y)) + ')');
    if (pl.p.heli) unseatAll();
  }
  // a downed engine-out airframe in the band: E is not refused
  resetHeli(h, { x: -4200, y: -3100, z: 0 }, 135); pl = seat(h, 0); h.engineOut = true; time += 2; X.setTime(time);
  X.leaveHeli(pl.p, pl.pawn, 'use'); check(!pl.p.heli, 'R6rv: a downed engine-out airframe in the band: E OUT is allowed'); h.engineOut = false;
  unseatAll();
});
// (26 Dec) TQ is the engine's load in this flight state, COL the stick (CONFIG.HELI.SIM.POWER). Steady states with the attitude and the collective held, the place
// too (the soft box is not the test's): the hover as before to the digit, less near the ground and with speed, and no more climb or speed to be had than before
scenario('torque: COL and TQ apart', () => {
  const S = CONFIG.HELI.SIM, P = S.POWER;
  // the steady state at this pitch, collective and height: { v, vz, load, tq, nr, hp }
  const steady = (h, pl, o) => {
    resetHeli(h, { x: 0, y: 0, z: 0 }, 0); h.landed = false; h.state = 'flying'; h.pos.z = h.alt = o.alt; h.vel = { x: o.v0 || 0, y: 0, z: 0 }; h.coll = o.coll; h.pitch = o.pitch || 0; h.pw = 1; h.pwS = 0; h.ai = null;
    let ot = 0; for (let i = 0; i < 64 * (o.secs || 30); i++) { if (o.find) h.coll = Math.max(0, Math.min(o.max || 1, h.coll - h.vel.z * 0.00004 * 64 / 64)); else h.coll = o.coll; h.pitch = o.pitch || 0; h.pRate = 0; h.roll = 0; h.rRate = 0; h.hp = h.maxHp; h.lookYaw = undefined; pl.pawn.eye = { pitch: 0, yaw: 0, roll: 0 }; pl.pawn.keys = 0; step(h, [pl]); h.pos.x = h.pos.y = 0; h.pos.z = h.alt = o.alt; if (h.tq > 1) ot++; }
    return { v: h.ias, vz: h.vel.z, coll: h.coll, load: h.coll * S.ROTOR.TQ_SCALE * h.nr, tq: h.tq, nr: h.nr };
  };
  for (const [team, n] of [[2, 1], [3, 1]]) {
    const h = heliOf(team, n), pl = seat(h, 0), row = {}, on = P.ON, cap = P.CAP, pc = (r) => 'COL ' + fmt(r.coll * 100) + ' TQ ' + fmt(r.load * 100) + ' -> ' + fmt(r.tq * 100) + ' (' + fmt(r.v) + ' u/s, climb ' + fmt(r.vz) + ')';
    const at = (o) => { P.ON = false; const a = steady(h, pl, o); P.ON = true; const b = steady(h, pl, o); if (Math.abs(a.v - b.v) + Math.abs(a.vz - b.vz) > 2 && !o.over) check(false, h.M.label + ': flies otherwise at ' + JSON.stringify(o) + ': ' + JSON.stringify([a, b])); return b; };
    // the top speed in level flight with the collective free of damage, and the best climb, before and after: over all attitudes
    const best = (over) => { let top = 0, climb = 0, topAt, climbAt; for (let p = 0; p <= 35; p += 5) for (const c of [0.7, 0.75, 0.8, 0.85, 0.8695, 0.9, 0.95, 1]) { const r = steady(h, pl, { alt: 1500, pitch: p, coll: c, v0: 700, secs: 14 }); if (r.tq > 1.0001) continue; if (r.vz >= 0 && r.v > top) { top = r.v; topAt = [p, c]; } if (r.vz > climb) { climb = r.vz; climbAt = [p, c, r.v]; } } return { top, climb, topAt, climbAt }; };
    row.high = at({ alt: 1500, coll: 0.65, find: true }); row.low = at({ alt: 60, coll: 0.6, find: true });
    P.ON = false; const b0 = best(); P.ON = true; P.CAP = 0; const b1 = best(); P.CAP = cap; const b2 = best();
    const level = (v) => { let lo = 0, hi = 35, r; for (let k = 0; k < 9; k++) { const p = (lo + hi) / 2; r = steady(h, pl, { alt: 1500, pitch: p, coll: 0.7, find: true, v0: v, secs: 16, max: 1 }); if (r.v < v) lo = p; else hi = p; } return r; };
    row['60 % speed'] = level(b0.top * 0.6); row.top = level(b0.top * 0.98); row['climb, hover'] = at({ alt: 1500, coll: 0.86 }); row['climb, fast'] = at({ alt: 1500, coll: 0.86, pitch: 8, v0: 450 });
    for (const k in row) notes.push('torque ' + h.M.label + ' ' + k + ': ' + pc(row[k]) + ', rotor ' + fmt(row[k].nr * 100));
    const w = (b) => 'top speed ' + fmt(b.top) + ', best climb ' + fmt(b.climb) + ' u/s at ' + fmt(b.climbAt[2]); notes.push('torque ' + h.M.label + ' without damage: before ' + w(b0) + '; new, lift not capped ' + w(b1) + '; new ' + w(b2));
    check(Math.abs(row.high.tq - row.high.load) < 0.002, h.M.label + ': the hover high up reads as before'); check(row.low.tq / row.low.load > 0.88 && row.low.tq / row.low.load < 0.94, h.M.label + ': about 0.9 near the ground');
    const s = row['60 % speed']; check(s.tq / s.load > 0.72 && s.tq / s.load < 0.85, h.M.label + ': less at medium speed (' + fmt(s.tq / s.load, 2) + ')');
    check(b2.climb <= b0.climb * 1.03 && b2.top <= b0.top * 1.03, h.M.label + ': no more climb or speed than before: ' + w(b0) + ' / ' + w(b2));
    // never jumpy: from the hover to full speed and back
    resetHeli(h, { x: 0, y: 0, z: 0 }, 0); h.landed = false; h.state = 'flying'; h.pos.z = h.alt = 1500; h.coll = 0.75; let last = null, jump = 0;
    for (let i = 0; i < 64 * 30; i++) { h.vel.x = i < 960 ? i : 1920 - i; h.coll = 0.75; h.hp = h.maxHp; step(h, [pl]); h.pos.x = h.pos.y = 0; h.pos.z = h.alt = 1500; const f = h.tq / Math.max(0.01, h.coll * S.ROTOR.TQ_SCALE * h.nr); if (last !== null) jump = Math.max(jump, Math.abs(f - last)); last = f; }
    check(jump < 0.01, h.M.label + ': the factor moves at most ' + fmt(jump, 4) + ' a tick'); P.ON = on; unseatAll();
  }
});
// ------------------------------------------------------------------ run
for (const s of scen) {
  const f0 = fails.length;
  try { s.fn(); } catch (e) { fails.push(s.name + ': threw ' + (e && e.stack || e)); }
  console.log((fails.length > f0 ? 'FAIL ' : 'ok   ') + s.name);
}
console.log('\n' + notes.map((n) => '  ' + n).join('\n'));
const errs = logs.filter((l) => /error/i.test(l));
if (errs.length) fails.push('script errors: ' + errs.slice(0, 3).join(' | '));
console.log('\ntraces ' + traces + ', script log lines ' + logs.length);
if (fails.length) { console.log('\nFAIL (' + fails.length + ')\n' + fails.map((f) => '  - ' + f).join('\n')); process.exit(1); }
console.log('\nPASS');
