# mg_coldfront: the design

AI-generated (Claude) for skink52, 22 Dec 2026. Fixed inputs: [DECISIONS.md](DECISIONS.md). Layout data: [`../data/layout_blockout.json`](../data/layout_blockout.json).
Pictures: [`img/`](img/). What four reviewers found and what was done about it: [DESIGN_REVIEW.md](DESIGN_REVIEW.md).

**Status of the numbers.** Nothing here has been seen in CS2. Times, sight lines, cover, light and triangles come from our own layout tool, which measures the plan as grey boxes.
Round lengths come from the project's match simulator on a synthetic map, not on this layout. "Simulated" means one of these two. Look, light and effort are plans.

Units are Source units (u). Map centre is 0, 0; +x is east, +y is north. A man runs 225 u a second.

![Top view](img/01_top.jpg)

---

## 1. The map in short

**October 1987, the first morning of a war. A border town in a potash valley, with a white mountain of salt behind it under a dark sky.** 32 men a side fight over a farm, a mill,
a market, a roundhouse and a checkpoint. Tanks own the road round the old town. A gunship circles over it for a minute at a time, and somebody has to go and shoot it down.

| | |
|---|---|
| Play area | 10,000 x 8,000 u, corners and flanks trimmed; the map box is 11,200 x 9,200 u and 4,300 u high |
| Flags | five; A and E near the bases, B, C and D contested |
| Tanks | one a side, a second one for the side that is losing |
| Gunship | one in the sky at a time, one minute, at most three a side in a round |
| Houses | 84 buildings, 22 of them open to players; 37 form the old town |
| Round | 14 to 17 minutes with 64 players, 12 to 17 with 10 to 16 (simulated), 30 at most |

### Where it comes from
Five designs were drawn and judged. This one is built on *Combined Arms First*, because it was the only plan where men, tanks, launchers, anti-air guns and the gunship all want
the same ground, and where three flags are truly contested (1-3-1). The best parts of the others were taken over:

| From | Taken |
|---|---|
| The Brook | water is quiet, streets are loud, tanks go round; the border wall through the market; gate rooms; two storm drains and the cellar under the market |
| Three Rooms and Two Walls | field edges that hide what is behind them; the two halls between the outer lanes with neutral repair bays; the roundhouse |
| The White Mountain | the salt heap in both sides' first look; the house with the border through its kitchen; one floor and one stopped-morning scene for each flag |
| Der Weisse | lamps in the world that say "gunship", not HUD text; crash places in view; tank bends of 45 degrees with room behind them |

Left out: two flags close to each base (2-1-2), a tank flag as a home flag, charge meters, breakable walls in version 1.

---

## 2. The ground

```
 radar hill, radome                                             EAST BASE
    [AA gun]         north road, crest                             |
     B LINE HOUSE ~~river~~~   chapel lane     E BORDER CROSSING   | patrol road
  ~~~~river~~~~\\bridge\\   (  ring road  )    slab road, tower    | depot (repair)
  field lane  meadow     (  C MARKET, no tanks )      ====rail bank====
  forge (repair) |        (  church on the axis )  \crossing\  D ROUNDHOUSE
     A ESTATE FARM         mill lane                south road, crest   [AA gun]
  WEST BASE                                              potash mill, shafts, white mountain
```

1. **The bases stand in opposite corners.** The front runs across the map, not along it.
2. **The old town is a plug in the middle.** A tank cannot enter it and cannot see through it. The **ring road** round it is 8,640 u of cobbled street between closed rows of houses.
3. **Two lines cut off two corners**: the river in the north-west, the rail bank in the south-east. Each has three tank crossings: the town one (bridge, level crossing) and one
   near each side's outer road. Men cross where they like: they wade, or climb the bank.
4. **Behind each line lies one flag and one anti-air gun.** Whoever holds B or D decides whether a gunship lives.
5. **Openings, roads, bases and distances are the same for both sides**, turned by 180 degrees. **What stands on them is not.** 12 % of the buildings have a twin on the other side (limit 35 %).
   West: farm yards, straw, stone banks, red roofs. East: a slab road, concrete panels, a customs block, steel. North-west: water and spruce. South-east: ballast, brick and salt.

### The old town
26 houses stand inside the ring and 11 on its outer side. They form rows turned to the street, with their gables to the market, so the square narrows like a funnel towards both gates. Garden walls no longer make the
street; house fronts do. The church (nave and choir 680 x 460 u, tower in front of it, 1,050 u to the tip) stands on the axis of the salt bridge: from the bridge it is the picture of the town.
The town hall is turned to the market and stands on two rows of four columns.

### The border
One line, `border` in the layout file, 16 points from the river to the south-east play line. It comes down the river, passes through the mill kitchen, leaves by the salt bridge, crosses the ring and both posterns, cuts the market
as a white wall between the columns of the town hall, and goes out along the rails past the roundhouse. What marks it everywhere: a mesh fence of 150 u with three wires, a raked strip 80 u wide, striped posts every 240 u,
one watchtower and one observation bunker. This morning 60 % of the fence is torn down; the eight breaches are the ways through. Fence stands only where it closes no measured gap.
Flag E is the checkpoint behind the line, as real ones were.

### Names
Working name of the town: **Kalbrode** (Kali = potash, -rode = a clearing). Two quick web searches found no place of that name; check once more before it goes on a sign. The town
plan, coat of arms, shop names and unit numbers are invented. No real town is copied.

---

## 3. The flags

Capture: a circle, 160 u up and down from the flag. The rule is in section 6. "Cover from the air" is the share of the circle and of the gunship's lap in which a man is hidden (limit 45 %, simulated).

| Flag | Place | Radius | On foot from west / east | Cover from the air | Tank |
|---|---|---|---|---|---|
| **A Estate Farm** | -2300, -1240 | 360 | 12.6 / 36.6 s | 77 % | shells it, cannot enter |
| **B Line House** | -1890, 1565 | 400 | 25.2 / 29.5 s | 68 % | drives in |
| **C Market** | 0, 0 | 380 | 24.2 / 24.7 s | 77 % | never |
| **D Roundhouse** | 1896, -1572 | 400 | 28.8 / 24.6 s | 58 % | drives in |
| **E Border Crossing** | 2300, 1240 | 360 | 36.5 / 12.6 s | 73 % | sees in, cannot enter |

Neighbours are 2,453 to 2,840 u apart, 11 to 14 s on foot, with 3 to 5 separate ways each. Each flag asks a different question.

**Deploy points.** Each flag has eight for each side, in two groups of four (`flags[].spawns`). They lie outside the circle, on the owner's side where the ground allows it, and the flag they serve is the nearest one. No point is seen from tank ground
or by an AA gun; the gunship sees them for at most 20 % of its lap. Nets on poles cover five of the groups. The script takes the group with no enemy within 350 u; if both have one, that flag is closed for deploying.

### A Estate Farm: who opens the yard?
![Farm](img/11_A_estate_farm.jpg)
A walled yard: manor house north, great barn east, stable west, sheep shed south, a chestnut in the middle. Two gateways and two house ways lead in. Tanks see 53 % of the circle from all their ground together,
and must be hunted from the stable windows and the orchard. Floor: cobble worn to mud, straw. Stopped morning: milking stools, steaming churns, a radio still talking.

### B Line House: win it in ten seconds, lose it in five
![Bridge](img/12_B_bridge_line_house.jpg)
A water mill with the border painted across its kitchen floor and over the laid table. The old salt bridge (496 u wide, hump of 46 u, parapets of 60 u, one main arch 200 u wide for men, a blind flood arch on each side) brings a tank
straight into the circle. The hump hides it until it is close and shows its belly for a moment. The river bed, the weir plank and the tannery let men get beside and behind it.
Floor: wet cobble with flour in the joints. Sound: the mill wheel, always.

### C Market: no tank, so what is it for?
![Market](img/13_C_market.jpg)
A funnel-shaped square. The flag stands under the town hall. The **border wall** (140 u high, white, broken in five places) runs between the columns, so the square is two rooms with holes. Alleys and two street gates
(bus and lorry across them, bollards), and two **gate rooms** over the streets that look at the ring and at the market. Each gate room has two exits and sees 28 and 26 % of the circle, so it is a post, not a throne.
- **The Vault**: a salt cellar under the square, 420 x 260 u, two rows of pillars, one stair from the bailiff's house and one from the church choir. It is 200 u down, outside the capture height, so nobody holds the flag from there.
- **Two storm drains** lead from yards outside the ring into the bailiff's house and the church. Each mouth is a stair 96 u wide and 290 u long behind a 48 u curb, under a sheet roof. They are the tank-proof way in when a tank sits on the ring.
Tanks besiege from the ring and see 48 % of the circle from all places together. Floor: large sett in fans. Stopped morning: market stalls half set up, church clock at 5:47.

### D Roundhouse: the tank as a moving wall
![Roundhouse](img/14_D_roundhouse.jpg)
Three stalls in a brick arc, a turntable pit with a small works locomotive jammed across it (our own model, 900 mm gauge, because the stock shunter is 402 u long and does not fit), a signal box, a goods shed, a conveyor over the tank road.
A tank works the yard west of the pit and gives its men cover over open ballast. The pit (52 u deep, rim wall 52 u, rail posts at the steps) is where men hide from it. The **rail bank** is a solid bank 64 u high; the road crosses it
on three ramps. The **night train** stands on it, two coaches with the lamps still lit. Floor: ash and ballast, oil. Stopped morning: coffee and a timetable in the signal box, still lit. The upper room of the signal box is closed.

### E Border Crossing: close the last hundred metres
![Border](img/15_E_border_crossing.jpg)
**Not a second farm.** A straight slab road, 340 u wide, runs west to east through the flag, with buildings on two sides only: the customs and barracks block (three storeys, flat roof) north, search garage and guard house south. A canopy over the lanes,
booths, queued cars, concrete slaloms, hedgehogs and the watchtower stand on the road. Barriers and concrete keep hulls out; tanks see 57 % of the circle from all their ground together. The attacker walks the last stretch between the cars.
Floor: concrete slabs with tar joints, a white line and salt dust. Stopped morning: open boots, a suitcase, a stamp still inked.

---

## 4. Bases

West (-4430, -3380), east (4430, 3380). 32 spawns, 82 u apart, each with its own look direction, a radio and a briefing room (`lobby`) in the layout file.

- Yard with barracks, motor pool, store, field lorries. The two bases use different buildings: the west is an estate yard taken over by the army, the east a guard company's block with an L-shaped barracks.
- **Exit**: a wide gate for tanks and men, plus two gaps for men; the ways out spread over 115 degrees.
- **Two tank pads**: (∓3650, ∓2720) and (∓3660, ∓3080). A painted box, a number, a floodlight. Repair pad inside the gate at (∓3800, ∓2560), bay radius 200 u.
- **Kill zone** (`bases.*.kill_zone`): the base polygon with both pads and the repair pad in it, plus a disc of 230 to 330 u outside each gap. An enemy in it is warned at once and dead after 6 s, crews of tanks and bikes too (28 Dec). Outside it, **no place on the map sees a spawn**
  (about 1,660 places a side checked; the first version had 102 such places).
- **A fresh tank on its pad cannot be hurt** until it has moved 300 u or 10 s have passed after somebody took the seat. Reason: enemy tank ground sees the pads over 2,900 to 5,250 u and no screen closes that without closing the gate too.
- 8 s of spawn protection, over at the first shot; rifle fire out of the own base weakens from 1,800 u on and is down to a quarter at 3,000 u.
- The gunship does no harm to men inside their own kill zone.
- **First look**: both sides see the white mountain on the way to the front.

![West gate](img/09_west_gate.jpg) ![Patrol road](img/10_patrol_road_white_mountain.jpg)

---

## 5. Ways through the map

### Tank roads
![Tank ground](img/02_top_tank_ground.jpg)

| Road (west / east) | Drive | Character |
|---|---|---|
| Ring | 28 s a lap | cobbled street, duels at 400 to 1,100 u |
| West road / east road | 9 s | avenue past the home flag, most shade from the air |
| Field lane / patrol road | 17 s | long way round to the home end of the river or rail line |
| South road / north road | 13 s | to the far barrier flag, over **the crest** at x -1690 / +1690 |
| Mill lane / chapel lane | 3 s | ring to outer road |
| Bridge street / yard street | 4 s | into B / D |
| Beet cut / co-op cut | 10 s | hidden way behind the crest |
| Meadow / lorry park | 4 s | hull-down place between two lanes |

Measured clear width: 260 u or more everywhere, bridge 472, rail crossings 410. Steepest slope 22.8 degrees. The hull, swept along every road, touches nothing.
First arrival at B: 20.5 s west, 19.1 s east. At D: 20.7 and 20.2 s.

**Every duel place has an answer.** Reload is 5 s and three front hits kill, so a duel lasts 10 to 15 s, long enough to break off.
- *Crest*: the first tank over it shows its belly. The cut behind it brings another out on its flank.
- *Ring corner*: whoever waits, reversed, shoots first. Drive round the other way.
- *Bridge hump*: men in the river bed.
- *Level crossing*: stone faces and wagons frame the hull from both sides.

**What a man learns by looking**: dark hard road = tanks. Grass or mud between walls = men. Granite post, bollard, rail post = no tank. This is never broken.

### Men only
- River bed (B) and wagon walk (D), along the line and under or beside the roads.
- Two flank paths outside the roads, from each base to the gun on its side of the map. South: timber yard, beet clamps, allotments, cemetery, ballast yard. North: tractor station, panel store, kennels, post store, bunker, reeds.
- Gun paths from each AA gun to B and D, about 4 s.
- Alleys, drains, posterns in the town wall, gaps in every field edge (110 to 130 u).
- Every point of these routes was checked for free ground. Every door has 64 u free on both sides, every wall gap at least 48 u.

### What makes a field edge
The first plan used 97 walls of the same height. Now 46 remain at 124 u (15,964 u of 55,353 u, 65 % less than before). The rest are what a border valley has: open sheds, wood stacks, silage clamps, a dyke, field walls of 90 to 110 u, wagon lines,
panel walls of 130 to 160 u only at the depot, E and the rail yard. No cover shape is used more than three times along one road.

### The end of the map
26 stretches (`edge` in the layout file), each with a visible reason, a full-height player clip and a vehicle clip 32 u inside it:

| Where | What stops you |
|---|---|
| Bases | wall or panel wall 230 u with wire |
| South and south-east | double mesh fence with mine signs; the works fence and the 35 degree spoil slope |
| North-west | spruce wood going up the radar hill |
| River | reed belt, deep water, fence |
| North and east | flooded ditch, slab field wall, ploughed land behind |

Ground goes on for at least 600 u, mostly 1,000 u and more, behind every stretch, then a low spruce ridge and the 3D sky. On it stand 18 cheap farm houses, spruce blocks, field strips, seven power masts, and the river, rail and road simply continue (`vista`).
**Clip rule**: no roof, wall top or wagon top is a place to stand unless it is named as one. `create/autoclip.py` makes the clips, then a climb test with bots proves them.

### Sight and cover (simulated)
- Views over 2,000 u: 3.8 % of all views. Over 3,000 u: 0.9 %. Longest line 5,219 u, from the west field to the north road; no spawn is on it.
- Longest open crossing on any quick way: 352 u, tool step 8 u, limit 350.
- 8 % of the ground is more than 160 u from cover.
- First enemy in sight 20 s after the start.

---

## 6. Rules and numbers

Source of truth is `src/00` to `09` (`CONFIG`); this is the readable copy. **Rows marked * are changes this design asks for and the script does not have yet**; the work order with old and new values is in [DESIGN_REVIEW.md](DESIGN_REVIEW.md#work-order-for-the-script).

### Match
| | 20 players or more | under 20 players * |
|---|---|---|
| Start | 15 s in the briefing room (12 s in the first round) | same |
| Flags | all five | only B, C, D. A and E open 20 s after the 20th player and stay open |
| Tickets | 150 + 22 x players a side (854 with 32) | 30 + 22 x players a side |
| Bleed starts at | the third enemy flag | the second |
| Bleed | 0.62 a minute for each flag from there on and each player a side. With 32 a side and three flags: about 20 a minute | same |
| Tanks | one a side from 0:45, back 100 s after a loss; the second under 40 % of the tickets | one a side from 2:00, back after 240 s, never a second |
| Gunship | up to 3 a side | at most 1 a side |
| End | tickets at 0, or 30:00 | same |

- **No bonus for the leader ***: respawn waves are 6 to 10 s for both sides, whoever holds more. If a side has one flag or none, its waves may later be shortened, never the other way round.
- The rule set is chosen at the start of a round and does not change in it, except that A and E open.
- **Capture ***: progress = (attackers - defenders) in the circle, at most 4 men, 48 man-seconds: 12 s for four. It stops only when both are equal. One man can slow a squad, not freeze a flag. Tank and gun crews do not count.
- **Deploying at a flag ***: closed while enemies in the circle equal or outnumber the owners, or while both groups have an enemy within 350 u (700 let one man in the circle of A or E close both). One man in the bushes no longer closes it.

### Classes
| Class | Limit | West | East | Better gun (streak 5) | Extra |
|---|---|---|---|---|---|
| Infantry | none | FAMAS | Galil | M4A4 / AK-47 | |
| Sniper | 5 | SSG 08 | SSG 08 | AWP | |
| Support | 4 | MG3 | PK | none, gets grenades again | ammo crate, 2 rockets, 2 mines, blowtorch (repairs three times as fast) |
| Medic (28 Dec) | 4 | as infantry | as infantry | none, gets grenades again | health box: 50 health to a man of his side, 30 s between two; same rules as the crate |

Everybody: 50 armour, helmet, pistol, one medi-shot at each deploy. The ammo crate is free, one a man, 45 s cooldown, 12 refills. Anybody may drive, take a launcher from a rack or man a gun.

### Streak rewards (kills since the last death)
A capture counts 2 more, a defence 1 more, a destroyed crewed vehicle 2. **Kills from the gunship seat count nothing ***: no streak, no token.

| At | Reward |
|---|---|
| 3 | frag and smoke |
| 5 | the better gun of the class |
| 6, or one captured flag | one gunship seat |

A toast names it, `F` takes it. It never swaps a gun by itself. Death, team change and leaving end everything. **The map has no shop, points or prices.**

**The gunship seat ***
- One token for each capture, to the man who spent most time in the circle, not to everybody in it. None for a flag that was neutral, none before 3:00.
- It lives 90 s. The clock stands still while he waits in the queue, and he may not wait in his own kill zone.
- One man a side is next. The briefing board and the toast say who. While somebody else waits, nobody gets a second sortie in the same round.
- Leaving the seat ends token and streak, exactly like a death.

### Tank
| | |
|---|---|
| Hull | 300 x 146 x 105 u for both; Leopard 1A5 class west, T-55AM class east |
| Speed | street 300, open road 400, field 240, reverse 150 u/s; turn 45 deg/s standing, 36 moving |
| Gun | reload 5 s, turret 50 deg/s, +18 / -8 degrees, blast 110 to 260 u. Under 20 players *: reload 7 s, blast to 200 u |
| Seats | driver and gunner in one; a second man on the open roof gun |
| Health 1000 | rack rocket: front 200, side and top 340, rear 500 (five, three, two hits). Tank shell: front 340, side 500, rear 1000. Mine 400. 105 mm from the air: 500 direct |
| Men | pushed aside under 140 u/s, hurt from 140, killed from 200. Friends never |
| Repair | one man at the rear: 5 % a second by hand, 15 % with SUPPORT's blowtorch, nothing in the 10 s after a hit; or a repair bay: own base, or the neutral **forge** (-3430, -640) and **depot** (3430, 640) |
| Giving the seat to others * | the driver is put out after 40 s in the own base or a repair bay at full health, or after 60 s without a shot, a hit taken or 600 u driven; no tank for him for 90 s. Two tanks lost in a row: he waits until somebody else has driven one |

Hull form: players pass, bullets stop, the script glides men aside (`excl`). Never a plain solid hull: it trapped 20 of 24 men in the CS2 test yard. `solidpush` is the proven stand-in.

### Launchers, mines, AA guns
- Racks: anti-tank at every flag and base, anti-air beside each AA gun. Three tubes, one back every 15 s.
- Anti-air missile: 200 damage, 1.5 s to lock.
- Mines: two at a time, 1.5 s to lay, not on a tank pad.
- Two neutral AA guns: **radar hill** (-1600, 2480) and **works** (1600, -2480), 2,951 u from the centre. Each reaches 99 % of the lap. 10 rounds a second, 6 damage a hit, hot after 4 s.
- **They shoot at the sky only ***: lowest elevation +10 degrees. With that, no gun sees any part of a flag circle (0 % at all five, simulated). DECISIONS allows 8 to 85; 10 is needed because of the mounds they stand on.

![AA gun](img/17_AA_gun_radar_hill.jpg)

### Gunship
| | |
|---|---|
| Flight | circle on the map centre, radius 3,200, height 3,200, 60 s a lap, 60 s on station. Wing tips stay 920 u inside the map box |
| Supply | from 4:00, one in the sky |
| Health | 500 + 22 for each enemy player (1,204 against 32). Rifles together at most 3 a second |
| Guns | 25 mm (8 rounds a second), 40 mm (6 s reload), 105 mm (10 s reload, 1.7 s of flight, warning on the ground) |
| Keys | `A` `S` `D` pick a gun, `MOUSE1` fires, `MOUSE2` zooms, `SPACE` drops flares (2) |
| Aim: shot down | 35 to 45 % of sorties |
| **Aim: kills a sortie *** | 4 to 8 on average, 12 at most in nine of ten sorties. **Not reached yet**, see section 7 |

The gunner rides in the aircraft. When it dies, it falls for 4 to 7 s to one of eight **crash places** 300 to 500 u outside the play line and in view (`crash`): behind the forge, on the radar hill, in the reeds, on the strip fields, behind the depot,
at the foot of the heap, on the spoil field, on the south stubble.

![Gunship, wide](img/07_gunship_wide.jpg) ![Gunship, zoomed](img/08_gunship_zoom.jpg)

### How they hold each other
The gunship's 105 kills tanks. The AA gun kills the gunship. A tank can shell the AA mound. Men with launchers kill the tank and are the only ones who can man the gun. Nobody holds all four.

---

## 7. How a round goes

| Time | What happens |
|---|---|
| 0:00 | briefing, class, deploy place. Mist in the valley, church bell |
| 0:15 | the run. Home flags after 12.5 s; first shots at about 20 s, on the ring |
| 0:45 | engines start in both bases. Everybody hears it |
| 1:00 to 4:00 | market fight; B and D go to whoever sent a squad. First tank kills from garden gaps |
| 4:00 | mist has lifted. First siren, lamps turn amber. Streets empty, somebody runs for the gun |
| 4:00 to 12:00 | the full game. Sieges of C, B and D change hands |
| about 12:00 | the side behind falls under 40 %: its second tank. One over the crest, one through the cut |
| last 50 tickets | sirens, smoke over the market |
| about 17:00 | end, then 14 s of result |

### What the match simulator says
Synthetic map, four or five rounds each, so read them as a direction. The layout file must be converted (section 18) before it can run on this map.

| Players | Rules | Length, shortest / middle / longest | Kills by tank shells | Kills a gunship sortie |
|---|---|---|---|---|
| 64 | as in the script | 17:05 middle | | 25 to 28 |
| 64, one round | no leader bonus, 25 mm cut | 13:57 | 13 % | 26 |
| 64, two rounds | also 40 and 105 mm cut, 2 sorties a side | 14:16 and 14:31 | 13 % | 19 |
| 64, two rounds | all three cut hard, 2 sorties a side | 13:56 and 16:00 | 14 % | **9** (all 8 shot down) |
| 10 | as in the script | 30:00 every time | 42 to 45 % | |
| 10 | section 6, tank not changed | 12:33 / 14:08 / 15:52 | 37 % | 7 |
| 10 | section 6 | 13:13 / 16:26 / 17:07 | **30 %** | 7 |
| 16 | section 6 | 12:29 / 13:52 / 15:01 | 21 % | 9 |

Limits for the balance test (`test/sim_balance.mjs`) at 10, 16, 32 and 64 players: middle length 12 to 20 minutes, tank shells under 25 % of kills, 4 to 8 kills a sortie, the winner ends with under half of its tickets in nine of ten rounds.
**The gunship is not settled.** Its kills come from the 105 and the 40 mm, not from the 25 mm. The hard cut brings it to 9 a sortie, near the aim, but then every one was shot down, against 35 to 45 % wanted. The hard cut is the start value; guns, health
and missiles are then set together on the real layout, where roofs and walls hide 58 to 77 % of each flag.
**Rounds with 64 players also got shorter** (about 14 to 16 minutes). If that stays, `TICKETS.PER` goes up.

**Tank shells with 10 players are still over the limit.** More tank health does not help (31 %). Next to try: no tank at all under 12 players.

---

## 8. HUD

Less text. Layout and panels are built (`tools/cf_hud.py`, [SCRIPT_HUD.md](SCRIPT_HUD.md)).

| Where | What | When |
|---|---|---|
| Top | tickets, five flag marks in map order, clock | always |
| Under it | the flag you stand on, capture bar, `3 : 2` when both sides are in it | in a circle |
| Low left | class, streak number | always; number from 1 |
| Low centre | key prompt | at something usable |
| Centre high | announcement: capture, siren, second tank | 4 s |
| Right, under the kill feed | three event lines | 7 s |
| Tank | hull bar, turret against hull, reload, seats | in a tank |
| Gunship | frame corners, three guns, seconds, flares, health | in the seat |
| Rim arrows | near tank, incoming shell, missile | 1.5 s |

Rules: key, `(HOLD)` if held, one or two words: `E (HOLD)  REPAIR`. No points, no charge meter, no tips. West blue, east ochre, one red for danger. Eight layout copies, 12.5 KB each, writes through one queue.

**In the world, not on the HUD: 15 lamps** (`lamps` in the layout file). One low lamp at each flag, the others high up: church (four faces, z 1,000), Shaft I, radome, water tower, watchtower, tithe barn, mill, silo, pump house and the mast on the flats.
Two states *: **amber** from the siren until the gunship is on station, **red** while it is there. From 81 % of the open ground and from every flag at least one lamp is in sight (limit 80 %, simulated).
A pilot lamp on each AA gun shows if it is manned. Smoke at the flagpole shows its owner. A tank's rear glows and smokes: the weak side looks weak.

---

## 9. Events for the server shop

The map reports what a player did. The WarfareMode plugin decides what it is worth. The script never sends an amount and works the same without the plugin.

| Event | When | Suggested credits (plugin side) |
|---|---|---|
| `kill` / `killbot` | enemy killed, not from inside the own base over a long distance | 6 / 3 |
| `gunkill` * | enemy killed from the gunship seat, instead of `kill` | 2 |
| `assist` | 40 damage or more in the last 10 s | 3 |
| `capture` | every man in the circle when the flag turns | 24 |
| `defend` | a kill within 450 u of an own flag, on top of the kill | 6 |
| `tank` / `tankassist` | crewed enemy tank destroyed / helped | 24 / 9 |
| `aircraft` / `airassist` | gunship shot down / helped | 30 / 12 |
| `repair` | a quarter of a tank's health repaired, enemy damage only | 6 |
| `resupply` | a team-mate filled up at your crate, 8 a round at most | 3 |
| `roundwon` | 120 s or more on the winning side | 30 |

Needed on the plugin side: the new event `gunkill`, caps on `repair` and `resupply`, no credits for `killbot` farming on an empty server. Skins bought there come back as a model name; the map shows it if it is loaded and fits side and class.

---

## 10. Bots and navigation

- Each side's plan scores the flags once a second: defend, retake, attack, with more push while it bleeds. At most half of a side's bots leave the infantry.
- A side with a human never has a bot take the gunship. Without humans, a bot may.
- Bots take a launcher when a tank has been in view for 0.9 s, one rocket a side every 18 s, 300 to 1,400 u. They man the AA gun when a gunship is up, with a miss of up to 5 degrees.
- **Bots do not drive in version 1.** The tank waits for a human.

**Navigation is a list of what is allowed, not of what is cut** (`nav` in the layout file). Bots get strips 112 u wide along their routes, the flag circles, the base yards, the alleys and the open ground floors. Everything else is NONAV by tool material on the ground.
That is 46,833 cells of 16 u, 99.5 % of them in one connected net, out of 161,971 walkable cells. At monsoon's 0.15 areas a cell it makes about 7,000 areas. The hard limit is 53,000 cells, which is the stop value of 8,000 areas.
The aim of 5,000 areas is met only if this map gets 0.11 areas a cell. The generator counts the areas after the first nav compile and stops the build over 8,000.
Watch in the first bot test: the weir plank, the drains, the bank ramps, the turntable steps.

---

## 11. Sound

All positioned, with a switch to play a warning flat to one man if the packed test on the server is still silent. Every warning that decides a life also has something to see.

| Sound | Heard | Also seen | Source |
|---|---|---|---|
| Air-raid siren, 10 s before the gunship | everybody | lamps, announcement | make (synth) |
| 105 mm whistle | 1,200 u round the hit | rim arrow | make |
| Gunship drone, own and enemy differ | 6,000 u | the aircraft | stock propeller loops + synth |
| Tank near, three steps | 600, 1,200, 1,800 u | rim arrow, dust | make over `tankidle2` |
| Tank reload clank, 1 s before loaded | 900 u, enemies | gun rises | make |
| Tank gun, near and far | 5,000 u | flash, dust ring | make |
| Tracks, turret whine, start | 900 to 1,500 u | moving track | make |
| Rocket, missile, lock tone | 2,500 to 3,000 u | trail | mostly stock |
| AA gun, 25, 40 and 105 mm | 4,000 to 8,000 u | tracers | make |
| Gunship shot down | everybody | fire, fall, wreck | make |
| Church bell at the start and the last 50 tickets | everybody | | `generic/church_bell_01` + synth |

**Places by ear**: mill wheel at B, dripping and echo in the Vault, steam at D, a ringing telephone at E, crows and a radio at A, rope against the flagpole at C. Eight ambient loops at most near one man.
skink52 found earlier sounds tinny or cartoon-like, so guns get weight first: body, crack and distance as three layers.

---

## 12. Look

### Light: a grey October morning, lamps still on
High, slow overcast, with a **darker bank of cloud low in the south-east**. That bank is what makes the white mountain white. Wet ground from the night's rain, thin haze. Every lit lamp, window and fire carries colour.

![Town and mountain](img/20_town_and_mountain.jpg)

| Setting | Start value (`light` in the layout file) |
|---|---|
| Sun | weak and soft, baked only, pitch -38, yaw 205, #FFF1DC; no sun shadow pass at run time |
| Sky | #B9C3C8; behind the heap #79858C |
| Exposure | 0.7 to 1.5 |
| Gradient fog | 900 to 11,000 u, at most 0.34, exponent 1.25, #A9B3B7 |
| Cubemap fog | 1,500 to 12,000 u, at most 0.24, exponent 1.2 |
| 3D sky | its own fog controller, at most 0.18, so the heap does not fade with the map |

| Distance | 2,000 | 4,525 (gunship to centre) | 6,500 | 10,000 u |
|---|---|---|---|---|
| Fog, both together | 3 % | 14 % | **25 %** (limit 50; it was 51 to 58) | 43 % |

**The mountain against the sky: 32 lightness steps** (limit 10; it was 3.5 in Lab distance), computed for the planned colours and rendered from both first-look places. It has five benches, gullies every 500 to 900 u, grey rain streaks and a conveyor bridge
to the crest with one lamp. The two headframes stand clear of it. A plain white cone looks like a paper hat, so these details come before its first screenshot.

Test on the small light map before the art is fixed: this light against a low clear sun, with real soldiers. No fog sprites that are always on. Cubemaps must be built, or wet ground and tank paint look dead.

### Values and colour
**Ground dark, walls light, roofs in between, sky lightest except behind the heap.** Walls stay plain up to eye height.

| Use | Colour | Material to start from |
|---|---|---|
| West plaster / east render | #DDD6C8 / #C2BAA8, dark plinth | `cbble_painted_plaster_1` (tint) |
| Timber, one house in five red | #3A2C24 / #6B2E24 | `hrts2_wood_timber_framing_01`, tinted dark |
| Roof tile / slate | #7E4435 / #54575B | own tile; `cbble/roof_tile_1a`, `2b` |
| Sett | **#565149** (was #6F6A62) | `overpass/cobblestone_ground_1`, darker |
| Slab road | #8E8C86 | `de_cache` concrete |
| Asphalt | #565656 | `overpass/asphalt_road_worn_*` |
| Grass / earth | **#3F4430** / #4C4032 | `overpass/nature/wild_grass_*`, `dirt_ground_*`, darker and greyer |
| Ballast | #2F2A27 | `hrts2_blend_rockballast01_grounddirt01` |
| Bank stone / concrete panel | #A8A294 / #B4B0A6, light up to 72 u | own / `ch2_concrete_fence_modular_*` |
| Leaves | #C08A1E, #8A4B22 | poplar `Fall` skin, tinted maple |
| Salt | lit #E4E2DA, shade #A4ABAD | own; never pure white |

Blue and orange-red belong to the teams. Yellow is the launcher box. White is salt and the border.

### Uniforms: can you see a man?
Smallest Lab distance of a coat to what is behind him, at 1,000 and 2,000 u in the planned fog. Limit 10 (`uniforms` in the layout file, hard check).

| Coat | Grass | Earth | Ballast | Sett | Slab | Bank stone | Panel | East render |
|---|---|---|---|---|---|---|---|---|
| West **#6A6B4C** | 16 | 18 | 28 | 15 | 19 | 23 | 29 | 31 |
| East **#B59F78** (straw, the built soldiers; was #86765A) | 39 | 39 | 49 | 35 | 21 | 15 | 18 | 16 |

The first idea for the coats failed: tan #7A6F5C on the old sett was 7, dark brown #3F3A33 on earth 6, light webbing on bank stone 4. So: these two coats, darker sett and grass, and no light band wider than 6 u on a soldier.
These are flat colours, not models. **Question 6 (stock agents or 1980s soldiers) must be answered, and both models tested on the light map, before any wall material is final.** Stock agents that miss the limit get a tint or are left out.

### Ground (`grounds`)
| Place | Floor | Edge |
|---|---|---|
| A yard | cobble worn to mud | grass over the stones |
| B | wet cobble, flour in the joints | kerb and quay stone |
| C | large sett in fans, white in the joints | gutter 24 u, kerb 8 u at the houses |
| Alleys | small sett, drain in the middle | house plinths |
| D and rail yard | ash and ballast, oil | rails, sleepers, weeds |
| E | concrete slabs 300 x 300, tar joints, salt dust | broken slab edge, gravel |
| Gate streets | west sett and tyre mud, east sett and asphalt patches | kerb |
| Bases | west concrete and gravel, east slab and cinders | wall foot |
| Fields | west wet meadow and stubble strips, east one ploughed collective field | hedge foot, nettles / ditch |

### Detail rules (skink52's bar: Valve's own maps)
1. A wall has a plinth, reveals of 6 to 8 u, sills, eaves with rafters, gutter and downpipe. Exposed corners are bevelled.
2. Damp only where water stands. Three layers of wear: paint low on walls, streaks under sills, broken pieces at hits.
3. Props stand in groups of three to eight with a reason and their back to something. No single crates on open grass. The 220 cover pieces in the layout are **places and sizes**, not a prop list.
4. No plain grass cards near paths. No repeated silhouette four times in one view; no cover shape more than three times along one road.
5. A house that looks open is open. Closed houses have shutters down and boarded doors.
6. The two halves of the town are different: house types, roof lines, colour, dressing and, since this version, footprints.
7. One stopped-morning scene for each flag, one for each base.

### Landmarks
| Landmark | Where | Tells you |
|---|---|---|
| White mountain, 3,000 u high, 3,900 u radius | 3D sky, 8400, -7400 | south-east; the picture of the map |
| Shaft I and Shaft II, headframes 1,120 and 1,150 u | 4350, -3150 and 5150, -2550, clear of the heap | which road you are on |
| Church, 1,050 u | tower at -300, 650, on the axis of the bridge | the middle |
| Radome, 620 u | -3750, 3750 | north-west, AA gun |
| Mill chimney, pump house, tithe barn turret, mast on the flats | B, south of the ring, west road, north of the ring | the quarter |
| Water tower, watchtower | D, E | the flag |

![Church from the bridge](img/19_church_from_bridge.jpg) ![Ring from the turret](img/16_ring_from_turret.jpg)
![Night train](img/18_night_train.jpg)

**Good camera places**: west gate (-3300, -2620, yaw -20), patrol road (3780, 2300, -68) and further on (3700, 900, -66), bridge (-1400, 1285, -42), ring (-1330, -560, 92), radar hill (-1500, 2400, -60), under the town hall (-60, -250, 75).

---

## 13. Performance plan

### What hides what
![Visibility](img/05_top_vis.jpg)
1. **The town**: closed house bodies and roofs are world mesh. From any street the far side is gone.
2. **Field edges**: banks, sheds, slab walls and panels are world mesh. A plain hedge hides nothing in CS2, so there is none.
3. **Forge, depot, tannery, mill and rail bank** split the outer ground. Two crests cut the outer roads.
4. **Vis hints**: fine cells in the town and at the flags from the ground to z 300, coarse cells above the roofs and outside the play line, so the gunship's air does not cost compile time.
5. If the test map proves them: hidden vis blockers in attics, party walls and closed wagons.
6. The gunship sees everything, so its cost is met by distance models, not by hiding. Roofs matter more than walls there.

| Budget | This layout (estimate) | Aim | Stop |
|---|---|---|---|
| Static props | 3,085 | 5,000 | 6,500 |
| World meshes | 1,031 | 2,500 | 4,000 |
| Fragments | 2,905 | 8,000 | 12,000 |
| Scene objects | 102 | 800 | 1,200 |
| Ground view from one point, average / worst | 1.14 / 1.40 M triangles | 3.0 M | 4.5 M |
| **Ground view from a vis cell of 460 u**, average / worst | **1.37 / 1.51 M** | 3.0 M | 4.5 M |
| Gunship wide, average / worst | 1.07 / 1.44 M | 3.5 M | 5.0 M |
| Gunship zoom 40 and 20 degrees, worst | 1.40 / 1.43 M | 1.5 M | 2.5 M |

**Read these with care.** 1.05 M of the ground numbers is one fixed allowance for sky, ground, players and effects. The rest are grey boxes with a guess of triangles for each kind. The plan leaves room; it does not prove that the map is cheap.
The zoomed gunner is the tight one: his picture is close to the aim before any dressing, because a zoom makes far houses count as near ones. House kit parts are therefore checked at 4,525 u slant range with a field of view of 20 and 40, not only on foot.
A vis cell sees 28 % of the town's triangles on average, against 10 % from a single point. The cell is the better guess of what CS2 will draw.

Worst places for the performance pass, by cell: (-1628, -3268), (2692, 1612), (3412, 1972), (1972, -1980). Test there, at B and D and on the ring, with 40 players, tanks and grass, and from the gunship's circle.

Outside the play line lie 51.9 million square units of ground. They cost: low distance models only, lit by probes, no navigation, lightmap at 64 u a texel, at most 0.3 M triangles in any view.

Fixed rules: no faded props, distance models on everything over 1,000 triangles, foliage and small props lit by probes, railcars from the cheap old set or our own, no long runs of stock chain-link or hedge.

### Lightmap and compile plan
| | Plan |
|---|---|
| Lightmap size | 2048 for all tests. One trial of 4096 with the finished house first; whether the PC's graphics card can bake it is unknown |
| Detail | 3 u a texel at flags, streets and rooms; 6 on other houses; 16 on fields; 64 outside |
| Props | `bakelighting 0` on all props except large still ones (wagons, headframes, statue) |
| House kit | reveals, sills and frames merged into the wall mesh, so one house is a few charts and not two hundred |
| Charts | the build stops over 600,000 |
| Probe volumes | one for each open house and one for each outdoor tile, at most 120 voxels along an axis |
| Time without navigation | aim 45 minutes, stop at 75. Monsoon's last full compile took 115: navigation 54, vis 28, light 19.5 |
| Navigation | compiled as its own step, only when the ground changed; aim 20 minutes, stop at 40 |

Every compile log records the time of each step in one table, so that growth is seen on the day it starts.

### Open houses (22) and their insides
Town: inn, pharmacy, bailiff's house, bakery, smithy, church and its tower, two gate towers, corner house, customs agent. A: manor, barn, stable. B: Line House, tannery. D: roundhouse, goods shed, signal box. E: customs and barracks block, search garage, guard house.

- Two ways out of each ground floor, doors 64 u or wider with free ground on both sides.
- Each house with an upper floor has a stair that was fitted into its plan (`inside.stair`): straight 208 x 56 u, two flights 136 x 116, or winding 104 x 104; 12 u up and 16 u deep a step for a storey of 144 u.
- One cross wall beside the stair with an 80 u opening. The upper floor covers the whole plan, but only the room whose window looks out is dressed.
- The church tower is the porch: you walk through it into the nave.

---

## 14. Assets

Nothing new is downloaded without skink52's yes. "Make" means built in code on this PC or in the cloud jobs.

| Item | Source | Note |
|---|---|---|
| Two tanks, wrecks, tracks | make ([MODEL_SPEC.md](MODEL_SPEC.md), cloud job 1) | until then the split T-54 or simple boxes |
| Two gunships, wreck parts | make (cloud job 2) | seen from below and left |
| Two AA guns, launchers, missiles, rack | make (cloud job 3) | seen closest of all |
| House kit: timber frame, plaster, tile roof, doors, windows | make, with stock windows (inferno `bk01`, italy `windowkit`), doors (`cbble_door_03`, `door_kit_01`), gutters, chimneys | **largest job, quality gate for the map** |
| Town hall, church, Line House, roundhouse, gate towers, customs block | make, on the same kit | heroes |
| Salt bridge, weir, mill wheel | make | |
| Border wall, mesh fence, panel wall, slab road, watchtower, barriers, booths, hedgehogs | make; `ch2_concrete_fence_modular_*` as start for panels | |
| Banks, sheds, silage clamps, wood stacks, dyke | make | |
| White mountain, headframes, radome, potash mill | make, 3D sky or low detail | |
| Rail | stock track, points and platforms (`de_train/hr_train_s2`); coaches 688 x 146 u and freight wagons 540 x 126 u fit their slots on the bank | **works locomotive and salt tubs are our own**: the stock shunter is 402 u long, the turntable slot 270 |
| Cars, lorries, bus | stock nuke cars (`_low`), `truck_large_01`, `bus_01`; every slot in the layout has the real model's size | |
| T-34 monument | stock `tank_monument_01` | at E or in a square |
| Trees | stock beech, cedar, poplar (`Fall`), `pine_low_b` | heroes: chestnut at A, one market tree |
| Grass, bushes, ivy, tree lines | stock nuke, cache, overpass | |
| Signs | stock German road signs; town sign, shop and unit signs are own decals | |
| Sandbags, wire, crates, bunker | our own procedural kit from the other warfare maps | copy once from a committed state |
| Rooms of 1987 | stock `retro_*`, lockers, radiators, telephone | |
| Fire, smoke, dust, flash, tracers | stock particles, plus own trails for rocket and missile | |
| Sounds | see section 11 | no samples of unknown origin |
| Soldiers | open question 6 in [QUESTIONS.md](QUESTIONS.md) | stock agents until answered |

---

## 15. Build order

**The generator does not exist yet.** It is the first job; everything else hangs on it. All times are UTC (the PC's clock is ten hours ahead). The end is fixed: **26 December, 03:00 UTC**. The durations are plans, not measurements.

### Version 1, the least that must be there on 26 December
- The whole layout playable: ground, roads, bank, bridge, all houses as closed plain bodies with real roofs, clips, spawns, flags, lamps, navigation.
- **One finished house type**, repeated with changes of size, colour and roof through the ring rows.
- **B and C dressed.** A, D and E have their floor, their cover and their one landmark.
- Tanks, gunship and guns work; stock or simple bodies are allowed as stand-ins.
- Light, fog, the mountain with its benches, cubemaps, first sounds.

Everything else is version 2: insides beyond the needed rooms, D, A and E dressed, stopped-morning scenes, wear, own soldiers, breakable walls, bots that drive.

### Timetable
| When (UTC) | Work | Who | CS2 or compiler | Done when |
|---|---|---|---|---|
| 22 Dec 14:00 to 18:00 | `tools/layout_export.py`: layout file to `out/layout.json` and `out/grids.json` with the checks of SCRIPT_PLAN 12.2 | script session | none | the script starts on the real layout in the mock engine |
| 22 Dec 14:00 to 21:00 | **generator core**: ground, roads, bank, plain houses, walls, clips, entities | main session | none | the map file opens, counts match the layout |
| 22 Dec 14:00 to 23 Dec 02:00 | house kit: one finished house | second session | one short compile | it stands beside a Valve house in one picture |
| 22 Dec 14:00 to 23 Dec 02:00 | vis and light test map: blockers, hints, both lights, soldiers against walls | third session | one short compile | sections 12 and 13 confirmed or changed |
| 22 Dec 18:00 to 23:00 | work order for the script, balance runs at 10, 16, 32, 64 | script session | none | limits of section 7 met or a reason written |
| 22 Dec 19:40 and 23 Dec 04:15 | questions to skink52 go out with the other maps' | main session | none | |
| 23 Dec 02:00 to 05:00 | first grey compile and bot match | main session | **our turn**: after monsoon and trenchwarfare; on screen only until 05:00 | a walk from base to base, all flags, a tank round the ring |
| 23 Dec 05:00 to 24 Dec 00:00 | kit through the town rows; B and C dressed; navigation built in | two sessions | short compiles, off screen | |
| 24 Dec 00:00 to 06:00 | second compile, first with light and navigation | main session | our turn, 75 minutes at most | areas under 8,000, charts under 600,000 |
| 24 Dec 06:00 to 25 Dec 06:00 | vehicles in, mountain, outside ground, light, cubemaps, sound | all | short compiles only | |
| **24 Dec 12:00** | **cut**: what has not started by now goes to version 2 | main session | | |
| 25 Dec 06:00 to 12:00 | performance and playtest fixes | main session | our turn | |
| **25 Dec 15:00** | **last final compile starts**; three hours are kept for one repeat | main session | our turn | |
| 25 Dec 21:00 to 26 Dec 03:00 | reserve, Steam text. Upload only when skink52 says so | main session | | |

Rules: monsoon and trenchwarfare compile first. CS2 on screen only while skink52 allows it (until 05:00 UTC on 23 December; after that off screen, or ask). One fan-out of agents at a time, so the three parallel lines are one session each.
If the first grey compile is not there by 23 December 12:00, the house kit stops and everybody works on the generator.

### Order inside a step
Heroes: B with the bridge, C town hall and border wall, then the ring rows, D, E, A, bases. Change the layout file, never the map by hand first.
First things to look at in the grey test: time to the fight, D and B, tank at the bridge street junction, ring siege, gun runs, nobody sniping from the outer strips.

---

## 16. Result of the checks

Last run, simulated: **52 of 52 hard checks, 14 of 18 advice checks, no row uneven between the sides.** 22 of the hard checks are new and come from the review.

| Check | Result | Limit |
|---|---|---|
| Largest time difference between the sides | 0.68 s (B and D) | 0.7 |
| Base to first flag | 3,019 u | about 3,000 |
| Contested flags from the centre | 2,453 and 2,462 u | 3,000 |
| Views over 2,000 u | 3.8 % | 10 % |
| Longest open crossing | 352 u | 350, one tool step allowed |
| Places outside the kill zone that see a spawn | 0 | 0 |
| Cover from the air, lowest flag | 58 % (D) | 45 % |
| Flag circle an AA gun can shoot into | 0 % | 10 % |
| Buildings with a twin on the other side | 12 % | 35 % |
| Solids inside solids, blocked doors, gaps, route points | 0 / 0 / 0 / 0 | 0 |
| Deploy points seen by tanks / for a share of the lap | 0 % / 20 % at most | 20 % / 50 % |
| Navigation cells | 46,833 | 53,000 |
| Fog at 6,500 u | 25 % | 50 % |
| Mountain against the sky | 32 steps | 10 |
| Lamp in sight | 81 % of the open ground, all flags | 80 % |
| Coat against ground and walls, worst pair | 15 | 10 |
| Tank road, narrowest | 260 u | 260 |

**Advice that stays red, with the reason**
- `window_view`, 3,962 u (limit 3,500): some upper windows see far (Line House, customs block, customs agent, bailiff's house). The tool gives every side of an upper floor a window. Those sides get nailed shutters.
- `tank_flag_view`, A 53 % and E 57 % (limit 50): the sum over all tank ground. From one single place a tank sees much less. First thing to look at in the grey test.
- `pad_seen`, up to 5,254 u (limit 2,500): solved by the rule that a fresh tank cannot be hurt, not by a wall.
- `cluster_vis`, 28 % (limit 25): 1.51 M triangles at worst, a third of the stop value. The vis hints should bring it down; the test map tells.

**What the checks cannot see**: `landmark_value` and `uniform_value` compare planned colours, not a lit picture. Whether something stands in front of the mountain was judged in the pictures.

![Long sight](img/03_top_long_sight.jpg) ![Cover](img/04_top_cover.jpg) ![Oblique](img/06_oblique.jpg)

---

## 17. Risks and weak points

| Risk | Sign | Answer |
|---|---|---|
| **No generator, three and a half days** | no grey compile by 23 Dec 12:00 | version 1 list and the cut on 24 Dec 12:00 |
| **House kit is not good enough** | the picture beside the Valve house | fewer, better houses; closed ones simpler |
| **Gunship kills too much or dies too fast** | outside 4 to 8 kills, 35 to 45 % shot down | tune on the real layout; both move together |
| **Tank shells with ten players** | over 25 % of kills | no tank under 12 players |
| **Real vis, light and navigation unknown** | test map | hints, larger lightmap texels, fewer bot strips |
| Moving hull traps or jerks men | test yard | `solidpush`, slower town speed, velocity body |
| Walls make the tank feel caged | drivers stay on the south road | widen the gaps, open the meadow and lorry park further |
| Tanks feel hunted from every gap | under 60 s of life | fewer racks first, every second gap closed next, armour last |
| Ring siege freezes C | flag turns less than every 3 minutes | drains wider, smoke in the gate rooms, a rack at each gate |
| Deploy groups of B and D are 400 to 680 u outside the circle | men complain about the walk | dress a nearer hiding place, run the check again |
| At E both sides have a group in the guard house | men deploy behind each other | the 350 u rule blocks it; else move one group to the customs block |
| Outer strips become sniper walks | kills over 2,000 u | sheds and willows first, then pull the play line in |
| Bots stuck at drains, weir, pit | bot match | cut navigation there |
| Lamps not noticed | nobody runs to the gun | siren and announcement remain; bigger lamp on the church |
| Grey light is dull | first lit compile | low sun version from the test map |

Not measured at all: fun, how the tank feels, how loud things are, real frame rate, real script time.

---

## 18. For the generator and the script

- `data/layout_blockout.json` is the only source of positions. Format: `tools/layout_schema.md`, and for the newer keys the table below.
- **It is not what the script reads.** The export task (section 15, `tools/layout_export.py`, does not exist yet) turns it into `out/layout.json` and `out/grids.json` in the shape of [SCRIPT_PLAN.md](SCRIPT_PLAN.md) section 12, takes z from the ground, and runs the checks of 12.2.

| Key | Holds | Read by |
|---|---|---|
| `flags[].spawns` | place, yaw, side, group: eight a side | script |
| `bases.*` | `spawn_yaws`, `radio`, `lobby` (32 places at z -900), `kill_zone` (polygon and gap discs) | script |
| `tank_parks[].safe`, `repair[].bay_r` | 300 u or 10 s; 200 u | script |
| `crash`, `lamps` (`faces`, `shows`) | places for the wreck; sprites and lights | generator, script |
| `shell`, `edge`, `vista` | map box, end of the play area, what lies outside | generator |
| `border`, `grounds`, `rooms`, `portals`, `vault`, `buildings[].inside` | border line, floors, gate rooms, drain mouths, cellar, stairs | generator |
| `nav` | strips, discs and areas where bots may walk | generator |
| `light`, `uniforms` | start values of section 12 | generator |

- SCRIPT_PLAN 12.1 says a tank park lies outside its sanctuary. That is no longer true: pads and repair pad lie **inside** the kill zone polygon.
- Keep passages at z -200 (more than 160 u under the flag). Posts and trunks 24 u wide or more. No height between 24 and 44 u near tank ground: use kerbs up to 12 or blockers from 44.
- Tank pads map to `w1` `w2` `e1` `e2`; the first of each side is the one at the gate.
- Road nodes: sample the lane lines of `roads` (tank) and `tank_routes` every 300 to 500 u; they are clear of solids for the full hull.
- Orbit is the default (centre 0, 0; 3,200; 3,200; 60 s). The box leaves 920 u beside the wing tips and 1,100 u above the circle.
- Rebuild or change the layout: `D:/work/warfare3/design/v2/` (`gen.py`, `town.py`, `fields.py`, `clean.py`, `extras.py`; `sh run.sh <n> freeze top`), then copy `layout.json` here.
- **Tools**: the new checks live in `D:/work/warfare3/design/v2/tools/` (`layout_core.py`, `layout_eval.py`, `layout_draw.py` changed, `layout_extra.py` new). Copy all four to `tools/`; the older copies there do not know the new keys and checks.
