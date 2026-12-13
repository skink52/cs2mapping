# mg_damons_headshot

| | |
|---|---|
| Status | Compiled 13 Dec 2026 18:17 (full build with lighting after the pbr surface values / surface properties / detail textures, autoport `built`, 285 compiled 0 failed); not seen in game, skink52 to review |
| Original | mg_damons_headshot_b2 by Damon ([CS:GO Workshop 1738856638](https://steamcommunity.com/sharedfiles/filedetails/?id=1738856638)) |
| Other CS2 versions | Damon's own [MG Damons Headshot](https://steamcommunity.com/sharedfiles/filedetails/?id=3090078601) (2023; comments report it broken); community `mg_damons_headshot_contest` ([3564683826](https://steamcommunity.com/sharedfiles/filedetails/?id=3564683826), [3479131532](https://steamcommunity.com/sharedfiles/filedetails/?id=3479131532)). Ported anyway at skink52's request. |
| Imported | 2026-12-13 |
| How | autoport (stages A-D), then the logic below by hand |

Headshot-only arena map. Players spawn unarmed in two spawn rooms. At round start the map picks one of 14 weapons and one of 7 arenas
(sonic, rooftop, kirby, massive, parking, sa2, or a "spawn battle" in the spawn rooms). At 8 s everyone is teleported to their side of the
chosen arena, where a trigger strips them and gives a knife and the round's weapon. One of six songs plays. Cvars:
`mp_damage_headshot_only 1`, bunnyhopping, `sv_airaccelerate 150`, no stamina cost, `mp_freezetime 0`. Fall damage is off after the spawn rooms.

Source BSP: SteamCMD `workshop_download_item 730 1738856638` (a zip holding `mg_damons_headshot_b2.bsp`), kept in
`bspsrc-windows\mg maps\_dl_1738856638\`. Autoport needs the path plus `mg_damons_headshot_b2=mg_damons_headshot`: given the bare name with a
rename it finds no map (`autoport.py` drops a name that is also a rename key before resolving).

## History

- 2026-12-13: ported. Autoport held it for 2 missing and 3 unknown; then by hand (`scripts/dh_logicfix.py`, the vmap edit, and the
  io script's new sections; backup `mapbackup` pin "autoport output before logic fixes 13 Dec"):
  - **Round weapon.** `logic_case_weapon` added `weapon_<x> 1` to `weapon_equip` with AddOutput; CS2 ignores weapon keys added at run
    time. The case now sends `Weapon_<x>` to the script, and the 14 weapontriggers send `Equip`: strip, knife, the round's weapon
    (`weapon_equip` was Use Only + Strip First).
  - **Arena teleports.** `random_arena_case` set the teleporters' `target` with AddOutput (gone in CS2), and the teleporters were enabled at
    8.05 s with everyone standing inside them (CS2 doesn't teleport players already inside an enabled trigger). The case sends
    `DestT_<dest>` / `DestCT_<dest>`; `TeleOn` (8.05 s) / `TeleOff` (spawn battle) have the script teleport each T / CT touching their
    teleporter box (CS:GO brush bounds) to the destination with its angles and no velocity, every tick, for the rest of the round, as the
    CS:GO trigger_teleport did.
  - **Spawn battle.** The spawn-room weapontrigger is enabled with everyone inside it: renamed `weapontrigger_spawn` (it starts disabled,
    the arena ones enabled), `SweepEquip` 0.05 s after the Enable equips everyone inside, and both trigger names are disabled 1 s later, as
    the first touch did in CS:GO.
  - **Fall damage.** `!activator SetDamageFilter falldmgoff` (all but fall) kept, plus `NoFall`: the script aborts fall damage for that
    pawn until it respawns.
  - **Round reset.** The logic_auto's OnMapSpawn fires every round start in CS2 (skink52), so it still drives the round. At round start the
    script also puts the triggers back (arena weapontriggers on, spawn one off, teleporters off; no-ops when CS2 respawned them) and
    stops the songs at round restart. (A first version also ran the round setup itself if no pick arrived; dropped once that was settled.)
  - `pclocal apply` after stage D put the stage C io script back over the edited one (REVIEW.md now warns); rebuilt the same day.
  - First build: one resource failed to load, `materials/metal/hr_metal/inferno/metal_a_color_psd_10dd4fee.vtex_c`. It comes from CS2's own
    stock `materials/dev/dev_water2.vmat` (no `g_tColor`, and a texture CS2 doesn't ship), used on the func_water surface (5540..7568,
    -960..-448). `assets` leaves stock materials alone, so it was swapped by hand to `anubis/anubis_water_canal` (backup pin "before
    dev_water2 swap 13 Dec") and rebuilt. Steam description rewritten (the generated one listed push pads and water only).
  - Second build: the texture still failed to load, from CS2's own stock inferno bookshelf (`models/props/de_inferno/hr_i/book_shelf_a`,
    its `metal.vmat`), which the map uses as a prop. Valve's asset, so it is in autoport's `BUILD_NOISE` now and the map was accepted.
    `ExtrudeReplaceHull` lines are the func_water (harmless, cs2-gotchas).
  - Removed: the map's `Falldmg Disabled` server command (not a command), the pipeline's `sv_airaccelerate 2000` (it raced the map's
    150), and the two `mat_comon_006` overlays (the material wasn't packed in the CS:GO BSP, so they never drew).
  - `prop_dynamic_glow` (two rope ladders in the rooftop arena, white glow to 1024 u) → `prop_dynamic` `glowstate 3`, `glowcolor 255 255 255`,
    `glowrange 1024`.
  - **Lighting.** `lightcal` against the compiled CS:GO lights: 43 matched, median ×1.00, none more than 2× off (12 not in the light
    list left as imported). Sun 320 `255 254 232`, ambient `181 202 213`, sky131 rebuilt from the six faces. Exposure 0.7-1.7 / speed-up 0.1
    from the CS:GO tonemap logic_auto; `cc_dust` lookup table in the master vpost. The map had no cubemaps and only 5 small probe
    volumes, so `probefill` + `probedetail` added volumes over the play space (players and weapons were lit by vrad's ambient samples in
    CS:GO everywhere). The two scrolling materials (`water_scroll1` −1,0 /s, `road3_arrow` 0,2 /s) match CS:GO's speed and direction but
    are unlit (the only shader that scrolls).
  - **Surface values** (new `pbr` pass, 13 Dec, lighting rebuild after it). 111 ported materials had CS2's default roughness 0.5 and
    flat normals. Now: 4 matched a CS2 material by name (dumpster, acvent01, pipeset08d_128_001a, dust_kasbah_windows_01), 51 took their
    `$surfaceprop` family's CS2 median, 56 had no match and got the importer's 0.96. 26 kept CS:GO's `$envmap` / `$phong` shine as lower
    roughness (the airride boxes 0.75, metal gibs and shadowstarref 0.30), 2 as a per-texel mask (venice_brick_ground_1b,
    tile_floor01); 34 `$bumpmap`s restored. Nothing made metallic. Originals backed up in
    `C:\source1\cs2port\work\backups\mg_damons_headshot_pbr_20261213`. blend_sandhighway_01 (two layers) left as it was at first; the second run gave it per-layer roughness (concrete / dirt 0.96).
    Second run (pbr part 2): 50 materials got their CS:GO surface property back (footsteps, impacts, bullet penetration), 5 brush
    materials their noise / concrete detail texture. Then a full build.

## Open / to check

- Nothing seen in game. Check: a round per arena (teleport, weapon given, facing), the spawn battle (everyone armed), round 2 onwards
  (weapon and arena picked again), headshot-only damage, no fall damage, music.
- `!activator AddOutput solid 4` on the spawn-room triggers was left; CS2 rejects it ("bad string"). Its purpose in CS:GO is unknown.
- `mp_roundtime 10` and `mp_solid_teammates 0` are the pipeline's round defaults; the CS:GO map set neither.
- The scrolling road arrows and water are full bright, not lit.
- Surface properties: walk / shoot a few surfaces (metal, wood, brick) and listen. Surface values (pbr): look for anything that turned too shiny or too flat against CS:GO, mainly the airride boxes and buildings and tile_floor01.
- Loading-screen images: none yet.
