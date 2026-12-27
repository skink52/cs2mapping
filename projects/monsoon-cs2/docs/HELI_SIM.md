# Helicopter simulator model (overhaul 1, heli track)

How far this was checked: **simulated**. It passes `test/mock_heli_sim.mjs` and `test/mock.mjs`, but nobody has flown it in CS2 yet.
The feel, the camera smoothness, the cockpit eye points and the sight alignment can only be judged in game. They are listed at the end.

Code:
- `src/30_heli.js`: the "flight" section (`flightSim`, `velHold`, `simGround`, `tickDowned`), plus `tickSeat`, the sights, and the guns.
- `src/01_cfg_heli.js`: every constant. It extends `CONFIG` without editing `00_config.js`.

`CONFIG.HELI.MODEL = "arcade"` switches back to the older velocity-target model. The AI flies under either model.

## Controls (pilot)

| Key | Sim | Arcade |
|---|---|---|
| SPACE / CTRL | Moves the collective up or down. It stays where you leave it. | Climb / descend |
| W / S | Pitches the nose down or up (rate command). Above ETL the attitude where you let go is held (trim, up to 25°; fix pass 16 Dec, `SAS.TRIM`); in the hover the SAS brings the nose back to level. | Forward / back |
| A / D | Banks left or right (rate command). SAS levels it. | Strafe |
| Mouse | Acts as the pedals: the nose follows your view heading. Above ETL the SAS adds a coordinated bank. | Turns |
| SHIFT | Free look: the heading is frozen while it is held (fix pass 16 Dec: no longer also fine control). | |
| SHIFT + SPACE / CTRL | Fine control: cyclic and collective at 35 %. | |
| R | Hover hold on or off: holds position and height. Any cyclic key cancels it. CTRL under hold lets it down gently. | |
| F (LOOK_AT_WEAPON) | Switches between cockpit and chase view (pilot seat only) | Same |
| MOUSE1 | While the seeker shows LOCK: one homing missile. Otherwise human pilots fire rockets along the nose (CCIP pip), or the slewing nose gun (Mi-8 slick). See "Overhaul 4" below. | Same, rockets on the crosshair |
| MOUSE2 | Apache chin gun when nobody is in the front seat; Mi-8TV nose gun (overhaul 2) | Same |

Gunners: MOUSE1 fires and the mouse aims. Rounds converge on the reticle point, because the camera ray is traced and the gun fires from its muzzle at the hit point.
- Reticle states: `limit` when the gun is at its stop, `hot` when it is overheated or reloading.
- R loads a new belt.
- A human gunner holds an empty RPD (T) or M249 (CT) as a prop (`GUNNER_HELD = "dummy"`). It has a clip of 0 and a reserve of 0, and it is taken away on exit. Bots never get it.

## The model, one tick

1. **Collective**:
   - `h.coll` is 0..1, moved by keys at `COLL_RATE`.
   - The load is `coll x TQ_SCALE x Nr`. Torque `h.tq` (26 Dec, `SIM.POWER`, `powerFactor`) = load x what the flight state asks of the engine: 1 in a hover out of ground effect, 0.9 at the ground, 0.75 at 450-560 u/s, 1.05 at 1,000 u/s, part of the saving back in a climb, up to
     2 % for a hard turn against the rotor and riders; eased over 0.3 s. `POWER.ON = false`: the load alone, as before. Only the reading, OVERTORQUE and its damage go by it; droop, tail kick and lift stay with the load. The collective past 87 %, which speed
     makes free of damage, lifts nothing more (`POWER.CAP`): best climb unchanged. Table: `node test/mock_heli_sim.mjs only=torque`.
   - Above `ROTOR.AVAIL` (times engine power: `WEAK_POWER` below `WEAK_HP`), the rotor RPM `h.nr` droops. Otherwise the governor holds it at 1.
   - Above `TORQUE.WARN` for longer than `GRACE` s, the airframe takes `DMG` hp/s (counted in `stats.overtorque`).
2. **Cyclic**: the keys command a pitch or roll rate (`RATE_P`, `RATE_R`) through a first-order lag `TAU`, limited to `PITCH_MAX` / `ROLL_MAX`.
3. **SAS**: with the cyclic released, the attitude eases back to level, or to what hover hold asks for.
4. **Pedals**:
   - The yaw rate chases the mouse heading (`YAW.GAIN`, limited to `RATE` and `ACC`).
   - Weathercocking turns the nose into the airflow at speed.
   - Moving the collective kicks the tail against the main rotor's direction (`ROTOR_DIR`).
5. **Thrust** acts along the rotor disc axis:
   - `g x TW_MAX x Nr^2 x stall x (coll x k + inflow)`.
   - `k = 1 + ETL + ground effect - VRS loss`.
   - `inflow` is the flow through the disc: descending adds lift, climbing costs lift. In forward flight the gain grows with airspeed (`INFLOW.FWD`).
   - Speeds for these effects are taken across the disc (`edgeSpeed`), not including the sink rate.
6. **Vortex ring** (`VRS`):
   - Sets in when you sink faster than `VZ0..VZ1`, below `VH0..VH1` airspeed, with power applied (`COLL0..COLL1`). It costs up to `LOSS` of the thrust and most of the inflow damping.
   - Not with the engine out.
   - Recovery: forward cyclic.
7. **Drag**: quadratic per body axis plus a small linear term. 20 deg nose down while holding height gives about 700 u/s after 8 s, settling near 850.
8. **Read-outs** set every tick for `drawFlight`:
   - `h.ias` (u/s), `h.alt`, `h.vs`, `h.hdg` (compass, 0 = +y), `h.pitch`, `h.roll`, `h.coll`, `h.nr`, `h.tq`
   - `h.slip` (+ = moving to the right)
   - `h.view`: `cockpit` or `chase`
   - `h.hold`
   - `h.warns`, an array of `ENGINE OUT`, `ENGINE`, `PULL UP`, `VRS`, `LOW RPM`, `OVERTORQUE`
   - `h.warn`, the top warning as a string. It stays a string because `drawFlight` and `test/mock.mjs` use it, including `CEILING` and `LEAVING THE VALLEY`.

**velHold(h, want)** turns a velocity request (`vx vy vz yaw`) into stick positions:
- Horizontal: a PD on the speed error, plus the drag at that speed, turned into an attitude.
- Vertical: a climb error, solved for the collective through the same lift terms.
- The sink is capped near the ground and kept under the VRS onset in slow flight. The collective is capped at `HOLD.COLL_MAX`, which keeps the torque under the limit.

Users of velHold:
- AI pilots: `tickAIPilot` in `85_ai.js` is unchanged. Its request has no `mode` and is read as fwd/side/coll fractions.
- `letDown`, the AFK pilot, the bounds take-over, and hover hold.

**Landing (sim)**:
- Soft when the sink is under `LAND.VS`, the ground speed under `GS` and the tilt under `TILT`.
- A harder touchdown follows the old damage rules.
- To leave the ground, thrust / weight must exceed `LAND.LIFT`.

**Engine out**:
- At hp 0, with a human pilot, while airborne, and with an overkill of at most `ENGINE.OVERKILL`, the engine quits instead of the spin-in. A bot pilot, or more damage, gives the old crash.
- The rotor RPM then lives on the upflow: collective down keeps it up, holding collective bleeds it away.
- Survivable touchdown: under `AR_VS` / `AR_GS` / `AR_TILT`.
- Another `KILL_AFTER` hp of damage on the way down ends it.
- After a survived autorotation, the crew is put out and the airframe is scuttled after `SCUTTLE` s, with no blast. The kill goes to the last hitter.

## Cockpit camera and sights

- **Pilot eye** = pilot seat + `EYE_REL`. The camera is `CONTROLLED_POSITION`, unparented, and moved every tick with the hull's angles plus the mouse look.
- **Gunner eye** = `GUN.EYE`:
  - Mi-8: behind the door gun's receiver.
  - Apache: the front-seat sight line.
- **Aiming**: the guns trace from the camera and fire from the muzzle. A body-frame clamp limits each gun:
  - Mi-8 nose gun: +-25 deg yaw, +10 / -40 deg pitch, slewing 90 deg/s.
  - Apache chin gun: slews 160 deg/s.
- **Sights** go to `drawSight(p, {xhair, cam, pips:{gun, rkt, fpm, bore}})` in `70_hud.js`. They are skipped if that function is not there yet.
  - `rkt` is the rocket CCIP: a ballistic march with traces every `CCIP_EVERY` ticks.
  - `fpm` is the flight-path marker, shown above `FPM_MIN` u/s.
  - `bore` is the nose line.

## Tuning notes

| Change | Constant |
|---|---|
| Hover collective, climb margin | `TW_MAX` per model. Since PT9 (1.5 / 1.45 / 1.75) the Mi-8 hovers at about 63 % collective, the Apache at 55 % (were 70 % / 57 %). |
| Time to lift-off from cold | `CONFIG.HELI.SPOOL` (2.0 s since PT9, set in `01_cfg_heli.js`): lift-off at 0.9 of it. Keep `SOUND.START_LOOP` equal to it. |
| Twitchier cyclic | `RATE_P` / `RATE_R` up, `TAU` down |
| Less auto-levelling | `SAS.RETURN` down, or `ASSIST: "off"` |
| Top speed | `DRAG.F`, `DRAG.LIN` |
| Easier engine-out landings | `LAND.AR_VS`. It is generous on purpose: an 8-9 m/s touchdown is "survivable". |
| VRS harder or softer | `VRS.LOSS`, `VRS.VZ0` |
| Hard-touchdown log lines | `CONFIG.HELI.SIM.DEBUG = true` |

## Tests

- `node test/mock_heli_sim.mjs [verbose=1] [only=<name>]` runs in about 25 s. Scenarios:
  - Hover hold (both models)
  - Keys: takeoff, SAS, speed, hold, let down, landing
  - Full collective: rotor droop and overtorque damage
  - VRS onset and recovery
  - Engine out: flare survives, and holding the collective is lost
  - An AI-style velocity request flying a patrol and landing on its pad, plus `letDown`
  - Cockpit camera, F toggle, camera restore
  - Mi-8 nose gun reaching a target 30 deg down and 15 deg off the nose, plus `limit`
  - Rocket CCIP flown onto a target
  - Door gun convergence, reticle states, the held gun given and taken
  - Arcade fallback
- `test/mock.mjs` drives its simulated humans with arcade-style keys. Under `sim`:
  - the "flight envelope" set piece's rocket kill times out
  - those pilots fly into the ground
  - the seated-weapon invariant counts the held gunner gun

  Run it with `'cfg.HELI.MODEL="arcade"' 'cfg.HELI.GUNNER_HELD="off"'` for the old behaviour. Changes are requested from the test owner.

## Overhaul 2 (heli track, 16 Dec 2026): simulated, not compiled

Config: `src/04_cfg_heli2.js`. Code: `src/30_heli.js` (`activePads`, `parkSpare`, `onOwnPad`, `pilotKit`, the "sound" section).

- **One live helicopter a side** (`CONFIG.HELI.PER_SIDE = 1`). `loadHelis` ranks the pads by `CONFIG.HELI.PREFER[team]`
  (T: `hip_gun` then `hip`; CT: `apache`), then by pad number. A pad whose prop is missing goes last. With today's layout the live ones are
  `mv_heli_t_3` (Mi-8TV, pods) and `mv_heli_ct_1` (AH-64). The other pads' hull, wreck, rotor and tail props are parked out of the
  world each round. The rotor and tail are parked only for models that are not animated, so the Apache's missing rotor props are never
  looked up. Their pads stay as landing spots (`h.pads`): repair and re-arm work on any of the side's pads that has no live helicopter.
  `helis[team]` holds only the live one, so spawn-aboard, the AI and `!air` see one airframe. `RESPAWN` went from 45 to 60 s.
  `cfg.HELI.PER_SIDE=3 cfg.HELI.RESPAWN=45` gives back the old setup. With it, the whole-game mock produces exactly the same results as
  the build without this track's changes.
- **Apache pilot eye** (`HELI_MODELS.apache.EYE_ABS = [158, 0, 112]`, nose frame, wins over `EYE_REL`). It sits just outside the front
  windscreen on the centre line, 27 u above the nose top. It was measured from `apache_lod0.smd`: the windscreen is x 132..140 at
  z 90..103, the nose top z 82..85, and the tip x 197. The nearest vertex is 26 u away, clear of the ~15 u near clip. The gunner's sight
  eye (`GUN.EYE = [114, 0, 92]`) is unchanged.
- **Pilot kit out of the airframe** (`pilotKit`, called from `leaveHeli` for the "air" role after `equip`). It swaps the default pistol
  for `PILOT_PISTOL` (T `weapon_tec9`, CT `weapon_fiveseven`), plus one `weapon_healthshot` a life (`p.pilotMedLife` = `p.deployedAt`).
  A crash death gets nothing.
- **Guided missiles and the Mi-8TV nose gun: added in the integration pass** (see "Missiles" below). The heli track did not finish them.

### Missiles (integration pass, 16 Dec 2026)

**The keys below are history.** Since overhaul 4 a missile is fired with MOUSE1 at a LOCK; the SHIFT keys, arming and command guidance are gone ("Overhaul 4" below).

Config: `CONFIG.HELI.MSL` (shared numbers) and `HELI_MODELS.<kind>.MSL = { name, COUNT }` in `src/04_cfg_heli2.js`. Code: the missile
block in `src/30_heli.js` (`mslCfg`, `mslSeek`, `mslTrack`, `fireMissile`, `steerMissile`, `tickMissileSeat`, `tickMissileAI`,
`tickMissileTones`). The flying missile is a pooled `mv_rocket_N` prop like the rockets. It is an ordinary game mechanic, tuned for play,
not a model of any real weapon.

Both live airframes carry 4: the Apache `AGM-22` and the Mi-8TV `9M17 FALANGA` (names only).

| Key (pilot) | What happens |
|---|---|
| (always, in flight with missiles left) | The seeker looks along the pilot's view (the same camera ray as the sights; without free look that is the nose). An enemy helicopter inside `CONE` 8° between `MIN` 350 and `RANGE` 6500 u with a clear line is tracked: `MSL SEEKING` + amber diamond (HUD `missileState`, seek tone `mv.heli_missile_seek`). Held `LOCK_TIME` 1.2 s **inside `GATE` 35° of the nose** it locks: red box, `LOCK - FIRE`, lock tone. Outside the gate it stays at seek, the cue reads `NOSE ON TARGET` and the lock clock restarts. The mouse keeps the pedals, so the pilot turns the nose onto the target while seeking. |
| SHIFT + MOUSE1 | At LOCK: one homing missile (every `INTERVAL` 1.5 s, rails alternate). Not locked: rockets, as before overhaul 2 (a glance with SHIFT + MOUSE1 no longer spends a missile). |
| SHIFT, SHIFT (two presses inside `TAP` 0.35 s) | MSL ARMED (toast, the seat line reads `MSL ARMED n`, the cue `MSL ARMED`). Armed, MOUSE1 fires a missile (homing at a lock, else command guided) and no rockets. The same double-tap makes it safe again; an empty rail or leaving the seat disarms it. |
| Command guided | It flies toward the point under the pilot's crosshair until he leaves the seat (then to the last point). It leaves the rail up to `CMD_RAIL` 35° off the nose toward that point; a point more than `CMD_GATE` 60° off the nose is refused with `TOO STEEP: nose toward target` and the missile is kept. |
| Guidance | Homing leads the target by `LEAD` 0.8; it loses the target after `LOS_LOSE` 0.6 s behind terrain and flies on straight. The turn rate comes from a lateral acceleration budget, `LAT` / `CMD_LAT` 2100 u/s², capped at `TURN_MAX` 140°/s: about 120°/s off the rail, 55°/s at full speed (it was a flat 30 / 35°/s, a 4,200 u turn circle that missed anything 30° off the nose). The nose turns with a missile-only slew that limits the turn at any angle (the gun slew handed back the target direction at once past 170°, so a lock straight behind left the rail backwards). A homing shot leaves at most `RAIL` 10° off the nose. |
| MOUSE1 (no SHIFT, not armed) | Rockets, as before. |
| MOUSE2 | Mi-8TV: the A-12.7 nose gun (`PILOT_GUN.key = "alt"`). Apache: the chin gun as before. |

Speed builds from `LAUNCH` 700 + the airframe's own speed at `ACCEL` 2600 u/s² to `SPEED` 2200. A proximity fuze bursts it `PROX` 110 u
from the locked helicopter. Effects: `HELI` 70 hp to a helicopter hit (the Apache has 100, the Mi-8TV 160: two hits down either, one plus gunfire the Apache), `DAMAGE` 170 / `BLAST` 240 on
men, emplaced guns inside `GUN_DISABLE` 220 u knocked out. Life `LIFE` 7 s. Re-arm on any own pad: `COUNT` missiles in `REARM_TIME` 40 s,
one at a time ("PAD: MISSILES n/4").

The target is told: `MSL LOCK` while someone holds a lock on it, `MISSILE` while one homes on it (both lead the helmet sight's warning
lamps). AI pilots fire only locked missiles, after holding the enemy inside `AI_CONE` 6° of the nose for `LOCK_TIME x AI_LOCK` (1.8 s).
They never fly command-guided ones. A bot-flown airframe now also sets the seeker state, so its seek / lock tones play (fix pass).

CS2 limit (fix pass, review of overhaul 2): the seek and lock tones are `point_soundevent`s on the **shooter's** hull, so they are heard
by whoever is near the shooter (his crew, infantry under him), not by the target's crew. CS2 has no per-player sound. The target's
warning is the helmet lamp (`MSL LOCK` / `MISSILE`). An optional role `mslwarn` is read (the script loops it on the target's own hull while it
is locked or a missile is inbound), but no emitter or sound exists for it yet: a request to world-geo / audio. The pilot's cue is
turned off when he leaves the seat (`leaveHeli`), so a bail-out mid-lock leaves no LOCK cue on foot.

Sound roles: `msl` / `msl_b` (`mv.heli_missile`, alternating rails; falls back to `rkt`), `seek` and `lock` loops on their edges, and
`stop` (`mv.heli_turbine_stop`) when the engine goes off with the airframe alive.

Stats in `__mvDebug().stats`: `missiles`, `mslLocked`, `mslCommand`, `mslHits`, `mslHeliHits`, `mslProx`, `mslLost`, `mslRearms`,
`mslArm` (double-taps), `mslSteep` (refused command shots).

Tests: `mock_heli_sim.mjs` "overhaul 2: missiles" (AI lock and homing hit on a crossing target, command guidance following a moved
crosshair point, pad re-arm in 40 s), and `mock.mjs ... scenario=overhaul2` (seek → lock time, the target's warning, the HUD cue, a homing
hit on a helicopter sliding sideways, a command-guided hit on the crosshair point, the re-arm, the Mi-8TV's MOUSE2 gun).
Fix pass: `mock_heli_sim.mjs` "fix pass: missile gate, off-boresight homing, steep command shots" (a target 90° off the nose is never
locked; 18/18 homing shots hit at 0 / 20 / 30° off the nose, 800-3,000 u, crossing at 0 / 500 u/s; a forced shot at a target behind
leaves at most 10° off the nose and turns at most 2.2°/tick; command shots 37° and 51° below the nose land 3 u and 11 u off, inside the
240-u blast), and in `scenario=overhaul2`: SHIFT + MOUSE1 with no lock fires rockets, not a missile; a double-tap arms; armed MOUSE1 fires
a command-guided missile and no rockets.

### Sound

Each emitter is a `point_soundevent` named `mv_heli_<t|ct>_snd_<role>`. One set covers a side, because a side has one live
helicopter; a per-pad name `mv_heli_<tag>_snd_<role>` also works. At load, `SetSourceEntity` binds each one to the live hull.
`tickHeliAudio` drives them with `StartSound` / `StopSound`, and fires only when a state changes. CS2 has no per-player sound and no
script-set pitch or volume on a `point_soundevent`, so the engine is a set of states:

| role | soundevent (contract) | when |
|---|---|---|
| rotor | `mv.heli_mi8_rotor_loop` (t) / `mv.heli_uh_rotor_loop` (ct) | fix pass: from `START_LOOP` (2.0 s since PT9, was 3.0) after the turbine start (the start's last 1.2 s fade into it, SOUNDS.md), at once on a warm restart; on a commanded shutdown on the ground it stops `STOP_OVERLAP` 0.35 s into the stop sound (which carries the blades running down); airborne without the engine (autorotation) it runs while the rotor turns above `ROTOR_OFF` 0.15 |
| cockpit | `mv.heli_cockpit_loop_ru` / `_us` | loop while the engine runs and someone is aboard |
| start | `mv.heli_turbine_start` | once, when the engine is commanded on from cold (rotorSpeed < 0.5) |
| stop | `mv.heli_turbine_stop` | once, when the engine is commanded off (pilot out on the ground, flame-out), not when the rotor has nearly stopped |
| spool | `mv.heli_turbine_spool` | torque up by 0.25 within 0.6 s (a collective pull), or at lift-off; at most every 2.5 s |
| lowrpm / overtq | `mv.heli_warn_lowrpm` / `mv.heli_warn_overtq` | loop while the LOW RPM / OVERTORQUE warning has held 0.4 s |
| gun_a, gun_b, gun_c | `mv.heli_gun_m230` (ct) / `mv.heli_gun_a127` (t) | pilot or chin gun, round robin, every `SOUND_EVERY` (2) rounds |
| door_a, door_b, door_c | `mv.heli_gun_pk_door` (t) / `mv.heli_gun_m60_door` | door gun, round robin |
| rkt_a, rkt_b | `mv.heli_rocket` | rocket pair, round robin |

The round robin moves on only on rounds that make a sound, so two emitters also alternate. Samples should be 0.5-0.7 s, tails
included. Without the new emitters, the overhaul-1 ones are used as before (`mv_heli_eng / gun / gun2 / rkt_<tag>`).
`CONFIG.HELI.SOUND.ON = false` turns the new states off. Only CS2 can confirm whether a loop restart is heard as a click, and whether
the listener is the parked pawn or the custom camera.

"Commanded" (fix pass, review of overhaul 2) is the flight model's spin request `h.wantSpin`: a pilot aboard, or airborne, and no
flame-out on the ground. Before the fix the states followed the rotor speed: the loop came in 0.9 s after light-off over the start sound
(double level for 2-3 s), and on a shutdown the loop cut out about 2.5 s after the pilot left with the 7 s stop starting only once the rotor
had nearly stopped. `respawnHeli` and `recallHeli` call `heliAudioOff`, so a round reset no longer plays a shutdown whine on the pads.

Tests: `node test/mock_heli_sim.mjs` runs the flight scenarios with `PER_SIDE = COUNT`, plus the scenarios "overhaul 2: one a side,
pilot kit, Apache eye, sound states" and "fix pass: engine sound timing" (the rotor loop 3.0 s after the start, the stop as the pilot gets
out with the loop off within `STOP_OVERLAP`, no stop from a respawned airframe).

## Overhaul 4 (heli weapons track, 17 Dec 2026): simulated, not compiled

skink52 on mv-1.0.1: the lock did not guide the missiles, rockets and missiles were "flying bricks" with no exhaust, the rockets were too
strong against infantry (4 a base reload, single shots L, R, L, R), a killstreak should earn a barrage loaded at the base, and a PILOT
pressing E should fly, not gun. Design: docs/OVERHAUL_4.md (R1-R3, section 8).

**Why the lock did not guide.** MOUSE1 at a LOCK fired the unguided rocket pods; the homing missile needed SHIFT + MOUSE1, and SHIFT is
also free look, so pressing it swung the look line and the seeker off the target. The double-tap SHIFT "MSL ARMED" shot was command
guided (it followed the crosshair) and used the rocket prop, so it looked like a rocket too. Now:

| Pilot input | Before (mv-1.0.1) | After |
|---|---|---|
| MOUSE1, no lock | a rocket pair (Apache 12, Mi-8TV 40 a load) | one rocket, pods alternating L / R, 0.35 s apart while held; 4 a pad stop |
| MOUSE1 at LOCK | a rocket pair | one homing missile (`MSL AWAY`); it curves onto the helicopter |
| SHIFT + MOUSE1 at LOCK | a homing missile | free look + the same as MOUSE1 |
| 2x SHIFT, then MOUSE1 | a command-guided missile | gone |
| MOUSE1 with a barrage loaded | - | the barrage: 16 rockets rippled 0.1 s apart while held |

A missile with no target (lock lost at the press, scripted shots) leaves at most `MSL.FREE_RAIL` (20) deg off the nose toward the
crosshair point and flies straight. Missiles fly on their own props, pool slots 13-16 (`CONFIG.HELI.FX.MSL_SLOTS`); rockets and the AT
kit use 1-12.

**Numbers** (`HELI.ROCKET`, `HELI_MODELS`):

| | mv-1.0.1 | overhaul 4 |
|---|---|---|
| rockets a load | Apache 12, Mi-8TV 40 | 4 each |
| re-arm | 50 s / 30 s for the load, in pairs | 20 s for 4, one at a time; not while a barrage is loaded |
| per press | a pair, 0.6 s | one, 0.35 s, L R L R |
| BLAST radius / DAMAGE | 300 / 150 | 120 / 110, plus DIRECT 150 on a body hit (the rocket's path through the 44 u chest sphere) |
| GUN_DISABLE / HELI | 260 / 90 | 200 / 90 |
| a man (hp left of 100), rocket from a 60 deg dive | dead to about 100 u | direct or through his body: dead; 50 u: 56; 60 u: 63; 100 u: 93 |
| barrage rocket | - | BLAST 300, DAMAGE 150 (the old rocket): 60 u dead, 120 u: 22 hp left |

**Barrage** (`HELI.BARRAGE`). Kills by an airframe's gun, rockets or missile (`dmgSrc` heligun / helirocket / helimissile) count for
the player in its pilot seat, the gunner's included; barrage kills never count. 5 make a token (at most 1 held; the streak does not grow
while one is held); his death resets the streak, not the token. On his own pad (landed, the normal pad rules) the token loads in LOAD 3 s:
`BRG 16` replaces the rockets on the weapon line, toast `BARRAGE LOADED`. MOUSE1 ripples it (0.1 s, spread 0.02). Deviation from the
design note: an unfired barrage stays loaded through later pad stops (rockets do not re-arm over it) rather than being lost. Bots earn
and use it (AI 1): an AI pilot holding a token waits on the pad for it, and with it loaded picks the largest enemy group (at least AI_MIN
2 within AI_RADIUS 320 u) as its strafe target and fires until it is empty. AI strafes otherwise end after STRAFE_ROCKETS 2.

**Seat rule** (R1). `pilotClass(p)`: track A's `isPilot(p)` when it exists (typeof guard), else the old air role. A PILOT on E gets the
pilot seat when it is empty or a bot holds it; anyone else the gunner seat, else a rider seat; bots keep `h.owner`. Prompts `E  FLY`,
`E  GUNNER`, `E  RIDE`. Seat hints: one first-time toast per seat kind per player per map; the seat info line is at most 5 words; the key
list is on !controls only.

**Exhaust.** Models from `tools/mv_ordnance.py` (a project tool; the shared `fx_models.py` is untouched): `mv_rocket` (46 u, olive,
red-brown warhead, 4 wrap fins, dark nozzle, self-lit throat and an 18 u flame cone) and `mv_missile` (64 u, pale, dark seeker, canards and
cruciform wings, a 26 u flame). Nose +x, nozzle exit at x -23 on both. Trail: stock `particles/burning_fx/gas_canister_trail.vpcf`
(pak01; children gas_cannister_trail_smoke / _embers / _smoke_fire), one `info_particle_system` per slot, `mv_rocket_fx_<n>`, placed 26 u
behind the prop's origin facing aft and parented to `mv_rocket_<n>` in the map (`parentname`); `trail(i, on)` fires Stop then Start
(0.03 s later) at launch and Stop at the burst, park or round reset. Sound: the existing launch events (`mv.heli_rocket`,
`mv.heli_missile`, a 3.2 s motor sound) on the hull; no new sound event.

Tests (`node test/mock_heli_sim.mjs`): "overhaul 4: rockets" (4 a load, exactly 4 from a 3 s hold, L R L R by launch side, 0.35 s apart,
none until a pad, no re-arm in the field, 4 back one at a time in about 20 s), "rocket warhead" (direct / 30 u kill, 50 / 60 / 100 u live,
the barrage warhead still kills at 60 u), "missiles" (no lock: one rocket, no missile; a lock on a helicopter crossing at 450 u/s 2200 u
out, MOUSE1, a missile on a missile prop that curves 17 deg and hits), "barrage" (gunner kills count, others do not, 5 earn one, one
held, death resets the streak, not loaded in the air or in the field, loaded on the pad in 3 s, no rocket re-arm over it, 16 rippled,
then 4 rockets again), "seat rule" (with an `isPilot` stub). The overhaul 2 / fix pass missile scenarios now check the unlocked
straight shot instead of command guidance.

## Overhaul 5: chase camera above the hull (helicam track, 18 Dec 2026): simulated, not compiled

skink52: the third-person crosshair was "straight through the helicopter". Design and the Battlefield research: `docs/OVERHAUL_5_HELICAM.md`.
The old chase offset `(-420, 0, 0)` put the centre ray through the followed point 110 u over the origin, between the belly and the hub.

- **Camera.** FOLLOW_POSITION with `followOffset (0, 0, FUP)` (the pivot at the rotor hub) and `cameraOffset (-BACK, 0, LIFT)` in the
  eye frame, so the hull drops into the lower third and the centre crosshair is clear air over the disc. Numbers per airframe:
  `camCfg(h)` = `CONFIG.HELI.CAM` (00_config.js: the Apache's) with `HELI_MODELS[kind].CAM` over it (04_cfg_heli2.js: Mi-8 and Mi-8TV).

  | airframe | FUP | BACK / BACK_FAST | LIFT / LIFT_FAST | CLIP_PAD |
  |---|---|---|---|---|
  | Apache | 150 | 620 / 760 | 140 / 150 | 16 |
  | Mi-8, Mi-8TV | 150 | 800 / 940 | 180 / 190 | 16 |

  TAU 0.5, MIN_STEP 6, EVERY 2/64, RETURN 0.3 unchanged. `CAM.UP` 110 is the pre-overhaul-5 pivot, read only by `test/mock.mjs`.
- **`setSeatCamera`** sends the normal offset (riders take the same branch). **`easeCamera`** eases BACK and LIFT toward their
  `_FAST` values with speed / V_FWD and sends when either moved MIN_STEP, at most every EVERY; `p.camSentBack` / `p.camSentLift` hold
  what the client has.
- **`pilotCam`** rebuilds the camera from the SENT offset (as Skylark's `cameraRay`): pivot - f * back + u * lift. It mirrors
  `clipCameraOffset` with one trace pivot -> camera (hitIgnore, players ignored): on a hit the camera sits CLIP_PAD short of it, and
  `p.camClip` keeps the share of the offset left (1 in the open). One trace per chase viewer per tick, kept for the tick (`p.camCache`).
- **`pilotAimPoint`** starts the chase trace 40 u before the point where the centre ray passes over the pivot (`back * camClip - 40`), not
  `camBack + 200` u out: nothing of ours is under the ray now, and a target just past the nose is aimed at. The guns, missiles and the
  rocket CCIP already take `camPos` / `aimPt` from these two, so the flexible guns converge on the centre crosshair (the Battlefield method)
  and the fixed pods keep their CCIP pip. Cockpit and gunner views are unchanged.

Test: `node test/mock_heli_sim.mjs only=chase` ("chase camera above the hull"), both airframes:

| check | Apache | Mi-8 |
|---|---|---|
| sent followOffset z / cameraOffset | 150 / (-620, 0, 140) | 150 / (-800, 0, 180) |
| hull (origin + 70) below centre at 0 / 10 / 20 deg look-down, FOCAL 720 | 255 / 249 / 239 px | 234 / 229 / 222 px |
| hub below centre | 155-156 px | 162 px |
| centre ray clear of the hit sphere (HIT_UP 80, R 150) | 60 / 59 / 56 u | 100 / 99 / 96 u |
| after 3 s of W (about 540 u/s): sent offset, sends | (-688, 0, 145), 11 | (-863, 0, 185), 10 |
| pilotCam vs pivot + R(eye) * sent offset | under 0.5 u, camClip 1 | same |
| wall 300 u behind the pivot | camera 284 u back, camClip 0.41 | 284 u, 0.33 |
| wall 180 u past the pivot (the old `camBack + 200` skip started its trace 200 u past the pivot, inside it) | aim point on it (180 u) | same |
| look-down 15 (Apache) / 10 (Mi-8), aim point vs the analytic ray / ground hit | under 2 u | under 2 u |
| pilot gun (chin, MOUSE2 / nose gun) vs muzzle -> aim point after 1 s | 0.01 deg, not clamped | 0.01 deg |
| gun pip from the aim point | 11 u | 6 u |
| a rider's chase view | same offsets as the pilot | same |

The other scenarios' numbers did not move (the missile, rocket and gun convergence notes are the same as before the change).

In game (`docs/OVERHAUL_5_HELICAM.md` section 6): the hull in the lower third and the crosshair over the disc (this measures the
custom camera's real FOV against FOCAL 720); hugging a hangar or a treeline, whether CS2 pulls the camera in along pivot -> camera
as the mirror assumes, and whether the airframe's own collision pulls it in when looking up past the tail (the mirror looks through
every helicopter); riders' view; the F switch; an optional LIFT increase with look-down past 20 deg if the disc under the crosshair bothers.

## Playtest 9 (22 Dec 2026): faster take-off, the second helicopter, two pads a side. Simulated, not compiled, not seen in game

Source: `docs/PLAYTEST_9_ISSUES.md` issues 4 and 7 (and the script side of 5/6).

### Issue 4: faster take-off and altitude change (config only)

skink52: the helicopters are great to fly but "slightly too simulator-like". Two things made them slow:
- Lift-off waits for the rotor spool. `simGround` lets go at 0.9 of `SPOOL`, and `SPOOL` was 3.0 s, so every airframe sat 2.7 s on the pad from cold.
- The thrust margin at the 87 % collective you can pull before OVERTORQUE was small, and hover hold asked for a 200 u/s climb that velHold could not reach under its 0.85 collective cap.

The changes:

| Key | Was | Now | File |
|---|---|---|---|
| `CONFIG.HELI.SPOOL` | 3.0 | 2.0 | `01_cfg_heli.js`, as an override, so `00_config.js` is untouched |
| `HELI.SOUND.START_LOOP` | 3.0 | 2.0 | `04_cfg_heli2.js` (the rotor loop comes in at the new lift-off) |
| `TW_MAX` Mi-8 / Mi-8TV / AH-64 | 1.35 / 1.3 / 1.7 | 1.5 / 1.45 / 1.75 | `01_cfg_heli.js` |
| `SIM.COLL_RATE` | 0.7 | 0.85 | `01_cfg_heli.js` |
| `SIM.HOLD.VZ` | 200 | 280 | `01_cfg_heli.js` |

These stay as they were: `TQ_SCALE`, `TORQUE`, `INFLOW.UP`, `LAND.LIFT`, `VRS`, bounds and ceiling, rockets, pads, and `SPAWN_GUARD` 3 s (lift-off at 1.8 s is still inside it).

The numbers come from the probe in the investigator's harness (`only=pt9`), run against the shipped config. A pilot holds SPACE up to 100 % torque:

| | Mi-8 | Mi-8TV | AH-64 |
|---|---|---|---|
| Lift-off from cold | 2.70 -> 1.81 s | 2.70 -> 1.81 s | 2.70 -> 1.81 s |
| Up to 300 u | 6.06 -> 4.34 s | 6.52 -> 4.55 s | 4.80 -> 3.80 s |
| Up to 1000 u | 11.4 -> 8.08 s | 12.9 -> 8.66 s | 7.75 -> 6.59 s |
| Peak climb | 136 -> 190 u/s | 117 -> 173 u/s | 251 -> 265 u/s |
| Hover hold + SPACE for 3 s | +169 -> +297 u | +123 -> +256 u | +413 -> +483 u |

- The CTRL descent is unchanged, about -265 u in 3 s.
- No OVERTORQUE in any of these runs.
- Rejected: less climb damping (`INFLOW.UP` 0.0006-0.0007) made the altitude bob; the trimmed-cruise check went from 0 to 22 late key changes. AH-64 `TW_MAX` above 1.75 put the VRS-onset check at its limit.
- AI pilots fly through the same `TW_MAX` and spool, so they climb and spool faster too. Balance numbers are under "Balance" below.

Test change: in `test/mock_heli_sim.mjs`, the chase-camera scenario holds at 480 u, was 600. The faster climb overshot the 600 u hover-hold target. From 537 u, the 10-degree look-down ray of the gun-pip check landed past the Mi-8 nose gun's 4,600 u range, so the pip went to `SIGHT.FAR`. That was a test artefact. At 480 u the pip is 0-11 u from the aim point again.

### Issue 7: a second helicopter per side

**Rule** (skink52): when a team's OWN remaining tickets fall below 200, that team gets a second helicopter.
- That part is judged on each team's own count, holds for the rest of the round and is reset on a new round, like the tickets.
- **Added 22 Dec (skink52, in place of the points bonus for the losing side):** a team more than `SECOND.BEHIND` (100; it was 200 for some hours) tickets behind gets it early, whatever its own count. The leader does not.
  This part is not latched. While the gap stays over `BEHIND - BEHIND_HYST` (80) a lost one is replaced as usual. Once it has closed further, the airframe in the game stays until it is lost and is then not
  replaced, until the gap passes 100 again (and then not before the lost one's respawn time is over). `BEHIND: 0` switches it off. Code: `secondDue`, `relockOne`.
- The code tests `game.tickets[team] < SECOND.BELOW`, with `BELOW` 200, in the battle phase only.

Config (`src/04_cfg_heli2.js`):
`CONFIG.HELI.SECOND = { ON, BELOW: 200, BEHIND: 100, BEHIND_HYST: 20, AI: true, ANNOUNCE: 6, PAD: { 2: 2, 3: 2 }, PREFER: { 2: ["hip_gun", "hip"], 3: ["apache"] } }`.

Code (`src/30_heli.js`):
- **`padCount(team)`** gives the side's pad count from `LAYOUT[t|ct].pads`: 2 with the PT9 layout, 3 on older builds. It falls back to `HELI.COUNT`. `activePads` loops over it. It is exported for `20_players.js nearOwnPad`, which J4 owns.
- **`activePads(team)`** has a new `reserve` field.
  - The reserve is `SECOND.PAD[team]` when that pad has its prop. That pad is then never taken as a live pad.
  - Otherwise it is the best spare by `SECOND.PREFER`, then by pad number.
  - It is empty when `SECOND` is off or every pad is live (for example `PER_SIDE = COUNT` in the flight tests).
- **`makeHeli(team, n, extra)`** builds one airframe and measures its props where the map put them. It was split out of `loadHelis`.
- **`loadHelis`** builds the live airframes as before, then the reserve.
  - The reserve is measured, then its props are parked (`parkSpare`), and it is marked `h.reserve` and `h.locked`.
  - It is stored in `heliReserve[team]`, kept out of `helis[]` and `allHelis`, and gets `secondUp[team] = false`.
- **`tickSecondHeli()`** runs every think (the 90_main hook).
  - It unlocks a side's reserve once that side's tickets are below `BELOW`. It waits while another airframe, live or stolen, stands within `PAD_RADIUS` of the reserve pad.
  - If it sees `game.round` change, it relocks first. That covers a missing resetRound hook.
- **`unlockSecond`**:
  - puts the reserve into `helis[team]` and `allHelis`;
  - runs `respawnHeli`, so the airframe is on its pad at full health, with the spawn guard and the steal guard;
  - shows an `ANNOUNCE`-second banner to the side ("SECOND <label> READY") and puts a feed line on each side.
- **`relockSecond()`** handles only an unlocked reserve, so calling it twice does nothing.
  - Anyone aboard gets out, and a stolen reserve goes home first.
  - The airframe leaves the lists and is respawned, then locked, and its props are parked.
  - J4 calls it from resetRound before the soft-reset helicopter loop. A hard reset rebuilds everything through `loadHelis`.
- **`damageHeli`** returns early on `h.locked`. A parked reserve's props sit out of the world, and a hit by entity name still does nothing.
- **`heliSoundLoad`**: the reserve looks up only its per-pad set `mv_heli_<tag>_snd_<role>`, never the side's set, which stays bound to the first airframe. Without a per-pad set it falls back to the legacy per-pad emitters (`mv_heli_eng / gun / gun2 / rkt_<tag>`), which give the rotor loop and the guns but no start, spool or warning sounds. The live airframe is unchanged: the side's set first, then per-pad.

Other files:
- **`src/32_steal.js awayPad`** never parks a stolen enemy airframe on a reserve pad, whether it is locked or not.
- **`src/85_ai.js`**: the AI director wants one more AI pilot for a side while its second helicopter is up (`SECOND.AI`). A bot flies it if no human PILOT does. The PILOT class max is already 3.

Respawn and tickets: a lost second airframe comes back after the normal `RESPAWN` (60 s) on its own pad. `LOSS_TICKETS` is 0, so losing it costs nothing.

Review fixes (PT9 adversarial review, simulated):
- `tickSecondHeli` also waits while a burning wreck (`wreckOut`) lies within `PAD_RADIUS` of the reserve pad, at most `WRECK_TIME` 40 s, so the second airframe does not appear inside the first one's wreck.
- `makeHeli` measures `groundOff` and the rotor / tail hubs only while the hull stands on its pad (2D under 64 u, height under 130 u). A script reload (`OnScriptReload` -> `loadPoints`) used to measure a parked reserve, or any airframe in flight, where it was. An airborne one then got a `groundOff` of up to 120 and a wrong hub for the rest of the map. Off the pad, the defaults are used: `groundOff` 0, since the map puts every hull at its pad's z, and `M.HUB` / `M.TAIL`.
- Known and left as they are:
  - Any airframe standing on the reserve pad holds the unlock back, including an enemy one landed there on purpose. A manned one can be shot. An empty one goes home after `ABANDON`.
  - A player standing on the pad when the airframe appears is not pushed clear. Every respawn already works this way.
  - The first airframe may still land on the reserve pad to repair. If the second respawns while the first stands there, the two overlap until one lifts off.

**Pads.** The PT9 layout (`tools/layout.py PT9_PADS`, `mv_models.HELI_ON_PAD`) has:
- T pad 1 east, the live Mi-8TV;
- T pad 2 south, the second airframe, a Mi-8TV as well;
- CT ct_1 live and ct_2 the second, both AH-64s.

So each side's second airframe is the same type as its first. On the ov6 / 7a 3-pad builds the T reserve is pad 2 south, a slick Mi-8: the rule works there, only the airframe differs.

**Gameplay effect.** The losing side crosses 200 first, so it gets its second gunship first and keeps two for longer: a catch-up. In the bot logs the winner usually crosses 200 too, later in the round.

### Balance (sim_balance, 22 Dec, simulated)

Setup:
- `test/sim_balance.mjs` with 32 players, 6 workers, on seed sets 101 / 2001 / 4001 / 6001.
- The runs use a two-pad PT9 world snapshot built in scratch from out/layout.json and out/entities.json: T east (live) and south, CT ct_1 and ct_2, two Mi-8TVs and two AH-64s, and a per-pad sound set on pad 2. The script build carries the same layout and has the two 90_main hooks.
- "base" is the pre-PT9 build of these five files on that same world.
- "tune only" is PT9 with `cfg.HELI.SECOND.ON=false`.
- Scratch: `pt9/impl/J1_heli/bal/`.

| build | set | T win % per set | pooled | round median | airframes lost T : CT | life median T / CT s | matches |
|---|---|---|---|---|---|---|---|
| base | bots | 59 / 51 / 45 / 46 | 50 % | 12:38 | 704 : 623 | 98 / 134 | 320 |
| tune only | bots | 58 / 52 / 60 / 65 | 59 % | 12:37 | 285 : 299 | 99 / 135 | 160 |
| PT9 (tune + second) | bots | 61 / 48 / 50 / 62 | 55 % | 12:26 | 822 : 752 | 97 / 121 | 320 |
| base | mixed | 60 / 54 / - / 50 | 55 % | 16:59 | 531 : 558 | 104 / 182 | 240 (set 4001 overran the watchdog's max) |
| PT9 | mixed | 50 / 52 / 46 / 44 | 48 % | 16:39 | 665 : 759 | 136 / 160 | 320 |

Reading:
- The base bots row matches the 21 Dec outcrop-balance final exactly (50 %, 704 : 623), so the snapshot reproduces it.
- The tune on its own tilts the bots set toward T, 50 -> 59 %. The Mi-8s gain far more climb than the AH-64.
- The second helicopter pulls it back to 55 %. The losing side gets its second airframe first, so it works as a catch-up.
- 55 % is the top edge of the 45-55 % target, and sets 101 and 6001 are at 61-62 %. Watch it in the next playtest. If it holds, the first lever is the AI Mi-8TV (`HELI_MODELS.hip_gun.AI.RTB_HP` or `PATROL_OFF`), because the bots set is AI-only for pilots.
- Mixed 48 % is inside the band. Round medians 12:26 (bots) and 16:39 (mixed) are inside 12-20 min.
- Airframes lost T : CT differ by 9 % (bots) and 14 % (mixed), inside the 25 % target. More airframes are lost in total, because the second ones fly and die.

### Tests (`test/mock_heli_sim.mjs`)

30 scenarios. The new one is "PT9: second helicopter at own tickets < 200". It checks:
- one locked reserve a side on `SECOND.PAD`, never a live pad;
- the reserves are outside `helis[]` and `allHelis`, their props are parked, and they take no damage;
- the side's sound set is bound only to the first airframe, and the reserve is on its per-pad set;
- nothing happens in the prep phase, and nothing at exactly 200;
- T at 199 unlocks T only, and CT at 500 stays locked;
- the reserve stands on its pad at full health with the guard on, and gets one feed line per side;
- the unlock is latched: no second unlock at 50;
- CT at 199 waits while its reserve pad is occupied, then unlocks;
- `awayPad` never returns a reserve pad;
- a destroyed second airframe is back after `RESPAWN`;
- a new round relocks both, with the pilot out and the props parked, and a second relock does nothing;
- a stolen second airframe goes home and is relocked;
- `SECOND.ON` false builds no reserve.

Other test changes:
- The stand-in world now has pad props only up to the layout's pad count.
- `heliOf()` is clamped to that count.
- The "one a side" check counts `padCount` pads, and its spare is whichever pad is not live.
- The slick Mi-8 nose-gun scenario finds the slick by kind, and skips with a note when the layout has none (the PT9 layout has two Mi-8TVs).

The suite passes on the current 3-pad layout and on a 2-pad PT9 layout patched into a scratch copy, with T as hip_gun + hip_gun or hip_gun + hip.

## Only CS2 can confirm

- Overhaul 2: the Apache view from outside the windscreen (nose in view, no clipping at speed, the camera keeping up with the hull),
  the sound states, and the Five-SeveN, Tec-9 and medi-shot on bail-out.
- Missiles: the seeker cue on the target at 16:9 and 4:3, the lock time feeling fair (1.2 s), whether a locked missile can be
  out-turned at speed, and the MISSILE / MSL LOCK lamps on the target.
- Overhaul 4: the trail particle following a prop moved by Move every tick (parented in the map), its look (flame, smoke length), the
  self-lit flame cone in daylight, the lock cue being obvious enough, rockets feeling useful against vehicles but not infantry.

- Eye points: no clipping into the cabin, and the canopy not inside the near clip.
- Whether a `CONTROLLED_POSITION` camera moved every tick looks smooth.
- Whether F (LOOK_AT_WEAPON) reaches a frozen pawn.
- The held MG's viewmodel and crosshair on a 0.02-scale pawn under a custom camera.
- Whether the pips line up with the HUD's projection.
- Flight feel, autorotation feel, door gun convergence in play.
- PT9 issue 4: cold start to wheels-up in about 2 s, 300 u in about 4.5 s, the turbine start and the rotor loop lining up with the
  lift-off, hover hold with SPACE / CTRL, no OVERTORQUE warnings in normal flying ("a little faster", not arcade).
- PT9 issue 7, with a test build where `CONFIG.HELI.SECOND.BELOW` is about 485:
  - the second airframe appears on the right pad (T south, CT ct_2);
  - the banner and feed lines reach the right sides;
  - an AI pilot takes it when no human PILOT does;
  - both airframes keep their own sounds (this needs the per-pad sound set in the map);
  - a round restart relocks it and parks its props;
  - a second human PILOT can take it (a server ClassLimits `pilot:1` in the plugin's Config.cs would block him).
