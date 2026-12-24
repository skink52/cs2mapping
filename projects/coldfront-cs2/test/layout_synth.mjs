// A small made-up map for the tests, so nobody waits for the real one (docs/SCRIPT_PLAN.md section 15): 6,000 x 4,000 u with a street grid,
// a square, a stream with one bridge, gates, wagons, bollards, a kerb, a ramp and a field with trunks. It writes the JSON of section 12,
// grids included. bake() is the reference for the generator's own bake.
//   node test/layout_synth.mjs [--dir out/synth]        writes layout.json, grids.json and world.json (the boxes the mock engine uses)
// AI-generated (Claude) for skink52. This is not the real map.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const BOUNDS = [-3000, -2000, 3000, 2000], LOBBY_Z = -2400, PARK_Z = -3200, SKY_Z = 6000;
const DEG = Math.PI / 180;

// ---------------------------------------------------------------- the ground: flat, a square 12 u higher, a stream bed, a plateau with 20 degree ramps
export function ground(x, y) {
  if (Math.abs(x) < 690 && Math.abs(y) < 690) return 12;
  let z = 0;
  const d = Math.min(1500 - Math.abs(x), 75 - Math.abs(y + 1500)); if (Math.abs(x) > 220 && d > -100) z = -Math.min(50, (d + 100) * 0.5) * Math.min(1, (Math.abs(x) - 220) / 100);
  const px = Math.max(0, 2050 - Math.abs(x), Math.abs(x) - 2500), py = Math.max(0, Math.abs(y + 1450) - 180), e = 120 - Math.hypot(px, py) * Math.tan(20 * DEG);
  return e > 0 ? Math.max(z, e) : z;
}
const inStream = (x, y) => Math.abs(y + 1500) < 75 && Math.abs(x) < 1500 && Math.abs(x) > 220;
// ---------------------------------------------------------------- boxes: { at: [x,y], size: [x,y], yaw, z0, z1, tag }
export function boxes() {
  const out = [];
  const box = (x0, y0, x1, y1, h, tag) => out.push({ at: [(x0 + x1) / 2, (y0 + y1) / 2], size: [x1 - x0, y1 - y0], yaw: 0, z0: -80, z1: h, tag });
  const house = (x0, y0, x1, y1, h) => { box(x0 + 50, y0, x1 - 50, y1, h, "house"); box(x0, y0 + 50, x1, y1 - 50, h, "house"); };      // corners cut, so streets are wider there
  for (const s of [-1, 1]) {
    const X = (a, b) => (s > 0 ? [a, b] : [-b, -a]);
    for (const [a, b, c, d, h] of [[700, 1300, 210, 900, 380], [700, 1300, -900, -210, 420], [1720, 2080, 210, 900, 300], [1720, 2080, -900, -210, 340], [210, 1200, 1320, 1760, 450]]) { const [p, q] = X(a, b); house(p, c, q, d, h); }
    const [g0, g1] = X(2140, 2180); box(g0, 900, g1, 1200, 180, "wall"); box(g0, 1460, g1, 2000, 180, "wall");      // the gate: 260 u
    out.push({ at: [s * 700, -1220], size: [100, 240], yaw: 0, z0: -80, z1: 130, tag: "wagon" }, { at: [s * 300, -1220], size: [100, 240], yaw: 0, z0: -80, z1: 130, tag: "wagon" });      // 300 u between two wagons
    for (let i = 0; i < 6; i++) out.push({ at: [s * (420 + i * 340), -1780 + (i % 2) * 90], size: [36, 36], yaw: 15 * i, z0: -80, z1: 260, tag: "trunk" });
    out.push({ at: [s * 1480, 420], size: [220, 90], yaw: 30 * s, z0: -80, z1: 60, tag: "cover" }, { at: [s * 1510, -560], size: [60, 60], yaw: 45, z0: -80, z1: 90, tag: "cover" });
    for (const y of [-330, 330]) box(...(s > 0 ? [340, y - 25, 460, y + 25] : [-460, y - 25, -340, y + 25]), 62, "cover");
  }
  for (const x of [-180, -60, 60, 180]) box(x - 8, 1492, x + 8, 1508, 44, "bollard");      // a lane of 120 u
  const [x0, y0, x1, y1] = BOUNDS;                 // the edge of the map
  box(x0 - 400, y0 - 400, x0, y1 + 400, 900, "edge"); box(x1, y0 - 400, x1 + 400, y1 + 400, 900, "edge"); box(x0, y0 - 400, x1, y0, 900, "edge"); box(x0, y1, x1, y1 + 400, 900, "edge");
  return out;
}
export function insideBox(b, x, y, pad) { const a = -b.yaw * DEG, dx = x - b.at[0], dy = y - b.at[1], c = Math.cos(a), s = Math.sin(a); return Math.abs(dx * c - dy * s) <= b.size[0] / 2 + pad && Math.abs(dx * s + dy * c) <= b.size[1] / 2 + pad; }

// ---------------------------------------------------------------- the bake (section 12.3)
// exact squared distance to the nearest set cell, one line at a time (Felzenszwalb and Huttenlocher)
function edt(set, nx, ny) {
  const INF = 1e12, f = new Float64Array(nx * ny), n = Math.max(nx, ny), v = new Int32Array(n), z = new Float64Array(n + 1), g = new Float64Array(n);
  for (let i = 0; i < f.length; i++) f[i] = set[i] ? 0 : INF;
  const line = (off, stride, len) => {
    for (let i = 0; i < len; i++) g[i] = f[off + i * stride];
    let k = 0; v[0] = 0; z[0] = -INF; z[1] = INF;
    for (let q = 1; q < len; q++) { let s; do { const p = v[k]; s = (g[q] + q * q - g[p] - p * p) / (2 * q - 2 * p); } while (s <= z[k] && --k >= 0); k++; v[k] = q; z[k] = s; z[k + 1] = INF; }
    k = 0; for (let q = 0; q < len; q++) { while (z[k + 1] < q) k++; f[off + q * stride] = (q - v[k]) ** 2 + g[v[k]]; }
  };
  for (let x = 0; x < nx; x++) line(x, nx, ny);
  for (let y = 0; y < ny; y++) line(y * nx, 1, nx);
  return f;
}
// o = { bounds, blocked(x, y) -> bool for a tank, height(x, y), surf(x, y) -> 0..5, margin }
export function bake(o) {
  const M = o.margin === undefined ? 400 : o.margin, [bx0, by0, bx1, by1] = o.bounds, F = 4;
  const x0 = Math.floor((bx0 - M) / 64) * 64, y0 = Math.floor((by0 - M) / 64) * 64, w = Math.ceil((bx1 + M - x0) / 64) * 64, h = Math.ceil((by1 + M - y0) / 64) * 64;
  const fx = w / F, fy = h / F, B = new Uint8Array(fx * fy), N = new Uint8Array(fx * fy);
  for (let j = 0; j < fy; j++) for (let i = 0; i < fx; i++) { const x = x0 + (i + 0.5) * F, y = y0 + (j + 0.5) * F, b = x < bx0 || y < by0 || x > bx1 || y > by1 || o.blocked(x, y) ? 1 : 0; B[j * fx + i] = b; N[j * fx + i] = 1 - b; }
  const dOut = edt(B, fx, fy), dIn = edt(N, fx, fy);
  // the edge lies half a cell before the first set cell; a node sits on a corner of four cells
  const at = (x, y) => { const i = Math.min(fx - 1, Math.max(0, Math.floor((x - x0) / F))), j = Math.min(fy - 1, Math.max(0, Math.floor((y - y0) / F))), k = j * fx + i; return B[k] ? -(Math.sqrt(dIn[k]) - 0.5) * F : (Math.sqrt(dOut[k]) - 0.5) * F; };
  const cell = 32, nx = w / cell + 1, ny = h / cell + 1, c = Buffer.alloc(nx * ny);
  for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) c[j * nx + i] = Math.max(-64, Math.min(191, Math.round(at(x0 + i * cell, y0 + j * cell)))) + 64;
  const c2 = 64, mx = w / c2 + 1, my = h / c2 + 1, hb = Buffer.alloc(mx * my * 2); let s = "";
  for (let j = 0; j < my; j++) for (let i = 0; i < mx; i++) {
    const x = x0 + i * c2, y = y0 + j * c2, qx = Math.min(bx1, Math.max(bx0, x)), qy = Math.min(by1, Math.max(by0, y));
    hb.writeUInt16LE(Math.max(0, Math.min(65535, Math.round((o.height(qx, qy) + 4096) * 4))), (j * mx + i) * 2); s += o.surf(qx, qy);
  }
  const fine = o.fine ? bakeFine(o, x0, y0, mx, my, hb, at) : undefined;
  return { ...(fine ? { fine } : {}), clear: { cell, x0, y0, nx, ny, enc: "u8", data: c.toString("base64") }, height: { cell: c2, x0, y0, nx: mx, ny: my, enc: "u16", base: -4096, step: 0.25, data: hb.toString("base64") }, surf: { cell: c2, x0, y0, nx: mx, ny: my, enc: "c1", data: s } };
}
// Export.fine of tools/export_layout.py: 5 x 5 heights 16 u apart for the 64 u cells at a drop; room(x, y) = distance to what is solid
function bakeFine(o, x0, y0, mx, my, hb, room) {
  const [bx0, by0, bx1, by1] = o.bounds, nx = (mx - 1) * 4 + 1, ny = (my - 1) * 4 + 1, H = new Float64Array(nx * ny), L = new Float64Array(nx * ny), st = new Uint8Array(nx * ny), K = (i, j) => hb.readUInt16LE((j * mx + i) * 2) / 4 - 4096;
  for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
    const a = Math.min(mx - 2, i >> 2), b = Math.min(my - 2, j >> 2), u = i / 4 - a, v = j / 4 - b; L[j * nx + i] = (K(a, b) * (1 - u) + K(a + 1, b) * u) * (1 - v) + (K(a, b + 1) * (1 - u) + K(a + 1, b + 1) * u) * v;
    H[j * nx + i] = i & 3 || j & 3 ? o.height(Math.min(bx1, Math.max(bx0, x0 + i * 16)), Math.min(by1, Math.max(by0, y0 + j * 16))) : L[j * nx + i];
  }
  for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) { const k = j * nx + i; for (const [d, ok] of [[1, i + 4 < nx], [nx, j + 4 < ny]]) if (ok && Math.abs(H[k + 4 * d] - H[k]) > 34) for (let q = 0; q < 5; q++) st[k + q * d] = 1; }
  const far = (i, j) => Math.min(room(x0 + i * 16, y0 + j * 16), 1e6), S = new Uint8Array(mx * my), P = new Uint8Array((mx + 1) * (my + 1)), W = mx + 1, out = [];
  for (let j = 0; j < my - 1; j++) for (let i = 0; i < mx - 1; i++) for (let b = 0; b < 5; b++) for (let a = 0; a < 5; a++) if (st[(j * 4 + b) * nx + i * 4 + a] && far(i * 4 + a, j * 4 + b) > -12) S[j * mx + i] = 1;
  for (let j = 0; j < my - 1; j++) for (let i = 0; i < mx - 1; i++) {
    let near = false, dev = 0, room1 = -1e9; for (let b = -1; b < 2; b++) for (let a = -1; a < 2; a++) if (i + a >= 0 && j + b >= 0 && S[(j + b) * mx + i + a]) near = true; if (!near) continue;
    for (let b = 0; b < 5; b++) for (let a = 0; a < 5; a++) { const k = (j * 4 + b) * nx + i * 4 + a; dev = Math.max(dev, Math.abs(H[k] - L[k])); room1 = Math.max(room1, far(i * 4 + a, j * 4 + b)); } if (dev > 2.5 && room1 > 0) P[(j + 1) * W + i + 1] = 1;
  }
  for (let j = 0; j < my - 1; j++) for (let i = 0; i < mx - 1; i++) {
    const p = (j + 1) * W + i + 1; if (!P[p]) continue; const q = []; let lo = 1e9, hi = -1e9;
    for (let b = 0; b < 5; b++) for (let a = 0; a < 5; a++) { const k = (j * 4 + b) * nx + i * 4 + a, edge = (b === 0 && !P[p - W]) || (b === 4 && !P[p + W]) || (a === 0 && !P[p - 1]) || (a === 4 && !P[p + 1]), z = (edge ? L : H)[k] * 4; q.push(z); lo = Math.min(lo, z); hi = Math.max(hi, z); }
    lo = Math.floor(lo); const s = Math.max(1, Math.ceil((hi - lo) / 255)), B = Buffer.alloc(30); B.writeUInt16LE(j * mx + i, 0); B.writeUInt16LE(lo + 16384, 2); B[4] = s; q.forEach((z, n) => (B[5 + n] = Math.max(0, Math.min(255, Math.round((z - lo) / s))))); out.push(B);
  }
  return { cell: 16, n: out.length, enc: "u8", data: Buffer.concat(out).toString("base64") };
}

// ---------------------------------------------------------------- the layout (section 12.1)
export function layout() {
  const P = (x, y) => [x, y, Math.round(ground(x, y) * 4) / 4];
  const ring = (x, y, r, n, yaw) => Array.from({ length: n }, (_, i) => { const a = i * 2 * Math.PI / n; return [...P(Math.round(x + Math.cos(a) * r), Math.round(y + Math.sin(a) * r)), yaw === undefined ? Math.round(i * 360 / n + 180) % 360 : yaw]; });
  const base = (s) => {
    const x = s * 2620, yaw = s < 0 ? 0 : 180, spawns = [], lobby = [];
    for (let i = 0; i < 36; i++) spawns.push([...P(x + (i % 6 - 2.5) * 90, (Math.floor(i / 6) - 2.5) * 90), yaw]);
    for (let i = 0; i < 32; i++) lobby.push([s * (900 + (i % 8) * 60), Math.floor(i / 8) * 60 - 90, LOBBY_Z + 1, yaw]);
    return { at: P(x, 0), spawns, poly: [[s * 2230, -700], [s * 3000, -700], [s * 3000, 700], [s * 2230, 700]], sanct: { pos: P(x, 0), r: 380 }, lobby };
  };
  const flag = (id, name, x, y, r) => ({ id, letter: id.toUpperCase(), name, pos: P(x, y), r, spawns: [["w", 1, -90], ["w", 2, 90], ["e", 1, -90], ["e", 2, 90]].flatMap(([side, g, a]) => ring(x, y, r - 60, 16).filter((_, i) => { const d = ((i * 22.5 - a + 540) % 360) - 180; return Math.abs(d) < 90 && (i & 1) === (side === "w" ? 0 : 1); }).map((q) => [...q, side, g])), pole: P(x, y) });
  const mir = (f) => [f(-1, "w"), f(1, "e")];
  const flags = [flag("a", "Depot", -1510, 1110, 300), flag("b", "Mill", -1000, -1160, 290), flag("c", "Square", 0, 0, 450), flag("d", "Yard", 1000, -1160, 290), flag("e", "Station", 1510, 1110, 300)];
  const tanks = mir((s, k) => [{ id: k + "1", side: k, at: P(s * 2160, -170 - 20), yaw: s < 0 ? 0 : 180 }, { id: k + "2", side: k, at: P(s * 2160, 170 - 20), yaw: s < 0 ? 0 : 180 }]).flat();
  const nodes = [[-2160, 0], [-1510, 0], [-1510, 1110], [-1510, -1130], [-1000, -1100], [0, -1100], [0, 0], [0, 1110], [1000, -1100], [1510, -1130], [1510, 0], [1510, 1110], [2160, 0]].map(([x, y]) => P(x, y));
  const edges = [[0, 1], [1, 2], [1, 3], [3, 4], [4, 5], [5, 6], [6, 7], [1, 6], [2, 7], [7, 11], [6, 10], [5, 8], [8, 9], [9, 10], [10, 11], [10, 12]].map(([a, b]) => [a, b, 420, a >= 3 && a <= 5 ? 2 : 1]);
  return {
    version: 1, map: { bounds: BOUNDS, poly: [[-3000, -2000], [3000, -2000], [3000, 2000], [-3000, 2000]], lobby_z: LOBBY_Z, park_z: PARK_Z, sky_z: SKY_Z }, datum: 0,
    flags, mirror: { a: "e", b: "d", c: "c" }, links: [["a", "b"], ["a", "c"], ["b", "c"], ["c", "d"], ["c", "e"], ["d", "e"], ["b", "d"]],
    bases: { w: base(-1), e: base(1) }, tanks,
    bays: [...mir((s, k) => ({ id: "bay_" + k, at: P(s * 2160, -500), r: 140, side: k })), { id: "bay_mid", at: P(0, -1100), r: 140, side: "" }],
    lamps: [{ id: "church", at: [0, 700], z: 420 }],
    racks: mir((s, k) => [{ id: "r" + k + "1", at: P(s * 2330, 330), yaw: 0, kind: "at", side: k, flag: "" }, { id: "r" + k + "2", at: P(s * 2330, -330), yaw: 0, kind: "aa", side: k, flag: "" }, { id: "r" + k + "3", at: P(s * 1400, 1300), yaw: 0, kind: "at", side: "", flag: s < 0 ? "a" : "e" }]).flat(),
    aa: [{ id: "aa1", at: P(0, 560), yaw: 90, kind: "zu23", arc: [-180, 180] }, { id: "aa2", at: P(0, -560), yaw: -90, kind: "rh202", arc: [-180, 180] }],
    orbit: { c: [0, 0], r: 3200, h: 3200, lap: 60, dir: 1 }, crash: [P(-600, -1850), P(600, -1850), P(0, 1900)],
    aid: Object.fromEntries(flags.map((f) => [f.id, P(f.pos[0], f.pos[1] + 130)])),
    roads: { nodes, edges, loops: [[1, 2, 7, 6], [6, 7, 11, 10], [1, 3, 4, 5, 6]] },
    roofs: boxes().filter((b) => b.tag === "house").map((b) => [b.at[0] - b.size[0] / 2, b.at[1] - b.size[1] / 2, b.at[0] + b.size[0] / 2, b.at[1] + b.size[1] / 2, b.z1]),
    models: {
      tank_w: { seats: { driver: [40, 0, 40], mg: [-10, 18, 88] }, exits: 12, muzzle: [230, 0, 90], mg: [10, 18, 118], exhaust: [-150, 0, 50], skins: 8 }, tank_e: { seats: { driver: [40, 0, 40], mg: [-10, 18, 88] }, exits: 12, muzzle: [230, 0, 88], mg: [10, 18, 116], exhaust: [-150, 0, 50], skins: 8 },
      gunship_w: { eye: [60, -70, -10], guns: [[80, 60, -8], [20, 60, -8], [-90, 60, -8]], props: 4, engines: 4 }, gunship_e: { eye: [60, -70, -10], guns: [[80, 60, -8], [20, 60, -8], [-90, 60, -8]], props: 4, engines: 4 },
      aa_w: { trunnion: [0, 0, 60], muzzle: [84], seat: [-74, 0, 0], sight: [-30, 0, 24] }, aa_e: { trunnion: [0, 0, 60], muzzle: [88], seat: [-68, 0, 0], sight: [-30, 0, 24] },
    },
    pools: { boom: 16, tracer: 24, muzzle: 8, shell: 24, rocket: 12, missile: 4, pickup: 6, mine: 20, smoke: 6, torch: 4 }, skins: {}, precache: [],
  };
}
export function grids() {
  const cells = new Map(), key = (x, y) => Math.floor(x / 128) * 4096 + Math.floor(y / 128);      // boxes by 128 u cell: the bake asks 2.7 million points
  for (const b of boxes()) if (b.tag !== "edge") { const R = Math.hypot(...b.size) / 2 + 128; for (let x = b.at[0] - R; x <= b.at[0] + R; x += 64) for (let y = b.at[1] - R; y <= b.at[1] + R; y += 64) { const k = key(x, y), c = cells.get(k); if (!c) cells.set(k, [b]); else if (!c.includes(b)) c.push(b); } }
  return bake({ bounds: BOUNDS, height: ground, blocked: (x, y) => inStream(x, y) || (cells.get(key(x, y)) || []).some((b) => insideBox(b, x, y, 0)),
    surf: (x, y) => (inStream(x, y) ? 5 : Math.abs(x) > 2230 ? 3 : y > -900 && y < 1320 ? 1 : Math.abs(y + 1130) < 220 || Math.abs(x) < 220 ? 2 : 0) });
}
// the same layout as tools/export_layout.py --own writes it for a map with our models: places, body groups, skins, tubes; wrecks for the first two crash places. ownCache = what its cf_cache props hold
const MSL = { at: "cf_at_", aa: "cf_aa_msl_" }, tubeOf = (k, s, p) => "models/cf/" + MSL[k] + s + "/" + MSL[k] + s + "_" + p + ".vmdl";
export function ownModels(L) {
  const M = L.models, box = (d) => [{ key: "body", h: [378, 58, 52], c: [d - 18, 0, -3] }, { key: "wing", h: [60, 473, 9], c: [d + 22, 0, 50] }, { key: "tail", h: [30, 172, 6], c: [d - 288, 0, 42] }, { key: "fin", h: [60, 6, 82], c: [d - 220, 0, 114] }];
  for (const [s, d] of [["w", 0], ["e", -20]]) Object.assign(M["gunship_" + s], { eye: [20, 95, -60], guns: [[193, 79, -17], [-110, 99, -11], [-163, 93, -3]], fire: [99, 250, 49], fire2: [115, 127, 47], smoke: [-13, 250, 31], flares: [[118, 59, 23], [118, -59, 23], [60, 59, 23], [60, -59, 23], [-128, 57, 23], [-128, -57, 23]], hit: box(d), skins: 3, wing: "wing_l", prop: "state", station: true });
  M.aa_w.muzzles = [[84, 6.6, 0], [84, -6.6, 0]]; M.aa_e.muzzles = [[88, 5.2, 0], [88, -5.2, 0]];
  M.tubes = Object.fromEntries(["at", "aa"].flatMap((k) => ["w", "e"].map((s) => [k + s, { rack: tubeOf(k, s, "racked"), ground: tubeOf(k, s, "tube"), round: tubeOf(k, s, k === "at" ? "rocket" : "missile"), slots: [-18, -6, 6].map((y) => [s === "w" ? 5.6 : 4, y, k === "at" ? 30 : 46, -81, 180, 180]) }])));
  L.wrecks = L.crash.slice(0, 2).map((c) => Array.from({ length: 8 }, (_, h) => [[c[0] - 300, c[1], 0, 1, 45 * h, 2, 1], [c[0] + 200, c[1] + 100, 0, 0, 90, 0, 0.67], h === 0 ? 0 : [c[0] + 100, c[1] - 200, 0, 0, 10, 0, 1]]));
  return L;
}
export const ownCache = ["w", "e"].flatMap((s) => ["at", "aa"].flatMap((k) => ["racked", "tube", k === "at" ? "rocket" : "missile"].map((p) => tubeOf(k, s, p))));
let memo = null;
export function synth() { if (!memo) { const L = layout(); L.grid = grids(); memo = { L, boxes: boxes(), ground }; } return memo; }
if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const i = process.argv.indexOf("--dir"), dir = path.resolve(i > 0 ? process.argv[i + 1] : path.join(ROOT, "out", "synth"));
  fs.mkdirSync(dir, { recursive: true });
  const { L } = synth(), { grid, ...rest } = L;
  fs.writeFileSync(path.join(dir, "layout.json"), JSON.stringify(rest)); fs.writeFileSync(path.join(dir, "grids.json"), JSON.stringify(grid)); fs.writeFileSync(path.join(dir, "world.json"), JSON.stringify({ boxes: boxes() }));
  console.log("wrote " + dir + ": " + L.flags.length + " flags, " + boxes().length + " boxes, grids " + Math.round(JSON.stringify(grid).length / 1024) + " KB");
}
