// ------------------------------------------------------------------ 36_recon: the SNIPER's recon run (CONFIG.RECON, 09_cfg_ability.js; docs/SCRIPT.md "Recon run")
// Playtest 10 (skink52): "give sniper a recon run that exposes all enemies (on the minimap) in a large radius around where they aim when calling it in for 20
// seconds or so". cs_script has nothing that touches CS2's own "spotted" state of a player, but it has the radar's own entity: `radar_element` (csgo.fgd: "will
// display on the radar and map overview"; class CSRadarPoint with SetVisibleToTeam). CS2 draws only one of them (25 Dec), so one red mark, shown to the caller's side only,
// goes from enemy to enemy in the circle, one every RECON.EVERY s, and the side reads numbers and places in the event lines.
// (25 Dec) a killstreak: RECON.STREAK.KILLS kills as a SNIPER in one life earn a run (reconStreak). One run a side at a time, SIDE_GAP s between two. It ends by itself, or with the round; its caller may die meanwhile.
const recons = [];               // { id, team, slot, pos, from, until, next, marks: Map(slot -> pool entry), seen: Set, warned: Set, paid, fly }
const reconFree = { 2: 0, 3: 0 };                // when the side may call the next run
let reconSeq = 0, radarSeq = 0;
/** @type {{ e: any, k: number, spawned: boolean, run: any }[] | null} */
let radarPool = null;            // the radar marks on the map now, one a marked man; null = a new round: the map's own ones still have to go

function reconForget() { radarPool = null; }      // the map's entities were made anew (90_main resetRound)
// (25 Dec, measured in CS2) a mark can't be hidden from everybody: with T and CT both off it is visible to both again, and a mark off the radar sticks to its edge.
// So a mark that waits belongs to the spectators (team 1) alone; and Entities.Spawn gives none (null for a radar_element), so the map's 40 are needed
function reconPark(m) {
  if (!live(m.e)) { m.run = null; return; }
  try { m.e.SetVisibleToTeam(1, true); m.e.SetVisibleToTeam(T, false); m.e.SetVisibleToTeam(CT, false); } catch (e) { logErr("radar mark hidden", e); }
  parkEnt(m.e, 20 + m.k); m.run = null;
}
function radarMarks() {
  if (radarPool) return radarPool;
  radarPool = [];
  for (let k = 1; k <= CONFIG.RECON.POOL_MAX; k++) { const e = ent(CONFIG.RECON.POOL + k); if (!e) break; radarPool.push({ e, k, spawned: false, run: null }); }
  for (const m of radarPool) reconPark(m);
  return radarPool;
}
function radarTake(run) {
  const R = CONFIG.RECON, pool = radarMarks();
  let m = null;
  for (let i = pool.length - 1; i >= 0; i--) { if (!live(pool[i].e)) { pool.splice(i, 1); continue; } if (!pool[i].run) m = pool[i]; }
  if (!m && R.SPAWN && !pool.some((x) => !x.spawned) && pool.length < R.SPAWN_MAX && !run.noMark) {
    // a map without the pool: made here (team_filter 1 = CT only, 2 = T only; the call below sets it again)
    try {
      const out = Entities.Spawn([{ classname: "radar_element", origin: v3(run.pos.x, run.pos.y, run.pos.z), targetname: "mv_radar_s" + (++radarSeq), element_type: R.ICON, element_color: R.COLOR, team_filter: run.team === CT ? 1 : 2 }]);
      const e = Array.isArray(out) ? live(out[0]) : undefined;
      if (e) { m = { e, k: radarSeq, spawned: true, run: null }; pool.push(m); }
    } catch (e) { logErr("radar mark", e); }
  }
  if (!m) { if (!pool.length) run.noMark = true; return null; }
  try { m.e.SetIcon(R.ICON); m.e.SetColor(R.COLOR); m.e.SetVisibleToTeam(run.team, true); m.e.SetVisibleToTeam(otherTeam(run.team), false); m.e.SetVisibleToTeam(1, false); }
  catch (e) { logErr("radar mark", e); run.noMark = true; return null; }
  m.run = run;
  return m;
}

// ------------------------------------------------------------------ calling it
function reconStreakCfg() { const S = CONFIG.RECON.STREAK; return S && S.ON ? S : undefined; }
// from OnPlayerKill for every death, as msnStreak (40_arty): a = the killer's record when the kill counts, vp = the victim's (his streak ends, a run he holds stays)
function reconStreak(a, vp, src) {
  const S = reconStreakCfg();
  if (vp) vp.reconStreak = 0;
  if (!S || !a || a === vp || (a.bot && !S.BOTS) || abilityOf(a) !== "recon" || (S.NO_COUNT || []).includes(src) || (a.reconTok || 0) >= (S.MAX || 1)) return;
  a.reconStreak = (a.reconStreak || 0) + 1;
  if (a.reconStreak < S.KILLS) return;
  a.reconStreak = 0; a.reconTok = (a.reconTok || 0) + 1;
  stats.reconEarned = (stats.reconEarned || 0) + 1;
  if (!a.bot) toast(a, "HOLD E  RECON RUN", 3);
}
function reconBlock(p) {
  const R = CONFIG.RECON;
  if (!R || !R.ON) return "NO RECON HERE";
  if (game.phase !== "battle" || game.over) return "BATTLE ONLY";
  const S = reconStreakCfg();
  if (S && !(p.reconTok > 0)) return "RECON RUN: " + (p.reconStreak || 0) + "/" + S.KILLS + " KILLS";
  const own = S ? 0 : Math.ceil(R.COOLDOWN - (TNOW - (p.reconAt === undefined ? -999 : p.reconAt)));
  if (own > 0) return "RECON RUN IN " + own + " S";
  if (recons.some((r) => r.team === p.team)) return "RECON RUN IN PROGRESS";
  const side = Math.ceil(reconFree[p.team] - TNOW);
  return side > 0 ? "PLANE REFUELLING: " + side + " S" : "";
}
// the point he looks at (through helicopters and men), then the run
function reconAim(p, pawn) {
  const R = CONFIG.RECON, dir = dirOf(eyeOf(pawn));
  let from; try { from = pawn.GetEyePosition(); } catch (e) {}
  if (!finiteV(from)) { const o = pawn.GetAbsOrigin(); from = v3(o.x, o.y, o.z + 60); }
  let tr; try { tr = Instance.TraceLine({ start: from, end: vadd(from, dir, R.MAX_DIST), ignoreEntity: hitIgnore, ignorePlayers: true }); } catch (e) {}
  if (!tr || !tr.didHit) { toast(p, "AIM AT GROUND", 2); return false; }
  if (!inBand(tr.end, 0)) { toast(p, "OUT OF RANGE", 2); return false; }
  return reconCall(p, tr.end);
}
function placeName(pos) {      // the flag it is near, else the map square
  let best = null, bd = 1500; for (const f of flags) { const d = dist2(f.pos, pos); if (d < bd) { bd = d; best = f; } }
  return best ? best.id.toUpperCase() + " " + best.name.toUpperCase() : "SQUARE " + gridRef(pos.x, pos.y);
}
function reconCall(p, pos) {
  const R = CONFIG.RECON; if (reconBlock(p)) return false;
  const run = { id: ++reconSeq, team: p.team, slot: p.slot, pos: v3(pos.x, pos.y, pos.z), from: TNOW + R.CALL_IN, until: TNOW + R.CALL_IN + R.TIME, next: TNOW + R.CALL_IN, marks: new Map(), sweep: -1, seen: new Set(), warned: new Set(), paid: 0, noMark: false, most: 0, fly: null };
  recons.push(run);
  if (reconStreakCfg()) { p.reconTok--; p.reconStreak = 0; }
  p.reconAt = TNOW; reconFree[p.team] = run.until + R.SIDE_GAP;
  stats.recons = (stats.recons || 0) + 1;
  reconFlyStart(run);
  toast(p, "RECON RUN CALLED", 2.5);
  feed(p.team, "Recon run over " + placeName(run.pos), "good", false);
  return true;
}
function reconEnd(run) {
  const i = recons.indexOf(run); if (i < 0) return;
  recons.splice(i, 1);
  for (const m of run.marks.values()) reconPark(m);
  run.marks.clear();
  reconFlyEnd(run);
}
// a round ends, or the script is reloaded (soft). Marks this script made itself go with it: the next round makes its own
function reconClear(soft) {
  while (recons.length) reconEnd(recons[0]);
  reconFree[T] = 0; reconFree[CT] = 0;
  for (const p of players.values()) { p.reconAt = -999; p.reconTok = 0; p.reconStreak = 0; }
  if (radarPool && radarPool.some((m) => m.spawned)) { for (const m of radarPool) if (m.spawned && live(m.e)) { try { m.e.Remove(); } catch (e) {} } radarPool = null; }
}

// ------------------------------------------------------------------ every tick (90_main think): nobody up = one look at an empty list
function tickRecon() {
  if (!radarPool && CONFIG.RECON.ON) radarMarks();      // (playtest 10 review) hidden at the round's start, not at the first run
  if (!recons.length) return;
  for (const run of recons.slice()) {
    if (run.fly) reconFly(run);
    if (TNOW >= run.until) { if (run.marks.size) { for (const m of run.marks.values()) reconPark(m); run.marks.clear(); } if (!run.fly || TNOW >= run.until + CONFIG.RECON.PLANE.OUT) reconEnd(run); continue; }
    if (TNOW < run.next) continue;
    run.next = TNOW + CONFIG.RECON.EVERY;
    reconLook(run);
  }
}
// who is in the circle now: a mark for each man on foot or at a gun, one for a helicopter with men in it
function reconLook(run) {
  const R = CONFIG.RECON, here = new Set(), airframes = new Set(), first = !run.told;
  for (const r of roster) {
    if (!r.alive || r.team !== otherTeam(run.team) || !r.p.deployed || dist2(r.pos, run.pos) > R.RADIUS) continue;
    if (r.p.heli) { if (airframes.has(r.p.heli)) continue; airframes.add(r.p.heli); }
    here.add(r.slot); run.seen.add(r.slot);
    if (R.WARN && !r.bot && !run.warned.has(r.slot)) { run.warned.add(r.slot); toast(r.p, "ENEMY RECON PLANE", 2); }
  }
  // (25 Dec, measured in CS2) however many radar_elements a side may see, CS2 draws ONE of them. So one mark goes from man to man, a look each: a sweep. (Red dots on all
  // of them at once need the server: WarfareMode can set the men's own "spotted" state, docs/CONTRACT.md)
  const men = [...here].sort((a, b) => a - b); let m = run.marks.get(0);
  if (m && !live(m.e)) { run.marks.delete(0); m = undefined; }
  if (!men.length) { if (m) { reconPark(m); run.marks.delete(0); } }
  else {
    if (!m) { m = radarTake(run) || undefined; if (m) run.marks.set(0, m); else stats.reconUnmarked = (stats.reconUnmarked || 0) + 1; }
    run.sweep = men.find((s) => s > run.sweep); if (run.sweep === undefined) run.sweep = men[0];
    const r = rosterAt[run.sweep];
    if (m && r && r.pos) try { m.e.Teleport({ position: v3(r.pos.x, r.pos.y, r.pos.z + 40) }); } catch (e) {}
  }
  run.now = here; run.most = Math.max(run.most, here.size);
  if (!first) return;
  run.told = true;
  if (run.test) { const M = [...run.marks.values()], sees = (t) => M.filter((m) => { try { return m.e.IsVisibleToTeam(t); } catch (e) { return false; } }).length; Console.Log("[mv] mv_recon: " + here.size + " in the circle, " + M.length + " marks, seen by T " + sees(T) + ", CT " + sees(CT) + "; waiting marks seen by T / CT / spectators: " + [T, CT, 1].map((t) => (radarPool || []).filter((m) => { try { return !m.run && m.e.IsVisibleToTeam(t); } catch (e) { return false; } }).length).join(" / ")); }
  stats.reconMen = (stats.reconMen || 0) + here.size;
  if (run.noMark) stats.reconNoMark = (stats.reconNoMark || 0) + 1;
  const n = here.size;
  toastSlot(run.slot, n === 1 ? "1 ENEMY SEEN" : n + " ENEMIES SEEN", 2.5);
  if (!n) { feed(run.team, "Recon: no enemies there", "good", false); return; }
  // numbers and places for the whole side, the three strongest
  const at = new Map(); for (const s of here) { const r = rosterAt[s]; if (r && r.pos) { const k = placeName(r.pos); at.set(k, (at.get(k) || 0) + 1); } }
  for (const [k, v] of [...at].sort((a, b) => b[1] - a[1]).slice(0, 3)) feed(run.team, "Recon: " + v + " at " + k, "good", false);
}
// an enemy died while he was marked (90_main OnPlayerKill): the caller's share when a teammate did it, as the fire mission's spotter
function reconAssist(vs, a) {
  if (!a || !recons.length) return;
  for (const run of recons) {
    if (run.team !== a.team || run.slot === a.slot || run.slot < 0 || !(run.now && run.now.has(vs)) || TNOW >= run.until) continue;
    stats.reconKills = (stats.reconKills || 0) + 1;
    const q = players.get(run.slot); if (!q || q.team !== run.team || run.paid >= CONFIG.RECON.PAY_RUN) return;
    run.paid++; q.merit++; stats.reconAssists = (stats.reconAssists || 0) + 1;
    toast(q, "RECON ASSIST", 2); reqEarn(q, "fo"); srvEvent(q, "spotter");
    return;
  }
}
function reconLeft(slot) { for (const r of recons) if (r.slot === slot) r.slot = -1; }      // he left the server or the side: the run goes on, nobody is paid for it
function botRecon(p) {
  const R = CONFIG.RECON;
  if (!R.BOTS || !p.here && !p.goal || reconBlock(p)) return;
  if (!roster.some((r) => !r.bot && r.alive && r.team === p.team && r.p.deployed)) return;      // (bots do not read a radar)
  const f = flagById(p.here || p.goal); if (!f) return;
  let n = 0; for (const r of roster) if (r.alive && r.team === otherTeam(p.team) && r.p.deployed && dist2(r.pos, f.pos) < R.RADIUS) n++;
  if (n >= R.BOT_MIN) reconCall(p, f.pos);
}

// console, sv_cheats 1: `mv_recon` = a recon run for the first human's side over the enemy with the most men round him, whatever his class and the cooldown; two lines in
// the console say how many are marked and what CS2 answers for the marks
function reconTest() {
  const q = roster.find((r) => !r.bot && r.alive); if (!q) { Console.Log("[mv] mv_recon: no living human"); return; }
  const foes = roster.filter((r) => r.alive && r.team === otherTeam(q.team) && r.p.deployed), near = (f) => foes.filter((g) => dist2(f.pos, g.pos) <= CONFIG.RECON.RADIUS).length;
  const f = foes.sort((a, b) => near(b) - near(a))[0]; if (!f) { Console.Log("[mv] mv_recon: no enemy on the map"); return; }
  for (const r of recons.slice()) if (r.team === q.team) reconEnd(r);
  reconFree[q.team] = 0; q.p.reconAt = -999; q.p.reconTok = 1;
  if (!reconCall(q.p, f.pos)) { Console.Log("[mv] mv_recon: " + reconBlock(q.p)); return; }
  Console.Log("[mv] mv_recon: over " + placeName(f.pos) + ", " + near(f) + " enemies there; marks in " + CONFIG.RECON.CALL_IN + " s"); recons[recons.length - 1].test = true;
}
try { Console.RegisterCheatCommand("mv_recon", () => { try { TNOW = now(); reconTest(); } catch (e) { logErr("mv_recon", e); } }); } catch (e) {}

// ------------------------------------------------------------------ the aircraft: straight in from the caller's side, round the point to the left, straight out. For looks and for the ear
function reconFlyStart(run) {
  const P = CONFIG.RECON.PLANE, nm = "mv_recon_" + (run.team === T ? 1 : 2);
  if (!P.ON || !ent(nm)) return;
  const L = LAYOUT[tagOf(run.team)], c = (L && L.centre) || [0, 0], dx = run.pos.x - c[0], dy = run.pos.y - c[1], d = Math.hypot(dx, dy) || 1;
  // on the circle at angle a the flight direction (left turn) is (-sin a, cos a): the angle where it is the direction from his base
  const a0 = Math.atan2(-dx / d, dy / d);
  let top = 0; for (let k = 0; k < 16; k++) for (const r of [0.5, 1]) top = Math.max(top, approxGround(run.pos.x + Math.cos(k * Math.PI / 8) * P.ORBIT * r, run.pos.y + Math.sin(k * Math.PI / 8) * P.ORBIT * r, 500));
  run.fly = { nm, snd: "mv_recon_snd_" + (run.team === T ? 1 : 2), a0, z: Math.min(P.MAX_Z, Math.max(top + P.OVER, run.pos.z + P.MIN_UP)), up: false };
}
// where it is t s after it reaches the circle (t < 0: on the way in; past TIME: on the way out): { x, y, yaw, bank 0..1 }
function reconPath(run, t) {
  const R = CONFIG.RECON, P = R.PLANE, F = run.fly, w = P.SPEED / P.ORBIT, k = clampN(t, 0, R.TIME), a = F.a0 + w * k, out = (t - k) * P.SPEED, ux = -Math.sin(a), uy = Math.cos(a);
  return { x: run.pos.x + Math.cos(a) * P.ORBIT + ux * out, y: run.pos.y + Math.sin(a) * P.ORBIT + uy * out, yaw: Math.atan2(uy, ux) * R2D, bank: clampN(Math.min((t + 0.6) / 1.2, (R.TIME - t + 0.6) / 1.2), 0, 1) };
}
function reconFly(run) {
  const P = CONFIG.RECON.PLANE, F = run.fly, e = ent(F.nm), q = reconPath(run, TNOW - run.from);
  if (!e) { run.fly = null; return; }
  const inside = Math.abs(q.x) < AIRX + 1200 && Math.abs(q.y) < AIRY + 1200;      // (past that is no sky: it comes and goes there)
  if (!inside) { if (F.up) { F.up = false; parkEnt(e, 30 + run.team); fire(F.snd, "StopSound"); } return; }
  const b = q.bank * q.bank * (3 - 2 * q.bank), ang = { pitch: 0, yaw: wrap180(q.yaw), roll: -P.BANK * b }, pos = v3(q.x, q.y, F.z + 25 * Math.sin(TNOW * 0.9));      // (Source roll +: the left wing up)
  try {
    if (!F.up) { F.up = true; e.Teleport({ position: pos, angles: ang }); const s = ent(F.snd); if (s) s.Teleport({ position: pos }); fire(F.snd, "StartSound", undefined, 0.05); return; }
    e.Move({ position: pos, angles: ang });
    if (tickNo % 4 === 0) { const s = ent(F.snd); if (s) s.Move({ position: pos }); }
  } catch (err) { run.fly = null; }
}
function reconFlyEnd(run) {
  const F = run.fly; if (!F) return;
  run.fly = null; if (!F.up) return;
  fire(F.snd, "StopSound"); const e = ent(F.nm); if (e) parkEnt(e, 30 + run.team);
}
