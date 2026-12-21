# Moving walls that don't trap players: the scripted mover fix (CS2)

In CS2, moving brush entities such as `func_tracktrain` catch players and leave them stuck inside the mover. A CS:GO
"hole in the wall" game, where walls slide down a lane and players must fit through the hole or be pushed into a pit, is
broken by this. This page explains the fix and how to apply it to your own map, by hand or with an AI assistant.

Technique and testing: skink52. Code: written with AI assistance (Claude), like the rest of this repository. Free to use for
non-commercial maps (see the repository licence); credit is appreciated.

## Status

- **One-way walls: in-game verified (listen server), 19 Dec 2026,** on `ba_jail_seaside`'s hole-in-the-wall (six walls,
  three speeds), with the older one-path script `ports/ba_jail_seaside/scripts/movingwall.js`. Pushing, both faces, the
  holes and the pit all play as they did in CS:GO.
- **Also played with 50 ms of simulated ping.** Pushes feel a little bouncy but fine. This test mode is in commit
  [`63b8b026`](https://github.com/skink52/cs2mapping/commit/63b8b026) if you want to try it; the released script doesn't
  include it.
- **The generic script, `tools/scriptmover.js` (21 Dec 2026), is simulated only.** It adds reversing, loops, corners,
  every train input and output, several paths in one script, and block damage. It also passes all the Seaside checks
  (`node ports/ba_jail_seaside/test/movingwall_sim.mjs script=tools/scriptmover.js`), but no map runs it in game yet.
  Seaside itself still runs the older script.
- Not yet tested on a dedicated server with real players.

## What doesn't work

- **The mover as it is:** players get stuck in it.
- **A non-solid train with a solid `func_brush` copy parented to it** (`tools/moversolid.py`): still traps players
  (skink52, in game 19 Dec 2026).

## The fix

Nothing about the mover is solid any more. A cs_script moves it and does the collision itself:

1. **The mover becomes a never-solid `func_brush` that is only drawn.** Its name, meshes, outputs and `point_template` stay
   as they were.
2. **The script moves it along its `path_track`s** every tick, the way Source's `func_tracktrain` did (see the next section):
   speeds, inputs, reversing, loops, dead ends, and removal where it used to hit its kill trigger.
3. **Every tick the script checks each player against the mover's box pieces:**
   - a player in front of a moving face is pushed ahead of it at the mover's speed;
   - no player can walk or jump into any face;
   - a player who fits a hole passes through untouched, and inside the hole the edges, the top and the sill all block;
   - a low sill can be stepped onto, stood on and jumped off;
   - a push that would put a player inside the world is never made, so the script can't cause anyone to get stuck either.
     The player is left inside the never-solid mover until it has passed. If the train had a Block Damage (`dmg`) value,
     he also takes it as crush damage and is shoved away, as Source did.
4. **When a mover stops, slows, turns a corner, reverses or is killed,** the script takes the push speed back off the
   players it was carrying, so nobody flies on after a turn.

**Side effect:** the movers no longer stop bullets, grenades or line of sight.

## Will it work for my mover?

The idea applies to **any `func_tracktrain` (or `func_tanktrain`) that players must never get stuck in**: walls, pushers,
sweepers, platforms going back and forth. The script follows Source SDK 2013's train code (`trains.cpp`, `pathtrack.cpp`):

| Supported | Not yet |
|---|---|
| Paths with corners: straight between `path_track`s, open or closed into a loop | Movers that turn with the path (Fixed Orientation off): they keep their angles, and the tool warns |
| One way, back and forth (`OnPass -> !activator Reverse`), loops, dead ends (the train stops at the last `path_track`) | Alternate paths and branches; `EnablePath` / `DisablePath` at run time (a `path_track` disabled at map start ends the path) |
| Inputs: `SetSpeed`, `SetSpeedReal`, `SetSpeedDir`, `SetSpeedDirAccel`, `SetSpeedForwardModifier`, `SetMaxSpeed`, `Stop`, `Resume`, `StartForward`, `StartBackward`, `Toggle`, `Reverse`, `TeleportToPathTrack`, `MoveToPathNode`, `MoveToPathNodeBackward`, `Kill` | Other inputs aimed at a mover: the tool reports them |
| Outputs: `path_track` `OnPass` / `OnTeleport`, train `OnStart` / `OnNextPoint` / `OnArrivedAtDestinationNode` (the script fires them) | Outputs from triggers the train used to touch (other than its kill trigger) |
| `path_track` New Train Speed (No User Control trains), Teleport and Disable Train flags; Change Velocity instant / linear / ease | |
| Several paths and mover groups in one script; movers spawned by a `point_template`, or placed in the map | |
| Meshes that are axis-aligned boxes | Sloped or rotated meshes, which are handled as their bounding box |
| Movement along the ground | **Vertical movement (lifts, crushers): not tested.** A player standing on a mover isn't carried up |

`SetMaxSpeed`, `MoveToPathNode` and `MoveToPathNodeBackward` are in CS:GO's FGD but not in the SDK code, so their behaviour
is assumed: set the max speed; go to that `path_track` at max speed and stop there.

### How it behaves, and where it differs from Source

- **Speeds.** `StartForward`, `StartBackward` and `Toggle` (when stopped) go at **max speed**, not the old speed. `Resume`
  carries on at the speed `Stop` saved. `Reverse` keeps the speed and flips the direction. `SetSpeed` is a fraction of max
  speed, and `SetSpeedReal` is clamped to max. A train with Initial Speed above 0 starts moving at spawn.
- **`OnPass` fires about 0.1 s early.** Source's train reaches a `path_track` when it is 0.1 s of travel away, so a
  `Reverse` there turns the mover about 20 u short of the node at 200 u/s. The script does the same. At a dead end the
  last `path_track`'s `OnPass` fires once more when the train comes to rest, as in Source.
- **The start node.** Its `OnPass` fires at spawn, as in Source, but train inputs it aims at `!activator` are skipped
  there. In Source a `Reverse` on the start node races the train's first move, and what CS:GO made of it isn't settled.
  Skipping it keeps the usual ping-pong working: both end `path_track`s `OnPass -> !activator Reverse`, the train starting
  at one end. If your map relied on that start-node `Reverse` doing something, check it in game.
- **`OnNextPoint`** fires once per `path_track` reached. Source fires it every frame, which nothing relies on.
- **`SetSpeedDirAccel`** ramps at Manual Accel / Decel Speed only when Change Velocity is linear or ease. With
  instantaneous it changes the speed at once. Source's code barely moves the train in that case, which looks like a bug.
- **No kill trigger:** a one-way mover stops at the end of its path, as in Source. The first version of the tool removed
  it there instead. If your map removed movers some other way, wire it as an output (`OnPass -> !activator Kill` works),
  or pass `--kill-at`.
- **Round restart:** template-spawned movers are removed, and movers placed in the map go back to their path's start.

## What you need

- **Windows with CS2 and the CS2 Workshop Tools** (Hammer).
- **Python 3.** The tools use only the standard library, so there's nothing to install.
- **This repository:** [download ZIP](https://github.com/skink52/cs2mapping/archive/refs/heads/main.zip) or
  `git clone https://github.com/skink52/cs2mapping`. You need these files:
  - `tools/scriptmover.py`: converts the map and writes the script's table;
  - `tools/vmapedit.py` and `tools/dmx.py`: the `.vmap` reader and writer it uses;
  - `tools/scriptmover.js`: the script, used as your template;
  - `tools/tests/scriptmover_sim.mjs` (optional): a stand-in engine test, run with Node.js.
    `ports/ba_jail_seaside/test/movingwall_sim.mjs` is the one-way hole-in-the-wall test.

## Your map's names

Nothing depends on the names this map happened to use: the tool reads your map's own names and writes them into the script's
table, so the script works with whatever your walls, paths, templates and kill triggers are called.

- **Find your movers' names** with the repo's map reader:
  `python tools\mapdigest.py <map.vmap> --class func_tracktrain` (and `--class func_tanktrain`). It lists every train with
  its name, origin and path, and changes nothing. `--name <name>` and `--graph` show what fires at a mover.
- **`--movers` takes several patterns at once,** comma-separated, with wildcards, in any case:
  `--movers "hitw_wall*,HoleWall?,crusher_2"`.
- **An unnamed train must be given a name first** (in Hammer), or the script can't find it.
- **Two different movers with the same name** are refused, with both listed: rename one in Hammer, and update the outputs
  that name it. Several copies of the same wall, such as one template spawned many times, are fine.
- **Movers on different paths are fine:** one run converts them all, grouped by path, into one script.
- **The kill point** is found from a trigger that kills the movers by name (a `filter_activator_name` matching them). If your
  map removes them some other way, wire it as an output or pass `--kill-at <units along the path>`; otherwise a one-way
  mover stops at the end of its path.
- **The script inputs the tool makes** are named after what they do: `SetSpeedReal X` on all the movers is `WallSpeed_X`,
  anything else `<Input>[_<value>][_<mover>]`, such as `Reverse_lift_a` or `SetSpeed_0p5`. The dry run lists them.
- **Outputs the tool can't convert** are listed as warnings: inputs aimed at the movers that the script doesn't handle, and
  outputs on the trains that aren't train outputs. Each one is something to wire by hand or add to the script.

## Steps

1. **Close Hammer.** Then **back up your `.vmap`**: copy it somewhere safe. The tool rewrites the map
   ([file-safety.md](../reference/file-safety.md) explains the repo's backup rule).
2. **Copy `tools/scriptmover.js`** into your addon, under any name: `content\csgo_addons\<addon>\scripts\movingwall.js` here.
3. **Do a dry run.** It writes nothing and reports what it found:
   ```
   python tools\scriptmover.py "<addon>\maps\<map>.vmap" "<addon>\maps\<map>.vmap" --movers "movingwall_wall*" --script movingwall_script --cs-script scripts/movingwall.vjs --js "<addon>\scripts\movingwall.js" --dry-run
   ```
   - `--movers`: your movers' names (see "Your map's names" above).
   - `--script`: the name of the `point_script` entity the tool adds.
   - `--cs-script`: the script's path in the addon, with a `.vjs` extension.
   - `--js`: the copy you made in step 2.

   Read the warnings. They cover meshes that aren't boxes, outputs it can't convert, and paths it can't follow.
4. **Run it for real:** the same command without `--dry-run`. It does the following:
   - converts the trains to never-solid `func_brush`es;
   - rewires the train inputs aimed at them (speeds, start, stop, reverse and the rest) and `Kill` outputs to the script;
   - adds `OnEntitySpawned` → `WallSpawned` to the templates;
   - adds the `point_script`;
   - writes the table (piece boxes, paths, `path_track` speeds, flags and outputs, train settings and outputs, kill
     distances, inputs) into your copy of the script between the `@scriptmover` markers.
5. **Build the map.** In Hammer, Build with entities only, or a full build, which compiles the script with it. To compile
   only the script:
   ```
   "<CS2>\game\bin\win64\resourcecompiler.exe" -f -i "<addon>\scripts\movingwall.js"
   ```
6. **Test it in game:**
   - walls move smoothly at every speed;
   - standing in front gets you pushed (into the pit);
   - you can't walk or jump into either face;
   - the holes work, and so does crouching or crouch-jumping through them;
   - nobody ever gets stuck;
   - the map's stop or kill button removes the walls;
   - for a mover that reverses or loops: watch the turns and corners (a pushed player should stop with the mover, not fly on),
     and stand at each end of its path (you're left inside it, or take its block damage, but never stuck);
   - every button, trigger and relay that drives a mover still does what it did.
   - on a map whose round setup sets `mp_solid_teammates 0` (stage C `roundcfg` does on every mg_ map): play once with it
     and once with `mp_solid_teammates 1`. The S2ZE Map Porting Guide reports, with no method, that under 0 a
     `func_movelinear` with block damage kills players and one without stalls, and that players touching a `func_button`
     riding one take collision damage (its fix, func_tracktrain, also catches players here). Untested here.

**If you change the walls in Hammer later**, run step 4 again. On an already-converted map it only refreshes the table.
Never edit the table by hand.

**Settings at the top of the script:**
- `DEBUG = true`: draws each mover's collision boxes every tick and logs node passes and inputs.
- `TELEPORT_OVER`: pushes shorter than this use `Move`, which keeps the client's smoothing. Set it to `0` if pushed players
  rubber-band.
- `CHECK_WORLD`: never push into the world. Leave it on.

## Using an AI assistant

The script and tools were built with AI. If you work with one, give it this repository (or the files above) and a prompt
like this:

> I'm fixing a CS2 map where a moving `func_tracktrain` traps players. Use the scripted mover fix from
> github.com/skink52/cs2mapping: read `docs/porting/scripted-movers.md`, the docstring of `tools/scriptmover.py` and the
> header of `tools/scriptmover.js` first.
> My map is `<path to .vmap>` and Hammer is closed. Find the movers with `tools/mapdigest.py` (my names won't match the
> example map's).
> 1. Back up the map before writing to it.
> 2. Run `scriptmover.py` with `--dry-run` and explain every warning before the real run.
> 3. If my mover needs something the script doesn't support yet (see "Not yet" on that page: branches, turning movers,
>    vertical movement), say so, and extend my copy of `tools/scriptmover.js` instead of forcing it. Look up every cs_script call in Valve's `point_script.d.ts`
>    (the repo copy is `create/test/point_script.d.ts`; `python create/test/api.py <word>` prints a declaration), never
>    from memory.
> 4. Test changes in `tools/tests/scriptmover_sim.mjs` (add a scenario shaped like my map) before I play it.
>    "Simulated" isn't "works in game": tell me what to check in game.

Things the assistant should know:
- **Use the repo's existing tools; don't write new ones for what they already do:**
  - `tools/mapdigest.py` reads the map (entities, names, I/O wiring) without the mesh data;
  - `tools/vmapedit.py` edits it from Python (rename, keys, outputs);
  - `tools/scriptmover.py` converts the movers;
  - `create/test/api.py` and `create/test/tscheck.sh` check a script's calls and types;
  - `tools/tests/scriptmover_sim.mjs` runs the script outside the game (`table=<file.json>` smoke-runs a table the tool wrote);
    `ports/ba_jail_seaside/test/movingwall_sim.mjs script=tools/scriptmover.js` runs the one-way Seaside checks on it;
    `tools/tests/test_scriptmover.py` tests the tool.

  The full list is in `tools/README.md` and `create/README.md`.
- **The table between `// @scriptmover-begin` and `// @scriptmover-end` belongs to the tool.** Change the walls in
  Hammer and rerun the tool.
- **The cs_script API changes between CS2 updates.** Check calls against Valve's current `point_script.d.ts` (the repo
  copy is `create/test/point_script.d.ts`; it may be a CS2 update behind), not against older examples.
- **Hammer must be closed** while the tool edits the map, or Hammer's next save overwrites the change.
- **A listen-server host has no ping**, so what other players see at the faces only shows on a server, or with the
  simulated-ping mode from commit `63b8b026`.
