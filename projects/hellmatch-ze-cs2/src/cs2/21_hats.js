// ---------------------------------------------------------------- hats on the marines (28 Dec 2026)
// A voxel hat (tools/hats.py) on the head of a marine: one more prop from the pool, put where his own prop stands in the same tick.
// Who wears which is the server's business (its shop); the script keeps no account and nobody has a hat without a plugin.
//   script -> server, as console lines:   echo fdmhat -1 hello 1       the script is up; again at every round until hat_on came
//                                          echo fdmhat <slot> want      which hat has he? At once, every 5 s 12 times, then every 60 s until answered
//   server -> script, RunScriptInput on fdm_script:   hat_on   (no activator) the plugin is here
//                                          hat_none, hat_wear_<id>     (activator: the player's pawn) a later one replaces the earlier
//   to look at them without a server: hat_test (every marine gets another one; again = the next) and hat_test_off, only while no hat_on came
// The same file in Hellmatch and Hellmatch ZE.
const HAT_IDS = ["tophat", "wizard", "cowboy", "party", "crown", "viking", "propeller", "pumpkin", "cone", "halo", "horns", "chef", "pirate", "fez", "santa", "slime", "demon"];
const HAT_WOBBLE = { slime: ["slime", "slime2"] };         // two models in turn, each half a second
const hatModel = (id) => "models/fdm/hats/" + id + ".vmdl";
// the hat's edge in PLAY A..G: forward, left, up in Doom units, measured from the marine's models (python tools/hats.py out/addon heads)
const HAT_HEAD = [[0, -0.1, 50], [1.9, -0.2, 50], [0.8, 0, 50], [1.8, -0.1, 50], [0.4, 0.3, 50], [0.4, 0.3, 50], [-0.6, 1, 49]];
const HAT_FOOT = { tophat: -2.5, wizard: -2.5, cowboy: -1.8, party: -2.5, crown: -1.5, viking: -1.5, propeller: -1.5, pumpkin: 10.2, cone: -2.5, halo: -6.2, horns: -2, chef: -1.4, pirate: -1.4, fez: -2.5, santa: -1.4, slime: 8, demon: 3.9 };      // the lowest point of the model, downwards (tools/hats.py prints it): what it stands on when it lies on the floor
const HAT_HELP = "HATS COME FROM THE SERVER SHOP";      // a line of !help (32 characters at most), with a plugin only
const HAT_FALL = 0.55, HAT_LIE = 5;                         // seconds it falls, seconds it lies there
const HAT_JUMP2 = 64 * 64;                                  // further than this in one server tick: a teleporter or a respawn, no movement
let hatServer = false, hatTest = 0, hatLoad = null, hatLoaded = false, hatRetry = 0, hatNext = 0;
const hatOf = new Map();        // slot -> { id (null: none), ctrl, name }: what the server said
const hatAsk = new Map();       // slot -> { n, at }: who is still to be answered
const hatPos = { x: 0, y: 0, z: 0 }, hatAng = { pitch: 0, yaw: 0, roll: 0 }, hatMove = { position: hatPos, angles: hatAng };

function hatEcho(rest) {
  guard("fdmhat", () => {
    const c = "echo fdmhat " + rest;
    // @ts-ignore (Hellmatch speaks the older names of the same calls)
    if (typeof Console !== "undefined" && Console.ServerCommand) Console.ServerCommand(c); else Instance.ServerCommand(c);
  });
}
function hatHello() { if (!hatServer) hatEcho("-1 hello 1"); }

// the models are not in the map: CS2 loads them when the first hat is wanted
function hatsLoaded(now) {
  if (hatLoaded) return true;
  const I = /** @type {any} */ (Instance);
  if (!hatLoad && now >= hatRetry) {
    hatRetry = now + 5;
    hatLoad = guard("hatload", () => I.Precache({ resources: HAT_IDS.concat(Object.values(HAT_WOBBLE).map((w) => w[1])).map(hatModel) })) || null;
    if (!hatLoad) warnOnce("hatload", "CS2 did not take the hats' models; asked again every 5 s");
  }
  if (hatLoad) hatLoaded = !!guard("hatload2", () => hatLoad.IsServerLoaded());
  if (hatLoaded) log(HAT_IDS.length + " hats loaded");
  return hatLoaded;
}

function hatForget(slot) { hatOf.delete(slot); hatAsk.delete(slot); }
function hatPerson(slot) { const c = controllerOf(slot); return c ? { c, name: String(guard("hatname", () => c.GetPlayerName())) } : null; }

// from think(), a few times a second: ask for who has no answer yet; a slot that somebody else has now starts anew
function hatsTick(now) {
  if (now < hatNext) return;
  hatNext = now + 0.25;
  if (!hatServer) return;
  for (const [slot, h] of hatOf) {
    const p = hatPerson(slot);
    if (!p || (p.c !== h.ctrl && p.name !== h.name)) hatForget(slot); else { h.ctrl = p.c; h.name = p.name; }
  }
  let room = 16;                 // (console lines in one go)
  for (const pe of rm.people.values()) {
    if (pe.bot || hatOf.has(pe.slot)) continue;
    let a = hatAsk.get(pe.slot);
    if (!a) hatAsk.set(pe.slot, a = { n: 0, at: now });
    if (now < a.at || room <= 0) continue;
    room--; a.n++; a.at = now + (a.n <= 12 ? 5 : 60);
    hatEcho(Math.floor(pe.slot) + " want");
  }
}

function hatSwitchOn() {
  if (!hatServer) log("hats: the server's plugin is here");
  hatServer = true; hatTest = 0; hatNext = 0;
}
function hatAnswer(ev, id) {
  const slot = slotOfEntity(ev && ev.activator);
  if (slot === undefined) { warnOnce("hatact", "hat_none and hat_wear_ need the player's pawn as the activator"); return; }
  if (!hatServer) hatSwitchOn();
  const p = hatPerson(slot);
  if (!p) return;
  hatOf.set(slot, { id, ctrl: p.c, name: p.name }); hatAsk.delete(slot);
}
// (again after the plugin was loaded anew: it is asked for everybody again, the hats stay on until it answers)
Instance.OnScriptInput("hat_on", () => guard("hat", () => { const again = hatServer; hatSwitchOn(); if (again) { hatAsk.clear(); hatAgain(); } }));
Instance.OnScriptInput("hat_none", (ev) => guard("hat", () => hatAnswer(ev, null)));
for (const id of HAT_IDS) Instance.OnScriptInput("hat_wear_" + id, (ev) => guard("hat", () => hatAnswer(ev, id)));
Instance.OnScriptInput("hat_test", () => guard("hat", () => {
  if (hatServer) { log("hat_test: a server plugin hands out the hats here"); return; }
  hatTest++; log("hat_test " + hatTest + ": every marine wears a hat; again for the next ones, hat_test_off to end");
}));
Instance.OnScriptInput("hat_test_off", () => guard("hat", () => { hatTest = 0; }));
function hatAgain() { for (const pe of rm.people.values()) if (!pe.bot) { const h = hatOf.get(pe.slot); hatEcho(Math.floor(pe.slot) + " want"); if (!h) hatAsk.set(pe.slot, { n: 1, at: Instance.GetGameTime() + 5 }); } }

// the hat this Doom player wears, or null. Marines only (ZE: a man who has turned has none until he is a marine again)
function hatWorn(pl) {
  if (pl.zclass || pl.spectating) return null;
  if (hatServer) { const h = hatOf.get(pl.slot); return h ? h.id : null; }
  return hatTest ? HAT_IDS[(((pl.slot | 0) + hatTest - 1) % HAT_IDS.length + HAT_IDS.length) % HAT_IDS.length] : null;
}

// where a marine's own prop stands (the two renderers keep it differently), or null when it is not drawn
function hatBase(p) {
  if (p.lastPos !== undefined) return p.lastPos;
  if (!p.placed) return null;
  hatSpot.x = p.lx; hatSpot.y = p.ly; hatSpot.z = p.lz;
  return hatSpot;
}
const hatSpot = { x: 0, y: 0, z: 0 };

function hatShow(p, id, t) {
  const w = HAT_WOBBLE[id], m = hatModel(w ? w[Math.floor(t * 2) & 1] : id);
  if (p.model === m) return;
  if (p.skin !== 0) { const I = /** @type {any} */ (Instance); if (p.skin > 0) { if (I.EntFireAtTarget) I.EntFireAtTarget({ target: p.ent, input: "Skin", value: 0 }); else p.ent.FireInput({ input: "Skin", value: 0 }); } p.skin = 0; }
  p.ent.SetModel(m); p.model = m; p.hidden = false; p.color = -1;
}
function hatPut(view, h, x, y, z) {
  const p = h.p, o = view.off;
  if (h.at && h.x === x && h.y === y && h.z === z && h.yaw === hatAng.yaw && h.roll === hatAng.roll) return;
  hatPos.x = o[0] + x; hatPos.y = o[1] + y; hatPos.z = o[2] + z * ZSCALE;
  if (Math.abs(hatPos.x) > WORLD_EDGE || Math.abs(hatPos.y) > WORLD_EDGE || Math.abs(hatPos.z) > WORLD_EDGE) { if (h.at) p.ent.Teleport({ position: HIDE_POS }); h.at = false; return; }
  const dx = x - h.x, dy = y - h.y, dz = z - h.z;
  if (!h.at || dx * dx + dy * dy + dz * dz > HAT_JUMP2) p.ent.Teleport(hatMove); else p.ent.Move(hatMove);
  h.at = true; h.x = x; h.y = y; h.z = z; h.yaw = hatAng.yaw; h.roll = hatAng.roll;
}
function hatEnd(h) { const p = h.p; h.p = null; if (p && !p.dead) releaseProp(p); }

// after the things of an arena were drawn, in the same tick
function hatsDraw(view, now) {
  const hats = view.hats;
  if (!hats.size && !view.fallen.length && !hatTest && !hatOf.size) return;
  const stamp = ++view.hatStamp;
  if ((hatTest || hatOf.size) && hatsLoaded(now)) for (const pl of view.arena.players.values()) {
    const mo = pl.mo;
    let h = hats.get(pl);
    if (!mo || mo.removed || mo.sprite !== "PLAY") continue;
    if (pl.playerstate !== "live" || mo.frame >= HAT_HEAD.length) {
      // shot dead: it falls beside him; blown to pieces: it is gone with him
      if (h && h.p && h.at && mo.frame >= HAT_HEAD.length && mo.frame < 14) { hats.delete(pl); hatDrop(view, h, mo, now); }
      continue;
    }
    const id = hatWorn(pl);
    if (!id) continue;
    // never on an invisible man; never without his own prop (ZE draws only what somebody can see)
    const mp = view.props.get(mo.id), base = mp && !mp.dead && !mp.hidden && mp.model !== NULL_MODEL ? hatBase(mp) : null;
    if (!base || (mo.flags & MF_SHADOW)) continue;
    // nobody hides his own hat from him: it is off while he looks up at it (a server with the plugin for the own body hides it by its name)
    if (!selfHide && !pl.isBot && (pl.pitch || 0) < (h ? -40 : -35)) continue;
    if (!h) {
      const p = takeProp();
      if (!p) continue;                                       // (no prop to spare this tick)
      hats.set(pl, h = { p, id: "", stamp: 0, at: false, x: 0, y: 0, z: 0, yaw: 0, roll: 0 });
    }
    h.stamp = stamp;
    const p = h.p;
    if (p.dead) continue;
    try {
      hatShow(p, id, now + (pl.slot | 0) * 0.13); h.id = id;
      const tag = selfHide ? viewerTags.get(pl) : undefined, want = tag ? "fdm_self" + tag : p.name;
      if (want !== p.cur) { p.ent.SetEntityName(want); p.cur = want; }
      if (mp.color >= 0 && mp.color !== p.color) { const c = mp.color; p.ent.SetColor({ r: c, g: c, b: c, a: 255 }); p.color = c; }
      const o = HAT_HEAD[mo.frame], a = mp.yaw * Math.PI / 180, c = Math.cos(a), s = Math.sin(a);
      hatAng.yaw = mp.yaw; hatAng.roll = 0;
      hatPut(view, h, base.x + o[0] * c - o[1] * s, base.y + o[0] * s + o[1] * c, base.z + o[2]);
    } catch (err) { if (!live(p.ent)) p.dead = true; else throw err; }
  }
  for (const [pl, h] of hats) if (h.stamp !== stamp) { hats.delete(pl); hatEnd(h); }
  // the fallen ones
  for (let i = view.fallen.length - 1; i >= 0; i--) {
    const f = view.fallen[i], t = (now - f.t0) / HAT_FALL;
    if (f.p.dead || t * HAT_FALL > HAT_LIE + HAT_FALL) { hatEnd(f); view.fallen.splice(i, 1); continue; }
    if (f.still) continue;
    const k = Math.min(1, Math.max(0, t));
    hatAng.yaw = f.yaw0 + 140 * k; hatAng.roll = 360 * k % 360;
    try { hatPut(view, f, f.x0 + (f.x1 - f.x0) * k, f.y0 + (f.y1 - f.y0) * k, f.z0 + (f.z1 - f.z0) * k * k + 9 * Math.sin(Math.PI * k)); } catch (err) { if (!live(f.p.ent)) f.p.dead = true; else throw err; }
    f.still = k >= 1;
  }
}

function hatDrop(view, h, mo, now) {
  const L = view.arena.level, f = h, p = h.p;
  f.t0 = now; f.x0 = h.x; f.y0 = h.y; f.z0 = h.z; f.yaw0 = h.yaw; f.still = false;
  let x1 = mo.x, y1 = mo.y, fl = mo.floorz !== undefined ? mo.floorz : mo.z;
  const first = Math.random() < 0.5 ? 100 : -100;
  for (const d of [first, -first, 180]) {
    const a = (h.yaw + d) * Math.PI / 180, x = mo.x + 24 * Math.cos(a), y = mo.y + 24 * Math.sin(a), s = L.sectorAt(x, y);
    if (s && Math.abs(s.floorheight - fl) <= 24) { x1 = x; y1 = y; fl = s.floorheight; break; }
  }
  f.x1 = x1; f.y1 = y1; f.z1 = fl + (HAT_FOOT[h.id] || 0);
  if (p.cur !== p.name) { try { p.ent.SetEntityName(p.name); } catch (err) { /* ignore */ } p.cur = p.name; }      // (he may see it now)
  view.fallen.push(f);
}

function hatsClear(view, gone) {
  if (!gone) { for (const h of view.hats.values()) hatEnd(h); for (const f of view.fallen) hatEnd(f); }
  view.hats.clear(); view.fallen.length = 0;
}
