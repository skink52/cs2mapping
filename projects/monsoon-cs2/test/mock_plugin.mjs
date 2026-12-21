// A stand-in for the MonsoonMode CounterStrikeSharp plugin (plugin/MonsoonMode) inside test/mock.mjs: it reads the script's
// `echo mv_evt ...` lines and answers with RunScriptInput mv_srv_on / mv_srv, the payload in the name of an info_target passed as the
// activator and caller, as the real plugin does. Its rules are a JS copy of plugin/MonsoonMode/Core (Economy.cs, SkinGate.cs); the
// C# core has its own unit tests (plugin/MonsoonMode/tests). This tests the SCRIPT's half of the bridge; it proves nothing about CS2.
//
// env: { now(), ctl(slot), input(name, data), makeEnt(name), setModel(pawn, model), log(text) }
export class MockPlugin {
  constructor(env, opts = {}) {
    this.env = env;
    this.rules = { cap: 0, carry: 0, keep: 0, rates: {}, costs: {}, life: [], grantOn: {}, crateCooldown: 45, cratesAlive: 1, buysPer10s: 10, ...(opts.rules || {}) };
    this.map = { cap: 30, carry: 6, keep: 900 };            // (S2 scale; the hello sets the map's own)
    this.limits = opts.limits || {};
    this.skins = opts.skins !== false;
    this.grace = 0.2;
    // 'spawn' | 'rename' | 'none' (rename, no entity after the first: the script uses the last one / looks it up)
    // | 'spawnnone' (spawn, never an entity in the input: the script looks the newest unread one up; the old ones live 0.5 s)
    // | 'blind' (never an entity, and the mailboxes cannot be found: the script must stay local, say nomail, and not loop)
    this.mailMode = opts.mailMode || 'spawn';
    this.seq = 0; this.mailLive = [];
    this.mute = false;                              // a plugin that stopped answering (unloaded, crashed)
    this.queue = [];
    this.byId = new Map(); this.slotId = new Map(); this.round = -1;
    this.crates = new Map(); this.crateAt = new Map(); this.ops = new Map();
    this.gate = new Map();                          // slot -> { dead, spawnAt, wanted }
    this.stats = { lines: 0, bad: 0, sent: 0, pings: 0, nomail: 0, earned: 0, spent: 0, denied: 0, restored: 0, skinSet: 0, skinHeld: 0, skinOnDead: 0, ops: {} };
    this.mailbox = null;
  }
  get cap() { return this.rules.cap > 0 ? this.rules.cap : this.map.cap; }
  get carry() { return this.rules.carry > 0 ? this.rules.carry : this.map.carry; }
  get keep() { return this.rules.keep > 0 ? this.rules.keep : this.map.keep; }
  // a console line from the script (Console.ServerCommand); handled at the next frame, as CS2's command buffer would
  line(text) {
    const w = String(text).trim().split(/\s+/);
    if (w[0] !== 'echo' || w[1] !== 'mv_evt') return false;
    this.queue.push(w.slice(2));
    return true;
  }
  // once per mock tick, before the script's think
  tick() {
    const now = this.env.now();
    this.mailLive = this.mailLive.filter((e) => { if (now >= e.dieAt) { e.valid = false; return false; } return true; });
    const q = this.queue; this.queue = [];
    for (const w of q) { if (!this.mute) this.apply(w); }
    if (!this.mute) for (const slot of this.gate.keys()) this.flushSkin(slot);
  }
  acc(slot) { const id = this.slotId.get(slot); return id === undefined ? null : this.byId.get(id) || null; }
  idOf(c) { return c.sid || ('p' + c.slot); }
  // ---------------------------------------------------------------- map -> plugin
  apply(w) {
    this.stats.lines++;
    const slot = +w[0], op = String(w[1] || '').toLowerCase(), a = w.slice(2), n = (i, d) => (Number.isFinite(+a[i]) && a[i] !== undefined ? +a[i] : d);
    this.stats.ops[op] = (this.stats.ops[op] || 0) + 1;
    if (!Number.isInteger(slot) || slot < -1 || slot > 63) { this.stats.bad++; return; }
    if (op === 'hello') { if (n(2, 0) > 0) this.map.cap = n(2); if (n(3, 0) > 0) this.map.carry = n(3); if (n(4, 0) > 0) this.map.keep = n(4);
      // (S3) the map's life / grant rules (Economy.MapRules), used while this stand-in's own rules are empty
      if (a.length > 5) { this.map.life = a[5] && a[5] !== '0' ? a[5].split('-').filter(Boolean) : []; this.map.grantOn = {}; for (const pr of (a[6] && a[6] !== '0' ? a[6].split('.') : [])) { const kv = pr.split('-'); if (kv.length === 2 && kv[0] && kv[1]) this.map.grantOn[kv[0]] = kv[1]; } }
      this.sendOn(); return; }
    if (op === 'sync') { this.sendAll(); return; }
    if (op === 'ping') { this.stats.pings++; this.send('p1.' + this.stats.sent); return; }
    if (op === 'nomail') { this.stats.nomail++; if (this.mailMode === 'spawn' || this.mailMode === 'spawnnone') { this.mailMode = this.mailMode === 'spawn' ? 'rename' : 'none'; this.sendOn(); } return; }
    if (op === 'round') { if (n(0, 0) !== this.round) { this.round = n(0, 0); for (const acc of this.byId.values()) this.roundOver(acc); this.crates.clear(); this.crateAt.clear(); for (const s of this.slotId.keys()) this.state(s, 0, 'round'); } return; }
    const c = this.env.ctl(slot);
    if (!c) return;
    if (op === 'skin') { if (this.skins) this.askSkin(c, a[0] || ''); return; }
    if (c.bot) return;
    const id = this.idOf(c);
    if (this.slotId.get(slot) !== id) this.join(slot, id);
    const now = this.env.now();
    if (op === 'join') this.state(slot, 0, 'join');
    else if (op === 'earn') {
      const acc = this.acc(slot), why = String(a[0] || '0');
      const rate = this.rules.rates[why] !== undefined ? this.rules.rates[why] : n(1, 0);
      const m = n(2, 100) >= 50 && n(2, 100) <= 300 ? n(2, 100) : 100;
      // (S2) Economy.Earn: the multiplier's remainder is kept in hundredths (Account.Frac)
      const sum = Math.max(0, rate) * m + (acc.frac || 0); acc.frac = rate > 0 ? sum % 100 : (acc.frac || 0);
      const before = acc.points; acc.points = Math.min(this.cap, acc.points + (rate > 0 ? Math.floor(sum / 100) : 0));
      const gain = acc.points - before; this.stats.earned += gain;
      const g = this.grantOn()[why]; if (g) acc.unlocks.add(g);
      this.state(slot, gain, why);
    } else if (op === 'buy') {
      const acc = this.acc(slot), uid = String(a[0] || '0'), cost = this.rules.costs[uid] !== undefined ? this.rules.costs[uid] : n(1, -1);
      let code = 0;
      if (acc.unlocks.has(uid)) code = 3;
      else if (!this.rateOk(slot, now)) code = 6;
      else if (cost < 0) code = 4;
      else if (acc.points < cost) code = 1;
      else { acc.points -= cost; acc.unlocks.add(uid); this.stats.spent += cost; }
      if (code !== 0 && code !== 3) this.stats.denied++;
      this.send('b1.' + slot + '.' + uid + '.' + code + '.' + cost);
      this.state(slot, 0, 'buy');
    } else if (op === 'crate') {
      let ok = false, wait = 0;
      const t = this.crateAt.get(slot), alive = this.crates.get(slot) || 0;
      if (!this.rateOk(slot, now)) wait = 1;
      else if (t !== undefined && now - t < this.rules.crateCooldown) wait = Math.ceil(this.rules.crateCooldown - (now - t));
      else if (alive >= this.rules.cratesAlive && n(0, 0) !== 1) wait = 0;
      else { ok = true; this.crates.set(slot, alive >= this.rules.cratesAlive ? alive : alive + 1); this.crateAt.set(slot, now); }   // (S3: "crate 1" replaces his old one)
      this.send('k1.' + slot + '.' + (ok ? 1 : 0) + '.' + wait);
    } else if (op === 'crategone') { const k = this.crates.get(slot) || 0; if (k <= 1) this.crates.delete(slot); else this.crates.set(slot, k - 1); }
    else this.stats.bad++;
  }
  rateOk(slot, now) { const q = this.ops.get(slot) || []; while (q.length && now - q[0] > 10) q.shift(); if (q.length >= this.rules.buysPer10s) { this.ops.set(slot, q); return false; } q.push(now); this.ops.set(slot, q); return true; }
  roundOver(acc) { acc.unlocks.clear(); acc.points = Math.min(acc.points, this.carry); acc.round = this.round; }
  join(slot, id) {
    const now = this.env.now();
    const old = this.slotId.get(slot); if (old !== undefined && old !== id) this.leave(slot);
    for (const [s, v] of this.slotId) if (v === id && s !== slot) this.slotId.delete(s);
    this.slotId.set(slot, id);
    let acc = this.byId.get(id);
    if (!acc || (acc.leftAt >= 0 && now - acc.leftAt > this.keep)) { acc = { points: 0, frac: 0, unlocks: new Set(), round: this.round, leftAt: -1 }; this.byId.set(id, acc); }
    else if (acc.leftAt >= 0 && (acc.points > 0 || acc.unlocks.size)) this.stats.restored++;
    acc.leftAt = -1;
    if (acc.round !== this.round) this.roundOver(acc);
    return acc;
  }
  leave(slot) { const id = this.slotId.get(slot); if (id === undefined) return; this.slotId.delete(slot); const acc = this.byId.get(id); if (acc) acc.leftAt = this.env.now(); this.crates.delete(slot); }
  // (S3) the server's rules when set, else the map's (hello)
  lifeList() { return this.rules.life.length ? this.rules.life : this.map.life || []; }
  grantOn() { return Object.keys(this.rules.grantOn).length ? this.rules.grantOn : this.map.grantOn || {}; }
  death(slot) { const g = this.g(slot); g.dead = true; const acc = this.acc(slot); if (acc && this.lifeList().map((u) => acc.unlocks.delete(u)).some(Boolean)) this.state(slot, 0, 'death'); }
  spawned(slot) { const g = this.g(slot); g.dead = false; g.spawnAt = this.env.now(); }
  // ---------------------------------------------------------------- skins (SkinGate.cs)
  g(slot) { let g = this.gate.get(slot); if (!g) { g = { dead: true, spawnAt: -1e9, wanted: '' }; this.gate.set(slot, g); } return g; }
  askSkin(c, model) {
    if (!/^[A-Za-z0-9_/.-]+\.vmdl$/.test(model) || model.includes('..')) { this.stats.bad++; return; }
    const g = this.g(c.slot), alive = c.pawn && c.pawn.hp > 0 && !c.spec && !c.gone;
    if (alive && g.dead) { g.dead = false; g.spawnAt = this.env.now(); }   // SkinGate.Request: counts as a spawn (held one grace)
    if (!alive) g.dead = true;
    g.wanted = model;
    if (!g.dead && this.env.now() - g.spawnAt >= this.grace) this.flushSkin(c.slot);
    else { this.stats.skinHeld++; this.send('m1.' + c.slot + '.0'); }
  }
  flushSkin(slot) {
    const g = this.gate.get(slot); if (!g || !g.wanted) return;
    const c = this.env.ctl(slot); if (!c || !c.pawn || c.spec || c.gone) return;
    if (c.pawn.hp <= 0) { g.dead = true; return; }
    if (g.dead || this.env.now() - g.spawnAt < this.grace) return;
    const m = g.wanted; g.wanted = '';
    if (c.pawn.model === m) return;
    if (c.pawn.hp <= 0) this.stats.skinOnDead++;
    this.env.setModel(c.pawn, m); this.stats.skinSet++;
    this.send('m1.' + slot + '.1');
  }
  // ---------------------------------------------------------------- plugin -> map
  sendOn() { this.send('on.1.1x0x0.' + (this.skins ? 1 : 0), 'mv_srv_on'); this.sendAll(); }
  sendAll() {
    this.send('l1.' + (Object.entries(this.limits).filter(([, v]) => v > 0).sort().map(([k, v]) => k + '-' + v).join('.') || '0'));
    this.sendCosts();
    for (let s = 0; s < 64; s++) { const c = this.env.ctl(s); if (!c || c.bot || c.gone) continue; if (this.slotId.get(s) !== this.idOf(c)) this.join(s, this.idOf(c)); this.state(s, 0, 'sync'); }
  }
  state(slot, gain, why) {
    const acc = this.acc(slot); if (!acc) return;
    const ids = [...acc.unlocks].sort();
    this.send('s1.' + slot + '.' + Math.max(0, acc.points) + '.' + (ids.length ? ids.join('-') : '0') + '.' + Math.max(0, gain) + '.' + (String(why).replace(/[^a-z0-9]/g, '') || '0'));
  }
  // set a player's points (tests): quiet = no s1 (the script's mirror is then out of date, as after a lost line)
  setPoints(slot, n, quiet) { const acc = this.acc(slot) || (this.env.ctl(slot) ? this.join(slot, this.idOf(this.env.ctl(slot))) : null); if (!acc) return; acc.points = n; acc.frac = 0; if (!quiet) this.state(slot, 0, 'admin'); }
  sendCosts() { this.send('c1.' + (Object.entries(this.rules.costs).filter(([, v]) => v >= 0).sort().map(([k, v]) => k + '-' + v).join('.') || '0')); }
  setLimits(l) { this.limits = l; this.send('l1.' + (Object.entries(l).filter(([, v]) => v > 0).sort().map(([k, v]) => k + '-' + v).join('.') || '0')); }
  send(payload, input) {
    if (this.mute) return;
    this.seq = this.seq % 999999 + 1;
    const name = 'mv_mail.' + this.seq + '.' + payload, M = this.mailMode, blind = M === 'blind';
    let e;
    if (M === 'rename' || M === 'none' || blind) { if (!this.mailbox) this.mailbox = this.env.makeEnt('mv_mail.0', blind); this.mailbox.name = name; e = this.mailbox; }
    else { e = this.env.makeEnt(name); e.dieAt = this.env.now() + 0.5; this.mailLive.push(e); }   // removed 0.5 s later, as the plugin does
    this.stats.sent++;
    // 'none' / 'spawnnone' / 'blind': CS2 might not pass the activator / caller through to the script
    const noEnt = blind || M === 'spawnnone' || (M === 'none' && this.stats.sent > 1);
    this.env.input(input || 'mv_srv', noEnt ? {} : { activator: e, caller: e });
  }
}
