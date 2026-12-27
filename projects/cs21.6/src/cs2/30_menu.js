// ---------------------------------------------------------------- menus: the 1.6 buy menu and class menu
// One menu box with ten rows (Buttons cs_mb0..cs_mb9). Each row shows "<key> <name>" and a price; hovering a row shows
// its picture and the 1.6 weapon information on the right (CSS :hover, no script needed). The script fills the rows for
// the page the player is on. Clicking needs CS2's cursor mode (SetInputCaptureEnabled); without it (CONFIG.MENU_MOUSE
// false) the rows are picked with W / S and E, and R goes back.

const MENU_ROWS = 10;
const HUD_TEXT = typeof HUD_JSON === 'object' && HUD_JSON ? HUD_JSON : { items: {}, cats: {}, classes: {}, titles: {} };
function itemLabel(id) {
  const t = HUD_TEXT.items[id];
  if (t && t.label) return t.label;
  if (WEAPONS[id]) return WEAPONS[id].name.toUpperCase();
  if (EQUIP[id]) return EQUIP[id].name.toUpperCase();
  return id.toUpperCase();
}
function itemInfo(id) { const t = HUD_TEXT.items[id]; return t && t.info ? t.info : ''; }
function itemPrice(id) {
  if (WEAPONS[id]) return WEAPONS[id].price;
  if (EQUIP[id]) return EQUIP[id].price;
  return 0;
}
const CAT_LABEL = { pistol: 'HANDGUN', shotgun: 'SHOTGUN', smg: 'SUB-MACHINE GUN', rifle: 'RIFLE', mg: 'MACHINE GUN',
  ammo1: 'PRIMARY AMMO', ammo2: 'SECONDARY AMMO', equip: 'EQUIPMENT' };
function catLabel(id) { return (HUD_TEXT.cats && HUD_TEXT.cats[id]) || CAT_LABEL[id] || id.toUpperCase(); }
function title(key, fallback) { return (HUD_TEXT.titles && HUD_TEXT.titles[key]) || fallback; }

// ---------------------------------------------------------------- pages
function catItems(cat, team) {
  const c = BUY_MENU.find((x) => x.id === cat);
  if (!c) return [];
  const list = c.items || (team === TEAM_T ? c.itemsT : c.itemsCT) || [];
  return list.filter((id) => {
    const w = WEAPONS[id] || EQUIP[id];
    return !w || !w.team || w.team === team;
  });
}

function buildPage(rec) {
  const m = rec.menu;
  const rows = [];
  const cancel = { key: '0', text: title('cancel', 'CANCEL'), act: () => closeMenu(rec) };
  if (m.kind === 'class') {
    m.title = title('class_' + rec.team, rec.team === TEAM_T ? 'Select Your Appearance (Terrorist)' : 'Select Your Appearance (Counter-Terrorist)');
    CLASSES[rec.team].forEach((c, i) => {
      const t = HUD_TEXT.classes[c.id] || {};
      rows.push({ key: String(i + 1), text: (t.label || c.name).toUpperCase(), pic: 'pic_' + c.id, info: t.info || '', act: () => chooseClass(rec, c.id) });
    });
    rows.push({ key: '5', text: title('auto', 'AUTO-SELECT'), pic: rec.team === TEAM_T ? 'pic_t_random' : 'pic_ct_random', info: '', act: () => chooseClass(rec, null) });
  } else if (m.page === 'main') {
    m.title = title('buy', 'Buy Menu');
    BUY_MENU.forEach((c, i) => {
      if (c.action) rows.push({ key: String(i + 1), text: catLabel(c.id), act: () => { buy(rec, c.action); closeMenu(rec); } });
      else rows.push({ key: String(i + 1), text: catLabel(c.id), act: () => menuPage(rec, c.id) });
    });
    if (rec.lastBuys.length) rows.push({ key: 'R', text: title('rebuy', 'RE-BUY PREVIOUS'), act: () => { rebuy(rec); closeMenu(rec); } });
    rows.push(cancel);
  } else {
    m.title = catLabel(m.page);
    catItems(m.page, rec.team).forEach((id, i) => {
      const unavailable = !!(EQUIP[id] && EQUIP[id].unavailable);
      rows.push({ key: String(i + 1), text: itemLabel(id), price: unavailable ? '' : '$' + itemPrice(id), pic: 'pic_' + (unavailable ? 'not_available' : id),
        info: itemInfo(id), item: id, disabled: unavailable, act: () => { if (buy(rec, id)) closeMenu(rec); } });
    });
    rows.push(cancel);
  }
  m.rows = rows.slice(0, MENU_ROWS);
  if (m.sel >= m.rows.length) m.sel = 0;
}

function openMenu(rec, kind, page) {
  if (rec.menu && rec.menu.kind === kind && kind === 'buy' && rec.menu.page === (page || 'main')) return;
  if (rec.menu && rec.menu.kind === 'class' && kind !== 'class') closeMenu(rec);     // no pick yet: a random model goes on
  rec.menu = { kind, page: page || 'main', sel: 0, opened: now(), rows: [], title: '', team: rec.team };
  buildPage(rec);
  if (!menuBook(rec)) {
    // the layout is full (many players with a menu open at once): no half a menu with the cursor over it
    if (kind === 'class') { chooseClass(rec, null); return; }       // (as AUTO-SELECT)
    rec.menu = null; setCapture(rec, false);      // (a page of the menu may have been open, with the cursor)
    noRoom(rec);
    return;
  }
}      // (the cursor comes with the whole page: drawMenu)
function noRoom(rec) { message(rec, 'No room for the buy menu right now. In chat: !ak47  !m4a1  !vesthelm  !primammo  !rebuy', 6, true); }
// another page of the open menu; without room for it the player keeps the one he sees
function menuPage(rec, page) {
  const m = rec.menu, old = { page: m.page, sel: m.sel, rows: m.rows, title: m.title, drawn: m.drawn };
  m.page = page; m.sel = 0; m.drawn = false; buildPage(rec);
  if (menuBook(rec)) return;
  Object.assign(m, old); noRoom(rec);
}
// Room for this page's title, lines and prices, booked before the first of them goes out (drawMenu gives the booking back when all are there): several players open a menu in the same tick,
// and half a menu can be clicked. Pictures and descriptions are left out when it gets tight
function menuBook(rec) {
  if (!hud()) return true;                        // (no layout at all: as before)
  let need = 40 + hudBytes(rec.menu.title);       // the root's classes, title and foot
  for (const row of rec.menu.rows) need += 22 + hudBytes(row.key + '  ' + row.text) + hudBytes(row.price || '');
  return hudPack.book(rec.slot, need, 1);
}
function closeMenu(rec) {
  if (!rec.menu) return;
  const wasClass = rec.menu.kind === 'class';
  if (wasClass) classFallback(rec);
  rec.menu = null; hudPack.unbook(rec.slot);
  setCapture(rec, false);
  if (!wasClass) return;
  if (rec.helpPending) { rec.helpPending = false; message(rec, CONFIG.HELP_LINE, 8); }
  const pawn = pawnOf(rec.slot);
  if (pawn && rec.alive) applyModel(rec, pawn);
}
// the class menu went away without a pick (the buy key opened the buy menu over it, !close, death...): a random model of the team it
// was opened for (skink52, 6 Dec 2026: "if you press F through the skin menu, it doesn't apply any skin")
function classFallback(rec) {
  const m = rec.menu;
  if (!m || m.kind !== 'class' || m.team !== rec.team) return;     // a team change closes it: the new team gets its own menu
  if (rec.cls && rec.clsTeam === rec.team) return;
  const list = CLASSES[rec.team];
  if (!list) return;
  rec.cls = pick(list).id;
  rec.clsTeam = rec.team;
}
function setCapture(rec, on) {
  if (!CONFIG.MENU_MOUSE) on = false;
  if (rec.capture === on) return;
  if (!hud()) return;
  guard('capture', () => hudPack.entOf(rec.slot).SetInputCaptureEnabled(rec.slot, on));
  rec.capture = on;
}

function menuClick(rec, buttonId) {
  const m = rec.menu;
  if (!m) return;
  const i = /^cs_mb(\d)$/.exec(buttonId);
  if (!i) return;
  const row = m.rows[+i[1]];
  if (!row || row.disabled || !m.drawn) return;         // (drawn: every line of this page is on his screen)
  if (now() - m.opened < 0.15) return;          // the click that opened it (cursor mode) is not a pick
  guard('menu', row.act);
}

// keyboard picking (no cursor mode): W / S move, E picks, R goes back a page, on the first one it closes the menu
function menuKeys(rec, pawn) {
  const m = rec.menu;
  if (!m || rec.capture || !m.drawn) return;
  if (pawn.WasInputJustPressed(CSInputs.FORWARD)) m.sel = (m.sel + m.rows.length - 1) % m.rows.length;
  else if (pawn.WasInputJustPressed(CSInputs.BACK)) m.sel = (m.sel + 1) % m.rows.length;
  else if (pawn.WasInputJustPressed(CSInputs.USE)) { const row = m.rows[m.sel]; if (row && !row.disabled) guard('menu', row.act); }
  else if (pawn.WasInputJustPressed(CSInputs.RELOAD)) {
    if (m.kind === 'buy' && m.page !== 'main') menuPage(rec, 'main'); else if (m.kind === 'buy') closeMenu(rec); else chooseClass(rec, null);      // (the class menu: as AUTO-SELECT)
  }
}

function drawMenu(rec) {
  const s = rec.slot, m = rec.menu;
  hudFlag(s, 'cs_root', 'stMenu', !!m, HUDPACK_MUST);
  hudFlag(s, 'cs_root', 'stKeys', !!m && !CONFIG.MENU_MOUSE, HUDPACK_MUST);
  hudFlag(s, 'cs_root', 'stClass', !!m && m.kind === 'class', HUDPACK_MUST);
  if (!m) { if (rec.menuDrawn) clearMenu(rec); return; }
  rec.menuDrawn = true;
  let all = hudVar(s, 'cs_mtitle', m.title, HUDPACK_MUST);
  if (!hudVar(s, 'cs_mfoot', m.kind === 'buy' ? '$' + rec.money : '', HUDPACK_MUST)) all = false;
  for (let i = 0; i < MENU_ROWS; i++) {
    const row = m.rows[i];
    const b = 'cs_mb' + i;
    if (!hudFlag(s, b, 'on', !!row, HUDPACK_MUST)) all = false;
    if (!row) { menuRowClear(s, i); continue; }
    const cantAfford = !!row.item && itemPrice(row.item) > rec.money;
    hudFlag(s, b, 'dis', !!row.disabled || cantAfford, HUD_LEVEL.DIS);
    hudFlag(s, b, 'sel', !CONFIG.MENU_MOUSE && i === m.sel);
    if (!hudVar(s, 'cs_ml' + i, row.key + '  ' + row.text, HUDPACK_MUST)) all = false;
    if (!hudVar(s, 'cs_mp' + i, row.price || '', HUDPACK_MUST)) all = false;
    hudCls(s, 'cs_mpic' + i, 'p', row.pic || null, HUD_LEVEL.PIC);
    hudVar(s, 'cs_mi' + i, row.info || '', HUD_LEVEL.INFO);
  }
  if (all) { m.drawn = true; hudPack.unbook(s); setCapture(rec, true); }      // (every line is there: now it may take the cursor and be clicked)
}
// a line's texts and picture off (true: nothing of it is left)
function menuRowClear(s, i) {
  let ok = true;
  for (const p of ['cs_ml', 'cs_mp', 'cs_mi']) if (!hudVar(s, p + i, '')) ok = false;
  return hudCls(s, 'cs_mpic' + i, 'p', null) && ok;
}
// a closed menu keeps no text: the layout has to hold every letter of it for this player (27 Dec 2026: that alone filled it with 10 to 20 people)
function clearMenu(rec) {
  let ok = hudVar(rec.slot, 'cs_mtitle', '') && hudVar(rec.slot, 'cs_mfoot', '');
  for (let i = 0; i < MENU_ROWS; i++) if (!menuRowClear(rec.slot, i)) ok = false;
  if (ok) rec.menuDrawn = false;                  // (the tick's budget can cut it short: then again in the next)
}

// ---------------------------------------------------------------- the class menu (player models)
function chooseClass(rec, id) {
  const list = CLASSES[rec.team];
  if (!list) { closeMenu(rec); return; }
  rec.cls = id || pick(list).id;
  rec.clsTeam = rec.team;
  if (rec.menu && rec.menu.kind === 'class') { closeMenu(rec); return; }     // puts the model on
  if (rec.helpPending) { rec.helpPending = false; message(rec, CONFIG.HELP_LINE, 8); }
  const pawn = pawnOf(rec.slot);
  if (pawn && rec.alive) applyModel(rec, pawn);
}
function applyModel(rec, pawn) {
  if (!CONFIG.SET_MODELS || !rec.cls || rec.clsTeam !== rec.team) return;
  let mdl = CLASS_MODELS[rec.cls];
  if (!mdl) return;
  // 1.6: the bomb carrier wears the bomb pack, a CT with a defuse kit wears the kit (a second copy of the model)
  rec.packShown = packWanted(rec);
  if (rec.packShown) mdl = mdl.replace('.vmdl', '_pack.vmdl');
  guard('model', () => pawn.SetModel(mdl));
}
function packWanted(rec) {
  if (!CONFIG.MODELS_16 || !CONFIG.PACKS_16 || !rec.alive) return false;
  return rec.team === TEAM_T ? rec.hasC4 : rec.team === TEAM_CT ? rec.hasDefuser : false;
}
