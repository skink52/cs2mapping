# MonsoonMode: the server half of mg_monsoon (CounterStrikeSharp)

AI-generated (Claude) for skink52's mg_monsoon addon, overhaul 6 track S1 (19 Dec 2026). **Private use**: skink52's server or a local
one, like the map. Licence: the project's (PolyForm Noncommercial 1.0.0 for code).

> **Replaced by WarfareMode** (`create/serverplugins/WarfareMode`, 22 Dec 2026), which does all of this and adds the server's shop and event
> credits. The two never run together. This folder stays for reference; the map script still works with it (mock `plugin=old`).

## Status

- **Built**: `dotnet build -c Release` with the .NET 10 SDK at `C:\dotnet10` against CounterStrikeSharp.API 1.0.379 (0 warnings).
- **Unit tested**: the pure core (`Core/`: protocol, economy, skin gate) with `tests/` (`dotnet run -c Release`): 83 checks (19 Dec, after S3).
- **Simulated**: the map script's half against a JS stand-in of this plugin (`test/mock_plugin.mjs`; `node test/mock.mjs 14 200
  scenario=server humans=6`, and `plugin=1` on any mock run).
- **Not run on a CS2 server yet.** Not deployed. Open questions for the first server test are at the end.

## What it does

The map script (`src/27_server.js`) keeps the per-tick world: helicopters, artillery, flags, AI, the HUD. This plugin keeps the
per-player and economy state, for humans:

| Part | What the plugin decides |
|---|---|
| Score currency (points; overhaul 6 S2: kill 2, assist 1, capture 4, defend 2, heli 6, resupply 1) | the balance (earn rates: the map's `CONFIG.REQ`, or `Economy.Rates` per reason; the catch-up multiplier's remainder is kept per account, `Account.Frac`, as the map does), the cap (30) and the carry into the next round (6) from the map's hello (the same defaults before it); an account per SteamID kept `KEEP` s after a disconnect (any slot); everything reset at a map change |
| Unlocks | the round's upgrades (`buy`: balance and cost, `Economy.Costs` per id, sent to the map as `c1` so its armory card, prompts and refusals show this server's prices and it asks the plugin even when the map's own price is higher than his balance); `LifeUnlocks` end with a death; `GrantOn` gives one free for a reason. S3: the map sends its own rules in `hello` (arguments 5 and 6: `pilot` and `capture-pilot`, the PILOT seat lasting a life and a capture earning it), used while these two are empty in the config (`Economy.MapRules`); set them to override |
| Class / pilot limits | the limit NUMBERS: `ClassLimits` per side (S3 ids: `rifleman`, `sniper`, `support`, `pilot`; the map's own are 5 / 4 / 3); 0 = the map's own rule. Who holds a class or pilot seat is still counted and enforced by the map script (it knows each player's class every tick); the plugin only sets the ceiling |
| Ammo crates | one alive per player (`CratesAlive`), `CrateCooldown` s between two; S3: `crate 1` asks to replace his crate alive (granted once the cooldown is over, still one alive) |
| Skins (every pawn, bots too) | the model the map asks for is set only on a **living** pawn, `SkinGraceSeconds` (0.2) after its spawn: the ClothCrashGuard rule (`create/serverplugins/ClothCrashGuard/README.md`, "Building it into your own plugin") built in, for the models this plugin sets: dead held, last request wins, team change while dead clears it, a fake death stops the hold, a new pawn behind the slot (entity handle changed) gets a fresh grace, a request that comes before `player_spawn` is held for the grace too. It does **not** hook `SetModelFunc`, so model changes by CS2 itself or by other plugins are not covered (README rule 3): **load ClothCrashGuard alongside (recommended)**; the two agree (this plugin only sets models on living pawns past the grace, which the guard lets through). S4 (19 Dec): the map script applies the same rule itself when this plugin is not there (`setModelSafe`, docs/SCRIPT.md "Knife sparks and the skin gate"), and `clothcheck.py --all` found 0 cloth bones in all 15 player models the map ships |

Bots' points stay in the map script. Without this plugin the map does all of it itself, as before.

## Install (local or skink52's server)

0. CounterStrikeSharp 1.0.379 or newer (.NET 10 runtime). Respect `slime_server.lock` and never copy into a server another session
   is using; never deploy into an open `cs2 -tools` game.
1. Build: `C:\dotnet10\dotnet.exe build -c Release` here; copy `bin/Release/net10.0/MonsoonMode.dll` to
   `addons/counterstrikesharp/plugins/MonsoonMode/`.
2. Restart the server or `css_plugins load MonsoonMode`. The log: `MonsoonMode 1.0.0 loaded (protocol 1, mail spawn, skins True, grace 0.2 s)`.
3. Load mg_monsoon. The log: `MonsoonMode: map script hello on mg_monsoon (...)`, then `MonsoonMode: on (hello)`; the map's console:
   `[mv] server bridge: MonsoonMode 1x0x0 is here (protocol 1, skins the plugin's)`.

Config (`addons/counterstrikesharp/configs/plugins/MonsoonMode/MonsoonMode.json`, written on the first load): `Enabled`, `Maps`
(`mg_monsoon*`), `MailMode` (`spawn` | `rename`), `Economy` (`Cap`, `Carry`, `KeepSeconds`: 0 = the map's; `Rates`, `Costs`,
`LifeUnlocks`, `GrantOn`, `CrateCooldown` 45, `CratesAlive` 1, `BuysPer10s` 10), `ClassLimits`, `Skins` (true), `SkinGraceSeconds`
(0.2), `EchoQuiet` (true: the map's `echo mv_evt` lines are not printed), `LogEach`.

Server console (server only): `mv_status` (counters, every account), `mv_log 0|1` (each line and payload), `mv_test <slot> <op> [args]`
(feed a map line by hand, e.g. `mv_test 3 earn kill 2 100`).

## The bridge (MAP CONTRACT)

Full tables: the map's `docs/SCRIPT.md` "Server plugin bridge". In short:
- map -> plugin: `echo mv_evt <slot> <op> [args]` (`hello`, `sync`, `round`, `ping`, `nomail`, `join`, `earn`, `buy`, `skin`, `crate`, `crategone`). `echo` is on
  Valve's Workshop allow list, so it arrives with the command filter on (the SlimeMG `mgstat` pattern).
- plugin -> map: `RunScriptInput mv_srv_on` / `mv_srv` on the point_script `mv_script`, the payload as the targetname
  (`mv_mail.<seq>.<payload>`) of an info_target given as the input's activator and caller. The sequence number lets the script drop a
  payload it has read already when an input brings no entity and it has to look the mailbox up itself. Payloads: `on`, `s1` (points +
  unlocks), `b1` (buy answer + the price), `l1` (class limits), `c1` (prices), `k1` (crate answer), `m1` (skin set / held), `p1` (ping
  answer: the map pings every 10 s in server mode and goes local when no answer comes).
- `nomail`: the map got an input whose payload it could not read. In `MailMode spawn` the plugin switches to `rename` for this load
  (log warning) and says `on` again; in `rename` it logs an error and the map stays local (it stops asking after 3 losses).
- `Core/Protocol.cs` is the contract on this side; change both sides together.

## Files

| File | Holds |
|---|---|
| `MonsoonMode.cs` | the CounterStrikeSharp glue: echo listener, events (spawn, death, team, disconnect, map start), the mailbox, SetModel, console commands |
| `Config.cs` | the JSON config |
| `Core/Protocol.cs` | line parser, payload writer, model path check (no CSS: unit tested) |
| `Core/Economy.cs` | accounts, earn, buy, rounds, rejoin, life unlocks, grants, crates, rate limit (unit tested) |
| `Core/SkinGate.cs` | the skin rule: dead / spawn grace / last request wins / team change while dead (unit tested, incl. a 20,000-step random walk) |
| `tests/` | the unit tests (`dotnet run -c Release`, exit 0 = pass) |

## First server test (open questions)

1. Does `echo mv_evt ...` from the cs_script reach the echo listener (`mv_status` lines > 0)? SlimeMG's `mgstat` does, from Hellmatch.
2. Does the script read the payload: `MailMode spawn` (activator / caller) first; if the map logs no `server bridge: MonsoonMode ... is
   here`, try `rename`. `mv_log 1` shows each payload sent.
3. Skins: die, change class while dead (`!class sniper`), respawn: the log shows the skin held, then set; nobody's client crashes.
   With ClothCrashGuard loaded too, `clothguard_status` should show no `held_dead` from this plugin's calls.
4. Points: a kill (+2), `!armory rifle` at 10 (the US: `!armory m4s` for the M4A1-S), `!pilot` at 12, `mv_status` shows the balance; reconnect: the points come back.
