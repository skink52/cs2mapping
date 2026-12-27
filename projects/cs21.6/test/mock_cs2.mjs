// Runs the real out/addon/maps/scripts/cs16.js against a stand-in for CS2's cs_script API: players joining and leaving,
// warmup, rounds with freeze time, buying through the menu and chat, gunfights (with CS2-like damage events), knives,
// grenades, falls, bomb plants / defuses / explosions on every map, round ends through FireWinCondition.
// It checks the script keeps working (no errors, rounds end, nobody outside their map, HUD panels exist) and measures
// the script's time and engine calls per tick.
// usage: node test/mock_cs2.mjs [players=64] [seconds=600] [opts: v,churn,seed=<n>]
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const N = +(process.argv[2] || 64), SECONDS = +(process.argv[3] || 600), OPTS = process.argv[4] || '';
const SEED = +((OPTS.match(/seed=(\d+)/) || [])[1] || 1);
{ let st = SEED >>> 0; Math.random = () => { st = (st + 0x6D2B79F5) >>> 0; let t = st; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
const R = (a, b) => a + Math.random() * (b - a);

const MAPS = JSON.parse(fs.readFileSync(path.resolve(root, (process.env.CS16_OUT || 'out/addon') + '/_gen/maps.json'), 'utf8')).maps;
const hudIds = new Set(JSON.parse(fs.readFileSync(path.resolve(root, (process.env.CS16_OUT || 'out/addon') + '/_gen/hud_ids.json'), 'utf8')));
const css = fs.readFileSync(path.resolve(root, (process.env.CS16_OUT || 'out/addon') + '/panorama/styles/custom_game/cs16.css'), 'utf8');
const sounds = JSON.parse(fs.readFileSync(path.resolve(root, (process.env.CS16_OUT || 'out/addon') + '/_gen/sounds.json'), 'utf8'));

let time = 0, calls = 0;
const stats = { errors: [], msgs: [], rounds: 0, slash: 0, wins: {}, kills: 0, buys: 0, plants: 0, defuses: 0, explodes: 0, hud: 0, hudVars: 0, sounds: 0,
  teleports: 0, outside: 0, clicks: 0, cvars: [], tickMs: [], callsPerTick: [], dmg: { n: 0, cs2: 0, s16: 0 }, money: [], falls: 0, models: 0 };
const hooks = {};
const later = [];
function after(dt, fn) { later.push({ at: time + dt, fn }); }

// ---------------------------------------------------------------- entities
class Entity {
  constructor(name, cls, pos) { this.name = name; this.cls = cls; this.pos = pos || { x: 0, y: 0, z: 0 }; this.valid = true; this.ang = { pitch: 0, yaw: 0, roll: 0 }; }
  IsValid() { calls++; return this.valid; }
  GetAbsOrigin() { calls++; return { ...this.pos }; }
  GetAbsAngles() { calls++; return { ...this.ang }; }
  GetClassName() { calls++; return this.cls; }
  GetEntityName() { return this.name; }
  SetEntityName(n) { calls++; this.name = n; }
  GetTeamNumber() { return this.team || 0; }
}
const world = new Map();
function addEnt(e) { world.set(e.name, e); return e; }
// what every player has on his screen, over all layouts (27 Dec 2026): a menu that can be clicked must show every line, a bar must have its text
const screen = { on: new Set(), txt: new Map(), menus: 0, blank: 0, bars: 0, empty: 0 };
function screenCheck() {
  for (const c of players) { if (!c.connected) continue; const r = globalThis.__cs16.recs.get(c.slot), txt = (p) => screen.txt.get(c.slot + '|' + p) || '';
    if (c.capture && r && r.menu && r.menu.drawn) { screen.menus++; const bad = r.menu.rows.filter((x, i) => txt('cs_ml' + i) !== x.key + '  ' + x.text || (x.price && txt('cs_mp' + i) !== x.price)); if (bad.length || !txt('cs_mtitle') || !screen.on.has(c.slot + '|cs_root|stMenu')) { if (!screen.blank++) stats.errors.push('a menu with the cursor on it lacks ' + bad.length + ' of ' + r.menu.rows.length + ' lines (' + r.menu.page + ', slot ' + c.slot + ')'); } }
    if (c.capture && r && r.menu && !r.menu.drawn && r.menu.page === 'main') { if (!screen.blank++) stats.errors.push('the cursor before the menu, slot ' + c.slot); }
    for (const [b, t] of [['cs_msgb', 'cs_msg'], ['cs_topb', 'cs_top']]) if (screen.on.has(c.slot + '|' + b + '|on')) { screen.bars++; if (!txt(t) && !screen.empty++) stats.errors.push('an empty bar ' + b + ', slot ' + c.slot); } }
}
class Hud extends Entity {
  // the value for everybody (on left out: as the layout file has it); on only for a class the panel starts with and the menu's first five rows (create/hudguard.js, test: create/test/hudstuck.mjs)
  SetHasClass(panel, cls, on) { calls++; stats.hudAll = (stats.hudAll || 0) + 1; if (!hudIds.has(panel)) throw new Error('unknown HUD panel ' + panel); if (!css.includes('.' + cls)) throw new Error('class without css ' + cls); if (on && !/^c[A-Z]$/.test(cls) && !(cls === 'on' && /^cs_mb[0-4]$/.test(panel))) throw new Error('on for everybody: ' + panel + ' ' + cls); }
  SetHasClassForPlayer(slot, panel, cls, on) { calls++; stats.hud++; screen.on[on === true ? 'add' : 'delete'](slot + '|' + panel + '|' + cls); if (!hudIds.has(panel)) throw new Error('unknown HUD panel ' + panel); if (!css.includes('.' + cls)) throw new Error('class without css ' + cls); }
  SetDialogVariableStringForPlayer(slot, panel, name, v) { calls++; stats.hudVars++; screen.txt.set(slot + '|' + panel, v); if (/!(shop|skins?|models?|smoke)\b/i.test(v)) throw new Error('a text names a word of the server: ' + v); if (!hudIds.has(panel)) throw new Error('unknown HUD panel ' + panel); if (typeof v !== 'string') throw new Error('non-string'); }
  ResetForPlayer(slot) { calls++; for (const k of [...screen.on]) if (k.startsWith(slot + '|')) screen.on.delete(k); for (const k of [...screen.txt.keys()]) if (k.startsWith(slot + '|')) screen.txt.delete(k); }
  SetInputCaptureEnabled(slot, on) { calls++; const c = players[slot]; if (c) c.capture = on; }
  IsInputCaptureEnabled(slot) { return !!(players[slot] && players[slot].capture); }
}
addEnt(new Hud('cs16_hud', 'custom_hud_layout'));
addEnt(new Entity('cs16_map_params', 'info_map_parameters'));
for (const s of sounds) addEnt(new Entity('cs16_snd_' + s.split('.')[1], 'point_soundevent'));

// ---------------------------------------------------------------- weapons
// CS2 weapon data: name, type, gear slot, damage, range modifier, magazine, the most spare ammo. As in the map's scripts/weapons.vdata: the spare ammo is counted in MAGAZINES (m_bReserveAmmoAsClips),
// all but the three shotguns that count shells. Seen in game 27 Dec 2026: SetReserveAmmo cuts to the most, GetReserveAmmo gives magazines back
const WDATA = {
  weapon_glock: ['weapon_glock', 1, 1, 30, 0.85, 20, 3], weapon_usp_silencer: ['weapon_usp_silencer', 1, 1, 35, 0.91, 12, 2], weapon_hkp2000: ['weapon_hkp2000', 1, 1, 35, 0.91, 12, 4],
  weapon_p250: ['weapon_p250', 1, 1, 38, 0.9, 13, 3], weapon_deagle: ['weapon_deagle', 1, 1, 53, 0.85, 7, 3], weapon_elite: ['weapon_elite', 1, 1, 38, 0.79, 30, 2],
  weapon_fiveseven: ['weapon_fiveseven', 1, 1, 32, 0.81, 20, 2], weapon_nova: ['weapon_nova', 4, 0, 26, 0.7, 8, 32], weapon_xm1014: ['weapon_xm1014', 4, 0, 20, 0.7, 7, 32],
  weapon_mac10: ['weapon_mac10', 2, 0, 29, 0.8, 30, 3], weapon_mp9: ['weapon_mp9', 2, 0, 26, 0.87, 30, 2], weapon_mp5sd: ['weapon_mp5sd', 2, 0, 27, 0.85, 30, 3],
  weapon_ump45: ['weapon_ump45', 2, 0, 35, 0.85, 25, 3], weapon_p90: ['weapon_p90', 2, 0, 26, 0.86, 50, 2], weapon_galilar: ['weapon_galilar', 3, 0, 30, 0.98, 35, 4],
  weapon_famas: ['weapon_famas', 3, 0, 30, 0.96, 25, 4], weapon_ak47: ['weapon_ak47', 3, 0, 36, 0.98, 30, 3], weapon_m4a1_silencer: ['weapon_m4a1_silencer', 3, 0, 38, 0.99, 30, 3],
  weapon_sg556: ['weapon_sg556', 3, 0, 30, 0.98, 30, 3], weapon_aug: ['weapon_aug', 3, 0, 28, 0.98, 30, 3], weapon_ssg08: ['weapon_ssg08', 5, 0, 88, 0.98, 10, 2],
  weapon_awp: ['weapon_awp', 5, 0, 115, 0.99, 10, 2], weapon_g3sg1: ['weapon_g3sg1', 5, 0, 80, 0.98, 20, 2], weapon_scar20: ['weapon_scar20', 5, 0, 80, 0.98, 30, 2],
  weapon_m249: ['weapon_m249', 6, 0, 32, 0.97, 100, 2], weapon_knife: ['weapon_knife', 0, 2, 40, 1, -1, -1], weapon_knife_t: ['weapon_knife_t', 0, 2, 40, 1, -1, -1],
  weapon_knife_karambit: ['weapon_knife_karambit', 0, 2, 40, 1, -1, -1],   // an inventory knife (a quarter of the players)
  weapon_knife_css: ['weapon_knife_css', 0, 2, 40, 1, -1, -1],             // the Classic Knife
  weapon_c4: ['weapon_c4', 7, 4, 0, 1, -1, -1], weapon_hegrenade: ['weapon_hegrenade', 9, 3, 0, 1, -1, 1], weapon_flashbang: ['weapon_flashbang', 9, 3, 0, 1, -1, 2],
  weapon_smokegrenade: ['weapon_smokegrenade', 9, 3, 0, 1, -1, 1],
  weapon_tec9: ['weapon_tec9', 1, 1, 33, 0.8, 18, 3], weapon_m4a1: ['weapon_m4a1', 3, 0, 33, 0.97, 30, 4], weapon_mp7: ['weapon_mp7', 2, 0, 29, 0.85, 30, 3], weapon_revolver: ['weapon_revolver', 1, 1, 86, 0.94, 8, 2], weapon_cz75a: ['weapon_cz75a', 1, 1, 31, 0.85, 12, 2],
};
// option swap: a third of the players have the other gun in their CS2 loadout; GiveNamedItem hands that one over, a moment later
const SWAP = { weapon_m4a1_silencer: 'weapon_m4a1', weapon_mp5sd: 'weapon_mp7', weapon_deagle: 'weapon_revolver', weapon_p250: 'weapon_cz75a', weapon_usp_silencer: 'weapon_hkp2000', weapon_fiveseven: 'weapon_cz75a' };
const CLIP16 = { weapon_m4a1: 30, weapon_mp7: 30, weapon_revolver: 7, weapon_cz75a: 13, weapon_hkp2000: 12 };
const SHELLS = ['weapon_nova', 'weapon_xm1014', 'weapon_sawedoff'];
class WeaponData {
  constructor(d) { this.d = d; }
  GetName() { calls++; return this.d[0]; } GetType() { calls++; return this.d[1]; } GetGearSlot() { return this.d[2]; } GetDamage() { calls++; return this.d[3]; }
  GetRangeModifier() { calls++; return this.d[4]; } GetMaxClipAmmo() { return this.d[5]; } GetMaxReserveAmmo() { return OPTS.includes('nodata') ? (this.d[6] > 0 ? 0 : -1) : this.d[6]; } GetPenetration() { return 1; }
}
class Weapon extends Entity {
  constructor(cls, owner) { super('', cls); const d = WDATA[cls]; if (!d) throw new Error('GiveNamedItem unknown ' + cls); this.data = new WeaponData(d); this.owner = owner; this.clip = d[5]; this.reserve = d[6]; this.sil = cls.includes('silencer'); }
  GetData() { calls++; return this.data; } GetOwner() { calls++; return this.owner; }
  GetClipAmmo() { calls++; return this.clip; } GetReserveAmmo() { calls++; return this.reserve; }
  SetClipAmmo(n) { calls++; this.clip = n; }
  SetReserveAmmo(n) { calls++; this.set = true; if (!(n >= 0) || !Number.isInteger(n)) throw new Error('bad reserve ' + n); if (n > this.data.d[6] && !OPTS.includes('nodata')) stats.errors.push('spare ammo over the most CS2 holds: ' + n + ' for ' + this.cls + ', the most is ' + this.data.d[6]); this.reserve = Math.min(n, this.data.d[6]); }
  // the entity's class is the older gun's: seen in game for the M4A1-S (ent_fire knows it as weapon_m4a1), the others by the same rule; GetData().GetName() tells them apart
  GetClassName() { calls++; return { weapon_m4a1_silencer: 'weapon_m4a1', weapon_usp_silencer: 'weapon_hkp2000', weapon_mp5sd: 'weapon_mp7', weapon_cz75a: 'weapon_p250', weapon_revolver: 'weapon_deagle' }[this.cls] || this.cls; }
  rounds() { return this.reserve * (SHELLS.includes(this.cls) ? 1 : this.data.d[5]); }
  IsSilencerOn() { calls++; return this.sil; }
  SetModel(m) { calls++; stats.knifeModels = (stats.knifeModels || 0) + 1; if (!/^models\/weapons\/cs16\/.+\.vmdl$/.test(m)) throw new Error('bad weapon model ' + m); }
}

// ---------------------------------------------------------------- players
class Pawn extends Entity {
  constructor(ctrl) {
    super('', 'player'); this.ctrl = ctrl; this.team = ctrl.team; this.alive = true; this.health = 100; this.armor = 0; this.helmet = false; this.defuser = false;
    this.vel = { x: 0, y: 0, z: 0 }; this.weapons = []; this.active = null; this.buttons = 0; this.prev = 0;
    this.give(ctrl.slot % 4 === 1 ? 'weapon_knife_karambit' : ctrl.team === 2 ? 'weapon_knife_t' : 'weapon_knife'); this.give(ctrl.team === 2 ? 'weapon_glock' : 'weapon_hkp2000');
    const m = MAPS[Math.floor(Math.random() * MAPS.length)];
    const sp = m.spawns[ctrl.team === 2 ? 'T' : 'CT'][0];
    this.pos = { x: sp[0] + R(-500, 500), y: sp[1] + R(-500, 500), z: sp[2] };      // CS2 puts them on any map's spawn
  }
  give(cls) { const w = new Weapon(cls, this); const slot = w.data.d[2]; if (slot !== 3 && slot !== 4) this.weapons = this.weapons.filter((x) => x.data.d[2] !== slot || x.cls === cls && false); this.weapons.push(w); this.active = w; return w; }
  GetPlayerController() { calls++; return this.ctrl; } GetOriginalPlayerController() { return this.ctrl; }
  IsAlive() { calls++; return this.alive; } GetHealth() { calls++; return this.health; } SetHealth(h) { this.health = h; }
  GetArmor() { calls++; return this.armor; } SetArmor(a) { calls++; if (!(a >= 0 && a <= 100)) throw new Error('bad armour ' + a); this.armor = a; }
  HasHelmet() { calls++; return this.helmet; } SetHasHelmet(h) { calls++; this.helmet = h; } HasDefuser() { calls++; return this.defuser; } SetHasDefuser(d) { calls++; this.defuser = d; }
  GetAbsVelocity() { calls++; return { ...this.vel }; }
  GetEyePosition() { calls++; return { x: this.pos.x, y: this.pos.y, z: this.pos.z + 64 }; }
  GetEyeAngles() { calls++; return { ...this.ang }; } SetEyeAngles(a) { calls++; this.ang = { ...a }; }
  Teleport(o) { calls++; stats.teleports++; if (o.position) { const p = o.position; if (![p.x, p.y, p.z].every(Number.isFinite)) throw new Error('bad teleport'); this.pos = { ...p }; } if (o.angles) this.ang = { ...o.angles }; }
  IsInputPressed(b) { calls++; return !!(this.buttons & b); } WasInputJustPressed(b) { calls++; return !!(this.buttons & ~this.prev & b); } WasInputJustReleased() { return false; }
  IsBuyMenuOpen() { calls++; return false; } GetDefuseTarget() { calls++; return this.defusing; }
  FindWeapon(cls) { calls++; return this.weapons.find((w) => (OPTS.includes('byclass') ? w.GetClassName() : w.cls) === cls); }      // (whether CS2 looks for the class or the data's name is not known: option byclass)
  FindWeaponBySlot(s) { calls++; return this.weapons.find((w) => w.data.d[2] === s); }
  GetActiveWeapon() { calls++; return this.active; }
  GetC4() { calls++; return this.weapons.find((w) => w.cls === 'weapon_c4'); }
  GiveNamedItem(cls) { calls++; if (/^weapon_knife(_t|_css)?$/.test(cls) && this.ctrl.slot % 8 === 1) cls = 'weapon_knife_karambit';   // CS2 handing the inventory knife back
    if (WDATA[cls]) (this.gives ||= []).push([WDATA[cls][2], time]);
    if (OPTS.includes('swap') && this.ctrl.slot % 3 === 0 && SWAP[cls]) { const got = SWAP[cls], sl = WDATA[got][2], at = time; stats.swaps = (stats.swaps || 0) + 1;
      after(0.05, () => { if (!this.alive) return; const w = this.give(got); after(1.3, () => { if (this.gives.filter((g) => g[0] === sl && Math.abs(g[1] - at) < 0.2).length > 1) return;      // (two guns for one slot in the same moment: which arrives last is the mock's order)
        if (this.alive && this.valid && this.ctrl.connected && this.ctrl.pawn === this && this.weapons.includes(w) && (!w.set || w.clip !== (cls === 'weapon_fiveseven' ? 20 : CLIP16[got]))) stats.errors.push('a swapped gun kept CS2\'s ammo: ' + got + ' ' + w.clip + '/' + w.reserve + (w.set ? '' : ', reserve never set') + (OPTS.includes('dbg') ? ' slot ' + this.ctrl.slot + ' at ' + time.toFixed(2) : '')); }); }); return; }
    if (OPTS.includes('defer')) after(0.02, () => { if (this.alive) this.give(cls); }); else this.give(cls); }
  DropWeapon(w) { calls++; this.weapons = this.weapons.filter((x) => x !== w); if (this.active === w) this.active = this.weapons[0]; }
  DestroyWeapon(w) { calls++; this.DropWeapon(w); }
  SetModel(m) { calls++; stats.models++; this.model = m; if (!/^(characters\/models|models\/player\/cs16)\/.+\.vmdl$/.test(m)) throw new Error('bad model ' + m); }
  TakeDamage(d) {
    calls++;
    const r = hooks.OnModifyPlayerDamage ? hooks.OnModifyPlayerDamage({ player: this, damage: d.damage, damageTypes: d.damageTypes || 0, damageFlags: d.damageFlags || 0, hitGroup: 0 }) : undefined;
    if (r && r.abort) return 0;
    hit(this, r && r.damage !== undefined ? r.damage : d.damage, null, null);
    return d.damage;
  }
}
class Controller {
  constructor(slot, team, bot) { this.slot = slot; this.team = team; this.bot = bot; this.connected = true; this.pawn = null; this.money = 800; }
  GetPlayerSlot() { calls++; return this.slot; } GetPlayerName() { return 'p' + this.slot; } GetPlayerPawn() { calls++; return this.pawn && this.pawn.valid ? this.pawn : undefined; }
  IsBot() { calls++; return this.bot; } IsConnected() { calls++; return this.connected; } GetTeamNumber() { calls++; return this.team; } IsValid() { return this.connected; }
  GetMoneySpendableNow() { calls++; return this.money; }
  AddMoneySpendableNow(n) { calls++; if (!Number.isFinite(n)) throw new Error('bad money'); this.money = Math.max(0, Math.min(16000, this.money + n)); }
  spawn() { if (!this.connected || this.team < 2) return; const old = this.pawn; const keep = old && old.alive; if (!keep) { if (old) old.valid = false; this.pawn = new Pawn(this); } hooks.OnPlayerReset({ player: this.pawn }); }
}
const players = [];
for (let i = 0; i < N; i++) players.push(new Controller(i, i % 2 ? 3 : 2, i >= 8));

function die(p, attacker, weapon) {
  p.alive = false; stats.kills++;
  for (const w of p.weapons) if (w.cls === 'weapon_c4') { const c4 = new Entity('', 'weapon_c4', { ...p.pos }); c4.dropped = true; droppedC4.push({ ent: c4, pos: { ...p.pos } }); }
  hooks.OnPlayerKill && hooks.OnPlayerKill({ player: p, attacker, weapon });
}
const droppedC4 = [];
function hit(p, dmg, attacker, weapon) {
  if (!p.alive) return;
  p.health -= Math.max(0, Math.round(dmg));
  if (p.health <= 0) { p.health = 0; die(p, attacker, weapon); }
}

// ---------------------------------------------------------------- the game: warmup, rounds, freeze time, round ends
let warmup = true, frozen = false, roundTime = 0, roundLive = false, plantedC4s = [];
let thinkFn = null;
const cvarNow = new Map();
const Instance = {
  Msg: (m) => { const s = String(m); stats.msgs.push(s); if (/error in|WARNING/.test(s)) stats.errors.push(s); if (OPTS.includes('v')) console.log(s); },
  GetGameTime: () => time, SetThink: (f) => { thinkFn = f; }, SetNextThink: () => {}, Delay: (s) => new Promise((r) => after(s, r)),
  IsWarmupPeriod: () => { calls++; return warmup; }, IsFreezePeriod: () => { calls++; return frozen; },
  GetRoundRemainingTime: () => { calls++; return roundTime; }, GetRoundsPlayed: () => { calls++; return Math.max(0, stats.rounds); }, SetRoundRemainingTime: (t) => { calls++; roundTime = t; },
  ServerCommand: (c) => { calls++; stats.cvars.push(c); for (const x of String(c).split(';')) { const m = /^\s*([a-z_0-9]+)\s+(\S+)\s*$/.exec(x); if (m) cvarNow.set(m[1], m[2]); } },
  FindEntityByName: (n) => { calls++; return world.get(n); },
  GetPlayerController: (s) => { calls++; const c = players[s]; return c && c.connected ? c : undefined; },
  GetAllPlayerControllers: () => players.filter((c) => c.connected),
  EntFireAtName: (o) => { calls++; if (o.input === 'FireWinCondition') { if (OPTS.includes('dbg')) dumpState('win ' + o.value); endRound(o.value); } },
  EntFireAtTarget: (o) => { calls++; if (o.input === 'StartSound') stats.sounds++; if (o.input === 'SetSourceEntity' && !players.some((c) => c.pawn && c.pawn.name === o.value)) throw new Error('sound source missing ' + o.value); },
};
// the current API (GameRules / Console / Entities, entity.FireInput); the script no longer calls the deprecated Instance.* ones
const GameRules = { IsWarmupPeriod: Instance.IsWarmupPeriod, IsFreezePeriod: Instance.IsFreezePeriod, GetRoundRemainingTime: Instance.GetRoundRemainingTime,
  GetRoundsPlayed: Instance.GetRoundsPlayed, SetRoundRemainingTime: Instance.SetRoundRemainingTime };
// option reset: a server's mode cfg undoes the map's settings 1 s after the start and once in the middle of the game
const Console = { Log: Instance.Msg, ServerCommand: Instance.ServerCommand, GetConvarNumber: (n) => (cvarNow.has(n) ? +cvarNow.get(n) : undefined) };
const undoCvars = () => { for (const [k, v] of [['mp_playercashawards', 1], ['mp_startmoney', 1000], ['mp_ignore_round_win_conditions', 0], ['mp_freezetime', 5]]) cvarNow.set(k, String(v)); };
const Entities = { FindByName: (n) => { const e = Instance.FindEntityByName(n); return e ? [e] : []; }, FireInput: (o) => Instance.EntFireAtName(o),
  FindByClass: (n) => { calls++; return [...(n === 'planted_c4' ? plantedC4s.filter((x) => x.valid) : []), ...ground.filter((x) => x.valid && x.GetClassName() === n), ...players.flatMap((c) => (c.pawn && c.pawn.alive ? c.pawn.weapons.filter((w) => w.GetClassName() === n) : []))]; } };
// what lies on the ground, and what a player looks at (option usekey sets both)
const ground = []; let ahead = null;
Instance.TraceLine = (o) => { calls++; if (![o.start.x, o.end.x, o.end.z].every(Number.isFinite)) throw new Error('bad trace'); return { didHit: !!ahead, hitEntity: ahead || undefined, fraction: ahead ? 0.5 : 1 }; };
Entity.prototype.FireInput = function (o) { Instance.EntFireAtTarget(Object.assign({ target: this }, o)); };
for (const k of ['OnActivate', 'OnPlayerActivate', 'OnPlayerConnect', 'OnPlayerDisconnect', 'OnPlayerReset', 'OnPlayerTeamChanged', 'OnRoundStart', 'OnRoundEnd',
  'OnBeginRoundRestart', 'OnBombPlant', 'OnBombDefuse', 'OnBombExplode', 'OnPlayerKill', 'OnModifyPlayerDamage', 'OnPlayerLand', 'OnKnifeAttack', 'OnPlayerChat',
  'OnCustomHudClicked', 'OnGrenadeThrow', 'OnPlayerDamage', 'OnBombPlantStart', 'OnGunFire', 'OnPlayerJump', 'OnScriptReload']) Instance[k] = (f) => { hooks[k] = f; };
// RunScriptInput <name>: one callback per name (the SlimeMG plugin's "/" commands arrive as cs16_cmd_<word>[_<arg>])
const inputs = {};
Instance.OnScriptInput = (name, f) => { if (inputs[name]) throw new Error('OnScriptInput twice for ' + name); inputs[name] = f; };

function dumpState(why) {
  const g = globalThis.__cs16;
  console.log(`t=${time.toFixed(1)} ${why}: plan`, [...g.round.maps.values()].map((m) => `${m.key} active=${m.active} res=${JSON.stringify(m.result)}`).join('; '));
  for (const c of players) { const r = g.recs.get(c.slot); console.log(`  slot ${c.slot} conn=${c.connected} team=${c.team} pawn=${!!c.pawn} alive=${c.pawn && c.pawn.alive} | rec team=${r && r.team} map=${r && r.map} alive=${r && r.alive}`); }
}
function endRound(reason) {
  if (!roundLive) return;
  roundLive = false; stats.rounds++;
  const winner = reason === 9 ? 2 : reason === 8 ? 3 : 0;     // (the script sends 9 / 8 for wins, 10 or 2 for a draw)
  if (![8, 9, 10, 2].includes(reason)) throw new Error('unexpected FireWinCondition ' + reason);
  stats.wins[reason] = (stats.wins[reason] || 0) + 1;
  hooks.OnRoundEnd({ winningTeam: winner, reason });
  after(5, startRound);
}
function startRound() {
  hooks.OnBeginRoundRestart && hooks.OnBeginRoundRestart();
  plantedC4s = []; droppedC4.length = 0;
  for (const c of players) c.spawn();
  frozen = true; roundLive = true; roundTime = 115;
  roundStarts++; hooks.OnRoundStart(); roundAt = time;
  after(6, () => { frozen = false; });
}

// ---------------------------------------------------------------- load the script
const src = fs.readFileSync(process.env.CS16_SCRIPT || path.resolve(root, (process.env.CS16_OUT || 'out/addon') + '/maps/scripts/cs16.js'), 'utf8').replace(/^import .*$/m, '');
const fn = new Function('Instance', 'GameRules', 'Console', 'Entities', 'CSInputs', 'CSDamageFlags', 'CSDamageTypes', src + '\nglobalThis.__cs16 = { recs, round };');
fn(Instance, GameRules, Console, Entities, { NONE: 0, FORWARD: 1, BACK: 2, LEFT: 4, RIGHT: 8, WALK: 16, DUCK: 32, JUMP: 64, USE: 128, ATTACK: 256, ATTACK2: 512, RELOAD: 1024, SHOW_SCORES: 2048, LOOK_AT_WEAPON: 4096 },
  { NONE: 0, IGNORE_ARMOR: 64 }, { GENERIC: 0, BULLET: 2, SLASH: 4, FALL: 32, BLAST: 64, HEADSHOT: 8192 });
hooks.OnActivate();
for (const c of players) { hooks.OnPlayerConnect && hooks.OnPlayerConnect({ player: c }); hooks.OnPlayerActivate({ player: c }); c.spawn(); }

// ---------------------------------------------------------------- spare ammo (27 Dec 2026)
const AMMO16 = { glock18: ['9mm', 20, 30, 120], usp: ['45acp', 25, 12, 100], p228: ['357sig', 50, 13, 52], deagle: ['50ae', 40, 7, 35], elite: ['9mm', 20, 30, 120], fiveseven: ['57mm', 50, 50, 100], m3: ['buckshot', 65, 8, 32], xm1014: ['buckshot', 65, 8, 32],
  mac10: ['45acp', 25, 12, 100], tmp: ['9mm', 20, 30, 120], mp5navy: ['9mm', 20, 30, 120], ump45: ['45acp', 25, 12, 100], p90: ['57mm', 50, 50, 100], galil: ['556nato', 60, 30, 90], famas: ['556nato', 60, 30, 90], ak47: ['762nato', 80, 30, 90], m4a1: ['556nato', 60, 30, 90],
  sg552: ['556nato', 60, 30, 90], aug: ['556nato', 60, 30, 90], scout: ['762nato', 80, 30, 90], awp: ['338magnum', 125, 10, 30], g3sg1: ['762nato', 80, 30, 90], sg550: ['556nato', 60, 30, 90], m249: ['556natobox', 60, 30, 200] };      // type, price, pack, limit (1.6)
const AS16 = { weapon_glock: 'glock18', weapon_tec9: 'glock18', weapon_usp_silencer: 'usp', weapon_hkp2000: 'usp', weapon_p250: 'p228', weapon_cz75a: 'p228', weapon_deagle: 'deagle', weapon_revolver: 'deagle', weapon_elite: 'elite', weapon_fiveseven: 'fiveseven', weapon_nova: 'm3', weapon_xm1014: 'xm1014',
  weapon_mac10: 'mac10', weapon_mp9: 'tmp', weapon_mp5sd: 'mp5navy', weapon_mp7: 'mp5navy', weapon_ump45: 'ump45', weapon_p90: 'p90', weapon_galilar: 'galil', weapon_famas: 'famas', weapon_ak47: 'ak47', weapon_m4a1: 'm4a1', weapon_m4a1_silencer: 'm4a1', weapon_sg556: 'sg552', weapon_aug: 'aug',
  weapon_ssg08: 'scout', weapon_awp: 'awp', weapon_g3sg1: 'g3sg1', weapon_scar20: 'sg550', weapon_m249: 'm249' };
stats.ammo = { guns: 0, bought: 0, spent: 0, spawn: 0 };
// every gun in the hand of a man in his buy zone, empty, part full and full: he pays for what was added, no more and no less; full is refused and free; not enough money fills what he can pay
function ammoTest(c) {
  const p = c.pawn, r = globalThis.__cs16.recs.get(c.slot), bad = (t) => { if (stats.errors.length < 30) stats.errors.push('spare ammo: ' + t); }; if (!p || !p.alive || !r || !r.inBuy) return;
  const keep = { w: p.weapons, a: p.active, m: c.money, fix: r.ammoFix, bought: r.bought.slice() }; r.ammoFix = [];
  for (const cls in AS16) { const A = AMMO16[AS16[cls]], mag = SHELLS.includes(cls) ? 1 : WDATA[cls][5], most = WDATA[cls][6], full = Math.min(Math.ceil(A[3] / mag), most), word = WDATA[cls][2] === 1 ? '!secammo' : '!primammo';
    for (const have of [...new Set([0, 1, full])]) for (const money of [16000, A[1] - 1, A[1] * 2]) {
      p.weapons = keep.w.filter((w) => w.data.d[2] !== WDATA[cls][2]); const w = p.give(cls); w.reserve = have; c.money = money; r.money = money; r.msg = '';
      hooks.OnPlayerChat({ player: c, text: word, team: 0 }); const added = (w.reserve - have) * mag, paid = money - c.money, cost = Math.ceil(added / A[2]) * A[1], t = cls + ' with ' + have + ' of ' + full + ', $' + money + ': '; stats.ammo.guns++; stats.ammo.bought += added; stats.ammo.spent += paid;
      if (paid !== cost) bad(t + added + ' rounds for $' + paid + ', they cost $' + cost); if (w.reserve > full || w.reserve < have) bad(t + 'has ' + w.reserve);
      const room = full - have, next = Math.ceil((added + mag) / A[2]) * A[1]; if (w.reserve < full && next <= money) bad(t + 'not filled up although he could pay: ' + w.reserve);
      if (!added && room && !/insufficient/.test(r.msg)) bad(t + 'nothing sold, and he is told "' + r.msg + '"'); if (!room && (!(OPTS.includes('nodata') ? /cannot carry|insufficient/ : /cannot carry/).test(r.msg) || paid)) bad(t + 'full, and he is told "' + r.msg + '" for $' + paid);
      const before = [w.reserve, c.money]; if (w.reserve === full) { hooks.OnPlayerChat({ player: c, text: word, team: 0 }); if (w.reserve !== before[0] || c.money !== before[1]) bad(t + 'a second time: ' + before + ' -> ' + [w.reserve, c.money]); } } }
  p.weapons = keep.w; p.active = keep.a; c.money = keep.m; r.money = keep.m; r.ammoFix = keep.fix; r.bought = keep.bought; r.msg = '';
}
// a gun and its ammo in one breath (a bot, !rebuy): the ammo is there and paid once CS2 has handed the gun over, also with option defer and swap
function ammoWithGun() {
  for (const c of players.slice(0, 16)) {
    const p = c.pawn, r = globalThis.__cs16.recs.get(c.slot); if (!p || !p.alive || !r || !r.inBuy || r.ammoFix.length) continue;      // (a gun still on its way would be paid out of the money set here)
    const id = c.team === 2 ? 'ak47' : 'famas', G = c.team === 2 ? 2500 : 2250; if (p.weapons.some((w) => AS16[w.cls] === id)) continue;
    c.money = 9000; r.money = 9000; hooks.OnPlayerChat({ player: c, text: '!' + id, team: 0 }); hooks.OnPlayerChat({ player: c, text: '!primammo', team: 0 });
    after(0.4, () => {
      if (c.pawn !== p || !p.alive || !c.connected) return;
      const w = p.weapons.find((x) => x.data.d[2] === 0), A = AMMO16[id]; if (!w || AS16[w.cls] !== id) return;
      const mag = w.data.d[5], full = Math.min(Math.ceil(A[3] / mag), w.data.d[6]); if (9000 - c.money > G + Math.ceil(full * mag / A[2]) * A[1]) return;      // (he bought more in between, perhaps another gun)
      stats.ammo.gun = (stats.ammo.gun || 0) + 1;
      if (w.reserve !== full) stats.errors.push(`spare ammo: ${id} and !primammo together: ${w.reserve} magazines of ${full}, paid $${9000 - c.money}, the gun is $${G}`);
      if (9000 - c.money < G + Math.ceil(full * mag / A[2]) * A[1]) stats.errors.push(`spare ammo: ${id} and !primammo together cost only $${9000 - c.money}`);
    });
  }
}
// a second into the round: who starts afresh has two magazines for his pistol, and the 1.6 HUD (option hudon) shows rounds
function ammoSpawnCheck() {
  for (const c of players) { const p = c.pawn, r = globalThis.__cs16.recs.get(c.slot); if (!c.connected || !p || !p.alive || !r) continue; const w = p.weapons.find((x) => x.data.d[2] === 1);
    if (r.fresh && w && !r.bought.includes('ammo_secondary') && !r.bought.some((x) => WPISTOL.includes(x))) { stats.ammo.spawn++; const want = Math.ceil((AS16[w.cls] === 'glock18' ? 40 : 24) / w.data.d[5]); if (w.reserve !== want) stats.errors.push('spare ammo at the round start: ' + w.cls + ' has ' + w.reserve + ' magazines, 1.6 gives ' + want + ', slot ' + c.slot); } }
}
const WPISTOL = ['glock18', 'usp', 'p228', 'deagle', 'elite', 'fiveseven'];
function ammoHudCheck() {
  for (const c of players) { const w = c.pawn && c.pawn.alive && c.pawn.active; if (!c.connected || !w || !AS16[w.cls] || !screen.on.has(c.slot + '|cs_root|stOn') || !screen.on.has(c.slot + '|cs_amb|on')) continue;
    let t = ''; for (let k = 0; k < 3; k++) for (let d = 0; d < 10; d++) if (screen.on.has(c.slot + '|cs_ar_' + k + '|d' + d)) t += d; if (w.hudAt === undefined || w.hudR !== w.reserve) { w.hudR = w.reserve; w.hudAt = time; } else if (time - w.hudAt > 0.5 && c.hudW === w && +t !== w.rounds()) { if (stats.errors.length < 30) stats.errors.push('the 1.6 HUD shows ' + t + ' spare rounds, ' + w.cls + ' has ' + w.rounds()); } c.hudW = w; }
}

// ---------------------------------------------------------------- what players do each tick
function mapOf(p) { for (const m of MAPS) { const [lo, hi] = m.bounds; if (p.x >= lo[0] - 64 && p.x <= hi[0] + 64 && p.y >= lo[1] - 64 && p.y <= hi[1] + 64) return m; } return null; }
const SLASH_INPUTS = ['cs16_cmd_buy_ak47', 'cs16_cmd_m4a1', 'cs16_cmd_vesthelm', 'cs16_cmd_hud_classic', 'cs16_cmd_maps', 'cs16_cmd_rebuy', 'cs16_cmd_buy_primammo', 'cs16_cmd_help'];
const BUY_CHAT = ['!buy ak47', '!m4a1', '!vesthelm', '!deagle', '!awp', '!buy primammo', '!hegren', '!flash', '!defuser', '!rebuy', '!dust2', '!nuke', '!maps', '!hud', '!class', '!help'];
let roundAt = -99, roundStarts = 0;
// option usekey: two humans (slot 0 T, slot 1 CT) go through what the buy key must and must not do, in the first round of the match
const USE = 128, INSPECT = 4096, useLog = []; let useAt = 0;
const HALF = 0.5, thing = (cls, p, d) => { const e = new Entity('', cls, { x: p.pos.x + d, y: p.pos.y, z: p.pos.z + 50 }); e.GetOwner = () => undefined; return e; };
const USE_STEPS = [      // [who, what, the menu afterwards, set up, the keys over the half second after it (0..1)]
  [0, 'E opens the menu', true, () => {}, (k) => (k < 0.1 ? USE : 0)], [0, 'E again closes it', false, () => {}, (k) => (k < 0.1 ? USE : 0)],
  [0, 'a held E opens it and leaves it open', true, () => {}, () => USE], [0, '  let go: still open', true, () => {}, () => 0],
  [0, 'he walks out of the zone: closed', false, (p) => { p.home = { ...p.pos }; p.pos = { ...p.pos, x: p.pos.x + 900 }; }, () => 0], [0, 'E outside the zone: nothing', false, () => {}, (k) => (k < 0.1 ? USE : 0)],
  [0, 'E held while he comes back into the zone: nothing', false, (p) => { p.pos = { ...p.home }; }, () => USE], [0, 'F (inspect): nothing', false, () => {}, (k) => (k < 0.1 ? INSPECT : 0)],
  [0, 'a gun on the ground where he looks: E is for it', false, (p) => { ground.push(thing('weapon_ak47', p, 60)); }, (k) => (k < 0.1 ? USE : 0)], [0, 'a gun behind him: the menu', true, (p) => { ground[0].pos.x -= 120; }, (k) => (k < 0.1 ? USE : 0)],
  [0, '  closed again beside a gun', false, () => {}, (k) => (k < 0.1 ? USE : 0)], [0, 'a door in reach: E is for it', false, (p) => { ground.length = 0; ahead = thing('func_door', p, 50); }, (k) => (k < 0.1 ? USE : 0)],
  [0, 'a wall in reach: the menu', true, (p) => { ahead = thing('worldent', p, 50); }, (k) => (k < 0.1 ? USE : 0)], [0, '  closed', false, () => { ahead = null; }, (k) => (k < 0.1 ? USE : 0)],
  [1, 'a CT beside the bomb: E is for it', false, (p) => { const b = thing('planted_c4', p, 40); b.fake = true; b.explodeAt = 1e9; plantedC4s.push(b); }, (k) => (k < 0.1 ? USE : 0)], [1, 'the bomb is gone: the menu', true, () => { plantedC4s = plantedC4s.filter((b) => !b.fake); }, (k) => (k < 0.1 ? USE : 0)],
  [1, '  closed', false, () => {}, (k) => (k < 0.1 ? USE : 0)], [1, 'a CT who defuses: E is for it', false, (p) => { p.defusing = {}; }, (k) => (k < 0.1 ? USE : 0)], [1, '  closed', false, (p) => { p.defusing = undefined; }, () => 0]];
function useStep(c, p) {
  if (warmup || time - roundAt < 1.5 || roundStarts > 1 || useAt >= USE_STEPS.length) return false;
  p.ang = { pitch: 0, yaw: 0, roll: 0 };
  const [who, what, open, set, keys] = USE_STEPS[useAt]; if (c.slot !== who) return true;
  const rec = globalThis.__cs16.recs.get(c.slot); if (useLog.at !== useAt) { useLog.at = useAt; useLog.t = time; if (useAt === 0 || USE_STEPS[useAt - 1][0] !== who) { hooks.OnPlayerChat({ player: c, text: '!close', team: 0 }); } set(p); }
  const k = (time - useLog.t) / HALF; p.buttons = keys(k); if (k < 1) return true;
  const is = !!(rec.menu && rec.menu.kind === 'buy'); stats.useKey = (stats.useKey || 0) + 1; if (is !== open) stats.errors.push('buy key: ' + what + ' (the menu is ' + (is ? 'open' : 'shut') + ')'); useAt++;
  return true;
}
function act(c) {
  const p = c.pawn;
  if (!p || !p.alive) return;
  p.prev = p.buttons; p.buttons = 0;
  // the script keeps players on their map: check where they are
  const m = mapOf(p.pos);
  if (!m) { stats.outside++; if (OPTS.includes('dbg') && !c.reported) { c.reported = true; const r = globalThis.__cs16.recs.get(c.slot); console.log(`t=${time.toFixed(2)} off-map slot ${c.slot} team ${c.team} pos ${JSON.stringify(p.pos)} rec map=${r && r.map} alive=${r && r.alive} warmup=${warmup}`); } }
  if (OPTS.includes('usekey') && c.slot < 2 && useStep(c, p)) return;
  if (Math.random() < 0.01) p.buttons |= 128;                     // use = buy menu
  if (Math.random() < 0.004) p.buttons |= 4096;                   // inspect: nothing of ours
  // option rush: everybody opens the buy menu in the same tick at the start of every round and goes through all its pages; option hudon: and everybody has the 1.6 HUD on (27 Dec 2026)
  if (OPTS.includes('hudon') && c.hudFor !== globalThis.__cs16.recs.get(c.slot)) { c.hudFor = globalThis.__cs16.recs.get(c.slot); if (c.hudFor) hooks.OnPlayerChat({ player: c, text: '!hud raised', team: 0 }); }
  if (OPTS.includes('rush') && time - roundAt > 0.5 && time - roundAt < 20) { const r = globalThis.__cs16.recs.get(c.slot), k = Math.floor((time - roundAt - 0.5) * 64 + 0.5);
    if (r && !r.menu && k % 64 === 0) hooks.OnPlayerChat({ player: c, text: '!buy', team: 0 });
    else if (r && r.menu && r.menu.kind === 'class' && k % 64 === 32) hooks.OnCustomHudClicked({ player: c, buttonId: 'cs_mb' + c.slot % 5 });
    else if (r && r.menu && r.menu.page === 'main' && k % 128 === 32) hooks.OnCustomHudClicked({ player: c, buttonId: 'cs_mb' + (Math.floor(k / 128) + c.slot) % 9 });
    else if (r && r.menu && r.menu.page !== 'main' && k % 128 === 96) { const n = r.menu.rows.length - 1; hooks.OnCustomHudClicked({ player: c, buttonId: 'cs_mb' + (c.slot % 3 ? n : c.slot % n) }); } }
  // option classf: E (use) while the class menu is open; half a second later the player must wear a model of their team's class
  if (OPTS.includes('classf') && !c.bot) { const r = globalThis.__cs16.recs.get(c.slot);
    if (r && r.menu && r.menu.kind === 'class' && !c.fPressed) { c.fPressed = true; p.buttons |= 128; stats.classF = (stats.classF || 0) + 1;
      after(0.5, () => { const r2 = globalThis.__cs16.recs.get(c.slot);
        if (p.alive && c.team === p.team && !(r2 && r2.menu && r2.menu.kind === 'class') && (!r2 || !r2.cls || r2.clsTeam !== c.team || !p.model))
          after(1, () => { const r3 = globalThis.__cs16.recs.get(c.slot);       // (churn may have changed his side in that half second: still so a second later?)
            if (c.pawn === p && p.alive && c.connected && c.team === p.team && !(r3 && r3.menu && r3.menu.kind === 'class') && (!r3 || !r3.cls || r3.clsTeam !== c.team || !p.model)) stats.errors.push('E over the class menu left slot ' + c.slot + ' without a model'); }); }); }
    else if (!(r && r.menu && r.menu.kind === 'class')) c.fPressed = false; }
  if (c.capture && Math.random() < 0.05) { stats.clicks++; hooks.OnCustomHudClicked({ player: c, buttonId: 'cs_mb' + Math.floor(Math.random() * 10) }); }
  if (Math.random() < 0.002) hooks.OnPlayerChat({ player: c, text: BUY_CHAT[Math.floor(Math.random() * BUY_CHAT.length)], team: 0 });
  if (Math.random() < 0.002) { const n = SLASH_INPUTS[Math.floor(Math.random() * SLASH_INPUTS.length)]; if (!inputs[n]) throw new Error('no script input ' + n); stats.slash++; inputs[n]({ activator: p }); }
  if (frozen || !roundLive) return;
  // move around a little, sometimes fall
  p.pos.x += R(-3, 3); p.pos.y += R(-3, 3);
  if (Math.random() < 0.0005) { p.vel.z = -R(400, 900); after(0.05, () => { if (p.alive) { stats.falls++; hooks.OnPlayerLand({ player: p }); p.vel.z = 0; } }); }
  // shoot someone of the other team on the same map
  if (Math.random() < 0.004) {
    const foes = players.filter((o) => o.pawn && o.pawn.alive && o.team !== c.team && mapOf(o.pawn.pos) === m);
    if (!foes.length) return;
    const v = foes[Math.floor(Math.random() * foes.length)].pawn;
    const w = p.active || p.weapons[0];
    if (!w) return;
    const d = w.data.d;
    const hg = [1, 2, 2, 3, 4, 5, 6, 7][Math.floor(Math.random() * 8)];
    if (d[1] === 0) { hooks.OnKnifeAttack({ weapon: w, attackType: Math.random() < 0.5 ? 0 : 1 }); }
    if (d[1] === 9) { hooks.OnGrenadeThrow({ weapon: w, projectile: new Entity('', 'hegrenade_projectile') });
      const proj = new Entity('', 'hegrenade_projectile', { x: v.pos.x + R(-200, 200), y: v.pos.y, z: v.pos.z + 20 });
      const r = hooks.OnModifyPlayerDamage({ player: v, damage: 60, damageTypes: 64, damageFlags: 0, hitGroup: 0, inflictor: proj, attacker: p });
      if (!(r && r.abort)) hit(v, r ? r.damage : 60, p, null); return; }
    if (d[1] === 7) return;
    const dist = Math.hypot(v.pos.x - p.pos.x, v.pos.y - p.pos.y);
    const mult = [1, 4, 1, 1.25, 1, 1, 0.75, 0.75, 1][hg];
    let cs2 = d[3] * Math.pow(d[4], dist / 500) * mult * (Math.random() < 0.15 ? 0.5 : 1);
    const r = hooks.OnModifyPlayerDamage({ player: v, damage: cs2, damageTypes: 2, damageFlags: 0, hitGroup: hg, inflictor: p, attacker: p, weapon: w });
    stats.dmg.n++; stats.dmg.cs2 += cs2; stats.dmg.s16 += r && !r.abort ? r.damage : r && r.abort ? 0 : cs2;
    if (r && r.abort) return;
    hit(v, r ? r.damage : cs2, p, w);
  }
  // terrorists with the bomb plant it now and then; CTs defuse
  const c4 = p.weapons.find((w) => w.cls === 'weapon_c4');
  if (c4 && m && Math.random() < 0.003) {
    const site = m.sites[Math.floor(Math.random() * m.sites.length)];
    const pos = { x: (site.mins[0] + site.maxs[0]) / 2, y: (site.mins[1] + site.maxs[1]) / 2, z: site.mins[2] };
    p.weapons = p.weapons.filter((w) => w !== c4);
    const pc = new Entity('', 'planted_c4', pos);
    pc.site = site.letter; pc.explodeAt = time + 45; pc.map = m;
    pc.IsBombsiteA = () => site.letter === 'A'; pc.IsBombsiteB = () => site.letter === 'B'; pc.GetExplodeTime = () => pc.explodeAt;
    plantedC4s.push(pc); stats.plants++;
    hooks.OnBombPlant({ plantedC4: pc });
  }
  if (c.team === 3 && Math.random() < 0.0004) {
    const pc = plantedC4s.find((x) => x.valid && x.map === m);
    if (pc) { pc.valid = false; stats.defuses++; hooks.OnBombDefuse({ plantedC4: pc }); }
  }
}

// ---------------------------------------------------------------- run
const TICK = 1 / 64;
const WARMUP = 20;
let lastPrint = 0;
while (time < SECONDS) {
  time += TICK;
  for (let i = later.length - 1; i >= 0; i--) if (later[i].at <= time) { const f = later[i].fn; later.splice(i, 1); f(); }
  if (OPTS.includes('reset') && (Math.abs(time - 1) < TICK / 2 || Math.abs(time - SECONDS / 2) < TICK / 2)) undoCvars();
  if (warmup && time > WARMUP) { warmup = false; for (const c of players) if (c.pawn) c.pawn.alive = false; startRound(); }      // (a match starts with new pawns: what was bought in the warmup is gone)
  if (roundLive && !frozen) roundTime = Math.max(0, roundTime - TICK);
  for (const pc of plantedC4s) if (pc.valid && time >= pc.explodeAt) {
    pc.valid = false; stats.explodes++;
    for (const c of players) if (c.pawn && c.pawn.alive) {
      const d = Math.hypot(c.pawn.pos.x - pc.pos.x, c.pawn.pos.y - pc.pos.y, c.pawn.pos.z - pc.pos.z);
      if (d < 1750) { const r = hooks.OnModifyPlayerDamage({ player: c.pawn, damage: 500, damageTypes: 64, damageFlags: 0, hitGroup: 0, inflictor: pc }); if (!(r && r.abort)) hit(c.pawn, r ? r.damage : 500, null, null); }
    }
    hooks.OnBombExplode({ plantedC4: pc });
  }
  if (warmup) for (const c of players) if (c.pawn && !c.pawn.alive && Math.random() < 0.02) c.spawn();
  for (const c of players) act(c);
  // churn: people leave and join, change team
  if (OPTS.includes('churn') && Math.random() < 0.01) {
    const c = players[Math.floor(Math.random() * N)];
    if (c.connected && Math.random() < 0.5) { c.connected = false; if (c.pawn) c.pawn.valid = false; hooks.OnPlayerDisconnect({ playerSlot: c.slot }); after(R(2, 20), () => { c.connected = true; c.team = Math.random() < 0.5 ? 2 : 3; c.money = 800; c.pawn = null; hooks.OnPlayerActivate({ player: c }); if (warmup) c.spawn(); }); }
    else if (c.connected) { c.team = c.team === 2 ? 3 : 2; if (c.pawn) { c.pawn.alive = false; hooks.OnPlayerTeamChanged({ player: c.pawn, oldTeam: 0 }); } if (warmup) c.spawn(); }
  }
  // the server's own words (27 Dec 2026): the map must do nothing at all on them
  if (!warmup && Math.abs(time - 40) < TICK / 2) for (const w of ['!shop', '!shop 3', '!skin', '!model', '!model frog', '!smoke', '!skins', '!models']) for (const c of players.slice(0, 8)) {
    const r = globalThis.__cs16.recs.get(c.slot); if (!r) continue; const b = [r.menu, r.msg, r.msgUntil, c.money, c.pawn && c.pawn.weapons.length].join('|');
    hooks.OnPlayerChat({ player: c, text: w, team: 0 }); stats.serverWords = (stats.serverWords || 0) + 1;
    if ([r.menu, r.msg, r.msgUntil, c.money, c.pawn && c.pawn.weapons.length].join('|') !== b) stats.errors.push('the map answers ' + w);
  }
  if (!warmup && Math.abs(time - 40) < TICK / 2) for (const n of Object.keys(inputs)) if (/^cs16_cmd_(shop|skins?|models?|smoke)$/.test(n)) stats.errors.push('an input for a word of the server: ' + n);
  calls = 0;
  const t0 = process.hrtime.bigint();
  thinkFn && thinkFn(); if (Math.round(time / TICK) % 4 === 0) { screenCheck(); ammoHudCheck(); }
  if (!warmup && Math.abs(time - roundAt - 1) < TICK / 2) ammoSpawnCheck(); if (!warmup && Math.abs(time - roundAt - 1.2) < TICK / 2) for (const c of players.slice(0, 12)) ammoTest(c);
  if (!warmup && Math.abs(time - roundAt - 2) < TICK / 2) ammoWithGun();
  stats.tickMs.push(Number(process.hrtime.bigint() - t0) / 1e6);
  stats.callsPerTick.push(calls);
  if (time - lastPrint > 60) { lastPrint = time; stats.money.push(players.slice(0, 4).map((c) => c.money)); }
}
// guns players hold, and their spare ammo (a bought gun should have had its ammo bought too, for bots at least)
{ const prim = []; for (const c of players) if (c.pawn && c.pawn.alive) for (const w of c.pawn.weapons) if (w.data.d[2] === 0) prim.push((c.bot ? 'bot ' : '') + w.cls.replace('weapon_', '') + ':' + w.clip + '/' + w.reserve);
  console.log('primaries at the end:', prim.slice(0, 12).join(', ')); }
const avg = (a) => a.reduce((x, y) => x + y, 0) / Math.max(1, a.length);
const pct = (a, q) => { const s = [...a].sort((x, y) => x - y); return s[Math.floor(s.length * q)]; };
console.log(`players ${N}, ${SECONDS} s: rounds ${stats.rounds} (end reasons ${JSON.stringify(stats.wins)}), kills ${stats.kills}, plants ${stats.plants}, defuses ${stats.defuses}, explosions ${stats.explodes}, falls ${stats.falls}`);
console.log(`script per tick: avg ${avg(stats.tickMs).toFixed(3)} ms, 99% ${pct(stats.tickMs, 0.99).toFixed(3)} ms, max ${Math.max(...stats.tickMs).toFixed(2)} ms; engine calls avg ${avg(stats.callsPerTick).toFixed(0)}, 99% ${pct(stats.callsPerTick, 0.99)}`);
console.log(`hud classes ${stats.hud}, slash inputs ${stats.slash}, hud texts ${stats.hudVars}, sounds ${stats.sounds}, teleports ${stats.teleports}, menu clicks ${stats.clicks}, models ${stats.models}, knife models ${stats.knifeModels || 0}; ticks with a player off every map ${stats.outside}`);
console.log(`damage: ${stats.dmg.n} hits, CS2 avg ${(stats.dmg.cs2 / Math.max(1, stats.dmg.n)).toFixed(1)} -> 1.6 avg ${(stats.dmg.s16 / Math.max(1, stats.dmg.n)).toFixed(1)}; money samples ${JSON.stringify(stats.money.slice(-3))}`);
// the hello for the server's plugin: at the map's start and at every round start, with the script's version and nothing behind it
{ const h = stats.cvars.filter((c) => /cs16 hello/.test(c)), v = (/const VERSION = '([^' ]+)/.exec(src) || [])[1]; if (h.length !== 1 + roundStarts || roundStarts < 1 || h.some((x) => x !== 'echo cs16 hello ' + v)) stats.errors.push('hello for the plugin: ' + h.length + ' for ' + roundStarts + ' round starts, first ' + h[0] + ', the version is ' + v); }
console.log(`screens: ${screen.menus} looks at a menu with the cursor, ${screen.blank} with a line missing; ${screen.bars} at a message bar, ${screen.empty} without text`);
console.log(`spare ammo: ${stats.ammo.guns} purchases tried, ${stats.ammo.bought} rounds for $${stats.ammo.spent}; ${stats.ammo.spawn} pistols at a round start, ${stats.ammo.gun || 0} guns bought together with ammo`);
if (stats.swaps) console.log('guns swapped by the loadout: ' + stats.swaps);
const msgs = stats.msgs.filter((m) => !/script time/.test(m));
console.log('script log (last 12):\n  ' + msgs.slice(-12).join('\n  '));
// every living human with no class menu open wears a model (6 Dec 2026: F over the class menu left the player without one)
{ const recs = globalThis.__cs16.recs;
  const bare = players.filter((c) => c.connected && !c.bot && c.pawn && c.pawn.alive && c.pawn.valid !== false && !c.pawn.model
    && !(recs.get(c.slot) && recs.get(c.slot).menu && recs.get(c.slot).menu.kind === 'class'));
  console.log(`humans alive without a model: ${bare.length}` + (stats.classF ? `; F over the class menu ${stats.classF} times` : ''));
  if (bare.length) stats.errors.push('humans alive without a model: ' + bare.map((c) => c.slot).join(' ')); }
if (stats.errors.length) { console.log('ERRORS:\n  ' + [...new Set(stats.errors)].join('\n  ')); process.exit(1); }
if (stats.rounds < 2) { console.log('ERROR: rounds did not end'); process.exit(1); }
if (OPTS.includes('reset')) { const now = ['mp_playercashawards', 'mp_startmoney', 'mp_ignore_round_win_conditions'].map((k) => cvarNow.get(k)).join(' '); console.log('settings after a reset: ' + now); if (now.split(' ').slice(0, 2).join(' ') !== '0 800') process.exit(1); }
if (OPTS.includes('usekey')) { console.log('buy key: ' + (stats.useKey || 0) + ' of ' + USE_STEPS.length + ' steps'); if (stats.useKey !== USE_STEPS.length) process.exit(1); }
console.log('ok');
