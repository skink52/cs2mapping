// ---------------------------------------------------------------- Doom status bar HUD
// The layout (panorama/layout/custom_game/freedm.xml) has fixed panels; the script swaps one
// CSS class per panel per player. Every change is cached so only real changes are sent.

let hudBudget = Infinity;      // reset every think; when it runs out, the rest of the HUD changes go out next tick
const hudCache = new Map();   // slot -> Map(panelId -> class)
const HUD_LINE_CHECK = false; // test only: still compare every skipped line panel by panel
let hudCheckMiss = 0;
let hudGen = 0;               // goes up whenever the HUD entities are found again (everything gets resent)

// ---- layout copies (30 Nov 2026). Each custom_hud_layout entity is packed into a buffer of its own (~16 KB), so the map carries
// several copies of the same layout (fdm_hud, fdm_hud2, fdm_hud3...) and the players are spread over them: one copy holds
// about 16 full HUDs, so at 64 players a single one left half of every HUD out. A player's slot decides his copy (slot % copies). A copy shows nothing to a player it does not serve (the root is
// hidden until it gets the class On or Lobby). A map with only fdm_hud works as before.
const hudCopies = [];         // see hudNewCopy
let hudCopiesValid = false;   // every copy has been found
const hudRecs = [];           // slot -> { copy, on (classes switched on), lines (line or number prefix -> what it shows in full), held }
function hudNewCopy(name) {
  // players: slots put on it; cached: those that have had something sent; on: classes switched on;
  // ids / names: the panel ids and class names used so far, bytes: their size
  return { name, ent: undefined, players: 0, cached: 0, on: 0, bytes: 0, ids: new Set(), names: new Set(), said: false };
}
function hudRec(slot) {
  let r = hudRecs[slot];
  if (!r) { r = { copy: null, on: 0, lines: new Map(), held: new Map() }; hudRecs[slot] = r; }
  if (!r.copy && hudCopies.length) {
    // his slot's copy, always the same: no copy ever serves more than its share of the 64 slots, however people come and go (27 Dec 2026; before that the first 13 were on the first copy ...)
    const n = hudCopies.length, at = slot % n, best = hudCopies[hudFlipped ? n - 1 - at : at];
    if (best && best.ent) { r.copy = best; best.players++; }
  }
  return r;
}
// in-game check that the copies past the first draw: everyone is put on the copies again, last copy first (again: back). Console:
// ent_fire fdm_script RunScriptInput hudflip
let hudFlipped = false;
function hudFlip() {
  hudFlipped = !hudFlipped;
  const slots = [];
  for (let slot = 0; slot < hudRecs.length; slot++) if (hudRecs[slot]) { slots.push(slot); hudReset(slot); hudRelease(slot); }
  log("HUD copies " + (hudFlipped ? "flipped" : "back in order") + ": " + slots.map((s) => s + " -> " + ((hudRec(s).copy || {}).name || "none")).join(", "));
}
// the player is gone: someone else can have the place
function hudRelease(slot) {
  const r = hudRecs[slot];
  if (r && r.copy) r.copy.players--;
  hudRecs[slot] = undefined;
}

// Packed-size budget (24 Nov 2026). The live JB box crashed three times when CS2's serializer ran out of room packing a map's
// custom_hud_layout entity ("CFlattenedSerializer::EncodeField overflowed CCSCustomHudLayout m_vecPanelIds[480/489]" /
// "m_vecClassNames[162/203]" / "[686/687]", then fatal PackEntity): the entity's whole packed size (Source's per-entity buffer is 16 KB),
// filled by every player's switched-on classes plus the layout's two string tables (every panel id and class name used this map,
// never removed). The script keeps its own estimate under CONFIG.HUD_PACK_BUDGET bytes per copy, each player getting an equal share
// of what the tables leave; a class past it waits. The screen state always goes out.
const HUD_ENTRY_BYTES = 4, HUD_STR_BYTES = 2;     // estimate per switched-on class / extra per string
let hudCapRefused = 0, hudRefusedAdd = Infinity;  // hudRefusedAdd: the least any class refused since it was last reset would have added
function hudPackBytes(k) { return k.bytes + k.on * HUD_ENTRY_BYTES; }
function hudShareBytes(k) { return ((CONFIG.HUD_PACK_BUDGET || 1e9) - k.bytes) / Math.max(1, k.cached); }
function hudNewTableBytes(k, panel, cls) { return (k.ids.has(panel) ? 0 : panel.length + HUD_STR_BYTES) + (cls && !k.names.has(cls) ? cls.length + HUD_STR_BYTES : 0); }
function hudNoteTables(k, panel, cls) {
  if (!k.ids.has(panel)) { k.ids.add(panel); k.bytes += panel.length + HUD_STR_BYTES; }
  if (cls && !k.names.has(cls)) { k.names.add(cls); k.bytes += cls.length + HUD_STR_BYTES; }
}
// would a class adding `add` bytes to what player r has on be refused right now? (the share counts only once the budget is 80 % used)
function hudOver(r, add, tbl) {
  const budget = CONFIG.HUD_PACK_BUDGET || 1e9, now = hudPackBytes(r.copy);
  return now + tbl + add > budget || (now > budget * 0.8 && r.on * HUD_ENTRY_BYTES + add > hudShareBytes(r.copy));
}

let hudValidThink = false;     // true once the copies have been checked during the current think (reset each think)
// true when the HUD entities are there
function hud() {
  if (hudValidThink && hudCopiesValid) return true;
  if (hudCopiesValid) {
    let ok = true;
    for (const c of hudCopies) if (c.ent && !live(c.ent)) { ok = false; break; }
    if (ok) { hudValidThink = inThink; return true; }
  }
  hudCopiesValid = false;
  if (!hudCopies.length) hudCopies.push(hudNewCopy(CONFIG.HUD));
  hudCopies[0].ent = live(Instance.FindEntityByName(CONFIG.HUD));
  if (!hudCopies[0].ent) { warnOnce("hud", "no custom_hud_layout named " + CONFIG.HUD + " - no game HUD"); return false; }
  for (let i = 1; i < CONFIG.HUD_COPIES; i++) {
    const name = CONFIG.HUD + (i + 1), ent = live(Instance.FindEntityByName(name));
    if (!hudCopies[i]) { if (!ent) break; hudCopies.push(hudNewCopy(name)); }
    hudCopies[i].ent = ent;
  }
  // (re)found HUD entities don't know what we sent before: clear them and resend everything
  for (const slot of hudCache.keys()) {
    const r = hudRecs[slot];
    if (r && r.copy && r.copy.ent) { try { r.copy.ent.ResetForPlayer(slot); } catch (err) { /* ignore */ } }
  }
  hudCache.clear();
  for (const c of hudCopies) { c.cached = 0; c.on = 0; c.bytes = 0; c.ids.clear(); c.names.clear(); }   // (new entities: their string tables start empty too)
  for (const r of hudRecs) if (r) {
    r.on = 0; r.lines.clear(); r.held.clear();
    if (r.copy && !r.copy.ent) { r.copy.players--; r.copy = null; }   // that copy is not there any more: another one takes the player
  }
  hudGen++;
  hudCopiesValid = true;
  return true;
}

// remember what a line/number shows, but only if every change for it went out (the per-tick budget can cut a line short, and HUD
// entities found again halfway through mean the start of the line was wiped).
// refused: hudCapRefused when the line started; a character held back by the byte budget means it is not all there. Then the
// line is remembered as held, with the least any of its missing characters needs: while there is no room for even that, trying
// again would only be refused again (64 players x 100 refused characters x 35 a second was most of the script's time)
function hudDrawn(slot, r, prefix, value, gen, refused) {
  const all = hudBudget > 0 && gen === hudGen && hudCache.has(slot);
  if (all && refused === hudCapRefused) {
    r.lines.set(prefix, value);
    if (r.held.size) r.held.delete(prefix);
    return;
  }
  r.lines.delete(prefix);
  if (all) r.held.set(prefix, { value, add: hudRefusedAdd });
  else r.held.delete(prefix);
}
function hudHeld(r, prefix, value) {
  const h = r.held.get(prefix);
  return !!h && h.value === value && hud() && r.held.get(prefix) === h && hudOver(r, h.add, 0);
}

function hudSwap(slot, panel, cls) {
  let c = hudCache.get(slot);
  if (!c) { c = new Map(); hudCache.set(slot, c); const k0 = hudRec(slot).copy; if (k0) k0.cached++; }
  const old = c.get(panel);
  if (old === cls || (!old && !cls)) return;   // (nothing on and nothing to switch on: no call, so it takes no budget and no place in the tables)
  if (hudBudget <= 0) return;
  if (!hud()) return;
  if (hudCache.get(slot) !== c) { hudSwap(slot, panel, cls); return; }   // the entities were just found again: start over with a clean slate
  const r = hudRec(slot), k = r.copy;
  if (!k) return;
  if (cls && panel !== "fdm_root") {   // (the screen state always goes out)
    const add = old ? 0 : HUD_ENTRY_BYTES;
    if (hudOver(r, add, hudNewTableBytes(k, panel, cls))) {
      hudCapRefused++;
      if (add < hudRefusedAdd) hudRefusedAdd = add;
      if (!k.said) { k.said = true; log("HUD byte budget reached: " + k.cached + " players on " + k.name + ", ~" + Math.round(hudPackBytes(k)) + " of " + CONFIG.HUD_PACK_BUDGET + " bytes; parts of the HUD wait"); }
      return;
    }
  }
  hudNoteTables(k, panel, old); hudNoteTables(k, panel, cls);
  const d = (cls ? 1 : 0) - (old ? 1 : 0);
  r.on += d; k.on += d;
  hudBudget -= old && cls ? 2 : 1;
  if (old) k.ent.SetHasClassForPlayer(slot, panel, old, false);
  if (cls) k.ent.SetHasClassForPlayer(slot, panel, cls, true);
  c.set(panel, cls);
}

function hudReset(slot) {
  const r = hudRecs[slot];
  const had = hudCache.delete(slot);
  if (r) {
    if (r.copy) { if (had) r.copy.cached--; r.copy.on -= r.on; }
    r.on = 0; r.lines.clear(); r.held.clear();
  }
  if (!hud()) return;
  const k = hudRec(slot).copy;
  if (k) { try { k.ent.ResetForPlayer(slot); } catch (err) { /* ignore */ } }
}

// script reload: the script has forgotten who was on which copy, the entities have not
function hudWipe() {
  if (!hud()) return;
  for (const c of hudCopies) for (let slot = 0; slot < 64; slot++) { try { if (c.ent) c.ent.ResetForPlayer(slot); } catch (err) { /* ignore */ } }
}

// an arena result as the HUD shows it (short player name)
function hudResult(r) {
  if (r.coop) return r.won ? "VICTORY" : r.timeout ? "TIME UP" : "OVERRUN";
  return r.player && r.team === undefined ? hudName(r.player.name) + " WINS" : r.text;
}

// width of a text in the HUD font, in screen pixels of the 320-wide Doom screen
function hudWidth(text) {
  let w = 0;
  for (let i = 0; i < text.length; i++) { const c = text.charCodeAt(i); w += c === 32 ? 4 : (HUD_GLYPH_W[c] || 4); }
  return w;
}

// split a message into two lines at a space so each fits the screen width and the line's character slots
// (the same few messages are wrapped for everyone every tic: remembered)
const hudWrapMemo = new Map();
function hudWrap(text, maxPx, maxChars) {
  const k = maxPx + "|" + maxChars + "|" + text;
  let r = hudWrapMemo.get(k);
  if (!r) {
    if (hudWrapMemo.size > 256) hudWrapMemo.clear();
    r = hudWrapRaw(text, maxPx, maxChars);
    hudWrapMemo.set(k, r);
  }
  return r;
}
function hudWrapRaw(text, maxPx, maxChars) {
  text = String(text || "").toUpperCase();
  const fits = (s) => s.length <= maxChars && hudWidth(s) <= maxPx;
  if (fits(text)) return [text, ""];
  const words = text.split(" ");
  let a = "";
  while (words.length && fits(a ? a + " " + words[0] : words[0])) a = a ? a + " " + words.shift() : words.shift();
  let b = words.join(" ");
  while (b && !fits(b)) b = b.slice(0, -1);
  return [a, b];
}

// the panel ids of a line or number, built once per prefix
const hudIdMemo = new Map();
function hudIds(prefix, n) {
  let a = hudIdMemo.get(prefix);
  if (!a) { a = []; hudIdMemo.set(prefix, a); }
  while (a.length < n) a.push(prefix + a.length);
  return a;
}
const HUD_CH = Array.from({ length: 96 }, (_, i) => "c" + i);
// test only (HUD_LINE_CHECK): a skipped line must already show what it would have been set to
function hudCheckPanel(slot, panel, cls) {
  const c = hudCache.get(slot);
  if (((c && c.get(panel)) || null) !== cls) hudCheckMiss++;
}

// Doom font text: one panel per character, classes c<ascii code>
function hudText(slot, prefix, len, text) {
  // already showing exactly this (what is remembered is upper case, so an equal string needs no conversion)
  const r = hudRec(slot), shown = r.lines.get(prefix);
  if (typeof text === "string" && shown === text && !HUD_LINE_CHECK) return;
  text = String(text || "").toUpperCase();
  const same = shown === text;
  if (same && !HUD_LINE_CHECK) return;
  if (!same && r.held.size && hudHeld(r, prefix, text)) return;
  const full = text, gen = hudGen, refused = hudCapRefused;
  hudRefusedAdd = Infinity;
  const pre = HUD_STRING_INDEX.get(text);
  const set = same ? hudCheckPanel : hudSwap;
  set(slot, prefix + "img", pre === undefined ? null : "t" + pre);
  if (pre !== undefined) text = "";
  const ids = hudIds(prefix, len);
  for (let i = 0; i < len; i++) {
    const ch = i < text.length ? text.charCodeAt(i) : 0;
    let cls = null;
    if (ch === 32) cls = "csp";
    else if (ch >= 33 && ch <= 95) cls = HUD_CH[ch];
    else if (ch) cls = "csp";
    set(slot, ids[i], cls);
  }
  if (!same) hudDrawn(slot, r, prefix, full, gen, refused);
}

function hudNumber(slot, prefix, digits, value, kind, showZero) {
  // right-aligned digits; kind: "b" big red, "y" small yellow, "g" small grey. The remembered key is the number
  // itself (each number panel always has the same kind), so nothing is built for a number that hasn't changed
  let key;
  if (value === null) key = "-";
  else { key = Math.floor(value); if (key !== key) key = "NaN"; }
  const r = hudRec(slot);
  const same = r.lines.get(prefix) === key;
  if (same && !HUD_LINE_CHECK) return;
  if (!same && r.held.size && hudHeld(r, prefix, key)) return;
  const gen = hudGen, refused = hudCapRefused;
  hudRefusedAdd = Infinity;
  const set = same ? hudCheckPanel : hudSwap;
  let v = Math.max(-99, Math.min(Math.pow(10, digits) - 1, Math.floor(value)));
  const neg = v < 0; if (neg) v = -v;
  const s = String(v), ids = hudIds(prefix, digits);
  for (let i = 0; i < digits; i++) {
    const di = s.length - digits + i;
    let cls = null;
    if (di >= 0) cls = kind + "n" + s[di];
    else if (neg && di === -1) cls = kind + "nm";
    if (value === null) cls = null;
    set(slot, ids[i], cls);
  }
  if (!same) hudDrawn(slot, r, prefix, key, gen, refused);
}

// ---------------------------------------------------------------- face (ST_updateFaceWidget)
const ST_FACESTRIDE = 8, ST_NUMPAINFACES = 5, ST_TURNOFFSET = 3, ST_OUCHOFFSET = 5, ST_EVILGRINOFFSET = 6, ST_RAMPAGEOFFSET = 7;
const ST_GODFACE = ST_NUMPAINFACES * ST_FACESTRIDE, ST_DEADFACE = ST_GODFACE + 1;

function faceState(p) {
  if (!p.face) p.face = { priority: 0, count: 0, index: 0, lastattackdown: -1, oldhealth: -1, oldweapons: p.weaponowned.slice(), rnd: 0 };
  return p.face;
}

function calcPainOffset(p) {
  const health = Math.min(100, p.health);
  return ST_FACESTRIDE * Math.floor(((100 - health) * ST_NUMPAINFACES) / 101);
}

function updateFace(p) {
  const f = faceState(p);
  if (f.oldhealth < 0) f.oldhealth = p.health;
  if (f.priority < 10 && !p.health) { f.priority = 9; f.index = ST_DEADFACE; f.count = 1; }
  if (f.priority < 9 && p.bonuscount) {
    let doevil = false;
    for (let i = 0; i < NUMWEAPONS; i++) if (f.oldweapons[i] !== p.weaponowned[i]) { doevil = true; f.oldweapons[i] = p.weaponowned[i]; }
    if (doevil) { f.priority = 8; f.count = 2 * TICRATE; f.index = calcPainOffset(p) + ST_EVILGRINOFFSET; }
  }
  if (f.priority < 8 && p.damagecount && p.attacker && p.attacker !== p.mo && !p.attacker.removed && p.mo) {
    f.priority = 7;
    if (p.health - f.oldhealth > 20 || f.oldhealth - p.health > 20) { f.count = TICRATE; f.index = calcPainOffset(p) + ST_OUCHOFFSET; }
    else {
      const bad = pointToAngle(p.mo.x, p.mo.y, p.attacker.x, p.attacker.y);
      const d = angleDiff(p.mo.angle, bad);
      f.count = TICRATE; f.index = calcPainOffset(p);
      if (Math.abs(d) < 45) f.index += ST_RAMPAGEOFFSET;
      else if (d > 0) f.index += ST_TURNOFFSET + 1;     // attacker on the left
      else f.index += ST_TURNOFFSET;
    }
  }
  if (f.priority < 7 && p.damagecount) {
    if (f.oldhealth - p.health > 20) { f.priority = 7; f.count = TICRATE; f.index = calcPainOffset(p) + ST_OUCHOFFSET; }
    else { f.priority = 6; f.count = TICRATE; f.index = calcPainOffset(p) + ST_RAMPAGEOFFSET; }
  }
  if (f.priority < 6) {
    if (p.attackdown) {
      if (f.lastattackdown === -1) f.lastattackdown = 2 * TICRATE;
      else if (!--f.lastattackdown) { f.priority = 5; f.index = calcPainOffset(p) + ST_RAMPAGEOFFSET; f.count = 1; f.lastattackdown = 1; }
    } else f.lastattackdown = -1;
  }
  if (f.priority < 5 && p.powers[PW_INVULN]) { f.priority = 4; f.index = ST_GODFACE; f.count = 1; }
  if (!f.count) { f.index = calcPainOffset(p) + (P_Random() % 3); f.count = TICRATE / 2; f.priority = 0; }
  f.count--;
  f.oldhealth = p.health;
  return f.index;
}

// !text sizes (tools/hud.py TEXT_SIZES; "normal" has no class)
const TEXT_SCALE = { tiny: 0.6, small: 0.8, normal: 1, large: 1.25, huge: 1.5 };

// ---------------------------------------------------------------- per player HUD refresh
const weaponClassMemo = [];
function weaponClass(psp) {
  if (!psp || psp.state === S_NULL) return null;
  let c = weaponClassMemo[psp.state];
  if (c === undefined) {
    const st = STATES[psp.state];
    c = weaponClassMemo[psp.state] = "w_" + st.sprite.toLowerCase() + "_" + String.fromCharCode(97 + st.frame);
  }
  return c;
}
// class names built once
const HUD_SY = Array.from({ length: 25 }, (_, i) => "sy" + i);
const HUD_FB = Array.from({ length: 16 }, (_, i) => "fb" + i);
const HUD_RED = Array.from({ length: 9 }, (_, i) => "red" + i);
const HUD_GOLD = Array.from({ length: 5 }, (_, i) => "gold" + i);
const HUD_FACE = [];
const HUD_AMC = ["fdm_am0c", "fdm_am1c", "fdm_am2c", "fdm_am3c"], HUD_AMM = ["fdm_am0m", "fdm_am1m", "fdm_am2m", "fdm_am3m"];

function hudOptions(slot) {
  const pe = rm && rm.person(slot);
  const hide = pe && pe.hideOnScores !== undefined ? pe.hideOnScores : CONFIG.HIDE_HUD_ON_SCOREBOARD;
  hudSwap(slot, "fdm_opts", hide ? "hidescores" : null);
}

function hudPlayer(slot, p, arena, info) {
  hudStatusOn.add(slot);
  hudSwap(slot, "fdm_root", "On");
  hudOptions(slot);
  hudSwap(slot, "fdm_sbarbox", info && info.sbar && info.sbar !== "small" ? info.sbar : null);
  hudSwap(slot, "fdm_screen", info && info.text && info.text !== "normal" ? info.text : null);
  // weapon sprite + flash
  const wp = p.psprites[0], fp = p.psprites[1];
  const alive = p.playerstate === "live";
  hudSwap(slot, "fdm_wspr", alive || wp.state !== S_NULL ? weaponClass(wp) : null);
  hudSwap(slot, "fdm_wflash", weaponClass(fp));
  // raising/lowering moves the gun in steps; the walking bob is a CSS animation on the client
  const ready = wp.state !== S_NULL && STATES[wp.state].action === "A_WeaponReady";
  const sy = ready ? 0 : Math.max(0, Math.min(24, Math.round((wp.sy - WEAPONTOP) / 4)));
  hudSwap(slot, "fdm_wpn", HUD_SY[sy]);
  const moving = p.mo && p.bob > 4 && p.mo.z <= p.mo.floorz;
  hudSwap(slot, "fdm_wbob", ready && moving ? (p.bob > 10 ? "bob2" : "bob1") : null);
  // numbers
  const ammoType = WEAPONINFO[p.readyweapon].ammo;
  hudNumber(slot, "fdm_ammo", 3, ammoType === AM_NOAMMO ? null : p.ammo[ammoType], "b");
  hudNumber(slot, "fdm_hp", 3, p.health, "b");
  hudNumber(slot, "fdm_ar", 3, p.armorpoints, "b");
  const fragVal = arena && arena.teamsActive && p.team >= 0 ? arena.teamScore[p.team] : p.frags;
  hudNumber(slot, "fdm_frag", 3, fragVal, "b");
  for (let i = 0; i < 4; i++) {
    hudNumber(slot, HUD_AMC[i], 3, p.ammo[i], "y");
    hudNumber(slot, HUD_AMM[i], 3, p.maxammo[i], "y");
  }
  if (p.faceTic !== (arena ? arena.leveltime : 0)) { p.faceIdx = updateFace(p); p.faceTic = arena ? arena.leveltime : 0; }
  hudSwap(slot, "fdm_face", HUD_FACE[p.faceIdx] || (HUD_FACE[p.faceIdx] = "f" + p.faceIdx));
  hudSwap(slot, "fdm_faceb", HUD_FB[p.color & 15]);
  // screen tint (Doom's palette shifts)
  let tint = null;
  // the red damage flash lasts half as long as Doom's (15 Dec 2026): it fades 2 steps per tic from each new hit
  const lt = arena ? arena.leveltime : 0;
  if (p.damagecount > (p.flashLast || 0)) { p.flashFrom = p.damagecount; p.flashTic = lt; }
  p.flashLast = p.damagecount;
  let cnt = p.damagecount ? Math.max(0, (p.flashFrom || 0) - 2 * (lt - (p.flashTic || 0))) : 0;
  if (p.powers[PW_STRENGTH]) { const bzc = 12 - (p.powers[PW_STRENGTH] >> 6); if (bzc > cnt) cnt = bzc; }
  if (cnt) tint = HUD_RED[Math.min(8, (cnt + 7) >> 3)];
  else if (p.bonuscount) tint = HUD_GOLD[Math.min(4, (p.bonuscount + 7) >> 3)];
  else if (p.powers[PW_INVULN] > 4 * 32 || (p.powers[PW_INVULN] & 8)) tint = "invul";
  hudSwap(slot, "fdm_flash", tint);
  hudSwap(slot, "fdm_team", arena && arena.teamsActive && p.team >= 0 ? (p.team === 0 ? "teamred" : "teamblue") : null);
  // message line (4 seconds, like Doom); !help puts the controls there instead
  const msg = info && info.msg ? info.msg : p.message && arena && arena.leveltime - p.messageTime < 4 * TICRATE ? p.message : "";
  const [m1, m2] = hudWrap(msg, Math.floor(316 / TEXT_SCALE[(info && info.text) || "normal"]), 56);
  hudText(slot, "fdm_msg", 56, m1);
  hudText(slot, "fdm_msgb", 56, m2);
  if (info) {
    hudText(slot, "fdm_inf1_", 32, info.line1 || "");
    hudText(slot, "fdm_inf2_", 32, info.line2 || "");
    hudText(slot, "fdm_ctr", 24, info.center || "");
    hudText(slot, "fdm_spec", 32, info.spec || "");
    hudText(slot, "fdm_spec2_", 40, info.spec2 || "");
  }
}

function hudOff(slot) {
  hudSwap(slot, "fdm_root", null);
  hudStatusClear(slot);
}

// the status bar's classes switched off when it is hidden (lobby, HUD off): classes on hidden panels are still networked, and the
// layout's class state overflowed on the live server (other maps, 24 Nov 2026)
const hudStatusOn = new Set();   // slots whose status bar has (or may have) something on it
const HUD_STATUS_PANELS = ["fdm_sbarbox", "fdm_wspr", "fdm_wflash", "fdm_wpn", "fdm_wbob", "fdm_face", "fdm_faceb", "fdm_flash", "fdm_team"];
const HUD_STATUS_NUMBERS = [["fdm_ammo", "b"], ["fdm_hp", "b"], ["fdm_ar", "b"], ["fdm_frag", "b"]].concat(HUD_AMC.map((p) => [p, "y"]), HUD_AMM.map((p) => [p, "y"]));
function hudStatusClear(slot) {
  if (!hudStatusOn.has(slot)) return;
  const c = hudCache.get(slot);
  for (const panel of HUD_STATUS_PANELS) hudSwap(slot, panel, null);
  for (const [prefix, kind] of HUD_STATUS_NUMBERS) hudNumber(slot, prefix, 3, null, kind);
  hudText(slot, "fdm_msg", 56, ""); hudText(slot, "fdm_msgb", 56, "");
  // done when nothing of it is left on (the per-tick budget can cut it short: then again next time)
  if (!c || (HUD_STATUS_PANELS.every((p) => !c.get(p)) && hudBudget > 0)) hudStatusOn.delete(slot);
}

// lobby: only the text lines (top right, centre, bottom)
function hudLobby(slot, info) {
  hudSwap(slot, "fdm_root", "Lobby");
  hudStatusClear(slot);
  hudSwap(slot, "fdm_screen", info.text && info.text !== "normal" ? info.text : null);
  hudOptions(slot);
  hudText(slot, "fdm_inf1_", 32, info.line1 || "");
  hudText(slot, "fdm_inf2_", 32, info.line2 || "");
  hudText(slot, "fdm_ctr", 24, info.center || "");
  hudText(slot, "fdm_spec", 32, info.spec || "");
  hudText(slot, "fdm_spec2_", 40, info.spec2 || "");
}

// ---------------------------------------------------------------- nothing of a watched player's HUD stays on a screen (25_hudguard.js)
// the classes that show a screen (or tint all of it); the letters, digits and sprites a watched player had on follow when somebody stops watching him
const hudGuard = new HudGuard(CONFIG.HUD_GUARD, [["fdm_root", "On"], ["fdm_root", "Lobby"], ...HUD_RED.concat(HUD_GOLD, "invul").map((c) => ["fdm_flash", c])], {
  copies: () => (hud() ? hudCopies.map((c) => (c.ids.size ? c.ent : undefined)) : []),      // (a copy nobody was ever put on has nothing to clear)
  copyOf: (slot) => { const r = hudRecs[slot]; return r && r.copy ? hudCopies.indexOf(r.copy) : -1; },
  shown: (slot) => { const c = hudCache.get(slot), o = []; if (c) for (const [panel, cls] of c) if (cls) o.push([panel, cls]); return o; },
  note: (i, panel, cls) => { const k = hudCopies[i]; hudNoteTables(k, panel, cls); k.bytes += HUD_ENTRY_BYTES; },
});
// a map made for 64 players: many copies, all with observable 0 (create/hud_copies.py --observable 0): nobody is shown another player's panels, so there is nothing to guard
function hudWide() { return hudCopies.length >= 8 && !!hudCopies[7].ent; }
function hudGuardTick(now) { if (hud() && !hudWide()) hudGuard.tick(now, Instance.GetAllPlayerControllers()); }
