// MonsoonMode: the CounterStrikeSharp half of mg_monsoon (overhaul 6, track S1). The map script keeps the per-tick world (helicopters,
// artillery, flags, AI, HUD); this plugin keeps the per-player and economy state the script used to carry: the score currency
// (requisition points), the round's unlocks, the server's class / pilot limits, the ammo-crate rule, and the skin rule (models set only
// on a living pawn). Private use: skink52's server or a local one. Contract: docs/SCRIPT.md "Server plugin bridge" (MAP CONTRACT).
//
// map -> plugin: `echo mv_evt <slot> <op> [args]` (echo is on Valve's Workshop allow list; the line also prints in the console)
// plugin -> map: RunScriptInput mv_srv_on / mv_srv on the point_script mv_script; the payload is the targetname of an info_target
//                ("mv_mail.<payload>") given as both the activator and the caller of the input.
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Core.Attributes.Registration;
using CounterStrikeSharp.API.Modules.Commands;
using CounterStrikeSharp.API.Modules.Timers;
using CounterStrikeSharp.API.Modules.Utils;
using Microsoft.Extensions.Logging;
using MonsoonMode.Core;

namespace MonsoonMode;

public class MonsoonModePlugin : BasePlugin, IPluginConfig<MonsoonConfig>
{
    public override string ModuleName => "MonsoonMode";
    public override string ModuleVersion => "1.0.0";
    public override string ModuleAuthor => "skink52";
    public override string ModuleDescription => "mg_monsoon server half: score currency, unlocks, class limits, ammo crates, skin rule";

    public MonsoonConfig Config { get; set; } = new();
    private Economy _eco = new(new EconomyRules());
    private readonly SkinGate _skins = new();
    private CEntityInstance? _script;
    private CBaseEntity? _mailbox;                 // MailMode "rename"
    private bool _mapOn;                           // the map said hello on this map
    private bool _mapAllowed;
    private int _mapProto;
    private long _lines, _bad, _sent, _skinSet, _skinHeld, _newPawn, _pings, _noMail;
    private int _seq;                              // the payload sequence number (Protocol.MailName)
    private string _mailMode = "spawn";            // Config.MailMode; "nomail" from the map moves spawn -> rename for this load
    private readonly Dictionary<int, uint> _pawnHandle = new();   // slot -> the pawn's entity handle at the last request / spawn

    public void OnConfigParsed(MonsoonConfig config)
    {
        Config = config;
        _eco = new Economy(config.Economy) { MapCap = _eco.MapCap, MapCarry = _eco.MapCarry, MapKeep = _eco.MapKeep };
        _skins.Grace = Math.Max(0f, config.SkinGraceSeconds);
    }

    public override void Load(bool hotReload)
    {
        _eco.Rules = Config.Economy;
        _mailMode = Config.MailMode.Equals("rename", StringComparison.OrdinalIgnoreCase) ? "rename" : "spawn";
        _skins.Grace = Math.Max(0f, Config.SkinGraceSeconds);
        AddCommandListener("echo", (caller, cmd) =>
        {
            if (caller == null && cmd.ArgCount >= 2 && cmd.GetArg(1) == Protocol.Command)
            {
                OnLine(cmd, 2);
                if (Config.EchoQuiet && !Config.LogEach) return HookResult.Handled;    // ours: not printed (64 players earn a line a second)
            }
            return HookResult.Continue;
        }, HookMode.Pre);
        // the plain command, for a map that is not filtered (a local, non-Workshop build); never from a player
        AddCommand(Protocol.Command, "mg_monsoon map script -> MonsoonMode", (caller, cmd) => { if (caller == null) OnLine(cmd, 1); });

        RegisterListener<Listeners.OnMapStart>(map =>
        {
            _eco.Reset(); _skins.Reset(); _pawnHandle.Clear(); _script = null; _mailbox = null; _mapOn = false;
            _mapAllowed = MapAllowed(map);
            // a plugin loaded after the script (hot reload): tell the script we're here once the map has settled
            AddTimer(5.0f, () => { if (!_mapOn && _mapAllowed && Script() != null) SendOn("map start"); }, TimerFlags.STOP_ON_MAPCHANGE);
        });
        RegisterEventHandler<EventPlayerSpawn>((e, _) =>
        {
            if (e.Userid is not { IsValid: true } c) return HookResult.Continue;
            int slot = c.Slot;
            _skins.Spawned(slot, Server.CurrentTime);
            var sp = Pawn(slot); if (sp != null) _pawnHandle[slot] = sp.EntityHandle.Raw;
            AddTimer((float)Math.Max(_skins.Grace, 0.016) + 0.02f, () => FlushSkin(slot), TimerFlags.STOP_ON_MAPCHANGE);
            return HookResult.Continue;
        });
        RegisterEventHandler<EventPlayerDeath>((e, _) =>
        {
            if (e.Userid is not { IsValid: true } c) return HookResult.Continue;
            int slot = c.Slot;
            _skins.Died(slot);
            // a "fake death" (kill feed only): the next frame sees him alive and stops holding
            Server.NextFrame(() => { var p = Pawn(slot); if (p != null && Alive(p)) _skins.NotDead(slot); });
            if (_mapOn && _eco.Death(slot)) SendState(slot, 0, "death");
            return HookResult.Continue;
        }, HookMode.Pre);
        RegisterEventHandler<EventPlayerTeam>((e, _) =>
        {
            if (e.Userid is { IsValid: true } c) _skins.TeamChanged(c.Slot);
            return HookResult.Continue;
        }, HookMode.Pre);
        RegisterListener<Listeners.OnClientDisconnect>(slot =>
        {
            _eco.Leave(slot, Server.CurrentTime); _skins.Forget(slot); _pawnHandle.Remove(slot);
        });
        if (hotReload) { _mapAllowed = MapAllowed(Server.MapName); if (_mapAllowed && Script() != null) Server.NextFrame(() => SendOn("hot reload")); }
        Logger.LogInformation("MonsoonMode {V} loaded (protocol {P}, mail {M}, skins {S}, grace {G} s)", ModuleVersion, Protocol.Version, _mailMode, Config.Skins, _skins.Grace);
    }

    private bool MapAllowed(string map)
    {
        if (!Config.Enabled) return false;
        if (Config.Maps.Count == 0) return true;
        return Config.Maps.Any(m => m.EndsWith('*') ? map.StartsWith(m[..^1], StringComparison.OrdinalIgnoreCase) : string.Equals(map, m, StringComparison.OrdinalIgnoreCase));
    }

    // ---------------------------------------------------------------- map -> plugin
    private void OnLine(CommandInfo cmd, int first)
    {
        _lines++;
        var words = Enumerable.Range(first, Math.Max(0, cmd.ArgCount - first)).Select(cmd.GetArg).ToList();
        var line = Protocol.Parse(words);
        if (line == null) { _bad++; if (_bad <= 20) Logger.LogWarning("mv_evt: bad line '{L}'", cmd.ArgString); return; }
        if (!_mapAllowed) { _mapAllowed = MapAllowed(Server.MapName); if (!_mapAllowed) return; }
        if (Config.LogEach) Logger.LogInformation("mv_evt {S} {Op} {A}", line.Slot, line.Op, string.Join(' ', line.Args));
        try { Apply(line); }
        catch (Exception x) { Logger.LogError(x, "mv_evt {Op} failed", line.Op); }
    }

    private void Apply(Protocol.MapLine l)
    {
        double now = Server.CurrentTime;
        switch (l.Op)
        {
            case "hello":
                _mapProto = l.Int(0, 1);
                if (l.Int(2) > 0) _eco.MapCap = l.Int(2);
                if (l.Int(3) > 0) _eco.MapCarry = l.Int(3);
                if (l.Int(4) > 0) _eco.MapKeep = l.Int(4);
                if (l.Args.Length > 5) _eco.MapRules(l.Arg(5), l.Args.Length > 6 ? l.Arg(6) : "");     // (S3) pilot seat: life + capture grant
                if (_mapProto != Protocol.Version) Logger.LogWarning("MonsoonMode: the map speaks protocol {M}, this plugin {P}", _mapProto, Protocol.Version);
                Logger.LogInformation("MonsoonMode: map script hello on {Map} (protocol {P}, script {V}, cap {C}, carry {K}, keep {Kp})", Server.MapName, _mapProto, l.Arg(1), _eco.Cap, _eco.Carry, _eco.Keep);
                _script = null;
                SendOn("hello");
                return;
            case "sync":
                SendAll("sync");
                return;
            case "ping":
                _pings++;
                Send(Protocol.Pong(_sent));
                return;
            case "nomail":
                _noMail++;
                if (_mailMode == "spawn")
                {
                    Logger.LogWarning("MonsoonMode: the map script cannot read the spawned payload entity: trying MailMode rename (set it in the config to keep it)");
                    _mailMode = "rename";
                    SendOn("nomail");
                }
                else if (_noMail <= 3) Logger.LogError("MonsoonMode: the map script cannot read the payload in MailMode rename either: the map runs on its own (docs/SCRIPT.md \"Server plugin bridge\")");
                return;
            case "round":
                if (_eco.NewRound(l.Int(0))) { foreach (var s in _eco.Slots.ToList()) SendState(s, 0, "round"); }
                return;
        }
        var c = Utilities.GetPlayerFromSlot(l.Slot);
        if (c == null || !c.IsValid || c.IsHLTV) return;
        // the skin rule is for every pawn (a bot's model set on its corpse crashes clients as well)
        if (l.Op == "skin") { if (Config.Skins) AskSkin(c, l.Arg(0)); return; }
        if (c.IsBot || c.SteamID == 0) return;     // the economy is humans only: the map keeps bots' points itself
        if (_eco.IdAt(l.Slot) != c.SteamID) { var (_, restored) = _eco.Join(l.Slot, c.SteamID, c.PlayerName, now); if (restored) Logger.LogInformation("MonsoonMode: {N} back: {P} points", c.PlayerName, _eco.At(l.Slot)!.Points); }
        switch (l.Op)
        {
            case "join":
                SendState(l.Slot, 0, "join");
                break;
            case "earn":
            {
                string why = Protocol.Word(l.Arg(0));
                var (gain, granted) = _eco.Earn(l.Slot, why, l.Int(1), l.Int(2, 100));
                SendState(l.Slot, gain, why);
                if (granted.Length > 0) Logger.LogInformation("MonsoonMode: {N} granted {U} ({W})", c.PlayerName, granted, why);
                break;
            }
            case "buy":
            {
                string id = Protocol.Word(l.Arg(0));
                var code = _eco.Buy(l.Slot, id, l.Int(1, -1), now);
                Send(Protocol.Buy(l.Slot, id, code, _eco.CostOf(id, l.Int(1, -1))));
                SendState(l.Slot, 0, "buy");
                Logger.LogInformation("MonsoonMode: {N} buys {U}: {C} ({P} left)", c.PlayerName, id, code, _eco.At(l.Slot)?.Points ?? 0);
                break;
            }
            case "crate":
            {
                var (ok, wait) = _eco.CrateAsk(l.Slot, now, l.Int(0) == 1);
                Send(Protocol.Crate(l.Slot, ok, wait));
                break;
            }
            case "crategone":
                _eco.CrateGone(l.Slot);
                break;
        }
    }

    // ---------------------------------------------------------------- skins (the ClothCrashGuard rule, built in)
    private static bool Alive(CCSPlayerPawn p) => p.LifeState == (byte)LifeState_t.LIFE_ALIVE;
    private static CCSPlayerPawn? Pawn(int slot)
    {
        var c = Utilities.GetPlayerFromSlot(slot);
        var p = c?.PlayerPawn.Value;
        return p != null && p.IsValid ? p : null;
    }

    private void AskSkin(CCSPlayerController c, string model)
    {
        if (!Protocol.ModelOk(model)) { _bad++; return; }
        var p = Pawn(c.Slot);
        bool alive = p != null && Alive(p);
        if (p != null) NewPawnCheck(c.Slot, p);
        var v = _skins.Request(c.Slot, model, alive, Server.CurrentTime);
        if (v == SkinGate.Verdict.SetNow) FlushSkin(c.Slot);
        else
        {
            _skinHeld++;
            if (Config.LogEach) Logger.LogInformation("MonsoonMode skin held slot {S}: {M}", c.Slot, model);
            if (_skins.DueAt(c.Slot) is { } due) AddTimer((float)Math.Max(0.016, due - Server.CurrentTime + 0.02), () => FlushSkin(c.Slot), TimerFlags.STOP_ON_MAPCHANGE);
            Send(Protocol.Skin(c.Slot, false));
        }
    }

    private void FlushSkin(int slot)
    {
        var p = Pawn(slot);
        if (p == null) return;
        if (NewPawnCheck(slot, p)) return;
        string m = _skins.Take(slot, Alive(p), Server.CurrentTime, "");
        if (m.Length == 0) return;
        p.SetModel(m);
        _skinSet++;
        if (Config.LogEach) Logger.LogInformation("MonsoonMode skin set slot {S}: {M}", slot, m);
        Send(Protocol.Skin(slot, true));          // the script puts back its scale (a seated pawn) and tint after the model change
    }

    // README rule 4 (an entity index is reused): the pawn behind this slot is not the one seen at the last request / spawn. It is the
    // same player (a slot is a controller; a disconnect forgets it), but the pawn is new: it gets a fresh grace before any model.
    // true = held (a timer looks again after the grace).
    private bool NewPawnCheck(int slot, CCSPlayerPawn p)
    {
        uint h = p.EntityHandle.Raw;
        bool changed = _pawnHandle.TryGetValue(slot, out var old) && old != h;
        _pawnHandle[slot] = h;
        if (!changed) return false;
        _newPawn++;
        _skins.Spawned(slot, Server.CurrentTime);
        if (!Alive(p)) _skins.Died(slot);
        AddTimer((float)Math.Max(_skins.Grace, 0.016) + 0.02f, () => FlushSkin(slot), TimerFlags.STOP_ON_MAPCHANGE);
        return true;
    }

    // ---------------------------------------------------------------- plugin -> map
    private CEntityInstance? Script()
    {
        if (_script != null && _script.IsValid) return _script;
        _script = Utilities.FindAllEntitiesByDesignerName<CEntityInstance>("point_script").FirstOrDefault(e => e.IsValid && e.Entity?.Name == Protocol.ScriptName);
        return _script;
    }

    private void SendOn(string why)
    {
        int flags = Config.Skins ? Protocol.FlagSkins : 0;
        if (Send(Protocol.On(ModuleVersion, flags), Protocol.InputOn))
        {
            _mapOn = true;
            Logger.LogInformation("MonsoonMode: on ({Why})", why);
            SendAll(why);
        }
    }

    private void SendAll(string why)
    {
        Send(Protocol.Limits(Config.ClassLimits));
        Send(Protocol.Costs(Config.Economy.Costs));
        foreach (var c in Utilities.GetPlayers().Where(x => x.IsValid && !x.IsBot && !x.IsHLTV && x.SteamID != 0))
        {
            if (_eco.IdAt(c.Slot) != c.SteamID) _eco.Join(c.Slot, c.SteamID, c.PlayerName, Server.CurrentTime);
            SendState(c.Slot, 0, why);
        }
    }

    private void SendState(int slot, int gain, string why)
    {
        var a = _eco.At(slot); if (a == null) return;
        Send(Protocol.State(slot, a.Points, a.Unlocks, gain, why));
    }

    private bool Send(string payload, string input = Protocol.InputMail)
    {
        var s = Script();
        if (s == null) return false;
        _seq = _seq % (Protocol.SeqWrap - 1) + 1;
        string name = Protocol.MailName(_seq, payload);
        if (_mailMode == "rename")
        {
            if (_mailbox == null || !_mailbox.IsValid) { _mailbox = Spawn(Protocol.MailPrefix + "0"); if (_mailbox == null) return false; }
            _mailbox.AcceptInput("AddOutput", null, null, "targetname " + name);
            s.AcceptInput("RunScriptInput", _mailbox, _mailbox, input);
        }
        else
        {
            var e = Spawn(name);
            if (e == null) return false;
            s.AcceptInput("RunScriptInput", e, e, input);
            AddTimer(0.5f, () => { if (e.IsValid) e.Remove(); }, TimerFlags.STOP_ON_MAPCHANGE);
        }
        _sent++;
        if (Config.LogEach) Logger.LogInformation("MonsoonMode -> {I} {P}", input, payload);
        return true;
    }

    private static CBaseEntity? Spawn(string name)
    {
        var e = Utilities.CreateEntityByName<CBaseEntity>("info_target");
        if (e == null) return null;
        var kv = new CEntityKeyValues();
        kv.SetString("targetname", name);
        e.DispatchSpawn(kv);
        return e;
    }

    // ---------------------------------------------------------------- console (server only)
    [ConsoleCommand("mv_status", "MonsoonMode: counters and the players' points")]
    [CommandHelper(whoCanExecute: CommandUsage.SERVER_ONLY)]
    public void OnStatus(CCSPlayerController? _, CommandInfo info)
    {
        string s = $"MonsoonMode {ModuleVersion} map={Server.MapName} allowed={_mapAllowed} on={_mapOn} proto={_mapProto} script={(Script() != null)} mail={_mailMode} lines={_lines} bad={_bad} sent={_sent} pings={_pings} nomail={_noMail} " +
                   $"round={_eco.Round} accounts={_eco.Accounts} earned={_eco.Earned} spent={_eco.Spent} denied={_eco.Denied} restored={_eco.Restored} granted={_eco.Granted} " +
                   $"cap={_eco.Cap} carry={_eco.Carry} skins set={_skinSet} held={_skinHeld} held_dead={_skins.HeldDead} held_grace={_skins.HeldGrace} new_pawn={_newPawn}";
        info.ReplyToCommand(s); Logger.LogInformation("{S}", s);
        foreach (var slot in _eco.Slots.OrderBy(x => x))
        {
            var a = _eco.At(slot)!;
            string l = $"  slot {slot} {a.Name}: {a.Points} points, unlocks [{string.Join(",", a.Unlocks)}], crates {_eco.CratesOf(slot)}";
            info.ReplyToCommand(l); Logger.LogInformation("{L}", l);
        }
    }

    // a map line typed at the server console, as the map would send it (tests without the map): mv_test <slot> <op> [args]
    [ConsoleCommand("mv_test", "MonsoonMode: feed one map line: mv_test <slot> <op> [args]")]
    [CommandHelper(minArgs: 2, usage: "<slot> <op> [args]", whoCanExecute: CommandUsage.SERVER_ONLY)]
    public void OnTest(CCSPlayerController? _, CommandInfo info) => OnLine(info, 1);

    [ConsoleCommand("mv_log", "MonsoonMode: log every line and payload: mv_log 0|1")]
    [CommandHelper(minArgs: 1, usage: "0|1", whoCanExecute: CommandUsage.SERVER_ONLY)]
    public void OnLog(CCSPlayerController? _, CommandInfo info) { Config.LogEach = info.GetArg(1) == "1"; Logger.LogInformation("MonsoonMode log={L}", Config.LogEach); }
}
