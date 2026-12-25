// ------------------------------------------------------------------ 34_ability: HOLD E, the one ability key on foot (CONFIG.ABILITY, 09_cfg_ability.js)
// Playtest 10 (skink52): "we can then remove f/+lookatweapon being the key for abilities, with holding E being the go to". INFANTRY: the fire mission
// (40_arty missionAim), SUPPORT: the ammunition crate, MEDIC: the health box (both 28_crate crateKey), SNIPER: the recon run (36_recon).
// A short E stays "use" and never fires one: the hold must begin with a fresh press on foot, with nothing in reach that E uses (a gun, a seat, a helicopter, a
// thing CS2's own use answers to), and last ABILITY.HOLD s. A press that got him out of a seat or into something is spent (p.holdKind "done") until he lets go.
// p.holdKind: "" | "abil" (the bar runs) | "rack" (tickTapHold: E at a rack) | "done" | "repair" (40_arty tickBattery); p.holdT = seconds of it.
function abilityOf(p) { return !p || p.role !== "infantry" ? "" : (CONFIG.ABILITY.CLASS || {})[p.cls] || ""; }
function abilityName(p) { return CONFIG.ABILITY.NAME[abilityOf(p)] || ""; }
// is there something CS2's own use would act on (a door, a button, a weapon or a chicken in front of him)? One trace, only when a hold begins
function usableAhead(pawn) {
  const A = CONFIG.ABILITY;
  let o; try { o = pawn.GetEyePosition(); } catch (e) {}
  if (!finiteV(o)) return false;
  try { const t = Instance.TraceLine({ start: o, end: vadd(o, dirOf(eyeOf(pawn)), A.REACH), ignoreEntity: pawn, ignorePlayers: true }); return !!(t && t.didHit && t.hitEntity && A.USABLE.test(String(t.hitEntity.GetClassName() || ""))); } catch (e) { return false; }
}
// why his ability is not there now ("" = it is): said when the hold is done, so a hold always answers
function abilityBlock(p) {
  const a = abilityOf(p);
  if (a === "mission") {
    const S = streakCfg();
    return !S || p.msnTok > 0 ? "" : "FIRE MISSION: " + (p.msnStreak || 0) + "/" + S.KILLS + " KILLS";
  }
  if (a === "recon") return reconBlock(p);
  return "";                                       // (crate and box: the rule may be the server's; its answer is the toast)
}
// on foot, every tick with E down or a hold running (90_main thinkPlayer). free: nothing here takes the key. Returns the bar's share (0 = no bar)
function tickAbility(p, pawn, dt, held, pressed, free) {
  const A = CONFIG.ABILITY;
  if (!(held & CSInputs.USE)) { if (p.holdKind === "abil" || p.holdKind === "done" || p.holdKind === "rack") { p.holdKind = ""; p.holdT = 0; } return 0; }
  if (p.holdKind === "rack") { p.holdKind = "done"; p.holdT = 0; }                      // (he walked off the rack with the key down)
  if (p.holdKind === "repair") return 0;
  if (pressed & CSInputs.USE) {
    p.holdT = 0;
    p.holdKind = free && abilityOf(p) && !usableAhead(pawn) ? "abil" : "done";
    if (p.holdKind === "abil") p.abilNo = abilityBlock(p);
  }
  if (p.holdKind !== "abil") return 0;
  if (!free) { p.holdKind = "done"; p.holdT = 0; return 0; }
  p.holdT += dt;
  if (p.holdT < A.HOLD) return p.abilNo || p.holdT < A.SHOW ? 0 : p.holdT / A.HOLD;      // (not to be had: no bar, the reason at the end)
  p.holdKind = "done"; p.holdT = 0;
  abilityFire(p, pawn);
  return 0;
}
function abilityFire(p, pawn) {
  const a = abilityOf(p), no = abilityBlock(p);
  if (no) { stats.abilityNo = (stats.abilityNo || 0) + 1; toast(p, no, 2.5); return; }
  stats.abilities = stats.abilities || {}; stats.abilities[a] = (stats.abilities[a] || 0) + 1;
  if (a === "mission") missionAim(p, pawn);
  else if (a === "crate" || a === "health") crateKey(p, pawn);
  else if (a === "recon") reconAim(p, pawn);
}
// E at a rack or in the briefing room, where one key does two things: a tap (let go before ABILITY.HOLD) is "tap", a hold is "hold", once. frac: the bar
// (a tap shorter than a tick, on a hitching server, is CS2's own "pressed during this tick")
function tickTapHold(p, pawn, dt, held, pressed) {
  const A = CONFIG.ABILITY, out = { tap: false, hold: false, frac: 0 };
  if (!(held & CSInputs.USE) && !p.holdKind) { try { out.tap = pawn.WasInputJustPressed(CSInputs.USE); } catch (e) {} return out; }
  if (pressed & CSInputs.USE) { p.holdKind = "rack"; p.holdT = 0; }
  if (p.holdKind !== "rack") { if (p.holdKind === "done" && !(held & CSInputs.USE)) { p.holdKind = ""; p.holdT = 0; } return out; }
  if (!(held & CSInputs.USE)) { out.tap = true; p.holdKind = ""; p.holdT = 0; return out; }
  p.holdT += dt;
  if (p.holdT >= A.HOLD) { out.hold = true; p.holdKind = "done"; p.holdT = 0; } else if (p.holdT >= A.SHOW) out.frac = p.holdT / A.HOLD;
  return out;
}
// his key, once a class on this map (deploy): "HOLD E  RECON RUN". The fire mission and the recon run are told when they are earned (40_arty msnStreak, 36_recon reconStreak)
function abilityHint(p) {
  const a = abilityOf(p);
  if (p.bot || !a || a === "mission" || (a === "recon" && reconStreakCfg())) return;
  hintOnce(p, "abil_" + a, "HOLD E  " + CONFIG.ABILITY.NAME[a], CONFIG.ABILITY.HINT);
}
// a bot's own ability (85_ai tickBot, every ABILITY.BOT_EVERY s): the box where men are hurt, the recon run where enemies are and a human can use it. The
// ammunition crate stays the humans' (CRATE.BOTS: a bot's ammunition is CS2's), bots' fire missions stay the gun crews'
function botAbility(p, pawn, pos) {
  const a = abilityOf(p);
  if (a === "health") {
    const H = HEALTHBOX; if (!H.BOTS || crates.some((c) => c.slot === p.slot) || TNOW - ((crateLocal.get(p.slot) || {}).at || -1e9) < CONFIG.SERVER.CRATE_COOLDOWN) return;
    let n = 0;
    for (const r of roster) {
      if (!r.alive || r.team !== p.team || r.seated || !r.p.deployed || dist2(r.pos, pos) > H.BOT_NEAR || Math.abs(r.pos.z - pos.z) > 200) continue;
      let hp = 100; try { hp = r.pawn.GetHealth(); } catch (e) {}
      if (hp > 0 && hp < H.BOT_HURT && ++n >= H.BOT_MIN) { crateKey(p, pawn); return; }
    }
  } else if (a === "recon") botRecon(p);
}
