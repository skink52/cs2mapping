# mg_coldfront: working notes

AI-generated (Claude) for skink52. Third warfare map: 64 players, five flags, 1-2 tanks a side, a gunship with a gunner that can be shot down.

## Resume here (23 Dec 2026, 00:00)
State: **design finished and approved (phase 1 done). Script in review, generator started, tanks being modelled. No map yet.** Only the tank test yard `mg_tanklab` has run in CS2.
skink52 confirmed the name (Coldfront) and allowed CS2 tests on screen until 15:00 on 23 Dec; after that off screen only if the PC has room, or ask.
**Plan with times: DESIGN section 15. First grey compile: morning of 23 Dec. Cut: 24 Dec 12:00 UTC. Last compile starts 25 Dec 15:00 UTC.**

1. **Design**: `docs/DESIGN.md`, `DESIGN_REVIEW.md`, `data/layout_blockout.json`, 20 pictures. Measured again by the main session: 52 of 52 hard checks, 4 advice checks red.
   `test/test_layout_eval.py` is out of date (1 failure, 6 errors: it describes the tool before v2); the layout tools' old copies are in `D:\work\warfare3\tools_before_v2\`.
   **Generator**: workflow `coldfront-generator` (run `wf_d042665e-fdf`), code in `tools/gen/`, output in `D:\work\warfare3\gen\`.
2. **Script** (run `wf_ea709e2e-193`): integration done 22:57, rerun by the main session 23:00: mock 463, tank 126, tank maths 51, gunship 243, weapons 224, HUD 33, all green. Shop, points,
   text rule and glide are in. Resumed 23:40: four reviewers, then a fixer who also
   writes the layout converter and tunes the balance on the real layout.
3. **Known script doubts:** gunship shot down 55 % in 64-player rounds (target 35 to 45), tank life 56 s with 32+32 bots (target 90 or more; likely the parks see each other in the synthetic
   layout), tank shell 46 % of kills with 10 players (max 40), a script reload costs 1,083 calls in one tick. Tune on the real layout.
4. **Tank yard**: hull form settled in CS2 (`excl` with glide). **Script time is over its limit** on a dedicated server (23 Dec 01:26, `lab/STATUS.md` last section: four tanks 0.65 to 0.93 ms,
   limit 0.5; with crowds about 1.2 to 1.5, limit 1.0). Being cut offline by `coldfront-tank-cost` (work in `D:\work\warfare3\perf\`; its patch is applied after the script workflow ends);
   then one more server turn of 5 minutes: `python lab/tools/server_cost.py --go`. Model work orders for the script: `docs/SCRIPT_NEEDS_models.md`, `docs/LAUNCHER_HANDS.md`.
5. **skink52 answered all questions** (end of `docs/DECISIONS.md`): layout approved with bridges and destroyed quarters (change being made in `D:\work\warfare3\design\v3\`), 1980s soldiers
   from the Workshop (four items), support gets a second rocket load at 5, temporary map copy for the dedicated-server test.
   Running for these: `coldfront-layout-change-1` (run `wf_91fdb373-1e1`) and `coldfront-soldiers` (run `wf_f7c6f448-a90`, work folder `D:\work\warfare3\soldiers\`, never into git).
6. **Allowance: 84 % at 02:45, out at about 05:00, reset at about 06:30.** No new agent jobs until then. Each running job is stopped at the end of its current step and goes on after the reset with
   `Workflow {scriptPath, resumeFromRunId}` (finished steps come from cache; scripts in this session's `workflows/scripts/`): script `wf_ea709e2e-193` (FINISHED 03:32, `docs/SCRIPT_REVIEW_1.md`; the tank files are still the base of the cost cut, so its patch fits), tanks `wf_e0555626-72e` (a network drop at 02:50 ended both builders near the end; the code in `models/tanks/` is their last state, critiques in `D:\work\warfare3\models\tanks\critique_*.json`: do NOT resume, start a new job from these),
   generator `wf_d042665e-fdf` (all three parts done, mesh check clean on the old layout; next its integration step, but run it on the new layout), layout `wf_91fdb373-1e1` (change done 03:11: 58 of 58 hard checks, `D:\work\warfare3\design\v3\`, NOT yet copied to `data/`; two critics and the repair are next), soldiers `wf_f7c6f448-a90` (converted, `docs/SOLDIERS.md`; judge and finish are next), tank cost `wf_488707c7-e88` (cut done 02:53, stopped before its two reviewers: 4 driving 491 -> 429 us, 60 men pressing 1385 -> 868 us at the median, simulated; `D:\work\warfare3\perf\REPORT.md`). State at a glance: `python D:\work\warfare3\wf_state.py`.
   **After the reset, in this order:** layout change finished and measured; its corrections below; generator run on it; `check_mesh` 0 bad (pinched vertices hang the compiler); first grey compile (ask first);
   tank cost patch and the model work orders into `src/`; second server turn; soldiers; launchers.
   **Balance on the old layout: East won 10 of 11 rounds at 64 players**; swapping sides points at the ground (flag E falls about once a round, A 3 to 5 times; deploy places at D are 2,780 u away for West, 1,570 for
   East). The layout critics must work on this before the first dressed build, and the balance is run again on the new layout. The locomotive covers flag D's pole (also in the draft).
   **Corrections for the layout** (from the house kit and the generator): ground windows of E_hall (2092 and 2428, 1480), E_garage (2034.8, 1000), A_barn (-1960, -1374.4) lie inside their own doors; 7 deploy
   points stand in stairs (4 in A_house, 1 in N1, 2 in E_hall); flag B's pole blocks the mill door; `beet_cut` blocks tank lane l_w3r_0; new layout only: 6 terrain pieces overlap near (-4880, 1320), one wall
   and one cover piece missing. The house kit (`cloud/coldfront-houses`) reads `state`, `ruin`, `damage` and `side` on a building; it splits West and East at the border line, `side` overrules it (17 differ).

## Rules that are easy to forget
- **No shop, points or prices in the map script** (skink52, 22 Dec). Work order: `docs/SCRIPT_NEEDS_noshop.md`; check it is done after the integration step.
- CS2 and full map compiles only in our turn (monsoon, trenchwarfare, then this map), one at a time, ended by us, checked with `memgate.py stale`.
- Other maps' projects and the WarfareMode plugin are read-only here. The plugin never goes to the public repo.
- Fixed inputs and budgets: `docs/DECISIONS.md`. Model rules: `docs/MODEL_SPEC.md`.
