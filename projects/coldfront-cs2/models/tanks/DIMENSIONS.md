# Tanks: real sizes and how they were fitted

AI-generated (Claude) for skink52. Units: 43.5 u to the metre. The box and the pivots of `docs/MODEL_SPEC.md` win over the real
proportions; both tanks share them, so the script needs one set of numbers. A number without a source is marked *estimate*. The sources
were read as text on public pages; no drawing or photograph was saved or traced.

Colours and camouflage have their own page with sources: [PAINT.md](PAINT.md).

## Shared frame

| | u | where it comes from |
|---|---|---|
| Hull box | 300 x 146 x 105 | MODEL_SPEC (barrel, aerials, hatch lid and roof gun may stand out) |
| Turret ring centre | (5, 0, 62) | MODEL_SPEC |
| Trunnion | 48 ahead of the ring, 18 above it: (53, 0, 80) | MODEL_SPEC |
| Muzzle | 232 ahead of the trunnion: x 285 | MODEL_SPEC |
| Roof gun | W (11, 18, 118), E (11, -18, 121) | MODEL_SPEC default (10, 18, 118), moved to the loader's side of each tank |
| Lowest metal between the tracks | z 20 | MODEL_SPEC (stairs) |

## cf_tank_w: Leopard 1A5 class

| Part | Real | x 43.5 | Built | Note |
|---|---|---|---|---|
| Hull length | 7.09 m [1] | 308 | 298 | the scale along x is 0.973 |
| Width | 3.37 m [1][2] | 147 | 146 | skirts outside at 73 |
| Height to turret roof | 2.39 m [2] | 104 | 103.5 | |
| Ground clearance | 0.44 m [3] | 19 | 20 | spec |
| Track on the ground | 4.236 m [3] | 184 | 179 | first to last axle, x 0.973 |
| Track width | 0.55 m [3][4] | 24 | 24 | |
| Links a side, pitch | 84, 160 mm [4] | 6.96 | 84, 6.84 | follows the shortened belt |
| Guide horn | 88 mm [4] | 3.8 | 3.6 | |
| Road wheels | 7 dual wheels, 4 return rollers, idler front, sprocket rear [1] | | the same | |
| Road wheel diameter | 0.66 m, *estimate* | 28.7 | 28 | |
| Idler diameter | 0.6 m, *estimate* | 26 | 25.2 | |
| Sprocket | 11 teeth, *estimate* | | pitch circle r 11.85 | 11 x 6.77 / 2 pi |
| Track centre to centre | 2.70 m, *estimate* (3.25 m over the tracks less one track) | 117 | 117 | |
| Gun in front of the hull | 9.54 - 7.09 = 2.45 m [1][2] | 107 | 135 | the spec's muzzle: 28 u longer than real |
| Barrel | L7A3, 5.89 m over all; fume extractor about halfway, set off its axis [5] | 256 | 232 from the trunnion, extractor at 100..134, 0.9 u high | |
| Elevation | -9 to +20 degrees [1] | | -8 to +18 | spec |

Layout: driver front right, commander and gunner right, loader left, basket at the turret's rear, steel-reinforced rubber skirts [3]; large sight
housing (EMES 18) right on the turret roof before the commander's hatch, bolted spaced armour on the turret, wedge-shaped cover on the gun
mount, four smoke dischargers a side [1][2]. The roof gun stands at the loader's hatch, left.

## cf_tank_e: T-55AM2B class

| Part | Real | x 43.5 | Built | Note |
|---|---|---|---|---|
| Hull length | 6.04 m, T-55AMV 6.20 m [6] | 263 / 270 | 282, with mudguards and log 298 | hull x 1.07; the log and the front mudguards fill the rest of the box |
| Width | 3.27 m, with add-on armour 3.60 m [6]; 3.37 m [7] | 142 / 157 | 146 | |
| Height | 2.40 m [6][7] | 104 | 102 (turret), 103 (hatch ring) | |
| Ground clearance | 0.425 m [7] | 18.5 | 20 | spec |
| Track on the ground | 3.84 m [8] | 167 | 173 | |
| Track width | 0.58 m [8] | 25.2 | 25.2 | |
| Track centre to centre | 2.64 m [8] | 115 | 114.8 | |
| Links a side, pitch | 90, 137 mm, *estimate* | 5.96 | 90, 6.34 | follows the stretched belt |
| Road wheels | 5, no return rollers, a gap between 1 and 2, sprocket rear [7] | | the same: gap 51.5, others 40.5 | |
| Road wheel diameter | 0.81 m, *estimate* | 35 | 36.8 | |
| Sprocket | 14 teeth, *estimate* ([7] speaks of 13, later 14) | | pitch circle r 13.95 | 14 x 6.26 / 2 pi |
| Gun in front of the hull | 9.00 - 6.04 = 2.96 m [6][7] | 129 | 135 | spec's muzzle |
| Barrel | D-10T, 5.608 m over all, extractor near the muzzle [9] | 244 | 232 from the trunnion, extractor at 200..227 | |

Layout: driver front left, commander and gunner left, loader right with the 12.7 mm gun on his hatch, exhaust on the left fender [7]; "brow"
armour in two horseshoes round the turret's front, thicker glacis, rubber skirts, laser rangefinder over the gun, eight smoke launchers in one
cluster [6][10]. Sources disagree on the cluster's side: right on the Czech tank, left (with a bin on the right) on the East German one [10]. We
build the East German layout.

## Sources

1. armyrecognition.com, Leopard 1A5 fact sheet
2. en.wikipedia.org/wiki/Leopard_1
3. army-guide.com, Leopard 1 (product 152)
4. tankarchives.com, "Leopard tracks" (May 2017)
5. en.wikipedia.org/wiki/Royal_Ordnance_L7
6. inetres.com, T-54/T-55 page
7. en.wikipedia.org/wiki/T-54/T-55
8. a search result that quoted a data table for the T-55's track (width, contact, gauge); the page itself was not opened: treat as weak
9. en.wikipedia.org/wiki/D-10_tank_gun
10. search results quoting modelling and tank-history pages on the T-55AM2B; not opened in full: treat as weak
