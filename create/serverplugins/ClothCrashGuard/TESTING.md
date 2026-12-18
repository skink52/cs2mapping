# Cloth crash: test setups, parameters and results (18 Dec 2026)

Everything needed to repeat the tests or build your own. The runs used slime-mg-gm's harness (`tests/cloth_crash.py` plus the
`slime_models_test` hooks in its SlimeMG plugin); any server can rebuild the same steps with its own test commands: the parameters
below are what matters.

## Rig
- One Windows PC: CS2 dedicated server (CounterStrikeSharp 1.0.379, Metamod) and one real CS2 client, 16 Dec 2026 build
  (ClientVersion 2000955). Map `ar_shoots` (SlimeMG's multigames config; respawn set per mode with `mp_respawn_on_death_t/ct`), `sv_cheats 1`,
  `mp_ignore_round_win_conditions 1`, `mp_roundtime 60`, `mp_warmup_end`, `bot_quota_mode normal`.
- **20 bots**, added only after the human client is in (sign-on with bots running overran the server's CPU budget on this PC).
- The client is the thing that crashes: a crash = the client process ends. A drop with the client still running (an overflow kick,
  a Steam hiccup) is not a crash: the test waits for a rejoin. Client crash dumps: `Steam\dumps\crash_cs2.exe_*.dmp`. The cloth crash
  is exception `c0000005` reading address 0 at `client.dll+0xa98ea7` (16 Dec 2026 build; the offset moves with each CS2 build).
  `80000003` breakpoint dumps in tier0.dll are something else (server asserts, client starts) and are not counted.
- Unattended runs: the test starts CS2 itself (`steam.exe -applaunch 730 -windowed -w 1280 -h 720 -novid`) and joins with
  `steam://connect/127.0.0.1:27015` (the `+connect` launch option alone left it at the menu). This only works when Steam is not
  running elevated (as administrator); the local server's `sv_password` is cleared for the run.
- Models copied loose into both the server's and the client's `game/csgo` (same paths), before the client starts.

## Models
| Set | Models | Cloth bones each |
|---|---|---|
| full | 15 GMod conversions with heavy jiggle: lappland, kurumi_tokisaki_player, sparkle, firefly, himeko, clara, yuri_player, rachel_gardner_player, eden, fnafarflamingspringtrapp, bub_playermodel, gromit_pm, hwwfoxypmv2, asayoru_pm, quietgrayxof_pm | 3 to 192 (159 to 378 bones) |
| one | the same 15 rebuilt with one jiggle bone each (`PM_JIGGLE_MAX=1`, on the main tail/hair chain root) | 1 (sparkle 0) |
| none | the same 15 rebuilt without jiggle (`PM_JIGGLE=0`) | 0 |
| xmas | a jailbreak server's Christmas shop models: snowman2 (Jack Frost), natalie (Santa Girl), grinch_red (Grinch) | 1, 7, 2 |
Stock agents (tm_phoenix, ctm_sas, ...): 86 to 94 bones, no cloth bones. **Substitute models** (the test models aren't distributed) need at least one
cloth bone at a bone index above 94 (the test set had 159 to 378 bones); a cloth bone inside the death model's skeleton may not crash.
Always run the unguarded control first: if it doesn't crash within about 3 cycles, the models or the rig are wrong, not the fix. Count cloth bones with cs2mapping
`create/playermodels/clothcheck.py`.

## Test modes (one cycle each)
Times are seconds. "Change" = `SetModel` on the bot's pawn through a plugin (`slime_models_test force|wear|pend`).

**mix** (the natural case): bots fight with respawn on (`mp_respawn_on_death_t/ct 1`). Each cycle: every bot's model changed at
once to a random model from the set, 25% to stock; with `--kill` all bots are killed 1.5 s later (`bot_kill`); `mp_restartgame 1`
every 3rd cycle; wait 8 (cycle length ~11).

**deadswap** (the targeted repro): respawn off (`mp_respawn_on_death_t/ct 0`). Each cycle: every bot to its stock agent (alive);
wait 1.5; `bot_kill`; wait 1.0; every bot's **dead** pawn changed to a random model from the set; wait 4; `mp_restartgame 1`; wait 3
(cycle ~14). `--reverse`: die in a random set model, the dead pawn changed to stock. Note: the bots keep shooting each other during
the alive window, so some are already dead when the "alive" change is made (the reverse run's crash may come from that).

**respawnswap** (a plugin's normal spawn path): respawn on. Each cycle: every bot to stock (alive) and given a pending model for its
next spawn; wait 1.5; `bot_kill`; the plugin applies the pending model 0.1 s after `player_spawn` (`spawndelay 0` = inside the
`player_spawn` handler, the same tick); wait 5 to 6.

**liveswap** (players that never died): bots added after the human joins, frozen and not shooting (`bot_stop 1`,
`bot_dont_shoot 1`), respawn off, no restarts. Each cycle every bot's living pawn gets a random model from the set (25% stock); wait 5.

**ragswap** (corpses): bots frozen. Each cycle: the last cycle's ragdolls removed; 20 `prop_ragdoll` spawned in a stock agent model
beside the bots (`CreateEntityByName`, `SetModel`, `DispatchSpawn`); 1 s later each `SetModel` to a jiggle model; wait 5.

Guard settings: `clothguard_enable 0|1`; grace 0.1 s; `clothguard_status` read at the end of each run.

## Results
Morning, no guard plugin (Q_ runs and the first runs):
| Run | Set | Mode | Cycles | Result |
|---|---|---|---|---|
| A | full | mix, no kill | 38 | crash at cycle 38 |
| B | none | mix, no kill | 60 | clean (~1,200 changes) |
| Q_cause | full | deadswap | 2 | crash |
| Q_reverse | full | deadswap --reverse | 17 | crash |
| Q_respawn | full | respawnswap (0.1 s) | 40 | clean (~800 changes) |
| Q_guard | full | respawnswap, SlimeMG's own 1.5 s delay | 40 | clean |
| Q_xmas | xmas | deadswap | 2 | crash |
| Q_one | one | deadswap | 2 | crash |
| Q_none | none | deadswap | 30 | clean |

Afternoon, ClothCrashGuard 1.0.0 (G_ runs; counters are cumulative across the session):
| Run | Set | Mode | Guard | Cycles | Result |
|---|---|---|---|---|---|
| G_ctrl | full | deadswap | off | 2 | crash |
| G_cause | full | deadswap | on | 40 | clean |
| G_reverse | full | deadswap --reverse | on | 40 | clean |
| G_xmas | xmas | deadswap | on | 30 | clean |
| G_one | one | deadswap | on | 30 | clean |
| G_tick0 | full | respawnswap, same tick | off | 28 | clean (the run stopped on an RCON error at cycle 28, not a crash) |
| G_tick0g | full | respawnswap, same tick | on | 30 | clean |
| G_mix | full | mix --kill | on | 40 | clean |
Guard counters at the end: held_dead 6,325, held_grace 5,475, applied 4,539, dropped 15.

Evening, ClothCrashGuard 1.0.1 (after an independent code review; G2_ runs; `bot_dont_shoot 1` so bots only die by `bot_kill`):
| Run | Set | Mode | Guard | Cycles | Result |
|---|---|---|---|---|---|
| G2_cause | full | deadswap | on | 25 | clean, not counted (stale client); its log is still valid: CS2's own spawn agent model is held too (server side) |
| G2_revoff | full | deadswap --reverse | off | 25 | clean, **not valid** (stale client, see "Client must start after the copy"); redone as O3_revoff |
| G2_revon | full | deadswap --reverse | on | 25 | clean, not counted (stale client) |
O3_revoff (below) matters: with no natural deaths the reverse sequence (die in a jiggle model, dead pawn to stock, jiggle model on the living
bot after the restart) did **not** crash without the guard. The morning reverse crash most likely came from bots killed by other bots
in the alive window, i.e. a dead-pawn change again. Every crash seen fits the one rule: a model set while the pawn is dead.

Evening, the open questions (guard **off** in all of them). Each block ends with a control run on the same client process: it
crashed with the cloth crash, so that client was showing the jiggle models during the clean runs before it.
| Run | Set | Mode | Cycles | Result |
|---|---|---|---|---|
| L_ctrl | full | deadswap (control, before) | 2 | crash |
| L_live | full | liveswap (never died) | 40 | clean |
| L_livexmas | xmas | liveswap | 20 | clean |
| O2_delay2 | full | respawnswap, applied 2 s after `player_spawn` | 20 | clean |
| O2_delay05 | full | respawnswap, applied 0.5 s after `player_spawn` | 20 | clean |
| O2_ragswap | full | ragswap (prop_ragdoll re-skinned 1 s after spawning) | 30 | clean (600 re-skins) |
| O2_ctrl | full | deadswap (control, same client) | 2 | crash (`client.dll+0xa98ea7`) |
| O3_revoff | full | deadswap --reverse, `bot_dont_shoot 1` | 25 | clean |
| O3_ctrl | full | deadswap (control, same client) | 2 | crash (`client.dll+0xa98ea7`) |
L_live and L_livexmas together: 919 jiggle model changes on living bots that had never died, 0 on dead ones (server log). A server
`80000003` dump (tier0.dll assert) during these runs is not the client crash.

**Client must start after the copy.** A client that was running before the models were copied in (or removed and copied back) may not see them: a
client like that can show the models as missing (no cloth bones) and every run looks clean. A first try of the O_ runs
and G2_revoff reused such a client; they were thrown out and redone as O2_/O3_. Copy the models, then (re)start the client, and end
each block with an unguarded deadswap control on the same client process.

## Repeating them with slime-mg-gm
```
python -I tests/cloth_crash.py <name> <model specs> --mode deadswap|respawnswap|mix [--reverse] [--kill] --cycles N --cycle S \
       [--cmd "clothguard_enable 0|1"] [--cmd "slime_models_test spawndelay 0"] [--stage <csgo-style folder>] [--auto-client] [--keep]
```
Model specs: `<id>=<path .vmdl_c>` for models already in place (with `--stage`). Results: `tests/results/cloth_crash_<name>.json`
(cycles, crash with cycle and dumps, guard counters). The queue scripts used on 18 Dec are summarised above; each run took 5-10
minutes, and an unguarded deadswap run ends in 1-3 cycles.

## Open questions, with a test for each
Answered on 18 Dec 2026 (guard off, all clean, see Results): a model change on a living player who never died (zombie infection,
mid-round swaps); a change 0.5 s or 2 s after a respawn; re-skinning an existing `prop_ragdoll`. Still open:

| Question | Test | If it crashes |
|---|---|---|
| Many clients | 10+ real clients through the deadswap test, guard on | report it: no single-client case is known that crashes guarded |
| A new CS2 or CounterStrikeSharp build | `analysis/findfault.py`, then one unguarded and one guarded deadswap run | see analysis/README.md "After a CS2 update" |
