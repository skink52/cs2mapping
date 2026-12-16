// LOD chain of compiled stock models, for check_world.py's LOD-aware render budget (check 10).
//   node lod_stock.mjs <out dir> <models/...vmdl> [...]          (VPK folder: env CS2_VPK_DIR, else the default CS2 install)
// Writes <out dir>/<model path with / -> __>.lods.json: {"model", "switch": [0, t1, ...], "tris": [lod0, lod1, ...], "meshes": n}
//   switch: the model's m_lodGroupSwitchDistances (ModelDoc switch_threshold, the same unit as our own vmdls' LODGroups);
//   tris:   triangles drawn at each LOD group = the index counts of every embedded mesh whose m_refLODGroupMasks has that group's bit.
// A model whose DATA block cannot be read (kv3 type this reader does not know) is written as one LOD of all its meshes' mesh 0,
// with "error" set: the budget then counts it at LOD0 everywhere, as before.
// AI-generated (Claude) for skink52, 16 Dec 2026 (overhaul 2 point 11, perf track). Reuses create/s2 like sky_meshes.mjs.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const s2 = path.resolve(here, "..", "..", "..", "create", "s2");
const { readResourceKV } = await import(pathToFileURL(path.join(s2, "resource.mjs")).href);
const { readInput } = await import(pathToFileURL(path.join(s2, "vpk.mjs")).href);

const [outDir, ...models] = process.argv.slice(2);
if (!outDir || !models.length) { console.log("usage: node lod_stock.mjs <out dir> <models/...vmdl> [...]"); process.exit(2); }
const vpk = process.env.CS2_VPK_DIR || "C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive/game/csgo";
fs.mkdirSync(outDir, { recursive: true });

for (const model of models) {
  const rel = model.replace(/\.vmdl(_c)?$/, "") + ".vmdl_c";
  const out = { model: model.replace(/_c$/, ""), switch: [0], tris: [0], meshes: 0 };
  try {
    const L = readResourceKV(readInput(rel, vpk));
    const C = L.find((b) => b.type === "CTRL").kv;
    const D = L.find((b) => b.type === "DATA");
    const perMesh = new Map();                          // mesh index -> triangles
    for (const em of C.embedded_meshes || []) {
      const mi = em.mesh_index ?? em.m_nMeshIndex ?? 0;
      const md = L[em.data_block ?? em.m_nDataBlock].kv;
      let n = 0;
      for (const so of (md && md.m_sceneObjects) || []) for (const dc of so.m_drawCalls || []) n += (dc.m_nIndexCount || 0) / 3;
      perMesh.set(mi, (perMesh.get(mi) || 0) + n);
    }
    out.meshes = perMesh.size;
    if (D && D.kv && Array.isArray(D.kv.m_refLODGroupMasks)) {
      const masks = D.kv.m_refLODGroupMasks.map(Number);
      const sw = (D.kv.m_lodGroupSwitchDistances || []).map(Number);
      const ng = Math.max(1, sw.length);
      out.switch = sw.length ? sw : [0];
      out.tris = [];
      for (let g = 0; g < ng; g++) {
        let n = 0;
        masks.forEach((m, mi) => { if (m & (1 << g)) n += perMesh.get(mi) || 0; });
        out.tris.push(Math.round(n));
      }
    } else {
      out.error = D && D.err ? D.err : "no DATA m_refLODGroupMasks";
      out.tris = [Math.round(perMesh.get(0) || 0)];
    }
    fs.writeFileSync(path.join(outDir, out.model.replace(/\//g, "__") + ".lods.json"), JSON.stringify(out));
    console.log(out.model, "switch", out.switch.join(","), "tris", out.tris.join(","), out.error ? "(" + out.error + ")" : "");
  } catch (err) {
    console.log(model, "ERROR", String((err && err.message) || err).slice(0, 200));
  }
}
