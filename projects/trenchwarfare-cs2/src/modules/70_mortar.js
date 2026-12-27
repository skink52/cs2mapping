// 70_mortar: mortars: sight map, firing, shells, impacts and damage, crew stations, the targeting HUD

// ------------------------------------------------------------------ mortars
// the barrel is cleaned after each shot (CONFIG.TUBE_CLEAN): quicker when both men of the crew are alive at the tube
function cleanSecs(team, k) {
  const c = crews[team][k], K = CONFIG.TUBE_CLEAN, pit = pitPos(team, k);
  const there = (s) => { const pw = s >= 0 ? pawnOf(s) : undefined; try { return !!pw && pw.IsAlive() && dist2(pw.GetAbsOrigin(), pit) < K.NEAR; } catch (e) { return false; } };
  return pit && there(c.a) && there(c.b) ? K.CREW : K.SOLO;
}
function cleaning(c, t) { return t < c.cooldown ? "Cleaning tube  " + Math.ceil(c.cooldown - t) + "s" : ""; }
function tubeNote(c, t) { return !c ? "" : c.loaded ? "Loaded" : cleaning(c, t) || "Empty"; }      // for the crew's card (90_main)
function pitPos(team, k) { return points.pit[team][k] || (points.seatA[team][k] && points.seatA[team][k].pos); }
function sightToWorld(team, u, v) {
  const E = CONFIG.TARGET_EXT;
  if (team === CT) return { x: v * 2 * E - E, y: u * 2 * E - E };       // enemy (-x) at the top
  return { x: E - v * 2 * E, y: E - u * 2 * E };                        // enemy (+x) at the top
}
function worldToSight(team, x, y) {
  const E = CONFIG.TARGET_EXT;
  if (team === CT) return { u: (y + E) / (2 * E), v: (x + E) / (2 * E) };
  return { u: (E - y) / (2 * E), v: (E - x) / (2 * E) };
}
function stepOf(t) { return Math.max(0, Math.min(CONFIG.TARGET_STEPS - 1, Math.floor(t * CONFIG.TARGET_STEPS))); }
function fireMortar(team, k, firerSlot) {
  const c = crews[team][k];
  if (!c.loaded || !c.target || now() < c.cooldown || now() < (c.spikedUntil || 0)) return false;
  const pit = pitPos(team, k); if (!pit) return false;
  c.loaded = false; c.firedAt = now(); c.cooldown = now() + cleanSecs(team, k);
  const tg = tagOf(team) + "_" + (k + 1);
  fire("tw_launch_snd_" + tg, "StartSound");
  const tube = live(points.mortar[team][k]);                             // the mortar prop_dynamic, when the map has one (fire animation)
  if (tube) { try { tube.FireInput({ input: "SetAnimation", value: CONFIG.MORTAR_FIRE_ANIM }); } catch (e) {} }
  fire("tw_launch_fx_" + tg, "Stop"); fire("tw_launch_fx_" + tg, "Start", undefined, 0.02);
  const d = dist2(pit, c.target);
  const sig = CONFIG.SPREAD_BASE + d * CONFIG.SPREAD_PER_UNIT;
  const x = c.target.x + gauss() * sig, y = c.target.y + gauss() * sig;
  const t = now() + CONFIG.FLIGHT_BASE + d * CONFIG.FLIGHT_PER_UNIT;
  const fp = players.get(firerSlot);
  const gas = !!c.gasLoaded;
  shells.push({ team, k, firerSlot, firerGen: fp ? fp.gen : 0, firerLife: fp ? fp.deployedAt : 0, loaderSlot: c.loader === undefined ? -1 : c.loader, loaderGen: c.loaderGen || 0,
                src: gas ? "gas" : "mortar", x, y, t, whistled: false, gas,
                radius: gas ? CONFIG.GAS.BURST_R : undefined, damage: gas ? CONFIG.GAS.BURST_DMG : undefined });
  if (gas) { c.gasLoaded = false; c.gasAt = now() + CONFIG.GAS.EVERY; stats.gasShells++; }
  c.loader = -1; c.loaderGen = 0;
  for (const s of [c.a, c.b]) { const q = s >= 0 ? players.get(s) : undefined; if (q) q.firedAt = now(); }
  stats.shots++;
  for (const s of [c.a, c.b]) if (s >= 0) toast(P(s), (gas ? "Gas impact in " : "Impact in ") + (t - now()).toFixed(1) + "s", 2.5);
  return true;
}
function effects(pos, quiet) {
  const i = (poolIdx++ % CONFIG.POOL) + 1;
  for (const nm of ["tw_boom_fx_", "tw_dirt_fx_", "tw_boom_snd_", "tw_shake_"]) {
    const e = byName(nm + i); if (e) e.Teleport({ position: pos });
  }
  fire("tw_boom_fx_" + i, "Stop"); fire("tw_boom_fx_" + i, "Start", undefined, 0.02);
  fire("tw_dirt_fx_" + i, "Stop"); fire("tw_dirt_fx_" + i, "Start", undefined, 0.02);
  fire("tw_boom_snd_" + i, "StartSound", undefined, 0.02);
  if (!quiet) fire("tw_shake_" + i, "StartShake", undefined, 0.02);
}
function shellSize() {   // a fuller server: more men per shell, so a smaller burst (CONFIG.SHELL_FULL)
  const F = CONFIG.SHELL_FULL; let n = 0; for (const q of players.values()) if (q.team === T || q.team === CT) n++;
  const f = Math.max(0, Math.min(1, (n - F.FROM) / (F.TO - F.FROM)));
  return { R: CONFIG.SHELL_RADIUS + (F.RADIUS - CONFIG.SHELL_RADIUS) * f, DMG: CONFIG.SHELL_DAMAGE + (F.DAMAGE - CONFIG.SHELL_DAMAGE) * f };
}
// what a burst at pos does to a chest: k = 1 at the burst, 0 at R; a trace from 16 u over it says whether something stands between (x TRENCH_COVER). Shells and 81_mine's charge
function blastShare(pos, chest, R) {
  const d = dist3(chest, pos); if (d > R) return { k: 0, covered: true };
  const tr = Instance.TraceLine({ start: v3(pos.x, pos.y, pos.z + 16), end: chest, ignorePlayers: true }), covered = !!(tr && tr.didHit && tr.fraction < 0.98);
  return { k: Math.pow(1 - d / R, 1.2) * (covered ? CONFIG.TRENCH_COVER : 1), covered };
}
function impact(sh) {
  const z = sh.z !== undefined ? sh.z : groundZ(sh.x, sh.y);
  const pos = v3(sh.x, sh.y, z + 8);
  if (sh.gas) { gasPop(pos); gasStart(sh, pos); } else effects(pos, false);
  if (sh.k >= 0) { const c = crews[sh.team][sh.k]; c.impacts.unshift({ x: sh.x, y: sh.y }); if (c.impacts.length > 3) c.impacts.length = 3; }
  const SZ = shellSize(), R = sh.radius || SZ.R, DMG = sh.damage || SZ.DMG, src = sh.src || "mortar";
  stats.impacts++; const t0 = now();
  // damage: credited to whoever fired, while he is still that player on that side (creditOf); else nobody
  const firer = creditOf(sh.firerSlot, sh.firerTeam || sh.team, sh.firerGen);
  const loader = sh.loaderSlot >= 0 && sh.loaderSlot !== sh.firerSlot ? creditOf(sh.loaderSlot, sh.team, sh.loaderGen) : undefined;
  for (let s = 0; s < 64; s++) {
    const pawn = pawnOf(s);
    if (!pawn || !pawn.IsAlive()) continue;
    const team = pawn.GetTeamNumber();
    if (team !== T && team !== CT) continue;
    if (team === sh.team && !CONFIG.FRIENDLY_SPLASH) continue;
    const o = pawn.GetAbsOrigin(); const chest = v3(o.x, o.y, o.z + 40);
    if (dist3(chest, pos) > R || inMine(o)) continue;
    if (sh.spare) { const q = players.get(s); if (!q || !q.deployed || t0 - q.deployedAt < sh.spare || q.deployedFrom && dist2(o, q.deployedFrom) < 200) continue; }      // 81_mine: nobody dies where he came in
    const { k, covered } = blastShare(pos, chest, R);
    let dmg = DMG * k;
    if (dmg < 1) continue;
    // the loader lands a non-lethal share first (an assist), the firer the rest (the kill). The share ignores armour: it is meant as
    // health damage, and through armour a 55 share took about half that, under the assist line (CONFIG.ASSIST_MIN, assumed CS2 rule)
    if (loader) {
      const share = Math.floor(Math.min(Math.max(55, dmg * 0.4), pawn.GetHealth() - 1, dmg - 1));
      if (share >= 1) {
        hurt(pawn, { damage: share, damageTypes: CSDamageTypes.BLAST, damageFlags: CSDamageFlags.IGNORE_ARMOR, attacker: loader, inflictor: loader }, src);
        dmg -= share;
        if (share >= CONFIG.ASSIST_MIN) stats.assistShares++;
      }
    }
    if (!pawn.IsAlive()) continue;
    const vp = players.get(s);
    if (vp) vp.loadedBy = loader ? { by: sh.loaderSlot, gen: sh.loaderGen, firer: sh.firerSlot, t: now() } : null;   // 80_score scoreKill: his "assist"
    hurt(pawn, { damage: dmg, damageTypes: CSDamageTypes.BLAST, damageFlags: sh.k >= 0 && !covered ? CSDamageFlags.IGNORE_ARMOR : 0, attacker: firer, inflictor: firer }, src, undefined, sh.k >= 0 ? sh.firerLife : undefined);   // a mortar bomb in the open: armour is no help (it halved a direct hit to a wound)
    if (sh.k >= 0 && team !== sh.team && !pawn.IsAlive()) gasCount(sh);        // 79_gas: two such kills in one life earn gas shells
  }
}
// its sound before the burst: a mortar bomb flutters, a heavy shell (the barrage) rushes in. Each kind has emitters of its own, taken in turn: they used to be
// picked by the burst's number, so shells close together shared one and only the last was heard
const inTurn = { bomb: 0, heavy: 0 };
function incoming(sh) {
  const I = CONFIG.INCOMING, heavy = sh.src === "barrage", n = heavy ? CONFIG.POOL - I.SPLIT : I.SPLIT;
  const w = heavy ? I.SPLIT + 1 + (inTurn.heavy++ % n) : 1 + (inTurn.bomb++ % n), e = byName("tw_whistle_snd_" + w);
  if (e) { e.Teleport({ position: v3(sh.x, sh.y, groundZ(sh.x, sh.y) + 300) }); fire("tw_whistle_snd_" + w, "StartSound"); }
}
function tickShells() {
  const t = now(), I = CONFIG.INCOMING;
  for (let i = shells.length - 1; i >= 0; i--) {
    const sh = shells[i];
    if (!sh.whistled && t >= sh.t - (sh.src === "barrage" ? I.HEAVY : I.MORTAR)) { sh.whistled = true; incoming(sh); }
    if (t >= sh.t) { shells.splice(i, 1); impact(sh); }
  }
}

function enterSight(p, pawn) {
  p.inSight = true;
  try { pawn.SetMoveType(CSMoveType.NONE); } catch (e) {}
  // MOUSE1 locks the target: with the pistol in hand it also fired the pistol at the table. The knife is drawn while plotting.
  try { const kn = pawn.FindWeaponBySlot(CSGearSlot.KNIFE); if (kn) { p.stowFrom = pawn.GetActiveWeapon(); pawn.SwitchToWeapon(kn); stats.stows++; } } catch (e) {}
  pawn.Teleport({ velocity: v3(0, 0, 0) });
  const c = crews[p.team][p.crew];
  if (c.target) { const s = worldToSight(p.team, c.target.x, c.target.y); p.u = s.u; p.v = s.v; }
  hSwap(p, "tw_tmap", "pic", p.team === CT ? "mct" : "mt");
}
function leaveSight(p, pawn) {
  p.inSight = false;
  if (pawn) {
    try { pawn.SetMoveType(CSMoveType.WALK); } catch (e) {}
    try { const w = live(p.stowFrom); if (w && pawn.IsAlive()) pawn.SwitchToWeapon(w); } catch (e) {}
  }
  p.stowFrom = undefined;
}
function placeMarker(p, id, u, v, on) {
  hClass(p, id, "on", on);
  if (!on) return;
  hStep(p, id, "x", stepOf(u));
  hStep(p, id + "y", "y", stepOf(v));
}
function gridRef(u, v) { return String.fromCharCode(65 + Math.min(15, Math.floor(u * 16))) + (1 + Math.min(15, Math.floor(v * 16))); }

function tickMortar(p, pawn, dt, pressed, held) {
  const team = p.team, c = crews[team][p.crew];
  if (!c) return "";
  const pos = pawn.GetAbsOrigin();
  const pit = pitPos(team, p.crew);
  const sA = points.seatA[team][p.crew], sB = points.seatB[team][p.crew];
  if (p.inSight) {
    const sp = (held & CSInputs.WALK) ? CONFIG.SIGHT_FINE : CONFIG.SIGHT_SPEED;
    const st = sp * dt / CONFIG.TARGET_STEPS;
    if (held & CSInputs.FORWARD) p.v -= st;
    if (held & CSInputs.BACK) p.v += st;
    if (held & CSInputs.LEFT) p.u -= st;
    if (held & CSInputs.RIGHT) p.u += st;
    p.u = Math.max(0, Math.min(0.9999, p.u)); p.v = Math.max(0, Math.min(0.9999, p.v));
    if (pressed & CSInputs.ATTACK) {
      c.target = sightToWorld(team, p.u, p.v); stats.sightLocks++;
      for (const s of [c.a, c.b]) if (s >= 0) toast(P(s), "Target " + gridRef(p.u, p.v), 2);
    }
    if (pressed & CSInputs.JUMP) {
      if (now() < (c.spikedUntil || 0)) toast(p, "Sabotaged  " + Math.ceil(c.spikedUntil - now()) + "s", 2);
      else if (!fireMortar(team, p.crew, p.slot)) toast(p, c.loaded ? (c.target ? cleaning(c, now()) || "Tube not ready" : "No target") : cleaning(c, now()) || "Tube empty", 2);
    }
    if (pressed & (CSInputs.USE | CSInputs.ATTACK2)) leaveSight(p, pawn);
    return "";
  }
  // the nearest station within reach wins
  const cand = [];
  if (sA) cand.push({ n: "table", d: dist2(pos, sA.pos), r: CONFIG.STATION_RADIUS });
  if (sB) cand.push({ n: "ammo", d: dist2(pos, sB.pos), r: CONFIG.STATION_RADIUS });
  if (pit) cand.push({ n: "tube", d: dist2(pos, pit) - 15, r: 90 });
  let at = ""; let best = 1e9;
  for (const c2 of cand) if (c2.d < c2.r && c2.d < best) { best = c2.d; at = c2.n; }
  if (at === "table") {
    if (pressed & CSInputs.USE) { if (hudFits(p, "tw_target")) enterSight(p, pawn); else stats.hudRefused++; return ""; }      // never at a board he cannot see
    return "E  Aim";
  }
  if (at === "ammo") {
    if (c.loaded) return "Tube loaded";
    if (p.carrying) return "Load tube";
    if (pressed & CSInputs.USE) { p.carrying = true; toast(p, "Round taken", 1.5); return ""; }
    const gasOk = gasReady(c, now()) && !c.gasLoaded && !crewCarriesGas(c);
    if (gasOk && (pressed & CSInputs.RELOAD)) { p.carrying = "gas"; toast(p, "Gas taken", 1.5); return ""; }
    return gasOk ? "E  Take round     R  Take gas" : "E  Take round";
  }
  if (at === "tube" && now() < (c.spikedUntil || 0)) return "Sabotaged  " + Math.ceil(c.spikedUntil - now()) + "s";
  if (at === "tube") {
    const busy = cleaning(c, now());
    if (busy && !c.loaded) return p.carrying ? busy : "Fetch round     " + busy;
    if (p.carrying && !c.loaded) {
      if (pressed & CSInputs.USE) { c.gasLoaded = p.carrying === "gas"; p.carrying = false; c.loaded = true; c.loader = p.slot; c.loaderGen = p.gen; stats.loads++; for (const s of [c.a, c.b]) if (s >= 0) toast(P(s), "Loaded", 2); return ""; }
      return p.carrying === "gas" ? "E  Load gas" : "E  Load";
    }
    if (c.loaded && c.target) {
      if (pressed & CSInputs.USE) { fireMortar(team, p.crew, p.slot); return ""; }
      return busy ? busy : c.gasLoaded ? "E  Fire gas" : "E  Fire";
    }
    if (c.loaded) return "Set target";
    return "Fetch round";
  }
  return p.carrying === "gas" ? "Carrying gas" : p.carrying ? "Carrying round" : "";
}
// a gas bomb is in a crewman's hands (only one a tube at a time)
function crewCarriesGas(c) { for (const s of [c.a, c.b]) { const q = s >= 0 ? players.get(s) : undefined; if (q && q.carrying === "gas") return true; } return false; }
// the gas bomb's burst: a dull pop and earth, no flash or shake
function gasPop(pos) {
  const i = (poolIdx++ % CONFIG.POOL) + 1;
  const e = byName("tw_dirt_fx_" + i); if (e) e.Teleport({ position: pos });
  fire("tw_dirt_fx_" + i, "Stop"); fire("tw_dirt_fx_" + i, "Start", undefined, 0.02);
}

function drawSight(p) {
  const c = crews[p.team][p.crew];
  hClass(p, "tw_target", "show", true);
  placeMarker(p, "tw_ret", p.u, p.v, true);
  if (c.target) { const s = worldToSight(p.team, c.target.x, c.target.y); placeMarker(p, "tw_lock", s.u, s.v, true); }
  else placeMarker(p, "tw_lock", 0, 0, false);
  for (let i = 0; i < 3; i++) {
    const im = c.impacts[i];
    if (im) { const s = worldToSight(p.team, im.x, im.y); placeMarker(p, "tw_imp" + i, s.u, s.v, true); }
    else placeMarker(p, "tw_imp" + i, 0, 0, false);
  }
  const pit = pitPos(p.team, p.crew);
  if (pit) { const s = worldToSight(p.team, pit.x, pit.y); placeMarker(p, "tw_pit", s.u, s.v, true); }
  drawSpots(p, c, now());                                                // 76_spot: men seen from the air
  const w = sightToWorld(p.team, p.u, p.v);
  const range = pit ? dist2(pit, w) : 0;
  hText(p, "tw_t_range", "RANGE  " + Math.round(range * 0.0254) + " m");
  hText(p, "tw_t_grid", "GRID  " + gridRef(p.u, p.v) + (c.target ? "   SET" : ""));
  const gt = c.gasLoaded ? "" : gasState(c, now()).toUpperCase();
  hText(p, "tw_t_tube", "TUBE  " + (c.loaded ? (c.gasLoaded ? "LOADED: GAS" : "LOADED") : now() < c.cooldown ? "CLEANING " + Math.ceil(c.cooldown - now()) + "s" : "EMPTY") + (gt ? "   " + gt : ""));
  const spiked = now() < (c.spikedUntil || 0);
  hText(p, "tw_t_state", spiked ? "SABOTAGED  " + Math.ceil(c.spikedUntil - now()) + "s" : c.loaded && c.target ? "SPACE  FIRE" : (!c.target ? "SET TARGET" : now() < c.cooldown ? "CLEANING TUBE" : "LOAD TUBE"));
}
