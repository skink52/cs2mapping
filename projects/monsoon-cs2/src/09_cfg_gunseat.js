// ------------------------------------------------------------------ 09_cfg_gunseat: the hulls as boxes, the gunner's seat as a deploy point, the points on the screen
// (26 Dec 2026, playtest 14.) HULL: each airframe's solid hull as boxes in the nose frame [x0, y0, z0, x1, y1, z1] (31_hull.js: where a man who leaves
// the seat is clear of it). Measured from the models' own collision hulls (hip_upper / hip_slick / apache_phys *.smd), rounded outward; a new
// model needs new boxes. Every seat lies inside one: 60 u under it (HELI.ROPE_DROP) was still 40 to 55 u inside, and he hung in there.
{
  const boom = [[-220, -50, 21, -71, 51, 151], [-367, -13, 74, -219, 14, 138], [-518, -76, 52, -381, 76, 163]];
  CONFIG.HELI_MODELS.hip.HULL = [[75, -70, 0, 225, 73, 142], [-74, -97, 5, 77, 99, 159], ...boom];
  CONFIG.HELI_MODELS.hip_gun.HULL = [[75, -70, 0, 225, 73, 142], [-74, -134, 5, 76, 136, 158], ...boom];
  CONFIG.HELI_MODELS.apache.HULL = [[-60, -101, 0, 60, 100, 175], [60, -81, 2, 110, 82, 148], [110, -55, 15, 196, 56, 124], [-398, -79, 27, -60, 76, 206]];
}
// OUT: the way out of a seat. GAP: u of air between his head and the hull when he drops under it. FOR: this long after leaving he is looked at every EVERY
// ticks; found inside the hull (IN u deep) twice in a row he is put beside it, or in the air under it with a parachute (whatever his seat was). PUSH: u/s to the side when he jumps out of one that is going down
CONFIG.HELI.OUT = { GAP: 6, FOR: 3, EVERY: 4, IN: 10, PUSH: 260 };
// RIDERS (skink52, 26 Dec: "The Apache has no riders"): an airframe set to false keeps its pilot's and gunner's seats only (its two seats on the stub wings
// are never made). true, or not named here: the seats of its model, as before. The Mi-8s carry passengers
CONFIG.HELI.RIDERS = { apache: false };
// GUNSEAT: a free gunner's seat in a helicopter with a pilot, on the ground or in the air, is a deploy point (skink52, 26 Dec: "we could make gunner a
// spawn point so that when the gunner bails players can get into it"). Humans only, with their side's wave like everyone. Not while it goes down, has no
// engine or less than HELI.SMOKE_HP. Against an endless stream of gunners (each may jump with a parachute): one per helicopter every EVERY s, at
// most SORTIE between two visits to its pad, one per man every AGAIN s, and the choice is BASE again after each. A death costs its ticket as ever.
// COVER: s without damage from enemies, over with his first shot. HOLD: s the seat waits for a gunner who got out on the ground by himself.
CONFIG.GUNSEAT = { ON: true, EVERY: 20, SORTIE: 3, AGAIN: 45, COVER: 3, HOLD: 5 };
// POINTS (skink52: "there's no visualisation of points - we could use score in the tab menu for that too"). TAB: "points" = on a server that keeps round
// points the scoreboard's SCORE is what he has to spend, set right every EVERY s by the difference (CS2's own kill score is overwritten); "own" = CS2's.
// Without such a server the score is always CS2's own. GAIN: s "12 PTS  +2 KILL" stands in the tag under the radar. WORD: the deed in one short word
CONFIG.POINTS = { TAB: "points", EVERY: 1, GAIN: 2.5,
  WORD: { kill: "KILL", gunkill: "KILL", assist: "ASSIST", bounty: "BOUNTY", capture: "FLAG", defend: "DEFEND", heli: "HELI", gun: "GUN", fo: "SPOT", repair: "REPAIR", resupply: "AMMO", heal: "HEAL", field: "FIELD" } };
