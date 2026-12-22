// A layout file for the mock engine: layout.json with grids.json and world.json { boxes } beside it. The ground is the baked height field.
// AI-generated (Claude) for skink52. "Simulated".
import fs from "node:fs";
import path from "node:path";
import { readLayout } from "../tools/build_script.mjs";
// swap = true: East starts where West does and the other way round. A side that wins on both is favoured by the script, one that wins on one ground only by the layout
export function mapOf(file, swap = false) {
  const dir = path.dirname(file), L = readLayout(file, path.join(dir, "grids.json")), wf = path.join(dir, "world.json"), H = L.grid && L.grid.height; let ground;
  if (H) { const b = Buffer.from(H.data, "base64"), at = (i, j) => H.base + H.step * b.readUInt16LE((Math.max(0, Math.min(H.ny - 1, j)) * H.nx + Math.max(0, Math.min(H.nx - 1, i))) * 2);
    ground = (x, y) => { const u = (x - H.x0) / H.cell, v = (y - H.y0) / H.cell, i = Math.floor(u), j = Math.floor(v), a = u - i, c = v - j; return (at(i, j) * (1 - a) + at(i + 1, j) * a) * (1 - c) + (at(i, j + 1) * (1 - a) + at(i + 1, j + 1) * a) * c; }; }
  if (swap) {
    const o = { w: "e", e: "w", "": "" }; [L.bases.w, L.bases.e] = [L.bases.e, L.bases.w];
    for (const f of L.flags) for (const q of f.spawns) if (q[4]) q[4] = o[q[4]];
    for (const l of [L.tanks, L.bays || [], L.racks || []]) for (const q of l) q.side = o[q.side || ""]; for (const q of L.tanks) q.id = q.side + q.id.slice(1);
  }
  return { layout: L, ground, boxes: fs.existsSync(wf) ? JSON.parse(fs.readFileSync(wf, "utf8")).boxes : [] };
}
