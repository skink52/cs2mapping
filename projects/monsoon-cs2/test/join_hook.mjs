// join_hook.mjs: loaded by test/mock.mjs hook=test/join_hook.mjs (test/join.mjs runs it). The adversarial checks of the script join (design/monsoon_script/JOIN_REVIEW.md).
//   every tick: follows each mv_cfx_* entity the way the engine would (delayed inputs included, also those still queued when a round ends) and
//   fails when an effect outlives what it belongs to, a prop is left out, or a side has more airframes than the rule allows
//   case=<name>  one set piece (CASES below), which must finish
import fs from 'node:fs';
const near = (a, b, r) => Math.hypot(a.x - b.x, a.y - b.y) < r;
export function makeHook(E) {
  const { opt, hooks, ctls, world, stats, fail } = E, D = () => E.D(), st = new Map(), out = new Map(), said = new Set();
  const kind = (n) => n.replace(/^mv_cfx_/, '').replace(/_\d+$/, ''), once = (k, m) => { if (!said.has(k)) { said.add(k); fail('join: ' + m + ' (t ' + E.time().toFixed(2) + ')'); } };
  // ---- the engine's side: what runs now
  const fi = E.Ent.prototype.FireInput;
  E.Ent.prototype.FireInput = function (o) {
    if (this.name && this.name.startsWith('mv_cfx_') && /^(Start|Stop)$/.test(o.input)) { const s = st.get(this) || { on: 0, q: [] }; st.set(this, s); s.q.push([E.time() + (o.delay || 0), o.input === 'Start']); }
    return fi.call(this, o);
  };
  const MAXRUN = { dust: 0.6, dirt: 1.4, splash: 0.9, leaves: 2.2, smoke: 2.4, column: 33, cough: 1, wfire: 26.2 };
  let sent = 0, seenMax = {};
  function follow() {
    const t = E.time(), d = D(), all = [...d.helis[2], ...d.helis[3]];
    for (const [e, s] of st) {
      if (!e.valid || world.get(e.name) !== e) { st.delete(e); continue; }
      s.q.sort((a, b) => a[0] - b[0]);
      while (s.q.length && s.q[0][0] <= t) { const [at, on] = s.q.shift(); if (on && !s.on) { s.on = at || 1e-6; s.lone = 0; sent++; } else if (!on) { if (s.on && s.want && at < s.want - 0.05) s.cut = (s.cut || 0) + 1; s.on = 0; } }
      if (!s.on) continue;
      const k = kind(e.name), run = t - s.on; seenMax[k] = Math.max(seenMax[k] || 0, run);
      if (MAXRUN[k] && run > MAXRUN[k] + 0.1) once(k + 'long', 'a ' + k + ' has run ' + run.toFixed(1) + ' s');
      const own = k === 'fire' ? all.some((h) => (h.state === 'flying' || h.state === 'crashing') && near(h.pos, e.pos, 250)) : k === 'wfire' ? all.some((h) => h.wreckOut && near(h.pos, e.pos, 60)) : true;
      s.lone = own ? 0 : s.lone + 1; if (s.lone > 40) once(k + 'lone', 'a ' + k + ' burns at ' + Math.round(e.pos.x) + ' ' + Math.round(e.pos.y) + ' with no helicopter to belong to');
    }
    const parked = d.CONFIG.PARK_XY, n = {};
    for (const [name, e] of world) {
      if (!/^mv_cfx_(crater|flash|bflash|flare)/.test(name)) continue; const k = kind(name);
      if (e.pos.z < -1500) { out.delete(name); continue; }
      n[k] = (n[k] || 0) + 1; if (!out.has(name)) out.set(name, t); const s = t - out.get(name);
      if (/flash/.test(k) && s > 0.2) once(k, k + ' left standing for ' + s.toFixed(1) + ' s'); if (/flare/.test(k) && s > 7.5) once(k, k + ' left hanging for ' + s.toFixed(1) + ' s');
    }
    if (d.cfx && (n.crater || 0) !== d.cfx.craters.length) once('crater', (n.crater || 0) + ' craters in the world, the script knows ' + d.cfx.craters.length);
    // a side: its own airframes (PER_SIDE + the one reserve) and nothing twice
    const per = d.CONFIG.HELI.PER_SIDE; for (const tm of [2, 3]) { const own = all.filter((h) => h.ent && (h.home || h.team) === tm); if (own.length > per + 1 || new Set(own).size !== own.length) once('heli' + tm, 'side ' + tm + ' has ' + own.length + ' airframes of its own'); if (own.filter((h) => h.reserve).length > 1) once('res' + tm, 'two reserves up'); }
    for (const m of stats.msgs.slice(-3)) if (opt.case !== 'throwing' && /error in combat fx/.test(m)) once('err', m.slice(0, 300));
  }
  // ---- set pieces
  const P = (c) => D().players.get(c.slot), alive = (c) => c && !c.gone && !c.spec && c.pawn.hp > 0, foot = (f) => ctls.find((c) => alive(c) && !c.bot && P(c) && P(c).deployed && !P(c).heli && P(c).mount < 0 && !P(c).board && (!f || f(c)));
  const until = (f, what, s) => ({ f, what, s }), runs = (k) => [...st].filter(([e, s]) => s.on && kind(e.name) === k).length, H = () => [...D().helis[2], ...D().helis[3]];
  const fly = (h, x, y, z) => { h.state = 'flying'; h.landed = false; h.pos = { x, y, z }; h.vel = { x: 0, y: 0, z: 0 }; h.guardUntil = 0; h.rotorSpeed = 1; };
  const CASES = {
    // the howitzers aimed all the way round, both ways: what is seen of the gun stays inside ARTY.ARC and never jumps, its trail (the M102's boxes) stays off the
    // gunner in his seat and the ammo rack, the target and the lay time are those of a gun that turns freely
    *gunarc() {
      yield until(() => D().game.phase === 'battle', 'the battle', 60); const A = D().CONFIG.ARTY, R = A.ARC[3], rad = Math.PI / 180, wrap = (a) => ((a + 180) % 360 + 360) % 360 - 180;
      const py = /GUNSEAT_OFF = \{'ct': \(([-\d.]+), ([-\d.]+)\)/.exec(fs.readFileSync(new URL('../tools/mv_entities.py', import.meta.url), 'utf8')); if (+py[1] !== A.SEAT_OFF[3][0] || +py[2] !== A.SEAT_OFF[3][1]) throw new Error('the map places the seat at ' + py.slice(1) + ', the script at ' + A.SEAT_OFF[3]);
      const gap = (s, aim, half) => { const c = Math.cos(aim * rad), i = Math.sin(aim * rad); let best = 1e9; for (const [x0, y0, x1, y1] of [[-200, -12, 24, 12], [-66, -64, -14, 64]]) { const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2, hx = (x1 - x0) / 2, hy = (y1 - y0) / 2, dx = s[0] - c * cx + i * cy, dy = s[1] - i * cx - c * cy; let g = -1e9;
        for (const [a, b] of [[1, 0], [0, 1], [c, i], [-i, c]]) g = Math.max(g, Math.abs(dx * a + dy * b) - half * (Math.abs(a) + Math.abs(b)) - hx * Math.abs(c * a + i * b) - hy * Math.abs(-i * a + c * b)); best = Math.min(best, g); } return best; };
      for (const g of D().guns[3]) {
        const c0 = Math.cos(g.yaw0 * rad), s0 = Math.sin(g.yaw0 * rad), o = A.SEAT_OFF[3], seat = [c0 * o[0] - s0 * o[1], s0 * o[0] + c0 * o[1]], rk = E.world.get('mv_rack_' + g.tag).pos, rack = [rk.x - g.pos.x, rk.y - g.pos.y]; let was = null, off = 0;
        for (const f of D().flags) { const a = Math.atan2(f.pos.y - g.pos.y, f.pos.x - g.pos.x) / rad, m = (R[0] + R[1]) / 2; if (Math.abs(wrap(a - m)) > (R[1] - R[0]) / 2) throw new Error('flag ' + f.id + ' lies outside the arc of ' + g.tag); }
        for (const aim of [90, 200, 260, 330, 30, 120, 60, 300, 210, 140]) {
          g.disabledUntil = 0; g.graceUntil = E.time() + 10;      // (24 Dec: a shell of the other side knocked it out in the lay)
          const from = g.yaw; D().fn.setTarget(g, { x: g.pos.x + 3000 * Math.cos(aim * rad), y: g.pos.y + 3000 * Math.sin(aim * rad), z: g.pos.z }, -1); const lay = g.layEnd - E.time(), to = g.toYaw;
          for (let k = 0; k < 64 * 4; k++) {
            g.disabledUntil = 0; if (k && g.toYaw !== to) break; yield 0; const y = g.seen === undefined ? g.yaw : g.seen; if (Math.abs(wrap(y - (R[0] + R[1]) / 2)) > (R[1] - R[0]) / 2 + 0.1) throw new Error(g.tag + ' is seen to point to ' + y.toFixed(0) + ', aimed at ' + aim);
            if (was !== null && Math.abs(wrap(y - was)) > 8) throw new Error(g.tag + ' jumped from ' + was.toFixed(0) + ' to ' + y.toFixed(0)); was = y; if (Math.abs(wrap(y - g.yaw)) > 1) off++;
            if (gap(seat, y, 16) < 2) throw new Error(g.tag + ' at ' + y.toFixed(0) + ': the carriage comes within ' + gap(seat, y, 16).toFixed(1) + ' u of the gunner'); if (gap(rack, y, 20) < 0) throw new Error(g.tag + ' at ' + y.toFixed(0) + ': the trail is in the rack');
          }
          if (g.toYaw === to && (Math.abs(wrap(g.yaw - aim)) > 1 || Math.abs(lay - Math.min(A.LAY_MAX, Math.max(A.LAY_MIN, Math.abs(wrap(aim - from)) / A.LAY_RATE))) > 0.3)) throw new Error('the aim itself changed: ' + g.yaw.toFixed(0) + ' for ' + aim + ', lay ' + lay.toFixed(1) + ' s');
        }
        if (!off) throw new Error('no aim outside the arc was tried on ' + g.tag);
        // aimed back into the arc while the gun is still seen on its way: it goes on turning, no jump
        const mid = (R[0] + R[1]) / 2, show = (y) => { g.yaw = y; g.toYaw = y; g.lay = 'laid'; }; g.disabledUntil = 0; show(mid + 178); yield 3; show(mid - 178); yield 0.2; let last = g.seen, most = 0; show(mid - (R[1] - R[0]) / 2 + 5);
        for (let k = 0; k < 128; k++) { yield 0; most = Math.max(most, Math.abs(wrap(g.seen - last))); last = g.seen; if (g.yaw !== g.toYaw) break; } if (most > A.ARC_RATE / 64 + 0.5) throw new Error(g.tag + ' jumped by ' + most.toFixed(0) + ' when it was aimed into the arc again');
        if (Math.abs(wrap(g.seen - g.yaw)) > 0.5) throw new Error(g.tag + ' never came back to its aim');
      }
      for (const g of D().guns[2]) for (const aim of [90, 200, 330, 60, 270]) {      // a side with no arc turns freely
        g.disabledUntil = 0; D().fn.setTarget(g, { x: g.pos.x + 3000 * Math.cos(aim * rad), y: g.pos.y + 3000 * Math.sin(aim * rad), z: g.pos.z }, -1); for (let k = 0; k < 100; k++) { yield 0; if (g.seen !== undefined && Math.abs(wrap(g.seen - g.yaw)) > 0.01) throw new Error(g.tag + ' is seen to point to ' + g.seen.toFixed(0) + ', it is laid on ' + g.yaw.toFixed(0)); }
      }
    },
    // a human takes a mounted gun from a bot: the bot is back at his base, not pulled to the gun again; the human sits
    *gunswap() {
      const pick = () => { const m = D().mounts.find((x) => x.user >= 0 && ctls[x.user].bot && Math.abs(x.seat.pos.z - E.ground(x.seat.pos.x, x.seat.pos.y)) < 60), c = m && foot((q) => q.team === m.team); if (c && P(c).cls === 'pilot') { P(c).cls = 'rifleman'; for (const h of D().helis[c.team]) if (h.owner === c.slot) h.owner = -1; } return c ? { m, c } : null; };      // (after two minutes all four men here are PILOTs: one of them walks)
      yield until(pick, 'a bot at a gun and a human of his side on foot', 180); const { m, c } = pick(), bot = ctls[m.user], at = m.seat.pos; c.stunt = 'gunswap'; c.q = []; c.hold = 0; c.pawn.keys = 0;
      for (let k = 0; k < 3; k++) { c.pawn.pos = { x: at.x, y: at.y, z: at.z }; yield 0; } c.pawn.keys = E.IN.USE; yield 0; yield 0;
      if (m.user !== c.slot) throw new Error('the gun is not his (user ' + m.user + ')'); if (near(bot.pawn.pos, at, 300)) throw new Error('the bot stands at the gun again, ' + Math.round(Math.hypot(bot.pawn.pos.x - at.x, bot.pawn.pos.y - at.y)) + ' u from it'); c.stunt = '';
    },
    // the flash of a gun hangs 11 u in front of its barrel's end, whatever model the map has (mz = the howitzer's muzzle, rz = the launcher's)
    *muzzle() {
      yield until(() => D().game.phase === 'battle' && D().cfx.slots.bflash && foot(), 'the battle', 60); const c = foot(), R = Math.PI / 180; c.stunt = 'muzzle';
      for (const [team, end] of [[3, +opt.mz], [2, +opt.rz]]) { const g = D().guns[team][0], a = g.yaw * R; let at = null;
      for (let k = 0; k < 200 && !at; k++) {
        c.pawn.hp = 100; c.pawn.pos = { x: g.pos.x - Math.cos(a) * 200, y: g.pos.y - Math.sin(a) * 200, z: g.pos.z + 4 }; if (k % 40 === 20) { g.disabledUntil = 0; if (!g.loaded.length) g.loaded.push(c.slot); g.target = g.target || { x: g.pos.x + Math.cos(a) * 5000, y: g.pos.y + Math.sin(a) * 5000, z: g.pos.z }; g.lay = 'laid'; g.cooldown = 0; D().fn.fireGun(g, c.slot); }
        yield 0; const e = [...world].filter(([n]) => /^mv_cfx_bflash/.test(n)).map(([, x]) => x).find((x) => x.pos.z > -1500 && near(x.pos, g.pos, 400)); if (e) at = { ...e.pos };
      }
      if (!at) throw new Error('no flash of side ' + team); const fx = world.get('mv_gun_fx_' + g.tag); if (fx) { const mz = { x: at.x, y: at.y, z: at.z }; if (Math.hypot(fx.pos.x - mz.x, fx.pos.y - mz.y, fx.pos.z - mz.z) > 13) throw new Error('the gun effect of ' + g.tag + ' is ' + Math.hypot(fx.pos.x - mz.x, fx.pos.y - mz.y, fx.pos.z - mz.z).toFixed(0) + ' u from the flash'); } const o = g.tubeOff, t = { x: g.pos.x + Math.cos(a) * o[0] - Math.sin(a) * o[1], y: g.pos.y + Math.sin(a) * o[0] + Math.cos(a) * o[1], z: g.pos.z + o[2] }, d = Math.hypot(at.x - t.x, at.y - t.y, at.z - t.z);
      if (Math.abs(d - end - 11) > 2) throw new Error('the flash is ' + d.toFixed(0) + ' u from the trunnion of a barrel of ' + end + ' u, side ' + team);
        if (team === 3) {      // the beehive's shots leave the end of the barrel too
          const up = () => [...world].filter(([n, e]) => /^mv_tracer/.test(n) && e.pos.z > -1500 && near(e.pos, g.pos, 900)).map(([, e]) => Math.hypot(e.pos.x - g.pos.x, e.pos.y - g.pos.y)); yield until(() => !up().length, 'no tracer in the air', 20);
          g.loaded.length = 0; g.loaded.push('beehive'); g.target = { x: g.pos.x + Math.cos(a) * 900, y: g.pos.y + Math.sin(a) * 900, z: g.pos.z, range: 900 }; g.lay = 'laid'; g.cooldown = 0; g.disabledUntil = 0; const n = D().stats.beehiveShots; D().fn.fireGun(g, c.slot); let d0 = []; for (let k = 0; k < 3 && !d0.length; k++) { yield 0; d0 = up().map((x) => x - D().CONFIG.HELI.TRACER_SPEED / 64); }
          if (D().stats.beehiveShots !== n + 1 || !d0.length) throw new Error('no beehive shot'); if (Math.min(...d0) < end - 25) throw new Error('the beehive starts ' + Math.min(...d0).toFixed(0) + ' u from the pivot, the barrel is ' + end + ' u long');
        } }
      c.stunt = '';
    },
    // a cursor the script lost track of is let go within 128 ticks, whatever the slot, also while he runs about pressing nothing the script reads
    *audit() {
      yield until(() => foot((c) => c.slot % 8 === 3), 'a man on foot in slot 3, 11 ..', 60); const c = foot((x) => x.slot % 8 === 3); c.stunt = 'audit'; c.hold = 0; yield 1.5;
      const l = D().hudCopies[c.slot % D().hudCount].ent, ask = l.IsInputCaptureEnabled; let n = 0; l.IsInputCaptureEnabled = function (s) { if (s === c.slot) n++; return ask.call(this, s); };
      yield 2.2; delete l.IsInputCaptureEnabled; if (!n) throw new Error('slot ' + c.slot + ' was not asked for a lost cursor in 140 ticks');
      l.SetInputCaptureEnabled(c.slot, true); yield 2.2; if (l.IsInputCaptureEnabled(c.slot)) throw new Error('slot ' + c.slot + ' kept a cursor the script knows nothing of'); c.stunt = '';
    },
    // a wreck burns, the script restarts its own round, another one burns: the first fire's delayed Stop must not put the second one out
    *softstop() {
      yield until(() => D().game.phase === 'battle' && D().cfx.slots.wfire, 'the battle', 60); const h = H()[0]; fly(h, -2000, -800, 600); D().fn.damageHeli(h, 9999, -1, 'at');
      yield until(() => runs('wfire') > 0, 'a wreck fire', 25); yield 1; const r = D().stats.rounds; D().game.tickets[2] = 0;
      yield until(() => D().stats.rounds > r && D().game.phase === 'battle', 'the next round', 150);
      if (runs('wfire')) throw new Error('the wreck fire outlived its round');
      const g = H()[0]; fly(g, 2000, 1800, 700); D().fn.damageHeli(g, 9999, -1, 'at'); yield until(() => runs('wfire') > 0, 'the second wreck fire', 25);
      const t0 = E.time(); yield until(() => !runs('wfire'), 'its end', 40); if (E.time() - t0 < D().CONFIG.CFX.HELI.WRECK_FIRE - 1) throw new Error('the second wreck burned only ' + (E.time() - t0).toFixed(1) + ' s');
    },
    // an effect that throws (an engine call CS2 refuses) must not stop the explosion, the shell or the gun it decorates
    *throwing() {
      yield until(() => D().game.phase === 'battle' && D().cfx.slots.flare_ct && foot(), 'the battle', 60); const h = H()[0], X = D().cfx, keep = X.heat; fly(h, -2000, -800, 90); h.landed = true;
      const n = D().stats.heliLost; X.heat = null; try { D().fn.damageHeli(h, 9999, -1, 'at'); } catch (e) {} X.heat = keep; yield 0.5; if (D().stats.heliLost !== n + 1 || !h.wreckOut) throw new Error('an effect that threw broke the crash (wreck out: ' + h.wreckOut + ')');
      const v = foot(); v.pawn.hp = 100; v.stunt = 'x'; P(v).protectUntil = 0; P(v).protectBase = false; { const f = D().flags[4].pos; v.pawn.pos = { x: f.x, y: f.y, z: f.z + 4 }; } yield 0.1; let hurt = false; X.heat = null; try { D().fn.blast({ pos: { ...v.pawn.pos }, radius: 300, damage: 60, team: 5 - v.team, slot: -1, loader: -1, fo: -1, src: 'arty' }); } catch (e) {} hurt = v.pawn.hp < 100; X.heat = keep; v.stunt = '';
      for (let i = stats.msgs.length - 1; i >= 0; i--) if (/error in combat fx/.test(stats.msgs[i])) stats.msgs.splice(i, 1);      // (the errors this piece made)
      if (!hurt) throw new Error('an effect that threw took the damage out of a shell');
      // the three other hooks: a howitzer's shot, a round of a machine gun, the clearing at a new round
      const broken = (f) => { const q = X.q, s = X.slots, o = X.foot; X.q = null; X.slots = null; X.foot = null; X.footAt = -1; try { f(); } catch (e) { throw new Error('an effect that threw got out: ' + e.message); } finally { X.q = q; X.slots = s; X.foot = o; } };
      const g = D().guns[3][0]; g.disabledUntil = 0; g.loaded.length = 0; g.loaded.push('he'); g.target = { x: g.pos.x + 3000, y: g.pos.y, z: g.pos.z, range: 3000 }; g.lay = 'laid'; g.cooldown = 0; const s0 = D().shells.length; broken(() => D().fn.fireGun(g, -1)); if (D().shells.length !== s0 + 1) throw new Error('an effect that threw took the shell out of a howitzer');
      yield 2.1; const r0 = D().stats.gunShots, e0 = stats.msgs.length; broken(() => D().fn.gunRound({ heat: 0, shots: 0, next: 0, impactAt: 0 }, { spread: 0, damage: 1, heli: 1 }, { x: 0, y: 0, z: E.ground(0, 0) + 60 }, { x: 0.99, y: 0, z: -0.1 }, undefined, 3, '', 4000, 0, 'mount')); if (D().stats.gunShots !== r0 + 1) throw new Error('no round'); if (!stats.msgs.slice(e0).some((m) => /error in combat fx round/.test(m))) throw new Error('the round hook was not broken');
      const n0 = D().stats.rounds; let tries = 0; const cr = X.craters; Object.defineProperty(X, 'q', { configurable: true, get() { if (D().stats.rounds > n0) tries++; throw new Error('q'); }, set() {} }); D().game.tickets[2] = 0; yield until(() => D().stats.rounds > n0, 'the next round', 60); yield 0.3; delete X.q; X.q = []; X.craters = cr;
      if (!tries) throw new Error('the clearing was not broken'); if (D().game.phase !== 'prep' || D().game.tickets[2] < 400 || D().game.over) throw new Error('an effect that threw stopped the new round: ' + D().game.phase + ' ' + D().game.tickets[2]);
      yield until(() => D().game.phase === 'battle' && foot(), 'the battle of the next round', 60);
      for (let i = stats.msgs.length - 1; i >= 0; i--) if (/error in combat fx/.test(stats.msgs[i])) stats.msgs.splice(i, 1);
    },
    // E at an arms rack counts from the first tick a man stands there, also a tap shorter than a tick (24 Dec: it was F, for the armory)
    *fkey() {
      yield until(() => D().game.phase === 'battle' && D().srv.on && foot((c) => P(c).role === 'infantry' && !/support|pilot/.test(P(c).cls)), 'the battle', 60); yield 1; const c = foot((q) => P(q).role === 'infantry' && !/support|pilot/.test(P(q).cls)), p = P(c); c.stunt = 'x'; c.q = []; c.hold = 0; c.god = true; c.pawn.keys = 0;
      const far = { x: -1500, y: -700, z: E.ground(-1500, -700) }; let at = null; for (const [, e] of [...world].filter(([n]) => /^mv_kit/.test(n))) { c.pawn.pos = { ...e.pos }; yield 0.4; const k = p.kit; c.pawn.keys = E.IN.USE; yield 0.2; c.pawn.keys = 0; yield 0.1; if (p.kit !== k) { at = { ...e.pos }; break; } } if (!at) throw new Error('no rack answered E');
      for (let lag = 1; lag < 9; lag += 2) for (let ph = 0; ph < 8; ph++) for (const tap of [0, 1]) { c.pawn.pos = { ...far }; c.pawn.keys = 0; yield 0.5; for (let i = 0; i < ph; i++) yield 0; const k = p.kit; c.pawn.pos = { ...at }; for (let i = 0; i < lag; i++) yield 0; if (tap) c.pawn.quick = E.IN.USE; else c.pawn.keys = E.IN.USE; yield 0; yield 0; c.pawn.keys = 0; yield 0.15; if (p.kit === k) throw new Error('E was lost ' + lag + ' ticks after he reached the rack' + (tap ? ' (a tap)' : '')); }
      c.stunt = '';
    },
    // a second helicopter lost 33 s after the first takes over its emitter: clearing the first wreck leaves that fire alone; CFX.HELI off puts a flying fire out
    *wrecks() {
      yield until(() => D().game.phase === 'battle' && D().cfx.slots.wfire, 'the battle', 60); const [a] = D().helis[2], [b] = D().helis[3], kill = (h, x, y) => { fly(h, x, y, E.ground(x, y)); h.landed = true; D().fn.damageHeli(h, 99999, -1, 'at'); }, C = D().CONFIG.CFX.HELI;
      kill(a, -2000, -800); yield 33; kill(b, 2000, 1800); const t0 = E.time(); yield 0.5; if (runs('wfire') !== 1) throw new Error(runs('wfire') + ' wreck fires'); yield until(() => !runs('wfire'), 'its end', 40); if (E.time() - t0 < C.WRECK_FIRE - 1) throw new Error('the second wreck burned only ' + (E.time() - t0).toFixed(1) + ' s');
      yield until(() => a.state === 'parked', 'the helicopter back', 90); fly(a, -2000, -800, 700); a.guardUntil = 0; D().fn.damageHeli(a, a.hp - a.maxHp * 0.1, -1, 'at'); for (let k = 0; k < 20; k++) { a.pos.z = 700; yield 0; } if (!runs('fire')) throw new Error('it does not burn'); C.ON = false; for (let k = 0; k < 6; k++) { a.pos.z = 700; yield 0; } if (runs('fire')) throw new Error('the fire stayed on after CFX.HELI went off'); C.ON = true;
    },
    // who leaves takes his place of death and his last cracks with him: the next man in his slot starts clean
    *forget() {
      yield until(() => D().game.phase === 'battle' && foot(), 'the battle', 60); const c = foot(); yield 1; if (!D().cfx.pos[c.slot]) throw new Error('his place is not kept'); D().cfx.crackAt[c.slot] = 5; E.depart(c, 0.1); hooks.disc({ playerSlot: c.slot }); yield 0;
      if (D().cfx.pos[c.slot] || D().cfx.alive[c.slot] || D().cfx.crackAt[c.slot]) throw new Error('the next man in slot ' + c.slot + ' inherits a place');
    },
    // a plugin that answers everything 1.2 s late: two or three hellos and then the match, its events paid
    *lateplug() {
      yield until(() => D().game.phase === 'battle' && D().srv.cred && foot(), 'the battle', 60); const g = E.plugin, send = g.send, q = []; g.send = function (p, i) { q.push([E.time() + 1.2, p, i]); }; const h0 = g.stats.ops.hello || 0, t = E.time(); let k0 = D().srv.hellos, evs = 0; g.reload();      // (loaded again: its `on` is asked for by nobody)
      while (E.time() - t < 45) { while (q.length && q[0][0] <= E.time()) { const x = q.shift(); send.call(g, x[1], x[2]); } if (D().srv.hellos > k0) { k0 = D().srv.hellos; const c = foot(); if (c) { evs++; D().fn.srvEvent(P(c), 'gun', 1); } } yield 0; }      // (an event between a hello and its answer)
      const n = (g.stats.ops.hello || 0) - h0; g.send = send; if (!evs) throw new Error('no event was tried'); if (n > 5) throw new Error(n + ' hellos in 45 s'); if (!D().srv.on || !D().srv.cred) throw new Error('the server mode did not settle (on ' + D().srv.on + ', credits ' + D().srv.cred + ')'); if (g.stats.bad) throw new Error('lines the plugin could not read: ' + g.badLines.join(' | '));
      yield 3; for (let i = 0; i < 2; i++) { const k = D().srv.hellos; g.reload(); yield 2; if (D().srv.hellos === k) throw new Error('no hello for a plugin reloaded ' + (i ? 'twice' : 'once')); }
    },
    // the last place sold once, however many ask in the same tick: the PILOT seat, a limited rifle, the airframe
    *lastplace() {
      yield until(() => D().game.phase === 'battle' && D().srv.on && ctls.filter((c) => alive(c) && !c.bot && c.team === 2).length > 3, 'the battle', 60); const g = E.plugin, K = D().CONFIG.GAME.CLASSES, KT = D().CONFIG.KITS, H0 = D().helis[2], men = ctls.filter((c) => alive(c) && !c.bot && c.team === 2).slice(0, 3); men.forEach((c) => { c.stunt = 'x'; c.q = []; c.hold = 0; });
      const forgets = (c, id) => { P(c).unlocks.delete(id); const x = g.acc(c.slot); if (x) x.unlocks.delete(id); if (P(c).kit === 'awp' || P(c).kitNext === 'awp') { P(c).kit = 'rifle'; P(c).kitNext = ''; } };      // (the plugin too: else its next word gives it back)
      const buy = function* (what, id) {
        for (const c of men) { forgets(c, id); if (P(c).cls === 'pilot' || P(c).cls === 'sniper') D().fn.applyClass(P(c), 'rifleman'); g.setPoints(c.slot, 29); c.pawn.hp = 0; E.die(c.pawn); } yield 0.4; for (const h of H0) if (h.owner >= 0 && !ctls[h.owner].bot) h.owner = -1;
        for (const c of men) hooks.chat({ player: c, text: what, team: 2 }); yield 0.6; return men.filter((c) => P(c).unlocks.has(id)).length; };
      let k = K.pilot.max; K.pilot.max = 1; let n = yield* buy('!pilot', 'pilot'); if (n !== 1) throw new Error(n + ' men paid for the one PILOT place'); K.pilot.max = k; yield 8;
      const air = H0.filter((h) => h.ent).length; k = K.pilot.max; K.pilot.max = 9; n = yield* buy('!pilot', 'pilot'); if (n !== Math.min(3, air)) throw new Error(n + ' men paid for ' + air + ' airframe(s)'); K.pilot.max = k; yield 8;
      k = KT.awp.max; KT.awp.max = 1; n = yield* buy('!armory awp', 'awp'); if (n !== 1) throw new Error(n + ' men paid for the one AWP'); KT.awp.max = k; yield 8;
      // the class limit alone holds too (SNIPER 1, no SNIPER yet); who is a SNIPER already takes no second place; the other side and other things on order don't count
      const F = D().fn, foes = ctls.filter((c) => alive(c) && !c.bot && c.team === 3).slice(0, 2), S = K.sniper, sn = S.max; foes.forEach((c) => { c.stunt = 'x'; c.q = []; c.hold = 0; });
      S.max = 1; n = yield* buy('!armory awp', 'awp'); if (n !== 1) throw new Error(n + ' men paid for the one SNIPER place'); S.max = sn; yield 8;
      const dead = function* (l) { for (const c of l) { for (const x of ['awp', 'rifle', 'pilot']) forgets(c, x); g.setPoints(c.slot, 29); c.pawn.hp = 0; E.die(c.pawn); } yield 0.4; }, ask = (c, id) => hooks.chat({ player: c, text: '!armory ' + id, team: c.team }), both = (a, b, x, y, m) => { if (!P(a).unlocks.has(x) || !P(b).unlocks.has(y)) throw new Error(m + ': ' + [...P(a).unlocks] + ' | ' + [...P(b).unlocks]); };
      const [a, b] = men, others = [...D().players.values()].filter((q) => q.team === 2 && q.cls === 'sniper' && q !== P(a) && q !== P(b)).length;
      yield* dead([a, b]); for (const c of [a, b]) { F.applyClass(P(c), 'sniper'); P(c).kit = 'scout'; } S.max = others + 2; ask(a, 'awp'); ask(b, 'awp'); yield 0.6; S.max = sn; both(a, b, 'awp', 'awp', 'a full class of SNIPERs: two of them asked for the AWP'); yield 8;
      yield* dead([a, b, ...foes]); for (const c of [a, b, ...foes]) F.applyClass(P(c), 'rifleman'); k = KT.awp.max; KT.awp.max = 1; ask(foes[0], 'awp'); ask(a, 'rifle'); ask(b, 'awp'); yield 0.6; KT.awp.max = k; both(a, b, 'rifle', 'awp', 'an enemy bought the AWP and a friend a rifle in the same tick'); if (!P(foes[0]).unlocks.has('awp')) throw new Error('the enemy got no AWP');
      yield 8; yield* dead(men); for (const c of men) F.applyClass(P(c), 'rifleman'); for (const h of H0) if (h.owner >= 0 && !ctls[h.owner].bot) h.owner = -1; k = K.pilot.max; K.pilot.max = 1; ask(a, 'rifle'); ask(b, 'pilot'); yield 0.6; K.pilot.max = k; both(a, b, 'rifle', 'pilot', 'a friend bought a rifle as he asked for the PILOT seat');
      // a second apart: the first has his answer but no airframe before he deploys, and an AWP bought in the field waits for the next deploy
      yield 8; yield* dead(men); for (const c of men) F.applyClass(P(c), 'rifleman'); for (const h of H0) if (h.owner >= 0 && !ctls[h.owner].bot) h.owner = -1; const up = H0.filter((h) => h.ent && !(h.owner >= 0 && ctls[h.owner] && !ctls[h.owner].bot)).length; k = K.pilot.max; K.pilot.max = 9;
      for (const c of men) { P(c).deployAt = E.time() + 9; ask(c, 'pilot'); yield 1; } n = men.filter((c) => P(c).unlocks.has('pilot')).length; K.pilot.max = k; if (n !== Math.min(3, up)) throw new Error(n + ' men paid one after the other for ' + up + ' airframe(s)');
      yield 8; yield* dead([a, b]); for (const c of [a, b]) F.applyClass(P(c), 'rifleman'); yield until(() => [a, b].every((c) => alive(c) && P(c).deployed), 'both in the field', 40); k = KT.awp.max; KT.awp.max = 1; const rack = [...world].filter(([w]) => /^mv_kit/.test(w)).map(([, e]) => e.pos);
      for (const c of [a, b]) for (const q of rack) { if (P(c).unlocks.has('awp')) break; c.pawn.pos = { ...q }; yield 0.2; ask(c, 'awp'); yield 1; } const own = [a, b].filter((c) => P(c).unlocks.has('awp')), next = P(own[0] || a).kitNext; KT.awp.max = k; if (own.length !== 1) throw new Error(own.length + ' men in the field paid for the one AWP (kit of the first: ' + P(a).kit + ', next ' + next + ')');
      [...men, ...foes].forEach((c) => { c.stunt = ''; });
    },
    // the crew list of a helicopter: long names end with "..", short ones stay whole
    *names() {
      yield until(() => D().game.phase === 'battle' && foot((c) => c.team === 2) && D().helis[2].some((h) => h.ent && h.state === 'parked'), 'the battle', 60); const c = foot((q) => q.team === 2), h = D().helis[2].find((x) => x.ent && x.state === 'parked'), i = h.seats.findIndex((s) => s.slot < 0 && s.kind !== 'pilot'); c.stunt = 'x'; c.q = []; c.hold = 0;
      for (const [name, want] of [['Lieutenant Commander', 'Lieutenant Com..'], ['exactly15 chars', 'exactly15 chars']]) { c.name = name; if (!P(c).heli && !D().fn.enterHeli(P(c), c.pawn, h, i)) throw new Error('not aboard'); yield 1; const t = E.hudText(c.slot, 'mv_seat_' + (i + 1)); if (t !== h.seats[i].kind.toUpperCase() + '  ' + want) throw new Error('the crew list says "' + t + '"'); }
      c.stunt = '';
    },
    // the seat of a man who dropped out waits for him, whoever else carries his name on the other side; also over a script reload
    *namesake() {
      yield until(() => D().game.phase === 'battle' && foot((c) => c.team === 2), 'the battle', 60); const a = foot((c) => c.team === 2), s = a.slot, quit = (c) => { E.depart(c, 0.05); hooks.disc({ playerSlot: c.slot }); }, come = (slot) => { const b = E.addPlayer(false, slot); b.name = 'Bob'; b.stunt = 'x'; return b; };
      a.stunt = 'x'; a.name = P(a).name = 'Bob'; D().fn.grantSeat(P(a)); if (P(a).seatLives !== 2) throw new Error('no seat'); quit(a); yield 0.5; const b = come(25); yield 1.5; if (P(b).team !== 3 || P(b).seatLives) throw new Error('the namesake: side ' + P(b).team + ', seat ' + P(b).seatLives); const n = come(s); yield 1.5; if (P(n).seatLives !== 2) throw new Error('back again: ' + P(n).seatLives + ' lives of his seat');
      E.reload(); yield 1.5; if (P(n).seatLives !== 2 || P(b).seatLives) throw new Error('after a script reload: ' + P(n).seatLives + ' and ' + P(b).seatLives);
    },
    // a man takes over a bot in a helicopter: he has a gun, not only a knife. One who leaves the server at a mounted gun, in a bot's body: the bot walks and is armed
    *takeover() {
      const bots = () => ctls.filter((c) => alive(c) && c.bot && P(c) && P(c).deployed && !c.pawn.driver), has = (q) => q.weapons.map((w) => w.n.replace('weapon_', '')).filter((x) => !/knife|healthshot/.test(x)), mate = (b) => ctls.find((x) => alive(x) && !x.bot && x.team === b.team && P(x) && P(x).deployed && x.stunt !== 'x');
      const take = (b) => { const a = mate(b); if (!a) throw new Error('no human'); a.stunt = 'x'; a.q = []; a.hold = 0; b.god = true; a.pawn.hp = 0; E.die(a.pawn, undefined); a.ctrl = b.pawn; b.pawn.driver = a; hooks.botctl({ controller: a }); return a; };
      yield until(() => bots().some((c) => P(c).heli && mate(c)), 'a bot in a helicopter', 120); const b = bots().find((c) => P(c).heli && mate(c)); take(b); yield 1; if (!has(b.pawn).length || !b.pawn.mt || b.pawn.scale !== 1) throw new Error('taken over in a helicopter: weapons ' + has(b.pawn) + ', move ' + b.pawn.mt + ', scale ' + b.pawn.scale);
      for (const seat of ['mount', 'heli']) {
        const find = () => bots().find((c) => !P(c).aiRole && !P(c).heli && P(c).mount < 0 && mate(c) && (seat === 'mount' ? D().mounts.some((x) => x.user < 0 && x.team === c.team && !x.flag) : D().helis[c.team].some((h) => h.ent && /parked|flying/.test(h.state) && !h.engineOut && h.seats.some((s) => s.kind === 'rider' && s.slot < 0)))); yield until(find, 'an infantry bot and a free ' + seat, 120); const c = find(), a = take(c); const h = D().helis[c.team].find((x) => x.ent && /parked|flying/.test(x.state) && !x.engineOut && x.seats.some((s) => s.kind === 'rider' && s.slot < 0));
        if (!(seat === 'mount' ? D().fn.takeMount(P(a), c.pawn, D().mounts.find((x) => x.user < 0 && x.team === c.team && !x.flag)) : D().fn.enterHeli(P(a), c.pawn, h, h.seats.findIndex((s) => s.kind === 'rider' && s.slot < 0)))) throw new Error('no seat: ' + seat);
        yield 0.3; a.ctrl = null; c.pawn.driver = null; E.depart(a, 0); hooks.disc({ playerSlot: a.slot }); yield 1; if (c.pawn.hp > 0 && (!has(c.pawn).length || !c.pawn.mt || (c.pawn.cam && c.pawn.cam.mode !== 0))) throw new Error('left behind in a ' + seat + ': weapons ' + has(c.pawn) + ', move ' + c.pawn.mt + ', camera ' + (c.pawn.cam ? c.pawn.cam.mode : 0)); c.god = false;
      }
    },
    // a script reload while the plugin is quiet and a man leaves: the bot that gets his slot has none of his points
    *leftpoints() {
      yield until(() => D().game.phase === 'battle' && D().srv.on && foot(), 'the battle', 60); const c = foot(), s = c.slot; c.stunt = 'x'; E.depart(c, 0.05); hooks.disc({ playerSlot: s }); yield 0.3; const p = D().fn.P(s); p.rq = 5; p.unlocks.add('rifle'); E.addPlayer(true, s); yield 0.5;
      const q = D().players.get(s); if (!q.bot || q.rq || q.unlocks.size) throw new Error('the bot in his slot has ' + q.rq + ' points and [' + [...q.unlocks] + ']');
    },
    // the second helicopter with the gap going back and forth over the line, the airframe alive and lost
    *flap() {
      yield until(() => D().game.phase === 'battle', 'the battle', 60); const G = D().game, S = D().CONFIG.HELI.SECOND, a0 = D().stats.secondHelis || 0; let up = 0;
      for (let k = 0; k < 64 * 40; k++) { G.tickets[2] = 400; G.tickets[3] = 400 + (k % 2 ? S.BEHIND + 1 : S.BEHIND - S.BEHIND_HYST); yield 0; up = Math.max(up, D().helis[2].filter((h) => (h.home || h.team) === 2).length); if (D().helis[3].filter((h) => h.home === 3).length > D().CONFIG.HELI.PER_SIDE) throw new Error('the leader got one too'); }
      if ((D().stats.secondHelis || 0) - a0 !== 1) throw new Error((D().stats.secondHelis || 0) - a0 + ' second helicopters while the gap swung (the first stayed alive)');
      const r = D().helis[2].find((h) => h.reserve); fly(r, -2000, -800, 90); D().fn.damageHeli(r, 9999, -1, 'at'); const t0 = E.time(), a1 = D().stats.secondHelis; let back = 0;
      for (let k = 0; k < 64 * 90 && !back; k++) { G.tickets[2] = 400; G.tickets[3] = 400 + (k % 128 < 64 ? S.BEHIND + 1 : S.BEHIND - S.BEHIND_HYST); yield 0; const x = D().helis[2].find((h) => h.reserve); if (E.time() - t0 > 12 && x && x.state === 'parked') back = E.time() - t0; }
      if (up > D().CONFIG.HELI.PER_SIDE + 1) throw new Error(up + ' airframes'); if (back && back < D().CONFIG.HELI.RESPAWN - 1) throw new Error('a lost second helicopter was back after ' + back.toFixed(0) + ' s, the respawn takes ' + D().CONFIG.HELI.RESPAWN);
    },
    // the once-a-minute perf line names the dearest modules
    *perfline() {      // (PERF_LOG 20.05: a line that does not fall on one of the timed ticks, as on a server)
      yield until(() => stats.msgs.filter((m) => /perf: /.test(m)).length > 1, 'two perf lines', 150); const l = stats.msgs.filter((m) => /perf: /.test(m)); if (l.some((m) => !/, top /.test(m))) throw new Error('no module times in: ' + l.find((m) => !/, top /.test(m)).slice(-80)); },
    // a shell at the foot of a tower: no smoke round the man on top of it; the same shell with nobody up there smokes
    *tower() {
      yield until(() => D().game.phase === 'battle' && D().cfx.load >= 20 && foot(), 'the battle', 60); const c = foot(); c.stunt = 'tower'; const X = D().cfx, hit = { x: -1200, y: -700, z: E.ground(-1200, -700) }; const shell = () => D().fn.blast({ pos: { ...hit }, radius: 1, damage: 0, team: 5 - c.team, slot: -1, loader: -1, fo: -1, heliRadius: 0, heliDamage: 0, gunRadius: 0, src: 'arty' });
      for (const [z, want] of [[150, 0], [0, 1]]) { yield until(() => X.slots.smoke.filter((q) => E.time() >= q.until).length > 3, 'free smoke emitters', 40); X.q.length = 0; c.pawn.hp = 100; for (let k = 0; k < 16; k++) { c.pawn.pos = { x: hit.x + 60, y: hit.y, z: hit.z + z }; c.pawn.vel = { x: 0, y: 0, z: 0 }; yield 0; } const n = X.n.smoke || 0; shell(); for (let k = 0; k < 20; k++) { c.pawn.pos = { x: hit.x + 60, y: hit.y, z: hit.z + z }; yield 0; } const got = (X.n.smoke || 0) - n; if (want ? !got : got) throw new Error('a man ' + z + ' u over the burst: ' + got + ' smoke'); }
      c.stunt = '';
    },
    // a burning helicopter whose pilot leaves the server, over the river and over land; the last seconds of a cough on one that is taken home
    *leaver() {
      for (const [x, y] of [[0, -700], [-2000, -800]]) {
        yield until(() => H().some((h) => h.seats[0].slot >= 0 && ctls[h.seats[0].slot] && !ctls[h.seats[0].slot].bot && h.state === 'flying'), 'a human in the air', 120); const h = H().find((q) => q.seats[0].slot >= 0 && ctls[q.seats[0].slot] && !ctls[q.seats[0].slot].bot && q.state === 'flying');
        h.pos = { x, y, z: 500 }; h.guardUntil = 0; D().fn.damageHeli(h, h.hp - h.maxHp * 0.1, -1, 'at'); yield 0.3; if (!runs('fire') && D().cfx.slots.fire.length) throw new Error('it does not burn at 10 %');
        const c = ctls[h.seats[0].slot]; hooks.disc({ playerSlot: c.slot }); c.pawn.valid = false; ctls[c.slot] = undefined; yield 40; const p = [...st].filter(([e, s]) => s.on && kind(e.name) === 'fire').length, burning = H().filter((q) => (q.state === 'flying' || q.state === 'crashing') && q.hp / q.maxHp < 0.18).length;
        if (p > burning) throw new Error(p + ' fires for ' + burning + ' burning helicopters');
      }
    },
    // no plugin: the PILOT of a captured flag dies, waits at the briefing room with his airframe and takes another class with MOUSE1: the airframe
    // is the side's again; a dead PILOT who changes side is no PILOT any more (nobody without a seat is)
    *seat() {
      yield until(() => D().game.phase === 'battle' && foot(), 'the battle', 60); if (D().srv.on) throw new Error('this case runs without a plugin');
      const c = foot(), q = P(c), F = D().fn, own = () => H().filter((h) => h.owner === c.slot).length;
      c.stunt = 'seat'; D().CONFIG.GAME.CLICK_MENU.ON = false; q.seatLives = 0;      // (with the cursor up the keys belong to the menu)
       F.grantSeat(q); if (q.seatLives !== 2) throw new Error('a captured flag gave ' + q.seatLives + ' lives of the seat'); q.cls = 'pilot'; q.clsPick = true; q.kitNext = 'pilot'; const h = D().helis[c.team].find((x) => x.ent); h.owner = c.slot;
      c.pawn.hp = 0; E.die(c.pawn, undefined); yield until(() => c.pawn.hp > 0 && !q.deployed && q.role, 'him in the briefing room', 40); if (q.cls !== 'pilot') throw new Error('the seat did not survive his first death'); h.owner = c.slot; yield 0.7;
      for (let k = 0; k < 8 && q.cls === 'pilot'; k++) { c.pawn.keys = E.IN.ATTACK; yield 0; yield 0.1; } if (q.cls === 'pilot') throw new Error('MOUSE1 did not change his class'); if (own()) throw new Error('he is ' + q.cls + ' and still owns ' + own() + ' helicopter(s)');
      q.seatLives = 1; q.cls = 'pilot'; yield until(() => q.deployed, 'his deploy', 40); q.seatLives = 2; q.cls = 'pilot'; c.pawn.hp = 0; E.die(c.pawn, undefined); yield 0.1; c.team = 5 - c.team; yield 0.1; if (q.cls === 'pilot' && F.classLocked(q, 'pilot')) throw new Error('dead, on the other side, PILOT without a seat');
      c.stunt = '';
    },
  };
  let gen = opt.case ? CASES[opt.case]() : null, wait = null, end = 0, finished = !gen;
  return {
    act() {
      if (!gen) return; const t = E.time();
      if (wait) { let ok = false; try { ok = wait.f(); } catch (e) {} if (!ok) { if (t > end) { fail('join ' + opt.case + ': waited in vain for ' + wait.what); gen = null; } return; } wait = null; } else if (t < end) return;
      try { const r = gen.next(); if (r.done) { gen = null; finished = true; return; } if (typeof r.value === 'object') { wait = r.value; end = t + wait.s; } else end = t + r.value; } catch (e) { fail('join ' + opt.case + ': ' + e.message + (process.env.JOIN_STACK ? e.stack : '')); gen = null; finished = true; }
    },
    after() { follow(); },
    end() { const rg = 'bot_path_require_reachable_goal'; const want = D().CONFIG.BOT_PATH_FREE ? 1 : 0; if ((stats.cmds[rg] || 0) !== want || (want && opt['cfg.BOT_PATH_FREE'] === undefined)) fail('join: ' + rg + ' was sent ' + (stats.cmds[rg] || 0) + ' times, BOT_PATH_FREE ' + D().CONFIG.BOT_PATH_FREE); if (!finished) fail('join ' + opt.case + ' did not finish'); console.log('join: ' + sent + ' effect starts, longest ' + Object.entries(seenMax).map(([k, v]) => k + ' ' + v.toFixed(1)).join(', ')); },
  };
}
