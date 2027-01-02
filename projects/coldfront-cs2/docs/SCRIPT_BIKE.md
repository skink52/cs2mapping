# Motorbikes on mg_coldfront

AI-generated (Claude) for skink52, 28 Dec 2026. **Simulated only.** The one thing seen in CS2 is the figure on the invisible carrier (lab map mg_cflab).
Code: `src/06_cfg_bike.js` (every number), `src/37_bike_core.js` (motion, no engine call), `src/38_bike.js` (the rest). Tests: `test/test_bike.mjs`. Off: `CONFIG.BIKE.ON = false`.

## Rules

- Two bikes a side, never more. First at 0:20, back 45 s after a loss, a wreck lies for 20 s. Empty, farther than 400 u from its place and nobody within 600 u for 60 s: it goes home with the damage it has.
- `E` at a bike: the driver's seat, then the back seat. `E` again gets off, not faster than 150 u/s (`TOO FAST`). Own side only, as with the tanks. Bots never ride.
- Low simulator level, no self-driving (skink52, 28 Dec): only the driver throttles, brakes and steers. Top speeds: road 500, street and yard 420, field 330, ford 200, 60 backwards. A hill pulls: slower up, up to a third faster down.
- It climbs up to 46 degrees, also from a stand, and shakes its way up flat steps; let go on a hill it stands. Off a crest at speed it flies and lands. Brake and bar together above 200 u/s: the back slides out and it turns tighter. It turns only while it rolls.
- Kerbs up to 12 u are rolled over, steps over 17 u, steeper ground, house insides and the enemy's base are refused. In deep water the engine dies and the riders are set down on the way they came.
- Straight into something faster than 300 u/s: riders thrown off, 25 to 60 damage, never dead by it.
- Men: pushed aside. An enemy hit faster than 220 u/s loses 60 to 80 health, once in 1.2 s; the bike loses 40 % of its speed.
- Health 600: about 20 rifle rounds on the machine. A grenade within about 100 u, a rocket, a tank shell or a tank over it end it. Smoke at half. Riders of a destroyed bike are thrown off with 30 damage; the blast itself counts besides.
- Riders are hit as men: body x 0.8 (vest), head x 3. The shot that kills takes him off the bike first, so he falls beside it as himself.

## Entities for the map

`<b>` = `cf_bike_<w|e>_<1|2>`: four bikes, 13 entities each (14 with the gun). Any place under the map will do; the script parks them itself. A bike without the entities marked * stays away, with one line in the log.

| Name | Class | Keys |
|---|---|---|
| `<b>_body` * | `prop_dynamic` | body model of its side; collision that stops bullets but not men (form `excl`, as the tank's hull); skin 0, 1 = burnt |
| `<b>_fork` * | `prop_dynamic`, not solid | origin of the model = `steer_pivot`, drawn straight ahead in the bike's own axes |
| `<b>_wheel_f`, `<b>_wheel_r` * | `prop_dynamic`, not solid | `cf_bike_<w or e>_wheel`, one model for both; origin = the hub |
| `<b>_rig_d`, `<b>_rig_p` * | `prop_dynamic`, not solid | the invisible carrier of its side, `cfr_ride_w` or `cfr_ride_e`: a pose for every 2 degrees of steer and 13 steps of lean (`models/bikes/rider/README.md`); `IdleAnim` and `StartingAnim` = `dW_s20_l06` / `pW_l06` (East: E), both loop modes `ANIM_LOOP_MODE_LOOPING`, `use_animgraph 0` |
| `<b>_fig_d`, `<b>_fig_p` * | `prop_dynamic`, not solid | any uniform of its side; `parentname` = its rig, `parentAttachmentName !bonemerge`, `useLocalOffset 1`, `local.origin 0 0 0`, `local.angles 0 0 0`, `local.scales 1 1 1`, `use_animgraph 0` |
| `<b>_hit` | `prop_dynamic`, invisible, `excl` | box over the seats, x -36 to 4, y -9 to 9, z 32 to 74 (bike's own axes): stops the bullets that hit a rider. Must not be larger |
| `<b>_stand` | `prop_dynamic`, not solid | the folded-out side stand, origin as the body. Seen only while the bike is parked with nobody on it; without this entity it parks upright |
| `<b>_cam` | `info_target`, `spawnflags 2` | what both cameras follow |
| `<b>_smoke` | `info_particle_system`, start off | the tank's thin smoke at a third of its size |
| `<b>_snd` | `point_soundevent` | an engine loop, start off |
| `<b>_gun` | `prop_dynamic`, not solid | wish, not read by the script: a rifle hung on the passenger's right hand (parent `<b>_fig_p`) |

Places: `LAYOUT.bikes` = `[{ id: "w1", side, at, yaw }]`, two a base, found by `bikes()` in `tools/export_layout.py` near the tank park, off its way out and 110 u from every deploy point. The map has to draw nothing there.
Numbers of the model: `LAYOUT.models.bike_w`, `bike_e` from `models/bikes/parts.json`; what is missing comes from `CONFIG.BIKE.MODEL`.
The carriers stand at the bike's own origin. The script plays the clip that fits steer and lean on them, and turns the fork about `steer_dir` through `steer_pivot` to the angle of that clip, so that the hands hold the bar (`LAYOUT.models.bike_ride`: which body a uniform has; without it the old carrier, moved by `pose_shift`). It sets skin `burnt` on body, fork and wheels. `exhaust` is exported for whoever wants a puff of smoke there; the script does not use it.
Figures are named in the map directly; the lab used copies from a `point_template`. Same keys, but the direct way is not seen in CS2.

## How the passenger shoots

The script fires for him, as at the tank's roof gun (that way is proven in CS2). It is his own main weapon (his pistol when that one is empty) as it was put away when he sat down: its rounds, rate, damage and reload time from `CONFIG.BIKE.GUNS`, and what he fired is gone from it when he gets off.
Not his real gun: his body is hidden, 40 u under the ground, so his own bullets would start there; and CS2 has no way to hold a gun in the hands of a body that sits. The aim is the crosshair of his camera, the round leaves from his shoulder.
The cone is 0.012 standing and up to 0.042 at full speed. No round takes more than 95 health.

## How a hit finds its man

`OnBulletImpact` tells where a bullet ended. The script draws the line from the shooter's eye to there against its own boxes (machine, two bodies, two heads). It does not need CS2 to name the right prop, but it needs an impact: that is what `_body` and `_hit` are solid for.
A CS2 grenade tells the script nothing when it goes off: it is followed from `OnGrenadeThrow`, and where it is gone it has exploded.

## With a server

A bike that is destroyed with a rider on it is reported as `bike` and `bikeassist` (new words, `test/hooks_frozen.json` has them at the end of the list). A plugin that does not know them must ignore them. Kills by the passenger are `small`, by running over `runover`, as before.

## To try in CS2

1. Do the figures sit when they stand in the map without a template? Does a man's own model show after `SetModel`, shop skins too? Do skins with cloth or jiggle bones do any harm there (on a dead player they can crash clients; the figure is a prop)?
2. Is it smooth at 500 u/s and in bends, from the seat and from the roadside? Do the turning wheels flicker (their angles are worked out anew each tick)?
3. Shoot at a rider from the side, from above and against the sky: is he hit, is it the right one?
4. The passenger: do the rounds go where the crosshair is, at a stand and at full speed? Is the camera right?
5. A grenade beside a bike: is it gone at the bang, not before or after?
6. Shot dead on the bike: where does the body lie, does a figure stay behind, are camera and guns back after the next deploy?
7. A crowd at the bike, a wall on each side: does everybody get off, is anybody stuck?
8. Feel: speeds, bends, brakes, kerbs, the crash at 300.
