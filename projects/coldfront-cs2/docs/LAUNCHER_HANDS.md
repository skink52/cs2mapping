# The four launchers in CS2's hands

23 Dec 2026. For `models/aa` version 2 (corrected against photographs). **Everything here is simulated**: Valve's own clips, arms and agents, decoded from the
installed game and posed outside CS2. Nothing was compiled or seen in CS2. No model or script was changed for this page.
Units are Source units. **Model frame** = the launcher's own axes (origin in the fist, x forward, y left, z up). **Gun frame** = the bone `weapon_offset`.

## What is wrong today
1. **The models cannot follow the hands.** They have one bone (`root`), no attachments, no body group and no `weapon_metadata`. CS2 ties a gun to the hands by
   bone names. What it does with such a model is unknown.
2. **The origin is in the wrong place for it.** With the right bones added, all four would float 2 to 3 u ahead of and 3 to 4 u above the right fist.
3. **Three of the four stock weapons are wrong.** Nova, MAG-7 and Sawed-Off slide the left hand 4.0 to 4.5 u along a pump when they fire. Our tubes have no pump.
4. **The left hand has nothing to hold**, or is buried in metal (Stinger: half of it is inside the grip box).
5. **The triggers sit too high** for CS2's index finger on three of the four.

## Exact changes for the model job
Turn 0 and scale 1 for all four. The move is added to every vertex, giving its place relative to `weapon_offset`.

| | Panzerfaust `cf_at_w` | RPG-7 `cf_at_e` | Stinger `cf_aa_msl_w` | Strela `cf_aa_msl_e` |
|---|---|---|---|---|
| **Stock weapon now -> new** | nova -> **`weapon_ump45`** | mag7 -> **`weapon_mp9`** | xm1014 -> **`weapon_xm1014`** (keep) | sawedoff -> **`weapon_sg556`** |
| Why | upright left fist, 11 u ahead of the right hand, where the front grip is | two upright fists about 5 u apart, like the RPG's two handles | cupped left hand under the grip box, strong kick | cupped left hand under the battery can |
| **Move (x, y, z)** | **(-2.81, 0.19, -3.33)** | **(2.71, 0.19, -4.56)** | **(-3.29, 0.19, -3.79)** | **(-3.36, 0.19, -3.08)** |
| Right hand holds | pistol grip | the REAR handle | pistol grip | pistol grip |
| Left hand holds | front grip | the FRONT handle | grip box, x 7.4 to 15.6 | battery can |
| **Handle edit** (model frame) | front grip centre x 11.55 -> 11.3; foot z 0.1 -> -2.0; 15 % thinner | rear handle origin (-5.7, 0, 2.0) -> (-4.8, 0, 1.0), its top stays at the tube; front handle 14 % thinner | box underside -> z 1.3 for x 7.4 to 15.6, z 0.6 for x 3.3 to 6.9; box starts at x 3.3; half width 1.15 -> 0.95; battery foot z -2.3 -> -0.4, red band z 1.0 to 1.7 | can centre z 2.0 -> 2.45, radius 1.36 -> 1.16; saddle and ring follow |
| **Trigger edit** | blade x 1.75 to 2.4, down to z -0.25; bow down to z -0.4 | trigger and bow move from the front to the rear handle, on a small plate: `trigger(k, -4.1, 2.55, 0.55, 1.9)` | none | `trigger(k, 1.2, 1.25, 0.55, 2.0)`; housing underside z 1.0 for x 1.4 to 3.1 |
| Other | tube rear x -21.0 -> -23.0, or the pipe ends inside the shoulder | | | |
| **`muzzle_flash`** on `weapon_offset` | (10.89, 0.19, 1.87) | (8.51, 0.19, 0.34) | (16.51, 0.19, 1.01) | (14.84, 0.19, 2.12) |
| **`m_vecMuzzlePos0`** (vdata) | (32.69, -5.13, -2.02) | (26.06, -4.78, -0.88) | (34.69, -4.28, -2.22) | (32.16, -5.09, -1.49) |
| Bones under `weapon_offset` | bolt, clip, release, trigger, shelleject, ag1_hand_r | chargehandle, clip, trigger, ag1_hand_r | loader, shell1 to shell4, ag1_hand_r | chamber, clip, trigger, ag1_hand_r |
| Bind position of `weapon` | (6.303, -0.193, 3.843) | (7.686, -0.193, 6.411) | (1.035, -0.193, 4.451) | (6.857, -0.193, 3.487) |

The handle, trigger and tube edits are ready as a patch for `tubes.py`: `D:/work/warfare3/models/hands/launchers_hands.patch`. The patched copy passes `check.py`
(budgets, meshes, charts, hulls), except the back-face picture test, which needs numba and was not run. Run it, rebuild `parts.json`, and look at the longer Panzerfaust in the rack.

**Keep two models of each launcher.** The rack and pick-up props keep today's origin and `root` bone. The hand-held one is a new `.vmdl` with the move baked in.

### Building the hand-held model
Easiest: `tools/weapons/build_weapon.py` (stock model decompiled, our mesh and hull swapped in). `shift_wo` = the move; `bore_wo` = (0.19, z of `muzzle_flash`). It reads GLB or FBX, so export the tube to GLB first.
- Bones: `weapon` (root), `weapon_offset` at (0, 0, 0) under it, then the ones in the table at their stock positions; `ag1_hand_r` at (-3.411, 0.193, -4.507). All our vertices on `weapon_offset`.
- Vertex in the model file = bind position of `weapon` + move + our vertex. Weapon files point along **+x**; our SMD writer swaps x and y, so do not reuse those files.
- Attachments: all the stock ones stay (`shell_eject`, `weapon_holster_center`, `camera_inventory`, stattrak, nametag, keychain, each `_legacy` twin). Only `muzzle_flash` moves.
- Body group `body` with `body_hd`, `body_legacy`, `body_hidden`; our mesh in the first two.
- Keep the stock skeleton reference (`animation/skeletons/weapons/<gun>.vnmskel`), the five animations, `prop_data`, and `weapon_metadata` with `is_unified_model = true`. Remove the shell-case and magazine events and the sticker markup.
- Physics: **one small convex hull** on `weapon_offset`. A full-mesh hull crashed when a weapon was dropped (an earlier map).

## What the script and the vdata must change
- `07_cfg_weapons.js`: `WEAPON: { at: { w: "weapon_ump45", e: "weapon_mp9" }, aa: { w: "weapon_xm1014", e: "weapon_sg556" } }`. `laClass` is built from it. The comments
  there and in `45_launcher.js` say "shotgun classes"; also correct the `weapons.vdata` row in `SCRIPT.md`.
- No class of the script's own kits uses these four. If the server's shop or plugin sells one of them, it would show up as a launcher: not checked.
- `scripts/weapons.vdata` (does not exist yet), for each: `m_szWorldModel` = the hand-held model (one model serves first and third person); `m_vecMuzzlePos0` from the table;
  `m_szAnimSkeleton` stays stock; `m_iMaxClip1` 1; reserve 0; `m_bIsFullAuto` false (all four are true in stock); damage 0, one bullet; `m_flMaxSpeed` 200 for both values. sg556 only: `m_nZoomLevels` 0.
- The script never calls `SetModel` on a weapon, so nothing else is needed. The rocket starts at the eyes, so its path does not change.

## How well it fits (simulated)
Share of the glove inside the metal, and the deepest point. The seven stock guns in the same test: right hand 6.6 to 15.4 %, up to 0.65; left 1.5 to 8.7 %, up to 0.47.

| | Right hand | Left, first person | Left, third person | Crosshair clear by, idle / firing | Head / collar into the tube |
|---|---|---|---|---|---|
| Panzerfaust | 13.3 %, 0.62 | 7.6 %, 0.47 | 5.9 %, 0.44 | 176 / 163 px | 0.6 / 0.9 |
| RPG-7 | 9.5 %, 0.54 | 13.6 %, 0.50 | 7.9 %, 0.54 | 168 / 160 px | 0.5 / 1.0 |
| Stinger | 8.9 %, 0.69 | 3.9 %, 0.29 | 17.9 %, 0.59 | 105 / 105 px | 1.4 / 1.4 |
| Strela | 11.6 %, 0.65 | 9.9 %, 0.54 | 3.7 %, 0.33 | 163 / 162 px | 1.3 / 1.4 |

- The left hand does not move on the gun while firing. The camera never cuts the tube in any frame of idle, draw, fire, reload or inspect.
- Our triggers now lie where the stock triggers are, within about 0.3 u (the xm1014 has no trigger bone; judged from its mesh).

## Choice for skink52: the RPG-7
On a real RPG-7 the right hand is on the front handle with the trigger, the left on the rear one. CS2's left hand is always in front. The table keeps the outline of the photographs and moves the trigger to the rear handle.
The other way is an invented third handle under the front of the tube, on `weapon_mac10`. It changes the outline and puts the head 1.4 u into the tube.

## Test in CS2
Compile **one first: the Panzerfaust on `weapon_ump45`**. With a second player watching:
1. In the hands at all, in first and third person? If it hangs beside the hands or at the feet, the bones are wrong.
2. Both fists on their grips: standing, crouched, running, on a ladder, aiming 60 degrees up and down.
3. Fire once: one `OnGunFire`, one rocket, no second shot, no zoom, no shell case, left hand still. Magazine shows 1, then 0.
4. **Drop it** (G), let the other player pick it up, die with it, end the round. Nobody may crash.
5. The second player sees our model, not a UMP.
6. Third person: how bad is the tube in the cheek? Then the other three, one at a time.

## Stays unknown until then
- Whether CS2 crashes on, or how it draws, today's one-bone models.
- Whether the vdata reaches every client, and what a client predicts with a clip of 1.
- CS2's aim and movement layers and any hand correction it adds; bots holding one.
- Known limits: no stock reload loads a rocket at the front, and the script never starts one. In third person the tubes stay 0.5 to 1.4 u in cheek and collar. Moving the anti-air tubes 1 u to the right gained only 0.3 to 0.4 u, so it is not proposed.

Pictures and data (this PC only, holds game files, never in git): `D:/work/warfare3/models/hands/` - `sheet.png`, `renders/`, `MEASURE.md`.
