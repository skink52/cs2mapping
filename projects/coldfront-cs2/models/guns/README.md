# Our own guns (26 Dec 2026)

AI-generated (Claude) for skink52. **Compiled and in the addon; all nine seen in CS2 on the real map (26 Dec 2026, one player, first person). Not playtested, not seen on a dedicated server.**

| Kit | Side | CS2 class | Our gun | Skins |
|---|---|---|---|---|
| INFANTRY | East | `weapon_galilar` | MPi-AK-74N | camo (arctic), gold |
| INFANTRY | West | `weapon_mp5sd` (was `weapon_famas`) | G3A3 | same |
| INFANTRY, reward | West | `weapon_m4a1` | G41 | same |
| INFANTRY, reward | East | `weapon_ak47` | MPi-KM (from the next build) | same |
| SUPPORT | West | `weapon_m249` | MG3 | same |
| SUPPORT | East | `weapon_negev` | RPD | same (arctic painted 26 Dec with weapon_skins/skin.py) |
| SNIPER | West / East | `weapon_ssg08` | SSG 69 / Mosin PU (by script) | same |
| SNIPER, reward | both | `weapon_awp` | L96A1 / SSG 82 (by script) | same |
| pistol | West / East | `weapon_hkp2000` / `weapon_glock` | Walther P1 / Makarov | same |

- **Numbers are those of before**: damage, magazine, rate, spread, speed. `weapon_mp5sd` gets every number of the FAMAS, no silencer, tracers, and the shot of CS2's G3SG1. The time a reload blocks the trigger stays the MP5-SD's (2.97 s instead of 3.3), because it belongs to the hands' clip.
- **CS2 calls a `weapon_mp5sd` in the hand `weapon_mp7`** (seen on Monsoon). In the script ask with `findGun` and `classNameOf`, never the engine alone: else a stored G3 comes back as a real MP7.
- Material groups in every model: `camo` = 1 (arctic), `gold` = 2, `camo2` = 3 (autumn) (input `Skin`). Look at them on a listen server: `sv_cheats 1`, `cf_gun_skin 1`.
- P1: cases fly to the left. MG3: they fall out below. G3A3: rifle cases and flash. Makarov: the eject point of its own slide (it stands 0.56 u behind the Glock's; the hand-over's "3.9 u" left the slide bone's place out).
- MG3 belt rounds 1 to 5 while the drum is away: not touched. On the M60, same class, CS2 hides them itself (gun lab); look at it once.

## Files
`cf_guns.py` (steps in its head) reads the clouds' models in `D:/work/coldguns` (branches `cloud/coldguns-a`, `-b` of the private repo) and writes `D:/work/warfare3/own/guns/out`; the table the server needs is `D:/work/warfare3/own/guns/weapons.json`.
Then `tools/own_addon.py` puts them on the stage. Meshes ride on Valve's skeletons and hulls: they stay out of git, like `weapons.vdata`. After a new torch or launcher build: `cf_guns.py vdata`.
Into the addon, in a slot only: `bash /d/work/coldguns/install_guns.sh` (looks), `go`, `back`. Never `make_addon.py --apply` for that: it would take the guest out of map and sounds.

## The switch
`src/09_cfg_own_guns.js`: `CONFIG.OWN_GUNS.ON` (names and the G3's class), `G3`. The server's line `g1.0` = CS2's guns, `g1.1` or nothing = ours; the first word holds for the whole map load. Test: `node test/mock.mjs ownguns`.

## Seen in CS2, 26 Dec 2026
Held, fired, reloaded, inspected, arctic and gold on each: all nine stay. MG3: no belt hangs in the air while the drum is away. Makarov and P1 throw their cases from the slide. Brightness is
right in sun and in shade.
- The G3A3 showed no muzzle flash in any picture (its class is CS2's silenced MP5-SD; the cause is below). Sound was not judged: a hidden CS2 is mute.
- CS2's weapon list still shows CS2's icon and name; a player who owns a skin for that class reads its name there ("AWP | Atheris"), while the gun itself stays ours.
- `cf_gun_skin` in the installed script does the own side's pistol only; the source does both, from the next build.

## In the source since then (26 Dec, afternoon), simulated only, not compiled
- **A sniper rifle for each side** (skink52: "if period appropriate yes"). West: SSG 69, reward L96A1. East: **Mosin PU**, reward **SSG 82** (`cloud/snipers-2`; in 1987 State Security's marksmen had it, not the army: decided to keep it so).
  A pair is one class (`weapon_ssg08`, `weapon_awp`) with the same numbers and hands. `give()` in `src/20_players.js` puts the other model on in the tick of the hand-out (`CONFIG.OWN_GUNS.LOOK`), every time: new issue, back from a seat, back after a tube.
  ChangeSubclass was not taken: it changes hands and numbers, not the model. The map must hold the model by a `cf_cache_` prop (`tools/gen/play.py own_looks`); without it the class's gun and name stay.
  For another one: a line in `GUNS` with `side=` and a line in `LOOK`, then generate the map again. A server plugin that hands out this class itself has to do the same; `weapons.json` has the model under `sides`.
- **G3A3 muzzle flash**: changing the event in the model did nothing (looked at in v16, six pictures, no flash). CS2 takes flash and case from the class's **firing clip** (`rifle_mp5sd/shoot1_mp5sd.vnmclip` in the hand, `shoot_mp5sd.vnmclip` for the others), and of
  all rifles only the MP5-SD's have the silenced one and a 9 mm case. Clips of an addon are not read (gotcha 153). Seen in CS2 on 27 Dec: the
  `weapons.vdata` field `m_szMuzzleFlashParticle` (used by no gun of CS2) shows nothing; our own tracer particle that carries a small flash of our own (`flash_fx.py`, `cf_gun_tracer`) works: at the muzzle
  in first person and on another man's gun. CS2's own flash pieces do not do under a tracer: they string out 120 u along the line of fire with a glow far behind. The case stays 9 mm.
- **Muzzle positions**: `m_vecMuzzlePos0` (where tracers start) was worked out but never written, for any gun, until 27 Dec: it is the last key of its block. `check` compares the file with `weapons.json` now.
- **MPi-KM** (`cloud/ak-family`, 47,452 triangles): CS2's AK-47 hands fit it, the left hand pulls the real handle on the right. Numbers, sound and flash of the AK-47. Measures in `D:/work/coldguns/src/guns_c.json`.
- **Second camouflage** `camo2` = 3: `autumn`, painted in the cloud (`cloud/weapon-skins`), the Mosin's here with the same tool. In all twelve models. Final pictures of the cloud taken 26 Dec, 15:00 (all of `autumn`, the RPD's arctic and gold); the Mosin painted again with the final tool.

## Still to look at
Sound of each gun, tracers, third person and on the ground, through the telescopes, on a dedicated server.
