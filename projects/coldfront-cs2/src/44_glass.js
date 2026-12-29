// ------------------------------------------------------------------ 44_glass: window panes in the way of what the script fires, blows up and looks at
// tools/gen/glass.py puts prop_dynamic panes cf_pane_01 .. into the windows. CS2's own bullets, knives and grenades break them by themselves (health 1).
// What the script does by trace does not: a rocket would go off on the glass, and a gunner would not see the man behind it. So these ask glTrace, not trace:
//   glTrace(kind, cfg)          looks through panes, breaks nothing (sight, cover)
//   glTrace(kind, cfg, true)    flies through and breaks them (rockets, shells, rounds, back-blast)
//   glBlast(pos, r)             every pane inside r goes, the nearest first (blast() calls it)
// Nothing here runs per tick, and a trace costs more only when it did hit a pane. A map without panes works as before.
// MAX names looked for; PASS panes one trace may pass; WAVE of a blast in u/s; GAP = least time between two panes of one blast (each falls into about 65 pieces)
const GL = { PRE: "cf_pane_", MAX: 99, PASS: 4, WAVE: 3000, GAP: 0.015, PROPS: 8 };      // PROPS: so many boxes, chairs, mugs (48_break) one blast breaks at most: each throws 3 to 7 pieces
/** @type {{ name: string, ent: any, pos: V, gone: boolean, prop?: boolean }[]} */
const glPanes = [];
/** @type {Map<string, any>} */
const glBy = new Map();
function glBreak(g, delay) { if (g.gone) return; g.gone = true; if (live(g.ent)) { fireEnt(g.ent, "Break", undefined, delay); bump("glass"); } }
// the pane a trace hit, or undefined. By name: the handle in a trace need not be the same object as the one from FindByName
function glOf(e) {
  if (!e || !glPanes.length) return undefined;
  try { return glBy.get(e.GetEntityName()); } catch (err) { return undefined; }
}
// like trace(): null = this kind has no trace left in this tick
function glTrace(kind, cfg, breaks) {
  let tr = trace(kind, cfg), g = tr && tr.didHit ? glOf(tr.hitEntity) : undefined; if (!g) return tr;
  const way = vsub(cfg.end, cfg.start), len = vlen(way) || 1, dir = vscale(way, 1 / len); let f = 0;
  for (let n = 0; g && n < GL.PASS; n++) {
    if (breaks) glBreak(g);
    // on from just behind the pane, longer when the way slants: ignoreEntity stays free for the two hulls it is fast for
    const c = tr.normal ? Math.abs(vdot(tr.normal, dir)) : 1; f = f + (1 - f) * tr.fraction + 2 / Math.max(0.2, c) / len;
    if (f >= 1) return NO_HIT(cfg.end);
    const q = trace(kind, { ...cfg, start: vadd(cfg.start, way, f) }); if (!q) return null;
    tr = q; g = q.didHit ? glOf(q.hitEntity) : undefined;
  }
  return { didHit: tr.didHit, fraction: f + (1 - f) * tr.fraction, startedInSolid: false, end: tr.end, normal: tr.normal, hitEntity: tr.hitEntity };
}
function glBlast(pos, r) {
  /** @type {{ g: any, d: number }[]} */
  const near = []; for (const g of glPanes) if (!g.gone) { const d = dist3(g.pos, pos); if (d >= r) continue; if (live(g.ent)) near.push({ g, d }); else g.gone = true; }      // bullets broke that one: CS2 does not tell us
  near.sort((a, b) => a.d - b.d); let at = -1, props = 0;
  for (const q of near) { if (q.g.prop && ++props > GL.PROPS) continue; at = Math.max(q.d / GL.WAVE, at + GL.GAP); glBreak(q.g, at); }
}
mod({
  name: "glass", order: 12,
  load() {                                       // every round: CS2 has made the entities anew. After a script reload some are broken and missing, so all names are asked for
    glPanes.length = 0; glBy.clear();
    for (let i = 1; i <= GL.MAX; i++) {
      const name = GL.PRE + (i < 10 ? "0" : "") + i, e = ent(name); if (!e) continue;
      try { const g = { name, ent: e, pos: e.GetAbsOrigin(), gone: false }; glPanes.push(g); glBy.set(name, g); } catch (err) {}
    }
  },
  counts() { return { panes: glPanes.length }; },
});
