// ------------------------------------------------------------------ 75_sound: every start of a sound but the round's stings (plan section 9)
// Starts are queued by importance and at most STARTS a tick go out, so a salvo never makes a slow tick; what waited too long is dropped. A missing
// entity costs one look-up a round. Which route a warning takes is CONFIG.LAB.SOUND_WARN: "3d" at its place, "flat" to each man it concerns, "both".
/** @type {{ e: string, slot: number, pos: any, pr: number, at: number }[]} */
const sndQ = [];
const sndLast = new Map(), sndNext = new Map(), sndVoice = new Map(), sndLoops = new Map();
const sndKey = (name) => CONFIG.SOUND.SAME[name] || name;
// slot -1 = everybody. pos null = without a place
function sndPut(name, slot, pos) {
  const S = CONFIG.SOUND, e = sndKey(name), K = S.EVENTS[e]; if (!S.ON) return; if (!K) { logOnce("snd " + e, "no sound event " + e); return; }
  if (slot < 0 && K.gap) { const t = sndLast.get(e); if (t !== undefined && TNOW - t < K.gap) return; sndLast.set(e, TNOW); }
  let i = sndQ.length; while (i > 0 && sndQ[i - 1].pr > K.pr) i--;
  sndQ.splice(i, 0, { e, slot, pos, pr: K.pr, at: TNOW }); if (sndQ.length > 96) { sndQ.length = 96; bump("sndDropped"); }
}
function sndAt(name, pos) { const K = CONFIG.SOUND.EVENTS[sndKey(name)]; if (K && !K.pool) sndPut(name, -1, null); else sndPut(name, -1, pos); }
function sndTo(p, name) { if (p && !p.bot) sndPut(name, p.slot, null); }
// o = { pos, r, team: who should hear it, p: only him, id: what makes it }
function sndWarn(name, o) {
  const K = CONFIG.SOUND.EVENTS[sndKey(name)], way = CONFIG.LAB.SOUND_WARN; if (!K) return;
  if (K.all) { sndPut(name, -1, null); return; }
  if (way !== "flat" && o.pos) {                 // one start is heard by all round it: the same tank warns once, however many men it is near
    const k = name + o.id, t = sndLast.get(k); if (o.p === undefined || t === undefined || TNOW - t > 1) { sndLast.set(k, TNOW); sndPut(name, -1, o.pos); }
  }
  if (way === "3d") return;
  if (o.p) { if (sndMay(o.p, K)) sndTo(o.p, name); return; }
  for (const r of roster) if (r.alive && !r.p.bot && r.p.deployed && (!o.team || r.team === o.team) && (!o.pos || dist3(r.pos, o.pos) < (o.r || K.r)) && sndMay(r.p, K)) sndTo(r.p, name);
}
function sndMay(p, K) {
  const S = CONFIG.SOUND; let v = sndVoice.get(p.slot); if (!v || TNOW - v.at > S.VOICE_T) { v = { at: TNOW, n: 0 }; sndVoice.set(p.slot, v); }
  return K.pr === 0 || v.n++ < S.VOICES;
}
// a loop that hangs on a vehicle (cf_<id>_snd): ambience only, never the warning
function sndLoop(id, name, on) { if (!!sndLoops.get(id) === !!on) return; sndLoops.set(id, !!on); fire("cf_" + id + "_snd", on ? "StartSound" : "StopSound"); }
function sndFlush() {
  const S = CONFIG.SOUND; let n = 0, i = 0;
  for (; i < sndQ.length && n < S.STARTS; i++) {
    const q = sndQ[i]; if (TNOW - q.at > S.OLD) { bump("sndDropped"); continue; } n++;
    if (q.slot >= 0) { fire("cf_snd_" + q.e, "StartSoundOnSingleClient", q.slot); continue; }
    if (!q.pos) { fire("cf_snd_" + q.e, "StartSound"); continue; }
    const k = (sndNext.get(q.e) || 0) % S.EVENTS[q.e].pool; sndNext.set(q.e, k + 1); const e = ent("cf_snd3d_" + q.e + "_" + (k + 1)); if (!e) continue;
    try { e.Teleport({ position: q.pos }); } catch (err) { continue; } fireEnt(e, "StartSound");
  }
  sndQ.splice(0, i); if (n) bump("sounds", n);
}
mod({ name: "sound", order: 90, tick() { if (sndQ.length) sndFlush(); }, reset(soft) { if (soft) for (const [id, on] of sndLoops) if (on) fire("cf_" + id + "_snd", "StopSound"); sndQ.length = 0; sndLoops.clear(); sndLast.clear(); sndVoice.clear(); }, leave(p, pawn, why) { if (why === "disconnect") sndVoice.delete(p.slot); } });
