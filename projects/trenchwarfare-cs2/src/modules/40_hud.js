// 40_hud: HUD: per-player cache (only changes are sent), toast, info card, role cards, banner, front headlines (docs/HUD.md)

// ------------------------------------------------------------------ HUD (per-player cache, only changes are sent)
// Layout copies (10 Dec 2026). CS2 packs a custom_hud_layout entity into one buffer of ~16 KB: its panel-id and class-name tables (every
// one ever named, never freed: length + 2 bytes), ~4 bytes for each (player, panel, class) switched on and every player's dialog texts. The
// live JB box crashed past it (PackEntity, Space Racer / IRONFRAME; docs/reference/cs2-gotchas.md); the mock put one trench layout at
// ~21 KB with 22 humans. So the map carries CONFIG.HUD_COPIES copies (tw_hud, tw_hud2.., chain stage 8h_hud) and every slot has its own one
// (slot % copies, 32 since 27 Dec 2026), also for whoever takes the slot next: what a slot was sent may stay in the entity after he has left, so with
// "the emptiest copy" an hour of coming and going put every slot on every copy. 64 players: 2 on one. Every panel is hidden until its "show" class is on, so a copy shows nothing to the players it does not
// serve. Each copy keeps an estimate of its packed size; a send that would take it past CONFIG.HUD_PACK_BUDGET waits (the cache is left
// as it was, so it is tried again) and the console says so once. The estimate counts as CS2's files read, nothing is given back: 5 bytes for
// each (slot, panel, class) that was ever switched on, 6 for each text line that ever held one, off again or not, also after the man has left
// (only a text's letters come and go). Steps (marks, sights, needles) are two classes, hStep, so that this stays small however long he plays. That is a net, not the way 64 players fit: create/test/hud64.mjs has to
// report 0 sends left out. In the net a plate and its texts go out together or not at all (hudKidsBytes), what changes on a plate that is up may use
// HUD_PACK_OVER bytes more, and nobody is put at the plotting board whose picture would not come (hudFits, 70_mortar).
// Hidden panels carry no text: a text whose panel group is hidden is only remembered (w) and sent when the group's "show" goes on; the
// group's texts are cleared when it goes off (texts were two thirds of the estimate).
const HUD_KIDS = {
  tw_banner: ["tw_banner_title", "tw_banner_sub"], tw_score: ["tw_sc_l", "tw_sc_r", "tw_sc_sub"],
  tw_brief: ["tw_brief_role", "tw_brief_l1", "tw_brief_l2", "tw_brief_l3", "tw_brief_count"],
  tw_status: ["tw_st_role", "tw_st_l1", "tw_st_l2", "tw_st_l3"],
  tw_info: ["tw_info_title", "tw_info_l1", "tw_info_l2", "tw_info_l3", "tw_info_l4", "tw_info_l5", "tw_info_foot"],
  tw_prompt: ["tw_prompt_text"], tw_toast: ["tw_toast_text"], tw_target: ["tw_t_range", "tw_t_grid", "tw_t_tube", "tw_t_state", "tw_t_gas"],
  tw_fly: ["tw_fly_info", "tw_hdg_txt", "tw_alt_drum", "tw_ammo_txt"],
};
const HUD_GROUP = {};
for (const g in HUD_KIDS) for (const k of HUD_KIDS[g]) HUD_GROUP[k] = g;
const hudCopies = [];          // k -> { name, ent, n: humans on it, bytes, ids: Set, names: Set, said }
function hudCopy(k) {
  let c = hudCopies[k];
  if (!c) { c = { name: k ? CONFIG.HUD + (k + 1) : CONFIG.HUD, ent: undefined, n: 0, bytes: 0, ids: new Set(), names: new Set(), seen: new Map(), said: false }; hudCopies[k] = c; }
  if (!live(c.ent)) {
    const e = byName(c.name);
    if (e && e !== c.ent) { c.ent = e; c.bytes = 0; c.ids.clear(); c.names.clear(); c.seen.clear(); c.said = false; for (const q of players.values()) if (q.hc === k) { q.hudTxt = 0; q.hud.clear(); } }
    else if (!e) c.ent = undefined;
  }
  return c.ent ? c : undefined;
}
// the copy for player p: always the one of his slot (another only when the map lacks that one)
function hudOf(p) {
  if (p.hc >= 0) { const c = hudCopy(p.hc); if (c) return c; hudCopies[p.hc].n = Math.max(0, hudCopies[p.hc].n - 1); p.hc = -1; p.hudTxt = 0; p.hud.clear(); }
  let k = p.slot % Math.max(1, CONFIG.HUD_COPIES || 1);
  if (!hudCopy(k)) { let n = 0; while (n < k && hudCopy(n)) n++; if (!n) return undefined; k = p.slot % n; }      // (a map with fewer copies than the script knows)
  p.hc = k; hudCopies[k].n++;
  return hudCopies[k];
}
function hudTable(c, id, cls) {
  let add = 0;
  if (!c.ids.has(id)) add += id.length + 2;
  if (cls && !c.names.has(cls)) add += cls.length + 2;
  return add;
}
// what an entry for this slot adds: nothing when it was ever there (cls "" = the panel's text)
function hudSeen(c, slot, id) { const m = c.seen.get(slot), s = m && m.get(id); return s; }
function hudNew(c, slot, id, cls) { const s = hudSeen(c, slot, id); return s && s.has(cls) ? 0 : cls ? 5 : 6; }
function hudEntry(c, slot, id, cls) {
  let m = c.seen.get(slot); if (!m) c.seen.set(slot, m = new Map());
  let s = m.get(id); if (!s) m.set(id, s = new Set());
  if (!s.has(cls)) { s.add(cls); c.bytes += cls ? 5 : 6; }
}
function hudNote(c, id, cls) {
  if (!c.ids.has(id)) { c.ids.add(id); c.bytes += id.length + 2; }
  if (cls && !c.names.has(cls)) { c.names.add(cls); c.bytes += cls.length + 2; }
}
// bytes of a text on the wire: a player's name can be written in letters of two or three
function hudBytes(s) { let n = 0; for (let i = 0; i < s.length; i++) { const c = s.charCodeAt(i); n += c < 0x80 ? 1 : c < 0x800 || (c >= 0xd800 && c < 0xe000) ? 2 : 3; } return n; }
// up: the change belongs to a plate that is already on the screen
function hudRoom(c, add, up) {
  if (add <= 0 || c.bytes + add <= (CONFIG.HUD_PACK_BUDGET || 1e9) + (up ? CONFIG.HUD_PACK_OVER || 0 : 0)) return true;
  if (!c.said) { c.said = true; Console.Log("[tw] HUD byte budget: " + c.name + " ~" + Math.round(c.bytes) + " of " + CONFIG.HUD_PACK_BUDGET + " bytes with " + c.n + " players; parts of their HUD wait"); }
  stats.hudHeld++;
  return false;
}
// one record per panel id and player ({ t: text sent, w: text wanted, c: class -> on, s: group -> class }): no key strings are built per
// call (they were 40 % of the script's time at 64 players, as monsoon found)
// n: bytes the text sent takes
function hrec(p, id) { let r = p.hud.get(id); if (!r) { r = { t: "", n: 0, w: "", c: {}, s: {} }; p.hud.set(id, r); } return r; }
function hSend(p, c, id, r, text) {
  const n = hudBytes(text), add = n - r.n;
  if (!hudRoom(c, add + hudTable(c, id, "") + hudNew(c, p.slot, id, ""), !!HUD_GROUP[id])) return false;
  c.ent.SetDialogVariableStringForPlayer(p.slot, id, "v", text);
  hudNote(c, id, ""); hudEntry(c, p.slot, id, ""); c.bytes += add; p.hudTxt += add; r.t = text; r.n = n;
  return true;
}
// the slats of the prompt and the message come in fixed widths (tools/hud_sizes.py SLATS; none of the classes = the widest): the narrowest one
// the text fits. No text is measured in the game: a width per kind of letter, a little on the wide side (tools/tw_hud.py checks it against the font)
const HUD_SLAT = { tw_prompt_text: "tw_prompt", tw_toast_text: "tw_toast" };
const SLAT = { W: [150, 230, 330], FONT: 17, PAD: 26 };
function slatSize(text) {
  let w = SLAT.PAD;
  for (const ch of text) w += SLAT.FONT * (ch === " " ? 0.24 : "MWmw%@".includes(ch) ? 0.96 : "ijlftrI.,:;'!()|-/".includes(ch) ? 0.42 : ch >= "A" && ch <= "Z" ? 0.72 : 0.63);
  for (let k = 0; k < SLAT.W.length; k++) if (w <= SLAT.W[k]) return "z" + (k + 1);
  return "";
}
function hText(p, id, text) {
  if (p.bot) return;                  // bots have no screen (and it costs script time)
  text = String(text === undefined || text === null ? "" : text);
  if (id === "tw_t_tube") {           // the plotting board: the tube and the gas shell on a line each ("TUBE  EMPTY   GAS 45s" ran over the card's edge)
    const i = text.indexOf("   GAS"); hText(p, "tw_t_gas", i < 0 ? "" : text.slice(i + 3)); if (i >= 0) text = text.slice(0, i);
  }
  if (text && HUD_SLAT[id] && hrec(p, id).w !== text) hSwap(p, HUD_SLAT[id], "size", slatSize(text));
  const r = hrec(p, id);
  r.w = text;
  const g = HUD_GROUP[id];
  if (g && !(p.hud.get(g) || { c: {} }).c.show) text = "";   // its panel is hidden: remembered, sent when it shows
  if (r.t === text) return;
  const c = hudOf(p); if (!c) return;
  hSend(p, c, id, r, text);
}
// a plate with texts comes up at the end of his turn (hudFlush, after thinkPlayer), when all its lines are known: only then can it be said whether they fit
function hClass(p, id, cls, on, due) {
  if (p.bot) return;
  const r = hrec(p, id);
  if (cls === "show" && HUD_KIDS[id] && !due) {
    if (on && !r.c.show) { if (!p.hudDue) p.hudDue = new Set(); p.hudDue.add(id); return; }
    if (!on && p.hudDue) p.hudDue.delete(id);
  }
  if (r.c[cls] === on) {
    if (on && cls === "show" && HUD_KIDS[id] && p.hc >= 0 && hudCopies[p.hc].said) hudKids(p, hudCopies[p.hc], id, true);   // a text the budget held back
    return;
  }
  const c = hudOf(p); if (!c) return;
  if (on && !hudRoom(c, hudNew(c, p.slot, id, cls) + hudTable(c, id, cls) + (cls === "show" && HUD_KIDS[id] ? hudKidsBytes(p, c, id) : 0))) return;
  c.ent.SetHasClassForPlayer(p.slot, id, cls, on);
  hudNote(c, id, cls); hudEntry(c, p.slot, id, cls);
  const was = !!r.c[cls]; r.c[cls] = on;
  if (on && !was) r.since = now();                    // hudGuard's hard stop counts from here
  if (cls === "show" && HUD_KIDS[id]) hudKids(p, c, id, on);
}
function hudFlush(p) { if (!p.hudDue || !p.hudDue.size) return; for (const id of p.hudDue) hClass(p, id, "show", true, true); p.hudDue.clear(); }
// what the texts of a plate that is about to show take
function hudKidsBytes(p, c, id) { let n = 0; for (const k of HUD_KIDS[id]) { const r = hrec(p, k); if (r.w !== r.t) n += hudBytes(r.w) - r.n + hudTable(c, k, "") + hudNew(c, p.slot, k, ""); } return n; }
// may something start that takes his view or his mouse? Only when the plate that goes with it can still go out whole
function hudFits(p, id) { if (p.bot) return true; const c = hudOf(p); return !!c && (hudShown(p, id) || hudRoom(c, (CONFIG.HUD_PLATE[id] || 0) + 5 + hudTable(c, id, "show") + hudKidsBytes(p, c, id))); }
function hudKids(p, c, id, on) {
  if (!c.ent) return;
  for (const k of HUD_KIDS[id]) { const kr = hrec(p, k), want = on ? kr.w : ""; if (kr.t !== want) hSend(p, c, k, kr, want); }
}
function hSwap(p, id, group, cls) {   // one class per group (marker positions, map picture)
  if (p.bot) return;
  const r = hrec(p, id);
  const old = r.s[group];
  if (old === cls) return;
  const c = hudOf(p); if (!c) return;
  if (cls && !hudRoom(c, hudNew(c, p.slot, id, cls) + hudTable(c, id, cls))) return;
  if (old) c.ent.SetHasClassForPlayer(p.slot, id, old, false);
  if (cls) { c.ent.SetHasClassForPlayer(p.slot, id, cls, true); hudNote(c, id, cls); hudEntry(c, p.slot, id, cls); }
  r.s[group] = cls;
}
// one of many steps (a mark's place, a needle's turn) as two classes, <ax>h<coarse> and <ax>l<fine>, which one css rule reads together
// (tools/tw_hud.py HSTEP): a man at the plotting board for an hour leaves 28 entries a mark and axis on his copy instead of 192
const HSTEP = { x: 12, y: 12, gx: 14, gy: 10, a: 8 };
function hStep(p, id, ax, k) { const n = HSTEP[ax]; hSwap(p, id, ax + "h", ax + "h" + Math.floor(k / n)); hSwap(p, id, ax + "l", ax + "l" + k % n); }
// back to the layout's own state for this player on his copy (a slot that changed hands, a client that was still loading when classes
// were sent: they are lost, and the cache would think them drawn; cs2-gotchas), then everything is sent again from the cache being empty.
// leave: the player is gone, his copy is freed
function hudReset(p, leave) {
  { const c = hudOf(p); if (c) { try { c.ent.ResetForPlayer(p.slot); } catch (e) {} } }
  if (p.hc >= 0 && hudCopies[p.hc]) {
    const c = hudCopies[p.hc]; c.bytes -= p.hudTxt;
    if (leave) { c.n = Math.max(0, c.n - 1); p.hc = -1; }
  }
  // a headline, card or message is sent once: what was wanted is sent again, or its plate stays up empty (the first banner of every player,
  // 2 s after joining: 90_main's resync)
  const again = leave ? [] : HUD_ONCE.map((id) => [id, (p.hud.get(id) || {}).w]).filter((a) => a[1]);
  p.hudTxt = 0; p.hud.clear(); if (p.hudDue) p.hudDue.clear(); stats.hudResets++;
  for (const [id, w] of again) { if (HUD_WORDS[id]) hudTitle(p, id, w); else hText(p, id, w); }
}
const HUD_ONCE = ["tw_banner_title", "tw_banner_sub", "tw_info_title", "tw_info_l1", "tw_info_l2", "tw_info_l3", "tw_info_l4", "tw_info_l5", "tw_info_foot", "tw_toast_text"];
// ------------------------------------------------------------------ failsafe (13 Dec 2026)
// skink52: the orders sheet ("MORTAR CREW ... Moving up in 0s") stayed on screen after joining. The cache sends only changes, and
// nothing re-hid the sheet once the player was deployed, so one hide that never took effect (a client still loading, the player moved
// to another layout copy, a copy not found on the tick the hide was due) left it up for good. hudGuard, run for every human each tick:
//  - panels the game state rules out are hidden, past the cache: the orders sheet once deployed, dead, HUD_FAILSAFE.
//    BRIEF_OVER s past the deploy time or shown BRIEF_MAX s in a row (a hard stop, latched until the next spawn); the flight panels off a
//    plane; the plotting board off the sight; the gas tint and the prompt while dead;
//  - timed panels (info card, toast, banner) at most TIMED_OVER s after their time, whatever the cache says;
//  - every SCRUB s each panel the cache says is hidden is hidden again on his copy (a lost hide);
//  - RESYNC s after a human's first deploy his whole HUD is reset and redrawn once (what a client still loading lost).
const HUD_SCRUB = [["tw_brief", "show"], ["tw_info", "show"], ["tw_toast", "show"], ["tw_banner", "show"], ["tw_prompt", "show"], ["tw_target", "show"],
  ["tw_fly", "show"], ["tw_status", "show"], ["tw_score", "show"], ["tw_gas", "show"], ["tw_gpip", "on"], ["tw_bring", "on"]];
const HUD_TIMED = { tw_info: "infoUntil", tw_toast: "toastUntil", tw_banner: "bannerUntil" };
function hudShown(p, id, cls) { const r = p.hud.get(id); return !!(r && r.c[cls || "show"]); }
function hudForceOff(p, id, cls, why) {
  cls = cls || "show";
  const c = hudOf(p), r = hrec(p, id), was = r.c[cls];                 // his own copy: no other ever had anything for this slot
  if (c) { try { c.ent.SetHasClassForPlayer(p.slot, id, cls, false); } catch (e) {} hudNote(c, id, cls); hudEntry(c, p.slot, id, cls); }
  r.c[cls] = false;
  if (was && c && cls === "show" && HUD_KIDS[id]) hudKids(p, c, id, false);
  stats.hudForced++;
  if (why && !p.hudSaid) { p.hudSaid = true; Console.Log("[tw] HUD failsafe: " + id + " hidden for slot " + p.slot + " (" + why + ")"); }
}
function hudGuard(p, t, alive) {
  if (p.bot) return;
  const F = CONFIG.HUD_FAILSAFE;
  if (alive) hudIntro(p, t);
  if (p.resyncAt && t >= p.resyncAt) { p.resyncAt = 0; hudReset(p); return; }
  if (hudShown(p, "tw_brief")) {
    const r = p.hud.get("tw_brief");
    if (!alive || p.deployed) hudForceOff(p, "tw_brief", "show");
    else if (t > p.deployAt + F.BRIEF_OVER) hudForceOff(p, "tw_brief", "show", "deploy overdue");
    else if (t - (r.since || t) > F.BRIEF_MAX) { p.briefKill = true; hudForceOff(p, "tw_brief", "show", "shown " + F.BRIEF_MAX + " s"); }
  }
  if (!p.air) for (const [id, cls] of [["tw_fly", "show"], ["tw_gpip", "on"], ["tw_bring", "on"]]) if (hudShown(p, id, cls)) hudForceOff(p, id, cls, "not flying");
  if (!p.inSight && hudShown(p, "tw_target")) hudForceOff(p, "tw_target", "show", "not at the table");
  if (!alive) { if (hudShown(p, "tw_gas")) hudForceOff(p, "tw_gas"); if (hudShown(p, "tw_prompt")) hudForceOff(p, "tw_prompt"); }
  for (const id in HUD_TIMED) if (hudShown(p, id) && t > (p[HUD_TIMED[id]] || 0) + F.TIMED_OVER) hudForceOff(p, id, "show", "timed out");
  if (t >= (p.scrubAt || 0)) {
    p.scrubAt = t + F.SCRUB + (p.slot % 8) * 0.25;       // spread over the server
    // his own copy only (12 calls per 10 s; the other copies are cleared by hudReset and hudForceOff): the HUD's network traffic
    const c = p.hc >= 0 ? hudCopy(p.hc) : undefined;
    if (c) for (const [id, cls] of HUD_SCRUB) { if (!hudShown(p, id, cls)) { try { c.ent.SetHasClassForPlayer(p.slot, id, cls, false); } catch (e) {} } }
    stats.hudScrubs++;
  }
}
// the score plank: points left and right of the slot CS2's own clock and round score show through, British left as CS2 has them (the names are
// in the picture); sub = the line under the slot
function hudScore(p, brit, germ, sub, alarm) { hText(p, "tw_sc_l", brit); hText(p, "tw_sc_r", germ); hText(p, "tw_sc_sub", sub); hClass(p, "tw_sc_sub", "alarm", !!alarm); }
// the first card a player sees while he waits in the briefing room: how the round is won and what kills earn (words: the room's board has the
// same). Once per player; a role command replaces it with that role's card
function hudIntro(p, t) {
  if (p.introDone || p.bot || p.deployed || !p.first || (p.team !== T && p.team !== CT)) return;
  if (t >= p.deployAt - 2) return;                              // about to move up: no card for a blink
  p.introDone = true; if (t < (p.infoUntil || 0)) return;
  const S = CONFIG.STREAK_UPGRADE, G = CONFIG.GAS && CONFIG.GAS.UNLOCK;
  info(p, "TRENCH WARFARE", ["Victory points win the round: 1 a kill,", "more for holding the enemy trench", S + " kills in one life: self-loading rifle",
    G ? "Mortar crew: " + G + " kills in one life: gas shell" : "", srv.on && srv.cred ? "Shop: kills and raids earn credits" : ""], "SHIFT+E swaps rifles     !roles: who is where", Math.max(6, p.deployAt - t + 3));
}
function toast(p, text, secs) { hText(p, "tw_toast_text", text); p.toastUntil = now() + (secs || 3); }
// Which titles have a picture.  Call hudTitle() where the script now calls hText() for a title: it still sends the text, and the live label
// shows by itself whenever a string has no picture.  Generated by design/warfare/src/handover.py; not run in CS2.
// Goes into mg_trenchwarfare: src/modules/40_hud.js
const HUD_WORDS = {   // label: [plate, word panel, names]
  tw_banner_title: ["tw_banner", "tw_banner_word", new Set(["rifleman", "mortar_crew", "pilot", "marksman", "the_wood_is_open", "the_mines_are_open", "stalemate", "our_barrage", "the_germans_take_the_front", "the_germans_hold_the_front", "the_british_take_the_front", "the_british_hold_the_front", "over_the_top", "barrage_incoming"])],
  tw_brief_role: ["tw_brief", "tw_brief_word", new Set(["rifleman", "mortar_crew", "pilot"])],
  tw_st_role: ["tw_status", "tw_st_word", new Set(["rifleman", "mortar_crew", "pilot"])],
  tw_info_title: ["tw_info", "tw_info_word", new Set(["rifleman", "mortar_crew", "pilot", "mortar_crew_log", "combat_roles", "trench_warfare"])],
};
function hudTitle(p, label, text, plain) {   // plain = true: keep the live label although a picture exists
  if (p.bot) return;
  hudOf(p);                                                             // settle his layout copy first: it may clear his cache
  const [plate, panel, names] = HUD_WORDS[label], n = String(text || "").toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, ""), pic = !plain && names.has(n);
  hText(p, label, text || "");
  hSwap(p, panel, "word", pic ? "w_" + n : "");
  hClass(p, plate, "pic", pic && hrec(p, panel).s.word === "w_" + n);      // only when the word class really went out (a full class table refuses it)
}
// banner():    hudTitle(p, "tw_banner_title", title);          info():  hudTitle(p, "tw_info_title", title);
// 90_main.js:  hudTitle(p, "tw_brief_role", ROLE_NAME[p.role]);   hudTitle(p, "tw_st_role", ROLE_NAME[p.role]);
// 90_main.js, beside hClass(p, "tw_info", "show", ...):   hClass(p, "tw_brief", "aside", t < (p.infoUntil || 0));
// 90_main.js, beside every hClass(p, "tw_toast", "show", ...):   hClass(p, "tw_toast", "low", !!p.inSight);
function info(p, title, lines, foot, secs) {
  hudTitle(p, "tw_info_title", title);
  for (let k = 0; k < 5; k++) hText(p, "tw_info_l" + (k + 1), lines[k] || "");
  hText(p, "tw_info_foot", foot || "");
  p.infoUntil = now() + (secs || 9);
}
function roleCard(p, role) {
  const team = p.team === T || p.team === CT ? p.team : CT;
  if (role === "infantry") return info(p, "RIFLEMAN", [CONFIG.RIFLE_NAME[team], CONFIG.STREAK_UPGRADE + " kills in one life: " + CONFIG.UPGRADE_NAME[team], "SHIFT+E  Swap weapon"], "");
  if (role === "mortar") return info(p, "MORTAR CREW", ["Two to a tube", "TABLE  WASD Aim   MOUSE 1 Set   SPACE Fire", "AMMO BOX  E Take round", "TUBE  E Load"], "");
  if (role === "air") return info(p, "PILOT", ["MOUSE Steer   W/S Throttle   A/D Roll", "MOUSE 1 Guns   MOUSE 2 Bomb   E View", "Two sorties"],
    CONFIG.AIR_ENABLED ? "Next aircraft is yours" : "No aircraft yet");
}
function banner(p, title, sub, secs) { hudTitle(p, "tw_banner_title", title); hText(p, "tw_banner_sub", sub || ""); hClass(p, "tw_banner", "solo", !sub); p.bannerUntil = now() + (secs || 5); }
// a front-wide headline ("THE WAY TO THE WOOD IS OPEN - ladder at the north end..."): the part before " - " is the title, the rest
// (first letter raised) the line under it; bots are skipped by hText
function headline(p, msg, secs) {
  const i = String(msg).indexOf(" - ");
  const sub = i < 0 ? "" : msg.slice(i + 3);
  banner(p, i < 0 ? msg : msg.slice(0, i), sub.charAt(0).toUpperCase() + sub.slice(1), secs);
}
try { globalThis.__twDebug.toast = toast; globalThis.__twDebug.hudGuard = hudGuard; globalThis.__twDebug.slatSize = slatSize; Object.assign(globalThis.__twDebug, { HUD_KIDS, hudCopies }); } catch (e) {}
