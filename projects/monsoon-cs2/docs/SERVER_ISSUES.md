# mg_monsoon: possible server / plugin interactions

Come back to this once a server runs the map. Each item: what could go wrong, how it shows up, the likely workaround.
Written 12 Nov 2026 from the script source, brought up to mv-2.11 on 27 Dec. One run on a dedicated server with plugins is recorded (26 Dec, mv-2.5, two players), so most of
the items are expectations. The script's behaviour is **simulated** (mock engine) unless an item says otherwise. The plugin made for this map, WarfareMode:
`create/serverplugins/WarfareMode/docs/MANAGER_GUIDE.md`; its first test on a server: `SERVER_TEST.md` there.

What the script does that plugins tend to trip over:
- sends a cvar list on activation (`CONFIG.CVARS`);
- ends rounds itself (`GameRules.TerminateRound`, with two fallbacks);
- parks pawns (`MOVETYPE_NONE`, hidden, scaled down) in helicopter seats, on the quad .50 and at a gun's sight, teleports
  them every tick with the vehicle, and gives them a custom camera;
- deals scripted damage (shells, rockets, gun hitscan, crashes) and blocks some damage in `OnModifyPlayerDamage`;
- gives and strips weapons (kits; for the anti-tank bots the Zeus as trigger, re-given after 25 s);
- uses chat commands starting `!`;
- sends `say` lines only for a player whose HUD is not up (help, captures, `!pos`).

## Round flow
1. **Plugins that end rounds or reset round cvars.** The script needs `mp_ignore_round_win_conditions 1` and ends the round with
   `TerminateRound`; 30 s after the round's end, if no new round started, it fires `FireWinCondition` at `mv_params`; 50 s after it, it resets its own
   state. Symptom: rounds end when one team is dead, or never. Console: `[mv] round over: ...`, then possibly
   `[mv] no new round 30 s after TerminateRound ...` and `[mv] still no new round: the script restarts its own`. Fix: plugin
   config. The cvars are sent once, on activation: a plugin that rewrites them at round start wins. The script sets only `mp_freezetime` and `mp_team_intro_time` again (item 2).
2. **Warmup, round-time and freeze-time configs.** The script sets `mp_freezetime 0` and `mp_roundtime 21` and runs its own
   20-minute clock from `CONFIG.CONQUEST.ROUND_SECONDS`. A server `mp_roundtime` under 20 ends the round early through CS2's own timer
   only if win conditions are not ignored. Warmup behaviour is untested.
   PT9 (22 Dec 2026, simulated): the game mode's cfg runs after the map's OnActivate and put `mp_freezetime 5` and a warmup back
   (playtest 9 issue 1). The script now reads `mp_freezetime` / `mp_team_intro_time` back (`Console.GetConvarNumber`; both are on
   Valve's Workshop read list) and sets them again every 2 s for 45 s after load and at every round start (`CONFIG.ROUNDCFG`), and
   ends a warmup still running 1 s after load (`GameRules.EndWarmup`). A server that wants a freeze or a warmup: set
   `ROUNDCFG.ENFORCE` to `{}` and `END_WARMUP` false. Each fix prints `[mv] cvar <name> was <v> (<why>): set <v>`.
3. **Map votes / RTV** changing the map mid-round cut the game; nothing to clean up.
4. **Match / competitive configs** (`mp_maxrounds`, half-time side swap): a side swap moves players between a howitzer base and a
   rocket base; the script reads the team each respawn, so it should follow. Untested.

## Respawn and death
5. **No-respawn plugins** break the game: every role depends on `mp_respawn_on_death_t/ct 1`. Symptom: players stay dead. Fix: exception for this map.
6. **Spawn protection / immunity.** The script sets `mp_respawn_immunitytime 0`. A plugin's god mode on spawn makes players in
   the briefing room and just-deployed players unkillable longer than intended; scripted shell damage would be absorbed.
7. **Respawn-wave or delayed-respawn plugins** stack on top of the briefing-room countdown (10 s first, 5 s after).
8. **Death-event plugins** (rewards, damage reports) see scripted kills (shell, rocket, crash) as `player_death` with a large hit,
   credited to the gunner or pilot the script names. A helicopter crash kills everyone aboard at once, credited to the last attacker
   within 10 s: reward plugins may read that as a multi-kill.
9. **Admin slay / respawn / teleport** on a seated player: the script drops the seat and restores the pawn on `OnPlayerReset`
   and on death. A teleport without a reset leaves the script moving the pawn back to the seat next tick.

## Kill credit and ranks
10. **Rank plugins** may ignore kills whose weapon is not a gun (scripted damage). Which weapon name the kill feed shows for a
    shell or rocket is unknown until tested.
11. **Team-kill punishment** (`mp_autokick`, `mp_tkpunish`, slay-on-TK): friendly splash is off (`ARTY.FRIENDLY_SPLASH false`)
    and the script blocks friendly damage to battery crews and players in the briefing room, but a helicopter crash kills
    teammates aboard. Whether CS2 counts those as team kills by the pilot or the enemy depends on the credit rule: untested.
12. **Damage plugins** hooking damage may block scripted hits. Symptom: explosions with no casualties. The script itself logs
    its own blocks: `[mv] blocked N damage to aboard / fast-rope / briefing room / battery crew (...)`, first 40 only.
13. **Assists**: the fire-mission caller gets a non-lethal share of the damage so CS2 awards an assist. A plugin
    that normalises or caps damage per hit breaks that. (Unverified on the sibling map as well.)

## Pawn handling (pawns parked in seats)
14. **AFK managers (high risk).** A pilot's pawn is frozen at the seat and only its view moves; a battery crewman at the board
    does not move at all for minutes; riders sit still. Position-based AFK checks will flag all of them. The map has its
    own check, by input: no key, no look and no step for 120 s frees the seat ("AFK: SEAT RELEASED"); nobody is kicked. Fix: input-based AFK detection, or an exception.
15. **Anti-stuck / noblock / anti-camp** plugins that move, unfreeze or collide-toggle pawns fight the seat code. Symptom: players
    falling out of helicopters, or standing on the pad while "flying". The script sets `mp_solid_teammates 1`.
16. **Third-person, FOV and camera plugins** fight the custom camera (chase view, gun cameras, the board view).
17. **Model / skin changers** (player model plugins, agents): the script sets the class uniforms (models the map caches), and with
    WarfareMode the look a player wears from its shop; a model plugin applied after it wins, so keep others off on this map.
    Scaling the pawn to 0.02 while seated may interact with plugins that set model scale.
18. **Team balancers** moving a seated player mid-flight: the script sees the team change at the next reset; until then a
    pilot could be flying the other team's helicopter. `mp_autoteambalance 1` is set by the map; plugin balancers are extra.
19. **Speed / gravity / movement plugins** (bhop, speedometers that set velocity): the fast-rope and the parachute cap the fall
    speed by teleport.

## HUD and input
20. **Loadout givers, knife and weapon-skin plugins** put weapons on parked pawns (a viewmodel over the instruments) and undo
    kits. Fix: disable on this map.
21. **Weapon restriction plugins** that strip the M249, AWP or SSG 08 break those kits, and with the Zeus the anti-tank bots.
21b. **Plugins that take the cursor or open menus in the briefing room** (PT9): the class card puts players in cursor mode
    (`CustomHudLayout.SetInputCaptureEnabled`) until they click a class or deploy. Another layout or a plugin menu holding input at the
    same time keeps movement off until both let go (CS2 gives movement back once every layout has released).
22. **Center-text / hint / advert plugins** draw over the objective bar (top centre), the hold bar and prompts (centre) and the
    instruments (bottom centre).
23. **Chat command clashes**: `!class !infantry !artillery !air !pilot !rifle !mg !sniper !crate !swap !spawn !controls !roles !help !pos !looks !armory !buy !req`.
    `!help`, `!spawn`, `!swap` and `!buy` are common plugin commands. The script reads chat; it
    does not suppress the message, so both would react. `!smoke`, `!fire`, `!frag` and `!nades` are WarfareMode's; the script leaves them alone.
24. (gone: the `!bots` vote; players can't change the number of bots)
25. **USE key plugins** (E to pick up, E menus): E is boarding, kits, stations and, held, the fire mission and gun repair.

25b. **Dropping guns**: the `drop` key does nothing here. CS2 asks `mp_death_drop_gun` for that too (read from server.dll, 27 Dec 2026), and the map sets it to 0 (no guns on the ground after a death,
    class limits). A plugin or cfg that sets it to 1 is overruled: the map sets it back at each round start and join.

## Bots
26. **Bots are the server's**: the script adds none. CS2's own mode config brings ten; the script sets `bot_quota 0` once at map start when
    `bot_quota_mode` is `fill` or `competitive`, or `normal` with exactly 10. For bots use `bot_quota_mode normal` and another number. Bots
    that join while a round runs that began without any are plain soldiers until the next round.
27. **Bot behaviour in seats**: a bot assigned as AI pilot, gunner or crew is parked like a human while the script acts for it.
    What CS2's bot AI does meanwhile (shooting from the seat, trying to walk) is untested.
28. **Nav mesh size**: the sibling map lost server FPS with a 44k-area nav. This map confines nav generation with NONAV
    volumes: 22,467 areas in the build of 21 Dec.
29. **Bots replaced by humans**: with `bot_quota_mode fill` CS2 kicks a bot when a human joins; if that bot was an AI pilot in the air the
    script releases the seat (the helicopter auto-lands at 200 u/s). Simulated only.

## Performance
30. **Server load**: 0.82 ms per tick and 460 engine calls at 64 players **on the mock engine** without JIT (mv-1.8), whose traces cost nothing like the engine's.
    The real cost is unknown. The script traces every tick per flying helicopter (velocity trace plus four rotor traces), per shell
    and rocket, and per gun burst. The console prints
    `[mv] perf: X ms/tick avg, Y ms max, N ticks, ... players, ... errors E` once a minute; under about 5 ms is comfortable.
    `bot_path_require_reachable_goal 0` makes more bots walk but single paths cost 30 to 45 ms (Coldfront in CS2): the script leaves it alone (`CONFIG.BOT_PATH_FREE`).
31. **Entity count**: about 1,400 entities besides the static props (1,303 in the map of 22 Dec, then 122 for the combat effects; the script's export of gen 11 lists 1,183, without lights, water and vis hints) (sounds, particles, effect models, nav volumes, spawns), most of them named for the script (pools of particles, sounds, tracers,
    rockets, shells, markers). Plugins that iterate all entities every tick get slower.
32. **Client load**: 8,677 static props, rain particle systems over seven areas, a tree-filled 3D skybox. Unmeasured.
33. **Download size**: the compiled map was 226 MB and its skybox 84 MB (mv-1.2.1); the models and materials beside them are not measured. For a server's
    FastDL or Workshop item only the compiled game folder matters.

## Things to check together on first server launch
- [ ] Console at map start: `[mv] mg_monsoon script mv-2.12 ...`, `[mv] points: spawns 16/16, helicopters 1/1, guns 3/2, mounts 11, ...`, no `[mv] missing entity`
- [ ] A rifle kill, a shell kill, a rocket kill and a crash kill each appear in the kill feed with the right killer and victim
- [ ] A rank plugin records each of those
- [ ] Cvars: the map holds its own round cvars against the mode's config (`[mv] cvar ... set` in the console: respawning, freeze, round and buy time ...). `mp_timelimit` 5, CS2's own, becomes 45; any other value is yours and stays.
      Before another map: `mp_ignore_round_win_conditions 0` and `mp_give_player_c4 1`, or rounds there never end and nobody gets the bomb
- [ ] Respawn after a death goes through the briefing room and deploys within about 5 s
- [ ] The AFK plugin leaves pilots, riders and battery crews alone for a whole round
- [ ] Rounds end at 0 tickets and at the 20-minute limit, and a new round starts without the fallback console lines
- [ ] No weapons or viewmodels on seated players after a plugin's round-start loadout
- [ ] The server cfg's cvars and the map's `CVARS` list do not fight (check `mp_ignore_round_win_conditions`, `bot_quota`)
- [ ] The `[mv] perf:` line with a full server: send it
- [ ] Note for dedicated servers: script `echo` / log output may not reach `console.log` under `-condebug` (seen on another
      project on this PC); read the live console
