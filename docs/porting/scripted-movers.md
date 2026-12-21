# Moving walls that don't trap players: the scripted mover fix (CS2)

In CS2, moving brush entities such as `func_tracktrain` catch players and leave them stuck inside the mover. A CS:GO
"hole in the wall" game, where walls slide down a lane and players must fit through the hole or be pushed into a pit, is
broken by this. This page explains the fix and how to apply it to your own map, by hand or with an AI assistant.

There are two fixes, for two kinds of mover:

| Your mover | Use | What it does |
|---|---|---|
| Players climb on it, ride it or stand on it (ledges sliding out of a wall, platforms, thick blocks) | **`tools/trainpush.py`** ([below](#movers-players-climb-on-trainpush)) | The train stays a real, solid train. A small script only keeps players out of the way of its leading face |
| Thin walls with holes players must fit through (hole-in-the-wall), or anything else | **`tools/scriptmover.py`** (the rest of this page) | The mover becomes never solid; the script moves it and does all of the collision |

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
- **What a plain solid train does in CS2 (in-game verified, 21 Dec 2026,** test map from `tools/tests/make_trainface_test.py`):
  it catches a player only on the face it is moving towards, and lets go once it stops or moves away. Its trailing face
  and its sides block normally, and players can stand on it. So a mover that players must climb on could stay a real solid
  train with only its leading face scripted. A solid core set 16 u back from a non-solid drawn face still catches you once
  the core reaches you, so an inset alone fixes nothing.
- **Leading face scripted, the rest solid: in-game verified on the test map (listen server), 21 Dec 2026.**
  The prototype of `tools/trainpush.js` leaves the trains as real solid trains and only moves a player who is about to be hit
  just ahead of the leading face, at the train's speed. Players are pushed instead of caught, and stand, walk and jump on
  the trains normally. No gap is needed: with a 16 u non-solid buffer players could stand inside it while the train was
  stopped. That prototype had its trains typed in by hand; it is now the tool `tools/trainpush.py` (22 Dec 2026, see
  [Movers players climb on](#movers-players-climb-on-trainpush)), with a check for walls behind a pushed player. The tool's
  version is simulated and unit tested, and its test map is compiled; not yet seen in game. Trains are also reset at round start: an
  `OnMapSpawn` input that starts one only lasts the warmup.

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

## Setting it up by hand, step by step

This is the whole job without an AI assistant. It takes about half an hour the first time. You run two Python commands; every
other step is in Hammer or Windows Explorer. The examples use a map called `my_map` in an addon called `my_addon`, with
trains named `wall_1`, `wall_2` and so on: put your own names in their place.

### 1. Install what you need (once)

1. **Python 3:** download it from [python.org](https://www.python.org/downloads/). In the installer, tick **Add
   python.exe to PATH**. To check it worked, open a Command Prompt (Start menu, type `cmd`) and type `python --version`.
   It should print a version number, 3.8 or later.
2. **This repository:** [download the ZIP](https://github.com/skink52/cs2mapping/archive/refs/heads/main.zip) and extract
   it somewhere short, such as `C:\cs2mapping`. The folder you want is the one with `tools` and `docs` inside it.
3. **Node.js** is only for the optional tests, so you can skip it.

### 2. Get the map ready in Hammer

Open your map in Hammer and check each train you want fixed (Entity Report, or Object Properties on the train):

- **It has a name** (Name / `targetname`). Unnamed trains can't be converted, so give each one a name. Several trains can
  share a pattern, such as `wall_1`, `wall_2`, which you then match with `wall_*`.
- **Its First Stop Target** is the first `path_track` of its path, and the `path_track`s are chained by their Next Stop
  Target. A chain that comes back to its first `path_track` is a loop.
- **Fixed Orientation is ticked** (spawnflag 16) if the path turns corners. The script never turns a mover, so a train
  that used to turn with its path will keep facing one way.
- **For a train that goes back and forth:** on the path_track at each end, add the output `OnPass` → `!activator` →
  `Reverse`. Start the train at one end (its First Stop Target). Leave its other `path_track`s without `Reverse`.
- **Its brushes are boxes,** without slopes or rotations, because the script collides each mesh as its bounding box. A wall
  with a hole is fine as several boxes around the hole.

Then **save, and close Hammer.** The tool edits the `.vmap` file, and if Hammer is still open its next save undoes the
changes.

### 3. Back up the map

In Explorer, go to your addon's content folder:
`...\steamapps\common\Counter-Strike Global Offensive\content\csgo_addons\my_addon\maps\`.
Copy `my_map.vmap` to a safe place, such as a `backup` folder next to it, and name the copy something like
`my_map_before_scriptmover.vmap`. If anything goes wrong, copy it back.

### 4. Put the script in your addon

Copy `tools\scriptmover.js` from the repository into `content\csgo_addons\my_addon\scripts\`. Create the `scripts` folder
if it doesn't exist. You can rename the copy: this page calls it `movers.js`. Don't use
`ports\ba_jail_seaside\scripts\movingwall.js`; that's the older one-path script and the tool refuses it.

### 5. Open a Command Prompt in the repository

```
cd /d C:\cs2mapping
```

In the commands below, put your own path in place of `<addon>`: the full path of your addon's content folder, in quotes,
for example `"C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive\content\csgo_addons\my_addon"`.

### 6. List your trains

```
python tools\mapdigest.py "<addon>\maps\my_map.vmap" --class func_tracktrain --pretty
```

This only reads the map. It lists every train with its name, position and path. Run it again with `--class func_tanktrain`
if your map has tank trains, and `--name wall_1 --graph` shows everything that sends an output to `wall_1`.

### 7. Dry run

```
python tools\scriptmover.py "<addon>\maps\my_map.vmap" "<addon>\maps\my_map.vmap" --movers "wall_*" --script movers_script --cs-script scripts/movers.vjs --js "<addon>\scripts\movers.js" --dry-run
```

- `--movers`: your train names. Use wildcards, and separate several patterns with commas (`"wall_*,pusher_a"`).
- `--script`: a name for the `point_script` entity the tool adds. Any unused name is fine.
- `--cs-script`: the script's path inside the addon. It's your copy from step 4 with `.vjs` in place of `.js`.
- `--js`: the full path of that copy.

`--dry-run` writes nothing. Read what it prints:

| Line | What it means |
|---|---|
| `path X: N path_tracks, a loop` | the path it found for a group of movers |
| `kill trigger K at D along the path` | the movers will be removed D units along their path, where they used to touch trigger K |
| `no kill trigger filters on these movers: they stop at the end of the path` | normal for back-and-forth and looping trains; for one-way walls, check that something removes them (an `OnPass` → `!activator` → `Kill` on the last `path_track` works) |
| `N inputs converted (Reverse_wall_1, WallSpeed_400, ...)` | the script inputs your buttons and relays will send instead; you'll see these names in Hammer afterwards |
| `WARNING ... mesh that is not a box` | that mesh collides as its bounding box: fine for a plain block, wrong for a ramp |
| `WARNING ... not Fixed Orientation and its path turns` | tick Fixed Orientation in Hammer, or accept that the mover won't turn |
| `WARNING ... is not handled by the script` | an output aimed at a mover that the script can't run; you'll need to wire it another way |
| `WARNING ... starts disabled` / `alternate path` | the path stops at a disabled `path_track`, and branches aren't followed |
| `WARNING ... goes up or down` | vertical movement isn't tested; players standing on the mover won't ride it up |

An error (no `scriptmover:` lines, and a message telling you what's wrong) means nothing was changed. Fix what it says,
such as two different trains with the same name, then run the dry run again.

### 8. Run it for real

Run the same command without `--dry-run`. It saves the map and writes the table into `movers.js`. It prints
`saved ... bytes` and `table -> ...` when it's done. What it changed:

- each train is now a never-solid `func_brush` with the same name and brushes (its train settings are kept in a
  `scriptmover_train` key, so you can rerun the tool later);
- outputs that sent train inputs (`Reverse`, `StartForward`, `SetSpeed`...) to a mover now send
  `RunScriptInput <name>` to the `point_script`;
- `Kill` outputs also tell the script, and `point_template`s that spawn movers tell the script when they do;
- a `point_script` named as `--script` is added near the first `path_track`.

### 9. Build and test

1. Open the map in Hammer. You'll see the movers as `func_brush`es and the new `point_script`. The `path_track`s keep their
   outputs, because the script reads them from the table.
2. Build: **entities only** is enough, and a full build works too. The script compiles with the map. To compile only the
   script after editing it:
   ```
   "<CS2>\game\bin\win64\resourcecompiler.exe" -f -i "<addon>\scripts\movers.js"
   ```
3. Play it, and check:
   - movers move smoothly at every speed and follow their paths, turns and corners included;
   - standing in front of a moving face gets you pushed, and when the mover stops or turns you stop with it, not fly on;
   - you can't walk or jump into any face, from either side;
   - holes work, and so does crouching or crouch-jumping through them;
   - standing at each end of a back-and-forth path: you're left inside the mover (or take its block damage) but are never
     stuck;
   - every button, trigger and relay that drives a mover still does what it did;
   - the map's stop or kill button removes the movers;
   - after a round restart, movers placed in the map start again from the beginning of their path;
   - on a map whose round setup sets `mp_solid_teammates 0` (stage C `roundcfg` does on every mg_ map): play once with it
     and once with `mp_solid_teammates 1`. The S2ZE Map Porting Guide reports, with no method, that under 0 a
     `func_movelinear` with block damage kills players and one without stalls, and that players touching a `func_button`
     riding one take collision damage (its fix, func_tracktrain, also catches players here). Untested here.
4. To see what the script is doing, set `const DEBUG = true;` near the top of `movers.js` and compile it. The collision
   boxes are drawn every tick, and the console shows `[scriptmover]` lines for node passes, inputs and skipped pushes.
   Set it back to `false` before you release the map.

### 10. Changing the map later

- **Moving a `path_track`, changing a mover's brushes, or adding or editing `path_track` outputs:** close Hammer and run
  step 8's command again. On a converted map it refreshes the table and leaves the wiring alone.
- **A new button or relay aimed at a mover:** wire it to the mover in Hammer as you would for a train (for example
  `OnPressed` → `wall_1` → `Reverse`), close Hammer, and run step 8 again. The rerun converts outputs that are new since
  the last run.
- **Never edit the table** between `// @scriptmover-begin` and `// @scriptmover-end` by hand; rerun the tool instead.
- **To undo everything,** copy your backup `.vmap` back and delete `movers.js`.

**Settings at the top of the script:**
- `DEBUG = true`: draws each mover's collision boxes every tick and logs node passes and inputs.
- `TELEPORT_OVER`: pushes shorter than this use `Move`, which keeps the client's smoothing. Set it to `0` if pushed players
  rubber-band.
- `CHECK_WORLD`: never push into the world. Leave it on.
- `PASS_LOOKAHEAD`: how early a `path_track`'s `OnPass` fires (0.1 s of travel, as in Source). Set it to `0` to make a
  mover turn exactly at its end `path_track`.

### If something's wrong

| Problem | Likely cause |
|---|---|
| `python` isn't recognised | Python wasn't added to PATH: rerun its installer, choose Modify, and tick it |
| `no func_tracktrain (or converted mover) matches` | `--movers` doesn't match the names; check them with step 6 (names are case-insensitive) |
| `two different movers are both named` | rename one in Hammer, and update the outputs that name it |
| `takes the older one-path table` | `--js` points at `movingwall.js`; copy `tools\scriptmover.js` instead (step 4) |
| movers don't move in game | the `point_script` isn't there or its `cs_script` path is wrong; check the console for errors, and that `scripts\movers.js` compiled |
| a mover goes the wrong way at the start, or stops at once | a `Reverse` on the path_track it starts at (see "The start node" above), or Initial Speed 0 |
| a button does nothing | its output wasn't converted: run step 8 again, and look for its line in the output |
| the changes vanished | Hammer was open during the run and saved over them: close it and run step 8 again |

## Without Python: filling in the script by hand

The script can't look at the map: cs_script can find an entity by name and read its position, but not a brush's shape, a
`path_track`'s keys or anyone's outputs. So everything it needs is in the table at the top of the script, and the tool's job
is to write that table and do the Hammer changes. For a simple mover you can do both yourself.

**Good for:** one or two solid blocks, without holes, on a short path. **Use the tool for:** walls with holes, several
movers, or a map you'll keep editing. Every box is six numbers read off in Hammer, and a typo lets players walk through part
of the mover with nothing to warn you.

The example: a block `pusher`, 16 u thick, 128 u wide and 96 u tall, going back and forth between `path_track`s `push_a`
and `push_b` 512 u apart at 150 u/s, with a button that stops it and another that starts it again.

### In Hammer

1. **Put the mover's origin at the bottom centre of its brush.** The origin is the point the script moves along the path,
   and each box is measured from it, so a centred origin keeps the numbers simple. If the entity has to keep an origin
   somewhere else, measure from there instead.
2. **Place the `path_track`s where the origin should travel:** `push_a` where it starts, `push_b` at the other end. Their
   names matter; their Next Stop Target and outputs don't, because the script reads those from the table.
3. **Make the mover a `func_brush`:** keep its name (`pusher`), set **Solidity** to **Never Solid**, and set each of its
   meshes' **Physics Type** to **None**. If it was a `func_tracktrain`, change its class to `func_brush`.
4. **Add a `point_script`:** name it, for example, `movers_script`, and set its cs_script to `scripts/movers.vjs`.
5. **Wire the buttons to the script, not the mover:** `OnPressed` → `movers_script` → `RunScriptInput` with parameter
   `Stop_pusher`, and the same with `Resume_pusher` for the other button. The parameter must match an input name in the
   table (step 2 of "In the script" below).
6. A mover spawned by a `point_template` also needs `OnEntitySpawned` → `movers_script` → `RunScriptInput` → `WallSpawned`
   on its template.

### In the script

1. Copy `tools/scriptmover.js` to `<addon>\scripts\movers.js`.
2. Replace the line between `// @scriptmover-begin` and `// @scriptmover-end` with your table. For the example:

```js
// @scriptmover-begin
const MOVER = {
  "version": 2,
  "groups": [
    {
      "names": ["pusher"],
      "templated": [],
      "nodes": [
        {"name": "push_a", "pos": [0, 0, 0], "speed": 0,
         "out": {"OnPass": [{"target": "!activator", "cmd": "Reverse", "value": "", "delay": 0, "times": -1}]}},
        {"name": "push_b", "pos": [512, 0, 0], "speed": 0,
         "out": {"OnPass": [{"target": "!activator", "cmd": "Reverse", "value": "", "delay": 0, "times": -1}]}}
      ],
      "loop": false,
      "height": 0,
      "killAt": null,
      "tableLength": 512,
      "pieces": {
        "pusher": [{"mins": [-8, -64, 0], "maxs": [8, 64, 96]}]
      },
      "train": {
        "pusher": {"speed": 150, "maxSpeed": 150, "spawnflags": 16, "velocityType": 0, "accel": 0, "decel": 0, "dmg": 0, "out": {}}
      }
    }
  ],
  "inputs": {
    "Stop_pusher": [{"target": "pusher", "cmd": "Stop", "value": ""}],
    "Resume_pusher": [{"target": "pusher", "cmd": "Resume", "value": ""}]
  }
};
// @scriptmover-end
```

3. Build the map (entities only is enough) and test it as in step 9 of the walkthrough above.

The simulator runs this example table cleanly: `node tools/tests/scriptmover_sim.mjs table=<file.json>` takes the table
saved as a `.json` file. Run that after you write your own table, too: it catches a missing field or a typo in a name before
you load the map.

### What each field means

| Field | What to put |
|---|---|
| `groups` | one entry per path; several movers can share a path |
| `names` | the movers' names, as in Hammer |
| `templated` | the names that a `point_template` spawns (removed at a round restart); `[]` for movers placed in the map |
| `nodes` | the `path_track`s in path order. `name` must match Hammer. `pos` is only used if the script can't find the entity (it reads the real position), so copy the origin from Hammer. `speed`: New Train Speed (0 = none). Optional `teleport` / `disableTrain`: `true` for those flags |
| `nodes[].out` | the `path_track`'s outputs. A train input aimed at the mover is `{"target": "!activator", "cmd": "Reverse", ...}`; any other output is `{"target": "relay_1", "input": "Trigger", ...}`. Both take `value` (the parameter), `delay` (seconds) and `times` (-1 = every time) |
| `loop` | `true` if the last `path_track` leads back to the first |
| `height` | the train's Height Above Track (added to each `path_track`'s position); 0 if the origin rides the `path_track`s exactly |
| `killAt` | units along the path where the mover is removed (one-way walls); `null` = never |
| `tableLength` | the path's length in units; only used to rescale `killAt` if you move `path_track`s later |
| `pieces` | for each name, its collision boxes: `mins` and `maxs` are the box's lowest and highest corner, measured from the entity's origin (x, y, z). One box per mesh; a wall with a hole is the boxes around the hole |
| `train` | for each name: `speed` (Initial Speed; above 0 moves at spawn), `maxSpeed`, `spawnflags` (16 = Fixed Orientation, 2 = No User Control, which makes `path_track` speeds apply), `velocityType` (0 instant, 1 linear, 2 ease), `accel` / `decel` (Manual Accel / Decel Speed), `dmg` (block damage), `out` (`OnStart`, `OnNextPoint`, `OnArrivedAtDestinationNode`, written like `nodes[].out`) |
| `inputs` | each `RunScriptInput` name your map sends, and what it does: `target` (a mover name, wildcards with a trailing `*`, or `*` for all of them), `cmd` (any input in the supported list, or `Kill`) and `value` (its parameter, e.g. `0.5` for `SetSpeed`, a `path_track` name for `TeleportToPathTrack`). `WallSpawned` and `KillWalls` are built in and need no entry |

If you later run the Python tool on a map you set up by hand, it converts only trains: hand-made `func_brush` movers aren't
recognised, so keep doing those by hand, or start again from your backup with the tool.

## Movers players climb on: trainpush

For trains players stand on, ride or climb. The train stays exactly as you built it: a solid `func_tracktrain` (or
`func_tanktrain`) that the engine moves, with every input, output, path and speed working natively. The tool only adds a
script that keeps players out of the way of the face the train is moving towards.

**Why that's enough:** in CS2 a solid train catches a player only on the face it's moving towards, and lets go once it moves
away. Its trailing face and its sides block normally, and players stand on it fine (in game, 21 Dec 2026). So every tick the
script finds each train's leading face from how it moved, and moves any player about to be hit to just ahead of it, at the
train's speed.

**Status:** the approach is in-game verified on a test map (listen server, 21 Dec 2026). The tool, the template and its wall
check are unit tested (`tools/tests/test_trainpush.py`) and simulated (`tools/tests/trainpush_sim.mjs`); the test map built
with the tool is compiled, not yet played.

**Limits:**
- **Movement along the axes.** The script pushes along the train's main axis. A path with diagonal segments works only
  roughly, and the tool warns about it.
- **A train that turns with its path** (Fixed Orientation off) is measured unturned; the tool warns.
- **Pinned against a wall:** if a wall or another train is in the way, the player isn't pushed, and the train then catches
  him as a plain train would, until it stops or turns back. Give the train Block Damage if that should hurt.
- **Thin walls with holes:** use `scriptmover.py`. A solid train can't let a player through a hole while it pushes him.
- **Lifts** (vertical movement) are untested; the tool warns.

**Setting it up** (same tools, folders and backups as the walkthrough above):

1. Close Hammer and back up the `.vmap`.
2. Copy `tools\trainpush.js` into the addon as `scripts\trainpush.js` (any name works).
3. Dry run:
   ```
   python tools\trainpush.py "<addon>\maps\my_map.vmap" "<addon>\maps\my_map.vmap" --movers "ledge*,platform_?" --script trainpush_script --cs-script scripts/trainpush.vjs --js "<addon>\scripts\trainpush.js" --dry-run
   ```
   It lists the trains it found and their boxes, and warns about the limits above. Two different trains with the same name
   are refused; copies of one template are fine (with Preserve Entity Names, so the copies keep the name).
4. Run it without `--dry-run`. It adds a `point_script` and writes the trains' boxes into your `trainpush.js`. The trains
   themselves aren't changed.
5. Build the map. If the script doesn't land next to the map, compile it on its own:
   `resourcecompiler.exe -f -i "<addon>\scripts\trainpush.js"` (from `game\bin\win64`).
6. Test in game: stand in front of each moving face (you should be pushed, never caught); ride and climb the trains; stand
   against a wall in a train's way (you're caught, as by a plain train, never pushed through it).

After changing the trains in Hammer, close it and run step 4 again: it refreshes the table. `DEBUG = true` at the top of the
script shows each push on screen and logs skipped ones.

**Test map:** `python tools\tests\make_trainface_test.py <Valve addon_template map> <out.vmap> --js <addon>\scripts\trainpush.js`
builds the map these results came from: a solid wall, a platform, three ledges sliding out of a wall and a start button.
Leave out `--js` for the same map with no script.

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
