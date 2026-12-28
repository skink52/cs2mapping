// ------------------------------------------------------------------ 62_spawnsafe: sanctuaries, deploy cover, fire out of the own base (DECISIONS, plan section 5.8)
const safeSpots = {};
// LAYOUT.bases[s].zone = { poly, gaps: [[x, y, r]] }: the walls of the base, and a disc outside each opening. Without it: the disc sanct { pos, r }
function safeSpot(team) {
  if (safeSpots[team]) return safeSpots[team];
  const b = baseOf(team), s = b.sanct, z = b.zone, o = s ? { pos: arr3(s.pos), r: s.r || CONFIG.SAFE.SANCT_R } : { pos: arr3(b.at), r: CONFIG.SAFE.SANCT_R };
  let poly = null, box = null, gaps = [];
  if (z && z.poly && z.poly.length > 2) {
    poly = z.poly; gaps = z.gaps || []; box = [1e9, 1e9, -1e9, -1e9]; for (const [x, y] of poly) { box[0] = Math.min(box[0], x); box[1] = Math.min(box[1], y); box[2] = Math.max(box[2], x); box[3] = Math.max(box[3], y); }
    o.pos = v3((box[0] + box[2]) / 2, (box[1] + box[3]) / 2, o.pos.z); o.r = Math.hypot(box[2] - box[0], box[3] - box[1]) / 2;
  }
  return (safeSpots[team] = Object.assign(o, { poly, box, gaps }));
}
function inSafe(team, pos) { const s = safeSpot(team), dx = pos.x - s.pos.x, dy = pos.y - s.pos.y; return dx * dx + dy * dy <= s.r * s.r && (!s.poly || inPoly(s.poly, pos.x, pos.y)); }
// the base and the ground just outside its openings: nobody of the other side stays here
function inZone(team, pos) { if (inSafe(team, pos)) return true; for (const g of safeSpot(team).gaps) if (Math.abs(pos.x - g[0]) < g[2] && Math.abs(pos.y - g[1]) < g[2] && Math.hypot(pos.x - g[0], pos.y - g[1]) < g[2]) return true; return false; }
// the point lies in the other side's sanctuary, so script fire of byTeam does nothing there. The order (pos, src, byTeam) is the plan's
function safeFrom(pos, src, byTeam) { return onSide({ team: byTeam }) && inSafe(otherTeam(byTeam), pos); }
// is he shooting out of his own base?
function inBase(p, pos) { const b = baseOf(p.team); return b.poly ? inPoly(b.poly, pos.x, pos.y) || inSafe(p.team, pos) : inSafe(p.team, pos); }
// share of a rifle's damage left at this distance for a man in his own base: 1 up to FADE_FROM, FADE_MIN from FADE_TO on
function rifleFade(p, dist) {
  const S = CONFIG.SAFE, r = rosterAt[p.slot]; if (dist <= S.FADE_FROM || !r || !inBase(p, r.pos)) return 1;
  return Math.max(S.FADE_MIN, 1 - (1 - S.FADE_MIN) * (dist - S.FADE_FROM) / (S.FADE_TO - S.FADE_FROM));
}
// does this kill pay? Not from the own base at long range
function killPays(a, vpos) { const r = rosterAt[a.slot]; return !r || !(dist2(r.pos, vpos) > CONFIG.SAFE.NO_PAY && inBase(a, r.pos)); }
function safeCovered(p) { return TNOW < p.safe.until; }
mod({
  name: "safe", order: 21,
  load() { delete safeSpots[T]; delete safeSpots[CT]; },
  tick() {
    const S = CONFIG.SAFE;
    for (const r of roster) {
      if (((TICK + r.slot) % S.EVERY) !== 0 || !r.alive || !r.p.deployed || r.team < T) continue;
      const p = r.p; p.safe.inside = inSafe(p.team, r.pos);
      const q = p.safe, dt = S.EVERY / 64; if (game.phase !== "battle" || (p.seat && (!p.seat.v || p.seat.v.kind === "gunship"))) { q.enemyT = 0; continue; }
      if (!inZone(otherTeam(p.team), r.pos)) { if (q.enemyT > 0) { q.enemyT = Math.max(0, q.enemyT - dt * S.DRAIN); q.said = 0; } continue; }      // a step outside does not start the count anew
      if (q.enemyT <= 0) bump("intruders"); q.enemyT += dt;
      if (q.enemyT >= S.INTRUDER) { q.enemyT = 0; q.said = 0; bump("intruderKills"); scriptKill(r.pawn, undefined, "base"); continue; }
      const n = Math.ceil(S.INTRUDER - q.enemyT); if (n !== q.said) { q.said = n; toast(p, "LEAVE  " + n, 1.2); }
    }
  },
  // a weapon's own damage (ev.weapon: not the script's) from a man in his own base loses force with distance
  onDamage(ev) {
    if (!ev.weapon || ev.src || !ev.att || !ev.enemy) return undefined;
    const a = rosterAt[ev.att.slot], v = rosterAt[ev.p.slot]; if (!a || !v) return undefined;
    const k = rifleFade(ev.att, dist3(a.pos, v.pos));
    return k < 1 ? { damage: ev.damage * k } : undefined;
  },
  leave(p) { p.safe.until = -1; p.safe.enemyT = 0; p.safe.said = 0; },
});
