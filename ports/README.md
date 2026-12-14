# Ports

> **A ported map is not a finished map.** The pipeline gets a CS:GO map most of the way to CS2: it loads, plays and builds. It does not make it
> Workshop-ready. Every port still needs a person to load it and look: lighting and shadows, materials and shaders that did not carry over,
> skyboxes (maps with several arenas especially), collisions, map logic that CS2 handles differently, the loading screen and the Steam
> description. Multi-game and scripted maps need the most. The tools list what they could not check; they cannot see the map.

One folder per map. The live status list is `existing_ports.txt` on the PC (snapshot in [../data](../data), updated 27 Oct 2026 from skink52's status list,
which also covers other porters' maps, external ports and skink52's originals: mg_ka_heli_arena, Hellmatch, Space Racer).


**Slime JB spawn rule (noted 14 Dec 2026, not applied):** the Slime JB community's mapping guide (v1.4, Nov 2026) asks for at least
54 T and 15 CT spawns with room for the player's hull. Raw counts in our JB ports on 14 Dec: keimusho 45 / 23, lightsout 49 / 14,
seaside 43 / 28, skylight 50 / 8, mangaroons 48 / 32, sides 48 / 25, renegade 54 / 24, water_prison 60 / 16 (yeetnam's main vmap is
still an unmerged prefab). skink52's call: not worth retrofitting existing ports; keep it in mind for new JB ports.
## Published

| Map | Status | Workshop | Imported | How |
|---|---|---|---|---|
| [de_nuketown](de_nuketown/) | Published (quality is a bit low) | [3825929040](https://steamcommunity.com/sharedfiles/filedetails/?id=3825929040) | 2026-10-16 | cs2port pipeline |
| [de_rats_1337](de_rats_1337/) | Published | [3820105155](https://steamcommunity.com/sharedfiles/filedetails/?id=3820105155) | 2026-10-14 | first cleanup with the scripted fixes that became stage C |
| [mg_awp_submarine](mg_awp_submarine/) | Published | [3817816213](https://steamcommunity.com/sharedfiles/filedetails/?id=3817816213) | 2026-10-11 | manual |
| [mg_balistic_course](mg_balistic_course/) | Published | [3816960127](https://steamcommunity.com/sharedfiles/filedetails/?id=3816960127) | 2026-10-10 | manual |
| [mg_bombardment](mg_bombardment/) | Published | [3816918916](https://steamcommunity.com/sharedfiles/filedetails/?id=3816918916) | 2026-10-10 | manual |
| [mg_circle_course](mg_circle_course/) | Published | [3817732135](https://steamcommunity.com/sharedfiles/filedetails/?id=3817732135) | 2026-10-11 | manual |
| [mg_color_dev](mg_color_dev/) | Published | [3820639006](https://steamcommunity.com/sharedfiles/filedetails/?id=3820639006) | 2026-10-16 | cs2port pipeline |
| [mg_crash_bandicoot_course](mg_crash_bandicoot_course/) | Published | [3826776791](https://steamcommunity.com/sharedfiles/filedetails/?id=3826776791) | 2026-10-24 | cs2port pipeline, unattended |
| [mg_draw_course](mg_draw_course/) | Published | [3820723954](https://steamcommunity.com/sharedfiles/filedetails/?id=3820723954) | 2026-10-16 | cs2port pipeline |
| [mg_egypt_course](mg_egypt_course/) | Published | [3823331534](https://steamcommunity.com/sharedfiles/filedetails/?id=3823331534) | 2026-10-16 | cs2port pipeline |
| [mg_enjoy_multigames](mg_enjoy_multigames/) | Published | [3817075436](https://steamcommunity.com/sharedfiles/filedetails/?id=3817075436) | 2026-10-10 | manual |
| [mg_faohu_course](mg_faohu_course/) | Published | [3824326493](https://steamcommunity.com/sharedfiles/filedetails/?id=3824326493) | 2026-10-16 | cs2port pipeline |
| [mg_fred_all](mg_fred_all/) | Published (surf) | [3820745044](https://steamcommunity.com/sharedfiles/filedetails/?id=3820745044) | 2026-10-16 | cs2port pipeline |
| [mg_galaxy_course](mg_galaxy_course/) | Published | [3823405334](https://steamcommunity.com/sharedfiles/filedetails/?id=3823405334) | 2026-10-16 | cs2port pipeline |
| [mg_insomnia_course](mg_insomnia_course/) | Published | [3826811170](https://steamcommunity.com/sharedfiles/filedetails/?id=3826811170) | 2026-10-24 | cs2port pipeline, unattended |
| [mg_lego_course](mg_lego_course/) | Published | [3820524232](https://steamcommunity.com/sharedfiles/filedetails/?id=3820524232) | 2026-10-14 | first cleanup with the scripted fixes that became stage C |
| [mg_mario_party](mg_mario_party/) | Published, fixes on 17 Oct 2026 not yet republished | [3818267169](https://steamcommunity.com/sharedfiles/filedetails/?id=3818267169) | 2026-10-11 | manual |
| [mg_metal_course_level_2](mg_metal_course_level_2/) | Published | [3825813828](https://steamcommunity.com/sharedfiles/filedetails/?id=3825813828) | 2026-10-16 | cs2port pipeline |
| [mg_minecraft_adventure](mg_minecraft_adventure/) | Published | [3825226010](https://steamcommunity.com/sharedfiles/filedetails/?id=3825226010) | 2026-10-16 | cs2port pipeline |
| [mg_n64_goldeneye](mg_n64_goldeneye/) | Published (re-port 2026-10-26; texfix/probe passes 27 Oct, needs a build) | [3818260481](https://steamcommunity.com/sharedfiles/filedetails/?id=3818260481) | 2026-10-26 | pipeline (was manual) |
| [mg_simpsons_course](mg_simpsons_course/) | Published | [3827100992](https://steamcommunity.com/sharedfiles/filedetails/?id=3827100992) | 2026-10-16 | cs2port pipeline |
| [mg_smee_tower_cs2](mg_smee_tower_cs2/) | Published | [3816892618](https://steamcommunity.com/sharedfiles/filedetails/?id=3816892618) | 2026-10-09 | manual |
| [mg_yolo_multigames](mg_yolo_multigames/) | Published | [3819030057](https://steamcommunity.com/sharedfiles/filedetails/?id=3819030057) | 2026-10-12 | manual, with a large generated map script |

## Built or in progress, not published

| Map | Status | Workshop | Imported | How |
|---|---|---|---|---|
| [mg_super_tower](mg_super_tower/) | Built (in progress) |  | 2026-10-14 | first cleanup with the scripted fixes that became stage C |
| [mg_swag_multigames](mg_swag_multigames/) | Built (in progress, slow progress) |  | 2026-10-13 | manual, with a large generated map script |
| [mg_bob2](mg_bob2/) | Built (in progress; surf ramps limit playability) |  | 2026-10-16 | cs2port pipeline |
| [mg_kohztec_course](mg_kohztec_course/) | Re-ported 30 Nov 2026, built; not tested in game |  | 2026-11-30 | cs2port pipeline (autoport) |
| [mg_antique_course](mg_antique_course/) | In progress |  | 2026-10-24 | cs2port pipeline, unattended |
| [mg_jahoukarail_2015](mg_jahoukarail_2015/) | Stage C done, waiting for build | | | cs2port pipeline |
| [mg_pirates](mg_pirates/) | Stage C done, waiting for build | | | cs2port pipeline |
| [ttt_cg_skyscraper_2017](ttt_cg_skyscraper_2017/) | Stage C done, waiting for build | | | cs2port pipeline (TTT scripting: cs2mapTTT) |
| [ttt_minecraft](ttt_minecraft/) | Stage C done, waiting for build | | | cs2port pipeline (TTT scripting: cs2mapTTT) |
| [ttt_terrortrain](ttt_terrortrain/) | Built with TTT, not tested in game | | 2026-11-02 | autoport (TTT profile) |
| [ttt_island17_pezversion](ttt_island17_pezversion/) | Built with TTT, not tested in game | | 2026-11-02 | autoport (TTT profile) |
| [mg_minecraft_multigames](mg_minecraft_multigames/) | Built, not tested in game | | 2026-11-09 | autoport (parallel workers, from Briar's Dropbox) |
| [mg_nature_multigames](mg_nature_multigames/) | Built, not tested in game | | 2026-11-09 | autoport (parallel workers, from Briar's Dropbox) |
| [mg_pokemon_adventure](mg_pokemon_adventure/) | Built, not tested in game | | 2026-11-09 | autoport (parallel workers, from Briar's Dropbox) |
| [mg_arcs_multigames](mg_arcs_multigames/) | Built, not tested in game | | 2026-11-09 | autoport (parallel workers, from Briar's Dropbox) |
| [mg_color_multigames](mg_color_multigames/) | Built, not tested in game | | 2026-11-09 | autoport (parallel workers, from Briar's Dropbox) |

## Jailbreak maps (earlier ports)

| Map | Status | Workshop | Imported | How |
|---|---|---|---|---|
| [ba_jail_keimusho](ba_jail_keimusho/) | Ported; 31 Oct fixes awaiting build/test | Crycelia | 2026-10-07 | Valve importer + Hammer |
| [ba_jail_lightsout](ba_jail_lightsout/) | Ported, with added scripted features (jailbreak map) |  | 2026-10-01 | manual; the environment prefab was too heavy to collapse in Hammer, so its contents were pasted in with Paste Special |
| [ba_jail_seaside](ba_jail_seaside/) | Ported, with added scripted features (jailbreak map) |  | 2026-08-24 | manual |
| [ba_jail_skylight](ba_jail_skylight/) | Ported, with added scripted features (jailbreak map) |  | 2026-08-30 | manual |
| [jb_mangaroons](jb_mangaroons/) | Imported and worked on (jailbreak map, Aug-Sep 2026) |  | 2026-08-22 | manual |
| [jb_renegade](jb_renegade/) | Imported and worked on (jailbreak map, Aug-Sep 2026) |  | 2026-08-30 | manual |
| [jb_sides_cs2](jb_sides_cs2/) | Imported and worked on (jailbreak map, Aug-Sep 2026) |  | - | manual |
| [jb_water_prison_cs2](jb_water_prison_cs2/) | Ported, with added scripted features (jailbreak map) |  | 2026-09-20 | manual |
| [jb_yeetnam](jb_yeetnam/) | Imported (main map is still prefab references) |  | 2026-08-28 | manual |

## Dropped

| Map | Status | Workshop | Imported | How |
|---|---|---|---|---|
| [mg_50arenas](mg_50arenas/) | Ported 13 Oct 2026, not published: a CS2 port by someone else exists |  | 2026-10-13 | manual, with a generated map script |
| [mg_ski_mountain](mg_ski_mountain/) | Deleted: a CS2 port already existed |  | - | cs2port pipeline |

## Other entries in existing_ports.txt

- Other porters: **briar** (mg_kirbys_brawl [3819068027](https://steamcommunity.com/sharedfiles/filedetails/?id=3819068027), awp_multigames
  [3819078634](https://steamcommunity.com/sharedfiles/filedetails/?id=3819078634), trains_detach [3822860582](https://steamcommunity.com/sharedfiles/filedetails/?id=3822860582),
  mg_skilled_or_lucky_multigames [3824333747](https://steamcommunity.com/sharedfiles/filedetails/?id=3824333747); in progress: mg_piratewars_2012, mg_truck_wars,
  mg_savethebacon_course, mg_ipods_all_in_one) and **ninja chris** (mg_tomgreens_allinone_v2, waiting).
- skink52's originals, not ports: **mg_ka_heli_arena** ([3808594398](https://steamcommunity.com/sharedfiles/filedetails/?id=3808594398)),
  **Hellmatch CS2** ([3821892329](https://steamcommunity.com/sharedfiles/filedetails/?id=3821892329), unlisted),
  **mg_space_racer** ([3821296722](https://steamcommunity.com/sharedfiles/filedetails/?id=3821296722), unlisted).
- `[ext. port]` / `[ext. original]` lines are CS2 maps by other people (serpentis temple, acrophobia, damon's headshot arena, mg_50arenas, lego multigames,
  ski mountain, surf_ski_2, dr_arctic, deathrun playground, deathrun civilisation, bounce, and the Workshop sweep of 24 Oct). They're never changed by the tools.
