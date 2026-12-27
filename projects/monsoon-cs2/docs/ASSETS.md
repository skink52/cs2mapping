# mg_monsoon: models and materials

First our own models and materials of overhaul 7, then the converted Garry's Mod Workshop models, the weapons and the world look of overhaul 2.

## Overhaul 7: new and rebuilt (gen 11, 22-23 Dec 2026)

Built and checked offline; being compiled now, not seen in CS2. All made in code: no downloaded or traced mesh or picture, but for the Valve pictures and meshes named below; some also use CS2 materials by reference. Paths: `models/mv/<name>/<name>.vmdl` unless given.
"Switch" brings the old state back; **b** = read when the models are built, **m** = when the map is made.

| Models | What | Built by | Switch |
|---|---|---|---|
| `karst_shrub_a`, `karst_shrub_b`, `karst_tree` | 60 plants on the karst towers; one shared material | `p_karst.py` (`build_all_props.py`, then `python p_karst.py`), placed by `mv_karst.py` | `MV_KARST_V2=0` m |
| `creeper_curtain_a`, `creeper_curtain_b` | creepers on the walls | `p_walls.py`, placed by `mv_wallevents.py` | `MV_WALL_R7=0` m |
| `rubber_tree`, `rubber_tree_b`, `bamboo_clump` | new crowns; the second rubber tree is new | `p_crowns.py` through `p_jungle.py` | `MV_FOLIAGE_R7=0` b, m |
| `lobby_ct_{bags,bags_n,overhead,door,board,commo,pegs,stack,shelf}`, `lobby_t_{frame,overhead,mouth,board,signals,hammock,pegs,stack,shelf}` | the two briefing rooms; LOD0 only | `p_lobby.py`, art `mv_lobby_art.py`, placed by `mv_lobby.py` | `MV_LOBBY_R7=0` m |
| 22 `vg_*` | story scenes: 19 merged set models, two packs and an ammo can; own LODs | `p_vignette.py` (not in `build_all_props.py`), placed by `mv_vignette.py` | `MV_VIGNETTE=0`, `MV_VIGNETTE_SKIP=<scene ids, as C4,V1>` m |
| `m2_gun`, `m3_tripod`, `m63_mount` (new), `dshk_gun`, `dshk_mount`, `quad50_mount`, `quad50_gun`, `m60_gun`, `pk_gun` | rebuilt guns, 4 LODs. Placed: the M2 on the M63 and the quad .50. Not placed: M3, DShK (no room at the temple), M60, PK | `p_guns2.py` through `p_guns.py` | `MV_GUNS2=0` b, m; which are placed: `MV_OURS` m |
| `howitzer_m102`, `howitzer_m102_gun`, `rocket_tripod`, `rocket_rail`, `rocket_122`, `shell_105`, `shell_105_dyn`, `ammo_rack_105`, `rocket_crate`, `ammo_crate` | rebuilt artillery and stores. The M102 stands on the map only with `MV_OURS=m2,howitzer`, as in the PC's build | `p_arty2.py` through `p_arty.py` and `p_base.py` | `MV_GUNS2=0` b |
| hooches, `camp_hut`, `school`, `well`, `shrine`; farm props from `rice_basket` to `sampan_open` | rebuilt village | `p_village_tv.py`, `p_village_farm_tv.py` | `MV_TV_VILLAGE=0` b |
| cans, drums, packs, signs, racks, `conex`, `latrine`, `gp_tent` ... | rebuilt base clutter | `p_base_tv.py` | `MV_TV_BASE=0` b |
| `truss_span`, `bridge_pier`, `french_bunker`, `checkpoint` | rebuilt bridge | `p_bridge_tv.py` | `MV_TV_BRIDGE=0` b; collision of pier and school `MV_TV_COLLISION=1` b |
| `khmer_*`, `fallen_blocks`, `lintel_fallen`, `naga_balustrade` | rebuilt too, but **placed nowhere** since overhaul 5 | `p_temple_tv.py` | `MV_TV_TEMPLE=0` b |
| `camo_net` | hanging net with a real mesh; one of the two nets named so, `MV_TV_NET=1` b brings the other | `p_village.py` | `MV_PERIM_NET=0` m: no spawn nets |
| `c123_fuselage`, `c123_wing`, `c123_engine` | the wreck at E; run `hull_fit.py fit c123_engine` after every build | `p_veh_c123.py`, `p_veh_engine.py` | `MV_OLD_VEHICLES=1` b |
| `heli_hip*`, `rotor_*`, `tailrotor_*`, `wreck_hip`, `wreck_huey`, `m113_hulk`, `truck_wreck`, `pbr_wreck` | our own vehicles, rebuilt but **off** | `p_veh_*.py` | named in `MV_OURS` m: `design/monsoon_join/VEHICLES.md` |
| 23 `foliage_lod/<name>` (stock plants, palms, vines, roots), `*_fol<k>_lod3d` steps in 14 of ours | far LODs. The 23 are **Valve's meshes, decompiled and wrapped**, on the same materials. In the PC's data of `3cbb415` only 12 of ours have them: not `rubber_tree`, `bamboo_clump`; the tool does not know `rubber_tree_b` | `lod_foliage.py`, swapped in by `mv_foliage_lod.py` | `MV_FOLIAGE_LODS=0` b, m (m: the 23 only; ours: `lod_foliage.py --drop`) |
| `stock_lod/<name>` (12 more stone pieces) | as above for stone; only placed once built and audited | `lod_banyan.py --stock2` | `MV_STOCK_LODS2=0` m |
| `<name>_qN` meshes in our heavy props | better far LODs | `mv_lodfar.py --write` | `MV_LODFAR=0` b |
| `fx/mv_crater`, `fx/mv_muzzle`, `fx/mv_flare_t`, `fx/mv_flare_ct` | combat effects | `mv_combatfx.py models` | `CONFIG.CFX` in the script |

| Materials | What | Written by | Switch |
|---|---|---|---|
| `mv_vista_{foot,drift,storm,rain,glow,far,ridge}` | mist, storm and painted far range of the 3D skybox | `make_sky.py` / `mv_vista.py` | `MV_VISTA=0`, or `MV_VISTA_<part>=0`; brightness `MV_VISTA_ROCK` 0.7, `MV_VISTA_FAR` 1 |
| `overlay_ground_nf_plants`, `overlay_ground_nf_soil` (pictures `mv_nf_*`) | weeds, scraps and trodden soil at the foot of things: world meshes, no props | `p_nearfield.py`, `mv_nearfield.py` in `make_map.py` | `MV_NEARFIELD=0` m |
| `mv_ground_bank` | earth banks of the rocket pits | `mv_vignette.py` in `make_map.py` | `MV_VIGNETTE=0` m |
| `models/mv/tile/mv_bamboo_aged`, `models/mv/tile/mv_camonet` | culms of the T palisade; the nets | `mv_tiles.py perim` | - |
| `mv_fall_{tongue,strand,spray_0,spray_1,lit}` and the rest of `mv_fall_*` | the new fall, from Valve's cascade and foam pictures | `mv_waterfall.py materials` | `MV_FALLS_V2=0` b, m |

Triangles, sizes and pictures: `design/models/*/REPORT.md`; rounds 7 A-G: `design/monsoon_r7/`. Build order: [BUILD.md](BUILD.md).

## Garry's Mod Workshop models

Models taken from the GMod Workshop where they beat the procedural props of DESIGN.md 4.1. Catalog: `tools/gmod_assets.json`;
tool: `tools/gmod_assets.py`; machine-readable result: `out/gmod_models.json` (`{name: {model, bounds, tris, replaces, credit,
pivot, attach, ...}}`). **Wired into the map on 12 Nov 2026 through `tools/mv_models.py`** (one table: logical name -> converted
model or procedural fallback, pivots, seats; exported to `layout.json` `models` for the script). In use on 22 Dec 2026 (`design/mapgen_cloud/base`): `hip_upper`,
`hip_rotor`, `hip_tail`, `dshk_tripod` + `dshk_gun`, `heli_wreck` (as the prop_dynamic
twin `heli_wreck_dyn.vmdl` that `mv_models.ensure_dyn()` writes), `m113`, `m35`, `ural`, `m151`, `gaz69`, `zpu4`,
`comm_station`, `nva_ammo_case`, `nva_ammo_case_open`, `sandbag_cover`, and the `rs_*` foliage except the rejected two and `rs_hedge`. **No longer placed with the
PC's settings:** `m101*` and `m2_*` (ours stand there, `MV_OURS=m2,howitzer`). Known to the map code but on no pad or road of that map: `hip_slick`, `pbr`, `t54`, `bm21`. Not used
(reasons in `mv_models.UNUSED`): `hind`, `huey`, `lssc_boat`, `pbr_mcv`, `m114_howitzer`, `m40_rr`, `m60_gun`, `mortar_m1`,
`rocket_grad`, `skyraider`, `tent_gp` (our `gp_tent` kept), `wood_tower` (our `guard_tower` kept), `sandbag_fort` (one convex hull:
its roofed inside would be an invisible solid), `w_*`. Seat, door-gun, pod and hub numbers of the Mi-8 were measured from the
converted SMDs and are in `mv_models.HELIS`.

**How far this was checked:** those in use are compiled as part of the map since 12 Nov 2026; no in-game look per model is recorded. The notes on each come from a software render of the written SMDs and vmats (`out/gmod/view/<name>.png`,
contact sheets `out/gmod/view/_sheet1..3.png`).

**Licence position:** almost everything good on the Workshop for this theme is a port from a commercial game. That is acceptable
for the private server; it is a blocker for a Steam Workshop release of the map. The "rip" column says which. Only the
Neiremberg props (tent, tower) and the small helicopter wreck have no stated commercial source, and none of them carries an
explicit licence. For a Workshop release keep the procedural props, or ask the authors.
**Risk rating per asset** (do not ship / attribution needed / ok, the GMod player models included) and what `MV_NO_EXT=1` does and
does not remove: [WORKSHOP_COMPLIANCE.md](WORKSHOP_COMPLIANCE.md#rip-risk-per-asset).

## Pipeline

```
python -I tools/gmod_assets.py fetch   [--only id,id]     SteamCMD anonymous, workshop_download_item 4000 <id> -> out/gmod/<id>/x/
python -I tools/gmod_assets.py list    <id> [--grep rx] [--stats | --bones]
python -I tools/gmod_assets.py convert [--only name,..] [--force]
python -I tools/gmod_assets.py view    [--only name,..]   out/gmod/view/<name>.png (front-left, rear-right, side, top)
python -I tools/gmod_assets.py report                     out/gmod_models.json
python -I tools/gmod_assets.py prune   [--gma]            frees disk (unused extracts, unused model files, rejected outputs)
```

- Download: SteamCMD with `+force_install_dir out/gmod/_steam` (its own `appworkshop_4000.acf`, deleted before each item, so the
  "Success, then the files vanish" re-download trap of `docs/creation/gmod-playermodels.md` cannot bite). The archive (`.gma`, or
  the legacy LZMA `.bin`) is extracted with `create/playermodels/gma.py` (`models/` and `materials/` only) and then deleted.
- Convert: `create/mdl2cs2.py` per item (bind pose, `csgo_complex` vmats with colour / normal / roughness / alpha test, PNGs up to
  2048, LOD1-4 from `lod_decimate.py`, one convex hull, `--plain-mat` so the source textures are kept as they are). Output:
  `out/addon/models/mv/ext/<name>/` and `out/addon/materials/models/mv/ext/<name>/`.
- Added by `gmod_assets.py` on top of mdl2cs2:
  - `split` + `pivot`: one model per bone group, a group's origin moved onto its bone (rotor hubs), the old position recorded as `pivot`.
  - `origin_xy_bone`: whole model's origin put under a bone (the rotor mast), z on the ground.
  - `parts`: MDLs the GMod addon assembles in lua (carriage + wheels + traverse ring) welded into one model at the lua offsets;
    hull and LODs rebuilt. The lua was read as text only (`ENT.YawPos`, `ENT.TurretPos`).
  - `ground`: origin kept in x/y where the addon has it (the pivot), lowest point on z 0; `source_origin_z` says how far it was lifted.
  - `hulls N`: N convex hulls (slabs along the long side) instead of one, for fuselages and vehicles.
  - `matsub_of`: a variant shares another item's materials.
- Downloaded files are untrusted: every Python step that parses them runs with `-I`, nothing in the download folders is run, lua is
  only read as text.
- Re-converting an addon whose extract was pruned: `fetch --only <id>` first.

## Conventions of every converted model

- Scale 40 units per metre (true size; the addon's inch scale x 1.016, others by a real length). `+X` is the nose / muzzle / front,
  `+Z` up. Origin on the ground (z 0) under the model unless stated. Bounds below are mins..maxs in units.
- Vehicles and props are `static_prop_model` (prop_static); helicopter parts, gun parts and the rocket are written `--dynamic`
  (no archetype, prop_dynamic).
- Foliage (`rs_*`) carries a convex hull like everything else: place it non-solid.

## The T helicopter: `hip` (Mi-8, Gredwitch pack 2165664559)

Origin: on the ground under the main rotor mast, nose +X (same convention as `p_heli.py`). Fuselage 741 u long (18.5 m), 163 u
to the cabin roof, wheels on z 0. The cabin door is open on the left (+Y) side with a door gun in it.

| Model | Replaces | Bounds | LOD0 tris | Place at (in the body's space) |
|---|---|---|---|---|
| `hip_upper` | `heli_hip_gun` | -517,-134,0 .. 224,136,163 | 24663 | origin; gunship: 6 UB-16 rocket pods on outriggers, 2 door guns + tail gun |
| `hip_slick` | `heli_hip` | -517,-96,0 .. 224,98,163 | 13827 | origin; no pods / outriggers, left door gun only; shares `hip` materials |
| `hip_rotor` | `rotor_hip` | -383,-372,-6 .. 416,418,36 | 2136 | **(0, 0, 149.5)**: origin on the hub, spin about Z. 5 blades, radius about 420 u, static droop |
| `hip_tail` | `tailrotor_hip` | -65,0,-75 .. 74,8,50 | 659 | **(-513.2, 22.2, 157.3)**: origin on the hub, spin about Y. On the left (+Y) side of the fin, radius about 75 u |

Source bones (kept in `models/mv/ext/hip/hip_skeleton.json`, positions in the body's space): `main_rotor`, `tail_rotor`, `door_l`
/ `door_r` (84, +-46, 32), `gun_l` (119, 47, 62), `gun_r` (118, -43, 62), `gun_b` (-117, 1, 57) tail gun, `left_rockets` /
`right_rockets` (16, +105 / -102, 34), `wheel_f` (128, 1, 12), `wheel_l` / `wheel_r` (-45, +84 / -82, 22). Rounded; the json is exact.
Source body groups (chosen at convert time, catalog `bodygroups`): Rotor (0 blades, 1 blurred disc, 2 off), RightMG / LeftMG /
BackMG, RightPil / LeftPil (outriggers), RightRocket1-3 / LeftRocket1-3, RightVZU / LeftVZU, Number1 / Number2 (tactical number
digits), doors. The procedural `heli_hip` is longer (871 u, HIP_K scaled): seat offsets in the script CONFIG need re-measuring.

Also converted, same layout: `huey_upper` (UH-1 gunship with M60s, rocket pods and nose turret, USMC medevac markings; 89980 tris,
heavy) with `huey_rotor` at (0, 0, 98.7) and `huey_tail` at (-281.0, 5.2, 119.5); `hind_upper` (Mi-24A, 124040 tris, desert
camouflage, not in theatre in period: optional) with `hind_rotor` at (0, 0, 180.0) and `hind_tail` at (-494.7, -24.6, 197.0).

## Converted models and what each should replace

Rip key: BC2V = Battlefield Bad Company 2 Vietnam, RS = Rising Storm, CoD4 = Call of Duty 4, MCV = Military Conflict: Vietnam,
mixed = pack of ports from several commercial games.

| Model (`models/mv/ext/<name>/<name>.vmdl`) | Replaces (DESIGN 4.1) | Bounds (units) | Real size | LOD0 tris | Origin / notes | Source id | Rip |
|---|---|---|---|---|---|---|---|
| `m101` | `howitzer_m102` (carriage) | -150,-69,0 .. 42,66,71 | 4.8 m trails spread | 5701 | M2A1 / M101 105 mm: split trails, wheels, top carriage, shield. Origin = traverse pivot on the ground. Trails to -X | 1391460275 | mixed |
| `m101_gun` | `howitzer_m102_gun` | -40,-9,-17 .. 99,9,18 | 3.5 m | 1376 | cradle + barrel, origin = trunnion; goes at **(-18.7, 0, 40.2)** on `m101`; pitch about Y | 1391460275 | mixed |
| `m2_tripod` | `m3_tripod` | -31,-23,0 .. 33,28,63 | 1.6 m high | 984 | tall AA-style tripod; pintle top at z 62.9 | 1391460275 | mixed |
| `m2_gun` | `m2_gun` | -29,-7,-5 .. 45,20,6 | 1.83 m | 4562 | M2HB with ammo box and belt, origin = pintle; goes at **(0, 0, 62.9)** on `m2_tripod` | 1391460275 | mixed |
| `dshk_tripod` | `dshk_mount` (was `dshk_wheeled`) | -27,-31,0 .. 18,31,50 | 1.25 m high | 766 | welded angle-iron stand with traverse head (improvised mount, not the wheeled Kolesnikov) | 1391460275 | mixed |
| `dshk_gun` | `dshk_gun` | -25,-4,-5 .. 48,15,15 | 1.83 m | 5991 | DShK with ammo can, origin = pintle; goes at **(-4.1, 0, 48.8)** on `dshk_tripod` | 1391460275 | mixed |
| `m60_gun` | `m60_gun` (door mount) | -45,-3,-6 .. 4,8,6 | 1.2 m | 21111 | origin at the bipod near the muzzle, not mid-gun: for a pintle offset it by about (+22, 0, 0). Heavy for its size | 1391460275 | mixed |
| `mortar_m1` | new | -17,-24,0 .. 17,13,50 | 1.25 m | 2413 | 81 mm mortar, baseplate + bipod + tube; tube leans to -Y?: check the view before placing | 1391460275 | mixed |
| `rocket_grad` | `rocket_122` | -58,-2,-2 .. 58,2,2 | 2.9 m | 48 | full-length 9M22 (ours is the 1.9 m Grad-P round); low poly, origin at the centre, nose +X | 127682564 | CoD4 |
| `bm21` | new (rocket battery dressing) | -135,-48,0 .. 160,48,120 | 7.4 m | 16872 | Ural-375 BM-21, launcher fixed forward. Out of period for 1968 (fine as a parked hulk) | 127682564 | CoD4 |
| `ural` | `truck_wreck` (T side) | -154,-49,0 .. 141,49,98 | 7.4 m | 13208 | Ural cargo truck | 127682564 | CoD4 |
| `zpu4` | new (T AA position; could stand in for `quad50_mount`) | -97,-37,0 .. 70,37,75 | 4.2 m | 6848 | ZPU-4 on its carriage, one piece (no separate gun part) | 127682564 | CoD4 |
| `m35` | `truck_wreck` (CT side) | -138,-57,0 .. 141,57,122 | 7.0 m | 14419 | M35 2.5 t, body only: **wheels are separate MDLs and were not merged (no offsets in the addon)**; use as a hulk on blocks or add wheels | 1671748726 | CoD BO / BC2V |
| `m113` | `m113_hulk` | -99,-51,0 .. 95,53,130 | 4.9 m | 26544 | intact M113 with antennas and M2; two glass materials came out flat grey | 3366544842 | likely |
| `pbr` | `pbr_wreck` | -183,-70,0 .. 196,70,159 | 9.5 m | 24200 | PBR Mk II with twin .50 tub and canopy, intact | 740797619 | BC2V |
| `pbr_mcv` | `pbr_wreck` (alternative) | -235,-86,0 .. 266,86,190 | 12.5 m | 23974 | larger, more detailed PBR; about 30 % over real length: rescale with `scale` 0.78 if used | 3677941897 | MCV |
| `lssc_boat` | new (river boat) | -210,-82,0 .. 197,82,195 | 10.2 m | 8650 | Light SEAL Support Craft | 3677941897 | MCV |
| `t54` | new (PAVN camp) | -134,-73,0 .. 250,73,137 | 9.6 m with gun | 23129 | T-54 with DShK, NVA markings | 740797619 | BC2V |
| `m151` | new (firebase) | -80,-41,0 .. 63,42,60 | 3.6 m | 8535 | M151 MUTT | 740797619 | BC2V |
| `gaz69` | new (PAVN camp) | -85,-38,0 .. 74,38,78 | 4.0 m | 10827 | GAZ-69 | 740797619 | BC2V |
| `skyraider` | new (crashed aircraft; no C-123 exists on the Workshop) | -274,-305,0 .. 198,305,213 | span 15.3 m | 66306 | A-1J, gear down, intact, SEA camouflage; heavy | 1923196118 | likely |
| `heli_wreck` | `wreck_huey` | -217,-270,0 .. 217,309,147 | 14 m scatter | 3939 | burnt light-helicopter hulk with scattered boom pieces; long axis is Y | 887209835 | unknown |
| `m114_howitzer` | new (battery dressing) | -135,-103,0 .. 120,103,171 | 6.4 m | 25756 | M114 155 mm, barrel elevated, one piece | 3677941897 | MCV |
| `m40_rr` | new (bunker / perimeter) | -53,-29,0 .. 91,29,52 | 3.6 m | 8810 | M40 106 mm recoilless rifle on its mount | 3677941897 | MCV |
| `comm_station` | `radio_prc25` at the TOC / `plot_table` radio | -42,-23,0 .. 42,22,81 | 2.1 m | 7486 | crate with radio sets and whip antenna | 740797619 | BC2V |
| `nva_ammo_case` | `ammo_crate` (T) | -16,-35,0 .. 15,36,15 | 1.8 m | 636 | long axis is Y | 740797619 | BC2V |
| `nva_ammo_case_open` | `rocket_crate` (T) | -28,-35,0 .. 15,35,40 | 1.8 m | 860 | lid open, empty | 740797619 | BC2V |
| `tent_gp` | `gp_tent` | -230,-195,0 .. 230,195,176 | 11.5 x 9.7 m with guy ropes | 1592 | closed GP tent, one window; ours has an interior, this one does not | 933819302 | unknown |
| `wood_tower` | `guard_tower` | -134,-84,0 .. 195,81,380 | 9.5 m high | 1825 | log palisade tower with thatch-plank roof; low texture resolution, reads medieval: second choice | 944539940 | unknown |
| `sandbag_fort` | new (fighting position) | -65,-52,0 .. 65,57,101 | 3.2 m | 17000 | sandbag walls on a timber frame with a sandbagged roof | 1920174934 | mod |
| `sandbag_cover` | new (curved low wall) | -70,-43,0 .. 72,42,46 | 3.5 m | 9280 | horseshoe of sandbags | 1920174934 | mod |
| `rs_elephant_grass` | `elephant_grass_a` | 4 m patch, 1.2 m high | | 3551 | short for elephant grass: scale 2-2.5 x when placing | 1978220591 | RS |
| `rs_grass_set` | `elephant_grass_b` (or ground cover) | 2.9 m patch, 0.8 m high | | 1219 | | 1978220591 | RS |
| `rs_bamboo_bundle` | `bamboo_clump` | 7.6 m wide, 8.1 m high | | 11230 | the best foliage piece | 1978220591 | RS |
| `rs_bamboo_wall` | `bamboo_fence` (as a thicket, not a fence) | 3.5 m wide, 3.1 m high | | 935 | dense bamboo screen | 1978220591 | RS |
| `rs_jungle_tree` | `rubber_tree` | 7.4 m high | | 579 | | 1978220591 | RS |
| `rs_mangrove` | `root_tangle` | 6.5 m wide, 5.4 m high | | 3302 | stilt roots, for the river bank | 1978220591 | RS |
| `rs_jungle_palm`, `rs_coconut_palm`, `rs_nypa_palm` | new | 7.9 m / 6.8 m / 2.7 m high | | 974 / 1416 / 5964 | | 1978220591 | RS |
| `rs_taro`, `rs_ferns`, `rs_jungle_bush`, `rs_hedge` | new (undergrowth) | 5.4 m row / 3.4 m patch / 2.4 m / 9.1 m bank | | 2576 / 2048 / 454 / 1421 | `rs_hedge` includes an earth bank | 1978220591 | RS |
| `w_ak47`, `w_rpg7`, `w_m14`, `w_m79`, `w_m60` | new (arms racks; later weapon work) | 0.95 / 1.27 / 1.19 / 0.71 / 1.04 m long | | 9252 / 6778 / 7369 / 5649 / 9595 | origin at the centre, muzzle +X (`--yaw long`: check each before use), world models with magazines | 740797619 | BC2V |

Exact bounds, LOD triangle counts and credits: `out/gmod_models.json`. Per-model report (materials, warnings, hit spheres):
`out/gmod/reports/<name>.json`.

### Rejected after looking

- `rs_lianas` (three hanging wires with a few leaves) and `rs_undergrowth` (leaf-litter cards that read as paper scraps).
- The Gredwitch parts piled at one origin (first attempt at the howitzer, M2, DShK): fixed by reading the lua offsets, see `parts`.
- `[LVS] - DShK 12,7MM` (3477505306): 134,616 triangles for one gun. `Functional DSHK` (942347951): one fused animated mesh.
- `Fortification Props Model Pack` (422672588): Day of Defeat: Source sandbags, lower quality than `p_sandbag`.
- `World of Tanks Asian Buildings Pack` (1432385076): Chinese / Japanese houses, bridges and torii built for tank-scale viewing
  (a temple is 762 triangles). Not Khmer, not better than `p_temple.py` / `p_village.py`.

## Not found on the Workshop (stays procedural)

- **Khmer / Angkor temple pieces, guardian statues, naga balustrades**: nothing. Searches for naga, guardian lion, Buddha, temple,
  shrine, Angkor, Khmer, Cambodia and ruins returned maps, player models and unrelated statues (Roman, Battlefield 1, Lenin).
  The nearest is "Yukon's Predator Ruins+Foliage Prop Pack" (2563105503, 1.75 GB, not downloaded: more than a third of the disk
  budget for unknown content). Statuary is better sourced as CC-BY scans (Sketchfab has photogrammetry of Khmer lions, nagas
  and devatas) through `create/glb2cs2_multi.py`, which this task did not cover.
- **Searched again for playtest 1, finding 18 (13 Nov 2026, batch P):** CS2's own files first (pak01 index: `models/anubis/structures/statue01`
  is Egyptian, `models/generic/stone_statue_01` and `de_venice` loggetta statues are European, de_ancient has carved reliefs but no
  free-standing statuary), then the Workshop (searches: lion statue, guardian lion, komainu, naga statue, temple statue, asian statue,
  ruins props, Tomb Raider / Uncharted props; item details read through the Steam Web API). Nearest hits, all rejected: 2526479526
  "Snake Statue" (a Greek-columned snake, 5 MB), 2075052913 "Battlefield 1: statues" (European lion), 2563105503 "Yukon's Predator
  Ruins" (Mesoamerican temple props, 1.7 GB), 1135459046 "Lion" (an animal ragdoll). Nothing was downloaded or converted. The lion
  and the naga are now SDF sculpts (`tools/sculpt.py`, `p_temple.singha_sdf` / `naga_sdf`): weathered, mossy and broken, same
  model paths and hulls.
- **Overhaul 5 (17-18 Dec 2026): the lion is a scan now.** "Stone lion" by DailyArt (Sketchfab, CC BY-NC 4.0, supplied by skink52;
  credit in [CREDITS.md](CREDITS.md), compliance row in [WORKSHOP_COMPLIANCE.md](WORKSHOP_COMPLIANCE.md)): base removed, stone-toned,
  decimated LODs (`--screen auto`), a mirrored copy for the right-hand lion. Paths `models/mv/guardian_statue` and
  `models/mv/guardian_statue_l` (6 placed in the map of 22 Dec, 3 mirrored pairs; overhaul 5 had 8, 4 pairs at temple D's gates: west outer at x 1570 beside the causeway, west inner at x 1932, north at y 2080, east at x 3630). The bronze
  `guardian_statue_plain` skin is built but unused. The SDF sculpt and its old preview pictures are no longer used. The naga
  balustrade is placed nowhere now (stock rails). Build notes: `out/scratch_ov5/stonelion/README`.
- **Hay (finding 17):** no Workshop conversion needed: the rice-straw stack (`haystack`) and the rice basket (`rice_basket`) are
  rebuilt procedurally on CS2's own photo-sourced materials (de_ancient thatch and thatch edge, de_anubis hay pile strands, de_dust
  grain basket weave), referenced from the game files. Western hay bales (de_inferno `hay_bale_a`) were not used: rice straw
  stacked round a pole fits a Vietnamese village.
- **Vietnamese hooches / stilt huts, sampan, steel truss bridge, C-123 / C-130 hulk, Grad-P single-rail launcher, M102, wheeled
  DShK, bamboo fence, camo net, oil drums better than ours**: nothing usable found. Keep `hooch_*`, `sampan`, `truss_span`,
  `c123_*`, `rocket_rail` / `rocket_tripod`, `drum_*`.
- **Crashed Mi-8 / UH-1 wrecks**: only the small generic `heli_wreck`. `wreck_hip` stays procedural (or burn `hip_slick` with
  `mdl2cs2 --damage-skins`).

## Every candidate looked at

Status: converted = items taken; fetched = downloaded, inspected, nothing taken (extract deleted); candidate = Workshop page only.

| Id | Title | Author | Status / what we took | Quality notes | Rip risk |
|---|---|---|---|---|---|
| 2165664559 | [LFS] Vietnam Helicopter Pack #2 | Gredwitch | converted: `hip*`, `huey*` | best Mi-8 found: 2K camouflage, interior, rotor / door / gun / pod bones and body groups | RIP (author: "I did not make the models, the sounds, or the textures") |
| 2125035846 | [LFS] Vietnam Helicopter Pack | Gredwitch | converted: `hind*`; also has AH-1G, OH-6 | very high poly (170k) | RIP, same statement |
| 1735519742 | [LFS] Mi-8T Hip | merydian | fetched | 12k triangles, lower texture quality than Gredwitch's | Project Reality mod assets |
| 1391460275 | Gredwitch's Emplacement Pack | Gredwitch | converted: `m101*`, `m2_*`, `dshk_*`, `m60_gun`, `mortar_m1` | consistent, good 1-2K textures, parts already separated at their pivots; also has ZPU-4, Nebelwerfer, M1919, mortars | RIP, mixed games |
| 127682564 | COD4 Vehicle props | Kally | converted: `bm21`, `ural`, `zpu4`, `rocket_grad` | 2007 game assets, 1K textures, clean | RIP: Call of Duty 4 |
| 740797619 | Bad Company 2 models: Vietnam pack | Moon. | converted: `pbr`, `t54`, `m151`, `gaz69`, `comm_station`, `nva_ammo_case*`, `w_*`; also has UH-1, M48, tuk-tuk, 30 weapons | good, period-correct, moderate poly | RIP: Battlefield Bad Company 2 Vietnam |
| 3677941897 | Military Conflict: Vietnam - Boat and Emplacement Props | GenericName | converted: `m114_howitzer`, `m40_rr`, `pbr_mcv`, `lssc_boat`; also M107, ZiS-3, 52-K | high detail | RIP: Military Conflict: Vietnam |
| 1671748726 | [simfphys] Vietnam Vehicles Pack | Zackrovich | converted: `m35`; also GAZ-63, BTR-40, MUTT | bodies and wheels are separate files | RIP: CoD Black Ops + BC2V |
| 3366544842 | [LVS] M113 pack | Ryuunosuke | converted: `m113`; also M163, M901, M1064 | detailed, rigged tracks | likely RIP |
| 1978220591 | Rising Storm Jungle Props | Hugh Tamlin (Piggo) | converted: 13 `rs_*` foliage models of 60 | card foliage with good alpha, right species | RIP: Rising Storm |
| 1920174934 | Firebrand - Fortifications | Hugh Tamlin (Piggo) | converted: `sandbag_fort`, `sandbag_cover`; also HESCO | high poly sandbags, 4 skins | mod assets, credited port |
| 1923196118 | Vietnam War USAF Planes | huan.bb | converted: `skyraider`; also F-4D, F-100, F-105, B-52, F-111 (flyover dressing) | detailed, correct liveries | likely RIP |
| 933819302 | Tent Army V2 | Neiremberg | converted: `tent_gp` | simple, decent canvas texture | unknown |
| 944539940 | Wooden Defense V2 / Wooden Tower | Neiremberg | converted: `wood_tower`; also palisades | low resolution | unknown |
| 887209835 | Helicopter Wreck Model | ☣Quarantine☣ | converted: `heli_wreck` | small, serviceable | unknown |
| 939768444 | Defensive Camp / Wooden Defense | Neiremberg | fetched | palisades only | unknown |
| 3477505306 | [LVS] - DShK 12,7MM | NetiPL | fetched, rejected (134k triangles) | | unknown |
| 942347951 | Functional DSHK Machine Gun | Black Tea Za rebel1324 | fetched, rejected (fused mesh) | | unknown |
| 422672588 | Fortification Props Model Pack | Sal | fetched, rejected | | Valve (DoD:S) |
| 309931181 | Blue_Skies's Vietnam War Weapons | LUKEY D FRESH | fetched: w_ak47, w_m14, w_rpk, w_svd, m79 world models (not converted; BC2V's are better) | | unknown |
| 1432385076 | World of Tanks Asian Buildings Pack | Professor Heavy | fetched, rejected | | RIP: World of Tanks |
| 3455190009 | PRL MI-8 replaces combine dropship | GhostLynx | candidate | Mi-8 from Workers & Resources | RIP |
| 2152057074 | [LFS] MI-8 | DarkLord20172002 | candidate (332 MB, several Mi-8 variants) | | likely RIP |
| 2946457417 | [LVS] MI-24 Pack | DarkLord20172002 | candidate | | likely RIP |
| 3225269297 | [LVS] UH-1H Huey | Faris9696 | candidate (slick UH-1H) | | likely RIP |
| 1891152773 / 2714325529 / 207649675 | M113 packs | Hank Hill / DarkLord20172002 / Kally | candidates | | RIP |
| 3325498766 | [LVS] C-130 pack | Ryuunosuke | candidate (nearest to a C-123) | | likely RIP |
| 2939995792 | Spawnable Left 4 Dead Plane Crash | ChimiChamo | candidate (airliner wreck pieces) | | Valve (L4D) |
| 3675338219 / 3670689680 / 3687312379 / 3688404743 | Military Conflict: Vietnam - Ground Vehicle / Air Vehicle / Weapon Props / Character Models | GenericName | candidates (831 / 546 / 479 / 1369 MB): the richest untapped source; weapons pack is the first stop for M16A1, M60, RPD, RPG-7, M72 | high | RIP: Military Conflict: Vietnam |
| 2563105503 | Yukon's Predator Ruins+Foliage Prop Pack | Hugh Tamlin (Piggo) | candidate (1.75 GB) | | RIP |
| 3509225954 | Yukon and Rusty's Call of Duty Military Props | Yukon | candidate (813 MB base props: tents, towers, radios) | | RIP: Call of Duty |
| 3001644625 / 3003120061 | [Props] Military Models Part 1 / 2 | DarkLord20172002 | candidates (319 / 690 MB) | | likely RIP |
| 2999806686 | Squad Deployables (props) | robert | candidate (sandbags, HESCO, bunkers) | modern | RIP: Squad |
| 724953514 | Verdun Props | The Devils Own | candidate (sandbags, trench props) | | RIP: Verdun |
| 2843645033 | BM-21 [Gredwich Emplacement Base] | spaceengieer | candidate (launcher in parts) | | likely RIP |
| 2471952707 | Call of Duty World At War Artillery Pack (Props) | Stefano (BackToGetCommissions) | candidate | | RIP: CoD WaW |
| 2926430936 | [ARC9] Rising Storm 2: Vietnam Weapons (WIP) | DeadSnake | candidate: M16A1, M60, AK, RPD, RPG-7, M72 | high | RIP: Rising Storm 2 |
| 2377172653 / 2798978081 / 2607952352 | [TFA] RS2 Rifles 1 / RS2 RPG-7 / M72 LAW | Commzard / NeoLin / Haer | candidates | | RIP: Rising Storm 2 (M72: unknown) |
| 205952723 / 108432322 | M60 Machine Gun PROP / Black Ops M16A1/M16A2 Pack | Kally | candidates | | RIP |
| 2618422747 / 1243825019 | HD Oil Drum Remaster / Military Cases PROPS | frugbug / Kally | candidates | | Valve-derived / likely RIP |

### Soldier player models (not converted here: `create/playermodels` owns that route)

Already converted there: `nva_soldier`, `vietcong_soldier`, `soldier2_woodland`, `us`. Further candidates:

| Id | Title | Author | Side | Rip risk |
|---|---|---|---|---|
| 2118087970 | Rising Storm 2 Vietnam GI Playermodels (666 MB) | Fritz | US | RIP: Rising Storm 2 |
| 2385459724 | Rising Storm 2 Vietcong Playermodel Pack (443 MB) | Sleeping Sootman | VC | RIP: Rising Storm 2 |
| 189078975 | COD BO NVA and Vietcong NPCs and Playermodels | Professor Heavy | NVA / VC | RIP: CoD Black Ops |
| 1915494812 | [VJ] Military SNPCs - US Vietnam Soldiers (NPCs & PMs) | Mendes | US | likely RIP |
| 146299217 | Vietnam era US Soldiers | TomeKK 2Shae | US | unknown (kitbash) |
| 129903045 | Vietnam Player Models (8.7 MB) | Blue_Skies | US / NVA | unknown |
| 1628727750 | Men of War: Vietnam Playermodels | Archer | US / NVA / VC | RIP: Men of War: Vietnam |
| 3688404743 | Military Conflict: Vietnam - Character Models & Headwear (1.4 GB) | GenericName | all | RIP: Military Conflict: Vietnam |

## Open points for whoever wires these in (history, Nov 2026: they are wired in and compile)

- Nothing is compiled. First compile will show whether SMD material names ending in `.vmat` and the multi-hull physics behave
  (IRONFRAME uses the same mdl2cs2 output, so the single-hull case is known to compile).
- `hip_upper` / `hip_slick` are shorter and lower than the procedural Hip (741 vs 871 u; rotor hub at z 149.5 vs 174): pads, seat
  offsets and the rotor blur disc size need the new numbers.
- `m101_gun` trunnion height (40.2 u) and barrel length (99 u ahead of the trunnion) differ from `howitzer_m102_gun` (-52..152).
- `m35` has no wheels; `mortar_m1`, `heli_wreck` and the `w_*` weapons were not checked for which way they face.
- Authors shown are current Steam profile names read on 11 Nov 2026. Vmat comment lines written before the catalog had names say
  "by ?" for some packs; `out/gmod_models.json` has the right credit.
- Disk: `out/gmod` holds the kept extracts (materials of every converted addon) so a re-convert works; `prune` after the catalog
  settles, or delete `out/gmod/<id>/x` by hand to reclaim it.
- (overhaul 2) m113, heli_wreck and m101 collide as one box each (hull fit 65-71 % far): split them into a few convex pieces
  (mdl2cs2 multi-hull) so players can stand on the tracks / wheels and fire under the barrel.

## Weapons (playtest 1 batch G, 13 Nov 2026; docs/WEAPONS.md)

**Since overhaul 6 the kits hand out stock classes only** (Galil, FAMAS, AK-47, M4A4, M4A1-S, SSG 08, AWP, M249) and the M1911A1 as the US pistol. The M14 and M21 below are built, but no kit gives them. The rest of this
section is the record of batch G.

Era weapons are stock CS2 weapon classes with stats (and, for three, models) from the addon's `scripts/weapons.vdata`
(`tools/mv_weapons.py`). Remodels are built by the repo's `tools/weapons/build_weapon.py` onto the stock weapon skeletons, so the stock
animations drive them; configs `tools/weapons_mv/*.json`. Level reached: built and looked at in software renders
(`out/weapons/<name>_compare.png`); compile: FIX_PT1_G.md G8. Not seen in game.

| Model | Class (US / NVA) | Source | Licence / rip | Path |
|---|---|---|---|---|
| M1911A1 | `weapon_hkp2000` (US pistol) | since 26 Dec 2026 mg_trenchwarfare's own Colt, modelled in code there (`tools/mv_colt_in.py`). Before: "Colt M1911" by Ole Gunnar Isager, Sketchfab, whose slide sat back to front | ours, CC BY-NC 4.0 (old one: CC BY 4.0; keep its credit until its compiled files are gone, docs/CREDITS.md) | `models/weapons/mv/m1911/` |
| M14 | `weapon_scar20` (US marksman) | M14 of GMod Workshop 740797619 "Bad Company 2 models: Vietnam pack" (already converted here as the prop `w_m14`), turned into a GLB by `tools/mv_weapon_glb.py` | RIP: Battlefield Bad Company 2 Vietnam (DICE / EA): private build only, like the other BC2 props | `models/weapons/mv/m14/` |
| M21 | `weapon_g3sg1` (US sniper upgrade) | the same BC2 M14 mesh + a procedural period scope (`tools/weapons/scope2.py`, axis style) | as the M14; the scope is ours | `models/weapons/mv/m21/` |
| period scope materials | (M21) | `materials/models/weapons/ww1/scope/{scope,glass}.vmat` + PNGs copied from mg_trenchwarfare (procedural, `tools/weapons/weather.py`); `brass.vmat` here is a copy of `scope.vmat` (blued, not brass; unused by the axis-style scope, kept for a later style that has brass bands) | ours | `materials/models/weapons/ww1/scope/` |

Every other era weapon (M16A1, AK-47, M60, RPD, SKS, TT-33, XM177E2, K-50M, Ithaca 37, Mosin PU) is vdata stats on the stock model:
nothing is taken. Candidates for the next remodels (none downloaded; each download needs skink52's yes): GMod 108432322 "Black Ops
M16A1/M16A2 Pack" (RIP), 2377172653 "[TFA] Rising Storm 2: Vietnam Rifles 1" (RIP), 2798978081 "RS2 RPG-7" (RIP), and the Objaverse
CC index (`C:\source1\gmod_assets\trenchwarfare\weapons\objaverse_index`): M16 243, SKS 726 (most are not the rifle), M60 52, RPD 40,
RPG-7 39, M79 51, TT-33 29, SVD 90, Mosin 79 hits by name. Each also needs its stock skeleton exported (WEAPONS.md "Next").

## Overhaul 2: world look (history: 16 Dec 2026, simulated / unit tested then, compiled since)

**To test next time (in game, after the compile list below):** sandbag walls show their outside faces from every side; walk through the
hooch / camp hut doorways near A (78 u door now, the player is 72) and bump along their walls and roofs; the gp_tent and culvert bunker
are open inside; dikes and mounds no longer shine; paddy water still looks wet; the waterfall at the west end of the upper river shows
water (no pink / black checker); the film grade and haze leave the far flags readable; the helipads' steel planking.

New checks (run from the project folder):

| Tool | What it checks | Result 16 Dec |
|---|---|---|
| `python -I tools/mv_mesh_audit.py [--hulls] [--json f] [--strict] [names]` | every SMD of every model under out/addon/models/mv: inverted closed parts (negative volume), manifold edges wound the same way, normals against the winding, zero-area tris, models over 1,500 tris with no LODs; `--hulls`: share of each hull's surface more than 10 u from the LOD0 render mesh (warning over 15 %). Two-sided (F_RENDER_BACKFACES) materials and models/mv/fx are skipped | before: 76 bad, 22 warnings; after: 197 models / 1,025 SMDs, 19 bad, 9 warnings (see below) |
| `python -I tools/mv_asset_check.py [vmap] [--json f]` | every model / material / particle / postprocess / lighting path the map names (entity keys and mesh faces), followed through vmdl, vmat, vpcf and the game's compiled files down to the textures; flags paths that are nowhere (addon or pak01), addon sources with no compiled copy, and compiled addon materials whose textures are gone. Reads the live vmap, read only | 218 assets, 0 missing after the waterfall fix (skybox vmap: 19, 0) |

What was wrong and what changed:

- **Sandbags drawn inside out**: `p_sandbag_mv.bag` wound its faces du x dv, which points into the bag; 63-165 inverted bags per wall in
  sandbag_w_* (and the a118 / a232 walls). `geo.surface(..., flip=True)`; all 8 walls and their LODs rebuilt, 0 inverted parts now.
- **Converted (ext) models' LODs** were stale from an older decimator: `python tools/gmod_assets.py lods` re-decimates every LOD through
  `mdl2cs2.make_lods`. Still flagged (far LODs of thin parts that the clustering folds, and GMod source triangles of zero area, which
  draw nothing): hind / hip rotors and tails, skyraider, m114, m40, m60, pbr_mcv, wood_tower, dshk_tripod lod4, tent_gp far LODs, and the
  procedural fallbacks m113_hulk / truck_wreck (2-3 % flipped normals; not placed while the ext models are). None of these is a back-face
  render; if one shows in game, raise its LOD switch distance.
- **Missing LODs** made for supply_crate, khmer_tower, khmer_gate, c123_fuselage, c123_engine, french_bunker, stone_stairs, root_wall,
  paving_slabs, enclosure_wall_ruin, fallen_blocks, khmer_pillar_broken, parachute_silk (none is lightmapped in the live vmap). Left
  without: flag_pole_* (animated), wreck_hip / wreck_huey / pbr_wreck / m113_hulk / truck_wreck (fallbacks).
- **Physics hulls** (hull fit before -> after): hooch_a/b/c 52/47/49 % -> 9/8/9 % (`p_village.hut_hulls`: floor and stilts, walls with the
  door gap, lintel, gables, two roof slabs, table, loft), camp_hut 57 -> 3 %, haystack 67 -> 0 % (lathe hull), gp_tent 63 -> 24 %,
  bunker_large / small 42 / 41 -> 16 / 18 % (main block + parapet + berm hulls, `p_base.bunker_hulls`), culvert_bunker 47 -> 35 % (seven
  arch shell pieces and two blast walls: open inside now; the 35 % left is where the convex arch pieces bridge the shell's corrugation and earth cover). No model uses its render
  mesh as collision. Converted heavy models (m113, heli_wreck, m101) still carry one box hull each: see Open points.
- **Lustrous dirt**: `python tools/mv_ground.py` writes our copies of Valve's two terrain blends (materials/mv/ground/): mud roughness
  0.49 -> 0.80, a drier, browner mud, wetness 0.30 (was Valve's full wet), puddles only in hollows (`g_bWetnessUseHeightmapAdjustments`),
  rock +0.15 roughness; a matching props mud (materials/models/mv/stock/mv_mud.vmat). `mv_shaders.earth` wetness 0.8 -> 0.3, and the top
  40 % of earth props (dike crowns, berms, mounds) goes rougher and a little paler. The paddy water materials are untouched.
  Compare sheet: out/review/ground_ov2.png. The terrain picks the new blends when world-geo points `mv_terrain.BLEND_VALLEY / BLEND_ROCK`
  at `mv_ground.GROUND`.
- **Ground sheen and grid (overhaul 6 W6, 20 Dec 2026)**: `mv_ground` now sets dry roughness (mud 0.88, grass 0.90, rock 0.85, moss 0.91),
  wetness 0.5 toward puddle roughness 0.30 (wet only where the vertex paint's z is painted: `mv_terrain.wet_z`; z = wetness amount in
  csgo_environment_blend), a third layer on the valley blend (the mud again at 0.57 x, -37 deg; vertex paint y) and a macro colour overlay
  on both blends (`materials/mv/ground/mv_ground_macro.png`, 1 / 16 scale, 23 deg). Details: docs/OVERHAUL_6.md W6.
  W6 fix pass (review W6-R1): also our copies of Valve's three single-layer `_wet` ground materials on walkable world meshes
  (`mv_ground.SINGLE`; mv_places / mv_temple / mv_khmer take them through `mv_terrain.ground_mat`): `mv_ground_paver_01.vmat` (temple
  courts, causeway decks; roughness 0.49 -> 0.85, F_WETNESS 0), `mv_ground_dirt_02.vmat` (berms, wedge decks, gallery spoil; 0.81 -> 0.88,
  F_WETNESS 0), `mv_ground_mud_03.vmat` (gallery floors; 0.49 -> 0.88, wetness 0.5 toward 0.30; its normal / height / AO / roughness are the
  blend's `mv_mud_*` files, colour `mv_mud03_color.png` is Valve's). Props that use stock.py 'mud' (Valve's mud_03_wet) are unchanged.
- **Pink / black at the waterfall** (east end of the wide upper river, FALL_X): the curtain is 7 x Valve's
  `models/de_anubis/unique/water_wall02`, whose compiled material names two `hr_massive/liquids/survival_river_*` textures CS2 no longer
  ships. `python tools/mv_tiles.py waterfall` writes an addon material at the same path (it mounts over the game's), so the placed props
  need no change: mg_kohztec_course's waterfall texture (CS:GO's watersource waterfallfull_1024_clear, already seen working in game on
  kohztec 1 Dec), unlit, translucent, turned to the anubis model's uv (U runs up the curtain) and scrolling down at 0.45 /s. A copy sits at
  materials/mv/water/mv_waterfall.vmat. The texture is a CS:GO community map's: fine for this private map, ask before a Workshop release.
  **Overhaul 6 W5 (20 Dec 2026): the anubis curtains are no longer placed.** The fall is `tools/mv_waterfall.py`: three world-mesh sheets
  in `materials/mv/water/mv_fall_{back,core,veil}[_l|_r].vmat` + `mv_fall_foam.vmat` (`python tools/mv_waterfall.py materials`), made
  from Valve's de_aztec `aztec_water_cascades_02` picture and `dev/water_foam` mask (decompiled with Source2Viewer-CLI into
  out/ov6/w5/src), so the kohztec texture is no longer used by anything placed (the override files stay harmless in the addon).
  W5 fix pass: the sheets are translucent (`F_BLEND_MODE 1` + mask); the foam ring is additive (`F_BLEND_MODE 4`, the plan's "additive
  foam"), its colour `mv_fall_foam_add.png` with the mask multiplied in (additive has no mask). The dev water_foam picture is CS2's own
  stock texture, decompiled and rebuilt as our file, so nothing points at a dev material at run time.
  **Gen 11 (22 Dec 2026, checked offline only):** the core, veil and lip band are replaced by six separate streams that part round the lip
  rocks (`mv_fall_tongue`), thin ropes (`mv_fall_strand`), two low spray ribbons (`mv_fall_spray_0/1`) and Valve's lit layer on the three
  broad streams only; the back sheet stays. Rock now stands under both ends of the lip and behind the walkway. `MV_FALLS_V2=0` (and running
  `mv_waterfall.py materials` again with it) brings the old fall back, `MV_FALLS_ABUT=0` only the old rock. The old materials are still in
  the addon because the gen 10 map names them; they can go once a gen 11 map is in use.
- **Film look**: `python tools/mv_post.py` writes postprocess/mg_monsoon.vpost: bloom (1.25, threshold 2.2, warm), filmic tone mapping
  (soft toe and shoulder) and a 32^3 LUT grade (teal shadows, amber highlights, greens kept, other colours a little flatter, blues 0.82,
  black 0.025 / white 0.975). Mid-grey moves under 3 % (1.97 %, asserted), so far targets stay as visible as before. Preview from the
  playtest 1 shots: out/review/post_ov2.png. In make_map.py the env_volumetric_fog_controller (not in CS2's fgd: it did nothing) is now an
  `env_gradient_fog` haze (start 450, end 9000, max 42 %, grey-green), and the exposure range is 0.6-1.35 (was 0.55-1.7, which flared in
  shade and darkened open paddies). No film grain or vignette: no .vpost layer for them is known to compile.
- **Low-res props**: `tools/tex_budget.py` ranks props by texel density; the helipad PSP (80 px/m, the most-seen flat surface at the
  firebase) now uses a generated tiling steel-planking material (`mv_tiles.psp`: holes with flanges, ribs, joints, mud; 360 px/m), its
  planks laid with staggered ends. Next in line: c123_fuselage (56 px/m), wreck_hip / heli_hip (75-87), camo_net, school.

Compile list (resourcecompiler on out/addon, after deploy): the 8 sandbag walls; every models/mv/ext model (LODs); the 13 props with new
LODs; hooch_a/b/c, camp_hut, haystack, gp_tent, culvert_bunker, bunker_large, bunker_small, pig_pen, punji_stakes, psp_pad;
materials/mv/ground/*.vmat + textures, materials/models/mv/stock/mv_mud.vmat, materials/models/mv/tile/mv_psp.vmat,
materials/de_anubis/models/unique/water_falling02.vmat, materials/mv/water/mv_waterfall.vmat, postprocess/mg_monsoon.vpost; then a map
build for the fog / exposure entities (make_map step 4 + compile).
Backups of everything replaced: out/backup_ov2_world/ (tars per batch, props.json and the GMod reports).
