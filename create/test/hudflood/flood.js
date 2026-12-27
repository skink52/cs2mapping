import { Instance, Console, Entities, CustomHudLayout } from "cs_script/point_script";
// zz_hudflood: how much does CS2 pack into one custom_hud_layout, and does an entry that is off again still count? One room, one HUD entity, no game. AI-generated (Claude) for skink52, 27 Dec 2026.
// What is looked for: networksystem.dll packs the WHOLE entity into one buffer of 0x18000 = 98,304 bytes (CFlattenedSerializer::Encode, read 27 Dec 2026). So every flood goes past 98,304.
// ent_fire flood_script RunScriptInput flood_<mode>
//   text       small steps: 2,000 letters a second, up to 132,000                                                          (the control: must break just under 98,304)
//   on, off, reset, unset   small steps: 800 (player, panel, class) entries a second; on: they stay on; the others are taken off again half a second later, each in its way
//   burst      2 ... 128 KB of text written in ONE tick, emptied again between
//   burstcls   the same with entries that are on, 4 bytes each by our count
//   join       2 ... 128 KB of text for all players, filled in small steps; at each size the client leaves and comes back (server_flood.py does it when it reads REJOIN)
//   ever       entries and texts set and emptied, so that little is on and much ever was; at each size the client leaves and comes back
// Every size is announced ("goes out") a second before it is written and confirmed ("held") 3 s later: the last held and the first not held are the result, also when the server dies in that tick.
const PANELS = 512, NAMES = 200, LABELS = 400, LEN = 330, STEP = 800, LETTERS = 2000, MAX = 64000, MAX_LETTERS = LABELS * LEN;
const KB = [2, 4, 8, 12, 16, 24, 32, 48, 60, 80, 90, 96, 100, 112, 128], KB_JOIN = [2, 8, 16, 32, 60, 80, 96, 100, 128], KB_EVER = [8, 16, 32, 60, 80, 100, 130, 160, 200, 250, 300];
// many, many8: is the limit for one entity, or for all together? [entities, KB in each]; after each size the client leaves and comes back
const MANY = { many8: [[4, 8], [16, 8], [32, 8]], many: [[2, 60], [4, 60], [8, 60], [16, 60], [32, 60]] }; let full = 0;
const log = (t) => Console.Log("[flood] " + t), log2 = (m, k, w) => log(`${m} size ${k}: ${KBS(m)[k - 1]} KB ${w} | ${count()}`), KBS = (m) => MANY[m] ? MANY[m].map(([n, kb]) => n * kb) : m === "join" ? KB_JOIN : m === "ever" ? KB_EVER : KB;
const hud = () => { const e = Entities.FindByName("flood_hud")[0]; return e instanceof CustomHudLayout && e.IsValid() ? e : undefined; };
const human = () => { for (const c of Instance.GetAllPlayerControllers()) if (c && c.IsValid() && c.IsConnected() && !c.IsBot()) return c.GetPlayerSlot(); return -1; };
// every (panel, class) pair once: 512 panels, 200 names, all names in use after the first round of panels (the real crashes had 489 panel ids and 203 names in the tables)
const pair = (i) => { const p = i % PANELS; return ["p" + p, "c" + (Math.floor(i / PANELS) + p) % NAMES]; };
// what we count for this layout (create/test/hudsize.mjs): each panel id and class name once, 4 bytes an entry that is on or 5 one that ever was, 2 or 6 + its letters a text
let ids = new Set(), nameSet = new Set(), table = 0, on = 0, ever = 0, texts = new Map(), letters = 0;
const word = (set, w) => { if (!set.has(w)) { set.add(w); table += w.length + 2; } };
const count = () => `${letters} letters, ${on} entries on, ${ever} entries ever | count now ${table + 4 * on + 2 * texts.size + letters} B, count ever ${table + 5 * ever + 6 * texts.size + letters} B`;
/** text i, for one player or (slot -1) for all @param {CustomHudLayout} e @param {number} slot @param {number} i @param {string} s */
function text(e, slot, i, s) { const id = "t" + i; if (slot < 0) e.SetDialogVariableString(id, "v", s); else e.SetDialogVariableStringForPlayer(slot, id, "v", s); word(ids, id); letters += s.length - (texts.get(id) ?? 0); texts.set(id, s.length); }
// changing letters behind a readable start ("60-012"), so that nothing can be packed small and the picture shows which size it is
const ABC = "abcdefghijkmnopqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"; let seed = 7; const rnd = () => (seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648;
const wordOf = (tag, i, len) => { let s = tag + "-" + i + " "; while (s.length < len) s += ABC[Math.floor(rnd() * ABC.length)]; return s.slice(0, len); };
/** total letters over as many labels as they need @param {CustomHudLayout} e @param {number} slot @param {number} total @param {string|number} tag @param {number} [from] letters that are there already */
function fill(e, slot, total, tag, from = 0) { for (let i = Math.floor(from / LEN); i * LEN < total && i < LABELS; i++) text(e, slot, i, wordOf(tag, i, Math.min(LEN, total - i * LEN))); }
const empty = (e, slot) => { for (const [id, n] of texts) if (n) text(e, slot, +id.slice(1), ""); };
/** entries a .. b-1 on @param {CustomHudLayout} e @param {number} slot @param {number} a @param {number} b */
function entries(e, slot, a, b) { for (let i = a; i < b; i++) { const [p, c] = pair(i); e.SetHasClassForPlayer(slot, p, c, true); word(ids, p); word(nameSet, c); } on += b - a; if (b > ever) ever = b; }
function off(e, slot, a, b, how) { if (how === "reset") e.ResetForPlayer(slot); else for (let i = a; i < b; i++) { const [p, c] = pair(i); if (how === "unset") e.SetHasClassForPlayer(slot, p, c); else e.SetHasClassForPlayer(slot, p, c, false); } on -= b - a; }

const MODES = ["text", "on", "off", "reset", "unset", "burst", "burstcls", "join", "ever", "many", "many8"];
let mode = "", run = undefined, wait = 0; const start = (m) => { if (mode) { log("a flood runs already: " + mode); return; } mode = m; log("start " + m + ", human slot " + human()); run = PLAN(m); wait = 0; };
for (const m of MODES) Instance.OnScriptInput("flood_" + m, () => start(m));
// on a dedicated server nobody has to type anything: server_flood.py writes the mode over the ten letters after "auto:" in the packed map (same length); 15 s after the first human is in it begins by itself
const AUTO = "auto:none      ".slice(5).trim(); let since = -1;
/** the flood as a list of moments: each yield is the time to wait in seconds @param {string} m */
function* PLAN(m) {
  const E = () => { const e = hud(); if (!e) throw new Error("no layout"); return e; }; let slot = human();
  if (m === "text") {
    for (let n = LETTERS, k = 1; n <= MAX_LETTERS; n += LETTERS, k++) { log(`text step ${k}: to ${n} letters goes out | ${count()}`); yield 0.3; fill(E(), slot, n, "text", n - LETTERS); yield 0.7; }
    log("text held | " + count()); shown(); yield 5;
  } else if (["on", "off", "reset", "unset"].includes(m)) {
    for (let n = 0, k = 1; n < MAX; n += STEP, k++) { log(`${m} step ${k}: to ${n + STEP} entries goes out | ${count()}`); yield 0.3; entries(E(), slot, n, n + STEP); yield 0.4; if (m !== "on") off(E(), slot, n, n + STEP, m); yield 0.3; }
    log(m + " held | " + count()); if (m === "on") shown(); yield 5;
  } else if (m === "burst" || m === "burstcls") {
    for (let k = 1; k <= KB.length; k++) {
      log2(m, k, "goes out"); yield 1; const n = KB[k - 1] * 250; if (m === "burst") fill(E(), slot, KB[k - 1] * 1000, KB[k - 1]); else entries(E(), slot, 0, n);
      yield 3; log2(m, k, "held"); shown(); yield 3; if (m === "burst") empty(E(), slot); else off(E(), slot, 0, n, "off"); yield 1.5;
    }
  } else {
    const L = KBS(m); let had = 0; if (MANY[m]) E().SetHasClass("Wrap", "hid", true);
    for (let k = 1; k <= L.length; k++) {
      log2(m, k, "goes out"); yield 1;
      if (m === "join") for (let n = Math.min(L[k - 1] * 1000, had + LETTERS); had < L[k - 1] * 1000; n = Math.min(L[k - 1] * 1000, n + LETTERS)) { fill(E(), -1, n, L[k - 1], had); had = n; yield 0.2; }
      else if (MANY[m]) for (const kb = MANY[m][k - 1][1]; full < MANY[m][k - 1][0]; full++) {      // (150 letters a text: the client shows none of 240, seen 27 Dec 2026)
        const e = Entities.FindByName("flood_many" + (full + 1))[0]; if (!(e instanceof CustomHudLayout)) throw new Error("no flood_many" + (full + 1));
        for (let i = 0; i * 150 < kb * 1000; i += 25) { for (let j = i; j < i + 25 && j * 150 < kb * 1000; j++) { const s = wordOf(full + 1, j, Math.min(150, kb * 1000 - j * 150)); e.SetDialogVariableString("t" + j, "v", s); letters += s.length; } yield 0.05; }
        e.SetDialogVariableString("m" + full, "v", (full + 1) + "-" + kb + "K"); e.SetHasClass("m" + full, "on", true);
      }
      else while (table + 5 * ever + 6 * texts.size < L[k - 1] * 1000 && ever < MAX) { const a = ever, i = Math.floor(ever / 400) % (LABELS - 1); entries(E(), slot, a, a + STEP / 2); text(E(), slot, i, wordOf("gone", i, LEN)); yield 0.12; off(E(), slot, a, a + STEP / 2, "off"); text(E(), slot, i, ""); yield 0.08; }
      if (m === "ever") text(E(), -1, 399, "ever " + L[k - 1]);
      yield 1; log2(m, k, "is in"); if (m === "join") shown(); if (MANY[m]) log(`shown: ${full} cells`); yield 2; log(`REJOIN ${k}`);
      let t = 0; while (human() >= 0 && t < 60) { t += 0.25; yield 0.25; } if (human() >= 0) { log("nobody left in 60 s: this size says nothing about a join"); continue; }
      t = 0; while (human() < 0 && t < 120) { t += 0.25; yield 0.25; } if (human() < 0) { log("the human did not come back in 120 s"); mode = ""; return; }
      slot = human(); log("back in, slot " + slot); yield MANY[m] ? 14 : 6; if (human() < 0) { log("he is gone again: this size did not hold"); mode = ""; return; } log2(m, k, "held"); if (MANY[m]) log(`shown: ${full} cells`); else if (m === "join") shown(); else log("shown: 1 texts, 0 squares"); yield 4;
    }
  }
  log("MAX reached without a crash: " + m);
}
// what a client's picture has to show now: so many of the 400 labels with text, so many of the 512 squares lit (server_flood.py takes the picture and counts)
function shown() { let t = 0; for (const n of texts.values()) if (n) t++; log(`shown: ${t} texts, ${Math.min(PANELS, on)} squares`); }
Instance.SetThink(() => {
  const now = Instance.GetGameTime(), slot = human();
  if (slot >= 0 && since < 0) { since = now; log("human in, slot " + slot + (AUTO === "none" ? "" : ", flood " + AUTO + " in 15 s")); }
  if (AUTO !== "none" && since >= 0 && now - since > 15) { since = 1e12; if (hud() && slot >= 0) start(AUTO); else log("no human or no layout: not started"); }
  if (run && now >= wait) { const r = run.next(); if (r.done) { run = undefined; mode = ""; } else wait = now + r.value; }
  Instance.SetNextThink(now);
});
Instance.OnActivate(() => { log("build 2 ready"); Instance.SetNextThink(Instance.GetGameTime()); });
