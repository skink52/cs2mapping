// ------------------------------------------------------------------ 71_hud: panels. Words on screen are few and plain (docs/SCRIPT_HUD.md has the ids, the classes and the pictures)
// A panel is shown by the class "show"; the text variable of every label is "t". Drawing the same thing again costs no call.
/** @type {{ text: string, tone: string, at: number, seq: number }[]} */
const feedLines = [];
let feedSeq = 0;
const isUp = (p) => { const r = rosterAt[p.slot]; return !!r && r.alive; };
const mmss = (s) => { const n = Math.max(0, Math.ceil(s)); return Math.floor(n / 60) + ":" + (n % 60 < 10 ? "0" : "") + (n % 60); };
const W20 = Array.from({ length: 21 }, (_, i) => "w" + i), C10 = Array.from({ length: 11 }, (_, i) => "c" + i);
const barW = (x) => W20[clampN(Math.round((x || 0) * 20), 0, 20)];
const inFight = (p) => isUp(p) && p.deployed && !game.over;
const sees = (p, at) => TNOW - at < CONFIG.HUD.CARD_STALE;
const feedUp = (p, i) => !!feedLines[i] && TNOW - feedLines[i].at <= CONFIG.HUD.FEED_TIME && hqShown(p, "cf_feed_" + (i + 1));
Object.assign(HUD_RULES, {
  cf_obj: (p) => onSide(p),      // always: it lies over CS2's own clock and portraits
  cf_cap: (p) => inFight(p) && !!capFlag(p),
  cf_prompt: (p) => isUp(p) && p.deployed && !p.seat && !!p.ptText && !p.hold.kind,
  cf_hold: (p) => isUp(p) && (!!p.hold.kind || p.stk.fAt > 0 || !!p.tkHold),
  cf_toast: (p) => TNOW < p.hudp.toastUntil,
  cf_ann: (p) => TNOW < p.hudp.annUntil,
  cf_brief: (p) => onSide(p) && isUp(p) && !p.deployed && !game.over,
  cf_veh: (p) => inFight(p) && !!p.seat && !!p.seat.v && sees(p, p.hudp.vehAt),
  cf_gun: (p) => inFight(p) && !!p.seat && !!p.seat.v && sees(p, p.hudp.gunAt),
  cf_feed_1: (p) => feedUp(p, 0), cf_feed_2: (p) => feedUp(p, 1), cf_feed_3: (p) => feedUp(p, 2),
  cf_end: () => game.over && !!game.end,
});
Object.assign(HUD_TEXTS, {
  cf_toast: ["cf_toast_text"], cf_ann: ["cf_ann_title", "cf_ann_sub"], cf_brief: ["cf_brief_class", "cf_brief_gun", "cf_brief_count", "cf_brief_n1", "cf_brief_n2", "cf_brief_n3", "cf_brief_n4", "cf_brief_does"],
  cf_hold: ["cf_hold_text"], cf_veh: ["cf_veh_ammo", "cf_veh_mate"], cf_gun: ["cf_gun_left"],
  cf_end: ["cf_end_title", "cf_end_sub", "cf_end_me"].concat(...[1, 2, 3, 4, 5].map((i) => ["cf_end_" + i, "cf_end_k" + i, "cf_end_f" + i])),
});

// ------------------------------------------------------------------ calls for every part
function toast(p, text, secs) { if (p.bot) return; hText(p, "cf_toast_text", text); hSwap(p, "cf_toast", "size", msgSize(text, "", 15, 22)); p.hudp.toastUntil = TNOW + (secs || CONFIG.HUD.TOAST); hClass(p, "cf_toast", "show", true); }
// a plate as wide as its words: n0, n1 or n2 (tools/cf_hud.py MSG_W); a and b = letters that fit the first two
function msgSize(text, sub, a, b) { const n = Math.max(String(text).length, String(sub || "").length * 0.6); return n <= a ? "n0" : n <= b ? "n1" : "n2"; }
// tone: e | w | n
function feed(text, tone) { feedLines.push({ text, tone: tone || "n", at: TNOW, seq: ++feedSeq }); while (feedLines.length > CONFIG.HUD.FEED_LINES) feedLines.shift(); }
// p null = everybody. kind: round | good | bad | warn. rank: 0 flags under attack, 1 flags, 2 the rest, 3 gunship, round and last tickets.
// A lower rank never wipes a higher one off the screen: the best of them waits its turn, rank 0 does not (the feed has it)
function announce(p, title, sub, kind, secs, rank) {
  if (!p) { for (const q of players.values()) if (!q.bot) announce(q, title, sub, kind, secs, rank); return; }
  if (p.bot) return;
  const pr = kind === "warn" ? 0 : 2, rk = rank === undefined ? 2 : rank, H = p.hudp;
  if (TNOW < H.annUntil && rk < H.annRank) { if (rk > 0 && (!H.annNext || rk >= H.annNext[4])) H.annNext = [title, sub, kind, secs, rk, TNOW]; return; }
  H.annRank = rk; H.annNext = null;
  hText(p, "cf_ann_title", title, pr); hText(p, "cf_ann_sub", sub, pr); hSwap(p, "cf_ann", "kind", "k_" + kind, pr); hClass(p, "cf_ann", "solo", !sub, pr); hSwap(p, "cf_ann", "size", msgSize(title, sub, 10, 15), pr); hClass(p, "cf_ann", "show", true, pr);
  H.annUntil = TNOW + (secs || 3);
}
// what had to wait comes next, unless it is stale by then
function annStep(p) {
  const H = p.hudp, q = H.annNext; H.annNext = null; H.annRank = 0;
  if (q && TNOW - q[5] < CONFIG.HUD.ANN_WAIT) announce(p, q[0], q[1], q[2], q[3], q[4]); else hClass(p, "cf_ann", "show", false);
}
// once a player, at most three words
function hintOnce(p, key, text) { if (p.bot || p.hudp.hints.has(key)) return; p.hudp.hints.add(key); toast(p, text, 4); }
function drawPrompt(p, key, text) { if (text) { hText(p, "cf_prompt_key", key); hText(p, "cf_prompt_text", text); } hClass(p, "cf_prompt", "show", !!text && HUD_RULES.cf_prompt(p)); }
function drawHold(p, text, frac) {
  if (p.bot) return;
  if (text) { hText(p, "cf_hold_text", text); hSwap(p, "cf_hold_bar", "w", barW(frac)); }
  hClass(p, "cf_hold", "show", !!text);
}
// the tank's card. d = { hp 0..1, reload 0..1 (1 = ready), limp, turret: degrees left of the hull's nose, seats: [my seat, the other seat: 0 | 1 | a name], ammo, heat 0..1 (roof gun) } | null
function drawVehicle(p, d) {
  if (p.bot) return;
  hClass(p, "cf_veh", "show", !!d); if (!d) { p.hudp.vehAt = -99; return; }
  p.hudp.vehAt = TNOW;
  const mine = d.seats ? d.seats[0] | 0 : 0, mate = d.seats ? d.seats[1] : 0, N = Math.round(360 / CONFIG.HUD.TURRET), half = N / 2;
  hClass(p, "cf_veh", "bike", !!d.bike); hClass(p, "cf_veh", "gun", !!d.bike && !!mine); hSwap(p, "cf_veh_hp", "w", barW(d.hp)); hClass(p, "cf_veh", "low", d.hp <= 0.35); hClass(p, "cf_veh", "limp", d.limp);
  const r = d.heat === undefined ? (d.reload === undefined ? 1 : d.reload) : d.heat; hSwap(p, "cf_veh_reload", "w", barW(r));
  hClass(p, "cf_veh", "ready", d.heat === undefined && r >= 0.995);
  hSwap(p, "cf_veh_turret", "r", "r" + (((half - Math.round((d.turret || 0) / CONFIG.HUD.TURRET)) % N) + N) % N);
  hText(p, "cf_veh_ammo", d.ammo); hSwap(p, "cf_veh_seats", "s", "s" + (mine ? 1 : 0) + (mate ? "f" : "e")); hText(p, "cf_veh_mate", typeof mate === "string" ? mate.slice(0, 12) : "", 3);
}
// the gunner's sight. d = { gun 0..2, left s, flares, hp 0..1, bars: [25, 40, 105 mm: 0..1, 1 = ready], heat 0..1 (only the chosen gun, when bars is missing), warn: true = a missile comes, limit: true = out of the gun's arc } | null
function drawGunner(p, d) {
  if (p.bot) return;
  hClass(p, "cf_gun", "show", !!d); if (!d) { p.hudp.gunAt = -99; return; }
  p.hudp.gunAt = TNOW;
  const g = d.gun | 0; hSwap(p, "cf_gun", "g", "g" + g, 1); hClass(p, "cf_gun", "warn", d.warn, 0); hClass(p, "cf_gun", "limit", d.limit, 1);
  hText(p, "cf_gun_left", mmss(d.left)); hClass(p, "cf_gun", "short", d.left < 10);
  hSwap(p, "cf_gun", "fl", "f" + clampN(d.flares | 0, 0, 2)); if (d.hp !== undefined) hSwap(p, "cf_gun_hp", "w", barW(d.hp));
  for (let i = 0; i < 3; i++) hSwap(p, "cf_gun_b" + i, "w", barW(d.bars ? d.bars[i] : i === g ? 1 - (d.heat || 0) : 1));
}

// ------------------------------------------------------------------ the strip: flags, tickets, clock, the aircraft in the sky. All of it but the clock and the "here" mark is the same
// for everybody, so it is compared once a tick for the server; a man whose screen has the newest version is passed over
const obj = { ver: 0, at: -1, sig: "" };
function objVersion() {
  if (obj.at === TICK) return obj.ver;
  obj.at = TICK; const g = gsPhase(); let s = (game.tickets[T] | 0) + "," + (game.tickets[CT] | 0) + (game.bleeding[T] ? "b" : ".") + (game.bleeding[CT] ? "b" : ".") + g.state + g.team;
  for (const f of flags) s += f.active ? "|" + f.owner + f.capTeam + Math.round(f.prog * 10) + (f.state === "contested" ? "x" : "") : "|-";
  if (s !== obj.sig) { obj.sig = s; obj.ver++; }
  return obj.ver;
}
const ownCls = (f) => (!f.active ? "locked" : f.owner === T ? "own_e" : f.owner === CT ? "own_w" : "own_n");
const byCls = (t) => (t === T ? "by_e" : t === CT ? "by_w" : "");
function drawObjective(p) {
  const hp = p.hudp, on = HUD_RULES.cf_obj(p);
  hClass(p, "cf_root", "on", true); hClass(p, "cf_obj", "show", on); if (!on) return;
  const v = objVersion(), key = p.team + p.here;
  if (hp.objSeen !== v || hp.objDue || hp.objHere !== key) {
    hp.objSeen = v; hp.objHere = key; hp.objDue = false;
    hSwap(p, "cf_obj", "me", p.team === T ? "me_e" : "me_w");
    for (const f of flags) {
      const id = "cf_flag_" + f.id;
      hSwap(p, id, "own", ownCls(f)); hSwap(p, id, "cap", C10[clampN(Math.round(f.prog * 10), 0, 10)]); hSwap(p, id, "by", byCls(f.capTeam));
      hClass(p, id, "contest", f.state === "contested"); hClass(p, id, "here", p.here === f.id);
    }
    for (const t of TEAMS) { const s = t === T ? "e" : "w"; hText(p, "cf_tk_" + s, Math.round(game.tickets[t])); hClass(p, "cf_tk_" + s, "bleed", game.bleeding[t]); hSwap(p, "cf_tb_" + s, "w", barW(game.tickets[t] / Math.max(1, game.full)), 3); }
    const g = gsPhase(), up = g.state !== "none" && !!g.team; hSwap(p, "cf_air", "air", up ? (g.team === T ? "air_e" : "air_w") : ""); hClass(p, "cf_air", "call", up && g.state === "called");
  }
  const left = Math.max(0, Math.ceil(game.phase === "battle" ? CONFIG.PHASE.ROUND - (TNOW - game.start) : (game.phaseEnd || TNOW) - TNOW));
  if (left !== hp.objSec) { hp.objSec = left; hText(p, "cf_clock", mmss(left)); }      // the only clock on screen: the strip covers CS2's
  { const g = p.deployed && !p.seat && !game.over; hText(p, "cf_tag", g ? classOf(p.cls).label : "", 3); hClass(p, "cf_tag", "on", g, 3); } const k = p.deployed && !p.seat && p.streak > 0; hText(p, "cf_streak", k ? p.streak : "", 3); hClass(p, "cf_streak", "on", k, 3);
}
// the flag he stands at, while something happens to it
function capFlag(p) { const f = p.here ? flagById(p.here) : null; return f && f.active && game.phase === "battle" && (f.prog > 0 || f.state === "contested") ? f : null; }
function drawCap(p) {
  const f = p.deployed ? capFlag(p) : null; if (!f && !hqShown(p, "cf_cap")) return;
  hClass(p, "cf_cap", "show", !!f); if (!f) return;
  hSwap(p, "cf_cap", "ltr", "l" + f.id); hSwap(p, "cf_cap", "own", ownCls(f)); hSwap(p, "cf_cap", "by", byCls(f.capTeam)); hClass(p, "cf_cap", "contest", f.state === "contested"); hSwap(p, "cf_cap_bar", "w", barW(f.prog));
}
function drawFeed(p) {
  if (p.hudp.feedSeq === feedSeq && !(feedLines.length && TNOW - feedLines[0].at > CONFIG.HUD.FEED_TIME)) return;
  p.hudp.feedSeq = feedSeq;
  for (let i = 0; i < CONFIG.HUD.FEED_LINES; i++) { const l = feedLines[i], id = "cf_feed_" + (i + 1), on = !!l && TNOW - l.at <= CONFIG.HUD.FEED_TIME; if (on) { hText(p, id, l.text, 3); hSwap(p, id, "tone", "t_" + l.tone, 3); } hClass(p, id, "show", on, 3); }
}

// ------------------------------------------------------------------ the briefing room: the classes, the deploy place, the seconds left
function drawBrief(p) {
  const on = HUD_RULES.cf_brief(p); if (!on && !hqShown(p, "cf_brief")) return;
  hClass(p, "cf_brief", "show", on); if (!on) return;
  const L = CONFIG.CLASS_ORDER; hSwap(p, "cf_brief", "pick", "k" + Math.max(0, L.indexOf(p.cls)));
  hText(p, "cf_brief_class", classOf(p.cls).label); hText(p, "cf_brief_gun", CONFIG.KITS[classKit(p)].name[p.team]);
  hText(p, "cf_brief_does", classOf(p.cls).does || ""); hSwap(p, "cf_brief", "side", p.team === T ? "ce" : "cw");
  for (let i = 0; i < L.length; i++) {
    const C = CONFIG.CLASSES[L[i]]; let n = 0; if (C && C.max) for (const r of roster) if (r.team === p.team && (r.p.cls === L[i] || r.p.clsNext === L[i])) n++;
    hText(p, "cf_brief_n" + (i + 1), C && C.max ? n + "/" + classLimit(p.team, L[i]) : "", 3); hClass(p, "cf_brief_n" + (i + 1), "full", !!C && !!C.max && n >= classLimit(p.team, L[i]) && p.cls !== L[i]);
  }
  const s = flagById(p.spawnSel), at = s && flagOpen(s, p.team) ? s.id : "base";
  hSwap(p, "cf_brief", "at", "at_" + at); for (const f of flags) hClass(p, "cf_sp_" + f.id, "open", flagOpen(f, p.team));
  hText(p, "cf_brief_count", Math.max(0, Math.ceil(p.deployAt - TNOW)));
}

// ------------------------------------------------------------------ the end of a round
function drawEnd(p) {
  const e = game.end, on = !!e && game.over; if (!on && !hqShown(p, "cf_end")) return;
  hClass(p, "cf_end", "show", on); if (!on) return;
  hText(p, "cf_end_title", e.title); hText(p, "cf_end_sub", e.sub); hSwap(p, "cf_end", "win", game.winner === T ? "win_e" : game.winner === CT ? "win_w" : "");
  hText(p, "cf_end_me", "YOU  " + p.rk + " KILLS  " + p.caps + " FLAGS");
  for (let i = 0; i < 5; i++) { const t = e.top[i], n = i + 1; hText(p, "cf_end_" + n, t ? String(t.name).slice(0, 20) : ""); hText(p, "cf_end_k" + n, t ? t.kills : ""); hText(p, "cf_end_f" + n, t ? t.caps : ""); hSwap(p, "cf_end_" + n, "tone", t ? (t.team === T ? "t_e" : "t_w") : ""); }
}

// ------------------------------------------------------------------ step 13: each human in his own ticks; nothing is composed for a man whose screen is not up
function tickHud() {
  const H = CONFIG.HUD;
  for (const r of roster) {
    const p = r.p; if (p.bot || !hqUp(p)) continue;
    const hp = p.hudp;
    if (hqPhase(p, H.CARD_HZ)) {
      if (p.deployed) { if (!p.seat) drawPrompt(p, "E", p.ptText); else hClass(p, "cf_prompt", "show", false); }
      if (TNOW >= hp.toastUntil && hqShown(p, "cf_toast")) hClass(p, "cf_toast", "show", false);
      if (TNOW >= hp.annUntil && hqShown(p, "cf_ann")) annStep(p);
      if (hp.sightOn || hp.arcs) sightTick(p, r);
      if (!game.over) runHook("hud", p, r.pawn);
    }
    if (hqPhase(p, H.OBJ_HZ)) {
      drawObjective(p); if (!game.over) drawCap(p); else { hClass(p, "cf_cap", "show", false); drawEnd(p); }
      if (SHED < 1 || ((TICK + p.slot * 5) & 63) === 0) drawFeed(p);
    }
    if (hqPhase(p, H.BRIEF_HZ)) drawBrief(p);
    if (hqPhase(p, 1 / H.GUARD)) { hqGuard(p); if (!game.over) drawEnd(p); }
  }
}
