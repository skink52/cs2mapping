// ------------------------------------------------------------------ 73_points: the round points on the screen (CONFIG.POINTS, 09_cfg_gunseat.js)
// The points are the server's (p.rq, a display copy: 27_server s1). Shown: in the class tag under the radar (70_hud), in the class card's title, and as SCORE in the
// scoreboard (TAB): the difference is added, so whatever else counts there (CS2's own points for a kill) is put right within EVERY s. Nothing is
// written without a server that keeps points: then SCORE is CS2's own.
function tickTabScore() {
  const C = CONFIG.POINTS; if (!C || C.TAB !== "points" || !srvEco()) return;
  const E = Math.max(1, Math.round(C.EVERY * 64));
  for (const r of roster) {
    const p = r.p; if ((tickNo + r.slot) % E !== 0 || p.bot || (r.team !== T && r.team !== CT) || !p.ctl) continue;
    try { const d = Math.round(p.rq | 0) - p.ctl.GetScore(); if (d) { p.ctl.AddScore(d); stats.tabScore = (stats.tabScore || 0) + 1; } } catch (e) { logErr("scoreboard", e); return; }
  }
}
// points came in (27_server srvState: s1 with a gain and its reason): "12 PTS  +2 KILL" in the tag for GAIN s, added up while it stands. In a seat or at a gun the
// tag is not drawn: a toast there, unless another one is up
function pointGain(p, n, why) {
  const C = CONFIG.POINTS; if (!C || !(n > 0) || p.bot) return;
  p.gainN = TNOW < (p.gainUntil || 0) ? (p.gainN | 0) + n : n;
  if (why !== "bounty" || !p.gainWhy || TNOW >= (p.gainUntil || 0)) p.gainWhy = C.WORD[why] || "";      // (a bounty comes with its kill)
  p.gainUntil = TNOW + C.GAIN; p.statusAt = 0;
  if ((p.heli || p.mount >= 0 || p.board) && p.deployed && TNOW >= p.toastUntil && why !== "resupply" && why !== "heal") toast(p, gainText(p), 1.5);
}
function gainText(p) { return "+" + p.gainN + (p.gainWhy ? " " + p.gainWhy : ""); }
// the tag's text while points have just come in, else ""
function gainTag(p) { return TNOW < (p.gainUntil || 0) && armoryOpen() ? (p.rq | 0) + " PTS  " + gainText(p) : ""; }
