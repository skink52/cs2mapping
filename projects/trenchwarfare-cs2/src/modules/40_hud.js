// 40_hud: HUD: per-player cache (only changes are sent), toast, info card, role cards, banner, front headlines (docs/HUD.md)

// ------------------------------------------------------------------ HUD (per-player cache, only changes are sent)
// Layout copies (10 Dec 2026). CS2 packs a custom_hud_layout entity into one buffer of ~16 KB: its panel-id and class-name tables (every
// one ever named, never freed: length + 2 bytes), ~4 bytes for each (player, panel, class) switched on and every player's dialog texts. The
// live JB box crashed past it (PackEntity, Space Racer / IRONFRAME; docs/reference/cs2-gotchas.md); the mock put one trench layout at
// ~21 KB with 22 humans. So the map carries CONFIG.HUD_COPIES copies (tw_hud, tw_hud2.., chain stage 8h_hud) and each human is put on the
// copy with the fewest humans. Every panel is hidden until its "show" class is on, so a copy shows nothing to the players it does not
// serve. Each copy keeps an estimate of its packed size; a send that would take it past CONFIG.HUD_PACK_BUDGET waits (the cache is left
// as it was, so it is tried again) and the console says so once.
// Hidden panels carry no text: a text whose panel group is hidden is only remembered (w) and sent when the group's "show" goes on; the
// group's texts are cleared when it goes off (texts were two thirds of the estimate).
const HUD_KIDS = {
  tw_banner: ["tw_banner_title", "tw_banner_sub"], tw_score: ["tw_sc_text", "tw_sc_sub"],
  tw_brief: ["tw_brief_role", "tw_brief_l1", "tw_brief_l2", "tw_brief_l3", "tw_brief_count"],
  tw_status: ["tw_st_role", "tw_st_l1", "tw_st_l2", "tw_st_l3"],
  tw_info: ["tw_info_title", "tw_info_l1", "tw_info_l2", "tw_info_l3", "tw_info_l4", "tw_info_l5", "tw_info_foot"],
  tw_prompt: ["tw_prompt_text"], tw_toast: ["tw_toast_text"], tw_target: ["tw_t_range", "tw_t_grid", "tw_t_tube", "tw_t_state"],
  tw_fly: ["tw_fly_info", "tw_hdg_txt", "tw_alt_drum", "tw_ammo_txt"],
};
const HUD_GROUP = {};
for (const g in HUD_KIDS) for (const k of HUD_KIDS[g]) HUD_GROUP[k] = g;
const hudCopies = [];          // k -> { name, ent, n: humans on it, bytes, ids: Set, names: Set, said }
function hudCopy(k) {
  let c = hudCopies[k];
  if (!c) { c = { name: k ? CONFIG.HUD + (k + 1) : CONFIG.HUD, ent: undefined, n: 0, bytes: 0, ids: new Set(), names: new Set(), said: false }; hudCopies[k] = c; }
  if (!live(c.ent)) {
    const e = byName(c.name);
    if (e && e !== c.ent) { c.ent = e; c.bytes = 0; c.ids.clear(); c.names.clear(); c.said = false; for (const q of players.values()) if (q.hc === k) { q.hudOn = 0; q.hudTxt = 0; q.hud.clear(); } }
    else if (!e) c.ent = undefined;
  }
  return c.ent ? c : undefined;
}
// the copy for player p (put on the copy with the fewest humans the first time, or when his copy is gone)
function hudOf(p) {
  if (p.hc >= 0) { const c = hudCopy(p.hc); if (c) return c; hudCopies[p.hc].n = Math.max(0, hudCopies[p.hc].n - 1); p.hc = -1; p.hudOn = 0; p.hudTxt = 0; p.hud.clear(); }
  let best = -1;
  for (let k = 0; k < Math.max(1, CONFIG.HUD_COPIES || 1); k++) { const c = hudCopy(k); if (c && (best < 0 || c.n < hudCopies[best].n)) best = k; }
  if (best < 0) return undefined;
  p.hc = best; hudCopies[best].n++;
  return hudCopies[best];
}
function hudTable(c, id, cls) {
  let add = 0;
  if (!c.ids.has(id)) add += id.length + 2;
  if (cls && !c.names.has(cls)) add += cls.length + 2;
  return add;
}
function hudNote(c, id, cls) {
  if (!c.ids.has(id)) { c.ids.add(id); c.bytes += id.length + 2; }
  if (cls && !c.names.has(cls)) { c.names.add(cls); c.bytes += cls.length + 2; }
}
function hudRoom(c, add) {
  if (add <= 0 || c.bytes + add <= (CONFIG.HUD_PACK_BUDGET || 1e9)) return true;
  if (!c.said) { c.said = true; Console.Log("[tw] HUD byte budget: " + c.name + " ~" + Math.round(c.bytes) + " of " + CONFIG.HUD_PACK_BUDGET + " bytes with " + c.n + " players; parts of their HUD wait"); }
  stats.hudHeld++;
  return false;
}
// one record per panel id and player ({ t: text sent, w: text wanted, c: class -> on, s: group -> class }): no key strings are built per
// call (they were 40 % of the script's time at 64 players, as monsoon found)
function hrec(p, id) { let r = p.hud.get(id); if (!r) { r = { t: "", w: "", c: {}, s: {} }; p.hud.set(id, r); } return r; }
function hSend(p, c, id, r, text) {
  const add = (text ? text.length + 4 : 0) - (r.t ? r.t.length + 4 : 0);
  if (!hudRoom(c, add + hudTable(c, id, ""))) return false;
  c.ent.SetDialogVariableStringForPlayer(p.slot, id, "v", text);
  hudNote(c, id, ""); c.bytes += add; p.hudTxt += add; r.t = text;
  return true;
}
function hText(p, id, text) {
  if (p.bot) return;                  // bots have no screen (and it costs script time)
  text = String(text === undefined || text === null ? "" : text);
  const r = hrec(p, id);
  r.w = text;
  const g = HUD_GROUP[id];
  if (g && !(p.hud.get(g) || { c: {} }).c.show) text = "";   // its panel is hidden: remembered, sent when it shows
  if (r.t === text) return;
  const c = hudOf(p); if (!c) return;
  hSend(p, c, id, r, text);
}
function hClass(p, id, cls, on) {
  if (p.bot) return;
  const r = hrec(p, id);
  if (r.c[cls] === on) {
    if (on && cls === "show" && HUD_KIDS[id] && p.hc >= 0 && hudCopies[p.hc].said) hudKids(p, hudCopies[p.hc], id, true);   // a text the budget held back
    return;
  }
  const c = hudOf(p); if (!c) return;
  if (on && !hudRoom(c, 4 + hudTable(c, id, cls))) return;
  c.ent.SetHasClassForPlayer(p.slot, id, cls, on);
  hudNote(c, id, cls);
  const was = !!r.c[cls]; r.c[cls] = on;
  if (on !== was) { c.bytes += on ? 4 : -4; p.hudOn += on ? 1 : -1; }
  if (cls === "show" && HUD_KIDS[id]) hudKids(p, c, id, on);
}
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
  if (cls && !old && !hudRoom(c, 4 + hudTable(c, id, cls))) return;
  if (cls && old && !hudRoom(c, hudTable(c, id, cls))) return;
  if (old) c.ent.SetHasClassForPlayer(p.slot, id, old, false);
  if (cls) { c.ent.SetHasClassForPlayer(p.slot, id, cls, true); hudNote(c, id, cls); }
  const d = (cls ? 1 : 0) - (old ? 1 : 0); c.bytes += 4 * d; p.hudOn += d;
  r.s[group] = cls;
}
// back to the layout's own state for this player on every copy (a slot that changed hands, a client that was still loading when classes
// were sent: they are lost, and the cache would think them drawn; cs2-gotchas), then everything is sent again from the cache being empty.
// leave: the player is gone, his copy is freed
function hudReset(p, leave) {
  for (let k = 0; k < Math.max(1, CONFIG.HUD_COPIES || 1); k++) { const c = hudCopy(k); if (c) { try { c.ent.ResetForPlayer(p.slot); } catch (e) {} } }
  if (p.hc >= 0 && hudCopies[p.hc]) {
    const c = hudCopies[p.hc]; c.bytes -= p.hudOn * 4 + p.hudTxt;
    if (leave) { c.n = Math.max(0, c.n - 1); p.hc = -1; }
  }
  p.hudOn = 0; p.hudTxt = 0; p.hud.clear(); stats.hudResets++;
}
function toast(p, text, secs) { hText(p, "tw_toast_text", text); p.toastUntil = now() + (secs || 3); }
function info(p, title, lines, foot, secs) {
  hText(p, "tw_info_title", title);
  for (let k = 0; k < 5; k++) hText(p, "tw_info_l" + (k + 1), lines[k] || "");
  hText(p, "tw_info_foot", foot || "");
  p.infoUntil = now() + (secs || 9);
}
function roleCard(p, role) {
  const team = p.team === T || p.team === CT ? p.team : CT;
  if (role === "infantry") return info(p, "RIFLEMAN", [CONFIG.RIFLE_NAME[team], "Hold the fire trench.", "Kill streaks earn better weapons.",
    "[SHIFT+E] or /swap: change weapon."], "/infantry: swap over at once when out of the fight.");
  if (role === "mortar") return info(p, "MORTAR CREW", ["Two to a tube.", "[E] at the plotting table, [WASD] to aim.", "[MOUSE 1] set target, [SPACE] fire.", "[E] at the ammo box for a round."],
    "/mortar: swap over at once when out of the fight.");
  if (role === "air") return info(p, "PILOT", ["/air to volunteer.", "[MOUSE] steer, [W/S] throttle, [A/D] roll.", "[MOUSE 1] guns, [MOUSE 2] bomb.", "Two sorties, then back to the line."],
    CONFIG.AIR_ENABLED ? "Volunteered. You're first in line for the next aircraft." : "No aircraft on this front yet.");
}
function banner(p, title, sub, secs) { hText(p, "tw_banner_title", title); hText(p, "tw_banner_sub", sub); p.bannerUntil = now() + (secs || 5); }
// a front-wide headline ("THE WAY TO THE WOOD IS OPEN - ladder at the north end..."): the part before " - " is the title, the rest
// (first letter raised) the line under it; bots are skipped by hText
function headline(p, msg, secs) {
  const i = String(msg).indexOf(" - ");
  const sub = i < 0 ? "" : msg.slice(i + 3);
  banner(p, i < 0 ? msg : msg.slice(0, i), sub.charAt(0).toUpperCase() + sub.slice(1), secs);
}
