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
  16 HUD copies with `observable 0`, TTT script 1.2.2 with its layout and styles, the nav seeds of 20 Dec (10, nothing else was changed then). **Open:** no light probe volume covers the inside of the train (the 17 there are at the windows):
  `mapsanity` says players and weapons may come out dark. Look at it in the game; `tools/probecover.py` does not cover it.

## Open / to check

- Check the automatic skybox split: 30 nodes moved, box 995 23 -440.5 .. 1362 975 -308.5.
- 1 texture has no source (WHY MISSING in `maps/ttt_terrortrain_cleanup_report.txt`).
- Overlay materials not converted: `de_train/train_security_decal_01`, `decals/milswitch001`–`003`. Two `train_security_decal_01` overlays sit on func_doors and won't show.
- 7 non-box sky brushes weren't rebuilt as moondomes.
- Face scales fixed but texture coordinates not rewritten for `nature/water_canals_water2`.
- In game: vis pop-in, 1 flickering light style, light brightness against CS:GO, 151 physics props (`physpush` if pushes feel wrong), split triggers feeding counters.
