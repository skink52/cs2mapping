# mg_monsoon - design

*The design as planned in November 2026, with a dated paragraph wherever it changed. Where they differ, the newest paragraph and `src/` count.*

Second map of the series that started with mg_trenchwarfare. Same three roles (ground, artillery, air), a different war, a
different shape of battle: a Southeast Asian river valley in the monsoon season, 1968. Helicopters you fly and ride, a hill
firebase with a howitzer battery that answers fire missions called in from the field, a jungle camp with a rocket battery
hidden under the canopy, and five objectives across paddies, a river, a village and a ruined temple.

Everything is generated: terrain, water, props, models, textures, HUD, sounds, radar and the script, from this folder's
tools (see [../README.md](../README.md)). Stock CS2 jungle assets (Aztec banyans, ferns, Anubis palms, Ancient blend
ground materials) fill the vegetation and ruins; the vehicles, guns, bunkers, huts and clutter are procedural props.

## 1. What makes it different from mg_trenchwarfare

| | mg_trenchwarfare | mg_monsoon |
|---|---|---|
| Shape | two straight trench lines, flat mud, no man's land | a valley: river, paddies, hills, jungle, karst towers; 5 capture points |
| Objective | kill streaks + areas that unlock | Conquest: tickets, hold 3 of 5 flags to bleed the enemy |
| Infantry | fixed trench posts, scoped rifles | free movement, kits (rifle / MG / anti-tank), ride helicopters, call fire missions (a 5-kill streak since 21 Dec) |
| Air | biplanes spawned in the air, bombs and guns | helicopters: hover, land, carry 2 door gunners + 2 riders, fast-rope, rockets on the gunships; shot down by rifles slowly, by heavy MGs and rockets quickly |
| Artillery | mortar: aim on a map, load, fire | fire missions from the field, a laying gun that actually traverses and elevates, shell types, counter-battery, repair; T side fires rocket salvoes |
| Verticality | trench floor vs parapet | helicopter-only karst tops, hill firebase, temple knoll, tunnels under the camp |
| Light | overcast, flat | humid late afternoon, low sun through haze, volumetric fog in the valley |

Series ties: same role model (chat `!infantry` / `!artillery` / `!air`, role cards, banner), same HUD language (brass-dial
instruments become green-glass military gauges), same generator toolkit, the same `!roles` / `!swap` commands.

## 2. The valley

World: x -6400..6400, y -5120..5120 play space; air box x +-7000, y +-5700, z <= 4200 (soft walls, hard +600);
sky shell at x +-7424, y +-6144, z -900..5600 (toolsskybox). 3D skybox ring of karst hills and jungle at 1/16 beyond the edge.

Teams: CT = US airmobile (firebase, south-east). T = PAVN (camp, north-west). The layout is point-symmetric about the origin
for distances; the terrain and dressing are not mirrored, so the two sides look and play differently.

```
          y+ (north)
   +-------------------------------------------------+
   | karst   T CAMP (-3900,2900)        karst    karst|
   |  tower  tunnels, rocket pits,      (1400,3900)   |
   |         heli clearing, DShK                      |
   |                                                  |
   |                 C VILLAGE (-300,2400)            |
   |  A PADDIES                        D TEMPLE       |
   |  (-2600,-900) ~~~~ B BRIDGE (0,0) ~~ (2600,900)~~|
   |  waterfall gorge (west)   river W->E   marsh (E) |
   |                 E CRASH SITE (300,-2400)         |
   |    karst                                         |
   |  (-1500,-4100)              CT FIREBASE (3900,-2900)
   |                             hill z 620, 3 guns,  |
   |                             3 pads, bunkers, wire|
   +-------------------------------------------------+
```

Heights: river water z -30 across the valley (walkable ford depth, no swimming needed), floodplain z 0..60, terraces z 60..200,
slopes to z 250 at |y| 3000, CT hill plateau z 620 (radius 800), T saddle z 300 with karst walls behind it (towers z 1100..1500),
other karst towers at (1400, 3900), (4900, 3200), (-1500, -4100), (-5300, -2200). Karst tops are flat enough to stand on
(300-400 u across), reachable only by helicopter: sniper nests with a supply crate, no cover from the air.

Zones:
- **A Paddies** (west floodplain): terraced rice paddies (water 6 u deep, 24-u dikes = cover lanes), a farm hooch cluster,
  water buffalo pen, irrigation wheel, a sunken sampan.
- **B Bridge** (centre): steel truss bridge over the river, a French-era concrete bunker at the south end (neutral mounted
  MG), a shot-up checkpoint, a ford 200 u downstream. Burnt truck on the bridge, sandbag checkpoint.
- **C Village** (north terrace): 9 hooches, a well, a small school with a bell, pig pens, haystacks, a shrine, drying racks,
  a market stall, bomb damage on the east side. Cover at head height everywhere, narrow alleys, roof access on two huts.
- **D Temple** (east knoll z 160): overgrown stone ruin (Aztec stone kits + banyan roots), a central tower you can climb,
  a courtyard with a neutral DShK, a collapsed gallery as a tunnel through the knoll.
- **E Crash site** (south terrace): a rubber plantation in rows, a downed C-123 fuselage and wing (procedural wreck) you
  can walk through, drop-zone parachute silk in the trees, cargo pallets.
- **CT firebase** (south-east hill): perimeter of triple concertina wire and sandbag walls, 4 log-and-sandbag bunkers
  (2 with M2 .50 cal), a quad-50 tower, 3 howitzer pits with 105 mm M102s, the FDC bunker (plotting table), ammo bunker,
  TOC with antennas, 3 PSP helipads with Hueys, fuel bladders and drums, GP tents, water trailer, latrine, a switchback road
  down to the valley, "FSB" sign, claymore signs on the wire. (PLAN_SPAWN, 22 Dec: the triple concertina was never on the map until
  now; PLAN_SPAWN SP3 places it from gen 9 outside the bags, with a drum-and-PSP revetment on the pad arc, an inner gate traverse and
  128-u blast-wall screens round the spawn ring. Not built or seen yet.)
- **T camp** (north-west jungle): thatch hooches under triple canopy, 4 rocket pits (122 mm single-rail launchers), 2 DShK
  AA pits, a camouflaged heli clearing with 3 Mi-8s under netting, tunnel complex (entrance in the camp, exits toward
  the paddies and the village; lamps, timber sets, a chamber with caches), bicycles, sampans at the bank, cooking fires,
  propaganda boards, punji stakes on the approaches. (PLAN_SPAWN, 22 Dec, from gen 9: an earth berm and bamboo / log palisade
  perimeter, top at z 430, with dog-leg gates toward A and C, the pads outside it in scallops, the command post inside; log screens and a
  camo net over the spawn ring. Not built or seen yet.)
- **Waterfall gorge** (west end): the river enters over a 110-u fall into a pool; steep rock walls; a path behind the fall.
- **Marsh** (east end): reeds, dead trees, a wrecked PBR, mist.

Roads: a dirt road (flattened band, dirt paint) firebase -> E -> B -> C -> T camp, with a spur to D. Trails link A to C
and A to E along the dikes.

Vegetation: banyans (large/medium/small + roots, vines) on slopes and around the camp; palms along the river and in the
village; tropical foliage and ferns as understorey; elephant grass fields (procedural cards, 90 u tall) on the floodplain =
infantry cover from the air; rubber trees in rows at E (procedural straight trunks + Aztec medium crowns); dead trees and
reeds in the marsh. Density is tiered by distance from the flags; everything foliage is probe-lit (`bakelighting 0`).

Light and weather: `light_environment` low in the west (pitch -22, yaw 200), warm colour 255 236 200, sky overcast-bright
(stock `sky_overcast_01` recoloured to a warm haze if possible, else the stock overcast), `env_cubemap_fog` start 300, end
9000, height fog 0..1800 (thick in the valley floor, clear on the hills), volumetric fog 0.7 with god rays through the
canopy where the sun hits. No fog particles (mg_trenchwarfare lesson): the few smoke columns are `ambient_smokestack`.

## 3. Roles

Every player spawns in the briefing room (lobby) and deploys to their team's base or to a held flag. Since overhaul 4 nobody draws a role: players pick
one of five classes (below), anyone may use a gun, and PILOT is the class that flies. The map adds no bots; those a server brings are
infantry, and on a side with fewer than 4 humans some fly, gun and crew the battery (`CONFIG.AI`).

### 3.1 Ground (infantry)

Kits picked at the base arms rack or at any held flag's supply crate (E on the crate, or `!rifle` / `!mg` / `!sniper`; the batch G era
table below is history: the current kits are in the S2 and S3 paragraphs after it):

| Kit | CT (US) | T (PAVN) | Notes |
|---|---|---|---|
| Rifleman | M16A1 (`weapon_m4a1`) + M1911 (`weapon_hkp2000`, the mg_trenchwarfare Colt) | AK-47 (`weapon_ak47`, stock) + Tokarev TT-33 (`weapon_glock`) | default |
| Machine gunner | M60 (`weapon_m249`) | RPD (`weapon_negev`) | 1 in 4 of the team |
| Anti-tank | M72 LAW (`weapon_taser` as the trigger, scripted rocket) + M1911 | RPG-7 (`weapon_taser`, scripted rocket) + TT-33 | 1 in 4; the rocket is a script projectile: 2200 u/s, 180-u blast, 120 damage, 60 to a helicopter; 25 s to reload (the Zeus is re-given) |
| Marksman (held flag crates only) | M21 (`weapon_g3sg1`) | SVD / Mosin (`weapon_scar20`) | 1 per team per 8 players |

Custom weapon models come through `tools/weapons` (cs2mapping) from GLB/FBX, or from GMod workshop MDLs through the new
`mdl` input added for this map (a `WEAPONS.md` for it is not written yet). Until a model is built, the stock CS2 weapon stands in; the
loadout logic never depends on a model existing.

**Overhaul 6 (S2, Playtest 7): weapon progression.** The table above is the batch G era loadout. Now everyone starts on the weaker rifle
(NVA Galil AR, US FAMAS) and the SNIPER on the SSG 08. On a server with the plugin WarfareMode score points (kill 2, assist 1, capture 4, defence 2, helicopter 6,
resupply 1) buy, for the round, the AK-47 / M4A4 or M4A1-S (15), the pilot seat (18, for one life) and the AWP (21); the points show as a small
number at the end of the class tag. The amounts and prices are the plugin's. Since mv-1.6 there are no points and no armory without it: starting
kits for everyone, and always for bots. Full rules: `docs/WEAPONS.md`. Simulated only.

**Classes (overhaul 6, S3, Playtest 7; replaces the overhaul 1 six-class table).** Five classes since playtest 10 (the MEDIC). In the briefing room MOUSE1 / MOUSE2
cycle the class and R the deploy point; `!class <name>` works anywhere (at the base at once, in the field at the next deploy). The
old names land on INFANTRY (`!class assault`, `rto`, `at`); `!infantry`, `!pilot` / `!air` as before.

| Class (id) | Kit | Limit per side | Its one ability (the class card) |
|---|---|---|---|
| INFANTRY (`rifleman`) | TYPE 56 (`weapon_galilar`) / M14 (`weapon_sg556`), then the bought AK-47 / M16A1 or XM177E2 (25 Dec; `CONFIG.OWN_GUNS`) | none | HOLD E: fire mission (5 kills) |
| SNIPER (`sniper`) | MOSIN PU (`weapon_ssg08`), then the bought M40 (`weapon_awp`), both sides (25 Dec; `OWN_GUNS.BOLT`) | 5 | HOLD E: recon run (3 kills) |
| SUPPORT (`support`) | M60 (`weapon_m249`) for the US, RPD (`weapon_negev`) for the PAVN (`OWN_GUNS.RPD`) | 4 | HOLD E or `!crate`: an ammo crate (300 health, explodes) |
| MEDIC (`medic`, 24 Dec) | MAC-10 / MP5-SD, stock (`KITS.smg`) | 4 | HOLD E or `!crate`: a health box (100 health) |
| PILOT (`pilot`) | the MEDIC's submachine gun (Thompson / Swedish K), no pistol | 3 | E: fly a friendly helicopter; hold E: steal a landed, empty enemy one |

- **HOLD E is the one ability key on foot** (playtest 10, 24 Dec 2026; skink52: "holding E being the go to ... the try and avoid F press should be a general rule for gunfight type things"). 0.6 s, with
  a bar; a short E is always "use". F does nothing on foot. The fire mission became INFANTRY's own. New: the MEDIC, "a period appropriate smg with a health box that works
  similarly". The SNIPER got "a recon run that exposes all enemies (on the minimap) in a large radius". Rules, numbers and what was looked up: docs/SCRIPT.md "Abilities".
- **Playtest 11 (25 Dec 2026, skink52):** "recon run should be a killstreak, 5 kills too"; "healthbox should be destroyable though, 100hp or so. ammo box should be too but closer to 300hp, and it should explode and do around
  50 damage to those closest to it". Left open and settled here: only the enemy can harm a box; the explosion hurts the shooter's enemies and himself, as his own grenade would; the kills are his. docs/SCRIPT.md "Boxes that can be destroyed".
- **Why those numbers:** the box and the crate share limit, cooldown and life, so that neither is the better choice by rule; +50 is what the medi-shot and the aid station of a bot give. The recon run
  covers an area half as wide as the way from flag to flag, once per three kills in a life (until 25 Dec: per 90 s); the side's own pause (25 s) keeps five SNIPERS from having the radar full all the time (at most 41 % of it). The enemy hears and
  sees the aircraft and is told, so he can leave the circle.
- ASSAULT, RTO and ANTI-TANK merged into INFANTRY. Their uniforms stay in the infantry's skin pool (`CONFIG.SKIN_MERGE`). The ASSAULT
  carbine and the class smoke grenades went (since mv-1.8 a smoke is bought with round points, one at a time: docs/WEAPONS.md). Fire missions were anyone's from overhaul 4 to mv-1.9 (INFANTRY's since 24 Dec), earned by a 5-kill streak since 21 Dec (3.3 / "Call a fire mission"). The AT launcher is
  the AI's only (`KITS.at.aiOnly`): no rack or command gives it to a human, and the AT bots keep their scripted rockets at flying
  helicopters, which the balance runs are tuned with.
- **The class card** is the class menu: one line per class with the weapon he would deploy with, its one ability and the side's count /
  limit (the PILOT, still to earn, shows `1 FLAG`, or its price where a server sells the seat). It shows on arrival in the briefing room once a round, at every MOUSE1 / MOUSE2
  pick and on `!class`. There is no class text in play (skink52: "less HUD is better"); the class tag in the status box is unchanged.
  Lines are within the popup's 56 characters (longest 510 px of 644 at 20 px Bahnschrift, measured 19 Dec).
- **The PILOT is earned** by a flag capture ("PILOT EARNED  !pilot"; the map's own seat, `grantSeat`): it survives one death
  (`CONFIG.REQ.GRANT_GRACE`) and ends with the next one, the round or a side change. Where a server has an armory the seat can also be bought (18 points) for one life (`CONFIG.REQ.LIFE_UNLOCKS`). With no seat left a dead PILOT redeploys as INFANTRY. (21 Dec, skink52: "!pilot
  pulls the player straight to the heli pad even if they're alive") It is taken only while dead / in the briefing room (applies at the
  next deploy, at the pad), or alive within `CONFIG.PILOT_SWITCH.PAD_RADIUS` 700 u of an own pad and not in a fight for 4 s nor aboard a helicopter in the air (redeploy at
  the pad); elsewhere refused with nothing charged (`pilotGate`, 20_players.js; every route: !pilot, !air, !class pilot, the armory). Three a side, more than the
  side's one live airframe: the others steal (3.2), or wait on foot by the pad. The plugin ends a bought seat by the same rule
  (`Economy.LifeUnlocks`; the map names it in `hello`); it knows nothing of the earned one.
  (S5, 20 Dec) The 18 points are refused ("NO AIRFRAME FREE"; the card's PILOT line ends "NO HELI") while every airframe of his side is
  another human PILOT's or is coming home for one: a second paying PILOT had nothing to fly. A free one, one respawning, or one an AI
  pilot holds counts as open (`airframeOpen`). The seat of a capture is still given (its PILOT may steal one), but its "PILOT EARNED"
  toast shows only while an airframe and a PILOT place are open to him, and once a round.
- **The ammo crate (SUPPORT):** HOLD E on foot, or `!crate`, puts a crate down 56 u in front of him (pulled in short of a
  wall; refused on a step over 48 u or in water). One alive per soldier and 45 s between two (the plugin's rule in server mode); after
  the cooldown a new one replaces the old. A teammate on foot within 110 u who lacks at least 10 reserve rounds gets his primary and
  pistol reserve filled to the weapon's own maximum; the crate's owner gets "+1 RESUPPLY" (1 point, where a server keeps points) per teammate refilled, each teammate
  once per 30 s per crate. A crate lasts 120 s or 12 refills. (S5, 20 Dec: the point is paid only for a teammate whose primary was 10+
  rounds short, at most once per 30 s per teammate across all of the owner's crates (a replacement crate no longer resets it), and at
  most 8 a round (`CRATE.PAY_ROUND`): a squad firing ten rounds and stepping back in had farmed about 6 points a minute. An unpaid
  refill shows no toast to the owner.) The prop is the side's ammo case from the map (NVA case, US crate) as a
  `prop_physics_override` spawned by the script (`Entities.Spawn`, experimental) or taken from an `mv_crate_<k>` pool if the map ever
  has one; with neither it still works, unseen. Bots put none down. Simulated only: the spawn, the prop's physics and the refill on
  real weapons are unchecked in CS2.

The kit commands and the racks still set the class their kit belongs to (MG -> SUPPORT, SMG -> MEDIC, SSG 08 / AWP -> SNIPER, rifles -> INFANTRY).
Bots wear the class of their kit. (S5, 20 Dec) The class limits hold on every route: a rack or a kit command checks every limited class
(it checked only the old `per` classes, so E at a rack or `!sniper` there made a sixth SNIPER), the deploy re-checks the class whether
it was picked or came with a kit, and the SSG 08 and AWP count together against SNIPER 5 (their own kit limits of 5 each had allowed 10
sniper rifles a side; the MG likewise against SUPPORT 4).

Infantry extras:
- **Capture** (skink52, 23 Dec: majority; Coldfront has the same rule): stand within 350 u of a flag (not in a vehicle). One man takes any
  flag. The side with more men in the circle moves the bar, `min(3, own - enemy)` men's worth: 15 s for one man more, x2 / x3 on the prompt.
  Even numbers: it stands still. When the owner's side has more, an attacker's progress falls back as it does when he leaves. (Overhaul 1's
  Day of Defeat rules, two men at B and D and a freeze by a single defender, are gone; so is the hidden per-side time of S5 round 3.) Each flag shows a state: idle, capturing, blocked (attackers inside, but the owner has as many men or more), contested (even numbers on
  a neutral flag), reverting (the bar running back). A kill within 450 u of a flag your side holds is a defence (2 points since overhaul 6 S2, on the win screen).
- **Call a fire mission** (since 21 Dec a killstreak, `CONFIG.ARTY.STREAK`; skink52: "available from the start - this is
  overpowered, as it should be a killstreak. the target remains on the ground for a long time too"): 5 enemy kills in one life earn a
  token (artillery and helicopter kills never count; at most one held; kept through death until used or the round ends; bots earn
  none; since 24 Dec only as INFANTRY). With a token, hold USE 0.6 s while looking at open ground beyond 400 u (not at a station or a prop you can use). The side's
  battery fires a scripted salvo whether or not anyone crews it: from 2 s after the call, every gun in action and in range (T 3
  launchers x 2 rockets, CT 2 howitzers x 3 HE); counter-battery still sees the flashes. The ring on the ground goes 2 s after the last
  impact (about 10-16 s in all, was 45 s+); enemies within 700 u of it get "INCOMING". Every gun out: the token comes back. The kills are
  the caller's (no separate assist). Without a token the hold only says "FIRE MISSION: n/5 KILLS". Human
  crews may still lay on the mark and add rounds while it shows; a mark answered only by crews (the streak off) lives 20 s unanswered.
  One per player; 5 per team. With the streak off, a kill within 320 u of a crew-shelled mark within 15 s pays the caller an assist.
- **Ride**: E on a friendly helicopter's open door while it sits or hovers within 90 u of the ground takes a seat
  (gunner seats first, then rider seats). E again leaves. Leaving below 450 u with the helicopter slower than 300 u/s =
  fast-rope: you are placed 60 u below the door with a capped fall speed and no fall damage for 3 s. Higher = you jump: a passenger with a parachute (23 Dec), a gunner without
  (fall damage applies: don't).
- **Mounted guns**: E behind an M2 / DShK / quad-50 / the bridge MG takes it. Overhaul 1: the gunner stands at the grips on the
  ground (M2 46 u, DShK 42 u behind the pintle; in the quad-50's turret, hidden), walks round behind the gun as it traverses and is
  drawn for everyone else; the FOLLOW_POSITION camera sits at the sights (at least 42 u back, the near clip); the rounds converge on
  what the screen centre points at, and the sight shows the cross (limit when the view leaves the 60 deg cone, hot when the barrel is
  locked) and a pip where the bore really points. ATTACK fires hitscan with tracers, overheats after 6 s of fire, cools in 4 s. 40 damage
  to infantry, 7 to a helicopter per round. E or moving away leaves (back to the clear spot behind the gun).
- **Repair**: hold E 6 s on a disabled friendly gun to bring it back early.

### 3.2 Air (pilots, gunners, riders)

**Overhaul 1 (mv-0.8):** the helicopters fly a simulator model by default (`CONFIG.HELI.MODEL = "sim"`: persistent collective, rotor RPM
and torque, rate cyclic with SAS, mouse pedals, autorotation), with a cockpit camera, a helmet sight and aimable guns. Keys and the
model: [HELI_SIM.md](HELI_SIM.md). `"arcade"` keeps the model described below.

**Since 22 Dec 2026 (PT9):** two pads and two airframes a side (T two Mi-8TV, CT two AH-64). One flies; the second is unlocked for a side with fewer than 200 tickets or more than
100 behind (`CONFIG.HELI.SECOND`). A missile is fired with MOUSE1 on a lock; there is no SHIFT key for it any more (overhaul 4).

**Overhaul 2 (mv-0.9):** one live helicopter a side (`CONFIG.HELI.PER_SIDE = 1`, back 60 s after a loss): the T Mi-8TV with pods on
pad 3 and the CT AH-64 on pad 1; the other pads stayed as landing / repair spots. Both carry rockets (MOUSE1), a gun (MOUSE2) and 4
guided missiles (then SHIFT + MOUSE1). The Apache's pilot eye sits just ahead of the
windscreen. Pilots carry the medic's Swedish K (US) / Thompson (PAVN) and a medi-shot (until mv-2.11 a Five-SeveN / Tec-9). Details: [OVERHAUL_2.md](OVERHAUL_2.md),
[HELI_SIM.md](HELI_SIM.md) "Missiles". (S5 round 3, 20 Dec) The AH-64 has 120 hp (was 100; the Mi-8TV 160): the RPG-7's 45 a hit had
made it lose about twice the airframes the Mi-8TV did in the mixed balance set (simulated; `CONFIG.HELI_MODELS.apache.HEALTH`).
(Integration balance round 2, 21 Dec) 125 hp: on the integrated world it still lost 36 % more airframes than the Mi-8TV with human
pilots; at 125, 19 %. The AI Mi-8TV fights as a stand-off gunship (patrols 1,300 u short of its flag, holds there with the nose on
the nearest enemy, rocket runs break off at about 960 u); the AI AH-64 keeps the over-the-flag patrol (simulated; docs/SCRIPT.md
"Integration pass").

The rest of this section up to "Stealing" is the original design, kept for the numbers.

Per team 3 helicopters at the base pads: 2 transports (slicks) and 1 gunship. CT: UH-1H slick, UH-1C gunship (rocket
pods + nose minigun). T: Mi-8 slick, Mi-8 gunship (rocket pods). All procedural models; main and tail rotors are split
props spun by the script; skids/wheels, open doors, door guns modelled. 3 pilot slots per team.
(Overhaul 2: one live helicopter per side, both armed: heli track, docs/HELI_SIM.md. A pilot carries the Five-SeveN (US) / Tec-9 (PAVN)
and a medi-shot, so he can fight after bailing out.)

Flight model (`CONFIG.HELI`, see the script):
- Collective: SPACE climbs, CTRL (DUCK) descends: a target vertical speed (+-380 u/s) eased in 0.4 s. Nothing pressed = hold
  altitude (the model settles to zero vertical speed in 1.5 s).
- Cyclic: the mouse sets the nose direction (yaw follows the eye yaw with a 70 deg/s rate limit = pedals), W/S push the
  body forward/back (to +-900 u/s forward, 350 back), A/D strafe (+-380 u/s). Speed eases to the target (accel 0.45/s);
  the body tilts into the acceleration (pitch up to 18 deg forward, roll up to 14 deg sideways) and levels in hover.
- Ground effect: within 120 u of the ground descending faster than 120 u/s is softened to 120 u/s; touching down with
  tilt < 8 deg at < 140 u/s = landed (skids), else crash damage = 15 + speed/12, > 60 at speed destroys it.
- Collisions: a trace along the velocity each tick (ignoring every helicopter and players) and a rotor disc check
  (4 traces around the mast at rotor radius); a hit does damage proportional to speed. Trees are solid.
- Health 100. Rifle round 1.5, MG round 4, heavy MG 7, rocket 60, artillery shell within 260 u 70. Below 35 the engine
  smokes; at 0 the helicopter spins down over 2.5 s and falls with gravity, then explodes (pilot and everyone aboard die,
  credited to the last attacker within 10 s, as mg_trenchwarfare's crash credit). Wreck prop + smoke stays 40 s. A new
  helicopter appears on the pad 45 s later.
- Camera: chase view (FOLLOW_POSITION, back 420 up 110, eases back with speed) for the pilot and riders; gunners get a
  camera at the door looking along their aim. Instruments bottom-centre: artificial horizon, airspeed, altimeter (radar
  altitude), vertical speed, heading tape, rotor/health bar, seat list, rocket count and the "RTB" low-health lamp.
- Gunship pilot: ATTACK fires rocket pairs (14 per side, 0.6 s between pairs, re-arm 40 s at the pad), ATTACK2 (UH-1C
  only) the nose minigun for 3 s bursts (6 s cooldown). Rockets are script projectiles (2600 u/s, gravity 120, blast 300,
  150 damage, 90 to a helicopter).
- Door gunners (slicks: 2, gunships: 1): mounted-gun code on a moving mount: the aim cone is the door's side (120 deg
  wide, -60..+25 deg pitch). M60 / PK door guns: 25 damage to infantry, 4 to a helicopter, overheat 8 s.
- Landing zones: any flat ground; the pad at the base re-arms and repairs (8 s on the pad = full health).
- Bounds: soft box blends the aim toward home as mg_trenchwarfare's planes; the hard wall +600 destroys.
- Pilots never take friendly or world damage inside the helicopter (`OnModifyPlayerDamage` guard, as mg_trenchwarfare);
  enemy rifle fire that hits the helicopter prop hits the helicopter (health), not the pawn.

**Stealing (overhaul 6, S3, Playtest 7: "pilots can steal enemy helicopters").** A PILOT on foot near an enemy airframe that is landed
(on its pad or in the field), empty (no one in any seat) and not engine-out sees "HOLD E  STEAL <model>" and holds E for 3 s (the hold
bar reads STEALING). Damage to him, any hit on the airframe, letting go, walking off, anyone boarding it or a lift-off cancels it. Then
the airframe is his side's: it moves to that side's list, so its rockets, guns, missiles and kills are theirs and it is a target for its
old side; he is in its pilot seat. The models differ by side (Mi-8 / AH-64) and have one skin each, so the markings stay as they are (no
per-side skin to swap). While stolen its "pad" is a spare pad of the thief side (the ground crew fetch it there when it is abandoned) and
any of their pads repairs and re-arms it; no AI pilot flies a stolen one. Destroyed, it is its old side's again (the loss counts for the
side that flew it; the kill credit is the shooter's) and it respawns on its own pad; a round's end gives it back too. A PILOT of the old
side can steal it back the same way (it goes home). The robbed side has no live airframe meanwhile: one a side (`PER_SIDE` 1, unchanged).
Left landed with nobody in any seat for 60 s (`CONFIG.STEAL.ABANDON`, S3 review R6), a stolen airframe goes home by itself: its own side,
its own pad, where its AI pilots may take it again ("Our <model> is back on its pad"), so a thief who parks it and walks away does not
cost the other side its helicopter for the rest of the round. Simulated only (test/mock_heli_sim.mjs "S3 steal" and "S3 steal: an
abandoned stolen airframe goes home", test/mock.mjs scenario=classes).
(S5, 20 Dec) A respawned airframe cannot be stolen for 20 s (`CONFIG.STEAL.RESPAWN_GUARD`; the 3 s spawn guard stops damage only), so a
PILOT camping the enemy pad no longer takes each new airframe as it appears. For ABANDON a stolen airframe is in use only with its pilot
seat taken or a human aboard: a bot gunner left in it no longer keeps the other side's only airframe away, and no AI gunner is moved
into a stolen one. Simulated only (mock_heli_sim "S5 steal guard, gunner-only abandon, airframe open"). The steal is not exercised by
any balance run (no driver steals), so its effect on the balance is unmeasured.
(S5 round 2, 20 Dec) When an abandoned stolen airframe goes home, anyone of the thief's side still in a seat (a bot gunner) gets out
first, so he does not arrive in the enemy's airframe on its pad. Simulated only (same mock_heli_sim case).

**Hands aboard (overhaul 6, S4, Playtest 7: "knife sparks in the helicopter").** Nobody aboard a helicopter holds a weapon: the seat
stows the kit and the knife too (the parked pawn's knife swung into the hull on MOUSE1, and the whole crew saw and heard the sparks). A
human door gunner still holds his side's MG with an empty clip, so CS2 draws a gun in his hands; MOUSE1 only dry-clicks, the script's
hitscan does the damage. The kit and the knife come back on every way out. Simulated only.

**Skins and the crash rule (overhaul 6, S4).** A player's skin is never changed while he is dead or in the first 0.2 s of a life (the
ClothCrashGuard rule: a model with cloth bones set on a pawn whose death ragdoll still exists crashes clients); a change asked for
then goes on at the next chance. Every skin the map ships has no cloth bones (checked 19 Dec). docs/SCRIPT.md "Knife sparks and the
skin gate".

Why helicopters work here where mg_trenchwarfare dropped them: the whole thing is a script-moved `prop_dynamic` like the
biplanes (no physics, no thrusters), the pawn is parked at `MOVETYPE_NONE` and `Move`d with the prop, and riders are
parked pawns too. Nothing new in the engine, only in the script.

### 3.3 Artillery

**Overhaul 4 (17 Dec 2026, Playtest 5: "it seems you plot for all", walls that look jumpable but are not).** The guns are no
longer a role. Any soldier walks up to a gun and presses E: he sits at **that gun's sight** (a top-down map; WASD moves the reticle,
WALK for fine steps, R jumps through the fire-mission marks, MOUSE1 lays the gun and fires as soon as it is laid, E leaves; CT:
MOUSE2 swaps HE / SMOKE, HE inside 900 u goes as Beehive by itself). Each gun keeps its own target; there is no shared plotting
table any more (the FDC table is set dressing). While someone sits at a gun it loads itself (T: a rocket every 4 s up to 4; CT: a
shell every 5 s); nobody carries rounds (gone since 23 Dec). Missions come from
forward observers (anyone holding E on open ground, 3.1); MOUSE1 near a mark snaps to it and credits the observer. A knocked-out
gun is repaired by anyone holding E on it. The HUD says as little as possible: a 4-word prompt at the gun, four fields on the sight
(state, round, range, missions waiting), one first-time hint. Bots: the AI director still sends a bot crew to an empty gun on a thin
server; the bot leaves when a soldier sits at it. Classes now differ only in kit, plus PILOT (the one class that flies: E on a
helicopter puts a PILOT in the pilot seat, anyone else in a gunner / rider seat).
Pits (overhaul 4): CT two howitzers (was three) in one-course sandbag rings (27 u, under the 54-u jump, no invisible clip) with a
front and a back opening, the ready rack inside the pit; T three launchers (was four) in 26-u earth berms with no clip, the crates
inside. Three CT pits with a clear 140-u walkway between them do not fit inside the wire, nor four T pits on the camp's flat ground (docs/OVERHAUL_4.md).
The rest of this section is the original design (pre overhaul 4), kept for the numbers.

CT: three 105 mm howitzers (M102) in sandbag pits around the firebase FDC. T: four 122 mm single-rail rocket launchers in
jungle pits around a camp FDC hooch. Crew of up to 2 per gun (gunner + loader); one person can run a gun alone at half
the rate. 6 / 8 artillery seats per team.

The loop:
1. **Missions arrive**: fire-mission marks from the field (3.1), counter-battery flashes (an enemy gun that fires shows a
   fading flash mark on the board 3 s later, for 12 s) and the gunner's own free aim all appear on the **board** (the
   plotting table at the FDC: E to sit at it, like mg_trenchwarfare's sight: a top-down map, a reticle moved with WASD,
   Shift for fine). RELOAD cycles the active mission marks; ATTACK locks the target for your gun.
2. **Laying**: the gun turns and elevates to the solution over 0.5..3 s (proportional to the angle change); the board shows
   LAYING then LAID with the predicted 50 % circle (spread grows with range: sigma = 40 + 0.03 range).
3. **Loading**: E at the ammo rack picks up a round (the loader walks slower, 0.75), E at the breech loads it. Shell type
   at the rack cycles with ATTACK2: **HE** (radius 330, 170 damage, cover halves it), **WP smoke** (a 25 s smoke screen, 400
   u wide, blocks door gunners' and the enemy board's view of the area), **Illumination** is not possible (baked light), so
   instead **Beehive** (CT only: direct fire; when the target is within 900 u the gun fires a cone of flechettes: 60 damage
   to everything in a 25 deg cone to 900 u, hitscan) for base defence. T rockets: **HE rocket** only, but the loader can load
   1..4 rockets and the aimer fires them as a salvo 0.8 s apart; each rocket has a big spread (sigma 90 + 0.05 range).
4. **Fire**: ATTACK at the board (or JUMP at the gun) fires when LAID and loaded. Recoil animation (the barrel/cradle prop
   slides back 26 u and returns), muzzle blast, dust ring, the shot heard across the map (3D event, range 14000), whistle
   2 s before impact, impact effects, the mark on the board and on the FO's HUD ("SPLASH").
5. **Credit**: the gunner gets the kill, the loader the assist (the mg_trenchwarfare share rule), the FO the assist when the
   mission was theirs. Crews see their rounds fired / hits / missions on the HUD.
6. **Counter-battery**: a shell or rocket within 260 u of an enemy gun disables it for 40 s (smoke, crew thrown out of the
   seats, board shows DISABLED); any teammate holding E on it for 6 s repairs it early. Helicopter rockets do the same.
   The guns are therefore targets for everyone: pilots hunt the enemy battery, the battery hunts the helicopters' pads
   and the enemy guns.

Why this is more engaging than the mortar: the targets come from teammates (a reason to talk), the gun visibly moves,
there is a choice of shell, a salvo mechanic on one side and a direct-fire mode on the other, and the enemy shoots back
at you.

### 3.4 Conquest rules

- 5 flags, **500 tickets** each. A team holding 3+ flags bleeds the other **1 ticket per 6 s per flag over 2** (3 flags = 1/6 s,
  4 = 2/6 s, 5 = 3/6 s). A death costs 1 ticket. 0 tickets or the 20 min clock = round over. (Decided in overhaul 1: the first draft's
  400 / 3 s gave 8 min rounds in simulation; 500 / 6 s is what review pass 1 tuned and the script runs, `CONQUEST.TICKETS` / `BLEED_SECONDS`.)
- **Round flow** (overhaul 1, DoD): **prep** (15 s; 10 s on the map's first round, while clients load): flags locked, everyone held
  in the briefing room picking class and deploy point, "ROUND n" with the match score; **battle**: "ASSAULT BEGINS", the sides' bugles,
  the clock (20 min) starts; announcements are team-relative (CAPTURED / LOST / UNDER ATTACK / WE ARE BLEEDING / LAST 50 TICKETS /
  FINAL 2 MINUTES); **end**: the win screen for `END_DELAY` (14 s): winner and why, tickets, flags held, captures per side, the top 3
  players (kills, captures, defences), the reader's own line.
- **Wave reinforcements**: a dead man deploys at max(death + 5 s, his side's next wave). Waves come every 6 s + 0.2 s per living
  teammate (at most 10 s), 4 s later while the side holds 3+ flags, whichever side that is (skink52, 23 Dec; it was 2 s sooner). The briefing card counts down to the wave.
  (The brief proposed 0.4 s / man and 14 s: the shorter waves keep the stand-in's set pieces and the balance runs readable; raise after a playtest.)
- Flags start neutral; capture 15 s / man (max 3), with each flag's `need` (above). Owned flags are spawn points (the base always is).
- Spawn choice at deploy: base (default), any held flag (`!spawn a..e` or the HUD prompt cycled with RELOAD during the
  deploy countdown), or aboard a friendly slick waiting at the pad with a free seat.
- The HUD objective bar (top centre, under CS2's round timer) shows A..E ownership, capture progress and both tickets.
- Round start: the prep phase in the lobby with the briefing card; helicopters and guns reset.
- **Aid stations** (overhaul 2): a medi-shot crate at every flag, for the side holding it: one medi-shot per player every 60 s (picked up by
  walking to the crate), one free for each man who takes the flag, and pilots deploy with one. Bots standing hurt in a flag circle their side holds
  are healed there on the same cooldown (`CONFIG.AID`, docs/SCRIPT.md "Overhaul 2").
- **Emplaced guns and flags** (overhaul 2): a gun either side can take that stands at a flag (the bridge M2 at B, the temple DShK at D)
  belongs to the flag's holder (either side while it is neutral); a base gun keeps full damage on men to 45 m and falls to a quarter at 75 m (air targets always full),
  so the uncontestable firebase guns defend the base and the sky over it, not the capture zones (`MOUNT.FLAG_TIE`, `MOUNT.BASE_FALLOFF`).
- **Safe spawns, and the base defends the base** (PLAN_SPAWN, 22 Dec 2026; `CONFIG.SPAWNSAFE`, docs/SCRIPT.md "Safe spawns and base
  camping"). The rule the base guns follow above now applies to everything fired from a base:
  - an enemy on foot in a spawn ring's sanctuary (T 230 u, CT 270 u round the ring) is warned and killed after 6 s there; stepping out
    does not start the count over until he has been out for 20 s;
  - the deploy cover lasts 8 s at the base ring (until the first shot or leaving the base zone), until boarding for a PILOT at his pad,
    3 s at a flag;
  - rifles and MGs fired from inside the own base (a disc of r 1150) at a man outside his base do full damage to 1,800 u, a quarter
    past 3,000 u;
  - a small-arms kill from inside the own base on a man more than 2,500 u away earns no points, streak or merit (the ticket still goes);
  - no fire mission lands within 700 u of an enemy spawn ring.
  CT keeps its whole near defence (bags, bunkers, the M2s and the quad .50); camping the firebase just stops paying. Base AA over the
  pads and a points trickle for men near enemy flags are coded and off. Simulated only.
- Chat (overhaul 1): `say` is server-wide, so nothing per player goes to chat any more (help, hints, `!pos`, the armory list go to the
  HUD; captures to the announcement panel); chat is the fallback only for a player whose HUD is not up, rate-limited.

## 4. Assets

### 4.1 Procedural props (tools/p_*.py), all original, baked PBR + stock Valve textures where they fit

The list as planned. What exists today, with builder and switch: [ASSETS.md](ASSETS.md) "Overhaul 7". Built but placed nowhere: the Khmer models, our Huey, the PBR.

- `p_heli.py`: `heli_huey` (UH-1H slick, open doors, M60 door mounts), `heli_huey_gun` (UH-1C, pods + minigun), `heli_hip`
  (Mi-8 slick), `heli_hip_gun` (+ pods); `rotor_huey`, `rotor_hip`, `tailrotor_*` as separate props (origin on the hub);
  `wreck_huey`, `wreck_hip` burnt hulks. ~9-14k tris LOD0, decimated LODs.
- `p_arty.py`: `howitzer_m102` carriage (static) + `howitzer_m102_gun` (cradle + barrel, traverse/elevate/recoil by script),
  `rocket_rail` (DKB single-rail launcher: tripod + rail; the rail prop elevates), `rocket_122` (the round, flies as a prop),
  `shell_105`, ammo racks, `plot_table` (FDC board with map, protractor, radio, lamp), `fdc_bunker`.
- `p_guns.py`: `m2_tripod`, `dshk_wheeled`, `quad50_mount`, `m60_doormount` (the gun part pivots: `*_gun` props), `pk_doormount`.
- `p_base.py`: bunkers (log/sandbag, 2 sizes, roof PSP), `psp_pad` (pierced steel planking helipad with H), `fuel_bladder`,
  `drum_55` (+ stacks), `gp_tent`, `toc_antenna`, `water_trailer`, `latrine`, `conex`, `guard_tower`, `claymore_sign`,
  `fsb_sign`, `ammo_can`, `c_ration_box`, `cot`, `radio_prc25`, `jerry_can`, `rucksack`, `m16_rack` (arms rack = kit station).
- `p_village.py`: `hooch_a/b/c` (bamboo + thatch, 2 with a loft), `school`, `shrine`, `well`, `bamboo_fence_*`, `rice_basket`,
  `water_jar`, `drying_rack`, `haystack`, `pig_pen`, `ox_cart`, `sampan`, `fish_trap`, `market_stall`, `propaganda_board`,
  `punji_stakes`, `cook_fire` (logs + pot; fire particle on top), `bicycle` is stock.
- `p_jungle.py`: `elephant_grass_a/b/c` (card clusters, alpha), `rice_clump_*`, `reeds`, `bamboo_clump`, `rubber_tree`,
  `log_fallen`, `dead_tree`, `vine_curtain`, `camo_net_*` (alpha lattice), `root_tangle`.
- `p_wreck.py`: `c123_fuselage`, `c123_wing`, `pbr_wreck`, `truck_wreck`, `m113_hulk`, `cargo_pallet`, `parachute_silk`.
- `p_bridge.py`: `truss_span` (x2), `bridge_pier`, `checkpoint`, `french_bunker`.
- `p_temple.py`: `khmer_gate`, `khmer_tower` (climbable), `lintel`, `naga_balustrade`, `guardian_statue`, `fallen_blocks`.
- Karst towers are world meshes (section 5, `tools/mv_karst.py`); `p_karst.py` builds the plants on them.
- From mg_trenchwarfare / create: `p_sandbag` (walls, low walls), `p_wire` (concertina, posts), crates, signs via `geo.decal`.
- `fx_models.py`: tracer, rocket (finned), marker ring (fire mission), gun pip, smoke marker (WP), rotor blur disc (alpha).

### 4.2 Stock CS2 assets used (as planned; today: [CREDITS.md](CREDITS.md))

Foliage: `models/props/de_aztec/hr_aztec/aztec_foliage/*` (banyan large/medium/small + roots + vines, tropical foliage
large/medium/small, fern a/b/c, yucca), `models/de_anubis/foliage/palm_tree_*`, `models/foliage/weeds/*`, `models/foliage/
ground/ground_leaves_*`, `models/cs_italy/foliage/taro|hosta|fern`. Ruins: `models/props/de_aztec/hr_aztec/aztec_walls/*`
(stone walls, rubble, rocks), Anubis pillars/statue. Vehicles: `models/vehicles/bicycle_01/*`. Terrain: `materials/de_ancient/
hr_ancient_blend_*` (mud/grass/dirt/rock/moss blends with vertex paint), `materials/de_nuke/hr_nuke/hr_river_water_001` or
`hr_aztec_water_shallow` for the river and paddies, `models/de_anubis/unique/water_wall02` + `water_falling02` for the fall.
Particles: `copter_land_loop_1_dust_low`, `copter_takeoff_1_dust_low`, `explosion_basic`, `impact_dirt`, `env_fire_small`,
`barrel_burning_engine_smoke_dark`, `ambient_smokestack`. Sounds: stock weapon sounds for the M60/minigun bursts as
mg_trenchwarfare did, everything else synthesised (howitzer, whistles, jungle ambience); since overhaul 2 helicopters and guns layer CS:GO recordings ([SOUNDS.md](SOUNDS.md)).

### 4.3 Player models

GMod ports already converted in `create/playermodels` (local/server use; author permission needed before the Workshop):
T `nva_soldier`, `vietcong_soldier`; CT `soldier2_woodland`, `us`. Applied as mg_trenchwarfare's uniforms (`CONFIG.UNIFORMS`,
cache props; no opt-out, the server's shop is the only other source of a look). If first-person issues appear, `UNIFORMS_ON false` falls back to stock agents.
Overhaul 2: per side and class skins (`CONFIG.SKINS`, skins track) with a PILOT list for aircrew; the four uniforms are the fallback.
Every skin model needs a cache prop (or a `LAYOUT.precache` entry) so the map loads it before `SetModel`.

## 5. Terrain and world construction (tools/make_map.py)

- `layout.py`: every coordinate above, `height(x, y)` (valley profile + river carve + terraces + hill + karst bases +
  roads + craters), `river_y(x)`, the paddies grid, zone outlines, POIs (flags, pits, pads, stations, spawns), the
  `karst` list. Shared with the radar, the FDC board render and the script config (exported to `out/layout.json`).
- Terrain: `vmapgen.Terrain`, 512 tiles, cells 32 within 900 u of a flag/base, 64 in the valley, 128 on the outer slopes.
  Paint: blend weight by slope/wetness (mud near water, grass on terraces, dirt on roads, rock on steep ground), tint
  darker under canopy. Holes under karst footprints and the tunnel portal.
- Karst towers: separate open meshes (polar grid, radial fBm, overhangs, flat tops), rock/moss blend with vertex paint.
- Water: river sheet (one open sheet following `river_y`, never overlapping the paddies), paddy sheets per cell, the fall
  pool. All at most 6 u over their floors. `func_water` is not used (no swimming: the river is a ford).
- Clips: `toolsplayerclip` slabs on the firebase wire, karst side walls (keep players from scaling), map edge walls;
  `toolsinvisibleladder` for the temple tower and the guard tower ladders.
- Tunnels: as mg_trenchwarfare's saps (closed 16-u grid meshes), 3 portals, lamps unshadowed.
- Lightmap volumes over the walkable band; probe volumes: valley 64, bases 48, tunnels/bunkers 32, far slopes 108.
- Vis: Lowest over all, Lower over the valley floor, Low in the tunnels, bunkers and the temple gallery.
- Lobby room below the map with the banner, 32+32 spawns, nav seed.
- Entities for the script (full list: [CONTRACT.md](CONTRACT.md)): `mv_heli_<t|ct>_1..2`, `mv_rotor_*`, `mv_tail_*`, `mv_gun_<t|ct>_1..4` (+ `_tube`), stations
  (`mv_rack_*`, `mv_board_*`, `mv_breech_*`), `mv_mount_N` (+ `_gun`), `mv_flag_a..e`, `mv_cap_*` spawn points, pools of
  particles / sounds / shakes / tracers / rockets / markers, cache props, HUD, soundscape.
- Edit preservation and delta patches exactly as mg_trenchwarfare (vis groups `mv_gen`, `mv_user`), per-section seeded rng
  from the start so user obstacles never cascade.

## 6. Script (src/*.js -> maps/scripts/mg_monsoon.js)

Modules joined by `create/build/build.mjs`: `00_config`, `10_util` (vectors, angles, hud cache, pools), `20_players`
(roles, spawn flow, kits, uniforms), `30_heli` (flight, seats, door guns, rockets, damage, wrecks), `40_arty` (board,
missions, laying, loading, shells, counter-battery, repair), `50_mounted` (emplaced guns), `60_conquest` (flags, tickets,
spawns, round end), `70_hud` (role cards, instruments, board, objective bar), `80_ambient` (smoke columns, distant fire,
birds), `90_main` (think, events, chat, damage guard, bots); overhaul 6 added `07_cfg_server` + `27_server` (the plugin bridge), `25_weapons`
(points, unlocks), `28_crate` (the SUPPORT's ammo crate) and `32_steal` (pilots stealing helicopters). Mock: `test/mock.mjs` (from mg_trenchwarfare's, with seats,
flags and guns), `tsc` types. 22 Dec added `29_shop` (looks from the server), `44_cfg_ground` + `45_combatfx` (effects) and `62_spawnsafe`. Performance budget: < 2 ms per tick at 32 players on the mock.

**Server plugin (overhaul 6, S1; since 22 Dec 2026 WarfareMode, `create/serverplugins/WarfareMode`, in place of `plugin/MonsoonMode`).** The
CounterStrikeSharp plugin keeps the humans' round points, amounts, prices and upgrades, the server's class / pilot limit numbers (the script still counts who holds each class and pilot seat), the ammo-crate rule, the uniform shop, server credits and the skin rule (models only on living pawns);
the script keeps the per-tick world and asks the plugin through `echo mv_evt ...` lines, the plugin answers with `RunScriptInput`
(docs/SCRIPT.md "Server plugin bridge"). Without the plugin (mv-1.6) there are no points, no armory and no shop; the script keeps its own class limits, crate rule and uniforms. Private use: the plugin runs only on
skink52's or a local server. Built and simulated, not yet run in CS2.

## 7. Verification plan (before CS2)

1. `check_mesh.py` on the vmap; `Placer.audit()` overlaps; a top-down render with zones, roads and props; first-person
   software views of each zone (`smd_view.py`).
2. Turntables for every prop; stock-material previews; LOD deviation report.
3. `hud_check.py` on the HUD in every state; `mock.mjs 32 600` clean with pilots, gunners, riders, crews and FOs driven;
   `tsc` clean; script time on the mock.
4. Entity contract check: every name the script looks for exists in `entities.json` (a test).
5. Review passes: world (holes, floating props, clip gaps, unreachable spots), gameplay (distances, sightlines, times),
   docs. Each pass recorded in NOTES.md.
6. In CS2 (when the PC is free): compile under the watchdog, then the TESTING checklist.
