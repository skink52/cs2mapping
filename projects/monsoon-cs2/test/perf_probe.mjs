// perf_probe.mjs: the measuring half of test/perf.mjs, loaded by test/mock.mjs when probe=1. It never changes the run.
//   pm=time    script time a tick with the stand-in engine's own time taken out (a clock pair round every outermost engine call)
//   pm=total   the whole think as it is, nothing wrapped: the script and the stand-in engine together
//   pm=count   engine calls a tick by kind, bytes allocated a tick (run with a big --max-semi-space-size)
//   pm=digest  a hash per tick of the game (random seed, players, helicopters, flags, tickets, script stats), the world (every entity's
//              pose, input counts apart), what each screen shows, and chat / commands: two builds that play the same give the same file
// Result: JSON to pout=<file>.
import fs from 'node:fs';
import v8 from 'node:v8';

export function makeProbe(E) {
  const mode = E.opt.pm || 'time', out = E.opt.pout;
  const clock = () => performance.now();
  let inThink = false, depth = 0, engMs = 0, t0 = 0, calls = null, h0 = 0, ovh = 0;
  const kinds = {}, ticks = [];
  const wrapFn = (key, f) => {
    if (mode === 'count') return function (...a) { if (!inThink || depth) return f.apply(this, a); depth = 1; const k = typeof key === 'function' ? key(this) : key; calls[k] = (calls[k] || 0) + 1; try { return f.apply(this, a); } finally { depth = 0; } };
    return function (...a) { if (!inThink || depth) return f.apply(this, a); depth = 1; const t = performance.now(); calls++; try { return f.apply(this, a); } finally { engMs += performance.now() - t; depth = 0; } };
  };
  if (mode !== 'digest' && mode !== 'total') {
    for (const [n, C] of Object.entries(E.classes)) for (const m of Object.getOwnPropertyNames(C.prototype)) if (/^[A-Z]/.test(m) && typeof C.prototype[m] === 'function') C.prototype[m] = wrapFn((n === 'Ent' ? 'Entity' : n) + '.' + m, C.prototype[m]);
    for (const [n, o] of Object.entries(E.objects)) for (const m of Object.keys(o)) if (/^[A-Z]/.test(m) && typeof o[m] === 'function') o[m] = wrapFn(n + '.' + m, o[m]);
  }
  // cost of the clock pair itself, taken off the script's side
  if (mode === 'time') { const o = { f: wrapFn('x', () => 0) }; calls = 0; inThink = true; for (let k = 0; k < 3; k++) { engMs = 0; const a = clock(); for (let i = 0; i < 20000; i++) o.f(); ovh = (clock() - a - engMs) / 20000; } inThink = false; }
  const busy = () => { const D = E.D(); let fly = 0; for (const t of [2, 3]) for (const h of D.helis[t]) if (h.state === 'flying') fly++; return { fly, sh: D.shells.length, rk: D.rockets.length, cap: D.flags.filter((f) => f.prog > 0 && f.prog < 1).length, ms: D.missions[2].length + D.missions[3].length }; };
  let dep = 0;
  // ---- digest
  let hh = 0; const buf = new Float64Array(1), u32 = new Uint32Array(buf.buffer);
  const num = (x) => { buf[0] = +x; hh = Math.imul(hh ^ u32[0], 0x01000193); hh = Math.imul(hh ^ (hh >>> 13) ^ u32[1], 0x5bd1e995); };
  const str = (s) => { s = String(s); for (let i = 0; i < s.length; i++) hh = Math.imul(hh ^ s.charCodeAt(i), 0x01000193); hh = Math.imul(hh ^ (hh >>> 15), 0x5bd1e995); };
  const v3 = (v) => { if (v) { num(v.x); num(v.y); num(v.z); } else num(-7); }, a3 = (v) => { if (v) { num(v.pitch); num(v.yaw); num(v.roll); } else num(-7); };
  const SKIP = /^(ms|msMax|mod|modTicks|hud|ticks|perf|hudPack)/;
  const val = (o, d) => { if (typeof o === 'number') num(o); else if (typeof o !== 'object' || o === null) str(o); else if (d < 5) for (const k of Object.keys(o)) { if (d === 0 && SKIP.test(k)) continue; str(k); val(o[k], d + 1); } };
  let msgAt = 0;
  return {
    before() { if (mode === 'digest') return; const D = E.D(); dep = 0; for (const p of D.players.values()) if (p.deployed) dep++; calls = mode === 'count' ? {} : 0; engMs = 0; inThink = true; if (mode === 'count') h0 = v8.getHeapStatistics().used_heap_size; t0 = clock(); },
    after(step) {
      const D = E.D();
      if (mode !== 'digest') {
        const ms = clock() - t0; inThink = false;
        const r = busy(); let d2 = 0; for (const p of D.players.values()) if (p.deployed) d2++; r.wave = Math.max(0, d2 - dep);
        if (mode === 'total') r.ms = r.all = +ms.toFixed(4);
        else if (mode === 'time') { r.ms = +(ms - engMs - calls * ovh).toFixed(4); r.all = +ms.toFixed(4); }
        else { r.mem = v8.getHeapStatistics().used_heap_size - h0; let n = 0; for (const k in calls) { n += calls[k]; const q = kinds[k] || (kinds[k] = [0, 0]); q[0] += calls[k]; if (calls[k] > q[1]) q[1] = calls[k]; } r.n = n; }
        ticks.push(r); return;
      }
      const line = [step];
      hh = 1; num(E.seed()); num(E.time());
      for (const c of E.ctls) { if (!c) { num(-1); continue; } const p = c.pawn; num(p.hp); num(p.armor); v3(p.pos); v3(p.vel); a3(p.eye); num(p.mt); num(p.scale || 1); num(p.alpha === undefined ? 255 : p.alpha); str(p.model); str(p.active ? p.active.n : ''); for (const w of p.weapons) { str(w.n); num(w.clip); num(w.reserve); } const cam = p.cam; if (cam) { num(cam.mode); v3(cam.pos); a3(cam.ang); } }
      line.push(hh >>> 0);
      hh = 1; for (const p of D.players.values()) { num(p.slot); num(p.deployed ? 1 : 0); str(p.role); str(p.cls); str(p.kit); num(p.rq); num(p.seat); num(p.mount); num(p.board ? 1 : 0); str(p.aiRole); num(p.deployAt); num(p.fired || 0); num(p.hits || 0); num(p.msnTok || 0); for (const u of p.unlocks) str(u); }
      for (const t of [2, 3]) { num(D.game.tickets[t]); for (const h of D.helis[t]) { str(h.state); num(h.hp); v3(h.pos); v3(h.vel); num(h.yaw); num(h.pitch); num(h.roll); num(h.owner); for (const s of h.seats) num(s.slot); } for (const g of D.guns[t]) { num(g.yaw); num(g.pitch); str(g.lay); num(g.hp || 0); } num(D.missions[t].length); }
      for (const f of D.flags) { num(f.owner); num(f.prog); num(f.capTeam); num(f.contested ? 1 : 0); }
      for (const s of D.shells) v3(s.pos || s.to); for (const r of D.rockets) v3(r.pos); for (const m of D.mounts) num(m.user);
      str(D.game.phase);
      line.push(hh >>> 0);
      hh = 1; val(D.stats, 0); line.push(hh >>> 0);
      if (E.opt.pdump === String(step)) console.log('PSTATE ' + JSON.stringify([...D.players.values()].map((p) => ({ s: p.slot, dep: p.deployed, role: p.role, cls: p.cls, kit: p.kit, rq: p.rq, seat: p.seat, mount: p.mount, board: p.board, ai: p.aiRole, at: p.deployAt, fired: p.fired, hits: p.hits, tok: p.msnTok, un: [...p.unlocks] })).concat([2, 3].flatMap((t) => D.helis[t].map((h) => ({ s: h.tag, st: h.state, hp: h.hp, pos: h.pos, vel: h.vel, y: h.yaw, p: h.pitch, r: h.roll, o: h.owner, seats: h.seats.map((x) => x.slot) })).concat(D.guns[t].map((g) => ({ s: 'gun ' + g.tag, y: g.yaw, p: g.pitch, lay: g.lay })), [{ s: 'team ' + t, tk: D.game.tickets[t], ms: D.missions[t].length }])), [{ s: 'rest', sh: D.shells.map((x) => x.pos || x.to), rk: D.rockets.map((x) => x.pos), mt: D.mounts.map((m) => m.user), fl: D.flags.map((f) => [f.owner, f.prog, f.capTeam]) }]))), console.log('PDUMP ' + JSON.stringify({ ...D.stats, pawns: E.ctls.map((c) => c && { hp: c.pawn.hp, pos: c.pawn.pos, vel: c.pawn.vel, eye: c.pawn.eye, mt: c.pawn.mt, sc: c.pawn.scale, al: c.pawn.alpha, m: c.pawn.model, a: c.pawn.active && c.pawn.active.n, w: c.pawn.weapons.map((w) => w.n + w.clip + '/' + w.reserve).join(), cam: c.pawn.cam && [c.pawn.cam.mode, c.pawn.cam.pos, c.pawn.cam.ang] }) }));
      hh = 1; for (const [n, e] of E.world) { v3(e.pos); a3(e.ang); if (e.skin !== undefined) num(e.skin); if (e.rate !== undefined) num(e.rate); if (e.anim) str(e.anim); if (e.alpha !== undefined) num(e.alpha); if (e.scale) num(e.scale); if (e.last) str(e.last); }
      line.push(hh >>> 0);
      hh = 1; for (const [s, m] of E.hudState) { num(s); let x = 0; for (const [k, v] of m) { if (v === false || v === '') continue; const keep = hh; hh = 1; str(k); str(v); x = (x + (hh >>> 0)) >>> 0; hh = keep; } num(x); }
      line.push(hh >>> 0);
      hh = 1; for (; msgAt < E.msgs.length; msgAt++) if (!/perf: |ms\/tick/.test(E.msgs[msgAt])) str(E.msgs[msgAt]); for (const k in E.cmds) { str(k); num(typeof E.cmds[k] === 'number' ? E.cmds[k] : 0); }
      line.push(hh >>> 0);
      ticks.push(line);
    },
    end() { fs.writeFileSync(out, JSON.stringify(mode === 'digest' ? ticks : { mode, ovh, kinds, ticks })); },
  };
}
