// ------------------------------------------------------------------ 80_ambient: a far explosion now and then, never near a player (the standing ambience is the map's)
let nextAmbient = 0;
mod({
  name: "ambient", order: 90,
  tick() {
    const A = CONFIG.AMBIENT; if (!A.ON || TNOW < nextAmbient) return;
    nextAmbient = TNOW + A.MIN + Math.random() * (A.MAX - A.MIN); if (SHED >= 4) return;
    for (let k = 0; k < 5; k++) {
      const x = BOUNDS[0] + 300 + Math.random() * (BOUNDS[2] - BOUNDS[0] - 600), y = BOUNDS[1] + 300 + Math.random() * (BOUNDS[3] - BOUNDS[1] - 600);
      if (roster.some((r) => r.alive && dist2(r.pos, { x, y }) < A.CLEAR)) continue;
      fxBoom(v3(x, y, groundZ(x, y) + 8)); return;
    }
  },
});
