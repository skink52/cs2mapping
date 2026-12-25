// ------------------------------------------------------------------ 45_combatfx: what a battle looks, sounds and feels like (design/monsoon_combat)
// Cosmetic only: nothing here deals damage, moves a player, touches `stats` or draws from Math.random (cfxRnd is its own), so a match with
// CFX.ON true and one with false play the same. ON false: every hook falls back to the lines that were there before.
// Hooks: blast -> cfxBurst, explodeHeli -> cfxCrash, gunReport -> cfxGun, gunRound -> cfxRound, tickShells -> cfxWhistle, think -> tickCombatFx,
// clearWorld -> cfxClear. Flags, helicopter health, deaths and the clock are watched from here.
// Every hook the game calls catches what goes wrong in here: an effect that throws never stops the shell, the crash or the round it decorates.
// Limits: the pools (tools/mv_combatfx.py) cap what can be live; a busy pool refuses, it never cuts an effect short. Every layer beyond what a
// burst always had goes through a queue: nearest to a human first, at most CALLS_TICK engine calls a tick, dropped when STALE s late.
// Readability: all smoke added here starts well over head height, and none of it looks like the WP screen (grey smokestack), which stops rounds.
CONFIG.CFX = {
  ON: true, CALLS_TICK: 8, QUEUE: 64, STALE: 0.5,
  FAR: 3400,                                       // u: a burst with no human this close gets no added layers but the distant sound
  // the layers of a burst; each true / false. DUST_SECS etc: how long a looping stock effect runs before it is stopped
  DUST: true, DUST_SECS: 0.45, COLUMN_UP: 70, DIRT: true, WATER: true, SPLASH_SECS: 0.7, LEAVES: true, LEAVES_SECS: 2.0, LEAVES_UP: 230,
  SMOKE: true, SMOKE_SECS: 2.2, SMOKE_UP: 130,
  // KEEP: a crater goes when its LIFE is over and no human is this near. NZ: the flattest-ground test. SIZE by kind of burst
  CRATER: { ON: true, LIFE: 180, KEEP: 1100, SWAP: 40, MIN: 500, NZ: 0.82, SIZE: { shell: 1, crash: 1.5, rocket: 0.42 } },
  SHAKE: 3,                                        // 0 none at all, 1 only the light one, 2 as before for shells (rockets light), 3 also a faint one far off
  FARSOUND: true, FARSOUND_GAP: 0.3, DEBRIS: true, RING: true, RING_R: 330, WHISTLE: true,
  CRACK: { ON: true, R: 110, FROM: 260, GAP: 0.13 },         // a round of an emplaced or helicopter gun passing within R u of an enemy human
  TRACER: { ON: true, 2: { r: 120, g: 255, b: 120, a: 255 }, 3: { r: 255, g: 140, b: 110, a: 255 } },      // PAVN green, US red
  FLASH: { ON: true, SECS: 0.045 }, GUNBLAST: true,
  HELI: { ON: true, COUGH_HP: 0.6, COUGH_EVERY: 4.5, COUGH_SECS: 0.8, FIRE_HP: 0.18, WRECK_FIRE: 26, POPS: 2 },
  // smoke over a fight: heat per CELL u, shells / rockets / deaths / crashes add to it, it halves every HALF s
  COLUMN: { ON: true, CELL: 640, AT: 14, HALF: 20, LIFE: 32, UP: 300, APART: 1400, W: { shell: 3, rocket: 1, death: 1.5, crash: 9 } },
  FLARE: { ON: true, UP: 850, RISE: 1.5, LIFE: 7 },
  FINAL: { ON: true, SECS: 60, TICKETS: 20, MIN: 2.5, MAX: 6, CLEAR: 1500 },
};
const CFX_KIND = { arty: "shell", crash: "crash" };            // blast()'s src; everything else that bursts is a rocket
const cfx = { slots: Object.create(null), load: 0, q: [], men: [], menAt: -1, fullAt: 0, foot: [], footAt: -1, calls: 0, pri: 0, n: Object.create(null), seed: 20261222, whistle: 0, farAt: 0, craters: [], flashes: [], fires: new Map(), flares: [],
              heat: new Map(), heatAt: 0, pos: [], alive: [], crackAt: [], flagN: new Map(), wrecks: new Map(), final: false, finalAt: 0, finalRound: -1, tint: new Map(), pops: [] };
const CFX_POOLS = ["dust", "dirt", "splash", "leaves", "smoke", "column", "cough", "fire", "wfire", "snd_far", "snd_debris", "snd_ring", "snd_crack", "shake_s", "shake_f", "crater", "flash", "bflash", "flare_t", "flare_ct"];
function cfxOn() { return !!(CONFIG.CFX && CONFIG.CFX.ON); }
function cfxRnd() { cfx.seed = (Math.imul(cfx.seed, 1664525) + 1013904223) >>> 0; return cfx.seed / 4294967296; }
function cfxCount(k, n) { cfx.n[k] = (cfx.n[k] || 0) + (n || 1); }

// ---- pools: what this map has, found one pool a tick from the round's first tick on; an absent pool is an empty list
function cfxLoad() {
  const k = CFX_POOLS[cfx.load++], list = [];
  for (let i = 1; i <= 64; i++) { const e = ent("mv_cfx_" + k + "_" + i); if (!e) break; list.push({ e, i, k, until: 0 }); }
  if (k === "bflash") for (const s of list) { try { s.e.SetModelScale(4); } catch (err) {} }
  cfx.slots[k] = list;
}
// a slot free for secs s, or null (the pool is busy or the map has none): an effect that runs is never cut short for a new one. A burst with
// no human close by (cfx.pri > 0) leaves the last quarter of a pool to those that have one
function cfxSlot(k, secs) {
  const L = cfx.slots[k]; if (!L || !L.length) return null;
  let s = null, free = 0; for (const x of L) if (TNOW >= x.until) { free++; if (!s) s = x; }
  if (s && (cfx.pri < 1 || L.length < 4 || free > L.length / 4)) { s.until = TNOW + secs; return s; }
  cfxCount("full." + k); return null;
}
function cfxPut(s, pos, angles) { cfx.calls++; try { s.e.Teleport(angles ? { position: pos, angles } : { position: pos }); return true; } catch (err) { s.until = 1e9; return false; } }
function cfxIn(s, input, delay) { cfx.calls++; fireEnt(s.e, input, undefined, delay); }
function cfxPark(s) { cfx.calls++; parkEnt(s.e, 100 + s.i); s.until = 0; }
// a particle at pos for run s (the engine stops it: nothing here can forget to); fade = how long what it left still hangs
function cfxPuff(k, pos, run, fade, delay) {
  const s = cfxSlot(k, (delay || 0.02) + run + fade); if (!s || !cfxPut(s, pos)) return null;
  cfxIn(s, "Start", delay || 0.02); cfxIn(s, "Stop", (delay || 0.02) + run); cfxCount(k); return s;
}
function cfxSay(k, pos, secs, delay) { const s = cfxSlot(k, secs); if (s && cfxPut(s, pos)) { cfxIn(s, k.startsWith("snd") ? "StartSound" : "StartShake", delay || 0.02); cfxCount(k); } }

// a man who left: his slot's next owner has fallen nowhere yet
function cfxForget(slot) { cfx.pos[slot] = undefined; cfx.alive[slot] = false; cfx.crackAt[slot] = 0; }

// ---- the queue: pri 0 (a human within 900 u) .. 2
function cfxAsk(pri, fn) {
  const Q = cfx.q;
  if (Q.length >= CONFIG.CFX.QUEUE) {
    let w = 0; for (let i = 1; i < Q.length; i++) if (Q[i].pri >= Q[w].pri) w = i;
    cfxCount("dropped"); if (Q[w].pri <= pri) return; Q.splice(w, 1);
  }
  Q.push({ pri, at: TNOW, fn });
}
function cfxRun() {
  const Q = cfx.q, C = CONFIG.CFX;
  while (Q.length && cfx.calls < C.CALLS_TICK) {
    let b = 0; for (let i = 1; i < Q.length; i++) if (Q[i].pri < Q[b].pri) b = i;
    const j = Q.splice(b, 1)[0];
    if (TNOW - j.at > C.STALE) { cfxCount("stale"); continue; }
    cfx.pri = j.pri; j.fn();
  }
  cfx.pri = 0;
}

// ---- where
// the nearest human to a point; a dead one counts where he fell (he is watching it)
// (one list a tick for everything here: x, y, z of each human)
function cfxMen() {
  if (cfx.menAt === tickNo) return cfx.men;
  const M = cfx.men; let n = 0; cfx.menAt = tickNo;
  for (const r of roster) { if (r.bot) continue; const q = r.pos || cfx.pos[r.slot]; if (q && q.z > LOBBY_Z + 400) { M[n++] = q.x; M[n++] = q.y; M[n++] = q.z; } }
  M.length = n; return M;
}
function cfxNear(pos) { const M = cfxMen(); let d = 1e18; for (let i = 0; i < M.length; i += 3) { const x = M[i] - pos.x, y = M[i + 1] - pos.y, z = M[i + 2] - pos.z, e = x * x + y * y + z * z; if (e < d) d = e; } return Math.sqrt(d); }
// for a burst: the nearest human, is anyone 1000 .. 2500 u off (the faint shake), is anyone 2600 .. 13000 u off (the far report)
const cfxSee = { near: 0, mid: false, far: false };
function cfxLook(pos) {
  const M = cfxMen(), S = cfxSee; let d = 1e18; S.mid = false; S.far = false;
  for (let i = 0; i < M.length; i += 3) { const x = M[i] - pos.x, y = M[i + 1] - pos.y, z = M[i + 2] - pos.z, e = x * x + y * y + z * z; if (e < d) d = e; if (e >= 1e6) { if (e < 6.25e6) S.mid = true; else if (e >= 6.76e6 && e < 1.69e8) S.far = true; } }
  S.near = Math.sqrt(d); return S;
}
// is a man on foot higher up beside this point (a tower, a terrace, a steep bank)? Smoke that starts over the heads down here would be in his face
function cfxAbove(pos, r, lo, hi) { for (const q of roster) if (q.alive && !q.seated && q.pos && q.p.deployed && Math.abs(q.pos.x - pos.x) < r && Math.abs(q.pos.y - pos.y) < r && q.pos.z > pos.z + lo && q.pos.z < pos.z + hi) return true; return false; }
// what a burst lands on: "water", "stone", "trees" or "earth"
function cfxGround(pos) {
  if (pos.z < WATER_Z + 16) return "water";
  const b = LAYOUT.bridge; if (b && Math.abs(pos.x - b.x) < 110 && Math.abs(pos.y - b.y) < b.length / 2 && pos.z > b.deck_z - 12) return "stone";
  const G = CFX_GROUND, i = Math.floor((pos.x - G.x0) / G.cell), j = Math.floor((pos.y - G.y0) / G.cell);
  if (i < 0 || j < 0 || i >= G.nx || j >= G.ny) return "earth";
  const k = j * G.nx + i, h = parseInt(G.d[k >> 1], 16), v = k & 1 ? h & 3 : h >> 2;
  return v === 1 ? "trees" : v === 2 ? "stone" : "earth";
}

// ---- a burst. kind: shell, rocket, crash, pop (a wreck's own small ones), far (the last minute's). air: it went off against a helicopter
function cfxBurst(o) { if (!cfxOn()) return false; try { cfxDraw(o.pos, CFX_KIND[o.src] || "rocket", !!o.skipHeli); } catch (e) { logErr("combat fx burst", e); } return true; }
function cfxDraw(pos, kind, air, force) {
  const C = CONFIG.CFX, see = cfxLook(pos), near = see.near, mid = see.mid, heavy = kind === "shell" || kind === "crash", on = air ? "air" : force || cfxGround(pos);
  // what every burst always had, at once: flash, dirt, report, shake; the parts nobody could see or feel are left out
  if (kind === "far" || kind === "pop") cfx.calls += 5;
  const i = (pool.boom++ % CONFIG.POOL.BOOM) + 1, put = (nm) => { const e = need(nm + i); if (e) { try { e.Teleport({ position: pos }); } catch (err) {} } };
  put("mv_boom_fx_"); fire("mv_boom_fx_" + i, "Stop"); fire("mv_boom_fx_" + i, "Start", undefined, 0.02);
  if (on !== "air" && on !== "water" && kind !== "pop" && kind !== "far") { put("mv_dirt_fx_"); fire("mv_dirt_fx_" + i, "Stop"); fire("mv_dirt_fx_" + i, "Start", undefined, 0.02); }
  put("mv_boom_snd_"); fire("mv_boom_snd_" + i, "StartSound", undefined, 0.02);
  if (heavy && C.SHAKE >= 2) { if (near < 1100) { put("mv_shake_"); fire("mv_shake_" + i, "StartShake", undefined, 0.02); } }
  else if (C.SHAKE >= 1 && near < 700) cfxSay("shake_s", pos, 0.7);
  cfxCount("burst." + kind); cfxCount("on." + on);
  if (kind !== "far" && kind !== "pop") cfxHeat(pos, C.COLUMN.W[kind] || 1);
  // the added layers
  const pri = near < 900 ? 0 : near < 2000 ? 1 : 2, at = (up) => v3(pos.x, pos.y, pos.z + up);
  if (C.FARSOUND && (heavy || kind === "far") && TNOW - cfx.farAt >= C.FARSOUND_GAP && see.far) { cfx.farAt = TNOW; cfxAsk(1, () => cfxSay("snd_far", pos, 1.2)); }
  if (near > C.FAR || kind === "far" || kind === "pop") return;
  if (on === "water") { if (C.WATER) cfxAsk(pri, () => cfxPuff("splash", v3(pos.x, pos.y, WATER_Z + 2), C.SPLASH_SECS, 0.6)); }
  else if (on !== "air") {
    if (heavy && C.DIRT) cfxAsk(pri, () => cfxPuff("dirt", at(C.COLUMN_UP), 1.2, 0.8, 0.05));
    if (heavy && C.DUST) cfxAsk(pri, () => cfxPuff("dust", at(-4), C.DUST_SECS, 1.6, 0.05));
    if (C.CRATER.ON && (on !== "stone")) cfxAsk(2, () => cfxCrater(pos, kind));
  }
  if (C.LEAVES && on === "trees" && (heavy || near < 1500)) cfxAsk(pri, () => cfxPuff("leaves", at(C.LEAVES_UP), C.LEAVES_SECS, 5, 0.1));
  if (heavy && C.SMOKE && on !== "water" && !cfxAbove(pos, 260, 40, 480)) cfxAsk(pri + 1, () => cfxPuff("smoke", at(C.SMOKE_UP), C.SMOKE_SECS, 6, 0.3));
  if (heavy && C.SHAKE >= 3 && mid) cfxAsk(1, () => cfxSay("shake_f", pos, 1.1));
  if (heavy && C.DEBRIS && near < 900) cfxAsk(0, () => cfxSay("snd_debris", pos, 2.2, 0.3));
  if (heavy && C.RING && near < C.RING_R) cfxAsk(0, () => cfxSay("snd_ring", pos, 2.6, 0.1));
}
// a crater prop on open ground, turned to the slope. All out: the oldest one no human is near makes room (one older than SWAP s may go from
// MIN u), else this burst leaves none
function cfxCrater(pos, kind) {
  const K = CONFIG.CFX.CRATER, sc = K.SIZE[kind] || 1; let tr;
  const L = cfx.slots.crater; if (!L || !L.length || (cfx.craters.length >= L.length && TNOW < cfx.fullAt)) return;      // (all out: looked for room at most twice a second)
  for (const c of cfx.craters) { const x = c.pos.x - pos.x, y = c.pos.y - pos.y, m = 60 * c.sc; if (sc <= c.sc && x * x + y * y < m * m) { c.t = TNOW; return; } }
  if (cfx.craters.length >= L.length) cfx.fullAt = TNOW + 0.5;
  cfx.calls++; try { tr = Instance.TraceLine({ start: v3(pos.x, pos.y, pos.z + 24), end: v3(pos.x, pos.y, pos.z - 40), ignoreEntity: hitIgnore, ignorePlayers: true }); } catch (e) {}
  if (!tr || !tr.didHit || tr.startedInSolid || !finiteV(tr.end) || !tr.normal || tr.normal.z < K.NZ) return;
  if (tr.end.z > approxGround(pos.x, pos.y) + 90) return;                       // a roof, a wreck, a crate
  cfx.pri = 0; let s = cfxSlot("crater", 1e8);
  if (!s) {
    const c = cfx.craters.find((x) => cfxNear(x.pos) > K.KEEP) || cfx.craters.find((x) => TNOW - x.t > K.SWAP && cfxNear(x.pos) > K.MIN); if (!c) return;
    cfx.craters.splice(cfx.craters.indexOf(c), 1); s = c.s; s.until = TNOW + 1e8;
  }
  const u = vnorm(tr.normal), y = cfxRnd() * 2 * Math.PI, f0 = v3(Math.cos(y), Math.sin(y), 0), f = vnorm(vadd(f0, u, -vdot(f0, u)));
  const l = v3(u.y * f.z - u.z * f.y, u.z * f.x - u.x * f.z, u.x * f.y - u.y * f.x);
  if (!cfxPut(s, tr.end, anglesFromBasis(f, l, u))) return;
  cfx.calls++; try { s.e.SetModelScale(sc * (0.88 + 0.24 * cfxRnd())); } catch (e) {}
  cfx.craters.push({ s, pos: tr.end, sc, t: TNOW }); cfxCount("crater");
}
// its own round robin: the old one followed the burst counter, so two shells of a salvo falling together shared one emitter and the first went silent
function cfxWhistle() { if (!cfxOn() || !CONFIG.CFX.WHISTLE) return (pool.boom % CONFIG.POOL.BOOM) + 1; return (cfx.whistle++ % CONFIG.POOL.BOOM) + 1; }

// ---- guns
// a howitzer or launcher fires: a wide flash at the muzzle, dust off the ground in front (behind a launcher: its back blast), a knock for the crew
function cfxGun(g) { if (cfxOn() && CONFIG.CFX.GUNBLAST) try { cfxGunNow(g); } catch (e) { logErr("combat fx gun", e); } }
function cfxGunNow(g) {
  const C = CONFIG.CFX;
  const near = cfxNear(g.pos); if (near > C.FAR) return;
  const tp = tubePose(g, 0), a = tp.ang.yaw * D2R, k = g.team === T ? -130 : 150, m = gunMuzzle(g, 11), pri = near < 900 ? 0 : 1;
  if (C.FLASH.ON) cfxAsk(pri, () => cfxFlash("bflash", m, { pitch: tp.ang.pitch, yaw: tp.ang.yaw, roll: 0 }));
  if (C.DUST) cfxAsk(pri, () => cfxPuff("dust", v3(g.pos.x + Math.cos(a) * k, g.pos.y + Math.sin(a) * k, g.pos.z + 3), C.DUST_SECS, 1.6));
  if (C.SHAKE >= 1 && near < 600) cfxAsk(0, () => cfxSay("shake_s", g.pos, 0.7));
}
function cfxFlash(k, pos, ang) { const s = cfxSlot(k, 1e8); if (s && cfxPut(s, pos, ang)) { cfx.flashes.push({ s, at: TNOW + CONFIG.CFX.FLASH.SECS }); cfxCount(k); } }
// one round of an emplaced or helicopter gun (gunRound, after its hit test and tracer)
function cfxRound(st, muzzle, d, dist, team, src) { if (cfxOn()) try { cfxRoundNow(st, muzzle, d, dist, team, src); } catch (e) { logErr("combat fx round", e); } }
function cfxRoundNow(st, muzzle, d, dist, team, src) {
  const C = CONFIG.CFX;
  const t = tracers.length ? tracers[tracers.length - 1] : null;
  if (C.TRACER.ON && t && t.first && t.pos === muzzle && cfx.tint.get(t.ent) !== team) { cfx.tint.set(t.ent, team); cfx.calls++; try { t.ent.SetColor(C.TRACER[team]); } catch (e) {} }
  if (cfx.calls >= C.CALLS_TICK) return;
  if (src === "mount" && C.FLASH.ON && st.shots % 2 === 1) cfxFlash("flash", muzzle, { pitch: angOf(d).pitch, yaw: angOf(d).yaw, roll: (st.shots * 47) % 360 });
  const K = C.CRACK; if (!K.ON) return;
  if (cfx.footAt !== tickNo) { cfx.footAt = tickNo; cfx.foot.length = 0; for (const r of roster) if (!r.bot && r.alive && !r.seated && r.p.deployed) cfx.foot.push(r); }
  for (const r of cfx.foot) {
    if (r.team === team || TNOW < (cfx.crackAt[r.slot] || 0)) continue;
    const x = r.pos.x - muzzle.x, y = r.pos.y - muzzle.y, z = r.pos.z + 60 - muzzle.z, a = x * d.x + y * d.y + z * d.z;
    if (a < K.FROM || a > dist + 40 || x * x + y * y + z * z - a * a > K.R * K.R) continue;
    cfx.crackAt[r.slot] = TNOW + K.GAP; cfxSay("snd_crack", vadd(muzzle, d, a), 0.35); if (cfx.calls >= C.CALLS_TICK) return;
  }
}

// ---- helicopters: under COUGH_HP it coughs smoke, under SMOKE_HP the old steady smoke, under FIRE_HP or going down it burns
function cfxHeli(h) {
  const H = CONFIG.CFX.HELI, f = h.hp / (h.maxHp || 100), c = cfx.fires.get(h) || {}; cfx.fires.set(h, c);
  const up = H.ON && h.ent && (h.state === "flying" || h.state === "crashing"), burn = up && (h.state === "crashing" || h.engineOut || f < H.FIRE_HP), p = v3(h.pos.x, h.pos.y, h.pos.z + 70);
  if (burn && !c.s) { c.s = cfxSlot("fire", 1e8); if (c.s) { cfxPut(c.s, p); cfxIn(c.s, "Start"); cfxCount("fire"); } }
  else if (!burn && c.s) { cfxIn(c.s, "Stop"); c.s.until = TNOW + 1.5; c.s = null; }
  if (up && !burn && !h.smoking && h.state === "flying" && !h.landed && f < H.COUGH_HP && TNOW >= (c.at || 0)) { c.at = TNOW + H.COUGH_EVERY * (0.8 + 0.4 * cfxRnd()); c.g = cfxPuff("cough", p, H.COUGH_SECS, 2.5); c.gt = TNOW + H.COUGH_SECS; }
}
function cfxCrash(h, pos) { if (!cfxOn()) return false; try { cfxCrashNow(h, pos); } catch (e) { logErr("combat fx crash", e); } return true; }
function cfxCrashNow(h, pos) {
  cfxDraw(pos, "crash", false);
  const H = CONFIG.CFX.HELI; if (!H.ON) return;
  cfxHeli(h);                                      // (dead now: the fire that flew with it stops)
  const wet = pos.z < WATER_Z + 40, s = wet ? null : cfxSlot("wfire", H.WRECK_FIRE + 4);
  if (s) { cfxPut(s, v3(pos.x, pos.y, pos.z + 12)); cfxIn(s, "Start", 0.1); cfxIn(s, "Stop", H.WRECK_FIRE); cfxCount("wfire"); }
  for (let k = 0; k < H.POPS; k++) { const a = cfxRnd() * 2 * Math.PI, r = 40 + 70 * cfxRnd(); cfx.pops.push({ at: TNOW + 0.7 + k * 1.1 + 0.8 * cfxRnd(), pos: v3(pos.x + Math.cos(a) * r, pos.y + Math.sin(a) * r, pos.z + 50 * cfxRnd()) }); }
  cfx.wrecks.set(h, s ? { s, until: s.until } : null);
}
// ---- smoke over a fight, high over the ground: a landmark for everyone, no cover for anyone
function cfxHeat(pos, w) {
  const C = CONFIG.CFX.COLUMN; if (!C.ON) return;
  const k = Math.floor(pos.x / C.CELL) * 1000 + Math.floor(pos.y / C.CELL), c = cfx.heat.get(k);
  if (c) { c.v += w; c.x = pos.x; c.y = pos.y; } else cfx.heat.set(k, { v: w, x: pos.x, y: pos.y });
}
function cfxColumns() {
  const C = CONFIG.CFX.COLUMN, dt = TNOW - cfx.heatAt, m = Math.pow(0.5, dt / C.HALF); cfx.heatAt = TNOW;
  let b = null;
  for (const [k, c] of cfx.heat) {
    c.v *= m; if (c.v < 0.2) { cfx.heat.delete(k); continue; }
    if (c.v >= C.AT && (!b || c.v > b.v) && !(cfx.slots.column || []).some((s) => TNOW < s.until && s.x !== undefined && Math.hypot(s.x - c.x, s.y - c.y) < C.APART)) b = c;
  }
  if (b) cfxAsk(2, () => { const s = cfxPuff("column", v3(b.x, b.y, Math.max(WATER_Z, approxGround(b.x, b.y)) + C.UP), C.LIFE, 10); if (s) { s.x = b.x; s.y = b.y; } });
}
// ---- a flag taken: a signal flare in the takers' colour climbs over the pole and sinks out
function cfxFlare(f) {
  const s = CONFIG.CFX.FLARE.ON ? cfxSlot("flare_" + tagOf(f.owner), 1e8) : null; if (!s) return;
  const p = v3(f.pos.x, f.pos.y, f.pos.z + 190); if (!cfxPut(s, p)) return;
  cfx.flares.push({ s, p, t: TNOW }); cfxCount("flare");
}
function cfxFlares() {
  const F = CONFIG.CFX.FLARE;
  for (let i = cfx.flares.length - 1; i >= 0; i--) {
    const x = cfx.flares[i], t = TNOW - x.t; if (t >= F.LIFE) { cfxPark(x.s); cfx.flares.splice(i, 1); continue; }
    const u = Math.min(1, t / F.RISE), z = F.UP * (1 - (1 - u) * (1 - u)) - Math.max(0, t - F.RISE) * 45;
    cfx.calls++; try { x.s.e.Move({ position: v3(x.p.x + 14 * t, x.p.y + 9 * t, x.p.z + z) }); } catch (e) {}
  }
}
// ---- the last minute (or a side nearly out of tickets): said once, and the guns beyond the wall do not stop until it is over
function cfxFinal() {
  const F = CONFIG.CFX.FINAL; if (!F.ON) return;
  const left = CONFIG.CONQUEST.ROUND_SECONDS - (TNOW - game.start);
  if (game.over || game.phase !== "battle" || !(left <= F.SECS || Math.min(game.tickets[T], game.tickets[CT]) <= F.TICKETS)) { cfx.finalAt = 0; return; }
  if (left <= F.SECS && left > F.SECS - 5 && cfx.finalRound !== game.round) {
    cfx.finalRound = game.round; uiAnnounce(null, "FINAL MINUTE", TEAM_NAME[T] + " " + game.tickets[T] + "  :  " + TEAM_NAME[CT] + " " + game.tickets[CT] + " TICKETS", "warn", 4); sting("mv.last_tickets"); cfxCount("final");
  }
  if (TNOW < cfx.finalAt || !RING_POLY) return;
  cfx.finalAt = TNOW + F.MIN + cfxRnd() * (F.MAX - F.MIN);
  const n = RING_POLY.length, i = Math.floor(cfxRnd() * n), a = RING_POLY[i], b = RING_POLY[(i + 1) % n], u = cfxRnd(), x = (a[0] + (b[0] - a[0]) * u) * 0.98, y = (a[1] + (b[1] - a[1]) * u) * 0.98, p = v3(x, y, approxGround(x, y) + 40);
  if (Math.abs(x) < AIRX && Math.abs(y) < AIRY && cfxNear(p) > F.CLEAR) cfxAsk(1, () => cfxDraw(p, "far", false));
}

// ---- every tick
function tickCombatFx() {
  if (!cfxOn()) return;
  if (cfx.load < CFX_POOLS.length) cfxLoad();
  const C = CONFIG.CFX;
  for (let i = cfx.flashes.length - 1; i >= 0; i--) if (TNOW >= cfx.flashes[i].at) { cfxPark(cfx.flashes[i].s); cfx.flashes.splice(i, 1); }
  for (let i = cfx.pops.length - 1; i >= 0; i--) if (TNOW >= cfx.pops[i].at) { const p = cfx.pops[i]; cfx.pops.splice(i, 1); cfxAsk(1, () => cfxDraw(p.pos, p.kind || "pop", false)); }
  if (C.HELI.ON || cfx.fires.size) {
    if (tickNo % 4 === 1) { for (const h of allHelis) if ((C.HELI.ON && h.state !== "parked") || cfx.fires.has(h)) cfxHeli(h); if (!C.HELI.ON) cfx.fires.clear(); }
    if (tickNo % 2 === 0) for (const [h, c] of cfx.fires) { if (c.s) cfxPut(c.s, v3(h.pos.x, h.pos.y, h.pos.z + 70)); if (c.g && TNOW < c.gt) cfxPut(c.g, v3(h.pos.x, h.pos.y, h.pos.z + 70)); }
  }
  if (cfx.flares.length && tickNo % 4 === 2) cfxFlares();
  if (tickNo % 16 === 3) {
    for (const r of roster) {                      // where everyone was last alive; a death warms the place
      if (r.alive && r.pos && r.p.deployed) { cfx.pos[r.slot] = r.pos; cfx.alive[r.slot] = true; }
      else if (cfx.alive[r.slot]) { cfx.alive[r.slot] = false; if (!r.alive) cfxHeat(cfx.pos[r.slot], C.COLUMN.W.death); }
    }
    for (const f of flags) { const n = cfx.flagN.get(f.id); if (n !== undefined && f.changes > n && f.owner) cfxFlare(f); cfx.flagN.set(f.id, f.changes); }
    for (const [h, w] of cfx.wrecks) if (!h.wreckOut) { cfx.wrecks.delete(h); if (w && w.s.until === w.until && w.until > TNOW + 4) cfxIn(w.s, "Stop"); }      // (another time: the emitter burns at a newer wreck)
  }
  if (tickNo % 64 === 7) {
    if (C.COLUMN.ON) cfxColumns();
    const K = C.CRATER, i = cfx.craters.findIndex((c) => TNOW - c.t > K.LIFE && cfxNear(c.pos) > K.KEEP); if (i >= 0) { cfxPark(cfx.craters[i].s); cfx.craters.splice(i, 1); }
  }
  if (tickNo % 32 === 9) cfxFinal();
  if (cfx.q.length) cfxRun();
  if (cfx.calls > (cfx.n.callsMax || 0)) cfx.n.callsMax = cfx.calls;
  if (cfx.calls) cfxCount("calls", cfx.calls);
  cfx.calls = 0;
}
// a round ends. soft: the script resets the same entities, so what runs is stopped and parked; else CS2 has made new ones: looked up again
function cfxClear(soft) { try { cfxClearNow(soft); } catch (e) { logErr("combat fx clear", e); } }
function cfxClearNow(soft) {
  if (soft) for (const k in cfx.slots) for (const s of cfx.slots[k]) {
    if (TNOW < s.until && s.until < 1e9) { if (k.startsWith("snd") || k.startsWith("shake")) {} else if (k === "crater" || k.includes("fla")) parkEnt(s.e, 100 + s.i); else fireEnt(s.e, "Stop"); }
    s.until = 0;
  }
  else { cfx.slots = Object.create(null); cfx.load = 0; cfx.tint.clear(); }
  cfx.q.length = 0; cfx.craters.length = 0; cfx.flashes.length = 0; cfx.flares.length = 0; cfx.pops.length = 0; cfx.fires.clear(); cfx.wrecks.clear(); cfx.heat.clear(); cfx.flagN.clear();
  cfx.pos.length = 0; cfx.alive.length = 0; cfx.crackAt.length = 0; cfx.finalAt = 0; cfx.fullAt = 0; cfx.calls = 0;
}
// how many slots of each pool are in use (tests, mv_fx stats)
function cfxLive() { const o = {}; for (const k in cfx.slots) { let n = 0; for (const s of cfx.slots[k]) if (TNOW < s.until && s.until < 1e9) n++; o[k] = n; } return o; }

// ---- the test command: `mv_fx <what>` in the console, sv_cheats 1. Shown where the first living human on foot looks (or `mv_fx <what> <u>` ahead)
function cfxTest(args) {
  TNOW = now();
  const w = String(args || "").replace(/^\s*mv_fx\b/, "").replace(/"/g, "").trim().toLowerCase().split(/\s+/), what = w[0] || "help", C = /** @type {any} */ (CONFIG.CFX);
  if (what === "stats") { log("fx live " + JSON.stringify(cfxLive()) + " counts " + JSON.stringify(cfx.n) + " queue " + cfx.q.length); return; }
  if (what === "clear") { cfxClear(true); return; }
  if (what === "on" || what === "off") {
    const k = (w[1] || "on").toUpperCase(), on = what === "on";
    if (k === "ON" || !(k in C)) { if (!on) cfxClear(true); C.ON = on; } else if (typeof C[k] === "object") C[k].ON = on; else if (k === "SHAKE") C.SHAKE = on ? 3 : 0; else if (typeof C[k] === "boolean") C[k] = on;
    log("fx " + k + " " + what); return;
  }
  const r = roster.find((x) => !x.bot && x.alive && x.p.deployed && x.pawn && !x.seated); if (!r) { log("mv_fx: nobody on foot"); return; }
  const eye = eyeOf(r.pawn), dir = dirOf(eye), from = v3(r.pos.x, r.pos.y, r.pos.z + 62), ahead = +w[1] || +w[2] || 0;
  let at; if (ahead) { const x = r.pos.x + Math.cos(eye.yaw * D2R) * ahead, y = r.pos.y + Math.sin(eye.yaw * D2R) * ahead; at = v3(x, y, groundZ(x, y, r.pos.z + 400) + 8); }
  else { let tr; try { tr = Instance.TraceLine({ start: from, end: vadd(from, dir, 6000), ignoreEntity: hitIgnore, ignorePlayers: true }); } catch (e) {} at = tr && tr.didHit ? vadd(tr.end, dir, -4) : vadd(from, dir, 1500); }
  const heli = allHelis.filter((h) => h.ent && h.state !== "dead").sort((a, b) => dist3(a.pos, r.pos) - dist3(b.pos, r.pos))[0];
  const T_ = {
    shell: () => cfxDraw(at, "shell", false), rocket: () => cfxDraw(at, "rocket", false), air: () => cfxDraw(vadd(from, dir, 900), "rocket", true), old: () => effects(at, false),
    water: () => cfxDraw(v3(at.x, at.y, WATER_Z + 2), "shell", false, "water"), trees: () => cfxDraw(at, "shell", false, "trees"), stone: () => cfxDraw(at, "shell", false, "stone"),
    dust: () => cfxPuff("dust", at, C.DUST_SECS, 1.6), smoke: () => cfxPuff("smoke", v3(at.x, at.y, at.z + C.SMOKE_UP), C.SMOKE_SECS, 6), leaves: () => cfxPuff("leaves", v3(at.x, at.y, at.z + C.LEAVES_UP), C.LEAVES_SECS, 5),
    crater: () => cfxCrater(at, "shell"), column: () => cfxPuff("column", v3(at.x, at.y, at.z + C.COLUMN.UP), C.COLUMN.LIFE, 10),
    ring: () => cfxSay("snd_ring", at, 2.6), debris: () => cfxSay("snd_debris", at, 2.2), far: () => cfxSay("snd_far", at, 1.2), crack: () => cfxSay("snd_crack", v3(from.x + 60, from.y, from.z), 0.35),
    shake: () => cfxSay("shake_s", r.pos, 0.7), rumble: () => cfxSay("shake_f", r.pos, 1.1), flash: () => cfxFlash("flash", vadd(from, dir, 160), eye), bflash: () => cfxFlash("bflash", vadd(from, dir, 400), eye),
    tracer: () => { const m = vadd(from, dir, 60); tracer(m, dir, 4000); cfxRound(gunFresh(), m, dir, 4000, w[1] === "ct" ? CT : T, "test"); },
    whistle: () => { const k = "mv_whistle_snd_" + cfxWhistle(), e = need(k); if (e) { e.Teleport({ position: v3(at.x, at.y, at.z + 300) }); fire(k, "StartSound"); } cfx.pops.push({ at: TNOW + CONFIG.ARTY.WHISTLE, pos: at, kind: "shell" }); },
    gun: () => { const g = guns[T].concat(guns[CT]).sort((a, b) => dist2(a.pos, r.pos) - dist2(b.pos, r.pos))[0]; if (g) gunReport(g); },
    heli1: () => { if (heli) heli.hp = heli.maxHp * 0.5; }, heli2: () => { if (heli) { heli.hp = heli.maxHp * 0.3; setSmoke(heli, true); } }, heli3: () => { if (heli) { heli.hp = heli.maxHp * 0.1; setSmoke(heli, true); } }, crash: () => { if (heli) { heli.hp = 0; startCrash(heli); } },
    flare: () => { const f = flags.slice().sort((a, b) => dist2(a.pos, r.pos) - dist2(b.pos, r.pos))[0]; if (f) cfxFlare({ pos: f.pos, owner: w[1] === "ct" ? CT : T }); },
    final: () => { cfx.finalRound = -1; game.start = TNOW - CONFIG.CONQUEST.ROUND_SECONDS + 60; },
    salvo: () => { for (let k = 0; k < 12; k++) cfx.pops.push({ at: TNOW + 0.4 * k, pos: v3(at.x + 600 * (cfxRnd() - 0.5), at.y + 600 * (cfxRnd() - 0.5), at.z), kind: "shell" }); },
  };
  if (!Object.prototype.hasOwnProperty.call(T_, what)) { log("mv_fx: " + Object.keys(T_).join(" ") + " | on <NAME> | off <NAME> | stats | clear"); return; }
  T_[what](); log("mv_fx " + what + " at " + Math.round(at.x) + " " + Math.round(at.y) + " " + Math.round(at.z));
}
try { Console.RegisterCheatCommand("mv_fx", (args) => { try { cfxTest(args); } catch (e) { logErr("mv_fx", e); } }); } catch (e) {}
