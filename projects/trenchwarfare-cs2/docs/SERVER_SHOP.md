# mg_trenchwarfare, the server shop and server credits

AI-generated (Claude) for skink52, 22 Dec 2026. Rewritten the day the map's half was built; the plan that stood here is done up to "Open".

**Level: simulated.** The script's half runs in the mock engine with a stand-in plugin and, on skink52's PC, with the real plugin's code
behind the mock. **Nothing here has been seen in CS2 or on a server.** The 19 shop uniforms are in the map since 27 Dec (chain stage `9y_shop`), models trial compiled, not seen in game.

## In short

- skink52's server plugin **WarfareMode** (CounterStrikeSharp) serves mg_monsoon and mg_trenchwarfare. It holds the catalogue, the prices and
  what each deed pays. Its source is private; how a map and a plugin talk in general is in
  [map-server-hooks.md](../../../docs/creation/map-server-hooks.md).
- **The map only reports and asks.** It says "slot 3 got a kill" and asks "what does slot 3 wear?". No price, amount, balance or SteamID is in the
  script.
- **The shop is on the server, and only there** (skink52, 22 Dec). The script holds no list of items, no id and no name. The plugin announces every uniform, also
  one whose model is in this map; the script says which of them it can show.
- **The shop is the only place where a look is chosen.** The chat command for the uniform is gone. Nothing worn = the map's normal uniform.
- What is earned by play inside a round (the Mondragon and the Winchester 1907 after three kills) stays in the map. It costs nothing and is no shop.
- **Without the plugin the map plays as it always did.** It says hello at most three times after a map start and after each round start, and that is all.

## The parts

| Part | Where |
|---|---|
| the bridge: queue, hello, ping, lost, mailbox, events | `src/modules/35_server.js`, `CONFIG.SERVER` |
| the announced uniforms and who wears which | `src/modules/36_shop.js`, `CONFIG.SHOP` |
| putting a uniform on | `src/modules/50_roles.js`: `uniform`, `normalUniforms`, `setModelSafe` |
| which models this map holds | `src/modules/20_points.js`: `readUniforms`, `modelLoaded` |
| the stand-in plugin and the tests | `test/mock_plugin.mjs`, scenarios `shop`, `server`, `events` in `test/mock.mjs` |

## What is said

Map to plugin: `echo tw_evt <slot> <op> [args]`, at most 12 lines a tick, slot -1 = the map. Plugin to map: the input `tw_srv_on` or `tw_srv` on `tw_script`,
with the payload in the name of an `info_target`, `tw_mail.<seq>.<payload>`.

| Line or payload | Means |
|---|---|
| `-1 hello 1 1.2 0 0 0 0 0 1` | protocol 1, script version (1.2 = takes uniforms that lie in the map, `.map`; the build of 26 Dec says 1.1), five zeros (no points to spend, no class limits, no crates), 1 = this script knows the lines below (always 1, also with `CONFIG.SHOP.ON` false) |
| `on.1.<version>.<flag>.<features>` | the plugin is here. Used: `shop`, `credits`. `skins` (the plugin sets models itself) is ignored on purpose, below. No feature field = an old plugin: nothing happens |
| `-1 items skin 0` | right after an `on` that names `shop`: this script knows the kind and has no ids of its own |
| `i1.<id>.skin.<side>.<classes>.<path>` or the same with `.map` at the end | the plugin announces a uniform: any time after the `on`, also again. `<path>` is the model without `models/` and `.vmdl`. `.map` = the model is the map's own (`"Source": "map"` in the catalogue) |
| `-1 items skin <ids>` | the answer: the announced uniforms **this build can show**. One answer for all that came in the same tick (9 ids an argument, 2 arguments a line). The plugin sells and names no others. With the present map no such line comes |
| `-1 events kill-killbot-assist-mortar-aircraft-defend-spotter-raid-gun roundwon` | what this build reports |
| `<slot> wear t`, `w1.<slot>.t.skin.infantry-gerstoss.mortar-gerstoss` | the question at a join or side change, and after each `on` (once the list was answered, or after 1 s without one), and the answer. Also sent unasked after a purchase |
| `g1.0`, `g1.1` | which guns: `0` = CS2's own names and classes (`CONFIG.GUNS_CS2`: SSG 08 for both sides, streak rifles G3SG1 and SCAR-20, Glock and P2000), `1` or no line = this map's six guns. The first one of a map load decides, only in the first round; a later different one is only logged. Contract section 21 |
| `<slot> refused skin <class> <id> <code>` | it can't be worn: 1 unknown id, 2 wrong side, 3 wrong class. Once per class and item. Code 4 of the protocol (model not loaded) is not sent: such an item is never taken |
| `<slot> ev <name>` | it happened. No answer |
| `-1 round <n>`, `-1 ping`, `p1`, `-1 nomail` | the round's number, at its start and again after every `on` that names `credits` (it may have begun while nobody listened); still there?; yes; your payload can't be read |

A ping without an answer in 3 s is sent once more (a plugin that is being reloaded misses one). No answer to that in 3 s either: the plugin is gone and everybody is back to the normal uniform in his next life. After three losses on one map it is not called again.

## The list of shop uniforms

Taken is an announced uniform when all of this holds. If not, the console says why (one line each, the first five after each hello), and the plugin gets no answer for it.

| Check | Rule |
|---|---|
| id, kind, side, classes | `[a-z][a-z0-9]{2,15}`, `skin`, `t` or `ct`, at least one of `infantry`, `mortar`, `air` (or `all`) |
| `.map` at the end | a model of this map, path `player/tw/...`: one of the hidden props `tw_uniform_N` must show it. The plugin (1.8.1) announces nothing outside `models/player/`, so shop models live in `models/player/tw/<slug>/`, not in `models/tw/players/` with the normal ones |
| path `player/...` without `.map` | the server's own model pack: the plugin has loaded it. `CONFIG.SHOP.PACK: false` refuses these |
| any other path, a dot anywhere | refused |
| number | at most 24 of the server's own pack (`CONFIG.SHOP.MAX`), the map's own models do not count: each model of the server's pack costs every player memory |

- **The same id again** replaces the item. Whoever wears it is dressed anew in the briefing room, else in his next life; if nothing changed, nothing happens. Announced again in a
  way that is not taken: the old item is gone too.
- **Announced before the map's models are read** (the first moment of a map or after a script reload): kept, and looked at in the next tick.
- **The list has settled** when nothing was announced for 5 s (`CONFIG.SHOP.SETTLE`), counted from the last `on` or `i1`. Before that an id the map does not know may still
  come: the player gets the normal uniform, nothing is refused, and the shop uniform goes on when it is announced. After that the id is refused with code 1, the next time it
  would be put on.

When the list fills again:

| Case | What happens | New `i1` lines? |
|---|---|---|
| script reload | the new script says hello, the plugin answers `on` and announces | yes |
| plugin reload | the new copy says `on` at the script's next ping, so up to 10 s later (13 s if a ping was lost meanwhile). The script then says hello (unless it said one in the last 5 s) and `items skin 0`; the new copy announces. Until then nothing is sold and no report is paid; what a man wears stays on | yes |
| plugin lost, then back | the next hello finds it. The list is empty from that hello on | yes |
| new round | the script and the plugin run on, and so does the list | no, and none is needed |
| an `on` without the shop, later one with it | the script keeps the list for that long, or empties it with its next hello | after a hello yes |
| a uniform added or changed while the server runs | the script takes an `i1` at any time | **only if the plugin sends it unasked** |

## Uniforms

**When.** Once per life, 0.25 s after the spawn, only in the briefing room and before the weapons are handed out. If his role, his side or what he wears
from the shop changes in there, he is dressed again at once. Whatever changes in the field shows in his next life; the toast says so.
From the moment the kit is handed out his model stays until he is back in the briefing room, also when that deployment fails halfway. A man whom
another plugin moves to the other side alive keeps it until just before his new kit: then the old weapons go, the new side's uniform goes on, and
the new kit follows.
After a respawn the briefing room lasts 1.5 s: an answer that comes later counts for the next life.

**Never** on a dead pawn, on a bot (shop looks), on a shrunk pilot, or a model that is not loaded. `setModelSafe` is the only `SetModel` in the script.

**Which are loaded.** The script reads the model of each hidden prop `tw_uniform_1..64`. A model without a prop is never set and never offered. So the lists of
normal uniforms in `CONFIG` may name models before the map has them:

| List | Now | With the new models |
|---|---|---|
| normal, T | `tw_de_a`, `tw_de_b` (`UNIFORMS_OLD`) | six German uniforms (`UNIFORMS`), by slot |
| normal, CT | `tw_gb_a`, `tw_gb_b` | five British uniforms |
| shop | nothing | what the server announces of the nine below |

If the props are there but not one of them names a model under `models/tw/players/`, the script cannot tell what is loaded. It then puts on the four of
`UNIFORMS_OLD` unasked, as the map always did, and offers nothing. So those four keep their props.

**When the models arrive:** put them in `models/player/tw/<slug>/<slug>.vmdl`, run `tools/patch_uniforms.py` (one prop per model), compile. No script edit. Then switch the
items on in the server's catalogue.

**One more shop uniform later:** the model with its prop (or in the server's pack), and a row in the server's catalogue. Nothing in the script.

### The planned shop models

CT: `bf1_uk_gasmask`, `bf1_uk_medic` (Indian Army, turban), `bf1_uk_pilot` (R.F.C. flying coat, worn on the ground). T: `bf1gw_stoss`, `bf1gw_stoss_mask`, `bf1gw_pioneer`,
`bf1gw_greatcoat`, `bf1gw_nco`, `bf1gw_officer`. Their ids, names and prices are the server's business. Nothing is sold yet.

What a catalogue row for this map must observe:

- `Keys` exactly `["infantry", "mortar"]`: one purchase for both, no odd case when a man changes post. Not pilots: their pawn is invisible in flight. A row without `Keys` counts for pilots too,
  so a pilot would wear it in the briefing room.
- `"Source": "map"`, `"Maps": ["trench"]`, and the model path is the real one: `models/player/tw/<slug>/<slug>.vmdl`. Nothing in the script could correct it.
- An id is what players own: never rename or reuse one.
- The model: 66 to 80 units tall, 0 cloth bones, hit boxes on CS2's joints ([gmod-playermodels.md](../../../docs/creation/gmod-playermodels.md)).

## Events

One call, `srvEvent(p, name)`, beside each place where the script already decides the thing for the front score. Humans on a side only; none in warmup; none after the
round is over except `roundwon`. What each pays is the server's own table. **Awake** below means: a key or a turn of the view in the last
60 s (`AWAKE`). A deployment, a blast or a teleport does not count, so being shot wakes nobody.

| Name | When | Where |
|---|---|---|
| `kill` / `killbot` | an enemy human / bot killed, by any means the script credits him for | `80_score.js` `scoreKill` |
| `assist` | an enemy (human or bot) killed by a shell he loaded and the other man of the crew fired | `70_mortar.js` `impact`, `80_score.js` `scoreKill` |
| `mortar` | on top of the kill, when he served a tube | the same |
| `aircraft` | on top, when the victim was flying a sortie | the same |
| `defend` | on top, when the victim was a raider in the killer's own trench | the same |
| `spotter` | a mortar kill on a man whom he, as a pilot, had marked | `76_spot.js` `spotKill` |
| `raid` | every 5th tick that scores for him in the enemy trench = 20 s held. Counted per player and round; it need not be one visit. A tick counts only if he is awake and was still inside each second since the last one | `80_score.js` `tickRaids`, `lookRaids` |
| `gun` | an enemy mortar spiked while someone awake (or a script bot) serves it, or within 60 s of its last round. An empty pit pays nothing | `80_score.js`, the spike |
| `roundwon` | on the winning side at the end, first deployed for it 120 s ago or more, awake | `80_score.js` `endRound` |

The front score is not touched by the stricter rules for `raid` and `gun`: it counts as it always did.

A man who loads and fires alone gets the kill and no `assist`. The gas cloud's later deaths bring the loader nothing, only the burst does.

## Decisions

- **`skins` is ignored.** With that feature the plugin sets the model a tick or more after it was asked. Here that can land after the real weapons were handed out, which this
  map avoids since the giant first-person weapons. The map sets its own models.
- **No copy of the item list in the script.** Two lists would have to agree on every id, side, class and path, and the copy would say nothing that the plugin does
  not know. The map keeps only what it alone can know: is the model loaded, and may it go on now.
- **An answer that does not come is not a lost plugin** (his account may still be loading): asked again after 5 s, three times, then every minute.
- **A script reload** says hello again and asks again. Nobody changes his uniform in that life; time on a side and raid time are carried over.
- **`SHOP.ON: false`** stops the shop only: nothing is taken, asked or worn. The credits go on. `SERVER.ON: false` stops both.
- **`UNIFORMS_ON: false`** turns the normal uniforms off (stock agents). Shop uniforms still work.

## Tests

`node test/mock.mjs 32 150 scenario=shop` (also `server`, `events`, `farm`, `looks`), and `node test/mock.mjs 32 300 plugin=1`. What they cover: [SCRIPT.md](SCRIPT.md#tests).

## Open

1. **In CS2, nothing is seen yet.** First the payload: does a script receive the input and read the entity's name? If not, everything stays local and nothing breaks.
   The order is in [TESTING.md](TESTING.md).
2. **`GetModelName()` on the hidden props** must return the path the prop was given. The console says at the first round `[tw] uniforms: ...`. If it knows none
   of them it says so, the four present uniforms are worn as before, and no shop uniform of this map is taken (the console says `its model is not in this map`): look there first.
3. **The new models**: converting them, their review, height, hit boxes, the added download, a credits row each. They come from a commercial game, as the present notes in
   [ASSETS.md](ASSETS.md) say of such packs: fine for a private server, a block for a public Workshop upload.
4. **The server's side**: the plugin must announce this map's own models too (on 22 Dec it announces only those of its pack), the catalogue rows (proposed, switched off until the map build is
   up), the mode entry and the map's cfg.
5. **A shop word in the map's chat?** The protocol has an op for it (`shop`); the map does not send it. Players use the server's own menu.
6. **Aircraft liveries**: need a second material group per aircraft. Not started.
