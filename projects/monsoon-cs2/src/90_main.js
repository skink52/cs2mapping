// ------------------------------------------------------------------ 90_main: think loop, per-player tick, events, chat, damage guard
const stats = { rounds: 0, ringOut: 0, gunShots: 0, rockets: 0, fired: 0, shells: 0, beehive: 0, missions: 0, captures: 0, flights: 0, landings: 0, heliLost: 0, heliDamage: 0, gunsDisabled: 0,
                repairs: 0, mountUses: 0, leash: 0, blocked: 0, aiPilots: 0, aiGunners: 0, aiCrews: 0, aiShots: 0, aiStrafes: 0, aiLandings: 0, aiGunTicks: 0,
                ticks: 0, ms: 0, msMax: 0, mod: {}, modTicks: 0,
                // review pass 1: what happened, by source and by feature (the mock's coverage table and test/sim_balance.mjs read these)
                killsBy: {}, killsOn: {}, deaths: 0, heliDmgBy: {}, heliLostBy: {}, heliLives: [], gunsDisabledBy: {}, capturesBy: {}, results: [],
                feed: 0, smokeBlocked: 0, smokes: 0, beltReloads: 0, rocketHeliHits: 0, heliGuard: 0, padRepairs: 0, padRearms: 0, recalls: 0, ditched: 0,
                hardLandings: 0, crashLandings: 0, softWall: 0, wrecksCleared: 0, ropes: 0, jumps: 0, beehiveShots: 0, shellHits: 0, missionShells: 0, missionHits: 0,
                flashes: 0, foAssists: 0, kitDenied: 0, flagSpawns: 0, spawnAboard: 0, spawnGuard: 0, afk: 0, joins: 0, lateJoins: 0, perfLines: 0, sanitised: 0,
                teamSwitches: 0, reloads: 0, roleDeferred: 0, botRockets: 0, heliLostTeam: { 2: 0, 3: 0 }, heliLivesTeam: { 2: [], 3: [] }, bleedOn: { 2: 0, 3: 0 }, crashSurvivors: 0,
                // review 2
                departed: 0, hudActivates: 0, fetched: 0,
                // review 3
                aiHeliSwaps: 0, botTakeovers: 0, botReleases: 0, crewReleased: 0, heliHeld: 0, botsVotes: 0, botsSet: 0, botGoals: {},
                // playtest 1
                impactPuffs: 0, pilotGunShots: 0, helps: 0,
                // batch G: requisition and the armory (25_weapons)
                reqEarned: 0, reqBy: {}, reqCapped: 0, reqDenied: 0, unlocks: 0, unlockBy: {}, botBuys: 0, ledgerRestores: 0, assists: 0, armoryOpens: 0, atShots: 0,
                // overhaul 1 (game track): defences, class picks, bipods, dummy-gun damage refused, help pages, fire missions refused to non-RTOs
                defends: 0, classPicks: 0, bipods: 0, dummyBlocked: 0, helpPages: 0, rtoDenied: 0,
                // overhaul 2 (integration): guided missiles (30_heli) - launched, locked / command guided, hits, on helicopters, by the
                // proximity fuze, targets lost behind cover, re-armed on a pad
                missiles: 0, mslLocked: 0, mslCommand: 0, mslHits: 0, mslHeliHits: 0, mslProx: 0, mslLost: 0, mslRearms: 0 };
let roster = [];
// bot takeover (Instance.OnBotControl): human slot -> { bot: bot slot, pawn }, and bot slot -> human slot while he plays it
const botCtl = new Map(), botTaken = new Map();
const rosterAt = new Array(64).fill(null);
let lastTick = 0, perfAt = 0, perfTicks = 0, perfMs = 0, perfMax = 0, tickNo = 0;
const clock = typeof performance !== "undefined" && performance && typeof performance.now === "function" ? () => performance.now() : () => Date.now();
// (overhaul 6, S1) think time per module: stats.mod[name] = total ms, stats.modTicks = ticks counted. One clock() per section and one per
// player (the player's time goes to what he was doing: lobby, seat, mount, bot, foot, dead; skin = applySkin alone). The perf line names
// the four biggest; test/mock.mjs prints the whole table. CONFIG.PERF_MODULES false: nothing is timed.
let modT = 0, modOn = true;
function modLap(name) { const t = clock(); stats.mod[name] = (stats.mod[name] || 0) + (t - modT); modT = t; }
function modAdd(name, ms) { stats.mod[name] = (stats.mod[name] || 0) + ms; }
function playerMod(r) { const p = r.p; return !r.alive ? "p.dead" : (r.team !== T && r.team !== CT) ? "p.spec" : !p.deployed ? "p.lobby" : p.heli ? (p.bot ? "p.seat.ai" : "p.seat") : p.mount >= 0 ? "p.mount" : p.bot ? "p.bot" : "p.foot"; }
try { globalThis.__mvDebug = { VERSION, CONFIG, players, helis, guns, flags, game, stats, missions, flashes, shells, rockets, mounts, smokes, crateLocal,
                               fn: { fireGun, setTarget, damageHeli, disableGun, callMission, feed, flagOpen, spawnChoices, velHold, simOn, applyClass, setKit, fireMissile, mslCfg, applySkin, skinList, uiClass, giveAid, reqAffordable, classLimit, classFree, crateRequest, crateGone, kitOpen, costOf, armoryLines, reqEarn, classLocked, reqResupply, botBuy, classMenuLines, classLine, crateKey, tickCrates, refillAmmo, stealTarget, tickSteal, stealHeli, unsteal, tickStolen, crateDrop, reqLifeEnd, setModelSafe, skinSafe, skinFlush, stow, seatKnife, unseat, airframeOpen },
                               srv, crateHooks, crates }; } catch (e) {}

// forget what a player was sitting in without touching a pawn (death, respawn, disconnect, the slot changing hands)
function dropSeats(p) {
  if (p.heli) { const s = p.heli.seats[p.seat]; if (s && s.slot === p.slot) s.slot = -1; if (p.seat === 0) p.heli.ai = null; p.heli = null; p.seat = -1; }
  if (p.heldGun) { p.heldLast = p.heldGun; p.heldLastAt = now(); }      // (a death drops it: OnWeaponDrop removes it from the world)
  p.heldGun = "";                               // (the dummy MG went with the pawn; integration: it was left set after a death aboard)
  if (p.mount >= 0) { const m = mounts[p.mount]; if (m && m.user === p.slot) m.user = -1; p.mount = -1; }
  if (p.board) { const g = guns[p.team] && guns[p.team][p.crew]; if (g && g.aimer === p.slot) { g.aimer = -1; if (g.fireBy === p.slot) g.fireBy = -1; } p.board = false; if (p.role !== "artillery") p.crew = -1; }   // (overhaul 4, track A: a human's crew index is only "at that sight")
  restoreCamera(p);
  dropCarry(p);
  p.holdKind = ""; p.holdT = 0; p.ropeUntil = 0;
}
// out of everything a side owns: seats, AI role, gun crew, helicopter, fire missions (a team change, spectating, leaving)
function leaveTeam(p, pawn) {
  let alive = false; try { alive = !!pawn && pawn.IsAlive(); } catch (e) {}
  if (alive) unseat(p, pawn, "role");
  if (p.aiRole) {
    if (alive) aiRelease(p, false);
    else { const g = guns[p.team] && guns[p.team][p.crew]; if (p.aiRole === "crew" && g) { g.ai = null; g.extraSigma = 0; } p.aiRole = ""; p.aiGun = null; }
  }
  dropSeats(p);
  leaveCrew(p);
  if (p.team) leaveHeliRole(p);
  crateDropAll(p.slot); p.steal = null;            // (S3) his ammo crate goes with him; a steal hold ends
  for (const team of TEAMS) for (let i = missions[team].length - 1; i >= 0; i--) if (missions[team][i].owner === p.slot) dropMission(team, i);
  if (alive) { hidePawn(p, pawn, false); freeze(p, pawn, false); }
  p.role = null; p.team = 0; p.deployed = false; p.kit = "rifle"; p.kitNext = ""; p.spawnSel = "base"; p.waitRole = ""; p.afk = false; p.here = ""; p.goal = "";
}
function forgetPlayer(p) {
  reqRemember(p);                              // points and unlocks wait under his name (25_weapons)
  endBotControl(p.slot);
  const hs = botTaken.get(p.slot); if (hs !== undefined) endBotControl(hs);
  leaveTeam(p, undefined);
  // (overhaul 4 integration) his shells, rockets and missiles still in the air credit nobody: a newcomer in the same slot got the kill,
  // the knocked-out gun and the defence they scored a second later (mock weapons: "a stranger in his slot got his points (25)")
  for (const sh of shells) { if (sh.firer === p.slot) sh.firer = -1; if (sh.loader === p.slot) sh.loader = -1; if (sh.fo === p.slot) sh.fo = -1; }
  for (const r of rockets) if (r.slot === p.slot) r.slot = -1;
  players.delete(p.slot);
}
function buildRoster() {
  roster = [];
  for (let s = 0; s < 64; s++) {
    rosterAt[s] = null;
    let ctl = Instance.GetPlayerController(s), pawn;
    let alive = false, team = 0, pos = null;
    if (ctl && botTaken.size && botTaken.has(s)) continue;      // a bot a human has taken over: the human's record plays its pawn, the bot's waits
    if (ctl) {
      const bc = botCtl.size ? botCtl.get(s) : undefined;
      if (bc) { let ok = false; try { ok = !!live(bc.pawn) && bc.pawn.IsAlive(); } catch (e) {} if (ok) pawn = bc.pawn; else endBotControl(s); }
      if (!pawn) { try { pawn = live(ctl.GetPlayerPawn()); } catch (e) { pawn = undefined; } }
      if (pawn) { try { alive = pawn.IsAlive(); team = pawn.GetTeamNumber(); if (alive) pos = pawn.GetAbsOrigin(); } catch (e) { alive = false; } }
      if (alive && !finiteV(pos)) alive = false;
      // CS2 can leave a departed player's controller in the slot (IsConnected false), often with no disconnect event (a bot kicked
      // by bot_quota fill for a joining human). Its record kept its AI role, gun crew seat and helicopter, so the team's AI pilot /
      // crew never came back, and a departed human still counted as a human (review 2). A live pawn is someone who is here.
      if (!alive) { let on = true; try { on = ctl.IsConnected(); } catch (e) {} if (!on) { ctl = undefined; if (players.has(s)) stats.departed++; } }
    }
    if (!ctl) { const old = players.get(s); if (old && (old.ctl || old.team)) forgetPlayer(old); continue; }
    let p = P(s);
    if (p.ctl !== ctl) {                       // a slot can change hands with no disconnect event
      if (p.ctl) { forgetPlayer(p); p = P(s); }
      p.ctl = ctl; p.seenAt = TNOW || now();
      try { p.bot = ctl.IsBot(); } catch (e) { p.bot = false; }
      try { p.name = String(ctl.GetPlayerName() || ""); } catch (e) { p.name = ""; }
      reqRestore(p);
      stats.joins++; if (game.start && !game.over && TNOW - game.start > 30 && !p.bot) stats.lateJoins++;
      if (!p.bot) hudReset(p);                 // whatever the last player in this slot had on screen
    }
    // a dead or spectating player who left the side: their seats and roles go back at once (a live one is handled in thinkPlayer)
    if (p.team && !alive) { let ct = p.team; try { ct = ctl.GetTeamNumber(); } catch (e) {} if (ct !== p.team) { stats.teamSwitches++; leaveTeam(p, pawn); } }
    const r = { slot: s, p, pawn, alive, team, pos, seated: !!p.heli, bot: p.bot };
    roster.push(r); rosterAt[s] = r;
  }
}

// ------------------------------------------------------------------ rounds
function clearWorld(soft) {
  for (const r of rockets) if (soft && r.ent) parkEnt(r.ent, r.i);
  rockets.length = 0;
  for (const tr of tracers) if (soft) parkEnt(tr.ent, tr.i);
  tracers.length = 0;
  for (const sh of shells) if (soft && sh.ent) parkEnt(sh.ent, 70 + sh.ei);
  shells.length = 0;
  for (const s of smokes) if (soft) fire("mv_smoke_fx_" + s.i, "Stop");
  smokes.length = 0;
  if (soft) for (const team of TEAMS) while (missions[team].length) dropMission(team, 0);
  crateDropAll();                                  // (S3) the ammo crates end with the round
  for (const p of players.values()) p.steal = null;
}
// a new round. CS2 re-creates the map entities (hard); when CS2 never restarted, the script resets the same entities itself (soft).
function resetRound(soft) {
  TNOW = now();
  stats.rounds++;
  for (const p of players.values()) {
    const pawn = pawnOf(p.slot);
    if (soft && pawn) { try { unseat(p, pawn, "deploy"); freeze(p, pawn, false); hidePawn(p, pawn, false); } catch (e) {} }
    dropSeats(p);
    p.role = null; p.crew = -1; p.aiRole = ""; p.aiGun = null; p.goal = ""; p.waitRole = ""; p.carrying = ""; p.carryEnt = -1;
    p.deployed = false; p.deployAt = TNOW + CONFIG.LOBBY_FIRST; p.waveFrom = 0; p.here = ""; p.msnSel = -1; p.board = false; p.mount = -1; p.protectUntil = 0;
    p.ringOutAt = 0;                               // (integration round 2) a new round: no out-of-area timer carried from the last one
    p.fired = 0; p.hits = 0; p.missions = 0; p.atReadyAt = 0; p.atGiveAt = 0; p.afk = false; p.afkAt = TNOW;
    p.rk = 0; p.caps = 0; p.defs = 0; p.rdeaths = 0; p.endShown = false; p.sightOn = false; p.bipod = false; p.bipodT = 0; p.lobbyAt = TNOW;
    p.aidAt = -999; p.aidPend = null; p.aidBotAt = 0;                      // (overhaul 2) a new round: the aid stations are ready again
    p.brgTok = 0; p.brgStreak = 0; p.lastHit = null;                         // (overhaul 4 fix pass) a barrage is earned in the round it is fired
    reqNewRound(p);
    if (soft && pawn) { setTint(p, pawn, 255); let a = false; try { a = pawn.IsAlive(); } catch (e) {} if (a) toLobby(p, pawn); }
  }
  clearWorld(soft);
  srvRound();                                   // (overhaul 6, S1) the plugin ends the unlocks and carries the points too
  botCtl.clear(); botTaken.clear();             // a new round ends every takeover (CS2 respawns everyone in his own pawn)
  if (soft && points) {
    for (const h of allHelis) { unsteal(h); for (const s of h.seats) s.slot = -1; h.owner = -1; h.yieldTo = -1; h.ai = null; h.inp = null; setEngine(h, false); setDust(h, false); hideWreck(h); if (h.ent) respawnHeli(h); h.rotorSpeed = 0; }
    for (const team of TEAMS) {
      flashes[team].length = 0;
      for (const g of guns[team]) { g.loaded = []; g.target = null; g.lay = "idle"; g.disabledUntil = 0; g.crew = []; g.aimer = -1; g.loader = -1; g.salvo = 0; g.impacts = []; g.ai = null; g.extraSigma = 0; g.yaw = g.yaw0; g.pitch = 0; g.cooldown = 0; g.fireBy = -1; g.autoAt = 0; g.mission = -1; g.pick = team === T ? "rocket" : "he"; }
    }
    for (const m of mounts) m.user = -1;
    for (const f of flags) { f.owner = 0; f.prog = 0; f.capTeam = 0; f.contested = false; f.skin = -1; f.pose = -1; drawPole(f, true); }
  } else {
    entCache.clear(); missing.clear(); points = null; hudEnt = undefined;
  }
  for (const p of players.values()) hudReset(p);
  startGame();
  directorAt = 0;
}
// back to the briefing room (only needed when the script restarts its own round: CS2 respawns everyone on a real one)
function toLobby(p, pawn) {
  try { pawn.Reset(); } catch (e) {}
}

// ------------------------------------------------------------------ think
function think() {
  const t0 = clock();
  TNOW = now();
  let dt = TNOW - lastTick; lastTick = TNOW;
  if (!(dt > 0) || dt > 0.1) dt = 1 / 64;
  Instance.SetNextThink(TNOW);               // scheduled first: an exception below can't stop the script for the rest of the round
  tickNo++;
  modOn = CONFIG.PERF_MODULES !== false; modT = t0;
  try {
    if (!points) { loadPoints(); if (!game.start || game.over) startGame(); }
    buildRoster();
    if (modOn) modLap("roster");
    tickDirector();
    if (modOn) modLap("director");
    for (const h of allHelis) if (h.ai) tickAIPilot(h, dt);
    if (modOn) modLap("ai.pilot");
  } catch (e) { logErr("world (pre)", e); if (!points) return; }
  try { if (typeof srvTick === "function") srvTick(); } catch (e) { logErr("server bridge", e); }
  if (modOn) modLap("bridge");
  for (const r of roster) {
    try { thinkPlayer(r, dt); } catch (e) { logErr("player " + r.slot, e); }
    if (modOn) modLap(playerMod(r));
  }
  for (const h of allHelis) { try { tickHeli(h, dt); } catch (e) { logErr("helicopter " + h.tag, e); } }
  if (modOn) modLap("heli");
  // every world system in its own try: one that throws every tick (an engine call CS2 refuses) no longer starves the ones after it.
  // Flags and tickets run first: they are the game (playtest 1).
  try { if (TNOW >= game.flagAt) { const C = CONFIG.CONQUEST; tickFlags(game.flagAt ? Math.min(1, C.TICK + (TNOW - game.flagAt)) : C.TICK); game.flagAt = TNOW + C.TICK; } } catch (e) { logErr("flags", e); }
  try { tickTickets(dt); } catch (e) { logErr("tickets", e); }
  if (modOn) modLap("flags");
  for (const team of TEAMS) for (const g of guns[team]) { try { if (g.ai) tickAICrew(g); tickGun(g, dt); } catch (e) { logErr("gun " + g.tag, e); } }
  if (modOn) modLap("arty.guns");
  try { tickShells(); } catch (e) { logErr("shells", e); }
  try { tickRockets(dt); } catch (e) { logErr("rockets", e); }
  try { tickTracers(dt); tickSmokes(); } catch (e) { logErr("tracers", e); }
  if (modOn) modLap("projectiles");
  try { tickMissions(); } catch (e) { logErr("missions", e); }
  try { tickCrates(); } catch (e) { logErr("crates", e); }
  try { tickStolen(); } catch (e) { logErr("stolen", e); }
  try { tickAmbient(); tickSay(); } catch (e) { logErr("ambient", e); }
  if (modOn) { modLap("missions+ambient"); stats.modTicks++; }
  // script time, once a minute
  const ms = clock() - t0;
  stats.ticks++; stats.ms += ms; if (ms > stats.msMax) stats.msMax = ms;
  perfTicks++; perfMs += ms; if (ms > perfMax) perfMax = ms;
  if (TNOW - perfAt >= CONFIG.PERF_LOG) {
    if (perfAt) {
      let humans = 0, flying = 0; for (const r of roster) if (!r.bot) humans++; for (const h of allHelis) if (h.state === "flying") flying++;
      stats.perfLines++;
      log("perf: " + (perfMs / Math.max(1, perfTicks)).toFixed(3) + " ms/tick avg, " + perfMax.toFixed(2) + " ms max, " + perfTicks + " ticks, " + (hudCalls / Math.max(1, perfTicks)).toFixed(1) +
          " HUD calls/tick, " + roster.length + " players (" + humans + " human), " + flying + " flying, " + rockets.length + " rockets, " + shells.length + " shells, tickets " +
          game.tickets[T] + "/" + game.tickets[CT] + ", flags " + flags.map((f) => f.id + (f.owner === T ? "t" : f.owner === CT ? "c" : "-") + (f.prog > 0 ? Math.round(f.prog * 100) : "")).join(" ") +
          ", HUD fails " + hudFails + ", errors " + errCount + (modOn ? ", top " + modTop(4) : ""));
    }
    perfAt = TNOW; perfTicks = 0; perfMs = 0; perfMax = 0; hudCalls = 0;
  }
}
// "p.foot 0.081 heli 0.064 ..." ms per tick, biggest first (since the map started)
function modTop(n) {
  const k = Math.max(1, stats.modTicks);
  return Object.entries(stats.mod).sort((a, b) => b[1] - a[1]).slice(0, n).map(([m, v]) => m + " " + (v / k).toFixed(3)).join(" ");
}
// a human who has not pressed a key, turned or stepped for AFK.TIME: their seat goes back to the team, they stop counting toward
// flags, kit limits and the "enough humans" test of the AI. Any input brings them back (the role returns at the next deploy).
function tickAfk(p, pawn, r, held) {
  const A = CONFIG.AFK;
  if (held) p.afkAt = TNOW;
  if (TNOW >= p.afkCheck) {
    p.afkCheck = TNOW + A.EVERY;
    const e = eyeOf(pawn), k = Math.round(e.yaw * 2) * 1000 + Math.round(e.pitch * 2);
    if (k !== p.afkEye) { p.afkEye = k; p.afkAt = TNOW; }
    if (!p.heli) { if (!p.afkPos || dist2(r.pos, p.afkPos) > A.MOVE) { p.afkPos = r.pos; p.afkAt = TNOW; } }
  }
  if (p.afkAt === TNOW) { if (p.afk) { p.afk = false; toast(p, "WELCOME BACK", 2); } return; }
  if (!p.afk && TNOW - p.afkAt >= A.TIME) { p.afk = true; stats.afk++; toast(p, "AFK: SEAT RELEASED", 4); }
  if (!p.afk) return;
  if (p.board) leaveBoard(p, pawn);
  if (p.mount >= 0) leaveMount(p, pawn);
  if (p.heli && p.heli.landed) leaveHeli(p, pawn, "");            // an AFK pilot's helicopter settles by itself first (no input)
  if (!p.heli && p.role !== "infantry") setRole(p, "infantry", p.team);
  if (!p.heli && !p.bot && ownHeli(p)) leaveHeliRole(p);           // (overhaul 4, track A: an AFK PILOT keeps the class, not the airframe)
}
function lobby(p, pawn, team, pressed) {
  if (p.hidden || p.moveNone) { hidePawn(p, pawn, false); freeze(p, pawn, false); }      // nobody waits in the briefing room shrunk or frozen
  if (p.tint !== 255) setTint(p, pawn, 255);
  if (!p.role) chooseRole(p, team);
  // prep: the whole side waits for the assault (overhaul 1); a respawn waits for its side's wave (OnPlayerReset)
  if (game.phase === "prep" && !game.over && p.deployAt < game.phaseEnd) p.deployAt = game.phaseEnd;
  if (p.bot) { if (TNOW >= p.deployAt) deploy(p, pawn); return; }
  if (p.role === "infantry") {
    // (S3) the class card: once a round on arrival in the briefing room (then at every pick), so every soldier sees what each class does
    if (p.cardRound !== stats.rounds && hudReady(p) && TNOW - p.lobbyAt > 0.5) { p.cardRound = stats.rounds; classCard(p, p.cls, ""); }
    const ch = spawnChoices(p);
    if (pressed & CSInputs.RELOAD) p.spawnSel = ch[(Math.max(0, ch.indexOf(p.spawnSel)) + 1) % ch.length];
    // the class picker: MOUSE1 next, MOUSE2 previous (not in the first half second: a key still held from the last life)
    if (TNOW - p.lobbyAt > 0.5 && (pressed & (CSInputs.ATTACK | CSInputs.ATTACK2))) { if (pickClass(p, (pressed & CSInputs.ATTACK) ? 1 : -1)) stats.classPicks++; }
  }
  // (S2 review A2: the plan's "bought with a key in the lobby") the armory card in the briefing room too: F opens it / next line, E buys.
  // A rifle / AWP bought here is his kit at the deploy (with its class), the pilot seat makes him PILOT at once, the pouch fills at deploy.
  let lp = "";
  if (CONFIG.REQ.ON && (team === T || team === CT) && TNOW - p.lobbyAt > 0.5) {
    lp = tickArmory(p, pawn, pressed);
    if (!lp && reqAffordable(p)) lp = "F  ARMORY";
  }
  drawBrief(p, team);
  drawReq(p);
  if ((tickNo + p.slot) % 16 === 0) { drawFeed(p); drawObjective(p); }         // the round's state while waiting (overhaul 1)
  hClass(p, "mv_status", "show", false);
  if (lp) hText(p, "mv_prompt_text", lp);
  hClass(p, "mv_prompt", "show", !!lp);
  hClass(p, "mv_toast", "show", TNOW < p.toastUntil);
  if (TNOW >= p.deployAt) { hClass(p, "mv_brief", "show", false); deploy(p, pawn); }
}
function commonHud(p, prompt) {
  hText(p, "mv_prompt_text", prompt); hClass(p, "mv_prompt", "show", !!prompt);
  hClass(p, "mv_toast", "show", TNOW < p.toastUntil);
  hClass(p, "mv_banner", "show", TNOW < p.bannerUntil);
}
function kitStationNear(p, pos) {
  for (const k of points.kit) {
    if (dist2(pos, k.pos) > CONFIG.STATION_RADIUS || Math.abs(pos.z - k.pos.z) > 100) continue;
    if (k.team ? k.team === p.team : (flagById(k.flag) || {}).owner === p.team) return k;
  }
  return null;
}
function thinkPlayer(r, dt) {
  const p = r.p, pawn = r.pawn;
  if (!p.bot) hClass(p, "mv_info", "show", TNOW < p.infoUntil);
  // the overhaul panels' timers for players who never reach drawObjective: spectators and players on no side yet (fix pass 16 Dec:
  // an announcement sent to everyone stayed on a spectator's screen until the next round)
  if (!p.bot && r.team !== T && r.team !== CT && (tickNo + p.slot) % 16 === 0 && typeof hudTimers === "function") hudTimers(p);
  if (!r.alive) {
    if (p.heli || p.mount >= 0 || p.board || p.carrying) { if (p.heli && pawn) leaveHeli(p, pawn, "dead"); dropSeats(p); }
    if (!p.bot) {
      hClass(p, "mv_board", "show", false); hClass(p, "mv_prompt", "show", false); hClass(p, "mv_fly", "show", false); hClass(p, "mv_gun", "show", false); hClass(p, "mv_hold", "show", false); hClass(p, "mv_banner", "show", TNOW < p.bannerUntil);
      uiSight(p, null);
      if ((p.team === T || p.team === CT) && (tickNo + p.slot) % 16 === 0) drawObjective(p);      // dead: the round's state stays up
    }
    return;
  }
  const team = r.team;
  if (team !== T && team !== CT) return;
  if (p.team !== team) {
    if (p.team) { stats.teamSwitches++; leaveTeam(p, pawn); }
    p.brgTok = 0; p.brgStreak = 0; p.lastHit = null;                         // (overhaul 4 fix pass) no barrage earned against the new side
    p.role = null; p.team = team; p.deployed = false; p.deployAt = TNOW + CONFIG.LOBBY_FIRST; p.waveFrom = 0; p.uniformDone = false; p.kit = "rifle"; p.spawnSel = "base";
    p.stockModel = ""; p.skinPend = "";            // (fix pass) the other side's agent model is no longer this player's own (!uniform); (S4) nor a model held for the old side
    // the class starts over on the new side (fix pass 16 Dec: cls, the pick and its free grant used to carry across the switch)
    p.cls = "rifleman"; p.clsPick = false; p.kitNext = "";
    if (p.granted) { for (const id of p.granted) if (p.unlocks) p.unlocks.delete(id); p.granted.clear(); }
  }
  if (!p.sane) { sanitise(p, pawn); stats.sanitised++; }
  // the skin (overhaul 2): by side, class, PILOT; a string compare every SKIN_EVERY ticks, SetModel only when it changes
  if (!p.uniformDone || (tickNo + p.slot) % (CONFIG.SKIN_EVERY || 8) === 0) {
    const ts = modOn ? clock() : 0;
    if (p.skinPend && p.noUniform) skinFlush(p, pawn);      // (S4) the !uniform agent model held while he was dead or in his spawn grace. (S4 review R1) only that one: a class skin applySkin held re-asks by itself and decides afresh (flushing it first put a superseded model on, then the new one: two SetModels and a flash)
    applySkin(p, pawn);
    if (modOn) { const d = clock() - ts; modAdd("p.skin", d); modT += d; }      // (S1 timing: the skin's share, not the player's)
  }
  let held = 0, pressed = 0;
  if (!p.bot) { held = keys(pawn); pressed = held & ~p.prevKeys; p.prevKeys = held; }
  if (!p.deployed) { lobby(p, pawn, team, pressed); return; }
  if (!p.bot) {
    if ((tickNo + p.slot) % 16 === 0) { drawObjective(p); drawFeed(p); }
    // overhaul 4 (R2): the first deploy queues the first-time hints (once per mechanic per player per map, 70_hud hintOnce)
    if (p.hintAt && TNOW >= p.hintAt) { p.hintAt = 0; if (typeof hintOnce === "function") { hintOnce(p, "mission"); hintOnce(p, "help"); } }
    if (p.protectUntil && ((held & CSInputs.ATTACK) || TNOW >= p.protectUntil)) p.protectUntil = 0;      // the deploy cover ends with the first shot
    tickAfk(p, pawn, r, held);
  }
  if (p.heli) {
    if (p.bot) tickAISeat(p, pawn, dt); else { tickSeat(p, pawn, dt, pressed, held); hClass(p, "mv_hold", "show", false); commonHud(p, ""); }
    return;
  }
  if (p.mount >= 0) {
    if (p.bot) tickAIMount(p, pawn, dt); else { tickMount(p, pawn, dt, pressed, held); hClass(p, "mv_status", "show", false); commonHud(p, ""); }
    return;
  }
  // overhaul 5 (walled valley): on foot outside the ring = stuck (moat, outer bank): a toast, then a kill after RING.OUT_S s.
  // (overhaul 6 integration, C9) outside the FOOT line too (10_util playOut): the freed band behind W2's rubble and clips
  if ((RING_POLY || FOOT_POLY) && (tickNo + p.slot) % CONFIG.RING.EVERY === 0) {
    if (!playOut(r.pos.x, r.pos.y)) p.ringOutAt = 0;
    else if (!p.ringOutAt) { p.ringOutAt = TNOW; toast(p, "OUTSIDE THE PLAY AREA - RESPAWNING", CONFIG.RING.OUT_S); }
    else if (TNOW - p.ringOutAt >= CONFIG.RING.OUT_S) { p.ringOutAt = 0; stats.ringOut++; scriptKill(pawn, null, "crash"); return; }
  }
  if (p.sightOn) uiSight(p, null);
  if (p.bipod && p.kit !== "mg") p.bipod = false;
  if (p.board) { tickBoard(p, pawn, dt, pressed, held); commonHud(p, ""); return; }
  if (p.ropeUntil) tickRope(p, pawn);
  if (p.bot) { botAid(p, pawn); tickBot(p, pawn, r.pos); return; }
  // a human on foot: the first thing in reach gets the prompt and the E key
  const pos = r.pos, use = (pressed & CSInputs.USE) !== 0;
  hClass(p, "mv_fly", "show", false); hClass(p, "mv_board", "show", false); hClass(p, "mv_gun", "show", false);
  if (p.role === "infantry") { tickAT(p, pawn, pressed); if (p.kit === "mg") tickBipod(p, pawn, r); }
  let prompt = tickBattery(p, pawn, pos, dt, pressed, held);
  if (!prompt) {
    const m = mountNear(p, pos);
    if (m) {
      if (!mountFree(m, p)) { const side = mountSide(m); prompt = m.team && m.team !== p.team ? "" : side && side !== p.team && m.flag ? "HOLD " + m.flag.id.toUpperCase() + " FIRST" : "GUN TAKEN"; }
      else if (use) { takeMount(p, pawn, m); return; }
      else prompt = "E  MAN GUN";
    }
  }
  if (!prompt) {
    const b = boardable(p, pos);
    if (b) {
      if (use) { enterHeli(p, pawn, b.h, b.idx); return; }
      const k = b.h.seats[b.idx].kind;                // (overhaul 4, R1: the seat in one word)
      prompt = k === "pilot" ? "E  FLY" : k === "gunner" ? "E  GUNNER" : "E  RIDE";
    }
  }
  // (S3) a PILOT at a landed, empty enemy helicopter: hold E to steal it (32_steal.js)
  let stealHold = 0;
  if (!prompt || p.steal) {
    const st = tickSteal(p, pawn, pos, held, pressed);
    if (st && st.done) return;
    if (st) { prompt = st.prompt; stealHold = st.hold; }
  } else if (p.steal) stealCancel(p, "busy");
  // the flag's aid station (overhaul 2): before the rack, which may stand on the same spot (the rack gets E back while the cooldown runs)
  const rack = p.role === "infantry" ? kitStationNear(p, pos) : null;
  // (S3) SUPPORT: F away from a rack puts the ammo crate down (at a rack F is the armory)
  if (!rack && isSupport(p) && !stealHold) {
    let f = (pressed & CSInputs.LOOK_AT_WEAPON) !== 0;
    if (!f) { try { f = pawn.WasInputJustPressed(CSInputs.LOOK_AT_WEAPON); } catch (e) {} }
    if (f) crateKey(p, pawn);
  }
  if (!prompt) { const ap = tickAid(p, pawn, pos, pressed, !!rack); if (ap) prompt = ap; } else aidSettle(p, pawn);
  drawReq(p);
  if (!prompt && p.role === "infantry") {
    const k = rack;
    if (k) {
      // the armory (F) takes the E key while its card is open; otherwise E cycles the kits
      const ap = CONFIG.REQ.ON ? tickArmory(p, pawn, pressed) : "";
      if (ap) prompt = ap;
      else {
        const nx = nextKit(p, !!k.flag);
        if (use && nx) { setKit(p, pawn, nx, !!k.flag); return; }
        // (overhaul 4, item 10: "F  ARMORY" only while an upgrade is affordable; otherwise the kit E gives)
        prompt = CONFIG.REQ.ON && reqAffordable(p) ? "F  ARMORY" : nx ? "E  " + CONFIG.KITS[nx].label : "";
      }
    } else closeArmory(p);
  } else closeArmory(p);
  let holdText = "", holdFrac = 0;
  if (p.holdKind === "repair") { holdText = "REPAIRING"; holdFrac = p.holdT / CONFIG.ARTY.REPAIR_HOLD; }
  if (stealHold > 0) { holdText = "STEALING"; holdFrac = stealHold; }
  // (S3: the RTO class went into INFANTRY: anyone calls fire missions, as since overhaul 4)
  if (!prompt && !stealHold) {
    const o = tickObserver(p, pawn, dt, held);
    if (o) { holdText = o; holdFrac = p.holdT / CONFIG.ARTY.MISSION.HOLD; }
  } else if (p.holdKind === "mission") { p.holdKind = ""; p.holdT = 0; }
  drawHold(p, holdText, holdFrac);
  if (tickNo >= p.statusAt) { p.statusAt = tickNo + CONFIG.HUDCFG.STATUS_EVERY; drawStatus(p, team); }
  if (!prompt && p.here) prompt = flagPrompt(p);
  commonHud(p, prompt);
}

// ------------------------------------------------------------------ events
Instance.OnActivate(() => {
  for (const c of CONFIG.CVARS) Console.ServerCommand(c);
  if (CONFIG.BOTS_ON) { Console.ServerCommand("bot_quota_mode " + CONFIG.BOT_QUOTA_MODE); Console.ServerCommand("bot_quota " + CONFIG.BOT_QUOTA); }
  else { Console.ServerCommand("bot_quota 0"); Console.ServerCommand("bot_kick"); }
  log("mg_monsoon script " + VERSION + " - flags " + LAYOUT.flags.length + ", bots " + (CONFIG.BOTS_ON ? "on (quota " + CONFIG.BOT_QUOTA + ")" : "off"));
  entCache.clear(); points = null; lastTick = now(); TNOW = lastTick; game.start = 0;
  srvInit();                                    // (overhaul 6, S1) hello to a MonsoonMode plugin, if the server has one
  Instance.SetThink(think);
  Instance.SetNextThink(now());
});
Instance.OnRoundStart(() => {
  resetRound(false);
  log("round " + stats.rounds + " start (" + VERSION + ")");
  Instance.SetThink(think); Instance.SetNextThink(now());
});
Instance.OnPlayerReset(({ player }) => {
  const pawn = live(player); if (!pawn) return;
  const s = slotOfPawn(pawn); if (s < 0) return;
  const p = P(s);
  TNOW = now();
  dropSeats(p);
  if (p.hidden) hidePawn(p, pawn, false);
  if (p.moveNone) freeze(p, pawn, false);
  if (p.tint !== 255) { p.tint = -1; setTint(p, pawn, 255); }
  p.uniformDone = false; p.uniformAt = TNOW + CONFIG.UNIFORM_DELAY;
  p.spawnAt = TNOW;                                // (S4) the skin's spawn grace starts here (ClothCrashGuard rule)
  p.skinPend = "";                                 // (S4) a held !uniform agent model: CS2 puts the side's agent on at the spawn itself; (S4 review R1) a class skin held while dead is dropped too: applySkin decides again for the new pawn (last request wins, one SetModel)
  p.deployed = false; p.prevKeys = 0; p.lobbyAt = TNOW; p.bipod = false; p.bipodT = 0;
  p.ringOutAt = 0;                                 // (integration round 2) an out-of-area timer from his last life ends with it (a stale one killed at the first check)
  const team = pawn.GetTeamNumber();
  // DoD waves (overhaul 1): a respawn goes with the side's next reinforcement wave; the first deploy and the round's prep as before
  p.waveFrom = p.first ? 0 : TNOW + CONFIG.LOBBY_RESPAWN;
  p.deployAt = p.first ? TNOW + CONFIG.LOBBY_FIRST : waveDeploy(team, p.waveFrom);
  if (game.phase === "prep" && !game.over) p.deployAt = Math.max(p.deployAt, game.phaseEnd);
  p.protectUntil = 0; p.statusAt = 0; p.afk = false; p.afkAt = TNOW;
  if ((team === T || team === CT) && p.team === team && points) { chooseRole(p, team); settleKit(p); }
});
Instance.OnPlayerDisconnect(({ playerSlot }) => {
  const p = players.get(playerSlot);
  if (p) forgetPlayer(p);
  endBotControl(playerSlot);
  const hs = botTaken.get(playerSlot); if (hs !== undefined) endBotControl(hs);
});
// HUD changes sent before a joining client has loaded are lost (cs2-gotchas), while the cache believes they are on screen: start the
// cache again when the client is ready, so everything is sent once more (review 2, defensive)
if (typeof Instance.OnPlayerActivate === "function") {
  Instance.OnPlayerActivate(({ player }) => {
    let s = -1; try { s = player ? player.GetPlayerSlot() : -1; } catch (e) {}
    if (s < 0) return;
    let bot = false; try { bot = player.IsBot(); } catch (e) {}
    if (bot) return;
    TNOW = now();
    const p = P(s);
    p.hudReady = true; if (!p.seenAt) p.seenAt = TNOW;
    hudReset(p); stats.hudActivates++;
    // (overhaul 4 fix pass) the reset wiped "ROUND n", sent before any client was up at map start: a screen that comes up during the
    // prep gets it for the rest of its ROUND_SECS (round 1 showed no ROUND card at all)
    const left = (game.roundAnnAt || 0) + (CONFIG.HUDCFG.ROUND_SECS || 4) - TNOW;
    if (game.phase === "prep" && !game.over && p.roundAnn !== game.round) { p.roundAnn = game.round; uiAnnounce(p, "ROUND " + game.round, scoreLine(), "round", Math.max(2.5, left)); }
  });
}
// A human (dead, spectating) takes over a bot of his side (bot_controllable): he plays the bot's pawn until it dies or the round ends.
// The bot may be an AI pilot / gunner / crewman parked in a seat, shrunk and frozen: it gives everything up at once (its AI role, seat,
// gun crew, helicopter), so the human gets a normal infantryman's body where it stands, and the director picks another bot for the
// role. The human's own record plays that pawn (pawnOf / buildRoster), already deployed: no briefing room, no teleport (review 3).
function endBotControl(hs) {
  const e = botCtl.get(hs); if (!e) return;
  botCtl.delete(hs); if (botTaken.get(e.bot) === hs) botTaken.delete(e.bot);
  stats.botReleases++;
  const hp = players.get(hs); if (hp) { dropSeats(hp); hp.sane = false; }
}
if (typeof Instance.OnBotControl === "function") {
  Instance.OnBotControl(({ controller }) => {
    TNOW = now();
    let hs = -1, on = false, pawn;
    try { hs = controller.GetPlayerSlot(); on = controller.IsControllingBot(); pawn = on ? live(controller.GetControlledBotPawn()) : undefined; } catch (e) { return; }
    if (hs < 0) return;
    endBotControl(hs);
    if (!on || !pawn) return;
    let bs = -1; try { const oc = pawn.GetOriginalPlayerController(); bs = oc ? oc.GetPlayerSlot() : -1; } catch (e) {}
    if (bs < 0 || bs === hs) return;
    const bq = players.get(bs);
    if (bq) {
      if (bq.aiRole) aiRelease(bq, false);
      if (bq.heli) leaveHeli(bq, pawn, "role");
      if (bq.mount >= 0) leaveMount(bq, pawn);
      dropSeats(bq); leaveCrew(bq); leaveHeliRole(bq);
      bq.role = "infantry"; bq.goal = "";
      freeze(bq, pawn, false); hidePawn(bq, pawn, false);
    }
    botTaken.set(bs, hs); botCtl.set(hs, { bot: bs, pawn });
    stats.botTakeovers++;
    const hp = players.get(hs);
    if (hp) {
      dropSeats(hp);
      cancelAirWait(hp);                       // a helicopter request of his would put the bot's body in a helicopter: withdrawn (his !air
                                               // preference stays for his own next deploy)
      if (hp.role && hp.role !== "infantry") setRole(hp, "infantry", hp.team);
      hp.deployed = true; hp.deployedAt = TNOW; hp.first = false; hp.sane = false; hp.protectUntil = 0; hp.afk = false; hp.afkAt = TNOW; hp.afkPos = null;
      toast(hp, "BOT TAKEN OVER", 3);
    }
  });
}
// which stats bucket a CS2 weapon kill or hit belongs to
function weaponSrc(weapon) {
  let cls = ""; try { cls = weapon ? weapon.GetClassName() : ""; } catch (e) {}
  return cls === "weapon_negev" || cls === "weapon_m249" ? "mg" : "rifle";
}
Instance.OnPlayerKill(({ player, attacker, weapon }) => {
  const victim = live(player); if (!victim) return;
  TNOW = now();
  const vs = slotOfPawn(victim), vp = vs >= 0 ? players.get(vs) : undefined;
  let vteam = 0; try { vteam = victim.GetTeamNumber(); } catch (e) {}
  const counted = !!vp && vp.deployed;
  if (vp) {
    if (vp.heli) leaveHeli(vp, victim, "dead");
    dropSeats(vp);
    vp.steal = null;
    reqLifeEnd(vp);                               // (S3) the PILOT seat ends with his life
    if (counted) { stats.deaths++; vp.rdeaths++; loseTicket(vteam, CONFIG.CONQUEST.DEATH_COST); try { missionAssist(vteam, victim.GetAbsOrigin()); } catch (e) {} }
  }
  const ap = toPawn(attacker);
  let as = -1, ateam = 0;
  if (ap && ap !== victim) { as = slotOfPawn(ap); try { ateam = ap.GetTeamNumber(); } catch (e) {} }
  const enemyKill = as >= 0 && ateam !== vteam;
  if (counted) {
    const k = dmgSrc || (enemyKill ? weaponSrc(weapon) : "other"), side = stats.killsOn[vteam] || (stats.killsOn[vteam] = {});
    stats.killsBy[k] = (stats.killsBy[k] || 0) + 1; side[k] = (side[k] || 0) + 1;       // killsOn[team] = that team's deaths by source
  }
  const a = enemyKill ? P(as) : undefined;
  if (vp && counted) reqKill(vp, a); else if (vp) vp.dmgBy.clear();
  if (typeof heliStreak === "function") { try { heliStreak(a, vp); } catch (e) { logErr("heliStreak", e); } }      // (overhaul 4, heli track: the barrage streak)
  if (!a) return;
  a.kills++; a.merit++; a.rk++;
  if (counted) { let apos, vpos; try { apos = ap.GetAbsOrigin(); vpos = victim.GetAbsOrigin(); } catch (e) {} flagDefence(a, apos, vpos); }
});
if (typeof Instance.OnPlayerDamage === "function") {
  Instance.OnPlayerDamage(({ player, attacker, damage }) => {
    const t = now();
    const vp = players.get(slotOfPawn(player)); if (vp) { vp.lastCombat = t; if (vp.steal && damage > 0) vp.stealHurtAt = t; }
    const ap = toPawn(attacker); if (ap) { const q = players.get(slotOfPawn(ap)); if (q) { q.lastCombat = t; if (vp && q.team && q.team !== vp.team) { TNOW = t; reqDamage(vp, q.slot, damage); } } }
  });
}
// damage guard: nobody aboard a helicopter is hurt except by the crash the script deals (hits on the airframe cost airframe health);
// fast-roping players take no fall damage; crews at the board and players still in the briefing room only take enemy fire.
Instance.OnModifyPlayerDamage((ev) => {
  const v = ev.player, vs = slotOfPawn(v); if (vs < 0) return;
  const p = players.get(vs); if (!p || p.scripted) return;
  const ap = toPawn(ev.attacker);
  let enemy = false; try { enemy = !!(ap && ap !== v && ap.GetTeamNumber() !== v.GetTeamNumber()); } catch (e) {}
  // a weapon held by a seated player (helicopter seat, emplaced gun, plotting board) is for show: a gunner's dummy gun or the knife
  // in his hands never hurts anyone. The seat's real weapon is the script's (hurt / scriptKill: scriptHurting > 0). Overhaul 1.
  const q = ap && ap !== v ? players.get(slotOfPawn(ap)) : undefined;
  if (q && ev.weapon && !scriptHurting && (q.heli || q.mount >= 0 || q.board)) { stats.dummyBlocked++; return { abort: true }; }
  let why = "";
  if (p.heli) why = "aboard";
  else if ((ev.damageTypes & CSDamageTypes.FALL) && now() < p.noFallUntil) why = "fast-rope";
  else if (!p.deployed && !enemy) why = "briefing room";
  else if ((p.board || p.aiRole === "crew") && !enemy) why = "battery crew";
  else if (enemy && p.deployed && now() < p.protectUntil) { stats.spawnGuard++; return { abort: true }; }       // deploy cover: not logged, it is routine
  if (why) {
    stats.blocked++;
    if (stats.blocked <= 40) {
      let cls = "?"; try { cls = ev.inflictor ? ev.inflictor.GetClassName() + ":" + ev.inflictor.GetEntityName() : "none"; } catch (e) {}
      log("blocked " + Math.round(ev.damage) + " damage to " + why + " (slot " + vs + ", types " + ev.damageTypes + ", inflictor " + cls + ")");
    }
    return { abort: true };
  }
  // the MG bipod: a SUPPORT gunner deployed (crouched, still) hits harder with his MG (cs_script cannot change recoil or spread)
  if (enemy && q && q.bipod && !scriptHurting && ev.weapon) {
    let cls = ""; try { cls = ev.weapon.GetClassName(); } catch (e) {}
    if (cls === CONFIG.KITS.mg.weapon[q.team]) return { damage: ev.damage * CONFIG.GAME.BIPOD.DAMAGE };
  }
});
// the MG bipod (overhaul 1, DoD): crouched, nearly still, the MG in hand for BIPOD.HOLD s = DEPLOYED (a toast; the status box shows it)
function tickBipod(p, pawn, r) {
  const B = CONFIG.GAME.BIPOD;
  if (!B.ON || p.bot || (tickNo + p.slot) % B.EVERY !== 0) return;
  let ok = false;
  try {
    const v = pawn.GetAbsVelocity(), w = pawn.GetActiveWeapon();
    ok = (pawn.IsDucked() || pawn.IsCrouched()) && Math.hypot(v.x, v.y) < B.SPEED && !!w && w.GetClassName() === CONFIG.KITS.mg.weapon[p.team];
  } catch (e) { ok = false; }
  if (!ok) { p.bipodT = 0; if (p.bipod) { p.bipod = false; toast(p, "BIPOD UP", 1.2); } return; }
  p.bipodT += B.EVERY / 64;
  if (!p.bipod && p.bipodT >= B.HOLD) { p.bipod = true; stats.bipods++; toast(p, "BIPOD DOWN  +" + Math.round((B.DAMAGE - 1) * 100) + " %", 2.5); }
}
// a gunner's held dummy MG dropped (G, or by dying in the seat) is removed from the world (fix pass; 30_heli heldGunDropped)
if (typeof Instance.OnWeaponDrop === "function") {
  Instance.OnWeaponDrop(({ weapon, dropper }) => {
    if (!weapon || !dropper) return;
    const p = players.get(slotOfPawn(dropper)); if (!p || p.bot) return;
    TNOW = now();
    heldGunDropped(p, weapon);
  });
}
// (overhaul 6, S4) knife sparks in the helicopter: a knife swung from a seat is taken away (30_heli seatKnife; the seat gives none)
if (typeof Instance.OnKnifeAttack === "function") {
  Instance.OnKnifeAttack(({ weapon }) => {
    let owner; try { owner = toPawn(weapon.GetOwner()); } catch (e) {}
    if (!owner) return;
    const p = players.get(slotOfPawn(owner));
    if (p && (p.heli || p.mount >= 0 || p.board)) { TNOW = now(); seatKnife(p, owner, weapon); }
  });
}
Instance.OnBulletImpact(({ weapon, hitEntity }) => {
  const h = heliOfEntity(hitEntity); if (!h) return;
  TNOW = now();
  let owner, cls = "";
  try { owner = toPawn(weapon.GetOwner()); cls = weapon.GetClassName(); } catch (e) {}
  if (!owner) return;
  const B = CONFIG.BULLET_VS_HELI;
  damageHeli(h, B[cls] !== undefined ? B[cls] : B.DEFAULT, slotOfPawn(owner), weaponSrc(weapon));
});
if (typeof Instance.OnGunFire === "function") {
  Instance.OnGunFire(({ weapon }) => {
    let cls = "", owner;
    try { cls = weapon.GetClassName(); if (cls === "weapon_taser") owner = toPawn(weapon.GetOwner()); } catch (e) {}
    if (!owner) return;
    const p = players.get(slotOfPawn(owner));
    if (p) { TNOW = now(); fireAT(p, owner); }
  });
}
// (overhaul 6, S2) kit chat words -> CONFIG.KITS id (the old !marksman / !m14 / !sks pick the sniper's SSG 08 now; the shotgun is gone)
const KIT_WORDS = { rifle: "rifle", galil: "rifle", famas: "rifle", mg: "mg", lmg: "mg", ak: "ak", ak47: "ak", m4: "ak", m4a4: "ak", m4a1: "ak",
                    m4s: "m4s", m4a1s: "m4s", silencer: "m4s", sniper: "scout", scout: "scout", ssg: "scout", ssg08: "scout", marksman: "scout",
                    m14: "scout", sks: "scout", awp: "awp" };     // (S3: !at and !carbine went with their classes)
const botVotes = new Map();                    // slot -> { n, at }: the !bots vote
// (S3) class words: the four classes, and the old ones that merged into INFANTRY (assault, rto, at) so an old habit still lands
const CLASS_WORDS = { rifleman: "rifleman", infantry: "rifleman", inf: "rifleman", assault: "rifleman", rto: "rifleman", radioman: "rifleman", radio: "rifleman",
                      at: "rifleman", antitank: "rifleman", support: "support", mg: "support", sniper: "sniper", pilot: "pilot" };
Instance.OnPlayerChat(({ player, text }) => {
  if (!player) return;
  TNOW = now();
  const s = player.GetPlayerSlot(), p = P(s);
  const words = String(text || "").trim().toLowerCase().split(/\s+/);
  let cmd = words[0] || "";
  if (cmd[0] !== "!") return;
  cmd = cmd.slice(1);
  const pawn = toPawn(player), onTeam = p.team === T || p.team === CT;
  let alive = false; try { alive = !!pawn && pawn.IsAlive(); } catch (e) {}
  if (cmd === "infantry" || cmd === "artillery" || cmd === "arty" || cmd === "air" || cmd === "pilot") {
    const role = cmd === "infantry" ? "infantry" : cmd === "air" || cmd === "pilot" ? "air" : "artillery";
    // overhaul 4: no roles for humans. !air / !pilot = !class pilot, !infantry = !class rifleman, !artillery points at the guns
    p.pref = "";
    if (onTeam && points) requestRole(p, role);
  }
  else if (KIT_WORDS[cmd]) {
    if (!onTeam) return;
    // (overhaul 6, S2) the words name the weapons: !galil / !famas = the rifle, !ak / !m4 = the upgrade, !m4s = the US M4A1-S, !sniper =
    // the SSG 08 (the AWP once bought), !awp
    cmd = KIT_WORDS[cmd];
    if (cmd === "m4s" && p.team !== CT) cmd = "ak";
    if (cmd === "scout" && p.unlocks.has("awp") && kitAllowed(p, "awp", false)) cmd = "awp";
    if (p.role !== "infantry" || isPilot(p)) { toast(p, "PILOTS CARRY A PISTOL", 3); return; }      // (overhaul 4: a PILOT changes class first)
    if (!kitOpen(p, cmd)) { const id = kitUnlockId(cmd); toast(p, CONFIG.KITS[cmd].name[p.team] + ": " + costOf(p, id) + " POINTS", 3); return; }
    if (alive && p.deployed && !kitStationNear(p, pawn.GetAbsOrigin())) {
      if (kitAllowed(p, cmd, false)) { p.kitNext = cmd === p.kit ? "" : cmd; toast(p, CONFIG.KITS[cmd].label + ": NEXT DEPLOY OR RACK", 3); }
      else { stats.kitDenied++; toast(p, CONFIG.KITS[cmd].label + ": ALL ISSUED", 3); }
    } else setKit(p, alive ? pawn : undefined, cmd, false);
  }
  else if (cmd === "swap") {
    if (p.heli && alive) {                          // next free seat in the helicopter (gunner <-> rider)
      const h = p.heli, cur = p.seat;
      if (h.seats[cur].kind === "pilot") { toast(p, "PILOT STAYS SEATED", 2); return; }
      for (let k = 1; k < h.seats.length; k++) {
        const i = (cur + k) % h.seats.length;
        if (i === 0 || h.seats[i].slot >= 0) continue;
        h.seats[cur].slot = -1; restoreCamera(p);
        h.seats[i].slot = p.slot; p.seat = i; setSeatCamera(p, pawn, h);
        // (integration: the held dummy MG belongs to the gunner seat only; a gunner who moves to a rider seat had kept it)
        if (h.seats[i].kind === "gunner") { if (!p.heldGun && CONFIG.HELI.GUNNER_HELD && CONFIG.HELI.GUNNER_HELD !== "off") giveHeldGun(p, pawn); }
        else { stripHeldGun(p, pawn); uiSight(p, null); hClass(p, "mv_gun", "show", false); }
        try { pawn.Teleport({ position: seatPos(h, i) }); if (h.seats[i].kind === "gunner") pawn.SetEyeAngles({ pitch: 10, yaw: h.yaw + h.M.GUN.yaw, roll: 0 }); } catch (e) {}
        toast(p, h.seats[i].kind.toUpperCase() + " SEAT", 2); return;
      }
      toast(p, "NO FREE SEAT", 2);
    } else if (alive && p.deployed && p.role === "infantry") {
      const k = kitStationNear(p, pawn.GetAbsOrigin()), nx = k ? nextKit(p, !!k.flag) : "";
      if (nx) setKit(p, pawn, nx, !!k.flag); else toast(p, "!swap: RACK OR SEAT", 3);
    }
  }
  else if (cmd === "spawn") {
    const w = words[1] || "";
    const f = flagById(w);
    if (w === "base") { p.spawnSel = "base"; toast(p, "DEPLOY: BASE", 2.5); }
    else if (w === "heli" || w === "helicopter") { p.spawnSel = "heli"; toast(p, "DEPLOY: HELICOPTER", 2.5); }
    else if (f) { p.spawnSel = f.id; toast(p, f.owner === p.team ? "DEPLOY: " + f.id.toUpperCase() + " " + f.name.toUpperCase() : f.id.toUpperCase() + " NOT OURS: BASE", 3); }
    else toast(p, "!spawn A-E, BASE, HELI", 3);
  }
  else if (cmd === "pos") {
    // his own screen (overhaul 1: it was a server-wide chat line); chat only when his HUD is not up
    if (pawn) {
      const o = pawn.GetAbsOrigin(), t = "x " + Math.round(o.x) + " y " + Math.round(o.y) + " z " + Math.round(o.z) + "  grid " + gridRef(o.x, o.y);
      if (hudReady(p) && !p.bot && !CONFIG.CHAT.HELP) toast(p, t, 8); else say("[mv] " + nameOf(s) + " at " + t);     // (CHAT.HELP: legacy chat)
    }
  }
  else if (cmd === "class" || cmd === "classes" || CLASS_WORDS[cmd]) {
    if (!onTeam) return;
    const w = cmd === "class" || cmd === "classes" ? words[1] || "" : cmd;
    const c = CLASS_WORDS[w] || w;
    // overhaul 2: the answers are the class popup (bottom centre), not long toasts that were cut off
    if (!CONFIG.GAME.CLASSES[c]) { classListPopup(p); return; }
    if (p.role !== "infantry") { toast(p, "NO CLASS FOR PILOTS", 3); return; }
    if (lockedAsk(p, c)) return;                       // (overhaul 6, S2) the PILOT class: the pilot seat, bought with points
    if (p.cls === c && p.clsPick) { classCard(p, c, "You are " + classOf(c).label + " already"); return; }
    if (!classFree(p, c)) { stats.kitDenied++; classListPopup(p, classOf(c).label + " IS FULL (" + classLimit(p.team, c) + ")"); return; }
    changeClass(p, c);       // (overhaul 4, track A: a PILOT aboard keeps the class until his next deploy)
    classCard(p, c, p.deployed ? classOf(c).label + " AT YOUR NEXT DEPLOY" : "");
  }
  else if (cmd === "crate" || cmd === "ammo") {     // (S3) the SUPPORT's ammo crate (F on foot away from a rack does the same)
    if (onTeam && pawn) crateKey(p, pawn);
  }
  else if (cmd === "uniform") {
    p.noUniform = !p.noUniform;
    if (p.noUniform) { p.skinPend = ""; if (alive && p.stockModel && pawn.GetTeamNumber() === p.team) setModelSafe(p, pawn, p.stockModel); toast(p, "UNIFORM OFF", 2.5); }      // (S4: gated, held in the spawn grace)
    else { p.skinPend = ""; p.uniformDone = false; p.uniformAt = TNOW; toast(p, "UNIFORM ON", 2.5); }      // (S4 review R1: the held agent model of an OFF inside the grace is dropped, the class skin decides)
  }
  else if (cmd === "bots") {
    const n = parseInt(words[1], 10);
    if (!CONFIG.BOTS_CHAT) { toast(p, "!bots IS OFF HERE", 3); return; }
    if (!Number.isFinite(n) || n < 0) { toast(p, "!bots <0-" + CONFIG.BOT_QUOTA_MAX + ">", 3); return; }
    const q = Math.min(CONFIG.BOT_QUOTA_MAX, n);
    // review 3: anyone could set the quota, and "!bots 0" kicked every bot (and with them the AI pilots and crews) on everyone else.
    // Now it is a vote: more than half of the humans on the server must ask for the same number within BOTS_VOTE s. A lone player
    // (practice, a listen server alone) is a majority by himself, so it still works at once there.
    if (p.bot) return;
    botVotes.set(s, { n: q, at: TNOW }); stats.botsVotes++;
    let humans = 0, yes = 0;
    for (const o of players.values()) if (!o.bot && o.ctl) humans++;
    for (const [vs, v] of botVotes) { if (TNOW - v.at > CONFIG.BOTS_VOTE || !players.has(vs)) { botVotes.delete(vs); continue; } if (v.n === q) yes++; }
    const needed = Math.floor(Math.max(1, humans) / 2) + 1;
    if (yes < needed) { say("[mv] " + nameOf(s) + " votes !bots " + q + ": " + yes + "/" + needed + " (type !bots " + q + " within " + CONFIG.BOTS_VOTE + " s to agree)"); return; }
    botVotes.clear(); stats.botsSet++;
    CONFIG.BOTS_ON = q > 0; CONFIG.BOT_QUOTA = q;
    Console.ServerCommand("bot_quota_mode " + CONFIG.BOT_QUOTA_MODE);
    Console.ServerCommand("bot_quota " + q);            // bot_* cvars are on the Workshop command allow list
    if (q === 0) Console.ServerCommand("bot_kick");
    say("[mv] bots: " + (q ? "quota " + q : "off") + " (" + (yes > 1 ? "vote, " + yes + " for" : "set by " + nameOf(s)) + ")");
  }
  else if (cmd === "roles") {
    // (overhaul 4: no roles; the guns are walk-up for everyone, PILOT is a class: !class pilot or !air)
    const cnt = (c) => teamCount(p.team, (q) => q.cls === c && !q.afk);
    const tm = onTeam ? p.team : CT;
    info(p, "CLASSES", ["PILOTS " + cnt("pilot") + "/" + classLimit(tm, "pilot") + ": !class pilot OR !air",
      "GUNS: ANYONE, E AT THE GUN", "HELICOPTER: E TO RIDE OR GUN", "!class <name>   !spawn a-e | base | heli",
      "!bots <n>: VOTE BOTS"], "!help: EVERY COMMAND");
  }
  // playtest 1: "!help doesn't work". It showed the roles card only, and only on the custom HUD; a player whose HUD was not up saw
  // nothing at all. Now !help / !commands list every command on the HUD card AND in chat (paced, at most once per HELP_GAP s each).
  // overhaul 1: !help is a small HUD popup in pages (!help 2, !help 3); chat only when his HUD is not up (CHAT.HELP: the old chat list)
  else if (cmd === "help" || cmd === "commands" || cmd === "cmds" || cmd === "?") { stats.helps++; helpCard(p, parseInt(words[1], 10) || 1); }
  // batch G: the armory. "!armory" = the card (and the list in chat), "!armory <name>" / "!buy <name>" requisitions from anywhere:
  // a primary is issued at a rack or the next deploy, as a kit asked for in the field
  else if (cmd === "armory" || cmd === "armoury" || cmd === "buy" || cmd === "req" || cmd === "upgrades") {
    if (!onTeam) { toast(p, "JOIN A SIDE FIRST", 2); return; }
    const w = words[1] || "";
    if (cmd === "req" && !w) { toast(p, p.rq + " POINTS", 3); return; }
    const atRack = !alive || !p.deployed || !!kitStationNear(p, pawn.GetAbsOrigin());
    if (w) { const id = unlockOf(w); if (id) reqBuy(p, id, pawn, atRack, unlockPick(w, id)); else toast(p, "!armory " + CONFIG.UNLOCK_ORDER.join(" | "), 4); return; }
    drawArmory(p, false); armoryChat(p);                  // (the list goes to chat only when his HUD is not up)
  }
  else if (cmd === "controls" || cmd === "keys") controlsCard(p, pawn);
  // fix pass 16 Dec: the script cannot see whether a client's Panorama layout really loaded (a css error drops the whole HUD with no
  // signal to the server). !nohud is the player's way out: his HUD counts as down, so !help, captures and the rest go to chat
  else if (cmd === "nohud" || cmd === "hud") {
    p.hudOff = cmd === "nohud";
    if (!p.hudOff) { p.hudDirty = true; p.hud.clear(); }
    sayLater("[mv] " + nameOf(p.slot) + ": " + (p.hudOff ? "HUD off - help and captures come to chat (!hud turns it back on)" : "HUD back on"));
  }
  else if (cmd) toast(p, "UNKNOWN COMMAND: !help", 3);
});
// every chat command, in pages of five lines. The popup's lines are about 34 characters of 19 px Stratum2 (docs/FIX_PT1_S.md); chat
// gets the long form (legacy CHAT.HELP)
// (overhaul 4: no roles; everyone fires the guns, PILOT is a class; "REQ" is called armory points)
const HELP_PAGES = [
  ["!class infantry | sniper | ..", "BRIEFING: MOUSE1 / 2 CLASS", "BRIEFING: R DEPLOY POINT", "!spawn a-e | base | heli", "!controls: KEYS HERE"],
  ["!armory: AK M4 AWP PILOT", "!rifle !mg !sniper: KIT", "SUPPORT: F OR !crate: AMMO", "PILOT: HOLD E: STEAL A HELI", "HOLD E ON GROUND: ARTILLERY"],
  ["HOLD 3 OF 5 FLAGS: THEY BLEED", "BRIDGE, TEMPLE: 2 MEN", "FLAG CRATE: NEW MEDI-SHOT", "!pos  !uniform  !nohud", "!bots <n>: VOTE BOTS"],
];
const HELP_CHAT = [
  "!class infantry | sniper | support | pilot  -  your class (support: F or !crate puts an ammo crate down; pilots fly, and hold E on a landed empty enemy helicopter to steal it)",
  "!rifle  !mg  !sniper  -  kit (!ak !m4 !m4s !awp once bought)     !spawn a-e | base | heli  -  where you deploy",
  "!armory  -  upgrades for points (kill 2, assist 1, capture 4, defence 2, helicopter 6, resupply 1): !armory rifle 10 (US: m4 or m4s) | pilot 12 (or take a flag; ends when you die) | awp 14 | grenades 6;  !req  -  your points",
  "!swap  -  next helicopter seat, or the next kit at an arms rack     E at a gun: aim and fire it; hold E on far ground: fire mission",
  "!controls  -  the keys for the seat or gun you are on     !roles  -  pilots and how to man the guns",
  "!pos  -  your position     !uniform  -  uniform on / off     !bots <n>  -  vote the bot count     !nohud  -  no HUD on screen? everything to chat",
];
const HELP_GAP = 20;
function helpCard(p, page) {
  if (p.bot) return;
  const n = HELP_PAGES.length, k = clampN(page | 0 || 1, 1, n);
  stats.helpPages++;
  uiHelp(p, "COMMANDS " + k + "/" + n, HELP_PAGES[k - 1], k < n ? "!help " + (k + 1) + " for more   (" + k + "/" + n + ")" : "!help: page 1   (" + k + "/" + n + ")", CONFIG.GAME.HELP_SECS);
  if (CONFIG.CHAT.HELP || p.hudOff) {                      // legacy (or !nohud): the whole list in chat, at most every HELP_GAP s
    if (TNOW - (p.helpAt || -99) < HELP_GAP) return;
    p.helpAt = TNOW;
    sayLater("[mv] commands (for " + nameOf(p.slot) + "): " + HELP_CHAT[0]);
    for (let i = 1; i < HELP_CHAT.length; i++) sayLater("[mv] " + HELP_CHAT[i]);
    return;
  }
  // his HUD is not up: one short line, at most every HELP_FALLBACK_GAP s (chat is server-wide)
  if (!hudReady(p) && TNOW - p.helpChatAt >= CONFIG.GAME.HELP_FALLBACK_GAP) {
    p.helpChatAt = TNOW;
    sayLater("[mv] " + nameOf(p.slot) + ": !class  !spawn a-e  !armory  !controls  (the card shows once your HUD is up)");
  }
}
// the keys for what the player is doing now (helicopter seat, emplaced gun, battery, on foot)
function controlsCard(p, pawn) {
  const h = p.heli, s = h ? h.seats[p.seat] : null;
  let title = "ON FOOT", lines = ["STAND AT A FLAG: TAKE IT", "E AT A RACK: KIT   F: ARMORY", "HOLD E ON GROUND: ARTILLERY",
    "E: HELICOPTER, GUN, MG", "FLAG CRATE: NEW MEDI-SHOT"];
  // (S3) the class's own key replaces the last line: SUPPORT's crate, the PILOT's steal
  if (p.role === "infantry" && classOf(p.cls).crate) lines[4] = "F (NOT AT A RACK): AMMO CRATE";
  else if (isPilot(p)) lines[4] = "HOLD E, ENEMY HELI: STEAL IT";
  if (s) { title = h.M.label + " " + s.kind.toUpperCase(); lines = seatHelp(h, s.kind); }
  else if (p.mount >= 0) { const m = mounts[p.mount]; title = m ? m.K.name : "MACHINE GUN"; lines = ["MOUSE1 FIRES, MOUSE AIMS", "R: NEW BELT", "LONG BURSTS OVERHEAT", "E: LET GO", ""]; }
  else if (p.board || p.role === "artillery") { title = "GUN SIGHT"; lines = ["WASD AIMS   R: NEXT MARK", "MOUSE1: LAY AND FIRE", p.team === T ? "E: LEAVE" : "MOUSE2: HE / SMOKE   E: LEAVE", "GUN LOADS ITSELF WHEN MANNED", p.team === T ? "E CRATES, E RAIL: FASTER" : "E RACK, E BREECH: FASTER"]; }
  uiHelp(p, title, lines, "!help: CHAT COMMANDS", 12);
}
// a helicopter seat's controls, five card lines (also !controls)
// (overhaul 1: the helicopter track's heliKeyHelp, which knows the sim keys; the old card stays as the fallback)
function seatHelp(h, kind) {
  if (typeof heliKeyHelp === "function") { try { return heliKeyHelp(h, kind); } catch (e) { logErr("heliKeyHelp", e); } }
  const M = h.M, PG = M.PILOT_GUN;
  if (kind === "pilot") return ["SPACE climbs, CTRL descends", "Mouse turns, WASD moves",
    M.ROCKETS ? "MOUSE1: rocket pair (" + M.ROCKETS + ")" : PG && typeof PG === "object" ? "MOUSE1: nose gun" : "No pilot weapon",
    PG === "chin" ? "MOUSE2: chin gun (no gunner)" : "Door gun: the gunner seat", "Land slow and level. E: out"];
  if (kind === "gunner") return ["MOUSE1 fires, the mouse aims", "R: new belt", "Long bursts overheat", "!swap: another seat", "E: out (rope when low)"];
  return ["You ride", "E: out (rope when low)", "!swap: a free seat or the gun", "", ""];
}
// the on-foot prompt in a flag's circle, with DoD's words: how many men count (x2), how many it needs, who blocks it
function flagPrompt(p) {
  const f = flagById(p.here); if (!f) return "";
  const nm = f.id.toUpperCase(), pc = Math.round(clampN(f.prog, 0, 1) * 100);
  // (overhaul 4, R2: a status line in the prompt slot, at most four words and the numbers; fix pass: the letter only, the strip names the flag)
  if (game.phase !== "battle") return game.over ? "ROUND OVER" : nm + " LOCKED";
  const mine = f.n[p.team] || 0, needN = flagNeed(f, p.team), x = Math.min(CONFIG.CONQUEST.CAPTURE_MAX, mine);
  if (f.contested) return f.owner === p.team ? "DEFENDING " + nm : f.owner ? "BLOCKED: CLEAR " + nm : nm + " CONTESTED";
  if (f.owner === p.team) return f.capTeam && f.capTeam !== p.team && f.prog > 0 ? "DEFENDING " + nm + " " + pc + "%" : "HOLDING " + nm;
  if (mine < needN) return nm + " NEEDS " + needN + " MEN";
  if (f.capTeam === p.team) return "CAPTURING " + pc + "%" + (x > 1 ? "  x" + x : "");
  return f.prog > 0 ? "CLEARING " + pc + "%" + (x > 1 ? "  x" + x : "") : "CAPTURING " + nm;
}
// the script was edited and reloaded in the tools: carry the match over (tickets, clock, flag owners) and start thinking again.
// Seats are not carried: every pawn is put back on its feet (sanitise) and deploys again.
if (typeof Instance.OnScriptReload === "function") {
  Instance.OnScriptReload({
    before: () => ({ tickets: { 2: game.tickets[T], 3: game.tickets[CT] }, elapsed: now() - game.start, over: game.over, owners: flags.map((f) => f.owner), reloads: stats.reloads,
                     // what each player asked for (role, kit, deploy point) and the running counters (the perf / stats lines keep counting)
                     prefs: [...players.values()].map((p) => ({ slot: p.slot, pref: p.pref, kit: p.kitNext || p.kit, spawnSel: p.spawnSel, merit: p.merit, noUniform: p.noUniform, flown: p.flown,
                                                                 rq: p.rq, rqFrac: p.rqFrac | 0, rifleAlt: !!p.rifleAlt, unlocks: [...p.unlocks].filter((id) => !p.granted.has(id)), cls: p.cls, clsPick: p.clsPick })),
                     phase: game.phase, round: game.round, score: { 2: game.score[T], 3: game.score[CT] },
                     // the end phase carries over too (fix pass 16 Dec: a reload on the win screen numbered the next round again and ran a
                     // fresh prep / battle before CS2's pending restart)
                     rounds: game.rounds, overAge: game.over ? now() - game.overAt : -1, winner: game.winner, end: game.end, reason: game.reason, fallback: game.fallback,
                     ledger: [...reqLedger.entries()].map(([k, v]) => [k, { rq: v.rq, unlocks: v.unlocks, round: v.round, age: now() - v.at }]),
                     stats: Object.fromEntries(Object.entries(stats).filter(([, v]) => typeof v === "number")) }),
    after: (m) => {
      TNOW = now(); lastTick = TNOW; entCache.clear(); points = null;
      try {
        loadPoints(); startGame();
        if (m && m.score) { game.score[T] = m.score[2] | 0; game.score[CT] = m.score[3] | 0; }
        if (m && m.round > 0) { game.rounds = m.round - 1; game.round = m.round; }
        if (m && m.over && Number.isFinite(m.overAge) && m.overAge >= 0) {
          game.rounds = Number.isFinite(m.rounds) ? m.rounds : m.round; game.round = m.round;
          game.over = true; game.phase = "end"; game.overAt = TNOW - m.overAge; game.phaseEnd = game.overAt + CONFIG.CONQUEST.END_DELAY;
          game.winner = m.winner | 0; game.end = m.end || null; game.reason = m.reason; game.fallback = m.fallback | 0; game.endDrawAt = TNOW;
          if (m.tickets) { game.tickets[T] = m.tickets[2]; game.tickets[CT] = m.tickets[3]; }
          (m.owners || []).forEach((o, i) => { const f = flags[i]; if (f && (o === T || o === CT)) { f.owner = o; drawPole(f, true); } });
          Console.ServerCommand("mp_ignore_round_win_conditions 0");
        }
        if (m && m.tickets && !m.over) {
          game.tickets[T] = m.tickets[2]; game.tickets[CT] = m.tickets[3]; game.start = TNOW - (Number.isFinite(m.elapsed) ? m.elapsed : 0);
          // the phase goes on: still in prep (the clock has not started) or the battle
          if (m.phase === "battle" || game.start <= TNOW) { game.phase = "battle"; game.phaseEnd = 0; } else game.phaseEnd = game.start;
          (m.owners || []).forEach((o, i) => { const f = flags[i]; if (f && (o === T || o === CT)) { f.owner = o; drawPole(f, true); } });
        }
        const S = /** @type {any} */ (stats);
        const MS = /** @type {any} */ (m && m.stats);
        if (MS) for (const k of Object.keys(MS)) if (typeof S[k] === "number" && Number.isFinite(MS[k]) && k !== "msMax") S[k] += MS[k];
        if (m && Array.isArray(m.prefs)) for (const o of m.prefs) {
          if (!o || !(o.slot >= 0) || !Instance.GetPlayerController(o.slot)) continue;
          const p = P(o.slot);
          p.pref = o.pref || ""; p.spawnSel = o.spawnSel || "base"; p.merit = o.merit | 0; p.noUniform = !!o.noUniform; p.flown = o.flown | 0;
          p.rq = Math.max(0, Math.min(CONFIG.REQ.CAP, o.rq | 0)); p.rqFrac = Math.max(0, Math.min(99, o.rqFrac | 0)); p.rifleAlt = !!o.rifleAlt; p.unlocks.clear();
          if (Array.isArray(o.unlocks)) for (const id of o.unlocks) if (CONFIG.UNLOCKS[id]) p.unlocks.add(id);
          p.kitNext = CONFIG.KITS[o.kit] && kitOpen(p, o.kit) ? o.kit : "";
          if (CONFIG.GAME.CLASSES[o.cls]) { p.cls = o.cls; p.clsPick = !!o.clsPick; if (p.clsPick && !inClass(p.kitNext || p.kit, p.cls)) p.kitNext = classKit(p, p.cls); }
        }
        // the disconnect ledger (25_weapons) and the round count it is checked against
        if (m && Array.isArray(m.ledger)) for (const e of m.ledger) {
          if (!Array.isArray(e) || typeof e[0] !== "string" || !e[1] || reqLedger.has(e[0])) continue;
          const v = e[1]; reqLedger.set(e[0], { rq: v.rq | 0, unlocks: Array.isArray(v.unlocks) ? v.unlocks.filter((id) => !!CONFIG.UNLOCKS[id]) : [], round: v.round | 0, at: TNOW - (Number.isFinite(v.age) ? v.age : 0) });
        }
        stats.reloads = ((m && m.reloads) || 0) + 1;
      } catch (e) { logErr("reload", e); }
      log("script reloaded (" + VERSION + "): match carried over, everyone deploys again");
      Instance.SetThink(think); Instance.SetNextThink(now());
    },
  });
}
