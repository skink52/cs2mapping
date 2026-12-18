// ClothCrashGuard: a CounterStrikeSharp plugin that stops the CS2 client crash caused by setting a model on a player whose death
// ragdoll still exists, when the new model has cloth bones (every ModelDoc JiggleBone is one). Standalone: no other plugin needed.
// Case report: README.md next to this file; test setups and results: TESTING.md. Home: skink52/cs2mapping create/serverplugins/ClothCrashGuard.
//
// How: hooks the server's CBaseModelEntity::SetModel (every SetModel goes through it: CS2's own team models, every plugin's
// pawn.SetModel). For a player pawn that is dead, or that spawned less than SpawnGraceSeconds ago, the call is held (the last request
// wins) and made once the pawn is alive and the grace is over. Nothing else changes; other entities pass straight through.
using System.Text.Json.Serialization;
using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Core.Attributes.Registration;
using CounterStrikeSharp.API.Modules.Commands;
using CounterStrikeSharp.API.Modules.Memory;
using CounterStrikeSharp.API.Modules.Memory.DynamicFunctions;
using CounterStrikeSharp.API.Modules.Timers;
using Microsoft.Extensions.Logging;

namespace ClothCrashGuard;

public class GuardConfig : BasePluginConfig
{
    [JsonPropertyName("Enabled")] public bool Enabled { get; set; } = true;
    // Model changes in the first this-many seconds after a spawn wait until it is over (the client clears the death ragdoll when it
    // handles the respawn; same-tick changes are the ones in doubt). 0 = only dead pawns are held.
    [JsonPropertyName("SpawnGraceSeconds")] public float SpawnGraceSeconds { get; set; } = 0.1f;
    // A log line for every held / applied change (tests); the counters are always kept (clothguard_status).
    [JsonPropertyName("LogEach")] public bool LogEach { get; set; } = false;
}

public class ClothCrashGuardPlugin : BasePlugin, IPluginConfig<GuardConfig>
{
    public override string ModuleName => "ClothCrashGuard";
    public override string ModuleVersion => "1.0.1";
    public override string ModuleAuthor => "skink52";
    public override string ModuleDescription => "Holds player model changes while the pawn is dead (CS2 cloth-bone client crash)";

    public GuardConfig Config { get; set; } = new();
    public void OnConfigParsed(GuardConfig config) => Config = config;

    private readonly HashSet<uint> _dead = new();                 // pawn entity indices between player_death and player_spawn
    private readonly Dictionary<uint, float> _graceUntil = new(); // pawn index -> Server.CurrentTime the spawn grace ends
    private readonly Dictionary<uint, string> _pending = new();   // pawn index -> the model to set when allowed (last request wins)
    private readonly Dictionary<uint, uint> _handle = new();      // pawn index -> its entity handle when the entry was made (index reuse)
    private bool _applying;                                       // our own SetModel: let it through
    private long _heldDead, _heldGrace, _applied, _dropped;

    public override void Load(bool hotReload)
    {
        VirtualFunctions.SetModelFunc.Hook(OnSetModel, HookMode.Pre);
        RegisterEventHandler<EventPlayerDeath>((e, _) =>
        {
            if (e.Userid?.PlayerPawn.Value is { IsValid: true } p)
            {
                uint idx = p.Index; _dead.Add(idx); _graceUntil.Remove(idx); _handle[idx] = p.EntityHandle.Raw;
                // a "fake death" (kill feed only, the pawn lives on): don't keep holding its changes
                Server.NextFrame(() => { if (p.IsValid && p.LifeState == (byte)LifeState_t.LIFE_ALIVE && _dead.Remove(idx)) Flush(idx); });
            }
            return HookResult.Continue;
        }, HookMode.Pre);
        // a team change while dead: a model picked for the old team must not follow the player to the new one
        RegisterEventHandler<EventPlayerTeam>((e, _) =>
        {
            if (e.Userid?.PlayerPawn.Value is { IsValid: true } p && _dead.Contains(p.Index)) _pending.Remove(p.Index);
            return HookResult.Continue;
        }, HookMode.Pre);
        RegisterEventHandler<EventPlayerDisconnect>((e, _) =>
        {
            if (e.Userid?.PlayerPawn.Value is { IsValid: true } p) Forget(p.Index);
            return HookResult.Continue;
        }, HookMode.Pre);
        RegisterEventHandler<EventPlayerSpawn>((e, _) =>
        {
            if (e.Userid?.PlayerPawn.Value is not { IsValid: true } p) return HookResult.Continue;
            uint idx = p.Index;
            _dead.Remove(idx); _handle[idx] = p.EntityHandle.Raw;
            float grace = Math.Max(0f, Config.SpawnGraceSeconds);
            _graceUntil[idx] = Server.CurrentTime + grace;
            AddTimer(Math.Max(grace, 0.016f), () => Flush(idx), TimerFlags.STOP_ON_MAPCHANGE);
            return HookResult.Continue;
        });
        RegisterListener<Listeners.OnMapStart>(_ => { _dead.Clear(); _graceUntil.Clear(); _pending.Clear(); });
        RegisterListener<Listeners.OnClientDisconnect>(slot =>
        {
            if (Utilities.GetPlayerFromSlot(slot)?.PlayerPawn.Value is { IsValid: true } p) Forget(p.Index);
        });
        Logger.LogInformation("ClothCrashGuard {V} loaded (enabled {E}, spawn grace {G} s)", ModuleVersion, Config.Enabled, Config.SpawnGraceSeconds);
    }

    public override void Unload(bool hotReload) => VirtualFunctions.SetModelFunc.Unhook(OnSetModel, HookMode.Pre);

    private void Forget(uint idx) { _dead.Remove(idx); _graceUntil.Remove(idx); _pending.Remove(idx); _handle.Remove(idx); }

    private bool InGrace(uint idx) => _graceUntil.TryGetValue(idx, out var until) && Server.CurrentTime < until;

    private HookResult OnSetModel(DynamicHook h)
    {
        if (_applying || !Config.Enabled) return HookResult.Continue;
        try
        {
            var ent = new CBaseModelEntity(h.GetParam<nint>(0));
            if (!ent.IsValid || ent.DesignerName != "player") return HookResult.Continue;
            string model = h.GetParam<string>(1);
            uint idx = ent.Index;
            var pawn = new CCSPlayerPawn(ent.Handle);
            bool dead = _dead.Contains(idx) || pawn.LifeState != (byte)LifeState_t.LIFE_ALIVE;
            bool grace = !dead && InGrace(idx);
            if (!dead && !grace) { _pending.Remove(idx); return HookResult.Continue; }   // a newer direct change beats a held one
            _pending[idx] = model; _handle[idx] = ent.EntityHandle.Raw;
            if (dead) _heldDead++;
            else { _heldGrace++; AddTimer(Math.Max(_graceUntil[idx] - Server.CurrentTime, 0f) + 0.016f, () => Flush(idx), TimerFlags.STOP_ON_MAPCHANGE); }
            if (Config.LogEach) Logger.LogInformation("clothguard held {Why} pawn {Idx}: {Model}", dead ? "dead" : "grace", idx, model);
            return HookResult.Handled;   // the original SetModel is skipped
        }
        catch (Exception x)
        {
            Logger.LogError(x, "clothguard: SetModel hook failed; letting the call through");
            return HookResult.Continue;
        }
    }

    private void Flush(uint idx)
    {
        if (!_pending.TryGetValue(idx, out var model)) return;
        var pawn = Utilities.GetEntityFromIndex<CCSPlayerPawn>((int)idx);
        if (pawn is null || !pawn.IsValid || pawn.DesignerName != "player" || (_handle.TryGetValue(idx, out var hd) && hd != pawn.EntityHandle.Raw))
        { _dropped++; Forget(idx); return; }                                  // gone, or the index now belongs to another entity
        if (_dead.Contains(idx) || pawn.LifeState != (byte)LifeState_t.LIFE_ALIVE) return;   // dead again: kept for the next spawn
        if (InGrace(idx)) { AddTimer(_graceUntil[idx] - Server.CurrentTime + 0.016f, () => Flush(idx), TimerFlags.STOP_ON_MAPCHANGE); return; }
        _pending.Remove(idx);
        _applying = true;
        try { pawn.SetModel(model); _applied++; }
        finally { _applying = false; }
        if (Config.LogEach) Logger.LogInformation("clothguard applied pawn {Idx}: {Model}", idx, model);
    }

    [ConsoleCommand("clothguard_enable", "ClothCrashGuard on/off until the next config load: clothguard_enable 0|1")]
    [CommandHelper(minArgs: 1, usage: "0|1", whoCanExecute: CommandUsage.SERVER_ONLY)]
    public void OnEnable(CCSPlayerController? _, CommandInfo info)
    {
        Config.Enabled = info.GetArg(1) != "0";
        if (!Config.Enabled)   // living pawns get their held model now; dead ones keep it until they spawn
            foreach (var idx in _pending.Keys.ToList())
                if (!_dead.Contains(idx)) { _graceUntil.Remove(idx); Flush(idx); }
        info.ReplyToCommand($"clothguard enabled={Config.Enabled}");
        Logger.LogInformation("clothguard enabled={E}", Config.Enabled);
    }

    [ConsoleCommand("clothguard_grace", "ClothCrashGuard spawn grace in seconds until the next config load")]
    [CommandHelper(minArgs: 1, usage: "<seconds>", whoCanExecute: CommandUsage.SERVER_ONLY)]
    public void OnGrace(CCSPlayerController? _, CommandInfo info)
    {
        if (float.TryParse(info.GetArg(1), System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out var g)) Config.SpawnGraceSeconds = g;
        Logger.LogInformation("clothguard grace={G}", Config.SpawnGraceSeconds);
    }

    [ConsoleCommand("clothguard_log", "ClothCrashGuard: log every held/applied change: clothguard_log 0|1")]
    [CommandHelper(minArgs: 1, usage: "0|1", whoCanExecute: CommandUsage.SERVER_ONLY)]
    public void OnLog(CCSPlayerController? _, CommandInfo info) { Config.LogEach = info.GetArg(1) == "1"; Logger.LogInformation("clothguard log={L}", Config.LogEach); }

    [ConsoleCommand("clothguard_status", "ClothCrashGuard counters")]
    [CommandHelper(whoCanExecute: CommandUsage.SERVER_ONLY)]
    public void OnStatus(CCSPlayerController? _, CommandInfo info)
    {
        string s = $"clothguard status enabled={Config.Enabled} grace={Config.SpawnGraceSeconds} held_dead={_heldDead} held_grace={_heldGrace} applied={_applied} dropped={_dropped} pending={_pending.Count}";
        info.ReplyToCommand(s); Logger.LogInformation("{S}", s);
    }
}
