# mg_monsoon overhaul 1 (16 Dec 2026): tracker, compile list, Playtest 3

Script version **mv-0.8 (16 Dec 2026, overhaul 1: sim helicopters, cockpit + sights, DoD rounds and classes, HUD rework)**.

Four tracks worked in parallel on one shared contract: heli, hud, game and world. An integration pass then reconciled the API between
them, fixed what broke, and extended the mock. The research behind it is in [OVERHAUL_1_FINDINGS.json](OVERHAUL_1_FINDINGS.json): six
readers plus a critic, whose agreed order the tracks followed.

How far each item was checked is given in the words of the repo's `docs/reference/compatibility.md`. Nothing here was compiled,
deployed, or seen in CS2, and nothing was committed:
- **simulated**: the script runs on the mock engine (`test/mock.mjs`, `test/mock_heli_sim.mjs`).
- **generated**: the generators ran and the offline checks pass (`hud_check`, `check_mesh`, `check_world`, `check_play`).
- **needs compile**: one or more files in the compile list below.
- **needs in-game check**: covered by a line of the Playtest 3 checklist.

Other docs for this overhaul:
- Flight model and keys: [HELI_SIM.md](HELI_SIM.md).
- HUD: [HUD.md](HUD.md) "Overhaul 1".
- World pass: [REVIEW_WORLD_1.md](REVIEW_WORLD_1.md) "Overhaul 1".
- Script tests: [SCRIPT.md](SCRIPT.md) "Tests" (scenario `overhaul1`).

## Tracker: what skink52 asked for, what changed, where it stands

| # | Complaint / goal | Change (track) | Status |
|---|---|---|---|
| 1 | Feel like Day of Defeat in Vietnam | Rounds go prep → battle → end (game). Prep is 15 s, 10 s on the map's first round; flags are locked and nobody deploys. "ROUND n" shows the match score; "ASSAULT BEGINS" with the side's bugle/horn opens the battle. Wave reinforcements: 6 s + 0.2 s per living teammate, cap 10, 2 s shorter while holding 3+ flags. Six classes, picked in the briefing room with MOUSE1/2 (rifleman, assault, support MG with bipod ×1.2, sniper, RTO, AT). Bridge and Temple need 2 men once a side has 6+ infantry; capture rate is min(men, 3) / 15 s. Team-relative announcements and sound stings (world: 8 synthesised calls, US bugle/snare vs PAVN reed horn/gong). | simulated (mock `overhaul1`: phases, waves, need 2 / blocked / contested, end screen; sim_balance), generated (sounds), needs compile (sounds, vsndevts, map entities), needs in-game check |
| 2 | Simulator helicopters | `CONFIG.HELI.MODEL = "sim"` (heli). Persistent collective, rotor RPM and torque, overtorque damage, rate-command cyclic with SAS, mouse pedals, ETL, ground effect, vortex ring state, and engine-out autorotation with a scuttle. `"arcade"` is still selectable. The AI flies both models through `velHold`. | simulated (`mock_heli_sim.mjs` 11 scenarios; mock flight envelope, autorotation in `overhaul1`, AFK let-down); needs in-game check (feel) |
| 3 | A proper pilot HUD and cockpit view | Cockpit camera by default, F toggles chase (heli). The helmet-sight overlay (hud) has: conformal pitch ladder, roll, IAS, radar altitude, VSI, TQ/NR/COL bars, slip ball, HOVER HOLD and VIEW lamps, 3 warning lamps, airframe and weapons. | simulated, generated (HUD pictures and css), needs compile (panorama + pictures), needs in-game check (eye points, ladder alignment, camera smoothness) |
| 4 | Mi-8 guns aimable (fixed to the hull today) | The slick's nose gun is a flexible mount: ±25° yaw, +10/−40° pitch, 90°/s (heli). Every gun aims from the current camera: the camera ray is traced and rounds go from the muzzle to the hit point. Human rockets fire along the nose with a CCIP pip. | simulated (target 30° down / 15° left of the nose: 0° error; CCIP 1 u; rocket kill in the mock flight envelope); needs in-game check |
| 5 | Heli gunners must see/hold a gun and have a reticle | A human door gunner holds an empty RPD (T) or M249 (CT): 0/0 ammo, for show, stripped on exit or on `!swap` to a rider seat. One shared `mv_xhair` reticle (show / hot / limit) plus projected gun, rocket, FPM and bore pips. Rounds converge on the reticle. A damage guard means a weapon held in any seat can never hurt anyone. | simulated (convergence 0 u at 1539 u; `overhaul1` door-gunner piece; seated-weapon invariant), needs compile (HUD), needs in-game check (viewmodel on the 0.02-scale pawn) |
| 6 | Emplaced MGs: reticle, player at the grips | The gunner stands on the ground behind the pintle (M2 46 u, DShK 42 u back) and walks round as the gun traverses (game). He is drawn at render alpha 254; the quad .50 gunner is hidden at 0. Camera at the sights; rounds converge on the screen centre. Reticle and bore pip; `limit` past the arc. On E he goes back to the seat spot. | simulated (`overhaul1`: stand within 3 u, barrel line 0.0 u off the screen-centre point at 2720 u, a man there is hit, limit reticle, clean exit); needs in-game check (own body in the camera, near-plane) |
| 7 | `!help` a small HUD popup, not chat | `!help [1-3]` is a paged popup: 5 lines of at most 34 characters, timed out (game + hud). `!controls`, `!pos`, the first-deploy hint and the armory list use the HUD too. `CHAT.HELP` and `CHAT.CAPTURES` default to false; chat is only a fallback while a player's HUD is not up. | simulated (`overhaul1` and pt1: popup pages, 0 chat lines; pt1 with the legacy chat flags still passes), needs compile (HUD), needs in-game check |
| 8 | Fix the Panorama/css error | Quoted `animation-name` / `@keyframes "mvblink"`, `white-space` and `padding-right` removed from the generator (hud). `hud_check.py` gained a css lint (an allowlist surveyed from 6 known-good HUDs) and clips children to their parents. The old css had 8 problems; the new one has 0. | generated (`hud_check`: 12 states, 0 problems), needs compile, needs in-game check (client console at map load) |
| 9 | Better FPS | Ground cover, foliage and clutter fade by distance (5,520 props) and most props stopped casting sun shadows: 6,774 → 1,544 casters (world). Far banyans are thinned, cast no shadow and fade. Elephant grass is pre-scaled so it instances (t17/t21). Vis hints were rebuilt as 32 boxes. Fewer always-on particles: 23 → 18. Drawn from the flags and bases: avg 17.80 M → 14.34 M triangles. The HUD caps its calls at 600 per tick (hud). | generated (`check_world` 10 render budget, a triangle proxy, not FPS); simulated (HUD budget piece); needs compile; needs in-game check (fades honoured, FPS) |
| 10 | The tunnels near T spawn cannot be entered | Gentler entry grade (0.8 → 0.7) and a flattened junction (world). Frames follow the grade, and the floor and the roof over a standing hull are no longer noisy. The chamber's west door was cleared. New check_play 11 sweeps a 72-u hull along every gallery: the old map had 54 bad samples (4.3 u worst clearance); the new map has 0 of 382 (79 u worst). | generated (`check_play` 11 checks clean; one 52.9° footprint warning), needs compile, needs in-game check |
| 11 | Round progression and flag raising must be obvious | The objective strip is always on (hud): letters and names, a team-colour ring, CAPTURING / BLOCKED n/need / CONTESTED / REVERTING tags, phase and clock, tickets, a YOU caret. Announcement panel with pop animation. Briefing countdown ("ASSAULT IN n" / "REINFORCEMENTS IN n"). Win screen with VICTORY / DEFEAT, top 5 and own line, held for END_DELAY 14 s until the new round. New 400-u flag pole with US 1968 / NLF cloths and 21 poses; zone stakes ring the capture edge (world). | simulated (`overhaul1`: strip tags, announcements, win screen kept 18 s until the new round, ROUND 2), generated (models), needs compile, needs in-game check |
| 12 | AAA quality bar | Every track's checks plus the integrated suite below. | see "Tests" |

## Integration fixes (this pass)

Script:
- **A held gun outlived `!swap`.** A door gunner who moved to a rider seat kept the held dummy MG, and the seated-weapon invariant failed
  (2 weapons in a rider seat). In `90_main.js` `!swap` now gives the held gun only in a gunner seat; any other seat strips it, clears the
  sight and hides the gun panel.
- **`heldGun` stayed set after a death aboard.** The player record's seat drop (`90_main.js`) now clears `p.heldGun`.
- **The pilot was shown the old keys.** `seatHelp` now prefers the heli track's `heliKeyHelp` (sim keys) and keeps the old card as a
  fallback. The boarding card goes through `uiHelp` (the popup).
- **`sendSight` and the emplaced guns disagreed about `p.sightOn`.** `sendSight` now calls `uiSight`, so both use the same flag.
- **Stale overhaul timers after a round reset.** `hudReset` now clears the announcement, help, end and sight timers. `ResetForPlayer`
  already took the classes.
- **The HUD budget was not visible.** `stats.hudHeld` is now published, for the perf line and the mock.
- **Empty toast after a slot changed hands.** A toast sent while the client's HUD was not ready started its timer anyway, so the toast
  panel showed with no text once the screen came up (mock `churn`). `toast` now starts the timer only when the text reached the screen.
- **Debug exports.** `__mvDebug.fn` also exports `velHold` and `simOn`.

Mock (`test/mock.mjs`):
- **New engine stubs:**
  - `SetColor` (with a 0-255 check and the recorded alpha)
  - weapon clip and reserve (`SetClipAmmo` / `SetReserveAmmo`)
  - `GetTeamScore`
  - `weapon` on damage events
- **Allowances:**
  - `mv_snd_*` emitters are optional.
  - The seated-weapon invariant allows the held dummy MG (0/0) for a human door gunner.
- **Sim drivers:** a key chooser driven by `velHold`, a flight driver and an autorotation procedure. The human pilots, the balance
  pilots and the flight envelope fly the sim with its own keys. The arcade branch is unchanged.
- **Updated pieces:**
  - The flight envelope has a sim version: lift-off on the collective, R hover hold, a rocket dive onto the CCIP, ceiling, soft wall,
    hard landing, crash.
  - The AFK pilot engages R hover hold before letting go.
  - Fast-rope skips engine-out helicopters.
  - The review2 river piece re-asks for a helicopter when the side has no human aircrew left.
  - pt1 and review2 follow the chat diet.
- **Pieces retry when no walker is free:** a piece that finds no free walker on its first step starts over a second later, for up to
  20 s (the game track's request).
- **New scenarios:**
  - `scenario=overhaul1` (9 pieces).
  - `scenario=heli` runs `mock_heli_sim.mjs`.
- **Longer rounds:** prep, waves and the 14 s end make a round longer.
  - Default runs now use 30 tickets (was 40), so a round still ends inside 600 s.
  - The restart scenario is now documented at 450 s.

## Fix pass (16 Dec 2026): the 27 reviewer findings

The reviewers' 27 findings, each checked against the code first. Numbers are the findings' order. "Fixed" means changed and
simulated (or generated), not seen in CS2.

| # | Finding | Verdict | What changed |
|---|---|---|---|
| 1 | A human on binary keys cannot hold a cruise attitude (SAS levels the nose on release) | fixed | Attitude hold (`SAS.TRIM`, 01_cfg_heli): above ETL the pitch at the moment W/S is released is held (clamped to 25°, gain 3/s); in the hover SAS still levels. Roll trim is off (`TRIM.ROLL`), the mouse coordinates turns. New `mock_heli_sim` scenario flies a human-style cruise at 4 key changes a second: trim on 7 cyclic changes in 18 s, none in the last 8 s, 688 u/s; trim off 37 changes, 15 in the last 8 s. |
| 2 | An engine-out let-down is flown by velHold as if the engine ran | fixed | `autorotColl(h)`: with the engine out the autopilot's collective is held down until `AUTOROT.CUSHION` 220 u, then pulled in proportion to the height left. New scenario "engine out, pilot gone": lands at 280 u/s sink, rotor min 81 % (without the fix: 680 u/s, rotor 53 %, lost). |
| 3 | An engine-out wreck that landed is still boardable | fixed | `boardable` and `enterHeli` refuse `engineOut`; the AI parked-helicopter picks (85_ai) and spawn-aboard (20_players) skip it. |
| 4 | The dummy MG can be dropped (G) and picked up by anyone | fixed | `Instance.OnWeaponDrop` → `heldGunDropped`: a dropped held gun (or one dropped within 2 s of leaving the seat) is removed; the gunner gets a new one. |
| 5 | IAS is the 3-D speed | fixed | `h.ias` is the horizontal speed (sim and arcade gauges). |
| 6 | Cockpit view is horizon-stabilised; SHIFT is both free look and fine control | fixed in part | SHIFT is free look only; fine control is SHIFT + SPACE/CTRL (keys card, HELI_SIM.md). The horizon-stable view is an engine limit (a CONTROLLED_POSITION camera takes roll 0): documented, and a Playtest 3 question added. |
| 7 | HMD roll classes wrap at the 0/360 seam and animate the long way | fixed | Signed classes: `mv_hm_roll` x0..x143 with x72 level, `mv_ai_roll` x0..x72 with x36 level (`wrap180` first). |
| 8 | The ladder mixes the camera's pitch with the airframe's roll | fixed | One frame per view: cockpit = camera pitch and roll 0 (what the camera shows), chase = airframe pitch and roll. The ladder hides past ±35°. |
| 9 | `SIGHT.EDGE_X` 880 is off a 4:3 screen | fixed | 680 (02_cfg_hud and mv_hud.py; `cfg_problems` fails the build if EDGE_X + STEP/2 + 24 > 720). |
| 10 | The strip uses `f.need`, not `flagNeed` | fixed | Strip and NEED tag use `flagNeed(f, side)`. |
| 11 | HUD budget reservations are below the calls sent | fixed | `drawSight` reserves 3 + 7 per pip; `drawFlight` 44 / 22 / 8 (pilot) and 22 / 10 (crew), counted from `drawHmd`. |
| 12 | Waves do not group the dead | fixed | `waveDeploy` gives the first wave at least LOBBY_RESPAWN after the death; `tickWaves` re-projects waiting men when a wave moves; `OnPlayerReset` starts the clock. Mock: deaths 1 s apart deploy together at 9.2 s. |
| 13 | The mixed-set balance regression is unexplained | bisected, not fixed | See "Balance bisection" below: no single overhaul switch explains it; the bots set is back to 55-57 %. |
| 14 | The gunner is moved behind the gun with no clearance test | fixed | `mountStandClear`: a world-only TraceBox of the standing hull, cached per 5°; a blocked stand point keeps him where he was (the gun still turns). `stats.mountStandBlocked`; mock piece blocks a point and checks. |
| 15 | Spectators' announcements and help never expire | fixed | `thinkPlayer` runs `hudTimers` every 16 ticks for humans off the teams. |
| 16 | The two assault calls play over each other | fixed | `beginBattle` plays them `GO_GAP` 3.2 s apart, alternating which side goes first by round. |
| 17 | Same as 10 (static `f.need`) | fixed | As 10; the blocked tag reads DEFENDED when a defender is inside. |
| 18 | Class limits are checked only at the pick | fixed | `applyClass` re-checks at deploy (back to RIFLEMAN when full); `setKit` refuses a rack kit whose class is full; a team switch resets class, pick and granted upgrades. Mock piece: 6 ask for SNIPER, 2 kept (limit 2). |
| 19 | A reload on the win screen repeats the round number | fixed | `OnScriptReload` carries the end phase (rounds, over, overAt, winner, end data, fallback). Mock `reload` now reloads on a win screen and checks the next round is n+1. |
| 20 | The css error is not confirmed fixed; no fallback if the HUD fails | fixed in part | No API reports a client's Panorama failure (`hudHas` reads the server's own id list), so a script-side check is not possible. Added `!nohud` / `!hud`: the player's HUD counts as down and help and captures come to chat. Playtest 3 asks for the console error text. |
| 21 | The held gun can vanish after a dry fire; no fallback | fixed in part | `keepHeldGun` every 8 ticks re-selects the held gun, or gives it again if it is gone (mock: knife switch, drop, new gun). The clip stays 0 (1 round topped up would fire real shots and sounds over the script gun). Fallback: the door-gun prop is already in the camera's view (GUN.EYE sits behind the receiver). In-game check added. |
| 22 | Flag A's lowered cloth runs through the supply crate | fixed (generator) | A second cloth keep-out from the base to +140; `cloth_clear` raises if a crate stands in the fly line. A's crate moved to local (-60, 90); E's crate had the same fault (a corner in the fly line) and moved 40 u south. B and C were checked and are clear. |
| 23 | Concealing foliage fades at 5,000-6,000 u | fixed (generator) | `FADE_MID` 8,500-9,000 (the fog's end). Ground cover and clutter keep 2,400-3,200. |
| 24 | The cockpit ladder is not conformal in roll | fixed | With 8: the ladder is level with the (roll-0) view; a bank scale `mv_hm_bank` with pointer shows the airframe roll (new pictures `hm_bank`, `hm_bank_ptr`). |
| 25 | `mv_snd_flag_lost` emitter is never placed | fixed (generator) | `mv.flag_lost` added to `SND_CALLS`; check_world expects it; CONTRACT.md updated. |
| 26 | Check 11 only warns about steep footprint faces | fixed (check); regrade rejected | Check 11 counts the samples with a face over 45.6° and fails when such a face rises more than STEP 18 u. On the map: 13 samples, all short steps (each face rises under 18 u), so the south portal lip is a step, not a ramp, and was not regraded. |
| 27 | Zone ring unreadable at C (5 stakes) and D (2) | fixed (HUD cue) | Entering a capture circle shows "IN THE ZONE: D TEMPLE (2 men take it)" once (toast); the strip ring lights as before. Stakes on platform tops stay open. |

### Balance bisection (finding 13)

`node test/sim_balance.mjs 40 32 set=mixed` on the fixed tree, one overhaul switch off per run (seeds 101 + 7i; 1 seed = 2.5 points,
and the spread between seed sets is about 3 points):

| Run | T win rate (decided) | T : CT wins | Median round | T deaths to mounts / round | Helicopters lost T : CT |
|---|---|---|---|---|---|
| Fixed tree (base) | 23 % | 9 : 31 | 18:08 | 28 | 463 : 310 |
| Base, second seed set (`seed0=1001`) | 20 % | 8 : 32 | 17:31 | | |
| `cfg.GAME.WAVE.ON=false` (no waves) | 20 % | 8 : 32 | 16:52 | 22 | 416 : 284 |
| `cfg.GAME.FLAGS={}` (need 1 everywhere) | 18 % | 7 : 33 | 18:00 | 30 | 443 : 279 |
| `cfg.HELI.MODEL="arcade"` | 28 % | 11 : 29 | 17:58 | 22 | 328 : 188 |
| Mi-8 nose gun back to the fixed cone | 23 % | identical to base | | | |
| No class grants | 23 % | identical to base | | | |
| `cfg.HELI.GUNNER_HELD="off"` | 23 % | identical to base | | | |
| `cfg.GAME.BIPOD.ON=false` | 23 % | identical to base | | | |
| Emplaced guns at half damage | 25 % | 10 : 30 | 18:07 | 18 | 443 : 317 |

What it shows:
- **No single overhaul switch explains the mixed set's CT lean.** Waves and need-2 flags change nothing beyond the seed noise; the
  arcade model gives 5 points back; weaker emplaced guns 2.
- Four switches give bit-identical results: the mixed set's drivers never use the slick's nose gun, never pick a class, and the held
  gun and the bipod are human-only cosmetics or never engaged by them. So those changes cannot be the cause in the simulation either.
- The lean shows in what T loses: about 1.5 times CT's helicopters and over 4 times CT's deaths to emplaced guns (the CT firebase's M2s
  and quad .50 against T's DShKs). The integration's own candidates, fire converged on the camera ray for the door and emplaced guns,
  have no switch, so they could not be tested here. Next: a switch for the converged aim, and `spawnflip.*` to tell a map-side lean
  from a model one.
- **Bots set:** 57 % (seeds 101) and 55 % (seeds 1001), down from 65 % at integration, inside 45-55 % on the second set.
- Not retuned: the critic's rule stands (one change at a time, after Playtest 3 has judged the flight feel). The mixed set is the
  test's own drivers; treat Playtest 3 as the measure.

## Exact compile list (nothing below has been compiled)

Run on the PC through the normal build ([BUILD.md](BUILD.md)) after the deploy checks:
- `cs2.exe -tools` must not be open on mg_monsoon (it was opened on 16 Dec).
- No `slime_server.lock` may be present.

Generated content is in `out/addon`.

1. **Panorama:**
   - `panorama/layout/custom_game/mg_monsoon.xml`
   - `panorama/styles/custom_game/mg_monsoon.css`

   184 ids, 1815 rules after the fix pass (new `mv_hm_bank`). Watch the 16 KB packed-entity limit for the layout entity at 64 players.
2. **HUD pictures:** `panorama/images/custom_game/mv/*.png` (151 new, 44 redrawn, 32 retired: `flag_*`, `flagcap_*`, `flag_l_*`;
   the fix pass adds `hm_bank.png` and `hm_bank_ptr.png`, 427 pictures in all).
   Clean the retired ones from the content addon with `tools/clean_stale.py`, not by hand.
3. **Script:** `maps/scripts/mg_monsoon.js` (mv-0.8, 5545 lines after the fix pass; rebuild with `node tools/build_script.mjs` just
   before the deploy).
4. **Models:**
   - `models/mv/flag_pole/flag_pole.vmdl` (rig; skins neutral / t / ct)
   - `models/mv/flag_pole_n`, `flag_pole_t`, `flag_pole_ct` (geometry, materials, 2048 atlases; rebuild with
     `build_all_props.py flag_pole_n flag_pole_t flag_pole_ct`)
   - `models/mv/zone_stake/zone_stake.vmdl` (new) and its material
   - `models/mv/ext/rs_elephant_grass/rs_elephant_grass_t17.vmdl` and `rs_elephant_grass_t21.vmdl` (new, 4 LODs each, no physics,
     existing `t_elephantgrass_d` material)
5. **Sounds:**
   - `sounds/mv/cap_us`, `cap_pavn`, `round_prep`, `round_go_us`, `round_go_pavn`, `last_tickets`, `win_us`, `win_pavn` `.wav` (8 new;
     `mv.flag_lost` already existed and now has its lobby emitter `mv_snd_flag_lost`, which is a map entity)
   - `soundevents/soundevents_addon.vsndevts` (the mg_monsoon block, 8 new events)
6. **Map:** `maps/mg_monsoon.vmap`, a **full compile**: geometry (tunnels), vis hints, nav, lightmaps and entities (flags, stakes,
   `mv_snd_*` emitters, fades) all changed. It takes about 55 min. The fix pass regenerated it once more (flag A and E crates moved,
   the cloth keep-out, `mv_snd_flag_lost`, the 8,500-9,000 foliage fade).
   - The 3D skybox is not rebuilt.
   - No Hammer edits were found to carry over: the content addon's vmap differs from the generated one only in the light probe volumes
     `probefix` rewrites, and `make_map` reapplies them.

Not needed: the skybox vmap, weapons, player models.

## Tests (fix pass, 16 Dec 2026)

All on the fixed tree, each long run under the hang watchdog (logs in `out/fixlogs/`, not kept in git):
- Build: 15 files → 5545 lines. `npx tsc -p test/tsconfig.json` exit 0; `api.py --strict --check` 0 problems; `tscheck.sh` OK.
- `node test/mock_heli_sim.mjs`: PASS, 13 scenarios (new: engine out with the pilot gone; a human-style trimmed cruise, trim on and
  off) plus the door-gunner reselect / drop / re-give checks.
- Full mock suite (every command in SCRIPT.md "Tests", on the regenerated entities), all PASS: 32 600, 4 600, 64 600 humans=32,
  churn, edge, reload, restart, review2, review3, pt1, weapons, pt1 with the legacy chat flags, overhaul1, heli, arcade.
- `scenario=overhaul1` now 11 pieces: the 9 before plus class limits (6 ask for SNIPER, 2 kept at limit 2) and the IN THE ZONE toast
  (29 entries told); the waves piece measures grouped deploys (1 s apart → both at 9.2 s); the emplaced-gun piece blocks a stand
  point; the capture piece checks DEFENDED.
- `scenario=reload` reloads on a win screen too: the next round is n+1.
- Mock fixes: the redeploy waits allow one wave period (`redeployWait`), the helicopter-gun piece waits for an actor the way
  `actor()` picks one, the weapons scenario may take an aircrew human on foot, and the strict mock has `OnWeaponDrop`,
  `SwitchToWeapon`, `Weapon.Remove` and a `TraceBox` stub.
- `mv_hud.py` + hud_check: 12 states, 0 problems; 1815 css rules, 184 ids (contract 184), 427 pictures.
- Map regenerated offline (`make_map.py`, 19 min under load; backup of the previous vmap, entities, layout and world_sites in
  `out/backup_fixpass/`): only `mv_kit_a`, `mv_kit_e` moved and `mv_snd_flag_lost` added among the named entities; layout unchanged.
- `check_mesh`: 1871 meshes, 0 bad. `check_world`: clean (contract 410 names, 0 overlaps, 0 missing models; render budget 18.61 M
  LOD0 triangles, 1542 shadow casters, 5526 fading props). `check_play`: clean (11 checks); check 11: 13 samples with a face over 45.6°,
  0 ramps over the 18-u step. One waypoint ("behind the waterfall") is reported off the nav, as a note, not a failure.
- sim_balance: see "Balance bisection".

## Tests (integration, 16 Dec 2026)

Every test below ran under the hang watchdog. The checks before the suite:
- Build: 15 files → 5373 lines.
- `npx tsc -p test/tsconfig.json`: exit 0.
- `api.py --strict --check`: 0 problems.
- `tscheck.sh`: OK.

| Run | Result |
|---|---|
| `node test/mock.mjs 32 600` | PASS |
| `node test/mock.mjs 4 600` | PASS |
| `node test/mock.mjs 64 600 humans=32` | PASS |
| `scenario=churn`, `edge`, `reload` (32 300) | PASS |
| `scenario=restart` (32 450) | PASS |
| `scenario=review2 humans=4` (32 450) | PASS |
| `scenario=review3 humans=4` (32 450) | PASS |
| `scenario=pt1 humans=4` (12 240) | PASS |
| `scenario=pt1` with `cfg.CHAT.HELP=true cfg.CHAT.CAPTURES=true cfg.GAME.STINGS=false` | PASS |
| `scenario=weapons humans=6` (14 300) | PASS |
| `scenario=overhaul1 humans=20` (32 200) | PASS: 9 pieces |
| `scenario=heli` / `node test/mock_heli_sim.mjs` | PASS: 11 scenarios |
| `32 300 cfg.HELI.GUNNER_HELD="off"` | PASS |
| `32 600 cfg.HELI.MODEL="arcade"` | 1 piece (`afk`) finds no free CT walker (see "Open") |
| `node test/sim_balance.mjs 40 32` | ran (exit 0); balance below |
| `hud_check` (12 states) | 0 problems |
| `check_world.py` | clean (10 render budget as above) |
| `check_play.py` | clean (11 checks; one 52.9° tunnel footprint warning) |

The `overhaul1` pieces each measured:

| Piece | Result |
|---|---|
| Round phases | Prep until 10.0 s; 20 of 20 humans out at the assault. |
| `!help` | Popup pages, timed out, 0 chat lines. |
| Capture rules | BLOCKED 1/2, then capturing, then contested and frozen. Two men took the flag in 3.0 s; a defender blocks his own flag. |
| HUD budget | At BUDGET 1, 576-768 draws were held. The sight caught up within 0.25 s once the budget was restored. |
| Waves | Two deaths 1 s apart deployed together at the wave; a death just before a wave waited 6-8 s. |
| Emplaced gun | Barrel 0.0 u off the screen centre at 2720 u; hit. |
| Door gunner | Empty held gun, reticle, damage guard; `!swap` clears both. |
| Sim autorotation | Landed, crew out, airframe scuttled. |
| End screen | Kept on 20 screens for 18.0 s until the new round, then ROUND 2. |

**Balance (sim_balance 40 × 32, the integrated tree).** Real CONFIG; the arcade column is the same seeds with
`cfg.HELI.MODEL="arcade"`:

| | Bots, sim | Bots, arcade | Mixed, sim | Mixed, arcade |
|---|---|---|---|---|
| T win rate (target 45-55 %) | **65 %** | 50 % | **20 %** | **20 %** |
| Median round | 12:30 | 12:22 | 16:08 | 16:50 |
| Helicopter life, median | 63 s | 63 s | 94 s | 127 s |

The game track's own figures, measured with the other tracks' files from git HEAD, were bots 48 % and mixed 35 %.
- **Bots:** the sim model alone moves the T win rate from 50 % to 65 %. The AI flies the sim through `velHold`, and the T side gains
  from it.
- **Mixed:** 20 % under both models, so the drop from the game track's 35 % does not come from the flight model. It comes from
  something else that changed when the tracks were put together, which has not been isolated yet. Candidates are the converged door
  and mount guns and the aim from the camera.
- **Already missing before this pass:** the kill mix (rifle 60-70 %; AT, heligun and mount under 3 %) and the dead flag D in the bots
  set.

The balance is **not retuned** in this pass. Following the critic's advice, change one thing at a time after Playtest 3, because the
flight feel decides how deadly the helicopters are. Start with the mixed set's CT lean.

## Playtest 3 checklist (overhaul 1, mv-0.8, 16 Dec 2026)

What changed and why: this document. Before you start, check three things:
- `version` in the console says **mv-0.8**.
- The compile list in OVERHAUL_1.md is all compiled.
- The console is logged to a file, for example with `-condebug` or `con_logfile`: playtest 2's Panorama error left no log on disk.

Report only what fails.

**1. Load (alone, `map mg_monsoon`)**
- [ ] The client console shows no Panorama css or layout error at map load, and every HUD panel appears. If there is an error, copy its
  exact text into the report (the fix pass could not see it; `!nohud` is the stop-gap).
- [ ] Prep: everyone is held in the briefing room for 10 s (later rounds 15 s). Check:
  - The ROUND n announcement and the briefing countdown "ASSAULT IN n" are shown.
  - MOUSE1 / MOUSE2 cycle the class; R cycles the deploy point.
  - At the end: "ASSAULT BEGINS" with the two sides' calls (US bugle / PAVN horn) about 3 s apart, not over each other (the order
    alternates by round), and everyone deploys at once.

**2. Objectives and rounds**
- [ ] The objective strip is always up: letters, names, rings filling in the capturing side's colour, the phase and clock tab, and the
  YOU caret under your side.
- [ ] Alone at Bridge or Temple with 6+ infantry a side: the strip shows BLOCKED 1/2 and the prompt "NEEDS 2 MEN".
- [ ] With a second man the flag captures. An enemy inside makes it CONTESTED and freezes the bar.
- [ ] CAPTURED / LOST announcements pop (and replay on back-to-back captures). The US and PAVN capture calls sound clearly different and
  are heard map-wide. No capture line in chat.
- [ ] The new 400-u pole and cloth read from across the valley. The US and NLF skins match the owner. The cloth climbs smoothly and
  clips nothing.
- [ ] The zone stakes read as the capture edge at A, B and E. At C and D (5 and 2 stakes) stepping into the circle shows the toast
  "IN THE ZONE: D TEMPLE (2 men take it)" once: is that enough, or do the terraces need stakes or a rope?
- [ ] Capture flag A and E: the cloth comes down to its low pose and goes up again without passing through the supply crate.
- [ ] `!nohud` sends help and capture lines to chat, `!hud` brings the HUD back.
- [ ] Die: the briefing card says "REINFORCEMENTS IN n". Teammates killed close together deploy together; waves come 6-10 s apart.
- [ ] Round end (`mp_restartgame` or run the tickets out):
  - VICTORY / DEFEAT with tickets, flags, a top-5 list and your own line.
  - The screen stays up beside CS2's round-end panel until the new round, then ROUND 2 starts in prep.
  - Spectators: an announcement or the help popup goes away on its own.

**3. Help and chat**
- [ ] `!help`, `!help 2`, `!help 3`: a small popup with 5 lines, which times out. Nothing goes to chat. `!controls` works on foot and in
  a seat. `!pos` shows as a toast.

**4. Helicopters, pilot (`!air`)**
- [ ] The cockpit view is the default. Check the eye point:
  - Mi-8 (178, 22, 118); Apache (58.6, 0, 110.5).
  - No clipping into the cabin; the canopy and frame are not cut by the near clip.
  - The view is smooth while moving.
  - F switches to chase and back.
- [ ] Helmet sight:
  - Cockpit view: the world stays level on screen (the camera cannot roll) and the canopy tilts around it. Is that acceptable? The
    ladder stays level with the view; the bank scale's pointer at the top shows the bank. Chase view: the ladder rolls with the airframe.
  - No jump of the ladder or the attitude ball when rolling through inverted or past 180°.
  - IAS, ALT, VSI, the TQ / NR / COL bars and the slip ball read sensibly.
  - It is legible over bright sky and dark jungle.
  - The warning lamps blink (OVERTORQUE, LOW RPM, VRS, PULL UP).
- [ ] Flight feel. SPACE / CTRL hold the collective where you leave it; W / S / A / D are rate cyclic with SAS; the mouse acts as the
  pedals; SHIFT is free look; SHIFT + SPACE / CTRL is fine control. Above ETL, tap W to about 15° nose down and let go: the nose
  should stay there (trim) for a steady cruise. Report on:
  - Lift-off at about 55-70 % collective.
  - Top speed.
  - The landing window: sink under 200 u/s, speed under 150, tilt under 12°.
- [ ] R hover hold: holds position and height; WASD cancels it; CTRL under hold lets you down gently.
- [ ] Engine out, pilot gone (bail out at height): the autopilot keeps the collective down and cushions; nobody can board the wreck.
- [ ] Engine out (let the airframe be shot to 0 at height): collective down, flare and cushion. A touchdown under about 360 u/s sink is
  survivable. The crew is put out and the airframe scuttled about 12 s later; the kill goes to the last hitter. Is it learnable?
- [ ] Mi-8 slick nose gun slews ±25° / +10° / −40°. A target 30° below and 15° left of the nose can be hit.
- [ ] Gun pip, rocket CCIP, flight-path marker and bore mark sit on the target, at 16:9 and 4:3. The edge arrows point the right way.

**5. Helicopters, door gunner**
- [ ] The camera is behind the door gun: Mi-8 (119, 24, 76), Apache front seat (114, 0, 92).
- [ ] You hold an empty RPD (T) or M249 (CT): it shows in first person, with no dry-fire sound spam. It is gone after `!swap` to a
  rider seat and after getting out.
- [ ] Rounds land on the reticle. The reticle shows `limit` at the arc edge and `hot` on overheat or reload.
- [ ] Swinging the knife or the dummy gun from a seat does no damage.
- [ ] Press MOUSE1 with the held gun (0 rounds): if CS2 switches to the knife, the gun comes back within about 0.2 s. Press G: the gun
  is not dropped for others to pick up (a new one comes back). If no held gun shows at all under the camera, say whether the door-gun
  prop in front of the camera is enough.

**6. Emplaced guns (M2, DShK, quad .50)**
- [ ] You stand at the grips on the ground, not floating or sunk, and walk round behind the gun as it traverses. Next to a wall or
  sandbags you stop where the wall is (no clipping into it) and the gun still turns. On E you are put back at the seat spot.
- [ ] Other players see an M2 or DShK gunner. You do not see your own body in the sight camera. The quad .50 gunner is invisible and
  holds only the knife.
- [ ] Reticle and bore pip: the impacts agree with the screen centre inside the cone. The reticle shows `limit` past the arc. No
  near-plane clipping into the receiver at 42-46 u back.

**7. Classes**
- [ ] SUPPORT: crouched and still with the M60 / RPD shows DEPLOYED; MG damage to enemies is ×1.2.
- [ ] ASSAULT and SNIPER get their granted weapon within the class limits (1 per 4, 1 per 8). With the class full, a man who picked it
  earlier is put back to RIFLEMAN at deploy, and a rack refuses the kit. After a team switch you start as RIFLEMAN.
- [ ] RTO and AT work as before.

**8. World and FPS**
- [ ] The tunnels near the T camp:
  - Walk in and out of all three mouths, standing and crouched.
  - Go through J1 and the cross-cut, and into the chamber's west door.
  - Nothing should catch your head and no slope should slide you back.
- [ ] Fades: ferns and low grass go at 2,400-3,200 u in the fog; elephant grass, reeds and bushes only at 8,500-9,000 (fix pass: a
  man hiding in them must stay hidden from a door gunner or a scope); far banyans fade at 6,500-7,500. Say whether anything pops, or whether
  nothing fades at all, which would mean CS2 ignores the keys.
- [ ] FPS against playtest 2, in these places:
  - The CT firebase looking west.
  - The bridge.
  - Flag C.
  - Also with `r_drawparticles 0` and `r_shadows 0`.
- [ ] Elephant grass (t17 / t21 copies) looks the same as before: height and lighting.
- [ ] 64 players (or `!bots` to fill): no packed-entity overflow on the HUD layout entity. The perf log line shows the HUD calls per
  tick.

## Open (deviations and requests carried forward)

- **HMD roll / cockpit view:** the cockpit camera is a CONTROLLED_POSITION camera, which takes the eye angles with roll 0, so the
  view is horizon-stabilised and the canopy tilts around it. Since the fix pass the ladder follows the view (camera pitch, roll 0) and a
  bank scale shows the airframe roll. If CS2 ever rolls that camera, drive it from the airframe. Playtest 3 asks whether it is
  acceptable.
- **Zone ring at C and D:** only 5 and 2 of 24 stakes, because of huts and temple terraces. Since the fix pass an IN THE ZONE toast
  shows on entering any circle. Stakes on platform tops (a ray-cast height) or a rope stay open, pending Playtest 3.
- **Panorama error text:** still not seen. No API reports a client-side layout failure; `!nohud` is the player's stop-gap.
- **Balance:** see "Balance bisection" in the fix pass section. Not retuned.
- **Held door gun:** clip 0 kept on purpose. If CS2 draws no viewmodel under the gunner camera, the fallback is the door-gun prop.
- **Shared files:**
  - Libsync: push `create/hud_check.py` (css lint, clipping) to trenchwarfare. It already differed before this pass, so diff it first.
  - Port check_play 11 (tunnel hull sweep) and the hole quarter-point retest into `create/check_play.py`, then `libsync ack`.
- **Root docs:** add the css lint finding to `docs/reference/cs2-gotchas.md`: a bare animation-name, `@keyframes 'name'`, no
  `white-space`.
- **Arcade fallback:** green since the fix pass (the mock's actor test now matches what a piece waits for).
- **Not done:**
  - The smoke piece still uses whatever belt a mount has.
  - Banyans have no LOD copies.
  - Water was not merged into one render sheet.
  - 171 props are still non-uniformly scaled.
