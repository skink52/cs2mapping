# Server-side hooks for car colours (Space, Neon and Depth Racer, v0.7.4)

For whoever writes or maintains the server plugin (CounterStrikeSharp). This page is the hooks a plugin implements so that **the
server, not the map, decides what colour each car wears**: what to listen for, what to send back, and when. The colour ids, prices and
the reference plugin's console command are in [SHOP_COLOURS.md](SHOP_COLOURS.md); a complete working plugin is
[server/RacerColours/RacerColours.cs](../server/RacerColours/RacerColours.cs) (1.1.0).

Maps: `mg_space_racer`, `mg_neon_racer`, `mg_depth_racer`. All three speak the same contract.

## How it fits together

```
map script (spr_script)                                    your plugin
---------------------------------------------------------  -------------------------------------------------------
loads          -> echo sprcolour -1 hello 2 <ver> <title>  -> next frame: colour_lock
colour_lock    <- RunScriptInput colour_lock               (also on every round start)
player has a pawn, colours not yet answered:
               -> echo sprcolour <slot> want  (5 s, then 60 s) -> look up SteamID64: colour_reset, colour_own_*, colour_wear_*
player types !shade / !color / !colour while locked:
               -> echo sprcolour <slot> shop                -> optional: open your colour menu
shop sale / equip / refund (your own code)                  -> save, then colour_own_* / colour_wear_* (or a full update)
```

The map keeps nothing between maps and can't see SteamIDs. Your plugin stores everything, by SteamID64, and repeats it on every map.

## The rule: only the server changes colours

From the moment the map receives `colour_lock`:

- A car drives the colour your last `colour_wear_<id>` set for its side (orange `t` / blue `ct` until you say otherwise).
- `!shade`, `!color` and `!colour` **change nothing**. The map answers the player `CAR COLOURS ARE IN THE SERVER SHOP` and sends you
  `echo sprcolour <slot> shop`.
- A player's colour changes only when your plugin sends `colour_reset` / `colour_wear_<id>`.

Without `colour_lock` (no plugin) every colour is free and `!shade` picks one. If your plugin stops, the lock stays until the map
changes.

## Hook 1: listen to the map (`echo` lines)

A dedicated server drops any command a Workshop map sends that isn't on Valve's allow list. `echo` is on it, so the map talks through
`echo` lines and this works with the Workshop command filter on (no `-disable_workshop_command_filtering`).

```csharp
AddCommandListener("echo", (caller, cmd) =>
{
    // only the map (caller == null) - a player can type "echo" in their own console
    if (caller == null && cmd.ArgCount >= 4 && cmd.GetArg(1) == "sprcolour")
        OnMapLine(cmd.GetArg(2), cmd.GetArg(3), cmd.ArgCount > 4 ? cmd.GetArg(4) : "");
    return HookResult.Continue;
}, HookMode.Pre);
```

| Line | When | What to do |
|---|---|---|
| `echo sprcolour -1 hello 2 <version> <space\|neon\|depth>` | the map script has loaded (also after a script reload) | `colour_lock` on the next frame |
| `echo sprcolour <slot> want` | a player with a pawn has no answer yet; after every `colour_lock` for everyone. Repeated every 5 s (12 times), then every 60 s, until `colour_reset` arrives | send the full update (hook 3) |
| `echo sprcolour <slot> shop` | the player typed `!shade` / `!color` / `!colour` while locked | optional: open your colour menu, or tell them where it is |

`<slot>` is the controller slot (0-63). Look the player up with `Utilities.GetPlayerFromSlot(slot)` on the next frame, check it is a
real, authenticated player, and **key everything by SteamID64, never by slot** (slots are reused when players leave).

Older maps (v0.7.3, `hello 1`) may still be on a server until the Workshop update is mounted. They also send:

| Line | Meaning | What to do |
|---|---|---|
| `echo sprcolour <slot> wear <id>` | the old map changed the car's colour itself on `!shade` | send the full update again: it puts back your colour. Save nothing |
| `echo sprcolour <slot> locked <id>` | the old map refused an unowned colour | treat as `shop` |

## Hook 2: talk to the map (`RunScriptInput`)

Send inputs to the `point_script` entity named **`spr_script`**. For anything about one player, **the activator must be that
player's pawn**: that is how the map knows who it is (inputs carry no text). Inputs take effect at once and in the order sent.

```csharp
static CEntityInstance? Script() =>
    Utilities.FindAllEntitiesByDesignerName<CEntityInstance>("point_script")
        .FirstOrDefault(e => e.IsValid && e.Entity?.Name == "spr_script");

static void Send(CCSPlayerController p, IEnumerable<string> inputs)
{
    var script = Script();
    var pawn = p.PlayerPawn.Value;
    if (script == null || pawn == null || !pawn.IsValid) return;   // no racer map, or no pawn: just save, the next "want" carries it
    foreach (var i in inputs) script.AcceptInput("RunScriptInput", pawn, null, i);
}
```

| Input | Activator | Effect |
|---|---|---|
| `colour_lock` | none | lock the colours; the map then asks about every player. Safe to repeat |
| `colour_free` | none | open every colour to everyone again (`!shade` picks freely) |
| `colour_reset` | pawn | start of a full update: owns nothing, wears the defaults; marks the player as answered |
| `colour_own_<id>` | pawn | owns this colour |
| `colour_own_all` | pawn | owns every colour |
| `colour_wear_<id>` | pawn | wears it on that colour's side (and owns it). `colour_wear_t` / `colour_wear_ct` = back to the default |

Ids: `t`, `t_red`, `t_crimson`, `t_coral`, `t_rose`, `t_maroon`, `ct`, `ct_navy`, `ct_cyan`, `ct_teal`, `ct_indigo`, `ct_ice`
([SHOP_COLOURS.md](SHOP_COLOURS.md) has names and RGB). T colours show while the driver races for T, CT colours for CT.

A wrong activator shows once in the server console as `[spr] WARNING: colour_... needs the pawn of the player as its activator`.

## Hook 3: the full update

On `want`, after a refund, or whenever you are unsure what the map holds:

```csharp
void Sync(CCSPlayerController p)
{
    var a = Load(p.SteamID);                       // your store; a new player owns nothing
    var inputs = new List<string> { "colour_reset" };
    inputs.AddRange(a.Owned.Select(id => "colour_own_" + id));
    inputs.Add("colour_wear_" + a.WearT);          // "t" if nothing bought
    inputs.Add("colour_wear_" + a.WearCt);         // "ct" if nothing bought
    Send(p, inputs);
}
```

- Always start with `colour_reset`, even for a player with no purchases: it is what stops the map asking.
- If Steam hasn't authenticated the player yet (`p.AuthorizedSteamID == null`) or your database hasn't answered, **send nothing**: the
  map asks again in 5 s. Never send a guess.

## Hook 4: round start

```csharp
RegisterEventHandler<EventRoundStart>((_, _) => { Script()?.AcceptInput("RunScriptInput", null, null, "colour_lock"); return HookResult.Continue; });
```

This covers a plugin loaded or reloaded after the map (it missed `hello`). Also lock in `Load(hotReload: true)`.

## Hook 5: your shop

- **Sale:** save `steamid64 owns <id>`, then send `colour_own_<id>` and, if your shop equips on purchase, `colour_wear_<id>`. The car
  changes at once.
- **Equip:** save it as worn for that side, then `colour_wear_<id>`.
- **Refund / expiry:** save, then the full update (hook 3).
- **`shop` line from the map:** open your colour menu for that player, or print where it is. You may also register `!shade`,
  `!color` or `!colour` as your own command to open it: the map only points at the shop.
- Player offline or on another map: just save. The next racer map asks (`want`) and gets it.

## Shop pictures and previews

**Pictures.** `tools/shop_pictures.py` renders every car in every colour from the game's own models and skins (run it once per
title: `SPR_THEME=space|neon|depth python3 -I tools/shop_pictures.py <out_dir>`). For each map it writes:

| File | Size | Use |
|---|---|---|
| `<map>/colours/<id>.png` | 960 x 300 | one shop item: the colour's name, a swatch, its side and the four cars in it |
| `<map>/cars/<car>_<id>.png` | 256 x 256, transparent | one car in one colour (`hornet`, `meteor`, `comet`, `bastion`) |
| `<map>/sheet.png` | 860 x 1960 | every colour on every car, for a web page or a Discord post |
| `<map>/colours.json` | | id, name, side, RGB and the file names, for a shop config |

The colours look different in each title (Neon and Depth draw dark hulls with glowing edges), so use the pictures of the map being
played. Previews of the three sheets are in `preview/shop_colours_<title>.png`.

**A live preview in the game.** The map shows whatever your last `colour_wear_<id>` said, at once, on the real car. So a shop menu can
let a player try a colour before buying it:

1. While the player highlights a colour in your menu, send `colour_wear_<id>` (with their pawn as activator). Their car changes
   instantly, in the race, from every angle. Don't save anything.
2. When they buy, save and send as in hook 5.
3. When they close the menu without buying (or after a timeout, or when they die or leave), send the full update (hook 3): it puts
   back what they own and wear.

The car only shows colours of the side it races for (a T driver trying `ct_navy` sees no change), and a player with no car (lobby,
spectating) sees nothing: show the pictures for those. Other players see the try-on too, so keep it short (close the preview after 10-15 s) or allow it only between races. While the
colours are locked the map never changes a colour by itself, so nothing fights the preview.

## Storage

`steamid64 -> owned ids` and `steamid64 -> worn T id, worn CT id`. One store for all three maps: that is what carries colours across
them. Map changes need nothing else, because each map asks again.

## Checks

1. Load a racer: the console shows `[spr] v<version> ready`, then `[spr] car colours: locked, a server plugin says who owns which`.
2. On T, type `!shade 3`: the car stays orange and the map says the colours are in the server shop (your plugin sees `shop`).
3. Sell yourself `t_crimson` and equip it: the car turns crimson at once.
4. Change to another racer: still crimson on T. Reconnect: still crimson.
5. Equip orange (`t`) in the shop, change map: orange.
6. Another player takes your old slot: they get their own colours.
7. Reload the plugin mid-round: at the next round start the map is locked again and asks for everyone.

How far this is checked (14 Dec 2026): v0.7.4 simulated on the mock engine with a pretend shop (`node test/mock_cs2.mjs 24 20 400
churn,held,shop,seed=5`: 2 203 `!shade` lines while locked, 1 510 shop equips, 0 cars in a colour the shop didn't set). The v0.7.3
contract was run on a local dedicated server with bots standing in for players. Not yet with real players or the Workshop builds.
