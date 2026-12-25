// ---- (playtest 10, skink52: "there are invisible clips all over the US base ... in the barbed wire too - we can make the barbed wire do some damage over time, but the
// blocking clips ruin immersion") what the wire does now that no clip stands in it: src/47_wire.js. Where it lies comes from the map (LAYOUT.wire, tools/mv_entities.py).
// SPEED / AIR: the most a man moves across the ground / in the air while he is in it, u/s (he runs 215-250); RISE: how fast he can jump out of it (a full jump is 300).
// DAMAGE every EVERY s, the first FIRST s after he walked in, both sides alike, armour or not: straight through (52 u at 70 u/s) costs one or two cuts, standing in it kills in 5 s.
// ROPE: a man passing within R u of a hanging rope sets it swinging, at most every COOL s.
CONFIG.WIRE = { ON: true, SPEED: 70, AIR: 95, RISE: 170, DAMAGE: 8, EVERY: 0.4, FIRST: 0.12, TOAST: "BARBED WIRE", ROPE: { ON: true, R: 26, EVERY: 4, COOL: 1.1, MIN: 40 } };
