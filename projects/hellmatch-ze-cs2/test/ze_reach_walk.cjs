// An independent walk check for Hellmatch ZE spawns (16 Dec 2026, skink52: "demons spawn in the arena but on the other side of
// walls that aren't accessible yet"). Not the game's own sector graph (buildNav / ZeArena.reachToHumans): an 8-unit grid
// flood fill over the level as it stands this tic, from a spawn point towards the live humans of the arena, done the way
// Doom moves a body (P_CheckPosition, radius 12 here on an 8-unit grid: a gap of 32 (a player's width) still passes):
//   a cell is standable when its box touches no one-sided line and no blocking line (ML_BLOCKING, which every line a ZE
//   block shuts gets; for AI also ML_BLOCKMONSTERS); its floor is the highest floor under the box, its ceiling the lowest
//   ceiling (so a body walks over a pit narrower than itself, and can't squeeze through a gap narrower than itself);
//   at least 56 of headroom; a step to the next cell at most 24 up (MAXSTEP; any drop is fine; floating AI: any)
//   a manual door (the back sector of a press-E door line, specials 1 26-28 31-34 117 118: zombies and monsters open those,
//   keys are removed in every ZE sidecar) counts as open to Doom's door top (lowest surrounding ceiling - 4); a remote
//   door, lift or floor counts as it stands now (a door already opening: at its top); a perpetual lift at whichever end
//   of its travel fits; teleport lines (39 97, and 125 126 for monsters) crossed from the front lead to their landing.
// Used by test/ze_spawn_reach.cjs (every level, every stage) and test/scenarios/ze_spawn_reach.mjs (the mock).
'use strict';
const G = 8, R = 12, MAXSTEP = 24, HEAD = 56;
const DOORS = new Set([1, 26, 27, 28, 31, 32, 33, 34, 117, 118]);
const ML_BLOCKING = 1, ML_BLOCKMONSTERS = 2;
const SAMPLES = [[0, 0], [R, 0], [-R, 0], [0, R], [0, -R], [R, R], [R, -R], [-R, R], [-R, -R]];

// Doom's side test (0 = front = right of v1->v2)
function side(x, y, l) {
  const right = (y - l.y1) * l.dx, left = l.dy * (x - l.x1);
  return right < left ? 0 : 1;
}
// does segment a->b cross line l (touching counts)
function crosses(ax, ay, bx, by, l) {
  const d1 = l.dx * (ay - l.y1) - l.dy * (ax - l.x1), d2 = l.dx * (by - l.y1) - l.dy * (bx - l.x1);
  if ((d1 > 0 && d2 > 0) || (d1 < 0 && d2 < 0) || (d1 === 0 && d2 === 0)) return false;
  const ex = bx - ax, ey = by - ay;
  const e1 = ex * (l.y1 - ay) - ey * (l.x1 - ax), e2 = ex * (l.y2 - ay) - ey * (l.x2 - ax);
  return !((e1 > 0 && e2 > 0) || (e1 < 0 && e2 < 0));
}
// does line l touch the axis-aligned box (x1..x2, y1..y2)?
function lineInBox(l, x1, y1, x2, y2) {
  if (Math.max(l.x1, l.x2) < x1 || Math.min(l.x1, l.x2) > x2 || Math.max(l.y1, l.y2) < y1 || Math.min(l.y1, l.y2) > y2) return false;
  const inside = (x, y) => x >= x1 && x <= x2 && y >= y1 && y <= y2;
  if (inside(l.x1, l.y1) || inside(l.x2, l.y2)) return true;
  const e = [[x1, y1, x2, y1], [x2, y1, x2, y2], [x2, y2, x1, y2], [x1, y2, x1, y1]];
  return e.some(([ax, ay, bx, by]) => crosses(ax, ay, bx, by, l));
}

class ReachWalk {
  constructor(level) {
    this.L = level;
    let x1 = Infinity, y1 = Infinity, x2 = -Infinity, y2 = -Infinity;
    for (const l of level.lines) { x1 = Math.min(x1, l.x1, l.x2); y1 = Math.min(y1, l.y1, l.y2); x2 = Math.max(x2, l.x1, l.x2); y2 = Math.max(y2, l.y1, l.y2); }
    this.x0 = Math.floor(x1 / G) * G - G; this.y0 = Math.floor(y1 / G) * G - G;
    this.w = Math.ceil((x2 - this.x0) / G) + 2; this.h = Math.ceil((y2 - this.y0) / G) + 2;
    // line buckets, 128 units
    this.B = 128; this.bw = Math.ceil(this.w * G / this.B) + 1; this.bh = Math.ceil(this.h * G / this.B) + 1;
    this.buckets = Array.from({ length: this.bw * this.bh }, () => []);
    for (const l of level.lines) {
      const bx0 = Math.floor((Math.min(l.x1, l.x2) - this.x0) / this.B), bx1 = Math.floor((Math.max(l.x1, l.x2) - this.x0) / this.B);
      const by0 = Math.floor((Math.min(l.y1, l.y2) - this.y0) / this.B), by1 = Math.floor((Math.max(l.y1, l.y2) - this.y0) / this.B);
      for (let by = by0; by <= by1; by++) for (let bx = bx0; bx <= bx1; bx++) this.buckets[by * this.bw + bx].push(l);
    }
    // per cell (map geometry only): the centre's sector, the sectors under its box, the lines its box touches (null: a
    // one-sided line, never standable). Manual doors and blocking flags are looked at per snapshot (a ZE block sets
    // ML_BLOCKING and takes a door line's special away while it holds)
    const n = this.w * this.h;
    this.cellSec = new Int32Array(n);
    this.cellSecs = new Array(n);
    this.cellLines = new Array(n);
    for (let j = 0; j < this.h; j++) for (let i = 0; i < this.w; i++) {
      const c = j * this.w + i, x = this.x0 + i * G + G / 2, y = this.y0 + j * G + G / 2;
      this.cellSec[c] = level.sectorAt(x, y).id;
      const ls = this.linesNear(x - R, y - R, x + R, y + R).filter((l) => lineInBox(l, x - R, y - R, x + R, y + R));
      if (ls.some((l) => !l.backsector || !l.frontsector)) { this.cellLines[c] = null; continue; }
      this.cellLines[c] = ls;
      const secs = new Set();
      for (const [dx, dy] of SAMPLES) secs.add(level.sectorAt(x + dx, y + dy).id);
      this.cellSecs[c] = Array.from(secs);
    }
    this.seen = new Int32Array(n); this.stamp = 0;
    this.goal = new Int32Array(n); this.gstamp = 0;
    this.cstamp = new Int32Array(n); this.cfl = new Float64Array(n); this.cfh = new Float64Array(n); this.cce = new Float64Array(n); this.cok = new Uint8Array(n);
    this.snap = 0;
  }
  linesNear(x1, y1, x2, y2) {
    const B = this.B, out = new Set();
    const bx0 = Math.max(0, Math.floor((x1 - this.x0) / B)), bx1 = Math.min(this.bw - 1, Math.floor((x2 - this.x0) / B));
    const by0 = Math.max(0, Math.floor((y1 - this.y0) / B)), by1 = Math.min(this.bh - 1, Math.floor((y2 - this.y0) / B));
    for (let yy = by0; yy <= by1; yy++) for (let xx = bx0; xx <= bx1; xx++) for (const l of this.buckets[yy * this.bw + xx]) out.add(l);
    return Array.from(out);
  }

  // heights of every sector as the level stands now (arena: for its activeplats)
  snapshot(arena, monster) {
    const L = this.L, n = L.sectors.length;
    const lo = new Float64Array(n), hi = new Float64Array(n), ce = new Float64Array(n);
    for (const s of L.sectors) { lo[s.id] = hi[s.id] = s.floorheight; ce[s.id] = s.ceilingheight; }
    for (const s of L.sectors) {
      const d = s.specialdata;
      if (d && !d.removed && d.kind === 'door' && d.direction === 1) ce[s.id] = Math.max(ce[s.id], d.topheight);
      // (no specials on the door line now, e.g. a ZE block holds it: not a manual door while blocked)
      if (s.lines.some((l) => DOORS.has(l.special) && l.backsector === s)) {
        let low = Infinity;
        for (const l of s.lines) { const o = l.frontsector === s ? l.backsector : l.frontsector; if (o && o !== s) low = Math.min(low, o.ceilingheight); }
        if (low !== Infinity) ce[s.id] = Math.max(ce[s.id], low - 4);
      }
    }
    if (arena && arena.activeplats) for (const p of arena.activeplats) if (p.type === 'perpetualRaise' && p.status !== 'in_stasis' && !p.removed) { lo[p.sector.id] = p.low; hi[p.sector.id] = p.high; }
    this.snap++;
    return { lo, hi, ce, monster: !!monster, id: this.snap };
  }
  // a cell's standing now: cok (standable), cfl / cfh (floor, low and high for a perpetual lift), cce (ceiling)
  cell(S, c) {
    if (this.cstamp[c] === S.id) return this.cok[c];
    this.cstamp[c] = S.id;
    let ok = 0;
    const ls = this.cellLines[c];
    if (ls && !ls.some((l) => (l.flags & ML_BLOCKING) || (S.monster && (l.flags & ML_BLOCKMONSTERS)))) {
      let fl = -Infinity, fh = -Infinity, ce = Infinity;
      for (const s of this.cellSecs[c]) { fl = Math.max(fl, S.lo[s]); fh = Math.max(fh, S.hi[s]); ce = Math.min(ce, S.ce[s]); }
      this.cfl[c] = fl; this.cfh[c] = fh; this.cce[c] = ce;
      ok = ce - fl >= HEAD ? 1 : 0;
    }
    this.cok[c] = ok;
    return ok;
  }
  // from standable cell a to standable cell b (neighbours): at most MAXSTEP up, and room under b's ceiling from where the
  // body is (Doom: the ceiling ahead at least a body's height over the floor it stands on)
  step(a, b, float) {
    if (!float && this.cfl[b] - this.cfh[a] > MAXSTEP) return false;
    return this.cce[b] - Math.max(this.cfl[a], this.cfl[b]) >= HEAD;
  }
  // a straight walk crosses no one-sided or blocking line
  clear(S, ax, ay, bx, by) {
    for (const l of this.linesNear(Math.min(ax, bx), Math.min(ay, by), Math.max(ax, bx), Math.max(ay, by))) {
      if (!crosses(ax, ay, bx, by, l)) continue;
      if (!l.backsector || !l.frontsector || (l.flags & ML_BLOCKING) || (S.monster && (l.flags & ML_BLOCKMONSTERS))) return false;
    }
    return true;
  }
  teleports(ax, ay, bx, by, monster) {
    const out = [];
    for (const l of this.linesNear(Math.min(ax, bx), Math.min(ay, by), Math.max(ax, bx), Math.max(ay, by))) {
      const sp = l.special;
      if (!(sp === 39 || sp === 97 || (monster && (sp === 125 || sp === 126)))) continue;
      if (!crosses(ax, ay, bx, by, l) || side(ax, ay, l) !== 0) continue;
      for (const t of this.L.things) if (t[3] === 14 && this.L.sectorAt(t[0], t[1]).tag === l.tag) { out.push(t); break; }
    }
    return out;
  }
  // is (x, y) really inside the sector the BSP puts it in (even-odd over the sector's own boundary lines)? A point out in the
  // void behind an outer wall still gets a sector from the BSP
  inSector(x, y) {
    const sec = this.L.sectorAt(x, y);
    let odd = false;
    for (const l of sec.lines) {
      if (l.frontsector === l.backsector) continue;
      if ((l.y1 > y) === (l.y2 > y)) continue;
      const xi = l.x1 + (y - l.y1) * (l.x2 - l.x1) / (l.y2 - l.y1);
      if (xi > x) odd = !odd;
    }
    return odd;
  }
  cellOf(x, y) { return { i: Math.floor((x - this.x0) / G), j: Math.floor((y - this.y0) / G) }; }
  centre(c) { return { x: this.x0 + (c % this.w) * G + G / 2, y: this.y0 + Math.floor(c / this.w) * G + G / 2 }; }
  // standable cells around a point that a straight walk joins to it (3x3, else 5x5, else 7x7)
  // all: every ring up to 4 cells (32 units: a zombie that close to a human has reached it)
  near(S, x, y, all) {
    const { i, j } = this.cellOf(x, y);
    if (all) { const out = []; for (let dj = -4; dj <= 4; dj++) for (let di = -4; di <= 4; di++) { const ci = i + di, cj = j + dj; if (ci < 0 || cj < 0 || ci >= this.w || cj >= this.h) continue; const c = cj * this.w + ci, p = this.centre(c); if (this.cell(S, c) && this.clear(S, x, y, p.x, p.y)) out.push(c); } return out; }
    for (const r of [1, 2, 3]) {
      const out = [];
      for (let dj = -r; dj <= r; dj++) for (let di = -r; di <= r; di++) {
        const ci = i + di, cj = j + dj;
        if (ci < 0 || cj < 0 || ci >= this.w || cj >= this.h) continue;
        const c = cj * this.w + ci, p = this.centre(c);
        if (this.cell(S, c) && this.clear(S, x, y, p.x, p.y)) out.push(c);
      }
      if (out.length) return out;
    }
    return [];
  }

  // can a zombie at (x, y) walk to one of the humans (mobjs)? { ok, cells }
  check(arena, x, y, humans, opts) {
    const monster = !!(opts && opts.monster), float = !!(opts && opts.float);
    const S = this.snapshot(arena, monster);
    const gs = ++this.gstamp;
    let goals = 0;
    for (const h of humans) for (const c of this.near(S, h.x, h.y, true)) { this.goal[c] = gs; goals++; }
    if (!goals) return { ok: true, why: 'no goal cell' };
    const st = ++this.stamp, q = this.near(S, x, y);
    for (const c of q) { if (this.goal[c] === gs) return { ok: true, cells: 1 }; this.seen[c] = st; }
    let k = 0;
    const W = this.w;
    while (k < q.length) {
      const c = q[k++], i = c % W, j = (c / W) | 0, p = this.centre(c);
      for (let dj = -1; dj <= 1; dj++) for (let di = -1; di <= 1; di++) {
        if (!di && !dj) continue;
        const ci = i + di, cj = j + dj;
        if (ci < 0 || cj < 0 || ci >= W || cj >= this.h) continue;
        const n = cj * W + ci;
        if (this.seen[n] === st) continue;
        const np = this.centre(n);
        for (const t of this.teleports(p.x, p.y, np.x, np.y, monster)) {
          for (const tc of this.near(S, t[0], t[1])) if (this.seen[tc] !== st) { if (this.goal[tc] === gs) return { ok: true, cells: k }; this.seen[tc] = st; q.push(tc); }
        }
        if (!this.cell(S, n) || !this.step(c, n, float) || !this.clear(S, p.x, p.y, np.x, np.y)) continue;
        if (this.goal[n] === gs) return { ok: true, cells: k };
        this.seen[n] = st; q.push(n);
      }
    }
    return { ok: false, cells: q.length };
  }
}
module.exports = { ReachWalk };
