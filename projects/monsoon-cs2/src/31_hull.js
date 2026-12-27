// ------------------------------------------------------------------ 31_hull: clear of the helicopter on the way out of a seat (CONFIG.HELI.OUT, HELI_MODELS.*.HULL)
// Playtest 14: a gunner who pressed E in a flying Mi-8 stayed stuck in it. leaveHeli put everybody who left in the air ROPE_DROP (60 u) under his seat,
// and the hull is solid down to 60 to 70 u under the seats: 50 u inside it, for the rope, the jump and the parachute alike. Now he goes as far down as it takes.
// Is a man (32 x 32 x 72, feet at pos) inside this airframe's hull? shrink: how deep it takes. Asked with 45 points of his box, in the nose frame
function inHull(h, pos, shrink) {
  const L = h && h.M && h.M.HULL; if (!L || !pos) return false;
  const o = heliOrigin(h), s = shrink || 0;
  if (Math.abs(pos.x - o.x) > 560 || Math.abs(pos.y - o.y) > 560 || Math.abs(pos.z - o.z) > 420) return false;
  for (let k = 0; k <= 4; k++) for (let i = -16; i <= 16; i += 16) for (let j = -16; j <= 16; j += 16) {
    const q = toLocal(o, h.B, v3(pos.x + i, pos.y + j, pos.z + k * 18));
    for (const b of L) if (q[0] > b[0] + s && q[0] < b[3] - s && q[1] > b[1] + s && q[1] < b[4] - s && q[2] > b[2] + s && q[2] < b[5] - s) return true;
  }
  return false;
}
// the first place straight under sp that is clear of the hull (with GAP u to spare)
function underHull(h, sp) {
  let z = sp.z - CONFIG.HELI.ROPE_DROP;
  for (let k = 0; k < 60 && inHull(h, v3(sp.x, sp.y, z)); k++) z -= 5;
  return v3(sp.x, sp.y, z - CONFIG.HELI.OUT.GAP);
}
// beside the helicopter, on the ground: his own door, else the other doors, else the same on the other side: the first where he fits (no wall between, no
// drop, inside the area on foot) and nobody stands; with none of them his own door, as before
function doorSpot(p, pawn, h, idx) {
  const own = h.M.EXIT[idx] || [0, 160, 0], list = [own, ...h.M.EXIT.filter((e) => e !== own), ...h.M.EXIT.map((e) => [e[0], -e[1], e[2]])], from = v3(h.pos.x, h.pos.y, h.pos.z + 100);
  const at = (e) => { const o = local(h.pos, h.B, e); return v3(o.x, o.y, groundZ(o.x, o.y, h.pos.z + 120)); };
  for (const e of list) {
    const g = at(e); let z = null;
    if (Math.abs(g.z - h.pos.z) > (h.landed ? 0 : h.alt) + 130 || inHull(h, g, 2)) continue;
    try { const t = Instance.TraceLine({ start: from, end: v3(g.x, g.y, g.z + 50), ignoreEntity: hitIgnore, ignorePlayers: true }); if (t && t.didHit) continue; z = standZ(pawn, g, g.x, g.y); } catch (err) { continue; }
    if (z === null) continue;
    if (e !== own) stats.otherDoor = (stats.otherDoor || 0) + 1;
    return exitTo(p, pawn, v3(g.x, g.y, z));
  }
  stats.noDoor = (stats.noDoor || 0) + 1;
  return exitTo(p, pawn, at(own));
}
// he left a seat alive: watched for OUT.FOR s (tickOut, 90_main thinkPlayer)
function watchOut(p, h, idx) { p.outH = { h, idx, at: TNOW, n: 0, tries: 0 }; }
function tickOut(p, pawn, pos) {
  const O = CONFIG.HELI.OUT, W = p.outH, h = W.h;
  if (p.heli || p.mount >= 0 || !h.ent || h.state === "dead" || (TNOW - W.at > O.FOR && !W.n) || W.tries > 8) { p.outH = null; return false; }
  if ((tickNo + p.slot) % O.EVERY !== 0) return false;
  // left without legs by somebody else's hand (an admin's noclip given and taken back while he sat); noclip itself: he flies where he likes
  let mt; try { mt = pawn.GetMoveType(); } catch (e) {}
  if (mt === CSMoveType.NOCLIP) { W.n = 0; return false; }
  if (mt === CSMoveType.NONE) { try { pawn.SetMoveType(CSMoveType.WALK); } catch (e) {} p.moveNone = false; stats.outFrozen = (stats.outFrozen || 0) + 1; }
  if (!inHull(h, pos, O.IN)) { W.n = 0; return false; }
  if (++W.n < 2) return false;
  W.n = 0; W.tries++; W.at = TNOW; stats.hullFreed = (stats.hullFreed || 0) + 1;
  if (stats.hullFreed <= 5) log("out of the hull: " + nameOf(p.slot) + " was inside the " + h.M.label + " " + h.tag + (h.landed ? " on the ground" : " at " + Math.round(h.alt) + " u"));
  outOfHull(p, pawn, h, W.idx);
  return true;
}
function outOfHull(p, pawn, h, idx) {
  const H = CONFIG.HELI;
  if (p.chute) chuteEnd(p, false);
  p.ropeUntil = 0;
  if (h.landed || h.alt < CONFIG.CHUTE.MIN_ALT) { const at = doorSpot(p, pawn, h, idx); try { pawn.Teleport({ position: v3(at.x, at.y, at.z + 4), velocity: v3(0, 0, 0) }); } catch (e) {} return; }
  chuteJump(p, pawn, h, underHull(h, seatPos(h, h.seats[idx] ? idx : 0)));
}
// may the man in seat idx leave in the air, and what is it? "chute", "rope", "door" (landed, or so low that he steps out), "hop" (a harmless jump), "" (he stays)
function wayOut(h, idx) {
  const H = CONFIG.HELI;
  if (h.landed || h.alt < H.BOARD_ALT) return "door";
  if (h.state !== "crashing" && h.alt < H.ROPE_ALT && h.speed < H.ROPE_SPEED) return "rope";
  if (chuteFor(h, idx, "use")) return "chute";
  return h.alt < CONFIG.CHUTE.MIN_ALT ? "hop" : "";
}
// the line under the crosshair for a man in a seat: only what E does up there (the ground's "E  OUT" is on the instruments' own line)
function seatPrompt(p) {
  const h = p.heli; if (!h || h.state === "dead") return "";
  const s = h.seats[p.seat], w = !s || h.landed || (s.kind === "pilot" && !CONFIG.CHUTE.PILOT) ? "" : wayOut(h, p.seat);
  return w === "chute" ? "E  BAIL OUT (PARACHUTE)" : w === "rope" && s.kind !== "pilot" ? "E  FAST-ROPE" : "";
}
