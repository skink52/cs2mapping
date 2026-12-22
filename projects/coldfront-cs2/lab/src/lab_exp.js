// lab_exp.js: the experiments E1-E10 and G6 (CONTRACT.md section 4.5, changed by section 12). Each is a generator: one yield = one tick.
// A control comes first; when a control or the set-up fails the answer is INVALID, never FAIL. A result that was expected to fail is XFAIL.
// AI-generated (Claude) for skink52. Simulated only: nothing here has been seen in CS2.
const LabExp = (() => {
  const ORDER = ["e4", "e2", "e3", "e5", "e6", "e10", "e1", "g6", "e5 restart"];   // the round restart comes last: by then every result is in the log
  const FORMS = ["excl", "exclmove", "pair", "solidpush", "nocol"];              // the order of preference. solid (no push) and mixed (Valve's monument) are references
  const BOTS = 20;
  let cur = null, queue = [], auto = null;
  let rows = [];                                                               // {exp, subject, status, kv}
  const pt = (n) => { const p = YARD.points[n]; return labV(p[0], p[1], p[2] || 0); };
  const up = (p, z) => labV(p.x, p.y, p.z + z);
  let seed = 7; const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
  const row = (exp, subject, status, kv) => { rows = rows.filter((r) => !(r.exp === exp && r.subject === subject)); rows.push({ exp, subject, status, kv }); };
  const find = (exp, subject) => rows.find((r) => r.exp === exp && r.subject === subject);
  const xfail = (st) => (st === "FAIL" ? "XFAIL" : st);                          // this one is there to fail

  // ---------------------------------------------------------------- small tools for the generators
  function* wait(s, each) { const t = labNow() + s; while (labNow() < t - 1e-6) { yield; if (each) each(); } }
  const skip = new Map();                                                      // slot -> why: bots the control found no good
  const bots = () => labPlayers().filter((p) => p.bot && !Seats.isCrew(p.slot) && !skip.has(p.slot));
  function* readyBots() {                                                      // everyone alive, whole and on his feet
    let n = 0;
    for (const p of labPlayers(true)) if (p.bot && !p.alive) { try { p.pawn.Reset(); n++; } catch (e) {} }
    if (n) yield* wait(0.2);
    for (const p of labPlayers()) if (p.bot && !Seats.isCrew(p.slot)) { try { p.pawn.SetMoveType(CSMoveType.WALK); p.pawn.SetHealth(100); } catch (e) {} }
  }
  const put = (slot, pos, yaw) => labPlace(slot, pos, yaw);
  function drift(slot, vx, vy) { const p = labPlayer(slot); if (p) { try { p.pawn.Move({ velocity: labV(vx, vy, p.vel.z) }); } catch (e) {} } }
  /** each of [{slot, x, y}] is given 200 u/s that way for 0.5 s. Returns the distances walked */
  function* walk(list, each) {
    const from = list.map((q) => { const p = labPlayer(q.slot); return p ? up(p.pos, 0) : null; });
    yield* wait(0.5, () => { for (const q of list) drift(q.slot, q.x * 200, q.y * 200); if (each) each(); });
    return list.map((q, i) => { const p = labPlayer(q.slot), a = from[i]; return p && a ? Math.hypot(p.pos.x - a.x, p.pos.y - a.y) : 0; });
  }
  /** only these bots keep their guns: whoever else wakes up in a live-fire phase must not shoot */
  function disarm(keep) { for (const p of labPlayers()) if (p.bot && labAlive(p.pawn) && !keep.includes(p.slot) && !Seats.isCrew(p.slot)) { try { p.pawn.DestroyWeapons(); } catch (e) {} } }
  let botsOk = 0;                                                              // when the control last passed; tidy() clears it
  /** can the bots be measured with: do they stand still by themselves and walk where the lab's velocity sends them? 90 % (or 12) are enough, the others are left out */
  function* control(exp) {
    if (botsOk && labNow() - botsOk < 300 && botsOk <= labNow()) return true;
    if (auto && auto.noBots) { labResult(exp, "control_bots", { reason: "failed_before" }, "INVALID"); return false; }
    const was = labHoldMode();
    for (const mode of [was, was === "stop" ? "zombie" : "stop"]) for (let go = 1; go <= 2; go++) {
      labHoldMode(mode); labFreeze(); skip.clear(); yield* readyBots();
      const B = bots(); if (!B.length) { yield* wait(2); continue; }
      B.forEach((p, i) => put(p.slot, labV(2400 + 72 * (i % 5), 2620 + 72 * Math.floor(i / 5), 2), 90)); yield* wait(0.5);
      const at = B.map((p) => { const q = labPlayer(p.slot); return q ? up(q.pos, 0) : null; }); yield* wait(0.5);
      const own = B.map((p, i) => { const q = labPlayer(p.slot), a = at[i]; return q && a ? Math.hypot(q.pos.x - a.x, q.pos.y - a.y) : 999; });
      const d = yield* walk(B.map((p) => ({ slot: p.slot, x: 0, y: 1 }))), bad = B.map((p, i) => ({ slot: p.slot, own: own[i], d: d[i] })).filter((q) => q.own >= 5 || q.d <= 20);
      const good = B.length - bad.length, fine = good >= 0.9 * B.length || good >= 12;
      labResult(exp, "control_bots", { mode, go, good, of: B.length, still: own.filter((x) => x < 5).length, moved: d.filter((x) => x > 20).length }, fine ? "PASS" : "INFO");
      if (bad.length) labLog((fine ? "left out: " : "no good: ") + bad.slice(0, 5).map((q) => "bot " + q.slot + " drifts " + labRound(q.own) + " walks " + labRound(q.d)).join(", ") + (bad.length > 5 ? " and " + (bad.length - 5) + " more" : ""));
      if (fine) { for (const q of bad) skip.set(q.slot, "control"); labParkBots(); botsOk = labNow(); return true; }
      yield* wait(2);
    }
    labHoldMode(was); if (auto) auto.noBots = true;
    labResult(exp, "control_bots", { bots: labPlayers().filter((p) => p.bot).length }, "INVALID"); return false;
  }
  function start(tank, pos, yaw) { tank.ctl = null; tank.noCrush = true; labPut(tank, pos, yaw); }
  const steady = (tank, speed) => ({ throttle: speed / (speed < 0 ? tank.cfg.vmaxRev : tank.cfg.vmaxRoad), steer: 0, brake: false, slow: false, aimPoint: null });
  const STOP = { throttle: 0, steer: 0, brake: true, slow: false, aimPoint: null };
  const heading = (q) => Math.atan2(q[1][1] - q[0][1], q[1][0] - q[0][0]) * 180 / Math.PI;
  function tour(tank, name, speed, loop) {
    const path = TankCore.makePath(YARD.tours[name]), opt = { speed, loop: loop || "once", arrive: name === "sbend" ? 12 : 40, pivotOver: 12 };
    tank.path = path;
    tank.ctl = (t, dt) => TankCore.autopilot(t, path, opt, dt);
    return path;
  }
  function atTour(tank, name) { const q = YARD.tours[name]; start(tank, labV(q[0][0], q[0][1], 0), heading(q)); }

  // ---------------------------------------------------------------- a player against a hull, where the ENGINE has both now
  const local = (tank, p) => TankCore.toLocal(tank.real.pos, tank.real.basis, p.pos);
  /** how far his box is inside the hull; negative = the gap to it. grow = extra around the hull */
  function depth(tank, p, grow) {
    const g = grow || 0, H = tank.cfg.hull, q = local(tank, p), a = (tank.real.angles.yaw || 0) * Math.PI / 180, e = 16 * (Math.abs(Math.cos(a)) + Math.abs(Math.sin(a))) + g;
    return Math.min(q.x + e - H.x0, H.x1 - q.x + e, q.y + e + H.y, H.y - q.y + e, q.z + 72 - H.z0, H.z1 - 6 - q.z);
  }
  const aboveDeck = (tank, p) => { const H = tank.cfg.hull, q = local(tank, p); return q.z >= H.z1 - 8 && q.z < H.z1 + 40 && q.x > H.x0 - 16 && q.x < H.x1 + 16 && Math.abs(q.y) < H.y + 16; };
  const fresh = (slot, z) => ({ slot, z0: z, i: 0, inT: 0, onT: 0, dragT: 0, touch: false, stuck: false, embed: 0, jump: 0, setdown: 0, step: 0, moved: 0, from: null, launched: false, lost: false, met: false, dragged: false, thru: false, ondeck: false, wallward: false, last: null, rel: null, set: null, a: 0, until: 0 });
  function watch(tank, b) {
    const p = labPlayer(b.slot); if (!p) { b.lost = true; return; }
    if (b.last) { const j = labDist(p.pos, b.last), at = lab.setDown.get(b.slot); if (at !== undefined && labNow() - at < 3.5 / 64 && labNow() >= at) b.setdown = Math.max(b.setdown, j); else b.jump = Math.max(b.jump, j); } b.last = p.pos;
    if (!b.from) { b.from = p.pos; lab.step.delete(b.slot); } b.step = Math.max(b.step, lab.step.get(b.slot) || 0); if (tank.v || tank.w) b.moved = Math.max(b.moved, Math.hypot(p.pos.x - b.from.x, p.pos.y - b.from.y));
    if (!tank.real) return;
    const d = Math.max(0, depth(tank, p)), v = Math.abs(tank.v || 0);
    if (depth(tank, p, 8) > 0) b.met = true;
    // `touch` is the contract's plain reading of stuck (inside at all for over 0.5 s); `stuck` allows 4 u + one tick of travel, because the solver's
    // box is up to 2 u larger than the model's real hull and a man pushed along is a tick behind. Both are printed: touch > stuck = look at it
    if (d > 1) { b.embed = Math.max(b.embed, d); b.onT += labDt(); if (b.onT > 0.5) b.touch = true; } else b.onT = 0;
    if (d > 4 + v / 64) { b.inT += labDt(); if (b.inT > 0.5) b.stuck = true; } else b.inT = 0;
    // carried along: he keeps his place on the hull for 1.5 s while it drives, and the face he is at does not even move toward him (a bow pushes, a flank pushes in a turn: that is what hulls do)
    const q = local(tank, p), H = tank.cfg.hull, end = Math.max(q.x - H.x1, H.x0 - q.x) > Math.abs(q.y) - H.y, toward = end ? Math.sign(q.x) * (tank.v || 0) : Math.sign(q.y) * (tank.w || 0) * Math.PI / 180 * q.x, still = !!b.rel && Math.hypot(q.x - b.rel.x, q.y - b.rel.y) < 0.6; b.rel = q;
    if (still && toward < 5 && v > 50 && depth(tank, p, 6) > 0 && !aboveDeck(tank, p)) { b.dragT += labDt(); if (b.dragT > 1.5) b.dragged = true; } else b.dragT = 0;
    if (Math.hypot(p.vel.x, p.vel.y, p.vel.z) > 600 || p.pos.z - b.z0 > 100) b.launched = true;
  }
  /** afterwards: can he walk away from the hull? Two directions, because another man may stand in the first */
  function* leaves(list, tankOf, each) {
    const away = (b, side) => {
      const t = tankOf(b), p = labPlayer(b.slot); if (!p || !t.real) return null;
      const q = local(t, p), H = t.cfg.hull, a = t.yaw * Math.PI / 180, sx = Math.sign(q.x) || 1, sy = Math.sign(q.y) || 1;
      let dx = sx, dy = 0; if (b.wallward || Math.abs(q.y) / H.y > Math.abs(q.x) / H.x1) { dx = 0; dy = sy; }
      if (side) { if (dx) { dx = 0; dy = sy; } else { dx = b.wallward ? -sx : sx; dy = 0; } }
      return { slot: b.slot, x: dx * Math.cos(a) - dy * Math.sin(a), y: dx * Math.sin(a) + dy * Math.cos(a), b };
    };
    let left = list;
    for (const side of [false, true]) {
      const L = left.map((b) => away(b, side)).filter((q) => !!q), d = yield* walk(L, each);
      left = L.filter((q, i) => d[i] <= 20).map((q) => q.b); if (!left.length) return;
    }
    for (const b of left) b.stuck = true;
  }

  // ---------------------------------------------------------------- E2: does the form do what its keyvalue promises?
  // what a form has to show on a parked tank: [does a bot walk into it, does a bullet stop at it]
  const PROMISE = { solid: [0, 1], solidpush: [0, 1], excl: [1, 1], exclmove: [1, 1], pair: [1, 1], nocol: [1, 0], phys: [0, 1] };
  /** one second for all forms at once: a hull trace and a bullet through the side, then a bot walks in while the push is off. -> {form: {shown, ...}} */
  function* identity(pads) {
    const out = {}, B = bots(), S = pads.map((id, i) => ({ id, form: YARD.tanks[id].form, tank: labTank(id), man: B[i] ? B[i].slot : -1, was: true, solid: false, bullet: false, deep: 0, seen: 0 })).filter((s) => s.man >= 0);
    labProgress("E2 what each hull stops");
    for (const s of S) { labHome(s.tank); s.was = s.tank.pushOn; s.tank.pushOn = false; put(s.man, labV(s.tank.pos.x, s.tank.pos.y + s.tank.cfg.hull.y + 40, 2), 270); }
    yield* wait(0.4);
    for (const s of S) {
      const p = labPlayer(s.man), o = s.tank.pos, y = s.tank.cfg.hull.y + 70; if (!p) continue;
      const mine = (h) => { const q = labPart(h); return !!q && q.tank === s.tank; };
      try { const r = Instance.TracePlayer({ start: labV(o.x, o.y + y, 2), end: labV(o.x, o.y - y, 2), player: p.pawn }); s.solid = (r.didHit || r.startedInSolid) && mine(r.hitEntity); } catch (e) { labErr("TracePlayer", e); }
      s.bullet = shot(labV(o.x, o.y + y, 56), labV(o.x, o.y - y, 56), p.pawn).some((h) => mine(h.hitEntity));
    }
    yield* wait(0.6, () => { for (const s of S) { drift(s.man, 0, -200); const p = labPlayer(s.man); if (p && s.tank.real) { s.deep = Math.max(s.deep, depth(s.tank, p)); s.seen++; } } });
    for (const s of S) {
      s.tank.pushOn = s.was; const enters = s.deep > 8, want = PROMISE[s.form], shown = !want || (s.seen > 20 && enters === !!want[0]);
      const kv = { player_solid: s.solid ? 1 : 0, bullet_solid: s.bullet ? 1 : 0, enters: enters ? 1 : 0, embed: s.deep, reason: undefined }; out[s.form] = { shown };
      if (!shown) kv.reason = want[0] ? "same_as_solid" : "not_solid";
      labResult("E2", "probe_" + s.form, kv, !want ? "INFO" : shown ? "PASS" : "INVALID");
    }
    labParkBots(); return out;
  }

  // ---------------------------------------------------------------- E2: the cases. Positions are in the tank's own axes at the pad: the whole set is turned by the pass's heading
  const FOUR = [-72, -24, 24, 72], front = (v) => ({ at: FOUR.map((y) => [-64, y]), x: -256, speed: v, dist: 192, time: 192 / v + 0.4, thru: 1, vary: true });
  const CASES = {
    front60: front(60), front110: front(110), front200: front(200), front330: front(330),
    rear140: { at: FOUR.map((y) => [-184, y]), x: 0, speed: -140, dist: 1e9, time: 1.2, thru: -1, vary: true },
    pivot: { at: [[0, 85], [0, -85], [162, 0], [-162, 0]], x: 0, steer: 1, time: 4 },
    still: { at: "sides", x: 0, time: 1, turn: true },
    deck: { at: "deck", x: -200, speed: 200, dist: 1e9, time: 1, settle: 0.7, turn: true },
    wall: { at: [[380, -54], [380, -18], [380, 18], [380, 54]], x: 80, speed: 60, dist: 1e9, time: 4, wall: true },
  };
  // one line per pass: heading of the tank, how far it is off the men's middle, what the men do meanwhile
  const VARY = [[0, 0, ""], [30, 18, "toward"], [45, -26, ""], [73, 0, "across"], [0, 34, "toward"], [45, 12, "across"], [73, -20, "toward"], [30, 0, ""]];
  const JUMP = 60;                                                             // u in one tick, not counting the solver's own set-down beside the hull (printed as `setdown`)
  const KEYS = ["n", "stuck", "touch", "launched", "thru", "lost", "dragged", "ondeck"];
  const newSum = () => ({ n: 0, stuck: 0, touch: 0, embed: 0, jump: 0, setdown: 0, step: 0, moved: 0, launched: 0, thru: 0, lost: 0, dragged: 0, ondeck: 0, halts: 0, setups: 0 });
  const anyForm = (args) => args.find((a) => FORMS.includes(a) || a === "solid" || a === "phys" || a === "mixed");
  /** one pass of one case with some tanks, each with its own men (slots). Fills set.out = the watched men, set.deck = men on the deck before it drove. Returns the set-up's name */
  function* pass(cn, sets, v) {
    const C = CASES[cn], yaw = C.vary || C.turn ? v[0] : 0, off = C.vary ? v[1] : C.wall ? v[1] / 3 : 0, walkers = C.vary ? v[2] : "", dir = C.steer && v[1] > 0 ? -1 : 1;
    const a = yaw * Math.PI / 180, R = (x, y) => labV(x * Math.cos(a) - y * Math.sin(a), x * Math.sin(a) + y * Math.cos(a), 0);
    for (const s of sets) {
      const c = pt("pad_" + s.id), H = s.tank.cfg.hull, z = C.at === "deck" ? H.z1 + 8 : 2, q = R(C.x, off); s.from = labV(c.x + q.x, c.y + q.y, 0);
      const at = C.at === "sides" ? [[H.x1 + 78, 0], [H.x0 - 78, 0], [0, H.y + 78], [0, -H.y - 78]] : C.at === "deck" ? [[C.x - 110, 35], [C.x - 110, -35], [C.x + 95, 35], [C.x + 95, -35]] : C.at;
      start(s.tank, s.from, yaw); s.halt0 = s.tank.halts || 0;
      s.out = s.men.map((slot, i) => { const k = R(at[i][0], at[i][1]); put(slot, labV(c.x + k.x, c.y + k.y, z), labWrap(yaw + 180)); return Object.assign(fresh(slot, z), { i, wallward: !!C.wall, set: s }); });
    }
    const look = () => { for (const s of sets) for (const b of s.out) watch(s.tank, b); };
    yield* wait(0.05); yield* wait((C.settle || 0.3) - 0.05, look);             // watched from the start: whoever falls through the deck does it now
    for (const s of sets) {
      s.deck = s.out.filter((b) => { const p = labPlayer(b.slot); return !!p && !!s.tank.real && aboveDeck(s.tank, p); }).length;
      if (C.speed) { s.tank.ap.kick(s.tank, C.speed); s.tank.ctl = (t) => (Math.hypot(t.pos.x - s.from.x, t.pos.y - s.from.y) >= C.dist ? STOP : steady(t, C.speed)); }
      else if (C.steer) s.tank.ctl = () => ({ throttle: 0, steer: dir, brake: false, slow: false, aimPoint: null });
    }
    yield* wait(C.time, () => {
      look();
      for (const s of sets) for (const b of s.out) {
        let w = null;
        if (cn === "still") { const n = [[-1, 0], [1, 0], [0, -1], [0, 1]][b.i]; w = R(n[0] * 200, n[1] * 200); }
        else if (walkers) w = walkers === "toward" ? R(-120, 0) : R(0, b.i < 2 ? 120 : -120);
        if (w) drift(b.slot, w.x, w.y);
      }
    });
    if (C.wall) { for (const s of sets) s.tank.ctl = (t) => steady(t, -100); yield* wait(1.2, look); }     // back out again: is anybody left behind in the wall?
    for (const s of sets) s.tank.ctl = () => STOP;
    yield* wait(0.35, look);
    const all = [];
    for (const s of sets) for (const b of s.out) {
      const p = labPlayer(b.slot); if (!p || !s.tank.real) { b.lost = true; continue; }
      const q = local(s.tank, p), H = s.tank.cfg.hull; b.ondeck = aboveDeck(s.tank, p);
      if (C.thru && !walkers && Math.abs(q.y) < H.y && (C.thru > 0 ? q.x < H.x0 : q.x > H.x1)) b.thru = true;   // a man who walks by himself may have walked there
      all.push(b);
    }
    yield* leaves(all, (b) => b.set.tank, look);
    return [yaw, off, walkers, dir].join("/");
  }
  function* e2(args, slot) {
    if (args.includes("me")) { yield* e2me(args, slot); return; }
    const only = args.find((a) => CASES[a]), form = anyForm(args), short = args.includes("quick") || args.includes("one"), reps = args.includes("one") ? 1 : short ? 2 : 5, least = short ? 4 : 16;
    if (!(yield* control("E2"))) { row("E2", "all", "INVALID", { reason: "bots" }); return; }
    const pads = Object.keys(YARD.pads).filter((k) => labTank(k) && (!form || YARD.tanks[k].form === form));
    if (!pads.length) { row("E2", "all", "INVALID", { reason: "tanks" }); return; }
    const seen = yield* identity(pads), batches = [pads.filter((k) => k <= "P4"), pads.filter((k) => k > "P4")].filter((b) => b.length), cases = Object.keys(CASES).filter((c) => !only || c === only);
    const sum = {}, steps = batches.length * cases.length; let stepN = 0;
    for (const batch of batches) for (const cn of cases) {
      stepN++; labProgress("E2 " + stepN + "/" + steps + " " + cn);
      for (const id of batch) { const f = YARD.tanks[id].form; if (!sum[f]) sum[f] = {}; sum[f][cn] = newSum(); }
      const kinds = new Set(), deck = {};
      for (let rep = 0; rep < reps; rep++) {
        yield* readyBots();
        const B = bots(), per = Math.min(4, Math.floor(B.length / batch.length)); if (per < 1) { row("E2", "all", "INVALID", { reason: "bots", n: B.length }); return; }
        const sets = batch.map((id, k) => ({ id, tank: labTank(id), men: B.slice(k * per, k * per + per).map((p) => p.slot), from: null, out: [], deck: 0, halt0: 0 }));
        kinds.add(yield* pass(cn, sets, VARY[(rep + (short ? cases.indexOf(cn) : 0)) % VARY.length]));
        for (const s of sets) {
          const f = YARD.tanks[s.id].form, S = sum[f][cn]; S.halts += (s.tank.halts || 0) - s.halt0; deck[f] = (deck[f] || 0) + s.deck;
          for (const b of s.out) { S.n++; for (const k of KEYS) if (k !== "n" && b[k]) S[k]++; S.embed = Math.max(S.embed, b.embed); S.jump = Math.max(S.jump, b.jump); S.setdown = Math.max(S.setdown, b.setdown); S.step = Math.max(S.step, b.step); S.moved = Math.max(S.moved, b.moved); }
        }
      }
      for (const id of batch) {
        const f = YARD.tanks[id].form, S = sum[f][cn]; S.setups = kinds.size;
        // on the deck the engine may hold him or let him fall into the hull; both can be played with, so that is noted and only what comes of it is judged
        if (cn === "deck") S.deck = deck[f] >= S.n / 2 ? "stands" : "falls_through";
        const ok = !S.stuck && !S.launched && !S.thru && !S.lost && !S.dragged && S.jump <= JUMP && (S.embed <= 12 || cn === "deck");
        S.st = !ok ? "FAIL" : S.n < least ? "INVALID" : "PASS"; if (S.st === "INVALID") S.reason = "too_few";
        const kv = Object.assign({}, S, { st: undefined, provisional: short ? 1 : undefined });
        labResult("E2", f + "_" + cn, kv, f === "mixed" ? "INFO" : f === "solid" ? xfail(S.st) : S.st); labHome(labTank(id));
      }
      labParkBots();
    }
    const good = {};
    for (const f of Object.keys(sum)) {
      const T = Object.assign(newSum(), { ondeck: undefined, setups: undefined }), bad = [], few = [];
      for (const c of Object.keys(sum[f])) {
        const S = sum[f][c]; for (const k of KEYS) if (k !== "ondeck") T[k] += S[k]; T.halts += S.halts; T.embed = Math.max(T.embed, c === "deck" ? 0 : S.embed); T.jump = Math.max(T.jump, S.jump); T.setdown = Math.max(T.setdown, S.setdown); T.step = Math.max(T.step, S.step); T.moved = Math.max(T.moved, S.moved);
        if (S.st === "FAIL") bad.push(c); else if (S.st === "INVALID") few.push(c); if (S.deck) T.deck = S.deck;
      }
      const id = seen[f]; let st = bad.length ? "FAIL" : few.length ? "INVALID" : "PASS"; if (bad.length) T.bad = bad.join("+"); if (few.length) T.few = few.join("+");
      if (short) T.provisional = 1;
      for (const k of ["launched", "thru", "lost", "dragged", "halts"]) if (!T[k]) T[k] = undefined;                 // the line has 220 characters
      if (f === "mixed") { T.would = st; st = "INFO"; } else if (!id) { st = "INVALID"; T.reason = "no_probe"; }
      else if (!id.shown) { T.would = st; st = "INVALID"; T.reason = PROMISE[f][0] ? "same_as_solid" : "not_solid"; } else if (f === "solid") st = xfail(st);
      good[f] = st === "PASS"; row("E2", f, st, T);
    }
    if (!only && !form) {
      const best = FORMS.find((f) => good[f]), kv = best ? { form: best, arch: "A" } : good.phys ? { arch: "E" } : { arch: "none" }; if (short) kv.provisional = 1;
      labResult("E2", "VERDICT", kv, "INFO"); row("E2", "VERDICT", "INFO", kv);
    }
  }
  /** the form to go on with: named, else what E2 chose, else excl */
  const chosen = (args) => { const v = find("E2", "VERDICT"); return anyForm(args) || (v && v.kv.form) || "excl"; };
  const padOf = (form) => Object.keys(YARD.pads).find((k) => YARD.tanks[k].form === form);

  /** !e2 me [form]: the same tanks against the person who typed it, because a bot has no client prediction, no camera and no opinion */
  function* e2me(args, slot) {
    const form = chosen(args), id = padOf(form), tank = id ? labTank(id) : undefined, me = slot === undefined ? undefined : labPlayer(slot);
    if (!me || !tank) { labSay(me ? "no tank with form " + form : "!e2 me needs a player: type it in chat"); return; }
    const H = tank.cfg.hull, c = pt("pad_" + id), back = up(me.pos, 0), S = fresh(slot, 2);
    /** name, where he stands, where he looks, tank's start x, speed (0 = it turns), seconds
     *  @type {[string, number[], number, number, number, number][]} */
    const L = [["front, slow", [-64, 0], 180, -256, 60, 4], ["front, fast", [-64, 0], 180, -256, 330, 1.2], ["front corner, 200", [-64, 74], 180, -256, 200, 1.6], ["corner of a turning hull", [120, 100], 225, 0, 0, 4],
      ["its side, slow: walk into it", [60, 112], 270, -200, 60, 4.5], ["its side, fast: walk into it", [60, 112], 270, -256, 330, 1.2], ["rear", [-190, 0], 0, 0, -140, 1.6],
      ["between it and a wall", [380, 0], 180, 80, 60, 4], ["on the deck", [-310, 0], 0, -200, 200, 1.2]];
    labGod(true); row("E2", "feel", "HUMAN", { form, watch: "!e2_me" }); labSay("E2 feel, " + form + ": " + L.length + " passes, about 60 s. Does the view jerk, are you stuck, thrown, inside? !stop ends");
    yield* wait(3);
    for (let i = 0; i < L.length; i++) {
      const [name, at, eye, x, v, time] = L[i]; start(tank, labV(c.x + x, c.y, 0), 0); labSay((i + 1) + "/" + L.length + " " + name);
      put(slot, labV(c.x + at[0], c.y + at[1], name === "on the deck" ? H.z1 + 8 : 2), eye); const b = fresh(slot, 2), look = () => watch(tank, b);
      yield* wait(2.5, look); b.jump = 0;
      if (v) { tank.ap.kick(tank, v); tank.ctl = (t) => steady(t, v); } else tank.ctl = () => ({ throttle: 0, steer: 1, brake: false, slow: false, aimPoint: null });
      yield* wait(time, look); tank.ctl = () => STOP; yield* wait(1.5, look);
      labResult("E2", "feel_" + (i + 1), { form, pass: name, embed: b.embed, jump: b.jump, setdown: b.setdown, stuck: b.stuck, launched: b.launched }, "HUMAN");
      S.embed = Math.max(S.embed, b.embed); S.jump = Math.max(S.jump, b.jump); if (b.stuck) S.stuck = true; if (b.launched) S.launched = true;
      labHome(tank);
    }
    put(slot, up(back, 2)); labGod(false); row("E2", "feel", "HUMAN", { form, embed: S.embed, jump: S.jump, stuck: S.stuck, launched: S.launched });
    labSay("E2 feel done. Do it once more with 50 ms of delay, and write one line for each");
  }

  // ---------------------------------------------------------------- E3
  const RTANKS = ["P1", "P2", "P3", "P4", "P5", "P6", "P7", "P8"];
  /** n shooters of one side, n targets of the other: low behind the hull, so that a line to them crosses it; live = half of them in front of it, because bots only fire at what they see */
  function range(n, live) {
    const B = bots(), t = B.filter((p) => p.team === 2), c = B.filter((p) => p.team === 3); n = Math.min(n, t.length, c.length);
    const S = t.slice(0, n), K = c.slice(0, n), hold = (p) => { try { p.pawn.SetMoveType(CSMoveType.NONE); } catch (e) {} };
    S.forEach((p, i) => { put(p.slot, up(pt("shooter" + (i + 1)), 2), 0); if (live) hold(p); });
    K.forEach((p, i) => { put(p.slot, up(pt((live && i % 2 === 0 ? "lure" : "bait") + (i + 1)), 2), 180); hold(p); });
    return { S: S.map((p) => p.slot), K: K.map((p) => p.slot) };
  }
  function arm(slots) { disarm(slots); for (const s of slots) { const p = labPlayer(s); if (p) { try { if (!p.pawn.FindWeapon("weapon_ak47")) p.pawn.GiveNamedItem("weapon_ak47", true); } catch (e) {} } } }
  function grenade(pos) { try { const g = Instance.SpawnGrenadeProjectile({ type: CSGrenadeType.HE, position: pos }); if (g) g.Detonate(); } catch (e) { labErr("grenade", e); } }
  function shot(from, to, by) {
    const f = labNorm(labSub(to, from)); let r = [];
    try { r = Instance.TraceBullet({ start: from, end: labAdd(from, f, 2600), shooter: by, damage: 36, rangeModifier: 0.98, penetration: 2 }); } catch (e) { labErr("TraceBullet", e); }
    return r;
  }
  function* e3(args, slot) {
    if (args.includes("human")) { yield* e3human(args, slot); return; }
    const quick = args.includes("quick"), form = anyForm(args), least = quick ? 4 : 8;
    if (!(yield* control("E3"))) { row("E3", "all", "INVALID", { reason: "bots" }); return; }
    labFreeze(); yield* readyBots(); labGod(true);
    const R = range(4, false); yield* wait(0.4);
    const by = R.S.length ? labPlayer(R.S[0]) : null;
    if (!by) { labResult("E3", "control_range", { bots: bots().length }, "INVALID"); row("E3", "all", "INVALID", { reason: "bots" }); return; }
    const ctl = shot(labV(2240, -1900, 64), labV(3376, -1900, 150), by.pawn);      // no tank there: the backstop has to answer
    labResult("E3", "control_backstop", { hits: ctl.length }, ctl.length ? "PASS" : "INVALID");
    if (!ctl.length) { row("E3", "all", "INVALID", { reason: "TraceBullet" }); return; }
    for (const id of RTANKS) {
      const tank = labTank(id), f = YARD.tanks[id].form; if (!tank || (form && f !== form)) continue;
      const c = { hull: [0, 0], tur: [0, 0], mov: [0, 0], wrong: 0, none: 0, bait: 0 };
      labProgress("E3 " + f);
      let outs = 0; const conn = [];
      for (const k of ["hull", "turret"]) if (tank.ent[k]) for (const o of ["OnTakeDamage", "OnHealthChanged"]) conn.push(labConnect(tank.ent[k], o, () => { outs++; }));
      yield* readyBots(); range(4, false); start(tank, pt("range_mid"), 90); yield* wait(0.3);
      const judge = (hits, into) => {                                          // the first thing the bullet reports
        const h = hits[0], q = h ? labPart(h.hitEntity) : null; into[1]++;
        if (q && q.tank === tank) into[0]++; else if (q) c.wrong++; else c.none++;
        if (hits.some((x) => x.hitEntity instanceof CSPlayerPawn)) c.bait++;
      };
      const eye = (s) => labV(s.pos.x + 20, s.pos.y, s.pos.z + 64), shell = YARD.tanks[id].arch === "A";      // the physics tank's turret is not solid (entities.json): hull only
      for (let i = 0; i < (shell ? 30 : 20); i++) {                            // 20 at the hull, 10 at the turret
        const s = labPlayer(R.S[i % R.S.length]); if (!s) continue; const h = i < 20;
        judge(shot(eye(s), h ? labV(3072 - tank.cfg.hull.y, -2304 - 110 + 220 * rnd(), 36 + 26 * rnd()) : labV(3072, -2314 - 25 + 50 * rnd(), tank.cfg.ring[2] + 18), s.pawn), h ? c.hull : c.tur); if (i % 10 === 9) yield;
      }
      // moving: from range_a toward range_b at top speed
      start(tank, pt("range_a"), 90); yield* wait(0.2); tank.ap.kick(tank, 330); tank.ctl = (t) => (t.pos.y > YARD.points.range_b[1] - 160 ? STOP : steady(t, 330));
      let k = 0;
      yield* wait(2.2, () => {
        if (++k % 7 || !tank.real || c.mov[1] >= 16) return;
        const s = labPlayer(R.S[c.mov[1] % R.S.length]); if (s) judge(shot(eye(s), labV(tank.real.pos.x - tank.cfg.hull.y, tank.real.pos.y, 56), s.pawn), c.mov);
      });
      // a grenade 40 u from the side
      start(tank, pt("range_mid"), 90); yield* wait(0.2); outs = 0; grenade(labV(3072 - tank.cfg.hull.y - 40, -2304, 30)); yield* wait(0.5); const he = outs;
      const good = (q) => !q[1] || q[0] >= 0.95 * q[1], all = good(c.hull) && good(c.tur) && good(c.mov), enough = c.hull[1] >= 16 && c.mov[1] >= 8;
      const kv = { hull: c.hull.join("/"), tur: c.tur[1] ? c.tur.join("/") : "none", mov: c.mov.join("/"), wrong: c.wrong, none: c.none, bait: c.bait, he, fallback: undefined, reason: undefined, would: undefined };
      let status = !all ? "FAIL" : enough ? "PASS" : "INVALID"; if (status === "FAIL") kv.fallback = "OnGunFire+hitTank"; if (status === "INVALID") kv.reason = "too_few";
      if (f === "nocol") status = xfail(status); else if (f === "mixed") { kv.would = status; status = "INFO"; }
      labResult("E3", f, kv, status); row("E3", f, status, kv);
      // live fire, its own row: does the ENGINE's bullet name the hull in OnBulletImpact as the script's trace does? Only the four shooters count, each shot by its own line
      yield* readyBots(); range(4, true); arm(R.S); yield* wait(0.2);
      labTally(true, tank); outs = 0; labWake(); yield* wait(quick ? 4 : 6); labFreeze();
      const L = labShots(labTally(false), tank, R.S), liveOut = outs; for (const x of conn) labDisconnect(x);
      const lv = { fired: L.fired, others: L.others, aimed: L.aimed, hit: L.hit, silent: L.silent, outs: liveOut, via: L.hit ? "impact" : liveOut ? "output" : "none", reason: undefined, fallback: undefined, would: undefined };
      let st = L.aimed < least ? "INVALID" : L.hit >= 0.9 * L.aimed ? "PASS" : "FAIL"; if (st === "INVALID") lv.reason = L.fired ? "too_few_crossed" : "bots_did_not_fire"; if (st === "FAIL") lv.fallback = "OnGunFire+hitTank";
      if (f === "nocol") st = xfail(st); else if (f === "mixed") { lv.would = st; st = "INFO"; }
      labResult("E3", f + "_live", lv, st); row("E3", f + "_live", st, lv);
      labHome(tank);
    }
    labGod(false);
  }
  const GUNS3 = { ak: "weapon_ak47", awp: "weapon_awp", shotgun: "weapon_nova" };
  function* e3human(args, slot) {                                              // LagCompensate 0 (D3) against 1 (L1), for a player with ping; three guns
    const gun = GUNS3[args.find((a) => GUNS3[a]) || "ak"], me = slot === undefined ? undefined : labPlayer(slot);
    /** @type {[string, number, number, number][]} */
    const S = [["D3", 2860, -2752, -1856], ["L1", 3080, -1856, -2752]];
    for (const [id, x, y0, y1] of S) {
      const t = labTank(id); if (!t) { row("E3", "lagcomp", "INVALID", { reason: "tanks" }); return; }
      const path = TankCore.makePath([[x, y0], [x, y1]]); start(t, labV(x, y0, 0), y1 > y0 ? 90 : 270);
      t.ctl = (q, dt) => TankCore.autopilot(q, path, { speed: 330, loop: "shuttle" }, dt);
    }
    if (me) { const p = pt("shooter2"); put(slot, labV(p.x, p.y, 2), 0); try { me.pawn.GiveNamedItem(gun, true); } catch (e) { labErr("gun", e); } }
    labSay("E3 human: shoot D3 (near), then L1 (far). Also !e3 human awp, !e3 human shotgun. !stop ends");
    labTally(true); row("E3", "lagcomp", "HUMAN", {});
    for (;;) {
      yield* wait(5); const t = labTally(false), mine = t.shots.filter((s) => s.slot === slot).length || t.fire;
      labResult("E3", "lagcomp", { gun: gun.slice(7), D3: (t.part.D3_hull || 0) + (t.part.D3_turret || 0), L1: (t.part.L1_hull || 0) + (t.part.L1_turret || 0), fired: mine }, "HUMAN");
    }
  }

  // ---------------------------------------------------------------- E4
  /** how far the turret is off its ring and off its angle, everything read in one tick: turret against the hull (or drawn hull) it sits on.
   *  The turret's own angle on the ring is the script's number; it is taken from the tick whose pose the hull shows, since the engine may be one tick behind */
  function ringErr(t) {
    const T = t.realTurret, B = t.realBase, w = t.wrote, w1 = t.wrote1, k = t.ent.vis ? "vis" : "hull"; if (!T || !B || !w || !w1 || !w[k] || !w1[k]) return null;
    const off = (q) => labDist(B.pos, q[k].pos) + Math.abs(labWrap(B.angles.yaw - q[k].angles.yaw)), a = off(w), b = off(w1), tyaw = a <= b ? w.tyaw : w1.tyaw;
    const M = TankCore.basis(B.angles), r = t.cfg.ring, want = TankCore.toWorld(B.pos, M, labV(r[0], r[1], r[2])), n = TankCore.toLocal(labV(0, 0, 0), M, TankCore.basis(T.angles).f);
    return { ring: labDist(T.pos, want), yaw: Math.abs(labWrap(Math.atan2(n.y, n.x) * 180 / Math.PI - tyaw)), hull: Math.min(a, b), far: labDist(T.pos, w.turret ? w.turret.pos : want) };
  }
  function* e4(args, slot) {
    const S = [["D1", "world"], ["D2", "parent"]], human = slot !== undefined && !auto, secs = args.includes("quick") ? [2.5, 2] : [4, 3], p0 = pt("curve"), aim = labV(p0.x + 1400, p0.y + 1500, 120);
    for (const [id] of S) if (!labTank(id)) { row("E4", id, "INVALID", { reason: "tank" }); return; }
    row("E4", "look", "HUMAN", { watch: "!e4" });
    if (human) {
      const v = pt("curve_view"); put(slot, labV(v.x, v.y, 2), YARD.points.curve_view[3]);
      labSay("E4: D1 (turret moved by the script) and D2 (turret parented) drive past in turn. Does a turret swim, lag or shake on its ring? !stop ends"); yield* wait(2);
    }
    for (let turn = 0; ; turn++) {
      for (const [id, mount] of S) {
        const t = labTank(id); if (!t) return; const m = { ring: 0, yaw: 0, hull: 0, n: 0, top: 0, turned: 0 };
        if (!turn) t.moveFrame = "world"; labProgress("E4 " + mount); if (human) labSay(id + ": turret " + (mount === "world" ? "moved by the script" : "parented"));
        const go = (th, st) => { t.ctl = () => ({ throttle: th, steer: st, brake: !th && !st, slow: false, aimPoint: aim }); };
        // the first ticks tell the frame: a Move taken as local throws the turret hundreds of units away from where it was sent
        if (mount === "parent" && t.moveFrame === "world") {
          start(t, p0, 0); go(0, 1); yield* wait(0.2); let far = 0, seen = 0;
          yield* wait(10 / 64, () => { const e = ringErr(t); if (e) { seen++; if (e.far > 50) far++; } }); if (seen && far > seen / 2) t.moveFrame = "local";
        }
        start(t, p0, 0); yield* wait(0.2); t.ap.kick(t, t.cfg.vmaxRoad); go(1, 0.6);
        const look = () => { const e = ringErr(t); if (!e) return; m.n++; m.ring = Math.max(m.ring, e.ring); m.yaw = Math.max(m.yaw, e.yaw); m.hull = Math.max(m.hull, e.hull); m.top = Math.max(m.top, Math.abs(t.v)); m.turned = Math.max(m.turned, Math.abs(t.w)); };
        yield* wait(0.1); yield* wait(secs[0], look); go(0, 1); yield* wait(secs[1], look); go(0, 0); yield* wait(0.5, look);
        const kv = { tank: id, ring: m.ring, yaw: m.yaw, hull_lag: m.hull, top: m.top, turn: m.turned, n: m.n, frame: t.moveFrame, seen_by: "server_only" }, st = m.n < 100 ? "INVALID" : m.ring <= 0.5 && m.yaw <= 0.3 ? "PASS" : "FAIL";
        labResult("E4", mount, kv, st); row("E4", mount, st, kv); labHome(t);
      }
      if (!human) return;
    }
  }

  // ---------------------------------------------------------------- E5
  /** what is left on a pawn: camera mode (0 = his own eyes), scale, move type, and whether he stands free */
  function body(slot) {
    const p = labPlayer(slot), r = { cam: -1, scale: -1, walk: false, free: false }; if (!p) return r;
    try { r.cam = p.pawn.GetCustomCamera().GetMode(); r.scale = labRound(p.pawn.GetModelScale()); r.walk = p.pawn.GetMoveType() === CSMoveType.WALK; } catch (e) {}
    r.free = labFits(p.pawn, p.pos, []); return r;
  }
  function* e5(args) {
    const tank = labTank("D1"), restart = args.includes("restart"); if (!tank) { row("E5", restart ? "restart" : "crew", "INVALID", { reason: "tank" }); return; }
    if (!(yield* control("E5"))) { row("E5", restart ? "restart" : "crew", "INVALID", { reason: "bots" }); return; }
    yield* readyBots();
    const B = bots(), man = B[B.length - 1].slot, hp = () => { const p = labPlayer(man); return p ? labHealth(p.pawn) : 0; };
    /** what an exit nobody asked for left behind */
    const after = (name) => {
      const s = body(man), ok = !Seats.isCrew(man) && s.cam === 0 && s.scale === 1 && s.walk;
      const kv = { aboard: Seats.isCrew(man) ? 1 : 0, cam: s.cam, scale: s.scale, walk: s.walk ? 1 : 0 }; labResult("E5", name, kv, ok ? "PASS" : "FAIL"); return { ok, kv };
    };
    if (restart) {                                                             // everything in the map is put back while a man sits inside
      start(tank, labHomePos("D1"), 0); yield* wait(0.2);
      if (!Seats.enter(man, tank, "driver")) { row("E5", "restart", "INVALID", { reason: "enter" }); return; }
      labExpectRestart(true); labCmd("mp_restartgame 1"); yield* wait(5); labExpectRestart(false);
      const r = after("restart"), c = find("E5", "crew"); row("E5", "restart", r.ok ? "PASS" : "FAIL", r.kv); if (c) c.kv.restart = r.ok ? "PASS" : "FAIL"; return;
    }
    const secs = args.includes("long") ? 300 : args.includes("quick") ? 20 : 60; let bad = 0;
    // ---- a ride under fire: up and down the range between shooters and targets
    labGod(true); const R = range(4, true); start(tank, pt("range_a"), 90); yield* wait(0.3);
    if (!Seats.enter(man, tank, "driver")) { row("E5", "crew", "INVALID", { reason: "enter" }); return; }
    let way = 1; tank.ctl = (t) => { if (t.pos.y > -1950) way = -1; else if (t.pos.y < -2700) way = 1; return steady(t, way * (way > 0 ? 200 : 140)); };
    arm(R.S);
    const hp0 = hp(), ab0 = Seats.stats.aborted; let far = 0, nades = 0, next = labNow() + 2; labTally(true, tank); labWake();
    yield* wait(secs, () => {
      const p = labPlayer(man); if (p && tank.real) far = Math.max(far, Math.hypot(p.pos.x - tank.real.pos.x, p.pos.y - tank.real.pos.y));
      if (labNow() >= next && nades < 5) { next += secs / 6; nades++; grenade(up(tank.out.pose.pos, 60)); }
    });
    labFreeze(); const t = labTally(false), L = labShots(t, tank, R.S), through = Math.max(t.crewHurt, hp0 - hp(), 0), aboard = Seats.isCrew(man), whole = !through && aboard && far <= 24;
    const ride = !whole ? "FAIL" : L.aimed ? "PASS" : "INVALID"; if (ride === "FAIL") bad++;       // nobody shot at him: that he is whole then says nothing
    labResult("E5", "ride", { s: secs, through, aborted: Seats.stats.aborted - ab0, far, nades, fired: L.fired, crossed: L.aimed, aboard: aboard ? 1 : 0, reason: ride === "INVALID" ? (L.fired ? "no_shot_crossed" : "bots_did_not_fire") : undefined }, ride);
    tank.ctl = null; if (aboard) Seats.leave(man, "exp"); labGod(false); labParkBots();
    // ---- exits
    /** @type {[string, {x: number, y: number, z: number}][]} */
    const spots = [["open", labHomePos("D1")], ["alley", pt("alley_mid")], ["wallpad", labV(2800 - tank.cfg.hull.x1 - 2, -1024, 0)]];
    for (const [name, pos] of spots) {
      yield* readyBots(); start(tank, pos, 0); yield* wait(0.2);
      if (!Seats.enter(man, tank, "driver")) { bad++; labResult("E5", "exit_" + name, { enter: 0 }, "FAIL"); continue; }
      yield* wait(0.4); const out = Seats.leave(man, "cmd"), Z = Seats.last(); if (!out) Seats.leave(man, "exp");
      yield* wait(0.3); const s = body(man), side = out && Z ? Z.exit : "none";
      const go = side === "none" ? labV(1, 0, 0) : side === "deck" ? labV(-1, 0, 0) : labNorm(labV(Z.pos.x - tank.pos.x, Z.pos.y - tank.pos.y, 0)), d = yield* walk([{ slot: man, x: go.x, y: go.y }]);
      const ok = out && s.free && s.cam === 0 && s.scale === 1 && s.walk && d[0] > 20; if (!ok) bad++;
      labResult("E5", "exit_" + name, { by: side, free: s.free ? 1 : 0, cam: s.cam, scale: s.scale, walked: d[0] }, ok ? "PASS" : "FAIL");
    }
    // ---- killed aboard by the script
    yield* readyBots(); start(tank, labHomePos("D1"), 0); yield* wait(0.2);
    if (Seats.enter(man, tank, "driver")) {
      yield* wait(0.3); const p = labPlayer(man); if (p) labKill(p.pawn);
      yield* wait(1.5); yield* readyBots(); yield* wait(0.3); if (!after("killed").ok) bad++;
    }
    const old = find("E5", "restart"); if (!old) row("E5", "restart", "INVALID", { reason: "not_run", run: "!e5_restart" });
    row("E5", "crew", bad ? "FAIL" : ride, { bad, through, far, crossed: L.aimed, restart: old && old.status !== "INVALID" ? old.status : "untested", reason: !bad && ride === "INVALID" ? "ride" : undefined });
    row("E5", "eyes", "HUMAN", { watch: "OPERATOR" });
  }

  // ---------------------------------------------------------------- E6
  function* e6(args) {
    const ids = ["D1", "D2", "D3", "D4"], names = ["ramps", "laneA", "laneE", "trench"], T = ids.map((i) => labTank(i));
    if (T.some((t) => !t)) { row("E6", "cost", "INVALID", { reason: "tanks" }); return; }
    const was = labWorld().name, ticks = args.includes("quick") ? 192 : 320, ded = Instance.IsDedicatedServer(), host = ded ? "dedicated" : "listen", per = (c) => c.ms * 1000 / Math.max(1, c.n), core = (c) => c.core * 1000 / Math.max(1, c.n);
    const rest = (t, on) => { if (on) { t.ctl = null; labHome(t); } t.ap.park(t, on); };
    labParkBots(); for (const t of labTanks()) rest(t, true);                   // the physics tanks too: their engine cost is not the scripted tank's
    yield* wait(0.5);
    function* clocked(n) { labClock(true); for (let i = 0; i < n; i++) yield; return labClock(false); }
    // the whole think with 0, 1, 2 and 4 tanks driving. What a tank costs is the slope; what the lab itself costs is the 0
    for (const w of ["trace", "grid"]) {
      if (!labSetWorld(w)) { labResult("E6", w, { reason: "no_grid" }, "INVALID"); row("E6", w, "INVALID", { reason: "no_grid" }); continue; }
      const us = {}, own = {}; let worst = 0, traces = 0; labProgress("E6 " + w);
      for (const k of [0, 1, 2, 4]) {
        T.forEach((t, i) => { if (i < k) { t.ap.park(t, false); atTour(t, names[i]); tour(t, names[i], 240, "shuttle"); } else rest(t, true); });
        yield* wait(0.5); const s0 = labWorld().stats.traces || 0, c = yield* clocked(ticks);
        us[k] = per(c); own[k] = core(c); worst = Math.max(worst, c.worst); traces = ((labWorld().stats.traces || 0) - s0) / ticks;
      }
      const four = us[4] - us[0], kv = { us0: us[0], us1: us[1], us2: us[2], us4: us[4], per_tank: four / 4, four_us: four, solver4: own[4], worst_ms: worst, traces_tick: traces, ticks, host };
      const st = w !== "grid" || !ded ? "INFO" : four < 500 ? "PASS" : "FAIL"; if (w === "grid" && !ded) Object.assign(kv, { note: "only_a_dedicated_server_decides" });
      labResult("E6", w, kv, st); row("E6", w, st, kv);
    }
    // men in reach: four turning tanks with all bots round them, each man then costs hull tests and sweeps
    yield* readyBots(); const B = labPlayers().filter((p) => p.bot && !Seats.isCrew(p.slot));
    if (B.length >= 8) {
      T.forEach((t) => { t.ap.park(t, false); start(t, labHomePos(t.id), 0); t.ctl = () => ({ throttle: 0, steer: 0.5, brake: false, slow: false, aimPoint: null }); });
      B.forEach((p, i) => { const h = labHomePos(T[i % 4].id), k = Math.floor(i / 4), a = k * 2.4, d = 178 + 9 * k; put(p.slot, labV(h.x + d * Math.cos(a), h.y + d * Math.sin(a), 2), 0); }); yield* wait(0.3);
      const c = yield* clocked(ticks), kv = { bots: B.length, us: per(c), solver: core(c), worst_ms: c.worst, world: labWorld().name, host }; labResult("E6", "crowd", kv, "INFO"); row("E6", "crowd", "INFO", kv);
    } else { labResult("E6", "crowd", { bots: B.length }, "INVALID"); row("E6", "crowd", "INVALID", { reason: "bots" }); }
    labSetWorld(was); for (const t of labTanks()) { rest(t, true); t.ap.park(t, false); } labParkBots();
    // single calls: 2,000 of each in spans of at least 4 ms, so the clock's whole milliseconds do not matter
    const h = T[0].ent.hull, pl = labPlayers()[0], a = labV(0, 0, 200), b = labV(300, 0, -50), hp = h.GetAbsOrigin(), ha = h.GetAbsAngles(), kv = { host };
    /** @type {[string, () => void][]} */
    const L = [["TraceLine", () => { Instance.TraceLine({ start: a, end: b }); }], ["TraceSphere", () => { Instance.TraceSphere({ start: a, end: b, radius: 5 }); }], ["Move", () => { h.Move({ position: hp, angles: ha }); }], ["GetAbsOrigin", () => { h.GetAbsOrigin(); }]];
    if (pl) L.push(["TracePlayer", () => { Instance.TracePlayer({ start: pl.pos, end: labV(pl.pos.x + 60, pl.pos.y, pl.pos.z), player: pl.pawn }); }]);
    for (const w of ["trace", "grid"]) {
      const W = lab.worlds[w]; if (!W) continue; const s = TankCore.makeTank("scratch", T[0].cfg, { pos: labV(-3000, -1216, 0), yaw: 0 }), go = steady(s, 200); let i = 0;
      L.push(["solve_" + w, () => { if (++i % 500 === 0) TankCore.resetTank(s, { pos: labV(-3000, -1216, 0), yaw: 0 }); TankCore.solve(s, go, 1 / 64, W); }]);
    }
    for (const [k, fn] of L) {
      let n = 0, ms = 0;
      while (n < 2000) { const t0 = Date.now(); let t1 = t0; while (t1 - t0 < 4 && n < 2000) { for (let i = 0; i < 50; i++) fn(); n += 50; t1 = Date.now(); } ms += t1 - t0; yield; }
      kv[k] = ms / 2;                                                          // ms for 2,000 calls = 2 x us per call
    }
    labResult("E6", "calls_us", kv, "INFO"); row("E6", "calls_us", "INFO", kv);
  }

  // ---------------------------------------------------------------- E10
  function* e10(args) {
    if (!(yield* control("E10"))) { row("E10", "all", "INVALID", { reason: "bots" }); return; }
    const quick = args.includes("quick"), speeds = quick ? [250] : [150, 250], least = quick ? 5 : 8, ok = {}, lo = YARD.points.pen_min, hi = YARD.points.pen_max, form = chosen(args), id = form === "excl" ? "D3" : padOf(form) || "D3";
    for (const [tid, arch] of [[id, "A"], ["X2", "E"]]) {
      const tank = labTank(tid); if (!tank) { row("E10", arch, "INVALID", { reason: "tank" }); continue; }
      const S = { form: arch === "A" ? form : "phys", n: 0, met: 0, stuck: 0, touch: 0, launched: 0, embed: 0, jump: 0, setdown: 0, lost: 0, dragged: 0, halts: 0, thrown: 0, time: 0, empty: 0, reason: undefined, provisional: quick ? 1 : undefined }, met = new Set(); let late = false;
      const lap = function* (v, each, lim) {                                    // once round the pen; false = it did not get round in time
        const path = tour(tank, "pen", v), t0 = labNow(); while (!path.done && labNow() - t0 < lim) { yield; each(); } return { s: labNow() - t0, done: path.done };
      };
      for (const v of speeds) {
        // the same tank through the pen with nobody in it: what the crowd costs is measured against that
        labProgress("E10 " + arch + " " + v + " empty"); labParkBots(); atTour(tank, "pen"); yield* wait(0.4);
        const e = yield* lap(v, () => {}, 90); if (!e.done) { late = true; S.reason = "empty_pen_not_finished"; labHome(tank); break; }
        labProgress("E10 " + arch + " " + v); yield* readyBots(); atTour(tank, "pen"); const h0 = tank.halts || 0;
        const men = bots().slice(0, 20).map((p, i) => { put(p.slot, labV(lo[0] + 120 + (i % 5) * 230, lo[1] + 150 + Math.floor(i / 5) * 270, 2), 0); return Object.assign(fresh(p.slot, 2), { a: rnd() * 6.283 }); });
        yield* wait(0.4); let thrown = false;
        const r = yield* lap(v, () => {
          for (const b of men) {
            watch(tank, b);
            if (labNow() > b.until) { b.until = labNow() + 0.8 + rnd(); b.a = rnd() * 6.283; }
            const p = labPlayer(b.slot); if (!p) continue;
            if (p.pos.x < lo[0]) b.a = 0; else if (p.pos.x > hi[0]) b.a = 3.14; else if (p.pos.y < lo[1]) b.a = 1.57; else if (p.pos.y > hi[1]) b.a = -1.57;
            drift(b.slot, Math.cos(b.a) * 110, Math.sin(b.a) * 110);             // slower than the tank: nobody walks along beside it by chance
          }
          const q = tank.real;
          if (q && (Math.hypot(q.vel.x, q.vel.y, q.vel.z) > 1.3 * tank.cfg.vmaxRoad || Math.abs(labWrap(q.angles.pitch)) > 25 || Math.abs(labWrap(q.angles.roll)) > 25)) thrown = true;
        }, e.s * 1.5 + 8);
        // and at the end: whoever it met last can still walk away from it
        tank.ctl = () => STOP; yield* wait(0.3, () => { for (const b of men) watch(tank, b); });
        yield* leaves(men.filter((b) => { const p = labPlayer(b.slot); return !!p && !!tank.real && depth(tank, p, 60) > 0; }), () => tank, () => {});
        S.time += r.s; S.empty += e.s; S.halts += (tank.halts || 0) - h0; if (thrown) S.thrown++;
        for (const b of men) { S.n++; if (b.met) met.add(b.slot); for (const k of ["stuck", "touch", "launched", "lost", "dragged"]) if (b[k]) S[k]++; S.embed = Math.max(S.embed, b.embed); S.jump = Math.max(S.jump, b.jump); S.setdown = Math.max(S.setdown, b.setdown); }
        labHome(tank); labParkBots();
      }
      S.met = met.size;
      const good = !S.stuck && !S.launched && !S.thrown && !S.lost && !S.dragged && S.jump <= JUMP && S.time <= 1.5 * S.empty; let st = late ? "INVALID" : !good ? "FAIL" : S.met < least ? "INVALID" : "PASS";
      if (st === "INVALID" && !S.reason) S.reason = "too_few_men_met"; ok[arch] = st === "PASS";
      labResult("E10", arch, S, st); row("E10", arch, st, S);
    }
    const kv = { arch: ok.A && ok.E ? "both" : ok.A ? "A" : ok.E ? "E" : "none", form, provisional: quick ? 1 : undefined }; labResult("E10", "VERDICT", kv, "INFO"); row("E10", "VERDICT", "INFO", kv);
  }

  // ---------------------------------------------------------------- E1
  let tuned = null;                                                            // {cfg, keep}: a tank that drives with another profile for this experiment only
  function borrow(tank, name) { const keep = {}; for (const k of Object.keys(TankCore.PROFILES.street)) keep[k] = tank.cfg[k]; tuned = { cfg: tank.cfg, keep }; TankCore.setProfile(tank.cfg, name); }
  function giveBack() { if (tuned) Object.assign(tuned.cfg, tuned.keep); tuned = null; }
  /** the given tanks along their lanes at once: [{t, n, lane}] at v. The biggest step up or down a tick, the fastest nodding, and what the engine made of the pose */
  function* lanes(L, v) {
    for (const q of L) atTour(q.t, q.lane); yield* wait(1);
    const P = L.map((q) => ({ t: q.t, n: q.n, z: q.t.pos.z, p: q.t.pitch, dz: 0, pr: 0, rb: 0, path: tour(q.t, q.lane, v), end: 0 })), t0 = labNow();
    while (P.some((q) => !q.path.done) && labNow() - t0 < 4416 / v * 2 + 10) {
      yield;
      for (const q of P) {
        const o = q.t.out.pose, w = q.t.wrote && q.t.wrote.hull; if (q.path.done) { q.end = q.end || labNow() - t0; continue; }
        q.dz = Math.max(q.dz, Math.abs(o.pos.z - q.z)); q.pr = Math.max(q.pr, Math.abs(labWrap(o.angles.pitch - q.p)) / labDt()); q.z = o.pos.z; q.p = o.angles.pitch;
        // the pose written against the pose read a tick later. With E the script writes speeds, so this is the body's own step
        if (w && q.t.real) q.rb = Math.max(q.rb, labDist(w.pos, q.t.real.pos));
      }
    }
    for (const q of P) { const kv = { v, dz: q.dz, pitch_rate: q.pr, readback: q.rb, done: q.path.done ? 1 : 0, s: q.end || labNow() - t0 }; labResult("E1", q.n + v, kv, "INFO"); row("E1", q.n + v, "INFO", kv); }
  }
  function* e1(args, slot) {
    const A = labTank("D1"), E = labTank("X1"); if (!A || !E) { row("E1", "smooth", "INVALID", { reason: "tanks" }); return; }
    const human = slot !== undefined && !auto, view = args.find((a) => ["hull", "anchor", "side", "kerb", "self"].includes(a)) || "anchor", prof = args.find((a) => !!TankCore.PROFILES[a]), out = view === "side" || view === "kerb";
    row("E1", "smooth", "HUMAN", { watch: "!e1" });
    if (!human) {
      for (const v of args.includes("quick") ? [330] : [150, 330]) { labProgress("E1 " + v); yield* lanes([{ t: A, n: "A", lane: "laneA" }, { t: E, n: "E", lane: "laneE" }], v); }
      labProgress("E1 street"); const f0 = labFeel(A.cfg); borrow(A, "street"); const f1 = labFeel(A.cfg), top = A.cfg.vmaxRoad; yield* lanes([{ t: A, n: "street", lane: "laneA" }], top); giveBack();
      const kv = { base_radius: f0.radius, base_coast: f0.coast, base_lock: f0.lock_speed, street_radius: f1.radius, street_coast: f1.coast, street_lock: f1.lock_speed, street_top: top }; labResult("E1", "profiles", kv, "INFO"); row("E1", "profiles", "INFO", kv);
      return;
    }
    if (prof) { borrow(A, prof); labSay("D1 drives with the profile " + prof); }
    for (let turn = 0; ; turn++) for (const v of [150, prof ? A.cfg.vmaxRoad : 330]) {
      labProgress("E1 " + v); const swap = turn % 2 > 0, La = swap ? "laneE" : "laneA", Le = swap ? "laneA" : "laneE";      // each tank once on each side: the nearer, the noisier
      if (out) { const b = YARD.points[view === "side" ? "bystander" : "bystander_kerb"]; put(slot, labV(b[0], b[1], 2), b[3]); }
      else if (!Seats.isCrew(slot) && Seats.enter(slot, args.includes("e") ? E : A, "driver")) Seats.view(slot, view);
      if (!turn && v === 150) labSay("E1: watch for judder, and for kerbs that feel like weight. !e1 side|kerb|hull|anchor [e] [street]. !stop ends");
      if (out) { labSay("now " + v + " u/s, SCRIPTED tank, " + (swap ? "north" : "south") + " lane"); yield* lanes([{ t: A, n: "A", lane: La }], v); labSay("now " + v + " u/s, PHYSICS tank, " + (swap ? "south" : "north") + " lane"); labHome(A); yield* lanes([{ t: E, n: "E", lane: Le }], v); labHome(E); }
      else yield* lanes([{ t: A, n: "A", lane: La }, { t: E, n: "E", lane: Le }], v);
    }
  }

  // ---------------------------------------------------------------- E7 zoom, E8 running gear, E9 sound: for eyes and ears
  let fovSet = false, camSet = null;
  const ZOOMS = ["on foot, no camera: the yardstick", "a script camera, you at normal size and walking", "gunner's seat: camera at the sight, you tiny and frozen", "driver's seat: chase camera", "gunship gunner's seat", "a camera that slides forward instead", "fov_cs_debug 20 (needs cheats)"];
  function* e7(args, slot) {
    row("E7", "zoom", "HUMAN", { watch: "!e7_0" }); const t = labTank("D1"), q = args[0] === undefined ? 0 : Number(args[0]), n = q >= 0 && q < ZOOMS.length ? Math.floor(q) : 0, me = slot === undefined ? undefined : labPlayer(slot);
    if (slot === undefined || !me || !t) { labSay("!e7 needs a player: type it in chat"); return; }
    const s = pt("sight");
    if (n < 2) {
      put(slot, labV(s.x, s.y - 90, 2), 0); yield* wait(0.3);
      if (n === 1) {
        const cam = me.pawn.GetCustomCamera(); camSet = { slot, parent: cam.GetParent() || null }; cam.SetParent(undefined); cam.Teleport({ position: labV(s.x, s.y - 90, 66) }); cam.SetMode(CustomCameraMode.CONTROLLED_POSITION);
      }
    } else if (n === 4) { if (!Seats.enter(slot, null, "gunship")) return; }
    else {
      start(t, s, 0); yield* wait(0.2); if (!Seats.enter(slot, t, n === 3 || n === 5 ? "driver" : "gunner")) return;
      if (n === 5) Seats.view(slot, "dolly", Number(args[1]) || 800); if (n === 6) { fovSet = true; labCmd("fov_cs_debug 20"); }
    }
    if (n < 5) { try { me.pawn.GiveNamedItem("weapon_awp", true); } catch (e) { labErr("awp", e); } }
    labSay("E7 " + n + ": " + ZOOMS[n] + (n < 5 ? ". MOUSE2 twice: the gap between the two white boards should grow x2.75, then x11.4. Is a gun drawn, is the scope's mask?" : ""));
    let sc = -1;
    for (;;) { const p = labPlayer(slot); let k = 0; try { k = p && p.pawn.IsScoped() ? 1 : 0; } catch (e) {} if (k !== sc) { sc = k; labResult("E7", "case" + n, { scoped: sc }, "HUMAN"); } yield; }
  }
  function* e8(args, slot) {
    row("E8", "gear", "HUMAN", { watch: "!e8" });
    labSay("E8: left hull changes its skin 8 times a second, the middle one 16 times. Even, no flicker, no missed step? Fan: five speeds. D1's wheels turn with the way. How a track will LOOK is not tested here. !stop ends");
    if (slot !== undefined) { const g = YARD.points.gear; put(slot, labV(g[0], g[1], 2), g[3]); }
    const t = labTank("D1"); if (t) { atTour(t, "laneA"); tour(t, "laneA", 150, "shuttle"); }
    const rates = [0, 0.5, 1, 2, -1], t0 = labNow(); let k8 = -1, k16 = -1, ra = -1;
    labFire("gear_anim", "SetAnimationLooping", "idle");
    for (;;) {
      const s = labNow() - t0, a = Math.floor(s * 8), b = Math.floor(s * 16), c = Math.floor(s / 2) % rates.length;
      if (a !== k8) { k8 = a; labFire("gear_skin8", "Skin", a % 3); }
      if (b !== k16) { k16 = b; labFire("gear_skin16", "Skin", b % 3); }
      if (c !== ra) { ra = c; labFire("gear_anim", "SetPlaybackRate", rates[c]); labResult("E8", "rate", { rate: rates[c] }, "HUMAN"); }
      yield;
    }
  }
  const SOUND9 = "play sounds/ui/armsrace_kill_01";                              // a stock sound file; whether a map script may start one on one client is the question
  let ears = null;                                                             // {stage, all: {stage: {slot: yes}}}
  function* e9(args, slot) {
    const t = labTank("D1"), ded = Instance.IsDedicatedServer(), host = ded ? "dedicated" : "listen"; if (!t) return;
    ears = { stage: "", all: {} }; row("E9", "sound", "HUMAN", { watch: "!e9" });
    const one = slot !== undefined ? slot : (labPlayers().find((p) => !p.bot) || { slot: -1 }).slot, st = ded ? "HUMAN" : "INFO";
    const close = (stage) => {
      const h = ears.all[stage] || {}, A = Object.keys(h).map((k) => h[k]), y = A.filter((x) => x).length, kv = { yes: y, no: A.length - y, host }; if (stage === "one") Object.assign(kv, { to_slot: one });
      labResult("E9", stage, kv, st); row("E9", stage, st, kv);
    };
    ears.stage = "fixed"; labSay("E9 1/3: an engine and a train at the start area, standing still. Everybody: !heard yes or !heard no");
    labFire("snd_fix_1", "StartSound"); labFire("snd_fix_2", "StartSound"); yield* wait(14); labFire("snd_fix_1", "StopSound"); labFire("snd_fix_2", "StopSound"); close("fixed");
    ears.stage = "one"; labSay("E9 2/3: four clicks for ONE player (slot " + one + "). Only he should hear them: !heard yes / no from everybody");
    for (let i = 0; i < 4 && one >= 0; i++) { try { Console.ClientCommand(one, SOUND9); } catch (e) { labErr("ClientCommand", e); } yield* wait(1.5); }
    yield* wait(8); close("one");
    ears.stage = "hull"; labSay("E9 3/3: the same two sounds tied to D1 while it drives. Heard, and does it move with the tank? !heard yes / no");
    atTour(t, "laneA"); yield* wait(0.3); labFire("snd_idle_D1", "StartSound"); labFire("snd_drive_D1", "StartSound"); tour(t, "laneA", 150, "shuttle"); yield* wait(45);
    labFire("snd_idle_D1", "StopSound"); labFire("snd_drive_D1", "StopSound"); close("hull"); ears.stage = "";
  }
  function heard(slot, yes) { if (!ears || !ears.stage) return "no sound test is running: !e9"; (ears.all[ears.stage] = ears.all[ears.stage] || {})[slot] = yes; return "noted: " + ears.stage + " " + (yes ? "yes" : "no"); }

  // ---------------------------------------------------------------- G6
  function* g6() {
    if (!(yield* control("G6"))) { row("G6", "shells", "INVALID", { reason: "bots" }); return; }
    let bad = 0; Gunship.clear(); Seats.clear(); labGod(true);
    const dist = [0, 30, 60, 120, 170, 240, 330, 520], c = pt("crowd_look");
    for (let gi = 0; gi < Gunship.GUNS.length; gi++) {
      yield* readyBots(); const B = bots().slice(0, 8), G = Gunship.GUNS[gi];
      B.forEach((p, i) => put(p.slot, labV(c.x + dist[i] * Math.cos(i * 2.4), c.y + dist[i] * Math.sin(i * 2.4), 2), 0)); yield* wait(0.4);
      Gunship.log.length = 0; labTally(true);
      Gunship.fire(gi, c, undefined, labNow()); yield* wait(G.delay + G.burst * G.gap + 0.3);
      const L = Gunship.log, hits = labTally(false).blast; let late = 0, miss = 0, wrong = 0, prop = 0, gap = 0, unseen = 0;
      for (const s of L) {
        late = Math.max(late, Math.abs(s.now - s.due)); miss = Math.max(miss, labDist(s.to, c)); gap = Math.max(gap, s.gap);
        // the ball the players see: where the engine has it when the shell bursts, short of the target by at most two ticks of its flight
        if (!s.seen) { unseen++; continue; } const short = Math.max(0, labDist(s.seen, s.to) - 2 * s.step); prop = Math.max(prop, short); if (labDist(s.seen, s.wait) < 100) unseen++;
      }
      for (const q of B) {
        const p = labPlayer(q.slot); if (!p) { wrong++; continue; }
        const d = labDist(c, up(p.pos, 36));
        if (Math.abs(d - G.r1) > 6 && (hits[q.slot] || 0) !== (d < G.r1 ? G.burst : 0)) wrong++;
      }
      const ok = L.length === G.burst && late <= 1.5 / 64 && miss <= 24 && !wrong && !unseen && prop <= 8 && gap <= 8; if (!ok) bad++;
      labResult("G6", G.name, { bots: B.length, shells: L.length, late_ms: late * 1000, miss, wrong, ball_short: prop, ball_off: gap, unseen }, ok ? "PASS" : "FAIL");
    }
    row("G6", "shells", bad ? "FAIL" : "PASS", { guns: Gunship.GUNS.length, bad }); labGod(false); labParkBots();
  }

  // ---------------------------------------------------------------- one at a time
  // budget = seconds expected for a full run. Over twice that: INVALID, next one. 0 = runs until !stop
  const list = {
    e1: { gen: e1, auto: true, budget: 75 }, e2: { gen: e2, auto: true, budget: 330 }, e3: { gen: e3, auto: true, budget: 95 }, e4: { gen: e4, auto: true, budget: 20 },
    e5: { gen: e5, auto: true, budget: 75 }, e6: { gen: e6, auto: true, budget: 60 }, e7: { gen: e7, auto: false, budget: 0 }, e8: { gen: e8, auto: false, budget: 0 },
    e9: { gen: e9, auto: false, budget: 0 }, e10: { gen: e10, auto: true, budget: 330 }, g6: { gen: g6, auto: true, budget: 20 }, "e5 restart": { gen: e5, auto: true, budget: 12 },
  };
  const total = (names) => names.reduce((s, n) => s + list[n].budget * (auto && auto.quick ? 0.5 : 1), 0);
  function open(name, args, slot) {
    const d = list[name], endless = !d.budget || args.includes("human") || (slot !== undefined && !auto && (name === "e1" || name === "e4")), w = name.split(" ");
    if (w[1]) args = args.concat(w.slice(1));
    cur = { name, exp: w[0], args, slot, t0: labNow(), gen: d.gen(args, slot), limit: endless ? 0 : args.includes("long") ? 900 : 2 * d.budget };
    labLog("start " + w[0].toUpperCase() + (args.length ? " " + args.join(" ") : ""));
  }
  function tidy() {
    giveBack(); for (const t of labTanks()) { t.ctl = null; t.path = null; t.noCrush = !labCrush(); if (t.def.arch === "A") t.pushOn = t.form !== "solid"; }
    Seats.leaveAll("exp"); Seats.clear(); Gunship.clear(); labGod(false); labExpectRestart(false); labDisconnectAll(); labClock(false);
    if (camSet) { const p = labPlayer(camSet.slot); if (p) { try { const cam = p.pawn.GetCustomCamera(); cam.SetMode(CustomCameraMode.DISABLED); if (camSet.parent) cam.SetParent(camSet.parent); } catch (e) { labErr("camera off", e); } } camSet = null; }
    labFreeze(); botsOk = 0; if (fovSet) { fovSet = false; labCmd("fov_cs_debug 0"); }
    for (const s of ["snd_idle_D1", "snd_drive_D1", "snd_fix_1", "snd_fix_2"]) labFire(s, "StopSound");
    labParkBots(); for (const t of labTanks()) labHome(t);
  }
  function finish(why) {
    const c = cur, E = c.exp.toUpperCase(); cur = null; tidy();
    if (why) { labResult(E, "end", { reason: why }, "INVALID"); row(E, c.name === c.exp ? "all" : c.name.slice(c.exp.length + 1), "INVALID", { reason: why }); }
    labLog("end " + E + " after " + labRound(labNow() - c.t0) + " s");
    if (!auto) { labGuard("table", table, E); result(why || "done", E, labNow() - c.t0); }
  }
  function table(only) {
    const R = rows.filter((r) => !only || r.exp === only), n = { PASS: 0, FAIL: 0, INVALID: 0, HUMAN: 0, INFO: 0, XFAIL: 0 };
    labRaw("[tlt] ===== TABLE " + BUILD.version + " =====");
    for (const r of R) { n[r.status]++; labRaw("[tlt] " + r.exp + " " + r.subject + " " + r.status + labKv(r.kv)); }
    labRaw("[tlt] ===== END pass=" + n.PASS + " fail=" + n.FAIL + " invalid=" + n.INVALID + " human=" + n.HUMAN + " xfail=" + n.XFAIL + " =====");
    labBoard((only || "ALL") + "\npass " + n.PASS + "  fail " + n.FAIL + "\ninvalid " + n.INVALID + "  human " + n.HUMAN);
  }
  const passed = (e, f) => { const r = find(e, f); return !!r && r.status === "PASS"; };
  /** the form both E2 and E3 agree on */
  const agreed = () => FORMS.find((x) => passed("E2", x) && passed("E3", x));
  /** did the run settle form and architecture? clear | conflict (the experiments disagree) | incomplete (one of them did not come about) */
  function decision() {
    const e2 = find("E2", "VERDICT"), e10 = find("E10", "VERDICT"), a = find("E10", "A"), e = find("E10", "E"), f = agreed(), is = (r, s) => !!r && r.status === s;
    if (!e2 || !e10 || !a || !e) return "incomplete";
    if (f) return is(a, "INVALID") || e10.kv.form !== f ? "incomplete" : is(a, "PASS") ? "clear" : "conflict";
    if (FORMS.some((x) => { const p = find("E2", x), q = find("E3", x); return !p || !q || is(q, "INVALID") || (is(p, "INVALID") && p.kv.reason !== "same_as_solid"); }) || is(e, "INVALID")) return "incomplete";
    if (passed("E2", "phys")) return is(e, "PASS") ? "clear" : "conflict";
    return e2.kv.form || is(a, "PASS") || is(e, "PASS") ? "conflict" : "clear";    // clear and "none": neither way works
  }
  /** the last line of a run, for a program to read: "LABRESULT " and one JSON object. Not cut at 220 characters, but kept under 900 */
  function result(status, run, secs) {
    let s = "";
    try {
      const auto = /^auto/.test(run), R = rows.filter((r) => auto || r.exp === run), n = { pass: 0, fail: 0, invalid: 0, human: 0, info: 0, xfail: 0 };
      for (const r of R) n[r.status.toLowerCase()]++;
      const get = (e, f) => { const r = find(e, f); return r ? r.kv || {} : {}; }, st = (e, f) => { const r = find(e, f); return r ? r.status : "none"; };
      const of = (k) => R.filter((r) => r.status === k).map((r) => r.exp + " " + r.subject);
      const J = Object.assign({ v: BUILD.version, run, status, s: Math.round(secs), host: Instance.IsDedicatedServer() ? "dedicated" : "listen", bots: labPlayers(true).filter((p) => p.bot).length }, n);
      if (auto) {
        const f = agreed() || "none";
        Object.assign(J, { decision: status === "done" ? decision() : "incomplete", form: f, form_e2: get("E2", "VERDICT").form || "none", arch_e2: get("E2", "VERDICT").arch || "none", arch: get("E10", "VERDICT").arch || "none", turret_world: st("E4", "world"), turret_parent: st("E4", "parent"),
          bullets: st("E3", f + "_live") === "PASS" ? get("E3", f + "_live").via : passed("E3", f) ? "trace_only" : "none", crew: st("E5", "crew"), restart: st("E5", "restart"), grid: st("E6", "grid"), grid_us: labRound(get("E6", "grid").four_us || 0), trace_us: labRound(get("E6", "trace").four_us || 0), shells: st("G6", "shells") });
        if (run === "auto_quick") J.provisional = 1;
      } else if (R.some((r) => r.kv && r.kv.provisional)) J.provisional = 1;
      J.failed = of("FAIL"); J.not_valid = of("INVALID");
      s = JSON.stringify(J); while (s.length > 880 && (J.failed.length || J.not_valid.length)) { (J.failed.length > J.not_valid.length ? J.failed : J.not_valid).pop(); J.cut = 1; s = JSON.stringify(J); }
    } catch (e) { labErr("result", e); s = JSON.stringify({ v: BUILD.version, run, status: "error" }); }
    Console.Log("[tl] LABRESULT " + s);
  }
  function closeAuto() {
    const was = auto; auto = null;
    row("ALL", "VERDICT", "INFO", { decision: decision(), form: agreed() || "none", from: "E2+E3+E10", provisional: was.quick ? 1 : undefined });
    for (const [e, s] of [["E7", "zoom"], ["E8", "gear"], ["E9", "sound"], ["G1", "view"], ["G2", "crowd"], ["G3", "look"], ["G4", "fog"], ["G5", "dolly"], ["G7", "glow"]]) if (!rows.some((r) => r.exp === e)) row(e, s, "HUMAN", { watch: "!" + e.toLowerCase() });
    if (!find("E2", "feel")) row("E2", "feel", "HUMAN", { watch: "!e2_me" });
    labGuard("table", table); result("done", was.quick ? "auto_quick" : "auto", labNow() - was.t0);
  }
  /** do the bots obey bot_stop / bot_zombie at all? One second of watching before the first experiment, and one loud line when not. true = go on */
  function obey() {
    const now = labNow(), P = auto.obey || (auto.obey = { at: now + 1.5, pos: null, tries: 0 }), B = labPlayers().filter((p) => p.bot); if (now < P.at) return false;
    if (!B.length) return true;
    if (!P.pos) { P.pos = new Map(B.map((p) => [p.slot, p.pos])); P.at = now + 1; return false; }
    const off = B.filter((p) => { const a = P.pos.get(p.slot); return !!a && Math.hypot(p.pos.x - a.x, p.pos.y - a.y) > 5; }).length, kv = { walking: off, of: B.length, mode: labHoldMode(), game: lab.game };
    if (off * 2 <= B.length) { labResult("RUN", "bots_held", kv, "PASS"); row("RUN", "bots_held", "PASS", kv); return true; }
    if (++P.tries < 2) { labHoldMode(labHoldMode() === "stop" ? "zombie" : "stop"); labFreeze(); P.pos = null; P.at = now + 1.5; return false; }
    labHoldMode("stop"); Object.assign(kv, { reason: "sv_cheats_0" }); labResult("RUN", "bots_held", kv, "INVALID"); row("RUN", "bots_held", "INVALID", kv);
    labSay("!!! THE BOTS DO NOT STAND STILL: bot_stop and bot_zombie need sv_cheats 1. Set it and type !auto again. Everything with bots will be INVALID"); return true;
  }
  /** before a run and after a round restart: out of the warm-up, and the bots in. Goes on without them after a minute: the controls then say INVALID */
  function gate() {
    const now = labNow(); if (now < auto.hold) return;
    if (auto.full) { if (obey()) auto.ready = true; return; }
    const n = labPlayers(true).filter((p) => p.bot).length, warm = GameRules.IsWarmupPeriod();
    if ((n >= BOTS && !warm) || now > auto.till) { auto.full = true; auto.obey = null; labFreeze(); if (n < BOTS || warm) labLog("starting with " + n + " of " + BOTS + " bots" + (warm ? ", still in the warm-up" : "")); return; }
    if (now >= auto.askAt) { auto.askAt = now + 10; labLog("waiting for " + (warm ? "the warm-up to end" : "bots: " + n + " of " + BOTS)); if (warm) labCmd("mp_warmup_end"); labCmd("bot_join_after_player 0; bot_quota_mode normal; bot_quota " + BOTS); }
  }
  /** a round started that no experiment asked for (warm-up over, both teams filled, an admin): everything was put back. An automatic run does that experiment again, once */
  function roundCut() {
    if (!auto) { if (cur) stop(); return; }
    if (cur) {
      const n = cur.name, E = cur.exp.toUpperCase(); cur = null; auto.cut[n] = (auto.cut[n] || 0) + 1; botsOk = 0;
      if (auto.cut[n] < 2) { queue.unshift(n); labLog("the round restarted: " + E + " starts again"); } else { labResult(E, "end", { reason: "round_restart" }, "INVALID"); row(E, "all", "INVALID", { reason: "round_restart" }); }
      tidy();
    }
    Object.assign(auto, { ready: false, full: false, obey: null, hold: labNow() + 2, till: labNow() + 62, askAt: 0 });
  }
  function step() {
    if (!cur) {
      if (auto && !auto.ready) { gate(); return; }
      if (queue.length) {
        const left = Math.round(total(queue)), n = queue.shift();
        labLog("step " + (auto.n - queue.length) + "/" + auto.n + " " + n.toUpperCase() + " left ~" + left + "s"); open(n, auto.quick ? ["quick"] : [], undefined);
      } else if (auto) closeAuto();
      return;
    }
    let r; try { r = cur.gen.next(); } catch (e) { labErr("experiment " + cur.name, e); finish("exception"); return; }
    if (r.done) { finish(""); return; }
    if (cur.limit && labNow() - cur.t0 > cur.limit) finish("timeout");
  }
  function stop() {
    const was = auto; queue = []; auto = null; if (cur) { labLog("stopped " + cur.name.toUpperCase()); cur = null; } tidy();
    if (was) result("stopped", was.quick ? "auto_quick" : "auto", labNow() - was.t0);
  }
  return {
    list, ORDER, step, stop, roundCut, table, rows: () => rows, busy: () => (cur ? cur.exp : ""), isAuto: () => !!auto, decision,
    begin(name, args, slot) { if (!list[name]) return false; stop(); open(name, args, slot); return true; },
    runAuto(quick) {
      stop(); rows = []; queue = ORDER.slice(); auto = { quick: !!quick, n: ORDER.length, t0: labNow(), ready: false, full: false, obey: null, noBots: false, hold: 0, till: labNow() + 60, askAt: 0, cut: {} };
      labLog("auto" + (quick ? " quick" : "") + ": about " + Math.round(total(ORDER) / 6) / 10 + " min; game " + lab.game);
    },
    left: () => Math.round(total(queue)), setRows(r) { rows = r || []; }, heard, note: row, tour, atTour,
  };
})();
