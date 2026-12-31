# GMod player models in CS2

How a Garry's Mod workshop player model becomes a working CS2 player model (CS2's own animations, hit boxes, ragdoll, weapon attachments,
first-person arms), unattended and repeatable. Tools: [`create/playermodels/`](../../create/playermodels/README.md). Background on the
CS2 agent template: [models.md, Player models](models.md#player-models).

## Workflow

### Current process (read this first)

**Convert in mode `shadow`, through `pipeline.py`. Nothing else is current.** Shadow (16 Dec 2026, skink52: "shadow is clearly
superior") skins the model to `gm_` joints that follow CS2's own skeleton through constraints, keeps its jiggle chains as `gmJ_` joints,
and puts the hit boxes on CS2's own joints with the 95% / 80% cover (17 Dec). It is the default of `pipeline.py` and, since 18 Dec 2026,
of `gmod2cs2.py` and its `convert()`; every model in the release is built this way. The steps: the workflow below, then the
[shadow skeleton](#shadow-skeleton-trial-mode-shadow-15-dec-2026-compiled-not-seen-in-game) and jiggle sections for what it writes.

**Deprecated, do not use for new models:** modes `rigid`, `own`, `ownall`, `ownarms`, `warp`, `fit` and `gmod`, `PM_MODE=catalog`
(each catalog item's old `"mode"` key) and `gmod2cs2.py --fit / --own`. They are the pre-shadow history, documented below only so old
builds can be understood and reproduced. Since 18 Dec 2026 the converter and the pipeline stop with an error in any of them unless
`PM_ALLOW_DEPRECATED=1` is set, which is for reproducing an old build on purpose, never for a release.

**Before a release, run `clothcheck.py` on the compiled models** and read [Cloth crash](#cloth-crash) below: jiggle chains compile to
cloth bones, and a model with even one of them can crash other players' games when it is set on a dead player (tested 18 Dec 2026).

```
SteamCMD (anonymous)          fetch.py            pick in catalog.json          pipeline.py --compile
workshop_download_item 4000 -> .gma/.bin -> extract -> scan: every .mdl ->  slug + mdl  -> convert -> previews -> resourcecompiler -> report
```

1. **Find candidates.** `browse.py catalog.json` lists the Workshop items tagged Model that aren't in the catalog yet (top rated over
   7/30/90/365 days, plus "playermodel" searches: top rated, trending, most subscribed; the browse pages embed their item list as JSON).
   Keep humanoid player models on the **ValveBiped** skeleton (`player_manager.AddValidModel` in the item's lua), human proportions,
   materials inside the item. Add the picks to `catalog.json` (`chosen` false, `looked_at` <batch>) before the scan.
2. **Download + scan** (`fetch.py catalog.json --scan --suggest`; `--suggest` applies step 3's rules and lists the passing models per item). For each item it lists every model with: registered name, ValveBiped yes/no, height,
   head-joint height, **scale** (CS2 head joint 70.8 u / the model's), vertex count, VMTs and colour VTFs missing from the item.
3. **Choose** (edit `catalog.json`: `chosen`, `slug`, `mdl`; `skin`, `bodygroups`, `depends` if needed). Rules that worked for batch 1:
   - scan scale (CS2 head joint / the model's) 1.0-1.15. HL2-sized GMod humans (head joint 64.6 u) read 1.096; under 0.9 or over 1.3 is not
     CS2-sized (a 43 u cartoon read 2.2). The converter's fitted uniform scale comes out lower (about 1.04): it fits all the joints, not the head.
   - nothing in `missing_vmt` / `missing_vtf`. **Base-game materials:** many GMod models use Half-Life 2's or CS:S's own textures (citizen
     faces, the skeleton, CS:S terrorists). SteamCMD's anonymous Garry's Mod dedicated server (app 4020, 6.5 GB) ships them in
     `sourceengine/` (hl2_textures, hl2_misc, content_hl2, content_cstrike); `vpk.py` extracted their `materials/` (3.1 GB) to
     `<work>/basegame/`, which the scan and the converter search last (`fetch.paths` key `basegame`, env `PM_BASEGAME`).
   - vertex count: CS2 agents are ~20-40k. Under ~100k is fine; the 270k-300k RE Requiem soldiers were left for a decimation pass.
   - skip `c_arms` / `_vm` / `_hands` models (first-person arms come from the CS2 template), `_npc` / `_ragdoll` duplicates.
   - batch 4's rejects, worth spotting before converting: **capes and coats on their own bones** (Batman Arkham City: CS2 has no such
     bones, so the cape stays on its bind position and stretches into a sheet behind the model); **HL1-style rigid low-poly** models
     (under ~1k vertices, one bone per part: fists and limbs fold, as hlew_security showed); models that need **CS:S or HL2 textures**
     beyond the eyes and mouth (`t_arctic`, `t_guerilla`, citizen `*_facemap`: the PC has no CS:S/HL2 VPKs).
4. **Convert** (`pipeline.py catalog.json --compile`), then look at `preview/contact_sheet.png`, each `<slug>_bind.png` / `_posed.png`, and
   **`<slug>_hands.png`** (hands in CS2's pose, wrists bent back): broken fingers or a hand through the cuff are the failures to catch.
   Small pokes are acceptable; a wrung finger or a folded wrist is not.
5. **In game:** compile the addon (the pipeline already compiled the vmdls), put one hidden `prop_dynamic` per model in the map so it's
   precached, and `pawn.SetModel("models/player/gmod/<slug>/<slug>.vmdl")` from cs_script (see [models.md](models.md#player-models) step 8).
   On the minigames server (slime-mg-gm) the shop precaches and sets them; its test `tests/run.py --no-restart --only none --gmod-models`
   puts every compiled model on bots that fight on ar_shoots (8 models a round plus 2 stock-agent control bots) and checks from the game
   log that each model goes on, takes hits by hitgroup and logs no errors. Run it after each batch. What it can't see: textures,
   first-person arms, ragdoll looks (a client).

## How the conversion works

> **Deprecated method.** This section describes the pre-shadow conversion (modes `rigid`, `own`, `fit`): the mesh moved onto CS2's
> bind pose. It is kept as history; new models use mode `shadow` ([Current process](#current-process-read-this-first)). Parts still in use by
> shadow: orientation and floor, materials, the template, ragdoll values.

The CS2 animation graph drives one fixed skeleton (`worldmodel.vnmskel`), so the mesh has to be moved onto that skeleton's bind pose; the
skeleton can't be changed to fit the mesh. Method from `projects/cs21.6/tools/models.py` (1.6 player models), extended to skinned meshes:

- **Orientation and floor.** The source is turned about Z so its toes point +X (CS2 agents face +X; this batch's models faced +Y, turned 90°),
  and its lowest vertex goes to z = 0.
- **No stretching (default, `rigid`).** The model keeps its own proportions: one **uniform** scale, nothing else changes size. Each ValveBiped
  bone's piece of the mesh is only *turned* so the bone points along the matching CS2 bone (GMod reference pose -> CS2 A-pose), and stays joined to
  its parent at its own length (forward kinematics down the model's own skeleton). The uniform scale is the least-squares fit of the model's
  joints to CS2's (about 1.04 for HL2-sized humans), the horizontal offset likewise; the feet stay on the floor. A vertex with several weights
  blends its bones' turns, so joints stay closed. Pelvis, spine, neck and head aren't turned at all (upright as modelled).
  - The cost: the model's joints don't sit exactly on CS2's. Batch 1: limbs about 2 u off, head and pelvis about 4 u (CS2's skeleton has a longer
    torso and neck than GMod's). CS2 bends the mesh about its own joints, so elbows, wrists and the neck bend a little off the model's creases.
    The report lists every joint's offset (`joint_offsets`).
  - **Arms and hands go onto CS2's pivots.** With the whole-body fit alone, hands sat 2-3 u off CS2's hand and finger bones: fine in the bind
    pose, wrung apart as soon as CS2's pose curled the fingers (finger bones are ~1.5 u long, so a 2 u pivot error throws a finger across the
    hand). So each arm is moved as one rigid piece until its shoulder sits on CS2's `arm_upper`, and the hand with its fingers goes onto CS2's
    wrist, scaled uniformly (`hand_scale`, 0.8-1.25, batch 1 ~1.0) so its middle knuckle meets CS2's. Finger joints then land within ~0.5 u;
    the forearm absorbs the ~1 u left over (its wrist end follows the hand by the skin weights). Check hands in `_posed.png`, not `_bind.png`.
  - **Wrist blend.** GMod sleeve cuffs are weighted to the forearm only, so a hand bent back (palm under a rifle barrel) pushed through the cuff.
    The last 3 u of the forearm, cuff included, now follow the hand, rising to 60% at the wrist (`WRIST_BLEND`); the cuff lifts with the hand
    (checked bent back 55° and 75°).
  - **Torso recentred.** GMod chests sit 2-3.5 u further forward on the spine than a stock agent's (chest centre +2 to +3.3 u vs -0.35 u),
    which put CS2's hand poses inside them. The upper torso moves back as one piece until its chest is centred like the agent's (`spine1` half
    way, so the waist shears gradually); legs stay, arms are re-seated after. Batch 1: 0.1-3.7 u.
- **Fit warnings** (report `warnings`, batch status `WARN`), measured against the template's own (stock-agent-shaped) body:
  chest front more than `CHEST_WARN` 4 u further forward than the agent's (armour bulk, can't be fixed without reshaping); in CS2's preview pose a
  wrist more than `HAND_WARN` 3 u behind the chest surface (hand inside the torso; fine models read 0 to -5); an arm or leg joint more than
  `LIMB_WARN` 6 u from CS2's (a rig that doesn't match); finger segments' skin centred more than `FINGER_WARN` 1.8 u off their CS2 finger bones
  (median; fine models 0.4-1.7, the old pivot bug ~2) - a hint to look at `_hands.png`, not a verdict. Batch 1: SWAT and V.A.R.T. warn (chest +5.8 / +5.2, right hand 3.8 / 3.5 u in).
  - `--fit` (old method, `mode='fit'`): pieces stretched along the bone to CS2's bone lengths and placed on the CS2 joints. Joints match exactly,
    but against the uniform scale it shortened the arms and legs 8-12% and stretched the upper chest and neck 1.5-1.65x (tall collars). Not used.
  - **Hands** are turned with a frame (knuckle direction + index-to-pinky line) so palms face where CS2's do; the **forearm** twists gradually
    from 0 at the elbow to the hand's roll at the wrist, so there's no candy-wrap at either end.
  - **Fingers** follow their CS2 finger bones (relaxed curl), rolled with the palm; the thumb with the palm normal.
  - **Feet** keep their soles flat: they only turn about Z toward CS2's toe direction.
- **Bone map.** `Bip01_Pelvis → pelvis`, `Spine, Spine1, Spine2, Spine4 → spine_0..3`, `Neck1 → neck_0`, `Head1 → head_0`,
  `L_Clavicle/UpperArm/Forearm/Hand → clavicle_L/arm_upper_L/arm_lower_L/hand_L`, `L_Thigh/Calf/Foot/Toe0 → leg_upper_L/leg_lower_L/ankle_L/ball_L`,
  `L_Finger0..02 → finger_thumb_0..2_L`, `Finger1x/2x/3x/4x → index/middle/ring/pinky`. Helper bones (`*_Bicep`, `*_Ulna`, `*_Wrist`, `*_Elbow`,
  `*_Trapezius`) move with their main bone; anything else (jiggle bones, accessories) follows its nearest mapped parent and is listed in the report.
- **Weights.** Up to 3 per vertex (CS2's limit, as in VVD). Weight on `arm_upper_*`, `arm_lower_*`, `leg_upper_*` is spread along the CS2
  twist chain (`*_TWIST`, `*_TWIST1`) by the vertex's position along the bone, like the stock agents.
- **Low-poly limbs: twist split.** A limb with vertex rings only at its ends (a two-ring forearm: elbow ring and wrist ring) flattens into a
  twisted ribbon when CS2 rolls it (support hand turning palm-up under a gun): one ring gets the full twist, the other none. Triangles whose
  twist parameter (upper arm 0-1, forearm 1-2, thigh 0-1) changes by more than `TWIST_STEP` 0.34 along an edge are split at that edge (only
  steep edges, so neighbours split alike: no T-junction cracks), midpoint weights averaged; up to 3 passes. Batch 3's SCP Class-D: 270 triangles.
- **Hard-skinned elbows/knees.** Rigs where every vertex follows one bone fold into a wedge at a bent elbow or knee. Vertices >= 95% one side
  and within `JOINT_SOFTEN` 2.5 u of the joint give up to half their weight to the other side. Blended vertices are untouched.
- **3-finger rigs** (thumb, index, middle; no ring/pinky): the palm's side-to-side line uses the outermost finger the rig has. Before, these
  hands silently skipped alignment and the fingers bent about the wrong points; a hand that still can't be aligned is now a warning.
- **Mesh.** LOD0 of each body part's **option 0** (the game's default: a blank option 0 means the part is off) or the catalog's `bodygroups`,
  skin family `skin`. Earlier runs took the first option *with geometry*, which put party hats, riot shields and extra gear on 11 models. VTX triangles are clockwise; they're flipped and the DMX
  writer double-checks against the normals. Flexes, jiggle bones, LODs and the GMod `c_arms` are dropped.
- **Eyes.** `EyeRefract`/`Eyes` meshes get UVs projected from the MDL eyeball (`u, v = (p - centre)·(right, up) · iris_scale + 0.5`) onto the
  iris texture.
- **HL2 shared eye/mouth textures.** Many HL2-styled models use Half-Life 2's own `eyeball_l/r` and `mouth` textures, which GMod supplies and the
  item doesn't (batch 2: 6 of 12 rejects failed only on these). The converter generates stand-ins: an eye texture laid out like Source's iris
  projection (sclera at the clamped edge, brown iris, pupil, highlight) and a dark mouth interior. Other missing base-game textures (body sheets,
  faces) still disqualify a model.
- **Hit boxes.** The template's (stock agent) hit box set, so every model is hit like an agent, except the **head** capsule: a model keeps its own
  neck length, so its head sat 2.5-3.3 u from the agent's head capsule (aiming at a chin could miss). It moves onto the model's head (from the
  eyeballs vs CS2's eyeball joints; without eyeballs from the head mesh below its top fifth), the neck capsule half as far, at most 5 u
  (`HEAD_HITBOX_MAX`). Report: `head_hitbox_shift`, `hitbox_fit` (share of each body group outside every capsule). Bulky armour stays outside
  the body capsules, as on stock agents. `fit_hitboxes.py` applies this to already-converted models. Since 17 Dec 2026 the head and torso
  capsules also grow toward 80% of the body's volume, within a head / limb first-hit guard (see "Torso and head cover" below).
- **Materials.** `$basetexture` (or `$iris`) → `TextureColor`; `csgo_character.vfx` for opaque, `csgo_complex.vfx` with `F_ALPHA_TEST` / `F_TRANSLUCENT`
  for `$alphatest` / `$translucent`, `F_RENDER_BACKFACES` for `$nocull`. `$bumpmap` → `TextureNormal` with **green flipped** (Source 1 normal maps
  are Y-, Source 2 wants Y+). With `$phong`, the bump map's alpha (phong mask) → roughness `225 - 0.55·mask`. Textures capped at 2048.
- **Model.** The template's vmdl (agent skeleton, animgraph, hit boxes, physics shapes + 14 ragdoll joints, attachments, bodygroups) with
  `thirdperson_body` pointing at `<slug>_body.dmx` (written into a copy of the template's body DMX, so the joint list and bind pose are the agent's) and
  the first-person arms, sleeves and preview pose pointing at one shared copy. `pipeline.py` then adds the stock agent's ragdoll body markup
  (`ragdoll_fix.py`: 272 kg over 15 bodies, damping, joint friction; without it the decompile compiles with mass 0 and the body flies on death).
  The 1,435 models built before 5 Dec 2026 were patched and recompiled that day, and the model library release updated.

### The template

`C:\source1\playermodels\template\` = the mg_50arenas Power Ranger rebuild: tm_phoenix decompiled with Source 2 Viewer, face morphs and
`eye_test` removed, `thirdperson_default_gloves` removed, the 14 ragdoll joints added (the decompile has none). Any agent prepared that way works
([models.md](models.md#rebuilding-a-csgo-player-model-as-a-cs2-agent) steps 1-4). It's Valve data: it stays on the PC, out of git.

## Rigged FBX imports (not from GMod)

A rigged humanoid FBX goes through the same converter (Nov 2026, It Takes Two's Cody and May from The Models Resource):
`fbx_export.py` (Blender, headless) renames the skeleton to ValveBiped (Hips -> Pelvis, Spine/Spine1/Spine2 -> Spine/Spine2/Spine4,
Left/RightShoulder/Arm/ForeArm/Hand, UpLeg/Leg/Foot/ToeBase, Hand{Thumb,Index,Middle,Ring,Pinky}1-3 -> Finger0-4, ArmRoll/ForeArmRoll ->
Bicep/Ulna helpers; face and prop bones follow their nearest mapped parent), keeps 3 weights per vertex, converts metres to inches and flips V,
and writes an npz that `srcmdl.SrcModel` loads. `fbxprep.py` builds the materials from the `.mtl` beside the FBX (colour, DirectX normal map
like Source's, `map_d` opacity as an alpha test). Catalog item: `"fbx"`, `"url"` (source page), `"id": 0`, plus the usual slug/name/mode.
Everything after that (fit, hit boxes, compile, pose sheets, gallery) is the GMod path. Chibi proportions: check the shoulder height against
the head first; Cody's rigid fit lifted his arms 9 u to CS2's shoulder (level with his head), `"mode": "own"` kept them at his own height.
GLBs work too (Briar, a League of Legends rip with a Riot skeleton: L_Hip/L_KneeUpper/L_Clavicle/L_Shoulder/L_Elbow, Spine1/Spine2/Chest):
the exporter maps those names (a skeleton with its own clavicle makes 'Shoulder' the upper arm), leaves out meshes with no skin weights
(a stray Icosphere), saves the textures embedded in the material nodes (unlit glTF materials included; glTF normal maps flipped to Y-)
and `"drop_materials"` removes props (her pillory, lying at her feet in the bind pose).
Riot rigs skin parts of the body to `<bone>_SNAP` helpers parented to the root (Briar's kneecaps: `L_Hip_SNAP`); in game they follow
their base bone, so the exporter reparents each `_SNAP` onto it. Left on the root they mapped to the pelvis and her knees folded into a
forward spike when bent. To see knees and elbows bend, render the pose sheet from the side: `POSE_VIEWS=side,three`.
League of Legends (Nov 2026, batch 12, 142 champions): `lol_export.py` drives modelviewer.lol's own Export button in Edge through
Playwright (base skin, T-Pose, "Minimal Size" GLB; about 9 s each, resumable), `lol_catalog.py` adds each GLB to the catalog with
`"drop_orphans": true` (weapons and props hung off the root would float: Aatrox's sword, Caitlyn's rifle, Annie's Tibbers). T-pose does not
shrink the files (textures dominate) and the converter reads the rest pose anyway. Older Riot skeletons name bones every way: UpArm / uparm /
uparm1 / forarm, a bare hip / waist / C_Hip / even "pevis" as the pelvis, no pelvis at all (the lowest spine is used), L_leg + L_calf
(leg = thigh), fingers as Index1-3, index/_b/_c or Hand_Finger_Index_b_jnt; the exporter maps all of them. `"fold_bones"` swings chains
CS2 can't animate (Ahri's nine tails) back and down and pins them rigidly to their nearest body bone, like a hat; `"drop_bones"` removes
them instead. Left out (no CS2 player fit): snake, centaur, no-legs floaters, a dog pack, a mech, spider legs, insect arms, plus the
quadrupeds and blobs lol_export skips. Yordles scale to human head height, so they come out big-headed like the fun skins (Poppy's hammer
makes her about 230 u tall: review).
Review fixes (8 Nov): League meshes carry inward normals, which the converter's winding check turned into invisible faces (abdomens):
the exporter flips any corner normal facing away from its triangle. `KneeLower` is the shin (Caitlyn's hangs off the thigh). Unmapped
parts hung off the root or torso are re-parented onto the limb or head they lie on (Ezreal's shin helpers, Aurora's hat), never a chain
that holds body bones (that made a loop in the tree and hung the converter: Vi). Props: root-hung parts far from the body, below the
floor or flat at the feet are left out (`"drop_weapons"` also matches weapon names in bones and materials, never the main material).
`"fold_dir"`: down (capes, Garen's scarf), back (Renekton's tail), backdown (default). Mode `ownall` (deprecated) + `"scale"`: every joint the model's
own and its own size, hit boxes scaled to the body: yordles stay small, Blitzcrank and Wukong keep their shapes, Cody's shoulders sit
under his head. Also: a limb's own helpers that sit further down it move onto that bone (Neeko's `L_Elbow_Noodle_Up` hung off the clavicle);
rigs with fewer than four spine bones get their spine skin spread over CS2's spine_0..3 by height (the shooting pose's twist creased
Neeko's waist); `"fold_scale"` shrinks a folded chain (her tail, halved). Pose sheets have a sixth pose, knife (arms apart, forearms up).
**Mode `ownarms`** (deprecated; 1 Dec, Cone Girl, skink52 asked for GMod's own bones): `ownall` with CS2's arms. Pelvis, spine, neck, head and legs on the
model's own joints; clavicle to fingers on CS2's, at the model's shoulder height, so the hands are CS2's distance apart (15.2 u in the preview
pose; `ownall` gave 12.5 u). No torso recentring; the head capsule rides the model's own `head_0`. Compiled and pose-checked, not seen in game.
`partlist.py` lists a model's materials and unmapped chains; `legcheck.py` ranks leg tearing in run/crouch.
Related: trenchwarfare's `tools/soldiers.py` makes CS2 players from Mixamo-rigged GLBs by stretching each bone to CS2's length (fine for
generated soldiers; not used here, where models keep their proportions).

### Fortnite `.blend` exports (17 Dec 2026)

A rigged Fortnite `.blend` (Unreal skeleton: `pelvis`, `spine_01`-`05`, `clavicle_l`, `index_01_l`, `ball_l`, ...; FRv2 toon materials)
goes in as `"fbx": "<path>.blend"`. `fbx_export.py` opens the file instead of importing it, removes the toon outline (a Solidify
inverted hull with an `AnimeOutline_InvHull` material) and geometry-node modifiers, maps suffix-side bone names (`_l` / `_r`,
`lowerarm`, `ball`, `neck_01`; of five spines, `spine_04` rides `spine_03`), and takes each material's texture by name when there is no
Principled BSDF: `T_<name>_CL` (colour, lit) and `_N` (normal; the tiny shared detail normals are skipped). First one: Pickle Rick
(batch 19), shadow mode, hit cover 95/88/89%, hit boxes on CS2's joints. Private use only, like the other game rips.
Rigs that drive the visible limbs with custom chains over unskinned standard bones (General Grievous: `dyn_L_customFrontArm_*` and
`_BackArm_*` on `upperarm_l` ...) had stiff limbs in the bind pose: an unmapped `<side>_..<arm or leg part>` bone within
4 in of the standard bone, or lying along it (3 in of its segment), now hands it its skin weights, and its children (claws, wires)
are re-parented onto it (`stand_in_arms`). Legs too: Grievous (`thigh_l_IK`, `dyn_L_custom_calf`), Sonic and Shadow (a
`thighRePos_bend_2..5` chain down the thigh, `calfRePos`), Eggman (`l_thigh_ret`, `l_calf_ret`), Pickle Rick (`dyn_dog_thigh_l`)
had legs left with the pelvis (skink52 spotted them in the pictures).

While adding it, `pipeline.py` runs turned out to lose CS2's poses for the hit box placement: `ragdoll_fix.py` imported cs21.6's
`vpk.py` under the plain name `vpk`, and cs2view then got that one (no `entries()`), so `rehome_hitboxes` fell back to the bind pose
("CS2 poses unavailable" in the log). `ragdoll_fix.py` now loads it as `vpk_cs16`. `fit_hitboxes.py` runs (the 17 Dec re-cover of the
library) were not affected.

## The other way: imports to Garry's Mod (`togmod.py`, Nov 2026)

`togmod.py gmod_ports.json [--compile]` makes GMod player models from the same npz imports (It Takes Two's Cody and May,
League champions). It reuses the converter's posing with a stock-shaped **ValveBiped** target instead of CS2's agent: an HL2
citizen recompile (`ref_male` male_08, `ref_female` female_01, workshop item 3122592785), whose bones face -Y in the MDL
(the posing works facing +X, so the template is turned and the output turned back). Mode is always `ownall`: every joint the
model's own, stock bone **orientations**, one uniform scale fitted to the stock joints. GMod's animations (m_anm / f_anm,
`$includemodel`) set bone positions as well as rotations, so the QC uses the **proportion trick**: `reference` = the stock
skeleton, `proportions` = the model's, subtracted and played as a `predelta autoplay` sequence. Hit boxes: a box per main bone
(Valve's groups), ragdoll: the citizen's solids and `$jointconstrain` limits (read from its .phy) with boxes sized to the model,
`$bonemerge` on every Bip01 bone so studiomdl keeps the unweighted ones. Materials: VertexLitGeneric + VTF by VTFCmd
(`C:\VTF\VTFEdit\VTFCmd.exe`), lua registers the model and stock c_arms. Output: `C:\source1\gmod_ports\` (`src/<slug>/` QC and
SMDs, `addons/<slug>/` the addon, `preview/`). Compiling needs Garry's Mod's own `bin/studiomdl.exe` (not in the PC's tools; the
anonymous GMod dedicated server can't be fetched per depot).
First compiles (8 Nov 2026, Cody and May, GMod's own studiomdl from `D:\SteamLibrary\steamapps\common\GarrysMod\bin`): clean,
about 1 min each. GMod's studiomdl takes SMD coordinates as they are (no 90 degree turn: a turn written into the SMD came out in
the MDL), so the SMDs are in the stock MDL's own frame. Over 60k vertices (Source's limit is 65536 per model) the mesh is split by
material into body parts `body`, `body2` (Cody 62.6k, May 70k). Textures: DXT1 unless alpha-tested (VTFCmd's `-alphaformat`
decides, the PNGs all carry alpha), normal maps at 1024: May went from 95 MB to 33 MB. Not yet seen in game.
`gmod_publish.py` packs each compiled addon as `addon.gma` (GMA v3, written here) with a 512x512 preview and a `workshop.vdf` for
SteamCMD: `steamcmd +login <account> +workshop_build_item <vdf> +quit` (app 4000; the account's own login, private by default). With GMod installed the archive is made by its own `gmad.exe`,
which also checks the whitelist; the preview is `<slug>_front.png`, a clean three-quarter view.
**Packs** (`"packs"` in gmod_ports.json): several models in one addon and one Workshop item (one lua file, a grid preview), so a
subscriber's list isn't flooded. `lol_pack` = 10 champions that had no GMod Workshop player model (Workshop text search, 8 Nov 2026:
Qiyana, Akshan, Aphelios, Hwei, K'Sante, Orianna, Rakan, Taliyah, Nilah, Locke); the ones already there (Jinx, Akali, Draven,
Ezreal, Viego, Kayn, Yasuo, Lee Sin, Samira skins) were folded in afterwards at skink52's request: 19 models, 60 MB. **SteamCMD ignored the VDF's `"visibility" "2"`** on new GMod
items: the first uploads came out public. Set visibility on the item page after uploading. On an *update* it was applied (1 Dec 2026: lol_pack, unlisted at the time, came back hidden).

**First-person hands** (`gmodhands.py`; rebuilt 31 Dec 2026, seen in the game): GMod bonemerges the hands onto the weapon's view model, which
sets every arm bone's position as well as its rotation, so hands can't keep their own proportions: the champion's arm mesh is mapped
piece by piece onto Valve's 43-bone c_arms skeleton (`hands_ref`). Each segment takes the target bone's length;
girth is one scale for the arm and one for both hands, blended along the forearm; knuckles land on their joints. Two-joint Riot fingers are split at the
target's third joint, forearm skin is spread over Forearm/Ulna/Wrist like Valve's, and the arm is cut by a plane behind the shoulder.
Two things decide whether it looks right: the **palm** must reach Valve's (the guns are modelled round that hand), and the **fingers** must be as thick as Valve's, because the clips bend
the joints for that thickness: thinner fingers leave a hole through the fist. Both are filled out to Valve's skin (`fill`, `finger_fill`). Compiled by GMod's own studiomdl
(`srcmdl_write.compile_hands`), then compared field by field with Valve's file. Options per model: the list at the top of `gmodhands.py`. Look at the fists and the medkit: they show the most.

<a id="crazy-bone-weight"></a>**"Model strip with crazy bone weight count 40"** (31 Dec 2026): the first hands were written without studiomdl, and the writer put the number of *bones in the strip* into the strip header's
`numBones` of the `.dx90.vtx`. The field means the most weights on one vertex: 1 to 3. The game prints the line for each such strip each time it loads the model.
`python -I srcmdl_write.py --check <c_arms.mdl> --ref <Valve's c_arms_citizen.mdl>` finds it, and runs after every compile.

**The body's skeleton** (31 Dec 2026): stock bone names and orientations, joints at the model's own places (proportion trick), and Valve's helper bones (Ulna, Wrist, Bicep, Shoulder, Elbow: procedural, from the citizen's `.vrd`) so that forearms and
shoulders twist without a pinch. At most 3 weights a vertex. Bones that move with nothing (props, holsters) can be hung on another joint (`attach`), mantles that sit on both upper arms are blended to the chest
(`mantle`), weights can be evened out (`even`; it never mixes the two legs and gives a seam's vertices one weight: without that K'Sante's knee guards were joined by a web of mesh and Yasuo's trousers tore, 31 Dec 2026), and small separate pieces (studs, buckles) follow one bone (`bits`). Clothes the arms hang in are taken in (`slim`, `move`, `scale_part`):
don't change the arms' pose instead; the stock clips' look and aim layers and the two-handed grips depend on it.

**Jiggle bones** (31 Dec 2026): `"jiggle"` in `gmod_ports.json` names the first source bone of each braid, cape, coat tail, rope or charm and its kind (`KIND` in `togmod.py`); each link becomes a flexible `$jigglebone`.
- A chain needs gravity (`tip_mass`), or a cape stands off like a board when the body leans. `tip_mass` is an acceleration on the tip, so the chain hangs lower than it was compiled:
  togmod lifts the compiled pose by the same amount, so that it hangs right when standing.
- Limits are per link: a small inward one (skirts and capes don't go through the legs), a wide outward one. Short shawls lying on the back want little swing (Yasuo: 16 degrees, `sag` .15).
- **A dead body:** a jiggle bone knows nothing of the floor, so braids and capes sank through it. Give the chain's links ragdoll solids (`$collisionjoints`): on a ragdoll the solid takes over from the
  jiggle, and the braid lies on the ground (seen in the game). Source allows 24 solids in a ragdoll; the citizen's body takes 15 here (toes in the feet), the rest go to the longest chains, root first.
- Skin under a cape is pushed in a little (`tuck`), so that a bent back does not come through.

**Testing GMod models** (`create/playermodels/`), quickest first:
1. `python -I gmodview.py <slug>` draws the *compiled* files in the game's own clips with a gun in the hand, beside the citizen, jiggle bones at rest; `--fp` the hands on Valve's view models, `--contact` many models on one sheet,
   `--shade holes` faces seen from behind.
2. `python -I gmodjiggle.py <slug>`: the swing while running, stopping and turning, with numbers.
3. `python -I gmodtest.py --only <slug>` (or `--addon <pack folder> --stock`): starts Garry's Mod on a hidden desktop (no focus, muted), poses each model, plays eight weapons in first person, run/stop/turn strips and a ragdoll,
   and reads the console; exit 2 = "crazy bone weight" seen. 21 models take about 3 minutes. It does not start while another full-screen game runs.
The offline tools were close to the game but not equal for chains in motion: judge jiggle, ragdolls and fists on the game's pictures.
Known limits: jiggle bones don't collide with chairs, legs or the floor (a sitting or kneeling player's coat goes through), and a snap turn of 180 degrees throws long coat tails for about a second.

**CS2 first-person arms** (`make_arms.py`, 1 Dec 2026): every conversion uses the template's stock gloves in first person; this cuts the
model's own from its body DMX by skin weight (hands+fingers -> `firstperson_default_gloves_arms`, forearm and 7 u of upper arm ->
`firstperson_sleeves`), same skeleton, bind pose and materials, nothing re-posed. All 1142 released models: 1131 compiled, 11 have no
separate hands or forearm on one or both sides (rayman, giorno, ...); pictures of four looked right. **Not yet seen in game.** Compile notes: the
model's compiled materials must be in the addon's game folder (a missing material is fatal, source not needed), and `resourcecompiler`
run from `C:\source1` dies on its `pak01_dir.vpk` (run it elsewhere).

<a id="first-person-hands"></a>**First-person hands are held at CS2's finger lengths** (24 Dec 2026, after two broken hands were seen in a game). The step above re-poses nothing, but the game does:
1. `make_arms.py` writes the hand with the finger joints at the model's own places.
2. The compiler keeps CS2's skeleton and bends the hand onto it (predicted from the DMX to 0.0006 u).
3. CS2's first-person clips set the **place** of each finger joint as well as its turn, with the stock hand's lengths (within 0.03 u). The body has its own joints for that in shadow mode; the first-person mesh does not use them.

| Fault in the source rig | What it does in the game |
|---|---|
| Thumb joints about one joint too far out (wrist to thumb root 3.07 u, CS2 1.91) | the whole thumb slides 1.2 u back into the palm; its tip hardly bends |
| No joints for ring and little finger; both hang on the middle finger | three hooks instead of a fist: skin 1.3 to 1.7 u and 2.8 to 2.9 u off the bones that should bend it (stock hand: 0.02 to 0.23) |
| Hand smaller than CS2's | pieces pulled to between 106 and 132 % of their length |

Read from the compiled files, then skinned into CS2's own clips: the same frames gave the same pictures as the screenshots. Ruled out by measurement: weapon, script, skeleton, body groups, LODs, a CS2 update.
**How many models:** of 5,119 library models with arms made this way, 2,572 have the thumb pushed 0.8 u or more and 1,814 have no joints for ring and little finger (cartoon hands that never had them included). These are joint distances, not a verdict: another map's soldiers have 0.99 u at the thumb
root and look right in renders.

**Pass marks for an own hand, on the compiled file** (proposed from the stock hand's numbers; not tried on a repaired hand yet, and strict):
- every visible finger on its own bones, skin centre within 0.25 u of its bone;
- each piece's own length within 0.1 u of CS2's; the thumb's skin about 1.5 u past its last joint;
- look at **each** finger: a middle value over all fingers (`finger_fit`) hid one bad one;
- then draw the inspect poses beside the stock glove. Idle poses hide the fault.

Until a hand passes, keep the stock gloves. For fingers without joints, moving bones is not enough: they need weights of their own.

**First-person rows redrawn** (27 Dec 2026): `fpview.py`'s graphics card path culled the outer faces (`FRONT = 'cw'`) from 19 to 26 Dec, so rows drawn then show hands inside out; it is `'ccw'` now.
The rebuilt hands' rows and those rows were drawn again with the meshes hung on CS2's own viewmodel bones, as the game does it; `fpview.py` itself still keeps a model's own finger and arm lengths.

**First-person previews** (`fpview.py`, 1 Dec 2026): the cut arms drawn in CS2's own viewmodel idle poses, on each gallery model's pose picture. A `.vnmclip_c`
is plain KV3: a static track is `m_constantRotation` + `m_translationRange*.m_flRangeStart`, an animated one is uint16s in `m_compressedPoseData`
(quaternion in 3, 15 bits each), in parent space of `viewmodel.vnmskel` (eye at the origin, +X forward). Drawing the template's own gloves and forearms this way puts them where the
game does. Own arms replace both first-person meshes, so CS2's forearm never fills a gap: a forearm the cut misses is invisible. A model without own
arms keeps the whole stock set (gloves and bare forearm). **This preview hid the hand fault above:** it kept each model's own finger lengths and drew the inside of the hands (front and back faces swapped), and only in idle poses. Compared on all 1409 models (forearm surface on the body against the cut): three had a forearm on the body and none in
first person (`lol_ambessa`, `lol_milio`, `lol_sivir`: Riot's `ElbowUpper`/`ElbowLower` was not mapped, so the forearm rode on the clavicle, in third person too); fixed in `fbx_export.py`
and reconverted. **Not seen in game.** `make_arms.py` looked up `arm_lower_l` while the joints are `arm_lower_L`, so `--upper` never cut and sleeves ran to the shoulder: fixed, all arms
cut and compiled again (the idle poses look the same either way). Models in `stock_arms.txt` (10 without separate hands or forearm, 25 whose
arms filled the view) keep CS2's arms. First round of pictures (8e49b5a) had the textures upside down: DMX `flipVCoordinates` 0 means v already counts from the top.

**Anime ports with a line layer:** many have a second full-body mesh whose transparent texture only holds faint outlines ("detail", "bodyline"): black in the pose pictures, and it doubles
the triangles. `"drop_materials": [names]` in the catalog item leaves it out (Workshop items too, since batch 14). A Workshop download that fails with "missing game files" of *another* item
is SteamCMD patching from files `cleanup.py` deleted: `fetch.py` retries in a clean SteamCMD folder.

<a id="cloth-crash"></a>**Cloth crash** (`clothcheck.py`; 1 Dec 2026, revised 18 Dec 2026): [cs2-cloth-fix](https://github.com/madheffer/cs2-cloth-fix)
reproduced clients crashing when a model is set (spawn, respawn, infection, round restart) on models with Cloth-flagged bones (their README says two or more; one was enough here, see below)
(`m_modelSkeleton.m_nFlag` & 8) or a bound mesh morph: an unchecked NULL ragdoll part for a cloth bone in `client.dll`
(`CSkeletonInstance::PostDataUpdate`). It needs a mixed roster of skeletons, so one model tested alone usually won't crash; mass model changes
set it off. Matched jiggle entries don't make it safe. Its fix clears the flags (hair and skirts go rigid); it has found no setup that keeps
the motion without the crash. Its premise that stock agents carry one cloth bone (`jiggle_primary`) no longer holds: on 18 Dec 2026 none
of the 183 stock agent and character models in pak01 had a cloth bone and none had an FeModel, so a single cloth bone is unproven too.

- **Pre-shadow builds (to 15 Dec): none.** The 1 Dec check of every compiled model and hat found no cloth bones and no bound morphs.
- **Shadow builds with jiggle (16 Dec on): at risk.** Every `JiggleBone` compiles to a cloth bone. 18 Dec check of the 3,006 compiled
  models: 1,157 have cloth bones, 1,116 of them two or more (up to 192); 1,808 have none.
- **Reproduced here (18 Dec 2026, `slime-mg-gm/tests/cloth_crash.py`):** 15 of our shadow builds with 2 to 192 cloth bones on 20 bots
  (a quarter in stock agents), every bot's model changed at once every 11 s with a round restart every third cycle, skink52's client
  connected: the client crashed at cycle 37 (about 740 model changes) with `0xC0000005` in `client.dll` reading address 0, at
  `mov rdx, [rax]` then a virtual call: the instruction cs2-cloth-fix's dump shows. Not every run is quick: their pack fell on cycles 2-4.
- **Control (18 Dec 2026):** the same 15 models rebuilt without jiggle (`PM_JIGGLE=0`, 0 cloth bones): 60 cycles, about 1,200 mass
  model changes, no crash.
- **Test setup** (`slime-mg-gm/tests/cloth_crash.py`): the models copied loose into the server's and the client's `game/csgo`; ar_shoots,
  20 bots, about a quarter left in stock agents; every 11 s every bot's model is changed at once, a round restart every third cycle,
  `--kill` also kills every bot each cycle (cs2-cloth-fix's crashing runs killed and revived every cycle; ours above did not). One human
  client connected; a crash = that client process ends, and a disconnect with the client still running waits for a rejoin. The crash
  is chance-driven (one sample at cycle 37 against their 2-4), so a pass needs long runs.
- **No Valve fix** (checked 18 Dec 2026): the installed client (ClientVersion 2000955, 16 Dec 2026) still loads the part index, rejects
  only negative values and calls through the lookup's result unchecked; no CS2 update note from August to December mentions cloth,
  jiggle or ragdoll crashes.
- **No jiggle without cloth.** ModelDoc's own description of the JiggleBone node is "Implemented through cloth"; jiggle types 0, 1 and 2
  all compile to Cloth-flagged bones (only the FeModel's jiggle flags change); the other motion nodes are cloth too (ClothChain, ClothNode
  and the rest) or purely kinematic (AnimConstraint Aim, Orient, Point, Parent, Twist, TiltTwist: follow, no spring). AnimGraph1 has a
  jiggle node, but player models run AnimGraph2 (`worldmodel.vnmgraph`), which has none. An empty JiggleBoneList is the only way to 0 cloth bones.
- **Targeted tests (18 Dec 2026 afternoon, `cloth_crash.py --mode deadswap|respawnswap`, 20 bots, one client):** the crash comes
  from a model change while a pawn's death ragdoll still exists. Each crash had the same client.dll fault.

  | Run | What happens | Result |
  |---|---|---|
  | deadswap, shipped jiggle | bots die in stock agents, their dead pawns get jiggle models | crash at cycle 2 |
  | deadswap reverse | die in a jiggle model, dead pawn gets stock, a jiggle model again about 3 s after the round restart | crash at cycle 17 |
  | deadswap, JB's Christmas models | Jack Frost (1 cloth bone), Santa Girl (7), Grinch (2) | crash at cycle 2 |
  | deadswap, `PM_JIGGLE_MAX=1` | one jiggle bone per model | crash at cycle 2: a single cloth bone is not safe |
  | deadswap, `PM_JIGGLE=0` | no cloth bones | 30 cycles clean |
  | respawnswap | die in stock, jiggle model 0.1 s after respawn (SlimeMG's own path) | 40 cycles clean (about 800 swaps) |
  | respawnswap with SlimeMG `CrossDeathGuard` 1.5 s | the same, model held back until 1.5 s after spawn | 40 cycles clean |

  So: only 0 cloth bones is safe in every case. A server that never sets a model on a dead pawn, and sets it at spawn, avoided the
  crash here, but the reverse run shows a stale ragdoll can still catch a later change on a living pawn. Ragdoll parts on jiggle bones
  (make_jigphys) were not run: the table that overflows is built from the model the pawn died in, so they can't help when it died in
  stock. The server's ragdoll flags (`m_bClientSideRagdoll`, `m_bRagdollClientSide`) don't change around deaths, so a plugin can't see
  when the client's ragdoll is gone.
- **Server-side fix (18 Dec 2026): [ClothCrashGuard](../../create/serverplugins/ClothCrashGuard/README.md)**, a CounterStrikeSharp
  plugin that holds model changes on dead players until they respawn. With it every test ran clean (6 runs, 210 cycles); case report,
  test setups and results in its README and [TESTING.md](../../create/serverplugins/ClothCrashGuard/TESTING.md).
- **Christmas models without jiggle (18 Dec 2026):** Jack Frost (`snowman2`, 1 cloth bone), Santa Girl (`natalie`, 7) and The Grinch
  (`grinch_red`, 2), shop models on another server, rebuilt with `PM_JIGGLE=0` (0 cloth bones, same paths): slime-mg-models release
  `christmas-nojiggle-2026-12-18`.
- **Third-party CS2 models do too.** NOZB's GameBanana Santa (mod 475639), which players linked to game crashes on spawn, has two
  (`jiggle_hvost`, `jiggle_hvost2`, its hat tail).

Run `clothcheck.py` on the compiled models after every batch and before every release, and on any third-party model a server uses.

**CS:GO player models and GameBanana** (1 Dec 2026, batch 13): `gamebanana.py` lists and fetches CS:GO custom player models.
`srcmdl.py` reads them like GMod ones: CS:GO bone names (`arm_upper_L`, `head_0`) become ValveBiped, the CS:S `Neck`/`Head` become
`Neck1`/`Head1`, Y-up exports are turned upright. **CS:GO `.vtx` files use 33/35-byte strip headers** (GMod's use 25/27); the reader takes the
layout whose strips account for every index, because the wrong one can parse without an error and silently drop body parts. Some need CS:GO's own
glove textures (extracted from the game's pak into `<work>/basegame`). Convert with `"mode": "ownarms"`.

## Rights

Workshop authors keep their rights, and many GMod player models are themselves ported from commercial games (batch 1 includes characters from
Breaking Bad, House M.D., Resident Evil 4, Half-Life and Counter-Strike: Source). Converted models are for **private/local testing**. Before
anything goes in a published map: the author's permission, and nothing ripped from a commercial game (see [workshop.md](workshop.md)).
The catalog records each item's id, title and author; keep that with any model you use.

## Status

All converted models, with a picture of each in CS2's pose: [create/playermodels/MODELS.md](../../create/playermodels/MODELS.md). Per batch: [BATCH1.md](../../create/playermodels/batches/BATCH1.md),
[BATCH2.md](../../create/playermodels/batches/BATCH2.md), [BATCH3.md](../../create/playermodels/batches/BATCH3.md), [BATCH4.md](../../create/playermodels/batches/BATCH4.md),
[BATCH5.md](../../create/playermodels/batches/BATCH5.md), [BATCH6.md](../../create/playermodels/batches/BATCH6.md) (fun skins) (tables from `batchnotes.py`, review notes by hand).
1586 models, all compiled ([BATCH16.md](../../create/playermodels/batches/BATCH16.md): 154 more, CS:GO models from GameBanana by likes, the rest of the DewRitos and the hostile Bird Citizens; [BATCH15.md](../../create/playermodels/batches/BATCH15.md): 17 more Guilty Gear characters; [BATCH14.md](../../create/playermodels/batches/BATCH14.md): Giovanna, Jack-O' and A.B.A from Guilty Gear Strive; [BATCH13.md](../../create/playermodels/batches/BATCH13.md): 267, CS:GO models from GameBanana and more Workshop items, `ownarms`; not seen in game). Earlier: 691 models, all compiled ([BATCH9.md](../../create/playermodels/batches/BATCH9.md): 291 from 396 new Workshop items, X-Men incl. Rogue). Earlier: 396 models, all compiled ([BATCH7.md](../../create/playermodels/batches/BATCH7.md), [BATCH8.md](../../create/playermodels/batches/BATCH8.md): the rest of the packs already started). The compiled addon is 2.4 GB: a server ships a selection, not all of them.
**On a server (6 Nov 2026):** all 80 worn by bots that fought on ar_shoots (slime-mg-gm `--gmod-models`): every model goes on, the
animgraph runs (they move and shoot), hits register by hitgroup and nothing logs an error. The hit spread over all models matches stock
agents in the same fights (head 7.6 % against 9.0, chest 21.5/24.1, stomach 35.7/34.7, arms 8.5/9.8, legs 26.5/22.0), so the hit boxes
sit where CS2's do. **Still to check with a client:** the `csgo_character` materials under CS2 lighting, the first-person arms (the
template's gloves), the ragdoll, and the rifle hand on bulky-torso models.

## Notes

- VMTs with a key twice (`$baseTexture` given twice, the second the normal map): Source keeps the **first**; the reader does the same
  (Michael Scott's face came out blue before). 55 of the downloaded VMTs had duplicate keys.
- **Re-downloading an item `cleanup.py` deleted:** SteamCMD reports "Success" and then removes the files on exit, because its
  `steamapps/workshop/appworkshop_4000.acf` still lists the item as installed. Move that file aside (SteamCMD rebuilds it) before
  fetching such items again. Items trimmed by `cleanup.py --prune` must have their extract deleted to get the whole pack back.
- **Hit boxes:** CS2's stock agent capsules, kept as they are (the mesh is skinned to the same skeleton, so body, arm and leg capsules
  follow it). Only the head (and half the neck) moves onto the model's head, from its eyes or head mesh, at most 5 u: GMod heads sit
  a median 3.6 u below a CS2 agent's (shorter HL2 necks). A head within 1 u of stock keeps the stock capsules exactly
  (`HEAD_HITBOX_MIN`). A model with no head mesh (the B2 battle droid, whose "head" is the top of its chest) gets its head hit box on
  the top 8 u of its body, up to 12 u (`HEAD_HITBOX_MAX_NOHEAD`).
- **Head pivot:** GMod heads pivot ~4 u below CS2's `head_0`, so when CS2 tilts the head to aim it swings a little about a pivot above
  it (the neck looks dragged to the model's right). `HEAD_SNAP = True` moves the head onto `head_0` (neck ~4 u longer, no drag); it is
  **off**: skink52 keeps the models' own heads (6 Nov).
- **PlayerColor / team tint** (`$blendtintbybasealpha 1`, GMod's colourable models and the TF2 mercs): the texture's alpha masks parts
  the game tints at run time (greyscale in the texture). CS2 has no such proxy, so the converter bakes in the VMT's own tint or GMod's
  default player colour (0.24, 0.34, 0.41) (`GMOD_PLAYER_COLOR`); the TF2 mercs come out BLU.
- Legacy `.bin` downloads can lack the LZMA end marker; `gma.py` decompresses them as a stream. SteamCMD sometimes answers "Busy": run again.
- `cleanup.py` after a batch: deletes the SteamCMD copies of catalog items (the extract has everything), the extracts of unused items, and with
  `--prune` everything in used items that the chosen models don't need. Batches 1-3: 8.6 GB freed, then 2.0 GB more by `--prune`; a pruned item still reconverts. Don't run it while a batch is
  converting (`fetch.extract` now uses an existing extract first, but other steps may still want the download).
- `create/s2/kv3.mjs` can't read models compiled by the Nov 2026 `resourcecompiler` (KV3 types 26/27 in DATA/MDAT; older compiled models read
  fine), so compiled output is checked by the compile log for now.
- Workshop titles can hold any script and newlines: the tools read the catalog as UTF-8 and print UTF-8; titles are stored on one line.
- Inverted-hull outlines (a mesh named `Outline`, a black copy pushed out along the normals with its faces turned inward, as on the
  Postal Dude) look solid black in the software preview but are fine in CS2: its back faces are culled, as in Source.
- **Additive materials** (`$additive 1`: glows, sparks, tesla arcs) are left out: Source adds them as light, CS2's character shader
  would draw them as solid sheets (the Fallout 3 Tesla armour's arcs came out as purple slabs).
- **Limb warning at 5 u** (was 6): CS2 bends a limb at its own joint, so a model whose hip or knee sits 5+ u from CS2's bends mid-thigh
  and reads as stretched (GFL2 Leva at 5.4-6.0 u, dropped). No per-bone stretching happens; the mismatch is in where it bends.
- **Fun skins** (batch 6): `fetch.py --suggest --scale 0.8,1.6` lets stylised models through the size rule. What worked: human-shaped
  cartoon and meme characters with ordinary limb proportions (Kermit, Rick, Meeseeks, TF2 mercs, Homer, troll-face stick figure).
  What didn't: big heads/bellies with short arms (Peter Griffin 29 u, Grug 21, Shrek 17, Weegee 11 u off): CS2's weapon pose puts
  their hands in their faces. Those wait for a skeleton-length test (can a model keep its own bone lengths in CS2's animations?
  a test model `skeltest` with 8 u longer thighs is built; it needs a CS2 client started with `-netconport 2121` to screenshot).
  Non-ValveBiped rigs (Minecraft Steve, Domo, Left Shark) fail the converter outright.
- Capes, coats and props on their own bones (Batman, Boba Fett, the Lich King, Big Dew's chips) stretch or scatter: CS2 has no such
  bones. Drop them in review (or later: jiggle bones / cloth in ModelDoc).
- **In game (6 Nov 2026, skink52's client, ar_shoots, bots):** materials on `csgo_complex` were invisible on player models (the
  grim reaper's robe, Rogue): every material is `csgo_character` now (279 models reconverted). Skeleton test (`skeltest`, css_swat
  with knee bones 8 u lower): it bent at the lower knee with grounded feet, so **CS2 keeps a model's bone lengths**. That would let
  the converter keep each model's own joint positions (no bends mid-thigh, no head drag, cartoon proportions possible): next step.
- **Default mode 'own' (6 Nov 2026, from skink52's in-game and still-pose reviews):**
  - **Legs on the model's own joints** (`OWN_PARTS`: leg_*, ankle_*, ball_*): CS2's leg joints go to where the model has them, so
    knees and hips bend at the model's own joints. Better on Wesker, the NCR ranger and Rogue in game; worse on cartoon feet, so
    `"fun": true` models stay 'rigid' (catalog `"mode"` overrides either way).
  - **Arms on CS2's pivots across, at the model's own height** (`ARM_KEEP_HEIGHT`): own arm joints (the model's narrower shoulders,
    own arm lengths) put the hands off the gun in CS2's weapon poses, so each arm still moves onto CS2's shoulder sideways and
    forward, but keeps the model's shoulder height; CS2's arm joints are raised or lowered to it. Fixes the dropped shoulders and
    traps (the NCR ranger's arms had moved 4.9 u down) and Rogue's caved armpit. Third person: the gun sits that much higher or lower.
  - **Shoulder blend** (`SHOULDER_BLEND` 7 u): torso vertices near a moved shoulder follow the arm's move, fading out.
  - Neck and head stay on CS2's joints (own neck joints stretched the NCR ranger's neck); torso recentring as before.
  - Rejected in game: everything on own joints (hands converge in front of the chest), the head snapped onto CS2's head joint.
- **Mode `gmod` (15 Dec 2026, skink52 in game: "we want them to look exactly as they do on GMod"):** every joint on the model's own
  position (pelvis, spine, neck, head, arms, legs), one uniform scale, and the clavicle not turned to CS2's clavicle direction, so the
  shoulders stay as modelled. No arm snap onto CS2's shoulders, no shoulder blend, no torso recentring, no hand rescale. What it fixes,
  from skink52's screenshots: necks stretched and bulging at the back (`own` kept neck and head on CS2's joints, 2.5-4 u from the
  model's, so the head turned about the wrong pivot), shoulders dropped or sloped (Lara: the clavicle turned onto CS2's) and bulgy
  (Agent Smith: arms moved 1.4 u out onto CS2's shoulders, the 7 u shoulder blend dragging the torso with them, hands enlarged 1.2x).
  CS2's world model graph has hand IK (`flHandIK`, `WPN_DISABLE_HAND_IK`) and foot IK, which should keep the hands on the gun with
  the model's own arms; `ownall` was turned down on 6 Nov because the hands met in front of the chest, so check that in game.
  **In game the same day it failed:** necks were pulled up to an agent's neck length and Robotnik's upper back caved in.
- **CS2's animations set every joint's position, not only its turn** (15 Dec 2026, skink52's screenshot with `gmod`-mode models): a
  model's own joint positions in the bind pose are overridden by the agent's, like Source 1 animations without the proportion trick,
  and there is no per-model retarget setting. So a mesh bound at its own joints is stretched or squashed by the difference at
  every joint. The 6 Nov skeleton test (knees 8 u lower) didn't show it: the knee crease follows the joint either way. Every own-joint
  mode (`own` legs, `ownall`, `ownarms`, `gmod`) has this in game, and their previews, which pose the model's own joints, can't show it.
- **Mode `warp`** (15 Dec 2026): CS2's joints in the bind pose (what the game uses anyway) and the mesh reshaped onto them. Each
  joint's move is solved together: a joint wants its full move (`WARP_PIVOT`: hands, fingers, elbows, knees strongly; neck and head
  weakly), a bone wants both ends to move alike (`WARP_STIFF` / length: the neck resists stretching most), the soles hold their height
  (`WARP_FLOOR`: CS2's ankles are lower than thick GMod boots). Length differences spread over the spine and limbs; what's left is a
  pivot a little off the model's crease (Robotnik: head 3.4 u, the rest under 2.5 u; report `joint_offsets`, `warp_move`). The scale
  is fitted from the floor up (the centred fit made Robotnik 5 u too tall). Previews pose CS2's own joints, as the game does.
  Faith Connors, Lara Croft, Agent Smith and Doctor Robotnik rebuilt this way, compiled, **not seen in game**.
- **`cs2view.py`: the game's own posing, offline** (15 Dec 2026): CS2's world-model clips (rifle idle, crouch walk, knife run, in air,
  pistol and knife idle; `worldmodel.vnmskel_c` and the `.vnmclip_c` decoded from pak01 at run time) set every joint's turn and position,
  and the compiled body DMX is skinned to them: `<slug>_cs2.png`, front and side. It reproduced skink52's in-game screenshot (the
  `gmod`-mode Robotnik's stretched neck) and shows the `warp` build without it, so skin checks no longer need the server. Not covered:
  the engine's hand/foot IK, aim layers and constraint-driven bones (twist bones come from the clip as they are). `pipeline.py` runs it
  for every model it converts; the review page shows it. `--stock` draws the template agent (the decoding check).
  The aim layer is approximated by two extra poses (look up, look down + left: the turn spread over spine_1..3 and the neck).
- **Trial rebuild beside the library** (15 Dec 2026): `PM_OUT=<other folder> PM_TAG=warp PM_MODE=warp pipeline.py ... --no-preview`
  converts every chosen model in one mode without touching the library or its reports (`reports_warp/`). `cs2view.py` draws both builds
  into `<work>/compare/old|new/`; `review.py --compare warp --serve` puts them side by side with a fifth verdict (old build better), and
  `compare_kit.py` makes the same as a browser-only kit for another reviewer (verdicts come back as JSON: `review.py --import`).
  The full warp run (all 1586) went to `F:\CS2Offload\playermodels_warp` (on E: until 19 Dec 2026). Its kit is the repo's Pages site
  (https://skink52.github.io/cs2mapping/, workflow `review-pages`, zip on the `review-warp-2026-12-15` pre-release; pictures only).
  Shared progress: the page posts verdicts as comments on issue #1 and reads them back (each reviewer pastes their own classic
  token, `public_repo`); `review.py --compare warp --import-github 1` pulls them for the follow-up work.
- **Watch list from skink52's warp review** (15 Dec 2026, Faith Connors): her left shoulder is pulled out a little (not worth a
  rebuild on its own), and limbs get squished with spiky bits, presumably from the rescale / warp. Both are tick boxes on the review
  page (`review.py` TAGS; `--summary` counts them): if either turns out common across the library, fix it in the converter
  (shoulder: the warp's clavicle / arm_upper pivot weights; spikes: the per-bone displacement along low-poly limbs) rather than per model.
- **Spine skin by what the mesh carries** (15 Dec 2026): a rig with all four spine bones whose mesh uses only some of them
  (Robotnik: Spine and Spine2) left CS2's spine_3 turning nothing (his upper back caved in, in game). The spine spread now looks at
  the weights, not the bone list. And triangles wound against their own normals are turned round (Robotnik's boots: 47%).
  Not explained yet: limbs vanishing from some angles and a foot snapping toe-down in skink52's clip (Faith, knife out, in the air).
- **Translucent hair -> alpha test** (`TRANSLUCENT_TO_TEST`): CS2 doesn't sort a translucent mesh's own triangles, so `$translucent`
  hair with back faces showed the far side through the near side (Faith). Materials named hair/lash/brow/fur/beard/ponytail/..., or
  whose alpha is at least 85% fully on or off, become `F_ALPHA_TEST` at 0.5; soft see-through layers and glass stay translucent.
- **Manual fit review before repackaging** (`review.py`): every changed model is queued (`--slugs`, `--batch`, `--mode`), reviewed on
  a local page (`--serve`, http://127.0.0.1:8765: GMod reference beside the new bind pose, pose sheet, hands, first person) with one of
  four verdicts, keys 1-4: good fit / bad fit, redo / bad fit from the model type, usable / bad fit from the model type, unusable.
  Verdicts in `<work>/review/verdicts.json`; one older than the model's last conversion counts as not reviewed. `--check` must pass
  (all reviewed, none to redo) before the model library is repackaged; `--apply` drops the unusable ones from the catalog and notes
  the usable ones (`fit_note`).
- **Pose sheets:** every model's previews include `<slug>_poses.png`: CS2's shooting pose, a running stride, a deep crouch, arms
  raised overhead (shoulders, armpits) and a body twist with the head turned (neck), textured, in one fixed frame (`poses.py`).
- **Backup:** the library as it was before the 6 Nov shoulder-fix reconversion (content + game addon, reports) is on
  `F:\CS2Offload\backup\gmod_playermodels_2026-11-06` (11 GB; on E: until 19 Dec 2026). Any model can also be rebuilt the old way with `"mode": "rigid"`.
- **Duplicates are kept and flagged** (skink52): `dupes.py` writes `possible_dupes`, shown as "possible duplicate of `<id>`" in the
  warnings of MODELS.md and the server catalog. Score: quality (vertices up to 40k, minus flat textures) + ratings (log lifetime
  subscribers and favourites from Steam's GetPublishedFileDetails, no key needed).
- **Speed:** the converter is single-threaded; `pipeline.py --jobs 6` runs six models at once (6-core PC: ~60% CPU, 3-4x faster).
  `--timeout` (default 30 min) kills a model that never finishes (Batman Animated spun for 2 h). Models with no mesh at chest
  height (Hollow Knight's vessel, FragTrap) skip the chest check instead of crashing.
- Some packs register their models in lua the scan doesn't read (Rogue, Marvel Rivals): add them by hand (`mdl` in the catalog).
- A model's hands look fine in the bind pose even when they will break: the failures only show once CS2 poses them. Look at `_hands.png`.

## Shadow skeleton trial (mode `shadow`, 15 Dec 2026, compiled, not seen in game)

CS2's player clips set every joint's position, so any mesh skinned to CS2's joints is pulled to an agent's bone lengths
(stretched necks, caved backs, distorted bellies). CS2 has no option to keep a model's own bone lengths (no retargeting in
`resourcecompiler`/`animationsystem` beyond foot stride). Mode `shadow` in `gmod2cs2.py` works round it:

- The mesh is built as in `gmod` mode (the model's own joints and proportions) and skinned to a second chain, `gm_<joint>`,
  at the model's own joint positions with CS2's bind orientations. `gm_pelvis` hangs off CS2's pelvis.
- The clips don't know the `gm_` joints. Each gets an `AnimConstraintOrient` (appended after the template's twist constraints)
  that copies its CS2 joint's turn only; its position follows from its own parent and bone length, the way GMod animates.
- It compiles: the compiled model holds 73 `COrientConstraint`s (slave base orientation = its bind world turn, target offset identity).
- `cs2view.py` emulates the constraint, so the CS2-pose pictures show the result.
- Expected costs: the visible hands can sit off the gun by the arm-length difference (weapons attach to CS2's hidden hand), and
  hit boxes stay on CS2's joints.

Trial: 8 models (problem: peter_griffin_2, doctor_robotnik, luffy_gear, faith_connors; near-CS2 proportions: ellis, kirito,
agent_smith, lbpp_mr_freeze) in `F:\CS2Offload\playermodels_shadow`, compiled into the separate addon `pm_shadow_test`. The library is untouched.
In-game check: `INGAME_LIB=<game>\csgo_addons\pm_shadow_test INGAME_MODELS=<the 8 slugs> python ingame.py setup`.
In game (skink52, 16 Dec 2026): CS2 runs the orient constraints; all 8 looked right, the L4D2-style ones exact. The gun stayed in
CS2's hidden hand, so it floated off short or long-armed models (Peter Griffin).
Gun fix (in game OK, skink52 16 Dec 2026): a `gm_wpn` joint under root_motion, Point-constrained to `wpn + gm_hand_R - hand_R`
(input weights 1, 1, -1) and Orient-constrained to `wpn`; the vmdl's `weapon` attachment moves from `wpn` to `gm_wpn`. If CS2 normalises
the Point weights differently, the gun will be visibly off, and only the vmdl text needs changing.
Left hand (16 Dec 2026, compiled, not seen in game): with the gun on the visible right hand, the visible left hand missed the fore grip
by the arm-length difference (Faith: 4.8 u past it, through the far side of the gun, seen in game; Peter Griffin 8.8 u short; 4 of the
8 trial models over 2.5 u). Below the shoulder the left arm's skin now rides leaf joints `gmL_<joint>`, each Point-constrained to its
`gm_` twin plus share x the miss (`LEFT_ELBOW_SHARE` 0.4 at the elbow, 1 at the hand and fingers) and Orient-constrained to its CS2
joint; leaves, so it doesn't matter whether CS2 carries a constrained joint's children. Shares go to `<slug>_shadow.json` for the previews.
`left_hand_gap` in `cs2view.py`'s info is the stretch the arm takes.
Left hand in game OK (skink52, 16 Dec 2026). Flicker seen on the test server (16 Dec 2026): hands and feet snapping in and out at the
wrist and mid-foot, many times a second and by camera angle, on frozen bots. It shows on CS2's own agent (Hogarth) too, so it isn't the
conversion; big parts far from the spine (Luffy's smoke) only make it obvious. Not culling (`sc_no_cull 1`, `sc_mesh_backface_culling 0`
and `sc_mesh_gpu_occlusion_culling 0` changed nothing), not view bounds (a "Bounds View" node, ModelDoc class name with the space,
compiles but didn't help), not skin weights (3 per vertex at most). Cause: the client's DirectX 11 renderer; with CS2 started with `-vulkan` it's gone (skink52, 16 Dec 2026).
Hitboxes on the shadow skeleton (trial, `SHADOW_HITBOXES=1`): capsules fitted to the model's own limbs and hung off the `gm_` joints
(left forearm and hand on the `gmL_` leaves). In game (Peter Griffin, Faith, skink52 16 Dec 2026) the server's hitboxes
(`sv_showplayerhitboxes <player>`) sit on the visible body, so the server evaluates the orient and point constraints. Big heads
(Peter) overhang the template's head capsule.
Default from 16 Dec 2026 (`SHADOW_HITBOXES=0` turns it off): the head capsule is centred on the model's own head and scaled with it
(`HEAD_FIT_MAX` 1.8, never below 1: a small head is no shield), and if the capsules together come to under `HIT_FLOOR` (85%) of an
agent's volume every radius grows until they don't. Report: `shadow_hitboxes` {head_scale, radius_floor}. skink52 then had shadow run
on every model and shipped (library, skins repo, gallery) before review; site verdicts are fixed on top.

**Torso and head cover (17 Dec 2026, default at conversion).** skink52: "expand hitboxes in the torso and head to minimum 80% of skin
volume ... Tails and hair and cloaks dont need hitboxes, just around the hips to shoulders". `gmod2cs2.torso_cover` runs after the head fit
and the hit floor, in every mode that fits hit boxes (shadow included). The regions follow CS2's hit groups (the vmdl's `group_id`):
**head** = `head_0`, **chest** = `spine_1`, `spine_2`, `spine_3`, **stomach** = `pelvis`, `spine_0`. `neck_0` is its own hit group (neck)
and is never grown: a fat neck capsule turns collar shots into neck hits (an earlier draft grew it with the chest: Peter's neck area from
the front went from 0 to 33 u²). Each region's capsules grow until `TORSO_HIT_COVER` (80%) of its **volume** is inside capsules of a
fitting group (`hitboxes.COVERED_BY`): head volume counts inside the head or neck capsule, chest and stomach volume only inside the torso
capsules (not inside the head capsule or a thigh capsule, which would score it as head or leg).
- What counts as body (`core_groups`): a vertex with at least half its source weight on the ValveBiped (or CS:GO-named) pelvis / spine /
  neck / head bones or a face or body helper (breast, jaw, eye ...), whose heaviest CS2 joint is one of the six above. Out: capes, coat
  tails, tails, ears, wings and props on their own bones, skin moved onto `gmJ_` jiggle or `gmH_` hair joints, hair / cape / skirt
  materials (unless that material carries 40%+ of the body: Robotnik's "BaseAndHairborder"), and head skin hanging below the neck joint.
  Names are matched by **whole words** (split on `_ - .`, digits and camelCase): a first draft matched substrings and dropped whole bodies
  ('detail' has 'tail', 'm_med_clash' has 'lash', 'uproar_braids_body' has 'braids': Jinx and Carnage had no body at all, Wesker lost
  part of his face). A material named for the body too (`body`, `head`, `face`, `skin`, `base` ...) stays body.
- Volume (`hitboxes.body_samples`, `solid_cells`): 0.75 u cells inside the whole mesh, by six axis rays per cell (winding number from
  signed crossings at least 1 on four of them, or all six rays meet the mesh for two-sided / mixed-winding meshes such as Peter Griffin's,
  where signed crossings cancel), each cell labelled by its nearest vertex. Open meshes (neck and arm holes) spoil the ray through the
  hole, not the vote. Torso cells further than `HIT_COVER_REACH` (1 radius) out from the fitted torso capsules and stomach cells below
  the crotch (hip joints - 2 u) are left out: a ball gown, a coat's flare or a pack on a spine bone is not body. A first draft filled
  convex hulls per slice: it took in the air between horns and inside dresses (High Dragon's head 1808 u³ against 870 by rays; Haku's
  dress made her stomach 50 000 u³, now 2400). The stock agent body with its own capsules: head 89%, chest 93%, stomach 99%, so 80% is
  under a stock agent.
- Per region, in order head, chest, stomach: a **slide** first (front / back up to 4 u, the head also up / down, up to 6 u,
  `HIT_COVER_SHIFT`; kept when it gains 2 points and leaves every other region at its cover or at 80%), then one **radius** factor for
  the region's capsules by bisection, at most `HIT_COVER_CAP` 1.6x, then, only if that can't reach it, one **length** factor up to
  `HIT_COVER_LEN_CAP` 1.4x (torso capsules lie sideways: longer = wider). Never shrunk. A region still under 30% at both caps is left
  as it is (`HIT_COVER_GIVE_UP`: not body).
- **First-hit guard** (`hitboxes.hit_areas`): every slide and growth is checked against what a shot hits first, parallel rays at the
  capsules posed in CS2's rifle idle and crouch walk (`cs2view.load_poses`; each joint takes the clip's turn and keeps the model's own
  bone lengths, as the shadow constraints do), from hitview's front, side and back. Growth stops (length first, then radius) where it
  would hide more than `HIT_COVER_HEAD_LOSS` 10% of the head's area in any view, or take more than `HIT_COVER_LIMB_LOSS` 20% of the arms'
  or the legs'. This is why the bulky and cartoon bodies stay under 80%: their belly and shoulders sit in front of the jaw and over the
  thighs, so a torso capsule big enough for 80% hides the head from the side (Shrek, an earlier draft: side head area 147 -> 59 u²) or
  turns leg hits into stomach hits (soldier crouching: -24% leg area). The constants are the trade; raise them to cover more.
- The head fit measures the head-weighted skin above the neck joint, whatever its material (scalp hair and hats count; `head_verts`
  drops the top fifth as before), so long hair hanging below the neck no longer pulls the head box down (Fox Miku: 0% of her head
  inside the shipped box, now 94%) and a hair-covered crown stays inside (Faith 97% of the crown, Shrek 91%).
- Report: `hit_cover` {target, before, after, shift, radius, length, volume_u3, core_vertices, missing, short {region: caps / head /
  arms / legs / not body}, surface_before / after, hit_area {"<pose> <view>": {group: [u² before, after]}}, ops}; warnings for a
  missing region (no body found: not measured, not grown) and for every region left under the target, with the reason. The vmdl gets
  a `// hit_cover: {"caps": {capsule: [dx, dy, dz, radius x, length x]}, "missing": [...]}` header line.
- `PM_HIT_COVER=0` (or `off` / `no` / `false`) turns all of it off, the head-fit change included: the capsules are then exactly those of
  the conversion before 17 Dec 2026 (checked on Shrek, Faith and Fox Miku). Any other number is the target; anything else stops with
  an error.
- Already converted models: `fit_hitboxes.py <catalog> --cover [--only ..] [--dry] [--force] [--compile]` grows the vmdl's own capsules
  in place (shadow models on their `gm_` joints) from a mesh rebuilt from the source .mdl, and re-fits a shadow head box when that
  holds 5 points more of the above-neck head (Fox Miku, Peter). A vmdl with a complete header line is left alone; `--force` (or a line
  with a missing region) first undoes the changes the line lists, so the caps never compound (two `--force` runs give the same
  capsules). `--compile` recompiles whenever the capsules changed, with or without a report. Refit is close to, not the same as, a
  reconversion: the mesh is rebuilt without the converter's jiggle / hair re-weighting and the shipped head box stays unless the refit
  one gains 5 points. On the test models the capsules agree within 0.1 u of radius (Shrek head 7.74 vs 7.68, pelvis 8.84 vs 8.90;
  Fox Miku pelvis 7.62 vs 7.72; Peter, Homer identical). Not run over the library yet.

Test, 17 models reconverted into a scratch addon (volume inside before -> after, head / chest / stomach; "short": the reason a region
stays under 80%):

| model | before | after | what moved | short |
|---|---|---|---|---|
| shrek_3 (bulky) | 89 / 34 / 40 | 89 / 55 / 62 | chest 4 u back, radius chest 1.17x, stomach 1.28x | chest, stomach: head |
| peter_griffin_2 (cartoon) | 82 / 33 / 22 | 82 / 54 / 39 | chest 4 u back, stomach 4 u forward, chest 1.16x, stomach 1.23x | chest: head, stomach: legs |
| homer (cartoon) | 67 / 25 / 40 | 80 / 58 / 61 | head 2.5 u back 5 u up x1.06; chest 4 u back, radius 1.6x, length 1.36x; stomach 4 u forward 1.31x | chest, stomach: arms |
| combine_soldier_pm (soldier) | 95 / 67 / 68 | 95 / 69 / 80 | chest 1.02x, stomach 1.21x (an earlier draft: 1.52x and 4 u forward) | chest: head |
| darth_vader (cape) | 98 / 76 / 91 | 98 / 97 / 91 | chest 3 u forward | |
| pur (tail) | 70 / 98 / 79 | 80 / 98 / 84 | head 1.08x, stomach 1.5 u back | |
| fox_miku (twin tails) | 93 / 99 / 78 | 93 / 99 / 80 | stomach 1.29x | |
| prowler_cape (cape) | 97 / 96 / 100 | same | nothing | |
| faith_connors (slim) | 99 / 99 / 92 | same | nothing | |
| jinx | 99 / 98 / 100 | same | nothing (a first draft found no body) | |
| carnage | 97 / 83 / 100 | same | nothing (a first draft found no body) | |
| wesker | 96 / 74 / 85 | 96 / 80 / 85 | chest 1.13x | |
| haku (wedding dress) | 76 / 92 / 56 | 81 / 92 / 80 | head 2 u back 2 u up, stomach 4 u back 1.22x (a first draft: both caps, short at 14%) | |
| high_dragon (snout, horns) | 40 / 79 / 66 | 79 / 82 / 85 | head 5.5 u back, x1.6, length x1.08 (a big head box: a capsule can't fit a snout) | head: arms |
| ow_reaper (coat) | 95 / 87 / 91 | same | nothing | |
| closers_tina_wedding_dre (dress) | 100 / 97 / 58 | 100 / 97 / 80 | stomach 3.5 u back, 1.19x | |
| batman (cape) | 96 / 75 / 91 | 96 / 92 / 91 | chest 2.5 u forward | |

First-hit areas measured separately (the reviewers' raymarch at the compiled bodies' joints in rifle idle and crouch walk, front and side,
before = the conversion without the cover): head area change at most -7% (Shrek -6% side, soldier -7% crouching front; an earlier draft:
Shrek's side head area 147 -> 59 u²), arms at most -22% (Peter rifle idle side), legs at most -15% (Shrek crouching front), the soldier's legs -7 to -14%
(earlier draft -24%). Torso areas grow 30-200%, as meant. hitview, share of the visible body outside every capsule in the rifle idle:
Shrek 39 -> 38%, soldier 18 -> 14%, Peter 49 -> 48%. Not yet seen in game.
**Hit cover, second pass (17 Dec 2026, after skink52's in-game test).** Three changes, all defaults, applied to the whole library
(`fit_hitboxes.py --cover --force --compile`):
- **Always 80%, then an air bound.** skink52 first asked for 80% always (guard off: `PM_HIT_GUARD=1` puts it back; caps raised to
  radius x2.5 / length x1.8). In game the grown boxes stood well out of the back (Scott) and rose above the shoulders (Baymax: the
  chest box took his head's hits). Now a grown capsule may reach at most `HIT_COVER_AIR` (1.5 u, scaled with the head height) out of
  the body, or as far as the fitted one did (`hitboxes.BodyField`: the whole mesh as a solid grid with each cell's distance outside it,
  99th percentile over the capsule's cells), and the torso capsules may take at most `HIT_COVER_HEAD_TAKE` (5%) more of the head's
  volume. The slide is a grid (front / back and up / down, 1 u steps). It aims for `HIT_COVER_AIM` 95% (`PM_HIT_AIM`); where that
  bound leaves a region under the 80% floor, the bound loosens x1.5, x2, x3 until the floor is reached (report `air_loosened`).
  Batch 17: 55 of 498 needed loosening, 6 stay under 80% (the head take holds them: Baymax, Scott, Killer Bean, Lays, Halo 3 Elite,
  Warhammer). Seen in game (20 models): "hitboxes are looking good".
- **Hit boxes on CS2's own joints (`gmod2cs2.rehome_hitboxes`).** With `sv_showhitregistration 1` the server's boxes on the `gm_`
  joints sat off the visible body (leaning back; leg shots drew blood client-side but never registered on the server) while a stock
  agent's were exact: the server doesn't pose the constraint-driven `gm_` joints as the client does (the 16 Dec note above, read with
  `sv_showplayerhitboxes`, was wrong; that command draws nothing on a dedicated server). Each capsule now hangs off a CS2 joint, which
  the server animates as for any agent. Carried rigidly by its own joint, a box drifts off a differently proportioned body as the joint
  turns (Gru's and Oogie Boogie's limb boxes swung out in front: the shoulder's offset from a stock agent's turned with the arm). So each
  capsule takes the joint (its own, its parent or its grandparent) and offset that keep its ends nearest the visible body (the shadow
  rig emulated: gm_pelvis off CS2's pelvis, each gm_ joint with its CS2 joint's turn at the model's own offsets) over CS2's poses
  (`hitboxes.all_poses`: rifle idle, crouch walk, in air, look up / down, the run loop) and the bind pose, least squares, least RMS
  miss. Miss on a normal body about 2 u; Gru and Oogie Boogie 4-5 u torso and legs, 7-10 u arms (up to about 22 u in the extreme aim
  poses): CS2 poses a stock-proportioned skeleton and the server can only hang boxes on that. The vmdl gets a `// hitbox_home:`
  header line ({capsule: [gm_ parent, point0, point1, RMS miss, worst miss]}); `fit_hitboxes --cover` puts the capsules back on their
  gm_ joints from it, covers, and rehomes again. `PM_HIT_HOME=gm` keeps them on the gm_ joints. Seen in game: "they look good".
- `fit_hitboxes.py` reads FBX / GLB items (the League of Legends champions) from their prepared `fbx/<slug>/<slug>.npz`.

In-game hitbox checks: a local dedicated server, `sv_cheats 1`, `sv_showhitregistration 1` (the server's boxes, dark blue, drawn on
the player you hit), `mp_friendlyfire 1` with `ff_damage_reduction_bullets 1` and `mp_teammates_are_enemies 1`, `bot_stop 1`, and
`log on` + `mp_logdetail 3` (each hit with its damage and hit group in the server log). Restart the client after the models change.

League of Legends exports are drawn two-sided (`fbxprep.py`: `$nocull` on every `lol_` material): League draws both sides of its
single-sheet fur and spikes, CS2 showed them see-through from behind (Volibear, skink52 16 Dec 2026).

Review site layout (16 Dec 2026): three builds per model (NEW warp, SHADOW, OLD), each with the run loop (6 frames + 8 turntable angles),
first-person hands (`fpview.py`; `make_arms.py` reads shadow bodies by moving CS2's joints onto their `gm_` twins), and one strip of
crouch, look up, look down and the neck from the side and behind (`CS2VIEW_SITE=1 cs2view.py`, with an orange stand-in rifle on the
`wpn` bone, turned with the aim layer); then the GMod original. Verdict 6, "Shadow build best", sets `rebuild: shadow` on `--apply`.

### 16 Dec 2026 review fixes (shadow mode, tested in previews)
- **Swinging parts on aim joints.** Long hair skinned to the head (Sailor Moon), tails (Pur) and ponytail bones (Baiken, Samus) move to a `gmH_<c>` joint
  that an `AnimConstraintAim` keeps pointed at a `gmT_<c>` target on root_motion: hair hangs straight down, tails droop 55°, ponytails 70°. The
  preview emulates it (x axis aimed at the target); the in-game check is pending.
- **CS:GO-rigged ports** (eminem/css, bms): hands and fingers skinned to CS:GO bone names ride the matching ValveBiped piece (`CSGO2VB`); a lone
  `L_Wrist` stands in for a missing `L_Hand`; helper pieces (ulna, wrist) take their main bone's joint instead of the pelvis.
- **Helpers named for the wrong side** (Jean Grey: right ulna named `L_Ulna`) take the side they sit on.
- **No left hand, no left pin** (Miami Korin's arm ends above the elbow).
- **Stray skin dropped:** triangles under the floor, torso-carried skin lying at the feet (Ekko's sword), and loose torso pieces of up to 64 vertices
  24 u or more out from the hips (Graves). Tails and ponytails are exempt.
- **First-person scale per model:** `fp_scale.txt` (hands about the wrist; optional forearm factor about the elbow).
- **Preview framing:** short models (Ziggs) are framed round their middle; the fit no longer goes negative.

### Jiggle bones and the 16 Dec 2026 rollout (shadow mode)

- **Removed** (skink52 in game, 16 Dec): `sailor_moon` and `hl1_kasane_teto` ("looks bad, just remove"): `chosen: false` in the catalog,
  compiled files moved to an offline backup.
- **Aim joints don't work for tails.** An `AnimConstraintAim` on a tail joint does nothing without an up input (root_motion, weight 0,
  `up_vector [0,0,1]`, `up_type 2`), and with one it pointed 90 degrees off (Pur's tail to her right). Off (`PM_HAIR_AIM=0`).
- **Crash risk (18 Dec 2026):** these jiggle bones are cloth bones, and even one can crash other players' clients when the model is set on a dead player:
  see [Cloth crash](#cloth-crash).
- **Jiggle bones do** (`PM_JIGGLE`, on by default): the source chain is kept as `gmJ_` joints under the shadow joint it hangs from,
  each joint with a `JiggleBone` in a `JiggleBoneList` (cloth: the compiled model holds a FeModel). One jiggle on the root swings the
  whole chain as one stick; every joint needs one. Tuning from skink52's in-game clips (Pur, Ahri): soft and heavy-tipped
  (`JIGGLE_SET`), a per-joint angle limit so a chain curls at most `JIGGLE_CURL` (190, 120 over six joints) and rests behind instead of
  in the buttocks or at the toes, damping up with length, long tails stiffer in pitch, and a branch off a hub (Ahri's nine tails) held
  to half the gap to its nearest sibling so they don't cross. Still tucks a little on jumps (gravity; accepted).
- **Swinging parts beyond tails** (skink52's review asks: Miku's hair, capes, DJ Sona's streaks, Kazan's strings, tails rigged with
  plain names): `swing_groups()` takes bones the converter has no CS2 joint for, named like hair/cape/strap/string/ribbon/tail or plainly
  numbered (`bone.004`, `joint83`, `head_0.010`; Blender copies like `spine_1.001` need three in a row), hung from the CS2 joint their
  parent follows. They curl less (`SWING_CURL` 80 over the chain, 20 at the root) so hair stays off the face. A ponytail swings again
  with these settings (Baiken's was rejected with the earlier, stiffer ones: check her). Not covered: capes skinned straight to the
  spine with no bones of their own (Darth Vader, Grim Reaper: would need cloth added), Naruto's headband straps (their skin is mostly
  on the head bone). Pass 3 (16 Dec) rebuilt the library with this; the previews draw jiggle joints riding their parent, so how
  they swing is only seen in game.
- **Re-review**: `compare_kit.py catalog.json fix1 <out> --site <root>` with `<root>/old` (the build reviewed) and `<root>/new`
  (the fix); its verdicts come back with `review.py --compare fix1 --import-github 1`.


### Long jiggle chains held in (17 Dec 2026, review fix8)

skink52, from the gallery's run-stop-turn GIFs: models with multi-bone jiggle "go completely crazy when pausing" (Jinx's Arcane braids
flew out flat). Cause: each joint of a chain swings within its own limit relative to its parent, so the limits add up along the chain
(Jinx: 7 joints at GMod's 10 degrees; many GMod chains have +-90 yaw/pitch or no limit at all, 300-500 degrees in all), and GMod's damping
is low. Two parts in `gmod2cs2`:

- **Cap** (`jig_settings`): every run of `LONG_JIG_MIN` (4) or more swinging joints is held to `LONG_JIG_BUDGET` (30) degrees in all;
  each joint's angle, yaw and pitch limits become 30 / joints, never more than it had (`PM_JIG_LONG="budget,min,frac"`; budget 0 = off).
- **Hang first** (`bake_hang`): a jiggle bone's limits are round its modelled direction, so under the bare cap a chain modelled sticking
  out stayed out (Baiken's ponytail stuck out flat, review fix7 build, not reviewed). Before the cap, each long chain's joints and skin are
  posed where it rests under its own weight: per joint, the angle where its spring (stiffness x tip length x sin) balances the tip mass
  (stiff GMod hair made to float, DJ Sona's, stays up), within its own old limits and as far as it stays outside the body
  (`jig_clear_scale`). Chains set by hand with `rest_back` / `rest_push` (Jinx) are left as set.

Tried in cs2view's simulation (Miku, Sona, Cardigan, the tiger, Superman, Shyvana, Baiken, Jinx): keeping 40% of each joint's own limit,
or a 12 degree ceiling with damping raised to half critical, still let 10-13 joint hair fly out flat on the turn and stay out; widening
each joint to what it needs to hang brought the flailing back; 50 in all looked no better still than 30 and trailed further. Cost of 30:
when the body leans far (looking down, crouching) a chain keeps more of its shape instead of falling straight down. 220 of the 700 jiggle
models have a long run; review page `fix8` (old = as shipped, new = held in). The release is not rebuilt until that review is in.

**The preview's own snapping (17 Dec 2026, review fix9).** skink52: the jiggle "behave strange and jerky" when stopping. Traced at 60 fps
on Bismarck and scp_5 (`cs2view.jig_demo`), three faults in the preview, none in the game: the run clip was stepped through its 8 samples
(a jolt every 5.6 steps, 2.3x the usual joint jump), standing cut straight to running and back (the biggest jolts, at the start and the
stop), and the 150 degree turn rotated the model's position about the start point, a 60 u teleport a frame after a 350 u run (tips left
53-66 u from their joints; a 66 degree one-step jump on scp_5). Now the clip plays between samples (`run_at`), the pose blends from
standing to running by speed (`pose_mix`), and the turn is on the spot; scp_5's worst one-step jump fell to 28 degrees as shipped, 14 held
in. `CS2VIEW_DEMO_FPS=30` draws the demo GIF at 30 fps for a review. Every gallery GIF drawn before this has the faults.

**Outcome (17 Dec 2026).** skink52, after review fix9: "as shipped is fine". The long-chain cap and hang pose are **off by default**
(`PM_JIG_LONG` default 0; `PM_JIG_LONG=30` turns them on for a new skin). The release (slime-mg-models `library-2026-12-16`) is unchanged.
The local content addon `gmod_playermodels` was **not** rebuilt back: its 220 long-chain models (the list was `F:\CS2Offload\model_library\fix8.txt`,
any model with a run of 4+ swinging joints) are still the HELD IN build, compiled, and differ from the release. Only new or single skins
are expected from here; rebuild one with the default settings to get it as shipped. The gallery's GIFs come from the fixed preview
(30 fps, turn on the spot): the 220 from review fix9's AS SHIPPED renders, the other 478 jiggle models drawn from their unchanged builds.

### Jiggle physics on the GPU (17 Dec 2026, branch gpu-jiggle)

The preview's jiggle simulation (`cs2view.JiggleSim`, the Source 1 jigglebone) was most of a jiggle model's drawing time: 14 of 32 s
on scp_5, all of it Python call overhead on 3x3 maths (2,497 skeleton walks and 33,660 joint updates per model). It now runs as an
OpenGL 4.3 compute shader, `create/playermodels/gpujiggle.py`: a generic module (numpy in, numpy out, no DMX or vmdl in it) that takes
a forest of jiggle joints in parents-first order, a timeline of the root parents' transforms and the model's world placement per
60 Hz step, and steps every substep of every joint inside one dispatch, one work group per timeline, a thread per joint, a barrier per
depth level. It returns each recorded step's joint turns and the final state, so a run can carry on. Other projects can use it as it is.

- **What cs2view does with it.** `jig_run` / `jig_settle` / `jig_demo` use it by default. Per 60 Hz step the CPU only works out the
  transforms of the jiggle roots' parents (`skin_transforms(..., only=...)`: the joints they depend on, about ten, once per step, not per
  substep); the gmJ_ joints are not walked. `one()` batches every jiggle run it will make (the strip's four settles, the run loop, its
  settle, the hang plus demo) into one dispatch (`jig_batch`). The outputs are the same lists of `(pose, {joint: R})` as before.
  Cheap CPU wins taken at the same time: `demo_steps` / `runloop_steps` are built once per worker (the poses are global), `pose_mix` makes
  one batched scipy call per pose pair (25x faster, identical results), and the DMX's joints are read once per model, not per frame.
- **Fallback.** `--cpu` (or `CS2VIEW_JIG_CPU=1` for the jiggle alone) keeps `JiggleSim`. No OpenGL 4.3, a failed or unverified GPU
  run, or a skeleton that fails the structure check (an ordinary joint under a gmJ_ joint, a gmJ_ root without a parent, or root parents
  that read a gmJ_ joint), falls back to the CPU with one line on stderr per worker process. A GPU reset (a Windows TDR, caused by any
  process) gives no error: reads return stale memory. So every dispatch ends with a per-work-group completion word carrying a fresh
  nonce, and `run()` checks it, the GL error state and that every turn read back is a finite rotation, else raises `GPUJiggleError`
  (the CPU takes over). Dispatches are cut at 240 steps (state kept on the GPU between them), far below the 2 s TDR limit. The renderer
  checks its GL error state too, and a tile with nothing on it is drawn again on the CPU: if the CPU draws something, the GPU is taken
  to have failed and the worker draws on the CPU from then on. gpujiggle's constants come from cs2view (`JIG_SAG`, `JIG_LAG`,
  `JiggleSim.dt`, `JIG_SUBSTEPS`), so retuning them moves both paths.
- **Precision: doubles in the shader.** The first version ran float32 and matched most models to a few thousandths of a degree, but
  review found real divergence (17 Dec): chloe_skull's straps drawn turned 180 degrees (a tip exactly behind its joint: float32 rounding
  made a turn the reference treats as none), and about 5% of jiggle models (37 of 698) with a yaw or pitch bound of exactly 0 degrees,
  where the rest direction sits on the bound, moved 2-12 degrees off within a few frames (zenless_zone_zero_ellen, hoshim,
  girlfrontline_negev, ggxrd_baiken). On ellen even rounding only the inputs to float32 moved the float64 reference 4.5 degrees, so no
  float32 version can follow it. The shader now runs in doubles (GL 4.0 core; the Arc B580 does them exactly to IEEE): inputs passed as
  doubles, atan2 refined from a float first guess by two Newton steps and sin / cos by Taylor series (GLSL has no double trigonometry),
  and every step written in the same form as `JiggleSim`, because a deep chain of near-straight joints doubles rounding at every level
  (yyb_hatsune_miku_10th_an's 15-joint hair, each turned about 1e-6 rad): normalising the joint's axis there, harmless in exact maths,
  took the result 2 degrees from the reference. The GPU time hardly changed (0.1-0.3 s per model's whole batch). float32 stays as the
  automatic fallback where doubles fail to compile (`CS2VIEW_JIG_PRECISION=fp32` forces it), with the review's fixes (turns between
  near-antiparallel axes taken as none, pushes into a limit below float32 resolution ignored, the cone tested by sine below 90 degrees,
  the sag turn without `1 - cos`); it still diverges on the 0-degree-bound models.
- **Parity** (`create/playermodels/test_gpujiggle.py --all`: every recorded joint turn of every run the gallery makes, CPU float64 against
  the GPU, 125 records per model, 20 models: the first 6 and the reviewers' 14), max / mean degrees:

  | model | gmJ_ | what it tests | fp64 (default) | fp32 fallback |
  |---|---|---|---|---|
  | scp_5 | 15 | tail | 3e-10 / 6e-12 | 0.008 / 0.0001 |
  | bismarck_from_azur_lane | 43 | flexible hair, static sag, branching | 7e-11 / 7e-13 | 0.009 / 0.0001 |
  | ggst_elphelt | 170 | most joints | 1e-8 / 7e-12 | 0.010 / 5e-5 |
  | hatsune_miku_no_transpar | 75 | depth 12, yaw + pitch limits | 3e-9 / 3e-11 | 0.042 / 0.0004 |
  | deathstroke | 10 | rigid jiggle_type 0 | 4e-11 / 1e-12 | 0.0008 / 3e-5 |
  | jinx_arcane | 61 | chaotic straps | 4e-5 / 2e-7 | 6.9 / 0.033 (chaotic) |
  | zenless_zone_zero_hoshim | 138 | 0-degree bounds | 0.0007 / 7e-7 | 1.03 / 0.004 (chaotic) |
  | zenless_zone_zero_ellen | 127 | 0-degree bounds | 0.0003 / 7e-7 | 11.7 / 0.059 FAIL |
  | girlfrontline_negev | 103 | 0-degree bounds | 7e-5 / 2e-7 | 0.39 / 0.003 |
  | yyb_hatsune_miku_10th_an | 127 | 0-degree bounds, deep near-straight hair | 1.08 / 0.003 (sensitive) | 2.17 / 0.013 (chaotic) |
  | ggxrd_baiken | 126 | 0-degree bounds, ponytail | 2e-6 / 2e-9 | 2.63 / 0.003 FAIL |
  | chloe_skull | 19 | tip behind its joint | 2e-11 / 4e-13 | 0.002 / 6e-5 |
  | viper | 36 | angle_limit 0 | 3e-9 / 1e-11 | 0.0004 / 2e-5 |
  | meme_chan | 135 | | 2e-6 / 4e-10 | 0.23 / 0.0003 |
  | g11 | 125 | | 5e-9 / 1e-11 | 0.039 / 0.0001 |
  | asuna | 18 | | 1e-8 / 6e-11 | 0.49 / 0.002 |
  | giorno | 54 | | 7e-10 / 2e-12 | 0.079 / 0.0008 |
  | sas_assault_william | 3 | | 5e-11 / 1e-12 | 7e-5 / 1e-5 |
  | ib3_collector_female | 2 | | 5e-11 / 5e-12 | 0.004 / 0.0005 |
  | glados_humanoid_rw22 | 2 | | 1e-9 / 2e-11 | 0.078 / 0.002 |

  Pass is max < 1 and mean < 0.05; a model over that is checked against the reference's own spread at the GPU's precision (fp64: 1e-12 u
  of noise on every tip each substep, and the same run in another float64 order, the axis normalised before each turn; fp32: inputs
  rounded to float32 and 1e-6 x length of noise) and counts as explained only within 1.5x of it. fp64: PASS, yyb_hatsune_miku_10th_an
  explained (1.08 against the reference's own 1.76 in another order; run loop). fp32: FAIL on ellen and baiken, as expected. The run
  GIFs drawn with the CPU and the GPU jiggle are now identical (pixel difference 0.000 on scp_5, Bismarck, elphelt).
- **Speed.** The jiggle runs alone (all seven of a model's runs, 125 records, fp64): scp_5 8.7 s on the CPU against 0.10 s on the GPU,
  Bismarck 19.4 / 0.14, ggst_elphelt 62.8 / 0.20, meme_chan 66.1 / 0.23, Jinx 24.5 / 0.15. Whole `one()` per model (`--site` set:
  strip, anim, run GIF; drawing on the GPU both times; two interleaved rounds, order swapped in the second, the machine otherwise idle;
  the first round is warm-up, so both are shown):

  | model | gmJ_ joints | CPU jiggle (round 1, 2) | GPU jiggle (round 1, 2) | speed-up, round 2 |
  |---|---|---|---|---|
  | scp_5 | 15 | 16.7 s, 13.4 s | 14.4 s, 6.5 s | 2.1x |
  | bismarck_from_azur_lane | 43 | 48.7 s, 23.9 s | 11.0 s, 5.1 s | 4.7x |
  | ggst_elphelt | 170 | 72.2 s, 70.6 s | 9.7 s, 10.1 s | 7.0x |

  End to end, `cs2view.py <addon> <out> --models scp_5,bismarck_from_azur_lane,11thdoctor --force --jobs 3` with `CS2VIEW_SITE=1`
  (11thdoctor has no jiggle): 15 s, against 455 s with `--cpu` (CPU drawing and CPU jiggle); every file written both ways, no stderr
  line. What is left of a GPU `one()` is loading the DMX, CPU skinning, the fit pass and drawing.
- **Two GL contexts in one process.** gpujiggle makes its own OpenGL 4.3 context, and creating it leaves it current: the renderer's
  context (3.3) then drew into the wrong one, every tile black, whenever the renderer was created first (a worker whose first model has
  no jiggle). The renderer now enters its own context for every draw (`with self.ctx:`), and gpujiggle enters its own.
- **Models left on the CPU.** marauder and miku_tactical (2 of 79 sampled sim models) use one gmJ_ joint name twice, so `joints()` keeps
  the first place and the last parent and a child comes before its parent; `skin_transforms` then gives that joint the identity (a
  pre-existing fault of the preview, not of the build). The structure check sends them to the CPU so the picture stays the same.
- **Follow-up, not done:** the mesh skinning (`posed()`, 3.7 s of scp_5's 32) could move into the GPU renderer's vertex shader
  (joint matrices as a uniform buffer, four weights per vertex); the gun, the fit pass and the CPU renderer still need the CPU skinning,
  so it would be a second path to keep equal.
