# mg_coldfront: working notes

AI-generated (Claude) for skink52. Third warfare map: 64 players, five flags, 1-2 tanks a side, a gunship with a gunner that can be shot down.

## Resume here (23 Dec 2026, 08:55)
State: the first grey build compiled at the first try (446 s, no baked light), loads in CS2 in about 30 s, script without errors. Pictures: `D:/work/warfare3/look/20261223_075844/shots`.
CS2 may be on screen until 15:00 on 23 Dec; then off screen if the PC has room, or ask. Every compile, deploy and CS2 start needs a slot from the management session (asked for at 08:50).
Plan with times: DESIGN section 15. Cut 24 Dec 12:00 UTC, last compile starts 25 Dec 15:00 UTC, end 26 Dec 03:00 UTC. The weekly allowance was reset on 23 Dec: agents at full strength.

**Why bots stood still (likely, not confirmed in CS2):** the briefing rooms had navigation. A bot without a goal goes to the ground longest not visited, which was the briefing room below, walks to the point above it and stops. Measured: 500 to 800 u in the first 10 s, then nothing.
The rooms have no navigation now. Also mended: the missing way from the East base to D and E (`tools/nav_flood.py --fix`, `data/nav_open.json`), warm-up that did not end (the script repeats `EndWarmup`).
**Idle cost** on a dedicated server with 47 bots: 0.49 ms a tick on average, p99 1.3. With fighting: not measured.

**Next slot** (sources frozen in `D:/work/warfare3/snap/b2`, commit 081f9b40, because agents edit `src/`): from that folder `python tools/make_addon.py --gen D:/work/warfare3/gen/v7/out --stage D:/work/warfare3/snap/stage_b2 --debug --apply`,
`compile_addon.py --go --preset full` (stop at 15 minutes), `cf_server.py --go --bots 64` (the `[cf] dbg` lines show whether bots walk; cost with fighting), the same without `--debug` for the normal script, then `cf_look.py --launch --onscreen --fps`.

**Agents running since 08:47:** `wf_6701ee25-68f` tanks, `wf_4c5a34bb-754` soldiers and hand-held launchers, `wf_e5a0f75e-60b` house kit, gunships, AA guns and loose ends into the generator (output `gen/v8`, `gen/v9`).
**Who builds which landmark (management session, 23 Dec):** church, town hall, gate rooms, gate towers and Vault come from `cloud/coldfront-market`; roundhouse, rail yard and trains from `cloud/coldfront-rail`; border crossing, Line House and salt bridge from `cloud/coldfront-border`; ground materials from `cloud/coldfront-ground`.
The house kit (`cloud/coldfront-houses`) gives houses, ruins, garden, yard and factory walls and river pieces only; its own versions of the landmarks stay off. The generator keeps the plain stand-ins at those places until the branches are done.
**Cloud:** eight briefs in `docs/CLOUD_JOBS.md` ("Second round"), pushed to `warfare-cloud`; the management session starts them.

1. **Layout** (`data/layout_blockout.json`, `docs/LAYOUT_CHANGE_1.md`): 58 of 58 hard checks. Eight simulated 64-player rounds: 4 to East, 4 to West, sides swapped halfway (old layout: 10 of 11 to East). No critic has looked at it yet.
2. **Generator** (`tools/gen/`, `PLAN.md`): 285 s; two harmless red lines (one wall, one cover piece without a place; six terrain slivers under others). `mapsanity` clean. Output `D:/work/warfare3/gen/v5/out`.
   Open: joint review of its three parts; trees in the burnt quarter are still green; the mill chimney stands inside the mill; look "full".
3. **Script** (`src/`): reviewed (`docs/SCRIPT_REVIEW_1.md`), tank cost cut and shop skins are in; mock 487, tank 126, tank maths 52, gunship 246, weapons 225, review 123 green (simulated).
   Support gets a second load of two rockets at 5 in a row. Open: launcher weapons (`docs/LAUNCHER_HANDS.md`); model places and body groups (`docs/SCRIPT_NEEDS_models.md`); one simulated match set a man down on another man when a tank pushed (seed 115).
4. **Sounds**: 68 events, all stock CS2 (`tools/cf_sounds.py`), chosen by name, not heard yet.
5. **Models**: tanks: code in `models/tanks/` is the last state, critiques in `D:/work/warfare3/models/tanks/critique_*.json`; start a new job from these, do not resume `wf_e0555626-72e`. Soldiers converted (`docs/SOLDIERS.md`; judge and finish open, `wf_f7c6f448-a90`; never into git).
   The map uses stand-ins until then (`run_gen.py --own` takes ours).
6. **Agents**: `D:/work/warfare3/wf_state.py` shows each run. Still to start: layout critics (old run `wf_91fdb373-1e1`; tell them about change 1b).
7. skink52's answers: `docs/DECISIONS.md`, `docs/QUESTIONS.md`.

## Rules that are easy to forget
- **No shop, points or prices in the map script** (skink52, 22 Dec). Work order: `docs/SCRIPT_NEEDS_noshop.md`; check it is done after the integration step.
- CS2 and full map compiles only in our turn (monsoon, trenchwarfare, then this map), one at a time, ended by us, checked with `memgate.py stale`.
- Other maps' projects and the WarfareMode plugin are read-only here. The plugin never goes to the public repo.
- Fixed inputs and budgets: `docs/DECISIONS.md`. Model rules: `docs/MODEL_SPEC.md`.
