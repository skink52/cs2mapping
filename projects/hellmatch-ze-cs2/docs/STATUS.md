# Hellmatch ZE: status

**COMPLETE (19 Nov 2026), awaiting skink52's first playtest.** Every tracker row is done and checked as far as it can be without
CS2 (simulated / compiled). Handoff: `map mg_hellescape`, `bot_quota 16`, then `TESTING_HELLESCAPE.md` (all four levels, classes,
boss takeover, round rules). Playtest findings start the next round of work (new tracker rows; tune CONFIG.ZE first).
Before uploading to the Workshop: put the item ID into `docs/WORKSHOP_DESCRIPTION.txt`; art is in `out/workshop/`.

Design, findings and the phased plan: `projects/hellmatch-cs2/docs/ZE_DESIGN.md` (19 Nov 2026). Read it before any work.
Hellmatch (`projects/hellmatch-cs2`, addon `mg_freedm`) is never modified. skink52 gave full autonomy on 19 Nov 2026 ("you have total
control - do the problem solving independently ... AAA quality, with the hellmatch graphics").

## Resume here
**20 Dec 2026, skink52: playtested fine.** The issues found, such as zombies spawning outside the map bounds, have been addressed. The rows below are not ticked one by one; a failure that turns up later gets a note here.

**16 Dec 2026 (later): random demon class each life, demon-mask status face, zombie spawns kept where the humans can be reached (simulated; built, deployed and compiled 16 Dec, NOT SEEN IN GAME).** skink52's playtest:
- **Class:** the [R] / Mouse 2 / F class choice while dead felt unresponsive, so it is gone. A person gets a random class from the arena's list each life, never the class of their last life (`ZeRound.pickClass`, P_Random, drawn at death so the HUD can say "RISING AS AN IMP / A DEMON / A LOST SOUL"). Bots keep their need-based `botClass`. `zeCycleClass`, `zeClassPick` and the `zeClass` event are removed; Mouse 2 / R is still the ability. README, Workshop description (installed copy replaced too, 7 901 characters), loading slides, TESTING and WORKSHOP_CHANGELOG updated.
- **Face:** a zombie (boss bodies too) shows a horned demon mask in the status bar instead of Doomguy: `tools/zface.py` draws 11 frames into `art/zface/` (calm at pain 0-4, raging 0-4, broken), `tools/hud.py` adds them as `.Face.f42`-`f52`, `zombieFace()` in `src/cs2/30_hud.js` maps Doom's face index. Pain counts against the zombie's own full health (`calcPainOffset`), so the mask cracks as a 300-HP zombie is hurt.
- **Spawns:** zombies appeared behind walls the humans can't reach yet. A new independent flood-fill check (`test/ze_spawn_reach.cjs`, walker `test/ze_reach_walk.cjs`, scenario `ze_spawn_reach`) found 577 of 3 380 spawns cut off at HEAD; now 0 of 3 149 over all 6 levels. Causes fixed in `src/core/75_ze.js`: spawn points in the void (`zePieceAt`), sectors made of separate pieces, monster-blocking lines, moving lifts/closing doors, the level's own monsters placed in sealed pits (now held in reserve), zombie players' "any start" fallback (now reachable starts, then rings round live humans at 512-256, 192/128 only after 2 s). New sidecar key `zombies.keep_out` (one box in ze/e1m1.json: the monster closet behind the south yard bars). Known: e1m1 stage 3 boss MANCUBUS in the pit can't walk to the humans (a stage boss always comes). Round start costs more on e1m1/e1m4 (mock: 35 -> 180 ms; `zePieces` per arena, could be shared).
- Checked: 31/31 scenarios OK, api --strict + tscheck clean. Deployed with tools/deploy.py **with out/addon/maps/mg_hellescape.vmap held back**, so skink52's Hammer-saved vmap (their light_omni2 + light probe volume) is untouched (backup `backups/user_vmap.*`); the rebuilt vmap had the same entities apart from those two, so no map compile was needed. Assets compiled with `build_maps.ps1 assets mg_hellescape` (~12 min for 677 changed files, OK). **tools/deploy.py now holds back an existing content vmap (skink52 edits it in Hammer); `--vmap` replaces it, after diffing with mapdigest.**
- **Zombie first-person frames remade as rendered-then-downscaled art** (skink52: the drawn ones looked "like a flash game" next to Doom's hands). Two approaches were tried in `tools/zviews_lab/`: `blender/` (real 3D in Blender 5.2, ~9 min render) and `painted/` (2.5D height fields lit at 6x, downscaled, PLAYPAL with a light dither, ~2.5 min). The painted set was judged better for all four creatures and ships: `tools/zviews.py` builds from the cached frames in `tools/zviews_lab/painted/src/` (1 s); `--render` re-renders them, `--legacy` gives the old drawn set. Renders and sheets are git-ignored. Deployed + compiled (19 files) 16 Dec, NOT SEEN IN GAME. Second pass the same day: the flesh worm is redrawn as SARG's maw seen from inside (`painted/worm_maw.py`: one fleshy lip, petals rooted in it, gum teeth, darkening gullet; A idle jaw, B open, C clamp, D peeled ring) and the deadflare dash C as fire streaming back off both screen sides (`painted/skull_fire.py`). Deployed + compiled, NOT SEEN IN GAME. Still short of the imp frames: the worm's flesh is one saturated red with fine dither, A has little front-to-back depth, C reads as lips meeting radially. Third pass (skink52: the maw "starts from nowhere", an abrupt circle): the full-view frames (ZDMN B-D, ZSKL A-C, `WIDE` in `tools/zviews.py`) are now drawn on a 560-unit canvas (x -120..440: past 16:9 and 21:9 screen edges) with no oval, and `hud.py` gives the weapon panel chain `overflow: noclip` so they draw past the 4:3 panel (cs2-gotchas: oversized Panorama children get squished). `zviews.py --ingame` / `--ingame-wide` mock 16:9 and 21:9. Deployed + compiled, NOT SEEN IN GAME: check in CS2 that the maw/fire reach the screen edges and are not squished to the 4:3 box. Survival victory (skink52: "VICTORY - SKINK52 15 KIL" cut off): now two big centre lines, "VICTORY" then the top hunter's name (cut to 8) and kills, on a new second centre line `fdm_ctrb` (hud.py `.CtrLine.CtrLine2`; `hudCenter` splits the centre text at \n). Built and simulated (31/31); deployed + assets compiled 16 Dec once the other session's test server was free (with the Hellmatch session's !afk changes, 7181d148); NOT SEEN IN GAME. Converted GMod models (Hellknight DOOM 2016, Hellboy, Kepler Xenomorph arms) were looked at as reference only: id/third-party art is never copied into the Workshop frames.
**16 Dec 2026 (afternoon): lighting bake fixed, map compiled (fast, 1024).** The bake had written nothing ("0 seconds", no `lightmaps/` in the vpk, the warning at the top of the screen) because every surface is unlit and vmaplib writes `bakelighting 0` on every mesh. `tools/vmap_env.py` now adds a hidden 32-unit lit box (`materials/fdm/lightbake.vmat`, `bakelighting 1`) in the sealed pawn booth beside skink52's light; applied to skink52's Hammer vmap (only change: +1 mesh; their light_omni2 and probe volume keys identical; backup `backups/litbake_vmap.20261216_1500/`). Compiled with `BUILD_LMRES=1024 BUILD_LMQ=1 build_maps.ps1 mg_hellescape` (new env override, 2 min, OK): the vpk now has all 7 lightmap files. NOT SEEN IN GAME: check the warning is gone. Note the vmap Hammer saved was 1.33 MB, ours 1.10 MB for the same entities (our DMX writer, not lost content).

**16 Dec 2026: sounds silent after skink52's Hammer bake: not a map fault, fixed by loading again.** skink52 baked in Hammer (00:36-00:44: one `light_omni2` and an `env_combined_light_probe_volume` at the lobby, 0 2624 -11968) and then heard no Doom sounds. Checked: the Hammer-saved vmap has every entity of the 15 Dec build (1153 + those two; Hammer only filled in FGD defaults); `soundevents_addon.vsndevts_c` (recompiled by Hammer at 00:36) holds all 125 events with their vsnd durations; no `.vsnd_c` or the script changed; all 110 `point_soundevent`s are in the compiled entity lump. On the next load the console showed `On-demand recompile of asset soundevents/soundevents_addon.vsndevts`, and the sounds played (skink52, 00:59). Most likely the first load read the event file while it was still being recompiled (docs/reference/cs2-gotchas.md, Sound). Nothing changed in the map or addon. **Open:** that map load also logged `Failed loading resource "maps/mg_hellescape/lightmaps/{direct_light_shadows,irradiance,directional_irradiance}.vtex_c"`. The Hammer-built vpk (00:44, 3.0 MB) has no `lightmaps/` folder, so the bake did not land in the map. Check the lighting in game, and rebake from Hammer with Bake lighting ticked (or `final mg_hellescape` in build_maps.ps1, which keeps skink52's light and probe volume since it compiles their vmap).
**15 Dec 2026: Survival rounds + Hellmatch's HUD/camera changes (simulated; built, deployed and compiled 15 Dec, not uploaded, NOT SEEN IN GAME).**
skink52: Hellmatch was too PvE-heavy, so its Boss Battle moved here as ZE's **Survival round** (own round in rotation):
`CONFIG.SURVIVAL` (CHANCE 0.25, never the map's first round, never two in a row; 5 waves, 3 lives, difficulty 1.35, 8 min).
It is RoundManager's own Boss Battle (`MODES.boss`, renamed SURVIVAL) run by ZeRound while `modeKey === 'boss'` (75_ze.js
"Survival rounds"), on records with `survival: true`: new FreeDM levels dm15s (MAP15) and dm26s (MAP26) from
`tools/convert.py` (HZE_SURVIVAL, placed once in free space; existing placements unchanged) plus the finale's dm03f. CS2 side:
waves/boss HUD lines and centre messages, boss music pool, round result (a won arena counts for the side with more monster
kills), `echo mground <seconds> escape|survival` each round (SlimeMG MapRound.cs). HUD: damage flash half as strong and half as
long again (DAMAGE_TINT FADE 2.5, CSS 45%), top lines 18 Doom px lower, small status bar by default; own body hidden by the
SlimeMG plugin (`selfhide_on`, MapSelfHide.cs) with the camera at the eyes, else as before. Loading slides, README, Workshop
description updated. Mock: `survival`, `survivalmix`, `selfhide` options. Built with `tools/build_all.sh` (1 m 45 s); the new vmap keeps every model the 21 Nov map had and adds dm15s/dm26s.
Deployed by hand (CS2 was open, so not deploy.py): the 189 new and 522 changed content files (510 are renumbered HUD text
pictures), 3 game-folder files; backup backups/v015dec_mg_hellescape.20261215_132904 (new_files.txt lists the additions). The
installed Steam description had edits the repo lacked (no "script time" line, "Discoholic." fix, licence unindented): merged
into docs/WORKSHOP_DESCRIPTION.txt, levels list cut to one line to stay under 8 000 characters (7 912), DM15/DM26 credits added.
Map compiled with build_maps.ps1 (1.4 min, 0 failed, vpk 2.7 MB; existing_ports.txt restored). The stylesheet failed to compile at
first (hud.py preloaded loading shots _9/_10 for the survival levels, which have none): fixed in tools/hud.py, recompiled (0 failed). **Later 15 Dec:** the CS2 round clock was a fixed 660 s, which cut E1M4 (780 s) and MAP03 (840 s) rounds short: it now
follows the level's limit (`ZeRound.zeRoundSeconds()`, + 1 min; `mp_roundtime 16`), and `echo mground` reports it (543-843 s). 30/30
scenarios OK; script redeployed and compiled 13:51. Server guide for the manager: slime-mg-gm `docs/hellmatch.md`.
**16 Dec:** `!spec` removed (as Hellmatch: SlimeMG owns it and puts players on CS2's spectator team, under the level); `!afk` (`!watch` since 27 Dec 2026: the server's plugin has `!afk`) / `!back`
on the HUD help, loading screen and description. Loading screen 1: the 9 level credits ran under the controls box, the (FINALE)/(SURVIVAL)
tags dropped so they fit. 31/31 scenarios OK. Deployed and compiled locally.
**Next:** Workshop update; playtest a Survival round
(`TESTING_HELLESCAPE.md`).
**14 Dec 2026: chat commands are `!` only** (skink52: a CounterStrikeSharp server hides `/` lines from the map). The chat hook no
longer reads `/help` as `!help`; the loading screen drops "(/HELP WORKS TOO)"; the Workshop description says `Chat commands:`. Mock
clean but for the known missing-model lines; 29/29 scenarios OK. Deployed to the local addon: the script (chat lines patched in the
installed copy, compiled), the two loading slides (compiled through freedm.css) and the Steam description copy. Needs a Workshop update;
not seen in game.
**24 Nov 2026 (later): more whole-line pictures** (tools/hud_strings.py takes every fixed all-caps text in the scripts): 761
pictures, deployed with the script and styles, compiled; 29/29 scenarios OK. Little change at 12 humans (~1 300 classes on): ZE's
remaining text is mostly names ("SPECTATING <name>"). Not seen in game.
**24 Nov 2026: HUD class cap (script only; deployed + compiled, not uploaded).** The live JB box crashed on Space Racer and
IRONFRAME when CS2's serializer overflowed a custom HUD's class state (docs/reference/jb-box-crashes-2026-11.md). ZE's HUD (the
Hellmatch one) now switches the status bar off in the lobby / when the HUD is off, and keeps every player's classes under
`CONFIG.HUD_CLASS_CAP` (3000, provisional) together, an equal share each, the screen state always out. Mock: 1 300 classes on at
12 humans, 2 944 at 64 (capped). 29/29 scenarios OK, api + tscheck clean. Only `maps/scripts/hellescape.js` was deployed (backup in
backups/): this PC's rebuild lacks some sprite models the addon has (the mock says "missing model ... fsku_a" with the old
script too), so `tools/deploy.py` was not used. Needs a Workshop update; not seen in game.
**Round 4 done 21 Nov 2026 (simulated, deployed, compiled): floating lost soul, connected zombie respawns + door use, softer damage
tint, no zombie-zombie collision, escape finale in DM03. Awaiting skink52's playtest (`TESTING_HELLESCAPE.md` Round 4 section);
the horde is stronger now (tune CONFIG.ZE AI_DAMAGE / AI_PER_HUMAN first).**
**Phase 2-4 built 19 Nov 2026 (afternoon): 4 levels (MAP01, E1M1, E3M1, MAP06), class choice, balance pass, player boss
takeover, loading screens, Workshop art/description (`out/workshop/`, `docs/WORKSHOP_*`). Simulated only; not yet run in CS2.**
Open after the playtest: E1M1 stage 2 (bots rarely climb the lift to the flooded hall even with the lift made perpetual; humans can
ride it); E3M1 escape run long for bots; bot rounds run 2-3 min (humans should last longer: tune CONFIG.ZE after the test);
2v2 / 4v4 arenas reach the boss about half the time; Workshop description needs the real item ID; level music renders unheard.
Earlier: **v1 (Phase 1) built, deployed and compiled (19 Nov 2026 morning).** skink52 tests with `TESTING_HELLESCAPE.md`
(`map mg_hellescape`, `bot_quota 16`). Any findings from that test go first, ahead of the Phase 2 rows below.
After a map build, build_maps.ps1 adds `mg_hellescape [in progress, built] [skink]` to `C:\source1\cs2port\existing_ports.txt`: back the
file up before and restore it after (it is a port list; this is not a port).
Rebuild: `PYTHON=python sh tools/build_all.sh` (~1 min with music cached; under the watchdog), then `python tools/deploy.py`.
Workstreams (disjoint files, each with its own progress file):
- **Pipeline** (owns `tools/`, `ze/`, `music/`, `ref/`, `preview/`, `out/`, `build/`): `docs/progress_pipeline.md`
- **Game** (owns `src/`, `test/`): `docs/progress_game.md`
Coordinator (STATUS.md, README, root docs, deploys, map compile) is the main session or the scheduled task `hellmatch-ze-resume`.
Read both progress files; continue the first unfinished row of each.

## Gates
- Freedoom checkout: **approved and done** 19 Nov 2026: `C:\source1\freedoom` (depth 1, 50.7 MB). All 68 Phase 1/2 WADs have built nodes.
- Access granted 19 Nov 2026: content `...\content\csgo_addons\mg_hellescape`, game `...\game\csgo_addons\mg_hellescape` (both created), `C:\source2`.
  cs2.exe was not running. Before any deploy check `Get-Process cs2` and never write into an addon open in `cs2 -tools`.
- Push: never without asking. In-game playtest: skink52.

## Round 4: playtest findings (queued 20 Nov 2026; skink52's own test; do when usage resets, 21 Nov 13:30)
Done 21 Nov 2026 (scheduled run): 29/29 mock scenarios incl. float/respawn/collide and finale escape/fight/clock/none; boss_check 6/6; perf 64 players avg 1.5-1.8 ms, p99 4.8-6.8 (was 1.31 / 3.48); api/tsc clean; final build deployed + compiled (0 failed, 1.1 min), existing_ports.txt restored. Finale arena FreeDM DM03 (`dm03f`). Order was: game = src/test, pipeline = tools/ze; rebuild, mock scenarios, deploy, compile, commit locally.
| Step | What | Owner | State |
|---|---|---|---|
| 4.1 | Lost soul zombie player body doesn't float: the player-driven SKUL must hover like the monster (MF_FLOAT/NOGRAVITY height, bob), view height to match | game | done 21 Nov (simulated) |
| 4.2 | Zombies can respawn somewhere cut off from the live humans (seen on MAP06 Janus Terminal, maybe behind a press-E door that didn't open): zombie spawn spots only in sectors connected to the humans' current area by the current open/blocked state (reuse the progress map), and zombie players get door use (or doors in their way open) | game (+ pipeline if a map06 sidecar block/door is wrong) | done 21 Nov (simulated) |
| 4.3 | Damage red screen overlay too intense: tone it down (lower max alpha / shorter fade; maybe CONFIG value), keep the pickup/berserk tints | game (src/cs2/30_hud.js + CSS via tools/hud.py) | done 21 Nov (simulated) |
| 4.4 | Zombie players have no collision with each other (and with AI zombies) so packs don't jam; still solid to humans and walls; keep shootable | game | done 21 Nov (simulated) |
| 4.5 | Escape finale: a side that escapes is teleported to a small deathmatch arena (new compact arena; pick a FreeDM-style small level or a closed room of an existing map; placed once, inside world bounds) with "T'S ESCAPED - BUT WILL THE CTS BE HOT ON THEIR TRAIL?"; if the other side escapes too, they join: "CTS TRACKED DOWN THE REMAINING TS - FIGHT TO BE THE FINAL SURVIVORS"; last side standing wins the CS2 round (if the other side is wiped instead, the escaped side wins as now). Kills are real CS2 kills; stats: ze_escapes as now + `ze_finale_wins`. Update SERVER_STATS_NOTE.md, TESTING, README, Workshop text | game + pipeline | done 21 Nov (simulated) |

Round 4 contract (21 Nov 2026, coordinator; change only by editing here first):
- **Finale level record** (pipeline): `out/addon/_gen/levels.json` gets exactly one extra record with `finale: true`, `side: "f"`,
  id `<base>f` (e.g. `dm07f`), `base`, `title`, `author`, its own `off` (placed once, inside +-16000, clear of the 12 ZE placements
  and the lobby/booth/cache keep-out), own mover/anim names `fdm_<id>_...`, all THINGS kept with WAD index, and **no `ze` field**.
  The level is small (fits 2-16 players), one connected walkable area with no key doors, and has at least 8 deathmatch starts
  (thing type 11) all reachable from each other; weapons/ammo/health pickups stay. Its geometry goes into the vmap and copy plan
  like the other levels. A build without it (fixtures, `HZE_LEVELS` lists) must still work.
- **Finale rules** (game): the game finds the record by `finale: true` and builds it as a third arena (no AI horde, no stages; the
  level's monsters removed, its items kept). Side A escapes -> its live humans are moved there (spawn at type-11 starts, then 1-4),
  keep weapons/ammo/health, centre "T'S ESCAPED - BUT WILL THE CTS BE HOT ON THEIR TRAIL?" (CT form "CT'S ESCAPED - BUT WILL THE TS
  BE HOT ON THEIR TRAIL?") to everyone; `ze_escapes` as now. Side B wiped -> A wins (as now). Side B escapes -> moved in too, centre
  "CTS TRACKED DOWN THE REMAINING TS - FIGHT TO BE THE FINAL SURVIVORS" (or the T form); T vs CT damage on, same-side off; a finale
  death is final for the round (spectate, no zombie). Last side standing wins the CS2 round; `ze_finale_wins` to every human on the
  winning side who reached the finale (alive or not), humans only, not warmup. Clock end during the finale: more live humans wins,
  tie -> the side that escaped first. No finale record -> escape wins as before. New fixed HUD strings in `src/core/zz_hud_strings.json`.

## Round 3 (19 Nov 2026, skink52: "weapons run out of ammo", "not enough enemies to feel like a horde, scale with playercount",
## "any larger maps?", "server stat-tracking for the interesting stats")
Contract for this round (game = src/test, pipeline = tools/ze/docs):
- **Ammo and upgrades** (game, defaults in CONFIG.ZE; sidecar actions override per stage):
  - AI zombie deaths drop ammo: `DROP_CHANCE` 0.35, the type weighted by what live humans in that arena carry (clips / shells
    mostly, rockets / cells rarer), Doom dropped items (no respawn), removed after `DROP_SECONDS` 30 if not picked up.
  - Sidecar action `{"resupply": {"ammo": 0.5, "health": 25, "armor": 0}}`: every live human gets that share of max ammo for each
    ammo type they can use, plus health / armour up to 100. A completed hold with no `resupply` action gets `HOLD_RESUPPLY`
    (same shape, default ammo 0.5, health 25).
  - Sidecar action `{"give": ["chaingun", "ssg"]}`: every live human gets these weapons (with a start load of ammo), HUD
    "UPGRADE: CHAINGUN". A sidecar with no `give` anywhere gets the default ladder: stage 1 done -> ssg + chaingun, stage 2 done ->
    rocket, boss stage start -> plasma (`UPGRADE_LADDER`). Weapon ids: pistol shotgun ssg chaingun rocket plasma bfg chainsaw.
  - `AMMO_FLOOR`: a human's bullets refill 1 per second while below 50, so nobody is ever left with fists only.
- **Horde scaling** (game): per-arena cap = clamp(`CAP_BASE` 24 + `CAP_PER_PLAYER` 4 x players placed in that arena at round
  start, `CAP_MIN` 32, `CAP_MAX` 96); a sidecar `zombies.cap` is now a maximum. AI wanted = `AI_BASE` 8 + `AI_PER_HUMAN` 5 x live
  humans, counting awake AI only (under the cap less zombie players); the level's own sleeping monsters take at most 30% of the cap;
  `AI_DAMAGE` 0.5. All six sidecars set `zombies.cap` 96 (a maximum), so the formula decides. Sidecar action `{"surge": {"group": "<spawn group>", "count": "auto"}}` and an
  automatic surge at every hold start, boss start and escape start: 6 + 3 x live humans from the stage's spawn groups, HUD
  "HERE THEY COME". Budget: mock at 64 players avg < 3 ms, p99 < 8 ms; far AI (no human within 2000 units) think every 4th tic.
- **Server stats** (game; names fixed, plugin note `docs/SERVER_STATS_NOTE.md`): `ze_escapes`, `ze_survivor_wins`, `ze_holds`,
  `ze_infections`, `ze_zombie_kills`, `ze_boss_takeovers`, `ze_boss_player_kills`, `best_ze_stage` (n = stage number), plus the
  existing `pve_kills`, `boss_kills`. Sent through `echo mgstat <slot> <stat> [n]`, humans only (no bots), not in warmup.
- **Larger maps** (pipeline): two larger, mostly linear maps with 5-6 stages, rounds ~8-10 min, placed twice and inside +-16000 with
  the four existing levels; `resupply` / `give` / `surge` actions added to every sidecar (validator `tools/ze_sidecar.py` and
  `tools/zereach.py` accept them).

## Contract between the workstreams (change only by editing here first)
- Sidecar `lower_lift` options: `stay` (lowers for good), `perpetual` (Doom's perpetual platform: keeps cycling; used by E1M1's
  lift 103 so nobody needs its switch), `speed` "fast".
- Addon folder / map: `mg_hellescape` (`tools/names.py`: NAME "Hellmatch ZE", MAP "mg_hellescape"). Script file `maps/scripts/hellescape.js`.
- Entity names, model and material paths, sound events keep Hellmatch's `fdm_` / `models/fdm/...` / `fdm.*` names, so the compiled
  sprite, HUD and sound files can be copied from the Hellmatch game addon without recompiling (decision 19 Nov: replaces the `hze_` idea).
- Level records (`out/addon/_gen/levels.json`): each ZE level is converted once and **placed twice**: ids `<map>t` (T arena) and
  `<map>c` (CT arena), e.g. `e1m1t`, `e1m1c`, each with its own `off` and its own mover/anim entity names (`fdm_e1m1t_f12`), sharing the
  model files. Extra fields: `base` ("e1m1"), `side` ("t"|"c"), `ze` (the validated sidecar object, below), `title`, `author`.
- Sidecar: `ze/<map>.json`, format in ZE_DESIGN.md section 3; indices are WAD indices; the converter validates and embeds it as `L.ze`.
  The level record keeps ALL things (monsters, keys, players starts 1-4) with their WAD index so the game side can apply the sidecar.
- Zombie first-person view frames (HUD `WSpr` classes `w_<spr>_<frame>`), drawn by the pipeline in the Doom palette from the
  creatures' own art, 4x scale like the weapons:
  `ZIMP` A-D imp claw (A idle, B wind-up, C swipe, D follow-through); `ZIMF` A-C imp fireball (A cupped hands, B bright fireball, C release);
  `ZDMN` A-D demon (A idle jaws, B open, C bite, D lunge/charge); `ZSKL` A-C lost soul (A idle, B flare, C dash). The game side uses
  exactly these sprite names/frames in its psprite states.
- HUD text: new fixed strings the game side shows (stage names come from sidecars) are added to `build/hud_strings.json` by the
  build; game side lists any new fixed strings in `src/core/zz_hud_strings.json` (array of strings), the build merges it.
- Music (pipeline, 19 Nov 2026, row 2.4): `_gen/music.json` boss-pool tracks carry `level` = the ZE level ids they belong to,
  comma-separated (`e1m8` -> "e1m1", `e2m8` -> "map01,map06", `e3m8` -> "e3m1"). Requested from the game side (optional):
  `musicBoss` prefers boss tracks whose `level` list holds the round's level, else the whole boss pool (today it shuffles the
  whole pool, which also works).
- cs_script: the current API only (`Entities.*`, `ent.FireInput`, `Console.Log`, `GameRules.*`); `create/test/api.py --strict --check`
  and `sh create/test/tscheck.sh` clean on the built `hellescape.js`.

## Coordinator notes
- Map compile without Hammer: `powershell -NoProfile -ExecutionPolicy Bypass -File C:\source1\cs2port\build_maps.ps1 mg_hellescape`
  (stage D builder: addon assets, then resourcecompiler with Hammer's full-build arguments). Check first whether it writes to
  `existing_ports.txt` for a non-port addon and keep that file clean. Hellmatch's full build with vis took 30+ minutes: run under the
  watchdog with `--expect 2400 --max 7200`, CS2 closed or not in tools mode on this addon.
- Workstreams launched 19 Nov 2026 as two background agents of the main session (pipeline, game).

## Tracker (coarse; detail in the progress files)
| Step | What | Owner | State |
|---|---|---|---|
| 0.1 | Copy hellmatch src/test/tools/music into this project | coordinator | done 19 Nov |
| 0.2 | Current cs_script API, checks clean | game | done 19 Nov (simulated) |
| 0.3 | Mock run of the copy unchanged in behaviour | game | done 19 Nov (simulated) |
| 1.1 | Converter: Phase 1/2 names, two placements, all things kept, sidecar loader + validator | pipeline | done 19 Nov (simulated) |
| 1.2 | Pick + convert one short linear map; author its sidecar; preview render | pipeline | done 19 Nov (simulated) |
| 1.3 | ZeRound + ZeDirector: two arenas, swap on death, win rules, stage engine, AI horde, cap 48 | game | done 19 Nov (simulated) |
| 1.4 | Zombie classes imp + demon (+ lost soul if time), view states, monsters ignore zombie players | game | done 19 Nov (simulated) |
| 1.5 | Scripted boss stage | game | done 19 Nov (simulated) |
| 1.6 | Bots: human stage-following, zombie chase | game | done 19 Nov (simulated) |
| 1.7 | HUD lines + renderer distance cull | game | done 19 Nov (simulated) |
| 1.8 | Zombie view art, HUD art, loading screens, music, vmap with lobby/booth/cache | pipeline | done 19 Nov (simulated) |
| 1.9 | Tests: sim + mock scenarios + perf at 32/64 | game | done 19 Nov (simulated) |
| 1.10 | Assemble addon, copy compiled Hellmatch assets, compile map (resourcecompiler), deliver, test checklist | coordinator | done 19 Nov: deployed (tools/deploy.py, manifest build/deploy/), compiled with build_maps.ps1 in 1.7 min, 0 failed, vpk 2.4 MB, all new assets compiled; existing_ports.txt restored |
| 2.1 | Class choice on respawn (keys while dead) + class HUD; lost soul polish | game | done 19 Nov (simulated) |
| 2.2 | 3-5 more maps with sidecars (candidates from the 19 Nov survey: E1M1, E2M1, E3M1, MAP02, MAP06; fit two placements each, check world bounds) + map rotation/vote | pipeline+game | done 19 Nov (simulated) |
| 2.3 | Knockback/balance tuning per class from sim runs; zombie "rage" pickup at stage starts | game | done 19 Nov (simulated) |
| 2.4 | Hear-check alternative for level music: if the OPL render is doubtful, keep Hellmatch tracks only (no new downloads without skink52) | pipeline | done 19 Nov (simulated) |
| 3.1 | Player boss takeover (Use at the boss spawn or most human kills); AI resumes on death/leave | game | done 19 Nov (simulated) |
| 4.1 | Loading screens per map, Workshop art + description (Freedoom licence text), WORKSHOP_CHANGELOG, mgstat hooks | pipeline | done 19 Nov (simulated) |
| 4.2 | Rebuild, deploy, compile, update TESTING_HELLESCAPE.md; then COMPLETE (awaiting skink52's playtest) | coordinator | done 19 Nov: deployed + compiled (0 failed, vpk 2.5 MB, all 4 levels), tracker restored |
