// ------------------------------------------------------------------ 97_yard: the real tank code on the test map mg_tanklab (tools/build_real.mjs)
// The map has other names than the script looks for. With our own tank on the map (cf_tank_w1_*: tools/trial_map.py makes the map mg_tanklab_own) that one is used, else the grey stand-in.
// Simulated only: never seen in CS2. AI-generated (Claude) for skink52
/** @type {{ [k: string]: number[] }} */ const TR_PLACES = { street: [20, 2496, 180], kerbs: [-2000, -1216, 0], trench: [-3700, 1216, 0], ramps: [-3790, 640, 0], range: [-3712, -1632, 0] };      // x, y, yaw of the words !street, !kerbs, !trench, !ramps, !range (seven posts, 500 to 6,000 u ahead)
const YD_NAMES = { cf_tank_w1_hull: "tk_D1_hull", cf_tank_w1_track_l: "tk_D1_vis", cf_tank_w1_cam: "tk_D1_cam", cf_tank_w1_dust: "fx_dust_1", cf_tank_w1_snd: "snd_idle_D1", cf_tank_w1_snd2: "snd_drive_D1", cf_snd3d_tankfire_1: "snd_fire_1", cf_snd3d_boom_1: "snd_boom_1", cf_snd3d_boom_2: "snd_boom_2", cf_fx_muzzle_1: "fx_boom_8" };      // the yard has no muzzle flash: a small explosion stands in. mg_tanklab_own has the real one
CONFIG.POOL.BOOM = 7; CONFIG.POOL.MUZZLE = 1; CONFIG.POOL.SHELL = 24; CONFIG.SOUND.EVENTS.tankfire.pool = 1; CONFIG.SOUND.EVENTS.boom.pool = 2; CONFIG.PARK_XY = { x: 3700, y: 2700 }; CONFIG.PHASE.STINGS = false;
/** the map's name for a name of the script: 10_util.js asks when the script's own is not there @param {string} n */
function ydName(n) { const m = /^cf_(shell|fx_boom)_(\d+)$/.exec(n); return m ? m[1] + "_" + m[2] : YD_NAMES[n] || ""; }
/** @type {any} */ const yd = { own: false, roll: false, tid: false };
// before the tank is made: is it ours? The stand-in has its ring, trunnion and barrel elsewhere, and turret and gun are one piece
function ydLook() {
  let own = false; try { own = Entities.FindByName("cf_tank_w1_hull").length > 0; } catch (e) {} yd.own = own; yd.roll = false; if (own) return;
  Object.assign(CONFIG.TANK, { RING: [-10, 0, 88], TRUNNION: [38, 18], BARREL: 112 }); CONFIG.LAB.TRACK_ANIM = "none";
}
const ydBind = taApply.bind;
taApply.bind = (v) => {
  if (!ydBind(v)) return false; if (yd.own) return true; const t = ent("tk_D1_turret"); if (!t) return true;
  const at = () => TC.turretPose(v.data.V).pos;                                            // the turret stands on the ring and leans with the gun
  v.ent.barrel = { Move: (o) => t.Move({ position: at(), angles: o.angles }), Teleport: (o) => t.Teleport(o.angles ? { position: at(), angles: o.angles, velocity: v3(0, 0, 0) } : o) }; return true;
};
// everything of the old tests that would stand in the way goes under the floor; the boards say what is where
const YD_OLD = ["P1", "P2", "P3", "P4", "P5", "P6", "P7", "P8", "D1", "D2", "D3", "D4", "X1", "X2", "L1"], YD_BOARDS = { bd_lanes: "KERBS: THE 4TH IS A WALL", bd_ramps: "RAMPS", bd_trench: "TRENCH", bd_alley: "NARROW ALLEY", bd_sbend: "NARROW STREET", bd_result: "!help" };
function ydTidy() {
  let k = 0; const under = (n) => { const e = ent(n); if (!e) return; k++; try { if (/^tk_(P5|L1|X2)_hull/.test(n)) fireEnt(e, "DisableMotion"); e.Teleport({ position: v3(3650 + (k % 8) * 40, 2620 + (k >> 3) * 60, -185) }); } catch (err) {} };
  for (const t of YD_OLD) if (yd.own || t !== "D1") for (const q of ["hull", "vis", "turret"]) under("tk_" + t + "_" + q);
  for (const n of ["gear_skin8", "gear_skin16", "gear_anim", "gs_hull"]) under(n); for (let i = 1; i <= 8; i++) under("wheel_" + i);
  for (const n of ["pad_P1", "pad_P2", "pad_P3", "pad_P4", "pad_P5", "pad_P6", "pad_P7", "pad_P8", "pen", "range", "tvt", "gear"]) fire("bd_" + n, "SetMessage", " "); for (const [n, s] of Object.entries(YD_BOARDS)) fire(n, "SetMessage", s);
  log("yard: " + (yd.own ? "our own tank" : "the grey stand-in") + ", " + k + " old things put away");
}
// In the real map a long E goes to the roof gun. Here is nothing to see up there and no HUD to say so: a long E gets out like a short one, a moment before the tank's own code (0.35 s) would answer it
function ydSeatKey(v) { const p = tkMan(v, 0), D = v.data; if (!p || p.bot || !D.use0 || TNOW - D.use0 < 0.2) return; const r = rosterAt[p.slot]; D.use0 = 0; if (r && r.pawn) vehLeave(p, r.pawn, "key"); }
const YD_WHITE = { r: 255, g: 255, b: 255 }, YD_GREEN = { r: 90, g: 255, b: 90 }, YD_RED = { r: 255, g: 80, b: 60 };
mod({ name: "yard", order: 1, load() { ydLook(); ydTidy(); },
  drive() { const v = tkAll[0]; if (v && vehAlive(v)) ydSeatKey(v); },
  tick() {
    const v = tkAll[0]; if (!v || !vehAlive(v)) { if (yd.roll) { yd.roll = false; fire("cf_tank_w1_snd2", "StopSound"); } return; }
    const D = v.data, sp = Math.abs(D.S.v) + Math.abs(D.S.w) * 2, on = yd.roll ? sp > 12 : sp > 30; if (on !== yd.roll) { yd.roll = on; fire("cf_tank_w1_snd2", on ? "StartSound" : "StopSound"); }
    const p = tkMan(v, 0); if (!p || p.bot || !D.cam || !D.aim) return; const left = D.reload - TNOW;
    // no HUD on this map: one line of text (speed, ground, gun), white ball = where the player aims, green ball = where the gun points, red = it still loads
    if ((TICK & 7) === 1) {
      trText("SPEED " + Math.round(Math.abs(D.S.v)) + "  " + trGround(v)[1] + "        GUN " + (left > 0 ? "LOADS  " + Math.ceil(left) : "READY"), 40, 212, left > 0 ? YD_RED : YD_GREEN);
      if (Math.abs(D.S.y - 1216) < 180 && D.S.x > -3000 && D.S.x < -2560) trText("THIS PIT IS TOO WIDE, ON PURPOSE", 40, 236, { r: 255, g: 170, b: 90 });
    }
    if (TICK & 1) return;
    const m = TC.muzzle(D.V), g = vadd(m.pos, m.dir, Math.max(400, dist3(m.pos, D.aim))), size = (q) => clampN(dist3(q, D.cam) * 0.005, 2, 40);
    try { Instance.DebugSphere({ center: D.aim, radius: size(D.aim), duration: 0.05, color: YD_WHITE }); Instance.DebugSphere({ center: g, radius: size(g) * 0.7, duration: 0.05, color: left > 0 ? YD_RED : YD_GREEN }); } catch (e) {}
  },
});
