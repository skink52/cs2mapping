// ---------------------------------------------------------------- the 1.6 HUD (custom_hud_layout cs16_hud)
// panorama/layout/custom_game/cs16.xml (made by tools/hud.py from the 1.6 HUD sprites) has fixed panels. The script
// switches CSS classes (digits, icons, colours) and sets a few text variables per player. Every change is cached, so only
// real changes are sent, and a per-tick budget spreads big updates (a menu opening for 30 players) over a few ticks.

// How full (27 Dec 2026): CS2 packs the layout entity with all its players into about 16 KB, past that the server crashes. HudPack (16_hudpack.js) counts what is on it and holds back
// what would go over CONFIG.HUD_PACK.LIMIT: descriptions first (INFO), then the pictures (PIC), "can't afford" (DIS) and prices; a menu whose lines have no room does not open
// (menuRoom, 30_menu.js). A closed menu is emptied. The maps carry one layout; with copies in the map (cs16_hud2 ..., an entities-only compile) the players are shared out over them.

let hudBudget = Infinity;
const hudCache = new Map();     // slot -> Map(key -> class or text)
// how full the layout may be for them (1 = LIMIT). With enough copies for 64 (4 players on each at most) nothing has to give way; the low marks are for a map with one layout and many people
const HUD_LEVEL = { get INFO() { return hudWide() ? 1 : 0.55; }, get PIC() { return hudWide() ? 1 : 0.5; }, get DIS() { return hudWide() ? 1 : 0.7; }, get PRICE() { return hudWide() ? 1 : 0.97; }, get FULL_HUD() { return hudWide() ? 1 : 0.75; } };
// a map made for 64: many copies, all with observable 0 (create/hud_copies.py --observable 0): nobody is shown another player's panels, so there is nothing to guard either
function hudWide() { return hudPack.lays.length >= 16; }
const HUD_FULL_BYTES = 1400;    // what the 1.6 HUD of one player grows to (a digit he had once stays an entry)
/** @type {[string, string][]} */
const HUD_INIT = [['cs_hpb#c', 'cO'], ['cs_tmb#c', 'cO'], ['cs_amb#c', 'cO'], ['cs_mdb#c', 'cG']];
const hudPack = new HudPack(CONFIG.HUD_PACK, CONFIG.HUD, {
  find: (name) => live(Entities.FindByName(name)[0]),
  // a new HUD entity (map reload, a round restart that re-created it): everyone's cache is stale, and cursor mode belonged to the old one
  fresh: () => { hudCache.clear(); for (const rec of recs.values()) { rec.capture = false; rec.menuDrawn = false; if (rec.menu) rec.menu.drawn = false; } },
  log,
  start: HUD_INIT.map(([key, cls]) => [key.slice(0, key.indexOf('#')), cls]),
});
/** the layout is there */
function hud() {
  if (!hudPack.ready(inThink ? tickNo : -1)) { warnOnce('hud', 'no custom_hud_layout named ' + CONFIG.HUD + ' - no 1.6 HUD'); return false; }
  for (let i = 0; i < HUD_ROWS_ON; i++) hudPack.clsAll('cs_mb' + i, 'on', true);
  // "off" for everybody on the rest of what a menu row can have: it goes off the screen of who watched somebody's menu without an entry of his own
  for (let i = 0; i < 10; i++) { hudPack.clsAll('cs_mb' + i, 'dis', false); if (i >= HUD_ROWS_ON) hudPack.clsAll('cs_mb' + i, 'on', false); }
  return true;
}
// the menu rows that are on for everybody (every page has five or most of them; the menu itself is hidden). HUD_INIT: colour classes the layout starts with. Switching away from them removes them
const HUD_ROWS_ON = 5;
function hcache(slot) {
  let c = hudCache.get(slot);
  if (!c) { c = new Map(HUD_INIT); for (let i = 0; i < HUD_ROWS_ON; i++) c.set('cs_mb' + i + '#on', 'on'); hudCache.set(slot, c); }
  return c;
}
// one class "slot" per (panel, group): setting a class replaces the previous class in that slot (null = none). false: not sent (the tick's budget, or no room on the layout)
function hudCls(slot, panel, group, cls, level) {
  const c = hcache(slot);
  const key = panel + '#' + group;
  const old = c.get(key);
  if (old === cls) return true;
  if (old === undefined && cls === null) { c.set(key, null); return true; }
  if (hudBudget <= 0 || !hud()) return false;
  if (cls && (c.get(key + '!') || 0) > tickNo) return false;               // (refused a moment ago)
  hudBudget -= old && cls ? 2 : 1;
  const ok = !cls || hudPack.cls(slot, panel, cls, true, level);
  if (old) hudPack.cls(slot, panel, old, false, HUDPACK_MUST);
  c.set(key, ok ? cls : null);
  if (!ok) c.set(key + '!', tickNo + 32);
  return ok;
}
function hudFlag(slot, panel, cls, on, level) { return hudCls(slot, panel, cls, on ? cls : null, level); }
function hudVar(slot, panel, text, level) {
  const c = hcache(slot);
  const key = panel + '$';
  text = String(text === undefined || text === null ? '' : text);
  if ((c.get(key) || '') === text) return true;                           // (never sent = empty)
  if (hudBudget <= 0 || !hud()) return false;
  if (text && (c.get(key + '!') || 0) > tickNo) return false;
  hudBudget--;
  if (hudPack.text(slot, panel, 'v', text, level)) { c.set(key, text); return true; }
  if (c.get(key)) { hudPack.text(slot, panel, 'v', '', HUDPACK_MUST); c.set(key, ''); }      // (rather nothing than the old text)
  c.set(key + '!', tickNo + 32);
  return false;
}
function hudReset(slot) {
  hudCache.delete(slot);
  const rec = recs.get(slot); if (rec) rec.menuDrawn = false;
  if (hud()) hudPack.reset(slot);
}

// a number in a row of digit cells (<row>_0 .. <row>_n-1), right-aligned, leading cells blank (1.6 style)
const DIGIT = ['d0', 'd1', 'd2', 'd3', 'd4', 'd5', 'd6', 'd7', 'd8', 'd9'];
function hudNum(slot, row, n, cells, zeroPad) {
  let s = String(Math.max(0, Math.floor(n)));
  if (zeroPad) while (s.length < zeroPad) s = '0' + s;
  if (s.length > cells) s = s.slice(s.length - cells);
  const c = hcache(slot);
  for (let k = 0; k < cells; k++) {
    const j = k - (cells - s.length);
    const panel = row + '_' + k;
    // a cell this cache hasn't drawn yet (after hudReset) may still carry a digit class from before: clear them all first, else two
    // digit classes show the later one (skink52, 6 Dec 2026: health "109" and armour "105" while CS2 showed 100). Only those he ever had: an "off" is an entry too
    if (!c.has(panel + '#d')) {
      if (hudBudget < DIGIT.length || !hud()) continue;
      hudBudget -= DIGIT.length;
      for (const d of DIGIT) if (hudPack.had(slot, panel, d)) hudPack.cls(slot, panel, d, false, HUDPACK_MUST);
      c.set(panel + '#d', null);
    }
    hudCls(slot, panel, 'd', j >= 0 ? DIGIT[s.charCodeAt(j) - 48] : null, HUDPACK_MUST);
  }
}

// ---------------------------------------------------------------- what each player's HUD shows (drawn from PlayerRec)
const AMMO_ICON = {};
for (const t in AMMO) AMMO_ICON[t] = 'am_' + t;
for (const t of ['hegrenade', 'flashbang', 'smokegrenade']) AMMO_ICON[t] = 'am_' + t;

function drawHud(rec, t) {
  const s = rec.slot;
  if (!hud()) return;
  const onTeam = rec.team === TEAM_T || rec.team === TEAM_CT;
  // the 1.6 HUD takes HUD_FULL_BYTES a player for good: only while the layout has them left for everybody who has it (the menus need the rest), and off again before a digit could be refused
  if (onTeam && rec.hudMode !== 'off' && (!rec.hudRoom || hudPack.room(s, HUDPACK_MUST) < 100)) {
    let users = rec.hudRoom ? 0 : 1; const k = hudPack.copyOf(s); for (const r of recs.values()) if (r.hudRoom && hudPack.copyOf(r.slot) === k) users++;
    if (!rec.hudRoom && hudPack.had(s, 'cs_root', 'stOn') && hudPack.room(s, HUDPACK_MUST) >= 100) rec.hudRoom = true;      // (this slot had it on before: its entries are there already)
    else if (!rec.hudRoom && hudPack.room(s, HUD_LEVEL.FULL_HUD) > users * HUD_FULL_BYTES) rec.hudRoom = true;
    else { rec.hudMode = 'off'; message(rec, 'No room for the 1.6 HUD with so many players', 4, true); }
  }
  hudFlag(s, 'cs_root', 'stOn', onTeam && rec.hudMode !== 'off', HUDPACK_MUST);      // (menus show even with the HUD off)
  hudFlag(s, 'cs_root', 'stRaised', rec.hudMode === 'raised');
  if (!onTeam || rec.hudMode === 'off') { drawMenu(rec); drawMessage(rec, t); return; }
  const alive = rec.alive;
  hudFlag(s, 'cs_root', 'stAlive', alive);
  // health and armour: brighter for a moment after they change; health red below 25 (1.6)
  if (alive) {
    hudNum(s, 'cs_hp', rec.health, 3);
    hudCls(s, 'cs_hpb', 'c', rec.health < 25 ? 'cR' : 'cO');
    hudFlag(s, 'cs_hpb', 'hot', t < rec.hpHot);
    hudNum(s, 'cs_ap', rec.armor, 3);
    hudCls(s, 'cs_api', 'i', rec.armor > 0 ? (rec.helmet ? 'suith' : 'suit') : 'suite');
    hudFlag(s, 'cs_apb', 'hot', t < rec.apHot);
    // ammo of the weapon in hand (knife, C4 and grenades: no counter, grenades show their count)
    const w = rec.weapon;
    const showAmmo = !!w && (w.clip >= 0 || w.reserve >= 0);
    hudFlag(s, 'cs_amb', 'on', showAmmo);
    if (showAmmo) {
      hudFlag(s, 'cs_amb', 'noclip', w.clip < 0);
      if (w.clip >= 0) hudNum(s, 'cs_ac', w.clip, 3);
      hudNum(s, 'cs_ar', Math.max(0, w.reserve), 3);
      hudCls(s, 'cs_ami', 'i', w.ammo ? AMMO_ICON[w.ammo] || null : null);
      hudCls(s, 'cs_amb', 'c', w.clip === 0 && w.reserve <= 0 ? 'cR' : 'cO');
    }
    // status icons on the left: buy zone, C4 (blinks inside a bomb site), defuse kit
    hudFlag(s, 'cs_ibuy', 'on', rec.inBuy && canBuyNow(rec) === null);
    hudFlag(s, 'cs_ic4', 'on', rec.hasC4);
    hudFlag(s, 'cs_ic4', 'blink', rec.hasC4 && rec.inSite);
    hudFlag(s, 'cs_idef', 'on', rec.hasDefuser);
  }
  // round timer (1.6 hides it once the bomb on your map is planted); red under 30 seconds
  const mr = rec.map ? round.maps.get(rec.map) : undefined;
  const planted = !!(mr && mr.bomb && !mr.bomb.defused && !mr.bomb.exploded);
  const left = timerLeft(t);
  const showTimer = left !== null && !planted && !(mr && mr.decided);
  hudFlag(s, 'cs_root', 'stTimer', showTimer);
  if (showTimer) {
    const sec = Math.max(0, Math.ceil(left));
    const m = Math.floor(sec / 60), ss = sec % 60;
    hudNum(s, 'cs_tm', m * 100 + ss, 4, 3);
    hudCls(s, 'cs_tmb', 'c', sec <= 30 && !round.frozen ? 'cR' : 'cO');
  }
  // money, with the last change (+300 green, -2500 red) under it for a few seconds
  hudNum(s, 'cs_mn', rec.money, 5);
  hudFlag(s, 'cs_mnb', 'hot', t < rec.moneyHot);
  const showDelta = t < rec.deltaUntil && rec.delta !== 0;
  hudFlag(s, 'cs_mdb', 'on', showDelta);
  if (showDelta) {
    hudNum(s, 'cs_md', Math.abs(rec.delta), 5);
    hudCls(s, 'cs_mdb', 'c', rec.delta > 0 ? 'cG' : 'cR');
    hudCls(s, 'cs_mds', 'i', rec.delta > 0 ? 'plus' : 'minus');
  }
  drawTop(rec, t);
  drawMenu(rec);
  drawMessage(rec, t);
}

// the centre message (1.6's centre print): one at a time, newest wins
function message(rec, text, seconds, must) {
  rec.msg = text; rec.msgLevel = must ? HUDPACK_MUST : 1;
  rec.msgUntil = now() + (seconds || 4);
}
function drawMessage(rec, t) {
  const show = !!rec.msg && t < rec.msgUntil;
  const there = show && hudVar(rec.slot, 'cs_msg', rec.msg, rec.msgLevel);      // (the bar only with its text)
  hudFlag(rec.slot, 'cs_msgb', 'on', there, rec.msgLevel);
  if (!show && rec.msg && t > rec.msgUntil + 0.5) { hudVar(rec.slot, 'cs_msg', ''); if (!hcache(rec.slot).get('cs_msg$')) rec.msg = ''; }      // (faded out: its letters go)
}
// the small line at the top: which map you play on (a few seconds after spawning), or what you are watching
function drawTop(rec, t) {
  const show = !!rec.top && t < rec.topUntil;
  const there = show && hudVar(rec.slot, 'cs_top', rec.top);
  hudFlag(rec.slot, 'cs_topb', 'on', there);
  if (!show && rec.top && t > rec.topUntil + 0.5) { hudVar(rec.slot, 'cs_top', ''); if (!hcache(rec.slot).get('cs_top$')) rec.top = ''; }
}
function topLine(rec, text, seconds) { rec.top = text; rec.topUntil = now() + (seconds || 6); }

// ---------------------------------------------------------------- nothing of a watched player's HUD stays on a screen (15_hudguard.js)
// what shows a part of the HUD or the menu, and the colours the layout starts with (their value for everybody is "on"); the rest a watched player had on follows
// when somebody stops watching him. Who watches a team mate still sees that player's HUD (observable 1 stays).
// the guard sends through these: what it sends to one player is counted too, and left out on a full layout (27 Dec 2026: with watchers the layout was 7 KB fuller than counted)
const guardEnts = new Map();
function guardEnt(L) {
  let g = guardEnts.get(L.ent);
  if (!g) {
    if (guardEnts.size > 40) guardEnts.clear();
    guardEnts.set(L.ent, g = { SetHasClass: (...a) => L.ent.SetHasClass(...a), SetHasClassForPlayer: (slot, panel, cls, on) => { const k = hudPack.lays.findIndex((x) => x.ent === L.ent); if (k >= 0) hudPack.guard(k, slot, panel, cls, on); } });
  }
  return g;
}
const hudGuard = new HudGuard(CONFIG.HUD_GUARD, [
  ...['stOn', 'stRaised', 'stAlive', 'stTimer', 'stMenu', 'stKeys', 'stClass'].map((c) => ['cs_root', c]),
  ...['cs_amb', 'cs_mdb', 'cs_msgb', 'cs_topb', 'cs_ibuy', 'cs_ic4', 'cs_idef'].map((p) => [p, 'on']),      // (the menu's rows are inside stMenu)
  ...HUD_INIT.map(([key, cls]) => [key.slice(0, key.indexOf('#')), cls, true])], {
  copies: () => (hud() ? hudPack.lays.map((L) => (L.cls.size ? guardEnt(L) : undefined)) : []),
  copyOf: (slot) => hudPack.copyOf(slot),
  shown: (slot) => { const c = hudCache.get(slot), o = []; if (c) for (const [key, cls] of c) if (typeof cls === 'string' && cls && !key.endsWith('$')) o.push([key.slice(0, key.indexOf('#')), cls]); return o; },
  note: (k, panel, cls) => hudPack.count(k, panel, cls),
});
function hudGuardTick(t) { if (hud() && !hudWide()) hudGuard.tick(t, Instance.GetAllPlayerControllers()); }
