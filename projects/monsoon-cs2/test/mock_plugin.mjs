// A stand-in for the server plugin WarfareMode 1.3.0 (create/serverplugins/WarfareMode) inside test/mock.mjs: it reads the script's
// `echo mv_evt ...` lines and answers with RunScriptInput mv_srv_on / mv_srv, the payload in the name of an info_target passed as the
// activator and caller, as the real plugin does. Its rules are a JS copy of the plugin's (WarfareMode.cs, Core/Economy.cs, SkinGate.cs,
// WearSession.cs): WarfareMode/tests/joined/twin.mjs sends both the same lines and compares every answer. This tests the SCRIPT's half of the
// bridge; it proves nothing about CS2.
//
// The shop half (docs/CONTRACT.md sections 4 and 5): `items` / `wear` / `refused` / `shop` in, a 5th field of `on`, `i1` and `w1` out.
// opts.ownAll: every human owns and wears one item for every class (a full-server run).
// The credits half (section 13): `events` / `ev` in, no answer. It keeps what was reported (this.events), it pays nothing: the plugin's own
// table and limits have their own tests. An `ev` before `events`, from a bot, with a bad count or without the feature is a bad line.
//
// The amounts and prices are the plugin's (RATES, COSTS below, unless rules.rates / rules.costs say otherwise) for a map that sends base 0
// and hello cap 0; the catalog's own map models are announced with `i1` ... `.map`.
// Single grenades (smoke, fire, frag): it sells them, from a `buy` line or from chat (chat()),
// and hands them out itself (env.give, else pawn.GiveNamedItem; the pawn's weapons are read from pawn.weapons: { n, clip, reserve }). rules.nades:
// false = its profile lacks that feature, else { perLife, minute, held, wait } over NADES. Without the economy it earns the points from `ev`.
// opts.version, older plugins: "1.2" = WarfareMode 1.2.0 (the frag pouch `grenades` for 6, no single ones), "old" = MonsoonMode (no feature list, no shop, no credits: a new op is a bad line) and "1.1" = WarfareMode
// 1.1 (shop and credits, no .map items). Neither has an amount or a price of its own: base 0 pays nothing, c1 names only what its config sets.
//
// env: { now(), ctl(slot), input(name, data), makeEnt(name), setModel(pawn, model), log(text) }
export const RATES = { kill: 2, assist: 1, capture: 4, defend: 2, heli: 6, gun: 2, fo: 1, repair: 1, resupply: 1, bounty: 1, field: 0, tank: 4, tankassist: 1, airassist: 1, raid: 1, roundwon: 0 }, COSTS = { rifle: 15, pilot: 18, awp: 21 };
const COSTS12 = { rifle: 10, pilot: 12, awp: 14, grenades: 6 };      // WarfareMode 1.2.0: its own prices, and a cap of 30
export const NADES = { costs: { smoke: 5, fire: 8, frag: 6 }, perLife: 2, minute: { smoke: 3, fire: 3, frag: 0 }, held: { smoke: 3, fire: 3, frag: 0 }, wait: 0.5 };
const NADE_CLS = { smoke: ['weapon_smokegrenade', 'weapon_smokegrenade'], fire: ['weapon_molotov', 'weapon_incgrenade'], frag: ['weapon_hegrenade', 'weapon_hegrenade'] }, KNIFE = /knife|bayonet/;      // T, CT
export class MockPlugin {
  constructor(env, opts = {}) {
    this.env = env;
    this.rules = { cap: 0, carry: 0, keep: 0, rates: {}, costs: {}, life: [], grantOn: {}, crateCooldown: 45, cratesAlive: 1, buysPer10s: 10, ...(opts.rules || {}) };
    this.map = { cap: opts.version ? 30 : 45, carry: 6, keep: 900 };            // the built-in numbers (an older map's hello sets its own)
    this.limits = opts.limits || {};
    this.guns = opts.guns;                          // (CONTRACT section 21) undefined: no g1 line (no WarWeapons); '0' CS2's own guns, '1' the map's
    this.skins = opts.skins !== false;
    this.grace = 0.2;
    // 'spawn' | 'rename' | 'none' (rename, no entity after the first: the script uses the last one / looks it up)
    // | 'spawnnone' (spawn, never an entity in the input: the script looks the newest unread one up; the old ones live 0.5 s)
    // | 'blind' (never an entity, and the mailboxes cannot be found: the script must stay local, say nomail, and not loop)
    this.firstMode = opts.mailMode || 'spawn'; this.mail0();
    this.seq = 0; this.mailLive = [];
    this.mute = false;                              // a plugin that stopped answering (unloaded, crashed)
    this.queue = [];
    this.byId = new Map(); this.slotId = new Map(); this.round = -1;
    this.crates = new Map(); this.crateAt = new Map(); this.ops = new Map();
    this.gate = new Map();                          // slot -> { dead, spawnAt, wanted, team, pawn, flushAt: when it looks again for a held model, a time per spawn }
    this.stats = { lines: 0, bad: 0, sent: 0, pings: 0, nomail: 0, earned: 0, capped: 0, spent: 0, botBuys: 0, denied: 0, restored: 0, skinSet: 0, skinHeld: 0, skinOnDead: 0, ops: {} };
    this.mailbox = null;
    this.legacy = opts.version === 'old'; this.v13 = !opts.version; this.v12 = this.v13 || opts.version === '1.2'; this.version = this.legacy ? '1x0x0' : this.v13 ? '1x12x0' : this.v12 ? '1x2x0' : '1x1x0'; this.features = this.legacy ? '' : 'economy-skins-shop-credits'; this.ownAll = !!opts.ownAll;
    const inf = ['rifleman', 'support', 'medic'], crew = [...inf, 'artillery'];
    // the shop catalog for this map: id -> { kind, side, keys ([] = all), path (a pack item: the model path without models/ and .vmdl) }
    this.catalog = new Map(Object.entries({
      usmcerdla: { kind: 'skin', side: 'ct', keys: crew }, usmcerdlb: { kind: 'skin', side: 'ct', keys: [...crew, 'sniper'] },
      pavnsmock: { kind: 'skin', side: 't', keys: crew }, pavntunic: { kind: 'skin', side: 't', keys: inf },
      vcblacka: { kind: 'skin', side: 't', keys: [...crew, 'sniper'] }, vcblackb: { kind: 'skin', side: 't', keys: [...crew, 'sniper'] },
      // the 12 looks loaded on 22 Dec 2026 (listed by the script only when a cache prop holds the model)
      usboonie: { kind: 'skin', side: 'ct', keys: ['sniper', 'rifleman'] }, uspeace: { kind: 'skin', side: 'ct', keys: inf }, usgunner: { kind: 'skin', side: 'ct', keys: ['support'] },
      usgunbunny: { kind: 'skin', side: 'ct', keys: ['artillery'] }, usmcace: { kind: 'skin', side: 'ct', keys: inf }, usvisorup: { kind: 'skin', side: 'ct', keys: ['pilot'] },
      pavnpith: { kind: 'skin', side: 't', keys: crew }, pavnleaf: { kind: 'skin', side: 't', keys: ['sniper'] }, pavnrpg: { kind: 'skin', side: 't', keys: ['rifleman', 'support'] },
      pavnwing: { kind: 'skin', side: 't', keys: ['pilot'] }, vcnonla: { kind: 'skin', side: 't', keys: inf }, vcsapper: { kind: 'skin', side: 't', keys: inf },
      // the 8 looks of mv-2.11
      usflame: { kind: 'skin', side: 'ct', keys: ['rifleman', 'support'] }, uslrrp: { kind: 'skin', side: 'ct', keys: ['sniper', 'rifleman'] }, usberet: { kind: 'skin', side: 'ct', keys: ['rifleman', 'support'] },
      usvet: { kind: 'skin', side: 'ct', keys: ['support', 'rifleman'] }, uscobra: { kind: 'skin', side: 'ct', keys: ['pilot'] }, pavnpilot: { kind: 'skin', side: 't', keys: ['pilot'] },
      vcmudsapper: { kind: 'skin', side: 't', keys: ['rifleman', 'support'] }, vcwoman: { kind: 'skin', side: 't', keys: ['sniper', 'rifleman'] } }));
    // where the map's own looks are (Source: map): the first six in every build, the rest once its cache props hold them
    const OWN = { usmcerdla: 'ms_usmc_1', usmcerdlb: 'ms_usmc_2', pavnsmock: 'ms_pavn_sf', pavntunic: 'ms_pavn_officer', vcblacka: 'ms_vc_1', vcblackb: 'ms_vc_5' };
    for (const [id, it] of this.catalog) { const m = OWN[id] || 'ms_' + id; it.map = 'player/gmod/' + m + '/' + m; }
    this.keys = ['rifleman', 'support', 'sniper', 'artillery', 'pilot', 'medic'];
    this.mapOn = false; this.onAt = env.now() + 5; this.onSent = -99;       // did this copy say "on" yet, when it will by itself (loaded with the map: 5 s later, if no hello came), when it last did
    this.shopHello = false; this.listed = new Map(); this.refused = new Map(); this.told = new Set(); this.wears = new Map(); this.loading = new Set(); this.opened = [];
    this.asked = new Map(); this.told1 = new Map(); this.packs = true;      // slot -> { id, side } of his last `wear`; the last w1 of a slot and kind; are the pack models loaded
    this.said = [];                                 // every line of the script, for the tests
    this.badLines = [];                             // the ones this plugin could not read
    this.precached = new Set();
    const N = this.rules.nades || {}; this.nades = { perLife: N.perLife === undefined ? NADES.perLife : N.perLife, wait: N.wait === undefined ? NADES.wait : N.wait, minute: { ...NADES.minute, ...N.minute }, held: { ...NADES.held, ...N.held } };
    this.nadeSold = new Map(); this.nadeSpawn = new Map(); this.nadeNo = {};      // "<team> <kind>" -> times of the last minute; slot -> his spawn; refusals by reason
    this.names = null; this.events = [];            // the event names this script listed since its last hello; { t, slot, id, name, n }
    this.log = []; this.flips = []; this.mode = ''; // every line with the script's state when it was sent, and when that state changed
    this.tickLines = 0; this.lineTick = -1; this.maxTickLines = 0;
  }
  get cap() { return this.rules.cap > 0 ? this.rules.cap : this.map.cap; }
  get carry() { return this.rules.carry > 0 ? this.rules.carry : this.map.carry; }
  get keep() { return this.rules.keep > 0 ? this.rules.keep : this.map.keep; }
  // a console line from the script (Console.ServerCommand); handled at the next frame, as CS2's command buffer would
  line(text) {
    const w = String(text).trim().split(/\s+/);
    if (w[0] !== 'echo' || w[1] !== 'mv_evt') return false;
    this.queue.push(w.slice(2)); this.said.push(w.slice(2).join(' '));
    const now = this.env.now(); this.look(); this.log.push({ t: now, mode: this.mode, w: w.slice(2) });
    // counted per tick of the script (srv.tick): lines asked for by an input and those of its own think are two ticks of the script in one frame
    const tk = this.env.tick ? this.env.tick() : now; if (tk !== this.lineTick) { this.lineTick = tk; this.tickLines = 0; }
    this.maxTickLines = Math.max(this.maxTickLines, ++this.tickLines);
    return true;
  }
  // the script's state: round over, credits on, economy on (env.state: mock.mjs); flips = when it changed
  look() { const s = this.env.state ? this.env.state() : ''; if (s !== this.mode) { this.mode = s; this.flips.push(this.env.now()); } }
  // once per mock tick, before the script's think
  tick() {
    this.look();
    const now = this.env.now();
    this.mailLive = this.mailLive.filter((e) => { if (now >= e.dieAt) { e.valid = false; return false; } return true; });
    if (!this.mute && this.onAt > 0 && now >= this.onAt) { if (this.eco()) this.sendOn('mapstart'); else this.onAt = -1; }
    for (const [slot, g] of this.gate) { this.teamOf(slot, g); const due = g.flushAt.filter((t) => now >= t); if (due.length) { g.flushAt = g.flushAt.filter((t) => now < t); if (!this.mute) this.flushSkin(slot); } }
    const q = this.queue; this.queue = [];
    for (const w of q) { if (this.mute) continue; const b = this.stats.bad; this.apply(w); if (this.stats.bad > b && this.badLines.length < 20) this.badLines.push(now.toFixed(1) + ': ' + w.join(' ')); }
  }
  mail0() { this.mailMode = this.firstMode; this.mailStep = this.mailMode.startsWith('spawn') ? 0 : 2; }      // spawn, setname, rename: a step per `nomail`
  acc(slot) { const id = this.slotId.get(slot); return id === undefined ? null : this.byId.get(id) || null; }
  idOf(c) { return c.sid || ('p' + c.slot); }
  // ---------------------------------------------------------------- map -> plugin
  apply(w) {
    this.stats.lines++;
    const slot = +w[0], op = String(w[1] || '').toLowerCase(), a = w.slice(2, 2 + (this.legacy ? 8 : 16)), n = (i, d) => (Number.isFinite(+a[i]) && a[i] !== undefined ? +a[i] : d);
    this.stats.ops[op] = (this.stats.ops[op] || 0) + 1;
    if (!Number.isInteger(slot) || slot < -1 || slot > 63 || (slot < 0) !== ['hello', 'sync', 'round', 'ping', 'nomail', 'items', 'events'].includes(op)) { this.stats.bad++; return; }
    if (op === 'hello') { this.shopHello = !this.legacy && a[7] === '1' && this.has('shop'); this.forgetShop(); this.ownPrices = this.v12 && !(n(2, 0) > 0);
      [['cap', this.v13 ? 45 : 30], ['carry', 6], ['keep', 900]].forEach(([k, d], i) => { if (n(2 + i, 0) > 0) this.map[k] = n(2 + i); else if (this.v12) this.map[k] = d; });
      // (S3) the map's life / grant rules (Economy.MapRules), used while this stand-in's own rules are empty
      if (a.length > 5) { this.map.life = a[5] && a[5] !== '0' ? a[5].split('-').filter(Boolean) : []; this.map.grantOn = {}; for (const pr of (a[6] && a[6] !== '0' ? a[6].split('.') : [])) { const kv = pr.split('-'); if (kv.length === 2 && kv[0] && kv[1]) this.map.grantOn[kv[0]] = kv[1]; } }
      if (this.eco() || a[7] === '1') this.sendOn('hello'); return; }                         // (nothing to say to a map that knows neither)
    if (op === 'sync') { this.sendAll('sync'); for (const s of this.asked.keys()) this.sendWear(s, '', true); return; }
    if (op === 'ping') { this.stats.pings++; if (!this.mapOn && !this.eco()) this.sendOn('ping'); this.send('p1.' + this.stats.sent); return; }
    if (op === 'nomail') { this.stats.nomail++; if (this.mailStep < 2) { this.mailStep++; this.mailMode = { spawn: 'rename', spawnnone: 'none' }[this.mailMode] || this.mailMode; this.sendOn('nomail'); } return; }
    if (op === 'round') { if (this.eco() && n(0, 0) !== this.round) { this.round = n(0, 0); for (const acc of this.byId.values()) this.roundOver(acc); this.crates.clear(); this.crateAt.clear(); for (const s of this.slotId.keys()) this.state(s, 0, 'round'); }
      else if (!this.eco() && this.sellsNades() && n(0, 0) !== this.round) { this.round = n(0, 0); for (const acc of this.byId.values()) this.roundOver(acc); } return; }
    if (op === 'items' && !this.legacy && slot === -1) { this.takeItems(a); return; }
    if (op === 'events' && !this.legacy) { this.takeEvents(slot, a); return; }
    const c = this.env.ctl(slot);
    if (!c) return;
    if (op === 'ev' && !this.legacy) { if (this.sellsNades() && !this.eco()) this.earnByEvent(c, a); this.takeEvent(c, a); return; }
    if (!this.legacy && ['wear', 'refused', 'shop'].includes(op)) { this.shopOp(c, op, a); return; }
    if (op === 'skin') { if (this.skins) this.askSkin(c, a[0] || ''); return; }
    if (c.bot && op === 'buy') this.stats.botBuys++;
    if (c.bot || !this.eco()) return;
    const id = this.idOf(c);
    if (this.slotId.get(slot) !== id) this.join(slot, id);
    const now = this.env.now();
    if (op === 'join') this.state(slot, 0, 'join');
    else if (op === 'earn') {
      const acc = this.acc(slot), why = this.word(a[0]);
      const rate = this.rules.rates[why] !== undefined ? this.rules.rates[why] : n(1, 0) > 0 || !this.v12 ? n(1, 0) : RATES[why] || 0;
      const m = n(2, 100) >= 50 && n(2, 100) <= 300 ? n(2, 100) : 100;
      // (S2) Economy.Earn: the multiplier's remainder is kept in hundredths (Account.Frac)
      const sum = Math.max(0, rate) * m + (acc.frac || 0); acc.frac = rate > 0 ? sum % 100 : (acc.frac || 0);
      const before = acc.points; acc.points = Math.min(this.cap, acc.points + (rate > 0 ? Math.floor(sum / 100) : 0));
      acc.made += rate > 0 ? Math.floor(sum / 100) : 0;
      const gain = acc.points - before; this.stats.earned += gain; if (rate > 0) this.stats.capped += Math.floor(sum / 100) - gain;
      const g = this.grantOn()[why]; if (g && !(this.v13 && NADE_CLS[g])) acc.unlocks.add(g);
      this.state(slot, gain, why);
    } else if (op === 'buy' && this.v13 && NADE_CLS[this.word(a[0])]) {
      const id = this.word(a[0]); this.send('b1.' + slot + '.' + id + '.' + this.sellNade(c, id) + '.' + this.nadeCost(id)); this.state(slot, 0, 'buy');
    } else if (op === 'buy') {
      const COSTS = this.table(), acc = this.acc(slot), uid = this.word(a[0]), cost = this.rules.costs[uid] !== undefined ? this.rules.costs[uid] : n(1, -1) > 0 || !this.v12 || (n(1, -1) === 0 && !this.ownPrices) ? n(1, -1) : COSTS[uid] === undefined ? -1 : COSTS[uid];
      let code = 0;
      if (uid === '0') code = 2;
      else if (acc.unlocks.has(uid)) code = 3;
      else if (!this.rateOk(slot, now)) code = 6;
      else if (cost < 0) code = 4;
      else if (acc.points < cost) code = 1;
      else { acc.points -= cost; acc.unlocks.add(uid); acc.got.push(uid); this.stats.spent += cost; }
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
  // ---------------------------------------------------------------- single grenades (Core/Grenades.cs, WarfareMode.Grenades.cs)
  sellsNades() { return this.v13 && this.rules.nades !== false; }
  // the upgrades with a price of their own; 1.2.0 still had the pack, 1.3.0 has the grenades (when its profile sells them)
  table() { if (!this.v13) return COSTS12; return this.sellsNades() && this.nades.perLife > 0 ? { ...COSTS, ...NADES.costs } : COSTS; }
  nadeCost(kind) { return !this.sellsNades() || !(this.nades.perLife > 0) ? -1 : this.rules.costs[kind] !== undefined ? this.rules.costs[kind] : NADES.costs[kind]; }
  holds(pawn, kind) { return (pawn.weapons || []).some((w) => NADE_CLS[kind].includes(w.n)); }
  // the code for b1: the refusals in the plugin's order. nadeNo counts them by reason
  sellNade(c, kind) {
    const no = (why, code) => { this.nadeNo[why] = (this.nadeNo[why] || 0) + 1; this.stats.denied++; return code; }, now = this.env.now(), N = this.nades, acc = this.acc(c.slot), cost = this.nadeCost(kind), W = (c.pawn && c.pawn.weapons) || [];
    if (cost < 0) return no('closed', 4);
    if (c.bot || (c.team !== 2 && c.team !== 3) || !acc) return no('nobody', 5);
    if (!this.rateOk(c.slot, now)) return no('slow', 6);
    if (!c.pawn || c.spec || c.pawn.hp <= 0) return no('dead', 8);
    if (now - (this.nadeSpawn.has(c.slot) ? this.nadeSpawn.get(c.slot) : -1e9) < N.wait) return no('early', 8);
    if (this.holds(c.pawn, kind)) return no('holds', 3);
    if (acc.nades.has(kind)) return no('bought', 3);
    if (acc.nades.size >= N.perLife) return no('life', 8);
    if (W.every((w) => KNIFE.test(w.n) || w.n === 'weapon_healthshot' || w.n === 'weapon_c4') || (!W.some((w) => KNIFE.test(w.n)) && !W.some((w) => w.clip > 0 || w.reserve > 0))) return no('unarmed', 8);
    const k = c.team + ' ' + kind, L = (this.nadeSold.get(k) || []).filter((t) => now - t < 60); this.nadeSold.set(k, L);
    if (N.minute[kind] > 0 && L.length >= N.minute[kind]) return no('minute', 7);
    if (N.held[kind] > 0) { let n = 0; for (let s = 0; s < 64; s++) { const o = this.env.ctl(s); if (o && !o.gone && !o.spec && o.team === c.team && o.pawn && o.pawn.hp > 0 && this.holds(o.pawn, kind)) n++; } if (n >= N.held[kind]) return no('side', 7); }
    if (acc.points < cost) return no('points', 1);
    const cls = NADE_CLS[kind][c.team - 2]; if (this.env.give) this.env.give(c.pawn, cls); else c.pawn.GiveNamedItem(cls);
    if (!this.holds(c.pawn, kind)) return no('lost', 6);
    L.push(now); acc.points -= cost; acc.nades.add(kind); acc.got.push(kind); this.stats.spent += cost;
    this.nadesSold = (this.nadesSold || 0) + 1; return 0;
  }
  // his chat command (!smoke, !fire, !frag; "" = !nades): on any map, no b1. The code; -1 = the list, or none are sold here
  chat(slot, kind) {
    const c = this.env.ctl(slot); if (this.mute || !c || c.bot || !this.sellsNades() || (!this.eco() && !this.mapOn)) return -1;
    if (this.slotId.get(slot) !== this.idOf(c)) this.join(slot, this.idOf(c));
    if (!kind) { this.rateOk(slot, this.env.now()); return -1; }
    const code = this.sellNade(c, kind); if (code === 0 && this.mapOn && this.eco()) this.state(slot, 0, 'buy'); return code;
  }
  earnByEvent(c, a) {
    if (c.bot || c.spec || (c.team !== 2 && c.team !== 3) || !/^[a-z][a-z0-9]{0,15}$/.test(a[0] || '') || (a.length > 1 && !(/^\d+$/.test(a[1]) && +a[1] >= 1 && +a[1] <= 20))) return;
    if (this.slotId.get(c.slot) !== this.idOf(c)) this.join(c.slot, this.idOf(c));
    const why = { killbot: 'kill', aircraft: 'heli', spotter: 'fo' }[a[0]] || a[0], rate = this.rules.rates[why] !== undefined ? this.rules.rates[why] : RATES[why] || 0, acc = this.acc(c.slot);
    acc.points = Math.max(acc.points, Math.min(this.cap, acc.points + Math.max(0, rate) * (a.length > 1 ? +a[1] : 1)));
  }
  lifeOver(slot) { const acc = this.acc(slot), some = !!acc && acc.nades.size > 0; if (some) acc.nades.clear(); return some; }
  // (made, brought, got: for test/sim_balance.mjs only: what he earned this round past the cap, what he carried in, what he bought)
  roundOver(acc) { acc.unlocks.clear(); acc.nades.clear(); acc.points = Math.min(acc.points, this.carry); acc.round = this.round; acc.made = 0; acc.brought = acc.points; acc.got = []; }
  join(slot, id) {
    const now = this.env.now();
    const old = this.slotId.get(slot); if (old !== undefined && old !== id) this.leave(slot);
    for (const [s, v] of this.slotId) if (v === id && s !== slot) this.slotId.delete(s);
    this.slotId.set(slot, id); this.crates.delete(slot); this.crateAt.delete(slot); this.ops.delete(slot);
    let acc = this.byId.get(id);
    if (!acc || (acc.leftAt >= 0 && now - acc.leftAt > this.keep)) { acc = { points: 0, frac: 0, unlocks: new Set(), nades: new Set(), round: this.round, leftAt: -1, made: 0, brought: 0, got: [] }; this.byId.set(id, acc); }
    else if (acc.leftAt >= 0 && (acc.points > 0 || acc.unlocks.size)) this.stats.restored++;
    acc.leftAt = -1; acc.nades.clear();
    if (acc.round !== this.round) this.roundOver(acc);
    return acc;
  }
  leave(slot) { this.nadeSpawn.delete(slot); this.lifeOver(slot); this.gate.delete(slot); this.asked.delete(slot); this.crates.delete(slot); this.ops.delete(slot); const id = this.slotId.get(slot); if (id === undefined) return; this.slotId.delete(slot); const acc = this.byId.get(id); if (acc) acc.leftAt = this.env.now(); for (const [k, x] of this.byId) if (x.leftAt >= 0 && this.env.now() - x.leftAt > this.keep) this.byId.delete(k); }
  // (S3) the server's rules when set, else the map's (hello)
  lifeList() { return this.rules.life.length ? this.rules.life : this.map.life || []; }
  grantOn() { return Object.keys(this.rules.grantOn).length ? this.rules.grantOn : this.map.grantOn || {}; }
  death(slot) { const g = this.g(slot); g.dead = true; const acc = this.acc(slot), nades = this.lifeOver(slot); if (acc && this.mapOn && this.eco() && [nades, ...this.lifeList().map((u) => acc.unlocks.delete(u))].some(Boolean)) this.state(slot, 0, 'death'); }
  spawned(slot) { const g = this.g(slot), c = this.env.ctl(slot); this.teamOf(slot, g); this.fresh(g); g.pawn = c && c.pawn; this.nadeSpawn.set(slot, this.env.now()); if (this.lifeOver(slot) && this.mapOn && this.eco()) this.state(slot, 0, 'spawn'); }
  // ---------------------------------------------------------------- skins (SkinGate.cs; WarfareMode.cs AskSkin, FlushSkin, NewPawnCheck)
  g(slot) { let g = this.gate.get(slot); if (!g) { g = { dead: true, spawnAt: -1e9, wanted: '', team: (this.env.ctl(slot) || {}).team, pawn: null, flushAt: [] }; this.gate.set(slot, g); } return g; }
  fresh(g) { g.dead = false; g.spawnAt = this.env.now(); g.flushAt.push(g.spawnAt + this.grace + 0.02); }      // a new pawn: a held model goes on after the grace
  // he changed sides while dead: a model asked for the old side must not follow him (SkinGate.TeamChanged)
  teamOf(slot, g) { const c = this.env.ctl(slot); if (c && g.team !== c.team) { g.team = c.team; if (g.dead) g.wanted = ''; } }
  // a pawn nobody announced (the slot's entity was used again): held for a grace
  newPawn(g, c) { const old = g.pawn; g.pawn = c.pawn; if (!old || old === c.pawn) return false; this.fresh(g); if (c.pawn.hp <= 0) g.dead = true; return true; }
  askSkin(c, model) {
    if (!/^[A-Za-z0-9_/.-]+\.vmdl$/.test(model) || model.length > 200 || model.includes('..')) { this.stats.bad++; return; }
    if (!this.mayWear(c, model)) return;
    const g = this.g(c.slot), there = c.pawn && !c.spec && !c.gone, alive = there && c.pawn.hp > 0; this.teamOf(c.slot, g);
    if (there) this.newPawn(g, c);
    if (alive && g.dead) this.fresh(g);                                      // SkinGate.Request: counts as a spawn (held one grace)
    if (!alive) g.dead = true;
    g.wanted = model;
    if (!g.dead && this.env.now() - g.spawnAt >= this.grace) this.flushSkin(c.slot);
    else { this.stats.skinHeld++; this.send('m1.' + c.slot + '.0'); }
  }
  // a pack's model only on a man who wears it (WearSession.MayWearModel)
  mayWear(c, model) {
    const L = [...this.catalog].filter(([, it]) => it.path && 'models/' + it.path + '.vmdl' === model).map(([id]) => id), q = this.asked.get(c.slot);
    if (!L.length) return !this.precached.has(model);                // (loaded for an item that has left the catalog: nobody's any more)
    return (!!q && q.id === this.idOf(c) && !this.loading.has(q.id) && this.wornBy(q, 'skin').some((w) => L.includes(w[1])));
  }
  flushSkin(slot) {
    const g = this.gate.get(slot), c = this.env.ctl(slot); if (!g || !c || !c.pawn || c.spec || c.gone || this.newPawn(g, c) || !g.wanted) return;
    if (c.pawn.hp <= 0) { g.dead = true; return; }
    if (g.dead || this.env.now() - g.spawnAt < this.grace) return;
    const m = g.wanted; g.wanted = ''; if (!this.mayWear(c, m)) return;       // his when the script asked; taken or switched off while it was held
    this.env.setModel(c.pawn, m); this.stats.skinSet++;
    this.send('m1.' + slot + '.1');
  }
  // ---------------------------------------------------------------- events for credits (WarfareMode)
  credOn() { return this.features.split('-').includes('credits'); }
  takeEvents(slot, a) {
    const L = a.flatMap((w) => w.split('-'));
    if (slot !== -1 || !this.credOn() || !a.length || a.length > 2 || a.some((w) => w.split('-').length > 9) || L.some((x) => x !== '0' && !/^[a-z][a-z0-9]{0,15}$/.test(x))) { this.stats.bad++; return; }
    if (!this.names) this.names = new Set(); for (const x of L) if (x !== '0') this.names.add(x);
  }
  takeEvent(c, a) {
    const n = a[1] === undefined ? 1 : +a[1];
    if (!c.bot && !(this.mapOn && this.env.now() - this.onSent > 0.3)) return;             // (sent to the copy before this one, or before it heard the names)
    if (c.bot || !this.credOn() || !this.names || !this.names.has(a[0]) || (a.length > 2 && !(a.length === 4 && /^kill/.test(a[0]) && a.slice(2).every((w) => /^[a-z][a-z0-9]{0,15}$/.test(w)))) || !Number.isInteger(n) || n < 1 || n > 20) { this.stats.bad++; return; }
    this.events.push({ t: this.env.now(), slot: c.slot, id: this.idOf(c), name: a[0], n, how: a[2], cls: a[3] });
  }
  // ---------------------------------------------------------------- the shop (WarfareMode)
  has(f) { return this.features.split('-').includes(f); }
  eco() { return this.legacy || this.has('economy'); }
  word(x) { return String(x === undefined ? '' : x).toLowerCase().replace(/[^a-z0-9]/g, '').slice(0, 24) || '0'; }      // (Protocol.Word)
  shopOn() { return this.shopHello && this.has('shop'); }
  wearOf(c) { const id = this.idOf(c); let w = this.wears.get(id); if (!w) { this.wears.set(id, w = new Map()); } return w; }
  // every slot the item fits: "<kind>:<side>:<key>" -> id
  wearIn(w, item, it, keys) { for (const k of keys || (it.keys.length ? it.keys : this.keys)) w.set(it.kind + ':' + it.side + ':' + k, item); }
  takeItems(a) {
    if (!this.has('shop') || !['skin', 'vehicle', 'acc', 'kit'].includes(a[0])) { this.stats.bad++; return; }
    this.shopHello = true;
    const kind = a[0], first = !this.listed.has(kind), L = this.listed.get(kind) || new Set(); this.listed.set(kind, L);
    for (const w of a.slice(1)) for (const id of w.split('-')) if (id !== '0') L.add(id);
    // "0" again (a second `on`): the script may have dropped what it had taken, so everything is announced again
    if (first || a[1] === '0') for (const [id, it] of this.catalog) {
      if (it.kind !== kind || !(it.path ? this.packs : this.v12 && it.map) || (L.has(id) && !this.told.has(id))) continue;      // (listed without an i1: an older map's own item)
      if (it.path) this.precached.add('models/' + it.path + '.vmdl'); if (this.told.has(id)) L.delete(id); this.told.add(id); this.sendPack(id, it);      // (told again: not worn before the map lists it again)
    }
    for (const s of this.asked.keys()) this.sendWear(s, kind, first);
  }
  sendPack(id, it) { this.send('i1.' + id + '.' + it.kind + '.' + it.side + '.' + (it.keys.length ? this.keys.filter((k) => it.keys.includes(k)).join('-') : 'all') + '.' + (it.path || it.map + '.map')); }
  shopOp(c, op, a) {
    // a shop line proves the script speaks it (this copy missed the hello: WearSession.Heard). Without the feature: a bad line, unless the
    // script has not been told yet, or only just now
    if (this.has('shop')) this.shopHello = true;
    if (op === 'refused' && this.has('shop') && a.length >= 4) this.refused.set(a[2], a.join(' '));      // (from whatever slot: it is about the item)
    if (c.bot || !this.shopOn()) { if (c.bot || (this.mapOn && this.env.now() - this.onSent > 0.3)) this.stats.bad++; return; }
    if (op === 'wear') { if (a[0] !== 't' && a[0] !== 'ct') { this.stats.bad++; return; } this.asked.set(c.slot, { id: this.idOf(c), side: a[0] }); for (const k of this.listed.keys()) this.told1.delete(c.slot + ' ' + k); this.sendWear(c.slot); }
    else if (op === 'refused') { if (a.length < 4) this.stats.bad++; }
    else this.opened.push(c.slot + ' ' + (a[0] || ''));
  }
  // one w1 per kind the map listed: only items that are listed and not refused, and only what he was not told already (or force)
  sendWear(slot, only, force) {
    const q = this.asked.get(slot), c = this.env.ctl(slot);
    if (!this.shopOn() || !q || !c || c.gone || c.bot || this.idOf(c) !== q.id || this.loading.has(q.id)) return;
    for (const [kind, L] of this.listed) {
      if (only && kind !== only) continue;
      // ownAll: for each class the last item this build listed (a map build without the new models lists the first six only)
      if (this.ownAll) for (const [item, it] of this.catalog) if (it.kind === kind && L.has(item) && !this.refused.has(item)) this.wearIn(this.wearOf(c), item, it);
      const w = this.wornBy(q, kind), pl = 'w1.' + slot + '.' + q.side + '.' + kind + '.' + (w.length ? w.map((x) => x.join('-')).join('.') : '0'), k = slot + ' ' + kind;
      if (!force && this.told1.get(k) === pl) continue;
      this.told1.set(k, pl); this.send(pl); this.stats.w1 = (this.stats.w1 || 0) + 1;
    }
  }
  // [key, id] in the order of the profile's keys
  wornBy(q, kind) {
    const L = this.listed.get(kind) || new Set(), w = this.wears.get(q.id) || new Map();
    return this.keys.map((k) => [k, w.get(kind + ':' + q.side + ':' + k)]).filter(([k, id]) => {
      const it = this.catalog.get(id); return it && it.kind === kind && it.side === q.side && (!it.keys.length || it.keys.includes(k)) && L.has(id) && !this.refused.has(id);
    });
  }
  // tests: he buys an item (worn in every slot it fits, or in keys) / it is taken away / his account has loaded
  give(c, item, keys) { this.wearIn(this.wearOf(c), item, this.catalog.get(item), keys); this.sendWear(c.slot); }
  take(c, item) { const w = this.wearOf(c); for (const [k, id] of [...w]) if (id === item) w.delete(k); this.sendWear(c.slot); }
  loaded(c) { this.loading.delete(this.idOf(c)); this.sendWear(c.slot); }
  forgetShop() { this.listed.clear(); this.told.clear(); this.names = null; this.asked.clear(); this.told1.clear(); }
  // a hot reload: a new copy that has heard nothing yet, and says "on" by itself (after `late` s: the real one waits 5, and answers the lines
  // that come meanwhile). empty: the round's points and unlocks went with the old one, as they do on a server. packs false: this copy can't
  // know which of the pack's models the map loaded, so it names none until the next map
  reload(empty, late, packs = true) {
    this.shopHello = false; this.forgetShop(); this.refused.clear(); this.packs = packs; this.queue = []; this.seq = 0; this.gate.clear(); this.crates.clear(); this.crateAt.clear(); this.ops.clear(); this.nadeSold.clear(); this.nadeSpawn.clear(); for (const acc of this.byId.values()) acc.nades.clear();
    this.ownPrices = false; this.map = { cap: this.v13 ? 45 : 30, carry: 6, keep: 900 };                    // (it learns from a hello that this map has no numbers)
    if (empty) { this.byId.clear(); this.slotId.clear(); this.round = -1; }
    this.mail0(); this.mapOn = false; if (late > 0) this.onAt = this.eco() ? this.env.now() + late : -1; else this.sendOn('mapstart');
  }
  // ---------------------------------------------------------------- plugin -> map
  sendOn(why = 'hello') { this.mapOn = true; this.onAt = -1; this.onSent = this.env.now(); this.send('on.1.' + this.version + '.' + (this.skins ? 1 : 0) + (this.legacy ? '' : '.' + (this.features || '0')), 'mv_srv_on'); if (this.guns !== undefined) this.send('g1.' + this.guns); this.sendAll(why); }
  sendAll(why) {
    if (!this.eco()) return;      // (CONTRACT section 5: l1, c1 and s1 are the economy's)
    this.send('l1.' + (Object.entries(this.limits).filter(([, v]) => v > 0).sort().map(([k, v]) => k + '-' + v).join('.') || '0'));
    this.sendCosts();
    for (let s = 0; s < 64; s++) { const c = this.env.ctl(s); if (!c || c.bot || c.gone) continue; if (this.slotId.get(s) !== this.idOf(c)) this.join(s, this.idOf(c)); this.state(s, 0, why); }
  }
  state(slot, gain, why) {
    const acc = this.acc(slot); if (!acc) return;
    const ids = [...acc.unlocks, ...acc.nades].sort();
    this.send('s1.' + slot + '.' + Math.max(0, acc.points) + '.' + (ids.length ? ids.join('-') : '0') + '.' + Math.max(0, gain) + '.' + this.word(why));
  }
  // set a player's points (tests): quiet = no s1 (the script's mirror is then out of date, as after a lost line)
  setPoints(slot, n, quiet) { const acc = this.acc(slot) || (this.env.ctl(slot) ? this.join(slot, this.idOf(this.env.ctl(slot))) : null); if (!acc) return; acc.points = n; acc.frac = 0; if (!quiet) this.state(slot, 0, 'admin'); }
  sendCosts() { this.send('c1.' + (Object.entries({ ...(this.ownPrices ? this.table() : {}), ...this.rules.costs }).filter(([k, v]) => v >= 0 && !(this.v13 && NADE_CLS[k] && this.nadeCost(k) < 0)).sort().map(([k, v]) => k + '-' + v).join('.') || '0')); }
  setLimits(l) { this.limits = l; this.send('l1.' + (Object.entries(l).filter(([, v]) => v > 0).sort().map(([k, v]) => k + '-' + v).join('.') || '0')); }
  send(payload, input) {
    if (this.mute) return;
    this.seq = this.seq % 999999 + 1;
    if (payload.length > 240) return;                                       // (Protocol.MaxName: the real one logs an error and sends nothing)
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
