// entries_hook.mjs: how full the HUD layouts get on a public server (docs/HUD.md "A HUD that stays": an entry (player, panel, class) is never freed). AI-generated (Claude) for skink52, 26 Dec 2026.
//   node test/mock.mjs 64 2700 humans=64 plugin=1 scenario=fuzz fuzz=none hook=test/entries_hook.mjs turnover=0.3
// turnover: this share of the men is replaced over the run, evenly: a man leaves, another comes into his slot a few seconds later. top=<n>: how many panels to list
const stats2 = (D) => D.stats;
export function makeHook(E) {
  const { opt, ctls, world, addPlayer, depart } = E, H = world.get('mv_hud').constructor.prototype, lay = new Map(), end = +(opt.secs || process.argv[3] || 600);
  const put = (name, s, id, c) => { let l = lay.get(name); if (!l) lay.set(name, l = new Map()); let m = l.get(s); if (!m) l.set(s, m = new Set()); m.add(id + '#' + c); };
  const o1 = H.SetHasClassForPlayer; H.SetHasClassForPlayer = function (s, id, c, on) { const r = o1.call(this, s, id, c, on); if (on) put(this.name, s, id, c); return r; };
  const o2 = H.SetHasClass; if (o2) H.SetHasClass = function (id, c, on) { const r = o2.call(this, id, c, on); put(this.name, -1, id, c); return r; };
  const n = Math.round(ctls.filter((c) => c && !c.bot).length * +(opt.turnover || 0)), left = []; let done = 0;
  const count = () => { let top = 0, who = '', all = 0; for (const [name, l] of lay) { let k = 0; for (const m of l.values()) k += m.size; all += k; if (k > top) { top = k; who = name; } } return [top, who, all]; };
  // what CS2 packs of one copy: every entry (5 bytes), every id and class name it ever used (+ 2), the texts that are up (+ 4). The script's own estimate has the last two
  const packed = () => { let top = 0, who = '', worst = {}; for (const c of E.D().hudCopies) { if (!c) continue; let n = 0; for (const m of (lay.get(c.name) || new Map()).values()) n += m.size; let tab = 0; for (const x of c.ids) tab += x.length + 2; for (const x of c.names) tab += x.length + 2; let txt = 0; for (const p of E.D().players.values()) if (E.D().hudCopies[p.slot % E.D().hudCount] === c) txt += p.hudTxt || 0; const b = n * 5 + tab + txt; if (b > top) { top = b; who = c.name + ': ' + n + ' entries, tables ' + tab + ', texts ' + txt; } } return [top, who]; };
  let peak = [0, ''];
  const line = []; let next = 300;
  return {
    act() {
      const t = E.time();
      if (n && done < n && t > (done + 1) * (end - 60) / (n + 1)) { done++; const c = ctls.filter((x) => x && !x.bot && !x.gone)[Math.floor(Math.random() * ctls.filter((x) => x && !x.bot && !x.gone).length)]; if (c) { const s = c.slot; E.hooks.disc({ playerSlot: s }); depart(c, 0.1); left.push([t + 5, s]); } }
      while (left.length && t > left[0][0]) { const [, s] = left.shift(); if (!ctls[s]) addPlayer(false, s, 2); }
      if (t >= next) { line.push(Math.round(t / 60) + ' min ' + count()[0]); next += 300; }
    },
    after(step) { if (step % 640 === 0 && E.D() && E.D().hudCount) { const q = packed(); if (q[0] > peak[0]) peak = q; } },
    end() {
      const [top, who, all] = count(), by = {}; for (const l of lay.values()) for (const m of l.values()) { const q = {}; for (const k of m) { const [id, c] = k.split('#'), g = id + ' ' + c.replace(/\d+/g, '*'); q[g] = (q[g] || 0) + 1; } for (const g in q) { const b = by[g] || (by[g] = [0, 0]); b[0] += q[g]; b[1] = Math.max(b[1], q[g]); } }
      const every = new Set(); let slots = 0; for (const l of lay.values()) for (const [q, m] of l) if (q >= 0) { slots++; for (const k of m) every.add(k); }
      { const D = E.D(), full = Math.max(...D.hudCopies.map((c) => D.fn.hudSize(c))); if (Math.abs(full - packed()[0]) > 400) E.fail('the script puts the fullest copy at ' + full + ' bytes, here ' + packed()[0]); if (full > 15000) E.fail('a layout copy of ' + full + ' bytes: over the brake (HUD_SIZE_MAX)'); if (opt.most && top > +opt.most) E.fail(top + ' entries in ' + who + ', want at most ' + opt.most); console.log('HUD brake: full copies ' + (stats2(D).hudFull || 0) + ', steps kept back ' + (stats2(D).hudStepsKept || 0)); }
      const men = [...(lay.get(who) || new Map())].map(([s, m]) => s + ':' + m.size).join(' ');
      console.log('HUD packed: at most ' + (peak[0] / 1024).toFixed(1) + ' KB of 16 (' + peak[1] + ')\nHUD entries: fullest ' + top + ' (' + who + ', ' + (top * 5 / 1024).toFixed(1) + ' KB at 5 bytes), all ' + all + ' in ' + lay.size + ' copies; ' + done + ' men replaced; a slot that did everything anybody did: ' + every.size + ' (' + (every.size * 5 / 1024).toFixed(1) + ' KB); ' + line.join(', ') + '\n  slots there: ' + men + '\n  ' + Object.entries(by).sort((a, b) => b[1][0] - a[1][0]).slice(0, +(opt.top || 30)).map(([g, b]) => g + ' ' + b.join('/')).join(', '));
    },
  };
}
