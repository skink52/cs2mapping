# models/torch: the blowtorch of the SUPPORT class

A brazing torch of the 1950s to 1980s kind, carried in the slot of the Zeus (`weapon_taser`). No knife is touched: knives belong to the players. Repair by hand (hold E) stays for everyone.
Made in code, AI-generated (Claude) for skink52. **Simulated only: nothing here was compiled or seen in CS2 yet.**

| File | What it does |
|---|---|
| `cf_torch.py` | shapes, paints, lettering, the flame and its picture. All sizes are here |
| `build_torch.py` | writes the addon: mesh, flame mesh, hull, materials, `.vmdl`, particles, `scripts/weapons.vdata`, `compile_list.txt` |
| `torch_fx.py` | the particles of the torch at work, and their check |
| `check_torch.py` | reads the finished addon back and compares it with the stock Zeus |

It uses the kit, baker and paints of `../aa` and the vdata writer of `../aa/handheld.py`. Both are imported, not copied.

## Build
```
python -X cfkeep build_torch.py        about 40 s; the picture of the surface is baked once and kept in CF_TORCH_CACHE
python -X cfkeep check_torch.py        ends with PASSED
python -X cfkeep ../../tools/own_addon.py
```
Needs numpy, scipy, Pillow. These folders are not in git: `CF_STOCK` (the stock guns and `weapons.vdata` as Source 2 Viewer writes them), `CF_FX` (`tank_fx.py`, `fx_check.py`, `known_fields.json`).
The addon goes to `D:/work/warfare3/repair/addon` (`--out` for another). It holds Valve's three Zeus animations and a changed copy of Valve's `weapons.vdata`: **never put it into git.**

After a CS2 update: extract the stock files again, run `../aa/handheld.py`, then `build_torch.py`.

## The one weapons.vdata
CS2 takes one `scripts/weapons.vdata` for the whole addon. `build_torch.py` writes stock + the four launchers + the torch. The launchers' own addon keeps its file without the torch.
`tools/own_addon.py` has a source `torch` and a rule `LATER`: the torch's file is taken when both are there. If the two differ in more than the block `weapon_taser` it stops with "build torch again": then the launchers were built after the torch. `--skip torch` gives the launchers alone and the stock Zeus.

Changed for `weapon_taser`: world model, `m_vecMuzzlePos0`, clip 1 to 2, damage 500 to 0, range 120 to 1, tracer 1 to 0, kill award 100 to 0. The clip a new one starts with stays 1. All else is stock.

## What the script needs
| | |
|---|---|
| Flame | the clip count: **0 = lit, 1 = out, 2 = lit** (spare). The material reads `$ent_ammo`, as the display of the stock Zeus does |
| Attachment `muzzle_flash` | at the mouth of the burner, x along the flame |
| Particle | `particles/coldfront/cf_torch_work.vpcf`: endless until Stop, x away from the hull. At most 40 sprites alive; the last one is gone 0.6 s after Stop |

## Numbers (frame of the bone `weapon_offset`, x forward, z up, 1 u = 2.54 cm)
- 7,520 triangles and 10 for the flame. 2048 picture, 117 texels a unit. Hull of 16 corners.
- Mouth at (7.84, 0, 1.95), bent up 20 degrees. A straight flame would point away from the holder's eye and be hidden by the burner.
- `m_vecMuzzlePos0` is the mouth in the view of the stock idle clip: (26.230, -2.850, -0.470). Work it out again if the mouth moves.
- Flame on a 1920x1080 screen: 135 to 214 px right of the crosshair, never over it.
- A player's own charm hangs from (3.6, 0, -2.0) inside the bottle: 4.5 u of bottle below it when the torch is upright (idle clip, 1 degree off), 2.3 u when they look 30 degrees up or down, 1.3 u at 60 degrees down, 1.9 u at worst in the frames looked at of the draw and inspect clips (simulated, the charm hanging still). Their StatTrak counter and name tag sit inside the valve body. How long a charm is was not measured.
- Hands (simulated, stock clips): 4 to 5 % of the hand's points lie inside the torch in the idle clip; with the stock Zeus it is 4 to 6 %. While drawing, the left hand brushes through the bottle for two frames (19 and 20 of 31).

## Not known, needs a test in CS2
Smallest first. Steps 2 to 4 and 7 to 8 as **SUPPORT**: the script takes the torch from every other class within about a second (`toStrip`). That is on purpose and no fault of the model.
1. Does resourcecompiler take the files of `compile_list.txt`? Look first at `cf_torch_flame.vmat` (the expression) and the particles.
2. `give weapon_taser` (needs cheats): torch in the hand, no purple, no error; flame **out** (clip 1).
3. Hold E at the rear of an own damaged tank: after 0.6 s the script sets the clip to 0. Does the flame come within a moment? Then let the tank be hit while they go on (UNDER FIRE, tracks whole): the clip goes to 1, does the flame go out? When they let go the whole torch is put away. If it always burns or never does: take the `torch_flame` mesh out of the `.vmdl`; sparks and light still show the work.
4. A second player watches: do they see torch and flame?
5. **Only with `CONFIG.TORCH.ON` false or on a test map without the script:** give one, press G. Does it lie still and is nothing thrown about? Can another player pick it up? On the real map this step tests nothing: a dropped torch **vanishes at once on purpose** (`toDropped`), whoever drops it.
6. Does the flame throw a shadow, and is it too bright at night or too pale by day? Brightness is the `.85` in `build_torch.py`.
7. Start `cf_torch_work` on a hull: sparks fly away from the hull, the light flickers softly, all is gone within a second after Stop.
8. **A player who owns a Zeus with a skin, StatTrak, name tag and charm** repairs as SUPPORT, looking level, then far up and down. Look in first person and as a second player. Right: our paint, no foreign pattern, no counter, no tag, no charm below bottle or trigger. Whether CS2 puts any of these on our model is not known.
   If something shows: the server plugin gives `weapon_taser` without the player's inventory items, or `CONFIG.TORCH.HANDS` false (repair just as fast, sparks and light, no torch in the hands).
