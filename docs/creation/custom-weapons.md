# Custom weapons for CS2 (vdata + cs_script, no plugins)

Looking for servers or gun skins? [On a dedicated server, and gun skins](#on-a-dedicated-server-and-gun-skins).

How mg_trenchwarfare's WW1 weapons were made: stock weapon entries overridden in `weapons.vdata`, new models rigged onto the stock weapon skeletons so the
stock animations drive them, and a cs_script that hands out the loadout. Builder: [`tools/weapons/`](../../tools/weapons) (python3 + numpy + Pillow).
Engine facts (viewmodel unreachable from script, Source 2 Viewer dev build for `vdata_c`, server vdata priority):
[cs2-gotchas, models and weapons](../reference/cs2-gotchas.md#models-modeldoc-and-weapons).

The weapon list and status (Lee-Enfield → `weapon_ssg08`, Gewehr 98 → `weapon_awp`, Luger → `weapon_glock`, Colt M1911 → `weapon_hkp2000`, Lewis →
`weapon_scar20`, Mondragón → `weapon_g3sg1`) and the PC folders of that session are a project handover:
[trenchwarfare-cs2 `docs/weapons_handover.md`](https://github.com/skink52/cs2mapping/blob/main/projects/trenchwarfare-cs2/docs/weapons_handover.md). Before the Workshop, the
Gewehr 98 mesh (a "BF1 All weapons" rip) must be replaced ([workshop.md](workshop.md#keeping-it-safe-to-publish-ip)).

## How it works

- `content\csgo_addons\<addon>\scripts\weapons.vdata` overrides stock weapon entries (model, clip, reserve, zoom, damage…). Edited keys:
  `m_szWorldModel`, `m_iMaxClip1`, `m_nPrimaryReserveAmmoMax` (spare mags when `m_bReserveAmmoAsClips`), `m_nZoomLevels/m_nZoomFOV1/2`,
  `m_bHideViewModelWhenZoomed` (scope overlay), `m_bUnzoomsAfterShot`, `m_bHasBurstMode`. Keep `m_szAnimSkeleton` stock. Keep only the
  uncompiled `.vdata` in `scripts\` — a `vdata_c` beside it wins. Hammer compiles the vdata with the map;
  `scripts/build_maps.ps1` does not (no `scripts` folder in its asset list, read 24 Dec 2026): run `resourcecompiler -f -i` on the file itself.
- cs_script (`ww1_weapons.js`) hands out the loadout per team (T: awp+glock, CT: ssg08+hkp2000) and strips other rifles/pistols every 0.25 s.
  cs_script cannot change viewmodels or vdata subclasses — one entity class = one model, which is why two classes are used per slot.
- Each custom model is the stock weapon's ModelDoc vmdl (from the S2V export) with the mesh, hull, mag and anim file paths swapped, muzzle
  attachment and hitbox recomputed. The mesh is rigged to the stock skeleton (`weapon` → `weapon_offset` → `clip|magazine`, `slide|rail`
  → `bolt|bolt_action`, `trigger`, `hammer`, `ag1_hand_r`) so the stock shoot/reload/dropped/inspect animations drive bolt, trigger, mag.
  Weapon models sit at the hand via `weapon_offset`; bone positions are fixed by the stock anims, so the mesh is moved to the bones, not vice versa.
- Known limits: first-person hand placement comes from the arms animation (can't fix per weapon); the Luger's toggle translates like a slide;
  the Gewehr has an internal mag so its reload shows an invisible stub mag.

## Builder

`python build_weapon.py <cfg>.json` → `<out>/models/weapons/ww1/<name>/` (vmdl, `_body.dmx`, `_hull.dmx`, `_mag.vmdl` + mesh/hull, copied stock
anim DMX) plus `<name>_debug_side/top.png` overlays against the stock mesh. For GLB inputs it also writes one vmat per glTF material with the
embedded textures; for FBX use `material.py` separately. `preview.py <name>` renders flat-shaded checks.

Config keys (see `lee.json`, `gewehr.json`, `luger.json`, `colt.json`): `name`, `sub` (model folder, e.g. `models/weapons/ww1/lee_enfield`),
`out` (output root; required), `fbx`/`glb`, `flipv` (FBX only: flip V once more; default off), `flip_green` (DirectX → OpenGL normal maps), `texsize` (default 2048), `scale`, `axes` (permutation so the muzzle is +X, e.g.
`zxy` for these FBX, `Yxz`/`XYz` for the GLBs), `stock` + `stock_prefix` (`weapon_snip`/`weapon_pist`), `shift_wo` (offset that puts the
mesh into weapon_offset space — align bolt/bore axis `bore_wo`, bolt handle, trigger and grip to the stock bone/vertex positions printed by the
analysis), `part_bone`/`part_bone_idx`, `rules` (box selections of faces or whole components → bone; `mag:true`; `drop`; `move`/`rot180z`
for reassembling display models), `mag_parts`, `part_moves`, `drop_parts`, `double_sided` (every face added again reversed with
flipped normals, for source meshes modelled on one side only; the vmat flag `F_RENDER_BACKFACES` compiled but left a 1.6 Galil
viewmodel see-through), `mirror_missing` (`plane_y`, `band`, `tol`: sideways faces within `band` of the centre plane with no
partner across it get a mirrored copy, for half-shell meshes whose near side was never modelled: the 1.6 Galil), `boxes` (generated geometry), `scope` (`style` allied|axis,
`x0`, `y`, `y_post`, `mounts`, `clear` — seats itself on the receiver and clears the lifted bolt handle automatically).

Modules: `fbxparse.py`/`fbxmesh.py` (binary FBX 7.4), `glbmesh.py`, `dmx.py` (binary DMX 9 / model 22 read+write, byte-exact round trip),
`dmxmodel.py` (mesh/hull DMX in S2V layout), `hull.py` (convex hulls, ~50 verts — the full mesh as a hull crashed on weapon drop),
`scope2.py` (period scopes: lathe profiles, turrets, lens ends, bracket mounts), `weather.py` (procedural weathered steel/brass textures),
`material.py` (csgo_complex vmat + texture export).

## Conventions learned the hard way

- UVs: the builder brings every source to a bottom-left V convention (`glbmesh.py` flips glTF's top-left V on load) and flips once when writing DMX
  (DMX texcoords are top-left). Leave `flipv` off for FBX: an extra flip caused the "textures misaligned" report.
- Normal maps: Source 2 wants OpenGL (Y+). Both FBX texture sets were DirectX → green flipped; glTF ones are already OpenGL.
- Enable `F_METALNESS_TEXTURE 1` in the vmat when a metalness map exists.
- Physics hull = small convex hull, never the full mesh. Pistol mag models have no skeleton; sniper mags have a `clip` bone.
- Model refs in vdata use `resource_name:"models/…vmdl"`; mesh material paths are addon-root relative (`materials/models/…vmat`).
- A stock gun without a magazine model (the shotguns) builds without one: no `_mag` files, mag pieces stay on `weapon_offset` (5 Dec 2026, the 1.6 M3 / XM1014).
- Compile the `_mag.vmdl` on its own: the weapon vmdl names it only in an animation event (`AE_CL_EJECT_MAG`, `magazine_model`), so
  `resourcecompiler -i <weapon>.vmdl` compiles the weapon, its vmats and textures but not the magazine (mg_trenchwarfare step 11).
- **Did the new `weapons.vdata` really get in?** Decode the compiled file and compare it with the source. Searching the `_c` for a gun's name proves nothing: its strings are compressed.
- **A model belongs to the skeleton it was rigged on.** Put on another weapon class it still loads, and comes apart, because that class's animations move other bones. When a gun changes its class, compare the model's skeleton with the class it goes on, and
  ship script, vdata and models as one build (mg_trenchwarfare, 23 Dec 2026; worked out from the files, not seen in game).
- Licence-clean sources without a Sketchfab login: Objaverse 1.0 (`allenai/objaverse` on Hugging Face) holds CC-licensed Sketchfab GLBs
  with per-object licence and author (also in the GLB's `asset.extras`). Read the model's page anyway: a CC BY label does not prove
  the uploader made it ("I did not do the modelling for this item"), nor that it isn't a copy of a game's design. Fit, compare and
  scale-check with `tools/weapons/compare.py` (mg_trenchwarfare `docs/ASSETS.md` "Weapon replacements (step 11)").

## On a dedicated server, and gun skins

**Tested on 26 Dec 2026** (mg_monsoon, unlisted Workshop item, CS2 1.42.0.2, local dedicated server, two PCs; the second player had only the map, no other files). Both players saw everything below in their own hands.

| Way | Result |
|---|---|
| **The map's own `scripts/weapons.vdata`**, packed in its Workshop file, no plugin for the guns | works: each player's game reads it from the map. Own models in first person, third person and reload |
| **A server plugin sets the model**: `SetModel` on the weapon in the same tick in which it is given to the player | works, also where the vdata names another model: a rifle whose vdata says M14 was an M16A1 in the player's hands. The model must be loaded when the map starts (precache) and be in a file the player has, for example the map |
| `SetModel` on a gun that is already held | changes it in the world, not in its owner's hands. Give a fresh gun |
| Setting one of **CS2's own** weapon models that way | no gun visible at all (tried with the SG 553). So a server can't hand back the stock look of a gun this way |
| A model made for **another gun's skeleton** | shows, but its parts don't move (the magazine stayed in during the reload). Keep model and weapon class on the same skeleton |

Which one to use: the vdata alone is enough when the map is all that changes guns. Another addon on the server with its own `weapons.vdata` can take priority over the map's; one server showed CS2's stock guns on mg_trenchwarfare (cause not
confirmed). There the plugin way is the safe one, and it can be used together with the vdata. The gun's numbers (damage, magazine, rate of fire) are in the vdata too, or the plugin sets them.

**Skins are material groups in the gun's own model**, not CS2 paint kits:

```
{
	_class = "MaterialGroupList"
	children =
	[
		{
			_class = "DefaultMaterialGroup"
			remaps = [  ]
			use_global_default = false
			global_default_material = ""
		},
		{
			_class = "MaterialGroup"
			name = "camo"
			remaps =
			[
				{
					from = "materials/models/weapons/my/rifle.vmat"
					to = "materials/models/weapons/my/rifle_camo.vmat"
				},
			]
		},
		{
			_class = "MaterialGroup"
			name = "gold"
			remaps =
			[
				{
					from = "materials/models/weapons/my/rifle.vmat"
					to = "materials/models/weapons/my/rifle_gold.vmat"
				},
			]
		},
	]
},
```

- **Switch:** the entity input `Skin` with the group's number (0 = as issued, 1 = `camo`, 2 = `gold`) on the weapon, from cs_script or from a server plugin. It works on a gun that is held: first person, third person and the magazine change at once.
- **Order:** new groups go at the end, so that saved numbers keep their meaning. Give the magazine's model (`_mag.vmdl`) the same groups.
- **Size:** colour, roughness and metalness per skin; normal map and occlusion are shared. About 7 MB a skin with 2048 px textures.
- **Who owns a skin** is the server's business: [map hooks](map-server-hooks.md#one-shop-on-the-server) shows how a map and a server plugin talk to each other.
- **Valve's rules:** use your own models and your own textures only. Never copy or imitate CS2's paint kits, knives or gloves, and don't give players items they don't own: the penalty is a ban of the server's login token
  ([Steam Support](https://help.steampowered.com/faqs/view/07AF-502E-A104-BD4B)).

Worked example: [mg_monsoon's guns](../../projects/monsoon-cs2/docs/WEAPONS.md).

## Also learned (from the weapons chats)

- cs_script can't reach the viewmodel (no `*viewmodel*` class exists at runtime); `CSWeaponBase.SetModel` on a held gun only changes the third-person/dropped model and fails
  silently on a model that isn't loaded. In the very tick of `GiveNamedItem` it shows in the hand as well (in-game verified 26 Dec 2026, listen server and dedicated server): one class, a gun for each side.
- Decompiling `scripts/weapons.vdata_c` needs the Source 2 Viewer **dev build** (release builds throw "Unknown KVType … 26"); use Decompile & Export.
- One entity class = one model: vdata has no per-team model key and scripts can't hand out vdata subclasses, so per-team rifles use two classes, or one class and `SetModel` in the tick of the hand-out
  (`weapon_ssg08` → Lee-Enfield, `weapon_awp` → Gewehr 98 with every SSG08 gameplay stat copied into the AWP entry: damage, armour ratio, penetration,
  range modifier, cycle time, spread/recoil, move speed, price, kill award). `m_bHasBurstMode` turns burst off (Luger on the Glock entry).
- Without vdata, a magazine size can be emulated by counting `OnGunFire` and strip + regive (the HUD still shows the old count).
- A server's own vdata addon takes priority over a map's.
- **First-person grip** (mg_trenchwarfare, 2 Dec 2026): the hands follow the stock arms animation, which closes the right hand round the
  stock weapon's own grip (the SSG 08's vertical pistol grip reaches z -7.2 in weapon_offset space, `ag1_hand_r` at -4.5). A straight-wristed
  rifle has to sit low enough that its wrist is in that hand: compare the cross-sections (`compare.py built` prints the bounds) and move the
  mesh, not the bones. The Lee-Enfield needed 1.5 u down.
- **CS2 draws many of its guns larger than life:** Glock 108 %, P2000 109 %, SSG 08 119 %, AWP 115 %, SCAR-20 100 %, G3SG1 99 % (lengths measured in the compiled models, 24 Dec 2026; the real lengths are from general knowledge, not looked up). A pistol at its
  true size looks about a tenth too small beside them; one was called too small after a game.
- **A straight wooden wrist in a pistol-grip hand:** even with the wrist at the right height, palm and thumb root sink about 0.7 u into it and the last two fingers close on air below it (four rifles in the stock glove, rendered offline). It hardly shows at idle, but it
  does when the weapon is inspected. What helped (25 Dec 2026, in-game verified): bend the wrist itself, lower, slimmer and a little to the thumb's side, and let the stock rise again behind the hand; 0.7 u became 0.2 to 0.4
  (`projects/trenchwarfare-cs2/tools/bend_wrist.py`: a smooth bend fitted against a distance field of the hand, on all LODs). Let screws, tangs and the butt plate move with the wood, and hold the wood still where it carries the receiver. Judge the fit with a **stock** hand first, so a fault of the hand is not taken for one of the gun.
- **Lathe winding**: `scope2.lathe` faces outward only when the profile runs along +x; a profile written backwards (as the rear lens lip
  was until 2 Dec 2026) is inside out and invisible from outside.
- **Iron-sight zoom** (Lewis/Mondragón, mg_trenchwarfare plan): 1 zoom level, FOV ~55, `m_bHideViewModelWhenZoomed false` (no scope overlay). Once vdata sets the
  magazine sizes, the script's `RIFLE_MAG` emulation goes.
- **Swapping weapons in a slot from script:** SHIFT+E or `!swap` toggles the streak weapon and the scoped rifle, keeping ammo (mg_trenchwarfare).
- Moving the weapons into another addon: copy `scripts/weapons.vdata`, `scripts/ww1_weapons.js`, `models/weapons/ww1`, `materials/models/weapons/ww1` into its
  content root and add a `point_script` for the js (mg_trenchwarfare used a `copy_ww1_weapons_<addon>.bat`).

