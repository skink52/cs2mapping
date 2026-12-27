# mg_trenchwarfare game script

`src/modules/NN_*.js` joined by the neutral `create/build_script.mjs` (settings `src/build.json`) into `src/mg_trenchwarfare.js`,
the file that ships (the addon copy is `content\...\maps\scripts\mg_trenchwarfare.js`, run by the map's `tw_script` point_script).
Names the script shares with the map and the HUD: [CONTRACT.md](CONTRACT.md). Review pass 1: [REVIEW_SCRIPT_1.md](REVIEW_SCRIPT_1.md).
AI-generated (Claude) for skink52.

Status: **simulated** (mock engine, `tscheck`, `api.py --strict`, 12 Nov 2026; bots added in remaster step 4 the same day). Nothing in
this version has run in CS2. The server plugin half (22 Dec 2026: `35_server`, `36_shop`) is simulated too. See
"Simulated vs not yet tested in CS2".

## Structure

Build: `node ../../create/build_script.mjs src/build.json` (from the project folder) joins the modules in name order under ONE import
line from `cs_script/point_script` (imports: every const / enum of Valve's `point_script.d.ts` the modules use, found automatically) and
writes the header "generated, do not edit". A module must not import or export anything: they share one scope. `--check` reports a
shipped file older than its modules (exit 1); `test/mock.mjs` and `tools/check_contract.py` fail on a stale build. Never edit
`src/mg_trenchwarfare.js` by hand.

| File | Holds |
|---|---|
| `00_config.js` | the map-entity summary, the one `CONFIG` object, `T` / `CT`, `tagOf`, `enemyOf`, role names |
| `10_util.js` | small helpers (`live`, `byName`, `fire`, `say`, `pawnOf`, `creditOf`, `hurt`, `clock`), vectors and angles (`angleBasis`, `anglesNear`, `rotateToward`), `planeEnts`, `groundZ` |
| `20_points.js` | `points` (named map points, read on the first tick of a round), `readUniforms` / `modelLoaded` (which player models this map holds: the ones its `tw_uniform_N` props show), `parkMemo` / `parkCarry` (aircraft parks over a script reload), `placeProp` |
| `30_state.js` | player records `P(slot)` (with `gen`, a new number per record, for credit checks), mortar `crews`, `shells`, the `stats` counters, `globalThis.__twDebug` |
| `35_server.js` | the bridge to the server plugin WarfareMode ([SERVER_SHOP.md](SERVER_SHOP.md)): the send queue (`srvSend`), hello / ping / lost (`srvHello`, `srvTick`, `srvLost`), the mailbox (`srvTake`, `srvRead`), events for server credits (`srvEvent`, `foughtFor`, `srvRoundWon`); `CONFIG.SERVER` |
| `36_shop.js` | the uniforms the server shop announces and what each human wears of them: taking them (`shopTake`, `shopWhy`), asking (`shopSide`, `shopTick`), the answer (`shopWear`), which one fits now (`shopSkin`, `shopCode`). No item is named here; `CONFIG.SHOP` |
| `40_hud.js` | the HUD cache (`hText` / `hClass` / `hSwap`, only changes sent, nothing for bots); 12 layout copies (`tw_hud`, `tw_hud2..12`, every slot has its own, `hudOf`) under a byte budget per copy (`HUD_PACK_BUDGET`, sends over it held); texts of hidden panel groups cleared (`HUD_KIDS`), a plate comes up with all its texts or not at all (`hudFlush`, `hudFits`); `hudReset` (round start, OnPlayerActivate, team change, leave); toast, info card, role cards, banner |
| `50_roles.js` | crew seats, `chooseRole`, `airFree`, `requestRole` (deferred in the field), `leaveTeam`, `equip`, `pickTrench`, `deploy`, `normalUniforms`, `uniform`, `setModelSafe` (the only `SetModel`), `sanitise`, `hidePawn`, `swapRifle` |
| `60_air.js` | aircraft: arcade flight (`tickAir`, `capHeading`, `boundsWeight`), guns, bombs, tracers, sights, cameras (`AIR.VIEW_DEFAULT`: he starts with the pilot's own eyes, `toggleView` E to the chase view and back, kept for his next flights), crash, `hitPilot`, cockpit instruments |
| `70_mortar.js` | the sight map (`sightToWorld` / `worldToSight`), `fireMortar`, effect pool, `blastShare` (what a burst does to a man at a distance and behind cover; also 81_mine), `impact` (damage, loader share, credit), shells, the crew stations, the targeting HUD |
| `75_front.js` | areas blown open during the round (`CONFIG.UNLOCKS`), cosmetic no man's land bursts |
| `76_spot.js` | air spotting (10 Dec 2026): an aircraft spots deployed enemies within `R` (2D) below it and at most `ALT` under it for `LASTS` s (`tickSpot`); the pilot is told, his side's human mortar crews get a grid reference and red markers on the sight (`drawSpots`, tw_spot0..5); a mortar kill on a spotted man is +`POINTS` to the spotter (`spotKill`); AI crews aim at spotted men first, with `AI_SIGMA` x their spread; `CONFIG.SPOT` |
| `74_weather.js` | the round's light (11 Dec 2026): night, dawn (a thick pale mist that burns off; no star shells) or dusk (clear and warm, the night mist closes in, star shells once dark); only the map's env_gradient_fog moves, through its Set* inputs: `tw_mist_low` = the low ground band (22 Dec 2026, `WEATHER.BAND`, heights sent too), `tw_mist` = a map from before it (distance only; its bright `env_cubemap_fog` is switched off) (`weatherReset`, `weatherFog`, `tickWeather`, `weatherDark`); distant gun flashes in the dark: ripples on `tw_gunflash_<ct\|t>_N` and the rumble `tw_gunflash_snd_<ct\|t>` (`tickGuns`); `CONFIG.WEATHER` |
| `77_flares.js` | star shells (10 Dec 2026): the rigs `tw_flare_N` / `tw_flare_light_N` (`tools/patch_flares.py`), a flight (climb, light, flicker, sink on the wind, fade), the timer and the flare over a raid (`tickFlares`, `flareLaunch`, `flareFly`, `flareEnd`); `CONFIG.FLARES` |
| `79_gas.js` | gas shells (10 Dec 2026): a gas bomb per tube every `EVERY` s once a crewman has `UNLOCK` mortar kills in this life ([R] at the ammo box; AI crews when `AI_CLUSTER` men stand at their target); the burst leaves a cloud that grows `R0` -> `R1`, drifts with the wind, lasts `LASTS` s and hurts the other side `DPS` a second (POISON, credited to the firer as "gas"); `tw_gas` tint inside; rigs `tw_gas_N` / `tw_gas_snd_N` (`gasStart`, `tickGas`, `gasReset`); `CONFIG.GAS` |
| `78_barrage.js` | barrage and push (10 Dec 2026): a side trailing by max(TRAIL_MIN, TRAIL_SHARE x limit) gets a creeping barrage on the enemy fire trench (simulated shells through `impact`, nobody credited), then a push: its raids score RAID_MULT x and 85_ai's no man's land leash lets its bots cross (`tickBarrage`, `barrageStart`, `barragePush`, `pushOn`); `CONFIG.BARRAGE` |
| `80_score.js` | the front score (10 Dec 2026): points for kills, aircraft, raids and stopping raiders (`scoreKill`, `addScore`, `tickRaids`, `inEnemyWorks`), the limit and the round end (`tickScore`, `endRound`: `GameRules.AddTeamScore` + `TerminateRound`), the chat report, the tally strip (`drawScore`); `CONFIG.FRONT` |
| `81_mine.js` | the mines: the charge rooms (`tickMine`), the small charge's fuse and blast (`mineLight`, `tickFuse`, `mineFlee`, `mineHurt`, `mineFx`, `mineSmall`; [The charge](#the-charge-81_mine-26-dec-2026-simulated-not-seen-in-cs2)), the big mine behind its switch, the listening posts (`mineHear`), the bomb store and the prompts (`minePrompt`), `inMine`; `CONFIG.MINE` |
| `85_ai.js` | bots (step 4): who gets the script roles (`humansOn`, `aiWanted`, `aiChooseRole`), hand-overs (`aiRelease`, `aiYieldAircraft`, `aiYieldSeat`, `aiDrop`), the director and the AI crews (`aiThink`, `direct`, `tickAICrew`, `aiCrewTarget`), the AI pilot's stick (`aiSteer`, `aiStrafeTarget`), infantry deploy targets (`aiPost`) and the leash (`tickBot`, `nearLock`, `outOfPlay`, `nearAnchor`, `leashBack`), `aiCombat` |
| `90_main.js` | think loop (`SetNextThink` first, try/catch per player), `perfLine`, `dropPlayer`, `tickAfk`, `thinkPlayer`, engine events, the damage guard and `crewDeathLog`, the input `guest_hurt` (somebody knifed a guest of the map, a `prop_dynamic` of another script: caller = the guest, activator = the man; he dies at once, nobody is credited, one chat line with the guest's entity name), chat, `radarSquare`, `OnScriptReload`, the test seam |

One think per tick: points (first tick of a round) -> shells, bombs, tracers, ambient, unlocks -> `aiThink` (AI crews every tick,
the director once a second) -> every slot 0..63 (team change, AFK, briefing room or role: flight (a script pilot's stick from
`aiSteer`) / mortar stations / healing / leash, HUD) -> the per-minute perf line.

Bots (85_ai, details and evidence in REVIEW_SCRIPT_1.md "Step 4: bots"). CS2 bots are players: a script cannot path them, so
- **Population.** No bots by default, and the script never fills up or kicks (skink52, 23 Dec 2026). `botsAtStart` (90_main) takes back the number CS2's game
  modes set (`fill`, `competitive`); a number set with `bot_quota_mode normal` is the server's own and stays (not 10: that is CS2 with no file at all).
  Bots come from the server's `bot_add` / `bot_quota` only, there is no chat command. `lookForBots` looks once per round start: with bots there, they get
  everything below for that round; bots added later in a round fight on foot until the next. `BOTS.CVARS` is sent once the first bot is there.
- **Infantry bots are placed** at each deploy (`aiPost`): a fire-trench post (`FIRE_SHARE` 0.8) or a support-trench post, never one
  within `LEASH_AVOID` of a still-closed blocker; once an area is blown open, `AREA_SHARE` 0.35 of deploys go to it (the post nearest
  its blocker on their side, i.e. the sap head / the woods ladder post, or a point inside it from `BOTS.AREAS`), at most `AREA_MAX` 4
  per side per area. The CS2 bot brain does the rest.
- **The leash** (`tickBot`): beside a still-closed blocker for `LEASH_TIME` 3 s; or, checked once a second, in no man's land (the
  `NML_*` box), back in the briefing room (`LOBBY_Z`), or farther than `FAR` 1500 u from every post of either side, dressing station
  and opened-area point (this one waits `COMBAT_GRACE` 6 s after the bot hurt or was hurt by an enemy) for `OUT_TIME` 3 s: the bot is
  teleported to a post. Raids on the enemy trench through an opened area are play and are not leashed.
- **Script roles** when a side has fewer than `AI.MIN_HUMANS` 4 humans (not counting AFK ones, read from the controllers): the director
  (once a second) gives `AI.PILOTS` 1 and `AI.CREWS` 2 of that side's bots (at most `MAX_SHARE` half of them, a bot in the briefing
  room first) a script role. AI pilot: `aiSteer` feeds `tickAir` the stick a human would give (patrol over the enemy line at
  `CRUISE_ALT`, gun and bomb runs on enemy infantry, `REACT` 1.2 s, aim error `AIM_ERR`). AI crew: the bot holds seat a of an
  empty crew, frozen at the table; `tickAICrew` plots the biggest cluster of enemy infantry (+ `CREW_SIGMA` 160 u), "loads" in
  `CREW_LOAD` ~9 s and fires through `fireMortar` (kill credit to the bot; no loader share). Bots are exempt from the field role rule
  (it stops human teleports): a bot out in the field is taken and redeployed when none waits in the briefing room.
- **Hand-over.** A human who ASKED (a preference or `!air` / `!mortar`) takes a script bot's aircraft at his deploy (`startFlight` ->
  `aiYieldAircraft`) or its seat when his role is set (`takeSeat` -> `aiYieldSeat`), in the same call: the bot's flight ends (aircraft
  home), its seat is freed, it deploys as infantry, then the human gets it. A random posting never takes from a bot. A human never
  shares a tube with a script bot (`aiCrew`: such crews are neither joined nor merged). When a side reaches 4 humans its script roles
  are released at once ("humans"; the aircraft goes home); when it drops below, they come back.
- **Round flow.** Round start clears the AI crews' state, the pilots' plans and the anchors; the bots keep their roles and deploy into
  them again (an AI pilot keeps flying while `AIR_LIVES` last, then is infantry). Unlocks change the deploy targets and the leash. A
  script reload starts every bot as infantry (roles are not carried, like seats and flights).

Things worth knowing:
- Credit: every shell, bomb and crash carries the firer's slot **and** `gen`; `creditOf(slot, team, gen)` gives the pawn only while that
  slot holds the same player on the same side. Otherwise the damage has no attacker (the damage guard then treats it as world damage).
- A shot-down plane: the shooter gets the pilot (`crashPilot`), the wreck's blast on the ground is the pilot's.
- The mortar loader's share of a hit is armour-piercing (`CSDamageFlags.IGNORE_ARMOR`) and at least `CONFIG.ASSIST_MIN` health damage
  when the victim can take it, so it can earn an assist (CS2's assist rule is assumed to be CS:GO's "more than 40").
- The damage guard (`OnModifyPlayerDamage`) drops any damage to a pilot in the air or a crewman within 320 u of his tube that does not
  come from an enemy player, and prints `[tw] blocked <n> damage to <pilot|mortar pit> (slot, types, flags, attacker, inflictor, distance)`.
  Every crewman's death prints `[tw] crew death: ... attacker ..., inflictor ..., weapon ..., own tube fired <s> ago`.
- Role commands in the briefing room change the role now (if open); in the field they become the preference for the next deploy.
- `uniform()` sets the soldier model once per life, only in the briefing room, before `deploy` issues the kit, and never on a shrunk pilot (a
  safety rule while the "giant weapon" report is open): the shop's uniform for his role if he wears one, else the normal one by slot. It is
  decided again in the briefing room when his role, his side or his shop uniform changes; what changes in the field shows in his next life
  (`lookKeep`: from the kit until he is back in the briefing room). Every
  model goes through `setModelSafe`, and none is set that the map (or the server plugin) has not loaded.
- `sanitise(p, pawn)` puts a pawn back to scale 1, `WALK`, camera off: on every `OnPlayerReset`, at round start for pilots and plotters,
  and on the first look at each pawn after the script (re)loads.
- AFK (humans): `CONFIG.AFK.PILOT` 60 s with no key, turn of the view or step -> the aircraft goes home and the pilot deploys as
  infantry; `CONFIG.AFK.CREW` 120 s -> the crew seat is freed. A human idle longer than `AFK.PILOT` does not count toward his side's
  humans for the script roles.
- `!pos` prints the radar square from `CONFIG.RADAR` (= `out/radar_region.json` = the overview's pos_x / pos_y / scale x 1024), in
  `tools/make_radar.py`'s 16 x 16 grid (A-P across, 1-16 down). The mortar sight's GRID is a different, per-team square.
- Chat: `!infantry` / `!rifle`, `!mortar` / `!artillery`, `!air` / `!pilot`, `!roles`, `!swap` (also SHIFT+E), `!pos`, `!random`, `!crewlog` (the last 5 mortar-crew deaths and blocked hits, newest first: attacker / inflictor, for the crew-death bug). A leading `/` works like `!`. Rifleman <-> mortar crew swap at once in the same life (`50_roles.js` swapGround, `CONFIG.ROLE_SWAP`); to or from the air waits for a death.
- HUD: every id and class the script sends is in CONTRACT.md "HUD" and is checked against the restaged xml / css by both
  `tools/check_contract.py` and the mock. There are no optional "HUD additions" (monsoon's `hudnew=1` does not apply here).

## The charge (81_mine, 26 Dec 2026; simulated, not seen in CS2)

Men of one side alone in the other side's charge room for `MINE.NEED` 10 s light its fuse. It burns `MINE.CHARGE.FUSE` 10 s and nothing puts it out:
- **Warning.** Whoever is within `SEE` 760 u of the charge on that level, friend or foe, reads `CHARGE LIT - GET OUT 8` (new once a second); the rest read
  `OUR CHARGE IS LIT` / `CHARGE LIT UNDER OUR LINE`. A hiss that gets faster, a flickering light, sparks, shouts of both sides if they have men there.
- **Bots.** One in the room, in a door of it, or within `HOT` 330 u where the blast would see him, is given the speed towards the nearer way out every tick (`WAY_S`, `WAY_N`, `WAY_W`; `fleeWay`);
  who is still in the room or a door (`DOORWAY` 240 u) `BOT_LAST` 2.5 s before the end is put into the side drive (`BOT_TO`). Meanwhile no bot is put down within `HOT`. The ways stand in
  `CHARGE_WAYS` of `tools/mine_plan.py` too: change both.
  Computed on the solid hulls and wall clips of the builder's trial map of 27 Dec: from each of 426 places a half on a 12 u grid he is round a corner in 3.6 s at most (until that day x 1256 in `WAY_S`
  ran him into the post of the south door, from a quarter of them).
- **Blast.** In the room: dead, armour or not. Outside, on the same level: `DAMAGE` 230 falling off to `R` 620 as a shell's does, x `TRENCH_COVER` when a trace from the charge to the chest
  hits something (`blastShare` in 70_mortar, the shells' own). Computed for 100 health and armour: in line with the door 320 u away 97 lost, as far away round the corner 17. Nobody on the
  upper level or the ground is hurt. The living are thrown (`PUSH`, `LIFT`): only their speed is set, never their place.
- **Credit.** Enemies killed are the layer's (his feed line, his point a kill, his streak while that life lasts); his own side and he himself are nobody's kill. If he dies in it too, the men after him are still
  his: whom to name is asked for each victim, a dead man by his controller. It is a rifleman's kill, whatever he serves by the time it goes off (`80_score` `killRole`). To the server: `other`, `infantry`.
- **After it.** The mortars over the room and their gas are out for `OUT` 60 s, `POINTS` 5, a new charge `COOL` 150 s after the blast. The room stays dark, wrecked and smoking until the next
  round makes the map new. A round that is over does not stop a fuse; it earns nothing then. A new round does. A script reload carries it on.

Entities, all optional (`<tg>` = `ct`: the room under the British line, x > 0; `t`: its mirror, -x). Without `blast`, `snd` or `shake` the shells' pool bursts in the room; without any
`dust` its dirt does at `CHARGE.DUST`; everything else is left out. Several entities may carry one name (not `dust`, `near`: numbered from 1 without a gap).

| Name | Class | What the script does |
|---|---|---|
| `tw_mine_fuse_<tg>` | `point_soundevent` `tw.mine_fuse` | StartSound when lit, StopSound at the blast and at a round restart |
| `tw_mine_shout_<tg>_ct`, `_t` | `point_soundevent` `tw.mine_out_ct`, `tw.mine_out_t` | StartSound twice a fuse, only while that side has men there |
| `tw_mine_spark_<tg>` | `info_particle_system` | Start when lit, Stop at the blast |
| `tw_mine_fuselight_<tg>` | `light_omni2`, dynamic, off | Enable, SetBrightnessScale 0.35 to 1.2 seven to twenty times a second, Disable |
| `tw_mine_blast_<tg>` | `info_particle_system` | Stop, Start |
| `tw_mine_flash_<tg>` | `light_omni2`, dynamic, off | Enable, down in steps, Disable after 0.5 s |
| `tw_mine_snd_<tg>`, `tw_mine_ring_<tg>` | `point_soundevent` `tw.mine_blast`, `tw.mine_ring` | StartSound; the ring's place is 120 u under the floor (its curve ends below the ground) |
| `tw_mine_shake_<tg>`, `tw_mine_rumble_<tg>` | `env_shake` | StartShake: strong and near (120 u under the floor), weak and wide (felt on the ground) |
| `tw_mine_dust_<tg>_1..N` | `info_particle_system` | Stop, Start after distance / `DUST_SPEED` s |
| `tw_mine_lamp_<tg>` | `light_omni2`, stationary, bounce off | Disable |
| `tw_mine_near_<tg>_1..N` | `light_omni2` | SetBrightnessScale, ten steps in 2 s, back to 1 |
| `tw_mine_whole_<tg>` | `prop_dynamic` | Disable, DisableCollision: what the blast takes away |
| `tw_mine_wreck_<tg>` | `prop_dynamic`, StartDisabled 1, solid 0 | Enable: timber, earth, scorched boards. Never solid: nobody can be shut in |
| `tw_mine_smoke_<tg>` | `info_particle_system` | Start at the blast, runs until the round ends |

## CONFIG guide

| Section | What to tune |
|---|---|
| `LOBBY_*`, `MORTAR_CHANCE`, `ROTATE_CHANCE`, `AIR_CHANCE` | briefing time; how players are drawn into the crews and the air |
| `INF_*`, `STREAK_UPGRADE`, `UPGRADE`, `*_NAME` | infantry kit per team, the streak weapon (T `weapon_scar20`, CT `weapon_g3sg1`). Model, magazine and zoom are the class's in the addon's `scripts/weapons.vdata`: script, vdata and models go into one build (`tools/check_guns.py`) |
| `HEAL_*`, `STATION_RADIUS` | dressing stations; how close a crewman must be to the table / ammo box |
| `TARGET_EXT`, `TARGET_STEPS`, `SIGHT_*` | the sight map square and its marker steps (must match `render_top.py` and `tw_hud.py`: CONTRACT "Files") |
| `SHELL_*`, `TRENCH_COVER`, `SPREAD_*`, `FLIGHT_*`, `TUBE_CLEAN`, `SHELL_FULL`, `FRIENDLY_SPLASH`, `ASSIST_MIN` | mortar shells and the loader's assist share; `TUBE_CLEAN` = seconds between shots (a crew, a man alone); `SHELL_FULL` = the smaller burst of a full server |
| `AIR`, `AIR_*` | flight feel, bounds, guns, bombs, camera, lives and slots |
| `UNIFORMS*` | the normal soldier models per team, by slot (each needs its `tw_uniform_N` precache prop; one that has none is skipped); `UNIFORMS_OLD`: worn while none of `UNIFORMS` is in the map |
| `SERVER`, `SHOP` | the server plugin: protocol times, the event names, `RAID_TICKS`, `RAID_LOOK`, `GUN_USED`, `AWAKE`, `WIN_SECS`; the shop's switches and times. No item, price or amount is here |
| `MINE` | the mines: `NEED`, `OUT`, `POINTS`, `COOL`; `CHARGE` = the fuse and the blast (above). `CHARGE.FUSE` is also the length of the sound `tw.mine_fuse`: change `FUSE` in `tools/sounds.py` with it (its check compares) |
| `UNLOCKS` | which blockers open, after how many kills or seconds |
| `BOTS` | the settings sent once bots are there (`CVARS`); deploy targets (`FIRE_SHARE`, `AREA_SHARE`, `AREA_MAX`, `AREAS`); wedged bots (`JAM`); the leash (`LEASH*`, `CHECK`, `NML_*`, `LOBBY_Z`, `FAR`, `OUT_TIME`, `COMBAT_GRACE`) |
| `AI` | script roles: `MIN_HUMANS`, `PILOTS`, `CREWS`, `MAX_SHARE`, `DIRECTOR_EVERY`; pilot (`CRUISE_ALT`, `MIN_ALT`, `STRAFE_RANGE`, `GUN_MAX`, `AIM_CONE`, `REACT`, `AIM_ERR`, `ATTACK_*`, `BOMB_ERR`); crew (`CREW_THINK`, `CREW_LOAD`, `CREW_SIGMA`, `CLUSTER_R`) |
| `AFK`, `PERF_EVERY` | AFK times for pilots and crews; the console perf line's period |
| `CVARS`, `POOL`, `RADAR`, `HUD` | server settings; effect pool size (must match the map); radar region (must match the overview); HUD entity |

Decisions in review pass 1 (reasons in REVIEW_SCRIPT_1.md): field role changes wait for the next deploy (the role cards always said so);
the loader's share ignores armour; the wreck's blast belongs to the pilot. CONFIG numbers were not changed by the balance pass.

## Tests

From the project folder (`projects/trenchwarfare-cs2`), after `python tools/restage_out.py` has built `out/`:
```
node ../../create/build_script.mjs src/build.json          # build (and --check: fails when the shipped file is stale)
node test/mock.mjs 32 120                                  # quick run (about 2 s)
node test/mock.mjs 32 300                                  # coverage table: any feature at 0 fails (16+ players, 300+ s)
node test/mock.mjs 16 300 fill=1 humans=4                 # bot coverage: 4 humans, bots through the quota; the bot and AI rows fail on 0
node test/mock.mjs 32 150 scenario=all                     # the 49 scenarios, each in its own process: pass / total
node test/mock.mjs 32 150 scenario=churn                   # one: round | churn | crew | air | reload | edge | bots | lopsided | full | yield | threshold | botround | handover | nobots | addbots | front | barrage | spot | gas | weather | hudstuck | shop | server | events | farm | looks | nades | library | rifles | mine | charge | chargebare (220 s)
node test/mock.mjs 32 300 plugin=1                         # with the stand-in server plugin; every human owns and wears shop uniforms
node test/mock.mjs 32 300 uniforms=new                     # a map build that holds the new models (none = no uniform prop at all)
node test/mock.mjs 64 300 humans=32 perf=1,8               # 64 players (32 bots): fails over 1 ms/tick average or 8 ms max
node test/mock.mjs 64 300 humans=6 perf=1,8                # 64 players, 58 bots, script roles on both sides
node ../../create/sim_balance.mjs test/balance.json 50 32  # 50 seeded 10-minute windows (about 1.5 min: run under the watchdog)
node ../../create/sim_balance.mjs test/balance.json 150 16 fill=1 humans=4   # with bots: 4 humans + 12 bots (about 2 min, watchdog)
python tools/check_contract.py                             # names vs the map, addon, HUD; stale build
```
Scenarios (each set piece fails without its fix; REVIEW_SCRIPT_1 lists which): `round` (three round restarts, both event orders,
with pilots in the air and crews in the sight), `churn` (disconnects of pilots in the air, plotters, carriers, firers with a shell in
flight; slot reuse with a stale HUD; team switches alive and dead; spectating), `crew` (world damage at the tube, own shell on own
pit, an enemy shell killing a crewman, the loader's assist through armour, a firer who changed sides before impact, damage before the
first think of a round), `air` (AFK pilot, `!infantry` while flying, crash credit with the hitter present and gone,
two players asking for the last aircraft), `reload` (two script reloads mid-round with aircraft up: clock, kills, unlocks, parks, pawns),
`edge` (field role change deferred and applied, `!pos` against `out/radar_region.json`, chat from a spectator,
the leash post picker, a 1 s hitch). Bot scenarios (run with the quota, `fill=1`): `bots` (2 + 2 humans: 12 bots, script pilot and
crews up on both sides and seated, infantry bots at posts and never in no man's land / the briefing room, the no man's land / briefing
room / far leash, the woods opened: deploys into it within AREA_MAX, AI crews and pilots fire), `lopsided` (4 humans all T + 12 bots:
CT runs script roles, T at the threshold does not), `full` (32 v 32 humans: no bot joins, no script role), `yield` (all 5 T aircraft
script-flown: a human takes one mid-flight in the same tick; a human takes a shot-down bot's parked aircraft and the bot comes down as
infantry; all 5 T pits script-run: a human takes a seat in the same tick, the bot is unfrozen and redeployed), `threshold` (T goes
from 2 to 4 humans: its script roles are released, the pilot's aircraft home, the crews freed, CT keeps its own; back to 2: they
return), `botround` (two restarts, both event orders, with script pilots up and crews seated: roles resume, crews fire again).
`rifles` (a man and a bot of each side earn the side's streak rifle with the third kill; SHIFT+E and `!swap`, rounds kept per class, kept through a mortar crew and back; the enemy's rifle in his
hands; a change of side alive; a give the game refuses or throws: his bolt rifle comes back, `50_roles.js` giveGun / gunCheck).
`mine` (laying, contest, run back, the wait, the big mine behind its switch, the listening post, `inMine`), `charge` (the count on every screen near by and on no other level, who dies where, a corner as cover,
credit with the layer alive, dead, dying in his own blast and at a mortar by then, bots out by themselves, from the doorways and by force, their way out from everywhere in the next build, both halves
(`UG`; `UG_RAILS` = skink52's pile back on the rails), the prompt in the wreck, the push, what the room looks like after, a second charge in a round, both halves, a round restart and a script reload during a fuse, a
round that is over; with the entities of the table above; walls, door posts and furniture from `test/charge_solids.json`, which `python test/charge_solids.py` reads off
the builder's trial map `out/mine2/trial.pkl`: run it after every new trial map), `chargebare` (the same in a map without one of them). `guest`: the input `guest_hurt` for a rifleman, a man in his mortar pit, in the briefing room and a pilot in the air. `sight` starts in first person, and holds the flight screen's fixed help line against the pilot's card (`layout=<file>`: another layout than the staged one).
Invariants every 16 ticks in every run: a rifleman in the field holds one long gun, of his own side; crew seats and aircraft point only at connected players of that side who hold them; no player
record for a disconnected slot; no live pawn out of an aircraft left shrunk or on a camera, none frozen outside the sight (a deployed
script crewman at his table excepted); no non-finite position; script roles on bots only, an AI crewman in seat a of his crew with
seat b empty, an AI pilot with the air role, no bot flying without the AI pilot role, no aircraft flown by two. The mock also fails on: a call outside the current API, an input at a missing entity or one its class lacks, an
unknown HUD id / class, a HUD call for a bot, `SetModel` on a shrunk pawn or after the kit was issued, a team kill credited.
Switches: `flares=0` (no star shell rigs: the script must send none up), `seed=`, `humans=`, `fill=1` (bots through an admin's `bot_quota`: CS2's fill mode played by the mock, humans and bots in
interleaved slots), `split=<T>,<CT>` (humans per side with fill), `script=<file>` (another build, no stale check), `mode=balance json=1`,
`engage=`, `ttk=`, `planep=` (the rate model), `MOCK_LOG=1`. The rate model shoots in a random order each step (in slot order the
low slots won more duels).

The stand-in engine: map entities from `out/entities.json` (re-created each round); ground at z 0 except trench floors, pits and
stations (from their named points); a man is three 18-u spheres; armour halves bullet / blast damage unless `IGNORE_ARMOR`; the
pawn keeps its model scale and camera across a respawn (the worst case). Humans are driven through every role (crews walk the
ammo box -> tube -> table loop and aim at enemies through the sight; pilots fly an attack profile and put the crosshair on a man;
infantry swap rifles and walk to dressing stations); bots get no driver (their legs are CS2's; the script's AI roles run themselves);
the infantry fight is a rate model.

Who is there: `nobots` (the shipped default: none, no roles, no path setting), `addbots` (an admin adds bots in a round: roles from the next round start, none in a round that began without bots; chat lines do
nothing, people join and the bots stay, a script reload keeps both, the server's own number stays at the map start).

Server plugin scenarios (`test/mock_plugin.mjs` answers as WarfareMode would): `shop` (bought in the briefing room, in the field, taken off; 26 announced
uniforms and seven that are not allowed; an answer before its uniform is announced, one announced again, changed and withdrawn; a role, a side and a slot that changes hands; each refused code;
late, stale and missing answers; round restarts in both orders; a script reload; the
plugin reloaded while a ping is on its way and an owner stands in the briefing room, without its shop, lost and back), `server` (today's four uniforms with no plugin, an old one, five ways the payload can
arrive, one that keeps dying), `events` (each of the nine reports at its real place, and none in warmup, by bots, after the end or without
the feature), `farm` (what must earn nothing: an empty or sleeping mortar, a raider asleep or only stepping in, a sleeper who was shot and sent up
again; a round that began while credits were off), `looks` (props that do not say their model, a map with shop models only, a deployment that fails with the kit in hand, a side
change alive with and without a reset, the shop switched off in the script, a round that began without the plugin). In **every** run each kill is compared with what was reported for it, and each `SetModel` must be of a loaded model, on a
living, unshrunk pawn, 0.2 s or more after its spawn and before its weapons are handed out.

## The gate, in order

From the project folder unless marked; anything over ~2 min under `python C:\source1\cs2port\autoport\watchdog.py`.
1. `python tools/restage_out.py` (when `out/` is missing or the map / addon changed; 8 s).
2. `node ../../create/build_script.mjs src/build.json` -> "15 modules".
3. Repo root: `python create/test/api.py --strict --check projects/trenchwarfare-cs2/src/mg_trenchwarfare.js` -> "0 problems (0 invalid,
   0 deprecated, 0 allowed)"; `sh create/test/tscheck.sh projects/trenchwarfare-cs2/src/mg_trenchwarfare.js` -> "tscheck: OK" (Git Bash).
4. `node test/mock.mjs 32 300` -> coverage with no 0 row, "RESULT: ok"; `node test/mock.mjs 16 300 fill=1 humans=4` -> bot and AI rows
   with no 0, "RESULT: ok".
5. `node test/mock.mjs 32 150 scenario=all` (and again with `seed=23`; the gate runs both) -> "scenarios: 42 / 42 pass" (`hudstuck`: a lost hide of the orders sheet, a deploy that throws, a countdown that never ends and a lost toast hide all clear, docs/HUD.md "Failsafe"; `handover`: a slot changing hands with no disconnect event, REVIEW_SCRIPT_2; `front`: a raider scores after the first check, the defenders
   are warned and send a star shell up, stopping him scores, the clock and the limit each end a round with the leader's reason and a team
   score for him, the next round starts from 0; `barrage`: none in the first minute, the guns of the side behind open on the enemy fire
   trench and hurt only the enemy, the push doubles raid points and lets its bots cross, then the leash is back, one barrage in 150 s; `spot`: an enemy under an aircraft is spotted, a mortar kill on him credits the pilot, a dead man is no longer spotted,
   a spot wears off after `LASTS`, the crew's sight shows the marker).
6. `node test/mock.mjs 64 300 humans=32 perf=1,8` and `node test/mock.mjs 64 300 humans=6 perf=1,8` -> "RESULT: ok".
7. `python tools/check_contract.py` -> exit 0 (1 known missing: `mortar_<tg>_K`, in the deployed map); against step 5's map:
   `python tools/check_contract.py --vmap out/mg_trenchwarfare_patched.vmap --stage out/addon` -> exit 0, 0 missing.
8. When the script or CONFIG changed: `node ../../create/sim_balance.mjs test/balance.json 50 32` and
   `node ../../create/sim_balance.mjs test/balance.json 150 16 fill=1 humans=4`, each under the watchdog.
Map side of the bots (not the script gate): `python tools/patch_nav.py --in <copy> --out out/nav_patched_*.vmap --estimate`, then
`python tools/patch_guard.py <in> <out> <out>.targets.json --strict` and `python tools/check_play.py <out> --only 9` (REVIEW_SCRIPT_1 "Step 4").
Then (not offline): copy `src/mg_trenchwarfare.js` to the addon, compile, the TESTING checklist.

## Simulated vs NOT YET TESTED IN CS2

Simulated (mock engine, 12 Nov 2026, review pass 1): role flow and briefing room, deploys, infantry kit and streak swap, dressing
stations, the whole mortar loop for both sides (sight steering, lock, load, fire, impacts, credit, assist share), flight (take-off,
bounds, attacks, guns, bombs, crash, AFK), unlocks, the leash, uniforms, round restarts, script reload, disconnects, slot reuse,
team switches and spectating, `!pos`, HUD ids and classes. `tscheck` and `api.py --strict` clean. Step 4: the bot quota as the mock
plays CS2's fill mode, bot deploy targets and the leash, the script pilots and crews, the hand-overs to humans, the human threshold,
restarts with bots in seats.

Not yet tested in CS2 (every item is an assumption):
- CS2's assist rule (assumed: more than 40 health damage) and whether `IGNORE_ARMOR` on `TakeDamage` behaves as declared.
- What kills mortar crews "when firing" in game: the script has no path that damages its own side (REVIEW_SCRIPT_1 #19); the
  `[tw] crew death` and `[tw] blocked` console lines will name the attacker / inflictor.
- Whether the pawn's model scale and custom camera survive a respawn (the mock assumes they do; `sanitise` covers both cases). The
  giant first-person weapons were a pawn set to a model the game could not load (the user, 12 Nov): `check_contract.py` now fails on any
  SetModel target not compiled in the addon.
- Bots (step 4): whether CS2's bot brain fights from where it is placed and stays in the trench; how bots behave with a frozen move type
  at the mortar table and as a shrunk, frozen pawn moved with an aircraft; the nav
  area count after the next compile (estimate in REVIEW_SCRIPT_1 "Step 4"), the woods ladders' nav links, and whether the frame
  hitch of tw35 is gone (the `[tw] perf:` line now prints the longest gap between thinks). How good the AI pilots and crews feel.
- `SwitchToWeapon` to the knife while plotting (MOUSE1 then swings the knife, harmless) and back.
- `OnScriptReload` in the tools: whether `before()` still reads the old module's state; the parks carried over.
- `CustomHudLayout.ResetForPlayer` clearing a slot's overrides for the next player.
- Flight feel after the turn-side fixes (the wall turn and reversals now commit to one side).
- Script time on a server: the mock measured it with its own stand-ins included; the `[tw] perf:` line once a minute is the real number.
- Balance with people: the mock's infantry stand still at their posts (bombs and shells do better than against people who move).
