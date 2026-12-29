// ------------------------------------------------------------------ 48_break: wall sections that shells, rockets, mines and tanks open, and props that a blast or a machine breaks
// tools/gen/breaks.py puts them into the map. Walls: cf_brw_01 .. (cracked, solid, CS2 itself cannot break them), their rubble cf_brh_01 .. waits under the ground. LAYOUT.breach has place, yaw and size of each.
// The tanks' ground (LAYOUT.grid) has the hole already: while a section stands, brkClear() puts it back (grClear asks). A tank at speed goes through and loses some; one that stands against it pushes it over in PUSH s; a motorbike does stop.
// Props: cf_brk_001 ..: CS2's bullets break them by themselves. They join the panes of 44_glass, so a round of ours flies through and breaks them, and a blast takes those near it.
// Whole again at every round start only (CS2 makes its entities anew, and men are set back to their spawns in the same moment); within a round an open one stays open. Rifles and hand grenades do nothing. Same for both sides.
// NEED damage opens a wall. HIT = what each thing does within NEAR u of its face, less further out, nothing past the blast's edge
const BR = { NEED: 100, NEAR: 36, HIT: { tankshell: 100, rocket: 100, mine: 100, g105: 100, crash: 100, g40: 34 }, HEAP_UP: 70, RAM: { V: 45, KEEP: 0.55, AHEAD: 14, PUSH: 1.5 }, PROPS: 260, CRUSH: { V: 50, EVERY: 6 }, CELL: 256, ROOM: 191 };
/** @type {{ i: number, x: number, y: number, z: number, c: number, s: number, hl: number, ht: number, h: number, hp: number, up: boolean, ent: any, heap: any, home: any }[]} */
const brkWalls = [];
/** @type {Map<number, any[]>} */
const brkCells = new Map();
/** @type {any[]} */
const brkProps = [];
const brkKey = (x, y) => (Math.floor(x / BR.CELL) + 64) * 128 + Math.floor(y / BR.CELL) + 64;
// from a point to the face of a section (plan), below 0 inside
function brkDist(w, x, y) {
  const dx = x - w.x, dy = y - w.y, u = Math.abs(dx * w.c + dy * w.s) - w.hl, v = Math.abs(dy * w.c - dx * w.s) - w.ht;
  return u > 0 && v > 0 ? Math.sqrt(u * u + v * v) : Math.max(u, v);
}
function brkClear(x, y, c) {
  const L = brkCells.get(brkKey(x, y)); if (!L) return c;
  for (const w of L) if (w.up) { const d = brkDist(w, x, y); if (d < c) c = d; }
  return c;
}
function brkOpen(w, by) {
  if (!w.up) return; w.up = false; bump("wallsOpened"); const at = v3(w.x, w.y, w.z + 46);
  if (live(w.ent)) fireEnt(w.ent, "Break");
  if (live(w.heap) && w.home) { try { w.heap.Teleport({ position: v3(w.home.x, w.home.y, w.home.z + BR.HEAP_UP) }); } catch (e) {} }
  if (by === "tank") { fxBoom(at); sndAt("boomat", at); }           // a shell or a rocket has its own burst
}
function brkBlast(o) {
  const hit = BR.HIT[o.src]; if (!hit) return; const r1 = Math.max(o.r1 || 0, BR.NEAR + 1);
  for (const w of brkWalls) {
    if (!w.up || o.pos.z < w.z - 60 || o.pos.z > w.z + w.h + 90) continue; const d = Math.max(0, brkDist(w, o.pos.x, o.pos.y)); if (d >= r1) continue;
    w.hp -= d <= BR.NEAR ? hit : hit * 0.6 * (1 - (d - BR.NEAR) / (r1 - BR.NEAR)); if (w.hp <= 0) brkOpen(w, o.src);
  }
}
// the hull (half length a, half width b, turned by c, s) against a section, in plan: no axis of the two boxes parts them
function brkTouch(w, x, y, c, s, a, b) {
  const dx = w.x - x, dy = w.y - y, k = Math.abs(c * w.c + s * w.s), q = Math.abs(c * w.s - s * w.c);
  return Math.abs(dx * c + dy * s) <= a + w.hl * k + w.ht * q && Math.abs(dy * c - dx * s) <= b + w.hl * q + w.ht * k && Math.abs(dx * w.c + dy * w.s) <= w.hl + a * k + b * q && Math.abs(dy * w.c - dx * w.s) <= w.ht + a * q + b * k;
}
function brkRam() {
  const B = CONFIG.TANK.BOX;
  for (const v of tkAll) {
    if (!vehAlive(v) || !vehCrew(v)) continue; const S = v.data.S, ram = Math.abs(S.v) >= BR.RAM.V, way = v.data.fwd || 0; if (!ram && !way) { v.data.wallPush = 0; continue; }
    const L = brkCells.get(brkKey(S.x, S.y)); if (!L) continue; const a = (BR.RAM.AHEAD + Math.abs(S.v) * 0.12) / 2, k = (ram ? S.v : way) < 0 ? -a : a, r = S.yaw * Math.PI / 180, c = Math.cos(r), s = Math.sin(r);
    const w = L.find((q) => q.up && Math.abs(S.z - q.z) < 90 && brkTouch(q, S.x + c * k, S.y + s * k, c, s, B.L / 2 + a, B.W / 2)); if (!w) { v.data.wallPush = 0; continue; }
    if (!ram) { v.data.wallPush = (v.data.wallPush || 0) + 1 / 64; if (v.data.wallPush < BR.RAM.PUSH) continue; }      // it stands against the wall and pushes: that takes a moment
    v.data.wallPush = 0; brkOpen(w, "tank"); if (ram) S.v *= BR.RAM.KEEP; bump("wallsRammed");
  }
}
// what lies in the way of a machine that moves
function brkCrush() {
  for (const v of vehs) {
    if ((v.kind !== "tank" && v.kind !== "bike") || !vehAlive(v) || !vehCrew(v)) continue; const S = v.data.S; if (!S || Math.abs(S.v || 0) < BR.CRUSH.V) continue;
    const a = v.kind === "tank" ? CONFIG.TANK.BOX.L / 2 + 12 : 62, b = v.kind === "tank" ? CONFIG.TANK.BOX.W / 2 + 6 : 22, r = S.yaw * Math.PI / 180, c = Math.cos(r), s = Math.sin(r);
    for (const g of brkProps) { if (g.gone) continue; const dx = g.pos.x - S.x, dy = g.pos.y - S.y; if (Math.abs(dx) > 220 || Math.abs(dy) > 220 || Math.abs(g.pos.z - S.z) > 60) continue; if (Math.abs(dx * c + dy * s) < a && Math.abs(dy * c - dx * s) < b) { glBreak(g); bump("propsCrushed"); } }
  }
}
mod({
  name: "break", order: 13,                      // after glass: its lists are emptied there
  load() {
    brkWalls.length = 0; brkCells.clear(); brkProps.length = 0; grHole = (LAYOUT.breach || []).length ? brkClear : null; let i = 0;
    for (const q of LAYOUT.breach || []) {
      i++; const n = (i < 10 ? "0" : "") + i, e = ent("cf_brw_" + n), h = ent("cf_brh_" + n), r = q[3] * Math.PI / 180;
      /** @type {any} */ const w = { i, x: q[0], y: q[1], z: q[2], c: Math.cos(r), s: Math.sin(r), hl: q[4] / 2, ht: q[5] / 2, h: q[6], hp: BR.NEED, up: !!live(e), ent: e, heap: h, home: null };
      try { if (h) { w.home = h.GetAbsOrigin(); if (w.home.z > w.z - BR.HEAP_UP / 2) w.home = v3(w.home.x, w.home.y, w.home.z - BR.HEAP_UP); } } catch (err) {}
      brkWalls.push(w); const R = w.hl + BR.ROOM;
      for (let a = Math.floor((w.x - R) / BR.CELL); a <= Math.floor((w.x + R) / BR.CELL); a++) for (let b = Math.floor((w.y - R) / BR.CELL); b <= Math.floor((w.y + R) / BR.CELL); b++) {
        const k = (a + 64) * 128 + b + 64, L = brkCells.get(k); if (L) L.push(w); else brkCells.set(k, [w]);
      }
    }
    for (let k = 1, miss = 0; k <= BR.PROPS && miss < 90; k++) {           // after a script reload some are broken and gone: not the end of the row
      const name = "cf_brk_" + String(k).padStart(3, "0"), e = live(ent(name)); if (!e) { miss++; continue; } miss = 0;
      try { const g = { name, ent: e, pos: e.GetAbsOrigin(), gone: false, prop: true }; glPanes.push(g); glBy.set(name, g); brkProps.push(g); } catch (err) {}
    }
  },
  tick() { if (brkWalls.length) brkRam(); if (brkProps.length && TICK % BR.CRUSH.EVERY === 2) brkCrush(); },
  counts() { return { walls: brkWalls.filter((w) => w.up).length, breakProps: brkProps.length }; },
});
