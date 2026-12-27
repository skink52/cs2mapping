// 90_main: think loop, per-player tick, engine events, chat

function keys(pawn) {
  let k = 0;
  for (const b of [CSInputs.FORWARD, CSInputs.BACK, CSInputs.LEFT, CSInputs.RIGHT, CSInputs.WALK, CSInputs.USE, CSInputs.ATTACK, CSInputs.ATTACK2, CSInputs.JUMP, CSInputs.RELOAD]) {
    try { if (pawn.IsInputPressed(b)) k |= b; } catch (e) {}
  }
  return k;
}
// ------------------------------------------------------------------ per tick
let lastTick = 0, tickN = 0;
let errAt = -99;
let perfMs = 0, perfMax = 0, perfTicks = 0, perfAt = -1, gapMax = 0, wallLast = -1;
function logErr(where, e) { stats.errors++; const t = now(); if (t - errAt > 2) { errAt = t; Console.Log("[tw] error in " + where + ": " + e + (e && e.stack ? " " + e.stack : "")); } }
function think() {
  const c0 = clock();
  if (wallLast >= 0 && c0 - wallLast > gapMax) gapMax = c0 - wallLast;   // wall time between thinks: a server hitch shows here (tw35)
  wallLast = c0;
  const t = now(); let dt = t - lastTick; lastTick = t; tickN++;
  if (!(dt > 0) || dt > 0.1) dt = 1 / 64;
  Instance.SetNextThink(t);                 // scheduled first: an exception below can't stop the script for the rest of the round
  try {
    if (!points) loadPoints();
    const heldBefore = roundHold; roundHold = readHold();
    if (heldBefore && !roundHold) for (const p of players.values()) if (!p.deployed) { p.uniformDone = false; p.uniformAt = t + SPAWN_WAIT; }      // CS2's team intro puts its own agent on a man: the uniform again
    if (roundHold && whistleAt) whistleAt = Math.max(whistleAt, t + CONFIG.LOBBY_ROUND);      // it blows as the room empties
    try { tickCvars(t); } catch (e) { logErr("cvars", e); }
    try { srvTick(t); } catch (e) { logErr("server", e); }
    tickShells();
    tickBombs(dt);
    tickTracers(dt);
    tickAmbient();
    tickWhistle(t);
    tickRain(t);
    try { tickFlares(t); } catch (e) { logErr("flares", e); }
    try { tickSpot(t); } catch (e) { logErr("spot", e); }
  try { tickWeather(t); } catch (e) { logErr("weather", e); }
  try { tickGuns(t); } catch (e) { logErr("guns", e); }
  try { tickGas(t); } catch (e) { logErr("gas", e); }        // the set pieces must not stop the director below
    try { tickBarrage(t); } catch (e) { logErr("barrage", e); }
    try { tickMine(t); } catch (e) { logErr("mine", e); }
    tickUnlocks(t);
    tickScore(t);
    aiThink(t, dt);
  } catch (e) { logErr("world", e); }
  for (let s = 0; s < 64; s++) { try { thinkPlayer(s, t, dt); const p = players.get(s); if (p) hudFlush(p); } catch (e) { logErr("player " + s, e); } }
  perfLine(t, clock() - c0);
}
// "[tw] perf:" once a minute: what the script costs a server (the mock's numbers include its own stand-in engine)
function perfLine(t, ms) {
  perfMs += ms; perfTicks++; if (ms > perfMax) perfMax = ms;
  if (perfAt < 0) perfAt = t;
  if (t - perfAt < CONFIG.PERF_EVERY) return;
  let n = 0, humans = 0, flying = 0, aiP = 0, aiC = 0;
  for (const q of players.values()) { n++; if (!q.bot) humans++; if (q.air) flying++; if (q.aiRole === "pilot") aiP++; if (q.aiRole === "crew") aiC++; }
  Console.Log("[tw] perf: " + (perfMs / Math.max(1, perfTicks)).toFixed(3) + " ms/tick avg, " + perfMax.toFixed(2) + " ms max, " + perfTicks + " ticks, " +
              n + " players (" + humans + " human, AI pilots " + aiP + ", AI crews " + aiC + "), " + flying + " flying, " + shells.length + " shells, " + bombs.length +
              " bombs, longest gap between thinks " + gapMax.toFixed(0) + " ms, errors " + stats.errors);
  stats.perfLines++; perfMs = 0; perfMax = 0; perfTicks = 0; perfAt = t; gapMax = 0;
}
// a slot whose player is gone (disconnect, or the controller vanished without the event): seat, aircraft and HUD are freed
function dropPlayer(p) {
  leaveTeam(p, undefined);
  hudReset(p, true);
  players.delete(p.slot);
}
// the record of the player in slot s, whose controller is ctl. A slot can change hands with no disconnect event (CS2 kicks a bot for a
// joining human: docs/reference/cs2-gotchas.md; cs2mapTTT and monsoon compare the controller the same way): the last holder's record
// (script role, crew seat, aircraft, kills, gen for credit, HUD) is dropped and the newcomer starts on a fresh one
function claim(s, ctl) {
  let p = players.get(s);
  if (p && ctl && p.ctl && p.ctl !== ctl) { dropPlayer(p); p = undefined; }
  if (!p) p = P(s);
  if (ctl && !p.ctl) { p.ctl = ctl; try { p.bot = ctl.IsBot(); } catch (e) {} }
  return p;
}
// no live pawn on a side (dead, spectating, unassigned): nothing of the briefing room, the role card or the sight stays up
// (spectating from the briefing room left the orders sheet over the spectator view; a spectator kept his role card)
function hudIdle(p, t) {
  hClass(p, "tw_target", "show", false); hClass(p, "tw_prompt", "show", false); hClass(p, "tw_brief", "show", false);
  if (!p.team) { hClass(p, "tw_status", "show", false); hClass(p, "tw_fly", "show", false); }
  hClass(p, "tw_toast", "show", t < p.toastUntil); hClass(p, "tw_toast", "low", !!p.inSight); hClass(p, "tw_banner", "show", t < p.bannerUntil);
}
// AFK: no key, no turn of the view and no step for CONFIG.AFK seconds. A pilot is brought down to the trench as infantry (his
// aircraft goes home), a mortar crewman gives up his seat. Humans only: script-run bots never idle, and an
// AFK human does not count toward a side's humans for the AI roles (85_ai humansOn).
// p.inputAt: his own keys and view only, not a step (a blast or a teleport moves a sleeper) and not a deployment (35_server srvAwake)
function tickAfk(p, pawn, t, held) {
  if (held) { p.lastActive = p.inputAt = t; return; }
  if (((tickN + p.slot) & 31) !== 0) return;
  let eye, o;
  try { eye = pawn.GetEyeAngles(); o = pawn.GetAbsOrigin(); } catch (e) { return; }
  const le = p.lastEye;
  const turned = !!le && Math.abs(wrap180(eye.yaw - le.yaw)) + Math.abs(eye.pitch - le.pitch) > 0.5;
  const moved = !le || turned || (!p.air && dist3(o, le.o) > 8);
  if (turned) p.inputAt = t;
  p.lastEye = { yaw: eye.yaw, pitch: eye.pitch, o };
  if (moved) { p.lastActive = t; return; }
  const idle = t - (p.lastActive || t);
  if (p.air && idle >= CONFIG.AFK.PILOT) {
    endFlight(p, pawn, false); setRole(p, "infantry", p.team); deploy(p, pawn);
    toast(p, "Inactive: aircraft recalled", 6);
    stats.afk++; p.lastActive = t; p.lastEye = undefined;        // (the deployment turned his view, not he)
  } else if (p.role === "mortar" && p.crew >= 0 && idle >= CONFIG.AFK.CREW) {
    if (p.inSight) leaveSight(p, pawn);
    setRole(p, "infantry", p.team); deploy(p, pawn, true);       // with a rifle and off the tube (he was left there as a rifleman with a pistol)
    toast(p, "Inactive: mortar post lost", 6);
    stats.afk++; p.lastActive = t; p.lastEye = undefined;
  }
}
function thinkPlayer(s, t, dt) {
  {
    const ctl = Instance.GetPlayerController(s);
    if (!isOn(ctl)) { const gone = players.get(s); if (gone) dropPlayer(gone); return; }   // nobody, or a disconnected player's controller
    const pawn = live(ctl.GetPlayerPawn());
    const p = claim(s, ctl);
    try { p.bot = ctl.IsBot(); } catch (e) {}
    // the side, read from the controller as well, so a dead or spectating player who switched also leaves his seat and aircraft
    let side = 0; try { side = ctl.GetTeamNumber(); } catch (e) {}
    if (side !== T && side !== CT && pawn) { try { const pt = pawn.GetTeamNumber(); if (pt === T || pt === CT) side = pt; } catch (e) {} }
    if (p.team && side !== p.team) { leaveTeam(p, pawn); p.team = side === T || side === CT ? side : 0; enterRoom(p, CONFIG.LOBBY_FIRST); shopSide(p); }
    hClass(p, "tw_info", "show", t < (p.infoUntil || 0)); hClass(p, "tw_brief", "aside", t < (p.infoUntil || 0));
    drawScore(p, t, side);
    { let alive = false; try { alive = !!pawn && pawn.IsAlive(); } catch (e) {} hudGuard(p, t, alive); }   // 40_hud failsafe
    if (!pawn || !pawn.IsAlive()) { if (p.air) endFlight(p, pawn, true); if (p.inSight) leaveSight(p, pawn); hudIdle(p, t); return; }
    if (!p.sane) { p.sane = true; if (!p.air && !p.inSight) sanitise(p, pawn); }   // first look at this pawn (map start, script reload)
    const team = pawn.GetTeamNumber();
    if (team !== T && team !== CT) { hudIdle(p, t); return; }
    if (p.team !== team) { leaveTeam(p, pawn); p.team = team; enterRoom(p, CONFIG.LOBBY_FIRST); shopSide(p); }
    if (!p.deployed) roomCheck(p, pawn, team, t);
    uniform(p, pawn, team, t);
    const held = p.bot ? 0 : keys(pawn); const pressed = held & ~p.prevKeys; p.prevKeys = held;
    if (p.deployed && !p.bot) tickAfk(p, pawn, t, held);
    let prompt = "";
    if (!p.deployed) {
      if (!p.role) chooseRole(p, pawn, team);
      if (roundHold) { p.deployAt = Math.max(p.deployAt, t + p.stay); const r = p.hud.get("tw_brief"); if (r) r.since = t; }      // his seconds here start when he can move
      // the sheet only while the countdown runs: not after hudGuard's hard stop, nor while a failed deploy is retried (below)
      hClass(p, "tw_brief", "show", !p.briefKill && !p.deployFails && t < p.deployAt + CONFIG.HUD_FAILSAFE.BRIEF_OVER);
      hudTitle(p, "tw_brief_role", ROLE_NAME[p.role]);
      const lines = p.role === "mortar" ? ["Tube " + (p.crew + 1) + " of " + CONFIG.CREWS, "Two to a tube", "Set target, fetch round, load, fire"]
        : p.role === "air" ? ["Two sorties", "MOUSE Steer   W/S Throttle   A/D Roll", "MOUSE 1 Guns   MOUSE 2 Bomb   E View"]
        : [CONFIG.RIFLE_NAME[team], CONFIG.STREAK_UPGRADE + " kills in one life: " + CONFIG.UPGRADE_NAME[team], BRIEF_TIPS[(p.tipK || 0) % BRIEF_TIPS.length]];
      hText(p, "tw_brief_l1", lines[0]); hText(p, "tw_brief_l2", lines[1]); hText(p, "tw_brief_l3", lines[2]);
      hText(p, "tw_brief_count", roundHold ? "Wait for the round      !infantry   !mortar   !air   !roles" : "Up in " + Math.max(0, p.deployAt - t).toFixed(0) + "s      !infantry   !mortar   !air   !roles");
      hClass(p, "tw_toast", "show", t < p.toastUntil); hClass(p, "tw_toast", "low", !!p.inSight);          // answers to role commands in the briefing room (were never shown)
      hClass(p, "tw_banner", "show", t < p.bannerUntil);        // a front headline reaches the briefing room too
      if (t >= p.deployAt) {
        hClass(p, "tw_brief", "show", false);
        const firstDeploy = p.first; p.first = false; p.tipK = (p.tipK || 0) + 1;
        // a deploy that throws left the player in the briefing room with the sheet redrawn at "0s" every tick: logged, retried each
        // second with the sheet down, and after 3 failures as a rifleman (the trench always has room)
        try { deploy(p, pawn); }
        catch (e) {
          logErr("deploy " + s, e); stats.deployFails++;
          p.deployFails = (p.deployFails || 0) + 1; p.deployAt = t + 1;
          if (p.deployFails >= 3 && p.role !== "infantry") { try { setRole(p, "infantry", team); } catch (e2) {} }
        }
        if (p.deployed) { p.deployFails = 0; p.briefKill = false; if (firstDeploy && !p.bot) p.resyncAt = t + CONFIG.HUD_FAILSAFE.RESYNC; }
      }
      return;
    }
    if (p.air) {
      if (p.bot && p.aiRole !== "pilot") { endFlight(p, pawn, false); return; }        // only a script pilot flies a bot
      const pr = tickAir(p, pawn, dt, pressed, held, p.aiRole === "pilot" ? aiSteer(p, p.air, t) : undefined);
      hText(p, "tw_prompt_text", pr); hClass(p, "tw_prompt", "show", !!pr);
      hClass(p, "tw_toast", "show", t < p.toastUntil); hClass(p, "tw_toast", "low", !!p.inSight); hClass(p, "tw_banner", "show", t < p.bannerUntil);
      return;
    }
    if (p.role === "air") { setRole(p, "infantry", team); deploy(p, pawn); return; }      // his aircraft is gone and he lives (cheats, a lost entity): not left in the air
    if (p.role === "infantry" && p.upgraded && (pressed & CSInputs.USE) && (held & CSInputs.WALK)) swapRifle(p, pawn);
    if (p.gunAt && t >= p.gunAt) gunCheck(p, pawn, team);
    if (p.bot) tickBot(p, pawn, team, dt);
    p.healing = false;
    const hp = points.heal[team] || [];
    const o = pawn.GetAbsOrigin();
    for (const h of hp) {
      if (dist2(o, h) < CONFIG.HEAL_RADIUS && Math.abs(o.z - h.z) < 120) {
        p.healing = true;
        const H = pawn.GetHealth();
        p.hacc = (p.hacc || 0) + CONFIG.HEAL_HP_PER_S * dt;
        if (H < 100 && p.hacc >= 1) { const add = Math.floor(p.hacc); p.hacc -= add; pawn.SetHealth(Math.min(100, H + add)); stats.heals++; }
        const A = pawn.GetArmor();
        p.aacc = (p.aacc || 0) + CONFIG.HEAL_ARMOR_PER_S * dt;
        if (A < 100 && p.aacc >= 1) { const add = Math.floor(p.aacc); p.aacc -= add; pawn.SetArmor(Math.min(100, A + add)); }
        if (!pawn.HasHelmet()) pawn.SetHasHelmet(true);
        prompt = (H < 100 || A < 100) ? "Treating wounds" : "Fit for duty";
        break;
      }
    }
    if (p.role === "infantry" && !p.bot && points) { const sp = tickSpike(p, o, t, dt, held) || minePrompt(p, pawn, o, t, dt, held); if (sp) prompt = sp; }
    if (p.role === "mortar" && p.crew >= 0) {
      const pr = tickMortar(p, pawn, dt, pressed, held);
      if (pr) prompt = pr;
      if (p.inSight) drawSight(p); else hClass(p, "tw_target", "show", false);
    } else {
      if (p.inSight) leaveSight(p, pawn);
      hClass(p, "tw_target", "show", false);
    }
    // HUD: prompt, status, toast, banner
    hText(p, "tw_prompt_text", prompt); hClass(p, "tw_prompt", "show", !!prompt);
    hClass(p, "tw_status", "show", !p.inSight);              // the plotting board carries the crew lines (and covers the card on 4:3)
    hudTitle(p, "tw_st_role", ROLE_NAME[p.role]);
    if (p.role === "infantry") {
      hText(p, "tw_st_l1", (p.upgraded ? CONFIG.UPGRADE_NAME[team] : CONFIG.RIFLE_NAME[team]));
      hText(p, "tw_st_l2", p.upgraded ? "Upgrade issued" : "Streak " + p.streak + " / " + CONFIG.STREAK_UPGRADE);
      hText(p, "tw_st_l3", "Kills " + p.kills);
    } else if (p.role === "mortar") {
      const c = crews[team][p.crew];
      const mate = c ? (p.seat === "a" ? c.b : c.a) : -1;
      const mn = mate >= 0 ? nameOf(mate) : "No crewmate";
      hText(p, "tw_st_l1", "Tube " + (p.crew + 1) + "   " + mn);
      hText(p, "tw_st_l2", tubeNote(c, t) + "   " + (c && c.target ? "Target set" : "No target"));
      hText(p, "tw_st_l3", "Kills " + p.mortarKills + "   " + (p.carrying && p.carrying !== "gas" ? "Carrying round" : gasNote(p, t)));
    } else {
      hText(p, "tw_st_l1", "Sorties left " + p.lives); hText(p, "tw_st_l2", ""); hText(p, "tw_st_l3", "");
    }
    hClass(p, "tw_toast", "show", t < p.toastUntil); hClass(p, "tw_toast", "low", !!p.inSight);
    hClass(p, "tw_banner", "show", t < p.bannerUntil);
  }
}

// ------------------------------------------------------------------ bots: only the server adds them
let botCvars = false;                          // CONFIG.BOTS.CVARS were sent on this map
function botCvarsOnce() {
  if (botCvars) return;
  for (const p of players.values()) if (p.bot) { botCvars = true; for (const c of CONFIG.BOTS.CVARS) Console.ServerCommand(c); return; }
}
// CS2's game modes set a bot number of their own before the script runs (gamemode_casual.cfg: 10, "fill"); the map takes that back. None of them uses
// bot_quota_mode normal, so with it the number is the server's own choice and stays. (10 with normal is what CS2 has when no file sets anything.)
function botsAtStart() {
  if (botRound && now() > 30) return;           // bots in the game long after the map start: a script reload in the tools, not a new map
  let mode = "", n = 0;
  try { mode = String(Console.GetConvarString("bot_quota_mode") || "").trim().toLowerCase(); n = Console.GetConvarNumber("bot_quota") || 0; } catch (e) {}
  if (mode === "normal" && n > 0 && n !== 10) { Console.Log("[tw] bots: the server's bot_quota " + n + " stays"); return; }
  Console.ServerCommand("bot_quota_mode normal"); Console.ServerCommand("bot_quota 0");
}

// ---- the round settings CS2's mode config puts back (CONFIG.ROUNDCFG): read again for a while after the map start and each round start
let cvarAt = 0, cvarUntil = 0, cvarAgain = false;
const cvarBlind = new Set();                   // no number came back: set once a round start, not asked again (each such call prints lines)
function watchCvars(secs) { cvarBlind.clear(); cvarAt = now(); cvarUntil = Math.max(cvarUntil, now() + secs); tickCvars(now()); }
let cvarListAt = Infinity;                   // when the list of CONFIG.CVARS goes out again
function sendCvars() { cvarListAt = Infinity; for (const c of CONFIG.CVARS) if (!CONFIG.ROUNDCFG.KEEP.includes(c.split(" ")[0])) Console.ServerCommand(c); }
function tickCvars(t) {
  const R = CONFIG.ROUNDCFG; if (t >= cvarListAt) sendCvars();
  if (t < cvarAt || t > cvarUntil) return;
  cvarAt = t + R.EVERY;
  for (const k in R.ENFORCE) {
    if (cvarBlind.has(k)) continue;
    let v; try { v = R.BOOL.includes(k) ? Console.GetConvarBoolean(k) : Console.GetConvarNumber(k); if (v !== undefined) v = Number(v); } catch (e) {}      // a yes/no setting read as a number gives nothing and an error line (CS2, 27 Dec 2026)
    if (v === R.ENFORCE[k]) continue;
    if (v === undefined) cvarBlind.add(k);
    Console.ServerCommand(k + " " + R.ENFORCE[k]); stats.cvarFix++;
    if (!cvarAgain && v !== undefined) { cvarAgain = true; for (const c of CONFIG.CVARS) Console.ServerCommand(c); }      // a mode config ran after the script: the whole list again, once a load
    if (stats.cvarFix <= 10) Console.Log("[tw] " + k + " was " + v + ": set to " + R.ENFORCE[k]);
  }
}
let thinking = false;                          // the think outlives a round restart: setting it again only prints a warning (seen in CS2's console, 24 Dec 2026)
function startThink() { if (!thinking) { thinking = true; Instance.SetThink(think); } Instance.SetNextThink(now()); }

// ------------------------------------------------------------------ events
Instance.OnActivate(() => {
  for (const c of CONFIG.CVARS) Console.ServerCommand(c);
  lookForBots(); botsAtStart(); botCvars = false;
  points = null; lastTick = now(); if (!front.limit) scoreReset(now()); flareRigs = null; barrageReset(now()); gasReset(now()); if (!mine.kept) mineReset(now()); weatherReset(now());   // a script reload has already carried the score in
  srvInit("map start");
  cvarListAt = now() + CONFIG.ROUNDCFG.AGAIN; watchCvars(CONFIG.ROUNDCFG.LOAD_FOR);
  startThink();
});
// the old round's entities are still there: the loops this script started end with it (CS2 plays a loop that is not stopped here on into the new round)
Instance.OnBeginRoundRestart(() => {
  for (const p of players.values()) if (p.air) { try { diveStop(p.air); planeSoundStop(p.air); } catch (e) { logErr("engine sound at the round end", e); } }
  if (rainOff && byName("tw_rain")) fire("tw_rain", "FireUser2");
  try { mineHush(); } catch (e) { logErr("fuse at the round end", e); }
});
// A round start, also mp_restartgame: CS2 makes the map's entities new, puts everybody on a side back at his spawn point (OnPlayerReset, before or after
// this) and keeps this script with all it knows. Whoever was doing something is brought out of it here, in both orders
Instance.OnRoundStart(() => {
  sendCvars(); watchCvars(CONFIG.ROUNDCFG.ROUND_FOR);
  lookForBots();
  roundStart = now(); roundKills = 0; unlocked.clear(); scoreReset(roundStart); flareRigs = null; barrageReset(roundStart); gasReset(roundStart); mineReset(roundStart); weatherReset(roundStart);
  points = null; shells.length = 0; bombs.length = 0; tracers.length = 0; diveBusy.length = 0;
  planRain(roundStart);
  whistleAt = now() + CONFIG.LOBBY_ROUND;        // over the top as the briefing room empties (deployAt below)
  let newMatch = false; try { newMatch = GameRules.GetRoundsPlayed() === 0; } catch (e) {}      // mp_restartgame too: CS2's own scoreboard is empty again
  for (const p of players.values()) {
    const pw = pawnOf(p.slot);
    try { if (p.air) endFlight(p, pw, false); } catch (e) { p.air = undefined; logErr("flight at the round start", e); }
    try { if (p.inSight) leaveSight(p, pw); } catch (e) { logErr("sight at the round start", e); }
    if (pw) sanitise(p, pw);
    enterRoom(p, CONFIG.LOBBY_ROUND);
    if (p.role === "air") p.lives = CONFIG.AIR_LIVES;
    // CS2 may have put him back before this, when the last round's aircraft were gone and the new ones not known: his wish counts now (seen in CS2, 25 Dec 2026)
    else if (p.pref === "air" && !p.bot && (p.team === T || p.team === CT) && airFree(p.team, true)) setRole(p, "air", p.team);
    if (newMatch) { p.kills = 0; p.merit = 0; p.flown = 0; }
    if (p.first) p.introDone = false;            // the first card was up or still to come: again in the new round
    p.toastUntil = 0; p.bannerUntil = 0; p.infoUntil = 0; p.resyncAt = 0;
  }
  for (const team of [T, CT]) for (const c of crews[team]) { c.loaded = false; c.loader = -1; c.loaderGen = 0; c.target = null; c.impacts = []; c.cooldown = 0; c.ai = undefined; c.spikedUntil = 0; c.firedAt = -999; }
  directorAt = 0;
  for (const p of players.values()) hudReset(p);   // (a new layout entity has none of the last round's classes; the same one keeps them)
  srvRound();
  startThink();
});
Instance.OnPlayerReset(({ player }) => {
  const pawn = live(player); if (!pawn) return;
  const s = slotOfPawn(pawn); if (s < 0) return;
  const p = claim(s, ctlOfPawn(pawn));         // (a newcomer in a slot that changed hands may spawn before the next think sees him)
  if (p.air) endFlight(p, pawn, false);        // a respawn while the record still flies (round restart, a missed death)
  if (p.inSight) leaveSight(p, pawn);
  sanitise(p, pawn); p.sane = true;
  p.stowNades = undefined;
  enterRoom(p, now() - roundStart < 0.5 ? CONFIG.LOBBY_ROUND : p.first ? CONFIG.LOBBY_FIRST : CONFIG.LOBBY_RESPAWN);
  const team = pawn.GetTeamNumber();
  if (team === T || team === CT) {
    if (p.team !== team) { leaveTeam(p, pawn); p.team = team; shopSide(p); }
    chooseRole(p, pawn, team);
  }
});
// a client that was still loading lost what the HUD sent it, but the cache thinks it drawn (cs2-gotchas): everything again once it is
// in, and after a team change (the HUD is rebuilt for the new side)
Instance.OnPlayerActivate(({ player }) => {
  if (!player) return;                         // CS2 calls the join events of a bot before his controller exists (seen 27 Dec 2026)
  try { const p = players.get(player.GetPlayerSlot()); if (p && !p.bot) hudReset(p); } catch (e) { logErr("activate", e); }
});
Instance.OnPlayerTeamChanged(({ player }) => {
  try { const s = slotOfPawn(player); const p = s >= 0 ? players.get(s) : undefined; if (p && !p.bot) hudReset(p); } catch (e) { logErr("team", e); }
});
Instance.OnPlayerDisconnect(({ playerSlot }) => {
  const p = players.get(playerSlot);
  if (p) dropPlayer(p);                        // frees the crew seat and the aircraft (it was left hanging in the air with its engine on)
});
Instance.OnPlayerKill(({ player, attacker, inflictor, weapon }) => {
  const victim = live(player); if (!victim) return;
  const vs = slotOfPawn(victim); const vp = vs >= 0 ? claim(vs, ctlOfPawn(victim)) : undefined;
  const inRoom = !!vp && !vp.deployed && inBriefing(victim);  // no hit gets there (below); if one ever does, it earns nobody anything
  const downed = !!(vp && vp.role === "air" && vp.sortie);   // read before the sortie is closed below (80_score's aircraft bonus)
  if (vp) {
    if (vp.role === "mortar" && vp.crew >= 0) crewDeathLog(vp, victim, attacker, inflictor, weapon);
    vp.streak = 0; vp.upgraded = false; vp.carrying = false; vp.ammo = {}; vp.mortarKills = 0;
    vp.diedSpot = vp.spot; vp.spot = undefined;                 // 76_spot: a dead man is off the map; spotKill reads diedSpot
    if (vp.inSight) leaveSight(vp, victim);
    // a life is spent only by a death in this life's sortie (dying in the briefing room before take-off cost a life before)
    if (vp.role === "air" && vp.sortie) { vp.sortie = false; if (guestVictim !== victim) vp.lives--; if (vp.lives <= 0) toast(vp, "No sorties left", 4); }
  }
  const ap = toPawn(attacker); if (!ap || ap === victim) return;
  const as = slotOfPawn(ap); if (as < 0) return;
  const a = claim(as, ctlOfPawn(ap));
  if (inRoom || ap.GetTeamNumber() === victim.GetTeamNumber()) return;
  roundKills++;
  scoreKill(a, vp, ap.GetTeamNumber(), downed, weapon, inflictor);
  a.kills++; a.merit++;
  const living = a.deployed && ap.IsAlive() && (hurtLife === undefined || hurtLife === a.deployedAt);      // a shell or cloud of an earlier life earns this one nothing                   // his last shell or grenade may land when he is dead or waits for his next life: no streak from it
  if (living) a.streak++;
  if (a.role === "mortar" && (hurtSrc === "mortar" || hurtSrc === "gas")) { if (living) a.mortarKills++; toast(a, "Direct hit", 2); }
  if (a.role === "infantry" && living && !a.upgraded && a.streak >= CONFIG.STREAK_UPGRADE && ap.IsAlive()) {
    const team = ap.GetTeamNumber();
    const w = CONFIG.UPGRADE[team];
    // his rifle, or whatever he picked up instead of it (the enemy's streak rifle too): the new one needs the place
    const old = ap.FindWeapon(CONFIG.INF_RIFLE[team]) || ap.FindWeaponBySlot(CSGearSlot.RIFLE); if (old) { try { ap.DestroyWeapon(old); } catch (e) {} }
    if (w) giveGun(a, ap, w);
    a.upgraded = true; a.ammo = {}; stats.upgrades++;
    banner(a, "MARKSMAN", CONFIG.UPGRADE_NAME[team] + "   SHIFT+E  Swap", 5);   // the streak reward is a headline
  }
});
// damage guard: nobody is hurt in the briefing room, whatever hits him: it is where he stands that counts, not what he is doing, so a man who has been
// sent out is hurt like everybody else. (An admin's slay, `kill` and a change of side still work: a forced death or 1000 and more, with no enemy behind it.) Pilots in the air only take damage from the enemy (or their own crash), mortar crews in their pit only from enemy players.
// Everything else (props pushing the hidden pilot, falls, world damage at the pit) is dropped and logged to the console.
Instance.OnModifyPlayerDamage((ev) => {
  const v = ev.player;
  if (inBriefing(v) && (!(((ev.damageFlags || 0) & CSDamageFlags.FORCE_DEATH) || ev.damage >= 1000) || (toPawn(ev.attacker) && toPawn(ev.attacker) !== v))) { stats.roomBlocked++; return { abort: true }; }
  const vs = slotOfPawn(v); if (vs < 0) return;
  const p = players.get(vs); if (!p) return;
  const ap = toPawn(ev.attacker);
  let enemy = false; try { enemy = !!(ap && ap !== v && ap.GetTeamNumber() !== v.GetTeamNumber()); } catch (e) {}
  if (enemy) {
    aiCombat(vs); aiCombat(slotOfPawn(ap));
    p.lastFight = now();                                   // a fight blocks the same-life role swap (50_roles swapGround); a mortar
    const aq = players.get(slotOfPawn(ap));                // crew's own shells do not (they would lock the crew in for good)
    if (aq && aq.role !== "mortar") aq.lastFight = now();
  }
  let why = "", d = -1;
  if (p.air && !p.crashing && !enemy) why = "pilot";
  else if (p.role === "mortar" && p.crew >= 0 && !enemy && points) {   // points is null for the first tick of a round (threw here before)
    const pit = pitPos(p.team, p.crew), o = v.GetAbsOrigin();
    if (pit) { d = dist2(o, pit); if (d < 320) why = "mortar pit"; }
  }
  if (why && guestVictim !== v) {
    stats.blocked++;
    // one line per player per 2 s at most: a prop grinding a pilot or crewman hits every tick (64 lines a second each, unthrottled)
    const t = now();
    if (t - p.blockedLogAt >= 2) {
      Console.Log("[tw] blocked " + Math.round(ev.damage) + " damage to " + why + " (slot " + vs + ", types " + ev.damageTypes + ", flags " + ev.damageFlags +
                  ", attacker " + entDesc(ev.attacker) + ", inflictor " + entDesc(ev.inflictor) + (d >= 0 ? ", " + Math.round(d) + " u from the tube" : "") + ")" +
                  (p.blockedQuiet ? "; " + p.blockedQuiet + " more blocked since the last line" : ""));
      crewNote("blocked " + Math.round(ev.damage) + " " + why + ": " + entDesc(ev.attacker) + " / " + entDesc(ev.inflictor) + (d >= 0 ? " " + Math.round(d) + "u" : ""));
      p.blockedLogAt = t; p.blockedQuiet = 0;
    } else p.blockedQuiet++;
    return { abort: true };
  }
});
// "guest_hurt": somebody took a knife to a guest of the map (a prop_dynamic of another script, which sees the hit by itself). He dies for it: at once (after 0.15 s that script does it), forced,
// nobody's kill, also as a pilot or in his mortar pit; no sortie is lost. caller = the guest, whose entity name goes into the line (an input carries no text); no guest in the map = never called
let guestVictim;            // who is dying for it right now: the damage guard above lets it through
Instance.OnScriptInput("guest_hurt", ({ caller, activator }) => {
  try {
    if (!live(caller) || caller.GetClassName() !== "prop_dynamic") return;
    const pawn = toPawn(activator), slot = pawn ? slotOfPawn(pawn) : -1; if (slot < 0 || !pawn.IsAlive()) return;
    const g = String(caller.GetEntityName() || "guest");
    guestVictim = pawn; try { hurt(pawn, { damage: 10000, damageTypes: CSDamageTypes.GENERIC, damageFlags: CSDamageFlags.FORCE_DEATH }, "guest"); } finally { guestVictim = undefined; }
    if (!pawn.IsAlive()) say("[tw] " + nameOf(slot) + " hurt " + g.charAt(0).toUpperCase() + g.slice(1) + ".");
  } catch (e) { logErr("guest_hurt", e); }
});
// the last few crew deaths and blocked hits, short, for !crewlog (skink52 can read the evidence in game without the console)
const crewLog = [];
function crewNote(s) { crewLog.push(Math.round(now() - roundStart) + "s " + s); while (crewLog.length > 5) crewLog.shift(); }
// what killed a mortar crewman (the "crew dies when firing" report): one console line per death with everything the event knows
function crewDeathLog(p, victim, attacker, inflictor, weapon) {
  stats.crewDeaths++;
  let d = -1, station = "?";
  try {
    const o = victim.GetAbsOrigin(), pit = points ? pitPos(p.team, p.crew) : undefined;
    if (pit) d = Math.round(dist2(o, pit));
    station = p.inSight ? "sight" : p.carrying ? "carrying" : "seat " + p.seat;
  } catch (e) {}
  Console.Log("[tw] crew death: slot " + p.slot + " crew " + tagOf(p.team) + "_" + (p.crew + 1) + " (" + station + ", " + d + " u from the tube), attacker " + entDesc(attacker) +
              ", inflictor " + entDesc(inflictor) + ", weapon " + entDesc(weapon) + ", own tube fired " + (now() - (p.firedAt || -99)).toFixed(1) + " s ago");
  crewNote("died " + tagOf(p.team) + "_" + (p.crew + 1) + " " + station + " " + d + "u: " + entDesc(attacker) + " / " + entDesc(inflictor) +
           " / fired " + (now() - (p.firedAt || -99)).toFixed(1) + "s ago");
}
function entDesc(e) {
  if (!e) return "none";
  try { let t = ""; try { t = " team " + e.GetTeamNumber(); } catch (x) {} return e.GetClassName() + ":" + (e.GetEntityName() || "-") + t; } catch (x) { return "?"; }
}
Instance.OnBulletImpact(({ weapon, hitEntity }) => {
  const ac = planeOfEntity(hitEntity); if (!ac) return;
  let owner; try { owner = toPawn(weapon.GetOwner()); } catch (e) {}
  let dmg = 30; try { const d = weapon.GetData(); if (d) dmg = d.GetDamage() || 30; } catch (e) {}
  hitPilot(ac, Math.max(CONFIG.AIR.HIT_MIN, dmg * CONFIG.AIR.HIT_SCALE), owner);
});
Instance.OnPlayerChat(({ player, text }) => {
  if (!player) return;
  const s = player.GetPlayerSlot(); const p = claim(s, player);
  const t = String(text || "").trim().toLowerCase();     // ! commands only: CounterStrikeSharp servers hide / lines from the map (skink52, 14 Dec 2026)
  const role = t === "!mortar" || t === "!artillery" ? "mortar" : t === "!infantry" || t === "!rifle" ? "infantry" : t === "!air" || t === "!pilot" ? "air" : "";
  if (role) {
    p.pref = role; roleCard(p, role);
    const pw = toPawn(player);
    if (p.team === T || p.team === CT) requestRole(p, role, pw && pw.IsAlive() ? pw : undefined);
  }
  else if (t === "!swap") { const pw = toPawn(player); if (pw && pw.IsAlive()) swapRifle(p, pw); }
  else if (t === "!pos") {
    const pw = toPawn(player); if (pw) {
      const o = pw.GetAbsOrigin();
      say("[tw] " + nameOf(s) + " at x " + Math.round(o.x) + " y " + Math.round(o.y) + " z " + Math.round(o.z) + "  radar square " + radarSquare(o.x, o.y));
    }
  }
  else if (t === "!crewlog") info(p, "MORTAR CREW LOG", crewLog.length ? [...crewLog].reverse() : ["None yet"],
                                  "Newest first", 15);
  else if (t === "!random") { p.pref = ""; toast(p, "Role: automatic", 3); }
  else if (t === "!roles") {
    const cnt = (team, r) => { let n = 0; for (const q of players.values()) if (q.team === team && q.role === r) n++; return n; };
    info(p, "COMBAT ROLES", ["!infantry".padEnd(12) + "Riflemen".padEnd(14) + cnt(p.team, "infantry"), "!mortar".padEnd(12) + "Mortar crews".padEnd(14) + cnt(p.team, "mortar") + " / " + (CONFIG.CREWS * 2),
      CONFIG.AIR_ENABLED ? "!air".padEnd(12) + "Pilots".padEnd(14) + cnt(p.team, "air") + " / " + CONFIG.AIR_SLOTS : "", "!swap".padEnd(12) + "Swap weapon"],
      "Pilots: after next death");
  }
});
// radar square of a point on the overview (resource/overviews: pos_x/pos_y = CONFIG.RADAR x0/y0, 1024 px x scale = span), lettered A-P
// across and 1-16 down like tools/make_radar.py's grid
function radarSquare(x, y) {
  const R = CONFIG.RADAR;
  const c = Math.floor((x - R.x0) / R.span * 16), r = Math.floor((R.y0 - y) / R.span * 16);
  return c >= 0 && c < 16 && r >= 0 && r < 16 ? String.fromCharCode(65 + c) + (r + 1) : "off the map";
}
// script reload in the tools (Hammer / -tools): the new script carries the round clock, unlocks, kill count, where each aircraft parks
// and what each player asked for; every pawn is put back on its feet (sanitise) and deploys again (seats and flights are not carried)
if (typeof Instance.OnScriptReload === "function") {
  Instance.OnScriptReload({
    before: () => ({ since: now() - roundStart, roundKills, weather: { kind: weather.kind, a: weather.a - now(), b: weather.b - now() }, unlocked: [...unlocked], mine: mineMemo(), parks: parkMemo(), reloads: stats.reloads,
                     front: { t: front.score[T], ct: front.score[CT], limit: front.limit, over: front.over },
                     prefs: [...players.values()].map((p) => ({ slot: p.slot, pref: p.pref, merit: p.merit, flown: p.flown, bot: p.bot, dressed: p.uniformDone || p.lookKeep || p.deployed,
                                                              kills: p.kills, mortarKills: p.mortarKills, team: p.team, rs: p.rs, rk: p.rk,
                                                              rraid: p.rraid, rmortar: p.rmortar, rair: p.rair,
                                                              raidN: p.raidN, fought: p.fought, foughtFor: now() - p.foughtAt, idle: now() - p.inputAt })),
                     round: srv.round, bots: botRound }),
    after: (m) => {
      if (m && typeof m === "object") {
        roundStart = now() - (m.since || 0); roundKills = m.roundKills || 0;
        for (const n of m.unlocked || []) unlocked.add(n);
        parkCarry = m.parks || null; stats.reloads = (m.reloads || 0) + 1;
        if (m.mine) mineRestore(m.mine);
        if (m.weather && m.weather.kind) weatherReset(now(), m.weather.kind, now() + (m.weather.a || 0), now() + (m.weather.b || 0));
        if (m.front) { front.score[T] = m.front.t || 0; front.score[CT] = m.front.ct || 0; front.limit = Math.max(front.limit, m.front.limit || 0); front.over = !!m.front.over; front.overAt = now(); }
        for (const q of m.prefs || []) {
          const p = P(q.slot);
          p.pref = q.pref || ""; p.merit = q.merit || 0; p.flown = q.flown || 0; p.bot = !!q.bot; p.kills = q.kills || 0;
          p.mortarKills = q.mortarKills || 0; p.first = false; p.team = q.team || 0;
          p.rs = q.rs || 0; p.rk = q.rk || 0; p.rraid = q.rraid || 0; p.rmortar = q.rmortar || 0; p.rair = q.rair || 0;
          p.raidN = q.raidN || 0; p.fought = q.fought || 0; p.foughtAt = now() - (q.foughtFor || 0); p.inputAt = now() - (q.idle || 0);
          // he may hold his weapons, and what he wears from the shop is not known again yet: he keeps the uniform he has for this life
          if (q.dressed) { p.lookKeep = true; p.lookTeam = p.team; } else p.deployAt = now() + CONFIG.LOBBY_RESPAWN;
        }
        srv.round = m.round || 0; botRound = !!m.bots;      // (what the last look at a round start found)
      } else stats.reloads++;
      points = null; lastTick = now();
      srvInit("script reload");
      startThink();
    },
  });
}
// test seam (test/mock.mjs set pieces; harmless in game): a few internals and the current points
try {
  Object.assign(globalThis.__twDebug, { fireMortar, impact, radarSquare, worldToSight, sightToWorld, pitPos, pickTrench, humansOn, aiWanted });
  Object.defineProperty(globalThis.__twDebug, "points", { get: () => points, configurable: true });
  Object.defineProperty(globalThis.__twDebug, "unlocked", { get: () => unlocked, configurable: true });
  Object.defineProperty(globalThis.__twDebug, "roundKills", { get: () => roundKills, configurable: true });
} catch (e) {}
