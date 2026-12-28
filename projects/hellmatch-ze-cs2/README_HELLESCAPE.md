# Hellmatch ZE (mg_hellescape)

Zombie escape for Counter-Strike 2, built on Hellmatch: Freedoom levels rebuilt inside CS2, Doom rules run by a cs_script.

- **Two teams, two copies of the level.** T and CT each run their own copy of the same Freedoom level at the same time.
- **Stages.** Hold zones while gates open, kill the stage guardian, then hold the exit. The first team to escape wins.
- **Dying turns you.** A human who dies rises as a demon in the *other* team's copy, and hunts them alongside the level's
  own monsters. You rise as a random demon each time (serpentipede, flesh worm or deadflare, never the same one twice in a
  row), with a demon-mask face on the status bar.
- Levels (a different one each round until all have been played), four stages each (six on the two long levels):
  - **Hydroelectric Plant** (Freedoom MAP01): hold the floodgate, hold the pump station, the turbine guardian (pain lord), escape
    through the flooded cave.
  - **Outer Prison** (Freedoom E1M1): hold the south gate, hold the flooded hall, the cave slug (combat slug), drop into the pit
    and run through the blue wing to the exit.
  - **Land of the Lost** (Freedoom E3M1): hold the stairs out of the blood pit, hold the temple plaza, the cave spider
    (technospider), run south to the exit gate.
  - **Janus Terminal** (Freedoom MAP06): hold the east gate, hold the pillar hall, the assault tripod in the yard, then run back
    through the blue gate to the terminal exit.
  - **Supply Depot** (Freedoom E1M4, long): hold the entry hall, hold the pillar hall, a pain bringer in the sludge pit, hold
    the walkway over the nukage, a pain lord on the walkway, then run north through the blue door to the exit.
  - **Crude Processing Center** (Freedoom MAP03, long): hold the gallery, hold the pump room, a dark soldier among the pillars,
    hold the crossroads, ride down to the core and destroy the assault tripod, then hold the exit lift.
- Every finished hold refills ammo and health, and the stages hand out weapon upgrades as you go.
- **Escape finale.** A team that escapes is teleported into a small deathmatch arena, **Issues of Claveria** (FreeDM
  DM03): "T'S ESCAPED - BUT WILL THE CTS BE HOT ON THEIR TRAIL?". If the other team is wiped, the escaped team wins. If
  it escapes too, it joins them ("CTS TRACKED DOWN THE REMAINING TS - FIGHT TO BE THE FINAL SURVIVORS"): T against CT,
  weapons, ammo and health kept, the arena's own pickups to grab, and a death there is final. The last team standing wins
  the round; at the time limit the team with more live humans wins, a tie goes to the team that escaped first.
- **Survival rounds** (15 Dec 2026; Hellmatch's Boss Battle, moved here): about one round in four (`CONFIG.SURVIVAL.CHANCE`
  0.25; never the map's first round, never two in a row) is co-op instead of an escape: T and CT together against five
  waves of creatures, the last one a boss with an escort, 3 lives each, a real weapon from the start, 8 minutes. Levels: small
  FreeDM ones, MAP15 and MAP26 (`dm15s`, `dm26s`) and the finale's Issues of Claveria (`dm03f`), one arena per level at most.
  A won arena counts for the team with more monster kills in it; monster kills add to the Score column.
- 15 Dec 2026 HUD: the red damage flash is half as strong and half as long again; the top lines sit two line heights lower
  (clear of CS2's player-count bar); the status bar is the small size by default (`!hud`: small, normal, classic). With the
  SlimeMG server plugin (`selfhide_on`) the camera is at the body's eyes and the plugin hides your own body from you.
- Playtest fixes (round 4): the deadflare floats like the monster; demons respawn only where they can walk to the humans
  and get through doors (stage files: spawns out of a sealed pit, route doors held open); a softer red damage flash; demon
  players pass through each other and through monster demons.
- 16 Dec 2026: no more class choice while rising: each life is a random demon, different from the last; a demon-mask status
  face while you are a demon; fewer demons appear behind walls or in parts of the level the humans can't reach yet.

Controls: Hellmatch's (WASD, mouse, E/Space to use, R / Mouse 2 next weapon, F previous weapon). As a demon, Mouse 1 attacks
(claw / bite) and Mouse 2 or R uses the ability (fireball / lunge / dash, with a cooldown shown on the HUD).
Winning: a team with no humans left loses; a team that escapes goes to the finale arena (above); at the time limit the team
with more humans alive wins (then the team further along).
Hats: marines can wear one of 17 voxel hats, demons never. They come from the server's shop: a plugin tells the map who wears which. To look at them on your own PC: `sv_cheats 1`, then `ent_fire fdm_script RunScriptInput hat_test` (again for the next ones, `hat_test_off` to end).

Chat: !help !hud !watch (step out and watch until !back) !back. No !spec: server plugins often own it.

Server owners: on a full server (64 players) change the map within an hour or two. CS2 keeps everything the HUD ever showed until the map changes, and after that players who join may get no HUD.

## Credits and licences

- Levels, textures, sprites, sounds and music: the Freedoom project, modified BSD licence (`FREEDOOM_LICENSE.txt`,
  `FREEDOOM_CREDITS.txt`). Level authors: Freedoom's `CREDITS-LEVELS` (the finale arena, DM03 Issues of Claveria, by
  Luiz Henrique "Xindage" Gasparin Jeronimo). This addon is not affiliated with or endorsed by
  the Freedoom project.
- Music: each level's Freedoom track (rendered with the addon's own OPL2 model and Freedoom's GENMIDI patches, checked by
  numbers for clipping, DC and silence), Freedoom boss tracks E1M8 / E2M8 / E3M8 (libADLMIDI, Nuked OPL3, DMXOPL3 bank),
  Hellmatch's four generated tracks and the theme by skink52 (`MUSIC_CREDITS.txt`).
- Code and original art: Hellmatch, PolyForm Noncommercial / CC BY-NC 4.0 (`LICENSE`, `LICENSE-CC-BY-NC-4.0.txt`).
- The code was written with AI assistance (Claude) under skink52's direction.
