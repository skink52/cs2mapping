// ------------------------------------------------------------------ 85_ai: bots for low population
// CS2 bots are players with their own legs and guns; a script cannot path them. So:
//  - infantry bots are PLACED: they deploy at the held flag nearest the flag their team most needs, and a leash re-deploys a bot that
//    stood still too long (stuck / idle) or left the playable band;
//  - when a team has fewer humans than AI.MIN_HUMANS_FOR_ROLES some bots get a role the script drives completely while their pawn sits
//    in the seat: AI pilot (patrol between flags, rocket runs, back to the pad when hurt), AI gunner (door / chin / emplaced gun), AI crew
//    (answers fire missions, marks enemy clusters). They are slow and inaccurate on purpose and give their seat to any human who asks.
let directorAt = 0;
function aiWanted(team) { return game.ai && humansOn(team) < CONFIG.AI.MIN_HUMANS_FOR_ROLES; }
function aiRelease(q, redeploy) {
  const pawn = pawnOf(q.slot);
  q.aiRole = ""; q.aiGun = null;
  if (q.heli && q.heli.seats[0].slot === q.slot) q.heli.ai = null;
  unseat(q, pawn, "role");
  if (q.role === "artillery") { const g = guns[q.team] && guns[q.team][q.crew]; if (g) { g.ai = null; g.extraSigma = 0; } leaveCrew(q); }
  leaveHeliRole(q);
  q.role = "infantry";
  if (pawn) freeze(q, pawn, false);
  let alive = false; try { alive = !!pawn && pawn.IsAlive(); } catch (e) {}
  if (redeploy && alive && q.deployed) deploy(q, pawn);
}
// (fix pass 3) AI.HELI_GUNNER false (the AH-64, and the Mi-8TV since the integration pass) holds only while the AI flies it or nobody does: a human pilot gets a bot gunner as before
function soloAI(h) {
  if (aiK(h, "HELI_GUNNER") !== false) return false;
  // (overhaul 4: a human PILOT flies an airframe he does not own: the man in the pilot seat counts, then the owner)
  const s0 = h.seats[0] && h.seats[0].slot >= 0 ? players.get(h.seats[0].slot) : null;
  if (s0 && !s0.bot) return false;
  const ow = h.owner >= 0 ? players.get(h.owner) : null;
  return !ow || (ow.bot && ow.aiRole === "pilot");
}
function aiGunSpot(team) {
  const taken = (pred) => { for (const q of players.values()) if (q.aiRole === "gunner" && q.aiGun && pred(q.aiGun)) return true; return false; };
  for (const h of helis[team]) {
    // (fix pass 3) never a seat on a dead / falling airframe: it was offered in the same tick its gunner was released (a 1 s round trip)
    if (!h.ent || (h.owner < 0 && h.seats[0].slot < 0) || h.state === "dead" || h.state === "crashing" || soloAI(h)) continue;     // (overhaul 4: or a PILOT seated in one he does not own)
    const gi = h.seats.findIndex((s) => s.kind === "gunner");
    if (gi < 0 || h.seats[gi].slot >= 0 || taken((g) => g.heli === h)) continue;
    return { heli: h, mount: null, tgt: null, since: 0, next: 0 };
  }
  // emplaced guns: one at a flag we hold (the front) before the ones at the base, and of those the one whose arc covers a flag (review 3:
  // the first T gun in the list faces the map edge, so the T AI gunner sat at it all round while the CT one covered flag D)
  // (overhaul 2: a flag gun is manned only by the flag's holder, mountSide in 50_mounted.js)
  const ours = (m) => { if (m.team === team) return 1; if (m.team) return 0; const side = mountSide(m); if (side === 0) { let f = null, bd = 1200; for (const q of flags) { const d = dist2(q.pos, m.pos); if (d < bd) { bd = d; f = q; } } return f && f.owner === team ? 2 : 0; } return side === team ? 2 : 0; };
  const covers = (m) => { let n = 0; for (const f of flags) { const d = dist2(f.pos, m.pos); if (d > 150 && d < (m.base ? Math.min(CONFIG.AI.GUN_RANGE, CONFIG.MOUNT.BASE_FALLOFF.FULL) : CONFIG.AI.GUN_RANGE) && Math.abs(wrap180(Math.atan2(f.pos.y - m.pos.y, f.pos.x - m.pos.x) * R2D - m.yaw0)) < m.cone) n++; } return n; };
  let best = null, bs = 0;
  for (const m of mounts) { if (m.user >= 0 || taken((g) => g.mount === m)) continue; const o = ours(m); if (!o) continue; const s = o + 0.4 * Math.min(2, covers(m)); if (s > bs) { bs = s; best = m; } }
  return best ? { heli: null, mount: best, tgt: null, since: 0, next: 0 } : null;
}
function tickDirector() {
  const A = CONFIG.AI;
  if (TNOW < directorAt) return;
  directorAt = TNOW + A.DIRECTOR_EVERY;
  if (game.phase === "prep") botRoles();
  for (const team of TEAMS) {
    const bots = [], have = { pilot: 0, gunner: 0, crew: 0 };
    // (a bot a human has taken over is his for now: no AI role for it, review 3)
    for (const q of players.values()) if (q.team === team && q.bot && q.role && !botTaken.has(q.slot)) { bots.push(q); if (q.aiRole) have[q.aiRole]++; }
    if (!aiWanted(team)) {
      for (const q of bots) {
        if (!q.aiRole) continue;
        if (q.aiRole === "pilot") { const h = ownHeli(q); if (h && h.state === "flying") { if (h.ai) h.ai.quit = true; continue; } }
        aiRelease(q, true);
      }
    } else {
      // (fix pass 2) a bot gunner whose helicopter is down (not aboard it, the airframe dead or going down) is let go at once: with one
      // airframe a side he stood at the base through the whole respawn, a third of his gunner time (sim_balance diagnostic). He goes
      // back to the infantry (or the next free gun below); the director seats a gunner again when the helicopter is back with a pilot.
      for (const q of bots) {
        if (q.aiRole !== "gunner" || !q.aiGun || !q.aiGun.heli || q.heli) continue;
        const gh = q.aiGun.heli;
        if (gh.ent && gh.state !== "dead" && gh.state !== "crashing") continue;
        const boarded = !!q.aiGun.boarded;
        aiRelease(q, true); have.gunner--;
        if (boarded) stats.aiGunnersReleased = (stats.aiGunnersReleased || 0) + 1;
        else stats.aiGunnersUnboarded = (stats.aiGunnersUnboarded || 0) + 1;
      }
      const cap = Math.floor(bots.length * A.MAX_ROLE_SHARE);
      let total = have.pilot + have.gunner + have.crew;
      const free = () => bots.find((q) => !q.aiRole && !q.deployed) || bots.find((q) => !q.aiRole && q.role === "infantry" && !q.heli && q.mount < 0);
      // (PT9 issue 7) one more while the side's second helicopter is up (CONFIG.HELI.SECOND.AI), so a bot flies it when no human PILOT does
      const pilotsWanted = (A.PILOTS_TEAM && A.PILOTS_TEAM[team] !== undefined ? A.PILOTS_TEAM[team] : A.PILOTS) +
                           (CONFIG.HELI.SECOND && CONFIG.HELI.SECOND.AI && secondUp[team] ? 1 : 0);   // (PILOTS_TEAM: a per-side test lever)
      // overhaul 4 (OVERHAUL_4 R1): an airframe waits on its pad for each human PILOT (deployed or in the briefing room) who is not at the controls of one; only
      // airframes beyond that go to an AI pilot (a PILOT who deploys later gets one through the yield in takeHeli)
      // (fix pass: a deployed PILOT counts only while he is near one of the side's pads; one fighting on foot at a flag no longer keeps the
      // side's only airframe on its pad all round)
      const nearPad = (x) => { if (!x.deployed) return true; const pw = pawnOf(x.slot); let o; try { o = pw && pw.GetAbsOrigin(); } catch (e) {} return !o || helis[team].some((h) => h.pad && dist2(o, h.pad.pos) < (A.PILOT_PAD_RADIUS || 1500)); };
      const idlePilots = [...players.values()].filter((x) => x.team === team && !x.bot && !x.afk && isPilot(x) && !(x.heli && x.seat === 0) && !ownHeli(x) && !x.heli && nearPad(x)).length;   // (one that already holds an airframe has his)
      while (have.pilot < pilotsWanted && total < cap) {
        const list = helis[team].filter((h) => h.ent && !h.stolen && h.owner < 0 && h.yieldTo < 0 && h.seats[0].slot < 0);     // (not one a PILOT already sits in; S3: never a stolen one, the AI flies its own side's)
        if (list.length <= idlePilots) break;
        // (overhaul 2 integration: one airframe a side; a pilot is never handed a dead one to wait 60 s for: the director comes back
        // when it is on its pad again)
        const h = list.find((x) => x.M.ROCKETS > 0 && x.state !== "dead" && x.state !== "crashing") || list.find((x) => x.state !== "dead" && x.state !== "crashing");
        const q = free(); if (!h || !q) break;
        h.owner = q.slot; q.aiRole = "pilot"; setRole(q, "air", team);
        if (q.role !== "air") { q.aiRole = ""; h.owner = -1; break; }
        have.pilot++; total++; stats.aiPilots++; aiStart(q);
      }
      while (have.crew < A.CREWS && total < cap) {
        const g = guns[team].find((x) => x.crew.length === 0 && x.aimer < 0 && !gunDisabled(x)), q = free(); if (!g || !q) break;     // (overhaul 4: not a gun a soldier is at)
        g.crew.push(q.slot); q.crew = g.k; q.role = "artillery"; q.aiRole = "crew";
        have.crew++; total++; stats.aiCrews++; aiStart(q);
      }
      // (fix pass 2) a helicopter gun seat that cannot be offered now (the airframe down, or on its pad with no pilot yet) is kept free
      // of the gunner count: no emplaced gun takes the last gunner while the helicopter is away, so a bot gunner boards it when it is back
      const heldSeats = helis[team].filter((h) => h.ent && !soloAI(h) && ((h.owner < 0 && h.seats[0].slot < 0) || h.state === "dead" || h.state === "crashing") && h.seats.some((s) => s.kind === "gunner" && s.slot < 0)
        && !bots.some((q) => q.aiRole === "gunner" && q.aiGun && q.aiGun.heli === h)).length;
      // (fix pass 2) GUNNERS counts a helicopter gun seat; where the side's airframes are flown alone by the AI (AI.HELI_GUNNER false:
      // the pilot fires the chin gun himself) that slot goes with it, so the bot stays in the infantry instead of going to an emplaced gun
      // (one slot at most: GUNNERS 2 = a helicopter seat and an emplaced gun)
      const gunners = Math.max(0, A.GUNNERS - (helis[team].some((h) => h.ent && soloAI(h)) ? 1 : 0));   // (fix pass 3: not while a human flies it)
      while (have.gunner < gunners && total < cap) {
        const spot = aiGunSpot(team), q = free(); if (!spot || !q) break;
        if (spot.mount && have.gunner >= gunners - heldSeats) break;
        q.aiRole = "gunner"; q.aiGun = spot;
        have.gunner++; total++; stats.aiGunners++; aiStart(q);
      }
      // (overhaul 4 integration) a human-flown airframe on its pad with an empty gunner seat takes a bot gunner from a parked AI-flown
      // airframe or an emplaced gun (never from one in the air): bot gunners stayed bound to the airframe they took first, so a human
      // PILOT whose gunner died flew alone (mock review2 "AI gunner in an abandoned helicopter")
      for (const h of helis[team]) {
        if (!h.ent || h.stolen || h.state !== "parked" || h.engineOut || soloAI(h) || dist2(h.pos, h.pad.pos) > CONFIG.HELI.PAD_RADIUS) continue;   // on its own pad only (S5: not a stolen one)
        const s0 = h.seats[0].slot >= 0 ? players.get(h.seats[0].slot) : null, ow = h.owner >= 0 ? players.get(h.owner) : null;
        if (!((s0 && !s0.bot) || (ow && !ow.bot))) continue;
        if (h.M.PILOT_GUN === "chin") continue;          // (fix pass: a gunner takes the Apache's chin gun from a human pilot flying solo on purpose)
        const gi = h.seats.findIndex((s) => s.kind === "gunner");
        if (gi < 0 || h.seats[gi].slot >= 0 || bots.some((q) => q.aiRole === "gunner" && q.aiGun && q.aiGun.heli === h)) continue;
        const movable = (x) => x.aiRole === "gunner" && !!x.aiGun && (!x.heli || x.heli.state === "parked");
        const q = bots.find((x) => movable(x) && x.aiGun.heli && x.aiGun.heli !== h) || bots.find((x) => movable(x) && x.aiGun.mount);
        if (!q) continue;
        if (q.heli || q.mount >= 0) unseat(q, pawnOf(q.slot), "role");
        q.aiGun = { heli: h, mount: null, tgt: null, since: 0, next: 0 };
        stats.aiGunnerMoves = (stats.aiGunnerMoves || 0) + 1;
      }
      // an AI pilot whose helicopter was shot down takes a free one at once instead of waiting HELI.RESPAWN for his own (review 3:
      // a fifth of the AI pilot's round went on waiting for a new airframe while two others stood on their pads)
      for (const q of bots) {
        if (q.aiRole !== "pilot") continue;
        const own = ownHeli(q);
        if (own && own.state !== "dead" && own.state !== "crashing") continue;
        if (q.heli) continue;                                  // still aboard the one going down
        const list = helis[team].filter((h) => h.ent && !h.stolen && h.owner < 0 && h.yieldTo < 0 && h.state === "parked" && !h.engineOut && h.seats[0].slot < 0 && dist2(h.pos, h.pad.pos) < CONFIG.HELI.PAD_RADIUS);
        const h = list.find((x) => x.M.ROCKETS > 0) || list[0];
        // (overhaul 2 integration: no other airframe on the side, one a side: he fights on foot until his is back, and the director
        // gives it to a pilot again then, instead of a bot standing on the pad through the whole respawn)
        if (!h) { if (own && own.state === "dead" && (CONFIG.HELI.PER_SIDE || 3) <= 1) { own.owner = -1; aiRelease(q, true); stats.aiPilotsReleased = (stats.aiPilotsReleased || 0) + 1; } continue; }
        if (own) own.owner = -1;
        h.owner = q.slot; stats.aiHeliSwaps++;
      }
      // seated again after a respawn / a new helicopter
      for (const q of bots) {
        if (!q.aiRole || q.aiRole === "crew" || q.heli || q.mount >= 0 || !q.deployed) continue;
        const r = rosterAt[q.slot]; if (r && r.alive) aiSeatTry(q, r.pawn);
      }
    }
    // a human waiting for a helicopter the AI was flying
    for (const q of players.values()) {
      if (q.team !== team || q.bot || q.waitRole !== "air" || q.role === "air") continue;
      if (helis[team].some((h) => h.ent && h.owner < 0 && (h.yieldTo < 0 || h.yieldTo === q.slot))) handHeli(q, "YOUR HELICOPTER");
    }
  }
}
// a helicopter the AI brought home (or one that came free) for a human who asked for one. In the briefing room or at the base he gets
// it at once (requestRole moves him to the pad, a short walk at most). Out in the field he is no longer teleported out of whatever he
// is doing (review 3): the helicopter is his and waits on its pad; he walks back to it, or deploys at it next life.
function handHeli(hq, msg) {
  hq.waitRole = "";
  const pawn = pawnOf(hq.slot);
  let up = false, pos = null; try { up = !!pawn && pawn.IsAlive(); if (up) pos = pawn.GetAbsOrigin(); } catch (e) {}
  // overhaul 4: only a PILOT (class) is handed an airframe; it waits on its pad for him, and he takes the pilot seat with E
  if (!isPilot(hq) || takeHeli(hq, hq.team) !== "ok") return;
  const field = up && hq.deployed && !atBase(hq, pos);
  if (field) stats.heliHeld++;
  toast(hq, "HELICOPTER ON THE PAD", 3);
}
function aiStart(q) { const r = rosterAt[q.slot]; if (r && r.alive && q.deployed) deploy(q, r.pawn); }
function aiSeatTry(p, pawn) {
  if (p.aiRole === "pilot") {
    const h = ownHeli(p);
    if (!h || h.state !== "parked" || h.engineOut || h.seats[0].slot >= 0) return false;
    if (!enterHeli(p, pawn, h, 0)) return false;
    h.ai = { state: "pad", since: TNOW, think: 0, goal: v3(h.pos.x, h.pos.y, h.pos.z), wp: "", target: null, reactAt: 0, rocketsAt: 0, attackAt: 0, nextStrafe: TNOW + 10,
             release: false, quit: false, blocked: 0, land: false, yawGoal: h.yaw, alt: CONFIG.AI.CRUISE };
    return true;
  }
  if (p.aiRole === "gunner" && p.aiGun) {
    const g = p.aiGun;
    if (g.heli) {
      const h = g.heli, gi = h.seats.findIndex((s) => s.kind === "gunner");
      if (h.state !== "parked" || h.engineOut || (h.owner < 0 && h.seats[0].slot < 0) || gi < 0 || h.seats[gi].slot >= 0) return false;   // (overhaul 4: or a seated PILOT)
      const ok = enterHeli(p, pawn, h, gi);
      if (ok) g.boarded = true;                          // (fix pass 3: aiGunnersReleased counts only gunners who had boarded)
      return ok;
    }
    if (g.mount) return g.mount.user < 0 ? takeMount(p, pawn, g.mount) : false;
  }
  return false;
}
function aiDeploy(p, pawn) {
  if (p.aiRole === "crew") {
    const g = guns[p.team][p.crew];
    if (!g) { aiRelease(p, false); return; }
    clearSeat(p, g.seat.pos); place(pawn, g.seat);
    freeze(p, pawn, true);                               // stays at its gun's sight seat (overhaul 4: beside the breech; the gun loads itself)
    if (!g.ai) g.ai = { state: "idle", at: TNOW + CONFIG.AI.CREW_THINK };
    g.extraSigma = CONFIG.AI.CREW_EXTRA_SIGMA;
    return;
  }
  if (p.aiRole === "pilot" && !ownHeli(p)) { aiRelease(p, false); return; }
  aiSeatTry(p, pawn);
}

// ------------------------------------------------------------------ infantry bots: the team plan, where to deploy, the leash
// Review 3: the old choice scored every flag by its distance from the BASE plus noise and sent each bot to the single best one. Flags
// one hop from a held flag looked far (A is 6700 u from the CT base but 3000 from E), every bot of a side chased the same flag, and a
// flag behind the enemy's front (C) was never anyone's target: T won 75 % of bot-only rounds. Now each side keeps a plan, refreshed by
// the director: a weight per flag from what it is worth (defend a threatened flag, take a neutral or enemy one, keep a small garrison)
// and how far it is from the side's nearest deploy point (the base or a held flag: the front, not the base). Each deploying bot is
// given the flag the plan is shortest of (weight share x bots minus bots already sent there), so squads spread over the lanes and no
// flag is ignored. A side being bled pushes harder on the enemy flag nearest its front.
const plan = { 2: null, 3: null };
function frontCost(team, f) {
  const base = LAYOUT[tagOf(team)].centre;
  let d = Math.hypot(f.pos.x - base[0], f.pos.y - base[1]);
  for (const q of flags) if (q !== f && flagOpen(q, team)) d = Math.min(d, dist2(q.pos, f.pos));
  return d;
}
function threatened(f, team) { const e = otherTeam(team); return f.owner === team && (f.n[e] > 0 || (f.capTeam === e && f.prog > 0)); }
// how central a flag is (1 = the hub, the flag nearest on average to all the others: the bridge): a held hub is a deploy point one short
// run from every other flag, so it is worth more to both sides
let hubOf = null;
function hub(f) {
  if (!hubOf || hubOf.n !== flags.length || !hubOf.v[f.id]) {
    const m = {}; let lo = 1e9;
    for (const a of flags) { let s = 0; for (const b of flags) if (b !== a) s += dist2(a.pos, b.pos); m[a.id] = s / Math.max(1, flags.length - 1); lo = Math.min(lo, m[a.id]); }
    hubOf = { n: flags.length, v: {} };
    for (const a of flags) hubOf.v[a.id] = Math.pow(lo / m[a.id], CONFIG.AI.PLAN.HUB_EXP);
  }
  return hubOf.v[f.id];
}
function teamPlan(team) {
  const A = CONFIG.AI.PLAN, enemy = otherTeam(team);
  let mine = 0, theirs = 0;
  for (const f of flags) { if (f.owner === team) mine++; else if (f.owner === enemy) theirs++; }
  const bled = theirs >= CONFIG.CONQUEST.BLEED_FLAGS, w = {};
  let push = null, pc = 1e9;                                   // the enemy flag nearest our front
  for (const f of flags) if (f.owner === enemy) { const c = frontCost(team, f); if (c < pc) { pc = c; push = f; } }
  for (const f of flags) {
    let v;
    // pace: our run to the flag against the enemy's (each from its nearest deploy point other than this flag). Where the enemy's
    // reinforcements arrive first, a flag is only taken and held with more men: the slower side sends more (the bridge is 500 u
    // nearer the T front than the CT one)
    const ours = frontCost(team, f), pace = Math.pow(clampN(ours / Math.max(1, frontCost(enemy, f)), A.PACE_MIN, A.PACE_MAX), A.PACE);
    if (f.owner === team) v = threatened(f, team) ? A.DEFEND * (1 + f.prog) * pace : A.GARRISON;
    else {
      v = (f.owner === 0 ? A.NEUTRAL : A.ATTACK) * Math.exp(-ours / A.REACH) * pace;
      if (f === push) v *= bled ? A.BLEED_PUSH : A.PUSH;
      v = Math.max(v, A.FLOOR);
    }
    w[f.id] = v * (1 + A.HUB * hub(f));
  }
  // a flag with enemies close round it (more than SAFE_FRIEND x our men there) is no deploy point for a bot: it would appear in the
  // middle of a fight it is losing. A side being bled cannot wait for safe ground: it deploys forward anyway (SAFE_BLED radius). A side
  // with enough humans to run its vehicles and guns (no AI roles) uses SAFE_CROWD: there the bots are reinforcements for the humans'
  // fight, and keeping them off a contested flag left the humans' side short of men there (mixed matches went from 48 to 25-35 % T)
  const hot = {}, safe = humansOn(team) >= A.MIN_HUMANS_FOR_ROLES ? A.SAFE_CROWD : bled ? A.SAFE_BLED : A.SAFE;
  for (const f of flags) {
    let n = 0;
    if (f.owner === team && safe > 0) for (const r of roster) if (r.alive && !r.seated && r.p.deployed && dist2(r.pos, f.pos) < safe) { if (r.team === enemy) n++; else if (r.team === team) n -= A.SAFE_FRIEND; }
    hot[f.id] = n;
  }
  return { w, hot, at: TNOW, mine, theirs };
}
function botFlagOpen(f, team) { return flagOpen(f, team) && !(planFor(team).hot[f.id] > 0); }
function planFor(team) { let pl = plan[team]; if (!pl || TNOW - pl.at > CONFIG.AI.PLAN.EVERY) pl = plan[team] = teamPlan(team); return pl; }
// the flag this bot is sent to: the one the plan is most short of
function botGoal(p, team) {
  const pl = planFor(team), sent = {};
  let n = 1, sum = 0;
  for (const f of flags) { sent[f.id] = 0; sum += pl.w[f.id]; }
  for (const q of players.values()) {
    if (q === p || q.team !== team || !q.bot || q.aiRole || !q.deployed || !q.goal || sent[q.goal] === undefined) continue;
    const r = rosterAt[q.slot]; if (!r || !r.alive) continue;
    sent[q.goal]++; n++;
  }
  let best = null, bs = -1e9;
  for (const f of flags) {
    const s = pl.w[f.id] / sum * n - sent[f.id] + Math.random() * 0.3;
    if (s > bs) { bs = s; best = f; }
  }
  return best;
}
function botSpawnChoice(p, team) {
  const need = botGoal(p, team); if (!need) return "base";
  p.goal = need.id;
  let sel = "base";
  if (botFlagOpen(need, team)) sel = need.id;
  else {
    const base = LAYOUT[tagOf(team)].centre;
    let bd = Math.hypot(need.pos.x - base[0], need.pos.y - base[1]);
    for (const f of flags) { if (!botFlagOpen(f, team)) continue; const d = dist2(f.pos, need.pos); if (d < bd) { bd = d; sel = f.id; } }
  }
  const g = stats.botGoals[team] || (stats.botGoals[team] = {}), k = need.id + ">" + sel;
  g[k] = (g[k] || 0) + 1;
  return sel;
}
// the bot AT man: CS2's bot brain would only use the Zeus as a Zeus, so the script fires the launcher for him, at helicopters only
function botAT(p, pawn, pos) {
  const A = CONFIG.AI, K = atCfg(p.team);
  if (p.kit !== "at" || p.role !== "infantry" || TNOW < p.atReadyAt) return;
  p.atReadyAt = TNOW + A.AT_EVERY;                          // look again in a second
  const from = v3(pos.x, pos.y, pos.z + 60);
  let best = null, bd = A.AT_RANGE;
  for (const h of helis[otherTeam(p.team)]) { if (h.state !== "flying" || !h.ent) continue; const d = dist3(from, heliCentre(h)); if (d < bd) { bd = d; best = h; } }
  if (!best) return;
  const t = bd / K.SPEED, c = heliCentre(best), aim = v3(c.x + best.vel.x * t, c.y + best.vel.y * t, c.z + best.vel.z * t + 0.5 * K.GRAVITY * t * t);
  let tr; try { tr = Instance.TraceLine({ start: from, end: c, ignoreEntity: hitIgnore, ignorePlayers: true }); } catch (e) {}
  if ((tr && tr.didHit && tr.fraction < 0.97) || smokeBlocks(from, c)) return;
  const d0 = vnorm(vsub(aim, from)), s = A.AT_SPREAD, dir = vnorm(v3(d0.x + gauss() * s, d0.y + gauss() * s, d0.z + gauss() * s));
  p.atReadyAt = TNOW + K.RELOAD;
  launchRocket({ pos: vadd(from, dir, 40), vel: vscale(dir, K.SPEED), team: p.team, slot: p.slot, grav: K.GRAVITY, blast: K.BLAST, damage: K.DAMAGE,
                 heli: K.HELI, life: K.LIFE, gunRadius: K.GUN_DISABLE, src: "at" });
  stats.botRockets++;
}
function tickBot(p, pawn, pos) {
  const A = CONFIG.AI;
  if (!p.aiRole && p.kit === "at") botAT(p, pawn, pos);
  if (!p.aiRole && TNOW >= (p.botAbilAt || 0)) { p.botAbilAt = TNOW + CONFIG.ABILITY.BOT_EVERY; if (game.phase === "battle") botAbility(p, pawn, pos); }      // (34_ability)
  if (p.aiRole || TNOW < p.leashAt) return;
  p.leashAt = TNOW + A.LEASH_CHECK;
  if (!p.leashPos || dist2(pos, p.leashPos) > A.LEASH_MOVE) { p.leashPos = pos; p.leashMoved = TNOW; }
  const out = !inBand(pos, A.BAND_MARGIN) || pos.z < WATER_Z - A.BAND_Z_UNDER;
  let busy = TNOW - p.lastCombat < A.COMBAT_GRACE;
  if (!busy && p.here) { const f = flagById(p.here); busy = !!f && (f.owner !== p.team || f.prog > 0 || f.contested); }
  if (!out && (busy || TNOW - p.leashMoved <= A.LEASH_IDLE)) return;
  stats.leash++;
  place(pawn, spawnPoint(p, p.team), undefined, p);
  p.leashPos = null; p.leashMoved = TNOW;
}

// ------------------------------------------------------------------ AI gunner (helicopter gun seat or emplaced gun)
// down: a number, or a function of the yaw (an AA mount may not point at the ground of its own base); aa: a helicopter in reach goes before any man
function aiPickTarget(origin, centreYaw, cone, up, down, team, aa) {
  const A = CONFIG.AI;
  let /** @type {any} */ best = null, bd = A.GUN_RANGE;
  const test = (c, id) => {
    const d = dist3(origin, c); if (d >= bd || d < 1) return;
    const a = angOf(vscale(vsub(c, origin), 1 / d));
    if (Math.abs(wrap180(a.yaw - centreYaw)) > cone || a.pitch < -up || a.pitch > (typeof down === "function" ? down(a.yaw) : down)) return;
    bd = d; best = { pos: c, id };
  };
  for (const r of roster) { if (r.alive && r.team !== team && r.team >= 2 && !r.seated && r.p.deployed) test(v3(r.pos.x, r.pos.y, r.pos.z + 40), r.slot); }
  if (aa && best) bd = A.GUN_RANGE;                       // (the nearest helicopter, however near the man)
  for (const h of allHelis) { if (h.team !== team && (h.state === "flying" || h.state === "crashing")) test(heliCentre(h), 100 + h.team * 10 + h.n); }
  if (!best) return null;
  if (best.id < 100) {
    let tr; try { tr = Instance.TraceLine({ start: origin, end: best.pos, ignoreEntity: hitIgnore, ignorePlayers: true }); } catch (e) {}
    if (tr && tr.didHit && tr.fraction < 0.97) return null;
  }
  if (smokeBlocks(origin, best.pos)) return null;
  return best;
}
// returns { eye, firing } for this tick: reaction delay after a new target, bursts with pauses, the aim point only refreshed at RETARGET
function aiGunner(g, origin, centreYaw, cone, up, down, team, aa) {
  const A = CONFIG.AI;
  if (TNOW >= g.next) {
    g.next = TNOW + A.GUN_RETARGET;
    const t = aiPickTarget(origin, centreYaw, cone, up, down, team, aa);
    if (!t) g.tgt = null;
    else { if (!g.tgt || g.tgt.id !== t.id) g.since = TNOW; g.tgt = t; }
  }
  if (!g.tgt) return { eye: { pitch: 0, yaw: centreYaw, roll: 0 }, firing: false };
  const el = TNOW - g.since - A.GUN_REACT;
  return { eye: angOf(vnorm(vsub(g.tgt.pos, origin))), firing: el >= 0 && el % (A.GUN_BURST + A.GUN_PAUSE) < A.GUN_BURST };
}
function tickAISeat(p, pawn, dt) {
  const h = p.heli, s = h.seats[p.seat];
  if (!h.ent || h.state === "dead") { leaveHeli(p, pawn, ""); return; }
  if (s.kind === "gunner" && p.aiGun) {
    const G = h.M.GUN, a = aiGunner(p.aiGun, local(heliOrigin(h), h.B, G.muzzle), h.yaw + G.yaw, G.cone, G.up, G.down, p.team);
    tickHeliGun(h, pawn, p.team, a.eye, a.firing, dt, CONFIG.AI.GUN_SPREAD);
    if (a.firing) stats.aiGunTicks++;
  } else if (s.kind !== "pilot" && h.landed && !p.aiRole) leaveHeli(p, pawn, "use");     // (round 6 J1 / F4 review) not into the heli-only band: exitRefused keeps him seated there
  else if (h.state === "crashing" && CONFIG.CHUTE.BOTS && chuteFor(h, p.seat, "use")) leaveHeli(p, pawn, "use");     // (33_chute.js) a passenger bails out of one that is going down
}
function tickAIMount(p, pawn, dt) {
  const m = mounts[p.mount];
  if (!m || m.user !== p.slot || !p.aiGun || (m.flag && m.flag.owner && m.flag.owner !== p.team)) { leaveMount(p, pawn); return; }
  const a = aiGunner(p.aiGun, m.pos, m.yaw0, m.cone, m.up, m.K.arc ? (yaw) => mountDown(m, yaw) : CONFIG.MOUNT.DOWN, p.team, !!m.K.aa);
  mountAim(m, a.eye, a.firing, pawn, p.team, dt, CONFIG.AI.GUN_SPREAD, undefined, p.aiGun.tgt ? p.aiGun.tgt.pos : undefined);
  if (a.firing) stats.aiGunTicks++;
}

// ------------------------------------------------------------------ AI pilot
// the next flag to patrol: where the side's plan wants men (a threatened flag of ours, the enemy flag nearest our front), so the AI
// helicopter supports the infantry bots instead of touring the map at random (review 3)
// A flag inside the arc of an enemy-manned emplaced gun is a poor place to loiter (a .50 takes a helicopter apart in seconds): its
// weight is cut to MOUNT_AVOID (review 3: once the AI gunners chose guns that cover flags, mounts became the first killer of AI
// helicopters)
function mountCovers(f, team) {
  for (const m of mounts) {
    if (m.user < 0) continue;
    const q = players.get(m.user); if (!q || q.team === team) continue;
    const d = dist2(f.pos, m.pos);
    if (d < CONFIG.AI.GUN_RANGE && Math.abs(wrap180(Math.atan2(f.pos.y - m.pos.y, f.pos.x - m.pos.x) * R2D - m.yaw0)) < m.cone + 10) return true;
  }
  return false;
}
// (fix pass 2) an AI pilot number for this airframe: HELI_MODELS[kind].AI[key] when the model sets it (04_cfg_heli2.js), else CONFIG.AI[key]
function aiK(h, key) { const m = h.M && h.M.AI; return m && m[key] !== undefined ? m[key] : CONFIG.AI[key]; }
function aiWaypoint(h, ai) {
  const pl = planFor(h.team);
  let best, bs = -1;
  for (const f of flags) {
    if (f.id === ai.wp) continue;
    const s = (pl.w[f.id] + 0.15 + (f.contested ? 1 : 0)) * (0.4 + Math.random()) * (mountCovers(f, h.team) ? CONFIG.AI.MOUNT_AVOID : 1);
    if (s > bs) { bs = s; best = f; }
  }
  if (!best) return;
  ai.wp = best.id;
  // (integration round 2) PATROL_OFF (per airframe, 04_cfg_heli2.js): patrol that far short of the flag on the line home to its own pad,
  // a stand-off over the fight instead of over it (0 = over the flag, as before)
  const off = aiK(h, "PATROL_OFF") || 0, hx = h.pad.pos.x - best.pos.x, hy = h.pad.pos.y - best.pos.y, hd = Math.hypot(hx, hy) || 1, o = Math.min(off, hd * 0.8);
  ai.goal = v3(best.pos.x + hx / hd * o + (Math.random() - 0.5) * 700, best.pos.y + hy / hd * o + (Math.random() - 0.5) * 700, best.pos.z);
  ai.look = v3(best.pos.x, best.pos.y, best.pos.z); ai.flagPos = ai.look; ai.loiterUntil = 0;
}
// (integration round 2) what a loitering AI gunship points its nose at: the nearest enemy on foot near a flag inside the AI gun range
// (a fixed nose gun is aimed by turning the airframe), else the flag it came for
function aiLoiterLook(h, ai) {
  let best = null, bd = CONFIG.AI.GUN_RANGE;
  for (const r of roster) {
    if (!r.alive || r.team === h.team || r.team < 2 || r.seated || !r.p.deployed) continue;
    const d = dist2(r.pos, h.pos); if (d >= bd) continue;
    let near = false;
    for (const f of flags) if (dist2(f.pos, r.pos) < CONFIG.AI.CLUSTER_FLAG) { near = true; break; }
    if (near) { bd = d; best = r; }
  }
  ai.look = best ? v3(best.pos.x, best.pos.y, best.pos.z) : ai.flagPos || ai.look;
}
function aiStrafeTarget(h) {
  const A = CONFIG.AI, B = CONFIG.HELI.BARRAGE;
  // (overhaul 4) a loaded barrage goes to the biggest group of enemies (at least B.AI_MIN within B.AI_RADIUS) in strafe range
  if (h.brg > 0 && B && B.ON) {
    let bestC = null, bn = (B.AI_MIN || 2) - 1;
    for (const r of roster) {
      if (!r.alive || r.team === h.team || r.team < 2 || r.seated || !r.p.deployed || dist2(r.pos, h.pos) >= A.STRAFE_RANGE) continue;
      if (typeof nearEnemyReserve === "function" && nearEnemyReserve(h.team, r.pos)) continue;     // (PLAN_SPAWN review: not onto a spawn ring)
      let n = 0; for (const q of roster) if (q.alive && q.team === r.team && !q.seated && q.p.deployed && dist3(q.pos, r.pos) < (B.AI_RADIUS || 320)) n++;
      if (n > bn) { bn = n; bestC = { slot: r.slot, pos: v3(r.pos.x, r.pos.y, r.pos.z) }; }
    }
    if (bestC) { stats.aiBarrageRuns = (stats.aiBarrageRuns || 0) + 1; return bestC; }
  }
  let best = null, bd = A.STRAFE_RANGE;
  for (const r of roster) {
    if (!r.alive || r.team === h.team || r.team < 2 || r.seated || !r.p.deployed) continue;
    const d = dist2(r.pos, h.pos); if (d >= bd) continue;
    let near = false;
    for (const f of flags) if (dist2(f.pos, r.pos) < A.CLUSTER_FLAG) { near = true; break; }
    if (!near) continue;
    bd = d; best = { slot: r.slot, pos: v3(r.pos.x, r.pos.y, r.pos.z) };
  }
  return best;
}
function aiPilotThink(h, ai) {
  const A = CONFIG.AI, H = CONFIG.HELI, bot = players.get(h.seats[0].slot);
  // home and out: the director wants the seat back (quit, kept), or a human is waiting for this helicopter (only while he still is:
  // a request withdrawn or a waiting player who left no longer sends the AI home to quit for nobody, review 2)
  ai.release = !!ai.quit || h.yieldTo >= 0;
  // (overhaul 4) single rockets, 4 a pad stop: home when they are all gone (a loaded barrage counts as armed)
  const hurtNow = h.hp < aiK(h, "RTB_HP") || (h.M.ROCKETS > 0 && h.rockets < 1 && !(h.brg > 0));
  const padD = dist2(h.pos, h.pad.pos);
  if (ai.state === "pad") {
    if (!h.landed) { ai.state = "patrol"; aiWaypoint(h, ai); return; }
    if (ai.release) {
      const to = h.yieldTo; h.yieldTo = -1;
      if (bot) aiRelease(bot, true);
      const hq = players.get(to);
      if (hq && !hq.bot && hq.team === h.team && h.owner < 0) handHeli(hq, "YOUR HELICOPTER: PAD");
      return;
    }
    if (padD > H.PAD_RADIUS) { ai.state = "takeoff"; return; }           // put down away from home: go again
    // repaired and most rockets back: go (review 3: waiting for the last pair kept the Apache 50 s on the pad every sortie)
    // (overhaul 4) a barrage token held: wait for the pad to load it (30_heli barrageLoad)
    const brgWait = !(h.brg > 0) && (bot && bot.brgTok > 0) && !!(CONFIG.HELI.BARRAGE && CONFIG.HELI.BARRAGE.ON);
    if (h.hp >= h.maxHp && !brgWait && (h.brg > 0 || h.rockets >= Math.min(h.M.ROCKETS, Math.ceil(h.M.ROCKETS * A.REARM_GO))) && TNOW - ai.since > A.PAD_HOLD) ai.state = "takeoff";
    return;
  }
  if (ai.state === "takeoff") {
    ai.goal = v3(h.pos.x, h.pos.y, h.pos.z); ai.land = false;
    if (!h.landed && h.alt > aiK(h, "CRUISE") * 0.5) { ai.state = hurtNow && padD > H.PAD_RADIUS ? "rtb" : "patrol"; aiWaypoint(h, ai); }
    return;
  }
  if (ai.state === "patrol") {
    if (hurtNow || ai.release) { ai.state = "rtb"; return; }
    if (h.M.ROCKETS > 0 && TNOW >= ai.nextStrafe) {
      const t = aiStrafeTarget(h);
      if (t) { ai.state = "attack"; ai.target = t; ai.reactAt = TNOW + A.REACT; ai.rocketsAt = h.rockets; ai.brgAt = h.brg || 0; ai.attackAt = TNOW; return; }
    }
    // (integration round 2) LOITER (per airframe): at its patrol point it holds there that many seconds, the nose on the flag (its
    // fixed forward guns on the fight), before the next flag (0 = straight on, as before)
    if (dist2(h.pos, ai.goal) < A.ARRIVE) {
      const lo = aiK(h, "LOITER") || 0;
      if (lo > 0 && !ai.loiterUntil) ai.loiterUntil = TNOW + lo;
      if (!(ai.loiterUntil > TNOW)) aiWaypoint(h, ai);
      else if (aiK(h, "LOITER_AIM")) aiLoiterLook(h, ai);
    }
    return;
  }
  if (ai.state === "attack") {
    const r = ai.target ? rosterAt[ai.target.slot] : null;
    if (r && r.alive && r.team !== h.team) ai.target.pos = v3(r.pos.x, r.pos.y, r.pos.z);
    const d = ai.target ? dist2(h.pos, ai.target.pos) : 0;
    // (overhaul 4) single rockets: the run ends after STRAFE_ROCKETS of them, or once a loaded barrage is all gone
    const brgRun = (ai.brgAt || 0) > 0, fired = brgRun ? ai.brgAt - (h.brg || 0) : ai.rocketsAt - h.rockets;
    const done = brgRun ? !(h.brg > 0) : fired >= (A.STRAFE_ROCKETS || 2 * (A.STRAFE_PAIRS || 1));
    if (hurtNow || ai.release || !ai.target || !r || !r.alive || done || d < aiK(h, "STRAFE_FIRE_MIN") * 0.8 || TNOW - ai.attackAt > 25) {
      ai.state = hurtNow || ai.release ? "rtb" : "patrol"; ai.target = null; ai.nextStrafe = TNOW + A.STRAFE_COOLDOWN; aiWaypoint(h, ai);
      if (fired > 0) stats.aiStrafes++;
      return;
    }
    ai.goal = v3(ai.target.pos.x, ai.target.pos.y, ai.target.pos.z);
    return;
  }
  if (ai.state === "rtb") {
    ai.goal = v3(h.pad.pos.x, h.pad.pos.y, h.pad.pos.z); ai.land = false;
    if (padD < 90 && h.speed < 120) ai.state = "land";
    return;
  }
  if (ai.state === "land") {
    ai.goal = v3(h.pad.pos.x, h.pad.pos.y, h.pad.pos.z); ai.land = true;
    if (padD > 260) { ai.state = "rtb"; ai.land = false; }
    if (h.landed) { ai.state = "pad"; ai.since = TNOW; ai.land = false; stats.aiLandings++; }
  }
}
// every tick: the stick positions that take the helicopter toward ai.goal (the same inputs a human pilot has)
function tickAIPilot(h, dt) {
  const A = CONFIG.AI, H = CONFIG.HELI, ai = h.ai;
  const bot = players.get(h.seats[0].slot);
  if (!bot || !bot.bot || bot.aiRole !== "pilot") { h.ai = null; return; }
  if (h.state !== "parked" && h.state !== "flying") return;
  if (TNOW >= ai.think) { ai.think = TNOW + 0.25; aiPilotThink(h, ai); if (!h.ai) return; }
  // on the pad the rotor keeps turning (a hot turn-round: no spool-down and spool-up every sortie) while the pad works on the airframe;
  // it spools down only when the pilot is about to hand over or quit
  if (ai.state === "pad") { if (!ai.release) h.inp = { fwd: 0, side: 0, coll: 0, yaw: h.yaw, fire: false, aim: null, spread: 0 }; return; }
  const inp = { fwd: 0, side: 0, coll: 0, yaw: h.yaw, fire: false, aim: null, spread: A.ROCKET_SPREAD };
  if (ai.state === "takeoff") { inp.coll = 1; h.inp = inp; return; }
  const dx = ai.goal.x - h.pos.x, dy = ai.goal.y - h.pos.y, d = Math.hypot(dx, dy) || 1e-6;
  const attack = ai.state === "attack" && !!ai.target;
  // speed toward the goal, slowing in; an attack run holds off at firing distance
  let sp = Math.min(H.V_FWD * A.CRUISE_SPEED, d * 0.6);
  if (attack) sp = d > aiK(h, "STRAFE_FIRE_MAX") * 0.8 ? H.V_FWD * A.CRUISE_SPEED : H.V_FWD * 0.25;
  const vx = dx / d * sp, vy = dy / d * sp, cy = Math.cos(h.yaw * D2R), sy = Math.sin(h.yaw * D2R);
  inp.fwd = clampN((vx * cy + vy * sy) / H.V_FWD, -1, 1);
  inp.side = clampN((vx * sy - vy * cy) / H.V_SIDE, -1, 1);
  if (d > 250) inp.yaw = Math.atan2(dy, dx) * R2D; else if (ai.land || ai.state === "rtb") inp.yaw = h.pad.yaw;
  if (ai.state === "patrol" && ai.loiterUntil > TNOW && ai.look) inp.yaw = Math.atan2(ai.look.y - h.pos.y, ai.look.x - h.pos.x) * R2D;
  // height: over the ground guessed ahead (and the real ground below), down the last metres over the pad
  const la = A.LOOKAHEAD;
  const rm = Math.max(260, (h.M.ROTOR_R || 0) + 80);        // (overhaul 6 outcrop balance) a rock's top counts out to the rotor tips
  let floor = Math.max(h.gz, approxGround(h.pos.x, h.pos.y, rm), approxGround(h.pos.x + h.vel.x * la * 0.5, h.pos.y + h.vel.y * la * 0.5, rm), approxGround(h.pos.x + h.vel.x * la, h.pos.y + h.vel.y * la, rm));
  let wantZ = floor + (attack ? aiK(h, "STRAFE_ALT") : aiK(h, "CRUISE"));
  if (ai.state === "rtb" && d < 500) wantZ = Math.max(h.gz, h.pad.pos.z) + 200;
  if (ai.land) inp.coll = d < 110 && h.speed < 110 ? -0.6 : clampN((h.pad.pos.z + 160 - h.pos.z) / 150, -0.6, 0.6);
  else inp.coll = clampN((wantZ - h.pos.z) / 150, -0.7, 1);
  // something solid ahead that the guess missed (trees, a tower): climb and slow
  if ((h.tick & 7) === 0 && h.speed > 80) {
    const c = v3(h.pos.x, h.pos.y, h.pos.z + H.BODY_UP), dir = vnorm(v3(h.vel.x, h.vel.y, 0));
    let tr; try { tr = Instance.TraceLine({ start: c, end: vadd(c, dir, h.speed * 2 + 300), ignoreEntity: hitIgnore, ignorePlayers: true }); } catch (e) {}
    if (tr && tr.didHit) ai.blocked = TNOW + 1.2;
  }
  if (TNOW < ai.blocked && !ai.land) { inp.coll = 1; inp.fwd *= 0.15; inp.side *= 0.15; }
  else if (!ai.land && h.pos.z < floor + 120) { inp.fwd *= 0.3; inp.side *= 0.3; }
  if (attack) {
    const t = ai.target.pos;
    inp.yaw = Math.atan2(t.y - h.pos.y, t.x - h.pos.x) * R2D;
    if (TNOW >= ai.reactAt && d < aiK(h, "STRAFE_FIRE_MAX") && d > aiK(h, "STRAFE_FIRE_MIN") && Math.abs(wrap180(inp.yaw - h.yaw)) < A.AIM_YAW && !h.landed) {
      inp.fire = true;
      inp.aim = vnorm(vsub(v3(t.x, t.y, t.z + 30), heliCentre(h)));
    }
  }
  // (fix pass 2) PILOT_GUN (per airframe, 04_cfg_heli2.js: the Apache): the AI pilot fires his own gun (pilotGun: the Apache's chin gun
  // while its gunner seat is empty) at what an AI gunner would pick inside its arc, with the AI gunner's reaction, bursts and spread.
  // The Mi-8TV's 7-degree A-12.7 nose gun was left out in fix pass 2 (bots-only T 65 -> 79 % then); S5 round 2 turned it on
  // (04_cfg_heli2.js hip_gun.AI.PILOT_GUN: the bots set had come to lean CT, 45 % -> 50 % with it)
  if (aiK(h, "PILOT_GUN") && !h.landed) {
    const pg = pilotGun(h);
    if (pg) {
      const G = pg.G, g = ai.pg || (ai.pg = { tgt: null, since: 0, next: 0 }), muzzle = local(heliOrigin(h), h.B, G.muzzle);
      const a = aiGunner(g, muzzle, h.yaw + (G.yaw || 0), G.cone, G.up, G.down, h.team);
      if (a.firing && g.tgt) {
        const t = g.tgt.pos, s = A.GUN_SPREAD * dist3(muzzle, t);
        inp.gun = true; inp.gunAt = v3(t.x + gauss() * s, t.y + gauss() * s, t.z + gauss() * s);
        stats.aiPilotGunTicks = (stats.aiPilotGunTicks || 0) + 1;
      }
    }
  }
  h.inp = inp;
}

// ------------------------------------------------------------------ AI battery crew: one bot runs a gun, slowly
function aiCrewTarget(g) {
  const A = CONFIG.AI, team = g.team;
  let m = null;
  for (const q of missions[team]) if (!q.shot && !q.streak && TNOW - q.at > 2 && (!m || q.at < m.at)) m = q;     // (a streak salvo fires itself)
  if (m) return { x: m.x, y: m.y, z: m.z, id: m.id };
  // enemies bunched near a flag: marked where they are now, the shell lands later
  let best = null, bn = A.CLUSTER_MIN - 1;
  for (const r of roster) {
    if (!r.alive || r.team === team || r.team < 2 || r.seated || !r.p.deployed || TNOW - r.p.deployedAt < A.MARK_AGE) continue;
    let nearFlag = false; for (const f of flags) if (dist2(f.pos, r.pos) < A.CLUSTER_FLAG) { nearFlag = true; break; }
    if (!nearFlag) continue;
    let n = 0; for (const o of roster) if (o.alive && o.team === r.team && !o.seated && o.p.deployed && dist2(o.pos, r.pos) < A.CLUSTER_RADIUS) n++;
    if (n > bn) { bn = n; best = r; }
  }
  if (best) return { x: best.pos.x, y: best.pos.y, z: best.pos.z, id: -1 };
  const fl = flashes[team].filter((f) => TNOW >= f.from);
  if (fl.length && Math.random() < 0.35) { const f = pick(fl); return { x: f.x, y: f.y, z: f.z, id: -1 }; }
  return null;
}
function tickAICrew(g) {
  const A = CONFIG.AI, ai = g.ai;
  if (!ai || TNOW < ai.at || gunDisabled(g)) return;
  // overhaul 4: the same loop as a soldier at the sight. The gun loads itself while the crewman is on it (40_arty manned());
  // he lays it on a mark and fires once laid and loaded (the T launcher with at least AI_RAIL rockets on the rail)
  let botSlot = -1;
  for (const s of g.crew) { const q = players.get(s); if (q && q.bot && q.aiRole === "crew") botSlot = s; }
  if (g.aimer >= 0) { g.extraSigma = 0; return; }                // a soldier at the sight runs it, with his own aim
  g.extraSigma = A.CREW_EXTRA_SIGMA;
  const r = botSlot >= 0 ? rosterAt[botSlot] : null;
  if (!r || !r.alive || !r.p.deployed) { ai.at = TNOW + 1; return; }
  if (ai.state !== "fire") {
    const t = aiCrewTarget(g);
    if (!t) { ai.at = TNOW + A.CREW_THINK; return; }
    if (g.team !== T) g.pick = "he";
    setTarget(g, t, t.id);
    ai.state = "fire"; ai.since = TNOW; ai.at = Math.max(TNOW + 0.5, g.layEnd + 0.3);
    return;
  }
  const rail = g.team === T ? Math.min(CONFIG.ARTY.MAX_LOAD[T], A.CREW_RAIL || 2) : 1;
  if (g.loaded.length >= rail && !fireBlock(g)) { fireGun(g, botSlot); stats.aiShots++; ai.state = "idle"; ai.at = TNOW + A.CREW_THINK + Math.random() * 3; return; }
  if (TNOW - ai.since > 30) { ai.state = "idle"; ai.at = TNOW + A.CREW_THINK; return; }        // a mark that never came good: look again
  ai.at = TNOW + 0.5;
}
