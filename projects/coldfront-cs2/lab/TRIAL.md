# The tank trial, 23 Dec 2026, in the evening

**Moved (skink52, 14:10):** the trial comes after Monsoon's map compile, about 17:30 to 18:30. It starts when the management session writes "PC is quiet for the tank": then `drain` and `freeze.py on`, one timed start (`try_tank.py --go --check 28`, a window for about 3 min), then its go-ahead to skink52. If that start takes over 2 minutes, open the game before they come. The times in the table below count back from the trial.

**17:50:** the starter now also runs beside a compile that is down to one core (it still refuses when the compilers use more than 2.5 cores or the light is being made). Mode is `drain`, agents frozen; the governor runs until about 22:55.

skink52 double-clicks `lab/TRY_THE_TANK.cmd`, sits in the tank, tries six things, changes numbers by chat words. The real map's own tank code runs in the test
yard, so every word is a number of `src/05_cfg_tank.js`. **All of this is simulated or checked offline. None of it has run in CS2 yet.**

What can start, best first. The launcher picks by itself and needs no edit:

| There and compiled | Then they get |
|---|---|
| new script, map `mg_tanklab_own`, all 7 tank models | our own tank |
| new script only | the grey stand-in with the real map's driving, turret and view |
| neither | nothing: "The new tank is not ready on this PC yet. Tell Claude". The tank of 22 Dec only with `try_tank.py --go --old` |

## Before the slot (no CS2; `governor.mode` = `low`)

`D:\work\warfare3\governor.py` holds every new Python and Node program while its mode is `drain`, also `trial_map.py`, `deploy_addon.py` and the tests. So: `low` (or `free`)
for this part and for steps 1 and 2 of the slot. `rcompile.py` and `try_tank.py` are never held.

```
cd /d D:\work\warfare3
set R=C:\source1\cs2mapping
set L=%R%\projects\coldfront-cs2\lab
python %L%\tools\trial_map.py --check
```
- `OK: the stage is the newest tank`: go on. `OLD: ...` and the tank builder has finished: `python %L%\tools\trial_map.py --tank w`. It must end with `matches the contract data` and show no `BAD`.
  (`--tank e` for the other tank, `--from <folder>` for another build.)
- **The script is built and checked; do not build it again when only the tank changed.** `real_yard.test.mjs` fails when the staged script is not what the sources give. If it has to be
  built again (`node %L%\tools\build_real.mjs`), run all checks after it: `sh %L%/out/trial/checks4.sh` (about 15 min on three busy cores).
  It takes `src/` of `D:\work\warfare3\snap\b2`: commit 081f9b40 plus one line for bots in `00_cfg_core.js` (23 Dec 10:39). Its tank files are the same as the project's present ones.
- The window beside the game: `python %L%\test\try_tank_test.py` once while nobody types and no CS2 runs. If a line about the keyboard fails, put `--no-panel` behind `--go` in both `.cmd` files.

## In the slot (cmd; CS2 closed)

```
cd /d D:\work\warfare3
set R=C:\source1\cs2mapping
set L=%R%\projects\coldfront-cs2\lab
set A=C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive\content\csgo_addons\mg_tanklab
set W=python C:\source1\cs2port\autoport\watchdog.py --heartbeat 60
```
| | Command | Time (guess) |
|---|---|---|
| 1 | `python -B -I %R%\create\deploy_addon.py --addon mg_tanklab --tree %L%\out\trial\addon --record-dir %L%\out\trial\deploy --show` | seconds. Dry run |
| 2 | `python -B -I %R%\create\deploy_addon.py --addon mg_tanklab --tree %L%\out\trial\addon --record-dir %L%\out\trial\deploy --apply` | seconds. Not `deploy_lab.py`: that is the old lab |
| 3 | `python %R%\tools\rcompile.py asset "%A%\maps\scripts\mg_tanklab.js" --force --log %L%\out\trial\rc_script.log` | 10 s |
| 4 | `python %L%\tools\try_tank.py` | seconds. Must say `a grey stand-in`, `Script: the new one, compiled` and `Everything is there`. **From here the trial works** |
| 5 | `python %L%\tools\try_tank.py --go --check 40` | 2 min. Starts CS2 in front, ends it. Last line must be `CHECK GOOD`. Open the picture it names |
| 6 | `%W% --label "tank models" --expect 180 --stall 600 --max 900 --log %L%\out\trial\wd_own.log -- python %R%\tools\rcompile.py asset --list %L%\out\trial\own_compile_list.txt --log %L%\out\trial\rc_own.log` | 3 min |
| 7 | `%W% --label "own tank map" --expect 120 --stall 600 --max 900 --log %L%\out\trial\wd_map.log -- python %R%\tools\rcompile.py map "%A%\maps\mg_tanklab_own.vmap" --preset nav --log %L%\out\trial\rc_map.log` | 2 min |
| 8 | `python %L%\tools\try_tank.py`, then `python %L%\tools\try_tank.py --go --check 40` | must say `our own tank`, then `CHECK GOOD` |

Without a finished model stop after 5. For baked light in 7: `--preset full --novis` (5 min); the present yard has none either.
A newer tank later: `trial_map.py --tank w`, then steps 1, 2, 6, 7, 8. Until 6 and 7 are done the launcher takes the stand-in by itself.

**Look at in step 5 and 8, in this order**
1. The console has `yard: ... old things put away`, `TRIAL {...}`, `trial seated at ... build ...`, no `error`. The check compares the build with the one in the content folder.
2. The picture is behind the tank, not inside it or under the floor. The small window lies over the game ("shown N of N" is only what Windows says; the picture decides).
3. `memory: ... CS2 took N`: if N is over 15, raise `NEED` in `tools/try_tank.py` to N + 1.
4. By hand, `python %L%\tools\try_tank.py --go`: W moves it. The turret stands on the hull and does not shake. In 8 the tracks run and sit under the hull.
5. The player's own crosshair in the middle (if not: `!cross` gives a small white one of ours; write down which). A small red crosshair where the shell will land. Look for a pistol or arms in the picture and a click on MOUSE1: there should be none. A shot: a flash at the muzzle that does not hide the target, `GUN LOADS 5` at the top left, the red crosshair broken and dark until it is ready.
6. `!street`, `!kerbs`, `!range`, `!cam near`, `!rock`, `!bend`, `!fast`, `!numbers`, `!reset` answer, and the text at the left can be read. Hold E for half a second: `ROOF GUN` and a bar at the left, then the roof gun, and MOUSE1 fires it. Hold again: back at the wheel. Tap E: out. `!home`: back in.
7. Type in the chat, then W: CS2 has kept the keyboard.

## The afternoon

| When | What |
|---|---|
| 35 min before | The session that owns the governor starts it anew, long enough to last past the trial: `python D:\work\warfare3\governor.py --root <pid of its claude.exe> --mins 240`. The present one ends by itself (90 min by default) and **lets every held program go at once at its end**. Stop the old one first |
| 30 min before | `drain` into `governor.mode`; check that `governor.log` has a new `drain` line; let the running jobs end. The same for other projects' jobs. No compile, no render, no bake, **no test server** (a dedicated server is a cs2.exe too: the launcher then says "Tell Claude") |
| 10 min before | `python %L%\tools\try_tank.py` must say `Everything is there`. It refuses under 16 GB of memory left to promise (commit); one start took about 15 (22 Dec), 20 or more is comfortable |
| Trial | They play. The governor leaves the launcher alone. **Do not start `lab/tools/hush.py`**: it would freeze the launcher and its window |
| after | `low` again. The numbers are in `lab\out\try_<time>.json`, written at every change |

## If something is wrong

| What | Do |
|---|---|
| our own tank looks broken | `python %L%\tools\trial_map.py --off`: the launcher takes the stand-in again. Nothing to compile |
| the new script does not run | roll back, below, then step 3, then `try_tank.py --go --old` |
| that fails too | the script, the map and both compiled files of 22 Dec are in `lab\out\before_trial\` |
| the window beside the game disturbs | `!sheet` in the chat, or `--no-panel`. `!help` shows the same text in the game |
| "You are not in the tank yet" in the black window | M, pick a team, wait 5 s, `!tank` |

Roll back (without `--apply`: only says what it would do):
```
python -B -I %R%\create\deploy_addon.py --addon mg_tanklab --record-dir %L%\out\trial\deploy --rollback %L%\out\trial\deploy\<manifest>.json --apply
```
The manifests are `mg_tanklab_deploy_<stamp>.json`. After several deploys: **the newest first, then the one before it, down to the first.** A manifest only touches files that still hold
what its own deploy wrote, so the first one alone would leave a script of a later deploy as it is.

## The words

| Word | One step | Limits | Typed number means |
|---|---|---|---|
| `!speed` | 15 % | 50 to 160 % | u/s on the ground under the tank; the other grounds go along |
| `!start` `!brake` | 25 % | 40 to 300 %, 40 to 200 % | u/s2 |
| `!roll` | 25 % farther | 30 to 300 % | seconds from street speed to a stop without a key (now 1.5) |
| `!turn` | 15 % | 50 to 200 % | degrees a second, standing |
| `!bend` | 15 points more speed kept | 20 to 100 | % of the speed kept in a held turn (now 40) |
| `!turret` | 25 % | 40 to 300 % | degrees a second |
| `!reload` | 25 % longer | 2 to 8 s | seconds |

Alone or with `more`: up. With `less`: down. Each answers old and new, `TURRET  40 -> 50`. `!cam near`, `far`, `high`, `low`; `!rock` and `!reverse` (A and D swapped when it rolls backwards) on and off.
`!fast` = a second set (speed x 1.25, turret 65, bends keep 65 %), `!fast` again = back to the first; each set keeps its changes. `!numbers` shows all, `!reset` brings back the real map's.
`!home` puts the tank back and them into it, `!tank` puts them in where it stands (at the roof gun when somebody else drives). `!street` `!kerbs` `!ramps` `!range` go there (yard only). `!help` the sheet and all words. In the console: `tt speed less`.
Every change writes `TRIAL {...}` to the console and to the `.json` (first, last, changed; `FAST` = which set was on at the end).

## What they say, and which number changes

All in `src/05_cfg_tank.js`, unless the table says otherwise. If they used the word, take the number from the `.json` instead of the step here.

| They say | Number | Now | First step |
|---|---|---|---|
| too slow / too fast | `DRIVE.STREET`, `ROAD`, `FIELD`, `REV` together. **Ask where**: yard and street 300, kerb lane 400, south field 240 (`trial at` in the log names the ground) | 300, 400, 240, 150 | 15 % |
| sluggish at the start / jumps | `DRIVE.ACC` | 170 | 25 % |
| slides on / stops dead | `DRIVE.COAST` (no key), `BRAKE` (S) | 200, 420 | 25 % |
| turns too slowly / nervous | `DRIVE.PIVOT` (standing), `WFAST` (at speed) | 45, 36 | 15 % |
| like mud in bends | `DRIVE.TURN_DROP`: a held turn takes 300 down to 120 | 0.6 | 0.35 |
| backwards it steers the wrong way | `REV_STEER` | false | true |
| turret too slow / too quick | `TURRET.YAW`, `PITCH` | 40, 30 | 25 %. A half turn takes 4.5 s now |
| the gun loads too long | `GUN.RELOAD` | 5 | 4 |
| bumpy over kerbs / floats | `FIT.TAU` | 0.06 | 0.03 up / down |
| view too near / too far | `CAM.TOWN[0]`, `OPEN[0]` | 420, 520 | 40 |
| view too low / too high | `CAM.TOWN[1]`, `OPEN[1]` | 100, 110 | 20 |
| view jumps between near and far | `CAM.EASE` (it goes out by itself on the kerb lane and the south field) | 1.5 | slower change; or `OPEN` = `TOWN` |
| view hangs behind near walls | `CAM.RET`. **Town only** | 0.3 | 0.1 |
| picture bobs | 0.15 s, fixed in `taCam` of `src/32_tank_apply.js` | | 0.25 s |
| turret shakes against the hull | `LAB.TURRET_MOUNT` in `src/01_cfg_lab.js` | "move" | the other form |
| `!rock` is better | **no number yet**: the real map's tank does not lean. `TR_ROCK` and `trRock` of `debug/98_trial.js` go into `src/32_tank_apply.js` | off | as tried |
| "no weight", but `!rock` was not it | `DRIVE.ACC` and `COAST` down | 170, 200 | 25 % |
| misses SPACE as the brake (22 Dec had it) | `tkKeys` in `src/33_tank.js`, `IN_SETS.driver` | S brakes | ask first |

**Do not take from the yard:** the view against houses (the yard's walls are 160 u high, the camera looks over them), `CAM.RET`, the aim near walls. Ask these in the town, or at the next look at the map.

## The town (second launcher), only when these hold before 15:00

No black walls, over 60 fps, the map compile and the server tests of the normal script are done, step 5 above is good. **It puts a trial script into mg_coldfront: put
the normal one back afterwards, and never copy the trial one to a server.** (Paths as above; `<stage>` = the stage folder of the last normal `make_addon.py` run.)

```
node %L%\tools\make_trial.mjs --in <stage>\addon\maps\scripts\mg_coldfront.js --out %L%\out\trial\town\maps\scripts\mg_coldfront.js
python %R%\create\test\api.py --strict --check %L%\out\trial\town\maps\scripts\mg_coldfront.js
sh %R%/create/test/tscheck.sh %L%/out/trial/town/maps/scripts/mg_coldfront.js
python -B -I %R%\create\deploy_addon.py --addon mg_coldfront --tree %L%\out\trial\town --record-dir %L%\out\trial\deploy_town --show
python -B -I %R%\create\deploy_addon.py --addon mg_coldfront --tree %L%\out\trial\town --record-dir %L%\out\trial\deploy_town --apply
python %R%\tools\rcompile.py asset "%A%\..\mg_coldfront\maps\scripts\mg_coldfront.js" --force --log %L%\out\trial\rc_town.log
python %L%\tools\try_tank.py --go --town --check 60
```
Back to the normal script (several deploys: newest manifest first):
```
python -B -I %R%\create\deploy_addon.py --addon mg_coldfront --record-dir %L%\out\trial\deploy_town --rollback %L%\out\trial\deploy_town\<manifest>.json --apply
python %R%\tools\rcompile.py asset "%A%\..\mg_coldfront\maps\scripts\mg_coldfront.js" --force --log %L%\out\trial\rc_town_back.log
```
Until this is done the launcher says `The town is not ready for the tank test yet.` In the town a long E does go to the roof gun, as in the real map: the HUD says so there.

## Limits of the yard

No HUD (thin lines and the text at the left stand in for it: `lab/debug/97_yard.js`), no enemy, one tank. Keys and seats are the real ones. `97_yard.js` leaves the drawing to the real HUD as soon as an entity `cf_hud` is on the map:
for that `trial_map.py` would have to add `cf_hud` to `cf_hud_8` (`custom_hud_layout`, as `tools/gen/play.py`), the addon the compiled `panorama/` files of `tools/cf_hud.py`, and the yard be compiled again.
The tank takes no damage; `!hurt` shows the three steps of damage one after the other, `!boom` blows it up (`!home` = a new one), `!paint` the shop's paints one after the other. With the stand-in, turret and gun are one piece that tips as a whole, its sound is a lorry's, the muzzle flash is a small explosion, and it has no moving tracks.
No reload sound for the driver, here and in the real map. Until 24 Dec 2026 the yard had none of the script's sound entities and no `soundevents` file, so guns and explosions were silent there; `trial_map.py` adds both now.

## Checks

`sh lab/out/trial/checks4.sh` runs all of them (api, types, launcher, yard with both tanks, town) and must end with `end 0` and no `!!`. One by one: `node lab/test/real_yard.test.mjs` and `--own`,
`node lab/test/town_trial.test.mjs`, `python lab/test/try_tank_test.py` (`--no-window` while CS2 runs or somebody types), `python lab/tools/make_lab.py` (the old lab).
