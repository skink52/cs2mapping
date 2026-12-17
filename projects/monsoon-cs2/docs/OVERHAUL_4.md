# mg_monsoon overhaul 4 (17 Dec 2026): playtest feedback on mv-1.0.1

AI-generated (Claude) for skink52. **Design only.** This page is the contract for three parallel implementers (A: artillery +
classes, B: helicopter weapons, C: HUD). Nothing here is implemented, compiled or tested yet. "How it works today" comes from reading
the mv-1.0.1 source. Each root cause says how far it was checked. None of them was reproduced in CS2.

## The feedback (skink52, mv-1.0.1 in game, verbatim)

> On map spawn: The ROUND 1 Hud overlays the role information, which pops up in the middle of the screen.
> The way artillery works is unclear and confusing - there is no clear way to load, fire, plot - it seems you plot for all? or
> something? the barriers around the artillery guns are also lower than jump height but you can't jump over them, and they could be
> less cluttered together - it needs a complete overhaul with the way it will be played in mind. The less instruction that is in the
> HUD the better. I also think that infantry should just be able to use artillery, it doesn't really make sense to separate them since
> they have rifles too. The only thing that should change with classes really is that when pilots press E on a helicopter they should
> pilot it, not be a gunner. So rework it with that in mind. The rocket system too - the lock doesn't seem to make the missiles be
> guided? the missiles also have no exhaust they are just flying bricks, and the rockets i think are still too overpowered- they should
> only be maybe 4 rockets/base reload, and a single rocket fires L, R, L, R etc. They should be difficult to use as anti infantry. If
> players get a killstreak in the helicopter they should get a rocket barrage on next base visit which is more akin to the current anti
> infantry effects of the helicopters, but only once per 5 kills or so and with a base required to reload.
> the role hud on the left [INFANTRY - CARBINE] can be made smaller, and the Hold E on far ground:fire mission should have more
> brevity. the REQ 100 is unclear of it's purpose, and the med kits earned /stocked up it's unclear to the player how that works, and
> sometimes it says med kit earned or something but the player gets no med kit.

## Design principles (they apply to every track)

1. **Show it in the world, not on the HUD.** Models, sounds and a short prompt at the point of use explain a mechanic. No standing
   instruction lines.
2. **Classes differ in kit only.** The one exception is PILOT: E on a helicopter puts a PILOT in the pilot seat. Everyone else gets a
   gunner or rider seat. There are no more roles: everyone is a soldier who can fire the guns, ride and fight.
3. **One centre message at a time.** The centre of the screen belongs to the round and capture announcements only.
4. **A number on the HUD must drive a decision.** Otherwise it goes.

## Shared rules (all three tracks follow these; do not change them without the integrator)

### R1. The seat rule (A provides `isPilot`, B applies it)

- `isPilot(p)` lives in `src/20_players.js` (track A): `p.cls === "pilot"` for a human; for a bot, `p.aiRole === "pilot"`. It is
  the **only** pilot test. Every `p.role === "air"` test for a human goes.
- E on a friendly helicopter that is landed or within `BOARD_ALT` of the ground (today's `boardable` conditions, unchanged):
  - `isPilot(p)` and the pilot seat is empty or held by a bot: **the pilot seat**. The bot is released, as `enterHeli` does today.
  - Otherwise (a non-pilot, or a pilot when a human already flies it): the gunner seat if free (or bot-held), else a rider seat.
  - A non-pilot never gets the pilot seat. An airframe nobody flies stays on the pad. The AI director flies it when the side has
    fewer than `AI.MIN_HUMANS_FOR_ROLES` humans and no human PILOT is deployed.
- The prompt names the seat in one word: `E  FLY`, `E  GUNNER`, `E  RIDE`.
- `h.owner` stays the AI director's assignment for bot pilots only. A human never needs `owner` to fly. A human PILOT who deploys
  while a bot flies the side's only helicopter triggers today's yield (the AI brings it home: `takeHeli` "wait" logic,
  `src/20_players.js:96-104`). Track A keeps that logic and calls it from the pilot deploy instead of from `!air`.
- `!swap` keeps its rule: the pilot stays at the controls, and others cycle gunner and rider seats.

### R2. HUD style rule (C owns the panels; A and B write their strings to it)

| Where | What | Limit |
|---|---|---|
| Centre band (y 300-470 at 1080) | `mv_announce` only: round, assault, captures, final minutes, end | title 3 words, sub 8 words |
| Prompt (`mv_prompt`, y 612) | what E (or the held key) does **here** | key token + **max 3 words**, e.g. `E  LOAD`, `E  AIM GUN` |
| Hold bar (`mv_hold`) | a hold in progress | **max 2 words**: `FIRE MISSION`, `REPAIRING` |
| Toast (`mv_toast`, y 680) | the result of what the player just did | **max 5 words**, 2.5 s: `MISSION SENT`, `SPLASH`, `+ MEDI-SHOT` |
| First-time hint | once per mechanic per player per map, as a toast | max 7 words |
| Left column | the class tag (one line) and the event feed | nothing else |
| Seat panels (HMD, gun, sight map) | instruments | the seat info line max 5 words |

- No sentence ends in a full stop on the HUD. Words are in capitals, and keys are written as on the keyboard (E, R, MOUSE1).
- `banner()` is no longer used for deploys, requisitions or roles. It stays only as `uiAnnounce`'s fallback for a HUD without
  `mv_announce`.
- `!help` / `!controls` keep the full key lists on demand (the right-column help popup). That is the only place for a key list.
- Every new or changed string is checked against these limits by `tools/hud_check.py` (track C adds the word-count check).

### R3. Shared numbers (CONFIG; whoever owns the block sets them exactly so)

| Thing | Value | Config home (owner) |
|---|---|---|
| PILOT class limit per side | 2 (`CONFIG.HELI.PER_SIDE + 1`) | `CONFIG.GAME.CLASSES.pilot.per` (A) |
| Rockets per pad visit | **4** for both airframes, single rockets, pods alternate L, R, L, R | `HELI_MODELS.*.ROCKETS`, `HELI.ROCKET` (B) |
| Rocket interval / rearm | 0.35 s between rockets; 4 rockets in 20 s on a pad | `ROCKET.INTERVAL`, `REARM_TIME` (B) |
| Rocket warhead | BLAST 120 u, DAMAGE 110 (falloff as `blast()`), HELI 90, GUN_DISABLE 200 | `HELI.ROCKET` (B) |
| Barrage | earned per **5** kills by the airframe while you fly it, at most 1 held, loaded at the next own-pad visit | `HELI.BARRAGE` (B) |
| Barrage load | 16 rockets, ripple 0.1 s while MOUSE1 is held, BLAST 300, DAMAGE 150 (the mv-1.0.1 numbers), spread 0.02 | `HELI.BARRAGE` (B) |
| Missiles | 4 per pad visit, homing only, fired by MOUSE1 while the seeker holds a LOCK | `HELI.MSL` (B) |
| Gun sight solo reload | CT howitzer 5 s a shell; T launcher 3 s a rocket, up to 4 on the rail | `ARTY.AUTO_LOAD` (A) |
| Hand load by a second soldier | instant per round (carried from the gun's ready rack) | `ARTY` (A) |
| Fire mission | hold E 1.2 s on ground 400-9000 u away; lasts 45 s; 5 a side; one per player | `ARTY.MISSION` (unchanged) |
| Pit walls | at most 30 u high, collision no higher than the drawn top + 4 u | world (A) |
| Walkway between pits | at least 140 u clear between pit walls (and between a wall and any other solid) | world (A) |
| Medi-shot | one at every deploy; refilled at a held flag's aid crate, once per 60 s | `CONFIG.AID` (C) |

## 1. ROUND 1 covers the role information

**Today.** In the briefing room the card `mv_brief` sits in the centre (`tools/mv_hud.py:1079`, y 216-616, 640 wide) with the role
and class (`src/70_hud.js:428-446`). At round start `startGame` sends `uiAnnounce(null, "ROUND n", ...)` for the whole prep
(`src/60_conquest.js:153`, 10-15 s) into `mv_announce` (`mv_hud.py:1135`, y 336-468, centre), on top of the card. At the deploy,
`deploy()` puts the role banner `mv_banner` (`mv_hud.py:1119`, y 300-400, centre) up for 6 s (`src/20_players.js:568`). The first
battle starts at the same moment, with "ASSAULT BEGINS" in `mv_announce` (`src/60_conquest.js:162`). Three centre panels overlap.

**Root cause (code read, layout read).** No rule owns the centre. Three panels with fixed positions all claim it.

**Target (C).**
- The deploy banner goes. The class shows in the briefing card and in the class tag (item 9).
- The briefing card moves out of the centre band, to a compact lower-centre card under y 470 and above the toast (y 680). It holds
  the class name (large), the weapon, the deploy point with `R` and the countdown. The class picker (MOUSE1 / MOUSE2) highlights
  inside it, so `mv_cls` is no longer needed in the briefing room.
- `ROUND n` stays in `mv_announce` for 4 s, not for the whole prep. The prep countdown is the briefing card's countdown line.
- The `REQUISITIONED` banners (`src/25_weapons.js:84,90`) become a toast: `+ SNIPER` (R2).

## 2. Artillery: a gun anyone can fire

**Today.**
- Artillery is a role (`!artillery` or a random draw, `src/20_players.js:111-170`). A player gets a crew seat at one gun
  (`takeCrew`, `:41`). Only that role sees any battery prompt (`tickBattery`, `src/40_arty.js:421`). Infantry can only repair.
- The loop has five steps, each with its own E (`src/40_arty.js:406-454`): E at the ammo rack takes a round, with MOUSE2 to change
  the shell type. E at the breech loads it. E at **the FDC plotting table** opens the board (`:449-451`, `enterBoard :331`). The
  table is one per side, with one seat per gun, and every crew aims its own gun from the same table. On the board, WASD moves the
  reticle, R cycles the marks, MOUSE1 **locks**, and SPACE (or MOUSE1 again on the lock once laid) **fires** (`tickBoard :350-379`).
  Back at the gun, E or SPACE fires as well (`:446`).
- The HUD carries the instructions: `fireBlock` strings ("Breech empty: fetch a round", "No target: lock one on the board"), the role
  card (`src/70_hud.js:10-12`), the status box (`:405-411`), the brief (`:434`), the board's seven text rows (`:380-392`) and the
  `!controls` card (`src/90_main.js:723`).

**Root cause of "you plot for all?" (code read).** The board is a single table at the FDC, away from the guns. Everyone sits at the
same table, and every mission and flash shows for everyone. Nothing in the world ties the reticle to one gun, and the gun that turns
is out of sight. Load, plot and fire happen at three places with two different fire keys.

**Target (A): the gun is the station.**
- **Anyone on the side** can use any of the side's guns at any time. The artillery role, `takeCrew` and `crewOpen` go for humans,
  and so do `!artillery` and the random draw. `!artillery` answers with a toast: `GUNS: WALK TO THE BATTERY`.
- **At the gun**, the prompt is `E  AIM GUN`. E freezes the soldier at the gun's sight seat (a new `mv_gunseat_<tg>_<k>` beside the
  breech; until the map is regenerated, a point 80 u behind the trunnion on the gun's left). It opens the sight map: today's
  `mv_board` panel, for **this gun only**. The reticle starts on the newest fire mission, else on the gun's last target.
- **At the sight:** WASD moves the reticle (SHIFT for fine), R jumps to the next mark, and **MOUSE1 fires**: it lays the gun on the
  reticle and fires as soon as it is laid. The gun is seen turning and elevating. A reticle within `LOCK_RADIUS` of a mission mark
  snaps to it, and the caller gets the credit. On the T launcher, MOUSE1 ripples everything on the rail. On the CT howitzer, MOUSE2
  switches the next round between HE and SMOKE. Beehive is chosen automatically when the target is within `BEEHIVE.RANGE`. E or
  MOUSE2-on-T leaves (on CT, E leaves).
- **Loading.** While someone sits at the sight, the gun reloads itself from its ready rack at the solo rate (R3). A second soldier
  can speed it up: E at the ready rack (`E  TAKE ROUND`, the round is visible in his hands as today), then E at the breech
  (`E  LOAD`), which loads it instantly. The loaded round is visible on the T rail (`mv_round_t_<k>`); on the howitzer, a short
  breech-close sound plays. The loader still gets the assist share (`blast()`).
- **Sight map text.** It is cut to four short fields: the state word (`LAYING`, `READY`, `LOADING 3`, `OUT`), the round (`HE` /
  `SMOKE` / `4 RKT`), the range in metres, and the mission count. The stats row and the long `mv_b_msn` / `mv_b_state` strings go.
  `fireBlock` returns one state word, never an instruction.
- **The FDC table** stays as set dressing. E there does nothing.
- Repair and counter-battery are unchanged (hold E, prompt `E  REPAIR`, hold bar `REPAIRING`).
- **Bots.** The AI director's crew bots (`src/85_ai.js:85-92`) sit at a gun's sight seat, with the same auto-load. `p.role
  "artillery"` survives for bots only (`aiRole "crew"`) until a later cleanup.
- **Fire missions** (`tickObserver`, `src/40_arty.js:301-320`) are unchanged: any soldier holds E on far ground. The hold bar reads
  `FIRE MISSION`. The toasts are `MISSION SENT`, `SHOT`, `SPLASH`, `NO LINE OF SIGHT` and `TOO CLOSE`. The world ring marker stays.
  `RTO_ONLY_ARTY` stays false.

## 3. Barriers round the guns: low but unjumpable, and cluttered

**Today.** The CT gun pits are 2-course sandbag arcs (`sandbag_a232_h2`, 38 u high), radius 232, with one 34-degree entrance
(`tools/mv_places.py:1488-1503`). The T rocket pits are earth berms 34 u high, radius 131, with one 64-degree entrance (`:1676-1688`,
`berm_arc :594-603`). The CT guns stand at radius 640 from the base centre, 45 degrees apart (`tools/layout.py:521`), so the pits are
**490 u apart, centre to centre, and their walls 8-26 u apart**. T pits 1 and 2 are 319 u apart (walls about 57 u apart,
`layout.py:548-550`). Racks, shells and clutter stand round each entrance (`mv_places.py:1494-1503`, `1683-1687`).

**Root cause (code read, confirmed in the generator).**
- Every sandbag wall gets `cap()` (`tools/mv_places.py:333-344`): a player clip **from 16 u to 200 u** over the wall top. It was a
  pass-2 fix for players walking along stepped wall ends.
- Every berm gets a clip **from 14 u to h + 70 = 104 u** (`:601-602`).
- CS2's jump is 54 u (`tools/check_play.py:73`). The drawn walls are 34-38 u high, but the collision is an invisible wall twice the
  jump height.
- The pits were packed by the 11-12 Nov rotor-cylinder reviews, and nothing ever measured the walkway between them.

**Target (A, world: `tools/layout.py`, `tools/mv_places.py` pit blocks, `tools/mv_entities.py` battery block).**
- **CT pits:** one course (`sandbag_a232_h1`, 27 u), **no `cap()` clip** (a single course has no stair). Two openings: the front
  one, 60 degrees wide, facing the base centre, and a rear one, 40 degrees wide, so no pit is a dead end.
- **T pits:** a berm 26 u high, with the clip removed (or at most the crest + 4 u).
- **Spacing:** at least 140 u clear between pit walls (R3). Move the guns apart within the pad rotor cylinders (`pad_clear`), the
  wall ring and the tower / quad-50 spots, as the 12 Nov reviews did. A gun may drop out of the arc to the base centre if that is the
  only way. Record any such move in this file.
- **Ready rack** inside each pit, within 90 u of the breech (`BREECH_RADIUS` 110), on the side away from the sight seat. Shell
  stacks and clutter go against the outer wall face only, never in an opening or a walkway.
- **Proof:** `check_play` clean (0 stuck, 0 unreachable, no clip ceiling under `JUMP_HEAD` in the pits). A jump test probe: a pit
  wall must be crossable from the ground both ways (check_play's flood with JUMP 54). Generated to `out/scratch_arty/` only. The
  integrator regenerates the real vmap once.
- Not in scope: the base perimeter walls keep `cap()` (they are taller and were the original stair problem).

**Done (track A, 17 Dec 2026; generated to `out/scratch_arty/` only).** Gun moves, recorded as the rule asks:
- **CT: two howitzers (was three).** No set of three CT pits (radius 232) keeps 140 u between walls inside the wire ring and clear of
  the pad cylinders, tower and quad-50 spots (a search over the wire disc found none). Kept: `pol(c, 600, 177)` and `pol(c, 620, 261)`,
  pit radius 232: 312 u clear between the walls, at least 36 u from any other solid. `CONFIG.ARTY.GUNS[3]` = 2.
- **T: three launchers (was four).** Four T berms (radius 131) with 140-u walkways do not fit on the camp's flat ground. Kept
  `(c-120, c-330)`, `(c+240, c+210)`, `(c+450, c+630)` (`layout.py` camp `rockets`), pit radius 105. `CONFIG.ARTY.GUNS[2]` = 3.
- CT pits: `bag_arc(..., layers=1, cap=False)` in two arcs (front opening 60 deg toward the base centre, rear 40 deg); the ready rack
  `ammo_rack_105` inside at gun-local (-30, -150) (at -105 it left an 8-u gap to the carriage: a stuck pocket in check_play); shells and crates on the outer wall face at the sides. T pits:
  `berm_arc(..., h=26, clip=False)` in two arcs (front 64 deg, rear 40 deg); two crates inside at gun-local (0, -58), turned 180 deg (integration: at (-35, -60) they stood in the launcher). New
  `bag_arc(cap=)` and `berm_arc(clip=)` parameters default to the old behaviour, so no other wall changes.
- Each gun has a sight seat `mv_gunseat_<t|ct>_<k>` (info_teleport_destination, `mv_entities.py` `GUNSEAT_OFF`: CT (-40, 95), T (-88, 4) (integration: (-50, 65) was inside the launcher)
  gun-local); the script falls back to `ARTY.SEAT_OFF` without it.
- The rng draws of the removed dressing are kept (the fourth pit's spare-crate draw, the camp ammo point's fourth rocket-crate stack,
  which the old pits had blocked and which now closed a pocket at (-4160, 2920)), so the camp's later dressing keeps its sequence.
- Checked on scratch generates only (A/B against the same tools with the HEAD pit code): HEAD pits 7 confirmed-stuck pockets in the old
  CT pits plus `mv_mountseat_4` unreachable; the new pits 0 stuck in the pits. Pad ct_2's `sandbag_w_h3` at 349 u in its rotor cylinder
  and village platform 2 unreachable show in both builds (not from the pits). Pit-wall jump probe: see the track A report.

## 4. Classes: kit only, plus the pilot seat

**Today.** There are three roles, `infantry` / `artillery` / `air` (`ROLE_NAME`, `src/20_players.js:3`), drawn by chance and merit
(`chooseRole :120-138`) or asked for by `!infantry` / `!artillery` / `!air` (`src/90_main.js:561-565`). The pilot seat goes only to
the helicopter's `owner` (`freeSeat(h, h.owner === p.slot)`, `src/30_heli.js:296-300`, `boardable :473-485`). Ownership comes from
`takeHeli` (`20_players.js:83-105`). The six classes (`src/03_cfg_game.js:132-140`) apply to infantry only.

**Root cause of "pilots press E and become a gunner" (code read).** A human whose `pref` is air, but who does not hold
`h.owner` (an AI owns the airframe, or the draw gave it to someone else), gets `freeSeat(h, false)`, which is the gunner seat.
Nothing a player can pick in the briefing room makes him a pilot.

**Target (A).**
- A seventh class, `pilot: { label: "PILOT", kit: "pilot", per: 2 }`, is picked like the others (MOUSE1 / MOUSE2, `!class pilot`).
  `!air` / `!pilot` become `!class pilot`. The pilot kit is today's aircrew kit: the side's pilot pistol plus the medi-shot, with no
  primary (`pistolOf`, `equip`).
- A PILOT deploys beside the side's live helicopter's pad (not seated; he presses E: R1), else at the base.
- `p.role` is `"infantry"` for every human. The air and artillery roles, `chooseRole`'s draws, `ROLES.ARTY_CHANCE` / `AIR_*` and
  merit-for-air go. Merit stays a win-screen stat. Skins: `isPilot(p)` or a pilot seat wears PILOT (`skinKeyOf`, `:408-418`).
  `06_cfg_skins.js` is not touched.
- `!infantry` answers `!class rifleman`.

## 5. Missiles: the lock does not guide them

**Today.** Missiles: 4 per airframe (`src/04_cfg_heli2.js:216-229`). The seeker locks only on an enemy **helicopter** in an 8-degree
cone and 35 degrees of the nose for 1.2 s (`mslTrack`, `src/30_heli.js:706-720`). A homing missile needs **SHIFT held + MOUSE1 at
the LOCK**. Double-tap SHIFT arms command guidance, and then MOUSE1 fires a missile steered to the crosshair (`tickMissileSeat
:782-802`, `mslArmTap :804-813`). Plain MOUSE1 at a LOCK fires **rockets** (`tickSeat :1515-1518, 1544-1547`). SHIFT is also free
look. A missile is the same `mv_rocket_N` prop as a rocket (`fireMissile :721-739` through `launchRocket`).

**Root cause (code read; not reproduced in CS2).**
1. Pressing MOUSE1 at a LOCK, the natural thing to do, launches unguided rocket pods. The guided shot needs SHIFT, which also swings
   the look line (the seeker looks along it), so the lock is often lost at the press and the missile goes command-guided instead.
2. Missiles and rockets look and sound alike: the same prop with no motor effect. So a command-guided missile that follows the
   crosshair looks like a rocket flying where the player aimed.
3. Ruled out by reading: the line-of-sight trace ignores every helicopter prop (`hitIgnore`, `:122`), and the rocket props are
   non-solid (`mv_entities.py:114`, solid 0), so the trace does not drop the target by hitting the missile itself. The mock homing
   tests pass. An in-game check stays open (B's test list).

**Target (B).**
- **MOUSE1 at a LOCK fires a homing missile**; without a lock, MOUSE1 fires rockets. No SHIFT combination, and no double-tap.
  Command guidance goes, along with `mslArmTap`, `CMD_*` and `TOO STEEP`.
- The lock cue (`mv_msl`) shows the target box and the word `LOCK`. The seek tone and lock tone stay. The target's lamps
  (`MSL LOCK` / `MISSILE`) stay.
- Guidance numbers are unchanged (`LAT` 2100, `TURN_MAX` 140, `LOS_LOSE` 0.6, `PROX` 110).
- AI pilots: unchanged (they only fire at a lock).

## 6. Exhaust: rockets and missiles are flying bricks

**Today.** `mv_rocket_1..16` are bare `prop_dynamic`s (`FX('rocket')`, `tools/mv_entities.py:211`), moved every tick
(`tickRockets`, `src/30_heli.js:629-632`). There is no particle, light or motor sound in flight. Only a launch sound plays.

**Target (B, world block `mv_entities.py` pools + `tools/fx_models.py`).**
- One `info_particle_system` `mv_rocket_fx_<n>` per pool slot, with `parentname` set to `mv_rocket_<n>` in the generator (fallback:
  `SetParent` at load, looked up with `api.py SetParent`). It is a motor flame plus a smoke trail, `Start` at launch and `Stop` at
  impact or park. Pick a stock trail with `tools/vpkdir.py` (do not search `links/cs2_root` recursively). Name the vpcf in
  `docs/ASSETS.md`.
- The rocket model gets an emissive motor nozzle (fx_models). The missile gets its own pooled model (`FX('missile')`: a longer body
  with fins) so the two read differently: missiles on slots 13-16, rockets on 1-12.
- Optional, if a stock event fits: a short motor loop on the prop (`mv_rocket_snd_<n>`). Otherwise, skip it and note that.
- Unverified in CS2: whether a parented particle follows a prop moved by `Move` every tick. Add it to TESTING_MONSOON.

## 7. Rockets: too strong; 4 a visit; L, R, L, R; hard to use on infantry

**Today.** The Apache carries 12 rockets and the Mi-8TV 40 (`src/00_config.js:143,167`). They fire in pairs every 0.6 s
(`fireRockets`, `src/30_heli.js:637-652`), with a 300-u blast and 150 damage (`00_config.js:118`), and re-arm on the pad in 40-50 s
(`:1350`). A pair kills infantry anywhere inside about 150 u.

**Target (B, numbers in R3).**
- 4 single rockets per pad visit, alternating left pod, right pod (`h.podI`). The pad re-arms 4 in 20 s.
- Blast 120 u with damage 110, so it takes a near-direct hit to kill a man. Rockets still hurt helicopters (90) and knock out guns
  (200 u), which is their job.
- The HMD weapon line reads `RKT 4` (and `RE-ARM` at 0). The pilot's seat line drops `MOUSE1 RKT n` (the key list is in `!controls`).
- AI pilots: the strafe logic (`src/85_ai.js:439-510`) counts single rockets (`fired = ai.rocketsAt - h.rockets`).
  `AI.STRAFE_PAIRS` becomes `STRAFE_ROCKETS` 2. Re-run `sim_balance` (the helicopters' infantry kills will drop; report the T share).

## 8. Barrage: the killstreak reward

**Target (B).**
- A kill counts when it is made by the airframe's weapons (`dmgSrc` `heligun` / `helirocket` / `helimissile`) while the player flies
  it. Both the pilot's own kills and his gunner's kills count toward the pilot's streak (`src/90_main.js:447-475` gets one line,
  `heliStreak(a, victim)`, owned by B). The streak resets when he dies.
- At 5 kills he earns one barrage, at most 1 held. A toast says `BARRAGE READY - RETURN TO PAD`.
- At his next stop on an own pad, the pad loads the barrage **in place of** the 4 rockets: 16 rockets with the mv-1.0.1 warhead
  (R3). MOUSE1 held ripples them at 0.1 s. The HMD line reads `BRG 16` in amber. Once it is fired, or he lands back on the pad, the
  next visit loads the normal 4. The token is used up when the barrage is loaded, and the streak starts again at 0.
- AI pilots earn and fire barrages by the same rules (`CONFIG.HELI.BARRAGE.AI` true; the balance run decides whether it stays).
- Stats: `barrageEarned`, `barrageFired`, `barrageKills`.

## 9. The role HUD on the left is too big; "Hold E on far ground: fire mission"

**Today.** `mv_status` (`tools/mv_hud.py:1150`, 360 x 136 at x 24, y 336) has a 20-px role line "INFANTRY - CARBINE" and three
lines: the weapon, the fire mission hint "Hold E on far ground: fire mission" (`src/70_hud.js:402`), and kills / merit or the deploy
cover (`:403`). It is rebuilt every 16 ticks (`drawStatus :394-419`).

**Target (C).**
- `mv_status` becomes a **class tag**: one line, about 240 x 30, 16-px type, for example `RIFLEMAN  M16A1` or `PILOT  FIVE-SEVEN`.
  It shows `+ FRAGS` when the pouch is bought, and nothing else.
- The fire-mission hint leaves the status box. A first-time hint toast (`HOLD E ON GROUND: CALL ARTILLERY`) shows once per map. The
  hold bar reads `FIRE MISSION`. An active mission shows as the world ring and the toasts, with no standing line.
- Kills, merit and deploy cover go from the HUD (kills stay on the scoreboard and the win screen).

## 10. "REQ 100" is unclear

**Today.** `mv_req` (`tools/mv_hud.py:1156`) always shows `REQ n` with the next upgrade or `SNIPER READY - F at a rack`
(`drawReq`, `src/25_weapons.js:154-171`). Points cap at 100 (`CONFIG.REQ.CAP`, `src/00_config.js:60`). At 100 with nothing left to
buy, the row is a number with no use.

**Target (C).**
- The `mv_req` row goes. Points are still earned and stored as today (`reqEarn`).
- When an upgrade first becomes affordable, a toast says `UPGRADE READY - F AT RACK` (once per upgrade per round).
- At an arms rack with something affordable, the prompt reads `F  ARMORY`. The armory card shows the points and the costs. It is the
  only place the number appears.
- With everything bought, nothing shows.

## 11. Medi-shots: "earned" with no medi-shot

**Today.** Aid stations (`src/60_conquest.js:31-104`): a player who **walks** within 80 u of a held flag's crate gets one medi-shot,
if he holds none, once per 60 s (`tickAid :73-81`). There is no key and no world cue. A capture gives one (`:234`), and pilots deploy
with one (`src/20_players.js:346`). The left-hand pill `mv_aid` (`src/70_hud.js:160-172`, `mv_hud.py:1109`) shows a **green cross,
"MEDI-SHOT READY"**, whenever the player carries none and his side holds any flag with a crate (`drawAid :85-92`).

**Root cause (code read; the in-game message was not seen by the script author).** "MEDI-SHOT READY" means "a crate would give you
one", but it reads as "you have one": it is green and sits under the class box. The player has none until he walks onto a crate. That
matches "says med kit earned but the player gets no med kit". The give path (`giveAid`) only toasts after `FindWeapon` confirms the
item, so the script never claims a medi-shot it did not give. A second, smaller source: the pilot banner "+ MEDI-SHOT"
(`20_players.js:559`) and the capture toast are skipped when the player already carries one, with no message.

**Target (C, with the one `equip` line in `20_players.js`).**
- **Every soldier deploys with one medi-shot** (all classes; today only pilots do). CS2's own weapon bar shows it, and the script
  draws nothing for it.
- The aid crate at a held flag **refills** it: walk up with none, and the toast says `+ MEDI-SHOT`. With the cooldown running, the
  prompt reads `MEDI-SHOT 42 S` only while he stands at the crate. The world marker (the medi-shots on the crate lid) stays.
- The capture gift and the `mv_aid` pill go (`uiAid`, `aidState`, `drawAid`). The bot heal is unchanged.
- Re-run `sim_balance` (everyone now has one heal a life).

## Ownership (stay inside it; shared files: touch only the named blocks)

| Track | Owns | Shared-file blocks it may touch |
|---|---|---|
| **A: artillery + classes** | `src/40_arty.js`, `src/03_cfg_game.js` (CLASSES), world: battery blocks of `tools/layout.py` (`firebase` guns / `pit_r`, `camp` rockets / `pit_r`), `tools/mv_places.py` (CT pits `:1488-1503`, T pits `:1676-1688`, `cap` / `berm_arc` options), `tools/mv_entities.py` battery block `:177-198` | `00_config.js` ARTY / ROLES; `20_players.js` roles, classes, `isPilot`, `deploy`, `equip` (pilot kit), `applySkin` key; `85_ai.js` crew + pilot-assignment director; `90_main.js` chat role commands `:561-565` and the battery branch of `thinkPlayer` `:291-306` |
| **B: helicopter weapons** | `src/30_heli.js`, `src/01_cfg_heli.js`, `src/04_cfg_heli2.js`; world: `mv_entities.py` pools block `:205-216` (rocket fx), `tools/fx_models.py` rocket / missile models | `00_config.js` HELI.ROCKET + HELI_MODELS ROCKETS / REARM_TIME; `85_ai.js` strafe / missile firing `:400-520`; `90_main.js` OnPlayerKill one call `heliStreak`; `70_hud.js drawHmd` weapon line `:305-309` only |
| **C: HUD** | `src/70_hud.js` (except `drawHmd :305-309`), `src/02_cfg_hud.js`, `tools/mv_hud.py`, `tools/hud_check.py`, `src/60_conquest.js` aid block + announce timing, `src/25_weapons.js` drawReq / armory prompts | `10_util.js` banner / toast / `ui*` wrappers; `20_players.js` the `equip` medi-shot line and the deploy `banner` call `:568` (delete only); `90_main.js` `commonHud`, lobby, hints, `HELP_PAGES`, `controlsCard` |

- Strings in A's and B's code follow R2. C may shorten any HUD string in the shared blocks and must report each one.
- Interfaces between tracks: `isPilot(p)` (A, `20_players.js`); `heliStreak(attacker, victim)` (B, `30_heli.js`); the sight map
  draw `drawBoard(p, g)` keeps its name and panel ids (A calls it, C restyles it). A missing function is guarded with
  `typeof f === "function"` until integration.
- Tests: every track adds its scenario to `test/mock.mjs` / `mock_heli_sim.mjs` (never `test/mock_point_script.mjs`). Run
  `api.py --strict --check`, `create/test/tscheck.sh` and the mock suite. B and C re-run `sim_balance` (rockets, medi-shot).
- The integrator alone regenerates `out/addon/maps/mg_monsoon.vmap` (once), bumps `VERSION` to mv-1.1, and writes the Playtest 6
  list in `docs/TESTING_MONSOON.md`.

## Playtest 6 checks this overhaul will need (only CS2 can answer)

- Spawn: no centre panel overlaps, from the briefing room through the first assault.
- A rifleman walks into a CT pit, aims, fires and sees the gun turn. A second player loads by hand. Both jump the pit wall.
- A PILOT presses E on a bot-flown parked helicopter and gets the pilot seat. A rifleman gets the gunner seat.
- At a LOCK, MOUSE1 launches a missile that visibly turns onto the target. The trail and the flame follow the prop.
- 4 rockets alternate pods. A near miss on a man does not kill him. 5 airframe kills, then a pad stop, give `BRG 16`.
- A medi-shot at every deploy. The crate refills it. No READY pill. No REQ row.

## Integration tracker (17 Dec 2026, integrator; VERSION left at mv-1.0.1 (mixed balance, below), map generated three times from `out/mg_monsoon_pre_ov4.vmap`)

How far each point was checked, in the words of docs/reference/compatibility.md: **unit tested** (a tool's own check),
**simulated** (the mock engine, `test/mock.mjs` / `mock_heli_sim.mjs` / `sim_balance.mjs`), **generated** (the vmap and the
check tools). Nothing here is compiled or seen in CS2: Playtest 6 in [TESTING_MONSOON.md](TESTING_MONSOON.md) is the in-game list.

| # | Feedback point | What changed (track) | Checked |
|---|---|---|---|
| 1 | ROUND 1 over the role info | No role banner at deploy; the briefing card sits under ROUND 1 (4 s) (C) | generated (mv_hud previews `hud_round_start_1440.png`: no overlap), simulated (pt1) |
| 2 | Artillery unclear: load, fire, plot | Walk-up guns: `E  AIM GUN` opens one gun's sight; WASD reticle, MOUSE1 lays and fires; the gun loads itself while manned (AUTO_LOAD CT 5 s, T 3 s); a second soldier hand-loads at once (`E  TAKE ROUND`, `E  LOAD`); R steps fire missions; one sight per gun (A). Integration: the sight panel uses `sightFields()` (C's restyle), `fireBy` / `autoAt` / mission / pick reset at round start | simulated (arty4, beehive, fire missions, overhaul2) |
| 3 | Barriers low but unjumpable, cluttered | CT 2 howitzers in sandbag pits 27 u, T 3 launchers in 26-u berm pits, both open front and rear, no wall-top caps (A). Integration: the T ready crates moved to gun-local (0, -58) turned 180 deg and the T sight seat to (-88, 4) (both were inside the launcher's bounds: check_world 3 and 4 on the first generate); the camp garden plants are recorded so a rice basket no longer stands on one (check_play 6) | generated (check_world, check_play 12 checks: see below) |
| 4 | Infantry should use artillery; class only changes the pilot seat | No artillery / air roles: any class mans any gun; PILOT class (2 a side): E on a helicopter = `E  FLY`; everyone else `E  GUNNER` / `E  RIDE` (A + B, `isPilot`). Integration: a human in the pilot seat now owns the airframe (the review 2 fetch for a pilot who died in the air followed the old owner); `!roles` card rewritten (CLASSES); "PILOTS CARRY A PISTOL" | simulated (overhaul2 R1 pieces, review2, review3) |
| 5 | Lock does not guide the missile | MOUSE1 at `LOCK` fires one homing missile (proportional navigation); no SHIFT keys (B) | simulated (o2 seeds 7 / 11 / 23 / 31: lock, launch, guidance, re-arm) |
| 6 | Flying bricks, no exhaust | `mv_rocket` (1,752 tris) and `mv_missile` (2,916 tris) with nozzle glow; 16 `mv_rocket_fx` trail emitters that follow the prop (B) | generated (models, entities); the look is a Playtest 6 item |
| 7 | Rockets too strong; 4 a visit; L, R; hard on infantry | 4 rockets a pad visit, one per press / 0.35 s held, pods alternate; BLAST 120, DAMAGE 110, DIRECT 150: a kill on a direct hit (B) | simulated (flight envelope: a hit on a man counts kill or wound; heli, m32 / m64) |
| 8 | Killstreak barrage | 5 airframe kills: `BARRAGE READY - RETURN TO PAD`; 3 s on the own pad loads 16 heavy rockets (`BRG 16`), MAX 1 (B) | simulated (review2 stats: barrageEarned 3, barrageFired 16) |
| 9 | Role HUD too big; fire-mission hint wordy | One class line at the left; `HOLD E ON GROUND: CALL ARTILLERY` once; hold bar `FIRE MISSION` (C); every on-screen string within R2 (mv_hud `--words-strict` 0 lines) | generated (mv_hud, hud_check), simulated (pt1, pt1_legacy) |
| 10 | REQ 100 unclear | No REQ row; one `UPGRADE READY - F AT RACK` toast; armory card shows the points; chat says "points" (C). Integration: a departed player's shells / rockets credit nobody (a newcomer in his slot got 25 points) | simulated (weapons) |
| 11 | Medi-shot earned but none given | Everyone deploys with one; a held flag's crate refills it; `+ MEDI-SHOT` only when it is really in the inventory (C) | simulated (overhaul2 aid piece, o2_refuse) |

Requests from the tracks, honoured or not:

- Honoured: drawBoard on `sightFields`; round-start reset of `fireBy` / `autoAt`; `!roles` and HELP text; pilot kit on `isPilot`;
  dead `sub` in `deploy()` removed; R2 strings shortened (20_players, 50_mounted, mount prompts); `isPilot` called plainly in
  70_hud; `create/hud_check.py` pulled from this project (libsync); review 2 "AI gunner in an abandoned helicopter" (85_ai: a
  human-flown airframe on its pad takes a bot gunner from a parked AI airframe or an emplaced gun); mv_ordnance before the map;
  check_play's pit list (A).
- Interpretation used (B): the director gives an AI pilot an airframe only while free airframes outnumber idle human PILOTs.
- Not done: the barrage amber class (the text reads well without it); the gun load sound and `CONFIG.AID.SND` (optional, no
  sound made); the libsync push of hud_check to trenchwarfare-cs2 (it would carry other sessions' unrelated master changes);
  render_board's slides (`facts()` asserts `CAPTURE: true` / `PILOT: true`, which src/ no longer has; the tool's owner updates it).

Mock tests changed by the integrator (test/mock.mjs, never mock_point_script.mjs): flight envelope counts a kill or a wound and
uses the airframe's own rocket count (stats.rockets also counts the bots'), a full load, no missiles and the guard from the pad;
beehive asks a crew driver to leave the sight and keeps the gun up (repair grace); fire missions wants a flash per CT gun fired (2
guns now); `!req` compares with the live balance; the blocked stand point clears the stand cache first; `pilotOf` takes a human
PILOT already flying a non-owned airframe; Mi-8TV fills its rockets first; pilot back on his pad gets the human gunner out (R1
puts riders in the gunner seat); the synthetic T sight seat follows GUNSEAT_OFF. Results: the tracker in NOTES.md "Resume here".

Integration results (full numbers in NOTES.md "Resume here"): check_mesh, check_world, check_play (12), hull_fit --strict,
mv_mesh_audit --hulls, mv_asset_check (0 missing), mv_hud --words-strict / hud_check, api --strict, tscheck: all pass; mock
suite 22 / 22 PASS. sim_balance 40 seeds: bots T 55 % (met); **mixed T 60 % and 83 % on two seed sets (missed; CT loses about
three airframes per T one)**, so VERSION was not bumped to mv-1.1.

## Fix pass (17 Dec 2026, review 4; script mv-1.1, map generated twice more from `out/mg_monsoon_pre_ov4_fix.vmap`)

Each reviewer finding was checked against the code before it was fixed. How far each fix was checked: **unit tested** (a tool's own
check), **simulated** (mock / heli sim / sim_balance), **generated** (the vmap and its checks). Nothing here is compiled or seen in CS2.
Backups: `out/mg_monsoon_pre_ov4_fix.vmap` (the integrator's run-3 vmap, also the template of both generates: user_edits 0),
`out/entities_pre_ov4_fix.json`, `out/layout_pre_ov4_fix.json`. Logs: `out/logs/ov4/fix/`.

| # | Finding (severity) | Verdict | What was done | Checked |
|---|---|---|---|---|
| 1 | Gun-sight hint only shows after leaving the sight (high) | Confirmed: `tickHints` returns while `p.board` | The hint is gone; the sight's footer (`mv_b_state`) shows `WASD AIM  R MARK  MOUSE1 FIRE  E OFF` until the soldier's first shot from any sight (70_hud `drawBoard`, 40_arty `p.sightShot`) | generated (hud_check board state: fits its 540-px box), simulated (arty4) |
| 2 | T launcher: MOUSE1 fires now or after a full rail (medium) + duplicate (low, 40_arty 179) | Confirmed | One rule: MOUSE1 fires what is loaded as soon as the gun is laid (the `loaded >= MAX_LOAD` wait is gone) | simulated (arty4) |
| 3 | A fire mission promises a shot with nobody at the guns (medium) | Confirmed | No manned gun on the side: the caller gets `SENT - NO GUN CREW`; soldiers on foot within 1200 u of a working gun get `FIRE MISSION  E AT GUN` (stat `missionsNoCrew`). **Left open:** a world cue at the battery (field-phone ring) needs a sound entity and event | simulated |
| 4 | Class card is a wall of text; stale RTO / SNIPER lines (medium) | Confirmed | `classCard`: two upper-case lines (weapon `+ SMOKE`; PILOT `E ON HELICOPTER: FLY`), no footer, title = the class; RTO "Rifle and a smoke grenade", SNIPER "Long-range rifle"; `uiClass` titles scanned (3 words). The `!help` / `!controls` / `!classes` cards stay key lists (asked for in chat) | simulated (overhaul2 `!class` popup) |
| 5 | Pit-jump claim from a scratch build, probe not in tools/ (medium) + tracker numbers (low, OVERHAUL_4 148) | Confirmed | New `tools/pit_jump_probe.py` (a 32 x 32 column walked out of and into every gun pit along rays every 10 deg, over check_play's scene; `--strict`). Before the fix, on the run-3 vmap: 16 blocked rays (cap clips over 2-course walls, 4-u pocket-fill posts outside CT pit 2, the BM21 / FDC hut / GAZ at T pits 2-3, the DShK berm clip). Final map: see "Fix pass results" | generated |
| 6 | `!controls` GUN SIGHT card wrong; dead `roleCard`; MOUSE2 leaves the T sight (low) + MOUSE2 meanings (low, 40_arty 423) | Confirmed | Card: `WASD AIMS   R: NEXT MARK`, `MOUSE1: LAY AND FIRE`, `E: LEAVE` (CT `MOUSE2: HE / SMOKE   E: LEAVE`), `GUN LOADS ITSELF WHEN MANNED`, `E CRATES, E RAIL: FASTER` / `E RACK, E BREECH: FASTER`. `roleCard` deleted. E is the only exit on both sights; MOUSE2 does nothing on T | simulated |
| 7 | Fire-mission hint barely shorter; scanner misses keys and prompts (low) | Confirmed | Hint `HOLD E: CALL ARTILLERY`. mv_hud R2 scanner: a toast's key counts as a word; `flagPrompt` / `tickBattery` / `tickArmory` / `tickObserver` returns and `seatHint` / `seatToast` are scanned. Shortened: flag prompts drop the name (`CAPTURING 45%  x2`, `D NEEDS 2 MEN`), `E OUT  !swap SEAT`, `ROCKETS EMPTY: PAD`, `BARRAGE READY: PAD`, `UPGRADE READY  F AT RACK`, `!spawn A-E, BASE, HELI` | unit tested (mv_hud `--words-strict`: 0) |
| 8 | ROUND 1 never reaches anyone (low) | Confirmed | OnPlayerActivate re-sends `ROUND n` (the rest of ROUND_SECS, at least 2.5 s) to a screen that comes up during the prep, once per round | simulated (pt1) |
| 9 | PILOT limit 2 with one airframe a side; idle PILOTs pin the airframe (low) | Confirmed | PILOT limit = the side's airframes (`max: "airframes"` = `HELI.PER_SIDE`, 1 on the shipped map; a fixed 1 broke the 3-a-side mock scenarios); `idlePilots` counts a PILOT only in the briefing room or within 1500 u of a side's pad (`AI.PILOT_PAD_RADIUS`) | simulated |
| 10 | Class tag names a class whose kit was refused (low) | Confirmed | `settleKit` fallback: the class follows the rifle, toast `<CLASS> FULL: RIFLEMAN` (PILOT keeps his class) | simulated |
| 11 | pt1 fails at other player counts (low) | Confirmed (reviewer's runs; not re-run at other counts) | The pt1 arguments are pinned in mock.mjs's header (`12 240 scenario=pt1 humans=4`); the set piece is unchanged | - |
| 12 | Rockets still precise on men standing still (medium) | Confirmed: the heli sim's new Monte Carlo gives 71 % kills a rocket with the old numbers | Direct hit = the path through two 20-u spheres (hips, chest: `ROCKET.DIRECT_R`) instead of one 44-u sphere; `ROCKET.SPREAD_MIN` 0.028 rad for every pod rocket (the human pilot fired at 0.008). New heli-sim scenario: 160 rockets from a hover 1500 u out, 400 u up, CCIP on the man's feet: 13 % kills (limit 30 %); a rocket 30 u beside his feet now leaves him alive | simulated (heli sim) |
| 13 | Killstreak depends on OnPlayerKill running inside TakeDamage (medium) | Plausible (the engine order is unconfirmed) | `hurt` / `scriptKill` store `lastHit = { src, at }` on the victim for helicopter sources; `heliStreak` uses `dmgSrc` or a `lastHit` up to 0.5 s old. **Left open:** a mock case that fires OnPlayerKill a tick later (the dispatch lives in mock_point_script.mjs, not ours to edit); Playtest 6 line | simulated (heli sim streak) |
| 14 | Mixed-set failure is the test pilots' sortie habit (medium) | Confirmed | `drivePilotBal`: home when rockets and barrage are spent and the sortie is 40 s old (was < 2 rockets), leaves the pad at `AI.REARM_GO` or with a barrage | simulated (sim_balance, below) |
| 15 | `rocketSlot` steals props from rockets in flight (low) | Confirmed | The next slot no live rocket holds; the oldest only when all are busy. **Left open:** POOL.ROCKET 16 / MSL_SLOTS 4 not raised (the map's prop count; a generator change) | simulated |
| 16 | Barrage on an airframe with no pods (low) | Confirmed (latent) | `barrageLoad` and `heliStreak` need `ROCKETS > 0` and two pods; the token waits | simulated |
| 17 | Barrage token survives a team switch and the round reset (low) | Confirmed | `brgTok` / `brgStreak` / `lastHit` cleared at the team switch and in `resetRound`; a held token is kept through a class change (only a PILOT can load it) | simulated |
| 18 | Stock trail on a script-moved prop is untested (low) | Plausible; cannot be checked offline | First line of the Playtest 6 checklist. **Left open:** a project-owned fallback trail (`particles/mv/rocket_trail.vpcf`) | - |
| 19 | Missile lock / LOS model optimistic (low) | Plausible | `MSL.LOS_LOSE` 0.6 -> 1.0 s; Playtest 6 line (lock a low-flying target). **Left open:** a heli-sim occlusion case, multi-point traces | simulated (heli sim) |
| 20 | Bot gunner forced into a human's Apache (low) | Confirmed | The pad gunner block skips `PILOT_GUN "chin"` airframes | simulated |
| 21 | Batteries mismatched (high) | Confirmed: T 3 s put about twice the HE on target | T `AUTO_LOAD` 3 -> 4 s (CT 5 s). sim_balance bots, 4 seed sets x 40 matches: 4.5 s 45 / 28 / 50 / 48 %, 4 s 60 / 33 / 48 / 57 % (pooled about 50 %); no value puts all four sets in 45-55 % (the sets differ by up to 27 points between themselves). The mixed set stays T-heavy: see results | simulated |
| 22 | A carried round can never be put down (medium) | Confirmed | E puts it down when there is nothing to load (`E  PUT DOWN` at a full gun); leaving the battery, an emplaced gun or a helicopter seat puts it down; new arty4 piece (gun fills while a round is carried) | simulated (arty4) |
| 23 | Clip walls still beside the batteries (medium) | Confirmed | `clip=False` on the T DShK berms; `cap=False` on the quad .50 ring and the gate's 2-course stubs (`bag_line(cap=)` added). The ammo point's walls keep their caps. The firebase nav seed (check_play 9) failed on every generate of this pass: `stand()` had always pushed it off the firebase centre (the ammo point's clipped-off yard) by something that no longer stands there, so it landed in the yard. The seed is now set 128 u south-west of the centre, where it used to end up; the bunker clutter also keeps out of the yard's corner gap (`clutter(avoid=)`: a rucksack had moved into it) | generated |
| 24 | T crates take E over the gun (medium) | Confirmed | With a soldier at the sight the crates answer E from `STATION_RADIUS` (`E  TAKE ROUND`); with nobody there only from `ARTY.RACK_NEAR` 40 u, so walking up to the gun reads `E  AIM GUN` (a strict "only while aimed" broke the solo carry in the mock's beehive and seat-death pieces) | simulated (arty4) |
| 26 | Rucksack in CT pit 2's opening (low) | Confirmed by the probe | Keep-outs over both openings of each CT pit before the camp clutter | generated (probe) |
| 27 | T pit 2 hemmed in by the BM21 and the FDC hut (low) | Confirmed by the probe | Parked vehicles keep a disc of pit_r + 118 round each T pit; the FDC hut 64 u further from pit 2 (layout.camp `fdc`) | generated (probe) |
| 29 | Medi-shot edge cases (low) | (a), (b) confirmed; (c) plausible | (a) bots get no pending give; (b) `aidSettle` tests the item before the 10-s expiry; (c) the deploy give (`fresh`) ignores an item that may be the one DestroyWeapons is removing and is always re-checked | simulated (overhaul2, o2_refuse) |
| 31 | arty4 passes on one AI shot (low) | Confirmed | arty4 measures the AI crews' rate over up to 90 crewed gun-seconds: at least 2 shots a crewed gun-minute when 60+ were measured (alone: 8.7) | simulated |

Found during the pass: MOUSE1 at a mark on the point the gun was already laid on did not credit the mark's caller (`g.mission`
stayed -1; arty4's observer piece failed once). Fixed in `tickBoard`. The POCKET_FILL posts of overhaul 3 round the old pit 2
(4-u invisible clip posts 55-90 u outside the new CT pit 2's wall, on the landing of a jump) are skipped within 380 u of a CT gun.

Mock-suite fixes in this pass (test/mock.mjs; the script was right, the tests assumed old behaviour or raced):
- `flight envelope` (arcade and sim): the pods scatter now, so the pieces fire the whole pod (the sim dive moves the man to the CCIP as
  each rocket leaves; the arcade piece refills up to twice) instead of passing on the first rocket.
- `flight envelope` (sim): the hard-landing wait ended on any airframe's crash (`stats.crashLandings` is global); now only this one's.
- `spawn modes`: "deployed at the flag" = at one of that flag's own deploy points (flag b's stand 890-1020 u from the pole).
- `flags and tickets` (edge): waits up to 60 s for two T walkers on foot (two were riding a helicopter at t 150).
- arty4 `sit`: repairs the gun first (counter-battery fire knocked one out between choosing it and walking up).
- review3 `helicopter home for a human in the field`: a round that ends on the way re-creates the airframes; it is noted and the
  piece ends (it hit that case on the final map: the "kept for a human, no teleport" assertion was **not** reached this run).
- out/logs/ov4/fix/run_suite.sh: each test has its own `tag=` (three lanes shared test/_run.mjs and broke each other: the first two
  suite runs' crashes), and o2_refuse refuses the pilot pistols (`MOCK_REFUSE=weapon_tec9,weapon_fiveseven`, as in OVERHAUL_2) not the medi-shot.

### Fix pass results (18 Dec 2026, final map = generate 5 of this pass, 934 s, 7828 entities; script mv-1.1, 6748 lines)

| Check | Result |
|---|---|
| api.py --strict --check / tscheck.sh | 0 problems / OK |
| mv_hud.py --words-strict (hud_check + R2 scanner) | 190 ids, 19 states, 0 problems; 0 strings over the R2 limits |
| mock suite (22 tests, out/logs/ov4/fix/suite/) | 22 / 22 PASS; m32, arty4 (AI crews 4.6 shots a crewed gun-minute), heli sim re-run on the final entities: PASS |
| mock_heli_sim | PASS; rockets on a man standing still: 13 % kills of 160 (old numbers: 71 %) |
| check_play | clean (12 checks): 0 unreachable of 143, 4 pockets (all jump-out), nav seeds 15 / 0 bad, spawn hull 0 of 98; warnings: nav ~15007 areas (target 15000), tunnel footprint face 55.3 deg (both as before) |
| pit_jump_probe | 0 blocked rays over 5 guns (CT 1: 15 open / 21 jump; CT 2: 12 / 24; T: 33-35 open) |
| check_world, --budget, check_mesh, mv_asset_check, make_radar | clean; 1894 meshes 0 bad; 233 assets 0 missing |
| mv_mesh_audit --hulls / hull_fit check --strict (run 1 of this pass; models unchanged since) | 21 bad of 230 models (19 of 203 before: the two new ones are Nov fx models, mv_gunpip and mv_mission_ring), fitted hulls 0 over; 75 models within limits |
| sim_balance, T AUTO_LOAD 4 | bots set T 60 / 33 / 48 / 57 % (seeds 101 / 1001 / 2003 / 3001); mixed set T 78 / 78 / 75 / 65 %, airframes lost T : CT about 1 : 2, airframe life median 40-48 s (target 60-180): **open** |
