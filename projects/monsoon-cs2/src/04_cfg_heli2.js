// ------------------------------------------------------------------ 04_cfg_heli2: helicopters, overhaul 2 (heli track; docs/HELI_SIM.md "Overhaul 2")
// Extends CONFIG (00_config.js, 01_cfg_heli.js) without editing them. Playtest 3 feedback: one helicopter a side, an Apache pilot view
// that works, helicopter sound that feels like flying, pilots who can fight after bailing out.

// ---- one live helicopter a side. loadHelis keeps the first PER_SIDE pads whose airframe comes first in PREFER (then by pad number) and
// parks the others' props out of the world (their pads stay as landing spots: any own pad repairs and re-arms). A lost helicopter is
// back on its pad after RESPAWN s (was 45 with three a side: one airframe has to matter, but nobody should wait a minute and a half).
CONFIG.HELI.PER_SIDE = 1;
CONFIG.HELI.PREFER = { 2: ["hip_gun", "hip"], 3: ["apache"] };
CONFIG.HELI.RESPAWN = 60;
// ---- the second helicopter (PT9 issue 7, skink52 22 Dec: "when a team's OWN remaining tickets fall below 200, that team gets a second
// helicopter"; each side on its own count, no dependence on the other side). With SECOND.ON, loadHelis builds one more airframe a side
// on a pad beyond PER_SIDE (the reserve: SECOND.PAD[team] when that pad has its prop, else the spare whose airframe comes first in
// SECOND.PREFER, then by pad number), measures it and parks its props out of the world, locked: not in helis[] / allHelis, no damage,
// no sound. tickSecondHeli (90_main think) unlocks it once game.tickets[team] < BELOW in the battle phase, latched for the round:
// respawned on its pad (waiting while another airframe stands on that pad), into the side's lists, an ANNOUNCE s banner for the side
// and a feed line for both. relockSecond (90_main resetRound, and tickSecondHeli itself when game.round changes) parks it again. It uses
// the normal RESPAWN and costs no tickets (LOSS_TICKETS 0). AI: the AI director wants one more AI pilot for the side while it is up.
// PAD: pad 2 on both sides. PT9 layout (tools/layout.py PT9_PADS, mv_models.HELI_ON_PAD): T pad 1 east (the live Mi-8TV), pad 2 south
// (the second, a Mi-8TV too), CT ct_1 live and ct_2 the second (AH-64s): both sides get a second gunship of their own type. On the
// 3-pad layout of the ov6 / 7a builds T pad 2 is the south pad with a slick Mi-8: the rule still works there, only the airframe differs.
// Sound: the reserve binds only a per-pad set mv_heli_<tag>_snd_<role> (tools/mv_entities.py, PT9), never the side's set, which stays on
// the first airframe; with no per-pad set it falls back on the legacy per-pad emitters (rotor loop and guns, no start / spool / warnings).
// BEHIND (skink52, 22 Dec: 100): a side more than this many tickets behind gets its second early too, whatever its own count (the leader still needs
// BELOW; 0 = this rule off). It is not latched: while the gap stays over BEHIND - BEHIND_HYST a lost one is replaced as usual; once the gap
// has closed further the airframe in the game stays until it is lost and is then not replaced, until the gap passes BEHIND again.
CONFIG.HELI.SECOND = { ON: true, BELOW: 200, BEHIND: 100, BEHIND_HYST: 20, AI: true, ANNOUNCE: 6, PAD: { 2: 2, 3: 2 }, PREFER: { 2: ["hip_gun", "hip"], 3: ["apache"] } };

// ---- the pilot's kit outside the airframe (bail-out, landing): a better pistol than the side's default, and once a life a medi-shot.
// Given in leaveHeli to anyone in the "air" role (30_heli pilotKit); the game track gives the same at a pilot deploy (equip).
CONFIG.HELI.PILOT_PISTOL = { 2: "weapon_tec9", 3: "weapon_fiveseven" };
CONFIG.HELI.PILOT_PISTOL_NAME = { 2: "TEC-9", 3: "FIVE-SEVEN" };
CONFIG.HELI.PILOT_MEDI = "weapon_healthshot";

// ---- Apache pilot view (playtest 3: "the cockpit camera does not work"). The camera sits just outside the front windscreen, on the
// centre line above the nose: EYE_ABS is absolute in the nose frame and wins over EYE_REL. Measured from apache_lod0.smd (tools/apache_setup.py
// axes): front windscreen x 132..140 at z 90..103, the nose top z 82..85 from x 156 to its tip at x 197, canopy top z 130.5. At (158, 0, 112)
// the nearest vertex is 26 u away (the windscreen frame, behind the camera) and the nose top 27 u below: clear of CS2's ~15 u near clip with
// the mouse looking anywhere but straight back. The nose and the sensor turret stay in the lower part of the view as a reference.
CONFIG.HELI_MODELS.apache.EYE_ABS = [158, 0, 112];

// ---- chase camera per airframe (overhaul 5, helicam: docs/OVERHAUL_5_HELICAM.md 4.1). camCfg(h) = CONFIG.HELI.CAM with M.CAM over it.
// BACK is about two rotor radii so the whole disc is in frame (Apache R 303 uses CONFIG.HELI.CAM: 620 / 140; Mi-8 R 418: 800 / 180);
// the centre ray passes LIFT over the hub and clears the disc to 20 deg look-down (out/scratch_ov5/helicam/geom.txt).
CONFIG.HELI_MODELS.hip.CAM = { BACK: 800, BACK_FAST: 940, LIFT: 180, LIFT_FAST: 190 };
CONFIG.HELI_MODELS.hip_gun.CAM = { BACK: 800, BACK_FAST: 940, LIFT: 180, LIFT_FAST: 190 };

// ---- sound (docs/HELI_SIM.md "Sound"). One set of point_soundevent emitters per side (one live helicopter a side), named
// mv_heli_<t|ct>_snd_<role> (or per pad mv_heli_<tag>_snd_<role>); each is bound to the live hull with SetSourceEntity at load and driven
// with StartSound / StopSound. Missing emitters fall back on the overhaul-1 ones (mv_heli_eng / gun / gun2 / rkt_<tag>), else stay silent.
// Roles: rotor (exterior loop), cockpit (interior loop), start (turbine start, once from cold), spool (turbine spool on a collective pull),
// lowrpm / overtq (warning loops), gun_a.._c (pilot / chin gun, round robin), door_a.._c (door gun), rkt_a / rkt_b (msl / lock reserved, not driven yet).
// SPOOL: a spool sound when the torque rises by DTQ within WIN s (a pull), at most every GAP s, and at lift-off.
// (fix pass) the engine states follow the engine command: the rotor loop starts START_LOOP s after the 4.5 s turbine start (its last 1.2 s
// fade, docs/SOUNDS.md); on a shutdown on the ground it ends STOP_OVERLAP s into the 7 s stop (which carries the blades running down).
// ROTOR_OFF: airborne without the engine (autorotation) the loop runs while the rotor is above it. ROTOR_ON is no longer used.
// (PT9 issue 4) START_LOOP 3.0 -> 2.0 with the faster spool (01_cfg_heli.js CONFIG.HELI.SPOOL 2.0): the loop comes in at the new lift-off.
CONFIG.HELI.SOUND = { ON: true, ROTOR_ON: 0.3, ROTOR_OFF: 0.15, START_LOOP: 2.0, STOP_OVERLAP: 0.35, SPOOL: { DTQ: 0.25, WIN: 0.6, GAP: 2.5 }, WARN_HOLD: 0.4 };
// which emitter set a model's guns sound on: the Apache's GUN is the chin M230 (role gun); the Mi-8's GUN is the PK in the door (door)
CONFIG.HELI_MODELS.apache.GUN.snd = "gun";
CONFIG.HELI_MODELS.hip.GUN.snd = "door";
CONFIG.HELI_MODELS.hip_gun.GUN.snd = "door";

// ---- guided missiles (integration pass, overhaul 2; playtest feedback 2: "both helicopters get missiles AND guns"). docs/HELI_SIM.md
// "Missiles". Both live airframes carry four, period wire / command guided types: the US AGM-22 (the SS.11 the UH-1B fired in 1965-66)
// on the Apache, the 9M17 Falanga on the Mi-8TV (overhaul 4: homing only). The seeker looks along the look line, held LOCK_TIME s on an enemy helicopter it locks
// (MSL LOCK on the target's helmet sight); a locked missile homes on the helicopter
// (keys: the overhaul 4 note below; overhaul 2's command-guided shot is gone). A homing missile that loses sight of its target for LOS_LOSE s flies on straight.
// Numbers: SPEED u/s after a LAUNCH kick and ACCEL; it leaves the rail at most RAIL deg off the nose; TURN deg/s (superseded by LAT below); CONE / AI_CONE deg; RANGE / MIN u; PROX u proximity fuze on
// the target helicopter; LEAD = share of the target's travel led; HELI = direct damage to a helicopter (Apache 120 hp since S5 round 3, Mi-8TV 160: two /
// three hits), BLAST / DAMAGE = the warhead on the ground (infantry, GUN_DISABLE: guns); INTERVAL s between launches; REARM_TIME s for a
// full load on a pad; AI pilots fire only locked missiles at helicopters, after LOCK_TIME x AI_LOCK s.
CONFIG.HELI.MSL = { SPEED: 2200, LAUNCH: 700, ACCEL: 2600, TURN: 30, RAIL: 10, CONE: 8, AI_CONE: 6, RANGE: 6500, MIN: 350,
                    LOCK_TIME: 1.2, AI_LOCK: 1.5, LOS_LOSE: 1.0, PROX: 110, LEAD: 0.8, LIFE: 7, INTERVAL: 1.5, SEEK_EVERY: 4,
                    BLAST: 240, DAMAGE: 170, HELI: 70, GUN_DISABLE: 220, REARM_TIME: 40 };
// (fix pass, review of overhaul 2; docs/HELI_SIM.md "Missiles"):
// - keys: the seeker is always on in flight (overhaul 4: MOUSE1 at a LOCK fires; the fix pass's SHIFT keys are gone, see below).
// - GATE: a lock needs the target inside GATE deg of the nose as well as in the look-line CONE (off the nose: NOSE ON TARGET).
// - turn: a lateral acceleration budget, LAT u/s^2, capped at TURN_MAX deg/s: about 120 deg/s off the rail, 55 deg/s at full SPEED
//   (TURN was a flat 30 deg/s, a 4,200 u turn circle, that missed anything 30 deg off the nose).
Object.assign(CONFIG.HELI.MSL, { GATE: 35, LAT: 2100, TURN_MAX: 140 });
// (overhaul 4, skink52: "the lock doesn't seem to make the missiles be guided". Cause read in the code: MOUSE1 at a LOCK fired the
// unguided rocket pods; a homing missile needed SHIFT held, and SHIFT is also free look, which swung the seeker off the target at the
// press; the double-tap command-guided shot followed the crosshair and looked like a rocket. Now: MOUSE1 at a LOCK = a homing missile,
// otherwise MOUSE1 = rockets. No SHIFT combination, no arming, no command guidance (TAP, CMD_* removed).) FREE_RAIL: a missile launched
// with no target (a lock lost at the press; scripted / test shots) leaves at most that far off the nose toward the crosshair point and
// flies straight on, unguided.
CONFIG.HELI.MSL.FREE_RAIL = 20;
CONFIG.HELI_MODELS.apache.MSL = { name: "AGM-22", COUNT: 4 };
CONFIG.HELI_MODELS.hip_gun.MSL = { name: "9M17 FALANGA", COUNT: 4 };
// the Mi-8TV's pilot gets the slick's flexible A-12.7 nose gun too, on MOUSE2 (MOUSE1 is its rockets): "missiles AND guns" for both.
// (the slick hip keeps it on MOUSE1; the Apache's pilot has the chin gun on MOUSE2 while the gunner seat is empty)
CONFIG.HELI_MODELS.hip_gun.PILOT_GUN = Object.assign({}, CONFIG.HELI_MODELS.hip.PILOT_GUN, { key: "alt" });

// ---- the AI Apache (fix pass 2, docs/SCRIPT.md "Fix pass 2 balance"): a bot pilot flies it alone and fires the chin gun himself (the
// gunner seat stays free, the side's AI gunner slot with it), so the 100 hp airframe costs CT one bot off the ground, not two. Bots-only
// T win rate 65 % -> 56-61 % on 2 x 80 seeds (the AI Mi-8TV kept its door gunner then; alone too since the integration pass, below). HELI_MODELS[kind].AI holds
// per-airframe CONFIG.AI keys for the AI pilot (85_ai aiK): HELI_GUNNER, PILOT_GUN, RTB_HP (and since integration round 2 CRUISE, STRAFE_ALT, STRAFE_FIRE_MIN, STRAFE_FIRE_MAX, PATROL_OFF, LOITER, LOITER_AIM; 85_ai). HELI_GUNNER false applies only while a bot
// flies it or nobody does (85_ai soloAI, fix pass 3): a human Apache pilot gets a bot gunner when AI roles are on, as before mv-1.0.
// (S5 round 3) RTB_HP 60: half the AH-64's 120 hp (HELI_MODELS.apache.HEALTH 100 -> 120), where CONFIG.AI.RTB_HP 50 had put it at 100. Left
// at 50 the tougher AI AH-64 stayed out to 42 % and the bots set went to T 44 % (-32 +- 13); at 60: 51 % (-13 +- 13).
CONFIG.HELI_MODELS.apache.AI = { HELI_GUNNER: false, PILOT_GUN: true, RTB_HP: 60 };
// (balance, 22 Dec) small games: with at most LOW_MEN players on each side, a bot-flown AH-64's chin gun does LOW_GUN of its damage to men
// (nothing changes against helicopters, for a human pilot, or in a bigger game). LOW_MEN 0 = off. design/monsoon_script/REPORT.md "12 players" (8 -> 11 after the mv-1.7 sweep)
CONFIG.HELI_MODELS.apache.AI.LOW_GUN = 0.6;
CONFIG.AI.LOW_MEN = 11;
// (S5 balance pass) the AI Mi-8s go home hurt nearer the AH-64's share of its health: CONFIG.AI.RTB_HP 50 is half the 100 hp AH-64 but
// under a third of the 160 / 170 hp Mi-8s, so the AI Mi-8TV stayed out until it was nearly gone (bots set, AH-64 M230 at 36: T airframe
// life median 59 s, under the 60-180 s target). Half (80 / 85) was measured too far the other way (bots 4 x 40: T 44 %, life 86 s):
// 65 / 70 = about 40 %, docs/SCRIPT.md "S5 balance pass".
CONFIG.HELI_MODELS.hip_gun.AI = Object.assign({}, CONFIG.HELI_MODELS.hip_gun.AI, { RTB_HP: 65 });
CONFIG.HELI_MODELS.hip.AI = Object.assign({}, CONFIG.HELI_MODELS.hip.AI, { RTB_HP: 70 });
// (S5 balance pass, round 2) the AI Mi-8TV pilot fires the A-12.7 nose gun the airframe has had since overhaul 2 ("missiles AND guns for
// both"; a human pilot has it on MOUSE2), as the AI AH-64 pilot fires his chin gun. It was held back in fix pass 2, when the bots set
// leaned T (65 -> 79 % with it). Since then the AI AH-64 flies alone with its chin gun, the M230 does 36, the rifle model hits by hull
// size and the AI Mi-8s go home at 65 / 70, and the bots set leaned CT: 8 seed sets x 40, T 45 % (-29 +- 9 tickets). With the nose
// gun: T 50 % (+0 +- 9), every set in 45-58 %, airframe life T 84 / CT 84 s, lost 3.3 / 3.2 a round (out/ov6/bal/fix_r2/steps.md).
CONFIG.HELI_MODELS.hip_gun.AI.PILOT_GUN = true;
// (overhaul 6 integration, balance) the AI Mi-8TV flies alone too, as the AI AH-64 has since fix pass 2: one doctrine for both AI
// gunships (a bot pilot, his own gun, the side's AI gunner slot left for an emplaced gun). The door gunner was kept in fix pass 2, when
// the bots set leaned T and B sat nearer the T deploy; with B centred (world integration) and B's per-side time gone the bots set leaned
// CT: sim_balance 80 x 32 on seed sets 101 / 2001 / 4001 / 6001, T 37 % (-52 +- 8 tickets) -> 49 % (-12 +- 8). A human pilot still gets
// a bot gunner (soloAI). The mixed set has no AI pilots and is not touched. out/ov6/integ/bal/steps.md
CONFIG.HELI_MODELS.hip_gun.AI.HELI_GUNNER = false;
// (overhaul 6 integration, balance round 2, 21 Dec) the two AI gunships fought one way, over the flags, and the Mi-8TV lost twice the
// airframes the AH-64 did (bots set 3.37 / 1.68 a round; target within 25 %): its hull is 1.56x the AH-64's to every rifle and MG in
// reach, its guns are fixed forward (the A-12.7 in a 7-degree cone, the UB-16 pods), and it was lost 5-6 s after turning for home, still
// over the fight. The AI Mi-8TV now fights as a stand-off gunship: it patrols PATROL_OFF 1300 u short of its flag on the line home and
// holds there LOITER 15 s with the nose on the nearest enemy at a flag (LOITER_AIM: the fixed gun is aimed by turning the airframe),
// its rocket runs break off at STRAFE_FIRE_MIN 1200 (x 0.8) instead of 650 (the human driver's stand-off pass since S5), and as it is
// out of most of the fire it stays out to RTB_HP 45 (28 %). The AI AH-64 (now 125 hp, 00_config.js) goes home at 50 (40 %): it has the
// small hull and the turreted chin gun and keeps the over-the-flag patrol. Bots set (sim_balance 80 x 32, seed sets 101 / 2001 / 4001
// / 6001): T 49 % (-12 +- 8) -> 51 % (-6 +- 9; 41 / 49 / 55 / 58 %), airframes lost 3.37 / 1.68 -> 2.50 / 2.08 (20 %), life medians T
// 78 -> 88 / CT 133 -> 113 s. Tried (out/ov6/integ/bal2/steps.md): the stand-off alone (T 41 %), both gunships standing off (the AH-64
// grew safer still, ratio 1.7-2.0), the loiter without the nose on a target (T 43 %).
Object.assign(CONFIG.HELI_MODELS.hip_gun.AI, { PATROL_OFF: 1300, LOITER: 15, LOITER_AIM: true, RTB_HP: 45, STRAFE_FIRE_MIN: 1200 });
CONFIG.HELI_MODELS.apache.AI.RTB_HP = 50;
// (overhaul 6 outcrop balance, 21 Dec) the AI Mi-8TV goes home at 55 (34 %), was 45: once the AI pilots' rock margin covered the rotor
// (85_ai / approxGround rm: the AI AH-64 had been striking the CT-hill outcrops with its rotor, crash damage 2,244 -> 276 over the four
// seed sets) the bots set leaned T: 55 % (59 / 61 / 46 / 55), airframes lost T : CT 776 : 623 (T +25 %). At 55: 50 % (60 / 51 / 44 /
// 46), 704 : 623 (T +13 %), life medians T 98 / CT 134 s (out/ov6/outcrop_bal/steps.md). AI only: a human pilot flies as he likes.
CONFIG.HELI_MODELS.hip_gun.AI.RTB_HP = 55;

// ---- overhaul 4 (docs/OVERHAUL_4.md 5-8; heli weapons track). Rockets: CONFIG.HELI.ROCKET (00_config.js, R3 numbers).
// The killstreak barrage: KILLS kills made by the airframe (its guns, rockets or missiles; the gunner's kills count for the pilot) while
// a player flies it earn one barrage token (at most MAX held; the streak stops counting while one is held, and restarts at 0 when the
// token is loaded). At his next stop on an own pad the pad loads COUNT rockets in place of the 4 after LOAD s; MOUSE1 held ripples them
// every INTERVAL s with the mv-1.0.1 warhead (BLAST / DAMAGE / HELI / GUN_DISABLE) and SPREAD. Barrage kills do not count toward the
// next streak (src "helibarrage"). An unfired barrage stays on the rails through later pad stops (deviation from the design's "a pad
// stop reloads the normal 4": a repair stop should not erase the reward). A death resets the streak, not a held token. AI: bots earn
// and fire it by the same rules (AI_MIN men within AI_RADIUS of the aim point make a target worth a barrage).
CONFIG.HELI.BARRAGE = { ON: true, KILLS: 5, MAX: 1, COUNT: 16, INTERVAL: 0.1, LOAD: 3, SPREAD: 0.02, BLAST: 300, DAMAGE: 150, HELI: 90,
                        GUN_DISABLE: 260, AI: true, AI_MIN: 2, AI_RADIUS: 320 };
// rocket / missile props: the last MSL_SLOTS of the mv_rocket_N pool (CONFIG.POOL.ROCKET) are the missile model (FX('missile'),
// tools/mv_entities.py), the others the rocket model. Each slot has an info_particle_system mv_rocket_fx_<n> parented to its prop in
// the map (stock particles/burning_fx/gas_canister_trail.vpcf: a flame and a smoke trail), started at launch (TRAIL_DELAY s after
// the first Teleport, so it does not streak from the park spot) and stopped at impact / park.
CONFIG.HELI.FX = { MSL_SLOTS: 4, TRAIL_DELAY: 0.03 };
// AI pilots: single rockets now; an attack run ends after STRAFE_ROCKETS (was STRAFE_PAIRS 3 pairs) or a whole barrage
CONFIG.AI.STRAFE_ROCKETS = 2;
