# Monsoon: shared-file updates and new tools from 19 Dec 2026

For the session working on `projects/monsoon-cs2/`. The 19 Dec overnight pass changed six shared files that monsoon keeps copies
of. They were pushed to hellmatch, space-racer and trenchwarfare (commit 94a2106d), and held back from monsoon so its overhaul isn't
disturbed. **Update monsoon yourself when you next commit:** `python create/libsync.py push monsoon-cs2`, rebuild/check, then commit.
Delete this file once that is done (and drop its row from [../INDEX.md](../INDEX.md) if one was added).

Everything below is Unit tested or Simulated only; nothing was compiled, opened in Hammer or run in game.

## What changes in monsoon's copies

| File | Change | What to watch |
|---|---|---|
| `tools/vmaplib.py` | Stable node GUIDs (uuid5 of group + `key=`), `digest()`, `prune_refs()` | `finish()` now prunes removed nodes from visibility / hiddenFlags / selection sets: a generated map can have **fewer** visibility entries than before (the template's stale one goes). Counts in monsoon's own checks may shift by one. |
| `tools/vmapgen.py` | EditKeeper matches nodes by GUID + digest (falls back to the old position/bbox match for maps made without keys); walks nested CMapGroups | Pass `key=` on ent/room/shell/hint/Terrain.build to get stable matching; skink52's Hammer edits then survive regeneration more reliably. |
| `tools/vmesh.py` | `polymesh_open` fits textureAxisU/V and textureScale to custom UVs (`fit_face_params`), `tex_axes=`, per-face `scale=`/`shift=`, `uv_mismatch()`; uses `create/texsize.py` for real texture sizes | Default output is byte-identical; only new arguments change anything. |
| `tools/check_mesh.py` | Exit codes 0 / 1 (bad mesh) / 2 (usage or missing map), `--help`, `--json`, importable `check()` / `check_map()` | Anything that parsed its stdout or assumed exit 0 on a bad mesh should use the exit code or `check_map()`. |
| `tools/placer.py` | `--help` | none |
| `test/mock_point_script.mjs` | Keeps the **first** `OnScriptInput` handler and flags a second (as CS2 does; `hooks=all|first|last`); models `GameRules.TerminateRound` / `AddTeamScore` / `GetTeamScore` / `StartWarmup` / `EndWarmup`; save data between runs (`save=`); `ServerCommand` applied at end of tick (`cmdnow` for the old behaviour) | A script that registers the same input twice will now see only the first handler in the mock. ServerCommand effects arrive one step later in mock runs. |

libsync also reports monsoon copies **newer** than the master: `tools/build_prop.py` and `tools/patch_vmap.py` (diff, then
`libsync.py pull create/<file> monsoon-cs2`), and ORIGIN CHANGED forks from monsoon (`check_play.py`, `gmod_assets.py`, `sim_balance.mjs`):
port the generic part into `create/` and `ack`.

## New tools monsoon can use

- `tools/compiledcheck.py`: checks a compiled map VPK against its source vmap (entities, I/O, references, cubemaps, sound events)
  with Source 2 Viewer CLI. Finding: **command-line builds ship no baked cubemaps** (0 of 90 addon map VPKs on the PC); reflections
  from water etc. are not coming from a baked cubemap. See the gotchas row in [../reference/cs2-gotchas.md](../reference/cs2-gotchas.md#vis-and-compile).
- `tools/vmapmerge.py`: 3-way vmap merge (base = last generated map, ours = Hammer save, theirs = new generator output). [../creation/vmapmerge.md](../creation/vmapmerge.md).
- `create/movement.py` + `create/spread.py`: shared movement numbers and a first-contact spread simulator on the check_play walk graph;
  `check_play.py` models crouch-jumps and counts `point_nav_walkable` as a nav seed. [../creation/competitive-analysis.md](../creation/competitive-analysis.md).
- `create/test/dts_check.py`: compares the typings copies with Valve's install copy.
- `tools/dlldiff.py` + [../reference/engine-diff-csgo-cs2.md](../reference/engine-diff-csgo-cs2.md): CS:GO vs CS2 names from the DLLs.
- [../reference/research-backlog-2026-12-19.md](../reference/research-backlog-2026-12-19.md): unbuilt findings, including proposed
  cs_script-notes.md text (save data, convars, duplicate input handlers, V8 version) — that file had uncommitted monsoon edits, so it was not touched.
