// ------------------------------------------------------------------ 13_prompt: use points on a 256 u grid (plan section 7)
// prAdd({ id, kind, pos, r, prio, can(p) -> "" | text | null, use(p, pawn), hold?: { secs, text, done(p, pawn), tick?(p, pawn, dt), tap?(p, pawn), show?(p) -> [word, 0..1] }, z? })
// tap: what a short press does at a point that is held; the hold's own work then starts after PR_TAP s
// A man looks his point up every 8th tick by slot and at once on USE. No trace, but one line of sight just before `use` runs.
const PR_TAP = 0.35;
const PR_CELL = 256, prCells = new Map(), prPts = new Map();
const prKey = (x, y) => Math.floor(x / PR_CELL) * 65536 + Math.floor(y / PR_CELL);
function prAdd(pt) {
  if (prPts.has(pt.id)) prDrop(pt.id);
  pt.z = pt.z || 100; pt.cell = prKey(pt.pos.x, pt.pos.y);
  prPts.set(pt.id, pt);
  const c = prCells.get(pt.cell); if (c) c.push(pt); else prCells.set(pt.cell, [pt]);
  return pt;
}
function prUnbin(pt) { const c = prCells.get(pt.cell); if (!c) return; const i = c.indexOf(pt); if (i >= 0) c.splice(i, 1); if (!c.length) prCells.delete(pt.cell); }
function prMove(id, pos) {
  const pt = prPts.get(id); if (!pt) return;
  pt.pos = pos;
  const k = prKey(pos.x, pos.y); if (k === pt.cell) return;
  prUnbin(pt); pt.cell = k;
  const c = prCells.get(k); if (c) c.push(pt); else prCells.set(k, [pt]);
}
function prDrop(id) { const pt = prPts.get(id); if (!pt) return; prUnbin(pt); prPts.delete(id); }
function prReset() { prCells.clear(); prPts.clear(); }
function prReach(pt, pos, extra) { return Math.abs(pos.z - pt.pos.z) <= pt.z && dist2(pos, pt.pos) <= pt.r + extra; }
// a press found a wall before this point: from here its word is not shown again for a moment, and what lies on his side of the wall is
const prNo = (p, pt, pos) => !!p.ptNo && p.ptNo.id === pt.id && TNOW < p.ptNo.till && dist2(p.ptNo.at, pos) < 16;
// the best point within reach: priority, then the angle to the view, then the distance. Leaves the words shown in p.ptText
function prFind(p, pawn, at) {
  const pos = at, cx = Math.floor(pos.x / PR_CELL), cy = Math.floor(pos.y / PR_CELL);
  let best = null, bs = -1e9, text = "", eye = null;
  for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) {
    const c = prCells.get((cx + i) * 65536 + cy + j); if (!c) continue;
    for (let k = 0; k < c.length; k++) {
      const pt = c[k]; if (!prReach(pt, pos, 0) || prNo(p, pt, pos)) continue;
      let t; try { t = pt.can(p); } catch (e) { logErr("prompt " + pt.id, e); continue; }
      if (!t) continue;
      if (!eye) eye = eyeOf(pawn);
      const d = dist2(pos, pt.pos), a = d < 24 ? 0 : Math.abs(wrap180(Math.atan2(pt.pos.y - pos.y, pt.pos.x - pos.x) * R2D - eye.yaw));
      const s = pt.prio * 1000 - a - d * 0.1;
      if (s > bs) { bs = s; best = pt; text = t; }
    }
  }
  if (eye) afkLook(p, eye);
  p.pt = best; p.ptText = text;
  return best;
}
function holdStop(p) { if (p.hold.kind || p.stk.fAt) { p.stk.fAt = 0; p.hold.kind = ""; p.hold.t = 0; p.hold.pt = null; drawHold(p, "", 0); } }
const holdDraw = (p, pt) => { const H = p.hold, w = pt.hold.show ? pt.hold.show(p) : null; drawHold(p, w ? w[0] : pt.hold.text, w ? w[1] : H.need > 0 ? H.t / H.need : H.t > 0 ? 1 : 0); };
// step 9 for one man on foot, every tick only as far as his keys need it
function prFoot(p, pawn, r, dt) {
  const use = inPressed(p, IN.USE), H = p.hold;
  if (H.kind) {
    const pt = H.pt;
    let ok = inHeld(p, IN.USE) && !p.in.moved && prPts.get(pt.id) === pt && prReach(pt, r.pos, 20) && dist2(r.pos, H.at) < 30;
    if (ok && ((TICK + p.slot) & 7) === 0) ok = !!pt.can(p);
    if (!ok) { const tap = pt.hold.tap && !inHeld(p, IN.USE) && H.t < PR_TAP && prPts.get(pt.id) === pt; holdStop(p); if (tap) pt.hold.tap(p, pawn); return; }
    H.t += dt; if (pt.hold.tap && H.t < PR_TAP) return;
    if (pt.hold.tick) pt.hold.tick(p, pawn, dt);
    if (!H.kind) return;                         // tick ended it
    if (H.need > 0 && H.t >= H.need) { holdStop(p); pt.hold.done(p, pawn); p.pt = null; return; }
    if (((TICK + p.slot) & 3) === 0) holdDraw(p, pt);
    return;
  }
  const every = SHED >= 2 ? 15 : 7;
  if (use || ((TICK + p.slot) & every) === 0) prFind(p, pawn, r.pos);
  else if (p.pt && !prReach(p.pt, r.pos, 40)) { p.pt = null; p.ptText = ""; }
  if (!use || !p.pt) return;
  const pt = p.pt;
  // through a wall? One line from the eyes to a hand's height over the point. Refused by the trace limit = go on: the reach is short
  const eye = v3(r.pos.x, r.pos.y, r.pos.z + 60), to = v3(pt.pos.x, pt.pos.y, pt.pos.z + (pt.eyeZ || 40)), d = dist3(eye, to);
  if (d > 40 && !pt.through) {
    const tr = trace("use", { start: eye, end: to, ignoreEntity: pawn, ignorePlayers: true });
    if (tr && tr.didHit && tr.fraction * d < d - (pt.solid || 40)) { bump("promptWalls"); p.ptNo = { id: pt.id, at: v3(r.pos.x, r.pos.y, r.pos.z), till: TNOW + 3 }; prFind(p, pawn, r.pos); return; }
  }
  if (pt.hold) { H.kind = pt.kind; H.pt = pt; H.t = 0; H.need = pt.hold.secs; H.at = r.pos; holdDraw(p, pt); return; }
  bump("uses");
  try { pt.use(p, pawn); } catch (e) { logErr("use " + pt.id, e); }
  p.pt = null; p.ptText = "";
}
