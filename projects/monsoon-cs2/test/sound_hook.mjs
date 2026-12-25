// sound_hook.mjs: loaded by test/mock.mjs hook=test/sound_hook.mjs. Follows every point_soundevent and never draws from Math.random:
// starts a minute, what sounds at once (all of it, and within reach of each human), loops started twice or never stopped, over round restarts.
//   restartat=<s,s>  CS2 restarts the round at these times          sout=<f>  the ledger as JSON
//   sndcheck=1       fail the run on: a loop started while it runs, a loop still on when CS2 takes its entity away, a standing sound not started
//                    again within 4 s of a round start, more than sndmax=<n> one-shots at once (no limit without it), a loop on at the end that no
//                    living helicopter owns. sndcmd=1: the console command mv_snd once at 30 s. sreload=<s>: the script reloaded at that time
// The reach and length of an event are those of tools/sounds.py (the longest file of its set). CS2's own cuts (stopOnNew, culling) are not modelled:
// a start on a busy emitter counts as one more sound, the worst case.
import fs from 'node:fs';
const LOOP = /_snd_(rotor|cockpit|lowrpm|overtq|seek|lock|mslwarn)$/, STAND = /^(mv_ambience|mv_waterfall_snd|mv_atmos_snd_.*)$/;
// name -> [what, seconds, reach in u]
const KINDS = [[/_snd_(rotor)$/, 'rotor', 0, 9000], [/_snd_cockpit$/, 'cockpit', 0, 800], [/_snd_(lowrpm|overtq|seek|lock|mslwarn)$/, 'tone', 0, 700], [/^mv_ambience$/, 'jungle', 0, 1e9], [/^mv_waterfall/, 'fall', 0, 2600], [/^mv_atmos/, 'atmos', 0, 1300],
  [/_snd_start$/, 'heli start/stop', 4.5, 6000], [/_snd_stop$/, 'heli start/stop', 7, 6000], [/_snd_spool$/, 'spool', 3, 6000], [/_snd_(gun|door)_/, 'heli gun', 1.6, 8000], [/^mv_heli_(gun|eng|rkt)/, 'stock gun', 1.6, 8000],
  [/_snd_(rkt|msl)/, 'rocket', 3.2, 8000], [/^mv_mount_snd/, 'mount gun', 1.6, 7500], [/^mv_boom_snd/, 'burst', 5.1, 11000], [/^mv_whistle/, 'whistle', 3, 4200], [/^mv_gun_/, 'battery', 4.8, 14000],
  [/^mv_cfx_/, 'combat fx', 2.8, 15000], [/^mv_chute/, 'chute', 1.5, 3000], [/^mv_(snd|flag)_/, 'team call', 3.9, 1e9]];
export function makeHook(E) {
  const { opt, world, ctls } = E, D = () => E.D(), kindOf = (n) => KINDS.find((k) => k[0].test(n)) || [null, 'other', 2, 5000];
  const L = { starts: {}, stops: {}, twice: {}, orphans: {}, perMin: [], maxAll: 0, maxNear: 0, maxOne: 0, late: [], rounds: 0, noStop: 0 }, live = [], loops = new Map();
  const cmd = []; let reload = +(opt.sreload || 0);
  const at = String(opt.restartat || '').split(',').filter(Boolean).map(Number), P = E.Ent.prototype, f = P.FireInput; let min = {}, t0 = -1, checked = true, standing = [], since = new Map();
  P.FireInput = function (o) {
    const r = f.call(this, o); if (this.cls !== 'point_soundevent' || !this.valid) return r;
    if (cmd.on) cmd.push([o.delay || 0, o.input, o.value]);
    const t = E.time() + (o.delay || 0), k = kindOf(this.name);
    if (o.input === 'StartSound') {
      L.starts[k[1]] = (L.starts[k[1]] || 0) + 1; min[k[1]] = (min[k[1]] || 0) + 1; since.set(this.name, t);
      if (LOOP.test(this.name) || STAND.test(this.name)) { const s = loops.get(this); if (s) { s.n++; L.twice[this.name] = (L.twice[this.name] || 0) + 1; } else loops.set(this, { n: 1, k, t }); }
      else live.push({ e: this, k, a: t, b: t + k[2] });
    }
    if (o.input === 'StopSound') { L.stops[k[1]] = (L.stops[k[1]] || 0) + 1; loops.delete(this); }
    return r;
  };
  const stand = () => { standing = [...world.values()].filter((e) => STAND.test(e.name) && e.cls === 'point_soundevent'); for (const e of standing) if (!loops.has(e)) loops.set(e, { n: 1, k: kindOf(e.name), t: E.time() }); };
  // the hook sees the round start before the script does: what is still on belongs to the round that ended
  const round = E.hooks.round; E.hooks.round = () => {
    for (const [e, s] of loops) if (!e.valid && !STAND.test(e.name)) L.orphans[e.name] = (L.orphans[e.name] || 0) + 1;
    loops.clear(); live.length = 0; stand(); L.rounds++; t0 = E.time(); checked = false; since = new Map(); return round();
  };
  stand();
  return {
    act() {
      if (at.length && E.time() >= at[0]) { at.shift(); E.hardRound(); }
      if (reload && E.time() >= reload) { reload = 0; E.reload(); }
      if (opt.sndcmd === '1' && E.time() >= 30) {
        opt.sndcmd = 'done'; const c = E.hooks.cheats && E.hooks.cheats.mv_snd; if (!c) { E.fail('sound: no console command mv_snd'); return; }
        cmd.on = true; c(''); cmd.on = false;
        const ev = cmd.filter((x) => x[1] === 'SetSoundEventName'), go = cmd.filter((x) => x[1] === 'StartSound');
        if (go.length !== 4 || !/^Weapon_/.test(ev[0][2]) || ev[4][2] !== 'mv.shell_impact' || go.some((x, i) => !(x[0] > ev[i][0] && x[0] < ev[i + 1][0]))) E.fail('sound: mv_snd sent ' + JSON.stringify(cmd));
      }
    },
    after(step) {
      const t = E.time();
      if (step % 3840 === 3839) { L.perMin.push(min); min = {}; }
      if (!checked && t > t0 + 4) { checked = true; const miss = standing.filter((e) => e.valid && !since.has(e.name)).map((e) => e.name); if (miss.length) L.late.push([+t0.toFixed(1), miss.length, miss[0]]); }
      if (step % 8) return;
      for (let i = live.length - 1; i >= 0; i--) if (live[i].b < t) live.splice(i, 1);
      let one = 0, loop = 0; for (const x of live) if (x.a <= t) one++; for (const s of loops.values()) loop += s.n;
      if (one > L.maxOne) L.maxOne = one; if (one + loop > L.maxAll) L.maxAll = one + loop;
      for (const c of ctls) { if (!c || c.bot || c.gone || !c.pawn) continue; const q = c.pawn.pos; let n = 0; const near = (e, r) => r >= 1e9 || Math.hypot(e.pos.x - q.x, e.pos.y - q.y, e.pos.z - q.z) < r;
        for (const x of live) if (x.a <= t && near(x.e, x.k[3])) n++; for (const [e, s] of loops) if (near(e, s.k[3])) n += s.n; if (n > L.maxNear) L.maxNear = n; }
    },
    end() {
      const m = L.perMin.map((x) => Object.values(x).reduce((a, b) => a + b, 0)); L.meanMin = m.length ? Math.round(m.reduce((a, b) => a + b, 0) / m.length) : 0; L.peakMin = Math.max(0, ...m); L.loopsAtEnd = [...loops.values()].reduce((a, s) => a + s.n, 0); L.standing = standing.length;
      const { perMin, ...S } = L; console.log('sound: ' + JSON.stringify(S)); if (opt.sout) fs.writeFileSync(opt.sout, JSON.stringify(L));
      if (opt.sndcheck !== '1') return;
      for (const k in L.twice) E.fail('sound: the loop ' + k + ' was started ' + L.twice[k] + ' times while it was running');
      for (const k in L.orphans) E.fail('sound: the loop ' + k + ' was still on at ' + L.orphans[k] + ' round restarts, nobody stopped it');
      for (const [t, n, k] of L.late) E.fail('sound: ' + n + ' standing sounds (' + k + ' ...) not started again within 4 s of the round start at ' + t);
      if (opt.sndmax && L.maxOne > +opt.sndmax) E.fail('sound: ' + L.maxOne + ' one-shot sounds at once, limit ' + opt.sndmax);
      const on = new Set(); for (const h of [...D().helis[2], ...D().helis[3]]) if (h.snd && h.aud) for (const [k, r] of [['rot', 'rotor'], ['ck', 'cockpit'], ['low', 'lowrpm'], ['ot', 'overtq']]) if (h.aud[k]) on.add(h.snd[r]);
      for (const e of loops.keys()) if (/_snd_(rotor|cockpit|lowrpm|overtq)$/.test(e.name) && !on.has(e.name)) E.fail('sound: the loop ' + e.name + ' is on at the end and no helicopter owns it');
    },
  };
}
