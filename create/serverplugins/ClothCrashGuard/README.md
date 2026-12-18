# ClothCrashGuard: case report and fix for the CS2 cloth-bone client crash

For server operators and the AI assistants that set their servers up. Written 18 Dec 2026 by skink52 (with Claude), from crash dumps,
client.dll analysis and in-game tests on a local CS2 dedicated server. **Read "Status" first.**

## Status

**Tested and working on the 16 Dec 2026 CS2 build (CounterStrikeSharp 1.0.379), on one local server with one real client.**
- The crash is reproducible on demand: a model with cloth (jiggle) bones set on a **dead** player crashed the client within 2 cycles
  in every unguarded run of that test (4 of 4), including models with a single jiggle bone.
- With ClothCrashGuard loaded, every test ran clean: 6 runs, 210 cycles, about 6,300 model changes on dead players held, no crash.
- Models without cloth bones were clean in every test, guard or not.
- The guard also catches CS2's own model changes at spawn (its log shows it holding `agents/models/...` agent models).
- Full parameters and every result: [TESTING.md](TESTING.md). Also tested clean **without** the guard: model changes on
  living players who never died (zombie infection), changes 0.5 s and 2 s after a respawn, and re-skinning existing prop_ragdolls.
  Not tested: other CS2 builds, many clients at once.

**Files:** this README (case report, fix, integration), [TESTING.md](TESTING.md) (test setups, results, open questions with a test
for each), [analysis/](analysis/README.md) (crash dump reader, fault finder for new CS2 builds, what the client code does).

**Use:** load the guard (or build its rule into your own model plugin: "Building it into your own plugin"), and prefer models
without jiggle where you can. Licence: see the end of this file.

## The problem

Other players' games close to the desktop when player models change. In CS2's crash handler it shows as an access violation in
`client.dll` (on the 16 Dec 2026 client: `client.dll+0xa98ea7`, reading address 0). The server keeps running; only clients crash,
often several at once. It correlates with custom player models being worn, and with "bones".

**Who is at risk:** any server that sets player models with **cloth bones**. Every ModelDoc `JiggleBone` compiles to a cloth bone (the
node's own description is "Jiggle bone. Implemented through cloth"), so in practice: any custom player model with jiggle (tails, hair,
skirts, hats, chests). CS2's own agents have none (checked across all 183 stock agent/character models on 18 Dec 2026).

**Check a model:** `python -I clothcheck.py <folder or .vmdl_c>` (skink52/cs2mapping, `create/playermodels/clothcheck.py`, standard
library only) lists each model's cloth bones. Anything with one or more is at risk.

## The cause

When a pawn's model changes, the client sets up the new model's cloth bones and, for each one, asks the pawn's **physics ragdoll**
which ragdoll part that bone belongs to. A pawn has a physics ragdoll while it is dead (its death ragdoll), and that ragdoll's
bone-to-part table was built from **the model the pawn died in**. The client indexes that table with the *new* model's bone numbers
without checking its length and only rejects negative values. When the new model's cloth bones sit past the end of the old table,
it reads garbage, gets no part back, and dereferences NULL.

Static analysis of client.dll (16 Dec 2026 build) and the crash dumps (method, stack and tools: [analysis/README.md](analysis/README.md)):
- The call chain is `CSkeletonInstance::PostDataUpdate` → model-changed branch → cloth setup → bone setup with mask 8 (cloth bones
  only) → per-bone loop. The fault is at `0xa98ea7` (`mov rdx,[rax]; call [rdx+30]`).
- The cloth setup only runs when the model changes on an entity that already exists, never when an entity is created.
- The ragdoll looked up is the pawn's own: a field next to `m_bBuiltRagdoll` / `m_RagdollPose`, class `CPhysicsRagdoll` in
  vphysics2.dll. When it is NULL (pawn alive, no ragdoll) the loop takes the normal path and nothing crashes.
- (Inferred from the dump, not proven: heap memory isn't in a minidump.) In our first dump the loop was at bone 87 of a 372-bone model. Stock agents have 86 to 94 bones, so bone 87 is past the end of a table built from an 86- or 87-bone agent.
  The value read was 0x3F800000 (the float 1.0), not a part index.
- A new model does not rebuild an existing ragdoll, and the client destroys the pawn's ragdoll when it handles the respawn.

The same crash was reported by github.com/madheffer/cs2-cloth-fix (Aug 2026, same instruction). They list spawns, respawns and
Zombie:Reborn infection as triggers; their crashing runs killed and revived players every cycle, so death ragdolls were always
present. Infecting a living player (a model change with no death) was tested here and
does not crash (40 + 20 cycles, guard off): only the dead are at risk. Their fix clears the cloth flags in
the model (motion is lost). Valve has not fixed it: the 16 Dec 2026 client still has the unchecked read, and no CS2 update note from
August to December mentions it.

**So the crash needs three things at once:** a model with cloth bones, set on a pawn **while its death ragdoll exists** (dead, or
not yet respawned on the client), where the new model has cloth bones at indices past the end of the death model's skeleton.
A mixed roster (some players in stock agents, some in custom models) makes the last one likely.

## Evidence: tests on a local server (18 Dec 2026)

Rig: CS2 dedicated server + one real client on the same PC, ar_shoots, 20 bots, 15 heavy-jiggle models (3 to 192 cloth bones) plus
three Christmas shop models from a jailbreak server. The test (`tests/cloth_crash.py` in slime-mg-gm) changes every bot's model each
cycle through test commands and counts a crash when the client process ends. Every crash below left a client dump with the same
fault (`client.dll+0xa98ea7`).

| Test | What happens each cycle | Result |
|---|---|---|
| Random roster (morning) | bots fighting and respawning (some dead at each change), every bot's model changed at once, ~25% stock, round restart every 3rd cycle | crash at cycle 38 |
| Same models, no jiggle | as above, models rebuilt with 0 cloth bones | 60 cycles clean |
| deadswap | bots put in stock agents, killed (respawn off), **dead pawns given jiggle models**, round restart | crash at cycle 2 |
| deadswap reverse | die in a jiggle model, dead pawn given stock, a jiggle model again ~3 s after the restart | crash at cycle 17 (see below) |
| deadswap, Christmas models | Jack Frost (1 cloth bone), Santa Girl (7), Grinch (2) | crash at cycle 2 |
| deadswap, 1 jiggle bone per model | the 15 rebuilt with at most one jiggle bone each (sparkle ended up with 0) | crash at cycle 2 |
| deadswap, no jiggle | the 15 rebuilt with 0 cloth bones | 30 cycles clean |
| respawnswap | die in stock, respawn, model set 0.1 s after the spawn (alive) | 40 cycles clean (~800 changes) |

Reading: one cloth bone is enough; a model set on a dead pawn crashes within a couple of cycles; set 0.1 s after a spawn it doesn't.
The reverse crash can't be pinned to one step: in deadswap respawn is off and the bots keep shooting, so a bot killed in the alive
window is still dead when the next cycle's "alive" jiggle change reaches it, which is again a dead-pawn change. Repeated with bots
that don't shoot (no natural deaths), the reverse sequence ran 25 cycles clean without the guard (TESTING.md, O3_revoff). Crash dumps: the cloth
crash is `c0000005` reading 0 at `client.dll+0xa98ea7` (16 Dec 2026 build); `80000003` breakpoints in tier0.dll from the same
sessions are something else (they came from the server and from client starts) and are not counted.

## The fix: ClothCrashGuard (this plugin)

A small standalone CounterStrikeSharp plugin. It hooks the server's `CBaseModelEntity::SetModel(const char*)` (CSS
`VirtualFunctions.SetModelFunc`), which every plugin's `pawn.SetModel(path)` goes through. CS2's own model changes (the team agent set at spawn) go through it too: with `clothguard_log 1` the guard logs itself holding
`agents/models/tm_phoenix/...` and `ctm_sas/...` during respawns (18 Dec 2026). For a **player pawn** that is
**dead** (between `player_death` and `player_spawn`, or `LifeState` not alive), or that spawned less than `SpawnGraceSeconds` ago, the
call is **held**: the original SetModel is skipped and the requested model is remembered (the last request wins). When the pawn is
alive and the grace is over, the held model is set. Every other entity passes straight through, and so does any change on a living pawn whose spawn grace is over.

What players see: the corpse keeps the model it died in. A model requested while dead is set when the pawn is alive again, unless
something sets another model in between (the last request wins; a team change while dead clears it, so a model picked for the old team
doesn't follow the player). As in vanilla CS2, plugins should (re)apply custom models at spawn.

### Install
0. Requires CounterStrikeSharp 1.0.379 or newer (.NET 10 runtime). With an older CSS, update CSS or rebuild against your version.
1. Copy `ClothCrashGuard.dll` to `addons/counterstrikesharp/plugins/ClothCrashGuard/` (build from source: `dotnet build -c Release`,
   .NET SDK matching your CSS; it references `CounterStrikeSharp.API` 1.0.379 at compile time only).
2. Restart the server, or `css_plugins load ClothCrashGuard`. The log says `ClothCrashGuard 1.0.1 loaded (enabled True, spawn grace 0.1 s)`.
3. Config (created on first load): `addons/counterstrikesharp/configs/plugins/ClothCrashGuard/ClothCrashGuard.json`
   - `Enabled` (true)
   - `SpawnGraceSeconds` (0.1): changes in the first 0.1 s after a spawn are held to the end of it. 0 = only dead pawns are held.
     A precaution, not a measured threshold: a model set in the same tick as `player_spawn` ran clean unguarded (TESTING.md, G_tick0).
   - `LogEach` (false): a log line per held/applied change.
4. Server console: `clothguard_status` (counters: held_dead, held_grace, applied, dropped), `clothguard_enable 0|1`,
   `clothguard_grace <s>`, `clothguard_log 0|1`. These are server-console only.

### Requirements and limits (read before relying on it)
- It relies on the CSS gamedata signature `CBaseModelEntity_SetModel`. If a CS2 update breaks it, CSS fails to hook and logs an
  error at load; the server keeps running **without protection**. Check the load line after every CS2 update.
- A plugin that changes a pawn's model **without** SetModel (writing the model handle directly, a native call through another
  function) is not covered. Search your plugins for model changes: `SetModel(`, `m_nModelIndex`, `SetModelName`,
  `CBodyComponent ... ModelState` writes.
- A held change is held completely: code that sets a model and then immediately does something that depends on it (bodygroups,
  skin, scale, colour, glow, a hat's bone merge) runs against the old model, and nothing re-runs it when the guard applies the held
  one. That applies to changes on a dead pawn **and** to changes in the first `SpawnGraceSeconds` after a spawn (e.g. inside a
  `player_spawn` handler). Do model-dependent work on a timer later than the grace (0.2 s after spawn is safe with the default), or
  set the grace to 0.
- If a `player_death` event is fired for a player who doesn't die ("fake death" items, kill-feed tricks), the guard notices on the
  next frame and stops holding.
- Prop ragdolls and corpses created by plugins (e.g. TTT bodies: `CreateEntityByName("prop_ragdoll")`, `SetModel`, then
  `DispatchSpawn`) are fine: a model set before the entity exists on the client never goes through this path. Changing the model of
  an existing prop_ragdoll is not guarded (the guard only touches player pawns), but tested clean: 600 re-skins, 1 s after spawning,
  guard off. Setting a body's model before `DispatchSpawn` is still the safer habit.
- Changing a model on a living pawn after it respawned, when it had died in a different model: clean at 0.1 s, 0.5 s and 2 s after
  the spawn and in the same tick (guard off); the ragdoll is gone by then.

### Building it into your own plugin (the expected use)
The plugin is meant as a reference: most servers will fold the rule into their own model code. What has to be kept:
1. **Never let a model change reach a dead player pawn.** Track death per pawn (`player_death`, Pre) and spawn (`player_spawn`); also
   check `pawn.LifeState == LIFE_ALIVE` at the moment of the call. While dead, remember the requested model instead of setting it.
2. **Apply after the respawn, a little later than the spawn itself.** Tested clean: 0.1 s after `player_spawn`. Same tick as `player_spawn`:
   also clean, guarded and unguarded (TESTING.md, G_tick0 / G_tick0g).
3. **Cover every caller.** Your own `SetModel` calls are easy; other plugins and CS2 itself are only covered by hooking
   `VirtualFunctions.SetModelFunc` (Pre, return `HookResult.Handled` to skip the call). If you control every model change on the
   server, a single "SetModelSafe(pawn, path)" helper used everywhere does the same job without a hook.
4. **Keep the edge cases** (all in `ClothCrashGuard.cs`): last request wins; a team change while dead clears the request; a
   "fake" `player_death` for a living pawn stops the hold on the next frame; key held models by entity index **and** entity handle
   (indices are reused); a pawn that dies again before the held model is applied keeps it for its next spawn; let your own
   re-applied call through the hook (a re-entrancy flag).
5. **Re-run model-dependent work after the held model goes on** (bodygroups, skins, hats, glow, colour), or do it on a timer later
   than the hold.
The whole logic is about 150 lines (`ClothCrashGuard.cs`); port it rather than re-deriving it, and keep the test (`deadswap`, below)
to check your version: it crashes a client within 2 cycles when the rule is broken.

### Verify it on your server (no test harness needed)
1. `clothguard_log 1` in the server console.
2. In game, die, then make your server's own plugin change your model while you're dead (shop pick, team switch, admin command).
3. The CSS log (`log-ClothCrashGuard*.txt`) should show `clothguard held dead pawn <n>: <model>`, then at respawn
   `clothguard applied pawn <n>: <model>`. `clothguard_status` shows the counters; `held_dead` above 0 after a map means it is working.
4. `clothguard_log 0` afterwards.

### Rollback
`clothguard_enable 0` (living pawns get any held model at once; dead ones at their spawn), or `css_plugins unload ClothCrashGuard`
and delete `addons/counterstrikesharp/plugins/ClothCrashGuard/`.

### After a CS2 or CounterStrikeSharp update
- Update CSS first (its gamedata carries the SetModel signature), then check the log for the `ClothCrashGuard ... loaded` line with no
  hook error, and run the "Verify" steps once.
- If Valve fixes the client (the unchecked read in the bone loop), the guard is no longer needed. It costs nothing to leave on.
  To check a new build: `python -I analysis/findfault.py <client.dll>` ([analysis/README.md](analysis/README.md#after-a-cs2-update)).

### The other fix: models without cloth bones
Rebuilding a model with no jiggle (0 cloth bones) removes the risk whatever any plugin does: it was clean in every test. The motion is
lost. For GMod conversions made with skink52/cs2mapping: `PM_JIGGLE=0 python -I pipeline.py ... --compile`. Three Christmas shop
models (Jack Frost, Santa Girl, Grinch) are already rebuilt that way: slime-mg-models release `christmas-nojiggle-2026-12-18`.
Use the guard **and** no-jiggle models where you can; at minimum the guard.

### Rules for plugin authors (any server)
- Never set a model on a dead player. Set it at spawn (a short timer, e.g. 0.1 s after `player_spawn`, is what was tested clean).
- After a team switch or class change while dead, remember the choice and apply it at the next spawn.

## Reproducing it yourself
[TESTING.md](TESTING.md) has the rig, the model sets, each test's exact steps and timings, and every result. The fastest check
of any fix: 20 bots, put them in stock agents, kill them with respawn off, give the dead pawns a jiggle model, restart the round,
repeat. Without a fix a connected client crashes within 1-3 cycles. Expect real client crashes: run it on a test server only.

## Licence
Part of skink52/cs2mapping: PolyForm Noncommercial 1.0.0 (the repository's `LICENSE`). Server operators may use, change and
rebuild it on their servers, including folding it into their own plugins. Ask skink52 for other terms.
