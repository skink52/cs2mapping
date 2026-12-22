# The two gunships of mg_coldfront, modelled in code

`cf_gunship_w` (AC-130H class) and `cf_gunship_e` (an invented gunship on an An-12-class airframe): body, propellers, three guns each, damage, crash wrecks, gunner station.
AI-generated project (Claude) for skink52. Geometry and textures come from the Python here: no downloaded models or textures, no game files, no real unit markings (the numbers 47 and 12 are invented).
**Rendered in software. Nothing here has been compiled with resourcecompiler or seen in CS2.**

## Build
```
pip install numpy scipy pillow            # numba as well, for review.py only
python build.py                           # about 45 s on 4 cores -> out/cf_gunship_w, out/cf_gunship_e, parts.json
python check.py                           # contract, budgets, closed surfaces, flicker, clearances; exit code 1 on a failure
python review.py                          # renders/ (needs build.py first); "review.py w gunner" for one sheet
```
`python build.py w body` rebuilds one texture set (`body`, `parts`, `station`, `wreck`). Same input, same output.

| File | What |
|---|---|
| `west.py`, `east.py` | all dimensions of each aircraft, in game units |
| `gs_air.py` | lofted bodies, wings, ports, nacelles, propellers |
| `guns.py`, `station.py`, `wreck.py` | the guns, the gunner's surroundings, the crash pieces |
| `gs_mat.py` | paint, dirt, glass, damage, burnt metal; the baker |
| `kit/` | copies of our own monsoon toolkit (`geo`, `noise`, `bake`, `modelio`, the grid kit, the renderer) |

## What the PC gets
In `out/cf_gunship_<w|e>/`: `cf_gunship_<w|e>_<part>.vmdl` with SMD meshes, hulls, `.vmat` and PNG. Paths inside assume `models/cf/gunship/cf_gunship_<w|e>/`. Normal maps are OpenGL (+Y up), like `modelio.py`.
**`parts.json` holds the contract**: pivots, muzzles, bounds, triangles, body groups, skins, fire, smoke, exhaust and flare points.

| Part | Use |
|---|---|
| `body` | origin in the middle of the fuselage, where the script's hit boxes sit. Skins 0 clean, 1 `damage1`, 2 `damage2`: the script already sends `Skin` 1 and 2. Body group `wing_l`: `intact` / `lost` (outer left panel gone, for the fall) |
| `prop` | 4 instances on `pivots`, spin about +x. Body group `state`: `blades` when slow, `disc` at speed (two faces, translucent) |
| `gun_25`, `gun_40`, `gun_105` | origin on the trunnion, barrel along +x at rest; mounted at angles [0, 90, 0]. Clear of the hull for yaw +-8 and pitch 6 up to 12 down. East carries twin 23 mm, 57 mm and 100 mm-class guns in the same places |
| `gunner_station` | origin = the gunner's eye, parented to the body at [20, 95, -60], the script's `SEAT.EYE`. One-sided, and faces he can never see are cut away: **draw it for the gunner only**. Body group `struts`: the two slim posts at the edge of the picture; switch them off if they disturb the aim |
| `wreck_tail`, `wreck_wing`, `wreck_engine` | origin on the ground. 1.5 times the flying scale (`WRECK_K` in `wreck.py`) |

Set the names in the map as `SCRIPT_PLAN.md` has them. The script's part names `_prop1..4`, `_guns` are entities; `_guns` becomes three of them.

## Dimensions
Span 955 u for both. How sure: **P** published figure, **D** measured on the drawings and photographs below (only looked at and measured, nothing copied), **E** estimate from knowledge of the type.

| West (23.63 u/m) | Real | Model |
|---|---|---|
| Span | 40.41 m (P: USAF fact sheet, 132 ft 7 in) | 955 u |
| Length | 29.8 m (P: 97 ft 9 in) | 706 u = 29.9 m, without the receiver boom |
| Tailplane span | 16.05 m (P: GlobalSecurity, 52 ft 8 in) | 378 u |
| Fuselage | about 4.3 m wide (E) | 102 x 105 u |
| Fin top over the fuselage middle | about 8.4 m from the height of 11.66 m (P) and the ground clearance (E) | 198 u |
| Wing chord root / tip | 4.88 / 2.5 m (E; gives the published 162 m2) | 115 / 56 u |
| Engines off centre | about 4.7 and 10.1 m (D) | 117, 240 u |
| Nose to wing leading edge | about 11 m (D) | 262 u |
| Rear fuselage | belly rises about 23 degrees from the ramp hinge into a flat tail (D) | the same |
| Gear fairings | flat-sided, about 0.4 m outside the hull (D) | to y 62 u, hull 51 u |
| Propeller | 4.11 m (E: 13 ft 6 in) | 97 u |

| East (25.13 u/m) | Real An-12 | Model |
|---|---|---|
| Span | 38.0 m (P) | 955 u |
| Length | 33.1 m (P) | 770 u = 30.6 m without the tail guns: **shortened on purpose** to fit the shared hit boxes |
| Fuselage | 3.9 to 4.1 m (P, sources differ) | 104 u |
| Height | 10.53 m (P) | fin top 189 u over the middle |
| Wing area | 121.7 m2 (P) | root / tip chord 119 / 41 u |
| Propeller | 4.5 m (E) | 113 u |
| Fin | long rising fillet, short steep upper part (D) | the same |
| Outer wing droop | a few degrees (E) | 4.9 degrees, somewhat exaggerated for the outline |

Sources: [USAF C-130 fact sheet](https://www.af.mil/About-Us/Fact-Sheets/Display/Article/1555054/c-130-hercules/), [GlobalSecurity C-130H](https://www.globalsecurity.org/military/systems/aircraft/c-130-specs.htm), [An-12](https://en.wikipedia.org/wiki/Antonov_An-12), [AC-130](https://en.wikipedia.org/wiki/Lockheed_AC-130), [Aerocorner An-12](https://aerocorner.com/aircraft/antonov-an-12/).

Looked at for proportions on 22 Dec 2026, Wikimedia Commons: [AC-130U line drawing](https://commons.wikimedia.org/wiki/File:Lockheed_Martin_AC-130U_Line_Drawing.svg), [AC-130H over the coast](https://commons.wikimedia.org/wiki/File:AC-130H_flies_along_Northwest_Florida_coast.jpg), [AC-130 front view](https://commons.wikimedia.org/wiki/File:An_air-to-air_front_view_of_a_AC-130_Hercules_aircraft_in-flight_near_Hurlburt_Field_DF-ST-89-00413.jpg), [An-12 two-view silhouette](https://commons.wikimedia.org/wiki/File:Antonov_An-12_Cub_two-view_silhouette.png), [An-12BP](https://commons.wikimedia.org/wiki/File:Antonov_An-12BP.jpg). The side and top views of the line drawing disagree by a few per cent; the model takes the middle.

Invented: West's 25 mm port ahead of the propeller line (the real H had 20 mm guns there; the game wants 25 / 40 / 105), all of East's armament, tip pods, end plates, chin and side radomes.

## Triangles
| | LOD0 | LOD1 | LOD2 | Budget |
|---|---|---|---|---|
| West, flying | 13,431 | 5,549 | 2,483 | 14,000 / 6,000 / 2,500 |
| East, flying | 12,848 | 5,588 | 2,494 | the same |
| West, three wrecks | 10,896 | 5,872 | 1,940 | 14,000 / 6,000 / 2,000 (the tank wreck's) |
| East, three wrecks | 11,142 | 5,904 | 1,968 | the same |

LOD0 of the flying aircraft counts body, four propellers, three guns and the station. A propeller counts blades or disc, never both.
Textures per side: body 2048 (colour, roughness and metalness three times for the damage skins), props and guns 1024, disc 512, station 2048, wrecks 2048.
Station and wrecks are over the "2048 + 1024" of the spec: the station is looked at for a whole minute from 30 u, the wrecks from 60 u. The flying aircraft uses four materials (body, parts, disc, station) against the spec's three; people on the ground load three, the gunner sees all four.

## What check.py does not prove
- Wreck textures carry about 2.7 texels a unit. At 60 u a tiling detail normal would help; it needs a compile to try.
- West reads dark against the sky from below, also after it was lightened three times; whether damage shows without the smoke and fire particles must be judged under CS2 light.
- LOD switch distances (`LOD_AT` in `build.py`) are guesses in ModelDoc's own measure. LOD1 already looks the same as LOD0 at 4,500 u.
- `BodyGroupList` and `MaterialGroup` blocks of the `.vmdl` were written from knowledge of the format, not from a compile.
- Wrecks are not tested for back faces: torn sheets have both sides drawn, but slits a few units wide exist. Their hulls are coarse (3 to 5 pieces each).
- Closed-surface test: under 0.06 % of the pixels over 26 directions may show a back face. Flicker test: shallow crossings under 90 u2 on the whole body are accepted.
