# Working notes (AI session log)

Read this first when resuming. Newest state at the top. Design: [docs/DESIGN.md](docs/DESIGN.md).

## mv-2.13: the ammo crate, the pilot's slide, !armory (30 Dec 2026; in the addon, not uploaded)

skink52, on a server: the SUPPORT's ammo crate is an ERROR model, the loading screen shows the Tec-9 for the PILOT, `!armory` is in no card.

- **Crate**: `src/28_crate.js` spawns `ammo_crate.vmdl` (US) / `nva_ammo_case.vmdl` (PAVN), and no entity of the map held either model, so a server's clients never loaded them (their console: `CNetSerializerStrongHandle::Unserialize()`). Static props of the same model do not count: they are baked into the map. Two hidden `prop_dynamic_override`, `mv_crate_model_2` and `_3`, beside `mv_medbox_model` (`tools/mv_entities.py`), as the health box had it all along.
- **Slide 3**: `tools/render_board.py` stopped working with mv-2.12 (`pilot_pistol` was gone), so the old picture stayed. PILOT: SWEDISH K / THOMPSON, and a line about the armory. The new sheet lies on the old picture: rendered without the built map, the slide's background has no buildings.
- **!armory** is taken as always there: class card, `!help` page 1, `!controls`, one hint. Both spellings work. The rack's HOLD E stays in `!controls` only where there is an armory.
- Entities-only compile over the map of mv-2.12: light, nav and cubemaps are the same bytes. Tests: 96 mock runs; the 198 server hooks as written.
- Seen in a hidden CS2 (one player, own machine): the US crate, the cards, both holder props. **Not seen: a client on a dedicated server, the PAVN crate** (his second crate came inside the cooldown). Before: `F:/CS2Offload/monsoon_mv212_20261230`.

## Smaller download (30 Dec 2026; compiled, and compared in CS2 at 15 or 16 spots a map: no difference seen)

skink52: the maps are over 1 GB, "do 1-3 for all maps"; sandbags are not to be touched. **2,099 -> 1,613 MB.** 345 pictures at 1024 (`data/textures_1024.txt`; `create/texture_shrink.py`), materials compiled, the main map's .vpk is the same file as before.
3D skybox: `create/sky_lods.py <addon> <skybox> --box 7000 5800 --lean`: 110 -> 57 MB.
`tools/deploy_monsoon.py` halves the pictures again after every deploy (`out/` and the stage keep the full ones). Everything from before: `F:/CS2Offload/pre_texsize_20261230`. Uploaded 30 Dec 2026, 15:1x.

## Eight more shop looks (27 Dec 2026, script mv-2.11; not seen in CS2)

mv-2.9: whoever harms the map's guest dies. mv-2.10: the lightning stays in the sky (no white screen). mv-2.11: eight new uniforms for the server's shop, eight more hidden cache props, no new light: the map is the one of
27 Dec with an entities-only compile, so nav, light and cubemaps are the same bytes. After the final audit: the round cvars are held against the mode's config, `!infantry` near the base
waits for the next deploy, nothing of a man who left counts for the next one in his slot, no chat flood, no sale on the win screen (`test/mend_hook.mjs`); `test/hud64.json`. Models, hit boxes, ids: [docs/SKINS.md](docs/SKINS.md) "Eight more shop looks". Build: `D:/work/monsoon_pt17/final.sh` (`check`, `go`, `back`).
mv-2.12, the same evening: CS2 deleted 12 props at every start (the medi-shots on the five aid crates, the cache props of the Model 70 and the vz. 54), because their models carry `prop_data`. They are
`prop_dynamic_override` now (`mv_entities.py` `dyn`), and `tools/mv_propdata.py` names such props in a map. Entities-only: `D:/work/monsoon_pt18/build.sh`.

## Playtest 14 (26 Dec 2026, script mv-2.8; generated, checked and simulated, not seen in CS2)

After the first test on a dedicated server. Script: a way out of every helicopter seat that is clear of the hull, a parachute for the gunner (never the pilot), a free gunner's seat as a deploy point, no riders on the Apache
(`CONFIG.HELI.RIDERS`), round points as SCORE in the scoreboard, torque that falls with speed; no panel of a watched player stays on the screen (`src/15_hudguard.js`); the flag's cloth is a model of its own that slides up the pole.
**HUD size:** what a player was ever shown is never freed, and CS2 stops the server at 16 KB a layout: 32 copies instead of 8, fine marks in two panels, and a brake ([docs/HUD.md](docs/HUD.md) "Entries are never freed").
Map: broken summits on the limestone towers and boulders nobody lands on (`tools/mv_crown.py`; 75 `trigger_push` on their tips; the three landing crowns stay flat), no player clip over a rock any more (`mv_check_towers.py` must say 0 fail),
light boxes of tunnels and rooms inside their rooms (`mv_check_volumes.py`: 0 outside), HUD layouts `observable 0`. Guns: AKM, Model 70, vz. 54, mg_trenchwarfare's Colt, a third skin on all.
Build: `D:/work/monsoon_pt14/build/night.sh` (`go`, `back`). Test sheet: `docs/PLAYTEST_14.md` (only on the PC).

## Playtest 13, map round (26 Dec 2026; compiled, looked at in CS2 by us)

`tools/mv_seat.py` is the last pass over the placed props: Valve's wall-end piece (`collapsed_edge_01`) stood alone and hung in the air, now the stock pile of fallen stones; the flat wall stone (`loose_rock_11`) lies on its broad face;
stones tipped off a slope and rubble sets with floating stones are seated on the ground; the big fallen stones beside the ruin walls are solid; the lit lantern and every lit candle cluster without a light got one (`MV_SEAT=0`, `MV_SMALL_LIGHTS=0`: off).
The central terrace's stair cheeks end in capped posts (`MV_C1_NEWEL=0`: off). `weapons.vdata` holds a test entry `"9155"`, a copy of the M14 (`MV_SUBCLASS_TEST=0` leaves it out). Build: `D:/work/monsoon_pt13/build/day.sh`.
Before an upload the game folder was pruned: 694 compiled files (361 MB) nothing uses went to `F:\CS2Offload\monsoon_game_pruned_20261226` (put back: `prune.py back` there in `D:/work/monsoon_pt13`). The radar is asked for by the map name
only, so a reference search calls it unused: always keep `panorama/images/overheadmaps/`.

## Playtest 11, lane script (25 Dec 2026, script mv-2.2; simulated, not seen in CS2)

The recon run is a killstreak (5 kills as a SNIPER), the enemy can destroy both boxes and the ammunition crate explodes, the period guns' names and the M14 in the FAMAS's slot behind `CONFIG.OWN_GUNS`
(`src/09_cfg_own_guns.js`; its `RPD` is on, the model is in the addon; `false` gives the PAVN the M60 back). The M14 needs `weapon_sg556` in weapons.vdata with the FAMAS's numbers: deploy script and vdata together, or set `ON: false`.
[docs/SCRIPT.md](docs/SCRIPT.md) "Boxes that can be destroyed", "The period guns' names". What to look at: `docs/PLAYTEST_12.md` (test sheet, only on the PC).

## Resume here: playtest 10 fix round, integrated 24 Dec 2026 evening (script mv-2.0; not compiled, not seen in CS2)

skink52's notes of the live test of mv-1.9 are worked in: gun ports, barbed wire that slows and cuts instead of invisible walls, worn wall ends and temple roofs, steps instead of ramps, the waterfall's rock and
rapid, waving flags, chickens, new log and stump, bushes that no longer pop, the smaller HUD, HOLD E abilities, MEDIC, the recon run, helicopter guns that turn on the ground too. What each point was, the checks
against the build before and the order of deploy and compile: docs/BUILD.md rows 1c2b to 1c5 and the integration report of the round. Dark huts: asked about, no change wanted (`MV_HUT_LAMPS=1` would light them).
The WarfareMode plugin must learn the class key `medic` and the deed `heal` (docs/CONTRACT.md).
Review the same night: the dark line along the foot of the PAVN bank was trodden soil laid round the bank's buried edge (`mv_nearfield.soil`, `W.bank_solids`), gone; both base flags stand clear of the camouflage nets
(`mv_places.base_flags`); a wheeled vehicle's track is one strip instead of dashes (`mv_overlay.tracks`); two flickering stains and two stray cans are out; the recon marks are hidden from spectators (`team_filter` 3, hidden from the first tick).

## Playtest 10, lane classes_script (24 Dec 2026, script mv-2.0; simulated, not seen in CS2)

HOLD E is the one ability key on foot, F does nothing there. New class MEDIC (MAC-10 / MP5-SD, health box); fire missions are INFANTRY's; the SNIPER's recon run puts red marks on the caller's radar with CS2's own
`radar_element`. [docs/SCRIPT.md](docs/SCRIPT.md) "Abilities", [docs/DESIGN.md](docs/DESIGN.md) 3.1, test list at the top of [docs/TESTING_MONSOON.md](docs/TESTING_MONSOON.md).
Map side, once, on the map tree: `python tools/apply_abilities.py <map tree>/tools`, copy `tools/p_recon.py`, build `recon_plane` and `med_box`, then `sounds.py`, `mv_weapons.py`, `make_map.py`. Without it the script still
plays: it makes its own marks, flies no aircraft and shows CS2's medi-shot for the box.

## Resume here (23 Dec 2026: overhaul 7, gen 11 + script mv-1.8 + the WARFARE HUD)

**State.** Source on `main` at `aba8341`, the PC's own map data at `3cbb415`; compiling on the PC. **Generated and simulated; nobody has seen it in CS2.** What changed, the measured figures and
every switch: [docs/OVERHAUL_7.md](docs/OVERHAUL_7.md). What to look at in the game: [docs/PLAYTEST_9.md](docs/PLAYTEST_9.md).
The last build recorded as compiled and deployed is mv-1.4 (21 Dec, below).

**Build settings of the PC, for models and map alike:** `MV_OURS=m2,howitzer MV_TV_COLLISION=1 MV_STONE_TINT_SWAP=1 MV_LOBBY_NAV=1`.
The code's own defaults are `MV_OURS=m2`, the next two off, `MV_LOBBY_NAV` on. All steps in one list: [docs/BUILD.md](docs/BUILD.md), "Gen 11 in one go".

**Next, in this order**
1. When the compile ends, read both logs ([BUILD.md](docs/BUILD.md), "What to read in the build log") and note minutes, nav areas and charts here.
   Check that 24 `ms_*` player models were compiled (11 changed, 13 new): up to mv-1.4 the installed ones still had the hit boxes of 16 Dec.
2. HUD xml, css and script by hand (BUILD step 10), the skybox map (11), the cubemap bake (11b). The banyan and plant checks (10b) belong before the map compile: if they were not run, run them now; exit 1 = fix and compile the map again.
   `rubber_tree` and `bamboo_clump` have no far LODs of round 8 in the PC's data of `3cbb415`: BUILD 1f for both, compile them, then the map (can wait for the next build).
   `lod_foliage.py` does not know `rubber_tree_b`, the model of about half the rubber trees: it keeps its own three LODs until the tool gets the name.
3. On a server: WarfareMode 1.3.0 with its config; without the plugin the map has no points, armory or shop. The map adds no bots.
4. Playtest 9. First the riskiest list of `design/monsoon_join/REPORT.md` ("What to look at in CS2") and `design/monsoon_script/JOIN_REVIEW.md`.
5. Set once by eye: `MV_VISTA_ROCK` (0.7), `MV_VISTA_FAR` (1). If LODs switch at another distance than 14.4 u a unit: `lod_foliage.py --rescale --unit <measured>`.
6. `python export_cloud_data.py`, commit `cloud_data.json`, set a new base (`design/mapgen_cloud/USE.md`).

**Where things are**

| What | Where |
|---|---|
| Map joins, run order, faults, decisions | `design/monsoon_join/REPORT.md`, `VEHICLES.md` |
| Round 7 reports A-F and G2; round 8 (plants) | `design/monsoon_r7/`; `design/monsoon_r8/README.md` |
| Rebuilt models; big views; combat effects; render budget; HUD | `design/models/`, `design/monsoon_vistas/`, `design/monsoon_combat/`, `design/monsoon_perf/`, `design/monsoon_hud/` |
| Script join, balance, engine calls | `design/monsoon_script/` |
| Points, prices, shop, credits (the server's) | `create/serverplugins/WarfareMode/` |
| Session logs | `comms/monsoon-*.md` |

**Open**
- For skink52: our own vehicles and Mi-8 (`MV_OURS`, all off), a refit of the wrecks' hulls, the Mi-8 rotor's direction, a cap on stealing once a side has two helicopters.
- Asked for, not placed: more shrines and wells. The DShK stays the converted one: ours does not fit at the temple.
- Balance, simulated on mv-1.7: T 48 % at 24 to 40 players (24 mixed: 42 %) and 48-51 % at 64, but 36 % at 64 when no human deploys at a flag (29 % in an older run, on other seeds); 20 players lean to CT. `design/monsoon_script/REPORT.md`.
- Drawn triangles: -9 % before round 8, then -27 % by its plants (simulated; target 25 %; measured with the old rubber tree and bamboo; the three models above lack the steps; needs LOD switches at 14.4 u a unit, not measured). The saving in scene objects rests on unfaded props merging, unproven in CS2.
- `lod_banyan.py --stock2` had never been run when the report was written. World checks 7, 11, 12, place 13, 15 and sight rule S4a fail as before; S1c for the T spawn too (7 cells).

---

# History

Everything below is a dated log. "Now", "next", "open" and "not compiled" in it hold for the date in its heading only; paths under `out/` exist on the PC, not in git.

## Earlier: overhaul 7 in progress (21-23 Dec 2026)

How overhaul 7 came about: skink52's five look notes of 21 Dec (V1-V5), a second round the same evening ("7b": the fall must meet the pool, particles at the falls, bevelled
edges, Valve-grade detail, "not a source1/goldsrc look"), playtest 9's notes ([docs/PLAYTEST_9_ISSUES.md](docs/PLAYTEST_9_ISSUES.md)), safe spawns, then the cloud branches joined on 22-23 Dec.
The look reference was the world art of Star Wars Battlefront (2015) and II (2017): techniques only, never their maps. Generations 2 to 10 were steps on the PC; gen 11 is the joined one.
The overhaul 6 map is kept as `out/ov7/mg_monsoon_ov6_addon_backup.vmap` (sha1 a80bf71f).

**mv-1.8 (23 Dec 2026): single grenades for round points, the frag pouch is gone (skink52; simulated only).** docs/WEAPONS.md top, docs/SCRIPT.md; tests `scenario=nades`
and WarfareMode's joined run. Needs WarfareMode 1.3, which checks, charges and hands out; the script asks, shows, and keeps every grenade through seats and kit changes
(Molotov and incendiary too). With 1.2 the armory works without grenades; without a plugin nothing changes.

**mv-1.6 (22 Dec 2026): every shop on the server, or none (skink52; simulated only, nothing seen in CS2).** docs/WEAPONS.md top, docs/SCRIPT.md
"Server plugin bridge" and "Server shop"; tests `scenario=armory`, `scenario=review4` (its hostile review), `scenario=chaos`.
- Gone from the script: the local round points (ledger, prices, cap, catch-up), bots' purchases, the takeover of points when the plugin is lost,
  the table of shop looks (`src/09_cfg_shopitems.js`, `tools/shop_items.mjs`), airframe skins, `!looks list`.
- No plugin with `economy`: starting kits for all, no points, no armory. The PILOT seat of a flag capture is the map's own.
- It needs WarfareMode 1.2.0 for prices and for the map's own looks; with an older plugin the armory stays closed and no look is on offer.
- Three faults of the bridge fixed: after a plugin reload between two pings a held skin and a refusal were not told again, and the class limits of a
  plugin that dropped its economy stayed.

**Server shop, event credits, 12 new looks, pith helmet: merged 22 Dec 2026, script mv-1.5 (simulated, nothing of it seen in CS2).**
Spec: docs/SCRIPT.md "Server shop" and "Server credits", docs/SKINS.md "Shop uniforms"; plugin `create/serverplugins/WarfareMode`
(replaces MonsoonMode, never run both). Backups: `out/ov7/wf3_backup/*.pre_shop`.
- Script: `src/29_shop.js` (the table of 18 skins went in mv-1.6), `srvEvent` in `src/27_server.js`; `!uniform` is gone. No plugin: plays as before.
- The free PAVN infantryman is `ms_pavn_inf_pith` (pith helmet). `out/cache_models.json` holds 29 models: **a map generation + build must follow**
  (12 more `mv_cache_N` props). Until then PAVN infantry wears the VC looks and the officer, and the 12 new ids say "not on this map".
- Sources in `out/addon`: 13 new skins (230 files), irises for 7 older skins (14 `eyeball_l/r.vmat`), and `ms_pavn_officer` converted again:
  bare chest no longer comes through the tunic and the neck stays in the collar when he looks up (`out/skins/officer_before_after.jpg`).
- **The 21 Dec hit box fix is in `out/addon` (11 skins, all 19 capsules on CS2 joints) but was never deployed:** the installed content and
  compiled models are still those of 16 Dec. No uniform goes on sale before that asset build.
- Next asset build must compile: 24 `ms_*.vmdl` (11 changed, 13 new), 14 changed and 132 new `.vmat`, 59 new textures. After it
  force what the asset check lists as "older than source" (`resourcecompiler -f`), first of all the 11 changed vmdls. Compiled copies of the 13
  new skins (22 Dec, from the same sources) are kept in `out/skins/shop_compiled_20261222`; deploy does not use them.
- By hand after the next deploy: line 70 of the addon's `mg_monsoon STEAM DESCRIPTION.txt` still names `!uniform`.

**Safe spawns and base camping (PLAN_SPAWN, 22 Dec 2026; simulated only).** skink52 asked for safe spawns, a perimeter round each base and less reason for CT to camp the
firebase. Rules B1-B7 and the spawn shield: [docs/SCRIPT.md](docs/SCRIPT.md) "Safe spawns and base camping" (`src/08_cfg_spawn.js`, `src/62_spawnsafe.js`). Map side: `tools/p_perim.py`,
`tools/mv_perimeter.py` with its plan in `tools/layout_perim.py`, as built in `out/perimeter.json`. Check: `tools/check_spawn.py` (S1-S4, S6). Mock: `scenario=spawnsafe`, seeds 7, 11, 23.
Gen 9: the AI gunship's barrage also skips targets on a spawn ring (`aiStrafeTarget`, `nearEnemyReserve`).

**Script, 21 Dec late (simulated, not built into a deploy, not seen in CS2):** the fire mission is a 5-kill streak (`CONFIG.ARTY.STREAK`; the
battery fires a scripted salvo, the ring goes 2 s after the last impact) and the PILOT class is taken only dead or within 700 u of an
own pad (`CONFIG.PILOT_SWITCH`, `pilotGate`). DESIGN.md 3.3 / "The PILOT is earned", TESTING_MONSOON.md first section, mock pieces
"fire mission killstreak" and "pilot switch". The content addon's `mg_monsoon STEAM DESCRIPTION.txt` is stale (still names RTO etc.).

## Earlier: (21 Dec 2026: overhaul 6 FINISHED, mv-1.4 COMPILED and deployed 21 Dec 14:24; not seen in game)

**Compiled 21 Dec 2026 (mv-1.4, commits 639067b9 + f456a88c).** Deployed 12:11 (`out/deploy/mg_monsoon_deploy_20261221_121131.json`: 81 created,
830 replaced). Assets: 216 compiled, 0 failed; then 26 stale models / materials (asset check "older than source") plus HUD xml / css and
the script forced one by one with `resourcecompiler -f` (523 compiled, 0 errors); asset check after: 304 referenced, 0 missing, 0 stale.
Map `build_maps.ps1 final mg_monsoon` (2048, quality 2): OK in 115.1 min (the PC was shared with other sessions' jobs; mv-1.2.1 took
62.9), 0 DELETED, 0 missing models / materials, charting 5,957 unique meshes, 445,194 UV charts into 2048, **22,467 nav areas**
(mv-1.2.1: 21,733; check_play's ~14,990 estimate undercounts by about 1.5x). Skybox OK in 7 min. compiledcheck on both VPKs: nothing
lost, io 15/15, 0 unresolved refs, 37 sound events known; cubemaps not baked (command-line builds never bake them: run buildcubemaps in
game). Next: Playtest 8 ([docs/TESTING_MONSOON.md](docs/TESTING_MONSOON.md)). Balance on fresh seeds was T 56 % in both set types (just
over the 55 % edge; 53-54 % over all 8 seed sets): judge in game; a script-only retune needs no map compile.

Overhaul 6 (plan [docs/OVERHAUL_6.md](docs/OVERHAUL_6.md), from Playtest 7; tracker [docs/OVERHAUL_6_TRACKER.md](docs/OVERHAUL_6_TRACKER.md);
per-item logs `out/ov6/progress_{world,script}.md`, gitignored) ran 19-21 Dec: W1-W7 and S1-S4, a review + fix pass per track, the S5
balance pass, an integration pass (flag B on the moved bridge, the foot-line rule, stock vdata, CT-hill outcrops), two balance rounds,
final end checks, then a final fix pass on three critics' findings (21 Dec; tracker "Integration" row, `out/ov6/fixfinal/`).
In-game test list: [docs/TESTING_MONSOON.md](docs/TESTING_MONSOON.md) "Playtest 8 checklist".

**State then.** Map `out/addon/maps/mg_monsoon.vmap` (sha1 a80bf71f): generated 21 Dec from `out/mg_monsoon_pre_integ4.vmap` (no Hammer
edits), then three small patches by `out/ov6/fixfinal/patch_{pool,relief,boulders}.py` (the code now generates the same); 7,321 entities
by vmapgen's count, 4,037 meshes, 6,189 prop_static. Script `out/addon/maps/scripts/mg_monsoon.js` = `out/ov6/outcrop_bal/final.js` (md5
2a0fac66, 7,917 lines, **VERSION mv-1.4**; fixfinal e625b15b + the outcrop balance pass). Plugin `plugin/MonsoonMode` rebuilt 21 Dec (0 warnings), unit tests 83/83. Weapons vdata
`out/addon/scripts/weapons.vdata` (9 entries edited, Galil / FAMAS / SSG 08 / M4A4 / M4A1-S / AWP stock; a fresh decompile of CS2's
17 Dec pak01 is identical to the 25 Oct base it is built from). Deployed and compiled 21 Dec (above).

**Per track (final numbers; details in the tracker rows):**
- **W1 backfaces:** check_world 11 (open faces from walkable eyes, GPU) 250 instances -> **2**: the B court west gate doorframe's threshold
  (a 2-3 px strip at the far end of the passage floor, 431 px over all eyes; three fixes tried, judged acceptable, in-game look) and one
  stock pilaster at temple D (44 px). The check had read our own models 90 deg turned (SMD axes): fixed 21 Dec, rerun clean of new faults.
- **W2 performance + smaller area + cover:** foot area 13.6 % smaller (rubble line), 21 sight-line breakers, cover stubs, 4 karst outcrops
  on the CT hill. Occlusion proxy 3.27 / 3.80 / 4.09 M avg / p90 / max (targets 3.5 / 4.5 met); 1080p budget 5.84 / 6.49 M; nav ~14,991
  (target 15,000 met). The on-foot rule follows the foot line ("OUTSIDE THE PLAY AREA - RESPAWNING"); karst 1 / 2 tops are outside it.
- **W3 wall depth:** wall grammar, gopura panels, temple D proud panels; check_world 12 support 0 of 441.
- **W4 placement:** scatter in stone 0, lions 6 paired with 512 u clear, undersides 0; z-fight: every decal card in our models now 1 u off its
  board (ammo crate, all signs, checkpoint, FDC, French bunker, conex, pallet, arms racks, well water) = 0 inside those models; left: 30
  same-material world-mesh slivers (0.8-1.5 u, judged in W4 / integration) and the two B bridge spans' chord ends (172 u2 at the joint).
  GMod conversions (m113, m101) keep their own coplanar faces.
- **W5 waterfall:** three sheets, foam, particles, sound, lip rocks; final fix: the two flat stair-rock slabs across the fall's foot replaced by
  two rounded wet river rocks in the pool, the sheets go 18 u under the pool (was 6). `mv_waterfall.py check` clean. The GPU proxy still
  shows the curtain's bottom edge through the clear pool water: judge in game (fog, foam, particles are not in the proxy).
- **W6 ground sheen + grid:** wetness only on wet ground, matte dry ground, no grid; needs the assets compile.
- **W7 spawns / minimap / loading:** sealed briefing rooms (check 4b 0 of 16,384 lines clear), radar, 8 slides, board; Workshop art
  re-rendered 21 Dec with the title plate off flag B (bottom-left; thumbnail plate at the bottom).
- **S1 plugin:** points / unlocks per SteamID, class limits, crate rule, skin gate, echo / RunScriptInput bridge; all local without it.
- **S2 progression:** Galil / FAMAS / SSG 08 start; rifle 10, AWP 14, pilot 12, frags 6; points kill 2, assist 1, capture 4, defend 2,
  heli 6, resupply 1 (old prices; now the server plugin's). **S3 classes:** INFANTRY / SNIPER 5 / SUPPORT 4 (ammo crate) / PILOT 3, stealing. Final fix: the crate's refill and
  its resupply pay no longer assume rounds (this vdata counts rifle reserve in magazines: AK 4, AWP 2); pay = 10 short or 20 % of the max,
  mock-tested both ways (`MOCK_CLIPS=1`). **S4:** no knife aboard / at guns, skin gate.
- **AI and the outcrops (final fix):** the four CT-hill outcrops (620-700 u) are in the AI pilots' height grid and `LAYOUT.outcrops`
  (approxGround), and in the mock world. With the old script and a mock that did not know them, a CT helicopter flew 695 u under an outcrop's top; now 0 incursions by an AI
  helicopter in every suite run and balance probe (the mock fails a run on one). The test's own pilot drivers now look 0-5 s ahead and
  along the line to their goal (they flew into them on a 2.5-s look-ahead).
- **Balance (simulated, 80 x 32, seed sets 101 / 2001 / 4001 / 6001; outcrop balance pass 21 Dec, `out/ov6/outcrop_bal/steps.md`):**
  bots T win **50 %** (161:159; 60 / 51 / 44 / 46), mixed **52 %** (167:153; 44 / 54 / 52 / 59); airframes lost T : CT bots 704 : 623
  (T +13 %), mixed 680 : 713 (CT +5 %); life medians bots T 98 / CT 134, mixed 100 / 169 s. All targets met (pooled 45-55, no set under
  40, losses within 25 %, life 60-180). **Cause of the final fix's 58 % / CT 2x:** rotor strikes on the outcrops, not fire. The mock's
  crash damage (no attacker; credited to the last hitter, so it read as "rifle") was 57,700 over the mixed sets with the outcrops in
  the mock world and 2,232 without (same seeds; without: 44 %, losses +16 %). The test's human pilot driver flew straight at a rock
  and only climbed; a hurt AH-64 (LIMITED POWER) met its side with the 303-u rotor (ROTOR STRIKE 12 hp each 0.5 s) until it fell.
  The outcrops stand as two twin pillars whose clusters are 565 u apart, less than either rotor disc, on CT's routes home. The AI had
  the same, smaller: approxGround counted a rock's top only to r + 260, inside the rotor. **Fixes:** test/mock.mjs balance driver
  flies round rock groups (`roundRock`, a player sees two pillars); script: AI altitude floor counts rocks out to rotor + 80
  (`approxGround(x, y, rm)`, 85_ai; bots crash damage 2,244 -> 312), then AI Mi-8TV RTB_HP 45 -> 55 (AI only; the rotor fix had put
  bots at 55 %, T losses +25 %). Map unchanged. Playtest 8: watch CT pilots between the outcrop pairs (the gap is narrower than a rotor
  disc). Caveats as before: the sim world is bases + karst + outcrops only (no walls, cover, ruins or breakers; rifles hit helicopters
  with no line of sight), one rifle curve a pair, no crates or stealing. A regression check, not a measure of the overhaul's world.

**Checks on the final map + script (21 Dec, `out/ov6/fixfinal/logs`, `suite/`, `bal/`):** check_mesh 4,037 / 0 bad; check_world exits 1
on rule 11 (2, above) and 15 (31, above) only: 2 ground 0, 3 overlaps 0, 4b CLEAN, 12 0, 13 0, 14 6 / 6, 15b 0, 16 0; check_play CLEAN 14
(same 4 warnings), nav ~14,991, routes B 1.01; hull_fit --strict 73 within limits; mv_mesh_audit --hulls 16 bad (known kinds), 0 hulls
over; mv_asset_check 304 / 0 missing / 18 not compiled + 43 models / 58 materials older than source; pit_jump clean; waterfall clean;
api --strict 0, tscheck OK (also on the outcrop-balance build 2a0fac66, whose suite `out/ov6/outcrop_bal/suite` is 35 / 35 PASS); mock suite **35 / 35 PASS** (the 34 + classes with the reserve in magazines; o2_s41 now seed 41; 7 test fragilities the outcrops' timing showed fixed in test/mock.mjs); plugin 83/83.

**Open then:** the mixed-set balance shift above (decide: investigate, lower / move the outcrops, or accept and judge in
Playtest 8; the bots sets are fine); the doorframe strip and the pilaster (W1); the cover stubs still read as stacked ashlar boxes (misalignment
cut to +-1.2 u, footing 26 u deeper; a proper stone redesign is art work); the waterfall's bottom edge in the proxy; the CT airframe losses in
the mixed sims (above); `Entities.Spawn` of the crate prop and the plugin's mail mode are unverified in CS2; m4's low-population run no
longer exercised a seat hand-over (its ask window crossed a round end; reported as NOT EXERCISED, the code is unchanged); the GMod models'
own z-fight; the 3D skybox's freed band; no far banyan LOD; questions below.

**Questions asked then, no answer recorded here:** where the stumps and the z-fighting he saw were (position or screenshot); whether "spire
fences" meant the prasat friezes; whether the in-play class tag with the points may stay; the bunker_small hull allowance; whether the
karst 1 / 2 tops should be playable (they are outside the foot line now).

## Earlier: (18 Dec 2026 pm: overhaul 6 PLANNED in docs/OVERHAUL_6.md. Before that, 11:00: mv-1.2.1 COMPILED and deployed; not seen in game)

Overhaul 5 (+ overhaul 4, whose own compile was stopped) compiled: deploy 07:0x (`--overwrite-map` for the skybox vmap,
which the 12 Nov skybox copy tool had put there, so the "edited in Hammer?" hold was a false alarm; backup .vmap.bak_<stamp>).
Assets, banyan copies and the 5 stock_lod wrappers compiled; panorama xml / 435 css / js OK. Map final 09:30-10:33:
2,052 compiled, 0 failed, 63 min, nav 21,733 areas, vpk 225,867,073 bytes. The 3D skybox needs
`build_maps.ps1 final "mg_monsoon mg_monsoon_3dskybox"` (addon then map; `final mg_monsoon_3dskybox` alone fails "no vmap"):
150 compiled, 0 failed, 7 min, vpk 84,009,398 bytes (10:41). The same two "Flat Hull" warnings as mv-1.0.1 (roof clips).
Next: skink52's Playtest 7 (docs/TESTING_MONSOON.md), which also covers the overhaul 4 Playtest 6 items.

## Earlier: (18 Dec 2026: overhaul 5 review fix pass, script mv-1.2.1; generated + simulated, NOT compiled, NOT deployed)

The 25 review-5 findings were each checked against the code: [docs/OVERHAUL_5.md](docs/OVERHAUL_5.md) "Fix pass" (finding, verdict,
what was done, how far checked). Nothing was compiled, deployed or committed; mv-1.1 is what is being compiled from the content addon.

- **Map generated once more** from `out/mg_monsoon_pre_ov5_fix.vmap` (827 s, 7465 entities, 6354 prop_static): causeway naga rails
  pitched to the deck with heads at both ends, lions on shared stepped plinths, a Khmer prasat (plinth, cella + porches, five
  octagonal storeys, lotus bud), world-mesh stair copings for the kinked C1 rails, wall dressing (string course, one cornice per bay,
  pilasters, roots), kit pieces on the grey_wet skin, fades on the ring gopuras' trims. All checks clean (check_world, check_play
  12, mesh, pit probe, assets 0 missing); nav ~15,656 areas is still over 15,000 (open).
- **FPS (offline):** with LODs at 1080p 6.90 / 7.60 M (mv-1.2 7.09 / 7.86, mv-1.1 7.42 / 8.70); with the walls' occlusion (GPU proxy)
  about 4.6 M average from the grid eyes; helicopters at 1500 u 6.36 / 7.44 M; 3D skybox 1.11 M with LODs.
- **Script mv-1.2.1:** helicopter soft wall back to HARD 600 / AHEAD 1.5 (the turn-back starts near the wall, not deep in the ring);
  flag D's capture area stops at the C2 outer wall. Mock suite 22 / 22, heli sim (new "soft wall onset"), ring-out piece: PASS.
- **Models to compile** (BUILD.md "Changed model sources"): 16 rebuilt LOD chains incl. bamboo (now one LOD), `guardian_statue` /
  `_l`, the 5 stock LOD wrappers, `guardian_statue_plain.vmat`. mv_asset_check now lists compiled copies older than their source.
  The banyan copies are back to the deployed 32 / 100.
- **Open:** a far jungle / canopy for the land beyond the ring (needs new models), far copies of the sky banyans, nav areas.
- **Next:** after the mv-1.1 compile: compile mv-1.2.1 (map, skybox, models above), deploy, Playtest 7.
- Renders: `out/ov5_renders/` (fixed renderer `out/scratch_ov5/fix/ov5fix_render.py`; the seam is judged on composites only).

## Earlier: overhaul 5 integrated (18 Dec 2026, script mv-1.2; generated + simulated, NOT compiled, NOT deployed)

Overhaul 5 answers skink52's mv-1.0.1 feedback on the karst "pillars", the tunnel black-out, FPS, a walled map, temple D and the lions,
plus the LOD and chase-camera items. The tracker with every number is [docs/OVERHAUL_5.md](docs/OVERHAUL_5.md) section 10; Playtest 7
in [docs/TESTING_MONSOON.md](docs/TESTING_MONSOON.md) is the in-game list (its first line, the bamboo calibration walk, must be done on
the mv-1.1 build before this one is installed). Nothing was compiled, deployed or committed.

- **Map generated twice** from `out/mg_monsoon_pre_ov5.vmap` (the mv-1.1 vmap). Pass 1 (`out/mg_monsoon_ov5_pass1.vmap`, scratch)
  trapped bots in the B court (gopura footings made a 40-u step in the passages) and failed seven checks; pass 2 (828 s, 7302
  entities, 6191 prop_static) is check_world / check_play / mesh / assets / pit probe clean. Skybox, radar, HUD, script rebuilt.
- **FPS (offline):** props in view with LODs at 1080p 7.42 / 8.70 -> 7.09 / 7.86 M (avg / max); LOD0 17.71 -> 14.20 M; wall occlusion
  not counted. The K constant (14.4 u per threshold unit at 1080p) is an assumption until the calibration walk.
- **Script mv-1.2:** `HELI.BOUNDS.HARD` 300, `AHEAD` 2.5 s, the on-foot ring rule (`CONFIG.RING`), the chase camera (track H). api
  --strict 0, tscheck OK, mock suite 22 / 22 PASS with the overhaul 4 pinned arguments (three mock waits lengthened, see the tracker).
- **Balance:** sim_balance 40 seeds: bots T 63 % (mv-1.1 sets 33-60 %), mixed T 75 % (mv-1.1 65-78 %); airframe life median 60 s (bots) / 48 s (mixed). The mixed set's T lean is still open from mv-1.1.
- **Next:** compile (main map, 3D skybox, the new models: `guardian_statue_l`, the stock LOD wrappers incl. the eroded crest, the
  `_plain` vmat), deploy, Playtest 7. Workshop description is out of date (see the tracker's last list); it was not edited.
- Backups: `out/mg_monsoon_pre_ov5.vmap`, `out/layout_pre_ov5.json`, `out/entities_pre_ov5.json`,
  `out/mg_monsoon_3dskybox_pre_ov5.vmap`; pass 1's outputs `out/*_ov5_pass1.*` (scratch, may go).

## Earlier: overhaul 4 fix pass (17 Dec 2026 night, script mv-1.1; generated + simulated, NOT compiled, NOT deployed)

The review-4 findings were each checked against the code and fixed or answered: docs/OVERHAUL_4.md "Fix pass" (finding, verdict,
what was done, how far checked). Nothing was compiled, deployed or committed. Playtest 6 (docs/TESTING_MONSOON.md) is the in-game list;
its first line is the rocket trail on a script-moved prop.

- **Map generated five times** from `out/mg_monsoon_pre_ov4_fix.vmap` (the integrator's run-3 vmap; user_edits 0); the last, 934 s,
  7828 entities, is check_play clean (12 checks; the firebase nav seed needed two goes), check_world / mesh / assets / radar clean.
  New `tools/pit_jump_probe.py` (rays out of and into every gun pit): 0 blocked rays over the 5 guns (16 on the run-3 map).
- **Script** (out/addon/maps/scripts/mg_monsoon.js, built from src/): api --strict 0 problems, tscheck OK; mock suite 22 / 22 PASS
  (out/logs/ov4/fix/suite/), mock_heli_sim PASS (rockets on a man standing still: 13 % kills of 160, limit 30 %).
- **Balance (open):** T `ARTY.AUTO_LOAD` 3 -> 4 s. sim_balance bots set (4 seed sets x 40) T 60 / 33 / 48 / 57 % (pooled about 50 %), but
  the mixed set stays T 65-78 %: CT loses about twice the airframes (mostly the mixed set's human-driver helicopter to rifle fire), and
  the airframe-life target (60-180 s median) is missed in both sets (40-48 s). AUTO_LOAD cannot fix that; the next lever is the
  helicopter's survivability or the mixed set's pilot driver (test/mock.mjs `drivePilotBal`).
- **Left open:** a world cue at the battery when a mission has no crew (field-phone sound), a mock case with OnPlayerKill a tick after
  the damage, a project-owned rocket trail particle, a missile-occlusion heli-sim case, a bigger rocket prop pool, review3's "kept for a
  human in the field" assertion (the final run ended the round before it), mesh audit's two new BAD fx models (mv_gunpip,
  mv_mission_ring: 50 % reversed normals; Nov files, not this pass).
- Backups: `out/mg_monsoon_pre_ov4_fix.vmap` is right; `out/entities_pre_ov4_fix.json` / `out/layout_pre_ov4_fix.json` are stale
  (Nov 18 copies, not run 3's): use `out/entities_pre_ov4.json` / `out/layout_pre_ov4.json` for the pre-overhaul-4 state.

## Earlier: overhaul 4 integrated (17 Dec 2026 evening; generated + simulated, NOT compiled; VERSION not bumped)

Overhaul 4 answers skink52's mv-1.0.1 feedback (docs/OVERHAUL_4.md: the eleven points, the tracks, and the integration tracker
at the end). Integrated by the integrator from tracks A (artillery + classes), B (helicopter weapons) and C (HUD + medi-shots).
**Not compiled, not deployed.** Playtest 6 in docs/TESTING_MONSOON.md is the in-game list (one line per feedback point).

- **Map generated three times** from `out/mg_monsoon_pre_ov4.vmap` (the backup of the live vmap: same sha1, no Hammer edits;
  user_edits.json empty). Run 1 (934 s) showed the T ready crates and sight seats inside the rocket launchers (check_world 3 / 4)
  and a garden plant under a rice basket (check_play 6); run 2 (921 s) fixed those; run 3 (934 s) moved the T seat once more.
  Final: 7,846 entities, 6,799 prop_static. Backups: `out/entities_pre_ov4.json`, `out/layout_pre_ov4.json`; run 1's vmap
  `out/mg_monsoon_ov4_run1.vmap` (scratch, may go).
- **Checks on the final vmap** (logs `out/logs/ov4/integ/run3/`): check_mesh 1,909 meshes 0 bad; check_world clean (overlaps 0,
  spawns 0 bad: the three T sight seats stand inside the launcher's bounds box and are listed, not failed: check_play 10 tests
  them with a player hull, 0 touching); check_world --budget exit 0 (avg 8.23 M / max 9.53 M tris in view at 25 u LOD
  switching); check_play clean, 12 checks (0 unreachable of 143 targets, 4 jump-escapable pockets 4,608 u2, 0 clipping, snags 426);
  mv_asset_check 235 assets, 0 missing, 7 not compiled (the new ordnance model + its 5 materials, expected before a compile);
  mv_mesh_audit --hulls 19 bad (the known far-LOD folds), 0 fitted hulls over limits; hull_fit check --strict 75 models within
  limits; mv_hud --words-strict 190 ids = contract, 0 problems, 0 over-length strings (hud_check gate inside it).
- **Script:** 6,694 lines; `api.py --strict --check` 0 problems; tscheck OK; the mock suite 22 / 22 PASS
  (`out/logs/ov4/integ/suite_final/`: heli_sim, f4, f32, f64 (32 humans), churn, edge, reload, restart, review2, review3, pt1,
  pt1_legacy, weapons, overhaul1, heli, arcade, overhaul2 seeds 7 / 11 / 23 / 31, overhaul2 with refused gives, arty4).
- **Balance (sim_balance 40 seeds):** bots T 55 % (22:18; target 45-55 met), rounds 13:01 median, airframe life median 42 s
  (target 60-180 missed). **Mixed T 60 % (24:16) on seeds 101+7i and 83 % (33:7) on seeds 1001+7i: target missed.** In mixed
  the test-driven humans fly (no AI pilot), and CT loses about 3 airframes for each T one (220 : 66; ov3fix was 180 : 174). One
  mixed match (seed 1001, `out/logs/ov4/integ/dbg/mix1001.json`): T holds A, B, C most of the round; CT lost 5 airframes to T 1.
  This is why VERSION stays at mv-1.0.1. Next: find whether the CT airframe losses come from the rocket nerf (the Apache's
  rockets were its answer to AT teams), the R1 seat rule in the test's human drivers, or the integrator's ownership change, by
  switching each off in `sim_balance.mjs 40 32 set=mixed seed0=1001`; then bump to mv-1.1.
- **Integrator's code changes** (small, in shared files; OVERHAUL_4 tracker lists them): R2 strings (20_players, 50_mounted,
  90_main mount prompts, `!roles` CLASSES card, "PILOTS CARRY A PISTOL"); drawBoard on `sightFields`; round-start gun reset of
  `fireBy` / `autoAt` / mission / pick; a human in the pilot seat owns the airframe (30_heli `enterHeli`); a departed player's
  shells and rockets credit nobody (90_main `forgetPlayer`); a human-flown airframe on its pad takes a bot gunner (85_ai);
  mv_hud HMD weapon row 580 wide; check_world gun counts from the layout and the T seat listing; check_play 10 covers gun seats;
  T crates / seat / garden plants in mv_places + mv_entities (+ `ARTY.SEAT_OFF` T [-88, 4]).
- **Open:** render_board's slides fail (`facts()` asserts `CAPTURE: true` / `PILOT: true`, gone from src/): its owner updates
  them, then the slides and Workshop art are re-rendered. docs/WORKSHOP_DESCRIPTION.txt and the addon's STEAM DESCRIPTION are
  out of date (left for their owner: lines 3, 25-26, 29, 36-38, 44, 48-49, 53, 61, 76). create/hud_check.py was pulled from
  this project; the libsync push to trenchwarfare-cs2 is held (it would carry other sessions' changes). Scratch to discard:
  `out/scratch_arty`, `out/scratch_arty_base`, `out/mg_monsoon_ov4_run1.vmap`.

## Earlier: mv-1.0.1 compiled and deployed (17 Dec 2026 morning; not seen in game)

**Compiled.** Deploy 04:57 (295 MB, 1,913 new model files: fitted hulls, banyan LOD copies). Assets OK; all 6 banyan copies compiled
(`lod_banyan.py --check-compiled` exit 0); panorama xml / 440 css / js OK. Map final: 1,109 compiled, 0 failed, **114 min**
(was 52): nav grew from 15,562 to **22,331 areas** (the rooms are walkable now), and "Compute Approach areas" alone took 69 min.
vpk 230,450,429 bytes (06:57). Two benign-looking warnings in the map's phys: "Ignoring invalid hull with 18 vertices: Flat Hull"
(x2). These are probably two sloped roof clips (`World.roof_clip`) with no thickness; check which with the vmap's clip brushes
before the next generate. Two huts may then lack a roof clip; a jump inside them is the in-game check.
Next: Playtest 5 in docs/TESTING_MONSOON.md (LOD calibration walk, rooms, doors, bunker lamp, human Apache pilot + bot gunner).
The 3D skybox map was not recompiled (its inputs did not change).

## Fix pass (17 Dec 2026: overhaul 3 + fix pass, script mv-1.0.1; generated / simulated)

**What the fix pass did.** A reviewer found 21 problems in the overhaul 3 integration (below). All were checked against the code:
20 confirmed and fixed, 2 of them only partly. The precise test disproved one of finding 9's spots, and finding 17 changed nothing.
The props were rebuilt, the banyan copies built again, and the map regenerated once (backup `out/mg_monsoon_pre_ov3_fix.vmap`).
Every check was run again. The table, the tests and Open are in [docs/OVERHAUL_3.md](docs/OVERHAUL_3.md), "Fix pass". Nothing was
compiled, deployed or committed.
- **Perf: the goal is NOT met.** The "met" claim rested on an assumed switch distance. Drawn with LODs: 8.33 / 9.66 M at 25 u per
  threshold unit (the banyan LODs are now exact and keep more triangles), 9.96 / 11.83 M at 50 u, 10.58 / 12.01 M scaled by size,
  plus 1.93 M of skybox. check_world 10 prints all of these. lod_banyan copies attributes exactly, audits every LOD (exit 1 on FAIL),
  and has `--check-compiled` (BUILD.md step 10b).
- **Collision:** the bunker lamp is up at the ceiling; the hut roof clip follows the roof's slope (no invisible ceiling); hooch_c lost
  its ladder; the FDC and GP tent are visibly shut; the FDC table sits along the porch; rocket_tripod, quad50_gun and culvert_bunker
  got fitted hulls; 5 more POCKET_FILL cells. check_play: PADW 16 graph plus a precise 4-u player-box flood; the rooms are targets in
  check 1 and on check 9's nav list; a head-height, clip-ceiling and sham-plate sweep in the rooms; the snag ring is in the local frame.
  Final map: check_play clean (12 checks; 0 stuck, 0 unreachable, every room on the nav), hull_fit strict all within limits.
- **Jungle:** each ground-cover pass has its own random stream now; this regenerate reshuffled the cover once (D's grass within
  800 u: 54, mv-1.0 59, mv-0.9 67), and it is stable from now on.
- **AI:** a human Apache pilot gets his bot gunner again (the solo rule only applies while a bot flies it); no gunner is seated on a
  dead airframe; releases count only gunners who had boarded; mock.mjs asserts all of it. Mock suite 21 / 21 PASS (two harness
  fixes: review3's leash piece, review2's live round).
- **Balance:** 240 bots-only rounds over three seed sets: 55 % T (tickets +20 ± 10, about 2 SE); mixed 53 %. Bots' helicopter life
  median 53-60 s (MISS), flag D 2.2-2.5 changes a round.

**Next:**
1. Ask skink52: the banyan copies ship decompiled Valve meshes (fine for this private build; for the Workshop accept it or build
   with `MV_BANYAN_LODS=0`).
2. At the next generate (optional): a POCKET_FILL cell `[4016, -2848, 4032, -2832, 620]` (a jump-out cell among the east bunker's crates).
3. Compile per the OVERHAUL_3.md list. First check that no tools game has the addon open, that there is no server lock, and that
   `lod_banyan.py --check-compiled` passes after the asset compile.
4. Playtest 5 ([docs/TESTING_MONSOON.md](docs/TESTING_MONSOON.md)): the LOD calibration walk first (it decides the perf result),
   then Playtest 4's list.
5. Perf, if the calibration says CS2 switches by screen size: a far card LOD for the banyans, LOD1 for D's statues, the skybox
   banyans.

## Earlier: overhaul 3 integrated (17 Dec 2026, script mv-1.0; generated / simulated, NOT compiled)

**What overhaul 3 is.** Three tracks on what overhaul 2 left open, then one integration pass. Tracker, compile list and the test
table: [docs/OVERHAUL_3.md](docs/OVERHAUL_3.md). Nothing was compiled, deployed or committed.
- **Perf (point 11):** our own LOD chain for the 6 stock banyans (`tools/lod_banyan.py`, LOD1 at about 800 u) and hidden faces cut
  from the 8 sandbag walls. Drawn triangles counted with LODs (check_world 10): avg / max 11.02 / 12.78 M -> 7.77 / 9.06 M (goal met
  only at the assumed 25 u per unit; the fix pass found it not met, above). [docs/SKYBOX_PERF.md](docs/SKYBOX_PERF.md) "Overhaul 2 perf track".
- **Collision (point 8):** `tools/hull_fit.py` fits convex hulls to the drawn mesh: 72 models, 0 walk-through, hulls more than 10 u
  off the drawn mesh 32 models -> 1 (m35, known). 56-u hut doors, enterable bunkers, hut placement rule, sham doors 3 -> 0.
  [docs/COLLISION.md](docs/COLLISION.md).
- **Balance:** the one-a-side cause was wrong; the AI Apache crew cost CT its infantry. A bot now flies the Apache alone on the chin
  gun; an AI gunner leaves a downed helicopter at once. Bots-only T 65 -> 50 % (default 40 seeds; 57 % on `seed0=1001`), mixed 53 % unchanged (60 % on `seed0=1001`). SCRIPT.md "Fix
  pass 2 balance".
- **Integration:** walls, log_fallen and supply_crate rebuilt (the last two fitted), banyan copies built, the map regenerated three
  times (the first two runs' checks found regressions: check tools blind to the banyan copies, the farm huts overlapping, a hut with a
  25-u step at its door, a 4-6 u lip at the bridge deck, floating rocket crates, a stuck cell, a can in a berm; all fixed in the
  generator or the checks). Final map (7,918 entities): check_mesh 0 bad, check_world clean, check_play clean (12 checks: sham doors 0, clipping 0,
  snags 247), hull_fit strict all within limits, mock suite 21 / 21 PASS. The T camp has 2 hooches now (4 in mv-0.9): the others
  stand on slopes with no walkable doorstep.

**Next:**
1. Ask skink52: the banyan copies ship decompiled Valve meshes in the addon (fine for this private build; for the Workshop accept it
   or build with `MV_BANYAN_LODS=0`).
2. Compile per the OVERHAUL_3.md list (full map compile, the 6 banyans, the walls, every fitted model, the script, the radar). First
   check that no tools game has the addon open and that there is no server lock.
3. Playtest 5 ([docs/TESTING_MONSOON.md](docs/TESTING_MONSOON.md)), then Playtest 4's list (still unplayed).
4. Requests outside this folder: neutral `create/` copies of hull_fit / the edge-collapse LOD and the libsync ORIGIN CHANGED items.

## Earlier: mv-0.9 compiled and deployed (16 Dec 2026 evening; not seen in game)

**State.** Overhaul 2 + its fix pass, the 11 class skins and the new presentation were deployed (`deploy_monsoon.py --apply`) and compiled
16 Dec 20:46-21:42: assets OK, panorama css 440 / xml / js compiled 0 failed, map final 1105 compiled 0 failed in 52 min, nav 15,562
areas, vpk 216 MB. Nothing committed yet (overhaul 1 is local commit a249975c, not pushed).
- **Skins shipped** (point 4 now delivered): 11 Rising Storm 2 shadow conversions per class + pilots; docs/SKINS.md "Shipped (mv-0.9)".
  Compiled skins + shared textures: 50 MB. Mock overhaul2: 27 players in their class skin.
- **Presentation:** 4 loading slides + Workshop preview / thumbnail (`out/workshop/`) from `tools/render_board.py`; Steam description
  rewritten for mv-0.9 (both copies identical, 7,849 chars). Every claim checked against src by a reviewer agent.
- **Next in game (Playtest 4, docs/TESTING_MONSOON.md):** `sv_showplayerhitboxes` on a bot in each skin; US GIs' right hand vs the vest;
  missiles (lock gate, command shots); engine sounds; aid stations; tunnels; launch with `-condebug` for panorama errors.
- Still open: bots-only T win 65 % (one heli a side), collision row 8 partial, performance beyond shadows.

## Earlier: overhaul 2 fix pass (16 Dec 2026, before the skins and the compile)

**What this pass did.** 30 reviewer findings on overhaul 2 (four lenses: heli, game, world, look; several repeat each other). Each is
answered in [docs/OVERHAUL_2.md](docs/OVERHAUL_2.md) "Fix pass". Fixed in code:
- **Missiles:** a missile-only slew (no backwards launch, no one-tick flip), turn rate from a lateral-acceleration budget, a lock only
  inside 35° of the nose (`NOSE ON TARGET` cue), command shots up to 35° off the rail with `TOO STEEP` past 60°. **New keys:** the seeker
  is always on; SHIFT + MOUSE1 fires a missile only at a LOCK (else rockets, as before overhaul 2); a double-tap of SHIFT arms the missiles
  (MSL ARMED: MOUSE1 = a command-guided missile). Bot pilots get their seek / lock tones; the cue goes off when a pilot leaves the seat.
- **Engine sounds** follow the engine command: rotor loop 3.0 s after the start, stop on shutdown, no shutdown whine after a round reset.
- **Pilot pistol fallback** (a refused Five-SeveN / Tec-9 leaves the era pistol), **`!uniform`** after a team switch, the **aid pill**
  hidden while a medi-shot is carried, the **ASSAULT class card**'s 6th line.
- **World:** terrain paint seams on the 512-u tile lines (dry dirt and slope from the global height), the aid D slot (cot placement rule),
  tunnel exposure volumes (max 2.0 in the galleries; the valley keeps 1.35). The vmap was regenerated.
- **Housekeeping:** `test/mock_point_script.mjs` reverted to HEAD (the hard rule; nothing used the change), 30 stale `test/_run_bal_*.mjs`
  deleted and `test/_run*.mjs` ignored.

**Open, said plainly:**
- **Point 4 (skins) is not delivered.** Same models as overhaul 1, pilots in infantry models. Next without downloads: convert / ship the
  on-disk Vietnam pilot / marine / bill / aviator / soviet models with review.py verdicts, then `SKINS_NEXT_ON`. Downloads wait for skink52.
- **Point 8 (collision) is partial:** 32 hulls still more than 10 u off, 3 sham doors, solid bunker interiors (OVERHAUL_2.md row 8).
- **Point 11 (performance) was a shadow-only pass;** LOD0 and drawn triangles went up. Banyan LODs / a jungle fade are the real item.
- **Bots-only balance** stays at T 63-73 %: the cause is the one-a-side rule (three a side gives 53 %), not the bot heal, the DShK at A
  or `FLAG_TIE`. The mixed set is in band. SCRIPT.md "Overhaul 2 balance" has the table.
- `create/libsync.py check`: monsoon's `check_play.py` (check 12) and `gmod_assets.py lods` changed their forked origins; port / ack in
  `create/` before the commit (outside this project folder: a request).

**Loading screen and Workshop art (16 Dec 2026, later):** 4 new slides for mv-0.9 replace the mv-0.5 three (title + how a round
runs, classes + pilot kit, flying keys + helmet sight + missiles, the ground: flags, aid stations, tunnels / sap, grid), drawn by
`tools/render_board.py` with their numbers read from `src/`; overlays in `out/slides/*_cs2.png`. `mv_hud.py SLIDES = 4` (css
regenerated with `--no-art`, hud_check 0 problems; `hud.json` unchanged). Workshop pictures `out/workshop/mg_monsoon_preview.jpg` /
`_thumb.jpg` (drawn map + gunship silhouette, no converted model art). `docs/WORKSHOP_DESCRIPTION.txt` rewritten for mv-0.9 with a
"private server build" footer. To compile with the rest: the 4 slides, the css and the layout xml.

**Next:** compile per the OVERHAUL_2.md list (the map needs a full compile), then Playtest 4 with the checklist in
[docs/TESTING_MONSOON.md](docs/TESTING_MONSOON.md) (fix-pass lines added). Nothing was compiled, deployed or committed.

## Earlier: overhaul 2 integrated (16 Dec 2026: simulated + generated, NOT compiled)

**What overhaul 2 is.** Script mv-0.9. It answers skink52's 14 playtest points:
- one helicopter a side, with guided missiles (SHIFT + MOUSE1) and a gun on MOUSE2 for both
- rebuilt helicopter and gun sounds (CS:GO recordings layered under synthesis), the Apache eye ahead of the windscreen
- class skins per side, the pilots' Five-SeveN / Tec-9 and medi-shot, the bottom-centre `!class` popup with no chat
- an aid station at each flag
- sandbag back faces and hut collision fixed, the bomb sites removed
- a T gallery to the village and a CT sap to the crash site
- the 1968 film grade and haze, dry raised dirt, the waterfall texture fixed
- grid squares and flag names readable on the minimap

The tracker, the exact compile list and the test results are in [docs/OVERHAUL_2.md](docs/OVERHAUL_2.md). The Playtest 4 checklist is in
[docs/TESTING_MONSOON.md](docs/TESTING_MONSOON.md); sounds are in [docs/SOUNDS.md](docs/SOUNDS.md), skins in [docs/SKINS.md](docs/SKINS.md).

**State:**
- The vmap was regenerated offline (16 Dec 18:45, 7,912 entities). All checks are clean and every mock scenario passes.
- Balance: the mixed sim set has T at 53 %; the bots-only set has T at 65-68 % (not retuned; see OVERHAUL_2.md).

**Next:**
1. Compile per the OVERHAUL_2.md list. This includes a full map compile of about 55 min. First check that no tools game has the addon
   open and that there is no server lock.
2. Playtest 4.
3. The skins downloads: SKINS.md shortlist, awaiting skink52's OK.

Nothing was compiled, deployed or committed.

## Earlier: overhaul 1 + fix pass (16 Dec 2026, simulated, NOT compiled)

**What overhaul 1 is.** Script mv-0.8: simulator helicopters (persistent collective, rotor RPM / torque, rate cyclic with SAS and
now attitude trim, autorotation), cockpit view with a helmet sight, aimable Mi-8 guns, held guns and a reticle for door gunners,
emplaced-gun gunners at the grips, the `!help` popup, the css fix, an FPS pass (fades, shadows, instancing), enterable tunnels, and
Day of Defeat rounds (prep / battle / end, waves, six classes, need-2 flags, a new 400-u flag pole, team calls). Tracker, compile list
and the Playtest 3 checklist: [docs/OVERHAUL_1.md](docs/OVERHAUL_1.md).

**Fix pass (16 Dec, after review).** 27 reviewer findings checked against the code: 21 fixed outright, 5 fixed in part or in the
generator/check only, 1 (balance) bisected but not fixed. The table is in OVERHAUL_1.md "Fix pass". The main ones:
- Helicopters: attitude trim above ETL (a human can hold a cruise), the engine-out autopilot autorotates, a landed engine-out wreck
  cannot be boarded, IAS is horizontal, SHIFT is free look only (fine control is SHIFT + SPACE/CTRL), the door gunner's held gun is
  re-selected / re-given and cannot be dropped.
- HUD: signed roll classes (no wrap at 180°), one frame per view for the helmet sight plus a bank scale, EDGE_X 680 for 4:3, the
  strip uses the effective need and says DEFENDED, budget reservations match the calls, spectators' timers expire, `!nohud`.
- Game: waves really group the dead, the two assault calls are 3.2 s apart, class limits are enforced at deploy / rack / team switch,
  a reload on the win screen keeps the round number, emplaced-gun gunners are not moved into walls, an IN THE ZONE toast.
- World (vmap regenerated offline, not compiled): flag A and E supply crates out of the lowered cloth's path, concealing foliage fades
  only at 8,500-9,000 u, the `mv_snd_flag_lost` emitter, check_play 11 fails on steep tunnel ramps (the map has only short steps).

**Balance (open).** Mixed set (the test's human drivers + bots): T wins 20-23 % on two seed sets, and 18-28 % with each overhaul
switch turned off in turn (waves, need-2, sim model, nose gun, class grants, held gun, bipod, emplaced-gun damage), so no single
switch explains it; T loses 1.5 times CT's helicopters and 4 times CT's deaths to emplaced guns. Bots set back to 55-57 %. Not
retuned; table and next steps in OVERHAUL_1.md "Balance bisection". Treat the Playtest 3 result as the measure.

**Needs compiling** (list in OVERHAUL_1.md "Exact compile list"; check first that no `cs2.exe -tools` session has the addon open and
there is no server lock): panorama layout + css (184 ids, 1815 rules), the HUD pictures (427, new `hm_bank`, `hm_bank_ptr`), the
script (5545 lines), the flag pole / zone stake / elephant grass models, the 8 call sounds + vsndevts, and a **full map compile**
(about 55 min) of the regenerated `maps/mg_monsoon.vmap`.

**Needs Playtest 3** (checklist in OVERHAUL_1.md and docs/TESTING_MONSOON.md): the Panorama error text if any, cockpit view (level
world, tilting canopy: acceptable?), trim and flight feel, engine-out let-down, the held door gun after a dry fire, emplaced guns
next to walls, the IN THE ZONE toast at C and D, the flag A/E cloth vs crates, foliage fades, classes after a team switch, FPS.

Nothing was compiled, deployed or committed.

## Earlier: overhaul 1 integration (16 Dec 2026, simulated, NOT compiled)

Overhaul 1 (script mv-0.8) is integrated and simulated. It covers:
- simulator helicopters, cockpit view and helmet sight
- aimable Mi-8 guns
- held guns and reticles for door gunners
- emplaced-gun gunners at the grips
- the `!help` popup
- the css fix
- the FPS pass
- enterable tunnels
- DoD rounds, waves, classes, need-2 flags, the new flag pole and the team calls

Nothing was compiled, deployed or committed. Next steps:
1. Run the compile list in [docs/OVERHAUL_1.md](docs/OVERHAUL_1.md), after the deploy checks (no `-tools` session on the addon, no
   server lock).
2. skink52 runs the "Playtest 3 checklist" (also in [docs/TESTING_MONSOON.md](docs/TESTING_MONSOON.md)).

Open items are in OVERHAUL_1.md "Open":
- the `mv_snd_flag_lost` emitter
- the zone marker at C and D
- the libsync pushes
- balance under the sim model (bots T 65 %, mixed T 20 %)

## Earlier: playtest 2 build (13 Nov 2026, after build stage 5: the playtest 1 build, ready for playtest 2)

**State in one line:** all four playtest 1 batches (S script and helicopters, W world, G era weapons, P prop quality) are in one
**compiled** build: `mg_monsoon.vpk` 53.1 min, `OK: 1024 compiled, 0 failed`, 0 DELETED, 0 missing, 0 physics-hull warnings,
**13,739 nav areas**; script mv-0.7; every changed asset compiled. **Not launched, not opened in Hammer since playtest 1.** Committed 43f73cd. The 6-hourly auto-resume was stopped at the Saturday 14 Nov 13:30 cutoff; next step is skink52's playtest 2 (TESTING_MONSOON.md "Playtest 2 checklist"), then a new tracker like PLAYTEST_1.md.
Record: [docs/BUILD_LOG_1.md](docs/BUILD_LOG_1.md) "Stage 5". Skybox not rebuilt (nothing feeding it changed).

**7 Dec 2026 (from another project): light probe volumes fixed, lighting rebuilt.** valley_probe (203 x 106 x 36 voxels) and far_probe_0/1 (137) were over CS2's ~128-voxel cap per volume, so their probes were baked further apart than asked; the 8 karst volumes, tunnel_probe and both mv_water_probe volumes had their origin inside rock (with flood fill the bake starts from the origin: inside-out probes). The repo's `tools/probefix.py` tiled them and moved the origins into open air, in the vmap (backup `F:/CS2Offload/probefix_20261207`) and from now on at the end of `make_map.py`; `check_world.py` check 9 runs `mapsanity.py --light`. `build_maps.ps1 lighting mg_monsoon` 7 Dec 20:13 (22.5 min, OK); `tools/probebake.py`: every volume lit (valley 0.49 as before), only the lobby black, as it was before (its lamps are not baked). Not seen in game.

**Next: playtest 2.** skink52 starts CS2 (docs/BUILD.md "Local test with bots": tools mode, `map mg_monsoon`, `version`) and works through
[docs/TESTING_MONSOON.md](docs/TESTING_MONSOON.md) **"Playtest 2 checklist"** first. What to test, from each batch's "only CS2 can confirm":
- S ([FIX_PT1_S.md](docs/FIX_PT1_S.md)): the flag cloth runs up and down the pole with a capture and the "CAPTURING B 45 %" prompt; the HUD
  stays up for joining players and the host; Apache rotors spin and spool; the Mi-8 hull solid at every distance; pilot guns (Apache MOUSE2
  chin gun, Mi-8 slick nose gun), impact puffs and the "why nothing fires" toasts; `!help` card + chat, `!controls`; the M249 report on the
  emplaced guns.
- W ([FIX_PT1_W.md](docs/FIX_PT1_W.md)): rounded tunnel mouths, smooth galleries with timber frames, no seam where the patch meets the
  terrain, bots through the shafts; no stuck spawns; no foliage line or pale trunk bands; vines lying on the temple stone; the new sandbag
  walls (texture, LODs, cover); wading / swimming in river, marsh, oxbow and paddies, the underwater look, bots at the fords.
- G ([FIX_PT1_G.md](docs/FIX_PT1_G.md)): era kits per side; the M1911 / M14 / M21 models in first and third person; REQ on the HUD, the
  armory on F at kit stations or `!armory`; unlocks (frag pouch, shotgun, carbine, sniper, 1 in 8); the M79's lob; bots buying; a
  rejoining player keeping his REQ.
- P ([FIX_PT1_P.md](docs/FIX_PT1_P.md)): sharp prop textures, layered thatch, straw that reads as straw, the Khmer lions and nagas; FPS / VRAM
  (placed-prop textures 338 -> ~550 MiB).
- This build: FPS with bots at 13,739 nav areas, and looking along the river (482 water pieces).

What this build changed beyond deploying and compiling (BUILD_LOG_1 "Stage 5", "Fixed along the way"):
- **Water physics.** The first compile gave the river, upper reach, marsh and oxbow `func_water`s no physics hull (curved or long meshes
  fail; found with world + phys test compiles). `mv_terrain.water_volume(pieces=True)`: one closed prism per top face. Recompiled clean.
  Rule in docs/reference/cs2-gotchas.md.
- W's props rebuilt with P's UV / atlas code (supply crate 53 -> 345 px/m, flag poles 169 -> 354); sandbag bag poles snapped (840-2,250
  zero-area slivers per wall); `prop_lint.py` skips animation SMDs; flag A cover kept at 14+ (haystacks at 0.92, ox cart search 360);
  `check_play.py` nav recalibrated on this compile (0.151 areas per cell). `create/gmod_assets.py` has S's normals fix; `libsync` all in step.
- Left: approach areas 17 min of the 53 (nav 13,739); `create/build_prop` zero-area test on rounded positions; `tools/watervol.py` may hit
  the same water-hull limit on ports.

## Earlier: after build stage 4 (12 Nov 2026, world pass 4, recompiled)

**State in one line:** `mg_monsoon.vpk` **recompiled** (42.0 min, `OK: 506 compiled, 0 failed`, 0 DELETED) with **12,597 nav areas**
(was 15,033; "Compute Approach areas" 454 s, was 348 s); **never launched, not opened in Hammer**. Committed 5989dfa.

**Playtest 1 done (12 Nov 2026, 19 findings): the fix tracker is `docs/PLAYTEST_1.md`, which is the work list now.** Batch progress files:
`docs/FIX_PT1_<batch>.md`. Resume by reading the tracker, then any batch file whose rows are not all closed.

**Batch W (world, findings 8-15) done 13 Nov 2026, generated only** (`docs/FIX_PT1_W.md`; review `docs/REVIEW_WORLD_1.md` "Playtest 1
fixes"): `out/addon/maps/mg_monsoon.vmap` regenerated (build 4) and every offline check clean; **not deployed, not compiled** (the lead
compiles S + W together). New since pass 4: tunnels as a surface-nets field (`tools/snets.py`) with timber shoring; real water volumes
(func_water, `rush_water_river_01a`, 120-u channel, 3 fords); full-height sandbag walls (`tools/p_sandbag_mv.py`, 8 models + LODs);
`vine_drape`; valley probe volume down to z -320 (the trunk bands / grass line); spawn hull test (generator + check_play 10, check_world 8
probes). The asset compile must include the 9 new props and `lighting/postprocessing/postprocess_filmic_underwater.vpost`.

**Release decision (skink52, 12 Nov 2026): private use only.** Keep the current build with the GMod conversions and player models;
no procedural-only public build. Do not publish to the public Workshop (docs/WORKSHOP_COMPLIANCE.md).
Records: [docs/BUILD_LOG_1.md](docs/BUILD_LOG_1.md) "Stage 4", [docs/REVIEW_WORLD_1.md](docs/REVIEW_WORLD_1.md) "Pass 4".

- Route balance: the CT deploy point (rack + spawn ring, `layout.firebase()`) moved 190 u west toward the gate (it sat behind gun pit 1):
  mirror balance A-D 1.06 -> **1.00**, C-E 1.11 -> **1.05**, B 1.06 -> **1.04** (check_play 1b). The firebase `POCKET_FILL` is re-derived
  (pass 2 cells + the ammo yard, the tower ladder foot and a few single cells): 0 stuck pockets.
- Nav: flag discs 600, road margins 64, the CT disc to the wire + 40, the T disc to its plateau - 50 (`mv_entities.NAV_ZONES` /
  `NAV_MARGIN`); check 9: 0 stations off, every flag routed both ways. `check_play.py` is recalibrated on this compile (90,815 cells =
  12,597 areas). Approach areas did not fall with the count: the next lever is fewer small areas inside the bases.
- Village: 9 huts again (the 9th east beyond the pig pen, r 771; it took one hedge bank's spot), the crater-stone pocket gone (stones keep
  a 40-u pad). Firebase: antenna mast, GP crew tent and the second latrine still have no clean room inside the wire (left out); the
  water trailer stands in the strip by the FDC.
- Checks on the compiled vmap: check_mesh 0 bad, check_world clean, check_play clean (9), mock 32 x 300 PASS; radar, board, HUD rebuilt.
- `create/check_play.py` has the nav estimate / gate / `--nav-plan` behind the adapter; `libsync.py check` all in step.
- 3D skybox cut to 1.93 M tris (docs/SKYBOX_PERF.md); instancing banyans (bakelighting 0 + probe volume) is an optional later step.

## Earlier: after build stage 3 (12 Nov 2026, nav cut, world pass 3, recompiled)

**State in one line:** `mg_monsoon.vpk` **recompiled** (41.5 min, 0 failed, 0 DELETED) with **15,033 nav areas** (was 33,661;
"Compute Approach areas" 348 s, was 1,569 s) and the script mv-0.5 compiled; **never launched, not opened in Hammer**. Not committed.
Records: [docs/BUILD_LOG_1.md](docs/BUILD_LOG_1.md) "Stage 3", [docs/REVIEW_WORLD_1.md](docs/REVIEW_WORLD_1.md) "Pass 3".

- Nav: `mv_entities.nonav_boxes()` keeps nav only on the bases, flags, roads / trails, two declared routes (west ford; CT's route
  to the temple) and the tunnels (243 NONAV boxes). `check_play.py` check 9 now estimates the nav (flood with NONAV nodes removed,
  calibrated on this compile: 0.130 areas per 16-u cell), fails when a station is off the nav or a base cannot route to a flag on it,
  and `--nav-plan` measures a markup change before regenerating. 15,033 is at the 15,000 line, not well under: next cut in REVIEW Pass 3 "Left".
- World: temple ghat (river stair landing + two flights; CT to D 5199 -> 4799, A-D balance 1.15 -> 1.06), temple court 4 balustrades
  + 4 lions (crate moved to the SE corner), a strangler-fig wall and a collapsed enclosure run at the knoll foot, village market lane
  (3 stalls), 2 platforms, spirit-house offerings, hut-roof clips, 8 huts (was 9), culvert bunker + M113 outside the firebase gate.
- Left: **C-E balance 1.11** (CT deploy point behind gun pit 1; needs a `layout.firebase()` change and POCKET_FILL re-derived),
  antenna mast / crew tent / second latrine (no room in the wire), one jump-escapable village pocket.
- Checks on the compiled vmap: check_mesh 0 bad, check_world clean, check_play clean (9), mock 32 x 300 PASS; radar and board rebuilt.

## Earlier: after build stage 2 (12 Nov 2026, the map compiled)

**State in one line:** `mg_monsoon.vpk` is **compiled** (final build, 65.8 min, 0 failed, 0 DELETED) and in
`game\csgo_addons\mg_monsoon\maps\` with the 3D skybox's own `mg_monsoon_3dskybox.vpk`; **never launched, not opened in Hammer**.
Not committed. Full record: [docs/BUILD_LOG_1.md](docs/BUILD_LOG_1.md) "Stage 2".

- Two generator faults made the compiler spin for ever on one core (no error, no log line); both fixed and now caught offline by
  `tools/check_mesh.py`:
  1. map load hung on the tunnel mesh's 6 "pinch" vertices (two open cells meeting at a corner): `vmesh.split_pinches()`;
  2. lightmap charting crawled on the 47,912-face `toolslightmapres` shell: `mv_terrain.build_lmres` now 256-u cells, 3,170 faces.
- Stats: vis 4,096 clusters (19 min); lightmap 2048 x 2048, 270,837 charts, no OOM (lighting 14.5 min); **nav 33,661 areas**
  ("Compute Approach areas" alone 26 min); vpk 183 MB.
- The skybox map needs its own build line: `build_maps.ps1 final "mg_monsoon mg_monsoon_3dskybox"` (one quoted argument).
- Offline checks after the fixes: check_mesh 0 bad, check_world clean, check_play clean (9), mock 32 x 300 PASS.

- **Script round 3 (12 Nov, simulated only, mv-0.5)**: bot-only T win 70 -> 49 % and mixed 56 -> 49 % over 80 seeds (team plan for bot
  deploys, AI pilot uptime 50 -> 75 %), plus AI crew hand-over, `!bots` vote, no teleport for a waiting human in the field, bot takeover
  (`OnBotControl`). Record and what is still short (flag D, perf +4 %): [docs/REVIEW_SCRIPT_2.md](docs/REVIEW_SCRIPT_2.md) "Round 3".
- **Script review pass 2 (12 Nov, simulated only)**: 10 bugs fixed in `src/` (1 high: a departed player's controller left in its slot
  kept its AI role / gun crew / helicopter; 6 medium: AI helicopter hand-over called more than once, not withdrawable, locked when its AI
  pilot left; pilotless helicopter ditched in the river; pilot back on his pad without his helicopter; AI gunner kept an abandoned one in
  the field; 3 low: empty panels after a restart, control characters in `say`, HUD lost while a client loads). VERSION `mv-0.4`.
  New `node test/mock.mjs 32 450 scenario=review2 humans=4` (each piece fails on `out/review2/before_review2.js`). Full record and
  what only CS2 can confirm: [docs/REVIEW_SCRIPT_2.md](docs/REVIEW_SCRIPT_2.md). SCRIPT.md "Tests" / CONFIG guide not yet updated for it.

**Next:** skink52 launches it (docs/BUILD.md "Local test with bots": tools mode, `map mg_monsoon`, `version`) and works through
TESTING_MONSOON.md. Watch FPS with bots (nav area count near the sibling's 44k that cost FPS) and VRAM (elephant grass is 109 MB of
206 MB aggregate vertex data; the 3D skybox is 16.2 M triangles and a 420 MB vpk, bigger than the map: likely the first thing to thin). Before committing: `create/libsync.py pull` for `vmesh.py` and `check_mesh.py` (the only two it lists as DIFFERS).

## Earlier: after world review pass 2 (12 Nov 2026)

**State in one line:** world review pass 2 is done and every offline check is clean (check_play 0 stuck pockets, check_world incl.
the new prop_dynamic archetype check, check_mesh, mock PASS); **nothing compiled from this pass, not opened in Hammer, not run in CS2**.
Not committed. Full record: [docs/REVIEW_WORLD_1.md](docs/REVIEW_WORLD_1.md) "Pass 2".

- Map `out/addon/maps/mg_monsoon.vmap`: 72.4 MB, 7526 entities, 1184 meshes (5 builds this pass; a build takes ~9 min, of which the
  "water" stage is now 3-5 min: `mv_terrain.mesh_low` calls `layout.height` per point, worth vectorising).
- Stuck pockets 12 -> 0: player clips over every sandbag wall and berm crest (`World.cap`, 16..200 u, inside the bags' footprint), pig
  pens clipped, tunnel floor grade limited, `POCKET_FILL` + a clip over the quad .50 base in `firebase()` (derived from check_play
  cells; the firebase uses its own RandomState, so re-derive them after any change to `firebase()`).
- Village: yard pieces right after the designed huts; 9 huts, shrine, 2 stalls, 3 cook fires, 2 climbable platforms.
- Temple: sculpted lion and naga rebuilt; new khmer_pillar(_broken), enclosure_wall(_ruin), root_wall, paving_slabs; paving, 8 lions,
  causeway nagas, porticos with architraves, east gallery, 5 enclosure walls, rubble clusters. root_wall / enclosure_wall_ruin built but
  not placed (no room clear of the court-edge balustrades; the knoll falls 26-40 deg past r 420: needs an outer terrace in layout).
- Firebase: wind sock placed clear of the rotor cylinders and lanes; water trailer placed; antenna mast, culvert bunker, crew tent,
  M113 still find no spot; a second latrine fitted but made a pocket (its roof stepped onto the wall caps), so it stays out.
- `shell_105_dyn` (dynamic twin, archetype "") for `mv_shell_*` and the cache list; `check_world.py` 7b fails on any prop_dynamic of ours
  with a static_prop_model .vmdl.

Checks (from `tools/`): `check_play.py`, `check_world.py`, `check_mesh.py` on `../out/addon/maps/mg_monsoon.vmap`: clean / clean / 0 bad;
`make_radar.py`, `render_board.py` rerun; `node tools/build_script.mjs && node test/mock.mjs 32 300` (project folder): PASS.

**Next:** redeploy (dry run first; the deploy + asset compile record is the next section and `docs/BUILD_LOG_1.md`), compile the new and
rebuilt props (guardian_statue, naga_balustrade, khmer_pillar(_broken), enclosure_wall(_ruin), root_wall, paving_slabs, shell_105_dyn),
then the map compile (step 11); look at the temple and the clips in Hammer; vectorise `mesh_low`. The shell_105 open point below is done.

## Earlier: after build stage 1, deploy + asset compile (12 Nov 2026)

**Deployed and assets compiled; the map is not compiled yet.** `deploy_monsoon.py --apply` created both addon folders (3114 files,
1242 MB). `build_maps.ps1 assets mg_monsoon` took 9 min the first time; run 1 had 5 sandbag models failing (missing stock hessian
materials: nothing called `stock.export_custom`), 3 single-LOD warnings and one transient shader-pack error; after generator fixes
(`stock.ensure`, `vtexread` PC default, `lod_decimate` one-group, `build_prop` spec `dynamic` for quad50_gun / rocket_122 / _rail /
_tripod) run 4 is 0 errors, 0 warnings, and the forced xml / css / js / svg compiles pass. Open: `shell_105` is both prop_static and
prop_dynamic (`mv_shell_*`) and needs a `_dyn` twin in `mv_entities.py`; libsync lists 4 changed shared tools to pull into `create/`.
Next: redeploy the polished vmap, then step 11 (map compile). Full record: [docs/BUILD_LOG_1.md](docs/BUILD_LOG_1.md).

## Earlier: after world review 1 (12 Nov 2026)

**State in one line:** the map is regenerated after a gameplay / clipping review and passes every offline check, including the new
`tools/check_play.py`; **nothing has been compiled, opened in Hammer or run in CS2**. Nothing is committed or deployed.
Full record: [docs/REVIEW_WORLD_1.md](docs/REVIEW_WORLD_1.md) (issues, fixes, before / after numbers, what was dropped and why).

- Map `out/addon/maps/mg_monsoon.vmap`: 71.3 MB, 7489 entities, 1095 meshes, terrain 83 584 quads (paddy tiles are 16-u cells now),
  6826 prop_static. Radar, board, script (`mg_monsoon.js`, 3341 lines) rebuilt from it.
- New tools: `tools/check_play.py <vmap>` (walk graph on a 16-u grid: reachability and stuck pockets, 1b walking routes base -> flag
  with mirror balance, sightlines, cover, rotor cylinders / approach lanes / karst landing discs, spawn safety, prop clipping, water
  edges, road grades / floors / holes, nav markup; writes `out/check_play.json`) and `tools/view_world.py` (plans and views with props).
- Balance: B was 1500 u nearer for T (deck cover closed the bridge for CT); now CT/T 5521 / 5281 (1.04), A-D 1.09, C-E 1.06.
- Layout moves: T pads 1 and 3 off the karst talus, C-123 90 u north, firebase tower / quad .50 / TOC, trail A-bridge 150 u east of
  the paddies, `ISLAND` threshing floor at flag A, `SPUR` road to the firebase, all roads graded to 13 deg. Contract names unchanged.
- psp_pad rebuilt without its wind-sock pole; `windsock` is its own prop (built, not placed yet).
- Left (documented in the review): village shrine / one stall / two cook fires and a second platform do not fit; temple court only
  3 balustrades + 1 lion; water trailer, culvert, antenna masts, crew tents dropped inside the wire; 12 jump-escapable pockets.

Checks (from `tools/`): `check_play.py`, `check_world.py`, `check_mesh.py` on `../out/addon/maps/mg_monsoon.vmap`: clean / clean /
0 bad; `node tools/build_script.mjs && node test/mock.mjs 32 300` (project folder): PASS. A map build takes about 8.5 min now.

## Earlier: after the integration pass (12 Nov 2026)

**State in one line:** the whole addon is generated and passes every offline check; **nothing has been compiled, opened in Hammer
or run in CS2**. Every "works" below means generated / simulated (words of `docs/reference/compatibility.md`). Nothing is committed
or deployed (`tools/deploy_monsoon.py` is a dry run; do not `--apply` without being asked).

**What exists** (all under `out/`, gitignored; `out/addon` is the content tree):
- Map `out/addon/maps/mg_monsoon.vmap` (63.5 MB, 6965 entities, 1090 meshes): terrain 672 tiles / 68k quads with the **image detail
  layer** (ravines down both valley sides; `layout.height = height_base + detail`, images in `tools/data/`, `docs/IMAGE_TERRAIN.md`),
  8 karst towers, water, lobby, firebase, camp, tunnels, 5 flags, village, temple, crash site, bridge, marsh, jungle
  (6307 prop_static, 146 models), 130 script prop_dynamic, nav markup (15 seeds, 94 NONAV boxes), rain, lightning.
- 3D skybox map `mg_monsoon_3dskybox.vmap` (11 Nov, not rebuilt: it uses `layout.ground_low`, which this pass did not change).
- Script `out/addon/maps/scripts/mg_monsoon.js` (3034 lines, VERSION mv-0.2), HUD xml / css / 100 pictures, radar, board, 3 loading
  slides, 41 sounds, 4 fx models (`models/mv/fx/mv_{tracer,mission_ring,gunpip,rocket}`), 117 procedural props, the Apache, 53
  converted GMod models (`models/mv/ext`), 4 GMod player models (`models/player/gmod/{nva_soldier,vietcong_soldier,soldier2_woodland,us}`
  + `shared`), `out/cache_models.json`.

**What changed on 12 Nov (integration pass)**
- **Model table `tools/mv_models.py`**: logical name -> converted model (when its .vmdl is in the addon) or procedural fallback
  (`MV_NO_EXT=1` forces the fallbacks, e.g. for a Steam Workshop build: the conversions are game rips, `docs/ASSETS.md`). Used by
  `mv_places.py` (`W.sprop`, `W.park`, `W.mount`), `mv_entities.py` and `layout.export()` (`models` block of `out/layout.json`).
  The script takes seats, exits, pods, hubs, gun muzzle / camera, trunnions, mount muzzle length, pad list and the hulk's yaw from
  `LAYOUT.models` (`heliModel`, `heliKind`, `wreckYaw`, `mountMuzzle`); CONFIG holds the same numbers as defaults.
  In use: Mi-8 `hip_slick` x2 + `hip_upper` gunship with `hip_rotor` / `hip_tail` on their hubs, `m101` + `m101_gun`, `m2_tripod` +
  `m2_gun`, `dshk_tripod` + `dshk_gun`, `heli_wreck_dyn` (crash hulk, both sides; `mv_models.ensure_dyn()` writes the prop_dynamic
  twin), `sandbag_cover` at the M2 / DShK nests, `m113` (bridge, two roads), `m35` (bridge, road 0), `ural`, `bm21`, `zpu4`, `gaz69` x2
  (camp), `m151` x2 (firebase), `t54` (road north of the bridge, smoking), `pbr` (afloat at the marsh), `comm_station` (CT TOC),
  `nva_ammo_case*` (camp ammo point), `rs_*` foliage (46 bamboo groves, ~100 slim trees and ~20 palms with trunk clips, bushes,
  ferns, taro, nypa, 70 mangroves / nypa at the marsh, tall grass, 586 ferns / bushes along the ravines, 1 hedge bank and 4 bamboo thickets
  at the village).
  **Converted models not used** (files left in `out/addon`; reasons in `mv_models.UNUSED`): hind, huey, lssc_boat, m114_howitzer,
  m40_rr, m60_gun, mortar_m1, pbr_mcv, rocket_grad, sandbag_fort (one convex hull: its inside would be an invisible solid),
  skyraider, tent_gp (our gp_tent kept), wood_tower (our guard_tower kept), w_ak47, w_m14, w_m60, w_m79, w_rpg7.
  Procedural props the map no longer uses while the conversions are present: heli_hip, heli_hip_gun, rotor_hip, tailrotor_hip,
  wreck_hip, wreck_huey, howitzer_m102(+_gun), m3_tripod, m2_gun, dshk_mount, dshk_gun, truck_wreck, m113_hulk, pbr_wreck.
- **Camp re-laid out** (`layout.camp()`): the Mi-8's rotor disc is 836 across, so `T_PLATEAU_R` 1000 -> 1250 (`T_FOOT_R` 2050),
  pads at 870+ between masts with wheels on flat ground, no camouflage nets over pads, battery in the middle, hooches north-west,
  gully 1 now starts below the plateau. `make_detail.py` was rerun for it.
- **Guard tower**: parapet rows lie along the platform edges (four courses, a gap at the ladder), hulls = platform slab 260..266,
  parapet, roof 350..353, four legs: 84 u of headroom. Rebuilt + `lod_decimate.py`.
- **Uniforms**: `CONFIG.UNIFORMS` = the four GMod models; cache props are `mv_cache_1..7` (the map used to name them by model,
  which the script never found).
- **`check_world.py` check 7**: every entity model must exist (ours as a .vmdl under `out/addon`, stock as `<path>_c` in the pak01
  index); it also lists unused conversions. `W.big_skips` prints every large optional prop that did not fit and what blocked it.
- `create/terrain_img.py` is a libsync copy in `tools/`; `libsync.py push` also refreshed `hud_check.py`, `lod_decimate.py`,
  `panorama.py`, `test/mock_point_script.mjs` here and `lod_decimate.py` in trenchwarfare-cs2 from their masters.

**Checks, all green on 12 Nov** (run from `tools/` unless a path says otherwise)
```
python make_detail.py                                   # 27 s; "max |detail| there: 0.000000" in the protected masks
python make_map.py ../out/template.vmap ../out/addon/maps/mg_monsoon.vmap ../out/addon     # 4.5-5 min, under the watchdog
python check_mesh.py ../out/addon/maps/mg_monsoon.vmap  # 1090 meshes 0 bad
python check_world.py ../out/addon/maps/mg_monsoon.vmap [--plot out.png [x0,y0,x1,y1]]     # RESULT: clean (7 checks)
python make_radar.py ../out/addon ../out/game ; python render_board.py ../out/addon ; python mv_hud.py ../out/addon
python hud_check.py --addon ../out/addon --name mg_monsoon --states ../out/hud_states.json --out ../out/hud/hud   # 0 problems
node tools/build_script.mjs ; node test/mock.mjs 32 600 ; node test/mock.mjs 4 600 ; npx tsc -p test/tsconfig.json   # PASS, PASS, 0 errors
python create/test/api.py --strict --check projects/monsoon-cs2/out/addon/maps/scripts/mg_monsoon.js   # from cs2mapping: 0 problems
python create/libsync.py check ; python ci/check_repo.py ; python ci/check_links.py --anchors --baseline ci/known_broken_links.txt
```
Order after a layout change: `make_detail.py` (if designed ground moved) -> `make_map.py` -> checks -> radar, board -> script build
(it bakes `out/layout.json`) -> mock. Props: `MV_OUT=<abs out/addon> python build_all_props.py <names>` then `lod_decimate.py`.

**Known open points**
- Never compiled: SMD material names ending `.vmat`, multi-hull physics of the conversions, the prop_dynamic twin of `heli_wreck`,
  terrain holes, nav markup, the blend paint in the ravine beds, ravine depth at player scale (cuts up to 49 u).
- Mi-8 seat, door-gun and pod positions are measured from the SMDs but not seen with a player in them; the door gunner sits at
  the left door (x 119), the pilot in the left seat. The hulk is a small burnt light helicopter, used for both sides.
- The converted foliage and trees are placed non-solid (their hull is one convex blob); slim trees and palms get a 6-sided player
  clip round the trunk (bullets pass). `m35` has no wheels (stripped hulk). The M113s are intact, not wrecks.
- Did not fit and is missing: firebase culvert guard post, 3 antenna masts, water trailer, an M113 inside the wire, the radios at
  the two FDCs (only the CT TOC has one); `ox_cart` on road 1. The firebase interior is full: pads, pits and keep-outs cover it.
- T pad 2: the tail boom overhangs lower ground (wheels are level). Hooches on the north-west side sit on the karst skirt (sunk
  uphill, listed as `slope`).
- Older open points still stand: bunkers are solid, no bicycles, gunner ammo read-out absent by contract, double-sided sheets to
  look at in Hammer (flags, parachute_silk, gp_tent, vine_curtain; camo_net is no longer used).
- `tools/_dry.py` was never tracked and nothing imports it; `git status` shows no deleted file.

**Next steps:** 1 compile under the watchdog when the PC is free (build flow: `docs/BUILD.md`, `tools/build_monsoon.md`, deploy
dry run first); 2 Hammer pass over the list above; 3 in-game checklist (`docs/TESTING_MONSOON.md`), starting with helicopter seats
and the rotor / tail props, the M101 tube on its trunnion, the mounted guns behind their sandbags; 4 weapons (`w_*`), statuary.

**Decisions that still hold:** project name mg_monsoon, prefix mv, vis groups mv_gen / mv_user, 40 u per metre, river water z -30,
CT firebase SE on a z 620 plateau, T camp NW at z 300 under karst, 5 flags (Paddies, Bridge, Village, Temple, Crash Site), Conquest
tickets, bots as infantry with script AI for vehicle roles (DESIGN 3.5), the CC-BY Apache for CT. Shared tool files are libsync
copies. Outputs live in `out/` (gitignored); turntables in `preview/`.

## Session 1 (9 Nov 2026): research, design, generator stage 1-3, first props

- Research briefs (toolkit, cs_script API, assets, gotchas) read; design written (docs/DESIGN.md). Stock asset survey done.
- Terrain/karst/water generation working; karst reshaped from mushroom blobs to fluted pillars (side-view check `out/karst_side.png`).
- Procedural helicopters built; paint `chip` semantics are "rust above this noise level" (0.05 = nearly uniform paint); slid-back
  doors made as hull-following panels (`hull_panel`). geo.decal takes UNIT axis vectors (sizes go in the size tuple).

## Props agent report (11 Nov)

Offline only: every prop was baked and looked at in its turntable (`preview/<name>.png`); nothing has been compiled or seen in CS2.
`out/props.json` holds 117 entries, all with a vmdl. Build: `cd tools; export MV_OUT=$(pwd)/../out/addon; python build_all_props.py <names>`
(serialise with `out/build.lock`; use `python -u` under the watchdog or its log stays empty until the end).

**Fixed**
- `arms_rack_*` dropped the ammo crate's decal image (KeyError 'st'): composed props now merge child images (`dict(imgs, sign=SIGN)`).
- `mv_geo.box` gave inside-out boxes when a mirrored call passed `s * a, s * b` (negative size): corners are sorted now. It was in
  fdc_bunker, conex, dshk_mount, quad50_mount/gun, school, ox_cart, howitzer_m102(+gun), rocket_tripod/rail, heli_hip(+gun), wreck_*: all rebuilt.
- Olive drab baked rust brown on boxy props (the baker's edge mask saturates at ~0.9 on ribbed boxes): `aircraft_paint` keeps only the
  top 15 % as edges when the mean is over 0.5. Rebuilt conex, howitzer, quad50, water_trailer, fdc_bunker, drums, cans, radio, guns.
- school roof (rafters were full-height fins), arms rack sign (floated above the frame), dshk wheels (stood in mid air), ox cart wheel
  (black disc over the spokes), sampan boards (poked through the hull), wattle and wicker shaders (checkerboard -> woven strips),
  `punji_stakes` no longer gets a bounding-box hull.

**Apache** (`tools/apache_setup.py` -> `out/apache.json`): `C:\source2\projects\apache\cs2_apache` holds only README/CREDITS/preview on
this PC; the converted trees are in `content\csgo_addons\mapgames`, which the script uses as its fallback source. Copied to
`out/addon/models/vehicles/apache` + `materials/models/vehicles/apache` (60 MB). vmdl archetype is `animated_model`, so it works as
prop_dynamic and no `apache_dyn.vmdl` was needed. Measured from LOD0: nose along model +y -> `nose_yaw -90`; body 592 u, 706 with the
rotor disc; rotor radius 303, hub (0, 0, 156.5); two pylons a side at y +-64 and +-95; chin gun muzzle 153 u ahead at z 27. Seats and
muzzles are heuristics from the geometry (`*_fwd` twins are in the nose frame): check them in game. `--scale` rewrites import_scale.
`heli_huey` and `heli_huey_gun` are removed (specs, models, materials, props.json, previews); `rotor_huey` / `tailrotor_huey` are
still built (unused), `wreck_huey` stays as the hulk.

**New modules** (names as asked unless noted)
- `p_jungle`: elephant_grass_a/b/c, rice_clump_a/b, reeds, bamboo_clump, rubber_tree, log_fallen, dead_tree, vine_curtain,
  root_tangle, supply_crate, flag_pole_n / flag_pole_t / flag_pole_ct **and** `flag_pole` (written by `python p_jungle.py` after the
  three are built: flag_pole_n's meshes, archetype "", material groups t and ct -> Skin 0 neutral, 1 T, 2 CT; rerun it after any
  rebuild of the three). Grass, rice, reeds, vines: no collision. vine_curtain's origin is on the GROUND under a sagging liana at 200 u.
- `p_bridge`: truss_span (origin = deck top centre, span along x, steel 22 below, truss 158 above), bridge_pier (origin = TOP bearing
  seat: place at span end, span z - 22; 280 deep), checkpoint (road along x), french_bunker (slit +x, door -x behind a blast wall).
- `p_temple`: khmer_gate, khmer_tower (chamber 140 x 140 x 150, door +x), naga_balustrade, guardian_statue, fallen_blocks,
  stone_stairs (origin at the foot, rises 80 over 140 toward +x, ramp hull), lintel_fallen. Shader `mv_shaders.khmer_stone` (+ `laterite`).
- `p_wreck`: c123_fuselage (floor 12 u up, open ends, cargo door +y, 7 hull pieces), c123_wing, c123_engine, pbr_wreck (origin on
  the river bed, lists 17 deg), truck_wreck, m113_hulk, cargo_pallet, parachute_silk (no collision).
- Helpers added to `mv_geo` (card, sheet, vloft, rect_loop, slab_wall -> mesh + one hull per wall piece, wedge_pts, drape, limb) and
  `mv_shaders` (khmer_stone, laterite, jungle_bark, sea_camo, stripes, flag_cloth, silk, ash, cardboard; bamboo takes `live`).

**LODs**: `python lod_decimate.py ../out/addon ../out/addon mv/<name> ...` (thresholds 20/60/120/240, no vmap option used) on
bunker_large, bunker_small, cargo_pallet, checkpoint, culvert_bunker, fdc_bunker, fuel_bladder, gp_tent, guard_tower, truss_span and
the five sandbag walls. Sandbag-heavy props skip LOD1 (under 20 % saving) and get LOD2-4 (about 78 / 45 / 14 % of LOD0).
Rebuilding one of these with build_all_props overwrites its vmdl: rerun lod_decimate on it afterwards.

**Known visual weaknesses**
- The turntable z-fights on double-sided sheets (flags, tarps, parachute_silk look speckled black there); in game each side is culled.
  parachute_silk, the flag cloth and supply_crate's tarp are the ones to check first in Hammer.
- guardian_statue is blocky (reads as a stylised lion, not a sculpt); naga_balustrade's heads are plain blocks; carving everywhere is
  a baked normal relief, not geometry.
- p_guns are simple box-and-cylinder guns; howitzer_m102's trail still bakes brown; water_jar and haystack are faceted.
- Foliage cards have straight bottom edges 2 u under the origin: they show on steep slopes. rubber_tree's crown is 46 flat cards.
- truss_span's paint is mostly rust (same edge-mask effect, left as "rusty"); french_bunker's roof aggregate is coarse.
- c123_wing's flap and pitot lie loose beside it; c123_engine's cowling is a black half shell.
- Hulls are boxes: c123_fuselage's rounded upper corners, the truss diagonals above 44 u and the tower's tier steps are approximated.

## Presentation agent report (11 Nov)

Details, regenerate commands and the in-game checklist: [docs/HUD.md](docs/HUD.md). Everything below is **simulated** only.

- `tools/sounds.py`: 41 synthesised wavs, 21 `mv.*` events merged into `soundevents_addon.vsndevts` (block `mg_monsoon`). Numeric
  listen-check clean (`out/sounds_report.json`): all peaks -0.72 dBFS, the 4 loops wrap with a step below their own 99.9th percentile
  sample step. Stingers (`mv.capture`, `mv.flag_lost`, `mv.radio_blip`) are flat events: everyone hears them. `mv.rocket_fly` is a 4 s one-shot.
- `tools/make_radar.py`: radar 1024 px from layout.py, square +-6400 (pos -6400 / 6400, scale 12.5), vtex + `out/game/resource/overviews/mg_monsoon.txt`.
  Also the map renderer (`render_sat`, `render_topo`) the board and slides use. Terrain raster cached in `out/cache` by layout.py's hash.
- `tools/render_board.py`: `mv/board.png` (north up, 640 px on screen, 4 px per step), the loading slides (4 since 16 Dec 2026:
  title + round, classes + pilots, flying, the ground; numbers read from `src/`), helicopter map icon, Workshop art (`--workshop`).
- `tools/make_sky.py`: `maps/mg_monsoon_3dskybox.vmap` (64 terrain sheets, 33 far karst towers, 2212 trees), check_mesh 0 bad.
- `tools/mv_hud.py`: 103 panel ids = docs/SCRIPT.md's HUD contract exactly; `hud_check.py` clean over 8 states at 1920 and 2333;
  `node test/mock.mjs 32 300` PASS with the xml / css / `out/hud.json`.
- Differences from the brief, all because the contract has no id for them: no gunner ammo read-out; the board is one north-up
  picture for both teams (`board_t.png` / `board_ct.png` are written but unused); `mv_status` sits under CS2's radar, not bottom
  left (that is the chat box).
- layout.py changed under this work (bases re-laid out): the radar, board and slides were re-run at the end; re-run them after any later change.
- Not done: nothing compiled with resourcecompiler; the horizon and heading-tape constructions have no in-game precedent in this repo.

## World agent report (11 Nov)

Offline only (generated, checked with `check_mesh.py`, `check_world.py`, top-down plots, the mock): nothing compiled or seen in CS2.

**Files**: `tools/mv_places.py` (stage 4), `tools/mv_entities.py` (stage 5), `tools/mv_stock.py` (stock model table, measured bounds,
fallbacks), `tools/check_world.py` (validation + `--plot out.png [x0,y0,x1,y1]`), edits in `layout.py`, `mv_terrain.py` (32-u tiles round
the tunnel portals and the farm), `make_map.py` (entities.json / layout.json now go to `out/`). Build 7-8 min (terrain 105 s, places
~150 s: `layout.height` per prop is the cost). `python check_world.py ../out/addon/maps/mg_monsoon.vmap` -> clean.

**Layout changes (needed, real prop sizes)**: CT plateau 760 -> 1200 (foot 2250), T plateau 700 -> 1000 (foot 1800); `firebase()` and
`camp()` laid out again (pads, pits, bunkers, FDC, tower, fuel, hooches, spawns; gate where road 0 crosses the wall); camp tunnel
portal moved to the east edge (the old one sat on rocket pit 1), galleries + chamber follow; flag A moved 50 u onto a dike junction;
flag B stands on the bridge deck (`BRIDGE_DECK_Z` 56, `flag_z()`), its spawns at both bridge heads; temple DShK moved to the east side
of the courtyard; `FLATS` (farm terrace); craters and gully 0 kept off the plateaus. `export()` adds `terrain` (128-u height grid),
`mountinfo` / `mounts` (from `out/mounts.json`, written by mv_entities), `tunnels`, `bridge`.

**What exists** (5743 prop_static, 123 models; 1620 optional props skipped by the placer):
- Firebase: 3-layer sandbag perimeter (57 u) with a player clip above, open at the gate and two sally gaps (blast wall inside each),
  6 dug-in bunkers (terrain cut out under their floors), 3 M2 nests on the wall, 3 howitzer pits (2-layer rings r 232, racks + shells
  outside the entrance), FDC bunker + plot table, ammo point, 3 PSP pads (scale 0.72), TOC tent + 2 masts, tower with an invisible
  ladder volume, quad-50 ring, fuel bladder + drums, culvert guard post, signs, latrines, water trailer.
- T camp: 3 Hip stands under scaled camo nets, 4 rocket pits and 2 DShK pits in swept earth berms (world geometry), FDC hut + table,
  5 hooches, ammo stacks, 3 cook fires (particles), propaganda boards, punji patches beside the approaches.
- Tunnels: one closed 16-u grid mesh (1060 cells), floor ~150 under the ground, 25-degree ramps in open cuts at the 3 portals
  (110 terrain cells removed, a 6-u step at each mouth), chamber with caches, arches where the roof starts, 13 unshadowed lamps,
  probe volume, Low hint.
- Flags: A dike junction + farm terrace (3 hooches, pens, well, cart, fence), sunken sampan in the oxbow; B two truss spans, pier,
  concrete abutments + 200-u earth ramps (world geometry, 12 degrees), checkpoint north, French bunker + neutral M2 south; C school,
  6 hooches, well, shrine, stalls, fences, palms, fires; D two stone terraces + 6 stairs (world geometry), tower, gate, DShK, nagas,
  lions, rubble, banyans; E C-123 fuselage / wing / engine (fire, smoke), 69 rubber trees in rows, pallets, parachutes.
- Waterfall (water_wall sheets, 8 noise-deformed boulders with rock/moss paint, foam particles, clip), marsh (330 reeds, 30 dead
  trees, PBR, sampan), sniper nests on the 3 landable karst tops, clip cylinders round all 8 towers, wrecks / logs along the roads,
  crater stones. Jungle: 977 banyans, 50 palms, 8 bamboo, 1310 understorey, 807 ferns, 1338 elephant grass, 178 rice clumps.
- Weather (fxkit): 7 rain particle systems (flags + bases, `mv_rain_N`), `mv_lightning` timer + faint env_fade.
- Entities: every CONTRACT name (401 checked) + `mv_flag_snd_<a..e>`; 8 mounts (3 M2 + quad-50 CT, 2 DShK T, bridge M2 and temple
  DShK neutral); 15 WALKABLESEED seeds, 85 NONAV boxes (steep, karst, deep river except fords at the bridge / A / marsh, outside the band).
- create/ tools used: primitives (box, wedge, stairs, sweep, cylinder, arch), meshedit (subdivide, noise), fxkit (weather_tiles,
  lightning). Not used: gen_buildings (the buildings are props), gen_world, gen_kits, matkit (stock materials sufficed), gen_light
  (it writes a whole sun / sky preset; the combined probe volumes already bake cubemaps), no painted detail heightmap.

**Known weak spots / for the Hammer pass**
- guard_tower: its hull platform top is z 300 under a roof hull at 350 (50 u headroom: a player cannot get in), and the platform
  sandbag rows stick out radially (bounds +-166). The ladder volume reaches 314. Needs a props fix (platform hull 260..266, rows turned).
- Bunkers are solid hull boxes: nobody enters; the M2s are on tripods in nests beside them. khmer_tower chamber / C-123 interior /
  French bunker rely on the props' hulls.
- truck_wreck is 135 wide on a 160 deck, so it stands beside the south ramp, not on the bridge. No bicycles (stock bike is loose
  parts). No path behind the waterfall, no gallery through the temple knoll, no roof access in the village, village has 6 of 9 hooches
  (road and spawn keep-outs), camp has no sampans.
- Double-sided sheets to look at in Hammer: flag_pole flags, camo_net (scaled 1.6 x 1.6 x 1.6), parachute_silk, gp_tent, vine_curtain.
- Props on slopes use the lowest ground under their footprint (uphill side buried); 893 props are listed as deliberately off the
  ground (stacked bags, platform / deck / karst / tunnel props, sunk trees) in `out/world_sites.json`.
- Valley-floor woodland is thin by design of `layout.jungle()` (a 30 % fill was added); only trunks are in the placer, crowns overlap.
- Unverified in engine: func_nav_markup NONAV boxes (key `navProperty_NavGen NONAV`), the ladder material volume, rain particle
  cost, lightning env_fade (alpha 26, also seen in the lobby and tunnels), terrain holes under bunkers.
- `mv_cache_*` holds 4 models (wrecks, rocket, shell): add uniform model paths to `out/cache_models.json` (a list) when they exist.
- `layout.mountinfo` is an object keyed "1".."8" (the script indexes it by mount number); the same entries are the list `mounts`.
