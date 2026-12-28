# mg_coldfront script: launchers, missiles, mines, repair and torch, AA guns

Simulated only (22 Dec 2026): nothing here has been seen in CS2. File names are the ones of `SCRIPT_PLAN.md` section 2 (the build's stubs know them), not 34 / 35 / 36.

| File | Holds |
|---|---|
| `07_cfg_weapons.js` | `PROJ BLAST LAUNCHER ENGINEER MISSILE MINE REPAIR TORCH AA`. What a hit does to a tank stays in `CONFIG.TANK.DMG` (05) |
| `42_blast.js` | `blast(o)`: men (one line of sight each, 12 a tick, the rest wait), vehicles, mines. Also `boxDist`, `manDist`, `blastFace` |
| `43_proj.js` | the one projectile loop. `pjPlate`: a roof hit counts as "top" only at 45 deg or steeper, else the plate the gunner saw |
| `45_launcher.js` | racks, carrying, trigger, pick-ups, the rifle put away and given back, bots, `PJ.kind.rocket` |
| `46_missile.js` | `msLock`, `msSteer`, flares, `msThreat() -> 0 / 1 locking / 2 in flight`, `PJ.kind.missile` |
| `47_engineer.js` | SUPPORT's rockets, mines and torch, repair by hand |
| `50_mounted.js` | the two AA guns |
| `test/test_weapons.mjs` | 15 scenarios and `time` |
| `test/test_torch.mjs` | 24 scenarios for torch and repair, and `cost` with 64 men |

## How it plays

- **Rack**: E takes a tube in place of the main gun. One round, then the rifle is back after 0.9 s with the rounds it had. G drops the tube: anybody can take it for 20 s; beside its rack it goes back on it.
- **SUPPORT**: 2 rockets and 2 mines a life. E at his own crate or at a rocket rack takes the rockets (5 s between two). G puts them away. Near either, one of each comes back every 25 s.
- **MEDIC**: F puts a health box down (`CONFIG.HEALTHBOX`): 50 health to every man of his side who lacks 10 or more, 30 s between two, 12 in all, 120 s. It is a crate with `kind: "health"`: no ammunition, no tubes. The server knows no MEDIC: its words are frozen, so he is a `support` there (`as` in `CONFIG.CLASSES`): shop uniform, class in the kill line, `resupply` for a man healed.
- **Mine**: look at the ground, hold E 1.5 s. Enemy tanks only: 400 damage and stopped. Any bullet or blast on it sets it off. It outlives its owner by 30 s.
- **Repair**: hold E at the rear half: 5 % a second by hand, 15 % for SUPPORT ("Torch" below). A damaged tank's prompt there is REPAIR (a short E still gets in), at the bow TANK. Neutral workshops repair both sides.
- **Missile**: 1.5 s in the 8 deg cone with a clear line, then it fires. The stock gun stays empty until then. Fired early = kept. Six **hits** a sortie are the limit; those the flares drew off do not count.
- **AA gun**: 10 to 85 deg. Every 3rd round is traced: a roof in the way takes it and the next two.
- **Bots** never hold a tube. The script fires for one that has had a crewed tank in view for 0.9 s: a side at most one rocket every 18 s (aimed to 2.6 deg), one missile every 20 s or so.

## Torch

SUPPORT's blowtorch is the stock class `weapon_taser`. It exists only while they work: E held at the hull puts it into their hands as soon as there is work for it (under fire they keep their own gun), 0.6 s after the last work the weapon they had is back and the torch is gone.
The class decides the speed, not what they hold, so nothing a server does to the weapon changes the repair. **No knife is given, taken, hidden or changed, ever**; `test_torch.mjs` counts every touch.

| | By hand, everyone | Torch, SUPPORT |
|---|---|---|
| Own damaged tank | 5 % a second | 15 % a second |
| In the 10 s after any hit on it | nothing | nothing; a torch that is already up goes out |
| Track stopped by a mine | nothing | free again after 2 s, also under fire |
| Empty enemy tank, outside its base | nothing | SABOTAGE: 8 % a second until it is a wreck |

- Words over the bar: `REPAIR`, `UNDER FIRE`, `TRACK`, `SABOTAGE`, `HOLD FIRE`. The driver reads `REPAIRING`, or `TRACK  WAIT` when the track is being freed, each at most every 10 s. SUPPORT reads `E (HOLD)  TORCH` once, near the first damaged own tank.
- They may take their gun while they work, and the work goes on. For 1.5 s after each shot from it (`TORCH.SHOT`) it stops: no health, no sparks, no flame, `HOLD FIRE`.
- A stopped tank does not crawl away from the torch: it stands for the 2 s, also when its driver holds W.
- SABOTAGE needs the hull in sight. A trace from the eyes is made at the start and every half second; a wall between ends it with `BLOCKED`.
- One man of each side counts at a tank. A torch takes over from a hand, never the other way; a second torch adds nothing. The tank must stand (under 30 u/s).
- Nobody else keeps one: a Zeus that came from anywhere is taken from other classes within a second. One that a server gave a SUPPORT player is used and stays theirs until a seat, a mounted gun or a new life. Dropped with G it is removed from the world.
- It hurts nobody: `OnModifyPlayerDamage` stops all damage of `weapon_taser` on this map and all damage of the type SHOCK, should CS2 not name the weapon. After a real shot it is put away and not loaded again; it is back 1.5 s later if there is work.
- Flame in the hands: one round in the clip = out, none = lit (`TORCH.OUT`, `LIT`). It burns only in the hands, never on the belt. `ROUNDCFG` holds `mp_taser_recharge_time`, `mp_death_drop_taser 0`, `mp_weapons_allow_zeus -1` (no limit; a number would be one a round). If none arrives, the repair goes on without it and the log says so once.
- Sparks and sound sit where they look at the hull: `cf_fx_torch_1..4`, `cf_torch_1..4_snd` (West 1, 2, East 3, 4), plus the crackle `weld`. A map without them: they repair, nothing is seen. Off at `SHED` 4 (slow ticks).
- Enemy damage repaired sends the plugin's `repair` event as before, a quarter of a tank's health each. Each new tank counts for itself; what the own side did to a tank that was given up pays nothing. Sabotage pays only as a destroyed tank, by the rules for one that stood empty.
- A seat, a mounted gun, a tube, death, a new side, leaving, the round's end and a script reload all take the torch away first.
- Bots do not hold E, so they do not repair, with or without this.

Switches, all with working code: `CONFIG.TORCH.ON` false = everyone by hand; `HANDS` false = speed and sparks, no weapon; `LIT` 2 = never an empty weapon (needs our `weapons.vdata`: clip of 2); `FX`, `SOUND`; `SABOTAGE` 0; `TRACK` 999.

## Who owns the rifle (the rule behind the exploit tests)

`p.held.stored` holds class, clip and reserve. Exactly one place gives it back: `laGiveBack`. It never gives a gun to a man who has a main gun, sits, is dead or holds a tube.
A seat gets it at once (the seat puts it away with the rest). Death, team change, disconnect, deploy and round clear it. `OnWeaponDrop` destroys a dropped stock tube and cancels a gun still owed.

## Switches for the CS2 lab (all have working code)

`CONFIG.LAB.LAUNCHER.TRIGGER` both / gunfire / poll, `HANDS` weapon / fixed, `SLOT` store / add; `CONFIG.LAUNCHER.BACKBLAST.ON` (off for the first playtest).

## Measured (`node --jitless`, busy PC)

| | Result |
|---|---|
| `test_weapons.mjs` | 226 checks green (+ 4 in `time`) |
| `test_torch.mjs` | 323 checks green; 64 men with a torch and a hand at each of 4 tanks: +0.13 ms median, +17 calls a tick |
| Hit table | 192 level shots from every side, 4 hull angles, both tubes: right plate, right damage. To kill: 5 front, 3 side, 2 rear |
| Missiles | 72 of 72 hit without flares, 0 hit after a release; same against the real `40_gunship.js` |
| Fuzz | 3 x 350 random actions: never two guns, never none, no tube out of nothing |
| 64 men, everything firing | +0.2 to 0.28 ms median, +24 calls, 11 traces worst tick (plan: 0.34 ms, 32 calls) |
| Whole script, `bench.mjs` secs=40 | 0.74 ms median, 206 / 309 calls: inside every gate (tank part still a stub then) |
