// ------------------------------------------------------------------ 25_weapons: score points, the armory, earned upgrades
// (playtest 1, finding 19; overhaul 6 S2; docs/WEAPONS.md). Kills, assists, captures and the support jobs earn points (the score is the
// currency; on screen "POINTS", never "REQ"); points unlock an optional upgrade for the rest of the round: a primary (an `unlock` kit:
// the AK-47 / M4A4 / M4A1-S rifle, the AWP), the PILOT class (the pilot seat) or a perk (the frag pouch). Unlocks are side-neutral
// (the same unlock gives the other side's weapon), so they survive a team switch; deaths keep them; a new round clears them and keeps
// CARRY points; a disconnected player's points and unlocks wait KEEP s under his name; a script reload carries them (90_main).
const reqLedger = new Map();                     // player name -> { rq, unlocks: [ids], round, at }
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
// what the upgrade is called for this player's side ("RIFLE - M4A4 / M4A1-S")
function unlockName(id, team) {
  const U = CONFIG.UNLOCKS[id]; if (!U) return id.toUpperCase();
  if (U.kit) {
    const K = CONFIG.KITS[U.kit], A = U.alt && team === CT ? CONFIG.KITS[U.alt] : null;
    return U.label + " - " + (K.name[team] || K.name[CT]) + (A ? " / " + (A.name[team] || A.name[CT]) : "");
  }
  return U.label + " - " + ((U.name && (U.name[team] || U.name[CT])) || U.label);
}
// an upgrade carried this life (a man worth a bounty): an unlock kit in hand or the frag pouch
// (a class's own weapon is no upgrade: the ASSAULT carbine and the SNIPER rifle a class grants carry no bounty)
function carriesUpgrade(p) { return !!p && (!!(CONFIG.KITS[p.kit] && CONFIG.KITS[p.kit].unlock && !p.granted.has(kitUnlockId(p.kit))) || p.unlocks.has("grenades")); }

// ------------------------------------------------------------------ earning
// catch-up: the side well behind on tickets earns more (no runaway snowball: points do not multiply with a streak)
function reqMult(team) {
  const R = CONFIG.REQ, o = otherTeam(team);
  return game.tickets[o] - game.tickets[team] >= R.BEHIND ? R.BEHIND_MULT : 1;
}
// (overhaul 6, S2) the catch-up multiplier keeps its remainder in hundredths (p.rqFrac): on the 2-point kill, x1.3 pays 2, 3, 2, 3 ...
// (2.6 a kill on average), not 3 every time. The plugin's Economy.Earn does the same sum (Account.Frac), so the mirror stays equal.
function reqEarn(p, n, why) {
  const R = CONFIG.REQ;
  if (!R.ON || !p || (p.team !== T && p.team !== CT) || !(n > 0)) return 0;
  // (overhaul 6, S3) a reason that earns an unlock free (a capture: the PILOT seat), capped points or not; the plugin's GrantOn mirrors it
  const g = (R.GRANT_ON || {})[why];
  if (g && !p.bot && CONFIG.UNLOCKS[g] && !p.unlocks.has(g)) reqGrant(p, g, why);
  const m100 = Math.round(reqMult(p.team) * 100);
  // (overhaul 6, S1) server mode: the plugin keeps the balance (its Rates may differ); the sum below is the mirror until its s1 answer
  if (srvHuman(p)) srvSend(p.slot, "earn", [why, Math.round(n), m100]);
  const before = p.rq, sum = Math.round(n) * m100 + (p.rqFrac | 0);
  p.rqFrac = sum % 100;
  p.rq = Math.min(R.CAP, p.rq + Math.floor(sum / 100));
  const got = p.rq - before;
  if (got <= 0) { stats.reqCapped++; return 0; }
  stats.reqEarned += got; stats.reqBy[why] = (stats.reqBy[why] || 0) + got;
  p.rqGain = got; p.rqGainUntil = TNOW + 2.5; p.rqDrawAt = 0;
  return got;
}
// (S3) an unlock given for what he did (CONFIG.REQ.GRANT_ON): his for the round or, for a LIFE_UNLOCKS one, until he dies
function reqGrant(p, id, why) {
  p.unlocks.add(id); p.rqDrawAt = 0;
  stats.grants = stats.grants || {}; stats.grants[id] = (stats.grants[id] || 0) + 1;
  const U = CONFIG.UNLOCKS[id];
  // (S5, less HUD in play) the PILOT-earned toast only when he could use it now (a PILOT place and an airframe open to him) and once a
  // round; the grant itself is his whatever (a granted PILOT may still steal one)
  const useful = !U.cls || (classFree(p, U.cls) && (U.cls !== "pilot" || airframeOpen(p)));
  if (!p.bot && useful && p.grantToldRound !== stats.rounds) { if (U.cls) p.grantToldRound = stats.rounds; toast(p, U.cls ? U.label + " EARNED  !" + U.cls : "+ " + U.label, 3); }
  if (!p.bot) log("points: " + nameOf(p.slot) + " earned " + id + " (" + why + ")");
}
// (S3) a death ends the unlocks that last one life (CONFIG.REQ.LIFE_UNLOCKS: the PILOT seat) and, with it, the PILOT class: he redeploys
// as INFANTRY. In server mode the plugin does the same on its own death event (Economy.LifeUnlocks) and its s1 answer agrees.
function reqLifeEnd(p) {
  if (!p || p.bot) return;
  let gone = false;
  for (const id of CONFIG.REQ.LIFE_UNLOCKS || []) if (p.unlocks.delete(id)) gone = true;
  // (in server mode the plugin's own death event may have taken it first: its s1 came before this kill event; the class still ends)
  if (!gone && !classLocked(p, p.cls)) return;
  stats.lifeEnds = (stats.lifeEnds || 0) + 1;
  p.rqDrawAt = 0;
  if (p.reqTold instanceof Set) for (const id of CONFIG.REQ.LIFE_UNLOCKS || []) p.reqTold.delete(id);
  if (dropLockedClass(p)) toast(p, "PILOT ENDS WITH YOUR LIFE", 3);
}
// damage taken from each enemy (OnPlayerDamage), for the assist share of a kill
function reqDamage(vp, as, dmg) {
  if (!vp || as < 0 || as === vp.slot || !(dmg > 0)) return;
  const e = vp.dmgBy.get(as);
  if (e && TNOW - e.at <= CONFIG.REQ.ASSIST_TIME) { e.d += dmg; e.at = TNOW; } else vp.dmgBy.set(as, { d: dmg, at: TNOW });
}
// a kill: the killer's points (+ the bounty on a man carrying an upgrade), the assists
function reqKill(vp, a) {
  const R = CONFIG.REQ;
  if (a) reqEarn(a, R.KILL + (carriesUpgrade(vp) ? R.BOUNTY : 0), "kill");
  if (vp) {
    for (const [s, e] of vp.dmgBy) {
      if ((a && s === a.slot) || TNOW - e.at > R.ASSIST_TIME || e.d < R.ASSIST_DMG) continue;
      const q = players.get(s);
      if (q && q.team && q.team !== vp.team) { if (reqEarn(q, R.ASSIST, "assist")) stats.assists++; }
    }
    vp.dmgBy.clear();
  }
}

// ------------------------------------------------------------------ spending
// buy (or pick again) an upgrade. atRack: the player stands at a kit station (or is in the briefing room): a primary is issued now.
// pick (S2): the kit asked for when the unlock opens two (the US M4A1-S); "" = his last pick, else the unlock's own kit.
function reqBuy(p, id, pawn, atRack, pick) {
  const U = CONFIG.UNLOCKS[id];
  if (!U || U.sold === false || (p.team !== T && p.team !== CT)) { toast(p, "NO SUCH UPGRADE", 2.5); return false; }
  if (!CONFIG.REQ.ON) { toast(p, "ARMORY CLOSED", 2.5); return false; }
  const owned = p.unlocks.has(id), kit = U.kit ? buyKit(p, U, pick) : "";
  if (!owned) {
    const cost = costOf(p, id);                                     // (review S1-R1) the server's price in server mode
    if (p.rq < cost) { stats.reqDenied++; toast(p, U.label + " NEEDS " + cost + " POINTS", 2.5); return false; }
    if (kit && !kitFree(p, kit)) { stats.reqDenied++; toast(p, U.label + ": ALL ISSUED", 2.5); return false; }
    // (S2) the pilot seat: only while his side has a PILOT place free (no paying for a seat he cannot take)
    if (U.cls && !classFree(p, U.cls)) { stats.reqDenied++; toast(p, U.label + ": ALL SEATS TAKEN", 2.5); return false; }
    // (S5) nor while every airframe of his side is another human PILOT's: he would have no helicopter (stealing is left to a granted PILOT)
    if (U.cls === "pilot" && !p.bot && !airframeOpen(p)) { stats.reqDenied++; stats.pilotNoAirframe = (stats.pilotNoAirframe || 0) + 1; toast(p, "NO AIRFRAME FREE", 2.5); return false; }
    // (overhaul 6, S1) server mode: the plugin takes the points and answers b1 -> reqBought (the kit is issued then)
    if (srvHuman(p)) { srvBuy(p, id, U.cost, atRack, kit); return true; }
    p.rq -= U.cost; p.unlocks.add(id); p.rqDrawAt = 0;
    stats.unlocks++; stats.unlockBy[id] = (stats.unlockBy[id] || 0) + 1;
    if (!p.bot) log("points: " + nameOf(p.slot) + " bought " + id + " for " + U.cost + " (left " + p.rq + ")");
  }
  return reqIssue(p, id, pawn, atRack, owned, kit);
}
// the kit a rifle / AWP purchase issues: the pick when it is one of the unlock's kits and his side's, else the US player's last rifle pick
function buyKit(p, U, pick) {
  const ok = (k) => !!k && (k === U.kit || k === U.alt) && !!CONFIG.KITS[k] && !(CONFIG.KITS[k].ctOnly && p.team !== CT);
  if (ok(pick)) return pick;
  return U.alt && p.rifleAlt && ok(U.alt) ? U.alt : U.kit;
}
// the plugin said yes (b1 code 0; 3 = he owned it already): the unlock is his, the kit or the pouch is issued as reqBuy would have
function reqBought(p, id, atRack, paid, pick) {
  const U = CONFIG.UNLOCKS[id]; if (!U) return;
  const owned = p.unlocks.has(id);
  p.unlocks.add(id); p.rqDrawAt = 0;
  if (paid && !owned) { stats.unlocks++; stats.unlockBy[id] = (stats.unlockBy[id] || 0) + 1; log("points (server): " + nameOf(p.slot) + " bought " + id); }
  reqIssue(p, id, pawnOf(p.slot), atRack, owned, U.kit ? buyKit(p, U, pick || "") : "");
}
function reqIssue(p, id, pawn, atRack, owned, kitIn) {
  const U = CONFIG.UNLOCKS[id];
  let alive = false; try { alive = !!pawn && pawn.IsAlive(); } catch (e) {}
  const onFoot = alive && p.deployed && p.role === "infantry" && !p.heli && p.mount < 0 && !p.board;
  // (S2) the pilot seat: he becomes PILOT (at once at the base or in the briefing room, else at his next deploy: requestRole's rule)
  if (U.cls) {
    if (p.cls === U.cls && p.clsPick) { toast(p, U.label + " OWNED", 2.5); return true; }
    if (!owned) stats.pilotSeats = (stats.pilotSeats || 0) + 1;
    if (U.cls === "pilot") requestRole(p, "air");
    else { changeClass(p, U.cls); classCard(p, U.cls, p.deployed ? U.label + " AT YOUR NEXT DEPLOY" : ""); }
    return true;
  }
  if (U.kit) {
    const kit = kitIn || U.kit, nm = CONFIG.KITS[kit] ? CONFIG.KITS[kit].name[p.team] || U.label : U.label;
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
    return true;
  }
  // a perk: the pouch is filled now at a rack, else at the next deploy
  if (owned) { toast(p, U.label + ": EVERY DEPLOY", 2.5); return true; }
  if (onFoot && atRack) givePerks(p, pawn);
  toast(p, "+ " + U.label + (onFoot && atRack ? "" : ": NEXT DEPLOY"), 2.5);
  return true;
}
// the frag pouch: a frag and a smoke (CS2's default grenade limit is one of each)
function givePerks(p, pawn) {
  if (p.role !== "infantry" || !p.unlocks.has("grenades")) return;
  for (const c of CONFIG.UNLOCKS.grenades.give) give(pawn, c, false);
}
// bots: one upgrade at deploy when they can pay for it (WEAPONS.md "Bots"); AI pilots / gunners / crews and the MG / AT bots keep theirs.
// (S2 review A5) the humans' rule: the rifle upgrades a rifle bot; the AWP upgrades a SNIPER bot on the SSG 08, or a rifle bot while
// his side's SNIPER class has room (he becomes the SNIPER, as a human buyer does)
function botUpgradeOk(p, id, U) {
  if (!U.kit || !kitFree(p, U.kit)) return false;
  if (id === "awp") return p.kit === "scout" || (p.kit === "rifle" && classFree(p, "sniper"));
  return p.kit === "rifle";
}
function botTakeKit(p, id, U) { p.kit = U.kit; if (id === "awp") p.cls = "sniper"; }
function botBuy(p, pawn) {
  const B = CONFIG.BOT_BUY;
  if (!B.ON || !CONFIG.REQ.ON || !p.bot || p.aiRole || p.role !== "infantry") return;
  const picks = B.PICKS;
  for (let k = 0; k < picks.length; k++) {
    const id = picks[((p.slot >> 1) + k) % picks.length], U = CONFIG.UNLOCKS[id];
    if (!U || U.cls || U.sold === false) continue;                       // (bots fly by the AI director, never by the pilot seat)
    if (p.unlocks.has(id)) { if (U.kit && p.kit !== U.kit && botUpgradeOk(p, id, U)) botTakeKit(p, id, U); return; }
    if (p.rq < U.cost) return;                                          // saves up for its pick (no hopping to a cheaper one)
    if (U.kit && !botUpgradeOk(p, id, U)) continue;
    if (id === "awp" && teamCount(p.team, (q) => q.bot && q !== p && q.unlocks.has("awp")) >= B.SNIPERS) continue;
    p.rq -= U.cost; p.unlocks.add(id); stats.unlocks++; stats.unlockBy[id] = (stats.unlockBy[id] || 0) + 1; stats.botBuys++;
    stats.botBuyBy = stats.botBuyBy || {}; stats.botBuyBy[id] = (stats.botBuyBy[id] || 0) + 1;
    if (id === "awp" && p.kit === "scout") stats.botAwpSniper = (stats.botAwpSniper || 0) + 1;
    if (U.kit) botTakeKit(p, id, U);
    return;
  }
}

// ------------------------------------------------------------------ the armory card (the info card) and the points
// (S2) one line per thing to buy: an unlock that opens two kits has a line per kit for the side that has both (the US M4A4 and M4A1-S:
// both lines buy the one rifle unlock; once owned, E on the other line swaps the rifle at a rack). At most 5 lines (the info card).
function armoryEntries(p) {
  const out = [];
  for (const id of CONFIG.UNLOCK_ORDER) {
    const U = CONFIG.UNLOCKS[id]; if (!U || U.sold === false) continue;
    out.push({ id, kit: U.kit || "" });
    if (U.alt && CONFIG.KITS[U.alt] && !(CONFIG.KITS[U.alt].ctOnly && p.team !== CT)) out.push({ id, kit: U.alt });
  }
  return out.slice(0, 5);
}
function entryName(p, e) {
  const U = CONFIG.UNLOCKS[e.id], K = e.kit ? CONFIG.KITS[e.kit] : null;
  return K ? K.name[p.team] || K.label : (U.name && U.name[p.team]) || U.label;
}
function entryState(p, e) {
  if (!p.unlocks.has(e.id)) return String(costOf(p, e.id));
  return e.kit && p.kit === e.kit ? "IN HAND" : "OWNED";
}
function armoryLines(p) {
  return armoryEntries(p).map((e, i) => (p.armory && i === p.armSel ? "> " : "   ") + CONFIG.UNLOCKS[e.id].label + "  " + entryName(p, e) + "  " + entryState(p, e));
}
function drawArmory(p, atRack) {
  // (overhaul 4, item 10; S2: the points also sit at the end of the class tag, 70_hud classTag)
  info(p, "ARMORY   " + p.rq + " POINTS", armoryLines(p), atRack ? "F  NEXT      E  BUY" : "AT A RACK: F", atRack ? 3 : 12);
}
// the list in chat: only for a player whose HUD is not up (the card is on the HUD otherwise; overhaul 1 chat diet)
function armoryChat(p) {
  if (p.bot || hudReady(p) || TNOW - (armoryHelpAt.get(p.slot) || -99) < 20) return;
  armoryHelpAt.set(p.slot, TNOW);
  sayLater("[mv] armory (" + nameOf(p.slot) + ", " + p.rq + " points): " + CONFIG.UNLOCK_ORDER.filter((id) => CONFIG.UNLOCKS[id].sold !== false).map((id) => id + " " + costOf(p, id)).join(", ") +
           ".  !armory <name> buys (" + (p.team === CT ? "!armory m4 or m4s" : "!armory ak") + "); kills 2, assists 1, captures 4");
}
// on foot at a kit station: returns the prompt, or "" to leave the kit prompt as it is. pressed = new keys this tick.
function tickArmory(p, pawn, pressed) {
  const list = armoryEntries(p);
  if (!list.length) return "";
  // F is a tap (the inspect key): the edge from the per-tick key read, or CS2's own "pressed during this tick" for a tap shorter than a tick
  let f = (pressed & CSInputs.LOOK_AT_WEAPON) !== 0;
  if (!f) { try { f = pawn.WasInputJustPressed(CSInputs.LOOK_AT_WEAPON); } catch (e) {} }
  if (f) {
    if (!p.armory) { p.armory = true; stats.armoryOpens++; const i = list.findIndex((e) => !p.unlocks.has(e.id) && costOf(p, e.id) <= p.rq); p.armSel = i >= 0 ? i : 0; }
    else p.armSel = (p.armSel + 1) % list.length;
  }
  if (!p.armory) return "";
  if (!(p.armSel < list.length)) p.armSel = 0;
  drawArmory(p, true);
  const e = list[p.armSel], U = CONFIG.UNLOCKS[e.id];
  if (pressed & CSInputs.USE) { reqBuy(p, e.id, pawn, true, e.kit); drawArmory(p, true); }
  if (p.unlocks.has(e.id)) {
    if (e.kit) return p.kit === e.kit ? entryName(p, e) + " IN HAND" : "E  TAKE " + entryName(p, e);
    return U.cls && p.cls !== U.cls ? "E  " + U.label : U.label + " OWNED";
  }
  const cost = costOf(p, e.id);
  return p.rq >= cost ? "E  BUY " + entryName(p, e) : U.label + " NEEDS " + cost;
}
function closeArmory(p) { if (!p.armory) return; p.armory = false; p.infoUntil = 0; }
// overhaul 4 (item 10): when an upgrade first becomes affordable (once per upgrade per round) a toast says so; at a rack the prompt
// reads "F  ARMORY" only while something is affordable (reqAffordable). Overhaul 6 (S2): the points themselves are the small number at
// the end of the class tag (70_hud classTag), in place of the old unexplained "REQ".
function reqAffordable(p) {
  if (!CONFIG.REQ.ON) return "";
  for (const id of CONFIG.UNLOCK_ORDER) { const U = CONFIG.UNLOCKS[id]; if (U && U.sold !== false && !p.unlocks.has(id) && costOf(p, id) <= p.rq) return id; }
  return "";
}
function drawReq(p) {
  if (p.bot || TNOW < p.rqDrawAt) return;
  p.rqDrawAt = TNOW + CONFIG.REQ.SHOW_EVERY / 64;
  if (p.team !== T && p.team !== CT) return;
  const id = reqAffordable(p); if (!id) return;
  const told = p.reqTold instanceof Set ? p.reqTold : (p.reqTold = new Set());      // (a script reload can carry it as a plain object)
  if (told.has(id) || !p.deployed) return;
  told.add(id);
  toast(p, "UPGRADE READY  F AT RACK", 3);
  stats.reqTold = (stats.reqTold || 0) + 1;
}
// (S2) points for a resupply given (S3's ammo crate calls it once per teammate refilled; CONFIG.REQ.RESUPPLY)
function reqResupply(giver, n) { return reqEarn(giver, CONFIG.REQ.RESUPPLY * Math.max(1, n | 0), "resupply"); }

// ------------------------------------------------------------------ keeping it: rounds, disconnects (reload: 90_main)
function reqNewRound(p) {
  p.unlocks.clear(); p.granted.clear(); p.rq = Math.min(p.rq, CONFIG.REQ.CARRY); p.dmgBy.clear(); p.armory = false; p.rqDrawAt = 0;
  p.rsPaid = 0; if (p.rsSeen instanceof Map) p.rsSeen.clear();      // (S5) the crate's resupply pay starts again each round
  if (p.reqTold instanceof Set) p.reqTold.clear();                // (overhaul 4: "UPGRADE READY" once per upgrade per round)
  // (S2) an upgrade kit goes back to the class's starting kit (an AWP: the SSG 08), else the rifle
  if (CONFIG.KITS[p.kit] && CONFIG.KITS[p.kit].unlock) { const b = classOf(p.cls).kit; p.kit = CONFIG.KITS[b] && !CONFIG.KITS[b].unlock ? b : "rifle"; }
  if (p.kitNext && CONFIG.KITS[p.kitNext] && CONFIG.KITS[p.kitNext].unlock) p.kitNext = "";
  // (S2) the pilot seat was this round's: a human PILOT starts the next one as INFANTRY until he earns it again
  dropLockedClass(p);
  if (p.clsNext && classLocked(p, p.clsNext)) p.clsNext = "";
}
function reqRemember(p) {
  if (srv.on) return;                                              // (S1) the plugin keeps his account by SteamID
  const bought = [...p.unlocks].filter((id) => !p.granted.has(id));      // a class's grant is not his to keep
  if (p.bot || !p.name || (!p.rq && !bought.length)) return;
  reqLedger.set(p.name, { rq: p.rq, unlocks: bought, round: stats.rounds, at: TNOW });
  for (const [k, v] of reqLedger) if (TNOW - v.at > CONFIG.REQ.KEEP) reqLedger.delete(k);
}
function reqRestore(p) {
  if (p.bot || !p.name) return;
  if (srv.on) { srvJoin(p); return; }                              // (S1) the plugin answers his state (a rejoin: his points back)
  const e = reqLedger.get(p.name); if (!e) return;
  reqLedger.delete(p.name);
  if (TNOW - e.at > CONFIG.REQ.KEEP) return;
  const same = e.round === stats.rounds;
  p.rq = Math.min(CONFIG.REQ.CAP, same ? e.rq : Math.min(e.rq, CONFIG.REQ.CARRY));
  if (same) for (const id of e.unlocks) if (CONFIG.UNLOCKS[id]) p.unlocks.add(id);
  stats.ledgerRestores++;
  log("points: " + p.name + " back: " + p.rq + " points, " + p.unlocks.size + " unlocks");
}
