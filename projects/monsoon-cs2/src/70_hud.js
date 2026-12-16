// ------------------------------------------------------------------ 70_hud: role cards, objective bar, instruments, board (ids: docs/SCRIPT.md "HUD contract")
const NEEDLE = (deg) => "a" + (((Math.round(deg / 5) % 72) + 72) % 72);
// a signed needle for the horizon's roll (x0..x72 = -180..+180, x36 level): swinging through level never crosses the 0 / 360 seam,
// which the css transition would spin a whole turn (fix pass 16 Dec; mv_hud.py ".Rot.xN")
const NEEDLE_S = (deg) => "x" + clampN(Math.round(wrap180(deg) / 5) + 36, 0, 72);
function roleCard(p, role) {
  const team = p.team === T || p.team === CT ? p.team : CT;
  // (the card's lines are 320 px of 19 px text: about 34 characters; playtest 1 found pass 1's 70-character lines would not fit)
  if (role === "infantry") return info(p, "INFANTRY", ["Stand at a flag pole to take it", "Hold 3 flags: their tickets bleed",
    "E at a rack or held crate: kit", "Hold E on far ground: fire mission", "E: board a helicopter / man a gun"], "!spawn picks where you deploy");
  if (role === "artillery") return info(p, team === T ? "ROCKET BATTERY" : "HOWITZER BATTERY", ["Two to a gun. E at the rack: round",
    "E at the gun: load. E at the board", "WASD aims, MOUSE1 locks, R: mission", team === T ? "SPACE: salvo (up to 4 rockets)" : "SPACE fires. MOUSE2 at rack: shell",
    "Hold E on a hit gun: repair"], "You join a crew when a seat is free");
  if (role === "air") return info(p, "AIRCREW", ["SPACE climbs, CTRL descends", "Mouse turns, WASD moves", "Land slow and level. E: out",
    "MOUSE1: rockets or the nose gun", "Your pad repairs and re-arms"], "!controls in the seat: every key");
}
// G = the gun's config (belt, reload). The belt read-out has its own label when the HUD has one (mv_gun_ammo, "HUD additions");
// until then it rides on the name line, in steps of 5 rounds so the text is not re-sent for every shot.
function drawGun(p, name, st, G) {
  hClass(p, "mv_gun", "show", true);
  hClass(p, "mv_gun", "hot", st.locked);
  let ammo = "";
  if (G && G.belt) ammo = st.reloadAt ? "RELOADING " + Math.max(1, Math.ceil(st.reloadAt - TNOW)) + " s" : "BELT " + (st.ammo === undefined ? G.belt : st.ammo);
  if (hudHas("mv_gun_ammo")) { hText(p, "mv_gun_name", name); if ((tickNo + p.slot) % 4 === 0 || st.reloadAt) hText(p, "mv_gun_ammo", ammo); }
  else hText(p, "mv_gun_name", ammo ? name + "   " + (st.reloadAt ? ammo : "BELT " + Math.ceil((st.ammo === undefined ? G.belt : st.ammo) / 5) * 5) : name);
  hSwap(p, "mv_gun_heat", "heat", "ht" + clampN(Math.round(st.heat * 10), 0, 10));
}
// ------------------------------------------------------------------ HUD call budget (Hellmatch style): CONFIG.HUDCFG.BUDGET calls a tick for
// everyone. A draw asks hudRoom first; one that would go over waits a tick (its panels keep what they show) and that player is served
// first next tick (STARVED_SHARE of the budget is kept for the players held back). hudCalls is 10_util's counter (90_main zeroes it
// once a minute: a smaller number than the tick's base means it was zeroed this tick).
let hudTickAt = -1, hudTickBase = 0, hudStarved = new Set(), hudStarvedNext = new Set(), hudHeld = 0;
function hudRoom(p, need) {
  if (tickNo !== hudTickAt) { hudTickAt = tickNo; hudTickBase = hudCalls; hudStarved = hudStarvedNext; hudStarvedNext = new Set(); }
  if (hudCalls < hudTickBase) hudTickBase = hudCalls;
  const B = CONFIG.HUDCFG.BUDGET || 600, used = hudCalls - hudTickBase;
  const cap = hudStarved.has(p.slot) || !hudStarved.size ? B : B * (1 - (CONFIG.HUDCFG.STARVED_SHARE || 0.5));
  if (used + (need || 0) <= cap) return true;
  hudStarvedNext.add(p.slot); hudHeld++; stats.hudHeld = hudHeld;      // (the perf line and the mock's budget test read it)
  return false;
}
// timers of the overhaul panels: the announcement, the help popup (gone as soon as the info card is posted over it), the win screen
// outside the end phase, and a sight nobody redrew for SIGHT_STALE s. Run with the objective strip (every 16 ticks per player).
function hudTimers(p) {
  if (p.bot) return;
  if (p.annUntil && TNOW >= p.annUntil) { p.annUntil = 0; hClass(p, "mv_announce", "show", false); }
  if (p.helpUntil && (TNOW >= p.helpUntil || p.infoUntil > p.helpInfo)) { p.helpUntil = 0; hClass(p, "mv_help", "show", false); }
  if (p.endOn && game.phase !== "end" && !game.over) { p.endOn = false; hClass(p, "mv_end", "show", false); }
  if (p.sightShown && TNOW - (p.sightAt || 0) > (CONFIG.HUDCFG.SIGHT_STALE || 0.5)) drawSight(p, { xhair: "off" });
  // overhaul 2: the class popup's timer; the aid pill goes with the status box (drawStatus marks it seen); a missile cue nobody
  // redrew for MSL_STALE s is cleared (a caller that forgets it on death / leaving the seat)
  if (p.clsUntil && TNOW >= p.clsUntil) { p.clsUntil = 0; hClass(p, "mv_cls", "show", false); }
  if (p.aidHud >= 0 && TNOW - (p.statusSeen || -99) > (CONFIG.HUDCFG.AID_STALE || 1.5)) hClass(p, "mv_aid", "show", false);
  if (p.mslOn && TNOW - (p.mslAt || 0) > (CONFIG.HUDCFG.MSL_STALE || 0.6)) missileState(p, null);
}
const mmss = (s) => { s = Math.max(0, Math.ceil(s)); return Math.floor(s / 60) + ":" + ("0" + (s % 60)).slice(-2); };
// the objective strip (always on: briefing room, alive, dead). Reads game.phase ('prep' | 'battle' | 'end'), game.phaseEnd, and per
// flag owner / prog / capTeam / contested / state ('idle' | 'capturing' | 'blocked' | 'contested' | 'reverting') / need / n (a number
// or { 2, 3 }) / att. Every field may be missing (an older 60_conquest): the strip falls back on what the flag has.
function drawObjective(p) {
  if (p.bot) return;
  hudTimers(p);                                  // (not budgeted: every 16 ticks per player, and the cache makes a steady strip free)
  const C = CONFIG.CONQUEST, ph = game.phase || (game.over ? "end" : "battle");
  hClass(p, "mv_obj", "show", true);
  hSwap(p, "mv_obj", "me", p.team === T ? "me_t" : p.team === CT ? "me_ct" : "");
  for (const f of flags) {
    const id = "mv_flag_" + f.id;
    hSwap(p, id, "own", f.owner === T ? "own_t" : f.owner === CT ? "own_ct" : "own_n");
    hSwap(p, id, "cap", "cap" + clampN(Math.round(f.prog * 10), 0, 10));
    if (f.capTeam) hSwap(p, id, "capt", f.capTeam === T ? "capt_t" : "capt_ct");
    const st = f.state || (f.contested ? "contested" : f.prog > 0 && f.capTeam ? "capturing" : "idle");
    hClass(p, id, "contest", st === "contested" || (st === "blocked" && f.contested) || (!f.state && f.contested));
    hClass(p, id, "here", p.here === f.id);
    // the effective rule for the side that is at it (or the reader's side): 60_conquest lowers it to 1 while that side is small
    // (fix pass 16 Dec: the strip read the static f.need and said NEED 2 where one man captures)
    const by = f.capTeam || 0, at = by || (f.n && f.n[T] > 0 ? T : f.n && f.n[CT] > 0 ? CT : 0) || p.team;
    const need = typeof flagNeed === "function" && (at === T || at === CT) ? flagNeed(f, at) : f.need || 1;
    const men = typeof f.att === "number" ? f.att : typeof f.n === "number" ? f.n : f.n && by ? f.n[by] | 0 : 0;
    let tag = "", tone = "";
    if (st === "capturing") { tag = "CAPTURING"; tone = by === T ? "fs_t" : by === CT ? "fs_ct" : "fs_dim"; }
    // a defender in the circle freezes his side's flag whatever the count: DEFENDED; too few attackers alone: BLOCKED men/need
    else if (st === "blocked") { tag = f.contested ? "DEFENDED" : need > 1 && men < need ? "BLOCKED " + men + "/" + need : "BLOCKED"; tone = "fs_warn"; }
    else if (st === "contested") { tag = "CONTESTED"; tone = "fs_warn"; }
    else if (st === "reverting") { tag = "REVERTING"; tone = "fs_dim"; }
    else if (f.owner !== p.team && (p.team === T || p.team === CT) && (typeof flagNeed === "function" ? flagNeed(f, p.team) : f.need || 1) > 1) tag = "NEED " + (typeof flagNeed === "function" ? flagNeed(f, p.team) : f.need);
    hText(p, "mv_fst_" + f.id, tag);
    hSwap(p, "mv_fst_" + f.id, "fs", tone);
  }
  for (const team of TEAMS) {
    const tg = tagOf(team);
    hText(p, "mv_tk_" + tg, String(Math.max(0, Math.round(game.tickets[team]))));
    hClass(p, "mv_tk_" + tg, "bleed", game.bleeding[team]);
    hSwap(p, "mv_tkbar_" + tg, "w", "w" + clampN(Math.round(20 * game.tickets[team] / Math.max(1, C.TICKETS)), 0, 20));
  }
  hText(p, "mv_phase", ph === "prep" ? "PREPARE" : ph === "end" ? "ROUND OVER" : "BATTLE");
  hSwap(p, "mv_phase", "ph", "ph_" + ph);
  const left = ph === "prep" || ph === "end" ? (game.phaseEnd || TNOW) - TNOW : game.over ? 0 : C.ROUND_SECONDS - (TNOW - game.start);
  hText(p, "mv_clock", mmss(left));
}
// ------------------------------------------------------------------ announce / helpPopup / drawEnd (overhaul 1 contract)
// a big centre announcement for p (null = every human). kind: cap_t cap_ct (that side took a flag) lost_t lost_ct (that side lost one)
// round warn info. Tone and badge are as the reader sees it; a title starting with a flag letter ("B BRIDGE CAPTURED") puts that letter
// on the badge. Each one flips pop1 / pop2 so the drop-in plays again (a Panorama animation replays only when its name changes).
function announce(p, title, sub, kind, secs) {
  if (!p) { for (const q of players.values()) if (!q.bot && hudReady(q)) announce(q, title, sub, kind, secs); return; }
  if (p.bot) return;
  const m = /^(cap|lost)_(t|ct)$/.exec(kind || ""), mine = p.team === T || p.team === CT ? tagOf(p.team) : "";
  let tone = "an_neutral", badge = "bd_n";
  if (m) {
    const side = m[2], other = side === "t" ? "ct" : "t";
    badge = "bd_" + (m[1] === "cap" ? side : other);
    tone = !mine ? "an_neutral" : (m[1] === "cap") === (mine === side) ? "an_good" : "an_bad";
  } else if (kind === "warn") tone = "an_warn";
  const L = /^([A-E])\s/.exec(String(title || ""));
  hText(p, "mv_an_title", title || ""); hText(p, "mv_an_sub", sub || "");
  hSwap(p, "mv_announce", "tone", tone); hSwap(p, "mv_announce", "bd", badge);
  hSwap(p, "mv_announce", "ltr", L && m ? "ltr_" + L[1].toLowerCase() : "");
  p.annPop = p.annPop === 1 ? 2 : 1;
  hSwap(p, "mv_announce", "pop", "pop" + p.annPop);
  hClass(p, "mv_announce", "show", true);
  p.annUntil = TNOW + (secs || CONFIG.HUDCFG.ANNOUNCE_SECS || 4);
}
// the help / controls popup: at most 5 lines of at most 34 characters, a footer; over the info card (which it hides)
function helpPopup(p, title, lines, footer, secs) {
  if (!p || p.bot) return;
  hText(p, "mv_help_title", title || "");
  for (let k = 0; k < 5; k++) hText(p, "mv_help_l" + (k + 1), String((lines || [])[k] || "").slice(0, 34));
  hText(p, "mv_help_foot", footer || "");
  if (p.infoUntil > TNOW) p.infoUntil = TNOW;
  p.helpInfo = p.infoUntil || 0;
  hClass(p, "mv_help", "show", true);
  p.helpUntil = TNOW + (secs || CONFIG.HUDCFG.HELP_SECS || 12);
}
// ------------------------------------------------------------------ overhaul 2: classPopup / aidState / missileState (docs/HUD.md "Overhaul 2")
// The panels are switched on by out/hud.json (hudHas): until docs/SCRIPT.md lists them each one falls back (classPopup -> helpPopup) or
// draws nothing, so a build with an older HUD never sends a panel the layout lacks.
// the class popup: bottom centre (y 740-992), a title, up to 6 lines of CLS_CHARS, a footer; a line starting with ">" (the reader's
// own class in the list) is lit. Replaces the help popup while it is up (one card at a time).
function classPopup(p, title, lines, footer, secs) {
  if (!p || p.bot) return;
  const sec = secs || (CONFIG.GAME && CONFIG.GAME.CLASS_POPUP_SECS) || 6;
  if (!hudHas("mv_cls")) { helpPopup(p, title, (lines || []).slice(0, 5), footer, sec); return; }
  const C = CONFIG.HUDCFG.CLS, L = lines || [];
  const cut = (v, n) => { const t = String(v === undefined || v === null ? "" : v); return t.length > n ? t.slice(0, n - 2) + ".." : t; };
  hText(p, "mv_cls_title", cut(title, C.TITLE_CHARS));
  let hl = 0;
  for (let k = 0; k < C.LINES; k++) {
    const t = cut(L[k], C.CHARS);
    if (!hl && /^\s*>/.test(t)) hl = k + 1;
    hText(p, "mv_cls_l" + (k + 1), t);
  }
  hText(p, "mv_cls_foot", cut(footer, C.FOOT_CHARS));
  hSwap(p, "mv_cls", "hl", hl ? "hl" + hl : "");
  if (p.helpUntil) { p.helpUntil = 0; hClass(p, "mv_help", "show", false); }
  hClass(p, "mv_cls", "show", true);
  p.clsUntil = TNOW + sec;
}
// the aid station pill (left, under the requisition row): secs = seconds to the next medi-shot, 0 = ready, < 0 (or not a number) = hide.
// It shows while the status box does (drawStatus marks the box seen; hudTimers hides the pill AID_STALE s after the box stops).
function aidState(p, secs) {
  if (!p || p.bot || !hudHas("mv_aid")) return;
  const s = typeof secs === "number" && isFinite(secs) ? Math.max(-1, Math.round(secs)) : -1;
  p.aidHud = s;
  if (s < 0) { hClass(p, "mv_aid", "show", false); return; }
  hSwap(p, "mv_aid", "st", s === 0 ? "aid_ready" : "aid_wait");
  hText(p, "mv_aid_txt", s === 0 ? "MEDI-SHOT READY" : "MEDI-SHOT  " + s + " s");
  hClass(p, "mv_aid", "show", TNOW - (p.statusSeen || -99) <= (CONFIG.HUDCFG.AID_STALE || 1.5));
}
// the missile seeker cue (heli track): s = { state: 'off' | 'seek' | 'lock', pip: world point | { pos, far } | null, label?: string }.
// The tone box over the crosshair (MSL SEEKING amber / LOCK - FIRE red, blinking) and a fifth mark on the shared sight grid, projected
// from the camera drawSight last had (so draw the sight first in the same tick): a dashed amber diamond while the seeker hunts, a red
// box round a diamond once locked, an edge arrow when the target is off screen. Call it every tick the cue changes (or at least every
// MSL_STALE s while it is up); state 'off' or null clears it.
function missileState(p, s) {
  if (!p || p.bot || !hudHas("mv_msl")) return;
  const st = s && (s.state === "seek" || s.state === "lock") ? s.state : "off";
  if (st === "off") {
    if (p.mslOn) { p.mslOn = false; hClass(p, "mv_msl", "show", false); hClass(p, "mv_pmsl", "on", false); }
    return;
  }
  p.mslAt = TNOW;
  if (!hudRoom(p, 12)) return;
  p.mslOn = true;
  hSwap(p, "mv_msl", "ms", "ms_" + st); hSwap(p, "mv_pmsla", "ms", "ms_" + st);
  hText(p, "mv_msl_txt", typeof s.label === "string" && s.label ? s.label.slice(0, 18) : st === "lock" ? "LOCK  -  FIRE" : "MSL  SEEKING");
  hClass(p, "mv_msl", "show", true);
  const cam = p.sightCam && TNOW - (p.sightCamAt || 0) < 0.5 ? p.sightCam : null;
  placePip(p, "msl", s.pip || null, cam, cam ? angleBasis(cam.ang) : null);
}
// the win screen. data: { winner, title, sub, tickets: { 2, 3 }, flags: { 2, 3 }, top: [{ name, team, kills, caps }], me, team }
// (60_conquest endData). Redrawn by its caller about once a second: only the countdown changes then.
function drawEnd(p, data) {
  if (!p || p.bot || !data) return;
  const w = data.winner | 0, mine = p.team === T || p.team === CT;
  hSwap(p, "mv_end", "win", w === T ? "win_t" : w === CT ? "win_ct" : "win_n");
  hSwap(p, "mv_end", "res", !w ? "res_draw" : !mine ? "" : w === p.team ? "res_win" : "res_lose");
  hText(p, "mv_end_title", !w ? "STALEMATE" : !mine ? TEAM_NAME[w] + " WINS" : w === p.team ? "VICTORY" : "DEFEAT");
  hText(p, "mv_end_sub", w === CT ? "US FORCES HOLD THE VALLEY" : w === T ? "THE PAVN HOLDS THE VALLEY" : "NO SIDE HOLDS THE VALLEY");
  for (const team of TEAMS) {
    const tg = tagOf(team);
    hText(p, "mv_end_tk_" + tg, String(Math.max(0, Math.round(((data.tickets || {})[team]) | 0))));
    hText(p, "mv_end_fl_" + tg, String(((data.flags || {})[team]) | 0));
  }
  const top = data.top || [];
  for (let k = 0; k < 5; k++) {
    const r = top[k], n = k + 1;
    hText(p, "mv_end_n" + n, r ? n + ".  " + r.name : ""); hSwap(p, "mv_end_n" + n, "tm", r ? (r.team === T ? "tm_t" : r.team === CT ? "tm_ct" : "") : "");
    hText(p, "mv_end_k" + n, r ? String(r.kills | 0) : ""); hText(p, "mv_end_c" + n, r ? String(r.caps | 0) : "");
  }
  const me = data.me, next = game.phaseEnd ? Math.max(0, Math.ceil(game.phaseEnd - TNOW)) : 0;
  hText(p, "mv_end_foot", (me ? "YOU  " + me.kills + " KILLS  " + me.caps + " CAPS     " : "") + (next ? "NEXT ROUND IN " + next : ""));
  hClass(p, "mv_end", "show", true); p.endOn = true;
  hClass(p, "mv_announce", "show", false); p.annUntil = 0;
}
// ------------------------------------------------------------------ drawSight: the shared sight (heli pilot / gunner, emplaced guns)
// s = { xhair: 'off' | 'show' | 'hot' | 'limit', cam: { pos, ang }, pips: { gun, rkt, fpm, bore } } (a pip: a world point, or
// { pos, far }; null = none). Each pip is projected from the camera (mg_trenchwarfare sightProject: d = pt - cam, z = d.f, x = -d.l,
// y = d.u; screen = FOCAL x / z, -FOCAL y / z at 1080 high) and snapped to the shared grid (x0..x159 / y0..y90, STEP px). Past
// EDGE_X / EDGE_Y or behind the camera the gun and rocket pips become an edge arrow (d0..d7, N x 45 degrees clockwise from right),
// the others go off. The hX helpers send only what changed.
const SIGHT_PIPS = ["gun", "rkt", "fpm", "bore"];
function drawSight(p, s) {
  if (!p || p.bot) return;
  const xh = s && s.xhair && s.xhair !== "off" ? s.xhair : "";
  p.sightAt = TNOW; p.sightShown = !!xh;
  if (s && s.cam && s.cam.pos && s.cam.ang) { p.sightCam = s.cam; p.sightCamAt = TNOW; }
  // reserve what a moving sight really sends: the crosshair, then per pip on, x (2: hSwap), y (2), far / edge / arrow (fix pass 16 Dec:
  // it reserved 6 and spent 20-30, so the cap could be overshot several times over)
  let nPip = 0; if (xh && s.pips) for (const k of SIGHT_PIPS) if (s.pips[k]) nPip++;
  if (xh && !hudRoom(p, 3 + 7 * nPip)) return;
  hSwap(p, "mv_xhair", "xh", xh ? "xh_" + xh : "");
  const cam = xh && s.cam && s.cam.pos && s.cam.ang ? s.cam : null, B = cam ? angleBasis(cam.ang) : null, pips = (xh && s.pips) || {};
  for (const k of SIGHT_PIPS) placePip(p, k, pips[k], cam, B);
}
function placePip(p, k, pt, cam, B) {
  const S = CONFIG.HUDCFG.SIGHT, id = "mv_p" + k, pos = pt && (pt.pos || pt), arrows = k === "gun" || k === "rkt" || k === "msl";
  if (!cam || !pos || typeof pos.x !== "number") { hClass(p, id, "on", false); return; }
  const d = v3(pos.x - cam.pos.x, pos.y - cam.pos.y, pos.z - cam.pos.z);
  const z = vdot(d, B.f), x = -vdot(d, B.l), y = vdot(d, B.u);
  let sx, sy, edge = false;
  if (z > 1) { sx = S.FOCAL * x / z; sy = -S.FOCAL * y / z; edge = Math.abs(sx) > S.EDGE_X || Math.abs(sy) > S.EDGE_Y; }
  else { sx = x; sy = -y; edge = true; if (!sx && !sy) sy = -1; }
  if (edge && !arrows) { hClass(p, id, "on", false); return; }
  let dir = 0;
  if (edge) {
    const sc = Math.min(S.EDGE_X / Math.max(1e-6, Math.abs(sx)), S.EDGE_Y / Math.max(1e-6, Math.abs(sy)));
    sx *= sc; sy *= sc;
    dir = ((Math.round(Math.atan2(sy, sx) * R2D / 45) % 8) + 8) % 8;
  }
  hClass(p, id, "on", true);
  hSwap(p, id, "x", "x" + clampN(Math.round(sx / S.STEP) + S.NX, 0, 2 * S.NX - 1));
  hSwap(p, id + "y", "y", "y" + clampN(Math.round(sy / S.STEP) + S.NY, 0, 2 * S.NY));
  hClass(p, id + "a", "far", !!(pt && pt.far) && !edge);
  if (arrows) { hClass(p, id + "a", "edge", edge); hSwap(p, id + "a", "d", edge ? "d" + dir : ""); }
}
// ------------------------------------------------------------------ drawFlight: the pilot's helmet sight, the crew's dash
// Pilot: a helmet-mounted sight over the world (not a cockpit picture): a conformal pitch ladder rolled with the view, IAS / radar
// altitude boxes, VSI, torque / rotor rpm / collective bars, slip ball, hover-hold and view lamps, up to three warning lamps, airframe
// and weapons. Gunner / rider: the dash (horizon, radar altimeter, airframe). Everyone: heading tape, crew list, the info line.
// Reads h.ias / h.vs (u/s), h.alt (u), h.hdg, h.pitch / h.roll, h.coll (0-1), h.nr / h.tq (1 = 100 %), h.slip (deg), h.view, h.hold,
// h.warns (array; h.warn as an array or a short string is taken too). Attitude: the camera the sight was last drawn from (cockpit view,
// conformal) or the airframe (chase view).
const HM_WARN_SHORT = { "LEAVING THE VALLEY - TURNING BACK": "BOUNDARY", "GOING DOWN": "GOING DOWN" };
function hmdWarns(h) {
  let w = Array.isArray(h.warns) ? h.warns.slice() : Array.isArray(h.warn) ? h.warn.slice() : [];
  if (!w.length && typeof h.warn === "string" && h.warn) w.push(HM_WARN_SHORT[h.warn] || (h.warn.length <= 12 ? h.warn : ""));
  if (h.hp < CONFIG.HELI.SMOKE_HP && !w.includes("RTB")) w.push("RTB");
  return w.filter(Boolean).slice(0, 3);
}
function drawHmd(p, h, phase) {
  const M = CONFIG.HUDCFG.HMD, H = CONFIG.HELI;
  if (phase % (M.ATT_EVERY || 2) === 0) {
    // one reference frame per view (fix pass 16 Dec). Cockpit: the camera never rolls (CONTROLLED_POSITION takes the eye angles with
    // roll 0), so the ladder is conformal with what is on screen: the camera's pitch, the camera's roll (0); the airframe's bank reads
    // off the bank scale. Chase: an attitude indicator, the airframe's pitch and roll. The ladder hides when the view is pitched past it.
    const camOk = h.view === "cockpit" && p.sightCam && TNOW - (p.sightCamAt || 0) < 0.5;
    const pitch = camOk ? p.sightCam.ang.pitch : h.pitch * (H.PITCH_SIGN || 1);
    const roll = camOk ? (typeof p.sightCam.ang.roll === "number" ? p.sightCam.ang.roll : 0) : h.roll * (H.ROLL_SIGN || 1);
    const RS = M.ROLL_STEPS || 144, half = RS >> 1, step = 360 / RS;
    hSwap(p, "mv_hm_roll", "x", "x" + clampN(Math.round(-wrap180(roll) / step) + half, 0, RS - 1));
    hSwap(p, "mv_hm_pitch", "y", "y" + clampN(Math.round(-pitch) + M.PITCH, 0, 2 * M.PITCH));
    hClass(p, "mv_hm_pitch", "hide", Math.abs(pitch) > M.PITCH + 0.5);
    if (hudHas("mv_hm_bank")) hSwap(p, "mv_hm_bank", "x", "x" + clampN(Math.round(wrap180(h.roll) / step) + half, 0, RS - 1));
    hSwap(p, "mv_hdg", "hdg", "h" + (((Math.round((90 - h.yaw) / 5) % 72) + 72) % 72));
  }
  if (phase % (M.TXT_EVERY || 4) === 0) {
    const ias = (typeof h.ias === "number" ? h.ias : Math.hypot(h.speed || 0, h.vel.z)) * 0.0254 * 3.6;
    const vs = (typeof h.vs === "number" ? h.vs : h.vel.z) * 0.0254;
    hText(p, "mv_hm_ias", String(Math.round(ias)));
    hText(p, "mv_hm_alt", String(Math.round((h.alt || 0) * 0.0254)));
    hText(p, "mv_hm_vs", (vs >= 0 ? "+" : "-") + Math.abs(vs).toFixed(1) + " M/S");
    hSwap(p, "mv_hm_vsi", "p", "p" + clampN(Math.round(10 + 10 * vs / (M.VSI_MAX || 10)), 0, 20));
    const tq = h.tq || 0, nr = h.nr || 0;
    hSwap(p, "mv_hm_tq", "w", "w" + clampN(Math.round(20 * tq / M.TQ_MAX), 0, 20)); hText(p, "mv_hm_tq_txt", String(Math.round(tq * 100)));
    hSwap(p, "mv_hm_nr", "w", "w" + clampN(Math.round(20 * nr / M.NR_MAX), 0, 20)); hText(p, "mv_hm_nr_txt", String(Math.round(nr * 100)));
    hSwap(p, "mv_hm_coll", "w", "w" + clampN(Math.round(20 * (h.coll || 0)), 0, 20));
    hSwap(p, "mv_hm_slip", "p", "p" + clampN(Math.round(10 + 10 * (h.slip || 0) / (M.SLIP_MAX || 10)), 0, 20));
  }
  if (phase % (M.LAMP_EVERY || 8) === 0) {
    hClass(p, "mv_hm_hold", "on", !!h.hold);
    hSwap(p, "mv_hm_view", "v", h.view === "cockpit" ? "v_cockpit" : "v_chase");
    const w = hmdWarns(h);
    for (let k = 0; k < 3; k++) { hText(p, "mv_hm_warn" + (k + 1), w[k] || ""); hClass(p, "mv_hm_warn" + (k + 1), "on", !!w[k]); }
    hSwap(p, "mv_hm_hp", "hp", "hp" + clampN(Math.round(h.hp / h.maxHp * 20), 0, 20));
    const pg = pilotGun(h), parts = [];
    if (h.M.ROCKETS) parts.push(h.rockets < 2 ? "RE-ARM" : "RKT " + h.rockets);
    if (pg && pg.G && pg.G.belt) parts.push(pg.st.reloadAt ? "GUN RELOAD" : "GUN " + Math.ceil((pg.st.ammo === undefined ? pg.G.belt : pg.st.ammo) / 10) * 10);
    if (h.M.MSL && h.M.MSL.COUNT) parts.push(h.msl > 0 ? "MSL " + h.msl : "MSL RE-ARM");          // (overhaul 2 integration: guided missiles)
    hText(p, "mv_hm_wpn", parts.join("   "));
  }
}
function drawFlight(p, h, seat) {
  const H = CONFIG.HELI, pilot = seat.kind === "pilot";
  hClass(p, "mv_fly", "show", true);
  hClass(p, "mv_status", "show", false);
  hSwap(p, "mv_fly", "seat", "seat_" + seat.kind);
  if (p.aidHud >= 0) hClass(p, "mv_aid", "show", false);
  const pg = pilot ? pilotGun(h) : null;
  if (seat.kind === "gunner") drawGun(p, h.M.GUN.name, h.gun, h.M.GUN); else if (pg) drawGun(p, pg.name, pg.st, pg.G); else hClass(p, "mv_gun", "show", false);
  const phase = h.tick + p.slot, M = CONFIG.HUDCFG.HMD;
  // reserve what this tick's draw sends (fix pass 16 Dec, counted from drawHmd with every field changing: the helmet sight's lamp tick sends ~40 calls, a text
  // tick ~20, an attitude tick ~6; the crew dash ~10, its 8th tick ~20)
  const need = pilot ? (phase % (M.LAMP_EVERY || 8) === 0 ? 44 : phase % (M.TXT_EVERY || 4) === 0 ? 22 : 8) : (phase % 8 === 0 ? 22 : 10);
  if (!hudRoom(p, need)) return;
  if (pilot) drawHmd(p, h, phase);
  else if (phase % 2 === 0) {
    const kmh = Math.hypot(h.speed, h.vel.z) * 0.0254 * 3.6, altm = h.alt * 0.0254, vs = h.vel.z * 0.0254;
    hSwap(p, "mv_n_asi", "rot", NEEDLE(300 * Math.min(1, kmh / CONFIG.HUDCFG.ASI_MAX_KMH)));
    hSwap(p, "mv_n_alt", "rot", NEEDLE((altm % 100) / 100 * 360));
    hSwap(p, "mv_n_vsi", "rot", NEEDLE(clampN(vs / 10, -1, 1) * 135));
    hSwap(p, "mv_ai_roll", "rot", NEEDLE_S(-h.roll));
    hSwap(p, "mv_ai_pitch", "pit", "pit" + clampN(Math.round(10 - h.pitch / 2), 0, 20));
    hSwap(p, "mv_hdg", "hdg", "h" + (((Math.round((90 - h.yaw) / 5) % 72) + 72) % 72));
  }
  if (phase % 8 !== 0) return;
  const hdg = ((90 - h.yaw) % 360 + 360) % 360;
  hText(p, "mv_hdg_txt", ("00" + (Math.round(hdg) % 360)).slice(-3));
  if (!pilot) {
    hText(p, "mv_alt_txt", String(Math.round(h.alt * 0.0254)));
    hSwap(p, "mv_heli_hp", "hp", "hp" + clampN(Math.round(h.hp / h.maxHp * 20), 0, 20));
    hClass(p, "mv_rtb", "on", h.hp < H.SMOKE_HP);
  }
  for (let i = 0; i < 6; i++) {
    const s = h.seats[i], id = "mv_seat_" + (i + 1);
    hText(p, id, s ? s.kind.toUpperCase() + "  " + (s.slot >= 0 ? nameOf(s.slot) : "-") : "");
    hClass(p, id, "me", !!s && s.slot === p.slot);
  }
  hText(p, "mv_fly_info", h.state === "crashing" ? "GOING DOWN" : (typeof h.warn === "string" && h.warn) || seatHint(h, seat.kind));
}
function stepOf(t) { return clampN(Math.floor(t * BOARD_STEPS), 0, BOARD_STEPS - 1); }
function placeMarkerUV(p, id, u, v, on) {
  hClass(p, id, "on", on);
  if (!on) return;
  hSwap(p, id, "x", "x" + stepOf(u));
  hSwap(p, id + "y", "y", "y" + stepOf(v));
}
function placeMarker(p, id, pos) {
  if (!pos) { hClass(p, id, "on", false); return; }
  const s = worldToBoard(pos.x, pos.y);
  placeMarkerUV(p, id, s.u, s.v, true);
}
function drawBoard(p, g) {
  const A = CONFIG.ARTY, C = CONFIG.BOARD, team = p.team;
  hClass(p, "mv_board", "show", true);
  hClass(p, "mv_status", "show", false);
  if (p.aidHud >= 0) hClass(p, "mv_aid", "show", false);
  hSwap(p, "mv_board", "lay", gunDisabled(g) ? "lay_disabled" : "lay_" + g.lay);
  placeMarkerUV(p, "mv_ret", p.u, p.v, true);
  placeMarker(p, "mv_lock", g.target);
  placeMarker(p, "mv_gpos", g.pos);
  hClass(p, "mv_cep", "on", !!g.target);
  if (g.target) hSwap(p, "mv_cep", "size", "cep" + clampN(Math.round(1.1774 * sigmaOf(g, g.target.range) / C.CEP_STEP) - 1, 0, C.CEP_MAX));
  for (let i = 0; i < A.IMPACTS_SHOWN; i++) placeMarker(p, "mv_imp" + i, g.impacts[i]);
  const marks = boardMarks(team), sel = p.msnSel >= 0 && p.msnSel < marks.length ? marks[p.msnSel] : null;
  for (let i = 0; i < A.MISSION.PER_TEAM; i++) {
    const m = missions[team].find((q) => q.idx === i);
    placeMarker(p, "mv_msn" + i, m);
    hClass(p, "mv_msn" + i, "sel", !!m && !!sel && sel.m === m);
  }
  let fi = 0;
  for (const f of flashes[team]) { if (TNOW < f.from || fi >= A.FLASH_MAX) continue; placeMarker(p, "mv_fl" + fi, f); hClass(p, "mv_fl" + fi, "sel", !!sel && sel.kind === "flash" && sel.x === f.x && sel.y === f.y); fi++; }
  for (; fi < A.FLASH_MAX; fi++) { placeMarker(p, "mv_fl" + fi, null); hClass(p, "mv_fl" + fi, "sel", false); }
  const w = boardToWorld(p.u, p.v), range = dist2(g.pos, w);
  hText(p, "mv_b_range", "RANGE  " + Math.round(range * 0.0254) + " m");
  hText(p, "mv_b_grid", "GRID  " + gridRef(w.x, w.y) + (g.target ? "   LOCKED " + gridRef(g.target.x, g.target.y) : ""));
  hText(p, "mv_b_gun", "GUN " + (g.k + 1) + "  " + (gunDisabled(g) ? "DISABLED " + Math.ceil(g.disabledUntil - TNOW) + " s" : g.lay === "laying" ? "LAYING " + Math.max(0, g.layEnd - TNOW).toFixed(1) + " s" : g.lay === "laid" ? "LAID" : "NO TARGET"));
  hText(p, "mv_b_shell", g.loaded.length ? (team === T ? "LOADED: " + g.loaded.length + " ROCKET" + (g.loaded.length > 1 ? "S" : "") : "LOADED: " + A.SHELL_NAME[g.loaded[g.loaded.length - 1]]) : "EMPTY");
  const why = fireBlock(g);
  hText(p, "mv_b_state", why ? why.toUpperCase() : "READY - SPACE TO FIRE");
  hText(p, "mv_b_msn", sel ? (sel.kind === "msn" ? "MISSION " + (p.msnSel + 1) + "/" + marks.length + "  " + nameOf(sel.m.owner) + "  " + gridRef(sel.x, sel.y) + "  " + Math.max(0, Math.ceil(sel.m.until - TNOW)) + " s"
                                                   : "ENEMY GUN FLASH  " + gridRef(sel.x, sel.y)) : marks.length ? marks.length + " MARK" + (marks.length > 1 ? "S" : "") + " WAITING - R TO CYCLE" : "NO FIRE MISSIONS");
  hText(p, "mv_b_stats", "ROUNDS " + p.fired + "   HITS " + p.hits + "   MISSIONS " + p.missions);
}
function drawStatus(p, team) {
  hClass(p, "mv_status", "show", true);
  p.statusSeen = TNOW;                            // (overhaul 2: the aid pill shows while the status box does)
  if (p.aidHud >= 0) hClass(p, "mv_aid", "show", true);
  if (p.role === "infantry") {
    const K = CONFIG.KITS[p.kit] || CONFIG.KITS.rifle;
    hText(p, "mv_st_role", "INFANTRY - " + K.label);
    hText(p, "mv_st_l1", K.name[team] + (p.kit === "at" && TNOW < p.atReadyAt ? "  (reloading " + Math.ceil(p.atReadyAt - TNOW) + " s)" : "") + (p.kitNext ? "  (next: " + CONFIG.KITS[p.kitNext].label + ")" : p.unlocks.has("grenades") ? "  + FRAGS" : ""));
    const m = missions[team].find((q) => q.owner === p.slot);
    hText(p, "mv_st_l2", m ? "Fire mission " + gridRef(m.x, m.y) + (m.shot ? "  SHOT" : "  waiting") + "  " + Math.max(0, Math.ceil(m.until - TNOW)) + " s" : "Hold E on far ground: fire mission");
    hText(p, "mv_st_l3", TNOW < p.protectUntil ? "Deploy cover " + Math.ceil(p.protectUntil - TNOW) + " s" : "Kills " + p.kills + "   Merit " + p.merit);
  } else if (p.role === "artillery") {
    const g = guns[team][p.crew];
    hText(p, "mv_st_role", (team === T ? "ROCKET BATTERY" : "HOWITZER BATTERY") + (g ? " - GUN " + (g.k + 1) : ""));
    const mate = g ? g.crew.find((s) => s !== p.slot) : undefined;
    hText(p, "mv_st_l1", g ? "Mate: " + (mate !== undefined ? nameOf(mate) : "none") + "   " + (gunDisabled(g) ? "DISABLED" : g.lay.toUpperCase()) : "");
    hText(p, "mv_st_l2", g ? (g.loaded.length ? "Loaded " + g.loaded.length : "Empty") + "   Target " + (g.target ? gridRef(g.target.x, g.target.y) : "none") + "   Missions " + missions[team].length : "");
    hText(p, "mv_st_l3", "Rounds " + p.fired + "   Hits " + p.hits + (p.carrying ? "   (" + CONFIG.ARTY.SHELL_NAME[p.carrying] + " in hand)" : ""));
  } else {
    const h = ownHeli(p);
    hText(p, "mv_st_role", "AIRCREW" + (h ? " - " + h.M.label + " " + h.n : ""));
    hText(p, "mv_st_l1", h ? (h.state === "dead" ? "New helicopter in " + Math.max(0, Math.ceil(h.respawnAt - TNOW)) + " s" : "Your helicopter is " + (h.landed ? "on the ground" : "airborne")) : "No helicopter");
    hText(p, "mv_st_l2", h && h.state !== "dead" ? "Airframe " + Math.round(100 * h.hp / h.maxHp) + " %" + (h.M.ROCKETS ? "   Rockets " + h.rockets : "") : "");
    hText(p, "mv_st_l3", "Kills " + p.kills);
  }
}
function drawHold(p, text, frac) {
  const on = frac > 0;
  hClass(p, "mv_hold", "show", on);
  if (!on) return;
  hText(p, "mv_hold_text", text);
  hSwap(p, "mv_hold_bar", "p", "p" + clampN(Math.round(frac * 20), 0, 20));
}
// the briefing room: role and class, three lines, the deploy point, the reinforcement countdown (p.deployAt; the assault in the prep phase)
function drawBrief(p, team) {
  hClass(p, "mv_brief", "show", true);
  const G = CONFIG.GAME || {}, K = CONFIG.KITS[p.kit] || CONFIG.KITS.rifle;
  const cls = p.role === "infantry" ? (p.cls && G.CLASSES && G.CLASSES[p.cls] ? G.CLASSES[p.cls] : null) : null;
  hText(p, "mv_brief_role", (ROLE_NAME[p.role] || "") + (p.role === "infantry" ? " - " + (cls ? cls.label : K.label) : ""));
  let lines;
  if (p.role === "artillery") { const g = guns[team][p.crew]; lines = ["Gun " + (g ? g.k + 1 : "?") + " of " + guns[team].length + ". Answer the fire missions on the board.", "Rounds from the rack, load at the gun, plot, fire.", "Enemy shells can silence your gun: hold E to repair."]; }
  else if (p.role === "air") { const h = ownHeli(p); lines = [(h ? h.M.label + " on pad " + h.n : "Helicopter") + ". Carry the infantry, support the flags.", "SPACE up, CTRL down, mouse turns, WASD tilts.", "The pad repairs and re-arms. Riders board with E."]; }
  else lines = [K.name[team] + (cls && cls.duty ? ". " + cls.duty + "." : ". Hold 3 of the 5 flags to bleed their tickets."),
                cls ? "Hold 3 of the 5 flags to bleed their tickets." : "Hold E on far ground to call the battery. E boards a helicopter.",
                cls ? "MOUSE 1 / MOUSE 2: change class." : "Kits !rifle !mg !at !marksman. Upgrades: !armory (REQ)"];
  hText(p, "mv_brief_l1", lines[0]); hText(p, "mv_brief_l2", lines[1]); hText(p, "mv_brief_l3", lines[2]);
  const open = p.role === "infantry" && spawnChoices(p).includes(p.spawnSel);
  hText(p, "mv_brief_spawn", p.role === "infantry" ? "DEPLOY: " + (open ? spawnLabel(p.spawnSel) : "BASE  (" + (p.spawnSel === "heli" ? "no helicopter waiting" : spawnLabel(p.spawnSel) + ((flagById(p.spawnSel) || {}).owner === p.team ? " is under attack" : " is not ours")) + ")") + "   [R] next"
                                                   : p.role === "air" ? "DEPLOY: HELIPAD" : "DEPLOY: BATTERY");
  const left = Math.max(0, Math.ceil(p.deployAt - TNOW));
  hText(p, "mv_brief_count", game.phase === "prep" && !game.over && p.deployAt <= (game.phaseEnd || 0) + 0.01 ? "ASSAULT IN " + left : left > 0 ? "REINFORCEMENTS IN " + left : "DEPLOYING");
  if (hudHas("mv_brief_hint")) hText(p, "mv_brief_hint", "!help  commands      !controls  keys      !swap  team");
}
