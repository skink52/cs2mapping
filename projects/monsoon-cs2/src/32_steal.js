// ------------------------------------------------------------------ 32_steal: pilots steal enemy helicopters (overhaul 6, S3; docs/DESIGN.md 3.2)
// Playtest 7: "Pilots can steal enemy helicopters." A PILOT on foot holds E on an enemy airframe that is landed (on its pad or in the
// field), empty (nobody in any seat: no enemy aboard, no AI gunner) and not engine-out. After CONFIG.STEAL.HOLD (3) s it changes sides
// and he is in its pilot seat. Damage to him or to the airframe, letting go of E, walking off, anyone boarding it or it lifting off
// cancels the capture. The stolen airframe moves to the thief side's list (helis[team]): its rockets, guns and kills are the thief side's
// from then on (h.team), and it is a target for its old side (their AI gunners, emplaced guns and launchers read h.team). The models
// differ by side (Mi-8 / AH-64) and have one skin each, so the markings stay as they are (docs/DESIGN.md 3.2 "Stealing").
// Home: h.home = the side it was built for. A stolen airframe is the thief side's until it is destroyed (explodeHeli -> unsteal: it
// respawns on its own pad for its own side), the round ends (resetRound) or it is left empty STEAL.ABANDON s (tickStolen: home to its
// own pad); its pad while stolen (h.pad, where the ground crew fetch it
// when it is abandoned) is a spare pad of the thief side, and any of their pads repairs and re-arms it (h.pads). A pilot of the old side
// who steals it back takes it home the same way.

// an enemy airframe p can steal from where he stands, or null
function stealTarget(p, pos) {
  const S = CONFIG.STEAL;
  if (!S || !S.ON || p.bot || !isPilot(p) || p.role !== "infantry" || !pos) return null;
  let best = null, bd = S.RADIUS;
  for (const h of helis[otherTeam(p.team)] || []) {
    if (!stealable(h)) continue;
    const d = dist2(pos, h.pos);
    if (d >= bd || Math.abs(pos.z - h.pos.z) > S.Z) continue;
    bd = d; best = h;
  }
  return best;
}
function stealable(h) {
  return !!h && !!h.ent && h.landed && (h.state === "parked" || h.state === "flying") && !h.engineOut && crewCount(h) === 0 && TNOW >= (h.stealGuardUntil || 0);
}
function stealCancel(p, why) {
  const s = p.steal; if (!s) return;
  p.steal = null;
  if (why) { stats.stealCancels = stats.stealCancels || {}; stats.stealCancels[why] = (stats.stealCancels[why] || 0) + 1; }
  if (why && why !== "let go" && !p.bot) toast(p, "STEAL CANCELLED", 2);
}
// on foot, every tick (90_main): the prompt and the hold. Returns { prompt, hold (0..1) } or null when there is nothing to steal here.
function tickSteal(p, pawn, pos, held, pressed) {
  const S = CONFIG.STEAL;
  const s = p.steal;
  if (s) {
    const h = s.h;
    let why = "";
    if (!(held & CSInputs.USE)) why = "let go";
    else if (h.team === p.team || !stealable(h)) why = "airframe";
    else if (dist2(pos, h.pos) > S.RADIUS + 40 || Math.abs(pos.z - h.pos.z) > S.Z) why = "walked off";
    else if ((p.stealHurtAt || -99) >= s.at) why = "hurt";
    else if ((h.dmgAt || -99) >= s.at) why = "airframe hit";
    else if (!isPilot(p)) why = "not a pilot";
    if (why) { stealCancel(p, why); return null; }
    const f = (TNOW - s.at) / S.HOLD;
    if (f >= 1) { p.steal = null; stealHeli(h, p, pawn); return { prompt: "", hold: 0, done: true }; }
    return { prompt: "", hold: f };
  }
  const h = stealTarget(p, pos);
  if (!h) return null;
  // a new hold only from a fresh press (an E still held from the seat he just left does not start one)
  if ((pressed & CSInputs.USE) && (held & CSInputs.USE)) { p.steal = { h, at: TNOW }; stats.stealStarts = (stats.stealStarts || 0) + 1; return { prompt: "", hold: 0.001 }; }
  return { prompt: "", hold: 0 };                    // nobody is told: the hold shows its bar once E is down
}
// a spare pad of the side (no live airframe on it, no other stolen one parked there), else beside the side's own pad. (PT9) Never the
// reserve pad of the second helicopter (activePads().reserve), locked or not: its airframe comes out there.
function awayPad(team, h) {
  const tg = tagOf(team), lay = LAYOUT[tg], yaw = Number.isFinite(lay.pad_yaw) ? lay.pad_yaw : 0;
  const taken = (q) => allHelis.some((x) => x !== h && x.state !== "dead" && dist2(x.pos, q) < CONFIG.HELI.PAD_RADIUS);
  const AP = activePads(team);
  for (const n of AP.all) {
    if (AP.live.includes(n) || (AP.reserve || []).includes(n)) continue;
    const q = padPosOf(team, n);
    if (q && !taken(q)) return { pos: v3(q.x, q.y, q.z), yaw };
  }
  const own = (helis[team] || []).find((x) => x !== h && x.home === team) || null;
  const base = own ? own.pad : null;
  if (base) { const B = angleBasis({ pitch: 0, yaw: base.yaw, roll: 0 }), q = local(base.pos, B, [0, 700, 0]); return { pos: v3(q.x, q.y, groundZ(q.x, q.y, base.pos.z + 400)), yaw: base.yaw }; }
  const c = lay.centre || [0, 0]; return { pos: v3(c[0], c[1], groundZ(c[0], c[1])), yaw };
}
// every pad of the side (live and spare), where a stolen airframe is repaired and re-armed
function sidePads(team) { return activePads(team).all.map((n) => padPosOf(team, n)).filter((q) => !!q); }
function moveHeli(h, to) {
  const from = h.team;
  const i = (helis[from] || []).indexOf(h); if (i >= 0) helis[from].splice(i, 1);
  if (!helis[to].includes(h)) helis[to].push(h);
  h.team = to;
  // nobody of the old side waits for it or owns it any more
  for (const q of players.values()) if (q.team === from && q.waitRole === "air" && h.yieldTo === q.slot) q.waitRole = "";
  const o = h.owner >= 0 ? players.get(h.owner) : undefined;
  if (o && o.bot && o.aiRole === "pilot") aiRelease(o, false);           // the AI pilot whose airframe it was goes back to the infantry
  h.owner = -1; h.yieldTo = -1; h.ai = null; h.inp = null; h.lastHitBy = -1; h.idleT = 0; h.padT = 0;
}
function stealHeli(h, p, pawn) {
  const from = h.team, to = p.team;
  if (h.home === undefined) h.home = from;
  if (!h.homePad) { h.homePad = h.pad; h.homePads = h.pads; }
  moveHeli(h, to);
  if (to === h.home) { h.pad = h.homePad; h.pads = h.homePads; h.stolen = false; }
  else { h.pad = awayPad(to, h); h.pads = [h.pad.pos].concat(sidePads(to)); h.stolen = true; }
  h.owner = p.slot;
  stats.steals = (stats.steals || 0) + 1; stats.stealBy = stats.stealBy || { 2: 0, 3: 0 }; stats.stealBy[to]++;
  if (!enterHeli(p, pawn, h, 0)) stats.stealNoSeat = (stats.stealNoSeat || 0) + 1;
  log("steal: " + nameOf(p.slot) + " took a " + h.M.label + " (" + TEAM_NAME[from] + " -> " + TEAM_NAME[to] + (h.stolen ? "" : ", home again") + ")");
  if (CONFIG.STEAL.FEED) {
    feed(to, nameOf(p.slot) + (h.stolen ? " stole a " : " took back our ") + h.M.label, "good", false);
    feed(from, (h.stolen ? "Our " : "The ") + h.M.label + (h.stolen ? " was stolen" : " was taken back"), "bad", false);
  }
  if (!p.bot) toast(p, h.stolen ? h.M.label + " STOLEN" : h.M.label + " BACK", 2.5);
}
// back to the side it was built for (destroyed: explodeHeli; a new round: resetRound), on its own pad when it respawns
function unsteal(h) {
  if (h.home === undefined || (h.team === h.home && !h.stolen)) return;
  moveHeli(h, h.home);
  if (h.homePad) { h.pad = h.homePad; h.pads = h.homePads; }
  h.stolen = false;
  stats.stealReturns = (stats.stealReturns || 0) + 1;
}
// (S3 review R6) a stolen airframe left landed and empty (nobody in any seat) for CONFIG.STEAL.ABANDON s goes home: back to the side it
// was built for and onto its own pad (recallHeli; that pad is free, its side has no other live airframe while this one was away), so its
// AI pilots may take it again. Any rider, or lifting off, restarts the count. Checked once a second.
let stolenTickAt = 0;
// (S5) in use: someone in the pilot seat, or a human in any seat (a bot gunner alone does not keep it)
function stolenInUse(h) { return h.seats.some((s, i) => s.slot >= 0 && (i === 0 || !(players.get(s.slot) || {}).bot)); }
function tickStolen() {
  const S = CONFIG.STEAL;
  if (!S || !S.ON || !(S.ABANDON > 0) || TNOW < stolenTickAt) return;
  stolenTickAt = TNOW + 1;
  for (const h of allHelis) {
    if (!h.stolen || !h.ent || h.state === "dead" || !h.landed || stolenInUse(h)) { h.stolenIdleAt = -1; continue; }
    if (!(h.stolenIdleAt >= 0)) { h.stolenIdleAt = TNOW; continue; }
    if (TNOW - h.stolenIdleAt < S.ABANDON) continue;
    h.stolenIdleAt = -1;
    const thief = h.team;
    // (S5 round 2, verifier P3) a thief-side bot left in a seat gets out here first: recallHeli carries riders to the home pad, and a
    // bot of the other side must not arrive sitting in the enemy's airframe
    for (const s of h.seats) {
      if (s.slot < 0) continue;
      const q = players.get(s.slot);
      if (q && q.team === h.home) continue;
      if (q) leaveHeli(q, pawnOf(s.slot), ""); else s.slot = -1;
    }
    unsteal(h);
    recallHeli(h);
    stats.stealAbandoned = (stats.stealAbandoned || 0) + 1;
    log("steal: a stolen " + h.M.label + " left empty " + S.ABANDON + " s went home (" + TEAM_NAME[thief] + " -> " + TEAM_NAME[h.team] + ")");
    if (S.FEED) feed(h.team, "Our " + h.M.label + " back on pad", "good", false);
  }
}
