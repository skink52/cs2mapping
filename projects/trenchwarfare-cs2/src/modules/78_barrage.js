// 78_barrage: barrage and push (10 Dec 2026). A side that falls well behind on the front score gets its guns: after a warning, a
// creeping barrage walks along the enemy's fire trench (simulated shells, 70_mortar impact, nobody credited: it scores nothing), then the
// officers blow for the push: for PUSH seconds that side's raid points count RAID_MULT times and its bots may cross no man's land
// (85_ai outOfPlay). A star shell goes up over the target trench when the guns open. At most MAX a side a round, COOL apart.

const barrage = { side: 0, fireAt: 0, endAt: 0, pushUntil: { [T]: 0, [CT]: 0 }, count: { [T]: 0, [CT]: 0 }, nextOk: { [T]: 0, [CT]: 0 },
                  flareAt: 0 };
function barrageReset(t) {
  barrage.side = 0; barrage.fireAt = 0; barrage.endAt = 0; barrage.flareAt = 0;
  for (const s of [T, CT]) { barrage.pushUntil[s] = 0; barrage.count[s] = 0; barrage.nextOk[s] = t + CONFIG.BARRAGE.AFTER; }
}
function pushOn(team, t) { return (team === T || team === CT) && t < barrage.pushUntil[team]; }
// the gap a side must trail by before its guns open: TRAIL_SHARE of the limit, at least TRAIL_MIN
function barrageGap() { const B = CONFIG.BARRAGE; return Math.max(B.TRAIL_MIN, Math.round(front.limit * B.TRAIL_SHARE)); }
// the enemy's fire trench line: his fire trench posts (|x| < 1900), else the trench line itself
function barrageLine(foe) {
  const posts = (points && points.trench[foe] || []).filter((s) => Math.abs(s.pos.x) < 1900).map((s) => s.pos);
  if (posts.length >= 3) return posts;
  const sx = foe === CT ? 1 : -1, l = [];
  for (let y = -900; y <= 900; y += 150) l.push(v3(sx * CONFIG.FLARES.TRENCH_X, y, 0));
  return l;
}
function barrageStart(side, t) {
  const B = CONFIG.BARRAGE, foe = enemyOf(side), line = barrageLine(foe);
  const ys = line.map((p) => p.y), y0 = Math.min(...ys), y1 = Math.max(...ys), up = Math.random() < 0.5;
  barrage.side = side; barrage.fireAt = t + B.WARN; barrage.endAt = barrage.fireAt + B.LASTS + B.FLIGHT;
  barrage.count[side]++; barrage.nextOk[side] = t + B.COOL; barrage.flareAt = barrage.fireAt;
  // the shells: one every LASTS / SHELLS seconds, each at the line point nearest its place in the creep, plus spread
  for (let i = 0; i < B.SHELLS; i++) {
    const f = B.SHELLS > 1 ? i / (B.SHELLS - 1) : 0.5, yy = up ? y0 + f * (y1 - y0) : y1 - f * (y1 - y0);
    let best = line[0]; for (const p of line) if (Math.abs(p.y - yy) < Math.abs(best.y - yy)) best = p;
    const x = best.x + gauss() * B.SPREAD, y = clampN(yy + gauss() * B.SPREAD * 0.6, y0 - 120, y1 + 120);
    shells.push({ team: side, k: -1, firerSlot: -1, firerGen: 0, loaderSlot: -1, loaderGen: 0, src: "barrage", x, y,
                  t: barrage.fireAt + B.FLIGHT + i * (B.LASTS / B.SHELLS), whistled: false, radius: B.RADIUS, damage: B.DAMAGE });
  }
  stats.barrages++;
  const adj = SIDE_ADJ[foe];
  for (const p of players.values()) {
    if (p.team === side) headline(p, "OUR GUNS OPEN ON THE " + adj.toUpperCase() + " WIRE - over the top when it lifts: raids score double", 6);
    else if (p.team === foe) headline(p, "BARRAGE INCOMING - get down into the dugouts", 6);
  }
  say("[tw] " + SIDE_ADJ[side] + " guns open on the " + adj + " fire trench (" + SIDE_NAME[side] + " " + front.score[side] + ", " + SIDE_NAME[foe] + " " + front.score[foe] + ")");
}
function barragePush(side, t) {
  const B = CONFIG.BARRAGE;
  barrage.side = 0; barrage.pushUntil[side] = t + B.PUSH; stats.pushes++;
  if (byName("tw_whistle_attack")) { fire("tw_whistle_attack", "StartSound"); stats.whistles++; }
  // the side being pushed gets no headline or countdown (skink52, 11 Dec 2026: "STAND TO - they are coming over" was corny, and its
  // countdown changed nothing for them): the whistle is their warning
  for (const p of players.values()) if (p.team === side) headline(p, "OVER THE TOP - raids score double for " + B.PUSH + " seconds", 5);
}
function tickBarrage(t) {
  const B = CONFIG.BARRAGE;
  if (front.over || warmup() || !points) return;
  if (barrage.side) {
    if (barrage.flareAt && t >= barrage.flareAt) {
      barrage.flareAt = 0;
      if (flareRigs) { const line = barrageLine(enemyOf(barrage.side)); flareLaunch(t, enemyOf(barrage.side), line[Math.floor(line.length / 2)].y, B.FLARE_OUT); }
    }
    if (t >= barrage.endAt) barragePush(barrage.side, t);
    return;
  }
  const gap = barrageGap();
  for (const side of [T, CT]) {
    if (front.score[enemyOf(side)] - front.score[side] < gap) continue;
    if (barrage.count[side] >= B.MAX || t < barrage.nextOk[side] || pushOn(side, t)) continue;
    if (remaining(t) < B.END_GUARD) continue;
    barrageStart(side, t);
    return;
  }
}
try { globalThis.__twDebug.barrage = barrage; } catch (e) {}
