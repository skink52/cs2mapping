# Playtest, build of the night of 26 December 2026

AI-generated (Claude) for skink52. New since the build of 25 December: the rifles' stocks, skins on the guns, light in the mines, a smaller download.

**Start:** CS2 with the Workshop Tools on `mg_trenchwarfare`, wait a few seconds, then in the console `map mg_trenchwarfare`, `sv_cheats 1`.
Bots are off. For targets: `bot_add` a few times. The mines open after 20 kills or two and a half minutes.

**Look at first:** the four rifles in your hand (1), then a walk through the high drive and the listening gallery (4).
Already seen in CS2 with one player: all six guns in all skins, the light below, the round restart, no missing files. Not checked: anything with two players, sound.

## A. Guns
1. **Stocks:** all four rifles have their real thickness again and go down at the grip instead of being thinned. Hold, bolt, reload, inspect (F). Does any wood come through the glove?
2. **Winchester:** its steel is straight and the dark hollow behind the receiver is gone.
3. **Skins:** `ent_fire weapon_ssg08 Skin 1` (camouflage of 1917), `2` (gold), `3` (mud bands), `0` (none). The others: `weapon_awp` Gewehr, `weapon_g3sg1` Winchester, `weapon_scar20` Mondragon, `weapon_hkp2000` Colt, `weapon_glock` Luger. Do you like all three?

## B. Mines
4. **Light:** the floor of the high drive was black, the listening gallery had two lamps. Bright enough now, or too bright? Frame rate?
5. Everything else about the mines and the charge room: [the sheet of 25 December](PLAYTEST_25DEC_NIGHT.md), sections A and B.

## C. With a server or a second player
6. **HUD of another player:** watch somebody while you are dead, then respawn. Nothing of theirs may stay on your screen. (A man who only watches no longer sees the watched man's HUD: that is the price.)
7. **CS2's own guns** (`g1.0` from the server plugin): the script gives the SSG 08 to both sides. In-game verified from the console, not with the plugin.

## What skink52 found (26 Dec, about 23:00) and where it stands

Fine as it is: the guns (small clipping with the AWP: leave it), the Winchester, the skins, the light, the reflections, the round change. Work for the next build:

| # | Note | State |
|---|---|---|
| 1 | One old mine from before the war: rails from the German to the British side | built in source: one line from dugout to dugout, blocked by a barricade at the front (`docs/MINE_ONE.md`); computed, not seen in CS2 |
| 2 | Walkways that look passable and block: (-1144, -1337) at both charge stacks, both sides; the sandbag wall at (-961, -1465): peek hole, and shortened or closed to the log pile | opened or closed in source on both sides, the wall has a peek hole; `tools/check_mine.py --ways` finds no gap of 20 to 40 left but three written exceptions (benches, winch) |
| 3 | The charge: warning to leave, then an explosion that hurts in the room | in the script: 10 s fuse nobody can stop, warning and countdown, blast that kills in the room and falls off outside; simulated |
| 4 | Shorter messages below ("Friendly explosives, defend") | done in the script, list in [HUD.md](HUD.md); simulated |
| 5 | Beds, tables, stretchers solid: (-1995, -1497), (-2073, -1647), (-2182, -1740); everything else down there checked too | cause: the room kit had no collision hull at all; hulls added (list `step47`), `tools/check_props.py` checks it; computed |
| 6 | Rifles, spade and pickaxe lean out of the wall instead of against it; every leaning prop of the map checked | cause: rifles turned the wrong way, spade and pick modelled 99 degrees apart; mended in the mines and at 13 places outside (stage `9x_lean`), two pairs without a wall taken out; computed |
| 7 | Sandbag piles with invisible faces: (1033, -1100, -320), (-196, -1193, -329); looked for everywhere | cause: the bags had no undersides and the back rows were left out; closed all round, bags rounder up close; computed |
| 8 | Mine turntables (-890, -1599) are low quality | new model (worn plate, pivot, ring rail, locking lever); not seen in CS2 |
| 9 | Trench flight starts in first person, the toggle stays | done in the script, the help line says "E View"; simulated |
| 10 | Pictures for the Steam page | five ideas in [STEAM_PICTURES.md](STEAM_PICTURES.md), after the new mine |
| 11 | No real units' signs, no cross on the soldiers (found by the picture helper, 27 Dec): the title on every British sleeve, the cross on the medic's bag and the blanket roll, the number 8 on one German shoulder strap; in the colour, relief and roughness pictures | cleaned copies are in the next build (list `step46`), not yet in the map |
| 12 | The HUD for 64 players, nothing left out (27 Dec) | done in the script, simulated for an hour ([HUD.md](HUD.md)) |
