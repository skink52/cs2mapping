# pbr step on every port (13 Dec 2026)

The `pbr` step (`tools/pbrmatch.py`, [pipeline.md](pipeline.md)) became a stage C default on 13 Dec 2026. The same day it was run on every
existing port with `pbrmatch.py port <addon> --bsp <CS:GO bsp> --apply`, then each map got a `lighting` build (world + lighting, vis kept),
so the world collision carries the surface properties and the lightmaps the new materials. Unattended: skink52 asked for it to be checked
without them, so the checks below are automatic; nothing here has been seen in game.

**Checks.** Per port, before writing: every written value in range (roughness 0.2-1, metalness 0-1, metalness only from a same-name CS2
material); every restored or existing normal map looks like one (averages near 128, 128, 255); every surface property is one CS2 knows;
every texture a vmat names exists. A second run changed nothing. After: every map's `lighting` build compiles the addon's materials (a
material that fails to compile fails the build). Backups of every replaced file: `C:\source1\cs2port\work\backups\pbr_ports\<addon>`.

**Found and repaired on the way.** Decal and prop vmats from an older converter whose `TextureNormal` was their `_mask` or colour
texture (ba_jail_lightsout, ba_jail_seaside), set flat; a `$bumpmap` that isn't a normal map (ba_jail_skylight offwllc_02) left flat; surface
names CS2 doesn't know (ba_jail_keimusho `stone`, mg_minecraft_multigames' own `Mwood` / `Mrock` / `Mcloth` / `Mflesh` / `Mleaves`,
ttt_island17 `iron`) renamed to CS2's.

Totals: 4192 vmats changed, 1789 surface properties set or renamed, 267 detail textures, 344 normal maps restored, 6 broken
normal maps replaced, 351 materials kept CS:GO's shine.

| Port | vmats changed | surface props | detail | normals restored | CS:GO shine | build |
|---|---|---|---|---|---|---|
| ba_jail_keimusho | 98 | 1 | 2 | 0 | 8 | pending |
| ba_jail_lightsout | 250 | 120 | 33 | 37 | 32 | pending |
| ba_jail_seaside | 359 | 133 | 43 | 43 | 40 | pending |
| ba_jail_skylight | 180 | 82 | 23 | 22 | 35 | pending |
| de_nuketown | 252 | 119 | 18 | 30 | 18 | pending |
| de_rats_1337 | 141 | 76 | 8 | 11 | 13 | pending |
| jb_mangaroons | 80 | 25 | 1 | 1 | 3 | pending |
| jb_renegade | 2 | 0 | 0 | 0 | 0 | pending |
| jb_sides_cs2 | 0 | 0 | 0 | 0 | 0 | nothing changed |
| jb_water_prison_cs2 | 54 | 35 | 2 | 3 | 6 | pending |
| jb_yeetnam | 110 | 27 | 1 | 8 | 5 | not built (no map .vpk) |
| mg_50arenas | 144 | 0 | 0 | 0 | 0 | pending |
| mg_antique_course | 60 | 15 | 0 | 3 | 4 | pending |
| mg_arcs_multigames | 99 | 2 | 1 | 0 | 3 | pending |
| mg_awp_submarine | 22 | 10 | 1 | 2 | 1 | pending |
| mg_balistic_course | 22 | 14 | 0 | 0 | 0 | pending |
| mg_bob2 | 14 | 6 | 0 | 3 | 4 | pending |
| mg_bombardment | 3 | 0 | 0 | 0 | 0 | pending |
| mg_circle_course | 5 | 3 | 0 | 0 | 1 | pending |
| mg_color_dev | 3 | 0 | 0 | 0 | 0 | pending |
| mg_color_multigames | 93 | 56 | 3 | 8 | 7 | pending |
| mg_crash_bandicoot_course | 94 | 55 | 8 | 16 | 3 | pending |
| mg_damons_headshot | 1 | 1 | 0 | 1 | 0 | pending |
| mg_draw_course | 27 | 25 | 0 | 1 | 0 | pending |
| mg_egypt_course | 7 | 2 | 0 | 0 | 1 | pending |
| mg_enjoy_multigames | 20 | 9 | 1 | 2 | 1 | pending |
| mg_faohu_course | 38 | 3 | 0 | 0 | 1 | pending |
| mg_fred_all | 6 | 3 | 0 | 0 | 1 | pending |
| mg_galaxy_course | 88 | 45 | 11 | 22 | 21 | pending |
| mg_insomnia_course | 99 | 30 | 8 | 13 | 13 | pending |
| mg_jahoukarail_2015 | 110 | 62 | 12 | 8 | 12 | pending |
| mg_kohztec_course | 102 | 33 | 1 | 9 | 0 | pending |
| mg_lego_course | 32 | 0 | 0 | 0 | 0 | pending |
| mg_mario_party | 187 | 46 | 1 | 1 | 11 | pending |
| mg_metal_course_level_2 | 23 | 0 | 0 | 1 | 0 | pending |
| mg_minecraft_adventure | 95 | 62 | 0 | 0 | 0 | pending |
| mg_minecraft_multigames | 156 | 103 | 0 | 0 | 0 | pending |
| mg_n64_goldeneye | 148 | 111 | 12 | 15 | 11 | pending |
| mg_nature_multigames | 105 | 49 | 6 | 13 | 10 | pending |
| mg_pirates | 34 | 28 | 6 | 11 | 2 | pending |
| mg_pokemon_adventure | 47 | 19 | 0 | 0 | 1 | pending |
| mg_simpsons_course | 82 | 64 | 1 | 1 | 3 | pending |
| mg_smee_tower_cs2 | 75 | 44 | 6 | 7 | 12 | pending |
| mg_super_tower | 21 | 16 | 1 | 3 | 3 | pending |
| mg_swag_multigames | 129 | 15 | 3 | 3 | 7 | pending |
| mg_yolo_multigames | 146 | 18 | 0 | 0 | 1 | pending |
| ttt_cg_skyscraper_2017 | 41 | 29 | 8 | 10 | 12 | pending |
| ttt_island17_pezversion | 110 | 59 | 33 | 20 | 16 | pending |
| ttt_minecraft | 76 | 75 | 0 | 0 | 0 | pending |
| ttt_terrortrain | 102 | 59 | 13 | 16 | 29 | pending |

mg_ski_mountain is not here (deleted: a CS2 port existed). ba_jail_lightsout, de_rats_1337, jb_renegade, mg_50arenas and mg_super_tower have no
CS:GO BSP on the PC: only their materials from CS:GO's VPK or the loose `csgo` folder were read (mg_50arenas: no surface properties known).

**To check in game** (any port): footsteps and bullet impacts on metal / wood; anything that turned shinier than in CS:GO.
