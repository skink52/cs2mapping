// ---------------------------------------------------------------- the HUD (custom_hud_layout)
// panorama/layout/custom_game/space_racer.xml has fixed panels; the script swaps CSS classes (pixel-font glyphs,
// colours, bar widths) and sets dialog variables (standings names) per player. Every change is cached so only real
// changes are sent, and a per-tick budget spreads big updates over a few ticks.
// Speed: each player has one HudSlot holding the class cache plus "memos" of what each part of the HUD was last
// drawn from (the text of a row, the standings list, a dot's cell...). A part whose inputs haven't changed is skipped
// without looking at its panels. A memo is only kept when every change of that part went out (HUD budget), and the
// whole HudSlot is thrown away whenever the HUD is reset, so a memo can never hide a missing change.

// Layout copies (27 Dec 2026): the map carries the layout several times (spr_hud, spr_hud2 ...) and every slot has its copy for good (slot % copies), so 64 players fit and no copy ever holds more than
// its share of them. A copy shows nothing to a player it does not serve (the root's state classes are his own). A map with only spr_hud works as before.
const hudLays = [];            // { ent, ids, names, tables, on, vb, n }: what each copy holds
let hudBudget = Infinity;
// Packed-size budget (24 Nov 2026). The live JB box crashed three times when CS2's serializer ran out of room packing this layout
// entity ("CFlattenedSerializer::EncodeField overflowed CCSCustomHudLayout m_vecPanelIds[480/489]", "... m_vecClassNames[162/203]"
// and "[686/687]" on IRONFRAME, then fatal PackEntity): the overflow lands at a different element each time, so it is the entity's
// whole packed size (98,304 bytes, measured 27 Dec 2026), filled by every player's switched-on classes and dialog texts plus the
// layout's two string tables (every panel id and class name used this map, never removed) and every class that was ever on. The script keeps its own estimate of what is on and
// stays under CONFIG.HUD_PACK_BUDGET bytes: each player with a HUD gets an equal share of what the tables leave; near it the other
// cars' minimap dots go first; a class or text that would pass it waits (like the per-tick budget). Screen states always go out.
const HUD_ENTRY_BYTES = 4, HUD_STR_BYTES = 2;     // estimate per switched-on class / extra per string
let hudCapSaid = false, hudCapRefused = 0;   // (said once a map); refused: what had no room
function hudLay(slot) { return hudLays[slot % hudLays.length]; }
function hudPackBytes(L) { return L.tables + L.on * HUD_ENTRY_BYTES + L.vb; }
function hudShareBytes(L) { return ((CONFIG.HUD_PACK_BUDGET || 1e9) - L.tables) / Math.max(1, L.n); }
function hudSlotBytes(hs) { return hs.on * HUD_ENTRY_BYTES + hs.vb; }
function hudNewTableBytes(L, panel, cls) { return (L.ids.has(panel) ? 0 : panel.length + HUD_STR_BYTES) + (cls && !L.names.has(cls) ? cls.length + HUD_STR_BYTES : 0); }
function hudNoteTables(L, panel, cls) {
  if (!L.ids.has(panel)) { L.ids.add(panel); L.tables += panel.length + HUD_STR_BYTES; }
  if (cls && !L.names.has(cls)) { L.names.add(cls); L.tables += cls.length + HUD_STR_BYTES; }
}
function hudOverBudget(hs, add, newTables) {
  const budget = CONFIG.HUD_PACK_BUDGET || 1e9, now = hudPackBytes(hs.L);   // (the share counts only once the budget is 80 % used: small games keep the whole HUD)
  return now + newTables + add > budget || (now > budget * 0.8 && hudSlotBytes(hs) + add > hudShareBytes(hs.L));
}
function hudCapNote(L) { hudCapRefused++; if (!hudCapSaid) { hudCapSaid = true; log(`HUD byte budget reached: ${L.n} players on one of ${hudLays.length} layouts, ~${Math.round(hudPackBytes(L))} of ${CONFIG.HUD_PACK_BUDGET} bytes; parts of the HUD wait`); } }
function hudBudgetStats() { let L = hudLays[0]; if (!L) return { bytes: 0, tables: 0, ids: 0, names: 0, classes: 0, vars: 0, refused: hudCapRefused }; for (const x of hudLays) if (hudPackBytes(x) > hudPackBytes(L)) L = x; return { bytes: Math.round(hudPackBytes(L)), tables: L.tables, ids: L.ids.size, names: L.names.size, classes: L.on, vars: L.vb, refused: hudCapRefused }; }      // (the fullest copy)
let hudCheckedTick = -1;
const hudSlots = new Map();    // slot -> HudSlot

class HudSlot {
  constructor(L) {
    this.L = L;                // his copy of the layout
    this.c = new Map();        // class slot key -> class (or dialog variable key -> text)
    this.on = 0;               // classes switched on for this player now (the byte budget)
    this.vb = 0;               // bytes of this player's dialog texts now
    this.rows = new Map();     // text row id -> { t, c, f } last drawn
    this.stand = null; this.standMe = -2;          // standings list object + the watched slot
    this.resMe = null; this.resRank = null; this.resKey = '';   // results board ('' = empty on screen)
    this.lobbyOn = false; this.raceOn = false;      // lobby / race rows have something on them (cleared when the other screen shows)
    this.posKey = NaN; this.posOf = NaN; this.tallyT = NaN; this.tallyCT = NaN; this.lapKey = NaN; this.best = NaN;
    this.dotCar = new Array(MAX_DOTS).fill(null);         // whose dot each one is
    this.dots = new Int32Array(MAX_DOTS + 2).fill(-1);   // per dot: packed x / y / colour / shown (-1 = unknown)
    this.optCrt = null; this.optHelp = null;
    this.picker = null;
    this.vote = null; this.voteVer = -1; this.voteKey = '';   // the ballot on screen, its version, the voter's pick
  }
}

// once per server tick (and when they are found again): are the custom_hud_layout entities there?
function hud() {
  if (hudLays.length && hudCheckedTick === tickNo) return true;
  if (hudLays.length && hudLays.every((L) => live(L.ent))) { hudCheckedTick = tickNo; return true; }
  const slots = [...hudSlots.keys()];
  hudLays.length = 0; hudSlots.clear();                // (new layout entities: their string tables start empty too)
  for (let k = 0; k < (CONFIG.HUD_COPIES || 1); k++) {
    const ent = live(Instance.FindEntityByName(CONFIG.HUD + (k ? k + 1 : '')));
    if (!ent) break;
    hudLays.push({ ent, ids: new Set(), names: new Set(), tables: 0, on: 0, vb: 0, n: 0 });
  }
  if (!hudLays.length) { warnOnce('hud', 'no custom_hud_layout named ' + CONFIG.HUD + ' - no HUD'); return false; }
  hudCheckedTick = tickNo;
  for (const slot of slots) { try { hudLay(slot).ent.ResetForPlayer(slot); } catch (err) { /* ignore */ } }
  return true;
}
// script reload: the script has forgotten what it sent to whom, the entities have not
function hudWipe() { if (hud()) for (const L of hudLays) { try { L.ent.Reset(); } catch (err) { /* ignore */ } } }
function hudForget() { hudLays.length = 0; }      // a round restart may have made the entities anew: look them up again (hud() then resets everybody in hudSlots, in case they are the old ones)
// a map made for 64 players: many copies, all with observable 0 (create/hud_copies.py --observable 0): nobody is shown another player's panels, so there is nothing to guard
function hudWide() { return hudLays.length >= 8; }

function hslot(slot) {
  let s = hudSlots.get(slot);
  if (!s) { const L = hud() ? hudLay(slot) : { ent: undefined, ids: new Set(), names: new Set(), tables: 0, on: 0, vb: 0, n: 0 }; L.n++; s = new HudSlot(L); hudSlots.set(slot, s); }
  return s;
}
// animation flips and the minimap's quarter turn: kept per slot for as long as the map runs (not reset with the HUD)
const popKeep = new Map();
function pkeep(slot) {
  let k = popKeep.get(slot);
  if (!k) { k = { pop: new Map(), posCar: -1, pos: 99, posFlip: false, dotTurn: 0 }; popKeep.set(slot, k); }
  return k;
}

// class slot keys for (panel, group), made once per pair so the hot path never builds strings
const GKEYS = new Map();
function gkey(panel, group) {
  let m = GKEYS.get(group);
  if (!m) { m = new Map(); GKEYS.set(group, m); }
  let k = m.get(panel);
  if (k === undefined) { k = panel + '#' + group; m.set(panel, k); }
  return k;
}

// one class "slot" per panel: swapping replaces the previous class in that slot
function hudSwapK(hs, slot, panel, key, cls) {
  const c = hs.c;
  const old = c.get(key);
  if (old === cls) return true;
  if (old === undefined && cls === null) { c.set(key, null); return true; }    // nothing there yet: nothing to send
  if (hudBudget <= 0) return false;
  if (!hud()) return false;
  if (hudSlots.get(slot) !== hs) return false;    // the HUD was reset while drawing: the next update starts clean
  const L = hs.L, h = L.ent;
  if (cls && panel !== 'spr_root' && hudOverBudget(hs, old ? 0 : HUD_ENTRY_BYTES, hudNewTableBytes(L, panel, cls))) { hudCapNote(L); return false; }   // (screen states always go out)
  hudNoteTables(L, panel, old); hudNoteTables(L, panel, cls);
  const d = (cls ? 1 : 0) - (old ? 1 : 0); hs.on += d; L.on += d;
  hudBudget -= old && cls ? 2 : 1;
  if (old) h.SetHasClassForPlayer(slot, panel, old, false);
  if (cls) h.SetHasClassForPlayer(slot, panel, cls, true);
  c.set(key, cls);
  return true;
}
function hudSwap(slot, panel, cls, group) {
  return hudSwapK(hslot(slot), slot, panel, group ? gkey(panel, group) : panel, cls);
}

const VAR_KEYS = new Map();
function textBytes(t) { let n = t.length; for (let i = 0; i < t.length; i++) { const c = t.charCodeAt(i); if (c > 0x7f) n += c > 0x7ff && (c < 0xd800 || c > 0xdfff) ? 2 : 1; } return n; }      // as it is packed (UTF-8: a Chinese letter takes 3)
function hudVar(slot, panel, text) {
  const hs = hslot(slot), c = hs.c;
  let key = VAR_KEYS.get(panel);
  if (key === undefined) { key = panel + '$'; VAR_KEYS.set(panel, key); }
  text = String(text === undefined || text === null ? '' : text);
  if (c.get(key) === text) return true;
  if (hudBudget <= 0) return false;
  if (!hud()) return false;
  if (hudSlots.get(slot) !== hs) return false;
  const L = hs.L, h = L.ent;
  const was = c.get(key), grow = textBytes(text) - (was === undefined ? -HUD_STR_BYTES : textBytes(was));
  if (grow > 0 && hudOverBudget(hs, grow, hudNewTableBytes(L, panel, null))) { hudCapNote(L); return false; }
  hudNoteTables(L, panel, null);
  hs.vb += grow; L.vb += grow;
  hudBudget--;
  h.SetDialogVariableStringForPlayer(slot, panel, 'v', text);
  c.set(key, text);
  return true;
}

// pixel text. A row is one panel (<id>) that shows a whole text as one picture (class i<k>, HUD_TEXT.lines) or carries a few cells
// (<id>_0 ..), each a letter (g<char code>) or a known piece of text (t<k>, HUD_TEXT.pieces), after a spacer (<id>_o, o<k>) in a centred
// row. The pictures and pieces are made by tools/hud.py from this source; only the cells that change are sent. The row's colour class is
// sent only where the text is not in the row's own colour. Characters the font lacks show as '?'.
const GLYPH_OK = new Set(HUD_TEXT.charset.split(''));
const TEXT_COLOR = { gold: 'cY', red: 'cR', green: 'cG', cyan: 'cC', pink: 'cP', white: 'cW' };
const GLYPH_CLS = new Map();
function glyphClass(ch) {
  let g = GLYPH_CLS.get(ch);
  if (g === undefined) { g = ch === ' ' ? null : 'g' + (GLYPH_OK.has(ch) ? ch : '?').charCodeAt(0); GLYPH_CLS.set(ch, g); }
  return g;
}
const PIECES = {};             // colour class -> { map: text -> class, lens: the lengths there are }
for (const c in HUD_TEXT.pieces) {
  const map = new Map(Object.entries(HUD_TEXT.pieces[c]).map(([t, k]) => [t, 't' + k]));
  PIECES['c' + c] = { map, lens: [...new Set([...map.keys()].map((t) => t.length))].sort((a, b) => b - a) };
}
const ROWS = {};               // row id -> { ids, n, align, own, colKey, fxKey }
for (const id in HUD_TEXT.slots) {
  const ids = [], nc = HUD_TEXT.cells[id], center = HUD_TEXT.align[id] === 'center', own = 'c' + HUD_TEXT.own[id];
  for (let k = 0; k < nc; k++) ids.push(id + '_' + k);
  ROWS[id] = { ids, n: HUD_TEXT.slots[id], align: HUD_TEXT.align[id], own, pad: center && nc ? id + '_o' : null, pieces: center && nc ? PIECES[own] || null : null, colKey: gkey(id, 'col'), fxKey: gkey(id, 'fx'), imgKey: gkey(id, 'img') };
}
const tooLong = new Set();
const HUD_LINES = new Map(Object.entries(HUD_TEXT.lines || {}).map(([t, k]) => [t, 'i' + k]));
// a text in as few cells as it can be: the classes of the cells
const cellsKept = new Map();
function textCells(text, P) {
  if (!P) return Array.from({ length: text.length }, (_, k) => glyphClass(text[k]));
  let kept = cellsKept.get(P); if (!kept) cellsKept.set(P, kept = new Map());
  let out = kept.get(text);
  if (out) return out;
  const n = text.length, best = new Array(n + 1), step = new Array(n);
  best[n] = 0;
  for (let i = n - 1; i >= 0; i--) {
    best[i] = best[i + 1] + 1; step[i] = 1;
    for (const l of P.lens) if (i + l <= n && best[i + l] + 1 < best[i] && P.map.has(text.substr(i, l))) { best[i] = best[i + l] + 1; step[i] = l; }
  }
  out = [];
  for (let i = 0; i < n; i += step[i]) out.push(step[i] > 1 ? P.map.get(text.substr(i, step[i])) : glyphClass(text[i]));
  if (kept.size > 400) kept.clear();
  kept.set(text, out);
  return out;
}
function hudText(slot, id, text, color, fx) {
  const R = ROWS[id];
  if (!R) return;
  text = String(text === undefined || text === null ? '' : text);
  const hs = hslot(slot);
  const cn = color || '', fn = fx || '';
  // the whole row is remembered: nothing to do when it shows this already
  let m = hs.rows.get(id);
  if (m && m.t === text && m.c === cn && m.f === fn) return;
  const ids = R.ids, n = ids.length;
  let t = text.toUpperCase();
  if (t.length > R.n) {
    // (said once per line in the console: a line that doesn't fit is a bug to fix, e.g. the bottom line is 38 wide so
    // it stays clear of CS2's chat)
    if (!tooLong.has(id + t)) { tooLong.add(id + t); log(`WARNING: HUD text too long for ${id} (${R.n}): ${t}`); }
    t = t.slice(0, R.n);
  }
  const col = TEXT_COLOR[color] || color || R.own;
  const pic = (t && HUD_LINES.get(id + '\t' + t + '\t' + col)) || null;
  let cells = [], ok = true;
  if (t && !pic) {
    cells = textCells(t, col === R.own ? R.pieces : null);
    if (R.align === 'right') while (cells.length < n) cells.unshift(null);       // (rows without pieces: a cell a letter)
    if (cells.length > n) {
      if (!tooLong.has(id + t)) { tooLong.add(id + t); log(`WARNING: HUD text needs ${cells.length} cells, ${id} has ${n}: ${t}`); }
      cells = cells.slice(0, n);
    }
  }
  for (let k = 0; k < n; k++) if (!hudSwapK(hs, slot, ids[k], ids[k], cells[k] || null)) ok = false;
  if (R.pad) { const o = pic ? 0 : (R.n - t.length) >> 1; if (!hudSwapK(hs, slot, R.pad, R.pad, t && o ? 'o' + o : null)) ok = false; }
  if (!hudSwapK(hs, slot, id, R.colKey, t && !pic && col !== R.own ? col : null)) ok = false;
  if (!hudSwapK(hs, slot, id, R.imgKey, pic)) ok = false;
  if (!hudSwapK(hs, slot, id, R.fxKey, fx || null)) ok = false;
  if (!ok) { if (m) hs.rows.delete(id); return; }    // (a row cut short by the budget is finished on a later tick)
  if (!m) { m = { t: '', c: '', f: '' }; hs.rows.set(id, m); }
  m.t = text; m.c = cn; m.f = fn;
}
// a pop (scale-in) each time a row shows something new: the class alternates pop / pop2 (two copies of the same
// animation) because Panorama only replays an animation when its name changes
function popFx(slot, row, key) {
  const pop = pkeep(slot).pop;
  let st = pop.get(row);
  if (!st) { st = { key: null, flip: false }; pop.set(row, st); }
  if (st.key !== key) { st.key = key; st.flip = !st.flip; }
  // 24 Nov 2026: no pop any more (each effect is one more class per player in the layout's networked class state); the
  // flip is kept so a later return of the effect needs no new bookkeeping
  return null;
}

// the centre message, one picture each (tools/hud.py, LINES); warnings blink
function hudCenter(slot, text, cls) {
  text = text || '';
  const fx = cls === 'red' && /WRONG|MISSED/.test(text) ? 'blink' : text ? popFx(slot, 'c', text) : null;
  hudText(slot, 'spr_ctr', text, cls ? TEXT_COLOR[cls] || 'cW' : 'cW', fx);
}

function hudReset(slot) {
  const hs = hudSlots.get(slot); if (hs) { hs.L.on -= hs.on; hs.L.vb -= hs.vb; hs.L.n--; }
  hudSlots.delete(slot);
  if (hud()) { try { hudLay(slot).ent.ResetForPlayer(slot); } catch (err) { /* ignore */ } }
}

// state classes on spr_root all start with "st" (stOn, stLobby, stPick, stHelp, stRes, stSpec, stBoost): a state
// class must never share its name with a panel's class, or the root picks up that panel's layout
const ROOT_GROUPS = ['on', 'lobby', 'pick', 'help', 'res', 'spec', 'boost', 'vote'];
const RK = {};
for (const g of ROOT_GROUPS) RK[g] = gkey('spr_root', g);
function rootSwap(hs, slot, group, cls) { return hudSwapK(hs, slot, 'spr_root', RK[group], cls); }
function hudOff(slot) {
  const hs = hslot(slot);
  for (const g of ROOT_GROUPS) rootSwap(hs, slot, g, null);
  hs.picker = null; hs.optHelp = null; hs.vote = null;     // their root classes are gone: redraw them next time
}

const W_CLS = [];
for (let k = 0; k <= 20; k++) W_CLS.push('w' + k);
function pct(v, max) { return W_CLS[clamp(Math.round(v / Math.max(1, max) * 20), 0, 20)]; }

// the car picker: four cards, the chosen one highlighted; pictures in the player's side colour.
// show: true / 'big' = the big cards (lobby, watching), 'mini' = the small row along the bottom (grid flyover),
// false = none
const CARD = CAR_KEYS.map((_, i) => ({ card: 'spr_card' + i, img: 'spr_cimg' + i, mcard: 'spr_mcard' + i, mimg: 'spr_mimg' + i }));
const PIC = {};
for (const k of CAR_KEYS) PIC[k] = { t: 'pic_' + k + '_t', ct: 'pic_' + k + '_ct', neutral: 'pic_' + k + '_neutral' };
function hudPicker(slot, pe, show) {
  const mini = show === 'mini';
  pe.pickShown = !!show;                 // A / D change the car only while the cards are up
  const hs = hslot(slot);
  const side = pe.csTeam === 2 ? 't' : pe.csTeam === 3 ? 'ct' : 'neutral';
  const key = show ? (mini ? 'm' : 'b') + side + pe.carChoice : '';
  if (hs.picker === key) return;
  let ok = rootSwap(hs, slot, 'pick', show ? (mini ? 'stPickMini' : 'stPick') : null);
  if (show) {
    for (let i = 0; i < CAR_KEYS.length; i++) {
      const k = CAR_KEYS[i], cd = CARD[i];
      if (!hudSwapK(hs, slot, mini ? cd.mcard : cd.card, mini ? cd.mcard : cd.card, pe.carChoice === k ? 'sel' : null)) ok = false;
      if (!hudSwapK(hs, slot, mini ? cd.mimg : cd.img, mini ? cd.mimg : cd.img, PIC[k][side])) ok = false;
    }
  }
  hs.picker = ok ? key : null;
}

// minimap: the track picture is 48 x 48 big pixels; dots snap to them. x / y position classes for a track-local point
const MM_CELLS = HUD_TEXT.mm_cells || 48;
const MAX_DOTS = HUD_TEXT.max_dots || 12;          // dots for the other cars: the ones nearest
// a place is a coarse and a fine class: CS2 keeps every (player, panel, class) that ever was until the map changes, a class for each of the 48 places filled the layout (tools/hud.py DOTB, DOTLB)
const XH = [], XL = [], YH = [], YL = [], DOT_B = 5, DOT_LB = 7;
for (let k = 0; k <= Math.ceil(MM_CELLS / DOT_LB); k++) { XH.push('xh' + k); XL.push('xl' + k); YH.push('yh' + k); YL.push('yl' + k); }
const DOT_COL = [null, 'Out', 'T', 'CT'];          // index 0 = no colour class (the lead / own dots)
// (a car's dot is shown by its x classes, the leader's and the player's own by 'On')
const DOTS = [];                                  // panel names and class slot keys per dot
for (let k = 0; k < MAX_DOTS; k++) { const P = dotPanels('spr_md' + k, 'spr_mdy' + k); P.car = true; DOTS.push(P); }
const DOT_LEAD = dotPanels('spr_ldot', 'spr_ldoty'), DOT_ME = dotPanels('spr_dot', 'spr_doty');
function dotPanels(outer, inner) { return { outer, inner, xk: gkey(outer, 'x'), xl: gkey(outer, 'xl'), yk: gkey(inner, 'y'), yl: gkey(inner, 'yl'), ck: gkey(inner, 'col'), ok: gkey(outer, 'on') }; }
function dotCell(track, v, isY) {
  const mm = track.mm, half = mm.size / 2;
  const p = isY ? half - v * mm.scale : half + v * mm.scale;
  return clamp(Math.floor(p / mm.size * MM_CELLS), 0, MM_CELLS - 1);
}
function dotCells(track, x, y) { return [dotCell(track, x, false), dotCell(track, y, true)]; }
// col: 0..3 = DOT_COL index, -1 = leave the colour alone. Remembered per dot as one number.
function hudDot(hs, slot, idx, P, car, track, col, step) {
  let packed;
  if (!car) packed = 0;
  else {
    let cx = dotCell(track, car.x, false), cy = dotCell(track, car.y, true);
    if (step > 1) { cx -= cx % step; cy -= cy % step; }
    packed = 1 + cx * 4 + cy * 256 + (col + 1) * 65536;
    if (hs.dots[idx] === packed) return;
    const B = P.car ? DOT_B : DOT_LB, x = P.car ? cx >> 1 : cx, y = P.car ? cy >> 1 : cy;
    let ok = hudSwapK(hs, slot, P.outer, P.xk, XH[Math.floor(x / B)]);
    if (!hudSwapK(hs, slot, P.outer, P.xl, XL[x % B])) ok = false;
    if (!hudSwapK(hs, slot, P.inner, P.yk, YH[Math.floor(y / B)])) ok = false;
    if (!hudSwapK(hs, slot, P.inner, P.yl, YL[y % B])) ok = false;
    if (col >= 0 && !hudSwapK(hs, slot, P.inner, P.ck, DOT_COL[col])) ok = false;
    if (!P.car && !hudSwapK(hs, slot, P.outer, P.ok, 'On')) ok = false;
    hs.dots[idx] = ok ? packed : -1;
    return;
  }
  if (hs.dots[idx] === packed) return;
  // a hidden dot drops every class, not only 'On': classes on hidden panels are still networked (the layout's class state
  // overflowed on the live server, 20 + 24 Nov 2026)
  let ok = hudSwapK(hs, slot, P.outer, P.ok, null);
  if (!hudSwapK(hs, slot, P.outer, P.xk, null)) ok = false;
  if (!hudSwapK(hs, slot, P.outer, P.xl, null)) ok = false;
  if (!hudSwapK(hs, slot, P.inner, P.yk, null)) ok = false;
  if (!hudSwapK(hs, slot, P.inner, P.yl, null)) ok = false;
  if (!hudSwapK(hs, slot, P.inner, P.ck, null)) ok = false;
  hs.dots[idx] = ok ? packed : -1;
}
// the cars nearest the watched one (or the leader) on the minimap, the leader in gold and the watched car blinking
// white on top. A car keeps its dot for as long as it is among them. To keep the class traffic down the other cars move
// in 2-pixel steps and a quarter of them is refreshed on each HUD update.
// (CONFIG.MINIMAP_DOT_HZ: how often each of those dots is refreshed - the HUD updates 32 times a second, so 8 = a
// quarter of the dots per update, 4 = an eighth)
const DOT_PARTS = Math.max(1, Math.round(32 / Math.max(1, CONFIG.MINIMAP_DOT_HZ || 8)));
const DOT_PER = Math.ceil(MAX_DOTS / DOT_PARTS);
const nearCache = new Map();   // arena -> { tick, ref, set }: the MAX_DOTS cars nearest `ref`
function nearSet(arena, ref) {
  let c = nearCache.get(arena);
  if (c && c.tick === tickNo && c.ref === ref) return c.set;
  const list = [];
  for (const car of arena.order) if (car && car !== ref && car.visible && !car.left) list.push(car);
  if (list.length > MAX_DOTS && ref) list.sort((a, b) => ((a.x - ref.x) ** 2 + (a.y - ref.y) ** 2) - ((b.x - ref.x) ** 2 + (b.y - ref.y) ** 2));
  const set = new Set(list.slice(0, MAX_DOTS));
  nearCache.set(arena, c = { tick: tickNo, ref, set });
  return set;
}
function hudDots(hs, slot, arena, me) {
  const T = arena.track;
  const near = nearSet(arena, me || arena.ranking[0]), who = hs.dotCar;
  for (let k = 0; k < MAX_DOTS; k++) if (who[k] && !near.has(who[k])) who[k] = null;
  for (const car of near) if (!who.includes(car)) { const k = who.indexOf(null); if (k >= 0) who[k] = car; }
  const n = ++pkeep(slot).dotTurn;
  const from = (n % DOT_PARTS) * DOT_PER, to = Math.min(MAX_DOTS, from + DOT_PER);
  for (let k = from; k < to; k++) {
    const car = who[k], show = !!car;
    hudDot(hs, slot, k, DOTS[k], show ? car : null, T,
      show ? (car.state === 'wrecked' || car.state === 'finished' ? 1 : car.team === 0 ? 2 : car.team === 1 ? 3 : 0) : -1, 2);
  }
  const lead = arena.ranking[0];
  hudDot(hs, slot, MAX_DOTS, DOT_LEAD, lead && lead !== me && lead.racing ? lead : null, T, -1, 1);
  hudDot(hs, slot, MAX_DOTS + 1, DOT_ME, me && me.visible ? me : null, T, -1, 1);
}

// per-arena values every player's HUD needs, worked out once per server tick
function arenaHud(a) {
  let h = a.hudCache;
  if (!h) { h = a.hudCache = { tick: -1, clock: '', field: 0, mm: 'mm_' + a.track.id }; }
  if (h.tick === tickNo) return h;
  h.tick = tickNo;
  h.clock = a.state === 'grid' ? 'GRID' : a.state === 'over' ? 'RESULTS' : fmtTime(a.raceTic / TICRATE).slice(0, -3);
  let n = 0;
  for (const c of a.order) if (!c.left) n++;
  h.field = n;
  return h;
}

const STAND = [], NO_ROWS = [];
for (let i = 0; i < 8; i++) { const p = 'spr_st' + i; STAND.push({ name: 'spr_stn' + i, row: p, side: gkey(p, 'side'), me: gkey(p, 'me') }); }
const MM_KEY = gkey('spr_mmimg', 'map');
function hudRaceCommon(hs, slot, arena, info, car) {
  const ah = arenaHud(arena);
  rootSwap(hs, slot, 'on', 'stOn');
  rootSwap(hs, slot, 'res', arena.state === 'over' ? 'stRes' : null);
  hudSwapK(hs, slot, 'spr_mmimg', MM_KEY, ah.mm);
  hudText(slot, 'spr_clock', info.clock || '', info.clock === 'GRID' || info.clock === 'RESULTS' ? 'cY' : 'cW');
  hudCenter(slot, info.center, info.centerCls);
  hudText(slot, 'spr_sub', info.sub || '', 'cW');
  hudText(slot, 'spr_msg', info.msg || '', 'cC');
  hudSwapK(hs, slot, 'spr_flash', 'spr_flash', info.flash || null);
  // standings (8 rows): the names, their side, and which row is the watched car (the list is shared by everyone in
  // the arena and only rebuilt every STANDINGS_PERIOD)
  // (nobody sees them behind the results board: empty then, the names are the largest part of a player's HUD)
  const rows = arena.state === 'over' ? NO_ROWS : info.rows || NO_ROWS, me = info.me === undefined ? -1 : info.me;
  if (hs.stand !== rows || hs.standMe !== me) {
    let ok = true;
    for (let i = 0; i < 8; i++) {
      const r = rows[i], S = STAND[i];
      if (!hudVar(slot, S.name, r ? r.text : '')) ok = false;
      if (!hudSwapK(hs, slot, S.row, S.side, r ? (r.team === 0 ? 'T' : r.team === 1 ? 'CT' : 'N') : null)) ok = false;
      if (!hudSwapK(hs, slot, S.row, S.me, r && r.slot === me ? 'me' : null)) ok = false;
    }
    hs.stand = ok ? rows : null; hs.standMe = me;
  }
  if (arena.state === 'over') hudResults(hs, slot, arena, car);
  else if (hs.resKey !== '') hudResultsClear(hs, slot);
}
// the board's rows emptied once the results are gone (hidden panels' classes are still networked)
function hudResultsClear(hs, slot) {
  let ok = true;
  hs.resRank = null; hs.resMe = null;      // (first: cut short by the tick's budget it is not the board any more either. resKey stays until all is gone)
  for (let i = 0; i < 8; i++) {
    const B = RB[i];
    if (!hudVar(slot, B.p, '') || !hudVar(slot, B.n, '') || !hudVar(slot, B.t, '')) ok = false;
    if (!hudSwapK(hs, slot, B.row, B.side, null) || !hudSwapK(hs, slot, B.row, B.me, null) || !hudSwapK(hs, slot, B.row, B.pod, null)) ok = false;
  }
  if (ok) hs.resKey = '';
}

// the results board: the top 8 (your own line instead of the 8th if you placed lower), with finish times and gaps
const RB = [];
for (let i = 0; i < 8; i++) { const p = 'spr_rb' + i; RB.push({ p: 'spr_rbp' + i, n: 'spr_rbn' + i, t: 'spr_rbt' + i, row: p, side: gkey(p, 'side'), me: gkey(p, 'me'), pod: gkey(p, 'pod') }); }
function hudResults(hs, slot, arena, me) {
  const r = (arena.result && arena.result.ranking) || arena.ranking;
  // redrawn only when the ranking, the watched car or the state of a car on the board changes
  const mine = me ? r.indexOf(me) : -1;
  let key = r.length + '|' + mine + '|' + (me ? me.state + (me.left ? 'L' : '') + (me.finishPos ? 'f' : '') : '') + '|';
  for (let i = 0; i < r.length && i < 8; i++) { const c = r[i]; key += c.slot + c.state + (c.finishPos ? 'f' : '') + (c.left ? 'L' : '') + ','; }
  if (hs.resRank === r && hs.resMe === me && hs.resKey === key) return;
  const rows = r.slice(0, 8);
  if (mine >= 8) rows[7] = me;
  const win = r[0];
  let ok = true;
  for (let i = 0; i < 8; i++) {
    const c = rows[i], B = RB[i];
    const pos = c && c.state !== 'withdrawn' ? r.indexOf(c) + 1 : 0;
    let time = '';
    if (c) {
      if (c.finishPos) time = c === win || !win || !win.finishPos ? fmtTime(c.finishTime) : '+' + fmtTime(c.finishTime - win.finishTime);
      else time = c.state === 'wrecked' ? 'WRECKED' : c.state === 'withdrawn' || c.left ? 'OUT' : 'DNF';
    }
    if (!hudVar(slot, B.p, pos ? ordinal(pos) : '')) ok = false;
    if (!hudVar(slot, B.n, c ? capName(c.name, 20) : '')) ok = false;
    if (!hudVar(slot, B.t, time)) ok = false;
    if (!hudSwapK(hs, slot, B.row, B.side, c ? (c.team === 0 ? 'T' : c.team === 1 ? 'CT' : null) : null)) ok = false;
    if (!hudSwapK(hs, slot, B.row, B.me, c && c === me ? 'me' : null)) ok = false;
    if (!hudSwapK(hs, slot, B.row, B.pod, pos >= 1 && pos <= 3 ? 'p' + pos : null)) ok = false;
  }
  hs.resRank = ok ? r : null; hs.resMe = me; hs.resKey = key;
}

// the track vote box (left): four tracks with their votes, a voter's pick in gold. Redrawn only when a vote changes.
const VOTE_ROWS = 4;
function hudVote(hs, slot, ballot) {
  if (!ballot) {
    if (hs.vote !== false) {
      let ok = rootSwap(hs, slot, 'vote', null);
      for (let i = 0; i < VOTE_ROWS; i++) { hudText(slot, 'spr_vn' + i, '', null, null); hudText(slot, 'spr_vc' + i, '', null, null); if (!hs.rows.has('spr_vn' + i) || !hs.rows.has('spr_vc' + i)) ok = false; }
      hudText(slot, 'spr_vf', '', null, null); if (!hs.rows.has('spr_vf')) ok = false;
      hs.vote = ok ? false : null;
    }
    return;
  }
  const v = ballot.voters.get(slot);
  const mine = v && rm.person(slot) === v.pe ? v : null;
  const key = mine ? (mine.choice || '-') + mine.weight : '';
  if (hs.vote === ballot && hs.voteVer === ballot.ver && hs.voteKey === key) return;
  const tally = rm.tally(ballot);
  let ok = rootSwap(hs, slot, 'vote', 'stVote');
  for (let i = 0; i < VOTE_ROWS; i++) {
    const id = ballot.tracks[i];
    const picked = !!(mine && id && mine.choice === id);
    hudText(slot, 'spr_vn' + i, id ? trackTitle(id) : '', picked ? 'cY' : 'cW', null);   // (gold shows the pick; no pulse class)
    const n = id ? tally.get(id) || 0 : 0;
    hudText(slot, 'spr_vc' + i, n ? String(Math.min(9, n)) : '', 'cC');
    if (!hs.rows.has('spr_vn' + i) || !hs.rows.has('spr_vc' + i)) ok = false;
  }
  hudText(slot, 'spr_vf', mine ? (mine.choice ? 'YOUR VOTE X' + mine.weight + '  W/S' : 'W/S TO VOTE  X' + mine.weight) : 'TOP 3 ARE VOTING', mine && !mine.choice ? 'cY' : 'cP', mine && !mine.choice ? 'blink' : null);
  if (!hs.rows.has('spr_vf')) ok = false;
  hs.vote = ok ? ballot : null; hs.voteVer = ballot.ver; hs.voteKey = key;
}

// lap timer and best lap (tenths), under the race clock
function lapText(sec) { return sec > 0 ? fmtTime(sec).slice(0, -1) : '-'; }

// fixed class slot keys used every update
const K = {
  shfill: 'spr_shfill', shLow: gkey('spr_shield', 'low'), chfill: 'spr_chfill', chSt: gkey('spr_charge', 'st'),
  abfill: 'spr_abfill', abSt: gkey('spr_abil', 'st'), spfill: 'spr_spfill', spPad: gkey('spr_speed', 'pad'), turn: gkey('spr_turn', 'dir'),
};
const ABIL_TEXT = {};
for (const k of CAR_KEYS) ABIL_TEXT[k] = 'E ' + CARS[k].abilityName;

// a racing player's own HUD (or a spectator looking through `car`)
function hudRace(slot, car, arena, info) {
  const hs = hslot(slot);
  hudRaceCommon(hs, slot, arena, info, car);
  // position: big digits (gold when leading), the suffix, and the field size
  // the big number pops when you gain a place (or start watching another car)
  const pk = pkeep(slot), pos = car.pos || 99;
  if (pk.posCar !== car.slot || pos < pk.pos) pk.posFlip = !pk.posFlip;
  pk.posCar = car.slot; pk.pos = pos;
  const posKey = (car.pos || 0) * 2 + (pk.posFlip ? 1 : 0);
  if (hs.posKey !== posKey) {
    const ord = car.pos ? ordinal(car.pos) : '-';
    const num = car.pos ? String(car.pos) : '-';
    const posCol = car.pos === 1 ? 'cY' : car.pos && car.pos <= 3 ? 'cG' : 'cW';
    hudText(slot, 'spr_pos', num, posCol, null);   // (no pop class since 24 Nov 2026)
    hudText(slot, 'spr_suf', ord.slice(num.length), posCol);
    hs.posKey = hs.rows.has('spr_pos') && hs.rows.has('spr_suf') ? posKey : NaN;
  }
  const ah = arenaHud(arena);
  if (hs.posOf !== ah.field) { hudText(slot, 'spr_posof', '/' + ah.field, 'cP'); hs.posOf = hs.rows.has('spr_posof') ? ah.field : NaN; }
  const tl = info.tally || { t: 0, ct: 0 };
  if (hs.tallyT !== tl.t || hs.tallyCT !== tl.ct) {
    hudText(slot, 'spr_tt', 'T ' + tl.t, 'cY');
    hudText(slot, 'spr_tct', tl.ct + ' CT', 'cC');
    const ok = hs.rows.has('spr_tt') && hs.rows.has('spr_tct');
    hs.tallyT = ok ? tl.t : NaN; hs.tallyCT = ok ? tl.ct : NaN;
  }
  const lap = Math.min(arena.laps, car.lapsDone + 1);
  const final = lap === arena.laps && arena.laps > 1 && car.state === 'racing';
  const lapKey = final ? -1 - arena.laps : lap * 64 + arena.laps;
  if (hs.lapKey !== lapKey) {
    if (final) hudText(slot, 'spr_lap', 'FINAL LAP', 'cR', 'blink');
    else hudText(slot, 'spr_lap', 'LAP ' + lap + '/' + arena.laps, 'cY');
    hs.lapKey = hs.rows.has('spr_lap') ? lapKey : NaN;
  }
  // the running lap time ticks about 5 times a second (fewer class changes than every tenth)
  if (car.state !== 'racing' || arena.tic % 12 < 2) hudText(slot, 'spr_laptime', arena.state === 'grid' ? '-' : car.state === 'racing' ? lapText(arena.raceTic / TICRATE - car.lapStart) : lapText(car.lastLap), 'cW');
  if (hs.best !== car.bestLap) { hudText(slot, 'spr_best', lapText(car.bestLap), 'cY'); hs.best = hs.rows.has('spr_best') ? car.bestLap : NaN; }
  hudSwapK(hs, slot, 'spr_shfill', K.shfill, pct(car.shield, car.spec.shield));
  hudSwapK(hs, slot, 'spr_shield', K.shLow, car.shield < car.spec.shield * 0.3 ? 'low' : null);
  hudSwapK(hs, slot, 'spr_chfill', K.chfill, pct(car.charge, car.spec.charge));
  hudSwapK(hs, slot, 'spr_charge', K.chSt, car.boosting ? 'boosting' : car.onCharge ? 'charging' : null);
  // the E ability: name, and a bar that refills over the cooldown; gold when ready, red when short of charge
  const sp = car.spec, ready = car.abilCd <= 0;
  const short = ready && car.charge < sp.abilityCost;
  if (car.lock > 0 && ATTACK_ABILITIES[sp.ability]) {   // the first seconds of a race: no attacks yet, count down to them
    hudText(slot, 'spr_abtxt', 'ATTACKS IN ' + Math.ceil(car.lock), 'cW', null);
    hudSwapK(hs, slot, 'spr_abfill', K.abfill, pct(RULES.attackLock - car.lock, RULES.attackLock));
    hudSwapK(hs, slot, 'spr_abil', K.abSt, null);
  } else if (car.emp > 0) {                               // fried by an EMP: nothing works for a moment
    hudText(slot, 'spr_abtxt', 'EMP - FRIED', 'cR', null);
    hudSwapK(hs, slot, 'spr_abfill', K.abfill, pct(RULES.empTime - car.emp, RULES.empTime));
    hudSwapK(hs, slot, 'spr_abil', K.abSt, 'low');
  } else {
    hudText(slot, 'spr_abtxt', ABIL_TEXT[sp.key] || 'E ' + sp.abilityName, ready && !short ? 'cY' : short ? 'cR' : 'cW', null);   // (gold shows ready; no pulse class since 24 Nov 2026)
    hudSwapK(hs, slot, 'spr_abfill', K.abfill, pct(ready ? sp.abilityCd : sp.abilityCd - car.abilCd, sp.abilityCd));
    hudSwapK(hs, slot, 'spr_abil', K.abSt, short ? 'low' : ready ? 'ready' : null);
  }
  // "km/h" for the dial (units/s x 0.36 reads like a racing speedo), 8 updates a second in steps of 2
  if ((arena.tic & 7) < 2 || car.speed < 10) hudText(slot, 'spr_spd', String(Math.round(car.speed * 0.18) * 2).padStart(4, ' '), car.boosting || car.padTimer > 0 ? 'cY' : 'cW');
  hudSwapK(hs, slot, 'spr_spfill', K.spfill, pct(car.speed, car.spec.maxSpeed * 1.5));
  hudSwapK(hs, slot, 'spr_speed', K.spPad, car.padTimer > 0 ? 'pad' : null);
  // the bend ahead: an arrow (two blinking ones for a hairpin), looking further ahead the faster the car goes
  if (car.state === 'racing' && (arena.tic & 3) < 2) hudSwapK(hs, slot, 'spr_turn', K.turn, turnClass(car, arena));
  else if (car.state !== 'racing') hudSwapK(hs, slot, 'spr_turn', K.turn, null);
  // speed lines: white for the car's own boost (Mouse 1, Nova Burn), gold for a boost pad or a turbo start
  const fast = car.state === 'racing' && !info.spectating;
  rootSwap(hs, slot, 'boost', fast && car.padTimer > 0 ? 'stPadb' : fast && (car.boosting || car.novaTimer > 0) ? 'stBoost' : null);
  // near the class share the other cars' dots go first (the leader and the player's own dot stay)
  // (shed at 85 % of the share, back under 60 %, so the dots don't flicker at the line)
  const share = hudShareBytes(hs.L), mine = hudSlotBytes(hs);
  if (mine >= share * 0.85 || (hs.dotsShed && mine >= share * 0.6)) {
    if (!hs.dotsShed) { hs.dotCar.fill(null); for (let k = 0; k < MAX_DOTS; k++) hudDot(hs, slot, k, DOTS[k], null, null, -1, 1); hs.dotsShed = hs.dots.subarray(0, MAX_DOTS).every((v) => v === 0); }
  } else { hs.dotsShed = false; hudDots(hs, slot, arena, car); }
  rootSwap(hs, slot, 'spec', info.spectating ? 'stSpec' : null);
  rootSwap(hs, slot, 'lobby', null);
  hudVote(hs, slot, info.vote || null);
  hs.raceOn = true;
  if (hs.lobbyOn) {
    for (const id of LOBBY_ROWS) hudText(slot, id, '', null, null);
    hs.lobbyOn = !LOBBY_ROWS.every((id) => hs.rows.has(id));
  }
}
const LOBBY_ROWS = ['spr_lob1', 'spr_lob2', 'spr_lob3'];
// the race readouts emptied in the lobby (their panels are hidden there, but their classes would still be networked)
const RACE_ROWS = ['spr_pos', 'spr_suf', 'spr_posof', 'spr_tt', 'spr_tct', 'spr_lap', 'spr_laptime', 'spr_best', 'spr_spd', 'spr_abtxt', 'spr_clock'];
function hudRaceClear(hs, slot) {
  let ok = true;
  // what the rows were drawn from is forgotten first: the tick's budget can cut the emptying short, and when the race is back on the next tick a row that did go out would count as drawn
  // (until 0.8.0 a watcher could be without lap, field size and team score for up to a lap and a half; test: create/test/hudcut.mjs)
  hs.posKey = NaN; hs.posOf = NaN; hs.tallyT = NaN; hs.tallyCT = NaN; hs.lapKey = NaN; hs.best = NaN;
  for (const id of RACE_ROWS) { hudText(slot, id, '', null, null); if (!hs.rows.has(id)) ok = false; }
  for (const [panel, key] of [['spr_shfill', K.shfill], ['spr_shield', K.shLow], ['spr_chfill', K.chfill], ['spr_charge', K.chSt], ['spr_abfill', K.abfill],
    ['spr_abil', K.abSt], ['spr_spfill', K.spfill], ['spr_speed', K.spPad], ['spr_turn', K.turn]]) if (!hudSwapK(hs, slot, panel, key, null)) ok = false;
  hs.dotCar.fill(null);
  for (let k = 0; k < MAX_DOTS; k++) hudDot(hs, slot, k, DOTS[k], null, null, -1, 1);
  hudDot(hs, slot, MAX_DOTS, DOT_LEAD, null, null, -1, 1); hudDot(hs, slot, MAX_DOTS + 1, DOT_ME, null, null, -1, 1);
  for (let k = 0; k < MAX_DOTS + 2; k++) if (hs.dots[k] !== 0) ok = false;
  if (hs.resKey !== '') { hudResultsClear(hs, slot); if (hs.resKey !== '') ok = false; }
  if (ok) hs.raceOn = false;
}
// the turn arrow for a car, worked out once per tick however many players look through that car
function turnClass(car, arena) {
  if (car.turnTick === tickNo) return car.turnCls;
  const look = 500 + car.speed * 0.9;
  const turn = arena.track.turnAhead(car.s, look * 0.3, look + 900);
  const a = Math.abs(turn);
  car.turnTick = tickNo;
  car.turnCls = a > 0.75 ? (turn > 0 ? 'l' : 'r') + (a > 1.9 ? '2' : '1') : null;
  return car.turnCls;
}

// lobby: status lines, the picker and the bottom line (answers to chat commands). The centre lines stay empty: the
// picker sits where they are.
function hudLobby(slot, info) {
  const hs = hslot(slot);
  rootSwap(hs, slot, 'lobby', 'stLobby');
  rootSwap(hs, slot, 'on', null);
  rootSwap(hs, slot, 'res', null);
  rootSwap(hs, slot, 'boost', null);
  rootSwap(hs, slot, 'spec', null);
  hudText(slot, 'spr_lob1', info.line1 || '', 'cW', info.blink1 ? 'blink' : null);
  hudText(slot, 'spr_lob2', info.line2 || '', 'cY');
  hudText(slot, 'spr_lob3', info.line3 || '', 'cC');
  hudCenter(slot, '');
  hudText(slot, 'spr_sub', '');
  hudText(slot, 'spr_msg', info.msg || '', 'cC');
  hudSwapK(hs, slot, 'spr_flash', 'spr_flash', null);
  hudVote(hs, slot, info.vote || null);
  hs.lobbyOn = true;
  if (hs.raceOn) hudRaceClear(hs, slot);
}

function hudHelp(slot, on) { const hs = hslot(slot); rootSwap(hs, slot, 'help', on ? 'stHelp' : null); hs.optHelp = null; }
// per-player switches, refreshed with every HUD update: scanlines (!crt), and the help panel while !help asked for it
const OPT_CRT = gkey('spr_opts', 'crt');
function hudOptions(slot, pe) {
  const hs = hslot(slot);
  const crt = pe.crt === false, help = (pe.helpUntil || 0) > gameTime();
  if (hs.optCrt === crt && hs.optHelp === help) return;
  const ok = hudSwapK(hs, slot, 'spr_opts', OPT_CRT, crt ? 'nocrt' : null) && rootSwap(hs, slot, 'help', help ? 'stHelp' : null);
  hs.optCrt = ok ? crt : null; hs.optHelp = ok ? help : null;
}

// ---------------------------------------------------------------- nothing of a watched player's HUD stays on a screen (25_hudguard.js)
// the screen states on spr_root; the letters, bars and dots a watched player had on follow when somebody stops watching him
const hudGuard = new HudGuard(CONFIG.HUD_GUARD, ['stOn', 'stLobby', 'stPick', 'stPickMini', 'stHelp', 'stRes', 'stSpec', 'stBoost', 'stPadb', 'stVote'].map((c) => ['spr_root', c]), {
  copies: () => (hud() ? hudLays.map((L) => (L.ids.size ? L.ent : undefined)) : []),
  copyOf: (slot) => (hudLays.length ? slot % hudLays.length : -1),
  shown: (slot) => { const hs = hudSlots.get(slot), o = []; if (hs) for (const [key, cls] of hs.c) if (cls && !key.endsWith('$')) { const i = key.indexOf('#'); o.push([i < 0 ? key : key.slice(0, i), cls]); } return o; },
  note: (k, panel, cls) => { const L = hudLays[k]; hudNoteTables(L, panel, cls); L.tables += HUD_ENTRY_BYTES; },
});
function hudGuardTick(now) { if (hud() && !hudWide()) hudGuard.tick(now, Instance.GetAllPlayerControllers()); }
