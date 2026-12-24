# Trench Warfare: test sheet for 24 December 2026

AI-generated (Claude) for skink52. About 20 to 25 minutes. The full list stays in [TESTING.md](TESTING.md).

**Write down only what is wrong**, with the position (`getpos` or `!pos`). What you don't mention counts as good. Short on time: parts A, B and D.

**Start:** CS2 with the Workshop Tools on `mg_trenchwarfare`, wait a few seconds, then in the console `map mg_trenchwarfare`, `sv_cheats 1`, `cl_showfps 1`.
Each round is night, dawn or dusk at random. `mp_restartgame 1` starts a new round, often with other light.

## A. Look and view (the most important part)
1. **Briefing room:** readable, no fog, no rain inside. Your role and the countdown show.
2. **Your fire trench:** from the fire step, can you see over the parapet, and see the enemy trench? Try several bays.
3. **The other side's fire trench:** the same view back.
4. **Night, dawn, dusk:** dark enough at night, but a man in no man's land still visible? Is the mist too thick anywhere?
5. **Ground colour:** brown mud instead of grey, wet places and puddles. Your two ponds and the two brown trees.
6. **South end:** the trench line runs on as scenery; no hole, no floating edge, and you can't walk into it.
7. **Frame rate:** fire step, middle of no man's land, briefing room.

## B. Infantry
8. **Starting rifles:** Gewehr 98 (German), Lee-Enfield (British). Hands, bolt, reload.
9. **Streak rifles after 3 kills:** Mondragon (German), Winchester 1907 (British). Needs targets: `bot_add` a few times. Does it reach your hands, reload well, zoom in two steps? SHIFT+E goes back to the bolt rifle.
10. **Walking:** trenches, duckboards and the new crates and tins without catching on anything.

## C. Mortar: type `!mortar`, then wait for the next deployment
11. **The new mortars** (British Newton, German Minenwerfer): does the barrel kick, do smoke and sound come from the muzzle?
12. **The pit:** you can reach table, tube and shells and get stuck nowhere. The loose shells beside the piles are only for looks.
13. **Credit:** fire at the enemy, then die before the shell lands. Does the kill feed still name you? (A fault here is likely; the fix is ready.)

## D. Aircraft: type `!air`, then wait for the next deployment
14. **The new aircraft:** look, cockpit view, sounds.
15. **Flying:** mouse steers, W and S throttle, A and D roll, left mouse guns, right mouse bomb. Do the sight and the bomb ring sit where the shots land?
16. **Map edge:** one smooth turn back.

## E. Sound
17. Rifles, mortars, aircraft guns, the distant front.
18. `mp_restartgame 1`: is the distant front still there in the briefing room afterwards, or is it silent?
19. If sounds are missing altogether: close CS2 and start it again. Don't load the map a second time.

## F. With bots, only if you like
20. `bot_quota_mode normal`, then `bot_quota 19`: frame rate, and do they walk, fly and man the mortars? Afterwards `bot_quota 0` and `bot_kick`.

## Known already, no need to write down
- Some mud patches near craters have hard, jagged edges. Fixed in the source.
- It rains inside the canvas hangars. Fixed in the source.
- Rounds that end after 30 seconds: seen in one session only. **If it happens to you, please tell me**, and what you did before.
- Buying grenades and skins needs the server; it isn't there on your PC.
