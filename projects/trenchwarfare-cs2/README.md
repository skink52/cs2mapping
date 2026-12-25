# mg_trenchwarfare (CS2): WW1 trench battle

> **AI-generated code.** Everything here (map generator and patches, procedural props and textures, HUD, sounds and the cs_script) was
> written by an AI agent (Claude) for skink52's mg_trenchwarfare addon: AI-written code directed by skink52.

A Counter-Strike 2 addon set on the Western Front in WW1. Two trench lines face each other across no man's land: German infantry (T)
on one side, British (CT) on the other. Behind each line are mortar pits, and each side has an aerodrome on its flank. The wood to the
north and the mine galleries under the south end are blown open during the round. Up to 64 players. No bots by default; the server can add some.
Everything runs in the map's own `point_script`; the server needs no plugins. If the server runs skink52's plugin WarfareMode, the map also connects to
the server's shop and credits ([docs/SERVER_SHOP.md](docs/SERVER_SHOP.md)); without it nothing changes.

**Status (12 Nov 2026): remaster, simulated, not yet tested in CS2.** The remaster brings the addon up to the mg_monsoon standard
([docs/REMASTER_PLAN.md](docs/REMASTER_PLAN.md), steps 1-10). Each part has reached this level:
- **Script, bots, HUD, sounds:** simulated (mock engine, type check, `api.py --strict`, layout and sound checks).
- **Map patches:** simulated (guarded delta patches on a copy of skink52's map, `check_world` / `check_play`).
- **Delivery:** a deploy **dry run** against the real addon folders. Nothing of the remaster has been deployed, compiled,
  Hammer verified or played.
- **Earlier builds:** the tw34 build (29 Oct) was compiled and played by skink52. The open in-game questions are the checklist in
  [docs/TESTING.md](docs/TESTING.md).
- **Workshop:** not publishable yet. Three weapon models have licence problems ([docs/WORKSHOP_COMPLIANCE.md](docs/WORKSHOP_COMPLIANCE.md)).
- **Resume from:** [NOTES.md](NOTES.md) "Resume here".

## Roles

| Role | Chat | What you do |
|---|---|---|
| Infantry | `!infantry` / `!rifle` | Hold the fire trench. T: Gewehr 98 + Luger; CT: Lee-Enfield + Colt M1911. 3 kills without dying earns the Mondragón (T) or the Lewis gun (CT); SHIFT+E / `!swap` switches back. Dressing stations heal. |
| Mortar crew | `!mortar` / `!artillery` | 2 crews of two per side. The plotter uses the map table (E, WASD to move the marker, MOUSE1 lock, SPACE fire). The loader fetches a bomb from the ammo box (E) and loads it. A crew fires about every 6 to 7 seconds, a man alone every 10. Shells fall with spread; the loader shares the credit |
| Pilot | `!air` / `!pilot` | 5 aircraft per side (CT SPAD VII biplane, T Fokker Dr.I triplane). Mouse steers, W/S throttle, A/D roll, MOUSE1 guns, MOUSE2 bombs (2, re-armed after 18 s). Chase camera, or the pilot's own view on E, brass cockpit dials. Aircraft that touch both crash. 2 lives per posting, then back to the ground. |

## How to play

- Everyone spawns in the briefing room, gets an orders sheet and is sent to their post: 4 s on the first spawn, 1.5 s after each
  respawn. Respawn is on; rounds last 8 minutes, a map 50 at most.
- Roles are drawn for you; a chat command sets your preference. In the briefing room the change is immediate; in the field it applies
  at your next deploy.
- **The front score** (tally under the team counter): every enemy kill is 1 point to your side, an aircraft brought down 2 more. **Raid**
  the enemy: alive inside his fire or support trench, you score 1 every 4 seconds; killing a raider is worth 1 more. Reach an enemy
  mortar and hold E for 3 seconds to **spike** it: out of action for 45 seconds, 5 points. The first side to
  the limit (more players, a higher limit: 40 + 5 a player, 60-300) takes the round; when the clock runs out, the side ahead holds the
  front. The round ends at once, the next starts 7 s later, and chat names the round's best rifleman, mortar crewman, pilot and raider.
- **Star shells** go up over no man's land every half minute or so and light it for about 11 seconds; a raid brings one up over the
  trench it is in.
- **Barrage and push**: a side that falls well behind (15 % of the limit, at least 12 points) gets its guns: after a warning a creeping
  barrage walks along the enemy's fire trench, then the whistle blows and for 35 seconds that side's raids score
  double and its bots go over the top. The barrage itself scores nothing.
- **Air spotting**: an aircraft flying over the enemy spots the men under it for 12 seconds. Its side's mortar crews get a grid
  reference and red diamonds on their sight, their AI crews aim at those men first, and a mortar kill on a spotted man is a point to the pilot.
- **Gas shells** are earned: two mortar kills in one life. Then every 2 minutes (the first 75 s in) take a gas bomb from the ammo box with **R** instead of E. It
  bursts small and leaves a yellow-green cloud that grows to about 300 u across, drifts with the wind for 22 s and hurts the other side
  8 a second (it fills the trench under it). Men near the burst hear the gas rattle; inside it your screen hazes over.
  AI crews fire theirs at groups.
- **Dawn and dusk**: half the rounds are night as before. A dawn round starts in a thick pale mist on the wire that burns off over
  a few minutes, with no star shells; a dusk round starts clear and the night mist closes in. Star shells and distant gun flashes on
  the horizon come only in the dark.
- **The wood** opens after 15 enemy kills or 2 minutes. **The mine galleries** open after 20 kills or 2.5 minutes. Each opening comes
  with a blast and a headline.
- Chat commands (type them exactly, with `!`):

| Command | Does |
|---|---|
| `!infantry` `!rifle` · `!mortar` `!artillery` · `!air` `!pilot` | role (also with `/`): infantry and mortar swap at once, air after the next death |
| `!random` | let the script pick your role |
| `!roles` | role card: your side's crews and aircraft |
| `!swap` (or SHIFT+E) | streak weapon / rifle |
| `!pos` | your position and radar square (quote it in reports) |
| `!crewlog` | the last mortar-crew deaths and blocked hits (screenshot it for a crew-death report) |

Server operators: rain is off by default. `ent_fire tw_rain FireUser1` starts it and `FireUser2` stops it. The console prints
`[tw] perf: ...` once a minute with the script's time per tick.

## Bots

**None by default** (skink52, 23 Dec 2026), and the map never adds or removes any. Only the server adds bots, with `bot_add` or `bot_quota`; there is no chat
command for it. To have bots from the start, put `bot_quota_mode normal` and `bot_quota <n>` (any number but 10) in the server's config: with that mode the map
leaves the number alone, while the bots of CS2's own game modes ("fill") are taken back. The script looks once at each round start whether bots are there.
In a map from the Workshop the server must
also set `bot_path_require_reachable_goal 0`, or the bots stand still: CS2 refuses that command from an uploaded map.
With bots in the game:
- Infantry bots are placed at fire-trench and support-trench posts, and later in the opened areas. A leash brings back bots that
  wander into no man's land, the briefing room, or far from any post.
- A side with fewer than 4 active humans also gets 1 AI pilot and 2 AI mortar crews. A human who asks for that role takes the
  aircraft or seat at his next deploy.
- Bots on depend on the patched map's nav. NONAV markup and the woods seed fix cut the estimate from 44,160 to about 1,470 areas.
- Details: [docs/SCRIPT.md](docs/SCRIPT.md), [docs/REVIEW_SCRIPT_1.md](docs/REVIEW_SCRIPT_1.md#step-4-bots-12-nov-2026-remaster-step-4).

## Build and test

Needs Python 3 with numpy, scipy and Pillow, and Node 18+. Run from this folder unless marked. Anything over about 2 minutes runs
under `C:\source1\cs2port\autoport\watchdog.py` ([docs/BUILD.md](docs/BUILD.md)).

| Step | Command |
|---|---|
| restage `out/` from the map + addon | `python tools/restage_out.py` (8 s) |
| script build (never edit `src/mg_trenchwarfare.js`) | `node ../../create/build_script.mjs src/build.json` |
| script gate | repo root: `python create/test/api.py --strict --check projects/trenchwarfare-cs2/src/mg_trenchwarfare.js`, `sh create/test/tscheck.sh projects/trenchwarfare-cs2/src/mg_trenchwarfare.js` |
| mock | `node test/mock.mjs 32 300`, `node test/mock.mjs 16 300 fill=1 humans=4`, `node test/mock.mjs 32 150 scenario=all` |
| perf, balance | `node test/mock.mjs 64 300 humans=6 perf=1,8`; `node ../../create/sim_balance.mjs test/balance.json 50 32` (watchdog) |
| names | `python tools/check_contract.py [--vmap <map> --stage out/addon]` |
| world checks | `python tools/check_world.py <map> --stage out/addon`, `python tools/check_play.py <map> --stage out/addon` |
| HUD, sounds, radar | `python tools/tw_hud.py out/addon`, `python tools/sounds.py out/addon <template vsndevts>`, `python tools/check_radar.py` ([docs/PRESENTATION.md](docs/PRESENTATION.md)) |
| chain + gate + deploy dry run | `python -u tools/deploy_tw.py --chain` (about 10 min, watchdog); `python -u tools/deploy_tw.py` (merge + gate + dry run) |
| the user's Hammer edits | `python tools/user_edits.py list` (recorded in `user_edits.json`; a Hammer save is captured by the chain and replayed as stage 9_user) |
| loading slides | `python tools/render_slides.py` (after a chain: drawn from its radar) |
| deploy | `python -u tools/deploy_tw.py --apply` (Hammer and `cs2 -tools` closed; copies changed files only, backs up first) |
| compile | `build_maps.ps1 assets mg_trenchwarfare`, forced xml / css / js, `build_maps.ps1 final mg_trenchwarfare` ([docs/BUILD.md](docs/BUILD.md)) |

The map is never regenerated. Every change is a guarded delta patch on skink52's own vmap: `tools/patch_*.py` + `tools/patch_guard.py
--strict`, chained by `deploy_tw.py`. The original generator (`tools/make_map.py`, `render_top.py`, `build_all_props.py`) built tw1-tw35.
Do not rerun it on the user's map. Layout constants live in `tools/layout.py`.

## Documents

| Doc | What |
|---|---|
| [NOTES.md](NOTES.md) | session log, "Resume here" |
| [docs/REMASTER_PLAN.md](docs/REMASTER_PLAN.md), [docs/REMASTER_PROMPT.md](docs/REMASTER_PROMPT.md) | the remaster: steps, decisions, rules |
| [docs/CONTRACT.md](docs/CONTRACT.md) | every name the map, script, HUD and tests share |
| [docs/SCRIPT.md](docs/SCRIPT.md) | script modules, CONFIG guide, tests and gate |
| [docs/HUD.md](docs/HUD.md), [docs/SOUNDS.md](docs/SOUNDS.md), [docs/PRESENTATION.md](docs/PRESENTATION.md) | HUD contract and layout, sounds, radar / board / loading slides |
| [docs/ASSETS.md](docs/ASSETS.md), [docs/WORKSHOP_COMPLIANCE.md](docs/WORKSHOP_COMPLIANCE.md) | every model, its source and licence; what blocks a Workshop upload |
| [docs/BUILD.md](docs/BUILD.md), [docs/BUILD_LOG_1.md](docs/BUILD_LOG_1.md) | chain, deploy, compile; the first remaster build's log |
| [docs/REVIEW_WORLD_1.md](docs/REVIEW_WORLD_1.md), [docs/REVIEW_SCRIPT_1.md](docs/REVIEW_SCRIPT_1.md) | review pass 1: world findings and patches, script bugs and bots (pass 2: `docs/REVIEW_*_2.md`) |
| [docs/TESTING.md](docs/TESTING.md) | the in-game checklist: everything only CS2 can confirm |
| [docs/WORKSHOP.md](docs/WORKSHOP.md) | Workshop page text, tags, credits, pre-upload checklist |
| [docs/OVERHAUL_WARFARE.md](docs/OVERHAUL_WARFARE.md) | the 22 Dec 2026 overhaul plan: fog, trench extension, soldiers, look, shop (planned, not built) |
| [docs/SERVER_SHOP.md](docs/SERVER_SHOP.md) | the server shop and server credits: how the map talks to the plugin WarfareMode, the shop uniforms, the events (simulated; not seen in CS2) |
| [docs/weapons_handover.md](docs/weapons_handover.md), [docs/tripo_prompts.md](docs/tripo_prompts.md), [docs/research/](docs/research/) | weapon builder notes, soldier model prompts, remaster research |

## Licence

Free for non-commercial use: copy, change, share and run it, including on game servers (donation/VIP servers are fine). Not to be sold, paywalled or built into a paid product or service. Code: [PolyForm Noncommercial 1.0.0](LICENSE). Art, models, sounds and maps: [CC BY-NC 4.0](LICENSE-CC-BY-NC-4.0.txt). See [LICENSE](LICENSE) for third-party parts that keep their own terms (the CC BY models and the weapon models listed in the addon's `CREDITS.txt`).

## Shared files

`test/point_script.d.ts` and these toolkit copies in `tools/` are master copies from [cs2mapping](https://github.com/skink52/cs2mapping)
(`create/libsync.json`): `bake.py`, `build_all_props.py`, `build_prop.py`, `check_mesh.py`, `clean_stale.py`, `dmx.py`, `dmx9.py`,
`dump_entities.py`, `ext_smd.py`, `fx_models.py`, `geo.py`, `glb2cs2_multi.py`, `hud_check.py`, `loading.py`, `lod_decimate.py`,
`make_skybox.py`, `merge_snd.py`, `modelio.py`, `noise.py`, `p_sandbag.py`, `panorama.py`, `placer.py`, `render.py`, `shaders.py`,
`sndevents.py`, `stock.py`, `vmaplib.py`, `vmesh.py`, `vpkdir.py`, `vtexread.py`, `weld_cracks.py`. Change them there and run
`python create/libsync.py push`; if a fix lands here first, `libsync.py pull` it into cs2mapping. `libsync.py check` shows drift.

`sync_repo.sh` (working folder → this checkout) never deletes, copies only newer changed files, and never touches README.md, NOTES.md,
the licences or the shared files above: edit those in the checkout.
