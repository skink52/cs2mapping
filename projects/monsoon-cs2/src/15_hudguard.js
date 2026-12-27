// ------------------------------------------------------------------ 15_hudguard: no panel of another man's HUD stays on a screen (26 Dec 2026, playtest 14)
// What went wrong ("the choose team hud persists on the laptop", fixed by a reconnect). Read from CS2's client.dll and server.dll (17 Dec 2026), docs/HUD.md
// "A HUD that stays": the layouts are `observable`: whoever watches another player sees that player's panels, drawn on the layout copy of the man he
// watches. When he stops watching, the client looks only at the classes that copy holds for HIM: on another man's copy none, so nothing is taken off,
// and the server sends him no more changes for the man he watched. The class menu with PREPARE 0:09 stood frozen until he joined again.
// (A round restart is not it: custom_hud_layout is on CS2's list of entities a restart leaves alone.)
// The cure: a value for EVERYBODY on each switch that makes a panel visible. A player's own value goes before it, so it hides nothing of his; a
// change of it makes every client look that switch up again for the man he is now, and what is not his goes off. It alternates between "off" and
// "not set", which look the same: no flicker, no entry per player, about 27 entries a copy.
// EVERY: s for a round over all copies, on a map with up to 8 of them (a left-over stands that long at most); with more, one copy each 0.25 s: such a map has observable 0; AGAIN: s after a spawn / join for the second quick round (the first may
// reach a client before he has stopped watching). ON false: as before. The map's own cure is observable 0 (tools/make_map.py, a new map compile)
CONFIG.HUDCFG.COVER = { ON: true, EVERY: 2, AGAIN: 0.6 };
const HUD_SWITCH = [...Object.keys(HUDDATA.groups && typeof HUDDATA.groups === "object" ? HUDDATA.groups : {}).map((id) => [id, "show"]), ...["mv_feed_1", "mv_feed_2", "mv_feed_3"].map((id) => [id, "show"]),
                    ...["mv_pgun", "mv_prkt", "mv_pfpm", "mv_pbore", "mv_pmsl"].map((id) => [id, "on"]), ...["xh_show", "xh_hot", "xh_limit"].map((c) => ["mv_xhair", c])].filter(([id]) => hudHas(id));
let coverAt = 0, coverNext = 0, coverRush = 0, coverAgain = 0;
// one copy: every switch's value for everybody changes from "off" to "not set" or back
function hudCover(k) {
  const e = hudCopyEnt(k), c = hudCopies[k]; if (!e || !c) return;
  if (c.cover === undefined) for (const [id, cls] of HUD_SWITCH) { if (!c.ids.has(id)) { c.ids.add(id); c.bytes += id.length + 2; } if (!c.names.has(cls)) { c.names.add(cls); c.bytes += cls.length + 2; } c.bytes += 4; }
  c.cover = !c.cover;
  for (const [id, cls] of HUD_SWITCH) { if (c.cover) e.SetHasClass(id, cls, false); else e.SetHasClass(id, cls); }
  hudCalls += HUD_SWITCH.length; stats.hudCovers = (stats.hudCovers || 0) + 1;
}
// somebody spawned, joined or changed sides: all copies in the next ticks (one a tick), and once more AGAIN s later. Only on a map with up to 8 copies: one with
// more has observable 0 (playtest 14), nobody is ever shown another man's panels there, and the slow round alone stays as a net
function hudCoverSoon() { if (hudCount > 8) return; coverRush = Math.max(1, hudCount); coverAgain = TNOW + CONFIG.HUDCFG.COVER.AGAIN; }
function tickHudCover() {
  tickHudSweep();
  const C = CONFIG.HUDCFG.COVER;
  if (!C.ON || !hudCount || TNOW < hudRetryAt) return;
  let on = false; for (const r of roster) if (!r.bot) { on = true; break; }
  if (!on && !coverRush && !coverAgain) return;      // (nobody to look at it)
  if (coverAgain && TNOW >= coverAgain) { coverAgain = 0; coverRush = hudCount; }
  if (coverRush > 0) coverRush--; else if (TNOW < coverAt) return;
  coverAt = TNOW + Math.max(C.EVERY / hudCount, 0.25); coverNext = (coverNext + 1) % hudCount;
  if (!hudCopies[coverNext] || !hudCopies[coverNext].seen.size) return;      // (nobody's panels were ever on this copy: nothing can be left over from it)
  try { hudCover(coverNext); } catch (e) { coverAt = TNOW + 5; coverRush = 0; logErr("hud cover", e); }
}
