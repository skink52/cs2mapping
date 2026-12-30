# CS 1.6 in CS2 (cs16_dust2, cs16_train, cs16_nuke; mg_cs16)

CS2 addons that play like Counter-Strike 1.6: de_dust2, de_train and de_nuke converted from the 1.6 maps, and a map script
that brings the 1.6 rules, money, buy menu, HUD, radio, gun sounds, player models and guns.

- **cs16_dust2, cs16_train, cs16_nuke** (5 Dec 2026 on), **cs16_inferno, cs16_aztec** (30 Dec 2026): one addon per 1.6 map, one arena with the map's own bomb sites, up to
  32 v 32 (6 Dec 2026, r9; until r8 the map was built twice, one copy far above the other, two 16 v 16 arenas: `CS16_STACK=2`).
- **mg_cs16** (the first version, retired 6 Dec 2026: one map per addon from now on): the three maps side by side in one map.
  `build_all.sh` without a map still builds it.

> **AI-generated code.** The tools and the map script were written by an AI (Claude) and are only partly tested in CS2.
> Check [docs/TESTING.md](docs/TESTING.md) before running it on a server.

> **No 1.6 content is in this repository.** The maps, textures, HUD pictures, menu texts and sounds are made on your
> own computer from your own Half-Life / Counter-Strike 1.6 install. Don't publish the built addon without the rights to
> that content.

## How it plays

- **Arena** (cs16_<map>). Everyone plays the one map (two-copy builds, `CS16_STACK=2`: fewer than 33 players the lower arena,
  33 or more both, `!lower` / `!upper` ask for one).
- **Maps** (mg_cs16). Fewer than 25 players: one map. 25 to 44: two maps. 45 or more: three (never more maps than the smaller
  team has players). The map set moves on every 10 rounds. `!dust2`, `!train`, `!nuke` ask for a map.
- **Rounds.** Each map plays a 1.6 bomb round (6 s freeze time, 3 min, C4 45 s, 1.6 win rules). The CS2 round ends when
  every map is decided; the side that won more maps wins it. Once one map is done the others get at most 90 seconds more
  (planted bombs still play out).
- **Money.** $800 start, $16000 max, 1.6 round rewards and losing-streak bonus (kept per map), +$300 a kill,
  -$3300 for a teammate. Round money arrives when the next round starts, as in 1.6.
- **Buying.** CS2's buy menu is off. Press **E** (use) in a buy zone during the buy time (freeze time + 90 s) for the
  1.6 buy menu, with 1.6 items, prices and pictures. Chat works too: `!buy`, `!ak47`, `!m4a1`, `!vesthelm`, `!primammo`,
  `!rebuy` (all the 1.6 buy names). A bought gun has one magazine, as in 1.6; one click on primary / secondary ammo fills it.
- **Weapon models.** The 23 guns are the 1.6 models; the Elites, HE / flash / smoke grenades and C4 are Counter-Strike: Source's;
  the default CT and T knives are the 1.6 knife. A knife from a player's own inventory keeps its look (the `!knife` swap
  was removed 7 Dec 2026: CS2 took the knife away and gave nothing back). The P2000, which 1.6 doesn't have, is the 1.6 USP without its silencer. The AUG and SG 553
  have no scope zoom.
- **Damage.** 1.6 weapon damage and range falloff, 1.6 hit groups, 1.6 armour, knife (stab 65, x3 from behind),
  HE grenade, C4 blast and fall damage. CS2 still decides what was hit.
- **HUD.** CS2's own HUD, with the 1.6 buy, class and radio menus and centre messages. CS2's health and ammo boxes can't be
  hidden without hiding chat as well, so the 1.6 HUD (health, armour, round timer, money with +/-, ammo, buy zone / C4 / defuse
  kit icons, made from the 1.6 sprites) is off by default (`HUD_MODE: 'off'`); `!hud raised` (above CS2's boxes) or
  `!hud classic` (1.6 positions) turns it on for one player.
- **Players.** The eight 1.6 player models, rebuilt on CS2's player skeleton so CS2's animations, hit boxes and ragdolls
  work with them, chosen in the 1.6 class menu (`!class` opens it again; `MODELS_16: false` uses CS2 agents instead).
  The bomb carrier wears the 1.6 bomb pack and CTs with a defuse kit wear the kit, as in 1.6.
  CTs get the USP instead of the P2000, everyone spawns with 1.6 spare ammo and no armour. 1.6 movement settings and
  jump height.
- **Sound.** 1.6 gun, knife, grenade and C4 sounds; 1.6 radio at round start (CS2's announcer says the results and the bomb: `RESULT_RADIO`),
  "Fire in the hole".
- **Bots.** CS2 bots play and buy 1.6 gear when they spawn.

The weapons are CS2's own, mapped to the 1.6 roster (e.g. CV-47 = AK-47, K&M .45 = USP-S, Schmidt TMP = MP9,
Krieg 550 = SCAR-20); their recoil and movement speed stay CS2's. 23 of them wear the 1.6 gun model (rigged onto the CS2 gun's
skeleton, so CS2's animations work); the dual Elites, knife, grenades and C4 stay CS2's. The first-person hands are 1.6's (fingerless gloves,
bare forearms) on CS2's arm and finger bones, holding CS2's guns.

Where it stands and what to check in game: [docs/STATUS.md](docs/STATUS.md#resume-here).

## Building

Needs Python 3 (numpy, Pillow) and Node.js. Paths below are examples.

```
HL=".../steamapps/common/Half-Life"                 # your 1.6 install
ADDON=".../content/csgo_addons/mg_cs16"             # the CS2 addon (made with the CS2 Workshop Tools)
gcc -O2 -o build/cliphull tools/goldsrc/cliphull.c -lm
python3 tools/dump_soundevents.py ".../game/csgo/pak01_dir.vpk" build weapons     # CS2's weapon sound events
python3 tools/sounds.py "$HL/cstrike" "$HL/valve" "$ADDON/soundevents/soundevents_addon.vsndevts" build/soundevents_weapons.json out/addon
python3 tools/convert_map.py "$ADDON/maps/mg_cs16.vmap" "$HL/cstrike" "$HL/valve" out/addon
python3 tools/models.py "$HL/cstrike" <CS2 agent decompiled to ModelDoc> out/addon     # 1.6 player models
python3 tools/shadow16.py "$HL/cstrike" <shadow template> build/shadow16 out/addon       # their bodies again, shadow mode
python3 tools/loading.py out/addon/maps/mg_cs16.vmap out/addon out/game <shot pngs>   # radar, loading screens, icon
python3 tools/hud.py "$HL/cstrike" out/addon
node tools/build.mjs                                  # -> out/addon/maps/scripts/cs16.js
node test/core_test.cjs && node test/mock_cs2.mjs 64 600
```

`tools/build_all.sh <Half-Life dir> <CS2 dir>` runs all of it (with map renders for the loading screens).
`tools/build_all.sh <Half-Life dir> <CS2 dir> <dust2|train|nuke>` builds the arena addon `cs16_<map>` into `out/<map>/addon` and
`out/<map>/game` instead (light probes at 24 u). The 1.6 guns are built once beforehand
(`python3 tools/weapons16.py ...`, then `python3 -I tools/weapons16_build.py out/weapons16 <stock weapon decompiles> out/weapons_build`;
the stock decompiles come from Source 2 Viewer CLI; the Elites, grenades, C4 and knives: `python -I tools/css_extract.py <CS:S>/cstrike/cstrike_pak_dir.vpk <extract>`,
then `python -I tools/items_build.py <stock decompiles> <extract> out/weapons16 out/weapons_build`) and `build_all.sh` copies them into each addon (`CS16_WEAPONS` picks another folder).
Copy `out/addon` (without `_gen`) into the addon's content folder and `out/game` into
`game/csgo_addons/mg_cs16` (or `cs16_<map>`), open the map in Hammer and build. Re-running the converter
on its own output replaces only what it made (vis group `cs16_gen`).

**Lighting checks** (7 Dec 2026: guns went dark in sunlit places three times over). `build_all.sh` stops on any finding of
`python3 ../../tools/mapsanity.py <map.vmap> --light`: a probe volume over 128 voxels an axis, a probe origin in the void, moondome
sky faces, an env_sky with no toolsskybox faces. After each lighting build, before deploying or uploading, run
`python -I tools/probecheck.py <map .vpk> <1.6 .bsp> out/<map>/addon/_gen/maps.json`: it exits 1 when a probe volume's baked sun
disagrees with the 1.6 map. A map edited in Hammer gets the same `mapsanity --light` before its build.

| File | What it does |
|---|---|
| `tools/convert_map.py` | 1.6 BSPs → one `.vmap`: geometry, textures, skies (CS2 env_sky on toolsskybox faces), clips, doors, ladders, breakables, decals, lights, spawns (32 per team), buy zones, bomb sites, vis hints, script entities; `_gen/maps.json` for the script |
| `tools/goldsrc/` | BSP / WAD readers, texture conversion, clip-hull recovery (`cliphull.c`), vis (`vishints.py`: sky faces hidden inside sky brushes left out, Low hints only where there's air or something drawn) |
| `tools/hud.py` | the 1.6 HUD and menus for Panorama from the 1.6 sprites, VGUI pictures and `cstrike_english.txt` |
| `tools/sounds.py` | 1.6 wavs for CS2, the radio events, CS2 weapon events re-pointed at 1.6 sounds |
| `tools/models.py`, `tools/goldsrc/mdl.py` | the 1.6 player models (.mdl) and the 1.6 view-model hands moved onto CS2's player skeleton, with their textures; needs one CS2 agent decompiled to ModelDoc with Source 2 Viewer (`.vmdl` + `_thirdperson_body.dmx`, first-person arms, sleeves, tools preview), whose skeleton, hit boxes, ragdoll, first-person arms and animation graph are reused |
| `tools/shadow16.py` | the 1.6 player bodies rebuilt by the GMod converter in mode `shadow` (create/playermodels `gmod2cs2.py`, through a `.npz` of the GoldSrc model): own proportions, hit boxes on CS2's joints with the 95 / 80 % cover, stock ragdoll; keeps models.py's 1.6 first-person arms (since r18, 20 Dec 2026) |
| `tools/weapons_vdata.py` | the addon's `scripts/weapons.vdata`: CS2's current one with each gun's shot sounds pointed at `cs16.*` events (no CS2 shot before the 1.6 one); `--models` for the 1.6 weapon models (and then 1.6 zoom on the AUG / SG 553: no `aimsight`) |
| `tools/weapons16.py` | the 1.6 guns (`v_*.mdl` at their idle frame, hands left out) as textured GLBs for the weapon builder, with the CS2 weapon each replaces |
| `tools/weapons16_build.py` | the 23 1.6 guns as CS2 weapon models: fitted to the stock gun's side silhouette (scale + offset by FFT overlap), centred on its bore, mag / slide / bolt by texture name (a mag texture's pieces outside the stock mag stay put), stray parked parts dropped, back faces on one-sided guns (Galil, FAMAS), the P2000 from the 1.6 USP; writes `weapons16_models.json` for `weapons_vdata.py --models` and a `<gun>_fit.png` each |
| `tools/items_build.py` | the Elites, HE / flash / smoke grenades and C4 from Counter-Strike: Source (`v_*.mdl`, hands left out) and the 1.6 knife on both default knives and the Classic Knife, each fitted to its stock CS2 skeleton (24 turns + small turns, scale, FFT position over three views; parts by CS:S bone name or the nearest stock part); writes into `out/weapons_build` / `weapons16_models.json` like the guns, and `<item>_fit.png` |
| `tools/steam_description.py` | the Steam Workshop description (BBCode) of each arena addon, into its content folder |
| `preview/ws_*.py`, `ws_view.html` | Workshop page art: icon and gallery renders of each map ([docs/workshop.md](docs/workshop.md)) |
| `tools/shots.py` | the loading-screen camera shots of an arena addon (T spawn, CT spawn, bomb site A) |
| `preview/silhouette.py` | front and side silhouette of a converted player model against the 1.6 original (and a stock agent): the shoulder / neck check |
| `tools/probes.py` | light probe volumes in tiles of at most 120 voxels an axis (CS2 widens the voxels of a bigger one), each with its origin in air reachable from the spawns (an origin in the void bakes the tile inside out); `convert_map.py` uses it, and `probes.py <in> <out> <bsp> <maps.json>` re-tiles an existing map |
| `tools/relight.py` | lamps for every fixture that glows in 1.6 (its faces carry one flat full lightmap colour) and has none, brush entities included; `convert_map.py` uses it, and `relight.py <in> <out> <bsp> <maps.json> --vpk <compiled>` adds them to an existing map and lists each floor cell before / after |
| `tools/lightgrid.py` | 1.6's baked light and CS2's on every cell of the floor players can reach (`--vpk` a compiled map) |
| `tools/probecheck.py` | checks a compiled map's baked light probes: per volume, baked sun against a sun ray traced through the 1.6 hull, and the up-facing probe light (decodes with Source 2 Viewer CLI); exit 1 when a volume is WRONG |
| `tools/skyshell.py` | removes the moondome sky meshes from an existing map and copies the toolsskybox shell back from the build where it is missing |
| `tools/build_new.sh` | a further map from an installed one: `build_new.sh <Half-Life> <CS2> <inferno\|aztec>` |
| `tools/extras16.py` | water, grass sprites, plants, rain and thunder of a 1.6 map (de_aztec) |
| `tools/fix_nav_seeds.py` | puts a nav seed over a T and a CT spawn of every sub-map in an existing vmap (dust2 had no nav) |
| `tools/loading.py` | radar overview (the three maps of `mg_cs16`, or both copies of an arena addon), loading screens, map icon |
| `tools/build.mjs` | joins `src/` into the map script |
| `src/core/` | 1.6 rules as plain functions (damage, armour, money, buying, map split, round results) |
| `src/cs2/` | the CS2 side: settings (`00_config.js`), HUD, menus, buying, damage, sound, rounds, events |
| `test/` | rule checks against 1.6 numbers; a 64-player mock of CS2's script API |
| `preview/` | top-down and 3D check renders of the converted maps, a HUD preview |

Settings are at the top of `src/cs2/00_config.js` (round time, map split, which 1.6 rules apply, HUD, sounds).

## Credits

- de_dust2 by David Johnston (DaveJ), de_train, de_inferno and de_aztec by Chris Auty, de_nuke by Jo Bieg. Counter-Strike by Valve.
- 1.6 rule numbers checked against [ReGameDLL_CS](https://github.com/s1lentq/ReGameDLL_CS).
- Workflow and CS2 findings from skink52's cs2portdocs, hellmatch-cs2, space-racer-cs2 and cs2-fighter.

## Licence

Free for non-commercial use: copy, change, share and run it, including on game servers (donation/VIP servers are fine). Not to be sold, paywalled or built into a paid product or service. Code: [PolyForm Noncommercial 1.0.0](LICENSE). Art, models, sounds and maps: [CC BY-NC 4.0](LICENSE-CC-BY-NC-4.0.txt). See [LICENSE](LICENSE) for third-party parts that keep their own terms.

## Shared files

`test/types/point_script.d.ts`, `tools/dmx9.py`, `tools/vpk.py` are master copies from [cs2mapping](https://github.com/skink52/cs2mapping) (`create/libsync.json`). Change them there and run `python3 create/libsync.py push`, or if a fix lands here first, `libsync.py pull` it into cs2mapping. `libsync.py check` shows drift.
