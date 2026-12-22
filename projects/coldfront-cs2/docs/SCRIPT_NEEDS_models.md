# SCRIPT_NEEDS_models: real models and skink52's answers (23 Dec, 00:30)

For whoever owns `src/` after the script review. Delete the file when done.

## Gunships (branch `cloud/coldfront-gunships` in `warfare-cloud`, `projects/coldfront-cs2/models/gunships/parts.json`; take it after its next "done")
- Read pivots, muzzles, fire / smoke / flare points from `parts.json` through the build, not by hand into the config.
- Body skins 1 and 2 (damage) are what `40_gunship.js` already sends. New: body group `wing_l` = `lost` at the start of the fall; propeller group `state` = `disc` at speed, `blades` when slow.
- `gunner_station`: origin = the eye `[20, 95, -60]`, brings its own guns. **There is no script call that shows an entity to one player only** (looked up in the typings). Plan: its own
  prop with a fade distance of about 600 u (`fademindist` / `fademaxdist`): the gunner sits in it, everybody on the ground is over 3,000 u away. Test in CS2 first; fallback: no station model.
- Hit boxes (`CONFIG.GUNSHIP.HIT.BOX` in `06_cfg_gunship.js`): the body box is 720 u long; the East's hull is 770 u. One box set a side, from the model's bounds. Check the radius `HIT.R` with it.
  Equal play: the larger hull is easier to hit, so compare the share shot down East against West in the simulation.
- The shared tail box (middle x -324) sits about 35 u behind the corrected West tailplane: about -300 there. Take all points from the `parts.json` of the last round (ready 23 Dec, 00:35).
- Wreck pieces are drawn at 1.5 times the flying scale: check that they fit the eight crash places.
- Not compiled yet: body groups and skins in the `.vmdl` files are the first thing to test.

## skink52's answers
- Support class at a streak of 5: a second rocket load (not grenades). `25_streak.js`, HUD text `+ ROCKETS`.
- Smoke, incendiary and HE grenades from the server's shop are given by the plugin. The script must not take them away: check the strip and re-arm code at deploy and at class change.

## Tank push-out: settled in CS2 (23 Dec, bots)
`excl` hull with the glide: 9 cases, 180 passes, 0 stuck, longest step 13 u. Keep the lab's numbers.

## AA guns, launchers, rack (merged 23 Dec, 01:00; `models/aa/README.md` and `parts.json`)
- `LAYOUT.models.aa_w`: trunnion `[0,0,60]`, muzzle `[84]`, seat `[-74,0]`. `aa_e`: trunnion `[0,0,60]`, muzzle `[88]`, seat `[-68,0]`. `tools/gen/play.py` places `guns` and `belt` 62 u up: **60**.
- `cf_aa_<n>_belt` is parented to `_guns` in the map; no script call. `CONFIG.AA.CAM_UP` stays 24: the ring sights lie on that line. `CAM_BACK` is free.
- Rack: body `racked`, slots 1 to 3 from `parts.json`.
- **Launchers: stock weapons change** (`docs/LAUNCHER_HANDS.md`): `CONFIG.LAUNCHER.WEAPON = { at: { w: "weapon_ump45", e: "weapon_mp9" }, aa: { w: "weapon_xm1014", e: "weapon_sg556" } }`.
  Correct the "shotgun classes" comments, tests and the `weapons.vdata` row in `SCRIPT.md`. The addon needs its own `scripts/weapons.vdata` (model, muzzle, clip 1, no full auto, damage 0, no zoom).
  Those four must not be sold by the server's shop on this map: tell the plugin session.
