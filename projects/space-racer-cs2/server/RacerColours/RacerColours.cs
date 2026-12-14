// Space / Neon / Depth Racer car colours for a server's shop: the server half of docs/SHOP_COLOURS.md (reference plugin).
// Keeps who owns and wears which colour (by SteamID64, in racer_colours.json next to the plugin, so on every map), tells the map,
// and gives the shop one console command:
//   css_racercolour give|take|wear <steamid64> <colour id|all>      css_racercolour list <steamid64>
// It works on any map (a purchase made elsewhere shows on the next racer). It sells nothing itself: prices and credits are the shop's.
// Only this plugin (the shop's command) changes what a car wears: the map's !shade picks nothing while the colours are locked, and a
// pick an older map (v0.7.3) still reports is undone by sending the player's stored colours again.
using System.Text.Json;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Admin;
using CounterStrikeSharp.API.Modules.Commands;
using CounterStrikeSharp.API.Modules.Timers;
using Microsoft.Extensions.Logging;

namespace RacerColours;

public class Account
{
    public HashSet<string> Own { get; set; } = new();
    public string WearT { get; set; } = "t";
    public string WearCt { get; set; } = "ct";
}

public class RacerColoursPlugin : BasePlugin
{
    public override string ModuleName => "Racer car colours";
    public override string ModuleVersion => "1.1.0";
    public override string ModuleDescription => "Shop colours for mg_space_racer, mg_neon_racer and mg_depth_racer";

    // map contract (skink52's map scripts depend on these names)
    private const string ScriptName = "spr_script";
    private const string Word = "sprcolour";
    private static readonly string[] Paid =
    {
        "t_red", "t_crimson", "t_coral", "t_rose", "t_maroon",
        "ct_navy", "ct_cyan", "ct_teal", "ct_indigo", "ct_ice",
    };
    private static bool IsPaid(string id) => Array.IndexOf(Paid, id) >= 0;
    private static bool IsColour(string id) => id is "t" or "ct" || IsPaid(id);
    private static bool IsT(string id) => id == "t" || id.StartsWith("t_", StringComparison.Ordinal);

    private Dictionary<ulong, Account> _db = new();
    private bool _dirty;
    private string DbPath => Path.Combine(ModuleDirectory, "racer_colours.json");

    public override void Load(bool hotReload)
    {
        if (File.Exists(DbPath)) _db = JsonSerializer.Deserialize<Dictionary<ulong, Account>>(File.ReadAllText(DbPath)) ?? new();
        // the map talks through echo lines in the server console: "echo sprcolour <slot> <op> [id]"
        AddCommandListener("echo", (caller, cmd) =>
        {
            if (caller == null && cmd.ArgCount >= 4 && cmd.GetArg(1) == Word)
                OnMapLine(cmd.GetArg(2), cmd.GetArg(3), cmd.ArgCount > 4 ? cmd.GetArg(4) : "");
            return HookResult.Continue;
        }, HookMode.Pre);
        // hello covers the map load; this covers a plugin loaded or reloaded later
        RegisterEventHandler<EventRoundStart>((_, _) => { Lock(); return HookResult.Continue; });
        AddTimer(15f, Save, TimerFlags.REPEAT);
        AddCommand("css_racercolour", "give|take|wear|list <steamid64> [colour id|all]", OnCommand);
        if (hotReload) Lock();
    }

    public override void Unload(bool hotReload) => Save();

    private void Save()
    {
        if (!_dirty) return;
        string tmp = DbPath + ".tmp";
        File.WriteAllText(tmp, JsonSerializer.Serialize(_db));
        File.Move(tmp, DbPath, true);
        _dirty = false;
    }

    // ------------------------------------------------------------ server -> map
    private static CEntityInstance? Script() =>
        Utilities.FindAllEntitiesByDesignerName<CEntityInstance>("point_script").FirstOrDefault(e => e.IsValid && e.Entity?.Name == ScriptName);

    private static void Lock() => Script()?.AcceptInput("RunScriptInput", null, null, "colour_lock");

    // the player's pawn is the activator: that is how the map knows who it is about
    private static void Send(CCSPlayerController p, IEnumerable<string> inputs)
    {
        var script = Script();
        var pawn = p.PlayerPawn.Value;
        if (script == null || pawn == null || !pawn.IsValid) return;
        foreach (var i in inputs) script.AcceptInput("RunScriptInput", pawn, null, i);
    }

    private void Sync(CCSPlayerController p)
    {
        var a = _db.GetValueOrDefault(p.SteamID) ?? new Account();
        var inputs = new List<string> { "colour_reset" };
        inputs.AddRange(a.Own.Where(IsPaid).Select(id => "colour_own_" + id));
        if (a.Own.Contains(a.WearT)) inputs.Add("colour_wear_" + a.WearT);
        if (a.Own.Contains(a.WearCt)) inputs.Add("colour_wear_" + a.WearCt);
        Send(p, inputs);
    }

    // ------------------------------------------------------------ map -> server
    private void OnMapLine(string slotText, string op, string id)
    {
        if (op == "hello") { Server.NextFrame(Lock); return; }
        if (!int.TryParse(slotText, out int slot) || slot < 0 || slot > 63) return;
        Server.NextFrame(() =>
        {
            var p = Utilities.GetPlayerFromSlot(slot);
            // not authenticated yet: the map asks again in 5 s
            if (p is not { IsValid: true, IsBot: false, IsHLTV: false } || p.AuthorizedSteamID == null) return;
            switch (op)
            {
                case "want": Sync(p); break;
                // a v0.7.3 map changed the colour itself on !shade: the shop decides, so put back what it says
                case "wear": Sync(p); break;
                // !shade while locked ("locked <id>" from a v0.7.3 map): the place to open your shop's colour menu
                case "shop":
                case "locked":
                    p.PrintToChat(" [Racer] Car colours are sold and equipped in the !shop");
                    break;
            }
        });
    }

    private void SetWear(Account a, string id)
    {
        if (!IsColour(id) || (IsPaid(id) && !a.Own.Contains(id))) return;
        if (IsT(id)) a.WearT = id; else a.WearCt = id;
        _dirty = true;
    }

    // ------------------------------------------------------------ the shop's command
    private void OnCommand(CCSPlayerController? caller, CommandInfo cmd)
    {
        if (caller != null && !AdminManager.PlayerHasPermissions(caller, "@css/root")) return;
        string op = cmd.ArgCount > 1 ? cmd.GetArg(1) : "", id = cmd.ArgCount > 3 ? cmd.GetArg(3).ToLowerInvariant() : "";
        if (cmd.ArgCount < 3 || !ulong.TryParse(cmd.GetArg(2), out ulong steam) || op is not ("give" or "take" or "wear" or "list")
            || (op != "list" && !IsColour(id) && !(id == "all" && op != "wear")))
        {
            cmd.ReplyToCommand("css_racercolour give|take|wear <steamid64> <" + string.Join("|", Paid) + "|all>, or list <steamid64>");
            return;
        }
        if (!_db.TryGetValue(steam, out var a)) a = new Account();
        var ids = id == "all" ? Paid : new[] { id };
        if (op == "give")
            foreach (var c in ids.Where(IsPaid))
            {
                a.Own.Add(c);
                if (id != "all") SetWear(a, c);   // one colour bought: wear it
            }
        if (op == "take")
            foreach (var c in ids)
            {
                a.Own.Remove(c);
                if (a.WearT == c) a.WearT = "t";
                if (a.WearCt == c) a.WearCt = "ct";
            }
        if (op == "wear") SetWear(a, id);
        if (op != "list")
        {
            _db[steam] = a;
            _dirty = true;
            Save();
            var p = Utilities.GetPlayers().FirstOrDefault(x => x is { IsValid: true, IsBot: false } && x.AuthorizedSteamID?.SteamId64 == steam);
            if (p != null) Sync(p);
        }
        string state = $"{steam} owns [{string.Join(' ', a.Own)}], wears {a.WearT} / {a.WearCt}";
        Logger.LogInformation("{Op} {Id}: {State}", op, id, state);
        cmd.ReplyToCommand(state);
    }
}
