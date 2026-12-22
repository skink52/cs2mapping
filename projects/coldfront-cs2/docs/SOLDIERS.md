# Soldiers

AI-generated (Claude) for skink52, 23 Dec 2026. Status: **converted, checked in offline pictures. Not compiled, not seen in game.**
Private server only. Models, textures and pictures stay out of git; everything is in `D:/work/warfare3/soldiers` (this file is the only part in the repo).

West Germany with one US gunner is CT, East Germany with Warsaw Pact tank crew is T. Eight men a side; none is used by mg_monsoon or mg_trenchwarfare.

## Sources

No item states a licence. Only these four may be downloaded (DECISIONS.md, 6).

| Workshop item (Garry's Mod) | Used for | Credits on the page |
|---|---|---|
| 1567521068 East / West German Playermodels | 13 men | community mod for Arma II; Simkas (port), J. Jonah Jameson, Michael Conway, Kryptonite (rigging) |
| 726970352 Gulf War / Cold War American soldiers | `cf_west_gunner` | converted from Simkas' ragdolls |
| 3315559799 Warsaw Pact Tank Crew | `cf_east_crew`, `cf_east_gunner` | models by Kally (item 206717661) |
| 3356290110 Cold War / 90s Russian soldiers | nobody yet (two shop extras in the catalog) | original item 258449023 |

## The cast

Textures: all the model uses (how many only it uses). Model: source DMX + vmdl. Textures MB: a guess for the compiled files, from monsoon's measured 0.53 MB a megapixel; in brackets what this man alone adds.

| Slug | Vertices | Triangles | Materials | Textures | Model MB | Textures MB | Hit cover head / chest / stomach % | Look |
|---|---|---|---|---|---|---|---|---|
| `cf_west_rifle_1` | 10009 | 15529 | 7 | 20 (4) | 1.7 | 9 (1.3) | 96 / 98 / 81 | camouflage cover with net |
| `cf_west_rifle_2` | 10009 | 15529 | 7 | 20 (4) | 1.7 | 9 (1.3) | 96 / 98 / 81 | plain steel helmet |
| `cf_west_rifle_3` | 9407 | 14800 | 7 | 20 (2) | 1.6 | 9 (1.1) | 96 / 99 / 83 | green cover, rolled sleeves, holster |
| `cf_west_rifle_4` | 9686 | 15064 | 7 | 20 (4) | 1.6 | 9 (1.3) | 96 / 99 / 80 | netted helmet, beard |
| `cf_west_support` | 10339 | 16003 | 7 | 20 (2) | 1.7 | 9 (1.1) | 96 / 95 / 94 | pack, beard |
| `cf_west_sniper` | 8365 | 13456 | 7 | 20 (4) | 1.5 | 10 (2.1) | 96 / 97 / 96 | field cap |
| `cf_west_crew` | 7807 | 12606 | 7 | 20 (4) | 1.4 | 10 (2.1) | 97 / 97 / 96 | black beret, rolled sleeves |
| `cf_west_gunner` | 6968 | 10485 | 9 | 21 (20) | 1.2 | 8 (7.6) | 98 / 98 / 93 | US woodland, cap |
| `cf_east_rifle_1` | 9674 | 15172 | 7 | 19 (1) | 1.6 | 10 (0.5) | 99 / 98 / 84 | netted flat helmet, bread bag |
| `cf_east_rifle_2` | 8987 | 14142 | 7 | 19 (1) | 1.6 | 9 (0.5) | 99 / 95 / 82 | plain flat helmet, rolled sleeves |
| `cf_east_rifle_3` | 9595 | 15147 | 8 | 22 (1) | 1.6 | 11 (0.5) | 99 / 98 / 84 | fur collar, gloves |
| `cf_east_rifle_4` | 8843 | 14137 | 7 | 19 (1) | 1.5 | 9 (0.5) | 98 / 98 / 96 | light gear, beard |
| `cf_east_support` | 10474 | 16415 | 7 | 19 (1) | 1.7 | 9 (0.5) | 98 / 95 / 95 | pack |
| `cf_east_sniper` | 8181 | 13122 | 7 | 19 (1) | 1.5 | 9 (0.5) | 99 / 98 / 95 | side cap, fur collar |
| `cf_east_crew` | 6168 | 9574 | 9 | 20 (8) | 1.1 | 8 (2.8) | 96 / 95 / 95 | black padded tank helmet |
| `cf_east_gunner` | 6453 | 9511 | 9 | 20 (8) | 1.2 | 7 (1.3) | 98 / 99 / 96 | sand overall, goggles |

Together: 53 materials, 116 textures (91 megapixels), 141 MB of source, **about 48 MB of compiled textures plus a few MB of models** (guess; monsoon ships 87 MB).

## How they were made

`pipeline.py`, mode shadow (docs/creation/gmod-playermodels.md), from recoloured copies. In order, all in the work folder, `python -I`:
`extract_all.py`, `recolour.py`, `fix_palm.py`, `fix_rhand.py`, `make_catalog.py`, `pipeline.py catalog_coldfront.json --no-download --jobs 2`, `build_addon.py`.

- **Colour:** as shipped the two armies were 5.7 Lab apart. West coats are now green, East coats straw brown: 10 to 14 apart. Tune in `recolour.py`.
- **Left hand of the East Germans** is folded inside out in the item: replaced by the West German's (`fix_palm.py`).
- **Right hand of 11 Germans:** the heel of the palm followed the little finger and flared out in a fist (knife pose). Re-weighted from the West man with rolled sleeves (`fix_rhand.py`).
- **Eyes** stared (pale, small iris): iris 1.2 times larger and darker, whites greyer (`build_addon.py`).
- **Shared once:** `materials/models/player/gmod/cf_shared`. Textures keep their own size, 2048 x 1024 at most (the coats).
- **First-person arms:** every man has his own hands and sleeves (`make_arms.py`).
- **Hit boxes** hang on CS2's own joints. Every region is at or over 80 %.
- **No jiggle bones**, so no cloth crash is expected; `clothcheck.py` must confirm it on the compiled files. **No LODs:** the pipeline makes none, and 6,000 to 10,500 vertices is under a stock agent.

`fpview.py` draws the inside of the arms (its `FRONT = 'cw'` should be `'ccw'`: the meshes, Valve's too, are counter-clockwise). It looked like holes at the wrists.
`fp_sheet.py` in the work folder sets it right. The shared tool is not changed.

## Putting them in the map

1. Copy the contents of `D:/work/warfare3/soldiers/addon` into the content addon.
2. Compile `D:/work/warfare3/soldiers/compile_list.txt` (53 vmat, then 16 vmdl) with resourcecompiler, not from `C:\source1`.
3. `clothcheck.py` on the compiled models: 0 cloth bones expected.
4. A hidden `cf_cache_<n>` prop per model, then the lists in `src/03_cfg_class.js`:

```js
2: { rifleman: ["models/player/gmod/cf_east_rifle_1/cf_east_rifle_1.vmdl", "models/player/gmod/cf_east_rifle_2/cf_east_rifle_2.vmdl",
                "models/player/gmod/cf_east_rifle_3/cf_east_rifle_3.vmdl", "models/player/gmod/cf_east_rifle_4/cf_east_rifle_4.vmdl"],
     sniper: ["models/player/gmod/cf_east_sniper/cf_east_sniper.vmdl"], support: ["models/player/gmod/cf_east_support/cf_east_support.vmdl"],
     crew: ["models/player/gmod/cf_east_crew/cf_east_crew.vmdl"] },
3: { rifleman: ["models/player/gmod/cf_west_rifle_1/cf_west_rifle_1.vmdl", "models/player/gmod/cf_west_rifle_2/cf_west_rifle_2.vmdl",
                "models/player/gmod/cf_west_rifle_3/cf_west_rifle_3.vmdl", "models/player/gmod/cf_west_rifle_4/cf_west_rifle_4.vmdl"],
     sniper: ["models/player/gmod/cf_west_sniper/cf_west_sniper.vmdl"], support: ["models/player/gmod/cf_west_support/cf_west_support.vmdl"],
     crew: ["models/player/gmod/cf_west_crew/cf_west_crew.vmdl"] },
```

The script has no `gunner` key yet. Until it has one, gunners wear `crew` or their class uniform, and `cf_west_gunner` / `cf_east_gunner` are unused.

## Still open

- In game: coat colours under the map's light, eyes, first-person arms, ragdoll, the two sides at 1,500 u.
- The colour margin between the sides is thin. `cf_west_gunner` is 9 from grass and sett (limit 10).
- The seven West Germans show 14 to 18 % of the body outside the hit boxes in the rifle pose (East Germans 11 to 15 %, stock agent 12 %); their hands and forearms stick out most, 45 % crouching.
- Both support men: the chest boxes grew over the pack, so a shot in the pack counts as a chest hit.
- All 13 Germans share one head shape. They differ by face texture, headgear, sleeves and gear.
- No NATO tank suit or flight helmet in the four items: the West crew wears a beret.
- Bayonet and spade stick out at the hip in a crouch. Small West German flags stay on the sleeves.
