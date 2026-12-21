// ------------------------------------------------------------------ 40_arty: fire missions, the gun sight, laying, loading, shells, counter-battery
// Overhaul 4 (docs/OVERHAUL_4.md 2): the gun is the station and anyone on the side may use it. E at a gun seats the soldier at its
// sight (mv_gunseat_<tg>_<k>; a point beside the breech until the map has it): the map of THIS gun, WASD moves the reticle, R jumps to
// the next mark, MOUSE1 lays the gun on it and fires as soon as it is laid (the T launcher ripples its rail), MOUSE2 switches HE /
// SMOKE on the howitzer (beehive is chosen by itself at short range) or leaves the T launcher, E leaves. While someone sits at the
// sight the gun loads itself from its ready rack (ARTY.AUTO_LOAD); a second soldier loads by hand at once (E TAKE ROUND, E LOAD).
// The FDC tables are set dressing. Bots: the AI director's crewman (role "artillery", aiRole "crew") works the same loop.
const guns = { 2: [], 3: [] };
const missions = { 2: [], 3: [] };     // fire missions called by that team's players
const flashes = { 2: [], 3: [] };      // enemy gun flashes that team's board shows
const shells = [];
const boardPos = { 2: undefined, 3: undefined };
let missionSeq = 0;
const BOARD_EXT = Number.isFinite(HUDDATA.board_ext) ? HUDDATA.board_ext : CONFIG.BOARD.EXT;
const BOARD_STEPS = Number.isFinite(HUDDATA.board_steps) ? HUDDATA.board_steps : CONFIG.BOARD.STEPS;

function loadGuns() {
  const A = CONFIG.ARTY;
  for (const team of TEAMS) {
    guns[team] = []; missions[team] = []; flashes[team] = [];
    const tg = tagOf(team), lay = LAYOUT[tg];
    boardPos[team] = posOf("mv_board_" + tg);
    for (let k = 0; k < Math.min(A.GUNS[team], lay && Array.isArray(lay.guns) && lay.guns.length ? lay.guns.length : A.GUNS[team]); k++) {
      const tag = tg + "_" + (k + 1);
      const car = need("mv_gun_" + tag), tube = need("mv_tube_" + tag), round = team === T ? need("mv_round_t_" + (k + 1)) : undefined;
      const pos = car ? car.GetAbsOrigin() : v3(lay.guns[k] ? lay.guns[k][0] : lay.centre[0], lay.guns[k] ? lay.guns[k][1] : lay.centre[1], lay.z);
      const yaw0 = car ? car.GetAbsAngles().yaw : Math.atan2(-pos.y, -pos.x) * R2D;
      const gm = LAYOUT.models && LAYOUT.models[team === T ? "rocket" : "howitzer"];      // the map's gun model (tools/mv_models.py)
      let tubeOff = gm && Array.isArray(gm.trunnion) && gm.trunnion.length === 3 && gm.trunnion.every(Number.isFinite) ? gm.trunnion : [0, 0, 40];
      if (tube) { const o = toLocal(pos, angleBasis({ pitch: 0, yaw: yaw0, roll: 0 }), tube.GetAbsOrigin()); if (Math.hypot(o[0], o[1], o[2]) < 300) tubeOff = o; }
      need("mv_gun_snd_" + tag); need("mv_gun_fx_" + tag);
      guns[team].push({ team, k, tag, pos, ent: car, tube, round, rack: posOf("mv_rack_" + tag), seat: gunSeat(team, tag, pos, yaw0), tubeOff,
                        yaw: yaw0, pitch: 0, yaw0, target: null, mission: -1, lay: "idle", fromYaw: yaw0, fromPitch: 0, toYaw: yaw0, toPitch: 0, layStart: 0, layEnd: 0,
                        loaded: [], loader: -1, aimer: -1, crew: [], disabledUntil: 0, puffAt: 0, recoilAt: -99, cooldown: 0, salvo: 0, salvoAt: 0, salvoBy: -1,
                        impacts: [], ai: null, sentYaw: NaN, sentPitch: NaN, sentRec: NaN, roundShown: false, extraSigma: 0, graceUntil: 0,
                        pick: team === T ? "rocket" : "he", autoAt: 0, fireBy: -1 });     // overhaul 4: the round picked at the sight, the next self-load, fire when laid
    }
  }
  shells.length = 0;
}
function gunDisabled(g) { return TNOW < g.disabledUntil; }
// the sight seat beside the breech: mv_gunseat_<tag> (overhaul 4 world), else ARTY.SEAT_OFF in the gun's own frame at load
function gunSeat(team, tag, pos, yaw0) {
  const e = ent("mv_gunseat_" + tag);
  if (e) { try { return { pos: e.GetAbsOrigin(), ang: e.GetAbsAngles() }; } catch (err) {} }
  const o = (CONFIG.ARTY.SEAT_OFF && CONFIG.ARTY.SEAT_OFF[team]) || [-40, 95, 0], sp = local(pos, angleBasis({ pitch: 0, yaw: yaw0, roll: 0 }), [o[0], o[1], 0]);
  return { pos: v3(sp.x, sp.y, pos.z + (o[2] || 0)), ang: { pitch: 0, yaw: yaw0, roll: 0 } };
}
// someone works the gun: a soldier at its sight, or the AI director's crewman on it. Only a manned gun loads itself.
function manned(g) {
  if (g.aimer >= 0) return true;
  for (const s of g.crew) { const q = players.get(s); if (q && q.bot && q.aiRole === "crew" && q.deployed) return true; }
  return false;
}
// the round that leaves the tube: HE inside BEEHIVE.RANGE becomes beehive (direct fire) on the howitzer
function roundOf(g, type, range) {
  const B = CONFIG.ARTY.BEEHIVE;
  return type === "he" && g.team !== T && B && B.AUTO !== false && Number.isFinite(range) && range <= B.RANGE ? "beehive" : type;
}
function tubePose(g, rec) {
  const B = angleBasis({ pitch: 0, yaw: g.yaw, roll: 0 });
  const axis = dirOf({ pitch: -g.pitch, yaw: g.yaw, roll: 0 });
  return { pos: vadd(local(g.pos, B, g.tubeOff), axis, -rec), ang: { pitch: -g.pitch, yaw: g.yaw, roll: 0 }, axis };
}
function placeGun(g, rec, snap) {
  const showRound = !!g.round && g.loaded.length > 0;
  if (!snap && Math.abs(g.yaw - g.sentYaw) < 0.02 && Math.abs(g.pitch - g.sentPitch) < 0.02 && Math.abs(rec - g.sentRec) < 0.05 && showRound === g.roundShown) return;
  const yawMoved = g.yaw !== g.sentYaw;
  g.sentYaw = g.yaw; g.sentPitch = g.pitch; g.sentRec = rec;
  const tp = tubePose(g, rec);
  try {
    if (g.ent && (yawMoved || snap)) g.ent.Move({ angles: { pitch: 0, yaw: g.yaw, roll: 0 } });
    if (g.tube) g.tube.Move({ position: tp.pos, angles: tp.ang });
    if (g.round) {
      if (showRound) { const rp = vadd(tp.pos, tp.axis, 20); if (g.roundShown) g.round.Move({ position: rp, angles: tp.ang }); else g.round.Teleport({ position: rp, angles: tp.ang }); }
      else if (g.roundShown) parkEnt(g.round, 60 + g.k);
      g.roundShown = showRound;
    }
  } catch (e) {}
}
function setTarget(g, target, missionId) {
  const A = CONFIG.ARTY;
  const range = dist2(g.pos, target), yawTo = Math.atan2(target.y - g.pos.y, target.x - g.pos.x) * R2D;
  const direct = roundOf(g, g.loaded.length ? g.loaded[g.loaded.length - 1] : g.pick, range) === "beehive";
  const elev = direct ? 1 : A.ELEV_MIN + (A.ELEV_MAX - A.ELEV_MIN) * clampN(range / A.RANGE_MAX, 0, 1);
  const turn = Math.max(Math.abs(wrap180(yawTo - g.yaw)), Math.abs(elev - g.pitch));
  g.target = { x: target.x, y: target.y, z: target.z || 0, range }; g.mission = missionId === undefined ? -1 : missionId;
  g.fromYaw = g.yaw; g.fromPitch = g.pitch; g.toYaw = g.yaw + wrap180(yawTo - g.yaw); g.toPitch = elev;
  g.layStart = TNOW; g.layEnd = TNOW + clampN(turn / A.LAY_RATE, A.LAY_MIN, A.LAY_MAX); g.lay = "laying";
}
function sigmaOf(g, range) { const S = CONFIG.ARTY.SIGMA[g.team]; return S[0] + S[1] * range + g.extraSigma; }
// why the gun cannot fire now ("" = it can): one state word for the sight (overhaul 4: never an instruction)
function fireBlock(g) {
  if (gunDisabled(g)) return "OUT";
  if (g.salvo > 0) return "FIRING";
  if (!g.loaded.length || TNOW < g.cooldown) return "LOADING";
  if (!g.target) return "NO TARGET";
  if (g.lay !== "laid") return "LAYING";
  return "";
}
function fireGun(g, firerSlot) {
  if (fireBlock(g)) return false;
  const A = CONFIG.ARTY;
  g.fireBy = -1;
  if (g.team === T) { g.salvo = g.loaded.length; g.salvoAt = TNOW; g.salvoBy = firerSlot; }
  else fireRound(g, g.loaded.pop(), firerSlot);
  g.cooldown = TNOW + A.COOLDOWN + (g.team === T ? g.salvo * A.SALVO_INTERVAL : 0);
  if (g.loaded.length < A.MAX_LOAD[g.team] && !g.autoAt) g.autoAt = g.cooldown + autoLoadTime(g);
  return true;
}
function autoLoadTime(g) { const L = CONFIG.ARTY.AUTO_LOAD || {}; return Number.isFinite(L[g.team]) ? L[g.team] : 5; }
function fireRound(g, type0, firerSlot) {
  const A = CONFIG.ARTY, tg = g.target, type = roundOf(g, type0, tg ? tg.range : NaN);
  fire("mv_gun_snd_" + g.tag, "StartSound");
  fire("mv_gun_fx_" + g.tag, "Stop"); fire("mv_gun_fx_" + g.tag, "Start", undefined, 0.02);
  g.recoilAt = TNOW;
  const fp = players.get(firerSlot); if (fp) fp.fired++;
  stats.fired++;
  // the enemy board sees the flash a few seconds later
  const fl = flashes[otherTeam(g.team)];
  const old = fl.findIndex((f) => f.gun === g); if (old >= 0) fl.splice(old, 1);
  fl.push({ x: g.pos.x, y: g.pos.y, z: g.pos.z, from: TNOW + A.FLASH_DELAY, until: TNOW + A.FLASH_DELAY + A.FLASH_TIME, gun: g });
  if (fl.length > A.FLASH_MAX) fl.shift();
  const loader = g.loader;
  if (!g.loaded.length) g.loader = -1;
  if (type === "beehive") { fireBeehive(g, firerSlot); return; }
  const sig = sigmaOf(g, tg.range);
  const x = clampN(tg.x + gauss() * sig, -AIRX, AIRX), y = clampN(tg.y + gauss() * sig, -AIRY, AIRY);
  const t = TNOW + A.FLIGHT_BASE + tg.range * A.FLIGHT_PER_UNIT;
  const m = missionById(g.team, g.mission);
  if (m) { m.until = Math.max(m.until, t + A.MISSION.ASSIST_TIME); if (!m.shot) { m.shot = true; if (fp) fp.missions++; toastSlot(m.owner, "SHOT", 2.5); } }
  shells.push({ team: g.team, g, firer: firerSlot, loader, fo: m ? m.owner : -1, mission: m ? m.id : -1, x, y, t, type, whistled: false, ent: undefined, ei: 0, from: v3(g.pos.x, g.pos.y, g.pos.z + 60) });
}
function fireBeehive(g, firerSlot) {
  const B = CONFIG.ARTY.BEEHIVE, firer = creditOf(firerSlot, g.team);
  // direct fire AT the locked point (men coming up the slope are below the gun: a level cone went over their heads)
  const m0 = v3(g.pos.x, g.pos.y, g.pos.z + 50), tg = g.target;
  const dir = tg && Number.isFinite(tg.z) && dist2(tg, g.pos) > 60 ? vnorm(vsub(v3(tg.x, tg.y, tg.z + 40), m0)) : dirOf({ pitch: 0, yaw: g.yaw, roll: 0 });
  const muzzle = vadd(m0, dir, 70), cosC = Math.cos(B.CONE * 0.5 * D2R);
  stats.beehiveShots++;
  for (let k = 0; k < 5; k++) { const s = B.CONE * 0.5 * D2R * 0.6; tracer(muzzle, vnorm(v3(dir.x + gauss() * s, dir.y + gauss() * s, dir.z + gauss() * s * 0.3)), B.RANGE); }
  for (const r of roster) {
    if (!r.alive || r.team === g.team || r.seated || !r.p.deployed) continue;
    const chest = v3(r.pos.x, r.pos.y, r.pos.z + 40), v = vsub(chest, muzzle), d = vlen(v);
    if (d > B.RANGE || d < 1 || vdot(v, dir) / d < cosC) continue;
    let tr; try { tr = Instance.TraceLine({ start: muzzle, end: chest, ignoreEntity: hitIgnore, ignorePlayers: true }); } catch (e) {}
    if (tr && tr.didHit && tr.fraction < 0.98) continue;
    hurt(r.pawn, B.DAMAGE, firer, CSDamageTypes.BULLET, "arty");
    stats.beehive++;
  }
  for (const h of allHelis) {
    if (h.team === g.team || h.state === "dead") continue;
    const v = vsub(heliCentre(h), muzzle), d = vlen(v);
    if (d <= B.RANGE && d > 1 && vdot(v, dir) / d >= cosC) damageHeli(h, B.HELI, firerSlot, "arty");
  }
}
function tickGun(g, dt) {
  const A = CONFIG.ARTY;
  if (gunDisabled(g)) {
    if (TNOW >= g.puffAt) { g.puffAt = TNOW + A.DISABLE_PUFF; puff(v3(g.pos.x, g.pos.y, g.pos.z + 30)); }
  } else {
    if (g.disabledUntil) { g.disabledUntil = 0; g.graceUntil = TNOW + A.REPAIR_GRACE; }
    if (g.lay === "laying") {
      const f = clampN((TNOW - g.layStart) / Math.max(0.01, g.layEnd - g.layStart), 0, 1), e = f * f * (3 - 2 * f);
      g.yaw = g.fromYaw + (g.toYaw - g.fromYaw) * e; g.pitch = g.fromPitch + (g.toPitch - g.fromPitch) * e;
      if (f >= 1) { g.lay = "laid"; g.yaw = wrap180(g.yaw); }
    }
    // overhaul 4: a manned gun loads itself from its ready rack (one round per AUTO_LOAD s); an unmanned one waits
    if (g.aimer >= 0 && !players.has(g.aimer)) g.aimer = -1;
    if (manned(g) && g.salvo === 0 && g.loaded.length < A.MAX_LOAD[g.team]) {
      if (!g.autoAt) g.autoAt = Math.max(TNOW, g.cooldown) + autoLoadTime(g);
      else if (TNOW >= g.autoAt) {
        g.loaded.push(g.pick); g.autoAt = 0; stats.autoLoads = (stats.autoLoads || 0) + 1;
        fire("mv_gun_load_snd_" + g.tag, "StartSound");             // optional: the breech / rail sound when the map has it
        if (g.target && g.lay === "laid" && g.team !== T) setTarget(g, g.target, g.mission);     // beehive lays flat, HE / smoke elevate
      }
    } else if (!manned(g)) g.autoAt = 0;
    // MOUSE1 at the sight while it was still laying or loading: it fires as soon as it can, with what is loaded (one rule, fix pass:
    // a held shot used to wait for a full rail on the launcher while a click on a laid gun fired at once)
    if (g.fireBy >= 0 && !fireBlock(g)) { const by = g.fireBy; if (players.has(by) && (g.aimer === by || g.crew.includes(by))) fireGun(g, by); else g.fireBy = -1; }
    if (g.salvo > 0 && TNOW >= g.salvoAt) {
      g.salvo--; g.salvoAt = TNOW + A.SALVO_INTERVAL;
      if (g.loaded.length && g.target) fireRound(g, g.loaded.pop(), g.salvoBy); else g.salvo = 0;
    }
  }
  const r = (TNOW - g.recoilAt) / A.RECOIL_TIME;
  const rec = r >= 1 || r < 0 ? 0 : A.RECOIL * (r < 0.12 ? r / 0.12 : 1 - (r - 0.12) / 0.88);
  placeGun(g, rec, false);
}
function disableGun(g, bySlot, src) {
  const A = CONFIG.ARTY;
  if (TNOW < g.graceUntil) return;                // just repaired: the crew gets a chance to shoot back
  if (gunDisabled(g)) return;                     // already out: more hits do not add time
  stats.gunsDisabled++; stats.gunsDisabledBy[src || "arty"] = (stats.gunsDisabledBy[src || "arty"] || 0) + 1;
  const q = players.get(bySlot);
  if (q && q.team !== g.team) { q.merit++; toast(q, "ENEMY GUN DOWN", 2.5); reqEarn(q, CONFIG.REQ.GUN, "gun"); }
  const what = g.team === T ? "rocket launcher " : "howitzer ";
  feed(g.team, "Our " + what + (g.k + 1) + " is knocked out", "bad", false);
  feed(otherTeam(g.team), "Enemy " + what + "knocked out", "good", false);
  g.disabledUntil = TNOW + A.DISABLE_TIME; g.puffAt = TNOW; g.salvo = 0; g.fireBy = -1; g.autoAt = 0;
  if (g.lay === "laying") { g.lay = "idle"; g.target = null; }
  if (g.aimer >= 0) { const q = players.get(g.aimer); if (q && q.board) { toast(q, "GUN KNOCKED OUT", 2.5); leaveBoard(q, pawnOf(q.slot)); } }
}

// ------------------------------------------------------------------ shells in flight, impacts, blast damage
function tickShells() {
  const A = CONFIG.ARTY;
  for (let i = shells.length - 1; i >= 0; i--) {
    const sh = shells[i], left = sh.t - TNOW;
    if (!sh.whistled && left <= A.WHISTLE) {
      sh.whistled = true;
      const w = (pool.boom % CONFIG.POOL.BOOM) + 1, e = need("mv_whistle_snd_" + w);
      if (e) { try { e.Teleport({ position: v3(sh.x, sh.y, approxGround(sh.x, sh.y) + 300) }); } catch (err) {} fire("mv_whistle_snd_" + w, "StartSound"); }
    }
    if (left <= A.FALL_TIME && left > 0) {      // the visible round coming down
      if (!sh.ent) { sh.ei = 7 + (pool.shell++ % Math.max(1, CONFIG.POOL.SHELL - 6)); sh.ent = need("mv_shell_" + sh.ei); sh.z = groundZ(sh.x, sh.y); sh.first = true; }
      if (sh.ent) {
        const f = left / A.FALL_TIME, pos = v3(sh.x + (sh.from.x - sh.x) * f * 0.08, sh.y + (sh.from.y - sh.y) * f * 0.08, sh.z + A.FALL_HEIGHT * f);
        try { if (sh.first) { sh.ent.Teleport({ position: pos, angles: { pitch: 75, yaw: Math.atan2(sh.y - sh.from.y, sh.x - sh.from.x) * R2D, roll: 0 } }); sh.first = false; } else sh.ent.Move({ position: pos }); } catch (err) {}
      }
    }
    if (left <= 0) { shells.splice(i, 1); if (sh.ent) parkEnt(sh.ent, 70 + sh.ei); impactShell(sh); }
  }
}
function impactShell(sh) {
  const A = CONFIG.ARTY;
  const z = sh.z !== undefined ? sh.z : groundZ(sh.x, sh.y), pos = v3(sh.x, sh.y, z + 8);
  stats.shells++;
  const g = sh.g;
  if (g) { g.impacts.unshift({ x: sh.x, y: sh.y }); if (g.impacts.length > A.IMPACTS_SHOWN) g.impacts.length = A.IMPACTS_SHOWN; }
  const m = missionById(sh.team, sh.mission);
  if (m) { m.splashAt = TNOW; toastSlot(m.owner, "SPLASH", 2.5); }
  if (sh.type === "smoke") {
    const i = (pool.smoke++ % CONFIG.POOL.SMOKE) + 1, e = need("mv_smoke_fx_" + i);
    for (let k = smokes.length - 1; k >= 0; k--) if (smokes[k].i === i) smokes.splice(k, 1);
    if (e) { try { e.Teleport({ position: pos }); } catch (err) {} fire("mv_smoke_fx_" + i, "Stop"); fire("mv_smoke_fx_" + i, "Start", undefined, 0.02); }
    smokes.push({ pos: v3(sh.x, sh.y, z + 70), until: TNOW + A.SMOKE_TIME, i });
    stats.smokes++;
    puff(pos);
    return;
  }
  const hits = blast({ pos, radius: A.HE_RADIUS, damage: A.HE_DAMAGE, team: sh.team, slot: sh.firer, loader: sh.loader, fo: sh.fo, cover: A.COVER,
                       heliRadius: A.HELI_RADIUS, heliDamage: A.HELI_DAMAGE, gunRadius: A.DISABLE_RADIUS, src: "arty" });
  stats.shellHits += hits;
  if (sh.mission >= 0) { stats.missionShells++; stats.missionHits += hits; }
  if (hits) { const fp = players.get(sh.firer); if (fp && fp.team === sh.team) fp.hits += hits; }
}
// the attacker entity for a scripted hit: the live pawn, else the controller (dead firers keep their kills). team = the side the
// shot was fired for: a slot that changed hands or sides since gets no credit (and deals no team kill): the hit is the world's.
function creditOf(slot, team) {
  if (slot === undefined || slot < 0) return undefined;
  if (team) { const q = players.get(slot); if (!q || q.team !== team) return undefined; }
  const c = Instance.GetPlayerController(slot); if (!c) return undefined;
  const pw = live(c.GetPlayerPawn());
  let alive = false; try { alive = !!pw && pw.IsAlive(); } catch (e) {}
  return alive ? pw : c;
}
// an explosion: effects, damage to the other team's infantry (helpers get a non-lethal share first = assists), helicopters, enemy guns
function blast(o) {
  const A = CONFIG.ARTY;
  if (!o.quiet) effects(o.pos, false);
  const firer = creditOf(o.slot, o.team), src = o.src || "arty";
  const helpers = [];
  if (o.loader >= 0 && o.loader !== o.slot) helpers.push(creditOf(o.loader, o.team));
  if (o.fo >= 0 && o.fo !== o.slot && o.fo !== o.loader) helpers.push(creditOf(o.fo, o.team));
  let hits = 0;
  for (const r of roster) {
    if (!r.alive || r.seated || !r.p.deployed) continue;
    if (r.team === o.team && !A.FRIENDLY_SPLASH) continue;
    const chest = v3(r.pos.x, r.pos.y, r.pos.z + 40), d = dist3(chest, o.pos);
    if (d > o.radius) continue;
    let k = Math.pow(1 - d / o.radius, 1.2);
    if (o.cover) {
      let tr; try { tr = Instance.TraceLine({ start: v3(o.pos.x, o.pos.y, o.pos.z + 16), end: chest, ignoreEntity: hitIgnore, ignorePlayers: true }); } catch (e) {}
      if (tr && tr.didHit && tr.fraction < 0.98) k *= o.cover;
    }
    let dmg = o.damage * k;
    if (dmg < 1) continue;
    hits++;
    for (const hp of helpers) {
      if (!hp) continue;
      let health = 100; try { health = r.pawn.GetHealth(); } catch (e) {}
      const share = Math.floor(Math.min(Math.max(A.SHARE_MIN, dmg * A.SHARE_FRAC), health - 1, dmg - 1));
      if (share >= 1) { hurt(r.pawn, share, hp, CSDamageTypes.BLAST, src); dmg -= share; }
    }
    let alive = false; try { alive = r.pawn.IsAlive(); } catch (e) {}
    if (alive) hurt(r.pawn, dmg, firer, CSDamageTypes.BLAST, src);
  }
  if (o.heliRadius > 0) for (const h of allHelis) {
    if (h.team === o.team || h.state === "dead" || h === o.skipHeli) continue;
    if (dist3(heliCentre(h), o.pos) < o.heliRadius) damageHeli(h, o.heliDamage, o.slot, src);
  }
  if (o.gunRadius > 0) for (const g of guns[otherTeam(o.team)] || []) {
    if (dist2(g.pos, o.pos) < o.gunRadius && Math.abs(g.pos.z - o.pos.z) < 300) disableGun(g, o.slot, src);
  }
  return hits;
}

// ------------------------------------------------------------------ fire missions (called from the field)
function missionById(team, id) { if (id < 0) return undefined; return (missions[team] || []).find((m) => m.id === id); }
function markerName(m) { return "mv_marker_" + ((m.team === T ? 0 : CONFIG.ARTY.MISSION.PER_TEAM) + m.idx + 1); }
function dropMission(team, i) {
  const m = missions[team][i];
  parkEnt(ent(markerName(m)), 80 + m.idx + (team === T ? 0 : 5));
  missions[team].splice(i, 1);
}
function callMission(p, pos) {
  const M = CONFIG.ARTY.MISSION, list = missions[p.team];
  const mine = list.findIndex((m) => m.owner === p.slot); if (mine >= 0) dropMission(p.team, mine);
  if (list.length >= M.PER_TEAM) { toast(p, "FIRE NET FULL", 2.5); return false; }
  let idx = 0; while (list.some((m) => m.idx === idx)) idx++;
  const m = { id: ++missionSeq, team: p.team, owner: p.slot, x: pos.x, y: pos.y, z: pos.z, until: TNOW + M.TIME, splashAt: -99, idx, shot: false, at: TNOW };
  list.push(m);
  const e = need(markerName(m)); if (e) { try { e.Teleport({ position: v3(pos.x, pos.y, pos.z + 3), angles: { pitch: 0, yaw: 0, roll: 0 } }); } catch (err) {} }
  stats.missions++;
  // fix pass: nobody at any gun of the side = nobody will fire it: say so instead of promising a shot, and call the soldiers near the guns
  const crewed = (guns[p.team] || []).some((g) => !gunDisabled(g) && manned(g));
  toast(p, crewed ? "MISSION SENT" : "SENT - NO GUN CREW", 2.5);
  if (!crewed) stats.missionsNoCrew = (stats.missionsNoCrew || 0) + 1;
  for (const q of players.values()) {
    if (q.team !== p.team || q === p || q.bot) continue;
    if (q.board) { toast(q, "NEW MISSION  R", 2.5); continue; }           // the soldiers at a gun sight
    if (crewed || !q.deployed || q.heli || q.mount) continue;
    const pw = pawnOf(q.slot); let o; try { o = pw && pw.GetAbsOrigin(); } catch (e) {}
    if (o && (guns[p.team] || []).some((g) => !gunDisabled(g) && dist2(o, g.pos) < 1200)) toast(q, "FIRE MISSION  E AT GUN", 3);
  }
  return true;
}
function tickMissions() {
  for (const team of TEAMS) {
    const list = missions[team];
    for (let i = list.length - 1; i >= 0; i--) if (TNOW >= list[i].until) dropMission(team, i);
    const fl = flashes[team];
    for (let i = fl.length - 1; i >= 0; i--) { if (TNOW >= fl[i].until) fl.splice(i, 1); else if (!fl[i].seen && TNOW >= fl[i].from) { fl[i].seen = true; stats.flashes++; } }
  }
}
// an enemy died near a mark that was just shelled: the observer gets the credit (merit raises the chance of an air slot)
function missionAssist(victimTeam, pos) {
  const M = CONFIG.ARTY.MISSION;
  for (const m of missions[otherTeam(victimTeam)] || []) {
    if (TNOW - m.splashAt > M.ASSIST_TIME || dist2(m, pos) > M.ASSIST_RADIUS) continue;
    const q = players.get(m.owner); if (q && q.team === m.team) { q.merit++; stats.foAssists++; toast(q, "MISSION ASSIST", 2.5); reqEarn(q, CONFIG.REQ.FO_ASSIST, "fo"); }
  }
}
// hold USE on open ground: returns the prompt while holding
function tickObserver(p, pawn, dt, held) {
  const M = CONFIG.ARTY.MISSION;
  if (!(held & CSInputs.USE)) { if (p.holdKind === "mission" || p.holdKind === "done") { p.holdKind = ""; p.holdT = 0; } return ""; }
  if (p.holdKind === "done" || (p.holdKind && p.holdKind !== "mission")) return "";
  p.holdKind = "mission"; p.holdT += dt;
  if (p.holdT < M.HOLD) return p.holdT > 0.3 ? "FIRE MISSION" : "";
  p.holdKind = "done"; p.holdT = 0;
  const eye = eyeOf(pawn), dir = dirOf(eye);
  let from; try { from = pawn.GetEyePosition(); } catch (e) {}
  if (!finiteV(from)) { const o = pawn.GetAbsOrigin(); from = v3(o.x, o.y, o.z + 60); }
  let tr; try { tr = Instance.TraceLine({ start: from, end: vadd(from, dir, M.MAX_DIST), ignoreEntity: hitIgnore, ignorePlayers: true }); } catch (e) {}
  if (!tr || !tr.didHit) { toast(p, "AIM AT THE GROUND", 2); return ""; }
  const d = tr.fraction * M.MAX_DIST;
  if (d < M.MIN_DIST) { toast(p, "TOO CLOSE", 2); return ""; }
  if (tr.normal && tr.normal.z < 0.5) { toast(p, "AIM AT OPEN GROUND", 2); return ""; }
  if (!inBand(tr.end, 0)) { toast(p, "OUT OF RANGE", 2); return ""; }
  if (smokeBlocks(from, tr.end)) { stats.smokeBlocked++; toast(p, "NO LINE OF SIGHT", 2); return ""; }
  callMission(p, tr.end);
  return "";
}

// ------------------------------------------------------------------ the gun sight (overhaul 4: one gun's map at the gun; was the shared FDC board)
function boardToWorld(u, v) { return { x: u * 2 * BOARD_EXT - BOARD_EXT, y: BOARD_EXT - v * 2 * BOARD_EXT }; }
function worldToBoard(x, y) { return { u: clampN((x + BOARD_EXT) / (2 * BOARD_EXT), 0, 0.9999), v: clampN((BOARD_EXT - y) / (2 * BOARD_EXT), 0, 0.9999) }; }
function boardMarks(team) {            // what RELOAD cycles through: missions (newest first), then visible flashes
  const out = [];
  for (const m of missions[team].slice().sort((a, b) => b.at - a.at)) out.push({ kind: "msn", x: m.x, y: m.y, z: m.z, id: m.id, m });
  for (const f of flashes[team]) if (TNOW >= f.from) out.push({ kind: "flash", x: f.x, y: f.y, z: f.z, id: -1, m: null });
  return out;
}
// the four fields the sight shows (OVERHAUL_4 2 "Sight map text"): state word, round, range in metres, missions waiting.
// drawBoard (70_hud.js, HUD track) may use it; nothing here draws.
function sightFields(p, g) {
  const A = CONFIG.ARTY, w = boardToWorld(p.u, p.v), range = dist2(g.pos, w), why = fireBlock(g);
  const state = why === "LOADING" && g.loaded.length < A.MAX_LOAD[g.team] && g.autoAt ? "LOADING " + Math.max(1, Math.ceil(g.autoAt - TNOW)) : why || "READY";
  const round = g.team === T ? g.loaded.length + " RKT" : (A.SHELL_NAME[roundOf(g, g.pick, range)] || g.pick.toUpperCase());
  return { state, round, range: Math.round(range * 0.0254) + " M", missions: missions[g.team].length ? missions[g.team].length + " MSN" : "" };
}
function enterBoard(p, pawn, g) {
  if (!g || gunDisabled(g)) return false;
  if (g.aimer >= 0 && g.aimer !== p.slot) {
    const q = players.get(g.aimer);
    if (q && q.board) return false;                          // a soldier is at this sight
    g.aimer = -1;
  }
  // the AI crewman gives the gun to a human (review 3 rule, kept): he goes back to the infantry
  for (const s of g.crew.slice()) { const q = players.get(s); if (q && q.bot && !p.bot && typeof aiRelease === "function") { aiRelease(q, true); stats.crewReleased++; } }
  dropCarryCheck(p);
  g.aimer = p.slot; p.board = true; p.crew = g.k; p.msnSel = -1;
  stow(pawn, true);                                          // (integration, C16) bare: MOUSE1 on the board swung the knife into the table

  if (g.seat) { try { pawn.Teleport({ position: v3(g.seat.pos.x, g.seat.pos.y, g.seat.pos.z + 4), velocity: v3(0, 0, 0) }); pawn.SetEyeAngles({ pitch: 8, yaw: g.yaw, roll: 0 }); } catch (e) {} }
  freeze(p, pawn, true);
  try { pawn.Teleport({ velocity: v3(0, 0, 0) }); } catch (e) {}
  // the reticle starts on the newest fire mission, else on this gun's last target, else a third of the way to the valley's middle
  const marks = boardMarks(p.team), first = marks.length && marks[0].kind === "msn" ? marks[0] : null;
  const s = first ? worldToBoard(first.x, first.y) : g.target ? worldToBoard(g.target.x, g.target.y) : worldToBoard(g.pos.x * 0.3, g.pos.y * 0.3);
  if (first) p.msnSel = 0;
  p.u = s.u; p.v = s.v;
  stats.sightUses = (stats.sightUses || 0) + 1;
  // (fix pass: the one-time hint queued here only showed after he left the sight; the sight's footer carries the keys instead, 70_hud drawBoard)
  return true;
}
function leaveBoard(p, pawn) {
  p.board = false;
  const g = guns[p.team] && guns[p.team][p.crew];
  if (g && g.aimer === p.slot) { g.aimer = -1; g.fireBy = g.fireBy === p.slot ? -1 : g.fireBy; }
  if (p.role !== "artillery") p.crew = -1;                     // (a human's crew index means only "at this sight" since overhaul 4)
  let alive = false; try { alive = !!pawn && pawn.IsAlive(); } catch (e) {}
  if (alive) { freeze(p, pawn, false); equip(p, pawn, false); }
  hClass(p, "mv_board", "show", false);
}
function tickBoard(p, pawn, dt, pressed, held) {
  const g = guns[p.team] && guns[p.team][p.crew], C = CONFIG.BOARD;
  if (!g || gunDisabled(g)) { leaveBoard(p, pawn); return; }
  const st = ((held & CSInputs.WALK) ? C.FINE : C.SPEED) * dt / BOARD_STEPS;
  if (held & CSInputs.FORWARD) p.v -= st;
  if (held & CSInputs.BACK) p.v += st;
  if (held & CSInputs.LEFT) p.u -= st;
  if (held & CSInputs.RIGHT) p.u += st;
  p.u = clampN(p.u, 0, 0.9999); p.v = clampN(p.v, 0, 0.9999);
  const w = boardToWorld(p.u, p.v);
  if (pressed & CSInputs.RELOAD) {
    const marks = boardMarks(p.team);
    if (!marks.length) toast(p, "NO MARKS", 1.5);
    else { p.msnSel = (p.msnSel + 1) % marks.length; const m = marks[p.msnSel], s = worldToBoard(m.x, m.y); p.u = s.u; p.v = s.v; }
  }
  // MOUSE2: the howitzer's next round HE <-> SMOKE (the one in the breech too: what the sight says is what fires); nothing on the T launcher
  // (fix pass: it used to leave the sight there, while on the howitzer it swapped the round: E is the only way off both)
  if ((pressed & CSInputs.ATTACK2) && g.team !== T) {
    const types = CONFIG.ARTY.SHELLS[g.team].filter((t) => t !== "beehive");
    g.pick = types[(Math.max(0, types.indexOf(g.pick)) + 1) % types.length];
    for (let i = 0; i < g.loaded.length; i++) g.loaded[i] = g.pick;
    if (g.target && g.lay !== "laying") setTarget(g, g.target, g.mission);
  }
  if (pressed & CSInputs.ATTACK) {
    // MOUSE1: lay on the reticle (a fire mission within LOCK_RADIUS snaps to it; its caller is credited) and fire once laid
    let near = null, nd = CONFIG.ARTY.MISSION.LOCK_RADIUS;
    for (const m of missions[p.team]) { const d = dist2(m, w); if (d < nd) { nd = d; near = m; } }
    const tp = near ? { x: near.x, y: near.y, z: near.z } : { x: w.x, y: w.y, z: groundZ(w.x, w.y) };
    const same = g.target && dist2(g.target, tp) < 2 * BOARD_EXT / BOARD_STEPS * 1.5 && g.lay !== "idle";
    if (g.salvo === 0) {
      if (!same) setTarget(g, tp, near ? near.id : -1);
      else if (near && g.mission !== near.id) g.mission = near.id;      // (fix pass: a mark on the point the gun is already laid on is still credited)
      g.fireBy = p.slot;
      if (!fireBlock(g)) fireGun(g, p.slot);
      p.sightShot = true;                    // the sight's key legend goes after the first shot (70_hud drawBoard)
    }
  }
  if (pressed & CSInputs.USE) { leaveBoard(p, pawn); return; }
  drawBoard(p, g);
}

// ------------------------------------------------------------------ at the battery: sight seat, ready rack, breech / rail; repair (everyone on the side)
function dropCarry(p) {
  if (p.carryEnt > 0) parkEnt(ent("mv_shell_" + p.carryEnt), 90 + p.carryEnt);
  p.carrying = ""; p.carryEnt = -1;
}
function dropCarryCheck(p) { if (p.carrying) { dropCarry(p); toast(p, "ROUND PUT DOWN", 1.5); } }
function takeRound(p, type) {
  p.carrying = type; p.carryEnt = -1;
  for (let i = 1; i <= Math.min(6, CONFIG.POOL.SHELL); i++) {
    let used = false; for (const q of players.values()) if (q.carryEnt === i) { used = true; break; }
    if (!used) { p.carryEnt = i; break; }
  }
}
function tickCarry(p, pawn, pos) {
  const A = CONFIG.ARTY;
  if (p.carryEnt > 0) {
    const e = ent("mv_shell_" + p.carryEnt), eye = eyeOf(pawn), d = dirOf({ pitch: 0, yaw: eye.yaw, roll: 0 });
    if (e) { try { e.Move({ position: v3(pos.x + d.x * 22, pos.y + d.y * 22, pos.z + 38), angles: { pitch: 0, yaw: eye.yaw + 90, roll: 0 } }); } catch (err) {} }
  }
  try {       // the loader walks slower
    const v = pawn.GetAbsVelocity(), sp = Math.hypot(v.x, v.y), cap = A.RUN_SPEED * A.CARRY_SPEED;
    if (sp > cap + 5 && pawn.GetGroundEntity()) pawn.Teleport({ velocity: v3(v.x * cap / sp, v.y * cap / sp, v.z) });
  } catch (e) {}
}
// the side's gun nearest pos within reach (of its breech, its sight seat or its rack), or null
function gunNear(team, pos) {
  const A = CONFIG.ARTY;
  let best = null, bd = 1e9;
  for (const g of guns[team] || []) {
    if (Math.abs(pos.z - g.pos.z) > 120) continue;
    const d = Math.min(dist2(pos, g.pos) - A.BREECH_RADIUS, g.seat ? dist2(pos, g.seat.pos) - CONFIG.STATION_RADIUS : 1e9, g.rack ? dist2(pos, g.rack) - CONFIG.STATION_RADIUS : 1e9);
    if (d < 0 && d < bd) { bd = d; best = g; }
  }
  return best;
}
// a deployed soldier on foot near his side's guns (any class, overhaul 4). Returns the prompt ("" = nothing here). Prompts follow
// OVERHAUL_4 R2: a key and at most three words.
function tickBattery(p, pawn, pos, dt, pressed, held) {
  const A = CONFIG.ARTY, team = p.team, use = (pressed & CSInputs.USE) !== 0;
  const g = gunNear(team, pos);
  // (fix pass: a round carried away from the battery goes back to the rack: nothing else ended the carry, and the soldier kept the 75 % walk)
  if (!g) { if (p.holdKind === "repair") { p.holdKind = ""; p.holdT = 0; } if (p.carrying) dropCarryCheck(p); return ""; }
  // a knocked-out gun: hold E on it to repair (it also comes back by itself after DISABLE_TIME)
  if (gunDisabled(g)) {
    if (dist2(pos, g.pos) > A.BREECH_RADIUS) return "";
    if (held & CSInputs.USE) {
      if (p.holdKind !== "repair") { p.holdKind = "repair"; p.holdT = 0; }
      p.holdT += dt;
      if (p.holdT >= A.REPAIR_HOLD) { g.disabledUntil = TNOW; p.holdKind = "done"; p.holdT = 0; p.merit++; stats.repairs++; toast(p, "GUN REPAIRED", 2.5); reqEarn(p, CONFIG.REQ.REPAIR, "repair"); }
      return "REPAIRING";
    }
    if (p.holdKind === "repair") { p.holdKind = ""; p.holdT = 0; }
    return "HOLD E  REPAIR";
  }
  if (p.holdKind === "repair") { p.holdKind = ""; p.holdT = 0; }
  const maxLoad = A.MAX_LOAD[team], full = g.loaded.length >= maxLoad || g.salvo > 0;
  const dGun = dist2(pos, g.pos), dRack = g.rack ? dist2(pos, g.rack) : 1e9, dSeat = g.seat ? dist2(pos, g.seat.pos) : 1e9;
  if (p.carrying) {
    tickCarry(p, pawn, pos);
    if (dGun < A.BREECH_RADIUS && !full) {
      if (use) {
        g.loaded.push(team === T ? "rocket" : g.pick); g.loader = p.slot; dropCarry(p); stats.handLoads = (stats.handLoads || 0) + 1;
        if (g.loaded.length < maxLoad) g.autoAt = 0;          // the self-load starts its count again from this round
        fire("mv_gun_load_snd_" + g.tag, "StartSound");
        if (g.target && g.lay !== "laying") setTarget(g, g.target, g.mission);        // beehive lays flat, the others elevate
        return "";
      }
      return "E  LOAD";
    }
    // fix pass: the gun filled itself (or he is away from the breech): E puts the round down, so a carry can always end
    if (use) { dropCarry(p); return ""; }
    return full && dGun < A.BREECH_RADIUS ? "E  PUT DOWN" : "";
  }
  // the ready rack: a second soldier carries rounds to the breech (instant load); the sight seat is the gun's own place
  // (fix pass: a lone soldier near the T crates was offered a round instead of the gun: while nobody else is at the sight the crates
  // answer only from RACK_NEAR u, so walking up to the gun reads E  AIM GUN; with a soldier at the sight the whole STATION_RADIUS)
  const aimed = g.aimer >= 0 && g.aimer !== p.slot && !!players.get(g.aimer) && players.get(g.aimer).board;
  if (dRack < (aimed ? CONFIG.STATION_RADIUS : A.RACK_NEAR || 40) && dRack <= dSeat && !full) {
    if (use) { takeRound(p, team === T ? "rocket" : g.pick); return ""; }
    return "E  TAKE ROUND";
  }
  const sitter = g.aimer >= 0 ? players.get(g.aimer) : undefined;
  if (sitter && sitter.board && sitter !== p) return "";
  if (dGun < A.BREECH_RADIUS || dSeat < CONFIG.STATION_RADIUS) {
    if (use) { enterBoard(p, pawn, g); return ""; }
    return "E  AIM GUN";
  }
  return "";
}
