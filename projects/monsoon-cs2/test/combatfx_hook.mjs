// combatfx_hook.mjs: loaded by test/mock.mjs hook=test/combatfx_hook.mjs (test/combatfx.mjs runs it). Never draws from Math.random.
//   storm=1    from 25 s on the worst moment there can be: every 4 s both sides call a fire mission on the enemy nearest to one of their men
//              (12 shells), and a rocket bursts beside a man every 0.35 s (a helicopter barrage; no damage). The same on every build.
//   ledger=1   follows every mv_cfx_* emitter: what runs when, for how long, how high, how many calls a tick; fails the run past a limit
//   cmds=1     every `mv_fx` test command once
//   lout=<f>   the ledger as JSON
import fs from 'node:fs';
export function makeHook(E) {
  const { opt, ctls, world } = E, D = () => E.D(), d2 = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
  const L = { start: {}, max: {}, run: {}, longest: {}, tick: 0, tickMax: 0, calls: 0, ticks: 0, low: 1e9, craters: 0, line: [], cmds: [], moves: 0 }, on = new Map();
  const kind = (n) => n.replace(/^mv_cfx_/, '').replace(/_\d+$/, ''), size = {}; for (const n of world.keys()) if (n.startsWith('mv_cfx_')) size[kind(n)] = (size[kind(n)] || 0) + 1;
  if (opt.ledger === '1') {
    const P = E.Ent.prototype;
    for (const m of ['Teleport', 'Move', 'SetModelScale', 'FireInput']) {
      const f = P[m]; P[m] = function (o) {
        if (this.name && this.name.startsWith('mv_cfx_')) {
          L.tick++; const k = kind(this.name), t = E.time();
          if (m === 'FireInput') {
            const at = t + (o.delay || 0), r = on.get(this) || []; on.set(this, r);
            if (/^Start/.test(o.input)) { r.push({ k, a: at, b: /Sound|Shake/.test(o.input) ? at + 0.01 : Infinity }); L.start[k] = (L.start[k] || 0) + 1; }
            else for (const x of r) if (x.b > at) { x.b = Math.max(x.a, at); }
          }
          if (m === 'Teleport' && (k === 'smoke' || k === 'column') && o.position.z > -2000) L.low = Math.min(L.low, o.position.z - E.ground(o.position.x, o.position.y));
        }
        return f.call(this, o);
      };
    }
  }
  const P = (c) => D().players.get(c.slot), men = (t, human) => ctls.filter((c) => c && !c.gone && !c.spec && c.team === t && (!human || !c.bot) && c.pawn.hp > 0 && P(c) && P(c).deployed && !P(c).heli && P(c).mount < 0 && !P(c).board);
  let turn = 0;
  const CMDS = 'shell rocket air old water trees stone dust smoke leaves crater column ring debris far crack shake rumble flash bflash tracer whistle gun heli1 heli2 heli3 crash flare final salvo stats shell_800 off_LEAVES on_LEAVES off_SHAKE on_SHAKE off_CRATER on_CRATER clear off on nonsense'.split(' ');
  return {
    act(step) {
      if (opt.storm === '1' && step > 25 * 64 && D().game.phase === 'battle' && !D().game.over) {
        if (step % 256 === 0) for (const t of [2, 3]) {
          const a = men(t, true), b = men(5 - t); if (!a.length || !b.length) continue;
          const c = a[turn++ % a.length], v = b.slice().sort((x, y) => d2(x.pawn.pos, c.pawn.pos) - d2(y.pawn.pos, c.pawn.pos))[0], q = P(c); q.msnTok = 1;
          if (D().fn.callMission(q, { x: v.pawn.pos.x, y: v.pawn.pos.y, z: v.pawn.pos.z })) L.missions = (L.missions || 0) + 1;
        }
        if (step % 22 === 0) { const b = men(2 + (step / 22 & 1), true); if (b.length) { const v = b[(step / 22 | 0) % b.length].pawn.pos; D().fn.blast({ pos: { x: v.x + 220, y: v.y - 90, z: v.z + 6 }, radius: 150, damage: 0, team: 2, slot: -1, loader: -1, fo: -1, heliRadius: 0, heliDamage: 0, gunRadius: 0, src: 'helibarrage' }); } }
      }
      if (opt.cmds === '1' && step > 30 * 64 && step % 128 === 0) { const w = CMDS[L.cmds.length]; if (w) { L.cmds.push(w); const m = E.stats.msgs.length; E.hooks.cheats.mv_fx(w.replace('_', ' ')); if (!/^(off|on|clear|stats|nonsense|heli|crash)/.test(w) && !E.stats.msgs.slice(m).some((x) => x.includes('mv_fx ' + w.split('_')[0] + ' at'))) E.fail('mv_fx ' + w + ' did nothing'); } }
    },
    after(step) {
      if (opt.ledger !== '1') return;
      L.ticks++; L.calls += L.tick; if (L.tick > L.tickMax) L.tickMax = L.tick; L.tick = 0;
      if (step % 8) return;
      const t = E.time(), n = {};
      for (const [e, r] of on) for (let i = r.length - 1; i >= 0; i--) { const x = r[i]; if (t >= x.a && t < x.b) { n[x.k] = (n[x.k] || 0) + 1; const s = t - x.a; if (s > (L.longest[x.k] || 0)) L.longest[x.k] = +s.toFixed(1); } if (t >= x.b) r.splice(i, 1); }
      for (const k in n) if (n[k] > (L.max[k] || 0)) L.max[k] = n[k];
      const live = D().cfxLive(); for (const k in live) { L.run[k] = L.run[k] || [0, 0]; L.run[k][0] += live[k]; if (live[k] > L.run[k][1]) L.run[k][1] = live[k]; }
      L.samples = (L.samples || 0) + 1;
      if (step % 1920 === 0) L.line.push([Math.round(t), live.crater || 0, live.column || 0, live.smoke || 0, live.wfire || 0]);
    },
    end() {
      if (opt.ledger === '1') {
        L.n = D().cfx.n; const C = D().CONFIG.CFX;
        const lim = { dust: 1, dirt: 1.5, splash: 1, leaves: 2.3, smoke: 2.6, column: C.COLUMN.LIFE + 0.5, cough: 1, wfire: C.HELI.WRECK_FIRE + 0.5 };
        for (const k in L.max) if (L.max[k] > size[k]) E.fail('combat fx: ' + L.max[k] + ' ' + k + ' running at once, the pool has ' + size[k]);
        for (const k in lim) if ((L.longest[k] || 0) > lim[k]) E.fail('combat fx: a ' + k + ' ran for ' + L.longest[k] + ' s, limit ' + lim[k]);
        if (L.n.callsMax > C.CALLS_TICK + 6) E.fail('combat fx: ' + L.n.callsMax + ' calls in one tick');      // (6: the last job of a tick may run over)
        if (L.low < 110) E.fail('combat fx: smoke only ' + L.low.toFixed(0) + ' u over the ground');
        if (opt.lout) fs.writeFileSync(opt.lout, JSON.stringify(L));
      }
      if (opt.cmds === '1' && L.cmds.length < CMDS.length) E.fail('mv_fx: only ' + L.cmds.length + ' of ' + CMDS.length + ' commands ran');
    },
  };
}
