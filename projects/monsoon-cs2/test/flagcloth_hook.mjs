// flagcloth_hook.mjs: loaded by test/mock.mjs hook=test/flagcloth_hook.mjs (test/flagcloth.mjs runs it). Watches the five flags of a whole run. AI-generated (Claude) for skink52.
//   want=cloth  the cloth is a prop of its own: its animation is never touched, no step is a jump, the colour changes at the foot, a cloth at rest gets no call
//   want=poses  the old way: an older map, or CLOTH.ON false
export function makeHook(E) {
  const { world, fail, opt } = E, C = () => E.D().CONFIG.CONQUEST, K = () => C().CLOTH, S = {}, n = { moves: 0, most: 0, teleports: 0, flips: 0, restTicks: 0, ticks: 0, poses: 0, vmax: 0, amax: 0, tops: 0 }, said = new Set();
  const once = (k, m) => { if (!said.has(k)) { said.add(k); fail('flag cloth: ' + m + ' (t ' + E.time().toFixed(2) + ')'); } };
  const wrap = (id) => {
    const cl = world.get('mv_flagcloth_' + id), pole = world.get('mv_flagpole_' + id), s = S[id] = { cl, pole, z: null, v: 0, m: 0, t: 0, skins: [], anims: 0 }; if (!pole) return fail('no pole ' + id);
    const pf = pole.FireInput; pole.FireInput = function (o) { if (/Animation/.test(o.input)) { s.anims++; n.poses++; } if (o.input === 'Skin') s.poleSkin = o.value; return pf.call(this, o); };
    if (!cl) return;
    const f = cl.FireInput, mv = cl.Move, tp = cl.Teleport;
    cl.FireInput = function (o) { if (o.input !== 'Skin') once('in' + o.input, 'input ' + o.input + ' at ' + id + ': only Skin may be sent, all else can start the waving anew'); else { s.skins.push(o.value); s.changed = true; } return f.call(this, o); };
    cl.Move = function (o) { s.m++; return mv.call(this, o); }; cl.Teleport = function (o) { s.t++; return tp.call(this, o); };
  };
  return {
    act() { for (const id of 'abcde') { const s = S[id]; if (!s || s.pole !== world.get('mv_flagpole_' + id)) wrap(id); } },
    after() {
      n.ticks++; let sum = 0;
      for (const f of E.D().flags) {
        const s = S[f.id], cl = s && s.cl; if (!cl || opt.want !== 'cloth') continue;
        const foot = s.pole.pos.z + K().TOP - K().TRAVEL, h = cl.pos.z - foot; sum += s.m; n.moves += s.m; n.teleports += s.t;
        if (!s.m && !s.t) n.restTicks++; if (h < -0.01 || h > K().TRAVEL + 0.01) once('out', f.id + ' is off its pole: ' + h.toFixed(1));
        if (Math.hypot(cl.pos.x - s.pole.pos.x, cl.pos.y - s.pole.pos.y) > 0.01) once('xy', f.id + ' left the line of its pole');
        if (s.t) { s.z = h; s.v = 0; continue; }                                     // (a round start puts it back at once)
        const v = (h - s.z) * 64, a = (v - s.v) * 64; n.vmax = Math.max(n.vmax, Math.abs(v)); n.amax = Math.max(n.amax, Math.abs(a));
        if (Math.abs(v) > K().MAX * 1.02) once('fast', f.id + ' jumps: ' + v.toFixed(0) + ' u/s');
        if (s.changed) { n.flips++; if (h > K().FOOT + 3) once('skin', f.id + ' changes its colours ' + h.toFixed(0) + ' u up the pole'); }
        s.v = v; s.z = h;
        if (f.owner && f.prog === 0 && f.still) { n.tops++; if (Math.abs(h - K().TRAVEL) > 0.1) once('top', f.id + ' is held and rests ' + h.toFixed(0) + ' of ' + K().TRAVEL + ' u up'); if (s.skins[s.skins.length - 1] !== (f.owner === 2 ? 1 : 2)) once('col', f.id + ' flies the wrong colours'); }
      }
      n.most = Math.max(n.most, sum); for (const s of Object.values(S)) { s.m = s.t = 0; s.changed = false; }      // (here, not in act(): a reloaded script puts them between the two)
    },
    end() {
      if (opt.want === 'cloth') { if (n.poses) fail('flag cloth: ' + n.poses + ' animation inputs at the poles'); if (n.flips < 4 || !n.tops) fail('flag cloth: too little happened (' + n.flips + ' colour changes)'); }
      else {
        if (n.poses < 20) fail('flag cloth: the old way shows no poses (' + n.poses + ')'); if (n.moves) fail('flag cloth: moved although off');
        for (const id of 'abcde') { const s = S[id]; if (s.pole.model !== K().WHOLE) fail('flag cloth: pole ' + id + ' has model ' + s.pole.model); if (s.cl && s.cl.pos.z > s.pole.pos.z - 500 && Math.hypot(s.cl.pos.x - s.pole.pos.x, s.cl.pos.y - s.pole.pos.y) < 500) fail('flag cloth: the loose cloth of ' + id + ' is still at the pole'); }
      }
      console.log('flag cloth (' + opt.want + '): ' + JSON.stringify({ ...n, movesPerTick: +(n.moves / n.ticks).toFixed(3), vmax: +n.vmax.toFixed(1), amax: Math.round(n.amax) }));
    },
  };
}
