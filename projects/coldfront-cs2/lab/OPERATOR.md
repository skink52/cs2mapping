# mg_tanklab: one session, about 60 minutes

AI-generated (Claude) for skink52. **Nothing was compiled or run by us. Every expectation below is a guess the session is there to test.**
Building, deploying, compiling, launching: `BUILD.md` (sections 1-4). Commands are typed in chat with `!`, or sent with
`python tools\lab_session.py --say "!e4"`.

## Before
- Map compiled with preset `nav` for part 1; with `full --novis` for G2, G3, G4 and G7 in part 2.
- `sv_cheats 1` (BUILD.md section 4). Dedicated server: private, and `sv_hibernate_when_empty 0`, or the script sleeps with nobody in.

## Part 1: automatic, about 25 minutes, nobody needed
1. `python tools\lab_session.py --launch`
2. `python tools\lab_session.py --say "!auto quick" --fresh --timeout 1200` (about 8 min). Many `INVALID`: stop here, read the `[tl]` lines, fix.
3. `python tools\lab_session.py --say "!auto" --timeout 2400` (about 16 min)
4. `python tools\read_log.py out\lab_console.log`: the line `DECISION` first. `XFAIL` is fine.
5. **E6 once more on a dedicated server** (`say !e6` in its console): only there does the cost count.

An empty dedicated server starts `!auto` by itself 20 s after the map load.

## Part 2: your eyes, about 30 minutes
Restore the window, join a team, `!help`. Record in a second window: `python tools\lab_session.py --record 2400`.
Write one line for each. `!stop` ends anything and puts everything home. Record the screen for E1, E2 and E4.

| # | Type | Look for | Note down |
|---|---|---|---|
| E1 | `!e1 side`, `!e1 kerb`, then `!e1 hull`, `!e1 anchor`; add `street` for the other feel | one tank at a time, chat says which. Judder at 150 and 330? Do kerbs feel like weight? | smooth or not, per tank and camera |
| E2 | `!e2 me`, once without and once with 50 ms of delay (`net_fakelag 25` where allowed) | nine passes at YOU: view jerks, stuck, thrown, inside the hull? | which pass, and what |
| Drive | `!solo D1`, `!tune street`, `!tune base`, `!out` | W/S, A/D, SPACE brake, SHIFT slow, F view, E held = out | which feel, and what is wrong with it |
| Shell | `!solo D1`, MOUSE1 at the ground, a wall, a tank | is the shell seen, as a streak? | yes / no |
| E4 | `!e4` | D1 (moved) and D2 (parented). The script only sees the SERVER's poses, so this is yours | does a turret swim, lag or shake on its ring? |
| E7 | `!e7 0` first, then `!e7 1` to `!e7 6`; MOUSE2 twice each time | the gap between the white boards grows x2.75, then x11.4? Gun or scope mask drawn? | which are usable |
| E5 | `!e5 long`, after 15 s `!drive D1` (you take the bot's seat under fire; ignore that run's rows), then `mp_restartgame 1` in the console while aboard | view back, normal size, can walk? A second player: a tiny body on the tank? | yes / no each |
| E3 | `!e3 human`, `!e3 human awp`, `!e3 human shotgun` | shoot the moving D3, then L1 (LagCompensate 1), best with delay | do hits land where you aim? |
| E8 | `!e8` | skin steps 8 and 16 a second, fan, wheels of D1 | even, or missed steps? |
| G1 | `!g1`, `!g1 alt`; hold MOUSE1, F = next gun, all three | smooth? own hull in view? shells seen from above, and from the ground? | per gun |
| G2 | `!g2`, `!g2 home`, `!g2 below` | 20 bots from about 3,600 u up, your body in three places | bots counted each time |
| G3, G4 | `!g3 thermal`, `!g3 plain`; `!g4`, `!g4 main` | grey heat look comes and goes? only YOUR fog changes? | yes / no; ask a second player |
| G5, G7 | `!g5`; `!g7`, `!g7 off` | camera slides forward as a zoom; glow through walls | usable? |
| fps | `cl_showfps 1` at the hub, in `!g1` over 20 bots, over 40 (`!bots 40`) | the yard is nearly empty: the real map will be lower | three numbers |
| E9 | `!e9` on a **dedicated server with two players** | three questions: fixed, for one player only, tied to the tank | `!heard yes` / `no` from both, three times |

## The yard, from the hub (start area, west side)
South: E1 lanes with kerbs 8 / 16 / 24 / 32 (the last must stop a tank), sight range, E2 pads with their form on a board. East: walls (one is invisible
player clip), firing range. North: ramps 10 / 20 / 30 / 40 (the last must be refused), trench, pit and dock, alley, street with bends, crowd pen.
Grid lines are 1 m apart. If a tank drives through the invisible wall with `!world trace` and stops with `!world grid`, traces do not see player clip: note it.

## After
Take `sv_cheats 1` off a server again. Send `out\lab_console.log`, the recordings and your lines. What each result decides: `STATUS.md`.
