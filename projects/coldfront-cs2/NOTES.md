# mg_coldfront: working notes

AI-generated (Claude) for skink52. Third warfare map: 64 players, five flags, 1-2 tanks a side, a gunship with a gunner that can be shot down.

## Resume here (23 Dec 2026, 08:45)
State: **the first grey build (no baked light) compiled at the first try, loads in CS2 in about 30 s and its script runs without errors.** Pictures: `D:/work/warfare3/look/20261223_075844/shots`.
skink52 allows CS2 on screen until 15:00 on 23 Dec; then off screen if the PC has room, or ask. Every compile, deploy and CS2 start needs a slot from the management session (the one of 23 Dec was given back at 08:08).
Plan with times: DESIGN section 15. Cut 24 Dec 12:00 UTC, last compile starts 25 Dec 15:00 UTC, end 26 Dec 03:00 UTC.

**Results of the first slot:** compile 446 s (nav 8,097 areas), vpk 20 MB. Script on a dedicated server with 47 bots: 0.49 ms a tick on average, worst tick 13 / 5 / 2 ms in the three minutes. That is the idle cost only: nobody moved.
**Bots stood still.** Two things found, neither confirmed in CS2 yet: (1) the server stayed in its warm-up after our one `EndWarmup` call: the script now repeats it; (2) the whole way from the East base to flags D and E was missing from the
navigation, because NONAV boxes and solids left no gap: `tools/nav_flood.py --fix` opened 993 cells (`data/nav_open.json`), new map files in `D:/work/warfare3/gen/v6/out`.

**Next slot:** (a) `python tools/make_addon.py --gen D:/work/warfare3/gen/v6/out --script-only --debug --apply`, `compile_addon.py --go --only script` if there is one, `python lab/tools/cf_server.py --go --bots 64 --secs 100`: the `[cf] dbg` lines say why bots stand;
(b) `make_addon.py --gen .../v6/out --apply`, `compile_addon.py --go --preset full` (baked light), `python ../../tools/navcheck.py`, `python D:/work/warfare3/t/navcover.py` (share of the planned ground with nav); (c) `cf_look.py --launch --onscreen --fps`; (d) `cf_server.py` with driving tanks (test build).

1. **Layout** (`data/layout_blockout.json`, `docs/LAYOUT_CHANGE_1.md`): 58 of 58 hard checks. Eight simulated 64-player rounds: 4 to East, 4 to West, sides swapped halfway (old layout: 10 of 11 to East). No critic has looked at it yet.
2. **Generator** (`tools/gen/`, `PLAN.md`): 285 s; two harmless red lines (one wall, one cover piece without a place; six terrain slivers under others). `mapsanity` clean. Output `D:/work/warfare3/gen/v5/out`.
   Open: joint review of its three parts; trees in the burnt quarter are still green; the mill chimney stands inside the mill; look "full".
3. **Script** (`src/`): reviewed (`docs/SCRIPT_REVIEW_1.md`), tank cost cut and shop skins are in; mock 487, tank 126, tank maths 52, gunship 246, weapons 225, review 123 green (simulated).
   Support gets a second load of two rockets at 5 in a row. Open: launcher weapons (`docs/LAUNCHER_HANDS.md`); model places and body groups (`docs/SCRIPT_NEEDS_models.md`); one simulated match set a man down on another man when a tank pushed (seed 115).
4. **Sounds**: 68 events, all stock CS2 (`tools/cf_sounds.py`), chosen by name, not heard yet.
5. **Models**: tanks: code in `models/tanks/` is the last state, critiques in `D:/work/warfare3/models/tanks/critique_*.json`; start a new job from these, do not resume `wf_e0555626-72e`. Soldiers converted (`docs/SOLDIERS.md`; judge and finish open, `wf_f7c6f448-a90`; never into git).
   The map uses stand-ins until then (`run_gen.py --own` takes ours).
6. **Agents**: weekly allowance 92 % on 23 Dec 06:40, reset 26 Dec 03:00 UTC. None run until the management session says what share Coldfront may use. Then, in this order: layout critics (`wf_91fdb373-1e1`, tell them about change 1b), generator integration
   (`wf_d042665e-fdf`), tank models, soldiers. Script `D:/work/warfare3/wf_state.py` shows each run.
7. skink52's answers: `docs/DECISIONS.md`, `docs/QUESTIONS.md`.

## Rules that are easy to forget
- **No shop, points or prices in the map script** (skink52, 22 Dec). Work order: `docs/SCRIPT_NEEDS_noshop.md`; check it is done after the integration step.
- CS2 and full map compiles only in our turn (monsoon, trenchwarfare, then this map), one at a time, ended by us, checked with `memgate.py stale`.
- Other maps' projects and the WarfareMode plugin are read-only here. The plugin never goes to the public repo.
- Fixed inputs and budgets: `docs/DECISIONS.md`. Model rules: `docs/MODEL_SPEC.md`.
