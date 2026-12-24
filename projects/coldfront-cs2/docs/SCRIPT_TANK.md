# The tank: what is built and how to read it

Everything here is simulated (node stand-in), nothing was run in CS2. Files: `src/05_cfg_tank.js` (every number), `src/11_grid.js` (the baked ground),
`src/30_vehicle.js` (seats, damage, deaths of any vehicle), `src/31_tank_core.js` (pure maths, no engine), `src/32_tank_apply.js` (pose to entities,
architectures A and E), `src/33_tank.js` (the game). What the map must have: `SCRIPT.md`, "What the map must have".

## Controls

W S drive, A D turn, Shift slow, mouse aims, MOUSE1 main gun (one shot in 5 s, held = again), E tapped = out, E held 0.4 s = the other seat when it
is free (`TANK.KEY`). Let go between 0.25 and 0.4 s: he stays. The E he got in or changed seats with does nothing until it was up for 0.05 s, and a key that flickers for a tick is
still held. A hold never ends outside; a taken seat says TAKEN once and he stays. A bot in it gets out for him; if its first ways out are blocked he gets the seat up to 0.5 s later, else BLOCKED. The bar says `ROOF GUN` or `DRIVER` while he holds. Seat 2 is the roof gun: he stands in the hatch, can be shot, gun gets hot after 5 s. One prompt (`TANK` / `GUN SEAT`), one hint a player
and seat (`E (HOLD)  ROOF GUN`, `E (HOLD)  DRIVER`), one line when a track is hit.

## Aim

The driver aims with **his own CS2 crosshair**, always the middle of the screen. The **small red crosshair** (22 px, open in the middle) is where a round fired now ends: `tkMark` follows
its fall from the barrel, walls and hulls on the way included, no farther than what he looks at once the gun is on it; while the turret still follows, as far as the round flies. `TC.turret` lays the gun higher for the fall (46 u at 2,500, 150 at 4,500), so on aim both lie on each other:
2 px apart at 3,900 and 4,900 u (simulated). It is redrawn every 4th tick, every 2nd while he turns fast or the turret follows. A wall behind the tank pulls CS2's camera in: `tkClip` measures that with one line every 4 ticks, so aim and red mark start
where the picture does (`CAM.CLIP`; a model of `clipCameraOffset`, not compared with CS2 yet). While the gun loads only the four outer ends are left, dimmer. Off the screen it is a red arrow at the rim. The roof gun keeps its own crosshair with the heat bar.

CS2 draws no crosshair for a man without a weapon: 12 pictures out of this seat, 23 and 24 Dec, show none. So `TANK.OWN_XHAIR` 1 gives the driver (never a bot, never the roof gunner) an empty `XHAIR_GUN`,
`tkOwnGun`: 0 rounds and no reserve, checked 4 times a second, taken away in `onLeave` before he gets his own guns back (also when it comes some ticks late: until it is there he sees our mark), out of the world when he drops it or dies with it. `OWN_XHAIR` 0: no pistol, and a small plain
mark of ours in the middle (`x_plain`). It works at once, also while he sits: `!xhair` by an admin on the real map (`CONFIG.ADMINS`, console names), `!cross` in the trial. Any other gun CS2 hands him in a seat is gone within 1/4 s and never comes out with him.
**To be seen in CS2:** does his crosshair show under the camera behind the tank; do arms or a pistol show in the picture; does a dry click or a draw sound come from it; does G leave nothing behind.
If any of that is wrong: `OWN_XHAIR: 0`.

## One tick

1. `drive`: keys (or the bot) -> `TC.solve` + `TC.fit` -> wrecks, enemy sanctuary, guard sphere -> hull against hull (`TC.pair`) -> hulls against men
   (`TC.push`, `TC.settle`) -> turret.
2. `apply`: one `Move` a part, none after 0.5 s at rest; the crew's bodies; pushed men (one `Move` a man; `Teleport` only for a step of 8 u or more, the lab's rule).
3. `shoot`: shells (`PJ.kind.shell`), roof gun, sights at 16 / 8 Hz.

## Which core won, point by point

| Point | Kept from | Why |
|---|---|---|
| Hull against walls | g3 prototype (discs along the hull on the clearance grid, slide along the wall) | 33 runs (11 places, 3 drivers): 100 % through, 0 stuck, 6 u deepest; equal to the original |
| Height, pitch, roll | g3 (fit on the height lattice) | same runs, largest step 4.7 u |
| Men | lab core, with **glide** (speed to the nearer side, no jumps of 180 u) | the first CS2 lab result called the jumps broken |
| Pinned man | lab (hurt, then dead) with g3's test for a free place first | nobody ends in a wall |
| New here | wreck memory, backing out of an overlap 4 u a tick, shoving a standing tank, exits | each has a test |

## Rules

- Number 1 of a side at 45 s, 100 s after a loss. Number 2 while the side has under 40 % of its tickets. `LAB.TANKS` caps them.
  A battle that starts with fewer than 20 players has its own rules in `CONFIG.SMALL`: first tank at 2:00, 240 s after a loss, no second one, 7 s reload, smaller splash.
- Men on the pad read "STAND CLEAR"; after 3 s those inside the hull's place are set beside it, so nobody can hold a tank back. A fresh tank cannot be hurt near its pad for the first seconds.
- Left alone for 90 s away from home it goes back with the damage it has. Not when it is stuck or leans; one in a hole it fell into is given up instead (nobody's fault), never carried out.
- Damage by plate: `CONFIG.TANK.DMG`. A mine stops it for 3 s, then it crawls 8 s; the guns go on.
- Paint: every tank wears `CONFIG.TANK.PAINT.STD`; from half its health down the damaged skin of the same paint, clean again at three quarters. A server's paints and upgrades: [SERVER_TANK.md](SERVER_TANK.md).
- Wreck: 45 s, or 2 s of pressing by another tank. It is a wall for tanks.
- Shells: 4,500 u/s, splash 110 to 260 u, weaker past 2,800 u, no more than 1,500 u out of the own base. Muzzle in a wall: it goes off there.
- Wedged: only against a wall and after both directions were tried (0.8 s each, 4 s in all, under 20 u moved) it is set down at the nearest free place it can see, once in 30 s. Never out of a hole.
- At the rear of a damaged tank a short E gets in, a held E repairs: 5 % a second, SUPPORT with the torch 15 %, nobody in the 10 s after a hit. The torch also frees a track in 2 s. An empty enemy tank outside its base: SUPPORT can burn it down ([SCRIPT_WEAPONS.md](SCRIPT_WEAPONS.md), "Torch").
- Something solid the grid does not know stops it (sphere trace every 2nd tick) and is named once in the log: put it into the grid.
- Men are pushed aside; an enemy at speed is run over, a friend or a man under deploy cover never.

## Holes and drops

skink52 on 24 Dec: no invisible walls at holes and cliffs; a tank may get stuck or turn over, and then it is lost. Simulated, not driven in CS2 yet.
All numbers: `CONFIG.TANK.FALL` (and `HOG` for the seat bar). `FALL.ON: false` gives back the plain way of driving everywhere, without the old stops.

**The ground.** `clear` holds only solid things (houses, walls, fences, trees, the rim of the play area); a drop stops nobody. The heights get a finer net where there are
drops: `fine`, a 5 x 5 patch 16 u apart for every 64 u cell where the ground changes by more than 34 u over 64 u (kerbs, banks and gentle slopes have none). `grHeight` reads it,
`grRough(x, y)` says whether one is in a hull's reach. `grSafe` is the old field, with the drops: the bot driver and the empty tank's choice of a place use it.

**Water** is no limit of the map: deeper than a ford (surface 6) the tank wades at `WADE` 0.55 of its speed and does not drown. Between two quays it is stuck, like in a hole.

**Two ways of moving.** On ground that is one plane: `solve` and `fit`, unchanged to the last bit. Where `grRough` says so and the hull would stand `LIFT` u off the ground, tip over an edge or meet a face
with its nose, it becomes a stiff body (`S.rig`, `TC.step` -> `body`): 26 points of the tracks and 8 of the hull and turret on the ground, weight, friction, belts that pull along what they touch.
Back on one plane the plain way takes over. Cost, node --jitless: plain 0.008 to 0.025 ms a tick, as a stiff body 0.1 to 0.4 ms while it moves (the PC was busy) (four tanks driven over the real map: 0.04 to 0.08 ms a tick more than before, 4 to 5 % of the time as a stiff body), 0.001 at rest.

What it does (test_tank_fall.mjs, and a sweep on bare ground; trench 72 u deep, tank 300 u long):

| | slowly (WALK) | at speed |
|---|---|---|
| trench up to 144 u wide | over it | over it |
| 160 to 176 u | sometimes | over it |
| 192 to 208 u | nose down, stuck | mostly over it |
| 224 u and more | stuck | stuck |
| step up of 32 to 44 u | climbs | climbs |
| 48 to 64 u | with a run-up only, 64 not always | |
| 72 u and more | leans on it, goes no further | |
| crater 200 to 520 u across, 30 to 120 u deep | in and out | in and out |
| cliff of 128 u, nose first | lands on its tracks, no damage | the same |
| cliff of 128 u, one track over the edge | turns over, lost | |

A landing over `THUD` 100 u/s is heard; damage begins at `HURT[0]` 700 u/s (a free fall of about 300 u).

A hull that stands in a wall is moved out 4 u a tick; before that no step or turn is taken that would bring it into one, also as a stiff body.

**Turned over.** Tilted more than `ROOF` 115 deg for 0.8 s, or more than `SIDE` 65 deg and still for 1.5 s: `vehKill(v, -1, "overturn")`, the normal way: crew dead, wreck in that pose, the next one after
RESPAWN. An enemy who damaged it in the last 10 s is credited, otherwise nobody. A tank shot while it falls goes on falling as a wreck (`tkSink`).

**The way home.** While the map starts (`grHomeRun`, 40 nodes a tick) the script floods the ground from the tanks' places: 64 u apart, `FALL.OUT` = what a tank surely climbs (step 62 u, slope 0.8, side slope 44 u, gap 170 u).
`grCut(x, y)` = no way home from there. When a tank rolls out by itself from ground called cut, that ground is opened (`grGotOut`).

**Stuck** (`tkStrand`, 4 times a second): the driver has worked the keys for `TRY` 6 s without coming `MOVE` 200 u away or back onto level ground, or it is empty and still, and one of
- it stands on cut ground (a river between quays, the bottom of a pit), also level on its tracks;
- it lies or leans (`TILT` 25 deg, or as a stiff body) and a **trial** finds no way out: `tkTrialRun` drives a copy of the hull nine ways, `TRIAL` 5 s each, 10 ticks a tick, one tank at a time. If one comes out it is not stuck. All nine take 4.5 s, so he is told about 10 s after he began to try.

Then:

1. The driver reads TANK STUCK  E  GET OUT. After `STAY` 45 s in it he is put out if others of his side are there.
2. Empty for `OPEN` 3 s: `v.open`. His side reads TANK STUCK  DESTROY IT, and its rockets, shells, 40 mm, mines and the gunship do to it what they do to an enemy's (`vehFoe`). No streak, no server event. An enemy gets the usual.
   Nobody gets in any more once it was given up; a driver who will not leave holds it no longer than `STAY`.
3. Empty for `BOOM` 60 s it goes up by itself.

It is never set anywhere else: the way home for a tank left alone and the help for a wedged one leave it out. Thrown grenades do nothing to any tank today (`TANK.DMG.he` has no caller), so they do nothing here either.

**The seat bar.** A driver who loses it like that, with no enemy's hit in the last 10 s, waits RESPAWN + `HOG.FAULT` = 130 s: the next tank comes after 100 s and is somebody else's for its first 30 s. The second time 260 s, then
`FAULT_MAX` 390 s; forgotten after `FORGET` 900 s. One that lay stuck first: the 130 s are counted again from its end. It is the fault of whoever worked the keys in the last 3 s, of the man of his own side who pushed it over, of nobody when an enemy pushed it in the last `SHOVE` 2 s: that enemy gets the kill. The bar holds only while others of his side are there (`tkBarred`), as for the other reasons.

**Men.** Seats, camera, muzzle and boxes follow the hull as it lies; the camera stands over its middle, level. Out: 12 places round it on the ground at any height within 150 u, then a wider ring, then the deck; each is checked for room and for a wall between.
A hull that comes down on an enemy kills him (its belly at any speed, else `CRUSH` 80 u/s), a friend is set beside it; a wreck that falls does the same.

## The bot driver (`CONFIG.TANK.AI.ON`, off)

Roads from `LAYOUT.roads`. At load every road is checked on the clearance grid and led round what stands on it (up to 240 u aside); a road with no way
is left out and named in the log. Goal = the flag the director's plan is short of, among those it can reach. It stops up to 12 s for a tank it sees.

## Tests

`node test/test_tank_core.mjs [seed] [quick]` (g3 set, lab set, fuzz of men against hulls), `node test/test_tank.mjs [scenario]`, both with
`node --jitless ... time` for timings. `node test/test_tank_fall.mjs [scenario] [grids=<grids.json>]`: holes and drops; with `grids=` (layout.json beside it) also the rim and the drops of the real map. One seed of the core takes 30 s, the whole of `test_tank` 6 s. `node test/test_tank_up.mjs [scenario]`: paint and upgrades from a server.

## Hit, burning, burnt out (`src/36_tank_burn.js`, 24 Dec 2026, simulated)

Asked for by skink52 after the second drive. Numbers: `CONFIG.TANK.BURN`, `RULE.WRECK`. Looks only: fire costs no health.

| Health | Shows |
|---|---|
| over 75 % | nothing |
| 75 % | thin grey smoke from the engine deck |
| 50 % | black column, about 400 u high; the damaged paint starts here too |
| 25 % | the same, and fire with its light and sound |
| 0 | explosion with sound, three more at 0.9, 1.7 and 3.1 s (its rounds), then the burnt hull |

The wreck burns 30 s, smokes black until 58 s, thinly until 71 s, and goes after 75 s (`RESPAWN` is 100, so its entities are free again). It is solid (map: `solid 6`): cover from CS2's bullets too, and men cannot walk through it.
A man who stands where it comes to lie is set beside it (`tbFree`, asked at 0.05, 0.4 and 1.2 s). A tank that presses for 2 s still breaks it up.
Map: `cf_tank_<id>_thin`, `_dark`, `_burn`, `_death` (particles of `models/tanks/burn_fx.py`; without them the stock smoke and fire) and `_fire` (sound). At most 185 sprites a tank. Sprites near a camera fade, and the smoke leaves the left rear corner outwards, so the driver can aim.
Looked at in the yard in CS2 on 24 Dec 2026: the aim stays free of smoke. Not known yet: whether bots walk against the wreck (it makes no nav obstacle).

The man at the roof gun holds his own knife (`MG.KNIFE`): it is never taken or replaced, his guns are away and come back with their rounds. MOUSE1 fires the gun and therefore **also swings the knife**; cs_script has no call that stops this
(Monsoon had the same and saw sparks when the swing met the hull). `MG.KNIFE: false` = empty hands. Look at it in CS2 first.
