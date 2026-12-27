# mg_trenchwarfare: Workshop page and pre-upload checklist

AI-generated (Claude) for skink52. Remaster step 10 (12 Nov 2026). Shape from [docs/creation/workshop.md](../../../docs/creation/workshop.md).
Licence and IP detail: [WORKSHOP_COMPLIANCE.md](WORKSHOP_COMPLIANCE.md); the models and their sources: [ASSETS.md](ASSETS.md).

**State: not uploaded, and not uploadable yet.** Every licence question now has an answer (steps 11 and 12, 12 Nov 2026), but the
three replacement weapons and the replacement template sounds are staged, not deployed, and the remaster has not been played yet
([TESTING.md](TESTING.md)); the [checklist](#pre-upload-checklist) says what is left.
A private-server build is fine as it is.

## Files

| What | Repo copy (this file) | Staged copy (deployed by `tools/deploy_tw.py`, lists 33 and 10) | Lands in |
|---|---|---|---|
| Steam description (BBCode) | [Description](#description-bbcode) | `out/step33/addon/mg_trenchwarfare STEAM DESCRIPTION.txt` | content addon root, as `mg_trenchwarfare STEAM DESCRIPTION.txt` |
| Credits | [CREDITS.txt](#creditstxt) | `out/step33/addon/CREDITS.txt` | content and game addon roots |
| Licence files | `../LICENSE`, `../LICENSE-CC-BY-NC-4.0.txt` | the same files | content and game addon roots |

`out/` is not in git, so this file is the repo's copy of the description and the credits. Since 23 Dec 2026 change them **here only**: `tools/build_step33.py` takes both code blocks below into `out/step33/addon` and list 33,
which replaces the two files of step 10 (they still name the old weapon models).
The Workshop item is the compiled **game** folder (`game\csgo_addons\mg_trenchwarfare`), so CREDITS and both licence files go there as well.
The description file in the content addon is skink52's per-map copy: if they have edited it there, take the edit over into this file first (`build_step33.py` stops otherwise).

## Page

- **Title:** `mg_trenchwarfare - WW1 Western Front`
- **Tags:** Map; game mode Custom. Pick from Steam's list at upload; no other game's name in any tag.
- **Visibility:** private or friends-only for the first upload, until TESTING.md sections A-T pass on the uploaded item.
- **Preview image:** 1024 x 1024 under 1 MB, of this addon only and taken after the weapon replacements. Use `python3 ../../create/loading.py workshop <in.png> <out.jpg>`.
  Before in-game captures exist, the loading slides (`panorama/images/map_icons/screenshots/1080p/mg_trenchwarfare*.png`) are the gallery, labelled as renders.
- **Description:** below, 6,690 of Steam's 8,000 characters. Written anew on 26 Dec 2026 for the build after the mines build of 25 Dec; every number in it was read from `src/modules/00_config.js`. Rules, commands and mines are the same in both builds; new are the server's gun switch and the gun skins, which only a server's own shop hands out (the text says so).
- **Change notes:** the first upload's notes are the "What's new in the remaster" list. Paste what was posted, exactly, under
  [Change notes as posted](#change-notes-as-posted).

## Pre-upload checklist

From [WORKSHOP_COMPLIANCE.md](WORKSHOP_COMPLIANCE.md) "Steps for a Workshop build". Tick each one and record what was decided, here or in that file.

- [ ] **Gewehr 98 (`weapon_awp`) must be replaced.** The deployed model is a rip from another game. **Replacement built, test-compiled
      (0 failed) and credited (12 Nov 2026, step 11):** "Free Mauser Gewehr 98" by lawlordp, CC BY 4.0, via Objaverse
      ([ASSETS.md](ASSETS.md#weapon-replacements-step-11); janovich3D's was rejected: its author did not model it). Left: deploy
      `out/step11/deploy_files.txt`, force-compile the four vmdls it names, look at it in game. Tick when that is done.
- [ ] **Luger P08 (`weapon_glock`): CC BY-ND 4.0.** An adapted version may not be shared. **Replacement built, test-compiled (0 failed)
      and credited (step 11):** "Luger - Game ready asset" by Burdock, CC BY 4.0. Left: the same deploy and compile, and delete the old
      `luger_p08_bullet*` / `luger_p08_material*` materials (CC BY-ND content) from both addon roots, as the deploy list says. Tick then.
- [ ] **Lee-Enfield SMLE (`weapon_ssg08`) must be replaced.** The deployed mesh is TurboSquid 1907112 "Lee Enfield MK1 Low-poly PBR
      Free" (same date and the exact 10,337 faces), licensed for editorial use only, which rules out a game. **Replacement built,
      test-compiled (0 failed) and credited (12 Nov 2026, step 12):** "Lee Enfield MKIII" by Moony_State, CC BY 4.0, via Objaverse
      ([ASSETS.md](ASSETS.md#licence-replacements-step-12)). Left: deploy `out/step12/deploy_files.txt`, force-compile
      `lee_enfield.vmdl` and `lee_enfield_mag.vmdl`, look at it in game. Tick when that is done.
- [x] **Mondragón M1908 (`weapon_g3sg1`): source confirmed (step 12).** "Mondragón M1908" by DilanMendozaHer, Sketchfab
      2cfae8885fe747feaeb6068133f5fb38, CC BY 4.0: same 24,674 faces, 16 materials / 16 textures and the same parts layout as our
      Blockbench file. No model change; the credit is in CREDITS.txt and the description.
- [x] **Canon de 75 (`models/tw/ext/gm_canon75`): licence confirmed (step 12).** "France M1897 75mm Cannon(Custom modified)" by
      DopamineWarlock, Sketchfab eb6c4b6b18324e64992615e04b60d2ab (Objaverse 000-105), CC BY 4.0: the page soap's item links, and the
      shipped variant (24,552 faces = our LOD0). No swap; credited. (The fallback route, if ever needed: `tools/tw_models.py` `SWAPS`
      `gun_75mm` -> `ext/gun_75mm`, rerun `tools/patch_models.py` and the chain.)
- [ ] **The six guns made in code (23 Dec 2026) replace all six weapon models above.** The description and CREDITS.txt below are written for the build
      that has them: no Sketchfab weapon is named any more. Before pasting either: `python tools/check_guns.py` passes on the deployed files (it refuses an old
      model and the old credits) and `python tools/check_guns.py --game` on the compiled ones. A gun that still ships its old model needs its line back from [Credits that go](#credits-that-go-with-the-old-weapon-models).
      Delete the old models' files (`lewis_mk1`, `scope` and the old textures of the other five) from both addon roots: the game folder is what is uploaded.
      Tick when done.
- [ ] **Credits filled in.** Done in `out/step10/addon/CREDITS.txt`, the [CREDITS.txt](#creditstxt) copy below and the description
      (12 Nov 2026, step 12: every weapon, the Canon de 75, the sounds note; the `<<FILL IN ...>>` line is gone). Left: redeploy
      (list 33 carries both files since 23 Dec 2026). Tick then.
- [ ] **Template sounds.** `sounds/bird_01-06`, `interior_01` and `vent_01` are Valve's CS2 addon template files (byte-identical;
      `interior_01` carries a commercial sound-library label), so their terms outside CS2 are unknown. The map never plays them, but the
      template's `ambient_example.*` events name them, so they compile into the addon. **Replaced by synthesised wavs of the same names**
      (`python tools/sounds.py --template-wavs out/step12/addon`, test-compiled 8 / 0 failed), staged in step 12. Left: deploy and
      force-compile `sounds/*.wav`. Tick then.
- [ ] **Stray files.** Since 26 Dec 2026 `python tools/prune_game.py --move <store>` takes all of them out of the **game** folder, which is what is uploaded (after the last map build; it moves, never deletes). It covers this older list:
      - any `models/tw/ext/gm_*` and `materials/models/tw/ext/gm_*` other than `gm_canon75`;
      - the old weapon `_c` files once the weapons are replaced (step 11 overwrites same-named files; the old Luger's
        `luger_p08_bullet*` / `luger_p08_material*` materials and any older `gewehr98_*` / `luger_p08_*` `.vtex_c` stay behind);
      - the unused tw1-tw35 HUD pictures and wavs listed in `out/step8/deploy_files.txt`.
- [ ] **CREDITS.txt, LICENSE and LICENSE-CC-BY-NC-4.0.txt** are in the game addon root (step 10's deploy list puts them there).
- [ ] **No other game's names, logos or screenshots** in the title, tags, description or images. Mention real equipment only
      (Gewehr 98, Winchester 1907, SPAD VII, Fokker Dr.I).
- [ ] **TESTING.md** sections A-T passed, at least A (compile) and C-J (play). The status line in the description matches what was reached
      (the [docs/reference/compatibility.md](../../../docs/reference/compatibility.md) words: say "playtested" only after a real playtest).
- [ ] **After upload:** put the item id in the description (`host_workshop_map <id>`) and in [TESTING.md](TESTING.md) U1. Paste the posted change
      notes below.

## Description (BBCode)

The same text as the staged `mg_trenchwarfare STEAM DESCRIPTION.txt`; paste it into the Workshop page as it is.

```
[h1]Trench Warfare: rifles, mortars, biplanes and mines on the Western Front, 1917[/h1]

German infantry on one side of a shell-torn valley, British on the other, no man's land between them. Shoot from the fire step, crew a mortar, fly a biplane or dig in under the enemy's line. Up to 64 players. The whole game runs inside the map: [b]no plugins needed[/b].

[h2]The front[/h2]
[list]
[*][b]The trenches[/b] - a fire trench and a support trench on each side, with fire steps, shelters and dressing stations
[*][b]No man's land[/b] - barbed wire, wrecked tanks, mud and flooded shell holes
[*][b]The wood[/b] in the north - opens after 15 kills or 2 minutes
[*][b]The mines[/b] in the south - opens after 20 kills or 2.5 minutes: an old mine from before the war, its rails running from one army to the other until they were blocked under the front, with two ways down on each side, galleries and a hall
[*][b]The aerodromes[/b] - five SPAD VII for the British, five Fokker Dr.I for the Germans
[/list]
Rounds are fought at night, at dawn or at dusk, about half of them with a shower of rain. At night star shells light the field for a few seconds.

[h2]How to win[/h2]
The first side to reach the points limit wins (60 to 300 points, more with more players), or the side ahead after 8 minutes.
[list]
[*][b]Kill an enemy:[/b] 1 point. Shoot down an aircraft: 3
[*][b]Raid:[/b] get into the enemy's trenches and stay alive there: 1 point every 4 seconds
[*][b]Sabotage a mortar:[/b] hold E at the enemy's tube for 3 seconds: 5 points, and it is out for 45 seconds
[*][b]Blow a charge:[/b] hold the room under the enemy's line for 10 seconds with no enemy in it: 5 points, and his mortars are out for a minute. The fuse burns for 10 seconds more, then the room blows up: get out
[*][b]Barrage:[/b] fall well behind, and your guns shell the enemy's fire trench. When they stop, your raids score double for half a minute
[/list]

[h2]Roles[/h2]
The map gives you a role, or you choose one in chat.

[b]RIFLEMAN[/b] - bolt-action rifle and pistol: Gewehr 98 and Luger, or Lee-Enfield and Colt M1911. Three kills in one life earn a self-loading rifle with 20 rounds: the Mondragon (Germans) or the Winchester 1907 (British). A dressing station heals you. In the mines, hold E at the bomb store for a grenade; the listening post tells you where enemies are running.

[b]MORTAR CREW[/b] - two mortars a side, two men each. One aims at the map table: E to start, WASD to move the mark, MOUSE1 to set the target, SPACE to fire. The other takes a round from the ammunition box and loads it, both with E. One man can do both jobs, only slower. Two mortar kills in one life earn gas shells (R at the box).

[b]PILOT[/b] - up to five a side, two sorties, then back to the trench. The mouse steers, W / S throttle, A / D roll, MOUSE1 guns, MOUSE2 bomb (two, then 18 seconds to re-arm), E changes between first person and the view from behind. Fly low over enemies to mark them on your mortars' map. Rifles can bring you down.

[h2]Commands[/h2]
[code]!infantry   be a rifleman
!mortar     join a mortar crew, if there is room
!air        fly, after your next death
!random     let the map choose
!roles      who does what on your side
!swap       self-loader or bolt rifle (also SHIFT+E)
!pos        your position, for fault reports[/code]
Riflemen and mortar crews can change places at once when they are out of the fight.

[h2]For server owners[/h2]
[list]
[*]Map [b]mg_trenchwarfare[/b], game type Custom, up to 64 players. The map sets its own cvars: 8-minute rounds, 42 minutes a map, respawn on both sides.
[*]Bots: none by default. To add some, use bot_quota_mode normal and any bot_quota except 10, with bot_path_require_reachable_goal 0, or they stand still.
[*]Dedicated servers use the WarWeapons plugin (CounterStrikeSharp) for the WW1 guns. It works on a dedicated server; with this map it is not tested yet.
[*]Players who come for the map alone wear the normal uniform and carry plain guns. Other uniforms, two camos and gold for the guns exist only where a server's own shop sells them.
[*]May conflict: AFK managers that judge by position, noblock / anti-stuck, third-person or FOV changers, loadout givers, spawn protection.
[*]Rain by hand: ent_fire tw_rain FireUser1 starts it, FireUser2 stops it.
[/list]

[h2]Credits[/h2]
Map, script and original assets, the six guns among them: skink52. Code written by an AI coding agent (Claude, by Anthropic) under skink52's direction; it also generates the terrain, props, textures and sounds. Source: https://github.com/skink52/cs2mapping (projects/trenchwarfare-cs2)

Soldier models: Battlefield 1, (c) Electronic Arts / DICE. Garry's Mod versions: British by Fordring (Steam Workshop 1966634203); German by Bob, assembled by ComradIvan18 (3716661506), and parts by Scientist Walter, who credits Rokkira (3449723119). Small parts of those packs may come from other games. Private use, credited, no licence granted: they belong to their owners, and this map claims no rights in them. If you own something used here and want it removed, leave a comment and it will be taken out.

Models from Sketchfab, CC BY 4.0 (http://creativecommons.org/licenses/by/4.0/), converted for CS2: "Mortier de 58 mm type 2" by mrpolarbear; "A7V 'Wotan' tank" by IvanKoliada; "Renault FT 1917 game-ready model" by kraytay; "75mm Field Gun" by kisotsu; "Bl 8 Artillery Howitzer MkV" by Zanderart; "Army Stretcher" by 4mecharmi; "British WW1 Military Helmet (Broken and New)" by noodlepirate; "German Stahlhelm m16 (ww1)" by janovich3D; "German Field Telephone" by rayferric; "Burnt Stump" by dunathan; "Vintage petrol can" by jkillgore; "Spad S VII" and "Dr1" by manilov.ap; "France M1897 75mm Cannon(Custom modified)" by DopamineWarlock, reached through soap's Garry's Mod conversion (Steam Workshop 3576805717).

Some sounds layer Counter-Strike: Global Offensive recordings under synthesised parts. Foliage, ground materials, particles and weapon animations are Counter-Strike 2 stock assets (Valve). Full list: CREDITS.txt in the addon.

Licence: free for non-commercial use, including community servers (donation and VIP servers are fine) as long as the map is not sold or paywalled. Code: PolyForm Noncommercial 1.0.0. Original art, sounds and map: CC BY-NC 4.0, "mg_trenchwarfare by skink52". This does not cover the third-party models named above. Not affiliated with, sponsored by or endorsed by Electronic Arts, DICE, Valve or any author named above.

[h2]Status[/h2]
[i]Build of 28 December 2026, still being tested: please report faults (type !pos and quote the line).[/i]

[i]Private server build: shared with friends only, not for public release.[/i]
```

## CREDITS.txt

`tools/build_step33.py` stages this text (list 33); `out/step10/addon/CREDITS.txt` is the version before it, with the old weapon models. It keeps every line of the addon's earlier CREDITS.txt and adds the Canon de 75
and the synthesised-sound notes (step 12: every licence answered). 23 Dec 2026: the six weapon models are this project's own, so their six credits
went ([below](#credits-that-go-with-the-old-weapon-models)).

```
mg_trenchwarfare by skink52. Map generator, procedural props/textures, HUD and scripts were written by an AI (Claude).

Third-party models (Sketchfab, CC BY 4.0 - https://creativecommons.org/licenses/by/4.0/), converted for CS2:
- "Mortier de 58 mm type 2" by mrpolarbear
- "A7V 'Wotan' tank" by IvanKoliada
- "Renault FT 1917 game-ready model" by kraytay
- "75mm Field Gun" by kisotsu
- "Bl 8 Artillery Howitzer MkV" by Zanderart
- "Army Stretcher" by 4mecharmi
- "British WW1 Military Helmet (Broken and New)" by noodlepirate
- "German Stahlhelm m16 (ww1)" by janovich3D
- "German Field Telephone" by rayferric
- "Burnt Stump" by dunathan
- "Vintage petrol can" by jkillgore
- "Spad S VII" by manilov.ap
- "Dr1" by manilov.ap
- "France M1897 75mm Cannon(Custom modified)" by DopamineWarlock,
  https://sketchfab.com/3d-models/france-m1897-75mm-cannoncustom-modified-eb6c4b6b18324e64992615e04b60d2ab
  (the Canon de 75 field gun, models/tw/ext/gm_canon75; reached through soap's Garry's Mod conversion, Steam Workshop
  item 3576805717 "WW1 French Canon de 75mm 1897", which credits this model; converted to a CS2 static prop with new LODs)

Soldier player models: Battlefield 1, (c) Electronic Arts / DICE, through Garry's Mod Workshop packs, converted for CS2:
- British by Fordring (Steam Workshop item 1966634203)
- German by Bob, assembled by ComradIvan18 (Steam Workshop item 3716661506)
- Two shop uniforms: parts by Scientist Walter, who credits Rokkira (Steam Workshop item 3449723119)
Small parts of those packs may come from other games. Private use, credited, no licence granted: they belong to their owners, and this
map claims no rights in them. The licence below does not cover them.

Changes to the Sketchfab models: converted to CS2 models, re-scaled, LOD meshes added to some; the petrol can, Stahlhelm pair and field telephone simplified to fewer triangles; the stretcher's camouflage canvas re-coloured as plain canvas.
Stock CS2 foliage, ground materials and sounds by Valve.
Stock CS2 textures re-used on the procedural props (boards, rust, mud, maple bark) by Valve.

Original to this addon: terrain, trenches, mine galleries and the procedural props; the six weapon models (Gewehr 98, Lee-Enfield,
Luger P08, Colt M1911, Mondragon M1908, Winchester 1907), modelled in code with no third-party model, texture or photograph in them
and moved by Counter-Strike 2's own weapon animations, and their skins; four spare soldier models (generated
with Tripo, rigged by this project's tools), worn only if the ones above are missing; HUD art, radar, plotting-board maps, loading slides and map icon; the game script.
Sounds: every file in sounds/tw/ (mortars, impacts, aircraft, whistles, rain on tin, the front's ambience) is built by this
project's code from noise, tones and Counter-Strike's own (Valve) recordings; sounds/bird_01-06, interior_01 and vent_01 are synthesised
(stand-ins for the CS2 addon template's files of the same names). Other sounds are Counter-Strike 2 stock.

Licence: free for non-commercial use, including game servers (donation / VIP servers are fine) as long as the map itself is not
sold or paywalled. Code: PolyForm Noncommercial 1.0.0 (LICENSE). Art, models, sounds and maps made for this project:
CC BY-NC 4.0 (LICENSE-CC-BY-NC-4.0.txt), "mg_trenchwarfare by skink52". Third-party models above keep their own licences.
Source: https://github.com/skink52/cs2mapping (projects/trenchwarfare-cs2)

Not affiliated with or endorsed by Valve.
```

## Credits that go with the old weapon models

Until 23 Dec 2026 the weapons were these converted Sketchfab models (CC BY 4.0). Their lines leave CREDITS.txt, and their names the description, in the build that ships the six guns made in code. If one of
them is still in the addon, its line stays in both.

```
- "Lewis Mk1" by MaX3Dd (weapon model, CT streak weapon on weapon_scar20)
- Colt M1911 by Ole Gunnar Isager (weapon model, CT pistol on weapon_hkp2000)
- "Free Mauser Gewehr 98" by lawlordp (shown as Milantique, now Foolish Me Studios),
  https://sketchfab.com/3d-models/free-mauser-gewehr-98-a4a6399f343143c883e090362bd6222d
  (weapon model, T rifle on weapon_awp; wood and steel re-coloured, bolt handle turned to the closed position, period scope added)
- "Luger - Game ready asset" by Burdock,
  https://sketchfab.com/3d-models/luger-game-ready-asset-365c3bfd19494dfea145fb4e5d15d0bc
  (weapon model, T pistol on weapon_glock; a magazine block added inside the grip for the reload)
- "Lee Enfield MKIII" by Moony_State (formerly Giuliano.Sgroi),
  https://sketchfab.com/3d-models/lee-enfield-mkiii-f6a2160daf134071a84e3cae5f831875
  (weapon model, CT rifle on weapon_ssg08; bayonet, sling and loose cartridge left out, textures reduced to 2048, period
  telescopic sight added)
- "Mondragon M1908" by DilanMendozaHer,
  https://sketchfab.com/3d-models/mondragon-m1908-2cfae8885fe747feaeb6068133f5fb38
  (weapon model, T streak weapon on weapon_g3sg1; drum magazines, spare magazine and cartridges left out, procedural wood
  and steel materials, period telescopic sight added)
```

## Change notes as posted

Paste each update's notes here exactly as posted, newest first (template: [WORKSHOP_CHANGELOG.md](../../../docs/creation/templates/WORKSHOP_CHANGELOG.md)).

- Nothing posted yet.

## Change note, build of 28 December 2026

> New: one old mine under the front, its rails running from one army to the other, with solid furniture to take cover behind. Hold the enemy's charge room and the charge now really goes off: ten seconds to get out. New hats for the soldiers, aircraft start in first person, shorter messages, spades and rifles lean against the walls. The HUD works with 64 players, and everybody comes back after a death.
