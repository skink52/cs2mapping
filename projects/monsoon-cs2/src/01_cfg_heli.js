// ------------------------------------------------------------------ 01_cfg_heli: helicopter flight model, cockpit, sights (overhaul 1, heli track)
// Extends CONFIG (00_config.js) without editing it: new keys under CONFIG.HELI, per-model additions merged into CONFIG.HELI_MODELS.
// Design note and tuning guide: docs/HELI_SIM.md. Units: Hammer units (40 u = 1 m), seconds, degrees. Pitch + = nose down, roll + = right
// wing down (Source angles), offsets in the NOSE frame (x forward, y left, z up, origin on the ground under the mast).

// "sim": thrust along the rotor disc, persistent collective, rate-command cyclic with SAS, rotor RPM / torque / ETL / ground effect /
// vortex ring / autorotation (30_heli.js flightSim). "arcade": the pre-overhaul velocity-target model (kept as the fallback; the AI flies
// either through velHold).
CONFIG.HELI.MODEL = "sim";
// (PT9 issue 4, 22 Dec: "slightly too simulator-like, faster take-off and altitude change") the rotor spins up in SPOOL s (00_config.js
// has 3.0; overridden here so 00_config is not touched): simGround lets go at 0.9 of it, lift-off from cold 2.7 -> 1.8 s, still inside
// SPAWN_GUARD 3 s. 04_cfg_heli2.js SOUND.START_LOOP follows it (2.0). docs/HELI_SIM.md "PT9 tune".
CONFIG.HELI.SPOOL = 2.0;
// a human door / chin gunner holds a real weapon with an empty clip so a gun is in his hands and CS2 draws it ("off" = knife only).
// The script's hitscan stays the only damage. Bots never get it.
CONFIG.HELI.GUNNER_HELD = "dummy";
CONFIG.HELI.GUNNER_WEAPON = { 2: "weapon_negev", 3: "weapon_m249" };

CONFIG.HELI.SIM = {
  GRAV: 392,                               // 9.81 m/s2
  ASSIST: "sas",                           // "sas": cyclic released = attitude eases back to level below ETL, holds it above (SAS.TRIM; or the hover hold); "off": no SAS
  COLL_RATE: 0.85, COLL_FINE: 0.35,        // collective travel per second (SPACE up, CTRL down), x COLL_FINE with SHIFT held as well; it stays where it is left (PT9: was 0.7)
  PITCH_MAX: 35, ROLL_MAX: 50,             // attitude limits
  RATE_P: 40, RATE_R: 70, TAU: 0.25, FINE: 0.35,   // cyclic rate per key (deg/s), first-order lag, FINE while SHIFT + a collective key are held
  // back to level at RETURN/s (rate capped at RATE_MAX of the key rate); auto bank into mouse turns above ETL. TRIM (fix pass 16 Dec):
  // above ETL.V0 airspeed (off again below V0 x HYST) a released W/S holds the pitch it left at K/s instead of levelling, so a cruise
  // attitude is set with a tap. The attitude is taken when the key comes up above ETL (at most MAX deg); a dive begun in the hover is
  // still levelled. ROLL: the same for A/D (off: the mouse turns, the wings come back level)
  SAS: { RETURN: 1.4, RATE_MAX: 0.7, TURN_COORD: 0.5, TRIM: { ON: true, HYST: 0.8, K: 3, MAX: 25, ROLL: false } },
  YAW: { GAIN: 3.0, RATE: 60, ACC: 140, WEATHERCOCK: 0.6, TQ_KICK: 10 },   // pedals follow the mouse heading; nose into the wind at speed; collective jerks kick the tail
  // quadratic drag per body axis (1/u) plus a linear term (1/s): 20 deg nose down holding height settles near 850 u/s (the old V_FWD was 900)
  DRAG: { F: 1.5e-4, S: 6e-4, V: 3e-4, LIN: 0.05 },
  INFLOW: { UP: 0.0009, DOWN: 0.0018, FWD: 2.0 },   // thrust change per u/s of flow through the disc (descending adds lift: vertical damping,
                                           // autorotation); upflow counts up to 1 + FWD x 1.5 more with airspeed (a gliding autorotation sinks slower)
  ETL: { V0: 250, V1: 550, GAIN: 0.12 },   // translational lift between V0 and V1 airspeed
  GE: { GAIN: 0.15 },                      // ground effect, fading out at one rotor diameter
  // vortex ring state: sinking faster than VZ0..VZ1 under power (COLL0..COLL1) below VH0..VH1 airspeed costs up to LOSS of the thrust
  VRS: { VZ0: 130, VZ1: 280, VH0: 120, VH1: 220, COLL0: 0.1, COLL1: 0.3, LOSS: 0.3, INFLOW_KEEP: 0.4 },
  // rotor RPM (1 = governed). Torque = coll x TQ_SCALE x Nr; above AVAIL (x engine power) the RPM droops; below LOW: LOW RPM; below STALL the
  // blades stall. Engine out: dNr/dt = (AR_DRIVE x upflow / AR_REF - AR_LOAD x (0.2 + coll) x Nr^2) / I
  ROTOR: { GOV: 0.5, DROOP: 0.6, AVAIL: 1.05, TQ_SCALE: 1.15, LOW: 0.92, STALL: 0.72, MAX: 1.12, I: 0.7, AR_DRIVE: 0.125, AR_LOAD: 0.5, AR_REF: 350 },
  // POWER (26 Dec, skink52: "TQ and COL both react to the same inputs and so are always equivalent"): h.tq = the collective's load (coll x TQ_SCALE x Nr, all there was
  // before; ON false = that again) x what the flight state asks of the engine: 1 in a hover out of ground effect; GE less in full ground effect; SAVE less at
  // the best speed V1..V2 (from V0 on), back up to TOP over 1 at V3; a climb of VZ u/s under way takes CLIMB of the saving back; PEDAL for a full turn against
  // the rotor and MAN for each man after two, together at most XTRA (the autopilot's collective, HOLD.COLL_MAX, stays under the limit with it). TAU: s it takes to follow.
  // Only the reading, the OVERTORQUE warning and its damage go by it. The rotor's droop, the tail's kick and the lift stay with the load, so nothing flies
  // otherwise for the same stick. CAP: the collective past the hover's limit, which speed makes free of damage, lifts nothing once there is speed (1; 0 = it does: best climb 182 -> 241 u/s for the Mi-8TV)
  POWER: { ON: true, GE: 0.1, SAVE: 0.25, V0: 120, V1: 450, V2: 560, V3: 1000, TOP: 0.05, CLIMB: 0.4, VZ: 300, PEDAL: 0.015, MAN: 0.004, XTRA: 0.02, TAU: 0.3, CAP: 1 },
  TORQUE: { WARN: 1.0, GRACE: 2, DMG: 4 },  // over WARN for GRACE s: DMG hp/s to the airframe
  // engine: weak below WEAK_HP; at hp 0 with a human pilot and an overkill of at most OVERKILL the engine quits instead of the spin-in
  // (autorotation); KILL_AFTER more damage meanwhile ends it; a survived autorotation is scuttled after SCUTTLE s
  ENGINE: { WEAK_HP: 25, WEAK_POWER: 0.85, OVERKILL: 35, KILL_AFTER: 40, SCUTTLE: 12 },
  // touchdown: sink rate, ground speed, tilt for a soft landing; LIFT: thrust / weight to leave the ground; AR_*: a survivable autorotation landing
  LAND: { VS: 200, GS: 150, TILT: 12, LIFT: 1.03, AR_VS: 360, AR_GS: 300, AR_TILT: 15 },
  // velHold (AI, hover hold, letDown, bounds): accel = KV x speed error, vertical KZ x climb error, attitude toward the target at ATT_K/s
  HOLD: { KV: 0.9, KZ: 1.5, AZ_MAX: 220, TILT_MAX: 25, ATT_K: 3, VZ: 280, ALT_K: 1.0, COLL_MAX: 0.85 },   // (PT9: VZ was 200)
  // the autopilot's engine-out descent (letDown / AFK / soft wall with the engine gone): collective 0 above CUSHION u, then up to COLL
  // as the ground comes up (fix pass 16 Dec: it used to fly a powered let-down, stalled the rotor and killed everyone aboard)
  AUTOROT: { CUSHION: 220, COLL: 0.9 },
  PULLUP: { T: 3, VS: 250 },               // PULL UP when the ground is under T s away at more than VS sink
};
// the pilot's view (F toggles in the seat). Cockpit = CONTROLLED_POSITION camera at the model's EYE, moved with the hull every tick.
CONFIG.HELI.COCKPIT = { DEFAULT: "cockpit" };
// sights published through drawSight (70_hud): gun pip trace every GUN_EVERY ticks, rocket CCIP every CCIP_EVERY ticks in CCIP_STEP s
// steps up to CCIP_TIME s; marks this far out along a direction with no hit
CONFIG.HELI.SIGHT = { GUN_EVERY: 2, CCIP_EVERY: 4, CCIP_STEP: 0.25, CCIP_TIME: 3, FAR: 3000, FPM_MIN: 60, LIMIT_DEG: 1 };
// human pilots fire the pods along the nose (BORE deg down), converging at most GIMBAL deg on the crosshair; AI pilots keep the old gimbal
Object.assign(CONFIG.HELI.ROCKET, { BORE: 1.5, GIMBAL: 2 });

// per model: thrust / weight at full collective, rotor turning direction seen from above (+1 counter-clockwise: Apache; -1 Mi-8), the pilot's
// eye relative to the pilot seat (a feet position: tools/mv_models.py, out/apache.json "seat_notes"), the gunner's eye (absolute, nose frame;
// heliModel never overwrites it). Eyes: seated eye ~ cushion + 32 u; kept 20+ u from the canopy (CS2's near clip is ~15 u).
//  - Mi-8: pilot seat (176, 22, 56), cockpit floor z 40, roof z 163, nose x 224 -> eye (178, 22, 118). Door gun mesh x 115..124, y 30..72,
//    z 56..67 -> gunner eye behind the receiver (119, 24, 76): the PK sits in the lower centre of the view.
//  - Apache: rear (pilot) seat (58.6, 0, 68.5), canopy top z 130.5 -> eye (58.6, 0, 110.5); front seat (109.3, 0, 50.9) -> sight eye (114, 0, 92).
// (PT9 issue 4) TW_MAX 1.35 / 1.3 / 1.7 -> 1.5 / 1.45 / 1.75: Mi-8 peak climb 136 -> 190 u/s, Mi-8TV 117 -> 173, AH-64 251 -> 265 (simulated;
// AH-64 above 1.75 put the VRS-onset check at its edge). Hover collective Mi-8 70 -> 63 %, AH-64 57 -> 55 %.
Object.assign(CONFIG.HELI_MODELS.hip, { TW_MAX: 1.5, ROTOR_DIR: -1, EYE_REL: [2, 0, 62] });
Object.assign(CONFIG.HELI_MODELS.hip_gun, { TW_MAX: 1.45, ROTOR_DIR: -1, EYE_REL: [2, 0, 62] });
Object.assign(CONFIG.HELI_MODELS.apache, { TW_MAX: 1.75, ROTOR_DIR: 1, EYE_REL: [0, 0, 42] });
CONFIG.HELI_MODELS.hip.GUN.EYE = [119, 24, 76];
CONFIG.HELI_MODELS.hip_gun.GUN.EYE = [119, 24, 76];
CONFIG.HELI_MODELS.apache.GUN.EYE = [114, 0, 92];
// the Mi-8 slick's A-12.7 is a flexible mount the pilot slews: +-25 yaw, 10 up, 40 down (was a fixed nose gun, cone 7 / 4 up / 14 down),
// the mount slewing at SLEW deg/s; the Apache's chin gun slews fast
Object.assign(CONFIG.HELI_MODELS.hip.PILOT_GUN, { cone: 25, up: 10, down: 40, slew: 90, tracer: 1 });
Object.assign(CONFIG.HELI_MODELS.apache.GUN, { slew: 160 });
