# Research backlog from the 20 Dec 2026 sweep (round 2)

Found by the second overnight sweep on 20 Dec 2026 and not built yet. Every item is **Untested** by us. Claims are "reported by" the
source named, unless a line says we measured it. What was built that night: the 2026-12-20 lines in [../../CHANGELOG.md](../../CHANGELOG.md).
The older list is [research-backlog-2026-12-19.md](research-backlog-2026-12-19.md). Pick from the top; the first item is the suggested next batch.

## Deferred items

| Item | Why it waited |
|---|---|
| Hammer open-map list and forced autosave over VConsole (`hammer_map_files`, `hammer_force_autosave`; reported by EpicMorg/Hammer-MCP, MIT) | Would protect skink52's unsaved Hammer edits before a deploy, and it can be tested offline with `autoport/tests/fakecs2.py`. The reply format is only reported, so it stays Untested until it is run once with Hammer open. **Suggested first pick.** |
| Stock-corpus vmat/vpcf lints (`tools/s2corpus.py`, `vmatlint.py`, `vpcflint.py`) | Needed the shared binary KV3 reader, which landed this round (`create/s2/kv3bin.py`). Building the corpus reads the install for about 30 s; CI has to skip it. |
| compiledcheck native reader (`create/s2/entlump.py`, `--reader native`), RERL MurmurHash64B and sort-order checks, `tools/rctypes.py` | Builds on kv3bin. We measured kv3bin reading a compiled map VPK (1,185 entities, 791 connections in 0.3 s) offline; our own compiles hold a few zstd blocks, so it needs the zstd fallback. |
| `tools/physcheck.py` (PHYS hulls vs mesh shapes vs none, from vmdl_c) | After the native entity-lump reader. The 12-byte triangle size is an assumption still to check. |
| `evolve_layout.py` (MAP-Elites / generate-and-test plan search) and a cover 1+1 ES | Large. Uses this round's layout metrics and territory scores as fitness. |
| `create/isovist.py`, angles-to-clear, exact 3D ray LOS (a BVH, idea from Read1dno/VisCheckCS2, MIT) | Medium-to-large analysis after layout metrics. |
| Nav occupy-time comparison (`tools/navtimes.py`): Valve's `earliestoccupytime` in the compiled nav vs `spread.py` | Needs navcheck's custom-data decode (landed this round). Also: nav-markup doc, check_play `toolsnavclip`, `vmapgen.nav_markup`. |
| `check_play.nav_estimate` on the nav generator's hull numbers (now in `create/movement.py` as `NAV_*`) | Changes the fitted nav calibration; needs a before/after on existing maps. |
| `docs/porting/bots-and-nav.md` (nav_* / bot_* commands, `mp_bot_ai_bt` behaviour trees) | The commands are names found in server.dll only; their behaviour needs the game. |
| Port atmosphere checks: fog falloff exponent 4.0, the giant fallback light probe volume, rain keys in info_map_parameters (reported by WILLELLIW/cs2port, MIT, no method given) | Each changes how many maps look. skink52 should compare one port first. |
| source1import.exe hidden importers (ImportPCFtoVPCF, ImportSoundscape via `-usefilelist`) and a `dlldiff --source1import` mode | Running source1import needs skink52's OK. |
| PCF reader and pcf->vpcf converter | Large. None of the 37 port maps packs a .pcf; it matters for ZE ports. |
| HDR sky PFM output in `sky.py` | Changes how skies look; one sky compared in game first. |
| vtexread format expansion (format 16 PNG_RGBA8888 is 775 of about 3,000 stock headers we sampled), one shared VPK reader, more Source 2 Viewer CLI options | Medium polish on top of kv3bin's zstd chain. |
| vsndevts lint (`tools/sndlint.py`), native vsnd duration | After this round's soundscape converter. |
| surf ramp rampbug-aware output | Mitigation reported only (zer0k-z gist, no licence, ideas only); needs a surf playtest. |
| vmdl_lint (fixes listed by fvckmindself/VmdlExtractor, Apache-2.0), baked nav for cs_script (idea from debuTV/cs2_navemesh, GPL-3.0, idea only), watchdog `--max-mem-gb`, schema-history inputs for dlldiff/fgdcheck (CS2OpenDev SchemaTracker, c-pompa/s2docs, MIT), cmdcheck/fgdcheck `--runtime` | Lower value, or reference data to fetch by hand first. |
| Workshop Tools Metamod gameinfo.gi patch-and-restore doc (cs2kz-mapping / cs2fixes-mapping) | No licence on the source repos, and it writes into the CS2 install: only ever run by skink52. |

## Corrections and notes

- **F_SPECULAR:** the 19 Dec list said "drop F_SPECULAR". We measured it in 23 of 237 sampled stock `csgo_complex` materials
  (offline read, 20 Dec 2026), so keep it on csgo_complex and check other shaders with a vmat lint before dropping it anywhere.
- **Checked and not needed:** MDL->vmdl fallback (46 compile failures across 10 of 46 cleanup reports, mostly models weaponmodels /
  stockmodels already handle); AnimatedTexture (the importer already builds F_TEXTURE_ANIMATION sheets, see `animprops.py`);
  detail props (0 in all 18 sampled BSPs).
- **For the Hellmatch ZE owner:** mg_hellescape's compiled nav has 16 areas. Fine if bots are unused; otherwise add a walkable seed near the play spawns.
- **For whoever owns `cs_script-notes.md`** (reported by Valve's release notes): the 29 Jul 2026 tools-mode script load fix, the
  8 Jul 2026 removal of deprecated .vts assets, and the 5 Nov 2026 invalid-entity and ConnectOutput warnings.
- **Proposed external-tools.md rows** (all reported, MIT unless said): WILLELLIW/cs2port (KV2 vmap patch passes);
  madheffer/Cs2ResourceCompiler; CS2OpenDev-Docs / SchemaTracker and c-pompa/s2docs; alby13/CS2-Map-Generator-Kit; EpicMorg/Hammer-MCP;
  Read1dno/VisCheckCS2 (idea only); debuTV/cs2_navemesh (GPL-3.0, idea only).
