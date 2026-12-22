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
4. **Tank yard**: results in `lab/STATUS.md`; `excl` hull settled (bullets stop on the move). Fourth session 23 Dec 00:15 to 00:50 (`tools/slot_0015.sh`, log `out/wd_run8.log`): script cost, push-out. CS2 on a hidden desktop: `lab/tools/desk.py`.
5. **Questions for skink52**: `docs/QUESTIONS.md`, one message to the monsoon session by 05:40 and 14:15 on 23 Dec.
6. **Usage: skink52 allows more until 06:00** (63 % used at 23:34). Running: design repair and the workflow `coldfront-tanks` (both tanks, on this PC, output in `models/tanks/`,
   scratch `D:\work\warfare3\models\`). Gunships and AA guns / launchers run in the cloud since 23:40
   (`cloud/coldfront-gunships`, `cloud/coldfront-aa`; read with `python D:\work\warfare-cloud\tools\comms.py`; corrections go through the monsoon session). New cloud
   jobs: brief in `docs/CLOUD_JOBS.md`, title to the monsoon session, which may start them. Quiet window for CS2: 00:10 to 00:50.

## Rules that are easy to forget
- **No shop, points or prices in the map script** (skink52, 22 Dec). Work order: `docs/SCRIPT_NEEDS_noshop.md`; check it is done after the integration step.
- CS2 and full map compiles only in our turn (monsoon, trenchwarfare, then this map), one at a time, ended by us, checked with `memgate.py stale`.
- Other maps' projects and the WarfareMode plugin are read-only here. The plugin never goes to the public repo.
- Fixed inputs and budgets: `docs/DECISIONS.md`. Model rules: `docs/MODEL_SPEC.md`.
