# Our own guns (26 Dec 2026)

AI-generated (Claude) for skink52. **Compiled and in the addon; all nine seen in CS2 on the real map (26 Dec 2026, one player, first person). Not playtested, not seen on a dedicated server.**

| Kit | Side | CS2 class | Our gun | Skins |
|---|---|---|---|---|
| INFANTRY | East | `weapon_galilar` | MPi-AK-74N | camo (arctic), gold |
| INFANTRY | West | `weapon_mp5sd` (was `weapon_famas`) | G3A3 | same |
| INFANTRY, reward | West | `weapon_m4a1` | G41 | same |
| INFANTRY, reward | East | `weapon_ak47` | CS2's AK-47 until the MPi-KM is modelled | none |
| SUPPORT | West | `weapon_m249` | MG3 | same |
| SUPPORT | East | `weapon_negev` | RPD | same (arctic painted 26 Dec with weapon_skins/skin.py) |
| SNIPER | both | `weapon_ssg08` | SSG 69 | same |
| SNIPER, reward | both | `weapon_awp` | L96A1 | same |
| pistol | West / East | `weapon_hkp2000` / `weapon_glock` | Walther P1 / Makarov | same |

- **Numbers are those of before**: damage, magazine, rate, spread, speed. `weapon_mp5sd` gets every number of the FAMAS, no silencer, tracers, and the shot of CS2's G3SG1. The time a reload blocks the trigger stays the MP5-SD's (2.97 s instead of 3.3), because it belongs to the hands' clip.
- **CS2 calls a `weapon_mp5sd` in the hand `weapon_mp7`** (seen on Monsoon). In the script ask with `findGun` and `classNameOf`, never the engine alone: else a stored G3 comes back as a real MP7.
- Material groups in every model: `camo` = 1, `gold` = 2 (input `Skin`). Look at them on a listen server: `sv_cheats 1`, `cf_gun_skin 1`.
- P1: cases fly to the left. MG3: they fall out below. G3A3: rifle cases and flash. Makarov: the eject point of its own slide (it stands 0.56 u behind the Glock's; the hand-over's "3.9 u" left the slide bone's place out).
- MG3 belt rounds 1 to 5 while the drum is away: not touched. On the M60, same class, CS2 hides them itself (gun lab); look at it once.

## Files
`cf_guns.py` (steps in its head) reads the clouds' models in `D:/work/coldguns` (branches `cloud/coldguns-a`, `-b` of the private repo) and writes `D:/work/warfare3/own/guns/out`; the table the server needs is `D:/work/warfare3/own/guns/weapons.json`.
Then `tools/own_addon.py` puts them on the stage. Meshes ride on Valve's skeletons and hulls: they stay out of git, like `weapons.vdata`. After a new torch or launcher build: `cf_guns.py vdata`.
Into the addon, in a slot only: `bash /d/work/coldguns/install_guns.sh` (looks), `go`, `back`. Never `make_addon.py --apply` for that: it would take Pez out of map and sounds.

## The switch
`src/09_cfg_own_guns.js`: `CONFIG.OWN_GUNS.ON` (names and the G3's class), `G3`. The server's line `g1.0` = CS2's guns, `g1.1` or nothing = ours; the first word holds for the whole map load. Test: `node test/mock.mjs ownguns`.

## Seen in CS2, 26 Dec 2026
Held, fired, reloaded, inspected, arctic and gold on each: all nine stay. MG3: no belt hangs in the air while the drum is away. Makarov and P1 throw their cases from the slide. Brightness is
right in sun and in shade.
- The G3A3 showed no muzzle flash in any picture (its class is CS2's silenced MP5-SD). Sound was not judged: a hidden CS2 is mute.
- CS2's weapon list still shows CS2's icon and name; a player who owns a skin for that class reads its name there ("AWP | Atheris"), while the gun itself stays ours.
- `cf_gun_skin` in the installed script does the own side's pistol only; the source does both, from the next build.

## Next step, not started (installed only after skink52 has tested)
- **Sniper rifles per side**, decided by skink52 on 26 Dec ("if period appropriate yes"): West starts with the SSG 69, reward L96A1; East starts with the Mosin PU (Monsoon's), reward SSG 82 (still to be modelled).
  One class has one look, so either an own numeric entry in `weapons.vdata` with ChangeSubclass, or SetModel in the tick of the hand-out.
- **G3A3 muzzle flash**: it belongs in the gun's model, not in the vdata. Monsoon did this for the Swedish K on the same class (its built `swedish_k` .vmdl); the G3A3 takes the G3SG1's or the AK's flash.
  Shot sound: Monsoon's `tools/mv_weapons.py`.
- **Second camouflage `autumn`** beside arctic and gold.

## Still to look at
Sound of each gun, tracers, third person and on the ground, through the telescopes, on a dedicated server.
