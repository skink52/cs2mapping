// ---------------------------------------------------------------- car colours a server's shop unlocks
// Every colour (!shade) is open to everyone until a server plugin locks them: RunScriptInput "colour_lock" on spr_script. From then
// on a player has their side's first colour only, plus the ones the plugin says they own. The script has no SteamID and keeps
// nothing: the plugin stores what each player owns and wears, and sends it again on every map (so it carries across the three
// racers). Full contract: docs/SHOP_COLOURS.md. Nothing here may be renamed: server plugins depend on it.
//   plugin -> script, RunScriptInput on spr_script:
//     colour_lock / colour_free              (no activator) lock the colours / open them to everyone again
//     colour_reset                           (activator: the player's pawn) start of a full update: owns nothing, wears the first colours
//     colour_own_<id>, colour_own_all        (pawn) owns this colour / every colour
//     colour_wear_<id>                       (pawn) drives it on that colour's side (owns it too, if the plugin hadn't said so)
//   script -> plugin, server console lines (echo, because a dedicated server drops anything else a Workshop map sends):
//     echo sprcolour -1 hello <protocol> <version> <theme>     the script has loaded (a plugin answers colour_lock)
//     echo sprcolour <slot> want             send this player's colours (repeated until colour_reset arrives)
//     echo sprcolour <slot> wear <id>        the player picked a colour they own with !shade: remember it
//     echo sprcolour <slot> locked <id>      the player asked for one they don't own (open the shop, say the price ...)
const COLOUR_PROTOCOL = 1;
const COLOUR_SIDES = ['t', 'ct'];
const COLOUR_ID = new Map();      // id (the skin's name) -> { side, k }
for (const side of COLOUR_SIDES) SHADES[side].forEach((sh, k) => COLOUR_ID.set(sh.skin, { side, k }));
let coloursLocked = false;

function colourEcho(slot, rest) { guard('sprcolour', () => Instance.ServerCommand('echo sprcolour ' + Math.floor(slot) + ' ' + rest)); }
function colourHello() { colourEcho(-1, 'hello ' + COLOUR_PROTOCOL + ' ' + VERSION + ' ' + GAME_THEME); }

const sideOf = (pe) => (pe.csTeam === 3 ? 'ct' : 't');
// may this player drive colour k of a side? (the first of each side is everyone's)
function colourOwned(pe, side, k) { return !coloursLocked || k === 0 || !!(pe.colOwn && pe.colOwn.has(SHADES[side][k].skin)); }
// the car takes its driver's colour for the side it races for
function colourApply(pe) {
  for (const side of COLOUR_SIDES) if (!SHADES[side][pe.shades[side]] || !colourOwned(pe, side, pe.shades[side])) pe.shades[side] = 0;
  if (pe.car) pe.car.shade = pe.shades[pe.car.team === 1 ? 'ct' : 't'];
}

function coloursLock(on) {
  if (coloursLocked !== on) {
    coloursLocked = on;
    log(on ? 'car colours: locked, a server plugin says who owns which' : 'car colours: open to everyone');
    if (on) for (const pe of rm.people.values()) { pe.colOwn = new Set(); pe.colSynced = false; colourApply(pe); }
  }
  // asked again after every lock, so a reloaded plugin (or a purchase made elsewhere) is picked up
  if (on) for (const pe of rm.people.values()) { pe.colAsk = true; pe.colAsks = 0; pe.colAskAt = 0; }
}

// once a second (scanPeople): ask the plugin for everyone it hasn't answered about. Only with a pawn: the answer names the player by it
function coloursAsk(now) {
  if (!coloursLocked) return;
  for (const pe of rm.people.values()) {
    if (pe.bot || (pe.colSynced && !pe.colAsk) || now < (pe.colAskAt || 0) || !pawnOf(pe.slot)) continue;
    pe.colAsks = (pe.colAsks || 0) + 1;
    pe.colAskAt = now + (pe.colAsks <= 12 ? 5 : 60);
    colourEcho(pe.slot, 'want');
  }
}

// the player an input is about (its activator, a pawn or a controller), or undefined
function colourPerson(ev, what) {
  const slot = slotOfEntity(ev && ev.activator);
  if (slot === undefined) { warnOnce('colour:noact', what + ' needs the pawn of the player as its activator'); return undefined; }
  const c = controllerOf(slot);
  let pe = rm.person(slot);
  // the slot changed hands since the last scan: never give one player another's colours
  if (c && (!pe || pe.name !== c.GetPlayerName() || pe.bot !== c.IsBot())) { scanPeople(true); pe = rm.person(slot); }
  if (!pe || pe.bot) return undefined;
  if (!pe.colOwn) pe.colOwn = new Set();
  return pe;
}

// !shade / !color / !colour: cycles your colour (reds on T, blues on CT) through the ones you have; 1-6 or a name picks one
function colourChat(pe, arg) {
  const slot = pe.slot, side = sideOf(pe), list = SHADES[side];
  const n = parseInt(arg, 10);
  let k = pe.shades[side];
  if (coloursLocked && !pe.colSynced) { bottom(slot, 'YOUR COLOURS ARE LOADING - TRY AGAIN', 3); return; }
  if (!arg) {
    const from = k;
    do k = (k + 1) % list.length; while (k !== from && !colourOwned(pe, side, k));
    if (k === from) { bottom(slot, 'NO OTHER COLOUR YET - SEE THE SHOP', 4); return; }
  } else if (n >= 1 && n <= list.length) k = n - 1;
  else { const f = list.findIndex((sh) => sh.name.toLowerCase().startsWith(arg)); if (f >= 0) k = f; else { bottom(slot, '!SHADE 1-' + list.length + ': ' + list.map((sh) => sh.name).join(' ').slice(0, 26), 5); return; } }
  if (!colourOwned(pe, side, k)) {
    bottom(slot, list[k].name + ' IS LOCKED - SEE THE SHOP', 4);
    colourEcho(slot, 'locked ' + list[k].skin);
    return;
  }
  if (coloursLocked) pe.shades[side] = k; else for (const s of COLOUR_SIDES) pe.shades[s] = k;
  colourApply(pe);                                // the car changes colour straight away
  if (coloursLocked) {
    bottom(slot, 'SHADE: ' + list[k].name + '  (' + list.filter((sh, i) => colourOwned(pe, side, i)).length + ' OF ' + list.length + ' UNLOCKED)', 3);
    colourEcho(slot, 'wear ' + list[k].skin);
  } else bottom(slot, 'SHADE: ' + list[k].name + ' (' + (k + 1) + '/' + list.length + ')  !SHADE 1-' + list.length, 3);
}

function colourInput(name, fn) { Instance.OnScriptInput(name, (ev) => guard('colours', () => { if (ready) fn(ev); })); }
colourInput('colour_lock', () => coloursLock(true));
colourInput('colour_free', () => coloursLock(false));
colourInput('colour_reset', (ev) => {
  const pe = colourPerson(ev, 'colour_reset');
  if (!pe) return;
  pe.colOwn.clear(); pe.colSynced = true; pe.colAsk = false;
  if (coloursLocked) { for (const side of COLOUR_SIDES) pe.shades[side] = 0; colourApply(pe); }
});
colourInput('colour_own_all', (ev) => {
  const pe = colourPerson(ev, 'colour_own_all');
  if (pe) for (const id of COLOUR_ID.keys()) pe.colOwn.add(id);
});
for (const [id, at] of COLOUR_ID) {
  colourInput('colour_own_' + id, (ev) => { const pe = colourPerson(ev, 'colour_own_' + id); if (pe) pe.colOwn.add(id); });
  colourInput('colour_wear_' + id, (ev) => {
    const pe = colourPerson(ev, 'colour_wear_' + id);
    if (!pe) return;
    pe.colOwn.add(id);
    pe.shades[at.side] = at.k;
    colourApply(pe);
  });
}
