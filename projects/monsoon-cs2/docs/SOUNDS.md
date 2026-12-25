# mg_monsoon sounds (overhaul 2: helicopters and guns)

Status: the set of overhaul 2 is compiled since mv-0.9 (16 Dec 2026); no verdict on it from the game is recorded here. The combat effect layers of 22 Dec (last section) are **simulated**, not heard in game.

Playtest 2 said the helicopter sounds were lacklustre ("doesn't feel like piloting anything") and the helicopter guns were poor.
Overhaul 1 synthesised everything (`tools/sounds.py`); playtest 1 had already found the synthesised emplaced gun tinny. Overhaul 2
layers **real recordings** under the synthesis for the helicopters and every gun, the way trenchwarfare-cs2 fixed its "cartoony"
planes and mortars (its `tools/sounds.py`, 17 Nov 2026).

| File | Job |
|---|---|
| `tools/sounds.py` | builds every wav, writes the `mg_monsoon` block of `soundevents_addon.vsndevts`, runs the numeric listen-check (BUILD.md step 5) |
| `tools/snd_heli.py` | overhaul 2 recipes: rotor / cockpit loops, turbine start / spool / stop, cockpit tones, guns, rockets, missiles; their events |
| `tools/snd_stock.py` | reads the recordings from the stock CS:GO VPK; loop (circular) filters, envelopes, beat-rate meter |
| `tools/snd_check.py` | spectrogram + RMS board of the set (`out/sounds_board.png`) and an RMS seam check per loop |

```
cd tools
python sounds.py ../out/addon "C:/source1/links/content_addons/addon_template/soundevents/soundevents_addon.vsndevts"   # ~45 s (was 8 s)
python snd_check.py            # out/sounds_board.png; --all for every mv sound
```

## Where the recordings come from

`C:/source1/links/csgo/pak01_dir.vpk` (CS:GO's own sound wavs; override with env `MV_STOCK_VPK`). Read at build time; nothing is
copied into git, only the mixed results land in `out/addon/sounds/mv`. Valve content in a Valve-game addon, the trenchwarfare arrangement.
Without the VPK (another PC) every recipe falls back to a synthesised version and `mv.mount_gun` goes back to CS2's own M249 by path;
the build still passes its checks (tested with `MV_STOCK_VPK=C:/nonexistent/pak01`). `out/sounds_report.json` lists under `stock`
the files a build read.

CS2's own pak01 has no helicopter loop (only three flybys) and no missile sounds, which is why the CS:GO wavs are used. Stock CS2
events that could be referenced by name were checked (`out/vpk_index/cs2_index.pkl`): no `heli`, `rotor`, `missile`, `rocket` or
`minigun` sounds.

| Recording | Used for |
|---|---|
| `vehicles/loud_helicopter_lp_01.wav` + `_sweeten_lp_01.wav` (Danger Zone helicopter, 4.14 s loops, 10.8-11.1 Hz blade pass) | UH / Apache rotor body and sub |
| `ambient/playonce/machines/heli_pass_quick1.wav` 3.0-8.6 s (the receding half of a pass, steady 13.8 Hz) | Mi-8 rotor |
| `weapons/50cal_shoot.wav` | M230 (slowed to 0.66), A-12.7 (0.93), the emplaced guns (0.97), the heavy burst tail |
| `weapons/awp/awp_01.wav`, `weapons/ak47/ak47_01.wav` | second layers (punch only) |
| `weapons/m249/m249-1.wav`, `weapons/negev/negev-1.wav` | M60 door gun (0.86), PK door gun (0.92), the light burst tail |
| `survival/missile_close_01.wav`, `_02.wav` | missile motor pulling away, rocket tear |

## Events (CONTRACT names from the overhaul 2 brief)

| Event | Files | Kind, reach | Recipe |
|---|---|---|---|
| `mv.heli_uh_rotor_loop` | `heli_uh_rotor` | loop 4.14 s, 3D, full to 700 u, 0.55 at 2500, 0.25 at 5000, 0.08 at 7500, 0 at 9000 | the two Danger Zone loops (resampled to one length, circularly aligned on their blade envelope) + a synthesised blade **crack** (noise 280-2400 Hz shaped by the loop's own blade envelope, so it lands on the recorded slaps; the bare loop is 78 % below 120 Hz and has no slap at range) + tip tick, blade-wash hiss, tail rotor buzz (57 Hz comb), thin whine. Blade pass measured 11.1 Hz, prominence 16. High-passed at 22 Hz (infrasound is only lost headroom) |
| `mv.heli_mi8_rotor_loop` | `heli_mi8_rotor` | loop 3.99 s (55 blade passes), same curve | the recorded pass, level-flattened, cross-faded 0.12 s at the same blade phase, darkened; beat-locked sub thump and low body (the five-blade weight); a crack on a pulse train phase-locked to the recording's own beat (its beat is soft); TV2-117 whine and howl, tail rotor; high-passed at 22 Hz. 13.8 Hz, prominence 13 |
| `mv.heli_cockpit_loop_us` / `_ru` | `heli_cockpit_us` / `_ru` | loops (same length and blade phase as the exterior), 3D, full to 220 u, 0 at 800 | exterior through the hull (4th-order 420 Hz low-pass, 95 Hz cabin boom), the blade pass felt as low vibration (its 25-70 Hz harmonics), main gearbox tones (1180 / 880 Hz), airframe rattle on each pass, airflow, 400 Hz electrics |
| `mv.heli_turbine_start` | `heli_turbine_start` | one-shot 4.5 s, 3D 6000 | starter winding up, igniter ticks, light-off at 1.1 s, N1 whine climbing to governed speed, exhaust roar, blades accelerating to 10.9 Hz; last 1.2 s fades: start the rotor loop about 3.0 s in |
| `mv.heli_turbine_spool` | `heli_turbine_spool` | one-shot 3.0 s, 3D 6000 | spool **up** under a collective pull (plays over the rotor loop): whine to governed, exhaust swelling, blade pass tightening 9.6 to 10.9 Hz |
| `mv.heli_turbine_stop` (extra) | `heli_turbine_stop` | one-shot 7 s, 3D 6000 | shutdown / engine out: whine falling (1.6 s), blades slowing and swishing to a stop |
| `mv.heli_warn_lowrpm` | `heli_warn_lowrpm` | loop 1.0 s, 3D crew (full to 200 u, 0 at 700) | raw two-tone horn (560 + 840 Hz), 2 pulses a second, through a small speaker band |
| `mv.heli_warn_overtq` | `heli_warn_overtq` | loop 0.5 s, crew | fast high beep 1320 Hz, 4 a second |
| `mv.recon_plane` (24 Dec) | `recon_plane` | loop 4.0 s, 3D, full to 1700 u, 0.55 at 3200, 0.2 at 5500, 0 at 8000 | the recon run's light aircraft: a flat six at 2,340 rpm (117 firings a second) and its two blades (78 passes), exhaust rasp on every firing, a slow beat, air. All synthesised (`sounds.py make_recon`); measured, nobody has listened to it |
| `mv.heli_missile_lock` | `heli_missile_lock` | loop 1.0 s, crew | steady 1760 Hz tone, slight 25 Hz buzz |
| `mv.heli_missile_seek` (extra) | `heli_missile_seek` | loop 1.0 s, crew | seeker growl: 620 Hz buzz chopped at 22 Hz (for `missileState` 'seek') |
| `mv.heli_gun_m230` | `gun_m230_1..3` | **two rounds** 0.10 s apart, 3D 8000 | 50 cal report slowed to 0.76 + AWP at 0.72 (punch), light sub thump, chain-gun action clank, high-pass 70 Hz, a little more above 2.2 kHz (24 Dec), valley reverb + karst echo at 0.32 s |
| `mv.heli_gun_a127` | `gun_a127_1..3` | two rounds 0.11 s apart, 3D 8000 | 50 cal at 0.93 + AK punch, crack, light thump, bolt; high-pass 80 Hz, a little more above 2.2 kHz (24 Dec) |
| `mv.heli_gun_m60_door` | `gun_m60_1..3` | two rounds 0.10 s apart, 3D 6500 | M249 at 0.86 (heavier, slower) + AK punch, crack, light thump |
| `mv.heli_gun_pk_door` | `gun_pk_1..3` | two rounds 0.09 s apart, 3D 6500 | Negev at 0.95 + AK punch, crack; high-pass 100 Hz, a little more above 2.2 kHz (24 Dec) |
| `mv.heli_gun_tail_heavy` / `_light` (extras) | `gun_tail_heavy` / `_light` | one-shot 3 s, 3D 9000 / 7000 | the end of a burst rolling round the valley: play on trigger release |
| `mv.heli_rocket` | `heli_rocket_1..2` | one-shot 1.9 s, 3D 7000 | overhaul 1's igniter bang + rasping whoosh with a recorded missile pass for the tear |
| `mv.heli_missile` | `heli_missile_1..2` | one-shot 3.2 s, 3D 8000 | ejection thunk, ignition 0.12 s later, recorded motor from its peak plus a synthesised whoosh falling from 3.8 kHz, crackle |
| `mv.heli_missile_motor` (extra) | `heli_missile_motor` | loop 1.5 s, 3D 5000 | for the flying missile prop: roar with 41 Hz flutter, crackle, hiss |
| `mv.mount_gun` | `mount_gun_1..4` | **one round** per event, 3D 7500 | 50 cal at 0.97 + M249 punch, crack, thump 165 to 50 Hz, action. Replaces CS2's M249 by path (playtest 1's fix) |
| `mv.heli_rotor`, `mv.heli_gun`, `mv.rocket_launch` | = uh rotor, a127, heli_rocket | as above | overhaul 1 names kept, so the map's existing `mv_heli_eng/gun/gun2/rkt_*` emitters play the new sounds before any rewire |

Extras are additions to the contract; the script may ignore them.

### Wiring (heli / world-geo tracks)

- One gun event = two rounds: keep `CONFIG.HELI.SOUND_EVERY` (or a gun's `sndEvery`) at **2**; the emplaced guns stay at 1.
  Each round inside an event is a different variant, and the event picks one of three files with pitch 0.97-1.03, so a burst never
  repeats one sample. Three emitters per gun, round robin (CS2 cuts a sound off when the same emitter restarts it).
- Suggested `soundName` per emitter `mv_heli_<t|ct>_snd_<role>`: ct (Apache): rotor `mv.heli_uh_rotor_loop`, cockpit
  `mv.heli_cockpit_loop_us`, gun_a/b/c `mv.heli_gun_m230`; t (Mi-8): rotor `mv.heli_mi8_rotor_loop`, cockpit `mv.heli_cockpit_loop_ru`,
  gun_a/b/c `mv.heli_gun_a127`, door_a/b/c `mv.heli_gun_pk_door`; both: start `mv.heli_turbine_start`, spool `mv.heli_turbine_spool`,
  lowrpm `mv.heli_warn_lowrpm`, overtq `mv.heli_warn_overtq`, rkt_a/b `mv.heli_rocket`, msl `mv.heli_missile`, lock `mv.heli_missile_lock`.
  Optional: seek `mv.heli_missile_seek`, stop `mv.heli_turbine_stop`, tail `mv.heli_gun_tail_heavy` (t, ct) / `_light` (door guns).
- The rotor emitter belongs at the rotor hub height (the slap source), the cockpit and tone emitters at the pilot seat.
- No per-player sound in CS2: the crew hears the exterior loop as well as the cockpit loop (the cockpit loop adds the cabin, it
  cannot take the outside away); the tones are 3D with a 700 u reach, so someone standing beside the helicopter hears them too.
- No script control of pitch or volume: rotor RPM is not followed continuously. The states (start, loop, spool on a pull, stop) do it.

## Checks (`out/sounds_report.json`, `sounds.py` exits 1 on any)

On top of overhaul 1's checks (peak, DC, loop seam step and kink, level at the seam, centroid, band shares, length):

- `beat`: the rotor loops' blade pass (envelope spectrum peak 4-30 Hz) must be in range and stand out (at least 4 x the median).
  UH 11.12 Hz / 16.3 x, Mi-8 13.79 Hz / 13.3 x.
- `rounds`: a gun event must have exactly N rounds (a jump of 6 dB or more in 10 ms that lands within 8 dB of the loudest) at the
  gun's interval (within 15 ms), and reach half its peak within 20 ms (punch). All 16 gun events pass: M230 0.006 / 0.106 s, A-12.7
  0.003 / 0.113, M60 0.001 / 0.102, PK 0.001 / 0.097; attack 4.1-5.2 ms. This check caught that the stock reports are 250 ms of
  dense blast: back to back at 0.1 s they smeared into one; each report is now gated (35 ms full, then 82 % falls with 45 ms and
  18 % rings with the gun's tail), and the second layers keep only their punch (their own late bumps read as extra rounds).
- Build of 16 Dec: 74 wavs, 49 events, clean (gen 11 adds four events). Loops: seam steps 0.03-0.85 x the 99.9th percentile sample step.
  `snd_check.py`: no loop pumps at its seam.

## Listening notes (16 Dec, from the numbers and the spectrograms, written before anyone had heard them)

- UH loop: RMS -13 dB, centroid 296 Hz, crest 12.5 dB: the recorded loop's weight with a slap on every pass now in 280-2400 Hz,
  the band that survives distance. If the slap is too much up close, lower `crack * 0.42` in `uh_rotor`.
- Mi-8 loop: darker and denser than the recording (low-passed blend), a beat a quarter faster than the UH. Centroid 485 Hz: the TV2-117
  whine is part of the Mi-8's sound. If it reads thin, raise `body`.
- Cockpits: 98-99 % of the energy under 500 Hz (centroid 110-114 Hz), the blade pass as a low throb; gearbox tones are quiet (0.06).
- Guns: M230 is the deepest (centroid 204 Hz, 72 % below 120 Hz): thud-thud, not crack. A-12.7 and the emplaced guns carry the .50 cal's
  crack. M60 / PK are lighter (centroid 550-590 Hz). The files are 1.4-1.6 s; the valley tail falls to -50 dB by about 1 s.
- Tones sit at RMS -5 to -8 dB in the file; the events play them at 0.45-0.55 so they cut through the cockpit without shouting.
- Start-up: the starter whine alone for 1.1 s, then the light-off, then everything climbs; the blades are audible from about 1.5 s.

## In-game checks

1. Each rotor loop: no click or pump at the wrap, heard close, at 2500 u and across the valley (6000 u+). Blade slap present at range.
2. Inside each cockpit: the cabin loop adds weight without the outside drowning it; warnings and lock audible over it.
3. Guns: a held burst is a run of separate rounds, not a buzz; no machine-gun repetition; the round robin never cuts a round off.
   M230 heavy and deep; A-12.7 and the emplaced guns cracking; door guns lighter.
4. Start-up into the rotor loop: no gap, no double level; spool on a pull; shutdown when the pilot leaves.
5. Missile launch and lock / seek tones; rocket pairs.
6. Without the CS:GO VPK (another PC), the build falls back to synthesis: worth one listen there.

## Silent guns (live test 23 Dec 2026)

The door gun and the bridge M2 were silent. Checked, all sound: the script starts both emitters (mock), the installed map's entity list has them with the
right event names, the installed `soundevents_addon.vsndevts_c` holds both events, every `.vsnd_c` carries the same samples as its wav. The game was
started at 20:55:04 (Steam's process log), the installed event file was written again at 20:57:04 and the map's server was up at 20:57:06: the tools compiled the
events anew while the map loaded, after which every sound of an addon stays silent until the map is loaded once more (`cs2-gotchas.md`, "silent after a Hammer
compile", seen on mg_hellescape). **Most likely cause, not proven: no console log of the test exists.** Since then:

- every emplaced gun's report also starts one of CS2's own events from a second emitter (`CONFIG.GUN_STOCK`, `src/09_cfg_guns.js`), which does not need the addon's file
- compile `soundevents_addon.vsndevts` with the game closed. If the console shows `On-demand recompile of asset soundevents`, the file still has the template examples. Sounds then work until the next map load; start the game again.
- a silent gun: `sv_cheats 1`, then `mv_snd` in the console plays CS2's AK-47 and three of our sounds. Only the AK is heard: the event file is not loaded, restart CS2.
- found 24 Dec: the template's own `ambient_example` events were the cause (loadable once per tools session, every later map load silenced the addon). `tools/sndevents.py` takes them out.

## Muffled helicopter guns (live test 24 Dec 2026)

"Blunted and sounds muted, is audible though". `mv_snd` was heard in full, so the addon's event file loads. Four things found in the files, all of them changed; which of them he heard most is not known, and nothing has been heard in CS2 since:

- **Mix group and filters.** An event of type `csgo_mega` that does not say otherwise gets the defaults of CS2's `soundstacks_csgo_mega.vsndstck`: `mixgroup "Dialog"` (a
  group CS2's `scripts/soundmixers.txt` does not have) and no unfiltered stereo near the ear, so the gunner heard his own gun through the 3D and distance filters. CS2's
  guns set `mixgroup "Weapons"` and play the plain recording beside the listener. `snd_heli.ev_gun` does the same for the four `mv.heli_gun_*` events (plain to 260 u,
  3D from 600 u; volume 1.6 because `Weapons` stands at 0.6 in `Default_Mix`).
- **Place.** The emitters rode on the hull's origin: on the ground under the mast, 143 u (Mi-8) and 101 u (AH-64) from the gunner's eye. They now ride on the gun part (26 u).
- **The second shot.** `GUN_STOCK` played one of CS2's single shots with every second round, from the hull's origin and with CS2's occlusion (0.6) on; the airframe's collision lay
  between (99 u of it in the Mi-8, 71 u in the AH-64). Off for the helicopters, still on for the emplaced guns.
- **The recordings.** 55 % (PK), 72 % (A-12.7) and 85 % (M230) of a round's energy lay under 150 Hz; now 26 to 36 %, as in CS2's own Negev, M249 and AK-47 (19 to 46 %).

All other events written with `ev3d` (`mv.mount_gun`, rockets, artillery, rotors) still have the `Dialog` default.

## Combat effect layers (22 Dec 2026, `src/45_combatfx.js`)

Ours, synthesised in `tools/sounds.py` (`make_cfx_*`). The distance curves decide who hears a layer: the script only places the emitter.

| Event | Heard | What |
|---|---|---|
| `mv.cfx_far` | from 2,000 to 15,000 u | a dull late double thump; `mv.shell_impact` covers the near part |
| `mv.cfx_debris` | to 1,100 u | splinters whirring past, then clods for 1.5 s |
| `mv.cfx_ring` | to 400 u, volume 0.30 | soft 3.1 kHz tone, 2 s, muffled thud. `CFX.RING: false` turns it off |
| `mv.cfx_crack` | to 520 u | a heavy round passing the listener |

Simulated: built without the CS:GO recordings, the numeric check passes. Not heard in game.
