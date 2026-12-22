// build.mjs: src/*.js + yard.json + out/grid.json -> out/mg_tanklab.js (and the same file as out/scripts/mg_tanklab.js). CONTRACT.md section 1.
// usage: node tools/build.mjs [--auto N] [--check]
//   --auto N   the script runs !auto N seconds after the first player or bot is in, whoever is there. Default 0: 20 s after the map load, only with nobody
//              on the server or with the switch mp_teamname_1 labauto (lab_main.js, labSelfStart)
//   --check    write nothing; exit 1 when the file on disk is missing or older than its sources
// AI-generated (Claude) for skink52. A build proves nothing about CS2.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const FILES = ['tank_core', 'apply_a', 'apply_e', 'lab_seats', 'gunship', 'lab_exp', 'lab_main'];
const OUT = ['out/mg_tanklab.js', 'out/scripts/mg_tanklab.js'].map((p) => path.join(ROOT, p));
const NAMES = ['Instance', 'Console', 'GameRules', 'Entities', 'CSPlayerPawn', 'CSMoveType', 'CSInputs', 'CSGearSlot', 'CSGrenadeType', 'CSDamageTypes', 'CSDamageFlags', 'CustomCameraMode', 'CSWeaponBase'];

export function buildText(auto) {
  const read = (p) => fs.readFileSync(path.join(ROOT, p), 'utf8').replace(/^\uFEFF/, '').replace(/\r\n/g, '\n');
  const src = FILES.map((f) => ({ f, text: read('src/' + f + '.js') }));
  for (const s of src) if (/^\s*(import|export)\b/m.test(s.text)) throw new Error(s.f + '.js: no import or export in src/ (the build adds the one import)');
  const grid = path.join(ROOT, 'out/grid.json'), yard = JSON.stringify(JSON.parse(read('yard.json'))), g = fs.existsSync(grid) ? JSON.stringify(JSON.parse(fs.readFileSync(grid, 'utf8'))) : 'null';
  const body = src.map((s) => '// ======== src/' + s.f + '.js\n' + s.text.trimEnd() + '\n').join('\n');
  const used = NAMES.filter((n) => new RegExp('\\b' + n + '\\b').test(body));
  const version = 'lab-' + crypto.createHash('sha1').update(yard + g + body).digest('hex').slice(0, 8);
  return '// mg_tanklab.js: BUILT by tools/build.mjs from src/. Do not edit. AI-generated (Claude) for skink52. Simulated until seen in CS2.\n'
    + 'import { ' + used.join(', ') + ' } from "cs_script/point_script";\n'
    + 'const YARD = ' + yard + ';\nconst GRID = ' + g + ';\nconst BUILD = { version: "' + version + '", autostart: ' + (Number(auto) || 0) + ' };\n\n' + body;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) main(process.argv.slice(2));
export function main(argv) {
  const i = argv.indexOf('--auto'), text = buildText(i >= 0 ? argv[i + 1] : 0);
  if (argv.includes('--check')) {
    const bad = OUT.filter((p) => !fs.existsSync(p) || fs.readFileSync(p, 'utf8') !== text);
    console.log(bad.length ? 'STALE ' + bad.map((p) => path.relative(ROOT, p)).join(', ') : 'build: up to date'); process.exitCode = bad.length ? 1 : 0; return;
  }
  for (const p of OUT) { fs.mkdirSync(path.dirname(p), { recursive: true }); fs.writeFileSync(p, text); }
  console.log('built ' + OUT.map((p) => path.relative(ROOT, p)).join(' + ') + ', ' + Math.round(text.length / 1024) + ' KB' + (/const GRID = null/.test(text) ? ', NO GRID' : ''));
}
