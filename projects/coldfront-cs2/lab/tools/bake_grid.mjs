// bake_grid.mjs: yard -> out/grid.json, the baked vehicle map of CONTRACT.md section 6 (height + clearance, 16-u cells).
// usage: node tools/bake_grid.mjs [--check]        --check: exit 1 when out/grid.json is missing or stale, write nothing
// h = top of the highest solid at the cell's centre in whole u (walls and player clip included, solids tagged overhead left out)
// c = clearance in 8-u steps, cap 255: the distance to the nearest wall cell (more than 26 above one of its 4 neighbours) minus 24.
//     24 covers half a cell's diagonal at both ends, so c is a lower bound for every point of the cell. Rounded down to
//     the levels 0 32 64 128 176 256 512 1024 u: the solver asks "more than 175?", and every step made 739 KB (the limit is 220 KB).
// d = signed distance in quarter u to the nearest wall face at the cell CORNERS ((nx + 1) x (ny + 1)), clipped to -8..32 u, negative inside; t = that wall's top per cell,
//     -999 when no wall is within 56 u. They come from the walls' exact outlines, so a wall at any angle stays straight. A wall thinner than a cell keeps its faces only
//     roughly (up to 2 u off), a post thinner than a cell can vanish between the corners: the real map must bake such things as at least 24 u thick.
// Both are run-length coded [value, run, ...], row by row, x fastest. The real map fills the same format from its own bake.
// AI-generated (Claude) for skink52. Offline data, nothing here was seen in CS2.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { loadYard, columnTop, planDistance } from '../test/mock_world.mjs';

export const WALL = 26, SLACK = 24, STEP = 8, CAP = 255;
const LEVELS = [128, 64, 32, 22, 16, 8, 4, 0];        // in steps, highest first
const OUT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'out', 'grid.json');

export function rle(a) { const o = []; for (const v of a) { if (o.length && o[o.length - 2] === v) o[o.length - 1]++; else o.push(v, 1); } return o; }
export function unrle(r) { const o = []; for (let i = 0; i < r.length; i += 2) for (let k = 0; k < r[i + 1]; k++) o.push(r[i]); return o; }

/** squared distance transform of one line (Felzenszwalb and Huttenlocher), in cells */
function edt1(f, n, d, v, z) {
    let k = 0; v[0] = 0; z[0] = -Infinity; z[1] = Infinity;
    for (let q = 1; q < n; q++) {
        let s;
        do { const p = v[k]; s = (f[q] + q * q - f[p] - p * p) / (2 * q - 2 * p); } while (s <= z[k] && --k >= 0);
        k++; v[k] = q; z[k] = s; z[k + 1] = Infinity;
    }
    for (let q = 0, i = 0; q < n; q++) { while (z[i + 1] < q) i++; d[q] = (q - v[i]) ** 2 + f[v[i]]; }
}

/** heightAt(x, y) -> top of the ground in u; bake = {cell, x0, y0, nx, ny} */
export function bakeGrid(heightAt, bake, wallAt) {
    const { cell, x0, y0, nx, ny } = bake, h = new Int32Array(nx * ny), BIG = 1e12;
    for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) h[j * nx + i] = Math.round(heightAt(x0 + (i + .5) * cell, y0 + (j + .5) * cell));
    const g = new Float64Array(nx * ny).fill(BIG);
    for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
        const a = h[j * nx + i];
        if ((i && a - h[j * nx + i - 1] > WALL) || (i < nx - 1 && a - h[j * nx + i + 1] > WALL) || (j && a - h[(j - 1) * nx + i] > WALL) || (j < ny - 1 && a - h[(j + 1) * nx + i] > WALL)) g[j * nx + i] = 0;
    }
    const n = Math.max(nx, ny), f = new Float64Array(n), d = new Float64Array(n), v = new Int32Array(n), z = new Float64Array(n + 1);
    for (let i = 0; i < nx; i++) { for (let j = 0; j < ny; j++) f[j] = g[j * nx + i]; edt1(f, ny, d, v, z); for (let j = 0; j < ny; j++) g[j * nx + i] = d[j]; }
    for (let j = 0; j < ny; j++) { for (let i = 0; i < nx; i++) f[i] = g[j * nx + i]; edt1(f, nx, d, v, z); for (let i = 0; i < nx; i++) g[j * nx + i] = d[i]; }
    const c = Array.from(g, (q) => { const s = Math.min(CAP, Math.floor(Math.max(0, Math.sqrt(q) * cell - SLACK) / STEP)); return LEVELS.find((l) => s >= l); });
    const out = { version: wallAt ? 2 : 1, cell, x0, y0, nx, ny, h: rle(h), c: rle(c) }; if (!wallAt) return out;
    const D = [], top = [];
    for (let j = 0; j <= ny; j++) for (let i = 0; i <= nx; i++) D.push(Math.round(4 * Math.max(-8, Math.min(32, wallAt(x0 + i * cell, y0 + j * cell).d))));
    for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) { const w = wallAt(x0 + (i + .5) * cell, y0 + (j + .5) * cell); top.push(w.d < 32 + 1.5 * cell ? w.top : -999); }
    return Object.assign(out, { d: rle(D), t: rle(top) });
}
/** the nearest wall of a yard: boxes that stand more than WALL above the floor. Ramps stay in the heights only: their slope is a floor */
export function yardWalls(yard) {
    const W = yard.solids.filter((s) => s.kind === 'box' && s.tag !== 'overhead' && s.maxs[2] > yard.floorZ + WALL && s.mins[2] <= yard.floorZ + WALL);
    return (x, y) => { let d = 1e9, top = -999; for (const s of W) { const q = planDistance(s, x, y); if (q < d) { d = q; top = s.maxs[2]; } } return { d, top }; };
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
    const yard = loadYard();
    const txt = JSON.stringify(bakeGrid((x, y) => columnTop(yard, x, y), { ...yard.bake }, yardWalls(yard))) + '\n';
    if (process.argv.includes('--check')) {
        const ok = fs.existsSync(OUT) && fs.readFileSync(OUT, 'utf8') === txt;
        console.log(ok ? 'grid.json is current' : 'grid.json is missing or stale'); process.exit(ok ? 0 : 1);
    }
    fs.mkdirSync(path.dirname(OUT), { recursive: true }); if (!fs.existsSync(OUT) || fs.readFileSync(OUT, 'utf8') !== txt) fs.writeFileSync(OUT, txt);      // unchanged = date kept
    console.log('out/grid.json %d x %d cells of %d u, %d KB', yard.bake.nx, yard.bake.ny, yard.bake.cell, Math.round(txt.length / 1024));
}
