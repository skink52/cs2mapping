// ------------------------------------------------------------------ 60_conquest: five flags, tickets, phases, waves, round end (plan section 5.8)
// From monsoon's 60_conquest.js (39209ce5). New: tickets by players, a fixed bleed, 48 man-seconds a capture, three flags under 20 players.
/** @type {any[]} */
const flags = [];
/** @type {any} */
const game = { phase: "none", phaseEnd: 0, start: 0, round: 0, rounds: 0, tickets: { 2: 0, 3: 0 }, full: 1, players: 0, bleed: { 2: 0, 3: 0 }, bleeding: { 2: false, 3: false }, held: { 2: 0, 3: 0 },
  over: false, overAt: 0, clock: false, empty: false, askAt: 0, winner: 0, why: "", reason: 0, fallback: 0, low: { 2: 0, 3: 0 }, small: false, warned: { final: false, 2: false, 3: false }, wave: { 2: 0, 3: 0 }, score: { 2: 0, 3: 0 }, flagAt: 0, tickAt: 0, growAt: 0, outTick: 0, end: null };

function loadFlags() {
  const was = new Map(flags.map((f) => [f.id, f])); flags.length = 0;
  for (const L of LAYOUT.flags) {
    const o = was.get(L.id);
    flags.push({ id: L.id, name: String(L.name || L.id).toUpperCase(), pos: arr3(L.pos), r: L.r || 400, poly: L.poly || null, owner: 0, prog: 0, capTeam: 0, state: "idle", n: { 2: 0, 3: 0 }, active: o ? o.active : true, prev: 0, open: { at: -99, team: 0, ok: false },
      changes: 0, underAt: -99, skin: -1, ...poleCloth(L.id) });
  }
  log("flag cloths: " + flags.filter((f) => f.cloth).length + " of " + flags.length + (flags.some((f) => f.cloth) ? ", size " + flags.map((f) => f.size.toFixed(2)).join(" ") : ""));
  for (const f of flags) drawPole(f, true, 0);
}
const flagById = (id) => flags.find((f) => f.id === id);
const letterOf = (f) => f.id.toUpperCase();
function inFlag(f, pos) { return Math.abs(pos.z - f.pos.z) <= CONFIG.FLAGS.HEIGHT && (f.poly ? inPoly(f.poly, pos.x, pos.y) : dist2(pos, f.pos) <= f.r); }
function countsAt(f, team) { return f.n[team]; }
// a deploy point while the attackers in the circle are fewer than his own men there and a group of points has no enemy near: looked at 4 times a second
function flagOpen(f, team) {
  if (!f || !f.active || f.owner !== team || !points) return false; const e = f.n[otherTeam(team)], o = f.open; if (e > 0 && e >= f.n[team]) return false;
  if (TICK - o.at >= 16 || o.team !== team || o.at < 0) { o.at = TICK; o.team = team; o.ok = flagSpots(f, team).length > 0; }
  return o.ok;
}
function countHeld(team) { let n = 0; for (const f of flags) if (f.active && f.owner === team) n++; return n; }

// the flag on its mast, mg_monsoon's way: the owner's cloth comes down over the first half of a capture, the taker's goes up over the second; a free flag hangs low in white.
// s = whose colours, k = how high, 0 low .. 1 at the top
function poleTarget(f) {
  const p = clampN(f.prog, 0, 1);
  if (!f.owner) return { s: p > 0 ? f.capTeam : 0, k: p };
  if (!f.capTeam || p <= 0) return { s: f.owner, k: 1 };
  return p < 0.5 ? { s: f.owner, k: 1 - 2 * p } : { s: f.capTeam, k: 2 * p - 1 };
}
// the loose cloth of a flag: it waves by itself for ever, the script only moves it and never touches its animation. No cloth: a map from before 28 Dec 2026, or the stock mast.
// foot = where the mast stands, size = the scale both have in the map, h = how far the cloth is up (at scale 1), v = its speed
function poleCloth(id) {
  const K = CONFIG.FLAGS.CLOTH, o = { cloth: undefined, foot: null, size: 1, h: 0, v: 0, sentH: 0, still: true, goal: { s: 0, k: 0 } }, pole = ent("cf_pole_" + id), e = ent("cf_flagcloth_" + id);
  if (!pole || !e) return o;
  try {
    o.foot = pole.GetAbsOrigin(); let q = 1; try { q = /** @type {any} */ (e).GetModelScale(); } catch (err) {}
    const low = (e.GetAbsOrigin().z - o.foot.z) / (K.TOP - K.TRAVEL);      // the map hangs it at its lowest place: should the engine not name the scale, that height does
    o.size = q > 0 && Math.abs(q - 1) > 0.01 ? q : low > 0.3 && low < 0.99 ? low : 1; o.cloth = e;
  } catch (err) { logErr("flag cloth", err); }
  return o;
}
function clothSkin(f, s) { if (s === f.skin) return; f.skin = s; const v = s === T ? 1 : s === CT ? 2 : 0; if (f.cloth) fireEnt(f.cloth, "Skin", v); else fire("cf_pole_" + f.id, "Skin", v); }
function clothPut(f, snap) {
  const K = CONFIG.FLAGS.CLOTH, position = v3(f.foot.x, f.foot.y, f.foot.z + (K.TOP - K.TRAVEL + f.h) * f.size);
  try { if (snap) f.cloth.Teleport({ position }); else f.cloth.Move({ position }); f.sentH = f.h; } catch (e) { f.still = true; logErr("flag cloth", e); }
}
// each tick: a cloth on its way follows its goal like a damped spring, without overshoot and without the steps of the flag count; one that hangs still costs a comparison
function tickCloths(dt) {
  const K = CONFIG.FLAGS.CLOTH, w = K.FOLLOW;
  for (const f of flags) {
    if (!f.cloth || f.still) continue;
    if (f.goal.s !== f.skin && f.h <= K.FOOT) clothSkin(f, f.goal.s);      // the old colours came all the way down first
    const goal = f.goal.s !== f.skin ? 0 : f.goal.k * K.TRAVEL, x = clampN(f.h - goal, -2 * K.MAX / w, 2 * K.MAX / w), q = (f.v + w * x) * dt, e = Math.exp(-w * dt);
    f.v = (f.v - w * q) * e; f.h = clampN(f.h - x + (x + q) * e, 0, K.TRAVEL);
    if (Math.abs(f.h - goal) < K.EPS && Math.abs(f.v) < 1 && f.goal.s === f.skin) { f.h = goal; f.v = 0; f.still = true; }
    if (f.still ? f.h !== f.sentH : Math.abs(f.h - f.sentH) >= K.EPS) clothPut(f, false);
  }
}
// snap: at once (a new round, a reload)
function drawPole(f, snap, dt) {
  const w = poleTarget(f); f.goal = w;
  if (!f.cloth) { clothSkin(f, w.s); return; }      // nothing to move: the colours alone, the moment they change
  const K = CONFIG.FLAGS.CLOTH;
  if (snap || f.skin < 0) { clothSkin(f, w.s); f.h = w.k * K.TRAVEL; f.v = 0; f.still = true; clothPut(f, true); }
  else if (w.s !== f.skin || Math.abs(w.k * K.TRAVEL - f.h) > K.EPS) f.still = false;
}

// ------------------------------------------------------------------ phases
function onSides() { let n = 0; for (const p of players.values()) if (onSide(p) && !p.afk) n++; return n; }
function setActive(all) { game.small = !all; const S = CONFIG.FLAGS.SMALL_IDS; for (const f of flags) { f.active = all || S.includes(f.id) || !flags.some((q) => S.includes(q.id)); f.state = f.active ? "idle" : "locked"; } }
function startGame() {
  const P = CONFIG.PHASE, prep = game.rounds === 0 ? P.PREP_FIRST : P.PREP;
  Object.assign(game, { phase: "prep", phaseEnd: TNOW + prep, start: TNOW + prep, round: game.rounds + 1, over: false, overAt: 0, winner: 0, why: "", fallback: 0, flagAt: 0, growAt: 0, outTick: 0, end: null, empty: false, askAt: 0 });
  game.players = onSides(); game.full = CONFIG.TICKETS.BASE; setActive(game.players >= CONFIG.FLAGS.SMALL);
  for (const t of TEAMS) { game.tickets[t] = game.full; game.bleed[t] = 0; game.bleeding[t] = false; game.held[t] = 0; game.low[t] = 0; game.warned[t] = false; game.wave[t] = 0; }
  game.warned.final = false; feedLines.length = 0;
  Console.ServerCommand("mp_ignore_round_win_conditions 1");
  try { GameRules.SetRoundRemainingTime(P.ROUND + prep + 15); } catch (e) {}
  announce(null, "ROUND " + game.round, scoreLine(), "round", P.ANNOUNCE); sting("prep");
}
// the battle: tickets by the men a side has now, then everybody who waits deploys
// game.small: three flags and the rules of CONFIG.SMALL, until the outer flags open
function fullTickets(n) { const K = game.small ? CONFIG.SMALL : CONFIG.TICKETS; return K.BASE + K.PER * Math.ceil(n / 2); }
const bleedFrom = () => (game.small ? CONFIG.SMALL.BLEED_FROM : CONFIG.TICKETS.BLEED_FROM);
// people are still loading when the first battle starts: who joins while it is young, or when the outer flags open, adds his share to both sides. Never less
function growBattle() {
  if (!game.bots) lookForBots(); game.players = Math.max(game.players, onSides()); const more = fullTickets(game.players) - game.full; if (!(more > 0)) return;
  game.full += more; for (const t of TEAMS) { game.tickets[t] += more; lowFrom(t); } bump("grown", more);
}
// bots are the server's business (bot_add, bot_quota): the script never adds or kicks one. It looks once a round whether there are any; their roles (85_ai.js) run in that round or not
function lookForBots() { game.bots = [...players.values()].some((p) => p.bot && onSide(p)); }
// the warnings a side with this many tickets is already past: they are not said
function lowFrom(t) { game.low[t] = CONFIG.TICKETS.LOW.filter((m) => m >= game.tickets[t]).length; }
function beginBattle() {
  game.phase = "battle"; game.phaseEnd = 0; game.start = TNOW; game.players = onSides(); lookForBots();
  setActive(game.players >= CONFIG.FLAGS.SMALL); game.full = fullTickets(game.players);
  for (const t of TEAMS) { game.tickets[t] = game.full; lowFrom(t); game.wave[t] = TNOW + CONFIG.WAVE.FIRST + wavePeriod(t); }
  try { GameRules.SetRoundRemainingTime(CONFIG.PHASE.ROUND + 1); game.clock = true; } catch (e) { game.clock = false; }
  announce(null, CONFIG.TITLE, "", "round", P_ANN()); sting("go");
  log("round " + game.round + ": battle, " + game.players + " players, " + game.full + " tickets, flags " + flags.filter((f) => f.active).map((f) => f.id).join(""));
}
const P_ANN = () => CONFIG.PHASE.ANNOUNCE;
function teamScore(t) { let n; try { n = GameRules.GetTeamScore(t); } catch (e) {} return Number.isFinite(n) ? n : game.score[t]; }
const scoreLine = () => TEAM_NAME[CT] + " " + teamScore(CT) + " : " + teamScore(T) + " " + TEAM_NAME[T];
function announceTeam(team, title, sub, kind, secs, rank) { for (const q of players.values()) if (!q.bot && q.team === team) announce(q, title, sub, kind, secs, rank); }

// ------------------------------------------------------------------ waves: the dead of a side go together
function wavePeriod(team) {
  const W = CONFIG.WAVE; let n = 0; for (const r of roster) if (r.team === team && r.alive && r.p.deployed) n++;
  return Math.max(W.MIN, Math.min(W.CAP, W.BASE + W.PER * n) - (countHeld(team) >= W.HOLD_FLAGS ? W.HOLD_BONUS : 0));
}
function waveDeploy(team, earliest) {
  let at = earliest; const w = game.wave[team];
  if (game.phase === "prep") return Math.max(at, game.phaseEnd);
  if (CONFIG.WAVE.ON && w) { const L = wavePeriod(team); at = earliest <= w ? w : w + Math.ceil((earliest - w) / L - 1e-9) * L; }
  return at;
}
function tickWaves() {
  if (!CONFIG.WAVE.ON) return;
  for (const t of TEAMS) if (TNOW >= game.wave[t]) { const due = game.wave[t]; game.wave[t] = TNOW + wavePeriod(t); for (const q of players.values()) if (q.team === t && !q.deployed && q.deployAt > due + 0.1) q.deployAt = waveDeploy(t, Math.max(TNOW, q.readyAt || 0)); }
}

// ------------------------------------------------------------------ flags. Only men on foot count: seated men neither capture nor block
function tickFlags(dt) {
  const F = CONFIG.FLAGS;
  for (const f of flags) { f.n[T] = 0; f.n[CT] = 0; }
  for (const r of roster) {
    const was = r.p.here; r.p.here = "";
    if (r.p.seat && !r.p.bot && r.alive && r.p.deployed && !r.p.hudp.hints.has("capfoot") && flags.some((f) => f.active && f.owner !== r.team && inFlag(f, r.pos))) hintOnce(r.p, "capfoot", "GET OFF TO TAKE IT");
   
    if (!r.alive || r.p.seat || !r.p.deployed || r.p.afk || r.team < T) continue;
    for (const f of flags) if (f.active && inFlag(f, r.pos)) { f.n[r.team]++; r.p.here = f.id; r.p.hereT = was === f.id ? r.p.hereT + dt : 0; break; }
  }
  if (game.phase !== "battle") { for (const f of flags) drawPole(f, false, dt); return; }
  for (const f of flags) {
    if (!f.active) continue;
    const nT = f.n[T], nC = f.n[CT], team = nT > nC ? T : nC > nT ? CT : 0, step = Math.min(F.CAP_MEN, Math.abs(nT - nC)) * dt / F.CAP_WORK;      // the men one side has more
    if (nT && nT === nC) f.state = "contested";
    else if (team && team !== f.owner) {
      f.state = "capturing";
      if (f.capTeam && f.capTeam !== team && f.prog > 0) { f.prog -= step; if (f.prog <= 0) { f.prog = 0; f.capTeam = team; } }
      else {
        f.capTeam = team; f.prog += step;
        if (f.owner && TNOW - f.underAt > F.UNDER_GAP) { f.underAt = TNOW; underAttack(f); }
        if (f.prog >= 1) captureFlag(f, team);
      }
    } else if (f.prog > 0) { f.state = "reverting"; f.prog = Math.max(0, f.prog - (team ? 3 : 1) * F.DECAY * dt); if (f.prog <= 0) f.capTeam = 0; }
    else f.state = "idle";
    drawPole(f, false, dt);
  }
}
// in the middle of the screen only for those who can do something about it; everybody has the strip and the feed
function underAttack(f) {
  const text = letterOf(f) + " UNDER ATTACK"; feed(text, f.owner === T ? "e" : "w");
  for (const r of roster) if (!r.p.bot && r.team === f.owner && r.p.deployed && dist2(r.pos, f.pos) < CONFIG.FLAGS.ATTACK_R) announce(r.p, text, "", "warn", 2.5, 0);
}
function captureFlag(f, team) {
  const prev = f.owner; f.prev = prev; f.owner = team; f.open.at = -99; f.prog = 0; f.capTeam = 0; f.state = "idle"; f.changes++;
  const takers = [...players.values()].filter((p) => p.team === team && p.here === f.id).sort((a, b) => b.hereT - a.hereT);      // who has stood in it longest comes first
  for (const p of takers) { p.caps++; srvEvent(p, "capture"); }
  stats.captures++; stats.capsBy[f.id] = (stats.capsBy[f.id] || 0) + 1;
  for (const q of players.values()) if (!q.bot) announce(q, letterOf(f) + (q.team === team ? " TAKEN" : q.team === prev ? " LOST" : " TAKEN BY " + TEAM_NAME[team]), "", q.team === team ? "good" : "bad", 3, 1);
  sting(team === T ? "cap_e" : "cap_w"); log(TEAM_NAME[team] + " took " + letterOf(f) + " " + f.name);
  runHook("onFlag", f, team, takers);
}
// a kill beside an own flag, either man near it, is a defence
function flagDefence(a, apos, vpos, air) {
  const R = CONFIG.FLAGS.DEFEND_R;
  for (const f of flags) if (f.active && f.owner === a.team && ((apos && dist2(apos, f.pos) < R) || (vpos && dist2(vpos, f.pos) < R))) { a.defs++; if (!air) stkAdd(a, STK.DEFEND); srvEvent(a, "defend"); bump("defends"); return true; }
  return false;
}

// ------------------------------------------------------------------ tickets
function loseTicket(team, n) {
  if (game.phase !== "battle" || !onSide({ team }) || !(n > 0)) return;
  if (game.tickets[otherTeam(team)] <= 0 && TICK > game.outTick) return;      // the other side ran out first: the round is lost for them, though it is ended only at the next look
  const was = game.tickets[team], K = CONFIG.TICKETS; game.tickets[team] = Math.max(0, was - n); stats.lost[team] += was - game.tickets[team]; if (was > 0 && !game.tickets[team]) game.outTick = TICK;
  while (game.low[team] < K.LOW.length && game.tickets[team] <= K.LOW[game.low[team]]) {
    const m = K.LOW[game.low[team]++]; if (game.tickets[team] <= 0) continue;
    feed(TEAM_NAME[team] + ": " + m + " TICKETS LEFT", team === T ? "e" : "w");
    if (m === K.LAST) { announceTeam(team, m + " TICKETS LEFT", "", "warn", 4, 3); announceTeam(otherTeam(team), TEAM_NAME[team] + ": " + m + " LEFT", "", "good", 4, 3); sting("last"); }
  }
}
function ownTickets(team) { return clampN(game.tickets[team] / Math.max(1, game.full), 0, 1); }
function tickTickets(dt) {
  if (game.over) { tickRoundEnd(); return; }
  if (game.phase === "prep" && TNOW >= game.phaseEnd) beginBattle();
  if (game.phase !== "battle") return;
  tickWaves();
  const K = CONFIG.TICKETS, F = CONFIG.FLAGS;
  // the server stood empty: the first man there starts an old battle anew
  if (![...players.values()].some(onSide)) game.empty = true;
  else if (game.empty) {                         // CS2 is asked first: only its own restart brings broken walls, panes and props back. If it does not come the script starts alone
    if (TNOW - game.start < K.YOUNG) game.empty = false;
    else if (!game.askAt) { game.askAt = TNOW; log("people again after an empty server: a new round"); Console.ServerCommand("mp_restartgame 1"); }
    else if (TNOW - game.askAt > K.ASK) { log("CS2 made no new round: the script restarts its own"); resetRound(true); return; }
  }
  if (TNOW - game.start < K.YOUNG || onSides() >= 2 * game.players) growBattle();      // later on only when twice as many are there
  if (flags.some((f) => !f.active)) {            // more men came: the outer flags open, and stay open for this round
    if (onSides() < F.SMALL) game.growAt = 0;
    else if (!game.growAt) game.growAt = TNOW;
    else if (TNOW - game.growAt > F.GROW_WAIT) { setActive(true); growBattle(); announce(null, "ALL FLAGS OPEN", "", "round", P_ANN()); }
  }
  for (const t of TEAMS) game.held[t] = countHeld(t);
  for (const t of TEAMS) {
    const over = game.held[otherTeam(t)] - (bleedFrom() - 1), on = over > 0;
    if (on) { game.bleed[t] += over * (game.small ? CONFIG.SMALL.BLEED : K.BLEED) * game.players / 2 * dt / 60; if (game.bleed[t] >= 1) { const k = Math.floor(game.bleed[t]); game.bleed[t] -= k; stats.bleed[t] += k; loseTicket(t, k); } }
    if (on !== game.bleeding[t]) { game.bleeding[t] = on; if (on) announceTeam(t, "LOSING TICKETS", "", "warn", 3, 1); }
  }
  const left = CONFIG.PHASE.ROUND - (TNOW - game.start);
  if (!game.warned.final && left <= CONFIG.PHASE.FINAL && left > 0) { game.warned.final = true; announce(null, Math.round(CONFIG.PHASE.FINAL / 60) + " MINUTES LEFT", "", "warn", 4); }
  if (game.tickets[T] <= 0 || game.tickets[CT] <= 0 || left <= 0) endGame();
}

// ------------------------------------------------------------------ round end
const playerScore = (q) => q.rk + 3 * q.caps + 2 * q.defs;
function endGame() {
  const P = CONFIG.PHASE, a = game.tickets[T], b = game.tickets[CT];
  const w = a !== b ? (a > b ? T : CT) : game.held[T] !== game.held[CT] ? (game.held[T] > game.held[CT] ? T : CT) : 0;
  Object.assign(game, { over: true, overAt: TNOW, winner: w, phase: "end", phaseEnd: TNOW + P.END, fallback: 0, why: !w ? "draw" : a <= 0 || b <= 0 ? "tickets" : a !== b ? "time" : "flags" });
  game.rounds++; if (w) game.score[w]++;
  stats.results.push({ secs: Math.round(TNOW - game.start), winner: w, e: a, w: b, full: game.full, why: game.why }); if (stats.results.length > 50) stats.results.shift();
  const top = [...players.values()].filter(onSide).sort((x, y) => playerScore(y) - playerScore(x)).slice(0, 5).map((q) => ({ name: q.name, team: q.team, kills: q.rk, caps: q.caps, score: playerScore(q) }));
  game.end = { title: w ? TEAM_NAME[w] + " WINS" : "DRAW", sub: TEAM_NAME[T] + " " + a + " : " + b + " " + TEAM_NAME[CT], top };
  game.reason = w === T ? CSRoundEndReason.TERRORISTS_WIN : w === CT ? CSRoundEndReason.CTS_WIN : CSRoundEndReason.DRAW;
  srvRoundWon(w); sting(w === T ? "win_e" : w === CT ? "win_w" : "draw");
  log("round over: " + game.end.title + " (" + game.end.sub + ", " + game.why + ")");
  Console.ServerCommand("mp_ignore_round_win_conditions 0");
  try { if (w) GameRules.AddTeamScore(w, 1); } catch (e) {}
  try { GameRules.TerminateRound(game.reason, P.END); } catch (e) { logErr("TerminateRound", e); }
}
// CS2 made no new round (warmup, a plugin): ask the map, then restart alone
function tickRoundEnd() {
  const P = CONFIG.PHASE, d = TNOW - game.overAt;
  if (game.fallback === 0 && d > P.RESTART_FALLBACK) { game.fallback = 1; log("no new round after " + P.RESTART_FALLBACK + " s: asking the map"); fire(CONFIG.PARAMS, "FireWinCondition", game.reason); try { GameRules.SetRoundRemainingTime(1); } catch (e) {} }
  if (game.fallback === 1 && d > P.SELF_RESET) { game.fallback = 2; log("still no new round: the script restarts its own"); resetRound(true); }
}

// ------------------------------------------------------------------ medi-shots at the flags
function loadStations() {
  const A = CONFIG.AID;
  if (A.ON) for (const [id, at] of Object.entries(LAYOUT.aid || {})) prAdd({ id: "aid" + id, kind: "aid", pos: arr3(at), r: A.R, prio: 30, can: (p) => ((flagById(id) || {}).owner === p.team && TNOW - p.aidAt >= A.COOLDOWN && !hasAid(p) ? "MEDKIT" : ""), use: giveAid });
}
// asked only for a man who stands at the case, 8 times a second
function hasAid(p) { const r = rosterAt[p.slot]; try { return !!r && !!r.pawn && !!r.pawn.FindWeapon(CONFIG.AID.ITEM); } catch (e) { return false; } }
function giveAid(p, pawn) {
  if (hasAid(p)) return;
  give(pawn, CONFIG.AID.ITEM, false); p.aidAt = TNOW; bump("aids");
}
// a hurt bot beside an own aid place is healed by the script: its brain never uses a medi-shot
function tickBotAid() {
  const A = CONFIG.AID; if (!A.ON || !LAYOUT.aid) return;
  for (const r of roster) {
    if (!r.p.bot || !r.alive || !r.p.here || !r.pawn || ((TICK >> 3) + r.slot) % 8 !== 0 || TNOW - r.p.aidAt < A.COOLDOWN) continue;
    const f = flagById(r.p.here), at = LAYOUT.aid[r.p.here]; if (!f || f.owner !== r.team || !at || dist2(r.pos, arr3(at)) > f.r) continue;
    try { const h = r.pawn.GetHealth(); if (h > 0 && h < A.BOT_HP) { r.pawn.SetHealth(Math.min(100, h + A.BOT_HEAL)); r.p.aidAt = TNOW; bump("botAids"); } } catch (e) {}
  }
}
mod({ name: "conquest", order: 20, load() { loadFlags(); loadStations(); }, tick(dt) { tickCloths(dt); if ((TICK & 7) === 3) tickBotAid(); } });
