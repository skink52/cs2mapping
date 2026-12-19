# CS:GO vs CS2 from the game DLLs (string scan)

What the game binaries themselves say about which CS:GO entity classes, inputs, outputs and convars CS2 still has, read with
[`tools/dlldiff.py`](../../tools/README.md#entry-points-command-line) and checked against CS2's own FGD files and the
[gotchas list](cs2-gotchas.md#entities-that-changed-or-vanished). Run 19 Dec 2026 by Claude for skink52.

**Method and level.** Every printable string (ASCII and UTF-16LE) was pulled out of the DLLs and names were picked out by pattern. That is
evidence a name is stored in the binary, nothing more: a name present does not mean the entity spawns from a map, the input does
anything or the convar is allowed on a server; a name absent means it is not stored as plain text (it may be built at run time, as
`logic_case`'s `OnCase01`...`OnCase32` evidently are, or be compile-only, like `prop_static`). No game, Hammer or compiler was run:
in the words of [compatibility.md](compatibility.md#verification-levels) every row below is **Untested**, and the in-game facts quoted
next to them come from the gotchas list, where each has its own source.

| Side | Scanned (label as the tool writes it) | Game build (`steam.inf`) |
|---|---|---|
| CS:GO (legacy `csgo` folder, `C:\cscontent\bin`) | string scan of server.dll build 2023-10-10; string scan of client.dll build 2023-10-11 (32-bit). Extra, only to place names: matchmaking.dll 2023-10-10, client_panorama.dll 2020-06-02 | PatchVersion 1.38.8.1, ClientVersion 1575, Oct 12 2023 |
| CS2 | string scan of server.dll build 2026-12-15; string scan of client.dll build 2026-12-15 (`game\csgo\bin\win64`). Extra: engine2.dll, host.dll, matchmaking.dll, all 2026-12-15 | PatchVersion 1.42.0.2, ClientVersion 2000955, Dec 16 2026 |

The DLLs carry no file-version resource, so "build" is the PE link date. CS:GO's `engine.dll` is not in the legacy folder, so engine
convars can't be compared like for like (CS2's engine2.dll is used only to stop a name being called removed when it moved there).

To repeat it (a few seconds; writes only to the temp folder or `--out`):

```
python tools/dlldiff.py diff --crosscheck docs/reference/cs2-gotchas.md --uses <some CS:GO map>.vmf [--out DIR]
```

The full lists are in the generated `dlldiff.json` / `dlldiff.md`; they are not committed (they are dumps of Valve's binaries).

## Totals

"Linked" means the entity name sits next to a C++ class name its words spell (`prop_physics_respawnable` / `CPhysicsPropRespawnable`),
as the entity factory tables store the pair; that is the strongest sign from strings alone that a name is an entity class. Entity-like
names that are never linked are mostly game events (`player_death`), convars and data names.

| Category | CS:GO | CS2 | Removed in CS2 | Added in CS2 | Kept |
|---|---|---|---|---|---|
| Entity classes (linked on that side) | 199 | 275 | 72 (no CS2 string at all) | 113 (no CS:GO string at all) | 127 (105 linked in CS2 too) |
| Inputs (CS:GO `InputX` / CS2 `Class_API::X`) | 602 | 704 | 324, of which 310 with no CS2 string of the name | 379 | 278 |
| Outputs (`OnX`, `m_OnX`) | 361 | 466 | 189 | 296 | 170 |
| Convars and concommands (prefix match) | 2558 | 2758 | 1310 | 1514 | 1241 |

CS2's server.dll has `CDynamicProp_API::SetAnimationLooping` style names (a class, then a name), which CS:GO did not have. They are read
here as the class's input list because 436 of the FGDs' 629 input names have one (see below); that reading is an inference from the
strings, not something the binary labels, and an entry may also be reachable only from script or code, not from map I/O; CS:GO's datamaps store `InputSetAnimation` beside the map-facing name `SetAnimation`.

## Agreement with the CS2 FGDs

The FGDs (`game\core\*.fgd`, `game\csgo\*.fgd` as of the 16 Dec 2026 build, read with `tools/fgdcat.py`) are what Hammer offers, not proof
of what spawns, so this checks the two sources against each other rather than either against the game.

- **Removed entity classes:** 62 of 72 are in no CS2 FGD either (agree). The 10 the FGD still lists with no string in any CS2 DLL:
  `env_fire`, `env_firesource`, `env_particlescript`, `env_shooter`, `func_tablet_blocker`, `info_map_region`,
  `info_radial_link_controller`, `prop_counter`, `trigger_wind`, `water_lod_control`.
- **Kept entity classes:** 83 of 127 are CS2 FGD entities (agree). The other 44 have a CS2 string (most a linked C++ class) but Hammer
  does not offer them; ones our ports meet: `prop_physics_respawnable`, `info_ladder_dismount`, `env_laser`, `env_beam`, `func_wall_toggle`,
  `func_wall`, `func_breakable_surf`, `func_monitor`, `light_dynamic`, `light_spot`, `color_correction`, `env_cascade_light`,
  `env_tonemap_controller`, `shadow_control`, `func_precipitation`.
- **Added entity classes:** 43 of 113 are FGD entities; the other 70 are internal or client-side names.
- **FGD entities with no string in the CS2 DLLs:** 85 of 395, mostly Half-Life-style NPC / AI classes (`ai_goal_*`, `npc_*`,
  `info_node_*`), Danger Zone leftovers, the team-intro prefab classes, compile-only classes (`prop_static`, `info_cull_triangles`) and
  `env_fire`.
- **Inputs:** 436 of the FGDs' 629 input names have a CS2 `_API::` entry; 451 are an entry or a plain CS2 string. **Outputs:** 202 of 326
  are a CS2 string (the rest include the NPC outputs and the numbered ones built at run time, such as `OnCase01`).

## Against the gotchas list

Of the 34 classes [cs2-gotchas.md](cs2-gotchas.md#entities-that-changed-or-vanished) says are gone, can't spawn or do nothing in CS2:

- 20 have **no string at all** in the CS2 DLLs (agree, and the strongest evidence a string scan can give; except
  `trigger_waterydeath`, which has no string in CS:GO's server.dll / client.dll either, so its absence from CS2 says nothing): `trigger_waterydeath`,
  `game_ui`, `player_speedmod`, `game_score`, `env_screenoverlay`, `env_spritetrail`, `game_round_end`, `player_weaponstrip`,
  `point_tesla`, `env_steam`, `env_smokestack`, `env_smoketrail`, `func_dustmotes`, `env_embers`, `func_smokevolume`,
  `prop_hallucination`, `func_physbox_multiplayer`, `weapon_bumpmine`, `point_spotlight`, `env_fire`.
- 31 are in **no CS2 FGD** (agree). The 3 an FGD still lists: `env_fire` (no DLL string, so Hammer offers a class the server has no
  name for; consistent with the gotcha "draws nothing and does no damage"), `keyframe_rope` and `move_rope` (strings and, for
  keyframe_rope, a linked `CRopeKeyframe`; the gotcha says CS2 can't spawn them).
- 8 still have a **linked C++ class** in CS2's server.dll: 7 that Hammer has dropped (`prop_physics_respawnable`,
  `info_ladder_dismount`, `env_laser`, `env_beam`, `func_wall_toggle`, `func_monitor`, `light_dynamic`) and `keyframe_rope`, which an
  FGD still lists. The code's names are there; whether a map can still create them was not tested. Our replacements (respawnable.py, the beam func_brush, func_brush toggles)
  stay the method, because the gotchas record what happened in Hammer and in game.

**`game_ui`:** the gotcha row says it is "still in the FGD". In the 16 Dec 2026 install it is in no FGD and has no string in any CS2 DLL
scanned, so the class looks gone, not just broken (its outputs never firing, as recorded, fits). The stage D `gameui` script method is
unaffected.

**`prop_dynamic` `SetAnimation`:** the gotchas (and mapcheck's `INPUT_RENAME`) treat `SetAnimation` / `SetAnimationNoReset` as
gone: not in the FGD, ignored with only a console line in game (mg_monsoon playtest 1, 12 Nov 2026), and doing nothing on
mg_nature_multigames. CS2's server.dll still has `CDynamicProp_API::SetAnimation`, `...SetAnimationNoReset` and
`...SetDefaultAnimation` entries next to the `...Looping` / `...NotLooping` ones. The in-game observations outrank a string: the name is
in the binary, but a map's `SetAnimation` was seen to do nothing (perhaps the entry is reached only from script or code; not tested).
Keep the rename.

Other inputs the pipeline rewrites: CS2's `TurnOn` / `TurnOff` API entries are on `CLightEntity`, `CDynamicLight`, beams, lasers,
`env_global`, fog, props and some physics classes, not on `CBarnLight` (light_barn and the other new lights), which has `Enable` /
`Disable` / `Toggle` (agrees with mapcheck renaming them to Enable / Disable on CS2 lights); `SetLightStyle` has no CS2 string
and `CBarnLight_API::SetStyle` exists (agrees with the `lightio` fix); `AddOutput` has no API entry but is a CS2 string (CS2 parses it
itself, with the limits the gotchas list). `DisableDraw` / `EnableDraw`, `FadeAndKill` and `BecomeRagdoll` have no CS2 string at all.

## Classes in our CS:GO source maps

`--uses` over the seven CS:GO VMFs kept in the PC work folder (mg_damons_headshot, mg_kohztec_course, mg_minecraft_multigames,
mg_pokemon_adventure, ttt_island17_pezversion, ttt_minecraft, ttt_terrortrain; 146 classes): the ones that need a decision in a port.
Compile-time classes (`func_detail`, `infodecal`, `info_overlay`, `func_viscluster`, `light`, `prop_static`, areaportals) are left out:
the compiler, not the server, consumes them. `ttt_*` classes are GMod TTT's (cs2mapTTT converts them).

| Class (entities in the 7 maps) | CS2 string | CS2 FGD | What the pipeline does ([gotchas](cs2-gotchas.md#entities-that-changed-or-vanished)) |
|---|---|---|---|
| `env_fire` (92) | no | yes | stage C `fire`: particle + trigger_hurt |
| `prop_physics_respawnable` (58) | yes, linked | no | `respawnable.py` |
| `env_sprite` (17) | yes | no | `info_particle_system` per sprite texture, by hand per map |
| `light_spot` (12), `env_tonemap_controller`, `color_correction`, `shadow_control`, `env_cascade_light` (1-2 each) | yes | no | mapcheck removes `env_cascade_light`; `color_correction` → `post_processing_volume` (gotchas); the rest are what the importer leaves |
| `env_laser` (10) | yes, linked | no | beam func_brush + `laserhurt.py` |
| `water_lod_control` (10) | no | yes | no pass handles it |
| `func_breakable_surf` (9) | yes | no | `func_breakable` / `func_shatterglass` |
| `func_wall_toggle` (8), `func_wall` (1) | yes | no | `func_brush` (func_wall by mapcheck) |
| `func_physbox_multiplayer` (5) | no | no | `func_physbox` |
| `info_ladder_dismount` (4) | yes, linked | no | removed by mapcheck |
| `game_score` (3), `game_round_end` (2), `player_weaponstrip` (1) | no | no | script (`AddScore`, stage D `roundend`) |
| `func_dustmotes` (2), `prop_dynamic_glow` (2) | no | no | stage C `smoke`; no pass for glow props |
| `func_precipitation` (2) | yes, linked | no | no pass ([rain on an original map](cs2-gotchas.md#rain-on-an-original-map-2-dec-2026-read-from-the-compiled-particles)) |
| `env_screenoverlay`, `env_sun`, `env_shooter`, `point_spotlight`, `point_tesla`, `func_water_analog`, `trigger_waterydeath` (1 each) | no | `env_shooter` only | Panorama HUD by hand; no pass for env_sun or env_shooter; `spotbeam.py`; stage D `tesla`; func_water; mapcheck → trigger_hurt |

Every other class those maps use (brushes, triggers, doors, trains, filters, logic, weapons, `point_servercommand`, `env_fog_controller`,
`move_rope`) is both a CS2 string and a CS2 FGD entity, except `env_cubemap` (a CS2 string, `@exclude`d by csgo.fgd: CS2 maps use
`env_cubemap_box` and friends) and GMod TTT's `weapon_ttt_*` names.

`func_shatterglass`, the gotchas' second choice for `func_breakable_surf`, is a CS2 string (linked) but csgo.fgd `@exclude`s it too
(16 Dec 2026 install). The gotchas cite it from mg_n64_goldeneye; this is a note to check, not a correction.

## Convars worth knowing

From the prefix scan (server.dll + client.dll, engine2.dll for "moved"): `mp_restartround`, `mp_falldamage`, `sv_allow_thirdperson` and
`cs_enable_player_physics_box` (the gotchas' yolo physics barrel) have no CS2 string; `mp_restartgame`, `sv_cheats`, `sv_gravity`,
`sv_airaccelerate`, `sv_maxspeed`, `sv_enablebunnyhopping`, `sv_autobunnyhopping`, `mp_teammates_are_enemies` and `mp_respawn_on_death_t`
are kept. Presence says nothing about whether a Workshop map may set them (`phys_pushscale` is a disallowed Workshop convar).

## Noise and limits

- Prefix patterns catch events, convars and data names (`prop_data`, `player_death`); the linked test removes most, not all.
- Absence can be false: names built with a format string, hashed names, or names held only in a resource file are never seen. The
  numbered outputs (`OnCase01`, `OnUser1`...) and the entity names CS2 reads from `.vdata` files are examples.
- Presence can mislead: CS2 keeps C++ classes it no longer lets Hammer place (the 7 linked classes above), and a name can be in
  the binary yet do nothing from a map (`SetAnimation` above).
- The keyvalue comparison (the lower-case name before an `m_` member in CS:GO's datamaps, kept when any CS2 string equals it) is the
  noisiest category; use it to find candidates, then check `python tools/fgdcat.py describe <class>`.
