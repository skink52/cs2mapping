// model_phys.mjs: near mesh and collision shapes of compiled models, for tools/solid_audit.py.
//   node model_phys.mjs <list.json> <out folder> [<game folder of the addon>]      list = ["models/...vmdl", ...]; one <name>.json a model, plus index.json
// index: {model: {file, lo, hi, tris, hulls, meshes, spheres, capsules, attrs}}; file: {T: [flat triangles xyz], H: [{a: attribute, v: [[x,y,z]..]}], M: [{a, v, i}], mats}
// attrs = [{group, as, with, exclude}] of the model's PHYS block. Reads create/s2 (prop_mesh, resource, vpk). AI-generated (Claude) for skink52.
import fs from "node:fs"; import crypto from "node:crypto";
import { extractProp } from "../../../create/s2/prop_mesh.mjs"; import { readResourceKV } from "../../../create/s2/resource.mjs"; import { readInput } from "../../../create/s2/vpk.mjs";
const GAME = (process.env.CS2_ROOT || "C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive") + "/game"; const [list, out, add = GAME + "/csgo_addons/mg_coldfront"] = process.argv.slice(2);
const bytes = (q) => q?.data ? Buffer.from(q.data.data ?? q.data) : Buffer.from(q ?? []);
const vec = (q) => { const b = bytes(q), v = []; for (let i = 0; i + 12 <= b.length; i += 12) v.push([b.readFloatLE(i), b.readFloatLE(i + 4), b.readFloatLE(i + 8)]); return v; };
fs.mkdirSync(out, { recursive: true }); const I = {}; let n = 0;
for (const m of JSON.parse(fs.readFileSync(list, "utf8"))) {
  try {
    const own = `${add}/${m}_c`, buf = readInput(fs.existsSync(own) ? own : m + "_c", GAME + "/csgo"), e = {}; let g = { meshes: [], lo: [0, 0, 0], hi: [0, 0, 0] };
    try { g = await extractProp(buf); } catch (x) { e.meshError = String(x.message).slice(0, 120); }
    const T = [], mats = []; let per = [];
    for (const q of g.meshes) { const mt = String(q.material); mats.push(mt); per.push([mt, q.I.length / 3]); for (const i of q.I) T.push(+q.P[3 * i].toFixed(2), +q.P[3 * i + 1].toFixed(2), +q.P[3 * i + 2].toFixed(2)); }
    const p = readResourceKV(buf).find((b) => b.type === "PHYS")?.kv, H = [], M = [], S = [], K = [];
    for (const part of p?.m_parts || []) {
      const s = part.m_rnShape;
      for (const h of s.m_hulls || []) { let v = vec(h.m_Hull.m_VertexPositions); if (!v.length) v = Array.isArray(h.m_Hull.m_Vertices) ? h.m_Hull.m_Vertices : vec(h.m_Hull.m_Vertices); H.push({ a: h.m_nCollisionAttributeIndex, v }); }
      for (const h of s.m_meshes || []) { const q = h.m_Mesh; M.push({ a: h.m_nCollisionAttributeIndex, v: Array.isArray(q.m_Vertices) ? q.m_Vertices : vec(q.m_Vertices), i: (() => { const b = bytes(q.m_Triangles), r = []; for (let i = 0; i + 4 <= b.length; i += 4) r.push(b.readInt32LE(i)); return r; })() }); }
      for (const h of s.m_spheres || []) S.push({ a: h.m_nCollisionAttributeIndex, c: h.m_Sphere?.m_vCenter, r: h.m_Sphere?.m_flRadius });
      for (const h of s.m_capsules || []) K.push({ a: h.m_nCollisionAttributeIndex, c: h.m_Capsule?.m_vCenter, r: h.m_Capsule?.m_flRadius });
    }
    const f = m.split("/").pop().replace(".vmdl", "") + "_" + crypto.createHash("sha1").update(m).digest("hex").slice(0, 6) + ".json";
    fs.writeFileSync(`${out}/${f}`, JSON.stringify({ T, H, M, S, K, mats: per }));
    I[m] = { file: f, own: fs.existsSync(own), lo: g.lo, hi: g.hi, tris: T.length / 9, hulls: H.length, meshes: M.length, spheres: S.length, capsules: K.length, mats: [...new Set(mats)], ...e,
      attrs: (p?.m_collisionAttributes || []).map((a) => ({ group: a.m_CollisionGroupString, as: a.m_InteractAsStrings, with: a.m_InteractWithStrings, exclude: a.m_InteractExcludeStrings })) };
  } catch (x) { I[m] = { error: String(x.message).slice(0, 200) }; }
  if (++n % 50 === 0) console.log(n);
}
fs.writeFileSync(out + "/index.json", JSON.stringify(I)); console.log("models", n, "failed", Object.values(I).filter((q) => q.error).length);
