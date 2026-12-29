// ------------------------------------------------------------------ 11_grid: the baked ground of the tanks (docs/SCRIPT_PLAN.md section 12.3). No engine call
// clear = distance to the nearest SOLID thing (wall, house, cover, tree, rim), -64..191, on a 32 u lattice; height and surface on 64 u, and at drops (holes, trenches,
// banks, quays) the true ground on 16 u ("fine"): a drop does not stop a tank, it goes down it (docs/SCRIPT_TANK.md "Holes and drops"). Decoded once at the start.
function grBytes(text) {
  const n = text.length, pad = text[n - 2] === "=" ? 2 : text[n - 1] === "=" ? 1 : 0, out = new Uint8Array((n >> 2) * 3 - pad), A = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/", M = new Uint8Array(128);
  for (let i = 0; i < 64; i++) M[A.charCodeAt(i)] = i;
  for (let i = 0, k = 0; i < n; i += 4) {
    const v = (M[text.charCodeAt(i)] << 18) | (M[text.charCodeAt(i + 1)] << 12) | (M[text.charCodeAt(i + 2)] << 6) | M[text.charCodeAt(i + 3)];
    out[k++] = v >> 16; if (k < out.length) out[k++] = (v >> 8) & 255; if (k < out.length) out[k++] = v & 255;
  }
  return out;
}
/** @returns {any} */
function grLoad(G) {
  if (!G || !G.clear || !G.height || !G.surf) return null;
  const c = grBytes(G.clear.data), hb = grBytes(G.height.data), h = new Float32Array(hb.length >> 1), s = new Uint8Array(G.surf.data.length);
  for (let i = 0; i < h.length; i++) h[i] = G.height.base + (hb[2 * i] | (hb[2 * i + 1] << 8)) * G.height.step;
  for (let i = 0; i < s.length; i++) s[i] = G.surf.data.charCodeAt(i) - 48;
  if (c.length !== G.clear.nx * G.clear.ny || h.length !== G.height.nx * G.height.ny || s.length !== h.length || G.surf.nx !== G.height.nx || G.surf.x0 !== G.height.x0 || G.surf.y0 !== G.height.y0) return null;      // height and surface share one lattice
  return { c, h, s, p: grLoadFine(G.fine, h.length) };
}
// 30 bytes a cell: u16 cell, u16 lowest height, u8 step, 25 x u8. p.at[cell of the 64 u lattice] = where its 25 heights begin in p.h, -1 = none
function grLoadFine(F, cells) {
  const b = F && F.n ? grBytes(F.data) : new Uint8Array(0), n = Math.floor(b.length / 30), at = new Int32Array(cells).fill(-1), h = new Float32Array(n * 25);
  for (let k = 0, q = 0; k < n; k++, q += 30) { const c = b[q] | (b[q + 1] << 8), lo = (b[q + 2] | (b[q + 3] << 8)) / 4 - 4096, st = b[q + 4] / 4; if (c >= cells) continue; at[c] = k * 25; for (let i = 0; i < 25; i++) h[k * 25 + i] = lo + b[q + 5 + i] * st; }
  return { at, h, n };
}
const grG = LAYOUT.grid || null, grD = grLoad(grG), grOk = !!grD;
const grC = grOk ? grD.c : new Uint8Array(0), grCx = grOk ? grG.clear.x0 : 0, grCy = grOk ? grG.clear.y0 : 0, grCk = grOk ? 1 / grG.clear.cell : 1, grCn = grOk ? grG.clear.nx : 0, grCm = grOk ? grG.clear.ny - 1 : 0;
const grH = grOk ? grD.h : new Float32Array(0), grHx = grOk ? grG.height.x0 : 0, grHy = grOk ? grG.height.y0 : 0, grHk = grOk ? 1 / grG.height.cell : 1, grHn = grOk ? grG.height.nx : 0, grHm = grOk ? grG.height.ny - 1 : 0;
const grS = grOk ? grD.s : new Uint8Array(0), grP = grOk ? grD.p.at : new Int32Array(0), grPh = grOk ? grD.p.h : new Float32Array(0), grFine = grOk ? grD.p.n : 0;
/** @type {((x: number, y: number, c: number) => number) | null} */ let grHole = null;      // a wall section that breaks stands in a hole of this ground (48_break sets it)
function grClear(x, y) {
  let u = (x - grCx) * grCk, v = (y - grCy) * grCk; const i = Math.floor(u), j = Math.floor(v);
  if (!(i >= 0 && j >= 0 && i < grCn - 1 && j < grCm)) return -64;
  u -= i; v -= j; const k = j * grCn + i, q = k + grCn, a = grC[k], b = grC[q];
  const lo = a + (grC[k + 1] - a) * u; const f = lo + (b + (grC[q + 1] - b) * u - lo) * v - 64; return grHole ? grHole(x, y, f) : f;
}
function grHeight(x, y) {        // NaN outside
  let u = (x - grHx) * grHk, v = (y - grHy) * grHk; const i = Math.floor(u), j = Math.floor(v);
  if (!(i >= 0 && j >= 0 && i < grHn - 1 && j < grHm)) return NaN;
  u -= i; v -= j; const k = j * grHn + i;
  if (grFine) { let p = grP[k]; if (p >= 0) { u *= 4; v *= 4; const m = u | 0, n = v | 0; u -= m; v -= n; p += n * 5 + m; const c = grPh[p], d = grPh[p + 5], e = c + (grPh[p + 1] - c) * u; return e + (d + (grPh[p + 6] - d) * u - e) * v; } }
  const q = k + grHn, a = grH[k], b = grH[q];
  const lo = a + (grH[k + 1] - a) * u; return lo + (b + (grH[q + 1] - b) * u - lo) * v;
}
// the height when all the ground within a hull's reach (131 u) has the same one, else NaN. Found once for each cell a tank comes to
const grF = new Uint8Array(grH.length);
function grFlat(x, y) {
  const i = Math.floor((x - grHx) * grHk), j = Math.floor((y - grHy) * grHk); if (!(i >= 3 && j >= 3 && i < grHn - 4 && j < grHm - 3)) return NaN;
  const k = j * grHn + i, h = grH[k]; let f = grF[k];
  if (!f) { f = 1; for (let b = -3; b < 5 && f === 1; b++) for (let a = k + b * grHn - 3, e = a + 8; a < e; a++) if (grH[a] !== h || grP[a] >= 0) { f = 2; break; } grF[k] = f; }
  return f === 1 ? h : NaN;
}
// is there a drop or a face too steep to climb within a hull's reach of this 64 u cell? Only there the tank asks whether it still rests on its tracks. Found once a cell
const grR = new Uint8Array(grH.length), GR_STEEP = 38;
const grCliff = (k) => grP[k] >= 0 || Math.abs(grH[k + 1] - grH[k]) > GR_STEEP || Math.abs(grH[k + grHn] - grH[k]) > GR_STEEP || Math.abs(grH[k + grHn + 1] - grH[k + 1]) > GR_STEEP || Math.abs(grH[k + grHn + 1] - grH[k + grHn]) > GR_STEEP;
function grRough(x, y) {
  const i = Math.floor((x - grHx) * grHk), j = Math.floor((y - grHy) * grHk); if (!(i >= 0 && j >= 0 && i < grHn - 1 && j < grHm)) return false;
  const k = j * grHn + i; let f = grR[k];
  if (!f) { f = 1; for (let b = Math.max(0, j - 3), be = Math.min(grHm - 1, j + 3); b <= be && f === 1; b++) for (let a = Math.max(0, i - 3), ae = Math.min(grHn - 2, i + 3); a <= ae; a++) if (grCliff(b * grHn + a)) { f = 2; break; } grR[k] = f; }
  return f === 2;
}
// the box round the steps of a patch (more than GR_STEP u from one point to the next), in quarters of the cell: x0, x1, y0, y1 in 3 bits each, 0 = none, -1 = not looked at yet
const GR_STEP = 20, grPb = new Int32Array(grFine).fill(-1);
function grSteps(p) {
  let a0 = 9, a1 = -1, b0 = 9, b1 = -1; for (let b = 0; b < 5; b++) for (let a = 0; a < 5; a++) { const q = p + b * 5 + a, h = grPh[q], r = a < 4 && Math.abs(grPh[q + 1] - h) > GR_STEP, s = b < 4 && Math.abs(grPh[q + 5] - h) > GR_STEP; if (!r && !s) continue; a0 = Math.min(a0, a); b0 = Math.min(b0, b); a1 = Math.max(a1, r ? a + 1 : a); b1 = Math.max(b1, s ? b + 1 : b); }
  return a1 < 0 ? 0 : 4096 | a0 | (a1 << 3) | (b0 << 6) | (b1 << 9);
}
// clear, but a drop counts as well: for whoever must not go there (the bot driver, the empty tank that is set free)
function grSafe(x, y) {
  let c = grClear(x, y); if (c <= 0) return c; const u = (x - grHx) * grHk, v = (y - grHy) * grHk, i = Math.floor(u), j = Math.floor(v);
  for (let b = j - 2; b <= j + 2; b++) for (let a = i - 2; a <= i + 2; a++) {
    if (!(a >= 0 && b >= 0 && a < grHn - 1 && b < grHm) || !grCliff(b * grHn + a)) continue;
    const p = grP[b * grHn + a]; let x0 = a, x1 = a + 1, y0 = b, y1 = b + 1; if (p >= 0) { const k = p / 25; let m = grPb[k]; if (m < 0) m = grPb[k] = grSteps(p); if (!m) continue; x0 = a + (m & 7) / 4; x1 = a + ((m >> 3) & 7) / 4; y0 = b + ((m >> 6) & 7) / 4; y1 = b + ((m >> 9) & 7) / 4; }
    const dx = Math.max(x0 - u, u - x1, 0), dy = Math.max(y0 - v, v - y1, 0), d = Math.sqrt(dx * dx + dy * dy) / grHk; if (d < c) c = d;
  }
  return c;
}
// ------------------------------------------------------------------ ground a tank does not come out of: basins, cellars, a river between two quays, a wide pit
// Found once a map, backwards from the tanks' pads over the nodes of `clear` where a hull has room: which node leads to one that leads home? Down goes any way, up a step or a slope it climbs
// (CONFIG.TANK.FALL.OUT), across a gap it bridges. Some nodes a tick, so no tick is long. Where a tank drove out all the same (grGotOut) the ground is good from then on, and all that leads there
const grNk = new Uint8Array(grC.length), grNz = new Float32Array(grC.length).fill(NaN), GR_WAYS = [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]];
/** @type {number[]} */ let grNq = []; let grNi = 0, grNon = false;
const grNeed = () => 63 + CONFIG.TANK.BOX.W / 2 + CONFIG.TANK.DRIVE.SKIN;      // as `clear` has it in its bytes, a unit less
/** the four nodes round a place that have room for a hull */
function grNodes(x, y) {
  const i = Math.floor((x - grCx) * grCk), j = Math.floor((y - grCy) * grCk), L = /** @type {number[]} */ ([]); if (!(i >= 0 && j >= 0 && i < grCn - 1 && j < grCm)) return L;
  const k = j * grCn + i, m = grNeed(); for (const q of [k, k + 1, k + grCn, k + grCn + 1]) if (grC[q] >= m) L.push(q); return L;
}
function grHomeSeed(x, y) { for (const k of grNodes(x, y)) if (!grNk[k]) { grNk[k] = 1; grNq.push(k); grNon = true; } }
const grNodeZ = (k) => { let z = grNz[k]; if (z !== z) { const i = k % grCn; z = grNz[k] = grHeight(grCx + i / grCk, grCy + (k - i) / grCn / grCk); } return z; };
/** up to n nodes more. True when all is known */
function grHomeRun(n) {
  const [STEP, SLOPE, BANK, GAP] = CONFIG.TANK.FALL.OUT, m = grNeed(), cell = 1 / grCk;
  for (; n > 0 && grNi < grNq.length; n--) {
    const k = grNq[grNi++], i = k % grCn, j = (k - i) / grCn, rough = grRough(grCx + i * cell, grCy + j * cell), za = rough ? grNodeZ(k) : 0;
    for (const [dx, dy] of GR_WAYS) {
      const d = dy * grCn + dx, len = dx && dy ? cell * Math.SQRT2 : cell, room = (s) => { const a = i - dx * s, b = j - dy * s; return a >= 0 && b >= 0 && a < grCn && b <= grCm && grC[k - d * s] >= m; };
      if (!room(1)) continue; const b = k - d; let up = true; if (rough) { const z = grNodeZ(b); for (let s = 1; s <= 4 && up && (s === 1 || room(1 - s)); s++) up = !(grNodeZ(b + d * s) - z > Math.max(STEP, SLOPE * len * s)); }      // no step and no slope before it that is too much
      if (up) { if (!grNk[b]) { grNk[b] = 1; grNq.push(b); } continue; }
      let top = grNodeZ(b); for (let s = 2; s * len <= GAP && room(s); s++) { const q = k - d * s, z = grNodeZ(q); if (za - z <= BANK && top - z <= BANK && !grNk[q]) { grNk[q] = 1; grNq.push(q); } top = Math.max(top, z); }      // a trench before it: from its other bank
    }
  }
  if (grNi < grNq.length) return false; if (grNi) { grNq = []; grNi = 0; } return true;
}
/** does a hull with its middle here, down on the ground, get home no more? */
function grCut(x, y) { if (!grNon || grNq.length) return false; const L = grNodes(x, y); for (const k of L) if (grNk[k]) return false; return L.length > 0; }
/** a tank came out of such ground by itself, along these places */
function grGotOut(way) { for (const [x, y] of way) grHomeSeed(x, y); }
/** a man's box here stands on one piece of ground: no drop or face within m u */
function grEven(x, y, m) {
  for (let k = 0; k < 4; k++) { const i = Math.floor((x + (k & 1 ? m : -m) - grHx) * grHk), j = Math.floor((y + (k & 2 ? m : -m) - grHy) * grHk); if (i >= 0 && j >= 0 && i < grHn && j <= grHm && grP[j * grHn + i] >= 0) return false; }
  return true;
}
// 0 field, 1 street, 2 road, 3 yard, 4 water, 5 no-go, 6 deep water a tank wades through: the nearest point of the lattice
function grSurf(x, y) {
  const i = Math.round((x - grHx) * grHk), j = Math.round((y - grHy) * grHk);
  return i >= 0 && j >= 0 && i < grHn && j <= grHm ? grS[j * grHn + i] : 5;
}
function grTankFree(x, y) { return grClear(x, y) >= CONFIG.TANK.BOX.W / 2 + CONFIG.TANK.DRIVE.SKIN; }      // room for the hull's width, whatever way it stands
