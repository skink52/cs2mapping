# pbr step on every port (13 Dec 2026)

The `pbr` step (`tools/pbrmatch.py`, [pipeline.md](pipeline.md)) became a stage C default on 13 Dec 2026. The same day it was run on every
existing port with `pbrmatch.py port <addon> --bsp <CS:GO bsp> --apply`, then each map got a `lighting` build (world + lighting, vis kept),
so the world collision carries the surface properties and the lightmaps the new materials. Unattended: skink52 asked for it to be checked
without them, so the checks below are automatic; nothing here has been seen in game.

**Checks.** Per port, before writing: every written value in range (roughness 0.2-1, metalness 0-1, metalness only from a same-name CS2
material); every restored or existing normal map looks like one (averages near 128, 128, 255); every surface property is one CS2 knows;
every texture a vmat names exists. A second run changed nothing. After: every map's `lighting` build compiles the addon's materials (a
material that fails to compile fails the build, and one the compiler skipped as up to date is force-compiled first); per port, the
build column counts the changed materials whose compiled file is newer than the edit and older than the map `.vpk`, i.e. compiled before the bake (a changed material no map uses is never compiled and is counted apart). Backups of every replaced file: `C:\source1\cs2port\work\backups\pbr_ports\<addon>`.

**Result.** All 61 map `.vpk`s of the 49 built ports rebuilt OK (0 failed, 0 materials failed; 8.1 h, 13 Dec 18:33 to 14 Dec 02:37). Every changed
material a map uses was compiled before that map's bake (4,080 of 4,080); 2 in mg_n64_goldeneye that no map uses were left uncompiled.

**Found and repaired on the way.** Decal and prop vmats from an older converter whose `TextureNormal` was their `_mask` or colour
texture (ba_jail_lightsout, ba_jail_seaside), set flat; a `$bumpmap` that isn't a normal map (ba_jail_skylight offwllc_02) left flat; surface
names CS2 doesn't know (ba_jail_keimusho `stone`, mg_minecraft_multigames' own `Mwood` / `Mrock` / `Mcloth` / `Mflesh` / `Mleaves`,
ttt_island17 `iron`) renamed to CS2's.

Totals: 4192 vmats changed, 1789 surface properties set or renamed, 267 detail textures, 344 normal maps restored, 6 broken
normal maps replaced, 351 materials kept CS:GO's shine.

| Port | vmats changed | surface props | detail | normals restored | CS:GO shine | build |
|---|---|---|---|---|---|---|
| ba_jail_keimusho | 98 | 1 | 2 | 0 | 8 | ba_jail_keimusho OK, ba_jail_keimusho3dskybox OK; 98/98 compiled before the bake |
| ba_jail_lightsout | 250 | 120 | 33 | 37 | 32 | ba_jail_lightsout OK, ba_jail_lightsout_3dskybox OK; 250/250 compiled before the bake |
| ba_jail_seaside | 359 | 133 | 43 | 43 | 40 | ba_jail_seaside OK, ba_jail_seaside3dskybox OK; 359/359 compiled before the bake |
| ba_jail_skylight | 180 | 82 | 23 | 22 | 35 | ba_jail_skylight OK, ba_jail_skylight_3d_skybox OK; 180/180 compiled before the bake |
| de_nuketown | 252 | 119 | 18 | 30 | 18 | de_nuketown OK, de_nuketown3dskty OK; 252/252 compiled before the bake |
| de_rats_1337 | 141 | 76 | 8 | 11 | 13 | de_rats_1337 OK; 141/141 compiled before the bake |
| jb_mangaroons | 80 | 25 | 1 | 1 | 3 | jb_mangaroons OK; 80/80 compiled before the bake |
| jb_renegade | 2 | 0 | 0 | 0 | 0 | jb_renegade OK; 2/2 compiled before the bake |
| jb_sides_cs2 | 0 | 0 | 0 | 0 | 0 | nothing changed |
| jb_water_prison_cs2 | 54 | 35 | 2 | 3 | 6 | jb_water_prison_cs2 OK; 54/54 compiled before the bake |
| jb_yeetnam | 110 | 27 | 1 | 8 | 5 | not built (no map .vpk) |
| mg_50arenas | 144 | 0 | 0 | 0 | 0 | mg_50arenas OK; 144/144 compiled before the bake |
| mg_antique_course | 60 | 15 | 0 | 3 | 4 | mg_antique_course OK; 60/60 compiled before the bake |
| mg_arcs_multigames | 99 | 2 | 1 | 0 | 3 | mg_arcs_multigames OK; 99/99 compiled before the bake |
| mg_awp_submarine | 22 | 10 | 1 | 2 | 1 | mg_awp_submarine OK, mg_awp_submarine_3dskybox OK; 22/22 compiled before the bake |
| mg_balistic_course | 22 | 14 | 0 | 0 | 0 | mg_balistic_course OK; 22/22 compiled before the bake |
| mg_bob2 | 14 | 6 | 0 | 3 | 4 | mg_bob2 OK; 14/14 compiled before the bake |
| mg_bombardment | 3 | 0 | 0 | 0 | 0 | mg_bombardment OK, mg_bombardment_3dskybox OK; 3/3 compiled before the bake |
| mg_circle_course | 5 | 3 | 0 | 0 | 1 | mg_circle_course OK; 5/5 compiled before the bake |
| mg_color_dev | 3 | 0 | 0 | 0 | 0 | mg_color_dev OK; 3/3 compiled before the bake |
| mg_color_multigames | 93 | 56 | 3 | 8 | 7 | mg_color_multigames OK; 93/93 compiled before the bake |
| mg_crash_bandicoot_course | 94 | 55 | 8 | 16 | 3 | mg_crash_bandicoot_course OK; 94/94 compiled before the bake |
| mg_damons_headshot | 1 | 1 | 0 | 1 | 0 | mg_damons_headshot OK; 1/1 compiled before the bake |
| mg_draw_course | 27 | 25 | 0 | 1 | 0 | mg_draw_course OK; 27/27 compiled before the bake |
| mg_egypt_course | 7 | 2 | 0 | 0 | 1 | mg_egypt_course OK; 7/7 compiled before the bake |
| mg_enjoy_multigames | 20 | 9 | 1 | 2 | 1 | mg_enjoy_multigames OK, mg_enjoy_multigames_3dskybox OK; 20/20 compiled before the bake |
| mg_faohu_course | 38 | 3 | 0 | 0 | 1 | mg_faohu_course OK; 38/38 compiled before the bake |
| mg_fred_all | 6 | 3 | 0 | 0 | 1 | mg_fred_all OK; 6/6 compiled before the bake |
| mg_galaxy_course | 88 | 45 | 11 | 22 | 21 | mg_galaxy_course OK; 88/88 compiled before the bake |
| mg_insomnia_course | 99 | 30 | 8 | 13 | 13 | mg_insomnia_course OK; 99/99 compiled before the bake |
| mg_jahoukarail_2015 | 110 | 62 | 12 | 8 | 12 | mg_jahoukarail_2015 OK; 110/110 compiled before the bake |
| mg_kohztec_course | 102 | 33 | 1 | 9 | 0 | mg_kohztec_course OK; 102/102 compiled before the bake |
| mg_lego_course | 32 | 0 | 0 | 0 | 0 | mg_lego_course OK; 32/32 compiled before the bake |
| mg_mario_party | 187 | 46 | 1 | 1 | 11 | mg_mario_party OK; 187/187 compiled before the bake |
| mg_metal_course_level_2 | 23 | 0 | 0 | 1 | 0 | mg_metal_course_level_2 OK; 23/23 compiled before the bake |
| mg_minecraft_adventure | 95 | 62 | 0 | 0 | 0 | mg_minecraft_adventure OK; 95/95 compiled before the bake |
| mg_minecraft_multigames | 156 | 103 | 0 | 0 | 0 | mg_minecraft_multigames OK; 156/156 compiled before the bake |
| mg_n64_goldeneye | 148 | 111 | 12 | 15 | 11 | mg_n64_goldeneye OK; 146/146 compiled before the bake (2 unused, not compiled) |
| mg_nature_multigames | 105 | 49 | 6 | 13 | 10 | mg_nature_multigames OK; 105/105 compiled before the bake |
| mg_pirates | 34 | 28 | 6 | 11 | 2 | mg_pirates OK, mg_pirates_3dskybox OK; 34/34 compiled before the bake |
| mg_pokemon_adventure | 47 | 19 | 0 | 0 | 1 | mg_pokemon_adventure OK; 47/47 compiled before the bake |
| mg_simpsons_course | 82 | 64 | 1 | 1 | 3 | mg_simpsons_course OK; 82/82 compiled before the bake |
| mg_smee_tower_cs2 | 75 | 44 | 6 | 7 | 12 | mg_smee_tower_cs2 OK; 75/75 compiled before the bake |
| mg_super_tower | 21 | 16 | 1 | 3 | 3 | mg_super_tower OK; 21/21 compiled before the bake |
| mg_swag_multigames | 129 | 15 | 3 | 3 | 7 | mg_swag_multigames OK; 129/129 compiled before the bake |
| mg_yolo_multigames | 146 | 18 | 0 | 0 | 1 | mg_yolo_multigames OK, mg_yolo_multigames_3d_skybox OK; 146/146 compiled before the bake |
| ttt_cg_skyscraper_2017 | 41 | 29 | 8 | 10 | 12 | ttt_skyscraper OK, ttt_skyscraper_3dskybox OK; 41/41 compiled before the bake |
| ttt_island17_pezversion | 110 | 59 | 33 | 20 | 16 | ttt_island OK, ttt_island17_pezversion_3dskybox OK; 110/110 compiled before the bake |
| ttt_minecraft | 76 | 75 | 0 | 0 | 0 | ttt_minecraft OK; 76/76 compiled before the bake |
| ttt_terrortrain | 102 | 59 | 13 | 16 | 29 | ttt_terrortrain OK, ttt_terrortrain_3dskybox OK; 102/102 compiled before the bake |

mg_ski_mountain is not here (deleted: a CS2 port existed). ba_jail_lightsout, de_rats_1337, jb_renegade, mg_50arenas and mg_super_tower have no
CS:GO BSP on the PC: only their materials from CS:GO's VPK or the loose `csgo` folder were read (mg_50arenas: no surface properties known).

**To check in game** (any port): footsteps and bullet impacts on metal / wood; anything that turned shinier than in CS:GO.
