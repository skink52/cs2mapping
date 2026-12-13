# New-user experience: tracker

**Last updated:** 2026-12-13 (tracker written; no item started)

Work to make the repo quicker to set up and use for newcomers, including people who do not code and drive it with an AI assistant.
Ideas from skink52. This file is the resume point: when a session is restarted ("continue"), it reads this file and
carries on from the first row that is not Done or Skipped. Each piece is committed and pushed with its row updated.

| # | Item | Status | What was done / why skipped or changed | Commit |
|---|---|---|---|---|
| 1a | `cs2mapping.py init`: settings file wizard; `tools/cs2paths.py`; tools read the file where cheap | Not started | | |
| 1b | `setup.bat` / `setup.sh`: `.venv` + tiered requirements | Not started | | |
| 1c | `cs2mapping.py doctor`: download link and target folder for each missing tool | Not started | | |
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
