// ------------------------------------------------------------------ 35_gunseat: a free gunner's seat as a deploy point (CONFIG.GUNSEAT, 09_cfg_gunseat.js)
// The choice "gunner" (p.spawnSel) is offered while a helicopter of his side has a pilot and nobody at the gun, and more such seats than men who chose one before
// him. Who asked first has it (p.gsAsk) until his wave: nobody else is offered it. A man who boards on foot meanwhile still takes it: then BASE, with a word.
// h.gsAt = the last gunner who came in this way, h.gsN = how many since the pad, h.gsHold = kept until then for the one who got out on the ground.
function gunSeatOpen(h) {
  const G = CONFIG.GUNSEAT;
  if (!G || !G.ON || !h || !h.ent || h.locked || h.engineOut || (h.state !== "parked" && h.state !== "flying") || h.seats[0].slot < 0 || h.hp < CONFIG.HELI.SMOKE_HP) return false;
  const i = h.seats.findIndex((s) => s.kind === "gunner"); if (i < 0 || h.seats[i].slot >= 0) return false;
  return TNOW - (h.gsAt === undefined ? -1e9 : h.gsAt) >= G.EVERY && (h.gsN | 0) < G.SORTIE && TNOW >= (h.gsHold || 0);
}
const gunSeatAsks = (q) => !q.bot && q.team && !q.afk && q.spawnSel === "gunner" && !q.deployed && !isPilot(q);
// the helicopter whose gunner's seat p would deploy into now, or null
function gunSeatFor(p) {
  const G = CONFIG.GUNSEAT; if (!G || !G.ON || p.bot || isPilot(p) || TNOW < (p.gsNext || 0)) return null;
  const free = (helis[p.team] || []).filter(gunSeatOpen); if (!free.length) return null;
  const ask = [];
  for (const q of players.values()) {
    if (q.team !== p.team) continue;
    if (!gunSeatAsks(q)) { q.gsAsk = 0; continue; }
    if (!q.gsAsk) q.gsAsk = TNOW;
    if (q !== p && TNOW >= (q.gsNext || 0)) ask.push(q);
  }
  const before = ask.filter((q) => !p.gsAsk || q.gsAsk < p.gsAsk || (q.gsAsk === p.gsAsk && q.slot < p.slot)).length;
  free.sort((a, b) => humanAt(b) - humanAt(a));      // (a man's helicopter before a bot's)
  return free[before] || null;
}
function humanAt(h) { const q = players.get(h.seats[0].slot); return q && !q.bot ? 1 : 0; }
// deploy (20_players): he comes in at the gun of h (gunSeatFor, asked just before). False: he deploys at the base
function gunSeatIn(p, pawn, h) {
  const G = CONFIG.GUNSEAT, i = h ? h.seats.findIndex((s) => s.kind === "gunner") : -1;
  p.spawnSel = "base"; p.gsAsk = 0;
  if (i < 0 || !enterHeli(p, pawn, h, i)) { toast(p, "NO GUNNER SEAT: BASE", 3); stats.gunSeatLate = (stats.gunSeatLate || 0) + 1; return false; }
  h.gsAt = TNOW; h.gsN = (h.gsN | 0) + 1; p.gsNext = TNOW + G.AGAIN;
  p.protectUntil = TNOW + G.COVER; p.protectBase = false; p.protectPilot = false; p.coverKind = "gunner";
  stats.gunSeats = (stats.gunSeats || 0) + 1; stats.spawnAboard++;
  toastSlot(h.seats[0].slot, "GUNNER ON BOARD", 2.5);
  return true;
}
