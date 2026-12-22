# The gunship in the script

Files: `src/06_cfg_gunship.js` (numbers), `src/40_gunship.js` (code, prefix `gs`), `test/test_gunship.mjs`. Rules from `DECISIONS.md`, numbers from research g1.
Everything here is **simulated**: nothing has been seen in CS2. AI-generated (Claude) for skink52.

## One sortie

| s from the call | What |
|---|---|
| 0 | siren and "ENEMY GUNSHIP" for the other side, lamps amber (red on station), HP = 92 for each enemy, 400 at least, no more than 17 enemies count |
| 10 | it appears over the caller's base, drawn small, and grows. The circle's angle is a formula of the game time |
| 16 | the caller is taken aboard if he is in the briefing room, in his base or at an own flag ("ABOARD IN n" before, "GO TO A FLAG" otherwise); it can be hit from now on |
| 20-80 | station, one lap of 60 s: the guns fire |
| 81.5 | he is back in the briefing room, alive, no death counted, and deploys again |
| 88 | gone |

- **Who may call it:** a man with the seat: six kills in a row without dying, or the man with the most time in the circle when a flag is taken. One seat a side at a time,
  not before 3:00, it runs out after 90 s. F held 0.5 s calls, F again before he boards gives it back. From 240 s into the battle, 240 s between two of one side,
  three a side in a round (one with fewer than 20 players), one in the sky, none in the last 100 s. Its own kills do not count towards the next streak.
- **No griefing:** 15 s without a hand on anything, holding E for 1 s, quitting or changing sides empties the seat. The side's next man with a seat takes it.
  Until then the crew shoots by itself, badly. A caller who never comes does not stop the sortie.
- **Bots** call one only on a side with no human. The bot stays on the ground; the crew shoots in its name.

## Guns

A, S, D choose. The round's place is fixed at the trigger by one trace, so a roof takes it; damage comes when it arrives.

| Gun | Flight | Rate | Damage |
|---|---|---|---|
| 25 mm | 0.4 s | 6 a second, hot after 3 s | 12 within 30 u |
| 40 mm | 1.2 s | 3 rounds 0.6 s apart, then 10 s | 60 to 20, 40 to 110 u |
| 105 mm | 1.7 s | one in 20 s | 120 to 30, 80 to 200 u; whistle and screen-edge arc for everybody within 400 u at the trigger |

No fire outside 75 deg to the side or 30-88 deg down (18 with the zoom), nor into the enemy's sanctuary. A man it has killed takes half its damage for 15 s after he deploys. SPACE: flares, two, 12 s apart.

`CONFIG.LAB.ZOOM`: `scope` (hidden G3SG1 without rounds, CS2 zooms it alone), `dolly` (the camera moves in along the view), `none`.

## What hurts it

Anti-air guns 6 a hit without a limit. Missiles 200, six **hits** in a sortie (those the flares drew off do not count). Rifles 0.5 a hit, 3 HP a second for the whole side. Tank machine guns 5 HP a second for the side. Anything else at most 100 a hit.
Smoke at half, fire at a quarter (looks only). Shot down: the gunner dies as the last shooter's kill, it falls in 4-7 s to a place of `LAYOUT.crash`, blast, wreck until the next sortie.

One log line a sortie: how it ended, time with a gunner, kills, HP lost by source. Tune `CONFIG.GUNSHIP.HP` with it, nothing else.

## Tests

`node test/test_gunship.mjs` (15 s, 246 checks) and `node --jitless test/test_gunship.mjs time`. `real` uses the other parts' files instead of stand-ins.

How often it is shot down comes from whole rounds on the real layout (`sim_balance.mjs`): 8 of 17 / 6 of 15 / 15 of 32 / 10 of 26 with 10 / 16 / 32 / 64 players, 11 of 23 with 32 + 32 bots; all together 44 %.

| Cross-check, g1's guesses about people (400 sorties a line) | Shot down |
|---|---|
| 8 / 16 / 24 / 32 a side, each gun usable three quarters of the time | 40 / 16 / 28 / 45 % |
| 32 a side: each gun half the time / both always | 31 / 58 % |
| 32 a side: no missiles / no anti-air guns / no flares used | 6 / 3 / 51 % |

Script time, jitless, 64 humans: 0.09 ms a tick with a gunner, 0.07 with the crew alone; about 17 calls a tick more on average.
