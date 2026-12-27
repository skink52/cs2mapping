// Runs the shipped src/mg_trenchwarfare.js (built from src/modules by create/build_script.mjs) on a stand-in cs_script engine where
// only the CURRENT API exists (Instance / Entities / Console; any deprecated Instance.* name throws). World: out/entities.json and
// the HUD xml / css restaged by tools/restage_out.py; the charge rooms: test/charge_solids.json (test/charge_solids.py). Humans are driven through every role (infantry, mortar crews at the table, ammo
// box and tube, pilots flying, strafing and bombing); the infantry fight is a rate model (CS2's bots and players can't run here).
//
// usage: node test/mock.mjs [players=32] [seconds=120] [key=value ...]
//   seed=<n>         random seed (the script's Math.random too); default 7
//   humans=<n>       how many players are human (default 2 x round(players / 3), split evenly between the sides; the rest bots)
//   scenario=<name>  one bug class: round | churn | crew | air | reload | edge, or a bot case: bots | lopsided | full | yield |
//                    threshold | botround | handover | nobots (none added) | addbots (an admin adds and removes some), or the server plugin: shop | server | events | farm | looks,
//                    or cadence (shots of a crew of two and of one man) | gaslock (gas is earned) | ram (aircraft that touch) | sight (bomb ring, cockpit view),
//                    or restart (mp_restartgame at any moment, CS2's team intro and freeze time) | room (no damage in the briefing room) | lethal (what a mortar shell kills),
//                    or plates (the small HUD plates: points beside CS2's clock, slat widths, first card, headlines),
//                    or sound (engine and wind follow the throttle, one gun report a round, each shell its own sound at the right moment),
//                    or hudnet (almost no room on the HUD copies: whole plates or none),
//                    or nades | library | rifles (both sides' streak rifles: earned, swapped, kept, side changed, not handed over)
//                    (all = every one, each in its own process)
//   fill=1           bots come and go through an admin's bot_quota / bot_quota_mode (CS2's "fill"): only humans are created, split
//                    by split=<T>,<CT> (default humans / 2 each); the bot scenarios always run this way
//   mode=balance     one round window with the real CONFIG, a JSON result line (test/sim_balance via create/sim_balance.mjs); json=1 only that
//   joins=<secs>     every so many seconds one or two humans leave and others take a free slot, a man changes sides or watches: a full server over hours
//   hudkeep=1        the HUD layouts outlive a round (nobody has seen in CS2 whether they do): what they were sent adds up over the whole run
//   perf=<avg>,<max> fail when the script's think time (ms per tick) is over these
//   script=<file>    run this build of the script instead of src/mg_trenchwarfare.js (no stale check)
//   sounds=0         leave out the sound emitters of tools/patch_sounds.py (out/step8/patch_sounds.entities.json, added to the
//                    deployed map's out/entities.json by default): the script must then fire nothing at them
//   plugin=1         a stand-in for the server plugin WarfareMode answers (test/mock_plugin.mjs), every human wears a shop uniform and the map
//                    holds every model of CONFIG.UNIFORMS and of the plugin's list; without it nobody answers, as on a server with no plugin
//   uniforms=<n>     what the map holds: new = those models, none = no uniform props at all; default the four of today's map (scenario looks: props that
//                    do not say their model)
//   planes=old       the aircraft as before 23 Dec 2026: level, no blurred airscrew in the map; default: as chain stage 9v_planes leaves them
//   MOCK_LOG=1       print the script's console lines as they come
// Fails (exit 1) on: a script error, a stale build, a call outside the current API, an input fired at a missing entity or one its
// class lacks, a HUD id / class the xml / css lacks, a HUD call for a bot, SetModel on a shrunk pawn or after the kit was issued,
// a model the map has not loaded, on a dead pawn or within 0.2 s of its spawn, a line to the plugin that names more than who and what,
// a kill reported wrongly (expectKill), a team kill credited, and every invariant below. Default runs with 16+ players and 300+ s print a coverage table: a feature at 0 fails.
// Invariants every 16 ticks: crew seats and aircraft point only at connected players of that side who hold them; no live pawn out of
// an aircraft left shrunk or on a camera, none frozen outside the sight; no non-finite position.
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { build } from '../../../create/build_script.mjs';
import { MockPlugin, CATALOG, modelOf } from './mock_plugin.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const argv = process.argv.slice(2), posArgs = argv.filter((a) => !a.includes('=')), opt = Object.fromEntries(argv.filter((a) => a.includes('=')).map((a) => { const i = a.indexOf('='); return [a.slice(0, i), a.slice(i + 1)]; }));
const N = Math.min(64, +(posArgs[0] || 32)), SECONDS = +(posArgs[1] || 120);
const SCEN = opt.scenario || '', BAL = opt.mode === 'balance', JSONONLY = opt.json === '1';
const SCENARIOS = ['hudnet', 'mine', 'round', 'restart', 'room', 'lethal', 'clock', 'churn', 'crew', 'air', 'reload', 'edge', 'bots', 'lopsided', 'full', 'yield', 'threshold', 'botround', 'handover', 'nobots', 'addbots', 'front', 'barrage', 'sound', 'spot', 'gas', 'weather', 'hudstuck', 'plates', 'shop', 'server', 'events', 'farm', 'looks', 'nades', 'library', 'rifles', 'guns0', 'guns1', 'cadence', 'gaslock', 'sabgas', 'lives', 'ram', 'sight', 'limits', 'charge', 'chargebare', 'guest'];
// the bot scenarios: humans per side (T, CT); bots join through an admin's bot_quota (fill)
const FILLSCEN = { bots: [2, 2], lopsided: [4, 0], full: [32, 32], yield: [2, 2], threshold: [2, 2], botround: [2, 2], handover: [2, 2], nobots: [2, 2], addbots: [2, 2] };
const ADMINFILL = 16;     // the map adds no bots by itself: in the fill runs an admin sets bot_quota_mode fill, bot_quota 16 before the first round
const FILL = opt.fill === '1' || !!FILLSCEN[SCEN];

if (SCEN === 'all') {                      // every scenario in its own process (fresh module state), pass / total
  let ok = 0; const lines = [];
  for (const s of SCENARIOS) {
    const r = spawnSync(process.execPath, [fileURLToPath(import.meta.url), String(N), String(/^charge/.test(s) ? Math.max(SECONDS, 300) : SECONDS), 'scenario=' + s, ...(opt.seed ? ['seed=' + opt.seed] : []), ...(opt.script ? ['script=' + opt.script] : [])], { encoding: 'utf8' });
    const last = (r.stdout || '').trim().split('\n').filter((l) => /^RESULT|^FAIL/.test(l));
    if (r.status === 0) ok++;
    lines.push((r.status === 0 ? 'pass ' : 'FAIL ') + s.padEnd(9) + ' ' + (last.slice(0, 4).join(' | ') || (r.stderr || '').slice(-300)));
  }
  for (const l of lines) console.log(l);
  console.log('scenarios: ' + ok + ' / ' + SCENARIOS.length + ' pass');
  process.exit(ok === SCENARIOS.length ? 0 : 1);
}

let seed = +(opt.seed || 7); Math.random = () => { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return seed / 0x7fffffff; };
const rnd = () => Math.random();
const fails = [];
const fail = (m) => { if (!fails.includes(m) && fails.length < 40) fails.push(m); };
let time = 0, tick = 0;
const stats = { hows: {}, hud: 0, vars: 0, hudBots: 0, hudLost: 0, screenChecks: 0, screenBad: 0, fires: {}, dmg: 0, kills: 0, teleports: 0, moves: 0, traces: 0, msgs: [], cmds: {}, setModel: 0,
                killsBy: {}, killsTeam: { 2: 0, 3: 0 }, killsTeamBy: {}, deaths: { 2: 0, 3: 0 }, assists: 0, mortarAssists: 0, teamKills: 0, blockedSeen: 0, rounds: 0, restarts: 0, terminations: [], clockEnds: 0, noCreditBlast: { 2: 0, 3: 0 },
                planeHitsRifle: 0, chats: {}, churn: {}, pieces: {}, sounds: {}, echo: [] };
const piece = (k, n) => { stats.pieces[k] = (stats.pieces[k] || 0) + (n === undefined ? 1 : n); };

// CS2's own game mode file has set these before the script starts (gamemode_casual.cfg)
let quota = 10, quotaMode = 'fill', kickAll = false, fillTie = 2;
// ... and these; mp_team_intro_time is the engine's own default. hold: everybody is frozen and sees CS2's own picture until then
const CV = { mp_freezetime: 5, mp_team_intro_time: 6.5, mp_respawn_on_death_t: 0, mp_respawn_on_death_ct: 0 };
let hold = { intro: 0, freeze: 0 }, roundsPlayed = 0;
const held = () => time < hold.intro || time < hold.freeze;

// ------------------------------------------------------------------ the shipped script must be the build of the modules
// script=<file> runs another build instead (no stale check): how docs/REVIEW_SCRIPT_1.md proved each scenario fails without its fix
const built = build(path.join(root, 'src/build.json'), { check: true });
if (built.stale && !opt.script) { console.log('FAIL src/mg_trenchwarfare.js is stale: run  node ../../create/build_script.mjs src/build.json'); process.exit(1); }
const SRC = fs.readFileSync(opt.script ? path.resolve(opt.script) : path.join(root, 'src/mg_trenchwarfare.js'), 'utf8');
const m = /^import \{([^}]*)\} from "cs_script\/point_script";$/m.exec(SRC);
if (!m) { console.log('FAIL no import line in the shipped script'); process.exit(1); }
const RUNSRC = SRC.replace(m[0], 'const {' + m[1] + '} = globalThis.__cs;');

// ------------------------------------------------------------------ enums from Valve's d.ts (the same file api.py reads)
const dts = fs.readFileSync(path.join(root, 'test/point_script.d.ts'), 'utf8');
const ENUMS = {};
for (const mm of dts.matchAll(/export enum (\w+)\s*\{([^}]*)\}/g)) {
  const e = {}; let v = -1;
  for (let item of mm[2].replace(/\/\*[\s\S]*?\*\//g, '').replace(/\/\/.*$/gm, '').split(',')) {
    item = item.trim(); if (!item) continue;
    const [k, ex] = item.split('=').map((s) => s.trim());
    if (ex !== undefined) { const sh = ex.match(/^(-?\d+)\s*<<\s*(\d+)$/); v = sh ? (+sh[1]) << +sh[2] : +ex; } else v++;
    e[k] = v;
  }
  ENUMS[mm[1]] = e;
}
const IN = ENUMS.CSInputs, MT = ENUMS.CSMoveType, DT = ENUMS.CSDamageTypes, DF = ENUMS.CSDamageFlags, GS = ENUMS.CSGearSlot, CAM = ENUMS.CustomCameraMode;

// ------------------------------------------------------------------ world
const ENTS = JSON.parse(fs.readFileSync(path.join(root, 'out/entities.json'), 'utf8'));
// the sound emitters of tools/patch_sounds.py (tw_whistle_attack, tw_plane_dive_N, tw_rain_tin_<tg>_N): not in the deployed map that
// out/entities.json restages, so they are added from the patch's own list (names already present are not added twice); sounds=0: none
const SNDF = path.join(root, 'out/step8/patch_sounds.entities.json');
if (opt.sounds !== '0' && fs.existsSync(SNDF)) {
  const have = new Set(ENTS.map((e) => e.name));
  for (const e of JSON.parse(fs.readFileSync(SNDF, 'utf8')).entities) if (!have.has(e.name)) ENTS.push({ name: e.name, cls: e.cls, origin: e.origin, angles: e.angles });
}
// the star shell rigs of tools/patch_flares.py (tw_flare_N, tw_flare_light_N), the same way; flares=0: none (the script must do nothing)
const FLF = path.join(root, 'out/step22/patch_flares.entities.json');
if (opt.flares !== '0' && fs.existsSync(FLF)) {
  const have = new Set(ENTS.map((e) => e.name));
  for (const e of JSON.parse(fs.readFileSync(FLF, 'utf8')).entities) if (!have.has(e.name)) ENTS.push({ name: e.name, cls: e.cls, origin: e.origin, angles: e.angles });
}
// the gas cloud rigs of tools/patch_gas.py (tw_gas_N, tw_gas_snd_N), the same way; gas=0: none (the clouds must still work, unseen)
const GSF = path.join(root, 'out/step23/patch_gas.entities.json');
if (opt.gas !== '0' && fs.existsSync(GSF)) {
  const have = new Set(ENTS.map((e) => e.name));
  for (const e of JSON.parse(fs.readFileSync(GSF, 'utf8')).entities) if (!have.has(e.name)) ENTS.push({ name: e.name, cls: e.cls, origin: e.origin, angles: e.angles });
}
// the distant gun flash rigs of tools/patch_dress.py (tw_gunflash_<ct|t>_N, tw_gunflash_snd_<ct|t>), the same way; guns=0: none
const GFF = path.join(root, 'out/step25/patch_dress.entities.json');
if (opt.guns !== '0' && fs.existsSync(GFF)) {
  const have = new Set(ENTS.map((e) => e.name));
  for (const e of JSON.parse(fs.readFileSync(GFF, 'utf8')).entities) if (!have.has(e.name)) ENTS.push({ name: e.name, cls: e.cls, origin: e.origin, angles: e.angles });
}
// the aircraft as tools/patch_planes.py (chain stage 9v_planes) leaves them: on wheels and tail skid, the airscrew on the nose, a hidden prop per side
// that shows the blurred one. out/entities.json of a map from before that stage has them level: posed here with the same numbers
const PLANES = { t: { dir: 'plane_dr1', hub: [120.6, 0, 63], pitch: -16.44, lift: -24.93, eye: [40, 0, 91.5] }, ct: { dir: 'plane_spad7', hub: [116.6, 0, 60], pitch: -16.54, lift: -23.71, eye: [40, 0, 87.5] } };
const planeOf = (tg) => 'models/tw/ext/' + PLANES[tg].dir + '/' + PLANES[tg].dir;
// Source's AngleVectors on its own, not the script's: a point of the aircraft's own axes [ahead, port, up] in the world
function bodyPoint(o, ang, v) {
  const r = Math.PI / 180, sp = Math.sin(ang[0] * r), cp = Math.cos(ang[0] * r), sy = Math.sin(ang[1] * r), cy = Math.cos(ang[1] * r), sr = Math.sin(ang[2] * r), cr = Math.cos(ang[2] * r);
  return [o[0] + v[0] * cp * cy + v[1] * (sr * sp * cy - cr * sy) + v[2] * (cr * sp * cy + sr * sy), o[1] + v[0] * cp * sy + v[1] * (sr * sp * sy + cr * cy) + v[2] * (cr * sp * sy - sr * cy), o[2] - v[0] * sp + v[1] * sr * cp + v[2] * cr * cp];
}
for (const e of ENTS) {
  const k = /^tw_plane_(t|ct)_(\d+)$/.exec(e.name || ''); if (!k) continue;
  const P = PLANES[k[1]], q = ENTS.find((x) => x.name === 'tw_prop_' + k[1] + '_' + k[2]);
  e.model = planeOf(k[1]) + '_dyn.vmdl'; if (q) q.model = planeOf(k[1]) + '_prop.vmdl';
  if (opt.planes === 'old' || Math.abs(e.angles[0]) > 5) continue;
  e.angles = [P.pitch, e.angles[1], e.angles[2]]; e.origin = [e.origin[0], e.origin[1], e.origin[2] + P.lift];
  if (q) { q.origin = bodyPoint(e.origin, e.angles, P.hub); q.angles = [P.pitch, e.angles[1], q.angles[2]]; }
}
for (let i = ENTS.length - 1; i >= 0; i--) if (/^tw_prop_spin_/.test(ENTS[i].name || '')) ENTS.splice(i, 1);
if (opt.planes !== 'old') for (const tg of ['t', 'ct']) ENTS.push({ name: 'tw_prop_spin_' + tg, cls: 'prop_dynamic', origin: [0, 0, -3600], angles: [0, 0, 0], model: planeOf(tg) + '_prop_spin.vmdl' });
const propModels = new Set(ENTS.filter((e) => /^tw_prop_/.test(e.name || '')).map((e) => e.model));
// what the hidden props tw_uniform_N show (tools/patch_uniforms.py): out/entities.json names each one's model (tools/restage_out.py); a file
// from before 22 Dec 2026 does not: then the four old ones, in the order that tool numbers them. A scenario starts from those four; addUniforms (plugin=1, uniforms=new, scenarios) = a later map build, one more prop per model
const mapModels = new Set();                // every model the map has loaded so far
const TODAY = ['tw_de_a', 'tw_de_b', 'tw_gb_a', 'tw_gb_b'].map((n) => 'models/tw/players/' + n + '/' + n + '.vmdl');
for (const e of ENTS) { const k = /^tw_uniform_(\d+)$/.exec(e.name || ''); if (!k) continue; if (opt.scenario && +k[1] > 4) { e.name = ''; continue; } if (opt.uniforms === 'none') { e.name = ''; continue; } e.model = e.model || TODAY[+k[1] - 1]; mapModels.add(e.model);
  if (!['out/addon', '../../../links/content_addons/mg_trenchwarfare'].some((d) => fs.existsSync(path.join(root, d, e.model)))) fail(   // the soldiers of 22 Dec 2026 went straight into the addon
    'the map shows a model the addon lacks: ' + e.model); }
function addUniforms(list) {
  for (const model of list) if (!mapModels.has(model)) {
    const d = { name: 'tw_uniform_' + (mapModels.size + 1), cls: 'prop_dynamic', origin: [0, 0, -3000], angles: [0, 0, 0], model }; mapModels.add(model); ENTS.push(d);
    const e = new Ent(d.name, d.cls, { x: 0, y: 0, z: -3000 }); e.model = model; byName.set(d.name, [e]);
  }
}
// fog=low: the map build with the ground band (tw_mist renamed tw_mist_low); fog=none: no gradient fog at all
if (!opt.fog && ENTS.some((e) => e.name === 'tw_mist_low')) opt.fog = 'low';   // integration, 22 Dec 2026: a restaged band map names it itself (scenario=all and the plain gate run pass no fog=)
if (opt.fog === 'low') for (const e of ENTS) if (e.name === 'tw_mist') e.name = 'tw_mist_low';
// what the map builder is asked for (docs/SCRIPT.md "The charge"): in scenario charge the map has it, in every other run it has what out/entities.json has
if (SCEN === 'chargebare') for (let i = ENTS.length - 1; i >= 0; i--) if (/^tw_mine_/.test(ENTS[i].name || '')) ENTS.splice(i, 1);
if (SCEN === 'charge') for (const [tg, sx] of [['ct', 1], ['t', -1]]) {
  const add = (n, cls, x, y, z, soundName) => ENTS.push({ name: 'tw_mine_' + n, cls, origin: [sx * x, y, z], angles: [0, 0, 0], soundName });
  for (const [n, x, y, z] of [['blast', 1200, -1296, -340], ['smoke', 1200, -1296, -386], ['spark', 1248, -1296, -346]]) add(n + '_' + tg, 'info_particle_system', x, y, z);
  [[1280, -1500], [1184, -1130], [1080, -1600], [1440, -1600], [1000, -1064], [1340, -1064], [930, -1500], [1472, -1250]].forEach(([x, y], i) => add('dust_' + tg + '_' + (i + 1), 'info_particle_system', x, y, -384));
  for (const [n, x, y, z] of [['fuselight', 1248, -1296, -336], ['flash', 1200, -1296, -330], ['lamp', 1200, -1296, -286]]) add(n + '_' + tg, 'light_omni2', x, y, z);
  [[1232, -1600], [1456, -1600], [888, -1400], [1150, -1064], [1360, -1064]].forEach(([x, y], i) => add('near_' + tg + '_' + (i + 1), 'light_omni2', x, y, -290));
  add('whole_' + tg, 'prop_dynamic', 1200, -1296, -392); add('wreck_' + tg, 'prop_dynamic', 1070, -1190, -392); add('shake_' + tg, 'env_shake', 1200, -1296, -512); add('rumble_' + tg, 'env_shake', 1200, -1296, -340);
  for (const [n, x, y, z, snd] of [['fuse_' + tg, 1248, -1296, -346, 'tw.mine_fuse'], ['snd_' + tg, 1200, -1296, -340, 'tw.mine_blast'], ['ring_' + tg, 1200, -1296, -512, 'tw.mine_ring'],
    ['shout_' + tg + '_ct', 1280, -1440, -330, 'tw.mine_out_ct'], ['shout_' + tg + '_t', 1280, -1440, -330, 'tw.mine_out_t']]) add(n, 'point_soundevent', x, y, z, snd);
}
if (opt.fog === 'none') for (let i = ENTS.length - 1; i >= 0; i--) if (ENTS[i].name === 'tw_mist') ENTS.splice(i, 1);
const xml = fs.readFileSync(opt.layout || path.join(root, 'out/addon/panorama/layout/custom_game/mg_trenchwarfare.xml'), 'utf8');      // layout=<file>: another build of the layout
const css = fs.readFileSync(path.join(root, 'out/addon/panorama/styles/custom_game/mg_trenchwarfare.css'), 'utf8');
const RADAR = JSON.parse(fs.readFileSync(path.join(root, 'out/radar_region.json'), 'utf8'));
const ids = new Set([...xml.matchAll(/\bid="([^"]+)"/g)].map((x) => x[1]));
const cssHas = new Map();
const hasClass = (c) => { if (!cssHas.has(c)) cssHas.set(c, new RegExp('\\.' + c + '(?![\\w-])').test(css)); return cssHas.get(c); };
let soundEvents;           // the names in the staged sound event file (tools/sounds.py)
const SOUND_EVENTS = () => soundEvents || (soundEvents = new Set([...fs.readFileSync(path.join(root, 'out/addon/soundevents/soundevents_addon.vsndevts'), 'utf8').matchAll(/^\t"?([\w.]+)"? =/gm)].map((x) => x[1])));
const INPUTS = { point_soundevent: ['StartSound', 'StopSound', 'SetSourceEntity', 'SetSoundEventName'], info_particle_system: ['Start', 'Stop'], env_shake: ['StartShake'],
                 prop_dynamic: ['SetAnimation', 'Enable', 'Disable', 'EnableCollision', 'DisableCollision'], light_omni2: ['Enable', 'Disable', 'SetBrightnessScale'],
                 env_gradient_fog: ['SetFogColor', 'SetFogMaxOpacity', 'SetFogStartDistance', 'SetFogEndDistance', 'SetFogStartHeight', 'SetFogEndHeight', 'SetFogVerticalExponent'],
                 env_cubemap_fog: ['Enable', 'Disable'] };
const fin = (v) => v && Number.isFinite(v.x) && Number.isFinite(v.y) && Number.isFinite(v.z);
class Ent {
  constructor(name, cls, pos, ang) { this.name = name || ''; this.cls = cls; this.pos = { ...pos }; this.ang = ang ? { ...ang } : { pitch: 0, yaw: 0, roll: 0 }; this.valid = true; this.scale = 1; }
  IsValid() { return this.valid; } GetAbsOrigin() { return { ...this.pos }; } GetAbsVelocity() { return { ...(this.vel || { x: 0, y: 0, z: 0 }) }; } GetAbsAngles() { return { ...this.ang }; }
  GetClassName() { return this.cls; } GetEntityName() { return this.name; } GetTeamNumber() { return 0; }
  GetModelName() { return this.model || ''; }
  SetModel(m) { if (!/^tw_prop_(t|ct)_/.test(this.name)) fail('SetModel on ' + this.name); if (!propModels.has(m)) fail('SetModel to a model this map does not show: ' + m); this.model = m; stats.propModels = (stats.propModels || 0) + 1; }
  Remove() { this.valid = false; this.removed = true; stats.removed = (stats.removed || 0) + 1; }
  SetModelScale(v) { if (!Number.isFinite(v) || v <= 0) throw new Error('bad scale ' + v); this.scale = v; } GetModelScale() { return this.scale; }
  Teleport(o) { place(this, o); stats.teleports++; }
  Move(o) { place(this, o); stats.moves++; }
  SetParent(p) { this.parent = p; } GetParent() { return this.parent; }
  FireInput(o) { if (!o || !o.input) throw new Error('FireInput needs { input }'); entInput(this, o.input, o.value); }
}
function place(e, o) {
  if (!o || typeof o !== 'object') throw new Error('Teleport/Move needs an object');
  if (o.position) { if (!fin(o.position)) throw new Error('non-finite position ' + JSON.stringify(o.position)); e.pos = { ...o.position }; }
  if (o.angles) { for (const k of ['pitch', 'yaw', 'roll']) if (!Number.isFinite(o.angles[k])) throw new Error('non-finite angles'); e.ang = { ...o.angles }; }
  if (o.velocity && !fin(o.velocity)) throw new Error('non-finite velocity');
}
function entInput(e, input, value) {
  stats.fires[input] = (stats.fires[input] || 0) + 1;
  const ok = INPUTS[e.cls];
  if (ok && !ok.includes(input)) fail('input ' + input + ' fired at ' + e.cls + ' ' + e.name);
  if (input === 'StopSound') e.playing = false; if (input === 'StartSound') e.playing = true;
  if (e.cls === 'point_soundevent' && stats.sndLog) stats.sndLog.push({ t: time, n: e.name, i: input, v: input === 'StartSound' ? e.event : value, p: { ...e.pos } });
  if (input === 'SetSoundEventName') { e.event = value; if (!SOUND_EVENTS().has(value)) fail('SetSoundEventName ' + value + ': no such event in the staged file'); }
  if (input === 'Start') e.running = true; if (input === 'Stop') e.running = false;
  if (input === 'Enable') e.lit = true; if (input === 'Disable') e.lit = false;
  if (e.cls === 'env_gradient_fog') {      // 74_weather: colour "r g b" 0-255, opacity 0-1, distances start < end
    e.fog = e.fog || {};
    if (input === 'SetFogColor') { const c = String(value).trim().split(/\s+/).map(Number); if (c.length !== 3 || c.some((x) => !(x >= 0 && x <= 255) || x !== Math.round(x))) fail('SetFogColor ' + value); e.fog.c = c; }
    if (input === 'SetFogMaxOpacity') { const v = +value; if (!(v >= 0 && v <= 1)) fail('SetFogMaxOpacity ' + value); e.fog.max = v; }
    if (input === 'SetFogStartDistance') { const v = +value; if (!(v >= 0)) fail('SetFogStartDistance ' + value); e.fog.start = v; }
    if (input === 'SetFogEndDistance') { const v = +value; if (!(v > 0)) fail('SetFogEndDistance ' + value); e.fog.end = v; }
    if (input === 'SetFogStartHeight') { const v = +value; if (!Number.isFinite(v)) fail('SetFogStartHeight ' + value); e.fog.z0 = v; }
    if (input === 'SetFogEndHeight') { const v = +value; if (!Number.isFinite(v)) fail('SetFogEndHeight ' + value); e.fog.z1 = v; }
    if (input === 'SetFogVerticalExponent') { const v = +value; if (!(v > 0)) fail('SetFogVerticalExponent ' + value); e.fog.ve = v; }
    if (e.fog.start !== undefined && e.fog.end !== undefined && !(e.fog.start < e.fog.end)) fail('fog start ' + e.fog.start + ' >= end ' + e.fog.end);
  }
  if (input === 'SetBrightnessScale') { const v = +value; if (!(v >= 0 && v <= 1.5)) fail('SetBrightnessScale ' + value + ' at ' + e.name); e.bright = v; }
}
let byName = new Map(), skyHaze = [], spawnEnts = {};      // spawnEnts: the spawn points have no name, found by class
function buildWorld() {           // map entities are re-created every round
  byName = new Map(); planeList = null; spawnEnts = {};
  skyHaze = [new Ent('', 'env_cubemap_fog', { x: 128, y: 0, z: 2000 })];      // no name in the map: found by class (74_weather)
  for (const d of ENTS) if (d.name) {
    const e = new Ent(d.name, d.cls, { x: d.origin[0], y: d.origin[1], z: d.origin[2] }, { pitch: d.angles[0], yaw: d.angles[1], roll: d.angles[2] });
    e.model = d.model;
    if (!byName.has(d.name)) byName.set(d.name, []);
    byName.get(d.name).push(e);
  }
  if (opt.hudkeep && hudList.length) { for (const h of hudList) byName.set(h.name, [h]); return; }
  for (const h of hudList) h.valid = false;      // the old layouts die with the round: a text written to one of them must not count
  hudState.clear();
  hudList = [];
  for (let k = 0; k < Math.max(1, +(opt.hudcopies ?? 32)); k++) {      // the map's layout copies (chain stage 8h_hud); hudcopies=1: a map without them
    const n = k ? 'tw_hud' + (k + 1) : 'tw_hud', h = new Hud(n, 'custom_hud_layout', { x: 0, y: 0, z: 0 });
    byName.set(n, [h]); hudList.push(h);
  }
}
const one = (n) => (byName.get(n) || []).find((e) => e.valid);
let planeList = null;
const allPlanes = () => (planeList || (planeList = [...byName.entries()].filter(([n]) => /^tw_plane_(t|ct)_\d+$/.test(n)).map(([, a]) => a[0]))).filter((e) => e && e.valid);

// ground: z 0, except the trench floors, pits and stations (from their named points), on a 64-u grid
const G = new Map(), GC = 64;
for (const d of ENTS) if (/^(trench_|heal_|mortarpit_|mortarcrew_)/.test(d.name || '')) {
  const [x, y, z] = d.origin;
  for (let i = -2; i <= 2; i++) for (let j = -2; j <= 2; j++) { const k = (Math.floor(x / GC) + i) + ',' + (Math.floor(y / GC) + j); G.set(k, Math.min(G.get(k) ?? 0, z - 4)); }
}
const groundAt = (x, y) => G.get(Math.floor(x / GC) + ',' + Math.floor(y / GC)) ?? 0;

// ------------------------------------------------------------------ HUD
const hudState = new Map();     // slot -> Map(key -> value)
const dropNext = new Map();     // 'slot|panel.cls' -> hides to lose (scenario hudstuck)
class Hud extends Ent {
  constructor(...a) { super(...a); this.pk = { ids: new Set(), names: new Set(), table: 0, on: new Map(), text: new Map() }; }
  lost(slot) { const c = ctls[slot]; if (opt.hudwipe && c && !c.bot && !c.ready) { stats.hudLost++; return true; } return false; }   // a client still loading
  SetHasClassForPlayer(slot, panel, cls, on) {
    stats.hud++; hudTick++;
    if (!ids.has(panel)) fail('unknown HUD panel ' + panel); if (!hasClass(cls)) fail('no css for class ' + cls);
    if (ctls[slot] && ctls[slot].bot) stats.hudBots++;
    packTable(this.pk, panel, cls);
    if (this.lost(slot)) return;
    const dk = slot + '|' + panel + '.' + cls;                    // hudstuck: a hide the client never got
    if (!on && dropNext.get(dk) > 0) { dropNext.set(dk, dropNext.get(dk) - 1); stats.hudDropped = (stats.hudDropped || 0) + 1; return; }
    let s = hudState.get(slot); if (!s) hudState.set(slot, s = new Map()); s.set(panel + '.' + cls, !!on);
    let o = this.pk.on.get(slot); if (!o) this.pk.on.set(slot, o = new Set());
    if (on) o.add(panel + '.' + cls); else o.delete(panel + '.' + cls);
  }
  SetDialogVariableStringForPlayer(slot, panel, n, v) {
    stats.vars++; hudTick++;
    if (!ids.has(panel)) fail('unknown HUD panel ' + panel); if (typeof v !== 'string') fail('non-string dialog var ' + panel);
    if (ctls[slot] && ctls[slot].bot) stats.hudBots++;
    packTable(this.pk, panel, '');
    if (this.lost(slot)) return;
    let t = this.pk.text.get(slot); if (!t) this.pk.text.set(slot, t = new Map());
    if (v) t.set(panel, v); else t.delete(panel);
  }
  ResetForPlayer(slot) { hudState.delete(slot); this.pk.on.delete(slot); this.pk.text.delete(slot); }
}
// packed-size estimate of each layout copy (docs/reference/cs2-gotchas.md: CS2 packs a custom_hud_layout into ~16 KB; the live JB box
// crashed in PackEntity on Space Racer / IRONFRAME): its panel-id and class-name tables (every one ever named: length + 2), 4 bytes a
// switched-on (player, panel, class), each player's dialog texts (length + 4). The script keeps its own under CONFIG.HUD_PACK_BUDGET.
let hudList = [];
const pack = { max: 0, at: 0, on: 0, text: 0, table: 0, humans: 0, copy: '', busiest: 0, by: {}, multi: 0 };
function packTable(pk, panel, cls) {
  if (!pk.ids.has(panel)) { pk.ids.add(panel); pk.table += panel.length + 2; }
  if (cls && !pk.names.has(cls)) { pk.names.add(cls); pk.table += cls.length + 2; }
}
function packSample(t) {
  const where = new Map();
  for (const h of hudList) {
    const pk = h.pk; let on = 0, text = 0, busiest = 0; const users = new Set();
    for (const [slot, o] of pk.on) { if (o.size) users.add(slot); on += o.size; }
    for (const [slot, tx] of pk.text) { if (tx.size) users.add(slot); for (const v of tx.values()) text += v.length + 4; }
    for (const slot of users) {
      let b = (pk.on.get(slot) || new Set()).size * 4; const tx = pk.text.get(slot); if (tx) for (const v of tx.values()) b += v.length + 4; busiest = Math.max(busiest, b);
      if (where.has(slot) && where.get(slot) !== h.name) { pack.multi++; if (pack.multi === 1) fail('HUD: slot ' + slot + ' has classes or texts on two layout copies (' + where.get(slot) + ', ' + h.name + ')'); }
      where.set(slot, h.name);
    }
    const bytes = pk.table + on * 4 + text;
    if (bytes > pack.max) {
      const by = {};
      for (const tx of pk.text.values()) for (const [k, v] of tx) by[k] = (by[k] || 0) + v.length + 4;
      for (const o of pk.on.values()) for (const k of o) { const id = k.slice(0, k.indexOf('.')); by['(classes) ' + id] = (by['(classes) ' + id] || 0) + 4; }
      Object.assign(pack, { max: bytes, at: t, on, text, table: pk.table, ids: pk.ids.size, names: pk.names.size, humans: users.size, copy: h.name, busiest, by });
    }
  }
}
// what the script believes each human's screen shows (its cache) against what the client got: a class the cache has on or off that the
// client has the other way is a screen the script will never fix (classes sent while the client was loading are lost: hudwipe=1)
function screenCheck() {
  const D = dbg();
  for (const c of everyone()) {
    if (c.bot || !c.ready) continue;
    const pr = D.players.get(c.slot); if (!pr || !pr.hud) continue;
    const st = hudState.get(c.slot);
    stats.screenChecks++;
    for (const [id, r] of pr.hud) {
      for (const cls in r.c) if (!!(st && st.get(id + '.' + cls)) !== !!r.c[cls]) { stats.screenBad++; break; }
      for (const g in r.s) if (r.s[g] && !(st && st.get(id + '.' + r.s[g]))) { stats.screenBad++; break; }
    }
  }
}
let hudTick = 0;

// ------------------------------------------------------------------ players
const lobbyT = ENTS.filter((e) => e.cls === 'info_player_terrorist'), lobbyCT = ENTS.filter((e) => e.cls === 'info_player_counterterrorist');
const STOCK = 'characters/models/stock_agent.vmdl';
const PISTOL_CLS = new Set(['weapon_glock', 'weapon_hkp2000', 'weapon_p250', 'weapon_usp_silencer']);
const MAGS = { weapon_awp: [5, 6], weapon_ssg08: [10, 5], weapon_glock: [8, 4], weapon_hkp2000: [7, 4], weapon_scar20: [20, 4], weapon_g3sg1: [20, 4] };   // the addon's scripts/weapons.vdata: magazine, spare ones
class Weapon {
  constructor(n, owner) { this.n = n; this.owner = owner; [this.clip, this.res] = MAGS[n] || [10, 90]; this.valid = true; }
  GetClassName() { return this.n; } GetClipAmmo() { return this.clip; } SetClipAmmo(v) { if (!Number.isInteger(v)) fail('SetClipAmmo non-integer'); this.clip = v; }
  GetReserveAmmo() { return this.res; } SetReserveAmmo(v) { this.res = v; } IsValid() { return this.valid; } GetOwner() { return this.owner; }
  GetData() { return { GetDamage: () => 88 }; }
  get slot() { return this.n.startsWith('weapon_knife') ? GS.KNIFE : PISTOL_CLS.has(this.n) ? GS.PISTOL : /grenade|molotov|flashbang|decoy/.test(this.n) ? GS.GRENADES : GS.RIFLE; }
}
class Cam extends Ent {
  constructor(p) { super('', 'camera', { x: 0, y: 0, z: 0 }); this.p = p; this.mode = CAM.DISABLED; }
  GetPlayer() { return this.p; } SetMode(m) { this.mode = m; stats.cam = (stats.cam || 0) + 1; } GetMode() { return this.mode; }
  SetFollowConfig(c) { if (!c || !c.followEntity) throw new Error('SetFollowConfig without followEntity'); if (!c.followEntity.valid) fail('camera follows a removed entity'); }
}
class Pawn extends Ent {
  // CS2 moves a teleported player at the end of the tick: whoever asks for his place before that gets the old one (bots deployed in one tick
  // stood inside each other, seen in game 23 Dec 2026)
  Teleport(o) { if (o && o.position && this.oldT !== tick) { this.oldT = tick; this.oldPos = { ...this.pos }; } if (o && o.position) { this.landed = time; this.landedAt = { ...o.position }; } if (o && o.velocity) this.shove = { v: { ...o.velocity }, t: tick }; super.Teleport(o); }
  GetAbsOrigin() { return { ...(this.oldT === tick ? this.oldPos : this.pos) }; }
  constructor(ctl) { super('', 'player', { x: 0, y: -3000, z: -2892 }); this.ctl = ctl; this.hp = 0; this.armor = 0; this.helmet = false; this.weapons = []; this.keys = 0; this.prev = 0; this.mt = MT.WALK; this.model = STOCK; this.eye = { pitch: 0, yaw: 0, roll: 0 }; }
  IsValid() { return this.valid && this.ctl.connected; }
  GetPlayerController() { return this.ctl.connected ? this.ctl : undefined; } GetTeamNumber() { return this.ctl.team; } IsAlive() { return this.hp > 0; }
  GetHealth() { return this.hp; } SetHealth(v) { if (!Number.isInteger(v)) fail('SetHealth non-integer ' + v); this.hp = v; }
  GetArmor() { return this.armor; } SetArmor(v) { if (!Number.isInteger(v)) fail('SetArmor non-integer ' + v); this.armor = v; } HasHelmet() { return this.helmet; } SetHasHelmet(v) { this.helmet = !!v; }
  IsInputPressed(b) { return (this.keys & b) !== 0; } WasInputJustPressed(b) { return (this.keys & ~this.prev & b) !== 0; }
  SetEyeAngles(a) { for (const k of ['pitch', 'yaw', 'roll']) if (!Number.isFinite(a[k])) throw new Error('bad eye angles'); this.eye = { ...a }; } GetEyeAngles() { return { ...this.eye }; }
  SetMoveType(m) { this.mt = m; } GetMoveType() { return this.mt; }
  GetModelName() { return this.model; }
  SetModel(mdl) {
    if (!mapModels.has(mdl) && !(plugin && plugin.precached.has(mdl))) fail('SetModel to a model nobody loaded: ' + mdl);
    if (this.hp <= 0) fail('SetModel on a dead pawn (slot ' + this.ctl.slot + ')');
    if (time - this.spawnedAt < 0.2 - 1e-6) fail('SetModel ' + (time - this.spawnedAt).toFixed(3) + ' s after the spawn (slot ' + this.ctl.slot + ')');
    if (this.scale !== 1) fail('SetModel on a shrunk pawn (slot ' + this.ctl.slot + ')');
    if (this.issued) fail('SetModel after the kit was issued (weapons out: the giant first-person weapon path), slot ' + this.ctl.slot);
    this.model = mdl; stats.setModel++;
  }
  GetCustomCamera() { return this.cam || (this.cam = new Cam(this)); }
  DestroyWeapons() { for (const w of this.weapons) w.valid = false; this.weapons = []; this.active = undefined; this.issued = false; }
  DestroyWeapon(w) { if (!w || !w.valid) throw new Error('Invalid entity (DestroyWeapon)'); w.valid = false; this.weapons = this.weapons.filter((x) => x !== w); if (this.active === w) this.active = this.weapons[0]; }
  GiveNamedItem(n, deploy) { if (this.weapons.find((w) => w.n === n)) fail('duplicate weapon ' + n); const w = new Weapon(n, this); this.weapons.push(w); if (deploy || !this.active) this.active = w; this.issued = true; }
  FindWeapon(n) { return this.weapons.find((w) => w.n === n); } FindWeaponBySlot(s) { return this.weapons.find((w) => w.slot === s); }
  GetActiveWeapon() { return this.active; } SwitchToWeapon(w) { if (this.weapons.includes(w)) this.active = w; }
  TakeDamage(d) { return hurt(this, d); }
}
let sidNext = 1;                            // who he is, for the plugin (a new man in the same slot is somebody else)
class Ctl {
  constructor(slot, team, bot) { this.sid = 'id' + sidNext++; this.slot = slot; this.team = team; this.bot = bot; this.connected = true; this.pawn = new Pawn(this); this.respawnAt = time + 0.1; this.since = time; this.ready = false; this.readyAt = time + (opt.hudwipe ? 2.5 : 0.3); }
  IsValid() { return this.connected; } GetPlayerSlot() { return this.slot; } GetPlayerPawn() { return this.connected && this.pawn.hp > 0 || this.connected ? this.pawn : undefined; }
  IsBot() { return this.bot; } GetPlayerName() { return (this.bot ? 'bot' : 'p') + this.slot; } GetTeamNumber() { return this.team; } IsConnected() { return this.connected; }
  GetClassName() { return 'cs_player_controller'; } GetEntityName() { return ''; }
}
const ctls = new Array(64).fill(undefined);
const linger = new Array(64).fill(undefined);   // disconnected controllers CS2 may keep in their slots (IsConnected false)
const everyone = () => ctls.filter((c) => c && c.connected);
function spawn(c) {
  if (!c.connected || (c.team !== 2 && c.team !== 3)) return;
  const sp = c.team === 2 ? lobbyT : lobbyCT, e = sp[c.slot % sp.length];
  const p = c.pawn;
  p.pos = { x: e.origin[0], y: e.origin[1], z: e.origin[2] }; p.hp = 100; p.armor = 0; p.helmet = false; p.mt = MT.WALK; p.model = STOCK;
  p.weapons = []; p.active = undefined; p.GiveNamedItem(c.team === 3 ? 'weapon_knife' : 'weapon_knife_t'); p.GiveNamedItem(c.team === 3 ? 'weapon_hkp2000' : 'weapon_glock');
  p.issued = false;               // the spawn loadout is the engine's; the script's kit sets issued
  p.keys = p.prev = 0; p.dmgBy = new Map(); p.spawnedAt = time;
  // the engine does NOT reset model scale or the custom camera here (worst case): the script has to
  c.respawnAt = Infinity;
  hooks.reset && hooks.reset({ player: p });
}
let curSrc = '';
function hurt(v, d) {
  if (!d || !(d.damage > 0) || !Number.isFinite(d.damage)) { fail('TakeDamage needs a finite damage > 0: ' + JSON.stringify(d && d.damage)); return 0; }
  if (v.hp <= 0 || v.ctl.god) return 0;          // god: a set piece's test subject the rate model must not kill mid-test
  if (!d.attacker && ((d.damageTypes || 0) & DT.BLAST)) stats.noCreditBlast[v.ctl.team] = (stats.noCreditBlast[v.ctl.team] || 0) + 1;   // a barrage (nobody credited)
  let dmg = d.damage, flags = d.damageFlags || 0, types = d.damageTypes || 0;
  if (types & DT.POISON) v.poison = (v.poison || 0) + dmg;   // gas (79_gas): the gas scenario reads what gas alone did
  else if (v.ctl.gasOnly) return 0;                          // its test subjects: only the gas may hurt them
  if (hooks.mod) {
    const r = hooks.mod({ player: v, damage: dmg, damageTypes: types, damageFlags: flags, hitGroup: 0, attacker: d.attacker, inflictor: d.inflictor, weapon: d.weapon });
    if (r && r.abort) { stats.blocked = (stats.blocked || 0) + 1; return 0; }
    if (r && Number.isFinite(r.damage)) dmg = r.damage; if (r && r.damageFlags !== undefined) flags = r.damageFlags;
  }
  let hpLoss = dmg;
  if (!(flags & DF.IGNORE_ARMOR) && v.armor > 0 && (types & (DT.BLAST | DT.BULLET))) { hpLoss = dmg * 0.5; v.armor = Math.max(0, Math.round(v.armor - dmg * 0.25)); }
  hpLoss = Math.max(1, Math.round(hpLoss));
  stats.dmg++;
  const a = byWhom(d.attacker);
  if (a && a !== v && (d.damageTypes & DT.BLAST) && d.damageFlags && Number.isInteger(d.damage) && hpLoss < v.hp) v.share = { by: a.ctl, gen: a.ctl.gen, t: time, shell: dbg().stats.impacts };   // a mortar loader's share: flagged blast in whole points that leaves him alive (the gunner's part is flagged too, but not whole)
  v.lastHp = v.hp;
  if (a && a !== v) v.dmgBy.set(a.ctl, (v.dmgBy.get(a.ctl) || 0) + Math.min(hpLoss, v.hp));
  v.hp -= hpLoss;
  if (v.hp <= 0) { v.hp = 0; die(v, d.attacker, d.inflictor, d.weapon); }
  return hpLoss;
}
// who a hit counts for: the pawn, or the pawn of the controller named. A dead body as attacker is a fault of the script: CS2 may credit nobody for it (rifle: the rate model's own shots)
const byWhom = (e) => { if (!e) return undefined; if (e.ctl) { if (e.hp <= 0 && curSrc !== 'rifle') fail('a dead body is named as the attacker: slot ' + e.ctl.slot); return e; }
  const p = typeof e.GetPlayerPawn === 'function' ? e.GetPlayerPawn() : undefined; if (p && p.hp <= 0) stats.deadCredit = (stats.deadCredit || 0) + 1; return p; };
function die(pawn, attacker, inflictor, weapon) {
  stats.kills++;
  const c = pawn.ctl, a = attacker && attacker.ctl ? attacker : byWhom(attacker);
  pawn.killedBy = a ? a.ctl : undefined;
  stats.deaths[c.team] = (stats.deaths[c.team] || 0) + 1;
  if (a && a !== pawn) {
    if (a.ctl.team === c.team) { stats.teamKills++; fail('team kill credited: slot ' + a.ctl.slot + ' killed team-mate ' + c.slot + ' (' + (curSrc || 'script') + ')'); }
    else stats.killsTeam[a.ctl.team]++;
    if (!a.ctl.connected) fail('kill credited to a disconnected player');
    for (const [ac, dmg] of pawn.dmgBy) if (ac !== a.ctl && ac.team !== c.team && dmg >= 41) { stats.assists++; const pr = dbg().players.get(ac.slot); if (pr && pr.role === 'mortar') stats.mortarAssists++; }
  }
  if (curSrc) stats.killsBy[curSrc] = (stats.killsBy[curSrc] || 0) + 1;
  if (a && a !== pawn && a.ctl.team !== c.team) { const tb = (stats.killsTeamBy[a.ctl.team] = stats.killsTeamBy[a.ctl.team] || {}); if (curSrc) tb[curSrc] = (tb[curSrc] || 0) + 1; }
  expectKill(c, a, () => { if (hooks.kill) hooks.kill({ player: pawn, attacker, inflictor, weapon }); }, weapon);
  c.respawnAt = time + 2;          // mp_respawn_on_death
}

// every kill of the run against what the script tells the plugin about it, line by line (docs/SERVER_SHOP.md "Events"): the rules are
// written out here again, not read from the script
function expectKill(v, a, tell, weapon) {
  const D = dbg(), vp = D.players.get(v.slot), A = a && a.ctl, ap = A && D.players.get(A.slot), want = [];
  // a script's kill below ground is the charge's (no shell or gas reaches there): laid on foot, whatever he is by now
  const as = ap && (!weapon && curSrc !== 'rifle' && D.inMine(v.pawn.pos) ? 'infantry' : ap.role);
  const told = plugin && D.srv.cred && !D.front.over && !warm && a && a !== v.pawn && A.team !== v.team;
  if (told && !A.bot) {
    want.push(A.slot + (v.bot ? ' killbot' : ' kill')); if (ap && as === 'mortar') want.push(A.slot + ' mortar');
    if (vp && vp.role === 'air' && vp.sortie) want.push(A.slot + ' aircraft'); else if (vp && vp.raiding) want.push(A.slot + ' defend');
  }
  const s = vp && vp.spot && vp.spot[A && A.team], sp = s && D.players.get(s.by);
  if (told && ap && as === 'mortar' && s && time < s.until && sp && sp.gen === s.gen && sp.team === A.team && !sp.bot) want.push(s.by + ' spotter');
  const L = v.pawn.share, lp = L && L.t === time && L.shell === D.stats.impacts && D.players.get(L.by.slot);                     // the shell's loader hurt him first, in the same blast
  if (told && lp && L.by !== A && !L.by.bot && L.by.team === A.team && curSrc !== 'rifle') want.push(L.by.slot + ' assist');
  // a victim with 1 health left has no room for the loader's non-lethal share: he loaded the shell that killed him all the same
  const ld = vp && vp.loadedBy, lq = ld && ld.t === time && D.players.get(ld.by);
  if (told && !(lp && L.by !== A) && lq && lq.gen === ld.gen && !lq.bot && lq.team === A.team && ld.firer === A.slot && v.pawn.lastHp <= 1) want.push(ld.by + ' assist');
  const q = () => D.srv.queue.map((l) => l.split(' ').slice(2)).filter((w) => w[1] === 'ev'), n = plugin ? plugin.said.length : 0, q0 = plugin ? q().length : 0;
  tell();
  if (!plugin) return;
  const evs = [...plugin.said.slice(n).map((l) => l.w), ...q().slice(q0)].filter((w) => w[1] === 'ev');
  // the kill line says with what: the engine's weapon, else one of the script's own words
  if (!q0) for (const w of evs) if (w[2].startsWith('kill')) { stats.hows[w[4] + ' ' + w[5]] = (stats.hows[w[4] + ' ' + w[5]] || 0) + 1; const W = weapon ? weapon.n : '', own = /grenade|molotov/.test(W) ? 'grenade' : /knife/.test(W) ? 'knife' : W ? 'small' : '';
    if (own ? w[4] !== own : !['small', 'artillery', 'gas', 'airgun', 'airbomb', 'crash', 'other', 'grenade'].includes(w[4])) fail('a kill with ' + (W || 'no weapon') + ' was reported as ' + w.slice(2).join(' ')); }
  const got = evs.map((w) => w[0] + ' ' + w[2]).sort().join(', ');
  if (!q0 && got !== want.sort().join(', ')) fail('a kill was reported as "' + got + '", want "' + want.join(', ') + '"');
  stats.killsChecked = (stats.killsChecked || 0) + (told ? 1 : 0);
}

// ------------------------------------------------------------------ the server plugin (test/mock_plugin.mjs), or null: nobody answers
let plugin = null, warm = false, nofight = false;   // nofight: the rate model rests (scenario farm)
const mailEnts = new Set();
function inputOf(name, data) { const f = hooks.inputs && hooks.inputs[name]; if (!f) { fail('the script has no input ' + name); return; } f(data); }
function pluginEnv() {
  return { now: () => time, ctl: (s) => (ctls[s] && ctls[s].connected ? ctls[s] : undefined), input: inputOf,
           makeEnt: (name, hidden) => { const e = new Ent(name, 'info_target', { x: 0, y: 0, z: 0 }); if (!hidden) mailEnts.add(e); return e; } };
}
// another plugin takes over (scenario server): the last one's mailboxes go with it
function newPlugin(opts) { for (const e of mailEnts) e.valid = false; plugin = new MockPlugin(pluginEnv(), opts); plugin.sendOn(); }
// a line for the plugin: who and what, nothing else (no amount, no player text), short, and at most LINES_PER_TICK of them a tick of the script
let echoTick = -1, echoN = 0;
function echoLine(c) {
  if (!/^echo tw_evt (-1|\d+) [a-z]+( [A-Za-z0-9_.\/-]{1,160})*$/.test(c) || c.length > 400) fail('a bad line to the plugin: ' + c);
  const w = c.split(' '); if (w[3] === 'ev' && !/^[a-z]+$/.test(w.slice(4).join(' ')) && !/^kill(bot)? 1 [a-z]+ (infantry|mortar|air)$/.test(w.slice(4).join(' '))) fail('an event that says more than what happened: ' + c);
  const tk = globalThis.__twDebug && dbg().srv ? dbg().srv.tick : 0; if (tk !== echoTick) { echoTick = tk; echoN = 0; } if (++echoN > 12) fail('more than 12 lines to the plugin in one tick');
  stats.echo.push(c); if (stats.echo.length > 2000) stats.echo.splice(0, 1000);
  if (plugin) plugin.line(c);
}

// ------------------------------------------------------------------ the API (current names only)
const hooks = {};
const strict = (name, obj) => new Proxy(obj, { get(t, k) { if (k in t || typeof k === 'symbol') return t[k]; throw new Error(name + '.' + String(k) + ' is not in the current API (deprecated or misspelt)'); } });
// an axis-aligned box over the height grid: a side step stops where the ground is over its feet, a drop lands on the highest ground under it.
// Started in the ground (a post the grid does not know as a trench): nothing is known there, so nothing stops it
function traceBox(o) {
  stats.traces++;
  for (const v of [o.start, o.end, o.mins, o.maxs]) if (!fin(v)) throw new Error('bad box trace ' + JSON.stringify(o));
  const hi = (x, y) => Math.max(...[o.mins.x, o.maxs.x].flatMap((a) => [o.mins.y, o.maxs.y].map((b) => groundAt(x + a, y + b)))), lerp = (f) => ({ x: o.start.x + (o.end.x - o.start.x) * f, y: o.start.y + (o.end.y - o.start.y) * f, z: o.start.z + (o.end.z - o.start.z) * f });
  const feet = { x: o.start.x, y: o.start.y, z: o.start.z + o.mins.z }; if (SOLIDS.some((b) => inBox(feet, b, 72))) return { fraction: 0, end: { ...o.start }, didHit: true, startedInSolid: true, normal: { x: 0, y: 0, z: 1 } };
  let f = 1; const g0 = hi(o.start.x, o.start.y), foot = o.start.z + o.mins.z;
  if (foot >= g0 - 1e-6) {
    if (Math.abs(o.end.x - o.start.x) + Math.abs(o.end.y - o.start.y) < 1e-3) { if (o.end.z + o.mins.z < g0) f = (foot - g0) / (o.start.z - o.end.z); }
    else for (let i = 1; i <= 24; i++) { const q = lerp(i / 24); if (hi(q.x, q.y) > q.z + o.mins.z) { f = (i - 1) / 24; break; } }
  } else if (o.end.z < o.start.z) f = 0.5;
  return { fraction: f, end: lerp(f), didHit: f < 1, startedInSolid: false, normal: { x: 0, y: 0, z: 1 } };
}
// what the height grid does not know (positions of 23 Dec 2026): the player clip stairs in front of both fire steps, which only TracePlayer sees, and solid props at posts
const CLIPS = [[-1616, -66], [-1612, -58], [-1606, -50], [-1598, -42], [-1594, -38], [-1602, -46], [1608, -72], [1604, -64], [1598, -56], [1590, -48], [1586, -44]].map(([x, z]) => [x, -2954, z, x + 8, 2806, z + 8]);
const SOLIDS = [[100.8, -1366.1, -266, 117.5, -1329, -244]];                                       // tl_wirereel in the mine
const inBox = (p, b, h) => p.x + 16 > b[0] && p.x - 16 < b[3] && p.y + 16 > b[1] && p.y - 16 < b[4] && p.z + h > b[2] && p.z < b[5];
const stuckIn = (p) => [...CLIPS, ...SOLIDS].find((b) => inBox(p, b, 72));
function tracePlayer(o) {
  stats.traces++;
  if (!fin(o.start) || !(o.player instanceof Pawn)) throw new Error('bad player trace');
  if (o.end) throw new Error('the stand-in TracePlayer only tests a place');
  const hit = stuckIn(o.start) || everyone().some((c) => alive(c) && c.pawn !== o.player && Math.abs(c.pawn.GetAbsOrigin().x - o.start.x) < 32 && Math.abs(c.pawn.GetAbsOrigin().y - o.start.y) < 32 && Math.abs(c.pawn.GetAbsOrigin().z - o.start.z) < 72);
  return { fraction: hit ? 0 : 1, end: { ...o.start }, didHit: !!hit, startedInSolid: !!hit, normal: { x: 0, y: 0, z: 1 } };
}
// the mines round the charge rooms: {1: British half, -1: German half}, both in the British half's numbers: rooms [x0, y0, x1, y1, roof (z)] and what stands in them {m, p outline, b its box, z, clip}. The
// NEXT build is read from test/charge_solids.json = every hull and wall clip of the builder's trial map (test/charge_solids.py): door posts, clips along the walls, furniture. A map as people play it
// today (mines of 24 Dec) is kept as boxes off its plan, and RAILS = the next one with skink52's pile put back on the rails (TW_MINE_PILE=0)
const ugBody = (m, p, z) => ({ m, p, z, clip: m === 'clip', b: [Math.min(...p.map((q) => q[0])), Math.min(...p.map((q) => q[1])), Math.max(...p.map((q) => q[0])), Math.max(...p.map((q) => q[1]))] });
const ugBox = (m, x0, y0, x1, y1, h) => ugBody(m, [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], [-392, -392 + h]);
const UG_FILE = JSON.parse(fs.readFileSync(path.join(root, 'test/charge_solids.json'), 'utf8'));
const ugWorld = (half) => Object.fromEntries([1, -1].map((s) => [s, half(s)]));
const UG = ugWorld((s) => ({ rooms: UG_FILE.rooms.filter((r) => (r[1] + r[3]) * s > 0).map((r) => s > 0 ? r.slice(1) : [-r[3], r[2], -r[1], r[4], r[5]]),
                             solid: UG_FILE.hulls.filter((h) => h.x === s).map((h) => Object.assign(ugBody(h.m, h.p.map((q) => [q[0] * s, q[1]]), h.z), { user: h.u })) }));
const UG_RAILS = ugWorld((s) => ({ rooms: UG[s].rooms, solid: [...UG[s].solid.filter((h) => !(h.b[0] > 1050 && h.b[2] < 1300 && h.b[3] < -1500 && (h.user || h.m === 'mine_truck_props' || h.m === 'mine_fill_88'))), ugBox('pile on the rails', 1169, -1685, 1248, -1614, 60)] }));
const UG_TODAY = ugWorld((s) => ({ rooms: [[1024, -1424, 1376, -1168, 128], [1232, -1520, 1328, -1424, 104], [1136, -1168, 1232, -1120, 104], [1024, -1680, 1568, -1520, 120], [848, -1680, 1024, -1328, 120], [320, -1488, 848, -1328, 120],
                     [1408, -1520, 1536, -1008, 112], [672, -1120, 1408, -1008, 104], [560, -1232, 672, -1008, 104]].map((r) => [...r.slice(0, 4), r[4] - 392]),
             solid: [[1084, -1296, 1108, -1200, 50], [1300, -1392, 1324, -1296, 50], [1152, -1332, 1248, -1260, 42], [1124, -1680, 1148, -1616, 76], [1360, -1584, 1384, -1520, 76], [936, -1456, 960, -1328, 76], [960, -1536, 1008, -1472, 56],
                     [1408, -1216, 1460, -1152, 56], [1484, -1496, 1536, -1432, 56], [1240, -1053, 1304, -1008, 56], [1000, -1120, 1064, -1075, 56]].map((b) => ugBox('today', ...b)).concat(UG[s].solid.filter((h) => h.clip)) }));      // (the clips along the walls are the same ones: read off the live map on 27 Dec)
let ugNow = UG;                         // what stands there for a trace and for a body
// what a man (32 wide, an upright box that is never turned) at (x, y) of half s is stuck in: a hull's name, 'rock', or null. Touching is not stuck (0.02)
function ugStuck(x, y, s = 1, w = ugNow) { const h = 16, e = 0.02, { rooms, solid } = w[s];
  for (const ex of [-h + e, 0, h - e]) for (const ey of [-h + e, 0, h - e]) if (!rooms.some((b) => x + ex >= b[0] && x + ex <= b[2] && y + ey >= b[1] && y + ey <= b[3])) return 'rock';
  const hit = solid.find(({ b, p }) => { if (x + h - e <= b[0] || x - h + e >= b[2] || y + h - e <= b[1] || y - h + e >= b[3]) return false;
    return p.every((q, i) => { const r = p[(i + 1) % p.length], l = Math.hypot(r[0] - q[0], r[1] - q[1]); if (l < 1e-6) return true; const nx = (r[1] - q[1]) / l, ny = (q[0] - r[0]) / l, o = x * nx + y * ny, half = h * (Math.abs(nx) + Math.abs(ny)) - e, d = p.map((c) => c[0] * nx + c[1] * ny); return Math.max(...d) > o - half && Math.min(...d) < o + half; }); });
  return hit ? hit.m : null; }
// a step of a man who slides along what he runs into (deep level, British half's numbers)
function ugStep(q, dx, dy, s = 1, w = ugNow) { if (!ugStuck(q.x + dx, q.y + dy, s, w)) { q.x += dx; q.y += dy; } else if (!ugStuck(q.x + dx, q.y, s, w)) q.x += dx; else if (!ugStuck(q.x, q.y + dy, s, w)) q.y += dy; }
// air for a trace at a real place: walls and what stands there; a clip stops men, not shots
function ugOpen(x, y, z) { const s = x < 0 ? -1 : 1, a = x * s, { rooms, solid } = ugNow[s]; if (!rooms.some((b) => a >= b[0] && a <= b[2] && y >= b[1] && y <= b[3] && z >= -393 && z <= b[4])) return false;
  return !solid.some(({ clip, b, p, z: v }) => { if (clip || z < v[0] || z > v[1] || a < b[0] || a > b[2] || y < b[1] || y > b[3]) return false; let sg = 0;
    return p.every((q, i) => { const r = p[(i + 1) % p.length], c = (r[0] - q[0]) * (y - q[1]) - (r[1] - q[1]) * (a - q[0]); if (Math.abs(c) < 1e-6) return true; if (!sg) sg = Math.sign(c); return Math.sign(c) === sg; }); }); }
function traceLine(o) {
  stats.traces++;
  for (const v of [o.start, o.end]) if (!fin(v)) throw new Error('bad trace ' + JSON.stringify(o));
  const d = { x: o.end.x - o.start.x, y: o.end.y - o.start.y, z: o.end.z - o.start.z }, L = Math.hypot(d.x, d.y, d.z) || 1e-6;
  const ign = Array.isArray(o.ignoreEntity) ? o.ignoreEntity : o.ignoreEntity ? [o.ignoreEntity] : [];
  if (o.traceHitboxes) for (const e of ign) {          // a pilot's sight and guns: past his aircraft means past its airscrew too, the muzzles stand behind it (23 Dec 2026)
    const k = /^tw_plane_((?:t|ct)_\d+)$/.exec((e && e.name) || ''), q = k && one('tw_prop_' + k[1]);
    if (q && !ign.includes(q)) fail('the guns of ' + e.name + ' can hit its own airscrew'); else if (q) piece('gun or sight trace past the own airscrew');
  }
  let f = 1, hitEntity;
  if (o.start.z > groundAt(o.start.x, o.start.y) - 40) {          // underground rooms (the lobby) see no ground
    if (Math.abs(d.x) + Math.abs(d.y) < 1e-3) { const gz = groundAt(o.start.x, o.start.y); if (d.z < 0 && o.end.z < gz && o.start.z >= gz) f = (o.start.z - gz) / (o.start.z - o.end.z); }
    else {
      const steps = Math.min(240, Math.ceil(L / 48)); let pf = 0;
      for (let i = 1; i <= steps; i++) {
        const cf = i / steps, x = o.start.x + d.x * cf, y = o.start.y + d.y * cf, z = o.start.z + d.z * cf;
        if (z < groundAt(x, y)) { let lo = pf, hi = cf; for (let k = 0; k < 6; k++) { const mid = (lo + hi) / 2; if (o.start.z + d.z * mid < groundAt(o.start.x + d.x * mid, o.start.y + d.y * mid)) hi = mid; else lo = mid; } f = lo; break; }
        pf = cf;
      }
    }
  }
  if (o.start.z < -300 && o.start.z > -430 && ugOpen(o.start.x, o.start.y, o.start.z)) {       // on the deep level of the mines: walls, corners, cover
    const n = Math.ceil(L / 4); for (let i = 1; i <= n; i++) if (!ugOpen(o.start.x + d.x * i / n, o.start.y + d.y * i / n, o.start.z + d.z * i / n)) { f = (i - 1) / n; break; }
  }
  if (f < 1) hitEntity = worldEnt;
  const along = (q, r) => { const w = { x: q.x - o.start.x, y: q.y - o.start.y, z: q.z - o.start.z }, t = (w.x * d.x + w.y * d.y + w.z * d.z) / L;
    if (t <= 0 || t >= f * L) return -1; return Math.hypot(w.x - d.x * t / L, w.y - d.y * t / L, w.z - d.z * t / L) < r ? t / L : -1; };
  for (const e of allPlanes()) { if (ign.includes(e)) continue; const t = along(e.pos, 150); if (t >= 0) { f = t; hitEntity = e; } }
  if (!o.ignorePlayers) for (const c of everyone()) {
    const p = c.pawn; if (p.hp <= 0 || p.scale < 0.5 || ign.includes(p)) continue;
    for (const hz of [12, 36, 60]) { const t = along({ x: p.pos.x, y: p.pos.y, z: p.pos.z + hz }, 18); if (t >= 0) { f = t; hitEntity = p; break; } }   // a standing body: three spheres
  }
  const end = { x: o.start.x + d.x * f, y: o.start.y + d.y * f, z: o.start.z + d.z * f };
  return { didHit: f < 1, fraction: f, end, hitEntity: f < 1 ? hitEntity : undefined, startedInSolid: false, normal: { x: 0, y: 0, z: 1 } };
}
const worldEnt = new Ent('', 'worldent', { x: 0, y: 0, z: 0 });
const Instance = strict('Instance', {
  _think: null, _next: undefined,
  GetGameTime: () => time, SetThink: (f) => { Instance._think = f; }, SetNextThink: (t) => { if (!Number.isFinite(t)) throw new Error('bad think time'); Instance._next = t; },
  OnActivate: (f) => { hooks.activate = f; }, OnRoundStart: (f) => { hooks.round = f; }, OnBeginRoundRestart: (f) => { hooks.begin = f; }, OnPlayerReset: (f) => { hooks.reset = f; }, OnPlayerDisconnect: (f) => { hooks.disc = f; },
  OnPlayerConnect: (f) => { hooks.pconn = f; }, OnPlayerActivate: (f) => { hooks.pact = f; }, OnPlayerTeamChanged: (f) => { hooks.team = f; },
  OnPlayerKill: (f) => { hooks.kill = f; }, OnPlayerChat: (f) => { hooks.chat = f; }, OnBulletImpact: (f) => { hooks.bullet = f; }, OnModifyPlayerDamage: (f) => { hooks.mod = f; },
  OnScriptReload: (c) => { hooks.reloadCfg = c; },
  OnScriptInput: (name, f) => { if (typeof name !== 'string' || typeof f !== 'function') throw new Error('OnScriptInput(name, callback)'); (hooks.inputs = hooks.inputs || {})[name] = f; },
  // a disconnected player's controller may stay in its slot (IsConnected false) until the slot is reused: linger[s] (set by a scenario)
  GetAllPlayerControllers: () => ctls.filter((c) => c),
  GetPlayerController: (s) => (ctls[s] && ctls[s].connected ? ctls[s] : ctls[s] ? undefined : linger[s]), TraceLine: traceLine, TraceBox: traceBox, TracePlayer: tracePlayer,
});
const Entities = strict('Entities', {
  FindByName: (n) => (byName.get(n) || []).filter((e) => e.valid),
  FindByClass: (c) => c === 'info_target' ? (() => { for (const e of mailEnts) if (!e.valid) mailEnts.delete(e); return [...mailEnts]; })() : (c === 'env_cubemap_fog' ? skyHaze : c === 'info_player_terrorist' || c === 'info_player_counterterrorist' ? (spawnEnts[c] || (spawnEnts[c] = ENTS.filter((e) => e.cls === c).map((d) => new Ent('', c, { x: d.origin[0], y: d.origin[1], z: d.origin[2] }, { pitch: d.angles[0], yaw: d.angles[1], roll: d.angles[2] })))) : [...byName.values()].flat().filter((e) => e.cls === c)).filter((e) => e.valid),
  FireInput: (o) => {
    const list = (byName.get(o.name) || []).filter((e) => e.valid);
    if (!list.length) { fail('Entities.FireInput at a missing entity ' + o.name); return; }
    if (o.input === 'StartSound') stats.sounds[o.name] = (stats.sounds[o.name] || 0) + 1;
    for (const e of list) e.FireInput(o);
  },
});
const Console = strict('Console', {
  Log: (msg) => { const s = String(msg); stats.msgs.push(s); if (stats.msgs.length > 4000) stats.msgs.splice(0, 1000); if (process.env.MOCK_LOG) console.log(time.toFixed(2), s); },
  GetConvarString: (n) => (n === 'bot_quota_mode' ? quotaMode : n === 'bot_quota' ? (quota === undefined ? undefined : String(quota)) : fail('GetConvarString ' + n)),
  GetConvarBoolean: (n) => (/^mp_respawn_on_death/.test(n) ? !!CV[n] : fail('GetConvarBoolean ' + n)),
  GetConvarNumber: (n) => (/^mp_respawn_on_death/.test(n) ? undefined : n === 'bot_quota' ? quota : n === 'mp_roundtime' ? ROUNDTIME / 60 : n in CV ? CV[n] : fail('GetConvarNumber ' + n)),
  ServerCommand: (c) => {
    const w = String(c).split(' ')[0]; stats.cmds[w] = (stats.cmds[w] || 0) + 1;
    if (w === 'echo') { echoLine(String(c)); return; }
    if (w === 'bot_path_require_reachable_goal' && c !== 'bot_path_require_reachable_goal 0') fail('the wrong value makes bots stand still: ' + c);
    if (w === 'bot_quota') quota = +String(c).split(' ')[1]; if (w === 'bot_quota_mode') quotaMode = String(c).split(' ')[1];
    if (w === 'bot_kick') kickAll = true;
    if (w in CV) CV[w] = +String(c).split(' ')[1];
    if (w === 'mp_roundtime') ROUNDTIME = 60 * +String(c).split(' ')[1];
    if (!/^(mp_|bot_|say$)/.test(w)) fail('server command outside mp_ / bot_ / say / echo tw_evt: ' + c);
    if (/[;\n\r]/.test(c) || (w === 'say' && /"/.test(c))) fail('unsafe characters in a server command: ' + c);
    if (w === 'say') stats.says = (stats.says || []).concat([String(c).slice(4)]).slice(-50);
  },
});
// round clock and team score (80_score): TerminateRound starts the next round after its delay; CS2's own clock ends a round the script
// did not (counted: the script should always end it first, END_AT s before)
let ROUNDTIME = 480, roundT0 = 0, endPending = null, clockFault = null;   // clockFault: what the script reads instead (scenario clock)
const teamScore = { 2: 0, 3: 0 };
const GameRules = strict('GameRules', {
  IsWarmupPeriod: () => warm, IsTeamIntroPeriod: () => time < hold.intro, IsFreezePeriod: () => time < hold.freeze, GetRoundsPlayed: () => roundsPlayed,
  GetRoundRemainingTime: () => { const r = Math.max(0, ROUNDTIME - (time - roundT0)); return clockFault ? clockFault(r) : r; },
  SetRoundRemainingTime: (s) => { roundT0 = time - (ROUNDTIME - s); },
  GetTeamScore: (t) => teamScore[t] || 0,
  AddTeamScore: (t, n) => { if (t !== 2 && t !== 3) fail('AddTeamScore for team ' + t); if (endPending !== null) fail('AddTeamScore after the round had ended'); teamScore[t] += n; },
  TerminateRound: (reason, delay) => {
    if (!Number.isFinite(reason) || !Number.isFinite(delay || 0)) fail('TerminateRound with a bad argument: ' + reason + ', ' + delay);
    if (endPending !== null) { stats.termTwice = (stats.termTwice || 0) + 1; return; }
    stats.terminations.push({ reason, at: +time.toFixed(2), score: { ...dbg().front.score } }); endPending = time + (delay || 0);
  },
});
globalThis.__cs = { Instance, Entities, Console, GameRules, ...ENUMS };
// CS2's bot quota as the mock plays it (fill=1 / the bot scenarios): bots = quota - humans in "fill" mode, quota in "normal"; a new bot
// joins the smaller side, a kicked one leaves the larger side; bot_kick removes them all
function fillBots() {
  if (!FILL) return;
  const size = (t) => everyone().filter((c) => c.team === t).length;
  if (kickAll) { kickAll = false; for (const b of everyone().filter((c) => c.bot)) disconnect(b, 'bot_kick'); }
  const humans = everyone().filter((c) => !c.bot).length;
  const want = quotaMode === 'fill' ? Math.max(0, quota - humans) : quota;
  const bots = everyone().filter((c) => c.bot);
  while (bots.length > want) {
    const big = size(2) > size(3) ? 2 : 3, i = bots.map((c) => c.team).lastIndexOf(big);
    disconnect(bots.splice(i >= 0 ? i : bots.length - 1, 1)[0], 'quota kick');
  }
  while (bots.length < want) {
    const slot = ctls.findIndex((c) => !c); if (slot < 0) break;
    const other = 5 - fillTie, team = size(other) < size(fillTie) ? other : fillTie;
    if (size(2) === size(3)) fillTie = 5 - fillTie;
    bots.push(connect(slot, team, true)); stats.botsAdded = (stats.botsAdded || 0) + 1;
  }
}
const dbg = () => globalThis.__twDebug;
let loads = 0;
async function loadScript() {
  const tmp = path.join(root, 'test', '_run_' + process.pid + '_' + (loads++) + '.mjs');
  fs.writeFileSync(tmp, RUNSRC);
  try { await import(pathToFileURL(tmp).href); } finally { fs.unlinkSync(tmp); }
}

// ------------------------------------------------------------------ start
buildWorld();
await loadScript();
const SPLIT = FILL ? (opt.split ? opt.split.split(',').map(Number) : FILLSCEN[SCEN] || [Math.ceil(+(opt.humans || 4) / 2), Math.floor(+(opt.humans || 4) / 2)]) : null;
const HUMANS = FILL ? SPLIT[0] + SPLIT[1] : opt.humans !== undefined ? +opt.humans : 2 * Math.round(N / 3);
// fill: the humans only (T first), bots come with the quota. Otherwise slots: team by slot parity; within each team the humans first
// take the places not 2 mod 3, so both sides get the same mix
// (interleaved like the default slots: whichever side holds the low slots wins more of the mock's fights - 61 % / 41 % over 150 bot runs
// with T / CT first - so neither side may: humans T, CT, T, CT ... while both have some left, bots join with the tie going to each side in turn)
if (FILL) { let s = 0; const left = { 2: SPLIT[0], 3: SPLIT[1] }; let tm = 2; while (left[2] + left[3] > 0) { if (!left[tm]) tm = 5 - tm; ctls[s] = new Ctl(s, tm, false); s++; left[tm]--; tm = 5 - tm; } }
else {
  const want = { 2: Math.ceil(HUMANS / 2), 3: Math.floor(HUMANS / 2) }, idx = { 2: [], 3: [] };
  for (let s = 0; s < N; s++) idx[s % 2 ? 3 : 2].push(s);
  for (const team of [2, 3]) {
    const order = idx[team].map((s, i) => [s, i]).sort((a, b) => ((a[1] % 3 === 2) - (b[1] % 3 === 2)) || a[1] - b[1]);
    order.forEach(([s], k) => { ctls[s] = new Ctl(s, team, k >= want[team]); });
  }
}
// the plugin is there before the map starts (scenario server brings its own kinds later)
if (opt.plugin === '1' || ['shop', 'events', 'farm', 'looks', 'library'].includes(SCEN)) plugin = new MockPlugin(pluginEnv(), { ownAll: opt.plugin === '1' });
hooks.activate();
if (quota !== 0 || quotaMode !== 'normal') fail('the map did not take back CS2\'s own bots: ' + quotaMode + ' ' + quota);
if (stats.cmds.bot_kick) fail('the map kicked bots');
if (FILL && SCEN !== 'nobots' && SCEN !== 'addbots') { quota = ADMINFILL; quotaMode = 'fill'; fillBots(); }     // the admin's bots are there before the first round
hooks.round && hooks.round(); stats.rounds++;
fillBots();
const CFG = dbg().CONFIG;
if (opt.plugin === '1' || opt.uniforms === 'new') addUniforms([...CFG.UNIFORMS[2], ...CFG.UNIFORMS[3], ...Object.values(CATALOG).map(modelOf)]);

// ------------------------------------------------------------------ helpers for drivers / set pieces
const PR = (slot) => dbg().players.get(slot);
const alive = (c) => c && c.connected && c.pawn.hp > 0;
const onGround = (c) => alive(c) && c.pawn.pos.z > -1000 && !(PR(c.slot) && PR(c.slot).air);
const tagOf = (team) => (team === 2 ? 't' : 'ct');
function say(c, text) { stats.chats[text] = (stats.chats[text] || 0) + 1; hooks.chat({ player: c, text, team: c.team }); }
function disconnect(c, why) {
  c.connected = false; c.pawn.valid = false; ctls[c.slot] = undefined; stats.churn[why || 'leave'] = (stats.churn[why || 'leave'] || 0) + 1;
  hooks.disc && hooks.disc({ playerSlot: c.slot });
}
function connect(slot, team, bot) {
  if (bot) for (const h of [hooks.pconn, hooks.pact, hooks.team, hooks.reset]) if (h) h({ player: undefined, oldTeam: 0 });     // CS2 can call a bot's join events before he has a controller (seen 27 Dec 2026)
  const c = new Ctl(slot, team, bot); ctls[slot] = c; c.respawnAt = time + 0.5; return c;
}
function switchTeam(c, team) {                    // CS2: the pawn dies and the controller joins the other side (or spectates: team 1)
  if (c.pawn.hp > 0) { c.pawn.hp = 0; hooks.kill && hooks.kill({ player: c.pawn, attacker: undefined }); }
  const oldTeam = c.team; c.team = team; c.respawnAt = team >= 2 ? time + 1 : Infinity; if (hooks.team) hooks.team({ player: c.pawn, oldTeam }); stats.churn['team ' + team] = (stats.churn['team ' + team] || 0) + 1;
}
// restart: this is mp_restartgame. CS2 begins a new match with it: no rounds played, and first its team intro (hangar camera, stock agents, all frozen).
// body(c): what CS2 leaves on a man who was alive (nobody has written that down, so scenario restart tries the kinds); '' = a clean spawn
function roundRestart(order, restart, body) {      // map entities re-created, every pawn back at spawn, OnRoundStart (order alternates)
  stats.restarts++; roundT0 = time; endPending = null; roundsPlayed = restart ? 0 : roundsPlayed + 1;
  hold = { intro: restart && CV.mp_team_intro_time > 0 ? time + CV.mp_team_intro_time : 0, freeze: 0 };
  if (CV.mp_freezetime > 0) hold.freeze = Math.max(time, hold.intro) + CV.mp_freezetime;
  if (hooks.begin) hooks.begin();
  buildWorld();
  const respawnAll = () => { for (const c of everyone()) if (c.team >= 2) { const b = body && c.pawn.hp > 0 ? body(c) : ''; if (b) keepBody(c, b); else spawn(c); } };
  if (order) { hooks.round(); respawnAll(); } else { respawnAll(); hooks.round(); }
  stats.rounds++;
  try { const F = globalThis.__twDebug && globalThis.__twDebug.front; if (F) stats.frontAtRestart = { score: { ...F.score }, over: F.over }; } catch (e) {}
}
// a man CS2 did not make new: health and place are put right, the rest of him (size, camera, move type, weapons, keys) is as it was. 'unmoved': he
// stays where he was; 'silent': and the script is not told about him either
function keepBody(c, kind) {
  const p = c.pawn, sp = c.team === 2 ? lobbyT : lobbyCT, e = sp[c.slot % sp.length];
  p.hp = 100; c.respawnAt = Infinity; p.spawnedAt = time;
  if (kind === 'kept') p.pos = { x: e.origin[0], y: e.origin[1], z: e.origin[2] };
  if (kind !== 'silent') hooks.reset && hooks.reset({ player: p });
}
// which of the enemies a test-driven human shoots / shells / bombs: a random live one on the ground
function enemyOnGround(team) { const l = everyone().filter((c) => c.team !== team && c.team >= 2 && onGround(c) && Math.abs(c.pawn.pos.x) < 4000); return l.length ? l[Math.floor(rnd() * l.length)] : undefined; }

// mortar crew driver: ammo box -> tube (load) -> table (sight: steer, lock on an enemy, fire) -> leave; per 0.125 s step, on foot at WALK u/s
const WALK = 220;
function driveCrew(c, pr) {
  const p = c.pawn, t = tagOf(c.team), k = pr.crew + 1;
  const A = one(`mortarcrew_${t}_${k}_a`), B = one(`mortarcrew_${t}_${k}_b`), pit = one(`mortarpit_${t}_${k}`);
  if (!A || !B || !pit) return;
  const crew = dbg().crews[c.team][pr.crew];
  const st = c.crewSt || (c.crewSt = { phase: 0, wait: 0 });
  if (time < st.wait) return;
  st.wait = time + 0.125;
  if (pr.inSight) {
    if (!st.aim) { const e = enemyOnGround(c.team); st.aim = e ? { x: e.pawn.pos.x, y: e.pawn.pos.y } : { x: c.team === 2 ? 1649 : -1649, y: (rnd() - 0.5) * 5000 }; }
    const want = dbg().worldToSight(c.team, st.aim.x, st.aim.y), step = 1 / CFG.TARGET_STEPS;
    let keys = 0;
    if (pr.u < want.u - step) keys |= IN.RIGHT; else if (pr.u > want.u + step) keys |= IN.LEFT;
    if (pr.v < want.v - step) keys |= IN.BACK; else if (pr.v > want.v + step) keys |= IN.FORWARD;
    if (keys) { p.keys = keys; return; }
    if (!st.locked) { p.keys = IN.ATTACK; st.locked = true; return; }
    if (crew.loaded && time >= crew.cooldown) { p.keys = IN.JUMP; st.fired = (st.fired || 0) + 1; st.locked = false; st.aim = undefined; return; }
    if (!crew.loaded) { p.keys = IN.USE; st.locked = false; st.aim = undefined; return; }     // leave the sight to fetch a bomb
    return;
  }
  const d2 = (q) => Math.hypot(p.pos.x - q.pos.x, p.pos.y - q.pos.y);
  const walk = (q) => { const d = d2(q), k = d > 2000 ? 1 : Math.min(1, WALK * 0.125 / Math.max(1, d)); p.pos = { x: p.pos.x + (q.pos.x - p.pos.x) * k, y: p.pos.y + (q.pos.y - p.pos.y) * k, z: q.pos.z }; };
  const gasOk = dbg().gasReady ? dbg().gasReady(crew, time) : time >= (crew.gasAt || 0);
  const mate = crew.b >= 0 && ctls[crew.b] && alive(ctls[crew.b]), fetch = pr.seat === 'b' || !mate;      // the second man fetches; a man alone does both (24 Dec 2026)
  if (pr.carrying) { if (d2(pit) > 60) { walk(pit); return; } p.keys = IN.USE; return; }
  if (!crew.loaded && fetch) {
    if (d2(B) > 30) { walk(B); return; }
    p.keys = gasOk && !crew.gasLoaded && rnd() < 0.5 ? IN.RELOAD : IN.USE;   // half the time a ready gas bomb is taken ([R])
    return;
  }
  if (pr.seat === 'a' || crew.loaded) { if (d2(A) > 30) { walk(A); return; } p.keys = IN.USE; return; }
}
// pilot driver: dive on an enemy on the ground, guns when lined up, a bomb when the sight's landing point is on him, climb when low
function drivePilot(c, pr) {
  const a = pr.air, p = c.pawn;
  if (c.afk) { p.keys = 0; return; }
  const gz = groundAt(a.pos.x, a.pos.y), alt = a.pos.z - gz;
  if (!c.target || !alive(c.target) || time > c.targetUntil) { c.target = enemyOnGround(c.team); c.targetUntil = time + 12; }
  let dir, keys = (Math.floor(time * 2) % 3 === 0 ? IN.FORWARD : 0);
  if (c.target) {
    const q = c.target.pawn.pos, dx = q.x - a.pos.x, dy = q.y - a.pos.y, dz = q.z + 40 - a.pos.z, h = Math.hypot(dx, dy);
    // attack profile: cruise at ~1000 u, a shallow dive (at most ~35 degrees) from 2200 u out, pull out at 550 u or once past him
    const diving = h < 2200 && alt > 550 && -dz < h * 0.7 && (a.f.x * dx + a.f.y * dy) > 0;
    dir = diving ? { x: dx, y: dy, z: dz } : { x: dx, y: dy, z: Math.max(-0.25, Math.min(0.35, (1000 - alt) / 1500)) * Math.max(h, 1) };
    if (alt < 550 && !diving) dir = { x: dx, y: dy, z: Math.max(h, 1) * 0.5 };
    if (alt < 400) dir = { x: a.f.x, y: a.f.y, z: 0.8 };
    const L = Math.hypot(dir.x, dir.y, dir.z) || 1, cosA = (a.f.x * dir.x + a.f.y * dir.y + a.f.z * dir.z) / L;
    if (cosA > 0.97 && Math.hypot(dx, dy, dz) < 3200 && alt > 200) keys |= IN.ATTACK;          // a human holds the trigger on the run in
    if (a.land && Math.hypot(a.land.x - q.x, a.land.y - q.y) < 260 && Math.floor(time * 8) % 2 === 0) keys |= IN.ATTACK2;
  } else dir = { x: c.team === 2 ? 1 : -1, y: 0, z: alt < 900 ? 0.3 : 0 };
  const toEye = (v) => { const L = Math.hypot(v.x, v.y, v.z) || 1; return { pitch: -Math.asin(Math.max(-1, Math.min(1, v.z / L))) * 180 / Math.PI, yaw: Math.atan2(v.y, v.x) * 180 / Math.PI, roll: 0 }; };
  p.eye = toEye(dir);
  if (c.target && (keys & IN.ATTACK)) {
    // a human puts the CROSSHAIR on the man, seen from where his camera is (the script's gunAim): the pilot's eye, or behind and above the aircraft in the chase view
    const q = c.target.pawn.pos, A = CFG.AIR, back = a.camBack || -A.CAM_OFFSET.x;
    for (let k = 0; k < 3; k++) {
      const P_ = p.eye.pitch * Math.PI / 180, Y = p.eye.yaw * Math.PI / 180;
      const f = { x: Math.cos(P_) * Math.cos(Y), y: Math.cos(P_) * Math.sin(Y), z: -Math.sin(P_) };
      const u = { x: Math.sin(P_) * Math.cos(Y), y: Math.sin(P_) * Math.sin(Y), z: Math.cos(P_) };
      const cam = a.view === 'cockpit' ? a.camPos || a.pos : { x: a.pos.x + A.CAM_FOLLOW.x - f.x * back + u.x * A.CAM_OFFSET.z, y: a.pos.y + A.CAM_FOLLOW.y - f.y * back + u.y * A.CAM_OFFSET.z, z: a.pos.z + A.CAM_FOLLOW.z - f.z * back + u.z * A.CAM_OFFSET.z };
      p.eye = toEye({ x: q.x - cam.x, y: q.y - cam.y, z: q.z + 36 - cam.z });
    }
  }
  p.keys = keys;
}

// infantry rate model: every 0.25 s each infantryman on the ground may kill the nearest enemy on the ground within 4200 u
// (mean time to kill 18 s at 3300 u, the width of no man's land), and puts rounds into an enemy aircraft within 2600 u
const FIGHT = { ENGAGE: +(opt.engage || 4200), TTK: +(opt.ttk || 30), REF: 3300, PLANE_R: 2600, PLANE_P: +(opt.planep || 0.006) };
function fightModel() {
  const D = dbg(), list = everyone().filter(onGround);
  // in a random order: in slot order the lower slots shoot first and win more duels (fill=1 gives T the lower slots: T won 61 % of 150
  // bot runs, 2 kills a window ahead, before this shuffle)
  for (let i = list.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); const x = list[i]; list[i] = list[j]; list[j] = x; }
  const flyers = everyone().filter((c) => alive(c) && PR(c.slot) && PR(c.slot).air);
  for (const c of list) {
    const pr = D.players.get(c.slot); if (!pr || pr.role !== 'infantry' || !pr.deployed) continue;
    if (c.god && c.leashUsed) continue;     // a leash test subject put out of play does not fight from there (his hits on aircraft kept him "in combat")
    let best, bd = FIGHT.ENGAGE;
    for (const e of list) if (e.team !== c.team) { const d = Math.hypot(e.pawn.pos.x - c.pawn.pos.x, e.pawn.pos.y - c.pawn.pos.y); if (d < bd) { bd = d; best = e; } }
    if (best && rnd() < 0.25 / Math.min(60, Math.max(5, FIGHT.TTK * bd / FIGHT.REF))) {
      curSrc = 'rifle'; best.pawn.TakeDamage({ damage: 200, damageTypes: DT.BULLET, attacker: c.pawn, inflictor: c.pawn, weapon: c.pawn.active }); curSrc = '';
    }
    for (const f of flyers) if (f.team !== c.team && !((SCEN === 'air' || !SCEN) && f.afk)) {   // the AFK pilot (air scenario, default runs) must live long enough to be AFK
      const a = PR(f.slot).air; if (!a) continue;
      if (Math.hypot(a.pos.x - c.pawn.pos.x, a.pos.y - c.pawn.pos.y, a.pos.z - c.pawn.pos.z) < FIGHT.PLANE_R && rnd() < FIGHT.PLANE_P) {
        stats.planeHitsRifle++;
        hooks.bullet({ weapon: new Weapon('weapon_awp', c.pawn), position: { ...a.pos }, hitEntity: a.ac.ent });
      }
    }
  }
}

// ------------------------------------------------------------------ invariants
const longGuns = (c) => c.pawn.weapons.filter((w) => w.slot === GS.RIFLE);
function invariants() {
  const D = dbg(), pts = D.points;
  // a rifleman in the field has one long gun, of his own side, and the streak rifle only if he earned it (oddGun: a test changed his kit by hand)
  for (const c of everyone()) {
    const pr = D.players.get(c.slot); if (!pr || c.oddGun || !alive(c) || !pr.deployed || pr.air || pr.role !== 'infantry' || pr.team !== c.team) continue;
    const g = longGuns(c).map((w) => w.n), up = CFG.UPGRADE[c.team];
    if (g.length !== 1 || (g[0] !== CFG.INF_RIFLE[c.team] && !(g[0] === up && pr.upgraded))) fail('a ' + tagOf(c.team) + ' rifleman (slot ' + c.slot + ', upgraded ' + pr.upgraded + ') holds ' + (g.join(' + ') || 'no rifle'));
  }
  for (const team of [2, 3]) D.crews[team].forEach((cr, k) => {
    for (const seat of ['a', 'b']) {
      const s = cr[seat]; if (s < 0) continue;
      const c = ctls[s], pr = D.players.get(s);
      if (!c || !c.connected) fail('crew ' + tagOf(team) + '_' + (k + 1) + seat + ' points at a slot with nobody connected (' + s + ')');
      else if (c.team !== team) fail('crew ' + tagOf(team) + '_' + (k + 1) + ' seat held by a player now on ' + (c.team >= 2 ? 'the other side' : 'no side (spectating)'));
      else if (!pr || pr.crew !== k || pr.seat !== seat || pr.role !== 'mortar') fail('crew seat ' + tagOf(team) + '_' + (k + 1) + seat + ' and the player record disagree');
    }
  });
  if (pts) for (const team of [2, 3]) for (const ac of pts.aircraft[team] || []) {
    if (!fin(ac.ent.pos)) fail('aircraft at a non-finite position');
    planeCheck(ac, team, D);
    if (ac.pilot < 0) continue;
    const pr = D.players.get(ac.pilot), c = ctls[ac.pilot];
    if (!c || !c.connected) fail('aircraft ' + ac.ent.name + ' held by a slot with nobody connected');
    else if (c.team !== team) fail('aircraft ' + ac.ent.name + ' held by a player who left its side');
    else if (!pr || !pr.air || pr.air.ac !== ac) fail('aircraft ' + ac.ent.name + ' held by a player who is not flying it');
  }
  for (const [s, pr] of D.players) {
    const c = ctls[s];
    if (!c || !c.connected) { fail('player record kept for disconnected slot ' + s); continue; }
    if (pr.air && (!pts || pr.air.ac.pilot !== s)) fail('player ' + s + ' flies an aircraft that is not his');
    const p = c.pawn;
    if (p.hp > 0 && !pr.air && time - p.spawnedAt > 0.05) {
      if (p.scale !== 1) fail('live pawn left shrunk out of an aircraft (slot ' + s + ')');
      if (p.cam && p.cam.mode !== CAM.DISABLED) fail('live pawn left on a camera out of an aircraft (slot ' + s + ')');
      if (!pr.inSight && p.mt === MT.NONE && !(pr.aiRole === 'crew' && pr.deployed)) fail('live pawn left frozen outside the sight (slot ' + s + ')');
    }
    if (p.hp > 0 && !fin(p.pos)) fail('non-finite pawn position');
    // the script roles (85_ai): bots only, each in its own seat; a script crew runs its tube alone; only a script pilot flies a bot
    if (pr.aiRole && !c.bot) fail('a human has a script role (' + pr.aiRole + ', slot ' + s + ')');
    if (pr.aiRole === 'pilot' && pr.role !== 'air') fail('AI pilot without the air role (slot ' + s + ')');
    if (pr.aiRole === 'crew') {
      const cr = D.crews[pr.team] && D.crews[pr.team][pr.crew];
      if (pr.role !== 'mortar' || !cr || cr.a !== s) fail('AI crewman not in seat a of his crew (slot ' + s + ')');
      else if (cr.b >= 0) fail('a player shares a tube with a script bot (crew ' + tagOf(pr.team) + '_' + (pr.crew + 1) + ')');
    }
    if (pr.air && c.bot && pr.aiRole !== 'pilot') fail('a bot flies without the AI pilot role (slot ' + s + ')');
  }
  if (pts) for (const team of [2, 3]) for (const ac of pts.aircraft[team] || []) {
    let n = 0; for (const pr of D.players.values()) if (pr.air && pr.air.ac === ac) n++;
    if (n > 1) fail('two players fly aircraft ' + ac.ent.name);
  }
}

// the airscrew sits on the nose, parked or flying, and is the blurred one exactly while somebody flies; the rounds start at a muzzle
function planeCheck(ac, team, D) {
  const tg = team === 2 ? 't' : 'ct', P = PLANES[tg], A = (o) => [o.ang.pitch, o.ang.yaw, o.ang.roll], X = (o) => [o.pos.x, o.pos.y, o.pos.z], far = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
  if (ac.prop && ac.hub && opt.planes !== 'old') {
    const h = [ac.hub.x, ac.hub.y, ac.hub.z];
    if (far(h, P.hub) > 0.1) fail('hub of ' + ac.ent.name + ' read as ' + h.map((v) => v.toFixed(2)) + ', want ' + P.hub);
    if (far(X(ac.prop), bodyPoint(X(ac.ent), A(ac.ent), P.hub)) > 0.15) fail('the airscrew of ' + ac.ent.name + ' is off its nose' + (ac.pilot < 0 ? ' (parked)' : ' (flying)'));
    const want = planeOf(tg) + (ac.pilot >= 0 ? '_prop_spin.vmdl' : '_prop.vmdl');
    if (ac.prop.model !== want) fail('airscrew of ' + ac.ent.name + (ac.pilot >= 0 ? ' (flying)' : ' (parked)') + ' shows ' + path.basename(ac.prop.model)); else if (ac.pilot >= 0) piece('blurred airscrew in flight');
  }
  if (ac.pilot < 0 && far(X(ac.ent), [ac.park.x, ac.park.y, ac.park.z]) < 1 && Math.abs(ac.ent.ang.pitch - ac.parkAng.pitch) > 0.01) fail(ac.ent.name + ' parks at pitch ' + ac.ent.ang.pitch.toFixed(2) + ', the map has ' + ac.parkAng.pitch.toFixed(2));
  const a = ac.pilot >= 0 && D.players.get(ac.pilot) && D.players.get(ac.pilot).air; if (!a) { ac.mockSpin = undefined; return; }
  if (ac.blur && ac.prop) {                              // the blurred airscrew's turn since the last look (16 ticks: 50 degrees at 200 a second)
    const q = ac.mockSpin, dt = q ? time - q.t : 0; ac.mockSpin = { a, t: time, spin: ac.spin };
    if (q && q.a === a && dt > 0.05 && dt < 1) {
      const n = (((ac.spin - q.spin) % 360) + 360) % 360, off = Math.abs(((n - CFG.AIR.PROP_BLUR.RATE * dt) % 360 + 540) % 360 - 180);
      if (off > 8) fail('the blurred airscrew of ' + ac.ent.name + ' turned ' + n.toFixed(0) + ' degrees in ' + dt.toFixed(2) + ' s, want ' + (CFG.AIR.PROP_BLUR.RATE * dt).toFixed(0)); else piece('blurred airscrew at its own rate');
    }
  }
  if (!a.aim) return;
  const M = (CFG.AIR.MUZZLES || {})[team] || [], i = M.findIndex((m) => far([a.aim.s.x, a.aim.s.y, a.aim.s.z], bodyPoint(X(ac.ent), A(ac.ent), m)) < 0.05);
  if (i < 0) fail('the rounds of ' + ac.ent.name + ' do not start at a muzzle'); else piece('rounds from gun ' + (i + 1) + ' of ' + (team === 2 ? 'the Dr.I' : 'the SPAD'));
  const d = a.aim.dir, off = Math.acos(Math.min(1, d.x * a.f.x + d.y * a.f.y + d.z * a.f.z)) * 180 / Math.PI;
  if (off > CFG.AIR.GUN_GIMBAL + 2.2) fail('guns ' + off.toFixed(1) + ' degrees off the nose');      // the gimbal is held from the middle of the muzzles: at 200 u one of two 6 u aside is 1.8 more
}

// ------------------------------------------------------------------ scenario set pieces (time -> function); checks fail() themselves
const at = [];
const everyTicks = [];                      // a scenario's own hand in every tick, before the script's
const when = (t, fn, name) => at.push({ t, fn, name });
const humansOf = (team) => everyone().filter((c) => !c.bot && (!team || c.team === team));
const flying = () => everyone().filter((c) => alive(c) && PR(c.slot) && PR(c.slot).air);
const crewInSight = () => everyone().filter((c) => alive(c) && PR(c.slot) && PR(c.slot).inSight);
const parkOf = (ac) => ac.park;
const D_pick = (team) => dbg().pickTrench(team, undefined, true);
function forceAir(n) { for (const c of humansOf().slice(0, n)) say(c, '!air'); }   // in the briefing room: posted at once if a plane is free

// the input guest_hurt (90_main): the man dies at once, also as a pilot and in his mortar pit, nobody is credited, one line with the guest's name; only a prop_dynamic may send it
if (SCEN === 'guest') when(40, () => {
  const D = dbg(), send = (caller, activator) => hooks.inputs.guest_hurt({ caller, activator }), prop = new Ent('visitor', 'prop_dynamic', { x: 0, y: 0, z: 0 });
  const pick = (f) => humansOf().find((c) => alive(c) && PR(c.slot) && f(PR(c.slot))), lines = () => (stats.says || []).filter((l) => / hurt Visitor\.$/.test(l)).length;
  const foot = pick((p) => p.deployed && p.role === 'infantry' && !p.air), crew = pick((p) => p.role === 'mortar' && p.crew >= 0 && p.deployed), room = pick((p) => !p.deployed && !p.air);
  forceAir(4);
  if (!foot || !crew) return fail('guest: no rifleman or no mortar crew at 40 s');
  crew.pawn.pos = { ...D.pitPos(PR(crew.slot).team, PR(crew.slot).crew) };
  for (const bad of [undefined, new Ent('visitor', 'func_button', { x: 0, y: 0, z: 0 }), Object.assign(new Ent('visitor', 'prop_dynamic', { x: 0, y: 0, z: 0 }), { valid: false })]) { send(bad, foot.pawn); if (!alive(foot)) fail('guest: a wrong caller killed him'); }
  send(prop, undefined); send(prop, prop);
  const kill = (c, what) => {
    const n = lines(), s = JSON.stringify(D.front.score), k = JSON.stringify(stats.killsTeam), l = PR(c.slot).lives, a = stats.assists; send(prop, c.pawn);
    if (alive(c)) fail('guest: ' + what + ' lives'); if (lines() !== n + 1) fail('guest: ' + what + ': ' + (lines() - n) + ' lines');
    if (JSON.stringify(D.front.score) !== s || JSON.stringify(stats.killsTeam) !== k || stats.assists !== a) fail('guest: ' + what + ' earned somebody something');
    if (PR(c.slot).lives !== l) fail('guest: ' + what + ' lost a sortie'); send(prop, c.pawn); if (lines() !== n + 1) fail('guest: a dead man pays twice'); piece('guest: ' + what + ' dies, one line, nobody scores');
  };
  kill(foot, 'a rifleman'); kill(crew, 'a man in his mortar pit'); if (room) kill(room, 'a man in the briefing room');
  let done = false; for (let t = 41; t < 90; t += 0.5) when(t, () => { if (done) return; const f = flying()[0]; if (f && !PR(f.slot).crashing) { done = true; kill(f, 'a pilot in the air'); } });
  when(91, () => { if (!done) fail('guest: nobody flew'); });
});
if (SCEN === 'round') {
  when(1, () => forceAir(6));
  for (const [k, t] of [[0, 40], [1, 75], [0, 100]].entries()) when(t[1], () => {
    const fl = flying().length, sg = crewInSight().length;
    piece('restart with ' + fl + ' flying, ' + sg + ' in the sight');
    if (k === 0 && !fl) fail('round scenario: nobody was flying at the first restart');
    roundRestart(t[0]);
    const D = dbg();
    for (const pr of D.players.values()) if (pr.air) fail('round restart left a player flying');
    for (const team of [2, 3]) for (const cr of D.crews[team]) if (cr.loaded || cr.target || cr.impacts.length) fail('round restart left a crew loaded / targeted');
    if (D.shells.length) fail('round restart left shells in flight');
    if (D.unlocked.size) fail('round restart left areas unlocked');
    for (const c of everyone()) if (c.pawn.hp > 0 && (c.pawn.scale !== 1 || c.pawn.mt !== MT.WALK || (c.pawn.cam && c.pawn.cam.mode !== CAM.DISABLED))) fail('round restart left a pawn shrunk / frozen / on a camera');
  }, 'restart');
  when(120, () => { if (stats.restarts < 3) fail('round scenario: fewer than 3 restarts'); });
}
// the front score (80_score): a raider scores after the first check and warns the defenders; stopping him scores; the clock and the
// limit each end a round with the leader's reason, AddTeamScore for him, and the next round starts from 0
if (SCEN === 'spot') {
  // a German aircraft over a British man spots him for SPOT.LASTS s; a German crewman at the table sees a spot marker; a German mortar
  // kill on him gives the pilot SPOT.POINTS; a man spotted long ago is no longer spotted
  const SP = CFG.SPOT, D = dbg();
  let pilot, victim, t0 = 0;
  when(1, () => { const h = humansOf(2); for (const c of h.slice(0, 2)) say(c, '!air'); for (const c of h.slice(2, 4)) say(c, '!mortar'); });   // left to the random roles, one seed in five had no German pilot in 60 s
  poll(() => (pilot = everyone().find((c) => c.team === 2 && alive(c) && PR(c.slot) && PR(c.slot).air && PR(c.slot).air.pos)), 60, () => {
    victim = everyone().find((c) => c.team === 3 && alive(c) && PR(c.slot) && PR(c.slot).deployed && !PR(c.slot).air && PR(c.slot).role === 'infantry');
    if (!victim) { fail('spot: no British rifleman'); return; }
    victim.god = true; t0 = time;
    for (let k = 0; k < 12; k++) when(time + k * 0.25, () => { const a = PR(pilot.slot) && PR(pilot.slot).air; if (a && a.pos) victim.pawn.pos = { x: a.pos.x + 60, y: a.pos.y, z: a.pos.z - 500 }; });
    when(time + 3.2, () => {
      if (!D.spotted(PR(victim.slot), 2, time)) { fail('spot: a British man 500 u under a German aircraft was not spotted'); return; }
      if (!(D.stats.spots >= 1)) fail('spot: no spot counted');
      piece('aircraft spots a man under it');
      // the shell of a German crewman lands on him: the pilot gets the spotting share
      const crew = everyone().find((c) => c.team === 2 && PR(c.slot) && PR(c.slot).role === 'mortar' && PR(c.slot).deployed);
      if (!crew) { fail('spot: no German mortar crewman'); return; }
      victim.god = false; victim.pawn.hp = 5; victim.pawn.armor = 0;
      const rec = (PR(victim.slot).spot || {})[2]; if (rec && ctls[rec.by] && PR(rec.by) && PR(rec.by).air && ctls[rec.by].team === 2) pilot = ctls[rec.by];   // two German aircraft over him: the one on record gets the share
      const rs0 = PR(pilot.slot).rs || 0, sk0 = D.stats.spotKills;
      const o = victim.pawn.pos;
      // straight through impact (as the crew scenario): no other hit can land between the hp drop and the shell
      D.impact({ team: 2, k: -1, firerSlot: crew.slot, firerGen: PR(crew.slot).gen, loaderSlot: -1, src: 'mortar', x: o.x, y: o.y, z: o.z });
      if (alive(victim)) { fail('spot: the test shell did not kill the spotted man'); return; }
      if (victim.pawn.killedBy !== crew) fail('spot: the kill was not credited to the crewman');
      else if (D.stats.spotKills !== sk0 + 1) fail('spot: the mortar kill on a spotted man was not counted (' + D.stats.spotKills + ')');
      else if (!((PR(pilot.slot).rs || 0) >= rs0 + SP.POINTS)) fail('spot: the pilot got no spotting points');
      else piece('mortar kill on a spotted man scores for the pilot');
      if (D.spotted(PR(victim.slot), 2, time)) fail('spot: a dead man is still spotted');
    });
    when(time + SP.LASTS + 6, () => {
      // a man spotted and left alone: the spot runs out after LASTS (checked on the record, as an aircraft may pass him again)
      const q = { spot: { 2: { until: t0 + SP.LASTS, by: pilot.slot, gen: 0 } } };
      if (D.spotted(q, 2, t0 + SP.LASTS + 0.1) || !D.spotted(q, 2, t0 + SP.LASTS - 0.1)) fail('spot: LASTS not honoured');
      else piece('spot wears off');
    });
  }, 'spot: no German aircraft in the air in 60 s', 0.5);
  // a crewman at the table sees spot markers while there are spotted men (any time in the run)
  let seen = false;
  for (let tt = 20; tt < 145; tt += 0.5) when(tt, () => {
    if (seen) return;
    for (const c of everyone()) { const q = PR(c.slot), st = hudState.get(c.slot); if (q && q.inSight && st && st.get('tw_spot0.on')) { seen = true; piece('spot marker on a crewman\'s plotting map'); return; } }
  });
  when(146, () => { if (!seen) fail('spot: no crewman at the table ever saw a spot marker'); });
}
if (SCEN === 'mine') {                    // 81_mine.js: ten seconds alone = the fuse of the small charge is lit (scenario charge has the blast); contest, run back, wait; the big mine behind its switch; the ear; the bomb store; earth over a man's head
  const D = dbg(), M = CFG.MINE, F = M.FINISH, X = { x: 1200, y: -1220, z: -391 }, HALL = { x: 0, y: -1590, z: -391 }, HALLB = { x: 0, y: -1860, z: -263 };
  const o0 = 156;                          // the mines open at 150 s at the latest
  let a = [], b = [];
  const put = (l, q) => l.forEach((c, i) => { c.god = true; if (alive(c)) c.pawn.pos = { x: q.x + i * 34, y: q.y, z: q.z }; });
  const hold = (l, q, t0, t1) => { for (let tt = t0; tt < t1; tt += 0.2) when(tt, () => put(l(), q)); };
  const tubes = (team) => D.crews[team];
  for (let tt = o0; tt < o0 + 126; tt += 0.1) when(tt, () => { for (const c of everyone()) if (alive(c) && !a.includes(c) && !b.includes(c)) { const q = c.pawn.pos; if (q.z < -240 && q.z > -430 && Math.abs(q.x) > 1000 && Math.abs(q.x) < 1400) c.pawn.pos = { x: 0, y: -1700, z: -391 }; } });      // nobody else strays in
  when(2, () => { D.front.limit = 9999; });        // the bots' round must not end on points before the test does
  when(9, () => {
    const free = (t) => humansOf(t).filter((c) => alive(c) && PR(c.slot) && PR(c.slot).deployed && !PR(c.slot).air && PR(c.slot).role === 'infantry');
    a = free(2).slice(0, 3); b = free(3).slice(0, 2); if (a.length < 3 || b.length < 2) fail('mine: no men'); put(a, X);
  });
  when(10, () => { if (D.mine.prog[2] > 0) fail('mine: laid before the mines are open'); put(a, HALL); });
  hold(() => b, HALLB, 9.2, o0 + 3.8); hold(() => a, HALL, 10.2, o0 - 0.2);
  if (F.ON) fail('mine: the big mine must be delivered switched off');
  hold(() => a, X, o0, o0 + 6); hold(() => b, { x: 1100, y: -1390, z: -391 }, o0 + 4, o0 + 6);
  when(o0 + 3.9, () => { D.p4 = D.mine.prog[2]; if (!(D.p4 > 3 && D.p4 < 4.6)) fail('mine: three men are not faster than one, but ' + D.p4); else piece('three Germans lay it no faster than one'); });
  when(o0 + 5.9, () => { if (D.mine.prog[2] > D.p4 + 0.6) fail('mine: laid while contested'); else piece('contested: stands still'); });
  hold(() => a, HALL, o0 + 6.1, o0 + 9); hold(() => b, HALLB, o0 + 6.1, o0 + 46);
  when(o0 + 8.9, () => { if (D.mine.prog[2] !== 0) fail('mine: did not run back, ' + D.mine.prog[2]); else piece('nobody there: runs back'); });
  let s0 = 0; const hp = {};
  when(o0 + 9, () => { s0 = D.stats.frontPoints.mine || 0; });
  hold(() => a.slice(0, 1), X, o0 + 9.1, o0 + 20); hold(() => a.slice(1), HALL, o0 + 9.1, o0 + 30); hold(() => a.slice(0, 1), HALL, o0 + 20, o0 + 30);
  when(o0 + 18.4, () => { if (D.mine.n[2] || D.mine.fuse[2]) fail('mine: lit before 10 s'); for (const c of everyone()) if (alive(c)) hp[c.slot] = c.pawn.hp; });
  when(o0 + 20.6, () => { if (!D.mine.fuse[2] || D.mine.n[2]) fail('mine: no fuse after 11 s, or it went off without one'); else piece('laid: the fuse is lit'); });
  when(o0 + 30.6, () => {
    const t = time, left = tubes(3).map((c) => (c.spikedUntil || 0) - t), gas = tubes(3).map((c) => (c.gasAt || 0) - t);
    if (D.mine.n[2] !== 1 || (D.stats.frontPoints.mine || 0) - s0 !== M.POINTS) fail('mine: one man alone for 11 s: n ' + D.mine.n[2] + ', points ' + D.stats.frontPoints.mine);
    else if (left.some((v) => v < M.OUT - 4 || v > M.OUT)) fail('mine: the British mortars are out for ' + left); else if (gas.some((v) => v < M.OUT - 4)) fail('mine: their gas is out for ' + gas);
    else if (tubes(2).some((c) => (c.spikedUntil || 0) > t)) fail('mine: the German mortars are out too'); else if (D.stats.killsBy.mine) fail('mine: the small charge killed in an empty room');
    else piece('small charge: both mortars and gas out ' + M.OUT + ' s, +' + M.POINTS);
  });
  hold(() => a, X, o0 + 31, o0 + 46);
  when(o0 + 45, () => { if (D.mine.n[2] !== 1 || D.mine.prog[2] !== 0) fail('mine: laid again within COOL'); else piece('no second charge within ' + M.COOL + ' s'); });
  when(o0 + 46, () => {                    // the big mine, switched on for the test only
    if (D.mine.fuseAt[2] || D.stats.minesBig) fail('mine: big mine with the switch off');
    F.ON = true; D.front.limit = 1000; D.front.score[2] = 700; D.front.score[3] = 0; });
  hold(() => a, X, o0 + 46, o0 + 50); hold(() => b, HALLB, o0 + 46, o0 + 73);
  when(o0 + 49.8, () => { if (D.mine.prog[2]) fail('mine: big mine under ' + 100 * F.SHARE + ' %'); else piece('big mine: not under 80 %'); D.front.score[2] = 800; });
  hold(() => a, X, o0 + 50, o0 + 72.5);
  when(o0 + 72, () => { if (!D.mine.fuseAt[2]) fail('mine: no fuse after 22 s, prog ' + D.mine.prog[2]); else piece('big mine: fuse lit'); });
  hold(() => a, HALL, o0 + 72.6, o0 + 81); hold(() => b, X, o0 + 73, o0 + 80);
  when(o0 + 80, () => { if (D.mine.fuseAt[2]) fail('mine: the leads were not cut'); else piece('leads cut'); });
  when(o0 + 80.5, () => { D.mine.big[2] = 0; D.front.score[2] = Math.max(800, D.front.score[2]); });       // a second one, for the test only
  hold(() => b, HALLB, o0 + 80.2, o0 + 124); hold(() => a, X, o0 + 81, o0 + 103); hold(() => a, HALL, o0 + 103.2, o0 + 124);
  when(o0 + 124, () => { if (D.stats.minesBig !== 1 || D.stats.frontPoints.minebig !== 100) fail('mine: the big mine: ' + D.stats.minesBig + ', points ' + D.stats.frontPoints.minebig); else piece('big mine up, +100'); D.front.limit = 9999; F.ON = false; });
  when(o0 + 126, () => put([b[0]], { x: 1072, y: -1800, z: -263 })); 
  when(o0 + 126.4, () => { put(a, { x: 700, y: -1400, z: -391 }); });
  when(o0 + 128, () => { if (/Haulage way/.test(D.mine.heard[3])) fail('mine: the post hears men who stand still'); else piece('standing men are not heard'); });
  hold(() => { a.forEach((c) => { if (alive(c)) c.pawn.vel = { x: 220, y: 0, z: 0 }; }); return a; }, { x: 700, y: -1400, z: -391 }, o0 + 128.2, o0 + 131);
  when(o0 + 130.8, () => { if (D.mine.heard[3].length > 32) fail('mine: the post is wordy: ' + D.mine.heard[3]); if (!/Haulage way/.test(D.mine.heard[3])) fail('mine: the post heard "' + D.mine.heard[3] + '"'); else piece('listening post: ' + D.mine.heard[3]); });
  when(1, () => { if (!D.inMine({ x: 0, y: -1448, z: -260 }) || D.inMine({ x: 1641, y: -900, z: -76 }) || D.inMine({ x: 0, y: -1448, z: 0 }) || D.inMine({ x: 0, y: -1448, z: -2400 }) || D.inMine({ x: 928, y: -1248, z: -185 }) || !D.inMine({ x: 1928, y: -1300, z: -231 }) || !D.inMine({ x: -1650, y: -1352, z: -330 })) fail('mine: inMine is wrong'); else piece('earth over his head'); });
}

if (SCEN === 'charge' || SCEN === 'chargebare') {      // 81_mine: the fuse, the blast in the room and down the drives, what is left of it. chargebare = the same in a map without one tw_mine_ entity
  const D0 = dbg(), M = CFG.MINE, C = M.CHARGE, bare = SCEN === 'chargebare', Z = -391, D = () => dbg();
  const cast = new Map();                  // who stands where: a place in the British half's numbers, or the real one
  const at = (sx, x, y, z = Z) => ({ x: sx * x, y, z }), put = (c, q) => { cast.set(c, q); c.pawn.pos = { ...q }; };
  const free = (t, bot) => everyone().filter((c) => c.team === t && c.bot === !!bot && alive(c) && PR(c.slot) && PR(c.slot).deployed && !PR(c.slot).air && !PR(c.slot).aiRole && PR(c.slot).role === 'infantry' && !cast.has(c));
  const title = (c) => hudText(c, 'tw_banner_title'), ent = (n) => one('tw_mine_' + n), whole = (c, hp = 100, armor = 100) => { c.pawn.hp = hp; c.pawn.armor = armor; };
  const keep = () => { for (const [c, q] of cast) if (q && alive(c)) c.pawn.pos = { ...q };
    for (const c of everyone()) { const p = c.pawn; if (!cast.has(c) && alive(c) && p.pos.z < -240 && p.pos.z > -430) p.pos = { x: 0, y: -1700, z: Z }; if (cast.get(c) === null && p.shove && p.shove.t === tick - 1) { const s = p.pos.x < 0 ? -1 : 1, q = { x: p.pos.x * s, y: p.pos.y }; ugStep(q, p.shove.v.x * s / 64, p.shove.v.y / 64, s); p.pos.x = q.x * s; p.pos.y = q.y; } } };
  everyTicks.push(keep);
  when(1, () => { nofight = true; D().front.limit = 9999; for (const c of humansOf()) say(c, '!infantry'); });
  const open = () => { D().unlocked.add('undergroundopen'); D().front.limit = 9999; };
  // the ways out for bots lead through nothing solid for a man 32 wide, in both halves: in the next build, with the pile back on its rails, and in the map of today (its west door is shut by a log pile)
  const BUILDS = [['next build', UG], ['next build, pile on the rails', UG_RAILS], ['the map of today', UG_TODAY]], HALF = { 1: 'British half', '-1': 'German half' };
  when(2, () => { let clear = true; for (const sx of [1, -1]) if (UG[sx].solid.filter((h) => h.clip && h.b[1] >= -1521 && h.b[3] <= -1423 && h.b[0] >= 1231 && h.b[2] <= 1329).length !== 2) fail('charge: test/charge_solids.json lacks the posts of the south door, ' + HALF[sx]);
    for (const [build, w] of BUILDS) for (const sx of [1, -1]) for (const [nm, way] of [['WAY_S', C.WAY_S], ['WAY_N', C.WAY_N], ['WAY_W', w === UG_TODAY ? [] : [...C.WAY_W, C.BOT_TO]], ['BOT_TO', [C.BOT_TO, C.BOT_TO]]]) { const bad = [];
      for (let i = 1; i < way.length; i++) for (let k = 0; k <= 80; k++) { const x = way[i - 1][0] + (way[i][0] - way[i - 1][0]) * k / 80, y = way[i - 1][1] + (way[i][1] - way[i - 1][1]) * k / 80, m = ugStuck(x, y, sx, w); if (m) bad.push(m + ' at ' + x.toFixed(0) + ', ' + y.toFixed(0)); }
      if (bad.length) { clear = false; fail('charge: a man on the bots\' way ' + nm + ' (' + build + ', ' + HALF[sx] + ') touches ' + bad[0] + ' and ' + (bad.length - 1) + ' places more'); } }
    if (clear) piece('the bots\' ways out are clear for a man 32 wide'); });
  // and a bot gets out from every place he can stand in: the room, its doors, and in line with them. The script's own steering, a body that slides along what it hits; in at most 5 s, by himself
  when(2.5, () => { const st = D().stats, keepN = [st.mineFled, st.mineCarried];
    for (const [build, w] of BUILDS.slice(0, 2)) for (const sx of [1, -1]) { let n = 0, slow = 0; const bad = {}; ugNow = w;
      // what the blast does to a man without armour there, by the rule of docs/SCRIPT.md
      const costs = (q) => { if (q.x > 1024 && q.x < 1376 && q.y > -1424 && q.y < -1168) return 400; const a = { x: sx * C.AT[0], y: C.AT[1], z: C.AT[2] + 16 }, e = { x: sx * q.x, y: q.y, z: Z + 40 }, d = Math.hypot(e.x - a.x, e.y - a.y, e.z - C.AT[2]); return d > C.R ? 0 : C.DAMAGE * Math.pow(1 - d / C.R, 1.2) * (traceLine({ start: a, end: e, ignorePlayers: true }).fraction < 0.98 ? CFG.TRENCH_COVER : 1); };
      for (let X = 860; X <= 1400; X += 12) for (let Y = -1660; Y <= -1016; Y += 12) { if (Math.hypot(X - C.AT[0], Y - C.AT[1]) > C.HOT || ugStuck(X, Y, sx) || costs({ x: X, y: Y }) < 60) continue;
        n++; const own = sx > 0 ? 2 : 3, q = { x: X, y: Y }, f = { own }, p = {}; let v = null, k = 0; const pawn = { GetAbsVelocity: () => ({ x: 0, y: 0, z: 0 }), Teleport: (o) => { v = o.velocity; } };
        for (; k < 64 * 7; k++) { v = null; D().mineFlee({ p, pawn, o: { x: q.x * sx, y: q.y, z: Z } }, f, C.FUSE); if (!v) break; ugStep(q, v.x * sx / 64, v.y / 64, sx); }
        slow = Math.max(slow, k / 64); if (k > 320 || costs(q) >= 60) { const e = q.x.toFixed(0) + ', ' + q.y.toFixed(0) + ' (' + (['x', 'y'].flatMap((c) => [-3, 3].map((g) => ugStuck(q.x + (c === 'x' ? g : 0), q.y + (c === 'y' ? g : 0), sx))).find((m) => m) || 'in the open, loses ' + costs(q).toFixed(0)) + ')'; (bad[e] = bad[e] || []).push(X + ' ' + Y); } }
      const nb = Object.values(bad).reduce((c, l) => c + l.length, 0), tag = build + ', ' + HALF[sx];
      if (n < 250 || nb) fail('charge: ' + nb + ' of ' + n + ' places a bot does not get out of (' + tag + '): ' + Object.entries(bad).slice(0, 8).map(([e, l]) => l.length + ' end at ' + e + ', e.g. from ' + l[0]).join('; ')); else piece('a bot gets out from ' + n + ' places (' + tag + '), slowest ' + slow.toFixed(1) + ' s'); }
    ugNow = UG; [st.mineFled, st.mineCarried] = keepN; });
  const laid = {};
  // one whole charge: own = who lays it, then(): what comes next
  function run(own, o, then) {
    const foe = 5 - own, sx = own === 2 ? 1 : -1, tg = own === 2 ? 'ct' : 't', tag = 'charge ' + (own === 2 ? 'German' : 'British') + (o.tag || '') + ': ';
    let lay, mate, inRoom, los, corner, store, top, bot1, bot2, t0;
    poll(() => free(own).length >= 3 && free(foe).length >= 5 && free(own, true).length && free(foe, true).length, 40, () => {
      open(); [lay, mate] = free(own); [inRoom, los, corner, store, top] = free(foe); bot1 = free(own, true)[0]; bot2 = free(foe, true)[0];
      put(lay, at(sx, 1130, -1380)); put(mate, at(sx, 1350, -1190)); put(inRoom, at(sx, 1080, -1590)); put(los, at(sx, 1290, -1600)); put(corner, at(sx, 1080, -1590)); put(store, at(sx, 1072, -1806, -263)); put(top, at(sx, 1200, -1296, 0));
      D().mine.coolAt[own] = 0; D().mine.prog[own] = M.NEED - 1.5;
      poll(() => D().mine.fuse[own], 6, () => {
        t0 = D().mine.fuse[own].at - C.FUSE; if (Math.abs(time - t0) > 0.3) fail(tag + 'the fuse is not ' + C.FUSE + ' s'); if (D().mine.n[own] !== (o.n || 0)) fail(tag + 'it went off without a fuse'); else piece('laid: the fuse burns, nothing goes off yet');
        const pts = D().stats.frontPoints.mine || 0, sc = D().front.score[own];
        // four bots' worth of legs: one who can run, one who is held fast (a table, a mate in the door)
        bot1.pawn.pos = at(sx, 1240, -1350); cast.set(bot1, null); bot2.pawn.pos = at(sx, 1050, -1280); cast.set(bot2, at(sx, 1050, -1280));
        if (!bare) { if (!ent('fuselight_' + tg).lit || !ent('spark_' + tg).playing && !ent('fuse_' + tg).playing) fail(tag + 'no light or hiss at the fuse'); }
        if (title(top) !== 'CHARGE LIT UNDER OUR LINE' && title(top) !== '') fail(tag + 'the man on the ground reads "' + title(top) + '"');
        when(t0 + 0.5, () => { put(inRoom, at(sx, 1340, -1380)); });
        const seen = new Set();
        for (let s = 0.3; s < C.FUSE; s += 0.5) when(t0 + s, () => { if (!D().mine.fuse[own]) return; const n = Math.ceil(C.FUSE - s - 1e-3), want = 'CHARGE LIT - GET OUT ' + n;
          if (!(o.reloaded && s > 5) && !(o.over && s < 1)) for (const c of [lay, mate, inRoom, los, corner]) if (alive(c) && !(o.slayLayer && c === lay && s > 5)) { const got = o.over ? toastOf(c) : title(c), st = hudState.get(c.slot); if (got !== want && !(s > 9 && got)) fail(tag + 'at ' + s.toFixed(1) + ' s ' + c.slot + ' reads "' + got + '", want "' + want + '"'); else seen.add(n); if (!(st && st.get((o.over ? 'tw_toast' : 'tw_banner') + '.show'))) fail(tag + 'the count is not on the screen of ' + c.slot); }
          if (/GET OUT/.test(title(top) + title(store))) fail(tag + 'a man on another level is told to get out'); });
        when(t0 + 0.6, () => { put(lay, at(sx, 900, -1600)); });
        if (o.slayLayer) when(t0 + 5, () => { slay(lay); });
        when(t0 + C.FUSE - C.BOT_LAST - 0.1, () => { if (o.stop) return; const p = bot1.pawn.pos, x = p.x * sx; if (x > 1024 && x < 1376 && p.y > -1424 && p.y < -1168) fail(tag + 'the bot is still in the room, at ' + x.toFixed(0) + ', ' + p.y.toFixed(0)); else piece('a bot runs out of the room'); });
        when(t0 + C.FUSE - 1, () => { if (o.stop) return; cast.delete(bot2); const q = PR(bot2.slot); if (!q || !q.placed || time - q.placed.t > C.BOT_LAST) fail(tag + 'the bot who could not run was not put out'); else piece('a bot held fast is put out');
          if (D().mine.fuse[own] === null) fail(tag + 'it went off early'); bot2.pawn.pos = { ...(q.placed || {}).pos }; cast.set(bot2, { ...bot2.pawn.pos }); });
        if (o.at5) when(t0 + 5, () => o.at5(own, { lay, mate, inRoom, t0 }));
        if (o.stop) return then({ lay, mate, inRoom, own, foe, t0 });
        let k0;
        when(t0 + C.FUSE - 0.15, () => { for (const c of [lay, mate, inRoom, los, corner, store, top]) if (alive(c)) whole(c); for (const c of [bot1, bot2]) if (alive(c)) whole(c); k0 = PR(lay.slot) ? PR(lay.slot).kills : 0; laid.b0 = D().stats.impacts; stats.sndLog = []; for (const c of everyone()) { c.pawn.shove = undefined; } });
        when(t0 + C.FUSE + 0.12, () => {
          const m = D().mine; if (m.fuse[own] || m.n[own] !== (o.n || 0) + 1) { fail(tag + 'it did not go off'); return; }
          for (const [c, who] of [[mate, 'the layer\'s mate in the room'], [inRoom, 'the enemy in the room']]) if (alive(c)) fail(tag + who + ' lives'); 
          if (!alive(mate) && mate.pawn.killedBy) fail(tag + 'his own man\'s death is somebody\'s kill'); else piece('in the room: dead; an own man is nobody\'s kill');
          if (!o.reloaded && inRoom.pawn.killedBy !== lay) fail(tag + 'the enemy in the room is not the layer\'s kill'); else piece(o.slayLayer ? 'the layer is dead: still his kill' : 'the enemy in the room is the layer\'s kill');
          if (!o.over && !o.reloaded && PR(lay.slot).kills !== k0 + 1) fail(tag + 'the layer has ' + (PR(lay.slot).kills - k0) + ' kills more, want 1');
          const hp = (c) => (alive(c) ? c.pawn.hp : 0), H = { los: hp(los), corner: hp(corner) };
          if (!(H.los < 30)) fail(tag + 'in line with the door, 320 u away, he has ' + H.los + ' left'); else if (!(H.corner > 60 && H.corner < 100)) fail(tag + 'round the corner he has ' + H.corner + ' left'); else piece('in line with the door ' + H.los + ' left, as far round the corner ' + H.corner);
          if (hp(store) !== 100 || hp(top) !== 100) fail(tag + 'hurt on another level: store ' + hp(store) + ', ground ' + hp(top)); else piece('the bomb store and the ground above: nobody hurt');
          if (!alive(bot1) || !alive(bot2)) fail(tag + 'a bot died in the blast'); else piece('both bots live');
          const s = corner.pawn.shove; if (!s || !(s.v.x * sx < -30) || !(s.v.z > 0)) fail(tag + 'the pressure did not throw the man round the corner down the drive: ' + JSON.stringify(s)); else piece('the pressure throws the living down the drive');
          if (top.pawn.shove || store.pawn.shove) fail(tag + 'thrown on another level');
          const dp = (D().stats.frontPoints.mine || 0) - (o.reloaded ? 0 : pts); if (dp !== (o.over ? 0 : M.POINTS)) fail(tag + dp + ' points');
          const out = D().crews[foe].map((c) => c.spikedUntil - time); if (out.some((v) => v < M.OUT - 1)) fail(tag + 'the mortars over it are out for ' + out);
          if (Math.abs(m.coolAt[own] - time - M.COOL) > 0.5) fail(tag + 'the wait does not start with the blast'); else piece('mortars out, points, the wait starts with the blast');
          if (!o.over && title(top) !== 'CHARGE BLOWN') fail(tag + 'on the ground he reads "' + title(top) + '"');
          if (!bare) {
            const lit = (n) => { const e = ent(n + '_' + tg); return e && (e.lit === true || e.running === true); };
            if (ent('lamp_' + tg).lit !== false || lit('whole') || !lit('wreck') || !lit('smoke') || lit('spark') || lit('fuselight') || ent('fuse_' + tg).playing) fail(tag + 'the room afterwards: lamp ' + ent('lamp_' + tg).lit + ', whole ' + lit('whole') + ', wreck ' + lit('wreck') + ', smoke ' + lit('smoke') + ', spark ' + lit('spark') + ', fuse light ' + lit('fuselight') + ', hiss ' + ent('fuse_' + tg).playing); else piece('the room afterwards: dark, wrecked, smoking');
            const on = new Set(stats.sndLog.filter((q) => q.i === 'StartSound').map((q) => q.n)); for (const n of ['snd', 'ring']) if (!on.has('tw_mine_' + n + '_' + tg)) fail(tag + 'no sound from tw_mine_' + n); if ([...on].some((n) => n.startsWith('tw_mine_') && !n.includes('_' + tg))) fail(tag + 'the wrong half sounds');
          } else { const near = [...byName.entries()].filter(([n]) => /^tw_boom_fx_\d+$/.test(n)).some(([, l]) => Math.hypot(l[0].pos.x - sx * C.AT[0], l[0].pos.y - C.AT[1], l[0].pos.z - C.AT[2]) < 1); if (!near) fail(tag + 'no burst from the pool in a map without tw_mine_blast'); else piece('no entities of its own: the shells\' pool bursts in the room'); }
          stats.sndLog = null;
          for (const c of [...cast.keys()]) cast.delete(c);
          when(time + 1.5, () => { if (!bare) for (let i = 1; ent('near_' + tg + '_' + i); i++) if (ent('near_' + tg + '_' + i).bright === undefined) fail(tag + 'a lamp near by did not gutter'); then({ own }); });
        });
      }, tag + 'the fuse was never lit');
    }, tag + 'no men');
  }
  // a charge with a layer who does what the piece says: vics(lay) = the enemies in the room, lit(lay), then after(lay, vics, what he had before)
  function blast(own, vics, what, after, lit) { const sx = own === 2 ? 1 : -1; let lay, vs;
    poll(() => free(own).length >= 2 && free(5 - own).length >= 4, 40, () => { open(); lay = free(own)[0]; vs = vics(lay); put(lay, at(sx, 1130, -1380)); D().mine.coolAt[own] = 0; D().mine.prog[own] = M.NEED - 1;
      poll(() => D().mine.fuse[own], 6, () => { if (lit) lit(lay); vs.forEach((v, i) => put(v, at(sx, 1120 + 40 * i, -1400))); const q = PR(lay.slot), t1 = D().mine.fuse[own].at; let k0;
        when(t1 - 0.1, () => { k0 = { kills: q.kills, rk: q.rk || 0, rmortar: q.rmortar || 0, mortarKills: q.mortarKills || 0 }; for (const c of [lay, ...vs]) whole(c); });
        when(t1 + 0.1, () => { for (const c of [...cast.keys()]) cast.delete(c); after(lay, vs, k0); }); }, 'charge: ' + what + ': no fuse', 0.02); }, 'charge: ' + what + ': no men'); }
  let done = false, n0 = 0;
  const re = (order) => (next) => run(2, { n: order - 1, reloaded: true, tag: ', script reload ' + order, at5: async (own) => {      // CS2's order of OnActivate and after() is unknown: both
    const left = D().mine.fuse[own].at - time, mem = hooks.reloadCfg.before(); hooks.reloadCfg = null; Instance._next = undefined; await loadScript();
    if (order === 1) hooks.activate(); hooks.reloadCfg.after(mem); if (order === 2) hooks.activate(); nofight = true;
    const f = D().mine.fuse[own]; if (!f || Math.abs(f.at - time - left) > 0.05) fail('charge: the fuse did not outlive a script reload (order ' + order + ')'); else piece('a burning fuse outlives a script reload');
  } }, next);
  const steps = [
    (next) => run(2, {}, () => { n0 = D().mine.n[2]; next(); }),
    (next) => run(3, { slayLayer: true, tag: ', layer killed' }, next),                       // the other half
    (next) => run(2, { n: n0, tag: ', the second of the round' }, () => { piece('a second charge in the same round'); next(); }),
    // the layer stays to hold the room and dies with them. The slots are gone through in order: whoever dies after him must not be credited to a dead body (die: byWhom)
    (next) => blast(2, (lay) => free(3).filter((c) => c.slot > lay.slot).slice(0, 2), 'the layer stays', (lay, vs, k0) => {
      if (alive(lay) || lay.pawn.killedBy) fail('charge: the layer who stayed: ' + (alive(lay) ? 'alive' : 'somebody\'s kill')); else if (vs.some((v) => alive(v) || v.pawn.killedBy !== lay)) fail('charge: the layer died in his own blast, the men after him were killed by ' + vs.map((v) => v.pawn.killedBy ? 'slot ' + v.pawn.killedBy.slot : 'nobody'));
      else if (PR(lay.slot).kills !== k0.kills + 2 || PR(lay.slot).rk !== k0.rk + 2) fail('charge: the dead layer has ' + (PR(lay.slot).kills - k0.kills) + ' kills more, want 2'); else piece('the layer dies in his own blast: both men after him are his kills');
      // the wreck has no charge left to defend
      D().mine.coolAt[2] = time; const w = free(3)[0]; if (!w) { fail('charge: nobody to look at the wreck'); return next(); } put(w, at(1, 1120, -1400));
      when(time + 1, () => { const s = hudText(w, 'tw_prompt_text'); if (s !== 'Keep them out') fail('charge: in the wrecked room its owner reads "' + s + '"'); else piece('prompt in the wrecked room'); next(); });
    }),
    // a rifleman lights it and takes over a mortar while it burns: it is a rifleman's kill
    (next) => blast(3, () => free(2).slice(0, 1), 'he swaps to a mortar', (lay, vs, k0) => { const q = PR(lay.slot);
      if (q.role !== 'mortar') fail('charge: he did not get his mortar'); else if (q.rk !== k0.rk + 1 || vs[0].pawn.killedBy !== lay) fail('charge: the kill of a layer at a mortar is not his');
      else if (q.rmortar !== k0.rmortar || q.mortarKills !== k0.mortarKills) fail('charge: his charge counts as a mortar kill (' + k0.rmortar + ' -> ' + q.rmortar + ', ' + k0.mortarKills + ' -> ' + q.mortarKills + ')'); else piece('the layer serves a mortar by now: no mortar kill'); next();
    }, (lay) => when(time + 2, () => { cast.delete(lay); PR(lay.slot).lastFight = PR(lay.slot).roleSwapAt = -99; say(lay, '!mortar'); })),
    // bots in the doorways when it is lit: they walk (or are put) out of the line of the blast
    (next) => { const b = [free(2, true)[0], free(3, true)[0]]; if (b.some((c) => !c)) { fail('charge: no two bots for the doors'); return next(); }
      const from = [[1280, -1450], [1184, -1140]];
      blast(2, () => [], 'bots in the doors', () => { b.forEach((c, i) => { if (!alive(c) || c.pawn.hp < 60) fail('charge: the bot from the ' + ['south', 'north'][i] + ' door has ' + (alive(c) ? c.pawn.hp : 0) + ' health left'); else piece('a bot in the ' + ['south', 'north'][i] + ' door gets out of the blast'); }); next(); },
        () => { b.forEach((c, i) => { cast.set(c, null); c.pawn.pos = at(1, ...from[i]); c.pawn.shove = undefined; whole(c, 100, 0); });
          when(time + C.FUSE - C.BOT_LAST - 0.2, () => b.forEach((c, i) => { const q = PR(c.slot), d = Math.hypot(c.pawn.pos.x - C.AT[0], c.pawn.pos.y - C.AT[1]); if (d < 260 || q.placed && time - q.placed.t < 7) fail('charge: the bot in the ' + ['south', 'north'][i] + ' door did not walk away: ' + d.toFixed(0) + ' u from the charge'); })); }); },
    (next) => run(2, { n: D().mine.n[2], stop: true, tag: ', round restart' }, () => when(time + 1, () => {      // CS2 starts a new round while a fuse burns
      const n = D().stats.mines; roundRestart(0); for (const c of [...cast.keys()]) cast.delete(c);
      when(time + 0.2, () => { if (D().mine.fuse[2]) fail('charge: the fuse burns on into the new round'); if (!bare && (ent('lamp_ct').lit === false || ent('wreck_ct').lit)) fail('charge: the wreck stands in the new round'); });
      when(time + 12, () => { if (D().stats.mines !== n) fail('charge: it went off in the new round'); else piece('round restart: no fuse, the room is whole'); next(); });
    })),
    re(1), re(2),
    (next) => {                              // the round is decided while it burns: it goes off all the same, no points, the result stays on the screen
      run(3, { over: true, tag: ', round over' }, () => { piece('round over: it goes off, no points'); next(); });
      poll(() => D().mine.fuse[3], 60, () => { D().front.over = true; D().front.overAt = time; }, 'charge: no fuse for the last piece', 0.02);
    },
    () => { done = true; },
  ];
  const step = (i) => when(time + (i ? 3 : 0), () => steps[i](() => step(i + 1)));
  poll(() => time > 12, 20, () => step(0), 'charge: time');
  when(SECONDS - 1, () => { if (!done) fail('charge: never got to the end (' + Object.keys(stats.pieces).length + ' pieces)'); });
}

if (SCEN === 'gas') {
  // a German gas cloud on a British rifleman: he is hurt a little every TICK while in it (credited to the German crewman), sees the tint
  // and is warned; a German in it is not hurt; out of it, no more damage and the tint goes; a man left in it dies of it (a kill for the
  // crewman); the cloud ends after LASTS and its rig is parked again; no gas round before FIRST
  const G = CFG.GAS, D = dbg();
  when(5, () => { for (const team of [2, 3]) for (const c of D.crews[team]) if (time >= c.gasAt) fail('gas: a gas bomb was ready ' + time.toFixed(0) + ' s into the round (FIRST ' + G.FIRST + ')'); });
  poll(() => everyone().find((c) => c.team === 3 && !c.bot && alive(c) && PR(c.slot) && PR(c.slot).deployed && !PR(c.slot).air && PR(c.slot).role === 'infantry'), 40, (victim) => {
    const crew = everyone().find((c) => c.team === 2 && PR(c.slot) && PR(c.slot).role === 'mortar' && PR(c.slot).deployed);
    const friend = everyone().find((c) => c.team === 2 && alive(c) && PR(c.slot) && PR(c.slot).deployed && !PR(c.slot).air && c !== crew);
    if (!crew || !friend) { fail('gas: no German crewman / rifleman'); return; }
    const spot = { x: 0, y: 300, z: groundAt(0, 300) };
    const hold = (c, until) => { for (let tt = time; tt < until; tt += 0.25) when(tt, () => { if (alive(c)) c.pawn.pos = { ...spot }; }); };
    victim.pawn.hp = 100; victim.pawn.armor = 0; victim.god = false; friend.god = false; friend.pawn.hp = 100;
    victim.pawn.pos = { ...spot }; friend.pawn.pos = { ...spot }; victim.gasOnly = true; friend.gasOnly = true;
    when(time + 8, () => { victim.gasOnly = false; friend.gasOnly = false; });
    hold(victim, time + 3); hold(friend, time + 3);
    const h0 = D.stats.gasHits, vp0 = victim.pawn.poison || 0, fp0 = friend.pawn.poison || 0;
    D.gasStart({ team: 2, k: -1, firerSlot: crew.slot, firerGen: PR(crew.slot).gen }, { ...spot, z: spot.z + 8 });
    const rig = D.gas().clouds[0] && D.gas().clouds[0].rig;
    if (opt.gas !== '0' && !rig) fail('gas: the cloud got no rig');
    when(time + 2.9, () => {
      const vg = (victim.pawn.poison || 0) - vp0;
      if (!(vg >= 2 * CFG.GAS.DPS && vg <= 4 * CFG.GAS.DPS)) fail('gas: 3 s in the cloud did ' + vg + ' gas damage (DPS ' + CFG.GAS.DPS + ')');
      else piece('a man in the cloud is hurt');
      if ((friend.pawn.poison || 0) > fp0) fail('gas: a German in a German cloud was gassed (' + ((friend.pawn.poison || 0) - fp0) + ')');
      if (!(D.stats.gasHits > h0)) fail('gas: no hits counted');
      const st = hudState.get(victim.slot);
      if (!(st && st.get('tw_gas.show'))) fail('gas: no tint for the man in the cloud'); else piece('gas tint while in the cloud');
      victim.pawn.pos = { x: spot.x + 1500, y: spot.y, z: groundAt(spot.x + 1500, spot.y) };   // he runs out of it
      const hp = victim.pawn.poison || 0;
      when(time + 1.5, () => {
        if ((victim.pawn.poison || 0) > hp) fail('gas: gassed after leaving the cloud');
        const st2 = hudState.get(victim.slot);
        if (st2 && st2.get('tw_gas.show')) fail('gas: the tint stayed on out of the cloud'); else piece('out of the cloud: no damage, no tint');
        // back in, nearly dead: the cloud kills him, a kill for the crewman
        victim.pawn.hp = 3; const k0 = D.stats.gasKills;
        hold(victim, time + 2);
        when(time + 1.5, () => {
          if (alive(victim)) fail('gas: a man at 3 hp in the cloud for 1.5 s lived');
          else if (victim.pawn.killedBy !== crew) fail('gas: the gas kill was not credited to the crewman');
          else if (D.stats.gasKills !== k0 + 1) fail('gas: gas kill not counted');
          else piece('gas kill credited to the crewman');
        });
      });
    });
    when(time + G.LASTS + 1, () => {
      if (D.gas().clouds.length) fail('gas: the cloud outlived LASTS');
      if (rig && !(Math.abs(rig.p.pos ? rig.p.pos.z - G.PARK_Z : 0) < 1)) fail('gas: the rig was not parked after the cloud');
      else piece('cloud ends, rig parked');
    });
  }, 'gas: no British human rifleman deployed in 40 s', 0.5);
}
if (SCEN === 'weather') {
  // 74_weather: dawn's mist starts thick and pale, burns off to the thin haze and sends no star shells; dusk starts clear and warm,
  // closes in to the night mist and the star shells start once it is dark; night puts the map's own fog back
  const low = opt.fog === 'low', W = low ? CFG.WEATHER.BAND : CFG.WEATHER, D = dbg(), mist = () => (byName.get(low ? 'tw_mist_low' : 'tw_mist') || [])[0], near = (a, b, e) => Math.abs(a - b) <= (e || 0.02);
  let f0 = 0, f1 = 0;
  let g0 = 0; const rigs = () => ENTS.some((e) => e.name === 'tw_gunflash_ct_1');
  const haze = () => { const L = skyHaze.filter((e) => e.valid); return L.length ? L.every((e) => e.lit === false) : undefined; };
  when(3, () => { D.weatherReset(time, 'dawn', time + 4, time + 16); f0 = D.stats.flares; g0 = D.stats.gunFlashes; });
  when(5.5, () => { const m = mist(); if (!m || !m.fog) { fail('weather: dawn sent no fog'); return; }
    if (!near(m.fog.max, W.DAWN.FROM.MAX) || m.fog.end !== W.DAWN.FROM.END || m.fog.c.join() !== W.DAWN.FROM.C.join()) fail('weather: dawn did not start thick ' + JSON.stringify(m.fog));
    else piece('dawn: thick pale mist'); });
  when(12, () => { const m = mist(); if (!(m.fog.max < W.DAWN.FROM.MAX && m.fog.max > W.DAWN.TO.MAX)) fail('weather: dawn mist not burning off at 12 s (' + m.fog.max + ')'); else piece('dawn: mist burning off'); });
  when(22, () => { const m = mist(); if (!near(m.fog.max, W.DAWN.TO.MAX) || m.fog.end !== W.DAWN.TO.END) fail('weather: dawn did not end thin ' + JSON.stringify(m.fog)); else piece('dawn: burnt off'); });
  when(40, () => { if (D.stats.flares !== f0) fail('weather: ' + (D.stats.flares - f0) + ' star shells at dawn'); else piece('dawn: no star shells');
    if (D.stats.gunFlashes !== g0) fail('weather: ' + (D.stats.gunFlashes - g0) + ' distant gun flashes at dawn'); else piece('dawn: no gun flashes');
    D.weatherReset(time, 'dusk', time, time + 16); f1 = D.stats.flares; });
  when(42.5, () => { const m = mist(); if (!near(m.fog.max, W.DUSK.FROM.MAX, 0.04) || m.fog.c[0] <= m.fog.c[2]) fail('weather: dusk did not start clear and warm ' + JSON.stringify(m.fog)); else piece('dusk: clear warm start'); });
  when(55, () => { if (D.stats.flares !== f1) fail('weather: a star shell before dark at dusk'); else piece('dusk: no star shells before dark');
    if (D.stats.gunFlashes !== g0) fail('weather: a gun flash before dark at dusk'); });
  when(60, () => { const m = mist(); if (!near(m.fog.max, W.BASE.MAX) || m.fog.c.join() !== W.BASE.C.join()) fail('weather: dusk did not close in to the night mist ' + JSON.stringify(m.fog)); else piece('dusk: night mist'); });
  when(100, () => { if (!(D.stats.flares > f1)) fail('weather: no star shells after dark at dusk'); else piece('dusk: star shells after dark');
    if (rigs()) { if (!(D.stats.gunFlashes > g0)) fail('weather: no distant gun flashes after dark'); else piece('dusk: gun flashes after dark'); }
    D.weatherReset(time, 'night'); });
  when(104, () => { const m = mist(); if (!near(m.fog.max, W.BASE.MAX) || m.fog.start !== W.BASE.START || m.fog.end !== W.BASE.END) fail('weather: night did not keep the base fog'); else piece('night: base fog');
    if (low && (m.fog.z0 !== W.BASE.Z0 || m.fog.z1 !== W.BASE.Z1 || !near(m.fog.ve, W.BASE.VE))) fail('weather: the ground band was not sent ' + JSON.stringify(m.fog)); else if (low) piece('night: ground band');
    if (!low && m.fog.z0 !== undefined) fail('weather: heights sent to the flat map');
    const h = haze(); if (h === undefined) fail('weather: no env_cubemap_fog in the stand-in world'); else if (h === low) fail('weather: sky haze ' + (h ? 'off' : 'on') + ' with fog=' + (opt.fog || 'tw_mist')); else piece(low ? 'sky haze kept' : 'sky haze off'); });
}
if (SCEN === 'barrage') {
  // the British lead by more than the gap all round: the German guns open after AFTER s (not before), the shells walk along the British
  // fire trench and hurt only British men, the push lets German bots cross and doubles German raid points, then the leash is back;
  // one barrage (COOL), none for the side ahead
  const B = CFG.BARRAGE, D = dbg();
  const gapNow = () => Math.max(B.TRAIL_MIN, Math.round(D.front.limit * B.TRAIL_SHARE));
  for (let tt = 10; tt < 146; tt += 2) when(tt, () => { const F = D.front; if (F.score[3] - F.score[2] < gapNow() + 3) F.score[3] = F.score[2] + gapNow() + 5; });
  when(40, () => { if (D.stats.barrages) fail('barrage: the guns opened before ' + B.AFTER + ' s into the round'); else piece('no barrage in the first minute'); });
  let t0 = 0, blast0, raider, crosser, leash0 = 0, raid0 = 0;
  when(B.AFTER - 2, () => poll(() => D.barrage.side === 2, 20, () => {
    t0 = time;
    const sh = D.shells.filter((s) => s.src === 'barrage');
    if (sh.length !== B.SHELLS) fail('barrage: ' + sh.length + ' shells planned (want ' + B.SHELLS + ')');
    if (sh.some((s) => s.team !== 2 || s.x < 1300 || s.x > 2000)) fail('barrage: a shell off the British fire trench: ' + JSON.stringify(sh.find((s) => s.team !== 2 || s.x < 1300 || s.x > 2000)));
    const ys = sh.map((s) => s.y); if (Math.max(...ys) - Math.min(...ys) < 600) fail('barrage: the shells do not walk along the trench (y spread ' + Math.round(Math.max(...ys) - Math.min(...ys)) + ')');
    piece('German guns open on the British trench');
    blast0 = { ...stats.noCreditBlast };
    // a British bot on the line and a German human raider in the same trench while the shells fall
    const mid = sh[Math.floor(sh.length / 2)];
    const ctb = botsOf(3).find((c) => alive(c) && PR(c.slot) && PR(c.slot).deployed && PR(c.slot).role === 'infantry');
    if (ctb) ctb.pawn.pos = { x: 1649, y: mid.y, z: -52 };
    raider = humansOf(2).find((c) => alive(c) && PR(c.slot) && PR(c.slot).deployed && !PR(c.slot).air && PR(c.slot).role === 'infantry');
    if (raider) raider.pawn.pos = { x: 1649, y: mid.y + 40, z: -52 };
    const end = D.barrage.endAt - time;
    when(time + end + 0.5, () => {
      if (stats.noCreditBlast[2] > blast0[2]) fail('barrage: German men hurt by their own barrage (' + (stats.noCreditBlast[2] - blast0[2]) + ')');
      if (!(stats.noCreditBlast[3] > blast0[3])) fail('barrage: no British man was hit');
      else piece('barrage hit the British trench only');
      if (D.barrage.side || !(D.barrage.pushUntil[2] > time) || D.stats.pushes !== 1) fail('barrage: no push after the barrage');
      else piece('over the top');
      raider = humansOf(2).find((c) => alive(c) && PR(c.slot) && PR(c.slot).deployed && !PR(c.slot).air && PR(c.slot).role === 'infantry');
      if (raider) { raider.god = true; raider.pawn.pos = { x: 1649, y: 64, z: -52 }; raid0 = PR(raider.slot).rraid || 0; }
      crosser = botsOf(2).find((c) => alive(c) && onGround(c) && PR(c.slot) && PR(c.slot).deployed && PR(c.slot).role === 'infantry' && !c.leashUsed);
      if (crosser) { crosser.god = true; crosser.leashUsed = true; crosser.pawn.pos = { x: 0, y: 500, z: 0 }; }
      leash0 = D.stats.botLeash.nml;
    });
    when(time + end + 14, () => {
      if (raider) { const got = (PR(raider.slot).rraid || 0) - raid0; if (got < 2 * B.RAID_MULT) fail('barrage: a raider in the push scored ' + got + ' in 13 s (want ' + 2 * B.RAID_MULT + '+)'); else piece('raids score double in the push'); raider.god = false; }
      if (crosser) {
        if (D.stats.botLeash.nml > leash0) fail('barrage: the leash pulled a German bot out of no man\'s land during the push');
        else piece('German bots cross in the push');
        crosser.god = false;
      }
    });
    when(time + end + B.PUSH + 2, () => {
      if (D.barrage.pushUntil[2] > time) { fail('barrage: the push did not end'); return; }
      leashPiece('nml', () => ({ x: 0, y: 500, z: 0 }));
    });
  }, 'barrage: the German guns did not open within 18 s of ' + B.AFTER + ' s while 15+ behind', 0.25));
  when(146, () => {
    if (D.stats.barrages !== 1) fail('barrage: ' + D.stats.barrages + ' barrages in 146 s (want 1: COOL ' + B.COOL + ' s)');
    if (D.barrage.count[3]) fail('barrage: the side ahead got the guns');
  });
}
if (SCEN === 'front') {
  let raider;
  when(8, () => {
    dbg().weatherReset(time, 'night');                 // the star shell over a raid needs the dark (74_weather holds them at dawn / dusk)
    raider = humansOf(2).find((c) => alive(c) && PR(c.slot) && PR(c.slot).deployed && !PR(c.slot).air && PR(c.slot).role === 'infantry');
    if (!raider) { fail('front: no deployed T human to raid'); return; }
    raider.god = true; raider.pawn.pos = { x: 1649, y: 64, z: -52 };
    if (!dbg().inEnemyWorks(2, raider.pawn.pos)) fail('front: the CT fire trench is not inside the T raid zone');
    if (dbg().inEnemyWorks(3, raider.pawn.pos)) fail('front: a CT man in his own fire trench counts as a raider');
    if (dbg().inEnemyWorks(2, { x: 0, y: 0, z: 0 })) fail('front: open ground counts as a raid');
  });
  when(22, () => {
    if (!raider) return;
    const F = dbg().front, pr = PR(raider.slot);
    if (!(pr.rraid >= 2)) fail('front: a raider 14 s in the enemy trench scored ' + pr.rraid + ' raid points (want 2+)');
    if (!(F.raiders[2] >= 1)) fail('front: the raider is not counted');
    const cts = humansOf(3).filter((c) => PR(c.slot) && !PR(c.slot).air && PR(c.slot).raidWarnAt > 0);
    if (!cts.length) fail('front: no defender was warned of the raider'); else piece('raid scored and defenders warned');
    if (!(dbg().stats.flaresRaid >= 1)) fail('front: no star shell went up over the raider'); else piece('star shell over the raider');
    const killer = humansOf(3).find((c) => alive(c) && !(PR(c.slot) && PR(c.slot).air));
    const stop0 = dbg().stats.frontPoints.stop || 0;
    raider.god = false;
    if (killer) { raider.pawn.hp = 0; die(raider.pawn, killer.pawn, killer.pawn, undefined); if (!((dbg().stats.frontPoints.stop || 0) > stop0)) fail('front: stopping a raider scored nothing'); else piece('raider stopped'); }
  });
  // a British rifleman spikes German mortar 1: 3 s of E at the tube; the German crew cannot fire it until it clears
  let spiker;
  when(26, () => {
    const D = dbg(), pit = D.pitPos(2, 0);
    spiker = humansOf(3).find((c) => alive(c) && PR(c.slot) && PR(c.slot).deployed && PR(c.slot).role === 'infantry' && !PR(c.slot).air);
    if (!spiker || !pit) { fail('front: no CT rifleman or no T pit for the spike'); return; }
    spiker.god = true; spiker.pawn.pos = { x: pit.x + 30, y: pit.y, z: pit.z }; spiker.spiking = time + 4;
  });
  when(31, () => {
    const D = dbg(), c = D.crews[2][0];
    if (!spiker) return;
    if (!(c.spikedUntil > time)) { fail('front: 4 s of E at the tube did not spike it'); return; }
    if (!(D.stats.frontPoints.spike >= CFG.FRONT.SPIKE.POINTS)) fail('front: the spike scored nothing');
    c.loaded = true; c.target = { x: 1649, y: 0 }; c.cooldown = 0;
    if (D.fireMortar(2, 0, c.a >= 0 ? c.a : 0)) fail('front: a spiked mortar fired');
    else piece('mortar spiked and silent');
    c.loaded = false; c.target = null;
  });
  when(40, () => {
    const F = dbg().front; F.score[3] = F.score[2] + 30;   // a lead the mock's scoring rate cannot close in 5 s (an aircraft is 3)
    GameRules.SetRoundRemainingTime(5); piece('clock down to 5 s, British ahead');
  });
  when(52, () => {
    const e = stats.terminations[0];
    if (!e) { fail('front: no TerminateRound at the end of the clock'); return; }
    if (e.reason !== ENUMS.CSRoundEndReason.CTS_WIN) fail('front: clock end reason ' + e.reason + ' with the British ahead');
    if (teamScore[3] !== 1) fail('front: the British round win was not added to the team score');
    if (stats.restarts < 1) fail('front: no new round after TerminateRound');
    const F = stats.frontAtRestart || dbg().front; if (F.score[2] || F.score[3] || F.over) fail('front: the new round did not start from 0 (' + JSON.stringify(F.score) + ')');   // as OnRoundStart left it: a kill since may have scored
    piece('round ended on the clock');
    if ((dbg().flares() || []).some((r) => r.on)) fail('front: a star shell flight survived the round restart');
  });
  when(60, () => { const F = dbg().front; F.score[2] = F.limit; piece('Germans at the limit'); });
  when(75, () => {
    const e = stats.terminations[1];
    if (!e) { fail('front: no TerminateRound at the score limit'); return; }
    if (e.reason !== ENUMS.CSRoundEndReason.TERRORISTS_WIN) fail('front: limit end reason ' + e.reason + ' with the Germans at the limit');
    if (teamScore[2] !== 1) fail('front: the German round win was not added to the team score');
    if (!(dbg().stats.roundEnds.limit >= 1 && dbg().stats.roundEnds.clock >= 1)) fail('front: round ends not counted ' + JSON.stringify(dbg().stats.roundEnds));
    if (!(stats.says || []).some((s) => /win\. British \d+/.test(s))) fail('front: no round report in chat'); else piece('round report in chat');
    piece('round ended at the limit');
  });
  when(SECONDS - 1, () => { if (stats.clockEnds) fail('front: CS2 ended a round on its own clock'); });
}
if (SCEN === 'clock') {
  // CS2's round clock lies (seen in the tools, 24 Dec 2026): it says 0 from the start of a round, or falls to 0 in the middle; the round goes on. Then it runs
  // down honestly from 6 s and the round ends; so does one whose clock lies all the time, on the map's own count.
  const F = () => dbg().front, none = () => { if (F().over || stats.terminations.length) fail('clock: a round ended at ' + Math.round(time) + ' s although time was left'); };
  clockFault = () => 0;
  when(40, () => { none(); if (!(dbg().stats.clockDoubts === 1)) fail('clock: the doubt was not logged once'); piece('0 from the start: the round goes on'); clockFault = null; });
  when(45, () => { none(); clockFault = () => 0; });
  when(50, () => { none(); piece('a fall to 0 in the middle: the round goes on'); clockFault = () => NaN; });
  when(55, () => { none(); piece('no number: the round goes on'); clockFault = null; });
  when(60, () => { F().score[3] = F().score[2] + 60; if (F().score[3] >= F().limit) F().limit = F().score[3] + 50; GameRules.SetRoundRemainingTime(6); });
  when(66, () => { if (stats.terminations.length !== 1) fail('clock: an honest clock did not end the round'); else piece('an honest clock ends the round'); });
  let t0 = 0;
  when(85, () => { ROUNDTIME = 60; GameRules.SetRoundRemainingTime(58); clockFault = () => 0; t0 = time; });
  when(100, () => { if (stats.terminations.length !== 1) fail('clock: the second round ended early'); });
  when(SECONDS - 1, () => { const F2 = F(); const e = F2.results.at(-1); if (stats.terminations.length < 2 || !e || e.byLimit || Math.abs(e.secs - 58) > 2) fail('clock: the map\'s own count did not end the round: ' + JSON.stringify(e)); else piece('the map\'s own count ends the round'); });
}
if (SCEN === 'hudnet') {                   // the net under the HUD: almost no room. A plate shows with all its texts or not at all, nobody is put at a board that cannot show
  const was = new Map(); let shown = 0, tries = 0;
  when(0.5, () => { const C = dbg().CONFIG; C.HUD_PACK_BUDGET = +(opt.net || 3300); C.HUD_PACK_OVER = 0; });
  for (let t = 1; t < SECONDS - 1; t += 1 / 64) when(t, () => {
    const D = dbg();
    for (const c of humansOf()) { const p = PR(c.slot); if (!p) continue;
      for (const g in D.HUD_KIDS) { const r = p.hud.get(g), on = !!(r && r.c.show), k = c.slot + g; if (on && !was.get(k)) { shown++; for (const id of D.HUD_KIDS[g]) { const q = p.hud.get(id); if (q && q.w !== q.t) fail('hudnet: ' + g + ' of slot ' + c.slot + ' came up without "' + q.w + '"'); } } was.set(k, on); }
      const s = p.hud.get('tw_target'); if (p.inSight && !(s && s.c.show)) { p.blind = (p.blind || 0) + 1; if (p.blind > 32) fail('hudnet: slot ' + c.slot + ' is at the plotting board and sees none'); } else p.blind = 0; } });
  when(SECONDS - 0.5, () => { const S = dbg().stats; tries = S.hudHeld; if (!tries) fail('hudnet: nothing was ever left out, the scenario proves nothing'); if (!shown) fail('hudnet: no plate ever came up'); if (!S.hudRefused) fail('hudnet: nobody was ever kept from the board'); piece('hudnet: ' + (shown ? 'plates came up whole' : '')); });
}
if (opt.joins) {                          // people come and go for as long as the run lasts (create/test/hud64.mjs)
  const free = [];
  for (let t = 15; t < SECONDS - 5; t += +opt.joins) when(t, () => {
    const l = everyone().filter((c) => !c.bot); if (!l.length) return;
    for (let k = 0; k < 1 + Math.floor(rnd() * 2); k++) { const c = l.splice(Math.floor(rnd() * l.length), 1)[0]; if (c) { free.push([c.slot, c.team >= 2 ? c.team : 2 + Math.floor(rnd() * 2)]); disconnect(c, 'joins'); } }
    const m = l[Math.floor(rnd() * l.length)], r = rnd(); if (m && r < 0.5) { switchTeam(m, r < 0.3 && m.team >= 2 ? 5 - m.team : 1); const s = m.slot; when(time + 25, () => { if (ctls[s] === m && m.team < 2) switchTeam(m, 2 + Math.floor(rnd() * 2)); }); }
    when(time + 1 + rnd() * 2, () => { while (free.length) { const [s, team] = free.splice(Math.floor(rnd() * free.length), 1)[0]; if (!ctls[s]) connect(s, team, false); } });
  });
}
if (SCEN === 'churn') {
  when(1, () => forceAir(4));
  let next = 20;
  const ev = () => {
    const D = dbg(), list = everyone(), pick = (l) => l[Math.floor(rnd() * l.length)];
    const pilots = flying(), sight = crewInSight(), carriers = list.filter((c) => PR(c.slot) && PR(c.slot).carrying);
    const loaders = list.filter((c) => D.shells.some((s) => s.loaderSlot === c.slot || s.firerSlot === c.slot));
    const kinds = [['pilot-air', pilots], ['sight', sight], ['carrying', carriers], ['shell-in-flight', loaders], ['any', list]];
    const [why, pool] = kinds[Math.floor(rnd() * kinds.length)];
    const c = pool.length ? pick(pool) : pick(list); if (!c) return;
    const r = rnd();
    if (r < 0.4) {
      const slot = c.slot, team = c.team, ac = PR(slot) && PR(slot).air ? PR(slot).air.ac : undefined;
      disconnect(c, why);
      if (ac) {
        tickOnce();
        if (ac.pilot === slot) fail('a pilot who disconnected mid-air still holds his aircraft');
        if (ac.pilot === -1 && Math.hypot(ac.ent.pos.x - ac.park.x, ac.ent.pos.y - ac.park.y, ac.ent.pos.z - ac.park.z) > 1) fail('the aircraft of a pilot who disconnected was not taken home');
        const eng = one('tw_plane_eng_' + ac.ent.name.slice(9)); if (ac.pilot === -1 && eng && eng.playing) fail('engine sound left playing after the pilot disconnected');     // (another pilot may have taken the freed aircraft in the same tick)
        piece('pilot disconnects mid-air');
      }
      when(time + 1 + rnd() * 3, () => {
        if (ctls[slot]) return;
        // the engine may still hold the last player's HUD overrides for the slot: a marker stands for them; the newcomer's first
        // think must have reset the slot (ResetForPlayer clears it)
        let st = hudState.get(slot); if (!st) hudState.set(slot, st = new Map()); st.set('tw_fly.stale', true);
        const n = connect(slot, rnd() < 0.5 ? team : 5 - team, rnd() < 0.3); n.fresh = true; piece('slot reused');
        tickOnce(); tickOnce();
        const st2 = hudState.get(slot); if (st2 && st2.get('tw_fly.stale')) fail('slot reuse: the newcomer in slot ' + slot + ' kept the last player HUD');
      });
    } else if (r < 0.7) { switchTeam(c, 5 - c.team); piece('team switch (' + why + ')'); }
    else if (r < 0.85) { const dead = c.pawn.hp <= 0; switchTeam(c, 1); piece(dead ? 'spectate while dead' : 'spectate'); const slot = c.slot; when(time + 3, () => { if (ctls[slot] === c) switchTeam(c, 2 + Math.floor(rnd() * 2)); }); }
    else { c.pawn.TakeDamage({ damage: 500, damageTypes: DT.GENERIC, attacker: c.pawn }); switchTeam(c, 5 - c.team); piece('team switch while dead'); }
  };
  for (let t = next; t < SECONDS - 5; t += 2.5) when(t, ev);
  // slot reuse: the newcomer must not inherit the HUD classes of the last player
  when(SECONDS - 4, () => { for (const c of everyone()) if (c.fresh && !c.bot) { const s = hudState.get(c.slot); if (s && s.get('tw_fly.show') && !(PR(c.slot) && PR(c.slot).air)) fail('slot reuse: newcomer ' + c.slot + ' sees the last player\'s cockpit'); } });
}
if (SCEN === 'crew') {
  when(30, () => {
    const D = dbg();
    // (a) world damage (a fall, a trigger) to a crewman at his tube: blocked and logged
    const crew = everyone().filter((c) => alive(c) && PR(c.slot) && PR(c.slot).role === 'mortar' && PR(c.slot).deployed && PR(c.slot).crew >= 0);
    if (!crew.length) { fail('crew scenario: no deployed crew'); return; }
    const c = crew[0], hp0 = c.pawn.hp, b0 = stats.blocked || 0;
    const pit = D.pitPos(c.team, PR(c.slot).crew); c.pawn.pos = { x: pit.x + 60, y: pit.y, z: pit.z };
    c.pawn.TakeDamage({ damage: 60, damageTypes: DT.FALL });
    if (c.pawn.hp !== hp0 || (stats.blocked || 0) !== b0 + 1) fail('world damage to a crewman at his tube was not blocked');
    if (!stats.msgs.some((x) => x.startsWith('[tw] blocked') && x.includes('mortar pit'))) fail('no "[tw] blocked" console line for the crewman');
    piece('world damage at the pit blocked');
    // (b) his own crew's shell on his own pit: nobody on his side is hurt
    const before = everyone().filter((q) => q.team === c.team && alive(q)).map((q) => q.pawn.hp);
    const k = PR(c.slot).crew, cr = D.crews[c.team][k];
    cr.loaded = true; cr.target = { x: pit.x, y: pit.y }; cr.cooldown = 0; cr.loader = c.slot; cr.loaderGen = PR(c.slot).gen;
    if (!D.fireMortar(c.team, k, c.slot)) fail('fireMortar refused a loaded, targeted tube');
    const sh = D.shells[D.shells.length - 1]; sh.x = pit.x; sh.y = pit.y; sh.t = time;
    tickOnce();
    const after = everyone().filter((q) => q.team === c.team && alive(q)).map((q) => q.pawn.hp);
    if (before.length !== after.length || before.some((h, i) => after[i] < h)) fail('a crew\'s own shell hurt its own side');
    piece('own shell on own pit: no harm');
  });
  when(45, () => {
    // (c) an enemy shell on a crew: the kill goes to the enemy firer, and "[tw] crew death" says what killed him
    const D = dbg();
    const victims = everyone().filter((c) => onGround(c) && PR(c.slot) && PR(c.slot).role === 'mortar' && PR(c.slot).crew >= 0);
    const v = victims[0]; if (!v) { fail('crew scenario: no crew to shell'); return; }
    const enemyCrew = everyone().filter((c) => c.team !== v.team && alive(c) && PR(c.slot) && PR(c.slot).role === 'mortar' && PR(c.slot).crew >= 0);
    // a firer whose crew has a mate (for the loader piece), when one exists
    const paired = (c) => { const cr = D.crews[c.team][PR(c.slot).crew]; return cr.a >= 0 && cr.b >= 0 && PR(cr.a) && PR(cr.b); };
    enemyCrew.sort((x, y) => paired(y) - paired(x));
    const f = enemyCrew[0]; if (!f) { fail('crew scenario: no enemy crew'); return; }
    const k0 = stats.killsTeam[f.team];
    v.pawn.hp = 40; v.pawn.armor = 0;
    D.impact({ team: f.team, k: PR(f.slot).crew, firerSlot: f.slot, firerGen: PR(f.slot).gen, loaderSlot: -1, src: 'mortar', x: v.pawn.pos.x, y: v.pawn.pos.y, z: v.pawn.pos.z });
    if (v.pawn.hp > 0) fail('a direct mortar hit did not kill a 40-hp crewman');
    else if (v.pawn.killedBy !== f) fail('mortar kill not credited to the enemy firer (' + (v.pawn.killedBy ? 'slot ' + v.pawn.killedBy.slot : 'nobody') + ')');
    if (!stats.msgs.some((x) => x.startsWith('[tw] crew death'))) fail('no "[tw] crew death" console line');
    piece('enemy shell kills a crewman (credited, logged)');
    // (d) loader assist: loader and firer differ, the victim has armour: the loader lands at least 41 health damage
    const tgt = everyone().find((c) => c.team !== f.team && onGround(c) && c !== v);
    const mates = D.crews[f.team][PR(f.slot).crew];
    let ls = mates.a === f.slot ? mates.b : mates.a;
    if (!(ls >= 0)) { const ok = (c) => c.team === f.team && c !== f && alive(c) && PR(c.slot); const o = everyone().find((c) => ok(c) && PR(c.slot).role === 'mortar') || everyone().find(ok); ls = o ? o.slot : -1; }   // no crewmate this seed: a team-mate stands in as the loader
    if (tgt && ls >= 0 && PR(ls)) {
      tgt.pawn.hp = 100; tgt.pawn.armor = 100; tgt.pawn.dmgBy = new Map();
      const a0 = stats.assists;
      D.impact({ team: f.team, k: PR(f.slot).crew, firerSlot: f.slot, firerGen: PR(f.slot).gen, loaderSlot: ls, loaderGen: PR(ls).gen, src: 'mortar', x: tgt.pawn.pos.x, y: tgt.pawn.pos.y, z: tgt.pawn.pos.z });
      const fromLoader = tgt.pawn.dmgBy.get(ctls[ls]) || 0;
      if (fromLoader < 41) fail('the loader\'s share was ' + fromLoader + ' health damage through armour (assist needs 41)');
      if (tgt.pawn.hp <= 0 && stats.assists === a0) fail('a mortar kill with a loader gave no assist');
      piece('loader assist share (' + fromLoader + ' hp through armour)');
    } else fail('crew scenario: no loader for the assist piece');
    // (e) the firer changes sides before the shell lands: no kill credited to him (or to his new side)
    const g = enemyCrew[1] || f, gslot = g.slot, ggen = PR(gslot).gen, gteam = g.team;
    const w = everyone().find((c) => c.team !== gteam && onGround(c));
    if (w) {
      switchTeam(g, 5 - gteam);
      w.pawn.hp = 30; w.pawn.armor = 0;
      D.impact({ team: gteam, k: 0, firerSlot: gslot, firerGen: ggen, loaderSlot: -1, src: 'mortar', x: w.pawn.pos.x, y: w.pawn.pos.y, z: w.pawn.pos.z });
      piece('firer switched sides before impact');           // die() fails on a team kill credit
    }
  });
  when(60, () => {
    // (f) damage in the first tick of a round, before the points are read: no script error
    roundRestart(1);
    const c = everyone().find((q) => alive(q) && PR(q.slot) && PR(q.slot).role === 'mortar');
    if (c) { c.pawn.TakeDamage({ damage: 5, damageTypes: DT.FALL }); piece('damage before the first think of a round'); }
  });
  when(80, () => {
    // (g) a prop grinding a crewman at his tube (or a pilot) every tick: every hit is blocked, and the console gets a line now and then,
    //     not one per tick (64 players x 64 ticks of "[tw] blocked" would be the server's whole console)
    const D = dbg();
    const c = everyone().find((q) => alive(q) && PR(q.slot) && PR(q.slot).role === 'mortar' && PR(q.slot).deployed && PR(q.slot).crew >= 0);
    if (!c) { fail('crew scenario: no deployed crew for the flood piece'); return; }
    const pit = D.pitPos(c.team, PR(c.slot).crew), tag = '(slot ' + c.slot + ',';
    const count = () => stats.msgs.filter((x) => x.startsWith('[tw] blocked') && x.includes(tag)).length;
    const n0 = count(), b0 = D.stats.blocked;
    for (let i = 0; i < 64; i++) { c.pawn.pos = { x: pit.x + 60, y: pit.y, z: pit.z }; c.pawn.TakeDamage({ damage: 3, damageTypes: DT.CRUSH }); tickOnce(); }
    const lines = count() - n0;
    if (D.stats.blocked - b0 < 60) fail('flood piece: only ' + (D.stats.blocked - b0) + ' of 64 grinding hits were blocked');
    if (lines > 2) fail('the damage guard printed ' + lines + ' "[tw] blocked" lines for one crewman in one second');
    piece('grinding damage at the pit: ' + lines + ' console line(s) for 64 blocked hits');
  });
  when(90, () => { if (!stats.msgs.some((x) => x.startsWith('[tw] crew death'))) fail('crew scenario: no crew death logged'); });
}
if (SCEN === 'air') {
  when(1, () => forceAir(10));
  when(0.5, () => {                       // every aircraft's hub, read from the pitched pose (planeCheck holds them to 0.1 u all along)
    const l = [2, 3].flatMap((t) => dbg().points.aircraft[t]); if (l.length !== 10 || l.some((a) => !a.hub)) fail('air: an aircraft without an airscrew');
    if (opt.planes !== 'old' && l.some((a) => Math.abs(a.parkAng.pitch + 16.5) > 4)) fail('air: an aircraft parked level');
  });
  when(20, () => {                        // the first-person view stands at the pilot's eye of each side (planes.json "eye"); one pilot of each side is put into it for a tick, whatever he has chosen
    for (const team of [2, 3]) {
      const c = flying().find((q) => !q.bot && q.team === team), a = c && PR(c.slot).air; if (!a) { fail('air: nobody of side ' + team + ' flies for the first-person view'); continue; }
      const was = a.view; a.view = 'cockpit'; tickOnce(); const b = PR(c.slot) && PR(c.slot).air; if (b !== a) { fail('air: the pilot of the first-person check came down'); continue; }
      const P = PLANES[team === 2 ? 't' : 'ct'], e = a.ac.ent, w = bodyPoint([e.pos.x, e.pos.y, e.pos.z], [e.ang.pitch, e.ang.yaw, e.ang.roll], P.eye), d = Math.hypot(a.camPos.x - w[0], a.camPos.y - w[1], a.camPos.z - w[2]); a.view = was;
      if (d > 0.1) fail('the first-person eye of side ' + team + ' is ' + d.toFixed(1) + ' u from the pilot\'s'); else piece('first-person eye of ' + (team === 2 ? 'the Dr.I' : 'the SPAD'));
    }
  });
  when(SECONDS - 2, () => { if (opt.planes === 'old') { if (stats.propModels) fail('an airscrew changed its model in a map without the blurred one'); return; }
    for (const k of ['blurred airscrew in flight', 'rounds from gun 1 of the Dr.I', 'rounds from gun 2 of the Dr.I', 'rounds from gun 1 of the SPAD', 'blurred airscrew at its own rate', 'gun or sight trace past the own airscrew', 'first-person eye of the Dr.I', 'first-person eye of the SPAD']) if (!stats.pieces[k]) fail('air: never seen: ' + k); });
  when(25, () => {
    const pl = flying(); if (pl.length < 3) { fail('air scenario: fewer than 3 flying'); return; }
    // (a) AFK pilot: no keys, no look for AFK.PILOT seconds: home, infantry, in the trench
    const c = pl[0]; c.afk = true; c.afkSlot = c.slot; const afkFrom = time; c.pawn.eye = { pitch: 0, yaw: 0, roll: 0 };
    // he may be shot down while AFK and fly again (a new sortie restarts the clock): wait for the script to take him home
    const poll = () => {
      const pr = PR(c.slot);
      if (dbg().stats.afk > 0) {
        if (pr && pr.air) fail('the AFK pilot was counted as taken home but is still flying');
        else if (pr && pr.role !== 'infantry') fail('an AFK pilot was not made infantry');
        for (const team of [2, 3]) for (const ac of dbg().points.aircraft[team]) if (ac.pilot === c.slot) fail('the AFK pilot\'s aircraft was not freed');
        c.afk = false; piece('AFK pilot taken home'); return;
      }
      if (pr && pr.air && time - Math.max(afkFrom, pr.air.since ?? afkFrom) > CFG.AFK.PILOT + 3) fail('an AFK pilot was still flying ' + (CFG.AFK.PILOT + 3) + ' s into an AFK sortie');
      when(time + 2, poll);
    };
    when(time + 2, poll);
    // (b) his uniform is to be decided again while he flies: no SetModel on the shrunk pawn (the mock's SetModel fails on it)
    pl[1].pawn.model = STOCK; PR(pl[1].slot).uniformDone = false; tickOnce(); tickOnce(); piece('no uniform change while flying');
    // (c) !infantry while flying: waits for the next deploy, he keeps flying
    say(pl[2], '!infantry');
    if (!PR(pl[2].slot).air) fail('!infantry in the air took the pilot out at once (should wait for the next deploy)');
    else piece('role change in the air deferred');
    const p2 = pl[2];
    when(time + 1, () => { const e = everyone().find((q) => q.team !== p2.team && alive(q)); if (alive(p2) && e) p2.pawn.TakeDamage({ damage: 999, damageTypes: DT.BULLET, attacker: e.pawn }); });
    when(time + 5, () => { const pr = PR(p2.slot); if (pr && pr.role !== 'infantry') fail('after !infantry and a death the pilot came back as ' + pr.role); else piece('next deploy applies the role'); });
  });
  when(40, () => {
    // (d) crash credit: an enemy hits a plane, the plane crashes: the hitter gets the kill; if the hitter left, nobody does
    const pl = flying().filter((c) => !c.afk); if (pl.length < 2) { fail('air scenario: not enough pilots for the crash pieces'); return; }
    for (const [i, leave] of [[0, false], [1, true]]) {
      const v = pl[i], a = PR(v.slot).air, hitter = everyone().find((c) => c.team !== v.team && alive(c) && !c.bot && !(PR(c.slot) && PR(c.slot).air));
      if (!hitter) continue;
      v.pawn.hp = 100; v.pawn.killedBy = undefined;                // a pilot already shot up died of this very bullet (a fair credit: seed-dependent false failure, 1 Dec 2026)
      hooks.bullet({ weapon: new Weapon('weapon_awp', hitter.pawn), position: { ...a.pos }, hitEntity: a.ac.ent });
      const k0 = stats.killsTeam[hitter.team];
      if (leave) { disconnect(hitter, 'hitter left'); connect(hitter.slot, hitter.team, false); }
      a.pos = { x: a.pos.x, y: a.pos.y, z: groundAt(a.pos.x, a.pos.y) + 5 }; a.f = { x: 0.5, y: 0, z: -0.866 };   // into the ground (a 60-degree dive: the flight never points straight down)
      const under = everyone().find((q) => q.team === hitter.team && onGround(q) && q !== hitter);
      if (under) { under.pawn.pos = { x: a.pos.x + 40, y: a.pos.y, z: a.pos.z - 5 }; under.pawn.hp = 20; under.pawn.armor = 0; }   // the wreck lands on him
      tickOnce();
      if (PR(v.slot) && PR(v.slot).air) fail('a plane flown into the ground did not crash');
      if (!leave && v.pawn.killedBy !== hitter) fail('crash kill not credited to the last enemy who hit the plane (' + (v.pawn.killedBy ? 'slot ' + v.pawn.killedBy.slot : 'nobody') + ')');
      if (leave && v.pawn.killedBy && v.pawn.killedBy.slot === hitter.slot) fail('crash kill credited to a slot whose player had left');
      piece(leave ? 'crash credit refused (hitter left)' : 'crash credit to the hitter');
    }
  });
  when(50, () => {
    // (e) two players ask for the last free aircraft in the briefing room: one gets it
    const D = dbg(), team = 2, acs = D.points.aircraft[team];
    const free = acs.filter((a) => a.pilot < 0);
    const lobby = humansOf(team).filter((c) => alive(c) && PR(c.slot) && !PR(c.slot).deployed && PR(c.slot).role !== 'air');
    if (free.length && lobby.length >= 2) { for (const c of lobby.slice(0, 2)) say(c, '!air'); piece('two ask for the last aircraft'); }
  });
  when(SECONDS - 2, () => { if (!stats.pieces['AFK pilot taken home']) fail('air scenario: the AFK piece did not run'); });
}
if (SCEN === 'reload') {
  when(1, () => forceAir(5));
  for (const t of [40, 80]) when(t, async () => {
    const D0 = dbg(), fly0 = flying().length, kills0 = D0.roundKills, unl0 = [...D0.unlocked], sc0 = JSON.stringify(D0.front.score);
    const parks = {}; for (const team of [2, 3]) for (const a of D0.points.aircraft[team]) parks[a.ent.name] = { ...a.park };
    if (!hooks.reloadCfg || !hooks.reloadCfg.before) { fail('the script registers no OnScriptReload before()'); return; }
    const mem = hooks.reloadCfg.before();
    hooks.reloadCfg = null; Instance._next = undefined;
    await loadScript();
    if (!hooks.reloadCfg || !hooks.reloadCfg.after) { fail('the reloaded script has no OnScriptReload after()'); return; }
    hooks.reloadCfg.after(mem);
    const D = dbg();
    if (D === D0) fail('reload did not create a new module state');
    if (D.roundKills !== kills0) fail('round kill count not carried over a reload');
    if ([...D.unlocked].join() !== unl0.join()) fail('unlocks not carried over a reload');
    if (JSON.stringify(D.front.score) !== sc0) fail('front score not carried over a reload: ' + sc0 + ' -> ' + JSON.stringify(D.front.score));
    tickOnce(); tickOnce();
    for (const team of [2, 3]) for (const a of D.points.aircraft[team]) {
      const pk = parks[a.ent.name]; if (!pk) continue;
      if (Math.hypot(a.park.x - pk.x, a.park.y - pk.y, a.park.z - pk.z) > 1) fail('aircraft ' + a.ent.name + ' park moved over a reload (read mid-air)');
      if (a.pilot < 0 && Math.hypot(a.ent.pos.x - pk.x, a.ent.pos.y - pk.y, a.ent.pos.z - pk.z) > 1) fail('aircraft ' + a.ent.name + ' left where the old script flew it');
    }
    for (const c of everyone()) if (c.pawn.hp > 0 && !(PR(c.slot) && PR(c.slot).air) && (c.pawn.scale !== 1 || (c.pawn.cam && c.pawn.cam.mode !== CAM.DISABLED))) fail('a pawn left shrunk / on a camera after a reload');
    piece('script reload with ' + fly0 + ' flying');
  });
  when(SECONDS - 2, () => { if ((dbg().stats.reloads || 0) < 2) fail('reload scenario: the reload counter did not carry (' + dbg().stats.reloads + ')'); });
}
if (SCEN === 'edge') {
  when(20, () => {
    // (a) rifleman <-> mortar crew in the same life (skink52, 1 Dec 2026): at once, "/" like "!", no new armour or rounds, not under fire,
    // not twice within the cooldown; air only after a death
    const c = everyone().find((q) => !q.bot && onGround(q) && PR(q.slot).role === 'infantry' && PR(q.slot).deployed);
    if (!c) { fail('edge: no deployed infantry'); return; }
    const pr = PR(c.slot), pos = { ...c.pawn.pos };
    const freeSeat = dbg().crews[c.team].find((k) => k.a < 0 || k.b < 0);
    if (!freeSeat) {                                             // every seat manned: free one (a mortar man goes back to the line)
      const q = [...dbg().players.values()].find((z) => z.team === c.team && z.role === 'mortar' && z.slot !== c.slot);
      const k = dbg().crews[c.team][q.crew]; if (k.a === q.slot) k.a = -1; else k.b = -1; q.crew = -1; q.seat = ''; q.role = 'infantry';
    }
    c.pawn.armor = 3; pr.lastFight = -99; pr.roleSwapAt = -99;
    const rifle = c.pawn.weapons.find((w) => w.n === CFG.INF_RIFLE[c.team]); if (rifle) rifle.clip = 2;
    pr.lastFight = time; say(c, '!mortar');
    if (pr.role !== 'infantry' || Math.hypot(c.pawn.pos.x - pos.x, c.pawn.pos.y - pos.y) > 1) fail('!mortar under fire was not refused'); else piece('role swap refused under fire');
    pr.lastFight = -99; say(c, '!mortar');
    if (pr.role !== 'mortar' || pr.crew < 0) fail('!mortar in the field did not swap (role ' + pr.role + ')');
    else if (Math.hypot(c.pawn.pos.x - pos.x, c.pawn.pos.y - pos.y) < 500) fail('!mortar did not move the player to the pit');
    else if (c.pawn.armor !== 3) fail('!mortar gave fresh armour'); else piece('rifleman -> mortar in one life');
    say(c, '!infantry'); if (pr.role !== 'mortar') fail('the swap cooldown did not hold'); else piece('role swap cooldown');
    pr.roleSwapAt = -99; say(c, '!infantry');
    const back = c.pawn.weapons.find((w) => w.n === CFG.INF_RIFLE[c.team]);
    if (pr.role !== 'infantry' || pr.crew >= 0) fail('!infantry from the pit did not swap');
    else if (dbg().crews[c.team].some((k) => k.a === c.slot || k.b === c.slot)) fail('the swap back left the crew seat taken');
    else if (rifle && (!back || back.clip !== 2)) fail('the swap back refilled the rifle (clip ' + (back && back.clip) + ')');
    else if (c.pawn.armor > 3) fail('the swap back gave armour'); else piece('mortar -> rifleman in one life');
    const pos2 = { ...c.pawn.pos };
    say(c, '!air');
    if (pr.role !== 'infantry' || Math.hypot(c.pawn.pos.x - pos2.x, c.pawn.pos.y - pos2.y) > 1) fail('!air in the field did not wait for a death'); else piece('air only after a death');
    pr.pref = 'mortar';
    c.pawn.TakeDamage({ damage: 999, damageTypes: DT.BULLET });
    when(time + 6, () => { const q = PR(c.slot); if (q && q.role !== 'mortar' && dbg().crews[c.team].some((k) => k.a < 0 || k.b < 0)) fail('the preferred role was not applied at the next deploy'); else piece('deferred role applied'); });
    // (b) his uniform is to be decided again in the field: nothing until the next spawn (the mock fails SetModel after the kit was issued);
    // !uniform is gone (22 Dec 2026): the words do nothing
    const u = everyone().find((q) => !q.bot && onGround(q) && q !== c); if (u) { u.pawn.model = STOCK; PR(u.slot).uniformDone = false; say(u, '!uniform'); tickOnce(); tickOnce(); piece('no uniform change in the field'); }
    // (c) !pos: the radar square agrees with out/radar_region.json (the overview the radar picture was made for)
    for (const [x, y] of [[0, 0], [-4299, 4699], [4301, -3901], [1649, -2752], [-9000, 0], [0, 4800]]) {
      c.pawn.pos = { x, y, z: 0 }; stats.says = [];
      say(c, '!pos');
      const col = Math.floor((x - RADAR.x0) / RADAR.span * 16), row = Math.floor((RADAR.y0 - y) / RADAR.span * 16);
      const want = col >= 0 && col < 16 && row >= 0 && row < 16 ? String.fromCharCode(65 + col) + (row + 1) : 'off the map';
      const got = (stats.says || []).join(' ');
      if (!got.includes('radar square ' + want)) fail('!pos at ' + x + ',' + y + ' said "' + got + '", the radar says ' + want);
    }
    c.pawn.pos = pos; piece('!pos radar squares');
    // (d) chat from a spectator / no team
    const s = everyone().find((q) => !q.bot && q !== c && q !== u); if (s) { switchTeam(s, 1); for (const txt of ['!mortar', '!air', '!roles', '!pos', '!swap']) say(s, txt); piece('chat from a spectator'); }
    if (s) when(time + 1, () => {
      const st = hudState.get(s.slot);
      if (ctls[s.slot] === s && s.team === 1 && st && (st.get('tw_status.show') || st.get('tw_brief.show'))) fail('a spectator kept the role card / orders sheet on screen (slot ' + s.slot + ')');
      else piece('spectator: no role card');
    });
    // (g) a player name with ; and " in it: !pos puts the name in a "say" server command (a ; there runs whatever follows it)
    const e = everyone().find((q) => !q.bot && alive(q) && q !== s);
    if (e) { const nm = e.GetPlayerName; e.GetPlayerName = () => 'Tommy";quit;"'; say(e, '!pos'); e.GetPlayerName = nm; piece('!pos with ; and " in the name'); }
    when(time + 2, briefingSpectate);              // after (d): the t=8 piece runs late and could otherwise hand (d) this piece's man
  });
  const briefingSpectate = () => {
    // (h) spectating from the briefing room: the orders sheet must not stay up over the spectator view
    const h = everyone().find((q) => !q.bot && !q.god && onGround(q) && PR(q.slot) && PR(q.slot).deployed && PR(q.slot).role === 'infantry' && q.team >= 2);   // (a crewman at his pit would be guarded)
    if (!h) { fail('edge: no human to send to the briefing room'); return; }
    h.pawn.TakeDamage({ damage: 999, damageTypes: DT.BULLET });
    when(time + 2.4, () => {
      const pr = PR(h.slot);
      if (!alive(h) || !pr || pr.deployed) { fail('edge: the briefing-room spectator piece found him out of the briefing room (alive ' + alive(h) + ', deployed ' + (pr && pr.deployed) + ', hp ' + h.pawn.hp + ', team ' + h.team + ', spawned ' + h.pawn.spawnedAt + ', now ' + time + ')'); return; }
      const st0 = hudState.get(h.slot); if (!st0 || !st0.get('tw_brief.show')) { fail('edge: the orders sheet was not up in the briefing room'); return; }
      switchTeam(h, 1);
      for (let i = 0; i < 64; i++) tickOnce();
      const st = hudState.get(h.slot);
      if (st && st.get('tw_brief.show')) fail('spectating from the briefing room left the orders sheet up (slot ' + h.slot + ')');
      else piece('spectate from the briefing room: orders sheet down');
    });
  };
  when(8, () => {
    // (e) the bot leash never sends a bot to a post beside a still-closed blocker: the picker 300 times per side, then bots for real
    for (const team of [2, 3]) for (let i = 0; i < 300; i++) {
      const s = D_pick(team); if (!s) continue;
      for (const L of ['undergroundopen', 'woodsopen'].flatMap((n) => byName.get(n) || []).filter((e) => e.valid))
        if (Math.hypot(s.pos.x - L.pos.x, s.pos.y - L.pos.y) < CFG.BOTS.LEASH_AVOID) { fail('the leash picked a post ' + Math.round(Math.hypot(s.pos.x - L.pos.x, s.pos.y - L.pos.y)) + ' u from the ' + L.name + ' blocker'); break; }
    }
    const D = dbg(), locks = ['undergroundopen', 'woodsopen'].flatMap((n) => byName.get(n) || []).filter((e) => e.valid);
    const bots = everyone().filter((c) => c.bot && onGround(c));
    for (const L of locks) for (const b of bots.slice(0, 3)) {
      if (b.team !== (L.pos.x < 0 ? 2 : 3)) continue;
      b.pawn.pos = { x: L.pos.x + 30, y: L.pos.y + 30, z: L.pos.z }; const life = b.pawn.spawnedAt;
      for (let i = 0; i < 64 * 4; i++) tickOnce();
      if (b.pawn.spawnedAt !== life || b.pawn.hp <= 0) continue;  // died and deployed again meanwhile: not the leash's doing
      const d = Math.hypot(b.pawn.pos.x - L.pos.x, b.pawn.pos.y - L.pos.y);
      if (dbg().unlocked.has(L.name)) continue;                 // opened meanwhile (kills): no leash there any more, by design
      if (d < CFG.BOTS.LEASH_AVOID) fail('the leash left a bot ' + Math.round(d) + ' u from the ' + L.name + ' blocker');
      else piece('leash away from the blocker');
    }
  });
  when(40, () => {
    // (f) a long hitch (1 s in one tick) and a think scheduled late: nothing non-finite
    time += 1.0; piece('1 s hitch');
  });
}

// ------------------------------------------------------------------ mortar pace, gas, aircraft against aircraft, pilot's view (24 Dec 2026)
const hudText = (c, id) => { for (const h of hudList) { const x = h.pk.text.get(c.slot); if (x && x.get(id)) return x.get(id); } return ''; };
const slay = (c) => { const e = everyone().find((q) => q.team === 5 - c.team && alive(q)); c.god = false; c.pawn.TakeDamage({ damage: 9999, damageTypes: DT.BULLET, attacker: e && e.pawn }); if (alive(c)) fail(SCEN + ': slot ' + c.slot + ' could not be killed'); };   // by an enemy: anything else is blocked at a tube and in the air
// everybody a rifleman, then the men this scenario needs; nobody changes role by chance
function sort(asks) {
  for (const k of ['MORTAR_CHANCE', 'ROTATE_CHANCE', 'AIR_CHANCE']) CFG[k] = 0;
  for (const c of humansOf()) say(c, '!infantry');
  const h = { 2: humansOf(2), 3: humansOf(3) }, got = [];
  for (const [team, role] of asks) { const c = h[team].shift(); say(c, '!' + role); c.god = true; got.push(c); }
  return got;
}
if (SCEN === 'cadence') {
  // how often a tube fires when its men are quick (0.3 s a key, 220 u/s on foot, target kept): a German alone, two British together
  const D = dbg(), REACT = 0.3, posOf = (n) => one(n).pos, log = { one: [], two: [] }; let solo, pair;
  when(1, () => { const g = sort([[2, 'mortar'], [3, 'mortar'], [3, 'mortar']]); solo = [g[0]]; pair = [g[1], g[2]]; });
  const run = (men, out) => {
    const team = men[0].team, k = PR(men[0].slot).crew, cr = D.crews[team][k], t = tagOf(team);
    if (men.some((c) => PR(c.slot).crew !== k)) { fail('cadence: the two men are not at one tube'); return; }
    const pit = posOf(`mortarpit_${t}_${k + 1}`), B = posOf(`mortarcrew_${t}_${k + 1}_b`), L = Math.hypot(B.x - pit.x, B.y - pit.y);
    const P = (u) => ({ x: pit.x + (B.x - pit.x) * u / L, y: pit.y + (B.y - pit.y) * u / L, z: pit.z });
    const tube = P(66), box = P(92); let last = cr.firedAt;
    cr.target = { x: 0, y: 1200 };                                          // no man's land, where nobody stands
    const press = (c) => { c.pawn.keys = IN.USE; c.free = time + REACT; };
    const go = (c, q) => { const p = c.pawn.pos, d = Math.hypot(q.x - p.x, q.y - p.y), s = d > 500 ? d : WALK / 64; if (d <= s) { c.pawn.pos = { ...q }; return true; } c.pawn.pos = { x: p.x + (q.x - p.x) * s / d, y: p.y + (q.y - p.y) * s / d, z: q.z }; c.free = Math.max(c.free || 0, time); return false; };
    const drive = (c, pr) => {
      if (cr.firedAt !== last) { if (last > 0) out.push(+(cr.firedAt - last).toFixed(2)); last = cr.firedAt; for (const m of men) m.free = time + REACT; }
      const pm = hudText(c, 'tw_prompt_text'); if (/Cleaning tube/.test(pm)) piece('the prompt says why: ' + (men.length > 1 ? 'crew' : 'one man'));
      if (time < (c.free || 0)) return;
      const gunner = c === men[0], alone = men.length === 1, may = time >= cr.cooldown;
      if (cr.loaded) { if (gunner && go(c, tube) && may) press(c); else if (!gunner && !pr.carrying) go(c, box); if (!gunner) c.free = time; return; }
      if (gunner && !alone) { go(c, tube); c.free = time + 0.05; return; }
      if (!pr.carrying) { if (go(c, box)) press(c); return; }
      if (!go(c, tube)) return;
      if (CFG.TUBE_CLEAN && !may) { c.free = time + 0.02; c.waited = true; return; }      // he sees the count run out, then reacts
      if (c.waited) { c.waited = false; c.free = time + REACT; return; }
      press(c); for (const m of men) if (m !== c) m.free = time + REACT + 0.1;
    };
    for (const c of men) { c.drive = drive; c.free = 0; }
  };
  when(20, () => { try { run(solo, log.one); run(pair, log.two); } catch (e) { fail('cadence: ' + e.stack); } });
  when(SECONDS - 3, () => {
    const mean = (l) => l.reduce((a, b) => a + b, 0) / Math.max(1, l.length), m1 = mean(log.one), m2 = mean(log.two);
    console.log('cadence: one man ' + log.one.length + ' intervals, mean ' + m1.toFixed(2) + ' s (' + (60 / m1).toFixed(1) + ' shots a minute); crew of two ' + log.two.length + ', mean ' + m2.toFixed(2) + ' s (' + (60 / m2).toFixed(1) + ' a minute)');
    if (log.one.length < 5 || log.two.length < 5) fail('cadence: too few shots');
    if (!(m2 >= 6 && m2 <= 8)) fail('cadence: a quick crew of two fires every ' + m2.toFixed(2) + ' s, wanted 6 to 8'); else piece('crew of two every ' + m2.toFixed(1) + ' s');
    if (!(m1 >= 7.5 && m1 <= 9.5)) fail('cadence: a quick man alone fires every ' + m1.toFixed(2) + ' s, wanted 7.5 to 9.5'); else piece('one man every ' + m1.toFixed(1) + ' s');
    // the second man is dead: the time of one man
    const c = pair[1], k = PR(pair[0].slot).crew, cr = D.crews[3][k]; c.drive = undefined; slay(c);
    cr.loaded = true; cr.cooldown = 0; if (!D.fireMortar(3, k, pair[0].slot)) fail('cadence: the tube refused');
    if (!CFG.TUBE_CLEAN || Math.abs(cr.cooldown - time - CFG.TUBE_CLEAN.SOLO) > 0.01) fail('cadence: with a dead mate the tube is ready after ' + (cr.cooldown - time).toFixed(1) + ' s'); else piece('a dead mate does not help');
  });
}
if (SCEN === 'gaslock') {
  // gas needs GAS.UNLOCK kills by one man's shells in one life; the loader's share is not a kill for the loader; death, role change and a new round take it away
  const D = dbg(), G = CFG.GAS; let gun, mate, crew0;
  const crew = () => D.crews[2][PR(gun.slot).crew], note = (c) => (D.gasNote ? D.gasNote(PR(c.slot), time) : '?');
  const atBox = (c) => { const b = D.points.seatB[2][PR(c.slot).crew].pos; c.pawn.pos = { ...b }; c.pawn.keys = 0; tickOnce(); return hudText(c, 'tw_prompt_text'); };
  const press = (c, key) => { c.drive = () => { c.pawn.keys = key; }; tickOnce(); c.drive = (q) => { if (tick % 128 === 0) q.pawn.eye = { ...q.pawn.eye, yaw: q.pawn.eye.yaw + 3 }; }; tickOnce(); };
  // a shell of `by`, loaded by `load`, on a British rifleman with little life left; keep: he has much left
  const shell = (by, load) => {
    const v = everyone().find((c) => c.team === 3 && onGround(c) && PR(c.slot) && PR(c.slot).deployed && PR(c.slot).role === 'infantry' && !c.god), cr = crew(); if (!v) { fail('gaslock: no British rifleman'); return; }
    v.pawn.hp = 60; v.pawn.armor = 0; v.pawn.pos = { x: 300, y: 900, z: groundAt(300, 900) };
    cr.loaded = true; cr.cooldown = 0; cr.target = { x: 300, y: 900 }; cr.loader = load ? load.slot : by.slot; cr.loaderGen = PR(cr.loader).gen;
    if (!D.fireMortar(2, PR(by.slot).crew, by.slot)) { fail('gaslock: the tube refused'); return; }
    const sh = D.shells[D.shells.length - 1]; sh.x = 300; sh.y = 900; return { sh, v };
  };
  const land = (q) => { q.sh.t = time; tickOnce(); if (alive(q.v)) fail('gaslock: the shell did not kill'); };
  when(1, () => { nofight = true; [gun, mate] = sort([[2, 'mortar'], [2, 'mortar']]); });
  when(20, () => {
    const idle = (c) => { if (tick % 128 === 0) c.pawn.eye = { ...c.pawn.eye, yaw: c.pawn.eye.yaw + 3 }; };      // awake
    for (const c of [gun, mate]) { c.drive = idle; tickOnce(); if (PR(c.slot).inSight) press(c, IN.USE); PR(c.slot).carrying = false; PR(c.slot).gasLife = undefined; }
    D.shells.length = 0; crew().gasAt = 0; crew().loaded = false;     // (what they fired before this does not count here)
    if (!/^E  Take round$/.test(atBox(gun))) fail('gaslock: gas is offered to a man without a kill: "' + hudText(gun, 'tw_prompt_text') + '"'); else piece('no kill: no gas in the prompt');
    press(gun, IN.RELOAD); if (PR(gun.slot).carrying) fail('gaslock: a man without a kill took a gas round');
    if (note(gun) !== 'Gas 0/' + G.UNLOCK) fail('gaslock: the card says "' + note(gun) + '"');
    land(shell(gun, mate));                                                 // the mate loaded it: his share is no kill
    if (note(gun) !== 'Gas 1/' + G.UNLOCK || (D.gasKills && D.gasKills(PR(mate.slot)))) fail('gaslock: after one kill the card says "' + note(gun) + '", the loader has ' + (D.gasKills && D.gasKills(PR(mate.slot))));
    if (!/^E  Take round$/.test(atBox(gun))) fail('gaslock: after one kill the prompt is "' + hudText(gun, 'tw_prompt_text') + '"'); else piece('one kill: no gas, the loader has none');
    land(shell(gun, mate));
    if (!/R  Take gas/.test(atBox(gun)) || note(gun) !== 'Gas ready') fail('gaslock: two kills and no gas: "' + hudText(gun, 'tw_prompt_text') + '", "' + note(gun) + '"'); else piece('two kills: gas in the prompt');
    if (!/R  Take gas/.test(atBox(mate))) fail('gaslock: his crewmate cannot fetch it for him'); 
    press(mate, IN.RELOAD); if (PR(mate.slot).carrying !== 'gas') fail('gaslock: the crewmate could not take the gas round'); else piece('the crewmate fetches it');
    if (/gas/i.test(atBox(gun))) fail('gaslock: a second gas round while one is on its way');
    // a shell in the air when he dies does not count for his next life; the round in the mate's hands stays, new ones are locked
    const late = shell(gun, gun); slay(gun); tickOnce(); land(late);
    if (PR(mate.slot).carrying !== 'gas') fail('gaslock: the gas round in the mate\'s hands was lost'); else piece('the round on its way stays');
    crew0 = D.crews[2][PR(mate.slot).crew]; crew0.gasAt = 0; PR(mate.slot).carrying = false; crew0.loaded = false;
    if (/gas/i.test(atBox(mate))) fail('gaslock: gas after the man who earned it died'); else piece('his death locks it');
    poll(() => alive(gun) && PR(gun.slot).deployed && PR(gun.slot).role === 'mortar', 20, () => {
      gun.god = true;
      if (note(gun) !== 'Gas 0/' + G.UNLOCK) fail('gaslock: a new life starts with "' + note(gun) + '"'); else piece('a new life starts at 0');
      land(shell(gun)); land(shell(gun)); crew().gasAt = 0; if (note(gun) !== 'Gas ready') fail('gaslock: two kills in the second life: "' + note(gun) + '"');
      const q = PR(gun.slot); q.lastFight = q.roleSwapAt = -99; say(gun, '!infantry'); tickOnce(); q.lastFight = q.roleSwapAt = -99; say(gun, '!mortar'); tickOnce();
      if (q.role !== 'mortar' || note(gun) !== 'Gas 0/' + G.UNLOCK) fail('gaslock: after a role change and back "' + note(gun) + '" (' + q.role + ')'); else piece('a role change starts at 0');
      land(shell(gun)); land(shell(gun)); roundRestart(1);
      poll(() => alive(gun) && q.deployed && q.role === 'mortar', 20, () => { if (note(gun) !== 'Gas 0/' + G.UNLOCK) fail('gaslock: a new round starts with "' + note(gun) + '"'); else piece('a new round starts at 0'); }, 'gaslock: he did not come back after the round start');
    }, 'gaslock: he did not come back to the tube');
  });
  when(SECONDS - 2, () => { for (const k of ['two kills: gas in the prompt', 'his death locks it', 'a role change starts at 0', 'a new round starts at 0']) if (!stats.pieces[k]) fail('gaslock: never got to: ' + k); });
}
if (SCEN === 'ram') {
  const D = dbg(), RM = CFG.AIR.RAM || { SAFE: 5 }; let P1, P2, P3, P4;
  const air = (c) => PR(c.slot) && PR(c.slot).air, level = (yaw) => (c) => { c.pawn.eye = { pitch: 0, yaw, roll: 0 }; c.pawn.keys = 0; };
  // sets a pilot on a straight level line: middle at pos, heading yaw
  const line = (c, x, y, z, yaw, speed) => { const a = air(c), r = yaw * Math.PI / 180; c.fly = level(yaw); c.pawn.eye = { pitch: 0, yaw, roll: 0 };
    Object.assign(a, { pos: { x, y, z }, f: { x: Math.cos(r), y: Math.sin(r), z: 0 }, speed, throttle: 1, bank: 0, roll: 0, phi: 0, angSent: undefined, propSent: undefined, ramAt: undefined, solid: true, lastHitBy: -1 }); };
  const up = (l) => l.every((c) => alive(c) && air(c));
  when(1, () => { nofight = true; CFG.AIR_LIVES = 9; [P1, P2, P3, P4] = sort([[2, 'air'], [2, 'air'], [3, 'air'], [3, 'air']]);
    poll(() => up([P1, P2, P3, P4]), 15, () => {
      // two of a side go up in one tick: not in one place; and nobody can be rammed so early
      for (const [a, b] of [[P1, P2], [P3, P4]]) { const p = air(a).pos, q = air(b).pos, d = Math.hypot(p.x - q.x, p.y - q.y); if (d < 200) fail('ram: two aircraft of a side start ' + d.toFixed(0) + ' u apart'); else piece('two of a side start apart'); }
      for (const [c, y, yaw] of [[P1, 0, 0], [P2, 0, 0], [P3, 60, 180], [P4, 60, 180]]) { line(c, (yaw ? 1 : -1) * 30, y, 1500, yaw, 1100); air(c).solid = false; }
      for (let i = 0; i < 6; i++) tickOnce();
      if (!up([P1, P2, P3, P4])) fail('ram: a crash in the first seconds after take-off'); else piece('safe after take-off');
      line(P1, -4500, -2500, 1500, 0, 600); line(P2, -4500, 0, 1500, 0, 600); line(P3, 4500, 2500, 1500, 180, 600); line(P4, 4500, 3500, 1500, 180, 600); for (const c of [P1, P2, P3, P4]) air(c).solid = false;
      when(time + RM.SAFE + 1, () => { if ([P1, P2, P3, P4].some((c) => !air(c) || !air(c).solid)) fail('ram: an aircraft in the clear is not solid ' + (RM.SAFE + 1) + ' s after take-off'); else { piece('solid once clear'); clear(); } });
    }, 'ram: four pilots did not get up'); });
  const dead = (c) => !alive(c);
  function clear() {
    if (!up([P1, P2, P3, P4])) { fail('ram: a pilot came down by himself'); return; }
    // (a) near misses: 60 u over the top wing, 30 u past the wing tips: nothing happens
    line(P1, -300, 0, 1500, 0, 1600); line(P3, 300, 0, 1680, 180, 1600); line(P2, -300, 800, 1500, 0, 1600); line(P4, 300, 1130, 1500, 180, 1600);
    for (let i = 0; i < 40; i++) tickOnce();
    if (!up([P1, P2, P3, P4])) { fail('ram: a near miss brought an aircraft down'); return; } piece('near misses pass');
    // (b) head-on, enemies, 3,200 u/s of closing (50 u a tick): both dead, each the other's kill
    const k0 = { 2: stats.killsTeam[2], 3: stats.killsTeam[3] }, s0 = { 2: D.front.score[2], 3: D.front.score[3] };
    line(P1, -190, 0, 1500, 0, 1600); line(P3, 190, 20, 1510, 180, 1600); P1.god = P3.god = false; P1.pawn.killedBy = P3.pawn.killedBy = undefined;
    for (let i = 0; i < 20; i++) tickOnce();
    if (!dead(P1) || !dead(P3)) fail('ram: head-on, enemies: ' + [P1, P3].map((c) => (dead(c) ? 'dead' : 'alive')).join(' / ')); else {
      piece('head-on: both crash');
      if (P1.pawn.killedBy !== P3 || P3.pawn.killedBy !== P1 || stats.killsTeam[2] !== k0[2] + 1 || stats.killsTeam[3] !== k0[3] + 1) fail('ram: the two kills were not credited to each other'); else piece('each gets the other\'s aircraft');
      if (D.front.score[2] - s0[2] !== CFG.FRONT.KILL + CFG.FRONT.PLANE || D.front.score[3] - s0[3] !== CFG.FRONT.KILL + CFG.FRONT.PLANE) fail('ram: front points ' + (D.front.score[2] - s0[2]) + ' / ' + (D.front.score[3] - s0[3])); else piece('points as for an aircraft brought down');
      for (const c of [P1, P3]) if (air(c)) fail('ram: a dead pilot still flies'); for (const t of [2, 3]) for (const ac of D.points.aircraft[t]) if (ac.pilot === P1.slot || ac.pilot === P3.slot) fail('ram: an aircraft was not freed');
    }
    line(P2, -4000, 0, 1500, 0, 900); line(P4, 4000, 3500, 1500, 180, 900); for (const c of [P1, P2, P3, P4]) { c.fly = undefined; c.god = false; }      // (a god who is rammed later on lives, without his aircraft)
  }
  when(45, () => {
    // (c) two friends, one flies into the other's side: both dead, nobody credited
    poll(() => alive(P1) && air(P1) && alive(P2) && air(P2), 30, () => {
      const k0 = stats.killsTeam[2] + stats.killsTeam[3], tk = stats.teamKills;
      line(P1, -160, 0, 1500, 0, 1400); line(P2, 60, -120, 1500, 90, 600); P1.god = P2.god = false; P1.pawn.killedBy = P2.pawn.killedBy = undefined;
      for (let i = 0; i < 20; i++) tickOnce();
      if (!dead(P1) || !dead(P2)) { fail('ram: friends: ' + [P1, P2].map((c) => (dead(c) ? 'dead' : 'alive')).join(' / ')); return; } piece('friends crash too');
      if (stats.killsTeam[2] + stats.killsTeam[3] !== k0 || stats.teamKills !== tk) fail('ram: a crash between friends was credited as a kill'); else piece('no team kill between friends');
    }, 'ram: the two Germans did not fly again', 0.5);
  });
  when(SECONDS - 2, () => { for (const k of ['solid once clear', 'near misses pass', 'head-on: both crash', 'no team kill between friends']) if (!stats.pieces[k]) fail('ram: never got to: ' + k); });
}
if (SCEN === 'sound') {
  // engine, wind, guns and shells as the script drives the map's emitters (24 Dec 2026)
  const D = dbg(); let P1, P3; stats.sndLog = [];
  const air = (c) => PR(c.slot) && PR(c.slot).air, tgOf = (c) => air(c).ac.ent.name.slice(9);
  const fly = (keys) => (c) => { const a = air(c); if (a) { a.pos = { x: 0, y: 0, z: 2500 }; } c.pawn.eye = { pitch: 0, yaw: c.team === 2 ? 0 : 180, roll: 0 }; c.pawn.keys = keys; };
  const last = (n) => { const l = stats.sndLog.filter((x) => x.n === n && x.i === 'StartSound'); return l.length ? l[l.length - 1].v || '' : ''; };
  const loops = (tg) => ['eng', 'gun2', 'gun3'].map((k) => 'tw_plane_' + k + '_' + tg);
  when(1, () => { nofight = true; [P1, P3] = sort([[2, 'air'], [3, 'air']]); for (const c of [P1, P3]) c.fly = fly(IN.BACK); });
  poll(() => P1 && P3 && air(P1) && air(P3), 20, () => {
    const t0 = time, tg1 = tgOf(P1), tg3 = tgOf(P3), step = (tg) => (/_(\d)$/.exec(last('tw_plane_eng_' + tg)) || [])[1];
    when(t0 + 6, () => {
      for (const tg of [tg1, tg3]) { if (step(tg) !== '0') fail('sound: throttle shut, the engine plays ' + last('tw_plane_eng_' + tg)); else piece('throttle shut: the idle loop'); }
      for (const n of [...loops(tg1), ...loops(tg3)]) if (!one(n).playing) fail('sound: ' + n + ' is silent in flight');
      if (last('tw_plane_eng_' + tg1) === last('tw_plane_eng_' + tg3)) fail('sound: both aircraft have the same engine'); else piece('each aircraft its own engine');
      P1.fly = P3.fly = fly(IN.FORWARD); });
    when(t0 + 14, () => {
      for (const tg of [tg1, tg3]) if (step(tg) !== '5' || !/_3$/.test(last('tw_plane_gun3_' + tg)) || !/far.*_5$/.test(last('tw_plane_gun2_' + tg))) fail('sound: full throttle, but ' + loops(tg).map(last).join()); else piece('full throttle: top step and full wind');
      const n = stats.sndLog.filter((x) => x.n === 'tw_plane_eng_' + tg1 && x.i === 'StartSound' && x.t > t0 + 6).map((x) => +x.v.slice(-1));
      if (n.length < 4 || n.some((v, i) => i && v < n[i - 1])) fail('sound: throttle up went ' + n.join()); else piece('step by step up'); });
    when(t0 + 40, () => {
      for (const n of [...loops(tg1), ...loops(tg3)]) {
        const l = stats.sndLog.filter((x) => x.n === n && x.i === 'StartSound').map((x) => x.t), gap = l.map((x, i) => (l[i + 1] || time) - x);
        if (!l.length || Math.max(...gap) > 18) fail('sound: ' + n + ' was not renewed before it dies (20 s)'); else if (Math.min(...gap.slice(0, -1)) < 0.35) fail('sound: ' + n + ' changes every ' + Math.min(...gap).toFixed(2) + ' s'); else piece('loops renewed, no flutter'); }
      stats.sndLog.length = 0; P1.fly = fly(IN.ATTACK); });
    when(t0 + 42, () => {
      const l = stats.sndLog.filter((x) => /^tw_plane_gun\d?_/.test(x.n) && x.i === 'StartSound' && !/engine|wind/.test(x.v || '')), names = new Set(l.map((x) => x.n));
      if (names.size !== 1) fail('sound: the guns use ' + names.size + ' emitters (each keeps its own tail)'); else if (l.length < 18 || l.length > 24) fail('sound: ' + l.length + ' reports in 2 s of fire, want one a round (21)'); else piece('one report a round from one emitter');
      P1.fly = fly(0); slay(P1); });
    when(t0 + 43, () => { const on = loops(tg1).filter((n) => one(n).playing); if (on.length) fail('sound: after the crash still playing: ' + on.join()); else piece('silent after the crash'); });
    // three heavy shells and three mortar bombs within a second of each other
    when(t0 + 46, () => {
      stats.sndLog.length = 0; const I = CFG.INCOMING || { MORTAR: 1.35, HEAVY: 2.25 }, sent = [];
      for (let i = 0; i < 6; i++) { const heavy = i < 3, s = { team: 2, k: -1, firerSlot: -1, firerGen: 0, loaderSlot: -1, loaderGen: 0, src: heavy ? 'barrage' : 'mortar', x: 300 + 150 * i, y: 900, t: time + 4 + 0.3 * i, whistled: false, radius: 10, damage: 1 }; sent.push(s); D.shells.push(s); }
      when(time + 8, () => {
        const l = stats.sndLog.filter((x) => /^tw_whistle_snd_/.test(x.n) && x.i === 'StartSound'), used = new Set();
        for (const s of sent) { const h = l.find((x) => Math.hypot(x.p.x - s.x, x.p.y - s.y) < 5), what = s.src === 'barrage' ? 'heavy shell' : 'mortar bomb', lead = s.src === 'barrage' ? I.HEAVY : I.MORTAR;
          if (!h) { fail('sound: a ' + what + ' came in silence'); continue; }
          if (Math.abs(s.t - h.t - lead) > 0.05) fail('sound: the ' + what + ' is heard ' + (s.t - h.t).toFixed(2) + ' s before the burst, its sound lasts ' + lead); else piece(what + ': sound and burst meet');
          if (used.has(h.n)) fail('sound: two shells in the air share ' + h.n + ': the first is cut off'); used.add(h.n); }
        if (used.size === 6) piece('six shells, six sounds'); }); });
  }, 'sound: the two pilots did not get up');
  when(SECONDS - 2, () => { if (!stats.pieces['six shells, six sounds']) fail('sound: never got to the shells'); });
}
if (SCEN === 'sight') {
  // the bomb ring stands where a bomb dropped now lands, and is small; E changes to the pilot's own eyes and back, for the next flight too
  const D = dbg(), S = CFG.AIR.SIGHT_HUD; let P1, P3;
  const air = (c) => PR(c.slot) && PR(c.slot).air;
  const hold = (pitch, keys) => (c, a) => { c.pawn.eye = { pitch, yaw: c.team === 2 ? 0 : 180, roll: 0 }; c.pawn.keys = keys || 0; };
  when(1, () => { nofight = true; [P1, P3] = sort([[2, 'air'], [3, 'air']]); for (const c of [P1, P3]) c.fly = hold(0); });
  const drop = (c, pitch, alt) => {
    const a = air(c), sg = c.team === 2 ? 1 : -1; c.fly = hold(pitch); const r = pitch * Math.PI / 180;
    Object.assign(a, { pos: { x: -sg * 2500, y: 300, z: alt }, f: { x: sg * Math.cos(r), y: 0, z: -Math.sin(r) }, speed: 1150, angSent: undefined, propSent: undefined, ramAt: undefined, bombs: 2 });
    for (let i = 0; i < 4; i++) tickOnce();
    const q = PR(c.slot).hud, st = q.get('tw_bringa').s, on = (q.get('tw_bring').c || {}).on, stepAt = (id, ax, n) => { const s = q.get(id).s, h = /h(\d+)$/.exec(s[ax + 'h'] || ''), l = /l(\d+)$/.exec(s[ax + 'l'] || ''); return h && l ? [0, +h[1] * n + +l[1]] : null; }, gx = stepAt('tw_bring', 'gx', 14), gy = stepAt('tw_bringy', 'gy', 10);
    const cam = { camPos: { ...a.camPos }, camB: a.camB }, px = S.RING_ART * S.RING_SCALES[+(/^s(\d+)$/.exec(st.size || '') || [0, 0])[1]];
    if (!on || !gx || st.st === 'edge') { fail('sight: no ring on the screen at pitch ' + pitch + ', ' + alt + ' u up'); return; }
    let end; const b0 = D.stats.impacts, booms = () => [...byName.entries()].filter(([n]) => /^tw_boom_fx_\d+$/.test(n)).map(([n, l]) => [n, l[0].pos]), was = new Map(booms());
    c.fly = hold(pitch, IN.ATTACK2); tickOnce(); c.fly = hold(-10);
    for (let i = 0; i < 64 * 6 && D.stats.impacts === b0; i++) tickOnce();
    for (const [n, p] of booms()) if (was.get(n) !== p) end = p;             // the burst stands where the bomb hit (the pool moves on by one)
    if (!end) { fail('sight: the bomb was not seen'); return; }
    const w = D.sightProject ? D.sightProject(cam, end) : null; if (!w) { fail('sight: no projection to compare with'); return; }
    const dx = (gx[1] - S.NX) * S.STEP - w.x, dy = (gy[1] - S.NY) * S.STEP - w.y, d = Math.hypot(dx, dy);
    if (d > 22) fail('sight: the bomb fell ' + d.toFixed(0) + ' px from the ring (pitch ' + pitch + ')'); else piece('bomb within 22 px of the ring');
    if (!(px >= 30 && px <= 80)) fail('sight: the ring is ' + px.toFixed(0) + ' px across'); else piece('ring ' + px.toFixed(0) + ' px across');
  };
  // the help line over the cockpit is a fixed text of the layout: E must be called there what the pilot's card calls it (it said "E Cockpit" to a man who sat in it)
  when(1.5, () => { const w = (s) => (/\bE +([A-Z][a-z]+)/.exec(s || '') || [])[1], lab = w((/id="tw_fly_help" text="([^"]*)"/.exec(xml) || [])[1]), card = w(hudText(P1, 'tw_info_l2') || hudText(P3, 'tw_info_l2'));
    if (!card || lab !== card) fail('sight: the flight screen says "E ' + lab + '", the pilot\'s card "E ' + card + '" (tools/tw_hud.py tw_fly_help)'); else piece('E is called the same on the flight screen and the card'); });
  poll(() => P1 && P3 && air(P1) && air(P3), 20, () => {
    drop(P1, 25, 1100); drop(P3, 20, 1500);      // from the pilot's eye a bomb from level flight at 1000 u and more lands under the picture (an edge arrow); in the chase view it is seen
    // he starts with the pilot's eyes; E: the chase view, E again: his eyes; and E once more, kept for the next flight
    const c = P1, a = air(c), P = PLANES.t, press = (q = c) => { q.fly = hold(0, IN.USE); tickOnce(); q.fly = hold(0); tickOnce(); };
    Object.assign(a, { pos: { x: -2500, y: 300, z: 1500 }, f: { x: 1, y: 0, z: 0 }, angSent: undefined, propSent: undefined });
    for (const q of [P1, P3]) if (air(q).view !== 'cockpit' || q.pawn.cam.mode !== CAM.CONTROLLED_POSITION || q.pawn.cam.parent) { fail('sight: he does not start with the pilot\'s eyes (view ' + air(q).view + ', camera mode ' + q.pawn.cam.mode + ')'); return; }
    piece('take-off in first person'); c.fly = hold(0);
    for (let i = 0; i < 8; i++) tickOnce();
    const e = a.ac.ent, w = bodyPoint([e.pos.x, e.pos.y, e.pos.z], [e.ang.pitch, e.ang.yaw, e.ang.roll], P.eye), k = c.pawn.cam.pos, d = Math.hypot(k.x - w[0], k.y - w[1], k.z - w[2]);
    if (d > 0.5) fail('sight: the camera stands ' + d.toFixed(1) + ' u from the pilot\'s eye'); else piece('the pilot\'s own eyes');
    const g = D.sightProject(a, { x: a.aim.s.x + a.aim.dir.x * a.aim.dist, y: a.aim.s.y + a.aim.dir.y * a.aim.dist, z: a.aim.s.z + a.aim.dir.z * a.aim.dist });
    if (Math.hypot(g.x, g.y) > 20) fail('sight: from the pilot\'s seat the guns meet ' + Math.hypot(g.x, g.y).toFixed(0) + ' px off the crosshair'); else piece('guns meet on the crosshair from his seat');
    press(); if (a.view !== 'chase' || c.pawn.cam.mode !== CAM.FOLLOW_POSITION) fail('sight: E did not change to the chase view'); else piece('E: the chase view');
    press(P3); for (const q of [P1, P3]) if (air(q).view !== 'chase') fail('sight: not in the chase view'); drop(P1, 12, 1400); drop(P1, 25, 1100); drop(P3, 20, 1500); drop(P3, 6, 1000); c.fly = hold(0);
    for (let i = 0; i < 8; i++) tickOnce(); press(); if (a.view !== 'cockpit' || c.pawn.cam.mode !== CAM.CONTROLLED_POSITION) fail('sight: E did not change back'); else piece('E again: his own eyes');
    press(); slay(c); c.fly = undefined;
    poll(() => alive(c) && air(c), 25, () => { if (air(c).view !== 'chase' || c.pawn.cam.mode !== CAM.FOLLOW_POSITION) fail('sight: the view he chose was forgotten'); else piece('kept for his next flight'); }, 'sight: he did not fly again', 0.5);
  }, 'sight: the two pilots did not get up');
  when(SECONDS - 2, () => { if (!stats.pieces['kept for his next flight']) fail('sight: never got to the next flight'); });
}
// ------------------------------------------------------------------ restarts, the briefing room, what a shell does (24 Dec 2026)
// everybody on a side must stand in the briefing room as he should, `what` = when it is looked at
function roomLook(what, o = {}) {
  let n = 0; const bad = new Map(), fail1 = (k, m) => { const b = bad.get(k); if (b) b.n++; else bad.set(k, { n: 1, m }); };      // one line for each kind of fault
  for (const c of everyone()) {
    if (c.team < 2 || !alive(c) || o.skip === c) continue;
    const p = c.pawn, r = PR(c.slot), who = what + ': slot ' + c.slot + (c.was ? ' (was ' + c.was + ')' : '') + ' ', st = hudState.get(c.slot), on = (k) => !!(st && st.get(k + '.show'));
    n++;
    if (!r) { fail1('rec', who + 'has no record'); continue; }
    if (r.deployed) fail1('out', who + 'is already sent out');
    if (p.pos.z > -1500) fail1('pos', who + 'is not in the briefing room but at ' + [p.pos.x, p.pos.y, p.pos.z].map((v) => v.toFixed(0)).join(' '));
    if (p.scale !== 1 || p.mt !== MT.WALK || (p.cam && p.cam.mode !== CAM.DISABLED)) fail1('body', who + 'is still ' + (p.scale !== 1 ? 'shrunk ' : '') + (p.mt !== MT.WALK ? 'held in place ' : '') + (p.cam && p.cam.mode !== CAM.DISABLED ? 'on the flight camera' : ''));
    if (p.weapons.length) fail1('arms', who + 'holds ' + p.weapons.map((w) => w.n).join(', '));
    if (r.air || r.inSight || r.carrying) fail1('job', who + 'still has his ' + (r.air ? 'aircraft' : r.inSight ? 'plotting table' : 'shell'));
    if (r.streak || r.upgraded || r.mortarKills) fail1('life', who + 'kept ' + JSON.stringify({ streak: r.streak, upgraded: r.upgraded, mortarKills: r.mortarKills }));
    if (Math.abs(((p.eye.yaw - 90) % 360 + 540) % 360 - 180) > 90) fail1('yaw', who + 'has his back to the board (yaw ' + p.eye.yaw.toFixed(0) + ')');
    if (o.dressed && !/(\/|_)(de|german)_/.test(p.model) === (c.team === 2) || o.dressed && !/(\/|_)(gb|brit)_/.test(p.model) === (c.team === 3)) fail1('look', who + 'wears ' + path.basename(p.model));
    if (!c.bot && c.ready) { if (o.dressed && !on('tw_brief')) fail1('sheet', who + 'sees no orders'); for (const k of ['tw_fly', 'tw_target', 'tw_prompt', 'tw_status']) if (on(k)) fail1('hud', who + 'still sees ' + k); }
  }
  for (const b of bad.values()) fail(b.m + (b.n > 1 ? ' (and ' + (b.n - 1) + ' more like him)' : ''));
  return n;
}
if (SCEN === 'restart') {
  // mp_restartgame with men in the air, at the table, with a shell, with the streak rifle, dead, in the briefing room and spectating; what CS2 leaves
  // on the living is tried four ways, in both orders of its events; then once with CS2's intro and freeze time forced back on just before it
  const D = dbg(), st = {}; let cast = [];
  const KIND = [() => '', () => 'kept', () => 'unmoved', () => 'silent', () => ''];
  const setUp = () => {
    const h = { 2: humansOf(2), 3: humansOf(3) }, take = (t) => h[t].shift();
    cast = [];
    for (const [t, role, was] of [[2, 'air', 'flying'], [3, 'air', 'flying'], [2, 'mortar', 'at the table'], [3, 'mortar', 'carrying a shell'], [2, 'infantry', 'with the streak rifle'], [3, 'infantry', 'dead'], [2, 'infantry', 'in the briefing room'], [3, 'infantry', 'spectating']]) {
      const c = take(t); c.was = was; c.god = true; c.drive = () => {}; if (was === 'flying') c.fly = (q) => { q.pawn.eye = { pitch: -5, yaw: c.team === 2 ? 0 : 180, roll: 0 }; q.pawn.keys = IN.FORWARD; };
      const r = PR(c.slot); r.lastFight = r.roleSwapAt = -99; if (r.role !== role) say(c, '!' + role); cast.push([c, was]);
      if (was === 'flying' && !r.air && alive(c)) { c.god = false; c.pawn.TakeDamage({ damage: 900, damageTypes: DT.GENERIC, damageFlags: DF.FORCE_DEATH }); c.god = true; }      // the role counts from his next life
    }
  };
  const go = (n) => {
    const by = (w) => cast.filter((q) => q[1] === w).map((q) => q[0]);
    for (const [c, was] of cast) {
      const r = PR(c.slot);
      if (was === 'at the table' && r.deployed && r.crew >= 0) { c.pawn.pos = { ...one('mortarcrew_t_' + (r.crew + 1) + '_a').pos }; c.pawn.prev = 0; c.drive = () => { c.pawn.keys = time < st.use ? IN.USE : 0; }; }
      if (was === 'carrying a shell' && r.deployed && r.crew >= 0) { r.carrying = true; r.mortarKills = 2; }
      if (was === 'with the streak rifle' && r.deployed) { r.streak = 4; r.upgraded = true; r.kills = 4; c.oddGun = true; c.pawn.DestroyWeapons(); c.pawn.GiveNamedItem(CFG.UPGRADE[2], true); }
    }
    st.use = time + 0.05; for (let i = 0; i < 8; i++) tickOnce();
    for (const c of by('dead')) { c.god = false; c.pawn.TakeDamage({ damage: 900, damageTypes: DT.GENERIC, attacker: c.pawn }); }
    for (const c of by('in the briefing room')) { c.god = false; c.pawn.TakeDamage({ damage: 900, damageTypes: DT.GENERIC, attacker: c.pawn }); c.respawnAt = time + 0.2; }
    for (const c of by('spectating')) { c.pawn.TakeDamage({ damage: 1 }); switchTeam(c, 1); }
    for (let i = 0; i < 40; i++) tickOnce();
    const now_ = by('flying').filter((c) => PR(c.slot).air).length, sat = by('at the table').filter((c) => PR(c.slot).inSight).length;
    if (now_ < 1 && n < 3) fail('restart ' + n + ': nobody was in the air'); if (now_) piece('with ' + now_ + ' in the air'); if (sat) piece('with a man at the plotting table');
    if (by('carrying a shell').some((c) => PR(c.slot).carrying)) piece('with a man who carries a shell'); if (by('dead').some((c) => !alive(c))) piece('with a dead man');
    D.front.score[2] = 31; D.front.score[3] = 17;
    if (n === 4) { CV.mp_team_intro_time = 6.5; CV.mp_freezetime = 5; CV.mp_respawn_on_death_t = CV.mp_respawn_on_death_ct = 0; }                                       // the server's mode config has put them back
    const asks = by('with the streak rifle').find((c) => alive(c) && PR(c.slot).deployed); if (asks) say(asks, '!air');
    roundRestart(n % 2, true, KIND[n]);
    if (asks && PR(asks.slot).role !== 'air') fail('restart ' + n + ': who asked for !air before it starts the round as ' + PR(asks.slot).role); else if (asks) piece('with a man who has asked for !air');
    const t0 = time, D1 = 'restart ' + n + ' (' + (KIND[n]() || 'clean spawns') + ', ' + (n % 2 ? 'round start first' : 'spawns first') + ')';
    if (D.front.score[2] || D.front.score[3]) fail(D1 + ': the score was not reset');
    if (dbg().shells.length || [2, 3].some((t) => D.crews[t].some((c) => c.loaded || c.target))) fail(D1 + ': shells or targets are left');
    // while CS2 holds them nobody may be sent out, and the seconds in the room count from its end
    const wait = n === 4 ? 6.5 + 5 : 0, until = t0 + Math.max(wait, held() ? 11.5 : 0);
    for (const dt of [0.6, 1.5, 3, 4.5]) when(t0 + dt, () => { if (!roomLook(D1 + ' after ' + dt + ' s', { dressed: dt > 1 })) fail(D1 + ': nobody there'); });
    if (held()) { const w = () => { for (const c of everyone()) if (alive(c) && PR(c.slot).deployed) { fail(D1 + ': slot ' + c.slot + (c.was ? ' (was ' + c.was + ')' : '') + ' was sent out while CS2 still held everybody (its team intro)'); return; } if (held()) when(time + 0.25, w); }; w(); piece('CS2 plays its intro: ' + (n === 4 ? 'forced' : 'never switched off')); }
    when(until + 4.5, () => roomLook(D1 + ', 4.5 s after everybody could move', { dressed: true }));
    when(until + 8.5, () => { for (const c of everyone()) if (c.team >= 2 && alive(c) && !PR(c.slot).deployed && time - c.pawn.spawnedAt > 8) fail(D1 + ': slot ' + c.slot + ' was never sent out'); for (const [c] of cast) { c.was = ''; c.oddGun = false; c.god = false; c.fly = c.drive = undefined; } for (const c of by('spectating')) switchTeam(c, 3); piece(D1); });
    for (const r of D.players.values()) if (r.kills || r.streak || r.upgraded || r.mortarKills) fail(D1 + ': slot ' + r.slot + ' kept ' + JSON.stringify({ kills: r.kills, streak: r.streak, upgraded: r.upgraded, mortarKills: r.mortarKills }));
  };
  when(0.5, () => sort([]));                                   // the aircraft are for this scenario's pilots
  // the first join: 4 s in the room at least, with the orders on the screen
  when(1.5, () => { nofight = true; roomLook('first join', { dressed: true }); });
  when(3.9, () => { roomLook('first join, 3.9 s', { dressed: true }); piece('first join: in the briefing room'); });
  // CS2 runs its mode config after the map start and puts both back (seen in CS2's console on another map)
  when(6, () => { CV.mp_freezetime = 5; CV.mp_team_intro_time = 6.5; CV.mp_respawn_on_death_t = CV.mp_respawn_on_death_ct = 0; });
  when(9, () => { if (!CV.mp_respawn_on_death_t || !CV.mp_respawn_on_death_ct) fail('restart: nobody comes back: the mode config put the respawn rules back to 0'); if (CV.mp_freezetime || CV.mp_team_intro_time) fail('restart: freeze time ' + CV.mp_freezetime + ' and team intro ' + CV.mp_team_intro_time + ' s stay as the mode config set them'); else piece('round settings set again'); });
  [12, 35, 58, 81, 104].forEach((t, n) => { when(t, setUp); when(t + 13, () => go(n), 'restart ' + n); });
  when(SECONDS - 1, () => { if (stats.restarts < 5) fail('restart: only ' + stats.restarts + ' of 5 restarts'); });
}
if (SCEN === 'room') {
  // nobody is hurt in the briefing room by anything; a man who was sent out is hurt like everybody else, wherever the shooter stands
  const D = dbg(); let a, b;
  const hit = (v, by, o) => { const h0 = v.pawn.hp; curSrc = 'rifle'; v.pawn.TakeDamage({ damage: 60, damageTypes: DT.BULLET, attacker: by && by.pawn, inflictor: by && by.pawn, ...o }); curSrc = ''; return h0 - v.pawn.hp; };
  when(2, () => {
    nofight = true; a = humansOf(2)[0]; b = humansOf(3)[0];
    for (const c of everyone()) if (c.pawn.weapons.length) { fail('room: slot ' + c.slot + ' holds ' + c.pawn.weapons.map((w) => w.n).join(', ') + ' in the briefing room'); break; }
    const kinds = { rifle: { damage: 200 }, knife: { damageTypes: DT.SLASH }, grenade: { damageTypes: DT.BLAST }, burn: { damageTypes: DT.BURN }, gas: { damageTypes: DT.POISON }, fall: { damageTypes: DT.FALL }, 'a flagged shell': { damage: 300, damageTypes: DT.BLAST, damageFlags: DF.IGNORE_ARMOR } };
    for (const [k, o] of Object.entries(kinds)) { if (hit(b, a, o)) { fail('room: ' + k + ' hurt a man in the briefing room'); b.pawn.hp = 100; } else piece(k + ' stopped'); if (alive(b) && hit(b, undefined, o)) { fail('room: ' + k + ' with nobody behind it hurt a man in the briefing room'); b.pawn.hp = 100; } }
    // shells and bombs from outside, right over the room and in it
    for (const z of [undefined, b.pawn.pos.z]) { b.pawn.hp = 100; D.impact({ team: 2, k: -1, firerSlot: a.slot, firerGen: PR(a.slot).gen, loaderSlot: -1, src: 'bomb', x: b.pawn.pos.x, y: b.pawn.pos.y, z }); if (b.pawn.hp < 100) fail('room: a bomb hurt a man in the briefing room'); else piece('bomb stopped'); }
    if (a.pawn.hp < 100) fail('room: the shooter was hurt');
    // if CS2 kills him there all the same: no kill, no streak, no points
    const r = PR(a.slot), s0 = [r.kills, r.streak, D.front.score[2]].join(), q = b.pawn.hp; b.pawn.hp = 0; die(b.pawn, a.pawn, a.pawn); if ([r.kills, r.streak, D.front.score[2]].join() !== s0) fail('room: a kill in the briefing room counted: ' + s0 + ' -> ' + [r.kills, r.streak, D.front.score[2]].join()); else piece('no kill, streak or point from the room');
    // an admin's slay
    const c = humansOf(3)[1]; c.pawn.TakeDamage({ damage: 1000, damageTypes: DT.GENERIC, damageFlags: DF.FORCE_DEATH }); if (alive(c)) fail('room: a slay without an attacker did not work'); else piece('slay still works');
  });
  when(3, () => { const c = humansOf(2)[2]; c.pawn.GiveNamedItem('weapon_ak47', true); c.pawn.GiveNamedItem('weapon_hegrenade'); c.pawn.issued = false; c.late = true; for (let i = 0; i < 40; i++) tickOnce(); if (!PR(c.slot).deployed && c.pawn.weapons.length) fail('room: a weapon a plugin gave him in the room was left'); else piece('late weapons taken'); });
  when(14, () => {
    const out = everyone().filter((c) => onGround(c) && PR(c.slot).deployed && PR(c.slot).role === 'infantry' && !PR(c.slot).air), x = out.find((c) => c.team === 2), y = out.find((c) => c.team === 3);
    if (!x || !y) { fail('room: no two riflemen in the field'); return; }
    if (!(hit(y, x) > 0)) fail('room: a man in the trench is immune'); else piece('sent out: hurt again');
    if (!x.pawn.weapons.length) fail('room: a rifleman was sent out without weapons');
    // one who stands in the room shoots out / one outside shoots in
    y.pawn.hp = 100; const p0 = { ...x.pawn.pos }; x.pawn.pos = { ...lobbyT[0], x: lobbyT[0].origin[0], y: lobbyT[0].origin[1], z: lobbyT[0].origin[2] };
    if (!(hit(y, x) > 0)) fail('room: a hit from the room on a man in the trench was dropped'); if (hit(x, y)) fail('room: a hit from the trench into the room'); else piece('it is where he stands that counts');
    x.pawn.pos = p0;
  });
}
if (SCEN === 'lethal') {
  // skink52, 24 Dec 2026: "doesnt look like it kills". A shell from the tube itself on a man and on a bot with the kit's armour: on him, near him, and in both
  // cases with the gunner alive or dead when it lands: the kill is his. d0: how far out it still kills in the open
  const D = dbg(); let g;
  const shell = (v, off, dead) => {
    const k = PR(g.slot).crew, cr = D.crews[2][k];
    v.pawn.hp = 100; v.pawn.armor = CFG.ARMOR_INF ?? 50; v.god = false; v.pawn.pos = { x: 300, y: 900, z: groundAt(300, 900) }; v.pawn.killedBy = undefined;
    cr.loaded = true; cr.gasLoaded = false; cr.cooldown = 0; cr.target = { x: 300, y: 900 }; cr.loader = g.slot; cr.loaderGen = PR(g.slot).gen;
    if (!D.fireMortar(2, k, g.slot)) { fail('lethal: the tube refused'); return; }
    const sh = D.shells[D.shells.length - 1]; sh.x = 300 + off; sh.y = 900; sh.t = time;
    if (dead) { g.god = false; g.pawn.hp = 0; die(g.pawn, undefined); }
    tickOnce(); return v.pawn.hp;
  };
  when(1, () => { nofight = true; [g] = sort([[2, 'mortar']]); });
  poll(() => g && alive(g) && PR(g.slot).deployed && PR(g.slot).role === 'mortar', 30, () => {
    g.drive = () => {};
    const pick = (bot) => everyone().find((c) => c.team === 3 && c.bot === bot && onGround(c) && PR(c.slot).deployed && PR(c.slot).role === 'infantry');
    for (const bot of [false, true]) for (const [off, name] of [[0, 'a direct hit'], [80, 'a near hit (80 u)']]) {
      const v = pick(bot); if (!v) { fail('lethal: nobody to shell'); continue; }
      const k0 = PR(g.slot).kills, hp = shell(v, off), who = (bot ? 'a bot' : 'a man'); if (hp === undefined) continue;
      if (hp > 0) fail('lethal: ' + name + ' leaves ' + who + ' with 50 armour ' + hp + ' health'); else if (v.pawn.killedBy !== g || PR(g.slot).kills !== k0 + 1) fail('lethal: ' + name + ' on ' + who + ' is not credited to the gunner'); else piece(name + ' kills ' + who);
    }
    const f = pick(false), far = shell(f, 200); if (!(far > 0 && far < 100)) fail('lethal: 200 u away leaves ' + far + ' health, want a wound'); else piece('200 u away: a wound (' + far + ' health left)');
    let d0 = 0; for (let d = 40; d <= 200; d += 10) { const v = pick(true) || pick(false); if (v && shell(v, d) === 0) d0 = d; } piece('kills in the open up to ' + d0 + ' u');
    const v = pick(false) || pick(true), m0 = PR(g.slot).kills; const hp = shell(v, 0, true); if (hp > 0 || v.pawn.killedBy !== g || PR(g.slot).kills !== m0 + 1) fail('lethal: a dead gunner\'s last shell is not his kill'); else piece('the dead gunner gets his kill');
    if (PR(g.slot).mortarKills || PR(g.slot).streak) fail('lethal: it counted for his next life'); else piece('but nothing for his next life');
  }, 'lethal: the crewman never got to his tube');
}
if (SCEN === 'limits') {
  // ten pilots who keep looking out of the map, anew every 14 s: the turn home brings them back (inside what the sky brush holds), no
  // snap of the nose, nobody low past the edge of the ground, and the box is as large as the sky brush allows
  const D = dbg(), A = CFG.AIR, SKY = { x: 9790, y: 9020, z: 7200 }, GROUND = { x: 7168, y: 6144 }, FLOOR = 1100, SPOT = 1200; let men = [];
  const res = { flights: 0, lost: 0, most: [0, 0, 0], low: 1e9, jerk: 0, back: 0, past: 0, under: 0 };
  const air = (c) => PR(c.slot) && PR(c.slot).air, over = (q) => Math.max(Math.abs(q.x) - A.BOX_X, Math.abs(q.y) - A.BOX_Y);
  if (A.BOX_X < 7400 || A.BOX_Y < 6400) fail('limits: the flight box is still ' + A.BOX_X + ' x ' + A.BOX_Y); else piece('the larger box');
  when(1, () => { nofight = true; CFG.AIR_LIVES = 99; CFG.AIR_SLOTS = 5; men = sort([2, 2, 2, 2, 2, 3, 3, 3, 3, 3].map((t) => [t, 'air'])); if (A.RAM) A.RAM.ON = false; });
  const begin = (c, a, i) => {
    const kind = i % 3, yaw = rnd() * 360 - 180, r = yaw * Math.PI / 180;
    let q = { x: (rnd() * 2 - 1) * A.BOX_X, y: (rnd() * 2 - 1) * A.BOX_Y, z: 700 + rnd() * (A.ALT_MAX - 900) };
    if (kind === 2) q = rnd() < 0.5 ? { x: Math.sign(q.x) * (GROUND.x - 2500), y: q.y * 0.5, z: SPOT } : { x: q.x * 0.5, y: Math.sign(q.y) * (GROUND.y - 2500), z: SPOT };
    else if (Math.abs(q.x) > GROUND.x - 2500 || Math.abs(q.y) > GROUND.y - 2500) q.z = Math.max(q.z, FLOOR + 600);      // (nobody can be low there to begin with)
    const side = Math.abs(q.x) / A.BOX_X > Math.abs(q.y) / A.BOX_Y ? (q.x > 0 ? 0 : 180) : (q.y > 0 ? 90 : -90);
    const look = { pitch: kind === 2 ? 5 + rnd() * 30 : (rnd() * 1.4 - 0.9) * 60, yaw: side + (rnd() * 120 - 60), roll: 0 };
    c.fly = () => { c.pawn.eye = { ...look }; c.pawn.keys = 0; };
    const f = kind === 2 ? { x: Math.cos(side * Math.PI / 180), y: Math.sin(side * Math.PI / 180), z: 0 } : { x: Math.cos(r), y: Math.sin(r), z: 0 };
    Object.assign(a, { pos: q, f, speed: 600 + rnd() * 1000, throttle: rnd() < 0.7 ? 1 : 0.4, bank: 0, roll: 0, phi: 0, stick: 0, wallSide: rnd() < 0.5 ? 1 : -1, revSide: 0, angSent: undefined, propSent: undefined, ramAt: undefined });
    c.run = { a, until: time + 14, f0: { ...f }, out: false }; res.flights++;
  };
  let n = 0;
  const watch = () => {
    for (const c of men) {
      const a = air(c), r = c.run;
      if (r && (!a || a !== r.a)) { if (r.pos && (over(r.pos) > 400 || r.pos.z > A.ALT_MAX + 300)) { res.lost++; } else if (r.pos && (Math.abs(r.pos.x) > GROUND.x || Math.abs(r.pos.y) > GROUND.y)) res.hit = (res.hit || 0) + 1; c.run = undefined; continue; }
      if (!a || !alive(c)) continue;
      if (!r || time > r.until) { if (r && r.out && over(a.pos) < 0) res.back++; begin(c, a, n++); continue; }
      r.pos = { ...a.pos };
      const o = over(a.pos); if (o > 0) r.out = true;
      res.most = [Math.max(res.most[0], Math.abs(a.pos.x)), Math.max(res.most[1], Math.abs(a.pos.y)), Math.max(res.most[2], a.pos.z)];
      if (Math.abs(a.pos.x) > GROUND.x || Math.abs(a.pos.y) > GROUND.y) { res.low = Math.min(res.low, a.pos.z); res.past++; if (a.pos.z < FLOOR) res.under++; }
      const dot = Math.min(1, a.f.x * r.f0.x + a.f.y * r.f0.y + a.f.z * r.f0.z); res.jerk = Math.max(res.jerk, Math.acos(dot) * 180 / Math.PI); r.f0 = { ...a.f };
    }
    if (time < SECONDS - 3) when(time + 1 / 64, watch);
  };
  when(15, watch);
  when(SECONDS - 2, () => {
    console.log('limits: ' + res.flights + ' flights outward, came home ' + res.back + ', destroyed at the wall ' + res.lost + ', hit the painted country ' + (res.hit || 0) + '; farthest ' + res.most.map((v) => v.toFixed(0)).join(' / ') + '; lowest past the edge ' + res.low.toFixed(0) + ', under ' + FLOOR + ' there ' + (100 * res.under / Math.max(1, res.past)).toFixed(1) + ' % of the time; quickest turn ' + (res.jerk * 64).toFixed(0) + ' degrees a second');
    if (res.flights < 15) fail(      // (who flies into the ground inside the map does not come back: 21 to 49 flights by the seed)
      'limits: only ' + res.flights + ' flights');
    if (res.most[0] > SKY.x || res.most[1] > SKY.y || res.most[2] > SKY.z) fail('limits: an aircraft came out of the sky brush'); else piece('inside the sky brush');
    if (res.lost > res.flights * 0.03) fail('limits: ' + res.lost + ' of ' + res.flights + ' were destroyed at the wall'); else piece('the turn home holds');
    if (res.hit) fail('limits: ' + res.hit + ' flew into the ground past the edge');
    if (res.under > res.past * 0.05) fail('limits: past the edge of the ground under ' + FLOOR + ' u for ' + (100 * res.under / res.past).toFixed(0) + ' % of the time'); else piece('nobody low past the edge');
    if (res.jerk * 64 > 80) fail('limits: the nose snaps'); else piece('no snap');
  });
}
// ------------------------------------------------------------------ bot scenarios (85_ai)
const aiBots = (team, role) => [...dbg().players.values()].filter((q) => q.team === team && q.aiRole === role && ctls[q.slot] && ctls[q.slot].bot);
const aiFlying = (team) => aiBots(team, 'pilot').filter((q) => q.air);
const aiSeated = (team) => aiBots(team, 'crew').filter((q) => q.deployed && alive(ctls[q.slot]));
const botsOf = (team) => everyone().filter((c) => c.bot && (!team || c.team === team));
const postsOf = (team) => ENTS.filter((e) => e.name && e.name.startsWith('trench_' + tagOf(team) + '_')).map((e) => ({ x: e.origin[0], y: e.origin[1], z: e.origin[2] }));
const nearPost = (c, r) => postsOf(c.team).some((q) => Math.hypot(c.pawn.pos.x - q.x, c.pawn.pos.y - q.y) < (r || 60));
const areaPts = (team, name) => (CFG.BOTS.AREAS[name] || []).map((a) => ({ x: (team === 3 ? 1 : -1) * a.x, y: a.y, z: a.z }));
// poll a condition every `every` s until it holds (then ok()) or `secs` pass (then fail(msg))
function poll(cond, secs, ok, msg, every) {
  const t0 = time;
  const step = () => { let r; try { r = cond(); } catch (e) { fail(msg + ' (threw ' + e + ')'); return; } if (r) { if (ok) ok(r); return; } if (time - t0 > secs) { fail(msg); return; } when(time + (every || 0.25), step); };
  when(time + (every || 0.25), step);
}
// a deployed infantry bot put out of play (kind: nml | lobby | far): the leash must bring it back to one of its posts
function leashPiece(kind, place, tries) {
  const D = dbg(), B = CFG.BOTS;
  const pushing = (c) => kind === 'nml' && D.barrage && D.barrage.pushUntil[c.team] > time;   // 78_barrage: a push may cross no man's land
  const b = everyone().find((c) => c.bot && onGround(c) && PR(c.slot) && PR(c.slot).role === 'infantry' && PR(c.slot).deployed && !c.god && !c.leashUsed && !pushing(c));
  if (!b && kind === 'nml' && (tries || 0) < 40 && D.barrage && [2, 3].some((tm) => D.barrage.pushUntil[tm] > time)) {   // every free bot is on a pushing side
    when(time + 2, () => leashPiece(kind, place, (tries || 0) + 1)); return;
  }
  if (!b) { fail('no deployed infantry bot for the ' + kind + ' leash'); return; }
  b.leashUsed = true; b.god = true; const life = b.pawn.spawnedAt, n0 = D.stats.botLeash[kind];
  b.pawn.pos = place(b);
  poll(() => b.pawn.spawnedAt !== life || !b.connected || (D.stats.botLeash[kind] > n0 && nearPost(b)), B.OUT_TIME + B.CHECK + B.COMBAT_GRACE + 3,
       () => { b.god = false; piece('leash: ' + kind + (b.pawn.spawnedAt === life ? '' : ' (respawned first)')); },
       'the ' + kind + ' leash left a bot out of play at ' + JSON.stringify(b.pawn.pos));
}
// a bot that hangs on the ladder to the wood is put into the wood (in game 23 Dec 2026: three men on one ladder for good)
function ladderPiece() {
  const D = dbg(), L = CFG.BOTS.LADDERS[0], b = everyone().find((c) => c.bot && onGround(c) && PR(c.slot) && PR(c.slot).role === 'infantry' && PR(c.slot).deployed && !c.god && !c.leashUsed);
  if (!b) { fail('no deployed infantry bot for the ladder'); return; }
  dbg().unlocked.add(L.area); b.leashUsed = true; b.god = true; const n0 = D.stats.ladder, sg = b.team === 3 ? 1 : -1, end = time + CFG.BOTS.LADDER_TIME + 3;
  const hold = () => { if (D.stats.ladder > n0 || time > end) return; b.pawn.pos = { x: sg * L.x, y: L.y, z: 4 }; when(time + 0.1, hold); };
  hold();
  when(end + 0.5, () => {
    b.god = false;
    if (D.stats.ladder <= n0) fail('a bot was left hanging on the ladder to the wood');
    else if (!CFG.BOTS.AREAS[L.area].some((a) => Math.hypot(b.pawn.pos.x - sg * a.x, b.pawn.pos.y - a.y) < 400)) fail('the bot from the ladder is not in the wood: ' + JSON.stringify(b.pawn.pos));
    else piece('a bot from the ladder is put into the wood');
  });
}
function leashPieces(t0) {
  when(t0, () => leashPiece('nml', () => ({ x: 0, y: 500, z: 0 })));
  when(t0 + 2, () => leashPiece('lobby', () => ({ ...lobbyT[0] ? { x: lobbyT[0].origin[0], y: lobbyT[0].origin[1], z: lobbyT[0].origin[2] } : { x: 0, y: -3000, z: -2892 } })));
  when(t0 + 4, () => leashPiece('far', (b) => ({ x: (b.team === 3 ? 1 : -1) * 6000, y: 0, z: 0 })));
}
// both sides have their script pilot up and their script crews at the table
// a tube a human crew holds is not free for a bot: want an AI crew on every other tube, up to AI.CREWS
const humanTubes = (team) => (dbg().crews ? dbg().crews[team] : []).filter((c) => [c.a, c.b].some((s) => s >= 0 && PR(s) && !PR(s).bot)).length;
const aiUp = (team) => aiFlying(team).length >= Math.min(1, CFG.AI.PILOTS) && aiSeated(team).length >= Math.min(CFG.AI.CREWS, CFG.CREWS - humanTubes(team));
function aiAtSeats(team) {
  for (const q of aiSeated(team)) { const c = ctls[q.slot], sa = one('mortarcrew_' + tagOf(team) + '_' + (q.crew + 1) + '_a'); if (!sa || Math.hypot(c.pawn.pos.x - sa.pos.x, c.pawn.pos.y - sa.pos.y) > 40 || c.pawn.mt !== MT.NONE) return false; }
  return true;
}
const PATHCMD = 'bot_path_require_reachable_goal';
if (SCEN === 'nobots') {                  // the shipped default: nobody adds bots, so none are there, no script roles, no path setting
  for (const t of [5, 60, 140]) when(t, () => {
    if (botsOf().length || quota) fail('no bots wanted: ' + botsOf().length + ' on the server, quota ' + quota);
    if ([...dbg().players.values()].some((q) => q.aiRole)) fail('no bots: a script role was handed out');
    if (stats.cmds[PATHCMD]) fail('no bots: the path setting was sent');
    piece('no bots, no script roles, no path setting');
  });
}
if (SCEN === 'addbots') {                 // only the server adds bots; the script looks at each round start whether some are there
  const roles = () => [...dbg().players.values()].filter((q) => q.aiRole).length, up = () => aiUp(2) && aiUp(3) && aiAtSeats(2) && aiAtSeats(3), there = (n, why) => { if (botsOf().length !== n) fail('addbots, ' + why + ': ' + botsOf().length + ' bots (want ' + n + ')'); };
  const botCmds = () => Object.entries(stats.cmds).filter(([w]) => w.startsWith('bot_')).map(([w, n]) => w + n).join();
  when(3, () => { const b0 = botCmds(); for (const c of everyone()) for (const l of ['!bots 0', '!bots 5', '!bots', '!bot 5', '!addbots 5', '!bot_add', '!bots on', '/bots 5']) say(c, l); if (botCmds() !== b0) fail('a chat line sent a bot command: ' + b0 + ' -> ' + botCmds()); });
  when(4, () => { if (CFG.AI.MIN_HUMANS !== 4 || CFG.AI.PILOTS !== 1 || CFG.AI.CREWS !== 2) fail('who gets script roles changed: MIN_HUMANS ' + CFG.AI.MIN_HUMANS + ', PILOTS ' + CFG.AI.PILOTS + ', CREWS ' + CFG.AI.CREWS + ' (4, 1, 2: skink52 wants it unchanged)'); });
  let reloads = 0;
  const reload = async (order) => {      // CS2's order of OnActivate and after() on a reload is unknown: both, and none
    const mem = hooks.reloadCfg.before(); hooks.reloadCfg = null; Instance._next = undefined; await loadScript(); reloads++;
    if (order === 1) hooks.activate(); hooks.reloadCfg.after(mem); if (order === 2) hooks.activate();
    tickOnce(); if (quota !== 10 || quotaMode !== 'normal') fail('a script reload (order ' + order + ') took the bots away: ' + quotaMode + ' ' + quota);
  };
  when(5, () => { if (quota !== 0) fail('a chat line changed the bots: ' + quota); if (stats.cmds[PATHCMD]) fail('the path setting was sent before a bot was there'); quota = 12; });      // bot_add x 12: CS2 raises bot_quota
  when(20, () => { there(12, 'added in the round'); if (roles()) fail('roles were handed out before a round start with bots'); if (stats.cmds[PATHCMD] !== 1) fail('the path setting did not go out with the first bot'); else piece('bots added in the round walk, no roles yet'); roundRestart(0); });
  poll(() => time > 21 && up(), 40, () => {
    piece('from the next round start they fly and run the tubes, both sides'); there(12, 'with roles'); quota = 0;
    when(time + 2, () => { there(0, 'removed by the admin'); roundRestart(1); });
    when(time + 6, () => { quota = 12; });
    when(time + 25, () => { there(12, 'added again'); if (roles()) fail('roles in a round that began without bots'); else piece('a round that began without bots hands out no roles'); roundRestart(0); });
    when(time + 27, () => poll(up, 40, () => {
      piece('roles again in the next round'); there(12, 'kept');
      const again = (o) => when(time + 0.1, async () => { await reload(o); when(time + 1, () => poll(() => roles() > 0, 15, () => { there(10, 'after a reload'); piece('a script reload keeps bots and roles'); if (o < 2) again(o + 1); else join(); }, 'addbots: roles gone after a script reload (order ' + o + ')')); });
      const join = () => { connect(ctls.findIndex((c) => !c), 2, false); connect(ctls.findIndex((c) => !c), 3, false); when(time + 6, () => { there(10, 'two people joined'); if (quota !== 10) fail('people joined and the bot number changed: ' + quota); piece('people join, the bots stay'); done = true; }); };
      quota = 10;       // the number a map start would take back: a reload must not
      when(time + 1, () => again(0));
    }, 'addbots: no roles after the second look'));
  }, 'addbots: the added bots got no aircraft and tubes after the round start');
  let done = false; when(138, () => { if (!done) fail('addbots: the last step was never reached'); quota = 0; });
  when(142, () => {
    if (stats.cmds[PATHCMD] !== 1 + reloads) fail('the path setting was sent ' + stats.cmds[PATHCMD] + ' times (want once per map start or script reload, ' + (1 + reloads) + ')'); if (stats.cmds.bot_kick) fail('the map kicked bots');
    for (const [md, n, want] of [['normal', 14, 14], ['normal', 1, 1], ['normal', 10, 0], ['fill', 10, 0], ['competitive', 1, 0], ['fill_with_minimum', 10, 0], ['normal', 0, 0], [undefined, undefined, 0]]) {
      quotaMode = md; quota = n; hooks.activate(); if (quota !== want || quotaMode !== 'normal') fail('map start with bot_quota_mode ' + md + ', bot_quota ' + n + ': ' + quotaMode + ' ' + quota + ' (want ' + want + ')');
    }
    piece('map start: the server\'s own number stays, CS2\'s game mode numbers go');
  });
}
if (SCEN === 'bots') {
  when(2, () => {
    const b = botsOf(), want = Math.max(0, ADMINFILL - HUMANS);
    if (b.length !== want) fail('quota fill: ' + b.length + ' bots for ' + HUMANS + ' humans (want ' + want + ')');
    else if (botsOf(2).length !== botsOf(3).length) fail('quota fill: uneven bots ' + botsOf(2).length + ' / ' + botsOf(3).length);
    else piece('quota fill: ' + b.length + ' bots for ' + HUMANS + ' humans');
  });
  poll(() => aiUp(2) && aiUp(3) && aiAtSeats(2) && aiAtSeats(3), 30, () => piece('AI pilot flying and AI crews at the table, both sides'), 'bots: the AI roles did not come up on both sides in 30 s');
  when(60, () => {
    let n = 0;
    for (const c of botsOf()) {
      const pr = PR(c.slot); if (!pr || pr.role !== 'infantry' || !pr.deployed || !onGround(c) || c.leashUsed) continue;
      n++;
      const o = c.pawn.pos, B = CFG.BOTS;
      if (Math.abs(o.x) < B.NML_X && Math.abs(o.y) < B.NML_Y && o.z > B.NML_ZMIN) fail('an infantry bot stands in no man\'s land');
      if (o.z < B.LOBBY_Z) fail('a deployed infantry bot stands in the briefing room');
      const inArea = [...(dbg().unlocked || [])].some((nm) => areaPts(c.team, nm).some((q) => Math.hypot(o.x - q.x, o.y - q.y) < 80));   // an opened area is a post too (aiPost)
      if (!nearPost(c, 80) && !inArea) fail('an infantry bot deployed away from every post: ' + JSON.stringify(o));
    }
    if (!n) fail('bots: no deployed infantry bot to check'); else piece('infantry bots at their posts (' + n + ')');
  });
  leashPieces(40); when(127, ladderPiece);
  when(70, () => { CFG.UNLOCKS[0].kills = 0; piece('woods opened'); });
  for (let t = 72; t < 104; t += 2) when(t, () => { for (const c of botsOf()) { const pr = PR(c.slot); if (pr && pr.role === 'infantry' && pr.deployed && alive(c) && !c.god && rnd() < 0.5) c.pawn.TakeDamage({ damage: 999, damageTypes: DT.BULLET }); } });
  for (let t = 74; t < 120; t += 3) when(t, () => {
    for (const team of [2, 3]) {
      const inArea = [...dbg().players.values()].filter((q) => q.team === team && q.bot && q.deployed && q.anchor && q.anchor.area === 'woodsopen');
      if (inArea.length > CFG.BOTS.AREA_MAX) fail('more than AREA_MAX bots of one side sent into the woods');
      for (const q of inArea) {
        const c = ctls[q.slot]; if (!alive(c) || c.leashUsed) continue;
        const ok = areaPts(team, 'woodsopen').some((a) => Math.hypot(c.pawn.pos.x - a.x, c.pawn.pos.y - a.y) < 60) || nearPost(c, 60);
        if (!ok) fail('a bot sent to the woods is neither at a woods point nor at the ladder post: ' + JSON.stringify(c.pawn.pos));
      }
    }
  });
  when(125, () => {
    const S = dbg().stats;
    if (!(S.botDeploys.area > 0)) fail('bots: no deploy into the opened woods'); else piece('bots deployed into the opened woods x' + S.botDeploys.area);
    if (!(S.aiShots > 0)) fail('bots: the AI crews fired nothing'); else piece('AI crew shots x' + S.aiShots);
    if (!(S.aiGunRounds + S.aiBombs > 0)) fail('bots: the AI pilots fired nothing'); else piece('AI pilot gun rounds / bombs ' + S.aiGunRounds + ' / ' + S.aiBombs);
  });
}
if (SCEN === 'lopsided') {
  when(3, () => {
    const t2 = everyone().filter((c) => c.team === 2), t3 = everyone().filter((c) => c.team === 3);
    if (botsOf().length !== 12 || t2.length !== 8 || t3.length !== 8) fail('lopsided: want 4 humans + 4 bots vs 8 bots, got T ' + t2.length + ' (' + botsOf(2).length + ' bots), CT ' + t3.length);
    else piece('4 humans (all T) + 12 bots: T 4 + 4, CT 8 bots');
  });
  poll(() => aiUp(3) && aiAtSeats(3), 30, () => {
    if (aiBots(2, 'pilot').length || aiBots(2, 'crew').length) fail('lopsided: the side with 4 humans got script roles');
    if (dbg().aiWanted(2, time) || !dbg().aiWanted(3, time)) fail('lopsided: aiWanted wrong (T ' + dbg().aiWanted(2, time) + ', CT ' + dbg().aiWanted(3, time) + ')');
    piece('the all-bot side runs its pilot and crews; the side at the threshold does not');
  }, 'lopsided: the all-bot side got no AI pilot / crews in 30 s');
  when(130, () => { if (!(dbg().stats.aiShots > 0)) fail('lopsided: the all-bot side\'s crews fired nothing'); else piece('CT AI crew shots x' + dbg().stats.aiShots); });
}
if (SCEN === 'full') {
  for (const t of [5, 60, 140]) when(t, () => {
    const b = botsOf().length, D = dbg();
    if (b) fail('full server: ' + b + ' bots joined with ' + HUMANS + ' humans');
    if ([...D.players.values()].some((q) => q.aiRole)) fail('full server: a script role was handed out');
    if (D.stats.aiPilots || D.stats.aiCrews) fail('full server: AI roles counted');
    piece('32v32 humans: no bots, no script roles');
  });
}
if (SCEN === 'yield') {
  const T_ = 2;
  when(1, () => { CFG.AI.PILOTS = 5; CFG.AI.CREWS = 0; CFG.AI.MAX_SHARE = 1; });
  poll(() => dbg().points && dbg().points.aircraft[T_].every((a) => a.pilot >= 0 && PR(a.pilot) && PR(a.pilot).aiRole === 'pilot'), 40, () => {
    piece('all 5 T aircraft flown by script pilots');
    // (a) mid-flight: a human asks for the air in the field (waits for his next deploy), dies, and at the deploy takes a bot's aircraft
    const h = humansOf(T_).find((c) => alive(c) && PR(c.slot).deployed && !PR(c.slot).air && PR(c.slot).role === 'infantry');   // a crewman at his pit takes no damage
    if (!h) { fail('yield: no T human on the ground'); return; }
    const held = new Map(dbg().points.aircraft[T_].map((a) => [a, a.pilot]));
    say(h, '!air'); h.pawn.TakeDamage({ damage: 999, damageTypes: DT.BULLET });
    poll(() => PR(h.slot) && PR(h.slot).air, 10, () => {
      const ac = PR(h.slot).air.ac, was = held.get(ac), q = PR(was), c = ctls[was];
      if (ac.pilot !== h.slot) fail('yield: the aircraft does not point at the human');
      if (!q || !c || !c.bot) { fail('yield: the human got an aircraft no bot held'); return; }
      if (q.air || q.aiRole || q.role !== 'infantry') fail('yield: the bot still flies / keeps its role');
      if (alive(c) && (c.pawn.scale !== 1 || c.pawn.mt !== MT.WALK || !q.deployed || !nearPost(c))) fail('yield: the bot was not put back on its feet at a post');
      if (dbg().stats.yields.air !== 1) fail('yield: ' + dbg().stats.yields.air + ' aircraft hand-overs counted');
      if (aiFlying(T_).length !== 4) fail('yield: ' + aiFlying(T_).length + ' script pilots still flying (want 4)');
      piece('human takes a bot-held aircraft mid-flight (same tick)');
      when(time + 3, groundPiece);
    }, 'yield: the human who asked for the air got no aircraft', 1 / 64);
  }, 'yield: the script pilots never held all 5 T aircraft');
  // (b) on the ground: a script pilot is shot down; while he waits in the briefing room his aircraft stands at its park and a human
  //     who asked takes it; the bot, finding none free, deploys as infantry
  function groundPiece() {
    // wait for a script pilot in the air and the second T human alive on the ground (the rate model may have just shot him)
    const ready = () => aiFlying(T_)[0] && humansOf(T_).find((c) => alive(c) && PR(c.slot) && PR(c.slot).deployed && !PR(c.slot).air);
    if (!ready()) { poll(ready, 20, groundPiece, 'yield (ground): no script pilot / no second T human on the ground for 20 s'); return; }
    const b = aiFlying(T_)[0], h2 = humansOf(T_).find((c) => alive(c) && PR(c.slot) && PR(c.slot).deployed && !PR(c.slot).air);
    const bc = ctls[b.slot], ac = b.air.ac, killer = everyone().find((c) => c.team !== T_ && alive(c)), life2 = h2.pawn.spawnedAt;
    say(h2, '!air'); h2.pawn.TakeDamage({ damage: 999, damageTypes: DT.BULLET, attacker: killer && killer.pawn });
    when(time + 0.5, () => {
      const lifeB = bc.pawn.spawnedAt; const by = everyone().find((c) => c.team !== T_ && alive(c));   // (the first killer may have died in that half second)
      bc.pawn.TakeDamage({ damage: 999, damageTypes: DT.BULLET, attacker: by && by.pawn });
      if (bc.pawn.hp > 0) { fail('yield (ground): the script pilot could not be shot down'); return; }
      // both back from the briefing room: the human deploys first (he died 0.5 s earlier) and takes the parked aircraft
      poll(() => h2.pawn.spawnedAt !== life2 && bc.pawn.spawnedAt !== lifeB && PR(h2.slot).deployed && PR(b.slot) && PR(b.slot).deployed, 10, () => {
        const q = PR(b.slot);
        if (!PR(h2.slot).air) fail('yield (ground): the human who asked did not fly');
        if (q.air && q.air.ac === PR(h2.slot).air.ac) fail('yield (ground): two players on one aircraft');
        if (q.aiRole === 'pilot' && q.air) fail('yield (ground): the bot flies again while a human waited');
        if (PR(h2.slot).air && PR(h2.slot).air.ac !== ac) fail('yield (ground): the human did not get the parked aircraft of the bot');
        if (!q.air && (q.aiRole || q.role !== 'infantry')) fail('yield (ground): the bot without an aircraft kept its pilot role');
        piece('human takes a bot\'s parked aircraft (bot ' + (q.air ? 'flies another' : 'deploys as infantry') + ')');
        when(time + 2, seatPiece);
      }, 'yield (ground): no hand-over within 10 s', 1 / 64);
    });
  }
  // (c) a mortar seat: script crews in every T pit (CFG.CREWS: 2 since the short front); a human asks for the mortar and takes a seat a bot ran, the same tick
  function seatPiece() {
    CFG.AI.PILOTS = 0; CFG.AI.CREWS = CFG.CREWS;
    poll(() => dbg().crews[T_].every((c) => { const q = c.a >= 0 ? PR(c.a) : undefined; return q && q.aiRole === 'crew'; }), 20, () => {
      piece('all T crews run by script bots');
      const h = humansOf(T_).find((c) => alive(c)); if (!h) { fail('yield (seat): no T human'); return; }
      const before = new Map(dbg().crews[T_].map((c, k) => [k, c.a]));
      const foe = everyone().find((c) => c.team !== T_ && alive(c));          // a pilot in the air only takes enemy damage (the guard)
      say(h, '!mortar'); h.pawn.TakeDamage({ damage: 999, damageTypes: DT.BULLET, attacker: foe && foe.pawn });
      poll(() => PR(h.slot) && PR(h.slot).role === 'mortar', 12, () => {
        const pr = PR(h.slot), k = pr.crew, cr = dbg().crews[T_][k], was = before.get(k), q = PR(was), c = ctls[was];
        if (cr.a !== h.slot && cr.b !== h.slot) fail('yield (seat): the crew does not point at the human');
        if (cr.a >= 0 && cr.b >= 0) fail('yield (seat): the human shares the tube with the bot');
        if (q && (q.aiRole || q.role === 'mortar' || q.crew >= 0)) fail('yield (seat): the bot kept the seat or its role');
        if (c && alive(c) && q && q.deployed && c.pawn.mt === MT.NONE) fail('yield (seat): the bot was left frozen at the table');
        if (cr.ai) fail('yield (seat): the crew kept the bot\'s AI state');
        if (dbg().stats.yields.seat !== 1) fail('yield (seat): ' + dbg().stats.yields.seat + ' seat hand-overs counted');
        piece('human takes a bot-held mortar seat (same tick)');
      }, 'yield (seat): the human who asked never got a seat', 1 / 64);
    }, 'yield (seat): the script crews never held all the T pits');
  }
}
if (SCEN === 'threshold') {
  const T_ = 2, added = [];
  poll(() => aiUp(T_) && aiUp(3), 30, () => {
    piece('T and CT run script roles with 2 humans each');
    const flyer = aiFlying(T_)[0], seated = aiSeated(T_).map((q) => q.slot);
    for (let i = 0; i < 2; i++) { const s = ctls.findIndex((c) => !c); added.push(connect(s, T_, false)); }
    fillBots();
    poll(() => !aiBots(T_, 'pilot').length && !aiBots(T_, 'crew').length, 6, () => {
      const D = dbg();
      if (flyer && PR(flyer.slot) && PR(flyer.slot).air) fail('threshold: the script pilot still flies');
      for (const ac of D.points.aircraft[T_]) if (ac.pilot >= 0 && ctls[ac.pilot] && ctls[ac.pilot].bot) fail('threshold: a T aircraft still held by a bot');
      for (const c of D.crews[T_]) for (const s of [c.a, c.b]) if (s >= 0 && ctls[s] && ctls[s].bot) fail('threshold: a T pit still held by a bot');
      for (const s of seated) { const c = ctls[s]; if (c && alive(c) && c.pawn.mt === MT.NONE) fail('threshold: a released crew bot left frozen'); }
      if (!aiUp(3)) fail('threshold: CT (2 humans) lost its script roles');
      piece('T reached 4 humans: its script roles released (' + D.stats.aiReleased.humans + ')');
      when(time + 5, () => {
        // they leave; CS2 may keep a disconnected player's controller in the slot (IsConnected false): it is nobody, and no human
        for (const c of added) { disconnect(c, 'left'); linger[c.slot] = c; }
        fillBots();
        poll(() => aiUp(T_), 25, () => piece('T back to 2 humans: script roles again'), 'threshold: the script roles did not come back after the humans left');
      });
    }, 'threshold: T kept its script roles with 4 humans');
  }, 'threshold: the script roles did not come up');
}
if (SCEN === 'botround') {
  const restart = (order, next) => poll(() => aiUp(2) && aiUp(3) && aiAtSeats(2) && aiAtSeats(3), 40, () => {
    const D = dbg(), shots0 = D.stats.aiShots, sorties0 = D.stats.aiSorties;
    roundRestart(order);
    for (const pr of D.players.values()) if (pr.air) fail('restart left a script pilot flying');
    for (const team of [2, 3]) for (const c of D.crews[team]) if (c.ai) fail('restart left a crew\'s AI state');
    piece('restart (order ' + order + ') with script pilots up and crews at the table');
    poll(() => aiUp(2) && aiUp(3) && aiAtSeats(2) && aiAtSeats(3) && D.stats.aiSorties > sorties0, 20, () => {
      piece('script roles back after the restart (order ' + order + ')');
      poll(() => D.stats.aiShots > shots0, 40, () => { piece('script crews fire again (order ' + order + ')'); if (next) next(); }, 'botround: no AI crew shot after the restart');
    }, 'botround: the script roles did not come back after the restart');
  }, 'botround: the script roles were not up before the restart');
  when(1, () => restart(0, () => restart(1)));
}

if (SCEN === 'handover') {
  // a slot changes hands with no disconnect event (CS2 kicks a bot for a joining human: docs/reference/cs2-gotchas.md, cs_script-notes):
  // the newcomer must start on a record of his own: no script role, crew seat, aircraft, kills or HUD of the last holder
  const takeSlot = (old, bot) => {
    const slot = old.slot;
    old.connected = false; old.pawn.valid = false;                     // the old controller is gone, and no OnPlayerDisconnect comes
    let st = hudState.get(slot); if (!st) hudState.set(slot, st = new Map()); st.set('tw_fly.stale', true);   // the last holder's HUD
    const n = connect(slot, old.team, bot); n.fresh = true; stats.churn['hand-over'] = (stats.churn['hand-over'] || 0) + 1;
    return n;
  };
  poll(() => aiUp(2) && aiUp(3) && aiAtSeats(2) && aiAtSeats(3), 30, () => {
    const cases = [];
    for (const [q, what] of [[aiSeated(2)[0], 'AI crewman -> human'], [aiFlying(3)[0], 'AI pilot -> human']]) {
      if (!q) { fail('handover: no ' + what); continue; }
      const gen = q.gen, team = q.team, crew = q.crew, ac = q.air ? q.air.ac : undefined;
      cases.push({ n: takeSlot(ctls[q.slot], false), gen, team, crew, ac, what });
    }
    const h = humansOf(2).find((c) => alive(c) && PR(c.slot) && PR(c.slot).deployed);
    if (h) { const pr = PR(h.slot); pr.kills = 7; cases.push({ gen: pr.gen, team: 2, crew: pr.role === 'mortar' ? pr.crew : -1, ac: pr.air ? pr.air.ac : undefined, what: 'human -> human', n: takeSlot(h, false) }); }
    poll(() => cases.every((k) => alive(k.n) && PR(k.n.slot) && PR(k.n.slot).deployed && time - k.n.pawn.spawnedAt > 0.5), 12, () => {
      const D = dbg();
      for (const k of cases) {
        const c = k.n, pr = PR(c.slot);
        if (pr.gen === k.gen) fail('handover (' + k.what + '): the newcomer in slot ' + c.slot + ' plays on the last holder\'s record');
        if (pr.aiRole) fail('handover (' + k.what + '): the human newcomer has the script role ' + pr.aiRole);
        if (pr.kills) fail('handover (' + k.what + '): the newcomer inherited ' + pr.kills + ' kills');
        if (c.pawn.mt === MT.NONE && !pr.inSight && !pr.air) fail('handover (' + k.what + '): the newcomer is frozen (move type NONE)');
        if (k.ac && k.ac.pilot === c.slot && !(pr.air && pr.air.ac === k.ac)) fail('handover (' + k.what + '): the last holder\'s aircraft still points at the slot');
        if (k.crew >= 0) { const cr = D.crews[k.team][k.crew]; if ((cr.a === c.slot || cr.b === c.slot) && pr.crew !== k.crew) fail('handover (' + k.what + '): the last holder\'s seat still points at the slot'); }
        const st = hudState.get(c.slot); if (st && st.get('tw_fly.stale')) fail('handover (' + k.what + '): the newcomer kept the last holder\'s HUD');
        piece('slot hand-over with no disconnect event: ' + k.what);
      }
    }, 'handover: the newcomers never deployed');
  }, 'handover: the script roles did not come up');
}

if (SCEN === 'hudstuck') {
  // skink52 13 Dec 2026: the orders sheet stayed up after joining ("Moving up in 0s"). 40_hud hudGuard must take it down whatever happens:
  // (a) the hide sent at deploy is lost (client): the scrub sends it again; (b) deploy throws: the sheet goes down, the deploy is retried;
  // (c) the countdown never ends: the hard stop after BRIEF_MAX; (d) a toast whose hide is lost
  const F = CFG.HUD_FAILSAFE;
  const on = (c, id) => { const st = hudState.get(c.slot); return !!(st && st.get(id + '.show')); };
  const kill = (c) => c.pawn.TakeDamage({ damage: 500, damageTypes: DT.FALL });
  poll(() => humansOf().filter((c) => alive(c) && c.ready && PR(c.slot) && PR(c.slot).deployed && PR(c.slot).role === 'infantry' && !PR(c.slot).air).length >= 4, 30, () => {
    const [a, b, d, e] = humansOf().filter((c) => alive(c) && c.ready && PR(c.slot) && PR(c.slot).deployed && PR(c.slot).role === 'infantry' && !PR(c.slot).air);
    // (a)
    kill(a);                                     // (armed once the sheet is up: the scrub would use it on the hidden sheet before)
    poll(() => alive(a) && !PR(a.slot).deployed && on(a, 'tw_brief'), 15, () => dropNext.set(a.slot + '|tw_brief.show', 1), 'hudstuck (a): never back in the briefing room');
    poll(() => PR(a.slot).deployed && dropNext.get(a.slot + '|tw_brief.show') === 0, 20, () => {
      if (!on(a, 'tw_brief')) fail('hudstuck (a): the lost hide was not lost (mock)');
      poll(() => !on(a, 'tw_brief'), F.SCRUB + 3, () => piece('orders sheet: a lost hide is sent again'), 'hudstuck (a): orders sheet stuck on screen after deploy (slot ' + a.slot + ')');
    }, 'hudstuck (a): never deployed with the hide lost');
    // (b)
    let fails = 2; const tp = b.pawn.Teleport;
    b.pawn.Teleport = function (o) { const pr = PR(b.slot); if (pr && !pr.deployed && fails > 0) { fails--; throw new Error('mock: teleport failed'); } return tp.call(this, o); };
    kill(b);
    poll(() => fails === 0, 15, () => {
      const t0 = time;
      poll(() => !on(b, 'tw_brief'), F.BRIEF_OVER + 1, () => {
        poll(() => PR(b.slot).deployed, 10, () => { b.pawn.Teleport = tp; if (!on(b, 'tw_brief')) piece('orders sheet: a failed deploy takes it down and is retried'); else fail('hudstuck (b): sheet up after the retried deploy'); },
          'hudstuck (b): the failed deploy was never retried');
      }, 'hudstuck (b): orders sheet stuck after a failed deploy (slot ' + b.slot + ')');
    }, 'hudstuck (b): the deploy never failed (mock)');
    // (c)
    kill(d);
    poll(() => alive(d) && PR(d.slot) && !PR(d.slot).deployed && on(d, 'tw_brief'), 15, () => {
      PR(d.slot).deployAt = time + 120;
      poll(() => !on(d, 'tw_brief'), F.BRIEF_MAX + 3, () => {
        when(time + 2, () => {
          if (on(d, 'tw_brief')) fail('hudstuck (c): the orders sheet came back after the hard stop');
          PR(d.slot).deployAt = time;
          poll(() => PR(d.slot).deployed, 5, () => piece('orders sheet: hard stop after ' + F.BRIEF_MAX + ' s'), 'hudstuck (c): no deploy after the stall');
        });
      }, 'hudstuck (c): orders sheet still up past ' + F.BRIEF_MAX + ' s');
    }, 'hudstuck (c): never back in the briefing room');
    // (d)
    poll(() => on(e, 'tw_toast') === false && PR(e.slot).deployed, 10, () => {
      const pr = PR(e.slot); dropNext.set(e.slot + '|tw_toast.show', 1);
      dbg().toast(pr, 'hudstuck test', 1);
      poll(() => dropNext.get(e.slot + '|tw_toast.show') === 0, 5, () => {
        if (!on(e, 'tw_toast')) fail('hudstuck (d): toast lost hide not set up');
        poll(() => !on(e, 'tw_toast'), F.SCRUB + 3, () => piece('toast: a lost hide is sent again'), 'hudstuck (d): toast stuck');
      }, 'hudstuck (d): toast never hidden');
    }, 'hudstuck (d): no quiet moment for the toast');
  }, 'hudstuck: no 4 deployed humans');
}

if (SCEN === 'sabgas') {
  // a tube with a gas round in it is sabotaged: is the gas gone too?
  const D = dbg(), G = CFG.GAS; let gun, ct;
  const note = (c) => D.gasNote(PR(c.slot), time), crew = () => D.crews[2][PR(gun.slot).crew];
  const atBox = (c) => { const b = D.points.seatB[2][PR(c.slot).crew].pos; c.pawn.pos = { ...b }; c.pawn.keys = 0; tickOnce(); return hudText(c, 'tw_prompt_text'); };
  when(1, () => { nofight = true; [gun, ct] = sort([[2, 'mortar'], [3, 'infantry']]); });
  when(20, () => {
    gun.god = true; gun.drive = (c) => { if (tick % 128 === 0) c.pawn.eye = { ...c.pawn.eye, yaw: c.pawn.eye.yaw + 3 }; };
    const c = crew(), pit = D.pitPos(2, PR(gun.slot).crew); PR(gun.slot).gasLife = { at: PR(gun.slot).deployedAt, n: G.UNLOCK }; c.gasAt = 0; D.shells.length = 0;
    c.loaded = true; c.gasLoaded = true;                                     // what 70_mortar does when he puts the gas round in
    ct.god = true; ct.pawn.pos = { x: pit.x + 30, y: pit.y, z: pit.z }; ct.spiking = time + 4;
    when(time + 5, () => {
      const box = atBox(gun); console.log('sabgas: spiked ' + (c.spikedUntil > time) + ', loaded ' + c.loaded + ', gasLoaded ' + c.gasLoaded + ', card "' + note(gun) + '", at the box "' + box + '"');
      if (c.gasLoaded) fail('sabgas: the gas round outlived the sabotage'); else piece('gas gone');
    });
    // the same state on a crew run by the server
    for (const tm of [2, 3]) for (const k of [0, 1]) { const q = D.crews[tm][k], pl = q.a >= 0 ? PR(q.a) : undefined; if (q !== c && pl && pl.bot && q.b < 0) { const n0 = D.stats.gasShells, a0 = D.stats.aiGas; q.loaded = false; q.gasLoaded = true; q.gasAt = time + 999; q.ai = { state: 'load', at: time, cluster: 0 }; q.target = { x: 0, y: 0 };
      when(time + 6, () => { const n = D.stats.gasShells - n0, a = D.stats.aiGas - a0; console.log('sabgas: AI crew ' + tm + '/' + k + ': gas shells fired ' + n + ', of them chosen by it ' + a); if (n > a) fail('sabgas: an AI crew fired a gas round nobody chose'); }); return; } }
    console.log('sabgas: no AI crew on a tube');
  });
}
// ------------------------------------------------------------------ a shell and a cloud of an earlier life, bots wedged together (24 Dec 2026)
if (SCEN === 'lives') {
  const D = dbg(); let g, h;
  const foes = (x) => { const v = everyone().filter((c) => c.team === 3 && onGround(c) && !c.used && PR(c.slot).deployed && PR(c.slot).role === 'infantry').slice(0, 3); v.forEach((c) => { c.used = true; c.hold = true; }); return v; };
  when(1, () => { nofight = true; [g, h] = sort([[2, 'mortar'], [2, 'mortar']]); });
  poll(() => g && [g, h].every((c) => alive(c) && PR(c.slot).deployed && PR(c.slot).role === 'mortar'), 40, () => {
    g.drive = () => {}; h.drive = () => {}; const k = PR(g.slot).crew, cr = D.crews[2][k], z = groundAt(300, 900), vs = foes();
    vs.forEach((v, i) => { v.god = false; v.pawn.pos = { x: 300 + i * 20, y: 900, z }; v.pawn.hp = 100; });
    cr.loaded = true; cr.gasLoaded = false; cr.cooldown = 0; cr.target = { x: 300, y: 900 }; cr.loader = g.slot; cr.loaderGen = PR(g.slot).gen;
    if (!D.fireMortar(2, k, g.slot)) { fail('lives: the tube refused'); return; }
    const sh = D.shells[D.shells.length - 1], flight = sh.t - time; sh.x = 320; sh.y = 900;
    g.god = false; g.pawn.hp = 0; say(g, '!infantry'); die(g.pawn, undefined);
    when(time + flight + 0.2, () => { const r = PR(g.slot); if (vs.every(alive)) fail('lives: the shell killed nobody'); if (!r.deployed) fail('lives: he is not out again'); if (r.streak || r.upgraded) fail('lives: the old shell gave the new life a streak of ' + r.streak); else piece('shell of an earlier life: no streak'); });
    D.gasStart({ team: 2, firerSlot: h.slot, firerGen: PR(h.slot).gen, firerLife: PR(h.slot).deployedAt }, { x: -300, y: 900, z: groundAt(-300, 900) + 8 });
    say(h, '!infantry'); h.god = false; h.pawn.hp = 0; die(h.pawn, undefined); const ws = foes();
    when(time + 5, () => { const q = D.gas().clouds.find((x) => x.firerSlot === h.slot); if (!q) { fail('lives: no cloud'); return; } ws.forEach((v, i) => { v.god = false; v.pawn.hp = 10; v.pawn.pos = { x: q.x + 20 * i, y: q.y, z: groundAt(q.x, q.y) }; }); });
    when(time + 13, () => { const r = PR(h.slot); if (!D.stats.killsBy.gas) fail('lives: the cloud killed nobody'); if (r.streak || r.upgraded) fail('lives: the old cloud gave the new life a streak'); else piece('cloud of an earlier life: no streak'); });
  }, 'lives: no gunners');
  // two bots of one side wedged together away from their posts, no human near: one of them goes to a post
  when(60, () => {
    const l = everyone().filter((c) => c.bot && !c.used && c.team === 3 && onGround(c) && PR(c.slot).deployed && PR(c.slot).role === 'infantry').slice(0, 2); if (l.length < 2) { fail('lives: no two bots for the jam'); return; }
    const J = CFG.BOTS.JAM, at = { x: 1791, y: -650, z: groundAt(1791, -650) }, n0 = D.stats.botLeash.jam, hold_ = time + J.TIME + 6;
    for (const c of everyone()) if (!c.bot && alive(c) && Math.hypot(c.pawn.pos.x - at.x, c.pawn.pos.y - at.y) < J.HUMAN + 100) c.pawn.pos = { x: -1791, y: 0, z: groundAt(-1791, 0) };
    l.forEach((c, i) => { c.used = true; c.god = true; const r = PR(c.slot); r.anchor = { area: '', pos: { x: 1791, y: 600, z: at.z } }; const pin = () => { if (D.stats.botLeash.jam > n0 || time > hold_) return; c.pawn.pos = { x: at.x + 30 * i, y: at.y, z: at.z }; when(time + 0.1, pin); }; pin(); });
    when(hold_ + 1, () => { const n = D.stats.botLeash.jam - n0; if (n < 1) fail('lives: two wedged bots were left there'); else piece('wedged bots parted'); });
  });
}
// ------------------------------------------------------------------ the small HUD plates (24 Dec 2026)
if (SCEN === 'plates') {
  const D = dbg(), st = (c, k) => { const s = hudState.get(c.slot); return !!(s && s.get(k)); }, seen = new Set();
  poll(() => { for (const c of humansOf()) if (hudText(c, 'tw_info_title') === 'TRENCH WARFARE' && st(c, 'tw_info.show')) seen.add(c); return seen.size >= 4; }, 20, () => {
    const c = [...seen][0], l = [1, 2, 3, 4, 5].map((k) => hudText(c, 'tw_info_l' + k)), all = l.join(' ');
    if (!/Victory points win/.test(l[0]) || !new RegExp(CFG.STREAK_UPGRADE + ' kills in one life').test(all) || !new RegExp(CFG.GAS.UNLOCK + ' kills in one life: gas').test(all)) fail('plates: the first card says "' + l.join(' | ') + '"');
    else if (l.some((x) => x.length > 46)) fail('plates: a line of the first card is too long for it'); else piece('first card: how to win, what kills earn');
    if (/Shop/.test(all) !== !!(D.shop && D.shop.on)) fail('plates: the card names a shop this server does not have'); else piece('no shop line without a shop');
  }, 'plates: nobody saw the first card');
  // an empty CS2 server starts the match again just after the first man joined: the card must come back
  if (!opt.norestart) when(3, () => { const had = humansOf().filter((c) => st(c, 'tw_info.show')).length; roundRestart(1, true, () => ''); when(time + 2, () => { const n = humansOf().filter((c) => st(c, 'tw_info.show') && hudText(c, 'tw_info_title') === 'TRENCH WARFARE').length; if (n < had) fail('plates: the first card stood on ' + had + ' screens, after a restart on ' + n); else piece('first card comes back after a restart'); }); });
  const men = () => humansOf().filter((c) => alive(c) && c.ready && PR(c.slot) && PR(c.slot).deployed && !PR(c.slot).air);
  poll(() => men().length >= 4 && time > 12, 40, () => {
    const c = men()[0], pr = PR(c.slot); D.front.score[2] = 7; D.front.score[3] = 12;
    when(time + 1.5, () => {
      const L = +hudText(c, 'tw_sc_l'), R = +hudText(c, 'tw_sc_r'); if (L !== D.front.score[3] || R !== D.front.score[2] || L < 12) fail('plates: the plank says ' + L + ' and ' + R + ', want British ' + D.front.score[3] + ' left, Germans ' + D.front.score[2] + ' right, as CS2 has its sides'); else piece('points: British left, Germans right');
      for (const [text, z] of [['Bomb away', 'z1'], ['Raider stopped  +12', 'z2'], ['Shop uniform changed for another role', '']]) {
        for (let n = 0; n < 5; n++) { D.toast(pr, text, 2); for (let i = 0; i < 40; i++) tickOnce(); if (hudText(c, 'tw_toast_text') === text) break; }      // (a message of the battle may take its place: again)
        const got = ['z1', 'z2', 'z3'].filter((k) => st(c, 'tw_toast.' + k)).join(' '); if (got !== z) fail('plates: "' + text + '" stands on slat "' + got + '", want "' + z + '"'); else piece('slat width follows the text');
      }
    });
  }, 'plates: no 4 men at the front');
  when(SECONDS - 1, () => { for (const c of humansOf()) if (/   GAS/.test(hudText(c, 'tw_t_tube'))) { fail('plates: the gas shell runs off the plotting board: "' + hudText(c, 'tw_t_tube') + '"'); break; } });
  const said = new Set(); const watch = () => { for (const c of humansOf()) said.add(hudText(c, 'tw_banner_title') + ' / ' + hudText(c, 'tw_banner_sub')); if (time < SECONDS - 2) when(time + 1, watch); }; watch();
  when(SECONDS - 1, () => { if ([...said].some((x) => /into the dugouts/i.test(x))) fail('plates: a headline still sends men into the dugouts'); });
}

// ------------------------------------------------------------------ the server plugin (35_server, 36_shop; docs/SERVER_SHOP.md)
// what a human of a side gets from the map itself: the new list as far as its models are in the map, else the old one
const normalLook = (c) => { const has = (l) => (l || []).filter((x) => mapModels.has(x)), l = has(CFG.UNIFORMS[c.team]).length ? has(CFG.UNIFORMS[c.team]) : has(CFG.UNIFORMS_OLD[c.team]); return l.length ? l[c.slot % l.length] : STOCK; };
const itemModel = (id) => modelOf(plugin.catalog.get(id));
const toastOf = (c) => { for (const h of hudList) { const x = h.pk.text.get(c.slot); if (x && x.get('tw_toast_text')) return x.get('tw_toast_text'); } const r = PR(c.slot) && PR(c.slot).hud.get('tw_toast_text'); return r ? r.t : ''; };   // (after a new round: the script's own record)
const inLobby = (c) => alive(c) && PR(c.slot) && !PR(c.slot).deployed && !PR(c.slot).air;
const rifleman = (team, not) => humansOf(team).find((c) => onGround(c) && PR(c.slot) && PR(c.slot).deployed && PR(c.slot).role === 'infantry' && !c.used && !(not || []).includes(c));
const kill = (c) => { c.god = false; c.pawn.TakeDamage({ damage: 9999, damageTypes: DT.BULLET }); };
const lines = (op, slot) => (plugin ? plugin.said : []).filter((l) => l.w[1] === op && (slot === undefined || +l.w[0] === slot)).map((l) => l.w.join(' '));
const wantLook = (c, m, what) => { if (c.pawn.model !== m) fail(SCEN + ': ' + what + ': slot ' + c.slot + ' wears ' + path.basename(c.pawn.model) + ', want ' + path.basename(m)); else piece(what); };
// he dies and is looked at in his next life, in the briefing room once the uniform must be on
function nextLife(c, fn) { const t0 = time; say(c, '!infantry'); if (alive(c)) kill(c); poll(() => inLobby(c) && c.pawn.spawnedAt > t0 && time - c.pawn.spawnedAt > 0.4, 8, () => { c.god = true; fn(); }, SCEN + ': slot ' + c.slot + ' never came back to the briefing room', 0.1); }
const pingNow = () => { dbg().srv.pingAt = -99; };                  // the next ping goes out in the next tick (a test need not wait 10 s for it)
const stayPut = (c) => { c.used = true; c.god = true; };
const letGo = (c) => { c.used = false; c.god = false; };           // the next pieces may use him again

if (SCEN === 'nades') {
  // grenades a server plugin gives (50_roles heldGrenades): the kit of a deploy and of a swap in the same life keeps them, a pilot gets his
  // back when he is on foot again in the same life (here: recalled for doing nothing), a new life has none, and a man who has none gets none
  const G = ['weapon_hegrenade', 'weapon_smokegrenade', 'weapon_incgrenade'], has = (c) => G.filter((n) => c.pawn.FindWeapon(n)).length;
  const want = (c, n, what) => { if (has(c) !== n) fail('nades: ' + what + ': slot ' + c.slot + ' has ' + has(c) + ' grenades, want ' + n); else piece(what); };
  poll(() => rifleman(2) && rifleman(3), 30, () => {
    for (const c of [rifleman(2), rifleman(3)]) { stayPut(c);
      nextLife(c, () => {
        want(c, 0, 'a new life has none');
        for (const n of G) c.pawn.GiveNamedItem(n, false);
        poll(() => PR(c.slot).deployed, 20, () => {
          want(c, 3, 'kept through the deploy');
          if (!c.pawn.FindWeapon(CFG.INF_RIFLE[c.team])) fail('nades: no rifle beside the grenades');
          let asked = 0;                                             // neither under fire, nor on the cooldown, nor every seat taken
          poll(() => { const r = PR(c.slot); if (r.role === 'mortar' && r.deployed) return true;
            if (time - asked > 1.5) { asked = time; for (const q of humansOf(c.team)) if (PR(q.slot) && PR(q.slot).role === 'mortar' && PR(q.slot).deployed) { PR(q.slot).lastFight = PR(q.slot).roleSwapAt = -99; say(q, '!infantry'); break; }
              r.lastFight = r.roleSwapAt = -99; say(c, '!mortar'); }
            return false; }, 30, () => {
            want(c, 3, 'kept through a swap in the same life');
            when(time + 2, () => (PR(c.slot).lastFight = PR(c.slot).roleSwapAt = -99, nextLife)(c, () => {   // (back to the rifle first: in his pit nothing but an enemy hurts him)
              for (const n of G) c.pawn.GiveNamedItem(n, false);
              say(c, '!air');
              poll(() => PR(c.slot).air, 25, () => { want(c, 0, 'a pilot has none'); c.god = true;
                poll(() => { const r = PR(c.slot); if (r.air) { r.lastActive = -999; const e = c.pawn.GetEyeAngles(); if (r.lastEye) r.lastEye = { ...r.lastEye, yaw: e.yaw, pitch: e.pitch }; } return !r.air && r.role === 'infantry'; }, 20,
                  () => { c.god = false; want(c, 3, 'back on foot in the same life: a pilot has his again'); }, 'nades: slot ' + c.slot + ' was never recalled');
              }, 'nades: slot ' + c.slot + ' never flew');
            }));
          }, 'nades: slot ' + c.slot + ' never got to a mortar');
        }, 'nades: never deployed');
      });
    }
  }, 'nades: no rifleman on each side');
}
if (SCEN === 'rifles') {
  // the streak rifle of each side (T Mondragon = weapon_scar20, CT Winchester = weapon_g3sg1; until 23 Dec 2026 T had the g3sg1, CT a Lewis gun on the scar20):
  // earned with the third kill, SHIFT+E and !swap, rounds kept per class, kept through a mortar crew and back, the other side's rifle in his
  // hands, a change of side alive, a give that CS2 refuses or throws, and a rifle that a server plugin takes away a tick after the give
  const WANT = { 2: ['weapon_awp', 'weapon_scar20', 'Mondragon self-loader'], 3: ['weapon_ssg08', 'weapon_g3sg1', 'Winchester 1907'] };
  for (const t of [2, 3]) if (CFG.INF_RIFLE[t] !== WANT[t][0] || CFG.UPGRADE[t] !== WANT[t][1] || CFG.UPGRADE_NAME[t] !== WANT[t][2]) fail('rifles: CONFIG names other guns for team ' + t);
  const base = (c) => CFG.INF_RIFLE[c.team], up = (c) => CFG.UPGRADE[c.team], done = new Set();
  const holds = (c, n, clip, res, what) => {
    const g = longGuns(c), w = g[0], ok = g.length === 1 && w.n === n && c.pawn.active === w && (clip === undefined || (w.clip === clip && w.res === res));
    if (!ok) fail('rifles: ' + tagOf(c.team) + ' ' + what + ': holds ' + (g.map((x) => x.n + ' ' + x.clip + '/' + x.res).join(' + ') || 'no rifle') + ', want ' + n + (clip === undefined ? '' : ' ' + clip + '/' + res));
    else piece(tagOf(c.team) + ': ' + what);
  };
  const full = (c, n, what) => holds(c, n, ...MAGS[n], what);
  const hud = (c, id) => { const r = PR(c.slot).hud.get(id); return r ? r.t : ''; };
  // his next n kills, one a tick, each on another enemy out in the field
  const kills = (c, n, fn) => {
    const next = () => {
      if (n-- <= 0) return fn();
      let v; poll(() => (v = everyone().find((q) => q.team !== c.team && q.team >= 2 && onGround(q) && !q.god && !q.used && PR(q.slot).deployed)), 20, () => {
        curSrc = 'rifle'; v.pawn.TakeDamage({ damage: 900, damageTypes: DT.BULLET, attacker: c.pawn, inflictor: c.pawn, weapon: c.pawn.active }); curSrc = ''; next();
      }, 'rifles: no enemy to shoot', 1 / 64);
    }; next();
  };
  const fresh = (c, fn) => nextLife(c, () => poll(() => PR(c.slot).deployed, 20, () => { full(c, base(c), 'a new life starts with the bolt rifle'); fn(); }, 'rifles: never deployed'));
  const seat = (c, role, fn) => { let asked = 0;                       // neither under fire, nor on the cooldown, nor every seat taken
    poll(() => { const r = PR(c.slot); if (r.role === role && r.deployed) return true;
      if (time - asked > 1.5) { asked = time; for (const q of humansOf(c.team)) if (q !== c && !q.used && PR(q.slot) && PR(q.slot).role === role && PR(q.slot).deployed) { PR(q.slot).lastFight = PR(q.slot).roleSwapAt = -99; say(q, '!infantry'); break; }
        r.lastFight = r.roleSwapAt = -99; say(c, '!' + role); }
      return false; }, 40, fn, 'rifles: slot ' + c.slot + ' never got to ' + role, 0.1); };
  const keys = (c, fn) => { c.press = IN.WALK | IN.USE; when(time + 0.1, fn); };
  const chain = (list) => { const go = () => { const s = list.shift(); if (s) s(go); }; go(); };
  const pause = (s) => (go) => when(time + s, go);
  const test = (c, throws) => { const r = () => PR(c.slot), give = c.pawn.GiveNamedItem, set = (clip, res) => { const w = longGuns(c)[0]; w.clip = clip; w.res = res; };
    stayPut(c); chain([
      (go) => fresh(c, go),
      (go) => { set(2, 1); kills(c, CFG.STREAK_UPGRADE - 1, go); },
      (go) => { holds(c, base(c), 2, 1, 'two kills change nothing'); say(c, '!swap'); keys(c, go); },
      (go) => { holds(c, base(c), 2, 1, 'no swap before it is earned'); kills(c, 1, go); },
      (go) => { full(c, up(c), 'the third kill brings the streak rifle'); r().sub = hud(c, 'tw_banner_sub'); when(time + 0.1, go); },   // (another headline may follow at once)
      (go) => { const n = CFG.UPGRADE_NAME[c.team]; if (hud(c, 'tw_st_l1') !== n || r().sub !== n + '   SHIFT+E  Swap') fail('rifles: the HUD says "' + hud(c, 'tw_st_l1') + '" / "' + r().sub + '", want ' + n); else piece('named on the HUD: ' + n);
        set(13, 3); keys(c, go); },
      (go) => { full(c, base(c), 'SHIFT+E: the bolt rifle, full'); set(1, 2); say(c, '!swap'); holds(c, base(c), 1, 2, 'no second swap at once'); go(); },
      pause(1.6), (go) => { say(c, '!swap'); holds(c, up(c), 13, 3, '!swap: the streak rifle with its rounds'); go(); },
      pause(1.6), (go) => keys(c, go), (go) => { holds(c, base(c), 1, 2, 'and the bolt rifle with its own'); go(); },
      pause(1.6), (go) => keys(c, go), (go) => { holds(c, up(c), 13, 3, 'back again'); seat(c, 'mortar', go); },
      (go) => { if (longGuns(c).length) fail('rifles: a mortar man holds a rifle'); say(c, '!swap'); if (longGuns(c).length) fail('rifles: !swap armed a mortar man'); seat(c, 'infantry', go); },
      (go) => { holds(c, up(c), 13, 3, 'kept through a mortar crew');
        // dropped, and the enemy's streak rifle picked up: a swap leaves it alone
        c.oddGun = true; const foe = CFG.UPGRADE[5 - c.team]; c.pawn.DestroyWeapon(longGuns(c)[0]); c.pawn.GiveNamedItem(foe, true); set(7, 1); r().swapAt = 0; say(c, '!swap'); holds(c, foe, 7, 1, 'a swap leaves the enemy\'s rifle alone'); c.oddGun = false;
        fresh(c, go); },
      // the bolt rifle dropped for the enemy's streak rifle, then his own earned
      (go) => { c.oddGun = true; const foe = CFG.UPGRADE[5 - c.team]; c.pawn.DestroyWeapon(longGuns(c)[0]); c.pawn.GiveNamedItem(foe, true); kills(c, CFG.STREAK_UPGRADE, go); },
      (go) => { c.oddGun = false; full(c, up(c), 'earned with the enemy\'s rifle in his hands'); go(); },
      // moved to the other side alive (another plugin can do that)
      (go) => { c.team = 5 - c.team; if (hooks.team) hooks.team({ player: c.pawn, oldTeam: 5 - c.team }); say(c, '!swap'); poll(() => r().team === c.team && r().deployed && r().role === 'infantry', 25, go, 'rifles: never deployed for the other side'); },
      (go) => { full(c, base(c), 'side changed alive: that side\'s bolt rifle'); if (r().upgraded || Object.keys(r().ammo || {}).length) fail('rifles: something of the old side is left'); kills(c, CFG.STREAK_UPGRADE, go); },
      (go) => { full(c, up(c), 'and that side\'s streak rifle'); go(); },
      // CS2 does not hand it over: nobody is left with a pistol
      (go) => fresh(c, go),
      (go) => { c.oddGun = true; c.pawn.GiveNamedItem = function (n, d) { if (n !== up(c)) return give.call(this, n, d); if (throws) throw new Error('mock: not for this side'); }; kills(c, CFG.STREAK_UPGRADE, go); },
      pause(0.7), (go) => { full(c, base(c), 'not handed over: the bolt rifle again'); if (r().upgraded || !(dbg().stats.gunRefused > 0)) fail('rifles: a refused streak rifle counts as held'); c.oddGun = false; delete c.pawn.GiveNamedItem; kills(c, CFG.STREAK_UPGRADE, go); },
      (go) => { full(c, up(c), 'and earned later'); fresh(c, go); },
      // handed over, then removed a tick later (a plugin that keeps weapons to their sides): the same answer; then removed at a swap
      (go) => { c.oddGun = true; r().refused = dbg().stats.gunRefused; c.pawn.GiveNamedItem = function (n, d) { give.call(this, n, d); if (n === r().takes) when(time + 1 / 64, () => { const w = this.FindWeapon(n); if (w) this.DestroyWeapon(w); }); }; r().takes = up(c); kills(c, CFG.STREAK_UPGRADE, go); },
      pause(0.2), (go) => { if (longGuns(c).length) fail('rifles: the plugin of the test took nothing away'); go(); },
      pause(0.5), (go) => { full(c, base(c), 'taken away after the give: the bolt rifle again'); if (r().upgraded || dbg().stats.gunRefused <= r().refused) fail('rifles: a rifle taken away counts as held'); r().takes = ''; kills(c, CFG.STREAK_UPGRADE, go); },
      (go) => { full(c, up(c), 'earned again'); keys(c, go); }, (go) => { full(c, base(c), 'and swapped'); r().takes = up(c); go(); },
      pause(1.6), (go) => { say(c, '!swap'); go(); },
      pause(0.7), (go) => { full(c, base(c), 'taken away at a swap: the bolt rifle again'); if (r().upgraded) fail('rifles: taken away at a swap, but counts as held'); c.oddGun = false; delete c.pawn.GiveNamedItem; go(); },
      (go) => { done.add(c); letGo(c); },
    ]); };
  poll(() => rifleman(2) && rifleman(3), 30, () => { test(rifleman(2), false); test(rifleman(3), true); }, 'rifles: no rifleman on each side');
  for (const t of [2, 3]) poll(() => everyone().find((c) => c.bot && c.team === t && onGround(c) && PR(c.slot).deployed && PR(c.slot).role === 'infantry' && !PR(c.slot).upgraded), 30, () => {
    const b = everyone().find((c) => c.bot && c.team === t && onGround(c) && PR(c.slot).deployed && PR(c.slot).role === 'infantry' && !PR(c.slot).upgraded); stayPut(b);
    kills(b, CFG.STREAK_UPGRADE, () => { full(b, up(b), 'a bot earns it too'); done.add(b); letGo(b); });
  }, 'rifles: no bot of team ' + t);
  when(SECONDS - 2, () => { if (done.size !== 4) fail('rifles: only ' + done.size + ' of 4 test men got to the end'); });
}
if (SCEN === 'library') {
  // skins of the model library (models/player/..., loaded by the plugin) sold as uniforms: worn for every role on both sides. From the first
  // second in the briefing room to the end no other model may come over it: death, role change (briefing room and field), a flight, a change of
  // side, two new rounds. Looked at every tick, half a second after each spawn or change of side
  const LIB = { 2: 'player/gmod/gus_fring/gus_fring', 3: 'player/gmod/css_swat/css_swat' }, want = (c) => 'models/' + LIB[c.team] + '.vmdl';
  plugin.catalog.set('libt', { side: 't', keys: [], path: LIB[2] }); plugin.catalog.set('libct', { side: 'ct', keys: [], path: LIB[3] });
  const men = [], since = new Map(), seen = new Map(); let looked = 0;
  const watch = () => {
    for (const c of men) {
      if (!alive(c) || (c.team !== 2 && c.team !== 3)) continue;
      const k = c.pawn.spawnedAt + '|' + c.team; if (seen.get(c) !== k) { seen.set(c, k); since.set(c, time); }
      if (time - since.get(c) < 0.5) continue;
      looked++;
      if (c.pawn.model !== want(c) && !c.told) { c.told = true; const r = PR(c.slot); fail('library: slot ' + c.slot + ' wears ' + path.basename(c.pawn.model) + ' at ' + time.toFixed(1) + ' s (role ' + r.role + ', deployed ' + r.deployed + ', air ' + !!r.air + ')'); }
    }
    when(time + 1 / 64, watch);
  };
  const deployed = (c, fn) => poll(() => PR(c.slot).deployed, 25, fn, 'library: slot ' + c.slot + ' never deployed', 0.1);
  const seat = (c, role, fn) => { let asked = 0;                         // neither under fire, nor on the cooldown, nor every seat taken
    poll(() => { const r = PR(c.slot); if (r.role === role && r.deployed) return true;
      if (time - asked > 1.5) { asked = time; for (const q of humansOf(c.team)) if (q !== c && !men.includes(q) && PR(q.slot) && PR(q.slot).role === role && PR(q.slot).deployed) { PR(q.slot).lastFight = PR(q.slot).roleSwapAt = -99; say(q, '!infantry'); break; }
        r.lastFight = r.roleSwapAt = -99; say(c, '!' + role); }
      return false; }, 40, fn, 'library: slot ' + c.slot + ' never got to ' + role, 0.1); };
  const worn = (c, what) => wantLook(c, want(c), what);
  when(1, () => {
    if (lines('items').at(-1).split(' ').at(-1).split('-').filter((x) => x.startsWith('lib')).length !== 2) fail('library: items is "' + lines('items').join(' | ') + '"');
    for (const team of [2, 3]) { const c = humansOf(team).find((q) => inLobby(q) && PR(q.slot).role === 'infantry'); if (!c) { fail('library: no rifleman in the briefing room'); return; }
      for (const r of ['infantry', 'mortar', 'air']) { plugin.wearOf(c).set('t:' + r, 'libt'); plugin.wearOf(c).set('ct:' + r, 'libct'); }
      plugin.sendWear(c); stayPut(c); say(c, '!infantry'); men.push(c); }
    when(time + 0.3, () => { watch(); for (const c of men) worn(c, 'a library skin in the briefing room'); });
    for (const c of men) {
      const other = c.team === 2 ? 3 : 2;
      deployed(c, () => { worn(c, 'kept through the deploy');
        when(time + 1, () => nextLife(c, () => { worn(c, 'on again after a death'); for (const q of humansOf(c.team)) if (q !== c && !men.includes(q) && PR(q.slot) && PR(q.slot).role === 'mortar') { PR(q.slot).lastFight = PR(q.slot).roleSwapAt = -99; say(q, '!infantry'); } tickOnce(); say(c, '!mortar'); for (let i = 0; i < 20; i++) tickOnce(); if (PR(c.slot).role !== 'mortar') fail('library: !mortar in the briefing room did not work'); worn(c, 'another role in the briefing room'); say(c, '!infantry');
          deployed(c, () => { worn(c, 'second life in the field'); seat(c, 'mortar', () => { worn(c, 'role changed in the field');
            when(time + 1, () => { PR(c.slot).lastFight = PR(c.slot).roleSwapAt = -99; nextLife(c, () => { worn(c, 'after a death with another role behind him'); say(c, '!air');
              poll(() => PR(c.slot).air, 30, () => { worn(c, 'a pilot');
                when(time + 1, () => { const r = PR(c.slot), q = r.air; c.god = false; r.lives = 1; say(c, '!infantry'); q.pos = { x: q.pos.x, y: q.pos.y, z: groundAt(q.pos.x, q.pos.y) + 5 }; q.f = { x: 0.5, y: 0, z: -0.866 };
                  poll(() => alive(c) && inLobby(c) && time - c.pawn.spawnedAt > 0.4, 20, () => { c.god = true; worn(c, 'after a flight');
                    deployed(c, () => { switchTeam(c, other);
                      when(time + 1.6, () => { if (c.team !== other) fail('library: the side did not change'); worn(c, 'the other side: the skin he wears there');
                        deployed(c, () => { worn(c, 'deployed on the other side'); c.libDone = true;
                          if (men.every((q) => q.libDone)) { roundRestart(0); when(time + 1, () => { for (const q of men) worn(q, 'a new round'); }); when(time + 6, () => { roundRestart(1); when(time + 8, () => { for (const q of men) worn(q, 'a new round, the other order'); men.finished = true; }); }); } }); }); }); }, 'library: slot ' + c.slot + ' did not come back from the flight', 0.1); }); }, 'library: slot ' + c.slot + ' never flew', 0.1); }); });
          }); }); })); });
    }
  });
  when(SECONDS - 1, () => { if (!men.finished) fail('library: the pieces did not all run'); if (looked < 5000) fail('library: looked only ' + looked + ' times'); });
}
if (SCEN === 'shop') {
  // a map build that holds every model, the plugin on the server from the start
  addUniforms([...CFG.UNIFORMS[2], ...CFG.UNIFORMS[3], ...Object.values(CATALOG).map(modelOf)]);
  // besides the nine: one of the server's own pack, seven that are not taken (five of them named on the console), and more than there is room for
  plugin.catalog.set('pkdoughboy', { side: 'ct', keys: ['infantry'], path: 'player/tw_pack/pk_doughboy/pk_doughboy' });
  const NO = { nopath: { path: 'weapons/not_allowed' }, nodots: { path: 'player/../weapons/x' }, noother: { path: 'tw/ext/plane_dr1/plane_dr1_dyn' }, notinmap: { path: 'player/tw/not_in_map/not_in_map' },
               noside: { side: 'x' }, noroles: { keys: ['rifleman'] }, noprefix: { path: 'xplayer/a/a' } };
  for (const [id, x] of Object.entries(NO)) plugin.catalog.set(id, { ...CATALOG.gerstoss, ...x });
  for (let i = 0; i < 25; i++) plugin.catalog.set('spare' + 'abcdefghijklmnopqrstuvwxy'[i], { side: 't', keys: [], path: 'player/tw_pack/spare/s' + i });
  const S = () => dbg().stats, known = () => [...dbg().shop.items.keys()], since = (op, n) => lines(op).slice(n), notTaken = () => stats.msgs.filter((x) => / not taken: /.test(x));
  when(0.6, () => {
    const hello = lines('hello')[0]; if (hello !== '-1 hello 1 ' + CFG.SERVER.VERSION + ' 0 0 0 0 0 1') fail('shop: hello is "' + hello + '"');
    if (lines('items').join(' | ') !== '-1 items skin 0 | -1 items skin ukgasmask-ukindianmedic-ukflyingcoat-gerstoss-gerstossmask-gerpioneer-gergreatcoat-gernco-gerofficer ' +
      'pkdoughboy-sparea-spareb-sparec-spared-sparee-sparef-spareg-spareh | -1 items skin sparei-sparej-sparek-sparel-sparem-sparen-spareo-sparep-spareq sparer-spares-sparet-spareu-sparev-sparew') fail('shop: items is "' + lines('items').join(' | ') + '"'); else piece('the announced uniforms are taken in one answer');
    if (known().length !== 33 || S().shopNo !== 9) fail('shop: ' + known().length + ' uniforms known, ' + S().shopNo + ' not taken'); else piece('at most 24 of the pack, the nine of the map beside them');
    const why = ['nopath path', 'nodots path', 'noother path', 'notinmap its model', 'noside not a uniform'];
    if (notTaken().length !== 5 || why.some((w, i) => { const [id, r] = [w.split(' ')[0], w.slice(w.indexOf(' ') + 1)]; return !notTaken()[i].includes(' ' + id + '.') || !notTaken()[i].includes('not taken: ' + r); })) fail('shop: not taken: ' + notTaken().join(' | ')); else piece('what is not taken is said, five lines at most');
    if (lines('events')[0] !== '-1 events kill-killbot-assist-mortar-aircraft-defend-spotter-raid-gun roundwon') fail('shop: events is "' + lines('events')[0] + '"');
    for (const c of humansOf()) { const l = lines('wear', c.slot); if (l.length !== 1 || l[0] !== c.slot + ' wear ' + tagOf(c.team)) fail('shop: slot ' + c.slot + ' asked "' + l.join(' | ') + '"'); }
    for (const c of everyone()) if (inLobby(c)) wantLook(c, normalLook(c), 'nothing worn: the normal uniform by slot');
    piece('hello, items, events and wear as the contract says');
  });
  // (a) a purchase in the briefing room shows at once; for a pilot it does not; a role change decides again
  let a, b, pk;
  when(1, () => {
    a = humansOf(2).find((c) => inLobby(c) && PR(c.slot).role === 'infantry'); b = humansOf(3).find((c) => inLobby(c) && PR(c.slot).role === 'infantry');
    pk = humansOf(3).find((c) => inLobby(c) && c !== b && PR(c.slot).role === 'infantry');
    if (!a || !b || !pk) { fail('shop: no riflemen in the briefing room at 1 s'); return; }
    for (const c of [a, b, pk]) { stayPut(c); say(c, '!infantry'); }
    const m = humansOf(3).find((c) => inLobby(c) && PR(c.slot).role === 'mortar'); if (m) say(m, '!infantry');     // a free seat for b
    plugin.give(a, 'gerstossmask'); plugin.give(b, 'ukflyingcoat', ['infantry']); plugin.give(pk, 'pkdoughboy');
  });
  when(1.1, () => {
    if (!a) return;
    wantLook(a, itemModel('gerstossmask'), 'bought in the briefing room: on at once'); wantLook(b, itemModel('ukflyingcoat'), 'worn for one role');
    wantLook(pk, 'models/player/tw_pack/pk_doughboy/pk_doughboy.vmdl', 'a pack uniform');
    say(b, '!mortar');
  });
  when(1.2, () => { if (b && PR(b.slot).role === 'mortar') wantLook(b, normalLook(b), 'another role in the briefing room: the normal uniform'); else fail('shop: !mortar in the briefing room did not work'); say(b, '!infantry'); });
  when(1.3, () => { wantLook(b, itemModel('ukflyingcoat'), 'and back'); say(a, '!air'); });
  when(1.4, () => { if (PR(a.slot).role !== 'air') fail('shop: !air in the briefing room did not work'); wantLook(a, normalLook(a), 'a pilot gets no shop uniform'); say(a, '!infantry'); });
  when(2.2, () => { wantLook(a, itemModel('gerstossmask'), 'back from the air'); });
  // (b) bought in the field: nothing changes in this life, the toast says so; the next life wears it. Taken off again: the same way
  when(9, () => {
    const c = rifleman(2); if (!c) { fail('shop: no German rifleman in the field'); return; }
    stayPut(c); const m0 = c.pawn.model;
    plugin.give(c, 'gerstoss');
    when(time + 0.3, () => {
      if (c.pawn.model !== m0) fail('shop: a purchase in the field changed the model with the weapons out'); else piece('bought in the field: nothing changes yet');
      if (toastOf(c) !== 'New uniform from your next deployment') fail('shop: the toast of a field purchase is "' + toastOf(c) + '"');
      nextLife(c, () => {
        wantLook(c, itemModel('gerstoss'), 'bought in the field: on in the next life');
        plugin.give(c, 'gerpioneer'); tickOnce(); if (toastOf(c) !== 'New uniform') fail('shop: the toast of a purchase in the briefing room is "' + toastOf(c) + '"'); wantLook(c, itemModel('gerpioneer'), 'another one');
        const says = (want) => { tickOnce(); if (toastOf(c) !== want) fail('shop: the toast is "' + toastOf(c) + '", want "' + want + '"'); else piece('toast: ' + want); };
        plugin.wearOf(c).delete('t:infantry'); plugin.sendWear(c); says('Issued uniform'); wantLook(c, normalLook(c), 'taken off for this role, kept for another');
        plugin.give(c, 'gergreatcoat', ['mortar']); says('Shop uniform changed for another role'); plugin.give(c, 'gerstoss'); says('New uniform');
        when(time + 4, () => { stayPut(c); plugin.clear(c); when(time + 0.3, () => { if (c.pawn.model !== itemModel('gerstoss')) fail('shop: taking a uniform off in the field changed the model'); if (!/^Issued uniform from/.test(toastOf(c))) fail('shop: toast "' + toastOf(c) + '"'); nextLife(c, () => { wantLook(c, normalLook(c), 'taken off: the normal uniform in the next life'); letGo(c); }); }); });
      });
    });
  });
  // (c) each refused code, told once however often he spawns, and he wears the normal uniform
  when(4, () => {                                                   // (the list has settled again by then)
    plugin.announce('sparea', { ...plugin.catalog.get('sparea'), keys: ['air'] });
    const it = plugin.catalog.get('gernco'); plugin.announce('gernco', { ...it, path: 'player/tw/BF1GW_NCO/Bf1gw_nco' }); tickOnce(); plugin.catalog.set('gernco', it);
    const x = dbg().shop.items.get('gernco'); if (!x || x.model !== modelOf(it)) fail('shop: a path in other letters gives ' + (x && x.model)); else piece('a path in other letters: the name the map loaded');
  });
  when(9.5, () => {
    for (const [team, id, code] of [[2, 'nosuchitem', 1], [3, 'gerstossmask', 2], [2, 'sparea', 3], [2, 'notinmap', 1]]) poll(() => rifleman(team), 30, (c) => {
      stayPut(c); c.pawn.model = normalLook(c); say(c, '!infantry');
      plugin.loading.add(c.sid);                                   // (its own answers must not come between)
      plugin.send('w1.' + c.slot + '.' + tagOf(team) + '.skin.infantry-' + id + '.mortar-' + id);
      nextLife(c, () => {
        wantLook(c, normalLook(c), 'refused ' + code + ': the normal uniform');
        when(time + 4, () => nextLife(c, () => {
          const l = lines('refused', c.slot); if (l.length !== 1 || l[0] !== c.slot + ' refused skin infantry ' + id + ' ' + code) fail('shop: refused ' + code + ' was told as "' + l.join(' | ') + '"'); else piece('refused ' + code + ' told once');
          letGo(c); plugin.loaded(c);
        }));
      });
    }, 'shop: no rifleman for refused code ' + code);
  });
  // (c2) the answer names a uniform that was not announced yet: the normal one, no refusal, and it goes on as soon as it is. The same id again with
  // another model (the catalog was changed): in the field nothing, the new one in the next life. Announced again but no longer to be shown: dropped
  poll(() => time > 21 && rifleman(2), 40, () => {
    const c = rifleman(2), it = { side: 't', keys: [], path: 'player/tw_pack/late/a' }, id = 'gerlate'; stayPut(c); say(c, '!infantry'); plugin.loading.add(c.sid);
    plugin.catalog.set('sparen', { ...plugin.catalog.get('sparen'), side: 'x' }); plugin.announce('sparen'); tickOnce();                       // (room for one)
    if (known().length !== 32) fail('shop: ' + known().length + ' uniforms after one was withdrawn');
    nextLife(c, () => {
      plugin.announce('sparem'); tickOnce(); plugin.send('w1.' + c.slot + '.t.skin.infantry-' + id + '.mortar-' + id); tickOnce();
      if (toastOf(c).includes("can't")) fail('shop: refused before it could be announced'); wantLook(c, normalLook(c), 'w1 before i1: the normal uniform');
      plugin.announce(id, it); tickOnce(); wantLook(c, modelOf(it), 'w1 before i1: on when it is announced'); if (lines('refused', c.slot).some((l) => l.includes(id))) fail('shop: a uniform that was still to be announced was refused');
      if (lines('items').at(-1) !== '-1 items skin ' + id) fail('shop: one more uniform was answered with "' + lines('items').at(-1) + '"');
      const n = stats.setModel; plugin.announce(id, it); tickOnce(); tickOnce(); if (c.pawn.model !== modelOf(it) || stats.setModel !== n) fail('shop: the same uniform again set a model'); else piece('announced again unchanged: nothing happens');
      when(time + 4, () => { stayPut(c); if (!PR(c.slot).deployed) fail('shop: he is not in the field'); const b = { ...it, path: 'player/tw_pack/late/b' }; plugin.announce(id, b); tickOnce(); tickOnce();
        if (c.pawn.model !== modelOf(it)) fail('shop: a changed uniform went on in the field');
        nextLife(c, () => { wantLook(c, modelOf(b), 'announced with another model: on in the next life'); plugin.announce(id, { ...b, path: 'weapons/x' }); tickOnce(); tickOnce(); wantLook(c, normalLook(c), 'announced with a path that is not allowed: the normal uniform');
          plugin.catalog.delete(id); plugin.loaded(c); letGo(c); }); });
    });
  }, 'shop: no rifleman for the order of w1 and i1');
  // (d) his account loads late: asked again after 5 s, three times, then every 60 s, and the plugin is not taken for lost. The answer comes while he is dead
  when(12, () => {
    const slot = ctls.findIndex((c) => !c) >= 0 ? ctls.findIndex((c) => !c) : (() => { const o = humansOf(3).find((c) => !c.used); const s = o.slot; disconnect(o, 'left'); return s; })();
    const c = connect(slot, 3, false), t0 = time; c.used = true; plugin.loading.add(c.sid); plugin.wearOf(c).set('ct:infantry', 'ukgasmask'); plugin.wearOf(c).set('ct:mortar', 'ukgasmask');
    when(t0 + 2, () => { if (alive(c)) wantLook(c, normalLook(c), 'no answer yet: the normal uniform'); });
    when(t0 + 50, () => {
      const n = plugin.said.filter((l) => l.t > t0 && +l.w[0] === slot && l.w[1] === 'wear').length;
      if (n !== 4) fail('shop: asked ' + n + ' times in 50 s without an answer (want 4: at once and three more)'); else piece('asked again three times');
      if (!dbg().srv.on) fail('shop: a missing w1 was taken for a lost plugin');
      say(c, '!infantry'); kill(c); plugin.loaded(c);
      when(time + 2.6, () => { if (PR(slot).role !== 'air') wantLook(c, itemModel('ukgasmask'), 'the answer came while he was dead'); });
    });
    when(t0 + 54, () => {
      // answered: not asked again however long ago it was. Not answered after four times: once every 60 s
      const pr = PR(slot), n = () => lines('wear', slot).length, n0 = n(), step = (ok, ago) => { pr.wearOk = ok; pr.wearAsks = 4; pr.wearAt = time - ago; for (let i = 0; i < 40; i++) tickOnce(); return n() - n0; };
      plugin.loading.add(c.sid);
      if (step(true, 999) !== 0) fail('shop: asked again after the answer'); if (step(false, 50) !== 0) fail('shop: asked a fifth time within 60 s'); if (step(false, 61) !== 1) fail('shop: not asked again after 60 s'); else piece('then once a minute');
      plugin.loaded(c);
    });
  });
  // (e) he changes side between the question and the answer: the late answer for the old side is dropped; each side has its own look
  when(20, () => {
    const c = rifleman(2); if (!c) { fail('shop: no German to change sides'); return; }
    c.used = true; plugin.give(c, 'gerofficer'); plugin.wearOf(c).set('ct:infantry', 'ukindianmedic'); plugin.wearOf(c).set('ct:mortar', 'ukindianmedic'); say(c, '!infantry');
    c.god = true;
    when(time + 0.5, () => {
      const stale = S().shopStale, w0 = lines('wear', c.slot).length; plugin.loading.add(c.sid); switchTeam(c, 3); tickOnce();
      if (PR(c.slot).wear) fail('shop: what he wore on the old side was kept');
      plugin.send('w1.' + c.slot + '.t.skin.infantry-gerofficer');
      if (S().shopStale !== stale + 1 || PR(c.slot).wear) fail('shop: an answer for his old side was taken'); else piece('late answer for the old side dropped');
      const w = lines('wear', c.slot); if (w.length !== w0 + 1 || !w[w0].endsWith(' ct')) fail('shop: after the change he asked "' + w.slice(w0).join(' | ') + '"');
      plugin.loaded(c);
      when(time + 1.6, () => { wantLook(c, itemModel('ukindianmedic'), 'the other side: its own shop uniform'); switchTeam(c, 1); tickOnce(); if (PR(c.slot).wear) fail('shop: a spectator kept his set'); switchTeam(c, 2);
        when(time + 1.6, () => wantLook(c, itemModel('gerofficer'), 'and back on the first side')); });
    });
  });
  // (f) his slot goes to somebody else, with and without the disconnect event
  when(25, () => {
    for (const quiet of [false, true]) {
      const o = rifleman(3); if (!o) { fail('shop: nobody to leave'); return; }
      plugin.give(o, 'ukgasmask'); o.used = true; const slot = o.slot;
      when(time + 0.5, () => {
        if (quiet) { o.connected = false; o.pawn.valid = false; } else disconnect(o, 'left');
        const n = connect(slot, 3, false); n.used = true;
        when(time + 1.2, () => wantLook(n, normalLook(n), 'the next man in the slot' + (quiet ? ' (no disconnect event)' : '') + ' wears nothing of the last one'));
      });
    }
  });
  // (g) rounds restart in both orders with shop uniforms on (the mock fails a model change with the weapons out, on a dead or just spawned pawn)
  for (const [t, order] of [[34, 0], [38, 1]]) when(t, () => {
    const w = humansOf(2).filter((c) => !c.used && onGround(c) && PR(c.slot).role !== 'air').slice(0, 3); for (const c of w) plugin.give(c, 'gergreatcoat');
    const n0 = plugin.rounds.length, i0 = lines('items').length, k0 = known().length; tickOnce(); roundRestart(order);
    when(time + 0.6, () => { for (const c of w) if (inLobby(c) && PR(c.slot).role !== 'air') wantLook(c, itemModel('gergreatcoat'), 'a new round, order ' + order); for (const c of w) plugin.clear(c); });
    when(time + 0.2, () => { if (plugin.rounds.length !== n0 + 1 || (n0 && plugin.rounds[n0] !== plugin.rounds[n0 - 1] + 1)) fail('shop: round lines ' + plugin.rounds.join()); else piece('a new round is told with its number');
      if (known().length !== k0 || lines('items').length !== i0) fail('shop: a new round changed the list'); else piece('a new round keeps the list'); });
  });
  // (h) the script is reloaded: hello again, nobody in the field changes, the next life wears the shop uniform again
  poll(() => time > 70 && rifleman(2), 77, () => {
    const c = rifleman(2);
    stayPut(c); say(c, '!infantry'); plugin.give(c, 'gernco');
    nextLife(c, () => when(time + 3, async () => {
      wantLook(c, itemModel('gernco'), 'before the reload'); const models = new Map(everyone().map((q) => [q, q.pawn.model])), n = lines('hello').length, set0 = stats.setModel, round = dbg().srv.round;
      const mem = hooks.reloadCfg.before(), it = lines('items').length; hooks.reloadCfg = null; Instance._next = undefined; await loadScript(); hooks.reloadCfg.after(mem);
      // announced before the script has read the map: kept, and taken with the rest once it has
      plugin.tick(); if (!dbg().shop.on || dbg().points) fail('shop: the plugin did not answer before the map was read'); plugin.announce('gernco'); if (known().length) fail('shop: taken before the models were read');
      for (let i = 0; i < 40; i++) tickOnce();
      if (lines('hello').length !== n + 1) fail('shop: ' + (lines('hello').length - n) + ' hellos after a reload');
      if (known().length !== 33 || since('items', it)[0] !== '-1 items skin 0') fail('shop: after a reload the list has ' + known().length + ' uniforms'); else piece('script reload: the list is full again');
      if (dbg().srv.round !== round) fail('shop: the round number was not carried over a reload');
      if (!dbg().shop.on || !PR(c.slot).wear || PR(c.slot).wear.get('infantry') !== 'gernco') fail('shop: after a reload the plugin was not asked again');
      for (const [q, m] of models) if (alive(q) && q.pawn.model !== m && time - q.pawn.spawnedAt > 1) fail('shop: a reload changed the uniform of slot ' + q.slot);
      piece('script reload: said hello again, nobody changed (' + (stats.setModel - set0) + ' new spawns)');
      when(time + 3, () => { say(c, '!infantry'); nextLife(c, () => wantLook(c, itemModel('gernco'), 'after the reload: the shop uniform in the next life')); });
    }));
  }, 'shop: nobody for the reload');
  // (i) the plugin is reloaded (its numbers start again), then comes back without the shop, then stops for good and returns
  // The ping falls into the second in which it is reloaded: not lost, it answers the next one. An owner in the briefing room is not undressed for it
  when(84, () => { const c = a; if (!c) return; stayPut(c); plugin.give(c, 'gerofficer'); nextLife(c, () => {
    const pr = PR(c.slot), n = lines('hello').length, it = lines('items').length, no = notTaken().length, seen = new Set(), t0 = time; pr.deployAt = time + 60;
    wantLook(c, itemModel('gerofficer'), 'before the plugin is reloaded');
    const watch = () => { seen.add(c.pawn.model); if (time < t0 + 5) when(time + 0.001, watch); }; watch();
    plugin.mute = true; pingNow(); when(t0 + 1, () => plugin.reload());
    when(t0 + 5, () => {
      const l = since('items', it), D = dbg();
      if (!D.srv.on || D.srv.lost || !D.shop.on) fail('shop: one ping lost in a plugin reload: on ' + D.srv.on + ', lost ' + D.srv.lost); else piece('plugin reload: one lost ping is no lost plugin');
      if (lines('hello').length !== n + 1 || l[0] !== '-1 items skin 0' || known().length !== 33 || plugin.listed.size !== 33) fail('shop: after a plugin reload: ' + l.join(' | ')); else piece('plugin reload: the list is full again');
      if (seen.size !== 1 || !pr.wearOk || pr.deployed) fail('shop: an owner in the briefing room wore ' + [...seen].map((m) => path.basename(m)).join(', ') + ' while the plugin was reloaded'); else piece('plugin reload: nobody changes his clothes');
      if (notTaken().length !== no + 5) fail('shop: after a plugin reload ' + (notTaken().length - no) + ' lines about what is not taken'); else piece('plugin reload: what is not taken is said again');
      pr.deployAt = time;
    });
  }); });
  let g;
  poll(() => time > 92 && rifleman(3), 96, () => { g = rifleman(3); stayPut(g); say(g, '!infantry'); plugin.give(g, 'ukgasmask'); nextLife(g, () => wantLook(g, itemModel('ukgasmask'), 'before the shop is switched off')); }, 'shop: nobody for the feature test');
  when(99, () => { if (!g) return; stayPut(g); plugin.tick(); plugin.features = 'skins-credits'; plugin.sendOn(); when(time + 0.2, () => { if (PR(g.slot).wear || dbg().shop.on) fail('shop: an "on" without the shop left it on'); nextLife(g, () => wantLook(g, normalLook(g), 'no shop feature any more: the normal uniform')); }); });
  when(106, () => { plugin.features = 'skins-shop-credits'; plugin.sendOn(); });
  when(107, () => { if (g) { stayPut(g); nextLife(g, () => wantLook(g, itemModel('ukgasmask'), 'the shop is back')); } });
  when(110.5, () => { if (g) stayPut(g); plugin.mute = true; pingNow(); });
  when(115.5, () => { if (!dbg().srv.on) fail('shop: lost after one ping'); });
  when(118, () => {
    if (dbg().srv.on) fail('shop: two pings without an answer and the plugin is not lost'); else piece('two lost pings: the plugin is lost');
    const ev = lines('ev').length; if (g) nextLife(g, () => { wantLook(g, normalLook(g), 'plugin lost: the normal uniform'); if (lines('ev').length !== ev) fail('shop: events reported to a lost plugin'); });
  });
  when(128, () => { if (g) stayPut(g); plugin.mute = false; });
  when(145, () => { if (!dbg().srv.on) fail('shop: the plugin was not found again by the next hello'); else { if (known().length !== 33) fail('shop: the plugin is back, the list has ' + known().length); if (g) nextLife(g, () => wantLook(g, itemModel('ukgasmask'), 'the plugin is back: found by the next hello')); } });
  when(SECONDS - 0.2, () => { if (g && !stats.pieces['the plugin is back: found by the next hello'] || !stats.pieces['plugin reload: nobody changes his clothes']) fail('shop: the last piece did not run'); });
  for (let t = 3; t < SECONDS; t += 1) when(t, () => {
    for (const c of everyone()) {
      const it = [...plugin.catalog].find(([, x]) => modelOf(x) === c.pawn.model); if (!it || !alive(c)) continue;
      if (c.bot) fail('shop: bot ' + c.slot + ' wears ' + it[0]); if (it[1].side !== tagOf(c.team)) fail('shop: slot ' + c.slot + ' wears ' + it[0] + ' of the other side');
      if (PR(c.slot) && PR(c.slot).air) fail('shop: a pilot in the air wears ' + it[0]);
    }
  });
}
if (SCEN === 'guns0' || SCEN === 'guns1') {
  // the server's switch for the guns (mail g1.<0|1>, the plugin's CONTRACT.md section 21). guns0: CS2's own, sent while men already hold ours; guns1: ours, and everything that must change nothing
  const OWN = { 2: ['weapon_awp', 'weapon_scar20'], 3: ['weapon_ssg08', 'weapon_g3sg1'] }, CS = CFG.GUNS_CS2, off = SCEN === 'guns0'; let set = false, n0 = 0;
  const allowed = (t) => (set && off ? [CS.INF_RIFLE[t], CS.UPGRADE[t]] : OWN[t]);
  const look = () => { for (const c of everyone()) { const r = PR(c.slot); if (!alive(c) || !r || !r.deployed || r.role !== 'infantry' || c.team < 2) continue; const g = longGuns(c); if (g.length > 1) fail(SCEN + ': two rifles, slot ' + c.slot);
    for (const w of g) if (!allowed(c.team).includes(w.n)) fail(SCEN + ': slot ' + c.slot + ' of ' + tagOf(c.team) + ' holds ' + w.n); else n0++; } };
  poll(() => [2, 3].every((t) => humansOf(t).some((c) => alive(c) && PR(c.slot).deployed && PR(c.slot).role === 'infantry' && longGuns(c).length)), 40, () => {
    look(); newPlugin({ features: '' }); tickOnce(); plugin.send('g1.2'); plugin.send('g1'); plugin.send('g1.x'); if (dbg().srv.guns !== undefined) fail(SCEN + ': a broken line decided'); else piece('broken lines: as if nothing had come');
    const hp0 = new Map(everyone().map((c) => [c, c.pawn.armor])); if (dbg().srv.round > 1) fail(SCEN + ': the second round already');
    plugin.send('g1.' + (off ? 0 : 1)); set = true; look(); if (!n0) fail(SCEN + ': nobody holds a rifle'); else piece(off ? 'men with our rifles hold CS2\'s at once' : 'ours stay');
    if (everyone().some((c) => c.pawn.armor > hp0.get(c))) fail(SCEN + ': the change gave armour');
    plugin.send('g1.' + (off ? 1 : 0)); if (dbg().srv.guns !== (off ? '0' : '1')) fail(SCEN + ': a later line changed it'); look(); piece('a later line that says something else is only logged');
    const T0 = time; for (let k = 1; k < 80; k++) when(T0 + k, look);
    // the third kill gives the streak rifle of this kind, with its name
    const c = humansOf(2).find((q) => alive(q) && PR(q.slot).deployed && PR(q.slot).role === 'infantry' && longGuns(q).length), p = PR(c.slot); c.god = c.used = true; p.streak = CFG.STREAK_UPGRADE - 1;
    let v; poll(() => alive(c) && PR(c.slot).deployed && (v = everyone().find((q) => q.team === 3 && alive(q) && onGround(q) && !q.god && PR(q.slot).deployed)), 30, () => {
      p.streak = Math.max(p.streak, CFG.STREAK_UPGRADE - 1); curSrc = 'rifle'; v.pawn.TakeDamage({ damage: 900, damageTypes: DT.BULLET, attacker: c.pawn, inflictor: c.pawn, weapon: c.pawn.active }); curSrc = '';
      const want = off ? 'weapon_g3sg1' : 'weapon_scar20', nm = off ? 'G3SG1' : 'Mondragon'; if (!longGuns(c).some((w) => w.n === want)) fail(SCEN + ': the third kill gave ' + longGuns(c).map((w) => w.n)); else piece('third kill: ' + want);
      when(time + 1, () => { const h = p.hud.get('tw_st_l1'); if (alive(c) && p.upgraded && !(h && h.t.startsWith(nm))) fail(SCEN + ': the card says ' + (h && h.t)); else piece('the card names it'); });
    }, SCEN + ': no enemy to shoot');
    when(T0 + 40, () => { newPlugin({ features: '' }); plugin.send('g1.' + (off ? 1 : 0)); if (dbg().srv.guns !== (off ? '0' : '1')) fail(SCEN + ': a reloaded plugin changed it'); else piece('a reloaded plugin changes nothing'); look(); });
  }, SCEN + ': no riflemen in the field');
}
if (SCEN === 'server') {
  // today's map (four uniforms) against every kind of plugin: none, an old one, one with the shop, one that can't be read, one that keeps dying
  const mine = () => { for (const c of everyone()) if (inLobby(c) && time - c.pawn.spawnedAt > 0.4) { if (!CFG.UNIFORMS_OLD[c.team].includes(c.pawn.model)) fail('server: slot ' + c.slot + ' wears ' + c.pawn.model); else stats.pieces["the map's present uniforms"] = 1; } };
  for (let t = 1; t < SECONDS; t += 0.5) when(t, mine);
  when(61, () => { const l = stats.echo; if (l.length !== 3 || l.some((x) => !/^echo tw_evt -1 hello 1 /.test(x))) fail('server: without a plugin the script said ' + l.length + ' lines: ' + l.slice(0, 5).join(' | ')); else piece('no plugin: three hellos in a minute, nothing else'); });
  when(62, () => { newPlugin({ features: '' }); });
  when(66, () => { if (plugin.said.some((l) => !['hello', 'ping'].includes(l.w[1])) || dbg().shop.on || dbg().srv.cred || !dbg().srv.on) fail('server: to an old plugin the script said ' + plugin.said.map((l) => l.w.join(' ')).join(' | ')); else piece('an old plugin: hello and pings only'); });
  when(67, () => { newPlugin({}); plugin.sendOn(); });
  when(68, () => {
    if (lines('items').some((l) => l !== '-1 items skin 0') || !lines('items').length || dbg().shop.items.size) fail('server: a map without shop models listed "' + lines('items').join(' | ') + '"'); else piece('no shop model in the map: nothing offered');
    if (dbg().stats.shopNo < 9 || stats.msgs.filter((x) => / not taken: /.test(x)).length !== 5) fail('server: ' + dbg().stats.shopNo + ' uniforms not taken, ' + stats.msgs.filter((x) => / not taken: /.test(x)).length + ' lines');
    const c = humansOf(2).find((q) => alive(q)); plugin.give(c, 'gerstossmask'); if (PR(c.slot).wear && PR(c.slot).wear.size) fail('server: something worn that was not listed');
    const u = dbg().srv.unknown; plugin.send('z9.1.2.x'); plugin.send('s1.3.10.0.0.0'); plugin.send('w1.63.t.skin.infantry-gerstossmask'); plugin.send('w1.x.t.skin.0'); plugin.send('w1'); plugin.send('i1..skin');
    if (dbg().srv.unknown !== u + 2) fail('server: unknown payloads not ignored'); else piece('payloads of a newer plugin and broken ones ignored');
    const bad = dbg().srv.bad; inputOf('tw_srv', {}); if (dbg().srv.bad !== bad) piece('an input that brings nothing');
  });
  when(70, () => { newPlugin({ mailMode: 'none' }); });
  when(74, () => { if (!dbg().srv.on || !dbg().shop.on || !lines('wear').length || !dbg().srv.scans) fail('server: payloads were not found among the info_targets'); else piece('an input without its entity: the mailbox is looked up'); });
  when(75, () => { const D = dbg(); plugin.mute = true; pingNow(); when(time + 14, () => { if (D.srv.on || D.srv.lost !== 1) fail('server: not lost'); newPlugin({ mailMode: 'blind' }); }); });
  when(94, () => { const D = dbg(); if (D.srv.on || !plugin.stats.nomail || plugin.stats.nomail > 3) fail('server: blind plugin: on ' + D.srv.on + ', nomail ' + plugin.stats.nomail); else piece('a plugin that cannot be read: stays local, says nomail'); plugin.mute = true; });
  when(96, () => { newPlugin({ mailMode: 'spawnnone' }); });
  when(97, () => { if (!dbg().srv.on) fail('server: spawnnone'); plugin.mute = true; pingNow(); });
  when(111, () => { plugin.mute = false; if (dbg().srv.lost !== 2) fail('server: lost ' + dbg().srv.lost + ' times, want 2'); plugin.sendOn(); when(time + 0.5, () => { plugin.mute = true; pingNow(); }); });
  when(127, () => { if (dbg().srv.lost !== 3) fail('server: lost ' + dbg().srv.lost + ' times, want 3'); stats.echo.length = 0; roundRestart(1); });
  when(SECONDS - 1, () => { if (stats.echo.length) fail('server: a plugin lost three times is still called: ' + stats.echo[0]); else piece('lost three times: silence'); });
  // some new models in the map: that side wears those, the other keeps its old ones
  when(130, () => { addUniforms(CFG.UNIFORMS[2].slice(0, 2)); CFG.UNIFORMS_OLD[2] = CFG.UNIFORMS[2].slice(0, 2); roundRestart(0); });
  when(131, () => { for (const c of everyone()) if (inLobby(c)) wantLook(c, c.team === 2 ? CFG.UNIFORMS[2][c.slot % 2] : CFG.UNIFORMS_OLD[3][c.slot % 2], 'a map with some of the new models'); });
}
if (SCEN === 'events') {
  // each event once from its real place. The rate model fights on around the pieces; `expectKill` (die) checks every single kill of the run
  addUniforms([...CFG.UNIFORMS[2], ...CFG.UNIFORMS[3]]);
  const evs = (c, from) => plugin.said.slice(from).filter((l) => l.w[1] === 'ev' && +l.w[0] === c.slot).map((l) => l.w[2]).sort().join(' ');
  const mark = () => plugin.said.length;
  const want = (c, from, w, what) => { const g = evs(c, from); if (g !== w) fail('events: ' + what + ': reported "' + g + '", want "' + w + '"'); else piece(what); };
  const shell = (firer, v, loader) => { const o = v.pawn.pos = { x: 200, y: -900, z: groundAt(200, -900) };      // alone out there: the blast takes nobody else
    v.god = false; v.pawn.hp = 5; v.pawn.armor = 0; dbg().impact({ team: firer.team, k: -1, firerSlot: firer.slot, firerGen: PR(firer.slot).gen, loaderSlot: loader ? loader.slot : -1, loaderGen: loader ? PR(loader.slot).gen : 0, src: 'mortar', x: o.x, y: o.y, z: o.z }); if (alive(v)) fail('events: the test shell did not kill'); };
  const crewman = (team) => humansOf(team).find((c) => PR(c.slot) && PR(c.slot).role === 'mortar' && PR(c.slot).deployed && alive(c));
  const shoot = (a, v) => { v.god = false; v.pawn.hp = 100; curSrc = 'rifle'; v.pawn.TakeDamage({ damage: 9999, damageTypes: DT.BULLET, attacker: a.pawn, inflictor: a.pawn, weapon: a.pawn.active }); curSrc = ''; };
  const bot = (team) => everyone().find((c) => c.bot && c.team === team && onGround(c)), man = (team, not) => humansOf(team).find((c) => onGround(c) && PR(c.slot).deployed && PR(c.slot).role === 'infantry' && !c.used && c !== not && c.pawn.oldT !== tick);      // not one who is deployed in this very tick: the script still reads his old place, the shell would miss him
  when(2, () => forceAir(4));
  const men = (team) => humansOf(team).filter((c) => onGround(c) && PR(c.slot).deployed && PR(c.slot).role === 'infantry' && !c.used).length;
  poll(() => time > 12 && men(3) > 1 && men(2) > 1 && bot(2) && bot(3), 40, () => {
    const a = man(3), v = man(2), b = bot(2);
    let n = mark(); shoot(a, v); want(a, n, 'kill', 'kill: an enemy human'); n = mark(); shoot(a, b); want(a, n, 'killbot', 'killbot: an enemy bot');
    const ba = bot(3), v2 = man(2); n = mark(); shoot(ba, v2); if (plugin.said.slice(n).some((l) => l.w[1] === 'ev')) fail('events: a bot\'s kill was reported'); else piece('a bot reports nothing');
    const s = man(3, a); n = mark(); s.pawn.TakeDamage({ damage: 9999, damageTypes: DT.BLAST, attacker: s.pawn }); want(s, n, '', 'his own death'); n = mark(); kill(a); want(a, n, '', 'killed by nobody');
  }, 'events: nobody for the kill pieces');
  poll(() => time > 14 && crewman(2) && man(3), 30, () => { const c = crewman(2), v = man(3), n = mark(); shell(c, v); want(c, n, 'kill mortar', 'mortar: a kill with the tube'); }, 'events: no German crew');
  // the man who loaded the shell: an assist; the same man loading and firing, a loader who left (another gen) and a rifle kill just after: none
  poll(() => time > 15 && crewman(2) && men(3) > 0 && humansOf(2).some((q) => q !== crewman(2) && alive(q)), 60, () => {
    const c = crewman(2), l = humansOf(2).find((q) => q !== c && alive(q)); let v = man(3), n = mark();
    for (const w of everyone()) if (PR(w.slot) && w.team === 3) PR(w.slot).spot = undefined;             // no spotter's share in here
    shell(c, v, l); want(l, n, 'assist', 'assist: the man who loaded the shell'); if (evs(c, n) !== 'kill mortar') fail('events: the firer of a loaded shell: ' + evs(c, n));
    const b = bot(3); if (b) { n = mark(); shell(c, b, c); want(c, n, 'killbot mortar', 'assist: none for loading his own shell'); }
    const b2 = bot(3); if (b2) { n = mark(); const g = PR(l.slot).gen; PR(b2.slot).loadedBy = { by: l.slot, gen: g + 1, firer: c.slot, t: time }; shoot(c, b2); want(l, n, '', 'assist: none for whoever holds the loader\'s slot now'); }
    const b3 = bot(3); if (b3) { n = mark(); PR(b3.slot).loadedBy = { by: l.slot, gen: PR(l.slot).gen, firer: c.slot, t: time - 1 }; shoot(c, b3); want(l, n, '', 'assist: none for a later kill by the firer'); }
  }, 'events: nobody for the assist piece');
  poll(() => time > 16 && crewman(2) && man(3), 30, () => {
    // the shell lands on a man an aircraft had spotted
    const c = crewman(2), v = man(3), pilot = humansOf(2).find((q) => q !== c && alive(q)); if (!pilot) { fail('events: no spotter'); return; }
    PR(v.slot).spot = { 2: { until: time + 5, by: pilot.slot, gen: PR(pilot.slot).gen } };
    const n = mark(); shell(c, v); want(pilot, n, 'spotter', 'spotter: the pilot who marked him');
  }, 'events: nobody for the spotter piece');
  poll(() => flying().find((c) => c.team === 2 || c.team === 3), 60, () => {
    const v = flying()[0], a = man(5 - v.team); if (!a) { fail('events: nobody to shoot the aircraft down'); return; }
    const n = mark(); shoot(a, v); want(a, n, 'aircraft kill', 'aircraft: a pilot shot down in the air');
  }, 'events: nobody flew in 60 s');
  // with what and as what (the plugin's CONTRACT.md section 19): all in one tick, the dead man is given his health back at once
  const words = (c, from) => plugin.said.slice(from).filter((l) => l.w[1] === 'ev' && +l.w[0] === c.slot && l.w[2].startsWith('kill')).map((l) => [l.w[2], l.w[4], l.w[5]].join(' '));
  poll(() => time > 18 && men(3) && men(2) && bot(2), 60, () => {
    const a = man(3), v = man(2), b = bot(2), pa = PR(a.slot), n = mark(), wantW = [], one = (what, fn, x = v) => { x.god = false; x.pawn.hp = 100; x.pawn.armor = 0; fn(x); if (alive(x)) fail('events: not killed: ' + what); wantW.push(what); };
    const gun = (w, more) => (x) => x.pawn.TakeDamage({ damage: 9999, damageTypes: DT.BULLET, attacker: a.pawn, inflictor: a.pawn, weapon: w ? new Weapon(w, a.pawn) : undefined, ...more });
    const boom = (src) => (x) => { const o = x.pawn.pos = { x: 200, y: -900, z: groundAt(200, -900) }; x.pawn.hp = 1; dbg().impact({ team: 3, k: -1, firerSlot: a.slot, firerGen: pa.gen, src, x: o.x, y: o.y, z: o.z }); };
    one('kill small infantry', gun('weapon_ssg08')); one('killbot small infantry', gun('weapon_hkp2000'), b); one('kill knife infantry', gun('weapon_knife')); one('kill grenade infantry', gun('weapon_hegrenade'));
    one('kill grenade infantry', gun('', { inflictor: new Ent('', 'inferno', a.pawn.pos) })); one('kill other infantry', gun(''));
    for (const [src, how] of [['mortar', 'artillery mortar'], ['gas', 'gas mortar'], ['bomb', 'airbomb air'], ['crash', 'crash air']]) one('kill ' + how, boom(src));      // (he is an infantryman by now: the shell was the crew's)
    const fight0 = nofight; nofight = true;       // his own rifle's next kill is none of these
    v.pawn.hp = 0; when(time + 0.3, () => { nofight = fight0; const g = words(a, n); if (g.join() !== wantW.join()) fail('events: with what: "' + g.filter((x, i) => x !== wantW[i]).join(', ') + '", want "' + wantW.filter((x, i) => x !== g[i]).join(', ') + '"'); else piece('every kill says with what and as what'); });
  }, 'events: nobody for the weapon words');
  // an aircraft that falls after a rifle hit, and after another aircraft's gun: what brought it down is what he is told by
  for (const [by, w] of [['', 'kill small infantry'], ['plane_gun', 'kill airgun air']]) poll(() => time > 40 && flying().some((c) => !c.fell && !c.bot && man(5 - c.team)), 125, () => {
    const v = flying().find((c) => !c.fell && !c.bot && man(5 - c.team)), a = man(5 - v.team), air = PR(v.slot).air, n = mark(); v.fell = true; v.god = false; v.pawn.hp = 100; hooks.bullet({ weapon: new Weapon('weapon_awp', a.pawn), position: { ...air.pos }, hitEntity: air.ac.ent }); if (!alive(v)) { v.pawn.hp = 100; }
    if (by) air.lastHitSrc = by; air.pos.z = -2500; when(time + 0.2, () => { const l = words(a, n), g = l.includes(w) ? w : l.pop(); if (g !== w) fail('events: a crash after ' + (by || 'a rifle hit') + ': "' + g + '", want "' + w + '"'); else piece('a crash after ' + (by || 'a rifle hit') + ': ' + w); });
  }, 'events: no aircraft for the crash after ' + (by || 'a rifle hit'));
  // a raid of 20 s: 5 ticks that score, none before; then he is stopped, which is the defender's deed
  poll(() => time > 20 && man(2), 24, () => {
    const F = dbg().front, r = man(2); stayPut(r); r.pawn.hp = 100; r.pawn.pos = { x: 1649, y: 64, z: -52 };
    const n = mark(), k0 = PR(r.slot).rraid || 0; let done = false;
    for (let t = time + 0.25; t < time + 34; t += 0.25) when(t, () => {
      if (done || !alive(r)) return; r.pawn.hp = 100; r.pawn.pos = { x: 1649, y: 64, z: -52 };
      const g = plugin.said.slice(n).filter((l) => l.w[1] === 'ev' && +l.w[0] === r.slot && l.w[2] === 'raid').length, N5 = PR(r.slot).raidN;
      if (g !== Math.floor(N5 / 5)) fail('events: ' + g + ' raid reports after ' + N5 + ' ticks that scored');
      if (N5 < 6) return;
      done = true; piece('raid: one report at the fifth tick that scores'); if (!(PR(r.slot).rraid > k0) || !(F.raiders[2] >= 1)) fail('events: the raid did not score');
      const d = man(3) || humansOf(3).find(alive), m = mark(); shoot(d, r); want(d, m, 'defend kill', 'defend: a raider stopped');
    });
    when(time + 35, () => { if (!done) fail('events: the raid never reached 6 ticks'); });
  }, 'events: no raider');
  poll(() => time > 58 && man(3), 75, () => {
    const s = man(3), pit = dbg().pitPos(2, 0); dbg().crews[2][0].firedAt = time - 5; stayPut(s);   // its crew may be empty in a small round: it fired a moment ago, so it counts (the rule itself: scenario farm)
    s.pawn.pos = { x: pit.x + 30, y: pit.y, z: pit.z }; s.spiking = time + 4; const n = mark();
    when(time + 3.6, () => { if (!evs(s, n).split(' ').includes('gun')) fail('events: spiking a mortar reported "' + evs(s, n) + '"'); else piece('gun: a mortar spiked'); letGo(s); });
  }, 'events: nobody to spike');
  // the raid and the gun are done: those men may be used again, and everybody else is asked into the infantry
  when(62, () => { for (const c of humansOf()) if (!PR(c.slot).air && !c.used) say(c, '!infantry'); });
  poll(() => time > 63 && men(3) && men(2), 105, () => { warm = true; const a = man(3), v = man(2), n = mark(); shoot(a, v); want(a, n, '', 'nothing in warmup'); warm = false; }, 'events: nobody for the warmup piece');
  poll(() => time > 64 && men(3) && men(2), 108, () => { plugin.tick(); plugin.features = 'skins-shop'; plugin.sendOn(); const a = man(3), v = man(2), n = mark(); tickOnce(); shoot(a, v); want(a, n, '', 'nothing without the feature');
    plugin.features = 'skins-shop-credits'; const n5 = mark(); plugin.sendOn(); when(time + 0.5, () => { if (!plugin.said.slice(n5).some((l) => l.w[1] === 'events')) fail('events: the list is not sent after every "on"'); else piece('the list after every "on"'); }); }, 'events: nobody for the feature piece');
  // the end of a round: the winners who fought two minutes and are awake; not the one who came late, the sleeper, a bot, the losers
  let late, sleeper;
  poll(() => time > 66 && rifleman(2) && rifleman(3), 112, () => { late = rifleman(2); if (late) { late.used = true; switchTeam(late, 3); } sleeper = rifleman(3); if (sleeper) { stayPut(sleeper); sleeper.afk = true; } }, 'events: nobody for the round end');
  when(131, () => { const F = dbg().front; F.score[3] = F.score[2] + 60; GameRules.SetRoundRemainingTime(3); });
  let n1 = 0;
  when(133.9, () => {
    const F = dbg().front; if (!F.over) { fail('events: the round did not end on the clock'); return; }
    const won = plugin.said.filter((l) => l.w[1] === 'ev' && l.w[2] === 'roundwon').map((l) => +l.w[0]); n1 = plugin.said.length;
    if (!won.length) fail('events: nobody won the round'); if (new Set(won).size !== won.length) fail('events: a man won twice');
    for (const s of won) { const c = ctls[s]; if (!c || c.team !== 3 || c.bot) fail('events: roundwon for slot ' + s); }
    if (late && late.team === 3 && won.includes(late.slot)) fail('events: the man who came over late won'); else piece('roundwon: not for the one who came over late');
    if (sleeper && won.includes(sleeper.slot)) fail('events: the sleeper won'); else piece('roundwon: not for a sleeper');
    const others = humansOf(3).filter((c) => c !== late && c !== sleeper && c.since < 5 && !won.includes(c.slot)); if (others.length) fail('events: ' + others.length + ' winners were not reported: ' + others.map((c) => c.slot)); else piece('roundwon: ' + won.length + ' winners');
    const a = humansOf(3).find(onGround), v = humansOf(2).find((c) => alive(c) && !(PR(c.slot) || {}).air); if (a && v) { const n = mark(); shoot(a, v); want(a, n, '', 'nothing after the end of the round'); }
  });
  when(140.2, () => { if (plugin.said.slice(n1).some((l) => l.w[1] === 'ev' && l.t < 139)) fail('events: reports between the end of a round and the next'); });
  when(147, () => { const F = dbg().front, n = mark(); F.score[2] = F.score[3] = F.limit + 5; when(time + 0.2, () => { if (!F.over || F.winner) fail('events: no stalemate'); if (plugin.said.slice(n).some((l) => l.w[2] === 'roundwon')) fail('events: a stalemate has winners'); else piece('a stalemate: nobody'); }); });
  when(SECONDS - 0.1, () => { const E = {}; for (const e of plugin.events) E[e.name] = (E[e.name] || 0) + 1; for (const n of CFG.SERVER.EVENTS) if (!E[n]) fail('events: "' + n + '" was never reported'); console.log('kills by weapon and class: ' + JSON.stringify(stats.hows)); console.log('events reported: ' + JSON.stringify(E)); });
}

if (SCEN === 'farm') {
  // what must earn nothing (22 Dec 2026, after the review): an empty mortar, a raider asleep, one who only steps in for the tick, a winner who
  // slept and was shot awake; and a round that began while the plugin had no credits. Nobody fights: the reports are these men's alone
  nofight = true;
  const evs = (c, from, name) => plugin.said.slice(from).filter((l) => l.w[1] === 'ev' && +l.w[0] === c.slot && l.w[2] === name).length, mark = () => plugin.said.length;
  const crews = () => dbg().crews[2], F = () => dbg().front;
  when(0.5, () => { for (const c of humansOf()) say(c, '!infantry'); });
  let a, m, sleeper, awake;
  // he spikes the pit (3 s of E): did it pay (want), and did the side get its points either way
  const spike = (k, want, what, then) => { const pit = dbg().pitPos(2, k), n = mark(), s0 = F().score[3]; crews()[k].spikedUntil = 0; a.god = true; a.pawn.pos = { x: pit.x + 30, y: pit.y, z: pit.z }; a.spiking = time + 4;
    when(time + 3.6, () => { const g = evs(a, n, 'gun'); if (g !== want) fail('farm: ' + what + ': ' + g + ' gun reports, want ' + want); else if (F().score[3] < s0 + CFG.FRONT.SPIKE.POINTS) fail('farm: ' + what + ': the side got no points'); else piece(what); a.god = true; if (then) then(); }); };
  when(12, () => {
    a = rifleman(3); stayPut(a); m = rifleman(2); m.used = true; sleeper = rifleman(3); stayPut(sleeper); sleeper.afk = true; awake = rifleman(3); stayPut(awake);
    if (crews().some((c) => c.a >= 0 || c.b >= 0)) fail('farm: a German crew is there already');
    spike(0, 0, 'gun: an empty mortar pays nothing', () => { crews()[1].firedAt = time - 30; spike(1, 1, 'gun: it fired half a minute ago', () => { for (const c of crews()) c.spikedUntil = 0; say(m, '!mortar'); kill(m); }); });
  });
  poll(() => time > 20 && PR(m.slot).role === 'mortar' && PR(m.slot).deployed && time - PR(m.slot).inputAt < 0.5, 40, () => {
    m.god = true; const k = PR(m.slot).crew; crews()[k].firedAt = -999;
    spike(k, 1, 'gun: a mortar with its crew', () => { m.afk = true; const t0 = time; when(time + 66, () => { const c = crews()[k];
      if (c.a !== m.slot && c.b !== m.slot) fail('farm: the sleeping crewman lost his seat before the test'); if (time - c.firedAt < 60) fail('farm: the sleeping crew fired'); if (time - PR(m.slot).inputAt < 60) fail('farm: a sleeper counts as awake after ' + (time - t0).toFixed(0) + ' s');
      spike(k, 0, 'gun: a crew that sleeps'); }); });
  }, 'farm: the crew never came');
  // three raiders for 26 s: one asleep, one who is inside only at the instants of the ticks, one who holds
  when(14, () => {
    const zz = rifleman(2), step = rifleman(2, [zz]), hold = rifleman(2, [zz, step]), n = mark(), t0 = time; let inside = 0;
    for (const c of [zz, step, hold]) { stayPut(c); PR(c.slot).rraid = 0; } zz.afk = true; when(time + 1.5, () => { PR(zz.slot).inputAt = time - 61; });   // (his last turn of the view may be read a moment later)
    const home = { ...step.pawn.pos };
    const put = () => { if (time > t0 + 26) { done(); return; } const near = F().raidAt - time < 0.03; if (near) inside++;
      zz.pawn.pos = { x: 1649, y: -200, z: -52 }; hold.pawn.pos = { x: 1649, y: 200, z: -52 }; step.pawn.pos = near ? { x: 1649, y: 0, z: -52 } : { ...home }; when(time + 0.001, put); };
    const done = () => {
      const r = [zz, step, hold].map((c) => [PR(c.slot).rraid, evs(c, n, 'raid'), PR(c.slot).raidN]);
      if (r.some((x) => x[0] < 5)) fail('farm: the front score of the raiders is ' + r.map((x) => x[0]).join()); if (r[2][1] !== 1) fail('farm: the raider who held 20 s has ' + r[2][1] + ' reports'); else piece('raid: held and awake');
      if (r[0][1] || r[0][2]) fail('farm: a sleeping raider was reported, ' + r[0].join()); else piece('raid: not for a sleeper');
      if (r[1][1] || r[1][2]) fail('farm: a raider who was inside for ' + (inside / 64).toFixed(1) + ' s was reported, ' + r[1].join()); else piece('raid: not for one who only steps in');
      for (const c of [zz, step, hold]) { c.pawn.pos = { ...home }; zz.afk = false; letGo(c); } };
    when(time + 0.001, put);
  });
  // both men are shot half a minute before the end and deployed again: that wakes nobody
  when(104, () => { for (const c of [sleeper, awake]) { kill(c); c.god = false; } }); when(107, () => { for (const c of [sleeper, awake]) c.god = true; });
  let n1 = 0; when(131, () => { n1 = mark(); F().score[3] = F().score[2] + 60; GameRules.SetRoundRemainingTime(3); });
  when(134, () => {
    if (!F().over) { fail('farm: the round did not end'); return; }
    if (time - PR(sleeper.slot).lastActive > 40) fail('farm: the sleeper was not deployed again');
    if (evs(sleeper, n1, 'roundwon')) fail('farm: a man with no input for two minutes won because he was shot'); else piece('roundwon: a sleeper who was shot and sent up again');
    if (!evs(awake, n1, 'roundwon')) fail('farm: the man who is awake did not win'); else piece('roundwon: the man beside him');
  });
  // a round that starts while the plugin has no credits: told with the next "on" that has them, after the list
  when(135, () => { plugin.tick(); plugin.features = 'skins-shop'; plugin.sendOn(); });
  when(143, () => { const n = mark(), r = dbg().srv.round; if (plugin.rounds.includes(r) || dbg().srv.cred) fail('farm: round ' + r + ' was told without the feature'); plugin.features = 'skins-shop-credits'; plugin.sendOn();
    when(time + 0.3, () => { const l = plugin.said.slice(n).map((x) => x.w.join(' ')), e = l.findIndex((x) => x.startsWith('-1 events ')), q = l.indexOf('-1 round ' + r); if (e < 0 || q < e) fail('farm: after "on" the script said ' + l.join(' | ')); else piece('a round that began without credits is told'); }); });
}
if (SCEN === 'looks') {
  // the uniform when something goes wrong. The map's present four, but its props do not say their names (nobody has seen GetModelName on a hidden
  // prop in CS2): they are put on all the same, as they always were
  const props = [...byName].filter(([n]) => /^tw_uniform_/.test(n)).flatMap(([, l]) => l); props.forEach((e, i) => { e.model = i % 2 ? '' : 'something/else'; });
  const all = () => addUniforms([...CFG.UNIFORMS[2], ...CFG.UNIFORMS[3], ...Object.values(CATALOG).map(modelOf)]);
  when(1, () => { for (const c of everyone()) if (inLobby(c)) wantLook(c, CFG.UNIFORMS_OLD[c.team][c.slot % 2], 'props without a name: the four uniforms of the map all the same');
    if (!stats.msgs.some((x) => /put on unasked/.test(x))) fail('looks: the console does not say so'); if (lines('items').some((l) => l !== '-1 items skin 0')) fail('looks: "' + lines('items').join(' | ') + '" listed without knowing what is loaded'); });
  // the names can be read, but the map holds shop models only and none of its normal ones: the stock agents, never a model that is not loaded
  const four = ENTS.filter((e) => TODAY.includes(e.model));
  when(4, () => { addUniforms(Object.values(CATALOG).map(modelOf)); for (const e of four) { mapModels.delete(e.model); e.model = ''; } roundRestart(0); });
  when(5, () => { for (const c of everyone()) if (inLobby(c)) wantLook(c, STOCK, 'shop models but no normal uniform in the map: the stock agents'); });
  when(8, () => { four.forEach((e, i) => { e.model = TODAY[+/\d+$/.exec(e.name)[0] - 1]; mapModels.add(e.model); }); all(); roundRestart(0); plugin.reload(); });
  when(9, () => { for (const c of everyone()) if (inLobby(c)) wantLook(c, normalLook(c), 'names again: the new ones'); });
  // a deploy that fails after the kit was handed out: whatever he buys now waits for his next life (the mock fails a SetModel with a kit in hand)
  poll(() => time > 13 && rifleman(3), 25, () => {
    const c = rifleman(3), T0 = c.pawn.Teleport; let n = 0; nextLife(c, () => { stayPut(c); c.pawn.Teleport = function (o) { if (o.position && n++ < 2) throw new Error('mock: teleport failed'); return T0.call(this, o); };
      poll(() => n === 1, 5, () => { if (!c.pawn.issued || PR(c.slot).deployed) fail('looks: the deploy did not fail halfway'); const m0 = c.pawn.model; plugin.give(c, 'ukgasmask');
        when(time + 0.3, () => { if (c.pawn.model !== m0) fail('looks: a purchase after a failed deploy changed the model'); if (!toastOf(c).includes('from your next deployment')) fail('looks: toast "' + toastOf(c) + '"'); });
        when(time + 4, () => { if (!PR(c.slot).deployed) fail('looks: the deploy was not tried again'); nextLife(c, () => { wantLook(c, itemModel('ukgasmask'), 'a purchase after a failed deploy: on in the next life'); letGo(c); }); }); }, 'looks: no deploy', 0.02); });
  }, 'looks: no British rifleman');
  // moved to the other side alive and armed, as another plugin can do: with and without OnPlayerReset. He gets his new side's uniform with the new kit, unarmed
  for (const t of [26, 43]) when(t, () => { for (const c of humansOf(2)) if (!c.used) say(c, '!infantry'); });          // a small round may have no free rifleman otherwise
  for (const [t, reset] of [[30, false], [46, true]]) poll(() => time > t && rifleman(2), t + 13, () => {
    const c = rifleman(2); stayPut(c); const m0 = c.pawn.model; if (!c.pawn.issued) fail('looks: he has no kit');
    const o = c.team; c.team = 3; if (hooks.team) hooks.team({ player: c.pawn, oldTeam: o }); if (reset) hooks.reset({ player: c.pawn });
    when(time + 0.6, () => { if (c.pawn.model !== m0 && c.pawn.weapons.length) fail('looks: new uniform with the old kit in hand'); if (!(c.pawn.pos.z < -1500)) fail('looks: a man who was moved to the other side in the field was not brought to the briefing room'); });
    poll(() => PR(c.slot).deployed && time > t + 1, CFG.LOBBY_FIRST + 3, () => { if (PR(c.slot).team !== 3) fail('looks: the side was not taken over'); if (!CFG.UNIFORMS[3].includes(c.pawn.model)) fail('looks: after the change' + (reset ? ' with a reset' : '') + ' he fights in ' + c.pawn.model); else piece('changed side alive' + (reset ? ', with a reset event' : '')); letGo(c); }, 'looks: never deployed for the new side');
  }, 'looks: no German rifleman');
  // the shop switched off in the script: the credits go on, and nothing is listed, asked or worn
  when(62, () => { CFG.SHOP.ON = false; newPlugin({}); plugin.catalog.set('pkdoughboy', { side: 'ct', keys: ['infantry'], path: 'player/tw_pack/pk/pk' }); });
  when(64, () => { const h = lines('hello')[0]; if (!h || !h.endsWith(' 1')) fail('looks: SHOP.ON false: hello is "' + h + '"'); if (!dbg().srv.cred || lines('events').length < 1) fail('looks: SHOP.ON false took the credits away too');
    if (lines('items').length || lines('wear').length || dbg().shop.on) fail('looks: SHOP.ON false and the script still speaks of the shop'); else piece('SHOP.ON false: credits, no shop'); CFG.SHOP.ON = true; plugin.sendOn(); });
  when(65, () => { if (!lines('items').some((l) => l.includes('-pkdoughboy') || l.includes(' pkdoughboy'))) fail('looks: SHOP.ON true again: no items'); });
  // a round that starts while the plugin is silent: told when it is found again
  when(66, () => { plugin.mute = true; pingNow(); });
  when(82, () => { if (dbg().srv.on) fail('looks: not lost'); roundRestart(1); }); when(84, () => { plugin.mute = false; });
  when(108, () => { const r = dbg().srv.round; if (!dbg().srv.on) fail('looks: not found again'); else if (plugin.rounds.at(-1) !== r) fail('looks: round ' + r + ' began without the plugin and was never told (' + plugin.rounds.join() + ')'); else piece('a round that began without the plugin is told'); });
}

// default runs (no scenario): small set pieces so every guard shows in the coverage table
if (!SCEN && !BAL && botsOf().length + (FILL ? 1 : 0)) leashPieces(150);
if (!SCEN && !BAL) {
  when(5, () => forceAir(3));
  when(100, () => {
    const c = everyone().find((q) => alive(q) && PR(q.slot) && PR(q.slot).role === 'mortar' && PR(q.slot).deployed && PR(q.slot).crew >= 0);
    if (c) { const pit = dbg().pitPos(c.team, PR(c.slot).crew); c.pawn.pos = { x: pit.x + 50, y: pit.y, z: pit.z }; c.pawn.TakeDamage({ damage: 30, damageTypes: DT.FALL }); }
  });
  // an AFK pilot: one at a time from 60 s until the script has taken one home (a pilot shot down while AFK is replaced)
  const afkTry = () => { if (dbg().stats.afk) { for (const c of everyone()) c.afk = false; return; }
    if (!everyone().some((c) => c.afk && alive(c) && PR(c.slot) && PR(c.slot).air)) { for (const c of everyone()) c.afk = false; const pl = flying()[0]; if (pl) pl.afk = true; }
    if (time < SECONDS - 5) when(time + 5, afkTry); };
  when(60, afkTry);    // from 60 s (was 120): more tries before the window ends, the row no longer hangs on one seed (12 Nov)
}

// ------------------------------------------------------------------ the loop
const DTK = 1 / 64;
const perf = { ms: [], hud: 0, traces: 0 };
function tickOnce() {
  time += DTK; tick++;
  if (plugin) plugin.tick();
  if (endPending !== null && time >= endPending) roundRestart(1);
  else if (endPending === null && time - roundT0 >= ROUNDTIME) { stats.clockEnds++; endPending = time + 7; }   // CS2's own round end
  for (const c of everyone()) if (time >= c.respawnAt && c.team >= 2) spawn(c);
  for (const f of everyTicks) f();
  // drivers
  const D = dbg();
  for (const c of everyone()) {
    const p = c.pawn; p.prev = p.keys; p.keys = 0;
    if (c.bot || p.hp <= 0 || held()) continue;                 // (CS2 holds everybody: no key, no mouse)
    const pr = D.players.get(c.slot); if (!pr) continue;
    if (pr.air) { if (pr.air.since === undefined) pr.air.since = time; if (c.fly) c.fly(c, pr.air); else drivePilot(c, pr); continue; }
    if (c.drive) { c.drive(c, pr); continue; }                 // a set piece holds his keys
    if (c.afk) continue;
    if (pr.role === 'mortar' && pr.crew >= 0 && pr.deployed) { driveCrew(c, pr); continue; }
    if (SCEN === 'rifles') { p.keys = c.press || 0; c.press = 0; }
    else if (pr.upgraded && tick % 300 === c.slot) p.keys = IN.WALK | IN.USE;
    if (pr.deployed && p.hp < 70 && !c.god && tick % 64 === c.slot % 64) {   // not a set piece's test subject (god): he must stay put            // walk to a dressing station when hurt
      const hs = ENTS.filter((e) => e.name && e.name.startsWith('heal_' + tagOf(c.team) + '_')); const h = hs[c.slot % hs.length];
      if (h) p.pos = { x: h.origin[0] + 20, y: h.origin[1], z: h.origin[2] };
    }
    if (tick % 64 === 0 && pr.deployed) { p.eye = { pitch: p.eye.pitch, yaw: p.eye.yaw + 3, roll: 0 }; }   // a human looks around
  }
  if (!SCEN && !BAL && tick % 1280 === 640) {
    const h = humansOf().filter((c) => alive(c) && PR(c.slot) && PR(c.slot).deployed && PR(c.slot).role === 'infantry' && !PR(c.slot).air);
    const c = h[(tick / 1280 | 0) % Math.max(1, h.length)];
    if (c) { c.pawn.pos = { x: (c.team === 2 ? 1 : -1) * 1649, y: (rnd() - 0.5) * 1600, z: -52 }; stats.raidDrops = (stats.raidDrops || 0) + 1;
             c.god = true; when(time + 6, () => { c.god = false; }); }   // the rate model would kill him before the first raid check
  }
  if (!SCEN && !BAL && tick % 2560 === 1900) {     // a human rifleman at an enemy mortar holding E (tickSpike), shielded while he works
    const h = humansOf().filter((c) => alive(c) && PR(c.slot) && PR(c.slot).deployed && PR(c.slot).role === 'infantry' && !PR(c.slot).air);
    const c = h[(tick / 2560 | 0) % Math.max(1, h.length)];
    const pit = c && D.points && D.pitPos(c.team === 2 ? 3 : 2, 0);
    if (c && pit) { c.pawn.pos = { x: pit.x + 30, y: pit.y, z: pit.z }; c.god = true; c.spiking = time + 4; }
  }
  if (!SCEN && !BAL && SECONDS >= 200 && tick === 6400 && D.front) {   // tilt the score once so the trailing side's guns open (78_barrage)
    const F = D.front, gap = Math.max(CFG.BARRAGE.TRAIL_MIN, Math.round(F.limit * CFG.BARRAGE.TRAIL_SHARE));
    if (Math.abs(F.score[2] - F.score[3]) < gap + 2) F.score[2] = Math.max(0, F.score[3] - gap - 2);
  }
  for (const c of everyone()) if (c.spiking) { if (time < c.spiking && alive(c)) c.pawn.keys |= IN.USE; else { c.spiking = 0; c.god = false; } }
  if (tick % 16 === 0 && !nofight) fightModel();
  if (tick % 16 === 0) {                                   // balance bookkeeping: when areas open, how long each flight lasts
    const un = D.unlocked; if (un && un.size > (stats.unlockAt || []).length) (stats.unlockAt = stats.unlockAt || []).push(Math.round(time));
    // star shells: never more lit than MAX_LIT; a lit one is in the air over the battlefield, an unlit one is parked
    const lights = [...byName.entries()].filter(([n]) => /^tw_flare_light_\d+$/.test(n)).map(([, a]) => a[0]).filter((e) => e && e.valid);
    const lit = lights.filter((e) => e.lit);
    if (lit.length > CFG.FLARES.MAX_LIT) fail(lit.length + ' star shells lit at once (MAX_LIT ' + CFG.FLARES.MAX_LIT + ')');
    for (const e of lit) { if (Math.abs(e.pos.x) > 2400 || Math.abs(e.pos.y) > 1600 || e.pos.z > 1200) fail('a lit star shell at ' + JSON.stringify(e.pos)); stats.flareLitTicks = (stats.flareLitTicks || 0) + 1; }
    const owned = (e) => (D.flares() || []).some((r) => r.on && r.l === e);
    for (const e of lights) if (!e.lit && e.pos.z < 2000 && !owned(e)) fail('an idle star shell light left at ' + JSON.stringify(e.pos));
    for (const e of lit) if (!owned(e)) fail('a star shell light burns with no flight of the script (' + e.name + ')');
    for (const c of everyone()) { const pr = D.players.get(c.slot), fl = !!(pr && pr.air);
      if (fl && c.flySince === undefined) c.flySince = time; else if (!fl && c.flySince !== undefined) { (stats.flightLife = stats.flightLife || []).push(time - c.flySince); c.flySince = undefined; } }
  }
  if (!SCEN && !BAL && tick % 900 === 450) {                       // same-life role swaps: a rifleman (else a crewman) asks for the other ground role
    const h = humansOf().filter((c) => alive(c) && PR(c.slot) && PR(c.slot).deployed && !PR(c.slot).air);
    const c = h.find((q) => PR(q.slot).role === 'infantry') || h.find((q) => PR(q.slot).role === 'mortar');
    if (c) say(c, PR(c.slot).role === 'infantry' ? '!mortar' : '!infantry');
  }
  if (!SCEN && !BAL && tick % 640 === 3) { const h = humansOf(); if (h.length) say(h[(tick / 640 | 0) % h.length], ['!mortar', '!air', '!roles', '!pos', '!infantry', '!random', '!swap', 'hello'][(tick / 640 | 0) % 8]); }
  if (Instance._next !== undefined && Instance._next <= time + 1e-9) {
    Instance._next = undefined;
    const h0 = hudTick, t0 = stats.traces, c0 = performance.now();
    Instance._think();
    perf.ms.push(performance.now() - c0); perf.hud += hudTick - h0; perf.traces += stats.traces - t0;
  }
  if (tick % 8 === 0) packSample(time);
  for (const c of everyone()) if (!c.ready && time >= c.readyAt) { c.ready = true; if (hooks.pact) hooks.pact({ player: c }); }   // OnPlayerActivate
  if (tick % 64 === 9) screenCheck();
  for (const c of everyone()) { const pr = D.players.get(c.slot); if (pr) pr.lastPrompt = undefined; }
  if (tick % 16 === 0) invariants();
  if (tick % 8 === 0) {                                      // nobody is put into another man: with solid team-mates both are stuck for good
    const f = everyone().filter((c) => alive(c) && D.players.get(c.slot) && D.players.get(c.slot).deployed && !D.players.get(c.slot).air && D.players.get(c.slot).role === 'infantry');
    for (const a of f) { if (!(time - a.pawn.landed < 0.13) || Math.hypot(a.pawn.pos.x - a.pawn.landedAt.x, a.pawn.pos.y - a.pawn.landedAt.y, a.pawn.pos.z - a.pawn.landedAt.z) > 48) continue;      // (a tester this file has set somewhere else since is not the script's doing)
      const w = stuckIn(a.pawn.pos); if (w) fail('slot ' + a.slot + ' was put into a clip or prop at ' + [a.pawn.pos.x, a.pawn.pos.y, a.pawn.pos.z].map((v) => v.toFixed(0)).join(' '));
      const b = f.find((q) => q !== a && Math.abs(q.pawn.pos.x - a.pawn.pos.x) < 32 && Math.abs(q.pawn.pos.y - a.pawn.pos.y) < 32 && Math.abs(q.pawn.pos.z - a.pawn.pos.z) < 72);
      if (b) { stats.stacked = (stats.stacked || 0) + 1; fail('slot ' + a.slot + ' was put into slot ' + b.slot + ' at ' + [a.pawn.pos.x, a.pawn.pos.y, a.pawn.pos.z].map((v) => v.toFixed(0)).join(' ')); } }
  }
  if (tick % 64 === 5) {
    fillBots();
    if (botsOf().length) { stats.botsSeen = true; if ([2, 3].some((t) => D.aiWanted(t, time))) stats.aiSeen = true; }
  }
}
for (let step = 0; step < SECONDS * 64; step++) {
  for (let i = at.length - 1; i >= 0; i--) if (at[i].t <= time) { const a = at[i]; at.splice(i, 1); try { await a.fn(); } catch (e) { fail('set piece ' + (a.name || '') + ' threw: ' + (e && e.stack ? e.stack.split('\n').slice(0, 3).join(' ') : e)); } }
  tickOnce();
}

// ------------------------------------------------------------------ report
const D = dbg(), S = D.stats;
const errs = stats.msgs.filter((x) => x.includes('[tw] error') && !x.includes('mock: teleport failed') && !x.includes('mock: not for this side'));   // hudstuck's deploy failure and rifles' refused weapon are meant
for (const e of errs.slice(0, 3)) fail('script error: ' + e.slice(0, 300));
if (stats.hudBots) fail(stats.hudBots + ' HUD calls for bots');
if (stats.clockEnds && !SCEN) fail('CS2 ended ' + stats.clockEnds + ' round(s) on its own clock: the script should end every round first');
if (plugin && plugin.stats.bad) fail('the plugin got ' + plugin.stats.bad + ' bad line(s): ' + plugin.bads.slice(0, 4).join(' | '));
if (!plugin && !SCEN && stats.echo.some((l) => l.split(' ')[3] !== 'hello')) fail('without a plugin the script said more than hello: ' + stats.echo.find((l) => l.split(' ')[3] !== 'hello'));
if (CFG.GAS.UNLOCK && S.gasShells && !S.gasEarned && !S.reloads) fail(S.gasShells + ' gas shell(s) fired that nobody had earned');
if (stats.termTwice) fail('TerminateRound called ' + stats.termTwice + ' more time(s) after the round had ended');
for (const e of stats.terminations) { const s = e.score, w = e.reason === ENUMS.CSRoundEndReason.TERRORISTS_WIN ? 2 : e.reason === ENUMS.CSRoundEndReason.CTS_WIN ? 3 : 0;
  if (w !== (s[2] > s[3] ? 2 : s[3] > s[2] ? 3 : 0)) fail('round end reason ' + e.reason + ' does not match the score ' + JSON.stringify(s)); }
const ms = perf.ms.slice().sort((a, b) => a - b), pct = (f) => ms.length ? ms[Math.min(ms.length - 1, Math.floor(ms.length * f))] : 0;
const P_ = { avg: +(ms.reduce((a, b) => a + b, 0) / Math.max(1, ms.length)).toFixed(4), p50: +pct(0.5).toFixed(4), p99: +pct(0.99).toFixed(3), max: +(ms[ms.length - 1] || 0).toFixed(2),
             over1: ms.filter((x) => x > 1).length, over8: ms.filter((x) => x > 8).length, ticks: ms.length, hud: +(perf.hud / Math.max(1, ms.length)).toFixed(1), traces: +(perf.traces / Math.max(1, ms.length)).toFixed(1) };
if (opt.perf) { const [a, mx] = opt.perf.split(',').map(Number); if (P_.avg > a) fail('script time avg ' + P_.avg + ' ms over ' + a); if (P_.max > mx) fail('script time max ' + P_.max + ' ms over ' + mx); }
const killsBy = { ...S.killsBy }; for (const [k, v] of Object.entries(stats.killsBy)) killsBy[k] = (killsBy[k] || 0) + v;
if (BAL) {
  const k2 = stats.killsTeam[2], k3 = stats.killsTeam[3];
  const out = { seed: +(opt.seed || 7), secs: SECONDS, players: N, humans: HUMANS, kills: { t: k2, ct: k3 }, winner: k2 > k3 ? 2 : k3 > k2 ? 3 : 0, killsBy, deaths: stats.kills,
                killsTeamBy: (() => { const o = {}; for (const t of [2, 3]) { o[t] = { ...(stats.killsTeamBy[t] || {}) }; for (const [k, v] of Object.entries(S.killsByTeam[t] || {})) o[t][k] = (o[t][k] || 0) + v; } return o; })(), flights: S.flights, crashes: S.crashes, flightLife: (stats.flightLife || []).map((x) => Math.round(x)), shots: S.shots, bombs: S.bombs, assists: stats.mortarAssists, unlocks: S.unlocks, unlockAt: stats.unlockAt || [],
                bots: botsOf().length, aiShots: S.aiShots, aiSorties: S.aiSorties, aiAttacks: S.aiAttacks || 0, aiGunRounds: S.aiGunRounds, aiBombs: S.aiBombs,
                perf: P_, errors: errs.length + fails.length, fails: fails.slice(0, 5) };
  console.log(JSON.stringify(out));
  process.exit(out.errors ? 1 : 0);
}
const scenOK = SCEN ? Object.keys(stats.pieces).length > 0 : true;
if (SCEN && !scenOK) fail('scenario ' + SCEN + ': no set piece ran');
console.log('mg_trenchwarfare mock: ' + everyone().length + ' players (' + everyone().filter((c) => !c.bot).length + ' human), ' + SECONDS + ' s' + (SCEN ? ', scenario ' + SCEN : '') + ', script ' + built.lines + ' lines, ' + built.files.length + ' modules');
console.log(JSON.stringify({ kills: stats.kills, killsTeam: stats.killsTeam, killsBy, hud: stats.hud, vars: stats.vars, fires: stats.fires, dmg: stats.dmg, blocked: stats.blocked || 0,
  teleports: stats.teleports, moves: stats.moves, setModel: stats.setModel, removed: stats.removed || 0, restarts: stats.restarts, churn: stats.churn,
  roundEnds: stats.terminations, teamScore, clockEnds: stats.clockEnds }));
if (plugin) console.log('server plugin: ' + plugin.stats.lines + ' lines read (' + JSON.stringify(plugin.stats.ops) + '), ' + plugin.stats.sent + ' sent, ' + (stats.killsChecked || 0) + ' kills checked against their reports; script ' + JSON.stringify({ ...S.srvEvents, wear: S.shopWear, late: S.shopStale, refused: S.shopRefused }));
if (Object.keys(stats.pieces).length) console.log('set pieces: ' + Object.entries(stats.pieces).map(([k, v]) => k + (v > 1 ? ' x' + v : '')).join('; '));
// the sounds the script starts (patch_sounds.py emitters): counted at the emitters; the script's own counters must agree (no reload:
// a reloaded script counts from 0)
const sndW = stats.sounds.tw_whistle_attack || 0, sndD = Object.entries(stats.sounds).filter(([k]) => /^tw_plane_dive_\d+$/.test(k)).reduce((a, [, v]) => a + v, 0);
if (!S.reloads && (sndW !== (S.whistles || 0) || sndD !== (S.dives || 0))) fail('sound counters disagree: whistle ' + sndW + ' vs ' + S.whistles + ', dives ' + sndD + ' vs ' + S.dives);
if (opt.sounds === '0' && (sndW || sndD)) fail('sounds=0: the script started a sound at an emitter the map lacks');
// star shells (10 Dec 2026): every launch pops at a tw_flare_pop_N emitter (counted there), every lit shell starts its burn emitter
const sndP = Object.entries(stats.sounds).filter(([k]) => /^tw_flare_pop_\d+$/.test(k)).reduce((a, [, v]) => a + v, 0);
const sndB = Object.entries(stats.sounds).filter(([k]) => /^tw_flare_burn_\d+$/.test(k)).reduce((a, [, v]) => a + v, 0);
if (!S.reloads && opt.flares !== '0' && ENTS.some((e) => e.name === 'tw_flare_pop_1') && (sndP !== (S.flares || 0) || sndP !== (S.flareSounds || 0)))
  fail('star shell pops: ' + sndP + ' at the emitters, ' + S.flareSounds + ' counted, ' + S.flares + ' shells sent up');
if (!S.reloads && sndB > (S.flares || 0)) fail('star shell burns: ' + sndB + ' started for ' + S.flares + ' shells');
if (!SCEN) {
  const table = {
    'deploys: infantry': S.deploys.infantry, 'deploys: mortar crew': S.deploys.mortar, 'deploys: aircraft': S.deploys.air,
    'mortar: target locked at the table': S.sightLocks, 'mortar: pistol stowed at the table': S.stows, 'mortar: bombs loaded': S.loads, 'mortar: shots': S.shots,
    'mortar: impacts': S.impacts, 'mortar: kills': killsBy.mortar || 0, 'mortar: loader assist shares (41+ hp)': S.assistShares, 'mortar: assists credited (mock rule)': stats.mortarAssists,
    'air: flights': S.flights, 'air: gun rounds': S.gunRounds, 'air: gun hits on men': S.gunHits, 'air: bombs dropped': S.bombs, 'air: bomb kills': killsBy.bomb || 0,
    'air: rifle hits on aircraft': S.planeHits, 'air: pilots shot down': killsBy.shot_down || 0, 'air: crashes': S.crashes, 'air: AFK pilot taken home': S.afk,
    'rifle kills (rate model)': killsBy.rifle || 0, 'areas opened (unlocks)': S.unlocks, 'dressing station heals': S.heals, 'streak upgrades': S.upgrades, 'rifle swaps': S.swaps,
    'uniforms set': S.uniforms, 'ambient bursts': S.ambient, 'damage blocked at the pit / pilot': S.blocked, 'field role requests deferred': S.deferred, ['same-life role swaps / refused (' + S.roleSwaps + ' / ' + S.swapRefused + ')']: S.roleSwaps + S.swapRefused,
    ['front: points scored (' + Object.entries(S.frontPoints).map(([k, v]) => k + ' ' + v).join(', ') + ')']: Object.values(S.frontPoints).reduce((a, b) => a + b, 0),
    ['front: raids begun (' + (stats.raidDrops || 0) + ' drops into the enemy trench)']: S.raids,
    'front: enemy mortars spiked': S.spikes,
    ['air spotting: men spotted (' + S.spotKills + ' mortar kills on them, ' + S.aiSpotShots + ' AI crew shots at them)']: S.spots,
    ['weather: rounds night / dawn / dusk (' + S.weather.night + ' / ' + S.weather.dawn + ' / ' + S.weather.dusk + '), fog updates']: S.weatherSets,
    'weather: distant gun flashes (dark only)': S.gunFlashes,
    ['gas: shells fired (' + S.gasShells + ', AI ' + S.aiGas + '), clouds / men hurt / killed by gas (' + S.gasClouds + ' / ' + S.gasHits + ' / ' + S.gasKills + ')']: S.gasShells,
    ['barrages / pushes (' + S.barrages + ' / ' + S.pushes + '; blast hits nobody is credited with, T / CT ' + stats.noCreditBlast[2] + ' / ' + stats.noCreditBlast[3] + ')']: S.barrages && S.pushes ? S.barrages + S.pushes : 0,
    ['star shells sent up (' + S.flaresRaid + ' over raiders; pops / burns heard ' + sndP + ' / ' + sndB + '; lit ' + Math.round((stats.flareLitTicks || 0) / 4) + ' s in all)']: opt.flares === '0' ? 1 : S.flares,
    '!pos / !roles': (stats.chats['!pos'] || 0) + (stats.chats['!roles'] || 0), 'per-minute perf line': S.perfLines,
    ['sounds: attack whistle / plane dives (' + sndW + ' / ' + sndD + ' started, ' + S.divesSilent + ' dives silent: pool busy or no emitters)']: sndW && sndD ? sndW + sndD : 0,
  };
  if (BAL || N < 16 || HUMANS < 16) delete table['air: AFK pilot taken home'];   // few humans: the AFK pilot may be shot down first
  if (opt.uniforms === 'none') delete table['uniforms set'];         // nothing to put on
  const need = N >= 16 && SECONDS >= 300;
  // fill=1 runs check the bot rows below; with 4 humans the human-pair rows (a loader beside a firer) may stay at 0
  console.log('coverage (feature -> times exercised)' + (need && !FILL ? '' : FILL ? ' (not enforced in fill=1 runs: the bot rows are)' : ' (not enforced: runs of 16+ players and 300+ s only)') + ':');
  for (const [k, v] of Object.entries(table)) { console.log('  ' + String(v).padStart(6) + '  ' + k); if (need && !FILL && !(v > 0)) fail('coverage: "' + k + '" was never exercised'); }
  // bots (85_ai): enforced when bots played (the deploy and leash rows) and when a side was under the human threshold (the AI rows)
  const L = S.botLeash, bd = S.botDeploys;
  const botRows = [['bots: deploys to the fire trench', bd.fire, 'bots'], ['bots: deploys to the support trench', bd.support, 'bots'], ['bots: deploys into opened areas', bd.area, 'bots'],
    ['bots: leash, no man\'s land / briefing room / far / blocker (' + L.nml + ' / ' + L.lobby + ' / ' + L.far + ' / ' + L.lock + ')', L.nml && L.lobby && L.far ? L.nml + L.lobby + L.far + L.lock : 0, 'bots'],
    ['AI: pilots assigned / sorties (' + S.aiPilots + ' / ' + S.aiSorties + ')', S.aiPilots && S.aiSorties, 'ai'], ['AI: pilot gun rounds', S.aiGunRounds, 'ai'], ['AI: pilot bombs', S.aiBombs, 'ai'],
    ['AI: crews assigned', S.aiCrews, 'ai'], ['AI: crew shots', S.aiShots, 'ai']];
  const botNeed = { bots: need && stats.botsSeen, ai: need && stats.aiSeen };
  console.log('bots (enforced: ' + (botNeed.bots ? 'bot rows' : 'no bot rows') + ', ' + (botNeed.ai ? 'AI rows' : 'no AI rows: no side under ' + CFG.AI.MIN_HUMANS + ' humans with bots') + '):');
  for (const [k, v, kind] of botRows) { console.log('  ' + String(+v || 0).padStart(6) + '  ' + k); if (botNeed[kind] && !(v > 0)) fail('coverage: "' + k + '" was never exercised'); }
}
console.log('script time: ' + P_.avg.toFixed(3) + ' ms/tick avg, p50 ' + P_.p50.toFixed(3) + ', p99 ' + P_.p99 + ', max ' + P_.max + ' ms over ' + P_.ticks + ' ticks, ' + P_.over1 + ' over 1 ms, ' + P_.over8 +
  ' over 8 ms; per tick ' + P_.hud + ' HUD calls, ' + P_.traces + ' traces (the stand-in engine\'s own time is included)');
for (const f of fails) console.log('FAIL ' + f);
console.log('HUD pack estimate: fullest of ' + hudList.length + ' layout copies ~' + pack.max + ' bytes (' + pack.copy + ' at ' + pack.at.toFixed(0) + ' s, ' + pack.humans +
            ' humans on it): tables ' + pack.table + ' (' + pack.ids + ' panel ids, ' + pack.names + ' class names), ' + pack.on + ' classes on (' + pack.on * 4 + ' B), texts ' + pack.text +
            ' B; busiest player ' + pack.busiest + ' B; sends held by the script\'s budget ' + (dbg().stats.hudHeld || 0) + ', HUD resets ' + (dbg().stats.hudResets || 0) +
            (opt.hudwipe ? ', sends lost while loading ' + stats.hudLost : '') + '; screens checked ' + stats.screenChecks + ', wrong ' + stats.screenBad);
if (stats.screenBad && SCEN !== 'hudstuck') fail('HUD: ' + stats.screenBad + ' screen checks where the client shows something else than the script\'s cache');
if (pack.max > +(opt.packbudget || 14000)) fail('HUD pack estimate ' + pack.max + ' over ' + (opt.packbudget || 14000) + ' bytes (CS2 crashes near 16 KB)');
if (opt.packby) console.log('  by panel: ' + Object.entries(pack.by || {}).sort((x, y) => y[1] - x[1]).slice(0, 25).map(([k, v]) => k + ' ' + v).join(', '));
if (opt.packbudget && pack.max > +opt.packbudget) fail('HUD pack estimate ' + pack.max + ' over packbudget=' + opt.packbudget);
console.log(fails.length ? 'RESULT: ' + fails.length + ' failure(s)' : 'RESULT: ok' + (SCEN ? ' (scenario ' + SCEN + ')' : ''));
process.exit(fails.length ? 1 : 0);
