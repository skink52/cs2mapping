# mg_smee_tower_cs2

| | |
|---|---|
| Status | Published |
| Workshop | [mg_smee_tower_cs2](https://steamcommunity.com/sharedfiles/filedetails/?id=3816892618) |
| Original map | Mathijs (CS:GO port by WriteX) |
| Imported | 2026-10-09 |
| Map last changed | 2026-10-17 |
| How | manual (Valve importer + post_import_cleanup.py) |

The first mg map in this batch of ports. The source BSP was already named `mg_smee_tower_cs2.bsp`.

## History

- 2026-12-22: **coffee table break pieces**: `tablecoffee_damage_a01/a02` exist nowhere (not in CS:GO either), so `tablecoffee.vmdl` now breaks into CS:GO's generic wood chunks (`models/gibs/wood_gib01a-e`). Assets compiled; not seen in game, not uploaded.
- 2026-10-10: decal materials converted to `csgo_static_overlay` with `vmat_to_overlay.py` (mask keyed from the most common border colour, softened for blood decals).
- 2026-10-17: two-level radar split at z 2560: `"default"` (top of the tower, T spawn) with `mg_smee_tower_cs2_radar_psd`, and `"lower"` (ground, yard and tower stairs) with `mg_smee_tower_cs2_lower_radar_psd`. Loading text "Original map by Mathijs / CS:GO port by WriteX / Ported to CS2 by skink52". Both radar images were compiled the same morning.
- 2026-11-14: water cut into ≤384-u pieces (`watersplit`) and rebuilt, then **undone the same day**: the compiler's func_water "Failed to create physics hulls" warning, which the cut was meant to remove, turned out to be harmless (water with it works in game). vmap restored from `.bak_watersplit_20261114_*` and rebuilt entities-only; the cut version is kept as `.bak_prerevert_*`.

## Import report

(`post_import_cleanup.py` report in this folder)

- Textures - fully missing, no source found anywhere: 15

## Open / to check

- Check in game that the radar switches between the two levels.
