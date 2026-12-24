// fxpool.js: pooled combat effects for a cs_script: particles, props, sounds and camera shakes that the map already holds are borrowed,
// moved to the place, started and stopped again. For anyone whose script shows bursts, dust, flashes, craters, cracks or shakes.
// Cosmetic by design: it never deals damage, moves a player or draws from Math.random, so a match plays the same with effects on or off.
//
// Use: a module for create/build_script.mjs (copy it to <modules>/NN_fxpool.js), or paste it under the one import line of a script; it needs
// Instance, Entities and Console from "cs_script/point_script". No import, no export: all modules share one scope.
//   const fx = makeFxPool({ PREFIX: "my_fx_", BUDGET: 256, POOLS: {
//     dust: { kind: "particle", secs: 0.5, fade: 1.6 },    crater: { kind: "prop", secs: 180 },    flash: { kind: "prop", secs: 0.05, full: "refuse" },
//     boom: { kind: "sound", secs: 3 },                    jolt: { kind: "shake", secs: 0.7 } } });
//   fx.play("dust", pos);   const h = fx.play("fire", pos, { secs: 20 });   fx.move(h, pos2);   fx.stop(h);      // (play: a handle, or null = skipped)
//   Every tick, in the think:                                        fx.tick();
//   Instance.OnBeginRoundRestart(() => fx.clear());   Instance.OnRoundStart(() => fx.clear());      // (CS2 makes the map's entities anew in between)
//   (a script that has these handlers already: put fx.clear() into them. What CS2 does with a second handler for one event is not known)
//   Instance.OnScriptReload({ before: () => { fx.clear(); return null; } });
//   fx.set(false) switches all of it off;   fx.live(), fx.count: what is in use, what was played, dropped, skipped.
//
// What the map must hold (place by hand or with your generator; nothing here makes them). Names: PREFIX + pool + "_" + 1, 2, 3 ... without a gap.
// How many there are is the hard limit on what can be live at once; 4 to 8 a pool, 32 for lasting marks. A pool the map lacks is skipped.
//   kind      class                 keys                                                                          sent by this module
//   particle  info_particle_system  effect_name <path .vpcf>, start_active 0                                      Start, Stop
//   prop      prop_dynamic          model <path .vmdl>, solid 0, disableshadows 1; parked out of sight (PARK)      -
//   sound     point_soundevent      soundName <event name>, startOnSpawn 0, toLocalPlayer 0, stopOnNew 0, saveAndRestore 0   StartSound, StopSound
//   shake     env_shake             amplitude 3, radius 600, duration 0.6, frequency 40, spawnflags 0             StartShake, StopShake
//
// Rules it keeps
// - secs = how long it runs until it is stopped (a prop: parked; a sound: its length; Infinity = until it is borrowed or cleared), fade = how
//   long what it left still hangs: so long the entity counts as in use. Both can be set for the pool or for one play.
// - All in use: the one that began longest ago is borrowed (full: "refuse" = skip the new one instead). A free one is taken first, longest idle first.
// - The stop is counted here, not sent ahead as a delayed input: a delayed Stop would hit the next borrower, and a delayed Start would come after clear().
// - BUDGET engine calls a second (BURST at once): an effect that no longer fits is dropped, a stop never is. BUDGET 0: nothing plays. (Lookup and clear() are outside it.)
// - The first lookup of a pool, one pool a tick, also stops and parks all of it: what an earlier life of the script left running ends there.
// - A call that throws is caught and logged once a pool. Not moved = not started; a stop that failed is tried again, 3 times, 1 s apart.
// - An entity that has gone away leaves the pool and the next one is taken; an empty pool is looked up again after 1 s.
//
// How far checked: Simulated (create/test/fxpool_test.mjs on the stand-in engine); api.py --strict and tscheck.sh pass (tscheck.sh with the import line above it). The script it was taken from
// is Simulated only as well: not seen in CS2. Assumed until seen: a looping stock particle fades when it gets Stop; StopShake ends a shake early.
// AI-generated code for skink52's cs2mapping. Licence: PolyForm Noncommercial 1.0.0 (see LICENSE).

/** @param {any} [cfg] */
function makeFxPool(cfg) {
  // PARK: where idle props wait, STEP u apart along x. MAX: the highest number looked for in a name
  const C = Object.assign({ ON: true, PREFIX: "fx_", TAG: "fx", BUDGET: 256, BURST: 64, PARK: { x: 0, y: 0, z: -4000 }, STEP: 60, MAX: 64, POOLS: {} }, cfg);
  const KIND = {
    particle: { on: "Start", off: "Stop", cost: 3 }, prop: { on: "", off: "", cost: 2 },
    sound: { on: "StartSound", off: "StopSound", cost: 3 }, shake: { on: "StartShake", off: "StopShake", cost: 3 },
  };
  const names = Object.keys(C.POOLS), pools = new Map(), said = new Set(), active = [];
  const count = { played: 0, borrowed: 0, refused: 0, dropped: 0, skipped: 0, errors: 0 };
  if (!(C.BUDGET > 0)) C.BURST = 0;
  let tokens = C.BURST, filledAt = -1, seed = 20261223, next = 0, order = 0;

  const say = (key, text) => { if (said.has(key)) return; said.add(key); try { Console.Log("[" + C.TAG + "] " + text); } catch (e) {} };
  const good = (v) => !!v && Number.isFinite(v.x) && Number.isFinite(v.y) && Number.isFinite(v.z);
  /** every engine call goes through here. false: it threw @param {any} s @param {(e: any) => void} fn */
  function call(s, fn) {
    try { fn(s.e); return true; } catch (e) {
      count.errors++; say("err " + s.pool.name, "pool " + s.pool.name + ": " + (e && e.message ? e.message : e));
      try { if (!s.e.IsValid()) s.gone = true; } catch (e2) { s.gone = true; }
      return false;
    }
  }
  const num = (v, d) => (typeof v === "number" && !Number.isNaN(v) ? v : d);
  const input = (s, name) => call(s, (e) => e.FireInput({ input: name }));
  function halt(s) {      // it stops, now
    if (s.pool.kind === "prop") return call(s, (e) => e.Teleport({ position: { x: C.PARK.x + C.STEP * s.i, y: C.PARK.y, z: C.PARK.z } }));
    return input(s, KIND[s.pool.kind].off);
  }
  function release(s, t) { const i = active.indexOf(s); if (i >= 0) active.splice(i, 1); s.gen++; s.startAt = s.stopAt = s.tries = 0; s.until = t; }

  /** the entities of a pool, looked up at first use; undefined: not declared, or not in the map @param {string} name @param {number} t */
  function find(name, t) {
    let p = pools.get(name);
    if (p && (p.slots.length || t < p.retryAt)) return p.slots.length ? p : undefined;
    const def = C.POOLS[name];
    if (!def || !KIND[def.kind]) { say("pool " + name, "no pool \"" + name + "\" in the settings: its effects are skipped"); return undefined; }
    if (!p) pools.set(name, p = { name, kind: def.kind, def, slots: [], retryAt: 0 });
    try {
      for (let i = 1; i <= C.MAX; i++) {
        const e = Entities.FindByName(C.PREFIX + name + "_" + i)[0]; if (!e) break;
        p.slots.push({ e, i, pool: p, gen: 0, seq: 0, startAt: 0, stopAt: 0, until: 0, fade: 0, tries: 0, gone: false, scaled: false, turned: false });
      }
    } catch (e) { count.errors++; say("err " + name, "pool " + name + ": " + (e && e.message ? e.message : e)); p.slots.length = 0; p.retryAt = t + 1; return undefined; }
    if (!p.slots.length) { p.retryAt = Infinity; say("pool " + name, "the map has no " + C.PREFIX + name + "_1: its effects are skipped"); return undefined; }
    for (const s of p.slots) halt(s);
    return p;
  }
  function lost(s) { try { return s.gone || !s.e.IsValid(); } catch (e) { return true; } }
  function drop(s, t) { const L = s.pool.slots, i = L.indexOf(s); release(s, t); if (i >= 0) L.splice(i, 1); if (!L.length) s.pool.retryAt = t + 1; }
  function fill(t) { if (filledAt < 0 || t < filledAt) filledAt = t; tokens = Math.min(C.BURST, tokens + (t - filledAt) * C.BUDGET); filledAt = t; }

  /** @param {string} name @param {any} pos @param {any} o */
  function start(name, pos, o) {
    const t = Instance.GetGameTime(), p = find(name, t);
    if (!p || !good(pos)) { count.skipped++; return null; }
    let s = null, busy = null;
    for (;;) {      // until one is found that is still there (CS2 may only log a call on an entity that is gone, so ask)
      s = busy = null;
      for (const x of p.slots) { if (x.until <= t) { if (!s || x.seq < s.seq) s = x; } else if (!busy || x.seq < busy.seq) busy = x; }
      if (!s && !busy) { count.skipped++; return null; }
      if (!s && (o.full || p.def.full) === "refuse") { count.refused++; return null; }
      if (!lost(s || busy)) break;
      drop(s || busy, t);
    }
    const K = KIND[p.kind], cost = K.cost + (o.scale !== undefined || p.def.scale !== undefined ? 1 : 0) + (s ? 0 : 1);
    fill(t); if (tokens < cost) { count.dropped++; return null; }
    if (!s) { s = busy; count.borrowed++; }
    if (s.stopAt && !s.startAt && p.kind !== "prop") halt(s);      // (borrowed, or due in this very tick. A prop is only moved; one that has not begun needs no stop)
    release(s, t);
    const to = /** @type {any} */ ({ position: { x: pos.x, y: pos.y, z: pos.z } }); const sc = o.scale !== undefined ? o.scale : p.def.scale !== undefined ? p.def.scale : s.scaled ? 1 : undefined;
    if (o.angles || s.turned) to.angles = o.angles || { pitch: 0, yaw: 0, roll: 0 };      // (nothing left over from the one before)
    const moved = !s.gone && call(s, (e) => e.Teleport(to));
    if (moved) { s.turned = !!o.angles; if (sc !== undefined && p.kind === "prop" && call(s, (e) => e.SetModelScale(sc))) s.scaled = sc !== 1; }
    tokens -= cost;
    if (s.gone) drop(s, t);
    if (!moved) { if (p.kind === "prop" && !s.gone) halt(s); s.seq = ++order; count.skipped++; return null; }      // (it would show at the place of the one before)
    const secs = num(o.secs, num(p.def.secs, 1)), at = t + Math.max(0.01, num(o.delay, 0)); s.fade = num(o.fade, num(p.def.fade, 0));
    s.seq = ++order; s.startAt = K.on ? at : 0; s.stopAt = at + secs; s.until = s.stopAt + s.fade;      // (0.01: never in the tick that moved it)
    active.push(s); count.played++;
    return { s, gen: s.gen };
  }
  const again = (s, t) => !s.gone && s.tries++ < 3 && (s.stopAt = t + 1, s.until = Math.max(s.until, s.stopAt), true);      // the stop failed: once more, later
  const mine = (h) => !!h && !!h.s && h.gen === h.s.gen && active.includes(h.s);

  return {
    count, on: () => C.ON,
    /** Shows one. o: secs, fade, delay, angles, scale (props), full. A handle for move / stop, or null when it was skipped; never throws
     * @param {string} name @param {any} pos @param {any} [o] */
    play(name, pos, o) {
      if (!C.ON) return null;
      try { return start(name, pos, o || {}); } catch (e) { count.errors++; say("err play", "play " + name + ": " + (e && e.message ? e.message : e)); return null; }
    },
    /** One that follows something. False: it is over, was borrowed by another, or the budget is used up @param {any} h @param {any} pos @param {any} [angles] */
    move(h, pos, angles) {
      if (!mine(h) || !good(pos)) return false;
      if (tokens < 1) { count.dropped++; return false; }
      const to = /** @type {any} */ ({ position: { x: pos.x, y: pos.y, z: pos.z } }); if (angles) to.angles = angles;
      tokens--; return call(h.s, (e) => { if (h.s.pool.kind === "prop") e.Move(to); else e.Teleport(to); });      // (CS2 does not draw a prop Teleported every tick)
    },
    /** Ends one before its time @param {any} h */
    stop(h) { if (!mine(h)) return false; const s = h.s; s.startAt = 0; if (halt(s) || !again(s, filledAt)) release(s, filledAt + s.fade); return true; },
    /** Every tick, from the think: starts and stops what is due, looks up one pool */
    tick() {
      if (!C.ON) return;
      let t; try { t = Instance.GetGameTime(); } catch (e) { return; }
      fill(t);
      if (next < names.length) find(names[next++], t);
      for (let i = active.length - 1; i >= 0; i--) {
        const s = active[i], K = KIND[s.pool.kind];
        if (s.startAt && t >= s.startAt) { s.startAt = 0; input(s, K.on); }
        else if (t >= s.stopAt) { const until = s.until; if (halt(s) || !again(s, t)) release(s, until); }
        if (s.gone) drop(s, t);
      }
    },
    /** Round restart, script reload: everything stops now and nothing is still to come; the entities are looked up again */
    clear() {
      for (const s of active.slice()) halt(s);
      active.length = 0; pools.clear(); next = 0; tokens = C.BURST; filledAt = -1;
    },
    /** @param {boolean} on */
    set(on) { if (!on) this.clear(); C.ON = !!on; },
    /** 0 .. 1 for scatter and turns, from a row of its own: the game's Math.random is not touched */
    rnd() { seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0; return seed / 4294967296; },
    /** pool -> how many are in use now */
    live() { const o = {}; for (const s of active) o[s.pool.name] = (o[s.pool.name] || 0) + 1; return o; },
  };
}
