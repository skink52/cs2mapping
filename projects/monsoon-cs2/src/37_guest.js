// ------------------------------------------------------------------ 37_guest: who harms the map's guest dies (CONFIG.GUEST, 09_cfg_guest.js)
// Input guest_hurt on mv_script (RunScriptInput): activator = the player's pawn (or controller), caller = the guest himself, a named prop_dynamic of the map. A script input
// carries no value: his name is the parameter. The kill has no killer: no points, no assists, no streak for anybody. The first one a player and round costs no ticket.
const guest = { round: -1, done: new Map(), die: null };      // done: name -> deaths this round (by name: leaving and joining again does not make it free once more)
function guestWords(e) {
  const C = CONFIG.GUEST, n = e.GetEntityName(), w = n.startsWith(C.WORDS), t = (w ? n.slice(C.WORDS.length) : n).replace(/_/g, " ").replace(/[\u0000-\u001f\u007f-\u009f\u2028\u2029]/g, "").trim().slice(0, C.TEXT_MAX);
  return w && t ? t : "hurt " + (t ? t[0].toUpperCase() + t.slice(1) : "a guest") + ".";
}
// the guest himself: a valid prop of the map with a name that is not one of our own (a player's ent_fire would come with the player as caller)
function guestCaller(e) {
  const C = CONFIG.GUEST, c = live(e); if (!c) return null;
  try { const n = c.GetEntityName(); return c.GetClassName() === C.CLASS && n && !n.startsWith(C.NOT) ? c : null; } catch (err) { return null; }
}
function guestHurt(data) {
  const C = CONFIG.GUEST; if (!C || !C.ON) return "";
  TNOW = now();
  const no = (why) => { stats.guestNo = (stats.guestNo || 0) + 1; if (stats.guestNo <= 5) log("guest_hurt: nothing done: " + why); return why; };
  const by = guestCaller(data && data.caller); if (!by) return no("not from a guest of this map");
  const pawn = toPawn(data.activator); let up = false; try { up = !!pawn && pawn.IsAlive(); } catch (e) {}
  if (!up) return no("no living player");
  const s = slotOfPawn(pawn), hs = botTaken.get(s), p = players.get(hs === undefined ? s : hs);      // (a human who plays a bot: he did it, not the bot)
  if (!p || !p.deployed || (p.team !== T && p.team !== CT)) return no("he is not in the field");
  let warm = false; try { warm = GameRules.IsWarmupPeriod(); } catch (e) {}
  const fight = !warm && !game.over && game.phase === "battle";      // (else he dies all the same, with the line, and no ticket is touched: spared here, the guest's own script would kill him a moment later)
  if (p.guestLife === p.deployedAt && p.guestPawn === pawn) return "";      // (once a life: a second hit before his death has arrived)
  let a, b; try { a = pawn.GetAbsOrigin(); b = by.GetAbsOrigin(); } catch (e) {}
  if (!finiteV(a) || !finiteV(b) || dist3(a, b) > C.REACH) return no("he is not near him");
  p.guestLife = p.deployedAt; p.guestPawn = pawn;
  if (guest.round !== game.round) { guest.round = game.round; guest.done.clear(); }
  const name = nameOf(p.slot), n = guest.done.get(name) || 0;
  guest.die = { s, slot: p.slot, free: !fight || n < C.FREE, until: TNOW + 1 };
  p.dmgBy.clear(); p.lastHit = null;                              // nobody's half kill
  scriptKill(pawn, undefined, "guest");
  let dead = true; try { dead = !pawn.IsAlive(); } catch (e) {}
  if (!dead) { guest.die = null; p.guestLife = -1; return no("he did not die"); }
  if (fight) guest.done.set(name, n + 1);
  stats.guestKills = (stats.guestKills || 0) + 1;
  feed(0, name.slice(0, C.NAME_MAX) + " " + guestWords(by), "", true);
  return "";
}
// OnPlayerKill (90_main): is this the death guestHurt has just dealt? { free: it costs no ticket }
function guestDied(slot) {
  const d = guest.die; if (!d || (slot !== d.s && slot !== d.slot)) return null;
  guest.die = null; return TNOW <= d.until ? d : null;
}
Instance.OnScriptInput("guest_hurt", (data) => { try { guestHurt(data); } catch (e) { logErr("guest_hurt", e); } });
