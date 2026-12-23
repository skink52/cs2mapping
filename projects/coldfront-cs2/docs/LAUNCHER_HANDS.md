# The four launchers in CS2's hands

23 Dec 2026. The Panzerfaust, RPG-7, Stinger and Strela exist as CS2 weapons, on the hands of four stock guns. **Everything here is simulated**: Valve's own clips, arms and agents,
decoded from the installed game and drawn with our own renderer. Nothing was compiled or seen in CS2.
Units are Source units. **Model frame** = the launcher's own axes (origin in the fist, x forward, y left, z up). **Gun frame** = the bone `weapon_offset`.

## What is built
Folder `D:/work/warfare3/models/aa_hand/addon` (this PC only: it holds Valve's clips and vdata, never in git). It is laid out like a content addon.

| | Panzerfaust `cf_at_w` | RPG-7 `cf_at_e` | Stinger `cf_aa_msl_w` | Strela `cf_aa_msl_e` |
|---|---|---|---|---|
| **Stock weapon** | **`weapon_ump45`** | **`weapon_mp9`** | **`weapon_xm1014`** | **`weapon_sg556`** |
| Why this one | upright left fist 11 u ahead, where the front grip is | two upright fists about 5 u apart, like the two handles | cupped left hand under the grip box, strong kick | cupped left hand under the battery can |
| Right hand holds | pistol grip | the REAR handle, with the trigger | pistol grip | pistol grip |
| Left hand holds | front grip | the FRONT handle | grip box, x 7.4 to 15.6 | battery can |
| Model `models/cf/<name>/<name>_hand.vmdl`, triangles | 7,956 | 7,615 | 6,027 | 6,700 |
| Move (x, y, z), baked into every vertex | (-2.81, 0.19, -3.33) | (2.71, 0.19, -4.56) | (-3.29, 0.19, -3.79) | (-3.36, 0.19, -3.08) |
| `muzzle_flash` in the gun frame | (10.89, 0.19, 1.87) | (8.51, 0.19, 0.34) | (16.51, 0.19, 1.01) | (14.84, 0.19, 2.12) |
| Rear end of the tube, gun frame (for the backblast) | (-25.81, 0.19, 1.87) | (-28.89, 0.19, 0.34) | (-43.29, 0.19, 1.01) | (-43.76, 0.19, 2.12) |
| `weapon_holster_center` in the gun frame, x (y and z as stock) | -6.0 (stock -1.2) | -9.0 (stock -1.1) | -21.0 (stock 0.8) | -21.0 (stock -0.4) |
| `m_vecMuzzlePos0` (vdata) | (32.69, -5.13, -2.02) | (26.06, -4.78, -0.88) | (34.69, -4.28, -2.22) | (32.16, -5.09, -1.49) |
| Texels per unit: whole model / near the eye | 48 / about 100 | 50 / about 90 | 39 / about 70 | 45 / about 80 |

- **Two models of each launcher.** The rack, pick-up and empty props keep their own origin and `root` bone (`models/aa/build.py`). The hand-held one is a second `.vmdl` that shares their material.
- Bones, skeleton reference, body group `body` (`body_hd`, `body_legacy`, `body_hidden`), five animations, attachments and `weapon_metadata` are the stock gun's. All our vertices hang on `weapon_offset`.
- **No sling and no buckle on the hand-held models**, only their eyelets: the slack sling of the rack props ran through the holder's arms (up to 46 % of it, 2.2 u deep). The rack and pick-up props keep theirs. In `tubes.py`: `slung()`, switched off by `bare`.
- Physics: one convex hull of 16 corners. A full-mesh hull crashed a server when a weapon was dropped (an earlier map). The file is laid out as Valve's and Trench Warfare's: no joints, a mesh without a name, the gun's own surface (`$WeaponSMG`, `$WeaponShotgun`, `$WeaponRifle`) as material.
- Taken out: magazine and shell-case events, the magazine model, sticker and charm markup. A player's own StatTrak counter, name tag and charm are moved inside the tube, so they should not show (untested; a charm hangs down and could stick out below).
- When not in the hand the tube hangs on the back (`primary`), not on the chest as an SMG does. The point that lies on the back is moved toward the middle of the tube: at the stock guns' place the Stinger and Strela stood 20 u over the head.
- No LODs in the hand-held model, as in Valve's guns.
- The round is part of the model: after the shot it stays in the front of the tube until the script takes the weapon away (0.9 s after the last round; between two rockets of a class launcher it never leaves).

### Build it again
```
python models/aa/build.py                 # props, materials, parts.json (AA_CACHE = a cache folder)
python models/aa/handheld.py              # hand-held models, materials, scripts/weapons.vdata, compile_list.txt, handheld.json
```
`handheld.py --stock <folder>` needs the four stock guns and `scripts/weapons.vdata` as Source 2 Viewer writes them (now in `D:/work/warfare3/models/hands/stock`).

### Into the addon
1. Copy `addon/` into the content addon. Compile what `compile_list.txt` names: the four materials, then the four models, then `scripts/weapons.vdata`.
2. Keep only the uncompiled `scripts/weapons.vdata` in the content folder. It is compiled with the map.
3. **After every CS2 update** extract the stock files again and run `handheld.py` again.

## weapons.vdata
An addon's `scripts/weapons.vdata` **replaces the whole stock file**, so ours holds all of Valve's weapons. Only four are changed, and only in these keys:
`m_szWorldModel` (one model for first and third person), `m_vecMuzzlePos0`, `m_iMaxClip1` 1, `m_nPrimaryReserveAmmoMax` 0, `m_bIsFullAuto` false (all four are true in stock), `m_nDamage` 0,
`m_nNumBullets` 1, `m_flMaxSpeed` 200 for both values, `m_nTracerFrequency` 0 and `m_flRange` 1 (no tracer and no bullet mark beside our rocket; 49 stock weapons have tracer 0, the shortest stock range is 120). `weapon_sg556` also: `m_nZoomLevels` 0 and `taxonomy.aimsight` removed, so it cannot zoom.

**Risk: the dedicated server.** Trench Warfare's `weapons.vdata` worked on a listen server but was not applied on the manager's dedicated server; why was never confirmed.
If that happens here, players see a stock UMP, MP9, XM1014 and SG 553 with full magazines (the script refuses their damage). The way out used there: the server plugin precaches the models, sets them on spawn and sets the numbers.
A server addon with its own `weapons.vdata` also beats the map's.

Left as stock: the shot sounds. The script plays its own rocket sound, and the stock gun's shot will be heard with it. To silence it, point `m_aShootSounds` of the four at a silent event of the addon (gotchas: "A weapon sound replaced by overriding").

## What the script needs
`src/07_cfg_weapons.js` already has it (checked 23 Dec):
```js
  WEAPON: { at: { w: "weapon_ump45", e: "weapon_mp9" }, aa: { w: "weapon_xm1014", e: "weapon_sg556" } },
```
`laClass` in `45_launcher.js` is built from it, and both comments are correct. One line is still wrong, in `docs/SCRIPT.md` (file table):
```
| `weapons.vdata` | ump45 (AT west), mp9 (AT east), xm1014 (AA west), sg556 (AA east): our models, 1 round, damage 0, speed 200, no reload, no zoom |
```
- The Panzerfaust is 2 u longer at the rear, so its place in the rack moved up by 2 u. `parts.json` (`cf_rack`, `slots`) has the new values: build racks from it, and copy the rebuilt props from `models/aa/out`.
- The rack and pick-up props stay `models/cf/<name>/<name>.vmdl` and its `empty` and `racked` forms. The script never names a `_hand` model and never calls `SetModel` on a weapon.
- The server's shop must not sell these four weapons on this map: they would show up as launchers.
- The rocket starts at the eyes, so its path does not change.

## How well it fits (simulated)
Share of the glove inside the metal, and the deepest point in units. The seven stock guns in the same test: right hand 6.6 to 15.4 %, up to 0.65; left 1.5 to 8.7 %, up to 0.47.

| | Right hand | Left, first person | Left, third person | Crosshair clear by, idle / firing | Head / collar into the tube |
|---|---|---|---|---|---|
| Panzerfaust | 10.7 %, 0.55 | 7.6 %, 0.46 | 5.8 %, 0.42 | 176 / 163 px | 0.6 / 0.8 |
| RPG-7 | 7.9 %, 0.45 | 12.6 %, 0.52 | 6.9 %, 0.53 | 168 / 159 px | 0.6 / 1.0 |
| Stinger | 7.5 %, 0.57 | 4.0 %, 0.30 | 18.0 %, 0.62 | 105 / 105 px | 1.4 / 1.3 |
| Strela | 10.5 %, 0.55 | 10.2 %, 0.54 | 3.6 %, 0.35 | 162 / 161 px | 1.4 / 1.5 |

The whole finished model is in this test; nothing is left out. The figures scatter by a few tenths of a percent from run to run.

**Put away on the back** (our soldiers, height over the ground of the tube's top, before 23 Dec -> now; the helmet's top is at 68 to 70 standing, 52 to 53 crouched):

| | Pistol in hand, standing | Pistol, crouched | Lower end, standing / crouched |
|---|---|---|---|
| Panzerfaust | 73.7 -> 69.2 | 60.0 -> 56.6 | 23.6 / 21.0 |
| RPG-7 | 77.3 -> 69.9 | 63.2 -> 57.5 | 22.1 / 19.9 |
| Stinger | 92.1 -> 71.8 | 74.2 -> 58.8 | 14.8 / 13.5 |
| Strela | 91.0 -> 71.9 | 73.1 -> 58.6 | 16.1 / 14.4 |

At most 0.5 % of the body touches the tube, up to 1.3 u deep (knife pose); the ground is never reached. Not simulated: running, jumping, and the spring of the bone it hangs on.


- The pistol grips are now deeper than they are wide. Before 23 Dec their section was turned by 90 degrees. With the new grips 1 to 3 % less of the right hand is inside the metal.
- The left hand does not move on the gun while firing. The camera never cuts the tube in any frame of idle, draw, fire, reload or inspect.
- The triggers lie where the stock triggers are, within about 0.3 u (the xm1014 has no trigger bone; judged from its mesh).
- **The project's soldiers in third person:** in our viewer their drawn hands sit 1.4 to 1.8 u below CS2's hand joint, so the fists hold the grips low, and on the Stinger and Strela the left hand is seen under the grip box and battery can, not on it. It is the same with an AK-47, so it belongs to the bodies, not to the
  launchers. All 16 bodies have it except `cf_west_gunner` (0.0). In first person their hands look right on the grips (seen, not measured).
- **The helmets too:** the East helmet's rim comes through the RPG-7 and the Strela on the outer side (`w_zoom.jpg`), and up to 1.8 u of launcher is inside our soldiers. Moving the tube would take it out of the hands.
- RPG-7, decided by skink52 on 23 Dec: the outline of the photographs, with the trigger on the rear handle. On a real one the right hand is on the front handle; CS2's left hand is always in front.

## Test in CS2
Compile **one first: the Panzerfaust on `weapon_ump45`**. With a second player watching:
1. In the hands at all, in first and third person? If it hangs beside the hands or at the feet, the bones are wrong.
2. Both fists on their grips: standing, crouched, running, on a ladder, aiming 60 degrees up and down.
3. Fire once: one `OnGunFire`, one rocket, no second shot, no zoom, no shell case, left hand still. No tracer, and no bullet mark on a wall 2 u and 200 u ahead. Magazine shows 1, then 0.
4. **Drop it** (G), let the other player pick it up, die with it, end the round. Nobody may crash.
5. The second player sees our model, not a UMP.
6. Third person: how bad is the tube in the cheek? Put it away (knife, pistol, grenade; standing, running, crouched): does it hang on the back as in `b_back.jpg`?
7. **A player with his own skin and charm on the UMP-45 takes the Panzerfaust.** A skin's pattern would land wrongly on our texture layout, a charm could hang out below. If either shows, the server plugin has to give these four classes without inventory items.
8. **On the dedicated server**, before anything is announced: do 1, 3, 4 and 5 again. Then the other three, one at a time.

## Stays unknown until then
- Whether the compiler takes the models, and whether the vdata reaches the dedicated server and every client.
- CS2's aim and movement layers and any hand correction it adds; bots holding one; what a client predicts with a clip of 1.
- Whether a player's own skin or charm is put on our models (test 7), and whether a range of 1 changes anything besides the bullet.
- How our paint looks in CS2's light, and how loud the stock shot is next to our rocket sound.
- Known limits: no stock reload loads a rocket at the front, and the script never starts one. In third person the tubes stay 0.6 to 1.5 u in cheek and collar.

Pictures (this PC only): `D:/work/warfare3/models/aa_hand/renders/` - first person `j_`, close from 12 u `c_`, fire, draw, reload and inspect `a_`, third person `w_`, on the back `b_`. Measurements before the build: `D:/work/warfare3/models/hands/MEASURE.md`.
