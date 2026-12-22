// ------------------------------------------------------------------ 11_grid: the baked ground of the tanks (docs/SCRIPT_PLAN.md section 12.3). No engine call
// clear = distance to the nearest edge a tank may not cross, -64..191, on a 32 u lattice; height and surface on 64 u. Decoded once at the start.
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
  return { c, h, s };
}
const grG = LAYOUT.grid || null, grD = grLoad(grG), grOk = !!grD;
const grC = grOk ? grD.c : new Uint8Array(0), grCx = grOk ? grG.clear.x0 : 0, grCy = grOk ? grG.clear.y0 : 0, grCk = grOk ? 1 / grG.clear.cell : 1, grCn = grOk ? grG.clear.nx : 0, grCm = grOk ? grG.clear.ny - 1 : 0;
const grH = grOk ? grD.h : new Float32Array(0), grHx = grOk ? grG.height.x0 : 0, grHy = grOk ? grG.height.y0 : 0, grHk = grOk ? 1 / grG.height.cell : 1, grHn = grOk ? grG.height.nx : 0, grHm = grOk ? grG.height.ny - 1 : 0;
const grS = grOk ? grD.s : new Uint8Array(0);
function grClear(x, y) {
  let u = (x - grCx) * grCk, v = (y - grCy) * grCk; const i = Math.floor(u), j = Math.floor(v);
  if (!(i >= 0 && j >= 0 && i < grCn - 1 && j < grCm)) return -64;
  u -= i; v -= j; const k = j * grCn + i, q = k + grCn, a = grC[k], b = grC[q];
  const lo = a + (grC[k + 1] - a) * u; return lo + (b + (grC[q + 1] - b) * u - lo) * v - 64;
}
function grHeight(x, y) {        // NaN outside
  let u = (x - grHx) * grHk, v = (y - grHy) * grHk; const i = Math.floor(u), j = Math.floor(v);
  if (!(i >= 0 && j >= 0 && i < grHn - 1 && j < grHm)) return NaN;
  u -= i; v -= j; const k = j * grHn + i, q = k + grHn, a = grH[k], b = grH[q];
  const lo = a + (grH[k + 1] - a) * u; return lo + (b + (grH[q + 1] - b) * u - lo) * v;
}
// the height when all the ground within a hull's reach (131 u) has the same one, else NaN. Found once for each cell a tank comes to
const grF = new Uint8Array(grH.length);
function grFlat(x, y) {
  const i = Math.floor((x - grHx) * grHk), j = Math.floor((y - grHy) * grHk); if (!(i >= 3 && j >= 3 && i < grHn - 4 && j < grHm - 3)) return NaN;
  const k = j * grHn + i, h = grH[k]; let f = grF[k];
  if (!f) { f = 1; for (let b = -3; b < 5 && f === 1; b++) for (let a = k + b * grHn - 3, e = a + 8; a < e; a++) if (grH[a] !== h) { f = 2; break; } grF[k] = f; }
  return f === 1 ? h : NaN;
}
// 0 field, 1 street, 2 road, 3 yard, 4 water, 5 no-go: the nearest point of the lattice
function grSurf(x, y) {
  const i = Math.round((x - grHx) * grHk), j = Math.round((y - grHy) * grHk);
  return i >= 0 && j >= 0 && i < grHn && j <= grHm ? grS[j * grHn + i] : 5;
}
function grTankFree(x, y) { return grClear(x, y) >= CONFIG.TANK.BOX.W / 2 + CONFIG.TANK.DRIVE.SKIN; }      // room for the hull's width, whatever way it stands
