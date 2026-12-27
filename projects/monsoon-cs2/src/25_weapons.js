// ------------------------------------------------------------------ 25_weapons: deeds, the armory, the earned PILOT seat
// (playtest 1, finding 19; overhaul 6 S2; docs/WEAPONS.md). The round's points and the armory are the server's: with a plugin that has
// the feature `economy` (27_server.js srvEco) the map reports what a player did (`earn`: no amount), shows the armory from the server's
// balance (s1) and prices (c1), checks what only the map knows (kit limit, PILOT places, airframes), asks (`buy`) and issues the upgrade when
// the server says yes (b1). p.rq, p.unlocks and srv.costs are a display copy. Without it there is no armory: starting kits for everyone.
// Unlocks are side-neutral (the same unlock gives the other side's weapon), deaths keep them, a new round clears them. An upgrade is a
// primary (an `unlock` kit: the AK-47 / M4A4 / M4A1-S rifle, the AWP) or the PILOT class (the pilot seat). A single grenade (`nade`: smoke, fire,
// frag) is no unlock: the plugin puts it in his hands and names it in s1 for the life he bought it in, thrown or not.
// The PILOT seat a flag capture earns is the map's own (p.seatLives, grantSeat), whatever the plugin says or does not say.
const armoryHelpAt = new Map();                  // slot -> last time the !armory list went to chat

function unlockOf(word) {
  const w = String(word || "").toLowerCase().replace(/[^a-z0-9]/g, "");
  if (CONFIG.UNLOCKS[w]) return w;
  const a = CONFIG.UNLOCK_ALIAS[w]; return a && CONFIG.UNLOCKS[a] ? a : "";
}
// the word a player typed picks the rifle unlock's other kit (the US M4A1-S: CONFIG.UNLOCK_ALT_WORDS)
function unlockPick(word, id) {
  const w = String(word || "").toLowerCase().replace(/[^a-z0-9]/g, ""), U = CONFIG.UNLOCKS[id];
  if (!U || !U.kit) return "";
  return U.alt && (CONFIG.UNLOCK_ALT_WORDS || []).includes(w) ? U.alt : U.kit;
}
// the unlock that opens a kit (KITS[kit].unlock; kits without it are free)
function kitUnlockId(kit) { const K = CONFIG.KITS[kit]; return K && typeof K.unlock === "string" && CONFIG.UNLOCKS[K.unlock] ? K.unlock : ""; }
function kitOpen(p, kit) { const K = CONFIG.KITS[kit]; if (!K) return false; if (!K.unlock) return true; const id = kitUnlockId(kit); return !!id && p.unlocks.has(id); }
// he holds the upgrade: bought, or the PILOT seat of a flag capture
function ownsUpgrade(p, id) { return p.unlocks.has(id) || (id === "pilot" && p.seatLives > 0); }
function nadesBought(p) { let n = 0; for (const id of p.unlocks) if (CONFIG.UNLOCKS[id] && CONFIG.UNLOCKS[id].nade) n++; return n; }
// an upgrade carried this life (a man worth a bounty): an unlock kit in hand or a grenade he bought (the plugin's s1 about his death may be
// here before the kill event: p.nadeDied)
function carriesUpgrade(p) { return !!p && (!!(CONFIG.KITS[p.kit] && CONFIG.KITS[p.kit].unlock) || nadesBought(p) > 0 || p.nadeDied === TNOW); }

// ------------------------------------------------------------------ earning
// p did `why` (kill assist bounty capture defend heli gun fo repair resupply field): told to the plugin that keeps the points, which decides
// what it pays (base 0, no multiplier: this map has no numbers of its own). Its s1 brings the balance.
function reqEarn(p, why) {
  if (!srvHuman(p) || (p.team !== T && p.team !== CT)) return;
  srvSend(p.slot, "earn", [why, 0, 100]);
  stats.reqBy[why] = (stats.reqBy[why] || 0) + 1;
}
// (S3) a flag capture earns the PILOT seat, with or without a plugin: his for 1 + GRANT_GRACE lives of this round (reqLifeEnd). Another
// flag in the grace life: all of them again
function grantSeat(p) {
  const lives = 1 + (CONFIG.REQ.GRANT_GRACE || 0);
  if (p.bot || p.seatLives >= lives) return;
  // (S5, less HUD in play) the toast only when it opens something he could use now (a PILOT place and an airframe) and once a round; the
  // seat is his whatever (a PILOT may still steal one)
  const useful = classLocked(p, "pilot") && classFree(p, "pilot") && airframeOpen(p);
  p.seatLives = lives;
  stats.grants = stats.grants || {}; stats.grants.pilot = (stats.grants.pilot || 0) + 1;
  if (useful && p.grantToldRound !== stats.rounds) { p.grantToldRound = stats.rounds; toast(p, "PILOT EARNED   !pilot", 3); }
  log("pilot seat: " + nameOf(p.slot) + " earned it (capture)");
}
// the seat of a man who left (or of everyone, over a script reload) waits under his name for the rest of the round: his again on the same
// side. The plugin keeps what he bought; this seat only the map knows
const seatLeft = new Map();                      // name:side -> { lives, slot } (a namesake on the other side has nothing to do with it)
function seatWait(p) { if (!p.bot && p.name && p.seatLives > 0) seatLeft.set(p.name + ":" + p.team, { lives: p.seatLives, slot: p.slot }); }
function seatBack(p, team) {
  if (p.bot) return;
  const k = p.name + ":" + team, other = p.name + ":" + otherTeam(team), e = seatLeft.get(k), o = seatLeft.get(other);
  if (e) { seatLeft.delete(k); p.seatLives = e.lives; }
  if (o && o.slot === p.slot) seatLeft.delete(other);      // back in his old slot, for the other side: that seat is gone
}
// (S3) a death ends the unlocks that last one life (CONFIG.REQ.LIFE_UNLOCKS: a bought PILOT seat; the plugin does the same on its own
// death event) and takes a life off an earned seat. No seat left: the PILOT class ends too, he redeploys as INFANTRY.
function reqLifeEnd(p) {
  if (!p || p.bot) return;
  let gone = false;
  for (const id of CONFIG.REQ.LIFE_UNLOCKS || []) if (p.unlocks.delete(id)) gone = true;
  if (p.seatLives > 0) {
    p.seatLives--; gone = true;
    // (PT9 decision, 22 Dec) the earned seat survives his first death: he keeps the class and deploys as PILOT at the pad
    if (p.seatLives > 0) {
      stats.graceKept = (stats.graceKept || 0) + 1;
      if (p.cls === "pilot" || classOfKit(p.kit) === "pilot") toast(p, "PILOT: NEXT DEPLOY", 3);
      return;
    }
  }
  // (the plugin's own death event may have taken the unlock first: its s1 came before this kill event; the class still ends)
  if (!gone && !classLocked(p, p.cls)) return;
  stats.lifeEnds = (stats.lifeEnds || 0) + 1;
  p.rqDrawAt = 0;
  if (p.reqTold instanceof Set) for (const id of CONFIG.REQ.LIFE_UNLOCKS || []) p.reqTold.delete(id);
  if (dropLockedClass(p)) toast(p, "PILOT UNTIL DEATH", 3);
}
// damage taken from each enemy (OnPlayerDamage), for the assist share of a kill
function reqDamage(vp, as, dmg) {
  if (!vp || as < 0 || as === vp.slot || !(dmg > 0)) return;
  const e = vp.dmgBy.get(as);
  if (e && TNOW - e.at <= CONFIG.REQ.ASSIST_TIME) { e.d += dmg; e.at = TNOW; } else vp.dmgBy.set(as, { d: dmg, at: TNOW });
}
// a kill: the killer's deed (+ the bounty on a man carrying an upgrade), the assists. by = what killed him: { now, mark, weapon, inflictor } (srvKill)
function reqKill(vp, a, by) {
  const R = CONFIG.REQ;
  if (a) { reqEarn(a, "kill"); if (carriesUpgrade(vp)) reqEarn(a, "bounty"); srvKill(a, vp, by); }
  if (vp) {
    for (const [s, e] of vp.dmgBy) {
      if ((a && s === a.slot) || TNOW - e.at > R.ASSIST_TIME || e.d < R.ASSIST_DMG) continue;
      const q = players.get(s);
      if (q && q.team && q.team !== vp.team) { stats.assists++; reqEarn(q, "assist"); srvEvent(q, "assist"); }
    }
    vp.dmgBy.clear();
  }
}

// ------------------------------------------------------------------ spending
// the armory is open: the server keeps the points and has named its prices
function armoryOpen() { return srvEco() && !!srv.costs; }
// an upgrade's price on this server (c1), undefined = not sold here
function costOf(id) { return armoryOpen() ? srv.costs[id] : undefined; }
// what it takes to get an upgrade he does not have
function upgradeTell(p, name, id) {
  const cost = costOf(id), seat = !!CONFIG.UNLOCKS[id].cls;
  if (cost === undefined && !seat && !armoryOpen()) noArmory(p);
  // (26 Dec) the seat: first that a flag earns it, then its price
  else gateTell(p, name + (seat ? ": CAPTURE A FLAG" + (cost !== undefined ? " OR " + cost + " PTS" : "") : cost !== undefined ? ": " + cost + " POINTS" : ": NOT SOLD HERE"));      // (in chat while his HUD is off)
}
function noArmory(p) { toast(p, "NO ARMORY HERE", 3); armoryChat(p); }
// buy (or pick again) an upgrade. atRack: the player stands at a kit station (or is in the briefing room): a primary is issued now.
// pick (S2): the kit asked for when the unlock opens two (the US M4A1-S); "" = his last pick, else the unlock's own kit.
function reqBuy(p, id, pawn, atRack, pick) {
  const U = CONFIG.UNLOCKS[id];
  if (!U || (p.team !== T && p.team !== CT)) { toast(p, "NO SUCH UPGRADE", 2.5); return false; }
  if (U.nade) return nadeBuy(p, id, pawn, atRack);
  const owned = ownsUpgrade(p, id), kit = U.kit ? buyKit(p, U, pick) : "";
  if (owned) return reqIssue(p, id, pawn, atRack, owned, kit);
  if (game.over) { stats.reqDenied++; toast(p, "ROUND OVER", 2.5); return false; }      // (what he buys now is gone with the next round)
  const cost = costOf(id);
  if (cost === undefined || p.rq < cost) { stats.reqDenied++; upgradeTell(p, gunLabel(U, p.team), id); return false; }
  // (review) those of his side who have as good as got it count too: the plugin is just now selling it to them, or they are waiting to deploy with
  // it (a PILOT has no airframe before that). Two men who took the last one together, or a second apart, both paid for it
  const asked = [...players.values()].filter((q) => {
    if (q === p || q.bot || q.team !== p.team) return false;
    const b = srv.pend.get(q.slot + ":buy"); if (b && b.id === id && (!kit || b.pick === kit)) return true;
    return !q.afk && (kit ? q.kitNext === kit && q.kit !== kit : !!U.cls && q.cls === U.cls && !q.deployed);
  });
  if (kit && !kitFree(p, kit, asked)) { stats.reqDenied++; toast(p, gunLabel(U, p.team) + ": ALL ISSUED", 2.5); return false; }
  // (S2) the pilot seat: only while his side has a PILOT place free (no paying for a seat he cannot take)
  if (U.cls && !classFree(p, U.cls, asked)) { stats.reqDenied++; toast(p, gunLabel(U, p.team) + ": SEATS FULL", 2.5); return false; }
  // (S5) nor while every airframe of his side is another human PILOT's: he would have no helicopter (stealing is left to an earned seat)
  if (U.cls === "pilot" && !airframeOpen(p, asked)) { stats.reqDenied++; stats.pilotNoAirframe = (stats.pilotNoAirframe || 0) + 1; toast(p, "NO AIRFRAME FREE", 2.5); return false; }
  // (21 Dec) and only where the PILOT class may be taken (dead, or at his own helipad): no paying for a seat he cannot use. After the
  // price, so a player short of points sees the price
  if (U.cls === "pilot") { const why = pilotGate(p, pawn || pawnOf(p.slot)); if (why) { stats.reqDenied++; stats.pilotGated = (stats.pilotGated || 0) + 1; gateTell(p, why); return false; } }
  srvBuy(p, id, cost, atRack, kit);                                  // the plugin takes the points and answers b1 -> reqBought
  return true;
}
// the kit a rifle / AWP purchase issues: the pick when it is one of the unlock's kits and his side's, else the US player's last rifle pick
function buyKit(p, U, pick) {
  const ok = (k) => !!k && (k === U.kit || k === U.alt) && !!CONFIG.KITS[k] && !(CONFIG.KITS[k].ctOnly && p.team !== CT);
  if (ok(pick)) return pick;
  return U.alt && p.rifleAlt && ok(U.alt) ? U.alt : U.kit;
}
// a single grenade: asked for only on foot in the battle. The plugin knows the rest (one of a kind, how many a life, what his side has) and
// hands it out; its answer is only a word on his screen (the s1 that follows marks it OWNED)
function nadeBuy(p, id, pawn, atRack) {
  const U = CONFIG.UNLOCKS[id], cost = costOf(id);
  const why = cost === undefined ? "" : !aidAlive(pawn) ? "ALIVE ONLY" : !p.deployed || game.phase !== "battle" ? "BATTLE ONLY" : p.heli || p.mount >= 0 || p.board ? "ON FOOT ONLY"
            : p.unlocks.has(id) ? "ONE A LIFE" : "";
  if (why) { stats.reqDenied++; toast(p, gunLabel(U, p.team) + ": " + why, 2.5); return false; }
  if (cost === undefined || p.rq < cost) { stats.reqDenied++; upgradeTell(p, gunLabel(U, p.team), id); return false; }
  srvBuy(p, id, cost, atRack, "");
  return true;
}
function nadeAnswer(p, id, code, cost) {
  const U = CONFIG.UNLOCKS[id], n = nadesBought(p);
  if (code === 0) { stats.unlocks++; stats.unlockBy[id] = (stats.unlockBy[id] || 0) + 1; toast(p, "+ " + gunLabel(U, p.team), 2.5); return; }
  stats.reqDenied++;
  // (8 = not now: alive and on foot he was a moment ago, so with one bought it is the most a life)
  toast(p, code === 1 ? gunLabel(U, p.team) + ": " + cost + " POINTS" : code === 3 ? gunLabel(U, p.team) + ": " + (p.unlocks.has(id) ? "ONE A LIFE" : "YOU HAVE ONE") : code === 4 ? gunLabel(U, p.team) + ": NOT SOLD HERE"
           : code === 6 ? "ARMORY BUSY" : code === 7 ? gunLabel(U, p.team) + ": SIDE LIMIT" : code === 8 && n ? n + (n > 1 ? " GRENADES" : " GRENADE") + " A LIFE" : "NOT NOW", 2.5);
}
// the plugin said yes (b1 code 0; 3 = he owned it already): the unlock is his, the kit is issued
function reqBought(p, id, atRack, paid, pick) {
  const U = CONFIG.UNLOCKS[id]; if (!U) return;
  const owned = p.unlocks.has(id);
  p.unlocks.add(id); p.rqDrawAt = 0;
  if (paid && !owned) { stats.unlocks++; stats.unlockBy[id] = (stats.unlockBy[id] || 0) + 1; log("armory: " + nameOf(p.slot) + " bought " + id); }
  reqIssue(p, id, pawnOf(p.slot), atRack, owned, U.kit ? buyKit(p, U, pick || "") : "");
}
function reqIssue(p, id, pawn, atRack, owned, kitIn) {
  const U = CONFIG.UNLOCKS[id];
  let alive = false; try { alive = !!pawn && pawn.IsAlive(); } catch (e) {}
  const onFoot = alive && p.deployed && p.role === "infantry" && !p.heli && p.mount < 0 && !p.board;
  // (S2) the pilot seat: he becomes PILOT (at once at the base or in the briefing room, else at his next deploy: requestRole's rule)
  if (U.cls) {
    if (p.cls === U.cls && p.clsPick) { toast(p, gunLabel(U, p.team) + " OWNED", 2.5); return true; }
    if (!owned) stats.pilotSeats = (stats.pilotSeats || 0) + 1;
    if (U.cls === "pilot") requestRole(p, "air", !owned);         // (a fresh purchase passed reqBuy's pilotGate)
    else { changeClass(p, U.cls); classCard(p, U.cls, p.deployed ? gunLabel(U, p.team) + ": NEXT DEPLOY" : ""); }
    return true;
  }
  if (U.kit) {
    const kit = kitIn || U.kit, nm = CONFIG.KITS[kit] ? CONFIG.KITS[kit].name[p.team] || gunLabel(U, p.team) : gunLabel(U, p.team);
    if (p.team === CT && (kit === "ak" || kit === "m4s")) p.rifleAlt = kit === "m4s";
    // (S2) a PILOT keeps his class and his pistol: the upgrade waits for him as infantry (classKit gives it to the class it belongs to)
    if (isPilot(p) && !p.bot) { toast(p, "+ " + nm + ": AS INFANTRY", 2.5); return true; }
    // deferred to the next deploy / rack: the class the kit belongs to comes with it then (a SUPPORT MG who buys the rifle deploys as
    // RIFLEMAN with it, not as an MG man with a rifle for one life)
    const nc = classOfKit(kit, p.cls), later = () => { if (!p.bot && nc !== p.cls && classFree(p, nc)) p.clsNext = nc; };
    if (p.role !== "infantry") { p.kitNext = kit; later(); toast(p, "+ " + nm + ": NEXT DEPLOY", 2.5); return true; }
    if (onFoot && !atRack) { p.kitNext = p.kit === kit ? "" : kit; later(); toast(p, "+ " + nm + ": AT A RACK", 2.5); return true; }
    if (!setKit(p, onFoot ? pawn : undefined, kit, true)) p.kitNext = kit;
    if (!owned) toast(p, "+ " + nm, 2.5);                      // (overhaul 4: a toast, not the centre banner)
  }
  return true;
}

// ------------------------------------------------------------------ the armory card (the info card) and the points
// (S2) one line per thing to buy: an unlock that opens two kits has a line per kit for the side that has both (the US M4A4 and M4A1-S:
// both lines buy the one rifle unlock; once owned, HOLD E on the other line swaps the rifle at a rack). Grenades only once he is in the field: this
// script asks for none before. At most INFO_ROWS lines (the info card has 8; the longest list, the US side's in the field, has 7).
function armoryEntries(p) {
  const out = [];
  for (const id of CONFIG.UNLOCK_ORDER) {
    const U = CONFIG.UNLOCKS[id]; if (!U || costOf(id) === undefined || (U.nade && !p.deployed)) continue;       // (not sold on this server: not shown)
    out.push({ id, kit: U.kit || "" });
    if (U.alt && CONFIG.KITS[U.alt] && !(CONFIG.KITS[U.alt].ctOnly && p.team !== CT)) out.push({ id, kit: U.alt });
  }
  return out.slice(0, INFO_ROWS);
}
function entryName(p, e) {
  const U = CONFIG.UNLOCKS[e.id], K = e.kit ? CONFIG.KITS[e.kit] : null;
  return K ? K.name[p.team] || K.label : (U.name && U.name[p.team]) || gunLabel(U, p.team);
}
function entryState(p, e) {
  if (!ownsUpgrade(p, e.id)) return String(costOf(e.id));
  return e.kit && p.kit === e.kit ? "IN HAND" : "OWNED";
}
function armoryLines(p) {
  return armoryEntries(p).map((e, i) => (p.armory && i === p.armSel ? "> " : "   ") + entryName(p, e) + "   " + entryState(p, e));
}
function drawArmory(p, atRack) {
  // (overhaul 4, item 10; S2: the points also sit at the end of the class tag, 70_hud classTag)
  const chat = !atRack && armoryEntries(p).some((e) => CONFIG.UNLOCKS[e.id].nade) ? "   !smoke  !fire  !frag" : "";
  info(p, "ARMORY   " + p.rq + " POINTS", armoryLines(p), atRack ? "E  NEXT   HOLD E  BUY" : "RACK: HOLD E" + chat, atRack ? 3 : 12);
  p.armCard = p.infoUntil;                                         // (this card is the armory's: srvShut takes it down)
}
function priceList() { return CONFIG.UNLOCK_ORDER.filter((id) => costOf(id) !== undefined).map((id) => id + " " + costOf(id)).join(", "); }
// the list in chat: only for a player whose HUD is not up (the card is on the HUD otherwise; overhaul 1 chat diet)
function armoryChat(p) {
  if (p.bot || hudReady(p) || TNOW - (armoryHelpAt.get(p.slot) || -99) < 20) return;
  armoryHelpAt.set(p.slot, TNOW);
  sayLater("[mv] " + (armoryOpen() ? "armory (" + nameOf(p.slot) + ", " + p.rq + " points): " + priceList() + ".  !armory <name> buys (" + (p.team === CT ? "!armory m4 or m4s" : "!armory ak") + ")"
                                   : nameOf(p.slot) + ": no armory on this server"));
}
// on foot at a kit station, or in the briefing room: returns the prompt, or "" to leave the kit prompt as it is. key = 34_ability tickTapHold.
// (playtest 10, 24 Dec: E alone, F does nothing on foot) HOLD E opens the card; with it open E is the next line, HOLD E buys or takes the lit one. The card
// closes by itself after ABILITY.CARD s without a key, and E is the kits again
function tickArmory(p, pawn, key) {
  const list = armoryEntries(p);                                   // (empty while the armory is closed)
  if (!list.length) return "";
  let buy = false;
  if (key.tap || key.hold) p.armUse = TNOW;
  if (key.hold || (key.tap && p.armory)) {
    if (p.armory && key.hold) buy = true;
    else if (!p.armory) { p.armory = true; stats.armoryOpens++; const i = list.findIndex((e) => !ownsUpgrade(p, e.id) && costOf(e.id) <= p.rq); p.armSel = i >= 0 ? i : 0; }
    else p.armSel = (p.armSel + 1) % list.length;
  }
  if (!p.armory) return "";
  if (TNOW - (p.armUse || 0) > CONFIG.ABILITY.CARD) { closeArmory(p); return ""; }
  if (!(p.armSel < list.length)) p.armSel = 0;
  drawArmory(p, true);
  const e = list[p.armSel], U = CONFIG.UNLOCKS[e.id];
  if (buy) { reqBuy(p, e.id, pawn, true, e.kit); drawArmory(p, true); }
  if (ownsUpgrade(p, e.id)) {
    if (e.kit) return p.kit === e.kit ? entryName(p, e) + " IN HAND" : "HOLD E  TAKE " + entryName(p, e);
    return U.cls && p.cls !== U.cls ? "HOLD E  " + gunLabel(U, p.team) : gunLabel(U, p.team) + " OWNED";
  }
  const cost = costOf(e.id);
  return p.rq >= cost ? "HOLD E  BUY " + (U.nade ? entryName(p, e).split(" ").pop() : entryName(p, e))      // (a grenade by its last word: AN-M14 INCENDIARY was wider than the prompt)
                        : gunLabel(U, p.team) + ": " + cost + " POINTS";
}
function closeArmory(p) { if (!p.armory) return; p.armory = false; p.infoUntil = 0; }
// overhaul 4 (item 10): when an upgrade first becomes affordable (once per upgrade per round) a toast says so; at a rack the prompt
// reads "HOLD E  ARMORY" only while something is affordable (reqAffordable). Overhaul 6 (S2): the points themselves are the small number at
// the end of the class tag (70_hud classTag), in place of the old unexplained "REQ".
function reqAffordable(p) {
  if (armoryOpen()) for (const id of CONFIG.UNLOCK_ORDER) if (costOf(id) <= p.rq && !ownsUpgrade(p, id) && (p.deployed || !CONFIG.UNLOCKS[id].nade)) return id;
  return "";
}
function drawReq(p) {
  if (p.bot || TNOW < p.rqDrawAt) return;
  { const E = CONFIG.REQ.SHOW_EVERY; p.rqDrawAt = TNOW + (E - (tickNo + p.slot) % E) / 64; }      // (perf pass: on his own tick, not everybody's of one wave at once)
  if (p.team !== T && p.team !== CT) return;
  const id = reqAffordable(p); if (!id) return;
  const told = p.reqTold instanceof Set ? p.reqTold : (p.reqTold = new Set());      // (a script reload can carry it as a plain object)
  const what = CONFIG.UNLOCKS[id].nade ? "nade" : id;                                // (the grenades are cheap: one word a round for all of them)
  if (told.has(what) || !p.deployed) return;
  told.add(what);
  toast(p, "UPGRADE READY", 3);
  stats.reqTold = (stats.reqTold || 0) + 1;
}

// ------------------------------------------------------------------ a new round: the upgrades and the earned seat end (the points are the server's: s1)
function reqNewRound(p) {
  p.seatLives = 0;
  p.unlocks.clear(); p.dmgBy.clear(); p.armory = false; p.rqDrawAt = 0;
  p.rsPaid = 0; if (p.rsSeen instanceof Map) p.rsSeen.clear();      // (S5) the crate's resupply pay starts again each round
  p.healPaid = 0; if (p.healSeen instanceof Map) p.healSeen.clear();      // ... and the health box's
  if (p.reqTold instanceof Set) p.reqTold.clear();                // (overhaul 4: "UPGRADE READY" once per upgrade per round)
  // (S2) an upgrade kit goes back to the class's starting kit (an AWP: the SSG 08), else the rifle
  if (CONFIG.KITS[p.kit] && CONFIG.KITS[p.kit].unlock) { const b = classOf(p.cls).kit; p.kit = CONFIG.KITS[b] && !CONFIG.KITS[b].unlock ? b : "rifle"; }
  if (p.kitNext && CONFIG.KITS[p.kitNext] && CONFIG.KITS[p.kitNext].unlock) p.kitNext = "";
  // (S2) the pilot seat was this round's: a human PILOT starts the next one as INFANTRY until he earns it again
  dropLockedClass(p);
  if (p.clsNext && classLocked(p, p.clsNext)) p.clsNext = "";
}

// ------------------------------------------------------------------ (mv-2.5) the guns' skins: a look for the listen server
// console, sv_cheats 1: `mv_skin <0|1|2|3>` = as issued, camo, gold, second camo on the gun the first living human holds (the material groups of our own guns' models, tools/mv_gun_skins.py).
// A test only: with the server plugin present it does nothing. Who owns and wears a skin is the plugin's business (WarWeapons)
const SKIN_GUNS = ["ak47", "m4a1", "m4a1_silencer", "sg556", "m249", "galilar", "negev", "ssg08", "awp", "ump45", "mp5sd", "mp7", "glock", "hkp2000"];      // CS2 calls a weapon_mp5sd in the hand "weapon_mp7" (seen 26 Dec); nobody carries a real MP7 here
function skinTest(args) {
  const say1 = (t) => log("mv_skin: " + t), n = /(?:^|[\s"])([0-3])"?\s*$/.exec(String(args || ""));
  if (srv.on || !CONFIG.OWN_GUNS.ON) { say1(srv.on ? "the server plugin gives the skins here" : "this map load runs with CS2's own guns"); return; }
  if (!n) { say1("mv_skin 0 = as issued, 1 = camo, 2 = gold, 3 = second camo"); return; }
  const r = roster.find((q) => !q.bot && q.alive), w = r && r.pawn.GetActiveWeapon(), c = w ? w.GetClassName().replace(/^weapon_/, "") : "";
  if (!SKIN_GUNS.includes(c)) { say1(!r ? "no living human" : (c || "nothing") + " in the hand: only our own guns have skins"); return; }
  w.FireInput({ input: "Skin", value: +n[1] }); say1(c + " skin " + n[1]);
}
try { Console.RegisterCheatCommand("mv_skin", (args) => { try { skinTest(args); } catch (e) { logErr("mv_skin", e); } }); } catch (e) {}
