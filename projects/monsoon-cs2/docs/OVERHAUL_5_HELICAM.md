# Overhaul 5: third-person helicopter camera (key `helicam`)

Status: research and design only, 17 Dec 2026. Nothing is edited, compiled or deployed. Overhaul 4 is editing `src/30_heli.js`
right now, so apply this after it lands. Line numbers below are from the copy read on 17 Dec, before overhaul 4. Find each function
by name.

skink52 said: "The third person helicopter also isn't set up great since the crosshair is straight through the helicopter - games like
battlefield have a different camera setup for third person - check what they do, and do that as it works better."

## 1. What is wrong now, with numbers

The chase view (F in the pilot seat, and always for riders) is set by `setSeatCamera` (30_heli.js:303-323) and `easeCamera` (:333-343):

```js
cam.SetFollowConfig({ followEntity: h.ent, followOffset: v3(0, 0, C.UP), cameraOffset: v3(-C.BACK, 0, 0), clipCameraOffset: true, cameraOffsetReturnStrength: C.RETURN });
```

`CONFIG.HELI.CAM = { BACK: 420, UP: 110, BACK_FAST: 560, TAU: 0.5, MIN_STEP: 6, EVERY: 2/64, RETURN: 0.3 }` (00_config.js:117).

The typings say `cameraOffset` is "an offset from the followed position rotated by player's eye angles. x is forward, y is left, z is up"
(point_script.d.ts:1131, checked with `create/test/api.py CameraFollowConfig`). The offset is `(-420, 0, 0)`, pure backwards along the view,
so the view's centre line always passes through the followed point, 110 u above the hull origin. That point sits between the fuselage
and the rotor hub (ROTOR_Z 156 Apache, 149.5 Mi-8: 00_config.js:135,149). The screen-centre crosshair is drawn on the helicopter at
every view pitch. This is the complaint.

`out/scratch_ov5/helicam/geom.py` projects the airframe with the HUD's own projection (FOCAL 720 px per unit tangent at 1080 high,
02_cfg_hud.js:10). Results are in `geom.txt` next to it:

| view pitch | rotor hub on screen | fuselage centre (origin + 70) on screen | centre ray |
|---|---|---|---|
| 0 (level) | 79 px above centre | 69 px below centre | 46 u **below** the hub, through the fuselage |
| 20 down | 77 px above | 62 px below | through the rotor disc, 126 u behind the mast |

The crosshair sits between the hub and the belly, in the middle of the airframe. The target behind it is hidden by the helicopter.

The script hides this from the guns, not from the player. `pilotAimPoint` (:846-850) starts the trace `camBack + 200` u along the ray,
past the airframe, so the aim point is right, but the player cannot see it.

Two smaller faults in the same code:
- `pilotCam` (:840-844) rebuilds the camera from `p.camBack`, the eased value. The client has the value last *sent* (`p.camSentBack`),
  and the two differ by up to `MIN_STEP` 6 u and `EVERY` 2/64 s.
- `pilotCam` ignores `clipCameraOffset`. When terrain or a hangar pulls the camera in, the script's ray starts up to 420 u behind
  where the player's eye really is.

## 2. What Battlefield and similar games do

No published Battlefield camera numbers were found, in official material or on the wikis. What follows is (a) the documented general
technique and (b) the well-known on-screen layout of BF3, BF4, BF1, BFV, 2042 and GTA V vehicle third-person views, described from
gameplay rather than from a source.

- **The camera is raised above the vehicle and pitched so the hull sits in the lower third.** The vehicle fills roughly 55-80 % of
  the screen height range below the centre. The screen-centre crosshair floats above the rotor in clear air, so the player sees what
  they aim at. Arma 3 players describe the same: the default third-person view sits behind and above, looking along the flight path
  ([BI feedback T177227](https://feedback.bistudio.com/T177227), [T176636](https://feedback.bistudio.com/T176636)).
- **The crosshair stays at screen centre. The weapons converge on what the camera ray hits.** The camera ray is traced to the world,
  and the gun aims from its muzzle at that hit point. With no hit (sky), the gun aims at a fixed far distance. This is the standard
  third-person method:
  - Unity Cinemachine's Third Person Aim "sets the ReferenceLookAt to be the result of a raycast in the direction of camera forward. If
    an object is hit, point is placed there, else it is placed at AimDistance" ([Cinemachine 3rd Person Aim](https://docs.unity3d.com/Packages/com.unity.cinemachine@2.10/manual/Cinemachine3rdPersonAim.html)).
  - Vehicle-combat kits say the same: "the camera may be at a different height than the vehicle, making aiming the vehicle's weapons
    difficult. With raycast aiming, this is no longer a problem" ([VSX cursor aiming](https://vsxgames.gitbook.io/universal-vehicle-combat/weapons/vehicle-setup/cursor-aiming)).
  - A second trace from the muzzle to the point catches parallax, where the gun is blocked although the camera is not
    ([UE forum](https://forums.unrealengine.com/t/third-person-weapons-correct-aiming/309866)).
- **Fixed forward weapons (BF pilot rockets) get a projected impact mark.** The BF4 wiki says rockets "land between the 'I' symbol and
  the center of the main crosshair" ([Rocket Pods](https://battlefield.fandom.com/wiki/Rocket_Pods)), which is a second, moving mark
  for the fixed pods. Our rocket CCIP pip already does this.
- **Free look**: the mouse orbits the camera, and the camera springs back. **Collision**: the camera is pulled in against terrain.
  **FOV**: a fixed vehicle FOV, wider than infantry, about 70-80 degrees vertical.
- In War Thunder, the parallax between a raised camera and the barrel is the usual cause of "third-person aiming is broken" complaints
  ([WT forum](https://forum.warthunder.com/t/why-is-third-person-aiming-still-broken/44844)). The fix is again a camera-ray aim point
  plus a projected gun mark.

## 3. What CS2 lets the script do

- **The view.** `CustomPlayerCamera` (per pawn, `pawn.GetCustomCamera()`) has only `SetMode` and `SetFollowConfig`
  (`api.py --members CustomPlayerCamera`).
  - FOLLOW_POSITION means "position comes from an offset around a followed position. Angles are player controlled".
  - `CameraFollowConfig` = `followEntity`, `followEyes`, `followOffset` (world, from the origin), `cameraOffset` (view frame),
    `clipCameraOffset`, `cameraOffsetReturnStrength`.
  - No FOV call exists (`api.py Fov`: 0 declarations), and no per-frame smoothing or lag control exists beyond the clip return strength.
  - The angles belong to the player, so the script cannot add a pitch-down bias without `SetEyeAngles` fighting the mouse.
  - **A z component in `cameraOffset` is the CS2 way to raise the camera in the view frame.** Skylark already flies this way
    (`cameraOffset: v3(-p.camBack, 0, p.camUp)`, stock (-850, 0, 190)). Its `cameraRay`
    (:3043-3053) rebuilds the ray as followed point + R(eye) * (-back, 0, up) from the offset last *sent*. That is the pattern to copy.
- **The crosshair.** `mv_xhair` is one fixed panel pinned at screen centre (tools/mv_hud.py:1329, `pin(None, 540 - 36, 72, 72, center=True)`).
  - Movable marks exist: the `drawSight` pips (gun, rkt, fpm, bore, msl). They are projected from a camera pose and snapped to a 12 px
    class grid (70_hud.js:215-245, SIGHT STEP 12, NX 80, NY 45).
  - A per-tick crosshair at the projected aim point is possible on that grid. It would be 12 px coarse, cost HUD budget (600 calls a
    tick, 02_cfg_hud.js), and the main crosshair would jitter.
  - **Decision: the Battlefield method.** The crosshair stays at the centre, the camera is raised so the centre is clear air, and
    every aimable weapon converges on the camera-ray hit point (already done by `pilotAimPoint`, `tickPilotGun`, `tickMissileSeat`).
    Fixed rockets keep their projected CCIP pip.

## 4. The design

### 4.1 Camera numbers (per model)

The followed point (the pivot) is at the rotor hub. The camera sits BACK behind it and LIFT above it in the view frame. The hull drops
`atan(LIFT/BACK)` below the crosshair at every pitch, as in BF, and the centre ray passes LIFT u above the hub.

| model | followOffset | cameraOffset (normal) | at full speed (BACK_FAST) | hub on screen | fuselage on screen | centre ray |
|---|---|---|---|---|---|---|
| apache | (0, 0, 150) | (-620, 0, 140) | (-760, 0, 150) | 156 px below centre | 255 px below (74 % down at 1080) | 134 u over the hub level; clears the disc (R 303) to 20 degrees down |
| hip, hip_gun | (0, 0, 150) | (-800, 0, 180) | (-940, 0, 190) | 162 px below | 225 px below | 180 u over the hub level; clears the disc (R 418) to 20 degrees down |

- BACK is about 2 rotor radii, so the whole disc is in frame: Apache 2 x 303, Mi-8 1.9 x 418.
- At 30 degrees down the ray crosses the far half of the spinning disc: +270 u of R 303 (Apache), +361 u of R 418 (Mi-8). The
  fuselage is well clear. That is acceptable, since BF has the same: look steeply down and the disc is under the crosshair. Optional
  if the in-game look says so: raise LIFT by 3 u per degree of look-down past 20 degrees. It costs one SetFollowConfig per 6 u, which
  `easeCamera` already rate-limits.
- These numbers assume FOCAL 720, CS2's 90 degrees across 4:3 (73.7 degrees vertical). That FOV is unverified for custom cameras
  (02_cfg_hud.js:6-7, HUD.md:185). If the real FOV differs, the px figures scale and the clear-air geometry holds.

Config (new keys, best placed in `04_cfg_heli2.js` so 00_config stays as is):

```js
CONFIG.HELI.CAM = Object.assign(CONFIG.HELI.CAM, { FUP: 150, LIFT: 140, LIFT_FAST: 150, BACK: 620, BACK_FAST: 760, CLIP_PAD: 16 });
Object.assign(CONFIG.HELI_MODELS.hip,     { CAM: { BACK: 800, BACK_FAST: 940, LIFT: 180, LIFT_FAST: 190 } });
Object.assign(CONFIG.HELI_MODELS.hip_gun, { CAM: { BACK: 800, BACK_FAST: 940, LIFT: 180, LIFT_FAST: 190 } });
// apache uses CONFIG.HELI.CAM. TAU 0.5, MIN_STEP 6, EVERY 2/64, RETURN 0.3 unchanged.
```

A helper `camCfg(h)` returns `Object.assign({}, CONFIG.HELI.CAM, h.M.CAM || {})`.

### 4.2 Functions to change (30_heli.js)

1. **`setSeatCamera`** (chase branch, :317-321):
   - `p.camBack = p.camSentBack = K.BACK; p.camLift = p.camSentLift = K.LIFT;`
   - Send `followOffset: v3(0, 0, K.FUP), cameraOffset: v3(-K.BACK, 0, K.LIFT)`, with `K = camCfg(h)`.
   - Riders take the same branch and get the same view.
2. **`easeCamera`** (:333-343):
   - Ease both values with speed s = clampN(h.speed / V_FWD, 0, 1): `want back = BACK + (BACK_FAST-BACK)*s`, `want lift = LIFT + (LIFT_FAST-LIFT)*s`.
   - Same TAU. Send when either moved MIN_STEP (rate limit EVERY).
   - Send `cameraOffset: v3(-p.camBack, 0, p.camLift)`, then store `p.camSentBack`, `p.camSentLift`.
3. **`pilotCam`** (:840-844), the camera the player really has:
   - Basis: `B = angleBasis({ pitch: eye.pitch, yaw: eye.yaw, roll: 0 })`.
   - Pivot: `piv = heliOrigin(h) + (0, 0, K.FUP)`.
   - Wanted position: `want = piv - B.f*sentBack + B.u*sentLift`. Use the sent values, as Skylark's chase camera does.
   - Clip mirror (`clipCameraOffset: true`): one `Instance.TraceLine({ start: piv, end: want, ignoreEntity: hitIgnore, ignorePlayers: true })`.
     On a hit, `cam = piv + (want - piv) * max(0, fraction*len - CLIP_PAD)/len`. Store it as `p.camClip` (0..1) for the HUD/debug.
   - Cost: one trace per seated chase viewer per tick, at most 4 pilots plus riders. It may run every 2 ticks (the camera returns at
     RETURN 0.3 anyway).
   - **Assumption to check in game**: that CS2 clips along pivot to camera, as the typings' "pulled in" suggests.
4. **`pilotAimPoint`** (:846-850):
   - The trace starts where the ray passes over the pivot: `skip = camKind === "cockpit" ? 20 : max(0, sentBack*dist(cam,piv)/|want-piv| - 40)`.
     In practice that is `sentBack - 40`, or less when clipped.
   - The old `camBack + 200` skipped 200 u of real world in front of the helicopter. With the ray now LIFT above the airframe nothing
     of ours is in the way, and `hitIgnore` already looks through every helicopter and rotor (10_util.js:406).
   - So a target 150 u past the nose can be aimed at. Today it cannot.
5. **No change** to `rocketDir`, `rocketCCIP`, `tickPilotGun`, `tickHeliGun`, the missile seeker or `tickMissileSeat`.
   - They already take `camPos` / `aimPt` from the two functions above.
   - Flexible guns (Apache chin gun MOUSE2, Mi-8TV A-12.7, the Mi-8 slick nose gun) slew to the centre-crosshair hit point.
   - Command missiles fly to it.
   - Fixed pods fire along the nose (BORE 1.5, GIMBAL 2: 01_cfg_heli.js:57). The rocket CCIP pip shows where they land, as BF does.
6. **`pilotSight`** (:880-891): no logic change.
   - The gun pip is traced from the muzzle along the slewed gun line, which is the second (parallax) trace.
   - In chase view the gun pip now lands on the crosshair once the gun has slewed. When the muzzle is blocked it lands short, and that
     is the truth.
   - Consider sending `bore` only in chase view. It is the nose line, which now sits about 20-25 % below the centre at range, and it
     helps rocket aim.
7. **Cockpit and gunner views are unchanged.** They use CONTROLLED_POSITION at `pilotEye` / `gunEye`.

### 4.3 Things deliberately not done
- A movable main crosshair, which would mean 12 px steps and HUD budget (section 3).
- Camera lag or a spring: FOLLOW_POSITION has no script-side lag beyond `cameraOffsetReturnStrength`. The hull is already
  `Move`d every tick, so the client interpolates.
- FOV: CS2 has no FOV call.
- A pitch-bias via SetEyeAngles: it fights the mouse, and Skylark's notes left this for the same reason.

## 5. Mock test plan (test/mock_heli_sim.mjs, new scenario "chase camera above the hull")

The stub `Cam` already stores `this.follow` (mock_heli_sim.mjs:30). The scenario reuses `heliOf`, `seat`, `takeOffAndHold` and `run`
from the cockpit scenario (:380-395).

1. **Config sent.** Press F to chase:
   - Apache: `follow.followOffset.z === 150` and `follow.cameraOffset` equals (-620, 0, 140).
   - Mi-8: (-800, 0, 180).
   - A rider seat gets the same.
2. **Hull below the crosshair.** For eye pitch 0, -10 and -20:
   - Project `heliOrigin + (0,0,70)` and the hub from `X.pilotCam` with the drawSight maths (d.f, d.u, FOCAL 720).
   - Fuselage at 200-280 px below centre; hub at 120 px or more below.
   - The ray's closest approach to the hit sphere (centre origin + HIT_UP 80, radius HIT_RADIUS 150, 00_config.js:120) is more than
     0 u, so the crosshair never covers the hull.
3. **Easing uses sent values.**
   - At V_FWD for 3 s: the last sent offset lies between (-620, 140) and (-760, 150), and the SetFollowConfig count is at most 1 per EVERY.
   - `X.pilotCam` equals piv + R(eye) * (sent offset) within 0.5 u.
4. **Clip mirror.**
   - A mock TraceLine wall 300 u behind the pivot: `pilotCam` sits at 300 - 16 u or nearer from the pivot along the offset, and
     `p.camClip` is less than 1.
   - With no wall, `p.camClip` is 1.
5. **Convergence.**
   - Hover at 600 u, eye pitch -15, flat mock ground: `X.pilotAimPoint` lies within 2 u of the analytic ray/ground hit.
   - After 1 s, the Mi-8 nose gun (`tickPilotGun`) and the Apache chin gun with the gunner seat empty have `st.dir` within 1 degree of
     muzzle-to-aimPt, unless clamped.
   - Gun pip within 24 u of aimPt.
6. **Near target.** A wall 250 u ahead of the nose: the aim point is on the wall. Today the +200 skip misses it, so this check fails
   on today's code. That is the regression proof.
7. **Regressions.**
   - The cockpit scenario (:380), the gunner convergence scenario and the missile command-guidance numbers still hold.
   - OVERHAUL_2.md #5: 37 degrees down lands within 3 u, 51 degrees within 11 u.
   - Then run the whole-game `test/mock.mjs` and `create/test/api.py --check src/*.js`.

## 6. In-game checks (cannot be settled in the mock)
1. The hull sits in the lower third, and the crosshair is in clear air over the disc at level and at 20 degrees down. This measures
   the custom camera's real FOV against FOCAL 720.
2. Hug a hangar or treeline in chase view: does the view pull in along pivot to camera, and do the chin-gun rounds still land on the
   crosshair? This tests the clip-mirror assumption.
3. Riders' view (same offsets) and the switch from cockpit to chase with F.
4. Optional LIFT-with-look-down, only if the disc under the crosshair at 30 degrees or more bothers.

## Files
- Geometry script and output: `out/scratch_ov5/helicam/geom.py`, `geom.txt` (CPU only, a few lines of arithmetic; no render needed).
