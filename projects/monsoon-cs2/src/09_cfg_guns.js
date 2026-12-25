// ------------------------------------------------------------------ 09_cfg_guns: aircraft eyes and gun parts, anti-air mounts, gun reports
// (skink52's live test, 23 Dec 2026.) Extends CONFIG without editing the older files. Every eye and pivot below was measured on the model the map
// is built with and looked through in an offline render (tools/heli_guns.py eyes); offsets are in the NOSE frame: x forward, y left, z up.

// ---- the Mi-8 pilot's eye. It stood at (178, 22, 118): over the cockpit roof (z 93-112 at the pilot's seat), with nothing of the aircraft in
// view to judge the position by. Now (162, 22, 87), in the left seat: panel, window frames and overhead round the edge, the mirror to the left.
// EYE_REL is from the pilot's seat (176, 22, 56). OURS: the same numbers for our own Mi-8 (models/mv/heli_hip*, MV_OURS=mi8: seat (215, 22, 52)),
// whose cockpit was built round that eye; heliModel takes them when the map flies that body.
for (const k of ["hip", "hip_gun"]) { CONFIG.HELI_MODELS[k].EYE_REL = [-14, 0, 31]; CONFIG.HELI_MODELS[k].OURS = { EYE_REL: [2, 0, 62], GUN_EYE: [128, 40, 96] }; }

// ---- the AH-64 gunner looks from BELOW the airframe (his cockpit is all instrument panel): under the chin gun's ring, 11 u below the turret, so the
// muzzle shows at the top edge and nothing else is in the way; the nose wheels are behind him. The rounds leave the muzzle and meet the crosshair's
// point as before. EYE_CLEAR: the eye never comes closer to the ground than this (on the pad, or the nose pushed down low over the ground)
CONFIG.HELI_MODELS.apache.GUN.EYE = [100, 0, 6];
CONFIG.HELI_MODELS.apache.GUN.EYE_CLEAR = 13;

// ---- the gun as a part of its own (tools/heli_guns.py takes it out of the hull's mesh; the map places it as mv_dgun_<tag>). PIVOT = where it
// turns, MUZZLE = the muzzle from there in the gun's frame at rest, EYE = the gunner's eye in the gun's frame (he moves round with the gun, at most
// EYE_YAW deg off the middle, inside the door), DRAW = how far up / down the part is drawn turning. A map without the part: the numbers above, a gun
// that stands still, as before
const HIP_PART = { PIVOT: [118.7, 46.5, 61.5], MUZZLE: [26.5, 0, 1.6], EYE: [-22, 0, 14.5], EYE_YAW: 38, DRAW: [28, 40] };
CONFIG.HELI_MODELS.hip.GUN.PART = HIP_PART;
CONFIG.HELI_MODELS.hip_gun.GUN.PART = HIP_PART;
CONFIG.HELI_MODELS.apache.GUN.PART = { PIVOT: [100, 1.5, 40], MUZZLE: [54, -1, -13.2], DRAW: [8, 24] };

// ---- anti-air mounts. The US quad .50 had the machine guns' arc (CONE 30, 35 up). AA kinds turn all the way round and up to 85 deg. DOWN is what
// they may point below the horizon toward the front (within FRONT deg of the rest direction, which faces out of the base); behind REAR deg, over
// their own base, the barrels stay at least LIFT deg above the horizon; between the two it runs over evenly.
// zpu4: the PAVN's ZPU-4, the counterpart. Same fire on men; `heli` is set so that both need the same number of hits on the other side's gunship:
// AH-64 125 hp / 2.35 = 53, Mi-8TV 160 hp / 3 = 53. BARRELS: [left, up] of each barrel from the pivot, fired in turn; sndEvery: every n-th round reports
const AA_ARC = { cone: 180, up: 85, down: 12, front: 70, rear: 100, lift: 8 };
Object.assign(CONFIG.MOUNT.KINDS.quad50, { aa: true, arc: AA_ARC, barrels: [[20, 10], [-20, -8], [-20, 10], [20, -8]], sndEvery: 2 });
CONFIG.MOUNT.KINDS.zpu4 = Object.assign({}, CONFIG.MOUNT.KINDS.quad50, { name: "ZPU-4 14.5", heli: 2.35, barrels: [[16.5, 9], [-16.5, -8], [-16.5, 9], [16.5, -8]] });
// the machine guns: 60 deg to either side (was 30), what tools/mv_gunsight.py looks for clear lines in
CONFIG.MOUNT.CONE = 60;
// the AA gunner's eye: over the breeches and close behind the pivot, so the guns stay in the lower third at every elevation (back 42 / up 14 sat
// between the side plates of the quad .50). No clipping: the ray from the pivot back to the eye starts inside the mount's own hull
CONFIG.GAME.MOUNT_GEOM.quad50 = { standBack: 10, camBack: 34, camUp: 30, hide: true };
CONFIG.GAME.MOUNT_GEOM.zpu4 = { standBack: 10, camBack: 40, camUp: 28, hide: true };

// ---- gun reports. Ours are the addon's own sound events (mv.mount_gun, mv.heli_gun_*); when CS2 has not got the addon's event file (it was compiled
// again while the map loaded; a server with the addon unpacked) every one of them is silent. STOCK: with each report one of CS2's OWN events goes out
// from a second emitter, so a gun is heard whatever becomes of the addon's file. The emitters are the overhaul-1 ones, idle since every side has its
// own set (mv_heli_gun2_<tag> for the airframe; _eng, _gun and _rkt of every pad go round the mounts). ON false = our sounds alone
CONFIG.GUN_STOCK = { ON: true, MOUNT: { m2: "Weapon_M249.Single", dshk: "Weapon_M249.Single", quad50: "Weapon_M249.Single", zpu4: "Weapon_Negev.Single" },
                     HELI: {} };
// (24 Dec) HELI empty: the helicopters' guns play our reports alone. The live test heard all of the addon's sounds (mv_snd), and there the second shot did
// harm: one of CS2's for every two rounds of ours, played at the hull's origin with CS2's occlusion (0.6) on, through the airframe: the "blunted" one.
// To have it back: HELI: { 2: "Weapon_Negev.Single", 3: "Weapon_M249.Single" }
