# ttt_terrortrain

| | |
|---|---|
| Status | On the Workshop (3836605619): TTT 1.2.5, full build of 28 Dec 2026 (66 spawn points, 16 HUD copies), in-game verified with 24 bots |
| BSP | `ttt_terrortrain_v1_csgo.bsp` |
| Original | Author unknown; some textures by TopHATTwaffle (skink52, 27 Dec 2026) |
| Imported | 2026-11-02 |
| How | [autoport](../../autoport/README.md) (first end-to-end test map) |

Other CS2 ports on the Workshop: `ttt_cs2_terrortrain_v1` ([3363645918](https://steamcommunity.com/sharedfiles/filedetails/?id=3363645918), 4,089 subscribers) and [[TTT]TerrorTrain](https://steamcommunity.com/sharedfiles/filedetails/?id=3360009792) by Z46. Both need a dedicated server; this port plays from the map's own script, so they don't count as duplicates.

## History

- 2026-11-08: radar re-rendered before upload with the fixed `tools/radar.py` (`slopes=True`; pos -4035 4050, scale 7.25, was
  -4098 4171, 7.38): the same picture, the carriage roofs end to end (the one func_water is below the ground, 0% drawn). Compiled.
  Loading text in `maps/ttt_terrortrain.txt` now matches ttt_island's (the map, !ttt / !rules, "Ported to CS2 by skink52"; the
  original author isn't recorded). Old files in `C:\source1\archive\ttt_terrortrain_radar_20261108\`.

- 2026-11-02: stage A–D through autoport, including the 3D skybox split, overlaydepth and probecover.
- 2026-11-02: plain `visfit` found almost no play space (0.0 billion cubic units, 1 Lowest hint), because the map is open to the void. `visfit_detail` found 1.1 billion: 7 Medium, 11 Low, 1 Lower, 1 Lowest. Vis took 29 s and collapsed 1,164,619 regions to 12,543.

- 2026-11-02: TTT game mode through autoport's TTT profile (cs2mapTTT `ttt_convert`, `ttt.js` and HUD). The first build had no HUD: the four HUD background images aren't in git, and without them `ttt_hud.css` doesn't compile. autoport now copies them in, and `ttt.vjs_c`, `ttt_hud.vxml_c` and `ttt_hud.vcss_c` are all built. The map has no `ttt_*` entities, so there was no map data to add.
- 2026-12-20: **nav seeds** (`navseed.py --apply`): 10 point_nav_walkable (`port_navseed_*`) 8 u above the floor under the T / CT spawn clusters, so the nav compile has somewhere to flood from (the port compiled an empty nav, so bots stood still: [nav sweep](../../docs/reference/nav-sweep-2026-12-20.md)). Entities 753 -> 763; no other entity or connection changed. Applied to the vmap, not compiled yet: Untested; next compile with `ttt_terrortrain`. (a full build: entities and lighting builds make no nav), then `rcompile.py map --navcheck`; bots not In-game verified.
- 2026-12-27: **full build prepared, not run** (`python D:/work/tttfull/full.py check | go | back ttt_terrortrain`): 33 T + 33 CT spawns (18 + 16 before; the new ones in the same carriages, 96 u or more to the next), all 8 u over the floor (1 u before),
  16 HUD copies with `observable 0`, TTT script 1.2.2 with its layout and styles, the nav seeds of 20 Dec (10, nothing else was changed then). (Solved 28 Dec by the look pass:) no light probe volume covers the inside of the train (the 17 there are at the windows):
  `mapsanity` says players and weapons may come out dark. Look at it in the game; `tools/probecover.py` does not cover it.
- 2026-12-28: **look pass** (scripts in [look/](look/), run from `D:/work/terrortrain`; AI-generated). Compiled, looked at in CS2 on a hidden desktop from 17 places (empty map, spectator camera); not playtested, not uploaded.
  - Materials: 36 painted from height maps by script (`mats.py`, `mats2.py`: damask, mahogany, panelling, parquet, marble, tiles, riveted steel, tread plate, beaded ceiling ...); 77 one-of-a-kind materials (train sides, doors, props)
    upscaled x4 with Real-ESRGAN and given new normal and roughness maps (`up.py`). Nothing downloaded. The fields outside use one large painted grass tile.
  - Rooms, all without collision: skirting, dado and cove profiles, wainscot, 184 window frames, curtains, 31 ceiling and 54 wall lamps, 7 runner carpets, 23 pictures, luggage racks with 20 suitcases, stove hoods, 10 lamp posts on the open deck,
    330 overlays (dirt, leaks, rust, paper). About 150,000 triangles.
  - Entities: out 31 `prison_lamp001c` props and the 17 window probe volumes; in 16 probe volumes (one per deck and carriage, one round the train), 10 `light_omni2` on the deck, 20 suitcases. 54 lamps have a warmer colour (14 of them, in the
    engine and freight cars, also 1.8 x the lumens), the sky light is cooler and brighter. Every other entity, key and output is identical to the version of 27 December (compared one by one).
  - Window glass is about 25 % opaque instead of 50 % (it looked white in CS2): people see more through it than before.
  - Also done: the unconverted `train_security_decal_01` / `milswitch` overlays; the two on doors are now quads in the door meshes.
  - Build: `python look/apply.py check | go | back | build` (10.6 min with new textures, 4.5 min without), then the cubemaps (`buildcubemaps`, last step; `create/bake_cubemaps.py --go` failed twice here, CS2 did not answer its first ping on a hidden
    desktop; typed into a hidden CS2 it worked: `look/c_cubes.txt`). A new build drops the cubemaps.
  - fps, same three cameras, 1000 frames, empty map, before / after: sleeping car corridor 169 / 260, open deck 150 / 179, rear platform 147 / about 171 (last 240 frames 144 / 171). Other jobs ran beside both, so read it only as "not slower".
  - Trap: Real-ESRGAN loses picture tiles (black squares) when CS2 uses the graphics card at the same time and still exits 0; `up.py` compares every picture with its original and repeats the bad ones.
- 2026-12-28: **the train drives again** (scripts in [look/move/](look/move/); AI-generated). In CS:GO everything outside ran past at 1077 u/s towards +y, the direction and speed of the push (1100); the importer dropped the `TextureScroll`.
  Seen in CS2 for the movement (17 pictures from the deck, the rear platform, a carriage window and with a man on the railing); the trees' light fix compiled, not seen. Not playtested, not uploaded. Main map, its light and cubemaps not rebuilt.
  - All of it is in the 3D skybox map, where nobody can stand: 5 scrolling materials (`g_vTexCoordScrollSpeed`, 1079 u/s, one speed for all, pictures blurred along the direction), new rails, a light probe volume.
  - 126 passing things (telegraph poles with wires, trees, bushes, 2 signals, 3 huts, kilometre stones) on one animated model, one bone each, a 13.6 s loop; a `prop_dynamic` without collision, not animated on the server, as Valve's traffic in
    de_vertigo's skybox. Each thing jumps back once a loop, wholly under the ground at the far ends (calculated, not watched in CS2). The speed is `T` in `sky.py`.
  - `python look/move/move_apply.py check | go | build | back` (1.7 min; builds only the skybox map).
  - Learned: `csgo_complex` does scroll, lit, with `g_vTexCoordScrollSpeed` on skybox world faces (the older note says unlit only). It draws nothing alpha-tested on an animated prop, as on player models: `csgo_character` does. Upright tree cards with
    normals pointing up came out white, probably by mirroring the sky at a flat angle: give each side its own face with the normals towards the viewer.
  - fps before / after (1000 frames, one run each, before the last tree fix): open deck along the train 126 / 205, sideways 237 / 309, inside a carriage 263 / 396. PC load differed: read it only as "not slower".

## Open / to check

- Check the automatic skybox split: 30 nodes moved, box 995 23 -440.5 .. 1362 975 -308.5.
- 1 texture has no source (WHY MISSING in `maps/ttt_terrortrain_cleanup_report.txt`).
- Moving outside of 28 Dec: look at the trees' light, watch the loop for 15 seconds from the open deck (does anything jump or flicker), and ask whether the speed makes anybody dizzy.
- Look pass of 28 Dec: a round with players (does anything new get in the way of a view or a shot, are the clearer windows wanted, does anything flicker), and the decals on the two sliding doors while they move.
- 7 non-box sky brushes weren't rebuilt as moondomes.
- Face scales fixed but texture coordinates not rewritten for `nature/water_canals_water2`.
- In game: vis pop-in, 1 flickering light style, light brightness against CS:GO, 151 physics props (`physpush` if pushes feel wrong), split triggers feeding counters.
