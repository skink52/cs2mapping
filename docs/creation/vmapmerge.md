# vmapmerge: keep Hammer edits when a generator writes a new map

A generated map gets edited by hand. skink52 opens the map a generator wrote, moves props, retunes an entity, adds a few meshes and
saves it. Then the generator runs again and writes a new map. `tools/vmapmerge.py` merges the two at the level of map nodes:

- what skink52 changed in Hammer and the generator did not touch stays as skink52 left it;
- what the generator changed and skink52 did not touch comes from the new output;
- anything both changed, in different ways, is a **conflict**. Nothing is written until a conflict is settled.

Each generator project used to carry its own heuristic for this. `create/vmapgen.py` `EditKeeper` matches objects by class, model and
origin within 0.75 u and 1 degree, or meshes by bbox and vertex count. `projects/trenchwarfare-cs2/tools/user_edits.py` matches within
2 u and stops (exit 3) on edits it cannot replay: reshaped geometry, vertex paint, brush entities, I/O. A node-level merge covers all of
these, because it compares whole nodes and does not care what changed inside one.

**How far it is checked: Unit tested (synthetic vmaps, 19 Dec 2026); a merged map has not been opened in Hammer or compiled.** GUID
stability across Hammer saves is reported by Hammer5Tools, not checked on our maps. A comment in its `VmapMerger.cs` says this was
"verified against Hammer-saved maps", but it publishes neither those maps nor a method. Its own unit tests (`VmapMergerTests.cs`, read
19 Dec 2026) build synthetic maps and never re-save one in Hammer. Treat it as a report without a published method. See
[Checking it on a real map](#checking-it-on-a-real-map).

## Usage

```
python tools/vmapmerge.py <base.vmap | -> <ours.vmap> <theirs.vmap> -o <out.vmap> [--prefer ours|theirs] [--report out.json] [--dry-run] [--force]
```

| Argument | Meaning |
|---|---|
| `base` | The map the generator last wrote or deployed, which is what skink52 opened in Hammer. `-` means there is no base, and the tool does a 2-way union. |
| `ours` | skink52's Hammer save of that map. |
| `theirs` | The generator's new output. |
| `-o` | The merged map. It can never be one of the three inputs. An existing file needs `--force`, so back it up first ([file-safety.md](../reference/file-safety.md)). The write is atomic (`vmapedit.Map.save`). |
| `--prefer` | Settles every conflict for one side. Without it, a conflict means exit 3 and nothing is written. |
| `--report` | Writes the JSON report. `--dry-run` prints the report and writes no map. |

Exit codes: 0 means merged, or a dry run with no conflict left. 3 means conflicts remain and nothing was written. 2 means bad arguments or an unreadable map.
Binary DMX and keyvalues2 text vmaps are both read (`vmapedit.Map`); the output is binary DMX.

Start with a dry run and read the report. If it lists a conflict, either settle it in Hammer and merge again, or choose a side with `--prefer`.

### Which file is which in a generator project

| Project | base | ours | theirs |
|---|---|---|---|
| A `create/vmapgen.py` generator | the previous delivered output (`gen_N.vmap`, what `EditKeeper` takes as `prev`) | the addon's `maps/<map>.vmap` as skink52 saved it | the generator run on a clean start, not on skink52's save |
| mg_trenchwarfare chain | `out/step9/deployed_map.vmap` (the map the last deploy wrote) | the addon's `maps/mg_trenchwarfare.vmap` | the chain's new output before stage 9 (`user_edits.py apply`) |
| Any map, after a Save As | the original | the Save As copy (new GUIDs: re-paired by digest, see below) | the other copy |

Keep every delivered output, because it is the next run's base. Without a base the merge is a 2-way union. Every difference between the
two maps is then a conflict, because the tool cannot tell which side made the change.

## How it works

The approach is reimplemented in our own code from `VmapMerger.cs` in [dertwist/Hammer5Tools](https://github.com/dertwist/Hammer5Tools)
(MIT, read 19 Dec 2026). It shares that file's block keys, its digest exclusions (element GUIDs and `children`), 3-way table,
re-pairing, membership rebuild and nodeID renumbering, and runs on this repo's DMX codec (`tools/dmx.py`, through `tools/vmapedit.py`).
Leaving `randomSeed` and `nodeID` out of the digest, visibility and selection pruning, parent moves taken from theirs, the nodeID
collision report and the stale-element handling are ours.

- **Blocks.** A block is one node of the `CMapWorld` tree: any element in a `children` array (`CMapEntity`, `CMapMesh`, `CMapGroup`,
  `CMapSmartProp`, `CMapPath`, `CMapPrefab`, `CMapInstance` and the rest). It includes every element the node owns, such as
  `entity_properties`, `meshData`, `transformPin` and `connectionsData`. The world is a block too, so worldspawn keys merge.
- **Key.** The block's key is the node element's GUID, which Hammer keeps across saves (reported by Hammer5Tools). The world is keyed by its role.
- **Digest.** The digest is a SHA-256 over the class, the name and every attribute (sorted by name), recursing into owned
  sub-elements. A reference to another tree node counts as that node's class and nodeID. Four things are left out:
  - every element GUID, because sub-element GUIDs change on every save;
  - the `children` array, because membership is merged separately and a new child does not change its group;
  - `randomSeed`;
  - `nodeID`, an editor id that this tool renumbers on a collision. Counted, it would make a renumbered node look edited in the next
    merge and turn the generator's next change to it into a conflict. Hammer5Tools counts it.
- **Re-pairing.** This runs when a side shares no GUID with the map it is compared against, after a Save As or when a generator writes
  fresh GUIDs on every run. Nodes are paired one-to-one first by identical digest, then by class + entity classname + nodeID. The class is
  part of that key because Hammer reuses nodeIDs across node types. A digest or ident that is not unique on both sides pairs nothing;
  those nodes are listed under `ambiguous`. An unpaired node counts as deleted on one side and added on the other, so ours' copy is kept.
- **Rules per block.** In the table, o, t and b are the ours, theirs and base digests, and a missing value means deleted.

  | Case | Result |
  |---|---|
  | o = t | `unchanged`, or `both_same` when it differs from base |
  | t = b | `kept_ours` |
  | o = b | `taken_theirs`, whether added, changed or removed |
  | otherwise | a conflict: changed differently on both sides, or deleted on one and changed on the other |
  | no base | a block on one side only is kept; one on both sides with different digests is a conflict |

- **Output.** The merge starts from ours: ours' blocks stay in place and theirs' are copied in, along with the elements they own.
  - A node goes under ours' parent. It goes under theirs' parent when only theirs moved it (listed as `reparented`) or when only theirs has the node.
  - Within a parent, children keep ours' order, and theirs' additions follow.
  - A node whose parent is gone moves to the world root and is listed under `orphans`. This happens, for example, when ours deleted a group that theirs added a child to.
  - nodeID collisions are renumbered to max+1 (`renumbered`), and the node from ours keeps its number.
- **Cleanup.** `CVisibilityMgr` `nodes` / `hiddenFlags` lose the entries of removed nodes, and the two arrays stay parallel. Theirs'
  entries come in with its new nodes. Any other reference to a removed node is dropped (`stale_refs_dropped`); one example is a
  `rootSelectionSet` `selectedObjects`. Elements nothing reaches any more are pruned (`vmapedit.Map.prune`), which also drops elements
  that were already unreachable in ours. The prefix block (asset references, thumbnail) is ours'.

### The report

`counts` holds `unchanged`, `kept_ours`, `taken_theirs`, `both_same`, `conflicts`, `orphans` and `renumbered`. The lists are:

- `conflicts[]`: key, label, kind, and the side it was `resolved` for;
- `orphans[]`: label and lost parent;
- `renumbered[]`: label, from, to;
- `reparented[]`, `taken_theirs[]` (added / changed / removed) and `deleted[]` (ours' nodes that are not in the output);
- `repaired[]` (re-pairing runs), `ambiguous[]` and `duplicate_guids[]`.

The `level` field is `Unit tested`.

## Limits

- **Child order is not merged.** Ours' order wins, and theirs' new children are appended. The order inside a group rarely matters to the
  game, but Hammer's outliner shows it.
- **A block is a whole node.** Changes inside one node do not merge with each other. If ours changes one key of an entity and theirs
  changes another key of the same entity, that is a conflict, even though the two edits would fit together. The same is true of a mesh:
  any vertex, paint or UV change makes the whole mesh differ. Settle the conflict with `--prefer` or in Hammer.
- **The digest compares exact values.** A float that drifts by 0.001 counts as a change, and `referenceID` is part of the digest. A generator
  that writes different values from run to run makes every node it writes look changed: keep generators deterministic.
- **A nodeID change alone is not seen.** `nodeID` is left out of the digest, so a node whose only difference is its nodeID counts as unchanged
  and keeps ours' number (collisions are still renumbered).
- **Re-pairing needs something to go on.** Two identical nodes with the same nodeID cannot be told apart. Both pairings are reported as
  ambiguous and ours' copy is kept.
- **Parent loops** that come from combining the two sides' moves (A under B in ours, B under A in theirs) send the node to the world root, listed as an orphan.
- **The prefix block's asset references** are ours'. Assets that only theirs uses are missing from the list until Hammer saves the map again.
  Whether the compiler needs that list has not been checked.
- **Nothing here has met Hammer.** No merged map has been opened in Hammer, compiled or played. Treat the output like any tool-written map:
  back up, open it in Hammer, look, then compile.

## Checking it on a real map

To check the tool on a real map (not done yet):

1. Take a map the generator wrote.
2. Save it once in Hammer without changes, run `--dry-run` with the generator's file as base and theirs, and with the Hammer save as ours.
   - If `repaired` is empty, the GUIDs survived the save.
   - If `kept_ours` is zero, the save changed nothing else that the digest sees.
3. Then make one edit in Hammer, merge, open the result in Hammer and compile it.
   That would raise the level to Hammer verified, then Compiled.

A self-merge of an existing binary vmap (the same file as base, ours and theirs) shows that the reader copes with a map at that scale:

- cs16_dust2 (6.8 MB): 311 blocks, all unchanged, about 6 s.
- mg_trenchwarfare (116 MB): 8,531 blocks, all unchanged, no duplicate GUID, between 1 and 2 minutes.

Both runs were read-only and wrote no map.

## Optional: a local-only git merge driver

Maps are never in this repo's git. For a private, local-only repository of maps, you can add a merge driver, for example a folder you
version for yourself. In that repository's `.git/config`:

```
[merge "vmap"]
	name = Hammer vmap block merge (vmapmerge.py)
	driver = python C:/source1/cs2port/tools/vmapmerge.py %O %A %B -o %A.merged --report %A.merge.json && mv %A.merged %A
```

and in its `.gitattributes`:

```
*.vmap binary merge=vmap
```

git passes base (`%O`), ours (`%A`) and theirs (`%B`). Exit 0 means merged. Exit 3 means conflicts: git marks the file conflicted
and leaves ours in place, and the report next to it says why. To take one side, re-run the command by hand with `--prefer`. Do not put
`*.vmap` into this repo's `.gitattributes`.

## Follow-ups (not done here)

- Wire the merge into `create/vmapgen.py` (`EditKeeper`) and the mg_trenchwarfare chain (`user_edits.py capture`/`apply`), as a first
  pass before their heuristics, and add it to [guide.md](guide.md). Neither has been changed.
- Have generators derive GUIDs deterministically, from the generator name and the object's role, so that runs share GUIDs and no re-pairing is needed.
- Key-level merge inside entities (`entity_properties`, `connectionsData`), so that different keys edited on the two sides no longer conflict.
- The Hammer check above.
