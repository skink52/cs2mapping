// Unit tests for MonsoonMode's core (protocol, economy, skin gate). Exit 0 = all pass. dotnet run -c Release
using MonsoonMode.Core;

int pass = 0, fail = 0;
void Ok(bool c, string what) { if (c) pass++; else { fail++; Console.WriteLine("FAIL " + what); } }
Protocol.MapLine? P(string s) => Protocol.Parse(s.Split(' '));

// ---- protocol: lines
Ok(P("-1 hello 1 mv-1 100 30 900") is { Slot: -1, Op: "hello" }, "hello parses");
Ok(P("3 earn kill 10 130") is { Slot: 3, Op: "earn" } l && l.Int(1) == 10 && l.Int(2) == 130, "earn args");
Ok(P("3 hello 1") == null, "hello needs slot -1");
Ok(P("-1 earn kill 10 100") == null, "earn needs a player slot");
Ok(P("64 earn kill 1 100") == null && P("-2 sync") == null, "slot range");
Ok(P("3 rm -rf") == null && P("x earn") == null && P("3") == null, "unknown op / junk");
Ok(P("5 BUY sniper 45") is { Op: "buy" }, "op case-insensitive");
// ---- protocol: payloads (MAP CONTRACT: src/27_server.js srvMail parses these)
Ok(Protocol.State(4, 37, new[] { "sniper", "grenades" }, 10, "kill") == "s1.4.37.grenades-sniper.10.kill", "s1 payload");
Ok(Protocol.State(4, -3, Array.Empty<string>(), 0, "") == "s1.4.0.0.0.0", "s1 empty");
Ok(Protocol.Buy(2, "AWP!", BuyCode.Points) == "b1.2.awp.1.-1", "b1 payload (no price)");
Ok(Protocol.Buy(2, "awp", BuyCode.Points, 45) == "b1.2.awp.1.45", "b1 payload with the price");
Ok(Protocol.Costs(new Dictionary<string, int> { ["sniper"] = 20, ["grenades"] = 5 }) == "c1.grenades-5.sniper-20", "c1 payload");
Ok(Protocol.Costs(new Dictionary<string, int>()) == "c1.0", "c1 empty");
Ok(Protocol.Pong(12) == "p1.12" && Protocol.MailName(7, "p1.12") == "mv_mail.7.p1.12", "p1 / mail name with the sequence");
Ok(P("-1 ping") is { Op: "ping" } && P("-1 nomail") is { Op: "nomail" } && P("3 ping") == null, "ping / nomail are map lines");
Ok(Protocol.Limits(new Dictionary<string, int> { ["sniper"] = 5, ["support"] = 4, ["at"] = 0 }) == "l1.sniper-5.support-4", "l1 payload");
Ok(Protocol.Limits(new Dictionary<string, int>()) == "l1.0", "l1 empty");
Ok(Protocol.Crate(7, false, 12) == "k1.7.0.12" && Protocol.Skin(7, true) == "m1.7.1", "k1 / m1");
Ok(Protocol.On("1.0.0", Protocol.FlagSkins) == "on.1.1x0x0.1", "on payload");
Ok(Protocol.ModelOk("models/player/gmod/us/us.vmdl") && !Protocol.ModelOk("models/../x.vmdl") && !Protocol.ModelOk("models/a b.vmdl") && !Protocol.ModelOk("models/x.mdl"), "model check");
Ok(Protocol.Word("Kill;rm") == "killrm" && Protocol.Word("") == "0", "word sanitise");

// ---- economy
var r = new EconomyRules();
var e = new Economy(r) { MapCap = 100, MapCarry = 30, MapKeep = 900 };
e.NewRound(1);
e.Join(3, 111, "a", 0);
Ok(e.Earn(3, "kill", 10, 100).Gain == 10, "kill 10");
Ok(e.Earn(3, "kill", 10, 130).Gain == 13, "catch-up x1.3");
r.Rates["kill"] = 2;
Ok(e.Earn(3, "kill", 10, 100).Gain == 2, "plugin rate wins (S2 rates without a map change)");
r.Rates.Clear();
Ok(e.At(3)!.Points == 25, "balance 25");
Ok(e.Buy(3, "sniper", 45, 1) == BuyCode.Points && e.At(3)!.Points == 25, "too poor: refused, nothing taken");
Ok(e.Buy(3, "grenades", 20, 1) == BuyCode.Ok && e.At(3)!.Points == 5 && e.At(3)!.Unlocks.Contains("grenades"), "buy pays");
Ok(e.Buy(3, "grenades", 20, 1) == BuyCode.Owned && e.At(3)!.Points == 5, "owned: free again");
r.Costs["shotgun"] = 1;
Ok(e.Buy(3, "shotgun", 30, 1) == BuyCode.Ok && e.At(3)!.Points == 4, "plugin cost wins");
for (int i = 0; i < 20; i++) e.Earn(3, "capture", 15, 100);
Ok(e.At(3)!.Points == 100, "cap 100");
Ok(e.Earn(3, "kill", 10, 100).Gain == 0, "capped: 0");
// a disconnect and a rejoin in the same round: points and unlocks come back; in another slot too
e.Leave(3, 10);
Ok(e.At(3) == null, "slot empty after leave");
var (acc, restored) = e.Join(9, 111, "a", 20);
Ok(restored && acc.Points == 100 && acc.Unlocks.Contains("grenades"), "rejoin same round restores");
// a new round: unlocks end, points carry 30
Ok(e.NewRound(2) && !e.NewRound(2), "new round once per number");
Ok(e.At(9)!.Points == 30 && e.At(9)!.Unlocks.Count == 0, "round: carry 30, no unlocks");
// a rejoin after a round change: only the carry; after KEEP: nothing
e.Earn(9, "capture", 15, 100); e.Buy(9, "grenades", 20, 30);
e.Leave(9, 40); e.NewRound(3);
var (acc2, _) = e.Join(9, 111, "a", 50);
Ok(acc2.Points == Math.Min(25, 30) && acc2.Unlocks.Count == 0, "rejoin next round: carry only (" + acc2.Points + ")");
e.Leave(9, 60);
var (acc3, rs3) = e.Join(9, 111, "a", 60 + 901);
Ok(!rs3 && acc3.Points == 0, "rejoin after KEEP: fresh");
// a slot that changes hands: the newcomer starts at 0, the old one's account waits
e.Earn(9, "capture", 15, 100);
e.Join(9, 222, "b", 1000);
Ok(e.At(9)!.Points == 0, "slot changed hands: newcomer 0");
// life unlocks and grants (S3's earned pilot seat)
r.LifeUnlocks.Add("pilot"); r.GrantOn["capture"] = "pilot";
Ok(e.Earn(9, "capture", 15, 100).Granted == "pilot" && e.At(9)!.Unlocks.Contains("pilot"), "capture grants pilot");
Ok(e.Death(9) && !e.At(9)!.Unlocks.Contains("pilot"), "death ends the pilot seat");
Ok(!e.Death(9), "nothing more to take");
// (S3) the map's rules from hello: used while the server config leaves LifeUnlocks / GrantOn empty; the config wins when set
var eMap = new Economy(new EconomyRules());
eMap.NewRound(1); eMap.Join(5, 55, "m", 0);
Ok(eMap.Earn(5, "capture", 4, 100).Granted == "", "S3 no grant before the map's rules");
eMap.MapRules("pilot", "capture-pilot");
Ok(eMap.LifeUnlocks.Contains("pilot") && eMap.GrantOn["capture"] == "pilot", "S3 hello rules parsed");
Ok(eMap.Earn(5, "capture", 4, 100).Granted == "pilot", "S3 map rule: capture grants pilot");
Ok(eMap.Death(5) && !eMap.At(5)!.Unlocks.Contains("pilot"), "S3 map rule: death ends it");
eMap.MapRules("0", "0");
Ok(eMap.LifeUnlocks.Count == 0 && eMap.GrantOn.Count == 0, "S3 '0' = no rules");
eMap.MapRules("pilot", "capture-pilot.bad.-x.y-");
Ok(eMap.GrantOn.Count == 1, "S3 bad grant pairs ignored");
var rCfg = new EconomyRules(); rCfg.GrantOn["defend"] = "grenades"; var eCfg = new Economy(rCfg); eCfg.MapRules("pilot", "capture-pilot");
Ok(eCfg.GrantOn.Count == 1 && eCfg.GrantOn["defend"] == "grenades", "S3 server config wins over the map");
// (S2) the score-currency scale: kill 2, the catch-up remainder kept (five kills at x1.3 = 13, not 15), cap 30 / carry 6 by default
var eScale = new Economy(new EconomyRules());
Ok(eScale.Cap == 30 && eScale.Carry == 6, "S2 default cap 30 / carry 6 before the hello");
eScale.NewRound(1); eScale.Join(4, 77, "d", 0);
int gS2 = 0; for (int i = 0; i < 5; i++) gS2 += eScale.Earn(4, "kill", 2, 130).Gain;
Ok(gS2 == 13 && eScale.At(4)!.Points == 13 && eScale.At(4)!.Frac == 0, "S2 five 2-point kills at x1.3 pay 13 (" + gS2 + ")");
Ok(eScale.Earn(4, "assist", 1, 100).Gain == 1 && eScale.At(4)!.Frac == 0, "S2 assist 1 at x1");
Ok(eScale.Buy(4, "rifle", 10, 1) == BuyCode.Ok && eScale.At(4)!.Points == 4, "S2 rifle 10");
for (int i = 0; i < 10; i++) eScale.Earn(4, "capture", 4, 100);
Ok(eScale.At(4)!.Points == 30, "S2 cap 30");
eScale.NewRound(2);
Ok(eScale.At(4)!.Points == 6 && eScale.At(4)!.Unlocks.Count == 0, "S2 round: carry 6, the rifle gone");
// rate limit on buys
var r2 = new EconomyRules { BuysPer10s = 3 };
var e2 = new Economy(r2); e2.NewRound(1); e2.Join(0, 5, "c", 0);
int busy = 0; for (int i = 0; i < 6; i++) if (e2.Buy(0, "x" + i, 0, 1) == BuyCode.Busy) busy++;
Ok(busy == 3, "3 buys per 10 s, then busy (" + busy + ")");
Ok(e2.Buy(0, "y", 0, 12) == BuyCode.Ok, "after 10 s: ok");
// crates: one alive, 45 s cooldown
var e3 = new Economy(new EconomyRules()); e3.NewRound(1); e3.Join(1, 7, "d", 0);
Ok(e3.CrateAsk(1, 0).Ok, "first crate");
var (ok2, w2) = e3.CrateAsk(1, 10);
Ok(!ok2 && w2 == 35, "cooldown 35 s left (" + w2 + ")");
var (ok3, w3) = e3.CrateAsk(1, 50);
Ok(!ok3 && w3 == 0, "one alive: refused after the cooldown");
e3.CrateGone(1);
Ok(e3.CrateAsk(1, 51).Ok, "after it is gone: ok");
Ok(!e3.CrateAsk(2, 0).Ok, "no account: no crate");
// (S3) replace: refused inside the cooldown, granted after it with one alive still, and still one alive
Ok(!e3.CrateAsk(1, 60, true).Ok, "S3 replace inside the cooldown: refused");
Ok(e3.CrateAsk(1, 97, true).Ok && e3.CratesOf(1) == 1, "S3 replace after the cooldown: ok, one alive");
Ok(!e3.CrateAsk(1, 200).Ok, "S3 no replace flag: one alive refuses");
e3.NewRound(2);
Ok(e3.CrateAsk(1, 52).Ok, "a new round resets crates");

// ---- skin gate (ClothCrashGuard rules)
var g = new SkinGate { Grace = 0.2 };
// alive, but no player_spawn seen yet (the skin line came first, or the plugin loaded late): held for the grace, then set
Ok(g.Request(1, "m/a.vmdl", true, 100) == SkinGate.Verdict.Held, "alive, spawn not seen yet: held for the grace");
Ok(g.Take(1, true, 100.1, "") == "" && g.DueAt(1) is { } d0 && Math.Abs(d0 - 100.2) < 1e-9, "inside that grace: nothing, due at +grace");
Ok(g.Take(1, true, 100.25, "") == "m/a.vmdl", "take it after the grace");
g.Died(1);
Ok(g.Request(1, "m/b.vmdl", false, 101) == SkinGate.Verdict.Held, "dead: held");
Ok(g.Take(1, false, 101.5, "") == "", "still dead: nothing");
Ok(g.Request(1, "m/c.vmdl", false, 102) == SkinGate.Verdict.Held, "dead again: held, last wins");
g.Spawned(1, 103);
Ok(g.Take(1, true, 103.1, "") == "", "inside the grace: nothing");
Ok(g.DueAt(1) is { } d && Math.Abs(d - 103.2) < 1e-9, "due at spawn + grace");
Ok(g.Take(1, true, 103.25, "") == "m/c.vmdl", "after the grace: the last request");
Ok(g.Take(1, true, 104, "") == "", "applied once");
Ok(g.Request(1, "m/d.vmdl", true, 103.1) == SkinGate.Verdict.Held, "a request inside the grace is held");
g.Died(1); g.TeamChanged(1);
Ok(g.WantedOf(1) == "", "team change while dead clears it");
g.Spawned(1, 200);
Ok(g.Request(1, "m/e.vmdl", true, 201) == SkinGate.Verdict.SetNow && g.Take(1, true, 201, "m/e.vmdl") == "", "same model: no SetModel");
g.Died(1);
Ok(g.Request(1, "m/f.vmdl", true, 202) == SkinGate.Verdict.Held && g.Take(1, true, 202.25, "") == "m/f.vmdl", "alive by LifeState on a dead gate: held one grace, then set");
g.Died(1); g.NotDead(1);
Ok(g.Request(1, "m/g.vmdl", true, 203) == SkinGate.Verdict.SetNow, "a fake death seen through (NotDead): now, no new grace");
// the race the review found: the skin line is handled before the plugin's player_spawn handler (old order: set inside the grace)
var gr = new SkinGate { Grace = 0.2 };
gr.Spawned(4, 10); gr.Died(4);
Ok(gr.Request(4, "m/x.vmdl", true, 20) == SkinGate.Verdict.Held && gr.Take(4, true, 20.05, "") == "", "respawned, skin line before player_spawn: held");
gr.Spawned(4, 20.01);
Ok(gr.Take(4, true, 20.15, "") == "" && gr.Take(4, true, 20.25, "") == "m/x.vmdl", "then player_spawn: set after its grace");
// the invariant over a random walk: never a model handed out while dead or inside the grace
var rnd = new Random(5); var g2 = new SkinGate { Grace = 0.2 }; bool alive = true; double t = 0, spawnAt = -100; int bad = 0, set = 0;
for (int i = 0; i < 20000; i++)
{
    t += rnd.NextDouble() * 0.15;
    int k = rnd.Next(10);
    if (k == 0 && alive) { alive = false; g2.Died(0); }
    else if (k == 1 && !alive) { alive = true; spawnAt = t; if (rnd.Next(3) == 0) g2.Request(0, "m/" + rnd.Next(4) + ".vmdl", true, t); g2.Spawned(0, t); }
    else if (k < 6) g2.Request(0, "m/" + rnd.Next(4) + ".vmdl", alive, t);
    string m = g2.Take(0, alive, t, "");
    if (m.Length > 0) { set++; if (!alive || t - spawnAt < 0.2) bad++; }
}
Ok(bad == 0 && set > 100, "random walk: " + set + " sets, " + bad + " on a dead / fresh pawn");

Console.WriteLine($"MonsoonMode core tests: {pass} passed, {fail} failed");
return fail == 0 ? 0 : 1;
