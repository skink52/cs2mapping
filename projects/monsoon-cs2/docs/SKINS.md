# Player skins by side and class (overhaul 2, skins track, 16 Dec 2026)

AI-generated (Claude) for skink52. How far each thing was checked uses the words of `docs/reference/compatibility.md`:
each section says how far it got. **What players wear today:** the table under "Shipped", with `ms_pavn_inf_pith` (pith helmet) in place of
`ms_pavn_infantry` since 22 Dec, plus looks from the server's shop. The mapping of 16 Dec and the lists of next models below are history.

Playtest ask (overhaul 2, item 4): "higher-quality skins (player models), class-based per side, plus pilot skins". Config:
[`src/06_cfg_skins.js`](../src/06_cfg_skins.js). The game track wears it (`applySkin` / `skinList` in `src/20_players.js`, keys in
`CONFIG.SKIN_KEY`, `src/05_cfg_game2.js`).

## How a skin reaches a player

1. A model can only be `SetModel` on a pawn when the map has loaded it (cs2-gotchas: otherwise nothing happens, or the giant
   first-person weapons of an unloaded / invalid model). The map loads it with a hidden cache prop `mv_cache_N` holding that exact path
   (`tools/mv_entities.py` reads `out/cache_models.json`, rows of 12 under the lobby). The script reads each cache prop's model name.
2. `skinList(team, key)` keeps only cached models; an empty list falls back to RIFLEMAN (not for PILOT), then `CONFIG.UNIFORMS`,
   then the player's own agent. Pick = `list[slot % list.length]`, so a player keeps one look for a class.
3. Key: `PILOT` (role `air` or a pilot seat), `ARTILLERY` (battery crews), else the class via `CONFIG.SKIN_KEY`
   (RIFLEMAN ASSAULT SUPPORT SNIPER RTO AT). A look worn from the server's shop comes first ("Shop uniforms" below); there is no opt-out.

`CONFIG.UNIFORMS` is narrowed here to `{2: [nva, vc], 3: [woodland]}`: the overhaul 1 CT uniform `us` turned out to be a **US Navy
service shirt** (white shirt, black tie: `models/player/military_navy/male_08.mdl` of GMod 669868438; picture
`create/playermodels/img/poses/us.jpg`), not 1968 field kit. It stays in the addon and cache (harmless) but no list names it.

## The mapping before mv-0.9 (history)

| Key | PAVN / VC (team 2) | US (team 3) |
|---|---|---|
| RIFLEMAN | `nva_soldier` | `soldier2_woodland` |
| ASSAULT | `vietcong_soldier` (sapper / main-force look) | `soldier2_woodland` |
| SUPPORT | `nva_soldier` | `soldier2_woodland` |
| SNIPER | `vietcong_soldier` (boonie) | **stock** `ctm_st6_variantn`, `ctm_diver_variantc` (boonie hats, greens, face paint: SEAL / LRRP silhouette) |
| RTO | `nva_soldier` | `soldier2_woodland` |
| AT | `nva_soldier`, `vietcong_soldier` | `soldier2_woodland` |
| ARTILLERY | `nva_soldier` | `soldier2_woodland` |
| PILOT | `nva_soldier` (no aircrew model yet) | `soldier2_woodland` (no aircrew model in the addon yet) |

GMod paths are `models/player/gmod/<slug>/<slug>.vmdl`; stock paths are `agents/models/<folder>/<name>.vmdl` (the real agents;
`characters/models/...` are one-bone placeholders that show as a box on a prop, cs2-gotchas / cs2mapTTT). `CONFIG.SKINS_STOCK = false`
drops the stock entries (US SNIPER then wears RIFLEMAN).

Honest limit then: with what was in the addon the T side had two looks and the US side one, so classes only read apart for US snipers.
The real quality step is the **next** set below; everything needed for its first stage is already on this PC.

### Stock CS2 agents checked (16 Dec, textured software renders from pak01: `create/s2/agent_mesh.mjs` + a scratch flat renderer)

| Agent | Look | Verdict |
|---|---|---|
| `tm_jungle_raider_varianta..f2` (Guerrilla Warfare) | Hawaiian shirt, tank tops, bare chests, bandanas, pink face scarves, Caribbean / African mercenaries; f / f2 in shorts and sandals | **Not used.** None reads as PAVN or VC; f2 (shorts, sandals, bandolier) is the only near-sapper, kept out for the period bar. Add `agents/models/tm_jungle_raider/tm_jungle_raider_variantf2.vmdl` to T ASSAULT if skink52 prefers variety |
| `ctm_diver_varianta`, `_variantb` (SEAL Frogmen) | wetsuits, scuba tanks, rebreathers, magenta goggles | Not used |
| `ctm_diver_variantc` | boonie hat, woodland-green camo, rebreather vest with cyan fittings | US SNIPER |
| `ctm_st6_variante..m` | modern helmets with NVG mounts, plate carriers, flags, coloured shemaghs | Not used |
| `ctm_st6_variantn` | boonie hat, face paint, green camo, plate carrier, green scarf | US SNIPER |
| `ctm_fbi`, `ctm_swat`, `ctm_gendarmerie`, `ctm_sas`, `tm_*` others | modern police / special forces / criminals | Not used |

## Next: models on this PC, no download (staged in `CONFIG.SKINS_NEXT`, `SKINS_NEXT_ON = false`)

| Slug | Source | Status | Fills | Notes |
|---|---|---|---|---|
| `bill_vietnam` | Bill "Veteran" (L4d2) [PM/Npc/Ragdoll], Kemot44, GMod 1785838055 | **converted + compiled** in the library (`gmod_playermodels`, 16 Dec shadow build), 0.5 MB model + 35 MB materials | US RIFLEMAN, SUPPORT, RTO, ASSAULT, AT, ARTILLERY | M1 helmet with band, M69 flak vest, OG-107 jungle fatigues: the best US 1968 fit we have. One face (a bearded veteran) for everyone wearing it. MODELS.md: WARN chest 5.6 u forward (two-handed poses clip a little) |
| `marine_aviator` | United States Marine Corps: Playermodels and NPCS, Sanikku, GMod 563049398 | **converted + compiled**, 0.4 MB + 10 MB | US PILOT (second) | flight helmet with visor, green flight suit, survival vest; modern-ish but reads as aircrew. WARN chest 6.2 u, right hand inside torso in the preview pose |
| `soviet` | Soviets Playermodels Minipack, 181009795 | **converted + compiled**, 0.35 MB + 6 MB | T SUPPORT, ARTILLERY | SSh-40 helmet, gymnastyorka: a PAVN regular / gun crew in a Soviet steel helmet (PAVN were issued Soviet and Chinese kit) |
| `vietnam_helicopter_pilot` | Vietnam Player Models, Kuma Games via Blue_Skies, GMod 129903045 (the pack the four uniforms came from) | **extracted, not converted**: `C:\source1\playermodels\extract\129903045\models\player\kuma\vietnam_helicopter_pilot.mdl`, 1024 textures | US PILOT (first) | APH-5 style green flight helmet with visor and flame decals, OG-107 shirt: exactly a 1968 Army helicopter pilot |
| `vietnam_us_marine` | same pack | **extracted, not converted** (`vietnam_us_marine.mdl`, with normal maps) | US RIFLEMAN, ASSAULT, SUPPORT, RTO, AT | M1 helmet, M1956 webbing and pack, OG-107; same author / quality tier as `nva_soldier` |

With `SKINS_NEXT_ON = true` each non-empty `SKINS_NEXT` list replaces that key's list. Safe before everything ships: an uncached model
is skipped and an empty result falls back. Resolution checked offline for five cache states (now; now + stock cached; stock off; next on
with nothing new cached; next on with everything cached): every side x key resolves to a non-empty list and never to `us`.

## Cache list (what world-geo puts in `out/cache_models.json`)

Today it holds 29 models: the class skins, the shop looks, the four older uniforms and the two stock agents. The list as it was on 16 Dec (history):

```json
["models/player/gmod/nva_soldier/nva_soldier.vmdl",
 "models/player/gmod/vietcong_soldier/vietcong_soldier.vmdl",
 "models/player/gmod/soldier2_woodland/soldier2_woodland.vmdl",
 "models/player/gmod/us/us.vmdl",
 "agents/models/ctm_st6/ctm_st6_variantn.vmdl",
 "agents/models/ctm_diver/ctm_diver_variantc.vmdl"]
```

When the next set ships, append `models/player/gmod/{bill_vietnam,marine_aviator,soviet,vietnam_helicopter_pilot,vietnam_us_marine}/<slug>.vmdl`
(only those actually copied in). `CONFIG.SKINS_ALL` in the built script is the full list the lists can name. Totals (today 7 props: the one hulk,
rocket, shell and the four uniforms): 9 cache props now, 14 with the next set (`CONFIG.CACHE_PROPS` is 64 since overhaul 2). `check_world.py` check 7 accepts the stock paths (it looks for `<path>_c` in the pak01 index; both exist:
`agents/models/ctm_st6/ctm_st6_variantn.vmdl_c` 0.85 MB, `agents/models/ctm_diver/ctm_diver_variantc.vmdl_c` 1.0 MB).

## Shipped (mv-0.9, 16 Dec 2026)

skink52 approved downloading 3706952186, 2383318576, 2385459724, 1915494812 and 3177224435 (about 1.7 GB, extracts under
`C:\source1\playermodels\extract\<id>`; catalog entries `looked_at: "monsoon"`, `chosen: false`, so library batches skip them). 22 candidates
were trial-converted (contact sheet `out/skins/contact_sheet.jpg`); skink52 picked 11 from `out/skins/picks_sheet.jpg` and the hit box
overlays (`out/skins/hitboxes_all.jpg`, made by `create/playermodels/hitview.py`).

| Key | T (PAVN / VC) | CT (US) |
|---|---|---|
| RIFLEMAN | ms_pavn_infantry (22 Dec: ms_pavn_inf_pith, here and below) | ms_us_army_1, ms_us_army_3 |
| ASSAULT | ms_vc_1, ms_vc_5 | ms_us_army_3, ms_us_army_1 |
| SUPPORT | ms_pavn_infantry | ms_us_army_1 |
| MEDIC (24 Dec) | ms_pavn_officer | ms_usmc_2 |
| SNIPER | ms_pavn_sf | ms_usmc_1 |
| RTO | ms_pavn_officer | ms_usmc_2 |
| AT | ms_vc_5, ms_vc_1 | ms_usmc_2, ms_usmc_1 |
| ARTILLERY | ms_pavn_officer, ms_pavn_infantry | ms_us_army_1, ms_us_army_3 |
| PILOT | ms_pavn_airforce | ms_us_pilot_1 |

How they were built: `gmod2cs2.convert(..., maxtex=1024, mode="shadow")` (shadow hit boxes on, the default), then pipeline.py's
ragdoll fix, then identical PNGs moved to `materials/models/player/gmod/ms_shared/<sha1>.png` with the vmats rewritten (104 unique textures,
100 MB of source PNG instead of 276 MB). Scripts: the scratch copies `skin_shadow.py` / `skin_stage.py` (staging dir
`F:\CS2Offload\monsoon_skins_ship`). Hit box fit in CS2's rifle idle pose, share of the body outside every capsule: stock agent 12 %; the US
GIs 32-34 % (pack and webbing behind the back; head 3-5 %, arms 6-8 %, legs 1-2 %); the rest 8-14 %. Rejected: pavn_05 infantry / recon
(modern camo), the VJ chopper crew (textures missing). Status: simulated; compiled with the mv-0.9 build; not seen in game.
In-game check: superseded, see "Hit box fix (21 Dec 2026)" below (`sv_showplayerhitboxes` draws nothing on a dedicated server;
use `sv_showhitregistration 1`). The US GIs' converter warns the right hand may clip into the vest.

## Eight more shop looks (mv-2.11, 27 Dec 2026; simulated and drawn, not compiled, not seen in CS2)

Built from parts of the packs above (sources: [CREDITS.md](CREDITS.md)), private use only. No class wears them by itself: the server plugin sells them. Hidden cache props `mv_cache_35` to `mv_cache_42`.

| Look | Model | Shop id | Classes | Head hit box |
|---|---|---|---|---|
| Flamethrower man | `ms_usflame` | `usflame` | infantry, support | 5.22 |
| LRRP recon | `ms_uslrrp` | `uslrrp` | sniper, infantry | 5.77 |
| Old Green Beret | `ms_usberet` | `usberet` | infantry, support | 4.58 |
| Platoon veteran | `ms_usvet` | `usvet` | support, infantry | 5.43 (raised from 4.35) |
| Mustangs gunship pilot | `ms_uscobra` | `uscobra` | pilot | 5.54 |
| PAVN fighter pilot | `ms_pavnpilot` | `pavnpilot` | pilot | 5.46 (raised from 4.30) |
| VC sapper caked in mud | `ms_vcmudsapper` | `vcmudsapper` | infantry, support | 4.49 |
| VC woman fighter | `ms_vcwoman` | `vcwoman` | sniper, infantry | 5.46 (raised from 4.30) |

The free infantry has 5.43 (US) and 5.45 (PAVN). They are the first uniforms with far meshes (`LODGroupList`: US at 45 and 130, PAVN and VC at 22 and 55) and with first-person hands and sleeves of their own.
Off sale since then, but still in the map for whoever owns one: `usmcerdla`, `usmcerdlb`, `vcblacka`, `vcblackb`, `pavnpith`.

## Hit box fix (21 Dec 2026)

skink52 (in game): "the hitbox is standing still behind the in-game model". Cause: the 11 skins were converted on 16 Dec, before the
library's 17 Dec fix, so their hit boxes hung on the constraint-driven `gm_` joints, which the server doesn't pose as the client does
(`docs/creation/gmod-playermodels.md` "Hit cover, second pass"; `docs/reference/cs2-gotchas.md` "Hit boxes on constraint-driven joints").
Fix: the library's `fit_hitboxes.py --cover --force` (rehoming on, `PM_HIT_HOME` unset = CS2 joints), driven per model with the
`cover_one` call that the `--model --vmdl --template` form uses (these skins are not in `catalog.json`).
- Sources: the 16 Dec workshop extracts are gone from `C:\source1\playermodels\extract` (only `gb*` items there now). The .mdl files were
  re-extracted from the downloaded GMAs in `C:\steamcmd\steamapps\workshop\content\4000\<id>` (`gma.py --only=models/`) to
  `D:\work\monsoon_hitfix\extract\<id>` (190 MB). The template is the library's (`C:\source1\playermodels\template`).
- Edited in place: `out/addon/models/player/gmod/ms_*/ms_*.vmdl` (what `tools/deploy_monsoon.py` copies to the content addon), then copied
  to `F:\CS2Offload\monsoon_skins_ship` so both stay identical. Only the HitboxSetList capsules and two header lines changed
  (`// hit_cover:` and `// hitbox_home:` present in all 11). Backups of the 16 Dec vmdls: `out/ov7/skins_backup/`.
- Compiled, all 11 "1 compiled, 0 failed", no warnings: into a scratch tree (`D:\work\monsoon_hitfix\t\content\csgo_addons\mg_hitfix`, with
  read-only junctions to the install's `content\core`, `content\csgo`, `game\csgo`, `game\core` so the compiler finds `gameinfo.gi` and
  base textures) with `-outroot D:\work\monsoon_hitfix\compiled`; nothing was written into the CS2 install. resourcecompiler refuses a file
  outside a `content\<mod>` tree ("Unable to determine mod"). The game addon gets them from the normal deploy + `build_maps.ps1 assets`.
- Driver, per-model report and hitview output: `D:\work\monsoon_hitfix\` (`ms_cover.py`, `run.json`, `hv_before/`, `hv_after/`).
- Overlays (`create/playermodels/hitview.py`, stock agent first): `out/skins/hitboxes_rehome_before.jpg`, `out/skins/hitboxes_rehome_after.jpg`.

| skin | cover before -> after (head / chest / stomach) | cover moves | rehome RMS mean / max, worst miss | body outside boxes, rifle idle |
|---|---|---|---|---|
| ms_us_army_1 | 89/52/97 -> 98/85/97 | head 1 u up; chest 4 u down, radius x1.59 | 0.78 / 1.26, 2.57 u (hand_r) | 34 -> 12 % |
| ms_us_army_3 | 89/52/97 -> 98/85/97 | same | 0.78 / 1.26, 2.57 u (hand_r) | 33 -> 12 % |
| ms_usmc_1 | 89/52/97 -> 98/85/97 | same | 0.78 / 1.26, 2.57 u (hand_r) | 34 -> 12 % |
| ms_usmc_2 | 89/52/97 -> 98/85/97 | same | 0.78 / 1.26, 2.57 u (hand_r) | 32 -> 12 % |
| ms_us_pilot_1 | 98/79/95 -> 98/95/95 | chest 2 u fwd 1 u down, x1.10 | 0.78 / 1.26, 2.58 u (hand_r) | 12 -> 10 % |
| ms_pavn_infantry | 98/75/91 -> 98/95/95 | chest 3 u down x1.37; stomach 3 u back x1.04 | 0.96 / 1.82, 3.69 u (hand_l) | 15 -> 7 % |
| ms_pavn_officer | 95/89/93 -> 97/97/95 | head 1 u up; chest 1 u; stomach 1 u down | 0.96 / 1.82, 3.69 u (hand_l) | 10 -> 7 % |
| ms_pavn_sf | 94/70/99 -> 95/95/99 | head 1 u up; chest 4 u down x1.41 | 0.96 / 1.82, 3.69 u (hand_l) | 14 -> 8 % |
| ms_pavn_airforce | 97/86/91 -> 97/98/93 | chest 2 u fwd 1 u down; stomach 1 u down | 0.76 / 1.19, 2.42 u (hand_r) | 12 -> 12 % |
| ms_vc_1 | 97/86/89 -> 97/97/90 | chest 2 u fwd; stomach x1.01, length x1.03 | 0.78 / 1.26, 2.57 u (hand_r) | 9 -> 8 % |
| ms_vc_5 | 97/86/89 -> 97/97/90 | same | 0.78 / 1.26, 2.57 u (hand_r) | 9 -> 8 % |

All 19 capsules of every skin now hang on CS2 joints (rehomed). Every region is over the 80 % floor; nothing short. The RS2 packs share a
skeleton, hence the identical rehome numbers. Arms outside the boxes rose a few points on some (rehomed limb boxes ride CS2's arm
joints), as in the library. Stock agent for comparison: 12 % outside.
Status: **compiled** in a scratch tree, not in the builds up to mv-1.4; it reaches the game with the assets of gen 11. Not seen in game. In-game check: TESTING_MONSOON.md, Playtest 8 "Skin hit boxes".

## Shop uniforms (22 Dec 2026)

A player can wear a uniform he unlocked on the server instead of his class's (docs/SCRIPT.md "Server shop"). The only list
is the server's: `create/serverplugins/WarfareMode/config/catalog.json` (id, name, side, classes, model, price). 18 looks: six are models the map already had (first
table, no download), 12 are new conversions (second table, 34 MB compiled). They are for sale at the server's default price (3000 credits); the server's manager changes prices and switches items off.

| Id | Model | Side | Classes (skin keys) |
|---|---|---|---|
| `usmcerdla` | `ms_usmc_1` | US | infantry, support, artillery |
| `usmcerdlb` | `ms_usmc_2` | US | infantry, support, sniper, artillery |
| `pavnsmock` | `ms_pavn_sf` | PAVN | infantry, support, artillery |
| `pavntunic` | `ms_pavn_officer` | PAVN | infantry, support |
| `vcblacka` | `ms_vc_1` | PAVN | infantry, support, sniper, artillery |
| `vcblackb` | `ms_vc_5` | PAVN | infantry, support, sniper, artillery |

New on 22 Dec 2026, converted from the same three Rising Storm 2 packs as the class skins (`gmod2cs2.py`, shadow build, 1024 textures; hit
boxes fitted and hung on CS2's joints; one LOD, no cloth bones; 75.8 to 78.7 u tall). **Simulated** (compiled offline and drawn in CS2's
poses), not seen in CS2:

| Id | Model | Side | Classes (skin keys) | Look |
|---|---|---|---|---|
| `usboonie` | `ms_usboonie` | US | sniper, infantry | ERDL boonie hat, flak vest |
| `uspeace` | `ms_uspeace` | US | infantry, support | M1 helmet with peace badge, aviators, rolled sleeves |
| `usgunner` | `ms_usgunner` | US | support | olive bandana, flak vest on bare arms, M60 belts, bed roll |
| `usgunbunny` | `ms_usgunbunny` | US | artillery | utility cap, bare chest, jungle trousers |
| `usmcace` | `ms_usmcace` | US | infantry, support | M1 helmet with the ace of spades, flak vest on bare arms, ERDL trousers |
| `usvisorup` | `ms_usvisorup` | US | pilot | cavalry-painted flight helmet, visor up, chicken-plate vest |
| `pavnpith` | `ms_pavnpith` | PAVN | infantry, support, artillery | pith helmet, light khaki, AK chest rig, pack with shovel |
| `pavnleaf` | `ms_pavnleaf` | PAVN | sniper | pith helmet and back dressed with leaves, chest rig |
| `pavnrpg` | `ms_pavnrpg` | PAVN | infantry, support | checked headband, rolled sleeves and trousers, rocket pack |
| `pavnwing` | `ms_pavnwing` | PAVN | pilot | light khaki officer's tunic, peaked cap (the pack has no flight helmet) |
| `vcnonla` | `ms_vcnonla` | VC | infantry, support | non la straw hat, checked scarf, short-sleeved black pyjamas |
| `vcsapper` | `ms_vcsapper` | VC | infantry, support | bare head, checked scarf, torn black pyjamas rolled to the knee |

- **The free PAVN infantryman wears a pith helmet now:** `SKN.pavnInf` is `ms_pavn_inf_pith` (the same body, body group `helmet` = 1). The
  bare-headed `ms_pavn_infantry` stays in the addon; no list and no cache prop names it.
- **Eyes:** seven older skins (`ms_us_army_1/3`, `ms_usmc_1/2`, `ms_us_pilot_1`, `ms_vc_1/5`) had blank white eyes: Source keeps the iris in a
  texture of its own (`$iris`) and the converter took the white alone. Their `eyeball_l/r.vmat` now name a picture with the iris in it.
- **`ms_pavn_officer` converted again** (its pack's heads carry a bare chest that came through the tunic when he looks up): head triangles wholly
  below source height 59 are left out (48) and the neck's lower 180 vertices follow the collar, as in `ms_pavnwing`. Same materials, triangles
  otherwise, ragdoll and hit boxes (19 on CS2's joints; head box radius 5.16 -> 5.12, 1 u lower). Body outside the boxes 7 / 18 / 8 % (rifle idle / crouch
  walk / in air), before 7 / 18 / 8. Pictures: `out/skins/officer_before_after.jpg`, `ms_pavn_officer_hit_20261222.png`.
- Until a map build holds the new cache props (`out/cache_models.json`, 29 models) and the models are compiled, the script does not take the 12 ids
  (they say "not on this map" in the shop) and PAVN infantry draws the VC looks and the officer, SUPPORT the `CONFIG.UNIFORMS` pair.
- Infantry already draws one of several looks by slot (`SKIN_MERGE`), all of these except `pavnsmock` among them. There the item buys the
  choice, not a new look.
- PILOT looks are not sold for other classes, so a pilot on the ground can be recognised.
- A new model needs: the review, a height of 66 to 80, hit boxes on CS2's joints, 0 cloth bones, a row in CREDITS.md, then the steps in
  SCRIPT.md "Adding uniforms".

## Ship (port plan of 16 Dec for the "Next" models; not run, those models are not in the map)

1. **Convert the two Kuma models** (no download: the extract is on disk). Add catalog entries in `create/playermodels/catalog.json`
   (`{"id": 129903045, "author": "Blue_Skies", "chosen": true, "batch": <next>, "slug": "vietnam_helicopter_pilot",
   "mdl": "models/player/kuma/vietnam_helicopter_pilot.mdl", "name": "US Helicopter Pilot (Vietnam)"}` and the same for
   `vietnam_us_marine` / `models/player/kuma/vietnam_us_marine.mdl`), then
   `python -I pipeline.py catalog.json --only vietnam_helicopter_pilot,vietnam_us_marine --no-download --compile` from
   `create/playermodels` with `PM_MODE=shadow` (the current method: `docs/creation/gmod-playermodels.md` "Shadow skeleton" and the
   16 Dec rollout; ragdoll_fix is applied by the pipeline). Under the watchdog if it may pass 2 minutes. Compiles go to the library
   addon `gmod_playermodels`, not to mg_monsoon.
2. **Review** before any repack: `python review.py catalog.json --slugs vietnam_helicopter_pilot,vietnam_us_marine,bill_vietnam,marine_aviator,soviet --serve`,
   verdicts in, `--check` clean, `--apply`. (Memory rule: changed models need review.py verdicts before repack.) Look at `cs2view.py`
   output for neck / shoulder stretch and the hands on the gun (`<slug>_hands.png`).
3. **Copy into the map's content tree** `out/addon/`: `models/player/gmod/<slug>/` (vmdl + body dmx) and
   `materials/models/player/gmod/<slug>/` from the library content addon (`content/csgo_addons/gmod_playermodels`). Also refresh the
   four existing copies: the mg_monsoon ones are the older non-shadow builds (no `<slug>_shadow.json`, vmdl differs from the library).
4. **Cache**: append the shipped paths to `out/cache_models.json`, regenerate the vmap entities (world-geo / build), then
   `SKINS_NEXT_ON = true` in `06_cfg_skins.js`.
5. **Credits**: rows in `docs/CREDITS.md` "Garry's Mod player models" for each shipped model (Kemot44 1785838055, Sanikku 563049398,
   181009795, Blue_Skies 129903045 pilot + marine). Private-server builds only (rips; see below). A Workshop build ships none:
   `UNIFORMS_ON false` or `MV_NO_EXT`-style exclusion, as today.
6. **Compile** (skink52 / build track): the new models in the addon, then the map (cache props). Then the in-game checks below.

## Download shortlist (history, 16 Dec: ranks 1 to 5 were downloaded and used, see "Shipped"; the rest needs skink52's yes)

Private-use map: rips are acceptable per skink52's decision, noted per row. Sizes from the Steam API, 16 Dec 2026.

| Rank | Id | Title | Author | Size | Fills | Licence / rip risk |
|---|---|---|---|---|---|---|
| 1 | 3706952186 | Fritz's Rising Storm 2 Vietnam GI Playermodels \| Mr. Blue's Fix | Fritz, fix repost by Mr. Blue | 666 MB | every US class: M1 helmets with covers, flak vests, a radio pack for RTO, boonie / bush hats for SNIPER | RIP: Rising Storm 2: Vietnam (Tripwire / Antimatter). Take this repost, not the original 2118087970 (missing canteen and pouch textures) |
| 2 | 2383318576 | PAVN & ARVN Playermodels | Octavius | 275 MB | T RIFLEMAN / SUPPORT (`pavn_infantry`), ASSAULT (`pavn_special_forces`), RTO / officer (`pavn_officer`) | RIP: Rising Storm 2. Same art family as rank 1: matched quality across both sides |
| 3 | 2385459724 | Rising Storm 2 Vietcong Playermodel Pack | Sleeping Sootman | 443 MB | T ASSAULT, SNIPER, AT (5 heads, interchangeable outfits and headgear) | RIP: Rising Storm 2 |
| 4 | 1915494812 | [VJ] Military SNPCs - US Vietnam Soldiers (NPCs & PMs) | Mendes | 95 MB | US PILOT (9 "Vietnam Pilots" with flight helmets), extra GIs | likely RIP (credits list several modellers; Bill from L4D2) |
| 5 | 3177224435 | [PM] People's Army Of Vietnam (PAVN) Playermodels | not read | 488 MB | **T PILOT** (its Airforce variant: the only NVA aircrew candidate found), T officers, recon | RIP: Military Conflict: Vietnam (credited). Variants include modern PAVN branches: pick only the period-looking ones |
| 6 | 189078975 | COD BO NVA and Vietcong NPCs and Playermodels | Professor Heavy | 26 MB | T all classes (bodygroups / skins) if the RS2 packs are too big | RIP: Call of Duty: Black Ops (Treyarch) |
| 7 | 2513128712 | Generic Helicopter Pilot - Playermodels | author's own work ("don't reupload without my permission") | 30 MB | US PILOT / door gunner (4 helmets, visor up / down) | own work, private use only; modern helmet, so after rank 4 and the Kuma pilot |
| - | 3688404743 | Military Conflict: Vietnam - Character Models & Headwear | GenericName | 1.37 GB | everything, but they are **posing props, not player models** | RIP: MCV. Too much rigging work; skip |

None is in `C:\source1\playermodels\extract` (checked). Ranks 1-3 are the AAA step (Unreal 3 / 4 era assets, far denser than the
2013 Kuma models); 4-5 fill the two pilot gaps. Each goes through the same Ship steps (catalog entry, `pipeline.py` shadow, review,
copy, cache). Disk: ranks 1-3 are about 1.4 GB of downloads; `C:` was full on 10 Nov, so extract to the offloaded `playermodels\extract`.

## In-game checks (Playtest after the compile)

1. Every class skin: held weapons normal size (not giant), first-person arms right, ragdoll right.
2. Every T and CT class after a class change in the briefing room: the model changes (log `skinSets` in the perf line).
3. Pilots: boarding the pilot seat changes the model while the pawn is hidden in the seat: it must stay hidden (scale / alpha) and come
   back visible on exit / bail-out, at the right size.
4. Nobody on CT ever shows the white-shirt `us` model.
