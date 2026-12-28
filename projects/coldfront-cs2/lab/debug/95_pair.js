// ------------------------------------------------------------------ 95_pair: only in a test build, after 96_scene: puts two people into one situation; the second one is a bot. AI-generated (Claude)
//   cfp hp | ride <my seat> | seat <own|foe> <n> <bot|me> | put <tank|bike> <own|foe> <n> x y yaw | shell <own|foe> <deg: side of the target that is hit> | rounds <n> shots at my bike | gun <mg damage on my bike>
//   cfp bikebots own|foe <n> | bikehull <share> | bikeboom | gunship own|foe | gsdown | flagset A own|foe | men own|foe <n> <flag> | ram <u/s>: the foe tank drives into my bike | kill | killbot | flag <id> | goto <flag id> | aa | rack | gunship | board | end | tickets <n> | toast <words> | streak
const cpBot = (foe) => { const me = scMe(); return [...players.values()].find((q) => q.bot && onSide(q) && (q.team !== me.team) === foe && isAlive(pawnOf(q.slot)) && !q.seat); };
const cpVeh = (k, foe, n) => { const me = scMe(), L = (k === "bike" ? bkAll : tkAll).filter((v) => (v.team !== me.team) === foe); const v = L[n || 0]; if (v && v.state === "none") vehRespawn(v, true); return v; };
function cpPut(v, x, y, yaw) {
  const z = tkGround([x, y, 0]);
  if (v.kind === "tank") { v.pose.pos = v3(x, y, z); taApply.reset(v, { x, y, z, yaw }); tkPose(v, 1); v.boxAt = -1; }
  else { const S = v.data.S; Object.assign(S, { x, y, z, yaw, v: 0, air: false }); v.data.still = 0; bkPose(v, 1 / 64); bkDraw(v, true); v.boxAt = -1; }
}
function cpHp(why) {
  const L = [...tkAll, ...bkAll].filter((v) => v.state !== "none" && v.state !== "ready").map((v) => v.id + " " + v.state + " " + Math.round(v.hp) + "/" + v.hpMax + " [" + v.seats.map((s) => (s.slot < 0 ? "-" : s.slot + (players.get(s.slot).bot ? "b" : "me"))).join(",") + "] at " + [v.pose.pos.x, v.pose.pos.y, v.pose.pos.z].map(Math.round).join(","));
  const men = [...players.values()].filter((p) => onSide(p) && (!p.bot || p.seat || !p.deployed)).map((p) => { const b = pawnOf(p.slot); let h = 0; try { h = b.GetHealth(); } catch (e) {} return p.slot + (p.bot ? "b" : "ME") + sideOf(p.team) + (p.deployed ? "" : "(brief)") + (isAlive(b) ? " " + h : " dead") + (p.seat && p.seat.v ? " in " + p.seat.v.id + "." + p.seat.i : p.seat ? " at a gun" : ""); });
  log("pair " + why + " | " + L.join(" | ")); log("pair men " + men.join(", ") + " | tickets " + game.tickets[T] + "/" + game.tickets[CT] + " flags " + flags.map((f) => f.id + f.owner).join(" ") + " phase " + game.phase);
}
/** @type {any} */ let cpPose = null; let cpPoseYaw = 0;
function cpDo(w) {
  const p = scMe(); if (!p) return log("pair: nobody"); const pawn = pawnOf(p.slot), foe = w[1] === "foe";
  const seatIn = (q, v, i) => { const b = pawnOf(q.slot); if (!q.deployed) deploy(q, b); return vehEnter(q, b, v, i); };
  if (w[0] === "ride") { const v = cpVeh("bike", false, 0), i = +w[1] || 0, b = cpBot(false); if (p.seat) vehLeave(p, pawn, "key"); log("pair ride me " + seatIn(p, v, i) + " bot " + (b ? seatIn(b, v, 1 - i) : "none")); }
  else if (w[0] === "seat") { const v = cpVeh("tank", foe, 0), i = +w[2] || 0, q = w[3] === "me" ? p : cpBot(foe); log("pair seat " + (q && v ? v.id + " " + seatIn(q, v, i) : "nobody or no tank")); }
  else if (w[0] === "put") { const v = cpVeh(w[1], w[2] === "foe", +w[3]); cpPut(v, +w[4], +w[5], +w[6]); log("pair put " + v.id); }
  else if (w[0] === "shell") {      // one real tank round from the other tank's crew, 350 u away, level at the hull's middle
    const v = cpVeh("tank", foe, 0), s = cpVeh("tank", !foe, 0), a = (v.pose.ang.yaw + +w[2]) * D2R, c = v.pose.pos, m = s.seats[0].slot, from = v3(c.x + Math.cos(a) * 350, c.y + Math.sin(a) * 350, c.z + 45), h0 = v.hp;
    pjFire({ kind: "shell", pos: from, dir: vnorm(v3(c.x - from.x, c.y - from.y, 0)), by: m, team: s.team, owner: s, show: from, tag: { from, base: false } }); cpLate.push({ at: TNOW + .6, f: () => log("pair shell on " + v.id + " side " + w[2] + ": " + h0 + " -> " + Math.round(v.hp) + " " + v.state) });
  }
  else if (w[0] === "gun") { const v = p.seat && p.seat.v, b = cpBot(true); if (v && b) { const h0 = v.hp, c = v.pose.pos; log("pair gun " + bkShot(v, "body", v3(c.x, c.y, c.z + 25), +w[1], b.slot, "bullet", "weapon_ak47") + " " + h0 + " -> " + v.hp); } }
  else if (w[0] === "ram") { const t = cpVeh("tank", true, 0), v = p.seat && p.seat.v; if (v) { const c = v.pose.pos, y = v.data.S.yaw + 90, a = y * D2R; cpPut(t, c.x - Math.cos(a) * 420, c.y - Math.sin(a) * 420, y); const b = cpBot(true); if (b && t.seats[0].slot < 0) seatIn(b, t, 0); cpRam = { t, till: TNOW + 5, v: +w[1] || 260 }; } }
  else if (w[0] === "kill") scriptKill(pawn, undefined, "trial");
  else if (w[0] === "killmate") { const v = p.seat && p.seat.v, s = v && v.seats.find((x) => x.slot >= 0 && x.slot !== p.slot); if (s) scriptKill(pawnOf(s.slot), undefined, "trial"); }
  else if (w[0] === "goto") { const f = flagById(w[1].toLowerCase()); pawn.Teleport({ position: vadd(f.pos, v3(1, 0, 0), 50) }); }
  else if (w[0] === "aa") { const m = mounts.find((x) => x.slot < 0 && (x.team === undefined || x.team === p.team)) || mounts[0]; pawn.Teleport({ position: vadd(mountStand(m), v3(0, 0, 1), 4) }); log("pair aa " + mountTake(p, pawn, m)); }
  else if (w[0] === "launcher") { log("pair launcher " + !!laGive(p, pawn, w[1] || "at", "class", 2)); }
  else if (w[0] === "tickets") { game.tickets[T] = game.tickets[CT] = +w[1]; }
  else if (w[0] === "end") { loseTicket(otherTeam(p.team), 9999); }
  else if (w[0] === "toast") toast(p, w.slice(1).join(" "), 4);
  else if (w[0] === "bikebots") { const v = cpVeh("bike", foe, +w[2] || 0), a = cpBot(foe); if (!a || !v) return log("pair bikebots: none"); const ra = seatIn(a, v, 0), b = cpBot(foe); log("pair bikebots " + v.id + " " + ra + " " + (b ? seatIn(b, v, 1) : "no second")); }
  else if (w[0] === "bikehull") { const v = p.seat && p.seat.v; if (v) v.hp = Math.round(v.hpMax * +w[1]); }
  else if (w[0] === "bikeboom") { const v = p.seat && p.seat.v, b = cpBot(true); if (v) vehDamage(v, 9999, b ? b.slot : -1, "tankshell"); }
  else if (w[0] === "gunship") { log("pair gunship " + (foe ? gsCall(otherTeam(p.team), cpBot(true)) : gsCall(p.team, p))); }
  else if (w[0] === "gsdown") { const b = cpBot(true); log("pair gsdown " + gsDamage(1e6, foe ? p.slot : b ? b.slot : -1, "missile")); }
  else if (w[0] === "flagset") { const f = flagById(w[1].toLowerCase()); captureFlag(f, w[2] === "foe" ? otherTeam(p.team) : p.team); }
  else if (w[0] === "men") { let n = 0; for (const q of players.values()) if (q.bot && q.team === (w[1] === "foe" ? otherTeam(p.team) : p.team) && !q.seat && n < +w[2]) { const b = pawnOf(q.slot); if (!q.deployed) deploy(q, b); const f = flagById(w[3].toLowerCase()); b.Teleport({ position: v3(f.pos.x + (n % 4) * 45 - 60, f.pos.y + Math.floor(n / 4) * 45 - 40, f.pos.z + 40) }); n++; } }
  else if (w[0] === "pose") {      // cfp pose <own|foe|none> <class> x y <yaw he looks to>: one man of that class with his gun, for a portrait; the one before goes home
    if (cpPose) { const b = pawnOf(cpPose.slot); if (b && isAlive(b)) deploy(cpPose, b); cpPose = null; } if (w[1] === "none") return;
    const q = cpBot(foe), b = q && pawnOf(q.slot); if (!q) return log("pair pose: no bot"); for (const r of players.values()) if (r !== q && r.bot && r.team === q.team) { if (r.cls === w[2]) r.cls = "rifleman"; if (r.clsNext === w[2]) r.clsNext = ""; } q.cls = w[2]; q.clsNext = ""; q.skinDone = false; deploy(q, b); cpPose = q; const x = +w[3], y = +w[4];
    const go = () => { try { b.Teleport({ position: v3(x, y, tkGround([x, y, 0]) + 2), angles: { pitch: 0, yaw: +w[5], roll: 0 }, velocity: v3(0, 0, 0) }); b.SetEyeAngles({ pitch: 0, yaw: +w[5], roll: 0 }); } catch (e) {} };
    go(); cpLate.push({ at: TNOW + 1, f: go }); cpPoseYaw = +w[5]; if (w[6]) cpLate.push({ at: TNOW + .5, f: () => { try { const g = b.FindWeaponBySlot(CSGearSlot.PISTOL); if (g) b.SwitchToWeapon(g); } catch (e) {} } }); log("pair pose " + q.slot + " " + q.cls + " " + q.kit);
  }
  else if (w[0] === "brief") { p.deployAt = TNOW + 60; p.deployed = false; toLobby(p, pawn); if (w[1]) { p.cls = w[1]; p.kit = classKit(p); } }      // the class card again, in the waiting room
  else if (w[0] === "wound") pawn.SetHealth(Math.max(1, +w[1] | 0));
  else if (w[0] === "boxkey") { crateKey(p, pawn, rosterAt[p.slot]); log("pair box " + crates.map((c) => c.kind + " " + c.k + " " + !!c.ent).join(", ")); }
  else if (w[0] === "peace") { tkAiDrive = () => ({ fwd: 0, turn: 0, slow: false }); for (const v of tkAll) v.data.ai = null; }
  else if (w[0] === "paint") { const v = cpVeh("tank", foe, +w[2]); v.data.paint = w[3]; tpShow(v); }
  else if (w[0] === "cam") {      // cfp cam <part it follows> <0|1 kept out of walls> <u back> <u over the ground>: which of them shows the bike?
    const v = p.seat && p.seat.v, c = p.cam; if (v && c) { c.SetFollowConfig({ followEntity: v.ent[w[1]], followOffset: v3(0, 0, +w[4] || 58), cameraOffset: v3(-(+w[3] || 130), 0, 16), clipCameraOffset: w[2] === "1", cameraOffsetReturnStrength: 0.15 }); const o = c.GetAbsOrigin(); log("pair cam at " + [o.x, o.y, o.z].map(Math.round).join(",") + " bike at " + [v.pose.pos.x, v.pose.pos.y, v.pose.pos.z].map(Math.round).join(",")); }
  }
  else if (w[0] === "air") { const me = pawn.GetAbsOrigin(); for (const k of ["prop_dynamic", "prop_physics", "prop_dynamic_override", "func_brush", "func_shatterglass", "prop_physics_multiplayer"]) for (const e of Entities.FindByClass(k)) { const o = e.GetAbsOrigin(); if (o.z > 350 && o.z < 6000 && Math.hypot(o.x - me.x, o.y - me.y) < 5000) log("pair air " + k + " " + e.GetEntityName() + " " + (e.GetModelName ? e.GetModelName() : "") + " " + [o.x, o.y, o.z].map(Math.round).join(",")); } }
  else if (w[0] === "aaput") { const m = mounts[+w[1] || 0]; pawn.Teleport({ position: vadd(mountStand(m), v3(0, 0, 1), 4) }); }
  else if (w[0] === "base") { pawn.Teleport({ position: vadd(points.spawn[p.team][3].pos, v3(0, 0, 1), 4) }); }
  else if (w[0] === "feed") { feed("THE FEED SAYS THIS", "good"); feed("AND THIS", "bad"); }
  cpHp(w.join(" "));
}
/** @type {any} */ let cpRam = null; /** @type {any[]} */ const cpLate = [];
mod({ name: "pair", order: 97, tick(dt) {
  if (cpPose) try { const b = pawnOf(cpPose.slot); if (isAlive(b)) b.SetEyeAngles({ pitch: 0, yaw: cpPoseYaw, roll: 0 }); } catch (e) {}
  for (let i = cpLate.length - 1; i >= 0; i--) if (TNOW >= cpLate[i].at) cpLate.splice(i, 1)[0].f();
  if (cpRam) { cpRam.t.data.S.v = cpRam.v; cpRam.t.data.still = 0; if (TNOW > cpRam.till) { cpRam = null; cpHp("ram over"); } }
} });
Console.RegisterCheatCommand("cfp", (args) => { try { cpDo(String(args || "").replace(/^\s*cfp\s+/, "").trim().split(/\s+/)); } catch (e) { logErr("pair", e); } });
