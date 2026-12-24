# cs2port: the CS:GO → CS2 map port pipeline

> **Committed untested, 14 Dec 2026** (skink52: commit now, test the next time this pipeline is worked on). Check in game before building on it: `arenashell` (new, opt-in), `moversolid.py` (**does not work**: failed in game 19 Dec 2026, use `scriptmover.py`), `visfit` corridors per compartment, `smokestack` one particle per solid, `build_maps.ps1` particle pre-compile, autoport `mapchecks` (reach / perfcheck after each build, report only; never run in a real autoport yet), `waterblend.py --horizon` at 1:16 (not compiled), the VConsole "console in front" packet (VFCS: CS2 kept running while minimised; not checked in game), and `preview3d` / `region` / `reach` / `perfcheck` on a real port.

> **AI-generated code.** These tools were written by Claude (an AI agent) for skink52's CS:GO to CS2 map ports, not hand-written.

> **A ported map is not a finished map.** The pipeline gets a CS:GO map most of the way to CS2: it loads, plays and builds. It does not make it
> Workshop-ready. Every port still needs a person to load it and look: lighting and shadows, materials and shaders that did not carry over,
> skyboxes (maps with several arenas especially), collisions, map logic that CS2 handles differently, the loading screen and the Steam
> description. Multi-game and scripted maps need the most. The tools list what they could not check; they cannot see the map.

On the PC they live in `C:\source1\cs2port\tools` (this repo's `tools/` folder). **Since 2 Nov 2026 everything runs on the PC itself:** Claude Code
runs from `C:\source1` and runs the tools, Valve's importer and the compiler directly, and the stage C working root is `C:\source1\cs2port\work`
(built by `autoport/pclocal.py root`). The cloud-workspace route (tools in Claude's workspace, files sent through the linked-computer tools, batch
files double-clicked by the mapper) still works and is kept below where it differs. Hammer must stay closed while Claude edits a map. Paths below
are the PC paths; see [setup.md](setup.md) for how the repo maps onto them. Every tool with its usage line is in the tool index,
[tools/README.md](../../tools/README.md). On the PC this file is `C:\source1\cs2port\cs2_port_pipeline.md`.

## The normal way: autoport

[autoport](../../autoport/README.md) runs every stage below for a list of maps with nobody watching: `C:\source1\cs2port\autoport\run_autoport.bat`,
paste the map names, confirm. Each map gets its type's extra steps (TTT, course, jailbreak), the checks in [Checks before the build](#checks-before-the-build),
and a build. Maps with anything missing, wrong or unknown are held for Claude ([autoport/REVIEW.md](../../autoport/REVIEW.md)) while the rest build; Claude
marks a held map ready with `autoport.py review ready <addon> --note "..."` and it builds by itself. The steps below are what autoport does, and how to
do any of them by hand.

## Quick start for an agent (by hand)

1. Duplicate check: `python3 tools/ports.py check <existing_ports.txt> <name>...` plus a web search (Steam Workshop, GameBanana). Report hits before going on.
   TTT maps are the exception: other people's TTT ports need a dedicated server, ours play from the map's script ([conventions.md](conventions.md)).
2. Stage A: `OUT=<dir> BSPSRC=<bspsrc> python3 tools/prep.py <bsp>... [bspname=addon] [--ports=existing_ports.txt]`. Needs `tools/addon_template/`
   and BSPSource: on the PC `BSPSRC=C:\source1\cs2port\autoport\bspsrc.bat` (BSPSource's own image, no Java setup); in the cloud `tools/bspsrc.sh` (see
   [setup.md](setup.md#cloud-workspace)). Output: `OUT/<addon>/pc/...`, `OUT/<addon>/manifest.json`, `OUT/<addon>/zips/`.
3. Put the files in place: on the PC `python autoport/pclocal.py deliver OUT/<addon>/manifest.json`; in the cloud `device_commit_files` with the manifest
   pairs. Add the map to `existing_ports.txt` (`ports.py add`) and put `addon [vmfname]` in `queue.txt`.
4. Stage B: `run_import.bat` (on the PC Claude runs it, under `autoport/watchdog.py`; in the cloud the mapper double-clicks it).
5. The working root (`<root>`): on the PC `python autoport/pclocal.py root <addon>` builds `C:\source1\cs2port\work` (the addon's content as a junction,
   the VMF, both VPKs, the embedded files); in the cloud stage it by hand ([setup.md](setup.md#cloud-workspace)).
6. If material paths had spaces → `matnames.py`.
7. Stage C: `python3 tools/stage_c.py <addon> <root>`; then, on its output: `disprestore.py` if the import log has "missing a needed subkey" (it needs a world mesh
   as a template, which the importer's vmap may not have until the prefab merge), `skysplit.py` if the map had a `sky_camera`, `stage_d.py … gameui` if it
   has game_ui, `laserhurt.py` if the log flags damaging lasers, `glowfix.py` if the map has parented glows. A NEED line lists CS:GO files stage C couldn't
   find: copy them from the extracted CS:GO content (`<CS2>\csgo`) into `<root>/embedded/<addon>/` and rerun (no archive chunks needed).
8. Back up the PC's `.vmap`, then copy back `<root>/out/<addon>/` (content) and `<root>/out/<addon>_game/` (game) — only changed files
   (`python autoport/pclocal.py apply <addon>` does both and backs up each changed vmap).
9. Run [the checks](#checks-before-the-build), then build: `build_maps.ps1 <addon>` (or `build_queue.txt` + `run_build.bat`); read `logs\` afterwards.
10. Record the port: `ports/<addon>/` README + cleanup log + scripts, a `CHANGELOG.md` line, `CAPABILITIES.md` if something new became possible.

## Who does what

| Stage | What happens | Who |
|---|---|---|
| A. Prep | BSPSource decompile with embedded files unpacked (`bspsrc` extracted from your jlink image, run on Java 21). VMF renamed to the addon name. **Hammer re-save fix** (`hammer_resave.py`) adds versioninfo/viewsettings/cordons, editor blocks and side `rotation`, and rewrites planes and axes at %g precision with upper-case materials. The result matches a real Hammer save structurally. func_illusionary (on Valve's import exclusion list, so it would vanish) becomes a never-solid func_brush. **Displacement subkeys** (`dispkeys`, `hammer_resave.disp_keys`): every dispinfo that lacks `offsets` / `offset_normals` (BSPSource never writes them) gets them (all `0 0 0` / `0 0 1`, one row per vertex row, before `distances`) and an empty `triangle_tags` is filled with 9s, so the importer should bring the displacements in natively instead of logging "Found a displacement missing a needed subkey." once per displacement and dropping them; blocks that exist are left alone. Unit tested (synthetic VMF, 19 Dec 2026); the importer's handling of the filled keys is Untested (reported by Ebrehe, de_mikla port checked against CS:GO screenshots; idea from his MIT cs2-map-port-tools). `disprestore.py` stays the fallback: if the import log still shows the subkey line, run it after stage C as before. Materials and models are packed into `C:\source1\cs2port\assets\<addon>.zip` (plus `.2`/`.3`/`.4.zip` for big maps, each under ~14 MB: see the transfer limit in [ai-workflow.md](../reference/ai-workflow.md#transfer-limits-and-traps)), and `run_import.bat` unpacks them into `csgo\` (files that already exist are never overwritten). Claude doesn't need access to the `csgo` folder. The decompiled embedded files go to `C:\source1\maps\<addon>_embedded.zip` as a backup (one file instead of hundreds to transfer; stage C re-extracts them from the BSP into `<root>/embedded/<addon>`). Pakfile entries stored with an absolute path (`c:/…/csgo/maps/x.nav`) are cut back to the part after `csgo/`. Sounds go to `<addon>\sounds\` with cleaned names (`maps\<addon>_sound_renames.json`). Other embedded files go to the addon. The addon is created from `tools/addon_template/` (a copy of Valve's `addon_template`, see [setup.md](setup.md)), the same way the Workshop Tools launcher does it. | Claude |
| B. Import | Double-click `C:\source1\cs2port\run_import.bat`. For each line in `queue.txt` (`addon [vmfname]`) it re-renames `vpk.signatures` if Steam restored it, unpacks `assets\<addon>*.zip` into `csgo\` with `tar -k` (log `logs\<addon>_assets_unpack.log`; if `csgo\` is a junction to another drive, as on skink52's PC, they land there with no extra step: [setup.md](setup.md#offloaded-to-f-moved-from-e-19-dec-2026)), runs `import_map_auto.py` (Valve's importer without the Enter prompt), then `post_import_cleanup.py`, which first runs `vmap_refs.py` so the model/material list comes from the `.vmap` and its prefabs rather than the importer's `_refs.txt` (and lists stock CS2 stub materials in `<addon>_stub_materials.txt`). Each `cs_mdl_import` runs under a watchdog: models with a loose `.mdl` but no `.vvd`/`.vtx` are skipped, a run with no output for 120 s (or over 15 min) is killed and listed as stalled, other failures retry up to 3 times (output in `maps\<addon>_mdl_import.log`). The cleanup report ends with **WHY MISSING**: for each failed model or missing texture, the vmap/prefab that used it and same-named files in the CS:GO content or CS2's VPK. Logs go to `logs\`. | Claude on the PC (autoport, under the watchdog); the mapper in the cloud route |
| C. Clean | `stage_c.py <addon> <root>` edits the .vmap directly. It collapses every prefab (lighting/nav/audio/cubemaps/environment/gameplay) into the map with world offsets kept; a 3D skybox prefab stays as a prefab. It then runs the fixes below and writes `maps\<addon>_cleanup_log.txt`. | Claude |
| D. Build | Double-click `C:\source1\cs2port\run_build.bat`. CS2 can stay open if it was started before the build and stays open until the build ends (see below). It compiles every map in `build_queue.txt` from the command line, one at a time, and moves each built .vpk into the game addon before starting the next (see below). Then test in game and report anything odd. | Claude on the PC (autoport); the mapper in the cloud route. Testing in game is always **you** |

## Before porting: duplicate check and names
- Claude checks every requested map against `C:\source1\cs2port\existing_ports.txt` (`ports.py check <existing_ports.txt> <name>...`, which ignores prefixes, `_cs2` and version suffixes) **and** searches the web (Steam Workshop, GameBanana) for a CS2 port that already exists. Any likely duplicate is reported before stage A starts, and that map is not ported unless you say so.
- **Steam Workshop pages: ignore the "removed" banner** (this is the full explanation; the other docs point here). Every Workshop page's HTML contains hidden template text: "This item has been removed from the community because it violates Steam Community & Content Guidelines. It is only visible to you." and "This item is incompatible with Counter-Strike 2." A browser never shows it, but WebFetch's page reader picks it up on healthy items too (checked 17 Oct 2026 against an unrelated public collection). Never report an item as removed or incompatible from that text. An item that really is removed doesn't load at all for an anonymous visitor; a page that shows visitor/subscriber stats is live. (A Claude session wrongly reported the mg_smee_tower_cs2 item as removed this way, twice.)
- Addon names are the BSP name with version/bloat stripped: `_v2`, `_v1_2`, `_b3`, `_rc1`, `_final`, `_fix`, `_beta`, `_csgo`, `_hdr`, `_ws`… (`mg_x_v2_final` → `mg_x`). A different name can be forced with `bspname=addonname`.
- Each map Claude starts is added to `existing_ports.txt` as `<addon> [in progress] [skink]` (`ports.py add <existing_ports.txt> <addon>`). A successful build changes it to `[in progress, built]`. `[briar]` lines are maintained by hand; `[ported]`, `[*original*]` and `[ext. port]` lines are never changed.

## Stage C fixes (automatic; the importer's main .vmap is keyvalues2 text and is saved back as binary)

Step keys in run order (from `stage_c.run()`; `run_pass.py` takes these names): `merge, io, wall, equip, launch, push, cmd, roundcfg, score, speed, gravity, momentum, dead, trigmat, toolpaths, trigsplit, thintrig, spawnlift, spawndropfix, rendermode, renderamt, steam, smoke, fire, particles, sounds, soundscapes, soundscripts, doors, overlays, overlayfix, ovlquads, facescale, culled, displaybrush, splitfaces, sky, skyvis, vis, beams, spotbeam, ropes, lights, alpha, waterprobe, probefix, probes, radar, assets, matflags, matscroll, pbr, compat, physboxmass, origindup, droppedio` (plus `overlaydepth`, `physpush`, `nullparams`, `numnames`, and the opt-in `texlights`, `lightcal`, `lightcal_apply`, `fullbright`, `colorcorrect`, `underwaterfog`, `propshadows`, `thintrigfix`, `spawnliftfix` when named; `nullparams` and `numnames` always run with `io`).
`alpha` and `assets` need CS2's `pak01_dir.vpk` staged as `<root>/vpk/cs2_pak01_dir.vpk`. `skyvis` runs only when `vis` isn't in the list.

- **Prefabs** (`merge`): every prefab (lighting/nav/audio/cubemaps/environment/gameplay) collapsed into the map with world offsets kept; a 3D skybox prefab stays a prefab.
- **Dropped outputs** (`io`): puts back outputs the importer dropped (diffs every entity's outputs against the decompiled VMF), and reports the cosmetic
  entities the importer leaves out (point_spotlight, func_dustmotes, func_precipitation, env_lightglow, fog, colour correction). Then `io_fixups`:
  logic_auto "Global State to Read" `is_pc` is cleared (CS2 never sets it, so the logic_auto never fired), and output targets that match an entity
  only case-insensitively get the exact name (stage D `iofix` for maps already past stage C). Before the diff, output parameters the importer wrote
  as `(null)` are cleared (`nullparams`, `tools/repair.py`): otherwise the diff re-added the `""` original next to it and the output fired twice. Vector/angle keys with fewer than 3 numbers
  (`movedir "0 90"`) are padded with 0: CS2's compile drops the whole entity otherwise.
- **func_wall_toggle** (`wall`) → func_brush (Solidity Toggle; StartDisabled from "Starts Invisible"). TurnOn/TurnOff → Enable/Disable.
- **game_player_equip** (`equip`) → weapon0..weapon21 slots, and `Use` inputs on them → `TriggerForActivatedPlayer`. Equips without "Use Only" (CS:GO ran them
  on every spawn) are run by the io script one tick after `OnPlayerReset`: strip first if flagged, then give only the items the player doesn't already have.
- **trigger_push** (`push`) → trigger_multiple plus `maps/scripts/<addon>_io.js` push zones (`PushIn_n`/`PushOut_n`) that copy CS:GO's base-velocity push (players keep their own speed on top; see the trigger_push gotcha). An up push that overlaps a forward push stays a real CS2 trigger_push at 40/700 of its CS:GO speed (skink52's ba_jail_keimusho fix; scripting both made the jump impossible), listed in TO CHECK
  (clamped to 3500). Names, filters and Enable/Disable are kept.
- **point_servercommand** (`cmd`) → script `Cmd_n`, with "Ported to CS2 by skink52" added after CS:GO port credits.
- **Round setup** (`roundcfg`): a point_servercommand `port_servercommand` + logic_auto set `mp_freezetime 0` / `mp_roundtime 10` (minutes; none on `de_` maps) OnMapSpawn. Maps with
  only one team's spawns also get `mp_limitteams 0` and `port_knife_equip` (skipped if a spawn equip already gives a knife); `mg_` maps get
  `mp_solid_teammates 0`, `de_` maps `mp_limitteams 1`, and every map `sv_airaccelerate 2000`. Rerun (`run_pass.py <addon> <root> roundcfg`) on a ported map, it adds only the commands that are missing.
- **game_score** (`score`) → script `Score_n`.
- **player_speedmod** (`speed`) → script `Speed_n` (ground speed driven from the player's keys).
- **trigger_gravity** (`gravity`; does nothing to players in CS2) → trigger_multiple whose OnStartTouch fires script `Gravity_<scale>`; names, filters and
  Enable/Disable are kept. While a player is airborne the script adds back `(1 - scale) * 800 * dt` of vertical velocity each tick. Leaving the trigger fires
  `Gravity_1` (OnEndTouch), so a zone is low-gravity only while you are inside it; a respawn also resets it. `gravity.py`; stage D runs it as `gravity` on an
  already-cleaned map and adds the section to the existing `<addon>_io.js`.
- **game_round_end / player_weaponstrip** (stage D `roundend`, `tools/roundend.py`; autoport runs it when the VMF has either class): neither class is in CS2's
  .fgd. EndRound_Draw / _TerroristsWin / _CounterTerroristsWin → script `RoundEnd_<n>_<mode>` (CS:GO's delay parameter added to the output delay):
  FireWinCondition on the map's info_map_parameters (`port_map_params` added if there is none; Hellmatch's verified method), and if the round hasn't
  ended 1.5 s later, mg_mario_party's fallback (kill the losing team, then `mp_default_team_winner_no_objective` and the clock run out). The entity's
  OnRoundEnded outputs fire from the script. Strip / StripWeaponsAndSuit → script `WeaponStrip` (`DestroyWeapons()` on the activator). mg_minecraft_multigames
  and mg_nature_multigames, 9 Nov 2026; not yet checked in game.
- **CS:GO weapon world models on props** (stage D `weaponmodels`, `tools/weaponmodels.py`): cs_mdl_import can't compile `models/weapons/w_*.mdl`
  ("Models failed to compile" in the import report); the props get CS2's `weapons/models/<dir>/weapon_<name>.vmdl` and Hammer's asset list is updated.
- **Dropped player tints** (stage D `playercolor`, `tools/playercolor.py`): `!activator Color "r g b"` outputs the importer dropped come back from the VMF as
  script `Color_<r>_<g>_<b>` (`SetColor`); the ones it kept (20 of 23 on mg_color_multigames) are left alone.
- **Dead entities** (`dead`): env_sun removed; point_viewcontrols that no output targets (and unnamed ones) removed; prop_hallucination → prop_dynamic (if
  targeted) or prop_static; func_breakable_surf → func_breakable (glass); func_physbox_multiplayer → func_physbox. Listed as TO CHECK, not converted: env_spritetrail, env_screenoverlay, point_clientcommand, game_ui (use the stage D `gameui` pass),
  logic_script, env_entity_igniter, func_precipitation, env_fog_controller, entities with a `vscripts` key, VScript inputs in I/O (RunScriptCode,
  RunScriptFile, CallScriptFunction), and a CS:GO 3D skybox (`sky_camera`), which needs a separate skybox map in CS2 (`skysplit.py`).
- **Render modes** (`rendermode`, before `renderamt`; also a stage D pass): CS2's `RenderMode_t` has only `kRenderNormal`, `kRenderTransAlpha` and
  `kRenderNone` (the game DLLs, 5 Nov 2026; the FGD still lists Source 1's ten). The importer copies CS:GO's numbers (1, 2, 4, 5, 10 in our ports), which CS2
  reads as bad enum values or, by value, as the wrong mode (2 = kRenderNone). 0 stays; 10 Don't Render and 6 → `kRenderNone`; every other number or old name
  (Color, Texture, Glow, Additive …) → `kRenderTransAlpha`. Not yet checked in game (see [cs2-gotchas](../reference/cs2-gotchas.md#entities-that-changed-or-vanished)).
- **Sounds** (`sounds`): ambient_generic custom sounds → soundevents in `soundevents_addon.vsndevts` ("Play everywhere" uses the stereo base; others a 3D
  event with the original radius; radius 0 plays everywhere, as in Source 1). Stock CS:GO sounds are pulled out of CS:GO's VPK into the addon. WAVs that aren't 16-bit PCM are re-encoded (MS and
  IMA ADPCM included; other codecs are flagged), and autoport holds a map whose build left a sound without a `.vsnd_c`. Looping wavs with no cue marker get one (at the `smpl` loop start if there is one), since CS2 only loops wavs with markers. Ranged sounds of 20 s or more (music) get `voice_culling_threshold = -1.0` so they keep playing
  silently out of range and resume in step when a player comes back (`tools/rangedmusic.py`; it runs over the whole vsndevts, hand-written events too).
- **Soundscapes** (`soundscapes`, before `soundscripts`; `tools/soundscape.py`; also a stage D pass; 20 Dec 2026): Valve's importer sets every
  env_soundscape to `enablesoundevent 1`, `soundevent "<soundscape name>"` (seen in five of our vmaps), and CS2's FGD says the entity then
  plays that soundevent. Before this step the `soundscripts` step found the name in `scripts/soundscapes_*.txt` and read the soundscape as a
  soundscript, so a soundscape became one random-pick event with no retrigger (mg_kohztec_course's `kohztec.outside`: 12 files, 3 loops and
  9 one-shots, in one event; that it then plays one file is an inference, Untested in game). `soundscripts` now skips `scripts/soundscapes_*`.
  The step builds the layout a researcher read from Valve's own conversion of `soundscapes_assault` (CS2 pak01, 20 Dec 2026; no Valve file
  content in the repo): a parent `<name>` (`type = "csgo_mega"`, `mixgroup`, `enable_child_events = true`, `set_child_position = false`,
  `soundevent_01 = [children]`) and one child per rule: `<name>.loopN` per playlooping (the wave, volume, pitch, `enable_retrigger = false`),
  `<name>.randN` per playrandom (`enable_retrigger = true`, `retrigger_interval_min/max` = `time`, `pitch_random_min/max` = (pitch − 100) / 100,
  volume = the midpoint with `volume_random_min/max` relative to it, the whole rndwave list; `position random` adds
  `randomize_position_min/max_radius 300` and `position_relative_to_player true`). playsoundscape is followed recursively (volume multiplied,
  position overrides applied, cycles cut and listed). `dsp N` becomes `dsp_preset "reverb_N_*"` + `override_dsp_preset true` when exactly
  one CS2 preset has that number (`tools/data/cs2_dsp_presets.txt`, 26 names from the 20 Dec 2026 install; 10 has two and is not guessed);
  others are dropped and listed. `position N` rules play at the player and are listed TO CHECK with the entity's `positionN` target;
  `soundmixer` has no CS2 equivalent and is listed. The importer's `enablesoundevent` / `soundevent` are left alone (set only when empty).
  Resolver for each `soundevent`: an event already in the addon (one the old step flattened from a `scripts/soundscapes_*` file is replaced),
  a stock CS2 event of that name (left alone; `tools/data/cs2_soundevent_names.txt`, generated by `python tools/soundscape.py --refresh`
  from the install, about 22,000 names, gitignored; researcher count: 188 of 380 CS:GO stock soundscape names have one), the map's own
  soundscape script, CS:GO's `scripts/soundscapes_*` in its VPK, else TO CHECK. Waves are found the way `soundscripts` finds them (shared
  `soundscripts.wave_files`). Unit tested (`tools/tests/test_soundscape.py`); Untested in game: the child bases (`amb.looping.stereo.base`
  for loops, `amb.base` for randoms), the `mixgroup` value (`Ambient`, chosen here, not read from Valve's file) and the dsp mapping are
  this step's choices. Existing ports are not re-run (new builds only). To compare on one port: back up its
  `soundevents/soundevents_addon.vsndevts`, `run_pass.py <addon> <root> soundscapes`, compare the new events with
  `python tools/soundscape.py show <the map's soundscapes_*.txt> <name>`, then listen in game against the backup.
- **Soundscript names** (`soundscripts`, `tools/soundscripts.py`): Source 1 soundscript names (`MetalGrate.ImpactHard`) in any entity keyvalue, or in a
  CS:GO door's noise1/noise2, are silent in CS2. Each becomes a soundevent with the same name (no entity changes), from the map's own
  `maps/<map>_level_sounds.txt` / `scripts/*sound*.txt` first, then CS:GO's `scripts/game_sounds_manifest.txt` files: every wave (rndwave → a list),
  volume, pitch, and a range from the soundlevel (75 dB = 1250 u; SNDLVL_NONE = everywhere). Waves come from the addon, stock CS2 or CS:GO (re-encoded
  to 16-bit PCM, smpl loops cued). Names starting `weapon`, `player`, `radio`, `ui.`, … are left alone (an addon event would replace the stock one
  map-wide) and listed in TO CHECK. Method from cs2-slop-porting.
- **Door sounds** (`doors`): the importer drops func_door / func_door_rotating / func_movelinear `noise1`/`noise2`. They are read from the VMF, made into
  soundevents (addon file, stock CS2 sound, or extracted from CS:GO's VPK), and each door gets a `point_soundevent` per sound (source entity = the door;
  unnamed doors become `port_door_N`) started from OnOpen/OnClose (noise1) and OnFullyOpen/OnFullyClosed (noise2). A func_door / func_door_rotating with no
  move sound (empty or `0`, not Door Silent) gets CS:GO's default, `DoorSound.DefaultMove` / `RotDoorSound.DefaultMove` (`doors/default_move.wav` at volume
  0.2, defined by the `soundscripts` step; Source SDK 2013 `CBaseDoor::Precache`; 8 Nov 2026, from cs2-slop-porting 2026-11-08g). Rerun-safe: outputs are never
  doubled, new `port_door_N` names skip ones in use, and doors an earlier run named `port_door_N` still match their CS:GO door
  (`run_pass.py <addon> <root> soundscripts,doors` adds the defaults to a ported map).
- **Overlays on brush entities** (`ovlquads`, after `overlayfix`; `tools/ovlquad.py`, from cs2-slop-porting, MIT): CS2 static overlays don't project onto
  entity meshes. An overlay that reaches exactly one entity and no world face becomes a translucent quad (`<material>_quad.vmat`, csgo_vertexlitgeneric,
  F_TRANSLUCENT, F_RENDER_BACKFACES) 0.25 u in front of the face, parented to the entity so it moves/breaks with it. World+entity, two entities, slanted
  faces, stock or missing materials stay overlays (TO CHECK). Importer placeholders are left to `overlayfix`.
- **Dropped IO report** (`droppedio`, last stage C step, also a stage D pass; `tools/droppedio.py`, from cs2-slop-porting, MIT): every VMF output
  missing from the finished vmap, grouped by owner, in `maps/<addon>_dropped_io.txt`: LOSS (target still exists), SPECIAL (`!activator` etc.), GONE
  (target not in the map). Outputs our steps moved into the io script or onto replacement entities are listed separately as handled. Report only.
- **env_steam** (`steam`, `tools/steam.py`): doesn't exist in CS2. Each becomes an `info_particle_system` playing `particles/port_steam/<values>.vpcf`, built
  from its keyvalues the way Source 1 drew it: lifetime JetLength/Speed, Speed along the entity's forward axis with ±SpreadSpeed sideways,
  StartSize→EndSize, ±rollspeed spin, fade in/out at renderamt alpha, rendercolor when Emissive (self-illuminated), light grey otherwise. Type 1 (heat
  wave) is a refracting sprite with a generated soft normal map, refract amount -0.007 (CS:GO `sprites/heatwave.vmt`; 0.25 was far too strong). Written as vpcf66 (`tools/vpcf66.py`; the particle editor drops older layouts). InitialState → `start_active`; TurnOn/TurnOff → Start/Stop (Toggle and the value inputs
  are flagged). env_steams the importer dropped are added back from the VMF. Untested in game: check direction and density on the first port that has one.
- **Physics prop pushing** (`physpush`, opt-in, `tools/physpush.py`): every prop_physics(_multiplayer/_override) gets a name and a mass (CS:GO `.phy` mass
  x massScale, 50 if no .phy) and the io script pushes them from player contact: speed into the face x pm/(pm+mass) with pm = 85 (Source's player physics
  mass) per player pushing the same way, min 10 u/s, spin off-centre; contact kept 0.12 s through flicker and while pressed flush; props over 350 (the
  engine's push mass limit) or already moving > 400 u/s are left to the engine; damage from a prop moving < 150 u/s is cancelled only for a player who pushed
  it in the last 0.3 s. Stage C lists maps with physics props in TO CHECK; run it when pushing feels wrong in game. From cs2-slop-porting `push_mass.js` v7 (MIT).
- **env_fire / env_spark** (`fire`, `tools/firefx.py`): CS2's env_fire draws nothing and does no damage. It stays (inputs still resolve) and gets `<name>_fx`
  playing CS2's stock `particles/burning_fx/env_fire_<tiny|small|medium|large>[_smoke]` (floor(firesize/36); generated vpcf66 flames if the staged VPK lacks it)
  and `<name>_hurt`, a 2/s burn trigger_hurt over CS:GO's damage box (±firesize/2, min 16, origin up to firesize; none if damagescale 0). StartFire → Start/Enable,
  plus Kill at health s (+1 s for flames) unless Infinite (CS:GO removes a burnt-out fire); Extinguish s → flames stop after s, hurt at once; Disable → off;
  Kill → Kill. env_spark keeps its sound and gets `<name>_fx` with a generated vpcf66 spark particle (`particles/port_spark/`); StartSpark/StopSpark/SparkOnce/Kill
  mirrored, ToggleSpark flagged. Rerun-safe. From cs2-slop-porting 3.5 (MIT).
- **CS:GO particle names** (`particles`, after `fire`, needs the CS2 VPK; also a stage D pass; `tools/particles.py`): an info_particle_system naming a CS:GO
  particle system (`effect_name dust_embers`, a .pcf name) plays nothing in CS2 (import log: "Failed to find source 2 file for particle system"; build log:
  "FixupResourceName: Illegal path, missing extension"). It gets CS2's particle of the same name (`particles/maps/de_dust/dust_embers.vpcf`; the addon's own
  first); all 20 names our ports used are in csgo/pak01 (187 entities, 151 on mg_antique_course). Names with several or no matches are listed in TO CHECK. From
  cs2-slop-porting 2026-11-08g (MIT), 8 Nov 2026.
- **Trigger repairs** (`tools/repair.py`): `trigmat` sets trigger meshes that store another material (a copied floor brush) to toolstrigger; `toolpaths` repoints
  `tools*.vmat` referenced outside `materials/tools/`; `trigsplit` splits trigger_teleport / trigger_hurt / trigger_multiple spread over several meshes (or one
  mesh of separate pieces) into one entity per piece with the same name, keyvalues and outputs (they don't work in game as Hammer shows them; group them in
  Hammer afterwards if wanted); a loose flat face beside a real volume is dropped.
- **Faces culled under water** (`culled`, VMF needed): the importer culls a face another brush covers and treats an all-water brush as one, so the sea floor
  under it disappears. Each such face of an axis-aligned world box is rebuilt as a box (nodraw except that face, VMF material, axes, scale and shift).
- **Display brushes** (`displaybrush`): never-solid func_brush / func_illusionary with no name, parent, outputs, start-disabled, render or fade settings that sit flush
  in a world surface of the same material become world meshes with Physics Type None, so they bake with the surface around them. Anything that moves or toggles stays.
- **Large faces** (`splitfaces`, `tools/splitfaces.py`): a face is one lightmap chart and a mesh gets one probe/cubemap, so huge lit floors bake blotchy. Lit faces
  over 512x512 are cut on a 512 world grid, kept in one mesh (one mesh per tile showed seams); water, liquids, sky and tool materials never split; displacement,
  rotated and non-convex meshes are listed instead. From cs2-slop-porting 3.5 (MIT).
- **Water probe volume** (`waterprobe`, `tools/waterprobe.py`, after `probes`; stage D runs it after `water`, `probefill`, `probedetail`): a func_water surface
  crossed by two or more probe volumes (none holding all of it) gets a thin volume of its own at a higher priority, since each volume's edge shows as a step in the
  water's reflection and fog. From cs2-slop-porting 3.5 (MIT).
- **Origin duplicates** (`origindup`, report only): world meshes that are the importer's copies of brush entities at their local coordinates (around 0 0 0) are listed
  in TO CHECK; stage D `origindup` deletes them, only when they are in the way (skink52, 2 Nov 2026).
- **Material flags** (`matflags`, `tools/texfix.py`): `$additive` → `csgo_unlitgeneric` `F_BLEND_MODE 4` (`LIT_ADDITIVE = True` keeps lightmapped ones lit with
  `F_TRANSLUCENT` + `F_ADDITIVE_BLEND`, but a black additive material then draws opaque black in Hammer), CS:GO water (`%compilewater` / `$abovewater`)
  → `F_TRANSLUCENT` at opacity 0.55 with back faces (csgo_complex can't refract; the importer left it a solid sheet), `$alpha` → `F_TRANSLUCENT` with
  that opacity, `$selfillum` → `F_SELF_ILLUM` (mask from the texture alpha), `$nocull` → `F_RENDER_BACKFACES` (+
  `F_DONT_FLIP_BACKFACE_NORMALS` on lit shaders), `$ssbump` bump maps rebuilt as real normal maps (`*_ssbn.png`).
- **Static overlays** (`overlays`) → `csgo_static_overlay` with a translucency mask taken from the original alpha.
  Overlays on a material CS2 ships itself are listed apart (TO CHECK "overlays on stock CS2 materials", since 20 Dec 2026; before that
  they were "vmat not in addon"): most of Valve's own decals carry `F_OVERLAY` in their vmat_c (read from the compiled files, not seen in game), so they should draw as they are. Read on 12 older ports: every
  "not converted" decal was stock or already in the addon, except custom ones with no CS:GO source. `assets.py overlay-decals` checks each
  (with `--cs2`) and rebuilds any that are truly missing from CS:GO, new files only.
- **Static overlay geometry** (`overlayfix`, `tools/texfix.py`): the importer's 2x2 placeholder quads are rebuilt from the VMF (texture size x `$decalscale`
  for infodecals, uv extent for info_overlays), laid on the brush face under the decal and the right way up. Hand-edited overlays are skipped. Overlays with
  a projection depth >= 32 are flagged; `overlaydepth` (stage C or D) sets all to 8.
- **Face texture scales** (`facescale`, `tools/texfix.py`): absurd brush-face scales/shifts are restored from the matching VMF side and the stored texture
  coordinates rewritten from the CS:GO texture size. No-op on faces that are already right. A face matches a VMF side when the normals agree
  (near-axis normals snapped) and every corner is within 0.6 u of the side's plane: imported corners can sit ~0.1 u off, which at map coordinates in
  the thousands moved a one-corner plane distance by 1.5-3 u and skipped the face. Matching order, first hit wins: same plane + material inside the
  brush (slivers thinner than 1 u by their corners only; a vmap material missing from the VMF uses the one VMF material with the same file name) →
  a moved copy of a same-size VMF brush (shift corrected, texture lock) → same plane outside the brush → corners up to 2.5 u off (rounded corners,
  centre inside the brush) → a flat face pushed up to 6 u off its side → a displacement's base face (coordinates from the face position projected onto
  the base plane) → absurd scales only: another material's side on the same plane. Unmatched slivers with an absurd scale take their material's usual
  scale. Texture size = the addon's converted colour texture (what Hammer draws), CS:GO VTF as fallback. Faces still absurd are listed with what the VMF
  says for their material.
- **Sky** (`sky`): an env_sky that CS2 doesn't have is rebuilt from the six CS:GO faces into an equirect panorama (HDR skies tone mapped). Sky brushes the
  importer dropped come back as `toolsskybox` boxes: the sun and sky light bake through toolsskybox but not through a moondome (ttt_minecraft's open
  areas under moondome shells baked pitch black), and a moondome would hide a 3D skybox. `MOONDOME_SHELLS = True` in stage_c.py brings back csgo_moondome
  boxes (the panorama is then built even when env_sky is a stock CS2 sky). Stage D `skyshell` switches existing moondome shells to toolsskybox. (CS2's new `toolsskyboxocclude` material may replace moondome shells: untested, see
  [cs2-gotchas](../reference/cs2-gotchas.md#sky-and-world).)
- **Vis: hints fitted to the play space and sky shells out of vis** (`vis` = `visfit.py`; `skyvis` = the older shell-only pass). Playable air is the empty
  space (16-unit voxels; 24 or 32 on very big maps) connected to a spawn or teleport destination, plus sealed rooms holding buttons, doors, triggers, trains
  or weapons. The **walkable band** is playable air up to 160 units above something to stand on. Hints sit on a 256-unit grid: **Low** over the walkable band,
  **Lower** (`hintType` 8, fewer initial clusters) over the rest of the playable air next to geometry (high ceilings, shafts), and one **Lowest** over the
  whole map, so the void, sealed-off rooms and open sky fall to Lowest. Medium only as thin **sight corridors**: long clear sight lines between walkable
  cells that cross two or more unhinted cells get short Medium stretches where most of those lines pass (at most 200 cells, `MAX_CORRIDOR_CELLS`), so
  far views don't pop. Only visible faces, props, weapons, buttons, spawns and teleports count as somewhere to stand or as geometry worth a hint (clips
  still block the flood fill, triggers no longer seed play space), and walkable cells holding props or gameplay entities never fall to Lowest. Planning
  takes about twice as long as before (keimusho 88 → about 200 s). Corridors are off for `all_lower` and `lean`. Low and Lower boxes never overlap, and
  they are merged down to about 100 boxes or fewer. `all_lower` (stage D `visfit_lower`) makes the Low boxes Lower too, for maps whose vis merge stalls.
  Moondome / tools/skybox shells get **Exclude from Vis** (they still render) unless they border playable air that is open once every sky shell is gone. That
  test uses only vis-relevant geometry: Valve's docs say `toolsnodraw` is ignored by vis and its inside/outside test, and clips, triggers and meshes already
  excluded from vis don't count. Big shells are expensive because vis voxelises every vis face at 8 units (mg_mario_party: 19.2M nodes and 103 s, then 3.6M
  nodes and 23 s with its 64 shells excluded).
- **Ropes** (`ropes`, after `beams`; also a stage D pass; the move_rope part needs the .vmf). CS2 has no move_rope / keyframe_rope. Each NextKey segment becomes a
  cable_dynamic (CMapCable with path_node_cable children at world positions), radius = Width / 4, sagging along a parabola with CS:GO's Slack length, scaled
  by how level the rope is. The sag is drawn the way skink52 sagged de_nuketown's cables by hand in Hammer (3 Nov 2026): the cable is a piecewise Bezier
  (`interpolationType` 2; tangent type 3 on the handles in use, 0 on the unused end handles), Hammer's default handle is chord / 3 along the chord, and
  lowering both handles' z by d sags the middle by 3d / 4 (a true parabola; mid sag = 3/8 of the two drops added). With no Slack the default rule is
  `1.2 * sqrt(length) * cos²(angle from level)`, none above 80° unless the span is over 1,500 u: a level 1,370 u span sags 44 u, a level 475 u span 26,
  a 60° one a quarter of that, an 80° one 3% (fitted to skink52's hand values: 32–43 u on the level 1,350 u spans, 14–30 u on the 450–600 u sloped ones). Ropes use rope_braid_1 with grapplinghook_rope_end_01 caps tinted 240 179 94 at free ends; cables (`cable/cable`) use
  `materials/cable/cable.vmat` and no caps. Template: `tools/cable_template.vmap`, from skink52's hand-made keimusho cable. Re-runnable (replaces
  `port_rope_*`). TO CHECK: the sag and end caps. The same step turns CS2 `path_particle_rope` paths (particle cables: no collision, flat lit) into one
  cable_dynamic each through the same nodes, material mapped the same way, the rope's own radius and each node's radius_scale kept, no caps, straight
  paths kept linear; the originals are removed. On an installed map: `python3 ropes.py <vmap in> <vmap out>` (de_nuketown, 6 cables).
  Parented ropes keep their parent (cable_dynamic `parentname`; end caps become parented prop_dynamic), and path_particle_ropes the importer
  made from the .vmf ropes (all nodes on rope origins) are removed and rebuilt from the .vmf, not converted as well (mg_pirates, 10 Nov 2026).
- **env_laser / env_beam** (`beams`). CS2 can't spawn them. Each becomes a never-solid func_brush between its end points: LaserTarget for lasers,
  LightningStart/End for beams, matched case-insensitively. It is drawn as crossed double-sided quads with a self-illuminated laser material in the beam's
  colour. A mutual laser pair is drawn once. A CS:GO beam with no name starts on. TurnOn/TurnOff/Toggle become Enable/Disable/Toggle; StrikeOnce becomes
  Enable plus a Disable after the beam's `life`. Stage C adds no damage: a damaging laser with no trigger_hurt along it is flagged; then run `laserhurt.py`
  (below).
- **Probe coverage** (`probes`). Static `func_breakable` and `func_brush` meshes (not parented to a door, mover, train, rotator or physics object) are lit from light probes, not lightmaps: the **whole mesh** must sit inside an `env_combined_light_probe_volume`, or its lighting is wrong (skink52, 27 Oct 2026). Stage C `probes` lists any that aren't; `stage_d.py … probecover` adds a volume around each uncovered group. The step also lists the lighting checks of `mapsanity.py --light` in TO CHECK (7 Dec 2026, from the cs16 arena maps, where each gave guns dark in sunlit places): a probe volume over 128 voxels an axis (CS2 widens its voxels to fit: split it), a probe origin in the void or inside solid (with "Ignore Unreachable Space" the bake fills from the origin and the volume comes out inside out: move the origin into playable air), `*_moondome` sky faces, and an env_sky with no toolsskybox faces.
- **Probe volume fix** (`probefix`, `tools/probefix.py`, after `waterprobe` and before the `probes` report; stage D runs it after `probecover`, `probefill`, `probedetail`, `waterprobe` and `water`, or on its own). Cuts a volume over CS2's ~128-voxel cap into tiles of at most 120 voxels with the same voxel size, and moves the origin of a flood-filled volume that sits in the void or inside solid into open air (every axis ray hits a front face at least 24 u away; spawns and teleport targets first, then trigger centres, then a grid). The volume makers used to put the origin at the box centre, which lands in rock: mg_kohztec_course's probe-cover volumes and skink52's small boulder volumes had theirs inside the boulders and the rock, and the boulder walls got shadows through solid walls (7 Dec 2026). Volumes already right are left as they are. `--merge` replaces a group of volumes with one tiling (voxel, priority and an `--origin` checked to be open air), for a spot where the automatic pick lands in the wrong pocket of air. After the lighting build, `python -I tools/probebake.py <map .vpk> <map .vmap>` checks the bake itself (volumes whose air probes came out black).
- **Relight** (`lights`, with the VMF staged; since 30 Oct 2026, from cs2-slop-porting `rebuild_lighting.py`, MIT): every imported point/spot light is
  deleted and rebuilt from the VMF (`lighting.relight`, also stage D `relight`): light → light_omni2, light_spot → light_barn (`_cone`/`_inner_cone` →
  size and softness, `pitch` or the `target` entity → direction), real colour with `colormode 0`, `_lightHDR`/`_lightscaleHDR` intensity with our
  CS:GO falloff fit, range from `_zero_percent_distance` / `_distance`, start-dark / switched / styled lights Dynamic, style pattern → `light_style`,
  `SunSpreadAngle` → `angulardiameter`; light_environment kept. Run on a map already hand-lit, it throws those edits away: use `lightbright` instead
  (stage C step or stage D pass), which keeps the imported lights and fixes their values in place (`lighting.fix_brightness`). Don't relight a map whose
  geometry was moved after import (ttt_minecraft's nether / End): it puts the lights back at their .vmf positions. Before 30 Oct 2026 stage C only set the importer's `nan` values to 0 (= legacy 1, a 265 `_light`), so every light
  in a map came out the same strength (ttt_minecraft's 50-200 lights all at 265).
  Since 30 Oct 2026 it also uses `_lightHDR` / `_lightscaleHDR` (what CS2 renders), restores the real colour (`color`, `colormode 0`; the importer
  writes a 6600 K white), sets start-dark lights (spawnflags 1) to `enabled 0`, makes lights that are switched by an output, start dark or have a
  `style` Dynamic (`directlight 2`; a Static light can't be switched), copies the Source 1 style pattern into `light_style` (CS2 flicker unverified),
  and copies light_environment `SunSpreadAngle` to `angulardiameter` when that is 0. From cs2-slop-porting `rebuild_lighting.py` (MIT).
- **Stationary lights** (`lights`). CS:GO lights import as Static, which leaves weapons and players black. The world is voxelised and flood-filled into
  sealed compartments. Each compartment gets at least one light switched to `directlight 3` (Stationary; in the FGD 3 = Stationary and 2 = fully Dynamic),
  smallest rooms first. More lights are added only to cover the rest of a room. Ranges are trimmed so no spot is inside more than 4 stationary lights. A
  compartment open to sky (or, on a map with no sky shell, the outdoor space players are in) gets at least one stationary light too, on top of
  light_environment (skink52's rule, 29 Oct 2026), topped up to 3; and light_environment itself goes from Static to Stationary (`directlight 3`), since
  the importer's Static sun lights nothing that moves (mg_jahoukarail_2015 looked unlit). A sealed room with spawns or teleport destinations but no light gets a new
  stationary light_omni2 (map median brightness, no shadows, since 30 Oct 2026; it used to copy the first light's). (Maps still too dark afterwards: the stage D `daylight` pass, below.)
- **Alpha** (`alpha`). Materials that were $alphatest/$translucent in CS:GO but imported opaque get F_ALPHA_TEST/F_TRANSLUCENT with a mask from the texture alpha.
- **Radar** (`radar`). Rendered from the geometry. Only floors you can stand on are drawn (the space above them has lights, spawns or teleports, or is an
  enclosed non-sky room; tested at the centroid and halfway to each vertex, since one point missed faces with a prop on it and left wedge-shaped holes). Each
  floor is painted with its material: the source png/tga from the addon's content folder (or `<root>/embedded/<addon>/materials`) tiled every 128 units,
  world-aligned; stock CS2 materials, whose textures aren't readable from the workspace, get a colour guessed from the name (`radartex.py`: colour words
  first, then grass/dirt/sand/water/concrete/metal/wood/tile/brick…; dev_NN greys). Darker towards the bottom of the map, glass translucent, walls outlined.
  Water planes never set the extent. `pct` trims that percentile off each edge of the floor extent (default 0.5; 0 keeps everything — jb_sides_cs2 needed it).
  `pct` is a Python argument only: `radar.run(m, c, pct=0, tex=radar.textures_for(c))`; stage C and stage D's `radar` use 0.5. Also Python-only
  (8 Nov 2026, ttt_island): `slopes=True` paints steep ground (0.15 < n.z <= 0.6, cliffs between terrain levels) under the floors, which
  otherwise leaves gaps; `open_water=True` draws water where nothing is under it (open sea). The water line is decided per pixel from the
  height interpolated across each face (it was each face's average). A material whose own image has another name (CS:GO blend materials
  rebuilt as one layer, `blendsandgrass008a.vmat` → `sandfloor009a.png`) is painted with the `TextureColor` its `.vmat` names; a
  `blend<A><B>` name with no image is coloured as A (it was guessed as grass). Output:
  `panorama/images/overheadmaps/<map>_radar_psd.png` + `.vtex` ([lossless](#radar-pictures-lossless)), plus game `resource/overviews/<map>.txt`.
  - Stacked maps (towers, one spawn directly above another): split into vertical sections like Nuke/Vertigo. `"verticalsections"` in the overview txt with
    `"default"` (image `<map>_radar_psd`) and `"lower"` (image `<map>_lower_radar_psd`), each with AltitudeMin/Max; all sections share pos_x/pos_y/scale.
    Done by hand for mg_smee_tower_cs2 (split at z 2560, 17 Oct 2026); `radar.py` itself still makes one image.
- **Missing materials and models** (`assets`). Missing materials are rebuilt from CS:GO's VPK (VMT from `pak01_dir`, VTF decoded from the archive chunk).
  Water materials → `anubis/anubis_water_canal` (skink52's default since 2 Nov 2026; it was `liquids/nuke_water`). **Stock stubs:** stock CS2 materials Valve shipped unported (compiled against the error shader) count as
  missing and are rebuilt from CS:GO over the stock path; the list comes from `maps/<addon>_stub_materials.txt`, which `vmap_refs.py` writes on the PC
  in stage B (it reads each used stock `vmat_c`; best effort). Materials missing everywhere are swapped for the closest stock CS2 material and flagged for checking. Custom decals
  with no CS:GO source are left as they are and flagged instead, as is anything whose closest stock match is not a decal; stickers are never used as
  substitutes. Models referenced but not in the addon or CS2 are listed. (Player models are already skipped in stage B: `post_import_cleanup.py` skips
  `models/player/` and `maps/<addon>_skip_models.txt`, because they drag in the whole t/ct_animations set and hang cs_mdl_import; swap them for a stock CS2
  character, `characters/models/...`.)
- **Material flags** (`matflags`, after `assets`): CS:GO `$additive` → `F_TRANSLUCENT` + `F_ADDITIVE_BLEND` (lightmapped) or `csgo_unlitgeneric`
  `F_BLEND_MODE 4`; water → see-through `F_TRANSLUCENT`; `$alpha` → opacity; `$selfillum` → `F_SELF_ILLUM`; `$nocull` → `F_RENDER_BACKFACES`.
- **The io script** (end of the run): if any step needs it, `maps/scripts/<addon>_io.js` is generated (`gen_script.py` + `push_tail.js`) and a
  `point_script` `<addon>_io_script` is added. Then `maps/<addon>_cleanup_log.txt` is written, with TO CHECK lines for everything that needs a human look.

### From CS2-Porter and Hammer5Tools (23 Nov 2026)

Added in the round tracked in [borrowed-2026-11.md](borrowed-2026-11.md) (per-item evidence in its progress files). Nothing here is in-game verified yet.

- **Texture lights** (`texlights`, opt-in; needs the BSP staged): CS:GO `lights.rad` surfaces lit the map through surface lights the
  compiler put in the BSP (texinfo SURF_LIGHT + the light list); the importer keeps neither. Each material's emission is worked out
  from the BSP (pi x light / area); the addon's csgo_complex vmat gets `F_SELF_ILLUM` with that brightness (log2) and colour, and a
  material that can't glow (stock CS2, water, other shaders) gets `light_rect`s in front of its faces (<= 256). Unit tested and the
  vmat compiled; whether CS2's bake lights the room from the glow as strongly is not in-game verified (mg_jahoukarail_2015's
  devneons/white_neon: brightness 3.77). `python texlights.py <map.bsp>` reports. From CS2-Porter texlights.py (MIT).
- **Light calibration** (`lightcal` report / `lightcal_apply`, opt-in; needs the BSP): every light at the place of a compiled CS:GO light
  gets the brightness that gives the surfaces round it (64 line traces through the BSP tree) the light the compiled falloff gave.
  Same value as relight for quadratic lights; differs for linear / `_fifty_percent_distance` ones, which relight matches at 128 u with
  a falloff vrad doesn't use (fifty-percent lights: relight's fit is far brighter than vrad's falloff, x0.04-x0.10 on mg_antique_course and ttt_cg_skyscraper_2017; stage C says so in TO CHECK). The report also compares with what relight gives, says when a vmap was never relit, and checks the model against the compiled HDR/LDR lightmap under each light (`lightmap_check`: 1.14 on antique, 5.34 on skyscraper, where other light fills those rooms). Apply only where that check is near 1, and look in game first. From CS2-Porter lighting.py (MIT).
- **Fully-bright maps** (`fullbright`, opt-in; stage C `lights` only reports): a BSP with no lightmaps (or all black) was drawn fully bright;
  world vmats in the addon go `csgo_unlitgeneric`, a shadowless stationary sun straight down and probe volumes light players and
  weapons. Unit tested only. From CS2-Porter (MIT).
- **Colour correction** (`colorcorrect`, opt-in): each CS:GO `color_correction` (dropped by the importer) -> a `.vpost` with a
  `CColorLookupColorCorrectionLayer` holding its `.raw` table inline (compiled: the baked table matches within 1/255), global ones
  in front of the master volume's own vpost (or a new master volume), ones with a falloff in a box volume; named / start-disabled
  ones are written and left for the mapper. `postfx.py <file.raw>` prints the vpost. From CS2-Porter postfx.py (MIT), LUT route ours.
- **Prop shadows** (`propshadows`, opt-in in stage C and stage D until skink52 has looked at one map in game): Valve's importer writes
  prop_static `disableshadows` 1 (No Shadows) as 2 (Only Realtime Shadows), so those props cast sun shadows they never had in CS:GO
  (confirmed offline from our VMF / vmap pairs, 19 Dec 2026: ba_jail_keimusho 1406 at 1 in the VMF, 1515 at 2 and none at 1 in the vmap;
  mg_damons_headshot 9 and 9). Each VMF prop_static is matched to the vmap's by model and origin (1 u); where the VMF says 1 and the vmap 2
  the vmap gets 1. Props with no key in the VMF are left alone; other mismatches, unmatched props and ambiguous spots are reported in TO CHECK.
  `propshadows.py <map.vmap> [--vmf] [--dry-run]` runs it standalone (mapbackup first). Unit tested; the remap itself confirmed offline from our
  VMF/vmap pairs; the visual effect is not In-game verified. For new builds it joins the default step list once one map has been looked at.
  Idea from Ebrehe's shadowfix.py (MIT), which flips every 2; ours changes only props the VMF marks No Shadows.
- **Underwater fog colour** (`underwaterfog`, stage D after `water`): each underwater post_processing_volume gets a copy of the
  filmic underwater vpost tinted to the `$fogcolor` of the CS:GO water material it sits under (one vpost per colour).
- `facescale` (stage C step): also faces with no single VMF mapping that still have the importer's 8192-wide scale (material
  missing at import) get scale and shift for the addon texture size, coordinates unchanged (pokemon: 154 faces the VMF route missed).
- `assets` (stage C step): materials the map didn't pack are also read from vbsp's full copies in the pakfile
  (`materials/maps/<map>/x_<x>_<y>_<z>.vmt`, `x_wvt_patch.vmt`) after CS:GO's VPK. From CS2-Porter bsp.py (MIT).
- **Blend displacements** (`blendpaint`, stage D; `disprestore.py` now paints what it restores): Restored displacements keep their blend paint (the BSP's vertex alphas as VertexPaintBlendParams). `blendpaint.py <vmap in> <vmf> <vmap out> [--content <addon root>]` paints maps restored before 23 Nov 2026 (plain meshes matched to the VMF's displaced grid; subdivision meshes only where the importer left no paint; existing paint kept unless --force) and lists blend materials whose vmat has a single layer, where paint can't show. From CS2-Porter blend.py (MIT).
- **Thin triggers and sunk spawns** (`thintrig`, `spawnlift`: stage C reports; `thintrigfix`, `spawnliftfix`: stage D fixes): `thintrig` lists boost and gravity triggers at most 4 u high (CS2-Porter reports CS2 can miss touches on them; not seen in our ports). Stage D `thintrigfix` raises their top face to 6 u: only for a map where a boost was seen not to fire (14 Nov 2026 rule). `spawnlift` lists spawns on or up to 8 u in the floor (CS2 may refuse them: "all teams are full"); stage D `spawnliftfix` puts each 2 u above the floor when a player fits. Ideas from CS2-Porter vmf.py (MIT).
- **Names read as numbers** (`numnames`, runs with `io`): Before the diff, names the importer read as numbers (`000` -> `0`, `1.01` -> `1.010000`; target, parentname and output targets too) get the VMF text back (`numnames`, `tools/repair.py`; mg_antique_course's train path and its `000` sound). A converted name that could come from two VMF names is listed, not guessed. From CS2-Porter (MIT).
- **Smoke, dust and trails** (`smoke`, `tools/smokestack.py`): env_smokestack, env_smoketrail, env_spritetrail, func_dustmotes / func_dustcloud, env_embers and func_smokevolume draw nothing in CS2 (the importer drops func_dustmotes). Each becomes an info_particle_system playing a generated `particles/port_smoke/<kind>_<hash>.vpcf` built from its keyvalues (rate, speed, spread, sizes, colour, lifetime; dust in its brush box) with a generated soft puff; brush ones come back from the VMF. TurnOn/TurnOff -> Start/Stop. Formulas from CS2-Porter (MIT). Not yet seen in game (mg_antique_course, mg_pirates).
- **3D skybox room from the BSP** (`skysplit.py --bsp`): `--bsp <map.bsp>` takes the room from the compiled CS:GO map instead (the sky_camera's BSP area and the areas its area portals reach; walls shared with the play space are copied into both maps; refused when a spawn is in the room); `--room <vmap> <bsp>` shows what each method would move. Same result as the auto box on the four maps compared (23 Nov 2026). From CS2-Porter sky3d.py (MIT).
- **Momentum Mod triggers** (`momentum`, `tools/momentum.py`, for bhop / surf maps made for Momentum Mod): trigger_momentum_teleport (kept as trigger_teleport when it stops the player and sets the view, else script MomTele_<n> keeping speed or angles), _speedthreshold (OnThreshold -> OnUser1, fired by the script when the speed passes the limit), _slide (no ground friction, slopes pull) and _push (velocity set / added once on start or end touch, or a variable push) -> trigger_multiple + io script. Semantics from CS2-Porter (MIT). Simulated only.
- **Batch asset compile**: `rcompile.py asset` takes globs and `--list`; two or more inputs go to resourcecompiler as one `-filelist` run (from Hammer5Tools, MIT). The run's summary covers the whole batch: recompile a failed asset alone to read its errors.
- **Radar from the nav mesh (option).** `tools/navradar.py <map.vpk> <out.png> --overview <out.txt>` draws the radar from the compiled map's nav mesh instead of its floors: only where a player can walk, framed tightly on it (same pos/scale rules as `radar`, so the png and overview drop in). Better when the map has big unreachable scenery (mg_trenchwarfare); worse when rooms have no nav (teleport-only rooms, mg_nanite_temple's vaults) and useless on a port compiled with an empty nav. Not a stage step: run by hand after a compile and copy the png/txt into the addon. Unit tested.
- **Two-layer blend materials** (`assets`): a missing blend material (CS:GO `WorldVertexTransition` with `$basetexture2`) is rebuilt as Valve's importer writes one: two-layer `csgo_lightmappedgeneric` (`F_LAYERS 1`, `TextureLayer1/2Color`, normals from `$bumpmap`/`$bumpmap2` with the importer's `legacy_source1_inverted_normal` sidecar, `$ssbump` rebuilt, `TextureBlendModulation` + `F_FANCY_BLENDING` with `$blendmodulatetexture`), so blend paint shows. Ports made before 24 Nov 2026 got one-layer blends: stage D `blendupgrade` (opt-in, before `blendpaint`) rewrites those (only vmats with our "Rebuilt from CS:GO" header), or `python assets.py upgrade-blends <vmap> <content> <out>` to review first. `$detail` is not carried over yet. One vmat compiled; not seen in Hammer.
- **point_spotlight / beam_spotlight** (`spotbeam`, stage C after `beams`, needs the VMF; stage D pass falls back to the kept entities): the importer drops point_spotlight and keeps beam_spotlight, which draws nothing in CS2. Both become never-solid additive func_brush cones along the lamp's forward axis, cut at the first wall. A rotating beam_spotlight gets a func_rotating `<name>_rot` (its maxspeed and axis flags) the beam is SetParent to at spawn; Start/Stop/Reverse go to it, LightOn/LightOff to Enable/Disable. The dynamic light a beam_spotlight cast is not rebuilt (TO CHECK). mg_crash_bandicoot_course: 64 beams (rotating path unit tested only).
- **CS:GO entity behaviour** (`compat`, stage C default after `lights`; stage D `compat` or one of its passes): `tools/csgocompat.py` — switched lights get Enable / Disable / SetStyle and stay server-side, trigger_teleport landmark keys under CS2's names, StopSound before Kill / Volume 0 of ambient sounds, DefaultAnim → looping IdleAnim, func_clip_vphysics trigger faces solid, player-clip brush entities → func_clip_interaction_layer, AddOutput keyvalues CS2 rejects on named targets → SetHealth / Alpha / Color / SetColor and `OnX t:i:p:d:n` added outputs → the `>` form, Wake for sleeping physics objects in physics triggers that get switched on, shared parent names → the entity CS:GO parented to (first in the VMF). `physboxmass` (func_physbox SetMass to CS:GO's mass from a logic_auto: CS2 computes its own, far lighter) is a stage C default step of its own, so new builds get it; it is left out of `compat` and is not to be run on legacy ports (skink52, 25 Nov 2026). `debugwatch` only by name (in-game console tools, `tools/debug_watch.js`; remove before publishing). Rerun-safe; logs in the cleanup log.
- **Scrolling materials** (`matscroll`, stage C default after `matflags`; stage D): a Source 1 TextureScroll on `$basetexturetransform` becomes a csgo_unlitgeneric material with a DynamicParams `g_vTexCoordOffset` that moves with time (only the unlit shader scrolled in cs2-slop-porting's test, so it is no longer lit by the map). See-through ones get `F_BLEND_MODE` 1 / 2, since that shader ignores `F_TRANSLUCENT` / `F_ALPHA_TEST`. Materials of the 3D skybox and prefab vmaps count too (ttt_terrortrain's moving ground).
- **Surface values** (`pbr`, stage C default after `matscroll`; stage D; `tools/pbrmatch.py`, since 13 Dec 2026): materials rebuilt from CS:GO came out with CS2's default roughness 0.5, metalness 0 and a flat normal map, a satin sheen on every surface, with CS:GO's own shine and bump maps lost. Each such material (world and model, any vmat whose roughness is a default) now gets:
  roughness from the closest CS2 stock material (same texture / material name, else the median of CS2's materials with the same `$surfaceprop` family: concrete, plaster, wood, dirt 0.96, brick 0.91, rock 0.82, metal 0.59, tile and plastic 0.53, glass 0.35), else Valve's importer value 0.96;
  CS:GO shine on top: `$envmap` strength (`$envmaptint` brightness) maps 0..1 to roughness 0.96..0.30, a `$phong` exponent to its GGX equivalent, and a CS:GO mask (`$envmapmask`, inverted `$basealphaenvmapmask`, `$normalmapalphaenvmapmask`) becomes a per-texel `<name>_pbrrough.png`;
  the CS:GO `$bumpmap` as `TextureNormal` (`$ssbump` rebuilt);
  metalness only from a same-name CS2 material, since only 11% of CS2's metal-family materials are metallic and a metallic surface has no diffuse colour (it bakes and bounces darker). Values only are copied, never CS2's textures. Two-layer blend materials get each layer's roughness from its own surface property (`$surfaceprop` / `$surfaceprop2`). Each changed vmat starts with a `// pbr:` line saying where its values came from.
  The same step also puts back two things most ported vmats lose (both found in about 90% / 56% of the materials of seven ports, 13 Dec 2026), each only where it is missing so a rerun changes nothing (`// pbr+:` line):
  the **surface property**: CS:GO `$surfaceprop` as `SystemAttributes` / `PhysicsSurfaceProperties`, CS2's spelling of the same name (164 names, read from `surfaceproperties/surfaceproperties.vsurf_c` into the index), else the family's CS2 property. Without it a ported metal floor or crate had default footsteps, bullet impacts and bullet penetration (the vsurf sets penetration distance and damage per property), on every shader including unlit ones;
  the **detail texture**: CS:GO `$detail` with the default mod2x blend as `F_DETAIL_TEXTURE 1`, `TextureDetail`, `g_vDetailTexCoordScale` from `$detailscale`, `g_flDetailBlendFactor`, the way Valve's importer writes it (other `$detailblendmode`s are listed in the log and left out).
  It also repairs two things older converters left: a `TextureNormal` that is not a normal map (decals and props pointed at their `_mask` / colour texture: a normal map averages near (128, 128, 255)) gets the CS:GO `$bumpmap` or the flat default, and a `$bumpmap` that fails the same test is not restored; a surface property CS2 doesn't know (raw CS:GO `stone` / `iron`, a map's own `Mwood` / `Mrock`) is renamed to CS2's (`rock`, `metal`, `Wood`). Copied roughness never goes below 0.2 (CS2's water family is 0.03).
  **Older ports** (no working root left): `python tools/pbrmatch.py port <addon> --bsp <CS:GO bsp> [--apply]` reads the CS:GO materials from the BSP's pakfile, CS:GO's VPK and the loose files in CS2's `csgo` folder, backs up every file it replaces in `<root>/backups/pbr_ports/<addon>`, and runs a self-check (values in range, restored normal maps that look like normal maps, surface properties CS2 knows, textures that exist). Then a `lighting` build (world collision holds the surface properties). Run on every port 13 Dec 2026: [pbr-rollout-2026-12.md](pbr-rollout-2026-12.md).
  The stock index (`<root>/vpk/cs2_pbr_index.json`, 5,146 materials) is read from CS2's VPK: roughness is the blue channel of the normal texture (`g_tNormal`, `g_tLayer1NormalRoughness`), metalness `g_flMetalness` / green of `g_tMetalness` / alpha of `g_tColor` with `F_METALNESS_TEXTURE`; checked against Source 2 Viewer's decompiled channels on 879 textures. The step builds it itself (about 2 minutes, with Source2Viewer-CLI) when it is missing or older than CS2's `pak01_dir.vpk`, so a fresh PC or a CS2 update needs nothing done by hand; with no Source2Viewer-CLI it leaves the materials as they were and says so in a TO CHECK line.
- **Floating spawns** (`spawndropfix`, stage C default, so new builds only; legacy ports: never, skink52 25 Nov 2026; `spawnlift` alone only reports): spawns 16-48 u over the floor are put 2 u over it (CS2 spawned a player ~35 u up into a low roof on ba_jail_os_gulag_d); spawns over a prop are left.
- **BSPSource scale rounding** (`facescale`): a decompiled VMF writes scales to 4 decimals (1/32 → 0.0313), which drifts textures far from the origin; such scales are put back to the 1/256 multiple before faces are matched, so matched faces get the exact mapping.
- **Stock models for CS:GO characters** (`stockmodels`, stage D opt-in, after `merge`): props showing CS:GO's chicken, hostage or tm_/ctm_ agent models point at CS2's own; an agent CS2 dropped gets the closest one, else tm_phoenix / ctm_sas (TO CHECK). Custom player models are left alone.
- **Failed models in the cleanup report**: each now carries cs_mdl_import's or resourcecompiler's own last error line; WHY MISSING covers compile failures too.
- **BSP staging**: `pclocal.py root <addon> [<root>] [<map.bsp>]` (autoport passes the map's BSP) copies the BSP to `<root>/source1/maps/<addon>.bsp` for `texlights`, `lightcal` and `fullbright`.

## Stage D: command-line build (`build_maps.ps1`)
- **Partial builds** (skink52's Hammer arguments, 2 Nov 2026): a queue line `entities <addon> [map]` recompiles only the entities
  (`-entities -rebake_surfacegraph -bakelighting -lightmapMaxResolution 2048 -lightmapVRadQuality 2`, no world, vis or nav: ttt_island17 in under a
  minute instead of 10–15); `lighting <addon> [map]` uses `-world` the same way, for textures or materials changed with no brush moved. Both start
  from the map's current .vpk, which the script copies back into the outroot, and fall back to a full build when there is none. A full build is still
  needed for anything moved and for the first build. autoport: `review redo <addon> build --mode entities|lighting`.
  An entity build also rebuilds brush-entity models, changed face materials included; world meshes, their physics and light stay as they were
  (VPK before and after compared, mg_kohztec_course, 30 Nov 2026: entity lumps and 8 entity models changed, nothing under world).
  Hammer's own entity-only line (4 Nov 2026; the script runs it with `-threads <cores - 2>` and without `-html`): `resourcecompiler.exe -threads 5 -fshallow -maxtextureres 256 -quiet -html
  -unbufferedio -i "<content vmap, forward slashes>" -noassert -entities -rebake_surfacegraph -bakelighting -lightmapMaxResolution 2048
  -lightmapVRadQuality 2 -breakpad -nop4 -outroot %LOCALAPPDATA%\Temp\valve\hammermapbuild\game`. `-html` (Hammer's build report) can be
  dropped from any of the build lines (the script does: it HTML-escapes the console log); everything else stays.
- `run_build.bat` runs `build_maps.ps1` on `build_queue.txt` (one addon per line, optionally `addon mapname`). `build_maps.ps1 mg_a mg_b` builds just those maps. For assets only from the command line, pass the line as one quoted argument: `run_build.bat "assets mg_x"`.
- **Assets first.** The command-line map build does not compile materials or textures; Hammer normally compiles them when it loads a map. So anything Claude added outside Hammer (laser materials, alpha masks, radar) would be missing, and missing materials are fatal for those meshes. For each addon the script first runs `resourcecompiler -r -i <content addon>/<dir>/*.<ext>` for materials `*.vmat`, models `*.vmdl`, panorama `*.vtex` (radar) and `*.xml`/`*.css` (custom HUDs), soundevents, sounds `*.wav`/`*.mp3` and `maps/scripts/*.js`, logging to `logs\<addon>_assets.log`. Only out-of-date files are recompiled. If a content .vmat that a map vmap (or a model) uses still has no compiled `_c` in `game\`, that map is skipped and the materials are listed; uncompiled leftovers nothing uses are only listed as a note. A queue line `assets <addon>` compiles the assets only, with no map build.
- The pre-pass compiles `maps/scripts/*.js` and `panorama/*.vtex` only. Scripts in the older `scripts/` layout and Panorama `layout/custom_game/*.xml` /
  `styles/custom_game/*.css` (original addons) need `resourcecompiler -f -i <file>` by hand.
- Then it runs `game\bin\win64\resourcecompiler.exe` with Hammer's full-build arguments, except that every thread count (`-threads`, `-sareverb_threads`, `-sacustomdata_threads`) is the PC's logical cores - 2 (10 on skink52's 12-thread PC; Hammer uses 5/6) and the duplicate `-sareverb_threads` is dropped. Addons listed in `$NoVis` at the top of the script build without `-vis` (ba_jail_keimusho: its vis hid player bodies; see cs2-gotchas). ba_jail_keimusho final: 49 min at 10 threads vs 70.6 min at 5. Hammer's line: `-threads 5 -fshallow -maxtextureres 256 -quiet -unbufferedio -i <content vmap, forward slashes> -noassert -world -rebake_surfacegraph -bakelighting -lightmapMaxResolution 1024 -lightmapVRadQuality 1 -phys -vis -nav -sareverb -sareverb_threads 6 -sapaths -sareverb_threads 6 -sacustomdata -sacustomdata_threads 6 -breakpad -nop4 -outroot %LOCALAPPDATA%\Temp\valve\hammermapbuild\game`.
- **Outroot step** (what Hammer does after a build): the compiler writes `<outroot>\csgo_addons\<addon>\maps\<map>.vpk`. The script waits for the compiler to exit, then copies that vpk to `game\csgo_addons\<addon>\maps\`, checks the size matches, and deletes the temp copy. Only then does the next map start. A stale vpk left in the outroot is deleted before each compile so it can never be copied by mistake. If the game file is locked (that map loaded in CS2 or Hammer) it retries, then reports the map as failed with the vpk still in the outroot.
- Maps are built one at a time on purpose. Separate outroots per map would avoid the vpk clash, but the light bake uses the GPU and every build writes shared compiled assets into `game\`, so parallel builds are no faster and risk VRAM or file-lock failures.
- **CS2 open during a build** (tested 7 Nov 2026: ba_jail_keimusho final build with CS2 open in a normal game): it works if CS2 is started **before**
  the build and kept open until the build ends. The compiler then uses the running game, and quitting CS2 mid-build kills the compiler. Normal CS2
  doesn't mount `csgo_addons`, so the built .vpk copied into `game\` with CS2 open. Don't launch CS2 mid-build, and don't have the map being built
  loaded. The script prints this reminder when CS2 is running (it no longer waits for CS2 to close), and waits for any other resourcecompiler to finish.
- **A click in the build's console window pauses the build** (8 Nov 2026, keimusho): Windows QuickEdit puts the window in selection mode (title starts
  with "Select"), the compiler blocks on its next print and sits at 0% CPU, while the screen still shows the last line (it looked stuck on
  "Compute block 1/4 on GPU" though vrad3 had finished). Press Esc or right-click in the window to resume.
- Logs: `logs\<addon>_build.log`, plus one line per map in `logs\stage_d_done.txt` (OK / FAILED, minutes, exit code).
- Claude writes `build_queue.txt` at the end of stage C (or after follow-up passes) and tells you to run `run_build.bat`. When you say it's finished, Claude reads `logs\` and fixes any compile errors.

## Loading-screen credit
CS2 reads the loading-screen text from `game\csgo_addons\<addon>\maps\<map>.txt` (the same file Hammer5Tools' Loading Editor writes): first line `COMMUNITYMAPCREDITS:`, then the text, e.g. `Original map by <author>` / `CS:GO port by <porter>` (when the map credits one) / `Ported to CS2 by skink52`. No map rebuild needed.

## Loading-screen background images
This is the canonical naming rule; [hud.md](../creation/hud.md#loading-screens) and the gotchas link here.

- **What CS2 loads:** the compiled `panorama/images/map_icons/screenshots/1080p/<map>_png.vtex_c`, then `<map>_1_png`, `<map>_2_png` … (up to `_9`), as a
  slideshow, 4 s each. Ship at least two: with one picture Space Racer and Hellmatch saw none of their art. Single-picture ports (ba_jail_skylight,
  jb_water_prison_cs2) should get a second one.
- **Way 1, what the ports use** (Hammer5Tools' Loading Editor layout): `content\csgo_addons\<addon>\panorama\images\map_icons\screenshots\{1080p,720p,360p}\<map>_png.png`
  + `<map>_png.vtex` (height 1080/720/360, same vtex as a radar but `linear` colour space, max dimension 2048), more images as `<map>_1_png`, `<map>_2_png`…
  Compile them with `run_build.bat "assets <addon>"` (the panorama pass is recursive).
- **Way 2, what the original addons use:** a plain `screenshots/1080p/<map>.png`, `<map>_1.png` … with no `.vtex`, referenced from a never-shown rule in the
  HUD stylesheet; the resource compiler turns `<map>.png` into the same `<map>_png.vtex_c` (Space Racer TESTING C6). Needs a `custom_hud_layout`.
- Not recorded per port: which ports' slides have been seen in game. Note it in `ports/<addon>/README.md` when the mapper confirms one.
- Pictures: Steam's image CDN is blocked from Claude's workspace, so Workshop images have to be saved on the PC first (the mapper drops them in a linked
  folder); the 637x358 thumbnails Steam shows on the item page are upscaled, the full-size originals look better. Safe area and crop: [hud.md](../creation/hud.md#loading-screens).

## Radar pictures: lossless
Rule of skink52 for every map here, ports and originals (24 Dec 2026): a radar never loses quality between the picture and the game.

- **How:** `<map>_radar_psd.png` + `<map>_radar_psd.vtex` from [`tools/radarvtex.py`](../../tools/radarvtex.py) (`save()`, or `text()` for a picture you wrote yourself):
  output format `BGRA8888`, sRGB in and out, empty `m_algorithm` (one mip), `m_bNoLod` 1, `m_nOutputMaxDimension` = the picture's longer side.
  Valve does the same: 19 of the game's 23 `*_radar_psd` pictures (de_dust2, de_mirage, de_nuke ...) are BGRA8888, 1024 px, one mip, no LOD; cs_italy and ar_shoots are DXT5.
- **Measured** on made-up pictures with noise and alpha, compiled and decoded again (Compiled, not looked at in CS2):

  | Source and settings | Result |
  |---|---|
  | `.png` or `.tga`, `BGRA8888` or `RGBA8888`, 1023, 1024, 2048 or 3000 px | identical, alpha and the colour under alpha 0 included |
  | `BC7` (what we wrote until 24 Dec 2026), `DXT5` | lossy: on our own maps 1 to 99 % of the pixels changed, single ones by up to 192 of 255 |
  | `m_nOutputMaxDimension` below the picture | shrunk to that size, no warning |
  | `.psd` as the source | half of the values one step too high |
  | a picture that only the HUD css names, no `.vtex` | the compiler decides: DXT5, or a PNG that is loaded as DXT5 |
  | `m_colorSpace` linear | every pixel wrong |

- **Mips and the texture quality setting:** with one mip there is no smaller version to fall back on, and `m_bNoLod` 1 sets the no-LOD flag in the compiled file.
  The compiler's `-maxtextureres 256` of our map builds does not touch a radar.
- **What it costs:** in video memory 4 MB for 1024 px (BC7: 1 MB) and 16 MB for 2048 px (BC7: 4 MB), once per map. On disk the file is LZ4 packed; a flat radar stays far
  smaller, and only noise comes near the full size.
- **The HUD css must name the `.vtex`**, `file://{images}/overheadmaps/<map>_radar_psd.vtex` (`panorama.Hud.preload()` does). Naming a `.psd` makes the compiler write its own
  DXT5 file over the lossless one, because both have the same compiled name.
- **What lossless cannot do:** the radar on the screen is still scaled from the picture (1024 px to about 487 at 1080p, [hud.md](../creation/hud.md#radar-minimap)).
- **Checks:** `python tools/radarvtex.py <content addon>` (exit 1 on a problem), `tools/release.py` before an upload (`radar_lossy`, exit 1), `python ci/check_repo.py radar`
  for the tools in this repo. `python tools/radarfix.py` lists the installed addons that are not lossless; `--apply --backup <folder>` corrects them and compares every
  pixel afterwards. A Workshop item changes only with its next upload.

## Follow-up passes (after stage C, or on a map you've already edited in Hammer)

All of these keep your Hammer edits and append to the cleanup log. Exact usage lines: [tools/README.md](../../tools/README.md).

- `stage_d.py <addon> <root> pass[,pass...]`: passes `beams, lights, lightcover, visfit_detail, relight, lightbright, droppedio, ovlquads, alpha, radar, daylight, skyvis, visfit, visfit_lower, visfit_lean, gravity,
  roundend, weaponmodels, playercolor, envglobal, equipitems, rendermode, particles, overlayfix, overlaydepth, facescale, matflags, probes, probecover, probefix, steam, soundscapes, soundscripts, physpush, gameui, physlaunch, renderamt, ventlight, doorsolid, doorhinge, doorparent, iofix, tesla, overlays, probefill, probedetail, skyshell, water, watersplit, fire, splitfaces, waterprobe, culled, displaybrush, trigmat, toolpaths, trigsplit, nullparams, origindup, ropes, underwaterfog, colorcorrect, texlights, lightcal, lightcal_apply, fullbright, blendpaint, numnames, thintrigfix, spawnliftfix, smoke, momentum, blendupgrade, spotbeam, stockmodels, compat, matscroll, spawndropfix, pbr, arenashell, propshadows, navseed` (`navseed`: opt-in, `point_nav_walkable` seeds under the spawn clusters, see `tools/navseed.py`; never a stage C step. An unknown pass name exits 2 before anything runs or is written; `run_pass.py` and `run_c.py` do the same for stage C step keys. `physpush`, `gameui` and `physlaunch` add their section to the existing `<addon>_io.js`). Stage C's `vis` step is called `visfit` here. sky, sounds, doors, assets, equip etc. aren't stage D passes: use `run_pass.py`.
  - `arenashell` (opt-in, before `visfit`): for arena maps built as nodraw-hulled boxes whose `toolsskybox` faces the importer dropped, a
    `toolsskybox_occluder` box round each arena so it closes for vis and shows the sky (mg_damons_headshot).
  - `visfit` replaces the map's vis hints with ones fitted to the play space and takes unneeded sky shells out of vis. `visfit_lower` does the same with
    Lower instead of Low everywhere (for a map whose vis merge stalls).
  - **Daylight** (`daylight`, stage D only; for indoor maps that are still dark after stage C): adds a stationary light_environment using the map's env_sky
    and picks the sun angle that reaches the most floor. Every ceiling / roof mesh between the playable floors and the sky gets "Disable Shadows" so sun and
    sky light reach inside; walls still cast shadows. If the map has no light probe volumes it adds env_combined_light_probe_volumes over the playable space;
    without them players and weapons get no indirect light. It also raises post_processing_volume maxexposure to 2.
- `run_pass.py <addon> <root> step[,step]`: any stage C step (stage C key names) on the current vmap, e.g. `alpha,assets` once the CS2 VPK is available, or `sky`.
- `run_c.py <addon> <root> [steps]`: stage C when CS2's `pak01_dir.vpk` isn't staged. Its default list leaves out `alpha`, `assets`, `doors`, `overlayfix`,
  `facescale`, `matflags` and `probes`; run those with `run_pass.py` later.
- `laserhurt.py <vmap in> <csgo vmf> <vmap out>` (after stage C): a `trigger_hurt` box along every CS:GO env_laser (or env_beam, since 20 Dec 2026) that did damage and has no trigger_hurt
  yet — skink52's rule from 24 Oct 2026 is that damaging lasers are recreated even where the original relied on the laser itself. Same start state as the
  beam; Enable/Disable/Toggle sent to the beam are copied to `<laser>_hurt`. `--dry-run` in place of `<vmap out>` reports what it would add. Rerun-safe; a hurt an earlier run added is read as its thin beam box, not its bounding box, so a crossing or
  neighbouring laser inside that box still gets its own hurt (20 Dec 2026).
  Ports whose decompiled VMF is gone: `bsp2vmf_lite.py <map.bsp> <out.vmf> --entities-only` writes one from the BSP's entity lump
  (also enough for stage D `spotbeam` and `smoke`; `stage_d.py ... --dry-run` reports a pass without writing).
- `glowfix.py <vmap in> <vmap out> <addon content root>` converts parented env_particle_glows to following glow particles (see cs2-gotchas). Run it on any
  map that has them; weapon-parented ones also need the glow follow section in `<addon>_io.js` (template: `ports/mg_metal_course_level_2/scripts`).
- `gameui` (stage D): game_ui → script. Activate/Deactivate outputs become `RunScriptInput GameUIOn_<name>` / `GameUIOff_<name>` on the io script; while a
  player holds it the script polls their keys every tick and fires the game_ui's own outputs (Pressed/Unpressed*, XAxis/YAxis/AttackAxis/Attack2Axis,
  PlayerOn/PlayerOff) with the original targets and delays. Freeze Player, +Use / Jump deactivate are kept; Hide Weapon and FieldOfView aren't (TO CHECK).
  The game_ui entities are removed. mg_pirates (22 cannons and boats, 29 Oct 2026).
- `renderamt` (stage D; stage C step after `dead`): renderamt 255 wherever rendermode is Normal. CS:GO ignored renderamt then; CS2 applies it, so
  props came out see-through (ttt_cg_skyscraper_2017's office chairs at 180).
- `water` (stage D): CS2 only treats water as water (swimming, splashes) inside a **func_water**. Water meshes (material name contains "water", not
  "waterfall") in the world or a func_water_analog are grouped by contact and each group becomes one func_water. Groups deeper than 64 u get an underwater
  post_processing_volume (`lighting/postprocessing/postprocess_filmic_underwater.vpost`, copied from ba_jail_seaside; master 0, exposure 0–0.3, fade 0.1,
  spawnflags 4097, toolsnodraw) from 16 u under the bottom to **80 u below the surface** (the volume tests the player's feet). A master
  post_processing_volume (`filmic_default.vpost`, master 1) is added if the map has none. Left as they are: water already in a func_water, and world water with an
  instant-kill trigger_hurt (100+ damage, always on, no filter or name) over 90 % of its surface. Autoport runs the step when `watervol.candidates` finds any.
  The compiler prints `ExtrudeReplaceHull failed` / `Failed to create physics hulls` for most func_water meshes over about 500 u; **ignore it**:
  water with that warning works in game (jb_sides_cs2, ba_jail_lightsout, ba_jail_skylight; skink52, 14 Nov 2026). The opt-in pass `watersplit`
  (`watervol.split_volumes`, not part of `water`) cuts func_water meshes over 384 u into closed pieces, which silences it; use it only for water
  shown in game to have no volume ([cs2-gotchas](../reference/cs2-gotchas.md)).
  Water at least 48 u deep also gets a sparse grid of dim, unshadowed light_omni2 (map median brightness clamped to 60–250 lumens, range 512,
  ≤16 per volume, none where an existing light already reaches): Source 1 water was lit by the lightmap, CS2 water needs lights. Heuristic,
  listed in TO CHECK. From cs2-slop-porting `rebuild_lighting.py` (MIT).
- `doorsolid` (stage D) (**unproven, don't use**: the brushes stayed invisible on ttt_minecraft, reverted 30 Oct 2026; see the tool index): func_door / func_door_rotating flagged "Non-solid to Player" (spawnflags 4) are solid in CS2. The door's meshes move to a
  never-solid func_brush `<door>_vis` parented to the door, the door keeps a 2-unit nodraw cube on its hinge, so it looks and moves the same but
  blocks nothing, as in CS:GO (ttt_minecraft's hut doors: the open panel left 32 units, too narrow to pass). Double doors sharing a name are split
  (`<name>_2`, outputs copied).
- `ventlight` (stage D): crawl-space vents capped by func_breakable grates (thin, ≤160 u, not glass) bake pitch black in CS2. Each duct behind a cover
  (opening no wider than the cover, ≥48 u deep) gets a dim, unshadowed stationary light_omni2; the covers get Disable Shadows.
- `lightbright` also handles CS:GO lights with `_fifty_percent_distance` (and linear/constant attenuation): vrad falls back to linear falloff for them
  (I x 100 / d), and the importer gave them ~8x the brightness of a normal light and a 9,000-17,000 unit range. They are matched to CS:GO at 128 units
  with an inverse-square range of 1600 x sqrt(legacy) (ttt_cg_skyscraper_2017: lower floors much brighter than in CS:GO).
- **Missing gibs and model materials** (after a build): `tools/gibfix.py <build log> <out refs> [addon vmdl …]` turns every
  `Failed loading resource` in the build log into a refs file (gib models → `.mdl`, model materials → `.vmt`, a material whose texture never converted
  → its `.vmt`); a vmdl given on the command line whose propdata base is Metal/Wooden/Glass and that has no gibs gets CS:GO's generic chunks
  (models/gibs/metal_gib1-5, wood_gib01a-e, glass_shard01-06). Put the refs at `maps\<addon>_fix_refs.txt`; the mapper runs
  `run_fixrefs.bat <addon>` (cs_mdl_import + source1import via `modelsfromrefs.py`) and then the build. CS2 has no `models/gibs` at all, and some stock
  CS2 models point at gibs it never shipped (watermelon01a → props_junk/watermelon01_chunk*): importing the CS:GO ones at the same path fixes those too.
  Some CS:GO models point at gibs CS:GO never shipped either (HL2's refrigerator03_damaged_*, stove02_break*): `gibfix.py --csgo <CS:GO content root>
  <vmdl>` drops those pieces and puts the generic chunks in, and keeps unimportable refs (a model's skin materials that were never packed, e.g.
  de_nuketown's bus2-4.vmt) out of the refs file; point such skins at the material that exists.
  The build log is also the check that imported models' textures exist (the cleanup report only covers the map's own refs).
- `physlaunch` (stage D; stage C step `launch`, before `push`): CS:GO cannons that fire a physics ball with a physics-only trigger_push (a relay
  ForceSpawns a point_template ball and Enables the push for a moment). CS2's trigger_push doesn't throw physics objects, and the `push` step used to
  turn these into player pushes. The Enable becomes `RunScriptInput Launch_<pusher>` 0.05 s later; the script takes the new ball near the cannon, puts it
  at the muzzle (the info_teleport_destination on the barrel) and gives it 2000 u/s along the barrel. mg_pirates (18 cannons, 29 Oct 2026). Physics-only
  pushes that don't fit the pattern stay trigger_push and are listed in TO CHECK.
- `waterblend.py <main.vmap> <skybox.vmap> <main out> <skybox out> <addon content root> <name> <cs2 pak01_dir.vpk> [fade]` (after `skysplit.py`, for maps
  with water in the 3D skybox; method from the cs2kz mapping guide, "Infinite water"): the main map renders over the 3D skybox, so its water must fade
  out at the edges. The water material (stock csgo_water_fancy, decompiled with `vmatc.py`) is copied to `materials/<name>/<name>_water.vmat` with
  `g_vMapUVMin/Max` = the water's XY extent and `g_flSkyBoxFadeRange` = fade (0.1), and to `<name>_water_skybox.vmat` (no fade) for the skybox. Main-map
  meshes under the water are cut back out of the fade band (they would hide the skybox water), the skybox sea bed goes down 1024 world units so the fog
  hides it like the main map's, and skybox probe volumes whose edges cross the water are grown over all of it.
  `waterblend.py --horizon <main.vmap> <main out> <skybox out> <addon content root> <name> <pak01_dir.vpk> [--sky <skybox.vmap>]` first puts one
  water quad into the 3D skybox (a new skybox map at 1:16, CS2's default sky_camera scale, unless the map has one), for a tall map with a sea edge and no skybox water (14 Dec 2026, unit tested).
  The skybox water is part of infinite water and uses the main water's own material (minus the fade); `--sky-cubemap` makes it a cubemap-only
  `_skybox` variant, only for maps where it keeps the same tone and players can't look down onto it. The cs2kz mapping guide says low-perspective maps "can get by with only water fade"; tall maps, where
  players look down onto the water, also give the main map's probe volume the skybox's cubemap ("Write Custom Cubemap"). Not done by the tool yet.
- `skysplit.py <map.vmap in> <main out> <skybox out> <map name> [x0,y0,z0,x1,y1,z1]`: moves an old 3D skybox into `<map>_3dskybox.vmap` (everything inside
  the box, or the group of meshes around the sky_camera when no box is given), keeps light_environment / env_sky / env_fog_controller in both, sets
  `mapUsageType skybox`, adds the `skybox_reference` to the main map, and switches moondome shells in both maps to `toolsskybox` (a moondome hides the
  3D skybox). `skysplit.py --sky <in> <out>` does only that swap, for a map already split. Build it as its own queue line (`<addon> <map>_3dskybox`) before the main map.
  Check the result with `vmap_preview.py` and give a box when the auto box grabs playable space.
- `disprestore.py <vmap in> <bsp> <vmap out> [x0,y0,z0,x1,y1,z1 ...]` rebuilds displacements the importer dropped. The import log shows each one as "Found a
  displacement missing a needed subkey." (24 Oct 2026: mg_kohztec_course 61 (all, fixed), de_nuketown 152 (fixed, old 3D skybox skipped), mg_faohu_course 2).
  After every import, grep the log for that line. Run it on the stage C output, not the importer's vmap (it copies an existing world mesh as its template). It reads dispinfo/dispverts from the BSP and adds each as a closed mesh: the displaced surface with the
  CS:GO texture projection, toolsnodraw sides and a flat back. Materials with no CS2 copy get a stand-in from its `SUB` table; custom ones can be built from
  the BSP pakfile with `assets.write_vmat`. The optional boxes skip displacements centred in them (an old 3D skybox).
- `matnames.py <addon> <root>`: importer-sanitised material refs (spaces → underscores) back to the addon's real file names; run before the `assets` pass (see cs2-gotchas).
- `vmap_preview.py <vmap> <out.png> [box]`: top-down + four corner renders of any vmap (importer text or binary), to check a port or a generated map without Hammer.
- `node create/test/mock_point_script.mjs <addon>_io.js` and `sh create/test/tscheck.sh <addon>_io.js`: run / type-check a map script before the build
  (see [create/README.md](../../create/README.md)).
- **Unattended runs:** [autoport](../../autoport/README.md). (The older `run_import_then_build.bat` = stage B, then wait for `build_go.txt`, then stage D,
  with Claude doing stage C in between, is only needed in the cloud route.)
- `respawnable.py <vmap in> <vmap out>`: prop_physics_respawnable (kept by the importer, but CS2 has no such class) → prop_physics + point_template +
  env_entity_maker, no script: the copy respawns at the spot RespawnTime seconds after the prop breaks, once there's room (ttt_island17, 58 props).
- `propexplode.py <vmap in> <vmap out> <CS:GO content> [<embedded>]`: CS:GO props with ExplodeDamage / ExplodeRadius 0 or unset used their model's prop_data
  explosion (oildrum001_explosive 120 / 256), which cs_mdl_import drops, so only props with their own values exploded in CS2. Each such prop gets the
  model's numbers (ttt_island17: 4 barrels and a gas can; ttt_terrortrain: 4 barrels). autoport runs it in fixups.
- **Workshop description:** autoport's last step writes `<addon> STEAM DESCRIPTION.txt` (Steam BBCode, under 8,000 characters) into the content addon
  folder from what the port has (weapons, traitor buttons, respawning props, ropes, water, finish score, round cvars), using `autoport/templates/`
  (TTT ports get the cs2mapTTT how-it-plays, features, hosting and rules blocks). A copy edited by hand is never overwritten (the new one is `.new.txt`).
- `vmdlfix.py <addon content folder>`: names the empty bodygroup choices cs_mdl_import writes; CS2 won't compile a model with any (ttt_island17's window
  bars and door). autoport runs it after every import.

## Checks before the build

autoport runs these on every map after the passes; by hand, run them on the vmap before building.

- **Entity check** (`mapcheck.py <vmap> [<out vmap>]`): what Hammer's Check for Problems reports, read from CS2's own `.fgd` files: classes CS2 removes
  (`@exclude`, e.g. info_ladder_dismount) or doesn't have (prop_physics_respawnable), outputs aimed at names nothing has, inputs the target lacks, outputs
  the entity lacks. With an out path it removes dangling outputs (they did nothing in CS:GO either), deletes classes CS2 doesn't need (`SAFE_REMOVE`)
  and converts ones it has a stand-in for (`CONVERT`: trigger_waterydeath → trigger_hurt, func_wall → func_brush). The rest is for a person.
- **Z-fighting** (`zfight.py <vmap> [<out vmap>] [<addon content>]`): visible faces in the same plane facing the same way that overlap. vbsp kept one of
  them; CS2 draws both. Tool materials, fully transparent materials, overlays and decals don't count, nor do overlaps pressed against a face pointing
  the other way (props standing on a floor). With an out path a fully covered face becomes toolsnodraw, and where two materials partly overlap the
  smaller face moves 0.25 units forward. Rotated meshes and same-material overlaps are only listed.
- **Gibs** (autoport, before the build): every addon model either has gib models that exist, or with a Metal / Wooden / Glass propdata base and none
  gets CS:GO's generic chunks (`gibfix.py`); missing gib models are imported with `run_fixrefs.bat` before compiling. After the build, `gibfix.py` on the
  build log catches anything still missing.
- **After the build** (autoport's report step): compile errors and log lines no rule knows, `unrecognized parent`, missing physics hulls, and for TTT
  maps that `ttt.vjs_c`, `ttt_hud.vxml_c` and `ttt_hud.vcss_c` exist.
- Map-specific script gates (e.g. mg_fred_all's `EnableDamage`) go in `maps/scripts/<addon>_io.js`: `Instance.OnModifyPlayerDamage` returns
  `{ abort: true }` to cancel a hit (mg_fred_all still uses the deprecated `OnBeforePlayerDamage`), `Instance.OnRoundStart` resets per-round state, and a
  trigger fires `RunScriptInput <name>` on `<addon>_io_script`.

## Standard prompt

On the PC, start autoport and, if it holds maps, paste the prompt it puts on the clipboard into Claude Code in `C:\source1`:

> We're on autoport review. Read cs2mapping/autoport/REVIEW.md, then run: python C:\source1\cs2port\autoport\autoport.py review list, and work through the held maps.

For the cloud route (a Claude session in the "cs2 mapping" project with the linked-computer tools):

> Port these CS:GO maps to CS2 with my cs2port pipeline: **<map names, or "the N smallest BSPs in C:\source1\bspsrc-windows\mg maps that don't have an addon yet">**.
> First check each map against `C:\source1\cs2port\existing_ports.txt` and the internet (Steam Workshop, GameBanana) for an existing CS2 port, and tell me about any you find before porting them. Strip version/bloat (`_v2`, `_final`…) from addon names, and add each map you start to existing_ports.txt as `<addon> [in progress] [skink]`.
> The tools and instructions are in the github.com/skink52/cs2mapping repo (read its CLAUDE.md) and on my PC in `C:\source1\cs2port\tools`. Use them in your workspace and do stage A for every map. Add each one to `C:\source1\cs2port\queue.txt` and tell me when to run `run_import.bat`.
> When I say it's done, read `C:\source1\cs2port\logs`. For each map, do stage C on the vmap, the extra fixes you've been doing for me (moondomes for dropped sky brushes, vis hints, a radar for every map, loading-screen credit "original map by <author> cs2 port by skink52"), and anything map-specific the log flags.
> Back up the vmap to `csgo_addons\prefabs+backups\` first. Keep Hammer closed until you say you're done. Only send changed files.
> When the maps are ready, put them in `build_queue.txt` and tell me to run `run_build.bat` (stage D). When I say it's done, read the build logs and fix anything that failed.
> Record each port in the cs2mapping repo (`ports/<addon>/` README, cleanup log and scripts, plus a CHANGELOG line) and push it.
