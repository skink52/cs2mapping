// ------------------------------------------------------------------ 90_main: the frame, joins and leaves, damage and kills, chat, perf line, script reload (plan section 4)
let SHED = 0;                                    // 0-5: how much work is given up because ticks are long
let lastTick = 0;
/** @type {any} */
const perf = { at: 0, n: 0, sum: 0, max: 0, hist: new Array(241).fill(0), win: [], winSum: 0, shedAt: 0, hud0: 0, tr0: 0, hand: 0, handMax: 0 };      // hist: ticks by quarter milliseconds; hand: ms in event handlers since the last tick
/** @type {{ slot: number, fn: () => void, tick: number }[]} */
const bursts = [];
// work for one man, spread by slot over 16 ticks
function burst(slot, fn) { bursts.push({ slot, fn, tick: TICK + 1 + (slot & 15) }); }

// ------------------------------------------------------------------ joins, sides, leaving
// everything a module gave him goes back. why: death | team | disconnect | deploy | round
function dropAll(p, pawn, why) { holdStop(p); runLeave(p, pawn, why); p.pt = null; p.ptText = ""; p.bipod = false; p.bipodSince = 0; }
function runLeave(p, pawn, why) { for (const m of hooksOf("leave")) { try { m.leave(p, pawn, why); } catch (e) { logErr(m.name + ".leave", e); } } if (p.seat) { p.seat = null; camStop(p, pawn); setHidden(p, pawn, false); } }
function teamChange(p, pawn, team) {
  const was = p.team; if (was) { dropAll(p, pawn, "team"); bump("teamSwitches"); wearClear(p); }
  p.team = team; p.teamAt = TNOW; p.deployed = false; p.cls = "rifleman"; p.clsNext = ""; p.spawnSel = "base"; p.here = ""; p.skinDone = false; p.skinModel = ""; p.skinPend = ""; p.goal = "";
  p.kit = classKit(p); if (p.bot && onSide(p)) botClass(p);
  if (!onSide(p)) return;
  lobbyIn(p, false); srvJoin(p);
}
// into the briefing room: first = no wave to wait for
function lobbyIn(p, dead) {
  classDue(p); p.deployed = false; p.lobbyAt = TNOW; p.readyAt = TNOW + (dead ? CONFIG.WAVE.RESPAWN : !p.bot && p.deployedAt < 0 && game.phase === "battle" ? CONFIG.WAVE.NEW : CONFIG.WAVE.FIRST);
  p.deployAt = dead ? waveDeploy(p.team, p.readyAt) : game.phase === "prep" ? Math.max(p.readyAt, game.phaseEnd) : p.readyAt;
  burst(p.slot, () => { if (p.deployed || players.get(p.slot) !== p) return; const w = pawnOf(p.slot); if (!w || !isAlive(w) || !points) return; toLobby(p, w); try { w.DestroyWeapons(); } catch (e) {} });
}
function forget(slot, taken) {
  const p = players.get(slot); endBotControl(slot); const hs = botTaken.get(slot); if (hs !== undefined) endBotControl(hs);
  if (p) { dropAll(p, undefined, "disconnect"); hqForget(p, taken); players.delete(slot); bump("leaves"); }
  rosterDrop(slot);
}
function endBotControl(hs) {
  const e = botCtl.get(hs); if (!e) return;
  botCtl.delete(hs); if (botTaken.get(e.bot) === hs) botTaken.delete(e.bot);
  const p = players.get(hs), r = rosterAt[hs]; if (p) dropAll(p, undefined, "death"); if (r) { r.pawn = undefined; r.alive = false; }
}

// ------------------------------------------------------------------ rounds. hard = CS2 re-created the map entities; soft = the script restarts alone
function resetRound(soft) {
  TNOW = now(); stats.rounds++;
  botCtl.clear(); botTaken.clear(); bursts.length = 0;
  for (const p of players.values()) {
    const at = rosterAt[p.slot], w = at ? live(at.pawn) : undefined; dropAll(p, w, "round");      // the body he had: no 64 look-ups in the busiest tick
    Object.assign(p, { deployed: false, rk: 0, caps: 0, defs: 0, rdeaths: 0, here: "", goal: "", afk: false, afkAt: TNOW, aidAt: -99, diedAt: 0, deployDue: false, hereT: 0, tkBar: 0, tkLost: 0 }); p.safe.until = -1; p.safe.enemyT = 0; p.safe.said = 0;
    p.dmgBy.clear(); p.rsPaid = 0; p.rsSeen.clear(); p.crateNext = -99; p.kit = classKit(p);
  }
  runHook("reset", soft);
  for (const r of tracers) if (soft) parkEnt(r.ent, r.i);
  tracers.length = tracerSize.length = 0;
  if (!soft) { entCache.clear(); missing.clear(); }
  loadWorld(); startGame(); srvRound();
  for (const p of players.values()) { if (!p.bot) { hClass(p, "cf_end", "show", false); hqReset(p); } if (onSide(p)) lobbyIn(p, false); }
}
// A start is spread over ticks: the flags and the deploy points at once, because the phases need them, then one part of the map a tick. Until the last one is in,
// a tick is the roster, the briefing room and the HUD and nothing else (think); everybody is in the briefing room then
/** @type {(() => void)[]} */ const bootQ = [];
function loadWorld() {
  prReset(); hitIgnore = []; bootQ.length = 0; loadPoints(); bootQ.push(hqCount, loadModels);
  for (const m of hooksOf("load")) if (m.name === "conquest") m.load(); else bootQ.push(() => { try { m.load(); } catch (e) { logErr(m.name + ".load", e); } });
}

// ------------------------------------------------------------------ a man on foot, a man in the briefing room
function afkLook(p, eye) { if (Math.abs(eye.yaw - p.afkYaw) > 0.5) { p.afkYaw = eye.yaw; p.afkAt = TNOW; } }
function tickAfk(p, pawn, r) {
  const A = CONFIG.AFK;
  if (!p.afkPos || dist2(r.pos, p.afkPos) > A.MOVE) { p.afkPos = r.pos; if (!p.seat) p.afkAt = TNOW; }
  const idle = TNOW - p.afkAt; if (idle < 2) { p.afk = false; return; }
  if (idle > A.TIME * 0.5) afkLook(p, eyeOf(pawn));
  if (p.afk && p.seat && TNOW >= p.afkTry) {     // no room beside the hull the last time: again, and at last straight to the briefing room
    p.afkTry = TNOW + A.AGAIN; if (++p.afkN <= A.TRIES) afkOut(p, pawn); else { vehLeave(p, pawn, "deploy"); toLobby(p, pawn); lobbyIn(p, false); bump("afkHome"); }
  }
  if (p.afk || TNOW - p.afkAt < A.TIME) return;
  p.afk = true; p.afkTry = TNOW + A.AGAIN; p.afkN = 0; bump("afk"); if (p.seat) afkOut(p, pawn); toast(p, "AFK", 4);
}
function afkOut(p, pawn) { if (p.seat.v) vehLeave(p, pawn, "yield"); else mountLeave(p, pawn, "key"); }
function tickBipod(p, pawn, r) {
  const B = CONFIG.BIPOD; if (!B.ON || p.kit !== "mg") return;
  let ok = false; if (Math.hypot(r.vel.x, r.vel.y) < B.SPEED) { try { const w = pawn.GetActiveWeapon(); ok = (pawn.IsDucked() || pawn.IsCrouched()) && !!w && classNameOf(w) === gunsOf(p, p.team)[0]; } catch (e) {} }
  if (!ok) { p.bipodSince = 0; p.bipod = false; return; }
  if (!p.bipodSince) p.bipodSince = TNOW;
  if (!p.bipod && TNOW - p.bipodSince >= B.HOLD) { p.bipod = true; bump("bipods"); toast(p, "BIPOD", 1.5); }
}
function onFoot(r, dt) {
  const p = r.p, pawn = r.pawn;
  if (!p.bot) {
    prFoot(p, pawn, r, dt);
    if (((TICK + p.slot) % CONFIG.BIPOD.EVERY) === 0 && !p.seat) tickBipod(p, pawn, r);
  }
  const H = hooksOf("foot"); for (let i = 0; i < H.length; i++) { if (p.seat) break; try { H[i].foot(p, pawn, dt); } catch (e) { logErr(H[i].name + ".foot", e); } }
}
// MOUSE1 / MOUSE2 class, R deploy place
function inLobby(r) {
  const p = r.p;
  if (game.over) return;
  if (game.phase === "prep" && p.deployAt < game.phaseEnd) p.deployAt = game.phaseEnd;
  if (!p.bot && TNOW - p.lobbyAt > 0.5) {
    if (inPressed(p, IN.ATTACK)) stepClass(p, 1); else if (inPressed(p, IN.ATTACK2)) stepClass(p, -1);
    if (inPressed(p, IN.RELOAD)) { const c = spawnChoices(p); p.spawnSel = c[(Math.max(0, c.indexOf(p.spawnSel)) + 1) % c.length]; }
  }
  if (TNOW >= p.deployAt && !p.deployDue) { p.deployDue = true; burst(p.slot, () => { p.deployDue = false; if (players.get(p.slot) !== p) return; const w = pawnOf(p.slot); if (!p.deployed && onSide(p) && isAlive(w) && !game.over && game.phase === "battle" && !deploy(p, w)) p.deployAt = TNOW + 0.1; }); }
}

// ------------------------------------------------------------------ the frame (plan section 4). Every step on its own: one that throws never starves the next
function step(name, fn) { try { fn(); } catch (e) { logErr(name, e); } lap(name); }
function stepBursts() { if (bursts.length) step("bursts", () => { for (let i = bursts.length - 1; i >= 0; i--) if (TICK >= bursts[i].tick) { const b = bursts.splice(i, 1)[0]; try { b.fn(); } catch (e) { logErr("burst", e); } } }); }
function think() {
  const t0 = clock(); TNOW = now(); Instance.SetNextThink(TNOW);
  let dt = TNOW - lastTick; lastTick = TNOW; dt = clampN(dt, 1 / 128, 0.05);
  inThink = true; TICK++; traceTick = 0; hqStat.tick = 0; modT = t0;
  if (!points) { try { loadWorld(); if (game.phase === "none" || game.over) startGame(); } catch (e) { logErr("load", e); points = null; inThink = false; return; } }
  step("roster", tickRoster);
  if (bootQ.length) { step("boot", /** @type {() => void} */ (bootQ.shift())); stepBursts(); step("hud", () => { tickHud(); hqFlush(); }); inThink = false; perfTick(clock() - t0); return; }
  tickRoundCfg();
  step("server", srvTick);
  step("input", () => { for (let i = 0; i < roster.length; i++) { const r = roster[i]; if (r.alive && !r.p.bot && r.pawn && r.team >= T) inSample(r); } });
  runHook("drive", dt); runHook("apply", dt); runHook("shoot", dt);
  step("proj", () => pjTick(dt));
  if ((TICK % CONFIG.FLAGS.EVERY) === 0) step("flags", () => { const d = game.flagAt ? Math.min(0.5, TNOW - game.flagAt) : 0; game.flagAt = TNOW; tickFlags(d); });
  if ((TICK & 15) === 5) step("tickets", () => { const d = game.tickAt ? Math.min(1, TNOW - game.tickAt) : 0; game.tickAt = TNOW; tickTickets(d); });
  step("foot", () => {
    for (let i = 0; i < roster.length; i++) {
      const r = roster[i], p = r.p; if (!r.alive || !r.pawn || r.team < T) continue;
      try {
        if (!p.deployed) { if (!p.bot || ((TICK + r.slot) & 1) === 0) inLobby(r); continue; }
        if (!p.seat) onFoot(r, dt);
        if (((TICK + r.slot) & 7) === 0) { tickSkin(p, r.pawn); if (!p.bot) tickAfk(p, r.pawn, r); }
      } catch (e) { logErr("player", e); }
    }
  });
  stepBursts();
  runHook("tick", dt);
  step("effects", () => { tickTracers(dt); tickSay(); });
  step("hud", () => { tickHud(); hqFlush(); });
  inThink = false; perfTick(clock() - t0);
}

// ------------------------------------------------------------------ measuring. The in-game clock may step in whole ms, so only means are used
function perfTick(ms) {
  const K = CONFIG.PERF, w = perf.win; stats.ticks++; ms += perf.hand; perf.hand = 0;      // events between two ticks are paid by the next one
  perf.n++; perf.sum += ms; if (ms > perf.max) perf.max = ms; perf.hist[ms >= 60 ? 240 : (ms * 4) | 0]++;
  w.push(ms); perf.winSum += ms; if (w.length > K.WINDOW) perf.winSum -= w.shift();
  if (w.length === K.WINDOW && TNOW - perf.shedAt >= 1) { const m = perf.winSum / w.length; if (m > K.SHED_UP && SHED < 5) { SHED++; perf.shedAt = TNOW; } else if (m < K.SHED_DOWN && SHED > 0) { SHED--; perf.shedAt = TNOW; } }
  if (!perf.at) perf.at = TNOW; else if (TNOW - perf.at >= K.LINE) { perfLine(); perfZero(); }
}
function perfZero() { Object.assign(perf, { at: TNOW, n: 0, sum: 0, max: 0, handMax: 0, hud0: hqStat.calls, tr0: Object.values(traceBy).reduce((a, b) => a + b, 0) }); perf.hist.fill(0); for (const k of Object.keys(modMs)) modMs[k] = 0; }
const perfPct = (q) => { let k = Math.floor(perf.n * q); for (let i = 0; i < 241; i++) if ((k -= perf.hist[i]) < 0) return (i + 1) / 4; return 0; };
function perfLine() {
  const n = Math.max(1, perf.n), h = [0, 0, 0, 0, 0]; for (let i = 0; i < 241; i++) h[i < 8 ? 0 : i < 16 ? 1 : i < 32 ? 2 : i < 48 ? 3 : 4] += perf.hist[i];
  let foot = 0, seat = 0, dead = 0; for (const r of roster) { if (!r.alive || !r.p.deployed) dead++; else if (r.p.seat) seat++; else foot++; }
  /** @type {any} */ const c = {}; for (const m of hooksOf("counts")) { try { Object.assign(c, m.counts()); } catch (e) { logErr(m.name + ".counts", e); } }
  const tr = Object.values(traceBy).reduce((a, b) => a + b, 0) - perf.tr0;
  stats.perfLines++;
  log("perf: avg " + (perf.sum / n).toFixed(2) + " p99 " + perfPct(0.99).toFixed(1) + " max " + perf.max.toFixed(1) + " event " + perf.handMax.toFixed(1) + " | <2 <4 <8 <12 more: " + h.join(" ") + " | trace " + (tr / n).toFixed(1) + " hud " + ((hqStat.calls - perf.hud0) / n).toFixed(1) +
    " (max " + hqStat.max + ") | men " + foot + "/" + seat + "/" + dead + " | " + Object.entries(modMs).sort((a, b) => b[1] - a[1]).slice(0, 5).map(([k, v]) => k + " " + (v / n).toFixed(3)).join(" ") + " | shed " + SHED +
    " | " + Object.entries(c).map(([k, v]) => k + " " + v).join(" ") + " | tickets " + game.tickets[T] + "/" + game.tickets[CT] + " errors " + stats.errors);
}

// ------------------------------------------------------------------ engine events
const on = (name, fn) => { const reg = Instance[name]; if (typeof reg === "function") reg.call(Instance, (ev) => {
  const own = !inThink, t0 = own ? clock() : 0; TNOW = now();
  try { return fn(ev); } catch (e) { logErr(name, e); return undefined; } finally { if (own) { const ms = clock() - t0; perf.hand += ms; if (ms > perf.handMax) perf.handMax = ms; } }
}); };
// The mode's own config (gamemode_custom, a Workshop command list, a server's file) is executed after this script and may bring freeze time, intro and warmup
// back; a warmup that hangs keeps every round from starting. So: read them back for a while and set what is different. From monsoon (working copy over b977ea2a)
let cvarAt = 0, cvarUntil = 0, warmupAt = 0; const cvarSaid = new Set();
function enforceCvars() {
  const E = CONFIG.ROUNDCFG.ENFORCE;
  for (const k of Object.keys(E)) {
    if (k === "mp_ignore_round_win_conditions" && game.over) continue;      // endGame takes this one off so that the round can end
    const b = CONFIG.ROUNDCFG.BOOL.includes(k) ? Console.GetConvarBoolean(k) : undefined, v = b === undefined ? Console.GetConvarNumber(k) : +b; if (v === E[k]) continue;      // the wrong one of the two logs an error and gives undefined (CS2, 23 Dec)
    Console.ServerCommand(k + " " + E[k]); bump("cvarsSet");
    if (!cvarSaid.has(k + v)) { cvarSaid.add(k + v); log("server had " + k + " " + v + ", set to " + E[k]); }
  }
}
let warmupTries = 0;
function cvarWatch(secs, first) { cvarUntil = Math.max(cvarUntil, TNOW + secs); cvarAt = TNOW + (first || CONFIG.ROUNDCFG.CHECK_EVERY); warmupAt = TNOW + CONFIG.ROUNDCFG.END_WARMUP; }
// CS2's own mode files bring ten bots nobody asked for: taken back once, in the first seconds of the map (they may come after this script). A number with
// `bot_quota_mode normal` is the server's own choice and stays, but 10 (CS2's value when no file sets one). The same rule on Monsoon and Trench Warfare
let botsAt = 0, botsTill = 0;
function dropModeBots() {
  if (!botsAt || TNOW < botsAt) return; botsAt = TNOW < botsTill ? TNOW + 1 : 0;
  const n = Console.GetConvarNumber("bot_quota") || 0, m = String(Console.GetConvarString("bot_quota_mode") || "").trim().toLowerCase();
  if (!m || !(n > 0) || (m === "normal" && n !== 10)) return;
  botsAt = 0; Console.ServerCommand("bot_quota 0"); log("bot_quota was " + n + " (" + m + "), set to 0. For bots: bot_quota_mode normal, then bot_quota <number, not 10>");
}
function tickRoundCfg() {
  step("bots", dropModeBots);
  if (cvarUntil && TNOW >= cvarAt) { cvarAt = TNOW + CONFIG.ROUNDCFG.CHECK_EVERY; if (TNOW > cvarUntil) cvarUntil = 0; step("cvars", enforceCvars); }
  // a dedicated server with bots only stayed in its warm-up after one EndWarmup (first server test, 23 Dec): asked again until it is over
  if (warmupAt && TNOW >= warmupAt) {
    warmupAt = 0;
    try { if (GameRules.IsWarmupPeriod()) { if (warmupTries++ < CONFIG.ROUNDCFG.WARMUP_TRIES) { if (warmupTries < 3) log("warmup ended, try " + warmupTries); GameRules.EndWarmup(); warmupAt = TNOW + CONFIG.ROUNDCFG.WARMUP_AGAIN; } } else warmupTries = 0; } catch (e) { logErr("warmup", e); }
  }
}
let thinkSet = false;      // CS2 answers a second SetThink with 'Callback "Think" already registered' and a stack trace each round (v12 look, 24 Dec): set once
function wake() { if (!thinkSet) { thinkSet = true; Instance.SetThink(think); } Instance.SetNextThink(now()); }
on("OnActivate", () => {
  for (const c of CONFIG.CVARS) Console.ServerCommand(c);
  log(CONFIG.NAME + " script " + VERSION + ", " + LAYOUT.flags.length + " flags, parts: " + mods.map((m) => m.name).join(" "));
  entCache.clear(); points = null; lastTick = now(); game.phase = "none"; srvInit(); cvarWatch(CONFIG.ROUNDCFG.CHECK_FOR, 1); botsAt = TNOW + 1; botsTill = TNOW + 6; wake();
});
on("OnRoundStart", () => { resetRound(false); cvarWatch(CONFIG.ROUNDCFG.ROUND_FOR, 0.05); log("round " + stats.rounds + " start"); wake(); });
on("OnPlayerConnect", ({ player }) => { const s = player ? player.GetPlayerSlot() : -1; if (s >= 0) rosterRead(s); });
on("OnPlayerActivate", ({ player }) => {
  const s = player ? player.GetPlayerSlot() : -1; if (s < 0) return;
  rosterRead(s); const p = P(s); if (p.bot) return; cvarWatch(CONFIG.ROUNDCFG.ROUND_FOR);
  p.hudp.ready = true; p.hudp.seenAt = TNOW; hqReset(p);      // anything sent before his client was there is lost
  if (game.phase === "prep") announce(p, "ROUND " + game.round, scoreLine(), "round", CONFIG.PHASE.ANNOUNCE);
});
on("OnPlayerDisconnect", ({ playerSlot }) => forget(playerSlot));
on("OnPlayerTeamChanged", ({ player }) => { const s = player ? slotOfPawn(player) : -1, r = s >= 0 ? rosterAt[s] : null; if (r) { r.pawn = pawnOf(s); rosterState(r); } });
on("OnPlayerReset", ({ player }) => {
  const pawn = live(player), s = pawn ? slotOfPawn(pawn) : -1; if (s < 0) return;
  if (botTaken.has(s)) return;
  const r = rosterRow(s), p = P(s); if (!p.name) rosterRead(s);
  dropAll(p, pawn, "deploy"); r.pawn = pawn; p.spawnAt = TNOW; p.skinAt = TNOW + CONFIG.SKINS.DELAY; p.skinDone = false; p.skinBase = ""; p.skinPend = ""; p.skinAsk = ""; p.deployDue = false; p.stowed = null;
  if (p.hidden) setHidden(p, pawn, false);
  const was = p.deployed; p.deployed = false; rosterState(r); if (r.alive && r.posAt < 0) rosterPos(r);      // else his place is read within two ticks, as always
  if (onSide(p) && (p.team === r.team)) lobbyIn(p, was || p.diedAt > 0); p.diedAt = 0;
});
on("OnBotControl", ({ controller }) => {
  const hs = controller.GetPlayerSlot(), pawn = controller.IsControllingBot() ? live(controller.GetControlledBotPawn()) : undefined; if (hs < 0) return;
  endBotControl(hs); if (!pawn) return;
  const oc = pawn.GetOriginalPlayerController(), bs = oc ? oc.GetPlayerSlot() : -1; if (bs < 0 || bs === hs) return;
  const b = players.get(bs), was = !!b && b.deployed; if (b) { dropAll(b, pawn, "key"); if (b.hidden) setHidden(b, pawn, false); b.deployed = false; }
  rosterDrop(bs); botTaken.set(bs, hs); botCtl.set(hs, { bot: bs, pawn });
  const r = rosterRow(hs), p = P(hs); r.pawn = pawn; r.alive = true; r.posAt = -1; r.team = pawn.GetTeamNumber(); if (p.team !== r.team) { p.team = r.team; p.teamAt = TNOW; }
  p.deployed = was; if (b) { p.kit = b.kit; p.cls = b.cls; } p.deployedAt = TNOW; p.afkAt = TNOW; p.afkPos = null; p.safe.until = -1; bump("takeovers");
  if (!was) lobbyIn(p, false);
});
const isMg = (cls) => cls === "weapon_negev" || cls === "weapon_m249";
// the MP5-SD's class says "weapon_mp7"; its data says which of the two it is
function classNameOf(w) { try { const c = w ? w.GetClassName() : ""; return c === "weapon_mp7" && w.GetData().GetName() !== c ? "weapon_mp5sd" : c; } catch (e) { return ""; } }
on("OnPlayerKill", ({ player, attacker, inflictor, weapon }) => {
  const victim = live(player), vs = victim ? slotOfPawn(victim) : -1, vp = vs >= 0 ? players.get(vs) : undefined; if (!victim || !vp) return;
  const counted = vp.deployed, src = dmgSrc, vr = rosterAt[vs]; let vpos = vr ? vr.pos : v3(0, 0, 0); try { const o = victim.GetAbsOrigin(); if (finiteV(o)) vpos = o; } catch (e) {}
  const s0 = slotOfEnt(attacker), as = s0 === vs ? -1 : s0, a = as >= 0 ? players.get(as) : undefined, foe = !!a && a.team !== vp.team ? a : undefined;
  if (vr) vr.alive = false;
  dropAll(vp, victim, "death"); if (botCtl.has(vs)) endBotControl(vs); vp.deployed = false; vp.diedAt = TNOW; vp.here = "";
  if (counted) {
    stats.deaths++; vp.rdeaths++; if (!vp.noTicket) loseTicket(vp.team, CONFIG.TICKETS.DEATH);
    const k = src || (foe ? (isMg(classNameOf(weapon)) ? "mg" : "rifle") : "other"); stats.kills[k] = (stats.kills[k] || 0) + 1;
    const pays = !foe || killPays(foe, vpos); if (!pays) bump("noPay");
    stkKill(vp, foe, pays, src, weapon, inflictor);
    if (foe) { foe.rk++; if (pays) { const ar = rosterAt[as]; flagDefence(foe, ar && ar.pos, vpos, GS_GUNS.includes(src)); } }
  } else vp.dmgBy.clear();
  runHook("onKill", { victim: vp, attacker: foe, src: src || "gun", weapon, pos: vpos });
});
on("OnPlayerDamage", ({ player, attacker, damage }) => {
  const vp = players.get(slotOfPawn(player)); if (!vp) return; vp.fightAt = TNOW;
  const q = players.get(slotOfEnt(attacker)); if (!q) return;
  q.fightAt = TNOW; if (q.team && q.team !== vp.team) stkDamage(vp, q.slot, damage);
});
// who may be hurt: nobody in the briefing room, nobody hidden in a hull, nobody under deploy cover; then the modules
on("OnModifyPlayerDamage", (ev) => {
  const vs = slotOfPawn(ev.player), p = vs >= 0 ? players.get(vs) : undefined; if (!p || p.scripted) return undefined;
  const no = (why) => { stats.blocked++; stats["no_" + why] = (stats["no_" + why] || 0) + 1; return { abort: true }; };
  const as = slotOfEnt(ev.attacker), q = as >= 0 && as !== vs ? players.get(as) : undefined, enemy = !!q && q.team !== p.team;
  if (!p.deployed) return no("room");
  if (q && !q.deployed && ev.weapon && !scriptHurting) return no("roomShot");      // what a dead man fired before he fell still counts
  if (q && ev.weapon && !scriptHurting && q.seat) return no("seatGun");       // what a seated man holds is for show
  if (p.seat && p.seat.v && p.hidden) return no("aboard");
  if (enemy && safeCovered(p)) return no("cover");
  if (q && enemy && !scriptHurting && ev.weapon) q.safe.until = -1;           // he shoots: his own cover is over
  let dmg = ev.damage;
  const r = askHook("onDamage", { p, att: q, enemy, weapon: ev.weapon, damage: dmg, src: scriptHurting ? dmgSrc || "script" : "", types: ev.damageTypes, inflictor: ev.inflictor, raw: ev });
  if (r && r.abort) return no("module");
  if (r && r.damage !== undefined) dmg = r.damage;
  if (enemy && q && q.bipod && !scriptHurting && isMg(classNameOf(ev.weapon))) dmg *= CONFIG.BIPOD.DAMAGE;
  return dmg !== ev.damage ? { damage: dmg } : undefined;
});
on("OnGunFire", ({ weapon }) => {
  let pawn; try { pawn = toPawn(weapon.GetOwner()); } catch (e) {}
  const p = pawn ? players.get(slotOfPawn(pawn)) : undefined; if (!p) return;
  p.safe.until = -1; p.afkAt = TNOW; p.fightAt = TNOW;
  if (hooksOf("onGunFire").length) askHook("onGunFire", { p, pawn, weapon, cls: classNameOf(weapon) });
});
on("OnBulletImpact", ({ weapon, position, hitEntity }) => {
  if (!hooksOf("onBulletImpact").length) return;
  let pawn; try { pawn = toPawn(weapon.GetOwner()); } catch (e) {} const p = pawn ? players.get(slotOfPawn(pawn)) : undefined;
  if (p) runHook("onBulletImpact", { p, weapon, pos: position, hitEntity });
});

// ------------------------------------------------------------------ chat. Everything needed is on screen; these are shortcuts. Any other word with a "!" belongs to the server's plugins: no answer
function admin(p) { if (CONFIG.ADMINS.length) return CONFIG.ADMINS.includes(p.name); let ded = true; try { ded = Instance.IsDedicatedServer(); } catch (e) {} return !ded && p === [...players.values()].find((q) => !q.bot); }
on("OnPlayerChat", ({ player, text }) => {
  const s = player ? player.GetPlayerSlot() : -1, w = String(text || "").trim().toLowerCase().split(/\s+/); if (s < 0 || w[0][0] !== "!") return;
  const p = P(s), c = w[0].slice(1), arg = w[1] || "";
  if (c === "bench") { if (admin(p)) perfLine(); return; }
  if (c === "xhair") { if (admin(p)) { const T1 = CONFIG.TANK; T1.OWN_XHAIR = T1.OWN_XHAIR ? 0 : 1; log("driver's crosshair " + T1.OWN_XHAIR); toast(p, T1.OWN_XHAIR ? "DRIVERS: THEIR OWN CROSSHAIR" : "DRIVERS: OUR WHITE MARK", 4); } return; }      // if CS2 shows none for the pistol
  if (!onSide(p)) return;
  const cls = CONFIG.CLASS_WORDS[c === "class" ? arg : c];
  if (cls) changeClass(p, cls);
  else if (c === "class") toast(p, Object.keys(CONFIG.CLASSES).join("  ").toUpperCase(), 4);
  else if (c === "spawn") { const f = flagById(arg); if (arg === "base" || (f && f.owner === p.team)) { p.spawnSel = f ? f.id : "base"; toast(p, "DEPLOY " + (f ? letterOf(f) : "BASE"), 2); } else if (f) toast(p, "NOT OURS", 2); }
  else if (c === "crate" || c === "ammo") { const r = rosterAt[s]; if (r && r.alive && r.pawn) crateKey(p, r.pawn, r); }
  else if (c === "gunship") callGunship(p);
});

// ------------------------------------------------------------------ the script was reloaded in the tools: the match goes on, everybody deploys again
if (typeof Instance.OnScriptReload === "function") Instance.OnScriptReload({
  before: () => ({ guns: mapGuns.said, tickets: game.tickets, full: game.full, players: game.players, phase: game.phase, elapsed: now() - game.start, rounds: game.rounds, score: game.score, flags: flags.map((f) => [f.id, f.owner, f.active]),
    men: [...players.values()].map((p) => ({ slot: p.slot, name: p.name, cls: p.cls, streak: p.streak, got: [...p.stk.got], had: [...p.stk.had], due: p.stk.due, token: p.stk.token, spawnSel: p.spawnSel, rk: p.rk, caps: p.caps })), mods: mods.filter((m) => m.save).map((m) => [m.name, m.save()]) }),
  after: (/** @type {any} */ m) => {
    if (m && typeof m.guns === "boolean") { mapGuns.said = m.guns; if (!m.guns) ownGunsOff(); }      // before any kit is read: the first word holds for the whole map load
    TNOW = now(); lastTick = TNOW; entCache.clear(); points = null; const men = new Map(((m && m.men) || []).map((o) => [o.slot, o]));
    try {
      loadWorld(); if (m) { game.rounds = m.rounds | 0; if (m.score) Object.assign(game.score, m.score); } startGame();
      if (m && m.phase === "battle") {
        game.phase = "battle"; game.phaseEnd = 0; game.start = TNOW - (+m.elapsed || 0); game.full = m.full; game.players = m.players; Object.assign(game.tickets, m.tickets);
        for (const [id, owner, active] of m.flags || []) { const f = flagById(id); if (f) { f.owner = owner; f.active = active; f.state = active ? "idle" : "locked"; drawPole(f, true, 0); } }
        game.small = flags.some((f) => !f.active);
      }
    } catch (e) { logErr("reload", e); }
    // the men first, a few a tick, then the parts of the map, then what the parts had kept
    const parts = bootQ.splice(0), back = (o, p) => {
      if (!o || !p || p.name !== o.name) return; Object.assign(p, { streak: o.streak | 0, spawnSel: o.spawnSel, rk: o.rk, caps: o.caps }); Object.assign(p.stk, { got: new Set(o.got), had: new Set(o.had), due: o.due || [], token: !!o.token, seatT: 0, seatAt: TNOW });
      if (CONFIG.CLASSES[o.cls]) p.cls = o.cls; p.kit = classKit(p);
    };
    for (let s = 0; s < 64; s += 4) bootQ.push(() => {
      for (let k = s; k < s + 4; k++) { const r = rosterRead(k); if (!r) continue; back(men.get(k), r.p); if (!r.pawn) continue; setHidden(r.p, r.pawn, false); try { const c = r.p.bot ? undefined : r.pawn.GetCustomCamera(); if (c) c.SetMode(CustomCameraMode.DISABLED); } catch (e) {} }
    });
    bootQ.push(...parts);
    for (const [name, d] of (m && m.mods) || []) { const q = mods.find((x) => x.name === name); if (q && q.restore) bootQ.push(() => q.restore(d)); }
    bootQ.push(srvInit); cvarWatch(CONFIG.ROUNDCFG.ROUND_FOR); log("script reloaded (" + VERSION + "), match carried over"); wake();
  },
});
