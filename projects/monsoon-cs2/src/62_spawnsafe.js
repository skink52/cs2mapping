// ------------------------------------------------------------------ 62_spawnsafe: safe spawns and base camping (PLAN_SPAWN, 22 Dec 2026)
// CONFIG.SPAWNSAFE (08_cfg_spawn.js). B1 the spawn sanctuary, B2 base small-arms fall-off, B3 no reward for a long kill from the base,
// B4 the deploy cover by spawn kind, B5 no fire mission onto an enemy spawn ring, B6 base AA (off), B7 the field reward (off).
// Called from 20_players deploy (ssCover), 40_arty callMission (nearEnemyReserve), 90_main thinkPlayer (tickCover, tickSanctuary),
// think (tickSpawnSafe), OnPlayerKill (isBaseKill) and OnModifyPlayerDamage (baseFalloff). Simulated only (test/mock.mjs scenario=spawnsafe).
function ssCfg() { const S = CONFIG.SPAWNSAFE; return S && S.ON ? S : undefined; }
// the spawn ring centres: the mean of each side's mv_spawn_<t|ct>_N points, worked out again whenever points is rebuilt (a map load,
// a script reload, a round restart that forgets the entity cache)
let ssPts = null;
const ssRings = {};
function ssRing(team) {
  if (points && points !== ssPts) {
    ssPts = points;
    for (const tm of TEAMS) {
      const list = points.spawn[tm] || [];
      let x = 0, y = 0, z = 0;
      for (const s of list) { x += s.pos.x; y += s.pos.y; z += s.pos.z; }
      ssRings[tm] = list.length ? { x: x / list.length, y: y / list.length, z: z / list.length } : undefined;
    }
  }
  return ssRings[team];
}
// the base zone of a side: { x, y, r } (SPAWNSAFE.BASE; c null = the LAYOUT centre)
function ssBase(team) {
  const S = ssCfg(), B = S && S.BASE && S.BASE[team];
  if (!B) return undefined;
  let c = B.c;
  if (!c) { const L = LAYOUT[tagOf(team)]; c = L && L.centre; }
  return c ? { x: c[0], y: c[1], r: B.r } : undefined;
}
function inOwnBase(team, pos) {
  const b = (team === T || team === CT) && pos ? ssBase(team) : undefined;
  return !!b && Math.hypot(pos.x - b.x, pos.y - b.y) <= b.r;
}
// B2: the damage scale for small arms fired from the base at distance d (1 = full); the same curve as 50_mounted mountFalloff
function ssFalloff(d) {
  const S = ssCfg(), F = S && S.FALLOFF;
  if (!F || !F.ON || !(d > F.FULL)) return 1;
  return Math.max(F.MIN, 1 - (1 - F.MIN) * Math.min(1, (d - F.FULL) / Math.max(1, F.FAR - F.FULL)));
}
// B2 in OnModifyPlayerDamage: q = the shooter's record, p = the victim's; 1 unless the shooter stands in his own base and the victim
// is outside his own
function baseFalloff(q, ap, p, v) {
  const S = ssCfg();
  if (!S || !S.FALLOFF || !S.FALLOFF.ON || !q || !p) return 1;
  let apos, vpos; try { apos = ap.GetAbsOrigin(); vpos = v.GetAbsOrigin(); } catch (e) { return 1; }
  if (!apos || !vpos || !inOwnBase(q.team, apos) || inOwnBase(p.team, vpos) || inOwnBase(q.team, vpos)) return 1;      // (review: a raider in the base gets full fire)
  return ssFalloff(dist3(apos, vpos));
}
// B3: a kill that earns nothing. a = the killer's record, apos / vpos read at the kill, src = the kill's source bucket (90_main)
function isBaseKill(a, apos, vpos, src) {
  const S = ssCfg(), N = S && S.NO_REWARD;
  if (!N || !N.ON || !a || !apos || !vpos) return false;
  if (N.SRC && !N.SRC.includes(src)) return false;
  if (inOwnBase(a.team, vpos)) return false;                       // (review: a raider shot inside the base is the base's own business)
  return inOwnBase(a.team, apos) && dist3(apos, vpos) > N.DIST;
}
// (spawn review) the spawn shield: a man of team on foot inside his own side's sanctuary disc takes no enemy script fire of a SANCT.SHIELD
// source (shells, rockets, helicopter weapons). src = dmgSrc of the hit
function inOwnSanct(team, pos) {
  const S = ssCfg(), Q = S && S.SANCT;
  if (!Q || !Q.ON || !pos || (team !== T && team !== CT)) return false;
  const c = ssRing(team), R = Q.R && Q.R[team];
  return !!c && R > 0 && Math.hypot(pos.x - c.x, pos.y - c.y) < R;
}
function sanctShield(p, v, src) {
  const S = ssCfg(), Q = S && S.SANCT;
  if (!Q || !Q.ON || !Q.SHIELD || !src || !p || p.heli || !Q.SHIELD.includes(src)) return false;
  let pos; try { pos = v.GetAbsOrigin(); } catch (e) { return false; }
  return inOwnSanct(p.team, pos);
}
// B5: is pos too close to the enemy's spawn ring for a fire mission of this team?
function nearEnemyReserve(team, pos) {
  const S = ssCfg();
  if (!S || !(S.ARTY_KEEP > 0) || !pos || (team !== T && team !== CT)) return false;
  const c = ssRing(otherTeam(team));
  return !!c && Math.hypot(pos.x - c.x, pos.y - c.y) < S.ARTY_KEEP;
}
// B4: the deploy cover by spawn kind ("base", "pilot", "flag"), from deploy. Off: the old CONFIG.SPAWN_PROTECT for every kind.
function ssCover(p, kind) {
  const S = ssCfg(), C = S && S.COVER;
  p.protectBase = false; p.protectPilot = false; p.coverKind = kind;
  if (!C || !C.ON) { p.protectUntil = TNOW + CONFIG.SPAWN_PROTECT; return; }
  if (kind === "flag") { p.protectUntil = TNOW + C.FLAG; return; }
  if (kind === "pilot") { p.protectUntil = TNOW + C.PILOT; p.protectPilot = true; p.protectBase = true; return; }
  p.protectUntil = TNOW + C.BASE; p.protectBase = true;
}
// B4 every tick for every deployed player (bots too): the base cover ends when he leaves his own base zone, the pilot's when he boards.
// The first shot (90_main, humans) and the timer end it as before.
function tickCover(p, pos) {
  if (!p.protectUntil) { p.protectBase = false; p.protectPilot = false; return; }
  if (TNOW >= p.protectUntil) { p.protectUntil = 0; p.protectBase = false; p.protectPilot = false; return; }
  let why = "";
  if (p.protectPilot && p.heli) why = "board";
  else if (p.protectBase && pos && !inOwnBase(p.team, pos)) why = "left";
  if (!why) return;
  p.protectUntil = 0; p.protectBase = false; p.protectPilot = false;
  const k = why === "board" ? "coverBoard" : "coverLeft"; stats[k] = (stats[k] || 0) + 1;
}
// B1 every 8 ticks per deployed player (bots too): an enemy on foot inside the sanctuary disc round this side's spawn ring. true = killed
function tickSanctuary(p, pawn, pos) {
  const S = ssCfg(), Q = S && S.SANCT;
  if (!Q || !Q.ON || (p.team !== T && p.team !== CT)) return false;
  const et = otherTeam(p.team), c = ssRing(et), R = Q.R && Q.R[et];
  const last = p.sanctAt || TNOW; p.sanctAt = TNOW;
  if (p.sanctT === undefined || p.sanctT === null) p.sanctT = Q.WARN;
  const inside = !!c && R > 0 && !!pos && p.deployed && !p.heli && p.mount < 0 && !p.board && Math.hypot(pos.x - c.x, pos.y - c.y) < R;
  if (!inside) {
    if (p.sanctIn) { p.sanctIn = false; p.sanctOutAt = TNOW; }
    if (p.sanctT < Q.WARN && TNOW - (p.sanctOutAt || 0) >= Q.RESET) { p.sanctT = Q.WARN; stats.sanctResets = (stats.sanctResets || 0) + 1; }
    return false;
  }
  if (!p.sanctIn) { p.sanctIn = true; p.sanctShown = -1; stats.sanctEntries = (stats.sanctEntries || 0) + 1; }
  else p.sanctT -= Math.min(0.5, Math.max(0, TNOW - last));
  if (p.sanctT <= 0) {
    p.sanctT = Q.WARN; p.sanctIn = false; p.sanctOutAt = TNOW; p.sanctShown = -1;
    stats.sanctKills = (stats.sanctKills || 0) + 1;
    scriptKill(pawn, undefined, "sanctuary");
    return true;
  }
  const n = Math.ceil(p.sanctT);
  if (n !== p.sanctShown) { p.sanctShown = n; toast(p, Q.TEXT + n, 1.2); }
  return false;
}
// B6 / B7, once a tick from think (both off by default)
let ssFieldAt = 0;
function tickSpawnSafe(dt) {
  tickWire(); tickRopes();                        // (playtest 10, 47_wire.js) the barbed wire's cuts, the ropes
  const S = ssCfg(); if (!S) return;
  const A = S.AA;
  if (A && A.ON) {
    for (const h of allHelis) {
      if (!h.ent || h.locked || h.state === "dead" || h.state === "crashing" || h.state === "parked") { h.aaT = 0; continue; }
      const b = ssBase(otherTeam(h.team)), agl = h.pos.z - (h.gz === undefined ? h.pos.z : h.gz);
      const over = !!b && Math.hypot(h.pos.x - b.x, h.pos.y - b.y) <= b.r + A.R_ADD && agl < A.AGL;
      if (!over) { h.aaT = 0; h.aaWarned = false; continue; }
      h.aaT = (h.aaT || 0) + dt;
      if (!h.aaWarned) { h.aaWarned = true; for (const s of h.seats) if (s.slot >= 0) toastSlot(s.slot, A.WARN, 2.5); }
      if (h.aaT >= A.AFTER) { damageHeli(h, A.DPS * dt, -1, "aa"); stats.baseAA = (stats.baseAA || 0) + A.DPS * dt; }
    }
  }
  const F = S.FIELD;
  if (F && F.ON && TNOW >= ssFieldAt) {
    const every = Math.max(1, F.EVERY || 60), first = !ssFieldAt;
    ssFieldAt = TNOW + every;
    if (first) return;
    for (const r of roster) {
      const p = r.p;
      if (!r.alive || !p || !p.deployed || p.heli || (r.team !== T && r.team !== CT) || game.phase !== "battle") continue;
      if (!flags.some((f) => f.owner !== r.team && dist2(r.pos, f.pos) < F.R)) continue;
      stats.fieldDeeds = (stats.fieldDeeds || 0) + 1;
      reqEarn(p, "field"); srvEvent(p, "field");
    }
  }
}
