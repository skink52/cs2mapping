# __NAME__

A CS2 map with its own cs_script, started from the cs2mapping starter (`python cs2mapping.py new-project __NAME__`).
Addon folder: `__ADDON__`. Where it stands: [NOTES.md](NOTES.md).

> **AI-generated code.** The scripts and most of the write-ups here were produced with an AI agent. They aren't hand-written code,
> so please don't read them as a showcase of anyone's own programming.

## What is here

| File | What it is |
|---|---|
| `src/__NAME__.js` | The map's script. A button press is counted and said in chat; change it into your game. |
| `run.py` | Every step: `check`, `deploy`, `compile`, `build` (`python run.py --help`). |
| `deploy.txt` | Which files `run.py deploy` copies into the addon. |
| `test/entities.json` | The map's named entities, for the mock engine. Add a line when the script looks up a new name. |
| `NOTES.md` | Where the project stands and what is next: read it first when you come back, keep it current. |
| `TESTING.md` | The in-game checklist. |
| `LICENSE`, `LICENSE-CC-BY-NC-4.0.txt` | Non-commercial licence: code under PolyForm Noncommercial 1.0.0, art and maps under CC BY-NC 4.0. |

## 1. Check the script (no CS2 needed)

```
python run.py check
```

It runs the three checks the repo requires before a script is called finished: every call against Valve's typings
(`create/test/api.py --strict --check`), the type check (`create/test/tscheck.sh`, needs TypeScript) and the mock engine
(`create/test/mock_point_script.mjs`, needs Node). Passing means "simulated": the names exist and the script runs on a stand-in
engine. Only CS2 can say it works. Before writing a new call, look it up: `python ../../create/test/api.py <word>`.

## 2. Make the map (once, in Hammer)

The map file is not in git (no `.vmap` files in this repo); you make it once and keep it in the addon.

1. Start the **CS2 Workshop Tools** (Steam: Counter-Strike 2 > Launch > "Launch CS2 Workshop Tools"; `python cs2mapping.py doctor`
   says how to install them) and **create a new addon** called `__ADDON__`. Hammer opens.
2. **A room:** a floor and four walls with the block tool, a `light_environment` and an `env_sky` (or a ceiling and a light),
   and a few `info_player_terrorist` and `info_player_counterterrorist` spawns on the floor.
3. **The script entity:** a `point_script` with **Name** `__NAME___io_script` and **cs_script** `maps/scripts/__NAME__.vjs`
   (`.vjs`, not `.js`: the compiled name).
4. **The button:** a block tied to a `func_button` with **Name** `__NAME___button`, and one output:
   `OnPressed` > target `__NAME___io_script` > input `RunScriptInput` > parameter `press`.
5. **Save** it as `content\csgo_addons\__ADDON__\maps\__NAME__.vmap`.

Valve's documentation for each tool: <https://developer.valvesoftware.com/wiki/Counter-Strike_2_Workshop_Tools>.
How the script and the map talk: [docs/reference/cs_script-notes.md](../../docs/reference/cs_script-notes.md#wiring-a-script-into-a-map).

## 3. Put the script in the addon and compile it

```
python run.py deploy            (dry run: lists what it would copy)
python run.py deploy --apply    (copies src/__NAME__.js to content\csgo_addons\__ADDON__\maps\scripts\)
python run.py compile           (compiles it to .vjs_c; a few seconds)
```

`deploy` writes only files that changed, backs up what it replaces, and waits while Hammer has the addon open (close Hammer, or
use Hammer's own build, which compiles the script too). Where CS2 is comes from `cs2mapping.toml` (`python cs2mapping.py init`).

## 4. Build the map

In Hammer: **Build** (the map compile also compiles the script). Or from here, with Hammer closed:

```
python run.py build             (the fast preset: no baked lighting; minutes)
python run.py build --preset full
```

A full build can take an hour: run it under the repo's hang watchdog
(`python ../../autoport/watchdog.py --label "build __NAME__" --expect 900 --heartbeat 60 --stall 900 --max 2700 -- python run.py build --preset full`).
Keep CS2 open from before the build to after it, or closed throughout.

## 5. Try it in CS2

In the Workshop Tools console: `map __NAME__`. Then go through [TESTING.md](TESTING.md): the console shows
`[__NAME__] __NAME__ v0.1 ready: button __NAME___button found`, and pressing the button says it in chat.

## Working with an AI assistant

Tell it: "work out of cs2mapping, we're on __NAME__". It reads the repo's `CLAUDE.md` (other assistants: `AGENTS.md`, `GEMINI.md`,
`.cursorrules`, `.github/copilot-instructions.md` point there), runs `python create/context.py __NAME__` for where things stand,
and reads [NOTES.md](NOTES.md). Ready-made prompts: [docs/reference/ai-workflow.md](../../docs/reference/ai-workflow.md#prompt-cookbook).
The rest of the creation toolkit (generated maps, models, HUDs, sounds): [docs/creation/guide.md](../../docs/creation/guide.md).

## Licence

Free for non-commercial use: `LICENSE` (PolyForm Noncommercial 1.0.0: code, scripts, docs) and
`LICENSE-CC-BY-NC-4.0.txt` (art, sounds, maps). Running it on game servers is allowed, donation / VIP
servers included. Valve's tools and files belong to Valve.
