# mg_monsoon for CS2: setup and how it plays

Conquest in a monsoon river valley, 1968. Two teams fight over five flags with infantry kits, helicopters you fly and ride,
a howitzer battery against a rocket battery, and emplaced heavy machine guns. If the server has bots, they fill the empty roles when few people play.
Up to 64 players. Runs inside the map's own script (`cs_script`). An optional CounterStrikeSharp server plugin, WarfareMode
(it replaces MonsoonMode: never run both), adds round points and the armory, holds the server-side rules (see "Servers with
plugins") and can sell uniforms for server credits. Without it the battle is the same, with no points, no armory and no shop.

AI-generated (Claude) for skink52. Script version `mv-2.12 (27 Dec 2026)`, map generation 11 (overhaul 7).

**Status (27 Dec 2026): built and started in CS2, played by us up to mv-2.10; a full server is not tested.** Many rules are only simulated.
Everything below describes what the script and map are written to do. The rules were run on a mock engine (**simulated**);
the map, models, HUD and sounds were checked offline. The checklist that turns "written" into "verified" is `TESTING_MONSOON.md`.

**Which build is this?** A private-server build contains models converted from Garry's Mod Workshop packs and GMod player
models (`CREDITS.md`); those must not be uploaded to the public Steam Workshop. A public build uses only this project's own models,
the credited Apache and CS2 stock, and players wear CS2 agents.

## 1. Install

Copy the content folders into `content\csgo_addons\mg_monsoon\` (maps, models, materials, panorama, sounds, soundevents,
postprocess) and the game folder into `game\csgo_addons\mg_monsoon\` (`resource\overviews\mg_monsoon.txt`). Close Hammer first
and back up `maps\mg_monsoon.vmap` if it exists. On skink52's PC `python -I tools/deploy_monsoon.py --apply` does this
(changed files only, with backups); see `docs/BUILD.md` in the source repository.

## 2. Build the map

1. Open `maps/mg_monsoon.vmap` in Hammer. The `point_script` `mv_script` (`cs_script` = `maps/scripts/mg_monsoon.vjs`) and the
   `custom_hud_layout` `mv_hud` (`panorama/layout/custom_game/mg_monsoon.vxml`) fields must not be red.
2. Build with lightmaps at 2048 (command line: `build_maps.ps1 final mg_monsoon`), then the 3D skybox map with its own line
   (`build_maps.ps1 final "mg_monsoon mg_monsoon_3dskybox"`, one quoted argument). Foliage and small props are probe-lit on
   purpose; do not switch them to baked lighting (the lightmap bake runs out of memory on charts). The full map build took 63 to 115 min
   on skink52's PC in December. Reflections: bake the cubemaps in the tools game after every build (`TESTING_MONSOON.md`, "Cubemap bake").
3. Compile these directly as well, every time they change (a failed layout is ignored silently):
   `game\bin\win64\resourcecompiler.exe -f -i content\csgo_addons\mg_monsoon\<file>` for
   `panorama/layout/custom_game/mg_monsoon.xml`, `panorama/styles/custom_game/mg_monsoon.css`, `maps/scripts/mg_monsoon.js`.
4. `map mg_monsoon`. The console should print `[mv] mg_monsoon script mv-2.12 (27 Dec 2026: ...) - flags 5`,
   then `[mv] points: spawns 16/16, helicopters 1/1, guns 3/2, mounts 11, uniforms cached N` (N = 42 in the private-server build of mv-2.11), and no `[mv] missing entity` line.

## 3. How it plays

Teams: CT = US airmobile, firebase on the south-east hill. T = PAVN, jungle camp in the north-west.

- **Flags.** Five: A Paddies, B Bridge, C Village, D Temple, E Crash Site. Stand within 350 units of a flag pole, on foot, to
  capture: 15 seconds for one player, faster with up to three. With both teams inside, the side with more men gets it, as fast as it has men more; even numbers = it stands still. A held flag is a spawn point and
  its supply crate is a kit station.
- **Tickets.** 500 each. A death costs one. A team holding three or more flags bleeds the other side: one ticket every 6
  seconds per flag over two. Zero tickets or the 20-minute clock ends the round.
- **Deploying.** The dead come back in waves, 6 to 10 seconds apart; a side holding three or more flags waits 4 seconds longer. Everyone spawns in the briefing room. A card shows your class and a countdown to your side's next wave
  (5 s or more after a death; the round starts after 15 s, the first one after 10). Press R during the countdown to cycle the deploy point (base or a held flag), or type `!spawn a` .. `!spawn e`,
  `!spawn base`. A free gunner's seat in a helicopter with a pilot is a deploy point too, in the air as well (`!spawn gunner`).
- **Safe spawns, no base camping** (22 Dec 2026, simulated only). You cannot be hurt for 8 s after deploying at your base (until you
  shoot or walk out of the base), until you board if you deploy as a pilot, 3 s at a flag. An enemy who walks into your spawn ring is
  told "ENEMY RESERVE: LEAVE" and dies after 6 s there; stepping out does not start his count over. Rifles and machine guns fired from
  inside your own base lose damage past 1,800 units (a quarter past 3,000), and a kill from inside your base on a man more than 2,500
  units away earns no points, streak or merit. No fire mission can be called within 700 units of an enemy spawn ring.
  Shells, rockets and helicopter fire do no harm to a man inside his own spawn ring.

### Classes, points and unlocks

You pick a class in the briefing room's class menu (it opens on arrival once a round; `!class` opens it later). One line per class
shows its weapon, its one ability and how many hold it. The artillery and the emplaced guns have no class: walk up to a gun.

| Class | Starts with (CT / T) | Ability | Per side |
|---|---|---|---|
| INFANTRY | M14 / Type 56 + pistol | HOLD E: a fire mission (after 5 kills in one life) | everyone else |
| SNIPER | Model 70 (US) or Mosin PU (PAVN) (`weapon_ssg08`) + pistol | HOLD E: a recon run over the point you look at (after 3 kills in one life); 20 s, a red mark goes round the enemies there on your side's radar, and your side reads how many are where | 5 |
| SUPPORT | M60 (US), RPD (PAVN) | HOLD E (or `!crate`): an ammo crate. 300 health against the enemy; destroyed it explodes, about 50 damage close by | 4 |
| MEDIC | Swedish K / Thompson + pistol | HOLD E (or `!crate`): a health box. 100 health against the enemy | 4 |
| PILOT | pistol | flies a helicopter | 3 |

**PILOT** is earned by taking a flag: the seat is yours for two lives of that round, on the side you took it for ("PILOT EARNED  !pilot").

**Points and the armory: only on a server with WarfareMode.** There a kill, an assist, a flag, a defence, a helicopter and a resupplied teammate earn
round points. They show at the end of the class tag (for example `INFANTRY  12 PTS`). In the briefing room or at a rack HOLD E opens the armory (then E = next line, HOLD E = buy):
rifle (AKM for T; M16A1 or XM177E2 for CT, swap free at a rack), M40 (`weapon_awp`, snipers), pilot seat (for one life), and single grenades: smoke, fire, frag (also `!smoke`, `!fire`, `!frag`; on foot in the field, one of a kind and two a life). The amounts and prices are
the server's (as shipped: kill 2, flag 4, helicopter 6, the rest 1 or 2; rifle 15, AWP 21, pilot seat 18, smoke 5, frag 6, fire 8; at most 45 points, 6 carry into the next
round). Without the plugin `!armory` answers "NO ARMORY HERE" and everyone, bots too, keeps the starting weapons of the table.

You can become PILOT (`!pilot`, `!air`, `!class pilot` or the armory's pilot seat) only while dead or in the briefing room (you then
deploy at the helipad), or while alive within about 700 units of your own helipad and not in a fight for 4 s or flying (you redeploy at the pad).
Anywhere else it is refused and nothing is charged: walk to the pad first.

**Ammo crate (SUPPORT):** one alive at a time, 45 s between crates, lasts 120 s or 12 refills. A teammate on foot beside it gets his
rifle and pistol reserve refilled (once per 30 s).

**Health box (MEDIC):** the same rules; a hurt teammate beside it gets 50 health (once per 30 s).

**Recon run (SNIPER):** look at the ground and hold E. A light aircraft comes over; from 3.5 s after the call every enemy within 1,800 units of that point is a red mark on your side's radar for 20 s. Earned by 3 kills in one life
for you, one at a time for your side, with a pause of 25 s after it. Enemies under it are warned.

**Stealing:** a PILOT holds E for 3 s on a landed, empty enemy helicopter; being shot, letting go or walking off cancels. It is his
side's until it is destroyed, the round ends, or it stands landed and empty for 60 s; then it goes home.

**Play area:** on foot you must stay inside the rubble and ruined-wall line inside the ring wall. About 200 units past it the
toast `OUT OF BOUNDS: RESPAWNING` shows and you die 3 s later unless you step back. The tops of the two north-west karst
towers are outside it.

Weapons are stock CS2 weapons; the machine guns, pistols and the AKM's reserve carry period stats (`WEAPONS.md`).

## Controls

**Infantry**

| Key | Does |
|---|---|
| Hold E 0.6 s, on foot with nothing to use in front of you | your class's ability: fire mission, ammo crate, health box, recon run |
| E at an arms rack; hold E there or in the briefing room | the next kit; the armory, on a server with WarfareMode |
| Hold E 3 s at a landed, empty enemy helicopter (PILOT) | steal it |
| Hold E looking at open ground 400+ units away (INFANTRY) | call a fire mission there. It is a killstreak: 5 enemy kills in one life earn one ("HOLD E  FIRE MISSION"); artillery and helicopter kills do not count. You keep it through death until you use it or the round ends. Your side's guns then fire a salvo by themselves (about 6 rounds, the first 2 s after the call); the red ring on the ground goes about 2 s after the last round lands, and enemies near it are warned "INCOMING". If every gun is knocked out you get the mission back |
| E at a friendly helicopter that is landed or hovering low | board (gunner seat first, then rider seats) |
| E behind an M2 / DShK / quad-50 | man the gun |
| Hold E 6 s at a silenced friendly gun | repair it |

**Helicopter, pilot** (overhaul 1, mv-0.8: the default is the simulator model, keys in [HELI_SIM.md](HELI_SIM.md): SPACE / CTRL
collective, W / S / A / D cyclic, mouse pedals, SHIFT free look (with SPACE / CTRL: fine control), R hover hold, F cockpit / chase. Overhaul 2, mv-0.9: one
helicopter a side; MOUSE1 rockets, MOUSE2 gun, and MOUSE1 on a lock fires a guided missile. A side gets a second helicopter once it has fewer than 200 tickets
or is more than 100 behind. The table below is the `arcade` model)

| Key | Does |
|---|---|
| SPACE / CTRL | climb / descend. Hands off holds the altitude |
| Mouse | turns the nose |
| W S A D | tilt forward / back / sideways: the helicopter accelerates that way |
| MOUSE1 | rocket pairs (Apache, Mi-8 gunship). The home pad repairs in 8 s and re-arms |
| E | get out, only when landed. Land level and slower than about 3 m/s; a hard or tilted touchdown is a crash |

Instruments: horizon, airspeed, radar altimeter, vertical speed, heading tape, airframe bar, RTB lamp, rocket count, crew list.
Leaving the map's air space turns you back; far outside destroys the helicopter. A destroyed helicopter is replaced on its pad
after 60 s. Nobody aboard is hurt by bullets: hits cost the airframe, and a crash kills everyone aboard.

**Helicopter, gunner and riders**

| Key | Does |
|---|---|
| MOUSE1 (gunner) | fire (Apache chin gun, Mi-8 door gun). The gun overheats: watch the heat bar |
| E | leave. Below about 11 m with the helicopter slow you fast-rope and take no fall damage; higher, you jump with a parachute (W A S D steers). The pilot has none: he must land |
| `!swap` | move to the next free seat |

Seats: Apache = pilot, gunner. Mi-8 gunship = pilot, door gunner, two riders.

**Artillery** (two howitzers at the firebase, three rocket launchers in the camp; anyone may use them)

| Key | Does |
|---|---|
| E at a gun | sit at its sight, a top-down map. While you sit there the gun loads itself (a rocket every 4 s, up to four; a shell every 5 s) |
| W A S D (SHIFT = fine) | move the aim |
| R | go to the next mark: your side's fire missions and enemy gun flashes |
| MOUSE1 | lay the gun there and fire as soon as it is laid |
| MOUSE2 (howitzer) | HE or smoke. HE on a target inside 900 units goes as Beehive, a direct-fire cone |
| E | leave |

HE: 360-unit blast. Smoke: a 25 s screen. A shell or rocket within 260 units of an enemy gun silences it for 40 s; any
teammate can repair it early.

**Mounted guns** (3 M2 and a quad-50 at the firebase, 2 DShK at the camp; an M2 at the bridge, one on the north bank there, a DShK at the temple and one at flag A, each for the side that holds its flag, or anyone while it is neutral): E to man, mouse aims inside a cone, MOUSE1 fires, E leaves. About 6 s of fire overheats, 4 s to cool.

### Chat commands

`!class <infantry|sniper|support|medic|pilot>` `!rifle` `!mg` `!sniper` `!pilot` (`!air`) `!crate` `!swap` `!spawn <a-e|base|heli|gunner>`
`!controls` (the keys for where you are) `!help` `!roles` `!pos` (your position and map grid square) `!nohud` / `!hud`
With the server plugin also `!armory` (`!buy`), `!req` (your points), `!ak` `!m4` `!m4s` `!awp`, and `!looks` (the server's uniform shop, where it has one).

### Bots

The map adds no bots; how many there are is the server's setting. CS2 bots play as infantry: the script places them at a deploy point and brings back one that leaves the playable band or stands
idle too long. When a team has fewer than 4 humans the script also puts bots in the vehicle roles and runs those itself: one AI
pilot (patrol, rocket runs on the gunship, back to the pad when damaged), up to two AI gunners, one AI battery crew that
fires at marks and clusters. A bot always gives its seat to a human who asks for the role. The navigation mesh is confined with
NONAV volumes to the valley floor, roads and bases. How CS2 bots behave on this nav, and while parked in a seat, is untested.

## Settings

One `CONFIG` object at the top of the script (`src/00_config.js` in the source; rebuild with `node tools/build_script.mjs`,
then recompile the `.js`). The ones a mapper or server is likely to change:

| Key | Default | What |
|---|---|---|
| `CVARS` | list | server settings sent when the map activates (see "Servers with plugins"). Empty the list to keep your own |
| `AI.MIN_HUMANS_FOR_ROLES`, `AI.PILOTS`, `AI.GUNNERS`, `AI.CREWS` | 4, 1, 2, 1 | when bots take vehicle roles, and how many |
| `CONQUEST.TICKETS`, `ROUND_SECONDS`, `CAPTURE_SECONDS`, `BLEED_FLAGS`, `BLEED_SECONDS` | 500, 1200, 15, 3, 6 | round length and pace |
| `LOBBY_FIRST`, `LOBBY_RESPAWN` | 10, 5 | least seconds in the briefing room |
| `KITS`, `AT` | | weapon class per kit and team, kit shares, the anti-tank rocket |
| `HELI` | | flight feel (`V_FWD` 900, `VS_MAX` 380, `ACCEL` 0.7, tilt), respawn 60 s, pad repair 8 s / re-arm 20 s, rope height 450 |
| `HELI_MODELS`, `HELI_KINDS` | | seats, gun and rocket positions per model; which model is on which pad |
| `ARTY`, `BOARD` | | shell damage and radius, spread, flight time, laying speed, silence / repair times, mission limits |
| `MOUNT` | | heavy gun damage, cone, heat |
| `UNIFORMS_ON`, `UNIFORMS` | true | team uniform player models; only used when the map caches the model (a private-server build ships GMod player models; a public build ships none, so players keep CS2 agents: set `UNIFORMS_ON` false there) |
| `POOL` | | effect pool sizes; must match the map |
| `PERF_LOG` | 60 | seconds between script-time lines in the console |
| `SPAWNSAFE` (`src/08_cfg_spawn.js`) | on | safe spawns and base camping: `SANCT` (sanctuary radius T 230 / CT 270, 6 s, reset after 20 s out), `COVER` (8 / 8 / 3 s), `FALLOFF` (1800 -> 3000, x 0.25), `NO_REWARD` (2500 u), `ARTY_KEEP` 700, `AA` / `FIELD` (off); `ON` false = all off |

## Servers with plugins

**WarfareMode (optional, the battle maps' own plugin, CounterStrikeSharp; it replaces MonsoonMode, never run both):** keeps each human's round points and upgrades by SteamID
(a reconnect in another slot keeps them) with its own amounts and prices, sets the class limits, the ammo-crate rule and the skin rule for every pawn. The map talks
to it through `echo mv_evt ...` lines and it answers with `RunScriptInput mv_srv`. With no answer there are no points, no armory and no shop; the
class limits, ammo crates, uniforms and the PILOT seat of a flag capture are the map's own. Version 1.3 for all of it: with 1.2 no grenades are sold in the armory, with an older one it stays closed.
It can also sell uniforms for server credits (`!looks`). Setup and test steps: `create/serverplugins/WarfareMode/README.md` in the
source repository. Load ClothCrashGuard alongside it.

- Cvars the map sets on activation: `mp_respawn_on_death_t 1`, `mp_respawn_on_death_ct 1`, `mp_respawn_immunitytime 0`,
  `mp_respawnwavetime_t 0`, `mp_respawnwavetime_ct 0`, `mp_freezetime 0`, `mp_team_intro_time 0`, `mp_roundtime 21`, `mp_ignore_round_win_conditions 1`,
  `mp_buy_anywhere 0`, `mp_buytime 0`, `mp_death_drop_gun 0`, `mp_weapons_allow_map_placed 1`, `mp_free_armor 0`,
  `mp_solid_teammates 1`, `mp_give_player_c4 0`, the money cvars to 0, `mp_autoteambalance 1`. It adds no bots
  (`bot_quota` is the server's) and takes back the ten of CS2's own mode config. Bots there as a round starts get roles for that round (pilot, gunner, crew, AT man).
- Guns can't be dropped on this map (the `drop` key does nothing): CS2 asks `mp_death_drop_gun` for that too, and it is 0 so that no guns lie about after a death and the limits of the classes hold.
- The script parks players (frozen, hidden, tiny) while they sit in a helicopter, on a mounted gun or at the plotting board,
  moves them every tick, and gives them a custom camera. AFK managers that look at position, anti-stuck, noblock, third-person
  and loadout plugins are the likely conflicts. `SERVER_ISSUES.md` in the source repository lists them.
- Script time: 0.82 ms per tick at 64 players **on the mock engine** without JIT (its traces are stand-ins). No server measurement
  exists. Once a minute the console prints `[mv] perf: X ms/tick avg, Y ms max, ...` with players, helicopters, tickets, flags and errors.
- Size (mv-1.2.1, 18 Dec): the compiled map 226 MB (`mg_monsoon.vpk`), the 3D skybox 84 MB (`mg_monsoon_3dskybox.vpk`); overhaul 7 is not measured yet. The content
  addon of a private-server build is about 1.2 GB of sources, over 500 MB of which are the converted third-party models.
- Bots: navigation is kept to the bases, flags, roads and two walking routes (22,467 nav areas in the build of 21 Dec); a bot that wanders off it is
  re-deployed after standing still 20 s. A human can take over a bot (CS2's bot takeover): the bot gives up any helicopter, gun or
  battery seat first.

## Troubleshooting

| Symptom | Likely cause and fix |
|---|---|
| Console prints an old version | old compiled script or HUD: recompile the `.js`, `.xml`, `.css` (step 3), `disconnect`, load again |
| `[mv] missing entity <name>` | the map and script disagree on a name (`docs/CONTRACT.md`): regenerate the map and the script from the same `out/` |
| `[mv] error in <where>: ...` | a script exception (caught, printed at most every 2 s): send the line |
| Pink checkerboard / ERROR model | that model or material did not compile: see the build log |
| No HUD | `mv_hud` must point at `panorama/layout/custom_game/mg_monsoon.vxml`; a layout that fails to compile is ignored |
| Silent helicopters or guns | events missing from `soundevents_addon.vsndevts` (block `mg_monsoon`), or the `point_soundevent` is missing |
| Script not running | `mv_script` must use `maps/scripts/mg_monsoon.vjs`; look for a JavaScript error line |
| Round never ends / never restarts | see the three console lines in TESTING_MONSOON.md section H |
| FPS drops with bots | nav mesh too large: check the NONAV volumes took effect (nav area count in the build log: 22,467 on 21 Dec 2026) |

## Credits

See `CREDITS.md`. The US helicopter is "AH-64E Apache "Guardian"" by Jeyhun1985, CC-BY-4.0. A private-server build also contains
converted Garry's Mod Workshop models and player models, credited there by pack, author and Workshop id.
