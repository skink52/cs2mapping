// ------------------------------------------------------------------ 70_hud: role cards, objective bar, instruments, board (ids: docs/SCRIPT.md "HUD contract")
const NEEDLE = (deg) => "a" + (((Math.round(deg / 5) % 72) + 72) % 72);
// a signed needle for the horizon's roll (x0..x72 = -180..+180, x36 level): swinging through level never crosses the 0 / 360 seam,
// which the css transition would spin a whole turn (fix pass 16 Dec; mv_hud.py ".Rot.xN")
const NEEDLE_S = (deg) => "x" + clampN(Math.round(wrap180(deg) / 5) + 36, 0, 72);
// (overhaul 4 fix pass: roleCard, the old role cards, had no callers and is gone)
// ------------------------------------------------------------------ first-time hints (overhaul 4, R2): once per mechanic per player per
// map, as a toast of at most 7 words, never two at once and never over another toast. key: a CONFIG.HUDCFG.HINTS key (or any text with
// `text`). Queued, shown by tickHints (hudTimers, every 16 ticks per player) HINT_GAP s apart. The players' records live for the map.
function hintOnce(p, key, text, delay) {
  if (!p || p.bot) return false;
  const seen = p.hintDone || (p.hintDone = new Set());      // (not p.hintSeen: 40_arty.js keeps its own flags object there)
  if (seen.has(key) || !(text || (CONFIG.HUDCFG.HINTS || {})[key])) return false;
  seen.add(key);
  (p.hintQ || (p.hintQ = [])).push({ text: text || (CONFIG.HUDCFG.HINTS || {})[key] || "", at: TNOW + (delay || 0) });
  stats.hints = (stats.hints || 0) + 1;
  return true;
}
function tickHints(p) {
  const q = p.hintQ; if (!q || !q.length || !p.deployed) return;
  if (TNOW < (p.hintNext || 0) || TNOW < q[0].at || TNOW < p.toastUntil || TNOW < (p.annUntil || 0) || p.heli || p.board) return;
  const h = q.shift();
  if (h.text) toast(p, h.text, 4);
  p.hintNext = TNOW + (CONFIG.HUDCFG.HINT_GAP || 9);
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
  // overhaul 2: the class popup's timer; a missile cue nobody redrew for MSL_STALE s is cleared (a caller that forgets it on death /
  // leaving the seat). Overhaul 4: the aid pill is gone; the first-time hints wait their turn here
  if (p.clsUntil && TNOW >= p.clsUntil) { p.clsUntil = 0; hClass(p, "mv_cls", "show", false); }
  tickHints(p);
  if (p.mslOn && TNOW - (p.mslAt || 0) > (CONFIG.HUDCFG.MSL_STALE || 0.6)) missileState(p, null);
}
const mmss = (s) => { s = Math.max(0, Math.ceil(s)); return Math.floor(s / 60) + ":" + ("0" + (s % 60)).slice(-2); };
// the objective strip (always on: briefing room, alive, dead). Reads game.phase ('prep' | 'battle' | 'end'), game.phaseEnd, and per
// flag owner / prog / capTeam / contested / state ('idle' | 'capturing' | 'blocked' | 'contested' | 'reverting') / n ({ 2, 3 }).
// Every field may be missing (an older 60_conquest): the strip falls back on what the flag has.
// (perf pass) the strip is the same for a whole side but for "here": it is worked out once per side every HUDCFG.STRIP_EVERY ticks, and a player
// whose screen already shows that very strip (same number, nothing else changed on it: hudBump) is done after his timers.
const strips = { 0: null, 2: null, 3: null };
let stripNo = 0;
function stripFor(team) {
  const old = strips[team];
  if (old && tickNo - old.at < CONFIG.HUDCFG.STRIP_EVERY && tickNo >= old.at && old.flags === flags.length && old.round === game.round && old.phase === game.phase && old.over === game.over) return old;
  const C = CONFIG.CONQUEST, ph = game.phase || (game.over ? "end" : "battle"), F = [];
  for (const f of flags) {
    const st = f.state || (f.contested ? "contested" : f.prog > 0 && f.capTeam ? "capturing" : "idle");
    let tag = "", fight = "";      // (its colour is the css's: the flag panel's capt_, cap0, contest and defend classes)
    if (st === "capturing") tag = "CAPTURING";
    // men of both sides inside and nobody takes it (skink52, 22 Dec). DEFENDING: it is one side's, and that side has as many men or more; both
    // sides read it. CONTESTED: a neutral flag, even numbers
    else if (st === "blocked" || st === "contested") { fight = st === "blocked" ? "defend" : "contest"; tag = st === "blocked" ? "DEFENDING" : "CONTESTED"; }
    else if (st === "reverting") tag = "REVERTING";
    F.push(f.id, f.owner === T ? "own_t" : f.owner === CT ? "own_ct" : "own_n", "cap" + clampN(Math.round(f.prog * 10), 0, 10),
           f.capTeam ? (f.capTeam === T ? "capt_t" : "capt_ct") : "", fight, tag);
  }
  const left = ph === "prep" || ph === "end" ? (game.phaseEnd || TNOW) - TNOW : game.over ? 0 : C.ROUND_SECONDS - (TNOW - game.start);
  const K = [ph, mmss(left)];
  for (const tm of TEAMS) K.push(String(Math.max(0, Math.round(game.tickets[tm]))), game.bleeding[tm] ? "1" : "", "w" + clampN(Math.round(20 * game.tickets[tm] / Math.max(1, game.full)), 0, 20));
  const fk = F.join("|"), kk = K[0] + "|" + K.slice(2).join("|"), fs = old && old.fk === fk, ks = old && old.kk === kk;
  return (strips[team] = { at: tickNo, fNo: fs ? old.fNo : ++stripNo, kNo: ks ? old.kNo : ++stripNo, fk, kk, F, K, flags: flags.length, round: game.round, phase: game.phase, over: game.over });
}
function drawObjective(p) {
  if (p.bot) return;
  hudTimers(p);                                  // (not budgeted: every 16 ticks per player, and a steady strip is free)
  const team = p.team === T || p.team === CT ? p.team : 0, S = stripFor(team), here = p.here, F = S.F, K = S.K;
  const still = p.objGen === p.hudGen, fSame = still && p.objF === S.fNo && p.objHere === here, kSame = still && p.objK === S.kNo;
  if (fSame && kSame) { if (p.objClock !== K[1]) { p.objClock = K[1]; p.hudMiss = false; hText(p, "mv_clock", K[1]); p.objGen = hudKept(p); } return; }      // (most seconds only the clock moves)
  p.hudMiss = false; p.objF = S.fNo; p.objK = S.kNo; p.objHere = here; p.objClock = K[1];
  hClass(p, "mv_obj", "show", true);
  hSwap(p, "mv_obj", "me", team === T ? "me_t" : team === CT ? "me_ct" : "");
  if (!fSame) for (let i = 0; i < F.length; i += 6) {
    const id = "mv_flag_" + F[i], st = "mv_fst_" + F[i];
    hSwap(p, id, "own", F[i + 1]);
    hSwap(p, id, "cap", F[i + 2]);
    if (F[i + 3]) hSwap(p, id, "capt", F[i + 3]);
    hSwap(p, id, "fight", F[i + 4]);
    hClass(p, id, "here", here === F[i]);
    hText(p, st, F[i + 5]);
  }
  if (!kSame) for (let k = 0; k < 2; k++) {
    const tg = tagOf(TEAMS[k]), o = 2 + k * 3;
    hText(p, "mv_tk_" + tg, K[o]);
    hClass(p, "mv_tk_" + tg, "bleed", !!K[o + 1]);
    hSwap(p, "mv_tkbar_" + tg, "w", K[o + 2]);
  }
  hText(p, "mv_phase", K[0] === "prep" ? "PREPARE" : K[0] === "end" ? "ROUND OVER" : "BATTLE");
  hSwap(p, "mv_phase", "ph", "ph_" + K[0]);
  hText(p, "mv_clock", K[1]);
  p.objGen = hudKept(p);
}
// ------------------------------------------------------------------ announce / helpPopup / drawEnd (overhaul 1 contract)
// a big centre announcement for p (null = every human). kind: cap_t cap_ct (that side took a flag) lost_t lost_ct (that side lost one)
// round warn info. Tone and badge are as the reader sees it; a title starting with a flag letter ("B BRIDGE CAPTURED") puts that letter
// on the badge. Each one flips pop1 / pop2 so the drop-in plays again (a Panorama animation replays only when its name changes).
// (perf pass) an announcement costs 8-10 HUD calls a reader: a capture sent some 400 in its tick. ANNOUNCE_A_TICK readers get it at once,
// the rest in the next ticks (tickAnnounce, in the order they were asked for); 0 = everybody at once, as before.
const annQueue = [];
let annAt = -1, annN = 0;
function tickAnnounce() {
  while (annQueue.length && annRoom()) { const a = annQueue.shift(); if (players.get(a[0].slot) === a[0] && hudReady(a[0])) announceNow(a[0], a[1], a[2], a[3], a[4]); }
}
function annRoom() { if (annAt !== tickNo) { annAt = tickNo; annN = 0; } return ++annN <= CONFIG.HUDCFG.ANNOUNCE_A_TICK; }
// ------------------------------------------------------------------ titles as pictures (WARFARE identity, docs/HUD.md): a known title is a
// picture in the title face. out/hud.json "words" lists the titles tools/mv_hud.py has drawn; the word panel gets w_<name> and the live
// label is left empty. Any other title is live text, so a new or changed one is never blank. plain = live although there is a picture.
const HUD_WORD = { mv_an_title: "mv_an_word", mv_end_title: "mv_end_word" }, HUD_WORDS = Object.create(null);
for (const id in HUD_WORD) HUD_WORDS[id] = new Set((hudHas(HUD_WORD[id]) && HUDDATA.words && HUDDATA.words[id]) || []);
function hudTitle(p, label, text, plain) {
  if (p.bot) return;
  const t = String(text || ""), n = t.toLowerCase().replace(/[^a-z0-9]+/g, "_"), panel = HUD_WORD[label];
  const w = !plain && HUD_WORDS[label].has(n) ? "w_" + n : "";
  hSwap(p, panel, "word", w);
  hText(p, label, w && hudRec(p, panel).s.word === w ? "" : t);      // (only when the class really went out)
}
function announce(p, title, sub, kind, secs) {
  if (!p) { for (const q of players.values()) if (!q.bot && hudReady(q)) announce(q, title, sub, kind, secs); return; }
  if (p.bot) return;
  if (CONFIG.HUDCFG.ANNOUNCE_A_TICK > 0 && (annQueue.length || !annRoom())) { annQueue.push([p, title, sub, kind, secs]); return; }
  announceNow(p, title, sub, kind, secs);
}
function announceNow(p, title, sub, kind, secs) {
  const m = /^(cap|lost)_(t|ct)$/.exec(kind || ""), mine = p.team === T || p.team === CT ? tagOf(p.team) : "";
  let tone = "an_neutral", badge = "bd_n";
  if (m) {
    const side = m[2], other = side === "t" ? "ct" : "t";
    badge = "bd_" + (m[1] === "cap" ? side : other);
    tone = !mine ? "an_neutral" : (m[1] === "cap") === (mine === side) ? "an_good" : "an_bad";
  } else if (kind === "warn") tone = "an_warn";
  const L = /^([A-E])\s/.exec(String(title || ""));
  hudTitle(p, "mv_an_title", title, tone === "an_neutral" && / TOOK /.test(title || "")); hText(p, "mv_an_sub", sub || "");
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
// the class popup: bottom centre (y 774-992), a title, up to 6 lines of CLS_CHARS, a footer; a line starting with ">" (the reader's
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
// (overhaul 4: the aid station pill aidState is gone. Its green "MEDI-SHOT READY" meant "a crate would give you one" and read as "you
// have one" (playtest of mv-1.0.1). Everyone deploys with a medi-shot now and a crate refills it: docs/OVERHAUL_4.md item 11.)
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
  hText(p, "mv_msl_txt", typeof s.label === "string" && s.label ? s.label.slice(0, 18) : st === "lock" ? "MOUSE1  MISSILE" : "MSL  SEEKING");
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
  hudTitle(p, "mv_end_title", !w ? "STALEMATE" : !mine ? TEAM_NAME[w] + " WINS" : w === p.team ? "VICTORY" : "DEFEAT");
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
  for (let i = annQueue.length - 1; i >= 0; i--) if (annQueue[i][0] === p) annQueue.splice(i, 1);      // (nothing still waiting comes up over the win screen)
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
  if (xh && !hudRoom(p, 3 + 8 * nPip)) return;      // (26 Dec: 8 with the coarse step every twelfth)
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
  hStep(p, id, id + "f", "x", clampN(Math.round(sx / S.STEP) + S.NX, 0, 2 * S.NX - 1));
  hStep(p, id + "y", id + "z", "y", clampN(Math.round(sy / S.STEP) + S.NY, 0, 2 * S.NY));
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
const HM_WARN_SHORT = { "OUT OF BOUNDS: TURNING BACK": "BOUNDARY", "GOING DOWN": "GOING DOWN" };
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
    hStep(p, "mv_hm_roll", "mv_hm_rollf", "x", clampN(Math.round(-wrap180(roll) / step) + half, 0, RS - 1));
    hStep(p, "mv_hm_pitch", "mv_hm_pitchf", "y", clampN(Math.round(-pitch) + M.PITCH, 0, 2 * M.PITCH));
    hClass(p, "mv_hm_pitch", "hide", Math.abs(pitch) > M.PITCH + 0.5);
    if (hudHas("mv_hm_bank")) hStep(p, "mv_hm_bank", "mv_hm_bankf", "x", clampN(Math.round(wrap180(h.roll) / step) + half, 0, RS - 1));
    hSwap(p, "mv_hdg", "hdg", "h" + (((Math.round((90 - h.yaw) / 5) % 72) + 72) % 72));
  }
  // (PT9 / perf B3) the number block and the lamp block on their own ticks (1 and 3 of 8), not on the attitude tick: a pilot's lamp
  // tick sent up to 42 HUD calls at once (attitude + numbers + lamps); now at most about 22
  if (phase % (M.TXT_EVERY || 4) === 1 % (M.TXT_EVERY || 4)) {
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
  if (phase % (M.LAMP_EVERY || 8) === 3 % (M.LAMP_EVERY || 8)) {
    hClass(p, "mv_hm_hold", "on", !!h.hold);
    hSwap(p, "mv_hm_view", "v", h.view === "cockpit" ? "v_cockpit" : "v_chase");
    const w = hmdWarns(h);
    for (let k = 0; k < 3; k++) { hText(p, "mv_hm_warn" + (k + 1), w[k] || ""); hClass(p, "mv_hm_warn" + (k + 1), "on", !!w[k]); }
    hSwap(p, "mv_hm_hp", "hp", "hp" + clampN(Math.round(h.hp / h.maxHp * 20), 0, 20));
    const pg = pilotGun(h), parts = [];
    if (h.brg > 0) parts.push("BRG " + h.brg);                                                       // (overhaul 4: the killstreak barrage, in place of the rockets)
    else if (h.M.ROCKETS) parts.push(h.rockets < 1 ? "RKT RE-ARM" : "RKT " + h.rockets);
    if (pg && pg.G && pg.G.belt) parts.push(pg.st.reloadAt ? "GUN RELOAD" : "GUN " + Math.ceil((pg.st.ammo === undefined ? pg.G.belt : pg.st.ammo) / 10) * 10);
    if (h.M.MSL && h.M.MSL.COUNT) parts.push(h.msl > 0 ? "MSL " + h.msl : "MSL RE-ARM");          // (overhaul 2 integration: guided missiles)
    hText(p, "mv_hm_wpn", parts.join("   "));
  }
}
function drawFlight(p, h, seat) {
  const H = CONFIG.HELI, pilot = seat.kind === "pilot", phase = h.tick + p.slot, M = CONFIG.HUDCFG.HMD;
  // (perf pass) an odd tick draws only the helmet sight's numbers and lamps, on their own ticks; a new seat is drawn at once
  if (phase % 2 !== 0 && p.flySeat === p.seat && hudShown(p, "mv_fly") && !(pilot && (phase % (M.TXT_EVERY || 4) === 1 % (M.TXT_EVERY || 4) || phase % (M.LAMP_EVERY || 8) === 3 % (M.LAMP_EVERY || 8)))) return;
  p.flySeat = p.seat;
  hClass(p, "mv_fly", "show", true);
  hClass(p, "mv_status", "show", false);
  hSwap(p, "mv_fly", "seat", "seat_" + seat.kind);
  const pg = pilot ? pilotGun(h) : null;
  if (seat.kind === "gunner") drawGun(p, h.M.GUN.name, h.gun, h.M.GUN); else if (pg) drawGun(p, pg.name, pg.st, pg.G); else hClass(p, "mv_gun", "show", false);
  // reserve what this tick's draw sends (fix pass 16 Dec, counted from drawHmd with every field changing: the helmet sight's lamp tick sends ~40 calls, a text
  // tick ~20, an attitude tick ~6; the crew dash ~10, its 8th tick ~20)
  // (PT9 / perf B3: the helmet sight's numbers on tick 1 of TXT_EVERY, its lamps on tick 3 of LAMP_EVERY, the seat list on tick 0 of 8)
  const L8 = M.LAMP_EVERY || 8, T4 = M.TXT_EVERY || 4;
  const need = pilot ? (phase % L8 === 3 % L8 ? 26 : phase % T4 === 1 % T4 ? 22 : phase % 8 === 0 ? 24 : 10) : (phase % 8 === 0 ? 22 : 10);
  if (!hudRoom(p, need)) return;
  if (pilot) drawHmd(p, h, phase);
  else if (phase % 2 === 0) {
    const altm = h.alt * 0.0254;      // (playtest 10: the crew's dash has the horizon and the altimeter; its speed dials were blanked for them anyway)
    hSwap(p, "mv_n_alt", "rot", NEEDLE((altm % 100) / 100 * 360));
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
    hText(p, id, s ? s.kind.toUpperCase() + "  " + (s.slot >= 0 ? shortName(s.slot) : "-") : "");
    hClass(p, id, "me", !!s && s.slot === p.slot);
  }
  hText(p, "mv_fly_info", h.state === "crashing" ? "GOING DOWN" : (typeof h.warn === "string" && h.warn) || seatHint(h, seat.kind));
}
// a name for the crew list: 250 px beside GUNNER
function shortName(slot) { const n = nameOf(slot); return n.length > 15 ? n.slice(0, 14) + ".." : n; }
function stepOf(t) { return clampN(Math.floor(t * BOARD_STEPS), 0, BOARD_STEPS - 1); }
function placeMarkerUV(p, id, u, v, on) {
  hClass(p, id, "on", on);
  if (!on) return;
  hStep(p, id, id + "f", "x", stepOf(u));      // (the reticle and the impacts have the inner panels; the marks that stand still take one step class)
  if (hudHas(id + "z")) hStep(p, id + "y", id + "z", "y", stepOf(v)); else hSwap(p, id + "y", "y", "y" + stepOf(v));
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
  // overhaul 4 (R2): four short fields, no instructions: the state word, the next round, the range and the missions. The first three
  // come from 40_arty.js sightFields (per gun: LOADING n counts the auto-load down; on the howitzer the round is what MOUSE1 would fire
  // there, Beehive when close). The grid / state / stats rows go.
  const F = sightFields(p, g);
  hText(p, "mv_b_gun", "GUN " + (g.k + 1) + "  " + F.state);
  hText(p, "mv_b_shell", F.round);
  hText(p, "mv_b_range", F.range);
  hText(p, "mv_b_msn", sel ? (sel.kind === "msn" ? "MISSION " + (p.msnSel + 1) + "/" + marks.length : "GUN FLASH") : marks.length ? marks.length + " MARK" + (marks.length > 1 ? "S" : "") : "NO MISSIONS");
  // (the keys are printed on the board's card)
  hText(p, "mv_b_grid", ""); hText(p, "mv_b_state", ""); hText(p, "mv_b_stats", "");
}
// the class tag under the radar: the class, and "  12 PTS" where the server has an armory (S2). Playtest 10 (skink52: "still quite large"): no weapon
// any more (CS2 names it in the corner), 160 x 22 px instead of 300 x 30, and only up while it says something new: HUDCFG.TAG_SECS from a deploy, a new
// class or new points on. The longest, "INFANTRY  120 PTS", is 134 px of 146 (13 px Noto Sans).
function classTag(p, team) {
  const cls = isPilot(p) ? "PILOT" : p.role === "artillery" ? "GUNNER" : classLabel(p);
  return cls + (armoryOpen() && (p.team === T || p.team === CT) ? "  " + (p.rq | 0) + " PTS" : "");
}
function drawStatus(p, team) {
  const t = gainTag(p) || classTag(p, team), life = p.deployedAt || 0;
  if (p.tagText !== t || p.tagFor !== life) { p.tagText = t; p.tagFor = life; p.tagUntil = TNOW + CONFIG.HUDCFG.TAG_SECS; }
  const on = TNOW < p.tagUntil;
  if (on) hText(p, "mv_st_role", t);
  hClass(p, "mv_status", "show", on);
}
function drawHold(p, text, frac) {
  const on = frac > 0;
  hClass(p, "mv_hold", "show", on);
  if (!on) return;
  hText(p, "mv_hold_text", text);
  hSwap(p, "mv_hold_bar", "p", "p" + clampN(Math.round(frac * 20), 0, 20));
}
// the briefing room (overhaul 4, item 1): a compact card under the centre band (y 476-596 at 1080, clear of "ROUND n" above, the toast
// below and CS2's chat box on 4:3): the class (MOUSE1 / MOUSE2 change it here), the weapon, the deploy point (R) and the countdown.
function drawBrief(p, team) {
  hClass(p, "mv_brief", "show", true);
  const pilot = isPilot(p);
  const K = CONFIG.KITS[p.kitNext] || CONFIG.KITS[p.kit];
  hText(p, "mv_brief_role", pilot ? "PILOT" : p.role === "artillery" ? "GUNNER" : classLabel(p));
  hText(p, "mv_brief_l1", pilot || !K ? pistolName(p, team) : K.name[team]);
  // (PT9 1b / 1c) while CS2 still freezes the round the keys do nothing: the card says so; with the cursor up, click
  hText(p, "mv_brief_l2", game.frozen ? "ROUND STARTING" : p.capOn ? "" : "MOUSE1 / MOUSE2  CLASS");
  const ch = spawnChoices(p), open = ch.includes(p.spawnSel);
  const where = pilot ? "HELIPAD" : open ? (p.spawnSel === "heli" ? "HELICOPTER" : spawnLabel(p.spawnSel)) : "BASE";
  hText(p, "mv_brief_spawn", (pilot || ch.length < 2 ? "" : p.capOn ? "CLICK  " : "R  ") + "DEPLOY: " + where);
  const left = Math.max(0, Math.ceil(p.deployAt - TNOW));
  hText(p, "mv_brief_count", game.phase === "prep" && !game.over && p.deployAt <= (game.phaseEnd || 0) + 0.01 ? "ASSAULT IN " + left : left > 0 ? "DEPLOY IN " + left : "DEPLOYING");
}
