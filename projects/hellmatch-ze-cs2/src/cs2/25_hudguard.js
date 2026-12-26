// hudguard.js: no HUD panel of a player somebody watched stays on that somebody's screen. Neutral cs_script code, joined into a map script before its HUD code
// (no import of its own). Master: create/hudguard.js; project copies are kept the same by create/libsync.py. Test: create/test/hudstuck.mjs. AI-generated (Claude) for skink52.
//
// The fault (mg_monsoon, 26 Dec 2026, two players on a dedicated server; the cause is read from client.dll of 17 Dec 2026): with `observable 1` on a custom_hud_layout
// whoever watches a player (dead, spectator, no side yet) is shown that player's panels, on the layout copy of the watched one. When he stops watching, the client looks
// up again only the entries (panel, class) that copy holds for HIM or for everybody. What has neither stays on his screen until he joins again.
// The cure, for a map as it is: a value for EVERYBODY. A player's own value goes before it, so it hides nothing of anybody's; a change of it makes every client look the
// entry up again. It alternates between "off" and "not set", which look the same, so nothing flickers.
//   1. `pairs`: the classes that make a panel or a screen visible, for everybody. A round over all copies every EVERY s, and at once after soon() (a spawn, a join, a side change).
//   2. what the watched player had on when somebody stopped watching him (letters, bars, colours), for that somebody only: "off", and AGAIN s later "not set".
//      On the copy of the watched one, also when another copy serves him: a script may put him on that one later.
// Cost: one entry per pair and copy (CS2 never frees an entry before the map changes), and of point 2 entries for one player he mostly comes to use himself.
// The lasting cure is observable 0 in the map.
//
//   const guard = new HudGuard({ ON: true, EVERY: 2, AGAIN: 0.6, POLL: 0.0625, CALLS: 200 }, [['root', 'stOn'], ...], {
//     copies: () => [ent, ...],             the layout entities in use, always in the same order (undefined for one that is not there)
//     copyOf: (slot) => 0,                  the index of the copy that serves this player, -1 for none yet
//     shown: (slot) => [[panel, cls], ...], the classes switched on for this player now
//     note: (copy, panel, cls) => {} });    optional: a new entry of point 1 (for the script's estimate of the layout's packed size)
//   With many copies name only the classes on the root (IRONFRAME, 24 copies): each change goes to every client.
//   a pair may carry `true` as its third value: a class the panel has in the layout file from the start (its value for everybody is "on" or "not set")
//   guard.soon(now) after a spawn, a join, a side change, a round start;  guard.tick(now, Instance.GetAllPlayerControllers()) once a server tick, after the HUD's own writes

/** the slot of the player this one is watching, or -1 (alive, nobody, or the free camera) @param {any} ctrl */
function hudWatchedSlot(ctrl) {
  try {
    const pawn = ctrl.GetPlayerPawn();
    if (pawn && pawn.IsValid() && pawn.IsAlive()) return -1;
    const obs = ctrl.GetObserverPawn();
    if (!obs || !obs.IsValid()) return -1;
    const mode = obs.GetObserverMode();
    if (mode === 0 || mode === 4) return -1;      // CSObserverMode NONE, ROAMING
    const t = obs.GetObserverTarget();
    const c = t && t.IsValid() && t.GetPlayerController ? t.GetPlayerController() : undefined;
    return c ? c.GetPlayerSlot() : -1;
  } catch (err) { return -1; }                     // (a pawn that has just gone away)
}

class HudGuard {
  /** @param {any} cfg @param {any[][]} pairs @param {any} io */
  constructor(cfg, pairs, io) {
    this.cfg = cfg; this.io = io;
    this.pairs = pairs.map((p) => ({ panel: p[0], cls: p[1], from: p[2] === true, key: p[0] + '#' + p[1] }));
    this.keys = new Set(this.pairs.map((p) => p.key));
    /** @type {any[]} */ this.lays = [];           // per copy: { ent, set: the value for everybody is set now }
    /** @type {any[]} */ this.queue = [];          // { at, slot, k, off, list: [[panel, cls], ...] } point 2
    /** @type {Map<number, any>} */ this.eyes = new Map();   // slot -> { ctrl, target, had: what the watched one had on at the last look, rest: the same of those watched before him }
    this.next = 0; this.at = 0; this.rush = 0; this.rushAt = -99; this.again = 0; this.pollAt = 0; this.humans = 0; this.calls = 0;
  }
  /** all copies in the next ticks (one a tick), and once more AGAIN s later: the first may reach a client before he has stopped watching @param {number} now */
  soon(now) {
    if (now >= this.rushAt + this.cfg.AGAIN) { this.rush = Infinity; this.rushAt = now; }
    if (!this.again) this.again = now + this.cfg.AGAIN;
  }
  cover(k, ent) {
    let L = this.lays[k]; const first = !L || L.ent !== ent;
    if (first) L = this.lays[k] = { ent, set: false };
    L.set = !L.set; this.calls += this.pairs.length;
    for (const p of this.pairs) {
      if (L.set) ent.SetHasClass(p.panel, p.cls, p.from); else ent.SetHasClass(p.panel, p.cls);
      if (first && this.io.note) this.io.note(k, p.panel, p.cls);
    }
  }
  /** what `slot` has on, as key -> [copy, panel, cls] */
  look(slot) {
    const m = new Map(), k = this.io.copyOf(slot);
    if (k >= 0) for (const [panel, cls] of this.io.shown(slot) || []) { const key = panel + '#' + cls; if (!this.keys.has(key)) m.set(key, [k, panel, cls]); }
    return m;
  }
  /** all: every player; else only those who were watching somebody at the last look */
  poll(now, ctrls, all) {
    const snap = new Map(), here = new Set();
    const look = (slot) => { let m = snap.get(slot); if (!m) snap.set(slot, m = this.look(slot)); return m; };
    for (const c of ctrls) {
      if (!c || !c.IsValid() || c.IsBot()) continue;
      const slot = c.GetPlayerSlot(), w = hudWatchedSlot(c), t = w === slot ? -1 : w; let e = this.eyes.get(slot);
      here.add(slot);
      if (e && e.target !== t) for (const m of [e.had, look(e.target)]) for (const [key, v] of m) e.rest.set(key, v);
      if (t < 0) {
        if (!e) continue;
        this.eyes.delete(slot);
        const by = new Map(); for (const [k, panel, cls] of e.rest.values()) { let l = by.get(k); if (!l) by.set(k, l = []); l.push([panel, cls]); }
        for (const [k, list] of by) this.queue.push({ at: now, slot, k, off: true, list }, { at: now + this.cfg.AGAIN, slot, k, off: false, list });
        continue;
      }
      if (!e) this.eyes.set(slot, e = { ctrl: c, target: t, had: null, rest: new Map() });
      e.ctrl = c; e.target = t; e.had = look(t);
    }
    if (!all) return;
    this.humans = here.size;
    for (const slot of [...this.eyes.keys()]) if (!here.has(slot)) this.eyes.delete(slot);
  }
  flush(now, ents) {
    let n = 0;
    while (this.queue.length && n < this.cfg.CALLS) {
      const i = this.queue.findIndex((q) => q.at <= now); if (i < 0) return;
      const q = this.queue.splice(i, 1)[0], ent = ents[q.k];
      if (!ent) continue;
      const mine = this.io.copyOf(q.slot) === q.k ? this.look(q.slot) : new Map();      // (what he has on himself by now stays)
      for (const [panel, cls] of q.list) if (!mine.has(panel + '#' + cls)) {
        if (q.off) ent.SetHasClassForPlayer(q.slot, panel, cls, false); else ent.SetHasClassForPlayer(q.slot, panel, cls);
        n++;
      }
    }
    this.calls += n;
  }
  /** once a server tick @param {number} now @param {any[]} ctrls every player controller */
  tick(now, ctrls) {
    const C = this.cfg;
    if (!C || !C.ON) return;
    const ents = this.io.copies(), n = ents.length;
    if (!n) return;
    if (now >= this.pollAt || now < this.pollAt - 1) { this.pollAt = now + C.POLL; this.poll(now, ctrls, true); }
    else if (this.eyes.size) this.poll(now, [...this.eyes.values()].map((e) => e.ctrl), false);      // (what the watched one has on changes every tick)
    if (this.queue.length) this.flush(now, ents);
    if (this.again && now >= this.again) { this.again = 0; this.rush = Infinity; this.rushAt = now; }
    if (!this.humans) return;                       // (nobody to look at it)
    if (this.rush > n) this.rush = n;
    if (this.rush > 0) this.rush--; else if (now < this.at && this.at - now <= C.EVERY) return;
    this.at = now + C.EVERY / n;
    this.next = (this.next + 1) % n;
    if (ents[this.next]) this.cover(this.next, ents[this.next]);
  }
}
