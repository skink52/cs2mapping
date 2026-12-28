# The hooks between mg_coldfront and a server

AI-generated (Claude) for skink52. **Frozen on 27 Dec 2026: later builds may add words, never rename, remove or change one.** Script version `0.2.0`, protocol 1.
The same as data: [test/hooks_frozen.json](../test/hooks_frozen.json); `node test/test_hooks.mjs [catalogue]` holds the script against it. How such a bridge works: [map-server-hooks.md](../../../docs/creation/map-server-hooks.md).

**Checked so far:** simulated only, with the stand-in plugin and with the real plugin's own code. The bridge has not run on a server with people. The 19 uniforms are not in a compiled build yet (v17 stands; v18 brings them).

## Names

| What | Value |
|---|---|
| Map | `mg_coldfront` |
| point_script | `cf_script` |
| Map to server | `echo cf_evt <slot> <op> [args]`; slot 0 to 63, or `-1` = the map itself |
| Server to map | input `cf_srv_on` for the payload `on...`, `cf_srv` for all others; the payload is the name of the entity that is activator and caller: `cf_mail.<number>.<payload>` |
| Sides | `t` = EAST, `ct` = WEST |
| Classes | `rifleman` (on screen INFANTRY), `sniper` (SNIPER, 5 a side), `support` (SUPPORT, 4 a side), `crew` (whoever sits in a tank or in the gunship) |

Words have only `A-Z a-z 0-9 _ . / -`, at most 160 characters; a line stays under 380. At most 4 lines a tick.

## Map to server

| Line | When |
|---|---|
| `-1 hello 1 0.2.0 0 0 0 0 0 1` | the script starts; from the round start on up to 3 more, 20 s apart, until an `on` comes. Without a plugin also at each later round start. Protocol, script version, five fields this map does not use, `1` = it speaks the shop lines |
| `-1 events <names> [<names>]` | after each `on` with `credits`: the events below |
| `-1 round <n>` | after such an `on`, and at each round start |
| `-1 items skin 0` | after each `on` with `shop`: "I can show uniforms, tell me yours" |
| `-1 items skin <id-id-..> [<..>]` | the uniforms it took: 9 in an argument, 2 arguments a line, more lines if needed (19 = two lines) |
| `-1 items vehicle cfewinter-cfeplain-cfeparade-cfegold-cfwwinter-cfwplain-cfwcity-cfwgold` | the tank paints it has (eight ids, one line) |
| `-1 ping` | every 10 s. No `p1` within 3 s: the plugin counts as gone, class uniforms, no events. After 3 such losses in one map load it says no more hello; an `on` still counts |
| `-1 nomail` | an `on` came and its text could not be read |
| `<slot> wear <t or ct>` | a man is on this side: what does he wear? Three times after 5 s, then once a minute |
| `<slot> skin <model.vmdl>` | only when `on` has flag 1: put this model on him. Bots too |
| `<slot> ev <event>` | something happened, no answer |
| `<slot> ev <kill> 1 <how> <class>` | a kill: `kill`, `killbot`, `gunkill` |
| `<slot> refused skin <class> <id> <code>` | 1 unknown id, 2 other side, 3 not for this class, 4 model not loaded. Once for each id |
| `<slot> refused vehicle tank <id> <code>` | 1 no such paint, 2 the other side's |
| `-1 ups ..`, `<slot> up ..`, `<slot> refused up ..` | only when `on` names `upgrades`: a proposal, [SERVER_TANK.md](SERVER_TANK.md) |

### Events
Only people on a side, only while a battle runs (`roundwon`: at its end). The map names no amount.

| Event | When |
|---|---|
| `kill`, `killbot` | an enemy person, an enemy bot. Not for a shot out of the own base over more than 2500 u |
| `gunkill` | an enemy person killed from the gunship seat, instead of `kill` (a bot stays `killbot`) |
| `assist` | 40 damage or more in the last 10 s before somebody else's kill |
| `capture` | a flag taken: each man in the circle |
| `defend` | on top of the kill: he or the victim within 450 u of an own flag |
| `aircraft`, `airassist` | the enemy gunship brought down; a fifth or more of its damage, not the last hit |
| `tank`, `tankassist` | the same for a tank that has a crew, or had one in the last 20 s |
| `bike`, `bikeassist` | the same for a motorbike (new 28 Dec 2026, simulated; a plugin that does not know them ignores them) |
| `repair` | a quarter of an own tank's health repaired (only damage by the enemy) |
| `resupply` | his crate gave ammunition to a teammate who needed it; at most 8 a round |
| `roundwon` | on the winning side, there for 120 s or more, not AFK |

`<how>`: `small` rifle, machine gun, pistol; `sniper`; `knife`; `grenade`, fire too; `launcher` tank and air rockets; `aagun` anti-air gun; `mine`; `tankgun`; `tankmg` roof gun; `runover`; `gunship`; `other`.
`<class>`: `crew` for `tankgun` `tankmg` `runover` `gunship`, `support` for `mine`, else what he is.

No event: killed for standing in the enemy's base, the knifed guest, an empty tank sabotaged (unless it had a crew in the last 20 s: then `tank`), team kills.

## Server to map

| Payload | Effect |
|---|---|
| `on.1.<version>.<flags>.<features>` | the plugin is here. Flag 1 = it puts the models on. Features `skins`, `shop`, `credits` (and `upgrades`), joined by `-`. Each `on` is the whole truth |
| `p1.<n>` | answer to `ping` |
| `g1.1`, `g1.0` | the map's own guns, or CS2's. The first one of a map load counts, only in the first round. Never sent = own guns |
| `i1.<id>.skin.<side>.<classes or all>.<path>.map` | a uniform inside the map; `path` without `models/` and `.vmdl`. Taken only if this build has the model |
| the same without `.map` | a uniform of the server's own pack, at most 24; the server must have loaded it |
| `w1.<slot>.<side>.skin.<class>-<id>...` or `.0` | all he wears on that side |
| `w1.<slot>.<side>.vehicle.tank-<id>` or `.0` | the paint of a tank he is the first to drive |
| `m1.<slot>.<0 or 1>` | his model is on (1) or waits (0) |
| `u1.<slot>.tank.<number>.<word>-<level>...` | tank upgrades: a proposal, no plugin sends it |

Any other payload is ignored without a line. Example: `cf_mail.12.i1.cfwpilot.skin.ct.crew-rifleman.player/gmod/cfwpilot/cfwpilot.map`, then `cf_mail.31.w1.7.ct.skin.crew-cfwpilot.rifleman-cfwpilot`.
`guest_hurt` on `cf_script` belongs to the map itself: do not call it.

## What a shop can sell

Uniforms, each with the model `models/player/gmod/<id>/<id>.vmdl` inside the map:

| Id | Side | Name | Classes |
|---|---|---|---|
| `cfwpilot` | ct | Gunship pilot, skull helmet | crew, rifleman |
| `cfwchem` | ct | US chemical troops | support, rifleman |
| `cfwnbc` | ct | British NBC assault | support, rifleman |
| `cfwcommando` | ct | US commando | rifleman, sniper |
| `cfwgunner` | ct | US machine gunner | support |
| `cfwpara` | ct | Bundeswehr paratrooper | rifleman, crew |
| `cfwsnow` | ct | Snow sniper | sniper |
| `cfwmp` | ct | Military police | rifleman, crew |
| `cfwgeneral` | ct | US general | rifleman, crew |
| `cfeofficer` | t | NVA officer | rifleman |
| `cfevdv` | t | Soviet paratrooper | rifleman, support |
| `cfespetsnaz` | t | Spetsnaz | rifleman, sniper |
| `cfechem` | t | Chemical troops | support, rifleman |
| `cfetanker` | t | Tank ace | crew |
| `cfeghillie` | t | Moor sniper | sniper |
| `cfearmour` | t | Assault engineer | support |
| `cfegunner` | t | Soviet machine gunner | support |
| `cfepilot` | t | Gunship pilot, leather helmet | crew, rifleman |
| `cfegeneral` | t | Soviet general | rifleman, crew |

Tank paints: `cfwwinter` (ct, material group 1), `cfwplain` (ct, 4), `cfwcity` (ct, 6), `cfwgold` (ct, 8), `cfewinter` (t, 1), `cfeplain` (t, 4), `cfeparade` (t, 6), `cfegold` (t, 8). The map goes by the id.

Gun skins: group 0 as issued, 1 arctic, 2 gold, 3 autumn, on these twelve (T / CT):

| | East | West |
|---|---|---|
| rifle | MPi-AK-74N `weapon_galilar` | G3A3 `weapon_mp5sd` |
| rifle, reward | MPi-KM `weapon_ak47` | G41 `weapon_m4a1` |
| machine gun | RPD `weapon_negev` | MG3 `weapon_m249` |
| sniper's rifle | Mosin PU `weapon_ssg08` | SSG 69 `weapon_ssg08` |
| sniper's reward | SSG 82 `weapon_awp` | L96A1 `weapon_awp` |
| pistol | Makarov `weapon_glock` | P1 `weapon_hkp2000` |

**Not to be sold, given or changed here:** `weapon_ump45`, `weapon_mp9` (tank rockets), `weapon_xm1014`, `weapon_sg556` (air missiles), `weapon_taser` (SUPPORT's torch), `weapon_g3sg1` (gunship seat), `weapon_p250` (tank driver). Knives are the players' own.
Streaks stay in the map: 3 kills grenades, 5 the better rifle (SUPPORT: rockets), 6 the gunship seat (a capture or a tank counts 2, a defence 1 more).

## Chat, console, cvars

- Chat: `!class [word]`, `!rifleman` `!infantry` `!rifle` `!assault`, `!sniper` `!scout`, `!support` `!mg` `!engineer`, `!medic` `!doctor`; `!spawn <a to e, or base>`; `!crate` `!ammo`; `!gunship`. `!bench` and `!xhair` only on a listen server. No answer to any other word; no `!help`, no `!bots`.
- Console: `cf_gun_skin <0 to 3>`, a test, only with `sv_cheats 1`.
- The map's console lines begin with `[cf] `; one a minute is `[cf] perf: ...`.
- Bots: none by themselves; only the server's `bot_quota` and `bot_add`.
- Set once at the start (`CONFIG.CVARS`) and held against the mode's cfg (`CONFIG.ROUNDCFG.ENFORCE`): both lists are in [src/00_cfg_core.js](../src/00_cfg_core.js). `mp_timelimit` and `mp_maxrounds` are the server's; both 0 end a match after one round.
- `mp_taser_recharge_time`, `mp_death_drop_taser`, `mp_weapons_allow_zeus` are changed for the torch and stay so after the map: the other maps' cfgs must set them back ([SERVER_TANK.md](SERVER_TANK.md)).
