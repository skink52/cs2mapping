// Joins src/NN_*.js in name order into one cs_script file, with the layout, its grids and the HUD data baked in.
//   node tools/build_script.mjs [--layout <layout.json>] [--grids <grids.json>] [--out <file.js>] [--no-stubs] [--quiet]
// A part of docs/SCRIPT_PLAN.md that is not written yet is replaced by the stub below (no-op versions of its calls); the list is printed.
// AI-generated (Claude) for skink52.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
export const IMPORTS = ["Instance", "Entities", "Console", "GameRules", "CSInputs", "CSMoveType", "CSDamageTypes", "CSDamageFlags", "CSGearSlot", "CSRoundEndReason", "CustomCameraMode"];
// file -> what stands in for it. Deleting an entry is never needed: a real file always wins
export const STUBS = {
  "05_cfg_tank.js": "CONFIG.TANK = { DMG: {} };",
  "06_cfg_gunship.js": "CONFIG.GUNSHIP = {};",
  "09_cfg_sound.js": "CONFIG.SOUND = { EVENTS: {} };",
  "11_grid.js": "const grOk = false;\nfunction grClear(x, y) { return 191; }\nfunction grHeight(x, y) { return NaN; }\nfunction grSurf(x, y) { return 0; }\nfunction grTankFree(x, y) { return true; }",
  "31_tank_core.js": "const TC = null;",
  "32_tank_apply.js": "const taApply = null;",
  "33_tank.js": "/** @type {any[]} */\nconst tkAll = [];\nfunction tkNear(pos, r, enemyOf) { return null; }\nfunction tkRepair(v, amount) { return false; }\nfunction tkDisable(v, secs, why) {}\nfunction tkReloadFrac(v) { return 1; }\nfunction tkLimp(v) { return false; }\nfunction tkSeatFor(v, p, any) { return \"\"; }\nfunction tkHurtBy(v, weapon, face, by) { return 0; }",
  "40_gunship.js": "const GS_GUNS = [\"g25\", \"g40\", \"g105\"];\n/** @type {any} */\nlet gsNow = null;\nfunction gsPose(t) { return { pos: v3(0, 0, 0), vel: v3(0, 0, 0), ang: { pitch: 0, yaw: 0, roll: 0 }, B: angleBasis({ pitch: 0, yaw: 0, roll: 0 }) }; }\nfunction gsSortie(p) { return \"NOT YET\"; }\nfunction gsWhy(p) { return \"NOT YET\"; }\nfunction gsNever(team) { return true; }\nfunction gsCancel(p) { return false; }\n/** @returns {{ t: number, key: string } | null} */\nfunction gsHit(p0, p1, t0, t1) { return null; }\nfunction gsDamage(amount, by, src) {}\nfunction gsFlares() { return null; }\nfunction gsPhase() { return { state: \"none\", left: 0, team: 0 }; }",
  "42_blast.js": "function blast(o) { return []; }",
  "45_launcher.js": "/** @type {any[]} */\nconst laRacks = [], laMains = [];\nfunction laGive(p, pawn, kind, cls, rounds) { return false; }\nfunction laDrop(p, pawn, why) { p.held = null; }\nfunction laHeld(p) { return \"\"; }\nfunction laFireFor(p, pawn, dir) {}",
  "46_missile.js": "function msLock(p) { return { state: \"off\", frac: 0, pip: v3(0, 0, 0) }; }\nfunction msSteer(pj, dt) {}",
  "47_engineer.js": "/** @type {any[]} */\nconst mines = [];\nfunction enMine(p, pawn) { return false; }\nfunction enRepairPoint(v) { return v.pose.pos; }\nfunction toEnd(p, pawn) {}\nfunction toDropped(p, weapon, c) { return false; }",
  "72_sight.js": "function drawSight(p, s) {}\nfunction edgeArc(p, yawDeg, tone, secs) {}",
  "75_sound.js": "function sndAt(name, pos) {}\nfunction sndTo(p, name) {}\nfunction sndWarn(name, o) {}\nfunction sndLoop(id, name, on) {}",
};
// replace: { file: text } puts other text in place of a file or stub (the tests' fake tank and gunship)
/** @param {{ layout?: any, hud?: any, stubs?: boolean, src?: string, replace?: any }} o */
export function buildScript(o = {}) {
  const src = o.src || path.join(ROOT, "src"), have = fs.readdirSync(src).filter((f) => /^\d\d_[a-z0-9_]+\.js$/.test(f));
  const names = [...new Set([...have, ...(o.stubs === false ? [] : Object.keys(STUBS))])].sort(), stubbed = [];
  let out = "// mg_coldfront: built by tools/build_script.mjs from src/. Do not edit. AI-generated (Claude) for skink52.\n" +
    "import { " + IMPORTS.join(", ") + ' } from "cs_script/point_script";\n' + "const LAYOUT = /** @type {any} */ (" + JSON.stringify(o.layout) + ");\nconst HUDDATA = /** @type {any} */ (" + JSON.stringify(o.hud || {}) + ");\n";
  for (const f of names) {
    if (o.replace && o.replace[f] !== undefined) { out += "\n// ---- test version of " + f + "\n" + o.replace[f] + "\n"; continue; }
    if (have.includes(f)) {
      const t = fs.readFileSync(path.join(src, f), "utf8").replace(/\r\n/g, "\n");
      if (/^\s*(import|export)\s/m.test(t)) throw new Error(f + ": a source file may not import or export");
      out += "\n" + t.trimEnd() + "\n";
    } else { stubbed.push(f); out += "\n// ---- stub for " + f + " (not written yet)\n" + STUBS[f] + "\n"; }
  }
  // one shared scope: a name declared twice would stop the whole script
  const seen = new Map();
  for (const m of out.matchAll(/^(?:async )?(?:function\*?|const|let|class) ([A-Za-z_$][\w$]*)/gm)) { if (seen.has(m[1])) throw new Error("declared twice at top level: " + m[1]); seen.set(m[1], 1); }
  return { text: out, files: names, stubbed };
}
export function readLayout(file, grids) {
  const L = JSON.parse(fs.readFileSync(file, "utf8"));
  if (!L.grid && grids && fs.existsSync(grids)) L.grid = JSON.parse(fs.readFileSync(grids, "utf8"));
  return L;
}
if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const arg = (k, d) => { const i = process.argv.indexOf("--" + k); return i > 0 ? process.argv[i + 1] : d; };
  const lay = path.resolve(arg("layout", path.join(ROOT, "out", "layout.json")));
  if (!fs.existsSync(lay)) { console.error("no layout at " + lay + " (node test/layout_synth.mjs writes a synthetic one to out/synth/)"); process.exit(2); }
  const hf = path.join(ROOT, "out", "hud.json");
  const b = buildScript({ layout: readLayout(lay, path.resolve(arg("grids", path.join(path.dirname(lay), "grids.json")))), hud: fs.existsSync(hf) ? JSON.parse(fs.readFileSync(hf, "utf8")) : {}, stubs: !process.argv.includes("--no-stubs") });
  const to = path.resolve(arg("out", path.join(ROOT, "out", "addon", "maps", "scripts", "mg_coldfront.js")));
  fs.mkdirSync(path.dirname(to), { recursive: true }); fs.writeFileSync(to, b.text);
  for (const [k, m] of Object.entries((JSON.parse(fs.readFileSync(lay, "utf8")).models) || {})) if (/^tank_/.test(k) && !(Array.isArray(m.paints) && m.paints.length)) console.error("warning: the layout names no paints for " + k + ": no shop paint and no damaged look (run tools/export_layout.py again)");
  if (!process.argv.includes("--quiet")) console.log("built " + to + " (" + Math.round(b.text.length / 1024) + " KB, " + b.files.length + " parts)\nstubs: " + (b.stubbed.join(" ") || "none"));
}
