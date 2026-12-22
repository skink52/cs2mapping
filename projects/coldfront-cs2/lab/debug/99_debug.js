// ------------------------------------------------------------------ 99_debug: only in a test build (make_addon.py --debug): bots drive tanks; where the bots are and whether they move. AI-generated (Claude)
CONFIG.TANK.AI.ON = true;
let dbAt = 0, dbN = 0; /** @type {any} */ const dbWas = {};
mod({ name: "debug", order: 99, tick() {
  if (TNOW < dbAt || game.phase !== "battle") return; dbAt = TNOW + 10; dbN++; let moved = 0, n = 0; const L = [];
  for (const r of roster) { if (!r.alive || !r.p.deployed || r.p.seat) continue; n++; const w = dbWas[r.slot], d = w ? Math.round(dist2(w, r.pos)) : -1; if (d > 60) moved++; dbWas[r.slot] = r.pos;
    if (L.length < 8) { let v = v3(0, 0, 0), g = "?"; try { v = r.pawn.GetAbsVelocity(); const e = r.pawn.GetGroundEntity(); g = e ? e.GetClassName() : "air"; } catch (e) {} L.push(r.slot + ":" + (r.team === T ? "E" : "W") + " " + [r.pos.x, r.pos.y, r.pos.z].map(Math.round).join(",") + " v" + Math.round(Math.hypot(v.x, v.y)) + " d" + d + " " + g + " >" + (r.p.goal || "-")); } }
  log("dbg " + dbN + ": " + moved + " of " + n + " moved in 10 s | flags " + flags.map((f) => f.id + f.owner + "/" + f.n[T] + "-" + f.n[CT]).join(" ") + " | leash " + (stats.leash || 0) + " deaths " + (stats.deaths || 0) + " | " + L.join(" | "));
} });
