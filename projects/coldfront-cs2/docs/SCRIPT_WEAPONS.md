# mg_coldfront script: launchers, missiles, mines, repair, AA guns

Simulated only (22 Dec 2026): nothing here has been seen in CS2. File names are the ones of `SCRIPT_PLAN.md` section 2 (the build's stubs know them), not 34 / 35 / 36.

| File | Holds |
|---|---|
| `07_cfg_weapons.js` | `PROJ BLAST LAUNCHER ENGINEER MISSILE MINE REPAIR AA`. What a hit does to a tank stays in `CONFIG.TANK.DMG` (05) |
| `42_blast.js` | `blast(o)`: men (one line of sight each, 12 a tick, the rest wait), vehicles, mines. Also `boxDist`, `manDist`, `blastFace` |
| `43_proj.js` | the one projectile loop. `pjPlate`: a roof hit counts as "top" only at 45 deg or steeper, else the plate the gunner saw |
| `45_launcher.js` | racks, carrying, trigger, pick-ups, the rifle put away and given back, bots, `PJ.kind.rocket` |
| `46_missile.js` | `msLock`, `msSteer`, flares, `msThreat() -> 0 / 1 locking / 2 in flight`, `PJ.kind.missile` |
| `47_engineer.js` | SUPPORT's rockets and mines, repair by hand |
| `50_mounted.js` | the two AA guns |
| `test/test_weapons.mjs` | 15 scenarios and `time` |

## How it plays

- **Rack**: E takes a tube in place of the main gun. One round, then the rifle is back after 0.9 s with the rounds it had. G drops the tube: anybody can take it for 20 s; beside its rack it goes back on it.
- **SUPPORT**: 2 rockets and 2 mines a life. E at his own crate or at a rocket rack takes the rockets (5 s between two). G puts them away. Near either, one of each comes back every 25 s.
- **Mine**: look at the ground, hold E 1.5 s. Enemy tanks only: 400 damage and stopped. Any bullet or blast on it sets it off. It outlives its owner by 30 s.
- **Repair**: hold E at the rear half. A damaged tank's prompt there is REPAIR (a short E still gets in), at the bow TANK. Neutral workshops repair both sides.
- **Missile**: 1.5 s in the 8 deg cone with a clear line, then it fires. The stock gun stays empty until then. Fired early = kept. Six **hits** a sortie are the limit; those the flares drew off do not count.
- **AA gun**: 10 to 85 deg. Every 3rd round is traced: a roof in the way takes it and the next two.
- **Bots** never hold a tube. The script fires for one that has had a crewed tank in view for 0.9 s: a side at most one rocket every 18 s (aimed to 2.6 deg), one missile every 20 s or so.

## Who owns the rifle (the rule behind the exploit tests)

`p.held.stored` holds class, clip and reserve. Exactly one place gives it back: `laGiveBack`. It never gives a gun to a man who has a main gun, sits, is dead or holds a tube.
A seat gets it at once (the seat puts it away with the rest). Death, team change, disconnect, deploy and round clear it. `OnWeaponDrop` destroys a dropped stock tube and cancels a gun still owed.

## Switches for the CS2 lab (all have working code)

`CONFIG.LAB.LAUNCHER.TRIGGER` both / gunfire / poll, `HANDS` weapon / fixed, `SLOT` store / add; `CONFIG.LAUNCHER.BACKBLAST.ON` (off for the first playtest).

## Measured (`node --jitless`, busy PC)

| | Result |
|---|---|
| `test_weapons.mjs` | 224 checks green (+ 4 in `time`) |
| Hit table | 192 level shots from every side, 4 hull angles, both tubes: right plate, right damage. To kill: 5 front, 3 side, 2 rear |
| Missiles | 72 of 72 hit without flares, 0 hit after a release; same against the real `40_gunship.js` |
| Fuzz | 3 x 350 random actions: never two guns, never none, no tube out of nothing |
| 64 men, everything firing | +0.2 to 0.28 ms median, +24 calls, 11 traces worst tick (plan: 0.34 ms, 32 calls) |
| Whole script, `bench.mjs` secs=40 | 0.74 ms median, 206 / 309 calls: inside every gate (tank part still a stub then) |
