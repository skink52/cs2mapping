using System.Text.Json.Serialization;
using CounterStrikeSharp.API.Core;
using MonsoonMode.Core;

namespace MonsoonMode;

// addons/counterstrikesharp/configs/plugins/MonsoonMode/MonsoonMode.json (written with these defaults on the first load).
// Every economy number left at 0 / empty takes the map's own value (the script sends its CONFIG.REQ in `hello`), so the plugin and the
// map agree out of the box; set one here to change it on this server without rebuilding the map.
public class MonsoonConfig : BasePluginConfig
{
    [JsonPropertyName("Enabled")] public bool Enabled { get; set; } = true;
    // maps the plugin answers on (the map name, or a prefix ending in '*'); empty = any map whose point_script says hello
    [JsonPropertyName("Maps")] public List<string> Maps { get; set; } = new() { "mg_monsoon*" };
    // "spawn": every payload is a new info_target named mv_mail.<payload>, passed to the script as activator and caller, removed a moment
    // later. "rename": one info_target renamed with AddOutput targetname (IronFrame's way). Unverified in CS2 which one the script reads:
    // the script accepts both (docs/SCRIPT.md "Server plugin bridge").
    [JsonPropertyName("MailMode")] public string MailMode { get; set; } = "spawn";
    [JsonPropertyName("Economy")] public EconomyRules Economy { get; set; } = new();
    // per-side class limits the server sets (class id -> max per side, 0 = the map's own rule). Ids: the map's CONFIG.GAME.CLASSES keys.
    [JsonPropertyName("ClassLimits")] public Dictionary<string, int> ClassLimits { get; set; } = new();
    // the skin rule: set the models the map asks for (only on a living pawn, SkinGraceSeconds after a spawn). false: the plugin ignores
    // `skin` lines and the map is told so (flag 1 off in `on`: it then sets them itself)
    [JsonPropertyName("Skins")] public bool Skins { get; set; } = true;
    [JsonPropertyName("SkinGraceSeconds")] public float SkinGraceSeconds { get; set; } = 0.2f;
    // the map's `echo mv_evt ...` lines are not printed in the server console (false: they are, as any echo)
    [JsonPropertyName("EchoQuiet")] public bool EchoQuiet { get; set; } = true;
    [JsonPropertyName("LogEach")] public bool LogEach { get; set; } = false;
}
