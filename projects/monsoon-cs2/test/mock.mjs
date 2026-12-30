// Runs the built mg_monsoon script (tools/build_script.mjs) against a stand-in cs_script engine: only the CURRENT API names exist
// (Entities.*, Console.*, GameRules.*, ent.FireInput; any other Instance.* name throws). The world is out/entities.json when the map
// generator has written it, otherwise every CONTRACT entity is synthesised from out/layout.json, so this runs before the map exists.
// Humans are driven through every role (pilot flying / landing / boarding riders, gunners, emplaced guns, battery crews, observers,
// kit changes, captures); bots walk at flags, and in low population the script's AI roles must come alive.
//
// usage: node test/mock.mjs [players=32] [seconds=600] [key=value ...]
//   humans=<n>        how many of the players are human (default: 2 of 3; players < 16: all, and the server's bot_quota brings bots)
//   seed=<n>          random seed (the script's Math.random too)
//   scenario=<name>   churn   disconnects, slots changing hands, team switches, spectating, suicides, in every seat
//                     restart rounds ending while helicopters fly: CS2 restarts, and the script's own restart, alternately
//                     edge    set pieces: helicopter shot down full of riders, pilot quits mid-air, deaths at the board / gun / rack,
//                             two E presses on one seat, contested flags, ticket underflow (runs with the HUD additions on)
//                     reload  the script reloaded in the tools twice, mid-round
//                     review2 review pass 2's bug classes (run with humans=4 so the AI holds seats; the river bed is cut into the
//                             ground): a departed controller left in its slot, one AI helicopter per waiting human and a withdrawn
//                             request, a pilot gone over the river, a pilot back on his pad, an AI gunner in an abandoned helicopter,
//                             control characters in a name sent with say
//                     review3 review pass 3's open items (humans=4): a human joining a gun an AI crewman runs, a
//                             helicopter the AI brings home for a human out in the field, a human taking over an AI bot (OnBotControl)
//                     pt1     playtest 1 (humans=4): HUD up for everyone with a slow client (hudthrow) and a host without
//                             OnPlayerActivate, a lone man takes a flag at its pole at the real capture time (cloth up the pole, prompt,
//                             chat), !help / !commands / !controls, the pilots' guns and the Apache rotor sequences, a report per round
//                             Pinned (overhaul 4 fix pass): run it as `12 240 scenario=pt1 humans=4` only; with more players the lone
//                             man's flag fills with others and a capture line can land between !help and !commands (not a regression)
//                     weapons batch G (humans=6): the stand-in plugin is silent at first: starting kits (Galil AR / FAMAS / SSG 08) for humans
//                             and bots, no points, card or prompt, one line for every armory word, the M79 / RPG-7 per side. Then it comes:
//                             points for kills / assists / bounty / captures, spent at a rack (F, E) and by chat, kept through death, a team
//                             switch (the other side's weapon), a disconnect and rejoin, a script reload; a round restart (cleared, the
//                             carry kept); the AWP at 21, the rifle (US M4A4 or M4A1-S) at 15, the pilot seat at 18 (refused at 17)
//                     overhaul1  overhaul 1 (docs/OVERHAUL_1.md; 32 players, humans=20): prep -> battle -> end and the win screen kept
//                             until the new round, wave reinforcements, the majority capture rule, !help popup with no chat,
//                             the HUD call budget, an emplaced gun (stand, alpha, convergence, sight), a door gunner's held gun and the
//                             damage guard, a sim autorotation in the whole world
//                     arty4   overhaul 4 track A (32 players, humans=20): anyone sits at a gun (E), it loads itself while manned,
//                             one MOUSE1 lays and fires, a second soldier loads by hand, two guns on two targets, a forward observer's
//                             mark snapped (R, MOUSE1) and credited, a PILOT gets the pilot seat and a rifleman a gunner seat, AI crews fire
//                     server  overhaul 6 S1 (humans=6): the server plugin bridge with the stand-in plugin (test/mock_plugin.mjs):
//                             handshake, points and buying in the plugin, server class limits, skins only on the living, the
//                             ammo-crate rule, a rejoin in another slot, a round's carry, the plugin lost and found again
//                     spawnsafe  PLAN_SPAWN (14 300 humans=6): the spawn sanctuary, the deploy cover by spawn kind, the base small-arms
//                             fall-off, no reward for a long kill from the base, no fire mission onto a ring, B6 / B7 switched on briefly
//                     heli    runs test/mock_heli_sim.mjs (the sim flight model, cockpit camera, sights, guns) and exits with its result
//                     shop    the server's shop (29_shop.js, WarfareMode; 14 260 scenario=shop humans=6): the lines both ways, a uniform
//                             bought alive / dead, every refusal, a late answer, a side change, a pack item, more than 18 items,
//                             !looks, the plugin reloaded, lost and back, a plugin without the economy
//                     armory  every shop on the server or none (mv-1.6; 14 480 scenario=armory humans=6): no plugin, the plugin comes, buys, its
//                             economy goes, it is lost in the middle of a buy with the card open, a new round, it comes back with fewer
//                             unlocks, a reload between two pings, the earned seat through all of it, `i1` map items
//                     nades   single grenades (mv-1.8, WarfareMode 1.3; 14 420 scenario=nades humans=6): the card, the field, every seat, each refusal, the
//                             briefing room, a death, a rejoin, both sides' reloads, the other side, a new round, the one toast, two seats in one tick
//                     chaos   random (16 to 64 players, e.g. 32 300 scenario=chaos plugin=1): the plugin goes quiet, comes back, is reloaded, changes
//                             its features and prices; players join, leave, change sides, buy, take looks on and off in every state (dead,
//                             aboard, at a gun, briefing room, playing a bot); round restarts, script reloads. Checked every tick
//                             (chaosTick), and after calm seconds everybody must wear and hold what he should (chaosCalm)
//                     events  what the map reports for the server's credits (srvEvent, 27_server.js; 14 380 scenario=events humans=8): each
//                             event from its real place, once; none from bots, for refused rewards, after the round or without the feature
//   solid=1           men are solid, as in CS2 (with hook=test/solid_hook.mjs)
//                     fuzz    random actions by many players, every invariant after every tick (test/mock_fuzz.mjs)
//                     review4 the hostile review of mv-1.6 (14 480 scenario=review4 humans=6): what no other piece would have noticed. The plugin is
//                             silent at first. The earned seat over a leave, a side change, a second flag and a bot's body; every answer with the
//                             HUD off; a man who leaves with a buy under way; a plugin with no feature, one before 1.2, a round it was never told
//                             of; payloads cut short; an item changed into one the map lacks; a late answer to !pilot; the shop's waiting lines
//   plugin=1          any run with the stand-in WarfareMode 1.3.0 plugin (server mode); mailmode=spawn|rename|none how it delivers
//   plugin=1.2        the stand-in as WarfareMode 1.2.0: the armory without grenades (its frag pouch is not for this map any more)
//   plugin=old|1.1    the stand-in as the old MonsoonMode (no shop, no prices) or WarfareMode 1.1 (no prices, no map items): the armory stays
//                     closed; shopown=1: every human owns and wears a shop uniform
//   plugin=real       WarfareMode's own C# code instead of the stand-in: create/serverplugins/WarfareMode/tests/joined (run.mjs there)
//   hudthrow=1        HUD calls for a client still loading throw instead of being lost (on in scenario=pt1)
//   piece=<text>      only the set pieces whose name contains <text> (one bug class at a time, e.g. scenario=edge piece="shot down")
//   script=<file>     run that built script instead of building src/ (e.g. out/review2/before_review2.js: the build before pass 2)
//   river=1           the river bed lies below the water (layout river line, 180 u each side); on in scenario=review2
//   hudnew=1          out/hud.json is given the "HUD additions (pass 1)" ids, so the script uses them
//   mode=balance      real CONFIG (400 tickets, 15 s captures), a stand-in infantry fight, one round, a JSON result line
//                     (test/sim_balance.mjs runs many of these); json=1 prints only that line
// Default runs with 16+ players also play the FEATURE set pieces (Beehive, marksman, gun repair, AT vs helicopter, smoke, counter-
// battery, flight envelope, wreck, spawn modes, AFK, late join ...) and print a coverage table: feature -> times exercised. A listed
// feature at 0 fails the run (600 s runs only: shorter ones print the table).
// Fails on: a script error, a non-finite or out-of-world position, an input fired at a missing entity or one its class does not
// have, a HUD id / class outside docs/SCRIPT.md, a state leak (a pawn left shrunk, frozen or on a seat camera; a seat, crew, gun or
// helicopter pointing at a player who is not there), no round end, tickets not moving, no capture, no flight, and so on.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { build } from '../tools/build_script.mjs';
import { MockPlugin, RATES, COSTS as COSTS1, NADES } from './mock_plugin.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const argv = process.argv.slice(2), posArgs = argv.filter((a) => !a.includes('=')), opt = Object.fromEntries(argv.filter((a) => a.includes('=')).map((a) => a.split('=')));
const N = +(posArgs[0] || 32), SECONDS = +(posArgs[1] || 600);
const SCEN = opt.scenario || '', BAL = opt.mode === 'balance', JSONONLY = opt.json === '1';
if (SCEN === 'heli') {                             // the helicopter sim model's own harness (overhaul 1): same exit code
  const { spawnSync } = await import('node:child_process');
  const r = spawnSync(process.execPath, [fileURLToPath(new URL('./mock_heli_sim.mjs', import.meta.url)), ...argv.filter((a) => !a.startsWith('scenario=') && a.includes('='))], { stdio: 'inherit' });
  process.exit(r.status === null ? 1 : r.status);
}
const HUDTHROW = opt.hudthrow === '1' || SCEN === 'pt1';
const LOWPOP = N < 16 && opt.humans === undefined;
let HUD_WORDS_ON = false;      // hud.json lists the titles that are pictures
let HUDNEW = opt.hudnew === '1' || SCEN === 'edge';     // also turned on below when out/hud.json already lists every addition
const FEATURES = !BAL && !SCEN && N >= 16;
const PIECED = FEATURES || ['nobots', 'fuzzbugs', 'fulltickets', 'edge', 'review2', 'review3', 'pt1', 'weapons', 'server', 'shop', 'events', 'armory', 'nades', 'overhaul1', 'overhaul2', 'arty4', 'classes', 'abilities', 'pt9', 'spawnsafe', 'chaos', 'review4', 'ownguns', 'sides'].includes(SCEN);      // runs set pieces
let seed = +(opt.seed || 7); Math.random = () => { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return seed / 0x7fffffff; };
// (overhaul 6, S5 balance pass) world=<dir>: read layout.json / entities.json / hud.json from that folder instead of out/ (a snapshot, so a
// map generation running at the same time cannot change the world between the runs of one balance comparison)
const WORLD = opt.world ? path.resolve(root, opt.world) : path.join(root, 'out');
const L = JSON.parse(fs.readFileSync(path.join(WORLD, 'layout.json'), 'utf8'));
const PARK_Z = L.map.park_z, LOBBY_Z = L.map.lobby_z;
const fails = [];
let failHook = null;                               // (scenario=fuzz: a state that is gone within 3 ticks is not a failure)
const fail = (m) => { if (failHook) { failHook(m); return; } if (fails.length < 40 && !fails.includes(m)) fails.push(m); };
let time = 0;
// (23 Dec, skink52) no unknown-command answer, no "!help" on screen, no round to pick up, no bipod
const GONE = /!help|UNKNOWN COMMAND|BIPOD|TAKE ROUND|PUT DOWN|E {2}LOAD|\bF {2}(ARMORY|NEXT|AMMO)|RACK: F|E \(HOLD\)|SUPPORT: F/;      // (24 Dec: F does nothing on foot, and a hold reads HOLD E)
const stats = { hud: 0, vars: 0, fires: {}, dmg: 0, kills: 0, teleports: 0, moves: 0, cam: 0, traces: 0, blocked: 0, msgs: [], cmds: {}, rounds: 0, terminate: 0, ropes: 0,
                fallBlocked: 0, yields: 0, leashOk: 0, kit: 0, gunfire: 0, panelIds: new Set(), falls: 0, churn: {}, softRestarts: 0, inputs: 0 };
const cov = {};                                   // feature -> times exercised (set pieces add to it; the rest is read from the script's stats)
const hit = (k, n) => { cov[k] = (cov[k] || 0) + (n === undefined ? 1 : n); };

// ------------------------------------------------------------------ HUD contract (docs/SCRIPT.md): the table, and the pass 1 additions
const contract = new Map();
{
  const md = fs.readFileSync(path.join(root, 'docs/SCRIPT.md'), 'utf8');
  const read = (re, added) => {
    const m = re.exec(md); if (!m) return false;
    for (const line of m[1].split('\n')) {
      const c = line.split('|').map((s) => s.trim());
      if (c.length < 5 || !c[1].startsWith('mv_')) continue;
      const e = contract.get(c[1]) || { text: false, classes: new Set(), used: new Set(), textUsed: false, added };
      if (c[2] === 'text') e.text = true;
      else if (c[2] === 'button') e.button = true;         // (PT9 1c) a <Button> click target: the script never sets classes or texts on it
      else for (const part of c[3].split(',').map((s) => s.trim()).filter(Boolean)) {
        const r = /^([a-z_]+?)(\d+)\.\.\1(\d+)$/.exec(part);
        if (r) for (let i = +r[2]; i <= +r[3]; i++) e.classes.add(r[1] + i); else e.classes.add(part);
      }
      contract.set(c[1], e);
    }
    return true;
  };
  if (!read(/HUD-CONTRACT-BEGIN[^\n]*\n([\s\S]*?)<!-- HUD-CONTRACT-END/, false)) throw new Error('docs/SCRIPT.md: HUD contract table not found');
  read(/HUD-ADDITIONS-BEGIN[^\n]*\n([\s\S]*?)<!-- HUD-ADDITIONS-END/, true);
}
const ADDED_IDS = [...contract].filter(([, c]) => c.added).map(([id]) => id);
try {                                            // the generated HUD already carries the additions: the script uses them, so the mock must accept them
  const hj = JSON.parse(fs.readFileSync(path.join(WORLD, 'hud.json'), 'utf8'));
  HUD_WORDS_ON = !!hj.words && !opt.script;
  if (ADDED_IDS.length && Array.isArray(hj.ids) && ADDED_IDS.every((id) => hj.ids.includes(id))) HUDNEW = true;
} catch (e) { /* no out/hud.json yet */ }
const xmlPath = path.join(root, 'out/addon/panorama/layout/custom_game/mg_monsoon.xml'), cssPath = path.join(root, 'out/addon/panorama/styles/custom_game/mg_monsoon.css');
const xmlIds = fs.existsSync(xmlPath) ? new Set([...fs.readFileSync(xmlPath, 'utf8').matchAll(/id="([^"]+)"/g)].map((m) => m[1])) : null;
const css = fs.existsSync(cssPath) ? fs.readFileSync(cssPath, 'utf8') : null;

// ------------------------------------------------------------------ the world: a height field from the layout
const RIVER = (opt.river === '1' || SCEN === 'review2') && Array.isArray(L.river) && L.river.length > 1 ? L.river : null;
function riverY(x) {
  const R = RIVER; if (!R) return NaN;
  if (x <= R[0][0]) return R[0][1];
  for (let i = 1; i < R.length; i++) if (x <= R[i][0]) { const a = R[i - 1], b = R[i], t = (x - a[0]) / Math.max(1e-6, b[0] - a[0]); return a[1] + (b[1] - a[1]) * t; }
  return R[R.length - 1][1];
}
const inRiver = (x, y) => !!RIVER && Math.abs(y - riverY(x)) < 180 && Math.abs(x) > 700;      // the bridge (flag B) stays dry
let FLOORS = null;      // solid=1: the floor under the raised flags' deploy points (village, temple ...), which the plain ground here does not have
function ground(x, y) {
  if (inRiver(x, y)) return L.map.water_z - 120;
  let z = 40;
  for (const tg of ['t', 'ct']) { const b = L[tg], d = Math.hypot(x - b.centre[0], y - b.centre[1]); if (d < 800) z = Math.max(z, b.z); else if (d < 1400) z = Math.max(z, b.z * (1400 - d) / 600); }
  for (const k of L.karst) if (Math.hypot(x - k.x, y - k.y) < k.r) z = Math.max(z, k.top);
  // (overhaul 6 final fix) the four CT-hill karst outcrops (layout.CT_OUTCROPS, 620-700 u): the AI's TraceLine look-ahead meets them here
  for (const k of (L.outcrops || [])) if (Math.hypot(x - k.x, y - k.y) < k.r) z = Math.max(z, k.top);
  if (FLOORS) for (const f of FLOORS) if (Math.abs(x - f.x) < f.r && Math.abs(y - f.y) < f.r && Math.hypot(x - f.x, y - f.y) < f.r) z = Math.max(z, f.z);
  return z;
}
// (overhaul 6 final fix) the test's human pilot drivers hold their height over the highest ground 0-4 s ahead (and 300 u to each side):
// they flew into the 620-700-u CT-hill outcrops on a 0-2.5 s look-ahead (mixed balance: 49 CT airframes lost to crashes). A player sees
// the rock; the AI has its own planner (approxGround + TraceLine) and is not driven by this
function groundAhead(h, near, goal) {
  // near the goal (letting down at a pad or a flag): the old 0 / 1 / 2.5 s look-ahead, so the hill beside a pad does not hold him up
  const z0 = Math.max(ground(h.pos.x, h.pos.y), ground(h.pos.x + h.vel.x, h.pos.y + h.vel.y), ground(h.pos.x + h.vel.x * 2.5, h.pos.y + h.vel.y * 2.5));
  if (near) return z0;
  // farther ahead (to 5 s, 250 u either side) only as an obstacle: he clears it by about 250 u rather than holding his cruise height over
  // it (held 520 u over a 700-u rock he sat over the whole valley and the rifles: CT airframe life 138 -> 57 s in the mixed probe)
  let z = -1e9;
  const sp = Math.hypot(h.vel.x, h.vel.y), nx = sp > 1 ? -h.vel.y / sp : 0, ny = sp > 1 ? h.vel.x / sp : 0;
  for (let t = 0.5; t <= 5; t += 0.5) for (const o of [0, -250, 250]) z = Math.max(z, ground(h.pos.x + h.vel.x * t + nx * o, h.pos.y + h.vel.y * t + ny * o));
  // and along the line to his goal (he turns toward it: the velocity alone missed a rock he was about to turn into), 200-1,500 u out
  if (goal) { const gd = Math.max(1, Math.hypot(goal.x - h.pos.x, goal.y - h.pos.y)), ux = (goal.x - h.pos.x) / gd, uy = (goal.y - h.pos.y) / gd;
    for (let r = 200; r <= Math.min(1500, gd); r += 100) for (const o of [0, -250, 250]) z = Math.max(z, ground(h.pos.x + ux * r - uy * o, h.pos.y + uy * r + ux * o)); }
  return Math.max(z0, z - 270);
}
// (overhaul 6 final fix) how close flying helicopters came to the outcrops: passes within r + 400 u, the least height over the top
const outcropSeen = { passes: 0, minClear: Infinity, inside: 0 };
const fin = (v) => v && Number.isFinite(v.x) && Number.isFinite(v.y) && Number.isFinite(v.z);
function checkPos(v, what) {
  if (!fin(v)) throw new Error('non-finite position for ' + what + ': ' + JSON.stringify(v));
  if (Math.abs(v.x) > L.map.air[0] + 1400 || Math.abs(v.y) > L.map.air[1] + 1400 || v.z < PARK_Z - 60 || v.z > L.map.air[2] + 1500) throw new Error('position outside the world for ' + what + ': ' + JSON.stringify(v));
}
function checkAng(a, what) { if (!a || ![a.pitch, a.yaw, a.roll].every(Number.isFinite)) throw new Error('bad angles for ' + what + ': ' + JSON.stringify(a)); }
// Inputs per entity class: read from CS2's own FGDs (game/core/*.fgd, game/csgo/*.fgd, base classes followed) when the game is
// installed, else this table. Playtest 1: the old table allowed "SetAnimation" on prop_dynamic, an input CS2 does not have, so the
// Apache's rotors never turned in game while every mock run passed. An input the class lacks is now a FAIL (CS2 itself only prints
// a console line and ignores it, so the stand-in does not throw either).
const INPUTS_FALLBACK = {
  info_particle_system: ['Start', 'Stop', 'DestroyImmediately', 'StopPlayEndCap'], point_soundevent: ['StartSound', 'StopSound', 'SetSourceEntity', 'SetSoundEventName'], env_shake: ['StartShake', 'StopShake'],
  prop_dynamic: ['Skin', 'SetAnimationLooping', 'SetAnimationNoResetLooping', 'SetIdleAnimationLooping', 'SetAnimationNotLooping', 'SetAnimationNoResetNotLooping',
                 'SetIdleAnimationNotLooping', 'SetPlaybackRate', 'SetBodyGroup', 'TurnOn', 'TurnOff', 'EnableCollision', 'DisableCollision'],
  info_map_parameters: ['FireWinCondition'],
};
const GAME_DIR = process.env.CS2_GAME || 'C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive/game';
function loadFgd() {
  const files = [];
  for (const d of ['core', 'csgo']) { const dir = path.join(GAME_DIR, d); try { for (const f of fs.readdirSync(dir)) if (f.endsWith('.fgd')) files.push(path.join(dir, f)); } catch (e) {} }
  if (!files.length) return null;
  const cls = new Map();                       // name -> { bases: [], inputs: Set }
  for (const f of files) {
    const t = fs.readFileSync(f, 'utf8').replace(/\/\/[^\n]*/g, '');
    const re = /@(\w+)([^@]*?)=\s*([A-Za-z_][\w]*)\s*:?/g; let m;
    while ((m = re.exec(t))) {
      if (!/Class$/.test(m[1])) continue;
      const bm = /\bbase\s*\(([^)]*)\)/.exec(m[2]);
      let i = t.indexOf('[', re.lastIndex); if (i < 0) continue;
      // the body: the bracket after the name, to its match (strings skipped)
      let depth = 0, j = i, inStr = false;
      for (; j < t.length; j++) { const ch = t[j]; if (ch === '"') inStr = !inStr; else if (!inStr) { if (ch === '[') depth++; else if (ch === ']' && --depth === 0) break; } }
      const body = t.slice(i, j); const ins = new Set();
      for (const q of body.matchAll(/^\s*input\s+(\w+)\s*\(/gm)) ins.add(q[1]);
      const e = cls.get(m[3]) || { bases: [], inputs: new Set() };
      e.bases.push(...(bm ? bm[1].split(',').map((x) => x.trim()).filter(Boolean) : [])); for (const x of ins) e.inputs.add(x);
      cls.set(m[3], e); re.lastIndex = j;
    }
  }
  const memo = new Map();
  const all = (n, seen = new Set()) => { if (memo.has(n)) return memo.get(n); const e = cls.get(n); const out = new Set(); if (!e || seen.has(n)) return out; seen.add(n); for (const x of e.inputs) out.add(x); for (const b of e.bases) for (const x of all(b, seen)) out.add(x); memo.set(n, out); return out; };
  return { has: (c) => cls.has(c), inputs: all, files: files.length };
}
const FGD = loadFgd();
const inputOk = (c, i) => (FGD && FGD.has(c) ? FGD.inputs(c).has(i) : (INPUTS_FALLBACK[c] || []).includes(i));
// the sequences of a model, from its vmdl in out/addon (AnimFile names); null when the file is not there
const seqCache = new Map();
function sequencesOf(model) {
  if (!model) return null;
  if (seqCache.has(model)) return seqCache.get(model);
  let r = null; try { r = new Set([...fs.readFileSync(path.join(root, 'out/addon', model), 'utf8').matchAll(/_class = "AnimFile"\s*name = "([^"]+)"/g)].map((m) => m[1])); } catch (e) {}
  seqCache.set(model, r); return r;
}
const ANIM_INPUTS = new Set(['SetAnimationLooping', 'SetAnimationNoResetLooping', 'SetIdleAnimationLooping', 'SetAnimationNotLooping', 'SetAnimationNoResetNotLooping', 'SetIdleAnimationNotLooping']);
const badInputs = new Set();
const world = new Map();
class Ent {
  constructor(name, cls, pos, ang) { this.name = name; this.cls = cls; this.pos = { ...pos }; this.ang = ang ? { ...ang } : { pitch: 0, yaw: 0, roll: 0 }; this.vel = { x: 0, y: 0, z: 0 }; this.valid = true; this.model = ''; this.inputs = {}; }
  IsValid() { return this.valid; } GetAbsOrigin() { this.use(); return { ...this.pos }; } GetAbsAngles() { this.use(); return { ...this.ang }; } GetAbsVelocity() { return { ...this.vel }; }
  GetClassName() { return this.cls; } GetEntityName() { return this.name; }
  use() { if (!this.valid) throw new Error('method on an invalid entity ' + (this.name || this.cls)); }
  SetModelScale(v) { this.use(); if (!Number.isFinite(v) || v <= 0) throw new Error('bad scale ' + v); this.scale = v; } GetModelName() { return this.model; } SetModel(m) { if (modelLoaded(m)) this.model = m; }
  Teleport(o) { this.use(); if (o.position) { checkPos(o.position, 'Teleport ' + (this.name || this.cls)); this.pos = { ...o.position }; } if (o.angles) { checkAng(o.angles, this.name); this.ang = { ...o.angles }; } if (o.velocity) { if (!fin(o.velocity)) throw new Error('bad velocity'); this.vel = { ...o.velocity }; } stats.teleports++; }
  Move(o) { this.use(); if (o.position) { checkPos(o.position, 'Move ' + (this.name || this.cls)); this.pos = { ...o.position }; } if (o.angles) { checkAng(o.angles, this.name); this.ang = { ...o.angles }; } if (o.velocity) { if (!fin(o.velocity)) throw new Error('bad velocity'); this.vel = { ...o.velocity }; } stats.moves++; }
  SetParent(p) { this.parent = p; } GetParent() { return this.parent; }
  GetTeamNumber() { return 0; }
  // (S3) a spawned entity (Entities.Spawn: the ammo crate) is removed; a map entity removed by a script is a failure (it never comes back)
  Remove() { this.use(); if (!this.spawned && !/^mv_hud_\d+$/.test(this.name || '')) fail('Remove on a map entity ' + (this.name || this.cls)); this.valid = false; if (world.get(this.name) === this) world.delete(this.name); stats.removed = (stats.removed || 0) + 1; }
  // overhaul 1: render alpha (the emplaced gunner is drawn at 254, the quad .50 gunner at 0)
  SetColor(c) { this.use(); if (!c || ![c.r, c.g, c.b, c.a === undefined ? 255 : c.a].every((v) => Number.isInteger(v) && v >= 0 && v <= 255)) throw new Error('bad colour ' + JSON.stringify(c)); this.alpha = c.a === undefined ? 255 : c.a; }
  FireInput(o) {
    this.use();
    if (!inputOk(this.cls, o.input)) {
      const k = this.cls + '.' + o.input;
      if (!badInputs.has(k)) { badInputs.add(k); fail('input ' + o.input + ' fired at ' + this.name + ': ' + this.cls + ' has no such input in CS2 (' + (FGD ? 'game FGD' : 'fallback table') + ')'); }
      return;                                       // CS2 prints a line and ignores it
    }
    if (o.input === 'SetSoundEventName') this.soundEvent = String(o.value);
    if (o.input === 'SetSourceEntity' && !world.has(String(o.value))) throw new Error('SetSourceEntity to a missing entity ' + o.value);
    if (o.input === 'Skin' && ![0, 1, 2].includes(o.value)) throw new Error('bad skin ' + o.value);
    if (ANIM_INPUTS.has(o.input)) {
      const seq = sequencesOf(this.model);
      if (seq && !seq.has(String(o.value))) { const k = this.model + ':seq'; if (!badInputs.has(k)) { badInputs.add(k); fail(o.input + ' "' + o.value + '" on ' + this.name + ': ' + this.model + ' has no such sequence (it has ' + ([...seq].slice(0, 6).join(', ') || 'none') + ')'); } }
      this.anim = String(o.value); (this.anims || (this.anims = [])).push(this.anim);
    }
    if (o.input === 'SetPlaybackRate') { if (!Number.isFinite(+o.value) || +o.value < 0) throw new Error('bad playback rate ' + o.value); this.rate = +o.value; }
    if (o.input === 'Skin') this.skin = o.value;
    stats.fires[o.input] = (stats.fires[o.input] || 0) + 1; this.inputs[o.input] = (this.inputs[o.input] || 0) + 1; this.last = o.input + ':' + o.value;
  }
}
// (24 Dec) CS2's radar_element (CSRadarPoint): an icon on the radar of the sides it is visible to
class RadarPoint extends Ent {
  constructor(...a) { super(...a); this.seen = { 1: false, 2: true, 3: true }; this.icon = -1; this.color = -1; }
  SetIcon(i) { this.use(); if (![0, 1, 2].includes(i)) throw new Error('bad radar icon ' + i); this.icon = i; } SetColor(c) { this.use(); if (!Number.isInteger(c) || c < 0 || c > 6) throw new Error('bad radar colour ' + c); this.color = c; }
  IsVisibleToTeam(t) { return !!this.seen[t]; } SetVisibleToTeam(t, on) { this.use(); if (![1, 2, 3].includes(t) || typeof on !== 'boolean') throw new Error('bad SetVisibleToTeam ' + t + ' ' + on); this.seen[t] = on;
    if (!this.seen[1] && !this.seen[2] && !this.seen[3]) this.seen[2] = this.seen[3] = true; }      // (25 Dec, measured in CS2: hidden from everybody = visible to both sides)
}
const everText = new Map();                       // (PT9: a hidden box's texts are cleared) slot|panel -> the last non-empty text it got
const textEver = (slot, panel) => everText.get(slot + '|' + panel) || '';
// the text the script has for a panel this instant (its box may only show it next tick: a hidden box's texts wait, PT9 / perf B2)
const wantText = (c, panel) => { const r = P(c) && P(c).hud && P(c).hud.get(panel); return (r && (r.w !== undefined ? r.w : r.t)) || textOf(c.slot, panel); };
const hudState = new Map();                       // slot -> Map(panel#class -> bool, panel$ -> text): what each human's screen shows
const loading = new Set();                        // slots whose client has not finished loading (their HUD calls are lost)
// (PT9 / perf B2) every layout copy keeps its own packed-size estimate as CS2 would pack it: its id / class-name tables (len + 2,
// never freed), 4 bytes a switched-on class, a text + 4, per player. A run whose fullest copy passes PACK_BUDGET fails (cs2-gotchas
// g-da79d7: ~16 KB, stay under ~12.5 KB). A slot that talks to two copies fails too (the script must keep a player on one copy).
const PACK_BUDGET = +(opt.packbudget || 12500);
const slotLayout = new Map();
const capturedBy = new Map();                     // slot -> layout name holding his input capture
const packPeak = {};
class Hud extends Ent {
  pk() { if (!this._pk) { this._pk = { tbl: new Set(), bytes: 0, on: new Map(), txt: new Map() }; } return this._pk; }
  note(slot, panel, cls, kind, v) {
    const k = this.pk();
    const add = (str) => { if (str && !k.tbl.has(str)) { k.tbl.add(str); k.bytes += str.length + 2; } };
    add(panel); if (kind === 'c' && v) add(cls);
    if (kind === 'g') { add(cls); const key = '*|' + panel + '#' + cls; if (!k.on.has(key)) { k.on.set(key, true); k.bytes += 4; } if (!(packPeak[this.name] >= k.bytes)) packPeak[this.name] = k.bytes; return; }
    if (kind === 'c') { const key = slot + '|' + panel + '#' + cls, was = !!k.on.get(key); if (was !== v) { k.bytes += v ? 4 : -4; k.on.set(key, v); } }
    else { const key = slot + '|' + panel, was = k.txt.get(key) || ''; k.bytes += (v ? v.length + 4 : 0) - (was ? was.length + 4 : 0); k.txt.set(key, v); }
    if (!(packPeak[this.name] >= k.bytes)) packPeak[this.name] = k.bytes;
    const L0 = slotLayout.get(slot);
    if (L0 === undefined) slotLayout.set(slot, this.name);
    else if (L0 !== this.name) fail('slot ' + slot + ' used two HUD layout copies (' + L0 + ', ' + this.name + ')');
  }
  forget(slot) {
    const k = this.pk(), pre = slot + '|';
    for (const [key, v] of k.on) if (key.startsWith(pre)) { if (v) k.bytes -= 4; k.on.delete(key); }
    for (const [key, v] of k.txt) if (key.startsWith(pre)) { if (v) k.bytes -= v.length + 4; k.txt.delete(key); }
    if (slotLayout.get(slot) === this.name) slotLayout.delete(slot);
  }
  // (PT9 1c) CustomHudLayout.SetInputCaptureEnabled(slot, on) / IsInputCaptureEnabled(slot): the cursor while any layout holds it
  SetInputCaptureEnabled(slot, on) {
    this.use(); if (!Number.isInteger(slot) || slot < 0 || slot > 63 || typeof on !== 'boolean') throw new Error('bad SetInputCaptureEnabled(' + slot + ', ' + on + ')');
    if (on && ctls[slot] && ctls[slot].bot) throw new Error('input capture for a bot (slot ' + slot + ')');
    if (on) { if (!ctls[slot]) throw new Error('input capture for an empty slot ' + slot); capturedBy.set(slot, this.name); stats.captureOn = (stats.captureOn || 0) + 1; }
    else if (capturedBy.get(slot) === this.name) capturedBy.delete(slot);
    stats.captureCalls = (stats.captureCalls || 0) + 1;
  }
  IsInputCaptureEnabled(slot) { return capturedBy.get(slot) === this.name; }
  chk(slot, panel, cls) {
    stats.panelIds.add(panel);
    if (ctls[slot] && ctls[slot].bot) throw new Error('HUD call for a bot (slot ' + slot + ', ' + panel + ')');
    const c = contract.get(panel); if (!c) throw new Error('HUD panel not in the contract: ' + panel);
    if (c.added && !HUDNEW) throw new Error('HUD addition ' + panel + ' used although out/hud.json does not list it');
    if (xmlIds && !c.added && !xmlIds.has(panel)) throw new Error('HUD xml lacks panel ' + panel);
    if (cls === undefined) { if (!c.text) throw new Error('HUD panel ' + panel + ' is not a text panel in the contract'); c.textUsed = true; return; }
    if (!c.classes.has(cls)) throw new Error('HUD class not in the contract: ' + panel + ' .' + cls);
    if (css && !c.added && !css.includes('.' + cls)) throw new Error('HUD css lacks class ' + cls);
    c.used.add(cls);
  }
  st(slot) { let m = hudState.get(slot); if (!m) hudState.set(slot, m = new Map()); return m; }
  // a client still loading (cs2-gotchas: HUD changes sent before a joining client is ready are lost): the call is made and lost
  // hudthrow=1 (scenario pt1): a call for a client that has not finished loading THROWS instead of being lost (unconfirmed CS2 behaviour; either
  // way the script must keep its HUD for everyone: the pass-1 build switched the HUD off for the whole map after 20 throws)
  lost(slot) { if (!loading.has(slot)) return false; if (HUDTHROW) { stats.hudThrows = (stats.hudThrows || 0) + 1; throw new Error('client ' + slot + ' is not ready'); } return true; }
  // for everybody; without a flag: not set. A player's own value goes before it, so it must never switch something on (15_hudguard.js); what it does on a client's screen: test/hudstuck_hook.mjs
  SetHasClass(panel, cls, on) { this.use(); if (on !== undefined && typeof on !== 'boolean') throw new Error('class flag not boolean'); if (on) fail('a class switched on for everybody: ' + panel + ' .' + cls); this.chk(-1, panel, cls); this.note(-1, panel, cls, 'g', on); stats.hudAll = (stats.hudAll || 0) + 1; }
  SetHasClassForPlayer(slot, panel, cls, on) { stats.hud++; if (typeof on !== 'boolean') throw new Error('class flag not boolean'); this.chk(slot, panel, cls); this.note(slot, panel, cls, 'c', on); if (this.lost(slot)) return; this.st(slot).set(panel + '#' + cls, on); }
  SetDialogVariableStringForPlayer(slot, panel, n, v) {
    stats.vars++; if (GONE.test(v) && !opt.script) throw new Error('a text that is gone, on ' + panel + ': ' + v); if (n !== 'v' || typeof v !== 'string') throw new Error('bad dialog variable'); if (/undefined|NaN|\[object|null/.test(v)) throw new Error('bad HUD text for ' + panel + ': ' + v);
    if (v.length > 96) throw new Error('HUD text too long for ' + panel + ' (' + v.length + '): ' + v);
    if (v && WORD_OF[panel] && HUD_WORDS_ON && !LIVE_TITLE.test(v)) fail('title without a picture (tools/warfare/hud_art.py words): ' + v);      // (no throw: the script would take it for a refused call)
    this.chk(slot, panel); this.note(slot, panel, '', 't', v); if (this.lost(slot)) return; this.st(slot).set(panel + '$', v); if (v) everText.set(slot + '|' + panel, v);
  }
  ResetForPlayer(slot) { this.forget(slot); hudState.delete(slot); stats.hudResets = (stats.hudResets || 0) + 1; }
}
const shows = (slot, panel, cls) => !!(hudState.get(slot) && hudState.get(slot).get(panel + '#' + (cls || 'show')));
// (a title is a picture when hud.json lists it: the word panel's class says which; read back here as the text it shows)
const WORD_OF = { mv_an_title: 'mv_an_word', mv_end_title: 'mv_end_word' };
const textOf = (slot, panel) => { const m = hudState.get(slot); if (!m) return ''; const w = WORD_OF[panel]; if (w) for (const [k, v] of m) if (v && k.startsWith(w + '#w_')) return k.slice(w.length + 3).replace(/_/g, ' ').toUpperCase(); return m.get(panel + '$') || ''; };
// a title sent as live text although nearly all have a picture: only these (round 10 and on, a spectator's TOOK is not a warning; NEUTRAL_FIRST is off)
const LIVE_TITLE = /^(PAVN|US) TOOK |NEUTRALISED$|^ROUND [1-9]\d+$/;
const captured = (slot) => capturedBy.has(slot) && !!world.get(capturedBy.get(slot));
function synthesise() {
  const out = [];
  const add = (name, cls, x, y, z, yaw) => out.push({ name, cls, origin: [x, y, z], angles: [0, yaw || 0, 0] });
  add('mv_script', 'point_script', 0, 0, LOBBY_Z); add('mv_hud', 'custom_hud_layout', 0, 0, LOBBY_Z); add('mv_params', 'info_map_parameters', 0, 0, LOBBY_Z);
  add('mv_ambience', 'point_soundevent', 0, 0, 500);
  for (let i = 0; i < 32; i++) { add('', 'info_player_terrorist', -800 + (i % 8) * 60, 300 + Math.floor(i / 8) * 60, LOBBY_Z + 8); add('', 'info_player_counterterrorist', 800 - (i % 8) * 60, -300 - Math.floor(i / 8) * 60, LOBBY_Z + 8); }
  let mount = 0;
  const addMount = (x, y, yaw) => { mount++; const z = ground(x, y); add('mv_mount_' + mount, 'prop_dynamic', x, y, z + 44, yaw); const r = yaw * Math.PI / 180;
    add('mv_mountseat_' + mount, 'info_teleport_destination', x - Math.cos(r) * 48, y - Math.sin(r) * 48, z, yaw); add('mv_mount_snd_' + mount, 'point_soundevent', x, y, z + 44); add('mv_mountinfo_' + mount, 'info_target', x, y, z + 80); };
  for (const tg of ['t', 'ct']) {
    const b = L[tg], cx = b.centre[0], cy = b.centre[1], toMid = Math.atan2(-cy, -cx) * 180 / Math.PI;
    for (let i = 1; i <= 16; i++) { const a = i * Math.PI / 8; add(`mv_spawn_${tg}_${i}`, 'info_teleport_destination', cx + Math.cos(a) * 330, cy + Math.sin(a) * 330, ground(cx, cy), toMid); }
    add(`mv_kit_${tg}`, 'info_target', cx + 140, cy + 60, ground(cx, cy));
    b.pads.forEach((p, i) => {
      const n = i + 1, z = ground(p[0], p[1]), yaw = b.pad_yaw, r = yaw * Math.PI / 180;
      add(`mv_pad_${tg}_${n}`, 'info_target', p[0], p[1], z, yaw);
      add(`mv_heli_${tg}_${n}`, 'prop_dynamic', p[0], p[1], z, tg === 'ct' ? yaw - 90 : yaw);
      if (tg === 't') { add(`mv_rotor_t_${n}`, 'prop_dynamic', p[0] - 30 * Math.cos(r), p[1] - 30 * Math.sin(r), z + 174, yaw); add(`mv_tail_t_${n}`, 'prop_dynamic', p[0] - 541 * Math.cos(r) - 16 * Math.sin(r), p[1] - 541 * Math.sin(r) + 16 * Math.cos(r), z + 161, yaw); }
      for (const k of ['eng', 'gun', 'gun2', 'rkt']) add(`mv_heli_${k}_${tg}_${n}`, 'point_soundevent', p[0], p[1], z + 60);
      add(`mv_heli_smoke_${tg}_${n}`, 'info_particle_system', p[0], p[1], PARK_Z); add(`mv_heli_dust_${tg}_${n}`, 'info_particle_system', p[0], p[1], PARK_Z);
      add(`mv_wreck_${tg}_${n}`, 'prop_dynamic', p[0], p[1], PARK_Z);
    });
    b.guns.forEach((g, i) => {
      const k = i + 1, z = ground(g[0], g[1]), yaw = Math.atan2(-g[1], -g[0]) * 180 / Math.PI, r = yaw * Math.PI / 180;
      add(`mv_gun_${tg}_${k}`, 'prop_dynamic', g[0], g[1], z, yaw); add(`mv_tube_${tg}_${k}`, 'prop_dynamic', g[0] + 10 * Math.cos(r), g[1] + 10 * Math.sin(r), z + 42, yaw);
      if (tg === 't') add(`mv_round_t_${k}`, 'prop_dynamic', g[0], g[1], PARK_Z);
      add(`mv_rack_${tg}_${k}`, 'info_target', g[0] - 150 * Math.cos(r) + 60, g[1] - 150 * Math.sin(r), z);
      add(`mv_boardseat_${tg}_${k}`, 'info_teleport_destination', b.fdc[0] + 60 * k - 120, b.fdc[1] - 90, ground(b.fdc[0], b.fdc[1]), 90);
      { const so = tg === 't' ? [-88, 4] : [-40, 95]; add(`mv_gunseat_${tg}_${k}`, 'info_teleport_destination', g[0] + so[0] * Math.cos(r) - so[1] * Math.sin(r), g[1] + so[0] * Math.sin(r) + so[1] * Math.cos(r), z, yaw); }
      add(`mv_gun_snd_${tg}_${k}`, 'point_soundevent', g[0], g[1], z + 40); add(`mv_gun_fx_${tg}_${k}`, 'info_particle_system', g[0], g[1], z + 40);
    });
    add(`mv_board_${tg}`, 'info_target', b.fdc[0], b.fdc[1], ground(b.fdc[0], b.fdc[1]));
    addMount(cx - 500 * Math.sign(cx), cy + 420 * Math.sign(cy) * -1, toMid); addMount(cx - 420 * Math.sign(cx), cy - 520 * Math.sign(cy) * -1, toMid);
  }
  for (const f of L.flags) {
    const z = ground(f.x, f.y);
    add('mv_flag_' + f.id, 'info_target', f.x, f.y, z); add('mv_flagpole_' + f.id, 'prop_dynamic', f.x, f.y, z); add('mv_kit_' + f.id, 'info_target', f.x + 110, f.y + 40, z);
    for (let i = 1; i <= 8; i++) { const a = i * Math.PI / 4; add(`mv_flagspawn_${f.id}_${i}`, 'info_teleport_destination', f.x + Math.cos(a) * 240, f.y + Math.sin(a) * 240, z, a * 180 / Math.PI + 180); }
  }
  addMount(120, -300, 0); addMount(2500, 780, 200);
  for (let i = 1; i <= 16; i++) { add('mv_boom_fx_' + i, 'info_particle_system', 0, 0, PARK_Z); add('mv_dirt_fx_' + i, 'info_particle_system', 0, 0, PARK_Z); add('mv_boom_snd_' + i, 'point_soundevent', 0, 0, PARK_Z);
    add('mv_whistle_snd_' + i, 'point_soundevent', 0, 0, PARK_Z); add('mv_shake_' + i, 'env_shake', 0, 0, PARK_Z); add('mv_rocket_' + i, 'prop_dynamic', 0, 0, PARK_Z); }
  for (let i = 1; i <= 24; i++) add('mv_tracer_' + i, 'prop_dynamic', 0, 0, PARK_Z);
  for (let i = 1; i <= 10; i++) add('mv_marker_' + i, 'prop_dynamic', 0, 0, PARK_Z);
  for (let i = 1; i <= 6; i++) add('mv_smoke_fx_' + i, 'info_particle_system', 0, 0, PARK_Z);
  for (let i = 1; i <= 12; i++) add('mv_shell_' + i, 'prop_dynamic', 0, 0, PARK_Z);
  for (let i = 1; i <= 3; i++) add('mv_tunnel_' + i, 'info_teleport_destination', -3000 + i * 700, 2000 - i * 500, ground(-3000 + i * 700, 2000 - i * 500));
  const U = ['models/player/gmod/nva_soldier/nva_soldier.vmdl', 'models/player/gmod/soldier2_woodland/soldier2_woodland.vmdl'];
  U.forEach((m, i) => out.push({ name: 'mv_cache_' + (i + 1), cls: 'prop_dynamic', origin: [0, 64 * i, PARK_Z], angles: [0, 0, 0], model: m }));
  return out;
}
const entsPath = path.join(WORLD, 'entities.json');
const SYNTH = !fs.existsSync(entsPath);
const entDefs = SYNTH ? synthesise() : JSON.parse(fs.readFileSync(entsPath, 'utf8'));
// (PT9 / perf B2) hudcopies=<n> (default 32 since playtest 14: mv_hud, mv_hud_2 .. mv_hud_32 in tools/make_map.py; 8 before): the copies a map
// carries; added here when out/entities.json does not have them yet. hudcopies=1: the map as it was (one layout for everyone).
const HUDCOPIES = Math.max(1, +(opt.hudcopies || 32));
if (opt.looks === '0') for (let i = entDefs.length - 1; i >= 0; i--) if (/^mv_cache_/.test(entDefs[i].name || '') && /\/(m70|vz54)\//.test(entDefs[i].model || '')) entDefs.splice(i, 1);      // (looks=0: the map holds neither rifle; since playtest 14 it does)
{
  const h0 = entDefs.find((e) => e.name === 'mv_hud');
  if (h0) for (let k = 2; k <= HUDCOPIES; k++) if (!entDefs.some((e) => e.name === 'mv_hud_' + k)) entDefs.push({ ...h0, name: 'mv_hud_' + k, origin: [h0.origin[0] + 16 * k, h0.origin[1], h0.origin[2]] });
  if (HUDCOPIES === 1) for (let i = entDefs.length - 1; i >= 0; i--) if (/^mv_hud_\d+$/.test(entDefs[i].name || '')) entDefs.splice(i, 1);
}
// (PT9 / perf B4) the waterfall / river-fog emitters the particle gate drives (tools/mv_falls_fx.py, tools/mv_atmos.py), when the
// entity list does not carry them: two at the falls, two fog banks
if (!entDefs.some((e) => /^mv_falls_fx_|^mv_atmos_fog_/.test(e.name || ''))) {
  const F = [['mv_falls_fx_n_1', -2600, 2400], ['mv_falls_fx_n_2', -2450, 2450], ['mv_atmos_fog_1', 0, 0], ['mv_atmos_fog_2', 2200, -1600]];
  for (const [n, x, y] of F) entDefs.push({ name: n, cls: 'info_particle_system', origin: [x, y, ground(x, y) + 40], angles: [0, 0, 0] });
}
// (round 7 K3) the rain columns (tools/mv_places.py), when the entity list does not carry them
if (!entDefs.some((e) => /^mv_rain_/.test(e.name || ''))) L.flags.forEach((f, i) => entDefs.push({ name: 'mv_rain_' + (i + 1), cls: 'info_particle_system', origin: [f.x, f.y, ground(f.x, f.y) + 700], angles: [0, 0, 0] }));
// what-if for the layout: move.<flag>=dx,dy shifts a flag with its pole, crate and deploy points (balance experiments only)
for (const k of Object.keys(opt)) if (k.startsWith('move.')) { const id = k.slice(5), [dx, dy] = opt[k].split(',').map(Number); for (const e of entDefs) if (new RegExp('^mv_(flag|flagpole|kit|flag_snd)_' + id + '$|^mv_flagspawn_' + id + '_').test(e.name || '')) { e.origin[0] += dx; e.origin[1] += dy; } }
// what-if: spawnflip.<flag>=1 mirrors that flag's deploy points through the flag (the other bank / side)
for (const k of Object.keys(opt)) if (k.startsWith('spawnflip.')) { const id = k.slice(10), f = entDefs.find((e) => e.name === 'mv_flag_' + id); if (f) for (const e of entDefs) if (new RegExp('^mv_flagspawn_' + id + '_').test(e.name || '')) { e.origin[0] = 2 * f.origin[0] - e.origin[0]; e.origin[1] = 2 * f.origin[1] - e.origin[1]; } }
// (23 Dec) the passengers' parachutes (tools/mv_entities.py), when the entity list does not carry them; chutes=0: a map without
if (opt.chutes === '0') { for (let i = entDefs.length - 1; i >= 0; i--) if (/^mv_chute_/.test(entDefs[i].name || '')) entDefs.splice(i, 1); }
else if (!entDefs.some((e) => /^mv_chute_/.test(e.name || ''))) for (let k = 1; k <= 10; k++) {
  entDefs.push({ name: 'mv_chute_' + k, cls: 'prop_dynamic', origin: [-700 + 60 * k, -1300, PARK_Z], angles: [0, 0, 0], model: 'models/mv/chute_canopy/chute_canopy.vmdl' });
  entDefs.push({ name: 'mv_chute_snd_' + k, cls: 'point_soundevent', origin: [-700 + 60 * k, -1330, PARK_Z], angles: [0, 0, 0] });
}
// (23 Dec) the gun parts of the airframes (mv_dgun_<tag>, tools/heli_guns.py) and the PAVN's ZPU-4 (a mount zpu4:t), when the entity list does not
// carry them. guns=0, and every balance run without guns=1: a map without
const ADD_GUNS = opt.guns ? opt.guns !== '0' : !BAL;
let zpuMount = 0;
if (ADD_GUNS) {
  for (const e of entDefs.filter((q) => /^mv_heli_(t|ct)_\d$/.test(q.name || ''))) { const n = e.name.replace('mv_heli_', 'mv_dgun_'); if (!entDefs.some((q) => q.name === n)) entDefs.push({ name: n, cls: 'prop_dynamic', origin: [e.origin[0], e.origin[1], e.origin[2] + 60], angles: [0, 90, 0], model: 'models/mv/ext/hip/hip_doorgun.vmdl' }); }
  if (!SYNTH && !entDefs.some((e) => /^mv_mountinfo_/.test(e.name || '') && /^zpu4:/.test(e.message || ''))) {
    zpuMount = 1 + Math.max(...entDefs.map((e) => +((/^mv_mount_(\d+)$/.exec(e.name || '') || [])[1] || 0)));
    const [cx, cy] = L.t.centre, a = Math.atan2(-cy, -cx), x = cx + Math.cos(a) * 700, y = cy + Math.sin(a) * 700, z = ground(x, y), yaw = a * 180 / Math.PI;
    entDefs.push({ name: 'mv_mount_' + zpuMount, cls: 'prop_dynamic', origin: [x, y, z + 60], angles: [0, yaw, 0], model: 'models/mv/zpu4_gun/zpu4_gun.vmdl' }, { name: 'mv_mountseat_' + zpuMount, cls: 'info_teleport_destination', origin: [x - Math.cos(a) * 110, y - Math.sin(a) * 110, z + 8], angles: [0, yaw, 0] },
      { name: 'mv_mount_snd_' + zpuMount, cls: 'point_soundevent', origin: [x, y, z + 70], angles: [0, 0, 0] }, { name: 'mv_mountinfo_' + zpuMount, cls: 'info_target', origin: [x, y, z + 80], angles: [0, yaw, 0], message: 'zpu4:t' });
  }
}
// (24 Dec) the recon run's radar marks and aircraft and the health box's holder (tools/mv_entities.py), when the entity list does not carry them yet; recon=0: a
// map without them (the script then makes its marks with Entities.Spawn)
if (opt.recon === '0') { for (let i = entDefs.length - 1; i >= 0; i--) if (/^mv_radar_|^mv_recon_|^mv_medbox_/.test(entDefs[i].name || '')) entDefs.splice(i, 1); }
else if (!entDefs.some((e) => e.name === 'mv_radar_1')) {
  const at = [0, 0, PARK_Z], angles = [0, 0, 0];
  for (let k = 1; k <= 40; k++) entDefs.push({ name: 'mv_radar_' + k, cls: 'radar_element', origin: at, angles });
  for (const k of [1, 2]) entDefs.push({ name: 'mv_recon_' + k, cls: 'prop_dynamic', origin: at, angles, model: 'models/mv/recon_plane/recon_plane.vmdl' }, { name: 'mv_recon_snd_' + k, cls: 'point_soundevent', origin: at, angles });
  entDefs.push({ name: 'mv_medbox_model', cls: 'prop_dynamic', origin: at, angles, model: 'models/mv/med_box/med_box.vmdl' });
}
let lobby = [];
// (26 Dec) a round restart leaves the custom_hud_layout entities alone (they are on CS2's list of entities to keep, server.dll), with every player's state.
// hudremake=1: they are made anew, as this stand-in and the script believed until then
function makeWorld() {
  const kept = opt.hudremake === '1' ? [] : [...world.values()].filter((e) => e instanceof Hud);
  for (const e of world.values()) if (!kept.includes(e)) e.valid = false;
  world.clear();
  for (const e of entDefs) {
    if (!e.name) continue;
    const o = { x: e.origin[0], y: e.origin[1], z: e.origin[2] }, a = { pitch: e.angles[0], yaw: e.angles[1], roll: e.angles[2] };
    const ent = e.cls === 'custom_hud_layout' ? new Hud(e.name, e.cls, o, a) : e.cls === 'radar_element' ? new RadarPoint(e.name, e.cls, o, a) : new Ent(e.name, e.cls, o, a);
    ent.model = e.model || ''; world.set(e.name, ent);
  }
  for (const e of kept) world.set(e.name, e);
  lobby = entDefs.filter((e) => e.cls.startsWith('info_player'));
  if (!kept.length) { hudState.clear(); slotLayout.clear(); capturedBy.clear(); }        // (new layout entities: their per-player state and captures are gone)
}
makeWorld();

// ------------------------------------------------------------------ players
const IN = { NONE: 0, FORWARD: 1, BACK: 2, LEFT: 4, RIGHT: 8, WALK: 16, DUCK: 32, JUMP: 64, USE: 128, ATTACK: 256, ATTACK2: 512, RELOAD: 1024, SHOW_SCORES: 2048, LOOK_AT_WEAPON: 4096 };
const DT = { GENERIC: 0, CRUSH: 1, BULLET: 2, SLASH: 4, BURN: 8, VEHICLE: 16, FALL: 32, BLAST: 64, CLUB: 128, SHOCK: 256 };
const DF = { NONE: 0, SUPPRESS_HEALTH_CHANGES: 1, SUPPRESS_PHYSICS_FORCE: 2, SUPPRESS_EFFECTS: 4, PREVENT_DEATH: 8, FORCE_DEATH: 16, SUPPRESS_DAMAGE_MODIFICATION: 32, IGNORE_ARMOR: 64 };
const hooks = {};
const WEAPONS = new Set(['weapon_knife', 'weapon_glock', 'weapon_hkp2000', 'weapon_ak47', 'weapon_m4a1', 'weapon_negev', 'weapon_m249', 'weapon_taser', 'weapon_scar20', 'weapon_g3sg1', 'weapon_p250',
  // batch G: the marksman SKS, the upgrades and the frag pouch (docs/WEAPONS.md)
  'weapon_galilar', 'weapon_mac10', 'weapon_m4a1_silencer', 'weapon_nova', 'weapon_ssg08', 'weapon_awp', 'weapon_hegrenade', 'weapon_smokegrenade', 'weapon_molotov', 'weapon_incgrenade',
  // overhaul 6 S2: the US starting rifle and the US carbine
  'weapon_famas', 'weapon_sg556', 'weapon_mp7', 'weapon_mp5sd', 'weapon_ump45',
  // overhaul 2: the pilots' pistols and the aid stations' medi-shot (MOCK_REFUSE=weapon_tec9,... makes the server refuse classes: fallbacks)
  'weapon_tec9', 'weapon_fiveseven', 'weapon_healthshot'].filter((w) => !(process.env.MOCK_REFUSE || '').split(',').includes(w)));
// (S3) GetData's ammo maxima and the ammo getters: the SUPPORT's ammo crate refills the reserve to the weapon's own maximum.
// (overhaul 6 final fix) MOCK_CLIPS=1: the reserve is counted in magazines (4), as this addon's vdata sets m_bReserveAmmoAsClips
const RESMAX = process.env.MOCK_CLIPS ? 4 : 90;
class Weapon { constructor(n, owner) { this.n = n; this.owner = owner; this.given = time; this.model = 'class/' + n; this.clip = 30; this.reserve = RESMAX; this.removed = false; } GetClassName() { return this.n; } GetOwner() { return this.owner; }
  GetData() { return { GetDamage: () => 30, GetMaxClipAmmo: () => 30, GetMaxReserveAmmo: () => RESMAX }; } IsValid() { return !this.removed; } Remove() { this.removed = true; }
  GetClipAmmo() { return this.clip; } GetReserveAmmo() { return this.reserve; }
  SetClipAmmo(v) { if (!Number.isInteger(v) || v < 0) throw new Error('bad clip ' + v); this.clip = v; } SetReserveAmmo(v) { if (!Number.isInteger(v) || v < 0) throw new Error('bad reserve ' + v); this.reserve = v; }
  FireInput(o) { if (o.input !== 'Skin' || ![0, 1, 2, 3].includes(o.value)) throw new Error('weapon input ' + JSON.stringify(o)); this.skin = o.value; }      // (mv-2.5) mv_skin
  // (mv-2.6) a gun takes another model only in the tick it is given; a model that is not loaded changes nothing (cs2-gotchas)
  GetModelName() { return this.model; } SetModel(m) { if (this.given !== time) fail('SetModel on a gun held already: ' + this.n); if (modelLoaded(m)) { this.model = m; stats.gunModels = (stats.gunModels || 0) + 1; } } }
function modelLoaded(m) { return precached.has(m) || [...world.values()].some((e) => e.model === m) || !!(plugin && plugin.precached.has(m)); }
const precached = new Set();
class Cam extends Ent {
  constructor(p) { super('', 'camera', { x: 0, y: 0, z: 0 }); this.p = p; this.mode = 0; this.parent = p; }
  SetMode(m) { if (![0, 1, 2, 3].includes(m)) throw new Error('bad camera mode'); this.mode = m; stats.cam++; } GetMode() { return this.mode; }
  SetFollowConfig(c) { if (!c.followEntity || !c.followEntity.IsValid()) throw new Error('follow without a valid entity'); for (const k of ['followOffset', 'cameraOffset']) if (c[k] && !fin(c[k])) throw new Error('bad ' + k); stats.cam++; }
}
class Pawn extends Ent {
  constructor(ctl) { super('', 'player', { x: 0, y: 0, z: 0 }); this.ctl = ctl; this.hp = 100; this.armor = 0; this.helmet = false; this.weapons = []; this.keys = 0; this.mt = 2; this.eye = { pitch: 0, yaw: 0, roll: 0 }; this.active = null; this.model = 'agents/models/stock.vmdl'; }
  GetPlayerController() { return this.driver || this.ctl; } GetOriginalPlayerController() { return this.ctl; } GetTeamNumber() { return this.ctl.team; } IsAlive() { return this.hp > 0; }
  GetHealth() { return this.hp; } GetMaxHealth() { return 100; } SetHealth(v) { if (!Number.isInteger(v)) throw new Error('SetHealth non-integer ' + v); this.hp = v; }
  GetArmor() { return this.armor; } SetArmor(v) { if (!Number.isInteger(v)) throw new Error('SetArmor non-integer ' + v); this.armor = v; } HasHelmet() { return this.helmet; } SetHasHelmet(v) { this.helmet = !!v; }
  // (PT9) while a layout holds his input capture (cursor mode) no key reaches the game; while CS2 freezes the round (mp_freezetime)
  // MOUSE1 / MOUSE2 do not reach it either (the playtest 9 briefing: the class keys did nothing for the first seconds)
  IsInputPressed(b) { stats.inputs++; if (b & (b - 1)) throw new Error('masked IsInputPressed'); if (captured(this.ctl.slot)) return false; if (frozenNow() && (b === IN.ATTACK || b === IN.ATTACK2) && !FREEZEINPUT) return false; return (this.keys & b) !== 0; }
  // a tap shorter than a tick: the stand-in's keys last whole ticks, so the per-tick read already sees every press; quick=<bits> (the
  // pt9 piece) is a press and release inside one tick that only WasInputJustPressed sees
  WasInputJustPressed(b) { if (b & (b - 1)) throw new Error('masked WasInputJustPressed'); if (captured(this.ctl.slot)) return false; return ((this.quick || 0) & b) !== 0; }
  SetEyeAngles(a) { checkAng(a, 'eye'); this.eye = { ...a }; } GetEyeAngles() { return { ...this.eye }; } GetEyePosition() { return { x: this.pos.x, y: this.pos.y, z: this.pos.z + 64 }; }
  SetMoveType(m) { this.use(); if (![0, 2].includes(m)) throw new Error('bad move type ' + m); this.mt = m; } GetMoveType() { return this.mt; } IsDucked() { return (this.keys & IN.DUCK) !== 0; } IsCrouched() { return this.IsDucked(); }
  GetGroundEntity() { return this.pos.z <= ground(this.pos.x, this.pos.y) + 2 || this.pos.z < LOBBY_Z + 100 ? worldEnt : undefined; }
  SetModel(m) { if (![...world.values()].some((e) => e.model === m) && !m.startsWith('agents/') && !(plugin && plugin.precached.has(m))) throw new Error('SetModel to a model no cache prop holds: ' + m); this.model = m; stats.setmodel = (stats.setmodel || 0) + 1;
    // (overhaul 6, S1 / S4) the ClothCrashGuard rule: a model set on a dead pawn crashes clients; and in server mode with the plugin's skins
    // the script must leave SetModel to the plugin
    if (this.hp <= 0 || !this.valid) stats.setModelDead = (stats.setModelDead || 0) + 1;
    // (S4) the script's own SetModel inside the spawn grace (0.2 s, ClothCrashGuard README "SetModelSafe"); the plugin has its own gate
    if (!pluginSetting && this.bornAt !== undefined && time - this.bornAt < 0.2 - 1e-6) { stats.setModelGrace = (stats.setModelGrace || 0) + 1; const ex = stats.setModelGraceEx || (stats.setModelGraceEx = []); if (ex.length < 3) { const q = D && D.players.get(this.ctl.slot); ex.push('slot ' + this.ctl.slot + ' ' + (this.ctl.bot ? 'bot' : 'human') + ' t ' + time.toFixed(3) + ' born ' + this.bornAt.toFixed(3) + ' spawnAt ' + (q ? q.spawnAt : '?') + ' TNOW ' + (D ? D.now && D.now() : '?') + ' ' + m); } }
    if (!pluginSetting) { stats.scriptSetModel = (stats.scriptSetModel || 0) + 1; if (D && D.srv && D.srv.on && D.srv.skins) stats.scriptSetModelSrv = (stats.scriptSetModelSrv || 0) + 1; } }
  GetCustomCamera() { return this.cam || (this.cam = new Cam(this)); }
  DestroyWeapons() { this.weapons = []; this.active = null; } DestroyWeapon(w) { this.weapons = this.weapons.filter((x) => x !== w); if (this.active === w) this.active = this.weapons[0] || null; }
  GiveNamedItem(n, dep) { if (!WEAPONS.has(n)) throw new Error('unknown weapon ' + n); if (this.weapons.find((w) => w.n === n)) throw new Error('duplicate weapon ' + n); const w = new Weapon(n, this); this.weapons.push(w); if (dep || !this.active) this.active = w; }
  FindWeapon(n) { return this.weapons.find((w) => w.n === n); } GetActiveWeapon() { return this.active || undefined; }
  SwitchToWeapon(w) { if (this.weapons.includes(w)) this.active = w; }
  Reset() { spawn(this.ctl, true); }
  // weapon: this stand-in's own extension (CS2 names the weapon of a bullet kill itself)
  TakeDamage(d) {
    if (!(d.damage > 0) || !Number.isFinite(d.damage)) throw new Error('bad damage ' + d.damage);
    if (this.hp <= 0) return 0;
    if (d.attacker !== undefined && !(d.attacker instanceof Ent)) throw new Error('bad attacker');
    if (this.ctl.god && !((d.damageFlags || 0) & DF.FORCE_DEATH)) return 0;
    let dmg = d.damage;
    if (hooks.mod) { const r = hooks.mod({ player: this, damage: dmg, damageTypes: d.damageTypes || 0, damageFlags: d.damageFlags || 0, hitGroup: 0, attacker: d.attacker, inflictor: d.inflictor, weapon: d.weapon });
      if (r && r.abort) { stats.blocked++; if ((d.damageTypes || 0) & DT.FALL) stats.fallBlocked++; return 0; } if (r && r.damage !== undefined) dmg = r.damage; }
    stats.dmg++;
    hooks.damage && hooks.damage({ player: this, damage: dmg, damageTypes: d.damageTypes || 0, damageFlags: d.damageFlags || 0, hitGroup: 0, attacker: d.attacker, inflictor: d.inflictor, weapon: d.weapon });
    this.hp -= Math.round(dmg); if ((d.damageFlags || 0) & DF.FORCE_DEATH) this.hp = 0;
    if (this.hp <= 0) { this.hp = 0; die(this, d.attacker, d.weapon, d.inflictor); }
    return dmg;
  }
}
class Ctl extends Ent {
  constructor(slot, team, bot) { super('', 'cs_player_controller', { x: 0, y: 0, z: 0 }); this.slot = slot; this.team = team; this.bot = bot; this.pawn = new Pawn(this); this.drv = {}; this.q = []; this.hold = 0; this.stunt = ''; this.god = false; this.spec = false; this.gone = false; this.name = ''; }
  // a human playing a bot (takeover): CS2 is assumed to answer GetPlayerPawn with the bot's pawn; the script must not depend on it
  IsControllingBot() { return !!this.ctrl; } GetControlledBotPawn() { return this.ctrl || undefined; }
  GetPlayerSlot() { return this.slot; } GetPlayerPawn() { return this.spec || this.gone ? undefined : this.ctrl || this.pawn; } IsBot() { return this.bot; } GetPlayerName() { return this.name || (this.bot ? 'bot' : 'p') + this.slot; } GetTeamNumber() { return this.team; }
  IsConnected() { return !this.gone; }
  GetScore() { return this.score || 0; } AddScore(n) { if (!Number.isInteger(n)) throw new Error('AddScore ' + n); this.score = Math.max(0, (this.score || 0) + n); }      // (26 Dec: 73_points.js)
}
const worldEnt = new Ent('world', 'worldent', { x: 0, y: 0, z: 0 });
const ctls = [];                                  // by slot; a slot can be empty (undefined) for a while in the churn scenario
// a departed player's controller CS2 leaves in the slot (gone: IsConnected false, no pawn) is nobody: the drivers skip it
const everyone = () => ctls.filter((c) => c && !c.gone);
// a player leaves and CS2 keeps the controller in the slot, with no disconnect event (a bot kicked by bot_quota fill); the slot is
// emptied after `linger` seconds
function depart(c, linger) { c.gone = true; c.pawn.valid = false; const slot = c.slot; at(linger, () => { if (ctls[slot] === c) ctls[slot] = undefined; }); }
function spawn(c, samePawn) {
  if (c.spec || ctls[c.slot] !== c || c.ctrl) return;      // no respawn while playing a bot
  const sp = lobby.filter((e) => (e.cls.endsWith('terrorist') && !e.cls.includes('counter')) === (c.team === 2));
  const e = sp[c.slot % sp.length];
  if (!samePawn) { c.pawn.valid = false; c.pawn = new Pawn(c); } else { c.pawn.hp = 100; c.pawn.mt = 2; }
  c.pawn.pos = { x: e.origin[0], y: e.origin[1], z: e.origin[2] }; c.pawn.vel = { x: 0, y: 0, z: 0 };
  c.drv = { born: time }; c.pawn.bornAt = time;
  hooks.reset && hooks.reset({ player: c.pawn });
}
const later = [];
function at(dt, fn) { later.push({ at: time + dt, fn }); }
// balance runs: every death of a deployed player as [side, class, seconds since his deploy, killed by an enemy, deploy point kind], the class
// seconds a side, the ticket difference every 10 s and when each flag was first taken (test/balance_pool.mjs pools them)
const pool = { deaths: [], cls: { 2: {}, 3: {} }, line: [], first: {} };
function poolDeath(pawn, attacker) {
  const q = P(pawn.ctl); if (!q || !q.deployed) return;
  pool.deaths.push([q.team, q.cls, +(time - q.deployedAt).toFixed(1), attacker && attacker.ctl && attacker.ctl.team !== q.team ? 1 : 0, pawn.ctl.depKind || 'base']);
}
// with plugin=1: at minute 5, 10 and 15 of the battle, for every human (the test's models, not people): the points he has earned in this round, as if
// nothing were spent and with no cap, plus what he carried in; and how many of them have bought what. A round that is over by then adds nothing
const purseAt = [5, 10, 15], purse = [];
function lookAtPurses() {
  const men = everyone().filter((c) => !c.bot && !c.spec && P(c) && P(c).team).map((c) => plugin.acc(c.slot)).filter(Boolean), buyers = {}, bought = {};
  for (const a of men) { for (const id of a.got) bought[id] = (bought[id] || 0) + 1; for (const id of new Set(a.got)) buyers[id] = (buyers[id] || 0) + 1; }
  purse.push({ min: purseAt.shift(), men: men.map((a) => a.made + a.brought), brought: men.reduce((n, a) => n + a.brought, 0), buyers, bought });
}
function die(pawn, attacker, weapon, inflictor) { stats.kills++; killsOf.push([time, attacker && attacker.ctl ? attacker.ctl.slot : -1, weapon ? weapon.n : '']); if (BAL) poolDeath(pawn, attacker); hooks.kill && hooks.kill({ player: pawn, attacker, inflictor, weapon }); const c = pawn.ctl; at(2, () => { if (ctls[c.slot] === c && c.pawn === pawn) spawn(c); }); }
// load = seconds the client is still loading after its first spawn (HUD calls lost); OnPlayerActivate fires when it is done
function addPlayer(bot, slot, load) {
  const s = slot === undefined ? ctls.length : slot; const c = new Ctl(s, s % 2 !== +(opt.flip === '1') ? 3 : 2, bot); ctls[s] = c;
  if (load > 0) { loading.add(s); at(load, () => { if (ctls[s] !== c) return; loading.delete(s); hooks.pactivate && hooks.pactivate({ player: c }); }); }
  else loading.delete(s), hooks.pactivate && hooks.pactivate({ player: c });
  spawn(c); return c;
}

// ------------------------------------------------------------------ engine API (current names only)
function traceLine(o) {
  stats.traces++;
  for (const v of [o.start, o.end]) if (!fin(v)) throw new Error('bad trace ' + JSON.stringify(o));
  if (o.ignoreEntity !== undefined && !Array.isArray(o.ignoreEntity) && !(o.ignoreEntity instanceof Ent)) throw new Error('bad ignoreEntity');
  const d = { x: o.end.x - o.start.x, y: o.end.y - o.start.y, z: o.end.z - o.start.z }, len = Math.hypot(d.x, d.y, d.z);
  const res = (f, normal, ent, solid) => ({ didHit: f < 1, fraction: f, end: { x: o.start.x + d.x * f, y: o.start.y + d.y * f, z: o.start.z + d.z * f }, normal, hitEntity: ent, startedInSolid: !!solid });
  let f = 1, normal = { x: 0, y: 0, z: 1 };
  if (o.start.z < ground(o.start.x, o.start.y) - 1) return res(0, normal, worldEnt, true);
  if (Math.abs(d.x) < 1e-6 && Math.abs(d.y) < 1e-6) { const g = ground(o.start.x, o.start.y); if (o.end.z < g) f = (o.start.z - g) / Math.max(1e-6, o.start.z - o.end.z); }
  else {
    const steps = Math.max(2, Math.min(40, Math.ceil(len / 90)));
    let pf = 0;
    for (let i = 1; i <= steps; i++) {
      const cf = i / steps, x = o.start.x + d.x * cf, y = o.start.y + d.y * cf, z = o.start.z + d.z * cf;
      if (z < ground(x, y)) {
        let lo = pf, hi = cf;
        for (let k = 0; k < 7; k++) { const m = (lo + hi) / 2; if (o.start.z + d.z * m < ground(o.start.x + d.x * m, o.start.y + d.y * m)) hi = m; else lo = m; }
        f = lo;
        const gl = ground(o.start.x + d.x * lo, o.start.y + d.y * lo), gh = ground(o.start.x + d.x * hi, o.start.y + d.y * hi);
        if (gh - gl > 40) { const h = Math.hypot(d.x, d.y) || 1; normal = { x: -d.x / h, y: -d.y / h, z: 0 }; }   // a wall (karst side, plateau edge)
        break;
      }
      pf = cf;
    }
  }
  let hitEnt = f < 1 ? worldEnt : undefined;
  if (!o.ignorePlayers && len > 1) {
    const ign = Array.isArray(o.ignoreEntity) ? o.ignoreEntity : o.ignoreEntity ? [o.ignoreEntity] : [];
    for (const c of everyone()) {
      const p = c.pawn; if (c.spec || p.hp <= 0 || p.pos.z < -1000 || ign.includes(p) || (p.scale || 1) < 0.5) continue;
      const w = { x: p.pos.x - o.start.x, y: p.pos.y - o.start.y, z: p.pos.z + 40 - o.start.z }, t = (w.x * d.x + w.y * d.y + w.z * d.z) / len;
      if (t <= 0 || t >= f * len) continue;
      if (Math.hypot(w.x - d.x * t / len, w.y - d.y * t / len, w.z - d.z * t / len) < 26) { f = t / len; hitEnt = p; normal = { x: 0, y: 0, z: 1 }; }
    }
  }
  const r = res(f, normal, hitEnt, false);
  if (f >= 1) { r.didHit = false; r.hitEntity = undefined; }
  return r;
}
const strict = (name, obj) => new Proxy(obj, { get(t, k) { if (k in t || typeof k === 'symbol') return t[k]; throw new Error(name + '.' + String(k) + ' is not in the current API (deprecated or misspelt)'); } });
const lookedUpMissing = new Set();
// mv_snd_*: the round stings (overhaul 1); the script tolerates a missing emitter (and its _a / _b pair)
// (overhaul 2: the per-side helicopter sound emitters mv_heli_<t|ct>_snd_<role> and the per-pad alternative names are looked up at load)
const OPTIONAL = [/^mv_hud_\d+$/, /^mv_flag_snd_/, /^mv_cache_\d+$/, /^mv_mount_\d+$/, /^mv_tunnel_\d+$/, /^mv_snd_/, /^mv_heli_.*_snd_/, /^mv_dgun_/,
  /^mv_rocket_fx_\d+$/,
  /^mv_cfx_/,                                     // the combat effects' pools (45_combatfx.js): a map without them plays without the added layers
  /^mv_gunseat_/, /^mv_gun_load_snd_/,
  /^mv_flagcloth_/,                                // (26 Dec) the flag's cloth as a prop of its own: without it the pole's 21 poses show the height
  /^mv_radar_\d+$/, /^mv_recon_(snd_)?\d$/, /^mv_medbox_/,      // (24 Dec) the recon run's radar marks and aircraft, the health box: recon=0 takes them out
  /^mv_chute_(snd_)?\d+$/,      // (23 Dec) the canopies: without them the passenger comes down unseen
  /^mv_crate_\d+$/];   // (overhaul 6, S3) the ammo crate pool is optional: without it the crate is spawned (Entities.Spawn)   // (overhaul 4, track A) the sight seat has a fallback beside the breech until the map is regenerated; the load sound is optional   // (overhaul 4) the rocket trails are cosmetic: trail() skips a map without them
const Instance = strict('Instance', {
  _think: null, _next: undefined,
  GetGameTime: () => time, SetThink: (f) => { Instance._think = f; }, SetNextThink: (t) => { if (!Number.isFinite(t)) throw new Error('bad think time'); Instance._next = t; },
  OnActivate: (f) => { hooks.activate = f; }, OnRoundStart: (f) => { hooks.round = f; }, OnBeginRoundRestart: (f) => { hooks.beginRestart = f; },
  // (overhaul 6, S1) the stand-in plugin sees spawns, deaths and disconnects as CounterStrikeSharp's events would
  OnPlayerReset: (f) => { hooks.reset = (d) => { if (plugin && d.player && d.player.ctl) plugin.spawned(d.player.ctl.slot); return f(d); }; },
  OnPlayerDisconnect: (f) => { hooks.disc = (d) => { if (plugin) plugin.leave(d.playerSlot); return f(d); }; },
  OnPlayerKill: (f) => { hooks.kill = (d) => { if (plugin && d.player && d.player.ctl) plugin.death(d.player.ctl.slot); return f(d); }; },
  OnScriptInput: (name, f) => { if (typeof name !== 'string' || !name || typeof f !== 'function') throw new Error('bad OnScriptInput'); (hooks.inputs || (hooks.inputs = {}))[name] = f; }, OnPlayerChat: (f) => { hooks.chat = f; }, OnBulletImpact: (f) => { hooks.bullet = f; }, OnModifyPlayerDamage: (f) => { hooks.mod = f; },
  OnPlayerDamage: (f) => { hooks.damage = f; }, OnGunFire: (f) => { hooks.gunfire = f; }, OnScriptReload: (c) => { hooks.reloadCfg = c; },
  OnPlayerActivate: (f) => { hooks.pactivate = f; }, OnBotControl: (f) => { hooks.botctl = f; }, OnWeaponDrop: (f) => { hooks.wdrop = f; },
  OnGrenadeThrow: (f) => { hooks.nade = f; },      // (25 Dec) the boxes' grenades (28_crate)
  OnKnifeAttack: (f) => { hooks.knife = f; },      // (overhaul 6, S4) the seat's knife backstop
  OnCustomHudClicked: (f) => { if (typeof f !== 'function') throw new Error('bad OnCustomHudClicked'); hooks.click = f; },      // (PT9 1c)
  GetPlayerController: (s) => ctls[s], GetAllPlayerControllers: () => ctls.filter((c) => c && !c.gone), TraceLine: traceLine,
  Precache: (o) => { if (!o || (o.resources && !o.resources.every((r) => typeof r === 'string' && /\.(vmdl|vpcf|vmat|vsnd)$/.test(r)))) throw new Error('bad Precache ' + JSON.stringify(o)); stats.precache = (stats.precache || 0) + 1; if (opt.looks !== '0') for (const r of o.resources || []) precached.add(r); return undefined; },
  // a box: the stand-in world has no props, so only the terrain and the test's own blocks (mockBlocks: { x, y, r }) are solid
  TraceBox: (o) => {
    stats.traces++;
    for (const v of [o.start, o.end, o.mins, o.maxs]) if (!fin(v)) throw new Error('bad TraceBox ' + JSON.stringify(o));
    const solid = o.start.z + o.mins.z < ground(o.start.x, o.start.y) - 1 || mockBlocks.some((b) => Math.hypot(o.start.x - b.x, o.start.y - b.y) < b.r);
    if (!solid && o.end.z < o.start.z && o.end.x === o.start.x && o.end.y === o.start.y) {      // straight down: it comes to rest on the highest ground under it
      const g = Math.max(...[[0, 0], [o.mins.x, o.mins.y], [o.mins.x, o.maxs.y], [o.maxs.x, o.mins.y], [o.maxs.x, o.maxs.y]].map(([x, y]) => ground(o.start.x + x, o.start.y + y)));
      if (g > o.start.z) return { didHit: true, startedInSolid: true, fraction: 0, end: { ...o.start }, normal: { x: 0, y: 0, z: 1 } };
      if (g > o.end.z) return { didHit: true, startedInSolid: false, fraction: (o.start.z - g) / (o.start.z - o.end.z), end: { ...o.start, z: g }, normal: { x: 0, y: 0, z: 1 } };
    }
    return { didHit: solid, startedInSolid: solid, fraction: solid ? 0 : 1, end: { ...(solid ? o.start : o.end) }, normal: { x: 0, y: 0, z: 1 } };
  },
  // as a player would collide: ground, blocks and every other living man (a box 32 wide)
  TracePlayer: (o) => {
    stats.traces++; if (!fin(o.start) || (o.end && !fin(o.end)) || !o.player) throw new Error('bad TracePlayer ' + JSON.stringify(o.start));
    const s = o.start, solid = s.z < ground(s.x, s.y) - 1 || mockBlocks.some((b) => Math.hypot(s.x - b.x, s.y - b.y) < b.r) || ctls.some((c) => c && !c.gone && c.pawn !== o.player && c.pawn.valid && c.pawn.hp > 0 && !(P(c) && P(c).heli) && Math.abs(c.pawn.pos.x - s.x) < 32 && Math.abs(c.pawn.pos.y - s.y) < 32 && Math.abs(c.pawn.pos.z - s.z) < 72);
    return { didHit: solid, startedInSolid: solid, fraction: solid ? 0 : 1, end: { ...(solid || !o.end ? s : o.end) }, normal: { x: 0, y: 0, z: 1 } };
  },
});
if (opt.solid === '1') FLOORS = [...world].filter(([n]) => /^mv_flagspawn_/.test(n)).map(([, e]) => ({ x: e.pos.x, y: e.pos.y, z: e.pos.z - 8, r: 330 }));
// (24 Dec) and in every run the ground at the emplaced guns that stand at the edge of a base: the plain ground falls away from 800 u out, the map's base does not. Their gunners
// hung 245 u in the air here, with a view over everything
{ const seats = [...world].filter(([n]) => /^mv_mountseat_/.test(n)).map(([, e]) => ({ x: e.pos.x, y: e.pos.y, z: e.pos.z - 8, r: 130 })).filter((f) => f.z > 100 && f.z - ground(f.x, f.y) > 40); if (seats.length) FLOORS = (FLOORS || []).concat(seats); }
const mockBlocks = [];
let mailEnts = [];   // (S1 review) info_targets the stand-in plugin spawned (its mailboxes), for Entities.FindByClass
const Entities = strict('Entities', {
  FindByName: (n) => { const e = world.get(n); if (!e) { lookedUpMissing.add(n); return []; } return [e]; },
  FindByClass: (c) => { const l = [...world.values()].filter((e) => e.cls === c); if (c === 'info_target') { mailEnts = mailEnts.filter((e) => e.valid); l.push(...mailEnts); } return l; },
  FireInput: (o) => { const e = world.get(o.name); if (!e) throw new Error('Entities.FireInput at a missing entity ' + o.name); e.FireInput(o); },
  // (S3) Entities.Spawn (experimental in cs_script): MOCK_NOSPAWN=1 makes it return nothing (the crate's no-prop path)
  Spawn: (list) => {
    if (!Array.isArray(list) || !list.length) throw new Error('Entities.Spawn needs a list');
    if (process.env.MOCK_NOSPAWN || opt.nospawn === '1') return [];
    return list.map((kv) => {
      if (typeof kv.classname !== 'string' || !kv.classname) throw new Error('Entities.Spawn without a classname');
      if (kv.origin) checkPos(kv.origin, 'Spawn ' + kv.classname); if (kv.angles) checkAng(kv.angles, 'Spawn');
      if (kv.model !== undefined && !/^(weapons\/)?models\/.+\.vmdl$/.test(kv.model)) throw new Error('Entities.Spawn bad model ' + kv.model);
      const e = new (kv.classname === 'radar_element' ? RadarPoint : Ent)(String(kv.targetname || ''), kv.classname, kv.origin || { x: 0, y: 0, z: 0 }, kv.angles); e.model = kv.model || ''; e.spawned = true; e.kv = kv;
      if (e.name) world.set(e.name, e);
      stats.spawnedEnts = (stats.spawnedEnts || 0) + 1; return e;
    });
  },
});
let quota = 0, quotaMode = 'normal';
// (PT9 1a) the server's cvars as CS2 starts the map (gamemode_casual: mp_freezetime 5, warmup); modecfg=1 (scenario pt9) applies the
// mode config 0.5 s AFTER OnActivate (what playtest 9 saw: it reset mp_freezetime and started a warmup). Only cvars on Valve's Workshop
// list can be read (others print DISALLOWED WORKSHOP CONVAR in CS2 and throw): the mock fails a read of one it does not know.
const BOOLCV = new Set(['mp_respawn_on_death_ct', 'mp_respawn_on_death_t']);      // CS2 (23 Dec): GetConvarNumber on a boolean logs an error and gives undefined, and the other way round
const cvars = { mp_timelimit: 5, mp_freezetime: 5, mp_team_intro_time: 6.5, mp_warmuptime: 60, mp_roundtime: 5, mp_maxrounds: 30, mp_respawn_on_death_ct: 0, mp_respawn_on_death_t: 0, bot_quota: 0, bot_quota_mode: 'normal' };
const CVAR_READ_OK = new Set(['mp_freezetime', 'mp_team_intro_time', 'mp_warmuptime', 'mp_roundtime', 'mp_maxrounds', 'mp_respawn_on_death_ct', 'mp_respawn_on_death_t', 'mp_warmup_end', 'bot_quota', 'bot_quota_mode', 'mp_buytime', 'mp_free_armor', 'mp_death_drop_gun', 'mp_solid_teammates', 'mp_timelimit']);
const BOTSIM = SCEN === 'nobots';      // bot_quota, bot_quota_mode and bot_kick do what they do in CS2, whoever sets them; else the bots of a run are the test's
const MODECFG = opt.modecfg === '1' || SCEN === 'pt9' || BOTSIM, FREEZEINPUT = opt.freezeinput === '1';
let freezeUntil = -1, warmup = false, warmupEndAt = -1;
const frozenNow = () => time < freezeUntil;
const Console = strict('Console', {
  GetConvarNumber: (n) => { if (typeof n !== 'string') throw new Error('bad GetConvarNumber'); if (!CVAR_READ_OK.has(n)) { fail('GetConvarNumber of a cvar not on the Workshop list: ' + n); throw new Error('DISALLOWED WORKSHOP CONVAR: ' + n); } stats.cvarReads = (stats.cvarReads || 0) + 1; if (BOOLCV.has(n)) { fail('GetConvarNumber of a boolean cvar: ' + n); return undefined; } return cvars[n]; },
  GetConvarBoolean: (n) => { if (!CVAR_READ_OK.has(n)) { fail('GetConvarBoolean of a cvar not on the Workshop list: ' + n); throw new Error('DISALLOWED WORKSHOP CONVAR: ' + n); } stats.cvarReads = (stats.cvarReads || 0) + 1; if (!BOOLCV.has(n)) { fail('GetConvarBoolean of a cvar that is a number: ' + n); return undefined; } return !!cvars[n]; },
  GetConvarString: (n) => { if (typeof n !== 'string') throw new Error('bad GetConvarString'); if (!CVAR_READ_OK.has(n)) { fail('GetConvarString of a cvar not on the Workshop list: ' + n); throw new Error('DISALLOWED WORKSHOP CONVAR: ' + n); } if (opt.botcfg === 'unread' && n === 'bot_quota_mode') throw new Error('DISALLOWED WORKSHOP CONVAR: ' + n); return n in cvars ? String(cvars[n]) : undefined; },
  RegisterCheatCommand: (n, f) => { if (typeof n !== 'string' || typeof f !== 'function') throw new Error('bad RegisterCheatCommand'); (hooks.cheats || (hooks.cheats = {}))[n] = f; },
  Log: (m) => { stats.msgs.push(String(m)); if (process.env.MOCK_LOG) console.log(time.toFixed(2), String(m)); },
  ServerCommand: (c) => {
    const w = String(c).split(' ')[0]; stats.cmds[w] = (stats.cmds[w] || 0) + 1;
    if (!/^(mp_|say$|echo$|bot_path_require_reachable_goal$|bot_quota$)/.test(w)) throw new Error('server command outside the allowed set: ' + c);
    // (overhaul 6, S1) echo only for the plugin bridge: `echo mv_evt <slot> <op> [args]`
    if (w === 'echo' && !/^echo mv_evt -?\d+ [a-z]+( [A-Za-z0-9_./-]+)*$/.test(String(c))) throw new Error('echo that is not a mv_evt line: ' + JSON.stringify(c));
    if (w === 'echo') { stats.evt = (stats.evt || 0) + 1; lineCheck(String(c).slice(12)); if (plugin) plugin.line(c); if (process.env.MOCK_LOG) console.log(time.toFixed(2), String(c)); return; }
    if (/[;"\x00-\x1f\x7f]/.test(c)) throw new Error('unsafe characters in a server command: ' + JSON.stringify(c));
    { const a = String(c).split(' '); if (/^mp_/.test(w) && a.length === 2 && Number.isFinite(+a[1])) cvars[w] = +a[1]; }
    if (w === 'mp_warmup_end') { warmup = false; warmupEndAt = -1; }
    if (w === 'bot_quota') quota = cvars.bot_quota = +String(c).split(' ')[1]; if (w === 'bot_quota_mode') quotaMode = cvars.bot_quota_mode = String(c).split(' ')[1];
    if (w === 'say') { if (GONE.test(String(c)) && !opt.script) fail('a text that is gone, in chat: ' + c); (stats.chat || (stats.chat = [])).push({ t: time, text: String(c).slice(4) }); if (process.env.MOCK_LOG) console.log(time.toFixed(2), 'CHAT', String(c).slice(4)); }
  },
});
let restartAt = -1, reloadNow = false, reloadedAt = -99, endReload = null;
// (overhaul 6, S1) the stand-in server plugin (test/mock_plugin.mjs): plugin=1 on any run, always in the scenarios about it
const PLUGIN = ['1', 'old', '1.1', '1.2', 'real'].includes(opt.plugin) || ['server', 'shop', 'events', 'armory', 'weapons', 'nades', 'spawnsafe', 'chaos', 'review4', 'ownguns', 'sides'].includes(SCEN);
// the prices this map shows: the plugin's own (the frag pouch of 1.2 is for older builds of the map)
const COSTS = { ...COSTS1, ...NADES.costs };
let pluginSetting = false;
const Plugin = opt.plugin === 'real' ? (await import('../../../create/serverplugins/WarfareMode/tests/joined/real_plugin.mjs')).RealPlugin : MockPlugin;
const plugin = PLUGIN ? new Plugin({
  now: () => time, ctl: (s) => ctls[s],
  state: () => (D && D.game && D.srv ? (D.game.over ? 'over ' : '') + (D.srv.cred ? 'cred ' : '') + (D.srv.on && D.srv.eco ? 'eco ' : '') : ''), tick: () => D.srv.tick,
  input: (name, data) => { const f = hooks.inputs && hooks.inputs[name]; if (!f) { fail('the script has no OnScriptInput ' + name); return; } f(data); },
  makeEnt: (name, hidden) => { const e = new Ent(name, 'info_target', { x: 0, y: 0, z: 0 }); if (!hidden) mailEnts.push(e); return e; },
  setModel: (pawn, m) => { pluginSetting = true; try { pawn.SetModel(m); } finally { pluginSetting = false; } },
  // plugin=real: the world, for its referee and its actors (asked for once everything below is there)
  hooks, opt, fail, world: () => ({ get D() { return D; }, get CONFIG() { return CONFIG; }, ctls, stats, everyone, humans, P, say, putAt, closeIn, baseSpot, textOf, shows, addPlayer, spawn, die, Weapon, RIFLEW, DT, IN, ground, map: world,
    reloadScript: () => { reloadNow = true; }, get warmup() { return warmup; }, set warmup(v) { warmup = v; } }),
}, { mailMode: opt.mailmode || 'spawn', version: opt.plugin === '1' ? '' : opt.plugin || '', ownAll: opt.shopown === '1', guns: opt.guns }) : null;      // guns=0 / guns=1: the plugin's g1 line
// (mv-1.6) the form of every line of the script, with or without a plugin (MAP CONTRACT, WarfareMode docs/CONTRACT.md section 4): this map sends
// what happened and no number of its own. An older build (script=...) is not checked
const ID_ = '[a-z][a-z0-9]{2,15}', IDS_ = ID_ + '(-' + ID_ + '){0,8}', EV_ = '[a-z][a-z0-9]{0,15}', EVS_ = EV_ + '(-' + EV_ + '){0,8}';
const LINES = Object.fromEntries(Object.entries({
  hello: '-1 hello 1 mv-[0-9.]+[a-z]? 0 0 0 pilot 0 1', round: '-1 round \\d+', ping: '-1 ping', nomail: '-1 nomail',
  items: '-1 items skin (0|' + IDS_ + '( ' + IDS_ + ')?)', events: '-1 events (0|' + EVS_ + '( ' + EVS_ + ')?)',
  join: '\\d+ join', earn: '\\d+ earn (kill|assist|bounty|capture|defend|heli|gun|fo|repair|resupply|field|heal) 0 100', buy: '\\d+ buy (rifle|awp|pilot|smoke|fire|frag) \\d+',
  skin: '\\d+ skin (models|agents)/[A-Za-z0-9_./-]+\\.vmdl', crate: '\\d+ crate( 1)?', crategone: '\\d+ crategone',
  wear: '\\d+ wear (t|ct)', refused: '\\d+ refused skin [a-z]+ [a-z0-9]+ [1-4]', shop: '\\d+ shop skin', ev: '\\d+ ev (kill(bot)? 1 ' + EV_ + ' ' + EV_ + '|' + EV_ + '( ([2-9]|1\\d|20))?)',
}).map(([k, v]) => [k, new RegExp('^' + v + '$')]));
function lineCheck(l) {
  if (!D || !D.fn.armoryOpen) return;
  const re = LINES[l.split(' ')[1]], c = ctls[+l.split(' ')[0]];
  if (CONFIG.UNLOCKS.grenades && / buy grenades \d+$/.test(l)) return;      // (a build before mv-1.8)
  if (!re || !re.test(l) || l.length > 400) fail('a line of the wrong form: ' + l);
  if (+l.split(' ')[0] >= 0 && c && c.bot && !/ skin /.test(l)) fail('a line about a bot: ' + l);
}
function redeployWait() { const W = CONFIG.GAME && CONFIG.GAME.WAVE; return 12 + (W && W.ON ? CONFIG.LOBBY_RESPAWN + W.CAP - 10 + 3 : 0); }
const NORESTART = () => !!process.env.MOCK_NORESTART || (SCEN === 'restart' && stats.terminate % 2 === 0);
const GameRules = strict('GameRules', {
  TerminateRound: (reason, delay) => { if (![2, 8, 9].includes(reason)) throw new Error('bad round end reason ' + reason); stats.terminate++; if (!NORESTART()) restartAt = time + (delay || 0) + 4; },
  AddTeamScore: (team, n) => { if (![2, 3].includes(team) || n !== 1) throw new Error('bad AddTeamScore'); stats.score = (stats.score || 0) + 1; (stats.teamScore || (stats.teamScore = { 2: 0, 3: 0 }))[team]++; },
  GetTeamScore: (team) => { if (![2, 3].includes(team)) throw new Error('bad GetTeamScore ' + team); return (stats.teamScore || { 2: 0, 3: 0 })[team]; },
  SetRoundRemainingTime: (t) => { if (!Number.isFinite(t)) throw new Error('bad round time'); }, GetRoundRemainingTime: () => 600,
  // (PT9 1a / 1b) the freeze period starts with each round (mp_freezetime then); a warmup the mode cfg started ends by itself after
  // mp_warmuptime s or at EndWarmup (the next tick), with a CS2 round restart either way
  IsWarmupPeriod: () => warmup, IsFreezePeriod: () => frozenNow(),
  EndWarmup: () => { stats.endWarmup = (stats.endWarmup || 0) + 1; if (warmup) { warmup = false; warmupEndAt = -1; restartAt = time + 1 / 64; stats.warmupRestarts = (stats.warmupRestarts || 0) + 1; } },
});
const dest = path.join(root, 'test/_run' + (opt.tag || (BAL ? '_' + process.pid : '')) + '.mjs');
const built = opt.script ? (() => { const t = fs.readFileSync(path.resolve(root, opt.script), 'utf8'); fs.writeFileSync(dest, t); return { dest, lines: t.split('\n').length }; })() : build(dest);
// (25 Dec) own=0: the old guns and names; own=rpd: the PAVN machine gunner's RPD, own=bolt: the names of the two sniper rifles, own=smg: the medics' two, each without the others (CONFIG.OWN_GUNS works while the script loads, so cfg. comes too late)
// (26 Dec) sides=1 / sides=0: CONFIG.OWN_GUNS.SIDES, a sniper rifle for each side; looks=0: CS2 does not load its models
if (opt.sides) { const t = fs.readFileSync(dest, 'utf8'), a = /CONFIG\.OWN_GUNS\.SIDES = \w+;/; if (!a.test(t)) throw new Error('sides=: no such line in the script'); fs.writeFileSync(dest, t.replace(a, 'CONFIG.OWN_GUNS.SIDES = ' + (opt.sides === '1') + ';')); }
if (opt.own) { const t = fs.readFileSync(dest, 'utf8'), a = /CONFIG\.OWN_GUNS = \{ ON: \w+, RPD: \w+, BOLT: \w+, SMG: \w+ \};/; if (!a.test(t)) throw new Error('own=: no such line in the script'); fs.writeFileSync(dest, t.replace(a, 'CONFIG.OWN_GUNS = { ON: ' + (opt.own !== '0') + ', RPD: ' + (opt.own === 'rpd') + ', BOLT: ' + (opt.own === 'bolt') + ', SMG: ' + (opt.own === 'smg') + ' };')); }
{
  let src = fs.readFileSync(dest, 'utf8').replace(/import \{([^}]*)\} from "cs_script\/point_script";/, 'const {$1} = globalThis.__cs;');
  if (zpuMount) src = src.replace(/^const LAYOUT = (.*);$/m, (m, j) => { const l = JSON.parse(j); if (l.mountinfo) l.mountinfo[zpuMount] = 'zpu4:t'; return 'const LAYOUT = ' + JSON.stringify(l) + ';'; });
  if (HUDNEW) src = src.replace(/^const HUDDATA = (.*);$/m, (m, j) => { const h = JSON.parse(j); h.ids = [...new Set([...(h.ids || [...contract.keys()]), ...ADDED_IDS])]; return 'const HUDDATA = ' + JSON.stringify(h) + ';'; });
  fs.writeFileSync(dest, src);
}
globalThis.__cs = { Instance, Entities, Console, GameRules, CSInputs: IN, CSMoveType: { NONE: 0, WALK: 2 }, CSDamageTypes: DT, CSDamageFlags: DF,
                    CSRoundEndReason: { DRAW: 2, CTS_WIN: 8, TERRORISTS_WIN: 9 }, CustomCameraMode: { DISABLED: 0, CONTROLLED: 1, CONTROLLED_POSITION: 2, FOLLOW_POSITION: 3 } };
// (shop review, 22 Dec) trace=<file>: every engine call that changes something (script and test drivers alike), one line each, for comparing two
// builds on the same seed (test/diff_before.mjs). Reads (Get.., Is.., Find.., Trace..) are left out; a perf line's numbers are blanked.
let traceOut = null;
if (opt.trace) {
  traceOut = []; const ids = new Map(), num = (o) => { if (!ids.has(o)) ids.set(o, ids.size); return ids.get(o); };
  const arg = (a) => JSON.stringify(a, (k, v) => (v instanceof Ctl ? 'ctl' + v.slot : v instanceof Pawn ? 'pawn' + v.ctl.slot : v instanceof Ent ? 'ent:' + (v.name || v.cls) : v instanceof Weapon ? 'wpn:' + v.n : typeof v === 'function' ? 'fn' : v));
  const who = (o) => (o instanceof Pawn ? 'pawn' + o.ctl.slot + '#' + num(o) : o instanceof Ent ? (o.name || o.cls) : o instanceof Weapon ? o.n + '#' + num(o) : '');
  const skip = /^(constructor|Get|Is|Find|Trace|Was|Has|On[A-Z]|use$|chk$|pk$|forget$)/;
  const put = (n, k, a) => { let s = arg(a); if (k === 'Log') s = s.replace(/[\d.]+ ?ms[^"]*/g, 'ms').replace(/\d+\.\d+/g, '#'); traceOut.push(time.toFixed(3) + ' ' + n + '.' + k + s); };
  for (const C of [Ent, Hud, Weapon, Cam, Pawn, Ctl]) for (const k of Object.getOwnPropertyNames(C.prototype)) {
    const f = C.prototype[k]; if (typeof f !== 'function' || skip.test(k)) continue;
    C.prototype[k] = function (...a) { put(who(this), k, a); return f.apply(this, a); };
  }
  for (const [n, O] of Object.entries({ Instance, Entities, Console, GameRules })) for (const k of Object.keys(O)) {
    const f = O[k]; if (typeof f !== 'function' || skip.test(k) || k === 'SetThink' || k === '_think') continue;
    O[k] = (...a) => { put(n, k, a); return f(...a); };
  }
  process.on('exit', () => fs.writeFileSync(opt.trace, traceOut.join('\n') + '\n'));
}
let D, CONFIG, loads = 0;
async function loadScript() {
  await import(pathToFileURL(dest).href + '?v=' + (loads++));
  D = globalThis.__mvDebug; CONFIG = D.CONFIG;
  // overhaul 2 ships one helicopter a side (CONFIG.HELI.PER_SIDE 1, RESPAWN 60). The set pieces of the default run and of the older
  // scenarios were written for three a side (two AI helicopters in the air, a slick and a gunship, a spare airframe while one is down), so
  // they keep running the overhaul-1 numbers; scenario=overhaul2 and test/sim_balance.mjs run the shipped one a side (and any run can:
  // cfg.HELI.PER_SIDE=1 cfg.HELI.RESPAWN=60, or MOCK_ONE_A_SIDE=1).
  if (!BAL && SCEN !== 'overhaul2' && !process.env.MOCK_ONE_A_SIDE) { CONFIG.HELI.PER_SIDE = 3; CONFIG.HELI.RESPAWN = 45; }
  if (opt.solid !== '1' && CONFIG.FREESPOT) CONFIG.FREESPOT.UNSTICK = false;      // (the mock's men walk through each other, but for solid=1: test/solid_hook.mjs)
  for (const k of Object.keys(opt)) if (k.startsWith('cfg.')) {      // cfg.HELI.ACCEL=0.45 style overrides (test/sim_balance.mjs)
    const pth = k.slice(4).split('.'); let o = CONFIG; for (let i = 0; i < pth.length - 1; i++) o = o[pth[i]];
    o[pth[pth.length - 1]] = JSON.parse(opt[k]);
  }
  if (BAL) return;
  CONFIG.CONQUEST.TICKETS = +(process.env.MOCK_TICKETS || (SCEN === 'restart' ? 5 : SCEN === 'overhaul1' || SCEN === 'overhaul2' || SCEN === 'spawnsafe' || SCEN === 'fulltickets' ? 400 : 30));        // rounds must end inside the run (overhaul1 ends its own; 40 -> 30 with overhaul 1's longer rounds)
  if (SCEN !== 'pt1') CONFIG.CONQUEST.CAPTURE_SECONDS = 8;      // pt1 runs the real capture time (playtest 1: a lone man at the pole)
  if (SCEN === 'pt1') CONFIG.AI.GUNNERS = 0;                          // its pilots test the pilot guns with the gunner seat empty
  CONFIG.AFK.TIME = 40;
  if (process.env.MOCK_ROUND) CONFIG.CONQUEST.ROUND_SECONDS = +process.env.MOCK_ROUND;
}
await loadScript();
if (BAL && opt.round) CONFIG.CONQUEST.ROUND_SECONDS = +opt.round;

const HUMANS = opt.humans !== undefined ? +opt.humans : -1;
for (let s = 0; s < N; s++) addPlayer(HUMANS >= 0 ? s >= HUMANS : LOWPOP ? false : s % 3 === 2);
hooks.activate();
// (PT9 1b) CS2 freezes each new round for mp_freezetime s (whatever the cvar is when the round starts)
function roundStart() { freezeUntil = time + Math.max(0, cvars.mp_freezetime || 0); if (cvars.mp_freezetime > 0) stats.frozenRounds = (stats.frozenRounds || 0) + 1; hooks.round && hooks.round(); }
roundStart();
function fillBots() {
  if (BAL || (HUMANS >= 0 && !BOTSIM)) return; const men = () => everyone().filter((c) => !c.bot).length, bots = () => everyone().filter((c) => c.bot), want = () => Math.min(40, quotaMode === 'fill' ? Math.max(0, quota - men()) : quota);
  while (bots().length < want()) { let s = 0; while (ctls[s]) s++; addPlayer(true, s); }
  if (BOTSIM) while (bots().length > want()) { const c = bots().pop(); hooks.disc({ playerSlot: c.slot }); c.gone = true; c.pawn.valid = false; ctls[c.slot] = undefined; }
}
const botCfg = (n, m) => { quota = cvars.bot_quota = n; quotaMode = cvars.bot_quota_mode = m; };      // a config or an admin
if (LOWPOP && !BOTSIM) botCfg(Math.max(0, 9 - N), 'normal');      // the server's own number
fillBots();

// ------------------------------------------------------------------ drivers: press keys like players would
const P = (c) => (c ? D.players.get(c.slot) : undefined);
const humans = (team) => everyone().filter((c) => !c.bot && c.team === team);
const jobCache = new Map();
// (S5 balance pass) balance matches: a second pilot driver only while a side has more than one live airframe (CONFIG.HELI.PER_SIDE). With
// one a side he had no airframe to fly and stood at the pad with a pistol all round (diagnosis C10): he walks with the infantry instead.
const jobOf = (c) => {      // jobturn=<s>: every that many seconds the jobs go one man on (test/entries_hook.mjs: how full the HUD layouts get when everybody flies once)
  const hs = humans(c.team), i = opt.jobturn && hs.length ? (hs.indexOf(c) + Math.floor(time / +opt.jobturn)) % hs.length : hs.indexOf(c);
  if (LOWPOP) return ['pilot', 'observer'][i] || 'walker';
  // (22 Dec) a small balance match: the list below made all four humans a side pilot, crew and rider, so no human ever went for a flag
  if (BAL && opt.jobs === 'all' && N >= 20) return ['pilot', 'crew', 'observer', 'crew'][i - (i > 2 && N < 28 ? 9 : 0)] || 'walker';      // (23 Dec) jobs=all: nobody is a bot: a pilot, a gun crewman (two from 28 players), an observer, the rest infantry
  if (BAL && (N < 20 || opt.jobs === 'inf')) return ['pilot', 'observer'][i] || 'walker';      // (23 Dec) jobs=inf: one pilot, one observer, everybody else infantry, at any size
  const j = ['pilot', 'crew', 'crew', 'rider', 'mount', 'observer', 'pilot'][i] || 'walker';
  if (j === 'pilot' && i > 0 && BAL && CONFIG && ((CONFIG.HELI && CONFIG.HELI.PER_SIDE) || 3) <= 1) return 'walker';
  // (PT9 mockfix, 22 Dec) the set pieces were written for three airframes a side and two pilot drivers: one airframe was always left for
  // them (flight envelope, pilot switch, helicopter gun, spawn modes). The PT9 layout has two pads a side, so the second pilot driver
  // walks unless the side really has three or more live airframes; one driver still flies each side's first airframe
  if (j === 'pilot' && i > 0 && !BAL && D && D.helis && D.helis[c.team] && D.helis[c.team].length <= 2) return 'walker';
  return j;
};
const yawTo = (a, b) => Math.atan2(b.y - a.y, b.x - a.x) * 180 / Math.PI;
const d2 = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
const wrap = (x) => ((x + 180) % 360 + 360) % 360 - 180;
// (overhaul 6, S2) the PILOT class is earned. The test's pilot drivers stand for players who earned it: a human asking for the class (!air,
// !pilot, !class pilot) without a seat gets an earned seat for this life first or, where the plugin sells it, the points in the plugin's ledger
// (its s1 shows them to the script, whose own path then buys the seat: lockedAsk -> reqBuy). pilotgift=0: no gift.
// (21 Dec) the PILOT class is taken only dead or at his own helipad (CONFIG.PILOT_SWITCH, 20_players pilotGate): a driver that asks while
// alive in the field walks to his pad first (padHop: put beside the nearest own pad). padhop=0: no walk (the drivers are refused).
const say = (c, text) => { if (c && !c.bot && /^!(air|pilot)\b|^!class pilot\b/i.test(String(text))) { pilotGift(c); padHop(c); } return hooks.chat({ player: c, text, team: c.team }); };
// (PT9 mockfix) the layout's pad count (2 a side on the PT9 layout, 3 before; 30_heli padCount), HELI.COUNT only as the fallback
const heliOwners = (team) => JSON.stringify(D.helis[team].map((h) => [h.tag, h.state, h.owner, ctls[h.owner] ? (ctls[h.owner].bot ? 'bot' : jobOf(ctls[h.owner]) + '/' + (P(ctls[h.owner]) || {}).cls + (ctls[h.owner].stunt ? '/stunt' : '')) : '-', h.yieldTo, h.seats[0].slot]));
const padsOf = (team) => (D.fn.padCount ? D.fn.padCount(team) : CONFIG.HELI.COUNT);
function padHop(c) {
  const pr = P(c); if (!pr || opt.padhop === '0' || !CONFIG.PILOT_SWITCH || !(c.pawn.hp > 0) || !pr.deployed || pr.heli || (pr.team !== 2 && pr.team !== 3)) return;
  if (D.fn.nearOwnPad(pr.team, c.pawn.pos)) return;
  let best = null; for (let n = 1; n <= padsOf(pr.team); n++) { const q = D.fn.padPosOf(pr.team, n); if (q && (!best || d2(q, c.pawn.pos) < d2(best, c.pawn.pos))) best = q; }
  if (!best) return;
  const b = L[pr.team === 2 ? 't' : 'ct'].centre, dx = b[0] - best.x, dy = b[1] - best.y, dl = Math.max(1, Math.hypot(dx, dy));
  putAt(c, { x: best.x + dx / dl * 300, y: best.y + dy / dl * 300, z: best.z }); pr.lastCombat = -99;      // the apron, toward the base
  stats.padHops = (stats.padHops || 0) + 1;
}
// (21 Dec) the fire mission is a killstreak (CONFIG.ARTY.STREAK): the test's observer drivers stand for players who earned it: one token
// whenever they have none (not in balance runs: there they must earn it). streakgift=0: no gift.
function msnGift(c) {
  const pr = P(c), S = CONFIG.ARTY.STREAK;
  if (!pr || !S || !S.ON || BAL || opt.streakgift === '0' || c.stunt || pr.msnTok > 0) return;
  pr.msnTok = 1; stats.streakGifts = (stats.streakGifts || 0) + 1;
}
// a legacy fire-mission piece (the crew-answered mark and the observer's assist): run with the killstreak off, back on when it ends
const streakOffPcs = new Set();
function streakOff(make) {
  return function* () {
    const S = CONFIG.ARTY.STREAK, pc = curPiece; if (S) { S.ON = false; streakOffPcs.add(pc); }
    try { yield* make(); } finally { streakOffPcs.delete(pc); if (S && !streakOffPcs.size) S.ON = true; }
  };
}
function pilotGift(c) {
  const pr = P(c), C = CONFIG.GAME && CONFIG.GAME.CLASSES && CONFIG.GAME.CLASSES.pilot, id = C && C.unlock;     // (PT9 mockfix: an older build, script=..., has no classes)
  if (pr && D.fn.armoryOpen && opt.pilotgift !== '0' && (pr.team === 2 || pr.team === 3) && D.fn.classLocked(pr, 'pilot')) {      // (mv-1.6: points only where a server keeps them)
    const cost = D.fn.costOf('pilot'); stats.pilotGifts = (stats.pilotGifts || 0) + 1;
    if (cost === undefined) pr.seatLives = 1; else if (pr.rq < cost) plugin.setPoints(c.slot, cost);
  }
  if (D.fn.armoryOpen) return;                    // (below: a build before mv-1.6, script=...)
  if (!pr || !id || !CONFIG.UNLOCKS[id] || !CONFIG.REQ.ON || pr.unlocks.has(id) || opt.pilotgift === '0' || (pr.team !== 2 && pr.team !== 3)) return;
  const cost = D.fn.costOf(pr, id); if (pr.rq >= cost) return;
  pr.rq = cost; if (plugin) plugin.setPoints(c.slot, cost, true);
  stats.pilotGifts = (stats.pilotGifts || 0) + 1;
}
function tap(c, key) { c.pawn.keys |= key; }
// (PT9 1c) a click on a HUD button: CS2 delivers it only while that player's layout holds his cursor and the button is on screen
// (its top-level box shown: the buttons are visibility collapse otherwise); returns whether it was delivered
// (perf pass: the cloud copy has no out/addon, so no HUD xml: the ids hud.json lists stand in for it, else no click ever arrived there)
const HUD_JSON_IDS = new Set((() => { try { return JSON.parse(fs.readFileSync(path.join(WORLD, 'hud.json'), 'utf8')).ids || []; } catch (e) { return []; } })());
const BTN_BOX = { mv_brief_bsp: 'mv_brief' };
function click(c, id) {
  const box = BTN_BOX[id] || (/^mv_cls_b\d$/.test(id) ? 'mv_cls' : '');
  const e = capturedBy.has(c.slot) ? world.get(capturedBy.get(c.slot)) : undefined;
  if (!e || !hooks.click || (box && !shows(c.slot, box)) || !(xmlIds || HUD_JSON_IDS).has(id)) { stats.clicksLost = (stats.clicksLost || 0) + 1; return false; }
  stats.clicks = (stats.clicks || 0) + 1;
  hooks.click({ player: c, layout: e, buttonId: id });
  return true;
}
// (24 Dec) HOLD E: the ability, or at a rack the armory. -> seconds to wait for it. arm: opens the armory card (HOLD E), or with it open steps to the next line (E)
const holdTicks = () => Math.round((CONFIG.ABILITY.HOLD + 0.1) * 64);
function holdUse(c) { c.q.push({ k: 0, n: 2 }, { k: IN.USE, n: holdTicks() }, { k: 0, n: 2 }); return CONFIG.ABILITY.HOLD + 0.3; }
const asInf = (c) => { const q = P(c); if (q.cls !== 'rifleman') { q.cls = 'rifleman'; q.kit = 'rifle'; q.kitNext = ''; } };      // INFANTRY: the fire mission is theirs alone
function arm(c) { if (!P(c).armory) return holdUse(c); press(c, IN.USE); return 0.2; }
function press(c, key, ticks) { c.q.push({ k: 0, n: 1 }, { k: key, n: ticks || 2 }, { k: 0, n: 1 }); }      // a clean key edge, whatever the driver does
function putAt(c, pos, dz) { c.pawn.pos = { x: pos.x, y: pos.y, z: (pos.z !== undefined ? pos.z : ground(pos.x, pos.y)) + (dz || 0) }; c.pawn.vel = { x: 0, y: 0, z: 0 }; }
// (PLAN_SPAWN B3) a test kill by a man the piece parked at his base: the victim is brought 300 u from him first, so the long-shot-
// from-base rule (CONFIG.SPAWNSAFE.NO_REWARD, 2,500 u) does not take the points the piece is checking
function closeIn(v, a) { const x = a.pawn.pos.x + 300, y = a.pawn.pos.y; putAt(v, { x, y, z: ground(x, y) }); }
function lookAt(c, pt) { const p = c.pawn, d = Math.max(1, d2(p.pos, pt)); p.eye = { pitch: Math.atan2(p.pos.z + 64 - pt.z, d) * 180 / Math.PI, yaw: yawTo(p.pos, pt), roll: 0 }; }
// ---- overhaul 1: the sim flight model (CONFIG.HELI.MODEL "sim", docs/HELI_SIM.md). A stand-in pilot asks for a world velocity
// { vx, vy, vz, yaw } and presses the keys a player would to fly it: the script's own velHold says which attitude and collective fly that
// request; the keys chase them (W/S and A/D are rate commands with a TAU lag, so the attitude is led by rate x TAU; SPACE / CTRL move a
// collective that stays where it is left). opts.vzLoop: the collective chases the climb rate itself (a hard landing or a dive, which
// velHold would cushion). Returns the key bits; the eye yaw is the pedal heading.
const SIMON = () => !!(D.fn.simOn && D.fn.simOn());
function simKeys(c, h, want, opts) {
  const S = CONFIG.HELI.SIM, o = opts || {}, t = D.fn.velHold(h, want);
  let k = 0;
  if (o.vzLoop) { if (h.vel.z < want.vz - 25) k |= IN.JUMP; else if (h.vel.z > want.vz + 25) k |= IN.DUCK; }
  else { const dc = (o.coll !== undefined ? o.coll : t.coll) - h.coll; if (dc > 0.015) k |= IN.JUMP; else if (dc < -0.015) k |= IN.DUCK; }
  const pt = o.pitch !== undefined ? o.pitch : t.pitch, rt = o.roll !== undefined ? o.roll : t.roll;
  const pp = h.pitch + (h.pRate || 0) * S.TAU, rr = h.roll + (h.rRate || 0) * S.TAU;
  if (pt > pp + 1.5) k |= IN.FORWARD; else if (pt < pp - 1.5) k |= IN.BACK;
  if (rt > rr + 2) k |= IN.RIGHT; else if (rt < rr - 2) k |= IN.LEFT;
  if (Number.isFinite(want.yaw)) c.pawn.eye = { pitch: c.pawn.eye.pitch, yaw: want.yaw, roll: 0 };
  return k;
}
// a body-frame request (forward / right u/s, the heading frame of the helicopter) -> world
function bodyVel(h, vf, vr) { const cy = Math.cos(h.yaw * Math.PI / 180), sy = Math.sin(h.yaw * Math.PI / 180); return { vx: cy * vf + sy * vr, vy: sy * vf - cy * vr }; }
// the arcade drivers' altitude band and goal, as a sim velocity request (climb toward alt, settle when `land`)
function simFly(c, h, wf, wr, agl, alt, yaw, land) {
  const v = bodyVel(h, wf, wr);
  const vz = land ? -160 : Math.max(-250, Math.min(250, (alt - agl) * 1.2));
  return simKeys(c, h, { vx: v.vx, vy: v.vy, vz, yaw });
}
// engine out (a human pilot shot to 0 hp, sim): what a trained pilot does: collective down, nose a little down for speed, flare at
// 350-900 u, cushion with the collective near the ground (test/mock_heli_sim.mjs autorotation). Returns true while it is in charge.
function autoRotKeys(c, h) {
  if (!SIMON() || !h.engineOut || h.landed || h.state !== 'flying') return false;
  const att = (want) => (h.pitch < want - 2 ? IN.FORWARD : h.pitch > want + 2 ? IN.BACK : 0), dv = c.drv;
  if (h.alt > 900 && dv.arPhase !== 'flare') { dv.arPhase = 'down'; c.pawn.keys = (h.coll > 0.03 ? IN.DUCK : 0) | att(10); }
  else if (h.alt > 350 && h.speed > 150) { dv.arPhase = 'flare'; c.pawn.keys = (h.coll > 0.03 ? IN.DUCK : 0) | att(-25); }
  else { dv.arPhase = 'cushion'; c.pawn.keys = (h.alt < 380 ? IN.JUMP : 0) | att(-5); }
  stats.autoRot = (stats.autoRot || 0) + 1;
  return true;
}
function drivePilot(c, pr, step) {
  const p = c.pawn, dv = c.drv, h = pr.heli;
  if (!h) {      // walk to the own helicopter and climb in
    const own = D.helis[c.team].find((x) => x.owner === c.slot) || D.helis[c.team].find((x) => x.owner < 0 && x.state === 'parked');      // (overhaul 4: a PILOT boards any free airframe)
    if (own && own.state === 'parked' && own.seats[0].slot < 0 && step % 64 === 0) { putAt(c, { x: own.pos.x + 150, y: own.pos.y + 40, z: own.pos.z }); tap(c, IN.USE); }
    return;
  }
  if (pr.seat !== 0) return;
  stats.flyTicks = (stats.flyTicks || 0) + 1;
  if (autoRotKeys(c, h)) return;
  if (h.landed) {
    if (dv.landedAt === undefined) { dv.landedAt = time; dv.sortie = (dv.sortie || 0) + 1; }
    if (time - dv.landedAt > (d2(h.pos, h.pad.pos) < 200 ? 14 : 6)) { p.keys |= IN.JUMP; dv.tookOff = time; }
    else if (SIMON()) p.keys |= IN.DUCK;                 // sim: the collective goes down and stays down on the ground
    p.eye = { pitch: 0, yaw: h.yaw, roll: 0 };
    if (dv.sortie % 4 === 3 && time - dv.landedAt > 3 && time - dv.landedAt < 3.05) tap(c, IN.USE);      // gets out for a moment, climbs back in
    return;
  }
  dv.landedAt = undefined;
  const flight = time - (dv.tookOff || time), enemyFlag = D.flags[(c.slot + (dv.sortie || 0)) % D.flags.length];
  const drop = dv.sortie % 3 === 2;      // every third sortie puts down at a flag instead of the pad
  const home = flight > 28 ? (drop && flight < 60 ? { x: enemyFlag.pos.x + 300, y: enemyFlag.pos.y - 300, z: enemyFlag.pos.z } : h.pad.pos) : null;
  const goal = home || enemyFlag.pos, d = d2(h.pos, goal), agl = h.pos.z - groundAhead(h, !!home && d < 900, goal);
  const wantYaw = d > 200 ? yawTo(h.pos, goal) : h.yaw;
  p.eye = { pitch: home ? 0 : 14, yaw: wantYaw, roll: 0 };
  const cy = Math.cos(h.yaw * Math.PI / 180), sy = Math.sin(h.yaw * Math.PI / 180);
  const vf = h.vel.x * cy + h.vel.y * sy, vr = h.vel.x * sy - h.vel.y * cy;
  const dxl = (goal.x - h.pos.x) * cy + (goal.y - h.pos.y) * sy, dyl = (goal.x - h.pos.x) * sy - (goal.y - h.pos.y) * cy;
  const wf = Math.max(-300, Math.min(700, dxl * 0.5)), wr = Math.max(-300, Math.min(300, dyl * 0.5));
  if (SIMON()) { const pe = p.eye.pitch; p.keys |= simFly(c, h, wf, wr, agl, home && d < 600 ? 220 : 520, wantYaw, home && d < 120 && Math.hypot(vf, vr) < 110); p.eye.pitch = pe; }
  else {
  if (wf > vf + 30) p.keys |= IN.FORWARD; else if (wf < vf - 30) p.keys |= IN.BACK;
  if (wr > vr + 30) p.keys |= IN.RIGHT; else if (wr < vr - 30) p.keys |= IN.LEFT;
  if (home && d < 120 && Math.hypot(vf, vr) < 110) p.keys |= IN.DUCK;
  else { const want = home && d < 600 ? 220 : 520; if (agl < want - 40) p.keys |= IN.JUMP; else if (agl > want + 120) p.keys |= IN.DUCK; }
  }
  if (!home && d < 2600 && d > 500 && Math.abs(wrap(wantYaw - h.yaw)) < 6) p.keys |= IN.ATTACK;
  if (process.env.DEBUGFLY && +process.env.DEBUGFLY === c.slot && step % 64 === 0) console.log('t', time.toFixed(1), 'pos', h.pos.x.toFixed(0), h.pos.y.toFixed(0), h.pos.z.toFixed(0), 'agl', agl.toFixed(0), 'v', vf.toFixed(0), vr.toFixed(0), h.vel.z.toFixed(0), 'd', d.toFixed(0), 'hp', h.hp.toFixed(0), 'rk', h.rockets, home ? 'home' : 'out', h.warn);
}
function driveRider(c, pr, step) {
  const p = c.pawn, dv = c.drv, h = pr.heli;
  if (!h) {
    if (step % 96 !== 0 || time - (dv.leftAt || -99) < 8) return;
    const ride = D.helis[c.team].find((x) => x.state === 'parked' && x.ent && x.seats[0].slot >= 0 && x.seats.some((s, i) => i > 0 && s.slot < 0));
    if (ride) { putAt(c, { x: ride.pos.x - 60, y: ride.pos.y + 170, z: ride.pos.z }); tap(c, IN.USE); dv.boardAt = time; }
    return;
  }
  const s = h.seats[pr.seat];
  if (s.kind === 'gunner') { p.eye = { pitch: 18 + 10 * Math.sin(time), yaw: h.yaw + h.M.GUN.yaw + 40 * Math.sin(time * 0.6), roll: 0 }; p.keys |= IN.ATTACK; if (step % 1500 === 700) tap(c, IN.RELOAD); }
  else p.eye = { pitch: 5, yaw: h.yaw + 30 * Math.sin(time * 0.3), roll: 0 };      // a rider looks about (and so is not AFK)
  if (time - (dv.boardAt || time) > 22 && !h.landed && h.alt < 430 && h.speed < 280) { tap(c, IN.USE); dv.leftAt = time; dv.roped = true; }
  else if (time - (dv.boardAt || time) > 45) { tap(c, IN.USE); dv.leftAt = time; }
  if (step % 640 === 320) say(c, '!swap');
}
function driveMount(c, pr, step) {
  const p = c.pawn, dv = c.drv;
  if (pr.mount < 0) {
    if (step % 128 !== 0 || time - (dv.leftAt || -99) < 6) return;
    const list = D.mounts.filter((m) => (m.team === c.team || m.team === 0) && (m.user < 0 || (ctls[m.user] && ctls[m.user].bot)));
    if (!list.length) return;
    const m = list[Math.floor(time / 30) % list.length];
    putAt(c, m.seat.pos); tap(c, IN.USE); dv.onAt = time;
    return;
  }
  const m = D.mounts[pr.mount];
  if (dv.onAt === undefined) dv.onAt = time;
  p.eye = { pitch: -8 + 14 * Math.sin(time * 0.8), yaw: m.yaw0 + 45 * Math.sin(time * 0.5), roll: 0 };
  p.keys |= IN.ATTACK;
  if (time - dv.onAt > 16) { tap(c, IN.USE); dv.leftAt = time; }
}
// (overhaul 4) a soldier of the 'crew' job works his side's guns as any infantryman may: the first of them on a side sits at gun 1's
// sight (WASD, R, MOUSE1, MOUSE2), the second carries rounds to gun 1 by hand (rack E, breech E) every other half minute and otherwise
// sits at gun 2's sight. Nobody is given a role: the gun is the station.
function crewPost(c) {
  const list = humans(c.team).filter((x) => jobOf(x) === 'crew'), i = Math.max(0, list.indexOf(c)), guns = D.guns[c.team];
  return { g: guns[i % guns.length] };
}
function driveCrew(c, pr, step) {
  const p = c.pawn, dv = c.drv, post = crewPost(c), edge = step % 32 === 0, T = c.team === 2;
  const g = pr.board ? D.guns[c.team][pr.crew] : post.g; if (!g) return;
  if (time < g.disabledUntil) { if (pr.board) return; putAt(c, g.pos); p.keys |= IN.USE; return; }
  if (!pr.board) { if (g.seat) putAt(c, g.seat.pos); if (edge && (g.aimer < 0 || !ctls[g.aimer] || ctls[g.aimer].bot)) tap(c, IN.USE); return; }
  const ph = Math.floor(time * 2) % 20;
  if (ph < 8) p.keys |= (Math.floor(time) % 2 ? IN.FORWARD : IN.LEFT) | (ph % 3 === 0 ? IN.WALK : 0);
  else if (ph === 8) { if (edge) tap(c, IN.RELOAD); }
  else if (ph === 9 || ph === 10) { if (edge) tap(c, IN.ATTACK); }
  else if (ph === 19 && edge && Math.floor(time / 10) % 4 === 0) tap(c, IN.USE);
}
function fireZeus(c, aim, lead) {      // the AT kit's trigger, aimed at a point (led by the target's velocity when given)
  const p = c.pawn, w = p.FindWeapon('weapon_taser'); if (!w) return false;
  let pt = aim;
  const A = Object.assign({}, CONFIG.AT, (CONFIG.AT_TEAM || {})[c.team] || {}), lv = lead || { x: 0, y: 0, z: 0 };
  { const t = Math.hypot(aim.x - p.pos.x, aim.y - p.pos.y, aim.z - p.pos.z - 64) / A.SPEED; pt = { x: aim.x + lv.x * t, y: aim.y + lv.y * t, z: aim.z + lv.z * t + 0.5 * A.GRAVITY * t * t }; }
  lookAt(c, pt); p.eye.pitch = -Math.atan2(pt.z - p.pos.z - 64, Math.max(1, d2(p.pos, pt))) * 180 / Math.PI;
  p.active = w; hooks.gunfire({ weapon: w }); stats.gunfire++;
  return true;
}
function driveObserver(c, pr, step) {
  const p = c.pawn, dv = c.drv;
  if (dv.at === undefined) { dv.at = time; say(c, '!at'); }
  const enemyBase = L[c.team === 2 ? 'ct' : 't'].centre, tgt = D.flags[Math.floor(time / 30) % D.flags.length].pos;
  const ph = time % 12;
  if (ph < 4) { const d = Math.max(450, d2(p.pos, tgt)); p.eye = { pitch: Math.atan2(p.pos.z + 64 - tgt.z, d) * 180 / Math.PI, yaw: yawTo(p.pos, tgt), roll: 0 }; if (ph > 1) p.keys |= IN.USE; }
  else if (ph > 6 && ph < 6.05 && hooks.gunfire) {      // the Zeus trigger: at a flying enemy helicopter in reach if there is one
    const eh = D.helis[c.team === 2 ? 3 : 2].find((h) => h.state === 'flying' && (!BAL || Math.hypot(h.pos.x - p.pos.x, h.pos.y - p.pos.y, h.pos.z - p.pos.z) < 2600));
    if (eh) fireZeus(c, { x: eh.pos.x, y: eh.pos.y, z: eh.pos.z + 80 }, BAL ? eh.vel : null);
    else if (!BAL) fireZeus(c, { x: enemyBase[0], y: enemyBase[1], z: 300 });
  }
  if (step % 1280 === 640) say(c, '!pos');
}
function walk(c, pr, step) {      // what CS2's own bot brain / a walking human does: go to a flag that is not ours
  const p = c.pawn;
  if (p.mt !== 2 || p.pos.z < LOBBY_Z + 400) return;
  const dv = c.drv;
  if (c.bot && c.slot % 7 === 3 && !BAL) return;                   // an idle bot: the leash must move it
  if (dv.hold && time < dv.hold) return;
  if (!dv.goal || step % 256 === (c.slot * 5) % 256) {
    const list = D.flags.filter((f) => f.owner !== c.team);
    let f;
    if (BAL) {      // nearest flag that is not ours most of the time; sometimes one of ours that is being taken, or any
      const hot = D.flags.filter((x) => x.owner === c.team && x.capTeam && x.capTeam !== c.team && x.prog > 0);
      const pool = hot.length && Math.random() < 0.5 ? hot : list.length ? list : D.flags;
      const sorted = pool.slice().sort((a, b) => d2(p.pos, a.pos) - d2(p.pos, b.pos));
      f = sorted[Math.min(sorted.length - 1, Math.random() < 0.65 ? 0 : Math.random() < 0.7 ? 1 : 2)];
    } else f = (list.length ? list : D.flags).slice().sort((a, b) => d2(p.pos, a.pos) - d2(p.pos, b.pos))[(c.slot >> 1) % 2 ? 0 : Math.min(1, (list.length || D.flags.length) - 1)];
    dv.goal = { x: f.pos.x + ((c.slot * 37) % 300) - 150, y: f.pos.y + ((c.slot * 53) % 300) - 150 };
  }
  if (BAL && time - (dv.fight || -9) < 1.5) return;                // stands and fights
  // (24 Dec, wounds=1) hurt and out of a fight: to a health box of his side within 500 u, if there is one, until he is well
  if (WOUNDS && BAL && p.hp < 70 && D.crates) { const b = D.crates.find((x) => x.kind === 'health' && x.team === c.team && !x.seen.has(c.slot) && d2(x.pos, p.pos) < 500); if (b) { const q = d2(p.pos, b.pos); if (q > 60) { const k = Math.min(1, 250 / 64 / q); p.pos.x += (b.pos.x - p.pos.x) * k; p.pos.y += (b.pos.y - p.pos.y) * k; p.pos.z = ground(p.pos.x, p.pos.y); return; } } }
  const d = d2(p.pos, dv.goal);
  if (d > 30) { const k = Math.min(1, 250 / 64 / d); p.pos.x += (dv.goal.x - p.pos.x) * k; p.pos.y += (dv.goal.y - p.pos.y) * k; if (p.pos.z <= ground(p.pos.x, p.pos.y) + 30 || !(pr.ropeUntil || pr.chute)) p.pos.z = ground(p.pos.x, p.pos.y); }
  if (!c.bot && !BAL && step % 448 === (c.slot * 11) % 448) {      // a kit change at the nearest station now and then
    const k = [...world.values()].filter((e) => e.name.startsWith('mv_kit_')).sort((a, b) => d2(p.pos, a.pos) - d2(p.pos, b.pos))[0];
    if (k && d2(p.pos, k.pos) < 500) { putAt(c, k.pos); tap(c, IN.USE); stats.kit++; }
  }
}
// ---- balance mode drivers (mixed matches): the test's own stand-in players. They use the same keys a player has.
// Where a human deploys (review 3): with probability FWD (opt fwd=, default 0: always the base) at the held flag nearest the front (the flag not ours
// nearest any of ours), as the deploy prompt offers, otherwise at the base. Until review 3 every test human deployed at the base, which
// favoured CT (D is 670 u nearer the CT base than A is to the T one) and was only offset by the old bot deploy rule's T bias.
const FWD = opt.fwd !== undefined ? +opt.fwd : 0;
function pickDeploy(c, pr) {
  const held = D.flags.filter((f) => D.fn.flagOpen(f, c.team)), other = D.flags.filter((f) => f.owner !== c.team);
  let sel = 'base';
  if (held.length && other.length && Math.random() < FWD) {
    let bd = 1e9;
    for (const f of held) for (const g of other) { const d = d2(f.pos, g.pos); if (d < bd) { bd = d; sel = f.id; } }
  }
  if (pr.spawnSel !== sel) say(c, '!spawn ' + sel);
}
const foes = (team) => everyone().filter((c) => c.team !== team && !c.spec && c.pawn.hp > 0 && P(c) && P(c).deployed && !P(c).heli && c.pawn.pos.z > LOBBY_Z + 400);
function hotSpot(team, from, maxD) {      // where the enemy infantry is thickest (a flag's surroundings), nearest first on ties
  let best = null, bn = 0;
  const fs = foes(team);
  for (const f of D.flags) { const n = fs.filter((c) => d2(c.pawn.pos, f.pos) < 700).length - (from ? d2(from, f.pos) / 8000 : 0); if (n > bn && (!maxD || !from || d2(from, f.pos) < maxD)) { bn = n; best = f; } }
  if (!best) return null;
  const near = fs.filter((c) => d2(c.pawn.pos, best.pos) < 700);
  return { x: near.reduce((a, c) => a + c.pawn.pos.x, 0) / near.length, y: near.reduce((a, c) => a + c.pawn.pos.y, 0) / near.length, z: best.pos.z, n: near.length, flag: best };
}
const gaussM = () => { let u = 0; while (u === 0) u = Math.random(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * Math.random()); };
function gunAim(c, origin, centreYaw, cone, range, errK) {      // a human gunner: nearest enemy in the arc, a degree or so of error, bursts
  const p = c.pawn; let best = null, bd = range;
  for (const v of foes(c.team)) { const d = Math.hypot(v.pawn.pos.x - origin.x, v.pawn.pos.y - origin.y, v.pawn.pos.z + 40 - origin.z); if (d < bd && Math.abs(wrap(yawTo(origin, v.pawn.pos) - centreYaw)) < cone) { bd = d; best = v; } }
  if (!best) { for (const h of D.helis[other(c.team)]) { if (h.state !== 'flying') continue; const d = Math.hypot(h.pos.x - origin.x, h.pos.y - origin.y, h.pos.z - origin.z); if (d < bd && Math.abs(wrap(yawTo(origin, h.pos) - centreYaw)) < cone) { bd = d; best = { pawn: { pos: { x: h.pos.x, y: h.pos.y, z: h.pos.z + 40 } } }; } } }
  if (!best) return false;
  const t = best.pawn.pos, dv = c.drv;
  const k = errK || 1;
  if (!dv.err || time > dv.errAt) { dv.err = [gaussM() * 1.1 * k, gaussM() * 0.8 * k]; dv.errAt = time + 0.4; }
  p.eye = { pitch: Math.atan2(origin.z - (t.z + 40), Math.max(1, d2(origin, t))) * 180 / Math.PI + dv.err[1], yaw: yawTo(origin, t) + dv.err[0], roll: 0 };
  if (time % 2.2 < 1.5) p.keys |= IN.ATTACK;
  return true;
}
// (overhaul 6 outcrop balance, 21 Dec) a pilot flies round tall rocks that stand above him on his line rather than into them: the
// CT-hill outcrops (two twin pillars, r 190-240 u, 620-700 u tall, 560 u apart: less than a rotor disc, 606 / 836 u) and the karst
// towers, which he sees from far off. The balance driver flew straight at them and only climbed (look-ahead): a damaged AH-64 on its
// way home (LIMITED POWER: it climbs ~150 u/s) met a rock's side with its rotor (ROTOR STRIKE, 12 hp each 0.5 s, bounced back and
// flown in again until it fell). Mixed sets: crash damage 57,700 over the 4 seed sets (round 2, no outcrops: ~2,300), CT airframes
// lost 2x T. Rocks whose clearance rings (radius + rotor + 200 u) touch count as one group, and he passes the group on its nearer
// side by radius + rotor + 300 u (+ 120 / 200 left 36 crash hp a match: his turns carry him wide). Nothing changes when he is above a rock's top, near his goal (landing, letting down), or the goal is
// beside the rock.
const ROCKS = [...(L.karst || []), ...(L.outcrops || [])];
function roundRock(h, goal) {
  const gx = goal.x - h.pos.x, gy = goal.y - h.pos.y, gd = Math.hypot(gx, gy);
  if (gd < 1) return null;
  const ux = gx / gd, uy = gy / gd, RR = (h.M && h.M.ROTOR_R) || 300, CL = RR + 200;
  const up = ROCKS.filter((k) => h.pos.z <= k.top + 60 && Math.hypot(goal.x - k.x, goal.y - k.y) > k.r + RR + 200 && Math.hypot(h.pos.x - k.x, h.pos.y - k.y) > k.r + 60);
  const geo = (k) => { const rx = k.x - h.pos.x, ry = k.y - h.pos.y; return { k, t: rx * ux + ry * uy, off: ux * ry - uy * rx }; };
  let first = null;
  for (const k of up) { const g = geo(k); if (g.t > 0 && g.t < gd + k.r && Math.abs(g.off) < k.r + CL && (!first || g.t < first.t)) first = g; }
  if (!first) return null;
  const grp = [first.k];
  for (let i = 0; i < grp.length; i++) for (const k of up) if (!grp.includes(k) && Math.hypot(k.x - grp[i].x, k.y - grp[i].y) < k.r + grp[i].r + 2 * CL) grp.push(k);
  // per side the lateral offset that clears every rock of the group, and the rock that sets it
  let best = null;
  for (const sd of [1, -1]) {      // +1: pass on the left of the line
    let need = -Infinity, at = null;
    for (const k of grp) { const g = geo(k), n = sd * g.off + k.r + RR + 300; if (n > need) { need = n; at = g; } }
    if (!best || need < best.need) best = { sd, need, at };
  }
  if (best.need > 2500) return null;       // a wall: he climbs instead (groundAhead)
  const t = Math.max(0, best.at.t), o = best.sd * best.need;
  return { x: h.pos.x + ux * t - uy * o, y: h.pos.y + uy * t + ux * o, z: goal.z };
}
function flyTo(c, h, goal0, alt, vmax, land) {
  const d = d2(h.pos, goal0), wp = !land && d >= 900 ? roundRock(h, goal0) : null, goal = wp || goal0;
  c.drv.wp = wp;
  const p = c.pawn, agl = h.pos.z - groundAhead(h, !!land || d < 900, goal);
  const cy = Math.cos(h.yaw * Math.PI / 180), sy = Math.sin(h.yaw * Math.PI / 180);
  const vf = h.vel.x * cy + h.vel.y * sy, vr = h.vel.x * sy - h.vel.y * cy;
  const dxl = (goal.x - h.pos.x) * cy + (goal.y - h.pos.y) * sy, dyl = (goal.x - h.pos.x) * sy - (goal.y - h.pos.y) * cy;
  const wf = Math.max(-300, Math.min(vmax, dxl * 0.5)), wr = Math.max(-300, Math.min(300, dyl * 0.5));
  // (sim: the eye yaw the caller sets afterwards is the pedal heading; the request flies the same goal and height band)
  if (SIMON()) { const e = p.eye; p.keys |= simFly(c, h, wf, wr, agl, alt, d > 200 ? yawTo(h.pos, goal) : h.yaw, !!land); p.eye = e; return d; }
  if (wf > vf + 30) p.keys |= IN.FORWARD; else if (wf < vf - 30) p.keys |= IN.BACK;
  if (wr > vr + 30) p.keys |= IN.RIGHT; else if (wr < vr - 30) p.keys |= IN.LEFT;
  if (agl < alt - 40) p.keys |= IN.JUMP; else if (agl > alt + 120) p.keys |= IN.DUCK;
  return d;
}
function drivePilotBal(c, pr, step) {
  const p = c.pawn, dv = c.drv, h = pr.heli;
  if (!h) { const own = D.helis[c.team].find((x) => x.owner === c.slot) || D.helis[c.team].find((x) => x.owner < 0 && x.state === 'parked');      /* (overhaul 4: a PILOT boards any free airframe) */ if (own && own.state === 'parked' && own.seats[0].slot < 0 && step % 64 === 0) { putAt(c, { x: own.pos.x + 150, y: own.pos.y + 40, z: own.pos.z }); tap(c, IN.USE); } return; }
  if (pr.seat !== 0) return;
  if (autoRotKeys(c, h)) return;
  const armed = h.M.ROCKETS > 0, onPad = d2(h.pos, h.pad.pos) < 200;
  if (h.landed) {
    p.eye = { pitch: 0, yaw: h.yaw, roll: 0 };
    if (dv.landedAt === undefined) dv.landedAt = time;
    // (overhaul 4 fix pass, review 4: a loaded barrage is armed too: re-arm is held while BRG > 0, so waiting for full rockets kept him on the pad)
    const ready = onPad ? h.hp >= h.maxHp && (h.rockets >= Math.ceil(h.M.ROCKETS * (CONFIG.AI.REARM_GO || 1)) || h.brg > 0) && time - dv.landedAt > 6 : time - dv.landedAt > 4;
    if (ready) { p.keys |= IN.JUMP; dv.tookOff = time; dv.rtb = false; dv.phase = 'in'; }
    else if (SIMON()) p.keys |= IN.DUCK;
    return;
  }
  dv.landedAt = undefined;
  // (overhaul 4 fix pass: 4 rockets a sortie: home when they and any barrage are spent and the gun has worked a while, not at < 2 rockets)
  // (S5 balance pass) home when hurt by the share of the airframe's health (45 %), as a player reads his damage, not at an absolute 45: that
  // sent the 100 hp AH-64 home at 45 % but kept the 160 hp Mi-8TV out down to 28 %. A door-gun gunship with its gunner aboard stays out
  // on the door gun after its rockets (below).
  // (S5 round 2) the same for the AH-64 with its gunner aboard: the chin gun (cone 110 deg) keeps working after the rockets, so it stays
  // out too, circling the fight at a stand-off 1400 u with the fight off the nose (below). It went home 40 s after its last rocket while
  // the Mi-8TV stayed out on its door gun: a gunship's crew does not fly home with a gun and a belt left (sims: 84 s against 176 s a
  // round on station with the rockets spent, CT against T)
  const crewGun = armed && h.M.GUN && h.seats.some((s) => s.kind === 'gunner' && s.slot >= 0);
  const door = crewGun && Math.abs(wrap(h.M.GUN.yaw || 0)) > 45;
  if (!dv.rtb && (h.hp < 0.45 * h.maxHp || (armed && !crewGun && h.rockets < 1 && !(h.brg > 0) && time - (dv.tookOff || time) > 40) || time - (dv.tookOff || time) > 110)) dv.rtb = true;
  if (dv.rtb) {
    const near = d2(h.pos, h.pad.pos) < 120 && h.speed < 110;
    if (SIMON() && near) p.keys &= ~(IN.JUMP | IN.DUCK | IN.FORWARD | IN.BACK | IN.LEFT | IN.RIGHT);
    const d = flyTo(c, h, h.pad.pos, d2(h.pos, h.pad.pos) < 600 ? 200 : 480, 700, near);
    p.eye = { pitch: 0, yaw: dv.wp ? yawTo(h.pos, dv.wp) : d > 200 ? yawTo(h.pos, h.pad.pos) : h.pad.yaw, roll: 0 };
    if (d < 120 && h.speed < 110 && !SIMON()) { p.keys &= ~IN.JUMP; p.keys |= IN.DUCK; }
    return;
  }
  if (!dv.tgt || step % 128 === 0) dv.tgt = hotSpot(c.team, h.pos) || { ...D.flags[(c.slot + Math.floor(time / 40)) % 5].pos, n: 0 };
  const t = dv.tgt, d = d2(h.pos, t);
  // (S5 balance pass, diagnosis H3 / C3 / C6) two things no human pilot does: hold every rocket run to 650 u over the rifle crowd (the
  // run now fires from 2200 to 1300 u and breaks off at 1200 u, a stand-off pass), and fly a door-gun gunship (the Mi-8TV, its PK on the
  // left door) nose-on only, so its gunner never had the fight in his arc. Once its rockets are spent it circles the fight with the door
  // toward it, as the transport does.
  if (door && h.rockets < 1 && !(h.brg > 0)) {
    const a = Math.atan2(h.pos.y - t.y, h.pos.x - t.x) - 0.5, goal = { x: t.x + Math.cos(a) * 800, y: t.y + Math.sin(a) * 800 };
    flyTo(c, h, goal, 330, d > 1800 ? 800 : 320);
    p.eye = { pitch: 0, yaw: d > 1800 ? yawTo(h.pos, dv.wp || goal) : yawTo(h.pos, t) - 90, roll: 0 };
  } else if (crewGun && h.rockets < 1 && !(h.brg > 0)) {      // chin gun: circle 1400 u out, the fight 50 deg off the nose (inside the gun's arc)
    const a = Math.atan2(h.pos.y - t.y, h.pos.x - t.x) - 0.4, goal = { x: t.x + Math.cos(a) * 1400, y: t.y + Math.sin(a) * 1400 };
    flyTo(c, h, goal, 430, d > 2400 ? 800 : 320);
    p.eye = { pitch: 0, yaw: d > 2400 ? yawTo(h.pos, dv.wp || goal) : yawTo(h.pos, t) - 50, roll: 0 };
  } else if (armed) {      // run in nose-on, fire from 2200 to 1300, break off at 1200, come round again
    if (dv.phase === 'out') { if (d2(h.pos, dv.out) < 500 || time > dv.outUntil) dv.phase = 'in'; flyTo(c, h, dv.out, 480, 800); p.eye = { pitch: 0, yaw: yawTo(h.pos, dv.wp || dv.out), roll: 0 }; return; }
    flyTo(c, h, t, 430, d < 1500 ? 380 : 800);
    const yaw = yawTo(h.pos, t);
    p.eye = { pitch: Math.atan2(h.pos.z + CONFIG.HELI.CAM.UP - t.z, Math.max(1, d)) * 180 / Math.PI + gaussM() * 0.6, yaw: yaw + gaussM() * 0.6, roll: 0 };
    if (t.n > 0 && d < 2200 && d > 1300 && Math.abs(wrap(yaw - h.yaw)) < 5) p.keys |= IN.ATTACK;
    // (S5 round 2) his own gun on MOUSE2 as well, in bursts, while the nose is on the target: the Mi-8TV's A-12.7 nose gun, or the
    // AH-64's chin gun while its gunner seat is empty. The driver never pressed MOUSE2, so a human pilot's gun was never fired
    const PG = h.M.PILOT_GUN, pgOk = PG && (PG !== 'chin' || h.seats.some((s) => s.kind === 'gunner' && s.slot < 0));
    if (pgOk && t.n > 0 && d < 2200 && d > 700 && Math.abs(wrap(yaw - h.yaw)) < 6 && time % 2.2 < 1.5) p.keys |= IN.ATTACK2;
    // (S5: the break turn by slot >> 1, not the slot's parity = his team: the map is point-symmetric, so mirrored turns were not the same manoeuvre)
    if (d < 1200) { const a = (h.yaw + ((c.slot >> 1) % 2 ? 150 : -150)) * Math.PI / 180; dv.out = { x: t.x + Math.cos(a) * 2600, y: t.y + Math.sin(a) * 2600 }; dv.phase = 'out'; dv.outUntil = time + 12; }
  } else {          // a transport: circles the fight with the door (left side) toward it
    const a = Math.atan2(h.pos.y - t.y, h.pos.x - t.x) - 0.5, goal = { x: t.x + Math.cos(a) * 800, y: t.y + Math.sin(a) * 800 };
    flyTo(c, h, goal, 330, d > 1800 ? 800 : 320);
    p.eye = { pitch: 0, yaw: d > 1800 ? yawTo(h.pos, dv.wp || goal) : yawTo(h.pos, t) - 90, roll: 0 };
  }
}
// (S5 round 2) a helicopter gunner's aim error, as a multiple of the steady gunner's (gunAim: 1.1 / 0.8 deg, the emplaced guns). A
// gun in a moving, banking airframe 800-2000 u out does not hold a steady mount's group. With the sight line fixed (below) and the
// steady error, a human door or chin gunner killed about 80 men a round (fix_r2 cdiag2), against 11-12 for the script's AI gunner in
// the bots set; at x2.5 35, at x7 7-8, at x5 13-15 (both sides alike): x5 puts the human gunner at the AI gunner's order.
// heliaim=<k> overrides it (sim_balance passes it through).
const HELI_AIM_ERR = opt.heliaim !== undefined ? +opt.heliaim : 5;
function driveRiderBal(c, pr, step) {
  const h = pr.heli, dv = c.drv;
  if (!h) {
    if (step % 96 !== 0) return;
    const ride = D.helis[c.team].find((x) => x.state === 'parked' && x.ent && x.seats[0].slot >= 0 && x.seats.some((s, i) => i > 0 && s.kind === 'gunner' && s.slot < 0) && d2(x.pos, x.pad.pos) < 300);
    if (ride && d2(c.pawn.pos, ride.pos) < 2500) { putAt(c, { x: ride.pos.x - 60, y: ride.pos.y + 170, z: ride.pos.z }); tap(c, IN.USE); } else walk(c, pr, step);
    return;
  }
  const s = h.seats[pr.seat], G = h.M.GUN;
  // (S5 round 2) he aims from his sight, the gun's eye point (GUN.EYE / cam), as a player looks through it: the script fires down the
  // look line from that point. The driver aimed from the hull centre + 60, so his look line ran parallel to the true one and off by the
  // eye's offset across it: nothing for the AH-64's chin gun (eye 114 u ahead, the target ahead too) but about 120 u wide of every
  // target for the Mi-8's left-door PK (eye 119 u ahead, the target to the left): 2.6 door-gun kills a round against the AH-64's 12
  const E = G.EYE || G.cam, B = h.B, o = { x: h.pos.x, y: h.pos.y, z: h.pos.z + (h.groundOff || 0) };
  const eye = E && B ? { x: o.x + B.f.x * E[0] + B.l.x * E[1] + B.u.x * E[2], y: o.y + B.f.y * E[0] + B.l.y * E[1] + B.u.y * E[2], z: o.z + B.f.z * E[0] + B.l.z * E[1] + B.u.z * E[2] } : { x: h.pos.x, y: h.pos.y, z: h.pos.z + 60 };
  if (s.kind === 'gunner') { if (!gunAim(c, eye, h.yaw + G.yaw, G.cone - 5, 3600, HELI_AIM_ERR)) c.pawn.eye = { pitch: 10, yaw: h.yaw + G.yaw + 20 * Math.sin(time), roll: 0 }; }
  else if (h.landed && d2(h.pos, h.pad.pos) > 400) tap(c, IN.USE);
}
function driveMountBal(c, pr, step) {
  const dv = c.drv;
  if (pr.mount < 0) {
    if (step % 128 !== 0) return;
    const fs = foes(c.team), score = (m) => fs.filter((v) => d2(v.pawn.pos, m.pos) < 2600 && Math.abs(wrap(yawTo(m.pos, v.pawn.pos) - m.yaw0)) < m.cone).length;
    const list = D.mounts.filter((m) => (m.team === c.team || m.team === 0) && m.user < 0).map((m) => [score(m), m]).sort((a, b) => b[0] - a[0]);
    if (list.length && list[0][0] > 0 && d2(c.pawn.pos, list[0][1].pos) < 3000) { putAt(c, list[0][1].seat.pos); tap(c, IN.USE); dv.onAt = time; dv.idle = time; } else walk(c, pr, step);
    return;
  }
  const m = D.mounts[pr.mount];
  if (gunAim(c, m.pos, m.yaw0, m.cone - 2, 3600)) dv.idle = time; else c.pawn.eye = { pitch: 0, yaw: m.yaw0 + 10 * Math.sin(time), roll: 0 };
  if (time - (dv.idle || time) > 15) tap(c, IN.USE);
}
function driveCrewBal(c, pr, step) {      // (overhaul 4) at the sight: the oldest mission not shot at, else where the enemy is thickest; MOUSE1
  const p = c.pawn, dv = c.drv, post = crewPost(c), edge = step % 16 === 0;
  const g = pr.board ? D.guns[c.team][pr.crew] : post.g; if (!g) return;
  if (time < g.disabledUntil) { if (pr.board) return; putAt(c, g.pos); p.keys |= IN.USE; return; }
  if (!pr.board) { if (g.seat && d2(p.pos, g.seat.pos) > 40) { putAt(c, g.seat.pos); return; } if (edge) tap(c, IN.USE); return; }
  p.eye = { pitch: 10, yaw: time * 7 % 360, roll: 0 };
  // (S5 balance pass) he fires every 9 s, or as soon as the gun is full (CONFIG.ARTY.MAX_LOAD: the CT howitzer holds one shell, loaded
  // in 5 s): the fixed 9 s left the howitzer standing loaded for 4 s of every 9 while the T launcher's 4-rocket rail was never full by
  // then, so the CT crew driver fired about half the shells his gun could (a player shoots the round he has)
  const full = g.loaded.length >= ((CONFIG.ARTY.MAX_LOAD || {})[c.team] || 1);
  if ((time - (dv.locked || -99) > 9 || (full && time - (dv.locked || -99) > 2)) && g.lay !== 'laying' && g.salvo === 0 && edge) {
    const m = D.missions[c.team].filter((x) => !x.shot).sort((a, b) => a.at - b.at)[0], hs = m ? null : hotSpot(c.team, null);
    const t = m || hs;
    if (t) { Object.assign(pr, uvOf(t.x, t.y)); tap(c, IN.ATTACK); dv.locked = time; }
  }
}
function driveObserverBal(c, pr, step) {
  const p = c.pawn, dv = c.drv;
  if (dv.at === undefined) { dv.at = time; say(c, '!at'); }
  const eh = D.helis[other(c.team)].find((h) => h.state === 'flying' && Math.hypot(h.pos.x - p.pos.x, h.pos.y - p.pos.y, h.pos.z - p.pos.z) < 2400);
  if (eh && pr.kit === 'at' && time >= pr.atReadyAt && p.FindWeapon('weapon_taser') && step % 32 === 0) { const e = 60 * gaussM(); fireZeus(c, { x: eh.pos.x + e, y: eh.pos.y + e, z: eh.pos.z + 80 + 40 * gaussM() }, eh.vel); return; }
  if (pr.kit === 'at' && time >= pr.atReadyAt && p.FindWeapon('weapon_taser') && step % 32 === 0) {
    const v = foes(c.team).filter((x) => { const d = d2(x.pawn.pos, p.pos); return d > 300 && d < 1500; }).sort((a, b) => d2(a.pawn.pos, p.pos) - d2(b.pawn.pos, p.pos))[0];
    if (v) { fireZeus(c, { x: v.pawn.pos.x + 40 * gaussM(), y: v.pawn.pos.y + 40 * gaussM(), z: v.pawn.pos.z + 10 }); return; }
  }
  const hs = hotSpot(c.team, p.pos, 6000), mine = D.missions[c.team].find((m) => m.owner === c.slot);
  if (hs && (!mine || (mine.shot && time - mine.at > 20) || d2(mine, hs) > 500) && d2(p.pos, hs) > 500) { dv.goal = null; dv.hold = time + 2; lookAt(c, { x: hs.x, y: hs.y, z: hs.z }); p.keys |= IN.USE; return; }
  walk(c, pr, step);
}
// balance mode: the infantry fight CS2's own bots and players would have, as a rate model (ASSUMPTIONS, see docs/REVIEW_SCRIPT_1.md):
// an infantryman with an enemy inside ENGAGE kills him after about TTK seconds (faster close up, 35 % faster with the MG kit);
// one with no man to shoot at puts HELI_HITS rounds a second into a flying enemy helicopter inside HELI_RANGE.
const FIGHT = { ENGAGE: +(opt.engage || 1300), TTK: +(opt.ttk || 9), HELI_RANGE: 2000, HELI_HITS: +(opt.helihits || 0.8), EVERY: 32 };
// (S5 balance pass, diagnosis H5) the hits a rifleman lands on a helicopter scale with how much of it there is to hit. In CS2 a round
// hits the hull model; the AH-64's hull (592 u long, rotor 303) shows about 0.64 of the Mi-8's (741 u, rotor 418) side area, so the same
// fire put on it lands about 0.64 of the hits. Until S5 every airframe took the Mi-8's rate. helisize=0: the old flat rate.
const HELI_AREA = { apache: 0.64, hip: 1, hip_gun: 1 };
const heliSize = (h) => (opt.helisize === '0' ? 1 : HELI_AREA[h.kind] !== undefined ? HELI_AREA[h.kind] : 1);
const MGW = { get 2() { return CONFIG.KITS.mg.weapon[2]; }, 3: 'weapon_m249' }, RIFLEW = { 2: 'weapon_galilar', get 3() { return CONFIG.KITS.rifle.weapon[3]; } };      // (PT9 issue 3: the M249 on both sides)
// time-to-kill factor by the weapon in hand at range d (batch G, ASSUMPTIONS like the rest of the rate model): a scoped bolt rifle
// kills fast far out and slowly close in, a shotgun the reverse, a carbine / SMG a little faster close and slower far, the iron-
// sighted marksman rifles a little better at range. Rifles and MGs keep the review-pass numbers (factor 1).
// Overhaul 6 (S2) loadouts: everyone starts on the Galil AR / FAMAS (stock CS2: 30 damage, about a bullet more to kill than the AK /
// M4 through armour: x1.12) and the sniper on the SSG 08 (a bolt rifle that needs two body shots through armour: slower than the old
// one-shot Mosin); the bought AK-47 / M4A4 keep the review-pass rifle numbers (factor 1), the M4A1-S a little slower close and better
// far, the AWP the best far out and the worst close in. The carbine: MAC-10 / MP7 (an SMG). Old classes kept for old builds (script=).
const FIGHTW = {
  weapon_galilar: () => 1.12, weapon_famas: () => 1.12, weapon_sg556: () => 1.12, weapon_ak47: () => 1, weapon_m4a1: () => 1,
  weapon_m4a1_silencer: (d) => (d < 600 ? 1.05 : 0.97),
  weapon_ssg08: (d) => (d > 900 ? 0.7 : d > 500 ? 1.0 : 1.75), weapon_awp: (d) => (d > 900 ? 0.5 : d > 500 ? 0.75 : 1.45),
  weapon_mac10: (d) => (d < 600 ? 0.8 : 1.3), weapon_mp7: (d) => (d < 600 ? 0.8 : 1.3), weapon_mp5sd: (d) => (d < 600 ? 0.8 : 1.3), weapon_ump45: (d) => (d < 600 ? 0.8 : 1.3),      // (the MEDIC's, both sides alike)
  weapon_g3sg1: (d) => (d > 900 ? 0.6 : d > 500 ? 0.85 : 1.35), weapon_nova: (d) => (d < 400 ? 0.45 : d < 700 ? 1.0 : 3.0),
  weapon_scar20: (d) => (d > 800 ? 0.85 : 1.1),
};
// (S5 balance pass) a man with no primary in FIGHTW (a PILOT on foot, a bailed-out crew) fights with his pistol: it was counted as the
// side's rifle. Pistols kill more slowly, much more so far out (ASSUMPTIONS like the rest of the rate model).
const PISTOLW = Object.fromEntries(['weapon_glock', 'weapon_hkp2000', 'weapon_usp_silencer', 'weapon_p250', 'weapon_tec9', 'weapon_fiveseven', 'weapon_cz75a', 'weapon_deagle', 'weapon_elite', 'weapon_revolver']
  .map((n) => [n, (d) => (d < 500 ? 1.4 : d < 900 ? 2.0 : 3.0)]));
// the test's humans spend like players would: every 20 s one with enough points buys the next thing on his slot's list (balance and the
// default runs with plugin=1; without a plugin there is no armory). Bots buy nothing
// (overhaul 6, S2) most save for the rifle; one in four takes the AWP (a rifleman who buys it becomes a SNIPER while the class has room)
// (mv-1.8) the frag pouch's place in the list went to the single grenades: one a life, then he saves for the next thing
const HUMAN_PICKS = ['rifle', 'frag', 'awp', 'rifle', 'rifle', 'smoke', 'rifle', 'fire'];
function humanBuys(step) {
  if (step % (64 * 20) !== 64 * 7 || SCEN === 'nades') return;
  for (const c of everyone()) {
    const pr = P(c); if (c.bot || c.stunt || !pr || pr.role !== 'infantry' || !pr.team) continue;
    // (S5 balance pass, 20 Dec) the list is read from (slot >> 1), as the script's own settleKit does: the team IS the slot's parity
    // (addPlayer: odd = CT), so (slot + k) gave T humans only the even entries (rifle, awp, rifle, rifle) and CT humans only the odd ones
    // (grenades first in two of four), a side-by-side difference no real player crowd has (diagnosis out/ov6/bal/diag_economy, E1 / C1)
    const want = [0, 1, 2].map((k) => HUMAN_PICKS[((c.slot >> 1) + k) % HUMAN_PICKS.length]).find((id) => !pr.unlocks.has(id));
    if (want && pr.rq >= D.fn.costOf(want)) say(c, '!armory ' + want);
  }
}
const WOUNDS = opt.wounds === '1', RECON_EDGE = +(opt.reconedge || 1.2);
// wounds=1: a man out of a fight for 3 s under 50 health uses his medi-shot (+50), once a second each
function selfAid(step) {
  if (!WOUNDS || step % 64) return;
  for (const c of everyone()) { const p = c.pawn, w = p.hp > 0 && p.hp < 50 && time - (c.drv.fight || -9) > 3 && P(c) && P(c).deployed && p.FindWeapon('weapon_healthshot'); if (w) { p.DestroyWeapon(w); p.hp = Math.min(100, p.hp + 50); stats.selfAid = (stats.selfAid || 0) + 1; } }
}
// balance runs: a human uses the ability of his class as a player would (looked at once a second): the box where somebody is hurt, the crate when he may, the
// recon run over the thickest enemies. The fire mission is the token's business in the main loop
function balAbility(c, pr, step) {
  if (!D.abilityOf || c.bot || (step + 7 * c.slot) % 64 || pr.role !== 'infantry' || pr.heli || pr.mount >= 0 || pr.board || pr.cls === 'pilot') return;
  const a = D.abilityOf(pr);
  if (a === 'health') D.botAbility(pr, c.pawn, c.pawn.pos);
  else if (a === 'crate' && !D.crates.some((x) => x.slot === c.slot) && time - ((D.crateLocal.get(c.slot) || {}).at || -1e9) > CONFIG.SERVER.CRATE_COOLDOWN) D.fn.crateKey(pr, c.pawn);
  else if (a === 'recon' && !D.reconBlock(pr)) { const hs = hotSpot(c.team, c.pawn.pos, CONFIG.RECON.MAX_DIST); if (hs && hs.n >= 3) D.reconCall(pr, { x: hs.x, y: hs.y, z: hs.z }); }
}
function fight() {
  const inf = everyone().filter((c) => { const pr = P(c); return !c.spec && c.pawn.hp > 0 && pr && pr.deployed && !pr.heli && pr.mount < 0 && !pr.board && c.pawn.pos.z > LOBBY_Z + 400; });
  const dts = FIGHT.EVERY / 64;
  for (const a of inf) {
    const pa = P(a);
    let best = null, bd = FIGHT.ENGAGE;
    for (const v of inf) if (v.team !== a.team && v.pawn.hp > 0) { const d = d2(a.pawn.pos, v.pawn.pos); if (d < bd && Math.abs(a.pawn.pos.z - v.pawn.pos.z) < 500) { bd = d; best = v; } }
    const mg = pa.role === 'infantry' && pa.kit === 'mg';
    const sideOnly = !a.pawn.weapons.some((w) => !PISTOLW[w.n] && !/knife|bayonet|grenade|healthshot|flashbang|molotov|decoy|c4/.test(w.n));      // (S5) a pistol and nothing else
    const prim = a.pawn.weapons.find((w) => FIGHTW[w.n]) || (sideOnly ? a.pawn.weapons.find((w) => PISTOLW[w.n]) : null), wcls = prim ? prim.n : (mg ? MGW : RIFLEW)[a.team];
    // a human AT man fires the launcher (the script's own rocket) at a helicopter low enough, else at a man 400+ u away
    if (!a.bot && pa.role === 'infantry' && pa.kit === 'at' && time >= pa.atReadyAt && a.pawn.FindWeapon('weapon_taser')) {
      const h = D.helis[other(a.team)].find((x) => x.state === 'flying' && x.ent && Math.hypot(x.pos.x - a.pawn.pos.x, x.pos.y - a.pawn.pos.y, x.pos.z - a.pawn.pos.z) < 1600);
      if (h && Math.random() < 0.5) { fireZeus(a, { x: h.pos.x, y: h.pos.y, z: h.pos.z + 80 }, h.vel); continue; }
      if (best && bd > 400 && Math.random() < dts / 3) { fireZeus(a, { x: best.pawn.pos.x, y: best.pawn.pos.y, z: best.pawn.pos.z + 20 }); continue; }
    }
    if (best) {
      a.drv.fight = time;
      const ttk = FIGHT.TTK * (0.45 + 0.75 * bd / FIGHT.ENGAGE) / (mg ? 1.35 : 1) * (FIGHTW[wcls] ? FIGHTW[wcls](bd) : PISTOLW[wcls] ? PISTOLW[wcls](bd) : 1);
      // a bought frag: thrown at a man 250-700 u away, now and then (kills about one throw in three)
      const nade = a.pawn.FindWeapon('weapon_hegrenade');
      if (nade && bd > 250 && bd < 700 && Math.random() < dts / 20) { a.pawn.DestroyWeapon(nade); if (Math.random() < 0.35) best.pawn.TakeDamage({ damage: 150, damageTypes: DT.BLAST, attacker: a.pawn }); stats.nades = (stats.nades || 0) + 1; continue; }
      const other1 = a.pawn.weapons.find((w) => /smokegrenade|molotov|incgrenade/.test(w.n)); if (other1 && !a.stunt && Math.random() < dts / 20) { a.pawn.DestroyWeapon(other1); stats.nades = (stats.nades || 0) + 1; }      // (used up; what smoke and fire do is not modelled)
      // (24 Dec) wounds=1: three hits of 34 at three times the rate (the same mean time to kill), so that wounds are left over and the medi-shot, the aid stations and
      // the MEDIC's box count for something; a man on his side's radar (recon run) dies RECON_EDGE as fast to humans, who can read it (ASSUMPTIONS)
      const seen = !a.bot && (D.recons || []).some((r) => r.team === a.team && r.now && r.now.has(best.slot) && time < r.until) ? RECON_EDGE : 1;
      if (Math.random() < seen * (WOUNDS ? 3 : 1) * dts / ttk) best.pawn.TakeDamage({ damage: WOUNDS ? 34 : 150, damageTypes: DT.BULLET, attacker: a.pawn, weapon: new Weapon(wcls, a.pawn) });
      continue;
    }
    if (pa.aiRole || sideOnly) continue;      // (S5: a pistol does not reach a helicopter)
    for (const h of D.helis[a.team === 2 ? 3 : 2]) {
      if (h.state !== 'flying' || !h.ent || Math.hypot(h.pos.x - a.pawn.pos.x, h.pos.y - a.pawn.pos.y, h.pos.z - a.pawn.pos.z) > FIGHT.HELI_RANGE) continue;
      let n = FIGHT.HELI_HITS * dts * (mg ? 1.5 : 1) * heliSize(h); n = Math.floor(n) + (Math.random() < n % 1 ? 1 : 0);
      for (let k = 0; k < n; k++) hooks.bullet({ weapon: new Weapon(wcls, a.pawn), position: { ...h.pos }, hitEntity: world.get(h.name) });
      break;
    }
  }
}

// ------------------------------------------------------------------ set pieces: each is a generator that yields seconds to wait, or
// { until: () => bool, what, timeout } to wait for something (a timeout fails the run)
const pieces = [];
function piece(name, t0, make) { if (opt.piece && !name.includes(opt.piece)) return; pieces.push({ name, t0, make, gen: null, wake: 0, cond: null, what: '', deadline: 0, done: false, actors: [] }); }
let curPiece = null;
function free(c) { const pr = P(c); return c && !c.bot && !c.stunt && !c.spec && c.pawn.hp > 0 && pr && pr.deployed; }
// fix pass 16 Dec: the test actor() applies, so a piece can wait for one (waves keep more men in the briefing room at a time)
const canAct = (x) => free(x) && jobOf(x) === 'walker' && P(x) && P(x).role === 'infantry' && P(x).cls !== 'pilot' && !P(x).heli && P(x).mount < 0;     // (overhaul 4: a walker made PILOT by a flight piece is not a rifleman)
function actor(team, pred) {      // a walking human of that team who is doing nothing special
  const c = humans(team).find((x) => canAct(x) && (!pred || pred(x)));
  if (!c) return null;
  c.stunt = curPiece.name; c.q = []; c.hold = 0; curPiece.actors.push(c);
  return c;
}
const need = (c, what) => { if (!c) throw new Error('no ' + what); return c; };
function release(pc) { for (const c of pc.actors) { c.stunt = ''; c.god = false; c.hold = 0; c.q = []; } pc.actors = []; if (D && D.guns) for (const t of [2, 3]) for (const g of D.guns[t] || []) if (g.testUse === pc.name) g.testUse = ''; if (pc.cleanup) { const f = pc.cleanup; pc.cleanup = null; try { f(); } catch (e) {} } }     // (PT9 mockfix: a gun marked by a piece that ended early)
const ACTOR_WAIT = 20;
// (PT9 mockfix, 22 Dec) pieces that hold the round on its tickets from start to end (holdPiece()): the mock's 30 tickets run out
// about every 100-130 s at 32-64 players, and a round that ends inside such a piece re-creates the airframes or drops its missions
// (m64 seed 23: flight envelope crashed at t 134.7 in a round already over, so the restart came inside the wreck wait; m64 seed 7:
// the killstreak's mission was called 2 s before the restart, which ends missions and tokens by design). Tickets kept at 10 or more
// each tick while one runs; a round already over when it starts is waited out first (holdPiece yields until a battle phase).
const roundHolders = new Set();
function* holdPiece(what) {
  const pc = curPiece; roundHolders.add(pc);
  yield until(() => D.game && !D.game.over && D.game.phase === 'battle', 'a battle phase (' + what + ')', 60);
  pc.steps = 1; if (!pc.holdFirst) { pc.holdFirst = true; pc.first = time; }      // (the piece's real first step is this one: a "no walker" now still gets ACTOR_WAIT s of retries; mockfix review: counted from the first hold only, so the retries end)
}
function runPieces() {
  for (const pc of [...roundHolders]) if (pc.done) roundHolders.delete(pc);
  if (roundHolders.size && D.game && !D.game.over) for (const t of [2, 3]) D.game.tickets[t] = Math.max(D.game.tickets[t], 10);
  for (const pc of [...streakOffPcs]) if (pc.done) { streakOffPcs.delete(pc); if (!streakOffPcs.size && CONFIG.ARTY.STREAK) CONFIG.ARTY.STREAK.ON = true; }   // (a timed-out piece's finally never ran)
  for (const pc of pieces) {
    if (pc.done || time < pc.t0) continue;
    curPiece = pc;
    try {
      if (!pc.gen) pc.gen = pc.make();
      if (pc.cond) { if (pc.cond()) pc.cond = null; else if (time > pc.deadline) throw new Error('timed out waiting for: ' + pc.what); else continue; }
      if (time < pc.wake) continue;
      if (!pc.first) pc.first = time;
      pc.steps = (pc.steps || 0) + 1;
      const r = pc.gen.next();
      if (r.done) { pc.done = true; release(pc); continue; }
      if (typeof r.value === 'number') pc.wake = time + r.value;
      else { pc.cond = r.value.until; pc.what = r.value.what || '?'; pc.deadline = time + (r.value.timeout || 30); }
    } catch (e) {
      // (overhaul 1, the game track's request: wave respawns make a free walker a matter of seconds, so a piece that finds none on its
      // very first step starts over a second later, for up to ACTOR_WAIT s, instead of failing at once)
      if (pc.steps === 1 && e && /^no (T |CT )?walker|^no .*walker/.test(e.message || '') && time - pc.first < ACTOR_WAIT) { release(pc); pc.gen = null; pc.steps = 0; pc.cond = null; pc.wake = time + 1; pc.retries = (pc.retries || 0) + 1; continue; }
      fail('set piece "' + pc.name + '": ' + (e && e.message ? e.message : e) + ' (t ' + time.toFixed(0) + ')'); pc.done = true; release(pc); }
  }
  curPiece = null;
}
const until = (fn, what, timeout) => ({ until: fn, what, timeout });
const other = (team) => (team === 2 ? 3 : 2);
const alive = (c) => ctls[c.slot] === c && c.pawn.hp > 0;
const enemyOf = (team) => everyone().find((c) => c.team === other(team) && c.pawn.hp > 0 && P(c) && P(c).deployed);
const uvOf = (x, y) => ({ u: (x + 6400) / 12800, v: (6400 - y) / 12800 });
// (overhaul 4, track A) a pilot is a class now (isPilot: cls "pilot" for a human, the AI role for a bot); the old role "air" stays for bots
const isAir = (q) => !!q && (q.role === 'air' || (!q.bot && q.cls === 'pilot'));
// a PILOT deploys beside the pad on foot and takes the pilot seat with E (OVERHAUL_4 R1): walk him to a parked airframe and press E
function* pilotSeat(f, ok, what, secs, want) {
  const t0 = time, C = CONFIG.GAME.CLASSES.pilot, keep = C.max; f.askedYield = false;
  // the flight pieces need this man to be a PILOT: the PILOT limit (2 a side) may already be taken by the pilot drivers
  if (!f.bot && P(f) && P(f).cls !== 'pilot') { C.max = 99; P(f).lastCombat = -99; say(f, '!air'); yield 0.3; C.max = keep; }      // (26 Dec: shot at a moment ago, beside the pad: "PILOT: IN COMBAT", and nobody asked again)
  while (!(alive(f) && isAir(P(f)) && P(f).heli && P(f).seat === 0 && ok(P(f).heli))) {
    if (time - t0 > secs) { const q = P(f) || {}; throw new Error('timed out waiting for: ' + what + ' (alive ' + alive(f) + ', cls ' + q.cls + ', role ' + q.role + ', deployed ' + q.deployed + ', seat ' + q.seat + ', owns ' + D.helis[f.team].filter((x) => x.owner === f.slot).map((x) => x.tag + ':' + x.state).join() + ', prompt "' + textOf(f.slot, 'mv_prompt_text') + '"' + (want ? ', want ' + want.tag + ' ' + want.state + ' owner ' + want.owner + ' yieldTo ' + want.yieldTo + ' seat0 ' + want.seats[0].slot : '') + ')'); }
    if (alive(f) && P(f).deployed && P(f).heli && P(f).seat !== 0 && P(f).heli.landed) { press(f, IN.USE); yield 0.5; continue; }
    if (want) want.guardUntil = Math.max(want.guardUntil || 0, time + 3);       // (nothing shoots the airframe he is walking to)
    if (want && want.state === 'flying' && ctls[want.owner] && ctls[want.owner].bot && !f.askedYield && alive(f) && P(f).deployed) { f.askedYield = true; say(f, '!air'); }   // the AI brings it home (R1 yield)
    if (alive(f) && P(f).deployed && !P(f).heli && isAir(P(f))) {
      const h = want || D.helis[f.team].find((x) => x.owner === f.slot && x.state === 'parked') || D.helis[f.team].find((x) => x.state === 'parked' && x.ent && x.owner < 0);
      if (h && h.state === 'parked') { putAt(f, { x: h.pos.x + 150, y: h.pos.y + 40, z: h.pos.z }); press(f, IN.USE); }
    }
    yield 0.5;
  }
}
function baseSpot(team, k) { const b = L[team === 2 ? 't' : 'ct'].centre; return { x: b[0] + 60 * (k || 0), y: b[1] + 40, z: ground(b[0], b[1]) }; }
// a gun of that team nobody human crews, loaded and laid on a point by the test (the firing, flight and impact are the script's)
function* gunFire(team, type, pt, missionId, firerSlot, which) {
  // (PT9 mockfix, 22 Dec) not a gun another set piece is using (x.testUse): the counter-battery piece holds its target out of grace while
  // its round flies, and at 64 players it ran beside "fire missions" on the same T launcher (seed 7: t_3 knocked out in the lay)
  const ideal = (x) => !x.testUse && !x.crew.some((s) => ctls[s] && !ctls[s].bot) && x.aimer < 0 && time >= x.disabledUntil;
  if (!which && !D.guns[team].some(ideal)) { const tw = time; yield until(() => D.guns[team].some(ideal) || time - tw > 19.5, 'a free gun no other set piece is using', 20); }
  const g = which || D.guns[team].find(ideal) || D.guns[team].find((x) => !x.testUse && x.aimer < 0) || D.guns[team][D.guns[team].length - 1];
  const use0 = g.testUse; g.testUse = (curPiece && curPiece.name) || 'gunFire';
  g.loaded.length = 0; g.loaded.push(type); g.cooldown = 0; g.salvo = 0; g.disabledUntil = 0;
  // (PT9 mockfix, 22 Dec) the test's gun is not knocked out by other fire while it lays (m32p seed 7: a CT round put t_1 out 0.6 s into
  // the lay, so it never laid): the game's own repair grace covers the lay and the shot, and its old value comes back after
  const grace0 = g.graceUntil; g.graceUntil = Math.max(g.graceUntil || 0, time + 10);
  // (mockfix review, 22 Dec) a human driver at its sight (not the test's) is held and asked to leave, before the lay and during it: a soldier at
  // a sight fires a loaded gun himself, legally, so the test's round went before the test's shot (m64 seed 7: t_2 aimer 4, loaded 0, cooldown 2.3)
  const offSight = () => { const q = g.aimer >= 0 ? ctls[g.aimer] : null; if (q && !q.bot && !q.stunt) { q.stunt = (curPiece && curPiece.name) || 'gunFire'; q.q = []; q.hold = 0; if (curPiece) curPiece.actors.push(q); press(q, IN.USE); } };
  if (g.aimer >= 0 && ctls[g.aimer] && !ctls[g.aimer].bot && !ctls[g.aimer].stunt) { offSight(); yield 0.3; g.loaded.length = 0; g.loaded.push(type); g.cooldown = 0; g.salvo = 0; }
  D.fn.setTarget(g, pt, missionId);
  const tL = time, rd0 = D.stats.rounds; yield until(() => { offSight(); return g.lay === 'laid' || time - tL > 7.9; }, 'gun laid', 8);
  if (g.lay !== 'laid') g.testUse = use0;
  if (g.lay !== 'laid') throw new Error('timed out waiting for: gun laid (' + g.tag + ' lay ' + g.lay + ', rounds ' + rd0 + ' -> ' + D.stats.rounds + ', phase ' + (D.game && D.game.phase) + (D.game && D.game.over ? ' over' : '') + ', grace ' + ((g.graceUntil || 0) - time).toFixed(1) + ', out ' + (g.disabledUntil - time).toFixed(1) + ', aimer ' + g.aimer + (ctls[g.aimer] ? (ctls[g.aimer].bot ? ' bot' : ' ' + jobOf(ctls[g.aimer]) + (ctls[g.aimer].stunt ? ' stunt' : '')) : '') + ', crew ' + JSON.stringify(g.crew) + ', target ' + (g.target ? Math.round(g.target.x) + ',' + Math.round(g.target.y) : 'none') + ' wanted ' + Math.round(pt.x) + ',' + Math.round(pt.y) + ', mission ' + g.mission + ')');
  const S = CONFIG.ARTY.SIGMA, keep = { 2: S[2], 3: S[3] }, xs = g.extraSigma; S[2] = [0, 0]; S[3] = [0, 0]; g.extraSigma = 0;
  const ok = D.fn.fireGun(g, firerSlot === undefined ? -1 : firerSlot);
  if (ok && team === 2) { yield 0.1; }       // the T salvo's first round goes on the next gun tick
  S[2] = keep[2]; S[3] = keep[3]; g.extraSigma = xs; g.graceUntil = grace0; g.testUse = use0;
  if (!ok) throw new Error('the gun would not fire (' + g.tag + ': ' + (D.fn.fireBlock ? D.fn.fireBlock(g) : '?') + ', salvo ' + g.salvo + ', loaded ' + g.loaded.length + ', cooldown ' + (g.cooldown - time).toFixed(1) + ', crew ' + JSON.stringify(g.crew) + ', aimer ' + g.aimer + ')');
  return g;
}
// the test seats a player in a flying helicopter directly (boarding is only possible on the ground or in a low hover)
function seatHack(c, h, i) { const pr = P(c); h.seats[i].slot = c.slot; pr.heli = h; pr.seat = i; c.pawn.DestroyWeapons(); c.pawn.SetModelScale(0.02); c.pawn.SetMoveType(0); pr.hidden = true; pr.moveNone = true; }
const flatAhead = (x, y, yaw, len) => { for (let s = 0; s <= len; s += 150) { const px = x + Math.cos(yaw * Math.PI / 180) * s, py = y + Math.sin(yaw * Math.PI / 180) * s; if (ground(px, py) > 41 || Math.abs(px) > L.map.air[0] - 900 || Math.abs(py) > L.map.air[1] - 900) return false; } return true; };
const flatYaw = (h, len) => { const home = yawTo(h.pos, { x: 0, y: 0 }); return [0, 30, -30, 60, -60, 90, -90, 135, -135, 180].map((d) => home + d).find((y) => flatAhead(h.pos.x, h.pos.y, y, len)) ?? home; };

if (FEATURES) {
  // ---- kit limits (1 in 4) and the marksman kit at a held flag's crate
  piece('kits', 3, function* () {
    const team = 2, list = humans(team).filter((c) => P(c) && P(c).role === 'infantry');
    const lim = Math.max(1, Math.floor(D.players.size && [...D.players.values()].filter((q) => q.team === team).length * 0.25));
    for (const c of list) say(c, '!mg');           // in the briefing room: issued at once, while they last
    yield 0.5;
    const mgs = [...D.players.values()].filter((q) => q.team === team && q.kit === 'mg' && q.role === 'infantry').length;
    if (mgs > lim) throw new Error(mgs + ' machine gunners, limit ' + lim);
    if (list.length > lim && D.stats.kitDenied < 1) throw new Error('nobody was refused the MG kit (' + list.length + ' asked, limit ' + lim + ')');
    hit('kit limit refusals', D.stats.kitDenied);
    yield until(() => D.flags.some((f) => f.owner === team) && humans(team).some((x) => free(x) && jobOf(x) === 'walker'), 'a flag held by T', 400);
    const a = need(actor(team), 'free walker'); a.god = true;
    const f = D.flags.find((x) => x.owner === team);
    putAt(a, world.get('mv_kit_' + f.id).pos);
    // (overhaul 6, S2: the marksman kit went; the sniper's SSG 08 is the free long rifle at any rack)
    // (S3: SNIPER is 5 a side, and the drivers' MOUSE1 in the briefing room picks it first now: a full class is freed, so the piece
    // tests the crate, not the limit; the limit has its own piece in scenario=classes)
    { const sn = [...D.players.values()].filter((q) => q.team === team && q !== P(a) && (q.cls === 'sniper' || q.kit === 'scout' || q.kit === 'awp'));
      for (const q of sn.slice(0, Math.max(0, sn.length - 3))) { q.cls = 'rifleman'; q.clsPick = false; if (q.kit === 'scout' || q.kit === 'awp') q.kit = 'rifle'; } }
    for (let k = 0; k < 10 && P(a).kit !== 'scout'; k++) { if (f.owner !== team) throw new Error('lost the flag while at its crate'); press(a, IN.USE); yield 0.2; }
    if (P(a).kit !== 'scout' || !a.pawn.FindWeapon(CONFIG.KITS.scout.weapon[team])) throw new Error('no SSG 08 from the flag crate (kit ' + P(a).kit + ', cls ' + P(a).cls + '; T scout kits ' + [...D.players.values()].filter((q) => q.team === team && q.kit === 'scout').length + ', snipers ' + [...D.players.values()].filter((q) => q.team === team && q.cls === 'sniper').length + ', toast "' + textOf(a.slot, 'mv_toast_text') + '", prompt "' + textOf(a.slot, 'mv_prompt_text') + '")');
    hit('sniper kit (SSG 08)');
    putAt(a, world.get('mv_kit_t').pos); yield 0.2;
    for (let k = 0; k < 8; k++) { press(a, IN.USE); yield 0.2; if (CONFIG.KITS[P(a).kit].unlock && !P(a).unlocks.has(CONFIG.KITS[P(a).kit].unlock)) throw new Error('the base rack issued the ' + P(a).kit + ' kit, never requisitioned'); }
  });
  // ---- Beehive (overhaul 4): an infantryman walks to a CT gun nobody is at, sits at the sight (E), puts the reticle inside 900 u and presses
  // MOUSE1 once: the empty gun loads itself, lays flat and fires beehive as soon as it can
  piece('beehive', 34, function* () {
    const b = need(actor(3), 'CT walker'); b.god = true;
    yield until(() => D.guns[3].some((x) => x.aimer < 0 && time >= x.disabledUntil), 'a CT gun with nobody at its sight', 60);
    const g = D.guns[3].find((x) => x.aimer < 0 && time >= x.disabledUntil); g.loaded.length = 0; g.cooldown = 0; g.pick = 'he';
    g.graceUntil = time + 40;               // (overhaul 4 integration: m64: T fire knocked the gun out between the steps; the repair grace keeps it up)
    const bc = L.ct.centre, dd = Math.max(1, Math.hypot(bc[0] - g.pos.x, bc[1] - g.pos.y)), k = Math.min(450, dd * 0.8) / dd;
    const pt = { x: g.pos.x + (bc[0] - g.pos.x) * k, y: g.pos.y + (bc[1] - g.pos.y) * k };
    const v1 = need(actor(2), 'T victim'), v2 = actor(2);
    for (const v of [v1, v2]) if (v) { putAt(v, { x: pt.x + (v === v1 ? 0 : 50), y: pt.y, z: ground(pt.x, pt.y) }); v.pawn.hp = 100; P(v).protectUntil = 0; }
    // (overhaul 4 integration: a crew driver may sit down at the free sight meanwhile, as in "fire missions")
    // (overhaul 6 final fix) any soldier at it (overhaul 4: anyone can man a gun; m32 had slot 7, a SNIPER walker, sit down there) is held
    // still and asked to leave, as in "fire missions"
    if (g.aimer >= 0 && g.aimer !== b.slot && ctls[g.aimer]) { const q = ctls[g.aimer]; if (!q.stunt) { q.stunt = curPiece.name; q.q = []; q.hold = 0; curPiece.actors.push(q); } press(q, IN.USE); yield 0.2; }
    putAt(b, g.seat.pos); yield 0.1;
    press(b, IN.USE); yield 0.15;
    if (!P(b).board || g.aimer !== b.slot) throw new Error('did not get the sight of gun ' + g.tag + ' ' + JSON.stringify({ salvo: g.salvo, aimer: g.aimer, loaded: g.loaded, prompt: textOf(b.slot, 'mv_prompt_text'), cls: P(b).cls, role: P(b).role, mount: P(b).mount, heli: !!P(b).heli, board: !!P(b).board }));
    if (b.pawn.weapons.length !== 0) throw new Error('weapons not put away (integration C16: nothing in hand, not even the knife) at the sight');
    const n0 = D.stats.beehive, s0 = D.stats.beehiveShots;
    Object.assign(P(b), uvOf(pt.x, pt.y)); press(b, IN.ATTACK);
    yield until(() => D.stats.beehiveShots > s0, 'the beehive round to fire once loaded and laid (one MOUSE1)', 8 + CONFIG.ARTY.AUTO_LOAD[3]);
    if (g.pitch > 2) throw new Error('the Beehive lay is not flat (pitch ' + g.pitch + ')');
    if (D.stats.beehive <= n0) throw new Error('Beehive hit nobody (shots ' + D.stats.beehiveShots + ')');
    hit('Beehive hits', D.stats.beehive - n0);
    press(b, IN.USE); yield 0.2;
    if (P(b).board || g.aimer === b.slot) throw new Error('E did not leave the sight');
    if (b.pawn.weapons.length < 2) throw new Error('weapons not returned after the sight');
    if (P(b).role !== 'infantry') throw new Error('the gun changed his role to ' + P(b).role);
  });
  // ---- smoke screen: a WP shell between an emplaced gun and its target; then the same burst after the smoke is gone
  piece('smoke', 60, function* () {
    const m = need(D.mounts.find((x) => x.team === 2 && x.user < 0), 'free T emplaced gun');
    const gnr = need(actor(2), 'T walker'); gnr.god = true;
    const vic = need(actor(3), 'CT walker'); vic.god = true;
    const r = m.yaw0 * Math.PI / 180, at700 = { x: m.pos.x + Math.cos(r) * 700, y: m.pos.y + Math.sin(r) * 700 }, at350 = { x: m.pos.x + Math.cos(r) * 350, y: m.pos.y + Math.sin(r) * 350 };
    putAt(vic, { ...at700, z: ground(at700.x, at700.y) });
    putAt(gnr, m.seat.pos); yield 0.1; press(gnr, IN.USE); yield 0.2;
    if (P(gnr).mount < 0) throw new Error('did not get the gun');
    if (gnr.pawn.weapons.length !== 0) throw new Error('weapons not put away (integration C16: nothing in hand, not even the knife) on the emplaced gun');
    const n0 = D.stats.smokes;
    yield* gunFire(3, 'smoke', { ...at350, z: ground(at350.x, at350.y) });
    yield until(() => D.stats.smokes > n0 && D.smokes.some((x) => Math.hypot(x.pos.x - at350.x, x.pos.y - at350.y) < 200), 'the smoke shell to land', 15);   // (overhaul 4: a crewman's own smoke elsewhere does not count)
    const aim = () => { gnr.pawn.eye = { pitch: Math.atan2(m.pos.z - (vic.pawn.pos.z + 40), 700) * 180 / Math.PI, yaw: m.yaw0, roll: 0 }; };
    yield until(() => alive(vic) && P(vic) && P(vic).deployed, 'the target in the field', 30); putAt(vic, { ...at700, z: ground(at700.x, at700.y) });      // (before a gun of the T camp he stands in its sanctuary and is sent off)
    Object.assign(m.st, { ammo: undefined, reloadAt: 0, heat: 0, locked: false, next: 0 });      // (whoever had the gun before may have left its belt empty: seed 7, t 91)
    aim(); const b0 = D.stats.smokeBlocked, dmg0 = stats.dmg; vic.god = false; vic.pawn.hp = 100; P(vic).protectUntil = 0; const hp0 = vic.pawn;
    gnr.hold = IN.ATTACK; yield 1.5; gnr.hold = 0;
    if (D.stats.smokeBlocked <= b0) throw new Error('rounds were not stopped by the smoke (' + m.kind + ' ' + m.n + ', shots ' + m.st.shots + ', aim ' + m.aimYaw.toFixed(1) + ' / ' + m.aimPitch.toFixed(1) + ', eye ' + gnr.pawn.eye.pitch.toFixed(1) + ', mount ' + P(gnr).mount + ')');
    if (vic.pawn === hp0 && vic.pawn.hp < 100) throw new Error('the man behind the smoke was hit');
    hit('smoke blocks gunners', D.stats.smokeBlocked - b0);
    yield until(() => D.smokes.length === 0, 'the smoke to clear', 40);
    putAt(vic, { ...at700, z: ground(at700.x, at700.y) }); vic.pawn.hp = 100; P(vic).protectUntil = 0; aim(); const pawn0 = vic.pawn;
    const mk0 = D.stats.killsBy.mount || 0;
    gnr.hold = IN.ATTACK; yield until(() => (D.stats.killsBy.mount || 0) > mk0, 'the emplaced gun to kill its target', 8); gnr.hold = 0;
    hit('emplaced gun kills', (D.stats.killsBy.mount || 0) - mk0);
    press(gnr, IN.RELOAD); yield 0.2;
    if (!m.st.reloadAt) throw new Error('R did not start a belt change');
    hit('belt reload (manual)');
    press(gnr, IN.USE); yield 0.2;
    if (gnr.pawn.weapons.length < 2) throw new Error('weapons not returned after the emplaced gun');
  });
  // ---- the AT rocket: against a flying helicopter, against a gun (counter-battery), then a man repairs the gun; artillery counter-battery
  piece('at + counter-battery', 100, function* () {
    const a = need(actor(2), 'T walker'); a.god = true;
    // (overhaul 2 integration: the AT kit is limited per team and the bots take theirs first; free one so the test is not seed luck)
    for (const c of everyone()) if (c.bot && c.team === 2 && P(c) && P(c).kit === 'at' && D.fn.setKit) { P(c).kit = 'rifle'; break; }
    putAt(a, world.get('mv_kit_t').pos); yield 0.1; say(a, '!at'); yield 0.2;
    // (S3) ANTI-TANK left the classes: a human gets no launcher (!at = INFANTRY); the launcher's flight is still the AI's, tested here
    // through a human record given the kit by the test
    if (P(a).kit === 'at' || a.pawn.FindWeapon('weapon_taser')) throw new Error('S3: a human got the AT launcher at the rack');
    if (D.fn.setKit(P(a), a.pawn, 'at', true)) throw new Error('S3: setKit gave a human the AI-only launcher');
    P(a).kit = 'at'; P(a).atReadyAt = 0; if (!a.pawn.FindWeapon('weapon_taser')) a.pawn.GiveNamedItem('weapon_taser', true);
    let got = false;
    for (let tries = 0; tries < 6 && !got; tries++) {
      const ok = (x) => x.state === 'flying' && x.alt > 100 && time >= x.guardUntil;
      yield until(() => D.helis[3].some(ok), 'a CT helicopter in the air', 250);
      const h = D.helis[3].find(ok);
      putAt(a, { x: h.pos.x + 420, y: h.pos.y + 60 }); P(a).atReadyAt = 0;
      const n0 = D.stats.rocketHeliHits;
      if (!a.pawn.FindWeapon('weapon_taser')) a.pawn.GiveNamedItem('weapon_taser', true);
      fireZeus(a, { x: h.pos.x, y: h.pos.y, z: h.pos.z + 80 }, h.vel);
      yield 1.2;
      got = D.stats.rocketHeliHits > n0;
    }
    if (!got || !(D.stats.heliDmgBy.at > 0)) throw new Error('six AT rockets, no hit on a helicopter');
    hit('AT rocket hits a helicopter', D.stats.heliDmgBy.at / CONFIG.AT.HELI);
    // the launcher is not reloaded by sitting on a gun for a moment
    const ready = P(a).atReadyAt;
    if (!(ready > time + 5)) throw new Error('AT reload not running');
    const g = D.guns[3].find((x) => !x.crew.some((s) => ctls[s] && !ctls[s].bot) && x.aimer < 0) || D.guns[3][D.guns[3].length - 1];      // (overhaul 4: 2 CT guns)
    g.disabledUntil = 0; g.graceUntil = 0;
    putAt(a, { x: g.pos.x + 380, y: g.pos.y, z: ground(g.pos.x + 380, g.pos.y) }); P(a).atReadyAt = 0;
    if (!a.pawn.FindWeapon('weapon_taser')) a.pawn.GiveNamedItem('weapon_taser', true);
    fireZeus(a, { x: g.pos.x, y: g.pos.y, z: g.pos.z + 1 });
    yield until(() => time < g.disabledUntil, 'the gun to be knocked out by the AT rocket', 3);
    hit('counter-battery: AT knocks a gun out', D.stats.gunsDisabledBy.at || 0);
    const r = need(actor(3), 'CT walker'); r.god = true;
    putAt(r, { x: g.pos.x + 40, y: g.pos.y + 20, z: g.pos.z }); const rep0 = D.stats.repairs;
    // (PT9 mockfix, 22 Dec) the wait is for THIS gun back in action, not the side's repair count: at 64 players a crew driver's repair
    // of another gun moved the count first (m64 humans=32 seed 7: "gun still out after the repair" 0.1 s after a repair elsewhere)
    const hold0 = time;
    r.hold = IN.USE; yield until(() => D.stats.repairs > rep0 && time >= g.disabledUntil, 'the repair (hold E ' + CONFIG.ARTY.REPAIR_HOLD + ' s)', CONFIG.ARTY.REPAIR_HOLD + 3); r.hold = 0;
    yield 0.1;
    if (time < g.disabledUntil) throw new Error('gun still out after the repair (held ' + (time - hold0).toFixed(1) + ' s, repairs ' + (D.stats.repairs - rep0) + ')');
    hit('human gun repair', D.stats.repairs - rep0);
    P(a).atReadyAt = 0; if (!a.pawn.FindWeapon('weapon_taser')) a.pawn.GiveNamedItem('weapon_taser', true);
    fireZeus(a, { x: g.pos.x, y: g.pos.y, z: g.pos.z + 1 }); yield 1.5;
    if (time < g.disabledUntil) throw new Error('a gun just repaired was knocked out again inside its grace time');
    hit('repair grace');
    // artillery on artillery
    yield until(() => D.guns[2].some((x) => !x.testUse), 'a T launcher no other set piece is using', 30);
    // (PT9 mockfix, 22 Dec) the target is preferably a launcher a crew driver works (any knock-out of it after the impact counts, crew or
    // not), so the free one stays free for gunFire in "fire missions" running beside this piece (seed 7: with the free one taken here, the
    // mission went to a crewed launcher whose crew laid it elsewhere after the first round, so no observer's assist)
    const tg = D.guns[2].find((x) => !x.testUse && time >= x.disabledUntil && (x.crew.some((s) => ctls[s] && !ctls[s].bot) || x.aimer >= 0)) || D.guns[2].find((x) => !x.testUse && time >= x.disabledUntil) || D.guns[2].find((x) => !x.testUse);      // (overhaul 4: 3 T launchers)
    tg.testUse = curPiece.name; tg.graceUntil = 0; const n1 = D.stats.gunsDisabledBy.arty || 0;
    // (PT9 mockfix, 22 Dec) the round flies ~10,000 u (several s): other CT fire may knock the target out meanwhile and a T crew driver
    // repair it, which by design gives it REPAIR_GRACE (seed 23: grace 13.6 s left at the impact, the hit rightly ignored). While THIS
    // round is in the air the target is kept in action with no grace, and only a knock-out after it lands counts
    const cg = yield* gunFire(3, 'he', { x: tg.pos.x, y: tg.pos.y, z: tg.pos.z }), tF = time, sh0 = D.stats.shells, mine = D.shells.filter((q) => q.g === cg).pop();
    let nb = n1;
    yield until(() => { if (mine && D.shells.includes(mine)) { tg.graceUntil = 0; if (time < tg.disabledUntil) { tg.disabledUntil = 0; nb = D.stats.gunsDisabledBy.arty || 0; } return false; }
      return (D.stats.gunsDisabledBy.arty || 0) > nb || time - tF > 14.5; }, 'the shell to knock the enemy gun out', 15);
    if (!((D.stats.gunsDisabledBy.arty || 0) > nb)) tg.testUse = '';
    if (!((D.stats.gunsDisabledBy.arty || 0) > nb)) throw new Error('the shell did not knock the enemy gun out (target ' + tg.tag + ' out ' + (tg.disabledUntil - time).toFixed(1) + ' grace ' + (tg.graceUntil - time).toFixed(1) + ', T guns out ' + D.guns[2].map((x) => (x.disabledUntil - time).toFixed(1)).join('/') + ', firing gun ' + cg.tag + ' range ' + Math.round(d2(cg.pos, tg.pos)) + ', impacts since ' + (D.stats.shells - sh0) + ' at ' + JSON.stringify(cg.impacts.slice(0, 2).map((q) => [Math.round(q.x), Math.round(q.y)])) + ' vs ' + Math.round(tg.pos.x) + ',' + Math.round(tg.pos.y) + ', rounds ' + D.stats.rounds + ')');
    tg.testUse = '';
    hit('counter-battery: shell knocks a gun out', (D.stats.gunsDisabledBy.arty || 0) - nb);
  });
  // ---- fire missions: three at once on the board, the observer's assist, flash marks from three guns
  piece('fire missions', 150, streakOff(function* () {
    // (PT9 mockfix, 22 Dec) the round held on its tickets: at 32 players seed 7 the round ended inside it (the victim / rider respawned at
    // the base: "same pawn false ... at 5209 u", "new pawn"), which ends the mission and the hover by design
    yield* holdPiece('fire missions');
    const obs = [actor(2), actor(2), actor(2)].filter(Boolean);
    if (!obs.length) throw new Error('no T walker');
    const spots = [{ x: -1500, y: 600 }, { x: -1200, y: -400 }, { x: -900, y: 1300 }];
    obs.forEach((o, i) => { o.god = true; asInf(o); putAt(o, spots[i]); lookAt(o, { x: spots[i].x + 1500, y: spots[i].y - 200, z: 40 }); o.hold = IN.USE; });
    yield until(() => obs.every((o) => D.missions[2].some((m) => m.owner === o.slot)), 'the fire missions', 6);
    obs.forEach((o) => { o.hold = 0; });
    hit('fire missions at once', D.missions[2].length);
    const m = D.missions[2].find((x) => x.owner === obs[0].slot);
    // (24 Dec) the piece can wait 50 s for a free sight and a free gun, longer than a mission lives: then no assist was due and the test blamed the script
    m.until = Math.max(m.until || 0, time + 120);
    // a T soldier sits at a gun's sight (overhaul 4: any soldier, at the gun): every mission has its marker
    const cm = actor(2);
    if (cm) {
      cm.god = true;
      // (mockfix review, 22 Dec) not a gun another set piece holds (x.testUse): the counter-battery piece's target is shelled on purpose and
      // kept in action only while that round flies (64 600 humans=32 seed 41: the soldier sat down at it, prompt "HOLD E  REPAIR", t 155)
      yield until(() => D.guns[2].some((x) => !x.testUse && x.aimer < 0 && time >= x.disabledUntil), 'a T gun sight to be free', 30);
      let g = null;
      for (let k = 0; k < 4 && !P(cm).board; k++) {        // (a crew driver may sit down at it in between: he is asked to leave, or another gun)
        g = D.guns[2].find((x) => !x.testUse && x.aimer < 0 && time >= x.disabledUntil) || D.guns[2].find((x) => !x.testUse && time >= x.disabledUntil && ctls[x.aimer] && !ctls[x.aimer].stunt);
        if (!g) { yield 1; continue; }
        // a crew driver at it is held still (his driver would sit him down again at once) and asked to leave
        if (g.aimer >= 0 && ctls[g.aimer] && !ctls[g.aimer].stunt) { const q = ctls[g.aimer]; q.stunt = curPiece.name; q.q = []; q.hold = 0; curPiece.actors.push(q); press(q, IN.USE); yield 0.3; }
        putAt(cm, g.seat.pos); yield 0.1; press(cm, IN.USE); yield 0.2;
      }
      if (!P(cm).board) throw new Error('the soldier did not get the sight (prompt "' + textOf(cm.slot, 'mv_prompt_text') + '") ' + JSON.stringify({ g: g && g.tag, aimer: g && g.aimer, dep: P(cm).deployed, hp: cm.pawn.hp, ld: g && g.loaded.length }));
      const sg = D.guns[2][P(cm).crew];      // (PT9 mockfix: for the message below)
      yield 0.3;
      const n = ['mv_msn0', 'mv_msn1', 'mv_msn2'].filter((id) => shows(cm.slot, id, 'on')).length;
      if (n < Math.min(3, D.missions[2].length)) throw new Error('the board shows ' + n + ' of ' + D.missions[2].length + ' fire missions');
      press(cm, IN.RELOAD); yield 0.2;
      if (!['mv_msn0', 'mv_msn1', 'mv_msn2'].some((id) => shows(cm.slot, id, 'sel'))) throw new Error('R did not select a fire mission (at the sight ' + !!P(cm).board + ', gun ' + (sg ? sg.tag + ' out ' + (sg.disabledUntil - time).toFixed(1) : '?') + ', missions ' + D.missions[2].length + ', msnSel ' + P(cm).msnSel + ', rounds ' + D.stats.rounds + ', over ' + D.game.over + ')');
      hit('board: missions shown and cycled', n);
      press(cm, IN.USE); yield 0.2; cm.god = false;
    }
    // (22 Dec, 32 420 humans=16) every CT human may be aboard or at a gun: then a bot on foot, as in the observer's piece
    const vic = need(actor(3) || everyone().find((c) => c.bot && c.team === 3 && !c.stunt && alive(c) && P(c) && P(c).deployed && !P(c).heli && P(c).mount < 0 && !P(c).aiRole), 'CT walker'); putAt(vic, { x: m.x, y: m.y, z: m.z }); vic.pawn.hp = 100; P(vic).protectUntil = 0; const pawn0 = vic.pawn;
    const crewman = humans(2).find((c) => P(c) && jobOf(c) === 'crew');
    const n0 = D.stats.foAssists, merit0 = P(obs[0]).merit;
    // (PT9 mockfix, 22 Dec) the victim is kept alive until this gun has fired: he stands on the mark, and another round landing there
    // during the lay killed him first (seed 7: a shell hit and two deaths in the 0.9 s of gunFire, so no kill on this mission to credit)
    vic.god = true;
    yield* gunFire(2, 'rocket', { x: m.x, y: m.y, z: m.z }, m.id, crewman ? crewman.slot : -1);
    vic.god = false; vic.pawn.hp = 100;
    const tA = time, fg = D.guns[2].find((x) => x.mission === m.id);
    yield until(() => { if (vic.pawn === pawn0 && vic.pawn.hp > 0) { putAt(vic, { x: m.x, y: m.y, z: m.z }); P(vic).protectUntil = 0; } return (D.stats.foAssists > n0 && P(obs[0]).merit > merit0) || time - tA > 19.5; }, 'the observer\'s assist', 20);
    if (!(D.stats.foAssists > n0 && P(obs[0]).merit > merit0)) throw new Error('no observer\'s assist in 19.5 s (victim same pawn ' + (vic.pawn === pawn0) + ' hp ' + vic.pawn.hp + ' at ' + Math.round(d2(vic.pawn.pos, m)) + ' u, god ' + vic.god + ', stunt ' + vic.stunt + ', mission kept ' + D.missions[2].includes(m) + ' streak ' + m.streak + ' splash ' + (time - m.splashAt).toFixed(1) + ' s ago, until in ' + (m.until - time).toFixed(1) + ', gun ' + (fg ? fg.tag + ' out ' + (fg.disabledUntil - time).toFixed(1) + ' impacts ' + JSON.stringify(fg.impacts.slice(0, 3).map((q) => Math.round(d2(q, m)))) : 'none') + ', foAssists ' + (D.stats.foAssists - n0) + ', merit ' + (P(obs[0]).merit - merit0) + ', killsBy.arty ' + D.stats.killsBy.arty + ')');   // (overhaul 4: soldiers at the sights shell missions too: wait for this observer's own credit)
    if (P(obs[0]).merit <= merit0) throw new Error('no merit for the observer');
    hit('FO assist credit', D.stats.foAssists - n0);
    // the CT guns fire: a flash mark each for the T board (overhaul 4 integration: two CT guns now; a knocked-out one is put right first)
    const f0 = D.stats.flashes; let nf = 0;
    for (const g of D.guns[3]) { g.disabledUntil = 0; try { yield* gunFire(3, 'he', { x: 5200, y: 4200, z: 40 }, undefined, -1, g); nf++; } catch (e) { /* a crew driver was using it */ } }
    yield until(() => D.stats.flashes >= f0 + Math.max(1, Math.min(2, nf)), 'a flash mark per CT gun fired (' + nf + ')', 10);
    hit('flash marks', D.stats.flashes - f0);
  }));
  // ---- (21 Dec) the fire mission killstreak (CONFIG.ARTY.STREAK) and the PILOT switch rule (CONFIG.PILOT_SWITCH)
  piece('fire mission killstreak', 250, function* () {
    yield* holdPiece('fire mission killstreak');
    const S = CONFIG.ARTY.STREAK;
    if (!S || !S.ON) throw new Error('CONFIG.ARTY.STREAK is off');
    const a = need(actor(2), 'T walker'), pr = P(a); a.god = true;
    pr.msnTok = 0; pr.msnStreak = 0; asInf(a);
    const spot = { x: -1500, y: 600 }, aim = { x: 0, y: 400, z: 40 };
    const holdE = function* () { putAt(a, spot); lookAt(a, aim); a.hold = IN.USE; yield CONFIG.ABILITY.HOLD + 0.6; a.hold = 0; yield 0.2; };
    // no token: no mission, the count once a life
    // (mockfix review, 22 Dec) a mission he called earlier with a token he had earned (still on the board) is not this hold's: only one
    // called from here counts (streakgift=0 seed 17)
    for (let k = 0; k < 60 && D.missions[2].some((m) => m.owner === a.slot && !(m.splashAt && time - m.splashAt > 3)); k++) yield 0.5;      // (its "SPLASH" would stand over the answer looked for here)
    const tN = time;
    yield* holdE();
    if (D.missions[2].some((m) => m.owner === a.slot && m.at >= tN)) throw new Error('a fire mission without a token');
    if (!/FIRE MISSION: 0\/5 KILLS/.test(textOf(a.slot, 'mv_toast_text'))) throw new Error('no "FIRE MISSION: 0/5 KILLS" toast: "' + textOf(a.slot, 'mv_toast_text') + '"');
    hit('killstreak: no fire mission without a token');
    // earned by 5 real kills (OnPlayerKill), not by 4; artillery and helicopter kills do not count
    // (mockfix review, 22 Dec) and not a man hit by a shell or a helicopter in the last 0.6 s: by the 22 Dec rule (90_main OnPlayerKill) a
    // kill with no script damage source inside 0.5 s of such a hit is that hit's kill, and the test's TakeDamage carries none (streakgift=0
    // seed 11: 'after 4 kills: streak 3' in a busy run)
    const victims = () => everyone().filter((c) => c.team === 3 && !c.stunt && !c.god && alive(c) && P(c) && P(c).deployed && !P(c).heli && P(c).mount < 0 && !P(c).board && !(P(c).lastHit && time - P(c).lastHit.at <= 0.6));
    // (22 Dec review) a shell's kill reported after TakeDamage returned (dmgSrc empty, CS2's order not confirmed): the victim's last
    // hit says "arty" (markHeliHit records it) and OnPlayerKill does not count it as the caller's rifle kill
    { yield until(() => victims().length > 0, 'a CT soldier for the late arty kill', 40);
      const v = victims()[0]; P(v).protectUntil = 0; D.fn.markHeliHit(v.pawn, 'arty');
      if (!P(v).lastHit || P(v).lastHit.src !== 'arty') throw new Error('markHeliHit did not record an artillery hit');
      v.pawn.TakeDamage({ damage: 500, damageTypes: DT.BULLET, attacker: a.pawn }); yield 0.1;
      if (pr.msnStreak !== 0) throw new Error('a late-reported artillery kill counted toward the streak (' + pr.msnStreak + ')');
      hit('killstreak: a late-reported artillery kill not counted'); }
    for (let k = 1; k <= 5; k++) {
      yield until(() => victims().length > 0, 'a CT soldier to kill (' + k + ')', 40);
      const v = victims()[0]; P(v).protectUntil = 0;
      v.pawn.TakeDamage({ damage: 500, damageTypes: DT.BULLET, attacker: a.pawn }); yield 0.1;
      if (k === 4 && (pr.msnTok !== 0 || pr.msnStreak !== 4)) throw new Error('after 4 kills: token ' + pr.msnTok + ', streak ' + pr.msnStreak + ' (victim ' + v.slot + ' alive ' + alive(v) + ', base kills ' + (D.stats.baseKills || 0) + ')');
      if (k === 1) { const s0 = pr.msnStreak; D.fn.msnStreak(pr, undefined, 'arty'); D.fn.msnStreak(pr, undefined, 'heligun'); D.fn.msnStreak(pr, undefined, 'helirocket'); if (pr.msnStreak !== s0) throw new Error('an artillery / helicopter kill counted toward the streak'); }
    }
    if (pr.msnTok !== 1) throw new Error('5 kills gave no token (token ' + pr.msnTok + ', streak ' + pr.msnStreak + ')');
    hit('killstreak: token earned at 5 kills, not at 4; arty / heli kills not counted');
    // the streak (not the token) ends with his death
    pr.msnStreak = 3; a.god = false; pr.protectUntil = 0;
    a.pawn.TakeDamage({ damage: 500, damageTypes: DT.BULLET, attacker: need(enemyOf(2), 'a CT soldier').pawn }); yield 0.2;
    if (pr.msnStreak !== 0) throw new Error('the streak survived his death (' + pr.msnStreak + ')');
    if (pr.msnTok !== 1) throw new Error('the token did not survive his death (' + pr.msnTok + ')');
    hit('killstreak: streak reset by death, token kept');
    yield until(() => alive(a) && P(a).deployed, 'the redeploy', redeployWait() + 20);
    a.god = true;
    // (PT9 mockfix, 22 Dec) the T crew and observer drivers stand down from here: the salvo is the script's alone (a crew driver at a
    // sight shelled the mark too and kept the ring up, m32 seed 11, which is by design: see the ring check), and a driver holding E
    // at a gun the test knocks out below finishes a legal 6 s repair (40_arty tickBattery) inside the next step (m32p seed 7: "guns
    // out -291.1/35.5/35.5"; m64 seed 23: an observer driver repaired t_1 and called his own gifted streak mission on it)
    for (const c of humans(2)) if (!c.stunt && (jobOf(c) === 'crew' || jobOf(c) === 'observer')) { c.stunt = curPiece.name; c.q = []; c.hold = 0; curPiece.actors.push(c); if (P(c) && P(c).holdKind === 'repair') { P(c).holdKind = ''; P(c).holdT = 0; } }
    // the token used: a scripted salvo from the guns, whether or not anyone crews them; the ring goes MARK_AFTER s after the last impact
    for (const g of D.guns[2]) g.disabledUntil = 0;
    const r0 = D.stats.streakRounds || 0;
    yield* holdE();
    const m = D.missions[2].find((x) => x.owner === a.slot);
    if (!m || !m.streak) throw new Error('the token gave no streak mission (toast "' + textOf(a.slot, 'mv_toast_text') + '")');
    if (pr.msnTok !== 0) throw new Error('the token was not used');
    const mk = world.get(D.fn.markerName(m));
    if (!mk || mk.pos.z < PARK_Z + 100) throw new Error('the ring is not on the ground');
    yield until(() => (D.stats.streakRounds || 0) > r0, 'the first salvo round', S.WARN + 2);
    yield until(() => !D.streakOrders.some((o) => o.m === m) && !D.shells.some((s) => s.mission === m.id), 'the last salvo round to land', 30);
    let tLast = time; const fired = D.stats.streakRounds - r0;
    if (fired < 2) throw new Error('the salvo fired ' + fired + ' rounds');
    if (m.parked || mk.pos.z < PARK_Z + 100) throw new Error('the ring went before the last impact');
    // (PT9 mockfix, 22 Dec) a T crew driver at a sight may shell the streak mission too once it is on the board (seed 11: two rounds a
    // gun, 3-4 s after the salvo); by design the ring lives MARK_AFTER s past the LAST impact on it (40_arty queueShell), crew rounds
    // included: the clock restarts at each such impact, and the ring must not go while one is still in the air
    let early = '';
    yield until(() => { const air = D.shells.filter((q) => q.mission === m.id); if (air.length) { if (mk.pos.z < PARK_Z + 100 && !early) early = air.length + ' round(s) still in the air, firer ' + air.map((q) => q.firer).join(); tLast = time; return false; }
      return mk.pos.z < PARK_Z + 100 || time - tLast > S.MARK_AFTER + 0.4; }, 'the ring to go', 30);
    if (early) throw new Error('the ring went before the last impact on it (' + early + ')');
    if (!(mk.pos.z < PARK_Z + 100)) { const other = D.missions[2].concat(D.missions[3]).filter((q) => q !== m && D.fn.markerName(q) === D.fn.markerName(m));
      throw new Error('the ring did not go ' + (time - tLast).toFixed(2) + ' s after the last impact (mission parked ' + m.parked + ', kept ' + D.missions[2].includes(m) + ', markUntil in ' + (m.markUntil - time).toFixed(2) + ', lastT ' + (m.lastT - time).toFixed(2) + ', fired ' + m.fired + ', shells now ' + JSON.stringify(D.shells.filter((q) => q.mission === m.id).map((q) => [q.g && q.g.tag, q.firer, ctls[q.firer] ? (ctls[q.firer].bot ? 'bot' : jobOf(ctls[q.firer])) : '-', +(q.t - time).toFixed(2)])) + ', other live missions on ' + D.fn.markerName(m) + ': ' + other.map((q) => 'owner ' + q.owner + (q.streak ? ' streak' : '') + ' at t ' + q.at.toFixed(1) + ' parked ' + q.parked).join('; ') + ')'); }
    if (time - tLast > S.MARK_AFTER + 0.1) throw new Error('the ring went ' + (time - tLast).toFixed(2) + ' s after the last impact (MARK_AFTER ' + S.MARK_AFTER + ')');
    for (let i = 1; i <= 10; i++) { const e = world.get('mv_marker_' + i), owner = D.missions[2].concat(D.missions[3]).find((q) => D.fn.markerName(q) === 'mv_marker_' + i && !q.parked); if (e && !owner && e.pos.z > PARK_Z + 100) throw new Error('mv_marker_' + i + ' left in the world with no live mark'); }
    hit('killstreak: salvo fired by itself, ring gone ' + S.MARK_AFTER + ' s after the last impact', fired);
    const rep0 = D.stats.repairs;
    // every gun knocked out before the salvo: the token comes back
    pr.msnTok = 1; for (const g of D.guns[2]) { g.disabledUntil = 0; g.graceUntil = time + 6; }      // (24 Dec: the other side had silenced the battery: no mission then, by design)
    yield* holdE();
    const m2 = D.missions[2].find((x) => x.owner === a.slot && x !== m);
    if (!m2) throw new Error('no second streak mission (T missions ' + D.missions[2].map((x) => x.owner + (x.streak ? 's' : '')).join() + ', his toast "' + textOf(a.slot, 'mv_toast_text') + '", hp ' + a.pawn.hp + ', deployed ' + P(a).deployed + ', token ' + pr.msnTok + ')');
    for (const g of D.guns[2]) { g.graceUntil = 0; D.fn.disableGun(g, -1, 'arty'); }
    yield until(() => pr.msnTok === 1, 'the token back after the battery was silenced', S.WARN + 3);
    if (D.missions[2].includes(m2)) throw new Error('the refunded mission was kept');
    hit('killstreak: token refunded when the battery is silenced');
    // the battery out: holding E keeps the token (out again now: a crew driver may have repaired one meanwhile)
    for (const g of D.guns[2]) g.disabledUntil = Math.max(g.disabledUntil, time + 20);
    const sm0 = D.stats.streakMissions || 0, tE = time;
    // (PT9 mockfix, 22 Dec) the refusal toast is watched through the hold, not read once after it: another toast can follow it at once
    // (seed 23: "HELICOPTER DESTROYED" for a kill of his landing 0.5 s after the refusal)
    let silencedSeen = false;
    { putAt(a, spot); lookAt(a, aim); a.hold = IN.USE; const tH = time;
      while (time - tH < CONFIG.ABILITY.HOLD + 0.8) { if (/MISSION RETURNED/.test(textOf(a.slot, 'mv_toast_text') || '')) silencedSeen = true; if (time - tH >= CONFIG.ABILITY.HOLD + 0.6) a.hold = 0; yield 1 / 64; }
      a.hold = 0; }
    // (PT9 mockfix) his own call is judged, not the side's count: any other T player's mission would move stats.streakMissions
    if (pr.msnTok !== 1 || D.missions[2].some((x) => x.owner === a.slot && x.at >= tE) || !silencedSeen) throw new Error('a mission was called with every gun out (token ' + pr.msnTok + ', silenced toast seen ' + silencedSeen + ', toast "' + textOf(a.slot, 'mv_toast_text') + '", guns out ' + D.guns[2].map((g) => (g.disabledUntil - time).toFixed(1)).join('/') + ', repairs since ' + (D.stats.repairs - rep0) + ' by ' + JSON.stringify(everyone().filter((c) => c.team === 2 && P(c) && P(c).holdKind === 'done').map((c) => [c.slot, c.bot ? 'bot' : jobOf(c), c.stunt || ''])) + ', streak missions since ' + ((D.stats.streakMissions || 0) - sm0) + ' by ' + JSON.stringify(D.missions[2].filter((x) => x.streak).map((x) => [x.owner, +(x.at - time).toFixed(1)])) + ')');
    for (const g of D.guns[2]) g.disabledUntil = 0;
    pr.msnTok = 0;
    hit('killstreak: battery out, token kept');
  });
  piece('pilot switch: at the pad or when dead', 300, function* () {
    // (mockfix review, 22 Dec) the round held on its tickets: a new round ends the PILOT seat bought while dead, by design (streakgift=0
    // padhop=0 seed 41: rounds 1 -> 2 before the redeploy, deployed as rifleman)
    yield* holdPiece('pilot switch');
    const C = CONFIG.GAME.CLASSES.pilot, keep = C.max;
    // (PT9 mockfix, 22 Dec) a walker who already holds a PILOT seat, bought or earned by a capture, is not the man this piece gives one to
    const noSeat = (x) => D.fn.classLocked(P(x), 'pilot');
    yield until(() => { const w = humans(3).find((x) => canAct(x) && noSeat(x)); return !!w && D.fn.airframeOpen(P(w)); }, 'a CT walker and a free CT airframe', 120);
    const a = need(actor(3, noSeat), 'CT walker'), pr = P(a); a.god = true;
    // with the plugin he has the points and buys the seat, without one he has earned it (its last life): either way he may be PILOT, and only
    // where the class may be taken. held / left: the seat he has now, his points
    const eco = D.fn.armoryOpen(), held = () => !D.fn.classLocked(pr, 'pilot'), left = () => (eco ? pr.rq : pr.seatLives);
    if (pr.cls === 'pilot') throw new Error('the walker is a PILOT already');
    const pad = D.fn.padPosOf(3, 1), b = L.ct.centre, dx = pad.x - b[0], dy = pad.y - b[1], dl = Math.max(1, Math.hypot(dx, dy));
    const at = (r) => ({ x: pad.x + dx / dl * r, y: pad.y + dy / dl * r, z: pad.z });      // outward from the base: away from the other pads
    const give = () => { if (eco) plugin.setPoints(a.slot, Math.max(pr.rq, D.fn.costOf('pilot'))); else pr.seatLives = 1; };
    C.max = 99;
    try {
      // alive, 701 u from the pad: refused, nothing charged, class kept, not moved
      give(); putAt(a, at(701)); pr.lastCombat = -99; yield 0.1;
      if (D.fn.nearOwnPad(3, a.pawn.pos)) throw new Error('701 u from pad 1 is near another pad');
      const rq0 = left(), p0 = { ...a.pawn.pos };
      hooks.chat({ player: a, text: '!pilot', team: a.team }); const said = wantText(a, 'mv_toast_text'); yield 0.3;
      if (pr.cls === 'pilot' || held() === eco || left() !== rq0 || d2(a.pawn.pos, p0) > 20) throw new Error('!pilot 701 u from the pad: cls ' + pr.cls + ', points or lives ' + rq0 + ' -> ' + left() + ', moved ' + d2(a.pawn.pos, p0).toFixed(0));
      if (!/AT YOUR PAD/.test(said)) throw new Error('no helipad refusal: "' + said + '"');
      hooks.chat({ player: a, text: '!armory pilot', team: a.team }); yield 0.3;
      if (pr.cls === 'pilot' || held() === eco || left() !== rq0) throw new Error('the armory sold the seat 701 u from the pad');
      hit('pilot switch: refused alive 701 u from the pad, nothing charged');
      // (22 Dec review) aboard a helicopter in the air over the pad: refused (the class would wait for a deploy his death ends)
      { const stub = { IsAlive: () => true, GetAbsOrigin: () => ({ x: pad.x, y: pad.y, z: pad.z + 50 }) }, fake = { bot: false, deployed: true, team: 3, lastCombat: -99, unlocks: new Set(), seatLives: 1 };
        if (D.fn.pilotGate({ ...fake, heli: { landed: false } }, stub) === '') throw new Error('pilotGate let a man in a flying helicopter take PILOT');
        if (D.fn.pilotGate({ ...fake, heli: { landed: true } }, stub) !== '' || D.fn.pilotGate({ ...fake, heli: null }, stub) !== '') throw new Error('pilotGate refused a man on the pad');
        hit('pilot switch: refused in a flying helicopter, allowed landed at the pad'); }
      // 699 u, under fire: refused
      putAt(a, at(699)); yield 0.1;
      if (!D.fn.nearOwnPad(3, a.pawn.pos)) throw new Error('699 u from pad 1 is not near it (z ' + a.pawn.pos.z.toFixed(0) + ' pad ' + pad.z.toFixed(0) + ')');
      pr.lastCombat = time;
      hooks.chat({ player: a, text: '!pilot', team: a.team }); const said2 = wantText(a, 'mv_toast_text'); yield 0.3;
      if (pr.cls === 'pilot' || left() !== rq0 || !/IN COMBAT/.test(said2)) throw new Error('!pilot under fire at the pad: cls ' + pr.cls + ', toast "' + said2 + '"');
      // 699 u, not under fire: PILOT at once, at the pad
      pr.lastCombat = -99; const dep0 = pr.deployedAt;
      hooks.chat({ player: a, text: '!pilot', team: a.team }); yield 0.5;
      if (pr.cls !== 'pilot' || !held() || left() !== (eco ? rq0 - D.fn.costOf('pilot') : 1)) throw new Error('!pilot 699 u from the pad: cls ' + pr.cls + ', unlocks ' + [...pr.unlocks].join('/') + ', srv ' + D.srv.on + ', points or lives ' + rq0 + ' -> ' + left() + ', toast "' + textOf(a.slot, 'mv_toast_text') + '", CT airframes ' + heliOwners(3));
      if (pr.deployedAt === dep0) throw new Error('!pilot at the pad did not redeploy him');
      hit('pilot switch: accepted alive 699 u from the pad, redeployed');
      // dead: the class is set now and applies at the next deploy, at the pad (the death has already happened: the seat is kept)
      a.god = false; pr.protectUntil = 0;
      a.pawn.TakeDamage({ damage: 500, damageTypes: DT.BULLET, attacker: need(enemyOf(3), 'a T soldier').pawn }); yield 0.3;
      if (pr.cls === 'pilot' || held()) throw new Error('the seat outlived his life');
      give(); const rq1 = left(), rdD = D.stats.rounds;
      hooks.chat({ player: a, text: '!pilot', team: a.team }); yield 0.3;
      if (pr.cls !== 'pilot' || !held() || left() !== (eco ? rq1 - D.fn.costOf('pilot') : 1)) throw new Error('!pilot while dead: cls ' + pr.cls + ', points or lives ' + rq1 + ' -> ' + left());
      yield until(() => alive(a) && P(a).deployed, 'the redeploy', redeployWait() + 20);
      let near = false; for (let n = 1; n <= padsOf(3); n++) { const q = D.fn.padPosOf(3, n); if (q && d2(q, a.pawn.pos) < 500) near = true; }
      if (pr.cls !== 'pilot' || !near) throw new Error('!pilot while dead: deployed as ' + pr.cls + ' ' + (near ? 'at' : 'away from') + ' a pad (toast "' + textOf(a.slot, 'mv_toast_text') + '", rounds ' + rdD + ' -> ' + D.stats.rounds + ', CT airframes ' + heliOwners(3) + ')');
      hit('pilot switch: accepted while dead, PILOT at the pad on respawn');
    } finally { C.max = keep; }
    // back to infantry: his seat ends with this life
    a.god = false; pr.protectUntil = 0; a.pawn.TakeDamage({ damage: 500, damageTypes: DT.BULLET, attacker: need(enemyOf(3), 'a T soldier').pawn }); yield 0.3;
  });
  // ---- flight envelope: ceiling, the soft wall, a hard landing, a crash, the wreck, the new helicopter's guard
  // (ov5 fix pass: root cause of m64's "the wreck to be cleared": at 64 players the 30 mock tickets ran out inside the 40-s wreck wait;
  // the round restart re-creates the map entities and the airframes, so the piece watched a stale wreck. The round is held on its
  // tickets while the wreck and the new airframe are timed; a restart that still comes is reported as one.)
  // (PT9 mockfix, 22 Dec) the PT9 layout has 2 pads a side (3 before), so with the mock's PER_SIDE 3 both CT airframes are live and both
  // go to the two CT pilot drivers (humans 0 and 6) by t 24: no airframe is free or flown by another human any more. Then the piece
  // borrows a pilot driver's airframe that is still on the ground (he becomes the piece's actor); a test-roster change, not a game rule.
  const envelopeHeli = () => D.helis[3].find((x) => ctls[x.owner] && !ctls[x.owner].bot && jobOf(ctls[x.owner]) !== 'pilot')
    || D.helis[3].find((x) => ctls[x.owner] && !ctls[x.owner].bot && !ctls[x.owner].stunt && x.state === 'parked' && x.landed);
  const holdRound = () => { if (!D.game.over) for (const t of [2, 3]) D.game.tickets[t] = Math.max(D.game.tickets[t], 10); };
  piece('flight envelope', 24, function* () {
    yield* holdPiece('flight envelope');
    if (SIMON()) { yield* flightEnvelopeSim(); return; }
    const H = CONFIG.HELI, AIR = L.map.air;
    let h = D.helis[3].find((x) => x.owner < 0), f;
    if (h) { f = need(actor(3), 'CT walker'); putAt(f, baseSpot(3, 2)); yield 0.1; say(f, '!air'); yield 0.3; }
    else {
      h = need(envelopeHeli(), 'a CT helicopter no pilot driver flies, or a pilot driver\'s on the ground');
      f = ctls[h.owner]; f.stunt = curPiece.name; f.q = []; f.hold = 0; curPiece.actors.push(f);
    }
    f.god = true;
    yield* pilotSeat(f, (hh) => hh.state === 'parked', 'the pilot seat', 70);
    h = P(f).heli; h.hp = H.HEALTH; h.rockets = h.M.ROCKETS; h.msl = 0; h.guardUntil = time + 400;      // (overhaul 4 integration: guarded from the pad (m64 lost one at take-off); 4 a visit, a bot may have spent them; no missiles, so a LOCK on an airframe in view cannot take MOUSE1 from the rockets)
    const dead = () => { if (h.state === 'dead' || h.state === 'crashing') throw new Error('the helicopter was lost (' + h.warn + ', last hit by ' + h.lastSrc + ')'); };
    f.pawn.eye = { pitch: 0, yaw: h.yaw, roll: 0 }; f.hold = IN.JUMP;
    yield until(() => !h.landed && h.alt > 300, 'take-off', 12);
    h.guardUntil = time + 400;                       // nothing else shoots it during the test
    // rockets: a pair at a man on the ground ahead
    f.hold = 0;
    // (PT9 mockfix, 22 Dec) the PT9 tune (faster spool and climb) carries the climb on to ~840 u (was ~500): from there the 25-deg line
    // reaches the valley floor ~3,000 u out, where gravity and the pod spread put every rocket 300 u short (12 fired, none within the
    // blast). The piece settles it back to the old ~500 u first, so the pass is the one the piece was written for
    yield until(() => { dead(); f.hold = h.alt > 560 ? IN.DUCK : 0; return h.alt <= 560 && Math.abs(h.vel.z) < 60; }, 'the rocket-pass height (560 u)', 20);
    f.hold = 0;
    const tgt = need(actor(2), 'T walker'); P(tgt).protectUntil = 0;
    // (overhaul 6 final fix) the man stands off the CT-hill outcrops: 900 u along the pad's heading put him on top of one (700 u up), out of
    // the pods' depression; the heading is turned in 30-deg steps until the spot and the 1,800 u past it are clear of them
    const offOc = (a_) => [0.5, 1, 1.5, 2].every((m_) => (L.outcrops || []).every((o) => Math.hypot(h.pos.x + Math.cos(a_) * 900 * m_ - o.x, h.pos.y + Math.sin(a_) * 900 * m_ - o.y) > o.r + 250));
    let ry = h.pad.yaw * Math.PI / 180;
    for (let k_ = 1; k_ < 12 && !offOc(ry); k_++) ry = (h.pad.yaw + 30 * Math.ceil(k_ / 2) * (k_ % 2 ? 1 : -1)) * Math.PI / 180;
    const spot = { x: h.pos.x + Math.cos(ry) * 900, y: h.pos.y + Math.sin(ry) * 900 }; spot.z = ground(spot.x, spot.y);
    const kr0 = D.stats.killsBy.helirocket || 0, tp = tgt.pawn;
    yield until(() => { if (tgt.pawn === tp && tp.hp > 0) { putAt(tgt, spot); P(tgt).protectUntil = 0; } f.pawn.eye = { pitch: Math.atan2(h.pos.z + CONFIG.HELI.CAM.UP - spot.z, d2(h.pos, spot)) * 180 / Math.PI, yaw: yawTo(h.pos, spot), roll: 0 };
      // (overhaul 4 integration: 4 rockets now, so they go only once the climb has died away (fired in the climb they flew over the man),
      // and the man stands where the line of sight is inside the pods' 35-deg depression (from 800 u up, 900 u ahead was too steep))
      if (!spot.set && Math.abs(h.vel.z) < 40) {
        // (PT9 mockfix, 22 Dec) the 25-deg distance is worked out again for the ground AT the new spot: it was taken from the old spot's
        // height, and with the PT9 tune's higher climb (alt 840 off the CT hill, was ~500) the new spot fell off the hill into the valley
        // (z 620 -> 79), so the line to it was 38 deg down, past the pods' 35-deg depression: 12 rockets flew over the man
        const ya = yawTo(h.pos, spot) * Math.PI / 180; let dd = 900;
        for (let it = 0; it < 6; it++) { const sx = h.pos.x + Math.cos(ya) * dd, sy = h.pos.y + Math.sin(ya) * dd, up = h.pos.z + CONFIG.HELI.CAM.UP - ground(sx, sy); dd = Math.max(dd, 900, up / Math.tan(25 * Math.PI / 180)); }
        spot.x = h.pos.x + Math.cos(ya) * dd; spot.y = h.pos.y + Math.sin(ya) * dd; spot.z = ground(spot.x, spot.y); spot.set = true;
      }
      if ((D.rockets || []).some((r) => r.slot === f.slot && Math.hypot(r.pos.x - tgt.pawn.pos.x, r.pos.y - tgt.pawn.pos.y, r.pos.z - tgt.pawn.pos.z) < 400)) spot.near = time;
      f.hold = spot.set && Math.abs(wrap(h.yaw - yawTo(h.pos, spot))) < 4 ? IN.ATTACK : 0;
      // (overhaul 4 fix pass: the pods scatter now (ROCKET.SPREAD_MIN), so 4 rockets can all land beyond the small blast: the pods are
      // refilled up to twice once a volley has landed; the piece checks that rockets reach and hurt a man, not that every volley does)
      if (spot.set && h.rockets === 0 && (spot.refills || 0) < 2 && !(D.rockets || []).some((r) => r.slot === f.slot)) { h.rockets = h.M.ROCKETS; spot.refills = (spot.refills || 0) + 1; }
      if (process.env.MOCK_DBG && Math.round(time * 64) % 64 === 0) console.log('[dbg arcade rockets] t ' + time.toFixed(1) + ' yawErr ' + wrap(h.yaw - yawTo(h.pos, spot)).toFixed(1) + ' alt ' + Math.round(h.alt) + ' vz ' + Math.round(h.vel.z) + ' rockets ' + h.rockets + ' msl ' + h.msl + ' st ' + h.mslSt + ' tgt ' + JSON.stringify(tgt.pawn.pos) + ' hp ' + tp.hp + ' near ' + JSON.stringify(D.rockets ? D.rockets.map((r) => [Math.round(r.pos.x), Math.round(r.pos.y), Math.round(r.pos.z)]) : null));
      return (D.stats.killsBy.helirocket || 0) > kr0 || (spot.near && time - spot.near < 1 && (tgt.pawn !== tp || tp.hp < 100)); }, 'a rocket hit on the man (kill or wound)', 32);
    // (overhaul 4 integration: 4 rockets a visit, a kill only on a direct hit (skink52: hard to use against infantry); a wound counts)
    hit('helicopter rockets hit a man', Math.max(1, (D.stats.killsBy.helirocket || 0) - kr0));
    f.hold = IN.JUMP;
    const ceil0 = D.stats.softWall;
    yield until(() => { dead(); return h.warn === 'CEILING'; }, 'the ceiling warning', 25);
    yield 6; dead();
    if (h.pos.z > AIR[2] + H.BOUNDS.HARD) throw new Error('above the hard ceiling');
    hit('bounds: ceiling', D.stats.softWall - ceil0);
    f.hold = IN.FORWARD; f.pawn.eye = { pitch: 0, yaw: 0, roll: 0 };
    const w0 = D.stats.softWall;
    yield until(() => { dead(); return h.warn.startsWith('OUT OF BOUNDS'); }, 'the soft wall warning', 30);
    yield 12; dead();
    if (Math.abs(h.pos.x) > AIR[0] + H.BOUNDS.HARD || Math.abs(h.pos.y) > AIR[1] + H.BOUNDS.HARD) throw new Error('through the hard wall');
    hit('bounds: soft wall', D.stats.softWall - w0);
    // over flat ground, down, and onto it at about 300 u/s: a hard landing (damage, a bounce), not a wreck
    f.pawn.eye = { pitch: 0, yaw: 180, roll: 0 }; f.hold = IN.FORWARD;
    yield until(() => { dead(); return h.pos.x < AIR[0] - 1500; }, 'back inside', 20);
    f.hold = IN.DUCK; f.pawn.eye = { pitch: 0, yaw: h.yaw, roll: 0 };
    yield until(() => { dead(); return h.alt < 700 && h.speed < 120; }, 'down to 700', 30);
    let yaw = flatYaw(h, 2600);
    f.pawn.eye = { pitch: 0, yaw, roll: 0 }; f.hold = 0;
    yield until(() => Math.abs(wrap(h.yaw - yaw)) < 5, 'the turn', 8);
    const hl0 = D.stats.hardLandings, cl0 = D.stats.crashLandings;
    yield until(() => { dead(); f.hold = IN.DUCK | (h.speed < 300 ? IN.FORWARD : 0); return D.stats.hardLandings > hl0 || h.landed; }, 'a hard landing', 40);
    if (D.stats.hardLandings <= hl0) throw new Error('touched down at ' + Math.round(h.speed) + ' u/s without a hard landing');
    if (!(h.hp < H.HEALTH) || h.hp <= 0) throw new Error('a hard landing should cost airframe health (hp ' + h.hp + ')');
    hit('landing: hard (damage, bounce)', D.stats.hardLandings - hl0);
    // again, at full speed: destroyed
    f.hold = IN.JUMP; yield until(() => { dead(); return h.alt > 260; }, 'climb', 10);
    yaw = flatYaw(h, 3400); f.pawn.eye = { pitch: 0, yaw, roll: 0 }; f.hold = 0;
    yield until(() => Math.abs(wrap(h.yaw - yaw)) < 5, 'the turn', 8);
    yield until(() => { if (h.state === 'dead') return true; f.hold = IN.FORWARD | (h.speed > 780 ? IN.DUCK : h.alt < 200 ? IN.JUMP : 0); return false; }, 'the crash', 40);
    if (D.stats.crashLandings <= cl0) throw new Error('lost, but not by the crash landing rule');
    hit('landing: crash (destroyed)', D.stats.crashLandings - cl0);
    f.hold = 0; f.god = false;
    const wreck = world.get('mv_wreck_' + h.tag), tDead = time, rDead = D.stats.rounds, overDead = D.game.over;
    if (!(wreck.pos.z > PARK_Z + 500)) throw new Error('no wreck at the crash');
    // (ov5 fix pass: same limit, but a miss now says what the helicopter was doing instead of a bare timeout)
    yield until(() => { holdRound(); return wreck.pos.z < PARK_Z + 100 || time - tDead > H.WRECK_TIME + 3; }, 'the wreck to be cleared', H.WRECK_TIME + 5);
    if (!(wreck.pos.z < PARK_Z + 100)) throw new Error('the wreck was not cleared ' + (time - tDead).toFixed(1) + ' s after the crash (state ' + h.state + ', wreckOut ' + h.wreckOut + ', wreck z ' + Math.round(wreck.pos.z) + ', owner ' + h.owner + ', respawn in ' + (h.respawnAt - time).toFixed(1) + ', wreck due in ' + (h.wreckUntil - time).toFixed(1) + ', live object ' + D.helis[h.team].includes(h) + ', rounds ' + D.stats.rounds + ', crashed at t ' + tDead.toFixed(1) + ' in round ' + rDead + (overDead ? ' (already over)' : '') + ')');
    if (time - tDead < H.WRECK_TIME - 1) throw new Error('the wreck went after ' + (time - tDead).toFixed(0) + ' s, WRECK_TIME is ' + H.WRECK_TIME);
    hit('wreck lifetime', 1);
    yield until(() => { holdRound(); return h.state === 'parked'; }, 'the new helicopter', H.RESPAWN - H.WRECK_TIME + 4);
    const foe = need(enemyOf(3), 'an enemy'), g0 = D.stats.heliGuard;
    D.fn.damageHeli(h, 30, foe.slot, 'helirocket');
    if (h.hp < H.HEALTH || D.stats.heliGuard <= g0) throw new Error('a helicopter just rolled out was damaged');
    hit('pad guard (new helicopter)', D.stats.heliGuard - g0);
    yield H.SPAWN_GUARD + 0.3;
    D.fn.damageHeli(h, 30, foe.slot, 'helirocket');
    if (!(h.hp < H.HEALTH)) throw new Error('the pad guard never ends'); h.hp = H.HEALTH;
  });
  // the same envelope under the sim model (overhaul 1): keys a player would press, through simKeys; rockets fly along the nose, so the
  // rocket kill is a dive with the target where the CCIP says; hover hold (R) holds; ceiling and soft wall take the stick over
  function* flightEnvelopeSim() {
    const H = CONFIG.HELI, AIR = L.map.air;
    let h = D.helis[3].find((x) => x.owner < 0), f;
    if (h) { f = need(actor(3), 'CT walker'); putAt(f, baseSpot(3, 2)); yield 0.1; say(f, '!air'); yield 0.3; }
    else {
      h = need(envelopeHeli(), 'a CT helicopter no pilot driver flies, or a pilot driver\'s on the ground');
      f = ctls[h.owner]; f.stunt = curPiece.name; f.q = []; f.hold = 0; curPiece.actors.push(f);
    }
    f.god = true;
    yield* pilotSeat(f, (hh) => hh.state === 'parked', 'the pilot seat', 70);
    h = P(f).heli; h.hp = H.HEALTH; h.rockets = h.M.ROCKETS; h.msl = 0; h.guardUntil = time + 400;      // (overhaul 4 integration: guarded from the pad (m64 lost one at take-off); 4 a visit, a bot may have spent them; no missiles, so a LOCK on an airframe in view cannot take MOUSE1 from the rockets)
    const dead = () => { if (h.state === 'dead' || h.state === 'crashing') throw new Error('the helicopter was lost (' + h.warn + ', last hit by ' + h.lastSrc + ')'); };
    const fly = (want, opts) => { dead(); f.hold = simKeys(f, h, want, opts); };
    // (overhaul 2: one helicopter a side, on CT pad 1, whose pad heading looks into the firebase hill's trees: the test flies toward
    // the valley centre, and only takes a CCIP that lies on the ground, not in a canopy)
    const yaw0 = yawTo(h.pos, { x: 0, y: 0 });
    if (P(f).camKind !== 'cockpit' || f.pawn.cam.mode !== 2) throw new Error('the pilot does not start in the cockpit view (' + P(f).camKind + ')');
    // (mockfix review, 22 Dec) the pad re-arm, judged here: since the PT9 mockfix one pilot driver a side flies (two airframes), so the
    // drivers' own sorties no longer re-arm in every run (64 600 humans=32 seed 17: "pad re-arm (rockets)" 0). One rocket short on the
    // pad comes back in REARM_TIME / ROCKETS s (the game's own re-arm; the mock only takes the rocket off)
    if (h.landed && (h.pads || [h.pad.pos]).some((q) => d2(h.pos, q) < H.PAD_RADIUS)) {
      const ra0 = D.stats.padRearms; f.hold = 0; h.rockets = h.M.ROCKETS - 1; h.rearmAcc = 0;
      yield until(() => { dead(); return h.rockets >= h.M.ROCKETS || !h.landed; }, 'one rocket re-armed on the pad', (h.M.REARM_TIME || H.REARM_TIME) / h.M.ROCKETS + 4);
      if (h.rockets < h.M.ROCKETS || D.stats.padRearms <= ra0) throw new Error('no rocket re-armed on the pad (rockets ' + h.rockets + '/' + h.M.ROCKETS + ', landed ' + h.landed + ', padRearms ' + (D.stats.padRearms - ra0) + ')');
      hit('pad re-arm: one rocket back on the pad', D.stats.padRearms - ra0);
    } else hit('pad re-arm: not on a pad at the start (' + h.tag + '), judged by the drivers\' sorties');
    // take-off on the collective alone: SPACE held until it lifts, then a climb to 600
    f.pawn.eye = { pitch: 0, yaw: yaw0, roll: 0 }; f.hold = IN.JUMP;
    yield until(() => { dead(); return !h.landed; }, 'lift-off on the collective', 12);
    hit('sim: lift-off on the collective (' + Math.round(h.coll * 100) + ' %)');
    yield until(() => { fly({ vx: 0, vy: 0, vz: 250, yaw: yaw0 }); return h.alt > 600; }, 'the climb to 600', 20);
    h.guardUntil = time + 400;                       // nothing else shoots it during the test
    // hover hold: R, hands off for 8 s, it stays within 80 u
    f.hold = 0; press(f, IN.RELOAD); yield 0.2;
    if (!h.hold) throw new Error('R did not engage hover hold');
    const hp0 = { ...h.pos }; let drift = 0;
    for (let i = 0; i < 8 * 8; i++) { dead(); drift = Math.max(drift, Math.hypot(h.pos.x - hp0.x, h.pos.y - hp0.y, h.pos.z - hp0.z)); yield 0.125; }
    if (drift > 120) throw new Error('hover hold drifted ' + Math.round(drift) + ' u in 8 s');
    hit('sim: hover hold (R), 8 s hands off, drift ' + Math.round(drift) + ' u');
    press(f, IN.RELOAD); yield 0.2;
    // rockets: nose down, the CCIP on a man on the ground, a pair (rockets fly along the nose: the target goes where the CCIP is)
    // (PT9 mockfix, 22 Dec) the pass starts from 900 u, not the 600 of the hover test: the PT9 tune sinks faster in the 25-deg dive at
    // coll 0.35 (610 -> 204 u in 4 s from ct_2, the airframe the piece gets now that one pilot driver flies ct_1), so the dive reached the
    // 300 u pull-out after one rocket. And no rocket while pulling out: the CCIP then lies 5,000 u off (the next rockets went there)
    yield until(() => { fly({ vx: 0, vy: 0, vz: 250, yaw: yaw0 }); return h.alt > 900; }, 'the climb to 900 for the rocket pass', 20);
    const tgt = need(actor(2), 'T walker'); P(tgt).protectUntil = 0;
    const kr0 = D.stats.killsBy.helirocket || 0, tp = tgt.pawn, r0 = D.stats.rockets, hr0 = h.rockets;
    let spot = null, firedAt = 0, rkMan = null, manAt = null, ccipErr = 0; const rkSeen = new Map();
    yield until(() => {
      dead();
      if (!spot) {                                    // dive at 25 deg, collective low, until the CCIP sits 500..2200 u ahead on the ground
        f.hold = simKeys(f, h, { vx: 0, vy: 0, vz: 0, yaw: yaw0 }, { pitch: 25, coll: 0.35 });
        if (h.ccip && h.pitch > 18 && d2(h.ccip, h.pos) > 500 && d2(h.ccip, h.pos) < 2200 && h.alt > 250 && Math.abs(h.ccip.z - ground(h.ccip.x, h.ccip.y)) < 40) spot = { x: h.ccip.x, y: h.ccip.y, z: h.ccip.z };
        if (h.alt < 250) throw new Error('the dive reached ' + Math.round(h.alt) + ' u without a rocket CCIP on the ground');
      }
      // (PT9 mockfix, 22 Dec) the man stands where the rocket in the air will land (its own flight stepped ahead, the game's gravity), and
      // moves only once that one is down: the PT9 tune brakes the dive hard (523 -> 103 u/s in 0.5 s under the test's zero-speed hold), so
      // the CCIP taken a moment before a launch lay 110-210 u from where that rocket came down, past the 120 u blast (seed 11: 3 rockets,
      // none within it), and the man had been moved to the next CCIP before the first one landed. The worst CCIP error is reported
      for (const r of D.rockets || []) {
        if (r.slot !== f.slot || rkSeen.has(r)) continue;
        let q = { ...r.pos }, v = { ...r.vel }; const st = 1 / 64;
        for (let k = 0; k < 64 * 6; k++) { v = { x: v.x, y: v.y, z: v.z - (r.grav || 0) * st }; const n2 = { x: q.x + v.x * st, y: q.y + v.y * st, z: q.z + v.z * st }; if (n2.z <= ground(n2.x, n2.y)) { q = n2; break; } q = n2; }
        rkSeen.set(r, q); if (h.ccip) ccipErr = Math.max(ccipErr, Math.hypot(h.ccip.x - q.x, h.ccip.y - q.y));
      }
      if (!(rkMan && (D.rockets || []).includes(rkMan))) { rkMan = null; for (const [r, q] of rkSeen) if ((D.rockets || []).includes(r)) { rkMan = r; manAt = q; break; } }
      if (spot && tgt.pawn === tp && tp.hp > 0) { putAt(tgt, manAt || spot); P(tgt).protectUntil = 0; }
      if (process.env.MOCK_DBG && Math.round(time * 64) % 128 === 0) console.log('[dbg envelope] t ' + time.toFixed(1) + ' spot ' + JSON.stringify(spot) + ' fired ' + firedAt + ' alt ' + Math.round(h.alt) + ' pitch ' + Math.round(h.pitch) + ' ccip ' + JSON.stringify(h.ccip) + ' tgt hp ' + tp.hp + ' same ' + (tgt.pawn === tp) + ' god ' + tgt.god + ' stunt ' + tgt.stunt + ' rockets ' + h.rockets + ' heli ' + h.tag + ' ' + h.kind + ' pilot ' + f.slot + ' bot ' + f.bot);
      if (spot) {
        // (overhaul 4 fix pass: the pods scatter (ROCKET.SPREAD_MIN), so one rocket can land past the blast: the dive goes on, one rocket a
        // press with the man moved to the CCIP before each, until the pods are empty or it is down to 300 u; then the pull-out)
        if (!firedAt || (h.rockets > 0 && h.alt > 300 && h.rockets < hr0 && time - firedAt < 4 && h.pitch > 12 && !spot.out)) {
          if (h.rockets < (spot.rk == null ? hr0 : spot.rk) && h.ccip && Math.abs(h.ccip.z - ground(h.ccip.x, h.ccip.y)) < 40 && d2(h.ccip, h.pos) > 300) spot = { x: h.ccip.x, y: h.ccip.y, z: h.ccip.z, rk: h.rockets };   // the CCIP as the next rocket leaves
          f.hold = simKeys(f, h, { vx: 0, vy: 0, vz: 0, yaw: yaw0 }, { pitch: 25, coll: 0.35 }) | (Math.round(time * 64) % 32 < 16 ? IN.ATTACK : 0);
          if (h.rockets < hr0 && !firedAt) firedAt = time; }   // (overhaul 4 integration: this airframe's own count; stats.rockets also counts the bots')
        else { spot.out = true; f.hold = simKeys(f, h, { vx: 0, vy: 0, vz: 150, yaw: yaw0 }); }       // pull out (and stay out: PT9 mockfix)
      }
      return (D.stats.killsBy.helirocket || 0) > kr0 || tgt.pawn !== tp || tp.hp < 100;
    }, 'a rocket hit on the man (kill or wound)', 20);
    hit('helicopter rockets hit a man');          // (overhaul 4 integration: a kill only on a direct hit; a wound counts)
    // (mockfix review, 22 Dec) judged loosely: most of the 100-280 u is the pods' designed scatter (ROCKET.SPREAD_MIN 0.028 rad a
    // axis, stretched ~2.4x along the ground in a 25-deg dive): with cfg.HELI.ROCKET.SPREAD_MIN=0 the worst was 86-108 u (seeds 7 11 23).
    // Over 600 u means the pip itself is wrong (the pull-out CCIP lay 5,000 u off), not the scatter
    if (ccipErr > 600) throw new Error('sim: the CCIP at launch lay ' + Math.round(ccipErr) + ' u from where the rocket landed (scatter alone gives under ~300)');
    hit('sim: CCIP at launch vs the rocket\'s own impact, worst ' + Math.round(ccipErr) + ' u (under 600: scatter, ROCKET.SPREAD_MIN)');
    yield until(() => { fly({ vx: 0, vy: 0, vz: 250, yaw: yaw0 }); return h.alt > 500 && h.speed < 200; }, 'recovered from the dive', 20);
    // the ceiling: climb at full request until the warning, then 6 s more
    const ceil0 = D.stats.softWall;
    yield until(() => { fly({ vx: 0, vy: 0, vz: 600, yaw: yaw0 }); return h.warn === 'CEILING'; }, 'the ceiling warning', 40);
    for (let i = 0; i < 6 * 4; i++) { fly({ vx: 0, vy: 0, vz: 600, yaw: yaw0 }); yield 0.25; }
    dead();
    if (h.pos.z > AIR[2] + H.BOUNDS.HARD) throw new Error('above the hard ceiling');
    hit('bounds: ceiling', D.stats.softWall - ceil0);
    // the soft wall: east at full speed
    const w0 = D.stats.softWall;
    yield until(() => { fly({ vx: 900, vy: 0, vz: -150, yaw: 0 }); return h.warn.startsWith('OUT OF BOUNDS'); }, 'the soft wall warning', 40);
    for (let i = 0; i < 12 * 4; i++) { fly({ vx: 900, vy: 0, vz: 0, yaw: 0 }); yield 0.25; }
    dead();
    if (Math.abs(h.pos.x) > AIR[0] + H.BOUNDS.HARD || Math.abs(h.pos.y) > AIR[1] + H.BOUNDS.HARD) throw new Error('through the hard wall');
    hit('bounds: soft wall', D.stats.softWall - w0);
    // back inside, down to 700 and slow, over flat ground
    yield until(() => { fly({ vx: -700, vy: 0, vz: 0, yaw: 180 }); return h.pos.x < AIR[0] - 1500; }, 'back inside', 30);
    yield until(() => { fly({ vx: 0, vy: 0, vz: -250, yaw: h.yaw }); return h.alt < 700 && h.speed < 120; }, 'down to 700', 40);
    let yaw = flatYaw(h, 2600);
    yield until(() => { fly({ vx: 0, vy: 0, vz: 0, yaw }); return Math.abs(wrap(h.yaw - yaw)) < 5; }, 'the turn', 12);
    // a hard landing: 250 u/s along the ground, sinking at 280 (the collective chases the sink rate; velHold would cushion it)
    const hl0 = D.stats.hardLandings, cl0 = D.stats.crashLandings, hpL = h.hp;
    yield until(() => { const v = bodyVel(h, 250, 0); fly({ vx: v.vx, vy: v.vy, vz: -280, yaw }, { vzLoop: true }); return D.stats.hardLandings > hl0 || h.landed || (D.stats.crashLandings > cl0 && h.state !== 'flying'); }, 'a hard landing', 40);      // (fix pass: crashLandings counts every airframe: a bot's crash ended the wait mid-air)
    if (D.stats.hardLandings <= hl0) throw new Error('touched down at ' + Math.round(h.speed) + ' u/s, sink ' + Math.round(-h.vel.z) + ' without a hard landing');
    if (!(h.hp < hpL) || h.hp <= 0) throw new Error('a hard landing should cost airframe health (hp ' + h.hp + ')');
    hit('landing: hard (damage, bounce)', D.stats.hardLandings - hl0);
    // again, a dive at full speed: destroyed
    h.hp = H.HEALTH;
    yield until(() => { if (h.landed) f.hold = IN.JUMP; else fly({ vx: 0, vy: 0, vz: 250, yaw }); return !h.landed && h.alt > 400; }, 'climb', 20);
    yaw = flatYaw(h, 3400);
    yield until(() => { fly({ vx: 0, vy: 0, vz: 0, yaw }); return Math.abs(wrap(h.yaw - yaw)) < 5; }, 'the turn', 12);
    yield until(() => { if (h.state === 'dead') return true; if (h.state === 'flying' && h.alt > 80) h.hp = H.HEALTH;      // (24 Dec: not shot down on the way by an emplaced gun)
      const v = bodyVel(h, 1000, 0); f.hold = simKeys(f, h, { vx: v.vx, vy: v.vy, vz: h.speed > 600 ? -600 : 0, yaw }, { vzLoop: h.speed > 600 }); return false; }, 'the crash', 40);
    if (D.stats.crashLandings <= cl0) throw new Error('lost, but not by the crash landing rule');
    hit('landing: crash (destroyed)', D.stats.crashLandings - cl0);
    f.hold = 0; f.god = false;
    const wreck = world.get('mv_wreck_' + h.tag), tDead = time, rDead = D.stats.rounds, overDead = D.game.over;
    if (!(wreck.pos.z > PARK_Z + 500)) throw new Error('no wreck at the crash');
    // (ov5 fix pass: same limit, but a miss now says what the helicopter was doing instead of a bare timeout)
    yield until(() => { holdRound(); return wreck.pos.z < PARK_Z + 100 || time - tDead > H.WRECK_TIME + 3; }, 'the wreck to be cleared', H.WRECK_TIME + 5);
    if (!(wreck.pos.z < PARK_Z + 100)) throw new Error('the wreck was not cleared ' + (time - tDead).toFixed(1) + ' s after the crash (state ' + h.state + ', wreckOut ' + h.wreckOut + ', wreck z ' + Math.round(wreck.pos.z) + ', owner ' + h.owner + ', respawn in ' + (h.respawnAt - time).toFixed(1) + ', wreck due in ' + (h.wreckUntil - time).toFixed(1) + ', live object ' + D.helis[h.team].includes(h) + ', rounds ' + D.stats.rounds + ', crashed at t ' + tDead.toFixed(1) + ' in round ' + rDead + (overDead ? ' (already over)' : '') + ')');
    if (time - tDead < H.WRECK_TIME - 1) throw new Error('the wreck went after ' + (time - tDead).toFixed(0) + ' s, WRECK_TIME is ' + H.WRECK_TIME);
    hit('wreck lifetime', 1);
    yield until(() => { holdRound(); return h.state === 'parked'; }, 'the new helicopter', H.RESPAWN - H.WRECK_TIME + 4);
    const foe = need(enemyOf(3), 'an enemy'), g0 = D.stats.heliGuard;
    D.fn.damageHeli(h, 30, foe.slot, 'helirocket');
    if (h.hp < H.HEALTH || D.stats.heliGuard <= g0) throw new Error('a helicopter just rolled out was damaged');
    hit('pad guard (new helicopter)', D.stats.heliGuard - g0);
    yield H.SPAWN_GUARD + 0.3;
    D.fn.damageHeli(h, 30, foe.slot, 'helirocket');
    if (!(h.hp < H.HEALTH)) throw new Error('the pad guard never ends'); h.hp = H.HEALTH;
  }
  // fix pass 16 Dec: waves group the dead (a man deploys at the first wave at least LOBBY_RESPAWN after his death), so a redeploy
  // takes up to LOBBY_RESPAWN + one wave period (CAP), not the 12 s these pieces waited before (redeployWait, by the globals)
  // ---- deploy choices: a held flag, the deploy cover, aboard a waiting helicopter
  piece('spawn modes', 210, function* () {
    const team = 2;
    yield until(() => D.flags.some((f) => f.owner === team), 'a flag held by T', 200);
    yield until(() => humans(team).some(canAct) && D.flags.some((f) => f.owner === team), 'a T walker and a flag held by T', 90);      // (22 Dec, seed 41) all of them dead or busy at this moment
    const a = need(actor(team), 'T walker');
    let f = D.flags.find((x) => x.owner === team);
    say(a, '!spawn ' + f.id);
    const kill = (c) => { const e = need(enemyOf(c.team), 'an enemy'); P(c).protectUntil = 0; c.pawn.TakeDamage({ damage: 500, damageTypes: DT.BULLET, attacker: e.pawn }); };
    let ok = false;
    for (let tries = 0; tries < 6 && !ok; tries++) {
      f = D.flags.find((x) => x.owner === team && x.id === P(a).spawnSel) || D.flags.find((x) => x.owner === team);
      if (!f) { yield until(() => D.flags.some((x) => x.owner === team), 'a flag held by T (after a round end)', 150); continue; }      // a round can end meanwhile
      if (P(a).spawnSel !== f.id) say(a, '!spawn ' + f.id);
      // a flag with an enemy inside is closed to deploys (right): keep its circle clear while the actor redeploys (busy at 64 players)
      const ff = f, clear = () => { for (const c of everyone()) if (c.team !== team && !c.stunt && c.pawn.hp > 0 && d2(c.pawn.pos, ff.pos) < ff.r + 300) { c.pawn.pos.x += 1500; c.drv.goal = null; c.drv.hold = time + 20; } };
      clear();
      yield until(() => !!enemyOf(team) && alive(a) && P(a).deployed, 'an enemy in the field (a round restart puts everyone in the briefing room)', 30);
      const n0 = D.stats.flagSpawns; kill(a);
      // (integration pass: a round that ends as he dies holds him through the end screen and the prep: allow for that, the loop retries)
      const rWait = redeployWait() + ((CONFIG.CONQUEST && CONFIG.CONQUEST.END_DELAY) || 14) + 20;
      yield until(() => { clear(); return alive(a) && P(a).deployed; }, 'the redeploy', rWait);
      yield until(() => alive(a) && P(a).deployed, 'the redeploy', redeployWait());
      // (fix pass: at one of that flag's own deploy points, not within 500 u of the pole: the map's points stand back from some flags
      // (flag b's are 890-1020 u out), and which flag T holds at t 210 varies)
      ok = D.stats.flagSpawns > n0 && entDefs.some((e) => new RegExp('^mv_flagspawn_' + f.id + '_').test(e.name || '') && Math.hypot(e.origin[0] - a.pawn.pos.x, e.origin[1] - a.pawn.pos.y) < 120);
    }
    if (!ok) throw new Error('never deployed at the chosen flag');
    hit('!spawn at a held flag');
    // deploy cover
    if (!enemyOf(team)) throw new Error('no enemy in the field right after the redeploy');
    const e = need(enemyOf(team), 'an enemy'), g0 = D.stats.spawnGuard;
    a.pawn.TakeDamage({ damage: 60, damageTypes: DT.BULLET, attacker: e.pawn });
    if (a.pawn.hp !== 100 || D.stats.spawnGuard <= g0) throw new Error('hit inside the deploy cover');
    hit('deploy cover', D.stats.spawnGuard - g0);
    a.pawn.TakeDamage({ damage: 30, damageTypes: DT.FALL });
    if (a.pawn.hp === 100) throw new Error('the deploy cover should not stop a fall');
    a.pawn.hp = 100; a.god = true;
    yield CONFIG.SPAWN_PROTECT + 0.3;
    // (spawn review) the cover's own end, not SPAWN_PROTECT: a redeploy at the base in the wait (the flag lost, a round end) has 8 s (PLAN_SPAWN B4)
    yield until(() => !!enemyOf(team) && alive(a) && P(a).deployed && time >= P(a).deployedAt + CONFIG.SPAWN_PROTECT + 0.2 && !(P(a).protectUntil > 0), 'an enemy in the field, the cover over', 30);
    a.god = false; a.pawn.hp = 100;
    a.pawn.TakeDamage({ damage: 30, damageTypes: DT.BULLET, attacker: need(enemyOf(team), 'an enemy').pawn });
    if (a.pawn.hp === 100) throw new Error('the deploy cover never ends');
    // aboard a waiting helicopter
    say(a, '!spawn heli'); ok = false;
    for (let tries = 0; tries < 8 && !ok; tries++) {
      yield until(() => alive(a) && P(a).deployed && D.helis[team].some((h) => h.state === 'parked' && h.seats[0].slot >= 0 && h.seats.some((s, i) => i > 0 && s.slot < 0) && d2(h.pos, h.pad.pos) < 200), 'a friendly helicopter waiting with its pilot', 150);
      const n0 = D.stats.spawnAboard; a.god = false; if (P(a).heli) { press(a, IN.USE); yield 0.2; }
      yield until(() => !!enemyOf(team) && alive(a) && P(a).deployed, 'an enemy in the field', 30);
      kill(a);
      // (S5 round 3) a round that ends as he dies holds him through the end screen and the prep, as in the flag loop above (m64_600:
      // the round ended at his death, the new round's deploy came 30 s after the old 20 s wait); the loop retries
      yield until(() => alive(a) && P(a).deployed, 'the redeploy', redeployWait() + ((CONFIG.CONQUEST && CONFIG.CONQUEST.END_DELAY) || 14) + 20);
      ok = D.stats.spawnAboard > n0 && !!P(a).heli;
    }
    if (!ok) throw new Error('never deployed aboard a helicopter');
    hit('spawn aboard a helicopter');
    say(a, '!spawn base');
  });
  // ---- fast-rope: out of a helicopter in a low, slow hover: a capped fall, no fall damage
  piece('fast-rope', 140, function* () {
    // (PT9 mockfix, 22 Dec) the round held on its tickets: at 32 players seed 7 the round ended inside it (the victim / rider respawned at
    // the base: "same pawn false ... at 5209 u", "new pawn"), which ends the mission and the hover by design
    yield* holdPiece('fast-rope');
    const H = CONFIG.HELI, ok = (h) => h.state === 'flying' && !h.engineOut && h.alt > 150 && h.alt < H.ROPE_ALT - 40 && h.speed < H.ROPE_SPEED - 60 && h.seats.some((s, i) => i > 0 && s.slot < 0);
    yield until(() => D.helis[2].some(ok) && humans(2).some((x) => free(x) && jobOf(x) === 'walker' && P(x).role === 'infantry' && !P(x).heli && P(x).mount < 0), 'a T helicopter in a low hover', 300);      // the walker test actor() makes
    const h = D.helis[2].find(ok), a = need(actor(2), 'T walker'), n0 = D.stats.ropes, f0 = stats.falls;
    seatHack(a, h, h.seats.findIndex((s, i) => i > 0 && s.slot < 0)); a.pawn.hp = 100;
    { const q = a.pawn; q.TakeDamage = function (d) { return d.damageTypes === DT.BLAST ? 0 : Object.getPrototypeOf(q).TakeDamage.call(q, d); }; at(7, () => { delete q.TakeDamage; }); }      // (an enemy's stray rocket is not the descent: 64 600, t 151)
    h.guardUntil = Math.max(h.guardUntil || 0, time + 10);     // (the stand-in's random fire must not bring it down on him meanwhile)
    press(a, IN.USE); yield 0.15;
    if (D.stats.ropes <= n0 || P(a).heli) throw new Error('E in a low hover did not rope down');
    const pw = a.pawn;
    yield until(() => a.pawn !== pw || a.pawn.pos.z <= ground(a.pawn.pos.x, a.pawn.pos.y) + 2, 'the ground', 6);
    if (a.pawn !== pw || a.pawn.hp < 100 || stats.falls > f0 + 5) { if (a.pawn !== pw || a.pawn.hp < 100) throw new Error('hurt by the rope descent (hp ' + pw.hp + (a.pawn !== pw ? ', new pawn' : '') + ', heli alt ' + Math.round(h.alt) + ' vz ' + Math.round(h.vel.z) + ' state ' + h.state + ', falls ' + (stats.falls - f0) + ')'); }
    if (a.pawn.mt !== 2 || (a.pawn.scale || 1) < 1 || a.pawn.weapons.length < 2) throw new Error('roped down frozen, shrunk or unarmed');
    hit('fast-rope (set piece)', D.stats.ropes - n0);
  });
  // ---- AFK: a crewman who does nothing loses the seat and stops counting; a key brings him back
  // ---- a helicopter's own gun: a gunner in a parked Apache shoots a man in front of the nose
  piece('helicopter gun', 300, function* () {
    // (PT9 mockfix, 22 Dec) the wait asks for the same man actor() takes (it asked for any CT walker: "no CT walker" at t 300 when every free one held the unlock)
    const gunMan = (x) => !(P(x) && P(x).unlocks && P(x).unlocks.has('pilot'));
    yield until(() => D.helis[3].some((h) => h.state === 'parked' && d2(h.pos, h.pad.pos) < 100 && h.seats[1].slot < 0 && h.seats[0].slot < 0) && humans(3).some((x) => canAct(x) && gunMan(x)) && humans(2).some(canAct), 'a parked CT helicopter with a free gun seat, and a CT walker with no PILOT unlock', 200);
    const h = D.helis[3].find((x) => x.state === 'parked' && d2(x.pos, x.pad.pos) < 100 && x.seats[1].slot < 0 && x.seats[0].slot < 0);
    // (PT9 mockfix) not a man holding the PILOT unlock (a capture's free seat): he takes the pilot seat, not the gun
    const a = need(actor(3, gunMan), 'CT walker with no PILOT unlock'), v = need(actor(2), 'T walker'); a.god = true;
    putAt(a, { x: h.pos.x + 60, y: h.pos.y + 150, z: h.pos.z }); yield 0.1; press(a, IN.USE); yield 0.3;
    if (P(a).heli !== h || h.seats[P(a).seat].kind !== 'gunner') throw new Error('did not get the gun seat (in ' + (P(a).heli ? P(a).heli.tag + ' seat ' + P(a).seat : 'none') + ', cls ' + P(a).cls + ', seats ' + JSON.stringify(h.seats.map((q) => q.slot)) + ', state ' + h.state + ', prompt "' + textOf(a.slot, 'mv_prompt_text') + '")');
    const r = h.yaw * Math.PI / 180, spot = { x: h.pos.x + Math.cos(r) * 520, y: h.pos.y + Math.sin(r) * 520 }; spot.z = ground(spot.x, spot.y);
    const k0 = D.stats.killsBy.heligun || 0, vp = v.pawn;
    yield until(() => { if (v.pawn === vp && vp.hp > 0) { putAt(v, spot); P(v).protectUntil = 0; } a.pawn.eye = { pitch: Math.atan2(h.pos.z + h.M.GUN.muzzle[2] - spot.z - 40, 520 - h.M.GUN.muzzle[0]) * 180 / Math.PI, yaw: h.yaw, roll: 0 }; a.hold = IN.ATTACK; return (D.stats.killsBy.heligun || 0) > k0; }, 'a kill with the helicopter gun', 12);
    hit('helicopter gun kills', (D.stats.killsBy.heligun || 0) - k0);
    a.hold = 0; press(a, IN.USE); yield 0.3;
    if (P(a).heli) throw new Error('could not leave the parked helicopter');
  });
  piece('afk', 262, function* () {
    const a = need(actor(3), 'CT walker'); a.god = true;
    let m, n0;
    for (let tries = 0; ; tries++) {      // a round that ends meanwhile respawns everyone (review 2: the 32 x 600 run's round 2 began at 268 s)
      if (tries > 3) throw new Error('four rounds ended before an AFK gunner could be tested');
      // (overhaul 5 integration: 30 -> 60 s: with bots able to leave the B court the 32 x 600 round ends at 262 s, and the end screen
      // (15 s) plus the briefing (15 s) put the deploy at 292 s, just past a 30-s wait)
      yield until(() => !D.game.over && alive(a) && P(a).deployed, 'the actor deployed in a running round', 60);
      // (integration pass: at 64 players another walker or an AI gunner can take the gun in the 0.1 s between the pick and the E: next gun)
      for (const x of D.mounts.filter((q) => q.team === 3)) {
        if (x.user >= 0) continue;
        m = x; putAt(a, m.seat.pos); yield 0.1; press(a, IN.USE); yield 0.3;
        if (m.user === a.slot) break;
      }
      need(m, 'free CT emplaced gun'); n0 = D.stats.afk;
      if (m.user !== a.slot) throw new Error('did not get the gun (mount ' + m.n + ' user ' + m.user + ', role ' + P(a).role + ', mount ' + P(a).mount + ', heli ' + !!P(a).heli + ', toast "' + textOf(a.slot, 'mv_toast_text') + '", prompt "' + textOf(a.slot, 'mv_prompt_text') + '")');
      const r0 = stats.rounds;
      yield until(() => P(a).afk || D.game.over || stats.rounds !== r0, 'the AFK flag (' + CONFIG.AFK.TIME + ' s)', CONFIG.AFK.TIME + 5);
      if (P(a).afk) break;
      yield until(() => !D.game.over, 'the next round', 60);
    }
    yield 0.1;
    if (m.user >= 0 || P(a).mount >= 0 || a.pawn.mt !== 2) throw new Error('the AFK gunner kept the gun');
    hit('AFK seat release', D.stats.afk - n0);
    press(a, IN.FORWARD, 4); yield 1.5;
    if (P(a).afk) throw new Error('still AFK after a key press');
  });
  // ---- an AFK pilot in the air: the stick is let go (no flying on with the last keys held), it lets down, and he is taken out
  piece('afk pilot', 330, function* () {
    // (integration pass: not an airframe whose engine is already out from damage: it can only autorotate down, which ends each try)
    const fly = (c) => free(c) && jobOf(c) === 'pilot' && P(c).heli && P(c).seat === 0 && P(c).heli.state === 'flying' && P(c).heli.alt > 200 && !P(c).heli.engineOut;
    for (let tries = 0; tries < 4; tries++) {          // a round that ends meanwhile (everyone respawns) starts it over
      yield until(() => everyone().some(fly), 'a human pilot in the air', 200);
      const a = everyone().find(fly), h = P(a).heli, n0 = D.stats.afk;
      // (sim: SPACE is the persistent collective, so a second of it would leave the lever up and climb him for the whole AFK wait;
      // a sim pilot's last input is the cyclic alone)
      a.stunt = curPiece.name; a.q = []; a.hold = SIMON() ? IN.FORWARD : IN.FORWARD | IN.JUMP; curPiece.actors.push(a); a.god = true;
      yield 1;
      a.hold = 0;                                                  // hands off: the helicopter hovers (holds altitude) until the AFK flag
      if (SIMON()) {                                               // (sim: hands off is R first)
        for (let k = 0; k < 4 && !h.hold && P(a).heli === h && !h.landed && !h.engineOut; k++) { yield 0.25; press(a, IN.RELOAD); yield 0.25; }
        if (P(a).heli !== h || h.landed || h.engineOut || h.state !== 'flying') { if (process.env.MOCK_DBG) console.log('[dbg afkp] try ' + tries + ' t ' + time.toFixed(1) + ' slot ' + a.slot + ' heli ' + (P(a).heli === h) + ' landed ' + h.landed + ' eo ' + h.engineOut + ' st ' + h.state + ' alt ' + Math.round(h.alt) + ' hold ' + h.hold + ' ' + h.tag); release(curPiece); continue; }
        if (!h.hold) throw new Error('sim: R did not engage the hover hold');
      }
      yield until(() => { h.hp = h.maxHp; return P(a).afk || P(a).heli !== h; }, 'the pilot to go AFK', CONFIG.AFK.TIME + 5);
      if (P(a).heli !== h) { release(curPiece); continue; }
      let zMax = h.pos.z;
      yield until(() => { h.hp = h.maxHp; zMax = Math.max(zMax, h.pos.z); return h.landed || h.state !== 'flying' || D.game.over; }, "the AFK pilot's helicopter to come down", 90);
      if (D.game.over) { release(curPiece); continue; }
      if (h.state === 'dead' || h.state === 'crashing') throw new Error("the AFK pilot's helicopter crashed");
      if (zMax > h.pos.z + 2000) throw new Error("the AFK pilot's helicopter climbed first");
      yield 0.5;
      if (P(a).heli || a.pawn.mt !== 2 || (a.pawn.scale || 1) < 1) throw new Error('the AFK pilot is still in the seat (or frozen / shrunk)');
      if (h.owner === a.slot) throw new Error('the AFK pilot still owns the helicopter');
      hit('AFK pilot let down and taken out', D.stats.afk - n0);
      press(a, IN.FORWARD, 4); yield 1.5;
      return;
    }
    throw new Error('four rounds ended before an AFK pilot could be tested');
  });
  // ---- a player joins in the middle of the round
  piece('late join', 120, function* () {
    // a full server (64 slots): a bot leaves first and the newcomer takes its slot
    let slot; if (ctls.length >= 64) { const b = need(everyone().find((x) => x.bot && !x.stunt && P(x) && !P(x).aiRole), 'a bot to make room'); slot = b.slot; hooks.disc({ playerSlot: slot }); b.pawn.valid = false; ctls[slot] = undefined; }
    const n0 = D.stats.lateJoins, c = addPlayer(false, slot, 1.5);      // the client is still loading for 1.5 s after it spawns
    yield 2.5;
    if (P(c) && !P(c).deployed && !shows(c.slot, 'mv_brief')) throw new Error('the late joiner sees no briefing card (HUD sent while his client loaded was lost)');
    hit('late join: HUD sent again once the client has loaded', D.stats.hudActivates || 0);
    // (PT9 mockfix, 22 Dec) a join that lands in a round's end or prep deploys when the prep ends (90_main: deployAt = the prep's end,
    // pushed by the PT9 pick window up to PICK_EXT_MAX), not LOBBY_FIRST s after the join (m64 seed 7: the round ended at ~t 124, the
    // joiner sat in the briefing room in the new prep at t 138). The limit grows only by the end / prep time actually seen
    { const G = CONFIG.GAME, tJ = time; let lim = tJ + CONFIG.LOBBY_FIRST + 6;
      yield until(() => { if (P(c) && P(c).deployed) return true;
        if (D.game.over) lim = Math.max(lim, D.game.phaseEnd + (G.PREP_SECONDS || 0) + (G.PICK_EXT_MAX || 0) + 3);
        else if (D.game.phase === 'prep') lim = Math.max(lim, D.game.phaseEnd + 3);
        return time > lim; }, 'the late joiner to deploy', CONFIG.LOBBY_FIRST + 6 + CONFIG.CONQUEST.END_DELAY + (G.PREP_SECONDS || 0) + (G.PICK_EXT_MAX || 0) + 6);
      if (!(P(c) && P(c).deployed)) { const q = P(c) || {}; throw new Error('timed out waiting for: the late joiner to deploy (' + (time - tJ).toFixed(1) + ' s after the join, phase ' + D.game.phase + ', over ' + D.game.over + ', deployAt in ' + ((q.deployAt || 0) - time).toFixed(1) + ', alive ' + alive(c) + ', class ' + q.cls + ', capture ' + !!q.capOn + ')'); } }
    yield 0.5;
    if (!shows(c.slot, 'mv_obj')) throw new Error('no objective bar for the late joiner');
    if (D.stats.lateJoins <= n0) throw new Error('late join not counted');
    hit('late join', D.stats.lateJoins - n0);
  });
  // ---- two E presses on the same seat in the same tick
  piece('two on one seat', 335, function* () {
    // (mockfix review, 22 Dec) the round held on its tickets: one that ended inside it put the man of the field ask in the next prep's
    // briefing room, where a PILOT pick is allowed by design (32 600 seed 11: deployed false, phase prep)
    yield* holdPiece('two on one seat');
    // (ov5 fix pass: the wait uses actor()'s own rule, canAct; it counted a walker of class PILOT that actor() then refuses: "no second CT walker")
    yield until(() => humans(3).filter(canAct).length >= 2, 'two free CT walkers', 120);
    const a = need(actor(3), 'CT walker'), b = need(actor(3), 'second CT walker'); a.god = b.god = true;
    // (integration pass: a bot may take the free gun between the pick and the walk-up; the next free one is used then)
    let m = null;
    // (mockfix review, 22 Dec) and when a third man (a bot) takes it in the 0.1 s before the two presses, the presses are on a taken gun:
    // nothing to judge, the next free gun is tried (64 600 humans=32 seed 17: "0 players on one emplaced gun", prompt "GUN TAKEN")
    const tried = new Set();
    for (let k = 0; k < 4; k++) {
      m = null;
      for (const m0 of D.mounts.filter((x) => x.team === 3)) {
        if (m0.user >= 0 || tried.has(m0)) continue;
        putAt(a, m0.seat.pos); putAt(b, { x: m0.seat.pos.x + 12, y: m0.seat.pos.y, z: m0.seat.pos.z }); yield 0.1;
        if (m0.user < 0) { m = m0; break; }
      }
      need(m, 'free CT emplaced gun');
      tried.add(m);
      press(a, IN.USE); press(b, IN.USE); yield 0.3;
      if (!(m.user >= 0 && m.user !== a.slot && m.user !== b.slot)) break;
      for (const c of [a, b]) if (P(c).mount >= 0) { press(c, IN.USE); yield 0.3; }
    }
    const got = [a, b].filter((c) => P(c).mount >= 0);
    if (got.length !== 1 || m.user !== got[0].slot) throw new Error(got.length + ' players on one emplaced gun (' + m.name + ', toasts "' + textOf(a.slot, 'mv_toast_text') + '" / "' + textOf(b.slot, 'mv_toast_text') + '", prompt "' + textOf(a.slot, 'mv_prompt_text') + '", roles ' + P(a).role + '/' + P(b).role + ' heli ' + !!P(a).heli + '/' + !!P(b).heli + ')');
    hit('two E on one seat: one gets it');
    press(got[0], IN.USE); yield 0.2;
    // a role asked for out in the field waits for the next deploy
    const far = got[0], g0 = D.stats.pilotGated || 0, pc = CONFIG.GAME.CLASSES.pilot, pk = pc.max; putAt(far, { x: 0, y: -900 }); yield 0.1; pc.max = 99; pilotGift(far); hooks.chat({ player: far, text: '!air', team: far.team }); yield 0.1; pc.max = pk;      // (overhaul 4: PILOT is a class of 2 a side: the limit is lifted, this tests the deferral)
    // (21 Dec: a PILOT ask in the field is refused now, not deferred: pilotGate. hooks.chat: no pad walk)
    if ((D.stats.pilotGated || 0) <= g0 || P(far).cls === 'pilot' || P(far).role !== 'infantry' || d2(far.pawn.pos, { x: 0, y: -900 }) > 50) throw new Error('a PILOT request in the field was not refused (gated ' + ((D.stats.pilotGated || 0) - g0) + ', cls ' + P(far).cls + ', role ' + P(far).role + ', mount ' + P(far).mount + ', alive ' + alive(far) + ', deployed ' + P(far).deployed + ', moved ' + Math.round(d2(far.pawn.pos, { x: 0, y: -900 })) + ', toast "' + textOf(far.slot, 'mv_toast_text') + '", phase ' + D.game.phase + (D.game.over ? ' over' : '') + ')');
    hit('PILOT request in the field refused', D.stats.pilotGated - g0);
  });
}

if (SCEN === 'edge') {
  const full = (team) => D.helis[team].find((h) => h.state === 'flying' && h.alt > 200 && h.seats[0].slot >= 0 && ctls[h.seats[0].slot] && !ctls[h.seats[0].slot].bot);
  // a helicopter shot down with every seat taken: everyone aboard dies, the killer is credited, nobody comes back shrunk or frozen
  piece('shot down full', 30, function* () {
    yield until(() => full(2), 'a T helicopter flying', 120);
    const h = full(2), riders = [];
    for (let i = 1; i < h.seats.length; i++) { if (h.seats[i].slot >= 0) continue; const c = humans(2).find((x) => free(x) && !P(x).heli && P(x).mount < 0 && !P(x).board && jobOf(x) !== 'pilot'); if (!c) break; c.stunt = curPiece.name; curPiece.actors.push(c); riders.push(c); seatHack(c, h, i); }
    const aboard = h.seats.filter((s) => s.slot >= 0).map((s) => ctls[s.slot]), pawns = aboard.map((c) => c.pawn);
    const foe = need(enemyOf(2), 'an enemy'), k0 = P(foe).kills, t0 = D.game.tickets[2];
    D.fn.damageHeli(h, 500, foe.slot, 'helirocket');
    yield until(() => h.state === 'dead', 'the crash', 25);
    const stayed = aboard.filter((c, i) => c.stunt || i === 0);          // a rider driver may have jumped on the way down
    if (stayed.some((c) => c.pawn === pawns[aboard.indexOf(c)] && c.pawn.hp > 0)) throw new Error('someone aboard survived the crash');
    if (P(foe) && P(foe).kills - k0 < stayed.length) throw new Error('the killer got ' + (P(foe).kills - k0) + ' kills for ' + stayed.length + ' aboard');
    if (t0 - D.game.tickets[2] < stayed.length) throw new Error('tickets not paid for the crew');
    hit('shot down with ' + aboard.length + ' aboard');
    yield until(() => aboard.every((c) => alive(c) && P(c).deployed), 'everyone to deploy again', redeployWait() + 3);
    for (const c of aboard) if ((c.pawn.scale || 1) < 1 || (c.pawn.mt !== 2 && !P(c).heli)) throw new Error('slot ' + c.slot + ' came back shrunk or frozen');
  });
  // the pilot quits in the air: the helicopter settles by itself, the riders can get out, the ground crew fetch it home
  piece('pilot quits mid-air', 70, function* () {
    yield until(() => full(3), 'a CT helicopter flying', 120);
    const h = full(3), pilot = ctls[h.seats[0].slot];
    const seat = h.seats.findIndex((s, k) => k > 0 && s.slot < 0), rider = seat < 0 ? null : humans(3).find((x) => free(x) && !P(x).heli && P(x).mount < 0 && !P(x).board && jobOf(x) === 'walker');      // (26 Dec: the Apache has a gunner's seat only, a bot may sit there)
    if (rider) { rider.stunt = curPiece.name; curPiece.actors.push(rider); rider.god = true; seatHack(rider, h, seat); }
    h.guardUntil = time + 200;
    hooks.disc({ playerSlot: pilot.slot }); pilot.pawn.valid = false; ctls[pilot.slot] = undefined;
    at(6, () => addPlayer(false, pilot.slot));
    yield 0.2;
    // (PT9 mockfix, 22 Dec) the gone pilot's hold is what is checked: another human PILOT waiting for an airframe may be handed the
    // pilotless one at once (85_ai handHeli; it is fetched home for him once down). With his slot gone the drivers' jobs move up one
    // (jobOf is by index), so the next man became the side's pilot driver, asked for a helicopter and got this one (seed 7: owner 3)
    if (h.owner === pilot.slot || h.seats[0].slot >= 0 || (h.owner >= 0 && (!ctls[h.owner] || ctls[h.owner].bot))) throw new Error('the gone pilot still holds the helicopter (pilot ' + pilot.slot + ', owner ' + h.owner + (ctls[h.owner] ? (ctls[h.owner].bot ? ' bot ' + (P(ctls[h.owner]) || {}).aiRole : ' human ' + jobOf(ctls[h.owner])) : '') + ', seat 0 ' + h.seats[0].slot + ', ' + h.tag + ' ' + h.state + ', yieldTo ' + h.yieldTo + ')');
    yield until(() => h.landed || h.state === 'dead', 'the pilotless helicopter to settle', 60);
    if (h.state === 'dead') { hit('pilot quit mid-air: wrecked on the way down'); return; }
    hit('pilot quit mid-air: settled');
    if (rider && alive(rider) && P(rider).heli === h) { press(rider, IN.USE); yield 0.3; if (P(rider).heli) throw new Error('the rider could not get out'); if (rider.pawn.mt !== 2 || (rider.pawn.scale || 1) < 1) throw new Error('the rider got out frozen or shrunk'); }
    // (overhaul 6 final fix) nobody stays aboard or climbs back in while it waits to be fetched: a man aboard holds it out there (by
    // design). edge had slot 3 sitting in it, swapping seats, once the outcrops moved the run's timing (it settled at (3911, -1378))
    // (the CT pilot-job drivers board any free airframe they reach; they are held at the base for the wait)
    for (const q of humans(3)) if (q !== rider && !q.stunt && (jobOf(q) === 'pilot' || (P(q) && P(q).heli === h))) { q.stunt = curPiece.name; q.q = []; q.hold = 0; curPiece.actors.push(q); }
    for (let k = 0; k < 3; k++) for (const st of h.seats) if (st.slot >= 0 && ctls[st.slot] && !ctls[st.slot].bot) {
      const q = ctls[st.slot]; if (!q.stunt) { q.stunt = curPiece.name; q.q = []; q.hold = 0; curPiece.actors.push(q); }
      press(q, IN.USE); yield 0.3; }
    for (const q of curPiece.actors) if (q !== pilot && ctls[q.slot] === q && alive(q) && P(q) && !P(q).heli && P(q).team === 3 && d2(q.pawn.pos, h.pos) < 1500) putAt(q, baseSpot(3));
    if (rider && alive(rider) && !P(rider).heli) putAt(rider, baseSpot(3));
    if (d2(h.pos, h.pad.pos) > CONFIG.HELI.PAD_RADIUS && h.owner < 0) { const r0 = D.stats.recalls; yield until(() => D.stats.recalls > r0 || h.owner >= 0 || h.state !== 'parked' || D.game.over || D.game.phase !== 'battle', 'the empty helicopter to be fetched home', CONFIG.HELI.ABANDON + 6); if (D.stats.recalls > r0) hit('abandoned helicopter fetched home'); else if (D.game.over || D.game.phase !== 'battle') hit('abandoned helicopter: round ended before the fetch (not timed)'); }
    // (overhaul 6 final fix: the idle clock stops with the round; edge's round ended 2.7 s short of ABANDON once the outcrops moved the timing)
  });
  // deaths at the board, on an emplaced gun, with a round in hand
  piece('deaths in seats', 110, function* () {
    // (PT9 mockfix, 22 Dec) the round held on its tickets: one that ended after his death on the gun left him in the next prep's briefing
    // room past redeployWait() (seed 11, t 144)
    yield* holdPiece('deaths in seats');
    const crew = actor(3);          // (overhaul 4: any soldier at a gun; no artillery role)
    if (crew) {
      {
        yield until(() => alive(crew) && P(crew).deployed && D.guns[3].some((x) => x.aimer < 0 && time >= x.disabledUntil), 'the soldier back and a CT gun free', 40);
        const free = () => D.guns[3].find((x) => x.aimer < 0 && time >= x.disabledUntil); let g = free();
        { for (let k = 0; k < 6 && !P(crew).board; k++) { yield until(() => alive(crew) && P(crew).deployed && free(), 'him alive and a free board', 60); g = free(); putAt(crew, g.seat.pos); yield 0.1; press(crew, IN.USE); yield 0.2; if (!P(crew).board && g.aimer < 0 && alive(crew) && time >= g.disabledUntil) break; } if (!P(crew).board) throw new Error('no board'); }      // (again only when another man was quicker, or he or the gun was hit)
        P(crew).protectUntil = 0; crew.pawn.TakeDamage({ damage: 500, damageTypes: DT.BULLET, attacker: need(enemyOf(3), 'an enemy').pawn });
        if (P(crew).board || g.aimer === crew.slot) throw new Error('death at the board left state behind');
        hit('death at the board');
      }
    }
    const m = need(D.mounts.find((x) => x.team === 2 && x.user < 0), 'free T emplaced gun'), a = need(actor(2), 'T walker');
    putAt(a, m.seat.pos); yield 0.1; press(a, IN.USE); yield 0.2;
    if (P(a).mount < 0) throw new Error('no gun');
    // (overhaul 6 final fix) his spawn protection off, as for the crew above: a walker who had just redeployed took no damage (the
    // outcrops in this world moved the run's timing: "hp 100 -> 100, protect 135.1 at 133.1")
    P(a).protectUntil = 0; a.pawn.TakeDamage({ damage: 500, damageTypes: DT.BULLET, attacker: need(enemyOf(2), 'an enemy').pawn });
    if (m.user >= 0 || P(a).mount >= 0) throw new Error('death on the emplaced gun left it taken');
    hit('death on an emplaced gun');
    yield until(() => alive(a) && P(a).deployed, 'the redeploy', redeployWait());
    if (a.pawn.mt !== 2 || (a.pawn.cam && a.pawn.cam.mode !== 0)) throw new Error('came back frozen or on the gun camera');
  });
  // flags: even numbers = the bar stands still; three count, a fourth adds nothing; tickets never go below zero and the round ends once
  piece('flags and tickets', 150, function* () {
    // (fix pass: at t 150 two of the four T walkers can be riding a helicopter: wait for two on foot)
    yield until(() => humans(2).filter(canAct).length >= 2 && humans(3).some(canAct), 'two T walkers and a CT walker on foot', 60);
    // (overhaul 6 final fix) in a battle phase: flags count nobody between rounds (edge's round 1 had just ended at t 152 once the
    // outcrops in this world moved the run's timing)
    yield until(() => D.game && D.game.phase === 'battle' && !D.game.over && humans(2).filter(canAct).length >= 2 && humans(3).some(canAct), 'a battle phase with the walkers on foot', 90);
    // (it must not end by itself on T's last tickets half a second before the six deaths below: seed 11)
    D.game.tickets[2] = Math.max(D.game.tickets[2], 100);
    const f = D.flags[1], T2 = [actor(2), actor(2), actor(2), actor(2)].filter(Boolean), C3 = [actor(3)].filter(Boolean);
    if (T2.length < 2 || !C3.length) throw new Error('not enough walkers' + (process.env.MOCK_DBG ? ' ' + JSON.stringify([2, 3].map((t) => humans(t).map((x) => [x.slot, x.stunt, jobOf(x), alive(x), P(x) && P(x).role, P(x) && P(x).cls, P(x) && P(x).deployed, P(x) && P(x).mount, !!(P(x) && P(x).heli), free(x)]))) : ''));
    for (const c of [...T2, ...C3]) c.god = true;
    const others = () => everyone().filter((c) => !c.stunt && c.pawn.hp > 0 && d2(c.pawn.pos, f.pos) < f.r + 200);
    const clear = () => { for (const c of others()) { c.pawn.pos.x += 1200; c.drv.goal = null; c.drv.hold = time + 30; } };
    f.owner = 3; f.prog = 0; f.capTeam = 0;
    T2.forEach((c, i) => putAt(c, { x: f.pos.x + 40 * i, y: f.pos.y + 60, z: f.pos.z })); putAt(C3[0], { x: f.pos.x, y: f.pos.y - 60, z: f.pos.z });
    // (majority rule, 23 Dec: one against one; the other T walkers wait outside)
    const away = () => T2.slice(1).forEach((c, i) => putAt(c, { x: f.pos.x + f.r + 900 + 40 * i, y: f.pos.y, z: f.pos.z }));
    clear(); away(); yield 0.6; clear(); away();
    const p0 = f.prog; for (let i = 0; i < 12; i++) { yield 0.125; clear(); away(); }      // (review 24 Dec: a bot walked in during one long wait)
    if (!f.contested || Math.abs(f.prog - p0) > 1e-6) throw new Error('a contested flag moved (contested ' + f.contested + ', ' + p0 + ' -> ' + f.prog + ')');
    hit('contested flag, one against one: the bar stands still');
    T2.forEach((c, i) => putAt(c, { x: f.pos.x + 40 * i, y: f.pos.y + 60, z: f.pos.z }));
    putAt(C3[0], { x: f.pos.x + 3000, y: f.pos.y, z: 40 }); clear(); yield 0.6;
    let p1 = f.prog, t1 = time, lone = false;      // (again when an enemy ran in during the second: he slows it, as he should)
    for (let k = 0; k < 4 && !lone; k++) { clear(); yield 0.1; f.prog = Math.min(f.prog, 0.2); p1 = f.prog; t1 = time; lone = true; for (let i = 0; i < 10; i++) { yield 0.1; if (f.contested || f.n[3] > 0) lone = false; } }
    clear();
    // (S5 round 3) the flag's own time factor for T attackers (CONFIG.GAME.FLAGS[id].time: a number or per side { 2, 3 })
    const ft = (typeof f.time === 'object' ? f.time[2] : f.time) || 1;
    const rate = (f.prog - p1) / (time - t1), want = Math.min(CONFIG.CONQUEST.CAPTURE_MAX, T2.length) / (CONFIG.CONQUEST.CAPTURE_SECONDS * ft);
    if (f.owner === 3 && Math.abs(rate - want) > want * 0.25) throw new Error('capture rate ' + rate.toFixed(3) + '/s with ' + T2.length + ' men, expected ' + want.toFixed(3));
    hit('capture rate capped at ' + CONFIG.CONQUEST.CAPTURE_MAX);
    // ticket underflow
    const term0 = stats.terminate; D.game.tickets[3] = 2;
    const vics = humans(3).filter((c) => alive(c) && P(c).deployed && !P(c).heli).slice(0, 6), e = need(enemyOf(3), 'an enemy');
    for (const v of vics) { v.god = false; P(v).protectUntil = 0; v.pawn.TakeDamage({ damage: 500, damageTypes: DT.BULLET, attacker: e.pawn }); }
    yield 0.2;
    if (D.game.tickets[3] !== 0) throw new Error('tickets at ' + D.game.tickets[3] + ' after ' + vics.length + ' deaths from 2');
    if (stats.terminate !== term0 + 1 || !D.game.over || D.game.winner !== 2) throw new Error('the round did not end exactly once for T (' + (stats.terminate - term0) + ' ends, winner ' + D.game.winner + ')');
    hit('ticket underflow: clamped, one round end');
  });
}

// ------------------------------------------------------------------ review pass 2: one set piece per bug class (docs/REVIEW_SCRIPT_2.md)
// node test/mock.mjs 32 400 scenario=review2 humans=4   (each fails on out/review2/before_review2.js: add script=out/review2/before_review2.js)
if (SCEN === 'review2') {
  const grab = (c) => { c.stunt = curPiece.name; c.q = []; c.hold = 0; curPiece.actors.push(c); return c; };
  const H = () => CONFIG.HELI;
  // flat dry ground in the open, well away from the helicopter's pad and the map edge
  const fieldSpot = (h) => {
    for (const [x, y] of [[1800, -1900], [-1500, -2600], [2200, 2400], [-900, 3300], [3600, -1200], [-3200, -1000], [1200, 1500]]) {
      if (ground(x, y) === 40 && !inRiver(x, y) && d2({ x, y }, h.pad.pos) > 2500 && L.flags.every((f) => Math.hypot(f.x - x, f.y - y) > 600)) return { x, y };
    }
    throw new Error('no flat field spot');
  };
  const quit = (c, back) => { hooks.disc({ playerSlot: c.slot }); c.pawn.valid = false; ctls[c.slot] = undefined; if (back) { const s = c.slot, bot = c.bot; at(back, () => { if (!ctls[s]) addPlayer(bot, s); }); } };
  // (1) say(): a player's name goes to the server console with !pos; control characters must not reach it (`;` and `"` already could not)
  piece('say: control characters in a name', 3, function* () {
    const c = need(everyone().find((x) => !x.bot && x.pawn.hp > 0), 'a human');
    const n0 = stats.cmds.say || 0, keep = c.name;
    const legacy = CONFIG.CHAT.HELP; CONFIG.CHAT.HELP = true;      // (overhaul 1: !pos goes to his HUD; the chat path is what this tests)
    c.name = 'Tom";quit;"\x1b[2J\x00\tx'; say(c, '!pos'); c.name = keep;
    CONFIG.CHAT.HELP = legacy; yield until(() => (stats.cmds.say || 0) > n0, '!pos to come out of the chat queue', 15);      // (27 Dec: queued, no longer said at once)
    if ((stats.cmds.say || 0) <= n0) throw new Error('!pos said nothing');
    hit('say strips control characters');
  });
  // (2) a departed player's controller left in its slot (no disconnect event, IsConnected false): its AI role, seat, gun crew and
  // helicopter go back at once, and the director gives the role to another bot
  const after = (name) => until(() => pieces.every((x) => x.name !== name || x.done), 'set piece "' + name + '" to finish', 400);
  piece('departed controller', 150, function* () {
    yield after('one yield per human, withdrawn'); yield after('waiting human, AI pilot gone');
    for (const role of ['pilot', 'crew']) {
      yield until(() => everyone().some((c) => c.bot && c.pawn.hp > 0 && P(c) && P(c).aiRole === role && P(c).deployed), 'a bot with the AI ' + role + ' role', 120);
      const c = everyone().find((x) => x.bot && x.pawn.hp > 0 && P(x) && P(x).aiRole === role && P(x).deployed), team = c.team, slot = c.slot, d0 = D.stats.departed || 0;
      depart(c, 8); at(10, () => { if (!ctls[slot]) addPlayer(true, slot); });
      yield 1;
      const q = D.players.get(slot);
      if (q && (q.aiRole || q.team)) throw new Error('slot ' + slot + ' (departed, controller left behind) still has ' + (q.aiRole ? 'the AI ' + q.aiRole + ' role' : 'a side'));
      if (D.helis[team].some((h) => h.owner === slot || h.seats.some((s) => s.slot === slot))) throw new Error('a helicopter still belongs to departed slot ' + slot);
      if (D.guns[team].some((g) => g.crew.includes(slot))) throw new Error('a gun crew still lists departed slot ' + slot);
      // (overhaul 5 integration: 15 -> 45 s: on the walled map the crew role went on after 29.9 s (seed 7): a crew is handed only a gun
      // that is not disabled, and the battery's guns were down under counter-fire; on the pre-overhaul-5 world it was under 15 s)
      yield until(() => [...D.players.values()].some((x) => x.team === team && x.aiRole === role && x.slot !== slot), 'another bot to take the AI ' + role + ' role', 45);
      hit('departed controller: AI ' + role + ' handed on', (D.stats.departed || 0) - d0);
    }
  });
  // (3) one AI helicopter comes home per waiting human; !infantry withdraws the request and nobody is put in a helicopter later
  piece('one yield per human, withdrawn', 30, function* () {
    const team = 2, keep = { p: CONFIG.AI.PILOTS, s: CONFIG.AI.MAX_ROLE_SHARE };
    CONFIG.AI.PILOTS = 3; CONFIG.AI.MAX_ROLE_SHARE = 1;
    const aiFlying = () => D.helis[team].filter((h) => h.ai && h.state === 'flying' && ctls[h.owner] && ctls[h.owner].bot && h.yieldTo < 0);
    const who = () => everyone().find((c) => !c.bot && c.team === team && !c.stunt && c.pawn.hp > 0 && P(c) && P(c).deployed && !isAir(P(c)) && !P(c).heli);
    // (PT9 mockfix, 22 Dec) a human PILOT on foot near the pads keeps an airframe on its pad for him (85_ai idlePilots, R1), and one at
    // the controls keeps his: with two airframes a side (PT9 layout) the T humans' (the pilot driver's, and a second man who had earned
    // the PILOT seat) left none or one for the AI, so two were never up together (seed 7: both T airframes human-flown t 120-260). Every
    // T human but one non-pilot-job man stands aside as an infantryman: out of a landed seat, '!infantry' on foot. The one left is who()'s
    const keepH = humans(team).find((c) => jobOf(c) !== 'pilot') || humans(team)[0], toldInf = new Set();
    const aside = () => {
      for (const c of humans(team)) {
        const q = P(c); if (!q || !q.deployed || !(c.pawn.hp > 0)) continue;
        if (c !== keepH && c.stunt && c.stunt !== curPiece.name) continue;
        if (q.heli) { if (c !== keepH && q.heli.landed && !c.stunt) { grab(c); press(c, IN.USE); } continue; }
        if (c !== keepH && !c.stunt) grab(c);
        if ((q.cls === 'pilot' || isAir(q)) && !toldInf.has(c.slot + ':' + q.cls)) { toldInf.add(c.slot + ':' + q.cls); say(c, '!infantry'); }
      }
      return false;
    };
    yield until(() => aside() || aiFlying().length >= 2 && who(), 'two AI helicopters in the air and a T human on foot', 240);
    const a = grab(who()); a.god = true;
    putAt(a, baseSpot(team)); yield 0.1;
    say(a, '!air'); yield 0.3; say(a, '!air'); yield 0.3;
    const yielding = D.helis[team].filter((h) => h.yieldTo === a.slot);
    if (yielding.length > 1) throw new Error(yielding.length + ' AI helicopters were called home for one human');
    if (!yielding.length) throw new Error('no AI helicopter was called home (role ' + P(a).role + ')');
    hit('one AI helicopter per waiting human');
    const h1 = yielding[0];
    say(a, '!infantry'); yield 0.3;
    if (D.helis[team].some((h) => h.yieldTo === a.slot) || P(a).waitRole) throw new Error('!infantry did not withdraw the helicopter request');
    const t1 = time;      // the AI may land (it had turned for home) or fly on (it had not yet): either way he must stay on foot
    yield until(() => (h1.state === 'parked' && d2(h1.pos, h1.pad.pos) < H().PAD_RADIUS) || h1.state === 'dead' || isAir(P(a)) || time - t1 > 90, 'the AI helicopter back on its pad, or 90 s', 100);
    yield 2;
    if (isAir(P(a)) || D.helis[team].some((h) => h.owner === a.slot)) throw new Error('a withdrawn request still put the player in a helicopter');
    hit('withdrawn helicopter request');
    CONFIG.AI.PILOTS = keep.p; CONFIG.AI.MAX_ROLE_SHARE = keep.s;
  });
  // (3b) the AI pilot of the helicopter coming home for a human leaves on the way: the human gets that helicopter (it was locked:
  // no owner, and both the director and takeHeli skipped a helicopter with a yieldTo)
  piece('waiting human, AI pilot gone', 30, function* () {
    yield after('one yield per human, withdrawn');
    const team = 3, keep = { p: CONFIG.AI.PILOTS, s: CONFIG.AI.MAX_ROLE_SHARE };
    CONFIG.AI.PILOTS = 3; CONFIG.AI.MAX_ROLE_SHARE = 1;
    const aiOwned = (h) => h.ai && ctls[h.owner] && ctls[h.owner].bot;
    const who = () => everyone().find((c) => !c.bot && c.team === team && !c.stunt && c.pawn.hp > 0 && P(c) && P(c).deployed && !isAir(P(c)) && !P(c).heli);
    yield until(() => D.helis[team].every((h) => h.owner >= 0 && h.yieldTo < 0 && (!ctls[h.owner] || !ctls[h.owner].bot || (aiOwned(h) && h.state === 'flying'))) && D.helis[team].some(aiOwned) && who(),
      'every CT helicopter held, the AI ones in the air, a CT human on foot', 300);
    const a = grab(who()); a.god = true;
    putAt(a, baseSpot(team)); yield 0.1;
    P(a).lastCombat = -99;         // (22 Dec, seed 17) he may have been shot a moment ago: "PILOT: NOT UNDER FIRE" is right, but not this piece's subject
    say(a, '!air'); yield 0.3;
    const x = D.helis[team].find((h) => h.yieldTo === a.slot);
    if (!x) { if (isAir(P(a))) { hit('waiting human: helicopter at once'); CONFIG.AI.PILOTS = keep.p; CONFIG.AI.MAX_ROLE_SHARE = keep.s; return; } throw new Error('no AI helicopter was called home'); }
    quit(ctls[x.owner], 8);
    yield until(() => isAir(P(a)) && D.helis[team].some((h) => h.owner === a.slot), 'the waiting human to get a helicopter after its AI pilot left', 8);
    if (D.helis[team].some((h) => h.yieldTo === a.slot)) throw new Error('a helicopter still waits for a human who has one');
    hit('waiting human: helicopter whose AI pilot left handed over');
    CONFIG.AI.PILOTS = keep.p; CONFIG.AI.MAX_ROLE_SHARE = keep.s;
    say(a, '!infantry');           // (overhaul 4: back to RIFLEMAN; was !artillery)
  });
  // (4) a pilot gone in the air over the river: the helicopter holds its height and creeps to the bank before it lets down
  piece('pilot gone over the river', 100, function* () {
    const team = 2, fly = (c) => c.team === team && !c.bot && !c.stunt && P(c) && P(c).heli && P(c).seat === 0 && P(c).heli.state === 'flying' && P(c).heli.alt > 100;
    // (overhaul 1: if the side has no human aircrew left, by the run's own role changes or the earlier set pieces, the side's free
    // pilot-job human asks for a helicopter again and the pilot driver flies him up: the sim model's longer turnarounds left none in the air in the window)
    let ask = time + 40;
    yield until(() => {
      if (everyone().some(fly)) return true;
      if (time >= ask) {
        ask = time + 30;
        if (!everyone().some((c) => c.team === team && !c.bot && P(c) && isAir(P(c)))) {
          const r = everyone().find((c) => c.team === team && !c.bot && !c.stunt && c.pawn.hp > 0 && P(c) && P(c).deployed && !P(c).heli && P(c).mount < 0 && jobOf(c) === 'pilot');
          if (r) { putAt(r, baseSpot(team)); say(r, '!air'); }
        }
      }
      return false;
    }, 'a T human pilot in the air', 200);
    const c = grab(everyone().find(fly)), h = P(c).heli;
    const x = -1500, y = riverY(x); h.pos = { x, y, z: L.map.water_z + 260 }; h.vel = { x: 0, y: 0, z: 0 }; h.guardUntil = time + 120;
    yield 0.1;
    quit(c, 6);
    yield until(() => h.landed || h.state === 'dead' || h.state === 'crashing', 'the pilotless helicopter to come down', 60);
    if (h.state !== 'parked') throw new Error('the pilotless helicopter ditched in the river (' + h.state + ')');
    if (inRiver(h.pos.x, h.pos.y)) throw new Error('landed in the river bed');
    hit('pilotless helicopter crept off the river');
  });
  // (5) a pilot killed in the air redeploys on his pad while his empty helicopter lets itself down in the field: it is fetched
  piece('pilot back on his pad', 100, function* () {
    const team = 3, fly = (c) => c.team === team && !c.bot && !c.stunt && P(c) && P(c).heli && P(c).seat === 0 && P(c).heli.state === 'flying' && P(c).heli.alt > 100;
    yield until(() => !D.game.over && everyone().some(fly), 'a CT human pilot in the air (in a live round)', 200);
    const c = grab(everyone().find(fly)), h = P(c).heli, sp = fieldSpot(h);
    // (overhaul 3 fix pass) a live round, and no round end during the piece: a new round makes new helicopter objects and the one
    // held here stops ticking in mid-air (the round ended at t 142 once a human Apache pilot got his bot gunner back: other tickets)
    for (const t of [2, 3]) D.game.tickets[t] = Math.max(D.game.tickets[t], 400);
    h.pos = { x: sp.x, y: sp.y, z: ground(sp.x, sp.y) + 2600 }; h.vel = { x: 0, y: 0, z: 0 }; h.guardUntil = time + 120;
    yield 0.1;
    c.pawn.hp = 0; die(c.pawn, undefined);
    yield until(() => h.landed || h.state === 'dead', 'the empty helicopter to come down', 40);
    if (h.state === 'dead') throw new Error('the empty helicopter was lost on the way down');
    // (overhaul 4 integration: under R1 a human rider takes the free gunner seat; a human aboard keeps it out there, so he gets out
    // and is held still, as the piece wants the helicopter empty)
    for (const s of h.seats) { const q = s.slot >= 0 ? ctls[s.slot] : null; if (q && !q.bot && q !== c) { q.stunt = curPiece.name; q.q = []; q.hold = 0; curPiece.actors.push(q); press(q, IN.USE); } }
    yield 0.3;
    // (overhaul 6, S3) the PILOT seat ended with his life: back from the briefing room he takes it again (as a player with the points would)
    yield until(() => P(c) && P(c).deployed && c.pawn.hp > 0, 'the pilot redeployed', 40);
    if (P(c).cls !== 'pilot') { say(c, '!pilot'); yield 0.5; }
    // (PT9 mockfix, 22 Dec) home is any of its landing pads (h.pads: its own and every own pad with no live airframe): on the PT9 2-pad
    // layout the AI flew it home to the reserve's pad, 2,877 u from its own, and the wait took that for "not back"
    const onAPad = () => h.state === 'parked' && (h.pads || [h.pad.pos]).some((q) => d2(h.pos, q) < H().PAD_RADIUS);
    // (PT9 mockfix, 22 Dec) or another airframe of his side on a pad is his: with two a side, his redeploy found the other one free and
    // it waited for him (R1: owner = him), while the AI took this one (seed 7: ct_1 parked on its pad, owner = the pilot, all wait long)
    const hisOther = () => D.helis[team].find((x) => x !== h && x.owner === c.slot && x.state === 'parked' && (x.pads || [x.pad.pos]).some((q) => d2(x.pos, q) < H().PAD_RADIUS));
    yield until(() => (P(c) && P(c).heli === h) || onAPad() || !!hisOther() || (P(c) && P(c).heli && P(c).heli !== h && P(c).seat === 0), 'the helicopter back with its pilot (pilot ' + (P(c) && P(c).deployed ? 'deployed' : 'in the lobby') + ') ' + JSON.stringify({ st: h.state, owner: h.owner, cslot: c.slot, idle: Math.round(h.idleT || 0), toPad: Math.round(d2(h.pos, h.pad.pos)), pilotToPad: Math.round(d2(c.pawn.pos, h.pad.pos)), alive: c.pawn.hp > 0, cls: P(c) && P(c).cls, seats: h.seats.map((s) => s.slot) }), 60);
    // (S3: his death released the airframe, so an AI pilot may have flown it home for him instead of the ground crew fetching it)
    if (!(P(c) && P(c).heli === h) && !onAPad()) { hit('helicopter back for its pilot (another of his side waited for him on its pad)'); return; }
    hit('helicopter back for its pilot (fetched, or flown home by the AI)', 1 + (D.stats.fetched || 0));
  });
  // (6) an AI gunner left in a helicopter whose pilot quit in the field: the helicopter still goes home (and the gunner with it)
  piece('AI gunner in an abandoned helicopter', 170, function* () {
    yield after('departed controller');
    CONFIG.AI.PILOTS = 0;                  // no AI pilot may fly the abandoned helicopter home: the ground crew must fetch it
    // (PT9 mockfix, 22 Dec) nor the PT9 second-airframe pilot: 85_ai adds one to PILOTS while the side's reserve is up (HELI.SECOND.AI), so
    // a bot was given the abandoned airframe and its fetch clock kept going back to 0 (seed 23: idle 13 s at the end of a 53 s wait)
    // (mockfix review: a guard only. With the mock's PER_SIDE 3 on the 2-pad layout both pads are live, activePads gives no reserve and
    // secondUp stays false, so this changes nothing in this scenario; the seed-23 reset had another cause, not found, and passes now)
    const sec0 = CONFIG.HELI.SECOND ? CONFIG.HELI.SECOND.AI : undefined; if (CONFIG.HELI.SECOND) CONFIG.HELI.SECOND.AI = false;
    // (overhaul 4: a human PILOT may fly an airframe he does not own: the man in its pilot seat counts as well as the owner)
    const pil = (h) => { const q = h.seats[0].slot >= 0 && ctls[h.seats[0].slot] && !ctls[h.seats[0].slot].bot ? ctls[h.seats[0].slot] : ctls[h.owner]; return q && !q.bot && !q.stunt ? q : null; };
    const ok = (h) => h.state === 'parked' && pil(h) && h.seats.some((s) => s.kind === 'gunner' && s.slot >= 0 && ctls[s.slot] && ctls[s.slot].bot && P(ctls[s.slot]).aiRole === 'gunner');
    // (22 Dec, seed 41) the AI pilots who were up already (PILOTS = 0 takes no new ones, it retires none) may keep every AI gunner: after 40 s they leave
    const gone40 = time + 40;
    yield until(() => {
      if (time > gone40) for (const h of D.helis[2].concat(D.helis[3])) { const q = h.seats[0].slot >= 0 ? ctls[h.seats[0].slot] : null; if (q && q.bot && h.landed) { hit('AI pilot retired for a human\'s gunner'); quit(q, 8); } }
      return D.helis[2].concat(D.helis[3]).some(ok);
    }, 'a human\'s parked helicopter with an AI gunner aboard', 200);
    const h = D.helis[2].concat(D.helis[3]).find(ok), sp = fieldSpot(h), r0 = D.stats.recalls;
    quit(pil(h));                          // not back: a newcomer in the slot could be drawn into the air role and fly it home himself
    for (const c of everyone()) if (!c.bot && c.team === h.team) { grab(c); say(c, '!infantry'); }      // nor may the side's other humans
    for (const s of h.seats) if (s.slot >= 0 && ctls[s.slot] && !ctls[s.slot].bot && P(ctls[s.slot]).heli === h) { press(ctls[s.slot], IN.USE); yield 0.4; }      // (23 Dec, seed 77: a man riding along kept it from being abandoned)
    h.pos = { x: sp.x, y: sp.y, z: ground(sp.x, sp.y) }; h.guardUntil = time + 200;
    for (const t of [2, 3]) D.game.tickets[t] = Math.max(D.game.tickets[t], 400);      // no round end (new helicopter objects) during the wait
    const t0 = time;
    yield until(() => d2(h.pos, h.pad.pos) < H().PAD_RADIUS || h.state !== 'parked' || time - t0 > H().ABANDON + 8, 'the abandoned helicopter to be fetched home', H().ABANDON + 10);
    if (h.state !== 'parked' || d2(h.pos, h.pad.pos) > H().PAD_RADIUS) throw new Error('the abandoned helicopter is not on its pad (' + h.state + ', owner ' + h.owner + (ctls[h.owner] ? (ctls[h.owner].bot ? ' bot ' : ' human ') + P(ctls[h.owner]).aiRole : '') + ', ' + Math.round(d2(h.pos, h.pad.pos)) + ' u from it, recalls ' + (D.stats.recalls - r0) + ', aboard ' + h.seats.map((s) => s.slot < 0 ? '-' : (ctls[s.slot] && ctls[s.slot].bot ? 'bot' : 'human') + s.slot).join(' ') + ', idle ' + h.idleT.toFixed(1) + ')');
    const g = h.seats.find((s) => s.kind === 'gunner' && s.slot >= 0);
    if (g && ctls[g.slot] && ctls[g.slot].pawn.hp > 0 && d2(ctls[g.slot].pawn.pos, h.pos) > 400) throw new Error('the AI gunner was left behind in the field');
    hit('abandoned helicopter with an AI gunner fetched home');
    CONFIG.AI.PILOTS = 1; if (CONFIG.HELI.SECOND) CONFIG.HELI.SECOND.AI = sec0;
  });
}

// ------------------------------------------------------------------ review pass 3: one set piece per fix (docs/REVIEW_SCRIPT_2.md "Round 3")
// node test/mock.mjs 32 450 scenario=review3 humans=4   (each fails on out/review3/before_review3.js: add script=out/review3/before_review3.js)
if (SCEN === 'review3') {
  const grab = (c) => { c.stunt = curPiece.name; c.q = []; c.hold = 0; curPiece.actors.push(c); return c; };
  const after = (name) => until(() => pieces.every((x) => x.name !== name || x.done), 'set piece "' + name + '" to finish', 500);
  const onFoot = (team) => () => everyone().find((c) => !c.bot && c.team === team && !c.stunt && c.pawn.hp > 0 && P(c) && P(c).deployed && P(c).role === 'infantry' && !P(c).heli && P(c).mount < 0);
  // (1) a human joins the battery while an AI crewman runs every gun: the bot leaves the gun he joins (it used to stay frozen there,
  // doing nothing, still counted as the side's AI crew)
  piece('human joins an AI crewman\'s gun', 20, function* () {
    const team = 2, keep = { c: CONFIG.AI.CREWS, s: CONFIG.AI.MAX_ROLE_SHARE };
    CONFIG.AI.CREWS = D.guns[team].length; CONFIG.AI.MAX_ROLE_SHARE = 1;
    const aiGun = (g) => g.crew.some((s) => ctls[s] && ctls[s].bot && P(ctls[s]) && P(ctls[s]).aiRole === 'crew');
    const free = () => everyone().find((c) => !c.bot && c.team === team && !c.stunt && c.pawn.hp > 0 && P(c) && P(c).deployed && !P(c).heli && P(c).mount < 0);
    yield until(free, 'a T human on foot', 60);
    const a = grab(free()); a.god = true;
    putAt(a, baseSpot(team)); yield 0.1;
    say(a, '!infantry'); yield 0.5;                           // the test's T crewman leaves the battery: the AI takes every gun
    yield until(() => D.guns[team].every((g) => g.crew.length === 1 && aiGun(g)), 'an AI crewman alone on every T gun', 120);
    // (overhaul 4) the human walks to that gun and sits at its sight (E): the AI crewman gives way
    const g = D.guns[team].find((x) => aiGun(x) && time >= x.disabledUntil);
    if (!g) throw new Error('no AI-crewed T gun');
    putAt(a, g.seat.pos); yield 0.1; press(a, IN.USE); yield 0.3;
    if (!P(a).board || g.aimer !== a.slot) throw new Error('the human did not get the sight of ' + g.tag + ' (prompt "' + textOf(a.slot, 'mv_prompt_text') + '")');
    const bots = g.crew.filter((s) => ctls[s] && ctls[s].bot);
    if (bots.length) throw new Error('AI crewman ' + bots.join(',') + ' is still on the gun the human joined (aiRole ' + bots.map((s) => P(ctls[s]).aiRole).join(',') + ')');
    yield 1;
    const idle = everyone().filter((c) => c.bot && c.team === team && P(c) && P(c).aiRole === 'crew' && !D.guns[team].some((x) => x.crew.includes(c.slot)));
    if (idle.length) throw new Error('bot ' + idle[0].slot + ' keeps the AI crew role with no gun');
    if (g.aimer !== a.slot) throw new Error('the human lost the sight');
    hit('AI crewman gives way to a human on his gun', D.stats.crewReleased || 0);
    press(a, IN.USE); yield 0.2;
    CONFIG.AI.CREWS = keep.c; CONFIG.AI.MAX_ROLE_SHARE = keep.s;
    say(a, '!infantry');
  });
  // ov5 fix pass (review 5): the on-foot ring rule (CONFIG.RING; 10_util ringOut from the ring's CENTRE LINE, 90_main thinkPlayer): on the
  // wall line nothing happens; past OUT_M a toast, back inside within OUT_S s nothing; staying out a kill after OUT_S s (stats.ringOut);
  // the same for a bot. (A seated man returns before the check: by the code, not tested here.)
  // Overhaul 6 integration (C9): the rule now follows the FOOT line (layout.json map.foot, W2) as well (10_util footOut / playOut). On a
  // FOOT edge that is not on the ring: 150 u past it (behind the rubble, in front of the clip at 170) nothing; 270 u past it (the freed
  // band, still inside the ring wall) the toast, re-entry resets, staying a kill, a bot the same; then 300 u past the ring wall at a river
  // notch (where the FOOT line runs on the ring) the ring rule still tells him.
  piece('on foot outside the ring', 140, function* () {
    yield* holdPiece('on foot outside the ring');      // (24 Dec) with the guns that can shoot now the first round ended inside this piece and the next
    const ring = L.map && L.map.ring, foot = L.map && L.map.foot, R = CONFIG.RING;
    if (!ring || ring.length < 3) throw new Error('no map.ring in layout.json');
    if (!foot || foot.length < 3) throw new Error('no map.foot in layout.json');
    const ringD = (x, y) => Math.max(...ring.map((a0, i) => { const b0 = ring[(i + 1) % ring.length], ex = b0[0] - a0[0], ey = b0[1] - a0[1], l = Math.hypot(ex, ey) || 1; return ((x - a0[0]) * ey - (y - a0[1]) * ex) / l; }));
    const edgeAt = (a0, b0) => { const ex = b0[0] - a0[0], ey = b0[1] - a0[1], l = Math.hypot(ex, ey); return (d) => ({ x: (a0[0] + b0[0]) / 2 + ey / l * d, y: (a0[1] + b0[1]) / 2 - ex / l * d }); };
    // the longest FOOT edge off the ring (a straight side or a chamfer of the rubble line)
    let fe = null, fl = 0;
    for (let i = 0; i < foot.length; i++) {
      const a0 = foot[i], b0 = foot[(i + 1) % foot.length];
      if (Math.abs(ringD(...a0)) < 1 && Math.abs(ringD(...b0)) < 1) continue;
      const l = Math.hypot(b0[0] - a0[0], b0[1] - a0[1]); if (l > fl) { fl = l; fe = [a0, b0]; }
    }
    if (!fe) throw new Error('every FOOT edge is on the ring');
    const at = edgeAt(fe[0], fe[1]), ringAt = edgeAt(ring[0], ring[1]);
    { const q = at(280); if (ringD(q.x, q.y) > -50) throw new Error('the test point 280 u past the FOOT line is not 50 u inside the ring (' + ringD(q.x, q.y).toFixed(0) + ')'); }
    let out0 = D.stats.ringOut || 0; const toasted = (c) => shows(c.slot, 'mv_toast') && /OUT OF BOUNDS/.test(textOf(c.slot, 'mv_toast_text'));
    const walker = () => everyone().find((c) => !c.bot && c.team === 3 && !c.stunt && c.pawn.hp > 0 && P(c) && P(c).deployed && P(c).role === 'infantry' && !P(c).heli && P(c).mount < 0);
    yield until(walker, 'a CT human on foot', 60);
    let a = null, seen = false;      // seen: the toast at any step of a hold (another toast, e.g. a pad's, may replace it within the hold)
    const hold = function* (c, pos, secs) { seen = false; for (let t = 0; t < secs; t += 0.25) { if (!alive(c)) return; putAt(c, pos); yield 0.25; if (toasted(c)) seen = true; } };
    // (integration round 2) a round that ends inside (a)-(c) puts him in the lobby (the round-2 balance build ended one at t 145 in
    // review3): the timer must not carry into the lobby / the new round (90_main resetRound clears it), and (a)-(c) run again, once,
    // with a man of the new round
    let done = false;
    for (let attempt = 0; attempt < 2 && !done; attempt++) {
      if (attempt) { release(curPiece); yield until(walker, 'a CT human on foot in the new round', 60); }      // (4-human runs: let the first man go)
      a = grab(walker()); a.god = false; out0 = D.stats.ringOut || 0;
      const rd0 = D.stats.rounds, ended = () => D.stats.rounds !== rd0 || !P(a).deployed;
      const cut = () => { if (P(a).ringOutAt) throw new Error('the out-of-area timer carried into the lobby / the new round'); hit('foot rule: a round ended in the piece, run again'); return true; };
      // (a) behind the rubble, 150 u past the FOOT line (under FOOT_M; the clip stands at 170): no toast, no kill
      yield* hold(a, at(150), R.OUT_S + 2);
      if (ended()) { cut(); continue; }
      if (!alive(a)) throw new Error('killed standing behind the rubble (150 u past the FOOT line, FOOT_M ' + R.FOOT_M + ')');
      if (P(a).ringOutAt || seen) throw new Error('told "outside" behind the rubble line');
      // (b) out in the freed band 270 u, back inside after OUT_S / 2: the toast, then nothing
      yield* hold(a, at(270), R.OUT_S / 2);
      if (ended()) { cut(); continue; }
      if (!seen || !P(a).ringOutAt) throw new Error('no "OUT OF BOUNDS" toast 270 u past the FOOT line (toast "' + textOf(a.slot, 'mv_toast_text') + '")');
      yield* hold(a, at(-400), R.OUT_S + 2);
      if (ended()) { cut(); continue; }
      if (!alive(a) || (D.stats.ringOut || 0) !== out0) throw new Error('killed after coming back inside within ' + R.OUT_S + ' s');
      if (P(a).ringOutAt) throw new Error('the out-of-area timer did not reset on re-entry');
      // (c) staying in the band: killed after OUT_S s, counted once
      const t0 = time; yield* hold(a, at(270), R.OUT_S + 2);
      if (alive(a) && ended()) { cut(); continue; }
      if (alive(a)) throw new Error('still alive ' + (time - t0).toFixed(1) + ' s in the freed band');
      if ((D.stats.ringOut || 0) !== out0 + 1) throw new Error('stats.ringOut ' + D.stats.ringOut + ', want ' + (out0 + 1));
      done = true;
    }
    if (!done) { hit('foot rule (two rounds ended in the piece: no verdict)'); return; }
    // (d) a bot on foot in the band: the same rule
    // (S5 round 2) not a bot with an AI role: an AI pilot waiting at the pad is put back there every tick (the S5 r2 build picked one)
    const bot = everyone().find((c) => c.bot && !c.stunt && c.pawn.hp > 0 && P(c) && P(c).deployed && P(c).role === 'infantry' && !P(c).heli && P(c).mount < 0 && !P(c).aiRole);
    let botTxt = '';
    if (bot) {
      grab(bot); const tb = time;
      while (alive(bot) && time - tb < R.OUT_S + 3) { putAt(bot, at(280)); yield 0.25; }
      // (S5 round 2) the director may draft him as an AI pilot meanwhile (then he sits hidden at the pad, not outside): no verdict then
      if (alive(bot) && P(bot).aiRole) botTxt = ' (bot drafted)';
      else {
        if (alive(bot)) throw new Error('bot ' + bot.slot + ' still alive ' + (time - tb).toFixed(1) + ' s in the freed band');
        if ((D.stats.ringOut || 0) !== out0 + 2) throw new Error('the bot\'s out-of-area kill was not counted (' + D.stats.ringOut + ')');
        botTxt = ', bot too';
      }
    }
    // (e) past the ring wall itself (300 u beyond its centre line): still told (the river notches' rule)
    for (let attempt = 0, rd = -1; attempt < 3 && rd !== D.stats.rounds; attempt++) {      // (again when the round ended meanwhile: he is in the briefing room then)
      if (attempt) release(curPiece);
      yield until(() => D.game.phase === 'battle' && !D.game.over && walker(), 'a CT human on foot again', 90);
      rd = D.stats.rounds; a = grab(walker()); a.god = true;
      yield* hold(a, at(-400), 6);   // (22 Dec, seed 3) inside first: a man fresh from the briefing room reads "UPGRADE READY", which replaced the toast
      a.god = false;
      yield* hold(a, ringAt(300), R.OUT_S / 2);
    }
    if (!seen || !P(a).ringOutAt) throw new Error('no toast 300 u past the ring wall');
    yield* hold(a, at(-400), 1);
    hit('foot rule: rubble line kept, band toast, re-entry reset, kill after ' + R.OUT_S + ' s' + botTxt + ', ring wall still', D.stats.ringOut);
  });
  // (3) the AI brings a helicopter home for a human who asked at the base and then walked out into the field: it is his, but he is
  // not teleported to the pad (it waits for him / his next deploy)
  piece('helicopter home for a human in the field', 60, function* () {
    yield after('human joins an AI crewman\'s gun');
    const team = 3, keep = { p: CONFIG.AI.PILOTS, s: CONFIG.AI.MAX_ROLE_SHARE };
    CONFIG.AI.PILOTS = 3; CONFIG.AI.MAX_ROLE_SHARE = 1;
    const aiOwned = (h) => h.ai && ctls[h.owner] && ctls[h.owner].bot;
    const free = () => everyone().find((c) => !c.bot && c.team === team && !c.stunt && c.pawn.hp > 0 && P(c) && P(c).deployed && !P(c).heli && P(c).mount < 0 && !P(c).board && !D.helis[team].some((h) => h.owner === c.slot));
    let a = null, x = null;
    // a free (or dead, waiting to respawn) helicopter goes to him at once: then he gives it back, the AI takes it, and he asks again
    // (an AI helicopter standing on its pad is handed over at once, so every AI one must be in the air)
    for (let tries = 0; tries < 20 && !x; tries++) {
      yield until(() => D.helis[team].every((h) => h.owner >= 0 && (!ctls[h.owner] || !ctls[h.owner].bot || h.state === 'flying')) && D.helis[team].some((h) => aiOwned(h) && h.state === 'flying') && (a ? alive(a) : free()), 'every CT helicopter held, the AI ones in the air, a CT human on foot', 200);
      a = a && alive(a) ? a : grab(free()); a.god = true;
      putAt(a, baseSpot(team)); yield 0.1;
      say(a, '!air'); yield 0.3;
      x = D.helis[team].find((h) => h.yieldTo === a.slot);
      if (!x && isAir(P(a))) { say(a, '!infantry'); yield 4; }
      else if (!x) yield 3;                                  // nothing to wait for this time (no AI pilot free to call home): later
    }
    if (!x) throw new Error('no AI helicopter was called home (role ' + P(a).role + '; helicopters ' + D.helis[team].map((h) => h.tag + ':' + h.state + ' owner ' + h.owner + (ctls[h.owner] ? (ctls[h.owner].bot ? ' bot' : ' human') : '') + ' yield ' + h.yieldTo).join(', ') + ')');
    const spot = { x: 1800, y: -1900 }; putAt(a, spot);       // he walks off into the field meanwhile
    const rd0 = D.stats.rounds;      // (fix pass: a round that ends on the way re-creates the airframes: x is then no longer one of them)
    yield until(() => x.owner === a.slot || x.state === 'dead' || D.stats.rounds !== rd0, 'the AI helicopter home and handed over', 150);      // (overhaul 4: he is a PILOT from the !air on: wait for the airframe itself)
    if (D.stats.rounds !== rd0) { hit('helicopter home for a human in the field (round ended on the way)'); CONFIG.AI.PILOTS = keep.p; CONFIG.AI.MAX_ROLE_SHARE = keep.s; return; }
    if (x.state === 'dead') { hit('helicopter home for a human in the field (lost on the way)'); CONFIG.AI.PILOTS = keep.p; CONFIG.AI.MAX_ROLE_SHARE = keep.s; return; }
    yield 0.5;
    const moved = d2(a.pawn.pos, spot);
    if (moved > 50) throw new Error('the waiting human was teleported ' + Math.round(moved) + ' u out of the field (to the pad)');
    if (!D.helis[team].some((h) => h.owner === a.slot) || !isAir(P(a))) throw new Error('the helicopter is not his (owner ' + x.owner + ', role ' + P(a).role + ')');
    hit('helicopter kept for a human in the field, no teleport', D.stats.heliHeld || 0);
    CONFIG.AI.PILOTS = keep.p; CONFIG.AI.MAX_ROLE_SHARE = keep.s;
    say(a, '!infantry');
  });
  // (4) a dead human takes over an AI bot (bot_controllable): the bot gives up its AI role, seat and helicopter at once, the pawn walks
  // at normal size, the human plays it as a deployed infantryman (no briefing room, no teleport); when it falls all is as before
  piece('human takes over an AI bot', 90, function* () {
    yield after('helicopter home for a human in the field'); yield* holdPiece('human takes over an AI bot');
    const team = 2;
    for (const role of ['pilot', 'crew', 'gunner']) {
      // (24 Dec) not a bot another piece holds ("on foot outside the ring" runs beside this one and moved the same bot), and this one is held too
      const pick = () => everyone().find((c) => c.bot && !c.stunt && c.team === team && c.pawn.hp > 0 && P(c) && P(c).aiRole === role && P(c).deployed && (role !== 'pilot' || P(c).heli));
      const free = () => everyone().find((c) => !c.bot && c.team === team && !c.stunt && c.pawn.hp > 0 && P(c) && P(c).deployed && !P(c).heli && P(c).mount < 0 && !P(c).board);
      yield until(() => pick() && free(), 'a T bot with the AI ' + role + ' role seated, and a T human on foot (AI roles now: ' + [...D.players.values()].filter((x) => x.team === team && x.aiRole).map((x) => x.aiRole + (x.deployed ? '' : '-lobby')).join(' ') + '; humans: ' + everyone().filter((c) => !c.bot && c.team === team).map((c) => (c.pawn.hp > 0 ? '' : 'dead-') + (P(c) && P(c).deployed ? P(c).role : 'lobby') + (c.stunt ? '-stunt' : '')).join(' ') + ')', 200);
      const b = pick(), a = grab(free()), bp = b.pawn, where = { ...bp.pos }, h = P(b).heli; b.stunt = curPiece.name; curPiece.actors.push(b);
      a.pawn.hp = 0; die(a.pawn, undefined); yield 0.2;      // dead, spectating: he presses E on the bot
      a.ctrl = bp; bp.driver = a;
      if (hooks.botctl) hooks.botctl({ controller: a });
      yield 0.5;
      const qb = P(b), qa = P(a);
      if (qb.aiRole) throw new Error('the taken-over bot still has the AI ' + qb.aiRole + ' role');
      if (qb.heli || qb.mount >= 0 || (h && h.seats.some((s) => s.slot === b.slot))) throw new Error('the taken-over bot still holds a seat');
      if (D.guns[team].some((g) => g.crew.includes(b.slot))) throw new Error('the taken-over bot is still on a gun crew');
      if ((bp.scale || 1) < 0.5 || bp.mt !== 2) throw new Error('the human plays a ' + ((bp.scale || 1) < 0.5 ? 'shrunk' : 'frozen') + ' pawn');
      if (!qa || !qa.deployed || qa.role !== 'infantry') throw new Error('the human is not a deployed infantryman (' + (qa ? qa.role + (qa.deployed ? '' : ', briefing room') : 'no record') + ')');
      if (role !== 'pilot' && d2(bp.pos, where) > 300) throw new Error('the human was moved ' + Math.round(d2(bp.pos, where)) + ' u on taking over');
      yield until(() => [...D.players.values()].some((x) => x.team === team && x.aiRole === role && x.slot !== b.slot) || role === 'gunner', 'another bot to take the AI ' + role + ' role', 20);
      hit('bot takeover: AI ' + role + ' given up');
      yield 3;
      bp.TakeDamage({ damage: 500, damageTypes: DT.BULLET, damageFlags: DF.FORCE_DEATH });      // the bot's body falls: control ends
      yield 0.1;
      a.ctrl = null; bp.driver = null;
      if (hooks.botctl) hooks.botctl({ controller: a });
      spawn(a);
      yield until(() => a.pawn.hp > 0 && P(a) && P(a).deployed && b.pawn.hp > 0 && P(b) && P(b).deployed, 'both back in their own bodies', 30);
      hit('bot takeover: ended cleanly', D.stats.botReleases || 0);
      a.stunt = ''; a.god = false; b.stunt = ''; curPiece.actors = curPiece.actors.filter((x) => x !== a && x !== b);      // free for the next role
    }
  });
}

// ------------------------------------------------------------------ churn: players come and go in whatever seat they are in
function churn(step) {
  if (step % 150 !== 75) return;
  const list = everyone().filter((c) => !c.spec);
  // every third time someone in a seat, a crew or at a gun is picked on purpose
  const seated = list.filter((c) => { const pr = P(c); return pr && (pr.heli || pr.mount >= 0 || pr.board || pr.crew >= 0 || D.helis[c.team].some((h) => h.owner === c.slot)); });
  const c = (step % 450 === 75 && seated.length ? seated : list)[Math.floor(Math.random() * (step % 450 === 75 && seated.length ? seated : list).length)];
  if (!c) return;
  const kind = ['quit', 'swap-slot', 'team', 'spectate', 'suicide', 'quit'][Math.floor(Math.random() * 6)];
  const pr = P(c), where = pr ? (pr.heli ? (pr.seat === 0 ? (pr.heli.landed ? 'pilot' : 'pilot-air') : 'aboard') : pr.mount >= 0 ? 'mount' : pr.board ? 'board' : pr.crew >= 0 ? 'crew' : pr.deployed ? 'foot' : 'lobby') : 'new';
  stats.churn[kind + ':' + where] = (stats.churn[kind + ':' + where] || 0) + 1;
  if (kind === 'quit') { hooks.disc({ playerSlot: c.slot }); c.pawn.valid = false; ctls[c.slot] = undefined; const bot = c.bot, slot = c.slot; at(1 + Math.random() * 6, () => { if (!ctls[slot]) addPlayer(bot, slot); }); }
  else if (kind === 'swap-slot') { c.pawn.valid = false; const n = new Ctl(c.slot, c.team, c.bot); ctls[c.slot] = n; spawn(n); }      // no disconnect event at all
  else if (kind === 'team') { c.pawn.hp = 0; die(c.pawn, undefined); c.team = other(c.team); }
  else if (kind === 'spectate') { const team = c.team; c.pawn.hp = 0; die(c.pawn, undefined); c.team = 1; c.spec = true; at(4 + Math.random() * 8, () => { if (ctls[c.slot] === c) { c.spec = false; c.team = team; spawn(c); } }); }
  else if (c.pawn.hp > 0) { c.pawn.hp = 0; die(c.pawn, undefined); }
}

// checks that run on a schedule
const checks = [];
function expect(dt, what, fn) { checks.push({ at: time + dt, what, fn }); }

// ------------------------------------------------------------------ the armory is the server's or nobody's (mv-1.6)
// the server took a man's unlock back while he carries its kit (its s1 no longer names it: a plugin that came back with less): by design he
// keeps the weapon in hand until his next deploy, which gives him the class's starting kit (srvState, kitNext). True for that one life
function takenBack(c, pr) {
  const K = CONFIG.KITS[pr.kitNext], due = !!K && !K.unlock && !!plugin;
  if (due && c.takenPawn !== c.pawn && !pr.unlocks.has((CONFIG.KITS[pr.kit] || {}).unlock)) c.takenPawn = c.pawn;
  return due && c.takenPawn === c.pawn;
}
function armoryState(c, pr, screenLive) {
  if (!D.fn.armoryOpen) return;                    // (a build before mv-1.6, script=...)
  const slot = c.slot, eco = D.srv.on && D.srv.eco, K = CONFIG.KITS[pr.kit], see = (t, re) => screenLive && re.test(textOf(slot, t));
  if (!Number.isInteger(pr.rq) || pr.rq < 0 || pr.rq > (plugin ? plugin.cap : 0)) fail('player ' + slot + ' has ' + pr.rq + ' points');
  if (c.bot && (pr.unlocks.size || pr.rq || pr.wear || pr.seatLives)) fail('bot ' + slot + ' has unlocks [' + [...pr.unlocks] + '], ' + pr.rq + ' points, a shop look or an earned seat');
  if (K && K.unlock && !pr.unlocks.has(K.unlock) && !takenBack(c, pr)) fail('player ' + slot + ' has the ' + pr.kit + ' kit without the unlock');
  if (!plugin && pr.unlocks.size) fail('player ' + slot + ' has the unlocks [' + [...pr.unlocks] + '] with no plugin');
  if (eco) { c.ecoAt = time; return; }
  if (pr.rq || pr.armory || D.fn.armoryOpen()) fail('player ' + slot + ' sees an armory without the server\'s economy: ' + pr.rq + ' points, card ' + pr.armory);
  if (time - (c.ecoAt || -9) < 1 || c.bot) return;           // (the class tag is drawn again within a second)
  if (see('mv_st_role', /PTS$/) && (pr.deployed || pr.deployedAt > reloadedAt) && shows(slot, 'mv_status')) fail('points in the class tag without the server\'s economy: "' + textOf(slot, 'mv_st_role') + '" (player ' + slot + ', ' + (c.pawn.hp <= 0 ? 'dead' : pr.deployed ? 'deployed' : 'briefing room') + (time - reloadedAt < 30 ? ', script reloaded' : '') + ', t ' + time.toFixed(1) + ')');
  if (see('mv_info_title', /^ARMORY/) && shows(slot, 'mv_info')) fail('the armory card without the server\'s economy (player ' + slot + ')');
  if (see('mv_prompt_text', /ARMORY|^(HOLD )?E  BUY/) && shows(slot, 'mv_prompt')) fail('an armory prompt without the server\'s economy: "' + textOf(slot, 'mv_prompt_text') + '" (player ' + slot + ')');
}

// ------------------------------------------------------------------ invariants: nothing a player left may still point at them
function invariants() {
  const seen = (slot) => { const c = ctls[slot]; return c && !c.spec && !c.gone ? c : null; };
  for (const t of [2, 3]) {
    for (const h of D.helis[t]) {
      if (!fin(h.pos) || !fin(h.vel) || ![h.yaw, h.pitch, h.roll, h.hp].every(Number.isFinite)) fail('helicopter ' + h.tag + ' has a non-finite state');
      if (h.state === 'flying') maxAlt = Math.max(maxAlt, h.pos.z - ground(h.pos.x, h.pos.y));
      if (h.state === 'flying') for (const k of (L.outcrops || [])) { const dd = Math.hypot(h.pos.x - k.x, h.pos.y - k.y); if (dd < k.r + 400) { outcropSeen.passes++; if (dd < k.r) { outcropSeen.minClear = Math.min(outcropSeen.minClear, h.pos.z - k.top); if (h.pos.z < k.top) { outcropSeen.inside++; const ai_ = h.owner >= 0 && ctls[h.owner] && ctls[h.owner].bot; if (ai_) fail('AI helicopter ' + h.tag + ' inside the karst outcrop at (' + k.x + ', ' + k.y + '): z ' + h.pos.z.toFixed(0) + ' under its top ' + k.top.toFixed(0)); else outcropSeen.driver = (outcropSeen.driver || 0) + 1; } } } }
      h.seats.forEach((s, i) => { if (s.slot >= 0) { const q = D.players.get(s.slot); if (!q || q.heli !== h || q.seat !== i) fail('seat ' + i + ' of ' + h.tag + ' points at a player who is not in it'); else if (q.team !== t) fail('seat ' + i + ' of ' + h.tag + ' holds an enemy'); } });
      if (h.owner >= 0) { const q = D.players.get(h.owner); if (!q || !seen(h.owner)) fail('helicopter ' + h.tag + ' is owned by slot ' + h.owner + ' who is gone'); else if (q.team !== t || !(q.role === 'air' || (!q.bot && q.cls === 'pilot'))) fail('helicopter ' + h.tag + ' is owned by a player who is ' + q.role + '/' + q.cls + ' on team ' + q.team); }   // (overhaul 4: a human owner is a PILOT by class)
      if (h.yieldTo >= 0 && !D.players.get(h.yieldTo)) fail('helicopter ' + h.tag + ' waits for a player who is gone');
      if (h.hp < 0 || h.hp > h.maxHp + 1e-6) fail('helicopter ' + h.tag + ' health ' + h.hp);
      if (h.rockets < 0 || h.rockets > h.M.ROCKETS) fail('helicopter ' + h.tag + ' rockets ' + h.rockets);
    }
    for (const g of D.guns[t]) {
      if (g.crew.length > CONFIG.ROLES.ARTY_CREW) fail('gun ' + g.tag + ' has ' + g.crew.length + ' crew');
      for (const s of g.crew) { const q = D.players.get(s); if (!q || !seen(s)) fail('gun ' + g.tag + ' crew slot ' + s + ' is gone'); else if (q.team !== t || q.role !== 'artillery' || q.crew !== g.k) fail('gun ' + g.tag + ' lists slot ' + s + ' who is ' + q.role + ' / crew ' + q.crew + ' / team ' + q.team); }
      if (g.aimer >= 0) { const q = D.players.get(g.aimer); if (!q || !q.board || q.crew !== g.k || q.team !== t) fail('gun ' + g.tag + ' board is held by slot ' + g.aimer + ' who is not at it'); }
      if (g.loaded.length > CONFIG.ARTY.MAX_LOAD[t]) fail('gun ' + g.tag + ' holds ' + g.loaded.length + ' rounds');
      if (![g.yaw, g.pitch].every(Number.isFinite)) fail('gun ' + g.tag + ' has a non-finite lay');
    }
    for (const m of D.missions[t]) { const q = D.players.get(m.owner); if (!q || q.team !== t) fail('a fire mission of team ' + t + ' belongs to slot ' + m.owner + ' who is gone or changed sides'); }
    if (!(D.game.tickets[t] >= 0) || !Number.isInteger(D.game.tickets[t])) fail('tickets ' + D.game.tickets[t]);
  }
  D.mounts.forEach((m, i) => { if (m.user >= 0) { const q = D.players.get(m.user); if (!q || q.mount !== i || !seen(m.user)) fail('emplaced gun ' + m.n + ' is held by slot ' + m.user + ' who is not on it'); } });
  for (const f of D.flags) if (!(f.prog >= 0 && f.prog <= 1.0001) || ![0, 2, 3].includes(f.owner)) fail('flag ' + f.id + ' state ' + f.prog + ' / ' + f.owner);
  for (const [slot, pr] of D.players) {
    const c = ctls[slot];
    if (!c) { if (pr.ctl) fail('the script still knows slot ' + slot + ' after it emptied'); continue; }
    if (c.gone) { if (pr.ctl || pr.team || pr.aiRole) fail('the script still plays slot ' + slot + ' after its player left (controller left behind, ' + (pr.aiRole ? 'AI ' + pr.aiRole : pr.role) + ')'); continue; }
    // a screen the script does not draw on yet (a slot that just changed hands: in CS2 that is a new client with a fresh HUD; this stand-in
    // keeps the old occupant's panels until the script resets them, which it does once the client is ready, playtest 1)
    const screenLive = !c.bot && !loading.has(slot) && !pr.hudDirty && (pr.hudReady === undefined || pr.hudReady || time - (pr.seenAt || 0) >= (CONFIG.HUDRUN ? CONFIG.HUDRUN.READY : 0)) && time >= (pr.hudBlockUntil || 0);
    // a panel shown with no text: its text went with a HUD reset (round restart, slot change) while the timer that shows it ran on
    if (screenLive) {
      const st = hudState.get(slot);
      for (const [panel, text] of [['mv_banner', 'mv_banner_title'], ['mv_toast', 'mv_toast_text'], ['mv_info', 'mv_info_title']])
        if (shows(slot, panel) && !(st && st.has(text + '$'))) fail('player ' + slot + ' sees an empty ' + panel + ' (round ' + stats.rounds + ', t ' + time.toFixed(0) + ')');
    }
    if (pr.heli && pr.heli.seats[pr.seat].slot !== slot) fail('player ' + slot + ' thinks it is in a seat it does not hold');
    if (pr.mount >= 0 && D.mounts[pr.mount].user !== slot) fail('player ' + slot + ' thinks it mans a gun it does not hold');
    if (pr.aiRole) { aiSeen[pr.aiRole] = aiSeen[pr.aiRole] || (pr.aiRole === 'crew' ? D.stats.aiShots > 0 : pr.aiRole === 'pilot' ? !!pr.heli && pr.heli.state === 'flying' : D.stats.aiGunTicks > 0); if (!LOWPOP && !BAL && HUMANS < 0 && !FUZZ && SCEN !== 'churn' && SCEN !== 'chaos') aiWhenCrowded = true; }
    if (pr.aiRole && !c.bot) fail('a human has an AI role');
    // (fix pass 3) no AI gunner kept on a dead / falling airframe past one director tick (he was re-seated on it in the tick he was let go)
    if (pr.aiRole === 'gunner' && pr.aiGun && pr.aiGun.heli && !pr.heli && ['dead', 'crashing'].includes(pr.aiGun.heli.state)) {
      if (gunDead[slot] === undefined) gunDead[slot] = time;
      else if (time - gunDead[slot] > CONFIG.AI.DIRECTOR_EVERY + 0.5) fail('AI gunner ' + slot + ' held on a ' + pr.aiGun.heli.state + ' airframe for ' + (time - gunDead[slot]).toFixed(1) + ' s');
    } else delete gunDead[slot];
    armoryState(c, pr, screenLive);
    // (overhaul 6, S2) a human PILOT holds a pilot seat, bought or earned (a bot's PILOT is the AI director's)
    if (!c.bot && pr.cls === 'pilot' && CONFIG.GAME.CLASSES.pilot.unlock && !pr.heli && D.fn.classLocked(pr, 'pilot') && (pr.deployed || pr.deployedAt > reloadedAt)) fail('player ' + slot + ' is PILOT without the pilot seat (' + (c.pawn.hp <= 0 ? 'dead' : pr.deployed ? 'deployed' : 'briefing room') + (c.ctrl ? ', plays a bot' : '') + ', t ' + time.toFixed(1) + ')');
    if (c.bot && pr.msnTok > 0 && CONFIG.ARTY.STREAK && !CONFIG.ARTY.STREAK.BOTS) fail('bot ' + slot + ' earned a fire mission');
    if (pr.chute && (pr.heli || pr.mount >= 0 || pr.board || !pr.deployed || !(c.pawn.hp > 0))) fail('player ' + slot + ' hangs under a parachute ' + (pr.heli ? 'in a seat' : !pr.deployed ? 'in the briefing room' : 'at a gun or dead'));
    if (pr.crew >= 0 && pr.role !== 'artillery' && !pr.board) fail('player ' + slot + ' has a gun index but is ' + pr.role + ' and not at a sight');
    if (c.spec || c.pawn.hp <= 0 || c.pawn.driver) continue;      // (a body a human plays: its seat is in his record)
    const p = c.pawn, seated = !!pr.heli;
    if (!fin(p.pos)) fail('pawn ' + slot + ' non-finite');
    if (seated !== ((p.scale || 1) < 0.5)) fail('pawn ' + slot + (seated ? ' is aboard but not hidden' : ' is shrunk but not aboard (' + (pr.deployed ? 'deployed' : 'lobby') + ')'));
    const parked = seated || pr.mount >= 0 || pr.board || pr.aiRole === 'crew';
    if (!parked && p.mt !== 2) fail('pawn ' + slot + ' is frozen with no seat (' + (pr.deployed ? pr.role : 'lobby') + ', t ' + time.toFixed(0) + ')');
    if (p.cam && p.cam.mode !== 0 && !seated && pr.mount < 0) fail('pawn ' + slot + ' is on a seat camera with no seat');
    // (overhaul 1: a human door / chin gunner also holds the side's MG with an empty clip, CONFIG.HELI.GUNNER_HELD "dummy")
    const heldOk = seated && pr.heldGun && CONFIG.HELI.GUNNER_HELD && CONFIG.HELI.GUNNER_HELD !== 'off' && pr.heli.seats[pr.seat] && pr.heli.seats[pr.seat].kind === 'gunner';
    // (S4) a helicopter seat holds no knife (its swing sparked off the hull): the held gun or nothing. (S4 review R3) bots in helicopter seats are checked too.
    // (integration, C16) a gun / board seat holds nothing either (it kept the knife until then: MOUSE1 swung it into the gun / the table)
    if ((seated || (!c.bot && pr.deployed && (pr.mount >= 0 || pr.board))) && p.weapons.length !== (seated && heldOk ? 1 : 0)) fail('player ' + slot + ' holds ' + p.weapons.length + ' weapons in a seat' + (heldOk ? ' (the held gun alone expected)' : seated ? ' (none expected aboard)' : '') + ' [' + p.weapons.map((w) => w.n).join(',') + (seated ? ' ' + pr.heli.seats[pr.seat].kind : pr.mount >= 0 ? ' mount' : ' board') + (pr.heldGun ? ' held ' + pr.heldGun : '') + ']');
    if (heldOk) { const w = p.FindWeapon(pr.heldGun); if (!w) fail('player ' + slot + ': heldGun ' + pr.heldGun + ' not in his hands'); else if (w.clip !== 0 || w.reserve !== 0) fail('player ' + slot + ': the held gunner MG has ammo (' + w.clip + '/' + w.reserve + ')'); }
    if (!seated && pr.heldGun) fail('player ' + slot + ' left the seat with heldGun ' + pr.heldGun + ' still set');
    if (!c.bot && pr.deployed && !parked && p.weapons.length < 2) fail('player ' + slot + ' on foot holds ' + p.weapons.length + ' weapon(s)');
    // (S2) a weapon only an unlock kit gives (on his side), held without the unlock
    for (const [k, K] of Object.entries(CONFIG.KITS)) {
      if (!K.unlock || !K.weapon) continue;
      const cls = K.weapon[c.team]; if (!cls || Object.values(CONFIG.KITS).some((F) => !F.unlock && F.weapon && F.weapon[c.team] === cls)) continue;
      // (after a script reload, and a round the script had to restart by itself, every pawn keeps what it holds, and every record its class, until the next deploy a few seconds later)
      if (p.FindWeapon(cls) && !pr.unlocks.has(K.unlock) && !takenBack(c, pr) && (pr.deployed || (p.bornAt > reloadedAt && !process.env.MOCK_NORESTART))) fail('player ' + slot + ' holds ' + cls + ' (' + k + ') without the unlock (kit ' + pr.kit + ', next ' + pr.kitNext + ', ' + pr.cls + ', ' + (pr.deployed ? 'deployed' : 'briefing room') + ')');
    }
    // (a client still loading has no HUD yet; one whose HUD call failed is sent everything again after its short wait: playtest 1)
    if (!c.bot && pr.deployed && !pr.hudOff && !pr.heli && !pr.board && !shows(slot, 'mv_obj') && !loading.has(slot)) { if (Math.max(pr.deployedAt || 0, (pr.hudBlockUntil || 0) + 1, (pr.seenAt || 0) + (CONFIG.HUDRUN ? CONFIG.HUDRUN.READY : 0) + 1) + 1 < time) fail('player ' + slot + ' is deployed without the objective bar'); }
    if (screenLive && !pr.heli && shows(slot, 'mv_fly')) fail('player ' + slot + ' sees the flight instruments on foot');
    if (screenLive && !pr.board && shows(slot, 'mv_board')) fail('player ' + slot + ' sees the plotting board away from it');
  }
  // (fix pass 3) the AI gunner budget: never more than AI.GUNNERS a side; while the side's solo-AI airframe (HELI_GUNNER false) is flown
  // by a bot and no human has flown it this run, the emplaced AI gunners stay within GUNNERS - 1
  for (const t of [2, 3]) {
    const gs = [...D.players.values()].filter((q) => q.team === t && q.aiRole === 'gunner');
    if (gs.length > CONFIG.AI.GUNNERS) fail('team ' + t + ' has ' + gs.length + ' AI gunners (GUNNERS ' + CONFIG.AI.GUNNERS + ')');
    for (const h of D.helis[t]) {
      const ow = h.owner >= 0 ? D.players.get(h.owner) : null, solo = h.M && h.M.AI && h.M.AI.HELI_GUNNER === false;
      const s0 = h.seats && h.seats[0] && h.seats[0].slot >= 0 ? ctls[h.seats[0].slot] : null;
      // (overhaul 4: a human PILOT flies without owning the airframe; a side with a human PILOT counts as the old human owner did)
      if (solo && ((ow && !ow.bot) || (s0 && !s0.bot) || everyone().some((c) => !c.bot && c.team === t && P(c) && (P(c).cls === 'pilot' || jobOf(c) === 'pilot')))) humanFlewSolo[t] = true;      // (the pilot job's !air: the old owner was set at once)
      if (solo && ow && ow.bot && ow.aiRole === 'pilot') {
        if (h.state === 'flying') soloFly[t] = (soloFly[t] || 0) + (CH.on ? 1 : 16) * DTICK;   // (invariants run every 16 ticks, in chaos every tick)
        const em = gs.filter((q) => q.aiGun && q.aiGun.mount).length;
        if (!humanFlewSolo[t] && em > CONFIG.AI.GUNNERS - 1) fail('team ' + t + ': ' + em + ' emplaced AI gunners while its ' + h.M.label + ' flies solo (limit ' + (CONFIG.AI.GUNNERS - 1) + ')');
      }
    }
  }
}

// ---- the events for the server's credits (srvEvent, 27_server.js), checked in every run with the stand-in plugin that names "credits".
// The map's own points are the yardstick: a human's `earn <why>` line must be followed at once by his event of the same deed, and an event
// must come right after such a line (or alone, when the script keeps the points itself). Not within 0.5 s of a change of the round's end or
// of the plugin's features (plugin.flips), when lines of the old state are still in the queue. "roundwon" is checked against the mock's own
// list of who had deployed for the winners.
const EV_WHY = { kill: 'kill', assist: 'assist', capture: 'capture', defend: 'defend', heli: 'aircraft', gun: 'gun', fo: 'spotter', repair: 'repair', resupply: 'resupply', field: 'field', heal: 'heal' };
// what killed him, by the engine: every kill line must say it in the server's words (WarfareMode docs/CONTRACT.md section 19)
const killsOf = [], HOWS = ['small', 'sniper', 'knife', 'grenade', 'launcher', 'mounted', 'aagun', 'artillery', 'airgun', 'airrocket', 'airmissile', 'other'];
const evEnds = []; let evOver = false, evD = null, evRound = -1, evQueue = 0;
function eventWatch() {
  if (plugin.real || !D || !D.game || !D.srv) return;
  evQueue = Math.max(evQueue, D.srv.queue.length);
  const over = !!D.game.over;
  // (points a test hands out itself have no deed behind them: that moment is not judged)
  if (evD !== D) { const f = D.fn.reqEarn; D.fn.reqEarn = (...a) => { plugin.flips.push(time); return f(...a); }; }
  if (evD !== D || evRound !== D.stats.rounds) { if (evD !== D) evOver = over; evD = D; evRound = D.stats.rounds; for (const c of everyone()) c.evSide = 0; }
  for (const c of everyone()) { const q = P(c); if (!c.bot && q && q.deployed && q.team === c.team && !(over && q.deployedAt >= D.game.overAt) && c.evSide !== c.team) { c.evSide = c.team; c.evSideAt = q.deployedAt; } }
  if (over && !evOver && /cred/.test(plugin.mode)) {
    const w = D.game.winner;
    evEnds.push({ t: time, w, want: everyone().filter((c) => !c.bot && P(c) && w && P(c).team === w && c.evSide === w && time - c.evSideAt >= CONFIG.SERVER.WIN_SECS && !P(c).afk).map((c) => c.slot) });
  }
  evOver = over;
}
function eventCheck() {
  if (plugin.real) { plugin.finish(); return; }
  if (!plugin.log.length) return;
  const L = plugin.log, by = {}, bad = [], calm = (t) => !plugin.flips.some((f) => Math.abs(f - t) < 0.5);
  L.forEach((l, i) => {
    const [slot, op, x] = l.w, over = /over/.test(l.mode), cred = /cred/.test(l.mode);
    if (op === 'ev') by[x] = (by[x] || 0) + (+l.w[3] || 1);
    if (!calm(l.t)) return;
    const say1 = () => 't ' + l.t.toFixed(2) + ' [' + l.mode.trim() + '] ' + l.w.join(' ');
    if (op === 'earn' && EV_WHY[x]) {
      const nx = L[i + 1], n = nx && nx.w[2] === 'bounty' ? L[i + 2] : nx, ok = n && n.w[0] === slot && n.w[1] === 'ev' && (n.w[2] === EV_WHY[x] || (x === 'kill' && n.w[2] === 'killbot'));
      if (cred && !over && !ok) bad.push('no event after ' + say1()); if ((!cred || over) && ok) bad.push('an event although off or after the round: ' + say1());
    }
    if (op === 'ev') {
      if (!cred) bad.push('an event without the feature: ' + say1()); else if (over !== (x === 'roundwon')) bad.push('an event at the wrong time: ' + say1());
      const b1 = L[i - 1], b = b1 && b1.w[2] === 'bounty' ? L[i - 2] : b1, ok = b && b.w[0] === slot && b.w[1] === 'earn' && (EV_WHY[b.w[2]] === x || (b.w[2] === 'kill' && x === 'killbot'));
      if (x !== 'roundwon' && /eco/.test(l.mode) && !ok) bad.push('an event with no points line before it: ' + say1());
    }
  });
  // each kill line: a word for the weapon that agrees with the engine's, and a class of the plugin's profile
  const hows = {};
  for (const l of L) if (l.w[1] === 'ev' && /^kill/.test(l.w[2])) {
    const [slot, , , n, how, cls] = l.w, k = killsOf.filter((q) => q[1] === +slot && l.t - q[0] >= -1e-6 && l.t - q[0] < 0.2).map((q) => q[2]); hows[how + ' ' + cls] = (hows[how + ' ' + cls] || 0) + 1;
    if (SCEN === 'events') continue;                            // (that scenario checks its own, and sends some by hand)
    if (n !== '1' || !HOWS.includes(how) || !CONFIG.SHOP.KEYS.includes(cls)) bad.push('a kill line without its words: ' + l.w.join(' '));
    const own = (w) => (!w ? !['sniper', 'knife', 'grenade'].includes(how) : how === (/grenade|molotov/.test(w) ? 'grenade' : /knife/.test(w) ? 'knife' : /ssg08|awp|scar20|g3sg1/.test(w) ? 'sniper' : 'small'));
    if (k.length && !k.some(own)) bad.push('t ' + l.t.toFixed(2) + ' ' + l.w.join(' ') + ': the engine says ' + (k.join(', ') || 'no weapon'));
  }
  if (!JSONONLY && Object.keys(hows).length) console.log('kills by weapon and class: ' + JSON.stringify(hows));
  for (const e of evEnds) {
    if (time - e.t < 1) continue;
    const got = L.filter((l) => l.w[1] === 'ev' && l.w[2] === 'roundwon' && l.t >= e.t - 0.1 && l.t < e.t + 1).map((l) => +l.w[0]).sort((a, b) => a - b);
    if (got.join() !== e.want.join()) bad.push('round end at t ' + e.t.toFixed(1) + ' (winner ' + e.w + '): roundwon for slots [' + got + '], expected [' + e.want + ']');
  }
  if (plugin.names && [...plugin.names].join() !== CONFIG.SERVER.EVENTS.join()) bad.push('the plugin knows the events ' + [...plugin.names]);
  if (!plugin.credOn() && (plugin.stats.ops.events || plugin.stats.ops.ev) && !['shop', 'events', 'chaos'].includes(SCEN)) bad.push('event lines to a plugin without credits: ' + JSON.stringify(plugin.stats.ops));
  const cap = CONFIG.SERVER.LINES_PER_TICK;
  if (plugin.maxTickLines > cap) bad.push(plugin.maxTickLines + ' lines in one tick (at most ' + cap + ')');
  if (evQueue >= 600) bad.push('the line queue reached ' + evQueue + ' (lines were dropped)');
  if (!JSONONLY) console.log('server events: ' + JSON.stringify(by) + '; round ends checked ' + evEnds.length + '; all lines ' + L.length + ' = ' + (L.length / Math.max(1, time)).toFixed(1) + ' a second, ev ' + (L.filter((l) => l.w[1] === 'ev').length / Math.max(1, time)).toFixed(2) + '; most in a tick ' + plugin.maxTickLines + ' of ' + cap + ', longest queue ' + evQueue);
  for (const b of bad.slice(0, 8)) fail('server events: ' + b);
  if (bad.length > 8) fail('server events: ' + (bad.length - 8) + ' more');
}

// ------------------------------------------------------------------ run
let thinkMs = 0, thinkMax = 0, thinkN = 0, slow = 0;
const DTICK = 1 / 64;
const ticketsStart = CONFIG.CONQUEST.TICKETS;
const gunDead = {}, humanFlewSolo = {}, soloFly = {};   // (fix pass 3) AI gunner / solo Apache assertions
let lowpopWindows = 0;      // (overhaul 6 final fix) ask windows that stayed inside one round with an AI pilot to hand over
let ticketsMoved = false, aiSeen = { pilot: false, gunner: false, crew: false }, aiWhenCrowded = false, maxAlt = 0, balDone = null;
const ownTime = {};      // flag id -> seconds held by nobody / T / CT (balance report)
const aiUp = { n: 0, pilot: { 2: 0, 3: 0 }, gunner: { 2: 0, 3: 0 }, crew: { 2: 0, 3: 0 } };
const contestTime = {}, capsBy = {}, lastOwner = {};
const pilotWhy = {};     // balance report: where each side's AI pilot spends the round (seconds per state, both sides summed)
function pilotState(t) {
  const bots = [...D.players.values()].filter((q) => q.team === t && q.bot && q.aiRole === 'pilot');
  if (!bots.length) return 'no AI pilot';
  let best = 'no AI pilot', rank = -1;
  const order = ['no AI pilot', 'bot dead / briefing', 'helicopter dead', 'not aboard', 'pad: repair', 'pad: re-arm', 'pad: hold', 'take-off', 'flying'];
  for (const q of bots) {
    const c = ctls[q.slot], h = D.helis[t].find((x) => x.owner === q.slot);
    let k;
    if (!c || c.pawn.hp <= 0 || !q.deployed) k = 'bot dead / briefing';
    else if (!h || h.state === 'dead' || h.state === 'crashing') k = 'helicopter dead';
    else if (q.heli !== h) k = 'not aboard';
    else if (h.state === 'flying') k = h.ai && h.ai.state === 'takeoff' ? 'take-off' : 'flying';
    else k = h.hp < h.maxHp ? 'pad: repair' : h.rockets < h.M.ROCKETS ? 'pad: re-arm' : 'pad: hold';
    if (order.indexOf(k) > rank) { rank = order.indexOf(k); best = k; }
  }
  return best;
}      // flag id -> seconds both teams stood in it; flag id -> captures by T / CT (balance report)
// node test/mock.mjs 12 240 scenario=pt1 humans=4   playtest 1 (docs/FIX_PT1_S.md). Add script=out/pt1/before_pt1.js to watch the
// pass-1 build fail each piece. Runs with the real capture time and hudthrow=1 (HUD calls for a client still loading throw).
// node test/mock.mjs 14 300 scenario=weapons humans=6   batch G (docs/WEAPONS.md, docs/FIX_PT1_G.md): requisition and the armory
// ---- overhaul 6, S1: the server plugin bridge (the stand-in plugin of test/mock_plugin.mjs). humans=6.
// with three humans a side all of them may sit in a helicopter for minutes: after 15 s one of them is sent back to the briefing room and comes out on foot
function* fetchOne(team, not, free, ok) {      // ok: only such a man will do (it used to fetch another one, and the wait went on)
  const t0 = time; yield until(() => free() || time > t0 + 15, 'a human on foot', 20); if (free()) return;
  const c = everyone().find((x) => !x.bot && x.team === team && !x.stunt && x !== not && x.pawn.hp > 0 && P(x) && P(x).cls !== 'pilot' && jobOf(x) !== 'pilot' && (!ok || ok(x))); if (!c) return;
  c.stunt = 'fetched'; c.q = []; c.hold = 0; if (P(c).heli) { D.fn.unseat(P(c), c.pawn, 'exit'); yield 0.1; } P(c).protectUntil = 0; c.pawn.TakeDamage({ damage: 500, damageTypes: DT.BULLET, damageFlags: DF.FORCE_DEATH });
  yield until(() => c.gone || (c.pawn.hp > 0 && P(c) && P(c).deployed), 'the fetched man back in the field', 60); c.stunt = '';
}
if (SCEN === 'server') {
  const grab = (c) => { c.stunt = curPiece.name; c.q = []; c.hold = 0; curPiece.actors.push(c); return c; };
  const after = (name) => until(() => pieces.every((x) => x.name !== name || x.done), 'set piece "' + name + '" to finish', 400);
  const onFootInf = (c) => { const q = P(c); return !!q && q.deployed && q.role === 'infantry' && !q.heli && q.mount < 0 && !q.board && c.pawn.hp > 0; };
  const anyHuman = (team, not) => everyone().find((c) => !c.bot && c.team === team && !c.stunt && c !== not && c.pawn.hp > 0 && P(c) && P(c).deployed && !P(c).heli && P(c).mount < 0 && !P(c).board && !isAir(P(c)));
  function* infantryman(team, not) {
    yield* fetchOne(team, not, () => anyHuman(team, not));
    yield until(() => anyHuman(team, not), 'a deployed human of team ' + team + ' on foot', 120);
    const a = grab(anyHuman(team, not)); a.god = true;
    putAt(a, baseSpot(team)); yield 0.1;
    for (let k = 0; ; k++) { if (onFootInf(a)) return a; if (k > 80) throw new Error('human ' + a.slot + ' not on foot as infantry'); if (k % 20 === 10) { putAt(a, baseSpot(team)); say(a, '!infantry'); } yield 0.25; }
  }
  const enemyBot = (team) => everyone().find((c) => c.bot && c.team === other(team) && c.pawn.hp > 0 && P(c) && P(c).deployed && !P(c).aiRole && !P(c).heli);
  const acc = (c) => plugin.acc(c.slot);
  const mirror = (c, what) => { const a = acc(c), q = P(c); if (!a) throw new Error(what + ': the plugin has no account for slot ' + c.slot);
    const mine = [...q.unlocks].sort().join(','), its = [...a.unlocks, ...a.nades].sort().join(',');
    if (q.rq !== a.points || mine !== its) throw new Error(what + ': script ' + q.rq + ' [' + mine + '] vs plugin ' + a.points + ' [' + its + ']'); };
  piece('plugin handshake', 3, function* () {
    yield until(() => D.srv.on, 'the script in server mode', 10);
    if (!D.srv.skins) throw new Error('the plugin offers the skins (on flag 1) but the script did not take them');
    if (!plugin.stats.ops.hello) throw new Error('no hello line');
    // (mv-1.6) the map has no round-point numbers: cap, carry and keep are 0, so the plugin's own hold and c1 names every price
    if (plugin.cap !== 45 || plugin.carry !== 6 || plugin.keep !== 900 || !plugin.ownPrices) throw new Error('the hello changed the plugin\'s cap / carry / keep: ' + [plugin.cap, plugin.carry, plugin.keep]);
    if (Object.keys(COSTS).some((id) => D.fn.costOf(id) !== COSTS[id])) throw new Error('the prices of c1: ' + JSON.stringify(D.srv.costs));
    hit('S1 handshake: hello -> on (skins flag), no numbers from the map, every price from c1');
  });
  piece('points live in the plugin', 12, function* () {
    yield after('plugin handshake');
    const a = yield* infantryman(3);
    yield until(() => enemyBot(3), 'an enemy bot deployed', 60);
    const v = enemyBot(3); P(v).protectUntil = 0;
    plugin.setPoints(a.slot, 0); yield 0.1;
    closeIn(v, a); v.pawn.TakeDamage({ damage: 500, damageTypes: DT.BULLET, attacker: a.pawn, weapon: new Weapon('weapon_m4a1', a.pawn) });
    yield 0.2;
    if (acc(a).points !== RATES.kill) throw new Error('the plugin has ' + acc(a).points + ' for a kill (want ' + RATES.kill + ')');
    mirror(a, 'after a kill');
    // the plugin's rate wins (a server's own Rates): kill = 5
    plugin.rules.rates.kill = 5; plugin.setPoints(a.slot, acc(a).points); yield 0.1;
    yield until(() => enemyBot(3), 'an enemy bot deployed', 60);
    const w = enemyBot(3); P(w).protectUntil = 0;
    const before = acc(a).points;
    closeIn(w, a); w.pawn.TakeDamage({ damage: 500, damageTypes: DT.BULLET, attacker: a.pawn, weapon: new Weapon('weapon_m4a1', a.pawn) });
    yield 0.2;
    delete plugin.rules.rates.kill;
    if (acc(a).points - before !== 5) throw new Error('the plugin rate 5 gave ' + (acc(a).points - before));
    mirror(a, 'after a kill at the plugin rate');
    // (review S1-R6b) an input with no entity while the last mailbox is still alive (spawn: 0.5 s; rename: always): dropped, not
    // applied a second time (the payload's sequence number was read already)
    plugin.state(a.slot, 0, 'again');
    const g0 = D.srv.got, st0 = D.srv.stale, rq0 = P(a).rq;
    plugin.setPoints(a.slot, rq0 + 7, true);                 // the plugin's balance moves on quietly: a stale re-read must not show 7 less
    hooks.inputs.mv_srv({});
    if (D.srv.got !== g0 || D.srv.stale !== st0 + 1 || P(a).rq !== rq0) throw new Error('an old payload read again (got ' + (D.srv.got - g0) + ', stale ' + (D.srv.stale - st0) + ')');
    plugin.state(a.slot, 0, 'resync'); yield 0.1; mirror(a, 'after the stale input');
    hit('S1 points: kill earned in the plugin, script mirror equal, plugin rate wins');
  });
  piece('buying through the plugin', 30, function* () {
    yield after('points live in the plugin');
    const a = yield* infantryman(3);
    plugin.setPoints(a.slot, 30); yield 0.1;
    if (P(a).rq !== 30) throw new Error('s1 did not set the mirror (' + P(a).rq + ')');
    say(a, '!armory frag'); yield 0.3;
    if (!acc(a).nades.has('frag') || acc(a).points !== 30 - COSTS.frag) throw new Error('the plugin did not sell the frag (' + acc(a).points + ', ' + JSON.stringify(plugin.nadeNo) + ')');
    if (!P(a).unlocks.has('frag') || !a.pawn.FindWeapon('weapon_hegrenade')) throw new Error('the script did not get the frag after b1');
    mirror(a, 'after the frag');
    // the plugin says no although the mirror says yes (its balance is lower): nothing given, the mirror is put right
    plugin.setPoints(a.slot, 3, true); P(a).rq = 30;
    const n0 = D.stats.reqDenied;
    say(a, '!armory awp'); yield 0.3;
    if (P(a).unlocks.has('awp') || acc(a).unlocks.has('awp')) throw new Error('an AWP the plugin refused');
    if (D.stats.reqDenied <= n0) throw new Error('the refusal was not counted');
    if (P(a).rq !== 3) throw new Error('the mirror was not put right after the refusal (' + P(a).rq + ')');
    // a kit unlock at the rack: issued when the answer comes
    plugin.setPoints(a.slot, 30); yield 0.1;
    putAt(a, world.get('mv_kit_ct').pos); yield 0.2;
    say(a, '!armory m4s'); yield 0.4;
    if (!P(a).unlocks.has('rifle')) throw new Error('no rifle after the plugin sold it');
    if (P(a).kit !== 'm4s' || !a.pawn.FindWeapon('weapon_m4a1_silencer')) throw new Error('the M4A1-S pick did not reach the issue through b1 (kit ' + P(a).kit + ')');
    mirror(a, 'after the rifle');
    putAt(a, baseSpot(3, 5)); yield 0.2;
    hit('S1 buying: plugin sells, refuses (mirror corrected), kit unlock issued on the answer');
    // (review S1-R1) the server's config sets a price: shown on the card, and what the script asks with
    plugin.rules.costs.awp = 5; plugin.sendCosts(); yield 0.1;
    if (D.fn.costOf('awp') !== 5) throw new Error('c1 not used: costOf awp ' + D.fn.costOf('awp'));
    if (!D.fn.armoryLines(P(a)).some((l) => l.includes(CONFIG.KITS.awp.name[3]) && /\b5$/.test(l))) throw new Error('the armory card does not show the server price: ' + D.fn.armoryLines(P(a)).join(' | '));
    plugin.setPoints(a.slot, 8); yield 0.1;
    say(a, '!armory awp'); yield 0.4;
    if (!acc(a).unlocks.has('awp') || acc(a).points !== 3) throw new Error('a 5-point AWP with 8 points was not sold (' + acc(a).points + ')');
    mirror(a, 'after the server-priced AWP');
    // a price he cannot pay: refused at once with the server's price in the toast
    plugin.rules.costs.pilot = 99; plugin.sendCosts(); plugin.setPoints(a.slot, 30); yield 0.1;
    say(a, '!armory pilot'); yield 0.3;
    if (acc(a).unlocks.has('pilot') || !/^PILOT: CAPTURE A FLAG OR 99 PTS$/.test(textOf(a.slot, 'mv_toast_text'))) throw new Error('pilot at 99 with 30: "' + textOf(a.slot, 'mv_toast_text') + '"');
    plugin.rules.costs = {}; plugin.sendCosts(); yield 0.1;
    if (D.fn.costOf('awp') !== COSTS.awp) throw new Error('the plugin\'s own price did not come back');
    // an upgrade the server took off sale: off the card, refused with one line, nothing sent
    plugin.rules.costs.awp = -1; plugin.sendCosts(); plugin.setPoints(a.slot, 30); plugin.acc(a.slot).unlocks.delete('awp'); plugin.state(a.slot, 0, 'test'); yield 0.1; const nb = plugin.stats.ops.buy;
    say(a, '!armory awp'); yield 0.2;
    if (D.fn.costOf('awp') !== undefined || D.fn.armoryLines(P(a)).some((l) => l.includes(CONFIG.KITS.awp.name[3])) || !textOf(a.slot, 'mv_toast_text').includes(CONFIG.UNLOCKS.awp.label + ': NOT SOLD HERE') || plugin.stats.ops.buy !== nb) throw new Error('an AWP off sale: "' + textOf(a.slot, 'mv_toast_text') + '"');
    plugin.rules.costs = {}; plugin.sendCosts(); yield 0.1;
    hit('S1 server prices: a set price is shown and paid, one too high refused with its number, one taken off sale is gone');
  });
  piece('server class limits', 50, function* () {
    yield after('buying through the plugin');
    const a = yield* infantryman(3);
    const before = D.fn.classLimit(3, 'sniper');
    plugin.setLimits({ sniper: 1, support: 2 }); yield 0.1;
    if (D.fn.classLimit(3, 'sniper') !== 1 || D.fn.classLimit(2, 'support') !== 2) throw new Error('l1 limits not used (sniper ' + D.fn.classLimit(3, 'sniper') + ')');
    // one other CT sniper already: a second is refused
    const other3 = [...D.players.values()].find((q) => q.team === 3 && q.slot !== a.slot && q.role === 'infantry' && !q.afk && q.cls !== 'pilot' && !q.heli && !D.helis[3].some((h) => h.owner === q.slot));
    if (!other3) throw new Error('no second CT');
    const was = other3.cls; other3.cls = 'sniper';
    // (S5 round 2) he must not be a SNIPER already (an earlier piece's AWP, which run picks him depends on timing)
    if (P(a).cls === 'sniper') { P(a).cls = 'rifleman'; P(a).kit = 'rifle'; }
    say(a, '!class sniper'); yield 0.2;
    if (P(a).cls === 'sniper') throw new Error('a second sniper with the server limit 1');
    other3.cls = was;
    plugin.setLimits({}); yield 0.1;
    if (D.fn.classLimit(3, 'sniper') !== before) throw new Error('limits not back to the map rule');
    hit('S1 class limits: l1 used, the second sniper refused, l1.0 = the map rule again');
  });
  piece('skins only on the living', 60, function* () {
    yield after('server class limits');
    const a = yield* infantryman(2);
    const d0 = stats.setModelDead || 0, s0 = plugin.stats.skinSet;
    a.god = false; P(a).protectUntil = 0;
    a.pawn.TakeDamage({ damage: 500, damageTypes: DT.BULLET });
    a.god = true;
    // while he is dead the script asks again (a class change resets the skin); the plugin must hold it
    P(a).uniformDone = false; P(a).skinAsk = '';
    // and a request for his corpse straight to the plugin (another plugin, a late line): held, not set
    const h0 = plugin.stats.skinHeld, want = D.fn.skinList(2, 'RIFLEMAN')[0];
    if (want) { plugin.askSkin(a, want); if (plugin.stats.skinHeld !== h0 + 1) throw new Error('the plugin did not hold a skin asked for a dead pawn'); }
    yield 0.5;
    yield until(() => ctls[a.slot] === a && a.pawn.hp > 0 && onFootInf(a), 'him deployed again', 40);
    yield 1;
    if ((stats.setModelDead || 0) !== d0) throw new Error('a model was set on his dead pawn');
    if (plugin.stats.skinSet <= s0) throw new Error('no model set after his respawn');
    if (!D.fn.skinList(2, 'RIFLEMAN').concat(D.fn.skinList(2, 'PILOT')).includes(a.pawn.model) && D.fn.skinList(2, 'RIFLEMAN').length) throw new Error('he wears ' + a.pawn.model);
    hit('S1 skins: held while dead, set after the spawn grace, never by the script');
  });
  piece('ammo crate rule', 75, function* () {
    yield after('skins only on the living');
    const a = yield* infantryman(3);
    const got = []; D.crateHooks.granted = (q) => got.push(q.slot);
    plugin.rules.crateCooldown = 3;
    D.fn.crateRequest(P(a)); yield 0.2;
    if (got.length !== 1) throw new Error('first crate not granted');
    D.fn.crateRequest(P(a)); yield 0.2;
    if (got.length !== 1 || !/AMMO CRATE IN/.test(textOf(a.slot, 'mv_toast_text'))) throw new Error('second crate inside the cooldown: ' + got.length + ' "' + textOf(a.slot, 'mv_toast_text') + '"');
    yield 3.2;
    D.fn.crateRequest(P(a)); yield 0.2;
    if (got.length !== 1 || !/CRATE ALREADY DOWN/.test(textOf(a.slot, 'mv_toast_text'))) throw new Error('a second crate while the first is alive');
    D.fn.crateGone(P(a)); yield 0.1;
    D.fn.crateRequest(P(a)); yield 0.2;
    if (got.length !== 2) throw new Error('no crate after the first was gone');
    D.crateHooks.granted = null; plugin.rules.crateCooldown = 45;
    hit('S1 crates: granted, cooldown, one alive, again after crategone');
  });
  piece('rejoin in another slot keeps the account', 90, function* () {
    yield after('ammo crate rule');
    const a = yield* infantryman(3);
    // (mockfix review, 22 Dec) the join here is the test's own: a fresh account for a man already alive (a real server sees a join only at
    // connect). His live unlocks go into it, as his old account had them: srvState by design keeps a revoked kit to his next deploy
    // (kitNext), so a man on the m4s whose new account had no unlock tripped the 'kit without the unlock' checks (server seed 17, t 92)
    const u0 = plugin.acc(a.slot) ? [...plugin.acc(a.slot).unlocks, ...plugin.acc(a.slot).nades] : [];
    a.sid = 'steam_test_1'; plugin.join(a.slot, a.sid);
    for (const u of u0) plugin.acc(a.slot)[NADES.costs[u] ? 'nades' : 'unlocks'].add(u);
    plugin.setPoints(a.slot, 24); yield 0.1;
    const old = a.slot;
    hooks.disc({ playerSlot: old }); a.pawn.valid = false; ctls[old] = undefined; release(curPiece);
    yield 2;
    let s = ctls.length; for (let k = 0; k < ctls.length; k++) if (!ctls[k]) { s = k; break; }
    if (s === old) { s = ctls.length; }
    const n = addPlayer(false, s); n.sid = 'steam_test_1'; n.team = 3;
    yield until(() => P(n) && P(n).rq === 24, 'his 24 points back in slot ' + s, 10);
    if (plugin.stats.restored < 1) throw new Error('the plugin did not count a restore');
    hit('S1 rejoin: account by id, 24 points back in slot ' + s + ' (was ' + old + ')');
  });
  piece('round: unlocks end, points carry', 110, function* () {
    yield after('rejoin in another slot keeps the account');
    for (const q of D.players.values()) if (q.team && !q.bot && plugin.acc(q.slot)) { plugin.acc(q.slot).points = 25; plugin.acc(q.slot).unlocks.add('rifle'); plugin.state(q.slot, 0, 'test'); }
    yield 0.1;
    restartAt = time;
    yield 3;
    for (const [s, q] of D.players) {
      if (q.bot || !plugin.acc(s)) continue;
      const pa = plugin.acc(s);
      if (pa.unlocks.size || pa.points > plugin.carry) throw new Error('plugin slot ' + s + ' kept ' + pa.points + ' [' + [...pa.unlocks] + ']');
      if (q.rq !== pa.points || q.unlocks.size) throw new Error('script slot ' + s + ': ' + q.rq + ' [' + [...q.unlocks] + '] vs plugin ' + pa.points);
    }
    hit('S1 round: the plugin ended the unlocks, carried ' + plugin.carry);
  });
  piece('plugin lost: the armory closes', 130, function* () {
    yield after('round: unlocks end, points carry');
    const a = yield* infantryman(3);
    plugin.setPoints(a.slot, 20); const kept = [...P(a).unlocks].join(); yield 0.1;
    plugin.mute = true;
    say(a, '!armory smoke'); yield 0.3;
    if (P(a).unlocks.has('smoke') || a.pawn.FindWeapon('weapon_smokegrenade')) throw new Error('bought with nobody answering');
    yield until(() => !D.srv.on, 'the script back on its own', CONFIG.SERVER.ANSWER_WAIT + 2);
    yield 0.2;
    if ([...P(a).unlocks].join() !== kept || P(a).rq || D.fn.armoryOpen() || !/ARMORY CLOSED/.test(textOf(a.slot, 'mv_toast_text'))) throw new Error('after the loss: [' + [...P(a).unlocks] + '], ' + P(a).rq + ' points, "' + textOf(a.slot, 'mv_toast_text') + '"');
    plugin.mute = false;
    yield until(() => D.srv.on, 'server mode again after the plugin is back (hello retry)', CONFIG.SERVER.HELLO_EVERY + 5); yield 0.2;
    if (P(a).rq !== 20 || !D.fn.armoryOpen()) throw new Error('his 20 points did not come back: ' + P(a).rq); mirror(a, 'after the return');
    hit('S1 lost: the waiting buy ended with one line after ' + CONFIG.SERVER.ANSWER_WAIT + ' s, nothing given or charged; the hello retry found the plugin and his points again');
  });
  // (review S1-R2) the plugin goes away while nobody buys anything: the ping notices it, the script takes the skins back
  piece('plugin lost quietly: the ping', 150, function* () {
    yield after('plugin lost: the armory closes');
    yield until(() => D.srv.on && D.srv.skins, 'server mode with the skins', 10);
    const p0 = plugin.stats.pings, l0 = D.srv.lost;
    plugin.mute = true;
    yield until(() => !D.srv.on, 'the script back on its own with no buy (ping)', CONFIG.SERVER.PING_EVERY + CONFIG.SERVER.ANSWER_WAIT + 2);
    if (D.srv.lost !== l0 + 1 || D.srv.skins) throw new Error('lost ' + D.srv.lost + ' skins ' + D.srv.skins);
    if (![...D.players.values()].some((q) => q.uniformDone === false || q.bot)) throw new Error('nobody to re-skin');
    plugin.mute = false;
    yield until(() => D.srv.on, 'server mode again (hello retry)', CONFIG.SERVER.HELLO_EVERY + 5);
    yield 1;
    if (plugin.stats.pings <= p0) throw new Error('no ping answered after the return');
    hit('S1 lost quietly: the ping found the plugin gone in ' + (CONFIG.SERVER.PING_EVERY + CONFIG.SERVER.ANSWER_WAIT) + ' s at most, skins the script\'s, back on hello');
  });
}
// ---- mv-1.6: the armory and the looks are the server's or nobody's (25_weapons, 27_server, 29_shop). humans=6; the plugin is silent at first
if (SCEN === 'armory') {
  plugin.mute = true;
  const L = plugin.said, said = (re, from) => L.slice(from || 0).filter((l) => re.test(l));
  const after = (name) => until(() => pieces.every((x) => x.name !== name || x.done), 'set piece "' + name + '" to finish', 400);
  const toastOf = (c) => textOf(c.slot, 'mv_toast_text'), chat = (c, text) => hooks.chat({ player: c, text, team: c.team });      // (no gift: say() gives the drivers a seat)
  const tag = (c) => D.fn.classMenuLines(P(c)).concat(textOf(c.slot, 'mv_st_role'));
  const PTS = /\d+ PTS/;
  let a = null;                                     // the same man through all of it
  const free1 = (team, bot) => everyone().find((c) => c.bot === bot && c.team === team && !c.stunt && c.pawn.hp > 0 && P(c) && P(c).deployed && P(c).team === team && !P(c).aiRole && !P(c).heli && P(c).mount < 0 && !P(c).board && !isAir(P(c)));
  const ready = () => until(() => a.pawn.hp > 0 && P(a).deployed && !D.game.over, 'him deployed', 60);
  const kill = (v) => { v.god = false; P(v).protectUntil = 0; closeIn(v, a); v.pawn.TakeDamage({ damage: 500, damageTypes: DT.BULLET, attacker: a.pawn, weapon: new Weapon('weapon_m4a1', a.pawn) }); };
  const dieNow = function* () { const p0 = a.pawn; a.god = false; P(a).protectUntil = 0; p0.hp = 0; die(p0, undefined); yield until(() => a.pawn !== p0 && a.pawn.hp > 0, 'his next life', 20); a.god = true; };
  piece('armory: no plugin', 1, function* () {
    yield until(() => D.game.phase === 'battle' && free1(3, false), 'a deployed human', 90);
    a = free1(3, false); a.stunt = curPiece.name; a.q = []; a.hold = 0; a.god = true; const pr = P(a); putAt(a, baseSpot(3)); pr.cls = 'rifleman'; pr.kitNext = ''; yield 0.5;
    for (const w of ['!buy rifle', '!req', '!upgrades']) { pr.toastUntil = 0; chat(a, w); yield 0.1; if (pr.toastUntil > time) throw new Error(w + ' (it may be a server plugin\'s) got an answer: "' + toastOf(a) + '"'); }
    for (const w of ['!armory', '!armory pilot', '!ak', '!m4', '!m4s', '!awp']) { pr.toastUntil = 0; chat(a, w); yield 0.1; if (toastOf(a) !== 'NO ARMORY HERE' || !(pr.toastUntil > time)) throw new Error(w + ': "' + toastOf(a) + '"'); }
    for (const w of ['!pilot', '!air', '!class pilot']) { pr.toastUntil = 0; chat(a, w); yield 0.1; if (toastOf(a) !== 'PILOT: CAPTURE A FLAG' || !(pr.toastUntil > time) || pr.cls === 'pilot') throw new Error(w + ': "' + toastOf(a) + '" ' + pr.cls); }
    yield 0.5; const t = tag(a); if (t.some((l) => PTS.test(l)) || !t.some((l) => /PILOT .* {2}CAP A FLAG$/.test(l)) || t.some((l) => l.length > 56)) throw new Error('the tag or the class card: ' + t.join(' | '));
    putAt(a, world.get('mv_kit_ct').pos); yield arm(a);
    if (pr.armory || !/^E {2}/.test(textOf(a.slot, 'mv_prompt_text')) || /ARMORY/.test(textOf(a.slot, 'mv_prompt_text'))) throw new Error('F at the rack: "' + textOf(a.slot, 'mv_prompt_text') + '"');
    for (const p of D.players.values()) if (p.unlocks.size || (CONFIG.KITS[p.kit] || {}).unlock || p.rq) throw new Error('slot ' + p.slot + ' (bot ' + p.bot + ') has ' + p.kit + ' ' + [...p.unlocks] + ' ' + p.rq);
    if (L.some((l) => !/^-1 hello 1 mv-[\d.]+ 0 0 0 pilot 0 1$/.test(l))) throw new Error('lines without a plugin: ' + L.filter((l) => !/ hello /.test(l)).slice(0, 5).join(' | '));
    hit('armory: no plugin = one clear line for every word, no points, no prompt, starting kits for all');
  });
  piece('armory: the seat of a capture', 5, function* () {
    yield after('armory: no plugin'); yield* holdPiece('armory');
    let pr = P(a); const f = D.flags.find((x) => x.id === 'a') || D.flags[0]; f.owner = 0; f.prog = 0; f.capTeam = 0; const c0 = pr.caps;
    yield until(() => { putAt(a, f.pos); for (const c of everyone()) if (c !== a && P(c) && P(c).here === f.id && c.team === 2) putAt(c, baseSpot(2)); return pr.caps > c0; }, 'his capture', 60);
    if (pr.seatLives !== 2 || pr.unlocks.size || D.fn.classLocked(pr, 'pilot')) throw new Error('after a capture: lives ' + pr.seatLives + ', unlocks ' + [...pr.unlocks]);
    reloadNow = true; yield 0.5; pr = P(a); if (pr.seatLives !== 2) throw new Error('a script reload: lives ' + pr.seatLives); yield ready();
    pr.cls = 'pilot'; pr.clsPick = true; yield* dieNow();
    if (pr.seatLives !== 1 || pr.cls !== 'pilot') throw new Error('after his first death: lives ' + pr.seatLives + ', ' + pr.cls);
    yield ready();
    hit('armory: a capture earns the PILOT seat with no plugin; it survives a script reload and one death');
  });
  piece('armory: the plugin comes', 6, function* () {
    yield after('armory: the seat of a capture'); yield* holdPiece('armory'); const pr = P(a), n0 = L.length;
    plugin.mute = false; plugin.sendOn(); yield 0.6;
    if (!D.fn.armoryOpen() || JSON.stringify(D.srv.costs) !== '{"awp":21,"fire":8,"frag":6,"pilot":18,"rifle":15,"smoke":5}') throw new Error('prices ' + JSON.stringify(D.srv.costs));
    if (pr.seatLives !== 1 || pr.unlocks.has('pilot') || pr.cls !== 'pilot') throw new Error('the s1 changed the earned seat: ' + pr.seatLives + ' ' + pr.cls);
    yield* dieNow(); if (pr.seatLives !== 0 || pr.cls !== 'rifleman' || !D.fn.classLocked(pr, 'pilot')) throw new Error('after the grace death: ' + pr.seatLives + ' ' + pr.cls);
    // the looks: "items skin 0" first, then in one go the ones this build can show, no other
    const it = said(/^-1 items /, n0), have = new Set([...world.values()].map((e) => e.model)), want = [...plugin.catalog].filter(([, x]) => have.has('models/' + x.map + '.vmdl')).map(([id]) => id);
    if (it[0] !== '-1 items skin 0' || it.length !== 1 + Math.ceil(want.length / 18) || it.slice(1).flatMap((l) => l.split(' ').slice(3)).flatMap((w) => w.split('-')).join() !== want.join() || !want.length) throw new Error('items: ' + it.join(' | ') + ' (want ' + want + ')');
    const k = D.shop.items.size, n1 = L.length;
    for (const x of ['newlook.skin.t.all.player/gmod/ms_vc_1/ms_vc_1.map', 'nomodel.skin.t.all.player/gmod/none/none.map', 'dotdot.skin.t.all.player/../x.map', 'other.skin.t.all.weapons/x.map', 'word.skin.t.all.player/gmod/ms_vc_1/ms_vc_1.mop', 'car.vehicle.t.all.player/gmod/ms_vc_1/ms_vc_1.map']) plugin.send('i1.' + x);
    yield 0.3; if (said(/^-1 items /, n1).join() !== '-1 items skin newlook' || D.shop.items.size !== k + 1) throw new Error('late items: ' + said(/^-1 items /, n1));
    yield ready();
    hit('armory: prices and items from the server; the earned seat is not the server\'s');
  });
  piece('armory: deeds and buys', 7, function* () {
    yield after('armory: the plugin comes'); yield* holdPiece('armory'); const pr = P(a);
    yield until(() => free1(2, true), 'an enemy bot', 60); let v = free1(2, true);
    plugin.setPoints(a.slot, 0); P(v).dmgBy.clear(); P(v).kit = 'rifle'; let n = L.length; kill(v); yield 0.3;
    let e = said(new RegExp('^' + a.slot + ' earn '), n).filter((l) => !/ (defend|capture)/.test(l));
    if (e.join() !== a.slot + ' earn kill 0 100' || pr.rq !== plugin.acc(a.slot).points || pr.rq < 2) throw new Error('a kill: ' + e + ', ' + pr.rq);
    yield until(() => free1(2, true), 'an enemy bot', 60); v = free1(2, true); P(v).kit = 'ak'; P(v).unlocks.add('rifle'); n = L.length; kill(v); P(v).kit = 'rifle'; P(v).unlocks.clear(); yield 0.3;      // he carried an upgrade
    e = said(new RegExp('^' + a.slot + ' earn '), n).filter((l) => !/ (defend|capture)/.test(l)); if (e.join() !== a.slot + ' earn kill 0 100,' + a.slot + ' earn bounty 0 100') throw new Error('the bounty: ' + e);
    pr.reqTold = new Set([...CONFIG.UNLOCK_ORDER, 'nade']);      // (no "UPGRADE READY" over the answers)
    plugin.setPoints(a.slot, 14); chat(a, '!armory rifle'); yield 0.1; if (!/: 15 POINTS/.test(toastOf(a))) throw new Error('14 points: ' + toastOf(a));
    plugin.setPoints(a.slot, 16); n = L.length; chat(a, '!armory rifle'); const rq = pr.rq; yield 0.3;
    if (rq !== 16 || said(/ buy /, n).join() !== a.slot + ' buy rifle 15' || pr.rq !== 1 || !pr.unlocks.has('rifle')) throw new Error('the buy: ' + said(/ buy /, n) + ', balance before the answer ' + rq + ', after ' + pr.rq);
    yield until(() => / 1 PTS$/.test(tag(a).pop()), 'the points in his tag', 3);
    // what the server names no price for is not shown and not for sale
    plugin.send('c1.pilot-18'); n = L.length; plugin.setPoints(a.slot, 30); if (D.fn.armoryLines(pr).length !== 1) throw new Error('the card: ' + D.fn.armoryLines(pr)); chat(a, '!armory awp'); chat(a, '!awp'); yield 0.2;
    if (!/NOT SOLD HERE/.test(toastOf(a)) || said(/ buy /, n).length) throw new Error('an awp with no price: ' + toastOf(a));
    plugin.send('c1.0'); chat(a, '!armory'); yield 0.1; if (D.fn.armoryOpen() || toastOf(a) !== 'NO ARMORY HERE') throw new Error('c1.0 (an older plugin): the armory is open'); plugin.sendCosts();
    hit('armory: earn with base 0 and the bounty line, buy at the shown price, no predicted balance, unpriced = not sold');
  });
  piece('armory: the economy goes', 8, function* () {
    yield after('armory: deeds and buys'); yield* holdPiece('armory'); const pr = P(a); yield ready();
    plugin.setPoints(a.slot, 30); const sn = 1 + [...D.players.values()].filter((q) => q !== pr && q.team === 3 && q.cls === 'sniper').length; plugin.setLimits({ sniper: sn }); chat(a, '!armory'); if (!(pr.infoUntil > time) || D.fn.classLimit(3, 'sniper') !== sn) throw new Error('no card, or no limit');
    plugin.mute = true; chat(a, '!armory awp'); yield 0.2; if (!D.srv.pend.has(a.slot + ':buy')) throw new Error('no buy under way');
    plugin.queue = []; plugin.mute = false; plugin.limits = {}; const eco = plugin.features; plugin.features = 'skins-shop-credits'; plugin.sendOn(); const n = L.length; yield 0.1;
    if (toastOf(a) !== 'ARMORY CLOSED' || D.srv.pend.size || D.srv.costs || pr.infoUntil > time || pr.rq) throw new Error('the closing: "' + toastOf(a) + '", card ' + (pr.infoUntil - time) + ', points ' + pr.rq);
    if (D.fn.classLimit(3, 'sniper') === 1) throw new Error('the old class limit stayed');
    yield 1; if (!pr.unlocks.has('rifle') || pr.unlocks.has('awp') || PTS.test(tag(a).pop())) throw new Error('kept ' + [...pr.unlocks] + ', tag ' + tag(a).pop());
    D.fn.reqEarn(pr, 'kill'); yield 0.2; if (said(/ earn /, n).length || !D.srv.on || !D.shop.on) throw new Error('earn without the economy, or the rest lost with it');
    plugin.features = eco; plugin.sendOn(); yield 0.5; if (!D.fn.armoryOpen() || pr.rq !== 30) throw new Error('not back: ' + pr.rq);
    // a dead man's screen is not drawn again before his next deploy: his points must go all the same
    yield until(() => / 30 PTS$/.test(tag(a).pop()), 'the points in his tag', 3); const p0 = a.pawn; a.god = false; pr.protectUntil = 0; p0.hp = 0; die(p0, undefined); yield 0.1;
    plugin.features = 'skins-shop-credits'; plugin.sendOn(); yield 0.1; if (p0.hp > 0 || a.pawn !== p0 || PTS.test(textOf(a.slot, 'mv_st_role'))) throw new Error('a dead man still reads "' + textOf(a.slot, 'mv_st_role') + '"');
    plugin.features = eco; plugin.sendOn(); yield until(() => a.pawn !== p0 && a.pawn.hp > 0, 'his next life', 20); a.god = true;
    hit('armory: an "on" without the economy closes it (card, points, limits, the buy under way); the kit stays');
  });
  piece('armory: the plugin lost', 9, function* () {
    yield after('armory: the economy goes'); const pr = P(a); yield ready();
    plugin.setPoints(a.slot, 20); pr.seatLives = 2;
    // he stands at a rack with the card open (F) and buys with E: the plugin has gone
    pr.cls = 'rifleman'; pr.aidAt = time; putAt(a, world.get('mv_kit_ct').pos); yield 0.3; yield arm(a);
    if (!pr.armory || !shows(a.slot, 'mv_info')) throw new Error('F at the rack opened no card: "' + textOf(a.slot, 'mv_prompt_text') + '"');
    for (let k = 0; k < 8 && !/BUY INCENDIARY/.test(textOf(a.slot, 'mv_prompt_text')); k++) { yield arm(a); }
    plugin.mute = true; yield holdUse(a); if (!D.srv.pend.has(a.slot + ':buy') || !shows(a.slot, 'mv_info')) throw new Error('E at the open card sent no buy: "' + textOf(a.slot, 'mv_prompt_text') + '"');
    yield until(() => !D.srv.on, 'the loss', CONFIG.SERVER.ANSWER_WAIT + 1); yield 0.1;
    if (pr.armory || shows(a.slot, 'mv_info') || /BUY|ARMORY|POINTS/.test(textOf(a.slot, 'mv_prompt_text'))) throw new Error('the open card stayed: "' + textOf(a.slot, 'mv_prompt_text') + '"');
    if (toastOf(a) !== 'ARMORY CLOSED' || pr.unlocks.has('fire') || a.pawn.FindWeapon('weapon_incgrenade') || !pr.unlocks.has('rifle') || pr.rq || pr.seatLives !== 2) throw new Error('after the loss: "' + toastOf(a) + '" ' + [...pr.unlocks] + ' ' + pr.rq + ' seat ' + pr.seatLives);
    const r0 = D.stats.rounds; for (const x of [2, 3]) D.game.tickets[x] = 5; D.game.tickets[2] = 0; yield until(() => D.stats.rounds > r0, 'the next round', 60); yield 0.2;
    if (pr.unlocks.size || pr.seatLives || (CONFIG.KITS[pr.kit] || {}).unlock) throw new Error('the new round left ' + [...pr.unlocks] + ' ' + pr.kit + ' seat ' + pr.seatLives);
    hit('armory: lost in the middle of a buy, the card open: one line, card and prompt gone, nothing given, kit and seat kept until the new round');
  });
  piece('armory: reloaded between two pings', 10, function* () {
    yield after('armory: the plugin lost'); const old = plugin.acc(a.slot); if (old.points !== 20 || !old.unlocks.has('rifle')) throw new Error('the plugin forgot him: ' + old.points);
    plugin.mute = false; plugin.sendOn(); yield until(() => D.srv.on && D.fn.armoryOpen(), 'the plugin back', 5); yield 0.1;
    // it had not heard of the new round: it is told now, and ends the old one's unlocks and points
    if (old.points > plugin.carry || old.unlocks.size || P(a).rq !== old.points || P(a).unlocks.size) throw new Error('the old round came back with the plugin: ' + old.points + ' points [' + [...old.unlocks] + '], the map has ' + P(a).rq);
    yield ready(); yield 6; const pr = P(a), w = () => plugin.send('w1.' + a.slot + '.ct.skin.rifleman-nosuchitem.support-nosuchitem.sniper-nosuchitem');
    let n = L.length; w(); yield 0.4; plugin.send('w1.' + a.slot + '.ct.skin.0'); w(); yield 0.4; if (said(/ refused /, n).length !== 1) throw new Error('refused ' + said(/ refused /, n).length + ' times');
    // the old copy held a model for him when it went; and a buy was on its way to it
    const m = pr.skinModel; a.pawn.model = 'models/agent.vmdl'; pr.skinAsk = m; pr.skinAskAt = time + 1; pr.uniformDone = true; plugin.setPoints(a.slot, 20);
    plugin.mute = true; chat(a, '!armory rifle'); yield 0.1; plugin.mute = false; n = L.length; plugin.reload(); yield 0.5;
    if (a.pawn.model !== m) throw new Error('the model the old copy held was never asked for again: ' + a.pawn.model);
    if (D.srv.pend.has(a.slot + ':buy')) throw new Error('the buy still waits for the old copy');
    yield 3.5; if (!D.srv.on) throw new Error('the buy the old copy took with it was held against the new one');
    w(); yield 0.4; if (said(/ refused /, n).length !== 1) throw new Error('the new copy was told of the refusal ' + said(/ refused /, n).length + ' times');
    // and once more 2 s later: this copy needs a hello too (without one it takes the map for one with prices of its own, and `c1` names none)
    yield 6; plugin.reload(); yield 2; n = L.length; plugin.reload(); yield 0.4; if (!D.fn.armoryOpen() || said(/ hello /, n).length !== 1 || said(/ items skin 0$/, n).length !== 1) throw new Error('reloaded twice: open ' + D.fn.armoryOpen() + ', ' + said(/ (hello|items) /, n).join(' | '));
    hit('armory: a plugin reloaded between two pings, also twice in 2 s: models asked again, refusals told again, no buy left hanging');
  });
  // a plugin that comes back with less than it had (its ledger went with the old copy): its s1 is the truth. The weapon in hand stays for
  // this life, the next deploy gives the class's starting kit. The other way round (an answer after the loss) nothing is given
  piece('armory: back with fewer unlocks', 11, function* () {
    yield after('armory: reloaded between two pings'); yield* holdPiece('armory'); const pr = P(a), W = (n) => !!a.pawn.FindWeapon(n); yield ready();
    pr.cls = 'rifleman'; putAt(a, world.get('mv_kit_ct').pos); plugin.setPoints(a.slot, 30); chat(a, '!armory m4'); yield 0.4; chat(a, '!armory frag'); yield 0.3;
    if (pr.kit !== 'ak' || !W('weapon_m4a1') || !W('weapon_hegrenade') || pr.unlocks.size !== 2) throw new Error('he did not get what he bought: ' + pr.kit + ' [' + [...pr.unlocks] + ']');
    plugin.mute = true; yield until(() => !D.srv.on, 'the loss', CONFIG.SERVER.PING_EVERY + CONFIG.SERVER.ANSWER_WAIT + 2); yield 0.1;
    if (pr.kit !== 'ak' || !W('weapon_m4a1') || pr.unlocks.size !== 2) throw new Error('the loss took his M4A4: ' + pr.kit + ' [' + [...pr.unlocks] + ']');
    // dead without the plugin: his unlocks still hold (until the new round)
    yield* dieNow(); yield ready(); if (pr.kit !== 'ak' || !W('weapon_m4a1')) throw new Error('redeployed without what he had: ' + pr.kit);
    plugin.mute = false; plugin.reload(true); yield 0.5;
    if (!D.fn.armoryOpen() || pr.rq || pr.unlocks.size || pr.kit !== 'ak' || !W('weapon_m4a1') || pr.kitNext !== 'rifle') throw new Error('an empty ledger: ' + pr.rq + ' points [' + [...pr.unlocks] + '], ' + pr.kit + ', next ' + pr.kitNext);
    yield* dieNow(); yield ready(); if (pr.kit !== 'rifle' || !W(RIFLEW[3]) || W('weapon_m4a1')) throw new Error('the next life after it: ' + pr.kit + ' ' + a.pawn.weapons.map((w) => w.n));
    plugin.features = 'skins-shop-credits'; plugin.sendOn(); yield 0.2; plugin.send('b1.' + a.slot + '.awp.0.21'); plugin.send('s1.' + a.slot + '.25.rifle.0.sync'); plugin.send('c1.awp-1'); plugin.send('k1.' + a.slot + '.1.0'); yield 0.2;
    if (pr.unlocks.size || pr.rq || D.fn.armoryOpen() || D.crates.some((c) => c.slot === a.slot)) throw new Error('late answers of an economy that is off were used: [' + [...pr.unlocks] + '] ' + pr.rq);
    plugin.features = 'economy-skins-shop-credits'; plugin.sendOn(); yield 0.3; if (!D.fn.armoryOpen()) throw new Error('not open again');
    hit('armory: a plugin back with an empty ledger: the kit in hand for this life, the starting kit at the next; late answers dropped');
  });
  // the earned seat is the map's: nothing the plugin does touches it, a script reload carries it; a bought one beside it ends first
  piece('armory: the earned seat through everything', 12, function* () {
    yield after('armory: back with fewer unlocks'); yield* holdPiece('armory'); yield ready(); let pr = P(a); const CF = plugin.features;
    pr.seatLives = 0; D.fn.grantSeat(pr); const seat = (what) => { pr = P(a); if (pr.seatLives !== 2 || D.fn.classLocked(pr, 'pilot') || pr.unlocks.has('pilot')) throw new Error('the seat after ' + what + ': lives ' + pr.seatLives + ', unlocks ' + [...pr.unlocks]); };
    seat('the capture'); plugin.state(a.slot, 0, 'sync'); seat('an s1'); plugin.reload(true); yield 0.4; seat('a plugin reload');
    plugin.features = 'skins'; plugin.sendOn(); yield 0.3; seat('an "on" without the economy'); plugin.features = CF; plugin.sendOn(); yield 0.3; seat('its return');
    plugin.mute = true; yield until(() => !D.srv.on, 'the loss', CONFIG.SERVER.PING_EVERY + CONFIG.SERVER.ANSWER_WAIT + 2); seat('the loss'); plugin.mute = false; plugin.sendOn(); yield 0.3; seat('the return');
    plugin.setPoints(a.slot, 9); reloadNow = true; yield 0.6; pr = P(a); if (!D.fn.armoryOpen() || pr.rq !== 9) throw new Error('the script reload: open ' + D.fn.armoryOpen() + ', ' + pr.rq + ' points'); seat('a script reload'); yield ready();
    const n = L.length; D.CONFIG.GAME.CLASSES.pilot.max = 99; pr.lastCombat = -99; padHop(a); chat(a, '!pilot'); yield 0.5; if (pr.cls !== 'pilot' || pr.rq !== 9 || said(new RegExp('^' + a.slot + ' buy '), n).length) throw new Error('!pilot with the earned seat: ' + pr.cls + ', ' + pr.rq + ' points, "' + toastOf(a) + '"');
    yield* dieNow(); if (pr.cls !== 'pilot' || pr.seatLives !== 1) throw new Error('its first death: ' + pr.cls + ' ' + pr.seatLives); yield ready(); yield* dieNow(); if (pr.cls !== 'rifleman' || pr.seatLives) throw new Error('its second death: ' + pr.cls + ' ' + pr.seatLives); yield ready();
    D.CONFIG.GAME.CLASSES.pilot.max = 3; hit('armory: the earned seat survives s1, plugin reload, "on" without the economy, loss, return and a script reload; it costs nothing and ends after the grace death');
  });
  // a crate asked for while the plugin goes: whoever decides now decides (the map's own rule, or the new copy)
  piece('armory: a crate on its way when the plugin goes', 13, function* () {
    yield after('armory: the earned seat through everything'); yield* holdPiece('armory'); yield ready(); const pr = P(a), down = () => D.crates.filter((c) => c.slot === a.slot).length;
    const ask = () => { putAt(a, baseSpot(3, 6)); pr.cls = 'support'; chat(a, '!crate'); };
    plugin.mute = true; ask(); yield 0.3; if (down() || !D.srv.pend.has(a.slot + ':crate')) throw new Error('no question under way'); yield until(() => !D.srv.on, 'the loss', CONFIG.SERVER.ANSWER_WAIT + 1); yield 0.2;
    if (down() !== 1) throw new Error('the map\'s own rule put no crate down: "' + toastOf(a) + '"');
    ask(); yield 0.2; if (down() !== 1 || !/AMMO CRATE IN \d+ S/.test(toastOf(a))) throw new Error('the map\'s own cooldown: "' + toastOf(a) + '"');
    plugin.mute = false; plugin.sendOn(); yield 6; plugin.mute = true; ask(); yield 0.2; plugin.mute = false; const id = D.crates.find((c) => c.slot === a.slot).id; plugin.reload(); yield 0.4;
    if (down() !== 1 || D.crates.find((c) => c.slot === a.slot).id === id) throw new Error('the new copy was not asked again: "' + toastOf(a) + '"');
    pr.cls = 'rifleman'; hit('armory: a crate asked for when the plugin went is decided by the map\'s rule, or by the reloaded copy');
  });
}
// ---- the hostile review of mv-1.6: one man goes through all of it, the plugin silent at first. humans=6
if (SCEN === 'review4') {
  plugin.mute = true;
  const L = plugin.said, said = (re, from) => L.slice(from || 0).filter((l) => re.test(l));
  const after = (name) => until(() => pieces.every((x) => x.name !== name || x.done), 'set piece "' + name + '" to finish', 600);
  const toastOf = (c) => (P(c).toastUntil > time ? textOf(c.slot, 'mv_toast_text') : ''), chat = (c, text) => hooks.chat({ player: c, text, team: c.team });      // (not say(): no gift)
  const free1 = (team) => everyone().find((c) => !c.bot && c.team === team && !c.stunt && c.pawn.hp > 0 && P(c) && P(c).deployed && P(c).team === team && !P(c).heli && P(c).mount < 0 && !P(c).board && !isAir(P(c)));
  let a = null;                                     // the man (a CT)
  const mine = (c) => { a = c; a.stunt = curPiece.name; a.q = []; a.hold = 0; a.god = true; };
  const ready = () => until(() => a.pawn.hp > 0 && P(a) && P(a).deployed && !D.game.over, 'him deployed', 60);
  const kill = () => { a.god = false; P(a).protectUntil = 0; a.pawn.hp = 0; die(a.pawn, undefined); };
  const dieNow = function* () { const p0 = a.pawn; kill(); yield until(() => a.pawn !== p0 && a.pawn.hp > 0, 'his next life', 20); a.god = true; };
  const quit = () => { hooks.disc({ playerSlot: a.slot }); a.pawn.valid = false; ctls[a.slot] = undefined; };
  // he is back under his name, in another slot, on that side
  const back = function* (name, team) { let s = 0; while (ctls[s] || s === a.slot) s++; const c = addPlayer(false, s); c.name = name; c.team = team; spawn(c); mine(c); yield until(() => P(a) && P(a).team === team, 'him on his side', 10); };
  const seat = (what, lives) => { if (P(a).seatLives !== lives || D.fn.classLocked(P(a), 'pilot') !== !lives) throw new Error(what + ': ' + P(a).seatLives + ' lives of the seat, expected ' + lives); };
  piece('review4: the earned seat of a man who leaves', 3, function* () {
    yield until(() => D.game.phase === 'battle' && free1(3), 'a deployed human', 90); mine(free1(3)); yield* holdPiece('review4');
    const name = P(a).name; D.fn.grantSeat(P(a)); seat('a capture', 2);
    quit(); yield 3; yield* back(name, 3); seat('back in the same round, on the same side', 2);
    yield ready(); yield* dieNow(); seat('one death', 1); quit(); yield 2; yield* back(name, 3); seat('back after his first death', 1);
    quit(); yield 2; yield* back('Somebody Else', 3); seat('another man', 0); yield ready();
    quit(); yield 2; yield* back(name, 2); seat('back on the other side', 0); kill(); a.team = 3; yield until(() => a.pawn.hp > 0 && P(a).team === 3, 'him on his old side', 20); seat('and over again', 0);
    // the next round ends it, also for a man who was away
    yield ready(); D.fn.grantSeat(P(a)); quit(); yield 1; const r0 = D.stats.rounds; restartAt = time; yield until(() => D.stats.rounds > r0, 'the next round', 5); yield 1; yield* back(name, 3); seat('back in the next round', 0);
    // a script reload while he is dead: his on his side, gone on the other
    yield ready(); D.fn.grantSeat(P(a)); kill(); yield 0.2; reloadNow = true; yield until(() => a.pawn.hp > 0 && P(a) && P(a).team === 3, 'him after the reload', 20); seat('a script reload while he was dead', 1); a.god = true;
    yield ready(); kill(); yield 0.1; D.fn.grantSeat(P(a)); reloadNow = true; yield 0.4; a.team = 2; yield until(() => a.pawn.hp > 0 && P(a) && P(a).team === 2, 'him on the other side', 20); seat('a script reload, then the other side', 0);
    kill(); a.team = 3; yield until(() => a.pawn.hp > 0 && P(a).team === 3, 'him a CT again', 20); a.god = true; a.stunt = 'review4'; curPiece.actors = [];
    hit('review4: the earned seat waits for a man who leaves (same round, same side), also over a script reload');
  });
  piece('review4: a second flag in the grace life', 4, function* () {
    yield after('review4: the earned seat of a man who leaves'); yield* holdPiece('review4'); yield ready();
    const take = function* () { const f = D.flags.find((x) => x.id === 'a') || D.flags[0]; f.owner = 0; f.prog = 0; f.capTeam = 0; const c0 = P(a).caps;
      yield until(() => { putAt(a, f.pos); for (const c of everyone()) if (c.team === 2 && P(c) && P(c).here === f.id) putAt(c, baseSpot(2)); return P(a).caps > c0; }, 'his capture', 60); };
    yield* take(); seat('the first flag', 2); yield* dieNow(); seat('his first death', 1); yield ready();
    yield* take(); seat('a second flag', 2); yield* dieNow(); seat('the death after it', 1); yield ready(); yield* dieNow(); seat('and the next', 0);
    hit('review4: a flag in the grace life gives the whole seat again');
  });
  // !help names the armory always (30 Dec, skink52: a part of the game); !controls gives the rack's HOLD E only where there is one
  const cards = function* (armory) {
    yield until(() => !shows(a.slot, 'mv_help'), 'the last card to go', 20);
    for (const [w, title, re] of [['!help 1', /^COMMANDS 1\//, /!armory/], ['!controls', /^ON FOOT$/, /RACK: E  KIT   HOLD E  ARMORY/]]) {
      chat(a, w); yield 0.2; const l = [1, 2, 3, 4, 5].map((k) => textOf(a.slot, 'mv_help_l' + k));
      if (!title.test(textOf(a.slot, 'mv_help_title')) || l.some((x) => re.test(x)) !== (armory || w === '!help 1')) throw new Error(w + (armory ? ' with' : ' without') + ' an armory: ' + textOf(a.slot, 'mv_help_title') + ': ' + l.join(' | '));
    }
  };
  // every way to ask for the seat or an upgrade has one answer, also with the HUD off (!nohud): in chat then
  piece('review4: asked with the HUD off', 5, function* () {
    yield after('review4: a second flag in the grace life'); yield* holdPiece('review4'); yield ready(); const f = D.flags[1].pos; putAt(a, { x: f.x + 1200, y: f.y }); yield 4;      // (in the field, at no flag)
    const says = () => (stats.chat || []).map((m) => m.text), NO = 'PILOT: CAPTURE A FLAG', NOARM = 'no armory on this server';
    for (const [w, on, off] of [['!pilot', NO, NO], ['!air', NO, NO], ['!class pilot', NO, NO], ['!armory pilot', 'NO ARMORY HERE', NOARM], ['!awp', 'NO ARMORY HERE', NOARM]]) {
      P(a).toastUntil = 0; chat(a, w); yield 0.2; if (toastOf(a) !== on) throw new Error(w + ' in the field: "' + toastOf(a) + '"');
      chat(a, '!nohud'); yield 21; const n = says().length; chat(a, w); yield 2; const got = says().slice(n).filter((t) => !/ flags\)$/.test(t)); chat(a, '!hud'); P(a).seenAt = time; yield 3;      // (one such line every 5 and 20 s; his screen fills again as a new client's does)
      if (got.length !== 1 || !got[0].includes(off)) throw new Error(w + ' with the HUD off: ' + JSON.stringify(got));
    }
    yield* cards(false);
    // a card asked for while his HUD is off does not come up empty when it is back
    chat(a, '!nohud'); yield 0.3; chat(a, '!roles'); yield 0.3; chat(a, '!hud'); P(a).seenAt = time; yield 0.5; if (shows(a.slot, 'mv_info')) throw new Error('an old card came up with the HUD: "' + textOf(a.slot, 'mv_info_title') + '"'); yield 2;
    hit('review4: !pilot, !air, !class pilot, !armory pilot, !awp: one line each, on the screen or (HUD off) in chat');
  });
  // a long kill from the base, with no server that keeps points (with one: scenario=spawnsafe SS4)
  piece('review4: a base kill without points', 6, function* () {
    yield after('review4: asked with the HUD off'); yield* holdPiece('review4'); yield ready();
    const bot = () => everyone().find((c) => c.bot && c.team === 2 && c.pawn.hp > 0 && P(c) && P(c).deployed && !P(c).aiRole && !P(c).heli && P(c).mount < 0); yield until(bot, 'an enemy bot', 60);
    const v = bot(), b = D.fn.ssBase(3), n = D.stats.baseKills || 0; putAt(a, { x: b.x - 200, y: b.y }); putAt(v, { x: b.x - 3200, y: b.y }); v.god = false; P(v).protectUntil = 0; P(a).toastUntil = 0;
    v.pawn.TakeDamage({ damage: 500, damageTypes: DT.BULLET, attacker: a.pawn, weapon: new Weapon('weapon_m4a1', a.pawn) }); yield 0.1;
    if ((D.stats.baseKills || 0) !== n + 1 || toastOf(a) !== 'LONG SHOT FROM BASE - NO REWARD') throw new Error('a base kill without an economy: "' + toastOf(a) + '"');
    hit('review4: a base kill on a server without points does not speak of points');
  });
  const PTS = (n) => { P(a).reqTold = new Set([...CONFIG.UNLOCK_ORDER, 'nade']); plugin.setPoints(a.slot, n); };      // (no "UPGRADE READY" over the line looked for)
  piece('review4: he leaves with a question under way', 7, function* () {
    yield after('review4: a base kill without points'); yield* holdPiece('review4');
    plugin.mute = false; plugin.sendOn(); yield until(() => D.fn.armoryOpen(), 'the plugin', 10); yield ready(); const name = P(a).name, n0 = D.srv.lost;
    for (const w of ['!armory frag', '!crate']) {
      if (w === '!crate') { putAt(a, baseSpot(3, 6)); P(a).cls = 'support'; } PTS(30); chat(a, w); if (![...D.srv.pend.keys()].some((k) => k.startsWith(a.slot + ':'))) throw new Error(w + ': no question under way');
      quit(); yield CONFIG.SERVER.ANSWER_WAIT + 1; if (!D.srv.on || D.srv.lost !== n0) throw new Error(w + ', then gone: the plugin was given up for it');
      yield* back(name, 3); yield ready();
    }
    hit('review4: a man who leaves in the frame of his buy or !crate does not close the armory');
  });
  // dead, he plays a bot until it dies too: that was not his life (whether CS2 reports the kill of a taken over bot under his slot is not known)
  piece('review4: a bot\'s body dies under a PILOT', 8, function* () {
    yield after('review4: he leaves with a question under way'); yield* holdPiece('review4'); yield ready(); const C = D.CONFIG.GAME.CLASSES.pilot, max = C.max; C.max = 99;
    for (const how of ['bought', 'earned']) {
      const pr = P(a); PTS(0); pr.seatLives = 0; plugin.acc(a.slot).unlocks.clear(); plugin.state(a.slot, 0, 'test'); pr.cls = 'rifleman'; if (how === 'earned') { D.fn.grantSeat(pr); pr.cls = 'pilot'; pr.clsPick = true; }
      for (const h of D.helis[3]) { if (h.owner >= 0 && !(ctls[h.owner] || {}).bot) h.owner = -1; h.yieldTo = -1; }
      a.god = false; pr.protectUntil = 0; a.pawn.hp = 0; hooks.kill({ player: a.pawn }); yield 0.3; if (how === 'bought') { PTS(COSTS.pilot); chat(a, '!pilot'); yield 0.3; }
      const lives = how === 'earned' ? 1 : 0; if (pr.seatLives !== lives || pr.cls !== 'pilot') throw new Error(how + ', dead: ' + pr.cls + ', ' + pr.seatLives + ' lives "' + toastOf(a) + '"');
      const b = need(everyone().find((c) => c.bot && c.team === 3 && c.pawn.hp > 0 && !c.pawn.driver && P(c) && P(c).deployed), 'a bot of his side');
      a.ctrl = b.pawn; b.pawn.driver = a; hooks.botctl({ controller: a }); yield 0.5;
      P(b).protectUntil = 0; pr.protectUntil = 0; b.pawn.TakeDamage({ damage: 500, damageTypes: DT.BULLET, damageFlags: DF.FORCE_DEATH }); yield 0.1; const body = b.pawn; a.ctrl = null; body.driver = null; hooks.botctl({ controller: a }); spawn(a); yield 0.3;
      if (body.hp > 0 || pr.cls !== 'pilot' || pr.seatLives !== lives || pr.unlocks.has('pilot') !== (how === 'bought')) throw new Error(how + ', the bot\'s body died: ' + pr.cls + ', ' + pr.seatLives + ' lives, unlocks [' + [...pr.unlocks] + ']');
      yield ready(); a.god = true; if (P(a).cls !== 'pilot') throw new Error(how + ': deployed as ' + P(a).cls);
    }
    C.max = max; P(a).seatLives = 0; chat(a, '!infantry'); hit('review4: a PILOT seat, bought or earned, does not end with the body of a bot he plays');
  });
  // the plugin is there and does nothing on this map (its credits are off, say): not a MonsoonMode, which sends no list of features at all
  piece('review4: a plugin with no feature', 9, function* () {
    yield after('review4: a bot\'s body dies under a PILOT'); yield* holdPiece('review4'); yield ready(); const F = plugin.features, n0 = D.srv.lost; PTS(30); yield 0.2; if (P(a).rq !== 30) throw new Error('not in server mode');
    plugin.features = ''; plugin.sendOn(); yield 0.2; if (!D.srv.on || D.srv.eco || D.fn.armoryOpen() || P(a).rq) throw new Error('an "on" with no feature: economy ' + D.srv.eco + ', ' + P(a).rq + ' points');
    putAt(a, baseSpot(3, 6)); P(a).cls = 'support'; chat(a, '!crate'); yield 0.1; if (!D.crates.some((c) => c.slot === a.slot)) throw new Error('no crate at once by the map\'s own rule');
    yield CONFIG.SERVER.ANSWER_WAIT + 1; if (!D.srv.on || D.srv.lost !== n0) throw new Error('the plugin was given up: lost ' + (D.srv.lost - n0));
    P(a).cls = 'rifleman'; plugin.features = F; plugin.sendOn(); yield 0.3; if (!D.fn.armoryOpen()) throw new Error('not open again');
    hit('review4: a plugin with no active feature: armory closed, crates by the map\'s rule at once, no loss');
  });
  // WarfareMode 1.1 with prices in its config: it pays base 0 as told, so an armory would show prices nobody can ever reach
  piece('review4: an older plugin with prices of its own', 10, function* () {
    yield after('review4: a plugin with no feature'); yield* holdPiece('review4'); yield ready(); const { version, v12, v13 } = plugin;
    plugin.version = '1x1x0'; plugin.v12 = plugin.v13 = false; plugin.rules.costs = { rifle: 8, awp: 16 }; plugin.reload(true); yield 0.5; const n = L.length, c1 = plugin.rules.costs;
    D.fn.reqEarn(P(a), 'kill'); D.fn.reqEarn(P(a), 'capture'); yield 0.2; if (said(/ earn /, n).length !== 2 || P(a).rq) throw new Error('1.1 paid ' + P(a).rq);
    P(a).toastUntil = 0; chat(a, '!armory'); yield 0.2; if (!D.srv.eco || D.fn.armoryOpen() || toastOf(a) !== 'NO ARMORY HERE') throw new Error('the armory of 1.1 with ' + JSON.stringify(c1) + ': "' + toastOf(a) + '"');
    putAt(a, baseSpot(3, 6)); P(a).cls = 'support'; for (const x of D.crates) if (x.slot === a.slot) x.until = 0; yield 1; chat(a, '!crate'); yield 0.3; if (!D.crates.some((x) => x.slot === a.slot)) throw new Error('no crate from 1.1: "' + toastOf(a) + '"');
    // 1.2 with a price for a single grenade: it would take the points and hand out none
    P(a).cls = 'rifleman'; plugin.version = '1x2x0'; plugin.v12 = true; plugin.rules.costs = { smoke: 3, awp: 16 }; plugin.reload(true); yield 0.5; plugin.setPoints(a.slot, 9); yield 0.1; P(a).toastUntil = 0; const n2 = L.length; chat(a, '!armory smoke'); yield 0.2;
    if (!D.fn.armoryOpen() || D.fn.costOf('awp') !== 16 || D.fn.costOf('smoke') !== undefined || said(/ buy smoke/, n2).length || P(a).rq !== 9) throw new Error('smoke from 1.2: "' + toastOf(a) + '", ' + P(a).rq + ' points');
    plugin.version = version; plugin.v12 = v12; plugin.v13 = v13; plugin.rules.costs = {}; plugin.reload(true); yield 0.5; if (!D.fn.armoryOpen() || D.fn.costOf('smoke') === undefined) throw new Error('not open again with this one');
    hit('review4: WarfareMode 1.1 with prices in its config: the armory stays closed, its crates work; 1.2 with a price for a smoke sells none');
  });
  // (tools) the script is reloaded while the plugin is silent, after a round began that it was never told of; without such a round nothing is said
  piece('review4: a round never told, over a script reload', 11, function* () {
    yield after('review4: an older plugin with prices of its own'); yield ready(); const lost = function* () { plugin.mute = true; yield until(() => !D.srv.on, 'the loss', CONFIG.SERVER.PING_EVERY + CONFIG.SERVER.ANSWER_WAIT + 2); };
    PTS(28); plugin.acc(a.slot).unlocks.add('rifle'); plugin.state(a.slot, 0, 'test'); yield* lost(); reloadNow = true; yield 0.5; let n = L.length; plugin.mute = false; plugin.sendOn(); yield 0.4;
    if (said(/ round /, n).length || P(a).rq !== 28 || !P(a).unlocks.has('rifle')) throw new Error('no new round: ' + said(/ round /, n) + ', ' + P(a).rq + ' points');
    yield ready(); yield* lost(); const r0 = D.stats.rounds; restartAt = time; yield until(() => D.stats.rounds > r0, 'the next round', 5); yield 1; reloadNow = true; yield 0.5; n = L.length; plugin.mute = false; plugin.sendOn(); yield 0.4;
    if (said(/ round /, n).length !== 1 || P(a).rq !== plugin.carry || P(a).unlocks.size) throw new Error('a round it was not told of: ' + said(/ round /, n) + ', ' + P(a).rq + ' points [' + [...P(a).unlocks] + ']');
    hit('review4: a round that began while the plugin was silent is told after a script reload too');
  });
  // payloads cut short (the real plugin sends none): an empty field is not 0
  piece('review4: payloads cut short', 12, function* () {
    yield after('review4: a round never told, over a script reload'); yield ready(); PTS(20); yield 0.1; const z = ctls[0]; if (z) { z.stunt = curPiece.name; curPiece.actors.push(z); if (!z.bot) plugin.setPoints(0, 3); }      // (he asks for nothing meanwhile)
    const now1 = () => [P(a), z && P(z)].map((q) => (q ? q.rq + ' [' + [...q.unlocks] + ']' : '')).join(', '), was = now1();
    for (const x of ['s1..25.awp.0.sync', 's1.' + a.slot, 's1.' + a.slot + '.x.awp', 's1.' + a.slot + '.20', 'b1.' + a.slot + '.awp', 'b1.' + a.slot + '.awp..14', 'b1..awp.0.14', 'k1..1.0', 'm1']) { plugin.send(x); yield 0.05; if (now1() !== was) throw new Error(x + ': ' + was + ' -> ' + now1()); }
    hit('review4: a payload with an empty or missing slot, balance or code changes nothing');
  });
  piece('review4: an item changed into one this build lacks', 13, function* () {
    yield after('review4: payloads cut short'); yield ready(); yield until(() => D.shop.on && D.shop.items.has('usmcerdla'), 'the shop', 10); P(a).cls = 'rifleman'; putAt(a, baseSpot(3)); yield 0.5;
    const id = 'usmcerdla', look = 'models/' + plugin.catalog.get(id).map + '.vmdl', own = a.pawn.model; if (own === look) throw new Error('his class wears it anyway');
    plugin.give(a, id); yield 0.5; if (a.pawn.model !== look) throw new Error('not worn: ' + a.pawn.model);
    for (let k = 0; k < 2; k++) {      // (the second time he is told of it again)
      const n = L.length; plugin.send('i1.' + id + '.skin.ct.all.player/gmod/none/none.map'); yield 0.5;
      if (D.shop.items.has(id) || a.pawn.model !== own || said(/ items /, n).length || said(new RegExp('^' + a.slot + ' refused skin rifleman ' + id + ' 1$'), n).length !== 1) throw new Error('round ' + k + ': the map has ' + JSON.stringify(D.shop.items.get(id)) + ', he wears ' + a.pawn.model + ', ' + said(/ (items|refused) /, n));
      plugin.refused.delete(id); plugin.sendPack(id, plugin.catalog.get(id)); yield 0.5; if (!D.shop.items.has(id) || a.pawn.model !== look) throw new Error('its own model again: ' + a.pawn.model);
    }
    hit('review4: an item whose new model this build lacks is dropped and refused, not worn in its old look');
  });
  // the answer to a buy comes when it comes: where he may be PILOT at once is decided then, and nobody is moved from anywhere to the pad
  piece('review4: the seat\'s answer comes late', 14, function* () {
    yield after('review4: an item changed into one this build lacks'); yield* holdPiece('review4'); yield ready(); yield* cards(true);
    const C = D.CONFIG.GAME.CLASSES.pilot, max = C.max, apply = plugin.apply.bind(plugin), lag = []; let on = false, pr, p0, d0; C.max = 99;
    plugin.apply = (w) => { if (on && w[1] === 'buy') lag.push(w); else apply(w); };
    const bare = () => { pr.seatLives = 0; plugin.acc(a.slot).unlocks.clear(); PTS(30); };
    const ask = function* () {
      yield ready(); pr = P(a); bare(); chat(a, '!infantry'); yield until(() => D.fn.airframeOpen(pr), 'an airframe open to him', 90); yield 0.5; putAt(a, baseSpot(3)); padHop(a); pr.lastCombat = -99;
      on = true; chat(a, '!pilot'); yield 1; if (lag.length !== 1 || pr.cls === 'pilot') throw new Error('no buy under way: ' + pr.cls + ' "' + toastOf(a) + '"');
    };
    const answer = function* () { p0 = { ...a.pawn.pos }; d0 = pr.deployedAt; pr.toastUntil = 0; on = false; for (const w of lag.splice(0)) apply(w); yield 0.3; };
    yield* ask(); const f = D.flags[1].pos; putAt(a, { x: f.x + 1200, y: f.y }); yield 0.3; yield* answer();
    if (d2(p0, a.pawn.pos) > 100 || pr.deployedAt !== d0 || pr.cls !== 'pilot' || pr.rq !== 30 - COSTS.pilot || toastOf(a) !== 'PILOT: NEXT DEPLOY') throw new Error('in the field by then: moved ' + d2(p0, a.pawn.pos).toFixed(0) + ' u, ' + pr.cls + ', ' + pr.rq + ' points, "' + toastOf(a) + '"');
    yield* ask(); yield* answer(); if (pr.cls !== 'pilot' || pr.deployedAt === d0 || !pr.protectPilot || !(pr.protectUntil > time) || !D.fn.nearOwnPad(3, a.pawn.pos)) throw new Error('still at his pad: ' + pr.cls + ', deployed again ' + (pr.deployedAt !== d0) + ', a PILOT\'s cover ' + pr.protectPilot);
    // the server takes the seat while he flies: he stays PILOT with his helicopter until he is out of it
    yield until(() => D.helis[3].some((h) => h.ent && h.state === 'parked' && h.seats[0].slot < 0), 'a helicopter', 90); const h = D.helis[3].find((x) => x.ent && x.state === 'parked' && x.seats[0].slot < 0), keep = [h.owner, h.state, h.landed];
    for (const x of D.helis[3]) if (x.owner === a.slot) x.owner = -1; h.owner = a.slot; if (!D.fn.enterHeli(pr, a.pawn, h, 0)) throw new Error('he could not board'); h.state = 'flying'; h.landed = false; plugin.acc(a.slot).unlocks.clear(); plugin.state(a.slot, 0, 'sync'); const got = [pr.unlocks.size, pr.cls, pr.heli === h, h.owner === a.slot];
    [, h.state, h.landed] = keep; D.fn.unseat(pr, a.pawn, ''); plugin.state(a.slot, 0, 'sync'); yield 0.1;
    if (got.join() !== [0, 'pilot', true, true].join() || pr.cls !== 'rifleman' || h.owner === a.slot) throw new Error('an s1 without the seat, in the air: ' + got + '; on the ground: ' + pr.cls);
    C.max = max; delete plugin.apply; hit('review4: a late answer: PILOT at the next deploy in the field, at once at the pad with a PILOT\'s cover; a seat taken in the air ends on the ground');
  });
  // what waits in the queue for a shop that has gone is not sent any more
  piece('review4: the shop goes with lines waiting', 15, function* () {
    yield after('review4: the seat\'s answer comes late'); yield ready(); const F = plugin.features; yield until(() => D.shop.on && !D.srv.queue.length, 'the shop', 10);
    plugin.features = 'economy-skins'; plugin.sendOn(); for (let k = 0; k < 90; k++) D.srv.queue.push('echo mv_evt ' + a.slot + (k % 3 ? ' wear ct' : ' shop skin'));
    yield until(() => !D.shop.on, 'the shop gone', 5); const n = L.length, left = D.srv.queue.length; yield 1;
    if (left || said(/ (wear|shop|items|refused)\b/, n).length) throw new Error(left + ' lines waited, ' + said(/ (wear|shop|items|refused)\b/, n).length + ' went to a plugin without a shop');
    plugin.features = F; plugin.sendOn(); yield 0.5; if (!D.shop.on) throw new Error('the shop did not come back');
    hit('review4: lines of the shop still in the queue go with the shop');
  });
}
// ---- the server's shop (src/29_shop.js; create/serverplugins/WarfareMode/docs/CONTRACT.md 4, 5 and 9). humans=6.
if (SCEN === 'shop') {
  const grab = (c) => { c.stunt = curPiece.name; c.q = []; c.hold = 0; curPiece.actors.push(c); return c; };
  const after = (name) => until(() => pieces.every((x) => x.name !== name || x.done), 'set piece "' + name + '" to finish', 400);
  const lines = plugin.said;                                                          // every line the script sent, as text
  const said = (re, from) => lines.slice(from || 0).filter((l) => re.test(l));
  const M = (s) => 'models/player/gmod/' + s + '/' + s + '.vmdl', SMOCK = M('ms_pavn_sf'), TUNIC = M('ms_pavn_officer'), ERDL = M('ms_usmc_1');
  const toastOf = (c) => textOf(c.slot, 'mv_toast_text');
  // his standard uniform: the script's own rule with no shop
  const stdOf = (c) => { const pr = P(c), k = pr.cls === 'pilot' ? 'PILOT' : CONFIG.SKIN_KEY[pr.cls] || 'RIFLEMAN', l = D.fn.skinList(c.team, k); return l[c.slot % l.length]; };
  // the look asked for must differ from his standard one, or the test proves nothing: a man whose standard uniform is not in `not`
  function* man(team, not) {
    const free1 = () => everyone().find((c) => !c.bot && c.team === team && !c.stunt && c.pawn.hp > 0 && P(c) && P(c).deployed && P(c).team === team && !P(c).heli && P(c).mount < 0 && !P(c).board && !isAir(P(c)) &&
                                               !(not || []).includes(D.fn.skinList(team, 'RIFLEMAN')[c.slot % D.fn.skinList(team, 'RIFLEMAN').length]));
    yield* holdPiece('shop'); yield* fetchOne(team, undefined, free1, (c) => !(not || []).includes(D.fn.skinList(team, 'RIFLEMAN')[c.slot % D.fn.skinList(team, 'RIFLEMAN').length])); yield until(free1, 'a deployed human of team ' + team + ' on foot', 120);
    const a = grab(free1()); a.god = true; putAt(a, baseSpot(team)); P(a).protectUntil = 0;
    P(a).cls = 'rifleman'; P(a).kitNext = ''; yield 0.4; return a;
  }
  const wears = (c, m) => until(() => c.pawn.hp > 0 && c.pawn.model === m, 'slot ' + c.slot + ' in ' + m, 3);
  const standard = (c) => until(() => c.pawn.hp > 0 && c.pawn.model === stdOf(c), 'slot ' + c.slot + ' in his standard uniform', 3);
  piece('shop handshake', 3, function* () {
    yield until(() => D.shop.on && !D.shop.listDue, 'the shop on', 10); yield 0.3;
    const hello = said(/^-1 hello /)[0].split(' ');
    if (hello.length !== 10 || hello[9] !== '1') throw new Error('hello has no 8th argument 1: ' + hello.join(' '));
    const items = said(/^-1 items /);
    // "0" first (the script has no list), then every announced item whose model a cache prop holds, once, in the order they came. The ones this
    // build has no model for are left out without a word: no line, no toast, not worn by a man who owns one
    const ids = (ls) => ls.flatMap((l) => l.split(' ').slice(3)).flatMap((w) => w.split('-'));
    const have = new Set([...world.values()].map((e) => e.model)), all = [...plugin.catalog], want = all.filter(([, x]) => have.has('models/' + x.map + '.vmdl')).map(([id]) => id);
    if (items[0] !== '-1 items skin 0' || ids(items.slice(1)).join() !== want.join() || !want.join().startsWith('usmcerdla,usmcerdlb,pavnsmock,pavntunic,vcblacka,vcblackb')) throw new Error('items lines: ' + items.join(' | '));
    if (lines.findIndex((l) => / wear /.test(l)) < lines.indexOf('-1 items skin 0')) throw new Error('a wear line before the items');
    const none = all.map(([id]) => id).find((id) => !want.includes(id) && plugin.catalog.get(id).keys.includes('rifleman'));
    if (none) {
      const a = yield* man(plugin.catalog.get(none).side === 't' ? 2 : 3); yield standard(a); const n = lines.length; P(a).toastUntil = 0; plugin.give(a, none); yield 0.6;
      if (D.shop.items.has(none) || lines.slice(n).some((l) => / (refused|items) /.test(l)) || P(a).toastUntil > time || a.pawn.model !== stdOf(a)) throw new Error('an item without a model here (' + none + '): ' + lines.slice(n) + ' "' + toastOf(a) + '" ' + a.pawn.model);
      plugin.take(a, none);
    }
    for (const l of lines) for (const w of l.split(' ')) if (!/^[A-Za-z0-9_./-]+$/.test(w) || w.length > 160) throw new Error('a word CS2 or the plugin would not take: ' + l);
    yield until(() => everyone().filter((c) => !c.bot && P(c) && P(c).team).every((c) => P(c).wearOk && said(new RegExp('^' + c.slot + ' wear ' + (c.team === 2 ? 't' : 'ct') + '$')).length), 'a wear line and an answer for every human', 20);
    if (said(/ wear /).some((l) => ctls[+l.split(' ')[0]].bot)) throw new Error('a bot was asked for');
    // longer catalogs: 9 ids an argument, 2 arguments a line, every id once and all of them accepted in one tick
    for (const extra of [10 - want.length, 19 - want.length, 40].filter((x) => x > 0)) {      // (a map with 18 looks of its own is past the first already)
      const long = []; for (let i = 0; i < extra; i++) { const id = 'zzlongtestit' + (10 + i); long.push(id); plugin.catalog.set(id, { kind: 'skin', side: 't', keys: [], map: 'player/gmod/ms_pavn_sf/ms_pavn_sf' }); }
      const n0 = lines.length; plugin.sendOn(); yield 0.5; const it = said(/^-1 items skin /, n0), got = ids(it.slice(1)), n = want.length + extra;
      if (it[0] !== '-1 items skin 0' || got.length !== n || new Set(got).size !== n || long.some((id) => !got.includes(id) || !plugin.listed.get('skin').has(id))) throw new Error(n + ' items: ' + got.length + ' told: ' + it.join(' | '));
      if (it.length !== 1 + Math.ceil(n / 18) || it.some((l) => l.length > 380 || l.split(' ').length > 5 || l.split(' ').slice(3).some((w) => w.split('-').length > 9))) throw new Error(n + ' items in ' + it.length + ' line(s) of ' + it.map((l) => l.length));
      for (const id of long) { plugin.catalog.delete(id); D.shop.items.delete(id); }
    }
    plugin.listed.clear(); plugin.sendOn(); yield 0.3;
    hit('shop handshake: hello 1, "items skin 0", the announced items this build can show (also longer lists, up to 40 more), wear per human (no bots)');
  });
  piece('shop buy and take', 6, function* () {
    yield after('shop handshake');
    const a = yield* man(2, [SMOCK, TUNIC]); yield standard(a); yield 2.2;             // (2 s after the question a change counts as his own doing)
    plugin.give(a, 'pavnsmock'); yield wears(a, SMOCK);
    if (toastOf(a) !== 'UNIFORM ON') throw new Error('no word of the new uniform: "' + toastOf(a) + '"');
    plugin.take(a, 'pavnsmock'); yield standard(a); if (toastOf(a) !== 'CLASS UNIFORM') throw new Error('no word of the class uniform: "' + toastOf(a) + '"');
    P(a).cls = 'sniper'; yield 0.5; plugin.give(a, 'pavntunic'); yield 0.3;            // the tunic is not for snipers
    if (a.pawn.model === TUNIC || !/^SAVED: OTHER CLASS$/.test(toastOf(a))) throw new Error('a tunic on a sniper, or no word: ' + a.pawn.model + ' "' + toastOf(a) + '"');
    P(a).cls = 'rifleman'; yield wears(a, TUNIC);                                     // the class change alone puts it on
    plugin.take(a, 'pavntunic'); yield standard(a);
    hit('shop: bought alive, per class, taken away, the player told');
  });
  piece('shop dead pawn', 12, function* () {
    yield after('shop buy and take');
    const a = yield* man(3, [ERDL]); yield standard(a); yield 2.2;
    const dead = a.pawn, d0 = stats.setModelDead || 0; a.god = false; P(a).protectUntil = 0; dead.TakeDamage({ damage: 500, damageTypes: DT.BULLET }); a.god = true;
    if (dead.hp > 0) throw new Error('he did not die');
    plugin.give(a, 'usmcerdla'); yield 1;
    if (dead.model === ERDL || (stats.setModelDead || 0) !== d0) throw new Error('a shop uniform on a corpse');
    yield until(() => ctls[a.slot] === a && a.pawn !== dead && a.pawn.hp > 0 && a.pawn.model === ERDL, 'the uniform on his next life', 20);
    yield until(() => P(a).deployed, 'him deployed', 40); P(a).cls = 'rifleman'; yield 0.5;
    // the shop is the only place where a look is chosen: the old chat words change nothing (and with a shop on nothing is called unknown)
    for (const w of ['!uniform', '!uniforms', '!skins']) { const n0 = lines.length; say(a, w); yield 0.5; if (a.pawn.model !== ERDL || said(/ shop( |$)/, n0).length) throw new Error(w + ' did something: ' + a.pawn.model + ' ' + said(/ shop/, n0)); }
    // killed right after the plugin was asked for that very model: the new pawn needs it again (SKIN_RESEND held the second line back)
    { plugin.take(a, 'usmcerdla'); yield standard(a); plugin.give(a, 'usmcerdla'); yield wears(a, ERDL); const pw = a.pawn; a.god = false; P(a).protectUntil = 0; pw.hp = 0; die(pw, undefined); a.god = true;
      yield until(() => ctls[a.slot] === a && a.pawn !== pw && a.pawn.model === ERDL, 'the uniform on the pawn after a quick death', 8); yield until(() => P(a).deployed, 'him deployed', 40); }
    plugin.take(a, 'usmcerdla'); yield standard(a);
    hit('shop: bought while dead worn on the next life; !uniform is gone');
  });
  piece('shop refusals', 20, function* () {
    yield after('shop dead pawn');
    const a = yield* man(2, [M('ms_vc_1')]); yield standard(a); const n0 = lines.length, w = (x) => plugin.send('w1.' + a.slot + '.t.skin.' + x);
    const IT = D.shop.items.get('vcblacka'), real = IT.model;
    for (const [send, want] of [['rifleman-nosuchitem', 'rifleman nosuchitem 1'], ['rifleman-constructor', 'rifleman constructor 1'], ['rifleman-usmcerdla', 'rifleman usmcerdla 2'], ['rifleman-vcblacka', 'rifleman vcblacka 4']]) {
      if (/ 4$/.test(want)) IT.model = 'models/not/cached.vmdl';
      for (let k = 0; k < 2; k++) {
        w(send); yield 0.5;
        if (a.pawn.model !== stdOf(a)) throw new Error(send + ': he wears ' + a.pawn.model);
        if (said(/ refused /, n0).filter((l) => l === a.slot + ' refused skin ' + want).length !== 1) throw new Error(want + ' not told exactly once: ' + said(/ refused /, n0).join(' | '));
        w('0');
      }
    }
    IT.model = real;
    P(a).cls = 'sniper'; yield 0.3; w('sniper-pavntunic'); yield 0.5;
    if (!said(/ refused /, n0).includes(a.slot + ' refused skin sniper pavntunic 3')) throw new Error('no code 3: ' + said(/ refused /, n0));
    if (!/UNIFORM NOT ALLOWED/.test(toastOf(a))) throw new Error('the player was not told: "' + toastOf(a) + '"');
    P(a).cls = 'rifleman'; plugin.refused.clear(); plugin.sendWear(a.slot); yield 0.3;
    // a bot, another side, an unknown kind, a slot with nobody, a payload from the future: ignored
    const b = everyone().find((c) => c.bot && c.pawn.hp > 0 && P(c) && P(c).team === 2), bad0 = D.srv.bad;
    plugin.send('w1.' + b.slot + '.t.skin.rifleman-pavntunic'); plugin.send('w1.' + a.slot + '.ct.skin.rifleman-usmcerdla'); plugin.send('w1.' + a.slot + '.t.kit.rifleman-kitone');
    plugin.send('w1.60.t.skin.0'); plugin.send('z9.' + a.slot + '.1'); yield 0.5;
    if (P(b) && P(b).wear) throw new Error('a bot has a shop uniform');
    if (D.srv.bad !== bad0) throw new Error('counted as unreadable');
    yield standard(a);
    hit('shop refusals: codes 1 to 4 once each, normal uniform; bots, wrong side, unknown payloads ignored');
  });
  piece('shop late answer', 30, function* () {
    yield after('shop refusals');
    const a = yield* man(3, [ERDL]);
    plugin.loading.add(plugin.idOf(a)); plugin.give(a, 'usmcerdla');                   // his account says ERDL, but it has not loaded
    const n0 = lines.length, q = P(a); q.wearOk = false; q.wearAsks = 0; q.wearAt = -99;     // (as at his join)
    yield 21;
    const asks = said(new RegExp('^' + a.slot + ' wear ct$'), n0).length;
    if (asks !== 4) throw new Error(asks + ' questions in 21 s (want 1 + 3)');
    if (!D.srv.on) throw new Error('a missing w1 was taken for a lost plugin');
    if (a.pawn.model !== stdOf(a)) throw new Error('not his standard uniform while waiting');
    plugin.loaded(a); yield wears(a, ERDL); plugin.take(a, 'usmcerdla'); yield standard(a);
    hit('shop: account still loading: asked 1 + 3 times, standard uniform, dressed when it came');
  });
  piece('shop side change', 60, function* () {
    yield after('shop late answer');
    const a = yield* man(2, [SMOCK]); plugin.give(a, 'pavnsmock'); plugin.give(a, 'usmcerdla'); yield wears(a, SMOCK);
    const n0 = lines.length; a.god = false; a.pawn.hp = 0; die(a.pawn, undefined); a.team = 3;
    yield until(() => ctls[a.slot] === a && a.pawn.hp > 0 && P(a).team === 3, 'him on the other side', 20);
    plugin.send('w1.' + a.slot + '.t.skin.rifleman-pavnsmock');                        // the old side's answer, late
    yield wears(a, ERDL);
    if (!said(new RegExp('^' + a.slot + ' wear ct$'), n0).length) throw new Error('not asked again for the new side');
    if (said(new RegExp('^' + a.slot + ' refused '), n0).length) throw new Error('an old answer was used: ' + said(/ refused /, n0));
    a.pawn.hp = 0; die(a.pawn, undefined); a.team = 2;
    yield until(() => ctls[a.slot] === a && a.pawn.hp > 0 && P(a).team === 2, 'him back', 20);
    yield wears(a, SMOCK); plugin.take(a, 'pavnsmock'); plugin.take(a, 'usmcerdla'); yield standard(a);
    hit('shop: side change forgets, asks again, drops the answer for the old side');
  });
  piece('shop pack items', 80, function* () {
    yield after('shop side change');
    const a = yield* man(3), n0 = lines.length, PK = 'models/player/gmod/ms_test_pack/ms_test_pack.vmdl';
    plugin.catalog.set('testpack', { kind: 'skin', side: 'ct', keys: ['rifleman', 'sniper'], path: 'player/gmod/ms_test_pack/ms_test_pack' }); plugin.give(a, 'testpack');
    plugin.listed.clear(); plugin.sendOn();                                           // (as at a map start: the list, then i1)
    yield until(() => a.pawn.model === PK, 'the pack uniform on', 5);
    if (!said(/^-1 items skin .*\btestpack\b/, n0).length) throw new Error('the pack item was not accepted by an items line: ' + said(/ items /, n0));
    const packs = () => [...D.shop.items.values()].filter((x) => x.pack).length; let no0 = D.stats.shopNotTaken || 0; const n1 = lines.length;
    for (const x of ['badone.skin.ct.all.weapons/x/x', 'BadId.skin.ct.all.player/x/x', 'badkit.kit.ct.all.player/x/x', 'badcar.vehicle.ct.all.player/x/x', 'badkey.skin.ct.nokey.player/x/x', 'badside.skin.x.all.player/x/x', 'baddot.skin.ct.all.player/../x.y']) plugin.send('i1.' + x);
    yield 0.2; if ((D.stats.shopNotTaken || 0) !== no0 + 7 || packs() !== 1 || lines.slice(n1).some((l) => !/ ping$/.test(l))) throw new Error('bad pack items: ' + ((D.stats.shopNotTaken || 0) - no0) + ' of 7 not taken, ' + packs() + ' held, ' + lines.slice(n1));
    // at most PACK_MAX models of the server's pack; the map's own do not count
    const max = CONFIG.SHOP.PACK_MAX; no0 = D.stats.shopNotTaken || 0; for (let i = 0; i < max; i++) plugin.send('i1.manypack' + (10 + i) + '.skin.ct.all.player/x/x' + i); plugin.send('i1.oneofours.skin.ct.all.player/gmod/ms_usmc_1/ms_usmc_1.map');
    yield 0.3; if (packs() !== max || (D.stats.shopNotTaken || 0) !== no0 + 1 || !D.shop.items.has('oneofours')) throw new Error(packs() + ' pack items held (at most ' + max + ')');
    for (const id of [...D.shop.items.keys()]) if (/^(manypack|oneofours)/.test(id)) D.shop.items.delete(id);
    plugin.take(a, 'testpack'); yield standard(a); plugin.catalog.delete('testpack'); D.shop.items.delete('testpack');
    hit('shop pack: i1 accepted, worn, bad ones and the 25th left out');
  });
  // a pack item without classes of its own is for everyone: each class, the gun crews, a man at an emplaced gun, in a helicopter, a PILOT. Here
  // a model change puts his size back to 1, the worst it could do to a man in a seat: the script makes him small again
  piece('shop pack for everyone', 90, function* () {
    yield after('shop pack items');
    const a = yield* man(3), p = P(a), PK = M('ms_test_all'), OTHER = 'agents/other.vmdl', set0 = plugin.env.setModel; plugin.env.setModel = (pawn, m) => { set0(pawn, m); pawn.scale = 1; };
    plugin.catalog.set('packall', { kind: 'skin', side: 'ct', keys: [], path: PK.slice(7, -5) }); plugin.give(a, 'packall'); plugin.listed.clear(); plugin.sendOn(); yield wears(a, PK);
    if (!lines.length || D.shop.items.get('packall').keys.length) throw new Error('an item for every class: ' + JSON.stringify(D.shop.items.get('packall')));
    const again = (what) => { a.pawn.model = OTHER; p.uniformDone = false; p.skinAsk = ''; return until(() => a.pawn.model === PK, what, 4); }, r0 = D.stats.shopRefused || 0;
    for (const cls of ['support', 'sniper', 'rifleman']) { p.cls = cls; yield 0.3; yield again('as ' + cls); if (!p.skinKey.endsWith(cls.toUpperCase())) throw new Error(cls + ' is ' + p.skinKey); }
    p.role = 'artillery'; yield 0.3; yield again('at the battery'); if (!p.skinKey.endsWith('ARTILLERY')) throw new Error('the crew is ' + p.skinKey); p.role = 'infantry';
    const m = D.mounts.find((x) => (x.team === 3 || !x.team) && x.user < 0); const held = a.pawn.weapons; a.pawn.weapons = []; m.user = a.slot; p.mount = D.mounts.indexOf(m); yield again('at a gun'); m.user = -1; p.mount = -1; a.pawn.weapons = held;      // (put at the gun by hand: hands empty, as a real gunner's)
    p.seatLives = 1; p.cls = 'pilot'; yield 0.3; yield again('as a PILOT on foot'); if (!p.skinKey.endsWith('PILOT')) throw new Error('the pilot is ' + p.skinKey);
    for (const back of [true, false]) {
      for (let n = 0; n < 4 && (!n || !p.heli); n++) {      // (again when the war took that helicopter from under him: the AI may be flying it)
      p.afk = false; p.afkAt = time;      // (he has pressed no key for a long while: an AFK man is put out of a seat)
      // (a stand-in man of the test in that seat on the ground gets out: both airframes were flown by them for 60 s)
      const off = () => { for (const h of D.helis[3]) { const q = h.ent && h.landed && ctls[h.seats[back ? h.seats.length - 1 : 0].slot]; if (q && !q.bot && q !== a && !q.stunt) D.fn.unseat(P(q), q.pawn, 'exit'); } return true; };
      yield until(() => off() && D.helis[3].some((h) => { const i = back ? h.seats.length - 1 : 0; return h.ent && !h.engineOut && h.landed && (h.seats[i].slot < 0 || ctls[h.seats[i].slot].bot) && D.fn.enterHeli(p, a.pawn, h, i); }), 'a seat in a helicopter on the ground', 60);
      yield again('in the ' + (back ? 'back' : 'cockpit')); yield 0.05; }
      if (!(a.pawn.scale < 0.1) || !p.hidden || !p.heli) throw new Error((back ? 'back' : 'cockpit') + ': he is ' + a.pawn.scale + ' high, in a seat ' + !!p.heli);
      D.fn.unseat(p, a.pawn, ''); yield 0.1; if (a.pawn.scale !== 1 || a.pawn.model !== PK) throw new Error('out of the seat: ' + a.pawn.scale + ' ' + a.pawn.model);
    }
    for (const h of D.helis[3]) if (h.owner === a.slot) h.owner = -1; p.cls = 'rifleman'; p.seatLives = 0; yield 0.2;
    if ((D.stats.shopRefused || 0) !== r0) throw new Error('refused: ' + said(/ refused /).slice(-3)); plugin.env.setModel = set0;
    // the plugin reloaded: it knows what the map loaded, he keeps it; and one that can't know names no pack item: his class's uniform
    plugin.reload(); yield 0.5; yield again('after a reload of the plugin'); plugin.reload(false, 0, false); yield standard(a); plugin.packs = true; plugin.take(a, 'packall'); plugin.catalog.delete('packall'); D.shop.items.delete('packall');
    hit('shop pack: an item without classes: every class, the battery, a gun, both kinds of helicopter seat, over a reload of the plugin');
  });
  // a human who plays a bot (dead, he took it over) leaves its body in the uniform it has, whatever he buys; the skins are the script's here
  piece('shop playing a bot', 100, function* () {
    yield after('shop pack for everyone');
    const a = yield* man(3, [ERDL]), F0 = plugin.features; plugin.features = 'economy-shop-credits'; plugin.skins = false; plugin.sendOn(); yield 0.3; if (D.srv.skins || !D.shop.on) throw new Error('the skins are not the script\'s');
    const bot = () => everyone().find((c) => c.bot && c.team === 3 && c.pawn.hp > 0 && P(c) && P(c).deployed && !P(c).heli && !c.pawn.driver); yield until(bot, 'a CT bot', 60);
    const b = bot(), bp = b.pawn, m = bp.model; b.god = true; a.pawn.hp = 0; die(a.pawn, undefined); a.ctrl = bp; bp.driver = a; hooks.botctl({ controller: a }); yield 0.2;
    plugin.give(a, 'usmcerdla'); yield 1; const wore = bp.model; a.ctrl = null; bp.driver = null; hooks.botctl({ controller: a }); spawn(a); b.god = false;
    if (wore !== m) throw new Error('his look went on the bot he played: ' + m + ' -> ' + wore);
    yield wears(a, ERDL); plugin.features = F0; plugin.skins = true; plugin.sendOn(); plugin.take(a, 'usmcerdla'); yield standard(a);
    hit('shop: playing a bot: its body keeps its uniform, his own next life has the look');
  });
  piece('shop messages', 110, function* () {
    yield after('shop playing a bot');
    const a = yield* man(2, [M('ms_vc_1')]), n0 = lines.length;
    say(a, '!looks'); say(a, '!looks'); yield 0.2;
    if (said(/ shop /, n0).join() !== a.slot + ' shop skin' || !/OPENING SHOP/.test(toastOf(a))) throw new Error('shop lines: ' + said(/ shop /, n0) + ' "' + toastOf(a) + '"');
    yield CONFIG.SHOP.OPEN_GAP; const n1 = lines.length; say(a, '!looks list'); yield 0.1; if (said(/ shop /, n1).join() !== a.slot + ' shop skin') throw new Error('!looks list (there is no list on the map any more): ' + said(/ shop /, n1));
    say(a, '!shop'); yield 0.2; if (/UNKNOWN/.test(toastOf(a))) throw new Error('!shop called unknown while the shop plugin answers it');
    hit('shop messages: !looks opens it once a second, !shop left to the plugin');
  });
  piece('shop plugin reloaded, no economy, lost', 125, function* () {
    yield after('shop messages');
    const a = yield* man(2, [SMOCK]); plugin.give(a, 'pavnsmock'); yield wears(a, SMOCK); yield 6;
    let n0 = lines.length; plugin.reload(); yield 0.5;
    if (!said(/^-1 hello /, n0).length || !said(/^-1 items skin /, n0).length || !said(new RegExp('^' + a.slot + ' wear t$'), n0).length) throw new Error('a reloaded plugin was not told again: ' + lines.slice(n0).join(' | '));
    yield wears(a, SMOCK);
    // a plugin that keeps no points: nobody does, the uniforms stay the server's
    plugin.features = 'skins-shop-credits'; plugin.sendOn(); yield 0.2; n0 = lines.length;
    D.fn.reqEarn(P(a), 'kill'); yield 0.2; if (D.fn.armoryOpen() || P(a).rq || said(/ earn /, n0).length) throw new Error('points without the economy: ' + P(a).rq + ' ' + said(/ earn /, n0));
    if (a.pawn.model !== SMOCK) throw new Error('uniform lost with the economy');
    plugin.features = 'economy-skins-credits'; plugin.sendOn(); yield standard(a);              // the shop switched off on a running server
    if (D.shop.on || P(a).wear) throw new Error('the shop still on');
    plugin.features = 'economy-skins-shop-credits'; plugin.sendOn(); yield wears(a, SMOCK);
    plugin.mute = true;
    yield until(() => !D.srv.on, 'the plugin missed', CONFIG.SERVER.PING_EVERY + CONFIG.SERVER.ANSWER_WAIT + 2); n0 = lines.length; yield standard(a);
    if (D.shop.on || P(a).wear || D.shop.items.size) throw new Error('worn items kept after the plugin was lost');
    say(a, '!looks'); yield 0.2; if (!/NO SHOP HERE/.test(toastOf(a))) throw new Error('no word that there is no shop: "' + toastOf(a) + '"');
    if (said(/ (shop|items|wear|refused)( |$)/, n0).length) throw new Error('shop lines to nobody: ' + lines.slice(n0));
    plugin.mute = false; yield until(() => D.srv.on, 'the plugin found again', CONFIG.SERVER.HELLO_EVERY + 5); yield wears(a, SMOCK);
    hit('shop: plugin reloaded (told again), no economy (no points, uniforms stay), shop off, plugin lost and back');
  });
}
// ---- events for the server's credits (srvEvent in src/27_server.js; WarfareMode docs/CONTRACT.md 13). humans=8.
if (SCEN === 'events') {
  const grab = (c) => { c.stunt = curPiece.name; c.q = []; c.hold = 0; curPiece.actors.push(c); return c; };
  const after = (name) => until(() => pieces.every((x) => x.name !== name || x.done), 'set piece "' + name + '" to finish', 400);
  const plain = (c) => c.pawn.hp > 0 && P(c) && P(c).deployed && P(c).team === c.team && !P(c).heli && P(c).mount < 0 && !P(c).board && !P(c).aiRole && !isAir(P(c));
  const pickOf = (team, bot) => everyone().find((c) => !!c.bot === bot && c.team === team && !c.stunt && plain(c));
  // a deployed man on foot; he cannot die unless a test wants it
  function* man(team, bot) { yield until(() => pickOf(team, !!bot), 'a deployed ' + (bot ? 'bot' : 'human') + ' of team ' + team, 120); const c = grab(pickOf(team, !!bot)); c.god = true; putAt(c, baseSpot(team, curPiece.actors.length)); P(c).protectUntil = 0; if (!bot && P(c).cls !== 'rifleman') P(c).cls = 'rifleman'; return c; }
  const n0 = () => plugin.events.length;
  // what was reported for him since n, as "kill assist"
  const got = (c, n) => plugin.events.slice(n).filter((e) => e.slot === c.slot).map((e) => e.name + (e.n > 1 ? 'x' + e.n : '')).join(' ');
  const same = (c, n, want, what) => { const g = got(c, n); if (g !== want) throw new Error(what + ': slot ' + c.slot + ' reported "' + g + '", expected "' + want + '"'); };
  const shoot = (v, a, dmg) => { v.god = false; P(v).protectUntil = 0; v.pawn.hp = 100; v.pawn.TakeDamage({ damage: dmg || 500, damageTypes: DT.BULLET, attacker: a.pawn, weapon: new Weapon(RIFLEW[a.team], a.pawn) }); };
  // the build's name list changed for the time of one shot (another man's kill in between would be missed too)
  const without = (name, fn) => { const E = CONFIG.SERVER.EVENTS; CONFIG.SERVER.EVENTS = E.filter((q) => q !== name); plugin.flips.push(time); try { fn(); } finally { CONFIG.SERVER.EVENTS = E; } };
  const back = function* (v) { yield until(() => ctls[v.slot] === v && v.pawn.hp > 0 && P(v) && P(v).deployed, 'slot ' + v.slot + ' back', 40); v.god = true; P(v).protectUntil = 0; };
  const noFlags = () => { for (const f of D.flags) { f.owner = 0; f.prog = 0; f.capTeam = 0; } };
  piece('events handshake', 3, function* () {
    yield until(() => D.srv.cred && plugin.names, 'the event names at the plugin', 10); yield 0.2;
    const L = plugin.said, i = L.findIndex((l) => /^-1 events /.test(l));
    if (L[i] !== '-1 events kill-killbot-assist-capture-defend-aircraft-gun-spotter-repair resupply-field-roundwon-heal') throw new Error('events line: ' + L[i]);      // (the contract's test vector)
    if (L.slice(0, i).some((l) => / ev /.test(l))) throw new Error('an event before the list');
    let k = L.length; plugin.sendOn(); yield 0.3; if (!L.slice(k).some((l) => /^-1 events /.test(l))) throw new Error('a second "on" was not answered with the list');
    // a long list and none at all: at most 9 names an argument, 2 arguments a line, every name once
    const real = CONFIG.SERVER.EVENTS.slice(); CONFIG.SERVER.EVENTS = []; for (let j = 0; j < 31; j++) CONFIG.SERVER.EVENTS.push('zzlongeventname' + String.fromCharCode(97 + j % 26) + (j > 25 ? 'z' : ''));
    CONFIG.SERVER.EVENTS = CONFIG.SERVER.EVENTS.map((x) => x.slice(3)); k = L.length; plugin.sendOn(); yield 0.4;
    const ll = L.slice(k).filter((l) => /^-1 events /.test(l)), names = ll.flatMap((l) => l.split(' ').slice(2)).flatMap((w) => w.split('-'));
    if (ll.length !== 2 || names.join() !== CONFIG.SERVER.EVENTS.join() || ll.some((l) => l.length > 380 || l.split(' ').length > 4)) throw new Error('a long list: ' + ll.map((l) => l.length) + ' characters, ' + names.length + ' names');
    CONFIG.SERVER.EVENTS = []; k = L.length; plugin.sendOn(); yield 0.3; if (!L.slice(k).includes('-1 events 0')) throw new Error('no names: ' + L.slice(k).filter((l) => /events/.test(l)));
    CONFIG.SERVER.EVENTS = real; plugin.names = null; plugin.sendOn(); yield 0.3;
    hit('events: the list after every "on", split over lines, "0" for none');
  });
  piece('events kill and assist', 6, function* () {
    yield after('events handshake'); yield* holdPiece('events');
    const a = yield* man(2), b = yield* man(2), h = yield* man(3), v = yield* man(3, true); noFlags();
    let n = n0(); closeIn(h, a); shoot(h, a); yield 0.3; same(a, n, 'kill', 'a human killed'); same(h, n, '', 'the victim');
    n = n0(); closeIn(v, a); shoot(v, a); yield 0.3; same(a, n, 'killbot', 'a bot killed');
    yield* back(h); yield* back(v); noFlags();
    // an assist, and his points at their ceiling: reported all the same
    for (const c of [a, b]) plugin.setPoints(c.slot, plugin.cap); n = n0(); closeIn(h, a); shoot(h, b, 60); h.pawn.hp = Math.min(h.pawn.hp, 60); h.god = false; h.pawn.TakeDamage({ damage: 500, damageTypes: DT.BULLET, attacker: a.pawn }); yield 0.3;
    same(a, n, 'kill', 'the kill after an assist'); same(b, n, 'assist', 'the assist');
    hit('events: kill, killbot, assist, also with the points at their ceiling');
    // none: a bot's kill, a man's own death, a team kill
    yield* back(h); yield* back(v); n = n0(); closeIn(a, v); shoot(a, v); yield 0.3;
    if (plugin.events.slice(n).some((e) => [a.slot, v.slot].includes(e.slot))) throw new Error('a bot\'s kill was reported');
    yield* back(a); n = n0(); b.god = false; b.pawn.TakeDamage({ damage: 500, damageTypes: DT.FALL }); b.god = true; yield 0.3; same(b, n, '', 'a fall');
    yield* back(b); n = n0(); closeIn(b, a); shoot(b, a); yield 0.3; same(a, n, '', 'a team kill');
    // a long shot from inside the own base earns nothing, the assister of that kill is still paid
    yield* back(b); yield* back(h); noFlags(); const cb = D.fn.ssBase(2), home = { x: cb.x, y: cb.y, z: ground(cb.x, cb.y) }, bk = D.stats.baseKills || 0;
    putAt(a, home); putAt(b, { x: home.x + 3100, y: home.y, z: ground(home.x + 3100, home.y) }); putAt(h, { x: home.x + 3000, y: home.y, z: ground(home.x + 3000, home.y) });
    n = n0(); shoot(h, b, 60); h.god = false; h.pawn.hp = 10; h.pawn.TakeDamage({ damage: 500, damageTypes: DT.BULLET, attacker: a.pawn, weapon: new Weapon(RIFLEW[2], a.pawn) }); yield 0.3;
    if ((D.stats.baseKills || 0) !== bk + 1) throw new Error('not taken for a kill from base (' + (D.stats.baseKills || 0) + ')');
    same(a, n, '', 'a long shot from the own base'); same(b, n, 'assist', 'the assister of it');
    hit('events: none for a bot, a fall, a team kill, a long shot from the own base');
  });
  piece('events by weapon and class', 7, function* () {
    yield after('events kill and assist'); yield* holdPiece('events'); const a = yield* man(2), h = yield* man(3), b = yield* man(3, true), A = P(a); yield* man(2); noFlags();      // (the last one only stands there: the next piece needs him, not under a parachute)
    a.god = true; closeIn(h, a); putAt(b, { x: h.pawn.pos.x, y: h.pawn.pos.y + 300, z: ground(h.pawn.pos.x, h.pawn.pos.y + 300) }); yield 0.2;
    // all in one tick: the dead man is given his health back at once
    const n = n0(), want = [], W = (w) => new Weapon(w, a.pawn), gun = (v, w, more) => v.pawn.TakeDamage({ damage: 500, damageTypes: DT.BULLET, attacker: a.pawn, weapon: w ? W(w) : undefined, ...more });
    const one = (what, f, v = h) => { v.god = false; P(v).protectUntil = 0; v.pawn.hp = 100; P(v).lastHit = null; f(v); if (v.pawn.hp > 0) throw new Error('not killed: ' + what); want.push((v.bot ? 'killbot ' : 'kill ') + what); };
    const script = (src, cls) => (v) => { const p = v.pawn.pos; D.fn.blast({ pos: { x: p.x, y: p.y, z: p.z + 40 }, radius: 60, damage: 500, team: 2, slot: a.slot, fo: -1, src, as: cls && { cls }, quiet: true }); };
    one('small rifleman', (v) => gun(v, 'weapon_ak47')); one('small rifleman', (v) => gun(v, 'weapon_m249'), b); one('sniper rifleman', (v) => gun(v, 'weapon_awp')); one('knife rifleman', (v) => gun(v, 'weapon_knife'));
    one('grenade rifleman', (v) => gun(v, 'weapon_hegrenade')); one('grenade rifleman', (v) => gun(v, '', { inflictor: new Ent('', 'inferno', a.pawn.pos) })); one('grenade rifleman', (v) => gun(v, 'weapon_ak47', { inflictor: new Ent('', 'hegrenade_projectile', a.pawn.pos) }));
    one('other rifleman', (v) => gun(v, ''));
    one('launcher rifleman', script('at')); one('airgun rifleman', script('heligun')); one('airrocket pilot', script('helirocket')); one('airrocket pilot', script('helibarrage'), b); one('airmissile pilot', script('helimissile'));
    one('small rifleman', script('mg')); one('newgun rifleman', script('newgun'));      // (crew of a helicopter his bullets brought down; a source this table does not know)
    // a shell remembers what its gunner was; what he is now does not count
    A.cls = 'sniper'; one('artillery rifleman', script('arty', 'rifleman')); one('artillery sniper', script('arty')); A.cls = 'rifleman';
    // a helicopter's hit a moment ago: only when the game names no weapon
    const late = (w) => (v) => { P(v).lastHit = { src: 'heligun', at: time }; gun(v, w); }; one('small rifleman', late('weapon_ak47')); one('airgun rifleman', late(''));
    for (const aa of [false, true]) { const m = D.mounts.findIndex((x) => !!x.K.aa === aa); if (m < 0) throw new Error('no mount, aa ' + aa); const was = A.mount; A.mount = m; try { one((aa ? 'aagun' : 'mounted') + ' rifleman', script('mount')); } finally { A.mount = was; } }
    yield 0.6; const g = plugin.events.slice(n).filter((e) => e.slot === a.slot).map((e) => [e.name, e.how, e.cls].join(' ')); if (g.join() !== want.join()) throw new Error('said "' + g.filter((x, i) => x !== want[i]).slice(0, 4).join(', ') + '", expected "' + want.filter((x, i) => x !== g[i]).slice(0, 4).join(', ') + '" (' + g.length + ' of ' + want.length + ')');
    // a fire mission: its shells carry the class of the man who called it, when he called it
    D.shells.length = 0; A.msnTok = 1; A.cls = 'rifleman'; if (!D.fn.callMission(A, { x: 0, y: 0, z: ground(0, 0) })) throw new Error('no fire mission'); A.cls = 'sniper'; yield until(() => D.shells.some((s) => s.firer === a.slot), 'its first shell', 30);
    if (D.shells.some((s) => s.firer === a.slot && s.as.cls !== 'rifleman')) throw new Error('the mission\'s shells are a ' + D.shells.find((s) => s.firer === a.slot).as.cls + '\'s'); A.cls = 'rifleman'; D.shells.length = 0; D.streakOrders.length = 0;
    // another man's gun that answers his fire mission: that gunner's own class
    { const ms = D.missions[2].find((x) => x.owner === a.slot && x.streak), g = D.guns[2][0], o = everyone().find((c) => c.team === 2 && c !== a && P(c) && P(c).cls !== 'rifleman'), was = D.statClass(P(o)), keep = [g.mission, g.target]; g.mission = ms.id; g.target = { x: 0, y: 0, z: 0, range: d2(g.pos, { x: 0, y: 0 }) }; D.fn.fireRound(g, 'he', o.slot); [g.mission, g.target] = keep;
      const sh = D.shells.find((s) => s.firer === o.slot); if (!sh || sh.as.cls !== was || was === 'rifleman') throw new Error('a crew\'s shell for his mission: ' + (sh && sh.as.cls)); D.shells.length = 0; }
    // a helicopter: what hit it and as what, not what he is when it is down. Its crew: one enemy bot
    for (const [src, cls, say] of [['mount', 'support', 'aagun support'], ['arty', 'sniper', 'artillery sniper']]) {
      yield until(() => D.helis[3].some((x) => x.ent && !x.locked && x.state === 'parked' && !x.engineOut && x.seats.every((q) => q.slot < 0)), 'an empty CT airframe', 120);
      const H = D.helis[3].find((x) => x.ent && !x.locked && x.state === 'parked' && !x.engineOut && x.seats.every((q) => q.slot < 0)), was = A.mount, k = n0(); H.guardUntil = 0; yield* back(b); b.god = false;
      if (src === 'mount') { A.mount = D.mounts.findIndex((x) => x.K.aa); A.cls = cls; } D.fn.damageHeli(H, 1, a.slot, src, src === 'arty' ? { cls } : undefined); A.mount = was; A.cls = 'rifleman';
      if (!D.fn.enterHeli(P(b), b.pawn, H, 1) && !D.fn.enterHeli(P(b), b.pawn, H, 0)) throw new Error('the bot got no seat'); H.lastHitAt = time; H.hp = 0; D.fn.damageHeli(H, 9999, -1); yield 0.4;
      const w = plugin.events.slice(k).filter((e) => e.slot === a.slot && /^kill/.test(e.name)).map((e) => e.how + ' ' + e.cls).join(); if (w !== say) throw new Error('a helicopter\'s crew: "' + w + '", expected "' + say + '"'); b.god = true;
    }
    hit('events: every kill names its weapon and the class he had; a shell the class it was fired as');
  });
  piece('events flags', 20, function* () {
    yield after('events by weapon and class'); yield* holdPiece('events');
    const f = D.flags[0], a = yield* man(2), b = yield* man(2), t = yield* man(2, true), h = yield* man(3);
    const clear = () => { for (const c of everyone()) if (![a, b, t, h].includes(c) && c.pawn.hp > 0 && d2(c.pawn.pos, f.pos) < f.r + 200) putAt(c, baseSpot(c.team, 3)); };
    f.owner = 3; f.prog = 0.9; f.capTeam = 2; let n = n0();
    // (majority rule: the enemy h stands in the circle all the time and gets nothing)
    yield until(() => { clear(); [a, b, t, h].forEach((c, k) => putAt(c, { x: f.pos.x + 40 + 30 * k, y: f.pos.y + 20, z: f.pos.z })); return f.owner === 2; }, 'the flag taken', 30); yield 0.3;
    same(a, n, 'capture', 'a capture'); same(b, n, 'capture', 'a capture'); same(t, n, '', 'a bot at the flag'); same(h, n, '', 'the loser\'s man in the circle');
    // a kill beside it is a defence too; with the flag lost it is a kill alone
    n = n0(); f.owner = 2; putAt(h, { x: f.pos.x + 60, y: f.pos.y - 40, z: f.pos.z }); shoot(h, a); yield 0.3; same(a, n, 'kill defend', 'a kill at an own flag');
    yield* back(h); for (const g of D.flags) g.owner = 3; n = n0(); putAt(h, { x: f.pos.x + 60, y: f.pos.y - 40, z: f.pos.z }); shoot(h, a); yield 0.3; same(a, n, 'kill', 'a kill at an enemy flag');
    noFlags(); hit('events: capture for each human on the flag, defend on top of the kill');
  });
  piece('events machines', 40, function* () {
    yield after('events flags'); yield* holdPiece('events');
    const a = yield* man(2), r = yield* man(3), v = yield* man(3, true), s = yield* man(2);
    const parked = () => D.helis[3].find((x) => x.ent && !x.locked && x.state === 'parked' && !x.engineOut && x.seats.every((q) => q.slot < 0));
    yield until(parked, 'an empty CT airframe', 120);
    let h = parked(), l0 = D.stats.heliLostTeam[3], n = n0(); h.guardUntil = 0; D.fn.damageHeli(h, 9999, a.slot, 'rifle');
    yield until(() => D.stats.heliLostTeam[3] > l0, 'the airframe lost', 20); yield 0.3; same(a, n, 'aircraft', 'a helicopter shot down');
    yield until(parked, 'another empty CT airframe', 120); h = parked(); l0 = D.stats.heliLostTeam[3]; n = n0(); h.lastHitBy = -1; D.fn.damageHeli(h, 9999, -1, 'crash');
    yield until(() => D.stats.heliLostTeam[3] > l0, 'the airframe lost', 20); yield 0.3; if (plugin.events.slice(n).some((e) => e.name === 'aircraft')) throw new Error('an aircraft lost to nobody was reported');
    // a gun: once, not again while it is out, not one of the own side
    const g = D.guns[3][0], own = D.guns[2][0]; g.disabledUntil = 0; g.graceUntil = 0; own.disabledUntil = 0; own.graceUntil = 0; n = n0();
    D.fn.disableGun(g, a.slot, 'arty'); D.fn.disableGun(g, a.slot, 'arty'); D.fn.disableGun(own, a.slot, 'arty'); own.disabledUntil = 0; yield 0.3; same(a, n, 'gun', 'a gun knocked out');
    // its repair, by a man of its side
    n = n0(); putAt(r, { x: g.pos.x + 40, y: g.pos.y + 20, z: g.pos.z }); r.hold = IN.USE;
    // (a stand-in human whose job is the guns would repair it first: he stands still meanwhile)
    for (const c of humans(3)) if (!c.stunt && jobOf(c) === 'crew') grab(c);
    yield until(() => time >= g.disabledUntil, 'the repair', CONFIG.ARTY.REPAIR_HOLD + 3); yield 1; r.hold = 0; same(r, n, 'repair', 'a gun repaired');
    // the spotter: a kill by someone else beside his mark, just shelled. A fire mission he called with his own streak pays only the kills
    const at0 = { x: -1500, y: 600, z: ground(-1500, 600) }; noFlags(); P(s).msnTok = 1; P(s).msnStreak = 0;
    for (const q of D.guns[2]) q.disabledUntil = 0; if (!D.fn.callMission(P(s), at0)) throw new Error('no mission');
    const m = D.missions[2].find((x) => x.owner === s.slot); D.streakOrders.length = 0;
    for (const [streak, want] of [[true, ''], [false, 'spotter']]) { m.until = time + 60; m.streak = streak; m.splashAt = time; n = n0(); putAt(v, at0); putAt(a, { x: at0.x + 300, y: at0.y, z: ground(at0.x + 300, at0.y) }); shoot(v, a); yield 0.3; same(s, n, want, 'the spotter (streak ' + streak + ')'); same(a, n, 'killbot', 'the kill at his mark'); m.streak = false; yield* back(v); }
    hit('events: aircraft, gun, repair, spotter, each once; none for a crash, an own gun, a gun already out');
  });
  piece('events resupply and field', 70, function* () {
    yield after('events machines'); yield* holdPiece('events');
    const s = yield* man(3), m = yield* man(3), W = (c) => c.pawn.FindWeapon(CONFIG.KITS[P(c).kit].weapon[c.team]), spot = baseSpot(3, 6);
    say(s, '!class support'); yield 0.3; if (P(s).cls !== 'support') throw new Error('not SUPPORT: ' + P(s).cls);
    putAt(s, spot); putAt(m, { x: spot.x + 600, y: spot.y + 300 }); yield 0.2; D.fn.crateKey(P(s), s.pawn); yield until(() => D.crates.some((c) => c.slot === s.slot), 'his crate', 5);
    const c = D.crates.find((x) => x.slot === s.slot); let n = n0();
    if (!W(m)) throw new Error('no primary'); W(m).reserve = 0; putAt(m, { x: c.pos.x + 40, y: c.pos.y }); yield 1; same(s, n, 'resupply', 'a teammate given ammo');
    W(m).reserve = 0; c.seen.clear(); yield 1; if (W(m).reserve === 0) throw new Error('not refilled again'); same(s, n, 'resupply', 'the same man again at once (a refill that is not rewarded)');
    // the field minute (off in the build: switched on here)
    const F = CONFIG.SPAWNSAFE.FIELD, keep = [F.ON, F.EVERY]; F.ON = true; F.EVERY = 2; const fl = D.flags[1]; yield 0.1; noFlags(); n = n0();
    const t0 = time; while (time - t0 < 5) { putAt(m, { x: fl.pos.x + fl.r + 300, y: fl.pos.y, z: ground(fl.pos.x + fl.r + 300, fl.pos.y) }); fl.owner = 2; yield 0.2; }
    F.ON = keep[0]; F.EVERY = keep[1]; const g = got(m, n).split(' ').filter((x) => x === 'field').length; if (g < 1 || g > 3) throw new Error('field: ' + g + ' in 5 s of 2 s each');
    hit('events: resupply only for a refill that is rewarded; field');
  });
  piece('events by feature', 95, function* () {
    yield after('events resupply and field'); yield* holdPiece('events');
    const a = yield* man(2), h = yield* man(3); const L = plugin.said;
    const kill = function* (less) { yield* back(h); noFlags(); const k = L.length, n = n0(); closeIn(h, a); if (less) without(less, () => shoot(h, a)); else shoot(h, a); yield 0.4; const mine = L.slice(k).filter((l) => l.startsWith(a.slot + ' ')); return { ev: mine.filter((l) => / ev /.test(l)).length, earn: mine.filter((l) => / earn kill/.test(l)).length, got: got(a, n) }; };
    const want = (r, ev, earn, what) => { if (r.ev !== ev || r.earn !== earn) throw new Error(what + ': ' + JSON.stringify(r)); };
    plugin.features = 'economy-skins-shop'; plugin.names = null; plugin.sendOn(); yield 0.6; let k = L.length; plugin.sendOn(); yield 0.3;
    if (L.slice(k).some((l) => / events | ev /.test(l)) || D.srv.cred) throw new Error('event lines without the feature');
    want(yield* kill(), 0, 1, 'no "credits" in the feature list');
    plugin.features = 'skins-shop-credits'; plugin.sendOn(); yield 0.6; want(yield* kill(), 1, 0, 'credits without the economy');
    plugin.features = 'economy-skins-shop-credits'; plugin.sendOn(); yield 0.6; want(yield* kill(), 1, 1, 'both');
    // a name taken out of the build's own list is not reported; a count is kept to 1..20 and only written when it is more than one
    want(yield* kill('kill'), 0, 1, 'a name not in the list'); yield 0.6;
    k = L.length; plugin.flips.push(time); D.fn.srvEvent(P(a), 'kill', 3); D.fn.srvEvent(P(a), 'kill', 500); D.fn.srvEvent(P(a), 'kill', 0); D.fn.srvEvent(P(a), 'nosuch'); D.fn.srvEvent(P(a), 'roundwon'); yield 0.6;
    if (L.slice(k).filter((l) => l.startsWith(a.slot + ' ev ')).map((l) => l.split(' ').slice(2).join(' ')).join() !== 'kill 3,kill 20,kill') throw new Error('counts: ' + L.slice(k).filter((l) => / ev /.test(l)));
    plugin.reload(); yield 0.6; if (!plugin.names || !D.srv.cred) throw new Error('a reloaded plugin does not know the names'); want(yield* kill(), 1, 1, 'after a plugin reload');
    plugin.mute = true; yield until(() => !D.srv.on, 'the plugin missed', CONFIG.SERVER.PING_EVERY + CONFIG.SERVER.ANSWER_WAIT + 2); yield 0.6; if (D.srv.cred) throw new Error('credits kept without the plugin');
    want(yield* kill(), 0, 0, 'the plugin lost'); plugin.mute = false; yield until(() => D.srv.cred && plugin.names, 'the plugin found again', CONFIG.SERVER.HELLO_EVERY + 5); yield 0.6; want(yield* kill(), 1, 1, 'the plugin back');
    hit('events: only while the plugin names "credits"; with or without its economy; after a reload, a loss and its return');
  });
  piece('events round won', 150, function* () {
    yield after('events by feature'); yield* holdPiece('events'); roundHolders.delete(curPiece);
    const a = yield* man(3), idle = yield* man(3), t = yield* man(2), sw = yield* man(2), late = yield* man(3); const r0 = D.stats.rounds;
    // he goes over to the winners and has not deployed for them; another is AFK; a dead man still wins with his side
    sw.god = false; sw.pawn.hp = 0; die(sw.pawn, undefined); sw.team = 3; for (const x of [2, 3]) D.game.tickets[x] = Math.max(D.game.tickets[x], 10);
    yield until(() => P(sw) && P(sw).team === 3 && !P(sw).deployed, 'him on the other side', 20);
    P(a).afk = false; P(a).afkAt = time;      // (he stood still for the test)
    a.god = false; P(a).protectUntil = 0; a.pawn.hp = 0; die(a.pawn, undefined); P(idle).afk = true; P(idle).afkAt = -999;
    for (const [c, ago] of [[late, 100], [a, 130], [idle, 130], [t, 130]]) P(c).foughtAt = c.evSideAt = time - ago;      // he came over to the winners 100 s ago, the others have been there longer
    let n = n0(); D.game.tickets[2] = 0; D.game.tickets[3] = Math.max(5, D.game.tickets[3]); yield until(() => D.game.over, 'the round end', 3); yield 0.4;
    if (D.game.winner !== 3) throw new Error('winner ' + D.game.winner);
    same(a, n, 'roundwon', 'a winner (dead)'); same(idle, n, '', 'an AFK winner'); same(sw, n, '', 'a man who changed sides'); same(late, n, '', 'a man who came over in the last two minutes'); same(t, n, '', 'a loser');
    if (plugin.events.slice(n).filter((e) => e.name === 'roundwon').some((e) => ctls[e.slot].team !== 3)) throw new Error('roundwon for a loser');
    n = n0(); yield 0.6; { const v = pickOf(2, true) || t; shoot(v, idle); D.fn.disableGun(D.guns[2][0], idle.slot, 'arty'); } yield 0.5; if (plugin.events.length !== n) throw new Error('an event after the round: ' + JSON.stringify(plugin.events.slice(n)));
    // a draw: nobody
    yield until(() => D.stats.rounds > r0 && D.game.phase === 'battle' && !D.game.over && everyone().some((c) => !c.bot && P(c) && P(c).deployed), 'the next round', 90); yield 3;
    n = n0(); noFlags(); D.game.tickets[2] = 0; D.game.tickets[3] = 0; yield until(() => D.game.over, 'the drawn round end', 3); yield 0.5;
    if (D.game.winner) throw new Error('no draw: ' + D.game.winner); if (plugin.events.slice(n).some((e) => e.name === 'roundwon')) throw new Error('roundwon after a draw');
    hit('events: roundwon for each winner who fought for the side for WIN_SECS and is not AFK; nothing else after the end; none for a draw');
  });
}
// ------------------------------------------------------------------ playtest 10 (24 Dec 2026): HOLD E, the MEDIC's health box, the SNIPER's recon run (34_ability, 28_crate,
// 36_recon). Run as `24 300 scenario=abilities humans=10`; with plugin=1 the deeds; recon=0: a map without the marks, the aircraft and the box's model (the
// script makes its marks); recon=0 nospawn=1: no mark can be had at all (numbers in the event lines)
if (SCEN === 'abilities') {
  const grab = (c) => { c.stunt = curPiece.name; c.q = []; c.hold = 0; c.god = true; curPiece.actors.push(c); return c; };
  const after = (name) => until(() => pieces.every((x) => x.name !== name || x.done), 'set piece "' + name + '" to finish', 400);
  const ready = (team) => everyone().find((c) => !c.bot && c.team === team && !c.stunt && c.pawn.hp > 0 && P(c) && P(c).deployed && P(c).role === 'infantry' && P(c).cls !== 'pilot' && !P(c).heli && P(c).mount < 0 && !P(c).board);
  function* man(team, cls) {
    yield until(() => ready(team), 'a deployed human of team ' + team, 90);
    const c = grab(ready(team)); as(c, cls); putAt(c, FAR[team]); yield 0.2; return c;
  }
  const FAR = { 2: { x: -1500, y: 700 }, 3: { x: 1700, y: -700 } };      // open ground, nothing to use within reach
  const as = (c, cls) => { const q = P(c); q.cls = cls; q.clsPick = true; q.kit = CONFIG.GAME.CLASSES[cls].kit; q.kitNext = ''; q.toastUntil = 0; };
  const toastOf = (c) => (P(c).toastUntil > time ? textOf(c.slot, 'mv_toast_text') : '');
  const NM = CONFIG.ABILITY.NAME, H = CONFIG.ABILITY.HOLD, box = (c) => D.crates.find((x) => x.slot === c.slot);
  // holds E for secs and says what the bar showed on the way
  function* hold(c, secs) { const seen = new Set(); c.q = []; c.hold = 0; yield 0.05; c.hold = IN.USE; const t = time; while (time - t < secs) { if (shows(c.slot, 'mv_hold')) seen.add(textOf(c.slot, 'mv_hold_text')); yield 1 / 64; } c.hold = 0; yield 0.1; return [...seen].join('|'); }
  piece('abilities: one key', 12, function* () {
    yield* holdPiece('abilities: one key'); CONFIG.RECON.BOTS = false; D.HEALTHBOX.BOTS = false;      // (no bot's box or aircraft talks into the messages looked for)
    const a = yield* man(3, 'support'), pr = P(a);
    // F does nothing on foot, in the open and at a rack
    a.pawn.eye = { pitch: 0, yaw: 0, roll: 0 };
    for (const at of [FAR[3], world.get('mv_kit_ct').pos]) { putAt(a, at); yield 0.2; a.hold = IN.LOOK_AT_WEAPON; yield 0.3; a.hold = 0; a.pawn.quick = IN.LOOK_AT_WEAPON; yield 0.1; if (D.crates.length || pr.armory || pr.cls !== 'support' || pr.kit !== 'mg') throw new Error('F did something on foot (' + D.crates.length + ' crates, armory ' + pr.armory + ', ' + pr.cls + ')'); }
    // a short E: nothing, no bar worth reading; a hold: the bar with the ability's name, then the crate; held on: not a second time
    putAt(a, FAR[3]); yield 0.2; let b = yield* hold(a, H * 0.6); if (box(a) || !b.includes(NM.crate)) throw new Error('a short E: crate ' + !!box(a) + ', bar "' + b + '"');
    b = yield* hold(a, 0.1); if (b || box(a)) throw new Error('a tap showed the bar "' + b + '"');
    pr.toastUntil = 0; b = yield* hold(a, H + 1.5); if (!box(a) || b !== NM.crate || (D.stats.abilities || {}).crate !== 1) throw new Error('HOLD E: crate ' + !!box(a) + ', bar "' + b + '", times ' + JSON.stringify(D.stats.abilities));
    if (shows(a.slot, 'mv_hold')) throw new Error('the bar stayed');
    if (box(a).kind !== 'ammo' || (opt.nospawn !== '1' && box(a).ent.model !== CONFIG.CRATE.MODEL[3])) throw new Error('a SUPPORT\'s box: ' + box(a).kind);
    // a press with something to use in front of him is no ability, however long: a gun's sight, a mounted gun, a door
    const n0 = JSON.stringify(D.stats.abilities), t0 = D.stats.abilityNo || 0, g = D.guns[3].find((x) => x.seat && x.aimer < 0 && !x.crew.length) || D.guns[3][0]; g.disabledUntil = 0; g.aimer = -1;
    putAt(a, g.seat.pos); yield 0.1; yield* hold(a, H + 0.4); if (!pr.board) throw new Error('E at the sight did not seat him');
    a.hold = IN.USE; yield H + 0.6; if (pr.board || JSON.stringify(D.stats.abilities) !== n0) throw new Error('the press that left the sight went on as an ability'); a.hold = 0; yield 0.1;
    putAt(a, FAR[3]); yield 0.2; const TL = Instance.TraceLine; Instance.TraceLine = (o) => (Math.abs(d2(o.start, o.end) - CONFIG.ABILITY.REACH) < 1 ? { didHit: true, fraction: 0.5, end: o.end, normal: { x: 0, y: 0, z: 1 }, hitEntity: { GetClassName: () => 'prop_door_rotating' } } : TL(o));
    try { yield* hold(a, H + 0.4); } finally { Instance.TraceLine = TL; } if (JSON.stringify(D.stats.abilities) !== n0 || (D.stats.abilityNo || 0) !== t0) throw new Error('a hold at a door was an ability');
    // the cooldown answers
    pr.toastUntil = 0; yield* hold(a, H + 0.2); if (!/^AMMO CRATE IN \d+ S$/.test(toastOf(a))) throw new Error('the cooldown: "' + toastOf(a) + '"');
    // at a rack: a tap is the next kit, a hold keeps the kit (the armory where there is one, else the ability)
    putAt(a, world.get('mv_kit_ct').pos); yield 0.2; const k0 = pr.kit; yield* hold(a, H + 0.2); if (pr.kit !== k0 || pr.cls !== 'support') throw new Error('a hold at the rack changed his kit to ' + pr.kit);
    if (!!pr.armory !== !!D.fn.armoryOpen()) throw new Error('a hold at the rack: armory ' + pr.armory); putAt(a, FAR[3]); yield 0.2; putAt(a, world.get('mv_kit_ct').pos); yield 0.2;
    press(a, IN.USE); yield 0.3; if (pr.kit === k0) throw new Error('E at the rack gave no other kit');
    say(a, '!controls'); yield 0.2; as(a, 'support'); say(a, '!controls'); yield 0.2; if (textOf(a.slot, 'mv_help_l3') !== 'HOLD E  AMMO CRATE') throw new Error('!controls: "' + textOf(a.slot, 'mv_help_l3') + '"');
    if (D.crates.length) box(a).until = 0;
    hit('abilities: F does nothing on foot; a short E nothing; HOLD E with the bar once; never from a press that used something; a rack tap = kit, hold = armory / ability');
  });
  piece('abilities: the fire mission is INFANTRY\'s', 14, function* () {
    yield after('abilities: one key'); yield* holdPiece('abilities: mission');
    const a = yield* man(2, 'sniper'), pr = P(a), S = CONFIG.ARTY.STREAK, vic = () => everyone().find((c) => c.team === 3 && !c.stunt && !c.god && c.pawn.hp > 0 && P(c) && P(c).deployed && !P(c).heli);
    pr.msnStreak = 0; pr.msnTok = 0;
    for (const cls of ['sniper', 'support', 'medic', 'rifleman']) {
      as(a, cls); const s0 = pr.msnStreak; yield until(vic, 'a CT soldier', 40); const v = vic(); P(v).protectUntil = 0; P(v).lastHit = null; v.pawn.TakeDamage({ damage: 500, damageTypes: DT.BULLET, attacker: a.pawn }); yield 0.05;
      if (pr.msnStreak - s0 !== (cls === 'rifleman' ? 1 : 0)) throw new Error('a kill as ' + cls + ' moved the streak by ' + (pr.msnStreak - s0));
    }
    for (const g of D.guns[2]) { g.disabledUntil = 0; g.graceUntil = time + 60; }
    const aim = { x: 0, y: 400, z: 40 }; pr.msnTok = S.MAX; lookAt(a, aim);
    for (const cls of ['support', 'medic', 'sniper']) { as(a, cls); if (D.fn.callMission(pr, aim) || pr.msnTok !== S.MAX) throw new Error(cls + ' called a fire mission'); }
    as(a, 'rifleman'); putAt(a, FAR[2]); lookAt(a, aim); const n0 = D.stats.streakMissions || 0; const b = yield* hold(a, H + 0.1); if ((D.stats.streakMissions || 0) !== n0 + 1 || pr.msnTok || b !== NM.mission) throw new Error('INFANTRY\'s mission: ' + ((D.stats.streakMissions || 0) - n0) + ', bar "' + b + '", "' + toastOf(a) + '"');
    yield 0.2; pr.toastUntil = 0; const b2 = yield* hold(a, H + 0.1); if (b2 || !/^FIRE MISSION: \d\/5 KILLS$/.test(toastOf(a))) throw new Error('without a token: bar "' + b2 + '", "' + toastOf(a) + '"');
    hit('abilities: only INFANTRY earns and calls the fire mission; without a token the hold says how far he is');
  });
  piece('abilities: the MEDIC', 16, function* () {
    yield after('abilities: the fire mission is INFANTRY\'s'); yield* holdPiece('abilities: medic');
    for (const team of [3, 2]) {
      const a = yield* man(team, 'rifleman'), b = yield* man(team, 'rifleman'), pr = P(a), say0 = plugin ? plugin.said.length : 0;
      say(a, '!medic'); yield 0.2; if (pr.cls !== 'medic') throw new Error('!medic: ' + pr.cls + ' "' + toastOf(a) + '"');
      D.fn.applyClass(pr); pr.kit = 'smg'; putAt(a, world.get(team === 3 ? 'mv_kit_ct' : 'mv_kit_t').pos); yield 0.2; say(a, '!rifle'); yield 0.2; say(a, '!smg'); yield 0.2;
      if (pr.cls !== 'medic' || !a.pawn.FindWeapon(CONFIG.KITS.smg.weapon[team]) || !/^MEDIC/.test(D.classTag(pr, team))) throw new Error('the MEDIC\'s gun: ' + pr.cls + ' ' + pr.kit + ' "' + D.classTag(pr, team) + '"');
      if (D.fn.skinList(team, 'MEDIC').length < 1 || pr.skinKey && pr.skinKey !== team + ':MEDIC') throw new Error('his uniform: ' + pr.skinKey);
      a.pawn.hp = b.pawn.hp = 100; for (const x of D.crates.slice()) x.until = 0; yield 0.6; D.crateLocal.delete(a.slot); if (plugin) plugin.crateAt.delete(a.slot);      // (his crate of an earlier piece)
      putAt(a, FAR[team]); putAt(b, { x: FAR[team].x + 500, y: FAR[team].y }); a.pawn.eye = { pitch: 0, yaw: 90, roll: 0 }; yield 0.2;
      const bar = yield* hold(a, H + 0.1), c = box(a), NO = opt.recon === '0', model = NO ? CONFIG.HEALTHBOX.FALLBACK : CONFIG.HEALTHBOX.MODEL;
      if (!c || c.kind !== 'health' || bar !== NM.health || toastOf(a) !== 'HEALTH BOX DOWN') throw new Error('no health box: bar "' + bar + '", "' + toastOf(a) + '"');
      if (opt.nospawn === '1' ? c.ent : !c.ent || c.ent.model !== model) throw new Error('the box\'s model: ' + (c.ent && c.ent.model));
      const go = function* (hp) { b.pawn.hp = hp; putAt(b, { x: c.pos.x + 60, y: c.pos.y }); yield 0.7; const r = b.pawn.hp; putAt(b, { x: FAR[team].x + 500, y: FAR[team].y }); yield 0.6; return r; };
      if ((yield* go(95)) !== 95) throw new Error('a man short of 5 was healed');
      let hp = yield* go(30); if (hp !== 30 + CONFIG.HEALTHBOX.HEAL) throw new Error('30 health at the box became ' + hp);
      hp = yield* go(30); if (hp !== 30) throw new Error('healed again at once: ' + hp);
      c.seen.clear(); hp = yield* go(80); if (hp !== 100) throw new Error('80 health became ' + hp);
      if (plugin) { const l = plugin.said.slice(say0).filter((x) => x.startsWith(a.slot + ' earn heal') || x.startsWith(a.slot + ' ev heal')); if (l.length !== 2 || P(a).healPaid !== 1) throw new Error('the deed (once per AGAIN s a man): ' + l.join(' | ') + ', paid ' + P(a).healPaid); }
      // one box a man, whatever he is now; the cooldown names the box
      pr.toastUntil = 0; yield* hold(a, H + 0.1); if (D.crates.filter((x) => x.slot === a.slot).length !== 1 || !/^HEALTH BOX IN \d+ S$/.test(toastOf(a))) throw new Error('a second box: "' + toastOf(a) + '"');
      as(a, 'support'); pr.toastUntil = 0; yield* hold(a, H + 0.1); if (box(a) !== c || !/^AMMO CRATE IN \d+ S$/.test(toastOf(a))) throw new Error('as SUPPORT meanwhile: "' + toastOf(a) + '"');
      c.until = 0; yield 0.6; release(curPiece);
    }
    hit('abilities: the MEDIC (both sides): SMG, uniform, the health box: +50 once a man, not to the well, one box a man, the cooldown');
  });
  // (25 Dec) playtest 11: the enemy destroys a box; the ammunition crate goes up, about 50 to the nearest, never to the shooter's side, never a row of them, never in its own base
  piece('abilities: the boxes shot', 16, function* () {
    yield after('abilities: the MEDIC'); yield* holdPiece('abilities: boxes');
    const X = CONFIG.CRATE.BOOM, A = 3, B = 2, own = yield* man(A, 'support'), near = yield* man(A, 'rifleman'), far = yield* man(A, 'rifleman'), foe = yield* man(B, 'rifleman'), foe2 = yield* man(B, 'rifleman'), all = [own, near, far, foe, foe2], P0 = FAR[A];
    for (const c of all) { P(c).heli = null; }
    const drop = function* (cls) { for (const x of D.crates.slice()) if (x.slot === own.slot) x.until = 0; yield 0.6; as(own, cls); D.crateLocal.delete(own.slot); if (plugin) plugin.crateAt.delete(own.slot); putAt(own, P0); own.pawn.eye = { pitch: 0, yaw: 90, roll: 0 }; yield 0.1; D.fn.crateKey(P(own), own.pawn); yield 0.3; const c = box(own); if (!c) throw new Error('no box down: "' + toastOf(own) + '"'); return c; };
    const bul = (by, c, cls) => hooks.bullet({ weapon: new Weapon(cls || RIFLEW[by.team], by.pawn), position: { ...c.pos }, hitEntity: c.ent }), life = () => { for (const c of all) { c.god = false; c.pawn.hp = 100; P(c).protectUntil = 0; P(c).boomAt = undefined; P(c).toastUntil = 0; } }, hp = () => all.map((c) => c.pawn.hp).join(' ');
    const place = (c) => { putAt(own, { x: P0.x + 1500, y: P0.y }); putAt(near, { x: c.pos.x + 40, y: c.pos.y }); putAt(far, { x: c.pos.x - 180, y: c.pos.y }); putAt(foe2, { x: c.pos.x, y: c.pos.y - 60 }); putAt(foe, { x: c.pos.x + 700, y: c.pos.y }); };
    const shot = function* (by, c, n) { for (let k = 0; k < n && D.crates.includes(c); k++) { bul(by, c); bul(by, c); yield 1 / 32; } };      // (each round reports twice: in and out)
    const blast = (o) => D.fn.blast(Object.assign({ radius: 200, damage: 400, fo: -1, heliRadius: 0, gunRadius: 0, src: 'arty' }, o));
    if (opt.nospawn !== '1') {
      let c = yield* drop('medic'); if (c.hp !== 100 || CONFIG.CRATE.HP !== 300) throw new Error('health of the boxes: ' + c.hp);
      place(c); life(); yield 0.1; yield* shot(own, c, 20); blast({ pos: c.pos, team: A, slot: own.slot }); if (c.hp !== 100) throw new Error('his own side harmed the box: ' + c.hp);
      { const TL = Instance.TraceLine, dir = { x: 1, y: 0, z: 0 }, from = { ...c.pos, z: c.pos.z + 10 }; Instance.TraceLine = (o) => ({ didHit: true, startedInSolid: false, fraction: 0.01, end: o.end, normal: { x: 0, y: 0, z: 1 }, hitEntity: c.ent });      // an emplaced or helicopter gun
        try { D.fn.hitscan(from, dir, 5000, own.pawn, A, 40, 1, [], 'mount'); if (c.hp !== 100) throw new Error('his own side\'s gun: ' + c.hp); D.fn.hitscan(from, dir, 5000, foe.pawn, B, 40, 1, [], 'mount'); if (c.hp !== 60) throw new Error('an enemy gun\'s round of 40: ' + c.hp); } finally { Instance.TraceLine = TL; } c.hp = 100; }
      yield* shot(foe, c, 3); if (!D.crates.includes(c) || Math.abs(c.hp - 10) > 0.01) throw new Error('three rounds of 30: ' + c.hp); life(); yield* shot(foe, c, 1); yield 0.1;
      if (D.crates.includes(c) || D.stats.crateBooms || hp() !== '100 100 100 100 100') throw new Error('the health box: still there ' + D.crates.includes(c) + ', health ' + hp());
      if (toastOf(own) !== 'YOUR HEALTH BOX IS DESTROYED' || toastOf(foe) !== 'HEALTH BOX DESTROYED') throw new Error('told: "' + toastOf(own) + '" / "' + toastOf(foe) + '"');
      c = yield* drop('support'); place(c); life(); yield 0.1; yield* shot(foe, c, 9); if (!D.crates.includes(c)) throw new Error('the ammunition crate broke at 270'); life(); yield* shot(foe, c, 1); yield 0.1;
      if (D.stats.crateBooms !== 1 || near.pawn.hp !== 100 - X.DAMAGE || far.pawn.hp <= 100 - X.DAMAGE || far.pawn.hp >= 100 || own.pawn.hp !== 100 || foe.pawn.hp !== 100 || foe2.pawn.hp !== 100) throw new Error('the explosion: ' + hp());
      // (25 Dec, evening) the Support's own rounds set his own crate off, a mate's don't; his side is not hurt, the enemy is
      c = yield* drop('support'); place(c); life(); yield 0.1; yield* shot(near, c, 20); if (c.hp !== 300) throw new Error('a mate harmed the crate: ' + c.hp); const b1 = D.stats.crateBooms; putAt(foe, { x: c.pos.x + 50, y: c.pos.y + 20 }); foe.pawn.hp = 100; yield 0.1; yield* shot(own, c, 10); yield 0.15;
      if (D.crates.includes(c) || D.stats.crateBooms !== b1 + 1 || foe.pawn.hp !== 100 - X.DAMAGE || near.pawn.hp !== 100 || toastOf(own) !== 'AMMO CRATE DESTROYED') throw new Error('his own crate as a trap: ' + c.hp + ', ' + hp() + ', "' + toastOf(own) + '"'); yield X.AGAIN + 0.1;
      // the man who shoots it from beside it is hurt too; the kill is his; two crates within AGAIN s hurt a man once
      c = yield* drop('support'); place(c); putAt(foe, { x: c.pos.x + 50, y: c.pos.y + 20 }); life(); near.pawn.hp = 40; const k0 = P(foe).kills; yield 0.1; near.pawn.hp = 40; foe.pawn.hp = 100; yield* shot(foe, c, 10); yield 0.05;
      if (P(foe).kills !== k0 + 1 || foe.pawn.hp !== 100 - X.DAMAGE) throw new Error('the shooter beside it: ' + (P(foe).kills - k0) + ' kills, health ' + foe.pawn.hp);
      if (!(D.stats.killsBy.crate > 0)) throw new Error('booked as ' + JSON.stringify(D.stats.killsBy)); yield 0.3;
      c = yield* drop('support'); place(c); life(); P(far).boomAt = time - 1; putAt(far, { x: c.pos.x - 60, y: c.pos.y }); yield 0.1; far.pawn.hp = 100; yield* shot(foe, c, 10); yield 0.05; if (far.pawn.hp !== 100) throw new Error('a second crate at once hurt him: ' + far.pawn.hp);
    }
    // grenades and shells (a box nobody sees has these alone)
    { const c = yield* drop('medic'); place(c); life(); yield 0.1; const nade = (by, at) => { const e = new Ent('', 'hegrenade_projectile', { ...at, z: c.pos.z + 200 }); e.GetThrower = () => by.pawn; hooks.nade({ weapon: new Weapon('weapon_hegrenade', by.pawn), projectile: e }); return e; };
      let g = nade(own, c.pos); yield 0.1; g.pos = { ...c.pos }; yield 0.1; g.valid = false; yield 0.1; if (c.hp !== 100) throw new Error('his own side\'s grenade: ' + c.hp);
      g = nade(foe, c.pos); yield 0.1; g.pos = { x: c.pos.x + 150, y: c.pos.y, z: c.pos.z }; yield 0.1; g.valid = false; yield 0.1; if (!(c.hp < 60 && c.hp > 20)) throw new Error('a grenade 150 u off: ' + c.hp);
      g = nade(foe, c.pos); yield 0.1; g.pos = { ...c.pos }; yield 0.1; g.valid = false; yield 0.1; if (D.crates.includes(c) || D.boxNades.length) throw new Error('a grenade on it: ' + c.hp); }
    { const c = yield* drop('support'); place(c); life(); yield 0.1; const n0 = D.stats.crateBooms || 0; own.pawn.hp = 100; blast({ pos: c.pos, team: B, slot: foe.slot }); if (D.crates.includes(c) || (D.stats.crateBooms || 0) !== n0 + 1) throw new Error('a shell of 400 on the crate: ' + c.hp); yield 0.2; }
    // in its own base it only breaks: no explosion among men who have just deployed
    { const c = yield* drop('support'), n0 = D.stats.crateBooms; c.pos = { ...baseSpot(A, 5) }; blast({ pos: c.pos, team: B, slot: foe.slot }); if (D.crates.includes(c) || D.stats.crateBooms !== n0) throw new Error('it went up in its own base'); }
    for (const c of all) c.god = true; yield 0.2; hit('abilities: the boxes: 100 and 300 health against the enemy\'s rounds, grenades and shells, none against its own side\'s; the crate goes up: 50 at most, once in AGAIN s, not in its base');
  });
  piece('abilities: the recon run', 18, function* () {
    yield after('abilities: the boxes shot'); yield* holdPiece('abilities: recon'); yield until(() => D.game.phase === 'battle' && !D.game.over, 'the battle', 90); D.game.tickets[2] = D.game.tickets[3] = 300;
    const R = CONFIG.RECON, NO = opt.recon === '0', NONE = NO && opt.nospawn === '1', on = (t) => [...world.values()].filter((e) => e.cls === 'radar_element' && e.valid && e.seen[t]);
    const a = yield* man(2, 'sniper'), mate = yield* man(2, 'rifleman'), e1 = yield* man(3, 'rifleman'), e2 = yield* man(3, 'rifleman'), pr = P(a), C = { x: 300, y: 300, z: 0 };
    for (const c of everyone()) if (c.team === 3 && c !== e1 && c !== e2 && !c.stunt) { grab(c); if (P(c) && P(c).deployed && !P(c).heli && P(c).mount < 0 && !P(c).board) putAt(c, { x: 4200, y: -3000 }); }      // the rest of CT far off
    putAt(a, { x: -1800, y: 700 }); putAt(e1, { x: 600, y: 900 }); putAt(e2, { x: C.x + R.RADIUS + 400, y: 300 }); D.reconFree[2] = 0; pr.reconAt = -999; yield 0.3;
    // (25 Dec) a killstreak: five kills as a SNIPER in one life, by his own hand; another class's kills and a shell's earn none, his death ends the streak, a run he holds stays
    { const S = R.STREAK, v = e2, kill = (by, src) => { v.god = false; v.pawn.hp = 100; P(v).protectUntil = 0; P(v).lastHit = src ? { src, at: time } : null; hooks.kill({ player: v.pawn, attacker: by.pawn, inflictor: by.pawn }); P(v).deployed = true; v.god = true; };
      pr.reconTok = 0; pr.reconStreak = 0; pr.toastUntil = 0; const b0 = yield* hold(a, H + 0.1); if (b0 || D.recons.length || toastOf(a) !== 'RECON RUN: 0/' + S.KILLS + ' KILLS') throw new Error('without a token: bar "' + b0 + '", "' + toastOf(a) + '"');
      as(a, 'rifleman'); kill(a); if (pr.reconStreak) throw new Error('INFANTRY\'s kill counts'); as(a, 'sniper'); kill(a, 'arty'); if (pr.reconStreak) throw new Error('a shell\'s kill counts');
      for (let k = 0; k < S.KILLS - 1; k++) kill(a); if (pr.reconStreak !== S.KILLS - 1 || pr.reconTok) throw new Error('after four: ' + pr.reconStreak + ', ' + pr.reconTok);
      hooks.kill({ player: a.pawn, attacker: v.pawn, inflictor: v.pawn }); pr.deployed = true; if (pr.reconStreak) throw new Error('his death left the streak');
      for (let k = 0; k < S.KILLS; k++) kill(a); if (pr.reconTok !== 1 || pr.reconStreak || !/^HOLD E  RECON RUN$/.test(toastOf(a))) throw new Error('after five: ' + pr.reconTok + ' / ' + pr.reconStreak + ', "' + toastOf(a) + '"');
      kill(a); if (pr.reconTok !== 1 || pr.reconStreak) throw new Error('a second one while he holds one'); hooks.kill({ player: a.pawn, attacker: v.pawn, inflictor: v.pawn }); pr.deployed = true; if (pr.reconTok !== 1) throw new Error('his death took the run he held'); as(a, 'sniper'); as(e2, 'rifleman'); yield 0.2; }
    putAt(a, { x: -1800, y: 700 }); putAt(e1, { x: 600, y: 900 }); putAt(e2, { x: C.x + R.RADIUS + 400, y: 300 }); yield 0.2;
    a.pawn.eye = { pitch: -40, yaw: 0, roll: 0 }; pr.toastUntil = 0; yield* hold(a, H + 0.1); if (D.recons.length || toastOf(a) !== 'AIM AT GROUND') throw new Error('a run into the sky: "' + toastOf(a) + '"');
    lookAt(a, { x: C.x, y: C.y, z: ground(C.x, C.y) }); const n0 = D.stats.recons || 0, bar = yield* hold(a, H + 0.1), run = D.recons[0];
    if (pr.reconTok) throw new Error('the run cost nothing');
    if (!run || (D.stats.recons || 0) !== n0 + 1 || bar !== NM.recon || toastOf(a) !== 'RECON RUN CALLED') throw new Error('no run: bar "' + bar + '", "' + toastOf(a) + '"');
    run.pos.x = C.x; run.pos.y = C.y;      // (the stand-in ground is not flat: the circle where the piece put its men)
    if (on(2).length || on(3).length) throw new Error('marks before the aircraft is there');
    if (!NO) { const pl = world.get('mv_recon_1'); yield until(() => pl.pos.z > 0, 'the aircraft in the sky', 5); const sn = world.get('mv_recon_snd_1'); yield 0.2; if (!(sn.inputs.StartSound > 0) || Math.hypot(sn.pos.x - pl.pos.x, sn.pos.y - pl.pos.y) > 200) throw new Error('its engine: ' + JSON.stringify(sn.inputs)); }
    // (another CT man may deploy at a flag in the circle meanwhile, or fly through it: he has his mark too)
    const isIn = (c) => !!run.now && run.now.has(c.slot), seenAll = () => [...run.now || []].join(), marksOk = () => NONE || (on(2).length === (run.now.size ? 1 : 0) && !on(3).length), markAt = (c) => NONE || on(2).some((m) => d2(m.pos, c.pawn.pos) < 5);      // (25 Dec) one mark goes round
    const sweep = function* (c, w) { yield until(() => markAt(c), w, R.EVERY * (run.now.size + 3)); };
    yield until(() => time >= run.from + 0.1, 'the run', 6); yield 0.1;
    if (!isIn(e1) || isIn(e2)) throw new Error('in the circle: ' + seenAll() + ', want ' + e1.slot);
    if (!marksOk()) throw new Error('marks T / CT: ' + on(2).length + ' / ' + on(3).length);
    if (!NONE) { yield* sweep(e1, 'the mark at the first man'); const m = on(2).sort((x, y) => d2(x.pos, e1.pawn.pos) - d2(y.pos, e1.pawn.pos))[0]; if (m.icon !== R.ICON || m.color !== R.COLOR || d2(m.pos, e1.pawn.pos) > 5) throw new Error('the mark: icon ' + m.icon + ', colour ' + m.color + ', ' + d2(m.pos, e1.pawn.pos) + ' u off'); if (!!m.spawned !== NO) throw new Error('the mark is ' + (m.spawned ? 'spawned' : 'the map\'s')); }
    else if (!D.stats.reconNoMark) throw new Error('no word of the missing marks');
    if (!/\d ENEM(Y|IES) /.test(toastOf(a)) || toastOf(e1) !== 'ENEMY RECON PLANE') throw new Error('told: "' + toastOf(a) + '" / "' + toastOf(e1) + '"');
    // he walks: the mark follows; the other comes in: two; he goes out: one
    putAt(e1, { x: 100, y: 500 }); putAt(e2, { x: 900, y: 100 }); yield R.EVERY + 0.1; if (!isIn(e1) || !isIn(e2) || !marksOk()) throw new Error('after the walk: ' + seenAll() + ', ' + on(2).length + ' marks');
    yield* sweep(e1, 'the mark at the man who walked'); yield* sweep(e2, 'the mark at the man who came');
    putAt(e2, { x: C.x + R.RADIUS + 400, y: 300 }); yield R.EVERY + 0.1; if (isIn(e2) || !marksOk() || (!NONE && markAt(e2))) throw new Error('the mark of the man who left stayed');
    // a teammate kills a marked man: the spotter's share; the caller's own kill has none
    const at0 = D.stats.reconAssists || 0, say0 = plugin ? plugin.said.length : 0; e1.god = false; P(e1).protectUntil = 0; e1.pawn.TakeDamage({ damage: 500, damageTypes: DT.BULLET, attacker: mate.pawn }); yield 0.1;
    if ((D.stats.reconAssists || 0) !== at0 + 1 || toastOf(a) !== 'RECON ASSIST') throw new Error('the assist: ' + ((D.stats.reconAssists || 0) - at0) + ', "' + toastOf(a) + '"');
    if (plugin) { const l = plugin.said.slice(say0).filter((x) => x.startsWith(a.slot + ' ')); if (!l.includes(a.slot + ' earn fo 0 100') || !l.includes(a.slot + ' ev spotter')) throw new Error('the spotter\'s lines: ' + l.join(' | ')); }
    putAt(e2, { x: 500, y: 100 }); yield R.EVERY + 0.1; e2.god = false; P(e2).protectUntil = 0; e2.pawn.TakeDamage({ damage: 500, damageTypes: DT.BULLET, attacker: a.pawn }); yield 0.1; if ((D.stats.reconAssists || 0) !== at0 + 1) throw new Error('paid for his own kill');
    // one at a time a side; its end: marks gone, aircraft gone, the side's pause, his own
    if (!new RegExp('^RECON RUN: \\d/' + R.STREAK.KILLS + ' KILLS$').test(D.reconBlock(pr))) throw new Error('a second one for nothing: "' + D.reconBlock(pr) + '"'); pr.reconTok = P(mate).reconTok = 1;
    if (!/IN PROGRESS/.test(D.reconBlock(pr)) || D.reconBlock(P(mate)) !== 'RECON RUN IN PROGRESS') throw new Error('while it runs: "' + D.reconBlock(pr) + '" / "' + D.reconBlock(P(mate)) + '"');
    yield until(() => time >= run.until + 0.05, 'the end', R.TIME + 2); if (on(2).length || on(3).length) throw new Error('marks after the end');
    if (Math.abs(run.until - run.from - R.TIME) > 0.01) throw new Error('it lasted ' + (run.until - run.from));
    yield R.PLANE.OUT + 0.3; if (D.recons.length) throw new Error('the run is still listed'); if (!NO) { const pl = world.get('mv_recon_1'), sn = world.get('mv_recon_snd_1'); if (pl.pos.z > PARK_Z + 100 || !(sn.inputs.StopSound > 0)) throw new Error('the aircraft stayed'); }
    if (!/^PLANE REFUELLING/.test(D.reconBlock(P(mate))) || !/^PLANE REFUELLING/.test(D.reconBlock(pr))) throw new Error('after it: "' + D.reconBlock(P(mate)) + '" / "' + D.reconBlock(pr) + '"');
    pr.toastUntil = 0; const b2 = yield* hold(a, H + 0.1); if (b2 || pr.reconTok !== 1 || !/^PLANE REFUELLING: \d+ S$/.test(toastOf(a))) throw new Error('too soon: bar "' + b2 + '", "' + toastOf(a) + '"');
    // the way it flies: smooth, at its speed, over the ground, in from its own side
    { const Q = { pos: { x: 0, y: 0, z: 0 }, team: 2, fly: { a0: 0.7 } }; let q0 = null; for (let t = -R.CALL_IN; t < R.TIME + R.PLANE.OUT; t += 1 / 64) { const q = D.reconPath(Q, t); if (q0) { const v = Math.hypot(q.x - q0.x, q.y - q0.y) * 64, dy = Math.abs(((q.yaw - q0.yaw + 540) % 360) - 180); if (Math.abs(v - R.PLANE.SPEED) > 40 || dy > 1.5) throw new Error('a jump in its path at ' + t.toFixed(2) + ': ' + v.toFixed(0) + ' u/s, ' + dy.toFixed(1) + ' degrees'); } q0 = q; } }
    // a run cut off by the round's end leaves nothing
    D.reconFree[2] = 0; pr.reconAt = -999; pr.reconTok = 1; if (!D.reconCall(pr, { x: 4200, y: -2900, z: 600 })) throw new Error('no second run'); yield R.CALL_IN + 0.3; if (!NONE && !on(2).length) throw new Error('no marks over the CT base');
    release(curPiece); D.game.tickets[3] = 0; const r0 = D.stats.rounds; roundHolders.delete(curPiece); yield until(() => D.stats.rounds > r0, 'the next round', 60); yield 0.3;
    if (D.recons.length || on(2).length || on(3).length) throw new Error('the round\'s end left ' + D.recons.length + ' runs, ' + on(2).length + ' marks');
    hit('abilities: the recon run: aircraft, a red mark on the caller\'s side only that goes from enemy to enemy in the circle, 20 s, assists, one at a time, gone with the round' + (NONE ? ' [no radar entity: numbers]' : NO ? ' [spawned marks]' : ''));
  });
  // bots: the health box where men are hurt; a recon run only when a human of their side lives to read it
  piece('abilities: bots', 150, function* () {
    yield after('abilities: the recon run'); yield* holdPiece('abilities: bots'); CONFIG.RECON.BOTS = true; D.HEALTHBOX.BOTS = true;
    const bot = (cls) => everyone().find((c) => c.bot && c.pawn.hp > 0 && P(c) && P(c).deployed && !P(c).aiRole && !P(c).heli && P(c).mount < 0 && (!cls || P(c).cls === cls));
    yield until(() => bot('medic'), 'a bot MEDIC in the field', 60); const m = grab(bot('medic')), t = m.team; for (const c of D.crates.slice()) c.until = 0; D.crateLocal.delete(m.slot);
    if (!m.pawn.FindWeapon(CONFIG.KITS.smg.weapon[t])) throw new Error('a bot MEDIC with no sub-machine gun');
    putAt(m, FAR[t]); yield 0.8; m.pawn.hp = 100; yield CONFIG.ABILITY.BOT_EVERY + 0.5; if (box(m)) throw new Error('a box with nobody hurt');
    yield until(() => everyone().some((c) => c.team === t && c !== m && !c.stunt && c.pawn.hp > 0 && P(c) && P(c).deployed && !P(c).heli && P(c).mount < 0), 'a teammate', 40); const w = grab(everyone().find((c) => c.team === t && c !== m && !c.stunt && c.pawn.hp > 0 && P(c) && P(c).deployed && !P(c).heli && P(c).mount < 0));
    putAt(w, { x: FAR[t].x + 36, y: FAR[t].y }); w.pawn.hp = 40; m.pawn.hp = 40; yield until(() => { putAt(m, FAR[t]); putAt(w, { x: FAR[t].x + 36, y: FAR[t].y }); return w.pawn.hp > 40; }, 'the bot\'s box and his teammate healed (' + JSON.stringify([m.slot, P(m).cls, P(m).aiRole, !!box(m), P(m).toastUntil, D.crateLocal.get(m.slot), m.pawn.hp, w.pawn.hp, w.slot, P(w).cls]) + ')', 2 * CONFIG.ABILITY.BOT_EVERY + 2);
    if (!box(m) || box(m).kind !== 'health') throw new Error('no box of his');
    const s = bot(''), q = P(s); grab(s); q.cls = 'sniper'; const st = s.team, f = D.flags.find((x) => x.owner !== st) || D.flags[0], hs = humans(st).filter((c) => P(c)), dep = hs.map((c) => P(c).deployed); D.recons.length = 0; D.reconFree[st] = 0; q.reconAt = -999; q.reconTok = 1; q.here = ''; q.goal = f.id;
    const foe = everyone().filter((c) => c.team !== st && c.pawn.hp > 0 && P(c) && P(c).deployed && !P(c).heli && P(c).mount < 0).slice(0, CONFIG.RECON.BOT_MIN); foe.forEach((c, i) => { if (!c.stunt) grab(c); putAt(c, { x: f.pos.x + 60 * i, y: f.pos.y + 100 }); }); yield 0.1;
    if (foe.length < CONFIG.RECON.BOT_MIN) throw new Error('only ' + foe.length + ' enemies');
    const n0 = D.stats.recons || 0; hs.forEach((c) => { P(c).deployed = false; }); D.botAbility(q, s.pawn, s.pawn.pos); hs.forEach((c, i) => { P(c).deployed = dep[i]; }); if ((D.stats.recons || 0) !== n0) throw new Error('a bot\'s run with no human to see it');
    if (!hs.some((c, i) => dep[i] && c.pawn.hp > 0)) { yield until(() => humans(st).some((c) => c.pawn.hp > 0 && P(c) && P(c).deployed), 'a human of his side', 40); }
    foe.forEach((c, i) => putAt(c, { x: f.pos.x + 60 * i, y: f.pos.y + 100 })); yield 0.05; q.goal = f.id; q.here = ''; D.botAbility(q, s.pawn, s.pawn.pos); if ((D.stats.recons || 0) !== n0 + 1) throw new Error('no run from a bot SNIPER: "' + D.reconBlock(q) + '"');
    hit('abilities: bots: the box where two are hurt, the recon run with a human alive to read it');
  });
}

// ------------------------------------------------------------------ overhaul 6, S3 (docs/OVERHAUL_6.md S3): classes, the ammo crate, pilots
// earned and stealing. Run as `20 300 scenario=classes humans=12` (6 humans a side: no AI roles, so an airframe stands empty on its pad), and
// with plugin=1: the prices, a bought seat and the points for a refill (ECO) are the server's; without it there are none.
if (SCEN === 'classes') {
  const ECO = PLUGIN;
  const grab = (c) => { c.stunt = curPiece.name; c.q = []; c.hold = 0; curPiece.actors.push(c); return c; };
  const after = (name) => until(() => pieces.every((x) => x.name !== name || x.done), 'set piece "' + name + '" to finish', 400);
  const onFoot = (c) => { const q = P(c); return !!q && q.deployed && q.role === 'infantry' && !q.heli && q.mount < 0 && !q.board && c.pawn.hp > 0; };
  const anyHuman = (team, not) => everyone().find((c) => !c.bot && c.team === team && !c.stunt && !(not || []).includes(c) && c.pawn.hp > 0 && P(c) && P(c).deployed && !P(c).heli && P(c).mount < 0 && !P(c).board);
  function* soldier(team, not) {
    yield until(() => anyHuman(team, not), 'a deployed human of team ' + team, 90);
    const a = grab(anyHuman(team, not)); a.god = true;
    putAt(a, baseSpot(team)); yield 0.1;
    if (P(a).cls === 'pilot') { say(a, '!infantry'); yield 0.5; }
    for (let k = 0; ; k++) { if (onFoot(a)) return a; if (k > 80) throw new Error('human ' + a.slot + ' not on foot'); yield 0.25; }
  }
  const W = (c, team) => c.pawn.FindWeapon(CONFIG.KITS[P(c).kit].weapon[team || c.team]);
  const crateOf = (c) => D.crates.find((x) => x.slot === c.slot);
  // (1) the four classes and their limits; the class card (the class menu only)
  piece('S3 four classes and the card', 25, function* () {
    const ids = CONFIG.GAME.CLASS_ORDER.join(',');
    if (ids !== 'rifleman,sniper,support,medic,pilot') throw new Error('classes ' + ids);
    if (D.fn.classLimit(3, 'sniper') !== 5 || D.fn.classLimit(2, 'support') !== 4 || D.fn.classLimit(3, 'pilot') !== 3) throw new Error('limits sniper ' + D.fn.classLimit(3, 'sniper') + ' support ' + D.fn.classLimit(2, 'support') + ' pilot ' + D.fn.classLimit(3, 'pilot'));
    const a = yield* soldier(3);
    const lines = D.fn.classMenuLines(P(a));
    if (lines.length !== 5) throw new Error(lines.length + ' card lines');
    const want = [new RegExp('INFANTRY  ' + CONFIG.KITS.rifle.name[3] + '  HOLD E  FIRE MISSION \\(5 KILLS\\)$'), new RegExp('SNIPER  ' + CONFIG.KITS.scout.name[3] + '  HOLD E  RECON RUN \\(' + CONFIG.RECON.STREAK.KILLS + ' KILLS\\)  \\d+/5$'), /SUPPORT  M(60|249)  HOLD E  AMMO CRATE  \d+\/4$/, new RegExp('MEDIC  ' + CONFIG.KITS.smg.name[3] + '  HOLD E  HEALTH BOX  \\d+/4$'), ECO ? new RegExp('PILOT  ' + CONFIG.KITS.smg.name[3] + '  ' + D.fn.costOf('pilot') + ' PTS OR CAP A FLAG$') : new RegExp('PILOT  ' + CONFIG.KITS.smg.name[3] + '  CAP A FLAG$')];
    if (ECO) { P(a).seatLives = 0; plugin.acc(a.slot).unlocks.delete('pilot'); plugin.state(a.slot, 0, 'test'); }
    lines.forEach((l, i) => { if (!want[i].test(l)) throw new Error('card line ' + (i + 1) + ': "' + l + '"'); if (l.length > CONFIG.HUDCFG.CLS.CHARS) throw new Error('card line over ' + CONFIG.HUDCFG.CLS.CHARS + ': ' + l); });
    if (!/^> INFANTRY/.test(lines[0])) throw new Error('his own class is not lit: ' + lines[0]);
    // every human saw the card in the briefing room (once a round)
    const seen = humans(3).concat(humans(2)).filter((c) => /INFANTRY/.test(textEver(c.slot, 'mv_cls_l1'))).length;
    if (seen < humans(3).length + humans(2).length - 2) throw new Error('only ' + seen + ' humans got the class card in the briefing room');
    // the old class words land on INFANTRY; !at is no kit any more
    say(a, '!class assault'); yield 0.3; if (P(a).cls !== 'rifleman') throw new Error('!class assault: ' + P(a).cls);
    say(a, '!class rto'); yield 0.3; if (P(a).cls !== 'rifleman') throw new Error('!class rto: ' + P(a).cls);
    say(a, '!at'); yield 0.3; if (P(a).kit === 'at') throw new Error('!at gave the launcher');
    // the class limit: five SNIPERs a side, the sixth refused
    const mates = [...D.players.values()].filter((q) => q.team === 3 && q !== P(a) && q.role === 'infantry' && q.cls !== 'pilot' && q.cls !== 'sniper' && !q.heli).slice(0, 5 - [...D.players.values()].filter((q) => q.team === 3 && q.cls === 'sniper' && q.role === 'infantry' && !q.afk).length);
    if (mates.length + [...D.players.values()].filter((q) => q.team === 3 && q.cls === 'sniper' && q.role === 'infantry' && !q.afk).length < 5) throw new Error('only ' + mates.length + ' CT records to fill the SNIPER class');
    const was = mates.map((q) => q.cls); mates.forEach((q) => { q.cls = 'sniper'; });
    say(a, '!class sniper'); yield 0.3;
    const full = P(a).cls !== 'sniper' && /SNIPER IS FULL \(5\)/.test(textOf(a.slot, 'mv_cls_title'));
    mates.forEach((q, i) => { q.cls = was[i]; });
    if (!full) throw new Error('a sixth SNIPER: cls ' + P(a).cls + ', card "' + textOf(a.slot, 'mv_cls_title') + '"');
    say(a, '!class sniper'); yield 0.3; if (P(a).cls !== 'sniper') throw new Error('SNIPER refused with room');
    say(a, '!class infantry'); yield 0.3;
    // no class card in play: a soldier on foot who typed nothing has none up after the card's time
    yield CONFIG.GAME.CLASS_POPUP_SECS + 3;
    const inPlay = humans(2).filter((c) => !c.stunt && onFoot(c) && shows(c.slot, 'mv_cls') && time - P(c).deployedAt > CONFIG.GAME.CLASS_POPUP_SECS + 3).length;
    if (inPlay) throw new Error(inPlay + ' soldiers in play with the class card up');
    hit('S3 classes: INFANTRY / SNIPER 5 / SUPPORT 4 / MEDIC 4 / PILOT 3, the card (5 lines), old words to INFANTRY, a sixth SNIPER refused');
  });
  // (2) the PILOT: earned by a capture (the map's own seat, with or without a plugin), kept through one death; with the plugin also bought
  piece('S3 pilot earned and lost', 30, function* () {
    yield after('S3 four classes and the card');
    const a = yield* soldier(2), pr = P(a), locked = () => D.fn.classLocked(pr, 'pilot');
    const ask = () => { padHop(a); pr.toastUntil = 0; hooks.chat({ player: a, text: '!pilot', team: a.team }); return wantText(a, 'mv_toast_text'); };      // (at his pad, pilotGate; not say(): its gift must not help him)
    const deadNow = () => { a.god = false; a.pawn.hp = 0; die(a.pawn); };
    const bare = (n) => { pr.seatLives = 0; if (ECO) { plugin.acc(a.slot).unlocks.delete('pilot'); plugin.setPoints(a.slot, n); } };
    bare(0); yield 0.1; const no = ask(); yield 0.3;
    if (pr.cls === 'pilot' || !locked() || !(ECO ? new RegExp('^PILOT: CAPTURE A FLAG OR ' + D.fn.costOf('pilot') + ' PTS$') : /^PILOT: CAPTURE A FLAG$/).test(no)) throw new Error('PILOT with no seat: ' + pr.cls + ', "' + no + '"');
    // (S5) the "PILOT EARNED" toast only while an airframe is open to him, once a round (the seat is his either way)
    const open = D.fn.airframeOpen(pr) && D.fn.classFree(pr, 'pilot'); pr.grantToldRound = -1; pr.toastUntil = 0; const rq0 = pr.rq;
    D.fn.grantSeat(pr);
    if (pr.seatLives !== 2 || pr.unlocks.has('pilot') || locked() || pr.rq !== rq0) throw new Error('a capture: seat ' + pr.seatLives + ', unlocks ' + [...pr.unlocks] + ', points ' + rq0 + ' -> ' + pr.rq);
    if (open !== (pr.toastUntil > time && /^PILOT EARNED/.test(wantText(a, 'mv_toast_text')))) throw new Error('"PILOT EARNED" toast with an airframe open ' + open + ': "' + wantText(a, 'mv_toast_text') + '"');
    pr.toastUntil = 0; pr.seatLives = 0; D.fn.grantSeat(pr); if (open && (pr.toastUntil > time || pr.seatLives !== 2)) throw new Error('told twice in one round, or no seat (' + pr.seatLives + ')');
    ask(); yield 1;
    if (pr.cls !== 'pilot') throw new Error('!pilot after the capture: cls ' + pr.cls);
    // (PT9 decision) an earned seat survives ONE death: he keeps PILOT and deploys as PILOT at his pad
    deadNow(); yield 0.3;
    if (pr.cls !== 'pilot' || locked() || pr.seatLives !== 1) throw new Error('after his first death: cls ' + pr.cls + ', locked ' + locked() + ', lives ' + pr.seatLives);
    yield until(() => { const q = P(a); return !!q && q.deployed && a.pawn.hp > 0; }, 'him deployed again (a PILOT, the seat\'s grace)', 40);
    if (P(a).cls !== 'pilot') throw new Error('redeployed after the first death as ' + P(a).cls + ' (the earned seat should survive one death)');
    { const pad = D.fn.nearOwnPad(2, a.pawn.GetAbsOrigin()); if (!pad) throw new Error('the PILOT of a kept seat did not deploy at his pad'); }
    a.god = true; yield 0.5;
    // the next death ends it: he redeploys as INFANTRY
    deadNow(); yield 0.3;
    if (!locked() || pr.cls !== 'rifleman' || pr.seatLives) throw new Error('after his second death: unlocks ' + [...pr.unlocks] + ', cls ' + pr.cls + ', lives ' + pr.seatLives);
    if (!(D.stats.lifeEnds > 0) || !(D.stats.graceKept > 0)) throw new Error('lifeEnds / graceKept not counted');
    yield until(() => onFoot(a), 'him back on foot', 40);
    if (P(a).cls !== 'rifleman' || P(a).kit === 'pilot') throw new Error('redeployed as ' + P(a).cls + ' / ' + P(a).kit);
    if (ECO) {      // a BOUGHT seat ends with the life that bought it
      a.god = true; bare(20); yield until(() => D.fn.airframeOpen(pr), 'an airframe open to him', 90); ask(); yield 1;
      if (pr.cls !== 'pilot' || !pr.unlocks.has('pilot') || pr.rq !== 20 - D.fn.costOf('pilot') || pr.seatLives) throw new Error('!pilot with 20 points: ' + pr.cls + ', ' + pr.rq + ' points left, lives ' + pr.seatLives + ', "' + textOf(a.slot, 'mv_toast_text') + '"');
      deadNow(); yield 0.3;
      if (pr.cls !== 'rifleman' || !locked()) throw new Error('a bought seat survived his death: cls ' + pr.cls);
      yield until(() => onFoot(a), 'him back on foot after the bought seat', 40);
    }
    hit('S3 pilot: a capture earns it free and survives one death (PILOT at the pad again), the next death ends it' + (ECO ? '; a bought one ends at once' : ''));
  });
  // (S5) no PILOT seat bought while every airframe of his side is another human's: refused, points kept, the card says NO HELI
  if (ECO) piece('S5 no pilot seat without an airframe', 35, function* () {
    yield after('S3 pilot earned and lost');
    const a = yield* soldier(2), pr = P(a), other = humans(2).find((c) => c !== a && P(c) && P(c).cls === 'pilot') || humans(2).find((c) => c !== a), oq = P(other), was = [oq.cls, oq.seatLives];      // (an owner is a PILOT: invariants())
    const own = D.helis[2].filter((h) => h.ent), keep = own.map((h) => [h, h.owner, h.yieldTo]);
    if (pr.cls === 'pilot') { hooks.chat({ player: a, text: '!infantry', team: a.team }); yield 0.3; }
    pr.seatLives = 0; plugin.acc(a.slot).unlocks.delete('pilot'); plugin.setPoints(a.slot, 20); const d0 = D.stats.pilotNoAirframe || 0;
    for (const h of own) { h.owner = other.slot; h.yieldTo = -1; }
    oq.cls = 'pilot'; oq.seatLives = oq.seatLives || 1;
    const line = D.fn.classLine(pr, 'pilot');
    padHop(a);       // (21 Dec: at his pad, where pilotGate lets the request through to the airframe check)
    hooks.chat({ player: a, text: '!pilot', team: a.team }); const said = wantText(a, 'mv_toast_text'); yield 0.1;     // (read at once: an "UPGRADE READY" hint may follow)
    const got = [pr.cls, pr.unlocks.has('pilot'), pr.rq, (D.stats.pilotNoAirframe || 0) - d0, said];
    for (const [h, o, y] of keep) { h.owner = o; h.yieldTo = y; }
    [oq.cls, oq.seatLives] = was;
    if (got[0] === 'pilot' || got[1] || got[2] !== 20 || got[3] !== 1 || !/NO AIRFRAME FREE/.test(got[4])) throw new Error('S5: a PILOT seat with no airframe: ' + JSON.stringify(got));
    if (!/NO HELI$/.test(line) || line.length > CONFIG.HUDCFG.CLS.CHARS) throw new Error('S5: the PILOT card line "' + line + '"');
    const line2 = D.fn.classLine(pr, 'pilot');
    if (!line2.endsWith(' ' + D.fn.costOf('pilot') + ' PTS OR CAP A FLAG') && D.fn.airframeOpen(pr)) throw new Error('S5: the card line with an airframe open "' + line2 + '"');
    hit('S5 pilot seat: refused with no airframe (points kept, "NO AIRFRAME FREE"), card "' + line.trim() + '"');
  });
  // (3) the SUPPORT's ammo crate: F puts it down (a prop), teammates refilled, +1 per teammate, one alive, the cooldown
  piece('S3 ammo crate', 40, function* () {
    yield after('S3 pilot earned and lost');
    const s = yield* soldier(3), m = yield* soldier(3, [s]), f = yield* soldier(3, [s, m]);
    const spot = baseSpot(3, 6);
    say(s, '!class support'); yield 0.3;
    if (P(s).cls !== 'support') throw new Error('!class support: ' + P(s).cls);
    say(m, '!crate'); yield 0.3;
    if (D.crates.length || !/SUPPORT OR MEDIC ONLY/.test(textOf(m.slot, 'mv_toast_text'))) throw new Error('a rifleman put a crate down');
    putAt(s, spot); s.pawn.eye = { pitch: 0, yaw: 0, roll: 0 }; putAt(m, { x: spot.x + 600, y: spot.y + 300 }); putAt(f, { x: spot.x - 600, y: spot.y - 300 });
    yield 0.2;
    yield holdUse(s);
    const c = crateOf(s);
    if (!c) throw new Error('HOLD E put no crate down (' + textOf(s.slot, 'mv_toast_text') + ')');
    const NOSPAWN = !!process.env.MOCK_NOSPAWN;   // (Entities.Spawn gives nothing: the crate works with no prop, the toast says so)
    if (NOSPAWN ? c.ent || !/NO PROP/.test(textOf(s.slot, 'mv_toast_text')) : !c.ent || c.ent.cls !== CONFIG.CRATE.CLASS || c.ent.model !== CONFIG.CRATE.MODEL[3] || !world.get(c.ent.name)) throw new Error('crate prop: ' + (c.ent ? c.ent.cls + ' ' + c.ent.model : 'none'));
    if (Math.abs(d2(c.pos, s.pawn.pos) - CONFIG.CRATE.AHEAD) > 2) throw new Error('crate ' + d2(c.pos, s.pawn.pos).toFixed(0) + ' u from him, want ' + CONFIG.CRATE.AHEAD);
    // a teammate short of ammo is refilled, the owner earns +1; a full one gets nothing and earns nothing
    // (other men of his side may walk past it, and an old hit of his may count as an assist: paid() = what the server pays for his deeds so far)
    const q0 = P(s).rq, n0 = ECO ? plugin.said.length : 0, fed = () => D.stats.reqBy.resupply || 0, f0 = fed();
    const paid = () => (ECO ? plugin.said.slice(n0).filter((l) => l.startsWith(s.slot + ' earn ')).reduce((n, l) => n + RATES[l.split(' ')[2]], 0) : 0);
    W(m).reserve = 0; putAt(m, { x: c.pos.x + 40, y: c.pos.y }); yield 1;
    if (W(m).reserve !== RESMAX) throw new Error('teammate not refilled (reserve ' + W(m).reserve + ')');
    if (P(s).rq !== q0 + paid() || !c.seen.has(m.slot) || fed() > f0 !== ECO) throw new Error('owner points ' + q0 + ' -> ' + P(s).rq + ' for ' + paid());
    if (ECO !== /\+1 RESUPPLY/.test(textOf(s.slot, 'mv_toast_text'))) throw new Error('the "+1" toast (the server\'s answer): ' + textOf(s.slot, 'mv_toast_text'));
    W(f).reserve = RESMAX; putAt(f, { x: c.pos.x - 40, y: c.pos.y }); yield 1;
    if (P(s).rq !== q0 + paid() || c.seen.has(f.slot)) throw new Error('a full teammate earned the owner a point');
    // the same teammate again at once: not again before AGAIN s
    W(m).reserve = 0; yield 1;
    if (W(m).reserve !== 0) throw new Error('refilled twice within AGAIN');
    // one alive, the cooldown: F again at once is refused, the crate stays
    yield holdUse(s);
    if (D.crates.filter((x) => x.slot === s.slot).length !== 1 || crateOf(s) !== c) throw new Error('a second crate inside the cooldown');
    if (!/AMMO CRATE IN \d+ S/.test(textOf(s.slot, 'mv_toast_text'))) throw new Error('no cooldown toast: ' + textOf(s.slot, 'mv_toast_text'));
    putAt(m, { x: spot.x + 600, y: spot.y + 300 }); putAt(f, { x: spot.x - 600, y: spot.y - 300 });
    yield CONFIG.SERVER.CRATE_COOLDOWN + 1;
    // after the cooldown: the new crate replaces the old one (one alive), and with no prop to be had the crate still works
    const oldEnt = c.ent; CONFIG.CRATE.SPAWN = false;
    yield holdUse(s);
    CONFIG.CRATE.SPAWN = true;
    const c2 = crateOf(s);
    if (!c2 || c2 === c || D.crates.filter((x) => x.slot === s.slot).length !== 1) throw new Error('no replacement crate after the cooldown');
    if (oldEnt && (oldEnt.valid || world.get(oldEnt.name))) throw new Error('the old crate prop was not removed');
    if (c2.ent) throw new Error('a prop although spawning was off');
    W(m).reserve = RESMAX > 10 ? 5 : 1; putAt(m, { x: c2.pos.x + 30, y: c2.pos.y }); yield 1;
    if (W(m).reserve !== RESMAX) throw new Error('the crate with no prop does not refill');
    // (S5) the resupply pay has a round cap (CRATE.PAY_ROUND): past it a refill is still given, no point
    { const q1 = P(s).rq, k0 = P(s).rsPaid, u0 = D.stats.crateUnpaid || 0; P(s).rsPaid = CONFIG.CRATE.PAY_ROUND; W(f).reserve = 0; putAt(f, { x: c2.pos.x - 30, y: c2.pos.y }); yield 1;
      const ok = W(f).reserve === RESMAX && P(s).rq === q1 && D.stats.crateUnpaid === u0 + 1; P(s).rsPaid = k0; putAt(f, { x: spot.x - 600, y: spot.y - 300 });
      if (!ok) throw new Error('S5 pay cap: refill ' + W(f).reserve + ', points ' + q1 + ' -> ' + P(s).rq); }
    // (S3 review R5) a grant that comes too late: no new crate, the old one stays and is still counted, the local cooldown is given back
    putAt(m, { x: spot.x + 600, y: spot.y + 300 });
    P(s).crateSpot = { pos: { ...c2.pos }, yaw: 0 }; P(s).crateAskAt = -1e6; D.fn.crateDrop(P(s));
    const cl = D.crateLocal.get(s.slot);
    if (crateOf(s) !== c2 || D.crates.filter((x) => x.slot === s.slot).length !== 1) throw new Error('R5: a late grant changed his crates');
    if (!PLUGIN && (!cl || cl.alive !== 1 || cl.at > -1e8)) throw new Error('R5: late grant count ' + JSON.stringify(cl));   // (plugin=1: the stand-in keeps the count)
    // (R5) a crate whose owner is no longer on its side ends and is counted out (the count read 1 with no crate before)
    const realTeam = c2.team; c2.team = realTeam === 3 ? 2 : 3; yield 1;
    if (D.crates.includes(c2) || (!PLUGIN && cl.alive !== 0)) throw new Error('R5: owner-off-side crate: still down ' + D.crates.includes(c2) + ', count ' + (cl && cl.alive));
    hit((process.env.MOCK_CLIPS ? '[reserve in magazines] ' : '') + 'S3 crate: HOLD E puts it down (prop ' + CONFIG.CRATE.CLASS + '), refill' + (ECO ? ' + "+1" to its owner' : ', no points') + ', full men skipped, one alive, ' + CONFIG.SERVER.CRATE_COOLDOWN + ' s cooldown, works with no prop');
    say(s, '!class infantry'); putAt(m, baseSpot(3)); release(curPiece);
  });
  // (4) stealing: a CT PILOT holds E on the empty T airframe on its pad
  piece('S3 steal an enemy helicopter', 60, function* () {
    yield after('S3 ammo crate'); yield* holdPiece('steal');      // (a round that ends inside it puts everybody back in the briefing room)
    const a = yield* soldier(3);
    // the T humans stand still meanwhile (their pilot driver would walk to it and board it: that cancel is the "airframe" one).
    // (integration round 2) grabbed before the airframe is picked: grabbed after, a T pilot driver could board it in the 1-30 s
    // between (the classes run on the round-2 balance build: its pilot sat in it at the prompt check), and any empty T airframe on
    // the ground will do, not only the first
    for (const c of humans(2)) if (!c.stunt && !(P(c) && P(c).heli)) grab(c);
    // (PT9 mockfix, 22 Dec) and no T AI pilot is handed it: the director seats its pilot bot at once wherever the airframe stands (aiSeatTry);
    // with two airframes a side (and HELI.SECOND.AI's extra pilot) an empty T one is the next AI pilot's (seed 23: bot 12 sat in it
    // 0.2 s into the second hold, so the steal ended as "airframe", no longer stealable, before "airframe hit" was looked at)
    // (mockfix review: PILOTS_TEAM 2:0 is the lever that works here; SECOND.AI is a no-op guard, no reserve exists with PER_SIDE 3 on 2 pads)
    { const pt0 = CONFIG.AI.PILOTS_TEAM, sa0 = CONFIG.HELI.SECOND ? CONFIG.HELI.SECOND.AI : undefined;
      CONFIG.AI.PILOTS_TEAM = Object.assign({}, pt0 || {}, { 2: 0 }); if (CONFIG.HELI.SECOND) CONFIG.HELI.SECOND.AI = false;
      // (nor does the ground crew fetch it for its own PILOT waiting at his pad, HELI.FETCH: seed 17)
      const fe0 = CONFIG.HELI.FETCH; CONFIG.HELI.FETCH = 999;
      curPiece.cleanup = () => { CONFIG.HELI.FETCH = fe0; CONFIG.AI.PILOTS_TEAM = pt0; if (CONFIG.HELI.SECOND) CONFIG.HELI.SECOND.AI = sa0; }; }
    const emptyDown = (x) => x.state === 'parked' && x.landed && x.seats.every((s) => s.slot < 0) && !x.engineOut && !(x.owner >= 0 && ctls[x.owner] && ctls[x.owner].bot);     // (PT9 mockfix: not one an AI pilot is on his way to)
    yield until(() => D.helis[2].some(emptyDown), 'a T airframe empty on the ground', 200);
    const h = D.helis[2].find(emptyDown);
    // (S5) inside its respawn steal guard (CONFIG.STEAL.RESPAWN_GUARD) it is not stealable; the piece ends the guard to go on
    if (time < (h.stealGuardUntil || 0)) { if (D.fn.stealTarget && D.fn.stealTarget(P(a), h.pos)) throw new Error('S5: stealable inside the respawn guard'); h.stealGuardUntil = time; }
    const pr = P(a), PC = CONFIG.GAME.CLASSES.pilot, pmax = PC.max; pr.seatLives = 0; pr.lastCombat = -99; D.fn.grantSeat(pr); padHop(a);     // (21 Dec: at his pad, pilotGate)
    PC.max = 99; hooks.chat({ player: a, text: '!pilot', team: a.team }); PC.max = pmax;      // (the side's PILOT places may be taken by the pilot drivers)
    yield until(() => onFoot(a) && pr.cls === 'pilot', 'him a PILOT on foot', 30);
    const hold = (c) => { c.q = [{ k: 0, n: 3 }]; c.hold = IN.USE; };
    for (const c of humans(2)) if (!c.stunt && !(P(c) && P(c).heli)) grab(c);      // (and any who got out of a seat meanwhile)
    // "landed in the field": the T airframe set down near the CT base, away from the T crews
    { const b = baseSpot(3, 0), x = b.x + 900, y = b.y + 500; h.pos = { x, y, z: ground(x, y) }; h.gz = h.pos.z; h.idleT = 0; }
    // a rifleman gets no steal prompt; the PILOT does
    putAt(a, { x: h.pos.x + 150, y: h.pos.y + 60 }); yield 0.3;
    if (/STEAL/.test(textOf(a.slot, 'mv_prompt_text'))) throw new Error('the steal is given away: "' + textOf(a.slot, 'mv_prompt_text') + '"');
    // damage cancels it
    hold(a); yield 1.0;
    if (!pr.steal) throw new Error('holding E started no capture');
    const enemy = everyone().find((c) => c.team === 2 && c.pawn.hp > 0);
    hooks.damage({ player: a.pawn, attacker: enemy && enemy.pawn, damage: 5 }); yield 0.2;
    if (pr.steal || h.team !== 2 || !((D.stats.stealCancels || {}).hurt > 0)) throw new Error('damage did not cancel the steal');
    a.hold = 0; yield 0.3;
    // an airframe hit cancels it as well
    // (PT9 mockfix, 22 Dec) the airframe at full health first: a 1-point hit on one the run had already shot to 1 hp is an engine out
    // (sim) or a crash, which cancels the steal as "airframe" (no longer stealable), rightly, before "airframe hit" is looked at (seed 23)
    const hpS = h.hp; h.hp = h.maxHp;
    hold(a); yield 1.0; const stS = !!pr.steal; D.fn.damageHeli(h, 1, -1, 'crash'); yield 0.2;
    if (pr.steal || h.team !== 2 || !((D.stats.stealCancels || {})['airframe hit'] > 0)) throw new Error('a hit on the airframe did not cancel the steal ' + JSON.stringify(D.stats.stealCancels) + ' (hold started ' + stS + ', hp before ' + Math.round(hpS) + ', now ' + Math.round(h.hp) + ', state ' + h.state + ', engine out ' + !!h.engineOut + ', landed ' + h.landed + ', crew ' + JSON.stringify(h.seats.map((q) => q.slot)) + ', team ' + h.team + ')');
    a.hold = 0; yield 0.3;
    // the full 3 s: it changes sides, he flies it
    const t0 = time; hold(a);
    yield until(() => h.team === 3 || !pr.steal && time - t0 > 1, 'the steal to finish', CONFIG.STEAL.HOLD + 2);
    a.hold = 0;
    if (h.team !== 3 || !D.helis[3].includes(h) || D.helis[2].includes(h) || !h.stolen) throw new Error('not stolen: ' + pr.cls + ' ' + Math.round(d2(a.pawn.pos, h.pos)) + ' u from it, prompt "' + textOf(a.slot, 'mv_prompt_text') + '", team ' + h.team + ', stolen ' + h.stolen + ', cancels ' + JSON.stringify(D.stats.stealCancels) + ' state ' + h.state + ' landed ' + h.landed + ' seats ' + h.seats.map((x) => x.slot) + ' eo ' + h.engineOut + ' hp ' + h.hp + ' pos ' + JSON.stringify(h.pos) + ' starts ' + D.stats.stealStarts);
    if (time - t0 < CONFIG.STEAL.HOLD - 0.1) throw new Error('stolen in ' + (time - t0).toFixed(2) + ' s');
    if (pr.heli !== h || pr.seat !== 0 || h.owner !== a.slot) throw new Error('the thief is not in its pilot seat');
    if (!(D.stats.steals >= 1)) throw new Error('steals not counted');
    // destroyed: the old side gets the kill credit, it respawns for its own side on its own pad
    const k = everyone().find((c) => c.team === 2 && c.pawn.hp > 0 && P(c));
    const lost0 = D.stats.heliLostTeam[3];
    const rr0 = D.stats.rounds;
    D.fn.damageHeli(h, 9999, k.slot, 'rifle'); yield 0.3;
    if (D.stats.heliLostTeam[3] !== lost0 + 1) throw new Error('the loss was not the thief side\'s');
    if (h.team !== 2 || !D.helis[2].includes(h) || h.stolen) throw new Error('a destroyed stolen airframe did not go home: team ' + h.team);
    // (PT9: a round that ends inside the respawn wait re-creates every airframe; this one is then gone, nothing left to check)
    yield until(() => h.state === 'parked' || D.stats.rounds !== rr0, 'it to respawn', CONFIG.HELI.RESPAWN + 5);
    if (D.stats.rounds !== rr0) { hit('S3 steal: stolen, destroyed, home (the round ended before its respawn)'); return; }
    if (d2(h.pos, h.homePad ? h.homePad.pos : h.pad.pos) > 5) throw new Error('respawned away from its own pad');
    hit('S3 steal: hold E 3 s (damage and a hit cancel it), team swap, the thief flies it, the loss is his side\'s, home again at respawn');
  });
  // (overhaul 6, S4) the ClothCrashGuard rule in the script (create/serverplugins/ClothCrashGuard/README.md): a dead pawn gets no
  // SetModel (applySkin and setModelSafe hold), his class skin goes on after the respawn, never inside the 0.2 s grace
  const spy = (pw) => { const log = [], orig = pw.SetModel; pw.SetModel = function (m) { log.push({ m, t: time, alive: this.hp > 0 }); return orig.call(this, m); }; return log; };
  const otherSkin = (c) => { const pr = P(c), all = ['RIFLEMAN', 'SNIPER', 'SUPPORT', 'PILOT'].flatMap((k) => D.fn.skinList(c.team, k)); return all.find((m) => m !== c.pawn.model && m !== pr.skinModel); };
  piece('S4 skins: a dead pawn gets no SetModel', 70, function* () {
    yield after('S3 steal an enemy helicopter');
    // (PT9 mockfix, 22 Dec) the round held on its tickets: one that ended between his death and the respawn put him in the next prep's
    // briefing room (not deployed: no skin until the battle; seed 23, t 223)
    yield* holdPiece('S4 skins');
    const a = yield* soldier(3), pr = P(a);
    yield until(() => pr.uniformDone && pr.skinModel && a.pawn.model === pr.skinModel, 'his skin on', 10);
    const other = otherSkin(a); if (!other) throw new Error('no second skin model cached for team 3');
    const dead = a.pawn, onDead = spy(dead);
    a.god = false; pr.protectUntil = 0; dead.TakeDamage({ damage: 500, damageTypes: DT.BULLET }); a.god = true;
    yield 0.05;
    if (dead.hp > 0) throw new Error('he did not die');
    // every way the script sets a model, tried on the corpse: the gate itself, the skin check after a class change.
    // With the plugin's skins (plugin=1) the script only asks and the plugin holds it (its SkinGate)
    const SRV = !!(D.srv && D.srv.on && D.srv.skins), ph0 = SRV ? plugin.stats.skinHeld : 0;
    if (SRV) {
      pr.skinAsk = ''; if (!D.fn.setModelSafe(pr, dead, other)) throw new Error('server mode: setModelSafe did not ask the plugin');
      yield 0.1; if (!(plugin.stats.skinHeld > ph0)) throw new Error('server mode: the plugin did not hold the model asked for a dead pawn');
    } else {
      if (D.fn.setModelSafe(pr, dead, other)) throw new Error('setModelSafe set a model on a dead pawn');
      if (pr.skinPend !== other) throw new Error('the model asked for while dead was not remembered (' + pr.skinPend + ')');
    }
    pr.uniformDone = false; pr.uniformAt = 0;
    if (D.fn.applySkin(pr, dead) !== '') throw new Error('applySkin returned a model for a dead pawn');
    yield 0.5;
    const held = D.stats.skinHeld || 0;
    yield until(() => ctls[a.slot] === a && a.pawn !== dead && a.pawn.hp > 0, 'his respawn', 15);
    const pw = a.pawn, onNew = spy(pw), born = pw.bornAt;
    // inside the grace the gate still holds (only checkable when the respawn was seen within its first ticks)
    if (!SRV && time - born < 0.15 && D.fn.setModelSafe(pr, pw, other)) throw new Error('setModelSafe set a model ' + (time - born).toFixed(3) + ' s after the spawn');
    yield until(() => onNew.length > 0, 'a model on the new pawn', 5);
    yield 0.6;
    if (onDead.length) throw new Error(onDead.length + ' SetModel calls on his dead pawn: ' + onDead.map((x) => x.m).join(', '));
    const early = onNew.filter((x) => x.t - born < (SRV ? 0.2 - 0.02 : 0.2 - 1e-6) || !x.alive);
    if (early.length) throw new Error('a model set ' + (early[0].t - born).toFixed(3) + ' s after the spawn (alive ' + early[0].alive + ')');
    const want = D.fn.skinList(3, pr.cls === 'pilot' ? 'PILOT' : (CONFIG.SKIN_KEY[pr.cls] || 'RIFLEMAN'));
    if (want.length && !want.includes(pw.model)) throw new Error('he wears ' + pw.model + ' after the respawn, not his class skin');
    if (pr.skinPend) throw new Error('a model still held after the grace: ' + pr.skinPend);
    if (!SRV && !(held >= 1)) throw new Error('skinHeld not counted');
    // (S4 review R1) the last request wins: the model asked for while dead is not put on first (two SetModels, a flash)
    if (!SRV && onNew.length !== 1) throw new Error(onNew.length + ' SetModels on the new pawn (' + onNew.map((x) => x.m).join(', ') + '), one expected');
    // (22 Dec) !uniform is gone: the word is unknown, changes nothing and gets no answer
    { const n0 = onNew.length, skin = pw.model; say(a, '!uniform'); yield 0.6;
      if (onNew.length !== n0 || pw.model !== skin) throw new Error('!uniform did something: ' + (onNew.length - n0) + ' set(s), ' + pw.model + ', "' + textOf(a.slot, 'mv_toast_text') + '"'); }
    hit('S4 skins: dead pawn held (' + (SRV ? 'by the plugin' : 'gate, applySkin') + '), ' + onNew.length + ' set(s) on the new pawn from ' + (onNew[0].t - born).toFixed(2) + ' s after the spawn, his class skin on');
  });
  // (S4) knife sparks: nobody aboard a helicopter holds a knife (the seat stows bare); a knife swung aboard anyway is taken at the
  // swing; leaving gives it back with the kit. And a model held in the grace while seated goes on shrunk and tinted as before
  piece('S4 no knife aboard, held skin keeps the seat scale', 80, function* () {
    yield after('S4 skins: a dead pawn gets no SetModel');
    const free = (x) => x.ent && x.state === 'parked' && x.landed && !x.engineOut && x.seats.every((q) => q.slot < 0);
    yield until(() => D.helis[3].some(free), 'an empty parked CT airframe', 200);
    const h = D.helis[3].find(free), a = yield* soldier(3), pr = P(a);
    h.guardUntil = time + 60;
    const kn = (c) => c.pawn.weapons.filter((w) => /knife/.test(w.n));
    if (!kn(a).length) throw new Error('no knife on foot to start with');
    putAt(a, { x: h.pos.x - 60, y: h.pos.y + 170, z: h.pos.z }); press(a, IN.USE); yield 0.4;
    if (!pr.heli) throw new Error('could not board');
    const kind = pr.heli.seats[pr.seat].kind;
    if (kn(a).length) throw new Error('a knife aboard in the ' + kind + ' seat');
    const expect = kind === 'gunner' && pr.heldGun ? [pr.heldGun] : [];
    if (a.pawn.weapons.map((w) => w.n).join(',') !== expect.join(',')) throw new Error('aboard (' + kind + ') he holds [' + a.pawn.weapons.map((w) => w.n) + '], expected [' + expect + ']');
    // a knife from elsewhere (a give command): its first swing takes it away
    a.pawn.GiveNamedItem('weapon_knife', true); const k = a.pawn.FindWeapon('weapon_knife'), sk0 = D.stats.seatKnife || 0;
    hooks.knife && hooks.knife({ weapon: k, attackType: 0 });
    if (a.pawn.FindWeapon('weapon_knife') || (D.stats.seatKnife || 0) !== sk0 + 1) throw new Error('a knife swung aboard was not taken (seatKnife ' + D.stats.seatKnife + ')');
    // the same hook on foot leaves a knife alone
    yield 0.2;
    // a skin change in the grace while seated: held, then set with the scale (CS2 may reset it with the model) and the tint put back
    const other = otherSkin(a); if (!other) throw new Error('no second skin model');
    const SRV = !!(D.srv && D.srv.on && D.srv.skins);
    const pw = a.pawn, orig = pw.SetModel; let sets = 0;
    if (!SRV) {      // (plugin=1: the plugin's grace and its m1 restore are the S1 piece's; the script only asks)
    pw.SetModel = function (m) { sets++; orig.call(this, m); this.scale = 1; this.alpha = 255; };
    pr.spawnAt = time; pr.tint = 200; pw.SetColor({ r: 255, g: 255, b: 255, a: 200 });
    // (S4 review R1) the hold goes through applySkin, its real caller: a class skin held in the grace is asked again by applySkin itself
    const want = pr.skinModel; pw.model = other; pr.uniformDone = false; pr.skinKey = ''; pr.uniformAt = 0;
    if (!want) throw new Error('no seated skin model to go back to');
    if (D.fn.applySkin(pr, pw) !== '') throw new Error('applySkin set a model inside the grace');
    if (pr.skinPend !== want) throw new Error('the seated skin was not held (' + pr.skinPend + ')');
    yield until(() => sets > 0, 'the held model to go on', 2);
    yield 0.3;
    if (pw.model !== want || sets !== 1) throw new Error('the held model is not on (' + pw.model + ', ' + sets + ' sets)');
    if (!((pw.scale || 1) < 0.5)) throw new Error('the seated pawn grew back to scale ' + pw.scale + ' after the held model');
    if (pw.alpha !== 200) throw new Error('the tint was not put back (alpha ' + pw.alpha + ')');
    pw.SetModel = orig; pr.tint = -1; pw.SetColor({ r: 255, g: 255, b: 255, a: 255 }); pr.tint = 255;
    pr.uniformDone = false;
    }
    // out: the knife comes back with the kit
    press(a, IN.USE); yield 0.5;
    if (pr.heli) throw new Error('E did not get him out');
    if (!kn(a).length) throw new Error('no knife back on foot');
    const kOut = kn(a)[0], sk1 = D.stats.seatKnife || 0;
    hooks.knife && hooks.knife({ weapon: kOut, attackType: 0 });
    if (!a.pawn.FindWeapon(kOut.n) || (D.stats.seatKnife || 0) !== sk1) throw new Error('a knife swung on foot was taken');
    // (S4 review R2) a soft round reset (resetRound(true): unseat 'deploy', no deploy until the lobby ends) leaves the knife in his hands
    let softTxt = 'soft reset not tried (airframe gone)';
    if (free(h) || (h.seats.every((q) => q.slot < 0) && h.landed)) {
      putAt(a, { x: h.pos.x - 60, y: h.pos.y + 170, z: h.pos.z }); press(a, IN.USE); yield 0.4;
      if (pr.heli) {
        if (kn(a).length) throw new Error('a knife aboard on the second boarding');
        D.fn.unseat(pr, a.pawn, 'deploy');
        if (pr.heli) throw new Error('unseat deploy left him aboard');
        if (!kn(a).length) throw new Error('a soft-reset unseat left him with no knife [' + a.pawn.weapons.map((w) => w.n) + ']');
        softTxt = 'soft-reset unseat gives the knife back';
        pr.deployed = false; pr.deployAt = time;      // as resetRound does next: back to the lobby, his kit at the next deploy
        yield 0.2;
      }
    }
    hit('S4 knife: none aboard (' + kind + ' seat holds [' + expect + ']), one swung aboard taken, back on foot; held skin set shrunk + tinted; ' + softTxt);
  });
  // (mv-1.6) the earned seat ends with the side he took it for and with the round
  piece('S3 the earned seat: side change, new round', 95, function* () {
    yield after('S4 no knife aboard, held skin keeps the seat scale');
    const a = yield* soldier(3), b = yield* soldier(2, [a]); if (D.game.over) yield until(() => !D.game.over && onFoot(a) && onFoot(b), 'the next round', 60);
    for (const c of [a, b]) { P(c).seatLives = 0; D.fn.grantSeat(P(c)); if (P(c).seatLives !== 2) throw new Error('no seat'); }
    a.god = false; a.pawn.hp = 0; die(a.pawn, undefined); a.team = 2; yield until(() => ctls[a.slot] === a && a.pawn.hp > 0 && P(a).team === 2, 'him on the other side', 20);
    if (P(a).seatLives || !D.fn.classLocked(P(a), 'pilot')) throw new Error('a side change left him the seat (' + P(a).seatLives + ')');
    padHop(b); hooks.chat({ player: b, text: '!pilot', team: b.team }); yield 0.3; if (P(b).cls !== 'pilot') throw new Error('not a PILOT: ' + P(b).cls);
    const r0 = D.stats.rounds; restartAt = time; yield until(() => D.stats.rounds > r0, 'the new round', 5); yield 0.5;
    if (P(b).seatLives || P(b).cls !== 'rifleman' || !D.fn.classLocked(P(b), 'pilot')) throw new Error('the new round left him ' + P(b).cls + ' with ' + P(b).seatLives + ' lives');
    hit('S3 pilot: the earned seat ends at a side change and at a new round');
  });
}
// ------------------------------------------------------------------ (PLAN_SPAWN, 22 Dec 2026) safe spawns and base camping (CONFIG.SPAWNSAFE)
// node test/mock.mjs 14 300 scenario=spawnsafe humans=6: B1 the sanctuary (killed after WARN s inside, the count kept while he steps out,
// back to WARN after RESET s outside), B4 the deploy cover (base ring BASE s, ends on leaving the base zone, on the first shot, at the
// timer; a PILOT's ends on boarding; a flag spawn FLAG s), B2 the base small-arms fall-off, B3 no reward for a long kill from the base
// (the ticket still lost), B5 no fire mission onto an enemy ring (the token kept), B7 / B6 switched on for a moment. Pieces run one
// after the other (each waits for the one before).
if (SCEN === 'spawnsafe') {
  const SS = () => CONFIG.SPAWNSAFE;
  const grab = (c) => { c.stunt = curPiece.name; c.q = []; c.hold = 0; curPiece.actors.push(c); return c; };
  const after = (name) => until(() => pieces.every((x) => x.name !== name || x.done), 'set piece "' + name + '" to finish', 600);
  const onFoot = (c) => !c.bot && !c.stunt && c.pawn.hp > 0 && P(c) && P(c).deployed && !P(c).heli && P(c).mount < 0 && !P(c).board && P(c).cls !== 'pilot' && P(c).role === 'infantry';
  const footHuman = (team, not) => everyone().find((c) => c.team === team && onFoot(c) && !(not || []).includes(c));
  const enemyBot = (team) => everyone().find((c) => c.bot && !c.stunt && c.team === other(team) && c.pawn.hp > 0 && P(c) && P(c).deployed && !P(c).aiRole && !P(c).heli && P(c).mount < 0);
  const at = (x, y) => ({ x, y, z: ground(x, y) });
  const rifle = (c) => new Weapon(c.team === 2 ? 'weapon_ak47' : 'weapon_m4a1', c.pawn);
  const ring = (team) => need(D.fn.ssRing(team), 'the spawn ring of ' + team);
  const near = (a, b, tol) => Math.abs(a - b) <= tol;
  function* human(team, not) {
    yield until(() => footHuman(team, not), 'a deployed human of team ' + team + ' on foot', 120);
    return grab(footHuman(team, not));
  }
  function* redeploy(c, sel) {               // killed (no attacker) and back in the field: sel "base" for the base ring
    const pr = P(c); if (sel) pr.spawnSel = sel;
    c.god = false; pr.protectUntil = 0; const pw = c.pawn;
    pw.TakeDamage({ damage: 500, damageTypes: DT.BULLET });
    yield until(() => c.pawn !== pw && alive(c) && P(c).deployed, 'the redeploy', redeployWait() + 30);
    c.god = true;
  }
  piece('SS0 setup', 2, function* () {
    D.game.tickets[2] = D.game.tickets[3] = 400;          // no round end in the middle of a timed piece
    const r2 = ring(2), r3 = ring(3);
    console.log('spawn rings: T ' + Math.round(r2.x) + ',' + Math.round(r2.y) + '  CT ' + Math.round(r3.x) + ',' + Math.round(r3.y));
    for (const [team, r] of [[2, r2], [3, r3]]) { const b = D.fn.ssBase(team); if (Math.hypot(r.x - b.x, r.y - b.y) > b.r - 300) throw new Error('team ' + team + ' ring ' + Math.round(r.x) + ',' + Math.round(r.y) + ' is not well inside its base zone'); }
    if (D.fn.ssFalloff(3500) !== 0.25 || D.fn.ssFalloff(1500) !== 1 || !near(D.fn.ssFalloff(2400), 0.625, 1e-9)) throw new Error('ssFalloff ' + [3500, 1500, 2400].map((d) => D.fn.ssFalloff(d)).join(' '));
    hit('SS0: rings found from the spawn points, inside their base zones; fall-off curve 1 / 0.625 / 0.25 at 1500 / 2400 / 3500');
  });
  piece('SS1 sanctuary', 3, function* () {
    yield after('SS0 setup');
    const Q = SS().SANCT, a = yield* human(2); a.god = true;            // god: no stray damage; the sanctuary's kill is FORCE_DEATH
    const c3 = ring(3), inSpot = at(c3.x + 40, c3.y), outSpot = at(c3.x + Q.R[3] + 400, c3.y);
    let pw;
    const hold = (spot) => { if (pw.hp > 0 && d2(a.pawn.pos, spot) > 5) putAt(a, spot); P(a).afkAt = time; };
    const stay = function* (spot, secs, what) { const t1 = time; yield until(() => { hold(spot); return pw.hp <= 0 || time - t1 >= secs; }, what, secs + 2); if (pw.hp <= 0) throw new Error('killed while ' + what); };
    const death = function* (what, lo, hi) {
      const t1 = time, k0 = D.stats.sanctKills || 0;
      yield until(() => { hold(inSpot); return pw.hp <= 0; }, what, hi + 3);
      const dt = time - t1;
      if (dt < lo || dt > hi) throw new Error(what + ' after ' + dt.toFixed(2) + ' s (want ' + lo + '-' + hi + ')');
      if (!((D.stats.sanctKills || 0) > k0)) throw new Error('not counted as a sanctuary kill (sanctKills ' + D.stats.sanctKills + ')');
      return dt;
    };
    // 1: in and kept in: killed after WARN s, the countdown on his toast
    pw = a.pawn; putAt(a, inSpot); yield 1.2;
    if (!/ENEMY RESERVE: LEAVE \d/.test(textOf(a.slot, 'mv_toast_text'))) throw new Error('no sanctuary toast: "' + textOf(a.slot, 'mv_toast_text') + '"');
    const d1 = 1.2 + (yield* death('the sanctuary kill', Q.WARN - 1.2 - 0.3, Q.WARN - 1.2 + 0.4));
    yield until(() => a.pawn !== pw && alive(a) && P(a).deployed, 'the redeploy', redeployWait() + 30);
    if (P(a).sanctT !== Q.WARN) throw new Error('the count after the kill is ' + P(a).sanctT);
    // 2: 3 s in, 5 s out, back in: the rest (WARN - 3), not a fresh WARN
    pw = a.pawn; putAt(a, inSpot);
    yield* stay(inSpot, 3, '3 s in the sanctuary');
    putAt(a, outSpot); yield* stay(outSpot, 5, '5 s outside');
    const left = P(a).sanctT;
    if (!(left > Q.WARN - 3 - 0.4 && left < Q.WARN - 3 + 0.4)) throw new Error('5 s outside: the count is ' + left + ' (want about ' + (Q.WARN - 3) + ')');
    putAt(a, inSpot);
    const d2s = yield* death('the kill on re-entry', Q.WARN - 3 - 0.4, Q.WARN - 3 + 0.5);
    yield until(() => a.pawn !== pw && alive(a) && P(a).deployed, 'the redeploy', redeployWait() + 30);
    // 3: 3 s in, RESET + 1 s out: a full WARN again
    pw = a.pawn; putAt(a, inSpot);
    yield* stay(inSpot, 3, '3 s in the sanctuary');
    putAt(a, outSpot); yield* stay(outSpot, Q.RESET + 1, (Q.RESET + 1) + ' s outside');
    if (P(a).sanctT !== Q.WARN) throw new Error((Q.RESET + 1) + ' s outside: the count is ' + P(a).sanctT + ' (want ' + Q.WARN + ')');
    putAt(a, inSpot);
    const d3 = yield* death('the kill after the reset', Q.WARN - 0.3, Q.WARN + 0.5);
    // his own side's sanctuary: nothing
    yield until(() => a.pawn !== pw && alive(a) && P(a).deployed, 'the redeploy', redeployWait() + 30);
    pw = a.pawn; const c2 = ring(2); putAt(a, at(c2.x + 30, c2.y)); yield* stay(at(c2.x + 30, c2.y), Q.WARN + 1, 'in his own spawn ring');
    hit('SS1 sanctuary: killed after ' + d1.toFixed(2) + ' s; 3 in + 5 out -> ' + d2s.toFixed(2) + ' s more; after ' + (Q.RESET + 1) + ' s out a full ' + d3.toFixed(2) + ' s; own ring safe');
  });
  piece('SS2 deploy cover', 4, function* () {
    yield after('SS1 sanctuary');
    const C = SS().COVER, b = yield* human(3); b.god = true;
    const e = () => need(enemyOf(3), 'an enemy');
    // base ring: BASE s, refused enemy damage, ended by leaving the base zone
    yield* redeploy(b, 'base');
    if (P(b).coverKind !== 'base' || !P(b).protectBase || !near(P(b).protectUntil - P(b).deployedAt, C.BASE, 0.05)) throw new Error('base cover ' + P(b).coverKind + ' ' + (P(b).protectUntil - P(b).deployedAt));
    b.god = false; b.pawn.TakeDamage({ damage: 40, damageTypes: DT.BULLET, attacker: e().pawn, weapon: rifle(e()) }); b.god = true;
    if (b.pawn.hp !== 100) throw new Error('hit inside the base cover');
    const cb = D.fn.ssBase(3), l0 = D.stats.coverLeft || 0;
    putAt(b, at(cb.x - cb.r - 250, cb.y)); yield 0.2;
    if (P(b).protectUntil !== 0 || !((D.stats.coverLeft || 0) > l0))      // (bots leave the base too: the counter is everyone's)
      throw new Error('the cover did not end outside the base zone (' + P(b).protectUntil + ', left ' + ((D.stats.coverLeft || 0) - l0) + ', at ' + Math.round(b.pawn.pos.x) + ',' + Math.round(b.pawn.pos.y) + ', t ' + (time - P(b).deployedAt).toFixed(2) + ')');
    // the timer: still on after the old 3 s, gone at BASE s
    yield* redeploy(b, 'base');
    const t0 = P(b).deployedAt;
    yield until(() => time >= t0 + C.BASE - 2, 'BASE - 2 s', C.BASE + 2);
    if (!(P(b).protectUntil > 0)) throw new Error('the base cover ended before ' + (C.BASE - 2) + ' s');
    yield until(() => time >= t0 + C.BASE + 0.2, 'BASE s', 4);
    if (P(b).protectUntil !== 0) throw new Error('the base cover outlived ' + C.BASE + ' s');
    // the first shot
    yield* redeploy(b, 'base');
    press(b, IN.ATTACK); yield 0.3;
    if (P(b).protectUntil !== 0) throw new Error('the base cover survived his first shot');
    // a PILOT's (fake record: deploy's pilot branch is the flight pieces' business): ends on boarding; a flag spawn's: FLAG s
    const inBase = at(cb.x, cb.y), fk = { team: 3 };
    D.fn.ssCover(fk, 'pilot');
    if (!fk.protectPilot || !(fk.protectUntil > 0)) throw new Error('no pilot cover');
    D.fn.tickCover(fk, inBase); if (!(fk.protectUntil > 0)) throw new Error('the pilot cover ended on foot in base');
    fk.heli = {}; D.fn.tickCover(fk, inBase); if (fk.protectUntil !== 0) throw new Error('the pilot cover outlived boarding');
    const fl = { team: 3 }; D.fn.ssCover(fl, 'flag');
    if (fl.protectBase || fl.protectPilot || !(fl.protectUntil > 0)) throw new Error('flag cover ' + JSON.stringify(fl));
    const fd = fl.protectUntil - (time - 1 / 64);
    if (!(fd > C.FLAG - 0.1 && fd < C.FLAG + 0.1)) throw new Error('flag cover ' + fd.toFixed(2) + ' s');
    SS().COVER.ON = false; const off = { team: 3 }; D.fn.ssCover(off, 'base'); SS().COVER.ON = true;
    if (off.protectBase || !near(off.protectUntil - (time - 1 / 64), CONFIG.SPAWN_PROTECT, 0.1)) throw new Error('COVER off: ' + JSON.stringify(off));
    hit('SS2 cover: base ' + C.BASE + ' s (refused a hit, ended outside the base zone, by the timer, by a shot); pilot ends on boarding; flag ' + C.FLAG + ' s; off = SPAWN_PROTECT');
  });
  piece('SS3 base fall-off', 5, function* () {
    yield after('SS2 deploy cover');
    const a = yield* human(3), v = yield* human(2, [a]); a.god = true; v.god = true;
    const cb = D.fn.ssBase(3), ct = D.fn.ssBase(2), shoot = (attPos, vicPos) => {
      putAt(a, attPos); putAt(v, vicPos); P(v).protectUntil = 0; v.god = false; v.pawn.hp = 100;
      const f0 = D.stats.baseFalloff || 0;
      v.pawn.TakeDamage({ damage: 40, damageTypes: DT.BULLET, attacker: a.pawn, weapon: rifle(a) });
      v.god = true; const lost = 100 - v.pawn.hp; v.pawn.hp = 100;
      return { lost, n: (D.stats.baseFalloff || 0) - f0 };
    };
    const home = at(cb.x - 200, cb.y + 100);
    const r1 = shoot(home, at(home.x - 3600, home.y));            // from the base at 3,600 u: x 0.25
    const r2 = shoot(home, at(home.x - 1400, home.y));            // at 1,400: full
    const r3 = shoot(home, at(ct.x, ct.y + 200));                 // victim in his own base: full
    const r4 = shoot(at(home.x - 1500, home.y), at(home.x - 5100, home.y));  // shooter outside his base: full
    const far = D.fn.ssBase(3), r5 = shoot(at(far.x + far.r - 100, far.y), at(far.x - far.r + 100, far.y));   // (review) a raider across the base, 2,100 u: full
    if (r1.lost !== 10 || r1.n !== 1) throw new Error('3,600 u from the base: lost ' + r1.lost + ' (want 10)');
    if (r2.lost !== 40 || r2.n) throw new Error('1,400 u from the base: lost ' + r2.lost);
    if (r3.lost !== 40 || r3.n) throw new Error('victim in his own base: lost ' + r3.lost);
    if (r4.lost !== 40 || r4.n) throw new Error('shooter outside his base: lost ' + r4.lost);
    if (r5.lost !== 40 || r5.n) throw new Error('raider inside the shooter\'s base: lost ' + r5.lost);
    putAt(a, home); putAt(v, at(ct.x, ct.y));
    hit('SS3 fall-off: from base at 3,600 u ' + r1.lost + '/40, at 1,400 ' + r2.lost + ', victim at home ' + r3.lost + ', shooter in the field ' + r4.lost + ', raider in the base ' + r5.lost);
  });
  piece('SS4 no reward from base', 6, function* () {
    yield after('SS3 base fall-off');
    const a = yield* human(3); a.god = true; const cb = D.fn.ssBase(3), home = at(cb.x - 200, cb.y + 100);
    const kill = function* (dist) {
      yield until(() => enemyBot(3), 'an enemy bot deployed', 60);
      const v = enemyBot(3); v.stunt = curPiece.name; curPiece.actors.push(v);
      const pa = P(a); pa.msnTok = 0; pa.msnStreak = 0;
      putAt(a, home); putAt(v, at(home.x - dist, home.y)); P(v).protectUntil = 0; P(v).lastHit = null; v.god = false; v.pawn.hp = 100;      // (a shell that hit him 0.3 s before would get this kill)
      const b = { rq: pa.rq, merit: pa.merit, kills: pa.kills, streak: pa.msnStreak, tk: D.game.tickets[2], bk: D.stats.baseKills || 0 };
      v.pawn.TakeDamage({ damage: 500, damageTypes: DT.BULLET, attacker: a.pawn, weapon: rifle(a) });
      if (dist > 2500 && wantText(a, 'mv_toast_text') !== 'LONG SHOT FROM BASE - ' + (D.fn.armoryOpen() ? 'NO POINTS' : 'NO REWARD')) throw new Error('the toast of a base kill: "' + wantText(a, 'mv_toast_text') + '"');
      const r = { dead: v.pawn.hp <= 0, merit: pa.merit - b.merit, kills: pa.kills - b.kills, streak: pa.msnStreak - b.streak, tk: b.tk - D.game.tickets[2], bk: (D.stats.baseKills || 0) - b.bk };
      yield 0.1; r.rq = pa.rq - b.rq;                  // (the plugin's answer: the next frame)
      v.stunt = ''; return r;
    };
    const far = yield* kill(3000), close = yield* kill(2000);
    if (!far.dead || !close.dead) throw new Error('a 500 hit did not kill (' + far.dead + ' / ' + close.dead + ')');
    yield until(() => D.fn.armoryOpen(), 'the server\'s economy', 5);
    if (far.bk !== 1 || far.rq !== 0 || far.merit !== 0 || far.streak !== 0 || far.kills !== 1) throw new Error('base kill at 3,000 u: ' + JSON.stringify(far));
    if (far.tk !== CONFIG.CONQUEST.DEATH_COST) throw new Error('base kill at 3,000 u: the ticket ' + far.tk);
    if (close.bk !== 0 || !(close.rq > 0) || close.merit !== 1 || close.kills !== 1 || (CONFIG.ARTY.STREAK && CONFIG.ARTY.STREAK.ON && close.streak !== 1)) throw new Error('kill at 2,000 u: ' + JSON.stringify(close));
    hit('SS4 reward: from base at 3,000 u no points / merit / streak, ticket still lost; at 2,000 u +' + close.rq + ' points, merit, streak');
  });
  piece('SS5 no mission on a ring', 7, function* () {
    yield after('SS4 no reward from base');
    const a = yield* human(3); a.god = true; const pa = P(a), c2 = ring(2);
    if (!D.fn.nearEnemyReserve(3, at(c2.x + 650, c2.y)) || D.fn.nearEnemyReserve(3, at(c2.x + 750, c2.y)) || D.fn.nearEnemyReserve(2, at(c2.x, c2.y))) throw new Error('nearEnemyReserve wrong');
    const S = CONFIG.ARTY.STREAK && CONFIG.ARTY.STREAK.ON;
    pa.msnTok = 1; const n0 = D.stats.reserveRefused || 0;
    const r1 = D.fn.callMission(pa, at(c2.x + 650, c2.y));
    if (r1 || (D.stats.reserveRefused || 0) !== n0 + 1 || (S && pa.msnTok !== 1)) throw new Error('a mission 650 u from the T ring: ' + r1 + ', token ' + pa.msnTok);
    // (what the script wants on the screen now: 0.1 s later another toast, "UPGRADE READY", could have taken its place)
    if (wantText(a, 'mv_toast_text') !== 'TOO CLOSE') throw new Error('toast "' + wantText(a, 'mv_toast_text') + '"');
    const r2 = D.fn.callMission(pa, at(c2.x + 750, c2.y));
    if ((D.stats.reserveRefused || 0) !== n0 + 1) throw new Error('a mission 750 u from the T ring was refused as too close');
    hit('SS5 arty: 650 u from the ring refused (token kept), 750 u passed the check (' + (r2 ? 'accepted' : 'refused for range / guns: ' + textOf(a.slot, 'mv_toast_text')) + ')');
  });
  piece('SS6 B7 / B6 switched on', 8, function* () {
    yield after('SS5 no mission on a ring');
    if (SS().AA.ON || SS().FIELD.ON) throw new Error('B6 / B7 are meant to ship off');
    yield until(() => D.game.phase === 'battle', 'the battle', 60);
    const F0 = SS().FIELD; SS().FIELD = { ON: true, R: 1e6, EVERY: 1 }; const p0 = D.stats.fieldDeeds || 0, l0 = plugin.said.length;
    try { yield until(() => (D.stats.fieldDeeds || 0) > p0, 'a field deed', 6); yield 0.1; } finally { SS().FIELD = F0; }
    if (!plugin.said.slice(l0).some((l) => / earn field 0 100$/.test(l))) throw new Error('no earn field line');
    hit('SS6 B7 field deeds are reported when on (' + ((D.stats.fieldDeeds || 0) - p0) + ' in one pass)');
    const A0 = SS().AA; SS().AA = Object.assign({}, A0, { ON: true, R_ADD: 1e6, AGL: 1e6, AFTER: 0.5 }); const a0 = D.stats.baseAA || 0;
    try { yield until(() => (D.stats.baseAA || 0) > a0 || !D.helis[2].concat(D.helis[3]).some((h) => h.ent && !h.locked), 'base AA on a flying airframe', 150); } finally { SS().AA = A0; }
    if ((D.stats.baseAA || 0) > a0) hit('SS6 B6 base AA hurts an airframe when on (' + ((D.stats.baseAA || 0) - a0).toFixed(1) + ' hp)');
    else console.log('SS6: no airframe to try B6 on');
  });
  // (spawn review) SS7: the spawn shield (enemy shells / heli weapons harmless inside the own sanctuary disc, not outside it) and the
  // deploy cover ended by hurting an enemy (a bot reads no keys)
  piece('SS7 shield and cover by damage', 9, function* () {
    yield after('SS6 B7 / B6 switched on');
    const a = yield* human(3), v = yield* human(2, [a]); a.god = true; v.god = true;
    const c2 = ring(2), Q = SS().SANCT, cb = D.fn.ssBase(3);
    const shell = function* (spot, src) {
      putAt(a, at(cb.x, cb.y)); putAt(v, spot); P(v).protectUntil = 0; yield 0.1;
      putAt(v, spot); v.god = false; v.pawn.hp = 100; const s0 = D.stats.sanctShield || 0;
      for (const c of everyone()) if (c !== v && c !== a && d2(c.pawn.pos, spot) < 300) putAt(c, at(spot.x + 500, spot.y));      // (the shield's counter counts every man the shell reaches)
      D.fn.blast({ pos: { x: spot.x, y: spot.y, z: spot.z + 40 }, radius: 200, damage: 50, team: 3, slot: a.slot, fo: -1, src, quiet: true });
      v.god = true; const lost = 100 - v.pawn.hp; v.pawn.hp = 100;
      return { lost, n: (D.stats.sanctShield || 0) - s0 };
    };
    const inR = at(c2.x + 40, c2.y), outR = at(c2.x + Q.R[2] + 200, c2.y);
    const s1 = yield* shell(inR, 'arty'), s2 = yield* shell(inR, 'heligun'), s3 = yield* shell(outR, 'arty');
    if (s1.lost !== 0 || s1.n < 1)      // (n counts every man of his side the shell reached: a bot beside him made it 2)
       throw new Error('a shell in his own sanctuary: lost ' + s1.lost + ' (shield ' + s1.n + ')');
    if (s2.lost !== 0 || s2.n < 1) throw new Error('heli fire in his own sanctuary: lost ' + s2.lost);
    if (!(s3.lost > 0) || s3.n) throw new Error('a shell outside the sanctuary: lost ' + s3.lost + ' (shield ' + s3.n + ')');
    // a covered shooter who hurts an enemy loses his cover (bots too: the check is on the damage, not the key)
    putAt(a, at(cb.x, cb.y)); putAt(v, at(cb.x - 300, cb.y)); P(v).protectUntil = 0; yield 0.1;
    D.fn.ssCover(P(a), 'base'); const f0 = D.stats.coverFired || 0;
    v.god = false; v.pawn.TakeDamage({ damage: 20, damageTypes: DT.BULLET, attacker: a.pawn, weapon: rifle(a) }); v.god = true; v.pawn.hp = 100;
    if (P(a).protectUntil !== 0 || (D.stats.coverFired || 0) !== f0 + 1) throw new Error('the cover outlived a hit he dealt (' + P(a).protectUntil + ')');
    hit('SS7 shield: shell ' + s1.lost + ' / heli gun ' + s2.lost + ' inside his sanctuary, ' + s3.lost + ' outside; cover ended by a hit he dealt');
  });
}
// ------------------------------------------------------------------ (PT9, 22 Dec 2026) playtest 9 issues 1 and 3, the HUD copies, the particle gate
// node test/mock.mjs 20 240 scenario=pt9 humans=12: the mode config lands after OnActivate (modecfg: freeze 5, a warmup), a late
// freeze on a round, the clickable class menu (input capture, clicks during the freeze, released on the pick and at the deploy), the
// MOUSE1 fallback with a key tap inside one tick, the M249 on both sides, every human on one copy of 8, the particle gate.
if (SCEN === 'pt9') {
  const lobbyHuman = (team, not) => everyone().find((c) => !c.bot && c.team === team && !c.stunt && !(not || []).includes(c) && c.pawn.hp > 0 && P(c) && !P(c).deployed && P(c).role === 'infantry');
  const grab = (c) => { c.stunt = curPiece.name; c.q = []; c.hold = 0; curPiece.actors.push(c); return c; };
  piece('PT9 1a mode cfg after load', 4, function* () {
    if (stats.modeCfg !== 1) throw new Error('the mock did not apply the mode cfg');
    yield until(() => cvars.mp_freezetime === 0 && cvars.mp_team_intro_time === 0 && !warmup, 'the script to set mp_freezetime / mp_team_intro_time back and end the warmup', 6);
    if (!(D.stats.cvarFix >= 2)) throw new Error('cvarFix ' + D.stats.cvarFix);
    if (!(stats.endWarmup >= 1) || !(D.stats.warmupEnded >= 1)) throw new Error('the warmup was not ended (EndWarmup ' + (stats.endWarmup || 0) + ')');
    if (!stats.msgs.some((m) => /cvar mp_freezetime was 5/.test(m))) throw new Error('no console line for the cvar fix');
    for (const [k, v] of Object.entries({ mp_respawn_on_death_t: 1, mp_respawn_on_death_ct: 1, mp_roundtime: 21, mp_buytime: 0, mp_startmoney: 0, mp_free_armor: 0, mp_death_drop_gun: 0, mp_solid_teammates: 1, mp_respawnwavetime_t: 0, mp_timelimit: 45 })) if (cvars[k] !== v) throw new Error('after casual\'s config ' + k + ' is ' + cvars[k] + ', wanted ' + v);
    cvars.mp_timelimit = 30; yield 5; if (cvars.mp_timelimit !== 30) throw new Error('the server\'s own mp_timelimit was changed');
    hit('PT9 1a: a mode cfg after OnActivate (freeze 5, warmup) undone: cvars set again (' + D.stats.cvarFix + '), warmup ended');
  });
  piece('PT9 1b/1c freeze, click menu, fallback', 16, function* () {
    yield until(() => D.game.phase === 'battle', 'the first battle', 30);
    cvars.mp_freezetime = 14; restartAt = time + 0.05;                // a late mode cfg: the next round starts frozen (14 s: past the prep)
    yield until(() => frozenNow() && D.game.phase === 'prep', 'a frozen prep', 3);
    yield until(() => D.game.frozen, 'the script to see the freeze', 1);
    const a = grab(need(lobbyHuman(3), 'CT human in the briefing room')), b = grab(need(lobbyHuman(2), 'T human in the briefing room'));
    yield until(() => captured(a.slot) && captured(b.slot), 'the class menu cursor for both', 6);
    if (!shows(a.slot, 'mv_cls')) throw new Error('the class card is not up while the cursor is');
    if (!/CLICK/.test(textOf(a.slot, 'mv_cls_foot'))) throw new Error('the card footer does not say click: "' + textOf(a.slot, 'mv_cls_foot') + '"');
    if (frozenNow() && textOf(b.slot, 'mv_brief_l2') !== 'ROUND STARTING') throw new Error('frozen: the briefing card says "' + textOf(b.slot, 'mv_brief_l2') + '"');
    // a click during the freeze picks the class and gives the keys back
    const want = ['sniper', 'support', 'rifleman'].find((c) => c !== P(a).cls && D.fn.classFree(P(a), c));
    const btn = 'mv_cls_b' + (CONFIG.GAME.CLASS_ORDER.indexOf(want) + 1);
    if (!frozenNow()) throw new Error('the freeze ended before the click');
    if (!click(a, btn)) throw new Error('the click on ' + btn + ' was not delivered');
    yield 0.1;
    if (P(a).cls !== want) throw new Error('a click on ' + btn + ' gave ' + P(a).cls + ', want ' + want);
    if (captured(a.slot)) throw new Error('the cursor stayed after the pick');
    // the deploy point is a button too; the PILOT line goes through the pilot gate (no seat: the class stays)
    // b: the fallback. His cursor goes (as on an older HUD), MOUSE1 does nothing while frozen, then a tap inside one tick picks
    D.fn.hudCapture(P(b), false); yield 0.1;
    if (captured(b.slot)) throw new Error('hudCapture(false) left the cursor');
    yield until(() => !frozenNow(), 'the freeze to end', 16);
    const left = D.game.phaseEnd - time;
    if (left < CONFIG.GAME.PICK_MIN - 0.2) throw new Error('the pick window after the freeze is ' + left.toFixed(1) + ' s (PICK_MIN ' + CONFIG.GAME.PICK_MIN + ')');
    if (!(D.game.prepExt > 0)) throw new Error('the prep was not pushed out');
    const c0 = P(b).cls;
    b.q.push({ k: 0, n: 1 }, { k: 0, n: 1, quick: IN.ATTACK }, { k: 0, n: 2 }); yield 0.15;
    if (P(b).cls === c0) throw new Error('a MOUSE1 tap inside one tick after the freeze did not change the class (' + c0 + ')');
    yield until(() => P(a).deployed && P(b).deployed, 'both deployed', 30);
    if (captured(a.slot) || captured(b.slot)) throw new Error('a cursor in the field');
    hit('PT9 1b/1c: frozen prep pushed out (' + D.game.prepExt.toFixed(1) + ' s, ' + left.toFixed(1) + ' s to pick after the freeze), a click during the freeze picked ' + want + ', cursor released; a one-tick MOUSE1 tap picked');
  });
  piece('PT9 3 M249 both sides', 60, function* () {
    if (CONFIG.KITS.mg.weapon[2] !== (CONFIG.OWN_GUNS.ON && CONFIG.OWN_GUNS.RPD ? 'weapon_negev' : 'weapon_m249') || CONFIG.KITS.mg.weapon[3] !== 'weapon_m249') throw new Error('KITS.mg ' + JSON.stringify(CONFIG.KITS.mg));
    // (25 Dec, 09_cfg_own_guns.js) what every text calls the guns
    { const O = CONFIG.OWN_GUNS, K = CONFIG.KITS, is = [2, 3].map((t) => ['rifle', 'ak', 'm4s', 'mg', 'scout', 'awp', 'smg'].map((k) => K[k].name[t]).concat(CONFIG.PISTOL_NAME[t]).join('/')).join(' '),
        want = !O.ON ? 'GALIL AR/AK-47/AK-47/M249/SSG 08/AWP/MAC-10/TT-33 FAMAS/M4A4/M4A1-S/M249/SSG 08/AWP/MP5-SD/M1911A1' : 'TYPE 56/AKM/AKM/' + (O.RPD ? 'RPD' : 'M60') + '/' + (O.BOLT ? 'MOSIN PU/' + (sided() ? 'VZ. 54' : 'M40') : 'SSG 08/AWP') + (O.SMG ? '/THOMPSON' : '/MAC-10') + '/TYPE 54 M14/M16A1/XM177E2/M60/' + (O.BOLT ? (sided() ? 'MODEL 70' : 'MOSIN PU') + '/M40' : 'SSG 08/AWP') + (O.SMG ? '/SWEDISH K' : '/MP5-SD') + '/M1911A1', B = CONFIG.BULLET_VS_HELI;
      if (is !== want) throw new Error('names: ' + is); if (K.rifle.weapon[3] !== (O.ON ? 'weapon_sg556' : 'weapon_famas') || B[K.rifle.weapon[3]] !== B.weapon_famas || B[K.mg.weapon[2]] !== B.weapon_m249) throw new Error('the M14\'s slot: ' + K.rifle.weapon[3]);
      if (K.smg.weapon[2] !== (O.ON && O.SMG ? 'weapon_ump45' : 'weapon_mac10') || K.smg.weapon[3] !== 'weapon_mp5sd' || !(B[K.smg.weapon[2]] === B.weapon_mac10 && B[K.smg.weapon[3]] === B.weapon_mac10)) throw new Error('the medics\' guns: ' + JSON.stringify(K.smg) + ' ' + B[K.smg.weapon[2]]);
      const w = CONFIG.KIT_WORDS || {}, on = O.ON && O.SMG ? 'smg' : undefined; if (w.thompson !== on || w.swedishk !== on) throw new Error('!thompson / !swedishk: ' + w.thompson + ' ' + w.swedishk); }
    for (const team of [2, 3]) {
      yield until(() => humans(team).some((c) => !c.stunt && c.pawn.hp > 0 && P(c) && P(c).deployed && !P(c).heli && P(c).mount < 0 && !P(c).board), 'a deployed human of ' + team, 60);
      const c = grab(humans(team).find((x) => !x.stunt && x.pawn.hp > 0 && P(x) && P(x).deployed && !P(x).heli && P(x).mount < 0 && !P(x).board));
      say(c, '!class support'); yield 0.3;
      if (!D.fn.classLine(P(c), 'support').includes(CONFIG.KITS.mg.name[team])) throw new Error('the SUPPORT card line: ' + D.fn.classLine(P(c), 'support')); if (!/M249|M60|RPD/.test(D.fn.classLine(P(c), 'support'))) throw new Error('the SUPPORT card line: ' + D.fn.classLine(P(c), 'support'));
      if (P(c).cls !== 'support' && P(c).clsNext !== 'support') { c.stunt = ''; continue; }
      c.pawn.hp = 0; die(c.pawn); yield 0.3;
      yield until(() => P(c).deployed && c.pawn.hp > 0, 'the SUPPORT redeployed', 40);
      if (P(c).cls === 'support' && (!c.pawn.FindWeapon(MGW[team]) || c.pawn.FindWeapon(MGW[team] === 'weapon_m249' ? 'weapon_negev' : 'weapon_m249'))) throw new Error('team ' + team + ' SUPPORT holds ' + c.pawn.weapons.map((w) => w.n).join(','));
      if (P(c).cls === 'support') hit('PT9 3: team ' + team + ' SUPPORT deploys with the M249');
    }
  });
  piece('PT9 B2 one copy a player', 90, function* () {
    if (D.hudCount !== HUDCOPIES) throw new Error('the script found ' + D.hudCount + ' layout copies, the map has ' + HUDCOPIES);
    for (const c of everyone()) if (!c.bot && slotLayout.has(c.slot)) { const want = (c.slot % HUDCOPIES) ? 'mv_hud_' + (c.slot % HUDCOPIES + 1) : 'mv_hud'; if (slotLayout.get(c.slot) !== want) throw new Error('slot ' + c.slot + ' on ' + slotLayout.get(c.slot) + ', want ' + want); }
    if (!(D.stats.hudPackMax > 0)) throw new Error('no pack estimate');
    if (!stats.msgs.some((m) => /HUD: \d+ layout copies/.test(m))) throw new Error('no copy count in the log');
    hit('PT9 B2: ' + HUDCOPIES + ' copies, every human on copy slot % ' + HUDCOPIES + ', script estimate ' + (D.stats.hudPackMax / 1024).toFixed(1) + ' KB');
  });
  piece('K3 rain gate: its own radius', 60, function* () {
    yield until(() => pieces.every((x) => x.name !== 'PT9 B4 particle gate' || x.done), 'the fog gate piece to finish', 120);
    const G = D.fxGate.list || [], rain = G.filter((x) => /^mv_rain_/.test(x.name)), far = G.find((x) => /^mv_atmos_fog_/.test(x.name));
    if (!rain.length || !far) throw new Error('the gate found ' + rain.length + ' rain columns');
    if (!rain.every((x) => x.R === CONFIG.FXGATE.NEAR.mv_rain_) || far.R !== CONFIG.FXGATE.RADIUS) throw new Error('radius rain ' + rain[0].R + ', fog ' + far.R);
    // over 3 s, in the open world with everybody moving: on or off as the nearest living human says (between the two radii: either)
    let n = 0;
    for (let k = 0; k < 6; k++) {
      const was = G.map((x) => x.on), dist = (x) => Math.min(...everyone().filter((c) => !c.bot && c.pawn.hp > 0).map((c) => Math.hypot(c.pawn.pos.x - x.pos.x, c.pawn.pos.y - x.pos.y))), d0 = rain.map(dist);
      yield 1.1; const d1 = rain.map(dist);
      rain.forEach((x, i) => { const lo = Math.min(d0[i], d1[i]), hi = Math.max(d0[i], d1[i]); if (lo > x.R + 400) { n++; if (x.on) throw new Error(x.name + ' runs with the nearest human ' + Math.round(lo) + ' u away'); } if (hi < x.R - CONFIG.FXGATE.HYST - 400) { n++; if (!x.on) throw new Error(x.name + ' is off with a human ' + Math.round(hi) + ' u away'); } });
    }
    if (!n) throw new Error('nothing to judge'); hit('K3: ' + rain.length + ' rain columns gated at ' + rain[0].R + ' u (' + n + ' checks)');
  });
  piece('PT9 B4 particle gate', 30, function* () {
    if (!D.fxGate.list || D.fxGate.list.length < 4) throw new Error('the gate found ' + (D.fxGate.list ? D.fxGate.list.length : 0) + ' emitters');
    // (gen 9 check) real entity lists name the banks mv_atmos_fog_mist_<n> / _eaves_<n> / _drips_<n> (tools/mv_atmos.py), with no _1; the
    // synthesised world (no fog entities in entities.json) keeps mv_atmos_fog_1. A gated mist bank first, then any gated fog emitter
    const fogNames = D.fxGate.list.map((x) => x.name || '').filter((n) => /^mv_atmos_fog_/.test(n) && world.has(n));
    const fogName = world.has('mv_atmos_fog_1') ? 'mv_atmos_fog_1' : (fogNames.find((n) => /^mv_atmos_fog_mist_/.test(n)) || fogNames[0]);
    if (!fogName) throw new Error('no gated mv_atmos_fog_* emitter (the gate found ' + D.fxGate.list.map((x) => x.name).join(',') + ')');
    const fog = world.get(fogName);
    yield until(() => everyone().every((c) => c.bot || !(c.pawn.hp > 0) || Math.hypot(c.pawn.pos.x - fog.pos.x, c.pawn.pos.y - fog.pos.y) > CONFIG.FXGATE.RADIUS) ? (fog.inputs.Stop || 0) > 0 : true, 'the fog bank stopped with nobody near', 20);
    yield until(() => everyone().some((c) => !c.bot && !c.stunt && c.pawn.hp > 0 && P(c) && P(c).deployed && !P(c).heli && P(c).mount < 0 && !P(c).board), 'a deployed human', 40);
    const c = grab(everyone().find((x) => !x.bot && !x.stunt && x.pawn.hp > 0 && P(x) && P(x).deployed && !P(x).heli && P(x).mount < 0 && !P(x).board)); c.god = true;
    const s0 = fog.inputs.Start || 0;
    putAt(c, fog.pos);
    yield until(() => (fog.inputs.Start || 0) > s0 || (D.fxGate.list.find((x) => x.name === fogName) || {}).on, 'the fog bank started with a human beside it', 4);
    hit('PT9 B4: the particle gate (' + fogName + ', ' + D.fxGate.list.length + ' emitters, ' + (D.stats.fxStops || 0) + ' stops, ' + (D.stats.fxStarts || 0) + ' starts)');
  });
}
// ---- mv-1.8: the single grenades of WarfareMode 1.3 (docs/WEAPONS.md). The plugin checks, charges and hands them out; here: what the script asks for and
// when, what he reads, and that no way through equip / stow loses or doubles one. humans=6; nobody else buys or holds one
if (SCEN === 'nades') {
  const L = plugin.said, PRICE = NADES.costs, CLS = { smoke: ['', '', 'weapon_smokegrenade', 'weapon_smokegrenade'], fire: ['', '', 'weapon_molotov', 'weapon_incgrenade'], frag: ['', '', 'weapon_hegrenade', 'weapon_hegrenade'] }, NADERE = /hegrenade|smokegrenade|molotov|incgrenade/;
  const after = (name) => until(() => pieces.every((x) => x.name !== name || x.done), 'set piece "' + name + '" to finish', 400);
  const toastOf = (c) => (P(c).toastUntil > time ? textOf(c.slot, 'mv_toast_text') : ''), chat = (c, text) => hooks.chat({ player: c, text, team: c.team }), promptOf = (c) => textOf(c.slot, 'mv_prompt_text');
  const held = (c) => c.pawn.weapons.filter((w) => NADERE.test(w.n)).map((w) => w.n.slice(7)).sort().join(' '), acc = (c) => plugin.acc(c.slot), drop = (c) => { c.pawn.weapons = c.pawn.weapons.filter((w) => !NADERE.test(w.n)); };
  const free1 = (team, not) => everyone().find((c) => !c.bot && c.team === team && c !== not && (!c.stunt || c.stunt === 'nades') && c.pawn.hp > 0 && P(c) && P(c).deployed && P(c).team === team && !P(c).heli && P(c).mount < 0 && !P(c).board && !isAir(P(c)));
  // a helicopter that takes him: one that is crashing, burnt out or down without its engine refuses everybody
  const flyable = (team, parked) => until(() => D.helis[team].some((x) => canBoard(x, parked)), 'a helicopter' + (parked ? ' on the pad' : ''), 90), canBoard = (x, parked) => x.ent && !x.engineOut && (x.state === 'parked' || (!parked && !['dead', 'crashing'].includes(x.state)));
  const heliOf = (team, parked) => D.helis[team].find((x) => canBoard(x, true)) || D.helis[team].find((x) => canBoard(x, parked));
  const board = (c, h, kind) => { const i = h.seats.findIndex((s) => s.kind === kind), who = ctls[h.seats[i].slot]; if (who && who !== c) D.fn.unseat(P(who), who.pawn, 'exit'); putAt(c, { x: h.pos.x + 150, y: h.pos.y, z: h.pos.z }); if (!D.fn.enterHeli(P(c), c.pawn, h, i)) throw new Error('he could not board as ' + kind); };
  const M = {};                                     // the two men, by side
  const ready = (c) => until(() => ctls[c.slot] === c && c.pawn.hp > 0 && P(c) && P(c).deployed && !D.game.over && D.game.phase === 'battle', 'him deployed', 60);
  const dead = (c) => { c.god = false; P(c).protectUntil = 0; c.pawn.hp = 0; die(c.pawn, undefined); }, rack = (c) => world.get('mv_kit_' + (c.team === 2 ? 't' : 'ct')).pos;
  // a new life on foot, with points and nothing sold a moment ago
  const fresh = function* (c, n) { const p0 = c.pawn; dead(c); yield until(() => c.pawn !== p0 && c.pawn.hp > 0, 'his next life', 20); c.god = true; yield ready(c); P(c).cls = 'rifleman'; putAt(c, baseSpot(c.team, 6)); P(c).aidAt = time; plugin.nadeSold.clear(); pts(c, n === undefined ? 30 : n); yield 0.2; };
  const pts = (c, n, quiet) => { P(c).reqTold = new Set([...CONFIG.UNLOCK_ORDER, 'nade']); plugin.setPoints(c.slot, n, quiet); };
  // !armory <word>: the toast he reads, `buy` lines sent, points paid (and then one grenade more in his hands, else none)
  const ask = function* (c, word, toast1, sent, paid) {
    const pr = P(c), n = L.length, p0 = acc(c).points, h0 = c.pawn.weapons.length; let seen = null; pr.toastUntil = 0; chat(c, '!armory ' + word);
    for (let i = 0; i < 10; i++) { if (toastOf(c) === toast1) seen = toast1; yield 1 / 64; }      // (another toast of the battle may take its place at once)
    const s = L.slice(n).filter((l) => l.startsWith(c.slot + ' buy ')), was = JSON.stringify([seen === null ? toastOf(c) : seen, s.length, p0 - acc(c).points, c.pawn.weapons.length - h0]), want = JSON.stringify([toast1, sent, paid || 0, paid ? 1 : 0]);
    if (was !== want) throw new Error('!armory ' + word + ': ' + was + ', wanted ' + want + ' (' + JSON.stringify(plugin.nadeNo) + ')');
    if (pr.rq !== acc(c).points || [...acc(c).nades].some((id) => !pr.unlocks.has(id)) || [...pr.unlocks].some((id) => PRICE[id] && !acc(c).nades.has(id))) throw new Error('the script\'s copy: ' + pr.rq + ' [' + [...pr.unlocks] + '], the plugin\'s ' + acc(c).points + ' [' + [...acc(c).nades] + ']');
  };
  const holds = (c, want, when) => { if (held(c) !== want) throw new Error(when + ': he holds "' + held(c) + '", not "' + want + '"'); };
  piece('nades: at the rack', 1, function* () {
    for (const team of [3, 2]) { yield until(() => D.game.phase === 'battle' && free1(team), 'a deployed human of team ' + team, 90); M[team] = free1(team); M[team].stunt = 'nades'; M[team].q = []; M[team].hold = 0; M[team].god = true; }
    yield* holdPiece('nades');
    for (const c of [M[3], M[2]]) {
      const pr = P(c), T1 = c.team === 2, all = T1 ? 6 : 7; yield* fresh(c); putAt(c, rack(c)); yield 0.3; yield arm(c);
      if (!pr.armory || promptOf(c) !== 'HOLD E  BUY ' + CONFIG.KITS.ak.name[T1 ? 2 : 3]) throw new Error('F at the rack: "' + promptOf(c) + '"');
      // the card has room for all of them (its tall plate), the chosen one lit
      const seen = [];
      for (let k = 0; k <= all; k++) { const l = D.fn.armoryLines(pr), on = l.filter((x) => x.startsWith('> ')); if (l.length !== all || on.length !== 1 || l.some((x, i) => textOf(c.slot, 'mv_info_l' + (i + 1)) !== x) || !shows(c.slot, 'mv_info', 'tall') || !shows(c.slot, 'mv_info', 'hl' + (l.indexOf(on[0]) + 1))) throw new Error('the card: ' + l.join(' | ')); seen.push(on[0].slice(2)); yield arm(c); }
      const want = (T1 ? ['RDG-2 SMOKE   5', 'MOLOTOV   8', 'RGD-5 FRAG   6'] : ['M18 SMOKE   5', 'AN-M14 INCENDIARY   8', 'M26 FRAG   6']).join('|');
      if (seen.slice(-4, -1).join('|') !== want || seen[all] !== seen[0] || new Set(seen).size !== all) throw new Error('stepping through the card: ' + seen.join('|'));
      const to = function* (id) { for (let k = 0; k < 9 && !D.fn.armoryLines(pr).some((x) => x.startsWith('> ') && x.includes(id)); k++) { yield arm(c); } };
      yield* to('FRAG'); let n = L.length; pr.toastUntil = 0; yield holdUse(c);
      if (toastOf(c) !== '+ FRAG' || pr.rq !== 24 || L.slice(n).filter((l) => / buy frag 6$/.test(l)).length !== 1) throw new Error('E on the frag: "' + toastOf(c) + '", ' + pr.rq); holds(c, 'hegrenade', 'bought at the rack');
      if (!D.fn.armoryLines(pr).some((x) => /^> .* FRAG   OWNED$/.test(x)) || promptOf(c) !== 'FRAG OWNED') throw new Error('the card after it: ' + D.fn.armoryLines(pr).join(' | ') + ' "' + promptOf(c) + '"');
      n = L.length; yield holdUse(c); if (toastOf(c) !== 'FRAG: ONE A LIFE' || pr.rq !== 24 || L.slice(n).some((l) => l.startsWith(c.slot + ' buy '))) throw new Error('E again: "' + toastOf(c) + '", ' + pr.rq);
      yield* ask(c, T1 ? 'molotov' : 'incendiary', '+ FIRE', 1, PRICE.fire); yield* ask(c, 'smoke', '2 GRENADES A LIFE', 1);
      // the racks keep them through every change of kit, and are no refill
      const both = T1 ? 'hegrenade molotov' : 'hegrenade incgrenade';
      for (const k of ['!mg', '!sniper', '!rifle']) { chat(c, k); yield 0.2; holds(c, both, k + ' at the rack'); }
      c.pawn.DestroyWeapon(c.pawn.FindWeapon('weapon_hegrenade')); chat(c, '!mg'); yield 0.2; chat(c, '!rifle'); yield 0.2; holds(c, both.split(' ')[1], 'the frag thrown, then another kit');
      for (const w of ['he', 'grenades', 'nades', 'frags']) yield* ask(c, w, 'FRAG: ONE A LIFE', 0);      // (the words of the old pouch)
      putAt(c, baseSpot(c.team, 6)); yield 0.3;
    }
    hit('nades: the card shows all its lines, the chosen one lit; E buys, the plugin hands it out; one of a kind, two a life; kept at a rack, no refill');
  });
  piece('nades: in the field and in a seat', 2, function* () {
    yield after('nades: at the rack'); yield* holdPiece('nades');
    for (const c of [M[2], M[3]]) {
      const pr = P(c), team = c.team, fire = CLS.fire[team].slice(7); yield* fresh(c); pr.toastUntil = 0; let n = L.length; for (const w of ['!smoke', '!fire', '!frag', '!nades']) chat(c, w); yield 0.2;
      if (toastOf(c) || L.slice(n).some((l) => l.startsWith(c.slot + ' buy ')) || held(c)) throw new Error('the script answered the plugin\'s own chat words: "' + toastOf(c) + '"');
      if (plugin.chat(c.slot, 'fire') !== 0) throw new Error('not sold in chat: ' + JSON.stringify(plugin.nadeNo)); yield 0.1; if (!pr.unlocks.has('fire') || pr.rq !== 30 - PRICE.fire) throw new Error('bought in chat, the script does not know: ' + pr.rq + ' [' + [...pr.unlocks] + ']');
      chat(c, '!armory'); yield until(() => textOf(c.slot, 'mv_info_foot') === 'RACK: HOLD E   !smoke  !fire  !frag', 'the card in the field with the chat words at its end', 1);
      yield* ask(c, 'smoke', '+ SMOKE', 1, PRICE.smoke); const both = [fire, 'smokegrenade'].sort().join(' ');
      // an emplaced gun, a rider's and a gunner's seat, and as a PILOT: nothing sold there, everything back on his feet
      const m = D.mounts.findIndex((x) => x.user < 0 && (!x.team || x.team === team)); if (m < 0) throw new Error('no free gun');
      putAt(c, D.mounts[m].seat ? D.mounts[m].seat.pos : D.mounts[m].pos); press(c, IN.USE); yield 0.5; if (pr.mount !== m) throw new Error('not on the gun'); holds(c, '', 'on the gun');
      yield* ask(c, 'frag', 'FRAG: ON FOOT ONLY', 0); if (plugin.chat(c.slot, 'frag') !== 8 || held(c)) throw new Error('sold in chat on the gun'); press(c, IN.USE); yield 0.5; holds(c, both, 'off the gun');
      // the plotting board
      for (let k = 0; k < 24 && !pr.board; k++) { const free = D.guns[team].filter((x) => x.seat && !(ctls[x.aimer] && !ctls[x.aimer].bot)), g = free[k % (free.length || 1)]; if (g) { g.disabledUntil = 0; g.graceUntil = 0; putAt(c, g.seat.pos); yield 0.2; press(c, IN.USE); } yield 0.3; }
      if (!pr.board) throw new Error('not at the plotting board: "' + promptOf(c) + '"'); holds(c, '', 'at the plotting board');
      yield* ask(c, 'frag', 'FRAG: ON FOOT ONLY', 0); if (plugin.chat(c.slot, 'frag') !== 8) throw new Error('sold in chat at the plotting board'); D.fn.unseat(pr, c.pawn, ''); yield 0.2; holds(c, both, 'away from the plotting board'); plugin.ops.clear();
      // the PILOT class taken from a seat of a helicopter on his pad: he deploys anew, in the same life, with what he bought
      for (const kind of ['rider', 'gunner']) {
        let h = null; yield until(() => (h = D.helis[team].find((x) => x.ent && x.state === 'parked' && !x.engineOut)), 'a helicopter on the pad', 90); const i = h.seats.findIndex((s) => s.kind === kind); if (i < 0) continue; const who = ctls[h.seats[i].slot]; if (who) D.fn.unseat(P(who), who.pawn, 'exit');      /* (the Apache has no riders) */ putAt(c, { x: h.pos.x + 150, y: h.pos.y, z: h.pos.z }); if (!D.fn.enterHeli(pr, c.pawn, h, i)) throw new Error('he could not board as ' + kind); yield 0.2;
        pr.seatLives = 2; pr.lastCombat = -99; chat(c, '!pilot'); yield 0.3; if (pr.cls !== 'pilot' || pr.heli || !pr.deployed) throw new Error('!pilot in the ' + kind + '\'s seat: "' + toastOf(c) + '", ' + pr.cls); holds(c, both, '!pilot in the ' + kind + '\'s seat');
        pr.seatLives = 0; pr.cls = 'rifleman'; for (const x of D.helis[team]) if (x.owner === c.slot) x.owner = -1;
      }
      yield flyable(team); const h = heliOf(team);
      for (const kind of ['rider', 'gunner', 'pilot']) {
        const i = h.seats.findIndex((s) => s.kind === kind); if (i < 0) continue; const who = ctls[h.seats[i].slot]; if (who) D.fn.unseat(P(who), who.pawn, 'exit');      /* (the Apache has no riders) */ const cls = pr.cls; if (kind === 'pilot') { pr.seatLives = 2; pr.cls = 'pilot'; for (const x of D.helis[team]) if (x.owner === c.slot) x.owner = -1; h.owner = c.slot; }
        putAt(c, { x: h.pos.x + 150, y: h.pos.y, z: h.pos.z }); if (!D.fn.enterHeli(pr, c.pawn, h, i)) throw new Error('he could not board as ' + kind); yield 0.2; holds(c, '', 'in the ' + kind + '\'s seat');
        yield* ask(c, 'frag', 'FRAG: ON FOOT ONLY', 0); if (plugin.chat(c.slot, 'frag') !== 8) throw new Error('sold in chat in the ' + kind + '\'s seat: ' + c.pawn.weapons.map((w) => w.n));
        D.fn.unseat(pr, c.pawn, 'exit'); yield 0.2; holds(c, both, 'out of the ' + kind + '\'s seat'); if (kind === 'pilot') { pr.seatLives = 0; pr.cls = cls; h.owner = -1; }
      }
      // a reload of the script while he sits: the grenades are in its memory alone
      if (team === 3) {
        putAt(c, D.mounts[m].seat ? D.mounts[m].seat.pos : D.mounts[m].pos); press(c, IN.USE); yield 0.5; if (pr.mount !== m) throw new Error('not on the gun again'); const n0 = cov['script reload'] || 0; reloadNow = true;
        yield until(() => (cov['script reload'] || 0) > n0, 'the reload', 5); yield ready(c); yield 0.2; holds(c, both, 'a script reload on the gun, deployed again'); if (!P(c).unlocks.has('smoke') || !P(c).unlocks.has('fire')) throw new Error('after the reload: [' + [...P(c).unlocks] + ']');
        // dead at the gun, and a reload while he waits in the briefing room: nothing of that life comes back
        putAt(c, D.mounts[m].seat ? D.mounts[m].seat.pos : D.mounts[m].pos); press(c, IN.USE); yield 0.5; if (P(c).mount !== m) throw new Error('not on the gun a third time'); const p0 = c.pawn, n1 = cov['script reload']; dead(c); yield until(() => c.pawn !== p0 && c.pawn.hp > 0, 'his next life', 20);
        c.god = true; P(c).deployAt = Math.max(P(c).deployAt, time + 4); yield 0.3; reloadNow = true; yield until(() => cov['script reload'] > n1, 'the second reload', 5); if (P(c) && P(c).deployed) throw new Error('deployed before the reload'); holds(c, '', 'a script reload in the briefing room after a death at a gun');
      }
    }
    hit('nades: bought in the field (chat too); a gun, the plotting board, a rider\'s, a gunner\'s and a PILOT\'s seat, the PILOT class taken in a seat and a script reload keep smoke, molotov and incendiary; nothing sold in a seat, nothing kept after a death in one');
  });
  piece('nades: refused', 3, function* () {
    yield after('nades: in the field and in a seat'); yield* holdPiece('nades'); const a = M[3], N1 = plugin.nadeNo, mates = () => everyone().filter((c) => c.bot && c.team === 3 && c.pawn.hp > 0 && P(c) && P(c).deployed && !P(c).aiRole && !P(c).heli && P(c).mount < 0 && !P(c).board); yield* fresh(a, 3);
    yield* ask(a, 'frag', 'FRAG: 6 POINTS', 0); pts(a, 30); pts(a, 2, true); P(a).rq = 30; yield* ask(a, 'frag', 'FRAG: 6 POINTS', 1);
    // he has one from somewhere else
    pts(a, 30); a.pawn.GiveNamedItem('weapon_smokegrenade'); yield* ask(a, 'smoke', 'SMOKE: YOU HAVE ONE', 1); drop(a);
    plugin.nadeSold.set('3 smoke', [time, time, time]); yield* ask(a, 'smoke', 'SMOKE: SIDE LIMIT', 1); plugin.nadeSold.clear();
    yield until(() => mates().length >= 1, 'one of his side', 60); const three = mates().slice(0, 1); plugin.nades.held.smoke = three.length; for (const c of three) { drop(c); c.god = true; c.pawn.GiveNamedItem('weapon_smokegrenade'); }
    const s0 = N1.side || 0; yield* ask(a, 'smoke', 'SMOKE: SIDE LIMIT', 1); if ((N1.side || 0) !== s0 + 1) throw new Error('not the side\'s hands: ' + JSON.stringify(N1)); for (const c of three) { drop(c); c.god = false; } plugin.nades.held.smoke = 3;
    plugin.nadeSpawn.set(a.slot, time - 0.2); yield* ask(a, 'smoke', 'NOT NOW', 1);
    const give = plugin.env.give; plugin.env.give = () => {}; yield 0.5; yield* ask(a, 'smoke', 'ARMORY BUSY', 1); plugin.env.give = give;
    plugin.ops.clear(); plugin.rules.costs = { smoke: -1 }; yield* ask(a, 'smoke', 'SMOKE: NOT SOLD HERE', 1); plugin.sendCosts(); yield 0.1; if (D.fn.armoryLines(P(a)).some((l) => /SMOKE/.test(l))) throw new Error('on the card although it is not sold'); yield* ask(a, 'smoke', 'SMOKE: NOT SOLD HERE', 0);
    plugin.rules.costs = { smoke: 0 }; plugin.sendCosts(); yield 0.1; chat(a, '!armory smoke'); yield 0.15; if (P(a).rq !== 30 || !a.pawn.FindWeapon('weapon_smokegrenade')) throw new Error('a free one: ' + P(a).rq); plugin.rules.costs = {}; plugin.sendCosts(); yield 0.1; plugin.ops.clear();
    // dead, and in the briefing room: not asked for, not on the card, no prompt
    const p0 = a.pawn; dead(a); yield 0.1; yield* ask(a, 'frag', 'FRAG: ALIVE ONLY', 0); if (plugin.chat(a.slot, 'frag') !== 8) throw new Error('sold in chat to a dead man');
    yield until(() => a.pawn !== p0 && a.pawn.hp > 0, 'his next life', 20); a.god = true; P(a).deployAt = Math.max(P(a).deployAt, time + 4); pts(a, 6); yield 0.8;
    yield* ask(a, 'frag', 'FRAG: BATTLE ONLY', 0); if (/ARMORY/.test(shows(a.slot, 'mv_prompt') ? promptOf(a) : '') || D.fn.armoryLines(P(a)).some((l) => /SMOKE|INCENDIARY|FRAG/.test(l))) throw new Error('grenades in the briefing room: "' + promptOf(a) + '" ' + D.fn.armoryLines(P(a)).join(' | '));
    // chat is the plugin's: with his spawn weapons in hand it sells there too, but not in the first half second. That one deploys with him, any other goes
    a.pawn.GiveNamedItem('weapon_knife', true); a.pawn.GiveNamedItem('weapon_hkp2000', true); a.pawn.GiveNamedItem('weapon_hegrenade'); plugin.nadeSpawn.set(a.slot, time - 0.2); if (plugin.chat(a.slot, 'smoke') !== 8) throw new Error('sold in the first half second'); yield 0.5;
    if (plugin.chat(a.slot, 'smoke') !== 0) throw new Error('not sold in the briefing room: ' + JSON.stringify(N1)); yield ready(a); yield 0.2; holds(a, 'smokegrenade', 'deployed with the smoke he bought and a frag he did not');
    hit('nades: refused with a word of its own: points, one from elsewhere, the side\'s minute and hands, too early, not arrived, not sold, dead, briefing room; nothing charged');
  });
  piece('nades: a life ends', 4, function* () {
    yield after('nades: refused'); yield* holdPiece('nades'); let a = M[3]; const t = M[2];
    // what he bought ends with his death; killed with it (thrown or not) he is worth a bounty, in the next life not
    yield* fresh(a); yield* fresh(t); yield* ask(a, 'frag', '+ FRAG', 1, 6); drop(a);
    const kill = () => { const n = L.length; a.god = false; P(a).protectUntil = 0; closeIn(a, t); a.pawn.TakeDamage({ damage: 500, damageTypes: DT.BULLET, attacker: t.pawn, weapon: new Weapon('weapon_galilar', t.pawn) }); return L.slice(n).filter((l) => l.startsWith(t.slot + ' earn ')).map((l) => l.split(' ')[2]).join(' '); };
    let d = kill(); if (d !== 'kill bounty') throw new Error('killed with a bought grenade: ' + d); if (P(a).unlocks.has('frag') || P(a).rq !== 24) throw new Error('after his death: [' + [...P(a).unlocks] + '] ' + P(a).rq);
    let p0 = a.pawn; yield until(() => a.pawn !== p0 && a.pawn.hp > 0, 'his next life', 20); yield ready(a); holds(a, '', 'the next life'); d = kill(); if (d !== 'kill') throw new Error('killed without one: ' + d);
    p0 = a.pawn; yield until(() => a.pawn !== p0 && a.pawn.hp > 0, 'his next life', 20); a.god = true; yield ready(a); putAt(a, baseSpot(3, 6)); yield 0.2; yield* ask(a, 'frag', '+ FRAG', 1, 6);
    // he leaves and comes back: the money is gone, the flag too
    a.sid = plugin.idOf(a); const id = a.sid, slot = a.slot, had = acc(a).points; hooks.disc({ playerSlot: slot }); a.pawn.valid = false; ctls[slot] = undefined; yield 1; a = M[3] = addPlayer(false, slot); a.sid = id; a.stunt = 'nades'; a.team = 3; a.god = true; yield 0.5;
    if (P(a).rq !== had || P(a).unlocks.has('frag')) throw new Error('back with ' + P(a).rq + ' [' + [...P(a).unlocks] + ']'); yield ready(a); putAt(a, baseSpot(3, 6)); P(a).toastUntil = 0; pts(a, 30); yield 0.2; yield* ask(a, 'frag', '+ FRAG', 1, 6);
    // the plugin reloaded: it has forgotten the purchase, his hands have not
    plugin.reload(true); yield 0.5; pts(a, 20); yield 0.1; if (P(a).unlocks.size) throw new Error('kept over the reload: ' + [...P(a).unlocks]); yield* ask(a, 'frag', 'FRAG: YOU HAVE ONE', 1); yield flyable(3); const h = heliOf(3);
    { P(a).seatLives = 2; P(a).cls = 'pilot'; h.owner = a.slot; putAt(a, { x: h.pos.x + 150, y: h.pos.y, z: h.pos.z }); const who = ctls[h.seats[0].slot]; if (who) D.fn.unseat(P(who), who.pawn, 'exit'); if (!D.fn.enterHeli(P(a), a.pawn, h, 0)) throw new Error('no pilot seat'); yield 0.2; D.fn.unseat(P(a), a.pawn, 'exit'); yield 0.2; holds(a, 'hegrenade', 'a PILOT, after a reload of the plugin'); P(a).seatLives = 0; P(a).cls = 'rifleman'; h.owner = -1; putAt(a, baseSpot(3, 6)); yield 0.2; }
    drop(a); yield* ask(a, 'frag', '+ FRAG', 1, 6);
    // the other side: nothing comes along, and its own minute counts
    plugin.nadeSold.set('2 fire', [time, time, time]); dead(a); a.team = 2; yield until(() => ctls[a.slot] === a && a.pawn.hp > 0 && P(a).team === 2 && P(a).deployed, 'him on the other side', 40); a.god = true; putAt(a, baseSpot(2, 7)); P(a).cls = 'rifleman'; pts(a, 30); yield 0.2; holds(a, '', 'the other side');
    plugin.nadeSold.set('2 fire', [time, time, time]); yield* ask(a, 'fire', 'FIRE: SIDE LIMIT', 1); plugin.nadeSold.clear(); yield* ask(a, 'fire', '+ FIRE', 1, 8); holds(a, 'molotov', 'the NVA\'s fire');
    // a new round (CS2 leaves the living what they hold): the flag ends, the grenade does not go into the new round
    roundHolders.delete(curPiece); const r0 = D.stats.rounds; for (const x of [2, 3]) D.game.tickets[x] = 5; D.game.tickets[3] = 0; yield until(() => D.game.over, 'the round over', 20); if (a.pawn.hp <= 0 || !P(a).deployed) throw new Error('not alive at the end of the round');
    yield* ask(a, 'smoke', 'SMOKE: BATTLE ONLY', 0); yield until(() => D.stats.rounds > r0, 'the next round', 60); yield 0.3; if (P(a).unlocks.size || acc(a).nades.size) throw new Error('into the new round: ' + [...P(a).unlocks]); if (!a.pawn.FindWeapon('weapon_molotov')) a.pawn.GiveNamedItem('weapon_molotov');
    yield ready(a); yield 0.2; holds(a, '', 'deployed in the new round');
    hit('nades: death (a bounty for his killer, thrown or not), a rejoin, a plugin reload, the other side, a new round: the flag ends, the money is gone, no grenade comes along');
  });
  piece('nades: ready once a round', 5, function* () {
    yield after('nades: a life ends'); yield* holdPiece('nades'); const t = M[2], pr = P(t), told = function* (n) { plugin.setPoints(t.slot, n); pr.toastUntil = 0; for (let i = 0; i < 10; i++) { yield 0.125; if (/^UPGRADE READY/.test(toastOf(t))) return 1; } return 0; };
    yield* fresh(t, 0); pr.reqTold = new Set(); const got = []; for (const n of [4, 5, 4, 5, 8, 15, 15]) got.push(yield* told(n)); if (got.join('') !== '0100010') throw new Error('UPGRADE READY at 4 5 4 5 8 15 15 points: ' + got.join(' '));
    plugin.acc(t.slot).unlocks.add('rifle'); if (yield* told(5)) throw new Error('told again with the rifle his'); yield* ask(t, 'smoke', '+ SMOKE', 1, 5); if (yield* told(5)) throw new Error('told again for the next kind');
    hit('nades: UPGRADE READY once a round for all three, and still for the rifle');
  });
  piece('nades: out of a seat', 6, function* () {
    yield after('nades: ready once a round'); yield* holdPiece('nades'); const c = M[2], medi = () => c.pawn.weapons.filter((w) => w.n === 'weapon_healthshot').length;
    // CS2 may show a given grenade a tick late: two steps in one tick, each of which takes everything and gives it back, lose nothing
    yield* fresh(c); yield* ask(c, 'smoke', '+ SMOKE', 1, PRICE.smoke); yield* ask(c, 'fire', '+ FIRE', 1, PRICE.fire); if (!medi()) c.pawn.GiveNamedItem('weapon_healthshot'); const pr = P(c), pw = c.pawn, both = 'molotov smokegrenade';
    const late = { FindWeapon(n) { const w = this.weapons.find((x) => x.n === n); return w && w.given === time && (NADERE.test(n) || n === 'weapon_healthshot') ? undefined : w; }, GiveNamedItem(n, dep) { Pawn.prototype.GiveNamedItem.call(this, n, dep); this.weapons.find((x) => x.n === n).given = time; } }; Object.assign(pw, late);
    const all = function* (when) { yield 0.3; if (c.pawn !== pw) throw new Error('another body'); holds(c, both, when + ', shown a tick late'); if (medi() !== 1) throw new Error(when + ', shown a tick late: ' + medi() + ' medi-shots'); };
    yield flyable(2, true); let h = heliOf(2, true); board(c, h, 'rider'); yield 0.2; board(c, h, 'gunner'); yield 0.2; holds(c, '', 'in the gunner\'s seat'); D.fn.unseat(pr, pw, 'exit'); yield* all('from the rider\'s to the gunner\'s seat and out');
    const m = D.mounts.findIndex((x) => x.user < 0 && (!x.team || x.team === 2)), sit = function* () { putAt(c, D.mounts[m].seat ? D.mounts[m].seat.pos : D.mounts[m].pos); press(c, IN.USE); yield 0.5; if (pr.mount !== m) throw new Error('not on the gun'); };
    yield* sit(); D.fn.unseat(pr, pw, ''); D.fn.setKit(pr, pw, 'mg'); yield* all('from a gun to another kit'); yield* sit(); yield flyable(2, true); h = heliOf(2, true); board(c, h, 'rider'); yield 0.2; D.fn.unseat(pr, pw, 'exit'); yield* all('from a gun into a helicopter and out');
    for (const k of Object.keys(late)) delete pw[k];
    // his side changed while he lives (a server's team tool): from a seat as on foot, what he bought is in his hands and deploys with him
    for (const kind of ['rider', 'gunner', '']) {
      const to = 5 - c.team; if (kind) { yield flyable(c.team); if (!heliOf(c.team).seats.some((q) => q.kind === kind)) { if (kind === 'rider' && to === 2) { c.team = to; yield 0.3; yield ready(c); yield 0.2; } continue; } board(c, heliOf(c.team), kind); yield 0.2; holds(c, '', 'in the ' + kind + '\'s seat'); }
      c.team = to; yield 0.3; if (c.pawn !== pw || pw.hp <= 0) throw new Error('not alive on the other side'); holds(c, both, 'the side changed ' + (kind ? 'in the ' + kind + '\'s seat' : 'on foot')); yield ready(c); yield 0.2; if (c.pawn !== pw) throw new Error('another body'); holds(c, both, 'deployed on the other side, changed ' + (kind || 'on foot'));
    }
    hit('nades: seat to seat, gun to kit and gun to seat in one tick, each grenade shown a tick late: all kept, the medi-shot too; a side changed alive in a seat or on foot keeps what he bought');
  });
}
// The plugin is silent until piece 'the server comes'. Points and unlocks are its ledger's: pts() and own() set them there, its s1 shows them.
// node test/mock.mjs 20 200 scenario=ownguns humans=10 case=none|own|cs2|late|next     (mv-2.5) the server's switch "own guns or CS2's own": g1.1 / g1.0, WarfareMode docs/CONTRACT.md section 21
// the rifles that differ by side are on (CONFIG.OWN_GUNS.SIDES and their models loaded)
function sided() { const O = CONFIG.OWN_GUNS; return O.ON && O.BOLT && O.SIDES && opt.looks !== '0'; }
// node test/mock.mjs 20 200 scenario=sides humans=12 sides=1    (mv-2.6) a sniper rifle for each side: every way to a gun, a picked-up one, names and words by side, the swap for g1.0
if (SCEN === 'sides') piece('sniper rifles by side', 0, function* () {
  const R = { scout: { 2: ['class/weapon_ssg08', 'MOSIN PU'], 3: ['models/weapons/mv/m70/m70.vmdl', 'MODEL 70'] }, awp: { 2: ['models/weapons/mv/vz54/vz54.vmdl', 'VZ. 54'], 3: ['class/weapon_awp', 'M40'] } };
  const gun = (c) => c.pawn.weapons.find((w) => w.n === 'weapon_ssg08' || w.n === 'weapon_awp'), is = (c, kit, what) => { const w = gun(c), [m, n] = R[kit][c.team]; if (!w || w.n !== CONFIG.KITS[kit].weapon[c.team] || w.model !== m || CONFIG.KITS[kit].name[c.team] !== n) throw new Error(what + ', team ' + c.team + ': ' + (w ? w.n + ' ' + w.model : 'no rifle but ' + c.pawn.weapons.map((q) => q.n) + ', kit ' + P(c).kit + '/' + P(c).kitNext + ' cls ' + P(c).cls + ' role ' + P(c).role + ' seat ' + !!P(c).heli) + ', ' + CONFIG.KITS[kit].name[c.team]); };
  CONFIG.GAME.CLASSES.sniper.max = CONFIG.KITS.scout.max = CONFIG.KITS.awp.max = 40; plugin.limits = {}; yield until(() => D.srv.on, 'the plugin', 5);
  for (const team of [2, 3]) {
    const can = (c) => !c.stunt && c.pawn.hp > 0 && P(c) && P(c).deployed && P(c).role === 'infantry' && P(c).cls !== 'pilot' && !P(c).heli && P(c).mount < 0 && !P(c).board; yield until(() => humans(team).some(can), 'a man of team ' + team, 90);
    const a = humans(team).find(can), p = P(a), F = D.fn; a.stunt = curPiece.name; a.q = []; a.hold = 0; curPiece.actors.push(a); a.god = true; yield 0.1;
    const issue = function* (cls, kit, what) { say(a, '!class ' + cls); yield 0.2; if (kit === 'awp') p.kitNext = 'awp'; a.pawn.hp = 0; a.god = false; die(a.pawn); yield 0.3; yield until(() => p.deployed && a.pawn.hp > 0, 'him in the field again', 60); a.god = true; yield 0.1; is(a, kit, what); };
    yield* issue('sniper', 'scout', 'deploy'); if (!F.classLine(p, 'sniper').includes(R.scout[team][1])) throw new Error('the card: ' + F.classLine(p, 'sniper'));
    const eq = gun(a); a.pawn.weapons = []; D.fn.equip(p, a.pawn, false); is(a, 'scout', 'given back (seat, briefing)'); if (gun(a) === eq) throw new Error('the same gun');
    plugin.setPoints(a.slot, 40); yield 0.2; const L = F.armoryLines(p); if (!L.some((l) => l.includes(R.awp[team][1])) || L.some((l) => l.includes(R.awp[5 - team][1]))) throw new Error('the armory: ' + L);
    p.kitNext = ''; p.toastUntil = 0; say(a, team === 2 ? '!armory vz54' : '!armory m40'); yield 0.4; if (!p.unlocks.has('awp')) throw new Error('the word for the bought rifle sold nothing: ' + textOf(a.slot, 'mv_toast_text')); if (textOf(a.slot, 'mv_toast_text').includes(R.awp[5 - team][1])) throw new Error('the message: ' + textOf(a.slot, 'mv_toast_text'));
    yield* issue('sniper', 'awp', 'the bought one');
    // the other side's rifle from the ground: it stays what it is, nobody touches it
    const x = new Weapon('weapon_ssg08', a.pawn); x.model = R.scout[5 - team][0]; x.found = true; x.given = -1; a.pawn.weapons = a.pawn.weapons.filter((w) => w !== gun(a)); a.pawn.weapons.push(x); a.pawn.active = x; yield 3; if (!a.pawn.weapons.includes(x) || x.model !== R.scout[5 - team][0]) throw new Error('the found rifle changed');
    hooks.cheats.mv_skin('3'); a.stunt = ''; hit('sides: team ' + team);
  }
  yield 20; const bad = everyone().filter((c) => c.pawn.hp > 0 && P(c) && P(c).deployed).flatMap((c) => c.pawn.weapons.filter((w) => !w.found && ['weapon_ssg08', 'weapon_awp'].includes(w.n) && w.model !== (w.n === 'weapon_ssg08' ? R.scout : R.awp)[c.team][0])); if (bad.length) throw new Error(bad.length + ' wrong rifles, bots too');
  if (everyone().some((c) => c.pawn.weapons.some((w) => w.n === 'weapon_ak47')) && CONFIG.KITS.ak.name[2] !== 'AKM') throw new Error('AKM');
  const h = humans(2).find((c) => c.pawn.hp > 0 && P(c) && P(c).deployed && P(c).role === 'infantry' && !P(c).stowed && P(c).cls !== 'pilot'); if (h) { const p = P(h); D.fn.applyClass(p, 'sniper'); p.unlocks.add('awp'); p.kit = 'awp'; D.fn.equip(p, h.pawn, true); is(h, 'awp', 'before g1.0'); plugin.send('g1.0'); yield 0.1; const w = gun(h); if (!w || w.model !== 'class/weapon_awp' || CONFIG.KITS.awp.name[2] !== 'AWP' || CONFIG.KITS.scout.name[3] !== 'SSG 08' || CONFIG.UNLOCKS.awp.bySide) throw new Error('g1.0: ' + (w && w.model) + ' ' + CONFIG.KITS.awp.name[2]); hit('sides: g1.0'); }
});
if (SCEN === 'ownguns') piece('own guns: ' + opt.case, 0, function* () {
  const C = opt.case, OURS = ['weapon_sg556', 'weapon_ump45'], CS2 = ['weapon_famas', 'weapon_mac10'], said = (t) => stats.msgs.filter((m) => m.includes(t)).length;
  const foot = () => everyone().filter((c) => !c.gone && c.pawn.hp > 0 && P(c) && P(c).deployed && !P(c).stowed), has = (c, l) => c.pawn.weapons.some((w) => l.includes(w.n)), n = (l) => foot().filter((c) => has(c, l)).length;
  let on = true;
  const look = (what) => { const K = CONFIG.KITS, sd = sided(), names = [K.rifle.name[3], K.rifle.name[2], K.ak.name[2], K.ak.name[3], K.m4s.name[3], K.mg.name[2], K.awp.name[2], K.awp.name[3], K.scout.name[2], K.scout.name[3], K.smg.name[2], K.smg.name[3], CONFIG.PISTOL_NAME[2], CONFIG.UNLOCKS.awp.label, K.awp.label].join('/');
    if (CONFIG.OWN_GUNS.ON !== on || names !== (on ? 'M14/TYPE 56/AKM/M16A1/XM177E2/RPD/' + (sd ? 'VZ. 54' : 'M40') + '/M40/MOSIN PU/' + (sd ? 'MODEL 70' : 'MOSIN PU') + '/THOMPSON/SWEDISH K/TYPE 54/M40/M40' : 'FAMAS/GALIL AR/AK-47/M4A4/M4A1-S/M249/AWP/AWP/SSG 08/SSG 08/MAC-10/MP5-SD/TT-33/AWP/AWP')) throw new Error(what + ': ' + names);
    if ([K.rifle.weapon[3], K.mg.weapon[2], K.smg.weapon[2]].join() !== (on ? 'weapon_sg556,weapon_negev,weapon_ump45' : 'weapon_famas,weapon_m249,weapon_mac10')) throw new Error(what + ': the classes');
    const B = CONFIG.BULLET_VS_HELI; if (on !== ('weapon_sg556' in B) || on !== ('weapon_ump45' in B) || B.weapon_negev !== 3) throw new Error(what + ': BULLET_VS_HELI');
    for (const c of foot()) if (has(c, on ? CS2 : [...OURS, 'weapon_negev'])) throw new Error(what + ': slot ' + c.slot + ' holds ' + c.pawn.weapons.map((w) => w.n));
    // every sniper rifle in a hand is his own side's (a picked-up one is marked), on the ground it stays what it was
    for (const c of foot()) for (const w of c.pawn.weapons) if ((w.n === 'weapon_ssg08' || w.n === 'weapon_awp') && !w.found) { const t = P(c).team, m = sd && { weapon_ssg08: { 3: '/m70.vmdl' }, weapon_awp: { 2: '/vz54.vmdl' } }[w.n][t];
      if (m ? !w.model.endsWith(m) : w.model !== 'class/' + w.n) throw new Error(what + ': slot ' + c.slot + ' of team ' + t + ' has ' + w.n + ' as ' + w.model); stats['rifle ' + t + w.n] = 1; }
    for (const c of everyone()) if (!c.bot && P(c)) { const l = D.fn.classLine(P(c), 'rifleman'), w = (on ? ['TYPE 56', 'M14'] : ['GALIL AR', 'FAMAS'])[P(c).team - 2]; if (w && P(c).cls !== 'rifleman' && !l.includes(w)) throw new Error(what + ': the card says ' + l); } };
  const words = (what) => { const a = foot().find((c) => !c.bot && P(c).role === 'infantry' && P(c).cls === 'rifleman' && P(c).team === 3); if (!a) return; const p = P(a), t0 = textOf(a.slot, 'mv_toast_text') || '';
    p.kitNext = 'x'; p.toastUntil = 0; say(a, '!thompson'); const known = p.kitNext !== 'x' || p.toastUntil > time; p.kitNext = ''; if (known !== on) throw new Error(what + ': !thompson ' + known); };
  const watch = function* (what, secs) { for (let k = 0; k < secs * 4; k++) { look(what); yield 0.25; } };
  const reload = function* (what) { reloadNow = true; yield 0.3; look(what + ', a script reload'); yield until(() => foot().length > 4, 'men in the field again', 60); look(what + ', deployed after the reload'); };
  if (C === 'cs2') {
    yield until(() => D.srv.on && said("server bridge: CS2's own guns"), 'the answer', 3); on = false; if (foot().length) throw new Error('men were in the field before the answer'); if (D.stats.gunsSwapped) throw new Error('somebody had to swap');
    look('g1.0'); yield until(() => n(CS2) > 1 && foot().some((c) => !c.bot && P(c).cls === 'rifleman' && P(c).team === 3), 'FAMAS men', 90); yield* watch('g1.0', 20); words('g1.0');
    plugin.sendOn(); yield 0.3; look('g1.0 twice'); if (said("server bridge: CS2's own guns") !== 1) throw new Error('decided twice'); plugin.guns = '1'; plugin.sendOn(); yield 0.3; look('g1.1 after g1.0'); if (!said('g1.1 now')) throw new Error('the change was not logged');
    yield* reload('g1.0'); plugin.sendOn(); yield 0.3; look('g1.1 after the reload'); plugin.mute = true; D.srv.pend.set('x', { kind: 'ping', slot: -1, at: -99 }); yield until(() => !D.srv.on, 'the plugin lost', 10); look('the plugin lost');
    hooks.cheats.mv_skin('2'); if (everyone().some((c) => c.pawn.weapons.some((w) => w.skin !== undefined))) throw new Error('a skin on a CS2 gun');
    D.game.tickets[2] = 0; yield until(() => D.game.rounds > 0 && D.game.phase === 'battle' && !D.game.over, 'the next round', 90); yield until(() => n(CS2) > 1, 'FAMAS men in round 2', 60); look('round 2'); hit('own guns: g1.0');
  } else if (C === 'late') {      // the answer comes in the field: everybody on foot gets CS2's gun for it, nades, launcher and seats stay
    yield until(() => n(OURS) > 3 && foot().some((c) => !c.bot), 'men with our guns', 90); look('before'); words('before'); const L = foot().map((c) => [c, has(c, [...OURS, 'weapon_negev']), c.pawn.weapons.map((w) => w.n)]);
    for (const x of ['2', '', 'x', '01', '-0']) plugin.send('g1.' + x); plugin.send('g1'); yield 0.3; look('junk'); const m0 = L.filter(([c, o]) => o).length;
    plugin.send('g1.0'); yield 0.1; on = false; look('late'); if (!(D.stats.gunsSwapped > 2)) throw new Error('swapped ' + D.stats.gunsSwapped + ' of ' + m0);
    for (const [c, o, w] of L) if (!o && c.pawn.hp > 0 && P(c).deployed && !P(c).stowed && c.pawn.weapons.map((x) => x.n).join() !== w.join()) stats.owgMoved = (stats.owgMoved || 0) + 1;
    words('late'); yield* watch('late', 60); plugin.send('g1.0'); plugin.send('g1.1'); yield 0.3; look('late, again'); yield* reload('late'); hit('own guns: g1.0 in the field (' + D.stats.gunsSwapped + ' swapped)');
  } else if (C === 'next') {
    yield until(() => n(OURS) > 1, 'men with our guns', 90); D.game.tickets[2] = 0; yield until(() => D.game.rounds > 0 && D.game.phase === 'battle' && !D.game.over, 'the next round', 90); look('round 2');
    plugin.send('g1.0'); yield 0.3; look('g1.0 in round 2'); if (!said('after the first round')) throw new Error('not logged'); plugin.send('g1.0'); yield 0.3; look('again'); yield* reload('round 2'); plugin.send('g1.0'); yield 0.3; look('after the reload'); hit('own guns: g1.0 too late');
  } else {      // own = g1.1; none = a plugin without the line, or (plugin=...) none at all
    yield until(() => n(OURS) > 1, 'men with our guns', 90); yield* watch(C, 20); words(C); if (said('server bridge: the map') !== (C === 'own' ? 1 : 0)) throw new Error('the log');
    if (C === 'own') { plugin.send('g1.0'); yield 0.3; look('g1.0 after g1.1'); if (!said('g1.0 now')) throw new Error('not logged'); } yield* reload(C); if (C === 'own') { plugin.send('g1.0'); yield 0.3; look('g1.0 after the reload'); } hit('own guns: ' + C);
  }
});
if (SCEN === 'weapons') {
  // (mv-2.5) the test command for the skins: the held gun of the first living human, only our own guns, never beside the server plugin
  piece('mv_skin', 20, function* () {
    const cmd = hooks.cheats && hooks.cheats.mv_skin; if (!cmd) throw new Error('no console command mv_skin');
    const men = () => everyone().filter((c) => !c.bot && !c.gone && c.pawn.hp > 0); yield until(() => men().length, 'a living human', 60); yield 0.1;
    const L = men().map((c) => [c.pawn, c.pawn.active]), was = D.srv.on, pw = L[0][0], g = new Weapon('weapon_m4a1', pw), k = new Weapon('weapon_nova', pw), hold = (w) => { for (const [p] of L) p.active = w; };
    try {
      hold(g); D.srv.on = true; cmd('2'); if (g.skin !== undefined) throw new Error('mv_skin works beside the plugin');
      D.srv.on = false; for (const [a, n] of [['2', 2], ['mv_skin 1', 1], ['"0"', 0], ['3', 3], ['0', 0], ['4', 0], ['', 0], ['12', 0]]) { cmd(a); if (g.skin !== (CONFIG.OWN_GUNS.ON ? n : undefined)) throw new Error('mv_skin ' + a + ' gives ' + g.skin); }
      hold(k); cmd('1'); if (k.skin !== undefined) throw new Error('a stock gun got a skin'); hold(null); cmd('1');
    } finally { D.srv.on = was; for (const [p, w] of L) p.active = w; }
  });
  plugin.mute = true;
  const pts = (c, n) => plugin.setPoints(c.slot, n), own = (c, ids) => { plugin.acc(c.slot).unlocks = new Set(ids); plugin.state(c.slot, 0, 'test'); };
  const without = (c, id) => own(c, [...plugin.acc(c.slot).unlocks].filter((x) => x !== id));
  // his deeds since line n, as "kill bounty"
  const deeds = (c, n) => plugin.said.slice(n).filter((l) => l.startsWith(c.slot + ' earn ')).map((l) => l.split(' ')[2]).join(' ');
  const grab = (c) => { c.stunt = curPiece.name; c.q = []; c.hold = 0; curPiece.actors.push(c); return c; };
  const after = (name) => until(() => pieces.every((x) => x.name !== name || x.done), 'set piece "' + name + '" to finish', 400);
  const onFootInf = (c) => { const q = P(c); return !!q && q.deployed && q.role === 'infantry' && !q.heli && q.mount < 0 && !q.board && c.pawn.hp > 0; };
  // (fix pass 16 Dec: with waves and the team-switch piece a side can be left with only aircrew humans; one on foot, out of any
  // helicopter, is made an infantryman too, after the others)
  const anyHuman = (team, not) => {
    const ok = (c) => !c.bot && c.team === team && !c.stunt && c !== not && c.pawn.hp > 0 && P(c) && P(c).deployed && !P(c).heli;
    return everyone().find((c) => ok(c) && !isAir(P(c))) || everyone().find((c) => ok(c) && P(c).mount < 0 && !P(c).board);
  };
  function* infantryman(team, not) {
    yield until(() => anyHuman(team, not), 'a deployed human of team ' + team, 90);
    const a = grab(anyHuman(team, not)); a.god = true;
    if (P(a).heli || P(a).mount >= 0 || P(a).board) { press(a, IN.USE); yield 0.5; }
    putAt(a, baseSpot(team)); yield 0.1;
    if (P(a).role !== 'infantry' || P(a).cls === 'pilot') { say(a, '!infantry'); yield 0.5; }
    for (let k = 0; ; k++) {
      if (onFootInf(a)) return a;
      if (k > 80) throw new Error('human ' + a.slot + ' is not on foot as infantry (role ' + P(a).role + ')');
      if (k % 20 === 10) { putAt(a, baseSpot(team)); say(a, '!infantry'); }
      yield 0.25;
    }
  }
  const enemyBot = (team) => everyone().find((c) => c.bot && c.team === other(team) && c.pawn.hp > 0 && P(c) && P(c).deployed && !P(c).aiRole && !P(c).heli);
  const rack = (team) => world.get('mv_kit_' + (team === 2 ? 't' : 'ct')).pos;
  const hasW = (c, cls) => !!c.pawn.FindWeapon(cls);
  const box = {};                                  // the man who buys the sniper rifle, followed through pieces 2-4
  function* same() {
    const a = need(box.a && ctls[box.a.slot] === box.a ? box.a : null, 'the sniper of piece 2'); grab(a); a.god = true;
    yield until(() => onFootInf(a), 'the sniper on foot', 40);
    return a;
  }
  // (0) overhaul 6, S2: the starting loadouts (Galil AR / FAMAS for the rifleman, the SSG 08 for the sniper), with no server economy: no points
  // in the class tag, F at a rack opens nothing, every armory word gets the one line
  piece('S2 starting loadouts', 8, function* () {
    for (const team of [3, 2]) {
      const a = yield* infantryman(team);
      putAt(a, rack(team)); yield 0.2; say(a, '!rifle'); yield 0.3;
      if (P(a).kit !== 'rifle' || !hasW(a, CONFIG.KITS.rifle.weapon[team])) throw new Error('team ' + team + ' rifleman starts without the ' + CONFIG.KITS.rifle.name[team] + ' (kit ' + P(a).kit + ')');
      if (hasW(a, 'weapon_ak47') || hasW(a, 'weapon_m4a1') || hasW(a, 'weapon_m4a1_silencer')) throw new Error('team ' + team + ' starts with the upgrade rifle');
      say(a, '!sniper'); yield 0.3;
      if (P(a).kit === 'scout') { if (!hasW(a, 'weapon_ssg08') || hasW(a, 'weapon_awp')) throw new Error('team ' + team + ' sniper kit is not the SSG 08 alone'); }
      else if (!/SNIPER/.test(textOf(a.slot, 'mv_toast_text'))) throw new Error('!sniper gave kit ' + P(a).kit + ' and toast "' + textOf(a.slot, 'mv_toast_text') + '"');
      say(a, '!awp'); yield 0.3;
      if (P(a).kit === 'awp' || hasW(a, 'weapon_awp')) throw new Error('an AWP with no armory');
      say(a, '!rifle'); yield 0.3;
      for (const w of ['!armory', '!armory rifle', '!ak', '!m4', '!m4s', '!awp']) {      // (!buy, !req and !upgrades may be a server plugin's: no answer, scenario=armory)
        P(a).toastUntil = 0; say(a, w); yield 0.1; const said = P(a).toastUntil > time ? textOf(a.slot, 'mv_toast_text') : '';
        if (said !== 'NO ARMORY HERE' || P(a).kit !== 'rifle' || P(a).infoUntil > time) throw new Error(w + ' with no armory: "' + said + '", kit ' + P(a).kit);
      }
      yield arm(a); P(a).statusAt = 0; yield 0.4;
      if (P(a).armory || /ARMORY|BUY/.test(textOf(a.slot, 'mv_prompt_text')) || !/^E {2}/.test(textOf(a.slot, 'mv_prompt_text'))) throw new Error('F at the rack with no armory: "' + textOf(a.slot, 'mv_prompt_text') + '"');
      if (/PTS|REQ/.test(textOf(a.slot, 'mv_st_role')) || !D.fn.classMenuLines(P(a)).some((l) => /^ +PILOT .* {2}CAP A FLAG$/.test(l))) throw new Error('points with no armory: "' + textOf(a.slot, 'mv_st_role') + '" ' + D.fn.classMenuLines(P(a)).join(' | '));
      release(curPiece);
    }
    if (plugin.said.some((l) => !/ hello /.test(l))) throw new Error('lines although nobody answered: ' + plugin.said.find((l) => !/ hello /.test(l)));
    hit('S2 loadouts: Galil AR / FAMAS, SSG 08; with no plugin no points, no card, no prompt, one line for every armory word');
  });
  piece('the server comes', 9, function* () {
    yield after('S2 starting loadouts');
    plugin.mute = false; plugin.sendOn(); yield 0.5; if (!D.fn.armoryOpen()) throw new Error('the armory did not open');
    const a = yield* infantryman(3); pts(a, 7); P(a).statusAt = 0; yield 0.4;
    if (!/  7 PTS$/.test(textOf(a.slot, 'mv_st_role'))) throw new Error('the class tag does not end in the points: "' + textOf(a.slot, 'mv_st_role') + '"');
    hit('the server came: the armory is open, its points at the end of the class tag');
  });
  // (1) earning, at the server's rates: a kill, an assist (30+ damage, someone else's kill), the bounty on a man carrying an upgrade
  piece('points for a kill, an assist and a bounty', 15, function* () {
    yield after('the server comes');
    const a = yield* infantryman(3), b = yield* infantryman(3, a);
    yield until(() => enemyBot(3), 'an enemy bot deployed', 60);
    const v = enemyBot(3); P(v).protectUntil = 0;
    pts(a, 0); pts(b, 0); let n = plugin.said.length;
    closeIn(v, a); v.pawn.TakeDamage({ damage: 40, damageTypes: DT.BULLET, attacker: b.pawn, weapon: new Weapon(RIFLEW[3], b.pawn) });
    yield 0.2;
    closeIn(v, a); v.pawn.TakeDamage({ damage: 500, damageTypes: DT.BULLET, attacker: a.pawn, weapon: new Weapon(RIFLEW[3], a.pawn) });
    yield 0.2;
    const ga = P(a).rq, gb = P(b).rq;
    if (deeds(a, n) !== 'kill' || ga !== RATES.kill) throw new Error('the killer: ' + deeds(a, n) + ', ' + ga + ' points (want ' + RATES.kill + ')');
    if (deeds(b, n) !== 'assist' || gb !== RATES.assist) throw new Error('the man who did 40 damage: ' + deeds(b, n) + ', ' + gb + ' points, not the assist ' + RATES.assist);
    // the bounty: the next victim carries a grenade he bought
    yield until(() => enemyBot(3), 'an enemy bot deployed', 60);
    const w = enemyBot(3); P(w).protectUntil = 0;
    pts(a, 0); n = plugin.said.length; closeIn(w, a); P(w).unlocks.add('smoke'); w.pawn.TakeDamage({ damage: 500, damageTypes: DT.BULLET, attacker: a.pawn }); P(w).unlocks.clear();
    yield 0.2;
    if (deeds(a, n) !== 'kill bounty' || P(a).rq !== RATES.kill + RATES.bounty) throw new Error('killing a man with an upgrade: ' + deeds(a, n) + ', ' + P(a).rq + ' points, not kill + bounty');
    // never above the server's cap, and the map shows what it says, not a sum of its own
    pts(a, plugin.cap - 1); D.fn.reqEarn(P(a), 'capture'); if (P(a).rq !== plugin.cap - 1) throw new Error('a balance predicted: ' + P(a).rq); yield 0.1; if (P(a).rq !== plugin.cap) throw new Error('the cap: ' + P(a).rq);
    // overhaul 4 (item 10): no REQ row; the first time an upgrade is affordable, one toast says so (once per upgrade per round)
    if ([...contract.keys()].some((id) => /^mv_req/.test(id))) throw new Error('the REQ row is still in the HUD contract');
    const cheap = Math.min(...CONFIG.UNLOCK_ORDER.filter((id) => !P(a).unlocks.has(id)).map((id) => COSTS[id]));
    pts(a, cheap); P(a).toastUntil = 0; if (P(a).reqTold) P(a).reqTold.clear();
    let told = '';
    for (let i = 0; i < 12 && !told; i++) { yield 0.125; if (/UPGRADE READY/.test(textOf(a.slot, 'mv_toast_text')) && shows(a.slot, 'mv_toast')) told = textOf(a.slot, 'mv_toast_text'); }
    if (!told) throw new Error('no "UPGRADE READY" toast at ' + cheap + ' points ("' + textOf(a.slot, 'mv_toast_text') + '")');
    P(a).toastUntil = 0; yield 1;
    if (/UPGRADE READY/.test(textOf(a.slot, 'mv_toast_text')) && shows(a.slot, 'mv_toast')) throw new Error('"UPGRADE READY" repeated');
    hit('points: kill ' + ga + ', assist ' + gb + ', bounty, the cap, one "' + told + '" toast, no HUD row');
  });
  // (2) spending at the rack: F opens the armory card, F steps to the AWP, E buys it; the AWP is in his hands (he is a SNIPER now)
  piece('armory at the rack: F and E', 25, function* () {
    yield after('points for a kill, an assist and a bounty');
    const team = 3, a = yield* infantryman(team); box.a = a;
    putAt(a, rack(team)); yield 0.3;
    // overhaul 4 (item 10): "F  ARMORY" at a rack only while something is affordable
    pts(a, 0); yield 0.3;
    if (/ARMORY/.test(textOf(a.slot, 'mv_prompt_text'))) throw new Error('"F  ARMORY" with nothing affordable ("' + textOf(a.slot, 'mv_prompt_text') + '")');
    pts(a, 45); yield 0.3;
    if (textOf(a.slot, 'mv_prompt_text') !== 'HOLD E  ARMORY') throw new Error('the rack prompt with 45 points reads "' + textOf(a.slot, 'mv_prompt_text') + '"');
    hit('o4: HOLD E ARMORY only when affordable');
    yield arm(a);
    if (!/^ARMORY +45 POINTS$/.test(textOf(a.slot, 'mv_info_title'))) throw new Error('the armory card title "' + textOf(a.slot, 'mv_info_title') + '"');
    if (!shows(a.slot, 'mv_info')) throw new Error('F at the rack showed no armory card');
    // (S2) the US card: RIFLE M4A4, RIFLE M4A1-S, PILOT, AWP, then the grenades, with their prices
    const lines = D.fn.armoryLines(P(a));
    if (lines.length !== 7 || !lines[0].endsWith(' ' + CONFIG.KITS.ak.name[3] + '   15') || !lines[1].endsWith(' ' + CONFIG.KITS.m4s.name[3] + '   15') || !/ PILOT SEAT   18$/.test(lines[2]) || !lines[3].endsWith(' ' + CONFIG.KITS.awp.name[3] + '   21')) throw new Error('the US armory card: ' + lines.join(' | '));
    const want = 3;
    for (let k = 0; k < 8 && P(a).armSel !== want; k++) { yield arm(a); }
    if (P(a).armSel !== want) throw new Error('F did not step through the card');
    if (!textOf(a.slot, 'mv_prompt_text').includes('BUY ' + CONFIG.KITS.awp.name[3])) throw new Error('prompt "' + textOf(a.slot, 'mv_prompt_text') + '"');
    yield holdUse(a);
    if (!P(a).unlocks.has('awp') || P(a).kit !== 'awp') throw new Error('E did not buy the AWP (kit ' + P(a).kit + ', points ' + P(a).rq + ')');
    if (!hasW(a, 'weapon_awp')) throw new Error('no weapon_awp in his hands');
    if (P(a).cls !== 'sniper') throw new Error('the AWP did not make him a SNIPER (' + P(a).cls + ')');
    if (P(a).rq !== 45 - COSTS.awp) throw new Error('points after the purchase ' + P(a).rq);
    // too poor for the next one: refused, nothing taken
    pts(a, 3); const n0 = D.stats.reqDenied;
    for (let k = 0; k < 8 && P(a).armSel !== 0; k++) { yield arm(a); }
    yield holdUse(a);
    if (P(a).unlocks.has('rifle') || D.stats.reqDenied <= n0) throw new Error('a rifle for 3 points');
    // walking off closes the card; E at the rack cycles kits again (and never to a kit not bought)
    putAt(a, baseSpot(team, 6)); yield 0.3;
    if (P(a).armory) throw new Error('the armory card stayed open away from the rack');
    hit('armory: F card (5 US lines), F steps, E buys the AWP (SNIPER), refused when short, closes away from the rack');
  });
  // (3) chat: !armory <id> away from a rack (issued at the next deploy / rack); the AWP comes back after a death, a grenade does not
  piece('chat purchase and a death', 40, function* () {
    yield after('armory at the rack: F and E');
    const team = 3, a = yield* same();
    const q = P(a); if (!q.unlocks.has('awp')) throw new Error('lost the AWP unlock between pieces');
    putAt(a, rack(team)); yield 0.2; say(a, '!sniper'); yield 0.3;           // (!sniper = the AWP once bought)
    if (q.kit !== 'awp') throw new Error('!sniper at the rack gave kit ' + q.kit);
    putAt(a, baseSpot(team, 8)); yield 0.2;
    pts(a, 8); say(a, '!armory pouch'); yield 0.3;
    if (!q.unlocks.has('frag') || q.rq !== 8 - COSTS.frag || !hasW(a, 'weapon_hegrenade')) throw new Error('!armory pouch did not buy the frag (points ' + q.rq + ')');
    say(a, '!buy rifle'); yield 0.3;
    if (q.unlocks.has('rifle')) throw new Error('a rifle for ' + q.rq + ' points by chat');
    say(a, '!armory'); yield 0.3;
    if (!/ARMORY/.test(textOf(a.slot, 'mv_info_title'))) throw new Error('!armory showed no card');
    say(a, '!req'); yield 0.2;          // (overhaul 4 integration: the balance he holds now; a point award in the 0.8 s since the buy is no fault)
    if (!new RegExp('^' + q.rq + ' POINTS$').test(textOf(a.slot, 'mv_toast_text'))) throw new Error('!req toast "' + textOf(a.slot, 'mv_toast_text') + '"');
    // he dies and deploys again: the upgrades are still his
    a.god = false; P(a).protectUntil = 0;
    const e = enemyBot(team) || everyone().find((c) => c.team === other(team) && c.pawn.hp > 0);
    a.pawn.TakeDamage({ damage: 500, damageTypes: DT.BULLET, attacker: e ? e.pawn : undefined });
    a.god = true;
    yield until(() => ctls[a.slot] === a && a.pawn.hp > 0 && onFootInf(a), 'him deployed again', 40);
    if (!q.unlocks.has('awp') || q.unlocks.has('frag')) throw new Error('the unlocks did not survive his death');
    if (q.kit !== 'awp' || !hasW(a, 'weapon_awp')) throw new Error('redeployed without the AWP (kit ' + q.kit + ', next ' + q.kitNext + ', class ' + q.cls + ', role ' + q.role + ')');
    if (hasW(a, 'weapon_hegrenade')) throw new Error('a frag at the deploy');
    // a seat and back: the grenade he had thrown is not given again, the one he had not comes back
    pts(a, 20); say(a, '!armory frag'); say(a, '!armory smoke'); yield 0.2; say(a, '!armory smoke'); yield 0.3; if (!hasW(a, 'weapon_smokegrenade')) throw new Error('no smoke'); a.pawn.DestroyWeapon(a.pawn.FindWeapon('weapon_hegrenade'));
    const m = D.mounts.findIndex((x) => x.user < 0 && (!x.team || x.team === team));
    if (m >= 0) {
      putAt(a, D.mounts[m].seat ? D.mounts[m].seat.pos : D.mounts[m].pos); press(a, IN.USE); yield 0.5;
      if (P(a).mount === m) { press(a, IN.USE); yield 0.5;
        if (hasW(a, 'weapon_hegrenade')) throw new Error('leaving the gun refilled the frag he had thrown');
        if (!hasW(a, 'weapon_smokegrenade')) throw new Error('leaving the gun lost the smoke he still had'); }
    }
    hit('chat purchase away from the rack, upgrades kept through a death, the frag not, no refill from a seat');
  });
  // (4) team switch: the unlock is side-neutral: the AWP is the same; the rifle unlock gives the NVA's AK-47
  piece('team switch keeps the unlocks', 60, function* () {
    yield after('chat purchase and a death');
    const a = yield* same();
    const rq = P(a).rq;
    a.pawn.hp = 0; die(a.pawn, undefined); a.team = 2;
    yield until(() => ctls[a.slot] === a && a.pawn.hp > 0 && P(a) && P(a).team === 2 && P(a).deployed, 'him deployed as T', 40);
    if (!P(a).unlocks.has('awp') || P(a).rq !== rq) throw new Error('the team switch lost his unlocks or points (points ' + P(a).rq + ')');
    if (P(a).role !== 'infantry') { putAt(a, baseSpot(2)); say(a, '!infantry'); yield 0.5; }
    putAt(a, rack(2)); yield 0.2; say(a, '!awp'); yield 0.3;
    if (P(a).kit !== 'awp' || !hasW(a, 'weapon_awp')) throw new Error('!awp as T did not give the AWP (kit ' + P(a).kit + ')');
    hit('team switch: unlocks and points kept, the AWP on the other side');
  });
  // (5) disconnect and rejoin: the server knows him by his account: points and unlocks come back; a stranger in the slot gets nothing; after
  // the server's keep time he starts again
  piece('disconnect and rejoin', 80, function* () {
    yield after('team switch keeps the unlocks');
    const team = 3, a = yield* infantryman(team);
    a.sid = 'steam_weapons'; plugin.join(a.slot, a.sid); own(a, [...P(a).unlocks, 'rifle']); pts(a, 20); yield 0.1;
    const slot = a.slot, had = P(a).rq;      // (20, or more: something he did a moment ago may have paid)
    hooks.disc({ playerSlot: slot }); a.pawn.valid = false; ctls[slot] = undefined; release(curPiece);
    yield 2;
    const rb0 = JSON.stringify(D.stats.reqBy);
    const n = addPlayer(false, slot); n.sid = 'steam_other';
    yield 1;
    if (P(n) && (P(n).rq || P(n).unlocks.size)) throw new Error('a stranger in his slot got his points (' + P(n).rq + ') reqBy ' + rb0 + ' -> ' + JSON.stringify(D.stats.reqBy));
    hooks.disc({ playerSlot: slot }); n.pawn.valid = false; ctls[slot] = undefined;
    yield 1;
    let b = addPlayer(false, slot); b.sid = 'steam_weapons';
    yield 1;
    if (!P(b) || P(b).rq !== had || !P(b).unlocks.has('rifle')) throw new Error('rejoined with ' + (P(b) ? P(b).rq + ' points, unlocks ' + [...P(b).unlocks].join(',') : 'no record'));
    plugin.rules.keep = 2; hooks.disc({ playerSlot: slot }); b.pawn.valid = false; ctls[slot] = undefined; yield 3;
    b = addPlayer(false, slot); b.sid = 'steam_weapons'; yield 1; plugin.rules.keep = 0;
    if (!P(b) || P(b).rq || P(b).unlocks.size) throw new Error('after the keep time he still has ' + P(b).rq + ' [' + [...P(b).unlocks] + ']');
    own(b, ['rifle']);
    hit('disconnect and rejoin: 20 points and the rifle back by his account, gone after the server\'s keep time');
  });
  // (6) a script reload in the tools: points and unlocks come again from the server, the US rifle pick is carried
  piece('script reload: points from the server', 95, function* () {
    yield after('disconnect and rejoin');
    const c = need(everyone().find((x) => !x.bot && P(x) && P(x).unlocks.has('rifle')), 'the rifle man');
    pts(c, 23); P(c).rifleAlt = true; const n0 = cov['script reload'] || 0;
    reloadNow = true;
    yield until(() => (cov['script reload'] || 0) > n0, 'the reload', 5);
    yield 0.2;
    if (!P(c) || P(c).rq !== 23 || !P(c).unlocks.has('rifle') || !P(c).rifleAlt) throw new Error('after the reload: ' + (P(c) ? P(c).rq + ' points, ' + [...P(c).unlocks].join(',') + ' alt ' + P(c).rifleAlt : 'no record'));
    hit('script reload: points and unlocks back from the server, the M4A1-S pick carried');
  });
  // (6b) S2: the rifle upgrade (15): the US player picks the M4A4 or the M4A1-S (one unlock, two lines); the NVA gets the AK-47
  piece('S2 rifle upgrade: M4A4 or M4A1-S, AK-47', 100, function* () {
    yield after('script reload: points from the server');
    for (const t of [2, 3]) D.game.tickets[t] = Math.max(D.game.tickets[t], 300);      // (27 Dec: the pieces before had drained them, the round ended here, and nothing is sold on the win screen)
    const a = yield* infantryman(3);
    // (integration round 2) the reload piece's man can be picked here on his M4A1-S: back on the starting rifle first (a free swap while
    // he still owns it), so taking the unlock away leaves no kit / weapon held without it (the per-tick check caught that on the round-2
    // balance build, a test artefact)
    const backToRifle = function* (c) { const K = CONFIG.KITS[P(c).kit]; if (K && K.unlock === 'rifle') { putAt(c, rack(c.team)); yield 0.2; say(c, '!rifle'); yield 0.3; } };
    yield* backToRifle(a);
    a.pawn.hp = 100; without(a, 'rifle'); P(a).rifleAlt = false;
    putAt(a, rack(3)); yield 0.2; say(a, '!rifle'); yield 0.3;
    pts(a, 17); say(a, '!armory m4s'); yield 0.3;
    if (!P(a).unlocks.has('rifle') || P(a).rq !== 2) throw new Error('!armory m4s did not buy the rifle (points ' + P(a).rq + ')');
    if (P(a).kit !== 'm4s' || !hasW(a, 'weapon_m4a1_silencer') || hasW(a, RIFLEW[3])) throw new Error('no M4A1-S in hand at the rack (kit ' + P(a).kit + ')');
    say(a, '!m4'); yield 0.3;
    if (P(a).kit !== 'ak' || !hasW(a, 'weapon_m4a1') || P(a).rq !== 2) throw new Error('!m4 did not swap to the M4A4 for free (kit ' + P(a).kit + ', points ' + P(a).rq + ')');
    say(a, '!m4s'); yield 0.3;
    if (P(a).kit !== 'm4s' || !P(a).rifleAlt) throw new Error('!m4s did not swap back');
    // the deploy keeps the pick
    a.god = false; P(a).protectUntil = 0; a.pawn.TakeDamage({ damage: 500, damageTypes: DT.BULLET }); a.god = true;
    yield until(() => ctls[a.slot] === a && a.pawn.hp > 0 && onFootInf(a), 'him deployed again', 40);
    if (P(a).kit !== 'm4s' || !hasW(a, 'weapon_m4a1_silencer')) throw new Error('redeployed without his M4A1-S (kit ' + P(a).kit + ')');
    release(curPiece);
    const t = yield* infantryman(2);
    yield* backToRifle(t);
    putAt(t, rack(2)); yield 0.2; without(t, 'rifle'); pts(t, 15);
    const tl = D.fn.armoryLines(P(t));
    if (tl.length !== 6 || !/ RGD-5 FRAG   6$/.test(tl[5]) || !/ RDG-2 SMOKE   5$/.test(tl[3]) || !/ MOLOTOV   8$/.test(tl[4]) || !tl[0].endsWith(' ' + CONFIG.KITS.ak.name[2] + '   15') || tl.some((l) => [CONFIG.KITS.ak.name[3], CONFIG.KITS.m4s.name[3]].some((n) => l.includes(n)))) throw new Error('the NVA armory card: ' + tl.join(' | '));
    say(t, '!armory m4s'); yield 0.3;           // (the NVA's rifle is the AK-47 whatever the word)
    if (P(t).kit !== 'ak' || !hasW(t, 'weapon_ak47') || P(t).rq !== 0) throw new Error('the NVA rifle purchase: kit ' + P(t).kit + ', points ' + P(t).rq);
    hit('S2 rifle: US M4A1-S bought, M4A4 / M4A1-S swapped free, pick kept through a deploy; NVA AK-47');
  });
  // (6c) S2: the pilot seat (18): no PILOT class without it; bought with !pilot when he has the points; ends with the round
  piece('S2 pilot seat: 18 points', 104, function* () {
    yield after('S2 rifle upgrade: M4A4 or M4A1-S, AK-47');
    const a = yield* infantryman(3);
    without(a, 'pilot'); P(a).seatLives = 0; pts(a, 17); putAt(a, baseSpot(3)); padHop(a); yield 0.2;     // (21 Dec: at his pad, pilotGate)
    hooks.chat({ player: a, text: '!pilot', team: a.team }); yield 0.3;       // (not say(): the test's pilot top-up must not help him)
    if (P(a).cls === 'pilot' || P(a).unlocks.has('pilot')) throw new Error('a PILOT with 17 points');
    if (!/^PILOT: CAPTURE A FLAG OR 18 PTS$/.test(textOf(a.slot, 'mv_toast_text'))) throw new Error('the locked PILOT toast "' + textOf(a.slot, 'mv_toast_text') + '"');
    hooks.chat({ player: a, text: '!class pilot', team: a.team }); yield 0.3;
    if (P(a).cls === 'pilot') throw new Error('!class pilot with 17 points');
    const lp = D.fn.classLimit(3, 'pilot'), held = [...D.players.values()].filter((q) => q.team === 3 && q.cls === 'pilot' && q.role === 'infantry' && !q.afk && q !== P(a)).length;
    if (held >= lp) { CONFIG.GAME.CLASSES.pilot.max = 99; }
    pts(a, 18);
    hooks.chat({ player: a, text: '!pilot', team: a.team }); yield 0.5;
    CONFIG.GAME.CLASSES.pilot.max = 'airframes';
    if (!P(a).unlocks.has('pilot') || P(a).rq !== 0) throw new Error('!pilot with 18 points did not buy the seat (points ' + P(a).rq + ')');
    if (P(a).cls !== 'pilot') throw new Error('the bought seat did not make him PILOT (' + P(a).cls + ')');
    hit('S2 pilot: refused at 17 (toast with the price), bought by !pilot at 18, PILOT');
  });
  // (6d) S2 review A2: the plan's "bought with a key in the lobby": in the briefing room F opens the armory card, F steps, E buys; a
  // SUPPORT MG who buys the M4A1-S there deploys as a RIFLEMAN with it
  piece('S2 lobby armory: F and E in the briefing room', 106, function* () {
    yield after('S2 pilot seat: 18 points');
    const a = yield* infantryman(3);
    a.god = false; P(a).protectUntil = 0; a.pawn.TakeDamage({ damage: 500, damageTypes: DT.BULLET }); a.god = true;
    yield until(() => ctls[a.slot] === a && a.pawn.hp > 0 && P(a) && !P(a).deployed, 'him in the briefing room', 40);
    P(a).deployAt += 30; P(a).cls = 'support'; P(a).kit = 'mg'; P(a).kitNext = ''; without(a, 'rifle'); P(a).kitNext = ''; pts(a, 0);
    yield 0.8;
    if (shows(a.slot, 'mv_prompt')) throw new Error('a lobby prompt with nothing affordable ("' + textOf(a.slot, 'mv_prompt_text') + '")');
    pts(a, 19); yield 0.3;
    if (!shows(a.slot, 'mv_prompt') || textOf(a.slot, 'mv_prompt_text') !== 'HOLD E  ARMORY') throw new Error('the lobby prompt with 19 points "' + textOf(a.slot, 'mv_prompt_text') + '"');
    // (PT9 1c) the class menu holds his cursor: a click on his own class gives the keys back
    if (captured(a.slot)) { if (!click(a, 'mv_cls_b' + (CONFIG.GAME.CLASS_ORDER.indexOf(P(a).cls) + 1))) throw new Error('no click on his own class line'); yield 0.1; if (captured(a.slot)) throw new Error('a click on his own class kept the cursor'); }
    yield arm(a);
    if (!P(a).armory || !shows(a.slot, 'mv_info') || !/^ARMORY +19 POINTS$/.test(textOf(a.slot, 'mv_info_title'))) throw new Error('F in the briefing room showed no armory card ("' + textOf(a.slot, 'mv_info_title') + '")');
    for (let k = 0; k < 8 && P(a).armSel !== 1; k++) { yield arm(a); }
    if (!textOf(a.slot, 'mv_prompt_text').includes('BUY ' + CONFIG.KITS.m4s.name[3])) throw new Error('lobby prompt on the M4A1-S line "' + textOf(a.slot, 'mv_prompt_text') + '"');
    yield holdUse(a);
    if (!P(a).unlocks.has('rifle') || P(a).rq !== 4) throw new Error('E in the briefing room did not buy the rifle (points ' + P(a).rq + ')');
    if (P(a).kit !== 'm4s' || P(a).cls !== 'rifleman') throw new Error('the lobby purchase left kit ' + P(a).kit + ', class ' + P(a).cls);
    if (P(a).deployed) throw new Error('the lobby purchase deployed him');
    P(a).deployAt = 0;
    yield until(() => onFootInf(a), 'him deployed', 40);
    if (!hasW(a, 'weapon_m4a1_silencer') || hasW(a, 'weapon_m249')) throw new Error('deployed without the M4A1-S bought in the lobby (kit ' + P(a).kit + ')');
    hit('S2 lobby: F ARMORY only when affordable, F card, F steps, E buys the M4A1-S; the MG man deploys a RIFLEMAN with it');
  });
  // (7) a new round (CS2 restarts it): unlocks cleared, the server's carry kept, nobody keeps an upgrade kit or an unbought PILOT class
  piece('round restart clears the unlocks', 110, function* () {
    yield after('S2 lobby armory: F and E in the briefing room');
    for (const c of everyone()) if (!c.bot && P(c) && P(c).team) { own(c, ['rifle']); pts(c, 25); }
    restartAt = time;
    yield 0.5;      // (not longer: the mock's own pilots buy the new round's seat within a second)
    for (const [s, q] of D.players) {
      if (!q.team && !q.ctl) continue;
      if (q.unlocks.size) throw new Error('slot ' + s + ' kept ' + [...q.unlocks].join(',') + ' into the new round');
      if (!q.bot && q.rq !== plugin.carry) throw new Error('slot ' + s + ' carried ' + q.rq + ' points into the new round (carry ' + plugin.carry + ')');
      if (CONFIG.KITS[q.kit] && CONFIG.KITS[q.kit].unlock) throw new Error('slot ' + s + ' kept the ' + q.kit + ' kit');
      if (!q.bot && q.cls === 'pilot') throw new Error('slot ' + s + ' is still PILOT with no seat bought');
    }
    hit('round restart: unlocks cleared (the pilot seat too), ' + plugin.carry + ' points carried');
  });
  // (8) the launchers per side: the US M79 lobs (real gravity), the NVA RPG-7 flies flat
  piece('M79 and RPG-7', 130, function* () {
    yield after('round restart clears the unlocks');
    for (const team of [3, 2]) {
      const a = yield* infantryman(team);
      putAt(a, rack(team)); yield 0.2; say(a, '!at'); yield 0.3;
      // (S3) no launcher for a human (ANTI-TANK left the classes); the AI's launcher rounds are checked through a record the test arms
      if (P(a).kit === 'at') throw new Error('S3: a human of team ' + team + ' got the AT kit');
      P(a).kit = 'at';
      P(a).atReadyAt = 0; if (!hasW(a, 'weapon_taser')) a.pawn.GiveNamedItem('weapon_taser', true);
      const n0 = D.rockets.length;
      if (!fireZeus(a, { x: a.pawn.pos.x + 1500, y: a.pawn.pos.y, z: a.pawn.pos.z + 40 })) throw new Error('no trigger in hand');
      yield 0.05;
      const r = D.rockets[D.rockets.length - 1];
      const want = Object.assign({}, CONFIG.AT, (CONFIG.AT_TEAM || {})[team] || {});
      if (!r || D.rockets.length <= n0 && D.stats.atShots === 0) throw new Error('team ' + team + ' fired no launcher round');
      if (r.grav !== want.GRAVITY || Math.abs(Math.hypot(r.vel.x, r.vel.y, r.vel.z) - want.SPEED) > want.SPEED * 0.2) throw new Error('team ' + team + ' round flies with gravity ' + r.grav + ', speed ' + Math.hypot(r.vel.x, r.vel.y, r.vel.z).toFixed(0));
      if (P(a).atReadyAt - time > want.RELOAD + 0.5 || P(a).atReadyAt - time < want.RELOAD - 0.5) throw new Error('team ' + team + ' reload ' + (P(a).atReadyAt - time).toFixed(1) + ' s, want ' + want.RELOAD);
      release(curPiece);
    }
    hit('launchers: M79 lobbed (g ' + CONFIG.AT_TEAM[3].GRAVITY + ', ' + CONFIG.AT_TEAM[3].RELOAD + ' s), RPG-7 flat (' + CONFIG.AT.RELOAD + ' s)');
  });
  // (9) bots play their starting kits all through: they buy nothing, whatever the server sells
  piece('bots buy nothing', 150, function* () {
    yield after('M79 and RPG-7');
    const free1 = new Set(Object.values(CONFIG.KITS).filter((K) => !K.unlock && K.weapon).flatMap((K) => Object.values(K.weapon)));
    let n = 0; for (const c of everyone()) { const q = P(c); if (!c.bot || !q || !q.deployed || q.aiRole || q.heli || !(c.pawn.hp > 0)) continue; n++;
      const bad = c.pawn.weapons.find((w) => Object.values(CONFIG.KITS).some((K) => K.unlock && K.weapon && Object.values(K.weapon).includes(w.n)) && !free1.has(w.n));
      if (bad || q.unlocks.size) throw new Error('bot ' + c.slot + ' has ' + (bad ? bad.n : [...q.unlocks])); }
    if (!n || plugin.said.some((l) => / (buy|earn) /.test(l) && ctls[+l.split(' ')[0]] && ctls[+l.split(' ')[0]].bot)) throw new Error(n ? 'a bot bought or earned' : 'no deployed bot to look at');
    hit('bots: ' + n + ' looked at, starting kits, nothing earned or bought');
  });
}
if (SCEN === 'pt1') {
  const grab = (c) => { c.stunt = curPiece.name; c.q = []; c.hold = 0; curPiece.actors.push(c); return c; };
  const after = (name) => until(() => pieces.every((x) => x.name !== name || x.done), 'set piece "' + name + '" to finish', 400);
  const onFoot = (team) => everyone().find((c) => !c.bot && c.team === team && !c.stunt && c.pawn.hp > 0 && P(c) && P(c).deployed && P(c).role === 'infantry' && !P(c).heli && P(c).mount < 0 && !P(c).board);
  const chatSince = (t0, rx) => (stats.chat || []).filter((m) => m.t >= t0 && rx.test(m.text));
  // a human of the team made an infantryman at the base (the default jobs give this population pilots and gun crews only)
  const anyHuman = (team) => everyone().find((c) => !c.bot && c.team === team && !c.stunt && c.pawn.hp > 0 && P(c) && P(c).deployed && !loading.has(c.slot) && !P(c).heli && jobOf(c) !== 'pilot' && P(c).role !== 'air');   // (overhaul 4: a test-made PILOT on foot is turned back into a rifleman below)
  function* infantryman(team) {
    yield until(() => anyHuman(team), 'a deployed human of team ' + team, 90);
    const a = grab(anyHuman(team)); a.god = true;
    if (P(a).heli || P(a).mount >= 0 || P(a).board) { press(a, IN.USE); yield 0.5; }
    putAt(a, baseSpot(team)); yield 0.1;
    if (P(a).role !== 'infantry' || P(a).cls === 'pilot') { say(a, '!infantry'); yield 0.5; }
    for (let k = 0; ; k++) {
      const q = P(a);
      if (q.deployed && q.role === 'infantry' && !q.heli && q.mount < 0 && !q.board) return a;
      if (k > 80) throw new Error('human ' + a.slot + ' is not on foot as infantry (role ' + q.role + ', deployed ' + q.deployed + ', heli ' + !!q.heli + ', mount ' + q.mount + ', board ' + q.board + ', crew ' + q.crew + ', pref ' + q.pref + ', waitRole ' + q.waitRole + ')');
      if (k % 20 === 10) { putAt(a, baseSpot(team)); say(a, '!infantry'); }
      yield 0.25;
    }
  }
  // (1) the HUD stays up for everyone while one client takes 25 s to load (its calls throw meanwhile) and one never gets OnPlayerActivate
  piece('HUD up for everyone despite a slow client', 2, function* () {
    const slow = addPlayer(false, undefined, 25);
    const deaf = addPlayer(false, undefined, 1e9);           // a listen-server host whose OnPlayerActivate never comes
    yield 30;
    const hs = everyone().filter((c) => !c.bot && c !== slow && c !== deaf && c.pawn.hp > 0 && P(c) && P(c).deployed);
    if (!hs.length) throw new Error('no deployed human to look at');
    const dark = hs.filter((c) => !shows(c.slot, 'mv_obj'));
    if (dark.length) throw new Error('the objective bar is not on screen for ' + dark.length + ' of ' + hs.length + ' deployed humans (script HUD failures: ' + (stats.hudThrows || 0) + ' throws)');
    yield until(() => P(slow) && P(slow).deployed && shows(slow.slot, 'mv_obj'), 'the slow client deployed with the objective bar up', 30);
    loading.delete(deaf.slot);                               // his client is fine, only the event never came
    yield until(() => shows(deaf.slot, 'mv_brief') || shows(deaf.slot, 'mv_obj'), 'the host without OnPlayerActivate gets a HUD', 20);
    hit('HUD up for everyone, slow client and missing OnPlayerActivate');
  });
  // (2) a human alone at a neutral flag's visible pole (the map's mv_flagpole, not the script's idea of the flag), real capture time:
  // he takes it in CAPTURE_SECONDS; the cloth goes up the pole in his colour; he sees the capture on the HUD and the prompt; chat says it
  piece('flag taken by one man at the pole', 40, function* () {
    yield after('HUD up for everyone despite a slow client');
    const team = 3, C = CONFIG.CONQUEST;
    const a = yield* infantryman(team);
    const f = D.flags.filter((x) => x.owner !== team).sort((x, y) => d2(x.pos, L.ct.centre ? { x: L.ct.centre[0], y: L.ct.centre[1] } : x.pos) - d2(y.pos, { x: L.ct.centre[0], y: L.ct.centre[1] }))[0];
    if (!f) throw new Error('every flag is CT already');
    const pole = world.get('mv_flagpole_' + f.id); if (!pole) throw new Error('no mv_flagpole_' + f.id + ' in the map');
    const clear = () => { for (const c of everyone()) if (c !== a && c.pawn.hp > 0 && d2(c.pawn.pos, pole.pos) < f.r + 150) putAt(c, { x: pole.pos.x + 1400, y: pole.pos.y + 1400 }); };
    clear(); f.prog = 0; f.capTeam = 0; f.owner = 0;
    pole.anims = []; const t0 = time, cloth = world.get('mv_flagcloth_' + f.id), z0 = cloth && cloth.pos.z;      // (26 Dec) the cloth a prop of its own: it climbs, its animation is left alone
    putAt(a, { x: pole.pos.x + 70, y: pole.pos.y + 20, z: pole.pos.z });
    let promptSeen = '', ringSeen = false, annSeen = '';
    while (f.owner !== team) {
      clear(); putAt(a, { x: pole.pos.x + 70, y: pole.pos.y + 20, z: pole.pos.z });
      const tx = textOf(a.slot, 'mv_prompt_text'); if (/CAPTUR/.test(tx) && shows(a.slot, 'mv_prompt')) promptSeen = tx;
      if (shows(a.slot, 'mv_flag_' + f.id, 'here')) ringSeen = true;
      if (time - t0 > C.CAPTURE_SECONDS + 6) throw new Error('flag ' + f.id + ' not taken ' + (time - t0).toFixed(0) + ' s after a lone CT stood ' + Math.round(d2(a.pawn.pos, pole.pos)) + ' u from its pole (progress ' + f.prog.toFixed(2) + ', counted ' + f.n[team] + ')');
      yield 0.25;
    }
    const took = time - t0;
    for (let i = 0; i < 8 && !annSeen; i++) { if (shows(a.slot, 'mv_announce') && /CAPTURED/.test(textOf(a.slot, 'mv_an_title'))) annSeen = textOf(a.slot, 'mv_an_title'); else if (/CAPTURED/.test(textOf(a.slot, 'mv_banner_title'))) annSeen = textOf(a.slot, 'mv_banner_title'); else yield 0.125; }
    if (took < C.CAPTURE_SECONDS * 0.8) throw new Error('taken in ' + took.toFixed(1) + ' s, faster than CAPTURE_SECONDS');
    if (!ringSeen) throw new Error('the HUD never showed him inside the flag circle (mv_flag_' + f.id + ' .here)');
    if (!promptSeen) throw new Error('no "CAPTURING ..." prompt on his screen');
    yield 3;
    const poses = pole.anims.filter((x) => /^flag_\d\d$/.test(x)).map((x) => +x.slice(5));
    if (cloth) { const up = cloth.pos.z - pole.pos.z; if (cloth.pos.z - z0 < 200 || Math.abs(up - C.CLOTH.TOP) > 1) throw new Error('the cloth is ' + up.toFixed(0) + ' u up its pole after the capture, ' + C.CLOTH.TOP + ' expected (it started at ' + (z0 - pole.pos.z).toFixed(0) + ')'); if (pole.anims.length || (cloth.anims || []).length) throw new Error('the animation was touched: ' + pole.anims.concat(cloth.anims || []).slice(0, 5).join(' ')); }
    else if (poses.length < 5) throw new Error('the flag did not move on its pole (' + poses.length + ' pose changes: ' + pole.anims.slice(0, 8).join(' ') + ')');
    if (!cloth && poses[poses.length - 1] !== CONFIG.CONQUEST.POSES - 1) throw new Error('the flag did not end at the top (last pose ' + poses[poses.length - 1] + ')');
    for (let i = 1; i < poses.length; i++) if (poses[i] < poses[i - 1] - 0 && poses[i - 1] !== 0) {}   // (a neutral flag only rises)
    if ((cloth || pole).skin !== 2) throw new Error('the pole shows skin ' + (cloth || pole).skin + ', not CT (2)');
    // overhaul 1: the taker sees a big announcement; chat carries it only with CHAT.CAPTURES (legacy) or for a screen not up yet
    if (!annSeen) throw new Error('no "' + f.name.toUpperCase() + ' CAPTURED" announcement on his screen');
    const capChat = chatSince(t0, new RegExp('took ' + f.id.toUpperCase())).length;
    if (CONFIG.CHAT.CAPTURES && !capChat) throw new Error('CHAT.CAPTURES is on but nobody was told in chat');
    if (!CONFIG.CHAT.CAPTURES && capChat && everyone().every((c) => c.bot || loading.has(c.slot) === false)) throw new Error('a capture line went to chat although every screen is up (CHAT.CAPTURES off)');
    hit('lone capture at the pole: ' + took.toFixed(1) + ' s, ' + poses.length + ' poses, prompt "' + promptSeen + '", announcement "' + annSeen + '"');
  });
  // (3) !help / !commands: the command list on the HUD card and in chat; an unknown command gets no answer at all (skink52, 23 Dec)
  // overhaul 1: !help is a small HUD popup (mv_help, the info card when the HUD has no popup) in pages; chat only with CHAT.HELP (legacy)
  piece('!help and !commands', 20, function* () {
    const a = yield* infantryman(2), t0 = time;
    const card = () => (shows(a.slot, 'mv_help') ? textOf(a.slot, 'mv_help_title') : shows(a.slot, 'mv_info') ? textOf(a.slot, 'mv_info_title') : '');
    say(a, '!help'); yield 0.3;
    if (!/COMMANDS 1\//.test(card())) throw new Error('!help put no command popup on the HUD (shows "' + card() + '")');
    for (let k = 1; k <= 5; k++) { const l = textOf(a.slot, shows(a.slot, 'mv_help') ? 'mv_help_l' + k : 'mv_info_l' + k); if (l.length > 34) throw new Error('help line ' + k + ' is ' + l.length + ' characters: ' + l); }
    say(a, '!help 2'); yield 0.3;
    if (!/COMMANDS 2\//.test(card())) throw new Error('!help 2 showed "' + card() + '"');
    yield 7;
    const lines = chatSince(t0, /^\[mv\]/);
    if (CONFIG.CHAT.HELP) { if (lines.length < 5 || !lines.some((m) => /!class/.test(m.text)) || !lines.some((m) => /!spawn/.test(m.text))) throw new Error('CHAT.HELP on: !help sent ' + lines.length + ' chat lines: ' + lines.map((m) => m.text).join(' | ').slice(0, 200)); }
    else if (lines.length) throw new Error('!help wrote ' + lines.length + ' chat line(s) although his HUD is up: ' + lines.map((m) => m.text).join(' | ').slice(0, 200));
    const n0 = (stats.chat || []).length; say(a, '!commands'); yield 0.3;
    if (!/COMMAND/.test(card())) throw new Error('!commands showed no card');
    yield 3;
    if ((stats.chat || []).length > n0) throw new Error('!commands right after !help wrote to chat: ' + stats.chat.slice(n0).map((m) => (m && m.text) || String(m)).join(' | ').slice(0, 240));
    yield until(() => !(P(a).helpUntil > time) && !(P(a).toastUntil > time), 'the card to go', 20);
    for (const w of ['!flibber', '!shop', '!rtv', '!ws', '!knife', '!constructor', '!__proto__', '!', '!!', '!buy ak', '!req', '!upgrades']) {
      if (D.fn.armoryOpen() && /buy|req|upgrades/.test(w)) continue;
      const pr = P(a), was = () => [pr.toastUntil, pr.infoUntil, pr.helpUntil, pr.kit, pr.cls, textOf(a.slot, 'mv_toast_text'), textOf(a.slot, 'mv_help_title')].join('/'), b0 = was(), n1 = (stats.chat || []).length;
      hooks.chat({ player: a, text: w, team: a.team }); if (was() !== b0 || (stats.chat || []).length > n1) throw new Error(w + ', not a word of this map, got an answer: ' + b0 + ' -> ' + was());
    }
    { const t1 = () => textOf(a.slot, 'mv_help_title'); say(a, '!help'); yield 0.2; const n1 = t1(); say(a, '!help'); yield 0.2; const n2 = t1(); if (!/ 1\//.test(n1) || !/ 2\//.test(n2)) throw new Error('!help twice: "' + n1 + '", "' + n2 + '", not page 1 and 2'); }
    say(a, '!controls'); yield 0.3;
    if (!/ON FOOT/.test(card())) throw new Error('!controls on foot showed "' + card() + '"');
    hit('!help pages, !commands, !controls, unknown command' + (CONFIG.CHAT.HELP ? ' (legacy chat)' : ', no chat'));
  });
  // (4) a pilot in each helicopter: the Apache's rotor sequences play (SetAnimationLooping, the idle kept, spooled by playback rate);
  // the slick's pilot fires a nose gun; the Apache pilot fires the chin gun with MOUSE2 while the gunner seat is empty; tracers and
  // impact puffs show; the hint line names the controls
  piece('helicopter weapons and rotors', 30, function* () {
    yield after('flag taken by one man at the pole');
    for (const team of [3, 2]) {
      // (overhaul 6 final fix) wait for one: an AI pilot may have it in the air at this moment (the outcrops in this world moved the
      // run's timing and pt1's AI Apache was out at t 59); it comes back to its pad
      const free = () => D.helis[team].find((x) => x.ent && x.state === 'parked' && x.kind !== 'hip_gun' && x.seats.every((s) => s.slot < 0));
      // (PT9 mockfix, 22 Dec) the PT9 layout puts a Mi-8TV on both T pads (tools/layout.py PT9_PADS): no slick to test; the Mi-8TV pilot's
      // gun has its own piece in scenario=overhaul2. The same skip J1 made in mock_heli_sim's slick nose-gun scenario.
      if (team === 2 && !D.helis[2].some((x) => x.ent && x.kind !== 'hip_gun')) { hit('Mi-8 slick pilot gun: no slick on this layout (' + D.helis[2].map((x) => x.kind).join('/') + ')'); continue; }
      // (PT9 mockfix, 22 Dec) the man first, then the airframe, claimed at once: with 2 pads a side the free one was often taken while
      // infantryman() waited (seed 7: a pilot driver sat in ct_2's pilot seat, so the test's man got the gun seat)
      const a = yield* infantryman(team);
      yield until(() => !!free(), 'a free ' + (team === 3 ? 'Apache' : 'Mi-8 slick') + ' on its pad', 120);
      // (PT9 mockfix, 22 Dec) and the side's pilot drivers on foot stand still while he boards (seed 11: one walked into ct_2's pilot seat
      // in the 0.6 s between the claim and the boarding; the claim keeps the director off it, not a human PILOT on E)
      for (const q of humans(team)) if (q !== a && !q.stunt && jobOf(q) === 'pilot' && !(P(q) && P(q).heli)) { q.stunt = curPiece.name; q.q = []; q.hold = 0; curPiece.actors.push(q); }
      yield until(() => !!free(), 'a free ' + (team === 3 ? 'Apache' : 'Mi-8 slick') + ' on its pad (drivers held)', 60);
      const h = free();
      if (!h) throw new Error('no free ' + (team === 3 ? 'Apache' : 'Mi-8 slick') + ' on its pad');
      h.owner = a.slot; putAt(a, { x: h.pos.x, y: h.pos.y, z: h.pos.z }); yield 0.1;
      h.owner = a.slot; say(a, '!air'); const airSaid = wantText(a, 'mv_toast_text'); yield 0.5;
      if (P(a).heli !== h) { putAt(a, { x: h.pos.x + 120, y: h.pos.y + 40, z: h.pos.z }); press(a, IN.USE); yield 0.5; }
      if (P(a).heli !== h || P(a).seat !== 0) throw new Error('could not seat a pilot in ' + h.tag + ' (seat ' + P(a).seat + ', cls ' + P(a).cls + ', unlocks ' + [...(P(a).unlocks || [])].join() + ', points ' + P(a).rq + ', !air toast "' + airSaid + '", PILOTs on the side ' + humans(team).filter((c) => P(c) && P(c).cls === 'pilot').length + ', CT airframes ' + heliOwners(team) + ')');
      if (!/MOUSE/.test(textOf(a.slot, 'mv_fly_info') + textOf(a.slot, 'mv_toast_text'))) throw new Error('no control hint for the pilot (info "' + textOf(a.slot, 'mv_fly_info') + '", toast "' + textOf(a.slot, 'mv_toast_text') + '")');
      const e = world.get(h.name); e.anims = e.anim ? [e.anim] : [];      // (22 Dec, seed 41) with rotors still turning from the last flight "spin" is on already and is not sent again
      a.hold = IN.JUMP; yield until(() => !h.landed && h.alt > 250, 'take-off of ' + h.tag, 15); a.hold = 0;
      if (h.M.ANIMATED) {
        if (!e.anims.includes('spin') && !e.anims.includes('spin_slow')) throw new Error('the Apache rotor sequence never played (inputs ' + JSON.stringify(e.inputs) + ')');
        if (!e.inputs.SetIdleAnimationLooping || !e.inputs.SetPlaybackRate) throw new Error('the rotor sequence is not kept / spooled (inputs ' + JSON.stringify(e.inputs) + ')');
      }
      const s0 = D.stats.pilotGunShots, p0 = D.stats.impactPuffs;
      const tgt = { x: h.pos.x + Math.cos(h.yaw * Math.PI / 180) * 900, y: h.pos.y + Math.sin(h.yaw * Math.PI / 180) * 900 };
      lookAt(a, { x: tgt.x, y: tgt.y, z: ground(tgt.x, tgt.y) });
      a.hold = team === 3 ? IN.ATTACK2 : IN.ATTACK; yield 2.5; a.hold = 0;
      const shots = D.stats.pilotGunShots - s0;
      if (shots < 8) throw new Error((team === 3 ? 'Apache pilot MOUSE2 (chin gun, gunner seat empty)' : 'Mi-8 slick pilot MOUSE1 (nose gun)') + ' fired ' + shots + ' rounds in 2.5 s');
      if (D.stats.impactPuffs <= p0) throw new Error('no impact puff where the rounds landed');
      if (!shows(a.slot, 'mv_gun')) throw new Error('the pilot gun box is not on screen');
      a.hold = IN.DUCK; yield until(() => h.landed, 'landing of ' + h.tag, 30); a.hold = 0;
      press(a, IN.USE); yield 0.5;
      hit((team === 3 ? 'Apache' : 'Mi-8 slick') + ' pilot gun: ' + shots + ' rounds in 2.5 s');
    }
  });
  // (5) the emplaced gun (the bridge M2): one report per round
  piece('emplaced gun report per round', 60, function* () {
    yield after('helicopter weapons and rotors');
    const m = D.mounts.find((x) => x.kind === 'm2' && !x.team) || D.mounts[0];
    const a = yield* infantryman(3);
    putAt(a, m.seat.pos); press(a, IN.USE); yield 0.4;
    if (P(a).mount !== D.mounts.indexOf(m)) throw new Error('could not man ' + m.name);
    const snd = world.get('mv_mount_snd_' + m.n), n0 = (snd && snd.inputs.StartSound) || 0, s0 = m.st.shots;
    a.hold = IN.ATTACK; yield 1.0; a.hold = 0;
    const rounds = m.st.shots - s0, reports = ((snd && snd.inputs.StartSound) || 0) - n0;
    if (rounds < 5 || reports < rounds) throw new Error(rounds + ' rounds, ' + reports + ' reports');
    press(a, IN.USE); yield 0.4;
    hit('emplaced gun: ' + rounds + ' rounds, ' + reports + ' reports');
  });
}
// ------------------------------------------------------------------ scenario overhaul1 (docs/OVERHAUL_1.md): the integrated overhaul's game
// flow and HUD contract in the whole game. 32 players (humans=20): prep -> battle -> end with the win screen kept until CS2's new round,
// wave reinforcements, the majority capture rule, !help as a popup with no chat,
// the HUD call budget, an emplaced gun (gunner at the grips, render alpha, rounds converging on the screen centre, the sight), a door
// gunner holding the dummy MG with the sight up, and a sim autorotation in the whole world. The helicopter flight model itself
// (hover, take-off, landing, VRS, autorotation, nose gun 30 down / 15 left, CCIP, gunner convergence) is test/mock_heli_sim.mjs
// (scenario=heli runs it).
if (SCEN === 'overhaul1') {
  const grab = (c) => { c.stunt = curPiece.name; c.q = []; c.hold = 0; curPiece.actors.push(c); return c; };
  const after = (name) => until(() => pieces.every((x) => x.name !== name || x.done), 'set piece "' + name + '" to finish', 400);
  const chatSince = (t0, rx) => (stats.chat || []).filter((m) => m.t >= t0 && rx.test(m.text));
  const ready = (c) => !c.bot && !loading.has(c.slot) && !!P(c);
  const onFoot = (team, not) => everyone().find((c) => !c.bot && c.team === team && !c.stunt && c.pawn.hp > 0 && P(c) && P(c).deployed && !loading.has(c.slot) && !P(c).heli && P(c).mount < 0 && !P(c).board && !isAir(P(c)) && P(c).role !== 'artillery' && !(not || []).includes(c));
  function* soldier(team, not) {
    yield until(() => onFoot(team, not), 'a deployed human of team ' + team + ' on foot', 60);
    const a = grab(onFoot(team, not)); a.god = true;
    if (P(a).role !== 'infantry') { putAt(a, baseSpot(team)); say(a, '!infantry'); yield until(() => P(a).role === 'infantry' && P(a).deployed, 'human ' + a.slot + ' as infantry', 40); }
    return a;
  }
  const snd = (ev) => { const e = world.get('mv_snd_' + ev) || world.get('mv_snd_' + ev + '_a'); return e ? (e.inputs.StartSound || 0) : -1; };
  const xhairUp = (c) => ['xh_show', 'xh_hot', 'xh_limit'].some((k) => shows(c.slot, 'mv_xhair', k));
  // (1) prep: flags locked, nobody deploys, "ROUND 1"; battle: everyone goes at once, "ASSAULT BEGINS", the side calls
  piece('round phases: prep -> battle', 0.5, function* () {
    const G = CONFIG.GAME;
    if (D.game.phase !== 'prep') throw new Error('the first round opens in phase "' + D.game.phase + '", not prep');
    const end = D.game.phaseEnd;
    if (!(end > time + 3 && end <= time + Math.max(G.PREP_FIRST, G.PREP_SECONDS) + 1)) throw new Error('prep ends at ' + end.toFixed(1) + ' (now ' + time.toFixed(1) + ')');
    // (the map's first prep overlaps the clients' loading: the "ROUND 1" announcement reaches only screens already up; every screen
    // shows the briefing card's "ASSAULT IN n" countdown)
    let early = 0, annRound = 0;
    // overhaul 4 (item 1, the no-overlap timeline): no deploy / role banner in the centre at any point from the briefing room through
    // the assault, and "ROUND n" leaves the centre after HUDCFG.ROUND_SECS (the briefing card's countdown carries the prep)
    const H4 = CONFIG.HUDCFG, roundAt = end - (Number.isFinite(G.PREP_FIRST) ? G.PREP_FIRST : G.PREP_SECONDS);
    const centre = () => { for (const c of everyone()) { if (c.bot || !P(c)) continue;
      if (shows(c.slot, 'mv_banner')) throw new Error('the centre banner showed at ' + time.toFixed(2) + ' ("' + textOf(c.slot, 'mv_banner_title') + '")');
      if (shows(c.slot, 'mv_announce') && /^ROUND \d/.test(textOf(c.slot, 'mv_an_title')) && time > roundAt + (H4.ROUND_SECS || 4) + 0.6)
        throw new Error('"' + textOf(c.slot, 'mv_an_title') + '" still in the centre ' + (time - roundAt).toFixed(1) + ' s into the prep'); } };
    yield until(() => {
      centre();
      for (const c of everyone()) {
        if (!c.bot && P(c) && P(c).deployed && time < end - 0.05) early++;
        if (!c.bot && ((/ROUND 1/.test(textOf(c.slot, 'mv_an_title')) && shows(c.slot, 'mv_announce')) || /ASSAULT IN \d/.test(textOf(c.slot, 'mv_brief_count')))) annRound++;
      }
      return D.game.phase === 'battle';
    }, 'the battle', 30);
    if (early) throw new Error(early + ' deployed-human ticks before the end of prep');
    // (no screen is up yet in the map's first prep, so "ROUND 1" may reach nobody; round 2's prep is checked in the end piece)
    stats.round1Seen = annRound;
    if (Math.abs(time - end) > 0.2) throw new Error('the battle began at ' + time.toFixed(2) + ', prep ended at ' + end.toFixed(2));
    if (D.flags.some((f) => f.prog > 0)) throw new Error('a flag moved during prep');
    for (let i = 0; i < 12; i++) { centre(); yield 0.125; }
    const hs = everyone().filter((c) => !c.bot && P(c) && P(c).team);
    const dep = hs.filter((c) => P(c).deployed).length;
    if (dep < hs.length * 0.8) throw new Error('only ' + dep + ' of ' + hs.length + ' humans deployed when the assault began');
    if (!hs.some((c) => ready(c) && /ASSAULT BEGINS/.test(textOf(c.slot, 'mv_an_title')))) throw new Error('no "ASSAULT BEGINS" announcement');
    if (snd('round_go_us') === 0 || snd('round_go_pavn') === 0) throw new Error('the round-start calls did not play (us ' + snd('round_go_us') + ', pavn ' + snd('round_go_pavn') + ')');
    if (snd('round_prep') === 0) throw new Error('the prep call did not play');
    for (let i = 0; i < 40; i++) { centre(); yield 0.125; }          // the deploy moment and the first hints: still no banner
    hit('phases: prep until ' + end.toFixed(1) + ' s, ' + dep + '/' + hs.length + ' humans out at the assault');
    hit('o4: round start, no centre overlap (banner never, ROUND n <= ' + (H4.ROUND_SECS || 4) + ' s)');
  });
  // (2) !help: the small popup in pages, no chat
  piece('!help popup, no chat', 14, function* () {
    const a = yield* soldier(2), t0 = time;
    const card = () => (shows(a.slot, 'mv_help') ? textOf(a.slot, 'mv_help_title') : '');
    say(a, '!help'); yield 0.3;
    if (!/COMMANDS 1\//.test(card())) throw new Error('!help: no popup on mv_help ("' + card() + '", info card "' + textOf(a.slot, 'mv_info_title') + '")');
    say(a, '!help 3'); yield 0.3;
    if (!/COMMANDS 3\//.test(card())) throw new Error('!help 3 showed "' + card() + '"');
    for (let k = 1; k <= 5; k++) if (textOf(a.slot, 'mv_help_l' + k).length > 34) throw new Error('popup line ' + k + ' too long');
    yield CONFIG.GAME.HELP_SECS + 1;
    if (shows(a.slot, 'mv_help')) throw new Error('the help popup did not time out');
    if (chatSince(t0, /./).length) throw new Error('!help wrote to chat: ' + chatSince(t0, /./).map((m) => m.text).join(' | ').slice(0, 160));
    hit('!help: popup pages, timed out, 0 chat lines');
  });
  // (3) the majority rule (skink52, 23 Dec): one man takes any flag, the side with more men moves the bar by the men it has more, even = still
  piece('capture rule: the majority', 22, function* () {
    yield after('round phases: prep -> battle');
    const f = D.flags.find((x) => x.id === 'd'), C = CONFIG.CONQUEST, unit = 1 / C.CAPTURE_SECONDS, L = f.id.toUpperCase();
    const us = [], pv = [];
    for (let i = 0; i < 4; i++) us.push(yield* soldier(3, us));
    for (let i = 0; i < 3; i++) pv.push(yield* soldier(2, pv));
    const mine = [...us, ...pv], t0 = time, pos0 = Object.assign({}, f.pos);
    const spot = (k) => ({ x: f.pos.x + 60 + 30 * k, y: f.pos.y + 20, z: f.pos.z });
    const clear = (keep) => {
      for (const c of everyone()) if (!mine.includes(c) && c.pawn.hp > 0 && d2(c.pawn.pos, f.pos) < f.r + 200) putAt(c, { x: f.pos.x + f.r + 900, y: f.pos.y + f.r + 900 });
      for (const c of mine) if (!keep.includes(c)) putAt(c, { x: f.pos.x + f.r + 700 + 40 * mine.indexOf(c), y: f.pos.y });
    };
    function* hold(keep, secs) { for (let i = 0; i < secs * 8; i++) { clear(keep); keep.forEach((c, k) => putAt(c, spot(k))); yield 0.125; } }
    const set = (owner, prog, cap) => { f.owner = owner; f.prog = prog; f.capTeam = cap; };
    // nUs against nPv in the circle: the bar's speed in men, the state, the word on the strip, each side's prompt
    function* look(nUs, nPv, owner, prog, cap, men, state, word, usSays, pvSays) {
      const keep = [...us.slice(0, nUs), ...pv.slice(0, nPv)], what = nUs + ' US : ' + nPv + ' PAVN on a flag of side ' + owner;
      yield* hold([], 0.5); set(owner, prog, cap); yield* hold(keep, 0.75);
      if (f.n[3] !== nUs || f.n[2] !== nPv) throw new Error(what + ': the script counts ' + f.n[3] + ' : ' + f.n[2]);
      const a = f.prog, ta = D.game.flagAt; yield* hold(keep, 1); const got = (f.prog - a) / Math.max(0.25, D.game.flagAt - ta) / unit;
      if (Math.abs(got - men) > 0.12 * Math.max(1, Math.abs(men)) + 0.02) throw new Error(what + ': the bar moves at ' + got.toFixed(2) + ' men, not ' + men + ' (' + a.toFixed(2) + ' -> ' + f.prog.toFixed(2) + ' in ' + (D.game.flagAt - ta).toFixed(2) + ' s, owner ' + f.owner + ', ' + f.n[3] + ' : ' + f.n[2] + ')');
      if (f.state !== state) throw new Error(what + ': state ' + f.state + ', not ' + state);
      const fight = word === 'DEFENDING' ? 'defend' : word === 'CONTESTED' ? 'contest' : '';
      for (const c of [us[0], pv[0]]) {
        if (textOf(c.slot, 'mv_fst_' + f.id) !== word) throw new Error(what + ': side ' + c.team + ' sees "' + textOf(c.slot, 'mv_fst_' + f.id) + '" on the strip, not "' + word + '"');
        for (const k of ['defend', 'contest']) if (shows(c.slot, 'mv_flag_' + f.id, k) !== (k === fight)) throw new Error(what + ': the badge\'s ' + k + ' is ' + !(k === fight));
      }
      for (const [c, want, n] of [[us[0], usSays, nUs], [pv[0], pvSays, nPv]]) if (n && !want.test(textOf(c.slot, 'mv_prompt_text'))) throw new Error(what + ': side ' + c.team + ' reads "' + textOf(c.slot, 'mv_prompt_text') + '", not ' + want);
    }
    const cap = (x) => new RegExp('^CAPTURING \\d+%' + (x > 1 ? '  x' + x : '') + '$'), hurt = /^UNDER ATTACK  \d+%$/, con = /^CONTESTED$/, def = new RegExp('^DEFENDING ' + L + '(  \\d+%)?$');
    const back = -3 * C.DECAY / unit;
    yield* look(1, 0, 0, 0, 0, 1, 'capturing', 'CAPTURING', cap(1));                        // alone, on a flag that needed two men until mv-1.8
    yield* look(1, 0, 2, 0.1, 3, 1, 'capturing', 'CAPTURING', cap(1));
    yield* look(1, 1, 2, 0.3, 3, 0, 'blocked', 'DEFENDING', con, def);
    yield* look(2, 1, 2, 0.1, 3, 1, 'capturing', 'CAPTURING', cap(1), hurt);
    yield* look(3, 1, 2, 0.1, 3, 2, 'capturing', 'CAPTURING', cap(2), hurt);
    yield* look(3, 0, 2, 0.1, 3, 3, 'capturing', 'CAPTURING', cap(3));
    yield* look(4, 0, 2, 0.1, 3, 3, 'capturing', 'CAPTURING', cap(3));                      // at most CAPTURE_MAX
    yield* look(4, 1, 2, 0.1, 3, 3, 'capturing', 'CAPTURING', cap(3), hurt);                // min(max, own - enemy), not min(max, own) - enemy
    yield* look(3, 3, 2, 0.3, 3, 0, 'blocked', 'DEFENDING', con, def);
    yield* look(1, 2, 2, 0.9, 3, back, 'blocked', 'DEFENDING', con, def);                   // more defenders: it falls back though he still stands there
    yield* look(1, 1, 3, 0.3, 2, 0, 'blocked', 'DEFENDING', def, con);                      // the same for PAVN on a US flag
    yield* look(1, 2, 3, 0.1, 2, 1, 'capturing', 'CAPTURING', hurt, cap(1));
    yield* look(1, 3, 3, 0.1, 2, 2, 'capturing', 'CAPTURING', hurt, cap(2));
    yield* look(2, 1, 3, 0.9, 2, back, 'blocked', 'DEFENDING', def, con);
    yield* look(1, 1, 0, 0.3, 3, 0, 'contested', 'CONTESTED', con, con);                    // a neutral flag
    yield* look(1, 2, 0, 0.5, 3, -1, 'capturing', 'CAPTURING', /^ENEMY CAPTURING$/, /^CLEARING \d+%$/);     // PAVN takes the US bar down first
    // one man is enough at every flag
    for (const g of D.flags) {
      const was = [g.owner, g.prog, g.capTeam]; let up = false; g.owner = 0; g.prog = 0; g.capTeam = 0;
      for (let i = 0; i < 12 && !up; i++) {
        for (const c of everyone()) if (c !== us[0] && c.pawn.hp > 0 && d2(c.pawn.pos, g.pos) < g.r + 200) putAt(c, { x: g.pos.x + g.r + 900, y: g.pos.y + g.r + 900 });
        putAt(us[0], { x: g.pos.x + 60, y: g.pos.y + 20, z: g.pos.z }); yield 0.125; up = g.state === 'capturing' && g.capTeam === 3 && g.prog > 0 && g.n[3] === 1; }
      if (!up) throw new Error('one man at flag ' + g.id + ': ' + g.state + ', ' + g.n[3] + ' : ' + g.n[2] + ', ' + g.prog.toFixed(3));
      [g.owner, g.prog, g.capTeam] = was; }
    // a man dies in the circle: from the next look on he does not count, 2 : 1 becomes 1 : 1
    // (review 24 Dec: the flag's own gun stands inside its area again, on the temple terrace: an AI gunner sent to it counted as a man. Nobody may man it here)
    const flagGuns = D.mounts.filter((m) => m.flag === f); for (const m of flagGuns) m.team = 9;
    yield* hold([], 0.5); set(2, 0.1, 3); yield* hold([us[0], us[1], pv[0]], 1);
    if (f.state !== 'capturing') throw new Error('2 : 1 before the death: ' + f.state);
    us[1].god = false; P(us[1]).protectUntil = 0; us[1].pawn.TakeDamage({ damage: 500, damageTypes: DT.BULLET, attacker: pv[2].pawn }); const out = function* (secs) { for (let i = 0; i < secs * 8; i++) { clear([us[0], us[1], pv[0]]); yield 0.125; } };      // (review 24 Dec: nobody else in the circle while it waits)
    yield* out(0.625); const pd = f.prog; yield* out(0.75);
    if (us[1].pawn.hp > 0 && P(us[1]).deployed && P(us[1]).here === f.id) throw new Error('the man shot in the circle lives');
    if (f.n[3] !== 1 || f.state !== 'blocked' || Math.abs(f.prog - pd) > 1e-6) throw new Error('after a death in the circle: ' + f.n[3] + ' : ' + f.n[2] + ', ' + f.state + ', ' + pd.toFixed(3) + ' -> ' + f.prog.toFixed(3));
    for (const m of flagGuns) m.team = 0;
    us[1].god = true;
    // who gets the capture: every man of the taking side inside, nobody of the other side though he stands there; both announcements
    yield until(() => alive(us[1]) && P(us[1]).deployed, 'the shot man back', 40);
    yield* hold([], 0.5); set(2, 0.93, 3); const c0 = mine.map((c) => P(c).caps), n0 = D.stats.captures;
    const inside = [us[0], us[2], pv[0]];
    const said = { 2: '', 3: '' }, hear = () => { said[3] += '|' + (shows(us[0].slot, 'mv_announce') ? textOf(us[0].slot, 'mv_an_title') : ''); said[2] += '|' + textOf(pv[0].slot, 'mv_an_title'); };
    for (let i = 0; i < 40 && f.owner !== 3; i++) yield* hold(inside, 0.125);
    if (f.owner !== 3 || D.stats.captures < n0 + 1) throw new Error('2 : 1 did not take ' + f.id + ' (progress ' + f.prog.toFixed(2) + ')');
    mine.forEach((c, i) => { const want = c === us[0] || c === us[2] ? 1 : 0; if (P(c).caps - c0[i] !== want) throw new Error('human ' + c.slot + ' of side ' + c.team + ' got ' + (P(c).caps - c0[i]) + ' captures, not ' + want); });
    for (let i = 0; i < 32; i++) { hear(); yield 1 / 64; }      // (a third flag starts the enemy's bleed in the same tick, and its title goes over this one: 60_conquest tickTickets)
    if (!/CAPTURED|PAVN IS BLEEDING/.test(said[3])) throw new Error('no CAPTURED announcement ("' + textOf(us[0].slot, 'mv_an_title') + '")');
    if (!/LOST|TOOK|WE ARE BLEEDING/.test(said[2])) throw new Error('the other side was not told ("' + textOf(pv[0].slot, 'mv_an_title') + '")');
    if (!CONFIG.CHAT.CAPTURES && chatSince(t0, /took/).length && everyone().every((c) => c.bot || !loading.has(c.slot))) throw new Error('a capture went to chat with every screen up');
    if (snd('cap_us') === 0) throw new Error('the US capture call did not play');
    // a man in a helicopter over the flag does not count (the circle is put under his airframe for a moment)
    const h = D.helis[3].find((x) => x.state === 'ready' || x.state === 'pad' || (x.state !== 'flying' && x.state !== 'wreck')), seat = h ? h.seats.findIndex((q, i) => i > 0 && q.slot < 0) : -1;
    if (h && seat > 0 && D.fn.enterHeli(P(us[2]), us[2].pawn, h, seat)) {
      f.pos.x = us[2].pawn.pos.x; f.pos.y = us[2].pawn.pos.y; f.pos.z = us[2].pawn.pos.z; yield 0.6; const here = P(us[2]).here, on = !!P(us[2]).heli; Object.assign(f.pos, pos0);
      if (on && here) throw new Error('a man in a helicopter counts at the flag');
      if (on) hit('capture rule: a man in a helicopter does not count');
      D.fn.unseat(P(us[2]), us[2].pawn, 'use');
    }
    // the same for PAVN on a US flag
    yield* hold([], 0.5); set(3, 0.93, 2); const c1 = mine.map((c) => P(c).caps);
    for (let i = 0; i < 40 && f.owner !== 2; i++) yield* hold([pv[0], pv[1], us[0]], 0.125);
    if (f.owner !== 2) throw new Error('2 PAVN : 1 US did not take ' + f.id);
    mine.forEach((c, i) => { const want = c === pv[0] || c === pv[1] ? 1 : 0; if (P(c).caps - c1[i] !== want) throw new Error('PAVN takes: human ' + c.slot + ' of side ' + c.team + ' got ' + (P(c).caps - c1[i]) + ' captures, not ' + want); });
    hit('capture rule: 1:0, 1:1, 2:1, 3:1, 3:0, 4:0, 4:1, 3:3, 1:2, the same against PAVN, one man at every flag, neutral 1:1 and 1:2, a death inside, the capture to the takers inside');
    for (const c of mine) putAt(c, baseSpot(c.team, mine.indexOf(c)));
  });
  // (4) waves: two men killed a second apart go with the side's first real wave at or after their death + LOBBY_RESPAWN, and together
  // when no wave falls between them. Fix pass 16 Dec: run with the shipped WAVE values (it used to force BASE = CAP = 14, which hid
  // that max(death + 5, next wave) sent most men alone at the shipped 4-10 s period).
  piece('wave reinforcements', 40, function* () {
    yield after('capture rule: the majority');
    const LR = CONFIG.LOBBY_RESPAWN, TICK = 1 / 64;
    const a = yield* soldier(2), b = yield* soldier(2, [a]);
    // (S5 round 3) both stay god until the test shoots them, as c below: with god off during the wait for a wave, a bot killed slot 10
    // first, he was already in the briefing room when the test shot him, the shot did nothing, and the piece timed out (overhaul1 run)
    // the winning side waits HOLD_WAIT s longer, whichever it is; with fewer than HOLD_FLAGS flags nothing differs
    { const W = CONFIG.GAME.WAVE, was = D.flags.map((f) => f.owner), per = (tm, n) => { D.flags.forEach((f, i) => { f.owner = i < n ? tm : 0; }); return D.fn.wavePeriod(tm); };
      try { for (const tm of [2, 3]) { const p0 = per(tm, 0); if (per(tm, W.HOLD_FLAGS - 1) !== p0 || Math.abs(per(tm, W.HOLD_FLAGS) - p0 - 4) > 1e-9 || Math.abs(per(tm, 5) - p0 - 4) > 1e-9 || p0 > W.CAP) throw new Error('side ' + tm + ': wave ' + p0 + ' s, with 3 flags ' + per(tm, 3)); } }
      finally { D.flags.forEach((f, i) => { f.owner = was[i]; }); } }
    const waves = []; let last = D.game.wave[2];
    const watch = () => { if (D.game.wave[2] !== last) { waves.push(time); last = D.game.wave[2]; } };
    yield until(() => { watch(); return waves.length >= 1; }, 'a T wave', 20);
    const period = D.game.wave[2] - time;
    a.god = false; const pa = a.pawn; P(a).protectUntil = 0; pa.TakeDamage({ damage: 500, damageTypes: DT.BULLET });
    const t1 = time; yield until(() => { watch(); return time >= t1 + 1; }, 'a second', 3);
    b.god = false; const pb = b.pawn; P(b).protectUntil = 0; pb.TakeDamage({ damage: 500, damageTypes: DT.BULLET });
    yield until(() => { watch(); return a.pawn !== pa && b.pawn !== pb; }, 'both respawned in the briefing room', 6);
    const ea = P(a).waveFrom, eb = P(b).waveFrom;
    yield 0.25;
    if (!/DEPLOY IN/.test(textOf(a.slot, 'mv_brief_count'))) throw new Error('the briefing card showed "' + textOf(a.slot, 'mv_brief_count') + '"');
    let ta = 0, tb = 0;
    yield until(() => { watch(); if (!ta && P(a).deployed) ta = time; if (!tb && P(b).deployed) tb = time; return ta && tb; }, 'both deployed', 30);
    const first = (e) => waves.find((w) => w - TICK >= e - 1e-6);      // (watch() sees a wave one tick after it)
    const wa = first(ea), wb = first(eb);
    if (wa === undefined || wb === undefined) throw new Error('no wave after the deaths (waves ' + waves.map((w) => w.toFixed(2)).join(' ') + ')');
    if (Math.abs(ta - wa) > 0.06 || Math.abs(tb - wb) > 0.06) throw new Error('deployed at ' + ta.toFixed(2) + ' / ' + tb.toFixed(2) + ', their first waves at ' + wa.toFixed(2) + ' / ' + wb.toFixed(2) + ' (earliest ' + ea.toFixed(2) + ' / ' + eb.toFixed(2) + ')');
    if (wa === wb && Math.abs(ta - tb) > 0.06) throw new Error('same wave, deployed apart: ' + ta.toFixed(2) + ' / ' + tb.toFixed(2));
    if (ta < ea - 0.05 || tb < eb - 0.05) throw new Error('deployed before death + LOBBY_RESPAWN');
    // a man who dies with the next wave too close waits for the first wave after his LOBBY_RESPAWN
    const c = yield* soldier(3);
    yield until(() => D.game.wave[3] - time < 1.5 && D.game.wave[3] - time > 0.5, 'a CT wave about to go', 20);
    c.god = false;              // (not before: killed by the bots during the wait, he was in the briefing room when the test shot him)
    const pc = c.pawn; pc.TakeDamage({ damage: 500, damageTypes: DT.BULLET });
    yield until(() => c.pawn !== pc, 'his respawn', 6);
    const rs = time, dc = P(c).deployAt, Pc = Math.max(CONFIG.GAME.WAVE.MIN, Math.min(CONFIG.GAME.WAVE.CAP, CONFIG.GAME.WAVE.BASE + 64 * CONFIG.GAME.WAVE.PER)) + CONFIG.GAME.WAVE.HOLD_WAIT;
    if (dc < rs + LR - 0.05 || dc > rs + LR + Pc + 0.05) throw new Error('late death: deployAt ' + dc.toFixed(2) + ', reset ' + rs.toFixed(2) + ', next wave ' + D.game.wave[3].toFixed(2));
    hit('waves (shipped WAVE, period ' + period.toFixed(1) + ' s): deaths 1 s apart deployed at ' + (ta - t1).toFixed(1) + ' / ' + (tb - t1).toFixed(1) + ' s' + (wa === wb ? ', together' : ' (a wave fell between them)') + '; a late death waited ' + (dc - rs).toFixed(1) + ' s');
  });
  // (5) an emplaced gun: at the grips on the ground, drawn at alpha 254 (0 on the quad), the rounds meet the screen centre, the sight
  piece('emplaced gun: stand, convergence, sight', 30, function* () {
    yield after('round phases: prep -> battle');
    const m = need(D.mounts.find((x) => x.kind !== 'quad50' && (x.team === 3 || x.team === 0) && x.user < 0), 'a free CT / neutral M2 or DShK');
    const a = yield* soldier(3);
    putAt(a, m.seat.pos); press(a, IN.USE); yield 0.4;
    if (P(a).mount !== D.mounts.indexOf(m)) throw new Error('could not man ' + m.name);
    const G = m.geo, back = (yaw) => { const r = yaw * Math.PI / 180; return { x: m.pos.x - Math.cos(r) * G.standBack, y: m.pos.y - Math.sin(r) * G.standBack }; };
    const stand = (yaw, what) => {
      const s = back(yaw), p = a.pawn.pos, off = Math.hypot(p.x - s.x, p.y - s.y);
      if (off > 3 + G.standBack * Math.sin(CONFIG.GAME.MOUNT_FOLLOW * Math.PI / 180)) throw new Error(what + ': the gunner stands ' + Math.round(off) + ' u from the grips (' + G.standBack + ' u behind the pintle)');
      if (p.z > m.pos.z || p.z < m.pos.z - 120) throw new Error(what + ': feet at z ' + Math.round(p.z) + ', the pintle at ' + Math.round(m.pos.z));
    };
    stand(m.aimYaw, 'on the gun');
    if (a.pawn.alpha !== (G.hide ? 0 : 254)) throw new Error('render alpha ' + a.pawn.alpha + ' on the gun');
    if (a.pawn.mt !== 0) throw new Error('the gunner is not frozen');
    // traverse: he walks round behind it
    const yaw = m.yaw0 + Math.min(20, m.cone - 5);
    a.pawn.eye = { pitch: 4, yaw, roll: 0 }; yield 0.5;
    stand(m.aimYaw, 'after a ' + Math.round(yaw - m.yaw0) + ' degree traverse');
    // fix pass 16 Dec: a stand point inside something solid (the sandbag horseshoe) is not used; he stays at the last clear one
    const yb = m.yaw0 - Math.min(20, m.cone - 5), sb = back(yb), before = { ...a.pawn.pos };
    if (m.clear) m.clear.clear();          // (overhaul 4 integration: a traverse earlier in the round cached that step as clear)
    mockBlocks.push({ x: sb.x, y: sb.y, r: 14 });
    a.pawn.eye = { pitch: 4, yaw: yb, roll: 0 }; yield 0.5;
    mockBlocks.length = 0;
    if (Math.hypot(a.pawn.pos.x - sb.x, a.pawn.pos.y - sb.y) < 10) throw new Error('the gunner was put on a blocked stand point');
    if (Math.abs(wrap(m.aimYaw - yb)) > 1) throw new Error('the gun did not turn on while the stand point was blocked (aim ' + m.aimYaw.toFixed(1) + ')');
    if (!(D.stats.mountStandBlocked > 0)) throw new Error('the blocked stand point was not detected');
    a.pawn.eye = { pitch: 4, yaw, roll: 0 }; yield 0.5;
    stand(m.aimYaw, 'back on a clear traverse');
    // convergence: the screen centre (the FOLLOW camera ray) and the barrel line hit the same point (the first pitch that meets ground inside 2700 u, the gun not at a stop)
    let rc = null;
    for (const pit of [4, 7, 10, 14, 18, 24, 30]) {
      a.pawn.eye = { pitch: pit, yaw, roll: 0 };
      const r = yaw * Math.PI / 180, pr = pit * Math.PI / 180, f3 = { x: Math.cos(pr) * Math.cos(r), y: Math.cos(pr) * Math.sin(r), z: -Math.sin(pr) };
      const cam = { x: m.pos.x - f3.x * G.camBack, y: m.pos.y - f3.y * G.camBack, z: m.pos.z + G.camUp - f3.z * G.camBack };
      const at3 = (s) => ({ x: cam.x + f3.x * s, y: cam.y + f3.y * s, z: cam.z + f3.z * s });
      rc = traceLine({ start: at3(G.camBack + 60), end: at3(CONFIG.MOUNT.RANGE), ignorePlayers: true });
      yield 0.25;
      if (rc.didHit && rc.fraction > 0 && Math.hypot(rc.end.x - m.pos.x, rc.end.y - m.pos.y) < 2700 && !m.limit) break;
      rc = null;
    }
    if (!rc) throw new Error('no pitch inside the arc puts the screen centre on the ground within 2700 u');
    const ar = m.aimYaw * Math.PI / 180, ap = m.aimPitch * Math.PI / 180, b3 = { x: Math.cos(ap) * Math.cos(ar), y: Math.cos(ap) * Math.sin(ar), z: -Math.sin(ap) };
    const L3 = Math.hypot(rc.end.x - m.pos.x, rc.end.y - m.pos.y, rc.end.z - m.pos.z);
    const miss = Math.hypot(m.pos.x + b3.x * L3 - rc.end.x, m.pos.y + b3.y * L3 - rc.end.y, m.pos.z + b3.z * L3 - rc.end.z);
    if (miss > Math.max(12, L3 * 0.006)) throw new Error('the barrel line misses the screen-centre point by ' + Math.round(miss) + ' u at ' + Math.round(L3) + ' u');
    // a man standing at the screen-centre point is hit
    const foe = need(everyone().find((c) => c.team === 2 && c.bot && c.pawn.hp > 0 && P(c) && P(c).deployed && !P(c).heli && P(c).mount < 0), 'a T bot');
    grab(foe);      // (he stands still between two putAt)
    const fp = foe.pawn, hp0 = fp.hp, gs0 = D.stats.gunShots, puffs0 = D.stats.impactPuffs;
    a.hold = IN.ATTACK;
    // (PT9 mockfix, 22 Dec) the man stands where the screen-centre line crosses his body, not where it meets the ground at his feet: the
    // stand-in engine's hit volume is a 26 u sphere 40 u over the feet, so a line through the foot point misses it by 40 cos(pitch) u
    // (seed 11: 2720 u at 13.7 deg down, 14 rounds, 7 ground puffs, no hit; it passed only when the spread lifted a round into it)
    const ey = a.pawn.eye, cr = ey.yaw * Math.PI / 180, cp = ey.pitch * Math.PI / 180, f3b = { x: Math.cos(cp) * Math.cos(cr), y: Math.cos(cp) * Math.sin(cr), z: -Math.sin(cp) };
    let manAt = { x: rc.end.x, y: rc.end.y };
    for (let sb2 = 0; sb2 <= 600; sb2 += 5) { const q = { x: rc.end.x - f3b.x * sb2, y: rc.end.y - f3b.y * sb2, z: rc.end.z - f3b.z * sb2 }; if (q.z - ground(q.x, q.y) >= 40) { manAt = q; break; } }
    for (let i = 0; i < 16 && fp.hp >= hp0 && foe.pawn === fp; i++) { putAt(foe, { x: manAt.x, y: manAt.y, z: ground(manAt.x, manAt.y) }); yield 0.125; }
    a.hold = 0;
    if (foe.pawn === fp && fp.hp >= hp0) throw new Error('2 s of fire at the screen centre did not hit a man standing there (' + Math.round(L3) + ' u; ' + m.name + ' at ' + Math.round(m.pos.x) + ',' + Math.round(m.pos.y) + ', point ' + Math.round(rc.end.x) + ',' + Math.round(rc.end.y) + ',' + Math.round(rc.end.z) + ', ground there ' + Math.round(ground(rc.end.x, rc.end.y)) + ', trace hit ' + (rc.hitEntity ? (rc.hitEntity.name || rc.hitEntity.cls || '?') : 'world') + ', foe at ' + Math.round(fp.pos.z) + ', foe cover ' + ((P(foe).protectUntil || 0) - time).toFixed(1) + ' base ' + !!P(foe).protectBase + ' kind ' + P(foe).coverKind + ', god ' + foe.god + ', engine dmg ' + stats.dmg + ', shots in the window ' + (D.stats.gunShots - gs0) + ', puffs ' + (D.stats.impactPuffs - puffs0) + ', on the gun ' + (P(a).mount === D.mounts.indexOf(m)) + ', aim ' + m.aimYaw.toFixed(1) + '/' + m.aimPitch.toFixed(1) + ', limit ' + m.limit + ', foe hp ' + fp.hp + ' team ' + P(foe).team + ', gunner team ' + P(a).team + ')');
    // the sight: reticle up and the bore pip on screen
    yield 0.1;
    if (!xhairUp(a)) throw new Error('no reticle on the emplaced gun');
    if (!shows(a.slot, 'mv_pbore', 'on')) throw new Error('no bore pip on the emplaced gun');
    // the view past the arc: "limit"
    a.pawn.eye = { pitch: 4, yaw: m.yaw0 + m.cone + 25, roll: 0 }; yield 0.5;
    if (!shows(a.slot, 'mv_xhair', 'xh_limit')) throw new Error('looking past the arc: the reticle is not "limit"');
    // (integration, C16) no knife at the grips (MOUSE1 swung it into the gun); one given anyway is taken at its first swing
    if (a.pawn.weapons.some((w) => /knife/.test(w.n))) throw new Error('a knife in hand at the emplaced gun [' + a.pawn.weapons.map((w) => w.n) + ']');
    { a.pawn.GiveNamedItem('weapon_knife', true); const k = a.pawn.FindWeapon('weapon_knife'), sk0 = D.stats.seatKnife || 0;
      hooks.knife && hooks.knife({ weapon: k, attackType: 0 });
      if (a.pawn.FindWeapon('weapon_knife') || (D.stats.seatKnife || 0) !== sk0 + 1) throw new Error('a knife swung at the emplaced gun was not taken'); }
    press(a, IN.USE); yield 0.5;
    if (P(a).mount >= 0) throw new Error('E did not let go');
    if (!a.pawn.weapons.some((w) => /knife/.test(w.n))) throw new Error('no knife back after the emplaced gun [' + a.pawn.weapons.map((w) => w.n) + ']');
    if (d2(a.pawn.pos, m.seat.pos) > 4 || a.pawn.alpha !== 255 || a.pawn.mt !== 2) throw new Error('after the gun: ' + Math.round(d2(a.pawn.pos, m.seat.pos)) + ' u from the seat spot, alpha ' + a.pawn.alpha + ', move type ' + a.pawn.mt);
    if (xhairUp(a)) throw new Error('the reticle stayed up after the gun');
    hit('emplaced gun: at the grips, barrel ' + miss.toFixed(1) + ' u off the screen centre at ' + Math.round(L3) + ' u, hit, limit reticle, no knife (a given one taken), clean exit, knife back');
  });
  // (23 Dec, 09_cfg_guns.js) every kind of mount is heard, from two emitters; the anti-air guns turn all the way round and up, never down onto their own
  // base, hit where the cross is, and both sides' guns need the same number of hits on the other side's gunship
  piece('mounts: reports of every kind, the anti-air arc, zpu4 against quad50', 100, function* () {
    yield after('emplaced gun: stand, convergence, sight');
    const count = (n) => { const e = world.get(n); return (e && e.inputs.StartSound) || 0; }, done = [];
    for (const kind of ['m2', 'dshk', 'quad50', 'zpu4']) {
      const m = D.mounts.find((x) => x.kind === kind && x.team) || D.mounts.find((x) => x.kind === kind); if (!m) { if (kind === 'zpu4' && !zpuMount) continue; throw new Error('no ' + kind + ' on the map'); }
      const team = m.team || 3, a = yield* soldier(team);
      // (review 24 Dec: on about one seed in three somebody stood at this gun just then: a man leaves it first, an AI gunner makes way for a man)
      for (let k = 0; k < 8 && P(a).mount !== D.mounts.indexOf(m); k++) { const u = m.user >= 0 && m.user !== a.slot ? everyone().find((c) => c.slot === m.user) : null; if (u && !u.bot) { press(u, IN.USE); yield 0.3; putAt(u, { x: m.seat.pos.x + 400, y: m.seat.pos.y }); } putAt(a, m.seat.pos); yield 0.1; if (P(a).mount !== D.mounts.indexOf(m)) press(a, IN.USE); yield 0.4; }
      if (P(a).mount !== D.mounts.indexOf(m)) throw new Error('could not man ' + m.name + ' (' + kind + ')');
      if (!textOf(a.slot, 'mv_gun_name').startsWith(m.K.name)) throw new Error('the gun box reads "' + textOf(a.slot, 'mv_gun_name') + '"');
      const cam = (pit, yaw) => { a.pawn.eye = { pitch: pit, yaw, roll: 0 }; }, own = 'mv_mount_snd_' + m.n;
      cam(-6, m.yaw0); yield 0.2;
      Object.assign(m.st, { heat: 0, locked: false, reloadAt: 0, ammo: m.K.belt });      // (somebody fired it before)
      const s0 = m.st.shots, o0 = count(own), k0 = count(m.stock), ev = m.stock && world.get(m.stock).soundEvent;
      a.hold = IN.ATTACK; yield 1; a.hold = 0;
      const n = m.st.shots - s0, o = count(own) - o0, k = count(m.stock) - k0, want = Math.floor(n / (m.K.sndEvery || 1));
      if (n < 5 || o < want || k !== o) throw new Error(kind + ' (mount ' + P(a).mount + ', ' + D.game.phase + ', hp ' + a.pawn.hp + ', heat ' + m.st.heat.toFixed(2) + ', reload ' + m.st.reloadAt + ', ammo ' + m.st.ammo + '): ' + n + ' rounds, ' + o + ' reports of ours, ' + k + ' of CS2\'s own (' + (m.stock || 'no second emitter') + ')');
      if (!m.stock || !/^Weapon_/.test(String(ev))) throw new Error(kind + ': second emitter "' + m.stock + '" plays "' + ev + '"');
      let arc = '';
      if (m.K.aa) {
        const sent = [];
        for (const dy of [0, 60, 120, 179, -170, -100, -30, 0]) {          // once round and back
          cam(-30, m.yaw0 + dy); yield 0.1;
          if (Math.abs(wrap(m.aimYaw - m.yaw0 - dy)) > 0.6 || m.limit) throw new Error(kind + ' does not follow to ' + dy + ' deg (aim ' + wrap(m.aimYaw - m.yaw0).toFixed(1) + ')');
          if (Math.abs(wrap(world.get(m.name).ang.yaw - m.aimYaw)) > 0.5) throw new Error('the gun part stands at another yaw than the aim');
          sent.push(m.sentYaw);
        }
        for (let i = 1; i < sent.length; i++) if (Math.abs(sent[i] - sent[i - 1]) > 181) throw new Error('the gun turned ' + Math.round(sent[i] - sent[i - 1]) + ' deg in one step');
        cam(-80, m.yaw0 + 40); yield 0.1; if (Math.abs(m.aimPitch + 80) > 1.5) throw new Error(kind + ' reaches only ' + (-m.aimPitch).toFixed(0) + ' deg up');
        const A = m.K.arc; cam(40, m.yaw0); yield 0.1; const front = m.aimPitch; cam(40, m.yaw0 + 170); yield 0.1; const rear = m.aimPitch;
        if (Math.abs(front - A.down) > 0.1 || Math.abs(rear + A.lift) > 0.1 || !m.limit) throw new Error(kind + ': lowest ' + front.toFixed(1) + ' deg in front, ' + rear.toFixed(1) + ' behind');
        if (!shows(a.slot, 'mv_xhair', 'xh_limit')) throw new Error('held off its own base: the reticle is not "limit"');
        arc = ', all round, 80 up, ' + front + ' down in front, never under ' + (-rear) + ' up over the base';
      }
      press(a, IN.USE); yield 0.4; if (P(a).mount >= 0) throw new Error('E did not let go of ' + kind);
      a.stunt = ''; done.push(kind + ' ' + n + ' rounds / ' + o + ' + ' + k + arc);
    }
    const K = CONFIG.MOUNT.KINDS, H = CONFIG.HELI_MODELS, q = H.hip_gun.HEALTH / K.quad50.heli / (1 / K.quad50.interval), z = H.apache.HEALTH / K.zpu4.heli / (1 / K.zpu4.interval);
    if (Math.abs(q / z - 1) > 0.05) throw new Error('quad .50 on the Mi-8TV ' + q.toFixed(2) + ' s, ZPU-4 on the AH-64 ' + z.toFixed(2) + ' s');
    hit('mounts: ' + done.join('; ') + '; a gunship lasts ' + q.toFixed(2) + ' / ' + z.toFixed(2) + ' s of hits');
    // a bot's choice: at an anti-air gun the helicopter goes before the man; a man under the lowest line over the base is no target
    const m = D.mounts.find((x) => x.kind === 'quad50'), h = D.helis[2][0], keep = [h.state, h.pos], man = everyone().find((c) => c.team === 2 && c.pawn.hp > 0 && P(c) && P(c).deployed && !P(c).heli && P(c).mount < 0);
    if (man && h.ent) {
      grab(man); const r = m.yaw0 * Math.PI / 180, at = (d, up, s) => ({ x: m.pos.x + Math.cos(r) * d * s, y: m.pos.y + Math.sin(r) * d * s, z: m.pos.z + up }), low = (yaw) => D.fn.mountDown(m, yaw);
      {                                       // (the airframe is lent for one call, in one tick)
        const spot = at(1200, 0, 1); putAt(man, { ...spot, z: ground(spot.x, spot.y) }); yield 2 / 64;
        keep[0] = h.state; keep[1] = h.pos;
        h.state = 'flying'; h.pos = at(2500, 900, 1); const t = D.fn.aiPickTarget(m.pos, m.yaw0, m.cone, m.up, low, 3, true); h.state = keep[0]; h.pos = keep[1];
        if (!t || t.id < 100) throw new Error('an AA bot picks ' + JSON.stringify(t) + ' over a helicopter in reach');
        hit('AA bot: the helicopter first');
      }
    }
  });
  // (6) the HUD call budget: with BUDGET 1 every sight draw waits (counted); back at 600 the held sight catches up within a few ticks
  // fix pass 16 Dec (finding 18): the class limit is enforced again at deploy (applyClass) and at a rack (setKit), not only at the pick
  piece('class limits held after the pick', 50, function* () {
    const team = 2, inf = everyone().filter((c) => !c.bot && c.team === team && P(c) && P(c).role === 'infantry');
    // (S5: the limit is the script's own classLimit (S3 classes use max; this read CLASSES.sniper.per, gone since S3, so the count could
    // not fail); with too few humans for SNIPER 5 the limit is lowered for the piece. Plus the rack / kit routes: setKit with a full class,
    // and a field kit ask (clsPick false) checked at the deploy)
    const SC = CONFIG.GAME.CLASSES.sniper, keepMax = SC.max;
    if (inf.length <= D.fn.classLimit(team, 'sniper')) SC.max = Math.max(1, inf.length - 2);
    const lim = D.fn.classLimit(team, 'sniper');
    const others = everyone().filter((c) => c.team === team && P(c) && !inf.includes(c) && P(c).cls === 'sniper').length;
    if (inf.length <= lim - others) { SC.max = keepMax; throw new Error('only ' + inf.length + ' T infantry humans for a SNIPER limit of ' + lim); }
    const keep = inf.map((c) => { const q = P(c); return [q, q.cls, q.clsPick, q.kitNext, new Set(q.unlocks), q.kit]; });
    const restore = () => { for (const [q, cls, pick, kn, un, kit] of keep) { q.cls = cls; q.clsPick = pick; q.kitNext = kn; q.unlocks = un; q.kit = kit; } };
    const d0 = D.stats.classDenied || 0;
    for (const c of inf) { P(c).cls = 'sniper'; P(c).clsPick = true; }
    for (const c of inf) D.fn.applyClass(P(c));
    const left = inf.filter((c) => P(c).cls === 'sniper').length + others;
    restore();
    if (left > lim) { SC.max = keepMax; throw new Error(left + ' SNIPERs kept on a side allowed ' + lim); }
    if ((D.stats.classDenied || 0) <= d0) { SC.max = keepMax; throw new Error('nobody was put back to RIFLEMAN'); }
    // the field route: SNIPER taken without a pick (clsPick false: a rack's kit, a kit asked for) is checked at the deploy too
    for (const c of inf) { P(c).cls = 'sniper'; P(c).clsPick = false; P(c).kit = 'scout'; }
    for (const c of inf) D.fn.applyClass(P(c));
    const left2 = inf.filter((c) => P(c).cls === 'sniper').length + others;
    restore();
    // the rack route: with SNIPER full, setKit to the SSG 08 is refused
    let filled = others; const rk = [];
    for (const c of inf) { const q = P(c); if (filled < lim) { q.cls = 'sniper'; q.kit = 'scout'; filled++; } else rk.push(c); }
    const r = rk[0], ok = r ? D.fn.setKit(P(r), undefined, 'scout', true) : false;
    restore(); SC.max = keepMax;
    if (left2 > lim) throw new Error(left2 + ' SNIPERs (kit route, no pick) kept on a side allowed ' + lim);
    if (!r) throw new Error('no one left over for the rack case');
    if (ok) throw new Error('a rack handed the SSG 08 to a SNIPER past the limit ' + lim);
    hit('class limits: ' + inf.length + ' asked for SNIPER, ' + left + ' kept (limit ' + lim + '); kit route ' + left2 + '; rack past the limit refused');
    yield 0;
  });
  piece('HUD call budget', 60, function* () {
    yield after('emplaced gun: stand, convergence, sight');
    const m = need(D.mounts.find((x) => x.kind !== 'quad50' && (x.team === 2 || x.team === 0) && x.user < 0), 'a free T / neutral gun');
    const a = yield* soldier(2);
    putAt(a, m.seat.pos); press(a, IN.USE); yield 0.4;
    if (P(a).mount !== D.mounts.indexOf(m)) throw new Error('could not man ' + m.name);
    a.pawn.eye = { pitch: 2, yaw: m.yaw0, roll: 0 }; yield 0.5;
    if (!shows(a.slot, 'mv_xhair', 'xh_show')) throw new Error('no "show" reticle before the budget test');
    const B = CONFIG.HUDCFG.BUDGET, h0 = D.stats.hudHeld || 0;
    CONFIG.HUDCFG.BUDGET = 1;
    a.pawn.eye = { pitch: 2, yaw: m.yaw0 + m.cone + 25, roll: 0 };          // the reticle would go "limit": a change that must wait
    yield 1;
    const held = (D.stats.hudHeld || 0) - h0, stuck = !shows(a.slot, 'mv_xhair', 'xh_limit');
    CONFIG.HUDCFG.BUDGET = B;
    if (held < 10) throw new Error('BUDGET 1: only ' + held + ' draws held back');
    if (!stuck) throw new Error('BUDGET 1: the reticle still changed (the sight is not budgeted)');
    yield 0.25;
    if (!shows(a.slot, 'mv_xhair', 'xh_limit')) throw new Error('budget restored: the held sight did not catch up within 0.25 s');
    press(a, IN.USE); yield 0.4;
    hit('HUD budget: ' + held + ' draws held at BUDGET 1, caught up after');
  });
  // (7) a door gunner: the dummy MG in his hands (empty), the sight up while he fires, both gone when he swaps to a rider seat / gets out
  piece('door gunner: held gun, sight, swap', 75, function* () {
    yield after('HUD call budget');
    // (PT9 mockfix, 22 Dec) not an engine-out airframe (boardable() refuses one by design; seed 23: t_1 put down on its pad with the engine
    // out, its pilot still in it, and taken for the free one)
    const free2 = (x) => x.ent && x.state === 'parked' && !x.engineOut && x.seats.some((s) => s.kind === 'gunner' && s.slot < 0) && x.seats.some((s) => s.kind === 'rider' && s.slot < 0);
    yield until(() => D.helis[2].some(free2), 'a parked T helicopter with a free gunner and rider seat', 120);
    // (PT9 mockfix, 22 Dec) the airframe is picked again once the soldier is on foot: soldier() can take seconds (a walk to the base, a
    // class change), and on the 2-pad layout the one free airframe was often gone by then (seed 23: "could not board")
    const a = yield* soldier(2);
    yield until(() => D.helis[2].some(free2), 'a parked T helicopter with a free gunner and rider seat (again)', 60);
    for (const q of humans(2)) if (!q.stunt && jobOf(q) === 'rider' && P(q) && !P(q).heli) grab(q);      // (a rider driver took the seat between the pick and the E)
    const h = D.helis[2].find(free2);
    h.guardUntil = time + 30;
    const gi = h.seats.findIndex((s) => s.kind === 'gunner' && s.slot < 0);
    // (PT9 mockfix, 22 Dec) a spot by the airframe whose E prompt is the helicopter's: on the PT9 layout an emplaced gun or a battery gun
    // stands in reach of the fixed spot beside t_1 and takes the E first (90_main: battery, then mount, then boarding)
    let bp = '';
    for (let k = 0; k < 12; k++) {
      const ang = (100 + k * 30) * Math.PI / 180;
      putAt(a, { x: h.pos.x + Math.cos(ang) * 180, y: h.pos.y + Math.sin(ang) * 180, z: h.pos.z }); yield 0.15;
      bp = textOf(a.slot, 'mv_prompt_text') || ''; if (/GUNNER|RIDE/.test(bp)) break;
    }
    press(a, IN.USE); yield 0.4;
    if (!P(a).heli) throw new Error('could not board (prompt "' + bp + '", ' + h.tag + ' ' + h.state + ', seats ' + JSON.stringify(h.seats.map((q) => q.slot)) + ', owner ' + h.owner + ', cls ' + P(a).cls + ', toast "' + wantText(a, 'mv_toast_text') + '", ' + Math.round(d2(a.pawn.pos, h.pos)) + ' u)');
    for (let k = 0; k < 6 && P(a).heli && P(a).seat !== gi && P(a).heli.seats[P(a).seat].kind !== 'gunner'; k++) { say(a, '!swap'); yield 0.3; }
    if (!P(a).heli || P(a).heli.seats[P(a).seat].kind !== 'gunner') throw new Error('not in the gunner seat');
    const W = CONFIG.HELI.GUNNER_WEAPON[2], w = a.pawn.FindWeapon(W);
    if (CONFIG.HELI.GUNNER_HELD !== 'off' && (!w || w.clip !== 0 || w.reserve !== 0)) throw new Error('the gunner holds no empty ' + W);
    if (P(a).camKind !== 'gun' || a.pawn.cam.mode !== 2) throw new Error('the gunner camera is not at the gun eye (' + P(a).camKind + ')');
    a.pawn.eye = { pitch: 15, yaw: h.yaw + h.M.GUN.yaw, roll: 0 }; a.hold = IN.ATTACK; yield 0.5; a.hold = 0;
    if (!xhairUp(a)) throw new Error('no gunner reticle');
    // the dummy gun never hurts anyone: a knife / MG "hit" from a seated attacker is aborted by the damage guard
    const foe = everyone().find((c) => c.team === 3 && c.pawn.hp > 0 && P(c) && P(c).deployed && !P(c).heli);
    if (foe) { const hp0 = foe.pawn.hp; foe.pawn.TakeDamage({ damage: 30, damageTypes: DT.BULLET, attacker: a.pawn, weapon: w || new Weapon(W, a.pawn) }); if (foe.pawn.hp < hp0) throw new Error('a seated gunner\'s own weapon did damage'); }
    let swapped = false;
    for (let k = 0; k < 6 && P(a).heli && P(a).heli.seats[P(a).seat].kind !== 'rider'; k++) { say(a, '!swap'); yield 0.3; }
    if (P(a).heli && P(a).heli.seats[P(a).seat].kind === 'rider') {
      swapped = true;
      if (a.pawn.FindWeapon(W)) throw new Error('a rider still holds the gunner MG');
      yield 0.75;
      if (xhairUp(a)) throw new Error('a rider still sees the gun reticle');
    }
    press(a, IN.USE); yield 0.4;
    if (P(a).heli) throw new Error('E did not get him out');
    if (P(a).heldGun) throw new Error('heldGun still set on foot');
    hit('door gunner: empty ' + W + ' held, reticle, damage guard' + (swapped ? ', swap to a rider seat clears both' : ''));
  });
  // (8) sim autorotation in the whole world: a human pilot at 1300 u, engine shot out, collective down / flare / cushion, crew out, scuttled
  piece('sim autorotation in game', 90, function* () {
    yield after('door gunner: held gun, sight, swap');
    if (!SIMON()) { hit('autorotation: arcade model, skipped'); return; }
    // a human pilot of either side (the pilot drivers' own): taken over by the test in his seat or as he climbs in
    const pil = (c) => !c.bot && !c.stunt && c.pawn.hp > 0 && P(c) && isAir(P(c)) && P(c).deployed && P(c).heli && P(c).seat === 0 && P(c).heli.state !== 'dead' && !P(c).heli.engineOut;
    yield until(() => everyone().some(pil), 'a human in a pilot seat', 90);
    const a = grab(everyone().find(pil)); a.god = true;
    const hh = P(a).heli;
    hh.guardUntil = time + 120; hh.hp = hh.maxHp;
    if (hh.landed) { a.hold = IN.JUMP; yield until(() => !hh.landed, 'lift-off', 15); }
    const yaw = flatYaw(hh, 3000);
    yield until(() => { a.hold = simKeys(a, hh, { vx: 0, vy: 0, vz: 300, yaw }); return hh.alt > 1300; }, 'climb to 1300', 40);
    yield until(() => { const v = bodyVel(hh, 450, 0); a.hold = simKeys(a, hh, { vx: v.vx, vy: v.vy, vz: (1300 - hh.alt) * 1.2, yaw }); return hh.speed > 380; }, 'cruise', 25);
    const foe = need(enemyOf(a.team), 'an enemy'), lost0 = D.stats.heliLost;
    hh.guardUntil = 0; hh.hp = 10; D.fn.damageHeli(hh, 20, foe.slot, 'rifle');
    if (!hh.engineOut || hh.state !== 'flying') throw new Error('a hit to 0 hp: engine out expected (state ' + hh.state + ', engineOut ' + hh.engineOut + ')');
    hh.guardUntil = time + 60;
    let phase = 'down';
    yield until(() => {
      if (hh.landed || hh.state !== 'flying') { a.hold = 0; return true; }
      const att = (want) => (hh.pitch < want - 2 ? IN.FORWARD : hh.pitch > want + 2 ? IN.BACK : 0);
      if (hh.alt > 900 && phase === 'down') a.hold = (hh.coll > 0.03 ? IN.DUCK : 0) | att(10);
      else if (hh.alt > 350 && hh.speed > 150) { phase = 'flare'; a.hold = (hh.coll > 0.03 ? IN.DUCK : 0) | att(-25); }
      else { phase = 'cushion'; a.hold = (hh.alt < 380 ? IN.JUMP : 0) | att(-5); }
      return false;
    }, 'the autorotation', 60);
    if (!hh.landed) throw new Error('autorotation lost (state ' + hh.state + ')');
    yield until(() => !P(a).heli, 'the crew out', CONFIG.HELI.SIM.ENGINE.SCUTTLE + 4);
    yield until(() => D.stats.heliLost > lost0 || hh.state === 'dead', 'the airframe scuttled', 6);
    hit('sim autorotation: landed, crew out, scuttled');
  });
  // (9) the end: the win screen with the round's data stays up until CS2's new round, then ROUND 2 and a new prep
  piece('end screen until the new round', 110, function* () {
    yield after('sim autorotation in game');
    const r0 = stats.rounds, C = CONFIG.CONQUEST;
    D.game.tickets[2] = 0;
    yield until(() => D.game.phase === 'end', 'the round end', 3);
    const e = D.game.end;
    if (!e || e.winner !== 3 || !e.top || !e.top.length || e.tickets[2] !== 0) throw new Error('game.end ' + JSON.stringify(e).slice(0, 200));
    yield 1.2;
    const hs = everyone().filter((c) => ready(c) && P(c).team);
    for (const c of hs) {
      if (!shows(c.slot, 'mv_end')) throw new Error('human ' + c.slot + ' has no win screen');
      const want = c.team === 3 ? 'VICTORY' : 'DEFEAT';
      if (textOf(c.slot, 'mv_end_title') !== want) throw new Error('human ' + c.slot + ' (team ' + c.team + ') sees "' + textOf(c.slot, 'mv_end_title') + '"');
      if (!/NEXT ROUND IN/.test(textOf(c.slot, 'mv_end_foot'))) throw new Error('win screen foot "' + textOf(c.slot, 'mv_end_foot') + '"');
    }
    if (snd('win_us') === 0) throw new Error('the US win call did not play');
    const over = D.game.overAt;
    let gone = -1;
    yield until(() => { if (stats.rounds > r0) return true; for (const c of hs) if (ctls[c.slot] === c && !shows(c.slot, 'mv_end') && gone < 0) gone = time; return false; }, 'CS2 starting the next round', C.END_DELAY + 10);
    if (gone >= 0) throw new Error('the win screen went at ' + (gone - over).toFixed(1) + ' s, before the new round (END_DELAY ' + C.END_DELAY + ')');
    const kept = time - over;
    yield 0.5;
    if (D.game.phase !== 'prep' || D.game.round !== 2) throw new Error('after the restart: phase ' + D.game.phase + ', round ' + D.game.round);
    yield 1;
    if (!hs.some((c) => ctls[c.slot] === c && /ROUND 2/.test(textOf(c.slot, 'mv_an_title')))) throw new Error('nobody saw "ROUND 2"');
    if (hs.some((c) => ctls[c.slot] === c && shows(c.slot, 'mv_end'))) throw new Error('the win screen is still up in round 2');
    hit('end screen: ' + hs.length + ' screens, kept ' + kept.toFixed(1) + ' s until the new round, ROUND 2 announced');
  });
}
// ------------------------------------------------------------------ overhaul 2 (docs/OVERHAUL_2.md): one helicopter a side, guided missiles,
// the Mi-8TV's guns, aid stations, the pilots' pistols, skins per class, the class popup. Run with enough humans for the walkers
// the pieces borrow (with 6 they run short):
//   node test/mock.mjs 32 420 scenario=overhaul2 humans=20
// It runs the SHIPPED one-a-side numbers (CONFIG.HELI.PER_SIDE 1, RESPAWN 60); the older scenarios keep three a side (see loadScript).
if (SCEN === 'arty4') {
  // ---- overhaul 4, track A: the guns belong to whoever walks up to them (no artillery role); each gun has its own target; a forward
  // observer's mark is what MOUSE1 snaps to and he is credited; a PILOT gets the pilot seat, a rifleman a gunner seat
  const aiGun = (g) => g.crew.some((s) => ctls[s] && ctls[s].bot && P(ctls[s]) && P(ctls[s]).aiRole === 'crew');
  const freeGun = (team, not) => D.guns[team].find((x) => x.aimer < 0 && time >= x.disabledUntil && !aiGun(x) && x !== not) || D.guns[team].find((x) => x.aimer < 0 && time >= x.disabledUntil && x !== not);
  const sit = function* (c, g) {
    g.disabledUntil = 0;        // (fix pass: counter-battery fire can knock the gun out between freeGun and the walk up; the pieces test the sight)
    putAt(c, g.seat.pos); yield 0.1; press(c, IN.USE); yield 0.25;
    // (a crew driver sat down in between; overhaul 6 final fix: anyone (anyone may man a gun since overhaul 4) is held still and asked
    // to leave, and the walker tries once more, also when the first press missed: arty4 "slot 16 did not get the sight (prompt '')")
    if (!P(c).board) {
      if (g.aimer >= 0 && g.aimer !== c.slot && ctls[g.aimer]) { const q = ctls[g.aimer]; if (!q.stunt) { q.stunt = curPiece.name; q.q = []; q.hold = 0; curPiece.actors.push(q); } press(q, IN.USE); yield 0.2; }
      g.disabledUntil = 0; putAt(c, g.seat.pos); yield 0.1; press(c, IN.USE); yield 0.25;
    }
    if (!P(c).board || g.aimer !== c.slot) throw new Error('slot ' + c.slot + ' did not get the sight of ' + g.tag + ' (prompt "' + textOf(c.slot, 'mv_prompt_text') + '")');
    if (P(c).role !== 'infantry') throw new Error('sitting at a gun changed the role to ' + P(c).role);
  };
  const aim = (c, pt) => Object.assign(P(c), uvOf(pt.x, pt.y));
  const zeroSigma = () => { const S = CONFIG.ARTY.SIGMA, keep = { 2: S[2], 3: S[3] }; S[2] = [0, 0]; S[3] = [0, 0]; return () => { S[2] = keep[2]; S[3] = keep[3]; }; };
  const T1 = { x: 0, y: 400 }, T2 = { x: 1800, y: -1200 };
  for (const t of [T1, T2]) t.z = ground(t.x, t.y);
  // (1) a CT rifleman walks up to a howitzer, sits (E), the gun loads itself while he is there, one MOUSE1 lays and fires
  piece('gun: sit, auto-load, one MOUSE1', 5, function* () {
    const a = need(actor(3), 'CT walker'); a.god = true;
    // (24 Dec) both guns can be a crew driver's each for the whole wait: one is asked to leave
    if (!freeGun(3)) { const x = D.guns[3].find((q) => q.aimer >= 0 && ctls[q.aimer] && !ctls[q.aimer].bot && !ctls[q.aimer].stunt); if (x) { const q = ctls[x.aimer]; q.stunt = curPiece.name; q.q = []; q.hold = 0; curPiece.actors.push(q); press(q, IN.USE); x.disabledUntil = 0; x.graceUntil = time + 20; } }
    yield until(() => freeGun(3), 'a free CT gun', 40);
    const g = freeGun(3); g.loaded.length = 0; g.cooldown = 0; g.pick = 'he';
    yield* sit(a, g);
    if (a.pawn.weapons.length !== 0) throw new Error('weapons not put away (integration C16: nothing in hand, not even the knife) at the sight');
    const auto = CONFIG.ARTY.AUTO_LOAD[3];
    yield until(() => g.loaded.length >= 1, 'the CT gun to load itself (' + auto + ' s) while manned', auto + 2);
    hit('auto-load while manned');
    press(a, IN.ATTACK2); yield 0.2;
    if (g.pick !== 'smoke' || g.loaded[0] !== 'smoke') throw new Error('MOUSE2 did not swap to SMOKE (pick ' + g.pick + ', loaded ' + g.loaded.join(',') + ')');
    press(a, IN.ATTACK2); yield 0.2;
    if (g.pick !== 'he' || g.loaded[0] !== 'he' || !P(a).board) throw new Error('MOUSE2 did not swap back to HE (or left the sight)');
    hit('CT sight: MOUSE2 swaps HE / SMOKE');
    const i0 = g.impacts[0]; aim(a, T2); press(a, IN.ATTACK);
    yield until(() => g.impacts[0] !== i0, 'one MOUSE1: lay, fire, land', 25);
    if (!g.target || d2(g.target, T2) > 80) throw new Error('the gun was laid on ' + JSON.stringify(g.target) + ', not the reticle');
    hit('sight: one MOUSE1 lays and fires');
    press(a, IN.USE); yield 0.2;
    if (P(a).board || g.aimer === a.slot) throw new Error('E did not leave the sight');      // (another man may already sit there)
    if (a.pawn.weapons.length < 2) throw new Error('weapons not returned');
  });
  // (2) (23 Dec, skink52: "since the gun auto loads, do we even need the pick up thing?") no round is picked up any more: at the crates, with a man at
  // the sight or without, no prompt speaks of one, E starts nothing, and the rail fills by itself
  piece('no round to pick up at a gun', 40, function* () {
    for (const team of [2, 3]) {
      const b = need(actor(team), 'walker'), c = need(actor(team), 'second walker'); b.god = true; c.god = true;
      yield until(() => freeGun(team), 'a free gun', 40);
      const g = freeGun(team), rack = world.get('mv_rack_' + g.tag).pos; g.loaded.length = 0; g.cooldown = 0; g.graceUntil = time + 40;
      putAt(c, rack); yield 0.3; const alone = textOf(c.slot, 'mv_prompt_text');
      yield* sit(b, g);
      putAt(c, rack); yield 0.3; const beside = shows(c.slot, 'mv_prompt') ? textOf(c.slot, 'mv_prompt_text') : '', v0 = { ...c.pawn.vel }; press(c, IN.USE); yield 0.2;
      if (/ROUND|LOAD|TAKE|CARRY/.test(alone + '|' + beside)) throw new Error('at the crates of ' + g.tag + ': "' + alone + '", with a man at the sight "' + beside + '"');
      if (P(c).board || 'carrying' in P(c) || 'carryEnt' in P(c) || c.pawn.vel.x !== v0.x) throw new Error('E at the crates started something');
      yield until(() => g.loaded.length >= CONFIG.ARTY.MAX_LOAD[team] || g.fireBy >= 0, 'the gun to fill itself', CONFIG.ARTY.MAX_LOAD[team] * CONFIG.ARTY.AUTO_LOAD[team] + 3);
      press(b, IN.USE); yield 0.2; b.stunt = c.stunt = '';
      hit('no round to pick up, the gun fills itself');
    }
  });
  // (3) two launchers, two soldiers, two targets: each gun fires at its own sight's reticle
  piece('two guns, two targets', 70, function* () {
    const b = need(actor(2), 'T walker'), d = need(actor(2), 'second T walker'); b.god = true; d.god = true;
    yield until(() => D.guns[2].filter((x) => x.aimer < 0 && time >= x.disabledUntil).length >= 2, 'two free T launchers', 60);
    const g1 = freeGun(2), g2 = freeGun(2, g1);
    yield* sit(b, g1); yield* sit(d, g2);
    for (const g of [g1, g2]) { g.loaded.length = 0; for (let i = 0; i < CONFIG.ARTY.MAX_LOAD[2]; i++) g.loaded.push('rocket'); g.cooldown = 0; g.disabledUntil = 0; }
    // (22 Dec, seeds 3 / 17 / 41) only the rockets these two men fire count: an AI crew's from before they sat down, or a killstreak salvo
    // that the battery fires by itself, were taken for theirs. Counter-battery fire does not take the launchers out meanwhile (as in sit)
    const undo = zeroSigma(), sets = [[b, g1, new Set()], [d, g2, new Set()]];
    aim(b, T1); aim(d, T2); press(b, IN.ATTACK); press(d, IN.ATTACK);
    try {
      yield until(() => {
        for (const [c, g, own] of sets) { g.disabledUntil = 0; for (const s of D.shells) if (s.g === g && s.firer === c.slot && s.mission === -1) own.add(s); }
        return sets.every(([, , own]) => [...own].some((s) => !D.shells.includes(s)));
      }, 'both launchers to fire and land', 30);
    } finally { undo(); }
    const off = (own, pt) => Math.max(...[...own].map((s) => d2(s, pt))), o1 = off(sets[0][2], T1), o2 = off(sets[1][2], T2);
    if (o1 > 300 || o2 > 300) throw new Error('a gun fired at the other sight\'s target (' + Math.round(o1) + ', ' + Math.round(o2) + ' u off)');
    hit('two guns, two targets');
    press(b, IN.USE); press(d, IN.USE); yield 0.2;
  });
  // (4) a forward observer (any class) holds E on open ground: the mark is what R jumps to at the sight and MOUSE1 snaps to; a kill there credits him
  piece('forward observer mark: snapped and credited', 110, streakOff(function* () {
    // (overhaul 5 integration: on the walled map "two guns, two targets" still held two of the three T walkers at 110 s: "no T gunner")
    yield until(() => pieces.every((x) => x.name !== 'two guns, two targets' || x.done), 'set piece "two guns, two targets" to finish', 120);
    yield* holdPiece('forward observer mark');      // (22 Dec, plugin=1) no round end inside: it ends the mission
    yield until(() => humans(2).filter(canAct).length >= 2, 'two T walkers', 90);      // (22 Dec, seed 41) one of them dead or busy at this moment
    const o = need(actor(2), 'T observer'), b = need(actor(2), 'T gunner'); o.god = true; b.god = true; asInf(o); yield 0.1;
    putAt(o, { x: -1500, y: 600, z: ground(-1500, 600) }); lookAt(o, { x: 0, y: 400, z: 40 }); o.hold = IN.USE;
    yield until(() => D.missions[2].some((m) => m.owner === o.slot), 'the observer\'s mark', 6);
    o.hold = 0;
    const m = D.missions[2].find((x) => x.owner === o.slot);
    yield until(() => freeGun(2), 'a free T launcher', 40);
    const g = freeGun(2); yield* sit(b, g);
    g.loaded.length = 0; for (let i = 0; i < CONFIG.ARTY.MAX_LOAD[2]; i++) g.loaded.push('rocket'); g.cooldown = 0;
    const ret = () => ({ x: P(b).u * 12800 - 6400, y: 6400 - P(b).v * 12800 });
    const newest = D.missions[2].slice().sort((x, y) => y.at - x.at)[0];
    g.salvo = 0;      // (not in the middle of its last salvo)
    if (!newest || d2(ret(), newest) > 120) throw new Error('the sight did not open on the newest mark (' + (newest ? Math.round(d2(ret(), newest)) : '-') + ' u off)');
    for (let k = 0; k < 8 && d2(ret(), m) > 120; k++) { press(b, IN.RELOAD); yield 0.2; }       // R again: the next mark (other observers' marks too)
    if (d2(ret(), m) > 120) throw new Error('R never reached the observer\'s mark');
    hit('R cycles the marks');
    // off the mark by 120 u: MOUSE1 still snaps to it (LOCK_RADIUS)
    Object.assign(P(b), uvOf(m.x + 120, m.y));
    const vic = need(actor(3) || everyone().find((c) => c.bot && c.team === 3 && alive(c) && P(c) && P(c).deployed && !P(c).heli && P(c).mount < 0 && !P(c).aiRole), 'CT victim'); putAt(vic, { x: m.x, y: m.y, z: m.z }); vic.pawn.hp = 100; P(vic).protectUntil = 0; const pawn0 = vic.pawn;
    const n0 = D.stats.foAssists, merit0 = P(o).merit, undo = zeroSigma();
    press(b, IN.ATTACK); yield 0.2;
    if (g.mission !== m.id) { undo(); throw new Error('MOUSE1 did not snap to the mark (gun mission ' + g.mission + ', mark ' + m.id + ')'); }
    // (22 Dec, seed 41) nothing but these rockets may kill him (a bot did, 0.8 s before they landed), and the launcher stays in action
    const due = () => D.shells.some((s) => s.g === g && s.mission === m.id && s.t - time < 0.2);
    try { yield until(() => { g.disabledUntil = 0; vic.god = !due(); if (alive(vic) && P(vic) && P(vic).deployed) { putAt(vic, { x: m.x, y: m.y, z: m.z }); P(vic).protectUntil = 0; } return D.stats.foAssists > n0; }, 'the observer\'s credit', 25); } finally { undo(); vic.god = false; }
    if (P(o).merit <= merit0) throw new Error('no merit for the observer');
    hit('FO mark snapped and credited');
    press(b, IN.USE); yield 0.2;
  }));
  // (5) the seat rule (OVERHAUL_4 R1): a PILOT pressing E on his side's helicopter gets the pilot seat; a rifleman a gunner / rider seat
  piece('PILOT takes the pilot seat, rifleman a gunner seat', 20, function* () {
    const f = need(actor(3), 'CT walker'); f.god = true;
    yield* pilotSeat(f, (hh) => hh.state === 'parked', 'the pilot seat', 70);
    const h = P(f).heli; hit('PILOT: pilot seat');
    const r = need(actor(3), 'CT rifleman'); r.god = true;
    if (P(r).cls === 'pilot') throw new Error('the rifleman is a PILOT');
    putAt(r, { x: h.pos.x + 150, y: h.pos.y + 40, z: h.pos.z }); yield 0.1; press(r, IN.USE); yield 0.4;
    if (P(r).heli !== h || P(r).seat === 0) throw new Error('the rifleman got ' + (P(r).heli ? 'seat ' + P(r).seat + ' of ' + P(r).heli.tag : 'no seat'));
    hit('rifleman: gunner seat');
    // an empty parked helicopter: the rifleman never gets its pilot seat
    const e = D.helis[3].find((x) => x !== h && x.state === 'parked' && x.landed && x.seats[0].slot < 0);
    if (e) {
      const r2 = actor(3);
      if (r2) {
        putAt(r2, { x: e.pos.x + 150, y: e.pos.y + 40, z: e.pos.z }); yield 0.1; press(r2, IN.USE); yield 0.4;
        if (P(r2).heli === e && P(r2).seat === 0) throw new Error('a rifleman took the pilot seat of an empty helicopter');
        hit('rifleman: never the pilot seat');
        if (P(r2).heli) { press(r2, IN.USE); yield 0.3; }
      }
    }
    press(r, IN.USE); yield 0.3; press(f, IN.USE); yield 0.3;
  });
  // (6) the AI crews work the new loop: an AI-crewed gun lays and fires on its own
  piece('AI crew fires under the new loop', 30, function* () {
    const A = CONFIG.AI, keep = { m: A.MIN_HUMANS_FOR_ROLES, c: A.CREWS };
    A.MIN_HUMANS_FOR_ROLES = 99; A.CREWS = 2;           // (the director gives bots roles only on a thin server: forced on here)
    try {
      yield until(() => D.guns[2].concat(D.guns[3]).some(aiGun), 'an AI-crewed gun', 60);
      const before = new Map(D.guns[2].concat(D.guns[3]).map((g) => [g, g.impacts[0]]));
      yield until(() => D.guns[2].concat(D.guns[3]).some((g) => aiGun(g) && g.impacts[0] !== before.get(g)), 'an AI-crewed gun to fire and land', 90);
      hit('AI crew fires');
      // (overhaul 4 fix pass, review 4: one shot passed this; crews must keep firing) a rate over 60 s of the AI-crewed guns alone
      const s0 = D.stats.aiShots, t0 = time; let gunSec = 0;
      // (overhaul 6 integration) a crewed gun-second counts only while its side has something to fire at, by the script's own aiCrewTarget
      // rule (an open fire mission, or 2+ enemies on foot bunched within CLUSTER_RADIUS near a flag): on the integrated world (flag B moved)
      // the pinned run had crews idle with no target in sight for most of the window (0.7 shots a gun-minute; seed 2: 6.0), a scene, not the loop
      const hasTarget = (team) => { const A = CONFIG.AI; if (D.missions[team].some((q) => !q.shot)) return true;
        const foes = everyone().filter((c) => c.team !== team && c.team >= 2 && c.pawn.hp > 0 && P(c) && P(c).deployed && !P(c).heli && P(c).mount < 0 && D.flags.some((f) => d2(f.pos, c.pawn.pos) < A.CLUSTER_FLAG));
        return foes.some((c) => foes.filter((o) => d2(o.pawn.pos, c.pawn.pos) < A.CLUSTER_RADIUS).length >= A.CLUSTER_MIN); };
      while (time - t0 < 240 && gunSec < 90) { gunSec += D.guns[2].concat(D.guns[3]).filter((x) => aiGun(x) && x.aimer < 0 && time >= x.disabledUntil && hasTarget(x.team)).length * 0.5; yield 0.5; }
      const rate = (D.stats.aiShots - s0) / Math.max(1, gunSec / 60);
      // (integration round 2, verifier F5) the window must have measured something: under 20 target gun-seconds in 240 s is a scene with
      // nothing to shoot at, and the check would pass without testing; fail it loudly (20-60: the rate is printed, flagged as short)
      if (gunSec < 20) throw new Error('arty4: only ' + Math.round(gunSec) + ' crewed gun-seconds with a target in 240 s: the AI crew rate was not measured');
      if (gunSec < 60) console.log('  arty4: SHORT window (' + Math.round(gunSec) + ' target gun-s < 60): rate not asserted');
      if (gunSec >= 60 && rate < 2) throw new Error('AI crews fired ' + (D.stats.aiShots - s0) + ' times in ' + Math.round(gunSec) + ' crewed gun-seconds (' + rate.toFixed(1) + ' a gun-minute, want >= 2)');
      console.log('  arty4: AI crew rate ' + rate.toFixed(1) + ' shots a crewed gun-minute (' + (D.stats.aiShots - s0) + ' in ' + Math.round(gunSec) + ' gun-s)');
      // a soldier walks up to that gun and sits: the AI crewman gives way at once
      const g = D.guns[2].find((x) => aiGun(x) && time >= x.disabledUntil);
      const a = g && actor(2);
      if (a) { a.god = true; yield* sit(a, g); if (aiGun(g)) throw new Error('the AI crewman stayed on ' + g.tag + ' with a soldier at its sight'); hit('AI crewman gives way'); press(a, IN.USE); yield 0.2; }
    } finally { A.MIN_HUMANS_FOR_ROLES = keep.m; A.CREWS = keep.c; }
  });
}
if (SCEN === 'overhaul2') {
  const grab = (c) => { c.stunt = curPiece.name; c.q = []; c.hold = 0; curPiece.actors.push(c); return c; };
  const after = (name) => until(() => pieces.every((x) => x.name !== name || x.done), 'set piece "' + name + '" to finish', 600);
  const chatSince = (t0, rx) => (stats.chat || []).filter((m) => m.t >= t0 && rx.test(m.text));
  const has = (c, w) => !!c.pawn.FindWeapon(w);
  const drop = (c, w) => { const x = c.pawn.FindWeapon(w); if (x) c.pawn.DestroyWeapon(x); };
  const MEDI = (CONFIG.AID && CONFIG.AID.ITEM) || 'weapon_healthshot';
  const padOf = (team, n) => { const t = L[team === 2 ? 't' : 'ct']; return { x: t.pads[n - 1][0], y: t.pads[n - 1][1], z: t.z }; };
  const cached = () => new Set([...world.values()].filter((e) => /^mv_cache_\d+$/.test(e.name)).map((e) => e.model));
  // a human in the pilot seat of the side's helicopter, the helicopter parked: the human driver who owns it, else a walker sent by !air
  function* pilotOf(team) {
    const h = D.helis[team][0];
    yield until(() => h.state === 'parked' || h.state === 'flying', 'the ' + (team === 2 ? 'T' : 'CT') + ' helicopter alive', 90);
    // a human driver flying it: he is the pilot (in the air). Anyone else flying it (an AI pilot): it is put back on its pad, where the
    // AI yields the seat to a human who asks (review 2 rules)
    const q0 = h.seats[0].slot >= 0 ? ctls[h.seats[0].slot] : null;
    if (h.state === 'flying' && !(q0 && !q0.bot && !q0.stunt)) { h.landed = true; h.state = 'parked'; h.pos = { ...h.pad.pos }; h.vel = { x: 0, y: 0, z: 0 }; h.pitch = 0; h.roll = 0; h.coll = 0; }
    let f = h.owner >= 0 && ctls[h.owner] && !ctls[h.owner].bot && !ctls[h.owner].stunt ? grab(ctls[h.owner]) : null;
    // (overhaul 4 integration: a human PILOT may fly an airframe he does not own (owner -1, he is in seat 0): he is the pilot)
    if (!f && h.state === 'flying' && q0 && !q0.bot && !q0.stunt) f = grab(q0);
    if (!f) {
      // an AI pilot holding it gives it up for a human who asks (review 2 rules): wait for a walker, then !air
      yield until(() => humans(team).some(canAct), 'a ' + (team === 2 ? 'T' : 'CT') + ' walker for the pilot seat', 60);
      f = need(actor(team), (team === 2 ? 'T' : 'CT') + ' walker');
      putAt(f, baseSpot(team, 2)); yield 0.1; say(f, '!air'); yield 0.3;
    }
    // (review 24 Dec: an earlier piece's man still sat in the parked helicopter and owned it, so nobody else was let in: he gets out first)
    { const q = h.seats[0].slot >= 0 ? ctls[h.seats[0].slot] : null; if (q && q !== f && !q.bot && h.landed) { press(q, IN.USE); yield 0.4; if (h.owner === q.slot) h.owner = -1; putAt(q, baseSpot(team, 5)); yield 0.1; } }
    f.god = true;
    yield* pilotSeat(f, (hh) => hh === h && (h.state === 'parked' || h.state === 'flying'), 'the pilot seat of ' + h.tag, 90, h);
    h.guardUntil = time + 600;
    return f;
  }
  const fly = (f, h, want, extra) => { if (h.state === 'dead' || h.state === 'crashing') throw new Error(h.tag + ' was lost (' + h.lastSrc + ')'); f.hold = simKeys(f, h, want) | (extra || 0); };
  function* liftOff(f, h, alt) {
    const yaw0 = yawTo(h.pos, { x: 0, y: 0 });
    f.pawn.eye = { pitch: 0, yaw: yaw0, roll: 0 }; f.hold = IN.JUMP;
    yield until(() => !h.landed, 'lift-off of ' + h.tag, 15);
    yield until(() => { fly(f, h, { vx: 0, vy: 0, vz: 250, yaw: yaw0 }); return h.alt > alt; }, h.tag + ' climbing to ' + alt, 25);
    return yaw0;
  }
  // a target helicopter held in the air at a point (its own tick would let it down without a pilot): every tick of the piece
  const holdAt = (h, pt) => { h.landed = false; h.state = 'flying'; h.pos = { x: pt.x, y: pt.y, z: pt.z }; h.vel = { x: 0, y: 0, z: 0 }; h.guardUntil = 0; };

  // (1) one helicopter a side: the preferred airframes live, the spares parked, a lost one back after RESPAWN, no AI pilot on a wreck
  piece('one helicopter a side', 2, function* () {
    const H = CONFIG.HELI;
    if (H.PER_SIDE !== 1) throw new Error('CONFIG.HELI.PER_SIDE is ' + H.PER_SIDE);
    for (const team of [2, 3]) if (D.helis[team].length !== 1) throw new Error('team ' + team + ' has ' + D.helis[team].length + ' helicopters');
    const ht = D.helis[2][0], hc = D.helis[3][0];
    if (ht.kind !== 'hip_gun' || hc.kind !== 'apache') throw new Error('live airframes ' + ht.kind + ' / ' + hc.kind + ' (want hip_gun / apache)');
    for (const [team, h] of [[2, ht], [3, hc]]) for (let n = 1; n <= padsOf(team); n++) {      // (PT9 mockfix: the layout's pads, 2 a side now; H.COUNT 3 read a pad that is not there)
      if (n === h.n) continue;
      const e = world.get('mv_heli_' + (team === 2 ? 't_' : 'ct_') + n), pad = padOf(team, n);
      if (e && d2(e.pos, pad) < 1000) throw new Error('the spare on pad ' + (team === 2 ? 't_' : 'ct_') + n + ' still stands on it');
      if (!h.pads.some((q) => d2(q, pad) < 50)) throw new Error('spare pad ' + n + ' is not a landing / re-arm spot of ' + h.tag);
    }
    // the missiles and both guns are fitted
    for (const h of [ht, hc]) { if (!(h.M.MSL && h.M.MSL.COUNT > 0) || h.msl !== h.M.MSL.COUNT) throw new Error(h.tag + ' has no missiles (' + h.msl + ')'); if (!h.M.PILOT_GUN) throw new Error(h.tag + ' has no pilot gun'); }
    if (!(ht.M.ROCKETS > 0) || !(hc.M.ROCKETS > 0)) throw new Error('rockets: ' + ht.M.ROCKETS + ' / ' + hc.M.ROCKETS);
    hit('one a side: ' + ht.kind + ' + ' + hc.kind + ', ' + D.stats.heliSpares + ' spare airframes parked');
    // shot down: dead, then back on its pad after RESPAWN; meanwhile no AI pilot is kept on the wreck
    yield until(() => hc.state === 'parked' || hc.state === 'flying', 'the CT helicopter alive', 60);
    hc.guardUntil = 0; const t0 = time;
    D.fn.damageHeli(hc, 9999, -1);
    yield until(() => hc.state === 'dead', 'the CT helicopter destroyed', 15);
    let waiting = 0;
    yield until(() => {
      for (const c of everyone()) if (c.bot && P(c) && P(c).aiRole === 'pilot' && P(c).team === 3 && hc.owner === c.slot && hc.state === 'dead' && time - t0 > CONFIG.AI.DIRECTOR_EVERY + 2) waiting++;
      return hc.state === 'parked';
    }, 'the CT helicopter back on its pad', H.RESPAWN + 25);
    const back = time - t0;
    if (back < H.RESPAWN - 1 || back > H.RESPAWN + 20) throw new Error('back after ' + back.toFixed(1) + ' s (RESPAWN ' + H.RESPAWN + ')');
    if (waiting > 64) throw new Error('an AI pilot stayed on the wreck for ' + (waiting / 64).toFixed(1) + ' s');
    if (D.helis[3].length !== 1 || D.helis[3][0] !== hc) throw new Error('a second CT airframe appeared');
    if (d2(hc.pos, hc.pad.pos) > 60 || hc.hp !== hc.maxHp || hc.msl !== hc.M.MSL.COUNT || hc.rockets !== hc.M.ROCKETS) throw new Error('respawned airframe not whole (hp ' + hc.hp + ', msl ' + hc.msl + ', rkt ' + hc.rockets + ')');
    hit('one a side: shot down, back on its pad after ' + back.toFixed(0) + ' s, re-armed');
  });

  // (2) guided missiles: seek, lock (the target's MSL LOCK warning), a locked launch that homes onto a helicopter, a command-guided one onto
  // the crosshair point on the ground, the HUD cue, the re-arm on the pad, and the pilot's Five-SeveN and medi-shot after he gets out
  piece('missiles: lock, launch, guidance, re-arm', 4, function* () {
    yield after('one helicopter a side');
    const MS = Object.assign({}, CONFIG.HELI.MSL), hc = D.helis[3][0], ht = D.helis[2][0];
    const f = yield* pilotOf(3);
    const yaw0 = yield* liftOff(f, hc, 600);
    const ry = yaw0 * Math.PI / 180;
    const tp = () => ({ x: hc.pos.x + Math.cos(ry) * 2600, y: hc.pos.y + Math.sin(ry) * 2600, z: hc.pos.z + 60 });
    const lookAtPt = (pt) => { const e = { x: hc.pos.x, y: hc.pos.y, z: hc.pos.z + 110 }; f.pawn.eye = { pitch: Math.atan2(e.z - pt.z, Math.max(1, d2(e, pt))) * 180 / Math.PI, yaw: yawTo(e, pt), roll: 0 }; };
    const hover = (extra) => { const ey = f.pawn.eye; fly(f, hc, { vx: 0, vy: 0, vz: 0, yaw: yaw0 }, extra); f.pawn.eye = ey; };
    // seek: SHIFT held, the T helicopter ahead inside the cone (alive and whole: the AI may have lost it meanwhile)
    // (24 Dec) it hangs in front of the US quad .50 and the west nests: they shot it down in the lock. Their rounds do nothing to it until the missile has hit
    const KD = Object.values(CONFIG.MOUNT.KINDS), hv = KD.map((k) => k.heli); KD.forEach((k) => { k.heli = 0; });
    yield until(() => { hover(0); return ht.state === 'parked' || ht.state === 'flying'; }, 'the T helicopter alive', 90);
    ht.hp = ht.maxHp;
    // (fix pass: the seeker is always on in flight) look away first, so the lock clock starts with the look onto the target
    yield until(() => { const pt = tp(); holdAt(ht, pt); lookAtPt({ x: hc.pos.x - (pt.x - hc.pos.x), y: hc.pos.y - (pt.y - hc.pos.y), z: pt.z }); hover(0); return hc.mslSt !== 'lock' && !hc.mslTgt; }, 'the seeker clear', 3);
    let tLock = 0, tSeek = 0, sawWarn = false, sawHud = false;
    yield until(() => {
      const pt = tp(); holdAt(ht, pt); ht.hp = ht.maxHp; lookAtPt({ x: pt.x, y: pt.y, z: pt.z + CONFIG.HELI.HIT_UP }); hover(IN.WALK);
      if (hc.mslSt === 'seek' && !tSeek) tSeek = time;
      if ((ht.warns || []).includes('MSL LOCK')) sawWarn = true;
      if (shows(f.slot, 'mv_msl', 'ms_lock') && shows(f.slot, 'mv_msl')) sawHud = true;
      if (hc.mslSt === 'lock' && !tLock) tLock = time;
      return tLock && time > tLock + 0.3 && hc.mslSt === 'lock' && hc.mslTgt === ht;      // (24 Dec: the other T helicopter had come into the cone and the lock had started over)
    }, 'a missile lock on the T helicopter', 12);
    if (!tSeek || tLock - tSeek < MS.LOCK_TIME - 0.15) throw new Error('locked ' + (tLock - tSeek).toFixed(2) + ' s after the seeker started (LOCK_TIME ' + MS.LOCK_TIME + ')');
    if (!sawWarn) throw new Error('the target never showed MSL LOCK (' + JSON.stringify(ht.warns) + ')');
    if (!sawHud) throw new Error('the pilot HUD never showed the lock cue (mv_msl ms_lock)');
    hit('missile: seek -> lock in ' + (tLock - tSeek).toFixed(2) + ' s, target warned, HUD cue');
    // fire locked: MOUSE1 at the LOCK (overhaul 4: SHIFT held or not); it homes onto the helicopter, which keeps moving sideways
    const n0 = D.stats.missiles, h0 = D.stats.mslHeliHits, hp0 = (ht.hp = ht.maxHp), r0 = hc.rockets; let side = 0, sawIn = false;
    press(f, IN.ATTACK);
    yield until(() => {
      if (D.stats.mslHeliHits > h0) return true; if (ht.hp < hp0 && ht.state === 'flying') ht.hp = hp0;      // (24 Dec: the emplaced guns shoot at it too)
      side += 6; const pt = tp(); pt.x += Math.sin(ry) * side; pt.y -= Math.cos(ry) * side; holdAt(ht, pt); ht.vel = { x: Math.sin(ry) * 384, y: -Math.cos(ry) * 384, z: 0 };
      lookAtPt(pt); hover(IN.WALK);
      if ((ht.warns || []).includes('MISSILE')) sawIn = true;
      return D.stats.mslHeliHits > h0;
    }, 'the locked missile hitting the helicopter', 8);
    KD.forEach((k, i) => { k.heli = hv[i]; });
    if (D.stats.missiles !== n0 + 1 || !(D.stats.mslLocked > 0)) throw new Error('missiles ' + (D.stats.missiles - n0) + ', locked ' + D.stats.mslLocked);
    if (hc.rockets !== r0) throw new Error('SHIFT + MOUSE1 also fired rockets (' + r0 + ' -> ' + hc.rockets + ')');
    if (!(ht.hp < hp0 || ht.state !== 'flying')) throw new Error('the hit did no damage (hp ' + hp0 + ' -> ' + ht.hp + ')');
    if (!sawIn) throw new Error('the target never showed MISSILE (inbound)');
    if (hc.msl !== hc.M.MSL.COUNT - 1) throw new Error('missiles left ' + hc.msl);
    hit('missile: locked launch homed onto a moving helicopter (' + side + ' u sideways), ' + Math.round(hp0 - ht.hp) + ' hp');
    // put the T helicopter back on its pad, out of the way
    ht.landed = true; ht.state = 'parked'; ht.pos = { ...ht.pad.pos }; ht.vel = { x: 0, y: 0, z: 0 }; ht.hp = ht.maxHp;
    // (overhaul 4) no lock: MOUSE1 is one rocket and no missile (no SHIFT arming, no command guidance any more)
    const gp = { x: hc.pos.x + Math.cos(ry + 0.12) * 3000, y: hc.pos.y + Math.sin(ry + 0.12) * 3000 }; gp.z = ground(gp.x, gp.y);
    const rk0 = hc.rockets, n1 = D.stats.missiles;
    yield until(() => { lookAtPt(gp); hover(0); return time >= hc.mslAt + 0.2 && time >= hc.rocketAt && hc.mslSt !== 'lock'; }, 'the rails ready', 6);
    press(f, IN.ATTACK);
    yield until(() => { lookAtPt(gp); hover(0); return hc.rockets < rk0; }, 'MOUSE1 with no lock firing a rocket', 2);
    yield 0.5;
    if (D.stats.missiles !== n1) throw new Error('MOUSE1 with no lock fired a missile');
    if (rk0 - hc.rockets !== 1) throw new Error('one MOUSE1 press fired ' + (rk0 - hc.rockets) + ' rockets (want 1)');
    hit('MOUSE1 with no lock: one rocket, no missile');
    f.hold = 0;
    // re-arm: land on the pad, the rails fill one missile at a time
    hc.landed = true; hc.state = 'parked'; hc.pos = { ...hc.pad.pos }; hc.vel = { x: 0, y: 0, z: 0 }; hc.pitch = 0; hc.roll = 0; hc.coll = 0; hc.padT = 0;
    const have = hc.msl, rr0 = D.stats.mslRearms;
    yield until(() => hc.msl === hc.M.MSL.COUNT, 'the missiles re-armed on the pad', MS.REARM_TIME + 10);
    if (D.stats.mslRearms - rr0 !== hc.M.MSL.COUNT - have) throw new Error('re-arm steps ' + (D.stats.mslRearms - rr0));
    hit('missile: re-armed on the pad (' + have + ' -> ' + hc.msl + ')');
    // out of the seat: the pilot's pistol and his medi-shot (given at the deploy, kept through the seat)
    press(f, IN.USE); yield 0.5;
    if (P(f).heli) throw new Error('E on the pad did not get the pilot out');
    // (fix pass: a class the server refuses (MOCK_REFUSE) leaves the era pistol in hand, never a knife alone)
    const refused = (process.env.MOCK_REFUSE || '').split(',');
    const want = CONFIG.KITS.smg.weapon[3];
    if (has(f, want) === refused.includes(want) || has(f, CONFIG.PISTOL[3]) !== refused.includes(want)) throw new Error('the CT pilot on foot holds ' + f.pawn.weapons.map((w) => w.n).join(','));
    hit('pilot gun: ' + want + ' and no pistol on foot');
    if (!has(f, MEDI)) throw new Error('the pilot has no medi-shot after the seat (' + f.pawn.weapons.map((w) => w.n).join(',') + ')');
    hit('pilot medi-shot kept through the seat');
  });

  // (3) the Mi-8TV: rockets on MOUSE1, the A-12.7 nose gun on MOUSE2, missiles on SHIFT + MOUSE1, and the pilot's Tec-9 after a landing
  piece('Mi-8TV: rockets, nose gun, missile keys', 4, function* () {
    yield after('missiles: lock, launch, guidance, re-arm');
    const ht = D.helis[2][0];
    const f = yield* pilotOf(2);
    const yaw0 = yield* liftOff(f, ht, 500);
    ht.rockets = ht.M.ROCKETS;             // (overhaul 4 integration: 4 a visit; the AI pilot may have spent them before pilotOf parked it)
    const g0 = D.stats.pilotGunShots, r0 = ht.rockets, m0 = ht.msl;
    for (let i = 0; i < 64; i++) { fly(f, ht, { vx: 0, vy: 0, vz: 0, yaw: yaw0 }, IN.ATTACK2); yield 1 / 64; }
    if (!(D.stats.pilotGunShots > g0) || !(ht.pgun.shots > 0 || D.stats.pilotGunShots > g0)) throw new Error('MOUSE2 did not fire the nose gun');
    if (ht.rockets !== r0) throw new Error('MOUSE2 fired rockets');
    for (let i = 0; i < 32; i++) { fly(f, ht, { vx: 0, vy: 0, vz: 0, yaw: yaw0 }, IN.ATTACK); yield 1 / 64; }
    if (!(ht.rockets < r0) || ht.msl !== m0) throw new Error('MOUSE1 fired ' + (r0 - ht.rockets) + ' rockets and ' + (m0 - ht.msl) + ' missiles (of ' + r0 + ', seeker ' + ht.mslSt + ', landed ' + ht.landed + ', brg ' + ht.brg + ')');
    const w = textOf(f.slot, 'mv_hm_wpn');
    if (!/MSL \d/.test(w) || !/GUN/.test(w) || !/RKT/.test(w)) throw new Error('the helmet weapons line reads "' + w + '"');
    hit('Mi-8TV: MOUSE2 nose gun ' + (D.stats.pilotGunShots - g0) + ' rounds, MOUSE1 rockets, "' + w + '"');
    // (overhaul 4: the seat line carries no key list any more; the keys are on !controls)
    // land on the pad and get out: the Tec-9
    ht.landed = true; ht.state = 'parked'; ht.pos = { ...ht.pad.pos }; ht.vel = { x: 0, y: 0, z: 0 }; ht.pitch = 0; ht.roll = 0; ht.coll = 0; f.hold = 0;
    yield 0.3; press(f, IN.USE); yield 0.5;
    if (P(f).heli) throw new Error('E on the pad did not get the T pilot out');
    const want = CONFIG.KITS.smg.weapon[2];
    if (has(f, want) === (process.env.MOCK_REFUSE || '').split(',').includes(want) || has(f, CONFIG.PISTOL[2]) === has(f, want)) throw new Error('the T pilot on foot holds ' + f.pawn.weapons.map((x) => x.n).join(','));
    hit('pilot gun: ' + want + ' and no pistol on foot');
  });

  // overhaul 4 (docs/OVERHAUL_4.md item 11): everyone deploys with a medi-shot; a held flag's crate refills it with "+ MEDI-SHOT"; the
  // message only when the medi-shot is really in his inventory: holding one (full slot), dead, a give the engine shows a tick late, a
  // give the server refuses; the cooldown prompt only at the crate; no capture gift; no HUD pill
  piece('aid station: deploy issue, refill, message only when given', 40, function* () {
    const A = CONFIG.AID;
    const a = need(actor(2), 'T walker'); a.god = true;
    if ((process.env.MOCK_REFUSE || '').split(',').includes(MEDI)) {      // MOCK_REFUSE: the server never hands a medi-shot out: none carried, never announced, counted lost
      yield 1;
      const liars = everyone().filter((c) => !c.bot && shows(c.slot, 'mv_toast') && /MEDI-SHOT/.test(textOf(c.slot, 'mv_toast_text')));
      if (has(a, MEDI) || liars.length) throw new Error('a refused medi-shot was carried or announced (' + liars.length + ' toasts)');
      if (!(D.stats.aidLost > 0)) throw new Error('refused deploy medi-shots were not counted lost');
      hit('aid: refused by the server, never announced (' + D.stats.aidLost + ' lost)');
      return;
    }
    if (!has(a, MEDI)) throw new Error('a deployed soldier carries no medi-shot (' + a.pawn.weapons.map((w) => w.n).join(',') + ')');
    if ([...contract.keys()].some((id) => /^mv_aid/.test(id))) throw new Error('the aid pill is still in the HUD contract');
    hit('aid: medi-shot issued at deploy');
    const f = need(D.flags.find((x) => x.aid && x.aid.from === 'layout'), 'a flag with a LAYOUT.aid station');
    const stand = f.aid.prompt || f.aid.pos;
    const clearAt = () => { for (const c of everyone()) if (c.team !== 2 && !c.stunt && c.pawn.hp > 0 && d2(c.pawn.pos, f.pos) < f.r + 400) { c.pawn.pos.x += 1500; if (c.drv) { c.drv.goal = null; c.drv.hold = time + 20; } } };
    const toastNow = () => (shows(a.slot, 'mv_toast') ? textOf(a.slot, 'mv_toast_text') : '');
    const quiet = () => { P(a).toastUntil = 0; };
    const promptNow = () => (shows(a.slot, 'mv_prompt') ? textOf(a.slot, 'mv_prompt_text') : '');
    const at = (n) => { for (let i = 0; i < n; i++) { clearAt(); f.owner = 2; putAt(a, stand); } };
    // (1) holding one (the slot is full): nothing given, nothing said, no prompt
    f.owner = 2; f.prog = 0; f.capTeam = 0; P(a).aidAt = undefined; quiet();
    for (let i = 0; i < 8; i++) { at(1); yield 0.125; }
    if (a.pawn.weapons.filter((w) => w.n === MEDI).length !== 1) throw new Error('two medi-shots');
    if (/MEDI-SHOT/.test(toastNow()) || /MEDI-SHOT/.test(promptNow())) throw new Error('a medi-shot message while one is carried ("' + toastNow() + '")');
    hit('aid: full slot, no message');
    // (2) used up: the crate refills it, "+ MEDI-SHOT", the cooldown starts
    drop(a, MEDI); putAt(a, { x: stand.x + 300, y: stand.y + 300 }); yield 0.3; quiet();
    const t0 = time;
    yield until(() => { at(1); return has(a, MEDI); }, 'a medi-shot from the ' + f.id + ' crate', 3);
    yield 0.1;
    if (!(Math.abs(P(a).aidAt - time) < 1)) throw new Error('the cooldown did not start');
    if (!/^\+ MEDI-SHOT$/.test(textOf(a.slot, 'mv_toast_text'))) throw new Error('no "+ MEDI-SHOT" toast ("' + textOf(a.slot, 'mv_toast_text') + '")');
    hit('aid: refill at ' + f.id + ' in ' + (time - t0).toFixed(1) + ' s');
    // (3) used again inside the cooldown: no second one, the prompt counts down at the crate only, no toast
    drop(a, MEDI); quiet(); yield 0.5;
    for (let i = 0; i < 16; i++) { at(1); yield 0.125; }
    if (has(a, MEDI)) throw new Error('a second medi-shot inside the ' + A.COOLDOWN + ' s cooldown');
    if (!/^MEDI-SHOT \d+ S$/.test(textOf(a.slot, 'mv_prompt_text'))) throw new Error('the cooldown prompt reads "' + textOf(a.slot, 'mv_prompt_text') + '"');
    // (overhaul 6 final fix: seed 41, never run before, showed the one-time hint toast "FLAG CRATES REFILL YOUR MEDI-SHOT" here: a hint, not a give)
    if (/MEDI-SHOT/.test(toastNow()) && toastNow() !== (CONFIG.HUDCFG.HINTS || {}).aid) throw new Error('a medi-shot toast without a medi-shot ("' + toastNow() + '")');
    putAt(a, baseSpot(2, 3)); yield 0.3;
    if (/MEDI-SHOT/.test(promptNow())) throw new Error('the cooldown prompt away from the crate');
    hit('aid: cooldown prompt at the crate only');
    // (4) the engine shows the item a tick late: no toast at the give, "+ MEDI-SHOT" once it is there
    P(a).aidAt -= A.COOLDOWN + 1; quiet();
    const real = a.pawn.GiveNamedItem;
    a.pawn.GiveNamedItem = function (n, dep) { if (n !== MEDI) return real.call(this, n, dep); const pw = this; at0(0.05, () => { if (!pw.FindWeapon(n)) real.call(pw, n, dep); }); };
    function at0(dt, fn) { later.push({ at: time + dt, fn }); }
    let toastEarly = false;
    for (let i = 0; i < 12 && !has(a, MEDI); i++) { at(1); yield 0.03125; if (!has(a, MEDI) && /MEDI-SHOT/.test(toastNow())) toastEarly = true; }
    yield until(() => { at(1); return has(a, MEDI) && /^\+ MEDI-SHOT$/.test(toastNow()); }, 'the late medi-shot confirmed', 2);
    if (toastEarly) throw new Error('"+ MEDI-SHOT" before the medi-shot was in his hands');
    hit('aid: a late give is announced only once it is there');
    // (5) the server refuses the item: given twice at most, never announced, dropped
    drop(a, MEDI); P(a).aidAt -= A.COOLDOWN + 1; quiet();
    let tries = 0; a.pawn.GiveNamedItem = function (n, dep) { if (n === MEDI) { tries++; return; } return real.call(this, n, dep); };
    const lost0 = D.stats.aidLost || 0;
    for (let i = 0; i < 24; i++) { at(1); yield 0.125; if (/MEDI-SHOT/.test(toastNow())) throw new Error('a toast for a refused medi-shot'); }
    if (tries !== 2 || (D.stats.aidLost || 0) <= lost0) throw new Error('a refused give: ' + tries + ' tries, lost ' + ((D.stats.aidLost || 0) - lost0));
    a.pawn.GiveNamedItem = real; P(a).aidPend = null;
    hit('aid: a refused give is never announced');
    // (6) dead: nothing given, nothing said
    const pw = a.pawn, hp0 = pw.hp; pw.hp = 0; quiet();
    if (D.fn.giveAid(P(a), pw, 'station', f)) throw new Error('giveAid gave a dead man a medi-shot');
    if (/MEDI-SHOT/.test(toastNow())) throw new Error('a toast to a dead man');
    pw.hp = hp0;
    hit('aid: none for a dead man');
    // (7) an enemy-held flag's crate gives nothing
    drop(a, MEDI); P(a).aidAt -= A.COOLDOWN + 1; f.owner = 3; quiet();
    for (let i = 0; i < 16; i++) { clearAt(); f.owner = 3; putAt(a, stand); yield 0.125; }
    if (has(a, MEDI)) throw new Error('a medi-shot from an enemy-held station');
    hit('aid: none at an enemy flag');
    // (8) a capture gives no medi-shot (overhaul 4)
    const b = need(actor(2), 'second T walker'); b.god = true;
    const cap = [a, b]; for (const c of cap) { drop(c, MEDI); P(c).aidAt = time; }
    f.owner = 0; f.prog = 0; f.capTeam = 0;
    const g0 = (D.stats.aidBy || {}).capture || 0;
    yield until(() => { clearAt(); cap.forEach((c, k) => putAt(c, { x: f.pos.x + 40 + 30 * k, y: f.pos.y + 20, z: f.pos.z })); return f.owner === 2; }, 'the two T walkers taking ' + f.id, 60);
    yield 0.3;
    if (((D.stats.aidBy || {}).capture || 0) !== g0) throw new Error('a capture gift was given');
    hit('aid: no capture gift');
    for (const c of cap) putAt(c, baseSpot(2, cap.indexOf(c)));
  });

  // (5) skins: each class wears its side's list (models the map caches), CT never the navy shirt, pilots the PILOT list; a class change
  // re-dresses the pawn
  piece('skins per class', 60, function* () {
    const cache = cached();
    const listOf = (team, key) => { const l = (D.fn.skinList ? D.fn.skinList(team, key) : []); return l; };
    let n = 0;
    for (const c of everyone()) {
      const pr = P(c); if (!pr || !pr.deployed || c.pawn.hp <= 0 || (pr.team !== 2 && pr.team !== 3)) continue;
      const key = isAir(pr) || (pr.heli && pr.seat === 0) ? 'PILOT' : pr.role === 'artillery' ? 'ARTILLERY' : (CONFIG.SKIN_KEY[pr.cls] || 'RIFLEMAN');
      const l = listOf(pr.team, key);
      if (!l.length) continue;
      if (time - pr.deployedAt < 1) continue;
      if (!l.includes(c.pawn.model)) throw new Error('slot ' + c.slot + ' (' + pr.team + ' ' + key + ') wears ' + c.pawn.model + ', not one of ' + l.join(','));
      if (pr.team === 3 && /\/us\/us\.vmdl$/.test(c.pawn.model)) throw new Error('a CT player in the navy-shirt model');
      n++;
    }
    if (n < 4) throw new Error('only ' + n + ' dressed players checked');
    // class change: a CT walker to sniper (the stock boonie agents when cached, else rifleman)
    const a = need(actor(3), 'CT walker');
    say(a, '!class sniper'); yield 0.6;
    const l = listOf(3, P(a).cls === 'sniper' ? 'SNIPER' : 'RIFLEMAN');
    if (!l.includes(a.pawn.model)) throw new Error('after !class sniper slot ' + a.slot + ' wears ' + a.pawn.model + ' (' + P(a).cls + ')');
    const boonie = (CONFIG.SKINS[3].SNIPER || []).filter((m) => cache.has(m));
    if (P(a).cls === 'sniper' && boonie.length && !boonie.includes(a.pawn.model)) throw new Error('a cached sniper skin is not worn');
    hit('skins: ' + n + ' players in their class skin; sniper -> ' + a.pawn.model.split('/').pop() + (boonie.length ? '' : ' (no boonie cached)'));
    say(a, '!class rifleman');
  });

  // (6) !class: the bottom-centre popup (6 lines, 56 characters), a class card, timed out, one line in chat
  piece('!class popup, no chat', 8, function* () {
    const a = need(actor(2), 'T walker'), t0 = time;
    say(a, '!class'); yield 0.3;
    if (!shows(a.slot, 'mv_cls')) throw new Error('!class: no class popup (mv_cls); info "' + textOf(a.slot, 'mv_info_title') + '", help "' + textOf(a.slot, 'mv_help_title') + '"');
    if (!/CLASSES/.test(textOf(a.slot, 'mv_cls_title'))) throw new Error('popup title "' + textOf(a.slot, 'mv_cls_title') + '"');
    const lines = [1, 2, 3, 4, 5, 6].map((k) => textOf(a.slot, 'mv_cls_l' + k));
    if (lines.filter(Boolean).length !== CONFIG.GAME.CLASS_ORDER.length) throw new Error('the class list has ' + lines.filter(Boolean).length + ' lines (' + CONFIG.GAME.CLASS_ORDER.length + ' classes; S3: four)');
    for (const t of lines) if (t.length > CONFIG.HUDCFG.CLS.CHARS) throw new Error('popup line too long: "' + t + '"');
    if (!lines.some((t) => t.startsWith('>'))) throw new Error('the own class is not lit');
    say(a, '!class support'); yield 0.3;
    if (!/SUPPORT|MG/.test(textOf(a.slot, 'mv_cls_title'))) throw new Error('!class support showed "' + textOf(a.slot, 'mv_cls_title') + '"');
    yield CONFIG.GAME.CLASS_POPUP_SECS + 3;
    if (shows(a.slot, 'mv_cls')) throw new Error('the class popup did not time out');
    // (26 Dec, playtest 14) at most one answer in chat for each man who asked in these seconds (20_players.js chatAnswer), never the list of lines
    const ans = chatSince(t0, /./).map((m) => m.text); if (new Set(ans.map((t) => t.split(':')[0])).size !== ans.length || ans.some((t) => !/^\[mv\] \S+: (you are|\w+ (from your next|is full)|\w+: this is how|leave the gun)/.test(t))) throw new Error('!class wrote to chat: ' + chatSince(t0, /./).map((m) => m.text).join(' | ').slice(0, 160));
    if (shows(a.slot, 'mv_help') && /CLASS/.test(textOf(a.slot, 'mv_help_title'))) throw new Error('the class answer went to the old help popup');
    hit('!class: bottom-centre popup, one line a class (the S3 card), timed out, 0 chat lines');
    say(a, '!class rifleman');
  });
}
// probe=1 (test/perf.mjs): time, engine calls, garbage or a digest of the game per tick (test/perf_probe.mjs); changes nothing in the run
const PROBE = opt.probe === '1' ? (await import('./perf_probe.mjs')).makeProbe({ opt, D: () => D, seed: () => seed, time: () => time, ctls, world, hudState, msgs: stats.msgs, cmds: stats.cmds,
  classes: { Ent, Hud, Weapon, Cam, Pawn, Ctl }, objects: { Instance, Entities, Console, GameRules } }) : null;
// scenario=fuzzbugs (16 120 scenario=fuzzbugs humans=8 plugin=1): one piece for each bug scenario=fuzz found (design/monsoon_script/REPORT.md)
if (SCEN === 'fuzzbugs') {
  const foot = (t) => everyone().find((c) => !c.bot && !c.stunt && (!t || c.team === t) && c.pawn.hp > 0 && P(c) && P(c).deployed && !P(c).heli && P(c).mount < 0 && !P(c).board);
  piece('chat words every object knows', 12, function* () {
    yield until(() => foot(), 'a human on foot', 20); const a = foot(), cls = P(a).cls;
    for (const w of ['!constructor', '!__proto__', '!class constructor', '!armory constructor', '!spawn constructor', '!looks constructor']) say(a, w);
    yield 0.2; if (P(a).cls !== cls) throw new Error('his class is now ' + String(P(a).cls).slice(0, 40)); hit('fuzz: "!constructor" is no command');
  });
  piece('!nohud wipes the screen, !hud brings it back whole', 14, function* () {
    yield until(() => foot() && shows(foot().slot, 'mv_obj'), 'a human with his strip', 20); const a = foot(); a.stunt = 'nohud';
    say(a, '!pos'); yield 0.3; say(a, '!nohud'); yield 0.1; if (shows(a.slot, 'mv_obj') || shows(a.slot, 'mv_toast')) throw new Error('!nohud left panels on his screen');
    yield 1; say(a, '!hud'); yield 0.1; if (!shows(a.slot, 'mv_obj')) throw new Error('no strip after !hud'); if (shows(a.slot, 'mv_toast') && !textOf(a.slot, 'mv_toast_text')) throw new Error('an empty toast after !hud');
    a.stunt = ''; hit('fuzz: !nohud / !hud');
  });
  piece('a card for a client still loading', 16, function* () {
    const s = ctls.length, c = addPlayer(false, s, 4); yield 1; say(c, '!roles'); say(c, '!help'); yield 5; hit('fuzz: no empty card once he has loaded');      // (invariants() fails on an empty panel)
  });
  piece('a man who leaves while he plays a bot', 24, function* () {
    yield until(() => everyone().some((c) => c.bot && c.pawn.hp > 0 && P(c) && P(c).deployed && foot(c.team)), 'a bot and a human of its side', 30);
    const b = everyone().find((c) => c.bot && c.pawn.hp > 0 && P(c) && P(c).deployed && foot(c.team)), a = foot(b.team); a.stunt = 'gone';
    a.pawn.hp = 0; die(a.pawn, undefined); yield 0.2; a.ctrl = b.pawn; b.pawn.driver = a; hooks.botctl({ controller: a }); yield 0.5;
    b.pawn.driver = null; const slot = a.slot; depart(a, 3); yield 0.5; const q = D.players.get(slot); if (q && (q.ctl || q.team)) throw new Error('slot ' + slot + ' still plays the bot after he left'); hit('fuzz: left while playing a bot');
  });
  piece('a silent plugin back right after it was given up', 30, function* () {
    if (!plugin) throw new Error('run this scenario with plugin=1');
    plugin.mute = true; D.srv.asked = 1; yield until(() => !D.srv.on, 'the script to give the plugin up', 40); yield 0.4; plugin.mute = false; const h0 = D.srv.hellos; plugin.reload(); yield 0.6;
    if (D.srv.hellos === h0 || !plugin.shopHello || !D.srv.on) throw new Error('no hello for the plugin that came back'); hit('fuzz: hello after a short absence');
  });
  piece('a script reload leaves no crate and no cursor', 70, function* () {
    yield until(() => foot(), 'a human on foot', 20); const a = foot(); a.stunt = 'crate'; const spawned = () => [...world.values()].filter((e) => e.spawned && e.valid).length;
    putAt(a, { x: D.flags[2].pos.x + 300, y: D.flags[2].pos.y + 300 }); for (const h of D.helis[a.team]) if (h.owner === a.slot) h.owner = -1;      /* (a PILOT made a SUPPORT by hand gives his airframe back, as the script would) */ D.fn.applyClass(P(a), a.pawn, 'support'); P(a).cls = 'support'; P(a).kit = 'mg'; yield 0.3; P(a).crateSpot = { pos: { ...a.pawn.pos }, yaw: 0 }; P(a).crateAskAt = time;
    D.crateHooks.granted(P(a)); yield 0.3; const n = spawned(); if (!n) throw new Error('no crate came down (' + JSON.stringify(D.crates) + ')');
    const v = foot(); if (v) { v.pawn.hp = 0; die(v.pawn, undefined); } yield until(() => capturedBy.size > 0, 'a cursor in the briefing room', 30);
    reloadNow = true; yield 0.05; if (spawned()) throw new Error(spawned() + ' of ' + n + ' spawned crates still stand after the reload'); if (capturedBy.size) throw new Error(capturedBy.size + ' cursors outlived the reload'); a.stunt = ''; hit('fuzz: reload with ' + n + ' crate(s) and a cursor');
  });
}
// scenario=fulltickets (20 150 scenario=fulltickets humans=8): CONQUEST.FULL, more tickets for a round that starts on a full server
// the map brings, counts and kicks no bots (skink52, 23 Dec): `1 900 scenario=nobots humans=1`, 2 and 5 players too. Rounds start and end without any; ten that join in
// the middle of a round are plain soldiers until the next, then pilots, gunners, crews and AT men; ten that join between two rounds are so at once; the last one leaves
if (SCEN === 'nobots') piece('no bots unless the server has some', 1, function* () {
  const bots = () => everyone().filter((c) => c.bot), men = () => everyone().filter((c) => !c.bot && !c.spec), no = (m) => { throw new Error(m + ' (' + bots().length + ' bots, game.ai ' + D.game.ai + ')'); }, all = () => [...D.players.values()];
  const clean = (what) => { for (const p of all()) if (p.aiRole || (p.bot && p.ctl && p.kit === 'at') || (p.bot && p.heli)) no(what + ': bot ' + p.slot + ' has the AI role "' + p.aiRole + '", kit ' + p.kit); for (const t of [2, 3]) { for (const h of D.helis[t]) if (h.ai || (h.owner >= 0 && !ctls[h.owner]) || (h.yieldTo >= 0 && !ctls[h.yieldTo])) no(what + ': a helicopter is still the AI\'s'); for (const g of D.guns[t]) if (g.ai || (g.aimer >= 0 && !ctls[g.aimer])) no(what + ': ' + g.tag + ' still has its AI crew'); for (const m of D.mounts) if (m.user >= 0 && !ctls[m.user]) no(what + ': a mounted gun is held by nobody'); }
    for (const c of men()) for (const [k, v] of hudState.get(c.slot) || []) if (/\bAI\b|\bBOTS?\b/.test(String(k) + ' ' + String(v))) no(what + ': his screen speaks of bots: ' + k + ' ' + v); if (stats.cmds.bot_quota !== 1 || stats.cmds.bot_quota_mode || stats.cmds.bot_kick) no('the script sent ' + JSON.stringify(stats.cmds)); };
  if (opt.botcfg) {      // `2 60 scenario=nobots humans=2 botcfg=comp | normal10 | normal14 | unread | late`: which config's bots go
    const k = opt.botcfg, keeps = k === 'normal14' || k === 'unread'; if (k.startsWith('late')) { yield 9; if (stats.cmds.bot_quota) no('no config yet, and bot_quota was sent'); botCfg(10, 'fill'); cvars.mp_freezetime = 5; if (k === 'laterestart') restartAt = time + 0.1; }
    yield 2.5; const n = bots().length; if (keeps ? n < 8 || stats.cmds.bot_quota : n || stats.cmds.bot_quota !== 1) no(k + ': ' + (stats.cmds.bot_quota || 0) + ' times bot_quota'); if (keeps) return hit('nobots: ' + k + ' stays');
    yield 0.5; botCfg(10, 'fill'); yield 30; if (!bots().length || stats.cmds.bot_quota !== 1) no(k + ': an admin\'s bots later in the map were taken'); return hit('nobots: ' + k + ' goes, once');
  }
  const ends = function* (what) { const r = D.stats.rounds; yield until(() => D.stats.rounds > r && D.game.phase === 'battle', what + ': the round to end by its clock and the next battle', 130); }, set = (n) => botCfg(n, 'normal');
  const flies = function* (what) { yield until(() => all().some((p) => p.aiRole === 'pilot' && p.heli && p.heli.state === 'flying'), what + ': an AI pilot in the air', 60); yield until(() => all().filter((p) => p.aiRole).length > 1 && all().some((p) => p.bot && p.kit === 'at'), what + ': a second bot with a role, and an AT man', 40); };
  CONFIG.CONQUEST.ROUND_SECONDS = 75; yield* ends('without bots'); clean('without bots'); for (const c of men()) say(c, '!bots 10'); yield* ends('without bots again'); clean('without bots again'); if (bots().length) no('a chat line brought bots'); hit('nobots: two rounds with ' + men().length + ' human(s) alone');
  yield 5; set(10); yield 15; clean('ten bots joined in the round'); if (bots().length !== 10 || !bots().some((c) => P(c).deployed)) no('they do not play'); reloadNow = true; yield 1; CONFIG.CONQUEST.ROUND_SECONDS = 75; yield 14; clean('and a script reload'); hit('nobots: bots that join a round are soldiers');
  yield* ends('with bots'); if (!D.game.ai) no('no roles in the next round'); yield* flies('the next round'); reloadNow = true; yield 1; CONFIG.CONQUEST.ROUND_SECONDS = 75; if (!D.game.ai) no('the roles went with a script reload'); yield* flies('after a script reload'); hit('nobots: the next round gives them their roles');
  set(0); yield 3; clean('the last bot left'); yield* ends('after the last bot'); clean('a round after the last bot'); if (D.game.ai) no('roles for nobody'); hit('nobots: the last bot leaves in the middle of a round');
  yield until(() => D.game.phase === 'end', 'the end of the round', 90); set(10); yield until(() => D.game.phase === 'battle', 'the next battle', 60); yield* flies('ten bots between two rounds'); hit('nobots: bots that join between two rounds');
});
if (SCEN === 'fulltickets') piece('more tickets on a full server', 2, function* () {
  let C = CONFIG.CONQUEST; const G = () => D.game, sides = () => ctls.filter((c) => c.connected !== false && (c.team === 2 || c.team === 3)).length;
  const is = (n, what) => { if (G().full !== n || G().tickets[2] > n || G().tickets[3] > n || Math.max(G().tickets[2], G().tickets[3]) < n - 40) throw new Error(what + ': ' + JSON.stringify([G().full, G().tickets, G().phase]) + ', wanted ' + n); };
  const bar = (w, what) => { for (const c of ctls) if (!c.bot && shows(c.slot, 'mv_obj') && !shows(c.slot, 'mv_tkbar_t', w)) throw new Error(what + ': the bar of player ' + c.slot + ' is not ' + w); if (!ctls.some((c) => !c.bot && shows(c.slot, 'mv_tkbar_t', w))) throw new Error(what + ': nobody has a bar at ' + w); };
  const next = function* (phase) { const r = G().round; if (phase === 'prep') restartAt = time + 0.05; yield until(() => (phase !== 'prep' || G().round !== r || G().phase === 'prep') && G().phase === phase, 'the ' + phase, 60); yield 0.2; };
  if (C.FULL.ON !== false || C.FULL.ABOVE !== 40 || C.FULL.TICKETS !== 900) throw new Error('shipped: ' + JSON.stringify(C.FULL)); hit('full: shipped OFF, 900 above 40');
  const n = sides(); C.FULL.ABOVE = n - 1; C.FULL.TICKETS = 900;
  yield* next('battle'); is(C.TICKETS, 'switched off'); hit('full: off, a full server starts as always');
  C.FULL.ON = true; yield 1; is(C.TICKETS, 'switched on in a running round'); hit('full: a running round keeps its tickets');
  yield* next('prep'); is(900, 'a full server'); yield 2; bar('w20', 'at the start'); yield* next('battle'); is(900, 'the battle on a full server'); hit('full: ' + n + ' players start with 900, bars full');
  G().tickets[2] = 450; yield 2; bar('w10', 'half of 900'); hit('full: the bar is a share of 900');
  const el = G().tickets[3]; reloadNow = true; yield 0.3; if (G().full !== 900 || G().tickets[2] > 450 || G().tickets[2] < 440 || G().tickets[3] < el - 10) throw new Error('after a reload: ' + JSON.stringify([G().full, G().tickets])); yield 4; bar('w10', 'after a reload'); hit('full: a script reload keeps 900 as the full bar');
  C = CONFIG.CONQUEST; C.FULL.ON = true; C.FULL.TICKETS = 900;      // (the reload loaded a fresh CONFIG)
  C.FULL.ABOVE = n; yield* next('prep'); is(C.TICKETS, n + ' players, ABOVE ' + n); C.FULL.ABOVE = n - 1; yield* next('battle'); is(900, 'filled up during the prep'); hit('full: counted again when the battle begins');
  yield* next('prep'); is(900, 'a full server again'); C.FULL.ABOVE = n; yield* next('battle'); is(C.TICKETS, 'left during the prep');
  const w = ctls.find((c) => c.connected !== false && !c.bot && (c.team === 2 || c.team === 3) && !c.stunt); w.pawn.hp = 0; die(w.pawn, undefined); w.team = 1; w.spec = true; C.FULL.ABOVE = sides(); yield 0.5;
  if (sides() !== n - 1) throw new Error('no spectator'); yield* next('prep'); is(C.TICKETS, 'a spectator is no player'); yield* next('battle'); is(C.TICKETS, 'a spectator is no player (battle)'); hit('full: who left or watches does not count');
  C.FULL.ON = false;
});
const FUZZ = SCEN === 'fuzz' ? (await import('./mock_fuzz.mjs')).makeFuzz({ opt, IN, DT, DF, hooks, ctls, stats, world, L, plugin, D: () => D, time: () => time, ground, fail, fails, at, spawn, die, addPlayer, depart,
  restart: () => { if (restartAt < 0) restartAt = time + 0.05; }, reload: () => { reloadNow = true; } }) : null;
// hook=<module>: makeHook(engine) -> { act(step), after(step), end() }, called before and after each think (test/combatfx_hook.mjs)
const HOOK = opt.hook ? (await import(pathToFileURL(path.resolve(root, opt.hook)).href)).makeHook({ cvars, opt, IN, Instance, die, hooks, ctls, stats, world, Ent, fail, ground, plugin, addPlayer, depart, waterZ: L.map.water_z, footOut: (x, y) => D.fn.footOut(x, y), hardRound: () => { restartAt = time; }, softRound: () => D.fn.resetRound(true), hudText: (slot, id) => textOf(slot, id), reload: () => { reloadNow = true; }, D: () => D, time: () => time }) : null;
// ------------------------------------------------------------------ chaos (mv-1.6): the bridge, the armory and the shop under random play
// `32 300 scenario=chaos plugin=1`, 16 to 64 players. Turns of 30 s of random events and 18 s of calm. The plugin goes quiet (its lines and
// answers are lost, as when it is unloaded), comes back as a new copy with an empty ledger, is reloaded between two pings, loses and regains
// features, changes prices and limits; players join, leave (and come back in another slot), change sides, die, play a bot, buy, ask for classes and
// crates and get, change and lose looks in every state; rounds restart, the script is reloaded. chaosTick: what must hold in every tick, with
// all of invariants(). chaosCalm: after the calm everybody wears, holds and reads what the server (or its absence) says.
const CH = { on: SCEN === 'chaos', turn: 48, calm: 18, sid: 0, away: [], muteAt: -1, offAt: -1, bad: new Map(), wrong: new Map(), n: {} };
// its own random numbers: the run's Math.random (the script's too) is a plain congruential one, whose neighbours are not independent
let chS = (+(opt.seed || 7) * 2654435761) >>> 0;
const chR = () => { chS = (chS + 0x6D2B79F5) >>> 0; let t = chS; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
const CHSTATES = ['foot', 'dead', 'lobby', 'aboard', 'gun', 'botbody'];
if (CH.on) {
  // looks no class uniform has: seen on the wrong man they give themselves away
  for (const [id, side, keys] of [['packnva', 't', []], ['packnvarifle', 't', ['rifleman', 'support']], ['packus', 'ct', []], ['packussniper', 'ct', ['sniper', 'pilot']]]) plugin.catalog.set(id, { kind: 'skin', side, keys, path: 'player/gmod/' + id + '/' + id });
  for (const k of ['quiet', 'back', 'reload', 'features', 'prices', 'join', 'leave', 'side', 'death', 'body', 'round', 'script', 'packs', 'grenades']) CH.n[k] = 0;
  for (const s of CHSTATES) { CH.n['buy ' + s] = 0; CH.n['look ' + s] = 0; }
}
const chState = (c) => { const q = P(c); return c.ctrl ? 'botbody' : !q || !q.team ? '' : c.pawn.hp <= 0 ? 'dead' : !q.deployed ? 'lobby' : q.heli ? 'aboard' : q.mount >= 0 || q.board ? 'gun' : 'foot'; };
const chPick = (l) => l[Math.floor(chR() * l.length)];
const chDid = (k) => { CH.n[k]++; };
// a human in the state that `what` was done in least so far
function chWho(what) {
  const hs = everyone().filter((c) => !c.bot && !c.spec), by = CHSTATES.filter((s) => hs.some((c) => chState(c) === s)).sort((a, b) => CH.n[what + ' ' + a] - CH.n[what + ' ' + b])[0];
  if (!by) return null; chDid(what + ' ' + by); return chPick(hs.filter((c) => chState(c) === by));
}
const chChat = (c, text) => hooks.chat({ player: c, text, team: c.team });      // (not say(): no gifts)
function chEndBody(c, kill) {
  const bp = c.ctrl; if (!bp) return;
  if (kill && bp.hp > 0 && bp.valid) bp.TakeDamage({ damage: 500, damageTypes: DT.BULLET, damageFlags: DF.FORCE_DEATH });
  c.ctrl = null; bp.driver = null; hooks.botctl && hooks.botctl({ controller: c }); if (ctls[c.slot] === c && !c.gone) spawn(c);
}
function chQuiet(on) { if (plugin.mute === on) return; plugin.mute = on; CH.muteAt = on ? time : -1; }
function chFeatures(f) { plugin.features = f; plugin.skins = f.includes('skins'); CH.offAt = f.includes('economy') ? -1 : time; }
const CHFEAT = ['economy-skins-shop-credits', 'economy-skins-shop-credits', 'skins-shop-credits', 'economy-skins-shop', 'economy-shop-credits', 'economy-credits', 'credits'];
// k: which event (0 to 1); given for the ones every turn must have
function chaosEvent(k) {
  if (k < 0.22) { const c = chWho('buy'); if (!c) return; const g = chState(c) === 'foot' && (chR() < 0.5 || !plugin.nadesSold);      // (what a man on foot asks for is a grenade in half of the cases: elsewhere none is sold)
    if (g) plugin.setPoints(c.slot, 2 + Math.floor(chR() * (plugin.cap - 1))); else if (chR() < 0.7) plugin.setPoints(c.slot, Math.floor(chR() * (plugin.cap + 1))); const w = g ? chPick(['!armory frag', '!armory smoke', '!armory molotov', '+smoke', '+fire', '+frag']) : chPick(['!armory rifle', '!armory m4s', '!buy awp', '!armory frag', '!armory smoke', '!armory molotov', '!armory pilot', '!pilot', '!ak', '!awp', '!rifle', '!sniper', '!mg', '!class support', '!class infantry', '!crate', '!armory', '!req', '!looks', '+smoke', '+fire', '+frag']); if (w[0] === '+') plugin.chat(c.slot, w.slice(1)); else chChat(c, w); }
  else if (k < 0.5) {      // the server gives, changes or takes a look
    const c = chWho('look'); if (!c) return; const w = plugin.wearOf(c), side = chR() < 0.85 ? (c.team === 2 ? 't' : 'ct') : c.team === 2 ? 'ct' : 't';
    if (w.size && chR() < 0.4) plugin.take(c, chPick([...w.values()])); else plugin.give(c, chPick([...plugin.catalog].filter(([, x]) => x.side === side).map(([id]) => id)));
  }
  else if (k < 0.58) { if (everyone().length < Math.min(64, N + 4)) { let s = 0; while (ctls[s]) s++; const c = addPlayer(chR() < 0.3, s); c.sid = CH.away.length && chR() < 0.6 ? CH.away.shift() : 'h' + (++CH.sid); chDid('join'); } }
  else if (k < 0.64) { const c = chPick(everyone()); if (everyone().filter((x) => !x.bot).length > N / 3) { chEndBody(c, true); for (const x of everyone()) if (x.ctrl === c.pawn) chEndBody(x, false); if (!c.bot) CH.away.push(plugin.idOf(c)); hooks.disc({ playerSlot: c.slot }); c.pawn.valid = false; ctls[c.slot] = undefined; chDid('leave'); } }
  else if (k < 0.70) { const c = chPick(everyone().filter((x) => !x.ctrl && !x.pawn.driver)); if (c.pawn.hp > 0) { c.pawn.hp = 0; die(c.pawn, undefined); } c.team = other(c.team); chDid('side'); }
  else if (k < 0.80) { const c = chPick(everyone().filter((x) => x.pawn.hp > 0)); if (c) { c.pawn.TakeDamage({ damage: 500, damageTypes: DT.BULLET, damageFlags: DF.FORCE_DEATH }); chDid('death'); } }
  else if (k < 0.86) {      // a dead human takes a bot over
    const a = everyone().find((c) => !c.bot && !c.spec && !c.ctrl && c.pawn.hp <= 0), b = a && everyone().find((c) => c.bot && c.team === a.team && c.pawn.hp > 0 && !c.pawn.driver && P(c) && P(c).deployed);
    if (b) { a.ctrl = b.pawn; b.pawn.driver = a; a.ctrlUntil = time + 2 + chR() * 6; hooks.botctl && hooks.botctl({ controller: a }); chDid('body'); }
  }
  else if (k < 0.885) { if (!plugin.mute) { chQuiet(true); chDid('quiet'); } }
  else if (k < 0.915) { if (plugin.mute) chBack(); }
  else if (k < 0.94) { if (!plugin.mute) { plugin.reload(true, 5, false); chDid('reload'); } }
  else if (k < 0.96) { if (!plugin.mute) { chFeatures(chPick(CHFEAT)); plugin.sendOn(); chDid('features'); } }
  else if (k < 0.98) { plugin.rules.costs = chR() < 0.5 ? {} : { rifle: Math.floor(chR() * 20), awp: chR() < 0.3 ? -1 : 9 }; plugin.sendCosts(); plugin.setLimits(chR() < 0.5 ? {} : { sniper: 1 + Math.floor(chR() * 4), pilot: 2 }); chDid('prices'); }
  else if (k < 0.99) { if (!D.game.over && restartAt < 0) { restartAt = time + 0.02; chDid('round'); } }
  else { for (const c of everyone()) if (c.ctrl) chEndBody(c, true); reloadNow = true; chDid('script'); }      // (tools only: a reloaded script does not know who plays whose bot)
}
// a new copy without the economy says nothing before the script does (WarfareMode docs/CONTRACT.md section 5), and the script's
// hellos are 20 s apart, and three until the next round: they might not meet before the calm is over. So the copy has the economy when the
// script has lost the old one, or is about to (it waits for an answer of the old one)
function chSpeak() { if (!plugin.eco() && (!D.srv.on || D.srv.pend.size)) chFeatures(CHFEAT[0]); }
// it is back: a new copy of the plugin (loaded again; it knows the pack's models, as after most reloads: chaosStep's is the copy that does not), or, once the script has
// noticed the loss, the same one, found by the script's own hello
function chBack(fresh) {
  const same = !fresh && !D.srv.on && D.srv.hellos < CONFIG.SERVER.HELLO_MAX && chR() < 0.4;
  chQuiet(false); for (const g of plugin.gate.values()) g.wanted = '';      // (a held model has long been set or dropped: the real plugin's timers go on)
  if (!same) { if (chR() < 0.3) chFeatures(chPick(CHFEAT)); chSpeak(); plugin.reload(true, 5, true); } chDid('back');
}
function chaosStep(step) {
  for (const c of everyone()) if (c.ctrl && (c.ctrl.hp <= 0 || !c.ctrl.valid || time > c.ctrlUntil || (restartAt > 0 && restartAt - time < 0.1))) chEndBody(c, true);
  const at0 = time % CH.turn, turn = Math.floor(time / CH.turn);
  if (time < 12) return;
  if (at0 < CH.turn - CH.calm) {
    if (step % 8 === 0 && chR() < 0.55) chaosEvent(chR());
    // and at 14 s of the turn, by its number: gone, reloaded, other features, a new round, a script reload; at 20 s back if it is gone
    if (step % 64 === 0 && Math.floor(at0) === 14) chaosEvent([0.87, 0.92, 0.95, 0.985, 0.995][turn % 5]); if (step % 64 === 0 && Math.floor(at0) === 20) chaosEvent(0.9);
    return;
  }
  if (CH.settled !== turn) {      // the calm begins: two turns in three with the plugin there, every feature on in one of them
    CH.settled = turn; for (const c of everyone()) if (c.ctrl) chEndBody(c, true);
    if (turn % 3 === 2) { if (!plugin.mute) { chQuiet(true); chDid('quiet'); } } else { if (turn % 3 === 0 && plugin.features !== CHFEAT[0]) { chFeatures(CHFEAT[0]); if (!plugin.mute) plugin.sendOn(); } if (plugin.mute) chBack(true); else if (!D.srv.on) { chSpeak(); plugin.reload(true, 5); } }
  }
  if (CH.turn - at0 < 2.2 && step % 32 === 0) chaosCalm(CH.turn - at0 < 0.6);
}
const chUniform = (team) => new Set(['RIFLEMAN', 'SNIPER', 'SUPPORT', 'AT', 'RTO', 'ARTILLERY', 'PILOT'].flatMap((k) => D.fn.skinList(team, k)));
function chaosTick() {
  const eco = D.srv.on && D.srv.eco, S = CONFIG.SERVER, wait = S.PING_EVERY + S.ANSWER_WAIT + 0.5;
  if (eco && plugin.mute && time - CH.muteAt > wait) fail('chaos: the plugin has been gone for ' + (time - CH.muteAt).toFixed(1) + ' s and the script still counts on it');
  if (eco && !plugin.mute && CH.offAt >= 0 && time - CH.offAt > 0.5 && D.srv.onAt > CH.offAt) fail('chaos: the economy is off and the script still has it');
  if (D.stats.shopRefused) fail('chaos: the script refused a look: the plugin only sends him ones it listed, for his side and class');
  const U = { 2: chUniform(2), 3: chUniform(3) };
  for (const c of everyone()) {
    const m = c.pawn.model, n = CH.wrong.get(c.slot) || 0; CH.wrong.delete(c.slot); if (c.spec || c.pawn.hp <= 0 || m.startsWith('agents/') || U[c.team].has(m)) continue;
    // his class uniform was asked for in the very tick in which he went over: the plugin reads that line when he is on the new side, keeps it for
    // his next life, and the script's next line puts it right a tick later (the C# plugin does the same, twin.mjs)
    // (27 Dec: the same with a look of the shop, seen for two ticks in the briefing room; whoever keeps one longer fails)
    const theirs = U[other(c.team)].has(m) || [...plugin.catalog.values()].some((x) => 'models/' + (x.path || x.map) + '.vmdl' === m && x.side !== (c.team === 2 ? 't' : 'ct'));
    if (theirs && n < 2) { CH.wrong.set(c.slot, n + 1); continue; }
    const it = [...plugin.catalog.values()].find((x) => 'models/' + (x.path || x.map) + '.vmdl' === m && x.side === (c.team === 2 ? 't' : 'ct'));
    if (it && it.path) CH.n.packs++;
    if (c.bot || !it) fail('chaos: slot ' + c.slot + ' (' + (c.bot ? 'bot' : 'human') + ', team ' + c.team + ', ' + chState(c) + ') wears ' + m + ' (t ' + time.toFixed(1) + ')');
  }
  invariants();
}
// what he should wear now: the server's look for his class on this side when it has the shop and the build can show it, else the class uniform
function chWants(c) {
  const q = P(c), key = q.cls === 'pilot' && !c.bot || q.aiRole === 'pilot' || q.role === 'air' || (q.heli && q.heli.seats[q.seat] && q.heli.seats[q.seat].kind === 'pilot') ? 'PILOT' : q.role === 'artillery' ? 'ARTILLERY' : CONFIG.SKIN_KEY[q.cls] || 'RIFLEMAN';
  if (!c.bot && !plugin.mute && plugin.features.includes('shop')) {
    const it = plugin.catalog.get(plugin.wearOf(c).get('skin:' + (c.team === 2 ? 't' : 'ct') + ':' + key.toLowerCase()));
    if (it && (it.path ? plugin.packs : [...world.values()].some((e) => e.model === 'models/' + it.map + '.vmdl'))) return 'models/' + (it.path || it.map) + '.vmdl';
  }
  const l = D.fn.skinList(c.team, key); return l[c.slot % l.length];
}
// looked at every half second for the last 2 s of the calm; what is still wrong at the end (and was all the time) fails
function chaosCalm(last) {
  const now1 = new Set(), no = (what) => { now1.add(what); CH.bad.set(what, (CH.bad.get(what) || 0) + 1); };
  const there = !plugin.mute, eco = there && plugin.features.includes('economy');
  if (D.srv.on !== there || !!(D.srv.on && D.srv.eco) !== eco || D.fn.armoryOpen() !== eco) no('server mode ' + D.srv.on + ', economy ' + D.srv.eco + ', armory ' + D.fn.armoryOpen() + ' with the plugin ' + (there ? 'there: ' + plugin.features : 'gone'));
  if (D.shop.on !== (there && plugin.features.includes('shop'))) no('the shop is ' + D.shop.on + ' with ' + (there ? plugin.features : 'no plugin'));
  if (D.srv.queue.length || [...D.srv.pend.keys()].some((k) => k !== '-1:ping')) no('lines or questions left over: ' + D.srv.queue.length + ', ' + [...D.srv.pend.keys()]);
  for (const c of everyone()) {
    const q = P(c); if (!q || c.spec || q.team !== c.team) continue;
    if (!c.bot) {
      const a = plugin.acc(c.slot), its = eco && a ? a.points + ' ' + [...a.unlocks, ...a.nades].sort() : '0', mine = eco ? q.rq + ' ' + [...q.unlocks].sort() : String(q.rq);
      if (its !== mine) no('slot ' + c.slot + ' has ' + mine + ', the server says ' + its);
    }
    if (c.pawn.hp > 0 && time - c.pawn.bornAt > 3 && c.pawn.model !== chWants(c)) no('slot ' + c.slot + ' (' + (c.bot ? 'bot ' : '') + q.cls + ', ' + chState(c) + ') wears ' + c.pawn.model + ', should wear ' + chWants(c) + ' (born ' + c.pawn.bornAt.toFixed(1) + ', script: ' + [q.skinKey, q.skinModel, q.uniformDone, q.skinAsk].join(' ') + ')');
  }
  if (last) { for (const [w, n] of CH.bad) if (n >= 4 && now1.has(w)) fail('chaos, calm at t ' + time.toFixed(0) + ': ' + w); CH.bad.clear(); hit('chaos: calm checks'); }
}
const thinkTimes = [];
for (let step = 0; step < SECONDS * 64 && !balDone; step++) {
  time += DTICK;
  for (let i = later.length - 1; i >= 0; i--) if (later[i].at <= time) { const f = later[i].fn; later.splice(i, 1); f(); }
  if (restartAt > 0 && time >= restartAt) {       // CS2 starts the next round: map entities are re-created, everyone respawns
    restartAt = -1; stats.rounds++;
    if (hooks.beginRestart) hooks.beginRestart();      // (the old entities are still there)
    makeWorld(); roundStart();
    for (const c of everyone()) spawn(c);
  }
  // (PT9 1a) the mode config lands after OnActivate (modecfg=1, scenario pt9): mp_freezetime back to 5, a warmup that restarts the round
  if (MODECFG && step === 32) { Object.assign(cvars, { mp_respawn_on_death_t: 0, mp_respawn_on_death_ct: 0, mp_roundtime: 3, mp_buytime: 45, mp_startmoney: 1000, mp_free_armor: 2, mp_death_drop_gun: 1, mp_solid_teammates: 2, mp_respawnwavetime_t: 10, mp_timelimit: 5 }); cvars.mp_freezetime = 5; cvars.mp_team_intro_time = 6.5; if (BOTSIM) { const k = opt.botcfg || 'fill'; if (!k.startsWith('late')) botCfg(...({ comp: [10, 'competitive'], normal10: [10, 'normal'], normal14: [14, 'normal'] }[k] || [10, 'fill'])); } warmup = true; warmupEndAt = time + (cvars.mp_warmuptime || 60); restartAt = time + 0.1; stats.modeCfg = 1; }
  if (warmup && warmupEndAt > 0 && time >= warmupEndAt) { warmup = false; warmupEndAt = -1; restartAt = time + 0.1; stats.warmupRestarts = (stats.warmupRestarts || 0) + 1; }
  // (PT9 1c) a cursor must never stay on a player who is in the field, dead, or gone (a quarter second of grace for the deploy tick)
  for (const [slot] of capturedBy) {
    const c = ctls[slot], pw = c && (c.ctrl || c.pawn), out = !c || c.gone || c.spec || !pw || pw.hp <= 0 || pw.pos.z > LOBBY_Z + 400;
    if (!out) { if (c) c.capOut = 0; continue; }
    if (c && !c.capOut) { c.capOut = time; continue; }
    if (!c || time - c.capOut > 0.25) { fail('input capture leaked: slot ' + slot + ' still in cursor mode ' + (!c || c.gone ? 'after leaving' : pw.hp <= 0 ? 'while dead' : 'in the field') + ' (t ' + time.toFixed(1) + (c && P(c) ? ', deployed ' + P(c).deployed + ', capOn ' + P(c).capOn : '') + ')'); stats.capLeaks = (stats.capLeaks || 0) + 1; capturedBy.delete(slot); }
  }
  fillBots();
  if (FUZZ && step > 64 * 5) FUZZ.act();
  if (SCEN === 'churn' && step > 64 * 20) churn(step);
  // fix pass 16 Dec: a reload on the win screen keeps the end phase and the round count (the next round is not numbered twice)
  if (SCEN === 'reload' && step === 64 * 240 && !D.game.over) D.game.tickets[2] = 0;      // a round end to reload on (the win screen)
  if (SCEN === 'reload' && D.game.over && !endReload) { endReload = { round: D.game.round, rounds: D.game.rounds, done: false }; reloadNow = true; }
  if (endReload && !endReload.done && endReload.checkNext && !D.game.over && D.game.phase === 'prep') {
    endReload.done = true;
    if (D.game.round !== endReload.round + 1) fail('a reload on the win screen: the next round is ROUND ' + D.game.round + ' after ROUND ' + endReload.round);
    else hit('script reload on the win screen');
  }
  if ((SCEN === 'reload' && (step === 64 * 100 || step === 64 * 200)) || reloadNow) {
    reloadNow = false; reloadedAt = time;      // the tools reload the script: new module state, same world and pawns
    const mem = hooks.reloadCfg && hooks.reloadCfg.before ? hooks.reloadCfg.before() : undefined;
    const tk = { ...D.game.tickets }, owners = D.flags.map((f) => f.owner);
    if (D.stats.aiPilotGunTicks) stats.aiPilotGunTicks = (stats.aiPilotGunTicks || 0) + D.stats.aiPilotGunTicks;      // (a counter the script does not carry over; the chin gun check at the end)
    Instance._next = undefined; hooks.reloadCfg = null;
    await loadScript();
    if (!hooks.reloadCfg || !hooks.reloadCfg.after) fail('the reloaded script has no OnScriptReload after()'); else hooks.reloadCfg.after(mem);
    if (D.game.tickets[2] !== tk[2] || D.game.tickets[3] !== tk[3]) fail('tickets not carried over a script reload');
    if (D.flags.map((f) => f.owner).join() !== owners.join()) fail('flag owners not carried over a script reload');
    if (endReload && !endReload.checkNext) {
      endReload.checkNext = true;
      if (!D.game.over || D.game.phase !== 'end' || D.game.rounds !== endReload.rounds) fail('a reload on the win screen left the end phase (over ' + D.game.over + ', phase ' + D.game.phase + ', rounds ' + D.game.rounds + ' was ' + endReload.rounds + ')');
    }
    hit('script reload');
  }
  if (PIECED) runPieces();
  if ((SCEN === 'shop' || SCEN === 'server') && D && D.guns) for (const tm of [2, 3]) for (const g of D.guns[tm] || []) g.graceUntil = 1e9;      // (no "ENEMY GUN DOWN" over the message looked for)
  for (const c of everyone()) {
    const p = c.pawn; p.keys = 0; p.quick = 0;
    if (c.spec || p.hp <= 0) continue;
    // crude pawn physics: walking pawns fall
    if (p.mt === 2 && p.pos.z > LOBBY_Z + 400) {
      const g = ground(p.pos.x, p.pos.y);
      if (p.pos.z > g + 1) { p.vel.z -= 800 * DTICK; p.pos.z += p.vel.z * DTICK; if (p.pos.z <= g) { const v = -p.vel.z; p.pos.z = g; p.vel.z = 0; if (v > 580) { stats.falls++; p.TakeDamage({ damage: Math.min(300, (v - 580) * 0.4 + 5), damageTypes: DT.FALL }); } } }
      else { p.pos.z = Math.max(p.pos.z, g); p.vel.z = 0; }
      if (p.hp <= 0) continue;
    }
    const pr = P(c);
    if (c.stunt) { let k = c.hold; if (c.q.length) { k |= c.q[0].k; p.quick = c.q[0].quick || 0; if (--c.q[0].n <= 0) c.q.shift(); } p.keys = k; continue; }
    if (!pr || !pr.deployed) {
      if (BAL && !c.bot && pr && pr.team && c.drv.picked !== c.drv.born && ['walker', 'observer', 'mount'].includes(jobOf(c))) { c.drv.picked = c.drv.born; pickDeploy(c, pr); }
      else if (!BAL && !c.bot && step % 200 === (c.slot * 7) % 200) { if (captured(c.slot)) click(c, 'mv_brief_bsp'); else tap(c, IN.RELOAD); }
      continue;
    }
    if (c.bot) { if (!pr.heli && pr.mount < 0) walk(c, pr, step); continue; }
    const job = jobOf(c);
    if (BAL) {
      balAbility(c, pr, step);
      // (21 Dec) a human driver holding a fire mission token uses it on the thickest enemy group within 6000 u, as a player would (the
      // hold of E is the observer's own driver's; this stands in for every other job: callMission is the hold's end)
      if (pr.msnTok > 0 && pr.role === 'infantry' && !pr.heli && pr.mount < 0 && !pr.board && (step + c.slot) % 64 === 0) {
        const hs = hotSpot(c.team, p.pos, 6000);
        if (hs && d2(p.pos, hs) > 500) { D.fn.callMission(pr, { x: hs.x, y: hs.y, z: hs.z }); stats.balStreakUses = (stats.balStreakUses || 0) + 1; }
      }
      if (job === 'pilot' && pr.cls === 'pilot') drivePilotBal(c, pr, step);
      else if (job === 'crew' && !pr.heli && pr.mount < 0) driveCrewBal(c, pr, step);
      else if (job === 'rider' || pr.heli) driveRiderBal(c, pr, step);
      else if (job === 'mount' || pr.mount >= 0) driveMountBal(c, pr, step);
      else if (job === 'observer' && pr.role === 'infantry') driveObserverBal(c, pr, step);     // (no streak gift in balance runs)
      else walk(c, pr, step);
    }
    else if (job === 'pilot' && pr.cls === 'pilot') drivePilot(c, pr, step);
    else if (job === 'crew' && !pr.heli && pr.mount < 0) driveCrew(c, pr, step);
    else if (job === 'rider' || pr.heli) driveRider(c, pr, step);
    else if (job === 'mount' || pr.mount >= 0) driveMount(c, pr, step);
    else if (job === 'observer' && pr.role === 'infantry') { msnGift(c); driveObserver(c, pr, step); }
    else walk(c, pr, step);
    if (c.q.length) { p.keys |= c.q[0].k; if (--c.q[0].n <= 0) c.q.shift(); }
  }
  // chat: roles, kits, spawn choices, help, bots
  if (step === 64 * 2) for (const c of everyone()) { if (c.bot) continue; const j = jobOf(c); if (j === 'pilot') say(c, '!air'); if (j === 'crew') say(c, '!infantry'); if (j === 'walker' && !BAL) { if (c.slot % 8 !== 7) say(c, '!infantry'); say(c, ['!rifle', '!mg', '!rifle', '!spawn b'][c.slot % 4]); } if (j === 'walker' && BAL) { const w = ['!mg', CONFIG.ABILITY ? '!medic' : '!mg', '', CONFIG.ABILITY ? '!sniper' : ''][(c.slot >> 1) % 4]; if (w) say(c, w); } }      // (24 Dec: a MEDIC and a SNIPER in four, where the build has them)
  //      // (S5: by slot >> 1, two MG asks a side; the '!at' ask is gone: the launcher is the AI's only since S3, and it went to T walkers only)
  if (step === 64 * 4 && !BAL) { const c = everyone().find((x) => !x.bot); if (c) { say(c, '!roles'); say(c, '!spawn zz'); say(c, 'hello there'); } }
  if (LOWPOP && step === 64 * 6) { for (const c of everyone()) if (!c.bot) say(c, '!bots 3'); botCfg(14 - N, 'normal'); fillBots(); }      // the server's admin brings some more; the chat line of old does nothing
  if (step > 0 && step % (64 * 150) === 0) for (const c of everyone()) { if (!c.bot && !c.stunt && jobOf(c) === 'pilot' && P(c) && P(c).cls !== 'pilot') say(c, '!air'); }
  // (S5) outside the balance runs a pilot-job human also asks again once a new round's battle has begun (the round's reset ended his
  // seat): with only the 150 s tick, a round that ended early left the side with no human pilot for up to 150 s (review2 "pilot back
  // on his pad" waited for one in vain when round 1 ended at 142 s). Balance matches are one round each and keep the old rule.
  if (!BAL && step % 64 === 32 && D.game && !D.game.over) for (const c of everyone()) { if (!c.bot && !c.stunt && jobOf(c) === 'pilot' && P(c) && P(c).team && P(c).deployed && P(c).cls !== 'pilot' && c.drv.askRound !== D.stats.rounds) { c.drv.askRound = D.stats.rounds; say(c, '!air'); } }
  // low population, second half: the AI holds every helicopter, then a human asks for one and must get it
  if (LOWPOP && step === Math.floor(SECONDS * 32)) { CONFIG.AI.PILOTS = 3; CONFIG.AI.MAX_ROLE_SHARE = 1; }
  if (LOWPOP && step === Math.floor(SECONDS * 32) + 64 * 40) {
    for (const team of [2, 3]) {
      const c = humans(team)[1]; if (!c) continue;
      const before = D.helis[team].filter((h) => h.owner >= 0 && ctls[h.owner].bot).length;
      if (c.pawn.hp > 0 && P(c) && P(c).deployed) putAt(c, baseSpot(team));      // roles change at the base
      say(c, '!air');
      // (S3) the PILOT seat ends with his life: a man who died meanwhile asks again when he is back (as a player would)
      for (let k = 1; k <= 20; k++) at(5 * k, () => { const q = P(c); if (ctls[c.slot] === c && c.pawn.hp > 0 && q && q.deployed && !c.stunt && q.cls !== 'pilot' && !D.helis[team].some((h) => h.owner === c.slot)) { putAt(c, baseSpot(team)); say(c, '!air'); } });
      // (S5) a round that ends inside the 110 s gives every airframe back (resetRound) and the PILOT seat with it: nothing to check then
      // (the S5 build's round 2 ended at 416 s, 76 s after the ask: a timing case, not a hand-over failure)
      const r0 = D.stats.rounds;
      // (22 Dec, seed 41) 110 -> 170 s: his crew driver kept him a rifleman for 50 s, then both T airframes were shot down within 15 s; the
      // new one stood on its pad, reserved for him, just as the 110 s ended
      // (24 Dec) he owned one from 20 s on and had died 20 s before the only look at the end: owned at any time counts
      let had = false; for (let k = 1; k < 34; k++) at(5 * k, () => { if (D.helis[team].some((h) => h.owner === c.slot)) had = true; });
      expect(170, 'human ' + c.slot + ' asked for a helicopter the AI held (' + before + ' AI pilots) and owns one', () => { const ok = had || D.helis[team].some((h) => h.owner === c.slot); if (ok) stats.yields++; if (before > 0 && D.stats.rounds === r0) lowpopWindows++; return ok || before === 0 || D.stats.rounds !== r0; });
    }
  }
  // a human takes a gun seat an AI gunner holds
  if (LOWPOP && step % (64 * 30) === 64 * 25) {
    // (S5 round 2) a gun whose seat stands on the ground the mock knows: a seat on a platform (the CT firebase's raised gun, 240 u up)
    // has no floor here, so the human put on its seat fell before his E press (a mock limit, not the game's)
    const m = D.mounts.find((x) => x.user >= 0 && ctls[x.user].bot && Math.abs(x.seat.pos.z - ground(x.seat.pos.x, x.seat.pos.y)) < 60);
    const c = m && everyone().find((x) => !x.bot && x.pawn.hp > 0 && (m.team === x.team) && P(x) && P(x).deployed && !P(x).heli && P(x).mount < 0 && !P(x).board && jobOf(x) !== 'pilot' && jobOf(x) !== 'crew' && P(x).cls !== 'pilot');     // (mockfix review: not a PILOT either: since the PT9 mockfix a second pilot driver is a walker by job yet may hold the class, and his E there is the airframe's, prompt "E  FLY": 4 600 seed 3)      // (overhaul 4: the crew driver walks his man to a gun every tick)
    // (S3) held still for the press (a PILOT who died is INFANTRY again and his observer driver walks him off the seat spot)
    if (m && c) { c.stunt = 'lowpop gun'; c.q = []; c.hold = 0; c.pawn.keys = 0; at(2, () => { if (c.stunt === 'lowpop gun') c.stunt = ''; }); putAt(c, m.seat.pos); press(c, IN.USE); const botSlot = m.user;
      expect(1, 'human ' + c.slot + ' took the emplaced gun from AI gunner ' + botSlot + ' (he was ' + P(c).cls + ', prompt "' + textOf(c.slot, 'mv_prompt_text') + '")', () => { const q = P(ctls[botSlot]), ok = m.user === c.slot && !(q.aiGun && q.aiGun.mount === m);      /* (he may have another gun by now) */ if (ok) stats.yields++; return ok; }); }
  }
  if ((BAL || FEATURES) && D.fn.armoryOpen && D.fn.armoryOpen()) humanBuys(step);
  if (BAL) { if (step % FIGHT.EVERY === 0) fight(); selfAid(step); }
  else {
    // rifle fire: random kills between deployed enemies, bullets on flying helicopters
    if (step % 83 === 0) {
      const all = everyone(), a = all[Math.floor(Math.random() * all.length)], v = all[Math.floor(Math.random() * all.length)];
      const pa = P(a), pv = P(v);
      if (a && a.team !== v.team && !a.spec && !v.spec && !a.stunt && !v.stunt && v.pawn.hp > 0 && a.pawn.hp > 0 && pa && pv && pa.deployed && pv.deployed && !pa.heli && d2(a.pawn.pos, v.pawn.pos) < 4500)
        v.pawn.TakeDamage({ damage: 150, damageTypes: DT.BULLET, attacker: a.pawn, weapon: new Weapon(pa.kit === 'mg' ? MGW[a.team] : RIFLEW[a.team], a.pawn) });
    }
    if (step % 30 === 0 && hooks.bullet) {
      const flying = [2, 3].flatMap((t) => D.helis[t]).filter((h) => h.state === 'flying' && h.ent);
      if (flying.length) {
        const h = flying[Math.floor(Math.random() * flying.length)], shooters = everyone().filter((c) => c.team !== h.team && !c.spec && c.pawn.hp > 0 && P(c) && P(c).deployed);
        if (shooters.length) { const s = shooters[Math.floor(Math.random() * shooters.length)]; hooks.bullet({ weapon: new Weapon(Math.random() < 0.5 ? 'weapon_m249' : 'weapon_ak47', s.pawn), position: { ...h.pos }, hitEntity: world.get(h.name) }); }
      }
    }
    // a bot thrown out of the playable band must be brought back by the leash
    if (step % (64 * 45) === 64 * 20 && !CH.on) {      // (not in chaos: anything may happen to him there)
      // (overhaul 3 fix pass) never a bot whose pawn a human is playing (bot takeover: the script ticks the human's record, not the
      // bot's, so no leash runs for it; review3 picked one once the gunner budget changed which bot was free)
      const b = everyone().find((c) => c.bot && c.pawn.hp > 0 && !c.pawn.driver && P(c) && P(c).deployed && !P(c).aiRole && !P(c).heli && P(c).mount < 0);
      if (b) { b.pawn.pos = { x: L.map.x + 300, y: 0, z: 40 }; b.drv.goal = { x: L.map.x + 300, y: 0 }; const pawn = b.pawn;
        expect(3, 'bot ' + b.slot + ' outside the band was re-deployed', () => { const ok = ctls[b.slot] !== b || b.pawn !== pawn || !!pawn.driver || b.pawn.hp <= 0 || !P(b) || !P(b).deployed || Math.abs(b.pawn.pos.x) < L.map.x; if (ok) stats.leashOk++; b.drv.goal = null; return ok; }); }
    }
    // disconnect and a slot changing hands
    if (step === 64 * 100 && ctls.length > 8 && !SCEN) { const c = ctls[N - 1]; hooks.disc({ playerSlot: c.slot }); const n = new Ctl(c.slot, c.team, c.bot); ctls[c.slot] = n; c.pawn.valid = false; spawn(n); }
  }
  if (CH.on) chaosStep(step);
  if (plugin) { plugin.tick(); eventWatch(); }
  if (HOOK) HOOK.act(step);
  if (Instance._next !== undefined && Instance._next <= time) {
    Instance._next = undefined;
    if (PROBE) PROBE.before(step);
    const t0 = performance.now(); Instance._think(); const ms = performance.now() - t0;
    if (PROBE) PROBE.after(step);
    if (HOOK) HOOK.after(step);
    thinkMs += ms; thinkN++; if (ms > thinkMax) thinkMax = ms; if (ms > 8) slow++;
    if (step > 640) thinkTimes.push(ms);
    if (CH.on) chaosTick();
  } else if (step > 4) fail('the think loop stopped at ' + time.toFixed(2));
  for (let i = checks.length - 1; i >= 0; i--) if (checks[i].at <= time) { const k = checks[i]; checks.splice(i, 1); let ok = false; try { ok = k.fn(); } catch (e) { ok = false; } if (!ok) fail('expected: ' + k.what + ' (t ' + time.toFixed(0) + ')'); }
  if (step % 16 === 0) {
    for (const f of D.flags) { const k = capsBy[f.id] || (capsBy[f.id] = { 2: 0, 3: 0 }); if (lastOwner[f.id] !== undefined && f.owner !== lastOwner[f.id] && f.owner) k[f.owner]++; lastOwner[f.id] = f.owner; }
    if (D.game.tickets[2] !== ticketsStart || D.game.tickets[3] !== ticketsStart) ticketsMoved = true;
    if (!FUZZ) invariants();
  }
  if (FUZZ) { failHook = FUZZ.collect; try { invariants(); } finally { failHook = null; } FUZZ.check(); }
  if (step % 64 === 0) {
    aiUp.n++;
    for (const f of D.flags) { const o = ownTime[f.id] || (ownTime[f.id] = { 0: 0, 2: 0, 3: 0 }); o[f.owner]++; if (f.contested) contestTime[f.id] = (contestTime[f.id] || 0) + 1; }
    for (const t of [2, 3]) {
      const bots = [...D.players.values()].filter((q) => q.team === t && q.bot);
      if (bots.some((q) => q.aiRole === 'pilot' && q.heli && q.heli.state === 'flying')) aiUp.pilot[t]++;
      if (bots.some((q) => q.aiRole === 'gunner' && (q.heli || q.mount >= 0))) aiUp.gunner[t]++;
      if (bots.some((q) => q.aiRole === 'crew' && q.deployed)) aiUp.crew[t]++;
      if (BAL) { const k = pilotState(t); pilotWhy[k] = (pilotWhy[k] || 0) + 1; for (const q of D.players.values()) if (q.team === t && q.deployed) pool.cls[t][q.cls] = (pool.cls[t][q.cls] || 0) + 1; }
    }
  }
  // (where he really deployed: bots choose for themselves)
  if (BAL) for (const c of ctls) { const q = c && D.players.get(c.slot); if (q && q.deployed && c.depAt !== q.deployedAt) { c.depAt = q.deployedAt; c.depKind = q.heli ? 'heli' : D.fn.ssBase && D.fn.ssBase(q.team) && d2(c.pawn.pos, D.fn.ssBase(q.team)) < 2200 ? 'base' : 'flag'; } }
  if (BAL && step % 640 === 0) pool.line.push(D.game.tickets[2] - D.game.tickets[3]);
  if (BAL && step % 16 === 0) for (const f of D.flags) if (f.owner && !pool.first[f.id]) pool.first[f.id] = [f.owner, +(time - D.game.start).toFixed(0)];
  if (BAL && plugin && plugin.v13 && purseAt.length && D.game.phase === 'battle' && !D.game.over && time - D.game.start >= purseAt[0] * 60) lookAtPurses();
  if (BAL && D.game.over) balDone = D.stats.results[D.stats.results.length - 1];
}
if (PROBE) PROBE.end();
if (HOOK) HOOK.end();
if (FUZZ) FUZZ.end();
try { fs.unlinkSync(dest); } catch (e) {}

// ------------------------------------------------------------------ verdict
const S = D.stats;
const errs = stats.msgs.filter((m) => m.includes('error in') || m.includes('missing entity') || m.includes('failed'));
for (const e of errs.slice(0, 6)) fail('script log: ' + e.slice(0, 600));
for (const n of lookedUpMissing) if (!OPTIONAL.some((r) => r.test(n))) fail('looked up a missing entity: ' + n);
thinkTimes.sort((a, b) => a - b);
const pct = (q) => (thinkTimes.length ? thinkTimes[Math.min(thinkTimes.length - 1, Math.floor(thinkTimes.length * q))] : 0);
const perf = { avg: +(thinkMs / Math.max(1, thinkN)).toFixed(4), p50: +pct(0.5).toFixed(4), p99: +pct(0.99).toFixed(3), p999: +pct(0.999).toFixed(3), max: +thinkMax.toFixed(2), over8ms: slow, ticks: thinkN,
               traces: +(stats.traces / Math.max(1, thinkN)).toFixed(1), hud: +((stats.hud + stats.vars) / Math.max(1, thinkN)).toFixed(1), inputs: +(stats.inputs / Math.max(1, thinkN)).toFixed(1), moves: +((stats.moves + stats.teleports) / Math.max(1, thinkN)).toFixed(1) };
if (BAL) {
  const frac = (o) => ({ t: +(o[2] / Math.max(1, aiUp.n)).toFixed(2), ct: +(o[3] / Math.max(1, aiUp.n)).toFixed(2) });
  const lives = S.heliLives.slice();
  const out = { seed: +(opt.seed || 7), players: ctls.length, humans: everyone().filter((c) => !c.bot).length, ended: !!balDone, secs: balDone ? balDone.secs : Math.round(time), winner: balDone ? balDone.winner : 0,
                tickets: { t: D.game.tickets[2], ct: D.game.tickets[3] }, flagChanges: Object.fromEntries(D.flags.map((f) => [f.id, f.changes])), captures: S.captures,
                abil: S.abilities, recons: S.recons || 0, reconKills: S.reconKills || 0, reconMen: S.reconMen || 0, medBoxes: S.medBoxes || 0, medHeals: S.medHeals || 0, healed: S.healed || 0, streakMissions: S.streakMissions || 0,      // (24 Dec)
                killsBy: S.killsBy, killsOn: S.killsOn, deaths: S.deaths, bleedOn: { t: S.bleedOn[2], ct: S.bleedOn[3] }, deathsOn: { t: Object.values(S.killsOn[2] || {}).reduce((a, b) => a + b, 0), ct: Object.values(S.killsOn[3] || {}).reduce((a, b) => a + b, 0) }, heliLives: lives, heliLost: S.heliLost, heliLostBy: S.heliLostBy, heliDmgBy: S.heliDmgBy, flights: S.flights,
                heliLostTeam: { t: S.heliLostTeam[2], ct: S.heliLostTeam[3] }, heliLivesTeam: S.heliLivesTeam ? { t: S.heliLivesTeam[2], ct: S.heliLivesTeam[3] } : null, heliLostByTeam: S.heliLostByTeam ? { t: S.heliLostByTeam[2] || {}, ct: S.heliLostByTeam[3] || {} } : null, shells: S.shells, shellHits: S.shellHits, missions: S.missions, missionShells: S.missionShells, missionHits: S.missionHits,
                gunsDisabled: S.gunsDisabled, fired: S.fired, rockets: S.rockets, gunShots: S.gunShots, landings: S.landings, own: Object.fromEntries(Object.entries(ownTime).map(([k, o]) => [k, { t: +(o[2] / Math.max(1, aiUp.n)).toFixed(2), ct: +(o[3] / Math.max(1, aiUp.n)).toFixed(2) }])), ai: { pilot: frac(aiUp.pilot), gunner: frac(aiUp.gunner), crew: frac(aiUp.crew) },
                pilotWhy, botGoals: S.botGoals, req: { earned: plugin ? plugin.stats.earned : 0, by: S.reqBy, unlocks: S.unlocks, unlockBy: S.unlockBy, assists: S.assists, capped: plugin ? plugin.stats.capped : 0, botBuys: plugin ? plugin.stats.botBuys : 0 }, ...(plugin && plugin.v13 ? { purse } : {}), pool, second: S.secondHelis || 0, secondEnded: S.secondEnded || 0, contest: Object.fromEntries(D.flags.map((f) => [f.id, contestTime[f.id] || 0])), capsBy: Object.fromEntries(D.flags.map((f) => [f.id, { t: (capsBy[f.id] || {})[2] || 0, ct: (capsBy[f.id] || {})[3] || 0 }])), perf, errors: errs.length + fails.length, fails: fails.slice(0, 5) };
  console.log((JSONONLY ? '' : 'BALANCE ') + JSON.stringify(out));
  process.exit(fails.length ? 1 : 0);
}
const FULL = !SCEN && SECONDS >= 600;
if ((FULL || SCEN === 'restart') && stats.terminate < 1) fail('no round ended (GameRules.TerminateRound never called)');
if (FULL && !process.env.MOCK_NORESTART && stats.rounds < 1) fail('no new round started');
if (!ticketsMoved && !FUZZ && !opt.botcfg) fail('tickets never moved');
if (!FUZZ && !CH.on && (S.flights < 1 || !(maxAlt > 150))) fail('no helicopter flew (flights ' + S.flights + ', max height ' + maxAlt.toFixed(0) + ')');
if (FULL) {
  if (S.captures < 1) fail('no flag was captured');
  if (S.landings < 1) fail('no helicopter landed');
  if (S.heliLost < 1) fail('no helicopter was shot down');
  if (S.shells < 1) fail('no shell landed');
  if (S.rockets < 1) fail('no rocket was fired');
  if (S.missions < 1) fail('no fire mission was called');
  if (S.leash < 1) fail('the bot leash never acted');
}
if (stats.panelIds.size > 1024) fail('more than 1024 HUD panel ids');
// (PT9 / perf B2) the fullest layout copy against the pack budget; the script's own estimate is printed beside the mock's
{
  const pk = Object.entries(packPeak).sort((a, b) => b[1] - a[1]);
  const top = pk[0] || ['-', 0];
  if (top[1] > PACK_BUDGET) fail('HUD layout ' + top[0] + ' packed ~' + Math.round(top[1]) + ' bytes at its peak, over ' + PACK_BUDGET + ' (cs2-gotchas g-da79d7; ' + HUDCOPIES + ' cop' + (HUDCOPIES === 1 ? 'y' : 'ies') + ')');
  if (!JSONONLY) console.log('HUD pack: fullest copy ' + top[0] + ' ~' + (top[1] / 1024).toFixed(1) + ' KB at its peak (budget ' + (PACK_BUDGET / 1024).toFixed(1) + ' KB, ' + pk.length + ' of ' + HUDCOPIES + ' copies used); script estimate ' + ((D.stats.hudPackMax || 0) / 1024).toFixed(1) + ' KB'
    + '; input capture ' + (stats.captureOn || 0) + ' on, clicks ' + (stats.clicks || 0) + ' (' + (stats.clicksLost || 0) + ' not delivered), leaks ' + (stats.capLeaks || 0));
}
// (fix pass 3) a bot flying the solo Apache for a minute or more fires its chin gun (PILOT_GUN) at some point
{ const fly = Object.values(soloFly).reduce((a, b) => a + b, 0); if (!FUZZ && !CH.on && fly >= 60 && !(stats.aiPilotGunTicks > 0) && !(D.stats.aiPilotGunTicks > 0)) fail('a bot flew the solo Apache ' + fly.toFixed(0) + ' s and never fired the chin gun (aiPilotGunTicks 0)');
  if (!JSONONLY) console.log('solo AI Apache: ' + fly.toFixed(0) + ' s flown by a bot, chin-gun ticks ' + (D.stats.aiPilotGunTicks || 0) + ', gunners released ' + (D.stats.aiGunnersReleased || 0) + ' (+' + (D.stats.aiGunnersUnboarded || 0) + ' never boarded)'); }
if (LOWPOP) { for (const k of ['pilot', 'gunner', 'crew']) if (!aiSeen[k]) fail('low population: the AI ' + k + ' never became active'); if (S.aiLandings < 1) fail('low population: the AI pilot never came back to its pad'); if (stats.yields < 1) { if (lowpopWindows > 0) fail('low population: no AI seat was given to a human'); else console.log('low population: seat hand-over NOT EXERCISED (each ask window crossed a round end, and no AI gunner sat at a ground-level gun when a human came by); final fix 21 Dec: was a fail, a timing case (m4 after the outcrops moved the run)'); } }
else if (aiWhenCrowded) fail('AI roles were handed out although both teams had enough humans');
if (SCEN === 'restart') { if (stats.rounds < 2) fail('restart scenario: fewer than two CS2 restarts (' + stats.rounds + ')'); if (!stats.msgs.some((m) => m.includes('restarts its own'))) fail('restart scenario: the script never restarted its own round'); if (S.rounds < 4) fail('restart scenario: only ' + S.rounds + ' rounds'); }
if (SCEN === 'churn') { const n = Object.values(stats.churn).reduce((a, b) => a + b, 0); if (n < 20) fail('churn scenario: only ' + n + ' events'); for (const k of ['pilot-air', 'aboard', 'crew|board']) if (!Object.keys(stats.churn).some((x) => k.split('|').some((w) => x.endsWith(':' + w)))) fail('churn scenario: nobody left from "' + k + '"'); }   // (overhaul 4: a human at a gun is at its sight, "board")
if (SCEN === 'reload' && (cov['script reload'] || 0) < 2) fail('reload scenario: the script was not reloaded twice');
if (SCEN === 'reload' && endReload && !endReload.done) fail('reload scenario: no reload on the win screen was followed into the next round');
// fix pass 16 Dec: a human stepping into a capture circle is told so once (the stake rings have gaps at C and D)
if (SCEN === 'overhaul1') { if (!(D.stats.zoneToasts > 0)) fail('overhaul1: no IN THE ZONE toast for a human entering a circle'); else hit('in-zone toast: ' + D.stats.zoneToasts + ' entries told'); }
if (!SYNTH) for (const [id, c] of contract) if (xmlIds && !c.added && !xmlIds.has(id)) fail('HUD xml lacks contract panel ' + id);
if (HUDNEW) for (const id of ADDED_IDS) if (SCEN === 'edge' && !opt.piece && !stats.panelIds.has(id)) fail('HUD addition ' + id + ' was never used although the HUD lists it');
const unusedIds = [...contract].filter(([, c]) => !c.added && !c.button && !c.textUsed && !c.used.size).map(([id]) => id);      // (PT9: a button gets no calls)
const roles = {}; for (const p of D.players.values()) { const k = p.team + ':' + (p.aiRole ? 'ai-' + p.aiRole : p.role); roles[k] = (roles[k] || 0) + 1; }
console.log('mg_monsoon mock: ' + everyone().length + ' players (' + everyone().filter((c) => !c.bot).length + ' human), ' + SECONDS + ' s' + (SCEN ? ', scenario ' + SCEN : '') + (HUDNEW ? ', HUD additions on' : '') + ', entities ' + (SYNTH ? 'synthesised from layout.json' : 'out/entities.json') + ', script ' + built.lines + ' lines');
console.log('roles', JSON.stringify(roles));
console.log(JSON.stringify({ script: { ...S, heliLives: S.heliLives.length, results: S.results.length }, engine: { hud: stats.hud, vars: stats.vars, panelIds: stats.panelIds.size, fires: stats.fires, dmg: stats.dmg, kills: stats.kills, blocked: stats.blocked, fallBlocked: stats.fallBlocked, falls: stats.falls,
  teleports: stats.teleports, moves: stats.moves, cam: stats.cam, traces: stats.traces, rounds: stats.rounds, terminate: stats.terminate, yields: stats.yields, leashOk: stats.leashOk, kitUses: stats.kit, zeus: stats.gunfire,
  cmds: stats.cmds, setModel: stats.setmodel, maxAlt: Math.round(maxAlt), tickets: D.game.tickets, flags: D.flags.map((f) => f.id + ':' + f.owner).join(' '), churn: stats.churn } }));
if (unusedIds.length) console.log('HUD contract ids never used in this run: ' + unusedIds.join(' '));
// ---- coverage: feature -> times exercised. Set pieces fill cov; the rest comes from the script's own counters.
if (PIECED) {
  const used = (id) => { const c = contract.get(id); return c && (c.textUsed || c.used.size) ? 1 : 0; };
  if (CH.on) { if (plugin.v13) CH.n.grenades = plugin.nadesSold || 0; else delete CH.n.grenades; }      // (none are sold before WarfareMode 1.3)
  if (CH.on) for (const [k, v] of Object.entries(CH.n)) if (SECONDS >= 300 || v) hit('chaos: ' + k, v);
  const table = FEATURES ? {
    ...cov,

    'pad repair': S.padRepairs, 'pad re-arm (rockets)': S.padRearms, 'landing: soft': S.landings,
    'smoke shells': S.smokes, 'belt changes': S.beltReloads, 'board: second flash marker': used('mv_fl1'),
    'event feed lines': S.feed, 'per-minute perf line': S.perfLines,
    'kills by artillery': S.killsBy.arty || 0,
    'assists': S.assists, ...(D.fn.armoryOpen && D.fn.armoryOpen() ? { 'points earned (the plugin\'s)': plugin.stats.earned, 'upgrades bought': S.unlocks } : {}),
    'helicopter lost with riders (crash kills)': Object.entries(S.killsBy).filter(([k]) => !['rifle', 'mg', 'other'].includes(k)).reduce((a, [, v]) => a + v, 0),
  } : cov;
  const need0 = !opt.piece && (!FEATURES || SECONDS >= 600);
  console.log('coverage (feature -> times exercised):');
  for (const [k, v] of Object.entries(table)) { console.log('  ' + String(Math.round(v * 10) / 10).padStart(6) + '  ' + k); if (need0 && !(v > 0)) fail('coverage: "' + k + '" was never exercised'); }
  for (const pc of pieces) if (!pc.done && need0) fail('set piece "' + pc.name + '" did not finish (waiting for: ' + (pc.what || 'its start') + ')');
}
console.log('script time: ' + perf.avg.toFixed(3) + ' ms/tick avg, p50 ' + perf.p50.toFixed(3) + ', p99 ' + perf.p99 + ', p99.9 ' + perf.p999 + ', max ' + perf.max + ' ms over ' + thinkN + ' ticks, ' + slow + ' over 8 ms; per tick: ' +
  perf.traces + ' traces, ' + perf.hud + ' HUD calls, ' + perf.inputs + ' key reads, ' + perf.moves + ' moves (the stand-in engine\'s own time is included)');
// (overhaul 6, S1) the plugin bridge: models on dead pawns, the script's own SetModel while the plugin had the skins, the plugin's counters
if (!JSONONLY) console.log('server bridge: ' + (PLUGIN ? 'stand-in plugin ' + JSON.stringify(plugin.stats) + ', script srv ' + JSON.stringify({ on: D.srv.on, skins: D.srv.skins, sent: D.srv.sent, got: D.srv.got, bad: D.srv.bad, lost: D.srv.lost, pings: D.srv.pings, stale: D.srv.stale, scans: D.srv.scans, noMail: D.srv.noMail }) : 'no plugin (' + (stats.evt || 0) + ' echo lines: hellos)') +
  '; SetModel on dead pawns ' + (stats.setModelDead || 0) + ', by the script ' + (stats.scriptSetModel || 0) + (PLUGIN ? ' (' + (stats.scriptSetModelSrv || 0) + ' while the plugin had the skins)' : ''));
if (PLUGIN) {
  if (stats.setModelDead) fail('server mode: ' + stats.setModelDead + ' SetModel calls on dead pawns');
  if (stats.scriptSetModelSrv) fail('server mode: the script called SetModel ' + stats.scriptSetModelSrv + ' times while the plugin had the skins');
  const BLIND = (opt.mailmode || '') === 'blind';
  if (D.srv.bad && !BLIND) fail('server mode: ' + D.srv.bad + ' payloads the script could not read');
  if (plugin.stats.bad) fail('server mode: ' + plugin.stats.bad + ' lines the plugin could not read: ' + plugin.badLines.slice(0, 4).join(' | '));
  // the server's shop: with it every human has an answer; the old plugin (or none) never saw a shop line
  eventCheck();
  if (opt.plugin === 'old' && (D.shop.on || D.srv.cred || ['items', 'wear', 'refused', 'shop', 'events', 'ev'].some((o) => plugin.stats.ops[o]))) fail('old plugin: shop lines ' + JSON.stringify(plugin.stats.ops));
  if (opt.shopown === '1' && D.shop.on) {
    let n = 0, wrong = 0, up = 0;      // up: humans in the field for 5 s (none when the run stops in a briefing room)
    for (const c of everyone()) { const q = P(c); if (c.bot || !q || c.pawn.hp <= 0 || time - q.spawnAt < 5 || !q.uniformDone) continue; if (q.deployed) up++; const own = D.fn.shopSkin(q, q.skinKey.split(':')[1]); if (!own) continue; n++; if (c.pawn.model !== own) wrong++; }
    console.log('server shop: ' + n + ' humans in a shop uniform now, ' + wrong + ' in another; w1 ' + (plugin.stats.w1 || 0) + ', refused ' + (D.stats.shopRefused || 0) + ', stale ' + (D.stats.shopStale || 0));
    if ((up && !n) || (wrong && !FUZZ)) fail('shopown: ' + n + ' humans in a shop uniform, ' + wrong + ' in the wrong one');
    if (D.stats.shopRefused) fail('shopown: ' + D.stats.shopRefused + ' refusals');
  }
  if (!plugin.mute && SCEN !== 'server' && !FUZZ && !CH.on && !BLIND && !D.srv.on) fail('server mode: the script is not in server mode at the end');
  // (S1 review R6) payloads the script cannot read: it stays local (never server mode that only times out), says nomail, and stops
  if (BLIND) {
    if (D.srv.on || D.srv.lost) fail('blind mail: the script went to server mode (on ' + D.srv.on + ', lost ' + D.srv.lost + ') with no payload readable');
    if (!plugin.stats.nomail) fail('blind mail: the script never told the plugin nomail');
    const helloCap = 3 * Math.max(1, (S.rounds || 0) + 1 + (cov['script reload'] || 0)) * 2;
    if ((plugin.stats.ops.hello || 0) > helloCap) fail('blind mail: ' + plugin.stats.ops.hello + ' hellos (a loop; at most ' + helloCap + ')');
  }
  // payloads applied twice are what srv.stale guards; with an entity in every input there is never a stale one
  if (['spawn', 'rename', ''].includes(opt.mailmode || '') && D.srv.stale > (SCEN === 'server' ? 1 : 0)) fail('server mode: ' + D.srv.stale + ' stale payloads although every input brought its entity');
}
// (overhaul 6, S4) the ClothCrashGuard rule in every mode: no SetModel on a dead pawn, none by the script inside the 0.2 s spawn grace
if (!JSONONLY) console.log('karst outcrops: ' + (L.outcrops || []).length + ' in the world, flying-helicopter ticks within r + 400 u ' + outcropSeen.passes + ', least clearance over a top ' + (Number.isFinite(outcropSeen.minClear) ? outcropSeen.minClear.toFixed(0) + ' u' : 'none overhead') + ', inside ' + outcropSeen.inside + ' (test pilot drivers ' + (outcropSeen.driver || 0) + ')');
if (!JSONONLY) console.log('skin gate: held ' + (D.stats.skinHeld || 0) + ', set late ' + (D.stats.skinLate || 0) + ', script SetModel in the grace ' + (stats.setModelGrace || 0) + ', knives taken aboard ' + (D.stats.seatKnife || 0));
if (!PLUGIN && stats.setModelDead) fail(stats.setModelDead + ' SetModel calls on dead pawns');
if (stats.setModelGrace) fail(stats.setModelGrace + ' script SetModel calls inside the 0.2 s spawn grace (' + (stats.setModelGraceEx || []).join('; ') + ')');
if (!PLUGIN && (stats.evt || 0) > 3 * Math.max(1, (S.rounds || 0) + 1 + (cov['script reload'] || 0))) fail('no plugin: ' + stats.evt + ' echo lines (only up to 3 hellos per activation / round)');
// (overhaul 6, S1) think time per module (the script's stats.mod): ms per tick and share of the script's own total, biggest first
if (S.mod && S.modTicks > 0 && !JSONONLY) {
  const tot = Object.values(S.mod).reduce((a, b) => a + b, 0) || 1;
  console.log('script modules (ms/tick, share): ' + Object.entries(S.mod).sort((a, b) => b[1] - a[1]).map(([m, v]) => m + ' ' + (v / S.modTicks).toFixed(4) + ' ' + Math.round(v / tot * 100) + '%').join(', '));
}
if (opt.perf) { const lim = opt.perf.split(',').map(Number); if (perf.avg > lim[0]) fail('script time avg ' + perf.avg + ' ms over the ' + lim[0] + ' ms limit'); if (perf.max > lim[1]) fail('script time max ' + perf.max + ' ms over the ' + lim[1] + ' ms limit'); }
if (fails.length) { console.log('FAIL (' + fails.length + ')'); for (const f of fails) console.log('  - ' + f); process.exit(1); }
console.log('PASS');
