# New-user experience: tracker

**Last updated:** 2026-12-13 18:55 (1a, 1b, 1c done)

Work to make the repo quicker to set up and use for newcomers, including people who do not code and drive it with an AI assistant.
Ideas from skink52. This file is the resume point: when a session is restarted ("continue"), it reads this file and
carries on from the first row that is not Done or Skipped. Each piece is committed and pushed with its row updated.

| # | Item | Status | What was done / why skipped or changed | Commit |
|---|---|---|---|---|
| 1a | `cs2mapping.py init`: settings file wizard; `tools/cs2paths.py`; tools read the file where cheap | Done | `cs2mapping.toml` (git-ignored; `cs2mapping.example.toml` checked in), `tools/cs2paths.py` (precedence argument > env > file > default; CS2 found through Steam's `libraryfolders.vdf`), `init` wizard (asks per key; `--yes` / no console asks nothing; never overwrites a different file without `--force`). **Changed:** TOML instead of the proposal's JSON (comments for non-coders, no doubled backslashes; stdlib `tomllib`, own reader for 3.9/3.10). **Where the file is read:** `cs2mapping.py` and `autoport/common.py`, which exports the file's values as the env vars every tool it starts already reads, so no tool changed. **Skipped:** per-tool reads in `tools/` and `create/` (steps 4-5 of the proposal; one tool per commit, and another session is editing `tools/` today) and the batch files (step 6: cannot be checked without real imports and builds). 9 unit tests; autoport 91 tests OK. | (this commit) |
| 1b | `setup.bat` / `setup.sh`: `.venv` + tiered requirements | Done | Tiers `core` (new `requirements/core.txt`: numpy, Pillow), `porting` (default), `creation`, `models`, `all` (adds the optional porting extras and `dev.txt`; not `models-optional.txt`, whose playwright needs its own browser download). Reuses `.venv`, runs `doctor` at the end, plain-language messages when Python is missing or pip fails. Tested offline in a scratch copy: unknown tier (exit 2), venv made, pip failure (exit 1); a full online install was not run (it downloads packages). | (this commit) |
| 1c | `cs2mapping.py doctor`: download link and target folder for each missing tool | Done | "How to get what is missing" after the problems: for each missing thing a download link or the exact steps (Workshop Tools DLC, BSPSource `bspsrc-windows.zip`, Source 2 Viewer `cli-windows-x64.zip`, SteamCMD, Node, TypeScript, Git, ffmpeg, the addon_template robocopy lines, import_map_auto) and the folder it goes in; required first, optional marked. Also checks `import_map_auto.py`, Source 2 Viewer CLI and SteamCMD (notes only). Paths now come from `cs2paths` (JSON keys renamed to the settings keys; nothing read the old ones). CS:GO content and CS:GO's `pak01_dir.vpk` point at setup.md: the repo does not say where to get them beyond "a CS:GO install". | (this commit) |
| 2a | `QUICKSTART.md`: port one `.bsp`; copy a starter project and compile a cs_script map | Not started | | |
| 2b | `cs2mapping.py new-project <name>`: starter template into `projects/<name>/` | Not started | | |
| 3a | `.cursorrules`, `.github/copilot-instructions.md`, `GEMINI.md` pointing at `CLAUDE.md` | Not started | | |
| 3b | Prompt cookbook in `docs/reference/ai-workflow.md` | Not started | | |
| 4a | Mermaid flowchart of the repo areas in `README.md` | Not started | | |
| 4b | Status column (Active / Paused / Complete) in the README project table | Not started | | |

## How this work is done

- Commits go to `main` with `[repo]` at the start of the message, after `python ci/check_repo.py` and
  `python ci/check_links.py --anchors --baseline ci/known_broken_links.txt` pass, then `git pull --rebase` and push.
- Another session works on the port pipeline's material step (`tools/pbrmatch.py`) and port READMEs at the same time: those are not touched here.
- `CAPABILITIES.md`, `tools/README.md` and `CHANGELOG.md` get a line per piece.
