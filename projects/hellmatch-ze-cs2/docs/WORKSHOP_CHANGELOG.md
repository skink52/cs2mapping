# Workshop change notes (as posted on Steam)

Newest first. Each entry is the text pasted into the Workshop item's change notes when that build is uploaded.

## Not uploaded yet (0.2.7-ze)
- New: 16 voxel hats for the marines (not for demons), for a server's shop.
- Fixed: Survival rounds with two or more arenas ended as a draw 2 minutes after the first arena was done. Every arena now has its full 8 minutes, and won arenas count.
- Survival rounds have room for everybody: up to 64 players.
- Fixed: leaving and rejoining gave you new lives in a Survival round; changing team ended your round.
- Fixed: !watch typed between rounds, or being marked idle, left you in the empty lobby.
- The map's first round is never a Survival round, also when the server started empty.
- Fixed: on a full server some players waited over a minute for their HUD.
- Fixed: !watch by the last human of a side froze his picture and HUD. He watches the other side now.
- !watch lasts until you type !back or choose a side. Moving the mouse no longer ends it.
- The result of a round is said once in the chat, not once per arena.

## 27 Dec 2026 (0.2.2-ze)
- The HUD works with 64 players: no missing lines, and nothing of another player's HUD stays on your screen.
- !watch replaces !afk (step out and watch the others). !back brings you back in. Servers often have an !afk of their own.
- Fixed: after a few late respawns kills no longer counted in the killfeed.
- The loading screens show the new command, and the level names on the overview no longer run into each other.

## 16 Dec 2026
- Demons: you rise as a random demon each life (imp, flesh worm or deadflare), never the same one twice in a row; no more
  class choice while dead.
- A demon-mask status face while you are a demon.
- Fewer demons appear in places they can't reach the humans from (behind walls, or parts of the level and the finale arena
  that aren't open yet).

## First release
- Hellmatch ZE: zombie escape in one CS2 map. T and CT each run their own copy of the same Freedoom level; hold the zones,
  kill the guardian, hold the exit.
- Escape finale: the team that escapes is teleported into a small deathmatch arena (FreeDM's Issues of Claveria) with its
  weapons. If the other team is wiped, the escaped team wins; if it escapes too, it follows them in and T fights CT there
  (a finale death is final) until one team is left.
- Six levels: Hydroelectric Plant (MAP01, pain lord), Outer Prison (E1M1, combat slug), Land of the Lost (E3M1,
  technospider) and Janus Terminal (MAP06, assault tripod) with four stages each, and two long ones with six: Supply Depot
  (E1M4: pain bringer, then a pain lord over the nukage) and Crude Processing Center (MAP03: dark soldier, then an assault
  tripod in the core). A different level each round until all have been played.
- Every finished hold refills ammo and health; the stages hand out weapon upgrades; demons come in surges.
- Die and you rise as a demon in the other team's level: imp (fireball), flesh worm (lunge) or deadflare (dash), on
  Mouse 2 or R. Kills on enemy humans are real CS2 kills.
- Bots play both sides: human bots follow the stages, demon bots chase.
- Music: the Hellmatch theme, each level's own Freedoom track, Hellmatch's four generated tracks, and a Freedoom boss
  track for every guardian.
- One loading screen per level with its stages and map.
- Fixes from the first playtest: the lost soul (deadflare) floats like the monster does; demons respawn only where they
  can reach the humans and get through doors on their way (a few demon spawns behind press-E doors moved or their doors
  opened by the stages); the red damage flash is softer; demon players pass through each other and through monster
  demons, so packs don't jam (still solid to humans and shootable).
