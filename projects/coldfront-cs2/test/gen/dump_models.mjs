// AI-generated (Claude) for skink52: positions and triangles of stock models as JSON for the offline viewer. node dump_models.mjs in.json out.json
import fs from "node:fs"; import { extractProp } from "../../../../create/s2/prop_mesh.mjs"; import { readInput } from "../../../../create/s2/vpk.mjs";
const V = (process.env.CS2_ROOT || "C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive") + "/game/csgo"; const out = {};
for (const m of JSON.parse(fs.readFileSync(process.argv[2]))) { try { const q = await extractProp(readInput(m + "_c", V)); out[m] = { lo: q.lo, hi: q.hi, meshes: q.meshes.map(k => ({ mat: k.material ?? k.mat, P: Array.from(k.P ?? k.positions, v => Math.round(v * 100) / 100), I: Array.from(k.I ?? k.indices) })) }; } catch (e) { out[m] = { error: String(e) }; } }
fs.writeFileSync(process.argv[3], JSON.stringify(out));
