// MAP CONTRACT: the mg_monsoon map script (projects/monsoon-cs2 src/27_server.js) depends on every name and format in this file.
// docs/SCRIPT.md "Server plugin bridge" is the contract; change both sides together, add fields at the end, never rename.
//
// Pure code (no CounterStrikeSharp): the line parser and the payload writer, unit tested by tests/ with dotnet.
namespace MonsoonMode.Core;

public static class Protocol
{
    public const int Version = 1;
    public const string Command = "mv_evt";          // map -> plugin: `echo mv_evt <slot> <op> [args...]`
    public const string ScriptName = "mv_script";     // the map's point_script
    public const string InputOn = "mv_srv_on";        // plugin -> map: "the plugin is here" (payload on.<protocol>.<version>)
    public const string InputMail = "mv_srv";         // plugin -> map: one payload (the mailbox's targetname)
    public const string MailPrefix = "mv_mail.";      // the payload entity's targetname = MailPrefix + <seq> + "." + payload (MailName)
    public const int SeqWrap = 1000000;               // the sequence number runs 1 .. SeqWrap-1, then 1 again

    // Ops the map sends. Slot -1 = about the map, not a player.
    public static readonly HashSet<string> Ops = new(StringComparer.Ordinal)
    {
        "hello",   // -1 hello <protocol> <version> <cap> <carry> <keep>: the script is up (activate, round start, until answered)
        "sync",    // -1 sync: send every player's state again (a script reload)
        "round",   // -1 round <n>: a new round of the script (CS2's or its own restart): unlocks end, points carry
        "join",    // <slot> join: a new player in that slot (the plugin answers his state; a rejoin gets his points back)
        "earn",    // <slot> earn <why> <base> <mult100>: points for a kill / assist / capture ... (base from the map's CONFIG.REQ)
        "buy",     // <slot> buy <id> <cost>: requisition an upgrade (the map's cost; the plugin's Costs win)
        "skin",    // <slot> skin <model.vmdl>: the model this player should wear (the plugin sets it only on a living pawn)
        "crate",   // <slot> crate: may he put down an ammo crate now? (one alive per player, a cooldown)
        "crategone", // <slot> crategone: his crate is gone (used up, destroyed, round over)
        "ping",    // -1 ping: are you still there? (every few seconds in server mode; the plugin answers p1, no answer = lost)
        "nomail",  // -1 nomail: an input came but the script could not read its payload entity (the plugin tries MailMode rename)
    };

    public sealed record MapLine(int Slot, string Op, string[] Args)
    {
        public string Arg(int i) => i < Args.Length ? Args[i] : "";
        public int Int(int i, int dflt = 0) => int.TryParse(Arg(i), out int v) ? v : dflt;
    }

    // words = the echo's arguments AFTER "mv_evt" (slot op args...). null: not a valid line.
    public static MapLine? Parse(IReadOnlyList<string> words)
    {
        if (words.Count < 2) return null;
        if (!int.TryParse(words[0], out int slot) || slot < -1 || slot > 63) return null;
        string op = words[1].ToLowerInvariant();
        if (!Ops.Contains(op)) return null;
        var args = words.Skip(2).Take(8).Select(a => a.Length > 200 ? a[..200] : a).ToArray();
        bool mapOp = op is "hello" or "sync" or "round" or "ping" or "nomail";
        if (slot < 0 && !mapOp) return null;
        if (slot >= 0 && mapOp) return null;
        return new MapLine(slot, op, args);
    }

    // a word for a payload field: [a-z0-9] only (ids, reasons); empty -> "0"
    public static string Word(string s, int max = 24)
    {
        var w = new string((s ?? "").ToLowerInvariant().Where(ch => ch is >= 'a' and <= 'z' or >= '0' and <= '9').Take(max).ToArray());
        return w.Length == 0 ? "0" : w;
    }

    // a model path the plugin will set: models/... .vmdl, path characters only
    public static bool ModelOk(string m) =>
        !string.IsNullOrEmpty(m) && m.Length <= 200 && m.EndsWith(".vmdl", StringComparison.Ordinal) && !m.Contains("..") &&
        m.All(ch => ch is >= 'a' and <= 'z' or >= 'A' and <= 'Z' or >= '0' and <= '9' or '_' or '/' or '.' or '-');

    // ---------------------------------------------------------------- payloads (plugin -> map), fields joined by '.'
    // on.<protocol>.<version>.<flags>: "1.0.0" -> on.1.1x0x0.1; flags bit 1 = the plugin sets the skins (the map stops calling SetModel)
    public const int FlagSkins = 1;
    public static string On(string pluginVersion, int flags) => $"on.{Version}.{Word(pluginVersion.Replace('.', 'x'))}.{Math.Max(0, flags)}";
    // s1.<slot>.<points>.<unlock ids joined by '-' or 0>.<gain>.<why>
    public static string State(int slot, int points, IEnumerable<string> unlocks, int gain, string why)
    {
        var ids = unlocks.Select(u => Word(u)).Where(u => u != "0").OrderBy(u => u, StringComparer.Ordinal).ToList();
        return $"s1.{slot}.{Math.Max(0, points)}.{(ids.Count == 0 ? "0" : string.Join("-", ids))}.{Math.Max(0, gain)}.{Word(why)}";
    }
    // the payload entity's name: the sequence number lets the script drop a payload it already read (an input that brings no entity
    // makes it look the mailbox up, and a spawned one lives 0.5 s)
    public static string MailName(int seq, string payload) => $"{MailPrefix}{seq}.{payload}";
    // b1.<slot>.<id>.<code>.<cost> (BuyCode; cost = the price the plugin charged or asked, -1 unknown)
    public static string Buy(int slot, string id, BuyCode code, int cost = -1) => $"b1.{slot}.{Word(id)}.{(int)code}.{cost}";
    // c1.<id>-<cost>... : the prices this server sets (Economy.Costs; the map's own for the rest), or c1.0
    public static string Costs(IReadOnlyDictionary<string, int> costs)
    {
        var l = costs.Where(kv => kv.Value >= 0).OrderBy(kv => kv.Key, StringComparer.Ordinal).Select(kv => Word(kv.Key) + "-" + kv.Value).ToList();
        return "c1." + (l.Count == 0 ? "0" : string.Join(".", l));
    }
    // p1.<n>: the answer to ping (n = the plugin's payload count, for the log)
    public static string Pong(long n) => $"p1.{Math.Max(0, n)}";
    // l1.<class>-<limit>... : class limits per side the server sets (0 = none: the map's own)
    public static string Limits(IReadOnlyDictionary<string, int> limits)
    {
        var l = limits.Where(kv => kv.Value > 0).OrderBy(kv => kv.Key, StringComparer.Ordinal).Select(kv => Word(kv.Key) + "-" + kv.Value).ToList();
        return "l1." + (l.Count == 0 ? "0" : string.Join(".", l));
    }
    // k1.<slot>.<ok 0/1>.<seconds to wait>
    public static string Crate(int slot, bool ok, int wait) => $"k1.{slot}.{(ok ? 1 : 0)}.{Math.Max(0, wait)}";
    // m1.<slot>.<1 set now | 0 held until he is alive>
    public static string Skin(int slot, bool applied) => $"m1.{slot}.{(applied ? 1 : 0)}";
}

public enum BuyCode { Ok = 0, Points = 1, Unknown = 2, Owned = 3, Closed = 4, NotHuman = 5, Busy = 6 }
