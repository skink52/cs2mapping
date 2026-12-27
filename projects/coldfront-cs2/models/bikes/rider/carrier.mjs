// carrier.mjs [slug]: writes one invisible carrier with the six riding clips into the staged addon.
//   no slug: models/coldfront/rider/cfr_rig.vmdl, CS2's 77 joints (fits every model). slug: cfr_rig_<slug>.vmdl, the same + that uniform's own second joints, posed here as its constraints would.
// Runs once per skeleton, because create/anim reads one when it starts. AI-generated (Claude) for skink52.
import fs from "node:fs";
import path from "node:path";
const slug = process.argv[2] || "", HERE = path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Z]:)/i, "$1"));
if (slug) process.env.CS2_SKELETON = path.join(HERE, `skeleton_${slug}.json`);
const { clips } = await import("./poses.mjs"), A = "file:///C:/source1/cs2mapping/create/anim/";
const { SK, IDX, BIND } = await import(A + "rig.mjs"), { q, v3 } = await import(A + "m3.mjs"), { writeRig } = await import(A + "rig_vmdl.mjs");
export const OUT = "F:/CS2Offload/coldfront_partb_20261228/rider/addon";
const left = slug ? JSON.parse(fs.readFileSync(path.join(HERE, `own_${slug}.json`), "utf8")).left : {};
// as create/playermodels/cs2view.py skin_transforms: gm_X turns as X, its place rides its parent; gmL_X = gm_X moved by its share of the left hand's miss
function own(W) {
  const turn = (i, j) => q.norm(q.mul(q.mul(W[j].q, q.conj(BIND[j].q)), BIND[i].q));
  SK.forEach((b, i) => { if (!b.name.startsWith("gm_")) return; const P = W[b.pi]; W[i] = { q: turn(i, IDX[b.name.slice(3)]), p: v3.add(P.p, q.rotate(P.q, b.local.p)) }; });
  const at = (n) => W[IDX[n]].p, miss = v3.sub(v3.sub(v3.add(at("hand_L"), at("gm_hand_R")), at("hand_R")), at("gm_hand_L"));
  SK.forEach((b, i) => { if (!b.name.startsWith("gmL_")) return; const j = b.name.slice(4); W[i] = { q: turn(i, IDX[j]), p: v3.add(at("gm_" + j), v3.mul(miss, left[j] || 0)) }; });
  return W;
}
const C = clips(); if (slug) for (const c of C) c.poses.forEach(own);
const name = "cfr_rig" + (slug ? "_" + slug : ""), dir = "models/coldfront/rider/" + name;
const r = writeRig({ addonDir: OUT, modelDir: dir, name, clips: C, idle: "drive_idle", mirror: false, fps: 16 });
if (slug) { const J = {}; for (const c of C) J[c.name] = Object.fromEntries(SK.map((b, i) => [b.name, c.poses[0][i]])); fs.writeFileSync(path.join(HERE, `poses_${slug}.json`), JSON.stringify(J)); }
console.log(r.vmdl, r.clips, "clips,", SK.length, "joints,", (r.bytes / 1e6).toFixed(2), "MB");
