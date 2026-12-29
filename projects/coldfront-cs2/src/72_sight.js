// ------------------------------------------------------------------ 72_sight: marks on world points, crosshair, lock ring, threat arcs (plan section 5.9)
// A mark is a 96 px square on a grid of STEP px: one panel moves it across, its child up and down. The client smooths the steps. The gun's mark is a small crosshair and has a third
// panel inside for the rest in steps of FINE px, across and down in one class; all three move at the same even speed, so their sum does too
const SIGHT_MARKS = ["gun", "lead", "lock"], SIGHT_FINE = Math.round(CONFIG.HUD.SIGHT.STEP / CONFIG.HUD.SIGHT.FINE), SF = Array.from({ length: SIGHT_FINE * SIGHT_FINE }, (_, i) => "f" + i);      // at the rim a mark turns into an arrow
const SX = Array.from({ length: 2 * CONFIG.HUD.SIGHT.NX + 1 }, (_, i) => "x" + i), SY = Array.from({ length: 2 * CONFIG.HUD.SIGHT.NY + 1 }, (_, i) => "y" + i);
const ARC_N = Math.round(360 / CONFIG.HUD.ARC.STEP), ARC_TONES = { shell: "a_shell", tank: "a_tank", missile: "a_missile" };
Object.assign(HUD_RULES, {
  cf_xh: (p) => p.hudp.sightOn && isUp(p) && hqShown(p, "cf_xh"), cf_ring: (p) => p.hudp.sightOn && isUp(p) && hqShown(p, "cf_ring"),
  cf_p_gun: (p) => markUp(p, "gun"), cf_p_lead: (p) => markUp(p, "lead"), cf_p_lock: (p) => markUp(p, "lock"),
  cf_arc_1: (p) => arcUp(p, 0), cf_arc_2: (p) => arcUp(p, 1), cf_arc_3: (p) => arcUp(p, 2),
});
// where a world point is on a 1080 high screen, px from its middle. null when it is behind the eye
function sightProject(cam, B, pos) {
  const x = pos.x - cam.pos.x, y = pos.y - cam.pos.y, z = pos.z - cam.pos.z, f = x * B.f.x + y * B.f.y + z * B.f.z, l = x * B.l.x + y * B.l.y + z * B.l.z, u = x * B.u.x + y * B.u.y + z * B.u.z;
  return { x: -l, y: -u, z: f };
}
const markUp = (p, k) => p.hudp.sightOn && hqShown(p, "cf_p_" + k);
function sightMark(p, k, pt, cam, B, focal, load) {
  const S = CONFIG.HUD.SIGHT, id = "cf_p_" + k;
  if (!pt || !cam) { if (hqShown(p, id)) hClass(p, id, "show", false, 1); return; }
  const q = sightProject(cam, B, pt); let sx, sy, edge;
  if (q.z > 1) { sx = focal * q.x / q.z; sy = focal * q.y / q.z; edge = Math.abs(sx) > S.EDGE_X || Math.abs(sy) > S.EDGE_Y; }
  else { sx = q.x; sy = q.y; edge = true; if (!sx && !sy) sy = 1; }
  let dir = "";
  if (edge) { const m = Math.min(S.EDGE_X / Math.max(1e-6, Math.abs(sx)), S.EDGE_Y / Math.max(1e-6, Math.abs(sy))); sx *= m; sy *= m; dir = "d" + (((Math.round(Math.atan2(sy, sx) * R2D / 45) % 8) + 8) % 8); }
  hClass(p, id, "show", true, 1);
  const fine = k === "gun", F = SIGHT_FINE, h = F >> 1, tx = fine ? Math.round(sx / S.FINE) : 0, ty = fine ? Math.round(sy / S.FINE) : 0, ix = fine ? Math.floor((tx + h) / F) : Math.round(sx / S.STEP), iy = fine ? Math.floor((ty + h) / F) : Math.round(sy / S.STEP);
  hSwap(p, id, "x", SX[hqStep(p, id, "x", SX, clampN(ix + S.NX, 0, 2 * S.NX))], 1); hSwap(p, id + "_y", "y", SY[hqStep(p, id + "_y", "y", SY, clampN(iy + S.NY, 0, 2 * S.NY))], 1);
  if (fine) { hSwap(p, id + "_f", "f", SF[(ty - iy * F + h) * F + tx - ix * F + h], 1); hSwap(p, id + "_f", "ld", load && !dir ? "load" : "", 1); }
  hSwap(p, id + "_y", "d", dir, 1);
}
// s = { cam: { pos, ang, focal }, xhair: "show" | "hot" | "limit" | "tube" | "plain" | "off", pips: { gun, lead, lock: V }, mark: "load" = the gun's mark is broken and dim, heat 0..1,
//       lock: what msLock(p) returns: { state: "off" | "seek" | "lock", frac, pip } } | null
function drawSight(p, s) {
  const hp = p.hudp; if (p.bot) return;
  if (!s) {
    if (!hp.sightOn) return; hp.sightOn = false; hClass(p, "cf_xh", "show", false, 1); hClass(p, "cf_ring", "show", false, 1);
    for (const k of SIGHT_MARKS) if (hqShown(p, "cf_p_" + k)) hClass(p, "cf_p_" + k, "show", false, 1);
    return;
  }
  hp.sightOn = true; hp.sightAt = TNOW;
  const cam = s.cam && s.cam.pos && s.cam.ang ? s.cam : null, B = cam ? angleBasis({ pitch: cam.ang.pitch, yaw: cam.ang.yaw, roll: cam.ang.roll || 0 }) : null, focal = (cam && cam.focal) || CONFIG.HUD.SIGHT.FOCAL, pips = s.pips || {}, L = s.lock;
  const x = s.xhair && s.xhair !== "off" ? "x_" + s.xhair : ""; hClass(p, "cf_xh", "show", !!x || s.heat > 0, 1); hSwap(p, "cf_xh", "xh", x, 1);
  hSwap(p, "cf_xh_heat", "w", s.heat === undefined || s.heat <= 0 ? "" : barW(Math.max(0.05, s.heat)), 1);
  for (const k of SIGHT_MARKS) sightMark(p, k, k === "lock" && L ? (L.state !== "off" ? L.pip : null) : pips[k], cam, B, focal, s.mark === "load");
  if (L || hqShown(p, "cf_ring")) {
    hClass(p, "cf_ring", "show", !!L, 1);
    if (L) { hSwap(p, "cf_ring", "lk", L.state === "lock" ? "l_lock" : L.state === "seek" ? "l_seek" : "l_off", 1); hSwap(p, "cf_ring", "q", L.state === "seek" ? "q" + clampN(Math.round((L.frac || 0) * 10), 0, 10) : "", 1); }
  }
  if (L) hSwap(p, "cf_p_lock_y", "lk", L.state === "lock" ? "l_lock" : "l_seek", 1);
}

// ------------------------------------------------------------------ threat arcs: where it comes from, on a circle round the crosshair. Priority 0: never late
function arcUp(p, i) { const a = p.hudp.arcs && p.hudp.arcs[i]; return !!a && TNOW < a.until; }
function arcPut(p, yaw, pos, tone, secs) {
  if (p.bot || !isUp(p)) return;
  const A = CONFIG.HUD.ARC, hp = p.hudp, L = hp.arcs || (hp.arcs = []); let k = -1, old = 1e18;
  for (let i = 0; i < L.length && k < 0; i++) if (L[i] && L[i].tone === tone && TNOW < L[i].until && Math.abs(wrap180(L[i].yaw - yaw)) <= A.MERGE) k = i;
  if (k < 0) for (let i = 0; i < A.SLOTS; i++) { const a = L[i], w = !a || TNOW >= a.until ? -1 : a.until; if (w < old) { old = w; k = i; } }
  L[k] = { yaw, pos, tone, until: TNOW + (secs || A.SECS) }; arcDraw(p, k);
}
function arcDraw(p, i) {
  const a = p.hudp.arcs[i], id = "cf_arc_" + (i + 1); if (!a) return;
  hSwap(p, id, "a", "a" + (((ARC_N / 2 - Math.round(wrap180(a.yaw) / CONFIG.HUD.ARC.STEP)) % ARC_N) + ARC_N) % ARC_N, 0); hSwap(p, id, "tone", ARC_TONES[a.tone] || "a_tank", 0); hClass(p, id, "show", true, 0);
}
// yawDeg = degrees to the LEFT of where he looks (wrap180(yaw of the threat - his eye yaw)). tone: "shell" | "tank" | "missile"
function edgeArc(p, yawDeg, tone, secs) { arcPut(p, wrap180(yawDeg), null, tone, secs); }
// the same for a place in the world: the arc keeps pointing at it while he turns (one eye read at 8 Hz while it shows)
function edgeArcAt(p, pos, tone, secs) { const r = rosterAt[p.slot]; if (p.bot || !r || !r.pawn || !r.alive) return; arcPut(p, wrap180(Math.atan2(pos.y - r.pos.y, pos.x - r.pos.x) * R2D - eyeOf(r.pawn).yaw), pos, tone, secs); }
// 8 Hz: a sight nobody draws any more goes off; arcs turn and end
function sightTick(p, r) {
  const hp = p.hudp; if (hp.sightOn && TNOW - hp.sightAt > CONFIG.HUD.SIGHT.STALE) drawSight(p, null);
  const L = hp.arcs; if (!L) return;
  let live = 0, yaw = null;
  for (let i = 0; i < L.length; i++) {
    const a = L[i]; if (!a) continue;
    if (TNOW >= a.until || !r.alive) { L[i] = null; hClass(p, "cf_arc_" + (i + 1), "show", false, 1); continue; }
    live++; if (!a.pos || !r.pawn) continue;
    if (yaw === null) yaw = eyeOf(r.pawn).yaw;
    a.yaw = wrap180(Math.atan2(a.pos.y - r.pos.y, a.pos.x - r.pos.x) * R2D - yaw); arcDraw(p, i);
  }
  if (!live) hp.arcs = null;
}
