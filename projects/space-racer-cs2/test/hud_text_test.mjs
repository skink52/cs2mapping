// hud_text_test.mjs: does every text the game can put on the HUD fit its row? A row has few cells (tools/hud.py): a text needs a picture of its own (LINES), or pieces and letters that fit the cells.
// Takes the text code and its tables out of a built script and lays the longest names and numbers in. Simulated. AI-generated (Claude) for skink52.
//   node test/hud_text_test.mjs [out/addon/maps/scripts/<name>.js]      exit 0 = everything fits
import fs from 'node:fs'; import path from 'node:path';
const file = process.argv[2] || 'out/addon/maps/scripts/' + (process.env.SPR_NAME || 'space_racer') + '.js', src = fs.readFileSync(file, 'utf8');
const part = (a, z) => { const i = src.indexOf(a), j = src.indexOf(z, i); if (i < 0 || j < 0) throw new Error('not in the script: ' + (i < 0 ? a : z)); return src.slice(i, j); };
const table = (name) => JSON.parse(part('\nconst ' + name + ' = ', ';\n').slice(name.length + 10));
const HUD_TEXT = table('HUD_TEXT'), TRACKS = table('TRACKS'), MODELS = table('CAR_MODELS');
const [ROWS, HUD_LINES, textCells] = new Function('HUD_TEXT', 'gkey', part('const GLYPH_OK', 'function hudText(') + '; return [ROWS, HUD_LINES, textCells];')(HUD_TEXT, () => '');
const defs = new Function(part('// ---- 00_defs.js', '// ---- 10_track.js') .replace(/^/, `const GAME_THEME = '${/const GAME_THEME = '(\w+)'/.exec(src)[1]}';\n`) + '; return { CARS, CAR_KEYS, RULES, ordinal };')();
const { CARS, CAR_KEYS, RULES, ordinal } = defs, theme = /const GAME_THEME = '(\w+)'/.exec(src)[1];
// the names as the script cuts them: letters no piece helps with, and ß, which is two letters in capitals
const cap = /\nfunction capName\(/.test(src) ? new Function(part('function capName(', '\n') + '; return capName;')() : (s, n) => s.slice(0, n).toUpperCase();
let NAME = 'WJQXKZVBWJQXKZVBWJQXKZVBWJQXKZV'; const N = (n) => cap(NAME, n), titles = TRACKS.map((t) => t.title.toUpperCase()), out = [];      // a name no piece helps with
const say = (row, col, ...t) => { for (const x of t) out.push([row, x, col]); };
let bad = 0, most = {};
for (const m of src.matchAll(/^.*\bname\.slice\(0, \d+\)\.toUpperCase\(\).*$/gm)) { bad++; console.log('FAIL a name cut before it is made large: ' + m[0].trim().slice(0, 140)); }
if (cap('a\u{1f600}', 2).length === 2) { bad++; console.log('FAIL a name cut through the middle of a letter'); }
for (const name of ['WJQXKZVBWJQXKZVBWJQXKZVBWJQXKZV', '\u00df'.repeat(31)]) {
NAME = name;
// ---- the bottom line (38 letters: longer ones are cut there, as they always were)
const M = (...t) => say('spr_msg', 'cC', ...t);
for (const k of CAR_KEYS) { const c = CARS[k]; M(`YOUR CAR: ${c.name} - E ${c.abilityName}`, `YOUR CAR: ${c.name} - ${c.perk}`, `NEXT RACE: ${c.name} - ${c.perk}`, `TOO LATE TO SWAP - ${c.name} NEXT RACE`); }
for (const side in MODELS.shades || {}) { const l = MODELS.shades[side]; l.forEach((s, i) => M(`SHADE: ${s.name} (${i + 1}/${l.length})  !SHADE 1-${l.length}`)); M(`!SHADE 1-${l.length}: ${l.map((s) => s.name).join(' ').slice(0, 26)}`); }
M('ATTACKS UNLOCK IN 30', 'FRIED BY AN EMP', 'CAR COLOURS ARE IN THE SERVER SHOP', 'TURBO START!', 'TOO EARLY - ENGINE STALLED', 'ATTACKS ON: SPINS ARE LIVE', `YOU WRECKED ${N(20)}`, 'BEST LAP 12:29.84', 'LAP 12:29.84', '+40 CHARGE FROM THE PULSE', 'BIG AIR! +30 CHARGE');
M('WRECKED - 63RD OF 64 - BEST LAP 0:29.8', 'DNF - 63RD OF 64 - BEST LAP 0:29.8', 'YOU: 63RD OF 64 - BEST LAP 10:29.8', 'CAMERA TILT OFF   (!TILT)', 'SCANLINES OFF   (!CRT)', 'MUSIC: ON FOR THE WHOLE SERVER', 'MUSIC IS OFF ON THIS SERVER', 'ONLY THE TOP 3 OF A RACE VOTE',
  'TRACK VOTES ARE OFF ON THIS SERVER', 'W / S OR !VOTE 1-4 (THE BOX ON THE LEFT)'.slice(0, 38), 'NOT ON THE BALLOT - !VOTE 1-4', '1 HORNET  2 METEOR  3 COMET  4 BASTION', 'CAMERA: HIGH  (!CAM HIGH/FAR/NEAR)', ...titles.map((t) => 'YOUR VOTE: ' + t));
if (theme === 'space') M(`HIT BY ${N(16)}'S SEEKER BOLT`, 'BOLT BLOCKED BY AEGIS', `BOLT HIT ${N(20)}`, 'SHOCKWAVE HIT 12 CARS', 'AEGIS - 12 TEAMMATES +30 SHIELD', 'AEGIS UP', `+30 SHIELD FROM ${N(16)}`);
if (theme === 'neon') M(`FRIED BY ${N(16)}'S EMP`, 'EMP FRIED 12 CARS', 'EMP - NOBODY IN RANGE', 'LIGHT TRAIL - THEY BOUNCE OFF IT', 'OVERCLOCK - FREE BOOST 2.5 S', 'FIREWALL UP - YOUR SIDE PASSES', 'CUT ACROSS A BOOST TRAIL', `HIT ${N(14)}'S LIGHT TRAIL`, `HIT ${N(14)}'S FIREWALL`, `${N(16)} HIT YOUR FIREWALL`, `${N(16)} HIT YOUR TRAIL`);
if (theme === 'depth') M(`IN ${N(14)}'S INK`, `${N(16)} IS IN YOUR INK`, `HIT BY ${N(14)}'S DEPTH CHARGE`, 'DEPTH CHARGE HIT 12 CARS', 'DEPTH CHARGE WENT OFF', 'DEPTH CHARGE DROPPED', 'HYDROJET - OVER EVERY HAZARD', 'UNDERTOW - YOUR SIDE RIDES YOUR WAKE', "INK CLOUD - THEY CAN'T SEE OR STEER",
  ...['SERPENT', 'MANTA', 'WHALE', 'CREATURE'].flatMap((c) => [`!! ${c} AHEAD !!`, `AEGIS HELD OFF THE ${c}`, `HIT BY THE ${c}!`]), 'IN AN UNDERTOW: PULLED ALONG', 'IN AN UNDERTOW: DRAGGED BACK');
M((theme === 'depth' ? 'GLIDE' : 'FLIGHT') + ': W DOWN  S UP  HIT THE RINGS');
// ---- under the centre
say('spr_sub', 'cW', 'YOU START 63RD OF 64  -  LIGHTS IN 27', 'YOU START 63RD OF 64  -  NO ATTACKS FOR 10 SECONDS', `WATCHING ${N(12)}  M1/M2 NEXT  E ARENA  R CAR`, 'AFK - TYPE !BACK TO RACE NEXT ROUND', '-100 SHIELD', 'MOVE OR YOU WILL BE MARKED AFK', 'VOTE THE NEXT TRACK: W / S  (YOUR VOTE COUNTS X3)');
// ---- the lobby
say('spr_lob1', 'cW', 'RACE ON - YOU ARE IN THE NEXT ONE  (12:59 AT MOST)', 'RACE OVER - NEXT ONE SOON', 'WAITING FOR PLAYERS 10/12', 'THE RACE STARTS AFTER FREEZE TIME', 'THE RACE STARTS IN 120', 'STARTING...');
for (const k of CAR_KEYS) for (const t of ['  (A / D, E TO CONFIRM)', '  (R TO CHANGE)']) say('spr_lob2', 'cY', `YOUR CAR: ${CARS[k].name} - ${CARS[k].perk}${t}`);
for (const t of TRACKS) { const T = t.title.toUpperCase(), r = `  RECORD 0:29.84 ${N(10)}`; say('spr_lob3', 'cC', `${T}: RESULTS`, `${T}: LEADER ${N(16)}`, `VOTES SO FAR: ${T}${r}`, `NEXT: ${T}${r}`, `VOTED: ${T} - ${t.laps} LAPS${r}`, `NEXT: ${T} - ${t.laps} LAPS${r}`); }
say('spr_lob3', 'cC', 'AFK - TYPE !BACK OR PRESS A KEY TO RACE', 'JOIN T OR CT TO RACE');
}
// ---- the race
for (const t of titles) { say('spr_ctr', 'cY', t); for (let i = 0; i < 4; i++) { say('spr_vn' + i, 'cW', t); say('spr_vn' + i, 'cY', t); } }
say('spr_ctr', 'cR', '3', '2', '1', 'AFK', 'WRECKED', 'OUT OF BOUNDS', 'FELL OFF', 'WRONG WAY', 'MISSED CHECKPOINT'); say('spr_ctr', 'cG', 'GO!'); say('spr_ctr', 'cY', 'LAP RECORD!', 'FINAL LAP');
for (let p = 1; p <= 64; p++) { const o = ordinal(p), c = p === 1 ? 'cY' : p <= 3 ? 'cG' : 'cW'; say('spr_ctr', p <= 3 ? 'cY' : 'cG', 'FINISHED ' + o); say('spr_pos', c, String(p)); say('spr_suf', c, o.slice(String(p).length)); say('spr_posof', 'cP', '/' + p); }
say('spr_pos', 'cW', '-'); say('spr_tt', 'cY', 'T 48'); say('spr_tct', 'cC', '48 CT'); say('spr_lap', 'cR', 'FINAL LAP'); for (let a = 1; a < 20; a++) say('spr_lap', 'cY', `LAP ${a}/${Math.max(a, 3)}`, `LAP ${a}/20`);
say('spr_clock', 'cY', 'GRID', 'RESULTS'); say('spr_clock', 'cW', '1:42', '59:59'); say('spr_laptime', 'cW', '-', '0:31.2', '10:31.2'); say('spr_best', 'cY', '-', '0:29.8', '10:29.8'); say('spr_spd', 'cW', '1286'); say('spr_spd', 'cY', '1286', '   0');
for (const k of CAR_KEYS) for (const c of ['cY', 'cR', 'cW']) say('spr_abtxt', c, 'E ' + CARS[k].abilityName); for (let n = 1; n <= Math.max(10, Math.ceil(RULES.attackLock || 0)); n++) say('spr_abtxt', 'cW', 'ATTACKS IN ' + n); say('spr_abtxt', 'cR', 'EMP - FRIED');
for (let n = 1; n <= 9; n++) { for (let i = 0; i < 4; i++) say('spr_vc' + i, 'cC', String(n)); say('spr_vf', 'cY', 'W/S TO VOTE  X' + n); say('spr_vf', 'cP', `YOUR VOTE X${n}  W/S`); } say('spr_vf', 'cP', 'TOP 3 ARE VOTING');
for (const [row, text, col] of out) {
  const R = ROWS[row], no = (w) => { if (++bad <= 20) console.log(`FAIL ${row} ${col}: "${text}": ${w}`); }; if (!R) { no('no such row'); continue; }
  const t = text.toUpperCase(); if (t.length > R.n) { no(`${t.length} letters, the row takes ${R.n}`); continue; } if (HUD_LINES.has(row + '\t' + t + '\t' + col)) continue;
  const c = textCells(t, col === R.own ? R.pieces : null).length; most[row] = Math.max(most[row] || 0, c); if (c > R.ids.length) no(`${c} cells, the row has ${R.ids.length}`);
}
console.log(`${theme}: ${out.length} texts, ${bad ? bad + ' do not fit' : 'all fit'}; cells used at most: ` + Object.entries(most).map(([r, c]) => `${r} ${c} of ${ROWS[r].ids.length}`).join(', ')); process.exit(bad ? 1 : 0);
