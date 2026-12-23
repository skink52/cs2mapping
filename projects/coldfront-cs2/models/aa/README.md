# mg_coldfront: anti-air guns, launchers, missiles, rack

Nine models made entirely in code (AI-generated, Claude, for skink52). **Rendered in software. Not compiled, not seen in CS2.** No downloaded models, textures or game files.
All lettering, lot numbers and markings are invented; data plates carry marks that only look like text.

## Build
```
pip install numpy scipy pillow          # numba as well: faster baking, and needed by check.py and review.py
python build.py                         # about 90 s on 4 cores; everything into out/<model>/, and parts.json; `build.py cf_aa_w` builds one
python check.py                         # exits 1 on any failure
python review.py eye|first|close|aa|tube|rack|wreck|lods ...      # the pictures in renders/
```
`out/<model>/` is shaped like an addon (`models/cf/<model>/`, `materials/models/cf/<model>/`): copy all of them over the content root. SMD axes, `.vmdl` and `.vmat` follow `modelio.py`; normal maps are OpenGL (+Y up).
`AA_TUBE_TEX=1024` builds the launchers with the smaller atlas of the spec.

| File | Holds |
|---|---|
| `models.py` | the list of models: parts, pivots, atlases, LODs |
| `aa_w.py`, `aa_e.py`, `aalib.py` | the two guns and what they share |
| `tubes.py` | launchers, rounds, rack, lettering |
| `handheld.py` | the four launchers as CS2 weapons in the hands, with `weapons.vdata`; run it again after every CS2 update (`docs/LAUNCHER_HANDS.md`) |
| `core.py`, `build.py`, `check.py`, `review.py` | shared atlases, writing, checks, pictures |
| `gunkit.py`, `gunmat.py`, `geo.py`, `noise.py`, `bake.py`, `modelio.py`, `mv_geo.py` | extended copies of mg_monsoon's gun kit and the toolkit |

## Putting them in the game
**AA guns.** Place `base`, `mount`, `guns` as the script expects (`cf_aa_<n>_base`, `_mount`, `_guns`). `base` and `mount` have their origin on the ground under the traverse axis, `guns` on the trunnions at (0, 0, 60), which lie on that axis, because `50_mounted.js` turns `guns` about its own origin.
- **`belt` is a fourth model** with the origin and angles of `guns`: parent it to `guns` in the map. No script change.
- For `LAYOUT.models`: `aa_w: { trunnion: [0,0,60], muzzle: [84], seat: [-74,0] }`, `aa_e: { trunnion: [0,0,60], muzzle: [88], seat: [-68,0] }`. `seat` is where the script stands the gunner (it teleports him behind the gun); he fits behind the seats at any traverse. The real cushions are `seat_cushions` in `parts.json`.
- The camera the script uses now (30 behind, 24 above the trunnions) is the one the sights are built for: the ring lies on that line at every elevation. Move the camera forward or back freely; keep `CAM_UP: 24`.

**Launchers.** Origin in the fist on the pistol grip, bore along +x. `tube` = loaded, `empty` = fired, `racked` = loaded, sling and aerial taken off. `rocket` / `missile` is the round in flight. All states share one atlas.
**Rack.** `parts.json` has the origin and angles of each launcher in each of the four slots. The script shows three tubes (`TUBES: 3`); use slots 1 to 3 or 4.

## Dimensions
Guns 43.5 u/m, as the spec says. Hand-held weapons **39.37 u/m**, the scale of CS2's own weapons and hands.

| | Real | Source | Model |
|---|---|---|---|
| ZU-23-2 barrel | 2.01 m | Wikipedia, redstar.gr | 88 u = 2.02 m |
| ZU-23-2 width in action | 2.88 m, or 2.41 m | Wikipedia; armsnet | 107 u = 2.46 m |
| ZU-23-2 cartridge | 23 x 152B, 236 mm long | general knowledge | 10.3 u |
| Rh 202 gun, whole | 2.612 m | weaponsystems.net | 114 u = 2.62 m |
| Rh 202 twin, elevation | -5 to +83.5 degrees | Wikipedia | -5 to +85 (game) |
| Panzerfaust 44 | 880 mm empty, 1,180 mm loaded, warhead 67 mm | Wikipedia | 34.6 u, 46.4 u, 2.67 u |
| RPG-7 | 950 mm, 1.37 m with PG-7V, warhead 85 mm | Wikipedia, SAS fact sheet | 37.4 u, 50.5 u (1.28 m: the rocket sits as deep as in the photographs), 3.35 u |
| Stinger tube, missile | 1.52 m, 70 mm | Wikipedia | 59.8 u, 2.76 u |
| Strela-2M tube, missile | about 1.49 m, 72 mm | general knowledge, not confirmed by a source | 58.6 u, 2.84 u |

Pages: [ZU-23-2](https://en.wikipedia.org/wiki/ZU-23-2), [ZU-23-2 (redstar)](https://www.redstar.gr/en/other/others-systems/zu-23-2-23mm-anti-aircraft-autocannon.html), [Rh 202](https://en.wikipedia.org/wiki/Rheinmetall_Mk_20_Rh-202), [Rh-202 (weaponsystems.net)](https://weaponsystems.net/system/937-Rh-202), [PzF 44](https://en.wikipedia.org/wiki/PzF_44), [RPG-7](https://en.wikipedia.org/wiki/RPG-7), [RPG-7 fact sheet](https://www.smallarmssurvey.org/sites/default/files/SAS_weapons-rocket-launchers-RPG7.pdf), [FIM-92](https://en.wikipedia.org/wiki/FIM-92_Stinger). They were read through a search tool, not opened.

**Photographs** on Wikimedia Commons, looked at and measured for proportions only; none is used as a texture or kept in the repository:
- ZU-23-2: [1](https://commons.wikimedia.org/wiki/File:Hezbollah_ZU-23-2_anti-aircraft_gun.jpg), [2](https://commons.wikimedia.org/wiki/File:ZU-23-2_%22Sergei%22_Estonian_Defence_Forces.jpg), [3](https://commons.wikimedia.org/wiki/File:Soviet_ZU-23_Anti-Aircraft_Gun_%2828612101571%29.jpg)
- Rh 202 twin: [1](https://commons.wikimedia.org/wiki/File:Bundesluftwaffe_20_mm_FLAK_Zwilling_1095_%2838185148731%29.jpg), [2](https://commons.wikimedia.org/wiki/File:Rheinmetall_Flak_20_mm_Zwilling.jpg), [3](https://commons.wikimedia.org/wiki/File:20_mm_Twin_Anti-Aircraft_Cannon_IWM_3.jpg)
- Panzerfaust 44: [1](https://commons.wikimedia.org/wiki/File:Leichte_Panzerfaust_44_noBG.png); Stinger: [1](https://commons.wikimedia.org/wiki/File:FIM-92_%28JASDF%29_noBG.png); RPG-7: [1](https://commons.wikimedia.org/wiki/File:RPG-7V_detached_noBG_%28cropped%29.jpg), [2](https://commons.wikimedia.org/wiki/File:RPG_7_detached_noBG.jpg); Strela-2: [1](https://commons.wikimedia.org/wiki/File:SA-7b_components.jpg), [2](https://commons.wikimedia.org/wiki/File:SA-7b_Grail.jpg), [3](https://commons.wikimedia.org/wiki/File:Strela-2_MANPADS_-01.jpg)

What they changed: every launcher's outline and the places of grips, sights and battery; on the ZU-23 the trunnion wheels, the ammunition boxes and the flash hiders; on the West gun the muzzles, the boxed cover round the barrel roots, the long low boxes with open belts, and the shield plates.

## Known differences from the real things
- **Height.** The trunnions are at 60 u (1.38 m); the real ZU-23-2 fires from about 0.6 m. So the cheeks, columns and seats are taller than life.
- **Sights.** On the centre line and fixed to the guns, because the camera is there. The real ZU sight sits on the left.
- **West: the wheels are off**, only the stub axles stay. The spec says "wheels folded", but a photograph of the gun in action shows them off, and two guns with folded wheels looked alike from afar. The power unit and the gunner's controls are workable inventions in the right places, not copies; the belts pass into the trunnions at the script's height.
- **Textures over the spec's table:** each gun has two 2048 atlases in use (guns 16 to 17 px/u, mount 10 to 11) and one for the wreck, within the three-material limit; the launchers 2048 instead of 1024.
- Launcher outlines are measured from single side views, so widths and small fittings are approximate.
- The spec asks for no coplanar faces nearer than 0.5 u. Raised plates and bolts are thinner than that by nature; `check.py` fails on faces of two pieces within 0.03 u of one plane, which is what flickers.

- **The telescopes are closed:** a painted ocular with a reticle, not glass to look through. The stock animation never brings the eye there. If the launchers get a sighted view, it needs a translucent material or a zoom overlay.

## Open points
- LOD distances, brightness, the normal maps and the `.vmdl` files are untested in CS2.
- The stock shotgun animations will hold the launchers low on the right, not on the shoulder (`renders/first_person.png` shows both).
- Hulls: 2 to 7 convex pieces a part. Whether `mount` should be solid while it turns past players is for the lab.
