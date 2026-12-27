# Car colours in a server's shop (Space, Neon and Depth Racer, v0.7.4)

For the server owner (or the AI that sets the server up). With a plugin, players unlock car colours in your shop. What they own and
wear follows them to all three maps: `mg_space_racer`, `mg_neon_racer`, `mg_depth_racer`. Map scripts can't see SteamIDs or keep
player data on your server, so **your plugin stores it and tells the map**. The map shows the colours and enforces the locks.

Until your plugin sends `colour_lock`, nothing changes: every colour is free with the map's own `!shade`. Once it is locked, **only the server
changes what a car wears**: the map's `!shade` picks nothing any more (it says the colours are in the shop and tells your plugin), and
the car drives what your `colour_wear_` inputs say (v0.7.4).

Writing your own plugin: the hooks, with code, are in [SERVER_HOOKS.md](SERVER_HOOKS.md).

## Fastest way: the reference plugin

[server/RacerColours/](../server/RacerColours/) is a complete CounterStrikeSharp plugin: it does everything below and stores the data in
`racer_colours.json`. To use it:

1. Build it (.NET 10 SDK; plugin 1.1.0, the one that undoes a v0.7.3 map's own colour picks; the DLL in `racer_shop_colours.zip` is 1.0.0):
   `dotnet build -c Release`. If your server runs another CounterStrikeSharp, set its version in the `.csproj` and build it yourself.
2. Copy `RacerColours.dll` to `addons/counterstrikesharp/plugins/RacerColours/`.
3. Have your shop run one server command per sale, on any map:

| Command | Does |
|---|---|
| `css_racercolour give <steamid64> <id>` | unlock a colour and wear it (the car changes at once) |
| `css_racercolour give <steamid64> all` | unlock every colour (VIP) |
| `css_racercolour take <steamid64> <id or all>` | refund / expiry |
| `css_racercolour wear <steamid64> <id>` | equip one they own (`t` or `ct` = back to the default) |
| `css_racercolour list <steamid64>` | show what they own and wear |

Only the server console and `@css/root` may run it. Prices, credits and who may buy are your shop's job. To store it in your own
database instead, implement the contract below in your shop plugin and skip this one. Don't run both.

## The colours

The ids are the same on all three maps. A car races in its driver's side colour, so T colours show on T and CT colours on CT: a player
who wants one on each side needs two. `t` and `ct` are free and always owned. Ten are for sale:

| Side | Id | Name in game | Order in game | RGB (for a shop swatch) |
|---|---|---|---|---|
| T | `t` | ORANGE (free) | 1 | 255 150 40 |
| T | `t_red` | RED | 2 | 235 45 40 |
| T | `t_crimson` | CRIMSON | 3 | 200 20 70 |
| T | `t_coral` | CORAL | 4 | 255 125 110 |
| T | `t_rose` | ROSE | 5 | 255 90 150 |
| T | `t_maroon` | MAROON | 6 | 140 30 40 |
| CT | `ct` | BLUE (free) | 1 | 70 150 255 |
| CT | `ct_navy` | NAVY | 2 | 40 70 190 |
| CT | `ct_cyan` | CYAN | 3 | 40 210 255 |
| CT | `ct_teal` | TEAL | 4 | 30 190 185 |
| CT | `ct_indigo` | INDIGO | 5 | 110 85 255 |
| CT | `ct_ice` | ICE | 6 | 175 215 255 |

Space Racer paints the whole hull. Neon and Depth Racer show the colour as glowing trim on a dark hull. The same colour is used for the
winners' outline glow.

## The contract (to build it into your own plugin)

### Server to map

Find the `point_script` entity named **`spr_script`** and send it `RunScriptInput`. For inputs about a player, **the player's pawn must be
the activator**. Order matters, and everything takes effect at once:

| Input | Activator | Effect |
|---|---|---|
| `colour_lock` | none | lock the colours. The map then asks for every player. Safe to repeat |
| `colour_free` | none | open all colours to everyone again |
| `colour_reset` | pawn | **start of a full update**: owns nothing, wears the defaults. Also tells the map you answered |
| `colour_own_<id>` | pawn | owns this colour |
| `colour_own_all` | pawn | owns every colour |
| `colour_wear_<id>` | pawn | wears it on that colour's side (`colour_wear_t` / `colour_wear_ct` = default). Counts as owning it |

```csharp
var script = Utilities.FindAllEntitiesByDesignerName<CEntityInstance>("point_script")
    .FirstOrDefault(e => e.IsValid && e.Entity?.Name == "spr_script");
script?.AcceptInput("RunScriptInput", null, null, "colour_lock");
script?.AcceptInput("RunScriptInput", player.PlayerPawn.Value, null, "colour_own_t_red");
```

### Map to server

Every line is sent as `echo`, which is on Valve's allow list for Workshop maps, so it arrives with the Workshop command filter on:
this feature doesn't need `-disable_workshop_command_filtering`. Listen with
`AddCommandListener("echo", ..., HookMode.Pre)`, **ignore any call whose caller is a player**, and act on lines whose first word is
`sprcolour`:

| Line | When | You do |
|---|---|---|
| `echo sprcolour -1 hello 2 <version> <space or neon or depth>` | the map's script loaded | send `colour_lock` (next frame) |
| `echo sprcolour <slot> want` | the player joined and has a pawn, or after a `colour_lock`; every 5 s until answered, then every 60 s | send `colour_reset`, then each `colour_own_`, then the `colour_wear_` of each side |
| `echo sprcolour <slot> shop` | the player typed `!shade` (or `!color`, `!colour`) while the colours are locked | optional: open your colour menu, or tell them where it is |

A v0.7.3 map (`hello 1`) still let `!shade` change the colour while locked, and sends `wear <id>` (it changed) or `locked <id>` (not owned).
Answer `wear` with the full update, which puts back what you say they wear, and treat `locked` like `shop`. Don't save either.

`<slot>` is the controller slot. Look the player up by it, and key your storage by SteamID64, never by slot.

### What to implement

1. **On `hello` and on every round start:** `colour_lock`. The round start covers a plugin that loaded late or was reloaded.
2. **On `want`:** send the full update. If Steam hasn't authenticated the player yet or your database hasn't answered, send nothing: the
   map asks again in 5 s. A player with no purchases still needs `colour_reset`.
3. **On a purchase:** save it, then send `colour_own_<id>` and (if your shop equips on buying) `colour_wear_<id>`. With no racer map
   running, or if the player has no pawn, just save it: the next `want` carries it.
4. **On a refund or expiry:** save it, then send the full update.
5. **On `shop`:** optional: open your colour menu, or say how to reach it.
6. **On `wear` (v0.7.3 maps only):** send the full update again, so the map's pick is undone. Your shop is the only place a colour is
   chosen.

Storage: `steamid64, colour id` for owned, and `steamid64, worn T id, worn CT id`. Use one store for all three maps; that is what carries
the colours across. Map changes need nothing else, because each map asks again.

## What players see

- With the colours locked, their car drives what your shop says, on every racer map. Buying or equipping in your shop changes it at once.
- `!shade` (also `!color`, `!colour`) changes nothing: it says `CAR COLOURS ARE IN THE SERVER SHOP` and sends you `shop`. The reference
  plugin answers in chat that colours are sold and equipped in the `!shop`.
- Until you answer `want`, they drive the default colour.
- If the plugin stops, the colours stay locked as last sent until the map changes. Then everything is free until `colour_lock` comes.

You may register `!shade`, `!color` or `!colour` in your shop to open its colour menu: the map only points at the shop.

## Check it works

1. Load a racer. The server console shows `[spr] v<version> ready` and `[spr] car colours: locked, a server plugin says who owns which`. An older
   version number means the Workshop update isn't mounted yet.
2. Join T. `!shade` and `!shade 3` leave the car orange and say the colours are in the shop. Give yourself `t_crimson`: your car turns crimson.
3. Change to another racer map: your car is crimson on T without doing anything.
4. `css_racercolour wear <you> t`, change map again: it stays orange. `!shade` still changes nothing.
5. Reconnect, and have another player take your old slot: they get their own colours.

If nothing is locked: check that `spr_script` exists (`RunScriptInput` needs that entity) and that `colour_lock` is sent after the `hello`
line. If everything stays on the default: the console line `colour_... needs the pawn of the player as its activator` means the activator is
missing.

v0.7.4 (14 Dec 2026): the map no longer changes a colour on `!shade` while locked, and the reference plugin (1.1.0) undoes a v0.7.3 map's
pick. Simulated only (mock engine with a pretend shop); not yet on a server.
How far this is checked (1 Dec 2026): on a local dedicated server (CounterStrikeSharp 1.0.380) the release maps and the reference plugin load and
lock on all three maps. Test copies in which bots count as players passed the rest: the map asks, the update arrives with the pawn as
activator, `!shade` locked and owned, `give` / `take` / `wear` / `all`, the car's skin on the server, colours carried over two map
changes, a plugin reload and a round restart. Not checked yet: real players (Steam authentication, reconnects, what they see), the
Workshop builds (the test used the same files loose), and your own shop.
