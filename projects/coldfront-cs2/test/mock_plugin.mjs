// A stand-in for the WarfareMode server plugin (contract 1.1, create/serverplugins/WarfareMode/docs/CONTRACT.md) for test/engine.mjs: it reads the
// script's `echo cf_evt ...` lines and answers through cf_srv_on / cf_srv with the payload in an entity name. Forked from monsoon's
// test/mock_plugin.mjs (39209ce5) with the features skins, shop and credits. The map has no economy (DECISIONS), so a line of one counts as bad; with
// the feature "economy" it still sends the lines the real plugin would, which the script must ignore. It proves nothing about CS2 or the real plugin.
//
// env: { now(), ctl(slot), input(name, data), makeEnt(name), setModel(pawn, model), log(text) }
// With the feature word "upgrades" (proposed in docs/SERVER_TANK.md, not in the real plugin yet) it answers `up` with u1 and the number the map asked with; a tank's paint is the contract's own kind "vehicle".
// opts: { paint: { slot: { t|ct: id } }, ups: { slot: { word: level } }, noUps: true = never answers `up`, features: "economy-skins-shop-credits" | null (an old plugin: no fifth field), wear: { slot: { t|ct: { key: id } } }, pack: [i1 payload rests], mailMode }
export class MockPlugin {
  constructor(env, opts = {}) {
    this.env = env;
    this.features = opts.features === undefined ? 'economy-skins-shop-credits' : opts.features;
    this.skins = this.features === null ? opts.skins === true : this.features.includes('skins');
    this.guns = opts.guns; this.wear = opts.wear || {}; this.pack = opts.pack || []; this.noWear = !!opts.noWear;
    this.paint = opts.paint || {}; this.ups = opts.ups || {}; this.noUps = !!opts.noUps; this.tree = null; this.upAsked = []; this.upNo = {};
    this.items = new Map(); this.events = []; this.evs = []; this.refused = []; this.hello = null; this.order = [];
    this.grace = 0.2;
    // 'spawn' | 'rename' | 'none' (rename, no entity after the first: the script uses the last one / looks it up)
    // | 'spawnnone' (spawn, never an entity in the input: the script looks the newest unread one up; the old ones live 0.5 s)
    // | 'blind' (never an entity, and the mailboxes cannot be found: the script must stay local, say nomail, and not loop)
    this.mailMode = opts.mailMode || 'spawn';
    this.seq = 0; this.mailLive = [];
    this.mute = false;                              // a plugin that stopped answering (unloaded, crashed)
    this.queue = [];
    this.gate = new Map();                          // slot -> { dead, spawnAt, wanted }
    this.stats = { lines: 0, bad: 0, sent: 0, pings: 0, nomail: 0, skinSet: 0, skinHeld: 0, skinOnDead: 0, ops: {} };
    this.mailbox = null;
  }
  // a console line from the script (Console.ServerCommand); handled at the next frame, as CS2's command buffer would
  line(text) {
    const w = String(text).trim().split(/\s+/);
    if (w[0] !== 'echo' || w[1] !== 'cf_evt') return false;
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
  // ---------------------------------------------------------------- map -> plugin
  apply(w) {
    this.stats.lines++;
    const slot = +w[0], op = String(w[1] || '').toLowerCase(), a = w.slice(2), n = (i, d) => (Number.isFinite(+a[i]) && a[i] !== undefined ? +a[i] : d);
    this.stats.ops[op] = (this.stats.ops[op] || 0) + 1; this.order.push(op);
    if (w.join(' ').length > 380) this.stats.bad++;
    const F = this.features || '';
    if (!Number.isInteger(slot) || slot < -1 || slot > 63) { this.stats.bad++; return; }
    if (op === 'hello') { this.hello = a.slice(); this.items.clear(); this.events = []; this.tree = null; this.sendOn(); return; }
    if (op === 'ping') { this.stats.pings++; this.send('p1.' + this.stats.sent); return; }
    if (op === 'nomail') { this.stats.nomail++; if (this.mailMode === 'spawn' || this.mailMode === 'spawnnone') { this.mailMode = this.mailMode === 'spawn' ? 'rename' : 'none'; this.sendOn(); } return; }
    if (op === 'round') { if (!F.includes('credits')) this.stats.bad++; return; }
    if (op === 'items') { if (!F.includes('shop')) { this.stats.bad++; return; } const k = a[0], had = this.items.get(k); const s = had || new Set(); this.items.set(k, s); for (const x of a.slice(1)) for (const id of x.split('-')) if (id && id !== '0') s.add(id);
      if (!had && k === 'skin') for (const p of this.pack) this.send('i1.' + p); for (let i = 0; i < 64; i++) if (this.asked && this.asked.has(i)) this.sendWear(i); return; }
    if (op === 'ups') { if (!F.includes('upgrades') || slot !== -1 || a[0] !== 'tank' || a.length < 2 || a.length > 16 || !a.slice(1).every((x) => /^[a-z][a-z0-9]{0,15}-[1-9]$/.test(x))) { this.stats.bad++; return; } this.tree = Object.fromEntries(a.slice(1).map((x) => [x.split('-')[0], +x.split('-')[1]])); return; }
    if (op === 'events') { if (!F.includes('credits')) { this.stats.bad++; return; } for (const x of a) for (const w2 of x.split('-')) if (!this.events.includes(w2)) this.events.push(w2); return; }
    const c = this.env.ctl(slot);
    if (!c) return;
    if (op === 'ev') { if (!F.includes('credits') || c.bot || !this.events.includes(a[0]) || (a[1] !== undefined && !(+a[1] >= 1 && +a[1] <= 20)) || (/^(kill|killbot|gunkill)$/.test(a[0]) ? a.length !== 4 || a.slice(2).some((x) => !/^[a-z][a-z0-9]{0,15}$/.test(x)) || !['rifleman', 'sniper', 'support', 'crew'].includes(a[3]) : a.length > 2)) { this.stats.bad++; return; } this.evs.push({ slot, name: a[0], how: a[2], cls: a[3], n: +(a[1] || 1), at: this.env.now() }); return; }
    if (op === 'wear') { if (!F.includes('shop') || c.bot || a[0] !== (c.team === 2 ? 't' : 'ct')) { this.stats.bad++; return; } (this.asked = this.asked || new Set()).add(slot); if (!this.noWear) this.sendWear(slot); return; }
    if (op === 'up') { if (!F.includes('upgrades') || !this.tree || c.bot || a[0] !== 'tank' || !/^[1-9]\d{0,4}$/.test(a[1] || '')) { this.stats.bad++; return; } this.upAsked.push(slot); this.upNo[slot] = a[1]; if (!this.noUps) this.sendUps(slot); return; }
    if (op === 'refused') { this.refused.push([slot, ...a]); return; }
    if (op === 'skin') { if (this.skins) this.askSkin(c, a[0] || ''); else this.stats.bad++; return; }
    this.stats.bad++;                               // join, earn, buy, crate, shop ...: this map has no economy
  }
  leave(slot) { this.gate.delete(slot); if (this.asked) this.asked.delete(slot); }
  death(slot) { this.g(slot).dead = true; }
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
  // opts.guns "0" | "1": the line g1, own guns or CS2's (contract section 21); left out = a plugin that does not say it
  sendGuns(v) { this.send('g1.' + v); }
  sendOn() { this.send('on.1.1x1x0.' + (this.skins ? 1 : 0) + (this.features === null ? '' : '.' + this.features), 'cf_srv_on'); if (this.guns !== undefined) this.sendGuns(this.guns); if (this.features === null || this.features.includes('economy')) for (const l of ['l1.support-4', 'c1.rifle-10', 's1.1.12.rifle.0.sync', 'k1.1.1.0', 'b1.1.rifle.0.10', 'z9.new']) this.send(l); }
  sendWear(slot) {
    const c = this.env.ctl(slot); if (!c || c.bot) return; const side = c.team === 2 ? 't' : 'ct', w = (this.wear[slot] || {})[side] || {};
    for (const k of this.items.keys()) { const l = k === 'skin' ? Object.entries(w).map(([key, id]) => key + '-' + id) : k === 'vehicle' && (this.paint[slot] || {})[side] ? ['tank-' + this.paint[slot][side]] : []; this.send('w1.' + slot + '.' + side + '.' + k + '.' + (l.length ? l.join('.') : '0')); }
  }
  sendUps(slot) { const l = Object.entries(this.ups[slot] || {}).map(([w, n]) => w + '-' + n); this.send('u1.' + slot + '.tank.' + (this.upNo[slot] ? this.upNo[slot] + '.' : '') + (l.length ? l.join('.') : '0')); }
  send(payload, input) {
    if (this.mute) return;
    this.seq = this.seq % 999999 + 1;
    const name = 'cf_mail.' + this.seq + '.' + payload, M = this.mailMode, blind = M === 'blind';
    let e;
    if (M === 'rename' || M === 'none' || blind) { if (!this.mailbox) this.mailbox = this.env.makeEnt('cf_mail.0', blind); this.mailbox.name = name; e = this.mailbox; }
    else { e = this.env.makeEnt(name); e.dieAt = this.env.now() + 0.5; this.mailLive.push(e); }   // removed 0.5 s later, as the plugin does
    this.stats.sent++;
    // 'none' / 'spawnnone' / 'blind': CS2 might not pass the activator / caller through to the script
    const noEnt = blind || M === 'spawnnone' || (M === 'none' && this.stats.sent > 1);
    this.env.input(input || 'cf_srv', noEnt ? {} : { activator: e, caller: e });
  }
}
