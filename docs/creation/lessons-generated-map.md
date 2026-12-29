# Ten lessons from overhauling a generated 64-player battle map

AI-generated code and text for skink52, 23 Dec 2026, extended 24 Dec. The map (mg_monsoon) is written by scripts: over 14,000 map nodes, about 8,600 static props and a large cs_script. Many AI sessions worked on it side by side, in the cloud and on one PC.

**How far this was checked.** The figures come from the project's own reports. Unless a lesson says otherwise they are Simulated: measured on the generator, the offline checks or a stand-in script engine. One person played the map in CS2 for the first time on the evening of 23 Dec 2026; what that showed is in [the last part](#what-the-first-game-found-that-no-check-had). The words for levels are those of [compatibility.md](../reference/compatibility.md).

**Order.** By cost: first the lessons with a measured time, then those that nearly went wrong, by how much they would have damaged. Where no cost was recorded, it says so.

## 1. The generator took half an hour, and nobody had asked why

**What happened.** One run of the map generator took 1,929 s and up to 9.9 GB of memory on a cloud machine (with stand-ins for the game's files). 77 % of the generator's own time was one function, the ground height, asked for a few points at a time several hundred thousand times. That function was rewritten to do less per call and to work on whole arrays; writing meshes, placing light probes and several smaller passes were made faster too. The same map then took 249 s and 3.0 GB. Before that, one job on the PC started its map three times and never got a finished file to check, twice because memory was short.

**Notice it early.** Print the time of every stage. Be suspicious when sessions report "checks not run, the PC was busy".

**Prevent it.** Profile the generator before a large round of work, not after. Keep the slow version of a rewritten function as a reference, and compare the two maps element by element: here 120,220 elements were compared and 13 differed, all of them random seeds that change on every run.

## 2. No navigation where the players start

**What happened.** On a sister map the players start in a closed room that had no nav mesh. One compile stage, "Compute Early Occupy Times", then took 1,502 s instead of 1.7 s: 25 minutes more for every full compile (Compiled, one map). Cause and fix: [gotcha](../reference/cs2-gotchas.md#g-f91a17).

**Notice it early.** Compare the stage times in the build log with the last build, not only the total.

**Prevent it.** Put a nav seed in every separate room that holds spawns, and let the generator say so when one is missing. Then look at the bots: from a closed start room they may refuse every goal outside ([gotcha](../reference/cs2-gotchas.md#g-320fc7)).

## 3. The old map was kept inside the new one as "Hammer edits"

**What happened.** The generator keeps what a person changed in Hammer: it hashes each piece of the previous map and keeps the ones that differ from what it wrote. After a speed-up, number arrays were held in a new type; the hash did not know it and fell back to its printed form, which contains a memory address. 3,275 of 10,201 pieces of the previous map read as hand edits and stayed beside the new ones. The time it cost was not recorded.

**Notice it early.** Read the "kept" count after every generation. If nobody opened Hammer, it must be 0.

**Prevent it.** Make a hash fail on a type it does not know; never fall back to `repr()`. Test it by generating a map from its own output: the result must be identical, with nothing kept. That test also found ten light probes whose level changed from one generation to the next.

## 4. Numbers measured under other conditions than the game's

**What happened.** Two forms of one mistake.
- *Balance.* In the simulated 64-player matches no human ever deployed at a captured flag. One side won 29 % and looked weak. On 80 fresh seeds it won 36 % that way, and 48 % with 60 % of the human deploys at the front flag (48 % again over 120 other matches), so nothing was changed. The ranges of 36 and 48 % overlap: how much the set-up explains is not exact. An earlier 12-player table was wrong for a similar reason: all the stand-ins for humans were pilots, crews or riders, so none went for a flag. Settling the 64-player case took 240 more matches.
- *Frame rate.* CS2 started with `-tools` reads its own settings file, `cs2_video_tools.txt`, not the player's `cs2_video.txt`. Its defaults were noted as vsync on and 4x MSAA, so a frame rate taken there is not the player's. No cost was recorded for this one.

**Notice it early.** A result that contradicts the smaller cases needs a look at the set-up before the design. A frame rate that sits at the monitor's refresh rate is probably vsync; MSAA leaves no such sign, so read the settings file.

**Prevent it.** Write the conditions into the report by machine: who deploys where, which settings file, resolution, vsync, MSAA. For a comparison, measure both builds in the same session with the same file, and give both settings files the same content.

## 5. The stand-in engine let players stand inside each other

**What happened.** Players are solid in CS2, but not in the project's stand-in engine, so every test passed. It was noticed on a sister map, in the game. When the stand-in's players were made solid, the first deploy of an ordinary 64-player round put players into each other, and they stayed stuck. The script had picked spawn points from where everybody stood at the start of the tick, so players deployed in the same tick did not see each other, and a side had 16 base points for up to 32 players. The first fix had a fault of its own: it pulled a bot back to the gun a human had just taken from him.

**Notice it early.** Write down what the stand-in does not model. When one map shows a fault in CS2, ask at once whether the others have it.

**Prevent it.** Give the stand-in the property and fail the run when two players overlap. In the script, send everyone who is put on the ground through one function that knows who was already placed in this tick (`create/freespot.js`; the stand-in's property: `create/test/solid_players.mjs`; both Simulated).

## 6. Every branch passed, and the sum did not

**What happened.** Each branch was measured alone and was clean or nearly so. Together, new story scenes had collected the jars and fish traps that four older scenes were built on, and those four were lost; a new howitzer swung through the wall that hides a spawn; new soil lay over the scenes' cloths and brass. The main line itself failed four checks, because its newest part had never had a full run.

**Notice it early.** Count the results that matter by name after every join: "22 of 22 scenes, 10 of 10 village scenes". A count of props does not show it.

**Prevent it.** Join one branch at a time, generate, and run all checks at each step, starting with the main line alone. A pass that takes things others placed needs a list of what it must leave alone. Have someone who wrote none of the branches review the sum.

## 7. Built, and then not on the map

**What happened.** Two quiet ways to lose a model. If one of 22 scene models was missing, the generator left out all scenes and said so in a single log line; those models were not part of the normal "build everything" step. And two branches each had a camouflage net under the same name: the second definition replaced the first without a word, so the new one would never have been built. Both were found before the final build.

**Notice it early.** Count the expected parts in the generator's log ("22 scenes") before looking at anything else, and search it for every wording of "left out": single models said "NOT placed", the scenes said "OFF, models not built". The double name left no line at all: for that, check for repeated names when branches are joined.

**Prevent it.** End the generator with a list of what is missing, and a failing exit code. Refuse two definitions of one model name. Put every model into the one build command.

## 8. Checks that could not fail, and checks that failed by luck

**What happened.** Reviewers took fixes out again and ran the tests: nine tests still passed. In the other direction, seven runs failed on a new build, six of them only because players now started elsewhere and the tests had leaned on one lucky seed; over six other seeds of four of those tests the old build passed 19 of 24 runs and the new one 20 of 24. A mesh simplifier with a picture test of its own still wrote zero-length normals into at least 14 models, and the model check behind it would have stopped the final build.

**Notice it early.** A new test that has never been seen to fail has shown nothing yet. For a test that fails after an unrelated change, run old and new build on several seeds before touching either.

**Prevent it.** For every fix, put the fault back and see the test fail: in the end 34 faults were put back here and all 34 were noticed. Test the cause, not a moment that happens to come at second 12. Check the data a tool writes, not only its picture: when vertices are merged, opposite normals can cancel out, so give those corners the face's own normal (`create/lod_decimate.py` does since 24 Dec 2026).

## 9. Instructions that were true yesterday

**What happened.** The written order of work for the build PC merged the script after the map; git would have refused that, because the map step rewrites a tracked file. Three Python packages and one setting that every test map had used were missing from it. Meanwhile "build from this commit" changed several times within a day, and one commit, already pushed, had to be called back by message because it was broken. And on the day of the final build 15 minutes went on the wrong target: the build script makes one map a call, and the line for the 3D skybox alone leaves the main map as it was.

**Notice it early.** Have someone who did not write the list follow it from a clean checkout, at least as a dry run. After a build, look at the date of every file it should have written.

**Prevent it.** Keep one list, in one file, and replace it instead of adding a correction elsewhere. Name one exact commit, only after the full test pass on that commit, and strike out the old one in the same message. Let the first step test the packages and print the settings.

## 10. Two builds writing one list

**What happened.** The model builder read the list of built models once at its start and wrote the whole list back after each model. Two builds side by side therefore overwrite each other's entries, and a model missing from that list counts as not built. That happened: entries were lost when two model builds ran side by side. The builder was then changed so that two builds can run together. The time it cost was not recorded.

**Notice it early.** After a parallel build, compare the names in the list with the files on disk.

**Prevent it.** Under a lock file, read the list again, change your own entry, write to a temporary file and rename it. Or let each build write its own list and merge them at the end.

## Not a lesson yet: the largest open bet

The map's main saving, about a quarter fewer scene objects in the ten worst views, rests on one assumption: that props of one model without a fade distance are drawn as one object. One earlier compile points that way; nobody has checked it in CS2. If they came out as two objects a model, the saving of that step would drop from 25 to 16 % (Simulated). A small test map at the start would have answered it. Test the assumption that carries the most before building on it. **Checked 29 Dec 2026 in the compiled map: the assumption is wrong.** Probe-lit props stay one object each; only `baketoworld 1` merges them, and its gain in frame rate is not shown yet ([gotchas](../reference/cs2-gotchas.md), row on `baketoworld`).

## What the first game found that no check had

One evening, one player, 23 Dec 2026. All of these had passed every offline check. The repairs are Simulated or rendered offline; they have not been seen in CS2 yet.

| Seen in the game | Why no check caught it | Now in |
|---|---|---|
| Wall plants with their back to the player, off the wall, past its end | the box of a flat model is the same both ways round | [Plants and strips on walls](guide.md#plants-and-strips-on-walls) |
| Machine guns that look into a sandbag | guns were placed on the plan, nobody traced their view | [Fixed guns](guide.md#fixed-guns) |
| Artillery pointing into its own buildings | the generator raised the barrels, the script laid them flat again at the start | [guide, section 4](guide.md#4-the-script) |
| Wall-sized rocks in rice paddies; a step that needs a jump | rules by distance only; the walk test counts a jump as a way | [guide, section 3](guide.md#3-world-layout-conventions) |
| Far rocks brighter than the sky | painted from the sky's picture, which CS2 draws at half brightness | [gotchas, Sky and world](../reference/cs2-gotchas.md#sky-and-world) |
| A white X under the light shafts | no check looks at the edge rows of a card's picture | [gotchas, lighting](../reference/cs2-gotchas.md#lighting-materials-and-rendering) |
| Landing pads that pop | the LOD tool measured distance between surfaces, not the picture | [models, LODs](models.md#lods-that-dont-pop-and-dont-cost-fps) |
| A minimap full of noise | it was judged as a file, not at the size CS2 draws it | [hud, radar](hud.md#radar-minimap) |
| "Unknown command" over the server's own chat words | the test only sent the map's own words | [cs_script notes](../reference/cs_script-notes.md#players-parking-cameras-and-input) |

**What to take from it.** A check finds what somebody thought of. After each game, turn every note into a check that fails on the old map, and look for the same fault in the sister maps on the same day.

## Walls that break: what the work taught

- **Every breakable wall opens something with a name** (a sightline, a flank), carries one tell that no other wall has, and is whole again in the next round.
- **Ask where the tank goes afterwards.** A hole as wide as the hull says nothing about the room behind it. Drive it in the simulation with real keys, then ask for each wall: through, or back out? A straight "back" is not the answer when the hull stands askew behind the gap; try the turns too before calling it a trap.
- **A test shot needs a free start.** Three "walls that do not break" were rockets that started inside a wagon or behind a bank 420 u away. Fire from close by before looking for a fault in the wall.
- **End pieces.** Where the breakable section is the end of a wall there is no stub left to lean the rubble on: give that end a heap that runs out.
