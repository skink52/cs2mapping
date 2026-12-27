// 50_roles: roles: crew seats, role choice and requests, loadouts, deploy, uniforms, the streak rifle swap

// ------------------------------------------------------------------ roles
// a crew a bot runs for the script (85_ai): the bot holds seat a, seat b stays empty (a human never shares a tube with a script bot)
function aiCrew(c) { const q = c && c.a >= 0 ? players.get(c.a) : undefined; return !!(q && q.aiRole === "crew"); }
// human: a crew a script bot runs counts as free (the bot gives the seat up when the human takes it); without it, it does not
function seatFree(team, human) {
  for (const c of crews[team]) {
    if (aiCrew(c)) { if (human) return true; continue; }
    if (c.a < 0 || c.b < 0) return true;
  }
  return false;
}
function takeSeat(p, team, human) {
  // fill half-empty crews first so pairs form, then a random empty one; a human last takes over a crew a script bot runs (same tick)
  const list = crews[team];
  let pick = -1;
  for (let k = 0; k < list.length; k++) if (!aiCrew(list[k]) && (list[k].a < 0) !== (list[k].b < 0)) { pick = k; break; }
  if (pick < 0) {
    const empty = []; for (let k = 0; k < list.length; k++) if (list[k].a < 0 && list[k].b < 0) empty.push(k);
    if (empty.length) pick = empty[Math.floor(Math.random() * empty.length)];
  }
  if (pick < 0 && human) { const k = list.findIndex(aiCrew); if (k >= 0 && aiYieldSeat(team, k)) pick = k; }
  if (pick < 0) return false;
  const c = list[pick];
  if (c.a < 0) { c.a = p.slot; p.seat = "a"; } else { c.b = p.slot; p.seat = "b"; }
  p.crew = pick;
  return true;
}
function leaveSeat(p) {
  if (p.crew >= 0 && p.team) {
    const c = crews[p.team] && crews[p.team][p.crew];
    if (c) { if (c.a === p.slot) c.a = -1; if (c.b === p.slot) c.b = -1; }
  }
  p.crew = -1; p.seat = ""; p.carrying = false;
}
function setRole(p, role, team) {
  if (p.role === "mortar" && role !== "mortar") leaveSeat(p);
  if (role === "mortar" && (p.role !== "mortar" || p.crew < 0)) { if (!takeSeat(p, team, !p.bot)) role = "infantry"; }
  if (p.role !== role) p.mortarKills = 0;                        // they count for one life as a crewman
  p.role = role;
  if (role === "air") { p.lives = CONFIG.AIR_LIVES; p.flown++; }
}
function chooseRole(p, pawn, team) {
  if (p.bot || isBot(pawn)) { p.bot = true; aiChooseRole(p, team); return; }
  // a pilot keeps flying while lives last, unless he asked for a ground role (it waits for this respawn, see requestRole)
  if (p.role === "air" && p.lives > 0 && (!p.pref || p.pref === "air")) return;
  if (p.role === "air") {
    if (p.pref === "infantry") setRole(p, "infantry", team);
    else if (p.pref === "mortar") setRole(p, seatFree(team, true) ? "mortar" : "infantry", team);
    else setRole(p, Math.random() < 0.5 && seatFree(team) ? "mortar" : "infantry", team);
    return;
  }
  if (!p.role) {
    if (p.pref === "air" && airFree(team, true)) setRole(p, "air", team);
    else if (p.pref === "mortar" && seatFree(team, true)) setRole(p, "mortar", team);
    else if (p.pref === "infantry") setRole(p, "infantry", team);
    else setRole(p, Math.random() < CONFIG.MORTAR_CHANCE && seatFree(team) ? "mortar" : "infantry", team);
    return;
  }
  if (p.pref === "air" && airFree(team, true)) { setRole(p, "air", team); return; }
  if (p.pref !== "infantry" && p.pref !== "mortar" && airFree(team) &&
      Math.random() < CONFIG.AIR_CHANCE + 0.03 * Math.min(5, p.merit) + (p.flown === 0 ? 0.08 : 0)) { setRole(p, "air", team); p.merit = 0; return; }
  if (p.pref && p.pref !== "air" && p.pref !== p.role && (p.pref !== "mortar" || seatFree(team, true))) { setRole(p, p.pref, team); return; }
  if (!p.pref && Math.random() < CONFIG.ROTATE_CHANCE) {
    if (p.role === "infantry" && seatFree(team)) setRole(p, "mortar", team);
    else if (p.role === "mortar") setRole(p, "infantry", team);
  }
}

// aircraft: posted on respawn (chooseRole) or by !air; nobody is pulled out of the fight mid-life. human: a human who ASKED (a preference
// or !air) counts the aircraft script bots fly, or are about to fly, as free: one is handed over when he deploys (startFlight ->
// aiYieldAircraft). A random posting (human false) never takes an aircraft from a bot.
function airFree(team, human) {
  if (!CONFIG.AIR_ENABLED) return false;
  let n = 0, ai = 0;
  for (const q of players.values()) if (q.team === team && q.role === "air") { if (q.aiRole === "pilot") ai++; else n++; }
  const free = !points || (points.aircraft[team] || []).some(a => live(a.ent) && a.pilot < 0);
  if (human) return n < CONFIG.AIR_SLOTS && (ai > 0 || (n + ai < CONFIG.AIR_SLOTS && free));
  return n + ai < CONFIG.AIR_SLOTS && free;
}
// chat role request (the chat command has already made it the preference): in the briefing room it changes the role now if it is
// open. Out in the field riflemen and mortar crews change places at once, in the same life (skink52, 1 Dec 2026: swapGround below);
// to or from the air it waits for the next deploy (death only).
function requestRole(p, role, pawn) {
  const team = p.team;
  if (p.role === role) return;
  if (p.deployed) {
    if (role !== "air" && p.role !== "air" && !p.bot) swapGround(p, pawn, role);
    else { stats.deferred++; toast(p, role === "air" ? "Pilot after next death" : "Back to the line after next death", 4); }
    return;
  }
  const open = role === "air" ? airFree(team, true) : role === "mortar" ? seatFree(team, true) : true;
  if (!open) { toast(p, role === "air" ? "No aircraft free. You're next" : "Mortars full. You're next", 4); return; }
  setRole(p, role, team);
}
// rifleman <-> mortar crew without dying. The move between the lines is a teleport, so it must not be a way out of a fight or a resupply:
// not within ROLE_SWAP.COMBAT s of an enemy's hit or of hitting an enemy, at most every ROLE_SWAP.COOLDOWN s, health and wounds kept,
// no new armour, and the rifle comes back with the rounds it was left with (p.ammo). The streak weapon stays earned (same life).
function swapGround(p, pawn, role) {
  if (!pawn || p.air) { stats.deferred++; return; }
  const t = now(), S = CONFIG.ROLE_SWAP;
  if (t - p.lastFight < S.COMBAT) { stats.swapRefused++; toast(p, "In the fight. Wait " + Math.ceil(S.COMBAT - (t - p.lastFight)) + "s", 3); return; }
  if (t - p.roleSwapAt < S.COOLDOWN) { stats.swapRefused++; toast(p, "Role swap: wait " + Math.ceil(S.COOLDOWN - (t - p.roleSwapAt)) + "s", 3); return; }
  if (role === "mortar" && !seatFree(p.team, true)) { stats.swapRefused++; toast(p, "Mortars full. You're next", 4); return; }
  if (p.inSight) leaveSight(p, pawn);
  if (p.role === "infantry") keepAmmo(p, pawn);
  setRole(p, role, p.team);
  if (p.role !== role) { stats.swapRefused++; return; }
  p.roleSwapAt = t; stats.roleSwaps++;
  deploy(p, pawn, true);
}
// the magazine and reserve of the rifleman's weapons, so a swap back does not refill them
function keepAmmo(p, pawn) {
  const team = pawn.GetTeamNumber();
  p.ammo = p.ammo || {};
  for (const n of [CONFIG.INF_RIFLE[team], CONFIG.UPGRADE[team]]) {
    const w = n ? pawn.FindWeapon(n) : undefined;
    if (w) { p.rifle = n; try { p.ammo[n] = [w.GetClipAmmo(), w.GetReserveAmmo()]; } catch (e) {} }
  }
}
// leaving a side (team switch, spectating, disconnect), alive or dead: the crew seat, the aircraft and the sight are given up
function leaveTeam(p, pawn) {
  if (p.air) endFlight(p, pawn, false);
  if (p.inSight) leaveSight(p, pawn);
  if (p.aiRole) aiDrop(p, pawn);
  leaveSeat(p);
  p.role = null; p.deployed = false; p.sortie = false;
  p.fought = 0;                                                  // 35_server foughtFor: his time for this side is over
  stats.teamLeft++;
}

// ------------------------------------------------------------------ the briefing room
// Everybody comes here at a spawn and at a round start, from wherever he was: in the air, at the plotting table, with a shell or a streak rifle in
// his hands, dead. CS2 does not say what it leaves on a man who lives through a restart, so nothing is taken for granted: enterRoom clears the
// record, roomCheck looks at the man himself until he stands in the room on his own feet with his own eyes, unarmed. He is armed as he is sent out.
let roundHold = false;                   // CS2 holds everybody (its team intro, freeze time): nobody is sent out into that, and the countdown waits
function readHold() { let h = false; for (const k of ["IsTeamIntroPeriod", "IsFreezePeriod"]) { try { h = h || !!GameRules[k](); } catch (e) {} } return h; }
function enterRoom(p, stay) {
  p.deployed = false; p.deployFails = 0; p.briefKill = false; p.sortie = false; p.carrying = false; p.inSight = false; p.stowFrom = undefined;
  p.streak = 0; p.upgraded = false; p.mortarKills = 0; p.ammo = {}; p.rifle = ""; p.gunAt = 0; p.swapAt = 0; p.lastFight = -99; p.roleSwapAt = -99;
  p.lastEye = undefined; p.placed = undefined; p.healing = false; p.hacc = 0; p.aacc = 0; p.spikeK = -1; p.spikeT = 0; p.loadedBy = null;
  p.leashT = 0; p.outT = 0; p.ladT = 0; p.aiFly = undefined; p.anchor = undefined;
  p.uniformDone = false; p.lookFresh = true; p.uniformAt = now() + SPAWN_WAIT;
  p.stay = stay; p.deployAt = now() + stay; p.roomAt = now(); p.roomOk = false; p.strays = 0;
  stats.roomIn++;
}
// every tick until he is right, then four times a second: a server plugin may arm or move him later
function roomCheck(p, pawn, team, t) {
  if (t - p.roomAt < 0.1) return;                                // CS2 may still be placing him
  if (p.roomOk && ((tickN + p.slot) & 15)) return;
  sanitise(p, pawn);
  const o = pawn.GetAbsOrigin(), list = (points && points.spawns[team]) || [];
  if (list.length && p.strays < 5 && (o.z > CONFIG.BOTS.LOBBY_Z || o.z < list[0].pos.z - 150)) {      // left where he was, or fell out of the room
    p.strays++; p.roomAt = t; p.roomOk = false; stats.strays++;
    const busy = [];
    for (const q of players.values()) { const qp = q !== p && !q.deployed ? pawnOf(q.slot) : undefined; if (qp && qp.IsAlive()) busy.push(standsAt(q, qp)); }
    let s = list[p.slot % list.length];
    for (let i = 0; i < list.length; i++) { const c = list[(p.slot + i) % list.length]; if (!busy.some((b) => dist2(b, c.pos) < 40)) { s = c; break; } }
    p.placed = { t, pos: v3(s.pos.x, s.pos.y, s.pos.z + 1) };
    pawn.Teleport({ position: p.placed.pos, angles: s.ang, velocity: v3(0, 0, 0) });
    try { pawn.SetEyeAngles(s.ang); } catch (e) {}
    return;
  }
  disarm(p, pawn);
  if (!p.roomOk && list.length) {                                // the board before him
    try { const a = list[0].ang, e = pawn.GetEyeAngles(); if (Math.abs(wrap180(e.yaw - a.yaw)) > 60 || Math.abs(e.pitch) > 45) pawn.SetEyeAngles(a); } catch (e) {}
  }
  p.roomOk = true;
}
// both sides share the room: no weapons in it. Earned grenades are kept for him (equip hands them out)
function disarm(p, pawn) {
  try {
    if (![CSGearSlot.RIFLE, CSGearSlot.PISTOL, CSGearSlot.KNIFE, CSGearSlot.GRENADES].some((s) => pawn.FindWeaponBySlot(s))) return;
    const held = heldGrenades(pawn); if (held.length) p.stowNades = [...new Set([...(p.stowNades || []), ...held])];
    pawn.DestroyWeapons(); stats.disarmed++;
  } catch (e) { logErr("disarm", e); }
}
// ------------------------------------------------------------------ deploy: loadout + teleport
// grenades a server plugin gave him (earned in its shop; this map issues none): a new kit takes all weapons away, so they are handed out
// again after it, one of each. A pilot has no hands free: his wait (p.stowNades) until he is on foot again in the same life
const EARNED = ["weapon_hegrenade", "weapon_smokegrenade", "weapon_molotov", "weapon_incgrenade", "weapon_flashbang", "weapon_decoy"];
function heldGrenades(pawn) { try { return EARNED.filter((n) => pawn.FindWeapon(n)); } catch (e) { return []; } }
function equip(p, pawn, swap) {
  const held = heldGrenades(pawn), nades = p.role === "air" ? [] : [...new Set([...held, ...(p.stowNades || [])])];
  if (p.role !== "air") p.stowNades = undefined; else if (held.length) p.stowNades = held;
  issueKit(p, pawn, swap);
  for (const n of nades) { try { pawn.GiveNamedItem(n, false); stats.nadesKept++; } catch (e) {} }
}
function issueKit(p, pawn, swap) {
  p.lookKeep = true;                                             // weapons out: his model stays until the next spawn, even if this deploy fails
  try { pawn.DestroyWeapons(); } catch (e) {}
  pawn.GiveNamedItem("weapon_knife", false);
  const team = pawn.GetTeamNumber();
  if (swap) { equipSwap(p, pawn, team); return; }
  if (p.role !== "air") pawn.GiveNamedItem(CONFIG.INF_PISTOL[team] || "weapon_p250", false);
  if (p.role === "infantry") {
    pawn.GiveNamedItem(CONFIG.INF_RIFLE[team] || "weapon_ssg08", true);
    pawn.SetArmor(CONFIG.INF_ARMOR); pawn.SetHasHelmet(false);
  } else {
    pawn.SetArmor(100); pawn.SetHasHelmet(true);
  }
  p.upgraded = false;
}
// the kit of a swap in the same life: no armour is added (a rifleman keeps at most INF_ARMOR and no helmet)
function equipSwap(p, pawn, team) {
  pawn.GiveNamedItem(CONFIG.INF_PISTOL[team] || "weapon_p250", p.role !== "infantry");
  if (p.role !== "infantry") return;
  const n = p.upgraded ? (p.rifle || CONFIG.UPGRADE[team]) : CONFIG.INF_RIFLE[team] || "weapon_ssg08";
  giveGun(p, pawn, n);
  const w = pawn.FindWeapon(n), saved = (p.ammo || {})[n];
  if (w && saved) { try { w.SetClipAmmo(saved[0]); w.SetReserveAmmo(saved[1]); } catch (e) {} }
  try { pawn.SetArmor(Math.min(pawn.GetArmor(), CONFIG.INF_ARMOR)); pawn.SetHasHelmet(false); } catch (e) {}
}
// a rifle into his hands that takes the place of another one. Each streak rifle is a class of the other side's buy menu (scar20 for T, g3sg1 for
// CT; 23 Dec 2026), and that CS2 hands those over is not seen in game yet. Refused, or taken away again by a server plugin just after the
// give: gunCheck, half a second later, gives his side's rifle back, so that nobody is left with a pistol; he may earn the streak rifle again
function giveGun(p, pawn, n) {
  try { if (!pawn.FindWeapon(n)) pawn.GiveNamedItem(n, true); } catch (e) { logErr("give " + n, e); }
  p.gunAt = now() + 0.5;                                         // always: a plugin may remove it only after it was handed over
}
function gunCheck(p, pawn, team) {
  p.gunAt = 0;
  if (p.role !== "infantry" || pawn.FindWeaponBySlot(CSGearSlot.RIFLE)) return;
  stats.gunRefused++; Console.Log("[tw] slot " + p.slot + " got no rifle, his side's one instead");
  p.upgraded = false; p.streak = 0;
  pawn.GiveNamedItem(CONFIG.INF_RIFLE[team], true);
}
// ---- a free place at a post. CS2 moves a teleported player at the end of the tick, so of several men sent out in one tick each still seems to
// be in the briefing room: they went to the same post and were stuck inside each other for good (solid team-mates; seen in game 23 Dec 2026).
// Whoever is placed is remembered (p.placed) for PLACED seconds, and the next man gets the nearest free spot beside the post: reached by a side step of a
// man-sized box without touching a wall, with floor under it, and vetted by TracePlayer: only that one sees player clips (the stairs of the fire steps)
// and the men who stand there. A full post hands him to the next one; nothing free anywhere (or no trace): the post itself, as before.
const PLACED = 0.5, MAN = 34, SIDE_STEPS = [];
for (let y = -5; y <= 5; y++) for (let x = -1; x <= 1; x++) SIDE_STEPS.push({ x: x * MAN, y: y * MAN });
SIDE_STEPS.sort((a, b) => Math.hypot(a.x * 1.5, a.y) - Math.hypot(b.x * 1.5, b.y));      // along the trench rather than across it
function standsAt(q, qp) { return q.placed && now() - q.placed.t < PLACED ? q.placed.pos : qp.GetAbsOrigin(); }
function fits(pawn, s) {
  try { return !Instance.TracePlayer({ start: v3(s.x, s.y, s.z + 4), player: pawn, isDucked: false }).startedInSolid; } catch (e) { return true; }
}
function freeSpot(p, pawn, pos) {
  const near = [];
  for (const q of players.values()) {
    if (q === p) continue;
    const qp = pawnOf(q.slot); if (!qp || !qp.IsAlive() || q.air) continue;
    const at = [qp.GetAbsOrigin()];                              // where he is, and where he was just put
    if (q.placed && now() - q.placed.t < PLACED) at.push(q.placed.pos);
    for (const o of at) if (dist2(o, pos) < 300 && Math.abs(o.z - pos.z) < 160) near.push(o);
  }
  const free = (s) => !near.some((o) => Math.abs(o.x - s.x) < MAN - 1 && Math.abs(o.y - s.y) < MAN - 1 && Math.abs(o.z - s.z) < 76);
  const mins = v3(-16, -16, 0), maxs = v3(16, 16, 72), from = v3(pos.x, pos.y, pos.z + 6);
  for (const d of SIDE_STEPS) {
    const s = v3(pos.x + d.x, pos.y + d.y, pos.z);
    if (!free(s)) continue;
    if (!d.x && !d.y) { if (fits(pawn, s)) return s; continue; }  // the post itself
    try {
      const to = v3(s.x, s.y, from.z), side = Instance.TraceBox({ start: from, end: to, mins, maxs, ignorePlayers: true });
      if (side.startedInSolid || side.didHit) continue;
      const down = Instance.TraceBox({ start: to, end: v3(to.x, to.y, to.z - 60), mins, maxs, ignorePlayers: true });
      if (down.startedInSolid || !down.didHit) continue;
      const spot = v3(s.x, s.y, down.end.z);
      if (fits(pawn, spot)) return spot;
    } catch (e) { break; }
  }
  return undefined;
}
// every way a man on foot is put at a post goes through here
function placeAt(p, pawn, dest) {
  let s = freeSpot(p, pawn, dest.pos);
  if (!s) {                                                      // full: the nearest post of his side with room
    const l = (points.trench[pawn.GetTeamNumber()] || []).filter((o) => o.pos !== dest.pos).sort((a, b) => dist2(a.pos, dest.pos) - dist2(b.pos, dest.pos));
    for (const o of l) if ((s = freeSpot(p, pawn, o.pos))) { if (p.anchor) p.anchor = { area: "", pos: o.pos }; break; }
  }
  if (!s) { stats.crowded = (stats.crowded || 0) + 1; s = dest.pos; }
  const pos = v3(s.x, s.y, s.z + 4);
  p.placed = { t: now(), pos };
  pawn.Teleport({ position: pos, angles: dest.ang, velocity: v3(0, 0, 0) });
}
function pickTrench(team, pawn, awayFromLocks, only) {
  const list = points.trench[team];
  if (!list || !list.length) return undefined;
  let best, bestScore = -1e9;
  for (const s of list) {
    if (only && !only(s)) continue;
    if (awayFromLocks && nearLock(s.pos, CONFIG.BOTS.LEASH_AVOID)) continue;   // the leash must not send a bot to a post beside the blocker
    let crowd = 0;
    for (const q of players.values()) {
      if (q.team !== team || q.role !== "infantry" || !q.deployed) continue;
      const qp = pawnOf(q.slot);
      if (!qp || !qp.IsAlive() || qp === pawn) continue;
      const d = dist2(standsAt(q, qp), s.pos); if (d < 300) crowd += (300 - d);
    }
    const score = -crowd - s.used * 40 + Math.random() * 60;
    if (score > bestScore) { bestScore = score; best = s; }
  }
  if (!best) return only ? pickTrench(team, pawn, awayFromLocks) : awayFromLocks ? pickTrench(team, pawn, false) : undefined;
  best.used++;
  return best;
}
function deploy(p, pawn, swap) {
  const team = pawn.GetTeamNumber();
  equip(p, pawn, swap);
  if (!swap) { p.ammo = {}; p.rifle = ""; p.roleSwapAt = -99; p.lastFight = -99; }   // a new life may swap whenever it likes
  let dest;
  if (p.role === "mortar") {
    // don't man a tube alone while another crew is also one short: join them
    // (a script bot's crew is neither joined nor left: it runs its tube alone, 85_ai)
    const mine = crews[team][p.crew];
    if (mine && !p.aiRole && (mine.a < 0 || mine.b < 0)) {
      for (let k = 0; k < crews[team].length; k++) {
        const c = crews[team][k];
        if (k === p.crew || aiCrew(c) || !((c.a < 0) !== (c.b < 0))) continue;
        leaveSeat(p);
        if (c.a < 0) { c.a = p.slot; p.seat = "a"; } else { c.b = p.slot; p.seat = "b"; }
        p.crew = k; break;
      }
    }
    dest = (p.seat === "a" ? points.seatA : points.seatB)[team][p.crew];
  }
  else if (p.role === "air") { const l = points.plane[team]; dest = l.length ? l[Math.floor(Math.random() * l.length)] : undefined; }
  if (!dest && p.bot && p.role === "infantry") dest = aiPost(p, team, pawn);
  if (!dest) dest = pickTrench(team, pawn);
  if (dest) {
    if (p.role === "infantry") placeAt(p, pawn, dest);
    else pawn.Teleport({ position: v3(dest.pos.x, dest.pos.y, dest.pos.z + 4), angles: dest.ang, velocity: v3(0, 0, 0) });
    try { pawn.SetEyeAngles(dest.ang); } catch (e) {}
  }
  if (p.aiRole === "crew") { try { pawn.SetMoveType(CSMoveType.NONE); } catch (e) {} }   // the script runs the tube; the bot stays at the table
  if (p.role === "air") p.usedCam = true;
  p.deployed = true; p.deployedAt = now(); p.deployedFrom = dest ? dest.pos : undefined; p.lastActive = now(); p.outT = 0;
  foughtFor(p, team);
  if (p.role === "air" && !startFlight(p, pawn, dest)) { if (p.aiRole) aiDrop(p, pawn, "lost"); setRole(p, "infantry", team); deploy(p, pawn); return; }
  stats.deploys[p.role] = (stats.deploys[p.role] || 0) + 1;
  const sub = p.role === "infantry" ? CONFIG.RIFLE_NAME[team] :
              p.role === "mortar" ? "Tube " + (p.crew + 1) :
              "Sorties left " + p.lives + "   E  View";
  banner(p, ROLE_NAME[p.role], sub, 5);
}
// the pilot rides inside the aircraft model: shrink the pawn rather than touching its render colour/alpha (changing the render
// mode made the local player's own third-person body and weapon draw in first person)
// ---- the uniform: the server shop's if he wears one for his role (36_shop, humans only), else one of his side's normal ones by slot. It
// goes on a moment after the spawn (the engine sets its own agent on reset) and only in the briefing room: never on a shrunk pilot, and
// never after deploying, when the pawn holds its real weapons (SetModel under drawn weapons is the script's only route to the "giant
// first-person weapon" report; the weapons are issued fresh by deploy, after the model is on). So whatever changes in the field shows
// in the next life. Decided once per life, and again when his role, his side or what he wears from the shop changes in there.
// p.lookKeep: he holds a kit (equip), so not now. A spawn ends that, but OnPlayerReset also comes for a man who only changed side: he must be
// back in the briefing room as well
function normalUniforms(team) {
  const old = CONFIG.UNIFORMS_OLD[team] || [], list = (CONFIG.UNIFORMS[team] || []).filter(modelLoaded);
  return list.length ? list : uniformsBlind ? old : old.filter(modelLoaded);
}
function inBriefing(pawn) { try { return pawn.GetAbsOrigin().z < CONFIG.BOTS.LOBBY_Z; } catch (e) { return true; } }
function uniform(p, pawn, team, t) {
  if (p.uniformDone && p.lookRole === p.role) return;
  if (p.deployed || p.air || p.hidden || t < p.uniformAt) return;
  if (p.lookFresh) { p.lookFresh = false; if (inBriefing(pawn)) p.lookKeep = false; }
  if (p.lookKeep) {
    // moved to the other side alive (another plugin can do that) and waiting in the trench for his new kit: the old one goes just before, so
    // that he does not fight a whole life in the enemy's uniform
    if (p.lookTeam === team || !p.lookTeam || t < p.deployAt - 2 * SPAWN_WAIT) return;
    try { pawn.DestroyWeapons(); } catch (e) { return; }
    p.lookKeep = false; p.uniformAt = t + SPAWN_WAIT;
    return;
  }
  if (!p.role && p.wear && p.wear.size) return;                  // which one depends on his role: chosen later in this same tick
  const list = CONFIG.UNIFORMS_ON ? normalUniforms(team) : [];
  const m = (p.role ? shopSkin(p, p.role) : "") || (list.length ? list[p.slot % list.length] : "");
  if (m && !setModelSafe(pawn, m)) return;                       // dead: the next tick tries again
  p.uniformDone = true; p.lookRole = p.role; p.lookTeam = team;
}
// the one place that changes a pawn's model, never a dead one's (the first moments after a spawn: p.uniformAt). false = he is dead
function setModelSafe(pawn, m) {
  try {
    if (!pawn.IsAlive()) return false;
    if (modelKey(pawn.GetModelName()) !== modelKey(m)) { pawn.SetModel(m); stats.uniforms++; }
  } catch (e) { Console.Log("[tw] uniform: " + e); }
  return true;
}
// a pawn the script may have left shrunk, frozen or on a camera (a script reload, a round restart in flight, a record lost with its
// seat): back on its feet. The camera is only touched on a shrunk pawn and on a man who has flown (GetCustomCamera creates one on demand)
function sanitise(p, pawn) {
  let shrunk = false, frozen = false;
  try { shrunk = pawn.GetModelScale() !== 1; } catch (e) {}
  try { frozen = pawn.GetMoveType() === CSMoveType.NONE; } catch (e) {}
  if (shrunk) { try { pawn.SetModelScale(1); } catch (e) {} }
  if (shrunk || p.usedCam) {                                     // CS2 may have put the size right and left him on the aircraft's camera
    try { const cam = pawn.GetCustomCamera(); if (cam && cam.GetMode() !== CustomCameraMode.DISABLED) cam.SetMode(CustomCameraMode.DISABLED); } catch (e) {}
  }
  if (frozen) { try { pawn.SetMoveType(CSMoveType.WALK); } catch (e) {} }
  p.hidden = false;
  if (shrunk || frozen) stats.sanitised++;
}
function hidePawn(pawn, hide) {
  const p = players.get(slotOfPawn(pawn));
  if (!hide && p && !p.hidden) return;
  try { pawn.SetModelScale(hide ? 0.02 : 1); } catch (e) {}
  if (p) p.hidden = hide;
}
// upgraded infantry can swap between the streak weapon and their scoped rifle (WALK + USE, or !swap); ammo carries over
function swapRifle(p, pawn) {
  if (!p.upgraded || p.role !== "infantry" || now() < (p.swapAt || 0)) return;
  const team = pawn.GetTeamNumber(), base = CONFIG.INF_RIFLE[team], up = CONFIG.UPGRADE[team];
  const have = pawn.FindWeapon(up) ? up : pawn.FindWeapon(base) ? base : undefined;
  if (!have) return;
  const other = have === up ? base : up;
  const w = pawn.FindWeapon(have);
  p.ammo = p.ammo || {};
  try { p.ammo[have] = [w.GetClipAmmo(), w.GetReserveAmmo()]; } catch (e) {}
  try { pawn.DestroyWeapon(w); } catch (e) {}
  giveGun(p, pawn, other);
  const nw = pawn.FindWeapon(other), saved = p.ammo[other];
  if (nw && saved) { try { nw.SetClipAmmo(saved[0]); nw.SetReserveAmmo(saved[1]); } catch (e) {} }
  p.swapAt = now() + 1.5; stats.swaps++;
  toast(p, (other === up ? CONFIG.UPGRADE_NAME[team] : CONFIG.RIFLE_NAME[team]), 2);
}
