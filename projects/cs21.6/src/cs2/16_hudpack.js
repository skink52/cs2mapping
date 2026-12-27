// hudpack.js: what a script sends to its custom_hud_layout, counted, so that no layout entity can grow past what CS2 can pack. Neutral cs_script code, joined into a map script before
// its HUD code (no import of its own). Master: create/hudpack.js; project copies are kept the same by create/libsync.py. Size test: create/test/hudsize.mjs. AI-generated (Claude) for skink52.
//
// CS2 packs a custom_hud_layout with everything it holds for every player into 98,304 bytes; past that the server crashes in PackEntity. Measured 27 Dec 2026 on a Windows server with a real client (Linux not
// measured): 94,000 letters or 23,200 (player, panel, class) entries hold, 96,000 or 24,000 do not. What fills it: every panel id and class name ever used (once each), every entry that was EVER set, about 4
// bytes each, also when it is off again, after ResetForPlayer or when the player has left, and every text with its letters (an emptied one costs next to nothing). ENTRY 5 and TEXT 6 are on the safe side.
// The limit is one entity's, but all of them go to somebody who joins at once: 480 KB together was fine, at 960 KB his HUD stayed empty, at 1,920 KB he was thrown out. Aim: under 60 KB an entity and
// 400 KB together after three hours with 64 players (create/test/hud64.mjs). The LIMITs in use (about 12 KB) are far under it: they also keep the network traffic of a join small.
//   - Send what is the same for everybody once with clsAll / textAll; a player's own value goes before it.
//   - Do not send "off" for a class he never had (cls() leaves it out), and empty the texts of what is not shown.
//   - level: how full the layout may be for this write, 1 = LIMIT. Pictures and descriptions get less, so they go first; MUST (2) goes on to HARD, LAST (3) 1,000 bytes further: only for what would
//     be a lie when it is missing (a player's role). A write that makes nothing bigger always goes.
//   - A default that everybody has must never look like a real value ("Karma 1000", INNOCENT): it is what a player reads when his own was refused. And it is never the aim that something is
//     refused: enough copies for 64 players (create/test/hud64.mjs), the limits are the net under it.
//   - Several copies of the layout (<name>, <name>2, <name>3 ...) share the players out. They must be in the map: Entities.Spawn refuses the class (its list of allowed classes, read from
//     server.dll 17 Dec 2026: cable_*, chicken, func_*, info_target*, info_teleport_destination, light_*, post_processing_volume, prop_*, snd_*, trigger_*, weapon_*).
//     create/hud_copies.py adds them; that needs an entities-only compile.
//
//   const pack = new HudPack({ LIMIT: 12000, HARD: 13000, COPIES: 16 }, 'my_hud', { find: (name) => Entities.FindByName(name)[0], fresh: () => forgetWhatWasSent(), log,
//     start: [['bar', 'red']] })      start: classes the layout file has on, so that "off" is sent for them
//   pack.ready(tickNo) once a tick before the first write: false = no layout. fresh() is called when a layout is a new entity: nothing that was sent is on it any more.

const HUDPACK_MUST = 2, HUDPACK_LAST = 3;
/** bytes of a text on the wire @param {string} s */
function hudBytes(s) {
  let n = 0;
  for (let i = 0; i < s.length; i++) { const c = s.charCodeAt(i); n += c < 0x80 ? 1 : c < 0x800 ? 2 : c >= 0xd800 && c < 0xe000 ? 2 : 3; }
  return n;
}

class HudPack {
  /** @param {any} cfg @param {string} name @param {any} io */
  constructor(cfg, name, io) {
    this.LIMIT = cfg.LIMIT || 12000; this.HARD = cfg.HARD || 13000; this.COPIES = cfg.COPIES || 1; this.ENTRY = cfg.ENTRY || 5; this.TEXT = cfg.TEXT || 6;
    this.name = name; this.io = io; this.tick = -1;
    /** @type {any[]} */ this.lays = [];           // { ent, ids, names, cls: Set of entries, txt: Map text entry -> letters, bytes, n: players on it, said }
    /** @type {Map<number, number>} */ this.on = new Map();       // slot -> copy
    /** @type {Map<number, number>} */ this.home = new Map();     // slot -> its copy, also when nobody is on it
    /** @type {Map<string, any[]>} */ this.all = new Map();       // what everybody has: key -> [panel, class or variable, value, is a text]
    this.start = new Set((io.start || []).map((x) => x[0] + '#' + x[1]));      // classes the layout file itself has on
    /** @type {Map<number, number>} */ this.booked = new Map();   // slot -> bytes somebody is about to send
    this.held = 0; this.refused = 0; this.calls = 0;           // held: writes left out; refused: book() said no
  }
  /** the layouts are there (looked at once a tick) @param {number} tick */
  ready(tick) {
    if (this.tick === tick && tick >= 0) return this.lays.length > 0;
    this.tick = tick;
    let ok = this.lays.length > 0;
    for (const L of this.lays) { try { if (!L.ent.IsValid()) ok = false; } catch (err) { ok = false; } }
    if (ok) return true;
    const old = this.lays; this.lays = [];
    for (let k = 0; k < this.COPIES; k++) {
      const ent = this.io.find(k ? this.name + (k + 1) : this.name);
      if (!ent || !ent.IsValid()) break;
      const was = old.find((L) => L.ent === ent);
      if (!was) { try { ent.Reset(); } catch (err) { /* ignore */ } }      // (a script reload: the entity still has what the old script sent)
      this.lays.push(was || { ent, ids: new Set(), names: new Set(), cls: new Set(), txt: new Map(), bytes: 0, n: 0, said: false });
    }
    for (const L of this.lays) L.n = 0;
    const slots = [...this.on.keys()]; this.on.clear();
    if (!this.lays.length) return false;
    for (const s of slots) { this.copyOf(s); try { this.entOf(s).ResetForPlayer(s); } catch (err) { /* ignore */ } }
    for (const [panel, key, value, txt] of this.all.values()) for (let k = 0; k < this.lays.length; k++) if (!old.includes(this.lays[k])) this.write(k, 'all', panel, key, value, txt, HUDPACK_MUST);
    this.io.fresh();
    return true;
  }
  /** the copy that serves this slot. A slot stays with its copy for the whole map, also for whoever comes after him: what a slot was sent is never freed, so on a new copy it would be paid for
   *  twice, and after an hour of coming and going every copy would hold every slot. So no copy ever holds more than slots / copies players, rounded up */
  copyOf(slot) {
    let k = this.on.get(slot);
    if (k === undefined) {
      if (!this.lays.length) return -1;
      k = this.home.get(slot);
      if (k === undefined || k >= this.lays.length) {
        const of = this.lays.map(() => 0); for (const x of this.home.values()) if (x < of.length) of[x]++;
        k = 0; for (let i = 1; i < of.length; i++) if (of[i] < of[k]) k = i;
        this.home.set(slot, k);
      }
      this.on.set(slot, k); this.lays[k].n++;
    }
    return k;
  }
  entOf(slot) { const k = this.copyOf(slot); return k < 0 ? undefined : this.lays[k].ent; }
  /** bytes this player's copy may still grow for a write of this level, without what others have booked there */
  room(slot, level) { const k = this.copyOf(slot); return k < 0 ? 0 : this.cap(level) - this.lays[k].bytes - this.bookedBy(k, slot); }
  bookedBy(k, not) { let n = 0; for (const [s, x] of this.booked) if (s !== not && this.on.get(s) === k) n += x; return n; }
  /** Things that belong together (a box and its text, all rows of a menu and the cursor) go out whole or not at all: book their bytes before the first of them, start nothing that takes the
   *  player's control or money when this says false, send them with MUST, and unbook() when the last one is out */
  book(slot, bytes, level) { if (this.room(slot, level) < bytes) { this.refused++; return false; } this.booked.set(slot, bytes); return true; }
  unbook(slot) { this.booked.delete(slot); }
  cap(level) { return level === undefined || level === 1 ? this.LIMIT : level > 2 ? this.HARD + 1000 : level > 1 ? this.HARD : this.LIMIT * level; }
  /** did he ever have this class (since the layout exists)? Only then "off" has to be sent */
  had(slot, panel, cls) { const k = this.copyOf(slot); return k >= 0 && this.lays[k].cls.has(slot + '|' + panel + '|' + cls); }
  cls(slot, panel, cls, on, level) {
    const k = this.copyOf(slot); if (k < 0) return false;
    if (!on && !this.lays[k].cls.has(slot + '|' + panel + '|' + cls) && !this.all.has(panel + '#' + cls) && !this.start.has(panel + '#' + cls)) return true;      // (nothing there to switch off)
    return this.write(k, slot, panel, cls, on, false, level);
  }
  /** his own value for a class away again: everybody's counts for him */
  unset(slot, panel, cls) { const k = this.copyOf(slot); return k < 0 || !this.lays[k].cls.has(slot + '|' + panel + '|' + cls) || this.write(k, slot, panel, cls, undefined, false, HUDPACK_MUST); }
  /** value undefined: his own text away again, everybody's counts for him */
  text(slot, panel, v, value, level) { const k = this.copyOf(slot); return k >= 0 && this.write(k, slot, panel, v, value, true, level); }
  /** the same for everybody, on every copy. on undefined: as the layout file has it */
  clsAll(panel, cls, on, level) { return this.every(panel + '#' + cls, panel, cls, on, false, level); }
  textAll(panel, v, value, level) { return this.every(panel + '$' + v, panel, v, value, true, level); }
  /** bytes the fullest copy grows by when everybody gets these [panel, class or variable, value, is a text] */
  growAll(list) {
    let most = 0;
    for (const L of this.lays) { let n = 0; const ids = new Set(), names = new Set();
      for (const [panel, what, value, txt] of list) { const key = 'all|' + panel + '|' + what; if (!L.ids.has(panel) && !ids.has(panel)) { ids.add(panel); n += panel.length + 2; }
        if (txt) { const had = L.txt.get(key), len = value ? hudBytes(value) : 0; n += had === undefined ? this.TEXT + len : len - had; } else { if (!L.names.has(what) && !names.has(what)) { names.add(what); n += what.length + 2; } if (!L.cls.has(key)) n += this.ENTRY; } }
      most = Math.max(most, n); }
    return most;
  }
  roomAll(level) { return this.lays.length ? this.cap(level) - this.fullest() : 0; }
  every(key, panel, what, value, txt, level) {
    const a = this.all.get(key); if (a && a[2] === value) return true;
    let ok = true; for (let k = 0; k < this.lays.length; k++) if (!this.write(k, 'all', panel, what, value, txt, level)) ok = false;
    if (ok) this.all.set(key, [panel, what, value, txt]);
    return ok;
  }
  write(k, who, panel, what, value, txt, level) {
    const L = this.lays[k], key = who + '|' + panel + '|' + what;
    let grow = L.ids.has(panel) ? 0 : panel.length + 2, len = 0;
    if (txt) { const had = L.txt.get(key); len = value ? hudBytes(value) : 0; grow += had === undefined ? this.TEXT + len : len - had; }
    else { if (!L.names.has(what)) grow += what.length + 2; if (!L.cls.has(key)) grow += this.ENTRY; }
    if (grow > 0 && L.bytes + grow + (level > 1 ? 0 : this.bookedBy(k, who === 'all' ? -1 : who)) > this.cap(level)) {
      this.held++;
      if (!L.said && (level === undefined || level >= 1)) { L.said = true; if (this.io.log) this.io.log('HUD: ' + L.bytes + ' of ' + this.LIMIT + ' bytes on ' + (k ? this.name + (k + 1) : this.name) + ' with ' + L.n + ' players; parts of the HUD wait'); }
      return false;
    }
    L.bytes += grow; L.ids.add(panel); this.calls++;
    if (txt) { L.txt.set(key, len); if (who === 'all') L.ent.SetDialogVariableString(panel, what, value); else if (value === undefined) L.ent.SetDialogVariableStringForPlayer(who, panel, what); else L.ent.SetDialogVariableStringForPlayer(who, panel, what, value); }
    else {
      L.names.add(what); L.cls.add(key);
      if (who === 'all') { if (value === undefined) L.ent.SetHasClass(panel, what); else L.ent.SetHasClass(panel, what, value); }
      else if (value === undefined) L.ent.SetHasClassForPlayer(who, panel, what); else L.ent.SetHasClassForPlayer(who, panel, what, value);
    }
    return true;
  }
  /** create/hudguard.js sends a class of one player (his own value: false, later undefined) through this: counted like the rest, left out when the layout is too full for it */
  guard(k, slot, panel, cls, value) { const L = this.lays[k]; return !!L && (value === false || L.cls.has(slot + '|' + panel + '|' + cls)) && this.write(k, slot, panel, cls, value, false, HUDPACK_MUST); }
  /** something else (create/hudguard.js) sent a class for everybody on this copy: count it */
  count(k, panel, cls) {
    const L = this.lays[k], key = 'all|' + panel + '|' + cls; if (!L) return;
    if (!L.ids.has(panel)) { L.ids.add(panel); L.bytes += panel.length + 2; } if (!L.names.has(cls)) { L.names.add(cls); L.bytes += cls.length + 2; } if (!L.cls.has(key)) { L.cls.add(key); L.bytes += this.ENTRY; }
  }
  /** his HUD back to the layout file and the values for everybody. The entries stay (they are never freed), their letters go */
  reset(slot) {
    const k = this.copyOf(slot); if (k < 0) return;
    const L = this.lays[k]; try { L.ent.ResetForPlayer(slot); } catch (err) { /* ignore */ }
    for (const [key, len] of L.txt) if (len && key.startsWith(slot + '|')) { L.bytes -= len; L.txt.set(key, 0); }
  }
  /** he has left: reset */
  free(slot) { const k = this.on.get(slot); if (k === undefined) return; this.unbook(slot); this.reset(slot); this.lays[k].n--; this.on.delete(slot); }
  fullest() { return this.lays.reduce((m, L) => Math.max(m, L.bytes), 0); }
}
