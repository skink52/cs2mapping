# mg_trenchwarfare sounds

AI-generated (Claude) for skink52. Remaster step 8 (12 Nov 2026). Status: **simulated** (a numeric listen-check of the files; nothing
compiled or heard in CS2 yet). Overview of the presentation work: [PRESENTATION.md](PRESENTATION.md).

## 24 Dec 2026: what changed after the playtest (computed and simulated, not heard in CS2)

- **Everything with a random pitch played an octave up.** CS2 adds `pitch_random_min/max` to `pitch`; we wrote factors (0.95 .. 1.05), so the pitch was about 2:
  whistles, aircraft guns, bursts, flares, the gas alarm and the soundscape's one-shots were twice as high and half as long as made. `ev3d` / `ev_rand` write
  differences now (`spread()`). The distant front was judged good as heard, so it keeps the doubled pitch on purpose (`HEARD`); launch and burst sit in between (`BURST`).
- **The ticking in flight** may have been the engine (not proven): its 4 s loop had one faint click 2.75 s in (in the recording it was cut from) and nothing above
  2 kHz to hide it. If it still ticks in CS2, stop `tw_ambience` once: then it is the distant rifles. `clicks()` now fails a loop with such an instant (the old one stands at 30, the new ones at 1.7; limit 5).
- **Aircraft** (`tools/snd_air.py`): the Dr.I's nine-cylinder rotary and the SPAD's V8, each as a cockpit loop, a loop for the ground and an idle loop (the Dr.I's
  blip switch); six steps of revs by throttle and speed, four of wind (60_air `planeSound`, `CONFIG.AIR.ENGINE`). The four emitters of an aircraft are engine
  near `eng`, gun `gun`, engine far `gun2`, wind `gun3` (names from when they were three guns). Loops die by themselves after 20 s and are renewed every 14.
- **Aircraft guns** are CS2's own Negev (Dr.I) and M249 (SPAD) by reference: one event a round of the script (10.7 a second) that brings the second gun's round
  47 / 36 ms later; `instance_limit 1`, so each round cuts the last one's tail. Near and far layers by distance.
- **What comes down**: `tw.shell_incoming` (barrage, 2.25 s, tearing air) and `tw.mortar_whistle` (mortar bomb, 1.35 s, a soft flutter; the old name). Emitters
  `tw_whistle_snd_1..6` bombs, `7..12` heavy shells, taken in turn (`CONFIG.INCOMING`).
- **Rain** is not heard below ground: the beds hang 15000 u up, so their distance curve is a curve of height (12 beds instead of 18); the tin emitters 600 u up.
- The table below is from before; where it differs, this list is right.

## Build

```
python tools/sounds.py out/addon "C:/source1/links/content_addons/mg_trenchwarfare/soundevents/soundevents_addon.vsndevts"   # 12 s
```
**17 Nov 2026 (short front revision): recorded layers.** The user found the plane sounds cartoony and the mortars weightless. The
mortar launch and impact, the plane engine, guns, dive and the far passes now layer real recordings from the stock game's own files
(read at build time from CS:GO's `csgo/pak01` VPK on this PC, never committed: `stock()` in `tools/sounds.py`) under the synthesised
parts; without the VPK each falls back to its synthesised recipe. Sources: engine loop `ambient/nuke/airplane_02` (3-8 s, an even
harmonic comb with no Doppler bend; level flattened, 4 s equal-power cross-fade loop, low end raised, the synthesised rotary as a
quiet hum); passes `ambient/playonce/overhead/bank_airplane_01`, `ambient/dust2/airplane_02`; dive `ambient/playonce/overhead/plane3`
wound up a fifth; guns `weapons/m249|negev/*-1-distant` slowed 15 %; launch `ambient/machines/thumper_dust` + an HE detonation an
octave down; impacts `weapons/hegrenade/hegrenade_detonate_0N` + `weapons/c4/c4_explode1` (low-passed punch) + close thunder
(low-passed roll) + `weapons/debris1|2` + a 36 Hz pressure thump. Impact target relaxed to >= 2.5 % energy at 400-8000 Hz (the
recorded detonations are 74-98 % under 200 Hz themselves). Before / after pictures: `out/short_front/step2/compare.png`.
Nothing heard in CS2 yet.

The rest is synthesised (numpy / scipy, 44.1 kHz 16-bit, no samples), with monsoon's method (`projects/monsoon-cs2/tools/sounds.py`):
loops are built from noise that is periodic over the file and whole numbers of cycles (events placed with wrap-around, reverb by
circular convolution), so they need no crossfade; loops carry `smpl` + `cue` markers. The template (the live addon file) is only read;
the result goes to `out/addon/soundevents/soundevents_addon.vsndevts`: our events in the block `// ---- mg_trenchwarfare sound events
(generated) ----` (written by `tools/sndevents.py`, libsync copy of `create/sndevents.py`), replacing the tw1-tw35 block that had its own
markers. Nothing else in the file changes (the template's `ambient_example.*` and `amb.*` base events stay).

## The check (`out/sounds_report.json`; exit 1 on any failure)

Every wav is read back from disk: peak (all -0.72 dBFS: no clipping), RMS, crest, DC (< 0.01), spectral centroid and band shares
against what the sound should be (the impacts must keep 40 % of their energy under 200 Hz and still be audible 2 s in, the whistles
must swell to the end, the barrage bed must sit under 250 Hz, the field whistles in 2-8 kHz...), a start / end step for one-shots (no
click on retrigger), and for loops the wrap step and slope kink against the file's own 99.9th-percentile sample step plus the level on
both sides of the seam. 12 Nov 2026: **clean**, 31 files (all shipped since the wiring below; re-run the same day, the 28 older wavs
came out byte-identical).

| Loop | Length | Seam step / kink (x the file's p99.9 step; < 1 / < 1.5 passes) | Level across the seam |
|---|---|---|---|
| `amb_wind` | 16 s stereo | 0.35 / 0.21 | +0.05 dB |
| `amb_barrage` | 20 s stereo | 0.24 / 0.20 | +0.84 dB |
| `rain_tin` | 12 s stereo | 0.15 / 0.17 | 0.00 dB |

## Events (all wired: the map or the script already plays them)

| Event | Played by | Files (`sounds/tw/`) | What |
|---|---|---|---|
| `tw.mortar_launch` | `tw_launch_snd_<tg>_K` (script, on firing) | `mortar_launch_1..2` | cartridge cough, tube ring, the bomb tearing away; 3D to 4500 u |
| `tw.mortar_whistle`, `tw.shell_incoming` | `tw_whistle_snd_1..12` (script, 1.35 s before a mortar burst, 2.25 s before a heavy shell; 300 u over it; `CONFIG.INCOMING`) | `bomb_in_1..4`, `shell_in_1..4` | the flutter of a mortar bomb, the rush of a heavy shell, loudest at the burst; no whistle (24 Dec 2026) |
| `tw.mortar_impact` | `tw_boom_snd_1..12` (impacts, cosmetic no man's land bursts, unlock blasts) | `mortar_impact_1..3` | HE in wet ground: crack, boom, clods and mud, rolling tail; 3D to 9000 u |
| `tw.plane_engine*` | `tw_plane_eng_<tg>_N` near, `tw_plane_gun2_<tg>_N` far, `tw_plane_gun3_<tg>_N` wind (follow the aircraft; stop on the flight's end or by themselves after 20 s) | `engine_t`, `engine_ct` (+ `_far`, `_idle`), `plane_wind` (loops) | rotary engine by side and throttle, wind by speed (24 Dec 2026) |
| `tw.plane_gun`, `tw.plane_gun_ct` | `tw_plane_gun_<tg>_N` (every round) | stock Negev / M249 shots (game pak01) | about 21 reports a second (24 Dec 2026) |
| `tw.whistle_attack` | `tw_whistle_attack` (script, `CONFIG.LOBBY_RESPAWN` after each round start: as the briefing room empties) | `whistle_attack` | the company officer's whistle close by, over the top; flat (heard everywhere: csgo_mega, flat distance curve, unfiltered stereo), volume 0.6 |
| `tw.flare_pop` | `tw_flare_pop_1..4` (script, 77_flares flareLaunch: moved to the trench, started at launch; 10 Dec 2026) | `flare_pop` | a Very pistol: a dull cartridge thump and crack, the star fizzing away upward and losing its top end as it climbs; 3D to 3500 u |
| `tw.flare_burn` | `tw_flare_burn_1..4` (sourceEntityName `tw_flare_N`: follows the star; started at ignition, stopped when it burns out) | `flare_burn` | 11.6 s: the ignition puff, a magnesium fizz with crackles and a slow flutter, guttering out over the last 2 s; 3D to 2000 u (the star is 560-780 u up) |
| `tw.gas_alarm` | `tw_gas_snd_1..4` (79_gas: moved to a gas shell's burst and started) | `gas_alarm` | 5.6 s: a wooden hand rattle cranked hard over a brass shell case struck three times as a gong; full to 600 u, half at 1400, silent at 2500 |
| `tw.mine_fuse` | `tw_mine_fuse_<tg>` (script, 81_mine: while the charge burns; needs the map entity) | `mine_fuse` | exactly 10 s (`CONFIG.MINE.CHARGE.FUSE`, checked): a hiss that spits faster and higher up to the blast; full to 220 u, silent at 900 |
| `tw.mine_blast` | `tw_mine_snd_<tg>` | `mine_blast` | 7 s: the detonation in a small room, its roll through the drives, then earth, a prop that cracks, sets that groan; full to 900 u, silent at 3200 |
| `tw.mine_ring` | `tw_mine_ring_<tg>` (120 u under the floor) | `mine_ring` | 6.5 s: ringing, dulled ears; full to 400 u from the emitter, silent at 500, so not on the ground above |
| `tw.mine_out_ct`, `tw.mine_out_t` | `tw_mine_shout_<tg>_ct`, `_t` | stock: `vo/agents/sas/ct_bombexploding01..10`, `vo/agents/gsg9/ct_bombexploding01..07` | shouts to get out. Chosen by file name, **not listened to**: a line that names the bomb site or C4 must come out of the list |
| `tw.plane_dive` | `tw_plane_dive_1..4` (script pool, 60_air: lent to a diving aircraft) | `plane_dive` | 3 s: engine winding up, rigging wires howling, wind rush; 3D to 5000 u, volume 0.9 |
| `tw.amb.rain_tin` | `tw_rain_tin_<tg>_1..3` (map: the rain relay `tw_rain` OnUser1 / OnUser2) | `rain_tin` (stereo loop) | rain on the shelters' elephant iron; 3D to 600 u, volume 0.55, mixgroup Amb_Common |
| `tw.ambient_blast` | nothing in the current map (kept for older wiring) | the impact files | |
| `tw.amb.front` | the map's `env_soundscape` | soundscape parent | children below |
| `tw.amb.wind` | soundscape | `amb_wind` (stereo loop) | broad wind, slow gusts, barbed wire singing in the gusts |
| `tw.amb.barrage` | soundscape (**new child**) | `amb_barrage` (stereo loop) | drumfire beyond the horizon: low rumble, thuds rolling into each other |
| `tw.amb.guns` | soundscape | `amb_guns_1..4` | heavy guns a few km back, 1-4 reports with valley echoes (was stock thunder) |
| `tw.amb.shells` | soundscape | `amb_shell_1..3` | shells bursting down the line, one heard coming in (was stock HE) |
| `tw.amb.mg` | soundscape | `amb_mg_1..3` | a Maxim / Vickers far off, 8 rounds a second (was stock m249 / negev) |
| `tw.amb.whistles` | soundscape (**new child**) | `amb_whistle_1..3` | officers' pea whistles somewhere along the line (another company going over), rare |
| `tw.amb.crows`, `tw.amb.rifles`, `tw.amb.whiz` | soundscape | stock (game pak01) | unchanged |

New children only needed the soundscape parent the map already plays, so they need no map or script change.

## The three wired on 12 Nov 2026 (were pending)

Made in step 8 and held back (`out/step8/pending_sounds/`, the same bytes, kept for reference) until something played them. Now:
`tools/sounds.py` ships them (`ship=False` is gone for the three) and writes their events; `tools/patch_sounds.py` adds the emitters to
the map; the script starts two of them. Nothing is deployed: the wavs and the events file are staged in `out/addon` and listed in
`out/step8/deploy_files.txt`; the emitters are in `out/mg_trenchwarfare_sounds.vmap` (chain world_1 -> models -> terrain -> **sounds**
-> nav: run `patch_nav.py --in out/mg_trenchwarfare_sounds.vmap` next). On the deployed map the script finds no emitter and fires
nothing (the mock checks that with `sounds=0`).

| Sound | Wiring | Why this way |
|---|---|---|
| `whistle_attack` (2.6 s with its room tail) | one flat `point_soundevent` `tw_whistle_attack` beside `tw_ambience` in the briefing room; `75_front.js` `tickWhistle` starts it `CONFIG.LOBBY_RESPAWN` (1.5 s) after `OnRoundStart`, the moment everyone moves up from the briefing room | one entity; the script already owns the round clock. A `logic_eventlistener` in the map would need the event name and still one emitter. A tick check, not a delayed input from `OnRoundStart`, so it lands after the map's entities are re-created |
| `plane_dive` (3 s) | a pool `tw_plane_dive_1..4` (`CONFIG.AIR.DIVE.EMITTERS`); `60_air.js` `diveSound`: nose 25 deg below the horizon (`DIVE.PITCH`) at 900 u/s or more (`DIVE.SPEED`) takes a free emitter, `SetSourceEntity` to the aircraft then `StartSound` (0.05 s later, as the engine's emitter), busy for `DIVE.LEN` 3 s; re-armed once the nose is above -10 deg (`DIVE.REARM`) and 6 s (`DIVE.GAP`) have passed; `diveStop` on `endFlight` stops a dive still sounding (else it would follow the aircraft to its park) | cs_script has no call that plays a sound (`api.py sound`: none; `Entities.Spawn` is experimental and an event no map entity names may not be precached), so emitters must be in the map. 4 shared instead of 10 per-aircraft: a busy emitter is never taken over; all 4 busy = that dive is silent (`stats.divesSilent`; the mock's 32-player runs: 2 of 105, 64 players: 0 of 70) |
| `rain_tin` (12 s stereo loop) | `tw_rain_tin_<tg>_1..3` 88 u over each of the 6 dressing-station shelters (`models/tw/shelter`, the elephant iron, all inside the rain tiles); the rain relay `tw_rain` gets `OnUser1` -> `StartSound` and `OnUser2` -> `StopSound` for each | map-only: the rain is a map switch (`ent_fire tw_rain FireUser1 / FireUser2`, step 7), so the tin rings exactly while it rains and the script needs nothing. A round restart re-creates both off |

Checks (simulated): `patch_guard --strict` PASS (11 added, the relay's `conns`, the prefix entity counts); `check_contract.py --vmap
out/mg_trenchwarfare_sounds.vmap --stage out/addon` 86 / 86 (the emitters, their events staged, the relay wiring); the mock's coverage
row "sounds: attack whistle / plane dives" (fails on 0; the counts at the emitters must equal the script's own).

## Only CS2 can confirm

- That the flat `tw.whistle_attack` (a csgo_mega with a flat distance curve on a point_soundevent) is heard at full level everywhere,
  and that `tw.amb.rain_tin`, a stereo file on a 3D event, is placed at its emitter (if CS2 plays it unspatialised, the 600 u
  distance curve still limits it to the shelter). Whether a player who joins while it rains hears the loop (it starts on the relay).

- Levels against stock weapons (all files peak at -0.72 dBFS; event volumes 0.32-1.0) and whether the soundscape is too busy.
- That the 2 s loops loop seamlessly in the engine (markers are written as monsoon's, which compiled; neither has been heard in game).
- `pitch_random_*` on the gun and impacts, and that `tw.plane_engine` stops cleanly on StopSound.
