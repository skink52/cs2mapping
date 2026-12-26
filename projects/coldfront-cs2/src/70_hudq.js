// ------------------------------------------------------------------ 70_hudq: wanted and shown values per player, and a queue of at most 64 calls a tick (plan section 8)
// The only file that touches the layout entities. A second write before the flush replaces the first, so the queue is bounded by the ids.
/** @typedef {{ hp: any, id: string, k: number, a: string, want: any, sent: any, prio: number, at: number, q: boolean, n: number, used: any }} HRec */
const HQ_TEXT = 0, HQ_CLASS = 1, HQ_SWAP = 2;
/** @type {{ buf: any[], head: number }[]} */
const hqQ = [0, 1, 2, 3].map(() => ({ buf: [], head: 0 }));
/** @type {any} */
const hqStat = { calls: 0, tick: 0, max: 0, fails: 0, oldest: 0, dropped: 0, resets: 0, bytesMax: 0, entries: 0 };
const hqBytes = new Array(64).fill(0);           // bytes estimated per layout copy
const hqTab = Array.from({ length: 64 }, () => new Set());       // ids ("#x") and class names (".x") a copy has met: the engine never forgets them
const hqSeen = Array.from({ length: 64 }, () => new Set());      // the entries of a copy: "slot panel#class" and "slot text". It never forgets these either: off, a reset or another man on the slot only changes the value
/** @type {{ [panel: string]: (p: any) => boolean }} */
const HUD_RULES = {};                            // panel -> may it be on screen now? asked once a second (hqGuard)
/** @type {{ [panel: string]: string[] }} */
const HUD_TEXTS = {};                            // panel -> its texts, cleared while it is hidden and the copy is filling up
function hudRec() {
  return { slot: -1, bot: true, txt: new Map(), cls: new Map(), swp: new Map(), up: false, ready: false, seenAt: -1, backUntil: 0, backoff: 0, resetTick: 0, needReset: true, skip: false, rootAt: 0,
    txtB: 0, refused: false, toastUntil: 0, annUntil: 0, annRank: 0, annNext: null, hints: new Set(), objDue: false, objSeen: -1, objHere: "", objSec: -1, feedSeq: 0, vehAt: -99, gunAt: -99, sightAt: -99, sightOn: false, arcs: null };
}
// the copies the map really has: the men are spread over these, and the bytes are counted for these
let hqN = CONFIG.HUD.COPIES;
const hqNameOf = (k) => (k ? CONFIG.HUDENT + "_" + (k + 1) : CONFIG.HUDENT);
function hqCount() { let n = 0; while (n < CONFIG.HUD.COPIES && ent(hqNameOf(n))) n++; if (n < CONFIG.HUD.COPIES) logOnce("hudcopies", "HUD: " + n + " of " + CONFIG.HUD.COPIES + " layout copies on this map"); n = Math.max(1, n); if (n !== hqN) { for (const p of players.values()) { hqEmpty(p.hudp); hqAll(p.hudp, (r) => { r.used = null; }); } hqN = n; for (const p of players.values()) if (!p.bot) hqReset(p); } }
const hqCopy = (slot) => slot % hqN;
function hqEnt(slot) { return ent(hqNameOf(hqCopy(slot))); }
function hqPut(p, map, key, id, kind, a, want, prio) {
  const hp = p.hudp; let r = map.get(key);
  if (!r) { r = { hp, id, k: kind, a, want: undefined, sent: kind === HQ_CLASS ? false : "", prio: 2, at: 0, q: false, n: 0, used: null }; map.set(key, r); }
  if (r.want === want) return;
  r.want = want;
  if (hp.up && r.want !== r.sent) hqAdd(r, prio === undefined ? 2 : prio);
}
function hqAdd(r, prio) {
  if (r.q && r.prio <= prio) return;
  if (!r.q) r.at = TICK;
  r.q = true; r.prio = prio; r.n++; hqQ[prio].buf.push(r, r.n);
}
function hText(p, id, text, prio) { if (!p.hudp.bot) hqPut(p, p.hudp.txt, id, id, HQ_TEXT, "t", text === undefined || text === null ? "" : typeof text === "string" ? text : String(text), prio); }
function hClass(p, id, cls, on, prio) { if (!p.hudp.bot) hqPut(p, p.hudp.cls, id + "." + cls, id, HQ_CLASS, cls, !!on, prio); }
function hSwap(p, id, group, cls, prio) { if (!p.hudp.bot) hqPut(p, p.hudp.swp, id + "/" + group, id, HQ_SWAP, group, cls || "", prio); }
// is a panel wanted on his screen
function hqShown(p, id) { const r = p.hudp.cls.get(id + ".show"); return !!r && r.want === true; }
// true in this player's tick for a panel drawn at hz (a power of two up to 32)
function hqPhase(p, hz) { return (TICK + p.slot * 5) % Math.max(1, Math.round(64 / hz)) === 0; }
function hqReady(p) { return p.hudp.up; }
// everything on his screen is unknown or gone: start from the layout's own state, spread by slot over 16 ticks
function hqReset(p) {
  const hp = p.hudp; hp.slot = p.slot; hp.bot = p.bot; hp.skip = CONFIG.HUD.SKIP.includes(p.name);
  hp.up = false; hp.needReset = true; hp.resetTick = TICK + (p.slot & 15); hp.rootAt = 0; hp.objDue = true; hp.objSeen = -1; hp.objSec = -1;
  if (hp.seenAt < 0) hp.seenAt = TNOW;
}
// ------------------------------------------------------------------ how full is a layout copy? An estimate that is meant to be too high
function hqGrow(hp, n) { if (hp.slot < 0 || !n) return; const c = hqCopy(hp.slot); hqBytes[c] = (hqBytes[c] || 0) + n; if (hqBytes[c] > hqStat.bytesMax) hqStat.bytesMax = hqBytes[c]; }
function hqName(hp, key) { const t = hqTab[hqCopy(hp.slot)]; if (!t.has(key)) { t.add(key); hqGrow(hp, key.length - 1 + CONFIG.HUD.STR); } }
// has this slot had that class (or, without one, that text) before? r.used is the short way
function hqHad(r, cls) { return (!!r.used && r.used.has(cls)) || hqSeen[hqCopy(r.hp.slot)].has(cls ? r.hp.slot + " " + r.id + "#" + cls : r.hp.slot + " " + r.id); }
function hqUse(r, cls) {
  if (r.used && r.used.has(cls)) return; const had = hqHad(r, cls); if (!r.used) r.used = new Set(); r.used.add(cls); if (cls) hqName(r.hp, "." + cls); if (had) return;
  const S = hqSeen[hqCopy(r.hp.slot)]; S.add(cls ? r.hp.slot + " " + r.id + "#" + cls : r.hp.slot + " " + r.id); hqGrow(r.hp, cls ? CONFIG.HUD.CLASS : CONFIG.HUD.TEXT); if (S.size > hqStat.entries) hqStat.entries = S.size;
}
function hqEmpty(hp) { hqGrow(hp, -hp.txtB); hp.txtB = 0; hp.refused = false; }
// the copy is filling up: of the steps of a mark (names, from i outwards) the nearest one that costs nothing new
function hqStep(p, id, group, names, i) {
  const H = CONFIG.HUD; if ((hqBytes[hqCopy(p.slot)] || 0) < H.BYTES * H.SOFT) return i;
  const r = p.hudp.swp.get(id + "/" + group); if (!r) return i;
  for (let d = 0; d < names.length; d++) { if (i - d >= 0 && hqHad(r, names[i - d])) return i - d; if (i + d < names.length && hqHad(r, names[i + d])) return i + d; }
  return i;
}
// he left: his entries go, for the next man on that slot and for the room in the copy
// taken = somebody else has the slot by now: his own start wipes the screen, and a bot has none
function hqForget(p, taken) {
  const hp = p.hudp;
  if (hp.up && !taken) { hqStat.calls++; const e = /** @type {any} */ (hqEnt(p.slot)); try { if (e) e.ResetForPlayer(p.slot); } catch (err) {} }
  hqEmpty(hp); hp.txt.clear(); hp.cls.clear(); hp.swp.clear(); hp.up = false; hp.bot = true;
}
function hqAll(hp, fn) { for (const m of [hp.txt, hp.cls, hp.swp]) for (const r of m.values()) fn(r); }
function hqFail(hp) { const H = CONFIG.HUD; hp.backoff = Math.min(H.BACKOFF_MAX, hp.backoff ? hp.backoff * 2 : H.BACKOFF); hp.backUntil = TNOW + hp.backoff; hp.up = false; hp.needReset = true; hqStat.fails++; }
// is his screen up? Returns true when he may be drawn for. One ResetForPlayer when it comes up, then only what differs from the start state
function hqUp(p) {
  const hp = p.hudp; if (hp.bot || hp.skip) return false;
  if (hp.up) return true;
  if (TICK < hp.resetTick || TNOW < hp.backUntil || !(hp.ready || TNOW - hp.seenAt >= CONFIG.HUD.READY)) return false;
  const e = /** @type {any} */ (hqEnt(p.slot)); if (!e) return false;
  if (hqStat.tick >= CONFIG.HUD.BUDGET) return false;
  if (hp.needReset) {
    hqStat.tick++; hqStat.calls++; hqStat.resets++;
    try { e.ResetForPlayer(p.slot); } catch (err) { hqFail(hp); return false; }
    hp.needReset = false; hqEmpty(hp); hqAll(hp, (r) => { r.sent = r.k === HQ_CLASS ? false : ""; });
  }
  hp.up = true; hqAll(hp, (r) => { if (r.want !== undefined && r.want !== r.sent) hqAdd(r, 2); });
  return true;
}
function hqCost(r) { return r.want === r.sent || !r.hp.up ? 0 : r.k === HQ_SWAP ? (r.sent ? 1 : 0) + (r.want ? 1 : 0) : 1; }
// room in the copy? Warnings and everything that makes it smaller always go. A refusal is remembered and tried again by the guard
function hqRoom(r) {
  const H = CONFIG.HUD, full = hqBytes[hqCopy(r.hp.slot)] || 0, lim = H.BYTES * (r.prio === 3 ? H.SOFT : 1); if (full < lim - 64 || r.prio === 0) return true;
  const more = r.k === HQ_TEXT ? r.want.length - r.sent.length + (hqHad(r, "") ? 0 : H.TEXT) : r.want && !hqHad(r, r.k === HQ_CLASS ? r.a : r.want) ? H.CLASS : 0;
  if (more <= 0 || full + more < lim) return true;
  hqStat.dropped++; r.hp.refused = true; return false;
}
function hqSend(r) {
  const hp = r.hp, e = /** @type {any} */ (hqEnt(hp.slot)); if (!e) { hp.up = false; return; }
  try {
    if (r.k === HQ_TEXT) {
      e.SetDialogVariableStringForPlayer(hp.slot, r.id, r.a, r.want); hqName(hp, "#" + r.id);
      hqUse(r, ""); const d = r.want.length - r.sent.length; hp.txtB += d; hqGrow(hp, d);
    } else if (r.k === HQ_CLASS) { e.SetHasClassForPlayer(hp.slot, r.id, r.a, !!r.want); hqName(hp, "#" + r.id); hqUse(r, r.a); }
    else {
      hqName(hp, "#" + r.id);
      if (r.sent) { e.SetHasClassForPlayer(hp.slot, r.id, r.sent, false); }
      if (r.want) { e.SetHasClassForPlayer(hp.slot, r.id, r.want, true); hqUse(r, r.want); }
    }
    r.sent = r.want; hp.backoff = 0;
  } catch (err) { hqFail(hp); }
}
function hqDrain(prio, limit) {
  const Q = hqQ[prio], b = Q.buf;
  while (Q.head < b.length) {
    const r = b[Q.head], n = b[Q.head + 1];
    if (!r.q || r.n !== n) { Q.head += 2; continue; }      // sent already, or moved to another level
    const c = hqCost(r); if (hqStat.tick + c > limit) break;
    Q.head += 2; r.q = false; if (!c || !hqRoom(r)) continue;
    if (TICK - r.at > hqStat.oldest) hqStat.oldest = TICK - r.at;
    hqStat.tick += c; hqStat.calls += c; hqSend(r);
  }
  if (Q.head > 512 || Q.head >= b.length) { b.splice(0, Q.head); Q.head = 0; }
}
function hqFlush() {
  const H = CONFIG.HUD, used = hqStat.tick;
  for (let L = 2; L <= 3; L++) {                 // waited too long: one level up
    const Q = hqQ[L]; for (let i = Q.head; i < Q.buf.length; i += 2) { const r = Q.buf[i]; if (!r.q || r.n !== Q.buf[i + 1]) continue; if (TICK - r.at <= H.AGE) break; hqAdd(r, L - 1); }
  }
  hqDrain(0, Math.min(H.BUDGET, used + H.WARN_MAX));
  for (let L = 1; L < 4; L++) hqDrain(L, H.BUDGET);
  hqDrain(0, H.BUDGET);
  if (hqStat.tick > hqStat.max) hqStat.max = hqStat.tick;
}
// once a second per player: a panel shown against its rule (or missing) is put right and sent again; the copy is kept from filling up
function hqGuard(p) {
  const hp = p.hudp, H = CONFIG.HUD; if (!hp.up) return;
  if (TNOW - hp.rootAt >= H.ROOT) {              // a call the client lost: the root, and one more "off" for every panel that is off
    hp.rootAt = TNOW; const r = hp.cls.get("cf_root.on"); if (r) { r.sent = !r.want; hqAdd(r, 2); }
    for (const id in HUD_RULES) { const q = hp.cls.get(id + ".show"); if (q && q.want === false && q.used && !q.q) { q.sent = true; hqAdd(q, 3); } }
  }
  const full = hqBytes[hqCopy(p.slot)] || 0;
  for (const id in HUD_RULES) {
    const r = hp.cls.get(id + ".show"), want = !!HUD_RULES[id](p); if (!r && !want) continue;
    if (!r || r.want !== want) { bump("hudGuard"); hClass(p, id, "show", want, 2); }
    if (!want && full > H.BYTES * H.TRIM && HUD_TEXTS[id]) for (const t of HUD_TEXTS[id]) if (hp.txt.has(t)) hText(p, t, "", 3);
  }
  if (hp.refused && full < H.BYTES * H.SOFT) { hp.refused = false; hqAll(hp, (r) => { if (r.want !== undefined && r.want !== r.sent && !r.q) hqAdd(r, 2); }); }
}
