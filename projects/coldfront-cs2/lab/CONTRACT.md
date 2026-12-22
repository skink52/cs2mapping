# mg_tanklab: build contract

A small lab addon that settles experiments E1-E10 of `D:/work/warfare3/research/r1_vehicles.md` section 5 in one CS2 session, plus a
gunship probe G1-G7. Its tank solver (`src/tank_core.js`) is meant to become the real map's module.
AI-generated (Claude) for skink52. **Nothing here has run in CS2. Every number and rule is "simulated" or "proposed" until seen in game.**

Three builders work from this file without talking. If this file is wrong, fix your own side in the least surprising way and write the
difference in your closing report. Do not change another builder's file.

**Section 12 holds the changes made after three reviews (22 Dec 2026). Where it differs from an earlier section, section 12 is right.**

## 0. Rules and ownership

| Builder | Owns (writes only these) |
|---|---|
| **A: solver** | `src/tank_core.js`, `src/apply_a.js`, `src/apply_e.js`, `test/core.test.mjs`, `test/yard_drive.test.mjs`, `test/apply.test.mjs` |
| **B: lab** | `src/lab_seats.js`, `src/gunship.js`, `src/lab_exp.js`, `src/lab_main.js`, `tools/build.mjs`, `test/lab_mock.mjs`, `test/lab.test.mjs` |
| **C: map** | `map/make_map.py`, `map/make_look.py`, `test/mock_world.mjs`, `test/world.test.mjs`, `tools/bake_grid.mjs`, `out/grid.json`, `tools/read_log.py`, `OPERATOR.md` |
| **frozen** | `CONTRACT.md`, `tools/make_yard.py`, `yard.json`, `entities.json` |

- Write only under `D:/work/warfare3/lab`. `C:/source1/cs2mapping` ("REPO") is read-only, bytecode included: run its Python with
  `PYTHONDONTWRITEBYTECODE=1`. Copied code gets a comment naming the source file and commit (section 10).
- No CS2 launch, no resourcecompiler, no deploy, no job over about 1 minute of CPU, no commit.
- Script calls are looked up with `python REPO/create/test/api.py <word>` or `--members <Class>`, never from memory. No deprecated call
  (`Console.ServerCommand`, `Entities.FindByName`, not the `Instance.*` ones).
- No personal details. Plain JS, no `import` / `export` in `src/`; the build adds one import from `"cs_script/point_script"`.
- `Instance.SetNextThink` is the first statement of the think. Every system runs inside `guard(name, fn)` (try/catch, one log line per
  name per 5 s).
- Units u, seconds and degrees at every interface; radians only inside functions. x forward, y left, z up. Yaw + = left
  (counter-clockwise). Engine pitch + = nose down, roll + = right side down (Source). **Gun pitch is the exception: + = muzzle up**;
  convert only when making angles.

## 1. Files, build, gates

```
yard.json, entities.json   frozen data        python tools/make_yard.py [--check] [--fgd]
src/*.js  ->  out/mg_tanklab.js               node tools/build.mjs [--auto N] [--check]
map/make_map.py -> out/mg_tanklab.vmap        map/make_look.py -> out/content/...
```
`tools/build.mjs` (B) writes, in this order: the import line; `const YARD = ...;` `const GRID = <out/grid.json, or null when missing>;`
`const BUILD = { version, autostart: N };` then `tank_core, apply_a, apply_e, lab_seats, gunship, lab_exp, lab_main`. JSON is minified.
`--auto N` runs `!auto` N seconds after the first player or bot is in (default 0 = off). `--check` fails when the file on disk is stale.
All files share one scope, so each declares exactly one top-level name: `TankCore`, `ApplyA`, `ApplyE`, `Seats`, `Gunship`, `LabExp`
(`const X = (() => { ...; return { ... }; })();`). `lab_main.js` may declare more, all prefixed `lab` / `LAB`.

Node tests load a source without exports like this (keep the helper in your own test file):
`const TankCore = new Function(fs.readFileSync(p, 'utf8') + '\n;return TankCore;')();`

Gates. All must pass before anyone says done:
```
python tools/make_yard.py --check
node test/core.test.mjs; node test/yard_drive.test.mjs; node test/apply.test.mjs; node test/world.test.mjs
node tools/build.mjs; node test/lab.test.mjs
python C:/source1/cs2mapping/create/test/api.py --strict --check D:/work/warfare3/lab/out/mg_tanklab.js
sh C:/source1/cs2mapping/create/test/tscheck.sh D:/work/warfare3/lab/out/mg_tanklab.js
```
Each test prints one line per check and exits 1 on a failure. A test that needs another builder's missing file prints `SKIP <file>`,
exits 0, and its owner says so in the report.

## 2. `TankCore` (builder A)

Pure: no engine names, no `Date`, no `Math.random`. Same input, same output. No large allocations per tick.

```
TankCore = { DEFAULTS, makeConfig(over), makeTank(id, cfg, pose), solve(tank, input, dt, world), driveModel(tank, input, dt),
  planeFit(samples), aimTurret(tank, aimPoint, dt), applyRecoil(tank, dirWorld),
  basis(angles), anglesOf(basis, near), toWorld(pos, B, p), toLocal(pos, B, p), turretPose(tank, visual), muzzle(tank),
  separateTanks(tanks, world), pushPlayers(tank, players, dt, now, probe), hitTank(tank, p0, p1, r), hitTanks(tanks, p0, p1, r, ignoreId),
  exitSpots(tank), findExit(tank, fits, world), makeGridWorld(grid), makeTraceWorld(io), makePath(points), autopilot(tank, path, opt, dt) }
```
Vectors are `{x,y,z}`, angles `{pitch,yaw,roll}`. `pose` = `{pos, yaw, pitch?, roll?}`. A basis is `{f,l,u}`, unit vectors (monsoon `angleBasis`):
`f=(cp cy, cp sy, -sp)`, `l=(sr sp cy - cr sy, sr sp sy + cr cy, sr cp)`, `u=(cr sp cy + sr sy, cr sp sy - sr cy, cr cp)`.

### 2.1 Config: `makeConfig({...})` deep-merges over a copy of `DEFAULTS`

```
hull: {x0:-142, x1:144, y:66, z0:0, z1:90}         // collision box, from YARD.sizes[size].hull
ring: [-10,0,88]                                    // turret ring in the hull frame, from YARD.sizes[size].ring
turret: {x0:-49, x1:49, y:40, z0:0, z1:36, trunnion:[38,0,18], barrel:112}    // the barrel is in no collision box
mass:1, vmaxRoad:330, vmaxField:240, vmaxRev:140, accel:120, brake:350, coast:90, slowMul:0.4
pivotRate:40, topTurnRate:22, yawAccel:120, turnDrag:0.25, gauge:104
grav:200, climbMax:32, step:26, stepBase:20, bridge:30, edgeDrop:72, edgeProbe:100, dropOff:40
cols:[-126,-63,0,63,126], trackY:52, look:0.10, lookMax:24, contactW:4
hW:16, hAccMax:1400, fall:800, pW:12, pAccMax:600, pRateMax:90, tiltMax:40
turretRate:35, gunUp:18, gunDown:8, gunRate:25, stab:true, fusedGun:true
vis: {w:9, zeta:0.35, accelPitch:2.0, brakePitch:2.5, turnRoll:1.2, max:4, recoil:22}
wallZ:[44,84], slipMax:3
push: {range:260, half:16, tall:72, crushFrom:120, dmgMin:40, lethalAt:220, cooldown:0.8, deckV:60, dropMax:200, skin:2}
```
Second profile for `!tune fast` (from r6): road 400, field 290, reverse 180, accel 220, pivotRate 45, topTurnRate 35, turretRate 40.
Both sets are proposals. For the `monument` size also `cols:[-114,-57,0,57,114]`.

### 2.2 State and input

```
Input = { throttle:-1..1, steer:-1..1 (+ = left), brake:bool, slow:bool, aimPoint:{x,y,z}|null, surface?:'road'|'field' }   // default road
Tank  = { id, cfg, team, pushOn, noCrush,         // the last three are set by the lab
          pos:{x,y,z}, yaw, pitch, roll,          // COLLISION pose: the hull model's origin, on the ground plane
          v,                                      // speed along the hull, u/s, + forward
          w,                                      // yaw rate, deg/s, + left
          vz, pitchV, rollV,                      // spring speeds (u/s, deg/s)
          tyaw, tyawV, gpitch,                    // turret yaw relative to the hull, its speed, gun pitch (+ up)
          vis:{p,r,z,pv,rv,zv},                   // visual offsets and their speeds
          trackL, trackR, distL, distR,           // track speeds u/s, distance travelled u (texture, wheels, sound)
          grounded, air, edge,                    // bools
          blocked:''|'wall'|'step'|'edge'|'slope'|'tank', impact, contacts:[], tick, out }
Contact = { kind:'wall'|'step'|'edge'|'tank'|'deck', lx, ly, x, y, z, other?:id }
out = { pose:{pos,angles,basis}, visual:{pos,angles,basis}, turret:{pos,angles,basis}, turretVisual:{pos,angles},
        muzzle:{pos,dir}, trackL, trackR, vel:{x,y,z}, contacts, blocked, impact, prev:{pos,yaw} }
```
`solve` changes `tank`, fills and returns `tank.out`. It clamps `dt` to 0..0.05 and does nothing for `dt <= 0`. `impact` is the speed lost
this tick to a wall, step or tank (else 0); the lab turns it into sound and shake.

### 2.3 World interface

```
World = { name:'grid'|'trace'|'mock', stats:{ground, blocked, sweep, traces, hits},
  ground(x, y, zRef)          -> z of the surface nearest under zRef+128, or NaN when there is none above zRef-128
  blocked(x, y, z)            -> true when the point is inside something a vehicle can't enter
  sweep?(ax,ay,az, bx,by,bz)  -> 0..1, first hit fraction (1 = clear). Missing: the core samples blocked() every 8 u
  clearance?(x, y)            -> lower bound of the distance to the nearest wall. Missing: treated as 0 }
```
Vehicles are never part of the world; tank against tank is `separateTanks`.

**`makeTraceWorld(io)`, the lab's first world.** `io.trace(ax,ay,az, bx,by,bz) -> {hit, fraction, z, solidStart, isWorld}` comes from
`lab_main` (`Instance.TraceLine`, `ignorePlayers: true`). When the hit is a vehicle part or another dynamic prop, `io.trace` traces on past it,
at most 3 times, with the hit entities ignored; `isWorld` is false if that happened. `ground` traces from `zRef+128` down to `zRef-128`; if it
starts in solid, again from `zRef+40`; still in solid = a wall: return `zRef+129`, which the step rule refuses. Results are cached in a `Map` keyed by 8-u cell and 128-u height band. Sample at the CELL CENTRE, so the
answer depends on the cell only. Never cache when `isWorld` is false. Over 40,000 entries: clear. `blocked` is a 1-u trace, `sweep` one trace, neither cached.
Columns follow each other's path, so a tank driving straight should need about 2-4 new ground traces a tick.

**`makeGridWorld(grid)`, the game's world.** Reads the format of section 6. `ground`: bilinear over the four cell centres when they differ by
at most 20, else the nearest cell. A height above `zRef+128` is still returned (the step rule refuses it); below `zRef-128` gives NaN.
`blocked(x,y,z)` = nearest cell's height > z. Outside the grid: `ground` NaN, `blocked` true. One layer only: solids tagged `overhead` are not in the bake.

### 2.4 `solve`, step by step

1. **Slope.** `s` = the present basis `f.z` (sine of the climb, + = nose up).
2. **Speed.** Top speed `vm` = road, field or reverse, times `slowMul` when slow, times `1 - turnDrag*|steer|`; uphill in the direction of travel also
   times `clamp(1 - 1.2*|s|, 0.3, 1)`. Target `vt = throttle*vm`. Rate: `brake` when braking (then `vt = 0`) or when `vt` opposes `v`; `coast` with no throttle;
   else `accel*(1 - 0.6*|v|/vm)`, at least 25. Move `v` toward `vt` by `rate*dt`. Then add `-grav*s*dt` while the throttle is on or `|v| > 5`, but never past `vm*1.15`.
   No throttle, `|v| <= 5`, climb within `climbMax`: `v = 0` (the tracks hold). Steeper than `climbMax`: no uphill drive, gravity acts, `blocked = 'slope'`.
3. **Turn.** Limit `R = lerp(pivotRate, topTurnRate, clamp(|v|/vmaxRoad, 0, 1))`, times 0.6 in the air. `w` moves toward `steer*R` by `yawAccel*dt`. Steer left always means the
   hull turns left, in reverse too. `trackL = v - rad(w)*gauge/2`, `trackR = v + rad(w)*gauge/2`, `dist += track*dt`: in a pivot the tracks run against each other.
   Steps 2-3 are `driveModel`, shared with ApplyE.
4. **Candidate.** `yaw' = yaw + w*dt`; `pos' = pos + (cos yaw', sin yaw') * v*cos(pitch)*dt`, height unchanged.
5. **Ground samples.** For both tracks (`y = ±trackY`) and every column of `cols`: `G = ground(...)`, `zRef` = the hull's plane at that column. The leading column in the
   direction of travel also samples `look*|v|` u ahead and uses `H = clamp(that, G, G + lookMax)`; all others use `H = G`.
   - *Step*: leading column, `G - ground(stepBase u behind it) > step` -> refuse. Any column, `G - plane > bridge` -> refuse. (Kerb 24 passes, 32 is refused.)
   - *Drop*: a column whose ground is more than `dropOff` below the plane carries nothing. With carrying columns on both sides, leave it out of the fit (the hull bridges
     the gap). With three or more dropped columns at one end, use their real height (the tank tips). Otherwise use `plane - 12`. NaN = a drop of 999.
   - *Edge*: a leading column is more than `edgeDrop` down AND so is the ground `edgeProbe` further on -> refuse that direction, `edge = true`. So the 96-wide trench is
     crossed, a deep pit or cliff stops the tank, and the 64 dock lets it drop.
6. **Walls.** Skip when `clearance(pos') > 175`. Else sweep the four edges of the hull rectangle, in the hull's tilted plane, at height `wallZ[tick & 1]`; at both heights
   when `|v| < 40`. A hit makes a contact in hull coordinates.
7. **Resolve.** Take the first candidate with no refusal: (a) full; (b) full, shifted sideways away from the contact (`-sign(ly)`) by up to `slipMax`, and `v` loses 25 % a second (grinding along a wall);
   (c) move with the old yaw, `w = 0`; (d) turn only, `v = 0`; (e) nothing, `v = w = 0`. **Escape rule:** when the present pose is itself refused, accept any candidate with fewer or
   shallower contacts. A tank must always be able to get out. `impact` = the lost |v| when front or rear was refused.
8. **Plane.** Weighted least squares `z = c + m*x + n*y` over the kept samples (3 x 3 normal equations), three passes: weight 1, then `contactW` for samples more than 0.5 above the last plane
   (tracks ride on what is highest). Fewer than 3 samples or a singular matrix: falling, keep the tilt. Target pitch = `-atan(m)`, roll = `atan(n)`, clamped to `tiltMax`.
9. **Springs, no snapping.** Height: `a = hW²*(c - z) + 2*hW*(v*sin(climb) - vz)`, clamped to `-fall..hAccMax`; `vz += a*dt`, `z += vz*dt`. Pitch and roll: `a = pW²*(target - p) - 2*pW*pV`,
   clamped to `±pAccMax`, speed to `±pRateMax`. `air = z - c > 6`. Integrate in steps of at most 1/64 s so that every tick rate looks the same. Floor: when `z < c - 16`, add half of the excess per tick.
10. **Visual offset, never used for collision.** Second-order spring (`w`, `zeta`) toward `p = -accelPitch*(dv/dt)/accel` under power (nose lifts), `+brakePitch*(braking share)`,
    `r = turnRoll*(w/pivotRate)*(|v|/vmaxRoad)` (the hull leans out of the turn), clamped to `±max`. `applyRecoil` adds a kick of `recoil` deg/s that tips the hull away from the shot: pitch by the forward part, roll by half of the side part.
11. **Turret.** `aimTurret`: direction from the trunnion to `aimPoint` in the hull frame, distance at least 200, yaw difference wrapped to ±180. With `stab` the hull's own turn is cancelled first and for free, then up to
    `turretRate*dt` is added. Gun pitch moves at `gunRate` within `-gunDown..gunUp`. `aimPoint` null: hold relative to the hull. `turretPose(tank, visual)` = hull basis x yaw(`tyaw`), x pitch(`-gpitch`) with `fusedGun`
    (the stand-in's barrel is part of the turret model). Muzzle = trunnion + `barrel` along the gun. `anglesOf(basis, near)` keeps angles within 180 of `near`, so interpolation never goes the long way round.

Checked in a scratch prototype (one track line at 64 ticks/s, without step 7; not this code). Aim for about the same:

| Case | Height lag | Pitch | Pitch speed | Track sinks in |
|---|---|---|---|---|
| kerb 8 / 16 / 24 at 330 | 2.7 / 5.5 / 8.4 u | 1.8 / 3.6 / 5.4 deg | 10 / 19 / 29 deg/s | 4.5 / 9 / 14 u |
| ramp 10 / 20 / 30 at 240 | 1.9 / 3.4 / 6.9 u | 11 / 20 / 26 deg | 14 / 27 / 39 deg/s | 3 / 7 / 11 u |
| gap 96 wide at 240 | 4.6 u | 3.7 deg | 18 deg/s | 13 u |

### 2.5 Tanks against players

```
player = { id, x,y,z, vx,vy,vz, team }        probe = { fits(id, x, y, z) -> bool, floor(x, y, zRef) -> z|NaN }
Action = { id, kind:'push'|'slide'|'carry'|'hurt'|'crush'|'halt', pos?:{x,y,z}, vel?:{x,y,z}, damage? }        pushPlayers -> Action[]
```
Call it AFTER `solve`, so that `out.pose` is the next tick's pose.
- Skip players further than `range`. Feet into the hull frame. Player half extent there `e = half*(|cos yaw| + |sin yaw|) + skin`. Overlap: `x0-e < lx < x1+e`, `|ly| < y+e`, `lz+tall > z0`, `lz < z1-6`.
- **Deck** (inside the outline, `z1-6 <= lz < z1+24`): surface speed over `deckV` -> `slide` off the nearer side at 90 u/s; slower -> `carry` by the hull's own movement at that point (`out.prev` to `out.pose`).
- **Way out** = the side with the smallest penetration; the side moving toward the player wins when within 12 u of the best. Goal = just outside that face, at `floor()` height when that is within +24 / -`dropMax`.
  Test `probe.fits`; then the next sides in order of penetration, then the corners. A pushed player may not come out behind the face that hit him: reject goals further than `40 + face speed*dt` from where he is.
- `push`: `pos` = goal, `vel` = the face's speed along its normal + 20, his own z speed kept. With `pushOn` false nothing is moved, but contacts are still reported.
- Enemy, closing speed at the contact >= `crushFrom`, not `noCrush`: also `hurt`, damage from `dmgMin` at 120 rising to 100 at `lethalAt`, once per `cooldown` and player.
- **No room**: enemy -> `crush` (lethal). Team-mate, or `noCrush` -> `halt`: the lab restores last tick's pose and sets `v = w = 0`.

### 2.6 Tank against tank, shots, exits, autopilot

- `separateTanks(tanks, world) -> [{a, b, push:{x,y}, rel}]`: separating-axis test in the plane for each pair nearer than 330 whose heights overlap. Move apart along the axis of least overlap, shared by mass; all of it to one tank when `sweep` shows a wall behind the other.
  Take the closing speed along the axis out of both `v`; `rel` = that speed (ram damage is only printed). Two passes. Contacts of kind `tank`.
- `hitTank -> null | {t, part:'hull'|'turret', face:'front'|'rear'|'left'|'right'|'top'|'belly', point, normal, mult}`: slab test in each box's own frame, boxes grown by `r`, smallest `t` wins. Start inside: `t = 0`, nearest face.
  `mult`: front 0.5, side 1, rear 1.6, top 1.4, belly 1. Uses the collision pose; the turret box turns with `tyaw`. `hitTanks` returns the nearest one with `id`.
- `exitSpots -> [{name, pos}]`, feet positions in hull coordinates: left (0, y+34), right, left_rear (x0+40, y+34), right_rear, rear (x0-34, 0), front (x1+34, 0), deck (x0+45, 0, z1+2).
  `findExit`: the first whose floor is within -80..+40 of the hull (not for deck), that `fits(x,y,z)`, with a clear `sweep` from the hull centre at z+60. Null = stay in.
- `autopilot(tank, path, {speed, loop:'once'|'shuttle'|'ring', arrive:40, pivotOver:12}, dt) -> Input & {done}`. State lives in `path`. Turn on the spot while the heading is more than `pivotOver` deg off, else steer `clamp(err/8)`; slow down for the next bend.
  The S-bend tour leaves about 16 u at each wall when driven leg by leg with a pivot at each point, so hold the line within 8 u there (`arrive: 12`).

### 2.7 Required tests (A)

`core.test.mjs`, with small analytic worlds of your own:
- basis round trip; 95 % of top speed in 3-9 s; brake from 330 in under 1.2 s; pivot 40 ±1 deg/s with opposite tracks; turn rate falls with speed.
- kerbs 8/16/24 crossed at 60, 150 and 330: at most 1.2 u of height per tick, at most 45 deg/s of pitch. Kerb 32 refused at 60 and 330, pitch under 8 deg.
- ramps 10/20/30 climbed, pitch within 1 deg on the slope; 40 refused; holds on 30 deg for 10 s without input, drift under 1 u.
- trench 96 crossed; pit 256 held at the edge with the hull's centre on firm ground; dock 64 dropped, rebound under 6 u.
- 32, 64 and 128 ticks a second end within 5 % of each other.
- 2,000 random 5-s drives: no NaN, never more than 6 u into a wall, always able to back out.
- turret within 0.3 deg of a fixed world point in a 25 deg/s turn; the hit face right for 6 directions on hull and turret.
- 5,000 random players per speed (0, 60, 150, 330, pivot): nobody inside afterwards except with `halt` or `crush`.

`yard_drive.test.mjs`: every tour of `YARD.tours` in the mock world AND the grid world; both finish, ends within 24 u. Print the mean `solve` time.

## 3. `ApplyA` / `ApplyE` (builder A): one interface

```
Apply = { name:'A'|'E', bind(tank, def, api) -> bool, setForm(tank, form) -> bool, reset(tank, pose), drive(tank, input, dt, world),
          apply(tank, dt), read(tank) -> {pos, angles, vel}, park(tank, on), release(tank) }
api = { Entities, Instance, log }        def = YARD.tanks[id] = { form, arch, home:[x,y,z,yaw], size, turret:'world'|'parent', lag }
```
`bind` finds `tank.ent = { hull, vis?, turret, cam }` by `Entities.FindByName('tk_<id>_<part>')[0]` (it returns an array). No hull: log, return false, the lab goes on without that tank. Bind again when `IsValid()` fails and after every `OnRoundStart`.
**Order each tick:** `drive` for all -> `separateTanks` (A tanks) -> `pushPlayers` -> `apply` for all.

### 3.1 ApplyA
- `drive` = `TankCore.solve`. `apply` = `Move({position, angles})` in world coordinates, never `Teleport` per tick (a prop teleported every tick is not drawn).
- The hull gets the collision pose. With a `vis` part (form `pair`), `vis` and turret get the visual pose; without one the turret follows the collision pose too, so no gap opens at the ring. `cam` = hull origin + 150 up, yaw only, height eased (time constant 0.15 s).
- Sleep: no driver, no speed and all springs still for 0.5 s -> write the last pose once more and stop writing.
- `reset` = one `Teleport` with zero velocity; `Move` from the next tick.
- `turret: 'parent'` = `SetParent(hull)` in `bind`. Which frame `Move` then uses is question E4: `tank.moveFrame = 'world' | 'local'`, start `world`, set by E4.

| Form | Hull entity | Push |
|---|---|---|
| `solid` | plain solid 6 | off |
| `solidpush` | plain solid 6 | on |
| `excl` | `interactExclude "player"` | on |
| `nocol` | spawnflag 256 (collision off at spawn) | on |
| `mixed` | Valve's tank monument hull as it ships. Its parts do not all have the same exclusion (reviewer's decompile, not checked in game), so it is a reference only and never ranked | on |
| `exclmove` | `interactExclude "player,player_movement"` | on |
| `pair` | invisible `excl` hull (`rendermode kRenderNone`) + a drawn, non-solid hull | on; planned layout of the real map |

`setForm` changes only what can change at run time: collision (`EnableCollision` / `DisableCollision`) and push. `interactExclude` is fixed at spawn: log `form <x> needs another tank`, return false.

### 3.2 ApplyE: velocity-driven `prop_physics_override` (idea from cs2-map-mcp `car.js`, Rmgs123, MIT; keep the credit)
- `reset`: `Teleport` 4 u above the pose, inputs `Wake`, `EnableMotion`. Each tick the pose comes FROM the body (`read()` into `pos/yaw/pitch/roll`, basis, `out`), so hits, turret, seats and players work as with A.
- `drive`: `world.ground` under 2 x 3 points (x -126, 0, 126; y ±52); a contact when the body is within 14 u of it. `driveModel` gives `v` and `w`.
  With 2 or more contacts: forward part of the velocity = `v`; the side part shrinks by at most `900*dt` (grip); z part = present + `800*dt*contacts/6` + `clamp(6*(target height - height), ±60)`; pitch and roll ease toward the fitted plane at up to 90 deg/s; yaw + `w*dt`.
  Write `Teleport({angles, velocity, angularVelocity: zero})`, **never a position**. With fewer contacts write nothing (free fall). On its roof for 2 s: lift 20 u and right it.
- `tank.eWrite = 'teleport' | 'move'` (`!tune ewrite`): sources disagree on which is smoother; E1 compares.
- `park(on)` = `DisableMotion`. `pushPlayers` is off for E, the body pushes; `hurt` alone may be switched on.
- Never write `damagetoenablemotion` / `forcetoenablemotion`: any value spawns the prop motion-disabled.

`apply.test.mjs` with fake entities: A never teleports while driving, one `Move` per part and tick, sleeping stops the writes; E never writes a position while driving and nothing in the air; a missing entity throws nothing.

## 4. The lab script (builder B)

### 4.1 Frame
Every tick: `Instance.SetNextThink(now)`; `dt` = game time since the last think, clamped to 0.05; then seats and inputs, autopilots, `drive`, separate, push, `apply`, gunship, shells, experiment step, readout, each guarded.
- `push`: `Move` for under 8 u, `Teleport` above. `hurt` / `crush`: `TakeDamage` with `CSDamageTypes.VEHICLE`, attacker = driver. `probe.fits` = `Instance.TracePlayer({start, player})` with `!startedInSolid`; when the solid is another player, ask again with a `TraceBox` that ignores players.
- Commands on activate and round start (`Console.ServerCommand`): `mp_warmup_end; mp_freezetime 0; mp_roundtime 60; mp_ignore_round_win_conditions 1; mp_autoteambalance 0; mp_limitteams 0; mp_respawn_on_death_t 1; mp_respawn_on_death_ct 1; bot_difficulty 0; bot_quota_mode normal; bot_quota 20; sv_infinite_ammo 1`.
  Check each against the Workshop command list in REPO docs. Read back once with `GetConvarString` only for names you know are allowed, and print `CVAR name=value`.
- Bots: `bot_stop 1` for scripted cases, 0 for live fire and E5. Unused bots wait at `hold`. A dead bot comes back with `pawn.Reset()`. Fewer bots than a case needs: run with those and print the count. None: `INVALID`.

### 4.2 Output, exact (`tools/read_log.py` reads it from `console.log`)
```
[tl] <free text for people>
[tlr] <exp> <case> key=value key=value ... -> PASS|FAIL|INVALID|HUMAN|INFO|XFAIL
[tlt] ===== TABLE <version> =====
[tlt] <EXP> <subject> PASS|FAIL|INVALID|HUMAN|INFO|XFAIL key=value ...
[tlt] ===== END pass=n fail=n invalid=n human=n xfail=n =====
```
Lines at most 220 characters, no spaces inside a value, at most 2 decimals. The same goes to `DebugScreenText` (tools only), and the last verdict to the board `bd_result` (input `SetMessage`).
`INVALID` = a control failed or the setup did not come about; never report that as FAIL. `HUMAN` = needs eyes; the lab has done the driving.

### 4.3 Commands
`OnPlayerChat` takes them with `!`. `say !auto` typed in the server console arrives with `player` undefined, so nothing may depend on it. `Instance.OnScriptInput('auto', ...)` and `Console.RegisterCheatCommand('tl', args => ...)` take the same words without `!`.

| Command | Does |
|---|---|
| `!auto [quick]` | All automatic experiments: E4 E2 E3 E5 E6 E10 E1 G6, then the table. `quick` = 2 repeats in place of 5 |
| `!stop` | Stops the running experiment and puts everything home |
| `!e1` ... `!e10 [case] [form]`, `!g1` ... `!g7` | One experiment or probe |
| `!drive <id>` `!gun <id>` `!solo <id>` `!out` | Seats; no id = nearest tank |
| `!cam hull\|anchor\|self\|dolly` | Camera variants |
| `!tour <id> <name> [speed]` | Autopilot on a tour of `YARD.tours` |
| `!form <id> <form>`, `!world trace\|grid` | Collision form; the solver's world |
| `!tune <key> <value>`, `!tune fast`, `!tune show` | Any config number, all tanks |
| `!home` `!reset` `!bots <n>` `!dbg <0-2>` `!status` `!help` | Yard control. `!dbg 1` draws hull box, contacts, samples and aim with the Debug calls |

### 4.4 Seats (`lab_seats.js`)
- **Driver**: `CustomCameraMode.FOLLOW_POSITION`; `followEntity` = `tk_<id>_cam` (`!cam hull`: the hull), `cameraOffset (-330, 0, 60)`, `clipCameraOffset true`. The eye angles are the player's own: never write them each tick. Work out the camera point as the engine should (offset turned by the eye angles, one clip trace);
  the view ray's hit is `aimPoint`. Draw a pip where the ray lands and one where the gun points.
- **Gunner**: `CONTROLLED_POSITION`, camera entity at the trunnion + 20 up, `Move` each tick; aim along the eye angles. **Solo**: driver keys, the mouse aims the turret, MOUSE1 fires, F switches to the sight.
- Keys by `IsInputPressed` (level) / `WasInputJustPressed` (edge), one `CSInputs` value a call: FORWARD BACK LEFT RIGHT, JUMP brake, WALK slow, ATTACK gun, ATTACK2 coax, RELOAD, LOOK_AT_WEAPON view, USE held 0.3 s out.
- Pawn aboard: remember place, weapons, scale and move type; `DestroyWeapons`, `SetModelScale(0.02)`, `SetMoveType(CSMoveType.NONE)`, `Move` each tick to the hull's centre + 20 up. `OnModifyPlayerDamage` returns `{abort: true}` for crew and counts it.
- Leaving, dying, disconnecting, round start and script reload all go through ONE `leave(slot, why)`, which puts back scale, move type, weapons, place (`findExit` with `TracePlayer`; null when the player asked = say "no room" and stay) and camera (`DISABLED`). Use `OnScriptReload` before / after.
- **Shell**: 4,500 u/s, gravity 300, reload 5 s, splash 110 at the centre to 20 at 260. First a trace trunnion -> muzzle (a barrel poking through a wall must not shoot past it); then per tick `hitTanks`, players (sphere 20), world trace, the nearest wins. Pool prop `shell_n` by `Move`, `fx_boom_n`, sound, `applyRecoil`.

### 4.5 Experiments (`lab_exp.js`)
`LabExp.list = { e1: {auto, budget, start(args), step(dt) -> done, stop()}, ... }`. One runs at a time.
**Controls first.** Before E2 every bot is given 200 u/s with no tank near and must move over 20 u in 0.5 s. If not, try `bot_stop 0` with `bot_zombie 1`, print which worked, else `INVALID`.

- **E1 smooth: HUMAN, self-driving.** Tours `laneA` with D1 and `laneE` with X1, together, at 150 then 330. `!e1 hull|anchor|side` seats the caller (`side` = stand at `bystander`). In `!auto` only numbers, for A and E: largest height step, pitch speed, and the pose written against the pose read back a tick later (`INFO`).
  50 ms ping: the operator sets it himself (`net_fakelag` is not on the Workshop list).
- **E2 push.** Batches P1-P4, then P5-P7, 4 bots a pad, 5 repeats = 20 tries for each case and form. Crush off. `c` = the pad's centre; the tank stands 256 west of it, facing +x, unless the case says otherwise.

| Case | Bots at, from `c` | Tank |
|---|---|---|
| front60, front110, front200, front330 | x -64, y -45 -15 15 45 | gets its speed at once, 192 u forward, stop |
| rear140 | x -180, tank at `c` | 1.2 s in reverse |
| pivot | (0, ±85) and (±162, 0), tank at `c` | 40 deg/s for 4 s |
| still | 60 outside each of the four sides | parked; bots are given 200 u/s toward it for 1 s |
| deck | x -100 -60 -20 20 at deck height + 8, tank at `c - 200` | parked 0.7 s, then 200 u/s for 1 s |
| wall | x 380 (against the pad's wall), y -45 -15 15 45 | starts at `c + 80`; 60 u/s until halted or 4 s, then reverse |

  Every tick: how deep each player's box is in the hull box, and `TracePlayer` at his own place. At the end the shove test: 200 u/s away from the tank, must move over 20 u.
  `stuck` = inside for over 0.5 s or shove failed; `embed` = greatest depth; `launched` = over 600 u/s or 100 u up; `thru` = came out behind the face that hit him; `lost` = died.
  **PASS**: stuck, launched, thru, lost all 0 and embed <= 12. `solid` is expected to fail; that is the point. Recommend the first PASS of excl, pair, exclmove, solidpush, nocol; only `phys` passes -> `VERDICT arch=E`.
- **E3 bullets.** Every form at `range_mid`, then moving `range_a` -> `range_b` at 330. Control: `TraceBullet` at the backstop must report a hit.
  (1) `Instance.TraceBullet` from the shooters' eyes, 20 at the hull, 10 at the turret: right entity, wrong or none; was the bait behind reached? (2) Live: 4 bots with AK-47s against 4 enemy baits on the block (damage aborted, `CSMoveType.NONE`), `bot_stop 0`, 6 s: count `OnBulletImpact` by `hitEntity`, `OnGunFire`, and the outputs `OnTakeDamage` / `OnHealthChanged` through `Entities.ConnectOutput`.
  (3) An HE grenade set off 40 u from the side: which of them report it. **PASS**: 95 % of (1) name hull or turret and (2) has impacts there; `via=output` when only the outputs work. Else FAIL with `fallback=OnGunFire+hitTank`. LagCompensate 0 against 1 (D3, L1) needs a human with ping: `!e3 human`.
- **E4 turret.** D1 (`world`) at `e4_a`, D2 (`parent`) at `e4_b`, 40 deg/s for 9 s, one fixed aim point. Read world and local origin and angles back a tick later. The first 10 ticks tell the frame of a parented `Move`; set `moveFrame`, measure again. **PASS** per mount: ring error <= 0.5 u, yaw error <= 1 deg after taking off one tick of motion. `!e4` keeps turning for the eyes until `!stop`.
- **E5 crew.** A bot drives D1 for 60 s (`long`: 300) under fire from 4 bots and 5 grenades: damage that got through, distance pawn to hull; exits in the open, at `alley_mid` (sides too narrow: rear or deck expected) and at `wallpad`; killed aboard by script; camera mode after each `leave`; can he walk afterwards? Last, with `restart`: `mp_restartgame 1` while aboard. **PASS**: nothing got through, every exit free, camera back every time.
- **E6 cost.** D1-D4 on `ramps`, `laneA`, `laneE`, `trench`; 512 ticks with traces, 512 with the grid. Sum `Date.now()` round drive + separate + push + apply (whole ms: only sums count). Then loops of 2,000 calls, at most 4 ms a tick, for `TraceLine`, `TracePlayer`, `Move`, `GetAbsOrigin`, `solve`. **PASS**: under 0.5 ms a tick for four tanks with the grid. Note listen or dedicated in the line.
- **E7 zoom: HUMAN.** `!e7 1` a scoped weapon in the seat with `CONTROLLED_POSITION`; `2` the same with `FOLLOW_POSITION`; `3` dolly: camera moved forward along the view (`cameraOffset` + x, no clip); `4` `fov_cs_debug 20` (cheat, whole server, tools only, set back by `!stop`). Prints `IsScoped()` each second. The API has no FOV call.
- **E8 running gear: HUMAN.** `gear_skin8`, `gear_skin16`: input `Skin` 0-1-2 at 8 and 16 a second; `gear_anim`: `SetPlaybackRate` 0, 0.5, 1, 2, -1, two seconds each; the wheels on D1 turn by `distL` / `distR` (angle = distance / 25 rad).
- **E9 sound: HUMAN**, dedicated server, two clients. `snd_idle_D1` + `snd_drive_D1` on, tour `laneA`; each client answers `!heard yes|no`. On a listen server the result is INFO.
- **E10 crowd.** 20 bots in the pen, nudged about at 150 u/s; D3 (A) drives tour `pen` at 150, then 250; then X2 (E) the same. Crush off. Per architecture: stuck, launched, embed, lost, halts, time against an empty pen, `thrown` (over 1.3 x top speed or 25 deg of tilt). **PASS**: stuck, launched, thrown 0 and time <= 1.5 x empty. `VERDICT arch=A|E|both|none`.

Budget (s): E4 20, E2 330, E3 95, E5 75, E6 60, E10 330, E1 75, G6 20, E5 restart 12: about 16 min, `quick` about 8 (game time in the mock). Print progress: `[tl] step 2/8 E2 batch 1/2 front200 left ~340s`. Twice the budget -> `INVALID`, next. An exception ends that experiment only.

### 4.6 Gunship probe (`gunship.js`)
`gs_hull` flies a left-hand circle from `YARD.gunship` (`!g1 alt`: the larger one), bank 8 deg, `Move` each tick. Gunner: `CONTROLLED_POSITION`, camera 80 u under the hull, `Move` each tick; the pawn waits in the booth.
Guns (F cycles, ATTACK fires): 25 mm 8 a second, 0.5 s of flight; 40 mm 4 shells 0.6 s apart, 1.4 s, blast 80-200; 105 mm every 10 s, 1.9 s, blast 160-380. The hit point is traced when firing, the shell flies there in the fixed time, and damage uses where players are when it ARRIVES. Full damage inside the first radius, falling to 0 at the second.

| Probe | Question | How |
|---|---|---|
| G1 | Smooth view on the orbit? Hull in the picture? | HUMAN `!g1`, `!g1 alt` |
| G2 | What is drawn from 3,500-3,800 up: far plane, fog, props, players? 20 bots at `crowd_look`; the pawn first in the booth, then at `home`, then below the view | HUMAN: count the bots. Tells whether players are sent by the pawn's place or the camera's |
| G3 | One player's own look: `!g3 plain\|thermal` moves the pawn between `booth_plain` and `booth_thermal` (a post volume over half of the booth) | HUMAN. Our notes say a volume tests the player's feet; with a custom camera unknown |
| G4 | One player's own fog: pawn input `SetFogController` with `fog_gun` / `fog_main` | HUMAN. The name is in server.dll; never tried |
| G5 | Zoom by dolly: `FOLLOW_POSITION` on `gs_dolly`, `cameraOffset` x +2,600 and +3,000, no clip | HUMAN |
| G6 | Do shells arrive where and when promised? Blast right on 8 bots? | Automatic: within 24 u and 1 tick, nobody hit twice or missed |
| G7 | Hot bodies with `Glow` on pawns. Everybody would see it | HUMAN |

`color_correction` does not exist in CS2. The look is a `.vpost` with a colour table (C).

### 4.7 `lab_mock.mjs` and `lab.test.mjs` (B)
A fork of REPO `create/test/mock_point_script.mjs`, or a small new one. Names are checked against `point_script.d.ts`; an unknown call is a failure. It loads `entities.json`, takes the yard from C's `mock_world.mjs`, and has: 64 ticks/s; bots with gravity, friction and yard collision; `Move` / `Teleport` applied at the end of the tick;
prop hulls as oriented boxes in `TraceLine` / `TracePlayer` / `TraceBullet` by solid, `interactExclude` and spawnflag; inputs, outputs, damage, chat, cvars. Real time only for E6.
Engine profiles test the VERDICTS, they do not claim how CS2 behaves: `ideal`; `sticky` (a moving solid hull holds the player: `solid` and `solidpush` FAIL); `noexcl` (`interactExclude` ignored, on top of `sticky`); `deaf` (no bullet reports: E3 FAIL with the fallback); `localframe` (a parented `Move` is local); `frozenbots` (E2 INVALID).
`lab.test.mjs`: `!auto quick` to the END line in every profile with the expected table and no exception. Seats: enter, drive, fire, leave in the open and in the alley, die, disconnect and reload aboard. `!stop` in the middle of each experiment leaves no pawn scaled, frozen or on a custom camera. Under a minute in all.

## 5. Entities and yard (frozen data; builder C writes the map)

`entities.json` = `[{cls, name, origin:[x,y,z], angles:[pitch,yaw,roll], keys:{...}}]`, 199 entities, class and key names checked against the installed FGDs (`make_yard.py --fgd`).

| Names | Class | Notes |
|---|---|---|
| `tk_<id>_hull` | `prop_dynamic_override`; P5, X1, X2: `prop_physics_override` | Stock `inferno_apc.vmdl` (collision 284 x 130, z 24-88); P6 `tank_monument_01.vmdl`. spawnflags 512 (nav ignore) + 2048 (always networked), health 100000 so that damage outputs can fire |
| `tk_<id>_turret` | `prop_dynamic_override` | `tank_monument_01_turret.vmdl`: origin on the ring, barrel fused |
| `tk_<id>_vis` | the same, solid 0 | only D1 and P7 |
| `tk_<id>_cam`, `gs_cam`, `gs_dolly` | `info_target`, spawnflags 2 (always sent) | camera anchors |
| `gear_*`, `wheel_1..8`, `shell_1..24`, `gs_hull` | props, mostly non-solid | `model_archetype ""` on everything that moves |
| `fx_boom_1..8`, `fx_dust_1..2`, `snd_*` | `info_particle_system`, `point_soundevent` | stock effects and sound events |
| `fog_main` (master), `fog_gun` | `env_fog_controller` | farz 12,000 / 20,000 |
| `script`, `map_params`, `sun`, `sky`, `probes`, 32 + 32 starts, `bd_*` boards | | `cs_script` = `maps/scripts/mg_tanklab.vjs` |
| `pp_main` (master), `pp_thermal` | `post_processing_volume` (brush) | in `yard.json` `volumes`, not in `entities.json` |

Tanks: P1 solid, P2 solidpush, P3 excl, P4 nocol, P5 phys, P6 mixed, P7 pair, P8 exclmove (home 256 west of the pad); D1 pair, D2 excl with the turret parented, D3 and D4 excl; X1 and X2 phys; L1 excl with LagCompensate 1.

Yard: floor z 0, x and y -4096..4096. `solids` = `{id, kind:'box'|'wedge', mins, maxs, mat, rise?, tag?}`; a wedge is full height at its `rise` side. No two overlap (checked). `points.<name>` = `[x,y,z,yaw]`.

| Part | Where |
|---|---|
| E1 lanes | A along y -1216, E along y -832, eastward from x -3584. Kerbs 96 long: 8 at x -1536, 16 at -1024, 24 at -512, **32 at 1024: must block** |
| Ramps, y 640, 320 wide, 128 high | 10 deg from x -3584, 20 deg from -1536, 30 deg from -256 (up, 320 flat, down); 40 deg from 768: must refuse; its flat top ends in a 128 drop at x 1240 |
| Trench row, y 1216 | trench x -3200..-3104, 72 deep: cross; pit x -2560..-2304, 96 deep: refuse; dock ramp from x -2048, 64 high, drop at x -1408 |
| Alley and door, 190 wide | y 1856, x -3584..-2560, walls 160 high; doorway at x -2048, lintel at z 135 |
| Street 260 with two bends | from (-1536, 1856) to (128, 2496) |
| Crowd pen, 1280 x 1280 | centre (896, 2176), 260 opening in the west wall, player clip above the walls |
| E2 pads | y -2304 at x -3072 -2048 -1024 0 1024; y -3200 at x -3072 -2048 -1024; a wall 400 east of each |
| E3 range | hull line x 3072, y -2752..-1856; shooters x 2176; bait block x 3264, 48 high; backstop x 3360 |
| Walls to hit | from (2560, -1024): wall face x 2800; player-clip wall face x 2288 |
| Tank against tank, E4 | (2176, 640) and (2944, 640), nose to nose; (2368, 1856) and (2816, 1856) |
| Sight range | tank at (-3712, -1632); man-size blocks 500, 1000, 1500, 2000, 3000, 4000, 6000 u out |
| Hub, holding pen, booth | starts x -3840..-2400 at y -352 -256 128 224; (3824, 2800); booth (3856, 3968) plain, (4000, 3968) thermal |

**`map/make_map.py [--out out/mg_tanklab.vmap]`** uses REPO `create/vmapgen.py` (`open_map`, `nav_seed`, `lmres_box`, `finish`) and `create/primitives.py` (`box`, `wedge`, `add`, `entity`, `brush_entity`); template (read only): `<CS2>/content/csgo_addons/addon_template/maps/xxx_mapname_xxx.vmap`.
- Solids -> world meshes in one vis group. Materials: stock ones you have confirmed exist (`materials/dev/reflectivity_30/50/70.vmat` are used elsewhere in REPO); a visible grid on lanes and ramps, so speed can be judged in E1. `mat: clip` -> `materials/tools/toolsplayerclip.vmat`, as world mesh (as a brush entity it blocks everything).
- Sky shell: `toolsskybox` box, half 5632, z -192..5632, faces inward. Check it encloses the larger orbit (radius 4300 + half the wingspan).
- `entity(..., strict=True)`, except `model_archetype`, which no FGD lists: add it to the finished entity. Volumes with `brush_entity`. `probes` box = the yard to z 512, voxel 128.
- Nav: `func_nav_markup` seeds at `navSeeds`; without one, bots can't be added.
- Afterwards: REPO checks that only read (`check_mesh.py`, `mapdigest.py --summary`), and every entity of `entities.json` found in the written map with its keys.

**`map/make_look.py`**: `out/content/lighting/postprocessing/mg_tanklab/thermal.vpost` with REPO `tools/postfx.py` (`identity_lut`, `lut_layer`, `vpost`): brightness to a dark blue-grey -> white scale, more contrast. Not proven in game.
**`OPERATOR.md`**, at most 80 lines: where each file goes, compile and launch steps for the operator, `sv_hibernate_when_empty 0` and `engine_no_focus_sleep 0` for a minimised window, `say !auto`, `python tools/read_log.py <console.log>`, then the human list in an order that takes about 20 min: E1, E4, E7, E8, G1-G5, G7, E3 human, E9. It says plainly that nothing was compiled or run by us.
**`tools/read_log.py`**: reads the lines of 4.2, prints the table; exit codes in section 12.

## 6. Mock world and grid (builder C)

`test/mock_world.mjs` exports `loadYard()`, `makeYardWorld(yard) -> World` (2.3, `name: 'mock'`) and
`trace(yard, {start, end, radius:0, box:null, playerClip:false, extra:[]}) -> {fraction, end, didHit, startedInSolid, normal, solid}`: exact segment test against every solid, solids grown by `radius`, or by `box:{mins,maxs}` for a player hull. `extra` = vehicles as oriented boxes `{id, pos, basis, x0, x1, y, z0, z1}`.
Clip solids count for vehicles (`World`) and with `playerClip: true`, not for bullets. `ground` returns exact tops (a wedge by its slope) and leaves `overhead` out; `blocked` and `sweep` include `overhead`.
`world.test.mjs`: `ground` against a vertical `trace` at 5,000 random points (<= 0.05 u); slopes 10/20/30/40 (±0.5 deg); alley 190 and street 260 by sweeps; every named ground point stands on a free floor.

`tools/bake_grid.mjs` -> `out/grid.json` from `makeYardWorld` at `yard.bake` (16-u cells, 512 x 512, row by row, x fastest; centre of cell (i,j) = `x0 + (i+.5)*16`, `y0 + (j+.5)*16`):
```
{ version:1, cell:16, x0, y0, nx, ny, h:[value,run,value,run,...], c:[value,run,...] }
```
`h` = top of the highest solid at the cell's centre in whole u, walls and clip included, `overhead` left out. `c` = clearance in 8-u steps, cap 255: the distance to the nearest cell more than 26 above one of its 4 neighbours, minus 24, not negative. It must be a lower bound; the test proves it at 2,000 random points.
Under 200 KB. The real map will use the same format with its own bake, so no lab names inside.

## 7. Acceptance for the whole lab (simulated)
1. All gates pass, nothing skipped. 2. `!auto quick` ends in every engine profile with the expected verdicts. 3. The written map holds exactly `entities.json` and the solids. 4. `solve` with the grid under 20 us in Node (a guide; CS2 is slower).
Reports say "simulated" or "offline checked", never "works".

## 8. What the answers decide
E2 + E3: the hull form. E10 with E2: architecture A or E. E4: the turret's mount and how the tank model is split. E6: grid or traces. E7 + G5: whether sights can zoom. G2-G4: whether a gunner can have his own look and view distance. Order the tank model only after E1 and E4.

## 9. Not known; do not write these as facts
- How the engine resolves a player against a `Move`d solid prop. `Move`'s frame on a child.
- Whether `interactExclude`, `LagCompensate`, `OnTakeDamage` on these props do what the FGD says, and whether `kRenderNone` keeps the collision.
- Whether `Instance.TraceLine` sees player clip. If the tank drives through the clip wall with `!world trace` but not with `grid`, that is the answer; print it.
- Whether bots under `bot_stop` still react to velocity. Per-pawn `SetFogController`. Whether stock sound events reach every client of a dedicated server.

## 10. Sources (REPO at commit c4055386)
Basis, chase and gunner cameras, enter and leave: `projects/monsoon-cs2/src/10_util.js`, `30_heli.js` (639067b9). Rider velocity: `projects/ironframe-cs2` `20_mech.js` (3115d373). Player push and placing check: `tools/scriptmover.js` 555-573 (3b6d773c).
Map writing: `create/vmapgen.py`, `create/primitives.py`. Mock: `create/test/mock_point_script.mjs`. Physics body: cs2-map-mcp `car.js` (Rmgs123, MIT). Numbers: research `r1` 3.1-3.8, `r3` (far plane, fog), `r6` (vehicles, gunship).

## 11. Integration, 22 Dec 2026 (where this and an earlier section differ, this holds)
- **Unattended `!auto`.** With nobody on the server it starts by itself 20 s after the map load (full run). Switch: `mp_teamname_1 labauto` or `labauto_quick` starts it even with a player there,
  `labmanual` never. `build.mjs --auto N` still means N s after the first player or bot. Any command before that calls it off; one automatic start per map load.
  It first waits (at most 60 s) for the warm-up to end and 20 bots; the script sets `bot_join_after_player 0`. An unasked round restart puts the running experiment back once, the second time it is `INVALID`.
- **Last line of every run**, single experiments too: `[tl] LABRESULT {json}`, one line, at most 900 characters (the 220 limit does not apply). `status`: `done`, `stopped`, `timeout`, `exception` or `error`.
  Automatic runs add `form` (E2 and E3 agree on it), `arch`, `turret_world`, `turret_parent`, `bullets`, `crew`, `grid`, `grid_us`, `trace_us`, `shells`; always `failed` and `not_valid`. `read_log.py --json` prints it.
- **The bot control also asks whether bots stand still** when nobody pushes them. If `bot_stop` is refused, E2 / E5 / E10 / G6 are `INVALID`, not measured wrongly.
- Tour `sbend` ends at (60, 2488): the old end was 32 u from the pen's wall, less than the hull's 144 u nose. Sounds: `snd_fire_1`, `snd_boom_1..2` are all there are.
- More gates: `python test/check_names.py`, `node test/yard_drive.test.mjs`. `tools/make_lab.py` runs everything and stages the files.

## 12. Changes after three reviews, 22 Dec 2026 (where this and an earlier section differ, this holds)
Everything here is simulated: tests in Node against a mock, never CS2.

**Solver (2.x)**
- `pushAll(tanks, players, dt, now, probe, men)` replaces one `pushPlayers` call per tank (which is still there for one tank). All tanks are looked at together, so a man is never pushed out of one hull into another. `men` is a `Map` the caller keeps between ticks. It halts tanks itself.
  A plain `push` names no `tank` (several may have pushed him); `carry`, `slide`, `hurt`, `crush`, `halt` and `hold` do. `eject: true` = he was shoved for over 1 s, or pinned, and is set down beside the hull, up to about 250 u away.
- Damage bands: under 140 u/s only pushed, 140-200 hurt, from 200 dead.
- `!tune street|fast|base` = `PROFILES`. `street` are the numbers of research `g3_tank_solver.md`. In the mock: base turns in a 535 u radius and rolls out in 602 u, street in 163 u and 223 u.
- Walls are swept with a thick line (radius 5; `io.trace` takes a radius, the lab uses `Instance.TraceSphere`), also low above the ground. A glancing wall turns the hull along it.

**Grid (6)**: version 2 adds `d` (signed distance to the nearest wall face at the cell corners, quarter units) and `t` (that wall's top), so a wall at any angle stays straight. 212 KB for this yard, limit 220. A post thinner than a cell can vanish: **the real map must bake anything thin as at least 24 u thick**.

**Statuses**: `XFAIL` = failed as expected (`solid` in E2, `nocol` in E3); it never counts as a FAIL. If one of those passes, the row says PASS.

**LABRESULT of an `!auto` run** also has `decision`, `form_e2`, `arch_e2`, `restart`, `xfail` and, after `quick`, `provisional`.

| `decision` | Means | `read_log.py` exit |
|---|---|---|
| `clear` | E2, E3 and E10 agree (also when they agree that nothing works: `form` none) | 0 |
| `conflict` | they contradict each other, e.g. the chosen form fails in the crowd | 1 |
| `incomplete` | one of them is `INVALID` or missing | 2, as for a stopped or unfinished run |

Other FAILs are listed but do not change that code. A single experiment gives 0, or 1 with a FAIL.

**Experiments (4.5)**
- **Cheats.** `bot_stop` and `bot_zombie` carry the cheat flag. Before the first experiment the bots are watched for a second; if they walk, one loud line and the row `RUN bots_held INVALID`, and everything with bots is `INVALID`. `tools/lab_session.py` sets `sv_cheats 1` on this PC's own game and reads it back.
- **Control.** At least 90 % of the bots (or 12) must move when pushed and stand still otherwise; both hold modes are tried, bots that obey nothing are left out.
- **Identity.** A form with an exclusion is measured against plain solid first. If a player's trace meets it just the same, it is `INVALID reason=same_as_solid`, whatever its cases gave.
- **E2** varies heading, offset and walking men. New numbers: `touch` (reported only), `jump` (largest move in one tick by the engine, limit 60), `setdown` (the solver's own set-down, no limit), `dragged` (stays on the hull for 1.5 s while the face he is at does not move toward him). `!e2 me [form]`: nine passes at the caller.
- **E3** rows: `<form>` = traces, these decide; `<form>_live` = bots' own fire, `INVALID` when they did not shoot enough. `!e3 human [awp|shotgun]`.
- **E4** also drives a curve and pivots, and compares hull and turret in the same tick; yaw limit 0.3 deg. It reads the server's poses only (`seen_by=server_only`): interpolation on a client needs eyes.
- **E5**: the ride is `INVALID` when no shot crossed the tank. The round restart runs last of all, as `E5 restart`.
- **E6**: 0, 1, 2 and 4 tanks, the whole think timed; the cost is `us4 - us0`, limit 500 us. Only a dedicated server gives PASS or FAIL, a listen server INFO. Also `crowd` (20 men round four tanks) and `calls_us`.
- **E10** uses the form E2 chose, drives an empty lap first for the time, and needs at least 8 men met (5 in `quick`).
- **E1**: `!e1 side` (all of the lane) and `!e1 kerb` (close to the kerbs), one tank at a time, plus `street`. **E7** 0-6. **E9** three questions, each with its own `!heard`. **G6** also asks whether the shell was seen flying.
- Chat: `say` twice within a second loses a line, so answers are queued, one a second, at most four; they are on the screen at once in the tools.

**Names and yard (5)**: 15 tanks (P8 is new), `snd_fix_1..2`, boards `zoom0`, `zoom1`, `air0`, `air1`, points `curve`, `curve_view`, `bystander_kerb`, `lure1..4` (bots shoot only at what they see, so four stand in front of the hull; the baits stay low behind it).
