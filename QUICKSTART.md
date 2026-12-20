# Quickstart

Two recipes from a fresh clone to something you can load in CS2: **(a)** port one CS:GO map, **(b)** start your own map with a
script. Both run on a Windows PC with Counter-Strike 2 installed. You can type the commands yourself or paste the prompts at the end
of each recipe into an AI assistant (Claude Code, or any assistant that reads [AGENTS.md](AGENTS.md)) started in the clone's folder.

What the toolkit can do, in plain words: [CAPABILITIES.md](CAPABILITIES.md). How far anything was checked ("simulated", "compiled",
"in-game verified"): [docs/reference/compatibility.md](docs/reference/compatibility.md).

## 0. Set up (both recipes, once)

1. **Python 3.13** from <https://www.python.org/downloads/windows/> (tick "Add python.exe to PATH"), and **Git** from
   <https://git-scm.com/downloads/win>. Clone the repo: `git clone https://github.com/skink52/cs2mapping`.
2. **CS2 Workshop Tools:** Steam > Library > Counter-Strike 2 > right-click > Properties > DLC > tick "Counter-Strike 2 Workshop Tools".
3. In the clone's folder:

   ```
   setup.bat                          a Python environment (.venv) with the packages; "setup.bat all" for everything
   python cs2mapping.py init          finds CS2 through Steam and asks for the work folders; writes cs2mapping.toml
   python cs2mapping.py doctor        what is still missing, each with its download link and the folder it goes in
   ```

   Everything goes on one drive: a second drive is never needed. If the drive is short of space, `init --offload <folder>` puts
   the map backups on another one ([docs/porting/setup.md](docs/porting/setup.md#offloading-to-another-drive-optional)).

   Run doctor again after each install until it says `OK`. For recipe (b) alone, CS2 with its Workshop Tools, Python and (for the
   script checks) Node from <https://nodejs.org/en/download> are enough: doctor's porting problems (BSPSource, CS:GO content) can wait.

Use the environment's Python for the tools (`.venv\Scripts\activate` once per window, or `.venv\Scripts\python.exe`); `cs2mapping.py`
itself needs no packages.

## (a) Port one CS:GO map

You need a CS:GO map's `.bsp`. None is included (this repo holds no map content): use one you have, for example a CS:GO Workshop
map or one from GameBanana. A small `mg_` or `aim_` map is the quickest first try. Check that nobody has ported it yet: the
pipeline does, and stops to tell you.

1. **Finish the porting setup** that doctor lists: BSPSource in `<source1>\bspsrc-windows`, CS:GO's content in `<CS2>\csgo` and its
   `pak01_dir.vpk` in `<source1>`, the PC copy of `tools\` and `autoport\` in the workspace, `tools\addon_template` and
   `import_map_auto.py`. Every one of them is in [docs/porting/setup.md](docs/porting/setup.md) (where each repo file goes, and
   "One-time PC setup"). `python cs2mapping.py doctor` must say `OK: everything required for porting is in place.`
2. **Put the BSP** in `<source1>\bspsrc-windows\mg maps\` (that is where autoport looks for map names).
3. **Close Hammer and CS2**, then run autoport (it asks nothing with `--yes`; `--dry-run` first shows the plan and stops):

   ```
   python <workspace>\autoport\autoport.py <map name> --dry-run
   python <workspace>\autoport\autoport.py <map name> --yes
   ```

   Or double-click `<workspace>\autoport\run_autoport.bat` and paste the name. The live window (`monitor.py`) shows each step.
   It decompiles the map, fixes the VMF, runs Valve's importer, applies every automatic fix ([docs/porting/pipeline.md](docs/porting/pipeline.md)),
   checks the result and builds it. A map with problems is **held** instead of built: the screen says why, and puts a prompt for an AI
   assistant on the clipboard ([autoport/REVIEW.md](autoport/REVIEW.md)).
4. **Load it:** start CS2 Workshop Tools, open the addon, and in the console `map <map name>`. Then look: lighting, materials, skyboxes,
   collisions, map logic. A port is not a finished map: [README.md](README.md) says what always needs a person.
5. Keep a record of the port in `ports/<addon>/README.md` (status, fixes, open issues): [docs/porting/pipeline.md](docs/porting/pipeline.md).

Prompt for an AI assistant:

```text
Work out of cs2mapping, we're porting. Check whether <map name> already has a CS2 port, then port <path to the .bsp> with autoport
and tell me what it held back and why. Say how far each part was checked in the words of docs/reference/compatibility.md.
```

## (b) Start your own map with a script

1. **Make the project** (its own folder under `projects/`, with the licence files and README the repo requires):

   ```
   python cs2mapping.py new-project mg_mygame
   cd projects\mg_mygame
   python run.py check
   ```

   `check` runs the starter script, `src\mg_mygame.js`, through the three checks every script here must pass: its calls against
   Valve's typings, the type check and the mock engine. A button press is counted and said in chat: small enough to read in a minute.
2. **Make the map once in Hammer** (the project's README.md, step 2): create the addon `mg_mygame` in the Workshop Tools, a room with
   spawns, a `point_script` named `mg_mygame_io_script` with cs_script `maps/scripts/mg_mygame.vjs`, and a `func_button` named
   `mg_mygame_button` whose `OnPressed` sends `RunScriptInput` `press` to it. Save it as `maps\mg_mygame.vmap` in the addon.
3. **Put the script in and compile:**

   ```
   python run.py deploy --apply       copies the script into the addon (backs up what it replaces; waits while Hammer has it open)
   python run.py compile              compiles the script
   python run.py build                compiles the map (the fast preset; or Build in Hammer)
   ```
4. **Try it:** in the Workshop Tools console, `map mg_mygame`. The console shows `[mg_mygame] mg_mygame v0.1 ready: button
   mg_mygame_button found`; press the button and chat says so. The checklist is the project's TESTING.md.
5. **Make it yours:** change `src\mg_mygame.js`, look each new call up first (`python create\test\api.py <word>`), and run
   `python run.py check` after every change. Keep NOTES.md current. The rest of the toolkit (generated maps, props, HUDs, sounds,
   weapons): [docs/creation/guide.md](docs/creation/guide.md).

Prompt for an AI assistant:

```text
Work out of cs2mapping. Make a new project with `python cs2mapping.py new-project mg_<name>`, then change its script so that
<the game idea in a few sentences>. Look every cs_script call up with create/test/api.py, run `python run.py check` until it passes,
and tell me what to build in Hammer (entities, names, outputs) as a numbered list.
```

## Where next

- Publish a finished map: [docs/creation/workshop.md](docs/creation/workshop.md#upload) (`tools/release.py`, then the Workshop Manager).
- More prompts: [docs/reference/ai-workflow.md](docs/reference/ai-workflow.md#prompt-cookbook).
- What breaks in CS2 and the fix: [docs/reference/cs2-gotchas.md](docs/reference/cs2-gotchas.md); cs_script patterns:
  [docs/reference/cs_script-notes.md](docs/reference/cs_script-notes.md).
- Every tool and its usage line: [tools/README.md](tools/README.md) (porting), [create/README.md](create/README.md) (creation).
