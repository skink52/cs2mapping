# mg_tanklab: build, deploy, launch, read

AI-generated (Claude) for skink52. **Nothing here has been compiled or run in CS2 yet.** Times marked (guess) have no measurement behind them.
One known time: `trainface_test`, a smaller test map from the same template, took 3 min 58 s for a full build on this PC (22 Dec 2026).

All commands from `D:\work\warfare3\lab` in PowerShell (never from `C:\source1`). First:
```
$R  = 'C:\source1\cs2mapping'
$A  = 'C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive\content\csgo_addons\mg_tanklab'
$WD = 'C:\source1\cs2port\autoport\watchdog.py'
$env:PYTHONDONTWRITEBYTECODE = '1'
```

## 1. Make everything (no CS2; about four minutes, mostly the tests)
```
python tools\make_lab.py              # data checks, grid, map, heat look, script, all tests, api.py, tscheck, check_mesh, stage
python tools\make_lab.py --check      # is the stage current?
```
Unattended is the default: 20 s after the map load, with nobody on the server, the script runs `!auto` by itself (section 5).

| Made | From | Goes to (content addon) |
|---|---|---|
| `out/maps/mg_tanklab.vmap` | `map/make_map.py`, `yard.json`, `entities.json` | `maps/` |
| `out/maps/scripts/mg_tanklab.js` | `tools/build.mjs`, `src/`, `out/grid.json` | `maps/scripts/` |
| `out/content/lighting/.../thermal.vpost` | `map/make_look.py` | `lighting/postprocessing/mg_tanklab/` |

No models or materials of our own: tanks are the stock APC and Valve's tank monument (turret and barrel in one model), surfaces are stock dev grids.
Grid lines are 40 u apart = 1 m at the project's scale.

## 2. Deploy (dry run first)
```
python tools\deploy_lab.py
python tools\deploy_lab.py --apply
mkdir -Force ($A -replace '\\content\\','\game\') | Out-Null       # first time only: the compiled side of the addon
```
Held (exit 3, nothing written) while a `cs2.exe -tools` has the addon open or a compile of it runs. After a script change alone: `--script-only`.

## 3. Compile
CS2 stays closed (or open) from before the build to after it. Script and look first, then the map:
```
python $R\tools\rcompile.py asset "$A\maps\scripts\mg_tanklab.js" "$A\lighting\postprocessing\mg_tanklab\thermal.vpost" --force --log out\rc_assets.log
```
About 10 s (guess). Then **the test build**: no baked light, with nav (bots need it). About 2 min (guess):
```
python $WD --label "tanklab nav" --expect 120 --heartbeat 30 --stall 300 --max 600 --log out\wd_nav.log --watch out\rc_nav.log -- python $R\tools\rcompile.py map "$A\maps\mg_tanklab.vmap" --preset nav --navcheck --log out\rc_nav.log
```
Enough for all automatic experiments. For the look probes (G2, G3, G4, G7) bake light too; GPU, about 5 min (guess):
```
python $WD --label "tanklab full" --expect 300 --heartbeat 60 --stall 600 --max 1200 --log out\wd_full.log --watch out\rc_full.log -- python $R\tools\rcompile.py map "$A\maps\mg_tanklab.vmap" --preset full --novis --navcheck --log out\rc_full.log
```
`--novis`: the yard is one open box, visibility data would cut nothing and is slow to make.
The map itself has not been through the compiler yet: read the log for errors, not only its last line.
Good: `ok: True`, `0 failed`, a nav area count over 200, and `maps\mg_tanklab.vpk` in the game addon. Look for `DELETED` lines (a prop the compiler threw out):
`Select-String DELETED out\rc_nav.log`. A script change needs only step 2 `--script-only` and its line of step 3, then reload the map.

## 4. Launch: windowed, minimised, no focus taken
```
python tools\lab_session.py --launch
```
Refuses while any CS2 runs. It starts this line with SW_SHOWMINNOACTIVE, waits for the console port (29000) and loads the map:
```
cs2.exe -addon mg_tanklab -tools -steam -retail -gpuraytracing -novid +sv_steamauth_enforce 0 -noassetbrowser -windowed -w 1280 -h 720 +engine_no_focus_sleep 0 -condebug -insecure
map_workshop mg_tanklab mg_tanklab
```
Keep the VConsole2 window closed: CS2 serves one console client, and a minimised CS2 only keeps drawing and loading while a client says it is in
front (`autoport/vconsole.py` does). Bots: the script sets the quota itself (20); by hand `bot_quota 20`.

**`sv_cheats 1` is required.** `bot_stop` and `bot_zombie` carry the cheat flag (reviewers' reading of the game files, not tried); without them the bots walk about and nearly everything is `INVALID`.
- This PC: `lab_session.py` sets it after the load and before every `!auto` / `!e...`, reads it back, and stops with exit 4 if it is not on.
- Dedicated server: whoever runs it adds `sv_cheats 1` himself, **on a private test server with a password only**, and takes it out afterwards. Nothing here sets it there.

## 5. Run and read
```
python tools\lab_session.py --say "!auto quick" --fresh --timeout 1200     # about 8 min; a full !auto about 16 min: --timeout 2400
python tools\read_log.py out\lab_console.log                               # verdict table; --all --exp E2 for every measurement; --json for programs
```
**With nobody there** (dedicated server, or any script around it): load the map and wait for the line `[tl] LABRESULT {json}`; it is the last line of every run, also of a
broken-off one (`"status":"stopped"`). About 16 min, plus up to a minute for the bots. A game client sitting on the server counts as somebody; then use the switch, a normal
convar that needs no cheats, from the console, a cfg or the launch line: `mp_teamname_1 labauto` (or `labauto_quick`; `labmanual` = never by itself). One start per map load.
Dedicated: `sv_hibernate_when_empty 0`, or the script sleeps. A line `!!! THE BOTS DO NOT STAND STILL` = `sv_cheats` is off there (section 4).
Exit codes of `read_log.py` for an `!auto` run follow `decision`: 0 clear, 1 conflict, 2 incomplete or not finished. For one experiment: 0, or 1 with a FAIL.
**About `game\csgo\console.log`** (`-condebug`): in earlier projects script output was missing from it, so `lab_session.py` records over the console port.
`python tools\read_log.py "<CS2>\game\csgo\console.log"` works too when the `[tlt]` lines are there; if they are not, that says nothing about the lab.

| Line | Meaning |
|---|---|
| `[tl] ...` | progress and remarks |
| `[tlr] E2 front200/excl ... -> PASS` | one measurement |
| `[tlt] E2 excl PASS ...` | one row of the verdict table |
| `XFAIL` | failed as expected (`solid` in E2, `nocol` in E3): fine |
| `INVALID` | a control failed or the setup did not come about: **not** a FAIL, run it again |
| `HUMAN` | needs eyes: `OPERATOR.md` |
| `[tl] LABRESULT {...}` | the run is over; the whole answer as one JSON object |

No lab lines at all: search the log for `Uncaught`, `Error` and `mg_tanklab.vjs` (script not compiled, or it threw while loading).

## 6. Take it away
Nothing outside the two addon folders `content\csgo_addons\mg_tanklab` and `game\csgo_addons\mg_tanklab` is touched. Records of every deploy: `out\deploy\`.
