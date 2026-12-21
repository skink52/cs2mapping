# Moving walls that don't trap players: the scripted mover fix (CS2)

In CS2, moving brush entities such as `func_tracktrain` catch players and leave them stuck inside the mover. A CS:GO
"hole in the wall" game, where walls slide down a lane and players must fit through the hole or be pushed into a pit, is
broken by this. This page explains the fix and how to apply it to your own map, by hand or with an AI assistant.

Technique and testing: skink52. Code: written with AI assistance (Claude), like the rest of this repository. Free to use for
non-commercial maps (see the repository licence); credit is appreciated.

## Status

- **In-game verified (listen server), 19 Dec 2026,** on `ba_jail_seaside`'s hole-in-the-wall (six walls, three speeds).
  Pushing, both faces, the holes and the pit all play as they did in CS:GO.
- **Also played with 50 ms of simulated ping.** Pushes feel a little bouncy but fine. This test mode is in commit
  [`63b8b026`](https://github.com/skink52/cs2mapping/commit/63b8b026) if you want to try it; the released script doesn't
  include it.
- Not yet tested on a dedicated server with real players.

## What doesn't work

- **The mover as it is:** players get stuck in it.
- **A non-solid train with a solid `func_brush` copy parented to it** (`tools/moversolid.py`): still traps players
  (skink52, in game 19 Dec 2026).

## The fix

Nothing about the wall is solid any more. A cs_script moves it and does the collision itself:

1. **The wall becomes a never-solid `func_brush` that is only drawn.** Its name, meshes and `point_template` stay as they
   were.
2. **The script moves the wall** along its path every tick, at the speeds the map sets, and removes it where the train
   used to hit its kill trigger.
3. **Every tick the script checks each player against the wall's box pieces:**
   - a player in front of the wall is pushed ahead of it at the wall's speed;
   - no player can walk or jump into either face;
   - a player who fits the hole passes through untouched, and inside the hole the edges, the top and the sill all block;
   - a low sill can be stepped onto, stood on and jumped off;
   - a push that would put a player inside the world is never made, so the script can't cause anyone to get stuck either.
4. **When the walls are killed** (the map's Stop button), the script takes the wall's push speed back off the players it
   was carrying.

**Side effect:** the walls no longer stop bullets, grenades or line of sight.

## Will it work for my mover?

The idea applies to **any `func_tracktrain` (or `func_tanktrain`) that players must never get stuck in**: walls, pushers
and sweepers. Today's tool and script handle this kind of mover:

| Supported | Not yet (the script needs extending) |
|---|---|
| A straight path: the first `path_track` to the last one in its chain | Paths that turn corners or curve |
| One way: it moves from spawn and is removed at the end or at its kill trigger | Looping, reversing, `StartForward` / `Stop` / `Toggle` inputs (see "Extending it" below) |
| Speed changes by `SetSpeedReal` | Other speed inputs |
| Walls spawned by a `point_template`, or placed in the map | |
| Meshes that are axis-aligned boxes, and walls that never rotate | Sloped or rotated meshes, which are handled as their bounding box |
| Movement along the ground | **Vertical movement (lifts, crushers): not tested yet** |

For anything in the right column, the same method applies, but the script needs the extra behaviour added. That's a good
job for an AI assistant (see the end of this page).

### Extending it: back-and-forth movers

Not built or tested yet. These notes are for whoever extends the script, so they start with the traps rather than finding them
in game.

- **The collision code already works in both directions.** It reads the wall's real velocity (`w.vel`): for which face a
  player hit, for the check that catches a player the wall skipped past in a long tick, and for carrying a player only on the
  face the wall is driving. When the wall reverses, its back face pushes and its front face only blocks. Leave
  `collidePlayer()` alone.
- **Motion (`step()`) is what changes.** Today it adds speed x time and removes the wall at `killAt`. A back-and-forth wall
  needs a position, a direction (+1 / -1) and a state (moving, waiting, stopped). At an end it reverses, waits (the
  `path_track`'s wait time), then reverses, or stops. If it goes past an end in one tick, send the extra distance back the
  other way. Set `w.vel = pathDir * speed * direction`. A wall that is never removed just runs every tick.
- **Take the push speed back off players at every turn.** `uncarry()` only runs when a wall is removed, and it only removes
  forward speed (`along > 0`). Call it at each reversal, using the direction the wall was going. Otherwise a player pushed at
  500 u/s keeps flying forward after the wall turns round.
- **Decide what happens to a player pinned at an end.** A one-way wall has one dead end (the pit). A back-and-forth wall can
  pin a player against the world at both ends. Today the world check skips that push and leaves the player inside the
  non-solid wall until it passes, here on the way back. That is safe, but choose on purpose: pass through (today's),
  stop until he moves, reverse early, or block damage (the train's `dmg` key).
- **`scriptmover.py` needs to know about turning.**
  - Inputs aimed at the wall, such as `Reverse`, `StartForward`, `StartBackward` and `Stop`, are only reported as warnings.
    Turn them into `RunScriptInput` calls.
  - `Toggle` is wired to the drawn func_brush today, where it hides and shows the wall. On a train it started and stopped it,
    so give it to the script instead.
  - Turning points usually come from `path_track` outputs (`OnPass -> !activator Reverse` or `-> <train> Reverse`) and from
    their wait times. The tool doesn't read those, and it would remove the wall at the path end. Read them into the table.
  - The train's own outputs (`OnStart`, `OnNext` and the rest) are never fired by a func_brush. Fire them from the script.
- **Add simulator checks** (`ports/ba_jail_seaside/test/movingwall_sim.mjs`). The arena (lane, fences, pit, door) is written
  into the constants at the top; make it match your map.
  - A player pushed up to a turn keeps none of the wall's speed afterwards.
  - A player pinned at each end is never stuck after the wall leaves.
  - The back face pushes after a reversal.
  - No player gets through the wall on the reversal tick (64 random players at the top speed).
  - `Reverse` in mid-path, and `Stop` then `StartBackward`.
- **In game, watch the turns.** Each player's client predicts its own movement through the non-solid wall, so a sudden
  reversal is where rubber-banding would show. Judge it on a server, or with the simulated-ping mode.

## What you need

- **Windows with CS2 and the CS2 Workshop Tools** (Hammer).
- **Python 3.** The tools use only the standard library, so there's nothing to install.
- **This repository:** [download ZIP](https://github.com/skink52/cs2mapping/archive/refs/heads/main.zip) or
  `git clone https://github.com/skink52/cs2mapping`. You need these files:
  - `tools/scriptmover.py`: converts the map and writes the script's wall table;
  - `tools/vmapedit.py` and `tools/dmx.py`: the `.vmap` reader and writer it uses;
  - `ports/ba_jail_seaside/scripts/movingwall.js`: the script, used as your template;
  - `ports/ba_jail_seaside/test/movingwall_sim.mjs` (optional): a stand-in engine test, run with Node.js.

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
- **Movers on different paths** are refused too: convert each path's movers in their own run, each with its own `--script`
  name and its own copy of the `.js` file.
- **The kill point** is found from a trigger that kills the movers by name (a `filter_activator_name` matching them). If your
  map removes them some other way, pass `--kill-at <units along the path>`; otherwise they're removed at the path's end.
- **Outputs the tool can't convert** are listed as warnings: inputs aimed at the movers that the script doesn't handle, and
  the train's own outputs, which a `func_brush` never fires. Each one is something to wire by hand or add to the script.

## Steps

1. **Close Hammer.** Then **back up your `.vmap`**: copy it somewhere safe. The tool rewrites the map
   ([file-safety.md](../reference/file-safety.md) explains the repo's backup rule).
2. **Copy `movingwall.js`** into your addon: `content\csgo_addons\<addon>\scripts\movingwall.js`.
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
   - rewires `SetSpeedReal` and `Kill` outputs to the script;
   - adds `OnEntitySpawned` → `WallSpawned` to the templates;
   - adds the `point_script`;
   - writes the wall table (piece boxes, path, speeds, kill distance) into your `movingwall.js` between the
     `@scriptmover` markers.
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
   - the map's stop or kill button removes the walls.
   - on a map whose round setup sets `mp_solid_teammates 0` (stage C `roundcfg` does on every mg_ map): play once with it
     and once with `mp_solid_teammates 1`. The S2ZE Map Porting Guide reports, with no method, that under 0 a
     `func_movelinear` with block damage kills players and one without stalls, and that players touching a `func_button`
     riding one take collision damage (its fix, func_tracktrain, also catches players here). Untested here.

**If you change the walls in Hammer later**, run step 4 again. On an already-converted map it only refreshes the table.
Never edit the table by hand.

**Settings at the top of `movingwall.js`:**
- `DEBUG = true`: draws each wall's collision boxes every tick.
- `TELEPORT_OVER`: pushes shorter than this use `Move`, which keeps the client's smoothing. Set it to `0` if pushed players
  rubber-band.
- `CHECK_WORLD`: never push into the world. Leave it on.

## Using an AI assistant

The script and tools were built with AI. If you work with one, give it this repository (or the files above) and a prompt
like this:

> I'm fixing a CS2 map where a moving `func_tracktrain` traps players. Use the scripted mover fix from
> github.com/skink52/cs2mapping: read `docs/porting/scripted-movers.md`, the docstring of `tools/scriptmover.py` and the
> header of `ports/ba_jail_seaside/scripts/movingwall.js` first.
> My map is `<path to .vmap>` and Hammer is closed. Find the movers with `tools/mapdigest.py` (my names won't match the
> example map's).
> 1. Back up the map before writing to it.
> 2. Run `scriptmover.py` with `--dry-run` and explain every warning before the real run.
> 3. If my mover needs something the script doesn't support yet (corners, looping, start/stop inputs, vertical movement),
>    say so, and extend `movingwall.js` instead of forcing it. Look up every cs_script call in Valve's `point_script.d.ts`
>    (the repo copy is `create/test/point_script.d.ts`; `python create/test/api.py <word>` prints a declaration), never
>    from memory.
> 4. Test changes in `ports/ba_jail_seaside/test/movingwall_sim.mjs` (adapt the arena to my map) before I play it.
>    "Simulated" isn't "works in game": tell me what to check in game.

Things the assistant should know:
- **Use the repo's existing tools; don't write new ones for what they already do:**
  - `tools/mapdigest.py` reads the map (entities, names, I/O wiring) without the mesh data;
  - `tools/vmapedit.py` edits it from Python (rename, keys, outputs);
  - `tools/scriptmover.py` converts the movers;
  - `create/test/api.py` and `create/test/tscheck.sh` check a script's calls and types;
  - `create/test/mock_point_script.mjs` and `ports/ba_jail_seaside/test/movingwall_sim.mjs` run a script outside the game.

  The full list is in `tools/README.md` and `create/README.md`.
- **The table between `// @scriptmover-begin` and `// @scriptmover-end` belongs to the tool.** Change the walls in
  Hammer and rerun the tool.
- **The cs_script API changes between CS2 updates.** Check calls against Valve's current `point_script.d.ts` (the repo
  copy is `create/test/point_script.d.ts`; it may be a CS2 update behind), not against older examples.
- **Hammer must be closed** while the tool edits the map, or Hammer's next save overwrites the change.
- **A listen-server host has no ping**, so what other players see at the faces only shows on a server, or with the
  simulated-ping mode from commit `63b8b026`.
