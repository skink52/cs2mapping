// Small worlds, drivers and measures for test/test_tank.mjs. The street templates and the three drivers are those of the street research (g3: world.mjs,
// drive.mjs), written against the tank core's own state; the box worlds stand in for the lab's yard. Nothing here knows CS2.
// AI-generated (Claude) for skink52. "Simulated".
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { synth } from "./layout_synth.mjs";
export const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
export const D2R = Math.PI / 180, DT = 1 / 64;
export const clamp = (x, a, b) => (x < a ? a : x > b ? b : x), wrap = (x) => ((x + 180) % 360 + 360) % 360 - 180;
export function rng(a) { return () => { a |= 0; a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
/** the sources of the core, joined and run without the rest of the script; L = the layout they see */
export function loadCore(L) {
  const files = ["00_cfg_core.js", "01_cfg_lab.js", "05_cfg_tank.js", "10_util.js", "11_grid.js", "30_vehicle.js", "31_tank_core.js"];
  const text = files.map((f) => fs.readFileSync(path.join(ROOT, "src", f), "utf8")).join("\n");
  const none = "const Instance = {}, Entities = {}, Console = { Log() {} }, CSInputs = {}, CSDamageTypes = {}, CSDamageFlags = {}, CSGearSlot = {}, CSMoveType = {}, CustomCameraMode = {}, players = new Map(), roster = [], rosterAt = [], botCtl = new Map(); const IN = CSInputs;\n";
  return new Function("LAYOUT", none + text + "\nreturn { CONFIG, TC, grOk, grClear, grHeight, grSurf, grTankFree, grFlat, grRough, grHomeSeed, grHomeRun, grCut, grGotOut, grSafe, grEven, vehSegBox, angleBasis, anglesFromBasis, toLocal, local, v3 };")(L || synth().L);
}

// ---------------------------------------------------------------- solids: oriented boxes { x, y, c, s, hl, hw, h }; free = what a tank may not enter is above blockH
export const box = (x, y, deg, hl, hw, h = 160) => ({ x, y, c: Math.cos(deg * D2R), s: Math.sin(deg * D2R), hl, hw, h });
const inBox = (b, x, y, p = 0) => { const dx = x - b.x, dy = y - b.y; return Math.abs(dx * b.c + dy * b.s) < b.hl + p && Math.abs(-dx * b.s + dy * b.c) < b.hw + p; };
/** boxes on ground given by height(x, y), inside bounds */
export function boxWorld(bounds, boxes, height) { return { boxes, box: bounds, height: height || (() => 0), solidTop: (x, y) => { if (x < bounds[0] || y < bounds[1] || x > bounds[2] || y > bounds[3]) return 500; let h = 0; for (const b of boxes) if (inBox(b, x, y)) h = Math.max(h, b.h); return h; } }; }
/** a street along pts [[x, y, width]...], mitred at the corners */
export function street(pts, boxes = [], wallH = 500) {
  const L = []; for (let i = 0; i + 1 < pts.length; i++) { const [ax, ay, wa] = pts[i], [bx, by, wb] = pts[i + 1], l = Math.hypot(bx - ax, by - ay); L.push({ ax, ay, l, dx: (bx - ax) / l, dy: (by - ay) / l, wa, wb }); }
  const B = L.slice(0, -1).map((a, i) => { const b = L[i + 1], x = a.dx + b.dx, y = a.dy + b.dy, l = Math.hypot(x, y) || 1; return [b.ax, b.ay, x / l, y / l]; });
  const free = (x, y) => {
    for (let i = 0; i < L.length; i++) {
      const s = L[i], rx = x - s.ax, ry = y - s.ay, al = rx * s.dx + ry * s.dy, pe = Math.abs(-rx * s.dy + ry * s.dx);
      if ((i === 0 && al < 0) || (i === L.length - 1 && al > s.l)) continue;
      if (i > 0 && (x - B[i - 1][0]) * B[i - 1][2] + (y - B[i - 1][1]) * B[i - 1][3] < 0) continue;
      if (i < L.length - 1 && (x - B[i][0]) * B[i][2] + (y - B[i][1]) * B[i][3] > 0) continue;
      if (pe <= (s.wa + (s.wb - s.wa) * clamp(al / s.l, 0, 1)) / 2) return true;
    }
    return false;
  };
  let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9; for (const p of pts) { const m = p[2] / 2 + 340; x0 = Math.min(x0, p[0] - m); y0 = Math.min(y0, p[1] - m); x1 = Math.max(x1, p[0] + m); y1 = Math.max(y1, p[1] + m); }
  return { pts, boxes, height: () => 0, box: [Math.floor(x0 / 32) * 32, Math.floor(y0 / 32) * 32, x1, y1], solidTop: (x, y) => { if (!free(x, y)) return wallH; let h = 0; for (const b of boxes) if (inBox(b, x, y)) h = Math.max(h, b.h); return h; } };
}
function edt(occ, nx, ny, v) {
  const INF = 1e12, g = new Float64Array(nx * ny), n = Math.max(nx, ny), f = new Float64Array(n), z = new Float64Array(n + 1), V = new Int32Array(n); for (let i = 0; i < g.length; i++) g[i] = occ[i] === v ? 0 : INF;
  const pass = (m, get, set) => {
    for (let q = 0; q < m; q++) f[q] = get(q); let k = 0; V[0] = 0; z[0] = -INF; z[1] = INF;
    for (let q = 1; q < m; q++) { let s; do { const p = V[k]; s = (f[q] + q * q - f[p] - p * p) / (2 * q - 2 * p); } while (s <= z[k] && --k > -1); k++; V[k] = q; z[k] = s; z[k + 1] = INF; }
    k = 0; for (let q = 0; q < m; q++) { while (z[k + 1] < q) k++; set(q, (q - V[k]) ** 2 + f[V[k]]); }
  };
  for (let i = 0; i < nx; i++) pass(ny, (q) => g[q * nx + i], (q, x) => { g[q * nx + i] = x; }); for (let j = 0; j < ny; j++) pass(nx, (q) => g[j * nx + q], (q, x) => { g[j * nx + q] = x; });
  return g.map(Math.sqrt);
}
/** the field the core asks: distance to the nearest solid over blockH, in whole units at 32 u nodes; the ground at 64 u nodes. d = the raw grid for the g3 original */
export function bake(W, blockH = 24, fine = 4) {
  const cell = 32, [bx0, by0, x1, y1] = W.box, x0 = Math.floor(bx0 / 64) * 64, y0 = Math.floor(by0 / 64) * 64, nx = Math.ceil((x1 - x0) / fine) + 1, ny = Math.ceil((y1 - y0) / fine) + 1, occ = new Uint8Array(nx * ny);
  for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) occ[j * nx + i] = W.solidTop(x0 + i * fine, y0 + j * fine) > blockH ? 1 : 0;
  const o = edt(occ, nx, ny, 1), n = edt(occ, nx, ny, 0), k = cell / fine, gx = Math.floor((nx - 1) / k) + 1, gy = Math.floor((ny - 1) / k) + 1, d = new Float32Array(gx * gy);
  for (let j = 0; j < gy; j++) for (let i = 0; i < gx; i++) { const q = j * k * nx + i * k; d[j * gx + i] = clamp(Math.round(occ[q] ? -(n[q] * fine - fine / 2) : o[q] * fine - fine / 2), -64, 191); }
  const lin = (x, y, X, Y, c, NX, NY, a, out) => { let u = (x - X) / c, v = (y - Y) / c; const i = Math.floor(u), j = Math.floor(v); if (!(i >= 0 && j >= 0 && i < NX - 1 && j < NY - 1)) return out; u -= i; v -= j; const q = j * NX + i; return (a[q] * (1 - u) + a[q + 1] * u) * (1 - v) + (a[q + NX] * (1 - u) + a[q + NX + 1] * u) * v; };
  const hx = Math.ceil((x1 - x0) / 64) + 1, hy = Math.ceil((y1 - y0) / 64) + 1, h = new Float32Array(hx * hy); for (let j = 0; j < hy; j++) for (let i = 0; i < hx; i++) h[j * hx + i] = Math.round(W.height(x0 + i * 64, y0 + j * 64) * 4) / 4;
  return { grid: { x0, y0, cell, nx: gx, ny: gy, d }, clear: (x, y) => lin(x, y, x0, y0, cell, gx, gy, d, -64), height: (x, y) => lin(x, y, x0, y0, 64, hx, hy, h, NaN), surf: () => 1 };
}
/** how deep the true rectangle stands in solids: the largest inset at which its outline still touches one */
export function trueDepth(W, S, HL = 150, HW = 73, H = 24) {
  const c = Math.cos(S.yaw * D2R), s = Math.sin(S.yaw * D2R), on = (a, b) => W.solidTop(S.x + a * c - b * s, S.y + a * s + b * c) > H;
  for (let ins = 0; ins <= 40; ins += 2) { let hit = false; const L = HL - ins, Q = HW - ins; for (let a = -L; a <= L && !hit; a += 6) hit = on(a, -Q) || on(a, Q); for (let b = -Q; b <= Q && !hit; b += 6) hit = on(-L, b) || on(L, b); if (!hit) return ins; }
  return 42;
}
export const corner = (w, turn, leg = 1100) => street([[-leg, 0, w], [0, 0, w], [Math.cos(turn * D2R) * leg, Math.sin(turn * D2R) * leg, w]]);
export const PLACES = {
  "corner 90, 420": () => corner(420, 90), "corner 90, 440": () => corner(440, 90), "corner 90, 520": () => corner(520, 90), "corner 60, 420": () => corner(420, 60), "corner 120, 520": () => corner(520, 120),
  "wagon gap 300": () => street([[-1100, 0, 900], [1100, 0, 900]], [box(0, 350, 90, 200, 70, 177), box(0, -350, 90, 200, 70, 177)]),
  "gate 260": () => street([[-1100, 0, 700], [1100, 0, 700]], [box(0, 310, 90, 180, 12, 140), box(0, -310, 90, 180, 12, 140)]),
  "gate 260 after a corner": () => street([[-1100, 0, 440], [0, 0, 440], [0, 1100, 440]], [box(290, 500, 0, 160, 12, 140), box(-290, 500, 0, 160, 12, 140)]),
  "square with a kiosk": () => street([[-1400, 0, 470], [-500, 0, 470], [300, 180, 900], [1500, 260, 1300]], [box(520, 430, 20, 60, 60, 90), box(760, -20, 45, 120, 45, 60)]),
  "bridge 440": () => street([[-1500, 0, 440], [1500, 0, 440]], [], 44), "street 260": () => street([[-1100, 0, 260], [1100, 0, 260]]),
};

// ---------------------------------------------------------------- drivers along a street's own line. pp = steers well (the bot); human = 0.25 s late, taps keys; reckless = never lets go of W
const lengths = (p) => { const s = [0]; for (let i = 1; i < p.length; i++) s.push(s[i - 1] + Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1])); return s; };
const along = (p, cum, d) => { let i = 1; while (i < p.length - 1 && cum[i] < d) i++; const f = (d - cum[i - 1]) / (cum[i] - cum[i - 1]); return [p[i - 1][0] + (p[i][0] - p[i - 1][0]) * f, p[i - 1][1] + (p[i][1] - p[i - 1][1]) * f]; };
const nearest = (p, cum, x, y, last) => { let b = last, bd = 1e9; for (let d = Math.max(0, last - 120); d < last + 160; d += 12) { const q = along(p, cum, d), r = Math.hypot(q[0] - x, q[1] - y); if (r < bd) { bd = r; b = d; } } return b; };
const dirAt = (p, cum, d) => { const a = along(p, cum, d), b = along(p, cum, d + 40); return Math.atan2(b[1] - a[1], b[0] - a[0]) / D2R; };
/** core = { start(x, y, deg), fits(t), step(t, inp, dt), xy(t) -> { x, y, yaw, v, w, touch, impact } } */
export function drive(W, core, opt) {
  const r = rng(opt.seed || 1), P = W.pts, cum = lengths(P), len = cum[cum.length - 1], h0 = Math.atan2(P[1][1] - P[0][1], P[1][0] - P[0][0]) / D2R, c = Math.cos(h0 * D2R), s = Math.sin(h0 * D2R), pp = opt.mode === "pp";
  let off = pp ? 0 : (r() - 0.5) * 50, tilt = pp ? 0 : (r() - 0.5) * 11.5, t; for (let q = 0; q < 10; q++) { t = core.start(P[0][0] + c * 260 - s * off, P[0][1] + s * 260 + c * off, h0 + tilt); if (core.fits(t)) break; off *= 0.85; tilt *= 0.7; }
  const st = { ok: false, n: 0, touch: 0, stuck: 0, depth: 0, bumps: 0, v: 0, step: 0 }, hist = [], late = pp ? 0 : 16;
  let d = 200, key = 0, keyT = 0, thr = 1, thrT = 0, still = 0, rev = 0, revTurn = 0, ou = 0, was = 0, inp = { fwd: 0, turn: 0 };
  for (let k = 0; k < (opt.secs || 40) * 64; k++) {
    const a = { ...core.xy(t) }; hist.push(a); const o = hist[Math.max(0, hist.length - 1 - late)], v = Math.abs(o.v); d = nearest(P, cum, o.x, o.y, d);
    const g = along(P, cum, d + (pp ? clamp(0.7 * v, 150, 300) : clamp(v, 230, 420))); if (!pp) ou += (-ou * 1.2 + (r() - 0.5) * 26) * DT * 4;
    const err = wrap(Math.atan2(g[1] - o.y, g[0] - o.x) / D2R - o.yaw) + (pp ? 0 : ou - o.w * 0.2);
    if (pp) { const bend = Math.abs(wrap(dirAt(P, cum, d + clamp(v * 1.1, 120, 420)) - dirAt(P, cum, d))), f = Math.abs(err) > 40 ? 0 : bend > 40 ? 0.5 : bend > 15 ? 0.75 : 1; inp = { fwd: f, turn: clamp(err / 10, -1, 1), stop: f === 0 && v > 30 }; }
    else {
      keyT -= DT; if (keyT <= 0) { const n = Math.abs(err) > (key ? 3 : 8) ? Math.sign(err) : 0; if (n !== key) { key = n; keyT = 0.09; } } thrT -= DT;
      if (opt.mode === "human" && thrT <= 0) { const n = Math.abs(err) > 55 ? 0 : 1; if (n !== thr) { thr = n; thrT = 0.15; } } inp = { fwd: thr, turn: key };
      if (rev > 0) { rev -= DT; inp = { fwd: -1, turn: rev > 0.5 ? revTurn : 0 }; } else if (still > 0.7) { rev = 1.1; revTurn = key || (r() < 0.5 ? 1 : -1); still = 0; }
    }
    t = core.step(t, inp, DT); const b = core.xy(t); st.n++; st.v += Math.abs(b.v); if (b.touch) { st.touch++; if (!was) st.bumps++; } was = b.touch;
    const mv = Math.hypot(b.x - a.x, b.y - a.y); st.step = Math.max(st.step, mv); if (inp.fwd && mv / DT < 12 && Math.abs(b.w) < 5) { still += DT; if (Math.abs(still - 0.7) < DT / 2) st.stuck++; } else still = 0;
    if (k % 4 === 0) st.depth = Math.max(st.depth, trueDepth(W, b)); if (len - nearest(P, cum, b.x, b.y, d) < 230) { st.ok = true; break; }
  }
  st.secs = st.n * DT; return st;
}
export function many(W, core, mode, n = 40) {
  const a = []; for (let i = 0; i < n; i++) a.push(drive(W, core, { mode, seed: i * 7 + 3 })); const T = a.map((s) => s.secs).sort((x, y) => x - y);
  return { through: a.filter((s) => s.ok).length / n, secs: T[n >> 1], touch: a.reduce((q, s) => q + s.touch / s.n, 0) / n, clean: a.filter((s) => !s.bumps).length / n, stuck: a.filter((s) => s.stuck).length, depth: Math.max(...a.map((s) => s.depth)), step: Math.max(...a.map((s) => s.step)) };
}
