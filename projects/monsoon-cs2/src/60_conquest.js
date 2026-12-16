// ------------------------------------------------------------------ 60_conquest: flags, tickets, bleed, round phases, round end (DESIGN 3.4)
// Overhaul 1 (Day of Defeat flow): a round is prep (flags locked, everyone held in the briefing room, "ROUND n") -> battle ("ASSAULT
// BEGINS", the side bugles) -> end (the win screen with the round's stats, inside CONQUEST.END_DELAY). Flags follow DoD rules: a per-flag
// number of attackers needed (CONFIG.GAME.FLAGS), more attackers fill faster up to CAPTURE_MAX, and each flag exposes its state
// (idle / capturing / blocked / contested / reverting) for the objective strip. Captures and losses are team-relative announcements.
const flags = [];
const game = { tickets: { 2: 0, 3: 0 }, bleed: { 2: 0, 3: 0 }, bleeding: { 2: false, 3: false }, held: { 2: 0, 3: 0 }, start: 0, over: false, overAt: 0, winner: 0,
               reason: 0, fallback: 0, flagAt: 0, rounds: 0, low: { 2: 0, 3: 0 },
               // overhaul 1: phase 'prep' | 'battle' | 'end' and when it ends (prep), the round number, the match score (GameRules when it
               // answers), the side's next reinforcement wave, one-shot warnings, the win screen's data
               phase: "prep", phaseEnd: 0, round: 0, score: { 2: 0, 3: 0 }, wave: { 2: 0, 3: 0 }, warned: { final: false, 2: false, 3: false },
               bleedWas: { 2: false, 3: false }, end: null, endDrawAt: 0, capChatAt: -99, why: "" };
function flagRule(id) { const r = (CONFIG.GAME.FLAGS || {})[id] || {}; return { need: Math.max(1, r.need | 0 || 1), time: r.time > 0 ? r.time : 1 }; }
function loadFlags() {
  flags.length = 0;
  for (const f of LAYOUT.flags) {
    // the capture circle is centred on the flag's marker; without it on the pole (what a player walks to), the layout point last
    const e = need("mv_flag_" + f.id), pole = need("mv_flagpole_" + f.id);
    let pos = v3(f.x, f.y, f.z), from = "layout";
    try { if (e) { pos = e.GetAbsOrigin(); from = "mv_flag_" + f.id; } else if (pole) { pos = pole.GetAbsOrigin(); from = "pole"; } } catch (err) {}
    const R = flagRule(f.id);
    // n = men counted in the circle per side; att = attackers counted for the capture; need / time = the flag's rule; state for the HUD
    flags.push({ id: f.id, name: f.name, pos, r: f.r || 350, owner: 0, prog: 0, capTeam: 0, n: { 2: 0, 3: 0 }, contested: false, underAt: -99, changes: 0,
                 need: R.need, time: R.time, att: 0, state: "idle", pole, pose: -1, poseF: 0, skin: -1, seen: false });
    log("flag " + f.id.toUpperCase() + " at " + Math.round(pos.x) + " " + Math.round(pos.y) + " " + Math.round(pos.z) + " (" + from + "), radius " + (f.r || 350) + ", needs " + R.need);
  }
  for (const f of flags) drawPole(f, true);
  loadAid();
}
// ------------------------------------------------------------------ aid stations (overhaul 2, playtest feedback 7; CONFIG.AID in 05_cfg_game2.js)
// One per flag, for the side holding it: a medi-shot every AID.COOLDOWN s per player, one free for each capturer, pilots deploy with one.
// Where: LAYOUT.aid[letter].pos (the world-geo export of the mv_aid_<letter> prop, contract), else the flag's arms rack. (The entity is
// not looked up by name: its position is in the export, and a station must never depend on one more name lookup.)
function aidItem() { return (CONFIG.AID && CONFIG.AID.ITEM) || "weapon_healthshot"; }
function loadAid() {
  const A = CONFIG.AID; if (!A || !A.ON) return;
  const L = LAYOUT.aid || {};
  let n = 0;
  for (const f of flags) {
    let pos, from = "";
    const a = L[f.id];
    let prompt = null;
    if (a && Array.isArray(a.pos) && a.pos.length >= 3 && a.pos.every(Number.isFinite)) { pos = v3(a.pos[0], a.pos[1], a.pos[2]); from = "layout"; }
    // (integration pass: world-geo also exports the spot a player stands on, facing the crate, 80 u off its centre: either counts)
    if (pos && a && Array.isArray(a.prompt) && a.prompt.length >= 3 && a.prompt.every(Number.isFinite)) prompt = v3(a.prompt[0], a.prompt[1], a.prompt[2]);
    if (!pos && A.FALLBACK_RACK) { const e = ent("mv_kit_" + f.id); if (e) { try { pos = e.GetAbsOrigin(); from = "rack"; } catch (err) {} } }
    f.aid = pos && finiteV(pos) ? { pos, from, prompt } : null;
    if (f.aid) n++; else log("aid station " + f.id.toUpperCase() + ": no LAYOUT.aid entry and no rack: none at this flag");
  }
  log("aid stations: " + n + "/" + flags.length + " (" + flags.map((f) => f.id + ":" + (f.aid ? f.aid.from : "-")).join(" ") + ")");
}
function aidHeld(pawn) { try { return !!pawn.FindWeapon(aidItem()); } catch (e) { return false; } }
function aidLeft(p) { return Math.max(0, CONFIG.AID.COOLDOWN - (TNOW - (p.aidAt === undefined ? -999 : p.aidAt))); }
// the station of a flag p's side holds within reach of pos, or null
function aidNear(p, pos) {
  const A = CONFIG.AID; if (!A || !A.ON || !pos) return null;
  const at = (q) => !!q && Math.abs(pos.z - q.z) <= A.Z && dist2(pos, q) <= A.RADIUS;
  for (const f of flags) if (f.aid && f.owner === p.team && (at(f.aid.pos) || at(f.aid.prompt))) return f;
  return null;
}
// a medi-shot into p's hands (not a second one: CS2 would stack it). why: "station" starts the cooldown; "capture" and "pilot" do not
function giveAid(p, pawn, why) {
  if (!pawn || aidHeld(pawn)) return false;
  give(pawn, aidItem(), false);
  if (!aidHeld(pawn)) return false;
  if (why === "station") p.aidAt = TNOW;
  stats.aidGiven = (stats.aidGiven || 0) + 1; const by = stats.aidBy || (stats.aidBy = {}); by[why] = (by[why] || 0) + 1;
  return true;
}
// a human on foot (infantry or a pilot out of his helicopter) at a station takes a medi-shot by walking up to it (no key: the station
// may stand at the flag's arms rack, whose E cycles the kits; E or F there would fight the rack and the armory). Returns the prompt
// ("" = none: nothing near, or a rack in reach, which keeps the prompt line)
function tickAid(p, pawn, pos, pressed, rackNear) {
  const A = CONFIG.AID; if (!A || !A.ON) return "";
  const f = aidNear(p, pos);
  if (!f) return "";
  if (aidHeld(pawn)) return rackNear ? "" : "AID STATION: you carry a medi-shot";
  const left = aidLeft(p);
  if (left > 0) return rackNear ? "" : "AID STATION: next medi-shot in " + Math.ceil(left) + " s";
  if (giveAid(p, pawn, "station")) toast(p, "MEDI-SHOT from the " + f.id.toUpperCase() + " aid station: select it, MOUSE1 heals (next in " + A.COOLDOWN + " s)", 4);
  return "";
}
// the AID indicator (hud track aidState, when the build has it): seconds to the next medi-shot, 0 = ready. Sent on a change only.
// (fix pass) -1 hides the pill: the player already carries a medi-shot (a station refuses a second), or his side holds no flag with a station
function drawAid(p, pawn) {
  if (p.bot || !CONFIG.AID || !CONFIG.AID.ON) return;
  let s = Math.ceil(aidLeft(p));
  if ((pawn && aidHeld(pawn)) || !flags.some((f) => f.aid && f.owner === p.team)) s = -1;
  if (p.aidShown === s) return;
  p.aidShown = s;
  uiAid(p, s);
}
// bots: CS2 bots are not walked to the crate, so a hurt bot standing in a flag circle his side holds (with a station) is healed there
function botAid(p, pawn) {
  const A = CONFIG.AID; if (!A || !A.ON || !p.here || TNOW < (p.aidBotAt || 0)) return;
  p.aidBotAt = TNOW + A.BOT_EVERY;
  const f = flagById(p.here);
  if (!f || !f.aid || f.owner !== p.team || aidLeft(p) > 0) return;
  let hp = 100, max = 100; try { hp = pawn.GetHealth(); max = pawn.GetMaxHealth() || 100; } catch (e) {}
  if (!(hp > 0) || hp >= A.BOT_HP) return;
  try { pawn.SetHealth(Math.round(Math.min(max, hp + A.BOT_HEAL))); } catch (e) { return; }
  p.aidAt = TNOW; stats.aidBot = (stats.aidBot || 0) + 1;
}
// the flag on its pole: which team's cloth, and how high (pose 0 = at the foot, POSES-1 = at the top). The owner's flag comes down over
// the first half of an enemy capture and the taker's goes up over the second, so it reaches the top in the taker's colour at the flip;
// a neutral flag hangs at the foot in white until someone raises theirs. The cloth travels at most POSE_RATE poses a second.
function poleTarget(f) {
  const top = CONFIG.CONQUEST.POSES - 1, p = clampN(f.prog, 0, 1);
  if (!f.owner) return { skin: f.capTeam && p > 0 ? f.capTeam : 0, pose: Math.round(top * p) };
  if (!f.capTeam || f.capTeam === f.owner || p <= 0) return { skin: f.owner, pose: top };
  if (CONFIG.CONQUEST.NEUTRAL_FIRST) return { skin: f.owner, pose: Math.round(top * (1 - p)) };
  return p < 0.5 ? { skin: f.owner, pose: Math.round(top * (1 - 2 * p)) } : { skin: f.capTeam, pose: Math.round(top * (2 * p - 1)) };
}
function drawPole(f, snap, dt) {
  const C = CONFIG.CONQUEST, want = poleTarget(f);
  if (snap || f.pose < 0) f.poseF = want.pose;
  else {
    const step = C.POSE_RATE * (dt || C.TICK);
    // a colour change happens at the foot of the pole: the old cloth goes all the way down first
    const goal = want.skin !== f.skin && f.skin >= 0 ? 0 : want.pose;
    f.poseF += clampN(goal - f.poseF, -step, step);
  }
  let skin = f.skin;
  if (snap || f.skin < 0 || (want.skin !== f.skin && f.poseF <= 0.01)) skin = want.skin;
  const pose = Math.round(f.poseF);
  if (skin !== f.skin) { f.skin = skin; fire("mv_flagpole_" + f.id, "Skin", skin === T ? 1 : skin === CT ? 2 : 0); }
  if (pose !== f.pose) {
    f.pose = pose;
    const nm = "flag_" + (pose < 10 ? "0" : "") + pose;
    fire("mv_flagpole_" + f.id, C.POSE_ANIM, nm);
    fire("mv_flagpole_" + f.id, C.POSE_IDLE, nm);           // the prop returns to this pose whatever else plays
  }
}
function flagById(id) { for (const f of flags) if (f.id === id) return f; return undefined; }
// the match score: CS2's own team score when the API answers, else the script's count of rounds won since the map started
function teamScore(team) { let n; try { n = GameRules.GetTeamScore(team); } catch (e) {} return Number.isFinite(n) ? /** @type {number} */ (n) : game.score[team]; }
function scoreLine() { return TEAM_NAME[T] + " " + teamScore(T) + "  :  " + TEAM_NAME[CT] + " " + teamScore(CT); }
function heldLine() { return TEAM_NAME[T] + " " + countHeld(T) + "  :  " + TEAM_NAME[CT] + " " + countHeld(CT) + " FLAGS"; }
// every human of a side (0 = those on no side) gets the same announcement
function announceTeam(team, title, sub, kind, secs) { for (const q of players.values()) if (!q.bot && (q.team || 0) === team) uiAnnounce(q, title, sub, kind, secs); }
function startGame() {
  const C = CONFIG.CONQUEST, G = CONFIG.GAME;
  game.tickets[T] = C.TICKETS; game.tickets[CT] = C.TICKETS; game.bleed[T] = 0; game.bleed[CT] = 0; game.bleeding[T] = false; game.bleeding[CT] = false;
  game.over = false; game.overAt = 0; game.winner = 0; game.fallback = 0; game.flagAt = 0; game.low[T] = 0; game.low[CT] = 0;
  // prep: the clock (game.start) starts when the battle does
  const prep = game.rounds === 0 && Number.isFinite(G.PREP_FIRST) ? G.PREP_FIRST : G.PREP_SECONDS;
  game.round = game.rounds + 1; game.phase = "prep"; game.phaseEnd = TNOW + prep; game.start = game.phaseEnd;
  game.wave[T] = 0; game.wave[CT] = 0; game.warned = { final: false, 2: false, 3: false }; game.bleedWas = { 2: false, 3: false };
  game.end = null; game.endDrawAt = 0; game.capChatAt = -99; game.why = "";
  feedLines.length = 0;
  Console.ServerCommand("mp_ignore_round_win_conditions 1");
  try { GameRules.SetRoundRemainingTime(C.ROUND_SECONDS + prep + 15); } catch (e) {}
  uiAnnounce(null, "ROUND " + game.round, scoreLine(), "round", prep);
  sting("mv.round_prep");
}
// prep -> battle: the shared moment. Everyone waiting for the round deploys at once (their deployAt is the end of prep).
function beginBattle() {
  game.phase = "battle"; game.phaseEnd = 0; game.start = TNOW;
  for (const q of players.values()) {
    if (q.bot) continue;
    const t = q.team === T || q.team === CT ? q.team : 0;
    uiAnnounce(q, "ASSAULT BEGINS", t ? "Take and hold 3 of the 5 flags: " + TEAM_NAME[otherTeam(t)] + " bleeds tickets" : "Take and hold 3 of the 5 flags", "round", 5);
  }
  // the two calls one after the other, not on top of each other (fix pass 16 Dec: the emitters are heard map-wide by everyone and the US
  // bugle and the PAVN horn are in different keys); the side that called first alternates each round
  const gap = CONFIG.GAME.GO_GAP || 0, usFirst = game.round % 2 === 1;
  sting(usFirst ? "mv.round_go_us" : "mv.round_go_pavn"); sting(usFirst ? "mv.round_go_pavn" : "mv.round_go_us", gap);
  log("round " + game.round + ": the assault begins");
}
function tickPhase() {
  if (game.phase === "prep" && !game.over && TNOW >= game.phaseEnd) beginBattle();
  tickWaves();
}
// ------------------------------------------------------------------ wave reinforcements (DoD): the dead of a side deploy together
function wavePeriod(team) {
  const W = CONFIG.GAME.WAVE;
  let alive = 0; for (const r of roster) if (r.team === team && r.alive && r.p.deployed) alive++;
  let s = Math.min(W.CAP, W.BASE + W.PER * alive);
  if (countHeld(team) >= W.HOLD_FLAGS) s -= W.HOLD_BONUS;
  return Math.max(W.MIN, s);
}
function tickWaves() {
  if (!CONFIG.GAME.WAVE.ON) return;
  for (const team of TEAMS) {
    if (game.wave[team] && TNOW < game.wave[team]) continue;
    game.wave[team] = TNOW + wavePeriod(team);
    // the men still waiting are put on the first real wave at or after their earliest time (the period moves with the head count, so
    // a projection made at their death is corrected at every wave); a man due now deploys this tick (fix pass 16 Dec)
    for (const q of players.values()) {
      if (q.team !== team || q.deployed || !(q.waveFrom > 0) || !(q.deployAt > TNOW)) continue;
      q.deployAt = waveDeploy(team, q.waveFrom);
    }
  }
}
// when a player of this side who can deploy at `earliest` (death + LOBBY_RESPAWN) goes: the first wave at or after it (the next wave,
// then whole periods after it), never before the battle. Fix pass 16 Dec: it was max(earliest, next wave), so with a 4-10 s period and
// LOBBY_RESPAWN 5 most men deployed alone at death + 5 instead of with a wave.
function waveDeploy(team, earliest) {
  let at = earliest;
  const w = game.wave[team];
  if (CONFIG.GAME.WAVE.ON && (team === T || team === CT) && w) {
    const P = Math.max(1, wavePeriod(team));
    at = earliest <= w ? w : w + Math.ceil((earliest - w) / P - 1e-9) * P;
  }
  if (game.phase === "prep" && !game.over) at = Math.max(at, game.phaseEnd);
  return at;
}
// team = the side that filled the bar. With CONQUEST.NEUTRAL_FIRST an enemy flag only goes neutral and has to be filled again.
function captureFlag(f, team) {
  const prev = f.owner, nm = f.name.toUpperCase(), label = f.id.toUpperCase() + " " + nm;
  const to = prev && prev !== team && CONFIG.CONQUEST.NEUTRAL_FIRST ? 0 : team;
  f.owner = to; f.prog = 0; f.capTeam = 0; f.changes++; f.state = "idle";
  fire("mv_flag_snd_" + f.id, "StartSound");                 // optional entity (not in CONTRACT): mv.capture at the pole
  sting(to ? (team === T ? "mv.cap_pavn" : "mv.cap_us") : "mv.flag_lost");
  const held = heldLine(), tag = tagOf(team);
  // team-relative announcements: the takers, the side that lost it, the side that watched a neutral flag go, and spectators
  for (const q of players.values()) {
    if (q.bot) continue;
    if (q.team === team) uiAnnounce(q, nm + (to ? " CAPTURED" : " NEUTRALISED"), held, "cap_" + tag);
    else if (prev && q.team === prev) uiAnnounce(q, nm + " LOST", TEAM_NAME[team] + (to ? " took the " : " neutralised the ") + f.name.toLowerCase() + "   " + held, "lost_" + tagOf(prev));
    else if (q.team === T || q.team === CT) uiAnnounce(q, TEAM_NAME[team] + " TOOK " + nm, held, "warn");
    else uiAnnounce(q, TEAM_NAME[team] + " TOOK " + nm, held, "cap_" + tag);
  }
  const line = "[mv] " + TEAM_NAME[team] + (to ? " took " : " neutralised ") + label + "   (" + TEAM_NAME[T] + " " + countHeld(T) + " / " + TEAM_NAME[CT] + " " + countHeld(CT) + " flags)";
  if (CONFIG.CHAT.CAPTURES) sayLater(line); else captureChatFallback(line);
  stats.captures++; stats.capturesBy[f.id] = (stats.capturesBy[f.id] || 0) + 1;
  if (to) { feed(team, "We took " + label, "good", true); feed(otherTeam(team), prev ? "We lost " + label : "The enemy took " + label, "bad", true); }
  else { feed(team, label + " neutralised", "good", true); feed(prev, "We lost " + label, "bad", true); }
  for (const p of players.values()) {
    if (p.team !== team || p.here !== f.id) continue;
    if (!p.bot) p.merit++;
    p.caps++; reqEarn(p, CONFIG.REQ.CAPTURE, "capture");
    // a medi-shot for each capturer (overhaul 2): the flag's aid station is theirs now
    if (to && CONFIG.AID && CONFIG.AID.ON && CONFIG.AID.CAPTURE) { const pw = pawnOf(p.slot); let up = false; try { up = !!pw && pw.IsAlive(); } catch (e) {} if (up && giveAid(p, pw, "capture") && !p.bot) toast(p, "MEDI-SHOT for the capture", 3); }
  }
  log(TEAM_NAME[team] + (to ? " took " : " neutralised ") + label);
}
// a capture line in chat only for humans whose HUD is not up (it would not show the announcement), and not more than every GAP s
function captureChatFallback(line) {
  if (TNOW - game.capChatAt < CONFIG.GAME.CAPTURE_FALLBACK_GAP) return;
  for (const q of players.values()) if (!q.bot && q.team && !hudReady(q)) { game.capChatAt = TNOW; sayLater(line); return; }
}
// a kill near a flag the killer's side owns (either man inside DEFEND_RADIUS) is a defence: credit for the win screen and REQ
function flagDefence(a, apos, vpos) {
  if (!a || !(a.team === T || a.team === CT) || game.phase !== "battle") return false;
  const R = CONFIG.GAME.DEFEND_RADIUS;
  for (const f of flags) {
    if (f.owner !== a.team) continue;
    if ((apos && dist2(apos, f.pos) < R) || (vpos && dist2(vpos, f.pos) < R)) {
      a.defs++; reqEarn(a, CONFIG.GAME.DEFEND_REQ, "defend"); stats.defends++;
      if (!a.bot) toast(a, "Defended " + f.id.toUpperCase() + " " + f.name.toUpperCase(), 2);
      return true;
    }
  }
  return false;
}
// the men a flag needs from this side: its rule, or 1 while the side is small (CONFIG.GAME.NEED_FULL)
function flagNeed(f, team) {
  if (f.need <= 1) return 1;
  let n = 0; for (const r of roster) if (r.team === team && r.p.role === "infantry" && !r.p.afk) n++;
  return n < CONFIG.GAME.NEED_FULL ? 1 : f.need;
}
function countHeld(team) { let n = 0; for (const q of flags) if (q.owner === team) n++; return n; }
function tickFlags(dt) {
  const C = CONFIG.CONQUEST;
  for (const f of flags) { f.n[T] = 0; f.n[CT] = 0; }
  for (const r of roster) {
    r.p.hereWas = r.p.here; r.p.here = "";
    if (!r.alive || r.seated || !r.p.deployed || r.p.afk || (r.team !== T && r.team !== CT)) continue;
    for (const f of flags) {
      if (Math.abs(r.pos.z - f.pos.z) > C.CAP_HEIGHT || dist2(r.pos, f.pos) > f.r) continue;
      f.n[r.team]++; r.p.here = f.id;
      // fix pass 16 Dec: the stake ring has gaps (C 5 stakes, D 2: platforms and slopes), so stepping into a circle is said once,
      // on entry (the strip's ring lights too): IN THE ZONE, and the rule for his side
      if (!r.bot && r.p.hereWas !== f.id && game.phase === "battle" && !game.over && TNOW - (r.p.zoneToastAt || -99) > 6) {
        r.p.zoneToastAt = TNOW; stats.zoneToasts = (stats.zoneToasts || 0) + 1;
        const nd = flagNeed(f, r.team);
        toast(r.p, "IN THE ZONE: " + f.id.toUpperCase() + " " + f.name.toUpperCase() + (f.owner === r.team ? "" : nd > 1 ? "  (" + nd + " men take it)" : ""), 2);
      }
      if (!f.seen && !r.bot) { f.seen = true; log("flag " + f.id.toUpperCase() + ": first human in the circle (slot " + r.slot + ", " + Math.round(dist2(r.pos, f.pos)) + " u from the pole)"); }
      break;
    }
  }
  // flags are locked outside the battle (prep, the win screen)
  if (game.over || game.phase !== "battle") { for (const f of flags) { f.contested = false; f.att = 0; f.state = "idle"; drawPole(f, false, dt); } return; }
  for (const f of flags) {
    const nT = f.n[T], nC = f.n[CT];
    f.contested = nT > 0 && nC > 0;
    if (f.contested) {                                       // frozen: a defender blocks an owned flag; both sides on a neutral one contest it
      f.state = f.owner ? "blocked" : "contested"; f.att = f.owner ? f.n[otherTeam(f.owner)] : Math.max(nT, nC);
      continue;
    }
    const team = nT > 0 ? T : nC > 0 ? CT : 0, men = Math.max(nT, nC), cnt = Math.min(C.CAPTURE_MAX, men);
    if (team && f.owner !== team) {
      f.att = men;
      if (men < flagNeed(f, team)) { f.state = "blocked"; continue; }   // not enough men to move the bar ("1/2" on the strip); it holds
      const rate = cnt * dt / (C.CAPTURE_SECONDS * f.time);
      f.state = "capturing";
      if (f.capTeam && f.capTeam !== team && f.prog > 0) { f.prog -= rate; if (f.prog <= 0) { f.prog = 0; f.capTeam = team; } }
      else {
        f.capTeam = team; f.prog += rate;
        if (f.owner && TNOW - f.underAt > CONFIG.FEED.UNDER_ATTACK) {
          f.underAt = TNOW;
          feed(f.owner, f.id.toUpperCase() + " " + f.name.toUpperCase() + " is under attack", "bad", false);
          announceTeam(f.owner, f.name.toUpperCase() + " UNDER ATTACK", TEAM_NAME[team] + " men at the flag", "warn", 3);
        }
        if (f.prog >= 1) captureFlag(f, team);
      }
    } else {
      f.att = 0;
      if (f.prog > 0) {
        f.state = "reverting";
        f.prog = Math.max(0, f.prog - (team ? 3 : 1) * C.DECAY * dt);
        if (f.prog <= 0) { f.capTeam = 0; f.state = "idle"; }
      } else f.state = "idle";
    }
  }
  for (const f of flags) drawPole(f, false, dt);
}
function loseTicket(team, n) {
  if (game.over || (team !== T && team !== CT) || !(n > 0)) return;
  game.tickets[team] = Math.max(0, game.tickets[team] - n);
  const marks = CONFIG.FEED.TICKETS_LOW;
  while (game.low[team] < marks.length && game.tickets[team] <= marks[game.low[team]]) {
    const m = marks[game.low[team]++];
    if (game.tickets[team] > 0) { feed(team, "We are down to " + m + " tickets", "bad", false); feed(otherTeam(team), "The enemy is down to " + m + " tickets", "good", false); }
  }
  const G = CONFIG.GAME;
  if (!game.warned[team] && game.tickets[team] > 0 && game.tickets[team] <= G.LAST_TICKETS) {
    game.warned[team] = true;
    announceTeam(team, "LAST " + G.LAST_TICKETS + " TICKETS", "Take flags back or lose the valley", "warn", 5);
    announceTeam(otherTeam(team), TEAM_NAME[team] + " IS ON ITS LAST TICKETS", "Hold the flags: finish them", "info", 5);
    sting("mv.last_tickets");
  }
}
function tickTickets(dt) {
  const C = CONFIG.CONQUEST, G = CONFIG.GAME;
  if (game.over) { tickRoundEnd(); return; }
  tickPhase();
  if (game.phase !== "battle") return;
  game.held[T] = 0; game.held[CT] = 0;
  for (const f of flags) if (f.owner) game.held[f.owner]++;
  for (const team of TEAMS) {
    const enemy = otherTeam(team), n = game.held[team];
    game.bleeding[enemy] = n >= C.BLEED_FLAGS;
    if (n < C.BLEED_FLAGS) continue;
    game.bleed[enemy] += (n - (C.BLEED_FLAGS - 1)) * dt / C.BLEED_SECONDS;
    if (game.bleed[enemy] >= 1) { const k = Math.floor(game.bleed[enemy]); game.bleed[enemy] -= k; loseTicket(enemy, k); stats.bleedOn[enemy] += k; }
  }
  // the bleed starting or stopping is news for both sides
  for (const team of TEAMS) {
    if (game.bleeding[team] === game.bleedWas[team]) continue;
    game.bleedWas[team] = game.bleeding[team];
    const holder = otherTeam(team), n = game.held[holder];
    if (game.bleeding[team]) {
      announceTeam(team, "WE ARE BLEEDING TICKETS", TEAM_NAME[holder] + " holds " + n + " flags: take one back", "warn", 4);
      announceTeam(holder, TEAM_NAME[team] + " IS BLEEDING", "We hold " + n + " flags: keep them", "info", 4);
    } else feed(team, "The bleed has stopped", "good", false);
  }
  const left = C.ROUND_SECONDS - (TNOW - game.start);
  if (!game.warned.final && left <= G.FINAL_WARN && left > 0) {
    game.warned.final = true;
    uiAnnounce(null, "FINAL " + Math.round(G.FINAL_WARN / 60) + " MINUTES", TEAM_NAME[T] + " " + game.tickets[T] + "  :  " + TEAM_NAME[CT] + " " + game.tickets[CT] + " TICKETS", "warn", 4);
  }
  if (game.tickets[T] <= 0 || game.tickets[CT] <= 0 || TNOW - game.start >= C.ROUND_SECONDS) endGame();
}
// the win screen's data (drawEnd): who won and why, tickets, flags held, captures per side, the round's top players, the reader's line
function endData(p) {
  const e = game.end;
  const me = p ? { kills: p.rk | 0, caps: p.caps | 0, defs: p.defs | 0, deaths: p.rdeaths | 0, score: playerScore(p) } : null;
  return Object.assign({}, e, { me, team: p ? p.team : 0 });
}
function playerScore(q) { return (q.rk | 0) + 3 * (q.caps | 0) + 2 * (q.defs | 0); }
function endGame() {
  const C = CONFIG.CONQUEST, G = CONFIG.GAME;
  let w = game.tickets[T] > game.tickets[CT] ? T : game.tickets[CT] > game.tickets[T] ? CT : 0;
  if (!w && game.held[T] !== game.held[CT]) w = game.held[T] > game.held[CT] ? T : CT;
  const why = !w ? "draw" : game.tickets[otherTeam(w)] <= 0 ? "tickets" : game.tickets[T] !== game.tickets[CT] ? "time" : "flags";
  game.over = true; game.overAt = TNOW; game.winner = w; game.fallback = 0; game.rounds++; game.phase = "end"; game.phaseEnd = TNOW + C.END_DELAY; game.why = why;
  if (w) game.score[w]++;
  stats.results.push({ secs: Math.round(TNOW - game.start), winner: w, t: game.tickets[T], ct: game.tickets[CT], flags: flags.map((f) => f.changes).join("/") });
  if (stats.results.length > 50) stats.results.shift();
  game.reason = w === T ? CSRoundEndReason.TERRORISTS_WIN : w === CT ? CSRoundEndReason.CTS_WIN : CSRoundEndReason.DRAW;
  const text = w ? TEAM_NAME[w] + " HOLDS THE VALLEY" : "STALEMATE";
  const sub = TEAM_NAME[T] + " " + game.tickets[T] + "  -  " + TEAM_NAME[CT] + " " + game.tickets[CT] + " tickets";
  const caps = { 2: 0, 3: 0 };
  for (const q of players.values()) if (q.team === T || q.team === CT) caps[q.team] += q.caps | 0;
  const top = [...players.values()].filter((q) => q.team === T || q.team === CT).sort((a, b) => playerScore(b) - playerScore(a) || (b.rk | 0) - (a.rk | 0)).slice(0, G.TOP_PLAYERS)
    .map((q) => ({ name: nameOf(q.slot), slot: q.slot, team: q.team, kills: q.rk | 0, caps: q.caps | 0, defs: q.defs | 0, score: playerScore(q) }));
  game.end = { winner: w, why, title: text, sub, round: game.round, secs: Math.round(TNOW - game.start), tickets: { 2: game.tickets[T], 3: game.tickets[CT] },
               flags: { 2: countHeld(T), 3: countHeld(CT) }, caps, top, score: { 2: game.score[T], 3: game.score[CT] } };
  for (const p of players.values()) { if (!p.bot) { p.endShown = false; uiEnd(p, endData(p)); } }
  game.endDrawAt = TNOW + G.END_EVERY;
  sting(w === T ? "mv.win_pavn" : w === CT ? "mv.win_us" : "mv.flag_lost");
  log("round over: " + text + " (" + sub + ", " + why + ")");
  Console.ServerCommand("mp_ignore_round_win_conditions 0");
  try { if (w) GameRules.AddTeamScore(w, 1); } catch (e) {}
  try { GameRules.TerminateRound(game.reason, C.END_DELAY); } catch (e) { log("TerminateRound failed: " + e); }
}
// the win screen stays up (and reaches a player who joined or died meanwhile) until the next round's hudReset
function tickEndScreen() {
  if (!game.over || !game.end || TNOW < game.endDrawAt) return;
  game.endDrawAt = TNOW + CONFIG.GAME.END_EVERY;
  if (TNOW - game.overAt > CONFIG.CONQUEST.END_DELAY + 2) return;
  for (const p of players.values()) if (!p.bot) uiEnd(p, endData(p));
}
// CS2 did not start a new round (warmup, a plugin): ask the map parameters entity, then restart the script's own round
function tickRoundEnd() {
  const C = CONFIG.CONQUEST, dtEnd = TNOW - game.overAt;
  tickEndScreen();
  if (game.fallback === 0 && dtEnd > C.RESTART_FALLBACK) {
    game.fallback = 1;
    log("no new round " + C.RESTART_FALLBACK + " s after TerminateRound: firing FireWinCondition at " + CONFIG.PARAMS);
    fire(CONFIG.PARAMS, "FireWinCondition", game.reason);
    try { GameRules.SetRoundRemainingTime(1); } catch (e) {}
  }
  if (game.fallback === 1 && dtEnd > C.SELF_RESET) {
    game.fallback = 2;
    log("still no new round: the script restarts its own");
    resetRound(true);
  }
}
