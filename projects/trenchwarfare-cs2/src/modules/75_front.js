// 75_front: the front: areas blown open during the round, cosmetic no man's land bursts

// cosmetic shell bursts and dirt showers in no man's land, never near a player
let nextAmbient = 0;
let roundStart = 0, roundKills = 0; const unlocked = new Set();
function tickUnlocks(t) {
  for (const u of CONFIG.UNLOCKS) {
    if (unlocked.has(u.name) || (roundKills < u.kills && t - roundStart < u.time)) continue;
    unlocked.add(u.name);
    let n = 0;
    for (const e of Entities.FindByName(u.name)) {
      try { if (!e.IsValid()) continue; effects(vadd(e.GetAbsOrigin(), v3(0, 0, 1), 24), false); e.Remove(); n++; } catch (err) {}
    }
    if (!n) continue;
    stats.unlocks++;
    say("[tw] " + u.msg);
    for (const p of players.values()) headline(p, u.msg, 7);     // "TITLE - where" -> the banner plate
  }
}
// the company officer's whistle as the round's first deploys go over (LOBBY_RESPAWN after the round start): tw_whistle_attack, a flat
// sound everyone hears (tools/patch_sounds.py); nothing on a map without the emitter
let whistleAt = 0;
function tickWhistle(t) {
  if (!whistleAt || t < whistleAt) return;
  whistleAt = 0;
  if (!byName("tw_whistle_attack")) return;
  fire("tw_whistle_attack", "StartSound");
  stats.whistles++;
}
// a shower in some rounds: one start and one stop a round (a round that ends in the rain stops it at the next start)
let rainOn = 0, rainOff = 0;
function planRain(t) {
  const R = CONFIG.RAIN, pick = (r) => r[0] + Math.random() * (r[1] - r[0]);
  if (rainOff && byName("tw_rain")) fire("tw_rain", "FireUser2");      // it was raining when the round ended
  rainOn = rainOff = 0;
  if (Math.random() >= R.CHANCE) return;
  rainOn = t + pick(R.START); rainOff = rainOn + pick(R.LASTS);
}
function tickRain(t) {
  if (rainOn && t >= rainOn) { rainOn = 0; if (byName("tw_rain")) { fire("tw_rain", "FireUser1"); stats.rains++; } }
  else if (!rainOn && rainOff && t >= rainOff) { rainOff = 0; if (byName("tw_rain")) fire("tw_rain", "FireUser2"); }
}
function tickAmbient() {
  const t = now(); if (t < nextAmbient) return;
  nextAmbient = t + CONFIG.AMBIENT_MIN + Math.random() * (CONFIG.AMBIENT_MAX - CONFIG.AMBIENT_MIN);
  for (let tries = 0; tries < 6; tries++) {
    const x = (Math.random() * 2 - 1) * 1250, y = (Math.random() * 2 - 1) * 1280;   // short front (was 3200)
    let near = false;
    for (let s = 0; s < 64 && !near; s++) { const pw = pawnOf(s); if (pw && pw.IsAlive() && dist2(pw.GetAbsOrigin(), { x, y }) < CONFIG.AMBIENT_CLEAR) near = true; }
    if (near) continue;
    effects(v3(x, y, groundZ(x, y) + 8), true);
    stats.ambient++;
    return;
  }
}
