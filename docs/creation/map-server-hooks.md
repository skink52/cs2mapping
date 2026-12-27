# Map hooks: a map script and a server plugin working together

AI-generated (Claude) for skink52, 22 Dec 2026. How a map's cs_script can tell a server plugin what happens in the game (kills, captured flags, round
wins), and how the plugin can tell the map what a player owns (a skin bought in the server's shop). The worked example is mg_monsoon.

**Status:** the `echo` half is used on live servers. The payload half (plugin to map) and the whole protocol below are built and simulated with mocks,
**not yet seen in CS2**. The basics are in [cs_script notes](../reference/cs_script-notes.md) ("Talking to a server plugin").

## When you need this

| Want | Hook needed? |
|---|---|
| Rewards for play (killstreaks, a seat earned by a flag), class kits | no: keep them in the script |
| Any kind of shop, also one with points that reset each round | yes, and only there: see "One shop, on the server" |
| Anything that lasts over a map change (credits, owned skins, stats) | yes: a script has no storage and never sees a SteamID |
| The server owner wants to set prices or rewards | yes: the map says what happened, the server decides what it is worth |
| Moving the game itself into a plugin "for speed" | no: cs_script already runs on the server. Measure first |

## The two channels

**Map to plugin:** a console line through `echo`.

```js
Console.ServerCommand("echo my_evt 3 ev kill");     // slot 3 got a kill
```
A dedicated server drops any command from a Workshop map that is not on Valve's allow list. `echo` is on it, so the plugin listens to `echo` and acts on lines
that start with its own word. Without a plugin the line only prints in the server console.

**Plugin to map:** the input `RunScriptInput <name>` on the map's `point_script`; the script hears it with `Instance.OnScriptInput(name, ...)`. An input
carries no value, so the payload rides in the **name of an entity**: the plugin spawns an `info_target` whose targetname is
`<prefix>.<number>.<payload>` and passes it as both activator and caller.

```js
Instance.OnScriptInput("my_srv", (d) => {
  const e = d.caller || d.activator; if (!e || !e.IsValid()) return;
  const m = /^my_mail\.(\d+)\.(.+)$/.exec(e.GetEntityName()); if (!m) return;
  handle(m[2].split("."));                           // "w1.3.ct.skin.rifleman-usboonie" -> fields
});
```

## Rules that keep it safe

1. **The map works alone.** No plugin, an old plugin, or one that stops answering: the map plays as if there had never been one. Test this first.
2. **The map reports facts, never amounts.** It says `ev capture`, not "give 24 credits". A forged or modified map can then never print money.
3. **The map never sees a SteamID, a price or a balance.** It knows slots. The plugin turns a slot into an account.
4. **The plugin trusts only the server.** Act on a line only when its caller is the server itself, the map is one of yours, and the map's script entity
   exists. A player who types `echo my_evt 3 ev kill` must get nothing.
5. **Both sides check.** The map puts on a skin only if the server announced it, its path is allowed, it fits the side and class, and the model is loaded. Else it says so once and
   uses the normal uniform.
6. **Limits live on the server**: per minute, round and hour, kept per SteamID, and the hour goes on over map changes. Otherwise two friends can vote
   new maps and start the round limit again each time.
7. **Add, never rename.** Old builds of the map and the plugin will meet. New words are used only after the other side has said that it knows them.
8. **Silence for words that are not yours.** Other plugins use `!` words too. The map answers its own words and nothing else: no "unknown command", no `!help` on the screen, and no answer to shop words while no shop is there.

## One shop, on the server

A shop runs on the server or it does not exist. Do not write a second one into the map script as a fallback: two ledgers have to agree on every price, purchase, death and
reconnect, and the copy is code that every player's game loads for nothing.

| In the map script | On the server |
|---|---|
| reports deeds and events | keeps points, credits, prices, limits, ownership |
| draws the shop from what the server sent, sends "buy this" | decides, charges, answers |
| hands out the weapon or puts on the skin the server confirmed | holds the only list of what is for sale |
| killstreaks and other rewards earned by play | |

Without a plugin there is no shop: everyone has the class kit and uniform, and prompts for the shop do not appear. If the plugin goes away in mid-round, the shop closes, players keep
what they hold, and nothing is taken over locally. (mg_monsoon first had a full local fallback; it was removed on 22 Dec 2026.)

## The protocol, step by step

Words use `[A-Za-z0-9_./-]`. Keep a line under 400 characters and send only a few lines a tick from a queue. Slot `-1` means "the map itself".

| # | Who | Sends | Means |
|---|---|---|---|
| 1 | map | `-1 hello 1 <map version> ...` | I speak protocol 1. Repeat every few seconds, a limited number of times |
| 2 | plugin | `on.1.<version>.<flags>.shop-credits` | I am here, with these features. The map takes every `on` as the whole truth |
| 3 | plugin, map | `i1.usboonie.skin.ct.rifleman-sniper.<model path>`, then `-1 items skin usboonie` | the server announces each skin with its model; the map answers with the ids whose model it has loaded. Only those are sold here |
| 4 | map | `-1 events kill-assist-capture-roundwon` | the events this build reports |
| 5 | map | `3 wear ct` | slot 3 is on CT: what does he wear? |
| 6 | plugin | `w1.3.ct.skin.rifleman-usboonie` or `w1.3.ct.skin.0` | everything he wears of that kind, or nothing. It replaces what the map knew |
| 7 | map | `3 ev capture` | it happened. No answer comes |
| 8 | map | `-1 ping`, plugin `p1` | still there? An unanswered ping makes everything local again |

When a player changes his skin in the shop, the plugin sends a new `w1` unasked. A missing `w1` does not mean the plugin is lost: his account may still be loading.
Also in use: `.map` at the end of an `i1` = the model is in the map's own file; kind `vehicle` in `items` and `w1` for paints; `g1.1` / `g1.0` = the map's own guns or CS2's; `skin <model>` and `m1` when the plugin puts the models on; `refused <kind> <class> <id> <code>`; `nomail` when an `on` could not be read.

## Reporting events from the script

Put **one** function next to the send queue and call it beside each place where the script already decides the thing for its own points, so the same rules hold
for both (a kill from inside the own base that earns no points sends no event either).

```js
function srvEvent(p, name, count) {
  if (!srv.credits || !p || p.bot || !onASide(p) || !EVENTS.includes(name)) return;
  if (gameOver !== (name === "roundwon")) return;      // only the win comes after the end
  send(p.slot, "ev", count > 1 ? [name, Math.min(20, count)] : [name]);
}
```

| Name | Means |
|---|---|
| `kill`, `killbot`, `assist` | an enemy human, an enemy bot, a share in a kill |
| `capture`, `defend` | a flag taken (each man on it); a kill that protected ground |
| `aircraft`, `gun` | an enemy aircraft brought down; an enemy gun put out of action |
| `repair`, `resupply`, `raid` | a gun repaired; ammunition to a teammate who needed it; time held in enemy ground |
| `tank`, `tankassist`, `airassist` | an enemy tank with a crew destroyed; a fifth or more of the damage of a tank, of an aircraft, without the last hit |
| `gunkill` | an enemy human killed from a gunship's seat, instead of `kill` |
| `spotter`, `heal` | a kill where he had marked; a medic's box healed a teammate |
| `roundwon` | on the winning side at the end, and there for at least 120 s |

**A kill may say how.** Two more words after the count let the server keep statistics: `3 ev kill 1 artillery mortar` = with what, and as what. mg_trenchwarfare sends `small`, `grenade`, `knife`, `artillery`, `gas`, `airgun`, `airbomb`, `crash` or
`other`, then the man's job (`infantry`, `mortar`, `air`); mg_coldfront also `sniper`, `launcher`, `aagun`, `mine`, `tankgun`, `tankmg`, `runover`, `gunship`. Rules that kept it simple (Simulated, 24 Dec 2026, not seen in CS2):
- Use the same words on every map, and `other` when the game names nothing. A plugin that doesn't know them does not read them, so old and new fit together.
- Take the cause from the script's own damage call where there is one. The weapon CS2 names is not enough: a map's shells and bombs have none.
- A shell may land when the man has another job by now: derive the job from the weapon, not from what he is at that moment.
- When the gunner is dead by the time it lands, name his **controller** as the attacker, not his body ([cs_script notes](../reference/cs_script-notes.md#kills-rounds-and-score)).
- It pays nothing extra. How it is counted is the server's business.

A special deed is an extra event on top of the kill. Invent new names freely; the plugin pays 0 for a word it does not know and logs it once.

**Traps found in review**
- `roundwon` without a minimum time on the side: players join the winners in the last second.
- A shop plugin that already pays for kills: agree which side pays, as a *state* ("the map's events pay kills now"), not per kill. The order of the
  two death handlers then does not matter. When the state changes, let nobody pay for one second.
- A script reload clears the script's memory, not the plugin's: say `hello` again and send the lists again.

## Skins from a shop

- The shop is the only place where a look is chosen. A map command such as `!uniform` beside it gives two answers to one question.
- Give each item one side. A uniform sold to both sides breaks friend and foe.
- Place a hidden "cache" `prop_dynamic` for every model, or `SetModel` does nothing.
- **Never set a model on a dead player or in his first 0.2 s**: with cloth models it crashes clients
  ([ClothCrashGuard](../../create/serverplugins/ClothCrashGuard/README.md)).
- Models need hit boxes on CS2's joints and human size: [gmod-playermodels.md](gmod-playermodels.md).
- Hats and vests are safest as variant uniforms. A separate bone-merged hat also has to be hidden from its own wearer.

## The plugin's half

For [CounterStrikeSharp](https://docs.cssharp.dev/). Keep parsing, rules and limits in classes without engine types, so that they can be unit tested.
- Prices and rewards belong in JSON files that a console command reloads. A broken file must change nothing and name the line. Log unknown setting names:
  `"ForSail": false` otherwise leaves an item on sale without a word.
- Buying is one database transaction: take the credits and add the item together, or neither.
- Two plugins that must talk to each other: a small shared dll in `addons/counterstrikesharp/shared/` with one static meeting point that each side sets on load and
  clears on unload. A `PluginCapability` keeps pointing at the dead copy after a hot reload (checked on CSS 1.0.380).

## Testing without a server

1. The script's mock with a **stand-in plugin** that answers the protocol: no plugin, old plugin, plugin appears mid-round, plugin dies, script reload.
2. Unit tests of the plugin's core: forged lines, limits, reconnects, map changes, damaged config files.
3. A **joined run**: the real script in the mock with its lines fed to the real plugin code. Count that every event sent is paid once or stopped by a limit.
4. On a server, in this order: does the plugin see `hello`; does the script see `on`; one skin on a living player; one paid event; then everything else.

Monsoon's side to copy from: `projects/monsoon-cs2/src/27_server.js` (bridge) and `projects/monsoon-cs2/docs/SCRIPT.md` "Server plugin bridge".

## Checklist for a new map

- [ ] Own command word, script name and mail prefix (`xx_evt`, `xx_script`, `xx_mail.`).
- [ ] Runs unchanged without the plugin.
- [ ] `hello`, `on`, `items`, `events`, `wear` / `w1`, `ev`, `ping` in place, each new word only after `on` names its feature.
- [ ] One `srvEvent` call beside each existing decision. No amounts anywhere in the script.
- [ ] No shop code, prices or skin list in the script. Cache props for the models, the normal uniform as the answer to every doubt.
- [ ] The words frozen as data with a test that fails when one is renamed or gone (`projects/coldfront-cs2/test/hooks_frozen.json`, `test_hooks.mjs`), before a server owner gets them.
- [ ] Mock runs with and without the stand-in plugin; the results say "simulated" until seen in CS2.
