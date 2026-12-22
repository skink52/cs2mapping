// 80_score: the front score (10 Dec 2026): kills, aircraft brought down and trench raids score for the side; the first side to the
// limit, or the side ahead when the round clock runs out, wins the round (GameRules.AddTeamScore + TerminateRound). Tally strip on the
// HUD (tw_score), a raid line for raiders and defenders, a round report in chat. CS2 still ends the round on its own clock if
// TerminateRound does nothing (mp_ignore_round_win_conditions is never set), so a failure here costs only the winner.

const SIDE_NAME = { [T]: "Germans", [CT]: "British" };
const SIDE_ADJ = { [T]: "German", [CT]: "British" };
// the rifleman's orders in the briefing room: the third line, a different one each deploy (90_main; the HUD line holds about 55 characters)
const BRIEF_TIPS = ["Wounded? Dressing stations are in the support trench.", "Get into their trench and stay alive: that scores.",
                    "Hold E at an enemy mortar for 3s to spike it.", "Fall behind and our guns will cover a push."];
const front = { score: { [T]: 0, [CT]: 0 }, raiders: { [T]: 0, [CT]: 0 }, limit: 0, over: false, overAt: 0, winner: 0, raidAt: 0, lookAt: 0, checkAt: 0,
                results: [] };
function scoreReset(t) {
  front.score[T] = 0; front.score[CT] = 0; front.raiders[T] = 0; front.raiders[CT] = 0;
  front.over = false; front.overAt = 0; front.winner = 0; front.raidAt = t + CONFIG.FRONT.RAID_EVERY; front.checkAt = 0;
  front.limit = scoreLimit();
  for (const p of players.values()) { p.rs = 0; p.rk = 0; p.rraid = 0; p.rmortar = 0; p.rair = 0; p.raiding = false; p.raidWarnAt = -99; p.spot = undefined; p.raidN = 0; p.raidHeld = false; }
}
// players on a side right now (bots count: they fight)
function onSides() { let n = 0; for (const p of players.values()) if (p.team === T || p.team === CT) n++; return n; }
function scoreLimit() {
  const F = CONFIG.FRONT;
  return Math.max(F.LIMIT_MIN, Math.min(F.LIMIT_MAX, Math.round((F.LIMIT_BASE + F.LIMIT_PER * onSides()) / 5) * 5));
}
function warmup() { try { return GameRules.IsWarmupPeriod(); } catch (e) { return false; } }
// points to a side (and the player who earned them, when there is one)
function addScore(team, n, p, kind) {
  if (front.over || !(n > 0) || (team !== T && team !== CT) || warmup()) return;
  front.score[team] += n; stats.frontPoints[kind] = (stats.frontPoints[kind] || 0) + n;
  if (p) { p.rs = (p.rs || 0) + n; if (kind === "raid") p.rraid = (p.rraid || 0) + n; }
}
// an enemy kill (90_main OnPlayerKill, after the team check): the attacker's record, the victim's, whether he was flying a sortie
function scoreKill(a, vp, team, downed) {
  const F = CONFIG.FRONT;
  a.rk = (a.rk || 0) + 1;
  if (a.role === "mortar") a.rmortar = (a.rmortar || 0) + 1;
  if (a.air) a.rair = (a.rair || 0) + 1;
  addScore(team, F.KILL, a, "kill");
  if (vp) { srvEvent(a, vp.bot ? "killbot" : "kill"); if (a.role === "mortar") srvEvent(a, "mortar"); }   // srvEvent: reported to the server (35_server)
  const L = vp && vp.loadedBy;                                           // 70_mortar impact: the man who loaded the shell that killed him
  if (L && L.firer === a.slot && now() - L.t < 0.25) { const q = players.get(L.by); if (q && q.gen === L.gen && q.team === team) srvEvent(q, "assist"); }
  if (vp) vp.loadedBy = null;
  if (downed) { addScore(team, F.PLANE, a, "plane"); srvEvent(a, "aircraft"); toast(a, "Aircraft down  +" + (F.KILL + F.PLANE), 3); }
  else if (vp && vp.raiding) { addScore(team, F.STOP_RAID, a, "stop"); srvEvent(a, "defend"); toast(a, "Raider stopped  +" + (F.KILL + F.STOP_RAID), 3); }
  spotKill(a, vp, team, now());                                          // 76_spot: the pilot who spotted him
}
// inside the enemy's works: past his wire, between his fire trench and the back of his support trench (CT works at x > 0, T mirrors)
function inEnemyWorks(team, o) {
  const R = CONFIG.FRONT.ZONE, ex = team === T ? o.x : -o.x;
  return ex > R.X0 && ex < R.X1 && Math.abs(o.y) < R.Y && o.z > R.Z0 && o.z < R.Z1;
}
// a man on his feet in there right now
function raidsNow(p) {
  if ((p.team !== T && p.team !== CT) || p.air || !p.deployed) return false;
  const pawn = pawnOf(p.slot); if (!pawn || !pawn.IsAlive()) return false;
  try { return inEnemyWorks(p.team, pawn.GetAbsOrigin()); } catch (e) { return false; }
}
// between two ticks, only for the server's credits: he who steps out and comes back for the tick has not held anything
function lookRaids(t) {
  if (t < front.lookAt) return;
  front.lookAt = t + CONFIG.SERVER.RAID_LOOK;
  for (const p of players.values()) if (p.raiding && p.raidHeld && !raidsNow(p)) p.raidHeld = false;
}
function tickRaids(t) {
  const F = CONFIG.FRONT;
  if (t < front.raidAt) { if (srv.cred) lookRaids(t); return; }
  front.raidAt = t + F.RAID_EVERY; front.lookAt = t + CONFIG.SERVER.RAID_LOOK;
  front.raiders[T] = 0; front.raiders[CT] = 0;
  for (const p of players.values()) {
    const was = p.raiding; p.raiding = false;
    if (!raidsNow(p)) continue;
    p.raiding = true; front.raiders[p.team]++;
    if (was) {                                                               // the first tick inside only marks him: a run through scores nothing
      addScore(p.team, F.RAID * (pushOn(p.team, t) ? CONFIG.BARRAGE.RAID_MULT : 1), p, "raid");
      if (p.raidHeld && srvAwake(p, t) && ++p.raidN % CONFIG.SERVER.RAID_TICKS === 0) srvEvent(p, "raid");   // held since the last tick, and awake
    }
    else { toast(p, "Behind the " + SIDE_ADJ[enemyOf(p.team)] + " wire. Hold on to score.", 3); stats.raids++; }
    p.raidHeld = true;
  }
  // the defenders hear of it, once per WARN seconds each (a toast, not a banner: the fight goes on)
  for (const team of [T, CT]) {
    const n = front.raiders[enemyOf(team)]; if (!n) continue;
    for (const p of players.values()) {
      if (p.team !== team || p.air || t - (p.raidWarnAt || -99) < F.WARN) continue;
      p.raidWarnAt = t; toast(p, n === 1 ? "Enemy raider in our trench" : n + " enemy raiders in our trench", 3);
    }
  }
}
// spiking an enemy mortar: hold E at its tube (returns the prompt, "" when not at one)
function tickSpike(p, o, t, dt, held) {
  const S = CONFIG.FRONT.SPIKE, foe = enemyOf(p.team);
  let k = -1;
  for (let i = 0; i < CONFIG.CREWS; i++) {
    const pit = pitPos(foe, i);
    if (pit && dist2(o, pit) < S.R && Math.abs(o.z - pit.z) < S.DZ) { k = i; break; }
  }
  if (k < 0) { p.spikeK = -1; p.spikeT = 0; return ""; }
  const c = crews[foe][k];
  if (t < (c.spikedUntil || 0)) { p.spikeK = -1; return "Spiked. Out of action for " + Math.ceil(c.spikedUntil - t) + "s"; }
  if (!(held & CSInputs.USE)) { p.spikeK = -1; p.spikeT = 0; return "[E] hold: spike the enemy mortar"; }
  if (p.spikeK !== k) { p.spikeK = k; p.spikeT = 0; }
  p.spikeT += dt;
  if (p.spikeT < S.TIME) return "Spiking the mortar  " + Math.floor(100 * p.spikeT / S.TIME) + " %";
  const served = crewServes(c, t);                               // before it is out of action: the server pays for a mortar in use only
  c.spikedUntil = t + S.OUT; c.loaded = false; c.loader = -1; c.loaderGen = 0;
  p.spikeK = -1; p.spikeT = 0; stats.spikes++;
  addScore(p.team, S.POINTS, p, "spike"); if (served) srvEvent(p, "gun");
  toast(p, "Mortar spiked  +" + S.POINTS, 3);
  for (const s of [c.a, c.b]) if (s >= 0) { const q = players.get(s); if (q) toast(q, "Our mortar is spiked! Out of action for " + S.OUT + "s", 4); }
  say("[tw] " + SIDE_ADJ[foe] + " mortar " + (k + 1) + " spiked by " + nameOf(p.slot));
  return "";
}
function remaining(t) {
  try { const r = GameRules.GetRoundRemainingTime(); if (Number.isFinite(r)) return r; } catch (e) {}
  return CONFIG.FRONT.ROUND_SECONDS - (t - roundStart);
}
function tickScore(t) {
  const F = CONFIG.FRONT;
  if (front.over) { if (t - front.overAt > F.STUCK) { front.overAt = t; Console.Log("[tw] score: no new round " + F.STUCK + " s after the round end (CS2's own clock ends it)"); } return; }
  if (warmup()) return;
  if (t >= front.checkAt) { front.checkAt = t + 10; front.limit = Math.max(front.limit, scoreLimit()); }   // grows as players join, never shrinks
  tickRaids(t);
  const s = front.score, lim = front.limit;
  if (s[T] >= lim || s[CT] >= lim) return endRound(t, s[T] > s[CT] ? T : s[CT] > s[T] ? CT : 0, true);
  if (t - roundStart > 30 && remaining(t) <= F.END_AT) endRound(t, s[T] > s[CT] ? T : s[CT] > s[T] ? CT : 0, false);
}
function endRound(t, w, byLimit) {
  const F = CONFIG.FRONT, s = front.score;
  front.over = true; front.overAt = t; front.winner = w; stats.roundEnds[byLimit ? "limit" : "clock"]++;
  const title = !w ? "STALEMATE" : byLimit ? "THE " + SIDE_NAME[w].toUpperCase() + " TAKE THE FRONT" : "THE " + SIDE_NAME[w].toUpperCase() + " HOLD THE FRONT";
  const sub = SIDE_NAME[T] + " " + s[T] + "  -  " + s[CT] + " " + SIDE_NAME[CT];
  srvRoundWon(w, t);
  for (const p of players.values()) banner(p, title, sub, F.END_DELAY + 2);
  report(w, sub);
  front.results.push({ w, t: s[T], ct: s[CT], secs: Math.round(t - roundStart), byLimit });
  if (front.results.length > 20) front.results.shift();
  Console.Log("[tw] round over: " + title + " (" + sub + ", " + Math.round(t - roundStart) + " s, limit " + front.limit + ")");
  try { if (w) GameRules.AddTeamScore(w, 1); } catch (e) { Console.Log("[tw] AddTeamScore failed: " + e); }
  const why = w === T ? CSRoundEndReason.TERRORISTS_WIN : w === CT ? CSRoundEndReason.CTS_WIN : CSRoundEndReason.DRAW;
  try { GameRules.TerminateRound(why, F.END_DELAY); } catch (e) { Console.Log("[tw] TerminateRound failed: " + e); }
}
// the round's honours in chat: the best of each trade (none when nobody earned it)
function report(w, sub) {
  let best = { rifle: null, mortar: null, air: null, raid: null };
  const better = (k, p, v) => { if (v > 0 && (!best[k] || v > best[k].v)) best[k] = { p, v }; };
  for (const p of players.values()) {
    if (p.team !== T && p.team !== CT) continue;
    better("rifle", p, (p.rk || 0) - (p.rmortar || 0) - (p.rair || 0)); better("mortar", p, p.rmortar || 0); better("air", p, p.rair || 0); better("raid", p, p.rraid || 0);
  }
  const nm = (b) => nameOf(b.p.slot) + " (" + SIDE_ADJ[b.p.team] + ", " + b.v + ")";
  const parts = [];
  if (best.rifle) parts.push("Rifleman: " + nm(best.rifle));
  if (best.mortar) parts.push("Mortar: " + nm(best.mortar));
  if (best.air) parts.push("Pilot: " + nm(best.air));
  if (best.raid) parts.push("Raider: " + nm(best.raid));
  say("[tw] " + (w ? SIDE_NAME[w] + " win" : "Stalemate") + ". " + sub + (parts.length ? ". " + parts.join(". ") : ""));
}
// the tally strip under CS2's team counter (hidden while a headline plate is up, which stands in the same place)
function drawScore(p, t, team) {
  const s = front.score, us = team === T || team === CT ? team : 0;
  hClass(p, "tw_score", "show", !!us && !warmup() && t >= (p.bannerUntil || 0));
  if (!us) return;
  hText(p, "tw_sc_text", SIDE_NAME[T].toUpperCase() + "  " + s[T] + "   -   " + s[CT] + "  " + SIDE_NAME[CT].toUpperCase());
  const ours = front.raiders[us], theirs = front.raiders[enemyOf(us)];
  const pushUs = pushOn(us, t);   // the pushed side sees no countdown (skink52, 11 Dec 2026)
  const left = (s2) => Math.ceil(barrage.pushUntil[s2] - t) + "s";
  hText(p, "tw_sc_sub", theirs ? "ENEMY IN OUR TRENCH: " + theirs
    : barrage.side === enemyOf(us) ? "BARRAGE ON OUR TRENCH"
    : pushUs ? "OVER THE TOP: raids score double  " + left(us)
    : barrage.side === us ? "Our guns are firing. Ready to go over"
    : ours ? ours + " of ours in the " + SIDE_ADJ[enemyOf(us)] + " trench" : "First to " + front.limit);
  hClass(p, "tw_sc_sub", "alarm", !!theirs || barrage.side === enemyOf(us));
}
try { globalThis.__twDebug.front = front; globalThis.__twDebug.inEnemyWorks = inEnemyWorks; globalThis.__twDebug.fireMortar = fireMortar; } catch (e) {}
