// ------------------------------------------------------------------ 99_debug: only in a test build (make_addon.py --debug): bots drive tanks; where the bots are and whether they move. AI-generated (Claude)
CONFIG.TANK.AI.ON = true;
let dbAt = 0, dbN = 0; /** @type {any} */ const dbWas = {};
mod({ name: "debug", order: 99, tick() {
  if (TNOW < dbAt || game.phase !== "battle") return; dbAt = TNOW + 10; dbN++; const rg = dbN < 6 ? 1 : dbN < 13 ? 0 : dbN < 18 ? 1 : 0; try { log("dbg " + dbN + " reachable_goal was " + Console.GetConvarBoolean("bot_path_require_reachable_goal")); } catch (e) {} Console.ServerCommand("bot_path_require_reachable_goal " + rg);      // 50 s on, 70 s off, 50 s on, then off: which of the two makes bots stand
  let moved = 0, n = 0; const L = [];
  for (const r of roster) { if (!r.alive || !r.p.deployed || r.p.seat) continue; n++; const w = dbWas[r.slot], d = w ? Math.round(dist2(w, r.pos)) : -1; if (d > 60) moved++; dbWas[r.slot] = r.pos;
    if (L.length < 8) { let v = v3(0, 0, 0), g = "?"; try { v = r.pawn.GetAbsVelocity(); const e = r.pawn.GetGroundEntity(); g = e ? e.GetClassName() : "air"; } catch (e) {} L.push(r.slot + ":" + (r.team === T ? "E" : "W") + " " + [r.pos.x, r.pos.y, r.pos.z].map(Math.round).join(",") + " v" + Math.round(Math.hypot(v.x, v.y)) + " d" + d + " " + g + " >" + (r.p.goal || "-")); } }
  let wu = "?"; try { wu = String(GameRules.IsWarmupPeriod()); } catch (e) {} let cv = ""; for (const c of ["bot_stop", "bot_freeze", "bot_zombie", "bot_dont_shoot", "bot_mimic"]) { try { cv += " " + c + "=" + Console.GetConvarBoolean(c); } catch (e) {} } try { cv += " freezetime=" + Console.GetConvarNumber("mp_freezetime"); } catch (e) {}
  // men inside each other (trench warfare's fault of 23 Dec): real positions, not the roster's
  const real = []; for (const r of roster) if (r.alive && r.p.deployed && !r.p.seat && r.pawn) { try { const o = r.pawn.GetAbsOrigin(); real.push([r.slot, o.x, o.y, o.z]); } catch (e) {} }
  let inside = 0, near = 0, rosterOff = 0; const pairs = []; for (let i = 0; i < real.length; i++) { const q = rosterAt[real[i][0]]; if (q && Math.hypot(q.pos.x - real[i][1], q.pos.y - real[i][2]) > 40) rosterOff++; for (let j = i + 1; j < real.length; j++) { const d = Math.hypot(real[i][1] - real[j][1], real[i][2] - real[j][2]), z = Math.abs(real[i][3] - real[j][3]); if (z < 72 && d < 31) { inside++; if (pairs.length < 4) pairs.push(real[i][0] + "+" + real[j][0] + "@" + Math.round(d)); } else if (z < 72 && d < 40) near++; } }
  log("dbg " + dbN + " pairs inside each other " + inside + " touching " + near + " roster wrong " + rosterOff + " " + pairs.join(" "));
  log("dbg " + dbN + ": warmup " + wu + cv + " | " + moved + " of " + n + " moved in 10 s | flags " + flags.map((f) => f.id + f.owner + "/" + f.n[T] + "-" + f.n[CT]).join(" ") + " | leash " + (stats.leash || 0) + " deaths " + (stats.deaths || 0) + " | " + L.join(" | "));
} });
