// 74_weather: the round's light (skink52, 11 Dec 2026). Each round is night (as before), dawn (a thick pale mist on the wire that burns
// off; no star shells) or dusk (a clear, warm start; the night mist closes in and the star shells start once it is dark). The map's
// light is baked night: only tw_mist (env_gradient_fog, CS2's one distance fog) moves, through its Set* inputs (CONFIG.WEATHER).
const weather = { kind: "night", a: 0, b: 0, next: 0, sent: "" };
function weatherPick() {
  const W = CONFIG.WEATHER, r = Math.random();
  return r < W.P_NIGHT ? "night" : r < W.P_NIGHT + W.P_DAWN ? "dawn" : "dusk";
}
// a: when the change starts, b: when it is done (dawn: the mist has burnt off; dusk: it is dark)
function weatherReset(t, kind, a, b) {
  const W = CONFIG.WEATHER, pick = (m) => m[0] + Math.random() * (m[1] - m[0]);
  weather.kind = kind || weatherPick(); weather.next = 0; weather.sent = "";
  if (a !== undefined && b !== undefined) { weather.a = a; weather.b = b; }
  else if (weather.kind === "dawn") { weather.a = t + pick(W.DAWN.HOLD); weather.b = weather.a + pick(W.DAWN.BURN); }
  else if (weather.kind === "dusk") { weather.a = t; weather.b = t + pick(W.DUSK.DARK); }
  else { weather.a = weather.b = t; }
  if (kind === undefined) {
    stats.weather[weather.kind]++;
    Console.Log("[tw] weather: " + weather.kind + (weather.kind === "night" ? "" : " (" + Math.round(weather.a - t) + " .. " + Math.round(weather.b - t) + " s)"));
  }
}
// star shells go up only in the dark (77_flares)
function weatherDark(t) { return weather.kind === "night" || (weather.kind === "dusk" && t >= weather.b); }
// the fog now: { C: [r, g, b], MAX, START, END }
function weatherFog(t) {
  const W = CONFIG.WEATHER;
  if (weather.kind === "night") return W.BASE;
  const S = weather.kind === "dawn" ? W.DAWN.FROM : W.DUSK.FROM, E = weather.kind === "dawn" ? W.DAWN.TO : W.BASE;
  let f = weather.b > weather.a ? (t - weather.a) / (weather.b - weather.a) : 1;
  f = Math.max(0, Math.min(1, f)); f = f * f * (3 - 2 * f);
  const l = (x, y) => x + (y - x) * f;
  return { C: [0, 1, 2].map((i) => Math.round(l(S.C[i], E.C[i]))), MAX: l(S.MAX, E.MAX), START: l(S.START, E.START), END: l(S.END, E.END) };
}
// every STEP s; inputs only when a rounded value moved (a night round sends the base fog once, after a script reload or a dawn round)
function tickWeather(t) {
  if (t < weather.next) return;
  weather.next = t + CONFIG.WEATHER.STEP;
  if (!byName("tw_mist")) return;
  const g = weatherFog(t), key = g.C.join(" ") + "|" + g.MAX.toFixed(2) + "|" + Math.round(g.START) + "|" + Math.round(g.END);
  if (key === weather.sent) return;
  weather.sent = key; stats.weatherSets++;
  fire("tw_mist", "SetFogColor", g.C.join(" "));
  fire("tw_mist", "SetFogMaxOpacity", Number(g.MAX.toFixed(2)));
  fire("tw_mist", "SetFogStartDistance", Math.round(g.START));
  fire("tw_mist", "SetFogEndDistance", Math.round(g.END));
}
// distant gun flashes on the horizon, in the dark only (skink52, 11 Dec 2026): a battery's ripple on neighbouring far rigs, then the
// side's rumble. The script fires Start and a delayed Stop; nothing else holds state, so a reload or a missing rig costs nothing
let gunsNext = 0;
function tickGuns(t) {
  if (!weatherDark(t)) { gunsNext = Math.max(gunsNext, t + 3); return; }
  if (t < gunsNext) return;
  const G = CONFIG.WEATHER.GUNS, pick = (m) => m[0] + Math.random() * (m[1] - m[0]);
  gunsNext = t + pick(G.EVERY);
  const tg = Math.random() < 0.5 ? "ct" : "t";
  if (!byName("tw_gunflash_" + tg + "_1")) return;
  const shots = Math.round(pick(G.SHOTS));
  let k = 1 + Math.floor(Math.random() * G.RIGS), dk = Math.random() < 0.5 ? -1 : 1, d = 0;
  for (let i = 0; i < shots; i++) {
    const nm = "tw_gunflash_" + tg + "_" + k;
    fire(nm, "Start", undefined, d); fire(nm, "Stop", undefined, d + G.ON);
    stats.gunFlashes++;
    if (k + dk < 1 || k + dk > G.RIGS) dk = -dk;
    k += dk; d += pick(G.GAP);
  }
  if (byName("tw_gunflash_snd_" + tg)) fire("tw_gunflash_snd_" + tg, "StartSound", undefined, pick(G.SND_DELAY));
}
try { globalThis.__twDebug.weather = weather; globalThis.__twDebug.weatherReset = weatherReset; globalThis.__twDebug.weatherFog = weatherFog; } catch (e) {}
