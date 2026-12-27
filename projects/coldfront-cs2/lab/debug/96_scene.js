// ------------------------------------------------------------------ 96_scene: only in a test build for one hidden look: console words that set up a picture on the real map. AI-generated (Claude)
//   cfs in [class]      the first person deploys      cfs hurt <share of health>      cfs gun | drive | out      cfs boom      cfs side <degrees> <u> <u up>      cfs give <weapon>      cfs cache      cfs men 220 50 0 cfwmp cfeofficer ...      cfs who      cfs near      behind the own tank, as a man who repairs it
const scMe = () => [...players.values()].find((q) => !q.bot && onSide(q)); let scHp = -1;
const scTank = (p) => tkAll.find((v) => v.team === p.team && vehAlive(v)) || tkAll.find((v) => v.team === p.team);
function scGo(p, pawn, at, v) { const c = v.pose.pos, d = v3(c.x - at.x, c.y - at.y, c.z + 50 - at.z - 64); pawn.Teleport({ position: at, angles: { pitch: 0, yaw: Math.atan2(d.y, d.x) * 57.2958, roll: 0 }, velocity: v3(0, 0, 0) }); pawn.SetEyeAngles({ pitch: -Math.atan2(d.z, Math.hypot(d.x, d.y)) * 57.2958, yaw: Math.atan2(d.y, d.x) * 57.2958, roll: 0 }); }
function scDo(w) {
  const p = scMe(); if (!p) { log("scene: nobody"); return; } const r = rosterAt[p.slot], pawn = r && r.pawn, v = scTank(p); if (!pawn || !v) { log("scene: no body or no tank"); return; }
  if (w[0] === "in") { if (w[1]) p.cls = w[1]; p.kit = classKit(p); if (v.state === "none") log("scene tank " + vehRespawn(v, true)); log("scene in " + deploy(p, pawn) + " " + p.cls); }
  else if (w[0] === "hurt") { scHp = +w[1]; if (vehAlive(v)) v.hp = Math.round(v.hpMax * scHp); log("scene hurt " + v.id + " " + v.hp); }
  else if (w[0] === "mend") { scHp = -1; }
  else if (w[0] === "gun" || w[0] === "drive") { const i = w[0] === "gun" ? 1 : 0; log("scene seat " + i + " " + (p.seat ? vehSwap(p, pawn, v, i) : vehEnter(p, pawn, v, i))); }
  else if (w[0] === "out") { if (p.seat) vehLeave(p, pawn, "key"); log("scene out"); }
  else if (w[0] === "boom") { scHp = -1; vehKill(v, -1, "trial"); log("scene boom " + v.id + " " + v.state); }
  else if (w[0] === "side") { const c = v.pose.pos, a = (Math.atan2(v.pose.B.f.y, v.pose.B.f.x) * 57.2958 + +w[1]) / 57.2958; scGo(p, pawn, v3(c.x + Math.cos(a) * +w[2], c.y + Math.sin(a) * +w[2], c.z + +(w[3] || 4)), v); }
  else if (w[0] === "near") { const q = vadd(v.pose.pos, v.pose.B.f, -175); scGo(p, pawn, v3(q.x, q.y, q.z + 6), v); }
  else if (w[0] === "move") { v.pose.pos = v3(+w[1], +w[2], tkGround([+w[1], +w[2], 0])); taApply.reset(v, { x: +w[1], y: +w[2], z: v.pose.pos.z, yaw: +w[3] }); tkPose(v, 1); v.boxAt = -1; }
  else if (w[0] === "at") { scGo(p, pawn, v3(+w[1], +w[2], +w[3]), v); }
  else if (w[0] === "give") {      // cfs give awp: through the script's own give(), so the side's model is on (console `give` skips it)
    const old = pawn.FindWeaponBySlot(CSGearSlot.RIFLE); if (old) pawn.DestroyWeapon(old); give(pawn, "weapon_" + w[1], true); const g = findGun(pawn, "weapon_" + w[1]); log("scene gave " + w[1] + ": " + (g ? g.GetModelName() : "nothing"));
  }
  else if (w[0] === "men") {      // cfs men <u ahead> <u apart> <degrees, 0 = they look at you> <uniform> <uniform> ...: bots of the right side stand in a row before you in uniforms of the shop, put on the script's own way
    const e = pawn.GetEyeAngles().yaw / 57.2958, o = pawn.GetAbsOrigin(), ids = w.slice(4), used = new Set(), f = v3(Math.cos(e), Math.sin(e), 0); let said = "";
    ids.forEach((id, i) => {
      const team = id[2] === "e" ? T : CT, q = [...players.values()].find((x) => x.bot && x.team === team && !used.has(x) && isAlive(pawnOf(x.slot))); if (!q) { said += " " + id + ":no bot"; return; } used.add(q); const b = pawnOf(q.slot);
      if (!q.deployed) said += " " + id + ":" + deploy(q, b);
      if (id !== "class") { const ok = skinTake(["i1", id, "skin", team === T ? "t" : "ct", "all", "player/gmod/" + id + "/" + id, "map"]); if (!ok) said += " " + id + ":THE MAP HAS NOT LOADED IT"; for (const k of SKIN_KEYS) q.wear[k] = id; } else q.wear = {}; q.skinDone = false;
      const s = (i - (ids.length - 1) / 2) * +w[2], x = o.x + f.x * +w[1] + f.y * s, y = o.y + f.y * +w[1] - f.x * s, yaw = e * 57.2958 + 180 + +w[3];
      const at = { position: v3(x, y, tkGround([x, y, o.z]) + 2), angles: { pitch: 0, yaw, roll: 0 }, velocity: v3(0, 0, 0) }; b.Teleport(at); b.SetEyeAngles({ pitch: 0, yaw, roll: 0 });
    });
    let k = 0; for (const x of players.values()) { const b = pawnOf(x.slot); if (x.bot && !used.has(x) && x.deployed && isAlive(b)) { const L = points.spawn[x.team]; b.Teleport({ position: vadd(L[k++ % L.length].pos, v3(0, 0, 1), 4), velocity: v3(0, 0, 0) }); } }
    log("scene men " + used.size + " of " + ids.length + said);
  }
  else if (w[0] === "me") { const ok = skinTake(["i1", w[1], "skin", p.team === T ? "t" : "ct", "all", "player/gmod/" + w[1] + "/" + w[1], "map"]); for (const k of SKIN_KEYS) p.wear[k] = w[1]; p.skinDone = false; log("scene me " + w[1] + " " + ok); }      // his own hands and sleeves
  else if (w[0] === "who") log("scene who " + [...players.values()].filter((x) => x.bot && x.deployed).map((x) => { const b = pawnOf(x.slot); return x.slot + " " + (b ? String(b.GetModelName()).split("/").pop() : "-"); }).join(", "));
  else if (w[0] === "cache") log("scene cache " + cachedModels.size + " models, guns " + [...cachedModels].filter((m) => /weapons\//.test(m)).join(" "));
  else if (w[0] === "hud") {
    const h = p.hudp, e = /** @type {any} */ (hqEnt(p.slot)); let on = []; for (const [k, r] of h.cls) if (r.sent) on.push(k); log("scene hud up " + h.up + " ready " + h.ready + " reset " + h.needReset + " bot " + h.bot + " skip " + h.skip + " back " + (h.backUntil - TNOW).toFixed(1) + " stat " + JSON.stringify(hqStat).slice(0, 220) + " ent " + (e ? e.GetClassName() + " " + e.GetEntityName() : e) + " slot " + p.slot + " copy " + hqCopy(p.slot));
    log("scene hud on: " + on.slice(0, 60).join(" ")); if (w[1] && e) { try { e.SetHasClassForPlayer(p.slot, w[1], w[2], w[3] !== "off"); log("scene hud set " + w[1] + "." + w[2]); } catch (x) { log("scene hud threw " + x); } }
  }
  let tor = "-"; try { tor = JSON.stringify(p.torch ? { lit: p.torch.lit, gone: p.torch.gone, w: !!p.torch.w } : null) + " in hand " + laInHand(pawn); } catch (e) {}
  log("scene now: " + v.id + " " + v.state + " " + v.hp + "/" + v.hpMax + " burn " + v.data.burn + " wreck " + (v.state === "wreck" ? (TNOW - v.timers.wreckAt).toFixed(1) : "-") + " torch " + tor + " at " + [v.pose.pos.x, v.pose.pos.y, v.pose.pos.z].map(Math.round).join(","));
}
mod({ name: "scene", order: 98, tick() { if (scHp > 0) for (const v of tkAll) if (vehAlive(v)) v.hp = Math.round(v.hpMax * scHp); } });      // the pad would heal it
Console.RegisterCheatCommand("cfs", (args) => { try { scDo(String(args || "").replace(/^\s*cfs\s+/, "").trim().toLowerCase().split(/\s+/)); } catch (e) { logErr("scene", e); } });
