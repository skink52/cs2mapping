// ---------------------------------------------------------------- the main loop, CS2 events and chat commands

// ---- per player, every server tick (expensive reads are spread over ticks)
const weaponInfoCache = new WeakMap();
function weaponInfo(rec, w) {
  if (!w) return null;
  let info = weaponInfoCache.get(w);
  if (!info) {
    const id = weaponId(w);
    let type = CSWeaponType.UNKNOWN;
    try { type = w.GetData().GetType(); } catch (err) { /* ignore */ }
    info = { id, type, ammo: id && WEAPONS[id] ? WEAPONS[id].ammo || null : null, shown: { clip: 0, reserve: 0, ammo: null } };
    weaponInfoCache.set(w, info);
  }
  const t = info.type;
  if (t === CSWeaponType.KNIFE || t === CSWeaponType.C4 || t === CSWeaponType.TASER || t === CSWeaponType.EQUIPMENT || t === CSWeaponType.STACKABLEITEM) return null;
  const sh = info.shown;
  if (t === CSWeaponType.GRENADE) { sh.clip = -1; sh.reserve = info.id === 'flashbang' ? Math.max(1, rec.flashes) : 1; sh.ammo = info.id; return sh; }
  sh.clip = w.GetClipAmmo(); sh.reserve = getSpare(w); sh.ammo = info.ammo;
  return sh;
}

function sampleFast(rec, pawn, t) {
  const hp = pawn.GetHealth();
  if (hp !== rec.health) { rec.hpHot = t + 0.8; rec.health = hp; }
  const ap = pawn.GetArmor();
  if (ap !== rec.armor) { rec.apHot = t + 0.8; rec.armor = ap; }
  rec.weapon = weaponInfo(rec, pawn.GetActiveWeapon());
}
function sampleMoney(rec, c) {
  const m = c.GetMoneySpendableNow();
  if (!rec.moneyKnown) { rec.money = m; rec.moneyKnown = true; }
  else if (m !== rec.money) { showDelta(rec, m - rec.money); rec.money = m; }
}
function sampleSlow(rec, pawn, c) {
  sampleMoney(rec, c);
  const p = pawn.GetAbsOrigin();
  rec.pos = p;
  rec.hasC4 = rec.team === TEAM_T && !!pawn.GetC4();
  rec.hasDefuser = rec.team === TEAM_CT && pawn.HasDefuser();
  rec.helmet = pawn.HasHelmet();
  rec.inBuy = !!rec.map && inBuyZone(rec.map, rec.team, p);
  rec.inSite = rec.hasC4 && !!rec.map && inBombSite(rec.map, p);
  if (!pawn.IsAlive()) { rec.alive = false; return; }
  if (rec.cls && packWanted(rec) !== !!rec.packShown) applyModel(rec, pawn);
}

function playerTick(rec, t) {
  const s = rec.slot;
  const phase = (tickNo + s) & 7;
  let c;
  if (phase === 0 || phase === 4) {
    c = controllerOf(s);
    if (!c || !c.IsConnected()) { dropPlayer(s); return; }
    const team = c.GetTeamNumber();
    if (team !== rec.team) { rec.team = team; rec.alive = false; rec.map = null; closeMenu(rec); }
  }
  let pawn = rec.alive ? live(rec.pawn) : undefined;
  if (rec.alive && !pawn) rec.alive = false;
  // alive but not known as alive (a missed reset): pick them up
  if (!rec.alive && phase === 0 && c && (rec.team === TEAM_T || rec.team === TEAM_CT)) {
    const p = live(c.GetPlayerPawn());
    if (p && p.IsAlive()) { adoptPawn(rec, p); pawn = p; }
  }
  if (pawn) {
    if (CONFIG.FALL_DAMAGE_16) rec.vz = pawn.GetAbsVelocity().z;
    // spawn: put back on the map's spawn if CS2 moved the player after the reset
    if (rec.placeUntil) {
      if (t < rec.placeUntil) {
        const p = pawn.GetAbsOrigin(), sp = rec.placePos;
        if (sp && (Math.abs(p.x - sp[0]) > 32 || Math.abs(p.y - sp[1]) > 32 || Math.abs(p.z - sp[2]) > 48)) place(rec, pawn);
        rec.pos = p;
      } else rec.placeUntil = 0;
    }
    if (rec.spawnFixAt && t >= rec.spawnFixAt) guard('spawnfix', () => spawnFix(rec, pawn));
    if (rec.botBuyAt && t >= rec.botBuyAt) guard('botbuy', () => botBuy(rec));
    if (rec.ammoFix.length) guard('ammofix', () => fixAmmo(rec, pawn));
    if ((phase & 1) === 0) sampleFast(rec, pawn, t);
    if (phase === 0) sampleSlow(rec, pawn, c);
    playerInput(rec, pawn, t);
  } else if (phase === 0 && c) sampleMoney(rec, c);
  // menus close themselves: the buy menu when buying is over, the class menu after a while (auto-select)
  if (rec.menu) {
    if (rec.menu.kind === 'buy' && canBuyNow(rec) !== null) closeMenu(rec);
    else if (rec.menu.kind === 'class' && t - rec.menu.opened > CONFIG.CLASS_MENU_SECONDS) chooseClass(rec, null);
  }
  drawHud(rec, t);
}

// is there something his E is for? Then it opens no menu
const USE_SOLID = new Set(['func_door', 'func_door_rotating', 'prop_door_rotating', 'func_button', 'func_rot_button', 'momentary_rot_button', 'prop_button']);
const GROUND_GUNS = [...new Set(['weapon_c4', 'weapon_m4a1', 'weapon_hkp2000', ...Object.keys(BY_CLASS), ...Object.values(WEAPONS).map((w) => w.cls)])];
function useTaken(rec, pawn) {
  const c = controllerOf(rec.slot); if (c && c.IsBot()) return true;      // (bots buy by themselves; their E is always for something)
  const eye = pawn.GetEyePosition(), feet = pawn.GetAbsOrigin(), R = CONFIG.USE_REACH;
  if (rec.team === TEAM_CT) {
    if (pawn.GetDefuseTarget()) return true;
    for (const c4 of Entities.FindByClass('planted_c4')) if (live(c4) && dist3(c4.GetAbsOrigin(), feet) < R + 32) return true;
  } else if (pawn.GetC4() && rec.map && inBombSite(rec.map, feet)) return true;
  const a = pawn.GetEyeAngles(), y = a.yaw * Math.PI / 180, p = a.pitch * Math.PI / 180, dir = { x: Math.cos(p) * Math.cos(y), y: Math.cos(p) * Math.sin(y), z: -Math.sin(p) };
  const hit = Instance.TraceLine({ start: eye, end: { x: eye.x + dir.x * R, y: eye.y + dir.y * R, z: eye.z + dir.z * R }, ignoreEntity: pawn, ignorePlayers: true });
  if (hit && hit.didHit && hit.hitEntity && USE_SOLID.has(hit.hitEntity.GetClassName())) return true;
  // a gun on the ground: no trace meets it for sure, so by its place: in reach, and within 30 units of where he looks
  for (const cls of GROUND_GUNS) for (const w of Entities.FindByClass(cls)) {
    if (!live(w) || w.GetOwner()) continue;
    const o = w.GetAbsOrigin(), d = { x: o.x - eye.x, y: o.y - eye.y, z: o.z - eye.z }, along = d.x * dir.x + d.y * dir.y + d.z * dir.z;
    if (along > 0 && along < R + 16 && Math.hypot(d.x - dir.x * along, d.y - dir.y * along, d.z - dir.z * along) < 30) return true;
  }
  return false;
}

// the buy key: E (use) in a buy zone opens and closes the 1.6 buy menu
function playerInput(rec, pawn, t) {
  if (rec.menu) menuKeys(rec, pawn);
  // (only read the keys while the player could buy: in a buy zone, in the buy time)
  if (!(rec.menu && rec.menu.kind === 'buy') && (!rec.inBuy || canBuyNow(rec) !== null)) { rec.cs2Buy = false; return; }
  let press = false;
  // (only the moment he presses it: a held E does nothing more. In a menu without the cursor E picks the line: menuKeys)
  if (CONFIG.BUY_KEY_USE && pawn.WasInputJustPressed(CSInputs.USE) && !(rec.menu && !CONFIG.MENU_MOUSE) && ((rec.menu && rec.menu.kind === 'buy') || !guard('usetaken', () => useTaken(rec, pawn)))) press = true;
  if (CONFIG.BUY_KEY_INSPECT && pawn.WasInputJustPressed(CSInputs.LOOK_AT_WEAPON)) press = true;
  if (CONFIG.BUY_KEY_CS2 && ((tickNo + rec.slot) & 3) === 0) {
    const open = !!guard('buymenu', () => pawn.IsBuyMenuOpen());
    if (open && !rec.cs2Buy) press = true;
    rec.cs2Buy = open;
  }
  if (!press) return;
  if (rec.menu && rec.menu.kind === 'buy') { closeMenu(rec); return; }
  const why = canBuyNow(rec);
  if (why === null) openMenu(rec, 'buy');
  else if (why) message(rec, why, 3);
}

function dropPlayer(slot) {
  const rec = recs.get(slot);
  if (rec && rec.capture) setCapture(rec, false);
  recs.delete(slot);
  hudCache.delete(slot);
  hudPack.free(slot);
  knifeSwings.delete(slot);
  pendingPay.delete(slot);
}

// ---- the think loop: every server tick
let lastTiming = 0, timeSum = 0, timeMax = 0, timeN = 0;
function think() {
  const t0 = Date.now();
  inThink = true;
  tickTime = Instance.GetGameTime();
  if (cvarsAt && tickTime >= cvarsAt) { cvarsAt = 0; mapCvars(); }
  tickNo++;
  hudBudget = CONFIG.HUD_BUDGET;
  soundsThisTick = 0;
  try {
    guard('sounds', flushSounds);
    guard('round', () => roundThink(tickTime));
    for (const rec of [...recs.values()]) guard('player', () => playerTick(rec, tickTime));
    guard('hudguard', () => hudGuardTick(tickTime));
    guard('say', flushSays);
  } finally { inThink = false; }
  Instance.SetNextThink(Instance.GetGameTime());
  // script time per tick, in the console once a minute
  const dt = Date.now() - t0;
  timeSum += dt; timeN++; if (dt > timeMax) timeMax = dt;
  if (tickTime - lastTiming > 60) {
    if (CONFIG.TIMING) log(`script time: avg ${(timeSum / Math.max(1, timeN)).toFixed(2)} ms, max ${timeMax} ms per tick, ${recs.size} players`);
    lastTiming = tickTime; timeSum = 0; timeMax = 0; timeN = 0;
  }
}

// ---- chat commands (start with !)
const HELP = [
  'CS 1.6: E in a buy zone = buy menu (or !buy, !ak47, !m4a1, !vesthelm, !rebuy)',
  ...(MAPS.length > 1 ? [MAPS.map((m) => '!' + m.key).join(' ') + (MAPS[0].arena ? ' = which arena you want' : ' = which map you want') + '   !maps = who plays where'] : []),
  '!class = player model',
].join('\n');

// words that belong to the server (skink52, 27 Dec 2026: the server has its own !shop; its plugin has !skin, !model and !smoke too): the map never answers them, and no help names them.
// The map's own: !buy or E, !class for the player model, !sgren or !smokegrenade for the grenade (after !buy every name still works: !buy smoke).
const SERVER_WORDS = new Set(['shop', 'skin', 'skins', 'model', 'models', 'smoke', 'knife', 'knives']);
const MAP_WORDS = new Set(['map', 'maps', ...MAPS.map((m) => m.key), ...MAPS.map((m) => 'de_' + m.key)]);      // (nothing to choose with one map: those words are the server's too)
function onChat(ev) {
  const c = ev.player;
  if (!c) return;
  runCommand(c.GetPlayerSlot(), String(ev.text || '').trim());
}
// "!buy ak47". The line reaches the map through OnPlayerChat. (Tips and help name only ! commands: a CounterStrikeSharp server hides
// every "/" line from the map. The SlimeMG plugin may still pass one on as RunScriptInput cs16_cmd_buy_ak47 on cs16_script, the
// player's pawn as the activator: CMD_INPUTS below; slime-mg-gm docs/map-integration.md.)
function runCommand(s, text) {
  const rec = recOf(s);
  if (!rec) return;
  if (!text.startsWith('!')) return;
  const parts = text.slice(1).toLowerCase().split(/\s+/);
  const cmd = parts[0], arg = parts[1] || '';
  dlog(`chat command from slot ${s}: ${text}`);
  if (MAPS.length === 1 && MAP_WORDS.has(cmd)) return;
  const mapKey = (k) => { k = k.replace(/^de_/, ''); return Object.hasOwn(MAP_BY_KEY, k) ? k : null; };
  switch (cmd) {
    case 'buy': case 'b':
      if (arg) { if (!buyByName(rec, arg)) message(rec, 'Unknown item: ' + arg, 3); return; }
      { const why = canBuyNow(rec); if (why === null) openMenu(rec, 'buy'); else message(rec, why || 'You are not in a buy zone', 3); }
      return;
    case 'rebuy': rebuy(rec); return;
    case 'class':
      if (rec.team === TEAM_T || rec.team === TEAM_CT) openMenu(rec, 'class');
      return;
    case 'close': closeMenu(rec); return;
    case 'help': case 'cs16': case 'commands': message(rec, HELP, 10); return;
    case 'hud':
      rec.hudMode = ['raised', 'classic', 'off'].includes(arg) ? arg : rec.hudMode === 'raised' ? 'classic' : rec.hudMode === 'classic' ? 'off' : 'raised';
      message(rec, 'HUD: ' + rec.hudMode, 2);
      return;
    case 'maps': {
      const lines = [...round.maps.keys()].map((k) => {
        const n = (team) => [...recs.values()].filter((r) => r.map === k && r.team === team).length;
        return `${MAP_BY_KEY[k].title}: ${n(TEAM_T)} T vs ${n(TEAM_CT)} CT`;
      });
      message(rec, (lines.join('\n') || 'No round running') + (rec.want ? `\nYou asked for ${MAP_BY_KEY[rec.want].title}` : ''), 6);
      return;
    }
    case 'map': {
      const k = mapKey(arg);
      if (k) { rec.want = k; message(rec, `You asked for ${MAP_BY_KEY[k].title}: from the next round when it runs`, 4); }
      else message(rec, 'Maps: ' + MAPS.map((m) => m.key).join(', '), 4);
      return;
    }
  }
  if (SERVER_WORDS.has(cmd)) return;
  const k = mapKey(cmd);
  if (k) { rec.want = k; message(rec, `You asked for ${MAP_BY_KEY[k].title}: from the next round when it runs`, 4); return; }
  buyByName(rec, cmd);
}

// ---- events
// Tells the server's plugin which build this is (it sells the gun skins only on builds that have them): exactly "cs16 hello <version>", at the map's start and at every round start, because the
// plugin may not listen yet when the script starts; it ignores repeats and answers nothing. Through echo, because a dedicated server drops commands of a Workshop map that are not on Valve's
// allow list. Without a plugin the line is only printed in the server's console
function hello() { guard('hello', () => Console.ServerCommand('echo cs16 hello ' + VERSION.split(' ')[0])); }
// the 1.6 round rules: at the map's start, once more 2 s later, and at a round start when something has undone them (a server's mode cfg, or a server that slept while it was empty: both put kill money back
// on, so that is the sign). Not blindly at every round: a server owner may have set his own start money since
let cvarsAt = 0;
function mapCvars(first) {
  if (CONFIG.APPLY_CVARS) {
    const extra = [
      `mp_roundtime ${(CONFIG.ROUND_TIME / 60).toFixed(2)}`, `mp_roundtime_defuse ${(CONFIG.ROUND_TIME / 60).toFixed(2)}`,
      `mp_freezetime ${CONFIG.FREEZE_TIME}`, `mp_c4timer ${CONFIG.C4_TIMER}`, `mp_startmoney ${CONFIG.START_MONEY}`,
      `mp_maxmoney ${CONFIG.MAX_MONEY}`, `mp_round_restart_delay ${CONFIG.RESTART_DELAY}`,
    ];
    if (CONFIG.JUMP_16) extra.push('sv_jump_impulse 268.33');
    if (first && CONFIG.BOT_QUOTA_MODE) extra.push('bot_quota_mode ' + CONFIG.BOT_QUOTA_MODE);
    for (const cv of CONFIG.CVARS.concat(extra)) guard('cvar', () => Console.ServerCommand(cv));
  }
}
Instance.OnActivate(() => {
  hello();
  mapCvars(true); cvarsAt = Instance.GetGameTime() + 2;
  for (const c of Instance.GetAllPlayerControllers()) {
    if (!c || !c.IsConnected()) continue;
    const rec = recOf(c.GetPlayerSlot());
    rec.team = c.GetTeamNumber();
    const p = live(c.GetPlayerPawn());
    if (p && p.IsAlive()) { rec.pawn = p; rec.alive = true; guard('name', () => p.SetEntityName(pawnName(rec.slot))); }
  }
  log(`v${VERSION} ready: ${MAPS.map((m) => m.title).join(', ')}; ${recs.size} players`);
  Instance.SetThink(think);
  Instance.SetNextThink(Instance.GetGameTime());
});
Instance.OnPlayerActivate((ev) => guard('activate', () => {
  if (!ev.player) return;      // (CS2 leaves the player out of OnPlayerConnect for a bot; never seen here)
  const s = ev.player.GetPlayerSlot();
  dropPlayer(s);               // (he has just finished loading: whatever is on this slot was somebody else's)
  const rec = recOf(s);
  hudReset(s);
  // (cursor mode left over from a previous player in this slot)
  if (hud()) guard('capture', () => hudPack.entOf(s).SetInputCaptureEnabled(s, false));
  rec.capture = false;
  rec.moneyKnown = false;
  hudGuard.soon(Instance.GetGameTime());
}));
Instance.OnPlayerDisconnect((ev) => guard('disconnect', () => dropPlayer(ev.playerSlot)));
Instance.OnPlayerReset((ev) => guard('reset', () => { hudGuard.soon(Instance.GetGameTime()); onReset(ev.player); }));      // (he may have watched somebody until now)
Instance.OnPlayerTeamChanged((ev) => guard('team', () => { hudGuard.soon(Instance.GetGameTime()); onTeamChanged(ev.player); }));
Instance.OnBeginRoundRestart(() => guard('restart', () => { needPlan = true; }));
Instance.OnRoundStart(() => guard('roundstart', () => { hello(); if (guard('cvarcheck', () => Console.GetConvarNumber('mp_playercashawards'))) mapCvars(); hudGuard.soon(Instance.GetGameTime()); onRoundStart(); }));
Instance.OnRoundEnd((ev) => guard('roundend', () => {
  // the first test should show whether CS2 read our result the way it was meant (see TESTING.md)
  const want = round.endRes;
  if (want && round.ended && round.endSent) {
    const ok = want.winner ? ev.winningTeam === want.winner : ev.winningTeam !== TEAM_T && ev.winningTeam !== TEAM_CT;
    log(`CS2 round end: team ${ev.winningTeam}, reason ${ev.reason}` + (ok ? '' : ` - WARNING: expected ${want.winner ? teamName(want.winner) : 'a draw'}`));
  }
  round.endRes = null;
  onRoundEnd();
}));
Instance.OnBombPlant((ev) => guard('plant', () => onBombPlant(ev)));
Instance.OnBombDefuse((ev) => guard('defuse', () => onBombDefuse(ev)));
Instance.OnBombExplode((ev) => guard('explode', () => onBombExplode(ev)));
Instance.OnPlayerKill((ev) => guard('kill', () => onKill(ev)));
Instance.OnModifyPlayerDamage((ev) => guard('damage', () => onModifyDamage(ev)));
Instance.OnPlayerLand((ev) => guard('land', () => onLand(ev.player)));
Instance.OnKnifeAttack((ev) => guard('knife', () => onKnifeAttack(ev)));
Instance.OnPlayerChat((ev) => guard('chat', () => onChat(ev)));
// commands passed on by the server plugin: one input per command word and per word + argument (inputs carry no text)
const CMD_INPUTS = (() => {
  const words = ['buy', 'b', 'rebuy', 'class', 'close', 'help', 'cs16', 'commands', 'hud', 'maps', 'map'];
  const out = words.map((w) => [w, '']);
  for (const m of ['raised', 'classic', 'off']) out.push(['hud', m]);
  for (const m of MAPS) { out.push([m.key, '']); out.push(['map', m.key]); }
  const items = new Set(Object.keys(BUY_ALIASES).concat(Object.keys(WEAPONS)));
  for (const it of items) if (/^[a-z0-9_]+$/.test(it) && !words.includes(it)) { if (!SERVER_WORDS.has(it)) out.push([it, '']); out.push(['buy', it]); }
  return out;
})();
for (const [w, arg] of CMD_INPUTS) {
  Instance.OnScriptInput('cs16_cmd_' + w + (arg ? '_' + arg : ''), (ev) => guard('cmd', () => {
    const s = slotOf(ev.activator);
    if (s !== undefined) runCommand(s, '!' + w + (arg ? ' ' + arg : ''));
  }));
}
Instance.OnCustomHudClicked((ev) => guard('click', () => { const rec = recs.get(ev.player.GetPlayerSlot()); if (rec) menuClick(rec, ev.buttonId); }));
Instance.OnGrenadeThrow((ev) => guard('nade', () => {
  const owner = ev.weapon ? ev.weapon.GetOwner() : undefined;
  const rec = recs.get(slotOf(owner));
  if (!rec) return;
  if (weaponId(ev.weapon) === 'flashbang') rec.flashes = Math.max(0, rec.flashes - 1);
  // 1.6: "Fire in the hole!" on the thrower's team radio
  if (CONFIG.FIRE_IN_THE_HOLE && rec.map) playToMany([...recs.values()].filter((r) => r.map === rec.map && r.team === rec.team), 'ct_fireinhole');
}));
