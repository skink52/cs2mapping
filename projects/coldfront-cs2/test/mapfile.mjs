// A layout file for the mock engine: layout.json with grids.json and world.json { boxes } beside it. The ground is the baked height field.
// AI-generated (Claude) for skink52. "Simulated".
import fs from "node:fs";
import path from "node:path";
import { readLayout } from "../tools/build_script.mjs";
// swap = true: East starts where West does and the other way round. A side that wins on both is favoured by the script, one that wins on one ground only by the layout
export function mapOf(file, swap = false) {
  const dir = path.dirname(file), L = readLayout(file, path.join(dir, "grids.json")), wf = path.join(dir, "world.json"), H = L.grid && L.grid.height; let ground;
  if (H) { const b = Buffer.from(H.data, "base64"), at = (i, j) => H.base + H.step * b.readUInt16LE((Math.max(0, Math.min(H.ny - 1, j)) * H.nx + Math.max(0, Math.min(H.nx - 1, i))) * 2);
    const F = L.grid.fine, cell = F && new Map(), fb = F && Buffer.from(F.data, "base64"); if (F) for (let k = 0; k < F.n; k++) cell.set(fb.readUInt16LE(k * 30), k * 30);      // the true ground at drops (Export.fine)
    const deep = (q, a, c) => { const z = (m, n) => fb.readUInt16LE(q + 2) / 4 - 4096 + fb[q + 5 + n * 5 + m] * fb[q + 4] / 4, m = Math.min(3, Math.floor(a * 4)), n = Math.min(3, Math.floor(c * 4)), u = a * 4 - m, v = c * 4 - n; return (z(m, n) * (1 - u) + z(m + 1, n) * u) * (1 - v) + (z(m, n + 1) * (1 - u) + z(m + 1, n + 1) * u) * v; };
    ground = (x, y) => { const u = (x - H.x0) / H.cell, v = (y - H.y0) / H.cell, i = Math.floor(u), j = Math.floor(v), a = u - i, c = v - j, q = cell && cell.get(j * H.nx + i); if (q !== undefined) return deep(q, a, c); return (at(i, j) * (1 - a) + at(i + 1, j) * a) * (1 - c) + (at(i, j + 1) * (1 - a) + at(i + 1, j + 1) * a) * c; }; }
  if (swap) {
    const o = { w: "e", e: "w", "": "" }; [L.bases.w, L.bases.e] = [L.bases.e, L.bases.w];
    for (const f of L.flags) for (const q of f.spawns) if (q[4]) q[4] = o[q[4]];
    for (const l of [L.tanks, L.bikes || [], L.bays || [], L.racks || []]) for (const q of l) q.side = o[q.side || ""]; for (const q of L.tanks.concat(L.bikes || [])) q.id = q.side + q.id.slice(1);
  }
  return { layout: L, ground, boxes: fs.existsSync(wf) ? JSON.parse(fs.readFileSync(wf, "utf8")).boxes : [] };
}
