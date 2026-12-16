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
| MOUSE1 | Human pilots fire rockets along the nose (CCIP pip), or the slewing nose gun (Mi-8 slick) | Rockets on the crosshair |
| MOUSE2 | Apache chin gun when nobody is in the front seat | Same |

Gunners: MOUSE1 fires and the mouse aims. Rounds converge on the reticle point, because the camera ray is traced and the gun fires from its muzzle at the hit point.
- Reticle states: `limit` when the gun is at its stop, `hot` when it is overheated or reloading.
- R loads a new belt.
- A human gunner holds an empty RPD (T) or M249 (CT) as a prop (`GUNNER_HELD = "dummy"`). It has a clip of 0 and a reserve of 0, and it is taken away on exit. Bots never get it.

## The model, one tick

1. **Collective**:
   - `h.coll` is 0..1, moved by keys at `COLL_RATE`.
   - Torque `h.tq = coll x TQ_SCALE x Nr`.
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
| Hover collective, climb margin | `TW_MAX` per model. Mi-8 hovers at 70 % collective / 80 % torque; Apache at 57 % / 65 %. |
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

## Only CS2 can confirm

- Eye points: no clipping into the cabin, and the canopy not inside the near clip.
- Whether a `CONTROLLED_POSITION` camera moved every tick looks smooth.
- Whether F (LOOK_AT_WEAPON) reaches a frozen pawn.
- The held MG's viewmodel and crosshair on a 0.02-scale pawn under a custom camera.
- Whether the pips line up with the HUD's projection.
- Flight feel, autorotation feel, door gun convergence in play.
