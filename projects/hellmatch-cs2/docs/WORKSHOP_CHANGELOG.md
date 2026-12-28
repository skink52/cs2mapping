# Workshop change notes (as posted on Steam)

## Update - NOT POSTED YET (0.2.11)
- New: 17 voxel hats for the marines, for a server's shop.
- Fixed: on a full server some players waited up to a minute for their HUD.
- Fixed: !watch typed between rounds, or being marked idle, left you in the empty lobby. Now you watch the arenas.
- Fixed: when time runs out in Last Man Standing or Elimination, the most health (or people alive) wins, never the first in the list.
- Leaving and rejoining in a one-life round no longer gives you a new life in a bot's place.
- Fixed: !watch by the last player in an arena froze his picture and HUD.
- !watch lasts until you type !back or choose a side. Moving the mouse no longer ends it.

## Update - 27 Dec 2026 (0.2.7)
- The HUD works with 64 players: no missing lines, and nothing of another player's HUD stays on your screen.
- !watch replaces !afk (step out and watch the others). !back brings you back in. Servers often have an !afk of their own.
- Fixed: after a few late respawns kills no longer counted in the killfeed.
- The loading screen shows the new command.

## Update - Dec 2026: full servers
- Lighter on full servers: around 40% less script time per tick at 64 players.
- Fixed: on a full server parts of the HUD were missing.

## Update - 19 Oct: monster podium, moving water, text size
- Boss Battle is harder: bigger waves that arrive faster, tougher bosses and a larger escort.
- Boss Battle podium: at the end of the round each arena's top 3 monster killers get real CS2 kills, shared 50% / 30% / 20%.
- The Hellmatch theme now plays only at the start of the map's first round and its first Boss Battle round.
- Water, lava, slime, blood and falls animate again, and the scrolling walls on MAP13, MAP20 and MAP32 move.
- New option: !text sets the size of the red Doom-font text, like !hud.
- The top bar shows a player count instead of profile pictures.

## Update - 18 Oct (evening): vote for the next mode, new bosses, Boss Battle music
- Vote for the next mode: when a round ends, everyone gets a 10-second ballot. Mouse 1 free for all, Mouse 2 team deathmatch, E team elimination, R last man standing, F Boss Battle (or type !ffa, !tdm, !elim, !lms, !boss). Top fraggers' votes count more (up to 3x). A mode played two rounds running isn't offered a third time, and if the winner can't be played (not enough players, no one on one side) the next choice is used.
- New Boss Battle bosses: twin assault tripods and a summoner swarm, alongside the assault tripod, the large technospider and the pain lords. The same kind of boss is less likely twice in a row.
- Boss Battle has its own music: the boss-level tracks from Freedoom's episodes.
- Monster kills in Boss Battle now score points on the CS2 scoreboard (10 for a boss).
- Lighter on servers again: about a third less script time per tick, and the worst moments (boss waves arriving) take half as long.
- Fixed: the flame bringer vanished for a moment when it attacked.
- Fixed: a monster's shot that escaped a level could fly off the edge of the map.
- Fixed: on a full server some players' screens stayed blank for a while after a new round started.

## Update - 18 Oct: Boss Battle, monsters, new music
- New mode: Boss Battle (co-op). Everyone in the arena fights 4 waves of monsters and then a boss, with 3 lives each. The frag box counts your kills; the top right shows the wave and what's left.
- Monsters in deathmatch: an arena now has a 15% chance of creatures loose in the level. Killing one is no frag and dying to one costs none.
- Music: every round opens with the Hellmatch theme, and four new fast-paced tracks join the rotation.
- Boss Battle picks the larger levels; monsters that get stuck or snipe from unreachable ledges teleport back to the fight; no fresh lives from leaving and rejoining.

## Update - 17 Oct: FreeDM Arena is now Hellmatch
- New name: Hellmatch. The map is now mg_hellmatch, with a new title, map icon and loading screens. Servers that load it by Workshop ID don't need to change anything.
- Music: the levels' own soundtrack plays during rounds, with longer tracks in free for all and team deathmatch and short ones in one-life rounds. Turn it down with your music volume.
- Fixed: you could see through walls, ledges, pillars and closed doors by running up against them.
- Kill messages at the top no longer get cut off: long ones wrap onto a second line. Player names on the game HUD are shortened to 12 characters (chat and the scoreboard still show full names).
- Spectating: the screen shows who you're watching and "TYPE !BACK TO PLAY", and the score at the top right follows the arena you're watching.
- !help shows the controls (!doom still works). While spectating it also shows how to switch player.
- One-life rounds (team elimination, last man standing): once you're out, whether killed or gone to spectate, you wait for the next round instead of taking over a bot. Fixed: typing !back after being knocked out could leave you stuck.
- Lighter on servers: the script uses about half the server time it did.
- Fixed: players joining mid-round could be left standing in the lobby with a knife and parts of the on-screen text missing. They now go straight in.
- No more money for kills (nothing can be bought anyway).
- The lobby bhop course is gone: it was there for late joiners, who now take a bot's place instead of waiting.
- The loading screens and description now make clear this is an unofficial fan project that uses Freedoom's content.

## Update - 16 Oct @ 8:59pm
- Players joining mid-round now take a bot's place when every arena is full (or it's a one-life round), instead of waiting for the next round. In one-life rounds you take over the bot's marine where it stands.
- Fixed: players could spawn stuck in walls (some spawn points sat right against a wall). Every spawn point is now checked and moved clear.
- Fixed: a player could occasionally end up outside a level and walk off into the void. Anyone outside a level is now put back at a spawn point.
- Bots no longer get stuck walking into walls toward enemies on the other side; they only chase enemies they can reach and step out of each other's way.
- New loading screen pictures with the controls and a map overview, plus a map icon and radar overview.
- New option: !hud scores hides the Doom HUD while the scoreboard is open (off by default).
- Weapon-start announcements now use Freedoom's weapon names (pump-action shotgun, minigun, SKAG 1337 and so on).
