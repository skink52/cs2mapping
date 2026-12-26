// A stand-in for the server plugin WarfareMode (docs/SERVER_SHOP.md) inside test/mock.mjs: it reads
// the script's `echo tw_evt ...` lines and answers with the inputs tw_srv_on / tw_srv, the payload in the name of an info_target passed as
// the activator and caller, as the real plugin does. Only what the profile "trench" uses: skins, shop, credits (no round economy).
// It is written from the protocol, not from the plugin's code. This tests the SCRIPT's half; it proves nothing about CS2.
//
// opts: features (the 5th field of `on`; '' = an old plugin, which sends no such field and calls every new op a bad line), ownAll (every human owns
// and wears one item for every role), mailMode (below).
// After a hot reload it does what the real one does on a map without round points: it says nothing until the script pings, then `on`.
// The plugin has the only list of uniforms: it announces every one (`i1`) after the script's first `items` line since its hello, and sells and names
// (`w1`) only those the script answered with. The script keeps none.
// env: { now(), ctl(slot), input(name, data), makeEnt(name, hidden), tick() }
// the uniforms of this map: id -> { side, keys ([] = all), path (the model without models/ and .vmdl), own (the map's own model: its line ends in
// .map) }. The real plugin (1.8.1) announces only what lies under models/player/ (Protocol.ItemModelRx): the maps' own are in models/player/tw/
const map = (side, slug) => ({ side, keys: ['infantry', 'mortar'], own: true, path: 'player/tw/' + slug + '/' + slug });
export const CATALOG = { ukgasmask: map('ct', 'bf1_uk_gasmask'), ukindianmedic: map('ct', 'bf1_uk_medic'), ukflyingcoat: map('ct', 'bf1_uk_pilot'),
  gerstoss: map('t', 'bf1gw_stoss'), gerstossmask: map('t', 'bf1gw_stoss_mask'), gerpioneer: map('t', 'bf1gw_pioneer'), gergreatcoat: map('t', 'bf1gw_greatcoat'),
  gernco: map('t', 'bf1gw_nco'), gerofficer: map('t', 'bf1gw_officer') };
export const modelOf = (it) => 'models/' + it.path + '.vmdl';
export class MockPlugin {
  constructor(env, opts = {}) {
    this.env = env;
    this.features = opts.features === undefined ? 'skins-shop-credits' : opts.features;
    this.ownAll = !!opts.ownAll;
    // 'spawn' | 'rename' (one mailbox, renamed) | 'none' (renamed, and the input brings no entity) | 'spawnnone' (spawned, the input brings none)
    // | 'blind' (no entity, and the script can't find the mailbox either: it must stay local, say nomail and not loop)
    this.mailMode = opts.mailMode || 'spawn';
    this.mute = false;                              // it stopped answering (unloaded, crashed)
    this.seq = 0; this.mailLive = []; this.mailbox = null; this.queue = [];
    this.keys = ['infantry', 'mortar', 'air'];
    this.catalog = new Map(Object.entries(CATALOG));
    this.said = [];                                 // every line of the script: { t, w: words after tw_evt }
    this.stats = { lines: 0, bad: 0, sent: 0, pings: 0, nomail: 0, w1: 0, ops: {} };
    this.precached = new Set();                     // the models of its own pack (player/), which it loads itself
    this.refused = new Map();                       // what the script refused: for as long as this copy runs on this map
    this.wears = new Map();                         // player -> Map(side:key -> id)
    this.loading = new Set();                       // players whose account has not come yet
    this.rounds = [];
    this.forget();
  }
  // what it knows of the running script (a new hello or a reload clears it)
  forget() { this.shopHello = false; this.names = null; this.listed = null; if (!this.events) this.events = []; for (let s = 0; s < 64; s++) { const c = this.env.ctl(s); if (c) c.wearSide = ''; } }
  has(feature) { return this.features.split('-').includes(feature); }
  idOf(c) { return c.sid; }

  // ---------------------------------------------------------------- map -> plugin
  // a console line of the script; handled at the next frame, as CS2's command buffer would
  line(text) {
    const w = text.split(' ');
    if (w[0] !== 'echo' || w[1] !== 'tw_evt') return false;
    this.said.push({ t: this.env.now(), w: w.slice(2) });
    if (!this.mute) this.queue.push(w.slice(2));
    return true;
  }
  // once per mock tick, before the script's think
  tick() {
    const now = this.env.now();
    this.mailLive = this.mailLive.filter((e) => { if (now >= e.dieAt) { e.valid = false; return false; } return true; });
    const q = this.queue; this.queue = [];
    for (const w of q) if (!this.mute) this.apply(w);
  }
  apply(w) {
    const slot = +w[0], op = w[1], a = w.slice(2), bad = () => { this.stats.bad++; this.badLine = w.join(' '); (this.bads = this.bads || []).push(this.env.now().toFixed(2) + ' ' + w.join(' ')); };
    this.stats.lines++; this.stats.ops[op] = (this.stats.ops[op] || 0) + 1;
    if (!Number.isInteger(slot) || slot < -1 || slot > 63) return bad();
    if (op === 'hello') { if (a.length !== 8 || a[0] !== '1') return bad(); this.forget(); this.shopHello = a[7] === '1'; this.sendOn(); return; }
    if (op === 'ping') { this.stats.pings++; if (!this.mapOn) this.sendOn(); this.send('p1.' + this.stats.sent); return; }
    if (op === 'nomail') { this.stats.nomail++; if (this.mailMode === 'spawnnone') { this.mailMode = 'spawn'; this.sendOn(); } return; }
    if (op === 'round') { if (slot !== -1 || !(+a[0] > 0)) return bad(); this.rounds.push(+a[0]); return; }
    if (!this.features) return bad();
    if (['items', 'wear', 'refused'].includes(op) && this.has('shop')) this.shopHello = true;          // a shop line proves that the script speaks them
    if (op === 'items') {
      if (slot !== -1 || !this.has('shop') || a[0] !== 'skin' || a.length < 2 || a.length > 3 || a.slice(1).some((x) => x.split('-').length > 9)) return bad();
      const first = !this.listed; if (first) this.listed = new Set();
      for (const x of a.slice(1)) for (const id of x.split('-')) if (id !== '0') { if (!/^[a-z][a-z0-9]{2,15}$/.test(id)) return bad(); this.listed.add(id); }
      if (first) for (const id of this.catalog.keys()) this.announce(id);
      for (let s = 0; s < 64; s++) { const c = this.env.ctl(s); if (c && c.wearSide) this.sendWear(c); }
      return;
    }
    if (op === 'events') {
      const L = a.flatMap((x) => x.split('-'));
      if (slot !== -1 || !this.has('credits') || !a.length || a.length > 2 || a.some((x) => x.split('-').length > 9) || L.some((x) => x !== '0' && !/^[a-z][a-z0-9]{0,15}$/.test(x))) return bad();
      if (!this.names) this.names = new Set(); for (const x of L) if (x !== '0') this.names.add(x);
      return;
    }
    const c = this.env.ctl(slot); if (!c) return;
    if (c.bot) return bad();
    if (op === 'ev') {
      if (this.has('credits') && !this.names) { this.stats.unasked = (this.stats.unasked || 0) + 1; return; }      // a new copy that has not heard the list yet: not paid
      if (!this.has('credits') || !this.names.has(a[0]) || !(a[0].startsWith('kill') ? a.length === 4 && a[1] === '1' && a.slice(2).every((x) => /^[a-z][a-z0-9]{0,15}$/.test(x)) : a.length === 1)) return bad();
      this.events.push({ t: this.env.now(), slot, id: this.idOf(c), name: a[0], how: a[2], cls: a[3] }); return;
    }
    if (!this.has('shop') || !this.shopHello) return bad();
    if (op === 'wear') { if (a.length !== 1 || (a[0] !== 't' && a[0] !== 'ct')) return bad(); c.wearSide = a[0]; this.sendWear(c); return; }
    if (op === 'refused') { if (a.length !== 4 || a[0] !== 'skin' || !/^[1-4]$/.test(a[3])) return bad(); this.refused.set(a[2], a.join(' ')); return; }
    bad();
  }

  // ---------------------------------------------------------------- what a player owns and wears
  wearOf(c) {
    const id = this.idOf(c); let W = this.wears.get(id);
    if (!W) { this.wears.set(id, W = new Map()); if (this.ownAll && !c.bot) for (const [item, it] of this.catalog) for (const k of it.keys.length ? it.keys : this.keys) W.set(it.side + ':' + k, item); }
    return W;
  }
  // i1: on the first `items`, or later (its catalog was read again)
  announce(id, it = this.catalog.get(id)) {
    this.catalog.set(id, it); if (!it.own && it.path.startsWith('player/')) this.precached.add(modelOf(it));
    this.send('i1.' + id + '.skin.' + it.side + '.' + (it.keys.length ? it.keys.join('-') : 'all') + '.' + it.path + (it.own ? '.map' : ''));
  }
  // everything he wears on his side that the script listed and has not refused
  sendWear(c) {
    if (!this.has('shop') || !this.shopHello || !this.listed || !c.wearSide || c.gone || this.loading.has(this.idOf(c))) return;
    const l = [...this.wearOf(c)].filter(([k, id]) => k.startsWith(c.wearSide + ':') && this.listed.has(id) && !this.refused.has(id)).map(([k, id]) => k.split(':')[1] + '-' + id).sort();
    this.stats.w1++; this.send('w1.' + c.slot + '.' + c.wearSide + '.skin.' + (l.length ? l.join('.') : '0'));
  }
  // tests: he buys an item (worn for every role it fits, or for `keys`) / puts everything off / his account has come
  give(c, item, keys) { const it = this.catalog.get(item), W = this.wearOf(c); for (const k of keys || (it.keys.length ? it.keys : this.keys)) W.set(it.side + ':' + k, item); this.sendWear(c); }
  clear(c) { this.wearOf(c).clear(); this.sendWear(c); }
  loaded(c) { this.loading.delete(this.idOf(c)); this.sendWear(c); }

  // ---------------------------------------------------------------- plugin -> map
  sendOn() { this.mapOn = !this.mute; this.send('on.1.1x1x0.' + (this.has('skins') ? 1 : 0) + (this.features ? '.' + this.features : ''), 'tw_srv_on'); }
  // a hot reload: a new copy that has heard nothing yet, starts its numbers again and waits for a ping
  reload(features) { if (features !== undefined) this.features = features; this.mute = false; this.queue = []; this.seq = 0; this.refused.clear(); this.forget(); this.mapOn = false; }
  send(payload, input) {
    if (this.mute) return;
    this.seq = this.seq % 999999 + 1;
    const name = 'tw_mail.' + this.seq + '.' + payload, M = this.mailMode, blind = M === 'blind';
    if (name.length > 255) throw new Error('mailbox name over 255 characters: ' + name);
    let e;
    if (M === 'spawn' || M === 'spawnnone') { e = this.env.makeEnt(name, false); e.dieAt = this.env.now() + 0.5; this.mailLive.push(e); }   // removed 0.5 s later, as the plugin does
    else { if (!this.mailbox) this.mailbox = this.env.makeEnt('tw_mail.0', blind); this.mailbox.name = name; e = this.mailbox; }
    this.stats.sent++;
    this.env.input(input || 'tw_srv', M === 'spawn' || M === 'rename' ? { activator: e, caller: e } : {});
  }
}
