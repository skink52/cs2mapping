# mg_coldfront: script plan

AI-generated (Claude) for skink52. The plan the script was written from; what was built, and where it differs, is in [SCRIPT.md](SCRIPT.md). Every number is simulated, derived or a guess unless a line says otherwise;
nothing here has been seen in CS2. Fixed inputs are in [DECISIONS.md](DECISIONS.md) and [MODEL_SPEC.md](MODEL_SPEC.md); this file does not change them.

**No shop, points, prices or unlocks** (DECISIONS): this file was changed for that on 22 Dec. Rewards come from a streak (`25_streak.js`).

Sources: the phase 1 reports r1, r2, r6, g1-g4 (outside the repo, `D:/work/warfare3/research/`), the tank lab (`D:/work/warfare3/lab/`), and monsoon as
committed: repo HEAD `39209ce5`, last monsoon commit `08c23542`. Units: Source units, seconds, degrees. x east, y north, yaw counter-clockwise.

**Contents**: 1 choices | 2 files and owners | 3 monsoon file by file | 4 frame | 5 interfaces | 6 input | 7 prompts | 8 HUD | 9 sound and warnings |
10 server events | 11 CONFIG | 12 LAYOUT | 13 entities | 14 ledger | 15 tests | 16 lab switches | 17 build order | 18 open points

---

## 1. Choices this plan makes

| # | Question | Choice | Why |
|---|---|---|---|
| 1 | Which tank solver | **g3's nine circles on a clearance grid.** The lab's `TankCore` gives only its state shape, turret, `hitTank`, `findExit` and tests | Timed 22 Dec with `node --jitless` on a busy PC: `TankCore.solve` 224-734 us per tank tick (8 lab tours, ground sampling and springs included); g3 `solve` 28-71 us in the open, 40-154 us scraping a wall, plus about 9 us (g3's own figure) for the ground fit. Four tanks on the lab solver would cost 0.9-2.9 ms, more than the whole vehicle budget. g3's lane widths are also the ones in DECISIONS |
| 2 | Which box | 300 x 146 x 105, ring (5, 0, 62), trunnion 48 ahead of the ring at z 80, muzzle 232 ahead of the trunnion | MODEL_SPEC. The lab's default hull (x -142..144, y 66) must not be copied |
| 3 | Which grids | clearance 32 u, heights and surface 64 u (section 12.3). The lab's 16 u run-length grid is not used | 2 to 3 table reads instead of a cell sweep |
| 4 | Do bullets have to report the tank | **No.** Rifles do nothing to it; rockets, shells, mines and blasts are script segments against a box | The hull form only has to let men be pushed, stop bullets, and move smoothly. Lab question 1 gets easier |
| 5 | Spawn safety, skins, credits | **Written new** from the WarfareMode contract and r2 section 6.3 | They existed only in monsoon's uncommitted working tree |
| 6 | How parts plug together | A module registry (5.1). `90_main` never names a tank or a gunship | Five parts can be written at once, and a missing part is simply absent |
| 7 | Missile | speed 2,600, damage 200 | DECISIONS for damage; g2's flight test for speed (g1's 2,400 dropped) |

---

## 2. Files and owners

`tools/build_script.mjs` joins `src/NN_*.js` in name order under one import line. No source file imports. All files share one scope, so **every top-level name
starts with its owner's prefix** and is unique (duplicate function names load nowhere; the mock and `api.py --check` run on the built file).

| File | Owner | Prefix | Job | Lines (guess) |
|---|---|---|---|---|
| `00_cfg_core.js` | base | - | `CONFIG` root: names, teams, pools, log, perf, shedding | 120 |
| `01_cfg_lab.js` | base | - | `CONFIG.LAB`: every fallback switch (section 16). Only the coordinator edits values | 40 |
| `02_cfg_game.js` | base | - | flags, tickets, phases, waves, director, spawn safety | 160 |
| `03_cfg_class.js` | base | - | classes, kits, streak, crate, uniforms | 200 |
| `04_cfg_server.js` | base | - | plugin bridge, events | 60 |
| `05_cfg_tank.js` | tank | - | `CONFIG.TANK` | 140 |
| `06_cfg_gunship.js` | gunship | - | `CONFIG.GUNSHIP` | 140 |
| `07_cfg_weapons.js` | weapons | - | `CONFIG.LAUNCHER`, `MISSILE`, `AA`, `MINE`, `REPAIR`, `BLAST`, `PROJ` | 160 |
| `08_cfg_hud.js` | hud | - | `CONFIG.HUD` | 60 |
| `09_cfg_sound.js` | hud | - | `CONFIG.SOUND`: one row per event | 90 |
| `10_util.js` | base | none (monsoon names kept) | math, entity cache, log, traces, hurt, effects, tracers, `mod()` | 420 |
| `11_grid.js` | tank | `gr` | decodes the baked grids; `grClear`, `grHeight`, `grSurf`, `grTankFree` | 110 |
| `12_input.js` | base | `in` | key sampling (section 6) | 110 |
| `13_prompt.js` | base | `pr` | use points on a 256 u grid (section 7) | 150 |
| `20_players.js` | base | none | player records, classes, kits, equip, skins, spawn choice, deploy | 520 |
| `25_streak.js` | base | `stk` | streak rewards: grenades, a better gun, a gunship seat; bots take theirs at once | 90 |
| `27_server.js` | base | `srv` | plugin bridge: hello, queue, mail, `srvEvent` | 280 |
| `28_crate.js` | base | `crate` | SUPPORT's ammunition crate, the MEDIC's health box | 180 |
| `29_skins.js` | base | `skins` | what a player wears, over the bridge (`items`, `wear`, `refused`) | 90 |
| `30_vehicle.js` | tank | `veh` | vehicle core: seats, cameras, damage, death, wreck, respawn, exits | 450 |
| `31_tank_core.js` | tank | `TC` (one object) | pure maths: solve, ground fit, turret, box hits, push. No engine call | 550 |
| `32_tank_apply.js` | tank | `ta` | applies a pose to entities: architecture A, or E | 260 |
| `33_tank.js` | tank | `tk` | the tank: spawn rule, driver, main gun, roof MG, repair bay, AI driver | 520 |
| `40_gunship.js` | gunship | `gs` | orbit clock, sortie, gunner, guns, flares, hits, crash, AI gunner | 620 |
| `42_blast.js` | weapons | `blast` | explosion damage to men, vehicles, mines | 120 |
| `43_proj.js` | weapons | `pj` | the one projectile pool and its stepping loop | 220 |
| `45_launcher.js` | weapons | `la` | AT and AA launchers: racks, carry, trigger, drop | 420 |
| `46_missile.js` | weapons | `ms` | lock, homing, flares | 220 |
| `47_engineer.js` | weapons | `en` | mines, repair by hand | 200 |
| `50_mounted.js` | weapons | `mt` | the two AA guns (and any fixed gun) | 300 |
| `60_conquest.js` | base | none | phases, flags, tickets, waves, end screen | 420 |
| `62_spawnsafe.js` | base | `safe` | sanctuaries, deploy cover, base fade | 170 |
| `70_hudq.js` | hud | `hq` | write queue, cache, copies, budget, hudGuard | 260 |
| `71_hud.js` | hud | `draw` | panels: objective, briefing, vehicle card, feed, end | 420 |
| `72_sight.js` | hud | `sight` | world point to screen, sights, pips, edge arcs | 160 |
| `75_sound.js` | hud | `snd` | the sound and warning layer (section 9) | 220 |
| `80_ambient.js` | base | `amb` | small ambience timers | 20 |
| `85_ai.js` | base | `ai` | director, flag plan, leash, target picking | 380 |
| `90_main.js` | base | none | think loop, roster, engine events, dispatch, perf line, chat | 520 |
| `tools/build_script.mjs` | base | | build; also bakes `out/grids.json` | 80 |
| `tools/cf_hud.py`, `tools/hud_check.py` | hud | | layout, css, art, checks | |
| `test/mock.mjs`, `test/layout_synth.mjs`, `test/bench.mjs` | base | | engine stand-in, synthetic map, timing | |
| `test/test_tank.mjs`, `test/test_gunship.mjs`, `test/test_weapons.mjs`, `test/test_hud.mjs` | that part | | pure tests plus the part's mock scenarios | |
| `docs/SCRIPT.md` (base), `docs/SCRIPT_TANK.md`, `SCRIPT_GUNSHIP.md`, `SCRIPT_WEAPONS.md`, `SCRIPT_HUD.md` | that part | | what was built; `SCRIPT_HUD.md` holds the HUD contract table | |

A part edits only its own files. A change to an interface in section 5 goes through the coordinator and into this file first.

---

## 3. Monsoon, file by file

Copy with `git show 39209ce5:projects/monsoon-cs2/<path>` (Windows checkouts have CRLF; strip it). Then rename `mv_` to `cf_`, `mv.` to `cf.` and the log tag to `[cf]`.

| Monsoon file (lines) | Verdict | Copied | Rewritten | Dropped |
|---|---|---|---|---|
| `00_config` (331) | rewrite | value blocks as start values | one file per system; nothing overrides an earlier file | HELI, ARTY, BOARD, RING, valley |
| `01_cfg_heli`, `04_cfg_heli2` (212) | drop | - | flare and missile numbers come from g1 / g2 | all |
| `02_cfg_hud` (37) | copy | SIGHT block (720 focal, 12 px grid) | budget becomes 64 a tick | helmet sight, board |
| `03_cfg_game`, `05_cfg_game2` (120) | copy | phases, waves, flag rules, classes, bipod, stings | tickets, sides, class list | PILOT, observer |
| `06_cfg_skins` (116) | copy | structure | model lists | monsoon's models |
| `07_cfg_server` (20) | copy | all | command, mail names, plus EVENTS | - |
| `10_util` (536) | copy in part | vectors, `angleBasis`, `anglesNear`, `raySphere`, log, entity cache, `hurt`, `scriptKill`, effects, tracers, smokes | `hitscan` gets boxes (5.7); HUD part moves to `70_hudq`; `groundZ` reads the grid | `ringOut`, `footOut`, karst, river |
| `20_players` (685) | copy in part | `P(slot)`, kits, equip, stow, skins, `hidePawn`, `freeze`, `leastCrowded`, `place`, `deploy` | record fields (5.2); `unseat` calls `vehLeave` | pilot, airframe, `fireAT`, `tickAT` |
| `25_weapons` (320) | nothing | - | requisition, armory and unlocks are not taken over: `25_streak.js` is new | - |
| `27_server` (232) | copy | hello, ping, queue, mail, limits, skins | - | - |
| `28_crate` (178) | copy | all | also refills class rockets and mines | - |
| `30_heli` (1,684) | split | seat, camera, exit, damage and respawn patterns; `steerMissile` law | into `30_vehicle`, `40_gunship`, `43_proj`, `46_missile` | flight model, cockpit, hover, rotor audio, rockets of the airframes |
| `32_steal` (143) | drop | - | - | all |
| `40_arty` (547) | split | `blast`, `creditOf`, shell parking | `42_blast`, `43_proj` | guns, missions, board, carry, loaders |
| `50_mounted` (232) | copy in part | geometry, stand point, take / leave, camera, convergence | AA guns, lead pip, sight at 32 Hz | karst checks |
| `60_conquest` (455) | copy in part | phases, waves, flags, poles, tickets, end screen, aid | ticket rule, 3 active flags under 20 players, crews do not count | - |
| `70_hud` (432) | copy in part | `announce`, popups, `drawObjective`, `drawBrief`, `drawEnd`, `drawSight`, `placePip`, timers | everything writes through the queue in phases | helmet sight, flight card, board |
| `80_ambient` (18) | copy | frame | content | valley sounds |
| `85_ai` (639) | copy in part | director, plan, leash, `aiPickTarget`, `aiGunner`, `handHeli` pattern | seat roles asked from modules | AI pilot, AI battery crew |
| `90_main` (928) | rewrite | think guard, roster, per-system try / catch, perf line, AFK, lobby, chat, damage guard | dispatch through the registry; prompt chain becomes section 7 | seat branches by vehicle type |
| `test/mock.mjs` (4,615) | copy in part | engine stand-in, entity synthesis, HUD contract check, scenarios churn, restart, edge, reload, server, classes, weapons | box world and street grid (section 15) | helicopter, artillery, board scenarios |
| `test/mock_plugin.mjs`, `mock_point_script.mjs` | copy | all | credit events | - |
| `test/mock_heli_sim.mjs` | drop | - | - | all |
| `test/sim_balance.mjs` (124) | copy | frame | tank and gunship life, kill shares | airframes |
| `tools/mv_hud.py` (1,808), `hud_check.py` (707) | copy in part | builder, css lint, contract parser, budget check, state pictures | art, panels, names | board, helmet, cockpit |
| `tools/build_script.mjs` (54) | copy | all | names, grids | mountinfo copy |

Not at HEAD, so not copyable at the time: `08_cfg_spawn.js`, `62_spawnsafe.js`, `srvEvent`, `CONFIG.SERVER.EVENTS`.
From trenchwarfare: only `hudGuard` (`src/modules/40_hud.js`, its docs/HUD.md "Failsafe").

---

## 4. The frame

`Instance.SetNextThink(now)` is the first line of `think`. Each step below is in its own try / catch; an error is logged once a minute per step.
`TNOW` = `Instance.GetGameTime()`, `TICK` counts up, `dt` = clamp(TNOW - last, 1/128, 0.05).

| Step | What | Rate |
|---|---|---|
| 1 | roster: pawn, team, alive from events; re-read | team and life every 4th tick by slot, position every 2nd |
| 2 | server mail and queue; phase clock | every tick |
| 3 | input sampling (section 6) | per policy |
| 4 | **`drive`**: vehicles integrate, turrets aim, tanks separate, men are pushed; gunship pose from the clock | every tick |
| 5 | **`apply`**: one `Move` per moving part, seated pawns, seat cameras | every tick |
| 6 | **`shoot`**: triggers, muzzle positions from step 5's pose | every tick |
| 7 | **`pjTick`**: every projectile steps once; hits, blasts, kills | every tick |
| 8 | flags, tickets, waves | flags every 4th tick, tickets every 16th |
| 9 | men on foot: prompts, holds, class actions | by slot, every 8th tick; at once on USE |
| 10 | dead men and briefing room | every 2nd tick by slot |
| 11 | director, AI decisions | every 8th tick by slot |
| 12 | sound layer: at most 16 starts | every tick |
| 13 | HUD: panels compose in phases, then the queue sends at most 64 | every tick |
| 14 | perf sample; once a minute the line | every tick |

Order rules. Flags and tickets never depend on 9-13 having run. A death in step 7 is seen by step 8 in the same tick. Nothing outside step 5 moves a vehicle part.
Bursts (round start, mass deploy, team change, HUD reset) are spread by slot over 16 ticks: `burst(slot, fn)` in `90_main`.

**Shedding.** `SHED` 0-5 rises one step when the 32-tick mean is over 5 ms, falls one when under 4 ms, at most one change a second.
1 feed, markers, cosmetic HUD 16 -> 4 Hz | 2 prompt scans 8th -> 16th tick | 3 AI half rate | 4 effects and tracers half | 5 sight text 16 -> 8 Hz, wall-safety traces 32 -> 16 Hz.
Never shed: movement, damage, projectiles, flags, tickets, warnings, a prompt answered on USE.
The in-game clock steps in whole milliseconds, so only means are used.

---

## 5. Interfaces

Types are JSDoc typedefs in the owning file. `V` = `{x,y,z}`, `A` = `{pitch,yaw,roll}`, `Bs` = `{f,l,u}` from `angleBasis`. Teams 2 = East (T), 3 = West (CT).

### 5.1 Registry (`10_util.js`, base)

```js
/** Called at the top level of a module file. Every hook is optional. order = place inside its step. */
mod({
  name: "tank", order: 20,
  load() {},                      // entities looked up; after activation, every round restart and a script reload
  reset(soft) {},                 // new round: state back to start. soft = the script's own restart
  drive(dt) {}, apply(dt) {}, shoot(dt) {}, tick(dt) {},   // steps 4, 5, 6, and 8 to 12 by order
  foot(p, pawn, dt) {},           // step 9, for a man on foot
  hud(p, pawn) {},                // step 13, only in this player's phase
  leave(p, pawn, why) {},         // "death" | "team" | "disconnect" | "deploy" | "round" | "key" | "vehicle": drop everything held
  onKill(ev) {},                  // { victim, attacker, src, weapon, pos }: a man died, after credit was worked out
  onGunFire(ev) {},               // { p, pawn, weapon, cls }: return true = handled
  onBulletImpact(ev) {},          // { p, weapon, pos, hitEntity }
  onDamage(ev) {},                // engine damage event about to land: return { abort: true } | { damage } | undefined; first answer wins
  onFlag(f, team, takers) {},     // captured
  aiRoles(team) { return []; },   // [{ key, need, take(p, pawn), release(p) }] for the director
  save() {}, restore(data) {},    // script reload in the tools
  counts() { return {}; },        // for the perf line
});
```

A hook that throws is logged with its module name and skipped for that call; the others still run. Per-player hooks are caught per player.

### 5.2 Player record and roster (`20_players.js`, base)

```js
P(slot) -> p         // created on demand, all fields declared at once
p = { slot, bot, team, cls, kit, deployed, deployAt, deployedAt, name,
      seat: null,    // { v: Veh, i: number } while in a vehicle; { mount: Mount } on a fixed gun. The only "seated" flag
      held: null,    // { kind: "at" | "aa", cls: "rack" | "class", rounds, stored } a launcher in the hands
      hold: { kind: "", t: 0, need: 0 },   // the one running hold
      safe: { until, inside },             // written by 62 only
      in: InputRec, hudp: HudRec,          // written by 12 and 70 only
      rk, caps, defs, rdeaths, dmgBy, streak, stk, ... }
roster: { p, pawn, team, alive, pos, vel }[]      // rosterAt[slot]; pos is at most 2 ticks old, vel from its difference
seated(p)                    // !!p.seat
onFootNear(pos, r, team?)    // iterates the roster, no engine call
setHidden(p, pawn, on)       // scale 0.02 and MoveType NONE, or back to 1 and WALK
stow(p, pawn), unstow(p, pawn)
```

Modules keep their own per-player data in a `Map` by slot, not in `p`. Anything set outside `p` is undone in that module's `leave`.

### 5.3 Damage and credit (`10_util.js`, `42_blast.js`)

```js
hurt(pawn, damage, byPawn, type, src)            // CSDamageTypes; src = "tank" | "coax" | "roofmg" | "tankshell" | "run" | "g25" | "g40" | "g105" | "aa" | "rocket" | "mine" | ...
scriptKill(pawn, byPawn, src)
blast({ pos, r0, r1, dmg, edge, by, team, src, cover: 0.4, vehicle: { tank, gunship } })  -> hits
   // full dmg inside r0, falls to edge at r1; one trace per man in r1; behind cover x cover; own team never; safeFrom() asked per man
creditOf(slot, team)                             // pawn to name as attacker, or undefined after he left or changed side
safeFrom(pos, src, byTeam) -> bool               // 62: the point lies in the sanctuary of the other side and src is script fire
rifleFade(p, dist) -> 0.25..1                    // 62: shots out of the own base
```

At most 12 cover traces a tick: `blast` puts men beyond 0.7 x r1 on the next tick when more are waiting.

### 5.4 Vehicle core (`30_vehicle.js`, tank part)

```js
Veh = {
  id: "tank_w1", kind: "tank" | "gunship", team, state,   // "none" | "ready" | "live" | "dying" | "wreck"
  pose: { pos: V, ang: A, B: Bs }, vel: V, w,             // set by the kind's drive()
  hp, hpMax, hitAt, dmgBy: Map<slot, number>, last: { slot, src, at },
  seats: Seat[], timers: { spawnAt, wreckAt }, ent: { part: Entity }, data: any }        // data = private to the kind
Seat = { key: "driver" | "mg" | "gunner", slot: -1, since, exposed: bool, cam: Cam, body(v) -> { pos, ang } }
Cam  = { mode: "chase", pivot: V, back, lift, ret } | { mode: "eye", ent: string, at(v) -> V }

vehKind({ kind, make(team, n), canEnter(v, seat, p) -> "" | reason, onEnter(v, seat, p, pawn), onLeave(v, seat, p, why),
          boxes(v) -> OBox[], exits(v, seat) -> V[], onDeath(v), onRespawn(v) })          // each kind registers once
vehs: Veh[]                              // all, both kinds
vehEnter(p, pawn, v, i) -> bool          // refuses: other team, taken by a human (a bot is moved out), dead, holding a launcher (it is dropped first)
vehLeave(p, pawn, why) -> bool           // finds an exit; false = none free (the man stays, toast "BLOCKED"). why "death" and "disconnect" never refuse
vehSwap(p, pawn, v, i) -> bool           // change of seat, no exit search
vehDamage(v, amount, by, src, at) -> number done     // by = slot; own side does nothing; keeps dmgBy and last; 0 HP calls vehKill
vehKill(v, by, src), vehRespawn(v)
vehHit(p0, p1, { team, skip, r }) -> { v, t, face, part, point, normal } | null         // nearest over all live vehicles and wrecks (wreck: v.state)
vehSegBox(p0, p1, box: OBox) -> { t, axis, sign } | null                                // OBox = { o: V, B: Bs, h: [x,y,z], key }
vehBody(v)                               // moves the hidden or exposed pawns and the eye cameras; called once from apply
```

Rules the core owns:
- **Seat**: launcher dropped, weapons stowed, pawn hidden and frozen, camera set, all in one tick. Hidden pawns ride 40 u under the hull floor. An exposed man keeps scale 1 and his own hit boxes.
- **Aboard**: engine damage to a hidden man is refused (`onDamage`). An exposed man takes it. Vehicle death kills all aboard, credit to `last` within 10 s.
- **Camera**: `chase` = `FOLLOW_POSITION` on the camera entity, clip on. `eye` = `CONTROLLED_POSITION`, un-parented, moved each tick. On leaving, `DISABLED` and `SetParent(undefined)`, retried once next tick.
- **Exit**: points from `exits(v, seat)`, tried in order away from the last hit; `TracePlayer` start test, then a line from the hull to the point. At most 4 traces a tick, carried over.
- **Wreck**: state `wreck` keeps its box for hits and for tank driving. A tank already touching a new wreck ignores it until clear.
- **Respawn**: only when the place is free of men and hulls; otherwise again after 1 s.
- **Bots** yield a seat to a human on USE; the bot leaves by `vehLeave(.., "key")`.

### 5.5 Tank (`11_grid`, `31`-`33`)

```js
// ---- 11_grid: no engine calls
grClear(x, y) -> u       // bilinear distance to the nearest tank-solid edge: -64..191, negative inside
grHeight(x, y) -> z      // bilinear, the one drivable level
grSurf(x, y) -> 0 field | 1 street | 2 road | 3 yard | 4 water | 5 no-go
grOk                     // false when LAYOUT has no grids: tanks stay parked and say so once in the log

// ---- 31_tank_core: TC, pure and tested alone in Node
TC.SPEC(cfg) -> spec                                  // from CONFIG.TANK
TC.make(spec, { x, y, z, yaw }) -> S                  // S = { x,y,z, yaw,pitch,roll, v,w, tyaw,gpitch, distL,distR, blocked, impact, c,s, ... }
TC.solve(S, inp, dt, env) -> S                        // same object, no allocation. inp = { fwd: -1..1, turn: -1..1, slow: bool }
                                                      // env = { clear, surf, boxes: OBox2[] }   boxes = other hulls and wrecks within 500 u
TC.fit(S, dt, height)                                 // two rows of six samples: z, pitch, roll with rate limits
TC.turret(S, dt, aim: V)                              // tyaw and gpitch towards the world point, 50 deg/s, +18 / -8; S.onAim when within 0.7 deg
TC.muzzle(S) -> { pos, dir }, TC.turretPose(S), TC.barrelPose(S), TC.mgPose(S, yaw, pitch)
TC.boxes(S) -> OBox[]                                 // hull (300 x 146 x 62) and turret (about 150 x 120 x 43), keys "hull", "turret"
TC.face(hit, dir) -> "front" | "side" | "rear" | "top"      // the plate the player sees; top only when it comes down at 45 deg or more
TC.push(Sold, Snew, men: Man[], team, free, out)      // g3's rules 1 to 10. men = { slot, x,y,z, vx,vy,vz, team, gx,gy }; free(x,y,z,slot) -> bool
                                                      // out.acts[] = { slot, kind: "move" | "hurt" | "kill" | "deck", x,y,z, dmg }; may put Snew back to Sold
TC.pair(Sa, Sb)                                       // two hulls: neither ends inside the other
TC.exits(S, seat) -> V[]                              // 12 points round the hull

// ---- 32_tank_apply: one of two objects with this shape, picked by CONFIG.LAB.ARCH
taApply = { name: "A" | "E", bind(v) -> bool, reset(v, pose), drive(v, inp, dt), apply(v, dt), read(v) -> pose, park(v, on), release(v) }

// ---- 33_tank: what the other parts may call
tkAll: Veh[]
tkNear(pos, r, enemyOf) -> Veh | null                 // sound layer, mines, AI
tkRepair(v, amount) -> bool                           // by hand and at the bay; false when full
tkDisable(v, secs, why)                               // mine or running gear: stop, then limp at 35 %
tkReloadFrac(v), tkLimp(v)                            // vehicle card
```

- **A** (default): `drive` = `TC.solve` + `TC.fit`; `apply` = `Move` on hull, turret, barrel, roof MG, both tracks. Angles are kept continuous. A tank standing still for 0.5 s sends nothing.
- **E** (fallback): the hull is a physics body. `drive` still runs `TC.solve` for the wanted velocity and sends `velocity` and `angularVelocity`; `apply` reads the real pose back and hangs the parts on it. More than 24 u off the solved pose for 0.3 s: the solved pose is dropped for the real one.
- **Solve order**: all `drive`, then `TC.pair` for near pairs, then `TC.push` per moving tank with men within 260 u, then all `apply`.
- **Men moved by the push**: one `Teleport` with position and velocity, only on contact ticks.
- **Runtime safety**: one `TraceSphere` ahead of the nose at 32 Hz while moving (r 40 at z +50). A hit that the grid does not know stops the tank and logs the place once. This catches a door or a wall the bake missed.
- **Camera**: pivot 130 over the ground, 420 back and 100 up in town, 520 / 110 on open ground (surface 0 and 2), changed over 1.5 s.
- **Gun**: MOUSE1. Shell through the projectile pool from `TC.muzzle`, aimed at the camera ray's hit point; the sight pip shows the bore, a second pip the wanted point while the turret lags.
- **Roof MG**: exposed; cone, heat and damage in CONFIG; may hit the gunship.
- **Spawn rule**: number 1 at 0:45, 100 s after a loss; number 2 while own tickets are under 40 %.
- **Throttle, brake, reverse**: W / S, with S braking first. Shift = slow. A and D turn the hull, inverted in reverse only if `CONFIG.TANK.REV_STEER`.
- **AI driver**: `CONFIG.TANK.AI.ON` false at first. Follows `LAYOUT.roads.nodes`, one bot, stops at range. About 250 lines, written last.

### 5.6 Gunship (`40_gunship.js`)

```js
gsPose(t) -> { pos: V, vel: V, ang: A, B: Bs }        // closed form from the game time t and the sortie's start phase. Pure: the past and the future too
gsNow: Veh | null                                     // the one in the sky
gsSortie(p) -> "" | "WAIT" | "ONE IN THE SKY" | "NONE LEFT" | "NOT YET"      // asked when he presses F, from anywhere
gsHit(p0, p1, t0, t1) -> { t, key } | null            // moving target: the segment is taken in the aircraft's frame at both times; four boxes, pad 20
gsDamage(amount, by, src)                             // applies the rifle cap (3 HP/s, whole team) and missile limits, then vehDamage
gsFlares() -> { active, until, pos } | null           // read by 46_missile
gsPhase() -> { state: "none"|"called"|"in"|"station"|"out"|"crash", left, team }     // HUD and sound
```

- **Clock**: 60 s a lap, radius 3,200, 3,200 over `LAYOUT.datum`, bank 12. Called -> siren 10 s -> in 10 s -> station 60 s -> out 8 s. The guns are free from the start of station.
- **Entry**: a man spends one `gunship` token (a streak of 6, or one flag capture; lost at death). First at 240 s, 240 s between sorties of a side, 3 a side, one in the sky.
  He is on board at the end of "in". Leaves by holding USE 1 s or at the end: back to the briefing room, no death counted.
- **Seat**: hidden pawn, eye camera at `LAYOUT.models.gunship_w.eye`, moved each tick by `gsPose`. Side view arc 75 deg, down 18-88.
- **Guns**: A, S, D pick 25, 40, 105 mm. Fixed flight times 0.4, 1.2, 1.7 s; the impact point is fixed at the trigger, damage is worked out on arrival (projectile kind `timed`). The 105 calls `sndWarn("whistle", ..)` at the trigger.
- **Zoom**: MOUSE2, route from `CONFIG.LAB.ZOOM`. The sight block gets the matching focal length.
- **Flares**: SPACE, 2 a sortie, 12 s apart; a burst turns every missile in flight to the flares for up to 1 s.
- **Hits**: rifles and MG through `onGunFire` (eye ray against the boxes, sky trace every 0.5 s a man), AA rounds and missiles through the pool.
- **Death**: smoke at 50 %, fire at 25 %, crash 4 s along a curve into a `LAYOUT.crash` place: burning wreck, blast there, sky free after 10 s.
- **AI gunner** when `CONFIG.GUNSHIP.AI` and no human takes the token: `aiPickTarget` every 0.5 s, 25 and 40 mm only.

### 5.7 Projectiles, launchers, AA, mines, repair (weapons part)

```js
// ---- 43_proj: ONE loop, one array, fixed size. Nobody else steps anything that flies
pjFire({ kind, pos, dir, by, team, owner?: Veh, to?: V, at?: number, tag? }) -> Pj | null       // null = pool full (oldest cosmetic one is dropped first)
PJ.kind[name] = {
  move: "ballistic" | "homing" | "timed" | "line",    // timed = lands on `to` at time `at`; line = one closed-form hit with a delay
  v0, acc, vmax, g, life, r,                          // r = thickness against vehicles
  ents: "cf_shell_" | "cf_rocket_" | null, trail, model,
  men: bool, veh: bool, dmgTable: "at" | "shell" | null,
  onHit(pj, hit) {}, onEnd(pj) {} }
```

Step of one projectile: new point, then **the first of** `vehHit(p0, p1)` (box tests, no trace), `gsHit`, one `TraceLine` p0 to p1 against world and men. One trace, one `Move`. `timed` rounds take their one trace at the trigger.
Shell 4,500 u/s covers 70 u a tick, so a segment never skips a man-sized gap; the trace still decides.

| Kind | Move | Owner of the numbers | Cap |
|---|---|---|---|
| `shell` (tank) | ballistic 4,500, g 300 | `CONFIG.TANK.GUN` | 6 |
| `rocket` (rack, class) | ballistic 2,200, g 60, life 2 | `CONFIG.LAUNCHER` | 12 |
| `missile` | homing, steered by `msSteer(pj, dt)` | `CONFIG.MISSILE` | 4 |
| `aa` | line 5,000 u/s against `gsPose(t + d)`, 1 trace on every 3rd round | `CONFIG.AA` | 24 |
| `g25`, `g40`, `g105` | timed | `CONFIG.GUNSHIP.GUNS` | 16 |

```js
// ---- damage to a tank: one table, no angle curve. CONFIG.TANK.DMG[weapon][face]
tkHurtBy(v, weapon, face, by)            // weapon = rack | class | shell | mine | g105 | g105near | g40 | he | fire
// ---- 45_launcher
laGive(p, pawn, kind, cls, rounds) -> bool   // stores the rifle (class, clip, reserve), gives the launcher class
laDrop(p, pawn, why)                         // pickup prop, 20 s, 6 at most; the rifle comes back 0.9 s after the last round
laHeld(p) -> "at" | "aa" | ""
laFireFor(p, pawn, dir)                      // bots: the script fires, no weapon in the hands
laRacks: { id, pos, kind, side, flag, tubes, nextAt }[]        // use points of kind "rack"
// ---- 46_missile
msLock(p) -> { state: "off" | "seek" | "lock", frac, pip: V } // for the sight; the clip stays 0 until "lock"
// ---- 47_engineer
enMine(p, pawn) -> bool, mines: { id, pos, team, by, until, hp }[], enRepairPoint(v) -> V
// ---- 50_mounted
mounts: Mount[]                              // { id, kind: "zu23" | "rh202", pos, yaw0, slot, heat, yaw, pitch }. Neutral: the first man on it
```

- **Trigger** (`CONFIG.LAB.LAUNCHER.TRIGGER`): `onGunFire` for the four classes; ATTACK is a second detector; the later of the two inside 0.15 s is ignored. The native shot is refused in `onDamage` and ignored in `onBulletImpact`.
- **Wall at the nose**: line from the eye 40 u ahead; blocked = no shot, the tube stays loaded. Back-blast is applied before the round leaves.
- **Racks**: 3 tubes, one back every 15 s, own side or owner of the flag, reach 90 u.
- **Mines**: SUPPORT, 2 alive a man, 120 s, visible disc. Tested against moving tanks only: distance to the hull box, no trace. Bullets reach them by `onBulletImpact`.
- **Repair**: hold USE at the rear half of the hull, 5 % a second, one man counts, halved for 5 s after a hit. The bay: 12 % a second while standing.
- **AA guns**: range 8,500, elevation up to 85, 10 rounds a second, 6 HP a hit on the gunship (DECISIONS), 12 on a man, overheats after 4 s, lead pip from the closed form.

### 5.8 Flags, spawn safety, director (base)

```js
flags: { id, name, pos, r, poly?, owner, prog, capTeam, state, n: {2,3}, active }[]
countsAt(f, team)                   // men on foot only: seated men (vehicle or fixed gun) neither capture nor block
flagOpen(f, team) -> bool           // may be deployed at
loseTicket(team, n)
ownTickets(team) -> share 0..1      // of the start value: the second-tank rule
safeSpot(team) -> { pos, r }        // sanctuary disc
aiPickTarget(origin, yaw, cone, up, down, team, range) -> rosterEntry | null
aiGunner(state, origin, yaw, cone, up, down, team) -> { dir, fire }
```

- Tickets 150 + 22 x players a side, set when the battle starts. Bleed is a fixed rate per step above 2 flags, scaled so that it is 20-25 % of losses in the balance sim. No bonus for the leader.
- Under 20 players: B, C, D play, A and E are locked and greyed.
- Sanctuary: script fire harmless inside, an enemy inside dies after 6 s, tanks of the other side are stopped at its edge by a no-go ring in the solver's `boxes`. Deploy cover 8 s at the base, 3 s at a flag, over at the first shot.
- Rifle fire out of the own base fades from 1,800 to x0.25 at 3,000 u; kills over 2,500 u from it pay nothing. A tank inside its own base zone does no damage beyond 1,500 u.

### 5.9 HUD, sight, sound: calls for other parts

```js
// ---- 71_hud: safe to call every tick; nothing is sent that did not change
toast(p, text, secs), feed(text, tone), announce(p | null, title, sub, kind, secs), hintOnce(p, key, text)
drawPrompt(p, key, text)            // "E", "TANK"   key + at most 3 words
drawHold(p, text, frac)
drawVehicle(p, { hp, reload, limp, turret, seats: [mine, other], ammo } | null)      // null = hide
drawGunner(p, { gun: 0|1|2, clips, heat, left, flares, hp } | null)
// ---- 72_sight
drawSight(p, { cam: { pos, ang, focal }, xhair, pips: { gun, want, lead, lock } } | null)
edgeArc(p, yawDeg, tone, secs)      // direction of a threat at the screen edge
// ---- 75_sound
sndAt(name, pos)                    // positioned, everybody
sndTo(p, name)                      // that man only
sndWarn(name, { pos, r, team, p, id })   // a fairness warning: route by CONFIG.LAB.SOUND_WARN. Draws nothing: the caller also shows its visual cue
sndLoop(id, name, on)               // engine loops on the vehicle: ambience only, never the warning
```

---

## 6. Input sampling

A key read is an engine call, and monsoon spends 725 of 1,235 calls a tick on them. Only `12_input.js` may call `IsInputPressed` or `WasInputJustPressed`; a test greps for it.

```js
inHeld(p, KEY) -> bool, inPressed(p, KEY) -> bool     // pressed = edge seen this tick. Keys outside the man's set return false and log once
inWant(p, set, ticks)                                 // a module asks for a wider set for some ticks (a hold)
```

| Man | Every tick | Every 2nd tick | Every 8th tick by slot |
|---|---|---|---|
| on foot | USE | LOOK_AT_WEAPON (level, edge by comparison) | movement and duck as one "is he active" check (AFK) |
| on foot with a launcher | USE, ATTACK | LOOK_AT_WEAPON, RELOAD | as above |
| holding USE | USE | one movement key a tick in turn (a move breaks the hold) | - |
| briefing room, dead | - | ATTACK, ATTACK2, RELOAD | - |
| tank driver | FORWARD, BACK, LEFT, RIGHT, ATTACK, USE | WALK | - |
| roof MG, AA gun | ATTACK, USE | RELOAD | - |
| gunship | ATTACK, USE, JUMP | LEFT, BACK, RIGHT, ATTACK2 | - |
| bots | - | - | - |

- `ATTACK` of a man on foot comes from `OnGunFire`, not from a key read.
- `WasInputJustPressed` only covers its own tick, so keys read every 2nd tick use the level and compare.
- Eye angles: seats every tick; on foot only when a prompt is looked up.
- If the lab shows that one call accepts several keys at once (`CONFIG.LAB.KEY_MASK`), an idle man on foot costs one call instead of 1.5.
- Number keys cannot be read. The mouse turns the camera and never the hull.

---

## 7. Prompts

```js
prAdd({ id, kind, pos, r, prio, can(p) -> "" | text | null, use(p, pawn), hold?: { secs, text, done(p, pawn), tick?(p, pawn, dt) } })  // fixed place
prMove(id, pos), prDrop(id)                   // tanks and dropped launchers: re-binned only when the 256 u cell changes
prFind(p, pawn, now) -> Pt | null             // best point in the 3 x 3 cells: priority, then angle to the view, then distance
```

- A lookup runs every 8th tick by slot and at once on USE. The found point is kept until the next lookup or until the man is 40 u out of reach. No trace: a wall test (one line) runs only when `use` is about to fire.
- `can` returns the 1-3 words shown, `""` for "not for him, show nothing". No prompt explains a rule.
- Priorities: exit or swap (seated: not a point) 100, tank seat 80, repair 75, AA gun 70, dropped launcher 65 (a tube on the ground hid the gun and the tank), rack 60, crate 40, aid 30, flag pole 10.

| Point | Text |
|---|---|
| tank, free driver seat / roof seat | `TANK` / `GUN SEAT` |
| own tank, damaged, rear half | `(HOLD)  REPAIR` |
| rack | `ROCKET`, `MISSILE`, `EMPTY` |
| AA gun | `AA GUN` |

---

## 8. HUD writes

`70_hudq` is the only file that touches the layout entities. Panels keep monsoon's calls; they now fill a queue.

```js
hText(p, id, text, prio?), hClass(p, id, cls, on, prio?), hSwap(p, id, group, cls, prio?)     // prio 0 warn, 1 sight, 2 state (default), 3 cosmetic
hqPhase(p, hz) -> bool              // true in this player's tick for a panel drawn at hz (16, 8, 4, 2)
hqFlush()                           // step 13: sends by priority, at most CONFIG.HUD.BUDGET (64) a tick
hqReset(p), hqReady(p), hqGuard(p)
```

- **Wanted and sent.** Each id holds the wanted value and the value on screen. A second write before the flush replaces the first, so the queue is bounded by the number of ids. A swap counts as two calls and is never split over two ticks.
- **Order**: priority, then players who waited longest. Priority 0 always goes out in its tick, up to 32; whatever is left waits at most 16 ticks before it moves up one level.
- **Phases**: objective 4 Hz and on change, vehicle card 8, gunner card 8, sights 32 (AA) and 16, briefing 2 and on change, feed on change. Slots are spread over the ticks of a period.
- **Copies**: 8 layout entities, player on copy `slot % 8`, 12,500 bytes each counted by the script's own estimate; hidden panels have their text cleared. At the budget the cosmetic texts of that copy stop. An overflow crashes the server, so the estimate is tested at 64 with the longest texts.
- **Ready**: nothing before `OnPlayerActivate` or 4 s after first sight. A throwing call holds that player back with a doubling wait (as monsoon).
- **hudGuard**: once a second per player (by slot) each panel's rule is asked, `rule(p) -> shown?`. A panel on screen against its rule is hidden and sent again. The state "root on" is re-sent every 10 s.
- **GOTV and spectators**: names in `CONFIG.HUD.SKIP` get no calls.
- Contract table in `docs/SCRIPT_HUD.md` between `HUD-CONTRACT-BEGIN` and `HUD-CONTRACT-END`, read by `cf_hud.py` and by the mock, as in monsoon. Limits for the design: under 700 panel ids and 700 class names.

**Panels.** Objective strip (5 flags, tickets, clock), prompt, hold bar, toast, announcement, feed (3 lines), class tag, briefing card, vehicle card (hull bar, reload, turret against hull, seats), gunner card (gun, reload, time left, flares), sight marks, edge arcs, warning line, end screen.
Missing on purpose: speed, compass, key lists. Keys are shown once per player per vehicle as a hint of at most 3 words.

---

## 9. Sound and warnings

`CONFIG.LAB.SOUND_WARN`: `"3d"` (default, DECISIONS), `"flat"` (single-client, not positioned) or `"both"` (tests only). The only recorded dedicated-server test had positioned events silent on a loose addon, so both sets of events are built.

| Name | Who hears it | When | Visual cue that is always there | Drawn by |
|---|---|---|---|---|
| `siren` | everybody | called, 10 s before the first shot | lamps on the AA guns, announcement | gunship |
| `whistle` | within blast radius + 400 | at the 105's trigger, 1.7 s before impact | falling tracer, edge arc | gunship |
| `drone` | outdoors under the orbit | every 2.4 s | the aircraft, icon | gunship |
| `tanknear` | nearest enemy tank within 600 / 1,200 / 1,800 | every 1.2 s, 100 u hysteresis | dust, exhaust, edge arc inside 600 | tank |
| `tankreload` | within 900 | shot + reload - 1 s | muzzle recoil | tank |
| `lock` | the man locking; the gunner | 0.5 s steps | sight mark; warning line | missile |
| `gsdown` | everybody | once | burning fall, announcement | gunship |

- 16 starts a tick for the whole server, 3 voices a man, order whistle, lock, siren, tanknear, drone. A queued whistle beats everything.
- Flat route: `ent.FireInput({ input: "StartSoundOnSingleClient", value: slot })` on one `cf_snd_<name>` per event. Positioned route: `StartSound` on a mover from `cf_snd3d_<name>_<n>`.
- The price of one `FireInput` is not measured. The lab measures it.
- `CONFIG.SOUND.EVENTS[name] = { pool, gap, r, pr }`; every name must exist in the addon's sound event file (checked by a test).

---

## 10. Server events (WarfareMode, contract 1.1)

Profile proposed to the plugin: `Id` coldfront, `Maps` mg_coldfront, `Command` cf_evt, `Script` cf_script, inputs `cf_srv_on` and `cf_srv`, `MailPrefix` `cf_mail.`, features skins, shop (the word for `wear`), credits; `Keys` rifleman, sniper, support, crew.
The plugin source and its config stay out of this repo; the amounts below are a **proposal for the server's credit file**. The map sends names and counts, never amounts, and an unknown name pays nothing.

```js
srvEvent(p, name, count = 1)     // 27_server. Dropped unless: plugin answers and has "credits", p is human, on a side, name in CONFIG.SERVER.EVENTS, round running (roundwon excepted)
```

| Event | Sent when | Credits (kill 6, flag 24, aircraft 30) | Cap a round |
|---|---|---|---|
| `kill` / `killbot` | enemy killed by any means, also from a vehicle | 6 / 3 | - |
| `assist` | 40+ damage in a kill, or the driver when his MG gunner kills | 3 | - |
| `capture` | each man on foot in the circle at the flip | 24 | - |
| `defend` | on top of a kill within 450 u of an own flag | 6 | - |
| `aircraft` | the last hit on a gunship | 30 | - |
| `airassist` | 20 % or more of its HP, not the last hit | 12 | - |
| `tank` | the last hit on a tank, crewed in the last 20 s | 24 | - |
| `tankassist` | 20 % or more of its HP, not the last hit | 9 | - |
| `repair` | each full 25 % of a friendly tank's HP restored by hand, after enemy damage | 6 | 30 |
| `resupply` | as monsoon | 3 | 30 |
| `roundwon` | as monsoon: on the winning side 120 s, not AFK | 30 | - |

- A crew's deaths in a destroyed vehicle count as `kill` each. A tank worth 24 plus two men is 36, one and a half flags, for two to five hits.
- No event for gunner kills beyond `kill`: a good sortie already pays. The per-minute cap of the plugin (120) holds it.
- An empty tank pays nothing: "crewed in the last 20 s" stops farming parked ones. Damage by the own side never counts.
- `repair` counts only HP that an enemy took, so two friends cannot pump it.
- Without the plugin: no credits and no bought skins; every feature of the map works.

---

## 11. CONFIG

One file per system, no file overrides another. Start values: DECISIONS, then g1-g3, then r6. Units in the comment of each line. Tests may overwrite CONFIG before the script starts.

| Block | File | Keys |
|---|---|---|
| `NAME, TAG, PREFIX, SCRIPT, HUDENT, PARAMS` | 00 | names of section 13 |
| `POOL` | 00 | `BOOM 16, TRACER 24, MUZZLE 8, SHELL 24, ROCKET 12, MISSILE 4, PICKUP 6, MINE 20, SMOKE 6`; must equal the map's counts (12.4) |
| `PERF` | 00 | `LINE 60, SHED_UP 5, SHED_DOWN 4, WINDOW 32` |
| `LAB` | 01 | section 16 |
| `FLAGS, TICKETS, PHASE, WAVE, SAFE, DIRECTOR, AFK` | 02 | `CAP_WORK 48` man-seconds, 4 men count; `BASE 150, PER 22, BLEED` |
| `CLASSES, KITS, STREAK, CRATE, AID, SKINS, BIPOD` | 03 | rifleman, sniper (5), support (4) |
| `SERVER` | 04 | section 10 |
| `TANK` | 05 | below |
| `GUNSHIP` | 06 | g1's block: `ORBIT TIME RULES HIT HP RIFLE TANK_MG FLARES GUNS SEAT ZOOM CRASH AI` |
| `LAUNCHER, MISSILE, AA, MINE, REPAIR, BLAST, PROJ` | 07 | g2's and g1's numbers |
| `HUD` | 08 | `BUDGET 64, COPIES 8, BYTES 12500, READY 4, SIGHT {FOCAL 720, STEP 12}, SKIP []` |
| `SOUND` | 09 | `STARTS 16, VOICES 3, EVENTS` |

```js
CONFIG.TANK = {
  BOX: { L: 300, W: 146, H: 105, DECK: 62 }, RING: [5, 0, 62], TRUNNION: [48, 18], BARREL: 232,
  DRIVE: { STREET: 300, ROAD: 400, FIELD: 240, REV: 150, SLOW: 110, ACC: 170, BRAKE: 420, COAST: 200, PIVOT: 45, WFAST: 36, WACC: 110, WSTOP: 260, TURN_DROP: 0.6, ASSIST: 25, SKIN: 4 },
  FIT: { TAU: 0.06, VZ: 260, VP: 90, SINK: 4 },
  TURRET: { YAW: 50, UP: 18, DOWN: 8, PITCH: 37.5, ON: 0.7, REST: 120 },
  GUN: { RELOAD: 5, V: 4500, G: 300, R0: 110, R1: 260, DMG: 110, EDGE: 20, FAR: [2800, 4500, 0.4], BASE_MAX: 1500 },
  COAX: { ON: false, DMG: 20, RPS: 10, CONE: 0.014, HEAT: 4, COOL: 3 },     // not in DECISIONS: off until asked
  MG: { DMG: 24, RPS: 10, CONE: 0.012, HEAT: 5, COOL: 3, GUNSHIP: 0.5 },
  HP: 1000,
  DMG: { rack: { front: 200, side: 340, rear: 500, top: 340 }, class: { front: 250, side: 340, rear: 500, top: 340 }, shell: { front: 340, side: 500, rear: 1000, top: 500 },
         mine: 400, g105: 500, g105near: 200, g40: 60, he: { front: 40, side: 40, rear: 60, top: 60 }, fire: 15 },
  LIMP: { STOP: 3, SECS: 8, K: 0.35, UNDER: 0.5 },
  RULE: { FIRST: 45, RESPAWN: 100, SECOND: 0.40, IDLE: 90, WRECK: 45, WRECK_PRESS: 2 },
  MEN: { HURT: 140, KILL: 200, CREEP: 20, CHAIN: 6, STEP: 24, EJECT: 0.75, RUN: 0.4, SKIN: 2 },
  CAM: { PIVOT: 130, TOWN: [420, 100], OPEN: [520, 110], RET: 0.3, EASE: 1.5 },
  BAY: { R: 220, RATE: 0.12 }, AI: { ON: false },
};
```

---

## 12. LAYOUT: what the generator hands over

The generator writes `out/layout.json` and `out/grids.json`; the build bakes both into `const LAYOUT`. The left column is the script's key, the right one the design key in [layout_schema.md](../tools/layout_schema.md). Positions are `[x, y, z]` with z on the ground.
Everything measured from a model comes from `parts.json`, never typed into CONFIG.

### 12.1 Keys

| Key | Shape | From |
|---|---|---|
| `version` | 1 | - |
| `map` | `{ bounds: [x0,y0,x1,y1], poly: [[x,y]..], lobby_z, park_z, sky_z }` | `boundary` |
| `datum` | number | `datum` |
| `flags` | `[{ id: "a", letter: "A", name, pos, r, poly?, spawns: [[x,y,z,yaw]..8], pole }]` west to east for ties | `flags` |
| `mirror`, `links` | `{ a: "e", b: "d" }`, `[["a","b"]..]` | same |
| `bases` | `{ w: { at, spawns: [[x,y,z,yaw]..16+], poly, sanct: { pos, r }, lobby: [[x,y,z,yaw]..32] }, e: {..} }` | `bases` |
| `tanks` | `[{ id: "w1", side: "w", at, yaw }, { id: "w2", .. }, e1, e2]` two parks a side, 340 u apart | `tank_parks` |
| `bays` | `[{ id, at, r, side }]` side "" = both | `repair` |
| `racks` | `[{ id, at, yaw, kind: "at" or "aa", side: "w", "e" or "", flag: "a" or "" }]` | `racks` |
| `aa` | `[{ id, at, yaw, kind: "zu23" or "rh202", arc: [min,max] }]` | `aa` |
| `orbit` | `{ c: [0,0], r: 3200, h: 3200, lap: 60, dir: 1 }` h over `datum` | `orbit`; null = these defaults |
| `crash` | `[[x,y,z]..]` 3-8 places outside the circles where the gunship may fall | new |
| `kits`, `aid` | `[{ at, side, flag }]`, `{ a: [x,y,z] }` | new |
| `roads` | `{ nodes: [[x,y,z]..], edges: [[i,j,width,class]..], loops: [[i..]..] }` tank roads only | `roads` with `tank`, `tank_routes` |
| `roofs` | `[[x0,y0,x1,y1,z]..]` coarse boxes for "is he outdoors" (drone sound, bots) | `buildings`, `canopies` |
| `models` | `{ tank_w: { seats, exits, muzzle, mg, exhaust, skins }, gunship_w: { eye, guns, props, engines }, aa_w: { trunnion, muzzle, seat, sight }, .. }` | `parts.json` |
| `pools` | `{ boom: 16, .. }` the counts in the map | generator |
| `skins`, `precache` | as monsoon | - |
| `grid` | 12.3 | bake |

The tank park lies **inside** its sanctuary (DECISIONS "Design approved"; the first version of this plan said outside), and no enemy tank road enters a base polygon.
The converter from the design file is `tools/export_layout.py` (DECISIONS calls it `layout_export.py`).

### 12.2 Checks the generator must pass (the script trusts them)

Tank ground has no step of 24-44 u within 200 u; no drop over 24 u without a 44 u parapet; one drivable level per cell; bollard lines and doors are solid in the tank grid; every park, bay and road node has clearance 77 or more; every spawn is a free standing hull; `pools` equals `CONFIG.POOL`.

### 12.3 Grids

```json
{ "clear":  { "cell": 32, "x0": -6016, "y0": -5024, "nx": 377, "ny": 315, "enc": "u8", "data": "<base64>" },
  "height": { "cell": 64, "x0": -6016, "y0": -5024, "nx": 189, "ny": 158, "enc": "u16", "base": -4096, "step": 0.25, "data": "<base64>" },
  "surf":   { "cell": 64, "x0": -6016, "y0": -5024, "nx": 189, "ny": 158, "enc": "c1", "data": "0012.." } }
```

- Values belong to **nodes** at `x0 + i * cell`, row by row from `y0` up. All grids cover the play area plus 400 u.
- **`tank_block`** is the fine raster behind `clear`: 4 u cells, a cell is blocked when anything a tank cannot pass rises more than 24 u over the ground there (walls, houses, wagons, trunks, bollards, parapets, water deeper than 44 u, `blocked`, `flags.tank = none`, the outside). It stays in `out/` for pictures and tests and is not shipped.
- `clear` = signed exact distance from the node to the edge of `tank_block`, rounded to 1 u, limited to -64..191, stored as value + 64 in one byte.
- `height` = tank ground (road decks, not the stream under a bridge): little-endian 16 bit, z = base + step x value. Kerbs of 8-12 u stay in; nodes inside solids take the nearest free height.
- `surf` = one character per node: 0 field, 1 street, 2 open road, 3 yard, 4 ford, 5 no-go for tanks but not for men, 6 water too deep to ford (a tank wades it slowly).
- Since 24 Dec a drop is not in `tank_block` (holes, trenches, banks, quays: SCRIPT_TANK.md "Holes and drops"). `fine` = `{ cell: 16, n, enc: "u8", data }`, 30 bytes a patch: u16 index of its cell in `height`, u16 lowest height (as in
  `height`), u8 step in 1/4 u, 5 x 5 values of one byte, row by row. A grids file without it works as before. About 40 bytes of text a patch.
- Size: about 270 KB of text at 12,000 x 10,000 u, about 200 KB at 10,000 x 8,000 with the same margin. The largest shipping script that was playtested is 1.7 MB. The decoder is our own (no `atob` in cs_script) and runs once at load.
- `groundZ(x, y, zRef)` uses `height` on tank ground and one trace elsewhere.

### 12.4 A layout without a part

Missing `grid`, `tanks`, `aa`, `racks` or `orbit` switches that system off with one log line. The script must start on a map that has only flags, bases and spawns.

---

## 13. Entity names

`<s>` = w or e, `<f>` = flag id a-e, n counts from 1. Class names are the default; the lab may change the hull row.

| Name | Class | Count | Note |
|---|---|---|---|
| `cf_script` | point_script | 1 | `maps/scripts/mg_coldfront.vjs` |
| `cf_hud`, `cf_hud_2` .. `cf_hud_8` | custom_hud_layout | 8 | |
| `cf_params` | info_map_parameters | 1 | |
| `cf_spawn_<s>_n`, `cf_lobby_<s>_n`, `cf_flagspawn_<f>_n` | info_target | 16+, 32, 8 | positions; also in LAYOUT, which wins |
| `cf_flag_<f>`, `cf_pole_<f>`, `cf_flagcloth_<f>` | info_target, prop_dynamic, prop_dynamic | 5 each | the cloth travels on its mast (`src/60_conquest.js`); without it only the mast's skin changes |
| `cf_tank_<s><1-2>_hull` | by `LAB.HULL_FORM` | 4 | |
| `cf_tank_<s><1-2>_turret`, `_barrel`, `_roof_mg`, `_track_l`, `_track_r` | prop_dynamic, not solid | 20 | turret solid only if the lab asks |
| `cf_tank_<s><1-2>_wreck` | prop_dynamic | 4 | parked below the map |
| `cf_tank_<s><1-2>_cam`, `_dust`, `_snd` | info_target, info_particle_system, point_soundevent | 4 each | `_cam`: spawnflags 2 (always sent to clients), else the picture may lag behind the hull |
| `cf_gunship_<s>_body`, `_prop1` .. `_prop4`, `_guns` | prop_dynamic | 12 | propellers and guns parented to the body in the map |
| `cf_gunship_<s>_wreck_tail`, `_wreck_wing`, `_wreck_engine` | prop_dynamic | 6 | |
| `cf_gunship_cam`, `cf_gunship_smoke`, `cf_gunship_fire`, `cf_gunship_flare_n` | target, particles | 1, 1, 1, 6 | `cf_gunship_cam`: spawnflags 2 |
| `cf_aa_n_base`, `_mount`, `_guns`, `_belt`, `_lamp` | prop_dynamic, light | 2 each | n = index in `LAYOUT.aa` + 1 |
| `cf_rack_<id>`, `cf_rack_<id>_t1` .. `_t3` | prop_dynamic | per rack | tubes shown one by one |
| `cf_shell_n`, `cf_rocket_n`, `cf_missile_n`, `cf_pickup_n`, `cf_mine_n` | prop_dynamic | `POOL` | parked |
| `cf_fx_boom_n`, `cf_fx_smoke_n`, `cf_fx_muzzle_n`, `cf_fx_tracer_n` | info_particle_system; tracers prop_dynamic as in monsoon | `POOL` | |
| `cf_snd_<event>`, `cf_snd3d_<event>_n` | point_soundevent | 1, 4 | |
| `cf_cache_n` | prop_dynamic | up to 64 | uniform models loaded for SetModel |

Script inputs: `cf_srv_on`, `cf_srv`. Script entities made at run time: none by default (`Entities.Spawn` is experimental; only the crate uses it, as in monsoon).
Networked entities of the script: about 350 with 12 racks (counted from this table, targets left out); the target for the whole map is 1,200.

---

## 14. Ledger

Gates (DECISIONS and g4): base 1.4 ms and all-in 2.3 ms, median, `node --jitless`, 64 humans; 400 engine calls a tick on average, 800 in the worst tick; 15 traces base, 40 all-in; 64 HUD writes. "ms" below is script time in jitless Node and is a **target**, not a measurement.
Average = 64 humans, 46 on foot, 10 dead or in the briefing room, 8 seated: 2 a tank in 2-3 tanks, one gunner, one AA gun.

| Module | ms | Calls avg | Calls worst | Traces avg | Traces worst |
|---|---|---|---|---|---|
| roster, phases, events | 0.06 | 55 | 90 | 0 | 0 |
| input, on foot and dead | 0.15 | 95 | 140 | 0 | 0 |
| prompts and holds | 0.25 | 12 | 40 | 0.3 | 4 |
| flags, tickets, waves, safety | 0.07 | 4 | 60 | 0 | 2 |
| classes, streak, crate, server, skins | 0.06 | 6 | 60 | 0.5 | 2 |
| director, AI | 0.04 | 4 | 20 | 1 | 4 |
| briefing | 0.12 | 0 | 0 | 0 | 0 |
| fixed AA guns | 0.18 | 18 | 24 | 2 | 3 |
| HUD on foot, queue, guard | 0.36 | 22 | 64 | 0 | 0 |
| effects, tracers | 0.03 | 8 | 30 | 0 | 0 |
| perf, dispatch | 0.02 | 2 | 2 | 0 | 0 |
| **Base** | **1.34** | **226** | **530** | **4** | **15** |
| tanks: solve, fit, turret, seats, 2.5 moving / 4 | 0.45 | 78 | 124 | 5 | 8 |
| tanks: men pushed (g3's rules: 75-320 us in a tick with 5 men touched, so rare ticks) | 0.05 | 2 | 20 | 0.5 | 8 |
| gunship: clock, seat, guns | 0.14 | 16 | 22 | 1.5 | 3 |
| projectiles, blast, missiles, launchers, mines | 0.16 | 14 | 60 | 3 | 16 |
| vehicle cards and sights | 0.10 | in the 64 | in the 64 | 0 | 0 |
| warnings and sound | 0.03 | 3 | 16 | 0 | 0 |
| **All-in** | **2.27** | **339** | **772** | **14** | **50, cut to 40** |

- There is almost no room in the milliseconds (0.03 of 2.3). A part that goes over its row gives something up inside its own row.
- **The trace limit is enforced.** `trace(kind, ...)` in `10_util` counts. Over 40 in a tick, cover traces of `blast`, exit tests, tank safety spheres and AI lines wait for the next tick, in that order. Projectiles and triggers never wait. The rows of all modules peaking together would be 50.
- In real time (IRONFRAME's in-game prices: line 21 us, sphere 16, player hull 17, Teleport 3, moved prop with maths 9-13): g4 expects about 2.5 ms base and 3.8 all-in against the 4 ms target. **No reserve.** If the first real `perf` line shows a base over 2.5 ms, start with one tank a side.
- Per crew seat at most 0.06 ms: one aim trace every 2nd tick, sight text at 16 Hz.
- Perf line once a minute: `[cf] perf: avg 2.1 p99 5 max 8 | <2 .. >12 histogram | calls key 95 move 40 trace 14 hud 22 fire 9 | men foot/seat/dead | top 5 modules | shed 0`. `!bench` (admin list) prints one line at once.

---

## 15. Tests

Everything below is "simulated". One mock at a time, each under 2 minutes, below-normal priority. A mock that may run longer goes under the hang watchdog.

**Stand-in engine** (`test/mock.mjs`), beyond monsoon's:
- **Box world**: `{ at, size, yaw, z0, z1, tag }` oriented boxes plus the height grid. `TraceLine`, `TraceSphere`, `TracePlayer`, `TraceBox` hit boxes, ground, men (32 x 32 x 72), solid entities at their moved pose. `startedInSolid` is right.
- Men walk with a real 32 u hull: they slide along boxes, step 18, fall. A man inside a hull or a wall at the end of a tick is an error.
- `Move` takes effect at the end of the tick; `Teleport` at once. Moving a part twice in a tick is an error.
- Counts every call by kind, per tick. Unknown names, unknown FGD inputs, deprecated calls and top-level duplicates fail.
- `slowclient`, `nohud`, `noplugin`, `nogrid` switches.

**Synthetic layout** (`test/layout_synth.mjs`), so nobody waits for the map: 6,000 x 4,000 u, a street grid of 300 u gaps, 420 u streets with 520 u corners, one square of 1,400 u, one 440 u bridge, a 260 u gate, a 300 u wagon gap, a bollard lane of 120 u, one 12 u kerb, one ramp of 20 deg, field with trunks; 5 flags, 2 bases, 4 tank parks, 2 bays, 6 racks, 2 AA guns, the orbit, 3 crash places. It writes the exact JSON of section 12, grids included, with the same bake function the generator will use as its test case.
When the real `out/layout.json` exists, every scenario runs on both.

| Test | Owner | Proves |
|---|---|---|
| `test_tank` core | tank | g3's templates: no overlap over 10 u, no stuck tank, minimum widths; kerb and ramp limits; push rules 1-10 with 20 men; two tanks; box faces against brute force; `solve` + `fit` median 45 us or less jitless |
| `test_tank` apply | tank | A: one Move per part and tick, continuous angles, silence when parked. E: follows a body that lags and is pushed |
| `mock tank` | tank | enter, swap, exit in every wall position, driver quits, crew dies, wreck in a street, respawn on an occupied park, second tank at 40 % |
| `test_gunship` | gunship | pose is continuous over the hour, hits against brute force, arcs, missile hit rate with and without flares, rifle cap for 32 shooters |
| `mock gunship` | gunship | token, call, siren 10 s before the first shot, gunner quits in every phase, shot down, round ends in the air, never two in the sky, 3 a side |
| `test_weapons` | weapons | one stepping loop, no tunnelling at 4,500 u/s, face table, lock and lose, back-blast, wall at the nose |
| `mock weapons` | weapons | rack, fire by both detectors without a double, drop at death, rifle back with its rounds, mine under a friend, repair cap, AA overheat |
| `test_hud` | hud | contract against xml and css, bytes per copy with the longest texts, no id without a rule |
| `mock hud64` | hud | 64 humans, mass deploy, reset, late join: never over 64 writes, priority 0 in its tick, nothing older than 32 ticks |
| `mock base` | base | churn, restart, edge, reload, server, classes, weapons, safety; 3 active flags under 20; crews do not capture |
| `mock all` | base | 64 humans, 600 s, all systems: gates of section 14, every feature exercised |
| `bench` | base | `node --jitless`: median, p95 and calls per module against the ledger |
| `sim_balance` | base | win 45-55 %, bleed 20-25 % of losses, gunship shot down 35-45 %, tank life 90-240 s, no source over 40 % of kills |

Done for a part: its tests, `mock base` still green with it, `python create/test/api.py --strict --check <built script>`, `sh create/test/tscheck.sh <built script>`, its ledger row measured and written into its doc.

---

## 16. What waits for the CS2 lab

One block, `CONFIG.LAB`. Each value has working code behind it before the lab runs, so a result is a changed word, not a rewrite.

| Switch | Default | Other values | Question that decides |
|---|---|---|---|
| `ARCH` | `"A"` | `"E"` | does a scripted hull move smoothly among men at 64 tick |
| `HULL_FORM` | `"h7"` prop_physics_override, flags 9226 | `"h6"`, `"h3"`, `"h1"`, `"h5"` (g3 section 6.2) | men are not caught, bullets stop, the prop is drawn. Read by the **generator** too |
| `BULLETS` | `"none"` | `"impact"`, `"ray"` | sparks and "tink" only: does `OnBulletImpact` name the hull. No damage depends on it |
| `TURRET_MOUNT` | `"move"` (world pose each tick) | `"parent"` | does a separate turret trail the hull |
| `PAWN_RIDE` | `"teleport"` | `"parent"` | exposed roof gunner: shake, hit boxes in the right place |
| `ZOOM` | `"scope"` (hidden scoped weapon) | `"dolly"` (camera moves in), `"none"` | does a held scope change the FOV under a custom camera |
| `LAUNCHER.TRIGGER` | `"both"` | `"gunfire"`, `"poll"` | does the neutered shot call `OnGunFire` |
| `LAUNCHER.HANDS` | `"weapon"` (four shotgun classes) | `"fixed"` (tripod guns at the flags) | is the model right in the hands, is it stable |
| `LAUNCHER.SLOT` | `"store"` (rifle put away) | `"add"` | does the slot edit in weapons.vdata work |
| `SOUND_WARN` | `"3d"` | `"flat"`, `"both"` | positioned events from a packed, Workshop-mounted build on the dedicated server |
| `KEY_MASK` | `false` | `true` | does one key call accept several keys |
| `TRACK_ANIM` | `"skin"` (8 phases) | `"none"` | price and look of material changes at speed |
| `TANKS` | `2` a side | `1` | real script time |
| `GRID_WATCH` | `true` | `false` | the safety sphere; off once the map's grid is trusted |

Also measured there: price of `FireInput`, of a `Move` with six parts, of one HUD call; real script time with 64 stand-ins; and whether a chase camera clips into the own hull.
Lab files are never copied into `src/`; its results come back as a value here and a line in DECISIONS.

---

## 17. Build order

1. **Base first**: `00`, `01`, `10`, `12`, `13`, `90` with the registry, the mock with the box world, `layout_synth.mjs`, `build_script.mjs`. Everything else depends on this and nothing else.
2. **In parallel**: tank (`11`, `31` need nothing from step 1), gunship (`gsPose`, `gsHit` likewise), weapons (`43` pure), hud (`70`, `cf_hud.py`), base (`20`-`29`, `60`, `62`).
3. **Joining**: `30_vehicle` (tank part) before `40_gunship`'s seat; `43_proj` before the tank's gun, the AA guns and the gunship's guns. Until then each part tests against the signatures above with a stub of at most 20 lines in its own test file.
4. **All-in**: `mock all`, bench, balance, then review.
5. AI tank driver and AI gunner last, and only if the budget allows.

Stub rule: a module asks `typeof vehHit === "function"` nowhere. Missing parts are absent files; the build adds `tools/stubs.js` (no-op versions of section 5's calls) for every file that is not there and prints which.

---

## 18. Open points

For skink52 (each has a working default):
1. **Coaxial MG** for the driver: not in DECISIONS, off. Without it a tank alone is weak against one man beside it.
2. **How the gunship is earned**: one token for a streak of 6 or a flag capture. The alternative is one timed sortie a side.
3. **Credits** for `tank` 24, `tankassist` 9, `airassist` 12: proposals for the server's file.
4. **SUPPORT limit** 4 a side as in monsoon; r6 suggests 5.

For the layout workflow:
5. `crash`, `roofs`, a second tank park a side and the three grids are new keys. A design with `orbit: null` gets the default circle.
6. The AA guns are "zu23" or "rh202" by looks only; both have the same numbers.

Risks:
- The time budget has no reserve (section 14). First lever: one tank a side; second: sights at 8 Hz; third: AA guns' sight at 16 Hz.
- The bake decides what a wall is. If the map changes without a new bake, tanks drive through it; `GRID_WATCH` and a check of the map's date against the grid's cover that.
- An exposed gunner on a moving hull is the least known piece. Fallback: hidden like the driver, hull damage only; the roof seat then loses its weakness and gets a smaller arc.
- Timings of 22 Dec were taken on a busy PC and scatter by a factor of 2-3. The two ranges do not overlap (g3 at most 154 us, the lab at least 224), but g3's figure is without the ground fit. `bench` repeats both.
