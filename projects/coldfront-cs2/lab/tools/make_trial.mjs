// Makes the tank trial of the real map's built script: the chat line, the sheet and debug/98_trial.js go into it. Nothing else changes.
//   node lab/tools/make_trial.mjs --in <stage>/addon/maps/scripts/mg_coldfront.js [--out <file.js>]        default: over the file it read
// Give it a STAGED script, never one in a CS2 folder. The next normal make_addon.py run writes the normal script again. AI-generated (Claude) for skink52.
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { fileURLToPath } from "node:url";
const LAB = path.resolve(path.dirname(fileURLToPath(import.meta.url)), ".."), read = (f) => fs.readFileSync(f, "utf8").replace(/\r\n/g, "\n");
const A = "  if (!onSide(p)) return;\n  const cls = CONFIG.CLASS_WORDS", B = "  if (trChat(p, c, w.slice(1))) return;\n" + A;
/** @param {string} text a built script (or 90_main.js of it) */
export function trial(text) {
  if (text.includes("TR_SHEET")) throw new Error("this script is a trial already"); const n = text.split(A).length - 1; if (n !== 1) throw new Error("the place for the chat words was found " + n + " times");
  const lines = read(path.join(LAB, "trial_sheet_town.txt")).trim().split("\n").filter((l) => l.trim());
  const id = crypto.createHash("sha1").update(text + lines.join("\n") + read(path.join(LAB, "debug", "98_trial.js"))).digest("hex").slice(0, 8);
  return text.replace(A, () => B) + "\n/** @type {{ [k: string]: number[] }} */ const TR_PLACES = {};\nconst TR_BUILD = \"" + id + "\";\nconst TR_SHEET = " + JSON.stringify(lines) + ";\n" + read(path.join(LAB, "debug", "98_trial.js"));
}
if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const arg = (k) => { const i = process.argv.indexOf("--" + k); return i > 0 ? process.argv[i + 1] : ""; }, from = arg("in"), to = arg("out") || from;
  if (!from) { console.log("say --in <staged mg_coldfront.js>"); process.exit(2); } if (/csgo_addons/i.test(path.resolve(from) + path.resolve(to))) { console.log("stopped: that is a CS2 folder; give the staged script"); process.exit(2); }
  const t = trial(read(from)); fs.mkdirSync(path.dirname(path.resolve(to)), { recursive: true }); fs.writeFileSync(to, t); console.log("trial script: " + to + " (" + Math.round(t.length / 1024) + " KB)");
}
