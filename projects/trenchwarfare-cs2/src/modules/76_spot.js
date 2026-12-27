// 76_spot: air spotting (10 Dec 2026). An aircraft low over the enemy spots the men on the ground under it: for LASTS seconds they show
// as red diamonds on its side's mortar plotting map (tw_spot0..MARKS-1, nearest the crew's own target first), the crews are told where,
// and a mortar kill on a man still spotted gives the pilot who spotted him POINTS on the front score. Script AI crews aim at spotted
// men first, and closer (85_ai aiCrewTarget). Bot pilots spot too.

let spotAt = 0;
// q.spot = { [spotting side]: { until, by: pilot slot, gen } } on the spotted man's record
function spotted(q, team, t) { const s = q.spot && q.spot[team]; return !!s && t < s.until; }
function tickSpot(t) {
  const S = CONFIG.SPOT;
  if (t < spotAt) return;
  spotAt = t + S.EVERY;
  for (const p of players.values()) {
    if (!p.air || !p.air.pos || (p.team !== T && p.team !== CT)) continue;
    const a = p.air.pos;
    let fresh = 0;
    for (const q of players.values()) {
      if (q.team !== enemyOf(p.team) || !q.deployed || q.air) continue;
      const pw = pawnOf(q.slot); if (!pw) continue;
      let o; try { if (!pw.IsAlive()) continue; o = pw.GetAbsOrigin(); } catch (e) { continue; }
      if (o.z < CONFIG.BOTS.LOBBY_Z || dist2(o, a) > S.R || a.z - o.z > S.ALT || a.z < o.z || inMine(o)) continue;      // nobody sees through the earth (81_mine)
      if (!spotted(q, p.team, t)) fresh++;
      (q.spot = q.spot || {})[p.team] = { until: t + S.LASTS, by: p.slot, gen: p.gen };
    }
    if (!fresh) continue;
    stats.spots += fresh;
    if (t - (p.spotToldAt || -99) >= S.TELL) { p.spotToldAt = t; toast(p, "Spotted " + fresh, 2.5); }
    // the side's mortar crews hear where (once per TELL each): the grid of the aircraft, as their own sight reads it
    for (const c of players.values()) {
      if (c.team !== p.team || c.role !== "mortar" || c.bot || c.air || t - (c.spotToldAt || -99) < S.TELL) continue;
      c.spotToldAt = t;
      const g = worldToSight(c.team, a.x, a.y);
      toast(c, "Enemy at " + gridRef(clampN(g.u, 0, 0.999), clampN(g.v, 0, 0.999)), 3);
    }
  }
}
// the spotted enemies a crew of `team` can see on its map, nearest `near` (its target, else its pit) first
function spotList(team, near, t) {
  const l = [];
  for (const q of players.values()) {
    if (q.team !== enemyOf(team) || !spotted(q, team, t)) continue;
    const pw = pawnOf(q.slot); if (!pw) continue;
    try { if (!pw.IsAlive()) continue; const o = pw.GetAbsOrigin(); if (!inMine(o)) l.push({ x: o.x, y: o.y, d: near ? dist2(o, near) : 0 }); } catch (e) {}
  }
  return l.sort((a, b) => a.d - b.d);
}
function drawSpots(p, c, t) {
  const S = CONFIG.SPOT, near = c.target || pitPos(p.team, p.crew);
  const l = spotList(p.team, near, t);
  for (let i = 0; i < S.MARKS; i++) {
    const o = l[i];
    if (o) { const s = worldToSight(p.team, o.x, o.y); placeMarker(p, "tw_spot" + i, s.u, s.v, s.u >= 0 && s.u < 1 && s.v >= 0 && s.v < 1); }
    else placeMarker(p, "tw_spot" + i, 0, 0, false);
  }
}
// a mortar kill on a man his side had spotted: the spotter's share (90_main OnPlayerKill moves vp.spot to vp.diedSpot, then scoreKill)
function spotKill(a, vp, team, t) {
  const s = vp && vp.diedSpot && vp.diedSpot[team];
  if (!s || killRole(a) !== "mortar" || t >= s.until) return;
  const sp = players.get(s.by);
  if (!sp || sp.gen !== s.gen || sp.team !== team) return;
  addScore(team, CONFIG.SPOT.POINTS, sp, "spot"); srvEvent(sp, "spotter");
  stats.spotKills++;
  toast(sp, "Spotted kill  +" + CONFIG.SPOT.POINTS, 3);
}
try { globalThis.__twDebug.spotted = spotted; } catch (e) {}
