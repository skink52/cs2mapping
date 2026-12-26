// ---------------------------------------------------------------- nothing of a watched player's HUD stays on a screen (49_hudguard.js)
// the screens on the root and the big cards; the rest a watched player had on (markers, bars, radar dots) follows when somebody stops watching him. Not every panel: with 24 copies
// that would be 950 changes a second to every client
const IFR_HUD_SHOWS = [];
for (const [id, p] of IFR_HUD_PANELS) for (const c of p.cls) if (id === IFR_HUD_ROOT ? !/^stTeam/.test(c) : c === 'stOn' && /^ifr_(help|load|lb|line)$/.test(id)) IFR_HUD_SHOWS.push([id, c]);
const ifrHudGuard = new HudGuard(CONFIG.HUD_GUARD, IFR_HUD_SHOWS, {
  copies: () => (ifrHudLaysOk() ? ifrHudLays.map((L) => (L.ids.size ? L.ent : undefined)) : []),      // (a copy nobody was ever put on has nothing to clear)
  copyOf: (slot) => { const s = ifrHudSlots.get(slot); return s && s.lay !== undefined ? s.lay : -1; },
  shown: (slot) => { const s = ifrHudSlots.get(slot), o = []; if (s) for (const [id, m] of s.have) for (const [cls, on] of m) if (on === true) o.push([id, cls]); return o; },
  note: (k, id, cls) => { const L = ifrHudLays[k]; ifrHudRef(id); ifrHudTableNote(L, id, cls); L.tableBytes += IFR_HUD_ENTRY_BYTES; },
});
