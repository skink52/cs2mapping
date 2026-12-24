// ------------------------------------------------------------------ 34_tank_up: what a server's shop may change on a tank: its paint and its driver's upgrades (docs/SERVER_TANK.md)
// The map sells nothing and knows no price: it says what it can show and do, the server's plugin says who has what. Without a plugin: the standard paint and factors of 1, nothing else.
// Paint = a look the model has (parts.json `paints`, through LAYOUT.models). Upgrades = levels a man has; they count while he drives, never in the roof gun's seat. AI-generated (Claude) for skink52. Simulated only
/** the factor of one effect for this tank now, 1 without upgrades. The one question the other files ask @param {any} v @param {string} key a word of CONFIG.TANK.UP.TREE.<upgrade> */
function tankUp(v, key) { const k = v.data ? v.data.up : null, x = k ? k[key] : 1; return x === undefined ? 1 : x; }
const TU_TANK = "tank", TU_LEVELS = 3, tuRefused = new Set();
const tuWords = () => (CONFIG.TANK.UP && CONFIG.TANK.UP.ON ? Object.keys(CONFIG.TANK.UP.TREE) : []);
/** @param {string} w */ const tuTop = (w) => Math.min(TU_LEVELS, ...Object.values(CONFIG.TANK.UP.TREE[w]).map((l) => l.length));
const tuMan = (x) => (/^\d{1,2}$/.test(x || "") ? players.get(+x) : undefined);
// levels -> factors, or null when none counts. Each stays inside LIMIT whatever the table says; an effect without a limit does nothing
function tuFactors(levels) {
  const U = CONFIG.TANK.UP, W = tuWords(); /** @type {any} */ let out = null;
  for (const w of Object.keys(levels || {})) {
    const n = W.includes(w) ? Math.min(levels[w], tuTop(w)) : 0; if (!(n >= 1)) continue;
    for (const [k, l] of Object.entries(U.TREE[w])) { const B = U.LIMIT[k.startsWith("hit_") ? "hit" : k], x = l[n - 1]; if (!B || !Number.isFinite(x)) continue; out = out || {}; out[k] = clampN((out[k] || 1) * x, B[0], B[1]); }
  }
  return out;
}
function tuSeat(v, p) { v.data.up = p && !p.bot && srv.ups && p.up ? tuFactors(p.up) : null; }
const tuDrives = (p) => (p.seat && p.seat.v && p.seat.v.kind === "tank" && p.seat.i === 0 && p.seat.v.data ? p.seat.v : null);

// ------------------------------------------------------------------ upgrades: `on` names the feature "upgrades" -> ups (what there is), up (what has he?) -> u1 (his levels)
let tuNo = 0;                                            // each man who is asked for has a number, and the answer repeats it: a late one for the man who had his slot before counts for nobody
function tuForget() { tuRefused.clear(); for (const p of players.values()) { p.up = null; p.upGot = false; p.upAskAt = -99; p.upAsks = 0; } for (const v of tkAll) if (v.data) v.data.up = null; }
function tuHello() { tuForget(); srvSend(-1, "ups", [TU_TANK, ...tuWords().map((w) => w + "-" + tuTop(w))]); }
// u1.<slot>.tank.<number>.<word>-<level>... | 0: the number of the map's `up`, all he has, in place of what was known. A word this map has not: refused, code 1. A level over the highest: code 5, and he gets the highest
function tuMail(f) {
  const p = tuMan(f[1]); if (!srv.ups || !p || p.bot || f[2] !== TU_TANK) return; const W = tuWords(), out = /** @type {any} */ ({}), num = f.length > 4 && /^\d{1,5}$/.test(f[3]), L = f.slice(num ? 4 : 3); if (num && +f[3] !== p.upNo) { bump("upLate"); return; } let good = L[0] === "0";
  const no = (w, n, code) => { if (tuRefused.has(w + code)) return; tuRefused.add(w + code); srvSend(p.slot, "refused", ["up", w, n, code]); };
  for (const x of L) { const m = /^([a-z][a-z0-9]{0,15})-(\d{1,3})$/.exec(x); if (!m) continue; good = true; const w = m[1], n = +m[2]; if (!W.includes(w)) { no(w, n, 1); continue; } if (n > tuTop(w)) no(w, n, 5); out[w] = Math.min(n, tuTop(w)); }
  if (!good) { bump("upBad"); return; }                // nothing in it that can be read: what he has stays
  p.up = out; p.upGot = true; const v = tuDrives(p); if (v) tuSeat(v, p);
}
// asked like `wear`: three times after 5 s, then once a minute
function tuAsk() {
  const S = CONFIG.SERVER; if (!srv.on || !srv.ups) return;
  for (const p of players.values()) if (!p.bot && onSide(p) && !p.upGot && TNOW - p.upAskAt >= (p.upAsks > S.WEAR_TRIES ? S.WEAR_SLOW : S.WEAR_WAIT)) { p.upAskAt = TNOW; p.upAsks++; if (!p.upNo) p.upNo = tuNo = (tuNo || TICK % 9000) % 9999 + 1; srvSend(p.slot, "up", [TU_TANK, p.upNo]); }
}

// ------------------------------------------------------------------ paint: the contract's kind "vehicle", key "tank". The id on the wire is cf + side + the paint's id (cfwcity), so each has one side
const TP_PARTS = ["hull", "turret", "barrel", "roof_mg"], TP_BELTS = ["track_l", "track_r"];
/** @returns {any[]} */ const tpList = (team) => { const P = CONFIG.TANK.PAINT, M = (LAYOUT.models || {})["tank_" + sideOf(team)]; return P && P.ON && M && Array.isArray(M.paints) ? M.paints.filter((q) => !P.NOT.includes(q.id) || q.id === P.STD) : []; };
const tpWire = (team, q) => CONFIG.TANK.PAINT.ID + sideOf(team) + q.id;
const tpStd = (team) => { const L = tpList(team); return L.find((q) => q.id === CONFIG.TANK.PAINT.STD) || L[0]; };
const tpOf = (v) => tpList(v.team).find((q) => q.id === v.data.paint) || tpStd(v.team);
// all paints but the standard one: that is what a tank wears when nobody has another
function tpHello() { const ids = TEAMS.flatMap((t) => tpList(t).filter((q) => q !== tpStd(t)).map((q) => tpWire(t, q))); for (let i = 0; i < ids.length; i += 9) srvSend(-1, "items", ["vehicle", ids.slice(i, i + 9).join("-")]); }
// w1.<slot>.<side>.vehicle.tank-<id> | 0. With nothing in it that can be read what he has stays. An id that is not there (1) or the other side's (2) is refused once, and he has the standard paint
function tpMail(p, f) {
  if (!srv.wear || p.bot || f[2] !== sideWord(p.team) || f[4] === undefined) return; let id = "", code = 0, read = false; for (const x of f.slice(4)) { const m = /^([a-z0-9]+)-([a-z0-9]+)$/.exec(x); if (m || x === "0") read = true; if (m && m[1] === TU_TANK) id = m[2]; else if (!m && x !== "0") bump("paintBad"); } if (!read) return;
  p.paint = ""; if (id) { const at = TEAMS.find((t) => tpList(t).some((q) => tpWire(t, q) === id)); code = !at ? 1 : at !== p.team ? 2 : 0; if (!code) p.paint = id.slice(CONFIG.TANK.PAINT.ID.length + 1); }
  if (code && !skinRefused.has("tank" + id)) { skinRefused.add("tank" + id); srvSend(p.slot, "refused", ["vehicle", TU_TANK, id, code]); }
  const v = tuDrives(p); if (v) tpSeat(v, p);
}
// a tank as it comes to its pad: the standard paint, open to the first man who takes the driver's seat there. paintBy = his slot, paintOut = it has left the pad, look, belt = what was sent
function tpNew(v) { Object.assign(v.data, { paint: "", paintBy: -1, paintOut: false, worn: false, look: -1, belt: null }); }
// whoever drives it first, while it stands on its pad undamaged, gives it his paint. Then it keeps that until it is lost
function tpSeat(v, p) {
  const D = v.data; if (p.bot || D.paintOut || (D.paintBy >= 0 && D.paintBy !== p.slot) || v.hp < v.hpMax * 0.999 || !tpList(v.team).length || tpAway(v)) return;
  D.paintBy = p.slot; if (D.paint !== p.paint) { D.paint = p.paint; tpShow(v); bump("tankPaints"); }
}
const tpAway = (v) => dist2(v.pose.pos, arr3(v.home0.at)) > CONFIG.TANK.PAINT.HOME;
// sends what is not shown yet: the damaged look from DMG of its health down, the clean one again from FIXED up; the belts of the paint
function tpShow(v) {
  const D = v.data, P = CONFIG.TANK.PAINT, q = tpOf(v); if (!q) return; const f = v.hp / v.hpMax; D.worn = f <= P.DMG || (D.worn && f < P.FIXED); const n = D.worn ? q.skins.dmg : q.skins.clean;
  if (n !== D.look) { D.look = n; for (const k of TP_PARTS) fireEnt(v.ent[k], "Skin", n); }
  if (D.belt !== q.tracks) { D.belt = q.tracks; TP_BELTS.forEach((k, i) => { const T0 = D.track[i]; T0.skin = q.tracks.base + T0.p; fireEnt(v.ent[k], "Skin", T0.skin); }); }
}
// over a script reload
const tpSave = (v) => [v.data.paint, v.data.paintBy, v.data.paintOut ? 1 : 0];
function tpRestore(v, a) { if (!Array.isArray(a) || !tpList(v.team).length) return; const D = v.data; D.paint = String(a[0] || ""); D.paintBy = Number.isInteger(a[1]) ? a[1] : -1; D.paintOut = !!a[2]; tpShow(v); }

mod({
  name: "tankup", order: 42,
  tick() {
    if ((TICK & 15) === 13) tuAsk(); if ((TICK & 7) !== 4) return;
    for (const v of tkAll) { if (!vehAlive(v) || !v.data || !v.data.S || !tpList(v.team).length) continue; if (!v.data.paintOut && tpAway(v)) v.data.paintOut = true; tpShow(v); }
  },
});
