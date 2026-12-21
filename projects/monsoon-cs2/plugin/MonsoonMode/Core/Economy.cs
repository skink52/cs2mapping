// The score / currency ledger, the round's unlocks and the ammo-crate rule: pure code (no CounterStrikeSharp), unit tested by tests/.
// Times are seconds on any clock the caller uses (Server.CurrentTime in the plugin). Humans only: the map keeps bots' points itself.
namespace MonsoonMode.Core;

public sealed class Account
{
    public int Points;
    public int Frac;               // (S2) the catch-up multiplier's remainder, hundredths of a point (x1.3 on a 2-point kill pays 2, 3, 2, 3 ...)
    public readonly HashSet<string> Unlocks = new(StringComparer.Ordinal);
    public int Round;              // the script round the unlocks belong to
    public double LeftAt = -1;     // when he disconnected (-1: here)
    public string Name = "";
}

public sealed class EconomyRules
{
    // 0 = the map's value (the script sends its CONFIG.REQ numbers in `hello`)
    public int Cap { get; set; }
    public int Carry { get; set; }
    public int KeepSeconds { get; set; }
    // points per event, by the map's reason word (kill, assist, capture, defend, heli, gun, fo, repair, resupply ...); absent = the map's base
    public Dictionary<string, int> Rates { get; set; } = new();
    // unlock id -> cost; absent = the map's cost from the buy request
    public Dictionary<string, int> Costs { get; set; } = new();
    // unlocks that end with the life (a death clears them), e.g. an earned pilot seat; the rest last the round
    public List<string> LifeUnlocks { get; set; } = new();
    // reason word -> unlock granted free when he earns for that reason (e.g. "capture" -> "pilot"); empty = none
    public Dictionary<string, string> GrantOn { get; set; } = new();
    public int CrateCooldown { get; set; } = 45;
    public int CratesAlive { get; set; } = 1;
    public int BuysPer10s { get; set; } = 10;
}

public sealed class Economy
{
    public EconomyRules Rules;
    public int MapCap = 30, MapCarry = 6, MapKeep = 900;      // (S2 scale) until the map's hello says its own
    // (S3) the map's own life-unlock and grant rules (hello arguments 5 and 6), used while Rules.LifeUnlocks / Rules.GrantOn are empty
    public List<string> MapLife = new();
    public Dictionary<string, string> MapGrant = new();
    public int Round { get; private set; } = -1;
    private readonly Dictionary<ulong, Account> _byId = new();
    private readonly Dictionary<int, ulong> _slotId = new();
    private readonly Dictionary<int, double> _crateAt = new();     // slot -> time of his last crate
    private readonly Dictionary<int, int> _crates = new();         // slot -> crates alive
    private readonly Dictionary<int, Queue<double>> _ops = new();  // slot -> times of his last buys / crate asks (rate limit)
    public long Earned, Spent, Denied, Restored, Granted;

    public Economy(EconomyRules rules) { Rules = rules; }

    public int Cap => Rules.Cap > 0 ? Rules.Cap : MapCap;
    public int Carry => Rules.Carry > 0 ? Rules.Carry : MapCarry;
    public int Keep => Rules.KeepSeconds > 0 ? Rules.KeepSeconds : MapKeep;
    public IReadOnlyList<string> LifeUnlocks => Rules.LifeUnlocks.Count > 0 ? Rules.LifeUnlocks : MapLife;
    public IReadOnlyDictionary<string, string> GrantOn => Rules.GrantOn.Count > 0 ? Rules.GrantOn : MapGrant;

    // (S3) hello argument 5 "pilot-x" (ids joined by '-', "0" = none) and 6 "capture-pilot.defend-x" (reason-id pairs joined by '.')
    public void MapRules(string life, string grant)
    {
        MapLife = string.IsNullOrEmpty(life) || life == "0" ? new() : life.Split('-', StringSplitOptions.RemoveEmptyEntries).Select(x => Protocol.Word(x)).Where(x => x != "0").ToList();
        MapGrant = new();
        if (!string.IsNullOrEmpty(grant) && grant != "0")
            foreach (var pair in grant.Split('.', StringSplitOptions.RemoveEmptyEntries))
            { var kv = pair.Split('-'); if (kv.Length == 2 && kv[0].Length > 0 && kv[1].Length > 0) MapGrant[Protocol.Word(kv[0])] = Protocol.Word(kv[1]); }
    }

    public void Reset() { _byId.Clear(); _slotId.Clear(); _crateAt.Clear(); _crates.Clear(); _ops.Clear(); Round = -1; }
    public int Accounts => _byId.Count;
    public IEnumerable<int> Slots => _slotId.Keys;
    public Account? At(int slot) => _slotId.TryGetValue(slot, out var id) && _byId.TryGetValue(id, out var a) ? a : null;
    public ulong IdAt(int slot) => _slotId.TryGetValue(slot, out var id) ? id : 0;

    // a player in a slot (a join, or the first event from a slot not seen yet). A rejoin within Keep seconds gets his account back:
    // the same round keeps the unlocks, a later one only the carried points. Returns (account, restored).
    public (Account Acc, bool Restored) Join(int slot, ulong id, string name, double now)
    {
        if (_slotId.TryGetValue(slot, out var old) && old != id) Leave(slot, now);
        foreach (var kv in _slotId.Where(kv => kv.Value == id && kv.Key != slot).ToList()) _slotId.Remove(kv.Key);   // he moved slots
        _slotId[slot] = id;
        _crates.Remove(slot); _crateAt.Remove(slot); _ops.Remove(slot);
        bool restored = false;
        if (_byId.TryGetValue(id, out var a))
        {
            if (a.LeftAt >= 0)
            {
                if (now - a.LeftAt > Keep) { a = new Account(); _byId[id] = a; }
                else { restored = a.Points > 0 || a.Unlocks.Count > 0; if (restored) Restored++; }
            }
        }
        else { a = new Account(); _byId[id] = a; }
        a.LeftAt = -1; a.Name = name;
        if (a.Round != Round) RoundOver(a);
        return (a, restored);
    }

    public void Leave(int slot, double now)
    {
        if (!_slotId.Remove(slot, out var id)) return;
        if (_byId.TryGetValue(id, out var a)) a.LeftAt = now;
        _crates.Remove(slot); _ops.Remove(slot);
        Prune(now);
    }

    public void Prune(double now)
    {
        foreach (var kv in _byId.Where(kv => kv.Value.LeftAt >= 0 && now - kv.Value.LeftAt > Keep).ToList()) _byId.Remove(kv.Key);
    }

    private void RoundOver(Account a) { a.Unlocks.Clear(); a.Points = Math.Min(a.Points, Carry); a.Round = Round; }

    // the script's round number: a new one ends every unlock and carries the points (idempotent for the same number)
    public bool NewRound(int n)
    {
        if (n == Round) return false;
        Round = n;
        foreach (var a in _byId.Values) RoundOver(a);
        _crates.Clear(); _crateAt.Clear();
        return true;
    }

    public int RateFor(string why, int mapBase) => Rules.Rates.TryGetValue(why, out var r) ? r : mapBase;

    // points for an event: rate (the plugin's or the map's) x the map's catch-up multiplier, up to the cap. Returns the gain (0 if capped)
    // and the unlock granted for that reason (GrantOn), if any.
    public (int Gain, string Granted) Earn(int slot, string why, int mapBase, int mult100)
    {
        var a = At(slot); if (a == null) return (0, "");
        int rate = RateFor(why, mapBase);
        if (rate <= 0) return (0, "");
        int m = mult100 is >= 50 and <= 300 ? mult100 : 100;
        // (S2) the same sum as the map's reqEarn: rate x multiplier in hundredths plus the kept remainder; whole points paid, the rest kept
        long sum = (long)rate * m + a.Frac;
        int want = (int)(sum / 100);
        a.Frac = (int)(sum % 100);
        int before = a.Points;
        a.Points = Math.Min(Cap, a.Points + want);
        int gain = a.Points - before;
        Earned += gain;
        string granted = "";
        if (GrantOn.TryGetValue(why, out var g) && !string.IsNullOrEmpty(g) && a.Unlocks.Add(g)) { granted = g; Granted++; }
        return (gain, granted);
    }

    private bool RateOk(int slot, double now)
    {
        if (!_ops.TryGetValue(slot, out var q)) _ops[slot] = q = new Queue<double>();
        while (q.Count > 0 && now - q.Peek() > 10) q.Dequeue();
        if (q.Count >= Math.Max(1, Rules.BuysPer10s)) return false;
        q.Enqueue(now);
        return true;
    }

    public int CostOf(string id, int mapCost) => Rules.Costs.TryGetValue(id, out var c) ? c : mapCost;

    public BuyCode Buy(int slot, string id, int mapCost, double now)
    {
        var a = At(slot); if (a == null) { Denied++; return BuyCode.NotHuman; }
        if (id.Length == 0 || id == "0") { Denied++; return BuyCode.Unknown; }
        if (a.Unlocks.Contains(id)) return BuyCode.Owned;
        if (!RateOk(slot, now)) { Denied++; return BuyCode.Busy; }
        int cost = CostOf(id, mapCost);
        if (cost < 0) { Denied++; return BuyCode.Closed; }
        if (a.Points < cost) { Denied++; return BuyCode.Points; }
        a.Points -= cost; a.Unlocks.Add(id); Spent += cost;
        return BuyCode.Ok;
    }

    // a death: unlocks that last one life end. Returns true when something was taken.
    public bool Death(int slot)
    {
        var a = At(slot); if (a == null) return false;
        bool changed = false;
        foreach (var u in LifeUnlocks) changed |= a.Unlocks.Remove(u);
        return changed;
    }

    // an ammo crate: at most CratesAlive alive, and CrateCooldown seconds between two. Returns (ok, seconds to wait).
    // (S3) replace: the map puts the new crate in place of his oldest one (still CratesAlive at most): granted once the cooldown is over
    public (bool Ok, int Wait) CrateAsk(int slot, double now, bool replace = false)
    {
        if (At(slot) == null) return (false, 0);
        if (!RateOk(slot, now)) return (false, 1);
        int alive = _crates.TryGetValue(slot, out var n) ? n : 0;
        if (_crateAt.TryGetValue(slot, out var t) && now - t < Rules.CrateCooldown) return (false, (int)Math.Ceiling(Rules.CrateCooldown - (now - t)));
        if (alive >= Math.Max(1, Rules.CratesAlive) && !replace) return (false, 0);
        if (alive >= Math.Max(1, Rules.CratesAlive)) alive--;           // the replaced one is gone
        _crates[slot] = alive + 1; _crateAt[slot] = now;
        return (true, 0);
    }

    public void CrateGone(int slot) { if (_crates.TryGetValue(slot, out var n)) { if (n <= 1) _crates.Remove(slot); else _crates[slot] = n - 1; } }
    public int CratesOf(int slot) => _crates.TryGetValue(slot, out var n) ? n : 0;
}
