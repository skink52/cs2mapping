// The real map's whole script on the test map mg_tanklab: src/ of the project, the yard as LAYOUT, debug/97_yard.js and debug/98_trial.js behind it.
//   node lab/tools/build_real.mjs [--root <project folder>] [--out <file.js>] [--quiet]
// root = whose src/ is built. Default: this project. No file of src/ is changed: two lines are put
// into the text that is built, and the build stops when their places are not found exactly once. AI-generated (Claude) for skink52. Simulated only.
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { fileURLToPath, pathToFileURL } from "node:url";
import { loadYard, topAt, planDistance } from "../test/mock_world.mjs";
export const LAB = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const arg = (k, d) => { const i = process.argv.indexOf("--" + k); return i > 0 ? process.argv[i + 1] : d; };
export const ROOT = path.resolve(arg("root", path.join(LAB, "..")));
const { buildScript } = await import(pathToFileURL(path.join(ROOT, "tools", "build_script.mjs")).href), { bake, layout } = await import(pathToFileURL(path.join(ROOT, "test", "layout_synth.mjs")).href);
const once = (text, a, b, where) => { const n = text.split(a).length - 1; if (n !== 1) throw new Error(where + ": its place was found " + n + " times: " + a); return text.replace(a, () => b); };
const read = (f) => fs.readFileSync(f, "utf8").replace(/\r\n/g, "\n");

export const CHAT = ["  if (!onSide(p)) return;\n  const cls = CONFIG.CLASS_WORDS", "  if (trChat(p, c, w.slice(1))) return;\n  if (!onSide(p)) return;\n  const cls = CONFIG.CLASS_WORDS"];
const FIND = ["let e; try { const list = Entities.FindByName(name); e = list && list.length ? live(list[0]) : undefined; } catch (err) { e = undefined; }",
  "let e; try { let list = Entities.FindByName(name); if (!(list && list.length) && ydName(name)) list = Entities.FindByName(ydName(name)); e = list && list.length ? live(list[0]) : undefined; } catch (err) { e = undefined; }"];
/** the build's name: from the text itself, so the same sources give the same name. try_tank.py looks for it in the compiled script */
export const named = (text) => once(text, "@@BUILD@@", crypto.createHash("sha1").update(text).digest("hex").slice(0, 8), "TR_BUILD");
export const sheet = (f) => "const TR_BUILD = \"@@BUILD@@\";\n" + "const TR_SHEET = " + JSON.stringify(read(f).trim().split("\n").filter((l) => l.trim())) + ";\n";
/** what buildScript puts in place of two files of src/ */
export function replaced() {
  const src = path.join(ROOT, "src");
  return { "10_util.js": once(read(path.join(src, "10_util.js")), FIND[0], FIND[1], "10_util.js ent()"),
    "90_main.js": once(read(path.join(src, "90_main.js")), CHAT[0], CHAT[1], "90_main.js chat") + "\n" + sheet(path.join(LAB, "trial_sheet.txt")) + read(path.join(LAB, "debug", "97_yard.js")) + "\n" + read(path.join(LAB, "debug", "98_trial.js")) };
}

// ------------------------------------------------------------------ the yard as the real map's ground
const yard = loadYard(), STEP = 34, HIGH = 140, GAP = 110, DIP = 18;      // an edge higher than STEP stops a tank; above HIGH nobody drives; a hole up to GAP wide is crossed, the hull dips DIP (skink52, 23 Dec)
const hard = yard.solids.filter((s) => s.tag !== "overhead"), CELL = 256, bins = new Map();
for (const s of hard) { const R = s.yaw ? Math.hypot(s.maxs[0] - s.mins[0], s.maxs[1] - s.mins[1]) / 2 : 0, cx = (s.mins[0] + s.maxs[0]) / 2, cy = (s.mins[1] + s.maxs[1]) / 2, b = s.yaw ? [cx - R, cy - R, cx + R, cy + R] : [s.mins[0], s.mins[1], s.maxs[0], s.maxs[1]];
  for (let i = Math.floor(b[0] / CELL); i <= Math.floor(b[2] / CELL); i++) for (let j = Math.floor(b[1] / CELL); j <= Math.floor(b[3] / CELL); j++) { const k = i * 4096 + j; if (!bins.has(k)) bins.set(k, []); bins.get(k).push(s); } }
/** height of what lies at (x, y); clip = also what only stops players */
export function top(x, y, clip) { let h = -192; for (const s of bins.get(Math.floor(x / CELL) * 4096 + Math.floor(y / CELL)) || []) if ((clip || s.tag !== "playerclip") && planDistance(s, x, y) <= 0) h = Math.max(h, topAt(s, x, y)); return h; }
function grid() {
  const key = crypto.createHash("sha1").update(JSON.stringify(yard.solids) + [STEP, HIGH, GAP, DIP] + "v3").digest("hex").slice(0, 12), f = path.join(LAB, "out", "trial", "grid_" + key + ".json"); if (fs.existsSync(f)) return JSON.parse(fs.readFileSync(f, "utf8"));
  // blocked: a cell beside an edge higher than STEP (both sides of it), a wall, a pit
  const F = 4, n = 8192 / F, H = new Float32Array(n * n), B = new Uint8Array(n * n), at = (i) => -4096 + (i + 0.5) * F; for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) H[j * n + i] = top(at(i), at(j), true);
  // a narrow hole: the tracks span it
  const over = new Map(), span = (at0, by) => { for (let i = 1; i < n; i++) { if (H[at0 + i * by] >= -20 || H[at0 + (i - 1) * by] < -20) continue; let e = i; while (e < n && H[at0 + e * by] < -20) e++; const a = H[at0 + (i - 1) * by], b = H[at0 + e * by]; if (e < n && (e - i) * F <= GAP && Math.abs(a - b) <= STEP && a < HIGH) for (let q = i; q < e; q++) over.set(at0 + q * by, Math.min(a, b) - DIP); i = e; } };
  for (let j = 0; j < n; j++) { span(j * n, 1); span(j, n); } for (const [k, h] of over) H[k] = h;
  for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) { const k = j * n + i, h = H[k]; if (h > HIGH || h < -20) B[k] = 1; if (i + 1 < n && Math.abs(H[k + 1] - h) > STEP) B[h > H[k + 1] ? k : k + 1] = 1; if (j + 1 < n && Math.abs(H[k + n] - h) > STEP) B[h > H[k + n] ? k : k + n] = 1; }
  const surf = (x, y) => (y < -1760 ? 0 : y > -1420 && y < -630 && x < 2272 ? 2 : 1), flat = (x, y) => { const o = over.get(Math.floor((y + 4096) / F) * n + Math.floor((x + 4096) / F)); if (o !== undefined) return o; const h = top(Math.max(-4063, Math.min(4063, x)), Math.max(-4063, Math.min(4063, y)), false); return h > HIGH || h < -20 ? 0 : h; };      // field, road, street
  const G = bake({ bounds: [-4096, -4096, 4096, 4096], margin: 64, blocked: (x, y) => B[Math.floor((y + 4096) / F) * n + Math.floor((x + 4096) / F)] === 1, height: flat, surf });
  fs.mkdirSync(path.dirname(f), { recursive: true }); fs.writeFileSync(f, JSON.stringify(G)); return G;
}
export const HOME = [-1536, -32, 0, 0];
export function yardLayout() {
  const L = layout(), men = [[-1700, 160], [-1600, 160], [-1500, 160], [-1400, 160], [-1700, 240], [-1600, 240], [-1500, 240], [-1400, 240]].map(([x, y]) => [x, y, 0, -90]), away = [3808, 2800, 0];
  const base = () => ({ at: away, spawns: men, poly: [[3560, 2540], [4060, 2540], [4060, 3060], [3560, 3060]], sanct: { pos: away, r: 60 }, lobby: men });
  const M = JSON.parse(fs.readFileSync(path.join(LAB, "..", "models", "tanks", "parts.json"), "utf8")).cf_tank_w.points;
  return Object.assign(L, { map: { bounds: [-4096, -4096, 4096, 4096], poly: [[-4096, -4096], [4096, -4096], [4096, 4096], [-4096, 4096]], lobby_z: -9999, park_z: -185, sky_z: 5600 }, flags: [], mirror: {}, links: [], bases: { w: base(), e: base() },
    tanks: [{ id: "w1", side: "w", at: HOME.slice(0, 3), yaw: HOME[3] }], bays: [], lamps: [], racks: [], aa: [], aid: {}, crash: [[0, 0, 0]], roofs: [], roads: { nodes: [], edges: [], loops: [] },
    models: Object.assign({}, L.models, { tank_w: Object.assign({}, L.models.tank_w, { seats: { mg: M.mg_seat }, mg: M.mg, muzzle: M.muzzle, exhaust: M.exhaust[0] }) }), pools: L.pools, skins: {}, precache: [], grid: grid() });
}
export const built = () => buildScript({ layout: yardLayout(), hud: {}, replace: replaced() });
if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const to = path.resolve(arg("out", path.join(LAB, "out", "trial", "addon", "maps", "scripts", "mg_tanklab.js"))), b = built();
  if (b.stubbed.length) throw new Error("parts missing in " + ROOT + ": " + b.stubbed.join(" "));
  fs.mkdirSync(path.dirname(to), { recursive: true }); const text = named(b.text); fs.writeFileSync(to, text); if (!process.argv.includes("--quiet")) console.log("built " + to + " (" + Math.round(text.length / 1024) + " KB, build " + /TR_BUILD = "(\w+)"/.exec(text)[1] + ") from " + ROOT);
}
