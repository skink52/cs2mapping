// ------------------------------------------------------------------ 80_ambient: distant harassing fire (cosmetic, never near a player)
// The standing ambience (smoke columns, birds, the soundscape) is map entities; this only adds an occasional far burst from the effect pool.
let nextAmbient = 0;
function tickAmbient() {
  const A = CONFIG.AMBIENT;
  if (!A.ON || TNOW < nextAmbient) return;
  nextAmbient = TNOW + A.MIN + Math.random() * (A.MAX - A.MIN);
  for (let tries = 0; tries < 5; tries++) {
    const x = (Math.random() * 2 - 1) * (MAPX - 600), y = (Math.random() * 2 - 1) * (MAPY - 600);
    let near = false;
    for (const r of roster) if (r.alive && dist2(r.pos, { x, y }) < A.CLEAR) { near = true; break; }
    if (near) continue;
    for (const h of allHelis) if (h.state !== "dead" && dist2(h.pos, { x, y }) < A.CLEAR) { near = true; break; }
    if (near) continue;
    effects(v3(x, y, groundZ(x, y) + 8), true);
    return;
  }
}

// ---- the standing sounds: jungle, waterfall, river, palms, swamp, rooms. They are point_soundevents that start by themselves when the map's entities
// come up. At round_start CS2's client stops every sound that is not music (it plays its own StopSoundEvents.StopAllExceptMusic) and winds back only
// the soundscape, so what stands is started once more in every real round, and for the first human on an empty server. StopSound first: never twice
let standAt = 0;
function standAgain() { const S = CONFIG.AMBIENT.STAND; standAt = S && S.ON ? TNOW + S.WAIT : 0; }
function tickStanding() {
  if (!standAt || TNOW < standAt) return;
  standAt = 0;
  let all; try { all = Entities.FindByClass("point_soundevent") || []; } catch (e) { all = []; }
  for (const x of all) {
    const e = live(x); if (!e || !/^mv_(ambience$|waterfall_snd$|atmos_snd_)/.test(e.GetEntityName())) continue;
    fireEnt(e, "StopSound"); fireEnt(e, "StartSound", undefined, 0.25);
  }
}
// the console command mv_snd (sv_cheats 1 only; no chat command): is the addon's sound event file loaded? One emitter beside the first human plays a gun of
// CS2's own, then three of ours, 2 s apart. `mv_snd jungle` starts the standing sounds again
const SND_TEST = ["Weapon_AK47.Single", "mv.mount_gun", "mv.heli_gun_pk_door", "mv.radio_blip"];
function sndTest(args) {
  TNOW = now();
  if (/jungle/i.test(String(args || ""))) { standAt = TNOW; log("mv_snd: jungle, waterfall and river started again"); return; }
  const r = roster.find((q) => !q.bot && q.alive), k = "mv_boom_snd_" + CONFIG.POOL.BOOM, e = ent(k);
  if (!r || !e) { log("mv_snd: " + (r ? "no " + k : "nobody alive to play it to")); return; }
  e.Teleport({ position: v3(r.pos.x, r.pos.y, r.pos.z + 40) });
  SND_TEST.forEach((ev, i) => { fire(k, "SetSoundEventName", ev, 2 * i); fire(k, "StartSound", undefined, 2 * i + 0.1); });
  fire(k, "SetSoundEventName", "mv.shell_impact", 2 * SND_TEST.length);
  log("mv_snd, 2 s apart: " + SND_TEST.join(", ") + ". Only the first heard: CS2 has not got the addon's sound events, start the game again");
}
try { Console.RegisterCheatCommand("mv_snd", (args) => { try { sndTest(args); } catch (e) { logErr("mv_snd", e); } }); } catch (e) {}
