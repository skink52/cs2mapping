# The tank: what is built and how to read it

Everything here is simulated (node stand-in), nothing was run in CS2. Files: `src/05_cfg_tank.js` (every number), `src/11_grid.js` (the baked ground),
`src/30_vehicle.js` (seats, damage, deaths of any vehicle), `src/31_tank_core.js` (pure maths, no engine), `src/32_tank_apply.js` (pose to entities,
architectures A and E), `src/33_tank.js` (the game). What the map must have: `SCRIPT.md`, "What the map must have".

## Controls

W S drive, A D turn, Shift slow, mouse aims, MOUSE1 main gun (one shot in 5 s, held = again), E short = out, E held 0.35 s = the other seat when it
is free. Seat 2 is the roof gun: he stands in the hatch, can be shot, gun gets hot after 5 s. One prompt (`TANK` / `GUN SEAT`), one hint a player
(`HOLD E: ROOF GUN`), one line when a track is hit.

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
- Left alone for 90 s away from home it goes back with the damage it has.
- Damage by plate: `CONFIG.TANK.DMG`. A mine stops it for 3 s, then it crawls 8 s; the guns go on.
- Wreck: 45 s, or 2 s of pressing by another tank. It is a wall for tanks.
- Shells: 4,500 u/s, splash 110 to 260 u, weaker past 2,800 u, no more than 1,500 u out of the own base. Muzzle in a wall: it goes off there.
- Wedged: only against a wall and after both directions were tried (0.8 s each, 4 s in all, under 20 u moved) it is set down at the nearest free place it can see, once in 30 s.
- At the rear of a damaged tank a short E gets in, a held E repairs.
- Something solid the grid does not know stops it (sphere trace every 2nd tick) and is named once in the log: put it into the grid.
- Men are pushed aside; an enemy at speed is run over, a friend or a man under deploy cover never.

## The bot driver (`CONFIG.TANK.AI.ON`, off)

Roads from `LAYOUT.roads`. At load every road is checked on the clearance grid and led round what stands on it (up to 240 u aside); a road with no way
is left out and named in the log. Goal = the flag the director's plan is short of, among those it can reach. It stops up to 12 s for a tank it sees.

## Tests

`node test/test_tank_core.mjs [seed] [quick]` (g3 set, lab set, fuzz of men against hulls), `node test/test_tank.mjs [scenario]`, both with
`node --jitless ... time` for timings. One seed of the core takes 30 s, the whole of `test_tank` 6 s.
