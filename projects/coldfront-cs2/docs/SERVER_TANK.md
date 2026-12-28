# The tank and a server's shop: paint and upgrades

AI-generated (Claude) for skink52. The map's half is built (`src/34_tank_up.js`) and simulated (`node test/test_tank_up.mjs`). Nothing here has been seen in the game.
The plugin's half: paint needs a setting and catalog items; upgrades need new plugin code. This file is the proposal for both.

The map sells nothing. It has no price, no list for players and no menu. It says what it can show and do; the plugin says who has what. Without a plugin every tank wears the standard paint and has
the numbers of `src/05_cfg_tank.js`.

## In short

| | Paint | Upgrades |
|---|---|---|
| Message words | the bridge's own kind `vehicle`, key `tank`: nothing new | new: feature `upgrades`, `ups`, `up`, `u1`, kind `up` in `refused` |
| Works with today's plugin | yes, once the profile has `"Vehicles": ["tank"]` and the catalog has the items | no: it never names the feature, so the map never sends the new words |
| Belongs to | the first driver at the pad; stays on that tank until it is lost | the driver, while he drives |
| Limits are kept by | the model: a paint it does not have is refused | the map: levels 0 to 3, every factor inside `CONFIG.TANK.UP.LIMIT` |

Line format as everywhere on the bridge: out `echo cf_evt <slot> <op> [args]`, in through `cf_srv`, words split by `.`, pairs by `-`. At most 9 ids in one argument.

## Paint

The looks are in the models. `models/tanks/parts.json` (`paints`) is the only list; `tools/export_layout.py` copies it to `LAYOUT.models.tank_<side>.paints`. Each paint has a clean and a damaged skin for hull,
turret, barrel and roof gun, and its own belts.

The id on the wire is `cf` + side (`w` West/ct, `e` East/t) + the paint's id, because a catalog item has one side:

| Item id | Side | Shown |
|---|---|---|
| `cfwwinter`, `cfwplain`, `cfwcity`, `cfwgold` | `ct` | lime wash; one colour; city; gold |
| `cfewinter`, `cfeplain`, `cfeparade`, `cfegold` | `t` | lime wash; one colour; parade; gold |
| `cfwcamo`, `cfecamo` | | the standard paint: not listed, but taken when sent |

An id in `PAINT.NOT` is kept back: not listed, refused with 1. The list is empty now. Winter, parade and gold bring wheels of their own (belts from `tracks.base`).

```
map -> plugin   -1 items vehicle <the eight ids, joined by ->             after an `on` that names `shop`
map -> plugin   7 wear ct                                                as for skins; one question for all kinds
plugin -> map   w1.7.ct.vehicle.tank-cfwcity                             his paint for that side
plugin -> map   w1.7.ct.vehicle.0                                        none: the standard paint
map -> plugin   7 refused vehicle tank cfwneon 1                         once for each id
```

Rules on the map:

- The first human who takes the driver's seat gives the tank his paint, if it stands within `PAINT.HOME` (300 u) of its pad and is undamaged. If he has none, it stays standard and the next driver does not change it.
- While he sits there and it has not left, a late or a new `w1` still counts. After that nothing changes it until it is lost. The next tank is standard again. So is one that is fetched home because it was left alone.
- A `w1` in which nothing can be read (no `<machine>-<id>` and no `0`) changes nothing: he keeps what he has. An empty or odd slot field is nobody.
- Bots and the man at the roof gun do not choose.
- From half its health down it shows the damaged skin of the same paint; the clean one comes back at three quarters. **This also happens without a plugin.**
- Side change: the paint for the new side is asked for. Plugin gone: painted tanks keep their paint until they are lost.

This differs from the bridge's general rule for vehicles (the skin follows the man in the seat and comes off when he leaves). A tank changes drivers in the middle of a fight, and one that changes colour there confuses both sides.
The plugin needs no change for it, but a shop text should say "on the tank you are the first to drive".

Item for the plugin's catalog (price and name are the server owner's):

```json
{ "Id": "cfwcity", "Kind": "vehicle", "Name": "<name>", "Side": "ct", "Keys": ["tank"], "Maps": ["coldfront"], "Value": "skin:6" }
```

`Value` is for the plugin's records: the map goes by the id and takes the skin numbers from its own model.

## Upgrades

Six, each with levels 1 to 3. A level is all the plugin ever sends.

| Word | What it does | 1 | 2 | 3 |
|---|---|---|---|---|
| `armour` | gunship 40 mm and 105 mm near misses | -8 % | -8 % | -8 % |
| | support launcher on the front | - | -5 % | -5 % |
| | crewman's launcher on the front | - | - | -5 % |
| `gun` | reload (5 s) | -3 % | -5 % | -8 % (4.6 s) |
| `turret` | turning and laying | +5 % | +10 % | +15 % |
| `engine` | top speed | +2 % | +4 % | +6 % |
| | pulling away | +7 % | +14 % | +20 % |
| `tracks` | stop and crawl after a mine (3 s + 8 s) | -10 % | -20 % | -30 % |
| `repair` | health a mechanic or the bay gives | +10 % | +20 % | +25 % |

- They count while he sits in the driver's seat. At the roof gun or on foot they do not. So `repair` helps when somebody else repairs while he stays in.
- A change of seat never gives or takes health: armour is a factor on the damage of a hit, not more hit points.
- A round that is being loaded takes as long as it began. A mine's stop is set when it goes off.
- The splash, the shell's damage, its speed and its spread cannot be upgraded.

### Why armour does so little

A tank has 1,000 hit points, and most hits are a whole part of that: 200, 250, 500, 1,000. One percent less of a hit from the rear would already make two shells out of one. So the factors touch only the hits that take
four or more, and none of them adds more than one hit there (two of 17 for the 40 mm).

| Hits to destroy a full tank | Standard | All at 3 | Time |
|---|---|---|---|
| Tank shell, front / side / rear | 3 / 2 / 1 | 3 / 2 / 1 | 10 / 5 / 0 s from a standard gun; 9.2 / 4.6 / 0 s from a gun at 3 |
| Support launcher, front / side / rear / top | 5 / 3 / 2 / 3 | **6** / 3 / 2 / 3 | |
| Crewman's launcher, front / side / rear | 4 / 3 / 2 | **5** / 3 / 2 | |
| Mine | 3 | 3 | |
| Gunship 105 mm, direct | 2 | 2 | 20 s |
| Gunship 105 mm, near miss | 5 | **6** | 80 -> 100 s |
| Gunship 40 mm | 17 | **19** | 57 -> 67 s with its clips |

Mixed hits can also come out one hit apart. Tank against tank, everything at 3 against nothing: 54 % won in the calculation (7 of 10 shells hit; 60 % front, 35 % side, 5 % rear), 65 % if both stand front to front
and nobody misses. In the simulated duel with the script's own guns the upgraded tank wins when both fire together, by about 0.8 s; a plain tank that fires 1.2 s earlier wins.

### Messages

```
plugin -> map   on.1.<version>.<flags>.skins-shop-credits-upgrades       the feature word: from here on the map may send the new ones
map -> plugin   -1 ups tank armour-3 gun-3 turret-3 engine-3 tracks-3 repair-3      what there is, and the highest level
map -> plugin   7 up tank 41                                             what has he? 41 = the number of this man
plugin -> map   u1.7.tank.41.gun-2.engine-1                              all he has: what is not named is 0
plugin -> map   u1.7.tank.41.0                                           nothing
map -> plugin   7 refused up gun 9 5                                     once for each word and code
```

- `up` is asked for every man on a side, 5 s apart at first, then once a minute until an answer comes. The plugin may send `u1` at any time, for example after a purchase: it counts at once, also while he drives.
- **The answer repeats the number.** Slots are used again: an answer that comes late, for the man who has just left, carries his number and counts for nobody. A `u1` without a number is still taken for whoever has the slot.
- `u1` has no side: the levels are the man's, for West and East.
- Every `on` is the whole truth. One without `upgrades` ends them at once. So does a plugin that stops answering; no tank gains or loses health by it.
- `u1` for a bot, for nobody, for a machine other than `tank`, or with nothing readable in it changes nothing.

### Codes of `refused`

`<slot> refused <kind> <key> <id or level> <code>`

| Code | `vehicle` | `up` |
|---|---|---|
| 1 | no such paint here (or kept back) | no such upgrade here: left out, the rest counts |
| 2 | a paint of the other side | - |
| 3, 4 | not used (skins: wrong class, model not loaded) | - |
| 5 (new) | - | level above the highest: he gets the highest |

## What the plugin must check

1. He owns it, and his SteamID is the slot's now: slots are used again.
2. The kind is switched on for this server. Whether upgrades are sold at all, for what, and whether they are earned or bought is the server owner's decision. They change the battle; paint does not.
3. Item id, side and key fit: `tank` in the profile's `Vehicles`, `Side` the side of the id's third letter. Sell only ids the map has listed.
4. Send `upgrades` in `on` only when the plugin reads `ups` and `up`. A plugin of today calls them bad lines.
5. Levels as whole numbers, 1 up to what `ups` said; words only from `ups`. The map's list may change with a new version.
6. No values, ever: the plugin sends a level, the map knows what it does. A field with a factor would be ignored.
7. `refused` is a log line for the server owner, not a refund.
8. At most 16 arguments in a line and 255 characters in a payload; all six upgrades need about 60.

## SUPPORT's blowtorch: what a plugin must leave alone

The map's script does all of it ([SCRIPT_WEAPONS.md](SCRIPT_WEAPONS.md), "Torch"). There is no new message, and it works the same without a plugin.

- `weapon_taser` is the torch on this map. A shop must not sell or give it here: another class loses it within a second, SUPPORT at the first seat, mounted gun or new life, and it hurts nobody. Knives are the players' own; neither the map nor a plugin touches them for this.
- The three settings `mp_taser_recharge_time 1000000`, `mp_death_drop_taser 0` and `mp_weapons_allow_zeus -1` are set by the map and set again when they change. A server's own files for this map should leave them out.
- They stay on the server after this map (inferred). Put `mp_taser_recharge_time 30`, `mp_death_drop_taser 1` and the number of Zeus you want in `mp_weapons_allow_zeus` (1 is the default) into the files of the **other** maps or modes, or a Zeus there never charges again. To test: change from this map to a stock one and type `mp_taser_recharge_time` in the server console.
- `repair` stays the same event (a quarter of a tank's health, enemy damage only, each new tank for itself). It comes sooner with the torch, so check the cap on it.
- The upgrade `repair` also counts for the torch: 15 % a second becomes up to 18.75 %.
- Optional, for a dedicated server that does not use the map's `weapons.vdata`: set for `weapon_taser` the torch's model, range 1, first clip 1, largest clip 2. Nothing else, and no repair numbers. Without it the tool looks like a Zeus.

## Limits kept by the map

`CONFIG.TANK.UP.LIMIT`: damage taken 0.92 to 1, reload 0.9 to 1, turret 1 to 1.2, top speed 1 to 1.08, pulling away 1 to 1.25, stop after a mine 0.6 to 1, repair 1 to 1.3. They hold even when `TREE` is edited badly.
Effects without a limit do nothing. `UP.ON: false` switches it off on the map whatever the plugin says; `PAINT.ON: false` does so for paint and for the damaged look.

## Later, not built

- **Smoke launcher**: needs new entities for each tank in the map (a pool of smoke effects), a key, and a rule for what bots see through it.
- **Optics** (zoom at the sight): needs a camera change that has to be tried in the game first.
- **Another standard paint**: `PAINT.STD` names it; `NOT` does not hold it back. `camo` is then listed for sale as `cfwcamo`, `cfecamo`, or goes into `NOT`.
- **Paint on the wreck**: the wreck has one look.
