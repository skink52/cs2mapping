# mg_coldfront

A 64-player Counter-Strike 2 battle map for a private server: a fictional German border town, October 1987. Five flags, drivable tanks, and a gunship with a player as its gunner
that can be shot down.

**State: design done, script and generator in progress. No map yet; everything is simulated except the tank tests in `lab/STATUS.md`.** Start with `NOTES.md`.

| Read | For |
|---|---|
| `docs/DESIGN.md`, `docs/DESIGN_REVIEW.md` | the map and the rules; what the reviewers found |
| `docs/DECISIONS.md` | what is fixed, and why |
| `docs/img/01_top.jpg`, `06_oblique.jpg` | the layout on grey boxes |
| `data/layout_blockout.json`, `tools/layout_*.py` | the layout and the tools that measure and draw it |
| `docs/SCRIPT.md` | the game script in `src/`, tests in `test/` |
| `lab/` | the tank test yard (addon `mg_tanklab`) |

**AI-generated code.** This project was written by Claude (Anthropic) under the direction of skink52. Test it before you rely on it.
Licence: as in the other projects of this repo, non-commercial.
