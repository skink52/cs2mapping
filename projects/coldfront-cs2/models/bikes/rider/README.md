# The riders of the motorbikes: hands that stay on the bar

AI-generated (Claude) for skink52. For build v23's fault "the hands don't move as the handlebars do" (issue 4 of 1 Jan 2027).

An invisible carrier (`<b>_rig_d`, `<b>_rig_p`) holds a riding pose, the man's own uniform hangs on it by `!bonemerge`. The carrier has **one pose for every 2 degrees of steer** (-40 to 40) **and 13 steps of lean**, solved so that the gloves one sees close round the grips.
The script plays the clip that fits and draws the fork at the angle of that clip: hands and bar are one pose. Nothing is solved while the game runs, no prop is added.

| File | What |
|---|---|
| `families.py` | measures our uniforms: 5 bodies (`W` `G` `N` West, `E` `A` East) with their own arm lengths and glove sizes, and which uniform has which. `S` = CS2's own skeleton, for any other model. Writes `<work>/families.json` (not for git: joints of CS2's skeleton) |
| `ride.mjs` | the poses: `driver(body, bike, steer, lean)`, `passenger(body, bike, lean)` |
| `check.mjs` | all 3,024 poses: hand on the grip, boot on the peg, no jump between neighbours, arms and wrists possible |
| `rigs.mjs` | writes the carriers `cfr_ride_w` (1,890 clips) and `cfr_ride_e` (1,134) |
| `ride_clips.json` | body of each uniform, bodies each carrier knows: goes into `LAYOUT.models.bike_ride` (`tools/export_layout.py`) |
| `arms.mjs` | `driverClip`, `passengerClip`: the reference the script (`src/38_bike.js`) is tested against (`node test/test_bike.mjs hands`). `driverArms`: the rejected way with six arm props |
| `pack.py` | runs the four above and packs the source `rider` of `tools/own_addon.py`. `--old` also packs build v23's carrier `cfr_rig` |
| `look.py`, `compare.py`, `parts.py` | pictures; the rejected way (arms as props: seams at shoulder and elbow, up to 2.7 u too short at 40 degrees) |
| `lab/` | test map `mg_cfr2_rider` with eight bikes: `lab.py make`, `lab.py build`, `see.py` |
| `carrier.mjs`, `poses.mjs`, `bike_points.json` | the carrier of build v23 |

Clip names: driver `d<body>_s<00-40>_l<00-12>` (20 = straight, 06 = upright, + = left), passenger `p<body>_l<00-12>`. Lean steps are 6.33 degrees; at most 6 either way up to 14 degrees of steer, 4 up to 24, 2 beyond.

**Run `pack.py` again** when a uniform's body or gloves change, a uniform is added, or `../parts.json` changes (grips, pegs, seats). It measures `D:/work/warfare3/stage/own_addon`; another place: `RIDER_UNIFORMS=<addon>`.
