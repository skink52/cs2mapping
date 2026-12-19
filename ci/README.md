# ci/: repository checks

What GitHub Actions runs ([`.github/workflows/ci.yml`](../.github/workflows/ci.yml)), runnable by hand from the repo root. None of it
needs CS2. These files are not part of the pipeline and are not copied to the PC.

| File | What it does |
|---|---|
| `check_repo.py [check ...] [--json FILE]` | Nine checks, all by default: `python` (every tracked `.py` compiles), `node` (`node --check` on every `.js` / `.mjs` / `.cjs`; skipped without Node), `json`, `hygiene` (no build output, nothing over 20 MB), `private` (no user-profile paths), `control` (no control characters in text: usually a Windows path whose backslash was lost), `licence` (both licence files in the root and each project, no README calling the repo's code MIT), `docs` (the stage C and stage D lists in `pipeline.md` and `tools/README.md` match the code), `index` (`docs/index.json` names no file that has gone; merely out of date is a note, not a failure). Exit 1 when a check fails. |
| `docs_index.py [--check] [--stdout]` | Builds `docs/index.json`, the agents' map of the repo, from CLAUDE.md's routing table, the tool indexes and the docs (routes, docs with sizes and the big ones' section titles, tools, gotcha sections, galleries). Run it after adding or moving a doc or tool. |
| `check_links.py [--anchors] [--baseline FILE] [--json FILE] [path ...]` | Relative links in tracked Markdown: the target must be tracked, with the right letter case; `--anchors` checks `#heading` fragments too. |
| `known_broken_links.txt` | Links CI accepts for now, one `file: link` per line. Remove a line when its link is fixed; the checker says when one no longer applies. |
| (in the workflow) `python create/test/api.py --strict --check "ports/*/scripts/*.js" "tools/*.py" autoport/livetest.py ...` | Strict since 11 Nov 2026 (19 Dec 2026: a script-input name or `Instance.On<Event>` registered twice in one file is printed as WARN, which never fails). Every ported map's script, the JavaScript the stage C generators hold (`tools/*.py`), the live-test probe and the original addons' built scripts call only what Valve's typings declare (INVALID fails), and nothing the typings mark deprecated (DEPRECATED fails) unless `create/test/api_allow.txt` gives that file and call a reason (ALLOWED, counted, shown). A new deprecated call fails CI: use the spelling `python create/test/api.py <name>` prints, or add an allowlist line saying why it stays. Passing is "simulated": the names exist; it does not show a script works in CS2. |
| (in the workflow) `python create/test/dts_check.py --copies` | Every project copy of the cs_script typings that `create/libsync.json` lists is the same file as `create/test/point_script.d.ts` (line endings ignored); a difference is printed as declarations added, removed and changed. Comparing with Valve's install copy (`--install`) or GameTracking-CS2 (`--remote`) is by hand only. |
| `mock_ports.sh [players=8] [seconds=30]` | Every `ports/*/scripts/*.js` through the stand-in engine. A simulated run: it finds script errors, it does not show anything works in CS2. |

Before pushing: `python ci/check_repo.py && python ci/check_links.py --anchors --baseline ci/known_broken_links.txt`, then the unit
tests (`python -m unittest discover -s tools/tests`, `python -m unittest discover -s autoport/tests`).
What each CI job does and does not prove: [docs/reference/compatibility.md](../docs/reference/compatibility.md#what-ci-covers).
