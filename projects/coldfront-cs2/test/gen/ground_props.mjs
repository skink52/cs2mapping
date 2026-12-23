// ground_props.mjs: triangles of stock props for ground_view.py: node ground_props.mjs list.json out.json. list = [path of a .vmdl_c in the pak], out = {path: [{material, P, I}]}.
// Reads with create/s2/prop_mesh.mjs. AI-generated (Claude) for skink52.
import fs from "node:fs";
import { extractProp } from "../../../../create/s2/prop_mesh.mjs";
import { readInput } from "../../../../create/s2/vpk.mjs";
const [inFile, outFile, vpk] = process.argv.slice(2); const out = {};
for (const p of JSON.parse(fs.readFileSync(inFile, "utf8"))) {
  try { out[p] = (await extractProp(readInput(p, vpk))).meshes.map((m) => ({ material: m.material, P: [...m.P].map((v) => +v.toFixed(2)), I: [...m.I], T: [...(m.T ?? m.UV ?? m.uv ?? [])].map((v) => +v.toFixed(4)) })); } catch (e) { out[p] = []; console.log(p, String(e.message).slice(0, 80)); }
}
fs.writeFileSync(outFile, JSON.stringify(out));
