// The skin rule (overhaul 6 S1 + S4): never SetModel a dead player pawn, nor one that spawned less than Grace seconds ago
// (create/serverplugins/ClothCrashGuard/README.md "Building it into your own plugin": rules 1-5). The map script asks for a model;
// this decides now or later. Pure code (no CounterStrikeSharp), unit tested by tests/. Keyed by slot; the plugin also compares the
// pawn's entity handle when it applies (an index can be reused).
namespace MonsoonMode.Core;

public sealed class SkinGate
{
    public double Grace = 0.2;          // seconds after a spawn (the README's tested 0.1 s, plus margin: S4 asks 0.2)
    private sealed class S { public bool Dead = true; public double SpawnAt = -1e9; public string Wanted = ""; public string Set = ""; }
    private readonly Dictionary<int, S> _s = new();
    public long HeldDead, HeldGrace, Applied, Same;

    private S Of(int slot) { if (!_s.TryGetValue(slot, out var s)) _s[slot] = s = new S(); return s; }

    public void Spawned(int slot, double now) { var s = Of(slot); s.Dead = false; s.SpawnAt = now; }
    // a fake death seen through (the next frame finds him alive): no new grace, only the hold ends
    public void NotDead(int slot) { var s = Of(slot); s.Dead = false; }
    public void Died(int slot) => Of(slot).Dead = true;
    // a team change while dead: a model asked for the old side must not follow him (README rule 4)
    public void TeamChanged(int slot) { var s = Of(slot); if (s.Dead) s.Wanted = ""; }
    public void Forget(int slot) => _s.Remove(slot);
    public void Reset() => _s.Clear();
    public string WantedOf(int slot) => _s.TryGetValue(slot, out var s) ? s.Wanted : "";

    public enum Verdict { SetNow, Held, Already }

    // a request. alive = the pawn's LifeState right now (the plugin reads it; a fake death event is caught here)
    public Verdict Request(int slot, string model, bool alive, double now)
    {
        var s = Of(slot);
        // alive by LifeState while the gate still says dead: a "fake" death (README rule 4) OR a spawn whose player_spawn has not run yet
        // (or a plugin loaded late). Which one is not known here, so it counts as a spawn now: held for the grace, then set (the cost of
        // a fake death is one grace's delay).
        if (alive && s.Dead) { s.Dead = false; s.SpawnAt = now; }
        if (!alive) s.Dead = true;
        s.Wanted = model;                                             // the last request wins
        if (s.Dead) { HeldDead++; return Verdict.Held; }
        if (now - s.SpawnAt < Grace) { HeldGrace++; return Verdict.Held; }
        return Verdict.SetNow;
    }

    // when to look again for a held request (null: nothing held / still dead)
    public double? DueAt(int slot)
    {
        if (!_s.TryGetValue(slot, out var s) || s.Wanted.Length == 0 || s.Dead) return null;
        return s.SpawnAt + Grace;
    }

    // the model to set now, or "" (nothing wanted, dead, in the grace). curModel = the pawn's model now (no SetModel for the same one)
    public string Take(int slot, bool alive, double now, string curModel)
    {
        if (!_s.TryGetValue(slot, out var s) || s.Wanted.Length == 0) return "";
        if (!alive) { s.Dead = true; return ""; }
        if (s.Dead || now - s.SpawnAt < Grace) return "";
        string m = s.Wanted; s.Wanted = "";
        if (m == curModel) { Same++; return ""; }
        s.Set = m; Applied++;
        return m;
    }
}
