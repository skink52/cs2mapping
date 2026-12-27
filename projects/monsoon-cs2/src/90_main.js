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
                aiHeliSwaps: 0, botTakeovers: 0, botReleases: 0, crewReleased: 0, heliHeld: 0, botGoals: {},
                // playtest 1
                impactPuffs: 0, pilotGunShots: 0, helps: 0,
                // batch G: the armory (25_weapons); reqBy = deeds told to the server, by kind
                reqBy: {}, reqDenied: 0, unlocks: 0, unlockBy: {}, assists: 0, armoryOpens: 0, atShots: 0,
                // overhaul 1 (game track): defences, class picks, dummy-gun damage refused, help pages, fire missions refused to non-RTOs
                defends: 0, classPicks: 0, dummyBlocked: 0, helpPages: 0, rtoDenied: 0,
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
// the four biggest; test/mock.mjs prints the whole table. CONFIG.PERF_MODULES false: nothing is timed. One tick in 8 is timed (perf pass).
let modT = 0, modOn = true;
function modLap(name) { const t = clock(); stats.mod[name] = (stats.mod[name] || 0) + (t - modT); modT = t; }
function modAdd(name, ms) { stats.mod[name] = (stats.mod[name] || 0) + ms; }
function playerMod(r) { const p = r.p; return !r.alive ? "p.dead" : (r.team !== T && r.team !== CT) ? "p.spec" : !p.deployed ? "p.lobby" : p.heli ? (p.bot ? "p.seat.ai" : "p.seat") : p.mount >= 0 ? "p.mount" : p.bot ? "p.bot" : "p.foot"; }
try { globalThis.__mvDebug = { VERSION, CONFIG, players, helis, guns, flags, game, stats, missions, flashes, shells, rockets, mounts, smokes, crateLocal,
                               fn: { equip, wavePeriod, takeMount, mountStandPos, fireGun, fireRound, setTarget, damageHeli, disableGun, callMission, feed, flagOpen, spawnChoices, velHold, simOn, applyClass, setKit, fireMissile, mslCfg, applySkin, skinList, uiClass, giveAid, reqAffordable, classLimit, classFree, crateRequest, crateGone, kitOpen, costOf, armoryLines, reqEarn, classLocked, armoryOpen, classMenuLines, classLine, crateKey, tickCrates, refillAmmo, stealTarget, tickSteal, stealHeli, unsteal, tickStolen, crateDrop, reqLifeEnd, setModelSafe, skinSafe, shopSkin, srvEvent, enterHeli, stow, seatKnife, unseat, airframeOpen,
                                     msnStreak, pilotGate, nearOwnPad, padPosOf, padCount, markerName, markHeliHit,
                                     clickClass, hudCapture, enforceCvars, hudPackLine, hudSize, grantSeat,      // (PT9)
                                     aiPickTarget, mountDown,      // (09_cfg_guns.js)
                                     ssRing, ssBase, inOwnBase, ssFalloff, baseFalloff, isBaseKill, nearEnemyReserve, ssCover, tickCover, tickSanctuary, tickSpawnSafe, inOwnSanct, sanctShield, blast, hitscan, gunRound, aiDeploy, freeze, P,   // (PLAN_SPAWN)
                                     footOut, resetRound, inHull, underHull, seatPrompt, gunSeatFor, gunSeatOpen, guest, guestWords, nameOf, chutes: () => ({ men: chuteMen.size, shut: chuteShut.length }) },   // (33_chute.js)
                               cfx, cfxTest, cfxLive, srv, shop, crateHooks, crates, boxNades, HEALTHBOX, recons, reconFree, radarMarks, reconCall, reconBlock, reconPath, abilityOf, abilityBlock, botAbility, classTag, statClass, streakOrders, fxGate, hudCopies, get hudCount() { return hudCount; } }; } catch (e) {}

// forget what a player was sitting in without touching a pawn (death, respawn, disconnect, the slot changing hands)
function dropSeats(p) {
  if (p.heli) { const s = p.heli.seats[p.seat]; if (s && s.slot === p.slot) s.slot = -1; if (p.seat === 0) p.heli.ai = null; p.heli = null; p.seat = -1; }
  if (p.heldGun) { p.heldLast = p.heldGun; p.heldLastAt = now(); }      // (a death drops it: OnWeaponDrop removes it from the world)
  p.heldGun = "";                               // (the dummy MG went with the pawn; integration: it was left set after a death aboard)
  if (p.mount >= 0) { const m = mounts[p.mount]; if (m && m.user === p.slot) m.user = -1; p.mount = -1; }
  if (p.board) { const g = guns[p.team] && guns[p.team][p.crew]; if (g && g.aimer === p.slot) { g.aimer = -1; if (g.fireBy === p.slot) g.fireBy = -1; } p.board = false; if (p.role !== "artillery") p.crew = -1; }   // (overhaul 4, track A: a human's crew index is only "at that sight")
  p.stowed = false; p.nadesHeld = [];           // (mv-1.8) what this script kept for him in the seat went with that life
  restoreCamera(p);
  p.holdKind = ""; p.holdT = 0; p.ropeUntil = 0;
  if (p.chute) chuteEnd(p, true);
}
// out of everything a side owns: seats, AI role, gun crew, helicopter, fire missions (a team change, spectating, leaving)
function leaveTeam(p, pawn) {
  if (p.capOn) hudCapture(p, false);               // (PT9 1c) no cursor off a side
  p.seatLives = 0;                                 // the PILOT seat of a flag capture stays with the side he took it for
  let alive = false; try { alive = !!pawn && pawn.IsAlive(); } catch (e) {}
  if (alive) unseat(p, pawn, "role");
  if (p.aiRole) {
    if (alive) aiRelease(p, false);
    else { const g = guns[p.team] && guns[p.team][p.crew]; if (p.aiRole === "crew" && g) { g.ai = null; g.extraSigma = 0; } p.aiRole = ""; p.aiGun = null; }
  }
  if (alive && p.stowed) for (const c of p.nadesHeld) give(pawn, c, false);      // out of a helicopter: in his hands until the deploy, as on foot (that one keeps what he bought)
  dropSeats(p);
  leaveCrew(p);
  if (p.team) leaveHeliRole(p);
  crateDropAll(p.slot); p.steal = null;            // (S3) his ammo crate goes with him; a steal hold ends
  reconLeft(p.slot);
  for (const team of TEAMS) for (let i = missions[team].length - 1; i >= 0; i--) if (missions[team][i].owner === p.slot) dropMission(team, i);
  if (alive) { hidePawn(p, pawn, false); freeze(p, pawn, false); }
  p.role = null; p.team = 0; p.deployed = false; p.kit = "rifle"; p.kitNext = ""; p.spawnSel = "base"; p.waitRole = ""; p.afk = false; p.here = ""; p.goal = "";
  dropLockedClass(p);                              // (fuzz) no PILOT without a seat: a dead man kept the class until he lived on the new side
}
function forgetPlayer(p) {
  hudLeave(p);                                 // (PT9 / perf B2) his copy forgets his classes and texts; a cursor he had is let go
  endBotControl(p.slot);
  const hs = botTaken.get(p.slot); if (hs !== undefined) endBotControl(hs);
  seatWait(p);                                 // (25_weapons) his earned PILOT seat, should he come back in this round
  srvGone(p);
  leaveTeam(p, undefined);
  // (overhaul 4 integration) his shells, rockets and missiles still in the air credit nobody: a newcomer in the same slot got the kill,
  // the knocked-out gun and the defence they scored a second later (mock weapons: "a stranger in his slot got his points (25)")
  for (const sh of shells) { if (sh.firer === p.slot) sh.firer = -1; if (sh.fo === p.slot) sh.fo = -1; }
  for (const r of rockets) if (r.slot === p.slot) r.slot = -1;
  // (27 Dec) nor may what he shot at before he left: the crash credit, the assist, and the crate wait went to whoever took his slot
  for (const h of allHelis) if (h.lastHitBy === p.slot) h.lastHitBy = -1;
  for (const q of players.values()) q.dmgBy.delete(p.slot);
  crateLocal.delete(p.slot);
  cfxForget(p.slot);
  players.delete(p.slot);
}
function buildRoster() {
  roster = [];
  for (let s = 0; s < 64; s++) {
    const last = rosterAt[s]; rosterAt[s] = null;
    // (perf pass) an empty slot nobody spawned in (OnPlayerReset makes the record) is looked at every 16 ticks
    if (!last && (tickNo + s) % 16 !== 0 && !players.has(s)) continue;
    // (perf pass) a living player keeps his pawn: his controller and the pawn behind it are asked for again every 16 ticks, and at once when
    // the pawn is dead or gone (a call on it throws) or anyone plays a bot
    if (last && last.alive && (tickNo + s) % 16 !== 0 && !botCtl.size && !botTaken.size && last.p.ctl && players.get(s) === last.p) {
      let pos = null; try { if (last.pawn.IsAlive()) pos = last.pawn.GetAbsOrigin(); } catch (e) { pos = null; }
      if (finiteV(pos)) {
        let team = 0; try { team = last.pawn.GetTeamNumber(); } catch (e) {}
        last.team = team; last.pos = pos; last.seated = !!last.p.heli; last.bot = last.p.bot;      // (the same record: nothing keeps one from tick to tick)
        roster.push(last); rosterAt[s] = last; continue;
      }
    }
    let ctl = Instance.GetPlayerController(s), pawn;
    let alive = false, team = 0, pos = null;
    if (ctl && botTaken.size && botTaken.has(s)) continue;      // a bot a human has taken over: the human's record plays its pawn, the bot's waits
    if (ctl) {
      const bc = botCtl.size ? botCtl.get(s) : undefined;
      if (bc) { let ok = false; try { ok = !!live(bc.pawn) && bc.pawn.IsAlive() && ctl.IsConnected(); } catch (e) {}      // (fuzz: a man who left while he played a bot stayed in the game as that bot)
        if (ok) pawn = bc.pawn; else endBotControl(s); }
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
      if (p.bot) { p.rq = 0; p.unlocks.clear(); p.wear = null; }      // (fuzz) after a script reload an empty slot's record may hold what the plugin said about the man who left
      try { p.name = String(ctl.GetPlayerName() || ""); } catch (e) { p.name = ""; }
      srvJoin(p);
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
  for (const team of TEAMS) while (missions[team].length) dropMission(team, 0);      // (killstreak pass: the hard path too)
  streakOrders.length = 0; parkMarkers();          // no salvo carried into the next round, no ring left in the world
  crateDropAll();                                  // (S3) the ammo crates end with the round
  reconClear(soft);                                // (36_recon)
  chuteClear(soft);
  cfxClear(soft);                                  // (45_combatfx.js)
  for (const p of players.values()) p.steal = null;
}
// a new round. CS2 re-creates the map entities (hard); when CS2 never restarted, the script resets the same entities itself (soft).
function resetRound(soft) {
  TNOW = now();
  stats.rounds++;
  seatLeft.clear();
  for (const p of players.values()) {
    const pawn = pawnOf(p.slot);
    if (soft && pawn) { try { unseat(p, pawn, "deploy"); freeze(p, pawn, false); hidePawn(p, pawn, false); } catch (e) {} }
    dropSeats(p);
    p.role = null; p.crew = -1; p.aiRole = ""; p.aiGun = null; p.goal = ""; p.waitRole = "";
    p.deployed = false; p.deployAt = TNOW + CONFIG.LOBBY_FIRST; p.waveFrom = 0; p.here = ""; p.msnSel = -1; p.board = false; p.mount = -1; p.protectUntil = 0;
    p.ringOutAt = 0;                               // (integration round 2) a new round: no out-of-area timer carried from the last one
    p.fired = 0; p.hits = 0; p.missions = 0; p.atReadyAt = 0; p.atGiveAt = 0; p.afk = false; p.afkAt = TNOW;
    p.rk = 0; p.caps = 0; p.defs = 0; p.rdeaths = 0; p.endShown = false; p.sightOn = false; p.lobbyAt = TNOW;
    p.aidAt = -999; p.aidPend = null; p.aidBotAt = 0;                      // (overhaul 2) a new round: the aid stations are ready again
    p.brgTok = 0; p.brgStreak = 0; p.lastHit = null;                         // (overhaul 4 fix pass) a barrage is earned in the round it is fired
    p.msnTok = 0; p.msnStreak = 0;                                           // (killstreak pass) so is a fire mission
    p.fought = 0;                                                            // he has not deployed in this round yet (endGame's "roundwon")
    reqNewRound(p);
    if (soft && pawn) { setTint(p, pawn, 255); let a = false; try { a = pawn.IsAlive(); } catch (e) {} if (a) toLobby(p, pawn); }
  }
  clearWorld(soft);
  srvRound();                                   // (overhaul 6, S1) the plugin ends the unlocks and carries the points too
  botCtl.clear(); botTaken.clear();             // a new round ends every takeover (CS2 respawns everyone in his own pawn)
  if (soft && points) {
    relockSecond();                                // (PT9 issue 7) the second helicopters back to locked and parked before the respawn loop
    for (const h of allHelis) { unsteal(h); for (const s of h.seats) s.slot = -1; h.owner = -1; h.yieldTo = -1; h.ai = null; h.inp = null; setEngine(h, false); setDust(h, false); hideWreck(h); if (h.ent) respawnHeli(h); h.rotorSpeed = 0; }
    for (const team of TEAMS) {
      flashes[team].length = 0;
      for (const g of guns[team]) { g.loaded = []; g.target = null; g.lay = "idle"; g.disabledUntil = 0; g.crew = []; g.aimer = -1; g.salvo = 0; g.impacts = []; g.ai = null; g.extraSigma = 0; g.yaw = g.yaw0; g.pitch = g.pitch0 || 0; g.cooldown = 0; g.fireBy = -1; g.autoAt = 0; g.mission = -1; g.pick = team === T ? "rocket" : "he"; }
    }
    for (const m of mounts) m.user = -1;
    for (const f of flags) { f.owner = 0; f.prog = 0; f.capTeam = 0; f.contested = false; f.skin = -1; f.pose = -1; drawPole(f, true); }
  } else {
    entCache.clear(); missing.clear(); points = null; hudForget(); fxGateForget(); reconForget();     // (PT9: the layout copies and the particle gate re-found)
    standAgain();
  }
  for (const p of players.values()) hudReset(p);
  hudCoverSoon();                               // (15_hudguard.js)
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
  modOn = CONFIG.PERF_MODULES !== false && tickNo % 8 === 0; modT = t0;      // (perf pass) every 8th tick: 70 clock reads a tick were 3 % of the script
  game.frozen = false; try { game.frozen = !!GameRules.IsFreezePeriod(); } catch (e) {}      // (PT9 1b) CS2's freeze period, once a tick
  try { tickRoundCfg(); } catch (e) { logErr("round cfg", e); }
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
  if (looksUntil > 0) looksTick();                               // (20_players.js) the rifles that differ by side: only in the first seconds of a round
  if (modOn) modLap("bridge");
  for (const r of roster) {
    if (r.p.quietAt === tickNo - 1 && isQuiet(r)) continue;
    try { thinkPlayer(r, dt); } catch (e) { logErr("player " + r.slot, e); }
    if (modOn) modLap(playerMod(r));
  }
  try { tickUnstick(); } catch (e) { logErr("free spot", e); }      // (20_players.js)
  for (const h of allHelis) { try { tickHeli(h, dt); } catch (e) { logErr("helicopter " + h.tag, e); } }
  if (modOn) modLap("heli");
  // every world system in its own try: one that throws every tick (an engine call CS2 refuses) no longer starves the ones after it.
  // Flags and tickets run first: they are the game (playtest 1).
  try { if (TNOW >= game.flagAt) { const C = CONFIG.CONQUEST; tickFlags(game.flagAt ? Math.min(1, C.TICK + (TNOW - game.flagAt)) : C.TICK); game.flagAt = TNOW + C.TICK; } } catch (e) { logErr("flags", e); }
  try { tickCloths(dt); } catch (e) { logErr("flag cloths", e); }      // (60_conquest.js)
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
  try { tickRecon(); } catch (e) { logErr("recon", e); }
  try { tickChutes(); } catch (e) { logErr("parachutes", e); }
  try { tickTabScore(); } catch (e) { logErr("scoreboard", e); }      // (73_points.js)
  try { tickStolen(); } catch (e) { logErr("stolen", e); }
  try { tickAnnounce(); tickAmbient(); tickStanding(); tickSay(); } catch (e) { logErr("ambient", e); }
  try { tickCombatFx(); } catch (e) { logErr("combat fx", e); }
  try { tickFxGate(); } catch (e) { logErr("particle gate", e); }      // (PT9 / perf B4)
  try { tickHudCover(); } catch (e) { logErr("hud cover", e); }        // (15_hudguard.js)
  try { tickSpawnSafe(dt); } catch (e) { logErr("spawn safety", e); }  // (PLAN_SPAWN B6 base AA / B7 field reward: both off by default)
  try { tickSecondHeli(); } catch (e) { logErr("second heli", e); }      // (PT9 issue 7, 30_heli.js: a side under CONFIG.HELI.SECOND.BELOW own tickets gets its second airframe)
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
          ", HUD fails " + hudFails + ", " + hudPackLine() + ", errors " + errCount + (CONFIG.PERF_MODULES !== false ? ", top " + modTop(4) : ""));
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
    p.afkCheck = TNOW + A.EVERY - (p.afkCheck ? 0 : (p.slot % 32) / 64);      // (perf pass: the first one early by slot, so a wave is not checked in one tick)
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
// ------------------------------------------------------------------ (PT9 issue 1a) the round cvars against the mode config
let cvarAt = 0, cvarUntil = 0, cvarWhy = "", warmupAt = 0;
const cvarSaid = new Map();
// read back each CONFIG.ROUNDCFG.ENFORCE cvar and set it again when it differs (one console line per new wrong value)
function enforceCvars(why) {
  const RC = CONFIG.ROUNDCFG, E = RC && RC.ENFORCE; if (!E) return 0;
  let n = 0;
  for (const k in E) {
    let v; try { v = (RC.BOOL || []).includes(k) ? +Console.GetConvarBoolean(k) : Console.GetConvarNumber(k); } catch (e) { v = undefined; }
    if (v === E[k]) continue;
    Console.ServerCommand(k + " " + E[k]); n++;
    stats.cvarFix = (stats.cvarFix || 0) + 1;
    const key = k + "=" + v;
    if (cvarSaid.get(k) !== key) { cvarSaid.set(k, key); log("cvar " + k + " was " + v + " (" + why + "): set " + E[k]); }
  }
  // a config came over ours: the rest of the list again (never the round-end switch while a round is ending: endGame has taken it off)
  if (n) for (const c of CONFIG.CVARS) { const k = c.split(" ")[0]; if (!(k in E) && !(game.over && k === "mp_ignore_round_win_conditions")) Console.ServerCommand(c); }
  const L = RC.TIMELIMIT;
  if (L) { let v; try { v = Console.GetConvarNumber("mp_timelimit"); } catch (e) {} if (v === L.FROM) { Console.ServerCommand("mp_timelimit " + L.TO); log("mp_timelimit was " + v + " (CS2's own): set " + L.TO); } }
  return n;
}
function cvarWatch(secs, why) { const RC = CONFIG.ROUNDCFG; if (!RC) return; cvarUntil = Math.max(cvarUntil, TNOW + secs); cvarAt = Math.min(cvarAt || TNOW, TNOW + (RC.CHECK_EVERY || 2)); cvarWhy = why; }
// The bots of CS2's own mode config go (the same rule on Trench Warfare): bot_quota 0 when bot_quota_mode is `fill` or `competitive`, which only Valve's
// files use, or `normal` with exactly 10 (CS2's value when no file sets one). Another number with `normal` was set on purpose and stays. That config
// comes after OnActivate: looked at each second for 5 s, and when the round cvars show that it came later; done once, never again on this map. A
// setting that can't be read: hands off
let botCfgAt = 0, botCfgN = 0;
function tickBotCfg(late) {
  if (!botCfgAt || TNOW < botCfgAt) return;
  if (++botCfgN > 5 && !late) { if (TNOW > cvarUntil) botCfgAt = 0; return; }
  botCfgAt = TNOW + 1;
  let q, m; try { q = Console.GetConvarNumber("bot_quota"); m = Console.GetConvarString("bot_quota_mode"); } catch (e) { return; }
  if (!(q > 0) || !(m === "fill" || m === "competitive" || (m === "normal" && q === 10))) return;
  botCfgAt = 0; Console.ServerCommand("bot_quota 0"); stats.botCfg = (stats.botCfg || 0) + 1;
  log("bot_quota was " + q + " (" + m + ", CS2's mode config): set 0. For bots: bot_quota_mode normal and bot_quota <n>, not 10");
}
function tickRoundCfg() {
  tickBotCfg(false);
  const RC = CONFIG.ROUNDCFG; if (!RC) return;
  if (TNOW < cvarUntil && TNOW >= cvarAt) { cvarAt = TNOW + (RC.CHECK_EVERY || 2); if (enforceCvars(cvarWhy || "late mode cfg")) tickBotCfg(true); }
  if (warmupAt && TNOW >= warmupAt) {
    warmupAt = 0;
    let w = false; try { w = !!GameRules.IsWarmupPeriod(); } catch (e) {}
    if (w && RC.END_WARMUP) { try { GameRules.EndWarmup(); stats.warmupEnded = (stats.warmupEnded || 0) + 1; log("warmup ended by the map (CONFIG.ROUNDCFG.END_WARMUP)"); } catch (e) { logErr("EndWarmup", e); } }
  }
}
// (PT9 issue 1b) the pick window: while frozen, or while a human here has no HUD yet, the assault is pushed out to PICK_MIN s from now
// (PICK_EXT_MAX s a round at most; game.start follows game.phaseEnd as startGame sets it). "No HUD yet" counts only for a client just
// seen (the HUDRUN.READY wait at map load): a client whose HUD keeps failing (or one that never loads) does not hold every round.
function pickWindow(p) {
  const G = CONFIG.GAME;
  if (game.phase !== "prep" || game.over || !(G.PICK_MIN > 0) || p.hudOff) return;
  const joining = !hudReady(p) && !p.hudErr && p.seenAt > 0 && TNOW - p.seenAt < (CONFIG.HUDRUN.READY || 2) + 1;
  if (!game.frozen && !joining) return;
  if (game.prepExtRound !== game.round) { game.prepExtRound = game.round; game.prepExt = 0; }
  const want = TNOW + G.PICK_MIN - game.phaseEnd, room = (G.PICK_EXT_MAX || 15) - (game.prepExt || 0);
  if (!(want > 0.02) || room <= 0) return;
  const add = Math.min(want, room);
  game.phaseEnd += add; game.start = game.phaseEnd; game.prepExt = (game.prepExt || 0) + add;
  stats.prepExt = (stats.prepExt || 0) + add;
}
const KEYS_LOBBY = [CSInputs.USE, CSInputs.ATTACK, CSInputs.ATTACK2, CSInputs.RELOAD];
const keyBits = (list) => ({ list, bits: list.reduce((a, b) => a | b, 0) });
const KS_ALL = keyBits(KEYLIST), KS_LOBBY = keyBits(KEYS_LOBBY), KS_GUN = keyBits([CSInputs.USE, CSInputs.RELOAD, CSInputs.ATTACK]), KS_RIDE = keyBits([CSInputs.USE]),
      KS_CHUTE = keyBits([CSInputs.FORWARD, CSInputs.BACK, CSInputs.LEFT, CSInputs.RIGHT, CSInputs.USE, CSInputs.ATTACK]),
      KS_FOOT = KS_RIDE, KS_FIRE = keyBits([CSInputs.USE, CSInputs.ATTACK]);      // (24 Dec) F does nothing on foot: 34_ability.js
function keySet(p) {
  if (!p.deployed) return KS_LOBBY;
  if (p.afk || p.board || (tickNo + p.slot) % 16 === 0) return KS_ALL;
  if (p.heli) { const s = p.heli.seats[p.seat], k = s ? s.kind : ""; return k === "gunner" ? KS_GUN : k === "rider" ? KS_RIDE : KS_ALL; }
  if (p.mount >= 0) return KS_GUN;
  if (p.chute) return KS_CHUTE;
  return p.kit === "at" || p.protectUntil ? KS_FIRE : KS_FOOT;
}
// (PT9 1b) a key pressed and let go inside one tick (a hitching server) is caught as an edge too, in the briefing room only
function lobbyEdges(pawn) {
  let k = 0;
  for (const b of [CSInputs.ATTACK, CSInputs.ATTACK2, CSInputs.RELOAD]) { try { if (pawn.WasInputJustPressed(b)) k |= b; } catch (e) {} }
  return k;
}
// (PT9 issue 1c) the clickable class menu is used when it is on and this build's HUD has the buttons (out/hud.json)
function clickMenu() { const CM = CONFIG.GAME.CLICK_MENU; return !!(CM && CM.ON) && hudHas("mv_cls_b1") && hudHas("mv_cls") && uiHas("classPopup"); }
function lobby(p, pawn, team, pressed, held, dt) {
  if (p.hidden || p.moveNone) { hidePawn(p, pawn, false); freeze(p, pawn, false); }      // nobody waits in the briefing room shrunk or frozen
  if (p.tint !== 255) setTint(p, pawn, 255);
  if (!p.role) chooseRole(p, team);
  // prep: the whole side waits for the assault (overhaul 1); a respawn waits for its side's wave (OnPlayerReset)
  if (game.phase === "prep" && !game.over && p.deployAt < game.phaseEnd) p.deployAt = game.phaseEnd;
  if (p.bot) { if (TNOW >= p.deployAt) deploy(p, pawn); else if (p.uniformDone) p.quietAt = tickNo; return; }
  pickWindow(p);                                                       // (PT9 1b)
  if (game.phase === "prep" && !game.over && p.deployAt < game.phaseEnd) p.deployAt = game.phaseEnd;
  pressed |= lobbyEdges(pawn) & ~p.prevKeys;
  if (p.role === "infantry") {
    // (PT9 1c) the cursor over the class menu: once a stay in the briefing room, once his HUD is up, until he clicks a class (or MAX s)
    const CM = CONFIG.GAME.CLICK_MENU;
    // (only with his pawn really in the briefing room: after a script reload every record starts undeployed while the pawns are in the field)
    let here = false; try { const o = pawn.GetAbsOrigin(); here = !!o && o.z < LOBBY_Z + 400; } catch (e) {}
    if (!p.capOn && here && p.capStay !== p.lobbyAt && clickMenu() && hudReady(p) && !game.over && TNOW - p.lobbyAt > 0.3 && p.deployAt - TNOW > 1) {
      hudCapture(p, true);
      if (p.capOn) { p.capStay = p.lobbyAt; classCard(p, p.cls, "", Math.max(4, p.deployAt - TNOW + 1)); p.cardRound = stats.rounds; }
    }
    if (p.capOn && (game.over || TNOW - p.capAt > ((CM && CM.MAX) || 40))) hudCapture(p, false);
    if (p.capOn && (p.clsUntil || 0) - TNOW < 1.5) classCard(p, p.cls, "", Math.max(4, p.deployAt - TNOW + 1));      // kept up while it can be clicked
    // (S3) the class card: once a round on arrival in the briefing room (then at every pick), so every soldier sees what each class does
    if (p.cardRound !== stats.rounds && hudReady(p) && TNOW - p.lobbyAt > 0.5) { p.cardRound = stats.rounds; classCard(p, p.cls, ""); }
    if (pressed & CSInputs.RELOAD) { const ch = spawnChoices(p); p.spawnSel = ch[(Math.max(0, ch.indexOf(p.spawnSel)) + 1) % ch.length]; }
    // the class picker: MOUSE1 next, MOUSE2 previous (not in the first half second: a key still held from the last life)
    if (TNOW - p.lobbyAt > 0.5 && (pressed & (CSInputs.ATTACK | CSInputs.ATTACK2))) {
      if (pickClass(p, (pressed & CSInputs.ATTACK) ? 1 : -1)) stats.classPicks++;
      if (!hudReady(p)) p.cardRound = -1;            // (PT9 1b) a pick made before his HUD was up: the card comes up with it
    }
  }
  // (S2 review A2: the plan's "bought with a key in the lobby") the armory card in the briefing room too: HOLD E opens it / buys, E is the next line (tickArmory).
  // A rifle / AWP bought here is his kit at the deploy (with its class), the pilot seat makes him PILOT at once. No grenades here.
  let lp = "", lh = 0;
  if (TNOW - p.lobbyAt > 0.5) {
    const key = tickTapHold(p, pawn, dt, held, pressed);
    lp = tickArmory(p, pawn, key);
    if (!lp && reqAffordable(p)) lp = "HOLD E  ARMORY";
    if (key.frac > 0 && armoryEntries(p).length) lh = key.frac;
  }
  if (lh > 0) { drawHold(p, p.armory ? "BUY" : "ARMORY", lh); p.lobHold = true; } else if (p.lobHold) { p.lobHold = false; drawHold(p, "", 0); }
  // (perf pass) the card's lines every BRIEF_EVERY ticks, and at once after a key, a cursor, a new class or a new stay
  if (pressed || p.briefStay !== p.lobbyAt || p.briefCap !== p.capOn || p.briefCls !== p.cls || (tickNo + p.slot) % CONFIG.HUDCFG.BRIEF_EVERY === 0) {
    p.briefStay = p.lobbyAt; p.briefCap = p.capOn; p.briefCls = p.cls; drawBrief(p, team);
  }
  drawReq(p);
  if ((tickNo + p.slot) % 16 === 0) { drawFeed(p); drawObjective(p); }         // the round's state while waiting (overhaul 1)
  hClass(p, "mv_status", "show", false);
  if (lp) { hText(p, "mv_prompt_text", lp); msgFit(p, "mv_prompt", lp); }
  hClass(p, "mv_prompt", "show", !!lp);
  hClass(p, "mv_toast", "show", TNOW < p.toastUntil);
  if (TNOW >= p.deployAt) { hClass(p, "mv_brief", "show", false); deploy(p, pawn); }
  else if (!pressed && !p.prevKeys && !p.armory && p.role && hudReady(p) && !p.hudDirty) { p.quietAt = tickNo; p.quietStay = p.lobbyAt; }      // (perf pass: isQuiet)
}
function commonHud(p, prompt) {
  if (p.bot) return;
  const b = (TNOW < p.toastUntil ? 1 : 0) | (TNOW < p.bannerUntil ? 2 : 0);
  if (p.scrGen === p.hudGen && p.scrBits === b && p.scrPrompt === prompt) return;      // (perf pass: hudBump)
  p.hudMiss = false; p.scrBits = b; p.scrPrompt = prompt;
  hText(p, "mv_prompt_text", prompt); if (prompt) msgFit(p, "mv_prompt", prompt); hClass(p, "mv_prompt", "show", !!prompt);
  hClass(p, "mv_toast", "show", TNOW < p.toastUntil);
  hClass(p, "mv_banner", "show", TNOW < p.bannerUntil);
  p.scrGen = hudKept(p);
}
// (perf pass) what stands within reach of a 64 u cell of the ground: emplaced guns, artillery, arms racks, aid crates, capture circles. They never move, so a man
// far from all of them (most men) skips four searches a tick. Worked out per cell when somebody first stands in it; again when the points are.
const NEAR_MOUNT = 1, NEAR_GUN = 2, NEAR_KIT = 4, NEAR_AID = 8, NEAR_FLAG = 16, NEAR_KNOWN = 128;
// (M: the cell's half diagonal 46 u and what a man runs in the 7 ticks isQuiet may skip)
const nearCell = new Uint8Array(CELLS * CELLS);
let nearPts = null;
function nearBits(pos) {
  if (nearPts !== points) { nearPts = points; nearCell.fill(0); }
  const c = cellOf(pos.x, pos.y);
  if (c < 0) return 255;
  if (nearCell[c]) return nearCell[c];
  const at = v3((c % CELLS - 128) * 64 + 32, (Math.floor(c / CELLS) - 128) * 64 + 32, 0), M = 76, ST = CONFIG.STATION_RADIUS + M, A = CONFIG.AID;
  let b = NEAR_KNOWN;
  if (mounts.some((q) => dist2(at, q.seat.pos) < CONFIG.MOUNT.USE_RADIUS + M)) b |= NEAR_MOUNT;
  if (TEAMS.some((t) => (guns[t] || []).some((g) => dist2(at, g.pos) < CONFIG.ARTY.BREECH_RADIUS + M || (g.seat && dist2(at, g.seat.pos) < ST)))) b |= NEAR_GUN;
  if (points.kit.some((k) => dist2(at, k.pos) <= ST)) b |= NEAR_KIT;
  if (A && flags.some((f) => f.aid && (dist2(at, f.aid.pos) <= A.RADIUS + M || (f.aid.prompt && dist2(at, f.aid.prompt) <= A.RADIUS + M)))) b |= NEAR_AID;
  if (flags.some((f) => dist2(at, f.pos) <= f.r + M)) b |= NEAR_FLAG;
  return (nearCell[c] = b);
}
function kitStationNear(p, pos) {
  for (const k of points.kit) {
    if (dist2(pos, k.pos) > CONFIG.STATION_RADIUS || Math.abs(pos.z - k.pos.z) > 100) continue;
    if (k.team ? k.team === p.team : (flagById(k.flag) || {}).owner === p.team) return k;
  }
  return null;
}
// (perf pass) most players do nothing the script must answer: a human on foot (or waiting in the briefing room) whose last full look left
// nothing running (p.quietAt, set at its end) is only asked for his keys on 7 ticks of 8 (QUIET_EVERY). Any key, and a timer that is due, is a full look at
// once; his own full tick is (tickNo + slot) % 8 === 0, which every 8 / 16 tick job of thinkPlayer falls on. What can be up to 7 ticks
// late: a prompt, a toast or banner coming or going.
function isQuiet(r) {
  const p = r.p;
  if ((tickNo + p.slot) % CONFIG.HUDCFG.QUIET_EVERY === 0 || !r.alive || r.team !== p.team || p.heli || p.mount >= 0 || p.board || p.aidPend || p.steal || p.ropeUntil || p.chute || p.atGiveAt || !p.uniformDone || !p.sane) return false;
  if (p.bot) {      // a bot on foot: until its leash, its rocket or its aid check is due
    if (!p.deployed) { if (TNOW >= p.deployAt || !p.role) return false; p.quietAt = tickNo; return true; }
    if ((TNOW >= p.leashAt && !p.aiRole) || (p.kit === "at" && TNOW >= p.atReadyAt) || (p.here && TNOW >= (p.aidBotAt || 0))) return false;
    if (p.protectUntil || p.protectBase || p.protectPilot) tickCover(p, r.pos);
    p.quietAt = tickNo; return true;
  }
  const pawn = r.pawn;
  if (!p.deployed) {
    if (TNOW >= p.deployAt || game.frozen || p.quietStay !== p.lobbyAt || keys(pawn, KEYS_LOBBY) || lobbyEdges(pawn)) return false;
    p.keysRead = KS_LOBBY.bits;
  } else {
    if (p.quietStay !== -1 || p.capOn) return false;
    const K = keySet(p);
    if (keys(pawn, K.list)) return false;
    if (nearBits(r.pos) & NEAR_KIT) { try { if (pawn.WasInputJustPressed(CSInputs.USE)) return false; } catch (e) {} }      // (a tap of E at a rack shorter than a tick)
    p.keysRead = K.bits;
    if (p.protectUntil || p.protectBase || p.protectPilot) tickCover(p, r.pos);      // the deploy cover ends on the very tick, as before (his first shot is a key)
  }
  p.prevKeys = 0; p.quietAt = tickNo;
  return true;
}
function thinkPlayer(r, dt) {
  const p = r.p, pawn = r.pawn;
  // (PT9 1c) the safety net: a cursor is never kept on a player who is deployed, dead, on no side, without a HUD, or past CLICK_MENU.MAX
  if (p.capOn && (p.deployed || !r.alive || (r.team !== T && r.team !== CT) || !hudReady(p) || (r.pos && r.pos.z > LOBBY_Z + 400) || TNOW - p.capAt > ((CONFIG.GAME.CLICK_MENU && CONFIG.GAME.CLICK_MENU.MAX) || 40))) { hudCapture(p, false); stats.capNet = (stats.capNet || 0) + 1; }
  // (J4 review) and a capture the script lost track of (a round restart that kept the layouts): his copy is asked every 128 ticks
  else if (!p.bot && !p.capOn && (p.deployed || !r.alive) && (tickNo + p.slot) % 128 === 0) hudCaptureAudit(p);      // (join review: on his full tick, isQuiet skips the others: slot * 2 left 7 slots of 8 out)
  if (!p.bot) { const on = TNOW < p.infoUntil; if (p.scrInfo !== on || p.scrInfoGen !== p.hudGen) { p.hudMiss = false; hClass(p, "mv_info", "show", on); p.scrInfo = on; p.scrInfoGen = hudKept(p); } }
  // the overhaul panels' timers for players who never reach drawObjective: spectators and players on no side yet (fix pass 16 Dec:
  // an announcement sent to everyone stayed on a spectator's screen until the next round)
  if (!p.bot && r.team !== T && r.team !== CT && (tickNo + p.slot) % 16 === 0 && typeof hudTimers === "function") hudTimers(p);
  if (!r.alive) {
    if (p.heli || p.mount >= 0 || p.board) { if (p.heli && pawn) leaveHeli(p, pawn, "dead"); dropSeats(p); }
    const ban = TNOW < p.bannerUntil;
    if (!p.bot && (p.scrDead !== p.hudGen || p.scrDeadBan !== ban)) {
      p.hudMiss = false; p.scrDeadBan = ban;
      hClass(p, "mv_board", "show", false); hClass(p, "mv_prompt", "show", false); hClass(p, "mv_fly", "show", false); hClass(p, "mv_gun", "show", false); hClass(p, "mv_hold", "show", false); hClass(p, "mv_banner", "show", ban);
      p.scrDead = hudKept(p);
    }
    if (!p.bot) {
      uiSight(p, null);
      if ((p.team === T || p.team === CT) && (tickNo + p.slot) % 16 === 0) drawObjective(p);      // dead: the round's state stays up
    }
    return;
  }
  const team = r.team;
  if (team !== T && team !== CT) return;
  if (p.team !== team) {
    if (p.team) { stats.teamSwitches++; leaveTeam(p, pawn); } else seatBack(p, team);
    p.brgTok = 0; p.brgStreak = 0; p.lastHit = null;                         // (overhaul 4 fix pass) no barrage earned against the new side
    p.msnTok = 0; p.msnStreak = 0; p.reconTok = 0; p.reconStreak = 0;        // (killstreak pass) nor a fire mission, nor a recon run
    p.role = null; p.team = team; p.deployed = false; p.deployAt = TNOW + CONFIG.LOBBY_FIRST; p.waveFrom = 0; p.uniformDone = false; p.kit = "rifle"; p.spawnSel = "base";
    p.skinPend = "";                               // (S4) no model held for the old side
    shopSide(p);                                   // (29_shop.js) what he wears from the server's shop on this side
    // the class starts over on the new side (fix pass 16 Dec: cls and the pick used to carry across the switch)
    p.cls = "rifleman"; p.clsPick = false; p.kitNext = "";
  }
  if (!p.sane) { sanitise(p, pawn); stats.sanitised++; }
  // the skin (overhaul 2): by side, class, PILOT; a string compare every SKIN_EVERY ticks, SetModel only when it changes
  if (!p.uniformDone || (tickNo + p.slot) % (CONFIG.SKIN_EVERY || 8) === 0) {
    const ts = modOn ? clock() : 0;
    applySkin(p, pawn);                            // (S4 review R1) one it held (dead, spawn grace) is decided afresh here, never set from memory
    if (modOn) { const d = clock() - ts; modAdd("p.skin", d); modT += d; }      // (S1 timing: the skin's share, not the player's)
  }
  let held = 0, pressed = 0;
  // (PT9 / perf B3) the briefing room reads only the keys it uses (5 of 12)
  // (perf pass) the field too: on foot E and what the kit fires, on a gun E, R and MOUSE1; all twelve in the pilot's seat, at the sight
  // and every 16 ticks (tickAfk). A key not read last tick is no fresh press (keysRead): stepping aboard with W down pushes nothing.
  if (!p.bot) {
    const K = keySet(p);
    held = keys(pawn, K.list); pressed = held & ~p.prevKeys & (p.keysRead === undefined ? -1 : p.keysRead); p.prevKeys = held; p.keysRead = K.bits;
  }
  if (!p.deployed) { lobby(p, pawn, team, pressed, held, dt); return; }
  if (!p.bot) {
    if ((tickNo + p.slot) % 16 === 0) { drawObjective(p); drawFeed(p); }
    // overhaul 4 (R2): the first deploy queues the first-time hints (once per mechanic per player per map, 70_hud hintOnce)
    if (p.hintAt && TNOW >= p.hintAt) { p.hintAt = 0; if (typeof hintOnce === "function") { hintOnce(p, "keys"); } }     // (killstreak pass: the "mission" hint comes with the first token, msnStreak)
    if (p.protectUntil && ((held & CSInputs.ATTACK) || TNOW >= p.protectUntil)) p.protectUntil = 0;      // the deploy cover ends with the first shot
    tickAfk(p, pawn, r, held);
  }
  // (PLAN_SPAWN B4) bots too: the base cover ends on leaving the own base zone, a PILOT's on boarding (62_spawnsafe)
  if (p.protectUntil || p.protectBase || p.protectPilot) tickCover(p, r.pos);
  if (p.heli) {
    if (p.bot) tickAISeat(p, pawn, dt); else { tickSeat(p, pawn, dt, pressed, held); hClass(p, "mv_hold", "show", false); commonHud(p, seatPrompt(p)); }
    return;
  }
  if (p.mount >= 0) {
    if (p.bot) tickAIMount(p, pawn, dt); else { tickMount(p, pawn, dt, pressed, held); hClass(p, "mv_status", "show", false); commonHud(p, ""); }
    return;
  }
  // (23 Dec) a passenger in the air under his parachute (33_chute.js): nothing on the ground is his until he is down
  if (p.outH) { if (tickOut(p, pawn, r.pos)) return; }      // (31_hull.js) just out of a seat and still inside the hull: put out of it
  if (p.chute) { p.ringOutAt = 0; tickChute(p, pawn, r.pos, dt, held); if (p.chute) { if (!p.bot) commonHud(p, "W A S D  STEER"); return; } }
  // overhaul 5 (walled valley): on foot outside the ring = stuck (moat, outer bank): a toast, then a kill after RING.OUT_S s.
  // (overhaul 6 integration, C9) outside the FOOT line too (10_util playOut): the freed band behind W2's rubble and clips
  if ((RING_POLY || FOOT_POLY) && (tickNo + p.slot) % CONFIG.RING.EVERY === 0) {
    if (!playOut(r.pos.x, r.pos.y)) p.ringOutAt = 0;
    else if (!p.ringOutAt) { p.ringOutAt = TNOW; toast(p, "OUT OF BOUNDS: RESPAWNING", CONFIG.RING.OUT_S); }
    else if (TNOW - p.ringOutAt >= CONFIG.RING.OUT_S) { p.ringOutAt = 0; stats.ringOut++; scriptKill(pawn, null, "crash"); return; }
  }
  // (PLAN_SPAWN B1) an enemy on foot in this side's spawn sanctuary: told, then killed after SANCT.WARN s inside (62_spawnsafe)
  if ((tickNo + p.slot) % 8 === 0) { if (tickSanctuary(p, pawn, r.pos)) return; }
  if (p.sightOn) uiSight(p, null);
  if (p.board) { tickBoard(p, pawn, dt, pressed, held); commonHud(p, ""); return; }
  if (p.ropeUntil) tickRope(p, pawn);
  if (p.bot) { botAid(p, pawn); tickBot(p, pawn, r.pos); p.quietAt = tickNo; return; }
  // a human on foot: the first thing in reach gets the prompt and the E key
  const pos = r.pos, use = (pressed & CSInputs.USE) !== 0;
  if (p.scrFoot !== p.hudGen) { p.hudMiss = false; hClass(p, "mv_fly", "show", false); hClass(p, "mv_board", "show", false); hClass(p, "mv_gun", "show", false); p.scrFoot = hudKept(p); }
  if (p.role === "infantry") tickAT(p, pawn, pressed);
  const nb = nearBits(pos);
  let prompt = (nb & NEAR_GUN) || p.holdKind ? tickBattery(p, pawn, pos, dt, pressed, held) : "";
  let useHere = !!prompt;                         // E does something here: no ability from this press (34_ability.js)
  if (!prompt && (nb & NEAR_MOUNT)) {
    const m = mountNear(p, pos);
    if (m) {
      if (!mountFree(m, p)) { const side = mountSide(m); prompt = m.team && m.team !== p.team ? "" : side && side !== p.team && m.flag ? "HOLD " + m.flag.id.toUpperCase() + " FIRST" : "GUN TAKEN"; }
      else if (use) { takeMount(p, pawn, m); return; }
      else { prompt = "E  MAN GUN"; useHere = true; }
    }
  }
  if (!prompt) {
    const b = boardable(p, pos);
    if (b) {
      if (use) { enterHeli(p, pawn, b.h, b.idx); return; }
      const k = b.h.seats[b.idx].kind;                // (overhaul 4, R1: the seat in one word)
      prompt = k === "pilot" ? "E  FLY" : k === "gunner" ? "E  GUNNER" : "E  RIDE"; useHere = true;
    } else if (use && heliFull(p, pos)) toast(p, "NO FREE SEAT", 2);      // (26 Dec: an Apache with a gunner has none; nothing at all was said)
  }
  // (S3) a PILOT at a landed, empty enemy helicopter: hold E to steal it (32_steal.js)
  let stealHold = 0;
  if (!prompt || p.steal) {
    const st = tickSteal(p, pawn, pos, held, pressed);
    if (st && st.done) return;
    if (st) { prompt = st.prompt; stealHold = st.hold; useHere = true; }
  } else if (p.steal) stealCancel(p, "busy");
  // the flag's aid station (overhaul 2): before the rack, which may stand on the same spot (the rack gets E back while the cooldown runs)
  const rack = p.role === "infantry" && (nb & NEAR_KIT) ? kitStationNear(p, pos) : null;
  if (!prompt) { const ap = tickAid(p, pawn, (nb & NEAR_AID) ? pos : null, pressed, !!rack); if (ap) prompt = ap; } else aidSettle(p, pawn);
  drawReq(p);
  let holdText = "", holdFrac = 0;
  if (!prompt && rack) {
    // at a rack E does two things (34_ability tickTapHold): a tap is the next kit, HOLD E the armory (25_weapons tickArmory; with its card open the tap is the
    // next line), or on a server without one his ability as everywhere else. So a SUPPORT who holds E beside a rack keeps his machine gun
    const k = rack, key = tickTapHold(p, pawn, dt, held, pressed), sold = armoryEntries(p).length > 0, ap = tickArmory(p, pawn, key);
    if (ap) prompt = ap;
    else {
      const nx = nextKit(p, !!k.flag);
      if (key.tap && nx) { setKit(p, pawn, nx, !!k.flag); return; }
      if (key.hold && !sold && abilityOf(p)) abilityFire(p, pawn);
      // (overhaul 4, item 10: the armory's word only while an upgrade is affordable; otherwise the kit E gives)
      prompt = reqAffordable(p) ? "HOLD E  ARMORY" : nx ? "E  " + gunLabel(CONFIG.KITS[nx], p.team) : "";
    }
    if (key.frac > 0) { holdText = sold ? (p.armory ? "BUY" : "ARMORY") : abilityOf(p) && !abilityBlock(p) ? abilityName(p) : ""; holdFrac = holdText ? key.frac : 0; }
  } else {
    closeArmory(p);
    const f = tickAbility(p, pawn, dt, held, pressed, !useHere);
    if (f > 0) { holdText = abilityName(p); holdFrac = f; }
  }
  if (p.holdKind === "repair") { holdText = "REPAIRING"; holdFrac = p.holdT / CONFIG.ARTY.REPAIR_HOLD; }
  if (stealHold > 0) { holdText = "STEALING"; holdFrac = stealHold; }
  if (holdFrac > 0) { drawHold(p, holdText, holdFrac); p.scrHold = -1; }
  else if (p.scrHold !== p.hudGen) { p.hudMiss = false; drawHold(p, "", 0); p.scrHold = hudKept(p); }
  if (tickNo >= p.statusAt) { { const E = CONFIG.HUDCFG.STATUS_EVERY; p.statusAt = tickNo + E - (tickNo + p.slot) % E; } drawStatus(p, team); }
  // (perf pass) the flags move four times a second (tickFlags): the line about his flag is written once per move
  if (!prompt && p.here) {
    if (p.fpAt !== game.flagAt || p.fpHere !== p.here || p.fpPhase !== game.phase || p.fpTeam !== p.team) { p.fpAt = game.flagAt; p.fpHere = p.here; p.fpPhase = game.phase; p.fpTeam = p.team; p.fpText = flagPrompt(p); }
    prompt = p.fpText;
  }
  commonHud(p, prompt);
  // nothing running: the next ticks only read his keys (isQuiet); an aid crate in reach is walked into, so it is asked every tick
  if (!held && !(nb & NEAR_AID) && !p.holdKind && !p.armory && !p.afk) { p.quietAt = tickNo; p.quietStay = -1; }
}

// ------------------------------------------------------------------ events
function noScreenLightning() { if (!CONFIG.SCREEN_LIGHTNING) { entCache.delete("mv_lightning_flash"); fire("mv_lightning_flash", "Kill"); entCache.delete("mv_lightning_flash"); } }      // (09_cfg_guest)
Instance.OnActivate(() => {
  for (const c of CONFIG.BOT_PATH_FREE ? [...CONFIG.CVARS, "bot_path_require_reachable_goal 0"] : CONFIG.CVARS) try { Console.ServerCommand(c); } catch (e) { logErr("cvar " + c, e); }      // (one that CS2 refuses stops nothing)
  log("mg_monsoon script " + VERSION + " - flags " + LAYOUT.flags.length);
  entCache.clear(); points = null; lastTick = now(); TNOW = lastTick; game.start = 0;
  botCfgAt = TNOW + 1; botCfgN = 0;
  noScreenLightning();
  srvInit();                                    // (overhaul 6, S1) hello to a WarfareMode plugin, if the server has one
  // (PT9 1a) the mode config comes after this: its cvars are read back and set again for ROUNDCFG.CHECK_FOR s; a warmup is ended at +1 s
  if (CONFIG.ROUNDCFG) { cvarUntil = 0; cvarAt = TNOW + 1; cvarWatch(CONFIG.ROUNDCFG.CHECK_FOR || 45, "mode cfg after load"); cvarAt = TNOW + 1; warmupAt = TNOW + 1; }
  Instance.SetThink(think);
  Instance.SetNextThink(now());
});
// CS2 is about to take the map's entities away: a rotor, cockpit or warning loop still on would have no emitter left to stop it
if (typeof Instance.OnBeginRoundRestart === "function") {
  Instance.OnBeginRoundRestart(() => { TNOW = now(); for (const h of allHelis) { try { heliAudioOff(h); } catch (e) { logErr("round restart", e); } } });
}
Instance.OnRoundStart(() => {
  TNOW = now();
  try { noScreenLightning(); } catch (e) { logErr("lightning", e); }
  try { if (enforceCvars("round start")) tickBotCfg(true); cvarWatch((CONFIG.ROUNDCFG && CONFIG.ROUNDCFG.ROUND_FOR) || 6, "round start"); } catch (e) { logErr("round cvars", e); }      // (PT9 1a)
  // (J4 review) a warmup that starts later than the load check (the first human waking an empty, hibernating server; a plugin's or
  // the mode's mp_warmup_start) is checked 1 s into each round too: a warmup round starts with OnRoundStart, the round after it does not loop
  if (CONFIG.ROUNDCFG && CONFIG.ROUNDCFG.END_WARMUP && !warmupAt) warmupAt = TNOW + 1;
  resetRound(false);
  log("round " + stats.rounds + " start (" + VERSION + ")");
  Instance.SetThink(think); Instance.SetNextThink(now());
});
Instance.OnPlayerReset(({ player }) => {
  const pawn = live(player); if (!pawn) return;
  const s = slotOfPawn(pawn); if (s < 0) return;
  const p = P(s);
  TNOW = now();
  if (!p.bot) hudCoverSoon();                      // (15_hudguard.js) he may have watched somebody until now
  dropSeats(p);
  if (p.hidden) hidePawn(p, pawn, false);
  if (p.moveNone) freeze(p, pawn, false);
  if (p.tint !== 255) { p.tint = -1; setTint(p, pawn, 255); }
  p.uniformDone = false; p.uniformAt = TNOW + CONFIG.UNIFORM_DELAY;
  p.spawnAt = TNOW;                                // (S4) the skin's spawn grace starts here (ClothCrashGuard rule)
  p.skinAsk = "";                                  // (22 Dec) a new pawn: the plugin is asked again even inside SKIN_RESEND (a death or a round restart within 3 s of the last line left him in his agent model)
  p.skinPend = "";                                 // (S4 review R1) a skin held while dead is dropped: applySkin decides again for the new pawn (last request wins, one SetModel)
  p.deployed = false; p.prevKeys = 0; p.lobbyAt = TNOW;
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
    // the first human on an empty server: what started with the map had nobody to hear it
    let first = true; for (const q of players.values()) if (q !== p && !q.bot && q.hudReady) first = false;
    if (first) standAgain();
    p.hudReady = true; if (!p.seenAt) p.seenAt = TNOW;
    hudReset(p); stats.hudActivates++; hudCoverSoon();
    // (J4 review) a human coming in: the round cvars and a warmup are checked again (the load check ran on an empty server)
    if (CONFIG.ROUNDCFG) { cvarWatch(CONFIG.ROUNDCFG.ROUND_FOR || 6, "player joined"); if (CONFIG.ROUNDCFG.END_WARMUP && !warmupAt) warmupAt = TNOW + 1; }
    // (overhaul 4 fix pass) the reset wiped "ROUND n", sent before any client was up at map start: a screen that comes up during the
    // prep gets it for the rest of its ROUND_SECS (round 1 showed no ROUND card at all)
    const left = (game.roundAnnAt || 0) + (CONFIG.HUDCFG.ROUND_SECS || 4) - TNOW;
    if (game.phase === "prep" && game.round > 0 && !game.over && p.roundAnn !== game.round) { p.roundAnn = game.round; uiAnnounce(p, "ROUND " + game.round, scoreLine(), "round", Math.max(2.5, left)); }
  });
}
// (PT9 issue 1c) a click on the class menu (mv_cls_b<n>: CLASS_ORDER[n - 1]) or on the deploy point (mv_brief_bsp), briefing room only.
// A class that he now has gives the keys back (CLICK_MENU.RELEASE_ON_PICK); a click from a deployed player only lets a cursor go.
if (typeof Instance.OnCustomHudClicked === "function") {
  Instance.OnCustomHudClicked(({ player, buttonId }) => {
    TNOW = now();
    let s = -1; try { s = player ? player.GetPlayerSlot() : -1; } catch (e) {}
    const p = s >= 0 ? players.get(s) : undefined;
    stats.hudClicks = (stats.hudClicks || 0) + 1;
    if (!p || p.bot) return;
    if (p.deployed || (p.team !== T && p.team !== CT)) { if (p.capOn) hudCapture(p, false); return; }
    const id = String(buttonId || ""), m = /^mv_cls_b(\d)$/.exec(id);
    if (m) {
      const c = CONFIG.GAME.CLASS_ORDER[+m[1] - 1];
      if (c && clickClass(p, c)) { const CM = CONFIG.GAME.CLICK_MENU; if (CM && CM.RELEASE_ON_PICK) hudCapture(p, false); classCard(p, p.cls, ""); }
      return;
    }
    if (id === "mv_brief_bsp") { const ch = spawnChoices(p); p.spawnSel = ch[(Math.max(0, ch.indexOf(p.spawnSel)) + 1) % ch.length]; stats.spawnClicks = (stats.spawnClicks || 0) + 1; return; }
    stats.hudClickOther = (stats.hudClickOther || 0) + 1;
  });
}
// A human (dead, spectating) takes over a bot of his side (bot_controllable): he plays the bot's pawn until it dies or the round ends.
// The bot may be an AI pilot / gunner / crewman parked in a seat, shrunk and frozen: it gives everything up at once (its AI role, seat,
// gun crew, helicopter), so the human gets a normal infantryman's body where it stands, and the director picks another bot for the
// role. The human's own record plays that pawn (pawnOf / buildRoster), already deployed: no briefing room, no teleport (review 3).
// a body that came out of a helicopter seat with "role" has only a knife: its kit comes back with a deploy, and here none follows
function rearm(p, pawn) { try { const t = pawn.GetTeamNumber(); if (pawn.IsAlive() && !pawn.FindWeapon(pistolOf(p, t)) && !((p.role === "air" || p.kit === "pilot") && findGun(pawn, CONFIG.KITS.pilot.weapon[t]))) equip(p, pawn, false); } catch (e) { logErr("rearm", e); } }
function endBotControl(hs) {
  const e = botCtl.get(hs); if (!e) return;
  // (review) he left the server in a seat, in the bot's living body: out of it first, or the bot stays frozen there without weapons
  const sp = players.get(hs), sb = live(e.pawn); let up = false; try { up = !!sb && sb.IsAlive(); } catch (x) {}
  if (sp && up && (sp.heli || sp.mount >= 0 || sp.board)) { try { unseat(sp, sb, "role"); freeze(sp, sb, false); hidePawn(sp, sb, false); rearm(sp, sb); } catch (x) { logErr("bot left in a seat", x); } const bp = players.get(e.bot); if (bp) bp.sane = false; }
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
      freeze(bq, pawn, false); hidePawn(bq, pawn, false); rearm(bq, pawn);
    }
    botTaken.set(bs, hs); botCtl.set(hs, { bot: bs, pawn });
    stats.botTakeovers++;
    const hp = players.get(hs);
    if (hp) {
      dropSeats(hp);
      cancelAirWait(hp);                       // a helicopter request of his would put the bot's body in a helicopter: withdrawn (his !air
                                               // preference stays for his own next deploy)
      if (hp.role && hp.role !== "infantry") setRole(hp, "infantry", hp.team);
      hp.deployed = true; hp.deployedAt = TNOW; foughtFor(hp, hp.team); hp.first = false; hp.sane = false; hp.protectUntil = 0; hp.afk = false; hp.afkAt = TNOW; hp.afkPos = null;
      toast(hp, "BOT TAKEN OVER", 3);
    }
  });
}
// which stats bucket a CS2 weapon kill or hit belongs to
function weaponSrc(weapon) {
  let cls = ""; try { cls = weapon ? weapon.GetClassName() : ""; } catch (e) {}
  return cls === "weapon_negev" || cls === "weapon_m249" ? "mg" : "rifle";
}
Instance.OnPlayerKill(({ player, attacker, inflictor, weapon }) => {
  const victim = live(player); if (!victim) return;
  TNOW = now();
  const vs = slotOfPawn(victim), vp = vs >= 0 ? players.get(vs) : undefined;
  let vteam = 0; try { vteam = victim.GetTeamNumber(); } catch (e) {}
  const counted = !!vp && vp.deployed;
  // (PLAN_SPAWN B3) a small-arms kill from inside the killer's own base on a man more than NO_REWARD.DIST away earns nothing (no points,
  // streaks, merit, defence); the kill still shows and the ticket is still lost unless NO_REWARD.NO_TICKET. Worked out before the ticket.
  const ap = toPawn(attacker), gd = guestDied(vs);      // (37_guest.js) he harmed the map's guest: no killer, whoever CS2 names
  let as = -1, ateam = 0;
  if (!gd && ap && ap !== victim) { as = slotOfPawn(ap); try { ateam = ap.GetTeamNumber(); } catch (e) {} }
  const enemyKill = as >= 0 && ateam !== vteam;
  const a = enemyKill ? P(as) : undefined;
  const lh = vp && vp.lastHit, mark = dmgSrc || (lh && TNOW - lh.at <= 0.5 ? lh.src : ""), src = mark || (enemyKill ? weaponSrc(weapon) : "other");    // (before heliStreak: it clears lastHit)
  let baseKill = false;
  if (a && counted && typeof isBaseKill === "function") {
    let bpa, bpv; try { bpa = ap.GetAbsOrigin(); bpv = victim.GetAbsOrigin(); } catch (e) {}
    baseKill = isBaseKill(a, bpa, bpv, src);
    if (baseKill) { stats.baseKills = (stats.baseKills || 0) + 1; if (!a.bot) toast(a, "LONG SHOT FROM BASE - " + (armoryOpen() ? "NO POINTS" : "NO REWARD"), 2); }
  }
  const noTicket = (baseKill && !!CONFIG.SPAWNSAFE.NO_REWARD.NO_TICKET) || (!!gd && gd.free);      // (baseKill is only ever true with SPAWNSAFE on)
  if (vp) {
    if (vp.heli) leaveHeli(vp, victim, "dead");
    dropSeats(vp);
    vp.steal = null;
    if (vp.capOn) hudCapture(vp, false);          // (PT9 1c)
    if (!botCtl.has(vs)) reqLifeEnd(vp);          // (S3) the PILOT seat ends with his life (PT9: an earned one survives one death), not with a bot's body he plays
    if (counted) { stats.deaths++; vp.rdeaths++; if (!noTicket) loseTicket(vteam, CONFIG.CONQUEST.DEATH_COST); else if (gd) stats.guestFree = (stats.guestFree || 0) + 1; else stats.baseTicketsKept = (stats.baseTicketsKept || 0) + 1; if (!gd) try { missionAssist(vteam, victim.GetAbsOrigin()); } catch (e) {} }
  }
  if (counted) {
    const k = dmgSrc || (enemyKill ? weaponSrc(weapon) : "other"), side = stats.killsOn[vteam] || (stats.killsOn[vteam] = {});
    stats.killsBy[k] = (stats.killsBy[k] || 0) + 1; side[k] = (side[k] || 0) + 1;       // killsOn[team] = that team's deaths by source
  }
  if (gd && vp) vp.dmgBy.clear();
  if (baseKill && vp) vp.dmgBy.delete(a.slot);       // (B3: reqKill with no killer would count the killer's own damage as an assist)
  if (vp && counted) reqKill(vp, baseKill ? undefined : a, { now: dmgSrc, mark, weapon, inflictor }); else if (vp) vp.dmgBy.clear();
  try { msnStreak(counted && !baseKill ? a : undefined, vp, src); } catch (e) { logErr("msnStreak", e); }
  try { reconStreak(counted && !baseKill ? a : undefined, vp, src); } catch (e) { logErr("reconStreak", e); }   // (killstreak pass: the fire mission streak)
  if (a && counted && !baseKill) { try { reconAssist(vs, a); } catch (e) { logErr("recon", e); } }      // (36_recon: who marked him)
  if (typeof heliStreak === "function") { try { heliStreak(baseKill ? undefined : a, vp); } catch (e) { logErr("heliStreak", e); } }      // (overhaul 4, heli track: the barrage streak)
  if (!a) return;
  a.kills++; a.rk++;
  if (baseKill) return;
  a.merit++;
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
// fast-roping players and passengers under a parachute take no fall damage; crews at the board and players still in the briefing room only take enemy fire.
Instance.OnModifyPlayerDamage((ev) => {
  const v = ev.player, vs = slotOfPawn(v); if (vs < 0) return;
  const p = players.get(vs); if (!p || p.scripted) return;
  const ap = toPawn(ev.attacker);
  let enemy = false; try { enemy = !!(ap && ap !== v && ap.GetTeamNumber() !== v.GetTeamNumber()); } catch (e) {}
  // a weapon held by a seated player (helicopter seat, emplaced gun, plotting board) is for show: a gunner's dummy gun or the knife
  // in his hands never hurts anyone. The seat's real weapon is the script's (hurt / scriptKill: scriptHurting > 0). Overhaul 1.
  const q = ap && ap !== v ? players.get(slotOfPawn(ap)) : undefined;
  if (q && ev.weapon && !scriptHurting && (q.heli || q.mount >= 0 || q.board)) { stats.dummyBlocked++; return { abort: true }; }
  // (spawn review) the deploy cover ends when he hurts an enemy (bots have no key read; a knife's MOUSE2 is not ATTACK): never 8 s of
  // untouchable fighting. Before the guards below, so a hit on a covered or aboard enemy still counts as his first shot
  if (enemy && q && q.protectUntil) { q.protectUntil = 0; q.protectBase = false; q.protectPilot = false; stats.coverFired = (stats.coverFired || 0) + 1; }
  let why = "";
  if (p.heli) why = "aboard";
  else if ((ev.damageTypes & CSDamageTypes.FALL) && now() < p.noFallUntil) why = "fast-rope / parachute";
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
  // (spawn review) the spawn shield: enemy shells, rockets and helicopter weapons do no harm on foot inside his own sanctuary disc
  if (scriptHurting && dmgSrc && typeof sanctShield === "function" && sanctShield(p, v, dmgSrc)) { stats.sanctShield = (stats.sanctShield || 0) + 1; return { abort: true }; }
  // (PLAN_SPAWN B2) small arms fired from inside the shooter's own base at a man outside his own base: the base guns' fall-off curve
  // (62_spawnsafe baseFalloff, SPAWNSAFE.FALLOFF). The script's own damage (base guns, shells, rockets) is not touched (scriptHurting).
  let f = 1;
  if (enemy && q && !scriptHurting && ev.weapon && CONFIG.SPAWNSAFE && CONFIG.SPAWNSAFE.ON) f = baseFalloff(q, ap, p, v);
  if (f < 1) { stats.baseFalloff = (stats.baseFalloff || 0) + 1; return { damage: ev.damage * f }; }
});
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
// an HE grenade thrown while a box is down (28_crate): followed to where it goes off
if (typeof Instance.OnGrenadeThrow === "function") Instance.OnGrenadeThrow(({ projectile }) => { if (crates.length && projectile) { TNOW = now(); crateNade(projectile); } });
Instance.OnBulletImpact(({ weapon, hitEntity, position }) => {
  const h = heliOfEntity(hitEntity);
  if (!h) { const c = crateOfEntity(hitEntity); if (c) { TNOW = now(); crateBullet(c, weapon, position); } return; }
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
                    m14: "scout", sks: "scout", awp: "awp", smg: "smg", mac10: "smg", mp5: "smg", mp5sd: "smg" };     // (S3: !at and !carbine went with their classes)
function kitWord(w) { return (CONFIG.KIT_WORDS || {})[w] || KIT_WORDS[w]; }      // (asked each time: the server can take our own guns and their words away)
// (S3) class words: the four classes, and the old ones that merged into INFANTRY (assault, rto, at) so an old habit still lands
const CLASS_WORDS = { rifleman: "rifleman", infantry: "rifleman", inf: "rifleman", assault: "rifleman", rto: "rifleman", radioman: "rifleman", radio: "rifleman",
                      at: "rifleman", antitank: "rifleman", support: "support", mg: "support", medic: "medic", corpsman: "medic", sniper: "sniper", pilot: "pilot" };
Instance.OnPlayerChat(({ player, text }) => {
  if (!player) return;
  TNOW = now();
  const s = player.GetPlayerSlot(), p = P(s);
  // (fuzz) a word that every object answers to ("!constructor", "!class constructor") found something in the word and class tables: no word
  const words = String(text || "").trim().toLowerCase().split(/\s+/).map((w) => (w.replace(/^!/, "") in Object.prototype ? "" : w));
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
  else if (kitWord(cmd)) {
    if (!onTeam) return;
    // (overhaul 6, S2) the words name the weapons: !galil / !famas = the rifle, !ak / !m4 = the upgrade, !m4s = the US M4A1-S, !sniper =
    // the SSG 08 (the AWP once bought), !awp
    cmd = kitWord(cmd);
    if (cmd === "m4s" && p.team !== CT) cmd = "ak";
    if (cmd === "scout" && p.unlocks.has("awp") && kitAllowed(p, "awp", false)) cmd = "awp";
    if (p.role !== "infantry" || isPilot(p)) { toast(p, "PILOT: PISTOL ONLY", 3); return; }      // (overhaul 4: a PILOT changes class first)
    if (!kitOpen(p, cmd)) { upgradeTell(p, CONFIG.KITS[cmd].name[p.team], kitUnlockId(cmd)); return; }
    if (alive && p.deployed && !kitStationNear(p, pawn.GetAbsOrigin())) {
      if (kitAllowed(p, cmd, false)) { p.kitNext = cmd === p.kit ? "" : cmd; toast(p, gunLabel(CONFIG.KITS[cmd], p.team) + ": NEXT DEPLOY", 3); }
      else { stats.kitDenied++; toast(p, gunLabel(CONFIG.KITS[cmd], p.team) + ": ALL ISSUED", 3); }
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
    else if (w === "heli" || w === "helicopter") {
      // (26 Dec) the Apache carries no passengers: the free gunner's seat, or a plain word why not; the choice stays what it was
      if (sideRides(p.team)) { p.spawnSel = "heli"; toast(p, "DEPLOY: HELICOPTER", 2.5); }
      else { const was = p.spawnSel; p.spawnSel = "gunner"; if (gunSeatFor(p)) toast(p, "NO PASSENGERS: GUNNER SEAT", 3); else { p.spawnSel = was; toast(p, "NO PASSENGER SEATS", 3); } }
    }
    else if (w === "gunner" || w === "gun") { const was = p.spawnSel; p.spawnSel = "gunner"; if (gunSeatFor(p)) toast(p, "DEPLOY: GUNNER SEAT", 2.5); else { p.spawnSel = was; toast(p, "NO GUNNER SEAT FREE", 2.5); } }
    else if (f) { p.spawnSel = f.id; toast(p, f.owner === p.team ? "DEPLOY: " + f.id.toUpperCase() + " " + f.name.toUpperCase() : f.id.toUpperCase() + " NOT OURS: BASE", 3); }
    else toast(p, "!spawn A-E, BASE, HELI, GUNNER", 3);
  }
  else if (cmd === "pos") {
    // his own screen (overhaul 1: it was a server-wide chat line); chat only when his HUD is not up
    if (pawn) {
      const o = pawn.GetAbsOrigin(), t = "x " + Math.round(o.x) + " y " + Math.round(o.y) + " z " + Math.round(o.z) + "  grid " + gridRef(o.x, o.y);
      if (hudReady(p) && !p.bot && !CONFIG.CHAT.HELP) toast(p, t, 8);
      else if (TNOW - p.posSaid >= 5) { p.posSaid = TNOW; sayLater("[mv] " + nameOf(s) + " at " + t); }     // (CHAT.HELP: legacy chat; everybody reads it: one line per 5 s and player)
    }
  }
  else if (cmd === "class" || cmd === "classes" || CLASS_WORDS[cmd]) {
    if (!onTeam) return;
    const w = cmd === "class" || cmd === "classes" ? words[1] || "" : cmd;
    const c = CLASS_WORDS[w] || w;
    // overhaul 2: the answers are the class popup (bottom centre), not long toasts that were cut off
    if (!CONFIG.GAME.CLASSES[c]) { classListPopup(p); chatAnswer(p, "you are " + classLabel(p) + ". !class " + CONFIG.GAME.CLASS_ORDER.map((k) => classOf(k).label.toLowerCase()).join(" | ")); return; }
    if (p.role !== "infantry") { toast(p, "ON FOOT ONLY", 3); chatAnswer(p, "leave the gun or the helicopter first, then !class"); return; }
    if (c === "pilot") { requestRole(p, "air"); return; }      // (21 Dec) one rule for every way to the PILOT class: requestRole's pilotGate
    if (lockedAsk(p, c)) return;                       // (a class with an unlock)
    if (p.cls === c && p.clsPick) { classCard(p, c, "ALREADY " + classOf(c).label); chatAnswer(p, "you are " + classOf(c).label + " already"); return; }
    if (!classFree(p, c)) { stats.kitDenied++; classListPopup(p, classOf(c).label + " IS FULL (" + classLimit(p.team, c) + ")"); chatAnswer(p, classOf(c).label + " is full (" + classLimit(p.team, c) + " a side)"); return; }
    changeClass(p, c);       // (overhaul 4, track A: a PILOT aboard keeps the class until his next deploy)
    classCard(p, c, p.deployed ? classOf(c).label + ": NEXT DEPLOY" : "");
    chatAnswer(p, classOf(c).label + (p.deployed ? " from your next life (after a death or a new round)" : ": this is how you deploy"));
  }
  else if (cmd === "crate" || cmd === "ammo") {     // (S3) the SUPPORT's ammo crate, the MEDIC's health box (HOLD E on foot does the same)
    if (onTeam && pawn) crateKey(p, pawn);
  }
  else if (cmd === "looks") shopChat(p);      // (29_shop.js) the server's shop, the only place where a look is chosen
  else if (cmd === "roles") {
    // (overhaul 4: no roles; the guns are walk-up for everyone, PILOT is a class: !class pilot or !air)
    const cnt = (c) => teamCount(p.team, (q) => q.cls === c && !q.afk);
    const tm = onTeam ? p.team : CT;
    info(p, "CLASSES", ["PILOTS " + cnt("pilot") + "/" + classLimit(tm, "pilot") + ": !class pilot OR !air",
      "GUN: E", "HELICOPTER: E", "!spawn a-e | base | heli | gunner"], "");
  }
  // playtest 1: "!help doesn't work". It showed the roles card only, and only on the custom HUD; a player whose HUD was not up saw
  // nothing at all. Now !help / !commands list every command on the HUD card AND in chat (paced, at most once per HELP_GAP s each).
  // overhaul 1: !help is a small HUD popup in pages (!help 2, !help 3); chat only when his HUD is not up (CHAT.HELP: the old chat list)
  else if (cmd === "help" || cmd === "commands" || cmd === "cmds" || cmd === "?") { stats.helps++; helpCard(p, parseInt(words[1], 10) || (TNOW < p.helpUntil && p.helpPage ? p.helpPage + 1 : 1)); }      // (again while the card is up: its next page)
  // batch G: the armory. "!armory" = the card (and the list in chat), "!armory <name>" / "!buy <name>" buys from anywhere:
  // a primary is issued at a rack or the next deploy, as a kit asked for in the field. No armory on this server: one line says so
  else if (cmd === "armory" || cmd === "armoury" || cmd === "buy" || cmd === "req" || cmd === "upgrades") {
    if (!onTeam) { if (armoryOpen()) toast(p, "JOIN A SIDE FIRST", 2); return; }
    if (!armoryOpen()) { if (cmd === "armory" || cmd === "armoury") noArmory(p); return; }      // (without one !buy, !req and !upgrades may be a server plugin's: no answer)
    const w = words[1] || "";
    if (cmd === "req" && !w) { toast(p, p.rq + " POINTS", 3); return; }
    const atRack = !alive || !p.deployed || !!kitStationNear(p, pawn.GetAbsOrigin());
    if (w) { const id = unlockOf(w); if (id) reqBuy(p, id, pawn, atRack, unlockPick(w, id)); else toast(p, "!armory " + CONFIG.UNLOCK_ORDER.filter((x) => costOf(x) !== undefined).join(" | "), 4); return; }
    drawArmory(p, false); armoryChat(p);                  // (the list goes to chat only when his HUD is not up)
  }
  else if (cmd === "controls" || cmd === "keys") controlsCard(p, pawn);
  // fix pass 16 Dec: the script cannot see whether a client's Panorama layout really loaded (a css error drops the whole HUD with no
  // signal to the server). !nohud is the player's way out: his HUD counts as down, so !help, captures and the rest go to chat
  else if (cmd === "nohud" || cmd === "hud") {
    // (fuzz) hudReset both ways: off wipes his screen (it stayed on it, frozen), on starts it again with no timer of an old toast or banner
    // running (they came up empty), and the objective strip is back in the same tick
    const off = cmd === "nohud";
    if (off && !p.hudOff) hudReset(p);
    p.hudOff = off;
    if (!off) { hudReset(p); if (onTeam && points) drawObjective(p); }
    if (TNOW - p.hudSaid >= 20) { p.hudSaid = TNOW; sayLater("[mv] " + nameOf(p.slot) + ": " + (p.hudOff ? "HUD off - help and captures come to chat (!hud turns it back on)" : "HUD back on")); }      // (the switch works every time, the line for all once per 20 s)
  }
  // (23 Dec, skink52: "players will be using other ! commands for server side interaction") any other word is not this script's: no answer, ever
});
// every chat command, in pages of five lines. The popup's lines are about 34 characters of 19 px Stratum2 (docs/FIX_PT1_S.md); chat
// gets the long form (legacy CHAT.HELP)
// (overhaul 4: no roles; everyone fires the guns, PILOT is a class)
const HELP_PAGES = [
  ["!class infantry | medic | ..", "BRIEFING: MOUSE1  CLASS", "BRIEFING: R  DEPLOY POINT", "!spawn a-e | base | heli | gunner", "!controls: KEYS HERE"],
  ["PILOT: CAPTURE A FLAG FIRST", "!rifle !mg !smg !sniper: KIT", "HOLD E: YOUR CLASS'S ABILITY", "GUNNER, RIDER: E  PARACHUTE", "!pos  !nohud"],
  ["INFANTRY: FIRE MISSION (5 KILLS)", "SUPPORT: AMMO   MEDIC: HEALTH", "SNIPER: RECON RUN (3 KILLS)", "", ""],
  ["HOLD 3 FLAGS: THEY BLEED", "FLAG: MORE MEN THAN THE ENEMY", "", "", ""],
];
const HELP_ARMORY = "!armory: UPGRADES";        // in place of page 2's first line, only with an armory
const HELP_SHOP = ["!looks: UNIFORMS", "", "", "", ""];      // the last page, only with a shop
const HELP_CHAT = [
  "!class infantry | sniper | support | medic | pilot  -  your class. HOLD E on foot: fire mission (after 5 kills) | recon run | ammo crate | health box",
  "!rifle  !mg  !smg  !sniper  -  kit     !spawn a-e | base | heli | gunner  -  where you deploy",
  "PILOT  -  capture a flag to earn the seat, then !pilot at your helipad or while dead (it survives one death)",
  "!swap  -  next helicopter seat, or the next kit at an arms rack     E at a gun: aim and fire it",
  "helicopter gunner or passenger, high up: E jumps with a parachute, W A S D steers it",
  "!controls  -  the keys for the seat or gun you are on     !roles  -  pilots and how to man the guns",
  "!pos  -  your position     !nohud  -  no HUD on screen? everything to chat",
];
const HELP_GAP = 20;
function helpCard(p, page) {
  if (p.bot) return;
  const pages = shop.on ? HELP_PAGES.concat([HELP_SHOP]) : HELP_PAGES.slice(); if (armoryOpen()) pages[1] = [HELP_ARMORY, ...pages[1].slice(1)];
  const n = pages.length, k = page > n ? 1 : clampN(page | 0 || 1, 1, n);
  stats.helpPages++;
  uiHelp(p, "COMMANDS " + k + "/" + n, pages[k - 1], "", CONFIG.GAME.HELP_SECS);
  p.helpPage = k;
  if (CONFIG.CHAT.HELP || p.hudOff) {                      // legacy (or !nohud): the whole list in chat, at most every HELP_GAP s
    if (TNOW - (p.helpAt || -99) < HELP_GAP) return;
    p.helpAt = TNOW;
    sayLater("[mv] commands (for " + nameOf(p.slot) + "): " + HELP_CHAT[0]);
    for (let i = 1; i < HELP_CHAT.length; i++) sayLater("[mv] " + HELP_CHAT[i]);
    if (armoryOpen()) sayLater("[mv] !armory  -  upgrades for this round's points: " + priceList() + "  (!ak !m4 !m4s !" + gunLabel(CONFIG.KITS.awp, p.team).toLowerCase().replace(/[^a-z0-9]/g, "") + " once bought);  !req  -  your points");
    if (shop.on) sayLater("[mv] !looks  -  the server's shop: uniforms for your class");
    return;
  }
  // his HUD is not up: one short line, at most every HELP_FALLBACK_GAP s (chat is server-wide)
  if (!hudReady(p) && TNOW - p.helpChatAt >= CONFIG.GAME.HELP_FALLBACK_GAP) {
    p.helpChatAt = TNOW;
    sayLater("[mv] " + nameOf(p.slot) + ": !class  !spawn a-e  !controls  (the card shows once your HUD is up)");
  }
}
// the keys for what the player is doing now (helicopter seat, emplaced gun, battery, on foot)
function controlsCard(p, pawn) {
  const h = p.heli, s = h ? h.seats[p.seat] : null;
  let title = "ON FOOT", lines = [armoryOpen() ? "RACK: E  KIT   HOLD E  ARMORY" : "RACK: E  KIT", "E  HELICOPTER / GUN", "", "", ""];
  // his class's ability (34_ability.js)
  const ab = abilityOf(p); if (ab) lines[2] = ab === "mission" ? (p.msnTok > 0 ? "HOLD E, AIM FAR: FIRE MISSION" : "HOLD E  FIRE MISSION (5 KILLS)") : ab === "recon" && reconStreakCfg() && !(p.reconTok > 0) ? "HOLD E  RECON RUN (" + CONFIG.RECON.STREAK.KILLS + " KILLS)" : (ab === "recon" ? "HOLD E, AIM: " : "HOLD E  ") + abilityName(p);
  if (s) { title = h.M.label + " " + s.kind.toUpperCase(); lines = seatHelp(h, s.kind); }
  else if (p.mount >= 0) { const m = mounts[p.mount]; title = m ? m.K.name : "MACHINE GUN"; lines = ["MOUSE1  FIRE", "R  RELOAD", "E  LEAVE", "", ""]; }
  else if (p.board || p.role === "artillery") { title = "GUN SIGHT"; lines = ["WASD  AIM   R  NEXT MARK", "MOUSE1  FIRE", p.team === T ? "E  LEAVE" : "MOUSE2  HE / SMOKE   E  LEAVE", "", ""]; }
  p.helpPage = 0;
  uiHelp(p, title, lines, "", 12);
}
// a helicopter seat's controls, five card lines (also !controls)
// (overhaul 1: the helicopter track's heliKeyHelp, which knows the sim keys; the old card stays as the fallback)
function seatHelp(h, kind) {
  if (typeof heliKeyHelp === "function") { try { return heliKeyHelp(h, kind); } catch (e) { logErr("heliKeyHelp", e); } }
  const M = h.M, PG = M.PILOT_GUN;
  if (kind === "pilot") return ["SPACE climbs, CTRL descends", "Mouse turns, WASD moves",
    M.ROCKETS ? "MOUSE1: rocket pair (" + M.ROCKETS + ")" : PG && typeof PG === "object" ? "MOUSE1: nose gun" : "No pilot weapon",
    PG === "chin" ? "MOUSE2: chin gun (no gunner)" : "Door gun: the gunner seat", "Land slow and level. E: out"];
  if (kind === "gunner") return ["MOUSE1  FIRE", "R  RELOAD", "!swap  SEAT", "E  OUT", ""];
  return ["E  OUT", "!swap  SEAT", "", "", ""];
}
// the on-foot prompt in a flag's circle: what the bar does, and by how many men more (x2)
function flagPrompt(p) {
  const f = flagById(p.here); if (!f) return "";
  const nm = f.id.toUpperCase(), pc = Math.round(clampN(f.prog, 0, 1) * 100);
  // (overhaul 4, R2: a status line in the prompt slot, at most four words and the numbers; fix pass: the letter only, the strip names the flag)
  if (game.phase !== "battle") return game.over ? "ROUND OVER" : "FLAG LOCKED";
  const more = (f.n[p.team] || 0) - (f.n[otherTeam(p.team)] || 0), x = Math.min(CONFIG.CONQUEST.CAPTURE_MAX, more);
  if (f.owner === p.team) return more < 0 ? "UNDER ATTACK  " + pc + "%" : f.prog > 0 ? "DEFENDING " + nm + "  " + pc + "%" : f.contested ? "DEFENDING " + nm : "HOLDING " + nm;
  if (more < 0 && !f.owner) return "ENEMY CAPTURING";
  if (more <= 0) return "CONTESTED";
  if (f.capTeam === p.team) return "CAPTURING " + pc + "%" + (x > 1 ? "  x" + x : "");
  return f.prog > 0 ? "CLEARING " + pc + "%" + (x > 1 ? "  x" + x : "") : "CAPTURING " + nm;
}
// the script was edited and reloaded in the tools: carry the match over (tickets, clock, flag owners) and start thinking again.
// Seats are not carried: every pawn is put back on its feet (sanitise) and deploys again.
function reloadMemory() {
  return { tickets: { 2: game.tickets[T], 3: game.tickets[CT] }, full: game.full, elapsed: now() - game.start, over: game.over, owners: flags.map((f) => f.owner), reloads: stats.reloads, guns: mapGuns.said,
                     // what each player asked for (role, kit, deploy point) and the running counters (the perf / stats lines keep counting)
                     prefs: [...players.values()].map((p) => ({ slot: p.slot, pref: p.pref, kit: p.kitNext || p.kit, spawnSel: p.spawnSel, merit: p.merit, flown: p.flown,
                                                                 rifleAlt: !!p.rifleAlt, name: p.name, team: p.team, seatLives: p.seatLives, cls: p.cls, clsPick: p.clsPick })),
                     phase: game.phase, ai: game.ai, round: game.round, score: { 2: game.score[T], 3: game.score[CT] }, guest: guest.round === game.round ? [...guest.done] : [], untold: !!srv.heardIn && srv.heardIn !== stats.rounds,
                     // the end phase carries over too (fix pass 16 Dec: a reload on the win screen numbered the next round again and ran a
                     // fresh prep / battle before CS2's pending restart)
                     rounds: game.rounds, overAge: game.over ? now() - game.overAt : -1, winner: game.winner, end: game.end, reason: game.reason, fallback: game.fallback,
                     stats: Object.fromEntries(Object.entries(stats).filter(([, v]) => typeof v === "number")) };
}
// (fuzz) what the old script leaves behind when it is reloaded: a cursor it had granted stayed on for up to HUDRUN.READY s (a dead man kept it), an
// ammo crate it had spawned stood there for good, shells, rockets and markers hung where they were
function reloadTidy() {
  for (const p of players.values()) {
    if (p.capOn) hudCapture(p, false);
    if (p.stowed && aidAlive(pawnOf(p.slot))) for (const c of p.nadesHeld) give(pawnOf(p.slot), c, false);      // (in a seat his grenades are only in this script's memory)
  }
  for (const h of allHelis) heliAudioOff(h);      // (the new script does not know that a loop is on: it would start a second one)
  clearWorld(true);
}
if (typeof Instance.OnScriptReload === "function") {
  Instance.OnScriptReload({
    before: () => { const m = reloadMemory(); try { reloadTidy(); } catch (e) { logErr("reload", e); } return m; },
    after: (m) => {
      TNOW = now(); lastTick = TNOW; entCache.clear(); points = null;
      try {
        if (m && typeof m.guns === "boolean") { mapGuns.said = m.guns; if (!m.guns) ownGunsOff(); }      // (before the kits below: the first word holds for the whole map load)
        loadPoints(); startGame();
        if (m && m.full > 0) game.full = m.full;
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
          if (m.phase === "battle" || game.start <= TNOW) { game.phase = "battle"; game.phaseEnd = 0; game.ai = m.ai !== false; } else game.phaseEnd = game.start;
          (m.owners || []).forEach((o, i) => { const f = flags[i]; if (f && (o === T || o === CT)) { f.owner = o; drawPole(f, true); } });
        }
        const S = /** @type {any} */ (stats);
        const MS = /** @type {any} */ (m && m.stats);
        if (MS) for (const k of Object.keys(MS)) if (typeof S[k] === "number" && Number.isFinite(MS[k]) && k !== "msMax") S[k] += MS[k];
        if (m && Array.isArray(m.guest) && m.guest.length) { guest.round = game.round; guest.done = new Map(m.guest); }      // (37_guest.js)
        if (m && Array.isArray(m.prefs)) for (const o of m.prefs) {
          if (!o || !(o.slot >= 0) || !Instance.GetPlayerController(o.slot)) continue;
          const p = P(o.slot);
          p.pref = o.pref || ""; p.spawnSel = o.spawnSel || "base"; p.merit = o.merit | 0; p.flown = o.flown | 0;
          p.rifleAlt = !!o.rifleAlt; if (o.name && o.seatLives > 0) seatLeft.set(o.name + ":" + o.team, { lives: o.seatLives, slot: o.slot });      // (the points and unlocks come back from the server: s1)
          p.kitNext = CONFIG.KITS[o.kit] && kitOpen(p, o.kit) ? o.kit : "";
          if (CONFIG.GAME.CLASSES[o.cls]) { p.cls = o.cls; p.clsPick = !!o.clsPick; if (p.clsPick && !inClass(p.kitNext || p.kit, p.cls)) p.kitNext = classKit(p, p.cls); }
        }
        if (m && m.untold) srv.heardIn = -1;       // the plugin has not heard of this round yet (it is lost): told when it answers
        stats.reloads = ((m && m.reloads) || 0) + 1;
      } catch (e) { logErr("reload", e); }
      log("script reloaded (" + VERSION + "): match carried over, everyone deploys again");
      Instance.SetThink(think); Instance.SetNextThink(now());
    },
  });
}
